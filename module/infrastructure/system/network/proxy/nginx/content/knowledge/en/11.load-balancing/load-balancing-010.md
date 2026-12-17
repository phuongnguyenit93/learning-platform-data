# User Sessions, Sticky Sessions, and Stateless Application Design

## 1. The problem when Nginx load-balances an application with logins

A web application can run across multiple identical backends while users always access a single domain name:

```text
Browser
    │
    │ HTTPS + Cookie: session_id=...
    ▼
Nginx reverse proxy
    │
    ├── Request 1 ──> Backend A
    ├── Request 2 ──> Backend B
    └── Request 3 ──> Backend A
                         │
                         └── Where is session data stored?
```

If backend A stores login info or a shopping cart solely in **A's process memory**, yet the next request lands on backend B, B may not recognize the user. Users experience baffling behavior: logging in and getting logged out, carts “vanishing,” multi-step workflows losing data, or errors that happen only intermittently.

To address this, distinguish two directions:

1. **Sticky sessions / session affinity:** trying to route requests sharing a key (IP address, cookie, or session identifier) to the same backend under normal conditions.
2. **Stateless application instances:** any backend can handle any valid request because necessary context lives in a verifiable token or a shared state store.

These approaches are not mutually exclusive, yet they solve **different problems**. Sticky sessions are a **routing** strategy. Stateless instance design is an **application state management** strategy.

This lesson belongs to the **Load Balancing** chapter of the `NETWORK_PROXY_NGINX` module. The module covers configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSockets, gRPC, access control, rate limiting, logging, and backend troubleshooting. This topic is especially vital when scaling instances, performing rolling updates, or recovering from crashes.

**After this lesson, you will be able to:**

1. Distinguish HTTP connections, browser sessions, server-side sessions, and session affinity.
2. Explain why round-robin exposes bugs when an app keeps per-backend local state.
3. Configure `ip_hash` and cookie-based `hash` in Nginx HTTP upstreams while knowing their limits.
4. Distinguish features available in open-source Nginx from advanced sticky capabilities requiring NGINX Plus or other modules.
5. Design a shared session store or tokens verifiable by every backend.
6. Predict behavior when a backend fails, node counts change, a client changes IP, or a cookie is missing.
7. Run hands-on verification with two backends keeping separate counters, Nginx, and `curl`.
8. Assess security and operational risks of sessions, cookies, and routing strategies.

## 2. Distinguishing HTTP connections, user sessions, and state storage

The word “session” appears across multiple system layers and easily causes confusion.

| Concept | Nature | Guarantees hitting the same backend? |
|---|---|---|
| TCP/TLS connection | Network connection between endpoints of one hop | No; Nginx may pick a different upstream connection |
| HTTP/1.1 keep-alive | Reuses one HTTP connection for multiple requests | No |
| HTTP/2 connection/stream | Multiple HTTP requests share one client-side connection | No |
| Browser session | User state in browser/app semantics | No |
| Session cookie | Cookie carrying an ID/token to identify a session | No; a cookie alone does not select a backend |
| Server-side session | Login/cart/state data on the server side | Depends on node RAM vs. shared store |
| Sticky session | Rule steering requests with the same key to one backend | Tends to, while mapping and backend stay stable |

Suppose a client opens a keep-alive connection to Nginx. That **does not** mean Nginx uses one single connection to one single backend for all that client's requests. Nginx manages both legs independently: client → proxy and proxy → upstream.

Similarly, HTTPS or TLS session resumption only concerns connection security and handshake performance; it does not “pin” an HTTP session to backend A.

### A cookie is not the entire session

An application typically returns:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

```

The browser sends back:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: sid=RANDOM_OPAQUE_VALUE

```

There are two common implementations:

- **Opaque session ID reference:** the cookie holds an unpredictable ID; the backend looks up session data in a server-side store.
- **Self-contained token:** the cookie or header carries a signed/verifiable token containing claims; the backend verifies it without hitting a session store on every request.

In both cases, the cookie is client-supplied data; the **application must verify it**. Having Nginx hash a cookie does not make the cookie valid proof of login.

## 3. When storing sessions in each backend's RAM causes failures

Suppose an application runs two instances and each keeps its own `Map` or in-memory session store:

```text
                              Nginx
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
           Backend A                       Backend B
         session["alice"]                 session["alice"]
           = logged in                      = MISSING
```

The user logs in through A; A saves the session. Round-robin sends the next request to B; B has no record of that session.

| Request | Selected backend | Outcome when session lives only on A |
|---|---|---|
| POST /login | A | A creates session, returns cookie |
| GET /profile | B | B cannot find session, returns 401 or redirects to login |
| GET /cart | A | A finds session, succeeds |
| GET /checkout | B | B again finds no session data |

This is an **application design assumption**, not Nginx randomly stripping cookies. Nginx normally forwards the `Cookie` header per proxy rules. The issue is that **the data looked up by that cookie does not exist on B**.

An application may fail only on authenticated routes while `/healthz` or static assets return 200. Thus, “Nginx is load-balancing fine” and “login flows work reliably” are two distinct tests.

### Why does this bug appear only after scaling out?

With a single backend, every request hits the same process memory, hiding the flaw. Once you scale to two instances, run rolling deployments replacing pods, restart workers, or autoscale, local state disappears or is absent on new instances.

“Running only one instance to avoid losing sessions” temporarily hides the bug while forfeiting the scalability and fault tolerance of an `upstream` group.

## 4. What do sticky sessions / session affinity actually do?

**Session affinity** selects a backend using a relatively stable client or session key rather than balancing each request independently.

```text
Client Alice -- key "alice" --> Nginx hash --> Backend A
Client Alice -- key "alice" --> Nginx hash --> Backend A
Client Bob   -- key "bob"   --> Nginx hash --> Backend B
```

If A holds Alice's session data, stable routing steers subsequent requests back to A. Yet several events can break that mapping:

- A fails, is marked `down`, or becomes ineligible.
- The backend group adds/removes members or changes order/weights, altering selection results.
- The affinity key changes: client IP changes, cookie is missing yet, expires, or rotates.
- Another proxy ahead of Nginx changes the peer address Nginx sees.
- Multiple load-balancing layers apply conflicting strategies.
- Requests hit a `location` or `upstream` without affinity configured.

Sticky sessions **do not copy** sessions from A to B, do not keep A alive, and are not an authentication mechanism.

### “Sticky” does not necessarily mean the same socket

A user may open multiple HTTP connections over time; with affinity, their requests still route to the same backend by key. Conversely, one Nginx–backend connection can be reused across different users. **The key evaluated at peer selection** determines affinity, not an assumption that “an open socket belongs to one user.”

### When is affinity still useful?

- Legacy apps not yet migrated to a shared session store.
- Apps holding warm per-user caches on each backend to reduce cache misses.
- Interactive flows or long-lived connections needing the same backend while active.
- Planned transitional setups while refactoring state architecture.

It can be a **pragmatic transitional measure**, yet does not replace a recovery plan when the backend holding sessions disappears.

## 5. ip_hash in Nginx: IP-based affinity

In Nginx HTTP upstreams, `ip_hash` selects a server using the client IP address seen by Nginx:

```nginx
# Inside http:
upstream app_pool {
    ip_hash;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
    }
}
```

While the group stays unchanged and peers are healthy, requests with the same IP key normally route to the same backend. The app does not need to issue a dedicated routing cookie to use `ip_hash`.

### Weaknesses of IP affinity

1. **NAT and aggregated networks:** many users share one public IP (offices, campuses, CGNAT). They can all map to one backend, skewing load.
2. **Changing IPs:** devices switching from Wi-Fi to cellular or toggling a VPN change keys and land on another backend.
3. **Nginx behind a CDN/LB:** Nginx may see only the front proxy's IP, funneling everyone onto a few nodes.
4. **Address is not identity:** an IP neither proves login nor uniquely represents one person.
5. **Node failures:** when the pinned backend becomes unavailable, requests move elsewhere or fail; RAM state does not follow.

In Nginx's `ip_hash`, IPv4/IPv6 handling has specific rules per upstream documentation; do not assume it simply hashes full IPv4 addresses with a naive function.

### Real IP and trust boundaries

When Nginx sits behind a trusted proxy, the Real IP module can replace `$remote_addr`:

```nginx
# Example only if 10.0.0.5 is genuinely a trusted proxy:
set_real_ip_from 10.0.0.5;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

**Never trust all IPs** via `set_real_ip_from 0.0.0.0/0;` or blindly trust raw Internet `X-Forwarded-For`. When IPs drive load balancing, rate limiting, or access control, misconfigured trust becomes a security vulnerability.

Once backends are designed without local session state, systems generally **do not need `ip_hash` just to keep users logged in**, enabling more flexible load balancing.

## 6. Hashing by cookie: affinity tied to application sessions

Nginx HTTP upstreams support **`hash`** to select peers from a key, which can use a **cookie variable**:

```nginx
# Inside http:
upstream app_pool {
    hash $cookie_demo_sid consistent;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

`$cookie_demo_sid` reads the `demo_sid` cookie sent by the client. If a request carries:

```http
Cookie: demo_sid=alice-session-key
```

identical key values consistently map to the same backend while the peer list and health stay stable.

**This uses standard `hash` in open-source Nginx, not a special sticky-cookie directive.** Nginx does not generate, sign, verify, or rotate cookies with this `hash` config. The application must issue and validate cookies if they represent authenticated sessions.

### 6.1. Handling missing cookies

Initially, browsers lack a session cookie. Hashing solely on `$cookie_demo_sid` gives every cookieless request **the same empty key**, piling them onto one backend and creating a hotspot.

You can provide a per-request fallback key when the cookie is absent:

```nginx
# Inside http:
map $cookie_demo_sid $affinity_key {
    ""      $request_id;
    default $cookie_demo_sid;
}

upstream app_pool {
    hash $affinity_key consistent;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

Explanation:

- Requests with `demo_sid` use the cookie key for affinity.
- Requests missing the cookie use a unique `$request_id` per request, avoiding piling everyone onto an empty key.
- `map` defines a variable derived from an input, evaluated when referenced.
- `consistent` selects consistent hashing to reduce key remapping when group membership changes, though it does not guarantee zero remapping.

**Limitation of this example:** the initial request before a cookie exists might hit backend A, while the next request carrying the newly issued cookie hashes to B. If A created the session **only in A's RAM**, B lacks that session even though affinity now holds for subsequent requests. That is a major reason never to treat “cookie hashing” as a complete fix for local session storage.

### 6.2. Cookie hashing is not authentication

If a client modifies `demo_sid`, Nginx may select another peer. Therefore:

- Never treat routing cookies as proof of authorization.
- Never grant access to user data based on which backend was chosen.
- Real session IDs must be unpredictable, properly generated, and verified; never use plain usernames as auth tokens.
- Never log real session cookies into access logs or URLs.
- Address CSRF, session fixation, expiration, and session revocation per app requirements.

Hashing never lets clients specify arbitrary upstream hosts; Nginx still selects only from the **configured backend group**. However, untrusted keys can skew distribution, so prevent users from manipulating affinity to create hotspots or bypass policy.

### 6.3. NGINX Plus and advanced sticky features

Some NGINX documentation shows directives like:

```nginx
# Conceptual illustration of session persistence
# in NGINX builds supporting it (e.g., NGINX Plus).
# DO NOT copy verbatim into older open-source Nginx:
#
# upstream app_pool {
#     server 10.0.0.11:3000;
#     server 10.0.0.12:3000;
#     sticky cookie srv_id expires=1h path=/;
# }
```

The `sticky cookie` mechanism lets the proxy itself issue an affinity cookie and track mappings; **it is not available by default in all open-source Nginx versions**. NGINX Plus and third-party modules differ in capabilities and licensing by version. If unsupported, `nginx -t` fails with `unknown directive "sticky"`.

This lesson uses `ip_hash` and `hash` for examples applicable in standard Nginx HTTP upstreams. Before choosing advanced sticky mechanisms, check your running Nginx version, compiled modules, and version-specific docs.

## 7. Round-robin, ip_hash, and cookie hash: which to choose?

| Criterion | Default round-robin | `ip_hash` | Cookie `hash` |
|---|---|---|---|
| Backend selection key | Weight/distribution turn | Client IP seen by Nginx | Specified cookie/variable value |
| Guaranteed same user → same node? | No | Uncertain if IP changes / NAT / proxy | Tends to if cookie stays stable and peer is healthy |
| Shared session store needed? | Strongly recommended if stateful | Still needed for fault tolerance | Still needed for fault tolerance |
| New clients without cookie | Normal distribution | By IP | Requires fallback when cookie key is empty |
| Impact when adding/removing nodes | Can change peer | Can remap keys | Consistent hashing reduces churn, does not eliminate it |
| Load skew risk | By weight/workload | NAT/CDN hotspots | One high-traffic key creates a hotspot |
| Diagnostics | Inspect many requests | Compare real IP and distribution | Check cookie presence and hash rules, never log real tokens |

No algorithm makes a node-RAM stateful application automatically survive losing a node. High business reliability requires proper state and failover architecture.

### An important performance distinction

Balancing **request count** differs from balancing **resource usage**. One user sending heavy requests with a pinned cookie key can consume most of one backend's capacity while another sits nearly idle. Session affinity reduces the load balancer's freedom; monitor per-peer CPU, RAM, latency, and errors before adopting it widely.

## 8. Stateless backends: the accurate meaning of “stateless”

In web architecture, a **stateless application instance** means any healthy instance can process any request without depending on session data trapped solely in another instance's private RAM or disk.

This **does not mean the overall system has no state**. Orders, carts, accounts, and sessions still exist, either in a shared data store reachable by all backends or in securely verifiable form.

```text
                         Nginx
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
          Backend A                  Backend B
       No sessions in             No sessions in
            RAM                        RAM
              │                         │
              └────────────┬────────────┘
                           ▼
               Shared session store
                  / Database / Cache
                           │
                      User sessions
```

Here, a user logs in on A and sends the next request to B; B reads/verifies the same shared state and handles it seamlessly.

There are two main patterns:

1. **Shared server-side sessions:** cookies carry an ID; backends query a shared session store (such as Redis or a database) and enforce policies on state/claims.
2. **Independently verifiable tokens:** backends hold keys/verification logic to validate tokens on each request, querying shared state only when business rules require it.

Apps can blend both: e.g., short-lived self-contained access tokens paired with refresh tokens or revocation lists in a shared store.

## 9. Shared session stores: how they work and trade-offs

An example flow:

```text
POST /login
Client ──> Nginx ──> Backend A
                         │
                         ├─ Authenticate
                         ├─ Generate random session ID
                         └─ Save session to Redis/DB
Client <── Set-Cookie: sid=...; Secure; HttpOnly; SameSite=Lax

GET /profile
Client ──> Nginx ──> Backend B
                         │
                         ├─ Read sid from Cookie
                         ├─ Query shared session store
                         └─ Verify TTL, user, and permissions
Client <── Response
```

If backend A restarts, backend B still handles requests as long as the session store holds the data and is securely reachable. Recovery from losing A no longer relies on cookies routing back to A.

### 9.1. What belongs in a session store?

Depending on the app, sessions can hold:

- Session ID mapped to user ID.
- Creation time, expiration time, and last-accessed timestamp if needed.
- Verified auth context or permission version if required by design.
- Small temporary workflow state with a clear lifecycle.

Avoid turning the session store into an unbounded dumping ground for large business objects, uploaded blobs, or complex transactional data better suited to a relational database. Shopping carts can live in a shared DB keyed by user/session ID rather than in one instance's RAM.

### 9.2. TTL, revocation, and logout

Sessions need a time-to-live (TTL) and idle expiration. When a user logs out or changes their password, the system must invalidate or revoke the session. Storing sessions centrally lets all backends check revocation/version consistently across nodes.

Distinguish **clearing a browser cookie** from **revoking a server-side session**. For immediate logout enforcement, backends must verify against server-side revocation state rather than assuming clients will stop sending cookies.

### 9.3. A shared store can also be a single point of failure

If both A and B rely on a shared Redis/DB, losing that store prevents both from serving authenticated requests. Plan for:

- Replication/failover, backups, and store recovery time.
- TTLs and memory eviction policies so active sessions are not evicted unexpectedly.
- Encrypted connections, authentication to the store, and restricted network access.
- Added latency per session lookup and sensible caching strategies.
- **Fail-closed** behavior on auth checks if the store is slow or unreachable.

**Stateless backends eliminate per-instance affinity**, not the system's shared data dependencies.

## 10. Self-contained tokens and JWTs: is skipping a session store safe enough?

Apps can issue signed tokens so backends independently verify signatures, expiration, and claims.

```text
Client carries access token
          │
          ▼
       Nginx
          │
     Backend A / B
          │
          ├─ Verify signature
          ├─ Check exp, iss, aud, and permissions
          └─ Process request
```

With well-designed access tokens, A and B avoid reading a session object from the old node's RAM, reducing per-request state. However:

- **JWTs do not encrypt payloads by default**; standard claims are base64-encoded and readable by token holders. Never embed unnecessary secrets in claims.
- Always strictly validate signing algorithms, trusted keys, `exp`, `nbf`, issuer, audience, and authorization claims.
- A stolen token remains usable until expiration or explicit revocation under your design.
- Immediate logout, token revocation, refresh-token rotation, or permission updates often **still require shared state**.
- Overloaded tokens carrying stale claims can lag behind permission changes until expiry.
- Never leak access tokens into URLs, access logs, or exposed storage.

**JWTs are not automatically superior to session IDs.** Choosing between server-side session IDs and tokens must weigh revocation needs, security, latency, integrations, and operations.

### Cookie security does not depend on sticky vs. stateless

For auth cookies, consider:

| Attribute / mechanism | Purpose |
|---|---|
| `Secure` | Ensures cookies are sent only over secure connections per spec |
| `HttpOnly` | Restricts browser JavaScript access to the cookie |
| `SameSite` | Partially mitigates cross-site cookie sending; does not replace full CSRF defense |
| `Path`, `Domain` | Scopes where the cookie is sent |
| Expiration / Max-Age | Bounds browser cookie lifetime |
| Rotation after login | Mitigates session fixation |
| Backend TTL & revocation | Controls real server-side session lifecycle |
| CSRF tokens / origin checks | Protects state-changing actions per app threat model |

Matching cookie names do not ensure valid payloads. Nginx routing by cookie value cannot verify signatures or permissions unless a dedicated auth layer/module performs validation.

## 11. Sticky sessions during backend failures, restarts, or scaling

Consider the initial state:

```text
Alice's session lives in Backend A's RAM
Alice -> Nginx affinity -> A
```

If A stops abruptly:

```text
Alice -> Nginx -> A (fails)
                └─ May retry B if proxy conditions allow

Backend B: lacks Alice's session
```

Even when Nginx succeeds in failing over to B, the app returns 401/403 or starts a blank session because B lacks the state. This shows **successful connection failover** and **preserving user experience** are not the same thing.

### 11.1. Consistent hashing only limits how many keys switch backends

`hash $cookie_demo_sid consistent;` reduces remapping when peers are added or removed, yet:

- Remapped keys still lose RAM sessions trapped on old nodes.
- When the owning node goes down, mappings still move to another node.
- When the old node returns, mappings can shift back again.
- A new node never automatically fetches sessions from old nodes.

Never call consistent hashing replication or backup.

### 11.2. Rolling deployments and autoscaling

In container/Kubernetes platforms, instances turn over constantly:

- Deployments spin up new pods and terminate old pods.
- Autoscalers add and remove replicas.
- Nodes fail and pods reschedule elsewhere.

With RAM-only sessions, these normal operations log users out even while liveness/readiness probes report green. You need to:

1. Externalize sessions outside pod/instance lifecycles or use tokens verifiable across all nodes.
2. Let backends finish in-flight requests during graceful shutdown where possible.
3. Coordinate readiness and draining so unready instances receive no new traffic.
4. Test login/cart flows across a live rollout, not just `/healthz`.

### 11.3. Long-lived connections are a separate concern

WebSockets or HTTP streaming hold a **connection/stream** on one backend for extended durations. Handshake-time stickiness does not synchronize chat rooms, subscriptions, or messages across backends.

To deliver messages regardless of which node a user connects to, systems generally need a message broker/pub-sub or shared state layer. Nginx load balancing does not broadcast room memberships or messages across nodes.

## 12. Lab: observing fragmented local session counters

The lab below runs **two Node.js backends** holding separate in-memory counters behind one Nginx proxy. Its purpose is not building a secure session system; it reproduces the classic bug where **session state exists on one node and is missing on another**.

Architecture:

```text
curl (Cookie: demo_sid=alice)
          │
          ▼
 Nginx 127.0.0.1:18080
          │
          ├─ /rr/      -> upstream lab_rr      -> A or B
          └─ /sticky/  -> upstream lab_affinity -> cookie hash
                                                   │
                                        ┌──────────┴──────────┐
                                        ▼                     ▼
                                  Node A :19001         Node B :19002
                                  RAM counters          RAM counters
```

Loopback addresses and ports are illustrative. If Nginx runs in a container, `127.0.0.1` inside the container **does not point to the host**; adjust addresses for your actual network. This lab assumes backends and Nginx share the same network namespace.

### 12.1. Starting backends A and B

Open two terminals in a Linux environment with Node.js. Run the **same program** with different environment variables.

Terminal A:

```bash
BACKEND_ID=A PORT=19001 node -e '
const http = require("http");
const id = process.env.BACKEND_ID;
const port = Number(process.env.PORT);
const counts = new Map();

http.createServer((req, res) => {
  const cookie = req.headers.cookie || "";
  const match = /(?:^|;\s*)demo_sid=([^;]*)/.exec(cookie);
  const sid = match ? match[1] : "(missing)";
  const key = req.url.split("?")[0] + "|" + sid;
  const next = (counts.get(key) || 0) + 1;
  counts.set(key, next);

  res.writeHead(200, { "Content-Type": "application/json" });
  res.end(JSON.stringify({
    backend: id, path: req.url, sid: sid, localCount: next
  }) + "\n");
}).listen(port, "127.0.0.1", () => {
  console.log(id + " listening on " + port);
});
'
```

Terminal B runs the identical program with two variables changed:

```bash
BACKEND_ID=B PORT=19002 node -e '
const http = require("http");
const id = process.env.BACKEND_ID;
const port = Number(process.env.PORT);
const counts = new Map();

http.createServer((req, res) => {
  const cookie = req.headers.cookie || "";
  const match = /(?:^|;\s*)demo_sid=([^;]*)/.exec(cookie);
  const sid = match ? match[1] : "(missing)";
  const key = req.url.split("?")[0] + "|" + sid;
  const next = (counts.get(key) || 0) + 1;
  counts.set(key, next);

  res.writeHead(200, { "Content-Type": "application/json" });
  res.end(JSON.stringify({
    backend: id, path: req.url, sid: sid, localCount: next
  }) + "\n");
}).listen(port, "127.0.0.1", () => {
  console.log(id + " listening on " + port);
});
'
```

Explanation:

- Each process keeps a `Map` **in its own RAM**, unshared with the other process.
- Counter keys combine **URI path** and `demo_sid` cookie value.
- Requests hitting A increment only A's counter; requests hitting B increment only B's counter.
- Stopping/restarting A wipes A's counters.
- `Cookie: demo_sid=alice` is a **simulated client-sent label**, not an authenticated session ID; never use in production.

Test each backend directly:

```bash
curl -sS -H 'Cookie: demo_sid=alice' \
  http://127.0.0.1:19001/rr/counter

curl -sS -H 'Cookie: demo_sid=alice' \
  http://127.0.0.1:19002/rr/counter
```

Both counters are independent. To start from clean zero counters before Nginx tests, restart both processes. You do not need to save this script to disk for this exercise.

### 12.2. Configuring Nginx for both strategies

Place the `map`, `upstream`, and `server` blocks below **inside Nginx's `http` context**. If your file is already included inside `http` (such as a file under `/etc/nginx/conf.d/`), do not add another `http` block.

```nginx
# Guests without a cookie get a per-request key.
map $cookie_demo_sid $affinity_key {
    ""      $request_id;
    default $cookie_demo_sid;
}

# Default flow using 1:1 weighted round-robin.
upstream lab_rr {
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

# Affinity flow hashing on the cookie key.
upstream lab_affinity {
    hash $affinity_key consistent;

    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

server {
    listen 127.0.0.1:18080;
    server_name session.test;

    location /rr/ {
        proxy_pass http://lab_rr;
        proxy_set_header Host $host;
    }

    location /sticky/ {
        proxy_pass http://lab_affinity;
        proxy_set_header Host $host;
    }
}
```

Both upstreams target the same backends. The **only difference is peer selection**: `lab_rr` uses default round-robin, while `lab_affinity` uses `hash` on `$affinity_key`.

`proxy_pass` has **no trailing URI after the upstream name**, so backends receive `/rr/counter` or `/sticky/counter` intact when no rewrite runs. The lab backend handles both since it does not rely on one fixed route.

Check config and listeners:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19001|:19002'
```

**Reload only if `nginx -t` succeeds.** If ports are taken, change them consistently in Node and Nginx. Never overwrite production Nginx configuration.

### 12.3. Control test: round-robin with the same cookie

```bash
for i in $(seq 1 10); do
  curl -sS -H 'Host: session.test' \
    -H 'Cookie: demo_sid=alice' \
    'http://127.0.0.1:18080/rr/counter'
done
```

Sample responses:

```json
{"backend":"A","path":"/rr/counter","sid":"alice","localCount":1}
```

or:

```json
{"backend":"B","path":"/rr/counter","sid":"alice","localCount":1}
```

Under round-robin, requests carrying the **exact same cookie** split across A and B. `localCount` increments **independently on each node**, appearing to “reset to 1” when switching backends—a simple simulation of fragmented local sessions.

**Do not expect strict request-by-request A/B alternation.** Multiple workers, retries, and peer state can vary selection order, so evaluate across a sufficient sample of requests.

### 12.4. Testing cookie hashing

```bash
for i in $(seq 1 10); do
  curl -sS -H 'Host: session.test' \
    -H 'Cookie: demo_sid=alice' \
    'http://127.0.0.1:18080/sticky/counter'
done
```

With the same cookie key, healthy backends, and unchanged upstream membership, responses **consistently report the same backend**, and `localCount` for `/sticky/counter` increments steadily on that node.

Try different cookies:

```bash
for sid in alice bob carol dave erin; do
  curl -sS -H 'Host: session.test' \
    -H "Cookie: demo_sid=$sid" \
    'http://127.0.0.1:18080/sticky/counter'
done
```

Some keys may hash to the same backend. **There is no guarantee** five distinct cookies will split 50/50. Hashing is deterministic per key, not a uniform split promise over small key sets.

### 12.5. Requests without a cookie

```bash
for i in $(seq 1 10); do
  curl -sS -H 'Host: session.test' \
    'http://127.0.0.1:18080/sticky/counter'
done
```

Because `map` substitutes `$request_id` when `demo_sid` is absent, cookieless requests do not share an empty key. They can distribute across different backends, though not necessarily equally.

Note: the backend reports `sid="(missing)"` when no cookie is present. Do not misread that demo output as a valid session or anonymous auth.

### 12.6. When a backend stops

In the lab, stop process A or B with `Ctrl+C` in its terminal and resend requests. Depending on which peer owned the key, retry settings, network behavior, and passive failure detection, you may see errors or failover to the surviving peer.

When a key fails over to the other backend, the new peer's counter **lacks the old peer's RAM state**. Restarting the old backend starts its local counters back at zero.

This observation matters more than forcing a rigid selection trace: **sticky routing does not equal session HA**.

After the lab, stop the Node processes with `Ctrl+C` and remove your test config cleanly per environment procedures. Never run destructive tests against production backends.

## 13. Redesigning the lab into stateless backends

In the earlier lab, each backend kept `counts` in a private `Map`. To make instances interchangeable, move storage out:

```text
Before:
Backend A -> Map A
Backend B -> Map B

After:
Backend A ──┐
            ├──> Shared session store / database
Backend B ──┘
```

Now round-robin works seamlessly without losing user state between A and B, provided both backends reach the shared store and verify sessions identically.

### 13.1. Conceptual pseudocode

```text
function handleRequest(request):
    sid = readCookie(request, "sid")
    session = sharedStore.get("session:" + sid)

    if session is missing or expired:
        return HTTP 401

    authorize(session.user, request.action)

    result = performOperationUsingSharedData(session.user, request)
    return HTTP 200 with result
```

This pseudocode intentionally omits session ID generation/verification, cryptography, and attack mitigations. In real applications:

- Never trust an arbitrary `sid` without cryptographic/lookup verification.
- Never skip authorization merely because a key exists with valid syntax.
- Enforce expiration, session rotation, revocation, and permissions.
- Guard against race conditions when concurrent requests update the same cart or counter; use transactions or atomic operations where needed.

### 13.2. Which state should be shared?

| Data type | Common storage approach |
|---|---|
| Login sessions | Shared session store or tokens verifiable by every backend |
| Carts / orders | Shared database with proper transactions |
| Uploaded files needed after restarts | Shared object storage / file store or durable pipelines |
| Ephemeral disposable cache | Per-node local cache or shared cache per strategy |
| Request IDs, tracing | Controlled per-request metadata generated/propagated |
| Config / secrets | Managed config and secret distribution |
| WebSocket room state | Pub/sub or shared state store / message bus as needed |

Stateless design **does not forbid every in-process variable**. Local ephemeral caches or connection pools remain sensible as long as losing local memory **never breaks correctness or traps user sessions**.

## 14. Roadmap to migrate a stateful app to stateless

A pragmatic migration plan can follow these steps:

1. **Inventory session state:** locate where the app stores logins, carts, multi-step wizard state, CSRF tokens, WebSocket subscriptions, and correctness-critical caches.
2. **Classify state:** separate recomputable data, durable data, and single-request data.
3. **Choose a shared store:** e.g., database/shared session store with explicit TTL, security, latency, and recovery targets.
4. **Standardize deployment:** ensure every backend shares the exact same schema, cookie/token parsing, and session policy.
5. **Handle concurrent updates:** use transactions, compare-and-set, or atomic ops when concurrent requests modify user data across nodes.
6. **Test across multiple backends:** intentionally alternate a single user's requests between A and B and verify data integrity.
7. **Test failures:** restart one node while a user is logged in; confirm sessions survive or fail gracefully.
8. **Phase out stickiness:** once backends are proven interchangeable, switch from forced affinity to round-robin or `least_conn`.
9. **Monitor:** track store latency, auth errors, session misses, retries, and resource usage.

Merely switching `ip_hash` to round-robin **is not** a completed migration. You must migrate the underlying state and verify real business flows.

### Transitional approach without cutting all affinity at once

For complex stateful apps, you can keep affinity as a temporary risk buffer while moving session components out to a shared store. Avoid false confidence: sudden node crashes still lose any state not yet migrated.

Set clear milestones: what still depends on RAM, what has passed cross-node testing, and when stickiness can be retired.

## 15. Load balancing, caching, rate limits, and per-user security

### 15.1. Proxy cache can leak user-scoped responses

Nginx offers `proxy_cache` to offload backends. If a **personalized** response is cached under a shared URI-only key, other users risk seeing someone else's data.

Regardless of sticky vs. stateless routing, design caching around personalization and policy headers (e.g., `Cache-Control: private`/`no-store` where required). **Stickiness does not make a public cache key safe for private user data.**

### 15.2. Rate limiting by IP or by session?

`limit_req` can key on IP via `$binary_remote_addr`. Behind CDNs, proxies, or NAT, many users share one IP, or Nginx sees the proxy peer IP if Real IP is unconfigured.

Application-layer per-user/session rate limits should key on **verified identity**, never an arbitrary client cookie. Putting a cookie in `hash` does not make Nginx authenticate that cookie.

### 15.3. HTTPS and Secure cookies

A common topology:

```text
Client --HTTPS--> Nginx --internal HTTP--> Backend A/B
```

Set `Secure` on cookies so browsers only send them over encrypted connections. Backends must know the public scheme when issuing redirects or secure cookies; when terminating TLS at Nginx or a CDN, configure `X-Forwarded-Proto`/`Forwarded` and trusted proxies consistently.

Nginx can also proxy HTTPS to backends. Secure each hop intentionally; load distribution alone does not shield cookies from sniffing on uncontrolled internal networks.

### 15.4. Never write real session IDs to logs

Access logs exist to trace which backend served a request. Never log raw `Cookie`, `Authorization`, or session tokens.

Example log format **without leaking session IDs**:

```nginx
# Inside http:
log_format affinity_diag
    '$remote_addr "$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';
```

Inside `server`:

```nginx
access_log /var/log/nginx/affinity_diag.log affinity_diag;
```

If tracing a specific incident, generate a random correlation ID per request and join both sides via controlled tracing/logging. Never dump live auth secrets into centralized logs for debugging convenience.

## 16. Troubleshooting lost sessions and load skew

When users report “I keep getting logged out after a few clicks,” investigate layer by layer rather than staring only at HTTP 401.

| Symptom | Likely cause | Useful check |
|---|---|---|
| Login succeeds, next request returns 401 | Session stored only on the login backend | Compare A/B, session storage, and cookies |
| Fails only with multiple replicas | Unshared local state | Test hitting A and B directly with the same session |
| Same cookie bounces between A and B | Round-robin or changing sticky key | `nginx -T`, location/upstream, cookie presence |
| All users pile onto one backend | `ip_hash` behind NAT/CDN, empty cookie key, or static hash key | Check IP seen by Nginx, key distribution, upstream logs |
| When A dies, B takes traffic yet users lose sessions | Stickiness does not replicate state | Shared session store/tokens, test failover |
| Backend restart wipes carts | State kept in instance RAM/disk | Shared database/object storage |
| Users hit errors right after rollout | Key mapping shifted as node count changed | Check rollout timing, affinity, session store |
| Session cookie not sent by browser | `Secure`/`SameSite`/`Domain`/`Path`, CORS, or scheme mismatch | Browser devtools, Cookie and Set-Cookie headers |
| Same ID yet app reports expired session | TTL, clock skew, rotation, revocation, or store eviction | Session store metrics, application logs |
| Intermittent HTTP 502/504 | Unhealthy backend or network failure | `$upstream_addr`, error log, upstream status |
| WebSockets drop on deploy | Long connections bound to stopped node | Graceful shutdown, reconnect, shared messaging |

### Ordered troubleshooting procedure

**Step 1 — Verify which config handles the request.** Run:

```bash
sudo nginx -t
sudo nginx -T
```

Locate the exact `server`/`location`/`proxy_pass` and upstream name. A regex location may match instead of your prefix location and point to a non-sticky upstream.

**Step 2 — Verify session behavior at the client.** Is the cookie attached on post-login requests? Do `Secure`, `SameSite`, `Path`, and `Domain` match the real scheme, hostname, and route?

**Step 3 — Check which backend handled each request.** Log `$upstream_addr` and `$upstream_status` with correlation request IDs, avoiding real session tokens.

**Step 4 — Inspect where state lives.** Do A and B share a session store? Is any piece of data cached solely on A? Are TTLs and schemas consistent?

**Step 5 — Check trust boundaries.** With `ip_hash`, does Nginx see real client IPs or proxy IPs? With cookie hashing, can cookies be missing, rotated, or client-spoofed?

**Step 6 — Test failures and scaling.** Stop a backend in staging; add/remove peers; confirm whether users keep sessions. Never break production nodes just to verify a theory.

### Watch out for retries

Nginx can use `proxy_next_upstream` to retry another peer under certain errors. Failing over to another healthy backend **does not guarantee local session state exists there**. For side-effecting `POST`s, retries must also respect idempotency to avoid duplicate operations.

## 17. Self-check exercises

### Exercise 1 — Sessions vs. connections

A browser sends five requests over a single TCP keep-alive connection to Nginx. Are all five guaranteed to hit backend A?

**Answer:** no. Client-to-Nginx connections and upstream connections are independent hops; Nginx chooses a peer per proxied request according to the upstream and algorithm.

### Exercise 2 — Login failures under round-robin

A holds Alice's session in RAM; B does not. A sets Alice's session cookie after login. Nginx routes `GET /profile` to B.

**Answer:** B cannot find the session and returns 401 or redirects to login. The cookie was sent, yet the session data is absent on B. The durable fix is a shared session store or tokens verifiable by every backend, not merely tweaking algorithms.

### Exercise 3 — ip_hash behind a CDN

Nginx sees 10,000 users arriving from a single CDN IP. What happens with `ip_hash`?

**Answer:** requests hash to the same backend because Nginx sees the front proxy's IP. Configure trusted proxies / Real IP properly or switch strategies.

### Exercise 4 — Missing cookies in hash

Given:

```nginx
upstream pool {
    hash $cookie_demo_sid consistent;
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

If many requests arrive **without** the `demo_sid` cookie, what happens?

**Answer:** they all share an empty key and pile onto a single peer. Design a fallback for cookieless traffic, such as `map` falling back to a per-request key.

### Exercise 5 — Does consistent hashing preserve sessions on node crash?

A holds local sessions and a client hashes to A. A dies. Does consistent hashing copy the session to B?

**Answer:** no. It only chooses key-to-peer mappings; it never stores or replicates session data.

### Exercise 6 — Shared store and logout

An app puts a session ID in a cookie, and A and B both read one shared store. A user logs out and the session is revoked in the store. Why does B reject the session too?

**Answer:** because both A and B query the same source of truth and see the revoked/expired state. Implement proper TTL/revocation; deleting browser cookies alone is not enough.

### Exercise 7 — Are JWTs always completely stateless?

A backend verifies JWT access tokens locally. A user changes their password and wants all old tokens invalidated immediately. Might shared state still be needed?

**Answer:** yes. Immediate revocation, token versioning, or denylists require shared state. Self-contained JWTs do not provide instant revocation on their own.

### Exercise 8 — Per-user load skew

One user generates 80% of traffic with a sticky cookie pinned to A while many small users scatter to B. Even with fewer users on A, can A overload?

**Answer:** yes. Key-based affinity does not guarantee balanced CPU or processing cost. Monitor per-peer load and prefer stateless backends for flexible distribution.

### Exercise 9 — Sessions and WebSockets

A WebSocket client is connected to A. A restarts; will Nginx seamlessly migrate the live WebSocket connection to B without interruption?

**Answer:** no. Active connections drop; clients need reconnect logic and apps need shared state/message buses for cross-node continuity.

### Exercise 10 — Choosing a deployment strategy

A new app runs two backends backed by a shared session store, with identical auth logic on both. Do you need sticky sessions solely to keep users logged in?

**Answer:** usually no. With a working shared session store, any backend can validate requests; round-robin or `least_conn` is simpler and more flexible. Still check whether any other business data depends on a single node.

## 18. Design checklist and summary

Before running multiple backends behind Nginx, check:

- **Session data:** do user/session/cart objects live in per-backend RAM? If a node restarts, what is lost?
- **Interchangeability:** can A and B process identical requests with identical business outcomes?
- **Algorithm:** do you need round-robin, `least_conn`, or key affinity? Is the key stable and well distributed?
- **Trust boundaries:** are Real IP sources properly restricted? Does the app verify cookies?
- **Failover:** if a peer crashes, do other peers still have the sessions and data needed?
- **Scaling/rollouts:** does adding/removing instances disrupt mappings, logins, or long connections?
- **Security:** do session cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` flags, plus TTL, rotation, revocation, and CSRF protection?
- **Observability:** do you track upstream logs, session misses, and per-peer errors without leaking tokens?
- **Shared data path:** does the session store have HA, TTLs, monitoring, security, and concurrency protection?

**Key takeaways:**

1. Sticky sessions are a **backend selection mechanism**, not session storage.
2. `ip_hash` uses the client IP Nginx sees; `hash` can use cookies, yet needs empty-key fallbacks and load-skew checks.
3. Consistent hashing reduces key churn across topology changes; **it does not replicate sessions**.
4. Stateless backends let requests hit any healthy instance; business state lives in shared databases/stores.
5. Fault-tolerant applications coordinate **sessions, cookies, data consistency, failover, and rolling deployments** together, not just one line in `upstream`.

Official documentation and specs to consult during implementation:

- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `upstream`, `ip_hash`, `hash`, `weight`, and backend groups.
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html): request distribution algorithms.
- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): using `map` for cookie-based routing keys.
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): restoring client IPs from trusted proxies.
- [NGINX Plus — HTTP load balancing/session persistence](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/): session persistence features by product and version.
- [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie lifecycle and security attributes.

With multi-instance applications, the most important question is not “how do I keep sending Alice to A,” but **“if A vanishes right now, does B have everything it needs to keep serving Alice properly?”**. Answering that builds the foundation for stable load balancing and true scalability.
