# Global, Per-Host, and Per-Downstream Connection Budgets

## Why Does an HTTP Client Need a Connection Budget?

A service typically calls multiple downstreams: payment, catalog, profile, identity, object storage, or internal APIs. Every open connection consumes a file descriptor, socket state, and kernel memory; HTTPS also carries TLS state and buffers; client pools maintain additional metadata and may keep idle connections for reuse. In-flight requests also hold body buffers, response streams, request context, and worker time.

If each HTTP client sets its own limits without a global budget, the process's total sockets can exceed file descriptor limits or container resources. Conversely, setting only a global limit allows a single downstream to consume all connections, starving other critical dependencies of capacity.

Budgets need to be set across multiple scopes:

- **Global/process**: Total outbound connections the process is permitted to open, leaving room for inbound sockets, files, databases, and administrative operations.
- **Per host/route**: Connection limit to a specific origin, typically supported by the connection pool.
- **Per logical downstream**: Total load limit to a service, even when the service spans multiple hostnames, aliases, or client pools.
- **Per tenant/operation**: Concurrency partitioning so one tenant or request type cannot exhaust capacity.

Beyond physical connections, you must also bound in-flight requests/streams. HTTP/2 can multiplex many requests onto a single TCP connection; therefore, connection count does not represent concurrent requests.

## 1. Distinguishing Connection, Route, Downstream, and Request

| Concept | Definition | Example |
|---|---|---|
| Physical connection | Open TCP/TLS socket | One TLS connection to `api.example.com:443` |
| Origin/route | Network destination of a connection by scheme, hostname, port, and routing/proxy context | `https://api.example.com:443` |
| Logical downstream | Business service called by the application | `PAYMENTS` may have multiple hostnames |
| In-flight request | Request currently being processed, with body/cancellation not yet finished | A payment creation call awaiting a response |
| HTTP/2 stream | A request/response stream multiplexed over an HTTP/2 connection | Multiple streams sharing one TCP connection |
| Pool idle connection | Connection already open but not currently used by a borrower | Connection waiting for the next request |
| Pending acquire | Request waiting for the pool to grant a connection | Pool slots exhausted or all connections leased |

These concepts require separate metrics and limits. A pool's max-per-route caps physical connections per route; a semaphore/bulkhead can cap in-flight requests to a logical downstream; a rate limiter caps requests per unit of time.

### 1.1. Defining a Stable Route Key

A route key is typically based on scheme, hostname, port, and proxy/TLS configuration that affects connection reuse. Normalize the hostname (lowercase, IDN per client rules), make the default port explicit, and do not include the URL path in the route key.

Do not use the resolved IP as the sole key for business quotas. One hostname can resolve to multiple IPs via load balancing; conversely, multiple hostnames can point to the same downstream. Limiting strictly by hostname can be bypassed if a service is called via multiple aliases. Therefore, enforce both a route cap and a logical-downstream cap.

Do not allow arbitrary caller-supplied hosts to create a new semaphore/pool per value. Route/downstream registries should come from trusted configuration or controlled service discovery; otherwise, maps/pools can grow unbounded for arbitrary hostnames.

## 2. Global Budget for the Process

### 2.1. Calculating from File Descriptor Limits

On Linux, each TCP socket typically consumes one file descriptor in the process. The process also needs FDs for:

- HTTP inbound listeners and accepted client sockets.
- Database connections.
- File input/output and temporary files.
- Logs, pipes, event loops, DNS, or other libraries.
- Metrics, tracing, health checks, and administrative connections.

Never allocate the entire `RLIMIT_NOFILE` to outbound HTTP. You can start from a budget like:

\[
C_{outbound}=F_{soft}-F_{inbound}-F_{database}-F_{files}-F_{internal}-F_{reserve}
\]

Where `F_soft` is the process soft FD limit, and the remaining terms are budgets reserved for each respective resource group. This is a budgeting model, not a kernel formula guaranteeing every socket always consumes exactly one unit on every platform.

For example, if a process has a soft limit of 1,024 FDs and reserves:

| Group | FD Budget |
|---|---:|
| Inbound sockets | 180 |
| Database connections | 80 |
| Open files, temp files, and logs | 100 |
| Metrics, tracing, DNS, and internal | 64 |
| Safety reserve | 100 |
| Remaining for outbound HTTP | 500 |

500 is a rough ceiling for outbound sockets in this example, not a target to saturate. Maintain headroom because workloads, file descriptors, and sidecars can vary over time.

### 2.2. Memory and Container Limits

Connections also consume kernel memory for socket buffers and TCP state. With TLS, the HTTP client also holds state, headers, buffers, and connection management objects. Some memory lives outside the Java heap; looking only at heap usage is insufficient.

You can approximate the budget:

\[
M_{connections}\approx C_{open}\times M_{perConnection}
\]

`M_perConnection` depends on the OS, socket buffer autotuning, TLS, client implementation, and workload. Do not treat a generic constant as an exact measurement; benchmark and observe RSS, native memory, direct buffers, socket metrics, and container memory.

The global outbound limit should be the smallest appropriate value among the FD budget, memory budget, network capacity, and downstream handling capacity. If the container has PID, memory, or ephemeral-port limits, factor those into the capacity review as well.

### 2.3. Do Not Use One Number for All Replicas

If each replica permits 500 outbound connections and the deployment runs 20 replicas, the downstream may receive up to 10,000 connections at the cluster level, excluding other callers. Therefore, scale accordingly:

\[
C_{cluster}=C_{perReplica}\times N_{replicas}+C_{otherCallers}
\]

When autoscaling adds replicas, total connections can surge abruptly even though per-process config did not change. Downstream limits must be verified against max replicas, rollout surges, and other callers.

### 2.4. Ephemeral Ports, NAT, and Connection Churn

Each outbound TCP connection also uses a local ephemeral port in the connection tuple. Available port range, source addresses, remote destinations, and post-close TCP states affect the ability to establish new connections. When an application repeatedly creates and closes connections instead of reusing a pool, tuples can linger in states like `TIME_WAIT`; NAT or conntrack must also track flow state.

Consequently, a process can hit connection-creation failures or port/conntrack exhaustion even when the FD count has not reached its limit. Symptoms typically accompany high connection create/close rates, many short-lived connections, retries, or lack of keep-alive reuse.

Practices:

- Reuse HTTP clients and connection pools across lifecycles.
- Set finite max connections and request concurrency.
- Avoid creating a client/socket per request.
- Monitor connection churn, `TIME_WAIT`, ephemeral port ranges, and node-level NAT/conntrack capacity.
- Tune OS port ranges or NAT capacity only after measuring and identifying the real bottleneck; do not use such tuning to mask connection leaks or retry storms.

No single `max connections` formula based purely on ephemeral port ranges fits every environment: tuples vary by remote endpoint/source address, and NAT imposes its own limits. Include node/network limits in capacity tests alongside FD and memory budgets.

## 3. Per-Host/Route Limits

Connection pools typically have two physical limits:

- **Max total**: Maximum connections managed by the pool across all routes.
- **Max per route**: Maximum connections to a single route/origin.

For example, a pool has max total 300 and max per route 60. One route cannot exceed 60 connections; the sum across all routes also cannot exceed 300. Configuring only max total lets a hot downstream consume most of the pool. Configuring only max per route without max total lets a growing number of routes push total connections out of control.

Some HTTP clients expose explicit pool settings; option names and semantics depend on the library. Check whether a limit applies to open connections, leased connections, or concurrent requests. A physical pool limit does not necessarily cap HTTP/2 streams.

### 3.1. Pool Acquire Timeout and Pending Queues

When a route reaches max connections, new requests may wait for a connection to return to the pool. This wait time must be bounded by a connection-request/acquire timeout.

Pending acquires are also resources: each waiter holds request context, futures, callbacks, and possibly payloads. Do not let the pool wait queue grow unbounded. If the pool lacks a bounded pending queue, cap incoming requests upfront using admission control/bulkheads.

On acquire timeout:

1. Do not send the request downstream.
2. Record metrics by route and logical downstream.
3. Return an overload error or retry according to budget/backoff if the operation is safe.
4. Do not retain any reserved permits or buffers once the request is no longer waiting.

## 4. Per-Logical-Downstream Limits

A service may be reached via multiple routes:

- `payments.internal` and `payments.service.local`.
- Multiple region/zone endpoints.
- Direct hostname and hostname via proxy.
- Multiple client instances or pools within the same process.

If each route has a cap of 40, four routes pointing to the payment service can open 160 connections. If payments can only handle 80 connections from a process or deployment, a logical-downstream cap of 80 is needed to aggregate the routes.

Downstream budgets should be defined by stable service identity, independent of the hostname passed by the caller. Each route still keeps its own cap to prevent overloading one endpoint; the logical cap protects the overall service.

### 4.1. Multiple HTTP Clients in One Process

Two libraries or two separate `HttpClient` instances can manage separate pools. In that case, each pool's max total is not the process's global max. For example, pool A with max 100 and pool B with max 100 can jointly open 200 connections.

You should:

- Reuse a single client/pool for the same TLS/proxy/transport configuration when appropriate.
- Account for total connections across all pools.
- Use a shared budget coordinator if multiple clients call the same downstream.
- Avoid creating new clients/pools per request.
- Close clients/pools according to component lifecycle when required by the API.

## 5. Physical Connection Budget and Request Concurrency Budget

### 5.1. HTTP/1.1

In common HTTP clients, an HTTP/1.1 connection typically serves one active request at a time; the connection returns to the pool after the response body is consumed or closed. HTTP pipelining is rarely used and you should not assume the client multiplexes multiple requests over the same connection.

Thus, for HTTP/1.1, leased connections closely track concurrent requests using the transport to a route, though specific client semantics must still be verified.

### 5.2. HTTP/2

HTTP/2 multiplexes multiple streams over one TCP connection. A single connection can carry many concurrent requests/responses; stream limits depend on the peer's `SETTINGS_MAX_CONCURRENT_STREAMS`, client policy, and resources on both sides.

Therefore:

- Max physical connections do not equal max in-flight requests.
- A route with only a few connections can still open hundreds of streams/requests.
- If a downstream only tolerates 50 concurrent requests, a stream/request concurrency cap of 50 is needed even with only 2 TCP connections.
- Closing an HTTP/2 connection can disrupt many active streams on it; cancellation should target the specific request/stream when supported by the client.

### 5.3. Three Separate Budget Types

| Budget | Unit | Protects |
|---|---|---|
| Connection budget | Physical sockets/connections | FDs, socket memory, TLS state, and downstream connection limits |
| In-flight budget | Running requests/streams | CPU, workers, response buffers, and downstream processing capacity |
| Rate budget | Requests per second/minute | Throughput, API quotas, and downstream rate limits |

A system needs all three. A connection cap does not stop HTTP/2 from opening too many streams; an in-flight cap does not prevent a pool from holding many idle sockets; a rate limit does not prevent a very slow request from holding a connection.

## 6. Calculating Per-Host and Global Budgets

### 6.1. Constraints

Suppose there are `n` downstreams. Let `C_i` be the maximum connections allocated to downstream `i`, and `C_global` be the process's max outbound connections. They must satisfy:

\[
0\le C_i\le C_{i,max}
\]

\[
\sum_{i=1}^{n}C_i\le C_{global}
\]

Where `C_i,max` is further bounded by the downstream's quota, route count, pool implementation, and cluster capacity. If multiple routes belong to the same downstream, the sum of caps across those routes must not exceed the logical downstream cap.

### 6.2. Allocation Example

Suppose the global outbound budget is 300 connections. An allocation might look like:

| Downstream | Per-host cap | Logical downstream cap | Notes |
|---|---:|---:|---|
| Payments | 40 | 60 | Critical transactions, multiple routes/regions |
| Catalog | 80 | 100 | Read-heavy, cacheable |
| Profile | 50 | 60 | Short requests |
| Identity | 30 | 40 | Reserved capacity for auth |
| Telemetry | 20 | 20 | Best-effort, can drop/buffer within limits |
| Sum of logical caps | — | 280 | Leaves 20 connections headroom in global budget |

The per-host cap must be less than or equal to the downstream's logical cap. For instance, Payments has a logical cap of 60 even though two routes each have a cap of 40; the theoretical route sum of 80 is still capped at 60 by the coordinator.

These numbers are illustrative only. Gather real measurements on request rates, latency, connection reuse, HTTP version, downstream quotas, and FD/memory budgets to allocate properly.

### 6.3. Reserving Capacity for Critical Dependencies

If telemetry or a batch export consumes all global permits, payments/identity could fail to make calls even while those downstreams are healthy. You can reserve dedicated quotas or use weighted/fair admission:

- Reserved minimum for critical downstreams.
- Dedicated max so one dependency cannot exceed its quota.
- Shared headroom to utilize capacity when other dependencies have low load.
- Priority classes or weighted fair queues for critical requests.
- Separate bulkheads for best-effort/background workloads.

Do not over-reserve capacity per downstream to the point where total reservations exceed the global budget. Define rules for borrowing idle capacity and reclaiming it when critical load rises.

## 7. Example of Global and Per-Downstream Admission Control

The connection pool is responsible for capping physical connections. An application-layer coordinator can bound in-flight requests process-wide and per logical downstream. The following example uses a single lock/condition to check both quotas atomically, avoiding holding a global permit while waiting for a route quota or vice versa.

```java
import java.time.Duration;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

enum Downstream {
    PAYMENTS, CATALOG, PROFILE, IDENTITY, TELEMETRY
}

final class RequestBudget {
    private final ReentrantLock lock = new ReentrantLock(true);
    private final Condition capacityChanged = lock.newCondition();
    private final int globalLimit;
    private final Map<Downstream, Integer> limits = new EnumMap<>(Downstream.class);
    private final Map<Downstream, Integer> inUse = new EnumMap<>(Downstream.class);
    private int globalInUse;

    RequestBudget(int globalLimit, Map<Downstream, Integer> perDownstream) {
        if (globalLimit <= 0) {
            throw new IllegalArgumentException("globalLimit must be positive");
        }
        this.globalLimit = globalLimit;
        for (Downstream target : Downstream.values()) {
            Integer limit = perDownstream.get(target);
            if (limit == null || limit <= 0) {
                throw new IllegalArgumentException("Missing/invalid limit for " + target);
            }
            limits.put(target, limit);
            inUse.put(target, 0);
        }
    }

    Lease acquire(Downstream target, Duration wait)
            throws InterruptedException, TimeoutException {
        long remaining = wait.toNanos();
        if (remaining < 0) {
            throw new IllegalArgumentException("wait must not be negative");
        }

        lock.lockInterruptibly();
        try {
            Integer targetLimit = limits.get(target);
            if (targetLimit == null) {
                throw new IllegalArgumentException("Unknown downstream: " + target);
            }

            while (globalInUse >= globalLimit
                    || inUse.get(target) >= targetLimit) {
                if (remaining <= 0) {
                    throw new TimeoutException("Downstream capacity exhausted: " + target);
                }
                remaining = capacityChanged.awaitNanos(remaining);
            }

            globalInUse++;
            inUse.put(target, inUse.get(target) + 1);
            return new Lease(this, target);
        } finally {
            lock.unlock();
        }
    }

    private void release(Downstream target) {
        lock.lock();
        try {
            int current = inUse.get(target);
            if (current <= 0 || globalInUse <= 0) {
                throw new IllegalStateException("Request budget released too many times");
            }
            inUse.put(target, current - 1);
            globalInUse--;
            capacityChanged.signalAll();
        } finally {
            lock.unlock();
        }
    }

    static final class Lease implements AutoCloseable {
        private final RequestBudget owner;
        private final Downstream target;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(RequestBudget owner, Downstream target) {
            this.owner = owner;
            this.target = target;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                owner.release(target);
            }
        }
    }
}
```

Use the lease across the entire duration the request occupies downstream capacity:

```java
try (RequestBudget.Lease ignored = budget.acquire(
        Downstream.PAYMENTS, Duration.ofMillis(250))) {
    HttpResponse<String> response = httpClient.send(
            request, HttpResponse.BodyHandlers.ofString());
    return response.body();
}
```

For streaming response bodies, hold the lease until the body is consumed or closed—do not release it immediately after receiving response headers. If the task is cancelled, the lease is only released once the operation and cleanup have finished per the client contract.

This is a request concurrency budget, not a physical connection pool. Under HTTP/2, one request lease may correspond to a stream on a shared connection. If physical sockets need to be capped, you still must configure the pool/transport separately. In production code, check for overflow when converting long `Duration`s to nanoseconds and add wait/rejection metrics.

## 8. Pool Lifecycle and Connection Reuse

### 8.1. Reusing Clients and Pools

Create HTTP clients/pools tied to the service or component lifecycle, not per request. Connection reuse cuts TCP/TLS handshakes, FD churn, and latency.

A pool needs policies for:

- Max total and max per route.
- Connection acquisition timeout.
- Idle eviction and max lifetime.
- Validation/keepalive aligned with proxies/servers.
- Bounded pending acquires.
- Closing the pool/client on owner shutdown if required by the API.

Do not leave response bodies unread or unclosed; in some clients, connections return to the pool only after the body stream finishes or closes. A forgotten response body can drive up leased connections in the pool and cause other requests to hit acquire timeouts.

### 8.2. Idle Connections Also Consume Resources

An idle connection has no running request, yet it can still hold an FD, kernel socket memory, TLS/session state, and pool metadata. Therefore, max total should account for both leased and available/open connections per pool semantics.

If the pool only reports a leased count, do not use it as a substitute for open connection count. Track:

- Leased/active connections.
- Available/idle connections.
- Pending acquisitions.
- Max total and max per route.
- Connection creation/close rates.
- Connection age and idle age.

### 8.3. JDK HttpClient and Pool Limits

`java.net.http.HttpClient` manages connection reuse internally, but the standard API does not expose general public configuration equivalent to `maxTotalConnections` and `maxConnectionsPerRoute`. Do not rely on unsupported internal properties as a stable contract.

If you need to limit request concurrency, use admission/bulkheads at the application layer. If you need exact control over physical connection counts, choose an HTTP client/connection manager with explicit pool APIs or enforce limits at an egress/proxy layer; test behavior on your target JDK.

## 9. HTTP/2, Multiplexing, and Stream Budgets

With HTTP/2, a route may use one or a few TCP connections, each carrying many streams. Available streams can vary based on `SETTINGS` from the peer and the client implementation.

Set two independent limits:

1. Max physical connections to a route/downstream.
2. Max in-flight requests/streams to a logical downstream.

If the peer lowers `MAX_CONCURRENT_STREAMS`, the client may queue requests waiting for stream slots even while physical connections remain open. If the peer allows many streams, the downstream can still become overloaded on CPU/DB. The application's in-flight cap protects business-level concurrency.

When cancelling an HTTP/2 request, the client should reset/cancel the stream per its API. Closing the entire connection disrupts many other streams; do not use connection closure to cancel an individual request if the transport supports stream cancellation.

## 10. Fairness, Bulkheads, and Tenant Quotas

A downstream may be used by multiple business groups. If all requests share a single semaphore, a batch job can exhaust all permits before interactive requests arrive.

Ways to partition:

- Separate bulkheads for interactive, batch, and background traffic.
- Per-tenant in-flight caps.
- Weighted fair queues or priority-based schedulers.
- Reserved capacity for authentication/payment/critical paths.
- Separate rate limits per tenant and downstream.
- Early admission rejection for best-effort work when capacity is low.

Fairness must balance utilization and latency. Strict FIFO can cause head-of-line blocking if the request at the head targets a congested downstream; unbounded priority can starve lower tiers. Choose policies based on SLOs and test under mixed workloads.

## 11. Retries and Connection Budgets

A retry is a new request attempt and consumes new capacity. Holding a permit during backoff wastes concurrency; releasing and retrying indefinitely can trigger a retry storm. Typically:

1. The request has a finite deadline and retry budget.
2. Each attempt acquires capacity before calling downstream.
3. Release the connection/request lease after the attempt finishes and the body is closed.
4. Perform backoff with jitter outside the connection lease.
5. Before the next attempt, verify sufficient deadline remains and the circuit breaker permits it.
6. Only retry safe operations or those with an idempotency key.

If the transport retries automatically, include internal retries in downstream load calculations and metrics. Avoid configuring retries at multiple layers simultaneously without a shared budget.

## 12. Observing and Diagnosing Connection Budgets

### 12.1. Global Metrics

- Total outbound open connections across all clients/pools.
- Total leased, idle, and pending connections.
- FD count and FD limit/headroom.
- Socket memory/RSS/native memory where observable.
- Connection create/close rate.
- Pool acquire latency and timeouts.
- In-flight requests and rejections.

### 12.2. Per-Route and Per-Downstream Metrics

| Metric | Question |
|---|---|
| Open/leased/idle per route | Which route is holding connections? |
| Pending acquire per route | Which route frequently runs out of slots? |
| In-flight requests per downstream | Which service is receiving high concurrent requests? |
| Stream count per HTTP/2 connection | Are many streams packed onto few connections? |
| Acquire wait p95/p99 | How long do requests wait on the pool? |
| Rejection/timeout by downstream | Which bulkhead is hitting its limit? |
| Connection age/idle age | Are connections stale or idle for too long? |
| Retry attempts per operation | Are retries amplifying load? |
| Downstream latency/error rate | Does capacity match server processing ability? |

Attach metrics to stable logical downstream IDs; do not create metric labels using full URLs or arbitrary hostnames because cardinality can grow unbounded. Detailed routes can be logged with sampling, while metrics should use finite enumerations.

### 12.3. Signs of Misconfiguration

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| FDs climb steadily over time | Connections/clients not closed or pools created repeatedly | Pool registry, response bodies, FD ownership |
| Pending acquires rise while downstream latency is low | Per-route pool too small or connections held | Leased/idle, body close, route cap |
| One downstream dominates global connections | Missing logical cap/fairness | Per-target budget and reserved capacity |
| Few HTTP/2 sockets yet request latency rises | Stream concurrency or server capacity exhausted | In-flight streams, peer max streams, server metrics |
| Large idle pool and high FD count | Max total/minimum idle too large | Idle eviction, max lifetime, reuse patterns |
| Retries climb alongside timeouts | Retry storm or unpropagated deadlines | Retry budget, backoff, idempotency |
| Acquire timeouts while FDs remain plentiful | Per-route cap or pool-specific limit hit before global | Route stats and client pool config |

## 13. Capacity Testing and Rollout

Before finalizing budgets:

1. Inventory every HTTP client/pool in the process and the routes they call.
2. Identify downstream logical identities and their aliases/regions.
3. Measure HTTP/1.1 vs. HTTP/2 usage, connection reuse, and stream concurrency.
4. Calculate the FD budget after subtracting inbound, DB, files, logs, and safety reserve.
5. Set global max, per-route max, and per-downstream request caps.
6. Verify cluster-wide connection counts at max replicas and during rollout surges.
7. Run single-downstream, mixed-workload, and slow-downstream tests.
8. Confirm no single dependency can exhaust global capacity.
9. Test pool exhaustion, acquire timeouts, abandoned response bodies, and cancellation.
10. Test autoscaling replica scale-out/in and client restarts.
11. Observe FDs, RSS, socket counts, pending acquires, p95/p99, and downstream errors.
12. Roll out gradually with rollback thresholds when connections/rejections/latency breach SLOs.

Capacity tests must include idle connections after bursts; measuring only at peak load can miss pools holding excessive sockets after traffic subsides.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting only max total | One downstream exhausts the pool | Max per route and logical downstream cap |
| Setting only max per route | Multiple routes push total connections past FD budget | Global max across all pools |
| Each client has an uncoordinated pool | Total process connections exceed expectations | Reuse clients and enforce a shared global budget |
| Using host as logical service key | Aliases/regions bypass service quotas | Route cap plus logical-downstream cap |
| Bounding only physical connections | HTTP/2 can still open too many streams | In-flight request/stream budget |
| Bounding only request concurrency | Pool can retain many idle sockets | Physical connection cap and idle eviction |
| Unbounded pending acquires | Queue retains requests/context and increases latency | Acquire timeout and bounded admission |
| Ignoring inbound/DB/file FDs | Process hits `Too many open files` | Global FD budget with reserves |
| Creating `HttpClient` per request | Poor connection reuse, socket churn | Client lifecycle tied to service/component |
| Not closing response bodies | Connections are not returned to the pool | Consume/close bodies per contract |
| Retrying while holding permits during backoff | Capacity held idle with no running request | Release leases between attempts |
| Unbounded retries | Amplified load on downstream | Deadlines, jitter, circuit breakers, idempotency |
| Configuring per replica while ignoring cluster size | Autoscaling exceeds downstream quotas | Compute across max replicas and other callers |

## 15. HTTP Connection Budget Checklist

Before deploying, confirm:

1. Have all HTTP clients and connection pools in the process been inventoried?
2. Does the global outbound cap subtract inbound, DB, file, and safety reserves from the FD limit?
3. Does each route have max physical connections and an acquire timeout?
4. Do routes sharing a downstream have a combined logical cap?
5. Does HTTP/2 have a separate in-flight stream/request cap?
6. Is there a separate rate limit if the downstream has time-based quotas?
7. Are pending acquires/queues bounded and configured with timeouts?
8. Are connection idle/max lifetimes aligned with servers/proxies?
9. Are clients/pools reused per lifecycle and are response bodies closed?
10. Do retries enforce budgets, backoff, idempotency, and timely lease release?
11. Does the cluster-wide cap account for max replicas and rollout surges?
12. Are fairness/bulkheads in place so batches or tenants cannot exhaust global capacity?
13. Do metrics cover global, per-route, and per-downstream while avoiding unbounded cardinality?
14. Have load tests verified HTTP/1.1, HTTP/2, pool exhaustion, slow downstreams, and cancellation?

## Conclusion

HTTP connection budgets must be controlled at the process, route/host, and logical downstream levels. The global cap protects FDs, socket memory, and process resources; the per-route cap protects individual endpoints; the logical cap aggregates multiple aliases/client pools for a single service so one dependency cannot exhaust capacity. Leave headroom for inbound traffic, databases, files, and internal operations, and calculate total connections across max replicas.

Physical connections, in-flight requests/HTTP/2 streams, and request rates are three distinct budgets. Bound all three, enforce finite acquire timeouts and pending admission, reuse clients/pools, close response bodies, align idle/max lifetimes with servers, and control retries. Monitor leased/idle/pending counts, FDs, memory, stream concurrency, and latency per downstream to tune based on real workload data.
