# Measuring Search Performance and Evaluating Pool Configuration

> **Chapter:** Practice  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`; mapping hierarchical entries to Java, understanding DNs, objectClass, schemas, queries, CRUD, safe filters, connection security, and testing with a directory.

## Lab Objectives

Upon completing this lab, you will be able to:

1. Prepare an LDAP dataset of sufficient scale and distribution to benchmark searches.
2. Measure a baseline where `LdapTemplate` uses an unpooled `ContextSource`.
3. Enable Spring LDAP context pooling and tune `maxTotalPerKey`, `maxIdlePerKey`, and `maxWaitMillis`.
4. Compare exact lookups and subtree searches across multiple concurrency levels.
5. Read active/idle/waiter context counts to diagnose pool contention.
6. Separate connection creation overhead, pool wait time, and directory search processing time.
7. Choose a pool configuration based on p95/p99, throughput, error rate, and directory limits.
8. Write a reproducible report while preserving query results and access boundaries.

**Deliverable:** a comparison table across at least three pool configurations, run logs/metrics, the chosen configuration, and an explanation of why it fits the tested workload.

## 1. Context and Lab Diagram

You are building a small directory API. The API accepts a `uid`, looks up the matching LDAP entry under `ou=people`, and returns three attributes: `uid`, `cn`, and `mail`. A load generator calls the API with varying users. You run the exact same workload against two profiles:

- `direct`: `LdapTemplate` uses `LdapContextSource` directly;
- `pooled`: `LdapTemplate` uses `PooledContextSource` wrapping the same `LdapContextSource`.

Keep the server, schema, indexes, dataset, ACLs, TLS, filters, and response mapping identical between both profiles. Vary only pooling and pool parameters. Changing multiple variables at once makes it impossible to tell what caused performance differences.

```mermaid
flowchart LR
    A["k6 / JMeter"] --> B["Spring Boot API"]
    B --> C["LdapTemplate"]
    C --> D["ContextSource"]
    D --> E["LDAP server"]
    E --> F["people OU + schema + index + ACL"]
    C --> G["Timer / result count"]
    D --> H["Pool active / idle / waiters"]
    E --> I["Server CPU / connections / operation stats"]
```

### Scope and Conditions

- Run against a test or staging LDAP server authorized for fixture data; never stress-test production.
- Use the exact same read-only service account for both profiles.
- Search only within the fixture OU.
- Do not change schemas, indexes, or ACLs between comparison runs.
- Never log passwords, tokens, full DNs, or raw filters into metrics.
- Synchronize clocks across the load generator, application, and directory server.

## 2. Preparing Test Data

### 2.1. Creating the Fixture

Create a test naming context and the `people` OU. Sample LDIF for the first two users:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=user-000001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: user-000001
cn: Nguyen Thi Linh 000001
sn: Nguyen
givenName: Linh
mail: user-000001@example.org
departmentNumber: FIN-01

dn: uid=user-000002,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: user-000002
cn: Tran Van Minh 000002
sn: Tran
givenName: Minh
mail: user-000002@example.org
departmentNumber: ENG-02
```

Generate at least 10,000 entries for the lab dataset. If testing selectivity and index behavior at larger scale, generate a 100,000-entry set on appropriately provisioned infrastructure.

Use a deterministic generator with a fixed seed, such as seed 42. Distribute `departmentNumber` across both large and small groups; leave `mail` absent on some entries; give some entries multiple `telephoneNumber` values. Do not clone a single record and treat it as a realistic dataset.

### 2.2. Importing Data

Use the LDAP import tool matching your directory server. With `ldapadd`:

```bash
ldapadd -x \
  -H ldaps://localhost:636 \
  -D "cn=fixture-admin,dc=example,dc=org" \
  -W \
  -f people-fixture.ldif
```

After importing, verify the entry count using the application's bind identity:

```bash
ldapsearch -x -LLL \
  -H ldaps://localhost:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  "(objectClass=inetOrgPerson)" dn
```

Count `dn:` lines in the output and compare against the generator's expected count. If ACLs hide entries, flag that as a permission or fixture issue; never proceed with benchmarking on an unverified count.

### 2.3. Verifying Filters Before Measuring

Exact lookup:

```text
(&(objectClass=inetOrgPerson)(uid=user-000001))
```

Subtree search with multiple results:

```text
(&(objectClass=inetOrgPerson)(departmentNumber=FIN-01))
```

Pick one UID known to exist, one UID known not to exist, and one department with known cardinality. Record the expected result count for each query. Reuse the exact same input set across all profiles.

## 3. Building an Instrumented Search API

### 3.1. DTO and Service

The example below uses Spring LDAP `LdapOperations` to look up a user by `uid` and fetch only three attributes:

```java
package com.example.directory;

public record PersonSummary(
    String uid,
    String commonName,
    String mail
) {}
```

Service:

```java
package com.example.directory;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private final LdapOperations ldap;

    public PersonSearchService(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public PersonSummary findByUid(String uid) {
        List<PersonSummary> matches = ldap.search(
            query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (ContextMapper<PersonSummary>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                return new PersonSummary(
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("cn"),
                    entry.getStringAttribute("mail")
                );
            }
        );

        if (matches.isEmpty()) {
            throw new PersonNotFoundException(uid);
        }
        if (matches.size() > 1) {
            throw new IllegalStateException(
                "uid lookup returned more than one entry");
        }
        return matches.get(0);
    }

    public List<PersonSummary> findByDepartment(String departmentNumber) {
        return ldap.search(
            query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("departmentNumber").is(departmentNumber),
            (ContextMapper<PersonSummary>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;
                return new PersonSummary(
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("cn"),
                    entry.getStringAttribute("mail")
                );
            }
        );
    }
}
```

`PersonNotFoundException` is an application-defined exception; map it to HTTP 404 in controller advice. You can expose two test routes: `GET /api/people/{uid}` for exact lookup and `GET /api/people/search?department=FIN-01` for subtree search. The subtree route should return a result count or bounded projection so response serialization does not dominate the LDAP measurement, while still recording full cardinality in metrics. Controllers should return only necessary fields, never all LDAP attributes. If the API is exposed beyond local tests, protect endpoints with appropriate authentication and never let callers pick base DNs, filters, or attribute names.

### 3.2. Measuring Latency at the Application Boundary

Wrap the operation with a Micrometer `Timer`. This timer measures duration from right before `ldap.search` until mapping completes, capturing context acquisition from `ContextSource`, network round-trip, directory processing, and mapping.

```java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    PersonSummary result = searchService.findByUid(uid);
    return result;
} catch (PersonNotFoundException ex) {
    outcome = "not_found";
    throw ex;
} catch (RuntimeException ex) {
    outcome = "error";
    throw ex;
} finally {
    sample.stop(
        Timer.builder("directory.search")
            .tag("operation", "find_by_uid")
            .tag("outcome", outcome)
            .publishPercentileHistogram()
            .register(registry)
    );
}
```

This is an instrumentation pattern placed around the service call. Put it in a controller, filter, or wrapper suited to your application structure. Use only low-cardinality bounded values for tags; never put UID, DN, email, or raw filters in tags.

Also record returned result counts and expected counts to catch cases where latency looks low simply because a query returned truncated data.

## 4. Configuring Two Profiles for Comparison

### 4.1. Base ContextSource

Configure an `LdapContextSource` using a TLS endpoint and a read-only service account. Read the password from test environment secrets:

```java
@Bean
LdapContextSource directoryTargetContextSource(
        DirectoryTestProperties properties) {

    LdapContextSource source = new LdapContextSource();
    source.setUrl(properties.url());
    source.setBase(properties.baseDn());
    source.setUserDn(properties.readerDn());
    source.setPassword(properties.readerPassword());
    source.setPooled(false); // Disable native JNDI pool so baseline measures only Spring ContextSource.
    source.afterPropertiesSet();
    return source;
}
```

Never hardcode secrets in source code or reports. Base DN, URL, and bind identity must remain identical across profiles.

### 4.2. The `direct` Profile

Create an `LdapTemplate` directly over the target context source:

```java
@Bean
@Profile("direct")
LdapTemplate directLdapTemplate(
        @Qualifier("directoryTargetContextSource")
        LdapContextSource source) {

    return new LdapTemplate(source);
}
```

This is the baseline without Spring LDAP pooling. Each operation acquires and closes a context according to `ContextSource` and `LdapTemplate` lifecycles.

### 4.3. The `pooled` Profile with Commons Pool 2

On Spring LDAP versions supporting `org.springframework.ldap.pool2`, configure `PooledContextSource` and `PoolConfig`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Bean
@Profile("pooled")
PooledContextSource directoryPooledContextSource(
        @Qualifier("directoryTargetContextSource")
        LdapContextSource target) {

    PoolConfig config = new PoolConfig();
    config.setMaxTotalPerKey(16);
    config.setMaxIdlePerKey(8);
    config.setMinIdlePerKey(2);
    config.setMaxWaitMillis(1000);
    config.setBlockWhenExhausted(true);
    config.setTestOnBorrow(false);
    config.setTestWhileIdle(true);
    config.setTimeBetweenEvictionRunsMillis(30000);

    PooledContextSource pooled = new PooledContextSource(config);
    pooled.setContextSource(target);
    pooled.setDirContextValidator(new DefaultDirContextValidator());

    return pooled;
}

@Bean
@Profile("pooled")
LdapTemplate pooledLdapTemplate(
        @Qualifier("directoryPooledContextSource")
        PooledContextSource source) {

    return new LdapTemplate(source);
}
```

These settings are a starting point for the lab, not a universal optimal default. Test `maxTotalPerKey` values of 8, 16, and 32 while holding all other parameters constant during each comparison round.

`maxTotalPerKey` limits contexts per pool key; `maxTotal` limits the overall pool. The pool distinguishes read-only and read-write contexts. Since this lab runs searches only, monitor read context counts.

`testOnBorrow=false` avoids adding an extra validation search on every borrow during main runs. `testWhileIdle=true` validates idle contexts periodically. Run a separate pass with `testOnBorrow=true` to measure per-request validation overhead. Whenever any validation mode is enabled, configure a `DirContextValidator`.

`DefaultDirContextValidator` runs a lightweight validation search on the context. The bind identity must have permission to run that check; if ACLs block the validator query, contexts may be evicted from the pool even though business queries are permitted. Verify the validator against the test directory before load testing.

### 4.4. If Your Module Uses the Commons Pool 1 Pooling API

Some Spring LDAP versions provide `PoolingContextSource` in `org.springframework.ldap.pool.factory` with `DefaultDirContextValidator` in `org.springframework.ldap.pool.validation`. That API uses properties such as `maxActive`, `maxIdle`, `minIdle`, `maxWait`, `testOnBorrow`, and `testWhileIdle`.

Do not mix the two APIs:
- Commons Pool 2: `PooledContextSource`, `PoolConfig`, package `org.springframework.ldap.pool2`;
- Commons Pool 1: `PoolingContextSource`, package `org.springframework.ldap.pool`.

Check your Spring LDAP version and matching API docs before choosing a configuration. Never copy packages or imports across major versions.

Activate only one profile at a time. Enabling both `direct` and `pooled` simultaneously produces two `LdapOperations` beans of the same type, requiring explicit qualifiers and risking invalid comparisons if the wrong bean is injected.

### 4.5. Important Identity Limitation

Pools are designed for contexts sharing identical environments and credentials within each pool key. Never wrap a `ContextSource` whose `AuthenticationSource` changes principals per request and expect the pool to isolate users automatically—another user's context could be reused for a subsequent request.

In this lab, all requests share a single service account. If per-user binding is needed, verify how `ContextSource.getContext(principal, credentials)` behaves in your version; that method does not draw from the native Java LDAP pool. Never use a service-account pool to simulate user-bound authorization.

## 5. Measuring the Unpooled Baseline

### 5.1. Launching the Profile

Start the application with the `direct` profile against the test LDAP server and dataset. Verify the endpoint returns the expected fixture users before applying load.

Example jar invocations, enabling one profile at a time:

```bash
java -jar app.jar --spring.profiles.active=direct
java -jar app.jar --spring.profiles.active=pooled
```

Procedure:

1. Send 20 sequential requests to verify correctness.
2. Warm up for 1–2 minutes; exclude warm-up data from results.
3. Run 5 virtual users for 3 minutes.
4. Run 10, 25, and 50 virtual users, 3 minutes each.
5. Keep the same UID set and hit/miss query ratio.
6. Pause between runs so the directory and app return to steady state.
7. Record throughput, p50/p95/p99, error rate, result counts, and server connection counts.

Do not run dataset imports, index rebuilds, or backups during benchmarking.

### 5.2. k6 Load Script

Minimal example script:

```javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    ldap_search: {
      executor: "constant-vus",
      vus: 10,
      duration: "3m"
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<300", "p(99)<800"]
  }
};

export default function () {
  const headers = {};
  const useDepartmentSearch = Math.random() < 0.2;
  const isMissingLookup = !useDepartmentSearch && Math.random() < 0.1;
  const index = Math.floor(Math.random() * 10000) + 1;
  const uid = isMissingLookup
    ? "user-999999"
    : "user-" + String(index).padStart(6, "0");
  const url = useDepartmentSearch
    ? __ENV.BASE_URL + "/api/people/search?department=FIN-01"
    : __ENV.BASE_URL + "/api/people/" + uid;
  const operation = useDepartmentSearch
    ? "search_by_department"
    : (isMissingLookup ? "uid_not_found" : "find_by_uid");
  const expectedStatus = isMissingLookup ? 404 : 200;

  if (__ENV.TEST_TOKEN) {
    headers.Authorization = "Bearer " + __ENV.TEST_TOKEN;
  }

  const response = http.get(url, {
    headers: headers,
    tags: { name: operation }
  });

  check(response, {
    "lookup returned expected status": (r) => r.status === expectedStatus
  });
}
```

Run in a test environment:

```bash
BASE_URL=https://localhost:8443 TEST_TOKEN=... k6 run ldap-search.js
```

The token is optional depending on endpoint security. When using HTTPS with test certificates, configure proper CA trust on the load generator; never disable TLS verification in a benchmark evaluating a production-like environment.

This script uses `constant-vus` to generate load from a fixed virtual-user count. Thresholds in the example are illustrative; substitute your lab SLOs. When comparing at fixed arrival rates, switch to `constant-arrival-rate` and ensure the load generator has ample CPU so it never becomes the bottleneck. To benchmark subtree search independently, create a dedicated scenario targeting `/api/people/search` with a known-cardinality department and separate metrics for both operations.

### 5.3. Baseline Recording Table

| Concurrency | Throughput (req/s) | p50 (ms) | p95 (ms) | p99 (ms) | Error (%) | Correct Results |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 5 |  |  |  |  |  |  |
| 10 |  |  |  |  |  |  |
| 25 |  |  |  |  |  |  |
| 50 |  |  |  |  |  |  |

Never fill predicted numbers into a report. Record only actual measurements from the lab environment.

## 6. Measuring the Pooled Profile

Re-run the exact same workload and durations under the `pooled` profile.

Test sequentially:

| Run | maxTotalPerKey | maxIdlePerKey | minIdlePerKey | maxWaitMillis | Validation |
| --- | ---: | ---: | ---: | ---: | --- |
| P8 | 8 | 8 | 2 | 1000 | testWhileIdle |
| P16 | 16 | 8 | 2 | 1000 | testWhileIdle |
| P32 | 32 | 16 | 4 | 1000 | testWhileIdle |
| P16V | 16 | 8 | 2 | 1000 | testOnBorrow + testWhileIdle |

Suggested run order:

1. P8 at concurrency 5, 10, 25, 50;
2. P16 at the same levels;
3. P32 at the same levels;
4. P16V to observe borrow-time validation overhead;
5. Re-run the `direct` baseline once to check for temporal drift.

Wait for the system to stabilize between runs. Do not change pool size, dataset, indexes, ACLs, queries, or JVM options simultaneously.

### 6.1. Reading Pool State

Commons Pool 2 `PooledContextSource` exposes useful metrics:

```java
int activeRead = pooled.getNumActiveRead();
int idleRead = pooled.getNumIdleRead();
int waiters = pooled.getNumWaiters();

log.info(
    "LDAP pool read active={}, idle={}, waiters={}",
    activeRead,
    idleRead,
    waiters
);
```

Sample periodically during the load test rather than reading once after completion. Interpretation:

- `activeRead` stays near `maxTotalPerKey`: the pool frequently exhausts read contexts.
- `waiters` grows and persists: requests are queuing for contexts to be returned.
- `idleRead` stays at 0 under high load: the pool has few spare contexts.
- `activeRead` is low while latency is high: the bottleneck lies in the LDAP server, network, indexes, ACLs, or mapping.
- Pool has many idle contexts yet throughput plateaus: enlarging the pool will not fix the underlying bottleneck.

Cross-check pool metrics against server concurrent connections. Never assume each HTTP request maps 1:1 to a separate LDAP connection; `LdapTemplate` borrows contexts per operation and the pool reuses them.

### 6.2. Observing Pool Wait Time

If existing pool APIs or instrumentation do not expose borrow wait time directly, record it at the `ContextSource`/pool wrapper layer appropriate for your version. Do not modify Spring LDAP internals just to capture a metric.

At minimum, capture:
- Waiter count;
- Active and idle read contexts;
- Pool exhaustion or borrow timeout counts;
- Total LDAP operation latency;
- Error category.

If `waiters` rises alongside p95 while server CPU remains low, inspect pool limits and context-return lifecycles before increasing concurrency.

## 7. Comparing Search and Pool Configurations

### 7.1. Summary Results

Fill in the table from your runs:

| Profile | Pool size | Concurrency | Throughput | p95 | p99 | Error rate | Peak waiters | Accurate result count |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| direct | — | 10 |  |  |  |  | — |  |
| P8 | 8 | 10 |  |  |  |  |  |  |
| P16 | 16 | 10 |  |  |  |  |  |  |
| P32 | 32 | 10 |  |  |  |  |  |  |
| P16V | 16 | 10 |  |  |  |  |  |  |

Repeat the table for concurrency 25 and 50 to evaluate saturation.

### 7.2. Calculating Improvements

Use identical units and workloads:

```text
p95 improvement (%) =
  (p95_direct - p95_pooled) / p95_direct * 100

throughput gain (%) =
  (throughput_pooled - throughput_direct)
  / throughput_direct * 100

error delta (percentage points) =
  error_pooled - error_direct
```

If p95 drops while error rates rise or result counts become inaccurate, that configuration fails. If throughput increases while p99 breaches the SLO, do not choose it on throughput alone.

### 7.3. Interpreting Observations

| Observation | Possible Interpretation | Next Step |
| --- | --- | --- |
| Pooling improves p95 at low/moderate load | Eliminates per-operation context/TLS setup cost | Check connection counts and p99 under peak load |
| P8 shows waiters at concurrency 25 | Pool too small for concurrency or operations hold contexts too long | Measure borrow wait, context lifecycle, and server capacity |
| P32 increases server connections/CPU without throughput gain | Pool is past diminishing returns | Shrink pool and investigate server saturation |
| P16V is slower than P16 | Per-borrow validation adds an extra LDAP search | Weigh idle/return validation against risk and latency targets |
| Direct and pooled perform nearly identically | Connection setup is not the main bottleneck or is cached elsewhere | Profile network, server search, indexes, ACLs, and mapping |
| p50 is healthy while p99 degrades | Queueing, GC, network spikes, or server contention | Inspect histograms alongside concurrent metrics |
| Errors rise after long idle periods | Server closed idle connections or validation is misconfigured | Verify idle validation and stale-connection handling |

## 8. Finding the Right Pool Configuration

Never size a pool solely from virtual user counts. One request may trigger multiple LDAP operations; other requests may make none; operation durations vary. Size the pool based on actual concurrent LDAP operations.

Tune in this order:

1. Pick a concurrency level representative of expected traffic.
2. Find the smallest `maxTotalPerKey` that still meets p95/p99 and throughput targets.
3. Verify server connection limits and directory capacity.
4. Tune `maxIdlePerKey` to hold enough contexts for bursts without keeping excessive idle sockets.
5. Choose `minIdlePerKey` balancing cold-start/burst absorption against idle connection overhead.
6. Set a finite `maxWaitMillis` so requests fail cleanly instead of hanging indefinitely when the pool is exhausted.
7. Evaluate validation against stale-connection risk and extra operation cost.
8. Run a soak test to catch connection leaks and gradual degradation over time.

### Decision Questions

- If increasing pool size no longer improves throughput, are the directory server or network saturated?
- If waiters rise, are contexts held too long by operations or unclosed resources?
- If `testOnBorrow` increases p95, does stale-connection risk justify the validation overhead?
- If `maxWaitMillis` is too short, do pool exhaustion errors happen even when the directory is healthy?
- If `minIdlePerKey` is high, will total idle connections exceed server limits across all application replicas?

Calculate the total connection budget across all application instances. For example, 4 replicas each with `maxTotalPerKey=16` can open roughly 64 contexts per pool key under load. Add writer pools, background jobs, and other clients sharing the same directory.

## 9. Verifying Correctness and Access Boundaries

Every benchmark run must verify:

- Exact lookups return exactly one entry;
- Nonexistent UIDs return the expected not-found status;
- Subtree searches return the exact fixture entry count;
- Optional `mail` attributes may be absent and are handled cleanly;
- The service account reads only granted OUs and attributes;
- No administrator bind is used in benchmark profiles;
- No partial results or server size/time limits are silently ignored;
- Pooled contexts are never confused between read/write operations or bind identities;
- After the server closes an idle connection, the pool discards or replaces broken contexts per validation settings.

Pooling does not replace ACLs. Keep bind identity and ACLs identical between `direct` and `pooled` runs. Never pool a `ContextSource` with a custom `AuthenticationSource` that varies user credentials per request unless identity-partitioning limits are explicitly handled.

## 10. Common Mistakes in This Lab

| Mistake | Cause | Fix |
| --- | --- | --- |
| Pooling enabled, yet latency does not improve | Bottleneck is in search/indexes/network/mapping | Profile server operation time and app mapping |
| Larger pool degrades system performance | Directory overloaded by too many concurrent connections | Reduce pool size and watch CPU/connection limits |
| `waiters` rises continuously | Pool exhausted or contexts not returned | Check close lifecycles, operation durations, and `maxWaitMillis` |
| Validation slows down requests | Test-on-borrow runs an extra search | Measure separately and pick an appropriate validation policy |
| `direct` and `pooled` return different results | Datasets, ACLs, filters, or replicas differ | Standardize fixtures and expected counts |
| Errors after idle periods | Server closes aged connections | Enable suitable idle validation and measure cost |
| User A/B share wrong context | Pool used with dynamic credentials | Pool only identical identities or partition pools cleanly |
| Pool exceeds connection budget | Forgot to multiply pool size by replica count | Sum budgets across the entire fleet |
| Tests run only a few seconds | Misses warm-up, queuing, and leaks | Separate warm-up, steady-state, and soak phases |

## 11. Practice Matrix and Completion Criteria

| Exercise | Task | Acceptance Criterion |
| --- | --- | --- |
| P1 — Fixture | Load at least 10,000 people and verify counts | Expected and actual counts match |
| P2 — Exact search | Measure lookup by UID | One match for existing UIDs |
| P3 — Subtree search | Measure department filter | Cardinality recorded explicitly |
| P4 — Direct baseline | Run 5/10/25/50 VUs | Recorded p50/p95/p99 and error rate |
| P5 — Pool 8 | Run with `maxTotalPerKey=8` | Pool metrics collected |
| P6 — Pool 16 | Run with `maxTotalPerKey=16` | Compared under identical workload |
| P7 — Pool 32 | Run with `maxTotalPerKey=32` | Server connection budget evaluated |
| P8 — Validation | Enable `testOnBorrow` | Additional p95/p99 cost measured |
| P9 — Exhaustion | Increase concurrency systematically until pool saturates | Wait/timeout behavior documented |
| P10 — Idle connection | Leave pool idle, then re-run after server closes idle contexts | Stale-connection handling verified |
| P11 — Correctness | Compare expected and actual results across all profiles | Zero discrepancies |
| P12 — Recommendation | Select final configuration and justify it | Backed by metrics, SLOs, and connection budget |

The lab passes when you have a `direct` baseline, at least three pool sizes, one validation pass, one pool exhaustion test, a results table with correctness verification, and a configuration decision justified by measurements.

## 12. Results Report Template

Copy this table into your lab report:

| Field | Value |
| --- | --- |
| Directory product/version | |
| Spring LDAP version | |
| JDK / Spring Boot version | |
| Schema and index profile | |
| Dataset size / seed | |
| Bind identity / ACL profile | |
| TLS endpoint | |
| Search base / scope / filter | |
| Page/size/time limits | |
| Load generator/version | |
| Warm-up duration | |
| Test duration | |
| Concurrency / arrival rate | |
| Direct p95 / p99 | |
| Best pooled p95 / p99 | |
| Throughput direct / pooled | |
| Error rate direct / pooled | |
| Peak active/idle/waiters | |
| Directory connection count / CPU | |
| Expected/actual result count | |
| Chosen pool parameters | |
| Trade-off / remaining risk | |

Your conclusion must answer: what pooling improved, where remaining bottlenecks sit, whether the chosen configuration fits within the connection budget, and whether results meet the SLO.

## 13. Self-Assessment Questions

**Question 1.** Why run a `direct` baseline before enabling pooling?  
**Answer:** To establish current cost and a reference point. Without a baseline under identical conditions, you cannot prove pooling improved anything.

**Question 2.** Which metrics reveal that `maxTotalPerKey` is too small?  
**Answer:** Active contexts frequently hit the cap, `waiters` grows, borrow wait and p95 rise, and timeouts appear when the pool is exhausted.

**Question 3.** Does increasing pool size always increase throughput?  
**Answer:** No. The directory server can saturate CPU, memory, disk, or connection limits; extra contexts can worsen tail latency.

**Question 4.** Why can `testOnBorrow` increase latency?  
**Answer:** Pool validation executes a `DirContext` check before handing the context to the application, adding extra work and an LDAP round-trip.

**Question 5.** Why use the exact same bind identity and ACLs across both profiles?  
**Answer:** ACLs affect permissions and visible entry counts. Changing identities alters query semantics and invalidates fair comparison.

**Question 6.** When should a single shared pool never be used for multiple user credentials?  
**Answer:** When principals/credentials vary per request and the pool does not partition by identity. One user's context could be erroneously reused for another user.

**Question 7.** If p95 improves while result counts are incomplete, is the configuration acceptable?  
**Answer:** No. Performance only matters when queries still return accurate results matching expected ACLs and policies.

**Question 8.** Why calculate the connection budget by application replica count?  
**Answer:** Each replica maintains its own pool. Total connections equal pool size multiplied by replica count, plus writers, sync jobs, and other clients.

## References

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — PooledContextSource API (Commons Pool 2)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html)
- [Spring LDAP — PoolConfig API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html)
- [Spring LDAP — DefaultDirContextValidator (Pool 2)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html)
- [Spring LDAP — ContextSource Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [k6 — Constant VUs executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-vus/)
