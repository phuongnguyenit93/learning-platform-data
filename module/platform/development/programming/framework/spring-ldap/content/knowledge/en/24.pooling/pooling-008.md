# Measuring Pooling Effectiveness Before and After Configuration

When integrating **Spring LDAP**, enabling pooling can reduce the cost of opening TCP connections, performing TLS handshakes, and re-binding a service account before each query. However, the decisive operational question is: **how much did pooling improve performance, under what kind of load, and did it increase errors or held resources?** Answering this requires a controlled measurement rather than observing a single request running faster.

This lesson belongs to the **Pooling** chapter of the **SPRING_LDAP** module. We will design a before/after test for LDAP operations using `ContextSource` and `LdapTemplate`, understand metrics for latency, throughput, bind counts, and active/idle connections, see how to measure with Java/Micrometer, and learn how to interpret results. These principles also apply when an application uses `LdapClient` or ODM through Spring LDAP's context source. Tests must keep DNs, schemas, filters, access permissions, TLS, and data identical so observed differences truly relate to pooling.

## 1. Define a Hypothesis Before Benchmarking

For example, an internal API frequently looks up a user's display name and groups from LDAP using the same service account. Without a pool, each request may create a new context/connection and repeat TCP/TLS/bind. With a pool, subsequent requests can borrow a valid, already-authenticated context.

A concrete hypothesis might be:

> At the same 200 LDAP lookups/second, enabling pooling will reduce operation p95 latency by at least 20% and decrease new connections/binds, without increasing the error rate or exceeding the LDAP server's connection budget.

This is a **hypothetical test target**, not a default speedup guaranteed by Spring LDAP. Results depend on network, TLS, the LDAP server, filter types and data, replica count, pool size, idle timeout, and whether validation generates additional LDAP searches.

Pooling optimizes **connection setup and management overhead**, not entry caching. A poorly filtered or unindexed search may still be slow after enabling a pool.

### Two Configurations to Compare

| Test group | Context source | Purpose |
|---|---|---|
| **A — baseline** | `LdapContextSource` with pooling disabled at the layer being measured | Measure context acquisition and LDAP operation cost without reuse under the chosen mechanism |
| **B — pooling** | Same underlying source wrapped in a bounded context pool with explicit validation policy | Measure the impact of context reuse |

For a clean comparison, avoid accidentally leaving **JNDI native connection pooling** enabled in the baseline or stacking JNDI pooling with `PoolingContextSource` in configuration B. If the goal of the test is to compare **JNDI native pooling**, design a separate A/B test, keeping in mind that JNDI pooling is JVM-scoped and connection reuse eligibility depends on the provider, TLS protocol, and authentication.

## 2. Separating Components of Latency

A call to `LdapTemplate.search(...)` can involve:

```text
Request starts
    |
    |-- wait to borrow context from pool (if pool is exhausted)
    |-- acquire / create context: may open TCP, TLS, bind
    |-- send LDAP search request
    |-- LDAP server evaluates filter, queries index, returns entries
    |-- read results, map via AttributesMapper
    |-- close resources and return context
    |
Request completes
```

Three measurement layers need to be separated:

1. **Operation latency (`end-to-end LDAP operation`):** from right before calling the template until returning results or throwing an exception; typically includes acquiring/returning the context and data mapping.
2. **Context acquisition latency:** time measured around `ContextSource.getReadOnlyContext()` or `getReadWriteContext()`. With a lazy-connecting provider, this call may not capture all connect/TLS/bind costs.
3. **LDAP server-side latency:** server processing of search/modify. This cannot be deduced accurately from a single client-side timer; use server logs/metrics when possible.

Key distinction: if template p95 rises while server-side search processing p95 stays low, the cause may lie in pool borrow queues, the network, or client-side mapping. If server-side p95 rises alongside it, inspect filters, indexes, and load on LDAP.

### Core Metrics

| Metric | Unit | What it answers |
|---|---|---|
| p50, p95, p99 of LDAP operation | ms | How are typical requests and the slowest tail affected? |
| Successful throughput | ops/second | Does the pool help serve more work under the same resource limits? |
| Error and timeout rate | % and count | Did the speedup introduce failures, stale connections, or pool exhaustion? |
| Context borrow wait time | ms | Has the pool become a new bottleneck? |
| Active/idle contexts, waiting requests | count | Does the pool have enough capacity or is it holding too many idle contexts? |
| New TCP connections and new LDAP binds | count/second | Did session creation overhead actually drop? |
| Open LDAP connections | count | How many resources are the application and LDAP server holding? |
| CPU, memory, GC on app and LDAP server | %, MB, count | Where was cost saved, and was load shifted elsewhere? |
| Recovery time after restart/idle | ms, first errors | Does the pool handle stale contexts properly? |

**Do not conclude from throughput alone.** If you simultaneously increase thread count, result sizes, or replicas, higher throughput may reflect a different workload rather than pooling. For fixed-rate benchmarks, prioritize comparing latency, errors, and resources under identical load; for max-capacity benchmarks, step up load incrementally and report limits alongside test conditions.

## 3. Designing an A/B Test for Comparable Results

### Hold Non-Pooling Variables Constant

| Component | Requirement when comparing A with B |
|---|---|
| LDAP server and data | Same endpoint, schema, indexes, directory size, and replication state |
| Query | Same base DN, search scope, filter, size/time limits, pagination, and requested attributes |
| Identity | Same service DN and permissions; do not mix per-request user binds into the service pool |
| Network and TLS | Same deployment topology, LDAPS/StartTLS, trust store, and certificates |
| Application | Same JVM, Spring LDAP version, mapper, heap, CPU, thread count, and replica count |
| Load | Same username sample, request distribution, arrival rate, concurrency, and run duration |
| Measurement | Same tooling, percentile calculation method, metric labels, and collection window |
| Configuration | Document pool limits, validation, eviction, timeouts, and the pooling mechanism used |

To avoid interference from caches, JIT compilation, and leftover connections in the JVM, run **two separate processes/deployments** for A and B. If using native JNDI pooling, flipping a property at runtime may not produce a clean measurement because the pool/provider lives at the process level.

### Benchmark Sequence

1. **Define a standard workload:** for instance, looking up `cn` by `uid` and fetching a user's groups, using test data with a hit/miss ratio similar to production.
2. **Define load tiers:** low load, normal load, peak load, and burst. Specify requests/second or concurrency explicitly, as the two are not equivalent.
3. **Start under identical conditions:** recreate deployments, wait for JVM and LDAP server stabilization; measure cold start separately.
4. **Warm-up:** run long enough for JIT, TLS sessions, and the pool to reach a relatively steady state. Never mix warm-up data into steady-state data.
5. **Measure each load tier long enough:** capture p50/p95/p99, throughput, errors, active/idle, wait time, binds/s, and CPU.
6. **Repeat A/B across multiple rounds:** alternate run order if possible (e.g., A–B–B–A) to reduce bias from server conditions shifting over time.
7. **Test recovery:** once steady-state data is collected, separately test long idle periods, dropped connections, and LDAP server restarts in the lab environment.
8. **Save conditions and raw metrics:** timestamp, versions, configs, dataset, workload code, and metric sources. Summary tables cannot replace raw measurement evidence.

You do not have to push every load tier until the server crashes. Stop the test if you hit lab safety limits or impact shared services.

## 4. Designing Workloads Matching Real LDAP Query Types

In a real system, different query types have distinct characteristics:

| Workload | Characteristics | Typical pooling impact |
|---|---|---|
| Unique `uid` lookup | Indexed filter, few entries, short LDAP search time | Connection overhead can represent a large fraction |
| User group lookup | Multiple queries/entries depending on schema and group size | Must also measure total LDAP commands issued |
| Broad search / poor filter | Returns many entries or takes long on server | Pooling benefit may be small compared to search duration |
| Entry modify | Has side effects; involves permissions and replication | Measure on lab data; never repeat writes blindly |
| User authentication | Binds with individual DN/credentials per login | Never reuse a bound session as proof of authentication |

Use a known set of test `uid`s and an input distribution resembling the real application. If every request looks up the exact same entry, server, filesystem, or directory index caches can make results overly optimistic. Conversely, generating purely random nonexistent DNs measures a workload unlike production.

**Separate authentication from lookups:** pooling benchmarks for a fixed service DN must not be implicitly applied to user binds. Verifying the right person's credentials on every login is a security boundary, even when it carries extra cost.

## 5. Example Configuration Toggling Two Modes for Testing

The example below illustrates choosing to **enable or disable the context pool** via a startup configuration property. It uses `org.springframework.ldap.pool.factory.PoolingContextSource` from the Commons Pool 1 API family. Some Spring LDAP versions use `org.springframework.ldap.pool2.factory.PooledContextSource` based on Commons Pool 2 with a different API; check your version and dependencies before deploying.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool.factory.PoolingContextSource;
import org.springframework.ldap.pool.validation.DefaultDirContextValidator;

@Configuration
public class LdapBenchmarkConfiguration {

    @Bean("rawContextSource")
    LdapContextSource rawContextSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("app.ldap.url"));
        source.setBase(env.getRequiredProperty("app.ldap.base"));
        source.setUserDn(env.getRequiredProperty("app.ldap.bind-dn"));
        source.setPassword(env.getRequiredProperty("app.ldap.bind-password"));
        source.setPooled(false); // Do not enable JNDI native pooling.
        return source;
    }

    @Bean("workloadContextSource")
    ContextSource workloadContextSource(
            @Qualifier("rawContextSource") LdapContextSource raw,
            Environment env) {
        boolean enabled = env.getProperty(
                "app.ldap.pool-enabled", Boolean.class, false);
        if (!enabled) {
            return raw; // A: baseline, without a context pool.
        }

        PoolingContextSource pool = new PoolingContextSource(raw);
        pool.setMaxActive(12);
        pool.setMaxIdle(4);
        pool.setMaxWait(1_500L);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        pool.setTestOnBorrow(true);
        return pool; // B: context pooling.
    }

    @Bean
    LdapTemplate ldapTemplate(
            @Qualifier("workloadContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Example configuration:

```properties
app.ldap.url=ldaps://ldap-test.example.org:636
app.ldap.base=dc=example,dc=org
app.ldap.bind-dn=cn=benchmark-reader,ou=services,dc=example,dc=org
# Retrieve app.ldap.bind-password from a secret manager or environment variable.
# Run two independent processes with values false and true respectively.
app.ldap.pool-enabled=false
```

Change only `app.ldap.pool-enabled` between the two configurations; keep URL, TLS, DN, secret, lookup code, and load identical. Because configuration B enables `testOnBorrow`, the comparison reflects **pooling with validation**. If you need to isolate validator overhead, run an additional round C with the same pool changing only that single validation flag, and clearly document it as an extra experiment.

With `ldaps://`, ensure trust store, certificates, and hostname verification are valid in both A and B. Never weaken security to achieve better benchmark numbers. This sample configuration is intended solely for a read-only service account; do not include per-user logins or production writes in the workload.

## 6. Timing `LdapTemplate` with Micrometer

An application can wrap a business operation's execution time with a `Timer`. The code below measures **the entire `LdapTemplate.search(...)` call**, including context acquisition, search, mapping, and template-managed resource cleanup. This is an application-perspective metric, not LDAP server processing time alone.

```java
import java.util.List;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class MeasuredDirectoryLookup {
    private final LdapTemplate ldapTemplate;
    private final MeterRegistry registry;

    public MeasuredDirectoryLookup(
            LdapTemplate ldapTemplate, MeterRegistry registry) {
        this.ldapTemplate = ldapTemplate;
        this.registry = registry;
    }

    public List<String> searchNames(String uid) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            LdapQuery request = query()
                    .base("ou=people")
                    .where("uid").is(uid);
            return ldapTemplate.search(request,
                    (AttributesMapper<String>) attrs ->
                            attrs.get("cn") == null
                                    ? null
                                    : (String) attrs.get("cn").get());
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            Timer timer = Timer.builder("ldap.lookup.duration")
                    .description("LDAP lookup through LdapTemplate")
                    .tag("operation", "uid_search")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry);
            sample.stop(timer);
        }
    }
}
```

Metric guidelines:

- Never use `uid`, DN, full filters, passwords, or usernames as **metric labels**; this leaks data and creates high cardinality. Labels like `operation` and `outcome` need small, bounded value sets.
- Measure both success and error branches. If you only time successful calls, a pooling config causing many timeouts might still look "fast."
- p95/p99 computation depends on the metrics backend and histogram configuration. A timer recording only count/total time cannot accurately generate percentiles on its own.
- If your observability tool attaches trace IDs, use them to correlate client slowness with server logs; never put secrets in traces.
- For searches returning many entries, callback mapping and `NamingEnumeration` handling can take substantial time; keep mapping identical across A and B.

### If You Want to Measure Context Acquisition Separately

You can create a `ContextSource` decorator that times `getReadOnlyContext()` and `getReadWriteContext()` and forwards the original context to `LdapTemplate`. This example times context acquisition **without interfering with `close()` behavior**:

```java
import java.util.function.Supplier;
import javax.naming.directory.DirContext;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.ContextSource;

public final class TimedContextSource implements ContextSource {
    private final ContextSource delegate;
    private final MeterRegistry registry;

    public TimedContextSource(ContextSource delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public DirContext getReadOnlyContext() {
        return measure("read", delegate::getReadOnlyContext);
    }

    @Override
    public DirContext getReadWriteContext() {
        return measure("write", delegate::getReadWriteContext);
    }

    @Override
    public DirContext getContext(String principal, String credentials) {
        // Do not use user bind in this service-account benchmark.
        return delegate.getContext(principal, credentials);
    }

    private DirContext measure(String kind, Supplier<DirContext> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return action.get();
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("ldap.context.acquire")
                    .tag("kind", kind)
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry));
        }
    }
}
```

To use the decorator, wrap `workloadContextSource` with this class **when configuring the benchmark bean** and pass the decorator into `LdapTemplate`; avoid circular bean dependencies when registering beans in Spring. Timing the context acquisition method helps detect pool waiting, though with a provider that opens physical connections on first use, this figure **does not include all TCP/TLS/bind overhead**. To measure pure pool wait time, use metrics from the pool library itself or instrument at the appropriate borrow point.

## 7. Interpreting Results: Example with Illustrative Figures

Suppose A and B are both tested at **200 lookups/second for 10 minutes**, after identical warm-up periods on the same LDAP server. The table below is purely **hypothetical** to practice interpretation, not an actual Spring LDAP benchmark run:

| Metric | A: no pool | B: with pool | Initial interpretation |
|---|---:|---:|---|
| Successful throughput | 199.8/s | 199.9/s | Fixed load; both modes nearly match target rate |
| p50 of LDAP operation | 24 ms | 9 ms | Reduced by 62.5% |
| p95 of LDAP operation | 80 ms | 30 ms | Reduced by 62.5% |
| p99 of LDAP operation | 150 ms | 68 ms | Reduced by roughly 54.7% |
| Error rate | 0.10% | 0.10% | No difference in error rate observed |
| New connections/binds per second | 200 | 4 | Sharp drop in connection creation, confirm via server logs |
| Open connections (average) | 5 | 14 | Pool retains more long-lived connections |
| p95 context acquisition time | 18 ms | 5 ms | Consistent with hypothesis of reduced connection setup |

To calculate the percentage change of a metric that should **decrease** (such as latency), use:

\[
\text{Improvement rate} =
\frac{\text{Baseline} - \text{Pooling}}{\text{Baseline}}
\times 100\%.
\]

For example, p95 dropping from 80 ms to 30 ms:

\[
\frac{80-30}{80}\times 100\% = 62.5\%.
\]

Clearly reduced latency and fewer new binds support the hypothesis, **but you still need to inspect** run-to-run variance, LDAP server CPU/memory pressure, accuracy of new-bind measurements, and p95/p99 at peak load. A higher open connection count is not automatically a problem if it stays within the server budget; it is a trade-off of keeping idle contexts.

### What If the Numbers Show the Opposite?

| Unexpected result | Causes worth investigating |
|---|---|
| Pool enabled, yet binds/s do not drop | Pool not active, contexts not reused, overly fragmented auth groups, or server metrics include other apps |
| p50 drops, yet p99 rises | Pool exhausted during bursts, expensive validation, or stale contexts causing timeouts |
| p95 barely changes | Server-side search is the bottleneck; operations are long so connect cost is a small fraction |
| Errors right after idle periods | Firewall/server closed sockets; validation/eviction misconfigured |
| LDAP server CPU increases after enabling pool | Higher concurrency, added validation queries, or mismatched test load |
| Throughput B is higher, yet errors also rise | Pushing server into overload; compare at equal success rates and SLA targets |

Avoid concluding from a single run. For tail percentiles, ensure sufficient request volume and multiple repetitions. Never take a simple arithmetic mean of p95 values from sub-intervals if you want the overall sample's p95; aggregate histograms/raw samples properly.

## 8. High-Load Testing and Sizing After Seeing Benefits

Good results at 200 requests/second do not guarantee the application stays healthy at 800 requests/second. A pool has a finite number of active contexts; when exhausted, requests must wait to borrow a context or fail according to policy.

An initial estimate for the average number of active contexts is:

\[
L \approx \lambda W,
\]

where \(\lambda\) is LDAP operations/second and \(W\) is the average context hold time in seconds. For example, 300 operations/second held for 40 ms:

\[
L \approx 300 \times 0.040 = 12\ \text{average active contexts}.
\]

Twelve is only an **average value**; bursts, tail latency, and periods of server slowness can demand more. Test different `maxActive` values to find a balance between wait time and server connection counts. A larger pool can shrink queues while simultaneously pushing too many commands into the LDAP server.

With multiple replicas, calculate the **cluster-wide connection budget**. If there are 8 instances each holding up to 20 contexts, the total can reach 160 contexts (excluding other connections). Measure server-side connection counts and per-instance metrics, avoiding the assumption that a single JVM's `maxActive` is the system-wide cap.

## 9. Testing Stale Connections and Failure Recovery Outside Steady State

A complete pooling test must distinguish **steady-state performance** from **availability under faults**. Run these on a **lab** LDAP server or infrastructure:

1. **Cold start:** start from an empty pool; measure the first request and warm-up speed. This duration can be higher than steady state.
2. **Idle timeout:** leave the pool idle longer than network device limits; measure first-request failure rate and recovery time.
3. **LDAP server restart:** restart the test server and measure evicted context counts and reconnection counts.
4. **Validation:** compare the same pool with `testOnBorrow` or `testWhileIdle`; measure error reduction and check overhead.
5. **Saturation:** apply a burst exceeding expected capacity; measure p95 pool wait, timeout counts, and recovery once load drops.
6. **Service password rotation:** test pool recreation workflow, lingering old sessions, and bind error classification without using real credentials.

When an LDAP search or modify times out, do not automatically resend every operation. For writes, the response may be lost after the server already executed the command; check state to avoid repeated side effects. In these tests, prefer safe read operations and test data.

## 10. Reporting Benchmarks So Others Can Reproduce Them

A table of numbers is insufficient without execution conditions. A report template should capture:

| Item | Example entry |
|---|---|
| Objective | Reduce lookup p95 at 200/s load without increasing error rate |
| Versions and environment | JDK, Spring LDAP, JNDI provider, CPU/RAM, replica count |
| LDAP server | Server type, lab environment, dataset size, relevant indexes |
| Security | LDAPS, trust store, certificate status, service bind mechanism |
| Queries | Base DN, filter shape, scope, entry count, fetched attributes, hit/miss ratio |
| Workload | RPS, concurrency, burst profile, warm-up and measurement durations |
| Config A | `LdapContextSource` without pooling; other pools excluded |
| Config B | Pool type, `maxActive`, `maxIdle`, validation, max wait/eviction |
| Metrics | p50/p95/p99, success/s, error %, borrow wait, binds/s, connections, CPU |
| Reliability | Run count, cross-run variance, percentile aggregation method |
| Conclusion | Measured gains, trade-offs, limits, and items needing further verification |

### Hands-on Exercise

On a test LDAP server, create an `ou=people,dc=example,dc=org` branch and a read-only service account. Prepare entries containing `uid` and `cn` attributes. Use `LdapQueryBuilder` for safe searches with the exact same input set in both A and B.

1. Run **A without pooling** at 50, 200, and 400 lookups/second; record metrics after warm-up.
2. Run **B with pooling** at the same load levels; use identical JVM settings and lookup code.
3. Compute percentage changes in p95/p99 and new connection/bind rates. Check whether errors increased.
4. Hold rate at 200/s while varying `maxActive` across three levels; observe when p95 pool wait drops and when the server faces extra pressure.
5. Test a long idle period followed by restarting the lab LDAP server; record first-request failures, recovery time, and validation impact.
6. Repeat the experiment, save result tables, histograms, and test parameters; document at least one hypothesis supported or refuted by the data.

### Self-Check Questions

1. Why must an A/B benchmark keep the LDAP filter, data, TLS, and load level identical?
2. Why does the p95 of `LdapTemplate.search` alone not reveal the search processing time on the LDAP server?
3. If p50 drops yet p99 rises after enabling pooling, which metrics should be inspected?
4. Why can an increase in open connections after enabling pooling be an intentional trade-off?
5. What does `maxWait` measure, and how does it differ from an LDAP read timeout?
6. When running multiple replicas, why must the total system-wide connection budget be calculated?
7. Why is a single measurement at low load insufficient to approve a pool configuration for production?
8. For user binds, why can you not simply reuse an old authenticated session to improve login numbers?

**Conclusion:** pooling effectiveness must be proven using the **same workload, same conditions, repeated runs, and complete latency–error–resource metrics**. A good result is not just a lower p50, but also stable p95/p99, reasonable new bind counts, no pool exhaustion, staying within connection budgets, and clean recovery when idle contexts expire. In Spring LDAP, proper measurement also guides whether to optimize connections, validation, pool size, or the LDAP queries themselves.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Micrometer Documentation — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Apache Commons Pool Documentation](https://commons.apache.org/proper/commons-pool/)
