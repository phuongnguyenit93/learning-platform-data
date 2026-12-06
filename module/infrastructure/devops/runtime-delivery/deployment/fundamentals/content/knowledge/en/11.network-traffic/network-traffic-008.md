# Timeouts, Retries, and the Risk of Duplicate Requests During Version Transitions

During a rolling or canary deployment, old and new versions often serve traffic concurrently for a window of time. Clients, API gateways, load balancers, and services may enforce timeouts or retries independently. If a backend finishes an operation yet the response is lost on the return path, an upstream layer may retry the request against another instance. When that instance treats the retry as a brand-new operation, the system can create duplicate orders, double-charge payments, or emit the same event multiple times.

The core issue is that **a timeout only tells the caller it did not receive a result in time; it does not prove the operation on the receiving side never happened**. During version transitions, this risk increases because instances running different versions receive retries while potentially using different configs, schemas, or handlers.

A safe deployment process clearly defines per-layer timeouts, retry policies, idempotency contracts, and cross-version compatibility. Teams must also test scenarios where responses drop after side effects commit, and reconcile data after rollouts.

## 1. Network Timeouts Do Not Determine Business Outcomes

A request crosses multiple components before reaching the application:

```text
Client
  -> DNS / TCP / TLS
  -> CDN or API Gateway
  -> Load Balancer / Ingress
  -> Service instance
  -> Database / Broker / External API
```

Each component can set its own timeout. A client might stop waiting before the gateway times out; the gateway might close the connection while the backend keeps running; the backend might wait on the database longer than the request's remaining budget.

Distinguish between timeout types:

- **Connection timeout:** failed to establish a connection to the target in time. If no request body was sent and the request never reached the app, execution is unlikely, though timing details still matter.
- **TLS handshake timeout:** failed to finish TLS negotiation. Application logic normally has not run, though handshake failures must be distinguished from post-connection errors.
- **Request/write timeout:** failed to send the full request or body upstream. Partial data may have arrived; do not assume every write timeout is safe to retry.
- **Response/read timeout:** the request may have reached the backend and executed, yet the caller did not receive the response before its timer expired.
- **Idle timeout:** no data flowed across the connection for a set period. On streams or long-lived connections, this can trigger even while the app is still working.
- **Overall deadline:** total end-to-end time limit for the entire journey, including dependency calls and retries.

Network timeouts and business state are separate facts. For instance, a gateway returns `504 Gateway Timeout` because the backend failed to reply on time. The backend may have already committed a transaction right before the gateway closed the socket. If the client retries a payment `POST`, the charge can execute a second time.

Therefore, on a timeout, systems should treat the outcome as **unknown** unless proof exists that the operation failed or never started. Clients need a way to query the outcome or re-send the same intent with a stable idempotency identifier.

## 2. Retries Can Trigger at Multiple Layers

Retries often live inside client SDKs, applications, API gateways, service meshes, load balancers, or message consumers. Each layer has its own rationale for retrying, yet without coordination, total execution attempts multiply rapidly.

For example, suppose the client retries 3 times, the gateway retries 2 times per request, and the service retries a dependency 3 times. In the worst case, a single original request triggers far more downstream calls than expected. Without shared deadlines and retry budgets, layers generate heavy traffic surges right when dependencies are degrading.

Common retry layers:

- **Client retry:** user app or SDK resends a request on errors treated as transient.
- **Gateway/proxy retry:** gateway or service mesh routes the request to another upstream on connection failure or specific status codes.
- **Application retry:** a service retries calls to a database, broker, or external API.
- **Queue redelivery:** a broker redelivers a message when a consumer fails to acknowledge in time or disconnects.

Network-layer retries can occur without the application realizing it. A `POST` can reach a backend, complete, and commit, only for the response to drop before reaching the proxy. The proxy retries the `POST` to a different instance. If both instances lack shared deduplication, both apply the side effect.

Map retries per hop:

| Layer | Retry trigger | Risk to control |
|---|---|---|
| Client/SDK | Timeouts, connection resets, or transient errors | User resending an already-completed operation |
| API Gateway | Upstream timeouts, `502`/`503`, or connection failures | Backend may have executed the previous attempt |
| Service mesh | Upstream connection errors or matching retry rules | Amplified call volume and duplicate side effects |
| Application | Dependency timeouts or transient errors | Nested retries and breached deadlines |
| Message broker | Consumer unacked or lease expired | Message redelivered after side effects committed |

Never turn on a blanket retry policy for all requests. Know the method, operation semantics, deduplication capability, and specific failure conditions.

## 3. Classifying Errors Before Retrying

Not every error is fixed by resending. Retry rules should reflect the error class and certainty around whether execution occurred.

| Scenario | Typical suitable action | Caveats |
|---|---|---|
| Transient DNS lookup failure | Bounded retry | Check resolver and deadline |
| TCP connection failed to establish | Retry to eligible endpoint | Confirm request was never transmitted |
| Connection reset after sending request | Outcome may be unknown | Safe to retry only if idempotent |
| HTTP `429 Too Many Requests` | Honor `Retry-After` and back off | Do not exceed rate limits |
| HTTP `502 Bad Gateway` | May retry per policy | Upstream may already have received the request |
| HTTP `503 Service Unavailable` | Bounded retry | Avoid retry storms when all backends are overloaded |
| HTTP `504 Gateway Timeout` | Upstream outcome is unknown | Backend may already have committed |
| HTTP `400`/`401`/`403` | Generally do not auto-retry | Request or permissions must be fixed |
| HTTP `409 Conflict` | Handle per business semantics | May require reading current state |
| HTTP `500 Internal Server Error` | Do not automatically treat as safe | Error may occur after side effects committed |

An HTTP status code only reports what one layer returned—not necessarily what downstream layers did. For example, a `502` can arise when a proxy receives a malformed response from an upstream that has already written data.

For non-idempotent requests, require at least one of these before retrying: proof the request never reached execution, server-side idempotency key support, or a status lookup API to check the outcome before resending.

## 4. HTTP Methods and Operation Semantics

HTTP defines certain methods as idempotent, yet that does not mean every API using those methods implements idempotency properly.

- **`GET`, `HEAD`:** designed for reads without business mutations. If a system attaches side effects to `GET`, retries cause unintended behavior.
- **`PUT`:** typically replaces or sets resource state idempotently; repeating the same `PUT` should leave the same final state.
- **`DELETE`:** generally idempotent on resource state, even if responses differ between the first and subsequent calls.
- **`POST`:** usually creates resources or triggers actions; not inherently idempotent.
- **`PATCH`:** semantics depend on the patch operation. Setting a field to a constant is idempotent; incrementing a counter by one is not.

For example, `PUT /accounts/42/status` setting status to `suspended` can be retried without creating extra transitions. By contrast, `POST /payments` can create a new transaction on every call.

Do not decide retry rules from HTTP method alone. Examine the API contract and real side effects. A `POST` API can support idempotency keys, while a flawed `PUT` handler can still emit duplicate events.

## 5. Idempotency Keys Prevent Duplicating the Same Intent

An idempotency key is a client-generated identifier tied to a single business intent. Every retry of that intent must reuse the exact same key.

Example:

~~~http
POST /payments
Idempotency-Key: pay-intent-7f92d1
Content-Type: application/json

{
  "orderId": "order-1042",
  "amount": 125000,
  "currency": "VND"
}
~~~

The server stores the key alongside a request fingerprint and processing state. When a request arrives with an existing key:

- If the payload matches and execution finished, return the stored result.
- If execution is still in flight, return an in-progress status or direct the client to poll.
- If the key is reused with a different payload, reject per the API contract.
- If execution failed prior to creating side effects, reprocess according to policy.

Idempotency keys must satisfy several requirements:

1. **Stable across retries:** clients must not generate a new key on every timeout.
2. **Clear scoping:** scope keys by tenant, account, or operation type to prevent cross-client collisions.
3. **Durable storage:** key records and outcomes cannot live solely in one instance's memory.
4. **Atomic recording:** claiming a key and starting execution must be coordinated so two instances cannot concurrently treat it as two fresh requests.
5. **Payload validation:** reusing a key with a differing payload must be detected.
6. **Appropriate retention:** records must not expire before legitimate client or system retries stop.
7. **Data protection:** avoid storing or logging sensitive payloads beyond what is necessary.

Example storage table:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    response_code   INTEGER,
    response_body   TEXT,
    created_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
~~~

This structure is illustrative. How responses, states, and expirations are persisted should fit your application's data policy. A unique constraint on the scoped key prevents two instances from inserting new records for the same key; application logic must still manage transactions and in-flight state properly.

## 6. What Changes When Old and New Versions Serve Traffic Together?

During a rolling deployment or canary, two versions serve the same API simultaneously. A retry may hit an old instance first and a new instance on the next attempt.

If both versions implement idempotency differently, duplication risk rises. For example:

- The old version stores idempotency keys in local memory.
- The new version stores keys in a shared database.
- The first attempt hits the old version and commits the side effect.
- The response drops; the retry routes to the new version.
- The new version does not see the old version's local key and executes the side effect a second time.

Even when both versions share a database, differing schemas or request-normalization rules can make the same key appear as two distinct requests.

During version overlap, ensure:

- Versions use the same namespace and idempotency key resolution rules.
- Key records live in storage accessible to all participating instances.
- Unique constraints or atomic claims apply uniformly.
- Request fingerprinting rules do not change unexpectedly.
- Stored state and outcomes suffice for the other version to answer retries.
- Record TTL covers the rollout window and client retry horizon.
- Old versions are not removed before valid in-flight requests and retries expire or finish.

Never rely on sticky sessions for idempotency. Sticky sessions break when instances restart, clients reconnect, or load balancers rebalance traffic. Idempotency must work across instances and across versions.

## 7. Preserving API and Data Compatibility During Version Transitions

Two versions serving concurrently must understand shared API contracts and idempotency state.

Breaking incompatibilities can occur if the new version:

- Renames fields or changes request data types.
- Changes normalization of amounts, timestamps, or identifiers.
- Changes the request hashing algorithm.
- Alters stored processing states or response formats.
- Changes idempotency storage locations or uniqueness scopes.
- Drops columns or tables the old version still reads/writes.
- Changes retry semantics or completion criteria for keys.

Use an expand-and-contract strategy for shared schemas:

1. **Expand:** add new columns or tables while keeping old versions compatible.
2. **Controlled dual-read/dual-write:** when migrating formats, define the authoritative source and synchronization rules during transition.
3. **Deploy compatible version:** ensure the new version understands both old and new records throughout the rollout window.
4. **Verify:** confirm all instances run the new logic and legacy records remain readable.
5. **Contract:** drop legacy structures only after no instances or retries depend on them.

Do not change request-fingerprint algorithms across versions while legacy records remain active unless explicit compatibility and migration exist. One option is storing the hash algorithm version with the record so newer instances compare payloads using the rule that created the record.

## 8. Retry Budgets, Backoff, and Preventing Traffic Amplification

When a backend slows down, retries increase request volume right as capacity falls—triggering a retry storm.

A retry policy should define:

- Maximum attempt count.
- Total retry duration bounded by the request deadline.
- Eligible error types for retrying.
- Increasing backoff between attempts.
- Jitter so clients do not retry in lockstep.
- Retry budgets per service or dependency.
- Concurrency limits and circuit breakers when dependencies degrade.
- Respecting `Retry-After` headers on `429` or `503` responses where present.

Example backoff with jitter:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

This illustrates full jitter; tune parameters for your system's latency and load profile. Stop retrying whenever remaining deadline time cannot support a meaningful attempt.

Avoid independent retries at every layer. If client, gateway, and service all retry, calculate the total amplified call count. Generally, designate one layer to own retries per operation class while other layers propagate errors and deadlines cleanly.

## 9. Coordinating Timeouts with Routing and Connection Draining

When replacing a version, load balancers must stop sending new requests to old instances, while existing connections may stay active. HTTP keep-alive, HTTP/2 multiplexing, WebSockets, and streaming make draining harder.

A safe sequence:

1. Old instance sets readiness to false.
2. Orchestrator or load balancer updates the backend pool.
3. Proxies stop routing new requests to the old instance once updates propagate.
4. Old instance completes in-flight requests within bounds.
5. Timed-out requests are handled by clients under the retry/idempotency contract.
6. Old instance closes listeners and exits.

During propagation, proxies may still send a few requests to the old instance; apps must tolerate this overlap window. If the old instance stops accepting work and the client retries over a fresh connection, the retry can hit the new version—requiring a shared idempotency store.

Timeouts to align:

- Client deadline.
- Gateway upstream timeout.
- Load balancer idle/response timeout.
- Application request timeout.
- Dependency timeout.
- Graceful shutdown/drain timeout.
- Retry budget and idempotency record retention.

Never set gateway timeouts arbitrarily shorter than downstream timeouts. If the gateway times out before the backend finishes, callers may retry while the backend is still executing. Propagate deadlines or cancellation signals properly while still safeguarding against committed side effects.

## 10. Testing Timeouts and Retries During Rollouts

Testing must reproduce the hardest scenario: the backend commits a side effect, the response drops, and the retry hits a different version.

A test scenario:

1. Generate a test business intent with a fixed idempotency key.
2. Send the request to the old version in staging.
3. Allow the backend to commit the transaction and record the result.
4. Intentionally drop the response or sever the connection before client receipt.
5. Resend the same request and key through the gateway.
6. Route the retry to the new version.
7. Verify the new version reads the idempotency record and returns the prior response.
8. Reconcile the database, payment sandbox, or event store to prove only one side effect occurred.
9. Repeat in reverse: first request to the new version, retry to the old version.
10. Send two concurrent requests with the same key to verify atomic claims and unique constraints.

Test matrix coverage:

| Scenario | First attempt version | Retry version | Expected outcome |
|---|---|---|---|
| Response lost after commit | Old | New | Returns same result, one side effect |
| Response lost after commit | New | Old | Returns same result, one side effect |
| Two concurrent requests, same key | Old and new | Simultaneous | Only one operation claims and executes |
| Retry before first attempt completes | Old | New | Returns processing state or waits per policy |
| Same key, different payload | Old | New | Rejects conflict, no new side effect |
| Retry near record TTL expiry | Old | New | Behaves per key retention policy |
| Old instance removed from pool | Old | New | Retry succeeds despite route/connection shift |
| Gateway retry after `504` | Old | New or another instance | No duplicate execution |

Inspect actual execution counts in databases and external systems. Counting `200` responses does not prove side effects ran only once.

## 11. Observing Retries and Detecting Duplicates in Production

During rollouts, monitor metrics by version, instance, and route. Useful metrics:

- Request and retry counts across clients, gateways, and upstreams.
- Rates of timeouts, connection resets, `502`, `503`, and `504`.
- Frequency of repeated idempotency keys.
- Key payload conflict counts.
- Operations returning in-progress status.
- Detected duplicate events or messages.
- Duplicate transaction rates by business identifier.
- Latencies of initial attempts vs. retries.
- Old/new request splits during rollout windows.

Logs and traces should include correlation IDs, protected or non-sensitive idempotency tokens, application version, upstream attempt numbers, and transaction outcomes. Never log access tokens, payment credentials, or sensitive payloads.

A time-series dashboard reveals retry spikes immediately upon canary start—or errors appearing solely when retries cross between old and new versions. Service-wide aggregates can mask a single version generating duplicates.

## 12. Incident Response When Retries Cause Duplicate Side Effects

Upon spotting signs of duplication, contain impact first, then investigate root causes.

1. Pause rollout expansion or reduce traffic to the new candidate.
2. Disable the faulty path using feature flags or route controls if available.
3. Preserve logs, traces, deployment records, and reconciliation data.
4. Identify idempotency keys, request IDs, versions, and execution order.
5. Inspect transactions, events, messages, and external provider states.
6. Classify duplicate side effects: internal data, payments, emails, webhooks, or messages.
7. Perform deduplication, refunds, or compensating actions via controlled business procedures.
8. Resume rollout only after proving the root cause is fixed and cross-version tests pass.

Never delete duplicate records directly before understanding links across transactions, ledgers, events, and external systems. For payments, reconcile provider transaction IDs before refunding. For messages, check whether downstream consumers already acted. For emails or webhooks, recall may be impossible; log and follow notification procedures.

Rolling back binaries does not undo committed side effects. If the bug lies in the idempotency store or schema, reverting code can worsen failures. Keep data structures compatible and choose remediation based on actual state.

## 13. Timeout and Retry Checklist for Version Transitions

Before and during rollout, verify:

- [ ] Timeouts and retries are mapped across client, gateway, load balancer, service, and broker.
- [ ] Timeouts are treated as potentially unknown outcomes once requests can reach backends.
- [ ] Side-effecting requests support idempotency keys or equivalent state-lookup mechanisms.
- [ ] Keys stay stable across retries and are shared across relevant instances, versions, and regions.
- [ ] Key recording, request fingerprinting, and status updates are atomic.
- [ ] Old and new versions share compatible idempotency schemas and algorithms during overlap.
- [ ] Idempotency record TTL covers retry and rollout windows.
- [ ] Retries apply only to eligible errors with backoff, jitter, budgets, and deadlines.
- [ ] No nested retries multiply call counts beyond expectations.
- [ ] Load balancer, connection draining, and application timeouts are coordinated.
- [ ] Lost responses post-commit, cross-version retries, and concurrent duplicate keys have been tested.
- [ ] Side-effect counts are reconciled in databases and external systems.
- [ ] Dashboards break out timeouts, retries, duplicates, and versions.
- [ ] Rollout stop conditions and duplicate-remediation playbooks are defined.

Timeouts, retries, and version transitions jointly shape how requests execute. When a response drops, a request may already have produced side effects even though the client or gateway observes only a timeout. While old and new versions serve concurrently, idempotency must be shared and cross-version compatible; retries must be bounded by deadlines and budgets; and outcomes must be verified via data reconciliation. These practices preserve transactional correctness as traffic gradually shifts to new versions.
