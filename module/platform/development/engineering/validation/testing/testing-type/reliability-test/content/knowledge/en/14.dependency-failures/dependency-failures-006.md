# Dependency Recovers but Application Has Not Reconnected

A dependent service may already be healthy again while the calling application continues failing. A database may accept new connections, a broker may accept publishes, or an external API may respond normally, yet the application keeps using dead sockets, holding its connection pool in an error state, caching old IP addresses, or keeping a circuit breaker open. This is the gap between **dependency recovery** and **client reconnection**.

In reliability testing, both milestones must be verified. A health check from the provider side proves only that the dependency can serve a probe at that instant. It does not prove every client has detected recovery, refreshed connections, updated routing, and resumed pending work. A service is truly recovered for users only when the call path from application to dependency works again and associated business flows meet SLIs/SLOs.

## 1. Why Does the Application Keep Failing When the Dependency Is Healthy?

During a dependency outage, multiple states on the application side can become stale or invalid. Restarting the dependency does not automatically repair all client-side state.

Common causes:

- **Stale sockets:** TCP connections established before the outage were closed by the peer, firewall, NAT, or load balancer. The pool retains references to dead sockets and discovers the failure only when subsequent requests use them.
- **Connection pool fails to evict bad connections:** the driver does not validate connections on checkout, or background validation runs too infrequently.
- **Stale DNS cache or service discovery:** the dependency moved to a new IP, yet the runtime, resolver, or client still uses the old address.
- **Circuit breaker remains OPEN:** the dependency is healthy, yet the breaker's wait duration has not elapsed or probes have not run to transition to HALF-OPEN/CLOSED.
- **Stopped retries or reconnects:** the application retried a fixed number of times and remained in an error state without background recovery.
- **Overlong backoff:** the client is waiting out a large retry delay even though the dependency has recovered.
- **TLS or authentication:** TCP connectivity works, yet handshakes, certificates, tokens, or credentials are no longer valid.
- **Resource exhaustion:** pools are depleted, threads are blocked, or semaphores/queues are stuck; the application lacks resources to open new connections.
- **Desynchronized client state:** one instance reconnected while another still uses an old endpoint, route, or configuration.
- **Unresumed work:** new connections work, yet previously failed messages, transactions, or requests have not been retried or reconciled.

Therefore, monitor dependency state, client connection state, and business outcomes together. Never conclude the application has recovered solely from a database, broker, or external API dashboard.

## 2. Distinguishing Recovery Layers

A network call traverses multiple layers, and each layer can recover at a different time:

| Layer | What Recovers? | Appropriate Evidence |
| --- | --- | --- |
| Dependency process | Process is running and ready to accept requests | Process health, readiness, and startup logs |
| Endpoint/network | Network path and routing to endpoint work | DNS lookup, TCP connect, and route checks |
| Protocol/security | TLS handshake, auth, and protocol negotiation succeed | Handshake results, authentication, and permission checks |
| Client connection | Application creates or obtains a usable connection | Connection pool metrics, validation, and test requests |
| Application operation | Dependency call completes per contract | Query/RPC/publish outcomes and error codes |
| Business workflow | Business flow resumes accurately with consistent data | End-to-end transactions, reconciliation, and SLIs |

An endpoint may pass health checks while the application remains blocked due to missing permissions or stale credentials. A successful TCP connect does not prove database queries or publish operations succeed. Place probes at the exact layer requiring verification alongside an end-to-end test representative of business flows.

## 3. Connection Lifecycle and States Prone to Getting Stuck

Applications commonly manage connections via pools or long-lived clients. A connection can pass through states:

1. **Created:** socket or session is initialized.
2. **Validated:** client verifies the connection is usable.
3. **In use:** a request is actively using the connection.
4. **Idle:** connection rests in the pool for reuse.
5. **Stale/broken:** connection is closed or invalid, though the client has not detected it yet.
6. **Evicted:** bad connection is removed from the pool.
7. **Reconnecting:** client opens a new connection or refreshes the session.
8. **Ready:** new connection passes validation and can serve requests.

An outage can turn many idle connections stale simultaneously. If the pool detects dead sockets only when requests check them out, many initial post-recovery requests fail together. If the pool fails to evict broken connections, errors persist long after the endpoint is healthy.

A reliable pool must define:

- When connections are validated: on creation, checkout, return, or periodically.
- Which connections are evicted upon network, protocol, or authentication errors.
- Maximum connection lifetime and idle duration limits.
- Minimum/maximum pool sizes and replenishment behavior after exhaustion.
- Behavior when every existing connection is stale.
- Limits on new connection creation to prevent reconnect storms.

Do not validate a connection merely by checking whether the client-side socket appears open. A socket can look open locally even when the peer closed it or the network path dropped connectivity. Use protocol-appropriate validation or a lightweight timed request.

## 4. Detecting Dependency Recovery

Clients need a way to determine when to attempt reconnection. Options can combine:

- Dependency health/readiness endpoints.
- DNS or service discovery returning current endpoints.
- Trial TCP connects and TLS handshakes.
- Lightweight protocol probes such as database pings or metadata requests.
- Outcomes of deterministic, safe business calls.
- Events from a control plane or orchestrator when endpoints recover.

Probes must test the exact capability the application depends on. For example, database readiness may require a writable primary, not merely a readable replica. Broker health may require verifying metadata and publish permissions on the target topic. An external API may return HTTP 200 on health while the application's token has expired.

Avoid probing too frequently or letting every instance probe simultaneously. If hundreds of clients send probes the moment a dependency recovers, probing itself can cause a load spike. Spread probes with jitter, cap concurrency, and rely on trustworthy orchestration recovery signals where available.

## 5. DNS, Endpoint Addresses, and Service Discovery

After failover, a dependency's endpoint address may change. Clients must refresh DNS or service discovery per policy. Some runtimes cache DNS longer than record TTLs; some HTTP clients or connection pools pin connections to old IPs even after DNS updates.

During testing:

- Record hostnames, IPs, and resolution timestamps on the client.
- Verify TTL enforcement across the runtime and resolver.
- Check whether clients re-resolve after connection failures or connection age expiry.
- Verify old connection pools drain or evict connections when endpoints change.
- Check whether all instances update endpoints within comparable timeframes.
- Ensure resolvers or service discovery stop returning addresses from decommissioned zones.

Do not simply lower DNS TTL and assume clients immediately adopt new addresses. DNS TTLs do not force every library to drop caches identically, nor do already-open connections switch to new IPs automatically. Test the actual behavior of the resolver, runtime, HTTP client, and pool.

## 6. Circuit Breakers and When Calls Are Permitted Again

A circuit breaker may remain OPEN after a dependency recovers. This is intentional to avoid calling back too early. Once open duration expires, the breaker moves to HALF-OPEN and allows a limited number of probes. Only if enough probes pass criteria does the breaker transition to CLOSED.

Points to verify:

- Does open duration fit the dependency's recovery profile?
- Once duration elapses, does the breaker actually transition to HALF-OPEN?
- Do probes reach the current endpoint using valid credentials?
- Are successful probes properly counted toward closing the breaker?
- Do failed or overly slow probes reopen the breaker accurately?
- Do instances maintain local breaker state or share state?
- Are blocked requests during OPEN failed fast or served an appropriate fallback?

With local breaker states, one instance may close while another remains OPEN. This is not necessarily a bug if permitted by design, yet you must measure convergence time and aggregate load on the dependency. Avoid forcing every breaker closed at once if the dependency barely has capacity for initial traffic.

## 7. Bounded Retries, Reconnects, and Backoff

Retries help recover from transient failures, yet unbounded retries trigger reconnect storms. Right as a dependency restarts, hordes of clients open connections, authenticate, refill pools, and resend requests simultaneously. The sudden surge can overload the newly recovered dependency again.

A reconnect policy must define:

- Maximum attempt count or retry window.
- Increasing backoff, preferably with jitter to spread attempts.
- Dedicated timeouts for DNS, TCP connect, TLS handshake, and requests.
- Concurrency caps for new connections and probes.
- Stop conditions for unrecoverable errors like bad credentials or invalid configuration.
- Transition to low-rate background retries once per-request retry limits are reached.
- Feedback to waiting requests or external clients.

For instance, a client can retry reconnection with jittered exponential backoff up to a cap. Once reached, the current request fails with a retryable error while the connection manager probes in the background at a lower rate. Once a fresh connection validates, traffic ramps up gradually.

Do not retry all errors identically. DNS `NXDOMAIN`, invalid certificates, permission denials, or incompatible schemas normally require fixing configuration or permissions rather than continuous retries. Timeouts or connection resets may be transient, yet writes still require idempotency keys or status lookups before resending.

## 8. Request State and Interrupted Work

When connectivity drops, the client may not know whether the dependency executed the operation. For example, a database may commit a transaction before dropping the response; a broker may persist a message while the producer misses the ack; an external API may complete payment while dropping the response.

Therefore, successful reconnection alone does not resolve requests that failed during the outage. Classify work:

- **Not yet sent:** safe to retry once connectivity returns.
- **Sent without confirmation:** outcome undetermined; look up via operation ID or idempotency key.
- **Committed/confirmed:** do not repeat the business effect.
- **Explicitly rejected:** handle per error type and API contract.
- **Unacknowledged message:** may be redelivered; handlers must tolerate duplicate delivery.

For databases, verify transaction commit/rollback and persisted data state. For brokers, verify producer confirmations, consumer offsets, acks, and redeliveries. For external write APIs, use idempotency keys or status lookup endpoints if available. Every undetermined operation must reconcile before declaring the business flow recovered.

## 9. Testing When a Dependency Recovers While Clients Fail to Reconnect

A test scenario should reproduce the outage, restore the dependency, and measure the interval from dependency health until the application succeeds again.

General workflow:

1. Start the application and dependency healthy; record baselines for connection pools, DNS, breakers, and SLIs.
2. Generate representative load to populate both active and idle pool connections.
3. Inject controlled faults: stop the dependency, reset connections, switch endpoints, or block network paths.
4. Verify clients detect errors, evict broken connections, or transition breakers to OPEN per criteria.
5. Restore the dependency and confirm readiness on the dependency side.
6. Retain or reproduce stale client conditions: stale sockets, DNS cache, OPEN breakers, or broken pools.
7. Send requests through real application paths; observe DNS, connect, TLS, pooling, probes, and the first successful request.
8. Verify all instances reconnect, traffic ramps within limits, and SLIs return to threshold.
9. Reconcile outage-window requests, transactions, and messages for loss or duplication.

Do not verify recovery solely by restarting the application after the dependency heals. Restarting wipes stale state and hides the exact reconnection bugs you need to detect. Include scenarios keeping client processes alive throughout the outage unless process restart itself is the behavior under test.

## 10. Cause-Based Scenario Matrix

| Scenario | How to Reproduce | Expected Evidence |
| --- | --- | --- |
| Stale sockets in pool | Stop or reset dependency while clients hold connections | Clients detect dead sockets, evict them, and open fresh ones |
| Endpoint IP change | Move dependency to new address after failover | DNS/discovery refreshes; pool stops targeting old IP |
| Circuit breaker stuck OPEN | Restore dependency before open duration expires | Breaker enters HALF-OPEN on schedule, probes pass, closes |
| Credential/TLS error | Restore process with rotated cert or revoked credential | Client detects auth failure, reloads valid credentials, re-handshakes |
| Pool exhausted | Queue waiting requests during outage | Waiters stay bounded; pool replenishes and unblocks waiters |
| Reconnect storm | Recover many clients simultaneously | Backoff/jitter and concurrency limits spread connection load |
| Single instance fails to recover | Cause one instance to miss service discovery update | Per-instance metrics flag stale version/endpoint and alert |
| Unacknowledged messages | Drop broker connection after publish or consume | Messages retry/reconcile safely without loss or duplicate effects |
| Partial dependency recovery | Endpoint alive yet unready for writes or missing replicas | Functional probes detect unreadiness; client withholds full traffic |

Each scenario requires safe stop conditions, target scope, maximum duration, and fault-clearing steps. Execute in controlled test environments, particularly for faults affecting data or shared resources.

## 11. Measuring Recovery Time on Both Sides

Do not record only when the dependency reports healthy. Capture key timestamps:

- `t_failure`: when fault injection begins.
- `t_detected`: when the client detects the failure.
- `t_dependency_ready`: when the dependency attains readiness for required capabilities.
- `t_client_reconnect`: when the client establishes a valid new connection.
- `t_first_success`: when the first post-outage business request succeeds.
- `t_service_recovered`: when SLIs and related flows return to service criteria.

From these milestones, compute:

- Client detection time = `t_detected - t_failure`.
- Dependency recovery time = `t_dependency_ready - t_failure`.
- Reconnect lag after dependency ready = `t_client_reconnect - t_dependency_ready`.
- Time to first success after dependency ready = `t_first_success - t_dependency_ready`.
- Service recovery time = `t_service_recovered - t_failure`.

The gap `t_client_reconnect - t_dependency_ready` exposes how slowly the client detects recovery or refreshes connections. The interval from dependency ready to service recovered also captures backlogs, retries, reconciliation, and related work. Timestamps must rely on synchronized clocks and consistent formats; within a single process, measure durations using a monotonic clock.

For SLIs/SLOs, measure timely user-facing success rate, timeout counts, p95/p99 latency, and time until the service returns within threshold. Several initial requests may fail while stale connections are evicted; compare counts and impact against predefined criteria.

## 12. Observability and Diagnosis

To pinpoint which layer is stuck, collect signals per instance and per dependency:

- Dependency readiness state and transition timestamps.
- Counts of active, idle, stale, validation-failed, create-failed connections, and pool waiters.
- DNS lookup results, current endpoint/IP, and cache age if observable.
- TCP connect, TLS handshake, authentication, and protocol errors.
- Circuit breaker state, transition timestamps, probe results, and blocked request counts.
- Retry/reconnect attempts, backoff durations, new connections per second, and last error.
- Request successes/errors/timeouts, latency, and queue backlogs.
- Count of undetermined transactions/messages, redeliveries, and reconciliation results.

Logs should correlate by service, instance, dependency, connection generation, or request/operation ID. Metrics must use bounded-cardinality labels; avoid high-cardinality labels like connection IDs or request IDs. Traces aid in investigating request paths yet sampled traces should not act as complete counters.

A dashboard showing only dependency health misses broken client pools. Include the caller's perspective and test real requests through the exact client libraries, credentials, and endpoints the application uses.

## 13. Example: Database Recovers While Pool Keeps Dead Sockets

Suppose an API uses a 40-connection pool to a database. During a network incident, the database loses connectivity for two minutes and then recovers. Database readiness turns healthy, yet the application continues reporting timeouts.

Investigation shows the pool retained sockets opened before the outage. Those sockets are detected as broken only when requests check them out. Some requests retry on the same connection; the pool fails to evict connections on protocol errors. Consequently, even though the database accepts new connections, application requests keep failing.

Fixes may include validating connections on checkout per policy, evicting connections on appropriate network errors, capping connection max-lifetime, and recreating connections with backoff. Afterward, tests must keep the application running through the outage, restore the database, and verify:

1. Broken connections are flagged and evicted from the pool.
2. The pool creates fresh connections to the current endpoint.
3. New connection rates stay bounded without causing a storm.
4. New requests succeed within target timeframes.
5. Transactions with undetermined outcomes are queried/reconciled.
6. Connection counts, pool waits, and latencies return to normal ranges.

Simply restarting the API after the database heals may pass tests because the fresh pool holds no stale sockets. That outcome fails to validate self-healing in a running application.

## 14. Common Design and Testing Mistakes

- Treating dependency readiness as proof that every client has reconnected.
- Testing only TCP connect while ignoring TLS, authentication, and protocol operations.
- Failing to evict stale sockets from pools after network resets.
- Setting low DNS TTLs while clients or pools pin old IPs/connections.
- Keeping circuit breakers OPEN too long or closing them too early before the dependency has capacity.
- Letting all instances reconnect simultaneously, overwhelming the recovering dependency.
- Retrying infinitely or retrying configuration, credential, and permission errors.
- Restarting applications during tests, inadvertently clearing broken client state under test.
- Failing to measure time from dependency ready to first successful request.
- Skipping reconciliation of sent-but-unacknowledged transactions/messages.
- Checking only one instance while sibling instances remain disconnected.
- Declaring recovery when a lightweight probe passes while business workflows still fail.

## 15. Client Reconnect Verification Checklist

- [ ] Dependency readiness is verified for the exact capabilities required.
- [ ] Clients detect broken sockets/sessions and evict invalid connections.
- [ ] Connection pools recreate connections within bounds without blocking waiters indefinitely.
- [ ] DNS/service discovery refreshes when endpoints change.
- [ ] TLS, credentials, and protocol handshakes work with current configuration.
- [ ] Circuit breakers transition OPEN → HALF-OPEN → CLOSED based on probe outcomes.
- [ ] Retries/reconnects enforce limits, backoff, jitter, and concurrency control.
- [ ] Every instance connects to the current endpoint.
- [ ] End-to-end requests succeed and SLIs return within thresholds on target time.
- [ ] Transactions, messages, and undetermined outage operations are reconciled.
- [ ] No reconnect storms, pool exhaustion, or uncontrolled backlog growth occur.
- [ ] Evidence captures dependency ready, client reconnect, and service recovered milestones.

Dependency recovery is only one milestone in overall recovery. Applications must also detect the new state, purge stale connections, refresh endpoints and authentication, reopen traffic controllably, and process interrupted work. By testing the entire path from dependency readiness to client reconnection and business outcomes, teams can accurately measure recovery lag and prove the service is genuinely operational again.
