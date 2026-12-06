# Distinguishing In-Process State from State Stored in External Services

> **Chapter: Sessions and Connections.** In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resource usage, and risk level; practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or cloud. This lesson explains the difference between **state that exists only in a single process's memory** and **state stored in an external service**, and shows how that choice affects sessions, connections, multi-replica scaling, and zero-downtime deployment.

## 1. Where does application state live?

An application often needs to remember information across multiple operations: whether a user is logged in, what is in a shopping cart, which step a request is currently processing, which message a worker has processed, or what data a connection is subscribed to. That information is **state**.

Where state is stored directly affects how an application behaves when a process restarts, a Pod is replaced, traffic shifts to another replica, or old and new versions run concurrently.

Two main categories:

- **In-process state:** data residing in RAM or local resources of a single process, such as global variables, heap objects, local caches, session maps, or in-memory counters.
- **Externalized state:** data written to a system outside the process, such as a database, Redis, session store, object storage, message broker, or coordination service.

Example:

```text
In-process state
  Client -> Pod A -> RAM of process A
                       |
                       +-- session, cache, counter
                       |
                       +-- lost when process A stops

Externalized state
  Client -> Pod A ----+
                      +----> Session Store / Database
  Client -> Pod B ----+              |
                                     +-- Pod A and Pod B read/write together
```

State in RAM is usually fast and simple, but it is tied to the lifecycle of the process. State stored externally can be shared across multiple replicas and outlive the process, but it adds network hops, dependencies, consistency policies, security considerations, and operational overhead.

There is no rule that every piece of state must be externalized. What matters is classifying which state is the source of truth, which state is merely a cache or temporary data, and what must happen when a process or connection disappears.

## 2. In-process state

In-process state is data that an instance keeps in its own memory. Example:

```typescript
const sessions = new Map();

function addToCart(sessionId, itemId) {
  const session = sessions.get(sessionId);
  if (!session) throw new Error("Session not found");
  session.cartItems.push(itemId);
}
```

This snippet illustrates an in-RAM session map. It works when every request for a session always goes to the same process and the process has not restarted. However, if the load balancer routes the next request to a different Pod, that Pod does not have this map. If Pod A is replaced, the session in RAM is lost.

### 2.1. Characteristics

- Accessed directly within the process, typically with low latency.
- No network round-trip to a state store required.
- Useful for temporary data, caches, memoization, and single-request state.
- Not automatically shared across processes or Pods.
- Usually lost when the process restarts, the container is replaced, or the node fails.
- Can increase memory pressure, garbage collection overhead, and OOM risk.
- Requires handling race conditions if multiple threads/coroutines access it concurrently.

### 2.2. When is in-process state appropriate?

- Data needed only for the lifetime of a single request.
- Caches that can be regenerated where losing the cache does not corrupt business logic.
- Intermediate computation results that do not need to be shared.
- Local counters/metrics that are aggregated later.
- Connection objects or buffers that only have meaning inside the process owning the socket.
- A worker processing a message and needing temporary variables for that execution.

A single Pod's RAM should not be used as the sole source for critical business data if the system needs to survive restarts, horizontal scaling, or rollouts.

### 2.3. Risks in a multi-replica environment

Suppose there are three Pods:

```text
                 Load Balancer
                /      |      \
              Pod A   Pod B   Pod C
              RAM A   RAM B   RAM C
              S1      (none)  (none)
```

Session S1 is created on Pod A. The next request arriving at Pod B will not find S1. Common symptoms include:

- Users being logged out randomly.
- Shopping carts or multi-step wizards losing progress between steps.
- Request rate-limit counters differing on each Pod.
- One request seeing a "processed" state while another sees "unprocessed".
- Canary/Blue-Green losing state when traffic shifts to another pool.

This is a state ownership design flaw, not a random load balancer bug.

## 3. Externalized state

Externalized state is stored in a system whose lifecycle and access address are independent of the application process. Replicas can read/write the same state according to defined permissions and contracts.

Example using Redis as a session store:

```typescript
async function addToCart(sessionId, itemId) {
  const key = "session:" + sessionId + ":cart";
  await redis.rPush(key, itemId);
  await redis.expire(key, 1800);
}

async function getCart(sessionId) {
  const key = "session:" + sessionId + ":cart";
  return redis.lRange(key, 0, -1);
}
```

This example illustrates how multiple Pods can access the same session store. In a real application, you must design keys, TTL, atomic operations, access control, error handling, and consistent TTL renewal.

### 3.1. Common types of external services

| Storage | Suitable state | Characteristics to evaluate |
| --- | --- | --- |
| Relational database | Orders, profiles, business state requiring transactions | Durability, transactions, locking, schema migration, connection pool |
| Redis/key-value store | Sessions, caches, rate limits, ephemeral coordination | TTL, eviction, persistence, replication, failover, memory limits |
| Distributed cache | Cache shared across multiple replicas | Consistency, invalidation, stale data, cache stampede |
| Object storage | Files, artifacts, large payloads, snapshots | Durability, access control, versioning, lifecycle, latency |
| Message broker | Pending work, events, retry state | Ack/offset, retention, ordering, redelivery, DLQ |
| Coordination service | Leases, leader election, distributed locks | Lease expiry, fencing, quorum, consistency |

Not every external store provides the same durability. Redis can be configured to hold data in RAM only with persistence disabled; caches can experience eviction. A message broker may retain messages based on retention policies rather than indefinitely. You must choose durability/consistency according to the purpose of the state.

### 3.2. Benefits

- Multiple replicas can share state.
- Pod restarts/replacements do not necessarily lose sessions or data.
- Easier horizontal scaling because requests can reach any instance.
- Can be backed up, replicated, audited, and lifecycle-managed independently of the application.
- Blue-Green/Canary can read shared state concurrently if schemas are compatible.

### 3.3. Costs and risks

- Adds network latency and external dependencies.
- The state store can become a bottleneck or single point of failure if poorly designed.
- Must handle timeouts, retries, connection pools, and circuit breakers.
- Concurrent writes from multiple replicas create concurrency/race conditions.
- Caches can become stale; replication can lag.
- Requires managing credentials, encryption, access policies, and sensitive data.
- Schema/store migrations can affect multiple versions simultaneously.

Externalizing state shifts responsibility from process memory to a distributed system; it does not automatically solve concurrency, consistency, or durability.

## 4. Classifying state before choosing where to store it

Before choosing a solution, classify state by value and lifecycle:

| State type | Examples | Common suitable storage | Can it be lost on restart? |
| --- | --- | --- | --- |
| Request-local | Intermediate variables, parse results | Request/process RAM | Yes |
| Regenerable cache | Product lookup cache | Local cache or shared cache | Usually yes |
| User session | Login state, cart draft, wizard progress | Session store or token by design | Should not be lost unexpectedly if UX requires persistence |
| Business state | Orders, payments, invoices | Database/transactional store | No |
| Connection state | TCP socket, WebSocket, gRPC stream | Socket owned by process; recovery state can be stored externally | Connection is usually lost; resume state can be kept |
| Work coordination | Leases, leader, locks, job ownership | Coordination store/broker with appropriate semantics | Must have expiration and recovery mechanisms |
| Job progress | Checkpoints, offsets, retry counts | Broker, database, or checkpoint store | Depends on semantics; must not be lost silently |

Some data may have multiple copies. For example, the database is the source of truth and Redis is a cache; if Redis is lost, the application can rebuild it from the database. In such cases, clearly specify which copy is the canonical source and how invalidation works.

## 5. What is a session and where should it be stored?

A session is state associated with a sequence of interactions by a user or client. Examples:

- User is authenticated and the session is still valid.
- Unchecked-out shopping cart.
- Current step in a multi-step workflow.
- Language or temporary preferences.
- CSRF state or session metadata.

There are two common models:

### 5.1. Server-side session

The client holds a session identifier (usually in a protected cookie). The server uses the ID to look up session data in a store.

```text
Browser
  |
  | Cookie: session_id (opaque identifier)
  v
Load Balancer
  |
  +----> Pod A ----+
  |                |
  +----> Pod B ----+----> Shared Session Store
  |                |
  +----> Pod C ----+
```

Advantages:

- Centralized session revocation by deleting or marking the session.
- Can store larger state than a cookie.
- Replicas share the session.
- Avoids sending the full state on every request.

Limitations:

- Every request needs to access the session store or cache.
- Store failures can impact logins and workflows.
- Requires TTL, cleanup, ID rotation, and session fixation protection.
- Must control race conditions when concurrent requests update the same session.

### 5.2. Client-side token

Some systems use signed tokens, such as JWTs, containing the claims needed for the server to authenticate without querying a session store on every request.

Advantages:

- Can be verified locally using a key.
- Reduces read dependency on a session store per request.
- Easy to serve across multiple replicas if keys and policies are synchronized.

Limitations:

- Difficult to revoke immediately before token expiration without a denylist/introspection.
- Tokens can be stolen; storage, transport, expiry, and rotation must be protected.
- Claims can become stale after roles/permissions change.
- Large tokens increase header/request size.
- Sensitive data should not be placed in the payload just because the token is signed; signing protects integrity, not confidentiality.

### 5.3. Choosing a session model

| Requirement | Direction to consider |
| --- | --- |
| Need immediate logout/revocation | Server-side session or token combined with revocation/introspection |
| Need multiple replicas to share login state | Shared session store or appropriately designed token |
| Need near-real-time permission updates | Store/policy lookup with short cache TTL and invalidation |
| Session contains large workflow state | Server-side store; keep only the ID on the client |
| Stateless service with rarely changing claims | Signed short-lived token with clear rotation and policy |

There is no single right choice for every application. Consider the threat model, revocation requirements, latency, fault tolerance, and user experience.

## 6. Session stores must have clear semantics

Simply moving sessions into Redis or a database is not enough. You must define:

- **Session ID:** sufficiently random, free of PII, and unpredictable.
- **TTL/idle timeout:** expires after a period of inactivity.
- **Absolute lifetime:** caps the total lifetime of a session even if renewed.
- **Renewal:** extends lifetime when the user is active, but not indefinitely.
- **Rotation:** replaces the session ID after login, privilege escalation, or sensitive events.
- **Revocation:** logout, token/session revocation, user disablement.
- **Concurrency:** two requests modifying the same session concurrently must avoid overwriting and losing data.
- **Serialization:** versioned session schema so multiple app versions can read it.
- **Failure policy:** on store timeout, allow, deny, or use a valid cache?

### 6.1. Race conditions when updating a session

Suppose two requests concurrently read a cart containing 1 item:

```text
Request A reads cart = [item-1]
Request B reads cart = [item-1]
Request A adds item-2 -> writes [item-1, item-2]
Request B adds item-3 -> writes [item-1, item-3]
```

The final result loses `item-2`. You can use atomic operations, transactions, optimistic locking/versioning, compare-and-set, or suitable data structures to prevent lost updates.

Avoid serializing the entire session and overwriting it on every request if concurrent requests may update the same session.

### 6.2. TTL and renewal

Idle timeout and absolute timeout solve two different goals:

- Idle timeout terminates sessions that are no longer active.
- Absolute timeout limits the total duration a session exists, even if continuously renewed.

TTL renewal must avoid race conditions and must not extend a revoked session. When a session expires, the client needs a re-login flow or safe operation recovery.

## 7. Connection state differs from session state

Sessions and connections are often confused as one:

- **Session state** describes the logical state of a user/working session, which can be stored in a database or session store.
- **Connection state** describes an active network connection, such as a TCP socket, TLS state, HTTP/2 stream, WebSocket, or gRPC stream.

An open TCP socket belongs to the process and node owning that connection. You cannot transfer an intact socket from Pod A to Pod B simply by writing a record to Redis.

When a Pod is replaced:

- Existing connections may be closed.
- The client needs to reconnect.
- The application can restore logical session state from the external store.
- For streams, the application may need a cursor/sequence number to resume from a safe position.

Example: a user is viewing real-time data over WebSocket. When Pod A restarts, the WebSocket is lost. Pod B can re-authenticate the session and resume from the saved event sequence, but it cannot take over the old socket.

### 7.1. Classification by protocol

| Protocol | State tied to connection | Handling during rollout |
| --- | --- | --- |
| HTTP/1.1 keep-alive | TCP/TLS connection and in-flight request | Drain, close keep-alive, client reconnects |
| HTTP/2 | Connection and multiple streams | Send GOAWAY, finish streams within deadline |
| gRPC streaming | HTTP/2 stream, application state | Graceful stop, client reconnects/resumes per protocol |
| WebSocket | Bidirectional socket and subscriptions | Send close frame, client reconnects and re-subscribes |
| Custom TCP protocol | Socket and protocol state | Design explicit handshake/reconnect/resume |

### 7.2. Resume instead of trying to hold onto sockets

If the application needs to continue work after reconnecting, store recoverable state:

- User/session identity.
- Subscription/topic.
- Last acknowledged event sequence or cursor.
- Workflow checkpoint.
- Idempotency key for retried operations.
- Protocol/state version.

When the client reconnects, the server re-authenticates, checks permissions, and resumes from a valid checkpoint. Never trust a client-supplied cursor without verifying that it belongs to the user/session and does not exceed permitted data.

## 8. Sticky sessions do not replace externalized state

Sticky sessions (session affinity) attempt to route requests from a client to the same backend for a period of time. They can reduce errors while an application still holds state in RAM, but they do not fully solve the problem:

- Pods can restart, reschedule, or scale down.
- Nodes can lose connectivity.
- Client IPs can change or multiple users can share a NAT.
- Canary/Blue-Green can route to a different pool.
- Traffic can be routed to another region during failover.
- A single Pod can become overloaded from holding too many sessions.

Sticky sessions are a temporary routing/compatibility optimization, not durable state storage.

Kubernetes Service supports `sessionAffinity: ClientIP` in some cases, but affinity is based on client IP rather than user identity and does not guarantee session survival when an endpoint disappears.

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-web
  namespace: production
spec:
  sessionAffinity: ClientIP
  selector:
    app: legacy-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

This manifest only demonstrates IP-based affinity. When a Pod is replaced, the client may be sent to another Pod and the old RAM state is gone. Do not rely on this configuration to guarantee logins/sessions will not be lost.

## 9. Impact on Recreate, Rolling Update, Blue-Green, and Canary

Where state is stored determines how easily a deployment strategy can shift requests between instances.

| Strategy | If session/state is only in RAM | If session/state is externalized |
| --- | --- | --- |
| Recreate | Stopping instances can lose sessions and connections; users must re-login/retry | Session/business state can survive restarts; connections still need to reconnect |
| Rolling Update | Requests routed to new Pods may miss old sessions; multiple versions hold separate state | Pods read from a shared state store; schema compatibility between versions is required |
| Blue-Green | Users switching from Blue to Green may lose state or create two diverging state copies | Both pools can share state if contracts are compatible |
| Canary | A user may hit a Canary Pod lacking state created on Stable | Cohorts can move between replicas/versions if the state store is compatible |

### 9.1. Recreate

If critical state lives only in RAM, Recreate usually causes state loss when the process stops. With externalized state, the new application version can read back sessions or business data, though open connections and data compatibility must still be handled.

### 9.2. Rolling Update

During a rollout, old and new Pods run concurrently. If each Pod maintains its own session map, the same user can experience inconsistent behavior depending on which Pod serves them. An external session store enables sharing state, but the session schema must be compatible with both versions.

### 9.3. Blue-Green

Blue and Green can access the same session store. This allows traffic cutover without losing sessions, but it also creates a phase where two versions read/write the same data. If Green changes the format or semantics, Blue might fail to read state written by Green after a rollback.

### 9.4. Canary

If Canary uses the same external store, verify that both versions can read/write the same session schema. If using a separate store, a user switching cohorts might not see previously created sessions. Only use a separate store when there is a migration/copy mechanism and clear rules for the source of truth.

## 10. Designing multi-version compatible state schemas

When multiple versions run concurrently, externalized state becomes a shared contract. Manage the schema like an API:

- Add new fields as optional before requiring them.
- Keep old parsers during the compatibility window.
- Do not silently change semantics.
- Version payloads when needed.
- Use expand-migrate-contract.
- Only remove old fields after all consumers/instances have migrated.

Example session schema:

```json
{
  "schema_version": 2,
  "user_id": "user-1001",
  "created_at": "2026-11-30T08:00:00Z",
  "expires_at": "2026-11-30T09:00:00Z",
  "cart": {
    "items": ["item-1", "item-2"]
  },
  "preferences": {
    "locale": "vi-VN"
  }
}
```

During the transition period, the new version can read v1 and v2 schemas; if it writes v2, the old version must still understand the necessary data within the rollback window. If compatibility cannot be preserved, you must have an adapter, controlled dual-read, or an explicit decision not to allow rolling back to the old binary after data migration.

### 10.1. Expand-migrate-contract for sessions

1. **Expand:** add new optional fields while keeping old fields.
2. **Deploy compatible code:** the old version is unaffected; the new version reads both.
3. **Migrate:** gradually update sessions as users are active or run controlled batch jobs.
4. **Observe:** measure sessions still using the old schema and deserialization errors.
5. **Contract:** remove old fields/parsers only after the compatibility and rollback windows expire.

Sessions usually have a TTL, so you can wait for old sessions to expire naturally instead of migrating all of them. However, check long-lived sessions, inactive users, and absolute lifetimes.

## 11. External state and consistency

Multiple Pods reading/writing the same store introduces distributed systems challenges:

- Two requests updating concurrently.
- Pod caches out of sync.
- Database read replicas having replication lag.
- One Pod finishes writing, but another Pod does not see the data yet.
- Retries after a timeout executing the same operation twice.

Choose consistency based on business requirements:

| Requirement | Design approach |
| --- | --- |
| Orders/payments must not lose updates | Transactions, constraints, optimistic/pessimistic locking |
| Session preferences can tolerate very brief staleness | Cache TTL and invalidation |
| System-wide rate limiting | Atomic counter/script or dedicated rate-limit service |
| Job ownership | Lease/lock with expiry and fencing token |
| Event progress | Broker offset/ack and idempotent processing |
| Regenerable data cache | Eventual consistency with clear staleness bounds |

Do not use a simple distributed lock without a fencing token for long-running work. A worker might think it still holds the lease after the lease has expired and another worker has claimed ownership. Monotonically increasing fencing tokens allow the target system to reject operations from the old owner.

## 12. Local cache vs. shared cache

Caches can reside in each Pod's RAM or in a shared service:

| Type | Advantages | Risks |
| --- | --- | --- |
| Local in-process cache | Fast, no network hop | Each Pod has its own copy; inconsistent staleness; lost on restart |
| Shared cache | Shared across Pods; easier to coordinate invalidation | Adds latency/dependency; can become a bottleneck |
| L1 + L2 | Fast L1, shared L2 | Requires TTL/invalidation; can be briefly stale |

If a cache is a copy of the database, losing the cache must not lose canonical data. If the cache holds the sole copy of data, it is actually a state store and needs appropriate durability/backup/consistency—it should not simply be called a cache.

### 12.1. Cache stampede during rollout

During a rollout or simultaneous restart, local caches can be empty across many Pods. All Pods query the database at once to rebuild their caches, creating a cache stampede and causing overload.

Mitigations:

- Jitter TTLs so keys do not expire simultaneously.
- In-process request coalescing/singleflight.
- Limit concurrency when warming caches.
- Stale-while-revalidate if business rules allow.
- Pre-warm caches in waves.
- Limit rollout surge so too many cold Pods are not created at once.

## 13. Securing state and sessions

Externalized state often contains sensitive data or tokens. You should:

- Store only necessary data; never store plaintext passwords or unnecessary secrets.
- Encrypt in transit and at rest as required.
- Use dedicated access policies/credentials per service.
- Never expose session IDs in URLs, logs, or metric labels.
- Configure cookies with `Secure`, `HttpOnly`, `SameSite`, and appropriate domain/path.
- Rotate session IDs after login and privilege escalation to mitigate session fixation.
- Include CSRF protection when using cookies sent automatically with requests.
- Set appropriate TTL, revocation, and auditing.
- Never trust client-modified session/context; enforce server-side authentication and authorization.

If the session store is compromised, attackers can hijack login sessions. Therefore, session IDs must be sufficiently random, unpredictable, protected like credentials, and revocable.

## 14. Graceful shutdown and connection draining on Kubernetes

Kubernetes can send SIGTERM when a Pod is deleted or rolled out. The application needs to coordinate:

1. Switch readiness to false to stop receiving new work.
2. Wait for routing/EndpointSlice/load balancer updates.
3. Stop accepting new requests or connections.
4. Complete in-flight requests/streams within a deadline.
5. Close connection pools and resources.
6. Exit before `terminationGracePeriodSeconds` expires; if exceeded, the process may receive SIGKILL.

Example manifest for an HTTP service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: account-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: account-api
  template:
    metadata:
      labels:
        app: account-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/team/account-api:4.1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
```

`/internal/drain` is an application-implemented endpoint, not a built-in Kubernetes endpoint. It must transition internal state to DRAINING, set readiness to false, and stop accepting new requests. The `preStop` hook consumes part of the grace period rather than adding extra time on top of it. Align it with load balancer propagation times and timeouts.

For WebSocket/gRPC streams, drain time can be longer than for regular HTTP requests. Cap stream age or implement reconnect/resume mechanisms so Pods are not held indefinitely.

## 15. Transitioning state between two versions

During Rolling Update/Blue-Green, two versions may read/write the external store simultaneously. A safe process:

1. Identify state schemas and active versions.
2. Test the new version reading old state.
3. Test the old version reading new state if rollback is needed.
4. Add fields additively.
5. Deploy compatible code to instances.
6. Shift traffic according to strategy.
7. Monitor deserialization errors, conflicts, stale reads, and business invariants.
8. Wait for the rollback window to close.
9. Run contract migration in a separate release.

If the new version writes state that the old version cannot read, treat that as a point of no return for binary rollback unless a transform exists. The plan must explicitly mark when this boundary is crossed and define forward-fix/data recovery options.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing critical sessions in RAM | Sessions lost on Pod restart or when requests hit another Pod | Shared session store or suitable token model |
| Treating sticky sessions as persistence | State lost when backend is replaced | Store canonical state externally; affinity is only an optimization |
| Putting everything in Redis without durability | State lost on failover/restart depending on configuration | Choose persistence/replication/backup per requirements |
| Using an external store without timeouts | Requests hang when the dependency fails | Deadlines, timeouts, circuit breakers, and fallbacks |
| Overwriting the entire session on every request | Lost updates on concurrent requests | Atomic operations, transactions, or version checks |
| Two versions writing incompatible schemas | Rollback cannot read sessions/data | Expand-contract and compatibility testing |
| Assuming external sessions keep WebSockets alive | Connections still drop when Pods stop | Drain, reconnect, and resume protocol |
| Not rotating session IDs after login | Session fixation | Regenerate ID and revoke old session |
| Treating local cache as source of truth | Data diverges across Pods | Define source of truth and invalidation |
| No idempotency on retries | Side effects executed multiple times | Idempotency keys and deduplication |

## 17. Lab exercise: migrating an application from RAM sessions to a shared store

### Context

A web application runs 4 replicas on Kubernetes. Login sessions and shopping carts are stored in an in-RAM `Map` variable in each Pod. The Service uses standard load balancing without session affinity.

When deploying a new version via Rolling Update:

- Some users are forced to log in again.
- Shopping carts disappear when requests route to another Pod.
- New and old Pods hold separate session copies.
- The team wants to move sessions to Redis while retaining the ability to roll back to the old version for 7 days.

### Tasks

1. Explain why sessions are lost and inconsistent.
2. Classify login state, cart state, cache, and connection state.
3. Design an externalized session schema and TTL.
4. Determine how old and new versions can read/write the schema concurrently for 7 days.
5. Choose how to handle open WebSockets when a Pod is replaced.
6. Define the Redis failure policy and what data must be stored in the database.
7. Set up metrics to verify the rollout does not lose sessions.

### Solution hints

The session map lives separately in each Pod's RAM, so requests hitting another Pod do not see the state and restarts lose data. Login state can be stored in a shared session store or a token with appropriate expiry/revocation; unchecked-out carts should be stored in a store with a TTL, while created orders must be persisted in the database as the source of truth. Caches can be regenerated; WebSocket connections cannot be moved across Pods and need close/reconnect and cursor-based resume.

During the rollback window, the session schema needs versioning and must retain old fields. The new version reads v1/v2; if it writes v2, the old version must still understand the necessary state, or the new write path must stay disabled until all old instances are removed. Redis needs timeouts, failover, and persistence per requirements; when the store is unreachable, do not silently fall back to creating local RAM sessions, as that reintroduces split-state bugs. You can reject session-dependent operations, use a valid cache within clear bounds, or display a retry error.

Monitor session lookup failures, login redirects, cart restore success, Redis latency/errors, deserialization failures by schema version, and WebSocket reconnect/resume success.

## 18. Pre-deployment checklist

### State classification

- [ ] Distinguished request-local, cache, session, business state, connection state, and coordination state.
- [ ] Identified the source of truth for each type.
- [ ] Critical state does not reside solely in a single Pod's RAM.
- [ ] Cache loss can be regenerated without corrupting business data.

### Sessions and connections

- [ ] Session IDs are random, protected, and have TTL/absolute lifetime.
- [ ] Rotation, revocation, and concurrency policies are in place.
- [ ] Cookies/tokens are configured and stored securely.
- [ ] Connections have graceful drain and reconnect/resume plans.
- [ ] Sticky sessions are not treated as a persistence mechanism.

### External store

- [ ] Durability, replication, failover, and eviction match the state type.
- [ ] Timeouts, retries, circuit breakers, and fallbacks are defined.
- [ ] Access policies, encryption, and auditing are configured.
- [ ] Schemas are versioned and compatible across old/new versions.
- [ ] Race conditions, idempotency, and consistency are handled.

### Deployment

- [ ] Rolling/Blue-Green/Canary tested with two versions accessing state concurrently.
- [ ] Readiness, SIGTERM, preStop, and grace period are aligned.
- [ ] In-flight requests/streams are drained or resumed.
- [ ] Rollback window has compatibility tests.
- [ ] Metrics exist per Pod/version and for the session store.

## Takeaways

In-process state is fast and simple, but it is tied to a single process's lifecycle, is not automatically shared across replicas, and can be lost on Pod restarts. Externalized state lets multiple instances share data and preserve state across deployments, but it requires designing durability, consistency, concurrency, timeouts, security, and schema compatibility.

Logical sessions can be stored externally; open TCP/WebSocket/gRPC sockets cannot be moved intact to another Pod. During rollouts, drain connections and design reconnect/resume. Sticky sessions only help preserve routing for a period of time—they do not replace persistence. Classifying state, defining the source of truth, and testing concurrent multi-version access form the foundation for safe deployments.
