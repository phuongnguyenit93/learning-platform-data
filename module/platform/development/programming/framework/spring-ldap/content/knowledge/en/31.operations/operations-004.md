# Backoff and Load Limiting on the Directory Server in Spring LDAP

## 1. Why Control Load When Applications Access LDAP?

In a system using **Spring LDAP**, seemingly small read calls such as looking up `uid`, checking group membership, or resolving a DN often sit on login, authorization, and high-traffic API paths. When multiple instances share `LdapTemplate`, `LdapClient`, or ODM to access an LDAP directory, total connections and queries can exceed the directory server's capacity.

The consequence is not merely slow responses. A pile-up of unfinished requests can exhaust connection pools, tie up HTTP threads, increase application memory usage, and slow down the LDAP server's recovery. If every instance immediately **retries** when connections slow down, the system amplifies load right when LDAP is weakest.

This lesson in the **Operations** chapter of the **SPRING_LDAP** module explains how to combine:

- **Backoff + jitter:** spread out retries after transient failures.
- **Rate limiting:** bound how many LDAP calls are issued over a time window.
- **Concurrency limiting/bulkhead:** bound how many LDAP operations run simultaneously.
- **Bounded queues and load shedding:** degrade predictably when incoming demand exceeds LDAP capacity.
- **Pooling, timeouts, search limits, and observability:** keep resource consumption predictable.

The objective is to protect both the **directory server** and the application under rising load while preserving lookup, authentication, and authorization correctness. Examples target Java 17+, Spring Boot 3.x, and Spring LDAP; numeric values are illustrative for learning and must be calibrated via measurement before production use.

## 2. Understanding Exactly What Generates LDAP Load

One HTTP request does not necessarily equal one LDAP operation. A single login may search for the user DN, bind to authenticate, query groups, read attributes, and verify memberships. Another API may run multiple paged searches.

### 2.1. Three Quantities to Track

| Quantity | Definition | Unit | Meaning |
| --- | --- | --- | --- |
| **Request rate** | Incoming HTTP requests/second to the application | request/s | Incoming workload |
| **LDAP operation rate** | Total bind/search/lookup/modify/… operations actually sent to LDAP | operation/s | Operational pressure on the directory |
| **In-flight LDAP operations** | Operations currently waiting or executing at observation time | operation | Concurrent pressure on connections, threads, and server |

Initial steady-state estimate:

\[
\lambda_{\mathrm{LDAP}} \approx
\sum_{i=1}^{N} \lambda_{\mathrm{app},i}
\, k_i \, a_i
\]

Where:

- `N` is the number of application instances;
- `\lambda_{\mathrm{app},i}` is requests/s on instance `i`;
- `k_i` is the average number of **logical** LDAP operations per request;
- `a_i` is the average number of attempts per operation, including retries.

If each LDAP operation takes `W` seconds on average, in-flight operations can be estimated with Little's Law:

\[
L \approx \lambda_{\mathrm{LDAP}} \times W
\]

This estimates a relatively steady-state system, not a guarantee of peak load or resource bounds. `W` must be the properly scoped mean duration; plugging p99 instead of the mean into this formula is no longer a valid direct application of Little's Law.

**Hypothetical example:** four instances, each handling 40 requests/s, averaging 1.5 LDAP operations per request and 1.2 attempts per operation:

\[
\lambda_{\mathrm{LDAP}}=4\times40\times1.5\times1.2=288
\text{ operation/s}.
\]

If each operation averages 0.1 seconds, in-flight count is roughly `28.8`. When LDAP slows to 0.4 seconds on average at the same arrival rate, in-flight count trends toward `115.2`. Without load limiting in the application, waiting operations can climb further as queues build up.

**Operational takeaway:** maximum limits should reflect the actual capacity of the LDAP nodes, SLAs, operation mix, replica setup, and search cost; never use HTTP thread counts or application max connections as a proxy for directory server capacity.

### 2.2. Not All LDAP Operations Cost the Same

| Operation | Cost Factors | Ways to Reduce Load |
| --- | --- | --- |
| Bind/authentication | TLS, auth mechanism, account policy, new connections | Reuse connections where appropriate; avoid redundant binds |
| Single DN lookup | Entry size, returned attributes, ACLs | Request only needed attributes |
| Search by `uid` | Filter, indexing, scope, size limit | Indexed filters, narrow base DN, bounded entry count |
| Multi-level group search | Group count, aliases/referrals, depth | Sound query design and business-appropriate caching |
| Paged search | Page count and page size | Balance page size; enforce total page and time limits |
| Add/modify/delete/modDN | Synchronous writes, index updates, replication | Avoid duplicate writes; control concurrency and retry semantics |

Reading one attribute of a known entry and scanning an entire subtree can have vastly different costs. Break down metrics by **operation type** rather than merely counting "LDAP calls."

## 3. Distinguishing Rate Limit, Concurrency Limit, Queue, and Backoff

Four mechanisms address four different risks:

| Mechanism | What Does It Regulate? | When Does It Act? | When Budget Is Exhausted |
| --- | --- | --- | --- |
| **Rate limiter** | Operations dispatched per time interval | Before calling LDAP | Reject, wait with bounds, or use a valid fallback |
| **Bulkhead / semaphore** | Operations executing concurrently | Before borrowing an LDAP context/connection | Reject or wait in a bounded queue |
| **Bounded queue** | Requests waiting their turn | Before or at the task queue | Load shed: stop accepting more queued work |
| **Backoff** | When to **resend** after a transient failure | After a failed attempt | Stop on attempt cap, deadline, or server overload |

Lowering the rate does not bound concurrent in-flight operations if responses become very slow. Capping concurrency does not prevent excessive operations per second when calls finish very fast. Backoff only governs retries, not incoming original demand.

~~~mermaid
flowchart TD
    A["Business request"] --> B{"Request budget remaining?"}
    B -->|No| Z["Return overload/timeout per API contract"]
    B -->|Yes| C{"Concurrency slot available?"}
    C -->|No| Z
    C -->|Yes| D{"Rate token available?"}
    D -->|No| E["Release slot, handle overload"]
    D -->|Yes| F["LDAP attempt with timeout & search limit"]
    F --> G["Release slot"]
    G --> H{"Succeeded?"}
    H -->|Yes| I["Return data"]
    H -->|No| J{"Transient error, safe read, attempt/deadline left?"}
    J -->|No| K["Propagate classified error"]
    J -->|Yes| L["Backoff + jitter, holding no slot"]
    L --> B
~~~

**Organizational rule:** every actual LDAP call, including retries, must pass through the load-limiting policy. If retries bypass the rate limiter, incidents cause multiple requests to multiply LDAP load even though initial requests were rate-limited.

Never hold a connection or semaphore permit while sleeping for backoff: doing so exhausts resources and blocks requests that could otherwise succeed.

## 4. Backoff with Jitter: Recovering Without Retry Storms

Suppose an LDAP server returns transient network errors. If 100 instances all retry after exactly 500 ms, subsequent attempts create synchronized traffic spikes. **Jitter** desynchronizes retry timing across instances.

### 4.1. Common Backoff Strategies

| Strategy | Formula for `k`-th Retry | Effect |
| --- | --- | --- |
| Fixed delay | `d_k=b` | Simple, but risks synchronized retry spikes |
| Exponential | `d_k=\min(d_{\max}, b2^{k-1})` | Reduces retry frequency, though spikes may remain aligned |
| Full jitter | `U(0,\min(d_{\max},b2^{k-1}))` | Spreads retry timestamps widely |
| Equal jitter | `d_k/2 + U(0,d_k/2)` | Preserves a minimum pause while adding randomness |
| Decorrelated jitter | Depends on prior delay and upper cap | Avoids rigid delay series; requires sensible caps |

`b` is the base delay, `d_{\max}` is the backoff ceiling, `k` starts at 1 for the **first retry**, and `U` is a uniform random draw over the interval. Every strategy still needs a max retry count and an overall deadline.

**Example (illustrative only):** `b=100 ms`, `d_{\max}=800 ms`, equal jitter:

| Retry Attempt | Exponential Ceiling | Equal Jitter Delay Range |
| ---: | ---: | ---: |
| 1 | 100 ms | 50–100 ms |
| 2 | 200 ms | 100–200 ms |
| 3 | 400 ms | 200–400 ms |
| 4 | 800 ms | 400–800 ms |
| 5 | 800 ms | 400–800 ms |

These ranges exclude LDAP attempt duration. Do not set a ceiling larger than the request budget if the task must return promptly.

### 4.2. Java Example for Equal Jitter Delay

~~~java
import java.util.concurrent.ThreadLocalRandom;

public final class LdapBackoff {
    private static final long BASE_MS = 100L;
    private static final long MAX_MS = 800L;

    private LdapBackoff() {}

    // retryNumber = 1 means the first retry; capped at <= 4 in this example.
    public static long delayMs(int retryNumber) {
        if (retryNumber < 1 || retryNumber > 4) {
            throw new IllegalArgumentException("Unsupported retry number");
        }

        long ceiling = Math.min(
                MAX_MS, BASE_MS * (1L << (retryNumber - 1)));
        long lower = ceiling / 2L;
        return ThreadLocalRandom.current().nextLong(lower, ceiling + 1L);
    }
}
~~~

This example only computes a delay; the caller must check remaining budget and perform interruptible waiting. On synchronous paths, `Thread.sleep` ties up a thread while waiting; under high load, use bounded scheduling/asynchronous mechanisms suited to the application's architecture.

### 4.3. Retryable Cases vs. Fail-Fast Cases

- **Conditional for reads:** `CommunicationException`, `ServiceUnavailableException`, `ConnectException`, `SocketTimeoutException`, or LDAP result codes 51 (`busy`), 52 (`unavailable`) reliably reported by the provider/server; retry only if data remains useful and the deadline permits.
- **Fail fast:** wrong bind credentials (code 49), ACL denial (code 50), invalid DN/filter, schema errors, TLS certificate errors, hostname mismatches; retrying does not fix the cause.
- **Do not auto-retry writes:** after a timeout, the server may already have executed `modify`, `add`, `delete`, or `modDN` before the response was lost. Idempotency, state reconciliation, and concurrency controls are required before considering a resend.

Spring LDAP may translate JNDI exceptions into Spring runtime exceptions. The classifier should inspect the cause chain and structured result codes when supported by the provider; never grep for `"timeout"` in error messages to decide whether to retry.

LDAP does not provide a universal `Retry-After` header across `busy/unavailable` responses as some HTTP protocols do. If your directory or infrastructure returns an explicit backoff hint via a supported mechanism, you may honor it within deadline bounds; never assume the server specified a wait window.

## 5. Concurrency and Rate Limiting in Java

A practical pattern with `LdapTemplate` is placing a **gate at the LDAP boundary**. The gate uses a `Semaphore` to cap in-flight operations and a token bucket to cap operations/s.

The example below illustrates **single-JVM limiting** only; across 4 deployed instances, each with its own quota, cluster-wide capacity is 4x higher. Every LDAP operation from that instance must pass through the gate or an equivalent mechanism for the limit to hold.

### 5.1. Concurrency Gate + Token Bucket

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class LdapLoadGate {
    private final Semaphore slots;
    private final double tokensPerSecond;
    private final double burstCapacity;

    private double availableTokens;
    private long lastRefillNanos;

    public LdapLoadGate(
            int maxConcurrent,
            double tokensPerSecond,
            int burstCapacity) {

        if (maxConcurrent <= 0 || tokensPerSecond <= 0 || burstCapacity <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        this.slots = new Semaphore(maxConcurrent, true);
        this.tokensPerSecond = tokensPerSecond;
        this.burstCapacity = burstCapacity;
        this.availableTokens = burstCapacity;
        this.lastRefillNanos = System.nanoTime();
    }

    // Wraps a single LDAP attempt, excluding backoff wait time.
    public <T> T executeOnce(Supplier<T> ldapOperation) {
        if (!slots.tryAcquire()) {
            throw new LdapCapacityRejectedException(
                    "LDAP concurrency budget exhausted");
        }

        try {
            if (!tryTakeToken()) {
                throw new LdapCapacityRejectedException(
                        "LDAP rate budget exhausted");
            }
            return ldapOperation.get();
        } finally {
            slots.release();
        }
    }

    private synchronized boolean tryTakeToken() {
        long now = System.nanoTime();
        long elapsedNanos = Math.max(0L, now - lastRefillNanos);

        availableTokens = Math.min(
                burstCapacity,
                availableTokens +
                        ((double) elapsedNanos / TimeUnit.SECONDS.toNanos(1))
                                * tokensPerSecond);

        lastRefillNanos = now;
        if (availableTokens < 1.0) {
            return false;
        }

        availableTokens -= 1.0;
        return true;
    }

    public static final class LdapCapacityRejectedException
            extends RuntimeException {
        public LdapCapacityRejectedException(String message) {
            super(message);
        }
    }
}
~~~

**Design explanation:**

- `slots.tryAcquire()` does not block; when slots are full, requests are rejected immediately. This is **load shedding**, preventing unbounded accumulation of waiting work.
- `tryTakeToken()` synchronizes a small token bucket state. After idle periods, the bucket accumulates up to `burstCapacity` tokens.
- One token is consumed per **actually permitted LDAP attempt**. Even if the attempt hits a network error, the token is not refunded; refunding it would defeat load protection when the server fails.
- The semaphore permit is released in `finally` even if the LDAP operation or rate gate throws.
- Local capacity rejection **is not a transient LDAP network error** and should not enter the network retry loop; if business rules allow waiting, use a dedicated **bounded** queue.
- This gate does not limit cluster-wide TLS/BIND sockets, does not replace pool configuration, and is unaware of the directory server's live load.

You can expose the gate as a bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LdapTrafficConfiguration {
    @Bean
    LdapLoadGate ldapLoadGate() {
        // Per JVM: up to 8 concurrent attempts, 30 attempts/s,
        // allowing a temporary burst of up to 12 tokens.
        return new LdapLoadGate(8, 30.0, 12);
    }
}
~~~

**Do not copy 8/30/12 blindly:** benchmark server capacity and scale according to total replicas/workers. Doubling instance count from 4 to 8 without adjusting token buckets doubles permitted aggregate calls.

### 5.2. Applying the Gate to LdapTemplate

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldap;
    private final LdapLoadGate gate;

    public DirectoryLookupService(LdapTemplate ldap, LdapLoadGate gate) {
        this.ldap = ldap;
        this.gate = gate;
    }

    public List<String> findCommonNames(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        return gate.executeOnce(() -> findCommonNamesOnce(uid));
    }

    private List<String> findCommonNamesOnce(String uid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(2);
        controls.setTimeLimit(1000); // ms, limit for search

        String filter = new EqualsFilter("uid", uid).encode();

        return ldap.search(
                "ou=people",
                filter,
                controls,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    if (cn == null) {
                        throw new IllegalStateException(
                                "Expected cn is not readable");
                    }
                    return String.valueOf(cn.get());
                });
    }
}
~~~

Here `uid` is encoded via `EqualsFilter` to avoid concatenating filters directly from user data. `ONELEVEL_SCOPE` searches only immediate children under `ou=people`. If the real DIT places users across nested OUs, adjust scope or query strategy while staying bounded per schema.

**Condition for limits to actually hold:** all LDAP-reading callers must pass through the same gate; separate authentication branches, ODM, `LdapClient`, or background jobs hitting LDAP directly need either a shared policy or separate quotas accounted for within the server budget. Do not wrap just one repository with a gate and assume the whole application is protected.

### 5.3. Coordinating the Gate and Backoff

The execution flow of a retryable read should look like:

~~~text
for attempt in [1 .. maxAttempts]:
    if requestDeadlineExceeded: stop
    try:
        return gate.executeOnce(ldapRead)
    catch LdapCapacityRejectedException:
        stop or use an explicitly bounded queue (do not network-retry)
    catch otherError:
        if not transientNetworkError(otherError) or not safeRead: fail
        if no time for another attempt: fail
        sleep/backoff with jitter (without holding gate slot/context)
fail with the last meaningful LDAP error
~~~

Every loop iteration must acquire a **fresh slot and token**. For example, with `maxAttempts=3`, one HTTP request may consume up to three tokens even though it ultimately returns one response.

An application-level deadline only prevents **starting another** attempt; it does not reliably interrupt blocking JNDI I/O. Therefore, combine connect timeouts, read timeouts, pool borrow timeouts, and search time limits.

## 6. Never Overlook Timeouts and Connection Pool Configuration

Some guides limit only LDAP requests/s while forgetting that every connection also consumes sockets, TLS state, threads, and LDAP server resources.

Example configuring `LdapContextSource` with JNDI (all timeout values in milliseconds):

~~~java
import java.util.Map;

import org.springframework.ldap.core.support.LdapContextSource;

public final class DirectoryContextFactory {
    private DirectoryContextFactory() {}

    public static LdapContextSource create(
            String url,
            String baseDn,
            String bindDn,
            String bindPassword) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(baseDn);
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);

        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "1000",
                "com.sun.jndi.ldap.read.timeout", "1800"));

        source.setPooled(false);
        return source;
    }
}
~~~

In Spring, register `LdapContextSource` as a bean so the container invokes initialization lifecycle methods; the factory snippet demonstrates setting properties rather than calling an uninitialized object directly outside Spring. When an application has multiple `ContextSource` beans, verify which instance `LdapTemplate` actually uses.

When deploying a pool:

| Component | Limit to Verify | Failure if Omitted |
| --- | --- | --- |
| JNDI connect timeout | Time to open a new socket | A single connect attempt can hold a thread too long |
| JNDI read timeout | Time waiting for socket response | Requests hang when server stops responding |
| Pool max size | Max LDAP contexts/connections per JVM | Many replicas open too many connections to the server |
| Pool borrow wait | Wait duration when pool is exhausted | Hidden queuing inside pool causes unpredictable latency |
| Idle eviction / validation | Removing stale/broken connections | Errors hit the first request after idle intervals |
| Search size/time limit | Cost per query | One broad query consumes most of the budget |

`LdapContextSource.setPooled(true)` enables the JNDI provider's built-in pooling, which differs from wrappers like `PoolingContextSource` with their own borrow/return and validation policies. Configure capacity and connection validation to match the pooling mechanism in use. With StartTLS, carefully verify that connection reuse does not violate TLS/bind semantics; never assume every pool mode is StartTLS-safe.

Client-side concurrency limits do not guarantee the LDAP server can finish each operation quickly: unindexed searches, referral chasing, or returning thousands of entries can still tie up resources for a long time. Query optimization is the first step in load reduction.

### 6.1. Choosing Limits Based on Measured Load

Suppose the cluster's target aggregate rate is `B` operations/s across `N` identical instances. An initial allocation can be:

\[
r_{\mathrm{per-instance}} \leq \frac{B}{N}.
\]

If background jobs, other applications, or failover traffic hit the same directory, reserve budget for them. When instances are heterogeneous or autoscale continuously, consider a **centralized global rate limiter** or dynamically scaled token quotas under an aggregate cap. Counters in Redis or a coordination service can work, provided availability, sync latency, and fail-open/fail-closed behavior are explicitly designed.

**Never claim LDAP can handle B operations/s** without a baseline and sign-off from directory administrators. Under heavy load, a server may sustain many small lookups yet very few complex searches; use separate quotas per operation group when needed.

## 7. Reducing Request Volume Before Rejecting Load

Rate limiting and load shedding are the last line of defense. Reducing generated LDAP operations upfront is far more effective:

1. **Search with exact DNs and filters:** use `EqualsFilter` on indexed attributes. Restrict subtrees, result counts, time limits, and returned attribute lists.
2. **Batch sensibly:** when possible, fetch needed attributes in a single lookup instead of calling repeatedly for the same DN. Do not build full-directory batch scans.
3. **Cache infrequently changing read data:** e.g., non-sensitive display attributes with short TTLs and bounded cache sizes; manage invalidation when data changes.
4. **Prevent cache stampedes:** coalesce concurrent requests missing the same key into a single bounded fetch instead of letting all misses hit LDAP simultaneously.
5. **Eliminate redundant calls:** skip repeating group searches if valid information already exists in an authenticated context per policy.
6. **Throttle sync jobs:** run paged batches, pause between pages, and yield capacity to login traffic based on server load.

**Security warning:** never cache passwords, authentication outcomes, or group/permission memberships longer than policy allows. ACLs may be revoked immediately in LDAP while an application cache still holds stale privileges. Any "negative cache" for nonexistent users must also have a very short TTL and handle newly created entries; never return "not found" when LDAP actually rejected or timed out the request.

### 7.1. Prioritizing Load by Business Criticality

| Access Group | Suggested Policy | Reason |
| --- | --- | --- |
| Bind/auth on login path | Dedicated latency budget and quota; explicit timeouts | Needs fast response without starving overall LDAP capacity |
| Short user searches | Rate/concurrency quotas, valid caching if allowed | High volume, low cost when queries are well-structured |
| Background directory sync | Batch limits, page size, pauses, ability to suspend | Can be deferred to yield resources |
| Large group reports/scans | Run off-peak with total time and entry caps | Easily consumes CPU/index/memory |
| Modify/delete | Separate quotas and outcome verification | Never unconditionally retry when responses are lost |

When prioritizing traffic, still enforce caps on high-priority traffic: do not let any single operation type consume 100% of LDAP server capacity during an incident.

## 8. Avoiding Unbounded Queues and Handling Overload Properly

When the gate rejects a request, the application needs deterministic behavior per its API contract, for instance:

- For APIs that cannot operate without LDAP, return a dependency error (e.g., HTTP 503 for transient overload) or an API-standard status with a correlation ID.
- For deferrable workflows, enqueue into a **bounded** queue, record state, and process later within budget.
- Where cached data is permitted, return time-bounded cached values and indicate staleness if required; avoid using stale authorization data to grant new access.

Clearly separate **local capacity rejection** (quota/bulkhead exhausted) from **LDAP network failure** (attempt sent and failed). Local rejections must never be masked as LDAP "entry not found"; doing so rejects user logins for the wrong reason or hides incidents.

An unbounded queue merely hides overload in memory. If arrival rate `\lambda` exceeds processing rate `\mu` for an extended period, queue depth grows roughly as `(\lambda-\mu)t`. Once maximum queue size or wait time is reached, shed load early to protect the service.

## 9. System Observability: Verifying Limits Actually Work

Measure both the application side and the directory server side. Recommended metrics:

| Metric | Interpretation |
| --- | --- |
| `ldap_attempts_total` by operation, outcome, and error type | Total real calls sent, including retries |
| `ldap_request_total` by business operation | Compare business requests to actual LDAP attempts |
| `ldap_retry_total`, `ldap_retry_exhausted_total` | Retry load amplification and unrecovered failures |
| `ldap_rate_rejected_total` | Attempts rejected due to exhausted rate tokens |
| `ldap_concurrency_rejected_total` | Attempts rejected due to exhausted concurrency slots |
| `ldap_inflight` | Operations currently executing inside the gate |
| `ldap_attempt_duration_seconds` | Latency per LDAP attempt (p50/p95/p99) |
| `ldap_service_duration_seconds` | End-to-end latency including retries |
| `ldap_pool_active`, `ldap_pool_idle`, `ldap_pool_wait` | Pool utilization and connection wait times |
| LDAP server CPU, connection count, search rate, bind failures | Shows whether the app is shifting overload onto the server |

A dashboard can display `rate of LDAP attempts`, `rate of capacity rejections`, `LDAP p95 latency`, `pool active/max`, and `server CPU` side by side. Raise limits only when latency, error rates, resources, and SLOs provide evidence of headroom.

Alerts should not fire on a single failed request. Track sustained error/retry/rejection rates over a time window, and distinguish intentional load shedding from actual LDAP server outages.

**Protecting data in logs:** never put passwords, full user DNs, filters containing personal data, or sensitive attributes into metric tags. Use low-cardinality tags such as `operation=search`, `error=network_transient`, `backend=primary`, and store investigative logs per security policy.

## 10. Hands-On Practice: Testing Load Limits and Backoff in a Lab

**Scenario:** A Spring Boot service looks up account details via Spring LDAP. The application runs four replicas against a test LDAP server with valid TLS; each replica starts with a gate capped at 8 in-flight operations and 30 attempts/s.

**Setup:** use dummy data, a read-only bind account, pre-created test OUs/entries, a controlled load generator, and LDAP-side observability. Never attempt to overload or drop connections on a directory serving real users.

### 10.1. Test Cases

| Case | Test Condition | Passing Signal |
| --- | --- | --- |
| L1 | Low load, healthy LDAP | No rejections; stable latency and attempt count |
| L2 | Single instance exceeds rate quota | `ldap_rate_rejected_total` rises; LDAP attempts stay within long-term budget |
| L3 | Concurrency exceeds slot count | `ldap_concurrency_rejected_total` rises; in-flight stays within cap |
| L4 | Multiple instances burst simultaneously | Short bursts stay within threshold; no unbounded queue forms |
| L5 | Test LDAP responds slowly | In-flight operations capped; timeouts and load shedding activate |
| L6 | An LDAP read hits a network error then recovers | Retry happens after jittered backoff and acquires a new token/slot |
| L7 | LDAP returns credential/ACL/TLS error | Fails immediately; no network retry |
| L8 | LDAP stays unavailable | Attempts remain bounded; circuit breaker or quotas prevent retry storm |
| L9 | Scale replicas from 4 to 8 | Observe aggregate quota doubling; rebalance cluster budget |
| L10 | Background sync job runs alongside login traffic | Job enforces its own cap and does not starve login capacity |
| L11 | Pool returns stale connection after idle period | Broken connection evicted; does not hold slot or broken socket indefinitely |
| L12 | Massive cache misses on the same key | Stampede protection curbs duplicate lookups |

Record **actual attempts** at both client and server, not just HTTP request counts. Inspect failure/success counts per category and wait times; during connection errors, verify code does not sleep during backoff while still holding a semaphore permit.

### 10.2. Cluster-Wide Budget Calculation

Suppose the test LDAP server is safely benchmarked at `B=240` operations/s for the **short query type** under test, with `40` operations/s reserved for another system. The remaining budget for this application is `200` operations/s.

With four evenly loaded replicas, the nominal allocation is:

\[
r_{\mathrm{replica}}\leq \frac{200}{4}
=50\ \text{operation/s}.
\]

If headroom is needed for bursts and retries, choose a practical limit below the nominal figure based on load tests and SLAs. When autoscaling to 8 replicas, keeping `50` operations/s per replica pushes the nominal cluster total to `400` operations/s, exceeding the assumed budget. Options include scaling per-replica quotas down with replica count or using cluster-wide quota coordination.

Repeat the exercise for **concurrency**: given an average LDAP operation latency of 120 ms, sending 180 operations/s yields an estimated average in-flight count `L ≈ 21.6`. If latency climbs to 450 ms, the estimate climbs to `81`. Check whether current bulkheads allow exceeding server capacity and how load shedding responds.

### 10.3. Post-Test Discussion

1. With `retry maxAttempts=3`, how many rate tokens can a single read request consume at most?
2. If the rate limiter rejects immediately in the application, should that error be retried like a network error? Why or why not?
3. If the read timeout is 2 seconds and the HTTP deadline is only 1 second, can backoff help meet the SLO?
4. Why does an unindexed `search` filter require a separate quota compared to a single-DN `lookup`?
5. Right as the LDAP server recovers from an outage, why do jitter and concurrency limits still matter even when retry counts are bounded?

**Completion criteria:** the gate caps attempt rate/in-flight per JVM; queries bound DN/filter/scope/attributes; backoff uses jitter without holding slots; config/auth/ACL/TLS errors do not retry; scaling replicas recalculates the cluster budget; dashboards reflect attempts, rejections, latency, and server load.

## 11. Pre-Deployment Checklist

- [ ] Estimated requests/s, LDAP operations/request, and retry amplification across the **entire cluster**.
- [ ] Established directory capacity baselines by operation type, background load, and actual SLOs.
- [ ] Every LDAP attempt, including retries and background jobs, passes through an appropriate load-limiting policy.
- [ ] Enforced **rate**, **concurrency**, and bounded queue limits with explicit rejection handling.
- [ ] Configured jittered backoff, max attempt caps, deadlines, and retry-storm safeguards.
- [ ] Retried only transient network errors on safe operations; no blind retries of ambiguous writes.
- [ ] Configured connect/read timeouts, search limits, pool borrow/max size, validation, and eviction.
- [ ] Queries use bounded base DNs, safe filters, explicit return attributes, and size/time limits.
- [ ] Avoided caching auth/authorization data beyond policy limits; implemented proper invalidation.
- [ ] Adjusted per-instance quotas on autoscale to avoid accidentally multiplying directory load.
- [ ] Monitored retries, rate/concurrency rejections, p95/p99 latency, pooling, and LDAP server resources.
- [ ] Rehearsed bursts, outages, recovery, and background-job contention in a test environment.
- [ ] Excluded secrets, sensitive filters/DNs, and personal data from metric labels.

**Operational principle:** backoff slows down *retry* cadence, whereas rate limiters, bulkheads, and load shedding actually cap the total load an application sends to the directory server. Combined with efficient queries, bounded timeouts, policy-compliant caching, and observability, Spring LDAP remains far more resilient during traffic bursts, network degradation, and post-outage recovery.
