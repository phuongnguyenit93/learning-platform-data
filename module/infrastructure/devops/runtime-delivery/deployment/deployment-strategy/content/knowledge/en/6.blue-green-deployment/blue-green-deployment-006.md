# Handling Long-Lived Connections, Caches, and User Sessions When Switching Environments

**Chapter: Blue-Green Deployment**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` service. Blue-Green deploys a new version in a separate environment, tests Green first, and then switches the service entry point from Blue to Green. This approach enables fast cutover and keeps Blue as a fallback path, but changing routes does not automatically migrate open connections, login sessions, or user cache data.

To switch environments safely, you must handle four layers of state simultaneously: **existing network connections, user sessions, caches, and shared data**. If you only update a Kubernetes Service selector or load balancer upstream, new requests may go to Green while old connections stay on Blue. Operators need a plan to drain connections, keep sessions compatible, prepare caches, and verify rollback capability before concluding cutover.

## 1. Cutover Does Not Mean Migrating All State

Blue-Green typically has two environments:

- **Blue:** the version currently serving users.
- **Green:** the new version deployed, verified, and prepared to receive traffic.

A route-switching operation can send new requests to Green. However, it does not automatically move a TCP connection, WebSocket, HTTP/2 stream, gRPC stream, or session residing in Blue's memory over to Green.

State diagram at the time of switchover:

~~~mermaid
flowchart TD
    U["Users and clients"] --> R["Gateway / Load Balancer / Service"]
    R -->|New requests after cutover| G["Green"]
    R -->|Connections opened before cutover| B["Blue"]
    G --> SG["Shared session store"]
    B --> SG
    G --> CG["Green cache or shared cache"]
    B --> CB["Blue cache or shared cache"]
    G --> DB["Database and message broker"]
    B --> DB
~~~

After cutover, two groups of activity can run concurrently:

1. New requests are routed to Green.
2. Previously established connections keep processing on Blue until clients close them, proxies drain them, or the application actively terminates them.

Therefore, retaining Blue through a drain window is an essential part of Blue-Green. Deleting Blue right after switching the route can reset long-lived connections, drop user session state, or interrupt in-flight requests.

## 2. Classifying Connections That Need Handling

Not every protocol behaves the same way. Identify actual connection types before designing the drain duration.

| Connection type | Behavior on route switch | How to handle |
|---|---|---|
| Short HTTP requests | New requests follow the current route; in-flight requests may finish on Blue | Wait for requests to finish, bound processing time, and monitor in-flight requests |
| HTTP keep-alive | TCP connections may be reused for multiple requests to the same old backend | Stop sending new connections to Blue, set keep-alive limits, and drain connection pools |
| HTTP/2 | One TCP connection can carry multiple concurrent streams | Stop accepting new streams, send graceful shutdown/GOAWAY signals, and wait for active streams |
| gRPC unary | Each RPC may complete over an existing connection | Drain connections, configure deadlines, and use safe retries for retryable RPCs |
| gRPC streaming | Streams can be long-lived and carry bidirectional data | Signal clients to reconnect at the app protocol layer, supporting resume/cursors if needed |
| WebSocket | Connections stay open until client or server closes them | Send reconnect notices, close gracefully, and support restoring subscriptions or read positions |
| Custom TCP | Connections are tied to a backend worker process | Build dedicated drain, checkpoint, or reconnect protocols |

### 2.1. HTTP Keep-Alive and In-Flight Requests

Once a load balancer or proxy has opened connections to Blue, changing the route usually only affects backend selection for new connections or requests depending on proxy configuration. Existing upstream connections may continue using Blue.

To drain safely:

- Stop directing new connections to Blue at the load balancer, ingress, or gateway layer.
- Give in-flight requests adequate time to complete within configured bounds.
- Align keep-alive timeouts with the drain window.
- Monitor open connection counts and in-flight requests.
- Only scale down or stop Blue once remaining connections drop to a safe threshold or the runbook drain period expires.

Distinguish client-to-proxy connections from proxy-to-backend connections. A client may keep a TCP connection open to the load balancer while the proxy opens new upstream connections to Green. Conversely, a proxy may keep a connection pool to Blue after a route change unless draining is configured.

### 2.2. HTTP/2 and gRPC

HTTP/2 multiplexes multiple streams over a single TCP connection. Stopping new connection creation is not enough to finish already-open streams. When proxies or servers support graceful shutdown, they can send `GOAWAY` to tell peers to stop opening new streams on that connection while allowing current streams to finish per policy.

For gRPC:

- Set deadlines on RPCs so requests do not persist indefinitely.
- Use graceful server shutdown and client reconnect mechanisms.
- Retry only safe RPCs; write operations need idempotency keys or duplicate-prevention guards.
- For streaming RPCs, design checkpoints, cursors, or resume tokens if the app must resume from where processing stopped.
- Monitor active streams, resets, deadline exceeded errors, and retry rates during draining.

Do not assume changing a Service selector sends `GOAWAY` or migrates streams. That is the responsibility of a supporting server, proxy, or service mesh.

### 2.3. WebSockets and Long-Lived Connections

WebSockets can stay open for hours. If the Blue backend stops abruptly, clients usually receive connection-closed errors and must reconnect. To avoid losing state:

1. Send a maintenance notice or reconnect event before closing the connection if the application protocol supports it.
2. Have the server stop accepting new subscriptions or operations on Blue.
3. Send a close frame with an appropriate code and reason.
4. Clients reconnect to the shared endpoint, which now routes to Green.
5. Clients resend session tokens, subscription IDs, cursors, or sequence numbers.
6. Green re-authenticates and resumes from durably stored state.

If subscriptions exist only in Blue's memory, Green cannot automatically restore them. Store subscription state or offsets in a shared store, or accept that clients re-subscribe.

## 3. Draining Connections Using Readiness, preStop, and Termination Grace

Kubernetes provides mechanisms for controlled Pod termination, but each piece's role must be clearly understood:

- **Readiness false:** the Pod is no longer considered a Ready endpoint for standard Services. This signals to stop sending new traffic via the Service once endpoint changes propagate.
- **preStop hook:** runs preparation steps before the container receives the termination signal. It can call an internal drain endpoint or tell the app to stop taking work.
- **SIGTERM:** Kubernetes sends the termination signal to the container after the `preStop` hook finishes.
- **terminationGracePeriodSeconds:** time limit for the entire graceful termination process before the container is forcibly killed.

Illustrative container supporting a drain endpoint:

~~~yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: api
      image: registry.example.com/store-api:2.4.0
      ports:
        - name: http
          containerPort: 8080
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: http
      readinessProbe:
        httpGet:
          path: /readyz
          port: http
        periodSeconds: 5
        failureThreshold: 2
~~~

The `/internal/drain` endpoint is application-provided logic. When invoked, the application should:

- Switch internal state to draining.
- Reject or stop accepting new requests according to policy.
- Return readiness false.
- Close listeners or stop accepting new streams if supported by the server.
- Allow in-flight requests to finish within limits.
- Log remaining connection and request counts.

**Ordering note:** `preStop` runs before the container receives `SIGTERM`. When using `preStop`, include hook execution time within `terminationGracePeriodSeconds`. Updating EndpointSlices and propagating changes to kube-proxy, ingress, or load balancers incurs latency; do not assume all routing points stopped sending traffic the instant the hook starts. Applications should tolerate brief late-arriving requests while draining.

In Blue-Green, it is best to drain Blue via routing and application mechanisms while Blue is still running. Do not rely on deleting Pods to force clients to reconnect.

## 4. User Sessions: Affinity Is Not Session Storage

Sessions may be stored in several places:

- In individual Pod memory.
- In client-held cookies.
- In a database or distributed session store such as Redis.
- In signed tokens such as JWTs.
- A combination of these mechanisms.

Identify which session model the application uses because cutover affects them differently.

| Session type | Impact during Blue-Green | How to handle |
|---|---|---|
| In-memory session on Blue | Green cannot see session data; users may be logged out or lose carts | Move to a shared store or design controlled state transfer |
| Sticky sessions via cookie/load balancer | Clients may stay pinned to Blue after cutover | Update affinity policies and enforce drain timeouts; do not treat affinity as session storage |
| Session in shared Redis/database | Both environments can read the same sessions | Ensure formats, TTLs, keys, and permissions remain compatible |
| Stateless JWT | Tokens work across both environments | Maintain compatible issuer, audience, signing keys, claims, and expiration |
| Encrypted or signed cookies | Green must decrypt/verify cookies issued by Blue | Retain keys and format versions during the transition window |

### 4.1. Prefer a Shared Session Store

An easily controlled architecture stores sessions in a shared store accessible to both Blue and Green. That way, switching routes does not force users to create new sessions.

Example flow:

~~~mermaid
flowchart LR
    C["Browser / Mobile client"] --> LB["Load Balancer"]
    LB --> B["Blue"]
    LB --> G["Green"]
    B --> S["Shared session store"]
    G --> S
    S --> D["TTL / Session data"]
~~~

When implementing this model, verify:

- Blue and Green use the same session identifier or an explicit conversion mechanism.
- Both versions understand the session structure throughout coexistence.
- TTLs are not so short that sessions expire right at cutover.
- Access permissions and session data encryption are configured identically.
- Session updates do not overwrite newer data from two concurrent requests.
- There is a way to revoke sessions or rotate signing keys without unexpectedly logging users out.

### 4.2. If Still Using In-Memory Sessions

If moving to a shared session store is not yet possible, define user behavior during cutover:

- You can keep Blue running long enough for old sessions to expire naturally, while routing related requests back to Blue during that time.
- You can require users to log in again; treat this as an accepted product impact and announce it beforehand.
- You can export sessions from Blue and load them into Green, but you need snapshots, syncing changes occurring during transfer, and handling expired sessions. A one-off copy while Blue still writes sessions can lose recent updates.
- Do not rely solely on cookie affinity to preserve sessions. Cookies only guide backend selection per load balancer policy; they do not copy session memory to the new environment.

For apps with shopping carts, checkout, or incomplete workflows, store business state durably in a database or dedicated service. Do not use in-memory sessions as the sole source of truth for critical transactions.

### 4.3. JWTs, Signing Keys, and Cookies

If Blue issues JWTs or signed cookies, Green must be able to verify tokens issued by Blue during the compatibility period.

Items to keep synchronized:

- Issuer and audience.
- Signing algorithm and verification keys.
- Required claims, field names, and data types.
- Expiration lifetimes, clock skew, and refresh policies.
- Cookie domain, path, `Secure`, `HttpOnly`, and `SameSite`.
- Key rotation mechanism with overlap between old and new keys.

Do not delete old verification keys right at cutover if tokens issued by Blue are still valid. Allow Green to accept both old and new keys during the transition, then retire old keys once old tokens expire per policy.

## 5. Caches: Separate, Shared, or Pre-Warmed?

Blue and Green may use Pod-local caches, shared distributed caches, or CDN/reverse-proxy caches. Each behaves differently when traffic shifts.

| Cache type | Risk at cutover | How to handle |
|---|---|---|
| In-memory cache inside Pods | Green starts with cold caches; latency and database load may spike | Controlled warm-up before receiving traffic |
| Shared Redis cache | Blue and Green may read/write the same keys with different structures | Version keys/schemas, control invalidation and compatibility |
| CDN or edge cache | Users may receive stale content after cutover | Selective purge, versioned assets, and cache-control headers |
| HTTP proxy cache | Blue responses may keep being served after route change | Tune cache keys, TTLs, purging, and verify cache hits |
| Versioned data cache | Green may not see Blue's cached data | Use separate namespaces or warm up from the authoritative data source |

### 5.1. Cold Cache on Green

If Green starts with an empty cache, initial requests can place heavy load on the database or dependencies. This can spike p95/p99 latency, exhaust pools, or overload downstream services right after cutover.

Mitigate the risk by:

1. Identifying the hot dataset from metrics or common queries.
2. Priming Green's cache before shifting traffic.
3. Using read-only warm-up or synthetic requests with no side effects.
4. Rate-limiting warm-up so the database is not overloaded.
5. Monitoring cache hit ratio, evictions, latency, and database load.
6. Cutting over only when caches and dependencies meet acceptable thresholds.

Warm-up should not load all data indiscriminately. Prioritize high-value data, limit concurrency, and make warm-up stoppable if downstream services become overloaded.

### 5.2. Shared Caches and Key Compatibility

If Blue writes a cache entry under `user:123:profile:v1` while Green expects a different structure, the two versions can read corrupt data or overwrite each other.

Use versioned keys:

~~~text
blue:  user:123:profile:v1
green: user:123:profile:v2
~~~

During the compatibility phase, Green can read `v2` and fall back to `v1` if conversion logic is safe. Delete old keys only after Blue stops running and old data TTLs expire or are migrated.

Key principles:

- Do not alter the meaning of existing keys while Blue still uses them.
- Use namespaces or schema versions to avoid structural collisions.
- Establish clear invalidation policies for updates and deletes.
- Account for race conditions when Blue and Green write the same key.
- Do not treat the cache as the source of truth if it can be reconstructed from the database.
- Avoid flushing the entire cache right at cutover, which can trigger a cache stampede.

### 5.3. CDNs and Static Assets

Blue may serve HTML referencing old assets, while Green serves HTML referencing new assets. If a CDN or browser cache serves stale HTML after old assets are deleted, users can hit UI failures.

Best practices:

- Use content-hashed asset filenames such as `app.4f91c2.js`.
- Retain assets from at least the last two releases throughout the rollback window.
- Set appropriate `Cache-Control`: hashed assets can be cached long-term; HTML entry points need shorter TTLs or revalidation.
- Purge caches selectively instead of wiping the entire cache unnecessarily.
- Verify HTML, JS, CSS, and API contracts remain compatible while clients still hold open old sessions.

## 6. Shared Data and Side Effects During Coexistence

Blue-Green does not necessarily mean two databases. Many systems have Blue and Green connect to the same database, message broker, or object storage. Both versions may therefore write data during cutover and draining.

Verify:

- Database schemas support both old and new versions.
- Both versions understand each other's message formats.
- Event consumers neither duplicate nor drop messages.
- Background tasks do not run twice if both Blue and Green enable schedulers.
- Write operations carry idempotency keys or duplicate-prevention mechanisms.
- Side effects such as emails, payments, webhooks, and file exports are not triggered twice.

If Green must run workers or schedulers, deploy Green in test-only/read-only mode before cutover. Enable background write processing only after clearly designating which environment is the owner. Use leader election, leases, or feature flags to ensure only one worker group executes tasks at a time.

A safe migration strategy typically uses Expand – Migrate – Contract:

1. Expand the schema in a way compatible with Blue.
2. Deploy Green capable of reading/writing the expanded schema.
3. Shift traffic and verify.
4. Contract—remove old fields or formats—only after Blue is stopped and no old consumers remain.

Switching routes back to Blue does not undo data Green wrote. Rollback must account for Blue's ability to read post-cutover data state.

## 7. Blue-Green Cutover Sequence with Drain and Warm-Up

A complete workflow should be divided into phases so operators can verify each condition.

### Phase A – Prepare Green

- Deploy Green with the verified image digest.
- Sync configurations, secrets, certificates, network policies, and permissions.
- Use a preview endpoint or internal route to smoke-test Green.
- Ensure preview tests do not create real transactions or unintended side effects.
- Verify Green can reach required databases, message brokers, session stores, and caches.

### Phase B – Prepare State

- Verify session stores and tokens are compatible between both versions.
- Warm up Green caches with rate limits.
- Verify cache keys, schemas, and invalidation.
- Define timeouts, connection draining, and Blue retention period.
- Confirm workers, schedulers, and consumers do not run the same task in both environments.

### Phase C – Switch Traffic

1. Mark the cutover start time and release ID.
2. Shift the route for new requests from Blue to Green at the Service, Ingress, gateway, or load balancer.
3. Verify the new route actually selects Green and no new requests go to Blue per policy.
4. Keep Blue running to finish existing requests and long-lived connections.
5. Monitor error rates, latency, session failures, cache hits, database load, and remaining connections on Blue.
6. If metrics degrade, switch the route back to Blue per the runbook.

### Phase D – Drain and Terminate Blue

- Stop accepting new connections on Blue.
- Let in-flight requests finish within deadlines.
- Send graceful shutdown signals or ask clients to reconnect for HTTP/2, gRPC streaming, and WebSockets.
- Verify active connections and in-flight requests drop to 0 or an acceptable threshold.
- Retain Blue throughout the defined rollback window.
- Scale down or delete Blue only once sessions, connections, caches, and workers are safe.

Workflow diagram:

~~~mermaid
flowchart TD
    A["Deploy Green"] --> B["Preview tests and config verification"]
    B --> C["Check sessions, caches, database"]
    C --> D["Warm up Green"]
    D --> E{"Does Green meet criteria?"}
    E -->|No| F["Fix issues, keep Blue serving"]
    F --> B
    E -->|Yes| G["Switch new request route to Green"]
    G --> H["Monitor metrics and business KPIs"]
    H --> I{"Is Green stable?"}
    I -->|No| J["Route back to Blue"]
    J --> K["Verify rollback"]
    I -->|Yes| L["Drain connections and requests on Blue"]
    L --> M["Retain Blue during rollback window"]
    M --> N["Terminate Blue when safe"]
~~~

## 8. Kubernetes Service Switching Example

A simple Blue-Green setup uses two Deployments with distinct `track` labels. The main Service selects Blue prior to cutover:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app: catalog-api
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Green has its own label:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
      track: green
  template:
    metadata:
      labels:
        app: catalog-api
        track: green
        version: "3.2.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:3.2.0
          ports:
            - containerPort: 8080
~~~

Create a dedicated preview Service selecting Green for testing without shifting production traffic:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api-preview
  namespace: production
spec:
  selector:
    app: catalog-api
    track: green
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Once Green passes checks, switch the main Service selector:

~~~bash
kubectl patch service catalog-api -n production --type merge -p '{"spec":{"selector":{"app":"catalog-api","track":"green"}}}'
~~~

If route rollback is needed:

~~~bash
kubectl patch service catalog-api -n production --type merge -p '{"spec":{"selector":{"app":"catalog-api","track":"blue"}}}'
~~~

These commands change the selector so the Service picks the corresponding endpoint group. EndpointSlice and routing components take time to pick up the change. Already-open TCP connections may remain bound to the old backend; patching a Service does not automatically drain connections, send `GOAWAY`, or close WebSockets.

The manifest examples above only demonstrate endpoint selection. In production, add health probes, resource requests/limits, security contexts, network policies, graceful shutdown, and route verification steps. With Ingress or a service mesh, switching backends at the gateway layer gives finer control over halting new connections and draining upstreams.

## 9. Rolling Back After Green Has Received Traffic

Blue-Green rollback is usually fast at the routing layer if Blue is still running. However, rollback does not mean all user state and data rewind automatically.

Before switching the route back to Blue, verify:

- Does Blue still have enough capacity to take traffic back?
- Can Blue read sessions created or updated by Green?
- Does the shared cache hold keys or schemas Blue cannot understand?
- Has Green written database records or emitted messages in a new format?
- Do generated transactions, webhooks, emails, or side effects require reconciliation?
- Do clients with long-lived connections to Green need to reconnect to Blue?

Rollback workflow:

1. Record the release ID and incident start time.
2. Switch the route for new requests back to Blue.
3. Verify endpoints or target groups point back to Blue.
4. Monitor new requests, error rate, and latency after switching.
5. Let existing Green connections drain per policy; do not delete Green immediately if requests still need to finish.
6. Verify session, cache, database, and message compatibility.
7. Reconcile side effects and transactions generated while Green served traffic.
8. Terminate Green only once state has been handled.

If Green altered the schema in a way Blue cannot read, do not blindly route back to Blue. You may need to roll forward to fix the defect, convert data back to a compatible format, or restore from backup under a separate data recovery plan. Fast routing rollback does not guarantee application and data rollback is always safe.

## 10. Common Cutover Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Switching selector and deleting Blue immediately | Long-lived connections and in-flight requests are reset | Drain connections and retain Blue during the rollback window |
| Assuming sticky sessions preserve session data | Users switch backends and in-memory sessions are missing on Green | Use a shared session store or explicit state transfer |
| Warming up Green with side-effecting requests | Creates real transactions, sends emails, or emits test events into production | Use read-only/synthetic requests and test data |
| Sharing cache with incompatible key/schema changes | Blue and Green misread or overwrite each other's data | Versioned keys, compatibility window, and invalidation plan |
| Flushing entire cache right after cutover | Cache stampede and sudden database load spike | Bounded warm-up and selective purging |
| No reconnect support for WebSockets/gRPC streams | Users lose connections or processing position | Graceful close, resume tokens, and idempotency |
| Deleting old signing keys right after cutover | Tokens/cookies issued by Blue fail verification | Maintain key overlap until old tokens expire |
| Running workers in both environments | Duplicate job execution or side effects | Leader election, leases, or feature flags |
| Rolling back route without checking data | Blue fails to read data written by Green | Compatible schemas and pre-cutover data checks |

## 11. Practice Lab: Switching Environments Without Losing User State

Perform this in a lab or staging environment with test data. Use an application with HTTP keep-alive, a WebSocket or gRPC stream, login sessions, and an observable cache.

**Step 1 – Prepare Blue and Green**

- Deploy Blue receiving traffic.
- Deploy Green with a different version and a separate preview Service.
- Verify configuration, secrets, certificates, and permissions.
- Record release IDs, image digests, and baseline metrics.

**Step 2 – Test Sessions**

- Log in through Blue and create a test session.
- Inspect where the session is stored.
- If using a shared store, verify Green can read that session.
- If using tokens/cookies, verify Green validates Blue's signature and format.
- Test updating the session from both versions in the lab to catch race conditions.

**Step 3 – Test Caches**

- Write a cache key from Blue and test whether Green can read it.
- Warm up Green with read-only requests.
- Monitor cache hit ratio and database load.
- Verify the two versions do not overwrite keys with incompatible structures.

**Step 4 – Open Long-Lived Connections**

- Open an HTTP keep-alive or HTTP/2 connection.
- Open a WebSocket/gRPC stream and keep it active across cutover.
- Record which backend holds the connection prior to switching routes.

**Step 5 – Cutover and Drain**

- Switch the Service or gateway to Green.
- Send new requests and confirm new requests arrive at Green.
- Observe old connections still on Blue.
- Trigger Blue drain and confirm requests/streams finish or reconnect as designed.
- Record time from cutover until Blue has zero remaining connections.

**Step 6 – Test Rollback**

- Inject a controlled error on Green.
- Switch the route back to Blue.
- Verify sessions, caches, and data created by Green remain compatible.
- Check that requests, streams, and side effects are neither duplicated nor lost.
- Record recovery time and remaining limitations.

### Recording Sheet

| Item | Information to record |
|---|---|
| Blue / Green | Versions, image digests, and release IDs |
| Route cutover | Routing layer, switch timestamp, and outcome |
| HTTP keep-alive | Connection counts before/after drain |
| HTTP/2 / gRPC | Active streams, GOAWAY, reconnects, and retries |
| WebSocket | Close/reconnect, resume tokens, or subscription recovery |
| Sessions | Store type, format, TTL, and cross-read results |
| Caches | Namespace/key versions, warm-up, hit ratio, and invalidation |
| Shared data | Schema/API/message compatibility and side effects |
| Rollback | Route switch time, connection drain, and business verification |

## 12. Completion Criteria

A Blue-Green cutover is considered controlled when the operations team proves:

- Green was verified via a preview endpoint before receiving primary traffic.
- The new route was verified at the right gateway, load balancer, or Service layer.
- New connections shifted to Green according to policy.
- Long-lived connections on Blue drained cleanly without unplanned abrupt drops.
- User sessions remain readable or follow an accepted reconnect/re-login flow.
- Green caches were warmed appropriately; cache keys and schemas remained compatible during coexistence.
- Databases, messages, and side effects were neither duplicated nor rendered unreadable to the old version.
- Blue was retained long enough for draining and the rollback window.
- Route rollback was tested and verified for sessions, caches, connections, and data.
- Metrics, logs, traces, and business checks confirm service stability after cutover.

Blue-Green helps switch the traffic entry point quickly, but connection, session, and cache state must be managed separately. Once Green is ready, new routes can shift first; Blue remains active to finish old connections and serve as a fallback path. Terminate Blue only after user state, data, and remaining connections have been safely handled.
