# Testing In-Flight Requests, User Sessions, and Long-Lived Connections During Version Changes

When switching application versions, the traffic router may have already shifted new requests to the new release while older requests are still executing on instances of the previous version. Multi-minute requests, incomplete uploads/downloads, pending transactions, WebSockets, or gRPC streams can keep connections open long after cutover. Terminating instances too early can drop user sessions, sever requests mid-flight, trigger duplicate message processing, or commit side effects without returning results to clients.

This lesson belongs to the **Strategy Testing** chapter of DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. Learners test in-flight requests, session continuity, and long-lived connections during version transitions; design readiness/draining/graceful shutdown; coordinate load balancers, proxies, and applications; verify retries/idempotency; and execute cutover/rollback without losing business state.

## 1. Why Must In-Flight Requests Be Tested During Deployments?

A deployment does more than redirect where new requests land. It also affects already-established requests and connections:

- HTTP requests waiting on databases or downstream APIs.
- Large uploads/downloads actively transferring data.
- Order-creation, payment, or state-update requests mid-transaction.
- Long polling waiting for events.
- HTTP/2 or gRPC connections multiplexing multiple streams.
- WebSockets maintaining bidirectional interactive sessions.
- Long-lived client or service-to-service TCP connections.
- Sessions stored in the memory of old instances.
- Workers processing jobs prior to writing checkpoints or acknowledgements.

If an instance stops immediately when the router switches backends, in-flight requests suffer connection resets, timeouts, or truncated responses. Clients may retry; if the server already committed a side effect before the response reached the client, retries can produce duplicate transactions.

A safe deployment strategy must separate **stopping new requests** from **finishing already-accepted requests**. These happen at different times and require separate testing.

## 2. Distinguishing Requests, Sessions, and Connections

Three commonly confused concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| Request | A single operation or unit of work sent to a service | `POST /orders` |
| Session | User interaction state spanning multiple requests | Shopping cart, login, active multi-step workflow |
| Connection | Communication channel between client and server | TCP, TLS, HTTP keep-alive, WebSocket |

One session can span multiple connections. One HTTP/2 connection can carry many concurrent requests/streams. One request can outlive the cutover window. Consequently, switching traffic for new connections alone does not guarantee old sessions and in-flight requests are handled safely.

### States to Observe

- **New:** incoming requests/connections being accepted.
- **Active:** requests currently processing or active connections.
- **Draining:** instance refuses new work while finishing current work.
- **Idle:** connection open with no active requests running.
- **Completed:** request finished and outcome recorded.
- **Cancelled/Timed out:** request aborted or exceeded deadline.
- **Terminated:** process/connection closed.

A server may hold many Idle connections with few Active requests; or few connections each carrying dozens of active streams. Measure both connection counts and active requests/streams.

## 3. Cutover Lifecycle and In-Flight Requests

A controlled version transition sequence:

~~~text
                 Production traffic
                        |
                        v
                 Traffic router
                        |
                        v
                 Instance version A
                        |
                  Active requests
                        |
             Begin deployment/cutover
                        |
                        v
                Mark A as Draining
                        |
            +-----------+-----------+
            |                       |
            v                       v
      Stop new requests       Finish in-flight
            |                       |
            |                 +-----+-----+
            |                 |           |
            |                 v           v
            |              Complete   Deadline reached
            |                 |           |
            +-----------------+-----------+
                              |
                              v
                     Terminate version A
                              |
                              v
                     Version B serves traffic
~~~

In practice, some steps run concurrently. For example, version B may already be Ready and serving new requests while version A drains older requests. What matters is that version A is not terminated before draining completes or its defined deadline expires.

### Questions to Answer

1. Exactly when does the router stop sending new requests to old instances?
2. How does an old instance receive the drain signal?
3. When does readiness/health status change?
4. Are existing connections kept, gracefully closed, or reset?
5. What is the maximum allowed deadline for in-flight requests?
6. When the grace period expires, how are unfinished requests handled?
7. Do clients retry, and are retries idempotent?
8. Can new instances continue existing sessions seamlessly?
9. Could any side effect commit without the response reaching the client?

## 4. Graceful Shutdown: Stop Taking New Work and Finish Current Work

Graceful shutdown is the application process of actively stepping out of traffic, letting in-flight requests/jobs finish within a bounded window, and then closing resources.

A typical sequence:

1. Transition internal state from Serving to Draining.
2. Mark readiness failed so routers stop selecting the instance.
3. Wait for endpoint/backend health changes to propagate to routers.
4. Stop accepting new connections or reject new requests per contract.
5. Send graceful-close signals for protocols that support them.
6. Wait for active requests/streams/jobs to finish.
7. Commit/roll back transactions and persist business state.
8. Close connection pools, listeners, clients, and background workers.
9. Exit the process before the termination deadline.

Not all applications expose identical hooks. Servers must implement drain state and shutdown handlers suited to their runtime/language.

### Readiness Must Reflect Ability to Accept New Requests

Once draining starts, readiness should flip to NotReady so Pods/instances are removed from routing for new requests. Readiness must not keep returning success merely because the process is still alive.

However, EndpointSlice or load-balancer health updates have propagation lag. Applications should also refuse new work once in Draining state, and routers must enforce appropriate connection draining.

### Do Not Use Liveness for Draining

Liveness detects wedged processes needing restart. Failing liveness during draining can cause kubelet to restart the process before in-flight requests finish. Use readiness/serving state for draining; leave liveness checking whether the process remains recoverable.

## 5. Kubernetes: preStop, SIGTERM, and terminationGracePeriodSeconds

When Kubernetes terminates a Pod, the container runtime sends a stop signal—typically `SIGTERM` on Linux—followed by `SIGKILL` if the process has not exited before the grace period expires. `terminationGracePeriodSeconds` sets the grace budget for Pod termination.

The `preStop` lifecycle hook executes during termination, and its execution time counts inside `terminationGracePeriodSeconds`. Therefore, do not add `preStop` duration on top of the grace period when budgeting.

### Configuration Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/checkout-api:v5
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: 8080
~~~

This example assumes the application exposes `/drain` to transition state to Draining. Verify this hook does not simply return HTTP 200 and exit immediately; it must trigger genuine draining logic. The application must also handle `SIGTERM`, as not every termination path triggers hooks identically.

### Calculating the Shutdown Budget

Suppose:

- `preStop`/drain trigger takes up to 5 seconds.
- Router propagation to stop sending new requests takes ~10 seconds.
- Longest permitted request finishes within 60 seconds.
- Connection/resource cleanup takes 5 seconds.

Reference budget:

\[
T_{grace} \geq 5 + 10 + 60 + 5 = 80 \text{ seconds}
\]

Setting 90 seconds provides safety margin. Measure exact timings in realistic environments. If requests have no maximum deadline, no finite grace period can guarantee every request finishes.

### Notes on Pod Termination

- Pod is marked Terminating; endpoints/routing update according to Kubernetes and controller behavior.
- EndpointSlices expose conditions showing terminating and readiness states; routing systems must honor them.
- Kubelet runs lifecycle hooks and sends container termination signals.
- Once the grace period expires, processes may receive `SIGKILL` with no chance for cleanup.
- Sudden node loss or force deletion skips graceful shutdown entirely.

Thus, graceful shutdown must pair with request timeouts, idempotency, durable state, and safe retries.

## 6. Load Balancers and Connection Draining

When deregistering a VM/target or switching backend pools, load balancers can stop sending new connections to old instances while keeping existing connections open for a drain delay.

Common mechanisms:

- Deregistration delay or connection draining timeout.
- Health checks marking targets draining/unhealthy.
- Proxies ceasing to select the backend for new requests.
- HTTP keep-alive timeouts.
- Reverse proxy graceful reloads.
- Target group/backend pool updates.

Draining durations must align with request timeouts and protocols. If a load balancer closes connections after 30 seconds while uploads can take 2 minutes, uploads risk mid-transfer termination.

### End-to-End Timeout Budget

Align all related timeouts:

| Timeout | Purpose |
| --- | --- |
| Client timeout | Time the client waits for a response |
| Edge/LB idle timeout | Time the load balancer waits for activity on a connection |
| Proxy upstream timeout | Time the proxy waits on the backend |
| Application request deadline | Time the app permits for processing a request |
| Dependency timeout | Time allocated to downstream DB/API calls |
| Drain timeout | Time existing connections/requests are retained |
| Process shutdown grace | Time allotted for the process to exit |

Timeouts must be nested consistently. Typically, internal processing deadlines must be shorter than caller deadlines so the app can return controlled errors. Drain deadlines must accommodate the longest supported request class and runtime grace period.

Do not set all timeouts equal. If downstream timeout equals client timeout, the app has no margin left to return a response or persist state after a dependency fails.

## 7. HTTP Keep-Alive and HTTP/1.1

HTTP keep-alive reuses a single TCP connection across sequential requests. During a deployment, already-open connections to an old instance may continue receiving requests even after the router stops sending new connections there.

Check:

- Does the server reject or stop accepting new requests on draining connections?
- Does keep-alive timeout bound connection lifetime?
- Do clients retry requests when a connection closes?
- Do proxies close idle connections upon backend deregistration?
- Do in-flight requests finish before connection closure?

A server can send `Connection: close` on the final response to instruct clients not to reuse that connection. Never sever the connection before the active response completes.

### Testing Keep-Alive

1. Open a client holding a persistent connection and sending periodic requests.
2. Start draining the old instance.
3. Confirm new requests route to the new version.
4. Confirm in-flight requests on the old version finish.
5. Confirm the old connection closes per policy.
6. Verify client reconnection does not repeat side effects.

## 8. HTTP/2 and gRPC: Multiplexed Streams per Connection

HTTP/2 multiplexes many streams over one TCP connection. Counting connections does not tell you how many requests are in flight. gRPC typically runs over HTTP/2 and maintains long-lived channels.

When draining:

- Accept no new streams on old connections.
- Allow active streams to finish within the grace window.
- Send protocol signals prompting clients to open new connections.
- Preserve metadata/trailers/statuses of active RPCs.
- Handle deadline and cancellation propagation.

### HTTP/2 GOAWAY

Servers send a `GOAWAY` frame announcing no further streams will be accepted on that connection. Clients open new connections to active backends. Already-accepted streams continue processing per protocol semantics and execution state.

`GOAWAY` alone does not guarantee side-effecting requests won't be retried. If a client cannot tell how far the server processed an aborted stream, retries still require idempotency.

### gRPC Graceful Shutdown

gRPC servers typically expose a graceful stop/shutdown API per runtime. The goal is rejecting new RPCs while letting active RPCs finish within limits. When the grace deadline expires, servers force-stop and cancel remaining RPCs.

Test all RPC types:

- Short unary RPCs.
- Long-running unary RPCs.
- Client-streaming.
- Server-streaming.
- Bidirectional streaming.
- Deadlines/cancellations.
- Reconnect and name resolution after cutover.

Never assume every gRPC client reconnects in a business-safe way. Inspect retry policies, wait-for-ready flags, backoff, and idempotency for every RPC.

## 9. WebSockets and Long-Lived Bidirectional Connections

WebSockets maintain persistent bidirectional connections after the HTTP upgrade handshake. During version switches, a WebSocket can remain open for hours and will not automatically migrate backends when load-balancer targets change.

Options:

- Let existing connections stay open until user disconnect within a drain/rollback window.
- Actively send a maintenance notice asking clients to reconnect.
- Close connections via a close frame with an appropriate status code and reason.
- Use reconnect tokens/cursors so clients resume from their last received position.
- Store session/subscription state outside the process.

### Reconnecting Without Losing Events

If a server emits an event right before disconnect without client acknowledgement, the client may not know what was processed. Use sequence numbers, cursors, or acknowledgements so clients resume deterministically.

Example:

~~~json
{
  "type": "notification",
  "event_id": "evt-1008",
  "sequence": 8042,
  "payload": {
    "message": "Order status changed"
  }
}
~~~

Clients persist the last processed cursor and deduplicate by `event_id`/`sequence`. Upon reconnecting to the new version, the server replays events after the cursor per retention policy.

### Verifying WebSocket Sessions

- New handshakes route to the new backend after cutover.
- Old connections receive drain notices on schedule.
- Close frames are sent and handled properly by clients.
- Clients reconnect with valid tokens/cursors.
- No duplicate notifications or sequence gaps occur.
- Auth/session keys remain compatible across both versions.

## 10. TCP, SSH Tunnels, and Custom Protocols

Some systems use long-lived TCP connections for database proxies, game servers, message gateways, file transfers, or custom protocols. Load balancers may operate solely at the connection layer without understanding request semantics.

When draining TCP:

- Stop accepting new connections on old backends.
- Let existing connections finish if the protocol allows.
- Implement heartbeats and timeouts for clients.
- Provide reconnect/redirect signals or retry endpoints.
- Use sequences/acks to track delivered data.
- Support resume offsets for file transfers or streams if needed.

For protocols lacking graceful close or resume, forced termination drops sessions. Design client reconnection and application-level recovery before choosing rapid cutovers.

## 11. Cross-Version Session Continuity

Session continuity is the ability for users to continue workflows seamlessly after requests route to a new version or backend.

Common risks:

- Sessions stored in local memory of old instances.
- Cookies encoded in a format the new version cannot parse.
- Tokens signed with rotated or revoked keys.
- Session serialization changes between v1 and v2.
- Sticky sessions pinning users to draining backends.
- Local caches cold on the new version.
- Multi-step user workflows holding state only in process memory.

### Externalizing Session State

For services requiring seamless backend migration, store sessions in shared stores like Redis/databases or use signed stateless tokens. Weigh latency, availability, consistency, encryption, and TTLs.

Never store sensitive plaintext data inside unencrypted tokens. Signed tokens guarantee integrity, not confidentiality.

### Session Schema Compatibility

When session objects evolve:

1. Define a schema version.
2. Ensure new versions read old formats throughout the rollback window.
3. Write new formats using compatible strategies or controlled migrations.
4. Keep old fields until no active sessions rely on them.
5. Provide fallbacks/expiration for un-migratable sessions.

Example:

~~~json
{
  "session_id": "sess-42",
  "schema_version": 2,
  "user_ref": "user-123",
  "cart": {
    "items": []
  },
  "updated_at": "2026-11-30T15:00:00Z"
}
~~~

Application code must inspect `schema_version` and parse accordingly. Never rely on field ordering or assume sessions were always written by the newest code.

## 12. Sticky Sessions: Helpful or Harmful?

Sticky sessions (affinity) attempt to route subsequent requests from the same client to the same backend, typically via cookies or source IP.

Helpful when:

- Legacy applications hold local state that cannot yet be externalized.
- Short-lived connections or workflows benefit from locality.
- Affinity is explicitly designed and tested.

Problematic when:

- An old backend begins draining yet sticky clients keep routing to it.
- Affinity cookies are not updated after cutover.
- A backend degrades while sticky sessions trap traffic there.
- Blue and Green use incompatible session formats.
- Uneven distribution overloads specific instances.

Sticky sessions do not replace shared session state. If affinity must be preserved during a drain window, enforce time limits, expiration, and fallback when old backends become unhealthy.

## 13. Uploads, Downloads, and Long-Running Requests

Long requests include large file uploads, report exports, video streaming, bulk imports, and complex queries.

### Uploads

Risks:

- Clients finish sending partial bodies when the backend terminates.
- Proxy buffering holds request bodies while backends switch mid-flight.
- Retrying entire uploads duplicates objects or wastes bandwidth.
- Temporary files are written without finalization.

Controls:

- Enforce upload deadlines and size caps.
- Support resumable uploads with offsets/chunk IDs.
- Write directly to object storage with stable keys and a finalize step.
- Use idempotency keys for resource creation.
- Publish objects only after completion and checksum verification.

### Downloads/Exports

Risks:

- Response streams break mid-transfer.
- Export jobs terminate halfway through file generation.
- Client retries spawn duplicate export jobs or snapshots.

Controls:

- Decouple export job execution from file download.
- Store completed artifacts in object storage.
- Issue time-bounded URLs or compatible download tokens.
- Support HTTP Range requests/resume where applicable.
- Avoid tying up HTTP connections indefinitely when async jobs fit better.

### Long-Running Requests

For operations lasting minutes, consider converting to asynchronous jobs:

1. Client submits a job creation request.
2. API persists a job ID and returns `202 Accepted`.
3. Workers execute independently of the HTTP request lifecycle.
4. Client polls or receives notifications upon completion.
5. API deployments never abort durably persisted jobs.

This is usually far more resilient than extending HTTP timeouts indefinitely.

## 14. Retries, Timeouts, and Idempotency on Broken Connections

A connection reset leaves the client uncertain how far the server progressed. For example, the server commits an order and the connection drops before the response arrives; client retries can create a second order.

Principles:

- Use stable idempotency keys for side-effecting operations.
- Persist operation state durably.
- Propagate deadlines end-to-end: client → gateway → service → dependencies.
- Retry only under safe policies with backoff and jitter.
- Never blindly retry non-idempotent POSTs/operations.
- Distinguish pre-receipt timeouts from post-processing timeouts.
- Return an operation ID so clients can query status.

### Idempotency Header Example

~~~http
POST /v1/orders HTTP/1.1
Host: checkout.example.com
Idempotency-Key: order-create-tenant7-req902
Content-Type: application/json
~~~

Servers store the key alongside the outcome or status. When a client retries with the same key, the server returns the stored result or in-progress status rather than executing a new operation.

### Timeout Budgets

Propagate an overall deadline down to dependencies. Example:

| Layer | Example Timeout |
| --- | ---: |
| Client | 15 seconds |
| Gateway | 13 seconds |
| Application deadline | 11 seconds |
| Pricing dependency | 3 seconds |
| Database query | 2 seconds |

These values are illustrative. Actual values depend on SLOs and routes. Combined step times must fit within the caller deadline while leaving margin to return responses and clean up. Long requests need separate policies rather than inflating all API timeouts.

## 15. Testing Requests and Connections by Deployment Strategy

| Strategy | Old Requests/Connections | Sessions | Key Risks |
| --- | --- | --- | --- |
| Recreate | Old instances stop; must drain within grace window or sever requests | Requires shared session store or accepts session loss | Zero-backend gap and simultaneous interruption |
| Rolling Update | Old Pods/instances replaced in batches; in-flight must drain before termination | Sessions must be readable by both old and new versions during overlap | Some requests hit old version while new requests hit new version |
| Blue-Green | Existing connections may stay on Blue after new routes switch to Green | Sessions/tokens/caches must remain compatible across pools | Cutover does not migrate live connections; rollback state may diverge |
| Canary | New connections split across stable/candidate; long-lived connections skew traffic weight | Session cohorts must remain consistent per policy | Candidate receives connection ratio differing from request/stream ratio |

### Recreate

Before stopping the old pool:

- Stop accepting new requests.
- Drain requests and connections within limits.
- Wait for active jobs/transactions or write checkpoints.
- Confirm sessions are persisted durably.
- Configure maintenance responses or client retry behavior for any downtime gap.

If draining cannot complete within maintenance windows, consider moving long workloads to async jobs or choosing another strategy.

### Rolling Update

- Drain each Pod before scaling down replicas.
- Tune `maxUnavailable` and `maxSurge`.
- Ensure new Pods are Ready before terminating old Pods.
- Monitor in-flight requests on Terminating Pods.
- Ensure session schemas and APIs remain compatible across v1/v2.

### Blue-Green

- Route new requests to Green.
- Allow existing connections on Blue to finish or close gracefully.
- Keep Blue alive throughout the rollback window.
- Do not terminate Blue while critical sessions/streams remain active.
- Verify Green and Blue share compatible state.

### Canary

- Distinguish traffic weights at request, connection, or session granularity.
- Do not split one stateful session across two versions if workflows cannot handle it.
- Track long-lived connection cohorts separately.
- Increase request/operation weights only after capacity and health gates pass.
- Define a policy for migrating old sessions when the candidate promotes.

## 16. Designing Drain State Inside the Application

Applications should maintain an internal lifecycle state machine:

~~~text
STARTING
   |
   v
SERVING
   |
   | drain signal
   v
DRAINING
   |
   | no new work; wait for active work
   v
QUIESCENT
   |
   | close resources
   v
STOPPED
~~~

### State Meanings

- **STARTING:** initializing configs, secrets, clients, and dependencies.
- **SERVING:** accepting new requests/connections.
- **DRAINING:** rejecting new work; finishing in-flight work.
- **QUIESCENT:** zero active requests/jobs keeping the process alive.
- **STOPPED:** listeners and resources closed.

Health endpoints may return:

~~~json
{
  "instance_id": "checkout-7d8a",
  "application_version": "v5.2.1",
  "lifecycle_state": "draining",
  "ready_for_new_requests": false,
  "active_requests": 3,
  "active_streams": 1,
  "drain_started_at": "2026-11-30T15:10:00Z"
}
~~~

Expose only safe operational metadata; never expose sessions, tokens, or user payloads in health endpoints. Protect operational endpoints so only health/operations systems can query them.

### Deadlines and Force Close

When the drain deadline expires:

1. Log remaining request/stream counts.
2. Cancel operations that can safely abort.
3. Persist durable state or checkpoints if applicable.
4. Close connections per protocol.
5. Exit the process before `SIGKILL`.

Never extend shutdown indefinitely. If a request cannot finish, return a controlled error or allow clients to resume via operation IDs/cursors.

## 17. Pre-Release In-Flight Request Testing

Tests must generate requests long enough to span cutover. Short smoke tests alone will not uncover draining defects.

### Minimum Test Suite

| Test | Execution | Expected Result |
| --- | --- | --- |
| Short requests | Send requests throughout rolling update | Succeed on either old or new version |
| Long requests | Keep requests running longer than cutover duration | Finish cleanly or cancel per clear contract |
| Write requests | Create orders as instances enter drain | Zero lost or duplicate orders |
| Large uploads | Upload files across backend switch | Complete or resume from checkpoint |
| HTTP keep-alive | Hold persistent connections sending continuous requests | New requests do not hit draining instances |
| HTTP/2/gRPC | Maintain multiplexed streams across cutover | Active streams finish; new streams reconnect properly |
| WebSockets | Keep sessions and receive events across deploy | Reconnect/resume without lost or duplicate events |
| Sessions | Log in and execute multi-step workflows | Sessions continue seamlessly on new version |
| Timeouts | Force requests past drain deadline | Cleanups and retries produce zero duplicate side effects |
| Rollback | Route traffic back to old version | Sessions/data/connection states stay compatible |

### Testing with Synthetic Identities

Use dedicated test users/tenants and sandbox payment providers. Never generate real transactions when simulating timeouts/duplicates. Attach correlation IDs and idempotency keys to trace full flows.

### Concurrent Mixed-Load Testing

During deployment, generate a mix of:

- High-RPS short requests.
- Long requests and uploads.
- WebSocket/gRPC streams.
- Database/cache-dependent requests.
- Multi-step sessions.
- Controlled retries.

Monitor errors, latency, connection resets, active request counts, drain durations, and business outcomes—not merely CPU.

## 18. Observing Draining and Session Continuity

Deployment dashboards should display:

- Active request counts by instance/version.
- Active stream counts by protocol.
- Open/idle connection counts.
- Connection age and longest active request.
- Draining instance counts and drain duration.
- Requests completed/cancelled/forced closed at shutdown.
- Client reconnect rates and connection resets.
- Session lookup failures, invalid tokens, and auth failures.
- Retry counts, duplicate idempotency hits, and timeouts.
- In-flight transactions/jobs and checkpoint statuses.

### Suggested Metrics

| Metric | Meaning |
| --- | --- |
| `http_server_active_requests` | HTTP requests currently processing |
| `server_open_connections` | Open connections by protocol |
| `server_active_streams` | Active multiplexed streams |
| `server_drain_duration_seconds` | Time from drain start to quiescent |
| `server_drain_forced_total` | Requests/streams force-closed |
| `client_reconnect_total` | Client reconnection count |
| `session_lookup_failures_total` | Failed session lookups |
| `request_retry_total` | Retried requests |
| `idempotency_duplicate_total` | Detected duplicate operations |

Metric names are suggestions; select instrumentation matching your framework and protocol. Avoid using user IDs, session IDs, or request IDs as metric labels due to cardinality and privacy.

### Actionable Alerts

- Drain duration exceeds termination grace budget.
- Pods/VMs terminate while active requests remain high.
- Sudden spike in connection resets post-cutover.
- Session lookup/auth failures increase by version.
- Client reconnect storms following promotion.
- Request retries and duplicate operations climb.
- Longest active request routinely exceeds deadline.
- Draining instance counts stall without decreasing.

## 19. Lab: Testing Checkout API with In-Flight Requests and Sessions

**Context:** Checkout API v4 runs on four instances. The team is preparing v5 using Rolling Update or Blue-Green. Order-creation requests can take 20–40 seconds due to Pricing/Inventory dependencies; clients use HTTP keep-alive and store sessions in Redis. WebSockets deliver order status notifications.

### Part A — Establish Baseline

1. Measure RPS, p95/p99, active requests, and open connections.
2. Identify the longest request and timeouts across client, gateway, app, and dependencies.
3. Measure current drain and termination durations.
4. Inspect session schemas, token signing keys, and Redis availability.
5. Document WebSocket reconnect, cursor, and event retention behaviors.

### Part B — Prepare v5

1. Confirm v5 reads the existing session schema.
2. Keep API responses and database schemas compatible with v4.
3. Configure readiness to flip to NotReady when draining.
4. Implement `/drain` or shutdown handlers.
5. Set termination grace and LB drain timeouts based on measured request durations.
6. Emit version and instance IDs in logs and metrics.

### Part C — Execute Cutover

1. Send long order-creation requests carrying idempotency keys.
2. Start Rolling Update or switch traffic to Green.
3. Verify in-flight requests on v4 finish cleanly.
4. Verify new requests route to v5.
5. Keep HTTP keep-alive/WebSockets open to observe draining/reconnection.
6. Confirm sessions remain readable after requests shift versions.
7. Watch connection resets, retries, duplicate orders, and notification sequences.

### Part D — Test Forced Timeouts and Rollback

1. Simulate a request exceeding the drain deadline using a controlled test handler.
2. Confirm the app persists state and returns the proper error/resume contract.
3. Switch traffic back to v4 in the lab environment.
4. Verify sessions written by v5 are safely readable by v4.
5. Reconcile orders, inventory reservations, sandbox payments, and WebSocket events.
6. Record which requests finished, cancelled, retried, or required reconciliation.

### Evidence Log Sheet

| Item | Evidence to Archive |
| --- | --- |
| Version routing | Traffic routes, release IDs, and backend versions |
| In-flight | Active requests, durations, outcomes, and correlation IDs |
| Drain | Readiness transitions, drain start/end, and forced closures |
| Connections | Keep-alive, HTTP/2/gRPC/WebSocket/TCP reconnect behavior |
| Sessions | Session store, schema version, token keys, and continuity results |
| Timeouts | Client/LB/proxy/app/dependency/grace timeout budgets |
| Retries | Retry counts, idempotency keys, and duplicate detection |
| Business state | Order/payment/inventory/event reconciliation |
| Health | Errors, latency, connection resets, and reconnect rates |
| Rollback | Target version, session/data compatibility, and results |

## 20. Runbook for Version Transitions with Long Requests or Persistent Connections

### Before Cutover

1. Identify all supported protocols and long-lived request/connection types.
2. Measure request durations, connection ages, session TTLs, and drain times.
3. Align timeout budgets across client, gateway, proxy, app, and dependencies.
4. Verify session/data compatibility between old and new versions.
5. Check idempotency, retries, and operation state persistence.
6. Confirm readiness/drain hooks and termination grace periods.
7. Verify load-balancer deregistration delays and proxy behavior.
8. Prepare dashboards and synthetic tests.

### During Cutover

1. Confirm the new version is Ready with sufficient capacity.
2. Shift new traffic per strategy.
3. Mark old instances as Draining.
4. Monitor active requests/streams/connections.
5. Let in-flight requests finish within the grace budget.
6. Handle overdue requests per cancellation/resume contracts.
7. Terminate only once quiescent or at the defined deadline.

### After Cutover

1. Confirm new requests reach the new version.
2. Verify session continuity and authentication.
3. Verify reconnects/stream resumes and event sequences.
4. Reconcile operation timeouts, retries, and duplicates.
5. Retain old versions throughout the required rollback window.
6. Document drain outcomes and any force-closed requests.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Terminating immediately after route switch | In-flight requests reset | Drain and wait for active work |
| Grace period shorter than max request | Process gets `SIGKILL` mid-work | Enforce bounded deadlines and proper grace budgets |
| Counting only connection numbers | Misses multiplexed HTTP/2 streams | Track active requests/streams alongside connections |
| Readiness stays healthy while draining | Routers keep sending new requests | Flip readiness to NotReady |
| Using liveness to signal drain | Kubelet may restart process | Use readiness/lifecycle state |
| Storing sessions only in memory | Users lose sessions on backend switch | Externalize sessions or use stateless tokens |
| Incompatible session schemas | New version or rollback fails to parse sessions | Version schemas and keep readers compatible |
| Indefinite sticky sessions | Clients stay trapped on old/failing backends | Cap affinity and configure fallback |
| Non-idempotent retries on reset | Duplicate orders/payments | Use idempotency keys and operation states |
| LB drain timeout too short | Uploads/gRPC/WebSockets severed | Tune per protocol and workload |
| WebSocket reconnect without cursors | Lost or duplicated events | Use sequences, acks, and resume |
| Terminating workers mid-job | Message redelivery or lost checkpoints | Graceful stop, durable checkpoints, and idempotency |
| Running only short smoke tests | Long-lived connection bugs go undetected | Test long requests spanning cutover |

## 22. Lab Completion Criteria

Learners complete the lesson when they can:

1. Distinguish requests, sessions, connections, and streams.
2. Explain why old requests can keep running after routes change.
3. Design bounded drain state machines and graceful shutdowns.
4. Configure readiness, `preStop`, `SIGTERM`, and `terminationGracePeriodSeconds` properly.
5. Coordinate load balancer/proxy draining with application shutdown.
6. Test HTTP keep-alive, HTTP/2, gRPC, WebSockets, and TCP connections.
7. Maintain session continuity and schema compatibility across versions.
8. Handle uploads/downloads/long requests with resume or async jobs where appropriate.
9. Design retries/idempotency for connection resets and ambiguous timeouts.
10. Compare the impact of Recreate, Rolling Update, Blue-Green, and Canary on in-flight work.
11. Observe drain duration, active streams, reconnects, and duplicate operations.
12. Execute tested cutovers/rollbacks backed by business evidence.

Safe version transitions require handling new requests, in-flight requests, sessions, and already-open connections separately. Traffic routers can redirect new requests without automatically migrating live streams or active sessions. When applications implement drain states, timeout budgets, compatible sessions, reconnect/resume, and idempotency, deployment teams can upgrade versions while preserving workflow continuity and business integrity.
