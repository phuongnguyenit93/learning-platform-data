# Evaluating Sticky Sessions and Cross-Version Session Portability

## 1. Why do sticky sessions matter when deploying a new version?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resource usage, and risk level. When multiple versions run concurrently during a transition phase, a single user's requests can land on different Pods or clusters. If the application stores session state in each instance's memory, shifting requests can lose state or cause inconsistent behavior.

A **sticky session** (session affinity) is a mechanism that attempts to direct subsequent requests from the same user or session to the same backend for a period of time. This mechanism is commonly used when an application holds local state, but it can also be used to keep a group of users consistently on one version when running Canary or Blue-Green.

Sticky sessions are not a session storage solution. They only help route requests to a specific destination. If a Pod is deleted, a node fails, or a backend becomes unavailable, session data residing in that backend's memory can still be lost. Conversely, an application using a shared session store or a stateless design can shift requests across Pods without needing affinity.

This lesson focuses on evaluating sticky sessions and migrating sessions across versions in the following scenarios:

- Rolling Update with old and new Pods running concurrently.
- Blue-Green shifting traffic from the old pool to the new pool.
- Canary where only a cohort of users uses the candidate.
- Pods or nodes needing to drain, scale down, or be replaced.
- Changes to session format, cookies, tokens, or data in Redis.
- Users holding WebSockets or long-lived connections during a release.

After this lesson, learners will be able to:

1. Distinguish session affinity from session state and connection stickiness.
2. Compare affinity by cookie, source IP, header, hash, and connection.
3. Evaluate the benefits, limitations, and risks of sticky sessions.
4. Design a shared session store or stateless token to support backend switching.
5. Build compatible session contracts between old and new versions.
6. Plan session migration during Rolling Update, Blue-Green, or Canary.
7. Drain connections, handle reconnects, and protect sessions during rollback.
8. Test session continuity on Kubernetes or cloud.

## 2. What is a session and where does state live?

A session represents the interaction state of a user or client over a period of time. Examples:

- A logged-in user with a principal/role.
- Shopping cart or checkout progress.
- Filters, UI preferences, or an in-progress wizard.
- CSRF tokens or nonces tied to the session.
- Multi-step workflow state.
- Subscriptions and cursors of a real-time connection.

Three components must be distinguished:

- **Session identifier:** an ID sent by the client in a cookie or header so the server can look up the session.
- **Session state:** the actual data associated with the session.
- **Routing affinity:** the rule that selects a backend for requests carrying that session identifier.

A cookie may hold a session ID without necessarily containing the entire session state. A load balancer's affinity cookie may record a backend name for routing while the application still stores session data in Redis or in memory. These two cookies serve different purposes.

### 2.1. Three common session storage models

| Model | Where state is stored | How requests locate state | Cross-backend portability |
|---|---|---|---|
| In-memory session | Pod/instance memory | Affinity routes requests back to the same instance | Low; lost if instance fails or is replaced |
| Centralized session store | Redis, database, or shared store | Any Pod looks up state by session ID | High if versions understand the same schema |
| Stateless token | Client holds signed/encrypted token | Each Pod verifies the token independently | High if keys and claims are compatible |

A hybrid model is also common: a token carries identity and basic permissions, while frequently changing state is stored in Redis. This reduces lookup load while still allowing server-side revocation and state updates.

### 2.2. Session lifecycle

A session typically moves through these states:

1. Created after authentication or starting a workflow.
2. Renewed as the user remains active.
3. Read and updated across multiple requests.
4. Possibly rotated after login, permission changes, or security events.
5. Expired via idle timeout or absolute lifetime.
6. Revoked on logout, password reset, or detected risk.

When migrating versions, these rules must remain consistent. For example, if a new version changes how idle timeout is calculated while the old version is still running, the same session might be treated as expired on one Pod yet still valid on another.

## 3. What problems do sticky sessions solve?

### 3.1. Keeping local state on the same instance

If Pod A holds user U's session in memory, U's next request needs to be routed to Pod A to find that state. If the request goes to Pod B, Pod B lacks that session and may prompt for re-login or create new state.

Sticky sessions help avoid this situation by binding a user/session to a backend.

### 3.2. Keeping cohorts stable in Canary

Sticky routing can keep a user consistently on stable or candidate during an experiment. This helps when multi-step experiences require consistency, such as:

- A user starting checkout on candidate completes subsequent steps on candidate as well.
- A tenant assigned to a new ring continues using the same release.
- Feature flags remain enabled for a cohort throughout the session.

However, to maintain cohorts, use stable assignment by user or tenant and a reliable routing policy. Pod-level cookie affinity does not necessarily guarantee a user stays on the same release when Pods are replaced or pools change.

### 3.3. Reducing state lookup overhead

For some legacy applications, state may be kept in memory or a local cache. Affinity reduces how often state must move between instances. In return, the application depends on a specific backend and becomes harder to scale or fail over.

## 4. Types of sticky sessions

### 4.1. Load balancer cookie affinity

The load balancer or ingress issues a cookie identifying the backend. Subsequent requests carrying this cookie are routed to the selected backend.

Advantages:

- Independent of source IP.
- Can distribute users behind NAT across multiple backends.
- Easy to keep a user on the same Pod for a period of time.
- May support weighted backends or target groups depending on the platform.

Limitations:

- Cookies can expire or be cleared.
- Clients that do not support cookies may not retain affinity.
- If a Pod is deleted, the designated backend no longer exists; the load balancer must have fallback behavior.
- Affinity cookies do not carry application session state.
- Cookies can pin users to an old version longer than intended.
- Mechanisms and behavior when a target is unhealthy depend on the load balancer/controller.

Verify whether gateway-issued cookies are signed or tamper-protected, what their lifetime is, and what happens when a backend becomes unhealthy.

### 4.2. Source IP affinity

The load balancer uses the source IP to pick a backend. Requests from the same IP tend to land on the same Pod.

Advantages:

- Does not require cookies.
- Can operate at Layer 4 or Service level.
- Useful for clients that do not persist cookies.

Limitations:

- Multiple users behind the same NAT/proxy may be funneled into a single Pod.
- A single user changing networks or IPs may land on a different backend.
- IPv6 privacy addresses, mobile networks, and proxies can cause IPs to change.
- Does not accurately represent a user or session.
- Easily causes load imbalance.

Source IP affinity suits certain stable network environments, but IP addresses must never be treated as user identities or authorization mechanisms.

### 4.3. Consistent hashing affinity

The router hashes a key such as user ID, tenant ID, or session ID to select a backend. Consistent hashing reduces the number of keys that must be remapped when the backend count changes compared to simple modulo hashing.

Advantages:

- No separate backend cookie needed if the key is already in the request.
- Can keep cohorts or tenants on the same shard/backend.
- Can reduce remapping when adding or removing backends.
- Useful for cache locality and certain stateful workloads.

Limitations:

- Keys must be stable and trustworthy.
- Adding/removing backends can still move a fraction of keys.
- Hashing does not ensure the backend retains state if a Pod restarts.
- A high-traffic tenant can create a hot shard.
- If the key is client-supplied and unauthenticated, users can deliberately manipulate routing.

For critical session data, consistent hashing should be paired with a resilient or replicated state store; it does not replace backup/replication.

### 4.4. Header or token affinity

The gateway can read an authenticated user ID, tenant ID, or cohort claim inside a token to choose a backend. This is useful when routing by tenant ring or Canary cohort.

Use only claims from verified tokens or gateway-generated context. Do not trust client-sent headers such as `X-User-ID`, `X-Tenant-ID`, or `X-Release-Track` directly unless authenticated and bound to identity.

### 4.5. Connection stickiness

A TCP or HTTP/2 connection can be pinned to an upstream. Requests or streams on that connection continue going to the same backend.

This differs from cookie affinity:

- Cookie affinity can keep a user on a backend across multiple connections.
- Connection stickiness keeps one connection on a backend, but the user can open a new connection and be routed to a different backend.
- WebSockets are typically pinned to a backend from handshake until the connection closes.
- A gRPC channel can keep an HTTP/2 connection open for a long time and send many RPCs over it.

Do not assume connection stickiness automatically keeps a user's entire session on the same release if the client opens multiple connections or the gateway picks different backends.

## 5. Sticky sessions and shared session stores

### 5.1. When should affinity dependency be removed?

If every Pod can read/write the same session store, requests can move to another Pod and still find state. Affinity is then no longer required to preserve session data, though it may still be used to preserve cohorts or locality.

A centralized session store is usually suitable when:

- Horizontal scaling is needed.
- Pods are frequently replaced.
- Using Rolling Updates or autoscaling.
- Failover is needed when an instance fails.
- Multiple services or versions need to read the same session.
- Running Canary deployments where users can switch backends per request.

### 5.2. Choosing a store

| Store | Advantages | Operational considerations |
|---|---|---|
| Redis | Low latency, TTL, atomic operations, ideal for frequently changing sessions | Persistence, replication, eviction, failover, memory, and networking |
| Database | Durability and flexible querying | Read/write load, locking, connection pools, and expired session cleanup |
| Distributed cache | Can share state across multiple nodes | Consistency, eviction, and recoverability depend on the product |
| Encrypted client token | No lookup needed for state inside token | Revocation, key rotation, token size, and stale data |

Session stores need TTL policies, size limits, encryption in transit/at rest as required, access control, and session deletion workflows. Avoid storing unnecessary credentials or sensitive data.

### 5.3. Race conditions when multiple Pods update the same session

When concurrent requests from the same user hit Pod A and Pod B, both can read the same session version and overwrite each other.

Example:

1. Pod A reads cart version 4.
2. Pod B also reads cart version 4.
3. Pod A adds item X and writes version 5.
4. Pod B adds item Y based on version 4 and overwrites version 5.
5. Item X may be lost.

Mitigations depend on business requirements:

- Use atomic operations or transactions.
- Use optimistic locking with version numbers.
- Use compare-and-set.
- Serialize updates by session key.
- Break state into idempotent operations instead of overwriting the whole object.
- Identify which data needs strong consistency and which can accept eventual consistency.

Sticky sessions can reduce the probability of concurrent writes across Pods, but they do not solve concurrency from multiple tabs, devices, or parallel requests.

## 6. Stateless sessions with tokens

### 6.1. How it works

In a stateless model, the server issues a signed or integrity-protected token. The client sends the token on every request. Any Pod can verify the token with a shared key or public key without looking up session state in memory.

JWT is a common format, though not every token is a JWT and JWTs are not automatically encrypted. JWS-format JWT payloads are usually only signed, not confidential; do not put sensitive data in claims if the token can be read by the client.

### 6.2. Advantages and limitations

Advantages:

- No sticky session needed to find in-memory state.
- Easy to scale across Pods/regions if keys and clocks are managed properly.
- Reduces session store lookups.
- Can carry claims for authorization and routing.

Limitations:

- Hard to revoke tokens before expiry without a denylist or version check.
- Claims can become stale when roles/permissions change.
- Large tokens inflate request headers and can exceed proxy limits.
- Key rotation requires an overlap window supporting both old and new keys.
- Clock skew can affect `exp`/`nbf`.
- Unsuitable for frequently mutating state like carts or workflow progress.
- Stolen tokens can be used until expiration or revocation.

### 6.3. Combining tokens and a session store

A common hybrid design:

- Short-lived tokens carry subject, tenant, audience, and expiration.
- The session store holds mutable state, revocation lists, and refresh token families.
- Tokens include a session/version ID for server verification when needed.
- Sensitive permissions are checked server-side against current policy.

This reduces reliance on affinity while retaining logout, revocation, and permission updates.

## 7. Evaluating sticky sessions across deployment strategies

### 7.1. Rolling Update

In a Rolling Update, new Pods are created while old Pods still serve traffic. If a user is pinned to an old Pod:

- The user may continue using the old version until the Pod is drained.
- When the Pod is deleted, affinity cookies may be remapped to a new Pod.
- If state resides only in memory, sessions may be lost when the old Pod terminates.
- With a shared session store, the user can move to a new Pod without keeping affinity.
- If the new session schema is incompatible, requests may fail after remapping.

Define when Pods are removed from routing, drain duration, affinity cookie lifetimes, and behavior when a backend becomes unhealthy.

### 7.2. Blue-Green

Blue-Green maintains two version pools and shifts traffic from the old pool to the new pool.

Sticky sessions can prevent cutover from being truly instantaneous:

- Cookie affinity may keep users on the Blue pool after the router shifts weights to Green.
- Users may open new connections yet still get pinned by the gateway to the old target.
- In-memory sessions on Blue do not exist on Green.
- Open WebSockets or gRPC streams may continue hitting Blue until drained or timed out.

If a fast cutover is needed, plan affinity cookie expiration/rotation, connection draining, and state migration. Do not delete Blue as soon as new traffic weight hits 100% if active sessions or connections remain.

### 7.3. Canary

Canary needs a stable group of users or tenants to compare candidate against stable.

You can use:

- Feature flag assignment by user/tenant.
- Signed cohort claims.
- Gateway routing by cohort cookie.
- Consistent hashing on an authenticated identity.

Keep assignment stable during the experiment window. If the same user flips between stable and canary, metrics can be cross-contaminated and multi-step workflows can become inconsistent.

Pod-based sticky sessions are insufficient to hold a cohort if Pods are replaced. Decouple cohort assignment from backend affinity: the user belongs to a treatment, while requests can be handled by any healthy candidate Pod.

### 7.4. Recreate

Recreate stops the old version before starting the new version, which can cause downtime. Sticky sessions do not preserve state if all old instances stop and sessions live only in memory.

Before Recreate, you must:

- Persist sessions to a shared store or support reconnect.
- Allow users to finish/close workflows.
- Announce downtime if needed.
- Verify the new version can read existing sessions.
- Have a session recovery plan or controlled re-authentication prompt.

## 8. Session compatibility between old and new versions

### 8.1. Sessions are also a data contract

Sessions may be serialized as JSON, binary, or cache objects. When a new version changes the structure, the old version may fail to read the new data.

For example, V1 stores:

~~~json
{
  "userId": "u-100",
  "cartItems": ["p-1", "p-2"],
  "expiresAt": "2026-11-30T12:00:00Z"
}
~~~

V2 replaces `cartItems` with a structure containing quantities:

~~~json
{
  "userId": "u-100",
  "cart": [
    {"productId": "p-1", "quantity": 1},
    {"productId": "p-2", "quantity": 2}
  ],
  "expiresAt": "2026-11-30T12:00:00Z",
  "schemaVersion": 2
}
~~~

If V2 writes a V2 session into Redis and then rolls back to V1, V1 code may not find `cartItems` and lose the cart in application logic. A binary rollback does not revert session objects already written in the new schema.

### 8.2. Versioning session payloads

You can add a `schemaVersion` field or namespace keys by version:

~~~json
{
  "schemaVersion": 2,
  "subject": "u-100",
  "tenantId": "t-42",
  "issuedAt": "2026-11-30T10:00:00Z",
  "expiresAt": "2026-11-30T12:00:00Z",
  "state": {
    "cart": [
      {"productId": "p-1", "quantity": 1}
    ]
  }
}
~~~

When reading a session:

1. Determine `schemaVersion`.
2. Check that the version is supported.
3. Deserialize according to the corresponding schema.
4. Upcast to the current internal model if a converter exists.
5. Validate data and permissions.
6. Write back in the new schema only after successful conversion.

Do not assume every session lacking `schemaVersion` is the current version. You may define missing-field legacy sessions as V1, but this must be documented and tested.

### 8.3. Expand–migrate–contract for sessions

A safe progression:

1. **Expand:** V2 adds a reader supporting V1 and V2 sessions; does not write the new format yet.
2. **Bridge:** V2 reads V1, converts to the new internal model, and writes a compatible format.
3. **Migrate:** convert active sessions via lazy migration on user access or controlled batch migration.
4. **Observe:** measure remaining V1 sessions, conversion errors, and unconvertible sessions.
5. **Contract:** stop reading V1 only after the maximum session lifetime expires and no V1 consumers/instances remain.

If rollback may be needed during the bridge phase, V2 should continue writing a format V1 can read or provide a tested reverse converter. Otherwise, keep the V1 reader/writer path until the rollback window closes.

### 8.4. Dual-read and dual-write

Dual-read lets new code read both old and new formats. It is generally lower risk than dual-write.

Dual-write writes the same state in two formats, which can drift if one write succeeds and the other fails. If you must dual-write:

- Use transactions or atomic mechanisms supported by the store.
- Write a version/sequence to detect which copy is newer.
- Have reconciliation to repair divergence.
- Define a single source of truth.
- Avoid having two versions write the same session in two schemas without coordination.

A common strategy is single-write in a broadly compatible schema, then switching the read path; only after the rollback window closes do you switch exclusively to the new schema.

## 9. Cookies, tokens, and session security

Sticky sessions and session migration can directly impact security. Both session identifiers and routing decisions must be protected.

### 9.1. Application cookies

For cookies containing a session ID, typically review:

- `Secure`: transmitted only over HTTPS.
- `HttpOnly`: client-side JavaScript cannot read the cookie.
- `SameSite`: mitigates certain cross-site cookie submission risks; choose `Lax`/`Strict`/`None` per auth flow.
- `Path` and `Domain`: restrict cookie transmission scope.
- Expiration: distinguish idle timeout from absolute lifetime.
- Rotation: change session ID after login or significant privilege changes.

Session cookies should have high entropy, contain no sensitive info directly, and never serve as proof of authorization without server-side session verification.

### 9.2. Session fixation and hijacking

Session fixation occurs when an attacker tricks a victim into using a session ID known to the attacker. Rotate the session ID after authentication or privilege escalation.

Session hijacking occurs when a session token/cookie is stolen. Mitigations include HTTPS, appropriate `Secure`/`HttpOnly`/`SameSite` flags, reasonable lifetimes, anomaly detection, and revocation when needed.

Never grant access rights based solely on a load balancer affinity cookie. Routing cookies only indicate a backend; they do not prove user authorization.

### 9.3. Token and key rotation

If tokens are signed with keys, old and new versions must support key overlap during transitions:

1. Issue new tokens with the new key.
2. Verifying versions accept both new and old keys during the overlap period.
3. Monitor tokens still using the old key.
4. Wait for old tokens to expire or be revoked.
5. Remove the old key from verifiers after the support window ends.

If rolling back to a binary that only knows the old key while new tokens have already been issued with the new key, users may be logged out or fail authentication. Verify key compatibility before enabling new tokens.

### 9.4. Do not put sensitive data in routing keys

Do not use email addresses, phone numbers, or raw tokens as routing keys or metric labels. Use internal identifiers or properly pseudonymized values. Avoid logging cookies, authorization headers, and session payloads.

## 10. Sessions, feature flags, and ring assignment

Session affinity is often misused in place of feature flag assignment. Keep these concerns separate:

- **Feature flag/cohort assignment:** decides which feature/version a user or tenant sees.
- **Backend affinity:** decides which instance handles a request.
- **Session store:** persists interaction state.
- **Authorization:** decides what a user is allowed to do.

For example, user U belongs to Canary cohort B. All of U's requests must receive behavior B, but they can be handled by any healthy candidate Pod. There is no need to pin U to a single Pod if sessions are stored in a shared store.

Conversely, if a user belongs to cohort A, the gateway must ensure requests reach the stable path or feature flag A even when old Pods are replaced by new Pods on the same track.

Stable assignment can hash the experiment ID and user ID, store assignments in a flag system, or sign them in claims. Do not randomize per request, as users could switch variants mid-flow.

## 11. Long-lived connections, WebSockets, and gRPC

HTTP request session affinity does not automatically migrate long-lived connections.

### 11.1. WebSocket

WebSockets are typically bound to a backend at handshake time. When routing shifts from stable to candidate, already-open connections remain on the old backend until closed or dropped.

To transition versions:

- Send a reconnect notice before draining.
- Have clients store a cursor or sequence number to resume.
- Close WebSockets gracefully with an appropriate close frame.
- Clients reconnect with exponential backoff and jitter.
- Re-authenticate the session/token on reconnect.
- Restore subscriptions and sync missed messages.

Do not attempt to move an open WebSocket to another Pod simply by changing a Service selector.

### 11.2. gRPC and HTTP/2

A gRPC channel can keep an HTTP/2 connection open for a long time and issue many RPCs. If the connection is pinned to an old Pod, new RPCs on that connection may keep hitting the old Pod even after traffic weights change.

Use graceful shutdown/`GOAWAY`, deadlines, and appropriate retry policies. Streaming RPCs may not transparently retry after messages have been exchanged; applications need checkpoint/resume if business logic requires it.

### 11.3. Session-aware draining

Before stopping a Pod:

1. Mark readiness false to stop receiving new traffic.
2. Give the routing layer time to converge.
3. Stop creating new sessions or local state on the terminating Pod.
4. Flush required state to the session store.
5. Drain active requests and streams.
6. Send reconnect signals to WebSockets or real-time clients.
7. Exit before the termination grace period expires.

Readiness does not automatically close existing connections. The application and proxy must coordinate draining.

## 12. Kubernetes and gateway examples

### 12.1. Kubernetes Service with ClientIP affinity

Kubernetes Service supports `sessionAffinity: ClientIP` for certain source-IP routing scenarios:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-web
spec:
  type: ClusterIP
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
  selector:
    app: legacy-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

This example sets a 10,800-second (3-hour) timeout. This is source-IP affinity at the Service layer; it does not read session cookies, understand user identity, or store state. Multiple users behind the same NAT may be pinned to the same endpoint. Actual behavior also depends on the data plane and cluster configuration.

### 12.2. Services do not route by session cookie

Kubernetes Service selectors pick Pods by label. They do not inspect cookies, JWT claims, or tenant IDs in HTTP requests. To stick by cookie or route by cohort, you need an ingress/gateway/service mesh with that capability or application logic.

Cookie affinity configuration is usually controller-specific. Annotations for one ingress controller are not interchangeable with another. When configuring, verify:

- Cookie name and domain/path.
- TTL or expiration.
- Behavior when a Pod is unhealthy or deleted.
- Weighted backend support.
- Behavior when switching Blue/Green target pools.
- WebSocket/gRPC and connection draining support.
- How the selected backend is logged.

### 12.3. Separating stable and candidate Services

You can create separate Services so a router selects backends by cohort:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-stable
spec:
  selector:
    app: web
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: web-candidate
spec:
  selector:
    app: web
    track: candidate
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

The gateway reads the verified assignment and selects the Service. Stable and candidate Pods can access the same compatible session store. If state lives in memory, switching cohorts or Pods can lose sessions; a separate migration plan is required.

## 13. Decision matrix: should sticky sessions be enabled?

| Condition | Recommendation |
|---|---|
| Session state lives only in memory | Affinity may be needed temporarily; plan to move state to a shared store |
| Shared session store with concurrency control | Affinity is usually unnecessary to preserve sessions |
| Need stable cohorts for A/B or Canary | Use stable assignment by user/tenant; Pod pinning is not strictly required |
| Many clients behind NAT | Avoid source IP affinity if it creates hot backends |
| Backends scale/roll out frequently | Prefer a shared session store or stateless design |
| Long-lived WebSocket/gRPC streams | Requires drain/reconnect; affinity only holds the current connection |
| Multi-region with failover | Session store/token must support cross-region or have a clear locality strategy |
| Immediate logout/revocation required | Pure stateless tokens may be insufficient; requires revocation/version checks |
| Session schema is changing | Use versioning and compatible readers before switching writers |

Sticky sessions are a trade-off. They can reduce complexity in legacy applications, but they increase instance coupling, reduce load balancing uniformity, and complicate version transitions.

## 14. Cross-version session migration plan

A session migration plan should include these phases:

### Phase 1 — Inventory

- List session cookies, tokens, and where state is stored.
- Identify schemas/formats and TTLs.
- List services, workers, and versions reading/writing sessions.
- Identify which sessions contain critical state or sensitive data.
- Measure active session counts and session ages.
- Identify where sticky cookies or source IP affinity are enabled.

### Phase 2 — Compatibility bridge

- New version reads old sessions.
- Keep old fields or provide a converter.
- Add new fields only as optional.
- Keep keys/claims and cookie semantics compatible.
- Run cross-read/write tests between V1 and V2.
- Do not emit the new session format until all required readers support it.

### Phase 3 — Candidate rollout

- Open candidate to a small cohort.
- Keep stable and candidate accessing a compatible session store.
- Monitor deserialization errors, session misses, login redirects, and session resets.
- Verify requests from the same user do not unexpectedly switch cohorts.
- Drain and reconnect long-lived connections when needed.

### Phase 4 — Lazy migration or batch migration

- When a user accesses the service, read the old format and convert to the new model.
- Write back the new `schemaVersion` after successful conversion.
- Use compare-and-set to avoid overwriting concurrent updates.
- For batch migration, include checkpoints, throttling, and resumability.
- Monitor remaining old-format sessions.

### Phase 5 — Contract and closing the rollback window

- Wait for maximum absolute session lifetime to expire or migrate all active sessions.
- Confirm no old version is still reading the old format.
- Verify the rollback window has closed and a recovery plan exists.
- Stop old writers.
- Remove old readers and legacy fields in a separate release.
- Clean up unneeded affinity cookies or policies.

Do not contract based solely on elapsed time since deploy. Observe remaining sessions, active consumers, and open connections.

## 15. Rollback when sessions are already written in the new format

Rolling back the application to V1 can fail if the session store already contains V2 payloads that V1 does not understand.

Before rolling back, answer:

- Can V1 read every active V2 session?
- Does V2 also write old fields or a bridge format?
- Has a reverse converter been tested against realistic data?
- Were new tokens signed with a key V1 knows?
- Are feature flag/cohort assignments kept stable when switching backends?
- Do WebSocket/gRPC connections need drain/reconnect?
- Can we roll forward a compatible reader instead of rolling back to V1?

### 15.1. Options

**Roll back code, keep new session schema:** works if V1 was already designed to read the new schema or the session store retains a compatible format.

**Reverse converter:** use only when V2 sessions can map back to V1 without losing critical data. Test round-trip conversion and identify unrepresentable fields.

**Roll forward:** deploy a patched version that still understands V2 sessions. This is often safer if V2 has already written data that cannot be downgraded.

**Require re-login:** acceptable for some non-critical sessions, but weigh user impact, incomplete workflows, and security policies. Do not use this to mask an uncontrolled state migration.

Never delete Redis keys or flush the entire session store to roll back. Doing so logs out users en masse and destroys active workflows.

## 16. Observability and diagnostics

Monitor both routing and session continuity:

| Category | Metrics/logs | Anomaly signs |
|---|---|---|
| Affinity | Backend chosen, affinity cookie hit/miss | Cookies pinning to draining Pods |
| Session | Session lookup miss, deserialize error, expired session | Users logged out or losing state |
| Version | Requests by release, session schema version | V1 failing to read V2 payloads |
| User experience | Login redirects, checkout restarts, abandoned flows | Sessions reset after cutover |
| Store | Redis latency, eviction, memory, failover | Rising session misses from eviction or store errors |
| Concurrency | Conflicts, CAS retries, version mismatches | Two Pods overwriting state |
| Security | Invalid signatures, token expiry, session rotation | Key mismatch or forged tokens |
| Connection | Active WebSocket/gRPC, drain duration, reconnects | Long connections reset during rollout |

Segment metrics by release, session schema version, route, and ring. Do not record raw session IDs or tokens as labels; use pseudonymized identifiers in controlled logs if needed for investigation.

### 16.1. Common symptoms

| Symptom | Possible cause | Investigation path |
|---|---|---|
| Users logged out after rollout | In-memory sessions or incompatible schema | Check store, version, and deserialization logs |
| Users pinned to old Pods | Affinity cookies still valid or old connection pools | Inspect backend mapping and drain behavior |
| One Pod overloaded | Source IP affinity/NAT or hot tenant | Analyze requests by source/tenant and backend |
| Cart loses items | Concurrent session writes or skewed dual-write | Check versioning, CAS, and transactions |
| Canary cohort flips between requests | Unstable assignment or per-request randomization | Inspect flag key and routing policy |
| New tokens fail verification after rollback | V1 does not know new signing key or claims | Check key overlap and token version |
| WebSockets drop on cutover | Connections still bound to old backend and closed | Check close reason, drain, and resume |
| Session exists in Redis but app reports miss | Key prefix/serialization/namespace changed | Check key format and reader compatibility |

## 17. Lab exercise: migrating sessions from V1 to V2

### Objective

Build a web application with login sessions and shopping carts. V1 stores sessions in the old schema; V2 changes the cart structure. Learners must run stable/candidate concurrently, evaluate sticky sessions, migrate sessions, and rehearse rollback.

### Preparation

- Two application versions V1 and V2 with distinct release IDs.
- A shared Redis or session store.
- A gateway capable of routing stable/candidate and optional cookie affinity.
- Two or more Pods per version.
- A test client with a cookie jar and a script generating concurrent requests.
- Dashboards/logs recording session schema version, backend, session misses, and latency.
- An optional WebSocket endpoint to test drain/reconnect.

### Steps

1. Deploy V1 with session state; log in a user and add two products to the cart.
2. Enable sticky sessions and send multiple requests; verify the user routes to a consistent backend.
3. Gracefully shut down one V1 Pod; observe affinity remapping and whether the session survives or is lost.
4. Move session state to shared Redis; verify two V1 Pods can read the same session.
5. Deploy V2 with a reader supporting both V1 and V2 schemas, without writing the new format yet.
6. Send requests using the same cookie across both V1 and V2 Pods; verify identical session state.
7. Enable Canary for a stable user cohort; confirm users do not switch variants between requests.
8. Let V2 write the V2 schema within the cohort; monitor conversion and session misses.
9. Roll back the route to V1 while Redis still holds V2 sessions; observe the outcome.
10. If V1 cannot read V2, test a converter or roll forward a compatible reader.
11. Open a WebSocket and begin draining a Pod; verify reconnect notifications and session restoration.
12. Summarize session migration success rate, deserialization errors, drain duration, and user impact.

### Results table

| Scenario | Affinity | Session store | Session version | Outcome | Evidence |
|---|---|---|---|---|---|
| V1 steady |  |  | V1 |  |  |
| V1 Pod drained |  |  | V1 |  |  |
| V1 and V2 co-reading |  |  | V1/V2 |  |  |
| Canary writes V2 session |  |  | V2 |  |  |
| Route rolled back to V1 |  |  | V2 |  |  |
| WebSocket reconnect |  |  | V1/V2 |  |  |

### Analysis questions

- How do sticky cookies and session cookies differ in purpose?
- Why can ClientIP affinity funnel multiple users onto one Pod?
- With shared Redis, when are sticky sessions still needed?
- Can V2 write V2 sessions before all V1 Pods are removed?
- When two Pods update the same session, how do you prevent lost updates?
- If tokens are signed with a new key, what conditions does a V1 rollback require?
- Why can WebSockets not automatically switch backends when routing policy changes?
- When should you choose rolling forward over rolling back to an older version?

### Completion criteria

- Can distinguish session ID, session state, and routing affinity.
- Can compare cookie, source IP, consistent hashing, and connection stickiness.
- Demonstrated sessions working across multiple Pods.
- Have a V1/V2 session schema compatibility plan.
- Have telemetry for session misses, deserialization errors, and backend/version.
- Canary assignment is stable per user/tenant.
- Rehearsed rollback while new sessions still exist.
- Drained/reconnected long-lived connections without losing critical workflows.

## 18. Pre-rollout checklist

- [ ] Identified where session state lives and the session lifecycle.
- [ ] Distinguished application cookies from load balancer affinity cookies.
- [ ] Know whether affinity relies on cookies, source IP, hashing, or connections.
- [ ] Evaluated load and hot-backend risks from sticky routing.
- [ ] Tenant/user identities are authenticated before use as routing keys.
- [ ] Session store has appropriate TTL, replication, access control, and capacity.
- [ ] Concurrency control exists for sessions updated by multiple requests.
- [ ] Session payloads have a `schemaVersion` or clear versioning convention.
- [ ] New version reads old sessions.
- [ ] Old version can read new sessions during the rollback window, or a roll-forward plan exists.
- [ ] Key/token rotation has an appropriate overlap period.
- [ ] Feature flag/cohort assignment is stable independently of Pod affinity.
- [ ] Cookies have `Secure`, `HttpOnly`, `SameSite`, and proper lifetimes.
- [ ] Metrics exist for session misses, deserialization errors, login resets, and backend versions.
- [ ] Drain, reconnect, and resume plans exist for WebSocket/gRPC.
- [ ] Tested rollback while new sessions remain in the store.
- [ ] Never flush the session store to handle an ordinary release failure.
- [ ] Defined criteria for ending support for the old session schema.

## 19. Self-assessment

Learners complete the lesson when they can evaluate sticky sessions against the exact problem they solve, point out operational costs, and determine when to move to a shared session store or stateless tokens. Learners must be able to explain why affinity does not guarantee session data survives Pod failures, why session schemas need cross-version compatibility, and why a code rollback may fail to read new sessions.

**Mistakes to avoid:** treating sticky sessions as session storage; using source IP as user identity; enabling affinity to mask stateful design flaws; changing session formats without mixed-version support; dual-writing without consistency control; pinning Canary to Pods instead of stable user assignment; and deleting old backends while WebSockets/gRPC/sessions remain active.

The end result is a clear decision on whether sticky sessions are needed, the right affinity mechanism, where session state lives, the cross-version schema contract, drain/reconnect handling, and rollback conditions. As a result, users can continue their working sessions seamlessly as the system shifts traffic across versions.
