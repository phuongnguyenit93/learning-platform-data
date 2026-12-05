# Metrics for Search, Bind, Modify, and Pool in Spring LDAP

## 1. Why Measure Each LDAP Operation Separately?

In a system using **Spring LDAP**, a login or lookup API can depend on multiple steps: acquiring a connection, binding, searching, looking up entries, and occasionally modifying entries. When responses slow down or errors occur, looking solely at an `UP/DOWN` health check is usually not enough to tell whether the cause is networking, authentication, an unindexed query, access permissions, or connection pool contention.

This lesson in the **Operations** chapter of the **SPRING_LDAP** module builds a systematic measurement approach using **Micrometer** and **Spring Boot Actuator**, suitable whether the application uses `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM. Learners will be able to:

1. Define metrics for `search`, `bind`, `modify`, and pools with clear units, measurement scopes, tags, and semantics.
2. Place instrumentation at exact operation boundaries, distinguishing full call latency from LDAP server-side latency.
3. Design counters, histograms, gauges, and alerts aligned with real operational symptoms.
4. Prevent leaking identities, DNs, filters, passwords, or sensitive attributes through telemetry.
5. Test metrics under timeouts, retries, ACL errors, bad credentials, and pool exhaustion.

Examples assume Java 17+, Spring Boot 3.x, `spring-ldap-core`, `spring-boot-starter-actuator`, and a Prometheus registry. Metric names in this lesson are **illustrative conventions**, not a default set guaranteed to be emitted by Spring LDAP out of the box.

## 2. Four Data Groups to Observe

| Group | Operational Question | Core Metrics |
| --- | --- | --- |
| **Search / lookup** | Are searches slow, returning too many entries, failing filter/ACL checks, or hitting time limits? | Total attempts, latency, error rate, result counts, and truncated results |
| **Bind / authentication** | Are directory binds succeeding, slow, or being rejected? | Bind count, success/failure rate, bind duration, network vs. credential errors |
| **Modify / entry writes** | Are write operations failing, slow, or left in an uncertain commit state? | Attempt count, latency, observed outcomes, permission/schema/timeout errors |
| **Connection pool** | Are enough connections/contexts available to borrow, are waiters piling up, or are new connections created frequently? | Active, idle, pending/waiters, max, borrow time, borrow timeouts, validation failures |

**Do not collapse all errors into one "LDAP down" bucket.** A bad bind password and a reset TCP connection can both fail an HTTP request, yet require completely different remediation. A search returning zero entries is valid in many workflows, whereas `noSuchObject` on a base DN may indicate misconfiguration or missing permissions.

### 2.1. What Each Metric Type Measures: Timer, Counter, Gauge, DistributionSummary?

| Micrometer Type | Example | Interpretation |
| --- | --- | --- |
| `Timer` | `directory.ldap.operation` | Completion count and duration per attempt; can publish histograms |
| `Counter` | `directory.ldap.retry.attempts` | Number of retries triggered, monotonically increasing |
| `Gauge` | `directory.ldap.inflight`, `directory.ldap.pool.active` | Instantaneous value at the moment metrics are scraped |
| `DistributionSummary` | `directory.ldap.search.results` | Distribution of entry counts returned by successful searches |
| `LongTaskTimer` (optional) | Multi-minute LDAP sync jobs | Tracks active jobs and their elapsed execution time |

A `Timer` already records completion count, total time, and configured summary statistics. Avoid creating a duplicate `Counter` mirroring the Timer's count unless there is a specific reason: duplicate counts are easily double-counted. **A Gauge is only a point-in-time snapshot at scrape time**; brief spikes between scrapes may not appear.

### 2.2. Distinguishing Request, Operation, and Attempt

One HTTP request can execute multiple LDAP operations. One operation can have multiple **attempts** when retries occur. Align on consistent terminology:

~~~mermaid
flowchart LR
    A["1 HTTP request"] --> B["Logical LDAP search"]
    B --> C["Attempt 1: timeout"]
    B --> D["Attempt 2: success"]
    A --> E["Logical LDAP bind"]
    E --> F["Attempt 1: success"]
~~~

The illustration above shows **one HTTP request, two logical operations, and three LDAP attempts**. If a Timer sits **inside the retry loop**, it records three samples; if it **wraps the whole retry loop**, it records two samples including backoff time. Both are useful, but they must carry distinct names, such as:

- `directory.ldap.operation`: **a single LDAP attempt**, measured from before borrowing a context until the API returns or throws.
- `directory.ldap.request`: an entire logical unit of LDAP work, including retry/backoff if wrapped at that boundary.
- `directory.ldap.retry.attempts`: counts only attempts starting from the second attempt onward.

Never tag a failed first attempt with `outcome=success` just because the final request succeeded; doing so hides network degradation in metrics.

## 3. Designing Metric Names, Units, and Tags

Standardize metric names and tag sets before writing code. One practical design:

| Micrometer Name | Type | Allowed Tags | Readings to Watch |
| --- | --- | --- | --- |
| `directory.ldap.operation` | Timer | `operation`, `outcome`, `error`, `backend` | Attempts/s, p95/p99 duration, error rate |
| `directory.ldap.inflight` | Gauge | `backend` (if applicable) | In-flight LDAP attempts inside the JVM |
| `directory.ldap.search.results` | DistributionSummary | `query_type` | Entries returned per search |
| `directory.ldap.retry.attempts` | Counter | `operation`, `reason` | Retry amplification |
| `directory.ldap.pool.active` | Gauge | `pool` | Contexts currently borrowed |
| `directory.ldap.pool.idle` | Gauge | `pool` | Idle contexts |
| `directory.ldap.pool.pending` | Gauge | `pool` | Threads waiting to borrow |
| `directory.ldap.pool.max` | Gauge | `pool` | Connection/context pool limit |
| `directory.ldap.pool.borrow` | Timer | `pool`, `outcome` | Context borrow latency |
| `directory.ldap.pool.validation.failures` | Counter | `pool` | Broken contexts caught during validation |

Tag value sets must be **small and bounded**:

- `operation`: `search`, `lookup`, `bind`, `modify`, `delete`... (only real operations).
- `outcome`: `success`, `error`.
- `error`: `none`, `auth`, `access`, `network`, `timeout`, `schema`, `server`, `other`.
- `backend` and `pool`: preconfigured logical names such as `primary`, `read-replica`, `authentication`; never derived from user input.
- `query_type`: known query categories such as `find_user_by_uid`, `find_groups_by_member`; never put raw LDAP filters in tags.

**Never use** passwords, user DNs, emails, `uid`, client IPs, dynamic filters, attribute values, phone numbers, or unique trace IDs as metric tags. Such values explode cardinality, inflate storage costs, and can expose sensitive data. When specific incident investigation is required, use access-controlled logs/traces with retention policies and data masking.

## 4. Preparing Micrometer and Actuator

Spring Boot Actuator uses Micrometer as the in-application metrics engine. To export Prometheus metrics, the project needs `spring-boot-starter-actuator` and `micrometer-registry-prometheus` compatible with your Boot version; Spring LDAP does not automatically emit the full business-level metrics shown in the table above.

Example configuration:

~~~yaml
# application.yml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    distribution:
      percentiles-histogram:
        "[directory.ldap.operation]": true
      slo:
        "[directory.ldap.operation]": 50ms,100ms,250ms,500ms,1s,2s

# Illustrative example only; telemetry endpoints must be protected by
# authentication, network policy, and the environment's observability configuration.
~~~

The SLO buckets in YAML only illustrate bucket resolution; real choices must reflect observed latency, user expectations, and traffic volume. Enabling histograms multiplies time-series count by tag combinations × buckets; account for cardinality cost and drop unnecessary tags.

After startup:

- `GET /actuator/metrics` lists registered meters.
- `GET /actuator/metrics/directory.ldap.operation` inspects the timer by Micrometer name once samples exist.
- `GET /actuator/prometheus` exports metrics in Prometheus format if the registry is configured and the endpoint is exposed.

**Securing metric endpoints:** never expose the Prometheus endpoint to the public Internet. Restrict access via Spring Security, a reverse proxy, network policies, or internal monitoring channels. Statistics on failed authentications and topology can be operationally sensitive.

## 5. Writing a Shared Instrumentation Class for LDAP Attempts

The example below wraps a synchronous operation in a Timer. `System.nanoTime()` measures elapsed time; `Timer.record(..., TimeUnit.NANOSECONDS)` records both successes and thrown exceptions. Tag names and error categories are fixed to prevent unintended cardinality growth.

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

import javax.naming.CommunicationException;
import javax.naming.NameNotFoundException;
import javax.naming.NoPermissionException;
import javax.naming.SchemaViolationException;
import javax.naming.ServiceUnavailableException;
import javax.naming.TimeLimitExceededException;
import javax.net.ssl.SSLHandshakeException;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class DirectoryLdapMetrics {
    private final MeterRegistry registry;
    private final AtomicInteger inflight = new AtomicInteger();

    public DirectoryLdapMetrics(MeterRegistry registry) {
        this.registry = registry;
        Gauge.builder("directory.ldap.inflight", inflight, AtomicInteger::get)
                .description("In-flight LDAP attempts in this JVM")
                .register(registry);
    }

    public <T> T measure(String operation, Supplier<T> ldapAttempt) {
        // operation must belong to a fixed set of names defined in code.
        long started = System.nanoTime();
        String outcome = "success";
        String error = "none";
        inflight.incrementAndGet();

        try {
            return ldapAttempt.get();
        } catch (RuntimeException failure) {
            outcome = "error";
            error = categorize(failure);
            throw failure;
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            Timer.builder("directory.ldap.operation")
                    .description("One client LDAP attempt duration")
                    .tags(
                            "operation", operation,
                            "outcome", outcome,
                            "error", error)
                    .register(registry)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);
            inflight.decrementAndGet();
        }
    }

    public void recordSearchResults(String queryType, int count) {
        DistributionSummary.builder("directory.ldap.search.results")
                .baseUnit("entries")
                .tag("query_type", queryType)
                .register(registry)
                .record(count);
    }

    public void recordRetry(String operation, String reason) {
        Counter.builder("directory.ldap.retry.attempts")
                .tags("operation", operation, "reason", reason)
                .register(registry)
                .increment();
    }

    private static String categorize(Throwable error) {
        boolean network = false;
        boolean server = false;
        boolean timeout = false;

        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            // Auth and TLS errors must take priority over an outer connection error.
            if (cause instanceof javax.naming.AuthenticationException) {
                return "auth";
            }
            if (cause instanceof NoPermissionException) {
                return "access";
            }
            if (cause instanceof SSLHandshakeException) {
                return "tls";
            }
            if (cause instanceof SchemaViolationException
                    || cause instanceof NameNotFoundException) {
                return "schema";
            }
            if (cause instanceof TimeLimitExceededException
                    || cause instanceof SocketTimeoutException) {
                timeout = true;
            }
            if (cause instanceof CommunicationException
                    || cause instanceof ConnectException) {
                network = true;
            }
            if (cause instanceof ServiceUnavailableException) {
                server = true;
            }
        }

        if (timeout) return "timeout";
        if (network) return "network";
        if (server) return "server";
        return "other";
    }
}
~~~

This snippet illustrates direct instrumentation. A complete production system should test the error mapper against exceptions returned by the **actual Spring LDAP version and LDAP provider** in use; exceptions may be translated to Spring types and do not always preserve a JNDI cause. If you need to distinguish result codes 49, 50, 51, 52 or Active Directory-specific details, extract them from structured types supported by the provider rather than parsing arbitrary exception message strings.

**Measurement boundary:** the Timer starts right before `ldapAttempt.get()` and stops when the call returns or throws, so it can encompass pool wait, connection creation, implicit service binds, search, mapping, and closing the context. **Never label this metric "server processing time"**, since only the LDAP server knows its exact internal execution time. To isolate pool borrow or implicit binds, instrument those layers directly.

In real deployments, tags such as `operation`, `reason`, and `queryType` must come from **constants/enums**, never directly from request strings. For synchronous code on virtual threads or platform threads, measurement behaves the same way; the gauge counts only code paths that actually pass through the instrumentation class.

### 5.1. Why Not Use a Raw Exception Class Name as a Tag?

Class names can be logged in access-controlled logs for troubleshooting. However, metric tags like `error=some.long.CustomExceptionWithUserId...` cause unstable cardinality and fragmented reports. A fixed classifier with a handful of buckets makes dashboards, alerts, and release comparisons consistent. The `other` bucket should trigger an investigation alert whenever it accounts for an unusual share of errors.

### 5.2. Notes on Retry Counts

If business code invokes `metrics.measure("search",...)` **inside** the retry loop, the Timer records each attempt. Call `metrics.recordRetry("search", "network")` only when actually starting an extra attempt; do not increment the retry counter on the initial attempt, nor when a retry was considered but skipped because the deadline expired.

For LDAP modify, never automatically retry on a socket timeout: the server may have committed the change while the client lost the response. A timer recording `outcome=error` means **the client did not receive a successful confirmation**, not that the directory failed to update the data.

## 6. Measuring Search and Lookup

Search is typically the highest-cost path because of broad scopes, unindexed filters, or large result sets. When instrumenting search, capture at least:

- **Per-attempt latency** and error category;
- **Returned entry count** when the search completes;
- **Bounded query type**, e.g., `find_user_by_uid`;
- Rates of **zero results** and **truncated/limit exceeded** if business logic needs to distinguish them;
- Timeouts, size limits, referrals, and page counts when those features are used.

Example looking up a user by `uid`:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class DirectorySearchService {
    private static final String QUERY_TYPE = "find_user_by_uid";

    private final LdapTemplate ldapTemplate;
    private final DirectoryLdapMetrics metrics;

    public DirectorySearchService(
            LdapTemplate ldapTemplate,
            DirectoryLdapMetrics metrics) {
        this.ldapTemplate = ldapTemplate;
        this.metrics = metrics;
    }

    public List<String> findCommonNames(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        List<String> names = metrics.measure("search", () -> {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
            controls.setReturningAttributes(new String[] {"cn"});
            controls.setCountLimit(5);
            controls.setTimeLimit(1500);  // ms, search limit

            String filter = new EqualsFilter("uid", uid).encode();

            return ldapTemplate.search(
                    "ou=people",
                    filter,
                    controls,
                    (AttributesMapper<String>) attrs -> {
                        Attribute cn = attrs.get("cn");
                        if (cn == null) {
                            throw new IllegalStateException(
                                    "cn attribute is unavailable");
                        }
                        return String.valueOf(cn.get());
                    });
        });

        metrics.recordSearchResults(QUERY_TYPE, names.size());
        return names;
    }
}
~~~

The search value is encoded via `EqualsFilter` instead of concatenating raw user input into an LDAP filter. The search base `ou=people` is relative to the base DN configured in `ContextSource`; `ONELEVEL_SCOPE` examines only immediate children and does not traverse nested OUs automatically. Choose scope, filters, and indexes to fit the actual DIT/schema.

### 6.1. Three Frequently Misunderstood Cases

**Valid zero-entry return:** the user does not exist or matches no filter. This is `outcome=success` for a search, accompanied by a result count of 0; never equate zero results with LDAP unavailability.

**Truncated result sets:** if an API requests up to 5 entries and receives 5, that does not prove the directory holds only 5 entries. If business logic must detect truncation, design dedicated search handling and status indicators; never treat `count == limit` as definitive proof of truncation.

**Slow query while the server is healthy:** an unindexed `search` can be slow while single-DN lookups stay fast. Compare p95 by `query_type` alongside server index/search logs instead of concluding the entire LDAP server is unhealthy.

When using paged searches, track page count, entry count, and total session duration; retrying a single page can produce duplicates if matching entries change between pages. If reads run via `LdapClient` or ODM, place instrumentation at the corresponding business boundary; avoid double-instrumenting the same call across multiple layers and summing metrics as if they were independent requests.

## 7. Measuring Bind: Distinguishing Authentication from Connectivity

"Bind" can carry two different operational meanings:

1. **Service bind:** the application uses a service DN/password to open a context and then perform searches.
2. **User bind:** the application validates a user's login credentials.

When `LdapTemplate` borrows a context and performs an implicit service bind, that duration may be **folded into the search timer**. To measure every actual service bind separately, instrument `ContextSource`/the connection layer or collect server-side LDAP metrics; wrapping `LdapTemplate.search` alone does not yield accurate "bind latency."

You can measure an explicit user bind invoked via `ContextSource`:

~~~java
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;
import org.springframework.stereotype.Service;

@Service
public class DirectoryBindService {
    private final ContextSource contextSource;
    private final DirectoryLdapMetrics metrics;

    public DirectoryBindService(
            ContextSource contextSource,
            DirectoryLdapMetrics metrics) {
        this.contextSource = contextSource;
        this.metrics = metrics;
    }

    public void verify(String userDn, String password) {
        if (userDn == null || userDn.isBlank()
                || password == null || password.isBlank()) {
            throw new IllegalArgumentException("Credentials are required");
        }

        metrics.measure("bind", () -> {
            DirContext context = null;
            try {
                // DN and password must never be placed in metrics or logs.
                context = contextSource.getContext(userDn, password);
                return Boolean.TRUE;
            } finally {
                LdapUtils.closeContext(context);
            }
        });
    }
}
~~~

In this example, failed authentication throws an exception so the caller can translate it into a security-compliant login response. If a method catches credential errors and **returns false inside** `metrics.measure`, the metric would wrongly record `outcome=success`. Let the instrumentation observe the error and handle the exception higher up, or pass the auth outcome into a dedicated measurement API.

To prevent account-enumeration attacks through error messages, keep user-facing messages generic; metrics may distinguish `auth` from `network`, provided access to metrics is properly restricted. Never include `userDn`, `uid`, email, password, or session data in tags. If the application uses Spring Security's LDAP `AuthenticationManager`, instrument at the real authentication boundary and record the outcome after the auth mechanism decides; never issue an extra bind solely to emit a metric, as that adds load and risks locking accounts.

### 7.1. Analyzing Bind Failure Rates

A spike in `auth` errors may stem from users mistyping passwords or an expired service secret. Distinguish these using a **logical bind purpose** tag, such as `bind_purpose=service` or `user`, if your system can tag it **without revealing identities**. Cross-check LDAP server logs, account lockout policies, secret rotations, and deployment timestamps.

`auth_failure` should not automatically count as "LDAP server availability failure" in infrastructure SLOs. A wrong user password does not mean the directory is unavailable.

## 8. Measuring Modify and Write Operations

`modify`, `add`, `delete`, and `modDN` mutate directory state and therefore must be separated from searches and binds on dashboards. For modify operations, track:

- Attempts and latency by operation;
- Client-observed outcome (`success`, `error`, and error category);
- Operations rejected by ACLs, schema constraints, or optimistic concurrency checks, if used;
- Timeouts/network drops after sending the request where **commit status remains unknown**.

Example modifying a single attribute on an application-constructed/controlled DN:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryModifyService {
    private final LdapTemplate ldapTemplate;
    private final DirectoryLdapMetrics metrics;

    public DirectoryModifyService(
            LdapTemplate ldapTemplate,
            DirectoryLdapMetrics metrics) {
        this.ldapTemplate = ldapTemplate;
        this.metrics = metrics;
    }

    public void replaceDescription(Name entryDn, String description) {
        metrics.measure("modify", () -> {
            ModificationItem update = new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("description", description));

            ldapTemplate.modifyAttributes(
                    entryDn, new ModificationItem[] {update});
            return null;
        });
    }
}
~~~

**Prerequisites before running:** `entryDn` must be a relative or absolute DN matching the project's `ContextSource` configuration and verified to belong to an updatable branch; the bind account must have ACLs restricted strictly to the required attributes. Never allow HTTP clients to supply arbitrary DNs or attribute names to bypass access controls.

On a network error after sending a modify, the Timer records `outcome=error` because the client did not receive confirmation. The LDAP server may have committed the change and lost the response; **never interpret an error metric as "write definitely failed."** Inspect server audit logs, current entry state, and idempotency/compare-and-set mechanisms before attempting recovery. Never auto-retry modifies merely on timeout.

## 9. Connection Pools: Measuring the Real Resource

LDAP connection pools may live inside the **JNDI provider**, `PoolingContextSource`, or a custom application-configured pool. Different pool implementations do not share a single default metrics API.

Priority operational metrics:

| Metric | Meaning | When Abnormal |
| --- | --- | --- |
| `active` | Connections/contexts currently borrowed | Sustained near `max` suggests pool exhaustion or slow operations |
| `idle` | Idle connections/contexts | Consistently 0 under rising load may signal insufficient capacity |
| `pending`/`waiters` | Requests waiting to borrow | The pool has become a bottleneck; latency rises before LDAP calls run |
| `max` | Pool capacity limit | Compare against replica count and LDAP server connection limits |
| Borrow latency | Time to acquire a context | p95/p99 spikes under pool contention |
| Borrow timeout/rejection | Failed to borrow before deadline | Sign of pool exhaustion or overly aggressive borrow timeouts |
| Create/close/evict/validation failure | Context lifecycle | High pool churn, stale sockets, or LDAP/network instability |

**Critical technical boundary:** `LdapContextSource.setPooled(true)` enables JNDI provider pooling, but that API does not guarantee exposing `active`/`pending`/`borrow time` to Micrometer. Never create a gauge named `directory.ldap.pool.active` backed by active method calls; that measures **in-flight LDAP calls**, not actual connections borrowed from a pool.

If the application uses **Apache Commons Pool 2** and **has direct access to the real `GenericObjectPool<?>`**, you can register gauges against the pool API:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.apache.commons.pool2.impl.GenericObjectPool;

public final class CommonsPoolLdapMeters {
    private CommonsPoolLdapMeters() {}

    public static void bind(
            MeterRegistry registry,
            String poolName,
            GenericObjectPool<?> pool) {

        Gauge.builder("directory.ldap.pool.active",
                        pool, p -> p.getNumActive())
                .tag("pool", poolName)
                .register(registry);

        Gauge.builder("directory.ldap.pool.idle",
                        pool, p -> p.getNumIdle())
                .tag("pool", poolName)
                .register(registry);

        Gauge.builder("directory.ldap.pool.pending",
                        pool, p -> p.getNumWaiters())
                .tag("pool", poolName)
                .register(registry);

        Gauge.builder("directory.ldap.pool.max",
                        pool, p -> p.getMaxTotal())
                .tag("pool", poolName)
                .register(registry);
    }
}
~~~

The snippet above **requires a real pool exposing the `GenericObjectPool` API and the `commons-pool2` dependency**. It is not a built-in API for inspecting an internal JNDI pool. If a `PoolingContextSource` wrapper does not expose the pool or uses a different library, use library-supported APIs/JMX metrics or instrument borrow/return at a permitted layer. Never alter pool architecture solely to wire a gauge, and never report estimated values as real pool metrics.

### 9.1. Gauges and Object Lifecycle

Micrometer typically holds weak references to objects observed by gauges. The pool object must be long-lived with a strong reference from the container/bean; if the pool is garbage-collected, gauges may disappear or report `NaN`. Never instantiate a separate pool just to bind metrics: bind **the exact pool instance serving LDAP traffic**.

### 9.2. Pool Borrow Latency vs. Connect/Read Timeouts

A call might wait 900 ms to borrow a context and spend 100 ms executing a search, totaling 1 second. A Timer wrapping the whole service method shows 1 second, yet without a borrow metric an operator might mistakenly try optimizing LDAP filters. Measuring borrow time requires instrumenting the actual borrow API across successes, timeouts, and rejections; never subtract an unrelated LDAP server latency number from a client search Timer to infer borrow wait time.

With pooling, idle connections may be closed by firewalls. Monitor validation failures, eviction/close activity, and error rates on the first operation after idle periods. Never assume increasing `maxTotal` always helps: more open connections can overload the LDAP server.

## 10. From Metrics to Dashboards and Alerts

A minimal dashboard should place side by side:

1. **Throughput:** search/bind/modify attempts/s, broken down by outcome.
2. **Latency:** p50/p95/p99 by operation and `query_type` when sample volume is sufficient.
3. **Failure:** auth, ACL, network, timeout, server errors; distinguish config issues from LDAP outages.
4. **Load:** in-flight attempts, pool active/idle/pending, LDAP server connections, and CPU.
5. **Retries:** attempt amplification, retry exhaustion, and end-to-end latency.
6. **Data volume:** search result counts, page counts, and hit limits.
7. **Business impact:** login error rate or API failures caused by LDAP, separated from mistyped user credentials.

### 10.1. PromQL Query Examples

When a Micrometer `Timer` named `directory.ldap.operation` is exported via the Prometheus registry, common metric names are `directory_ldap_operation_seconds_count` and `directory_ldap_operation_seconds_bucket`. Verify exact names from `/actuator/prometheus`, as Micrometer versions, registry config, histograms, and meter filters can alter emitted names and series.

~~~promql
# Throughput of LDAP search attempts/s (all outcomes).
sum(rate(directory_ldap_operation_seconds_count{
  operation="search"
}[5m]))

# Error ratio of search attempts over 5 minutes.
sum(rate(directory_ldap_operation_seconds_count{
  operation="search",outcome="error"
}[5m]))
/
clamp_min(sum(rate(directory_ldap_operation_seconds_count{
  operation="search"
}[5m])), 1e-9)

# p95 latency of search attempts, only when histogram buckets are enabled.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(directory_ldap_operation_seconds_bucket{
      operation="search"
    }[5m])
  )
)

# Average number of executing LDAP attempts (instantaneous value per JVM).
sum(directory_ldap_inflight)
~~~

These PromQL queries are dashboard templates; aggregating p95 properly requires identically defined, enabled histogram buckets. **Never average per-instance p95 values to estimate cluster-wide p95.** If histograms are disabled, track counts, total duration, and averages; never synthesize p95 from averages.

### 10.2. Designing Meaningful Alerts

| Signal | Suggested Alert | Priority Action |
| --- | --- | --- |
| Sustained rise in network/timeout error rate | LDAP dependency degradation alert | Check DNS, network, LDAP server, TLS, pool, and timeouts |
| Sudden spike in bind auth failures | Dedicated authentication alert | Cross-check secret rotation, brute-force protection, and account lockouts |
| Rising search p95 and result counts | Slow search alert | Inspect filters, indexes, scope, paging, and entry sizes |
| Rising pool pending, active near max | Pool contention alert | Inspect borrow time, leaks, idle validation, concurrency, and server capacity |
| Rising modify timeouts | Uncertain write-state alert | Audit server logs and entry states before retrying |
| Rising retries while final requests succeed | Retry-masked degradation alert | Investigate underlying errors and end-to-end API p95 impact |

Concrete thresholds must derive from SLOs and baselines; avoid claiming every LDAP search across all systems must stay below a single universal threshold. During low-traffic intervals, enforce a **minimum sample threshold** so one error out of one request does not fire a meaningless 100% error-rate alert. Separate long paged searches from short lookups when their costs differ.

## 11. Metrics, Timeouts, Retries, and Safety

When using `LdapContextSource` with JNDI, two common properties are `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` (in milliseconds). Searches may add `SearchControls.setTimeLimit(...)`; pools may add borrow timeouts. These have distinct scopes and do not guarantee a hard deadline for the entire HTTP request.

Implications for metrics:

- Service-layer `directory.ldap.operation` can include connect, TLS, implicit bind, borrow wait, search, and mapping; label it `client attempt latency`.
- `directory.ldap.pool.borrow` measures borrow wait only when instrumented at the real pool API.
- `directory.ldap.request` should include retries and backoff if the goal is measuring business operation latency.
- When a call times out, client metrics reflect **the observed client outcome**. For modify, the server may have committed even though the client recorded an error.
- When backend servers chase referrals or run multi-page searches, count sub-operations separately if fine-grained analysis is required.

When read retries are enabled:

~~~mermaid
flowchart LR
    A["Request logic"] --> B["LDAP attempt 1"]
    B -->|Network error| C["Timer: error; retry counter +1 before retrying"]
    C --> D["Backoff + jitter"]
    D --> E["LDAP attempt 2"]
    E -->|Success| F["Timer: success"]
    F --> G["Request Timer: total duration"]
~~~

Instrumentation should record **one timed attempt per try**, without double-counting in both a wrapper and an inner call using the same metric. When a retry is skipped due to deadline expiration, increment the retry counter only if an attempt actually starts; emit a separate `retry.skipped` metric if you want to track skipped retries.

Never automatically retry `invalidCredentials`, `insufficientAccessRights`, schema, or TLS certificate errors. Never add retries because bind error rates climb: doing so can lock out accounts and overload the server. When a pool is full, coordinate backoff and rate limiting with concurrency caps instead of letting threads queue unboundedly.

## 12. Hands-On Practice: Implementing and Verifying Metrics

**Scenario:** A Spring Boot service looks up users from LDAP, authenticates via bind, and supports updating the `description` attribute in a test environment. The service connects over LDAPS with an appropriately scoped service account; the environment provides a test LDAP server, dummy data, and internal metric access.

### 12.1. Preparation

1. Add Actuator and the Micrometer Prometheus registry compatible with Spring Boot.
2. Expose `/actuator/prometheus` strictly within a secured monitoring scope.
3. Apply `DirectoryLdapMetrics` at actual search/bind/modify boundaries.
4. If the pool exposes a metrics API, bind gauges to the **live pool instance**; otherwise note explicitly that pool internals are unavailable rather than fabricating metrics.
5. Build a dashboard showing counts, error rates, p95 latency, retry counts, in-flight attempts, and pool saturation.

### 12.2. Test Matrix

| Case | How to Trigger in Test Environment | Expected Metric or Behavior |
| --- | --- | --- |
| M1 | Search returns one entry | `search/success` Timer +1; search results records 1 |
| M2 | Valid search finds no entries | `search/success` Timer +1; results records 0 |
| M3 | Invalid search base/filter | Error category recorded; no fake empty result |
| M4 | Read timeout error | `search/error/timeout` increments when classifier matches |
| M5 | Bind with wrong credentials | `bind/error/auth` increments; no password/DN in tags |
| M6 | Successful bind | `bind/success` increments; latency recorded |
| M7 | Authorized modify in lab | `modify/success` increments; verify entry actually changed |
| M8 | Modify rejected by ACL | `modify/error/access` increments; data unchanged |
| M9 | Response lost after modify | Client error recorded; verify commit via server log / re-read |
| M10 | Pool near max with waiters | Active/pending gauges and borrow latency rise if exposed by pool |
| M11 | Pool returns broken stale connection | Validation/borrow failure metric increments per pool support |
| M12 | Retry a search that fails once then succeeds | Two attempts measured; one logical request, one retry |
| M13 | 500 distinct users run the same search type | Time-series count does **not** grow with `uid` count |
| M14 | Shut down test LDAP server | Network errors, latency, in-flight, and readiness reflect outage accurately |

Run modify tests strictly on dummy lab entries; never simulate faults by shutting down a production directory. For case M9, simulate response loss with a lab fault proxy and reconcile the entry; never treat the client exception as proof the modify did not run.

### 12.3. Dashboard Interpretation Exercise

Suppose over 5 minutes the system records:

| Operation | Attempts | Success | Errors | Avg latency | p95 latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Search | 12,000 | 11,880 | 120 | 80 ms | 420 ms |
| Bind | 3,000 | 2,820 | 180 | 120 ms | 650 ms |
| Modify | 500 | 490 | 10 | 140 ms | 500 ms |

These figures are hypothetical for the exercise. Calculate the error rates:

- Search: `120 / 12,000 = 1%`.
- Bind: `180 / 3,000 = 6%`.
- Modify: `10 / 500 = 2%`.

**Analysis questions:** Does a 6% bind error rate mean directory availability is only 94%? You cannot draw that conclusion without separating wrong-password auth failures from network, ACL, and server errors. Why is search p95 so much higher than average? Inspect histograms, query types, pool wait, and indexes rather than relying on averages. With 2% modify errors, how many actually failed to commit on the server? Client-side metrics alone cannot tell.

### 12.4. Completion Criteria

The exercise is complete when:

- Real operations emit metrics with consistent names, units, and tags;
- The Timer reflects actual **attempts**, not only the final request outcome;
- Bind auth error rates are separated from LDAP unavailability errors;
- Search results and query types are measured without leaking `uid` or LDAP filters;
- Modify timeouts are reported as client errors with potentially unknown commit state;
- Pool metrics reflect an API observing the **actual pool** or are documented as unavailable;
- The Prometheus endpoint is secured and dashboards expose no user data;
- Timeouts, retries, ACL denials, and high load are verified in the lab.

## 13. Operational Checklist

- [ ] Defined distinct measurement boundaries for search, bind, modify, pool borrow, and HTTP requests.
- [ ] Separated **attempt** from **logical operation**, especially with retries enabled.
- [ ] Used Timer, Counter, Gauge, and DistributionSummary with proper semantics and no double-counting.
- [ ] Tracked throughput, p95/p99 latency, error rate, and search result counts.
- [ ] Separated bind authentication failures from network/TLS/server errors.
- [ ] Instrumented modify operations alongside a workflow for uncertain write outcomes.
- [ ] Pulled pool metrics from the live pool instance, covering active/idle/pending/max and borrow latency if supported.
- [ ] Kept tag sets small and bounded; excluded `uid`, email, DN, filter, password, IP, and unique session IDs.
- [ ] Configured histograms/percentiles according to SLOs with controlled time-series cardinality.
- [ ] Correlated client metrics with server logs, business SLOs, and minimum-sample alert guards.
- [ ] Aligned readiness and liveness with actual LDAP dependencies; avoided mass restarts during brief LDAP slowdowns.
- [ ] Protected Actuator/Prometheus endpoints with authentication and network policies.
- [ ] Tested against dummy data in non-production environments without out-of-scope mutations.

When instrumenting **Spring LDAP**, the golden rule is that **metrics must state truthfully what they measured**. A Timer around `LdapTemplate` reports how long the client waited for that operation; it does not prove internal LDAP server processing time. An application in-flight gauge is not a pool's active-connection gauge, and a client-side modify error does not mean data went unwritten. Respecting these boundaries keeps LDAP observability accurate for operations, security, and incident response.
