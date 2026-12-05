# Measuring Connection, Authentication, and Search Time

## Learning Objectives

After this lesson, learners can:

1. Distinguish **context/connection acquisition time**, **LDAP authentication (bind) time**, and **search time** in a **Spring Data LDAP / Spring LDAP** application.
2. Place measurement points in the right locations when using `ContextSource`, `LdapTemplate`, and repositories; recognize which phases cannot be separated accurately with a single API call.
3. Use `System.nanoTime()` and **Micrometer `Timer`** to collect duration, error rate, and latency percentiles.
4. Read dashboards to distinguish connection bottlenecks, authentication issues, and slow queries; understand the impact of TLS, connection pools, schema, indexes, and result volume.
5. Design logs/metrics with diagnostic value while still protecting passwords, DNs, filters, and user data.

This lesson belongs to the **Observability** chapter of the `SPRING_DATA_LDAP` module: accessing LDAP through repositories and mapping hierarchical entries to Java objects, along with related topics such as DNs, `objectClass`, schema, `LdapTemplate`, CRUD, safe filters, secure connections, and testing against a directory.

## 1. Why Measure by Phase?

A login API can take 900 ms even though the repository call is only one line long. To fix the right root cause, we must answer:

- **Is acquiring the context slow?** The application might be waiting for an idle connection, resolving DNS, opening TCP, negotiating TLS, or binding with a service account.
- **Is authentication slow?** The application might have to search for the user's DN first and then bind using the password; the server might also be overloaded or contacting another directory.
- **Is searching slow?** The LDAP filter, search scope, unindexed attributes, server, network, or number of returned entries/attributes can all contribute.
- **Is mapping slow?** After receiving the data, Spring Data LDAP still has to instantiate Java objects, process multi-valued attributes, and complete the application call flow.

If we only measure total "API time" or total "LDAP time", these causes are lumped together, making diagnosis very difficult.

### A Typical LDAP Flow

```mermaid
flowchart LR
    A["Java Application"] --> B["ContextSource / pool"]
    B --> C["DNS + TCP + TLS\nif creating new connection"]
    C --> D["Authentication Bind"]
    D --> E["Search request"]
    E --> F["Directory server\nfilter + return entries"]
    F --> G["Read results + ODM mapping"]
    G --> H["Repository / Service"]
```

The diagram describes a **logical flow**; it does not claim that every Java API exposes a measurement point for each box. For example, JNDI may defer part of connection setup until an operation actually uses the context; pooling also makes several steps disappear from any single query execution.

## 2. Defining Measurement Boundaries

Before placing timers, clearly define the **start**, **end**, and **scope of work included**.

| Proposed Metric | Start → End | Includes | Should Not Be Interpreted As |
| --- | --- | --- | --- |
| `context_acquire` | Before → after `ContextSource.getReadOnlyContext()` | Acquiring/initializing `DirContext`; may wait on pool and perform connect, TLS, bind | "Pure TCP connect" or "pure TLS handshake" |
| `bind_context_total` | Before → after `ContextSource.getContext(dn, password)` | Acquiring a context with the requested identity; usually includes connect/TLS/bind | Only password verification time at the server |
| `authentication_e2e` | Before → after the full application authentication flow | May include searching entry by `uid`, obtaining DN, binding, and authentication logic | Synonymous with a single bind command |
| `search_e2e` | Before → after `LdapTemplate.search(...)` or repository call | Acquiring context, searching, iterating results, mapping, and releasing resources per the API | Pure "LDAP server execution time" |
| `search_on_context` | After context is acquired → after iterating all results | Sending search, server processing, transmitting/iterating results | Excluding network time or mapping time |
| `directory_request_e2e` | Entry → exit of a business API calling LDAP | LDAP along with other application steps | Only LDAP time |

**Key takeaway:** `search_e2e` normally **already contains** context acquisition time. Do not directly add `context_acquire` measurements from a separate probe to `search_e2e` and treat that as total time: different requests, different pool states, and potential double counting.

### 2.1. "Connecting" Can Be Multiple Steps

For LDAP over `ldaps://`, a new connection may involve:

1. Resolving the hostname to a network address.
2. Opening a TCP socket.
3. Establishing TLS and verifying certificates.
4. Binding with a service account or the account being authenticated.
5. Returning `DirContext` to Spring LDAP.

With **StartTLS**, the timing of TLS negotiation can differ from direct LDAPS flows. With **connection pooling**, acquiring a context may simply borrow an object that is already connected and authenticated. Some JNDI providers may initialize connections lazily; therefore, measuring only `getReadOnlyContext()` does not always prove that TCP/TLS has already occurred.

If it is necessary to separate DNS, TCP, TLS, and LDAP bind, you need **additional telemetry at the network/client provider/server layer**, such as TLS events, pool telemetry, and server logs. The repository API itself does not provide built-in precise stopwatches for each of those phases.

### 2.2. Authentication Often Consists of Two Operations

A typical login flow is:

```text
username -> search by (uid=...) -> find DN
         -> bind with DN + password -> authentication result
```

The `LdapTemplate.authenticate(LdapQuery, String)` method searches for a matching entry before attempting to bind with the password. Therefore, timing this method measures **end-to-end authentication**, including finding the DN; if you use `ContextSource.getContext(principal, credentials)` when the DN is already known, the measurement has a narrower scope but still usually includes connection/TLS overhead. Depending on the Spring LDAP version, the return behavior or exception throwing of `authenticate` overloads also differs; follow your project's API.

### 2.3. When Does a Search End?

With `LdapTemplate.search(...)` returning a `List<T>`, the call duration includes processing results before returning the list. With queries returning streams, cursors, or paged processing if applicable, **do not stop the timer as soon as the lazy object is received**; you must account for iterating and closing the stream/`NamingEnumeration`. When using a repository, measure around `findBy...` or `findAll...` to capture the latency seen by the caller, including the cost of mapping LDAP entries to Java objects.

## 3. Choosing a Timing Technique

### 3.1. Use a Monotonic Clock for Elapsed Time

In the JVM, use `System.nanoTime()` to measure elapsed time intervals:

```java
long start = System.nanoTime();
try {
    // Call LDAP
} finally {
    long elapsedNanos = System.nanoTime() - start;
    // Send elapsedNanos to the metrics system.
}
```

`System.currentTimeMillis()` is useful for recording **event timestamps** in logs, but it can be affected by system clock adjustments; it is not a good choice for elapsed time. Do not use `nanoTime()` as a timestamp to compare directly across two JVMs.

### 3.2. Collect Distributions Instead of Only Averages

One fast request does not prove a directory is healthy. Metrics that should be observed together:

| Metric | Question Answered |
| --- | --- |
| Count / throughput | How many LDAP calls happen per second? |
| Mean | Overview of average duration over a measurement interval |
| p50 | Typical latency |
| p95 / p99 | How many requests experience tail latency? |
| Error rate | How many calls fail or return infrastructure errors? |
| Timeouts | Are connect/read operations or searches exceeding time limits? |
| In-use / idle / waiting pool | Is there connection contention as load increases? |

Using **Micrometer `Timer`** (exportable to Prometheus via Spring Boot Actuator) records count, total time, and—when configured with appropriate histograms/percentiles—latency percentiles.

## 4. Measuring Search Time with Micrometer

### 4.1. Spring LDAP Service Example

Measure directly around the search operation using `LdapTemplate`. Assume the application already configures Spring LDAP, `LdapTemplate`, and `MeterRegistry` (for instance, with Micrometer in Spring Boot):

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class ObservedPersonSearch {

    private final LdapTemplate ldapTemplate;
    private final MeterRegistry meterRegistry;

    public ObservedPersonSearch(
            LdapTemplate ldapTemplate, MeterRegistry meterRegistry) {
        this.ldapTemplate = ldapTemplate;
        this.meterRegistry = meterRegistry;
    }

    public List<String> findUsernames(String username) {
        return timed("search_e2e", () ->
            ldapTemplate.search(
                query()
                    .base("ou=people")
                    .attributes("uid")
                    .where("uid").is(username),
                (AttributesMapper<String>) attributes ->
                    (String) attributes.get("uid").get()
            )
        );
    }

    private <T> T timed(String phase, Supplier<T> operation) {
        long started = System.nanoTime();
        String outcome = "success";

        try {
            return operation.get();
        } catch (RuntimeException | Error failure) {
            outcome = "error";
            throw failure;
        } finally {
            Timer.builder("ldap.client.duration")
                .description("Elapsed time of client-side LDAP operations")
                .tag("phase", phase)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(meterRegistry)
                .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }
}
```

**Key points when reading this code:**

- `phase=search_e2e` is measured from **before calling `LdapTemplate.search` until the method returns or throws**. Thus it includes acquiring the context, executing the search, iterating entries, mapping `uid`, and releasing resources per Spring LDAP's mechanism.
- `LdapQueryBuilder.where("uid").is(username)` handles the input value through the filter builder API. Avoid manual string concatenation like `"(uid=" + username + ")"`, which can lead to LDAP filter injection.
- `Timer` accepts values in nanoseconds; the monitoring backend may represent them in seconds. Do not manually convert units incorrectly.
- `outcome` has only two fixed values. Do not put `uid`, email, DN, password, or raw LDAP filters into tags; they can both contain sensitive data and cause **cardinality** explosion.
- The example assumes the entry has a `uid` attribute and the account has read permission; if the server hides the attribute, the mapping step may throw an error and will be counted under `outcome=error`.

In high-traffic projects, you can cache pre-registered `Timer` instances for bounded tag combinations to reduce repeated registration overhead; naming and tag conventions must remain consistent across services.

### 4.2. Measuring Repositories at the Right Boundary

When the application uses a Spring Data LDAP repository to map entries to Java objects:

```java
public PersonEntry findOneByUid(String uid) {
    return timed("repository_lookup_e2e",
        () -> personRepository.findByUsername(uid));
}
```

This is illustrative code with a hypothetical repository declaring `findByUsername(String uid)` matching the entity. The timer measures **caller-observed latency**, including the cost of Spring Data LDAP and Object-Directory Mapping (ODM); it cannot by itself tell how many milliseconds came from the server search versus the mapper.

If a single request calls multiple repository methods, place an additional timer at the service level to capture total business duration, avoiding assuming individual timers sum up cleanly when intervening logic exists.

## 5. Measuring Context Acquisition and Bind Time

### 5.1. Measuring Context Acquisition

`ContextSource.getReadOnlyContext()` returns a `DirContext` used for reading. When measuring, you must close the context to return the connection or resources to the managing source:

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public void measureContextAcquisition(
        ContextSource contextSource, MeterRegistry registry)
        throws NamingException {

    long started = System.nanoTime();
    DirContext context = null;
    String outcome = "success";

    try {
        context = contextSource.getReadOnlyContext();
    } catch (NamingException failure) {
        outcome = "error";
        throw failure;
    } finally {
        registry.timer(
            "ldap.client.duration",
            "phase", "context_acquire",
            "outcome", outcome
        ).record(System.nanoTime() - started, TimeUnit.NANOSECONDS);

        if (context != null) {
            try {
                context.close();
            } catch (NamingException closeFailure) {
                registry.counter("ldap.client.context.close.errors")
                        .increment();
            }
        }
    }
}
```

Here, the timer's endpoint lies **before closing the context**. Therefore, this is a **context acquisition** metric and does not include the cost of returning the connection to the pool. If you want to measure the entire borrow/return lifecycle, you must place an outer timer around both steps.

**Measurement limitation:** fast context acquisition may occur because the pool already has ready connections; some providers may perform network I/O later. You should not name this metric `tcp_connect_ms` or `tls_handshake_ms`.

### 5.2. Measuring Authentication with a Known DN

`ContextSource.getContext(principal, credentials)` creates an authenticated context using the provided credentials. In a controlled test, you can measure it as follows:

```java
import javax.naming.AuthenticationException;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public boolean checkBind(
        ContextSource source,
        MeterRegistry registry,
        String userDn,
        String password) throws NamingException {

    long started = System.nanoTime();
    String outcome = "success";
    DirContext context = null;

    try {
        context = source.getContext(userDn, password);
        return true;
    } catch (AuthenticationException invalidCredentials) {
        outcome = "invalid_credentials";
        return false;
    } catch (NamingException directoryFailure) {
        outcome = "directory_error";
        throw directoryFailure;
    } finally {
        registry.timer(
            "ldap.client.duration",
            "phase", "bind_context_total",
            "outcome", outcome
        ).record(System.nanoTime() - started, TimeUnit.NANOSECONDS);

        if (context != null) {
            try {
                context.close();
            } catch (NamingException closeFailure) {
                registry.counter("ldap.client.context.close.errors")
                        .increment();
            }
        }
    }
}
```

This snippet is intended for **bind-boundary diagnostics** when the DN is already known and you are authorized to perform the test. In a real authentication application, follow Spring Security LDAP or your existing authentication flow rather than designing a login policy solely from this example.

Three important points:

- `invalid_credentials` is an expected business outcome; it should be **classified separately** from `directory_error` (such as timeouts or lost connections). A rate of failed logins does not mean the LDAP service is failing.
- The `bind_context_total` measurement may include TCP/TLS creation and is not solely the server's password check time. Per Spring LDAP documentation, `getContext(principal, credentials)` does not use native Java LDAP pooling to avoid reusing stale credentials.
- Do not record `userDn`, `password`, exception messages containing query data, or sensitive bind details in metrics/logs. If you need to track specific users during an investigation, use an appropriately authorized and stored audit stream.

### 5.3. Measuring a Login Flow That Searches for DN

If the application uses:

```java
ldapTemplate.authenticate(
    query().base("ou=people").where("uid").is(username),
    password
);
```

then the timer wrapping **the entire call** should be labeled `authentication_e2e`, because the API may search for the DN by `uid` before binding.

For example:

```text
authentication_e2e
  = search DN by filter
  + establish/acquire required context
  + bind with password
  + resulting overhead/processing
```

These are **logical components**, not necessarily separate timers that sum up exactly. When authentication is slow, additionally measure the search used to locate the DN and test binding with a known DN in a test environment to isolate the cause; never expose or use real passwords for load tests.

## 6. When You Need to Separate Context and Search on the Same Connection

Normally `LdapTemplate.search(...)` is the measurement point to use in production systems. During deep investigation, you can run a **controlled JNDI probe**, measuring context acquisition time and search execution time on that very same context. This reduces skew caused by two tests running over different connections.

Example for Java 17 and above:

```java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import org.springframework.ldap.core.ContextSource;

public final class LdapProbe {
    public record ProbeTimes(
            long contextNanos, long searchNanos, int matches) {}

    public ProbeTimes probe(ContextSource source, String username)
            throws NamingException {

        long startContext = System.nanoTime();
        DirContext context = source.getReadOnlyContext();
        long endContext = System.nanoTime();

        try {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
            controls.setReturningAttributes(new String[] { "uid" });
            controls.setCountLimit(50);

            long startSearch = System.nanoTime();
            NamingEnumeration<SearchResult> results =
                context.search(
                    "ou=people",
                    "(uid={0})",
                    new Object[] { username },
                    controls
                );

            int matches = 0;
            try {
                while (results.hasMore()) {
                    results.next();
                    matches++;
                }
            } finally {
                results.close();
            }
            long endSearch = System.nanoTime();

            return new ProbeTimes(
                endContext - startContext,
                endSearch - startSearch,
                matches
            );
        } finally {
            context.close();
        }
    }
}
```

Keep these limitations in mind:

- `contextNanos` measures acquiring `DirContext`; if the provider defers connection creation, part of the socket/bind cost may shift into `searchNanos`.
- `searchNanos` includes sending the request, server processing, transmitting the response, and **iterating the entire `NamingEnumeration`**. It does not reflect server query execution time alone and excludes ODM mapping.
- The `"(uid={0})"` parameter with JNDI `filterArgs` safely handles substituting values into the filter; do not concatenate input directly into the filter string.
- `setCountLimit(50)` limits the number of returned entries according to provider/server capabilities; choose a realistic number for the probe's goal. If the query is truncated by the limit, the result does not represent a full-data query.
- This example is for **diagnostics**; in production, use Spring LDAP APIs, standardize `close()` error handling, and apply appropriate query limits. When a probe fails, the metrics system should record the duration of failures as well, not only successes.

## 7. Reading Metrics on Dashboards

Assuming you use Spring Boot Actuator with the Prometheus registry and have enabled histograms as in the example in Section 4, some PromQL query patterns might be:

### End-to-End Search p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(ldap_client_duration_seconds_bucket{
      phase="search_e2e"
    }[5m])
  )
)
```

### Search Rate by Outcome

```promql
sum by (outcome) (
  rate(ldap_client_duration_seconds_count{
    phase="search_e2e"
  }[5m])
)
```

The metric name `ldap.client.duration` may be converted by the registry to `ldap_client_duration_seconds_*` when exported to Prometheus. Check the actual name on your environment's metrics endpoint. A histogram must be configured for the measured series to produce `_bucket`; if only count/sum are collected, p95 cannot be calculated accurately with this query.

To view p50, p95, and p99, simply replace the first argument of `histogram_quantile` with `0.50`, `0.95`, or `0.99`.

### Valuable Observation Dimensions

Attach **labels with a small, fixed set of values**, for example:

| Label | Example Values | Purpose |
| --- | --- | --- |
| `phase` | `context_acquire`, `bind_context_total`, `search_e2e` | Compare defined boundaries |
| `outcome` | `success`, `invalid_credentials`, `directory_error` | Separate valid outcomes from infrastructure errors |
| `operation` | `lookup_user`, `lookup_group` | Identify business operation type without containing input |
| `directory_cluster` | `primary`, `backup` | Distinguish directory clusters based on static configuration |
| `environment` | `dev`, `staging`, `prod` | Compare results across environments |

Do not use unbounded values like `uid`, full DN, arbitrary filters, or exception messages as labels. The number of series will grow with the combinations of label values; data leakage can also occur through the metrics system.

## 8. From Measurements to Root Causes

The following table describes **possible diagnostic patterns**, not absolute rules:

| Observation | Hypothesis to Check | Verification Step |
| --- | --- | --- |
| `context_acquire` increases as load increases | Pool exhausted, long wait queue to borrow connections, or opening new connections is slow | Check busy/idle/waiting, pool exhaustion, `maxTotal` config, wait time |
| `context_acquire` is high even under low load | DNS, TCP, TLS, service account bind, or slow directory network | Compare cold/warm connections, TLS diagnostics, and server logs |
| `authentication_e2e` increases while bind with known DN is fine | The **DN search** step or user search scope has an issue | Measure search by `uid`, check index, base, and number of matching entries |
| `bind_context_total` increases while search on an existing context is fine | Connection/TLS cost or server authentication service | Correlate bind events, TLS state, network, and server load |
| `search_on_context` increases, `context_acquire` is stable | Poorly selective filter, missing index, overly broad base, large data volume | Compare filter, search scope, entry count, and index/slow query logs |
| `search_e2e` increases while server search time is stable | Data transfer, mapper, JVM/GC, or context wait queue | Measure entry count, response bytes, mapper time, and GC |
| p50 is stable but p99 spikes sharply | Certain connections or requests blocked, retries/referrals, or pool contention | Analyze tail latency, timeouts, topology, and sample traces |
| `directory_error` rate increases | Connection loss, timeouts, certificates, ACLs, or server errors | Group by normalized error type and correlate with security logs |

**Hypothetical illustrative example**: normally `search_e2e` has a p95 of 80 ms. After expanding the search base from `ou=people` to the root `dc=example,dc=org`, p95 rises to 420 ms while `context_acquire` stays nearly unchanged. This is a signal to prioritize checking the **search base**, filter, indexes, and number of returned entries. It is **not** sufficient to conclude a missing index without checking server data.

A good dashboard should align on the same timeline: throughput, p95/p99, errors/timeouts, pool metrics, and deployment events. A latency increase is only meaningful diagnostically when load and query conditions are known at the same time.

## 9. Distinguishing Errors, Timeouts, and Server Limits

During measurement, record distinct situations instead of lumping everything into a single "LDAP is slow" category:

- **Connection failure**: DNS, TCP, TLS certificate, or directory unavailable.
- **Wrong password**: an expected negative authentication result; report separately, do not count as an outage.
- **Access denied**: bind succeeds, but lacks permission to search/read attributes; results may be hidden by ACLs.
- **Search returns no results**: can be a valid result, not necessarily an error.
- **Client timeout / read timeout**: the application stops waiting for a response at the network/provider level; distinct from the search time limit at the LDAP server.
- **Server-side size/time limit**: the server stops or limits the query by policy; you must know whether results are complete or truncated.
- **Mapping exception**: the server may have returned data, but mapping to Java failed.

For the JNDI LDAP provider, properties such as `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` are configured in the appropriate connection environment. Spring LDAP also supports configuring search limits. **Network timeouts, query time limits, and application HTTP timeouts are different concepts**; which values apply and when must be verified for your specific provider/server.

Application logs should record **phase name, normalized error type, elapsed time, internal request correlation ID, and environment**. If detailed exception logging is needed, scrub credentials and user data per security policy. Do not enable verbose protocol logging containing bind credentials in production.

## 10. Connection Pools, TLS, and Fair Measurement

Spring LDAP supports connection pooling; borrowed `DirContext` instances can substantially reduce context acquisition time. However, pooling also introduces queues and connection validation before borrowing; measure pool wait time separately if your library/implementation provides those metrics.

### Comparing Cold and Warm

| Condition | Meaning | How to Measure |
| --- | --- | --- |
| **Cold**: first time or no reusable connection | Reveals DNS/TCP/TLS/bind or initialization cost | Use dedicated runs in a test environment, clearly documenting configuration |
| **Warm**: context/connection already ready | Reflects steady-state load when pool is active | Run multiple steady iterations, observe distribution |
| **Concurrent load** | Reveals queues, pool contention, and server contention | Increase concurrency in a controlled manner, measure throughput/p95 and failures |
| **Large entry load** | Reveals data transfer/iteration/mapping cost | Keep filter/base and attributes appropriate; change one factor at a time |

Do not mix cold and warm runs in the same performance comparison without labeling them: first-time latency differs fundamentally from latency after the pool is warm. Nor should you compare a query returning 1 entry against one returning 20,000 entries while ignoring data volume.

For **TLS**, keep the security mode identical across measurement runs. Never disable certificate verification or switch to unencrypted LDAP to "speed things up." If TLS handshakes are slow, optimize network paths and connection reuse within security policy limits.

## 11. Practical Diagnostic Workflow

Assume a user management application uses `PersonRepository` and `LdapTemplate` to search by `uid` against a test directory.

1. **Lock down boundaries**: place `search_e2e` around lookup and `authentication_e2e` around the full login; record environment type and configuration version.
2. **Collect baseline**: measure count, p50, p95, p99, and errors over a steady load interval; ensure both successes and failures are captured.
3. **Measure context in a controlled way**: collect `context_acquire` with and without pooling (if configurable) to see the difference; do not assume this equals TCP connect.
4. **Isolate authentication**: if login is slow, measure the DN search and test binding with a known DN in a test environment; do not use real user passwords.
5. **Isolate search**: when needed, measure JNDI search on an already acquired context; iterate all results, recording entry count and requested attributes.
6. **Correlate with server**: inspect access logs/slow queries, indexes, CPU, connection limits, and LDAP server access control outcomes.
7. **Change one factor and re-measure**: for example, narrow the base DN or adjust indexes through administrative processes. Compare under the same load and same security configuration.

### Knowledge Check Scenarios

**Question A.** `LdapTemplate.search(...)` takes 250 ms. Can we conclude the LDAP server spent 250 ms processing the filter?

**Question B.** After enabling pooling, median `context_acquire` drops from 120 ms to 3 ms. Can we conclude each request's TCP connect time is 3 ms?

**Question C.** `authentication_e2e` increases sharply, yet binding with a known DN remains fast. Which step should you inspect next?

**Question D.** Should you choose `uid` or `directory_cluster` as a tag on a latency chart? Why?

**Suggested Answers:**

- **A:** No. `LdapTemplate.search(...)` can include context acquisition, network, server, result iteration, and mapping; you need separate server data or a deeper probe.
- **B:** No. Borrowing a connection from a pool is fundamentally different from opening a new TCP socket.
- **C:** Measure the `uid` search for the DN, and check base/filter/index and result count.
- **D:** Choose `directory_cluster` if the list of values is small and fixed. `uid` has high cardinality and contains personal identifiers; do not put it in metric tags.

## 12. Key Takeaways

For Spring Data LDAP, measure at least **end-to-end authentication** and **end-to-end search**, then use `ContextSource`/pool and LDAP server data to break down diagnostics. Name metrics after the **actual observable boundary**: `getReadOnlyContext()` is not always equivalent to TCP connect; `getContext(dn,password)` is not just server bind; `LdapTemplate.search(...)` is not just filter evaluation time.

Timers and histograms expose tail latency; error rates, counts, pool state, and result sizes help explain latency. Always measure with secure connections, safe query filters, reasonable limits, and **never put credentials, DNs, or user data into public telemetry**.

## References

1. [Spring LDAP — `ContextSource` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextSource.html).
2. [Spring LDAP — `LdapTemplate` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html), including `search` and `authenticate`.
3. [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html) and [Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html).
4. [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).
5. [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html).
