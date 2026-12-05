# Load Testing with Realistic Schema, ACLs, and Data Volume

> **Chapter:** Performance  
> **Module:** Spring Data LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`; mapping hierarchical entries to Java, understanding DN, `objectClass`, schema, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Design a load-testing environment accurately reflecting your application's directory server, schema, indexes, ACLs, and bind identity.
2. Generate test datasets with scale, distribution, and selectivity close to production data.
3. Construct workloads covering lookups, subtree searches, membership queries, paging, and writes.
4. Measure throughput, p50/p95/p99 latency, error rates, result counts, and client/server resources.
5. Distinguish LDAP server latency from connection pool wait time, mapping, and Spring application processing.
6. Evaluate the effects of schemas, indexes, ACLs, referrals, size/time limits, and replication.
7. Ramp load in stages, locate the saturation point, and determine safe operating limits.
8. Establish baselines, regression gates, and reproducible reports.

## 1. Why Must You Test with Realistic Schema, ACLs, and Data?

An LDAP measurement is only valid when the test environment represents how the application will run. Results from a small directory without ACLs containing only a few hundred entries rarely predict production behavior.

Three factors directly shape results:

- **Schema and indexes:** determine which attributes are valid, which matching rules apply, and how the server can optimize filters.
- **ACLs:** determine which entries/attributes the bind identity can see; permission checks also consume resources and can change returned entry counts.
- **Data volume and distribution:** determine whether a search is selective or scans many entries, response size, page count, and client memory.

Beyond these three factors, keep parity across directory product/version, topology, TLS, connection pooling, referral policies, server limits, and how the application issues requests.

For example, the same filter:

```text
(&(objectClass=inetOrgPerson)(departmentNumber=FIN-01))
```

might return 20 entries in test and 200,000 entries in production. If `departmentNumber` is indexed in test but unindexed in production, latency can differ dramatically. If tests bind as an administrator while production uses a restricted-ACL service account, both visible entry counts and authorization cost will differ.

**Never use test results to claim production capacity if tests omit conditions affecting query plans and access rights.**

## 2. Test Environment Model

### 2.1. Components to Keep Consistent

| Component | Must Fix or Document | Why It Matters |
| --- | --- | --- |
| Directory server | Product, version, build, config | Query engines, ACLs, and paging differ |
| Schema | Object classes, attribute syntax, matching rules, MUST/MAY | Affects valid data and filters |
| Indexes | Indexed attributes, index types, rebuild state | Affects selectivity and search cost |
| Topology | Single node, replicas, referrals, naming contexts | Affects latency, consistency, and partial results |
| TLS | LDAPS/StartTLS, ciphers, certificate chains | Adds handshake and verification overhead |
| Bind identity | Matching service account type and ACLs | Permissions affect results and operation cost |
| Limits | Size limit, time limit, page size, server limits | Can truncate results or fail requests |
| Client | JDK, Spring LDAP, pool, timeouts, mappers | Affects connection handling and processing time |
| Network | RTT, bandwidth, packet loss, client placement | LDAP is a network request/response protocol |

Not every test needs a full-scale production clone. However, whenever environments differ, reports must clearly state differences and limits on conclusions.

### 2.2. Distinguish Three Measurement Layers

```mermaid
flowchart TD
    A["Load generator"] --> B["Spring Boot application"]
    B --> C["Connection pool / ContextSource"]
    C --> D["LDAP client + TLS"]
    D --> E["Directory server"]
    E --> F["Schema / index / ACL / storage"]
    B --> G["Mapping / validation / response"]
    A --> H["Client-side latency and errors"]
    B --> I["Application metrics"]
    E --> J["Directory server metrics and logs"]
```

- **End-to-end:** from when the load generator sends a request until it receives the response; reflects caller experience.
- **Application LDAP operation:** duration of the Spring service calling `LdapOperations`, covering context borrow, network, server, and mapping depending on timer placement.
- **Directory server:** time spent by the server handling the operation, queueing, ACLs, index lookup, backend/storage, and returning responses.

Placing timers at multiple boundaries isolates whether latency sits in the pool, application, network, or server. Measuring end-to-end alone cannot reveal where slowness originates.

## 3. Building a Representative Dataset

### 3.1. Start from Realistic Cardinalities and Relationships

Record counts and distributions for each entry type. The table below is a planning example, not mandatory sizes:

| Component | Small Dataset | Medium Dataset | Large Dataset |
| --- | ---: | ---: | ---: |
| People | 10,000 | 100,000 | 1,000,000 |
| Groups | 500 | 5,000 | 30,000 |
| OUs / organizational units | 20 | 100 | 500 |
| Membership edges | 30,000 | 500,000 | 5,000,000 |
| Multi-valued attributes | 5% of entries | 10% of entries | 15% of entries |

Use small datasets to verify logic, medium to catch regressions, and large to observe saturation. If production holds millions of entries or tens of millions of membership edges, the large dataset should approach that scale.

### 3.2. Distribution Must Resemble Real Data

Simply multiplying entries by repeating the exact same record does not create a representative workload. Reproduce:

- Entry counts per OU and naming context;
- People per department/tenant;
- Group size distribution: many small groups plus a few very large groups;
- Ratio of missing optional attributes;
- Multi-valued attributes like `telephoneNumber`, `member`, `uniqueMember`;
- Lengths and special characters in `cn`, `uid`, and DN;
- Ratio of queries matching 0, 1, dozens, and thousands of entries;
- Ratio of hot/common filters vs. rare filters;
- Nested group counts, depths, and fan-out;
- Inactive/disabled entries if the app must filter them;
- Skewed value distributions, such as one dominant department.

In particular, mix both frequent and rare queries. A filter matching 1 entry and a filter matching tens of thousands create completely different load profiles.

### 3.3. Reproducible Data Generation

Use a generator with a fixed seed and explicit DN/attribute rules. Record the seed, generator version, and loaded entry counts in the report.

Snippet of an illustrative LDIF fixture:

```ldif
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
employeeNumber: EMP-000001

dn: cn=finance-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: finance-readers
member: uid=user-000001,ou=people,dc=example,dc=org
member: uid=user-000002,ou=people,dc=example,dc=org
```

This is an illustrative fixture. When importing large datasets, split files by OU or batch, track successfully loaded entries, and verify final counts post-import. Never let schema errors or duplicate DNs leave a partial dataset while load testing proceeds anyway.

### 3.4. Avoid Dataset Pitfalls That Skew Conclusions

- Never use production data containing PII without an approved protection/anonymization process.
- Never benchmark solely on hot caches; measure both warm-cache and cold/restart scenarios when relevant.
- Keep data generators and load generators from competing with the directory for CPU/disk during measurement.
- Never let all virtual users query a single DN when the goal is simulating real query distributions.
- Never mutate the dataset silently between baseline comparisons.
- Never add new indexes or run index rebuilds during steady-state measurement windows.

## 4. Schema and Indexes: Verify Before Generating Load

### 4.1. Schema Governs Data Semantics

Before load testing, verify:

- `objectClass` of each entry type;
- Required (`MUST`) and optional (`MAY`) attributes;
- Attribute syntax and matching rules;
- Single-valued vs. multi-valued attributes;
- Case-ignore vs. case-exact behavior per schema;
- DN and naming context rules;
- Whether operational attributes are requested explicitly.

If test schema differs from production, equality, substring, and ordering matches can behave differently. A query succeeding on a test schema does not prove it is valid on the target directory.

### 4.2. Indexes Must Match the Workload

Frequently used filters may require indexes per server capabilities:

```text
(objectClass=inetOrgPerson)
(uid=user-000001)
(departmentNumber=FIN-01)
(&(objectClass=inetOrgPerson)(departmentNumber=FIN-01))
(member=uid=user-000001,ou=people,dc=example,dc=org)
```

There is no universal rule that indexing every attribute is good. Indexes consume storage, memory, and increase write/update overhead. Index types and configuration depend on the directory product.

Workflow:

1. Extract real filters from PII-scrubbed application telemetry.
2. Identify attributes and matching rules in each filter.
3. Inspect existing indexes using directory server administration tools.
4. Measure queries before and after index changes on the exact same dataset.
5. Track search latency as well as write latency, disk, and memory.
6. Document the index configuration in the report for reproducibility.

Never assume a query plan just because an attribute has an index. An AND filter may pick different indexes depending on selectivity, optimizer behavior, and how the server intersects candidate sets.

## 5. ACLs and Bind Identity Must Match the Real Application

### 5.1. Why Do ACLs Affect Performance?

A directory can enforce permissions at multiple levels:

- Search permission on container/base;
- Browse permission on child entries;
- Entry read permission;
- Attribute read permission;
- Permission to evaluate attributes inside filters;
- Permission to view operational attributes;
- Permissions across referrals/naming contexts.

When ACLs change, the server may return fewer entries, hide attributes, or reject operations. Comparing latency without verifying results is therefore insufficient.

### 5.2. Use Realistic Service Accounts

If production uses `cn=app-reader,...`, load tests must use an account with equivalent ACLs. Never benchmark as directory administrator and assume the app will achieve the same throughput.

Separate test profiles per identity when multiple flows exist:

| Identity | Workload | Permissions to Simulate |
| --- | --- | --- |
| `app-reader` | User lookup, people search, group read | Search/read within base and attribute allowlist |
| `app-writer` | Profile field updates | Modify rights on target attributes/OUs |
| `directory-sync` | Bulk reads or paging | Read access to sync-required attributes |
| `end-user` | User-bound operations if any | End-user personal ACLs |

### 5.3. Verify Correctness Alongside Latency

For each workload, record:

- Expected result count or range;
- Actual result count;
- LDAP result code/exception category;
- Presence of partial results or referrals;
- Any missing required attributes;
- Any duplicate DNs or mapping errors.

For example, a 40% latency drop caused solely by ACLs hiding 30% of entries is not a valid optimization. Performance measurements must keep query semantics intact.

**Never disable ACLs in load tests just to get better numbers.** If you need to isolate ACL cost, run a dedicated controlled experiment and explicitly mark it as non-production workload.

## 6. Constructing Workloads Close to Real Traffic

### 6.1. Catalog Operations Before Picking Ratios

A Spring Data LDAP workload might include:

| Operation | Example | Load Characteristics |
| --- | --- | --- |
| Exact lookup | Find one user by `uid` | Small result, typically low latency |
| Subtree search | Find employees by department | Depends on selectivity and indexes |
| Group membership | Find groups whose `member` contains user DN | Multi-valued attributes, varying cardinality |
| Read by DN | Read a known entry | Few candidates, sensitive to network/bind |
| Paged search | Read all users in an OU | Multiple round trips, cookies, and data transfer |
| Modify attribute | Update phone number | Write latency and replication |
| Negative lookup | Look up non-existent user | May need to confirm zero matches |
| Access denied | Search/read outside ACL | Measures error path; never count as success |

### 6.2. Workload Mix Is a Hypothesis to Validate

Initial example for a directory application:

| Operation | Example Share |
| --- | ---: |
| Exact user lookup | 45% |
| Department search | 20% |
| Read group membership | 15% |
| Read profile by DN | 10% |
| Update profile attribute | 5% |
| Negative lookup / denied test | 5% |

These ratios are only a starting point. Derive real mixes from anonymized access logs/metrics or real use cases. Never put raw DNs, UIDs, emails, or PII filters into metric labels.

### 6.3. Preserve Filter Selectivity

If production queries typically return 1–5 entries, the load generator must pick test inputs so most requests hit similar cardinalities. Also include a fraction of broad queries returning many results to uncover limits.

Track cardinality buckets, such as:

- 0;
- 1;
- 2–10;
- 11–100;
- 101–1000;
- over 1000.

Buckets reveal workload shifts without creating per-user metric labels.

## 7. Instrumentation at the Spring LDAP Layer

### 7.1. Timing Operations with Micrometer

Wrap `LdapOperations` calls with a timer. Tags must stay low-cardinality and never include raw DNs, UIDs, emails, raw filters, or unbounded tenant IDs.

Example user-lookup service:

```java
package com.example.directory.performance;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Component;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

@Component
public class MeasuredPersonReader {

    private final LdapOperations ldap;
    private final MeterRegistry registry;

    public MeasuredPersonReader(
            LdapOperations ldap,
            MeterRegistry registry) {
        this.ldap = ldap;
        this.registry = registry;
    }

    public List<PersonSummary> findByUid(String uid) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return ldap.search(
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
        } catch (RuntimeException ex) {
            outcome = classifyOutcome(ex);
            throw ex;
        } finally {
            sample.stop(
                Timer.builder("directory.ldap.operation")
                    .description("Duration of an LDAP operation")
                    .tag("operation", "find_by_uid")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry)
            );
        }
    }

    private static String classifyOutcome(RuntimeException ex) {
        // Map to a finite tag set; never use messages or DNs.
        return "error";
    }

    public record PersonSummary(
        String uid,
        String commonName,
        String mail
    ) {}
}
```

This example shows timer placement at the application boundary. Measured duration can include context borrowing, network round trip, server processing, result conversion, and mapping. Separating those components requires pool, client, and server metrics.

In production code, `classifyOutcome` should map exceptions into a finite set of tags such as `success`, `denied`, `timeout`, `unavailable`, `limit`, and `error`; never put exception messages, DNs, or filters in tags.

### 7.2. Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Request count | Total executed operations |
| Throughput | Operations/second |
| p50 / p95 / p99 latency | Response time distribution |
| Error rate | Failure rate by operation and outcome |
| Result count | Returned entries by bucket |
| Pool active/idle/waiters | Connection pool health |
| Connection create/borrow/return | Connection overhead and pressure |
| LDAP result codes | Server outcome categories |
| Partial/referral counts | Incomplete search coverage |
| Client CPU/heap/GC | Mapping and result retention cost |
| Server CPU/memory/IO | Directory processing resources |
| Network bytes/RTT | Data transfer overhead |
| Replication lag | Primary-to-replica delay if applicable |

Do not rely solely on average latency. A system averaging 30 ms with a 2-second p99 still triggers user-facing timeouts.

### 7.3. Avoid High-Cardinality Metrics

Never use the following as metric tags:

- Full DNs;
- UIDs, emails, employee numbers;
- Raw LDAP filters;
- Group membership lists;
- Request IDs;
- Arbitrary tenant names when tenant counts are unbounded.

Use bounded tags such as `operation`, `identity_profile`, `scope`, `outcome`, and cardinality buckets. For tracing individual requests, use controlled traces/logs with redaction.

## 8. Connection Pools, Concurrency, and Server Limits

### 8.1. Pooling Does Not Speed Up the Server Indefinitely

Pooling avoids repeatedly opening connections/contexts, yet too small a pool creates wait queues while too large a pool can breach connection limits, increase context switching, memory usage, and pressure on the directory server.

Measure:

- Pool max active;
- Idle/min idle;
- Borrow wait time;
- Connection creation rate;
- Validation failures;
- LDAP server concurrent connection count;
- Operation throughput as pool size varies.

Change one factor at a time. Raising pool size and concurrency simultaneously makes it impossible to tell which change drove the difference.

### 8.2. Step Up Concurrency in Stages

Example test progression:

| Stage | Concurrent Users | Goal |
| --- | ---: | --- |
| Smoke | 1–2 | Verify queries and data correctness |
| Baseline | 5 | Measure light-load latency |
| Step 1 | 10 | Observe initial scaling |
| Step 2 | 25 | Spot queue/pool contention |
| Step 3 | 50 | Observe near-threshold saturation |
| Step 4 | 100 | Identify test environment limits |
| Stress | Controlled further ramp | Find degradation point and recovery |

Numbers are examples. Pick levels matching expected traffic, server capacity, and safety bounds. Never jump straight to extreme concurrency.

### 8.3. Connection Pools and Identity Isolation

Never mix contexts from different bind identities inside one pool without a verified partitioning mechanism. Reader, writer, and user-bound contexts need separate profiles. When using user binds, verify the pool never hands User A's context to User B.

During secret rotation, measure and verify how the pool drains/recreates connections. A pool retaining connections bound with old secrets can prevent test results from reflecting the active configuration.

## 9. Paging and Large-Result Workloads

LDAP paged results control (RFC 2696) lets clients retrieve results page by page. It caps how much data the client holds at once and enables large traversals, though each page incurs an extra round trip.

When benchmarking paging, record:

- Page size;
- Expected vs. actual total entries;
- Page count;
- Total traversal duration;
- Per-page latency;
- Whether cookies remained or exhausted cleanly;
- Partial results/referrals;
- Server-side time/size limits;
- Client heap and network bytes.

Do not measure only the first page and conclude the whole search is fast. For bulk syncs, key metrics are total snapshot completion duration and entries/second.

### There Is No Single Optimal Page Size

- Small pages: less payload per response, more round trips.
- Large pages: fewer round trips, larger responses, higher heap/network cost, and risk of hitting server limits.
- Page size must be tested with realistic entry sizes and real network latency.

Paging does not automatically provide snapshot isolation while the directory changes. If entries update while the client steps through pages, results may not reflect a single point in time. Benchmarks and data syncs need appropriate watermarks/change tracking or reconciliation.

If the server returns referrals or partial results, never count the traversal as complete. Verify cookies and final page status per your API/provider.

## 10. Search Limits, Referrals, and Replication

### 10.1. Size/Time Limits

Directory servers can enforce size or time limits. A search truncated at 1,000 entries cannot be reported as returning all 20,000 entries.

Record:
- Client count limit;
- Server size/time limit;
- LDAP result code;
- Actual entries received;
- Any partial results or exceptions.

Never disable production limits just to benchmark; test workloads under expected operational limits.

### 10.2. Referrals and Naming Contexts

If a search hits referrals, the client may have to connect to other servers/naming contexts, altering latency and potentially requiring different credentials/ACLs.

Run scenarios separately:
- Referrals disabled/returned;
- Referrals followed if allowed by the app;
- Naming context hosted on the same server;
- Naming context hosted on a different server.

Do not blend latencies across these scenarios into one number if production enforces a specific referral policy.

### 10.3. Replicas and Read-After-Write

When reading from replicas, replication lag can cause a read immediately after a successful write to miss the update. Load tests should determine:
- Whether writes hit primary or replica;
- Which nodes handle reads;
- Steady-state replication lag;
- Whether read-after-write requires strong consistency;
- Whether failovers alter latency/error rates.

Never compare a single-node run against a multi-replica run and attribute differences solely to application code.

## 11. Repeatable Load-Testing Workflow

Each test run should follow clear phases:

```mermaid
flowchart LR
    A["Prepare environment"] --> B["Validate dataset + ACL"]
    B --> C["Smoke test"]
    C --> D["Warm-up"]
    D --> E["Baseline"]
    E --> F["Ramp-up"]
    F --> G["Steady-state"]
    G --> H["Stress / saturation"]
    H --> I["Recovery"]
    I --> J["Analyze + compare"]
```

### Step 1 — Preparation

- Document directory, JDK, Spring LDAP, and application versions;
- Document schema, indexes, ACLs, bind identities, topology, and server limits;
- Import dataset and verify entry counts;
- Verify filters, result counts, and expected authorization;
- Verify TLS and pooling;
- Synchronize clocks across load generator, app, and directory server.

### Step 2 — Smoke Test

Run a few requests for each operation. Confirm:
- Queries use intended base/scope/filters;
- Result counts are right;
- ACLs behave properly;
- Writes touch only test fixtures;
- No mapping errors occur;
- No unexpected referrals/partial results appear.

Never launch heavy load before the smoke test passes cleanly.

### Step 3 — Warm-Up

Warm-up stabilizes JVM JIT, connection pools, TLS sessions, and server caches. Never include warm-up data in steady-state measurements.

Measure cold-start separately if production needs restart recovery benchmarks.

### Step 4 — Baseline

Run low load long enough to capture baseline metrics:
- Throughput;
- p50/p95/p99;
- Error rate;
- Result cardinality;
- Client/server CPU;
- Pool wait and connection counts.

### Step 5 — Ramp-Up and Steady-State

Step up concurrency in stages. After each step:
- Wait for metrics to stabilize;
- Record throughput/latency/errors;
- Inspect pool and server resources;
- Verify result counts;
- Stop if safety thresholds are breached.

Steady-state must run long enough to expose growing queues, GC pressure, connection leaks, and server resource exhaustion. Brief tests lasting a few seconds rarely catch these issues.

### Step 6 — Stress, Spike, and Soak

- **Stress:** push load until SLOs fail or resources saturate.
- **Spike:** apply sudden load bursts to observe queueing and recovery.
- **Soak:** sustain steady load over long periods to catch leaks, connection exhaustion, heap growth, and replication drift.

Not every release needs all three; choose based on changes and risk.

### Step 7 — Recovery

Drop load back to low levels and observe:
- Whether queues drain completely;
- Whether pools recover;
- Whether error rates return to baseline;
- Whether server CPU/IO pressure subsides;
- Whether replicas catch up.

Recovery behavior is part of capacity planning.

## 12. Defining Pass/Fail Thresholds

No single latency threshold fits all LDAP deployments. Set SLOs from business requirements and environment baselines.

Example test policy (illustrative only):

| Metric | Example Threshold |
| --- | --- |
| p95 exact lookup | Under 150 ms |
| p99 exact lookup | Under 400 ms |
| Steady-state error rate | Under 0.5% |
| Unexpected partial results | 0 |
| Missing required attributes | 0 |
| Result count mismatch | 0 |
| Pool borrow timeouts | 0 |
| Write correctness | 100% fixture accuracy |
| Post-stress recovery | Return to baseline within 2 minutes |

Never copy illustrative thresholds to production without evaluating real RTT, servers, datasets, SLOs, and timeouts.

### Regression Comparisons

When comparing version A against version B:
- Use the same dataset seed;
- Same workload mix;
- Same bind identity/ACLs;
- Same server node/topology;
- Same pool sizes/timeouts;
- Same warm-up and steady-state durations;
- Repeat runs if variance is high;
- Compare p95/p99 and error rates, not averages alone;
- Record confidence/variability when available.

If indexes or ACLs changed, test conditions changed; report that separately instead of attributing everything to application code.

## 13. Bottleneck Analysis

| Symptom | Likely Cause | How to Investigate |
| --- | --- | --- |
| Latency rises, pool wait rises, server idle | Pool too small or connections leaked | Check active/idle/waiters and close lifecycle |
| Pool wait low, server CPU high | Expensive queries/indexes/ACLs or excessive concurrency | Inspect server op stats and index diagnostics |
| Server CPU low, latency high | Network RTT, TLS, referrals, or backend IO | Check network traces, server logs, storage metrics |
| Exact lookup fast, subtree search slow | Low-selectivity filter or missing index | Check query selectivity and index config |
| Search latency steady, end-to-end slow | Mapping, serialization, app queues, or GC | Use app profiler, heap, GC, thread pool stats |
| p50 steady yet p99 spikes | Queueing, lock contention, GC pauses, hot partitions | Inspect histograms, thread dumps, GC logs |
| Error 49 rises | Bind credentials/rotation or account state | Check bind metrics and secret versions |
| Error 50 rises | ACLs mismatch workload | Inspect bind identity and ACL logs |
| Partial results/referrals rise | Naming context/topology or referral policy | Check referral logs and search completion |
| Fewer results than expected | ACLs, filters, replica lag, or broken dataset | Check expected counts, bind identity, replication |
| Writes slow down after adding indexes | Index maintenance and write amplification | Measure write latency and index/storage metrics |
| Latency drifts up during soak test | Leaks, pool exhaustion, heap growth, or server leaks | Track connection counts, GC, open contexts, server resources |

Never optimize from a single metric. Enlarging the pool might cut pool wait while saturating the server and worsening p99.

## 14. Capacity, Backpressure, and Retries

Once you find the saturation point, set application limits below it to leave headroom for bursts and background work.

- Bound concurrent LDAP operations;
- Use bounded executors/queues;
- Configure connect/read/search timeouts;
- Bound result size and page size;
- Never retry infinitely;
- Retry only idempotent operations or use duplicate-write protection;
- Use exponential backoff with jitter to prevent retry storms;
- Distinguish transient errors from invalid credentials/ACL errors;
- Isolate bulk sync workloads from latency-sensitive requests;
- Apply circuit breakers or load shedding per application policy when needed.

Retrying an operation that failed with code 49 or 50 will never succeed. It only adds load and log noise. On write timeouts, verify state before retrying because the server may already have committed the change while the response was lost.

## 15. Reporting Results

Save a full-context report for every run:

| Field | Example |
| --- | --- |
| Run ID | `ldap-load-2026-11-26-a` |
| Directory | Product/version/build |
| Topology | Primary + 2 read replicas |
| Schema/indexes | Schema revision and index profile |
| ACL identity | `app-reader-v3` / `app-writer-v2` |
| Dataset | 100,000 people, 5,000 groups, seed 42 |
| Client | JDK/Spring LDAP/app build |
| Pool | Max active, min idle, borrow timeout |
| Workload | Operation mix and selectivity |
| Concurrency | Ramp schedule and peak |
| Warm-up | Duration |
| Steady-state | Duration |
| Throughput | Operations/second |
| Latency | p50/p95/p99 per operation |
| Errors | Rates and LDAP result categories |
| Correctness | Result counts, partial results, write verification |
| Resources | App/server CPU, heap, GC, IO, connections |
| Deviations | Differences from production |
| Conclusion | Pass/fail, bottlenecks, and next actions |

Do not save dashboard screenshots alone. Store raw histograms/time series and test configs so future runs can compare apples to apples.

## 16. Common Pitfalls

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Testing with a few hundred entries and extrapolating | Ignores cardinality and selectivity | Build multi-scale datasets with realistic distributions |
| Binding as administrator | ACLs and result sets differ from the app | Use an equivalent service account and ACLs |
| Disabling ACLs for speed | Alters semantics and real server cost | Keep ACLs on; isolate ACL cost only in separate studies |
| Measuring only average latency | Hides tail latency | Report p50/p95/p99 and histograms |
| Measuring only the first page | Misses full traversal cost | Measure the entire cookie/page sequence |
| Counting partial results as success | Incomplete data yields misleadingly nice numbers | Record result codes and completeness |
| Raising pool size unboundedly | Can overload the directory | Tune pool/concurrency from saturation curves |
| Skipping warm-up | Mixes JIT/cache cold starts into steady-state | Separate warm-up and cold-start tests |
| Using raw DNs as metric tags | Explodes cardinality and leaks PII | Use operation/outcome/cardinality buckets |
| Load-testing only the server, skipping Spring | Ignores pooling, mapping, GC, and serialization | Measure both end-to-end and app boundaries |
| Running data imports during benchmarks | CPU/IO contention corrupts numbers | Separate preparation from measurement |
| Retrying every error | Amplifies load and hides auth/ACL bugs | Classify errors and bound retries |

## 17. Pre-Publication Results Checklist

- [ ] Directory product/version and topology documented.
- [ ] Schema, object classes, attribute syntax, and matching rules match target environment.
- [ ] Index profile verified and held constant across compared runs.
- [ ] ACLs and bind identity match the real application.
- [ ] Dataset exhibits representative cardinality, skew, and group/OU relationships.
- [ ] Dataset seed and generator version recorded.
- [ ] Workload mix and filter selectivity reflect real use cases.
- [ ] Query base, scope, filters, and attributes pinned.
- [ ] Paging measured across full result sets.
- [ ] Size/time limits, referrals, and partial results recorded.
- [ ] Warm-up, baseline, ramp, steady-state, and recovery phases separated.
- [ ] Throughput, p50/p95/p99, error rate, and result counts captured.
- [ ] Pool wait, connection counts, client/server CPU, heap/GC, and IO collected.
- [ ] DNs, UIDs, emails, and raw filters excluded from metric tags.
- [ ] Write tests mutate only fixtures and verify outcomes.
- [ ] Pass/fail gates grounded in SLOs.
- [ ] Report, raw metrics, and configs archived for reproducibility.

## 18. Self-Assessment Questions

**Question 1.** Why must load tests use the same bind identity type and ACLs as the application?  
**Answer:** ACLs can alter visible entries/attributes, permitted operations, and permission-check costs. An administrator account does not represent the application's service account.

**Question 2.** Why can a large dataset where every entry is identical still yield misleading results?  
**Answer:** It fails to reproduce real data skew, selectivity, group sizes, optional attributes, and OU distributions.

**Question 3.** Is low average latency enough to prove the system meets its SLO?  
**Answer:** No. You must inspect p95/p99, error rates, throughput, and correctness to catch tail latency issues.

**Question 4.** Do indexes always make LDAP faster?  
**Answer:** No. Indexes add storage and write/update costs; evaluate them against specific workloads and matching rules.

**Question 5.** Is timing only the first page sufficient for paged searches?  
**Answer:** No. Measure the full traversal, page count, total duration, result completeness, and resource usage.

**Question 6.** If a search returns fewer entries after enabling ACLs, is that a performance optimization?  
**Answer:** No, if business logic requires full results. Verify ACLs do not hide entries the caller is permitted to read.

**Question 7.** Why can increasing pool size worsen p99 latency?  
**Answer:** More concurrent connections can saturate directory CPU/IO or hit connection limits; cutting pool wait does not guarantee faster server execution.

**Question 8.** When is retrying an LDAP write dangerous?  
**Answer:** When the client timed out after the server may already have committed the change. Verify state or use idempotent/deduplicated operations before retrying.

## References

- [Spring LDAP — Configuration and ContextSource](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [OpenLDAP Administrator's Guide](https://www.openldap.org/doc/admin/)
