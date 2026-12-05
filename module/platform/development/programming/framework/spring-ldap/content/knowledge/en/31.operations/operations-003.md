# Conditional Retry for Transient Network Errors in Spring LDAP

## 1. Objectives and Operational Context

A Spring LDAP application may use `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM to read users, check groups, and modify entries in a directory service. When a TCP connection drops, an LDAP server is temporarily overloaded, or a response read times out, an operation can fail even though the query and credentials are completely valid.

**Retry** means re-executing an operation after a failure classified as potentially recoverable. Reasonable retries help tolerate brief disruptions, whereas improper retries can amplify load on the LDAP server, inflate latency, duplicate write operations, or mask configuration bugs.

This lesson in the **Operations** chapter of the **SPRING_LDAP** module targets four capabilities:

1. Distinguishing transient network errors from authentication, authorization, schema, and data errors.
2. Applying conditional retry only to sufficiently safe operations, primarily **searches/reads**.
3. Bounding attempt count, timeouts, backoff, jitter, and overall deadline.
4. Measuring, testing, and deciding how to respond when retries cannot restore LDAP access.

Examples use Spring Boot 3.x, Java 17+, Spring LDAP over JNDI, and a test directory with base DN `dc=example,dc=org`. Configuration and exception types must be verified against the LDAP server, JDK, and Spring LDAP version in deployment.

## 2. When to Retry and When to Stop Immediately?

Not every exception from `LdapTemplate` means the network is flapping. Classification should rely on **failure nature, operation type, and business contract**.

| Error Group | Signal Examples | Auto-Retry? | Reason |
| --- | --- | --- | --- |
| Disrupted network connection | TCP reset, `ConnectException`, `javax.naming.CommunicationException` | **Conditional** for reads | The server may respond on the next attempt |
| Response wait timed out | `SocketTimeoutException` or `CommunicationException` caused by timeout | **Conditional** for reads | May be due to transient load; must check deadline |
| Server temporarily unavailable | LDAP result code **52** (`unavailable`), `javax.naming.ServiceUnavailableException` | **Conditional** | May be due to failover, restart, or overload |
| Server busy | LDAP result code **51** (`busy`) when explicitly signaled by client/server | **Policy-dependent** | Backoff helps reduce pressure; do not retry aggressively |
| Wrong account/password | LDAP result code **49** (`invalidCredentials`) | **No** | Retrying cannot fix credentials and may lock the account |
| Missing ACL permission | LDAP result code **50** (`insufficientAccessRights`) | **No** | Permissions must be adjusted, not call volume increased |
| Entry does not exist | LDAP result code **32** (`noSuchObject`) | **No by default** | Usually wrong data/DN; do not assume a network error |
| Invalid DN/filter/schema | `InvalidNameException`, `SchemaViolationException` | **No** | Fix the query or data structure |
| Time/size limit exceeded | `TimeLimitExceededException`, `SizeLimitExceededException` | **No by default** | May indicate an overly broad search or server limit |
| TLS certificate error | `SSLHandshakeException`, certificate/hostname mismatch | **No** | Fix truststore/certificate; retrying does not make TLS valid |
| Business condition violation | Duplicate entry, version conflict, rejected operation | **No by default** | Analyze the data and update rules |

**Two important notes:**

- In Spring LDAP, JNDI exceptions are usually translated into corresponding Spring exceptions. The original signal may sit in the `getCause()` chain; never retry every `RuntimeException` or every `NamingException`.
- Depending on the provider, the LDAP server may surface codes 51/52 through an exception or result. Never infer retryability by parsing error message strings. If you need to recognize `busy` separately, implement a reliable classifier based on verified exception/result codes.

### 2.1. Retry Is a Per-Operation Decision

The same network failure can lead to different handling:

| Operation | When Response Is Lost After Sending Request | Default |
| --- | --- | --- |
| Search/read by specific filter | Resending the query normally does not modify data | May retry within budget |
| Bind to establish a new connection | May retry on clear network failure; never retry wrong credentials | Conditional |
| Add entry | Server may have added the entry while client missed the response | Do not auto-retry |
| Modify attribute | Server may have applied the edit; a second attempt could have unintended effects | Do not auto-retry |
| Delete entry | Server may have deleted it while client thinks it did not | Do not auto-retry |
| Rename/move DN (`modDN`) | Target DN may already have changed | Do not auto-retry |

Even read operations require caution if the callback/mapper writes data, emits events, or updates external state outside LDAP. **A read is safe to retry only when all logic wrapped inside the retry produces no unintended side effects.**

## 3. Designing a Retry Policy: Bounded and Load-Controlled

A typical read retry policy should include:

- **Classifier:** accept only verified network errors or temporary server unavailability.
- **Maximum attempts:** e.g., 3 attempts **including the first attempt**, meaning at most 2 retries.
- **Exponential backoff:** increase the pause between attempts to give the server a chance to recover.
- **Jitter:** add random variation so multiple instances do not retry at the exact same instant.
- **Deadline:** do not start a new attempt when remaining time budget is insufficient.
- **Per-attempt timeout:** prevent a single connect/read from blocking a thread too long.
- **Concurrency limit:** use appropriate pools/bulkheads so retries do not exhaust resources.

Given base delay `b` and cap `d_max`, you can choose:

\[
d_k=\min(d_{\max}, b\cdot 2^{k-1}) + U(0,j)
\]

Where `k` is the `k`-th retry and `U(0,j)` is a random jitter interval. For example, `b=120 ms`, `d_max=400 ms`, `j=70 ms` yields pauses of roughly 120–190 ms on the first retry and 240–310 ms on the second retry.

~~~mermaid
flowchart TD
    A["Execute LDAP read"] --> B{"Succeeded?"}
    B -->|Yes| C["Return result"]
    B -->|No| D{"Error in retryable group?"}
    D -->|No| E["Propagate original error to caller"]
    D -->|Yes| F{"Attempts and deadline remaining?"}
    F -->|No| E
    F -->|Yes| G["Backoff with jitter"]
    G --> H{"Time left and not interrupted?"}
    H -->|No| E
    H -->|Yes| A
~~~

**Do not conflate timeouts:** JNDI `connect.timeout` bounds TCP connection attempts; `read.timeout` bounds waiting for socket responses; a single search can yield multiple responses. They **do not form an absolute deadline** for the entire HTTP request, especially with pools, multiple LDAP calls, or referrals. The deadline in the retry layer only helps **decide whether to launch the next attempt**; if underlying I/O is blocking, JNDI/pool/search timeouts are needed to release the thread promptly.

### 3.1. Avoiding "Retry Storms"

Suppose a service receives 200 requests/second, each calling LDAP once. When LDAP runs into trouble, a max-3-attempts policy can generate nearly **600 LDAP requests/second**, not counting retries at gateways, proxies, or other SDKs.

To limit impact:

1. Assign **a single layer responsible for retries** per operation type; avoid nested retries across repository, service, and gateway.
2. Use backoff, jitter, and concurrency limits; never retry immediately across all instances.
3. Stop retrying when a circuit breaker opens, under obvious overload, or when the request budget is exhausted.
4. Track total LDAP attempts, not just HTTP request counts.
5. If multiple LDAP endpoints exist, fail over only to endpoints that are explicitly configured, authorized, and TLS-verified; never pick servers outside the trusted list.

## 4. Configuring JNDI Timeouts Per Attempt

Before adding retries, ensure each individual attempt has reasonable connect and read bounds. Spring LDAP example:

~~~yaml
# application.yml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    user-dn: uid=svc-directory-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
    connect-timeout-ms: 800
    read-timeout-ms: 1200

# Example parameters for the read retry policy:
# max 3 attempts; stop starting new attempts after the 3500 ms deadline expires.
~~~

~~~java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryLdapConfig {

    @Bean
    LdapContextSource directoryContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.user-dn}") String userDn,
            @Value("${app.ldap.password}") String password,
            @Value("${app.ldap.connect-timeout-ms}") int connectMs,
            @Value("${app.ldap.read-timeout-ms}") int readMs) {

        if (connectMs <= 0 || readMs <= 0) {
            throw new IllegalArgumentException("LDAP timeout must be positive");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        source.setPooled(false);
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout",
                Integer.toString(connectMs),
                "com.sun.jndi.ldap.read.timeout",
                Integer.toString(readMs)));
        return source;
    }

    @Bean
    LdapTemplate directoryLdapTemplate(
            LdapContextSource directoryContextSource) {
        return new LdapTemplate(directoryContextSource);
    }
}
~~~

Values are in **milliseconds**. Spring manages the lifecycle of the `LdapContextSource` bean in this example. `setPooled(false)` keeps test behavior clear; if the project uses real pooling, add pool borrow timeout, stale connection validation, eviction, and pool size limits. Connections already open in a pool do not necessarily pick up timeout changes immediately when new configuration is loaded.

The LDAPS certificate must be trusted by the JVM and the hostname must match; do not disable certificate validation to fix what appears to be a timeout. If the environment uses StartTLS, mandate TLS upgrade before binding with a password; TLS and pooling behavior must be designed accordingly.

## 5. Java Example: Retry Only on Recoverable Network Errors

The example below intentionally uses **a small, explicit retry executor class** without Spring Retry. This makes it obvious which conditions trigger retries. For projects already using `RetryTemplate` or `@Retryable`, apply the same classification policy, bounds, and separate handling for writes.

### 5.1. Failure Classifier Along the Cause Chain

The JNDI LDAP provider may throw `javax.naming.CommunicationException` or `ServiceUnavailableException`. Spring LDAP typically wraps/translates them into runtime exceptions while keeping the cause in `getCause()`. The classifier below retries only the listed network signals; any unrecognized error **fails fast**.

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import javax.naming.AuthenticationException;
import javax.naming.CommunicationException;
import javax.naming.InvalidNameException;
import javax.naming.NameNotFoundException;
import javax.naming.NoPermissionException;
import javax.naming.SchemaViolationException;
import javax.naming.ServiceUnavailableException;
import javax.naming.SizeLimitExceededException;
import javax.naming.TimeLimitExceededException;
import javax.net.ssl.SSLHandshakeException;

public final class LdapFailureClassifier {

    private LdapFailureClassifier() {}

    public static boolean mayRetryRead(Throwable failure) {
        boolean transientSignal = false;

        // Inspect the entire cause chain before deciding:
        // a TLS / auth error wrapped in a communication error must still fail fast.
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof AuthenticationException
                    || cause instanceof NoPermissionException
                    || cause instanceof InvalidNameException
                    || cause instanceof NameNotFoundException
                    || cause instanceof SchemaViolationException
                    || cause instanceof SizeLimitExceededException
                    || cause instanceof TimeLimitExceededException
                    || cause instanceof SSLHandshakeException
                    || cause instanceof UnknownHostException) {
                return false;
            }

            if (cause instanceof CommunicationException
                    || cause instanceof ServiceUnavailableException
                    || cause instanceof ConnectException
                    || cause instanceof SocketTimeoutException) {
                transientSignal = true;
            }
        }

        return transientSignal;
    }
}
~~~

**Limitations of this illustrative classifier:** it relies on the provider preserving causes via `getCause()`; if a library/vendor does not preserve causes or surfaces LDAP result codes through a custom mechanism, add a deterministic mapper per the actual API. It does not automatically detect every variant of `busy` (code 51) and should not be replaced by searching for the substring `"timeout"` in exception messages. DNS `UnknownHostException` is treated as requiring investigation, even though in practice some DNS glitches can be brief; this is a conservative choice to avoid retrying misconfigured hostnames.

Never turn `AuthenticationException` into a "transient network error": invalid credentials can trigger account lockout if retried automatically. Never retry `TimeLimitExceededException` on a heavy query without first inspecting filters, indexes, and search limits.

### 5.2. Bounded Retry with Backoff and Jitter

~~~java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

import org.springframework.stereotype.Component;

@Component
public class LdapReadRetry {

    private static final int MAX_ATTEMPTS = 3; // includes initial attempt
    private static final long TOTAL_BUDGET_MS = 3500L;
    private static final long MIN_NEXT_ATTEMPT_BUDGET_MS = 1200L;

    public <T> T execute(Supplier<T> readOperation) {
        long started = System.nanoTime();
        RuntimeException lastFailure = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (attempt > 1
                    && remainingMs(started) < MIN_NEXT_ATTEMPT_BUDGET_MS) {
                throw lastFailure;
            }

            try {
                return readOperation.get();
            } catch (RuntimeException failure) {
                lastFailure = failure;

                if (!LdapFailureClassifier.mayRetryRead(failure)
                        || attempt == MAX_ATTEMPTS) {
                    throw failure;
                }

                long backoffMs = Math.min(
                        400L, 120L * (1L << (attempt - 1)));
                long jitterMs = ThreadLocalRandom.current()
                        .nextLong(0L, 71L);
                long delayMs = backoffMs + jitterMs;

                // Do not start a new attempt if remaining time is too short.
                if (remainingMs(started)
                        <= delayMs + MIN_NEXT_ATTEMPT_BUDGET_MS) {
                    throw failure;
                }

                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Interrupted during LDAP retry", interrupted);
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }

    private static long remainingMs(long started) {
        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
        return TOTAL_BUDGET_MS - elapsedMs;
    }
}
~~~

**Code walkthrough:**

- `MAX_ATTEMPTS = 3` means one initial attempt plus at most two retries.
- Each retry applies increasing backoff and jitter to reduce the chance of instances hitting LDAP simultaneously.
- `remainingMs` uses `System.nanoTime()` to measure elapsed time, independent of wall-clock adjustments.
- `MIN_NEXT_ATTEMPT_BUDGET_MS` is a threshold deciding **not to start another attempt**. It does not abort an in-flight JNDI call once 3,500 ms elapses.
- If the thread is interrupted during backoff sleep, preserve the interrupt flag and stop immediately.
- Once attempts are exhausted or the error is non-retryable, rethrow the original exception from the final failure rather than turning a directory access error into `Optional.empty()` or an empty list.

`Thread.sleep` blocks the thread in this synchronous example. Under heavy load, consider a bounded executor, asynchronous backoff, or the resilience mechanism adopted by the project, while preserving limits on attempts and total load. Never spawn unbounded threads or tasks solely for retries.

### 5.3. Wrapping Only the LDAP Read Operation

Example looking up a display name by `uid`. Scope is limited to immediate children under `ou=people`, the filter is built with `EqualsFilter` to encode input, and only the `cn` attribute is requested.

~~~java
import java.util.List;
import java.util.Optional;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class DirectoryReader {

    private final LdapTemplate ldap;
    private final LdapReadRetry retry;

    public DirectoryReader(
            @Qualifier("directoryLdapTemplate") LdapTemplate ldap,
            LdapReadRetry retry) {
        this.ldap = ldap;
        this.retry = retry;
    }

    public Optional<String> findDisplayName(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        return retry.execute(() -> lookupOnce(uid));
    }

    private Optional<String> lookupOnce(String uid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(2);
        controls.setTimeLimit(900); // limit for a single search (ms)

        String filter = new EqualsFilter("uid", uid).encode();

        List<String> names = ldap.search(
                "ou=people", filter, controls,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    if (cn == null) {
                        throw new IllegalStateException(
                                "cn attribute unavailable");
                    }
                    return String.valueOf(cn.get());
                });

        if (names.size() > 1) {
            throw new IllegalStateException("uid is not unique");
        }
        return names.stream().findFirst();
    }
}
~~~

An empty result when `uid` does not exist is a **valid business outcome**, not a reason to retry. Exceptions from missing schema/attributes or duplicate entries are preserved and rejected by the classifier. A mapper should only read data and construct the result; never send emails, write external audits, or mutate a DB inside `lookupOnce` because it may run multiple times.

The three bounding layers in this example are:

1. `SearchControls.setTimeLimit(900)` for the search at the JNDI/provider level.
2. `read.timeout = 1200 ms` and `connect.timeout = 800 ms` for LDAP connections/responses.
3. `TOTAL_BUDGET_MS = 3500` to **avoid starting** a new retry when the budget is nearly depleted.

You cannot infer that this call is guaranteed to finish under 3,500 ms: new connections, TLS, bind, and intermediate responses can accumulate time. If the SLO requires a hard deadline, design supported I/O cancellation, enforce network/gateway limits, and measure end-to-end latency; `Future.get(timeout)` only stops the caller from waiting without necessarily stopping the running LDAP I/O.

## 6. Safely Handling Writes When Outcomes Are Uncertain

A network error after the client sends `modify` **does not prove the modify failed**. The LDAP server may have committed the change right before the connection broke prior to delivering the response to the client.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant Server as LDAP server
    App->>Server: Modify DN (update attribute)
    Server->>Server: Execute and persist change
    Server--xApp: Response lost due to network drop
    Note over App: Client sees timeout, server state unknown
    App->>Server: Do not automatically resend modify
    App->>Server: Query/verify result against authoritative source
~~~

For example, incrementing a numeric attribute or altering group membership via a non-idempotent operation can corrupt data if repeated. Even a `replace` with the same value that looks idempotent may have side effects through server plugins, audit hooks, or entry versioning if re-executed.

If write retries are required, the design must explicitly specify:

- **Idempotency:** sending the same request multiple times must yield the same valid state as sending it once, including side effects.
- **Concurrency control:** use assertion controls/compare-and-set per LDAP server and schema capabilities, or appropriate versioning/entry state, to prevent overwriting concurrent changes from other actors.
- **Post-timeout reconciliation:** read the actual state using a sufficiently privileged identity from a source with appropriate consistency before deciding whether to resend.
- **Replication:** in multi-server LDAP deployments, immediately reading from another replica may not yet reflect a committed write. Do not treat an "absent" read as proof that it is safe to write again.
- **Maximum bounds:** even guaranteed-idempotent operations still require backoff, deadlines, and monitoring.

Do not wrap an entire service method spanning an LDAP write, SQL update, event publication, and email in one blanket retry policy. Retries must sit close to the operation boundary and follow that specific operation's failure contract.

## 7. Coordinating Retries with TLS, Pooling, Failover, and Transactions

### 7.1. Connections and Authentication

- **LDAPS/StartTLS** must verify server certificates and hostnames. Never retry `SSLHandshakeException`; more attempts will not fix a truststore or expired certificate.
- If LDAP returns `invalidCredentials`, do not retry so you do not trigger account lockout; inspect the bind DN, secret rotation, and account status.
- When a server restarts, pooled connections may become stale. Evict broken connections before retrying per pool policy; retrying on the same dead connection repeats the same error.
- Fail over retries to another LDAP server only if that endpoint is in an approved managed list with trusted TLS, compatible schema, and matching ACL policies.

### 7.2. Pooling and Resource Limits

An attempt may need to **borrow** a connection from a pool before searching. If the pool is exhausted, requests may wait on the pool without consuming JNDI connect timeout. Configure pool borrow timeout, max size, idle validation, and eviction according to the pooling library in use.

Do not treat `LdapContextSource.setPooled(true)` as complete configuration for every pooling setup. If the project uses `PoolingContextSource` or an external pool library, review that pool's own validation policies and exceptions. Certain exceptions such as pool exhaustion may require failing fast or tripping a circuit breaker rather than immediately adding more retries.

### 7.3. Referrals, Paging, and Multi-Layer Retries

- Searches following **referrals** can open additional LDAP connections; each server has its own timeouts and ACLs. Never follow referrals to servers outside your trust boundary.
- **Paged** searches consist of multiple requests. On mid-session failure, restarting the whole session can return changed or duplicate results if entries are mutating. Use cursor/paged-results controls and design duplicate/missing-item handling carefully.
- If both the gateway/HTTP client and the service retry LDAP, actual attempts multiply: 2 gateway attempts times 3 LDAP attempts equals up to **6 LDAP attempts** for a single incoming request.
- A circuit breaker can open during high failure rates to shed load, but must distinguish transient LDAP errors from permanent configuration errors; do not lump every error type into a single unclassified metric.

## 8. Observing Retry Outcomes and Incident Investigation

Record both **business-level requests** and **actual LDAP attempts**. Looking only at final HTTP request success rates can hide an LDAP degradation that retries are temporarily masking.

| Metric/Log | Purpose |
| --- | --- |
| `ldap_attempts_total` by read/lookup/search, outcome, and error group | Measure actual load hitting LDAP, including retries |
| `ldap_retry_attempts_total` | Show what fraction of requests require extra attempts |
| `ldap_retry_exhausted_total` | Detect when retries are insufficient to recover |
| `ldap_operation_duration_seconds` | Measure latency of each individual LDAP attempt |
| `ldap_request_end_to_end_duration_seconds` | Measure total latency including retry logic |
| `ldap_pool_wait_duration_seconds` (if pooled) | Separate pool contention from slow LDAP servers |
| LDAP server logs/result codes | Confirm network, authentication, ACL, and server health issues |

Tag metrics by operation type, normalized connection/cluster name, and error group. **Do not use passwords, real `uid` values, filters with personal data, full DNs, or sensitive exception messages as metric labels** due to data-leak risk and high cardinality.

Example of a safe operational audit record:

~~~text
ldap.operation=search
ldap.attempt=2
ldap.maxAttempts=3
ldap.failureCategory=NETWORK_TRANSIENT
ldap.retryDelayMs=247
ldap.terminalOutcome=SUCCESS
ldap.elapsedMs=1230
~~~

Field values are illustrative, not measured output. If retries succeed on the second attempt, an "availability" chart may still look healthy while p95 latency climbs sharply. Alerting should consider retry rate, exhaustion rate, latency, and queued request count together.

## 9. Testing Conditional Retries

Before rolling out to production, use a test LDAP server with dummy data, a least-privilege read account, valid TLS, and a fault-injecting network proxy in a test environment (such as Toxiproxy). Inject faults only in controlled labs; never intentionally disrupt networks or overload a directory serving real users.

### 9.1. Test Case Matrix

| Case | Simulation Method | Expected Outcome |
| --- | --- | --- |
| R1 | Search succeeds immediately | One attempt, no backoff sleep |
| R2 | Transient connect error on attempt 1; attempt 2 succeeds | Two attempts, with backoff and jitter |
| R3 | Read errors on first two attempts, then recovers | At most three attempts, returns valid data |
| R4 | Network error on all three attempts | Stops after three attempts; preserves final exception |
| R5 | Wrong credentials / code 49 | Stops immediately on attempt 1, no retry |
| R6 | ACL denial / code 50 | Stops immediately on attempt 1 |
| R7 | TLS/certificate error | Stops immediately, does not skip cert validation |
| R8 | Nonexistent DN, valid search returns 0 entries | Returns empty result; no retry |
| R9 | Search exceeds size/time limit | Stops per default policy; investigate search |
| R10 | Too little deadline left for another attempt | Does not start next attempt |
| R11 | Thread interrupted during backoff | Preserves interrupt flag and stops |
| R12 | Modify committed but response lost | Does not auto-resend write; reconciles state |
| R13 | Entire pool exhausted of connections | Verifies borrow limits and overload behavior |
| R14 | 100 concurrent requests hit network error simultaneously | Total attempts and load remain within thresholds |

For unit testing the classifier independently, construct Java exceptions whose cause is one of the JNDI exceptions in the table and assert `mayRetryRead` returns the right boolean. For integration testing, **observe actual requests passing through LDAP/proxy**; mocks that simply re-invoke a supplier do not verify JNDI timeouts, TLS, or connection pool handling.

### 9.2. Timing Calculation Exercise

Suppose reads against a slow LDAP server wait `read.timeout=1200 ms` before failing. There are three attempts, with base backoffs of 120 ms and 240 ms respectively, excluding jitter or TLS/bind:

\[
3\times1200 + 120 + 240 = 3960\ \text{ms}.
\]

The total is already **3,960 ms**, exceeding a 3,500 ms HTTP deadline. Setting `TOTAL_BUDGET_MS=3500` in the illustrative retry layer **skips launching a new attempt when insufficient estimated time remains**, though it cannot guarantee aborting an in-flight attempt. Explain when the service should drop the third attempt, reduce read timeout, optimize the query, or adjust the API deadline.

**Exercise completion criteria:** for read searches, verified network errors retry within bounds; auth/ACL/TLS errors do not retry; elapsed time and attempt counts are measured; returned data is not duplicated; writes with ambiguous outcomes are handled via reconciliation rather than unconditional resends.

## 10. Deployment Checklist

- [ ] Clearly identify which operations are read-only and idempotent; keep writes out of blanket retry policies.
- [ ] Implement a classifier for network/`unavailable` errors and a fail-fast list (auth, ACL, schema, TLS).
- [ ] Bound total attempts including the initial try; eliminate unbounded retry loops.
- [ ] Apply exponential backoff and jitter; never retry simultaneously across all instances.
- [ ] Configure valid JNDI connect/read timeouts, reasonable search time limits, and monitor end-to-end budgets.
- [ ] Verify behavior with pooling, referrals, TLS, and multiple LDAP endpoints.
- [ ] Avoid nested retries across gateway, API service, repository, and LDAP SDK.
- [ ] Enforce concurrency limits/circuit breakers to prevent retry storms when the directory degrades.
- [ ] When attempts are exhausted, propagate the error cleanly; never turn an LDAP failure into "user not found."
- [ ] Test network, TLS, auth, ACL, deadline, and uncertain-write scenarios in a staging environment.
- [ ] Build dashboards and alerts on attempt counts, exhausted retries, end-to-end latency, and LDAP load.
- [ ] Ensure logs exclude secrets, sensitive DNs, and unnecessary user identifiers.

Conditional retry in **Spring LDAP** must rest on **error classification + operation safety + remaining time budget**. A small, explicit, bounded policy is consistently more reliable than retrying everything: it recovers from brief network blips without endangering directory data or an already-overloaded system.
