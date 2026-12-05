# Measuring Latency, Throughput, and Error Rate in Spring LDAP

A user lookup endpoint may average 15 ms yet occasionally take 2 seconds. Another system may process 1,000 requests/sec while 8% fail under higher load. Looking only at averages or completed request counts can misclassify both systems as fast. Optimizing **Spring LDAP** requires simultaneously measuring **latency, throughput, and error rate** per operation type under reproducible load conditions.

This lesson belongs to the **Performance** chapter of the **SPRING_LDAP** module. You will learn how to define measurement boundaries for `ContextSource`, `LdapTemplate`, `LdapClient`, ODM, and the LDAP server; distinguish service binds from user binds; record metrics with Micrometer; compute p50/p95/p99 percentiles, rates, and error ratios; pinpoint bottlenecks across TLS connections, pooling, searches, mapping, ACLs, or schemas/indexes; and design benchmarks and SLOs without exposing sensitive directory information.

## 1. Define the exact unit of measurement before optimizing

Before writing instrumentation code, define **what one operation is**. A single application request can execute multiple LDAP operations:

```mermaid
sequenceDiagram
    participant HTTP as HTTP API
    participant APP as Spring LDAP
    participant POOL as ContextSource / pool
    participant DIR as LDAP server
    HTTP->>APP: GET /users?uid=alice
    APP->>POOL: Borrow context
    opt No suitable context available
        POOL->>DIR: TCP/TLS and service bind
        DIR-->>POOL: Authenticated connection
    end
    APP->>DIR: LDAP SearchRequest
    DIR-->>APP: SearchResultEntry + Done
    APP->>APP: AttributesMapper / ODM
    APP->>POOL: Return/close context
    APP-->>HTTP: DTO / HTTP response
```

HTTP request time can include session authentication, business logic, caches, queues, DB calls, and JSON serialization. Timing a single `ldapTemplate.search(...)` call can include acquiring a context, pool wait, connection/TLS/bind if newly opened, LDAP search, result transfer, and mapping. **It is not purely "server search time".**

Measurement boundary table:

| Measurement name | Starts | Ends | Question answered |
| --- | --- | --- | --- |
| HTTP end-to-end | Request arrives at web server | HTTP response completes | How long does the user wait? |
| LDAP client operation | Before calling `LdapTemplate`/`LdapClient` | LDAP API returns or throws | How much time does the app spend on LDAP? |
| Context acquisition / pool wait | Before requesting context | Usable context obtained | Pool contention, connection setup, or validation? |
| LDAP bind | When starting the appropriate bind exchange | Bind response received | How long does user/service authentication take? |
| Server-side LDAP search | Server receives and runs search | Server completes search | Are indexes/filters/ACLs slow? |
| Mapping | Mapper begins reading entry data | DTO/entity constructed | Is JNDI/ODM/DTO mapping too heavy? |
| Multi-page scan | First page request sent | Final page and downstream writes finish | How long does a sync job truly take? |

Boundaries can nest. Never add disparate aggregate metrics together assuming exact arithmetic: components overlap, are measured on different machines, and experience clock skew. Use safe trace/correlation IDs to compare the same request against server statistics when needed.

### Operations to track separately

- **`searchByUid`**: exact identifier query, typically expecting 0/1 entry.
- **`searchPeople`**: directory search with filters, count limits, or paging.
- **`authenticateUser`**: may include finding the user DN followed by password bind.
- **`readGroups`**: group lookup by `member` or equivalent schema.
- **`addEntry` / `modifyEntry` / `deleteEntry`**: write operations with distinct failure and retry semantics from searches.
- **`directorySyncPage`**: a single page of a scan; separately measure the overall `directorySyncJob`.

Do not lump everything into one `ldap.duration` timer and try to infer root causes: a single-entry lookup and a 200,000-entry export have vastly different workloads.

## 2. Latency: mean, p50, p95, and p99

**Latency** is the elapsed duration from start to end of a defined operation, typically in ms or seconds. Percentiles describe the distribution:

| Metric | Meaning | Strengths / limitations |
| --- | --- | --- |
| `mean` (average) | Total duration divided by sample count | Easy to grasp, but skewed by outliers |
| `p50` (median) | Roughly 50% of measurements do not exceed this value | Represents the typical path |
| `p95` | Roughly 95% of measurements do not exceed this value | Reveals tail slowness experienced by users |
| `p99` | Roughly 99% of measurements do not exceed this value | Sensitive to pool wait, GC, reconnects, server overload |
| `max` | Largest value in the measurement window | Noisy on small samples; hard to compare in isolation |
| Histogram | Observation counts across latency buckets | Enables aggregating percentiles when exported appropriately |

Hypothetical example: 10,000 searches have p50 = 20 ms, p95 = 95 ms, p99 = 430 ms, max = 2,500 ms. The average may look fine, yet a slice of users waits far longer. For authentication systems, track p95/p99 of **user bind** and the **full login**, not just service searches.

**p95 does not mean 95% of requests "run in exactly 95 ms".** It means roughly 95% of observations had latency at or below that quantile per the estimator used. Percentiles also shift with window size, sample count, and histogram configuration.

### Two common mistakes when reporting p95

1. **Averaging p95 across multiple instances.** The mean of three replicas' p95s is not the cluster-wide p95. To aggregate, use histograms with compatible buckets and compute quantiles from summed buckets, or aggregate permitted raw observations.
2. **Measuring p95 of successful requests while omitting timeouts.** If the slowest requests time out and are excluded from the metric, p95 appears to improve while user experience worsens. Record operations ending in errors/timeouts as well, categorized by outcome.

In load tests, ensure the load generator is not bottlenecked, the measurement window has enough samples, and monotonic clocks are used in duration instrumentation. Never compare two runs with different workloads and attribute the gap to code optimization.

## 3. Throughput: rate of completed work

**Throughput** measures completed operations per unit of time, usually expressed as requests/sec (RPS), LDAP searches/sec, or entries/sec for sync jobs.

```text
Completion throughput = completed operations / observation window

Example: 9,600 searches completed in 120 seconds
         => throughput = 9,600 / 120 = 80 searches/sec
```

Distinguish three quantities:

| Quantity | Example | Purpose |
| --- | --- | --- |
| **Offered load / arrival rate** | Client sends 120 requests/sec | Measures incoming load hitting the system |
| **Completion throughput** | Server finishes 95 requests/sec | Measures actual serving rate, possibly mixing success and errors |
| **Successful throughput** | 87 successful operations/sec | Measures genuinely useful work completed |

If clients send 120 requests/sec while the system completes only 95 requests/sec for an interval and queues grow, you cannot claim "the system handles 120 RPS". Conversely, a service can return hundreds of fast errors, raising total throughput while useful business throughput drops.

With LDAP, one **HTTP request does not necessarily equal one LDAP request**:

```text
1 login API call can equal =
  1 service search to find the DN
+ 1 user bind to verify the password
+ 1 search to read attributes/groups (if needed)
```

Therefore, measure **HTTP RPS**, **LDAP operations/sec by type**, and **successful logins/sec** together. An optimization skipping the DN search is valid only if the system knows the exact DN safely and still performs proper authentication.

### Little's Law and concurrency

In steady state, the average number of in-flight operations is approximated by:

```text
L ≈ λ × W

L: average concurrent in-flight operations
λ: average completion rate (operations/sec)
W: average time spent in the system (seconds)
```

Hypothetical example: 200 LDAP operations/sec, each holding a connection for 40 ms on average → roughly 8 concurrent operations on average. **This is not a mandatory max pool size**: bursts, p99, timeouts, validation, server CPU, and background jobs may require different headroom. An oversized pool can still overload the server.

## 4. Error rate: clearly defining what counts as an error

**Error rate** is typically the count of error-class operations divided by total counted operations in the same interval:

```text
Error rate (%) = error operations / counted operations × 100%

Example: 120 technical errors / 10,000 completed operations = 1.2%
```

However, "error" has multiple meanings. Separate **expected business outcomes** from **infrastructure failures / contract violations**.

| Situation | Suggested classification | Why |
| --- | --- | --- |
| Search for non-existent uid allowed by use case | `not_found` (business outcome) | Not necessarily a directory failure |
| Login with wrong password | `rejected_credentials` (authentication outcome) | Failed login, not automatically an LDAP operational failure |
| Connection error, reset, DNS/TLS handshake failure | `connection_error` | Infrastructure failure requiring alerts |
| Failed to borrow context due to exhausted pool | `pool_timeout` | Client/pool bottleneck |
| LDAP `timeLimitExceeded` | `search_timeout` or equivalent | Search did not complete |
| LDAP `sizeLimitExceeded` | `result_limit` | Partial data may have arrived; requires handling |
| LDAP `insufficientAccessRights` | `authorization_denied` | Check use case to classify access error vs. valid missing privilege |
| Malformed filter syntax | `invalid_filter` | Logic bug or improperly handled input |
| Server unavailable / busy | `server_unavailable` / `server_busy` | System outage or overload |
| Mapper throws exception for missing required attribute | `mapping_error` | Potential schema/projection contract mismatch |
| Bind fails due to wrong service account password | `service_auth_error` | Critical configuration failure |
| User bind rejected by account policy | `rejected_credentials` or `policy_rejection` | Do not lump together with timeouts or network failures |

When calling `LdapTemplate.authenticate(...)`, some failed authentications return `false` instead of throwing an exception; instrumenting metrics only inside `catch` will **miss rejected login rates**. Conversely, never count every wrong password toward *technical error rate*, since a password-guessing attack would skew infrastructure metrics even while the LDAP server operates normally.

A useful dashboard separates at least three metrics: **LDAP technical error rate**, **login rejection rate**, and **login success rate**. For data exports or writes, also add `partial_result` to distinguish incomplete runs from clean successes.

### Keep the denominator explicit

Given 1,000 LDAP operations in 5 minutes comprising 900 successes, 50 expected `not_found`, 30 wrong passwords, and 20 connection errors:

- If the use case treats `not_found` and wrong passwords as expected outcomes, **technical error rate = 20/1,000 = 2%**.
- When analyzing the login flow specifically, **failed-login rate** divides rejected logins by total login attempts—never divide 30 by 1,000 if that 1,000 includes searches and writes.
- If requests remain incomplete when the measurement window closes, separate attempted/completed/in-flight counts rather than using completed counts to hide stuck requests.

Never evaluate every operation type with a single "success = no exception thrown" metric.

## 5. Choosing Micrometer metrics and labels

Micrometer is the standard metrics facade in Spring applications. `Timer` measures duration plus observation count; `Counter` tracks cumulative events; `Gauge` reflects instantaneous values such as active contexts. With Spring Boot Actuator, registered metrics can be exported to supported monitoring backends (with proper exporter configuration and access controls).

Suggested naming convention:

| Metric | Type | Low-cardinality labels |
| --- | --- | --- |
| `directory.ldap.operation.duration` | Timer / histogram | `operation`, `result` |
| `directory.ldap.context.borrow.duration` | Timer | `pool`, `result` |
| `directory.ldap.operation.attempts` | Counter | `operation`, `outcome` |
| `directory.ldap.pool.active` | Gauge | `pool` |
| `directory.ldap.pool.idle` | Gauge | `pool` |
| `directory.ldap.pool.pending` | Gauge | `pool` |
| `directory.ldap.sync.entries` | Counter | `job`, `result` |
| `directory.ldap.sync.job.duration` | Timer | `job`, `result` |

**Never put `uid`, full DNs, emails, raw LDAP filters, passwords, paging cookies, tokens, or user data into metric tags.** Each distinct value creates a new time series; sensitive data and high cardinality both pose severe risks. Use fixed operation names like `searchByUid`, `readGroups`, `authenticateUser`, and bounded outcome groups like `success`, `not_found`, `error`.

The metrics in the table are **suggested custom names**, not all emitted automatically by Spring LDAP. Default JNDI pooling may lack detailed Micrometer gauges compared to an instrumented Spring/Commons Pool; when unavailable, correlate with server logs/metrics or add infrastructure-level instrumentation.

## 6. Instrumenting searches with `Timer.Sample` and outcome classification

Java 17+, Spring LDAP with Micrometer example. Wrap the `ldapTemplate.search(...)` call properly, use the filter builder to escape values, and avoid labels with personal data:

```java
import java.time.Duration;
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record UserView(String name, String email) {}

class MeasuredUserDirectory {
    private final LdapTemplate ldapTemplate;
    private final MeterRegistry registry;

    MeasuredUserDirectory(LdapTemplate ldapTemplate, MeterRegistry registry) {
        this.ldapTemplate = ldapTemplate;
        this.registry = registry;
    }

    List<UserView> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid required");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn", "mail")
            .countLimit(2)
            .timeLimit(2000)
            .where("uid").is(uid);

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            List<UserView> rows = ldapTemplate.search(
                query,
                (AttributesMapper<UserView>) attrs -> new UserView(
                    attrs.get("cn") == null
                        ? null : String.valueOf(attrs.get("cn").get()),
                    attrs.get("mail") == null
                        ? null : String.valueOf(attrs.get("mail").get())
                )
            );
            if (rows.isEmpty()) {
                outcome = "not_found";
            }
            return rows;
        } catch (RuntimeException ex) {
            outcome = "error"; // Classify exceptions at a dedicated observability layer.
            throw ex;
        } finally {
            Timer timer = Timer.builder("directory.ldap.operation.duration")
                .description("Client-side Spring LDAP call latency")
                .tag("operation", "searchByUid")
                .tag("result", outcome)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                    Duration.ofMillis(50),
                    Duration.ofMillis(100),
                    Duration.ofMillis(250)
                )
                .register(registry);
            sample.stop(timer);
        }
    }
}
```

Explaining boundaries and responsibilities:

1. `Timer.start(registry)` captures the start timestamp via a duration clock; `sample.stop(timer)` records the elapsed time even when `search` throws an exception.
2. The metric covers `LdapTemplate` acquiring a context from `ContextSource`, pool waiting, search, network, and mapping. **Never treat this timer as an isolated LDAP server measurement.**
3. A `not_found` outcome is not counted as a technical error. If multiple entries appear in a flow expecting one user, the service should handle that as a contract error; the snippet above returns the list without enforcing that business rule yet.
4. `publishPercentileHistogram()` publishes histogram buckets so the backend can compute percentiles per registry config. Never enable unbounded histograms across thousands of dynamic tags.
5. `serviceLevelObjectives(...)` records bucket thresholds supported by Micrometer/backend, useful for analyzing how many operations exceed targets.
6. Never include `uid` in tags or metric names; map specific exceptions to a bounded set of categories before tagging.

The snippet uses a generic `outcome="error"` to focus on metric construction. In production, add an **exception classifier** for Spring LDAP/JNDI and LDAP result codes; never pass `ex.getMessage()` directly as a label.

### Measuring login without conflating wrong passwords and server errors

A login flow may use `LdapTemplate.authenticate` to find the DN and then run a user bind. For telemetry, record:

```text
operation=authenticateUser, result=accepted
operation=authenticateUser, result=rejected
operation=authenticateUser, result=error

Include a separate timer for the full login flow if the application also reads groups/profile.
```

`accepted` and `rejected` are **business security outcomes**; `error` indicates authentication could not complete due to a technical failure. The user-facing UI may need a generic message that does not leak whether an account exists. Protected internal monitoring can still use aggregated outcome counts to spot attacks and outages, without logging usernames/passwords.

**Never skip user bind to reduce login latency.** Reusing a service-account connection only supports authorized searches; it does not prove the user's password is valid. Password changes or account lockouts must take effect per directory policy.

## 7. Deriving throughput and error rates from the same dataset

`Timer` already tracks counts per `operation` and `result` label; if every operation passes through this instrumented wrapper, counts give completion rates by outcome without creating redundant Counters. When tracking entries processed in a job or retry attempts, use dedicated Counters.

Example Counter for successfully processed sync entries:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

class SyncMetrics {
    private final Counter completedEntries;

    SyncMetrics(MeterRegistry registry) {
        this.completedEntries = Counter.builder("directory.ldap.sync.entries")
            .description("Successfully processed directory entries")
            .tag("job", "peopleSync")
            .tag("result", "success")
            .register(registry);
    }

    void recordCommittedBatch(int committedCount) {
        if (committedCount < 0) {
            throw new IllegalArgumentException("negative count");
        }
        completedEntries.increment(committedCount);
    }
}
```

Increment the counter **only after the batch has committed successfully** if the metric means "synchronized entries". Incrementing immediately on LDAP read only measures "entries read" and must not be labeled `committed`. Also count started, succeeded, partial, and failed jobs to track job completion rates.

### Example Prometheus dashboard formulas

When Micrometer exports the Timer as a Prometheus histogram named `directory_ldap_operation_duration_seconds_*`, you can use **illustrative** expressions like these (verify exact names against your metrics endpoint/exporter):

```promql
# Completion rate of searchByUid, including success/not_found/error:
sum(rate(directory_ldap_operation_duration_seconds_count{
  operation="searchByUid"
}[5m]))
```

```promql
# Technical error rate of searchByUid:
sum(rate(directory_ldap_operation_duration_seconds_count{
  operation="searchByUid",result="error"
}[5m]))
/
sum(rate(directory_ldap_operation_duration_seconds_count{
  operation="searchByUid"
}[5m]))
```

```promql
# p95 across replicas from histogram (when buckets are compatible):
histogram_quantile(
  0.95,
  sum by (le) (
    rate(directory_ldap_operation_duration_seconds_bucket{
      operation="searchByUid"
    }[5m])
  )
)
```

Break down p95 by `result` or separate successes from errors when diagnosing root causes; the main dashboard must also display error rate so slow requests timing out do not create an illusion of speed. The queries above work only when histograms are exported and labels match your metric schema; other backends use different syntax.

Never compute `mean(p95_instance)` across multiple replicas. Histograms let you sum compatible buckets before estimating quantiles; without compatible histograms, report percentiles per instance and document the limitation.

## 8. From client metrics to the real bottleneck

When `p99` rises, inspect each layer instead of immediately rewriting filters:

```mermaid
flowchart TD
    A["LDAP client p95/p99 increases"] --> B{"Pool wait rising?"}
    B -->|Yes| C["Check active/pending, pool size, context leaks"]
    B -->|No| D{"Connect/TLS/bind rising?"}
    D -->|Yes| E["Check connection churn, idle, DNS, TLS"]
    D -->|No| F{"Server search time rising?"}
    F -->|Yes| G["Check base/scope/filter/index/ACL, server load"]
    F -->|No| H["Check payload, mapper/ODM, network, GC"]
    C --> I["Change one variable and re-measure"]
    E --> I
    G --> I
    H --> I
```

Practical diagnostic patterns:

| Symptom | Priority checks | Supporting metrics |
| --- | --- | --- |
| Stable p50 but p99 spikes on bursts | Pool queue, stale connections, retries | Pool pending/borrow latency, connect errors |
| Login slower than lookup | User bind, DN search, server policy | Login substep timers, bind failures |
| Search with same filter slows as DIT grows | Missing/unsuitable index, ACLs, broad filter | Candidates/examined, server search time |
| High client latency, low server search time | Network/TLS, pool wait, decoding/mapping | RTT, pool metrics, allocation/GC |
| p95 improves while error rate rises | Tighter timeouts, undersized pool, truncated results | Error counts by type, completion rate |
| Throughput flat after growing the pool | Server CPU/connection quota or downstream bottleneck | Server CPU, active connections, result bytes |
| Paged sync job runs too long | Too many pages, slow sink, large entry count | Page duration, page count, job duration |
| Modify operation times out | Server may have applied change while client missed response | Error events, entry state, authorized audit logs |

**Server-side LDAP telemetry:** some directories expose candidate counts, index hits, search duration, or expensive query logs; exact tools depend on the product. Spring LDAP cannot infer how many entries the server scanned solely from client `search` timing.

### Pool and context metrics are not always exposed out of the box

`LdapContextSource` creates/lends contexts to `LdapTemplate`. With native JNDI pooling, active/idle/pending counts may not be exposed to Micrometer by JNDI. With `PoolingContextSource` and supporting pool libraries, you can instrument or export pool metrics per your version. If adding custom borrow timing, ensure wrappers never corrupt identities, leak `DirContext`, or double-count against the pool.

When a request holds a context across multiple paged searches, pool wait times for other requests can climb even if individual pages are fast. Track **connection hold time**, **page count**, and **total scan time** together.

## 9. Setting SLIs/SLOs and alert thresholds

An **SLI (Service Level Indicator)** is a measurable quantity, such as `searchByUid` p95 or the fraction of logins completing without system errors. An **SLO (Service Level Objective)** is the target over a defined window.

**Illustrative** examples only:

| Operation | SLI | Sample SLO |
| --- | --- | --- |
| Lookup uid | 30-min p95 LDAP client duration | ≤ 80 ms |
| Lookup uid | 30-min technical error rate | < 0.5% |
| Authenticate user | 30-min p95 full login flow | ≤ 250 ms |
| Authenticate user | Infrastructure/auth-service availability | ≥ 99.9% determinable outcomes |
| Export directory | Jobs completing within deadline | ≥ 99% of scheduled runs |
| Export directory | Successfully committed entries | Reconciles per consistency requirement |

Targets must be derived from UX, network latency, search complexity, and server capacity—never copy numbers from a table as universal standards. Cross-region logins or complex group membership lookups have different latency profiles than warm-cache lookups.

### Why looking only at p95 is not enough

Suppose the p95 SLO is under 80 ms. A TLS outage causes 4% of requests to time out at 3 seconds while 96% return in 25 ms: p95 may still sit below 80 ms, yet many users fail. Track **latency, error rate, and successful throughput** together.

When configuring alerts, prioritize real user impact such as rising technical error rates over meaningful request volume; avoid paging on one or two samples during low-traffic hours. Add alerts for pool pending queues, exhausted connections, server busy responses, and SLO error-budget burn.

### Sample size and statistics

With only 20 requests in a window, p99 is dominated by one or two extreme samples and fluctuates wildly. Display sample counts alongside p95/p99; widen windows or aggregate sensibly during low traffic while documenting caveats and avoiding hiding incidents behind overly long windows.

## 10. Benchmarking: controlled load testing

Performance work must distinguish **controlled test loads** from **live production traffic**. A trustworthy benchmark requires a workload resembling the real use case.

### 10.1. Defining the workload

Example API operation mix:

| Operation type | Hypothetical request share | Notes |
| --- | ---: | --- |
| `searchByUid` | 60% | Equality filter on uid |
| `authenticateUser` | 20% | DN search + user bind |
| `readGroups` | 15% | May query member/memberOf |
| `modifyPhone` | 5% | Entry write with proper permissions |

These percentages are **illustrative**. Before testing, lock test data, OU depth, indexes, ACLs, mean and p95 attribute sizes, hit/miss ratios, valid/invalid login ratios, and write operations. Repeating `(uid=alice)` 100,000 times mostly measures hot caches rather than representing the full directory.

### 10.2. Closed-loop vs. open-loop load

- **Closed-loop:** each virtual user sends a new request only after the previous one completes. When the server slows down, the sending rate automatically drops, hiding real queuing backlogs.
- **Open-loop:** the load generator maintains a target arrival rate; when the server saturates, queuing and timeouts surface clearly. Ensure the generator has enough capacity to issue requests and record dropped/delayed requests.
- **Coordinated omission:** if a load generator pauses sending when the server stalls and only records completed requests, tail latency is under-reported. Use tools and configurations that measure from scheduled arrival times or explicitly account for this effect.

To compare two pool configurations, test fixed loads at 25, 50, 100, and 200 RPS with identical concurrency and operation mix. Ramp load gradually and watch error rates to avoid overloading shared directory servers. Never load-test production outside authorized operational windows.

### 10.3. Repeatable measurement procedure

1. **Define goals:** e.g., `searchByUid` p95 < 100 ms, technical error rate < 1% at 150 RPS offered load.
2. **Prepare the environment:** identical server/version, schema/indexes, representative dataset, TLS, service account ACLs, replica count, JVM, and pooling.
3. **Warm-up:** warm JVM, connection pool, TLS, and server caches using a defined routine; record cold-start results separately.
4. **Capture baseline:** measure at minimum duration, count, outcomes, pool active/pending, bind/search server time, CPU, and GC.
5. **Change one parameter:** e.g., add selective filters, trim returning attributes, tune max pool or page size; hold everything else constant.
6. **Run multiple load levels:** sufficiently long steady-state runs plus bursts; collect comparable windows and sample counts.
7. **Test failure modes:** server restarts, stale connections, TLS handshake errors, pool exhaustion, timeouts, partial server results, and denied permissions.
8. **Verify correctness:** accurate entry matches, user bind never skipped, ACLs preserved, no entries dropped by size/time limits.
9. **Report:** p50/p95/p99, attempted/completed/successful throughput, categorized error rates, resource usage, sample counts, and configurations.
10. **Evaluate before rollout:** which metrics improved, which regressed, and whether new errors or higher server load appeared.

When benchmarking multi-page LDAP Simple Paged Results, measure both **page latency** and **full job completion time**. Cookies are neither offsets nor point-in-time snapshots when the directory mutates; never compare outputs across mutating entries without reconciliation.

### Sample report table (all numbers hypothetical)

| Configuration | Offered RPS | Completed RPS | Success RPS | Lookup p95 | Lookup p99 | Technical error rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No pooling | 100 | 98 | 97 | 140 ms | 420 ms | 1.0% |
| Service pool 8 | 100 | 99 | 99 | 88 ms | 280 ms | 0.2% |
| Service pool 24 | 100 | 100 | 100 | 55 ms | 130 ms | 0.1% |
| Service pool 80 | 100 | 96 | 95 | 95 ms | 610 ms | 1.1% |

Rounded figures and rates are illustrative and do not represent any specific product. Never conclude pool 80 is always bad: under a different workload it might help. Yet the example highlights that **a larger pool can push the server into overload**, and judging solely by p50 misses p99 and error spikes.

## 11. Mistakes that make measurements unreliable

### Measuring only successful requests

If a timer stops only when `search` returns normally and skips the exception branch, you are measuring only requests that survived. Record duration in `finally` or an equivalent construct to include failures. Also track caller-side timeouts/cancellations if a call fails to return in time.

### Measuring only the mean

Mean latency can drop while p99 climbs from pool waits or reconnects. Always report distributions, sample counts, and outcomes.

### Comparing different requests

Comparing `(uid=alice)` returning one entry against `(cn=*a*)` returning thousands of entries compares two completely different workloads. Query optimization benchmarks must preserve the same business intent and expected output.

### Hiding errors with result limits

`countLimit(20)` makes responses faster yet may truncate data users need. When workflows require complete results, use paging, handle size/time limits, and check entry counts instead of declaring success on partial data.

### Mislabeling latency

A timer wrapping `LdapTemplate.search` is not server search time. To check index effectiveness, inspect server metrics; to check pool exhaustion, inspect borrow waits. Mixing boundaries leads to optimizing the wrong layer.

### Self-inflicted metric overload

Dynamic `uid`/DN/filter labels create huge numbers of time series, straining monitoring systems and JVM memory while leaking data. Keep tag cardinality low; never log passwords, raw cookies, certificates, or entry payloads.

### Retries counting one request as multiple successes

An HTTP request that retries an LDAP search three times must track both **logical requests** and **LDAP attempts**. Seeing 3 LDAP operations without knowing there was 1 user request inflates reported throughput. For add/modify/delete, a timeout does not prove the server did not apply the change; retries must follow semantics and idempotency rather than blind repetition.

### Mixing business errors with infrastructure failures

Wrong passwords cause rejected logins while the LDAP server works properly. To detect availability issues, separate rejected credentials from communication timeouts and unavailable servers, while still monitoring rejected-login rates for security.

## 12. Hands-on exercise: building an LDAP diagnostics dashboard

Suppose a service exposes three APIs:

1. `GET /directory/people?uid=...`: searches `uid` and returns `cn`, `mail`.
2. `POST /login`: finds DN and performs user bind.
3. `GET /directory/groups?member=...`: searches groups by member DN, potentially returning many entries.

The application connects to `ldaps://directory.example.org:636` with `ContextSource` base `dc=example,dc=org`. The LDAP server may be OpenLDAP, Active Directory, or another implementation; indexes, ACLs, and server metric exports must be verified in the real environment.

**Requirements:**

1. Identify main operations and sub-steps requiring separate timers, without exposing uid or passwords.
2. Instrument `searchByUid` using `Timer.Sample` and outcomes `success`, `not_found`, `error`.
3. Build 5-minute completed/successful throughput and technical error rate from count metrics.
4. Design a dashboard showing p50/p95/p99, RPS, error rate, pool pending, server search time, and returned entry counts.
5. For login, separate `accepted`, `rejected`, and `error`; explain why wrong passwords must not automatically count toward technical error rate.
6. Suppose p99 jumps from 150 to 900 ms during bursts while p50 rises only slightly; state three hypotheses and confirming measurements.
7. Suppose endpoint p95 drops while `sizeLimitExceeded` rate rises; evaluate whether optimization can be declared successful.
8. Design a benchmark comparing pool 8 and pool 24 while keeping filters, ACLs, TLS, dataset, and arrival rate constant.
9. Describe how to measure per-page and full-job durations for a 100,000-entry export without double-counting throughput from retries.

**Solution hints:**

- Tasks 1–3: place timers at the LDAP client API, tagged by operation type and outcome; derive counts from timers or unambiguous counters without input values in tags.
- Task 4: include a latency percentile panel per operation, an arrival/completion/success RPS panel, a technical error rate panel, and pool/server panels aligned to the same time window.
- Task 5: a user bind with a wrong password is a failed authentication outcome, not necessarily a technical fault; unavailable servers and pool timeouts indicate availability issues.
- Task 6: check pool pending queues, TLS/reconnects, server search candidates/indexes, or GC. Use metrics to validate the strongest hypothesis.
- Task 7: no; truncated partial data violates the contract—either surface the error, explicitly return bounded results by design, or paginate properly.
- Task 8: hold workload fixed, warm up identically, and compare p95/p99, successful throughput, errors, pool wait, and server CPU. Never reuse one max pool size across arbitrary replica counts without calculating total connections.
- Task 9: measure `directorySyncPage` and `directorySyncJob` separately; count successfully committed entries, deduplicate on retries, and mark partial status if server/cookie errors occur.

### Numerical self-check problem

In a 2-minute window, 12,000 operations complete: 11,500 successes, 300 expected `not_found`, 100 rejected credentials, and 100 technical errors.

- **Completion throughput:** `12,000 / 120 = 100 operations/sec`.
- **Successful throughput if success means only `success` outcomes:** `11,500 / 120 ≈ 95.83 operations/sec`.
- **Technical error rate across all completed operations:** `100 / 12,000 ≈ 0.83%`.
- **Not-found rate across all operations:** `300 / 12,000 = 2.5%`; however, to know the not-found rate of `searchByUid`, divide by **the number of `searchByUid` calls**, not all operation types.
- **Rejected-login rate:** insufficient data to compute accurately because total login attempts are unknown. Never treat `100 / 12,000` as the rejected-login rate.

These are illustrative calculations for defining metrics; when building dashboards, lock down denominators and exact semantics.

## 13. Spring LDAP performance measurement checklist

- [ ] Every metric has clear start/end boundaries and explicit units.
- [ ] Separated HTTP request latency, LDAP client latency, and LDAP server search time.
- [ ] Recorded p50/p95/p99, sample counts, and error rates; never rely solely on averages.
- [ ] Measured arrival rate, completion throughput, and successful throughput where needed.
- [ ] Distinguished login rejections and expected `not_found` from infrastructure, permission, and timeout errors.
- [ ] Recorded durations for both successes and errors; counted retry attempts separately from logical requests.
- [ ] Instrumented `LdapTemplate`/`LdapClient` with low-cardinality metric tags.
- [ ] Never logged passwords, identifying DNs, raw filters, LDAP cookies, or sensitive data.
- [ ] Monitored pool active/idle/pending, borrow latency, and reconnect/TLS where metrics exist.
- [ ] Correlated server statistics, indexes, ACLs, and size/time limits with client p99.
- [ ] Measured total scan time alongside per-page latency for paginated jobs.
- [ ] Benchmarked identical workloads, datasets, TLS, permissions, servers, and background load before/after.
- [ ] Tested stale connections, server restarts, timeouts, pool exhaustion, and credential rejections.
- [ ] Never improved latency percentiles by dropping results or skipping user binds.
- [ ] Verified error rates, results, and access permissions remain correct after optimization.
- [ ] SLOs and alerts reflect latency, availability, and useful-work throughput together.

## References

- [Micrometer Reference – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, `Timer.Sample`, histograms, and percentiles.
- [Micrometer Reference – Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): event counting and counter semantics.
- [Micrometer Reference – Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): quantile computation, SLO buckets, and aggregability.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapClient`, `ContextSource`, pooling, query builder, and ODM.
- [Spring LDAP – Advanced Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): filters, base DN, scope, returning attributes, and limits.
- [Spring Boot – Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): using Micrometer to export metrics in Spring Boot applications.
- [RFC 4511 – Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): bind, search, search limits, and result codes.
- [RFC 2696 – LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): LDAP pagination and cookies for scanning large datasets.
