# Pool Exhaustion, Unclosed Contexts, or Increasing Wait Times

When a Spring Data LDAP application starts slowing down, requests may wait a long time before any directory query even executes. A common cause is a connection pool running out of available contexts. This condition can stem from application code borrowing a `DirContext` without closing it, long-running LDAP queries, an undersized pool for the workload, or a slow-responding LDAP server.

All of these causes produce nearly identical symptoms: active borrowed contexts climb, idle contexts drop, and request wait times rise. The right fix starts by identifying where contexts are being held and for how long. Raising pool limits before understanding the root cause often just shifts pressure onto the LDAP server or masks a resource lifecycle leak.

## `ContextSource`, `DirContext`, and Pools

In Spring LDAP, `ContextSource` is the factory supplying LDAP contexts. Applications typically declare one shared `ContextSource` bean; that bean is not a single held connection. Each call to `getReadOnlyContext()` or `getReadWriteContext()` hands the application a `DirContext` for performing LDAP operations. With pooling enabled, the context is borrowed from a pool and calling `close()` on the context wrapper returns it to the pool.

`DirContext` is a lifecycle-managed resource. Every context obtained directly from `ContextSource` must be closed on every execution path, including when a query throws an exception or code stops iterating results early. Never store a context in a singleton field, never share a borrowed context across threads, and never rely on the garbage collector to return contexts to the pool in time.

`LdapTemplate` handles acquiring and releasing contexts for its standard operations. When using search APIs returning lists or mappers, the template closes the enumeration within the operation's scope. Risk increases when application code acquires `DirContext` directly, calls JNDI manually, or holds resources inside callbacks for too long. Do not acquire a context directly when an equivalent operation is already supported by `LdapTemplate`.

```mermaid
flowchart TD
    A[Application request] --> B{LDAP access path}
    B -->|LdapTemplate| C[Template borrows context]
    C --> D[Execute LDAP operation]
    D --> E[Template closes context]
    B -->|Direct ContextSource| F[Application borrows DirContext]
    F --> G[Application closes enumeration]
    G --> H[Application closes DirContext]
    E --> I[Context returned to pool]
    H --> I
```

Pools typically manage contexts grouped by access type or authentication credentials. Some setups maintain separate pools for read and write operations. Therefore, measure and diagnose each pool separately; headroom in the read pool does not mean the write pool has capacity.

## Recognizing Signs of Pool Exhaustion

Common symptoms include:

- LDAP-backed requests show rising latency or timeouts while non-LDAP requests stay normal.
- Active borrowed contexts (`active`) approach the maximum limit (`maxTotal` or equivalent).
- Idle contexts (`idle`) drop to 0 and waiting threads (`waiters`) climb.
- Time spent waiting to borrow a context increases before the LDAP query itself begins.
- When load drops, the pool never returns to baseline if contexts are held or leaked.

Metric names and getter APIs depend on the Spring LDAP version and underlying pooling library. Wrap the pool with a metric adapter or use the JMX/Micrometer instrumentation supported by your current version; never assume every version exposes identical getters. At minimum, collect:

| Group | Metrics | Meaning |
|---|---|---|
| Pool | Active, idle, max, waiters | Shows whether the pool is hitting its cap. |
| Borrow/return | Borrow count, return count, borrow wait duration | Separates wait time to acquire a context from operation execution time. |
| Lifecycle | Create/destroy count, validation failures | Detects connection churn or invalid contexts. |
| LDAP operation | Latency by operation type, timeouts, result codes | Reveals where queries or the server are slow. |
| Application | Request concurrency, thread pool, queue depth | Correlates incoming workload driving context demand. |

Never attach DNs, usernames, emails, or LDAP filters as metric labels. High-cardinality labels bloat metric systems and risk exposing personal data.

## Distinguishing Context Leaks, Undersized Pools, and Slow LDAP

You cannot diagnose a leak from a single snapshot showing `active = max`. Examine trends over time, context hold durations, and thread stack traces.

| Signal | Context Leak | Undersized Pool | Slow LDAP or Network |
|---|---|---|---|
| Active contexts | Climbs steadily and fails to drop back to baseline after load stops | Hits ceiling during peaks, then drops once requests finish | High while operations stall; usually drops when server recovers |
| Idle contexts | Usually drops to 0 and stays low | Drops to 0 during spikes, recovers afterward | May drop as concurrent queries wait on server |
| Waiters | Grows steadily, often persisting even after load drops | Tracks concurrency peaks | Grows alongside LDAP latency or timeouts |
| Context hold duration | Some contexts stay open abnormally long or have no return path | Individual ops are fast, yet total concurrency exceeds capacity | High operation time, often with socket read/connect waits |
| Primary evidence | Borrow path without close; active never returns to baseline | Measured load exceeds configured pool size | Threads waiting on I/O, server metrics, or rising network latency |

A useful check is watching the pool after stopping new incoming requests. If `active` stays elevated for a long time with no corresponding running LDAP operations, hunt for unclosed contexts first. If `active` drops back to baseline, review pool sizing or query duration. If `active` drops only after the LDAP server recovers, investigate server-side latency and networking.

## Checking Resource Lifecycles in Code

For standard operations, prefer `LdapTemplate` and let the template manage contexts:

```java
List<Person> people = ldapTemplate.search(
        query().where("objectClass").is("person"),
        (AttributesMapper<Person>) attributes -> new Person(
                (String) attributes.get("uid").get(),
                (String) attributes.get("cn").get()));
```

This illustrates using the search API to obtain mapped results. Imports and query builder usage must match your project's Spring LDAP version. Do not hold a `DirContext` manually just to run an operation already supported by `LdapTemplate`.

When calling JNDI directly is necessary, close both `NamingEnumeration` and `DirContext`. Closing the enumeration matters because it can hold search resources until iteration finishes or it is explicitly closed:

```java
DirContext context = contextSource.getReadOnlyContext();
try {
    NamingEnumeration<SearchResult> results = null;
    try {
        results = context.search(baseDn, filter, searchControls);
        while (results.hasMore()) {
            SearchResult result = results.next();
            process(result);
        }
    } finally {
        if (results != null) {
            results.close();
        }
    }
} finally {
    context.close();
}
```

This snippet shows resource closing order. In production code, preserve the primary exception and attach cleanup failures on enumeration/context close as suppressed exceptions or handle them per your resource-error policy; never let a cleanup error mask the query failure root cause. If the loop exits early, `finally` must still close both enumeration and context.

Common lifecycle bugs:

- Calling `ContextSource.getReadOnlyContext()` and closing the context only on the happy path.
- Failing to close `NamingEnumeration` when reading partial results or when a mapper throws.
- Storing a `DirContext` in a field to reuse across requests.
- Passing a context outside a callback and using it after the callback returns.
- Borrowing a second context while holding a first context, exhausting small pools through nested borrows.
- Catching and ignoring `NamingException` without closing resources.
- Closing the shared `ContextSource` or pool after each request instead of letting Spring manage bean lifecycle.

## Analyzing Thread Dumps and Wait Times

When a pool runs dry, capture multiple thread dumps a few seconds apart during the incident. A single dump is only a snapshot and can miss where threads are stalling.

- Threads blocked inside pool-borrow calls are waiting for a context to be returned or until `maxWait` expires.
- Threads blocked in socket reads or LDAP client I/O are likely holding a context while the server responds slowly.
- Threads holding one context while waiting to borrow a second context can cause starvation or deadlocks on small pools.
- Threads blocked on application locks or long business logic while holding a context indicate the borrow scope is wider than necessary.

Correlate stack traces with active/idle/waiters metrics and operation latency. Where possible, instrument borrow and return timestamps with a random operation ID, pool name, and lease duration. Never log DNs or credentials in lease telemetry. Leases exceeding thresholds can trigger alerts for inspection by thread name or trace ID.

## Distinguishing Timeout Types

Not all timeouts share the same cause. A request can stall at several layers:

| Timeout | When It Happens | Diagnostic Question |
|---|---|---|
| Pool borrow wait | Before obtaining a context | Is the pool out of contexts or are contexts unclosed? |
| Connect timeout | While opening a connection to the LDAP server | Is DNS, routing, TLS handshake, or server accept slow? |
| Read/socket timeout | While waiting for LDAP server response data | Is the server executing a slow query or is the network dropping packets? |
| Search time limit | Server caps search execution time | Are filter selectivity, indexes, and scope appropriate? |
| Application deadline | Overall request exceeds allowed budget | What is the sum of pool wait, connect, LDAP, and app processing time? |

Set finite, consistent timeouts. Pool borrow wait should never exceed the remaining request deadline. Connect/read/search timeouts should align with SLAs and query characteristics. When a request retries, total time across retries must fit inside the deadline; aggressive retries against an exhausted pool only worsen contention.

## Sizing the Pool for Real Load

The pool needs enough capacity for actual concurrency while staying within limits the LDAP server can sustain. A rough initial estimate uses Little's Law: average held contexts roughly equals throughput (operations per second) multiplied by average context hold time (in seconds).

For example, if a directory handles an average of 40 operations per second and each operation holds a context for roughly 0.1 seconds, average demand is about 4 contexts. Peak spikes, tail latency, long-running operations, and headroom must be measured via load testing before picking the maximum limit. Averages alone are not enough to set max pool size.

When tuning, consider:

- Connection and resource limits of the LDAP server, proxy, or load balancer.
- Number of application instances multiplied by per-instance pool size; total connections represent the real load on the directory.
- Separate read and write pools when configuration uses both context types.
- Bind accounts and permission policies; never reuse a context authenticated for a different principal.
- Context hold duration, concurrent requests, burst traffic, and long searches.
- Spare connection capacity for health checks, administration, and other services.

Never raise `maxTotal` merely because `waiters` climbed. If contexts are leaking, a higher cap only delays pool exhaustion. If the server is already saturated on connections or CPU, a larger pool can worsen latency and failure rates.

## Validation and Connection Churn

Pools can validate contexts before or after borrowing to detect dead connections. Overly frequent validation adds round-trips to the LDAP server; overly lax validation lets requests receive broken connections. Monitor validation failures, context creation/destruction rates, idle evictions, and bind errors.

If context creation/destruction spikes while active counts look erratic, check:

- Whether the LDAP server or load balancer closes connections after an idle timeout.
- Whether idle eviction and validation intervals misalign with infrastructure timeouts.
- Whether test-on-borrow or test-while-idle adds heavy load.
- Whether contexts are destroyed after network errors while the pool continuously recreates replacements.
- Whether credential changes or bind failures prevent the pool from keeping contexts alive.

Tune validators and eviction for your exact pooling library version. Never copy configuration properties from one Apache Commons Pool generation to another without checking the active API.

## Step-by-Step Diagnostic Workflow When Requests Slow Down

Proceed in order to isolate the root cause:

1. Record timestamps, sanitized correlation ID, logical directory name, and the slow operation type.
2. Snapshot active, idle, max, waiters, and borrow wait durations for each pool.
3. Separate context borrow wait time from connect, search, and result-processing time.
4. Capture multiple thread dumps; group threads waiting on the pool, waiting on sockets, processing results, or holding application locks.
5. Audit code calling `ContextSource` directly, raw JNDI, or long-lived callbacks; verify every enumeration and context closes in `finally`.
6. Inspect the LDAP server: connection counts, bind/search latency, CPU, connection limits, indexes, and backend errors.
7. Reduce or stop test load and watch whether `active` returns to baseline.
8. Only after confirming no leaks exist should you tune pool size, validation, or timeouts via controlled load tests.

```mermaid
flowchart TD
    A[LDAP request slow] --> B{High borrow wait?}
    B -->|No| C[Measure connect and operation latency]
    C --> D{LDAP or network slow?}
    D -->|Yes| E[Investigate server, filter, index, network]
    D -->|No| F[Investigate app processing and threads]
    B -->|Yes| G[Check active, idle, waiters, and thread dumps]
    G --> H{Active fails to return to baseline?}
    H -->|Yes| I[Hunt for context/enumeration leaks]
    H -->|No| J[Measure concurrency and pool sizing]
    I --> K[Fix lifecycle and run soak test]
    J --> L[Tune limits within server capacity]
```

## Testing and Verifying the Fix

Tests should cover both context release and pool behavior under load:

| Test | How to Run | Expected Outcome |
|---|---|---|
| Context closed on success | Execute normal LDAP operation | Active drops once operation completes. |
| Context closed on error | Have mapper or callback throw an exception | Context and enumeration are still closed. |
| Early search exit | Read partial results and break out | Enumeration closes and context returns to pool. |
| Controlled pool exhaustion | Hold contexts up to cap, then issue extra request | Wait stays bounded by max wait; waiters metric rises and returns to normal once contexts release. |
| Soak test | Sustain steady load long enough while tracking active/idle | No upward trend in active; pool returns to baseline when load stops. |
| LDAP server restart | Stop and restart server in test environment | Validator detects broken contexts and pool recovers per config. |
| Mixed read/write load | Drive concurrency across both operation types | Neither pool starves silently without detection. |

A leak test must not merely assert that requests succeed. Measure `active` before and after, repeat enough iterations to reveal upward drift, and verify the pool continues serving new requests. For tests using mocked contexts, assert `close()` is called exactly once on both success and failure paths.

## Safe Operations

- Alert when `active` stays near max over a window, `waiters` grows, or borrow wait breaches SLA thresholds.
- Alert separately on read and write pools; expose logical directory names rather than DNs or bind DNs.
- Track lease durations and operation durations with histograms, never using personal values as labels.
- Bound timeouts and retries so requests never hold threads waiting indefinitely.
- Maintain a runbook to gather metrics, thread dumps, and server health before increasing pool size.
- Never log passwords, access tokens, raw DNs, filters, or full exception messages during diagnostics.
- When restarting a pool or application is necessary, follow controlled operational procedures; a restart only clears transient symptoms and does not fix leaking code.

## Investigation Completion Checklist

- [ ] Measured active, idle, max, waiters, and borrow wait times per pool.
- [ ] Separated borrow wait from connect, read, and search latency.
- [ ] Captured thread dumps during the incident and classified waiting threads.
- [ ] Audited every directly acquired `DirContext` and `NamingEnumeration`.
- [ ] Verified error paths, early breaks, and timeouts still close resources.
- [ ] Correlated pool metrics with LDAP server connection/latency telemetry.
- [ ] Load tested after lifecycle or sizing fixes.
- [ ] Confirmed `active` returns to baseline after load stops with zero drift during soak tests.
- [ ] Confirmed logs and metrics contain no DNs, usernames, emails, or credentials.

Pool exhaustion is a symptom. Evidence from borrow wait times, context hold durations, thread dumps, and LDAP server health reveals the true root cause. When context lifecycles are managed cleanly and pools are sized to measured workloads, the system avoids both resource leaks and opening excessive connections that overload the directory.
