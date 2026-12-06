# Handling WebSockets, gRPC Streams, and Long-Lived Connections During Version Transitions

> **Chapter:** Sessions and Connections  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime requirements, resources, and risk levels. Learners practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or cloud.

## Learning objectives

After this lesson, learners will be able to:

1. Explain why WebSockets, gRPC streaming, and long-lived TCP/HTTP connections cannot transition versions like short HTTP requests.
2. Distinguish stopping acceptance of new connections from finishing active streams/connections.
3. Design controlled draining, graceful shutdown, reconnect, and resume workflows.
4. Coordinate readiness, EndpointSlice, ingress/gateway, load balancers, and termination grace periods on Kubernetes or cloud.
5. Maintain protocol, session state, and data compatibility while stable and candidate run concurrently.
6. Identify risks of sticky sessions, connection affinity, connection-based Canary, and reconnect storms.
7. Build metrics, alerts, runbooks, and lab exercises for zero-business-disruption version transitions.

## 1. Why do long-lived connections change how we deploy?

For short HTTP requests, a single request usually completes in milliseconds or seconds. The load balancer can pick a backend for the next request, and the old backend can stop once in-flight requests finish.

WebSockets and gRPC streaming maintain a connection over long periods. One connection can carry hundreds or thousands of messages/stream items, spanning multiple configuration updates or releases. When a Pod is pulled from traffic, established connections may remain attached to that Pod.

Example notification service:

- Browsers open WebSockets to receive order events.
- Mobile apps hold long-lived connections for updates.
- Backends push real-time events.
- Some clients stay connected for hours.
- When releasing v2, v1 Pods are replaced while clients remain connected to v1 Pods.

If you merely shift new traffic to v2 and delete v1 Pods, active WebSockets can reset. Users may miss notifications, clients may reconnect simultaneously, or in-flight messages may be resent.

gRPC streaming faces a similar problem. A streaming RPC can transmit data continuously over a single HTTP/2 connection. Changing routes does not automatically migrate running streams to a new server. If the old server closes the connection, the client must handle RPC state, retry, or open a new stream according to the application's protocol.

**A connection is not a request whose backend can be switched arbitrarily mid-flight.** When releasing, plan the full connection lifecycle: stop accepting new connections, notify clients, let existing streams complete within bounds, reconnect with backoff, and resume from durable state when business requirements demand it.

## 2. Distinguishing request, connection, and stream

### 2.1. Short HTTP requests

A typical HTTP request has a short lifecycle:

1. Client sends request.
2. Load balancer picks a backend.
3. Backend processes and returns a response.
4. Request completes.
5. Connection may be reused for another request if keep-alive is enabled.

With HTTP/1.1 keep-alive or HTTP/2, the TCP connection can outlive a single request. However, each HTTP request still has distinct start/end boundaries.

### 2.2. WebSocket

WebSocket begins with an HTTP Upgrade handshake and switches to a bidirectional protocol on the same connection. After the handshake:

- Client and server can exchange frames in both directions.
- Many messages traverse the same connection.
- Load balancers typically keep the connection bound to the selected backend.
- Route changes affect only new connections; old connections generally do not switch backends automatically.
- To stop cleanly, the server must perform a WebSocket close handshake and the client must reconnect.

### 2.3. gRPC streaming

gRPC runs over HTTP/2 and has four RPC types:

| RPC type | Data flow | Lifecycle |
|---|---|---|
| Unary | One request, one response | Close to a short HTTP request |
| Server streaming | One request, multiple responses | Stream stays open until server completes or cancels |
| Client streaming | Multiple requests, one response | Client sends multiple messages before ending |
| Bidirectional streaming | Both sides send multiple messages | Both directions operate concurrently |

One HTTP/2 connection can multiplex many RPC streams. Draining a connection must account for every running RPC on that connection. Never treat closing an HTTP/2 connection as canceling just a single RPC.

### 2.4. TCP and custom protocols

A TCP connection may carry a custom protocol, session state, or binary framing. L4 load balancers typically distribute connections at setup time; they do not understand business message boundaries to migrate an active session.

For custom protocols, the application must define:

- How to signal impending server shutdown.
- How clients detect closed connections.
- How to re-authenticate on reconnect.
- How to resume from a sequence/cursor.
- How to prevent duplicate or dropped messages.
- How to cap maximum connection age.

## 3. Draining lifecycle of long-lived connections

### 3.1. States to distinguish

A backend may go through:

1. **Accepting:** accepts new connections and new streams.
2. **Draining:** stops accepting new connections; notifies existing connections to prepare to close.
3. **Finishing:** completes active requests/streams within bounds.
4. **Closed:** closes connections and releases resources.
5. **Terminated:** process exits.

Diagram:

```mermaid
stateDiagram-v2
    [*] --> Accepting
    Accepting --> Draining: readiness false / deregister
    Draining --> Finishing: stop accepting new streams
    Finishing --> Closed: streams finish / close handshake
    Finishing --> ForcedClose: drain deadline expired
    Closed --> Terminated
    ForcedClose --> Terminated
```

Marking a Pod NotReady or deregistering a target usually stops routers from selecting the backend for new traffic once propagated. It does not automatically close WebSockets, end gRPC RPCs, or migrate session state.

### 3.2. Recommended sequence

A typical drain sequence includes:

1. Mark the instance as draining.
2. Switch readiness to false so the endpoint is not selected for new traffic.
3. Update ingress/gateway/load balancer or target group per platform mechanism.
4. Stop accepting new connections at the listener or instruct routers to stop sending more.
5. Send protocol-level graceful shutdown signals: WebSocket close, HTTP/2 GOAWAY/gRPC graceful stop, or custom protocol notice.
6. Let active RPCs/messages finish within the granted time limit.
7. Clients reconnect to healthy backends with backoff and jitter.
8. Close remaining connections when the drain deadline expires.
9. Flush telemetry, release resources, and exit the process.

Sequence diagram:

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant P as Old Pod
    participant R as Router / EndpointSlice
    participant C as Client
    participant N as New Pod
    O->>P: Start drain
    P->>P: Readiness false
    O->>R: Remove endpoint from new traffic
    R-->>P: Route state propagation
    P->>C: GOAWAY / WebSocket close notice
    C->>N: Reconnect with backoff
    N-->>C: Handshake and resume
    C-->>P: Complete stream or close
    P->>P: Zero in-flight, flush, and shut down
```

Exact ordering depends on framework and platform. Readiness, EndpointSlice, gateways, and cloud load balancers may update concurrently; applications must tolerate a brief window where new requests/connections still arrive after draining starts.

### 3.3. Draining does not mean waiting forever

Long-lived connections can stay open indefinitely. If a server waits for every connection to close on its own, a rollout may never finish.

Define:

- Maximum connection age.
- Maximum stream/RPC duration.
- Grace period after emitting drain signals.
- Per-request deadlines for active work.
- Force-close timing.
- Client behavior upon receiving close/reset.
- Resume or replay policies for unacknowledged data.

Connections that can run longer than the drain window should be designed for reconnect/resume. You cannot guarantee zero interruption merely by raising the termination grace period.

## 4. WebSocket: close handshake and reconnect

### 4.1. Server-initiated connection closure

When removing a Pod, the server should send a WebSocket Close frame before closing the TCP connection. The Close frame can carry a status code and brief reason.

Common codes:

| Code | Meaning | Use case |
|---|---|---|
| 1000 | Normal Closure | Ordinary completion |
| 1001 | Going Away | Endpoint/server is leaving |
| 1008 | Policy Violation | Client violated policy |
| 1011 | Internal Error | Unhandled server error |
| 1012 | Service Restart | Server closing due to restart/service maintenance |
| 1013 | Try Again Later | Client should retry later |

Use the code matching the cause. For release drains, `1012` signals clients to reconnect because the server is restarting. If reconnects need pacing or the server is overloaded, `1013` may fit better.

A close handshake is a protocol exchange, not proof that messages were durably processed. For critical messages, implement separate acknowledgements/cursors.

### 4.2. Client reconnect with backoff and jitter

If thousands of clients receive close frames simultaneously and immediately reconnect, the system can suffer a reconnect storm.

Clients should:

- Use exponential backoff.
- Add random jitter to spread out retry times.
- Enforce retry limits and an offline state.
- Reset backoff after the connection stays stable long enough.
- Respect retry hints if conveyed by the protocol/app.
- Refresh credentials/tokens when needed.
- Avoid opening multiple parallel sockets for the same session.
- Enforce timeouts on handshakes and network checks.

Example pseudocode:

```text
attempt = 0

while reconnect_is_allowed:
    delay = min(base_delay * (2 ** attempt), max_delay)
    delay = random_between(delay * 0.5, delay)

    wait(delay)

    result = connect_and_authenticate()

    if result.connected:
        resume_from(last_acknowledged_cursor)
        break

    attempt = attempt + 1
```

This is pseudocode; real implementations must add jitter, attempt bounds, token handling, and separation of transient errors from auth failures.

### 4.3. Resuming sessions with cursors or sequences

To avoid losing messages across reconnects, business protocols can use:

- Monotonically increasing message IDs.
- Per-session/partition sequence numbers.
- The last cursor/offset acknowledged by the client.
- Resume tokens with clear expiry and scope.
- Acknowledgements after successful client processing.
- Deduplication keys to handle redelivered messages.

Example flow:

1. Server sends event with sequence `120`.
2. Client processes it and acknowledges completion up to sequence `120`.
3. Connection closes during Pod drain.
4. Client reconnects and sends cursor `120`.
5. New server authenticates the session and replays from sequence `121`.
6. Client ignores duplicate messages if replay overlaps.

Do not use a global cursor if ordering is only guaranteed per partition. Define ordering semantics and event source retention clearly.

### 4.4. Session state should not reside solely in Pod memory

If sessions, subscriptions, cursors, or critical state live only in the old Pod's RAM, clients reconnecting to a new Pod lose context.

Options:

- Store session metadata in shared Redis/database with TTL and versioning.
- Persist subscription state durably if recovery after restart is required.
- Use signed stateless tokens for non-sensitive, verifiable context.
- Store cursors/offsets in a durable store.
- Rebuild subscriptions from identity and client requests after reconnect.

Avoid placing access tokens or sensitive data in query strings whenever possible. Resume tokens need appropriate expiry, audience/scope, and revocation capability.

### 4.5. Old clients and new servers

During rollouts, old clients can reconnect to new servers. New servers must maintain protocol compatibility:

- Support subprotocols already negotiated by clients.
- Keep legacy message schemas within the support window.
- Add optional fields instead of changing existing field semantics.
- Handle unknown fields/enums according to contract.
- Optionally negotiate protocol version during handshake.
- Do not require immediate client updates if old-client reconnects are supported.

## 5. gRPC streaming: GOAWAY and graceful stop

### 5.1. What does GOAWAY do?

HTTP/2 `GOAWAY` announces that an endpoint will accept no more new streams on that connection. It prompts clients to stop launching new RPCs on the old connection and switch to another connection.

`GOAWAY` does not migrate running RPCs to another server. Already-accepted RPCs can continue until completion or deadline cancellation. Clients must handle incomplete RPCs according to application semantics.

Some proxies/gateways may emit `GOAWAY` or close connections on their own schedules. Behavior depends on the HTTP/2 implementation, load balancer, and settings. Verify the actual network path instead of assuming server `GOAWAY` frames always reach clients unchanged through every proxy.

### 5.2. gRPC server graceful shutdown

Many gRPC frameworks provide graceful shutdown APIs where the server stops accepting new RPCs and waits for active RPCs to finish. You can design:

1. Stop accepting new connections/RPCs.
2. Emit `GOAWAY` per framework behavior.
3. Wait for active RPCs to drop to 0 within a time window.
4. Once the deadline expires, force-stop so the process does not hang forever.
5. Clients reconnect and retry appropriate RPCs.

In Go gRPC, `GracefulStop()` waits for active RPCs to finish; `Stop()` stops immediately. A common pattern runs graceful stop with a timer/context calling `Stop()` on deadline expiration. Exact APIs differ by language/framework.

### 5.3. Retrying differs from resuming streams

Unary RPCs can be retried if errors are transient, methods are idempotent, or idempotency keys exist. Streaming RPCs are more complex:

- Client streaming may have sent part of the request.
- Server streaming may have received part of the response.
- Bidirectional streams may have exchanged two-way state.
- Clients cannot tell for sure whether the last message was processed when a connection resets.

Never blindly retry an entire stream if actions have side effects. Use application-layer sequences, acknowledgements, deduplication, or resume tokens.

### 5.4. Keepalive and maximum connection age

gRPC keepalive detects dead connections or keeps network paths open, but it does not replace graceful draining.

Use maximum connection age to spread out connection lifecycles, prompting clients to reconnect periodically and limiting very old connections. Coordinate:

- Maximum connection age.
- Grace period before force close.
- Client reconnect backoff.
- Server max concurrent streams.
- Load balancer idle timeouts.
- RPC deadlines and application heartbeats.

If the server sets max age too short, clients reconnect constantly. If too long, rollouts wait on very old connections to finish.

## 6. Distinguishing connection draining, request timeout, and idle timeout

| Concept | What does it control? | What does it NOT guarantee? |
|---|---|---|
| Connection draining | Stops new connections and lets current ones finish within bounds | Does not automatically resume sessions/messages |
| Request/RPC deadline | Maximum duration for a single request/RPC | Does not necessarily close the entire connection |
| Idle timeout | Closes connections with no activity for a period | Does not bound streams sending messages continuously |
| Maximum connection age | Maximum lifetime of a connection | Does not guarantee running RPCs have finished |
| Termination grace period | Time a Pod/process is allowed before forced exit | Does not automatically make proxies/clients drain cleanly |
| Deregistration delay | Time a load balancer drains a removed target | Does not match maximum age of WebSocket/gRPC streams |

Never use one timeout for everything. For example, a WebSocket with a 30-second heartbeat will not be closed by a 60-second idle timeout if heartbeats count as activity; yet it can still live for hours. Maximum connection age or drain deadlines are what bound total lifetime.

## 7. Kubernetes: readiness, preStop, and termination grace period

### 7.1. What happens when a Pod is deleted?

When Pod termination begins:

- The Pod is marked terminating.
- EndpointSlice controller updates the corresponding endpoint status.
- Terminating endpoints are no longer treated as normal Ready endpoints for new traffic; `ready`, `serving`, and `terminating` conditions describe distinct states.
- Kubelet executes `preStop` if configured.
- The container then receives `SIGTERM`.
- When `terminationGracePeriodSeconds` expires, surviving processes may receive `SIGKILL`.

Several operations run concurrently across the control plane, kubelet, proxies, and cloud controllers. Do not depend on a strict ordering assumption that all load balancers have updated before `preStop` executes.

### 7.2. Deployment example

Illustrative manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: realtime-gateway
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: realtime-gateway
  template:
    metadata:
      labels:
        app: realtime-gateway
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: gateway
          image: registry.example.com/realtime-gateway:v2
          ports:
            - name: websocket
              containerPort: 8080
            - name: grpc
              containerPort: 9090
            - name: admin
              containerPort: 9000
          readinessProbe:
            httpGet:
              path: /health/ready
              port: admin
            periodSeconds: 3
            failureThreshold: 1
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: admin
                scheme: HTTP
```

`/internal/drain` is an internal application-implemented endpoint. When invoked, it must be idempotent, switch state to draining, cause readiness to return false, stop accepting new connections, and trigger graceful close/GOAWAY. The admin port must never be exposed publicly; restrict access with network policies or an internal listener design.

This example only illustrates the mechanism. Test `preStop` behavior and network paths in your actual cluster. An `httpGet` hook must remain reachable during Pod termination. If the endpoint is unavailable, use a mechanism suited to your runtime/image.

### 7.3. Shutdown time budget

`terminationGracePeriodSeconds` includes both `preStop` execution time and the process's SIGTERM handling time. Do not add `preStop` time on top of the grace period.

A planning budget might look like:

| Stage | Illustrative budget |
|---|---:|
| Mark draining and readiness false | 2 seconds |
| Propagation to routers/load balancers | 8 seconds |
| Let active RPCs/streams finish | 90 seconds |
| Flush logs, metrics, and close dependencies | 10 seconds |
| Buffer for scheduling/cleanup | 10 seconds |
| **Total** | **120 seconds** |

These numbers are planning examples, not defaults for every cluster. Measure propagation delays and stream duration distributions in your real environment. If streams can run forever, implement protocol resume or maximum lifetime rather than infinitely raising the grace period.

### 7.4. Readiness and PDB

Readiness false prevents a Pod from being picked as a normal serving endpoint once propagated. A PodDisruptionBudget limits concurrent voluntary disruptions, but does not guarantee a specific WebSocket or RPC will resume.

During rollouts, consider:

- `maxUnavailable` and `maxSurge`.
- Remaining Ready Pods while draining.
- Capacity to absorb reconnects.
- PDBs for disruptions outside rollouts managed separately by the Deployment controller.
- Autoscaling/node capacity during connection surges.

PDBs do not replace graceful shutdown. A Pod permitted to terminate under rollout policy still needs proper connection draining.

## 8. Ingress, gateway, and cloud load balancer

### 8.1. Verifying every layer

A connection path might be:

Client -> Cloud Load Balancer -> Ingress/Gateway -> Service -> Pod

Each layer can hold its own connection state and timeouts. During drain, check:

- Does the Cloud LB support connection draining for the target type in use?
- Does deregistration delay apply to established connections or only new target selection?
- Does the Ingress close WebSocket/gRPC connections when an upstream endpoint is removed?
- Does the Gateway send GOAWAY or reset connections?
- What are idle timeouts and maximum connection ages?
- Is HTTP/2 end-to-end or terminated at the proxy?
- Are target health checks independent of readiness?

Never assume EndpointSlice updates instantaneously close existing connections across every tier.

### 8.2. WebSockets through proxies

Ensure proxies support WebSocket Upgrade and maintain bidirectional connections. Check:

- HTTP/1.1 Upgrade headers forward properly.
- Proxy timeouts are long enough for sessions.
- Ping/pong or heartbeats are supported.
- Close frames are not replaced by unexplained resets at the proxy.
- Reconnect routes can choose new Pods.
- TLS termination and authentication work cleanly upon re-handshake.

Some proxies maintain separate upstream idle and downstream idle timeouts. Heartbeats must be shorter than the relevant timeout without generating excessive useless traffic.

### 8.3. gRPC through proxies

Verify:

- HTTP/2 is supported on every hop.
- Proxies do not downgrade or terminate protocols in ways that alter semantics.
- GOAWAY propagates or equivalent behavior occurs.
- Proxy max connection age/idle timeouts do not conflict with the server.
- RPC deadlines align with drain limits.
- Retry policies do not automatically repeat non-idempotent side effects.

If a gateway terminates client-side HTTP/2 and opens a separate HTTP/2 connection to the backend, a GOAWAY on one hop may not propagate verbatim to the client. Test with the exact production topology.

## 9. Session affinity and shared state

### 9.1. Sticky sessions do not solve migration

Session affinity may keep clients on the same backend for new requests, but it does not guarantee:

- Long-lived connections move to another backend.
- Session state survives Pod termination.
- Reconnects always return to the same Pod.
- Canary never affects stable via caches/shared state.
- Clients do not get stuck on draining backends.

When an old Pod is removed, affinity cookies may point to a vanished backend. The gateway must select a healthy backend and the application must restore sessions from shared state.

### 9.2. Separating connection state from business state

Connection objects and sockets typically live only in process memory. Business state needed across reconnects should be stored durably or be reconstructible:

- User/tenant identity and authorization context.
- Subscription filters.
- Last acknowledged sequence/cursor.
- Workflow/job ID.
- Idempotency key.
- Protocol version.
- Session expiry and revocation metadata.

Never serialize raw framework runtime objects to transfer from Pod v1 to Pod v2 without a versioned contract. Persist minimal business state and recreate connections/sessions on the new server.

### 9.3. Authentication on reconnect

A reconnect establishes a new connection. The server must re-authenticate:

- Is the access token still valid or does it need refresh?
- Does the resume token belong to the right user/tenant/session?
- Has the token been revoked?
- Are scopes sufficient for the requested subscriptions?
- Is the client trying to replay a cursor past retention?
- Does the session allow multiple concurrent connections?

Do not treat a resume token as a substitute for full authorization. Tokens must be signed/verified, carry expiry and scope, and never be logged in full.

## 10. Protocol compatibility during version skew

### 10.1. Old and new servers may serve clients concurrently

During Rolling Update or Canary, old clients can connect to new servers and new clients can connect to old servers.

Define a compatibility matrix:

| Client | Old server | New server |
|---|---|---|
| Client v1 | Baseline | Must support protocol v1 during compatibility window |
| Client v2 | Connects only if v2 has v1 fallback | Supports protocol v2 |
| Worker v1 | Reads v1 messages | Must handle new messages if queue holds legacy payloads |
| Worker v2 | May need adapter | Reads v1/v2 messages per contract |

If client v2 only understands v2 messages, do not emit v2 messages until old servers/consumers are no longer in that cohort's serving path.

### 10.2. Protocol negotiation

Version negotiation can use:

- WebSocket subprotocol during handshake.
- Header/API version prior to Upgrade if supported by client/server.
- Versioned gRPC services/methods or compatible Protobuf contracts.
- Capability negotiation in the session's first message.
- Feature flags enabled only after protocol compatibility is guaranteed.

Never change the meaning of existing fields without versioning. In Protobuf, preserve used field numbers and never reuse deleted field numbers; readers must handle unknown fields per protocol semantics.

### 10.3. Message ordering and delivery semantics

Reconnects can create overlap between old and new connections. Define:

- At-most-once, at-least-once, or effectively-once at the business layer.
- Which messages require acknowledgement.
- Whether cursors are per session or per partition.
- How far back replay is supported.
- What deduplication key is used.
- Within what scope message ordering is guaranteed.
- How the server handles in-flight messages during drain.

Never claim exactly-once solely because the transport has ACKs. End-to-end exactly-once requires controlling persistence, retries, and side effects together.

## 11. Applying to Rolling Update, Blue-Green, and Canary

### 11.1. Rolling Update

- New Pods must be Ready before old Pods are removed per rollout policy.
- When old Pods begin terminating, mark draining and emit protocol signals.
- Limit how many Pods drain concurrently to prevent reconnect bursts.
- Keep enough capacity on new Pods for incoming migrated connections.
- Monitor active connections by version, not just request rate.
- Delete Pods only after streams finish or the drain deadline expires.

Rolling Updates gradually shift new connections to the new version, though old connections can linger on old Pods for a while.

### 11.2. Blue-Green

Blue and Green typically coexist. Cutting routes to Green affects only new connections; established connections to Blue can continue.

Procedure:

1. Deploy Green and verify readiness/protocols.
2. Warm up dependencies and verify capacity.
3. Shift new connections to Green.
4. Mark Blue draining.
5. Send WebSocket close/GOAWAY per protocol.
6. Wait for reconnects and streams to finish within the drain window.
7. Monitor Blue active connections dropping to 0 or reaching approved force-close thresholds.
8. Stop Blue only when rollback and data compatibility permit.

Keeping Blue during the rollback window does not require letting Blue keep accepting new connections. You can keep it in standby for fast recovery, while tracking where connection state/data migrated.

### 11.3. Canary

Connection-weighted Canary differs from request-weighted Canary:

- Routing 5% of new connections to Canary does not mean 5% of messages or 5% of connection duration hits Canary.
- A handful of clients with extremely long sessions can consume most Canary resources.
- Stable and Canary may share session stores, caches, and event streams.
- Reconnecting clients may get routed to a different version.
- Canary may produce new protocols/messages that stable does not yet understand.

Measure by both connections and messages, keep cohorts stable, prevent unintended flipping between stable/canary within a session, and ensure both versions understand shared state.

### 11.4. Recreate

Recreate stops old versions before starting new ones. For long-lived connections, this is usually the most disruptive strategy:

- All connections close.
- Clients must reconnect once the new service becomes ready.
- Can cause a reconnect storm.
- Requires resume/cursors to avoid losing events.
- Choose only when downtime or mass reconnects have been accepted and tested.

## 12. Designing time and capacity budgets

### 12.1. Shutdown budget

Pod termination budgets must satisfy:

`propagation + drain duration + cleanup + safety buffer <= termination grace period`

Where:

- Propagation: time for route/readiness updates to reach routing layers.
- Drain duration: time waiting for current RPCs/streams.
- Cleanup: flushing telemetry, closing dependencies.
- Safety buffer: margin for scheduling and process shutdown.

If maximum stream duration exceeds the grace period, use reconnect/resume or a force-close policy. Do not configure extremely long grace periods without evaluating rollout speed, capacity, and resource cost.

### 12.2. Reconnect capacity

When many clients move to new Pods:

- Connection counts can spike suddenly.
- TLS handshakes and authentication cause CPU spikes.
- Session restoration reads Redis/databases.
- Subscription replay loads event brokers.
- Client retries can synchronize if lacking jitter.

Estimate peak reconnect rates and load-test on staging. Throttle concurrent handshakes, apply backoff, rate limit, and stagger drains in batches.

### 12.3. Capping connection age

Setting a maximum connection age spreads reconnects over time instead of letting millions of sessions live forever. Choose values based on:

- Client tolerance for reconnects.
- Replay/resume duration.
- Token refresh frequency.
- Handshake cost.
- Proxy/LB limits.
- Latency and user experience requirements.

Add jitter to connection age so connections opened together do not close simultaneously.

## 13. Monitoring and alerting for long-lived connections

Do not monitor only HTTP request rates and Pod Ready status. Observe the connection lifecycle:

| Metric | Meaning |
|---|---|
| Active connections by app version | Shows which Pods/versions still hold sessions |
| Connection age histogram | Distribution of connection lifetimes |
| Active RPCs/streams by method | Shows which stream types remain active during drain |
| Drain duration | Time from drain start to closure |
| Forced close count | Connections closed upon deadline expiration |
| WebSocket close code | Distinguishes restarts, normal closes, and errors |
| gRPC status code | Detects UNAVAILABLE/CANCELLED/deadlines |
| Reconnect attempts/rate | Detects reconnect storms |
| Resume success/failure | Confirms clients successfully restore state |
| Duplicate/gap sequence | Detects dropped or duplicated messages |
| Handshake/auth latency | Detects overload during reconnects |
| Session restore latency/error | Measures session recovery health |
| GOAWAY/reset count | Tracks connection termination behavior |
| Capacity/saturation | CPU, memory, file descriptors, network, and queues |

Attach release ID/version, protocol version, and close reason to logs/traces with bounded cardinality. Never use user IDs, raw tokens, or session secrets as metric labels.

### 13.1. Promotion guardrails

Pause Canary or rollout when:

- Abnormal WebSocket closes rise above baseline.
- gRPC `UNAVAILABLE` or connection resets spike.
- Reconnect rate exceeds planned capacity.
- Resume success drops.
- Sequence gaps/duplicates rise.
- Candidate active connections fail to drop after draining.
- Forced closes exceed thresholds.
- Session restore latency or dependency saturation increases.

Thresholds must reflect service baselines and SLOs. Elevated reconnect rates during a release can be normal under a planned drain; what must be controlled are errors, data loss, and load spikes.

## 14. Runbook for version transitions with WebSocket/gRPC streams

### Before rollout

1. Inventory connection types, protocol versions, and connection ages.
2. Identify which session state exists only in memory.
3. Verify client reconnect/resume and backoff.
4. Verify close handshakes, GOAWAY, and proxy behavior.
5. Choose drain deadline, max connection age, and termination grace period.
6. Verify new version capacity to handle reconnects.
7. Confirm database/message schemas are compatible with both stable and candidate versions.
8. Enable dashboards for active connections, stream durations, and reconnects.

### When rollout starts

1. Deploy new Pods and wait for readiness.
2. Run WebSocket and gRPC handshake/smoke tests.
3. Shift new traffic per rollout policy.
4. Select a batch of old Pods to drain.
5. Mark readiness false and deregister.
6. Send close notices/GOAWAY and stop accepting new streams.
7. Monitor active connections, in-flight RPCs, and reconnects.
8. Advance to the next batch only when capacity and guardrails pass.

### When drain does not finish

- Identify which connections have abnormal ages or stream durations.
- Check whether clients received close/GOAWAY signals.
- Check whether proxies are holding or resetting connections.
- Check RPC deadlines and heartbeats.
- Do not blindly raise grace periods if streams are unbounded.
- Let clients reconnect/resume or force-close per documented policy.
- Log force-closed connections and check for sequence gaps/duplicates.

### On rollback

1. Stop expanding candidate.
2. Route new connections back to stable.
3. Drain candidate using the same procedure.
4. Verify stable understands session state and messages written by candidate.
5. Keep protocol compatibility for clients that connected to candidate.
6. Reconcile cursors, acknowledgements, and side effects.
7. Shut down candidate only once active connections hit 0 or follow force-close policy.

## 15. Practical example: releasing realtime gateway v1 to v2

### Context

A realtime gateway runs 6 v1 Pods. Each Pod holds roughly 8,000 WebSocket connections and serves several gRPC bidirectional streams. Clients can stay connected for hours. Version v2 adds an `event_revision` message field and changes how subscription metadata is stored.

### Analysis

- Pod Ready status does not reveal how many connections remain open.
- New routes send new connections to v2 while existing connections remain on v1.
- If v2 writes new subscription state that v1 cannot understand, rollback can break sessions.
- Closing all Pods at once triggers a reconnect storm and heavy auth/session store load.
- Without cursors/acks, clients can miss or duplicate events.

### Plan

1. Expand the schema/session store so both v1 and v2 can read it.
2. Release a v2 reader that understands both old and new metadata.
3. Test old clients against server v2 and new clients against server v1.
4. Verify WebSocket close codes and gRPC graceful stops through proxies.
5. Open new traffic to v2 in small batches.
6. Start draining one v1 Pod; mark NotReady, emit close/GOAWAY, and block new streams.
7. Clients reconnect with exponential backoff + jitter, re-authenticate, and resume from their last cursor.
8. Monitor active connections, resume success, sequence gaps, reconnect rate, and session restore latency.
9. Drain the next batch only when v2 has sufficient headroom.
10. Keep legacy session metadata and protocol compatibility throughout the rollback window.
11. Remove legacy formats only when zero v1 readers/writers remain and the rollback window closes.

### Stop criteria

Pause rollout if:

- Reconnect rate exceeds capacity limits.
- Resume fails or sequence gaps increase.
- v2 fails to read v1-created session state.
- gRPC streams reset before the drain deadline.
- WebSocket handshake/auth latency spikes abnormally.
- Database/session store saturates.

If v2 is buggy, route new connections back to v1 only if v2-created state remains compatible. Otherwise, use an adapter/forward-fix or repair state before rolling back.

## 16. Common mistakes and how to avoid them

1. **Only marking Pods NotReady and waiting.** Existing connections can persist; use protocol-level draining.
2. **Deleting Pods immediately after route switch.** WebSockets/gRPC streams reset; wait for drain or force-close at deadline.
3. **Letting all clients reconnect at once.** Creates handshake/auth storms; use exponential backoff and jitter.
4. **Assuming gRPC streams auto-retry/resume.** Transport retries do not recover already-exchanged messages; build application-layer cursors/acks.
5. **Sending close frames without resume.** Connections close cleanly, yet events can be lost; use sequences and replay where required.
6. **Using sticky sessions as a session store.** Losing a Pod loses session state; store durable or reconstructible business state externally.
7. **Running connection-based Canary while evaluating by requests.** Long connections skew traffic distribution; measure active connections and messages by version.
8. **Switching Blue-Green routes and shutting down Blue immediately.** Old connections remain pinned to Blue; drain Blue before terminating.
9. **Grace period shorter than stream duration.** Processes receive SIGKILL while RPCs run; cap streams or support reconnect/resume.
10. **Infinite grace periods.** Rollouts stall and old resources stay pinned; set drain deadlines and force-close policies.
11. **Not verifying proxy GOAWAY/close semantics.** Clients miss drain signals; test the full network path.
12. **Heartbeat longer than idle timeout.** Proxies kill connections perceived as idle; align heartbeats and timeouts per hop.
13. **Heartbeat too frequent.** Wastes bandwidth and CPU; size intervals around timeouts and failure detection.
14. **Not re-authenticating on reconnect.** Resume tokens get abused across scopes or after revocation; verify identity, expiry, and authorization.
15. **Not versioning messages/session state.** New servers fail on old state; use schema versions and compatible decoders.
16. **Closing connections without telemetry.** Impossible to distinguish graceful closes from resets; record close reasons, versions, and drain durations.
17. **Treating PDBs as stream continuity guarantees.** PDBs only limit voluntary disruptions; connection lifecycle logic is still mandatory.
18. **Ignoring reconnect capacity.** New versions are Ready yet collapse under migrated sessions; load-test handshakes, replays, and restores.

## 17. Pre-transition checklist

| Item | Verification question | Evidence |
|---|---|---|
| Connection inventory | How many WebSocket/gRPC/TCP connections exist and what is max age? | Dashboard |
| Protocol | Are old and new clients/servers compatible? | Compatibility matrix |
| Drain | Does the server stop accepting and send proper signals? | Integration test |
| Reconnect | Do clients use backoff and jitter? | Client/load test |
| Resume | Do cursors/acks/dedup work? | Replay test |
| Session state | Does state live outside Pod memory? | Session design |
| Authentication | Do reconnects re-authenticate and re-authorize? | Security test |
| Proxy/LB | Are GOAWAY, close, timeouts, and deregistration accurate? | Topology test |
| Kubernetes | Are readiness, `preStop`, and grace periods coordinated? | Termination rehearsal |
| Capacity | Can the new version survive reconnect bursts? | Load test |
| Observability | Do metrics cover active connections, age, drains, resets, resumes? | Dashboards/alerts |
| Rollback | Can stable read state written by candidate? | Rollback rehearsal |
| Data compatibility | Do message/session schemas stay compatible? | Schema/contract tests |
| Ownership | Who decides force-close and rollout pauses? | Runbook |

## 18. Self-check questions

**Question 1.** Why does shifting traffic to new Pods not automatically move open WebSockets?

*Answer hint:* WebSockets are already-established bidirectional connections typically bound to the old backend. Routers pick backends only for new connections; a close handshake and client reconnect are needed.

**Question 2.** Does HTTP/2 `GOAWAY` automatically migrate active gRPC streams?

*Answer hint:* No. `GOAWAY` signals the connection will accept no new streams; running RPCs finish or cancel at deadlines. Clients must reconnect/resume per application semantics.

**Question 3.** Why are backoff and jitter needed when draining multiple Pods?

*Answer hint:* Many clients may receive close signals simultaneously. Backoff/jitter stagger reconnects, preventing handshake/auth storms and protecting the new backend.

**Question 4.** Why are cursors and acknowledgements needed at the business layer?

*Answer hint:* Transport closure does not prove whether the last message was durably processed. Cursors/acks allow replaying only missing items and deduplicating repeats.

**Question 5.** Once a Pod is NotReady, can the process terminate immediately?

*Answer hint:* Not by default. Readiness blocks new traffic after propagation, yet existing connections may remain open. Drain and graceful shutdown within the grace period are required.

**Question 6.** Does a 5% connection Canary guarantee only 5% of messages go through candidate?

*Answer hint:* No. Connections vary in duration and one connection can send massive message volumes. Measure connection age, message volume, and session distribution.

**Question 7.** Can sticky sessions replace a shared session store?

*Answer hint:* No. Affinity only influences backend selection; when a Pod stops, reconnecting clients may hit another Pod. State must be persisted durably or be reconstructible.

**Question 8.** When should active streams be force-closed?

*Answer hint:* When the drain deadline expires and the process must exit per policy. Clients need reconnect/resume or clear error handling; record telemetry and reconcile messages/state.

## Conclusion

Transitioning versions for WebSockets, gRPC streaming, and long-lived connections requires managing the full connection lifecycle from stopping new connections until streams finish, clients reconnect, and sessions restore. Readiness, EndpointSlice, and load balancers update routing; they neither migrate live connections nor guarantee message durability.

Implement protocol-level draining: WebSocket close handshakes, HTTP/2 GOAWAY/gRPC graceful stops, stream deadlines, reconnects with backoff/jitter, and cursor/ack-based resume when required by business logic. Store session state outside Pod memory, preserve protocol/data compatibility during the rollback window, and track active connections by version. Terminate Pods only when draining completes or force-close policy triggers; promote only when reconnect capacity, resume correctness, and business guardrails pass.
