# Adding TLS, Pooling, Timeouts, and Metrics

Once a **Spring LDAP** application successfully looks up users and groups, the next step toward production readiness is securing the transport, bounding wait times, reusing connections sensibly, and measuring live behavior. A configuration that works for a single request will not necessarily survive high load: the LDAP server may restart, a firewall may drop idle connections, the pool may exhaust, or a TLS certificate may expire.

In **"Adding TLS, Pooling, Timeouts, and Metrics"** from the **Integrated Practice** chapter of **SPRING_LDAP**, we extend a directory lookup feature built on `LdapTemplate` by adding **LDAPS**, **`PoolingContextSource`**, **connect/read timeouts**, and **Micrometer metrics**. The lesson also covers testing, error handling, and security so the same principles apply when accessing entries via `LdapClient` or ODM. All operations must still respect proper LDAP DNs, schemas, filters, and access rights.

> **Lab scope:** use a test LDAP server, a read-only service account, and synthetic entries. Never use administrator accounts, real passwords, or fault injection against production LDAP. Timeout and pool-size numbers here are test defaults that must be tuned to your live environment metrics.

## 1. Objectives and Complete Architecture

Scenario: `GET /directory/users/{uid}` needs to look up the display name and email of a user under `ou=people,dc=example,dc=org`. Initially, an `LdapContextSource` connects without observability or pooling; we will add the operational layers:

```mermaid
flowchart TD
    A["REST/API or business service"] --> B["DirectoryLookupService"]
    B --> M["Micrometer Timer: latency and outcome"]
    M --> T["LdapTemplate"]
    T --> P["PoolingContextSource"]
    P --> V["Validator + pool limits"]
    V --> C["LdapContextSource"]
    C --> J["JNDI connect/read timeout"]
    J --> S["TLS certificate verification"]
    S --> L["Lab LDAP server"]
    P -.-> G["Micrometer Gauge: active / idle"]
    L -.-> H["Server-side: bind, sockets, errors, CPU"]
```

Upon completion, the application should satisfy:

| Requirement | Verification Evidence |
|---|---|
| Proper TLS | Connects with a valid certificate; fails if CA or hostname is invalid |
| Working pool | Contexts are borrowed and returned; active/idle counts move properly under load |
| Resource limits | When load exceeds capacity, requests queue or fail within a bounded wait instead of opening unbounded connections |
| Effective timeouts | Connect/read timeouts terminate simulated stall scenarios cleanly |
| Accurate data | Lookup uses a safe filter, returns the exact entry, and handles missing attributes |
| Useful metrics | Tracks latency, success/error counts, and active/idle gauges without placing UIDs or passwords in labels |
| Recovery | Stale contexts are evicted; queries resume when the server comes back |
| Security | No secrets logged, no TLS verification bypass, no multi-identity user-bind pooling |

### Test Data and Permissions

Assume the lab LDAP already has base `dc=example,dc=org`, branch `ou=people`, and entries such as:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyễn
sn: Nguyễn
mail: an.nguyen@example.org
```

The service account `cn=app-reader,ou=services,dc=example,dc=org` needs read permission only for the queried attributes. This lab performs no add/delete/modify operations, so no write permission is needed.

## 2. Preparing Dependencies, Endpoints, and Certificates

A compatible Spring project needs the following components:

- **Spring LDAP Core** for `LdapContextSource`, `LdapTemplate`, and query builders.
- **Spring LDAP pooling** along with the Commons Pool dependency matching your version. The Java example below uses `org.springframework.ldap.pool.factory.PoolingContextSource` (Commons Pool 1 family); the constructor taking `ContextSource` was introduced in Spring LDAP 4.1. Projects using `org.springframework.ldap.pool2.factory.PooledContextSource` (Commons Pool 2) must adapt the configuration API, not just the import statement.
- **Micrometer Core** for `Timer` and `Gauge`. If using Spring Boot Actuator and Prometheus, configure the corresponding project dependencies.
- **JUnit 5** and a lab LDAP server for integration testing.

Do not pick library versions incompatible with your Spring/JDK baseline. Inspect **your own project's** dependency tree when applying sample code. This lesson describes implementation patterns; it does not ship a pre-compiled Maven/Gradle project.

### How LDAPS Differs from Plain LDAP

`ldap://host:389` is typically an unencrypted LDAP connection by default. `ldaps://host:636` establishes TLS when opening the connection, before any credentials are sent. StartTLS upgrades a plain LDAP connection to TLS through a separate handshake; switching protocols cannot be done merely by changing the URL.

We choose **LDAPS** for this lab so the TLS lifecycle is clear. Illustrative properties:

```properties
app.ldap.url=ldaps://ldap-lab.example.org:636
app.ldap.base=dc=example,dc=org
app.ldap.bind-dn=cn=app-reader,ou=services,dc=example,dc=org
# app.ldap.bind-password must be supplied via secret manager or runtime environment.
```

**Certificate trust workflow:**

1. Obtain the CA certificate or server certificate from the lab LDAP administrator via a trusted channel.
2. Verify the DNS name, validity period, trust chain, and fingerprint through an independent source; **never** blindly import a certificate fetched from an unverified endpoint.
3. Configure a JVM truststore containing the appropriate CA, or use the default truststore if the CA is already trusted by the JVM.
4. Test connecting with the exact hostname; test connecting to a mock server with an invalid certificate to confirm the app **rejects it safely**.

Example of importing a **verified** CA into a test truststore:

```bash
keytool -importcert \
  -alias ldap-lab-ca \
  -file ldap-lab-ca.pem \
  -keystore ldap-lab-truststore.p12 \
  -storetype PKCS12
```

In a test environment, the JVM can be pointed to it via `-Djavax.net.ssl.trustStore=/path/to/ldap-lab-truststore.p12` and `-Djavax.net.ssl.trustStoreType=PKCS12`. Supply the truststore password via a secure secret mechanism; avoid passing passwords directly in commands that end up in shell history or process arguments. Some setups use the JVM's default truststore and need no separate file.

**Never** install a custom `TrustManager` that accepts all certificates, disable hostname verification, or fall back to unencrypted LDAP just to make tests pass.

## 3. Distinguishing Three Types of Timeouts

Place each timeout where it belongs:

| Timeout Type | Sample Configuration | Meaning |
|---|---|---|
| TCP connect timeout | JNDI `com.sun.jndi.ldap.connect.timeout` | Bounds time spent establishing a connection to the endpoint |
| LDAP read timeout | JNDI `com.sun.jndi.ldap.read.timeout` | Bounds waiting for a response/read in JNDI provider LDAP operations |
| Pool borrow wait | `PoolingContextSource#setMaxWait(...)` | Bounds waiting for an available context when the pool is exhausted and waiting is permitted |

For example, set connect = **2,500 ms**, read = **4,000 ms**, and pool wait = **1,000 ms**. These numbers **do not form a strict 7.5-second total SLA**: a request may execute multiple operations, run validation before borrowing, and the provider read limit does not equal an overall business deadline. The HTTP layer also needs an outer deadline/timeout.

JNDI `connect.timeout` and `read.timeout` are environment properties **of the JNDI LDAP provider**. If you switch providers or connection mechanisms, check their specific timeout settings. `maxWait` does not cap how long an LDAP search runs on the server.

When a timeout occurs, identify the exact phase:

```text
Request
  ├── waiting for pool          -> pool wait timeout
  ├── opening TCP / TLS / bind  -> connect/TLS/bind failure
  ├── sending LDAP search
  └── waiting for response      -> read timeout / LDAP server limit
```

If an LDAP **write** times out after being sent, the server may have applied the change already. Never retry blindly. This lab uses read-only operations to measure recovery safely.

## 4. Java Config: `LdapContextSource` with LDAPS and Timeouts

Java 17+ example using Spring LDAP 4.1+:

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool.factory.PoolingContextSource;
import org.springframework.ldap.pool.validation.DefaultDirContextValidator;

@Configuration
public class LdapProductionLikeConfig {

    @Bean("rawLdapContextSource")
    LdapContextSource rawLdapContextSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("app.ldap.url"));
        source.setBase(env.getRequiredProperty("app.ldap.base"));
        source.setUserDn(env.getRequiredProperty("app.ldap.bind-dn"));
        source.setPassword(env.getRequiredProperty("app.ldap.bind-password"));

        // Do not stack JNDI native pooling on top.
        source.setPooled(false);
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout",
                env.getProperty("app.ldap.connect-timeout-ms", "2500"),
                "com.sun.jndi.ldap.read.timeout",
                env.getProperty("app.ldap.read-timeout-ms", "4000")
        ));
        return source;
    }

    @Bean
    PoolingContextSource poolingContextSource(
            @Qualifier("rawLdapContextSource") LdapContextSource raw) {
        PoolingContextSource pool = new PoolingContextSource(raw);

        // Lab values; measure in practice for proper sizing.
        pool.setMaxActive(8);              // Limit per read/write group.
        pool.setMaxTotal(12);              // Overall active limit.
        pool.setMaxIdle(4);                // Max idle contexts per group.
        pool.setMaxWait(1_000L);           // Max borrow wait of 1 second.

        pool.setDirContextValidator(new DefaultDirContextValidator());
        pool.setTestOnBorrow(true);
        pool.setTestWhileIdle(true);
        pool.setTimeBetweenEvictionRunsMillis(60_000L);
        pool.setMinEvictableIdleTimeMillis(180_000L);
        return pool;
    }

    @Bean
    LdapTemplate ldapTemplate(PoolingContextSource pool) {
        return new LdapTemplate(pool);
    }
}
```

Additional `application.properties` example:

```properties
app.ldap.connect-timeout-ms=2500
app.ldap.read-timeout-ms=4000
```

Truststore paths and secrets are configured **outside** source code. In Spring Boot, `app.ldap.bind-password` should be loaded through the runtime environment's secret mechanism or corresponding security configuration.

**Explaining the design choices:**

- `source.setPooled(false)` disables *native JNDI connection pooling*; `PoolingContextSource` provides a separate pool with richer validation and limits.
- `getReadOnlyContext()` and `getReadWriteContext()` can use **separate pool groups**. `maxActive` applies per group; `maxTotal` caps total active contexts across this pool. Do not confuse one JVM's limit with total cluster connections across multiple replicas.
- `testOnBorrow=true` reduces the chance of handing a stale context to a request, at the cost of an extra LDAP check on the hot path. `testWhileIdle` is effective only when an eviction runner is configured.
- Calling `close()` on a pooled wrapper typically **returns the context to the pool** instead of immediately closing the socket. Failing to return contexts can exhaust the pool even when the server is healthy.
- Query inputs must still go through a safe builder; pooling does not replace filter escaping, ACLs, schemas, or business-layer authorization.

`DefaultDirContextValidator` checks a context with a lightweight LDAP operation. If the bind DN lacks read permission on the default validation target, validation may flag a healthy connection as invalid; adjust the validation check to match your lab schema and ACLs. Never use pool validation as a substitute for re-authenticating user passwords.

## 5. Writing a Timed Lookup Operation

To obtain actionable telemetry, measure the entire `LdapTemplate.search(...)` call with a **Micrometer `Timer`** tagged with `success`/`failure`. Use `LdapQueryBuilder` so `uid` cannot turn into a wildcard or alter the filter structure.

```java
import java.util.List;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;
    private final MeterRegistry registry;
    private final Timer successTimer;
    private final Timer failureTimer;

    public DirectoryLookupService(
            LdapTemplate ldapTemplate, MeterRegistry registry) {
        this.ldapTemplate = ldapTemplate;
        this.registry = registry;
        this.successTimer = timer("success");
        this.failureTimer = timer("failure");
    }

    private Timer timer(String outcome) {
        return Timer.builder("ldap.lookup.duration")
                .description("End-to-end directory lookup via LdapTemplate")
                .tag("operation", "find_by_uid")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);
    }

    public List<String> findCommonNames(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Timer.Sample sample = Timer.start(registry);
        boolean ok = false;
        try {
            LdapQuery q = query()
                    .base("ou=people")
                    .where("uid").is(uid);

            List<String> results = ldapTemplate.search(
                    q, (AttributesMapper<String>) attrs ->
                            attrs.get("cn") == null
                                    ? null
                                    : (String) attrs.get("cn").get());
            ok = true;
            return results;
        } finally {
            sample.stop(ok ? successTimer : failureTimer);
        }
    }
}
```

In this example, the lookup measurement spans **from just before calling `LdapTemplate` until it returns or throws**; the metric includes borrowing/returning the context, validation, and result mapping—not solely LDAP server search latency. If `cn` is absent, the sample mapper returns `null`; a production API should define explicitly how missing fields are represented (DTO, `Optional`, or data error).

`Timer` records count, total time, and histogram buckets for percentiles depending on your monitoring backend. The `finally` block ensures failures are timed too. Note that the invalid-`uid` check at the top runs **before** `Timer.Sample`: if you want to count input-validation failures, emit a separate metric at the API layer or move the timer start to match your measurement goal.

**Never use UIDs, DNs, raw filters, passwords, or emails as metric labels.** Stick to a small finite tag set such as `operation=find_by_uid` and `outcome=success/failure`. To distinguish network, TLS, bind, or pool-exhaustion errors, map exceptions into a fixed set of categories rather than putting `exception.getMessage()` into a tag.

## 6. Measuring Pool State with Micrometer `Gauge`

Application latency alone does not tell you how many contexts the pool currently holds. In this lesson's `PoolingContextSource` API, `getNumActive()` and `getNumIdle()` report counts at observation time. Use a Micrometer `Gauge` to sample them:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.pool.factory.PoolingContextSource;

@Configuration
public class LdapMetricsConfiguration {
    @Bean
    MeterBinder ldapPoolMeters(PoolingContextSource pool) {
        return registry -> {
            Gauge.builder("ldap.pool.active", pool,
                            PoolingContextSource::getNumActive)
                    .description("Borrowed LDAP contexts")
                    .tag("pool", "service")
                    .register(registry);

            Gauge.builder("ldap.pool.idle", pool,
                            PoolingContextSource::getNumIdle)
                    .description("Idle LDAP contexts")
                    .tag("pool", "service")
                    .register(registry);
        };
    }
}
```

In a Spring Boot app with Micrometer/Actuator configured, `MeterBinder` beans are typically registered automatically; in plain Spring, invoke `bindTo(registry)` via your metrics initialization setup. Never register duplicate meters with identical names and tag sets across reloads.

A `Gauge` captures a **point-in-time snapshot** and does not count every idle-to-active transition between scrapes. To measure **context borrow wait time** accurately, instrument the pool borrow point or wrap `ContextSource` with a decorator and inspect pool stats—do not mechanically infer borrow latency from `ldap.lookup.duration`.

Key metrics to monitor together:

| Metric | Role | Operational Alert Signal |
|---|---|---|
| `ldap.lookup.duration` | Count and latency histogram for LDAP lookups | Rising p95/p99, especially for failure outcomes |
| `ldap.pool.active` | Number of currently borrowed contexts | Continuously pinned at cap or failing to drop as traffic falls |
| `ldap.pool.idle` | Number of idle contexts | Stuck at 0 while requests wait on the pool |
| Error rate by category | TLS, bind, search, timeout, pool exhaustion | Sudden spike after deploy or secret/cert rotation |
| Server-side binds/s and open connections | Session setup cost and server resources | Excessive cluster-wide connection count |
| CPU, memory, GC | App and LDAP server resource health | Enlarging the pool may simply shift the bottleneck to the server |

Track active/idle **per instance** and sum the connection budget across the whole cluster. A `maxTotal=12` per replica does not cap 10 replicas at 12 total connections.

## 7. Verifying Step by Step Without Changing Multiple Variables at Once

If you enable TLS, pooling, timeouts, and metrics all at once and observe p95 shift, you will not know which change caused it. In this integrated lab, roll out in stages and record metrics at each step:

| Stage | Change | What to Measure |
|---|---|---|
| A — baseline | Only `LdapContextSource` and lookup on the defined lab | Success/failure counts, latency, sockets/binds |
| B — TLS | Enable LDAPS and proper truststore, keep workload fixed | TLS handshake, certificate errors, p50/p95 |
| C — timeouts | Add connect/read timeouts, pool still off | How errors terminate when connection drops or server stalls |
| D — pooling | Wrap context source with `PoolingContextSource` | p95, bind rate, active/idle, errors under pool exhaustion |
| E — validation | Enable `testOnBorrow` and idle eviction | Stale context error rate, validation overhead, latency |
| F — metrics | Add timers/gauges, rerun the same workload | Instrumentation overhead, observable telemetry |

**Keep comparisons consistent:** same DN, same filter, same expected results, same LDAP server, same entry count, same ACLs, and same TLS settings when isolating pool impact under identical traffic patterns. Stages A–F represent a **rollout plan**; comparing stage A without TLS directly to stage F with TLS is not a pure pooling benchmark.

**Hypothetical** results table for practicing metric interpretation only:

| Metric at 100 lookups/s | No Pool, LDAPS On | Pooled + Validation |
|---|---:|---:|
| p50 lookup | 28 ms | 11 ms |
| p95 lookup | 86 ms | 39 ms |
| Errors | 0.2% | 0.2% |
| New connections/binds per second | 100 | 3 |
| Average open LDAP connections | 5 | 10 |

Percentage p95 improvement in this hypothetical table:

\[
\frac{86 - 39}{86}\times100\% \approx 54.7\%.
\]

This **does not** mean pooling always speeds up lookups by 54.7%. When searches are server-bound, connection savings may be modest; when a pool saturates, p99 can worsen. Measure repeatedly and watch CPU and server connections alongside latency.

## 8. Testing Timeouts, Stale Contexts, and Security

Run fault injection strictly against the lab LDAP server:

1. **Happy path:** valid CA, read-authorized service account, `findCommonNames("an.nguyen")` returns one name; `ldap.lookup.duration` records `success`.
2. **Invalid certificate:** endpoint/certificate untrusted by JVM or mismatched hostname; app must **reject the connection** and never fall back to cleartext LDAP.
3. **Connect failure:** test endpoint refusing connections or intentionally blackholed route; observe connect timeout per provider behavior. Connection refused may return immediately rather than waiting the full timeout.
4. **Read timeout:** mock LDAP server accepting TCP connections without sending responses, or simulated slow server; verify read timeout triggers. Never generate abnormal load against production.
5. **Pool exhaustion:** in the lab, hold borrowed contexts until hitting the limit; the next request should wait up to `maxWait` and fail appropriately. Release each context via `close()` and verify active count drops.
6. **Idle stale:** restart the lab LDAP server while idle contexts sit in the pool; the next query should detect the broken context, evict it, and recover once the server returns, possibly failing a few requests during transition.
7. **ACL denial:** use a read-only DN to attempt a forbidden operation on a **lab entry**; verify permission errors are not mistaken for socket failures and no privilege escalation occurs.
8. **Missing entry:** look up a non-existent `uid`; an empty result is neither a TLS error nor a server failure.

### Sample Test Observation Table

| Scenario | Timer Outcome | Pool Signal | Result to Record |
|---|---|---|---|
| Entry found | success | active rises briefly, then drops | Correct data returned |
| Entry not found | success if API returns empty list | Context returned normally | Entry absent, not a system error |
| Invalid certificate | failure | Cannot create valid context | TLS failure classified |
| Pool exhausted | failure | active at cap, idle low | Wait duration and exception type |
| Server restart | failure during outage window | Stale contexts evicted / recreated | Recovery duration |
| `uid` contains `*` | success if query is valid | Pool behavior unchanged | Equality filter does not broaden to wildcard |

Do not expect an exact fixed count of errors after a restart; it depends on timing, validator config, timeout length, and server recovery speed.

## 9. Automated Testing and Resource Management

**Unit tests** can verify that the service uses `LdapQueryBuilder` with special characters, tags metric outcomes properly when the template throws, and reads timeouts from properties. **Integration tests** prove real TLS handshakes, real LDAP binds, read permissions, and pool lifecycles behave as expected.

Useful integration test assertions:

```java
// JUnit 5 pseudocode: requires @SpringBootTest or a lab-configured context.
@Test
void lookupReturnsDataAndReturnsContextToPool() {
    List<String> names = directoryLookupService
            .findCommonNames("an.nguyen");

    assertEquals(List.of("An Nguyễn"), names);
    assertEquals(0, poolingContextSource.getNumActive());
    // Idle count depends on configuration, validator, and sampling time.
}

@Test
void queryWithWildcardDoesNotBroadenEqualityFilter() {
    List<String> result = directoryLookupService.findCommonNames("*");
    // Lab fixture has no literal uid="*", so result is empty.
    assertTrue(result.isEmpty());
}
```

These are **assertion patterns**, not a complete JUnit file: you must add JUnit imports, inject `directoryLookupService` and `poolingContextSource`, and start the lab LDAP server before running. If concurrent tasks are running, `getNumActive()` across the pool will not necessarily be 0; when asserting pool gauges, isolate the test environment and synchronize sampling points.

If you ever acquire a JNDI context directly, always close it in a `finally` block:

```java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public void inspectBase(ContextSource source) throws Exception {
    DirContext ctx = source.getReadOnlyContext();
    try {
        ctx.getAttributes("", new String[]{"objectClass"});
    } finally {
        ctx.close(); // With pool wrapper: returns resource to pool.
    }
}
```

If a direct JNDI search returns a `NamingEnumeration`, close the enumeration as well. `LdapTemplate` normally handles context lifecycles for standard operations. Never retain a wrapper after `close()` or share an active context across threads.

During testing, **never log passwords in logs, traces, or metrics**. Never use the service connection pool to authenticate individual end users with dynamic principals/credentials; keep user binds separate so one user's session is never reused by another.

## 10. Deployment Checklist and Completion Criteria

| Category | Acceptance Question | Expected State |
|---|---|---|
| Endpoint | Are the exact FQDN and LDAPS port specified? | Clear URL; no production endpoint hard-coded for labs |
| Certificate | Does the truststore trust the right CA and verify hostname? | Invalid certificates reject connections |
| Secrets | Does the service DN have least privilege and a securely supplied password? | Absent from repository and logs |
| Pooling | Is Spring pooling intentionally chosen with native JNDI pooling off? | No accidental double-pooling |
| Capacity | Are `maxActive`, `maxTotal`, and `maxIdle` backed by measurements? | Active/idle observable; no unbounded connections |
| Validation | Can the validator read the check target and run when idle? | Stale contexts evicted per policy |
| Timeouts | Are connect, read, and borrow wait distinguished? | Failures bounded within proper limits |
| Query | Are base DN, filter, attribute mapping, and ACLs right? | Finds exact entry; no LDAP injection |
| Metrics | Are success/failure timers and active/idle gauges wired? | Dashboard shows p95, errors, and pool health |
| Recovery tests | Have restart, timeout, and bad-cert scenarios been tested in lab? | Recorded failure evidence and recovery time |
| Lifecycle | Are contexts/`NamingEnumeration` closed on failure? | No active-pool leaks |
| Multiple replicas | Is the cluster-wide connection budget calculated? | Does not exceed LDAP server capacity |

### Integrated Practice Exercises

1. Stand up a lab LDAP containing `uid=an.nguyen`. Configure LDAPS and a valid CA certificate; run the first lookup and verify the returned data.
2. Set both JNDI timeouts to values observable in the lab; simulate connect/read timeouts and record the root exceptions.
3. Enable `PoolingContextSource` and inspect `getNumActive()`/`getNumIdle()` under 1, 4, and concurrent requests.
4. Register `ldap.lookup.duration`, `ldap.pool.active`, and `ldap.pool.idle`, then read the metrics from your Micrometer backend.
5. Run an A/B test with identical LDAPS, filter, and workload with pooling off vs. on; record p50/p95, binds/s, errors, and open server connections.
6. Restart the lab LDAP while idle contexts sit in the pool, test borrow validation, and measure recovery time.
7. Write a short report covering configuration, measurements, identified risks, tuning recommendations, and bad-certificate rejection evidence.

### Self-Check Questions

1. Why can't pool `maxWait` replace `com.sun.jndi.ldap.read.timeout`?
2. Why must LDAPS still verify the trust chain and hostname?
3. If `ldap.pool.active` stays pegged at the ceiling, should you immediately increase pool size without measuring the LDAP server?
4. Which phases does a `Timer` wrapping `LdapTemplate.search` capture, and which cannot be inferred from it alone?
5. Why can't a `Gauge` report every borrow/return event happening between scrapes?
6. When the LDAP server restarts, what does `testOnBorrow` help with, and does it guarantee zero failed requests?
7. Why must `uid` and `password` never appear in Micrometer labels?
8. When scaling out replicas, why must you compute the cluster-wide total LDAP connection budget?

**Conclusion:** a production-ready Spring LDAP integration combines **verified TLS**, **bounded pooling with validation**, **properly layered timeouts**, and **metrics capturing both latency and failures**. Enabling options alone is not enough: verify them against a lab LDAP server, measure under load, observe recovery from stale contexts, and protect credentials. Once those conditions are met, you have real evidence to tune pools and handle incidents safely.

### References

- [Spring LDAP Reference — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP API — PoolingContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool/factory/PoolingContextSource.html)
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Oracle JNDI — LDAP Connection Creation and Timeout](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html)
- [Oracle JNDI — Setting Read Timeout](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
