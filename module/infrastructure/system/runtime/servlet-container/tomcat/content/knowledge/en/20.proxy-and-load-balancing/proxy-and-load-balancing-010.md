# Sticky Sessions, `jvmRoute`, and Session Routing

## 1. The problem when multiple Tomcats serve one application

A Java web application on Apache Tomcat often runs multiple instances behind a reverse proxy or load balancer to share load, perform rolling deployments, and limit outage impact when one machine stops. However, when an application stores state inside JVM-memory `HttpSession`s, a user's second request may land on **a different node** than the one that created the session.

Example:

~~~text
                         Browser
                       JSESSIONID=...
                            |
                            v
                    Load balancer
                     /           \
                    v             v
              Tomcat A          Tomcat B
              /shop             /shop
              Session S         No S
~~~

If the first request creates session `S` in Tomcat A's memory while the next request reaches Tomcat B, node B cannot find `S`. Users may lose shopping cart contents, login sessions, or screen state even though both nodes are healthy.

**Sticky sessions** (*session affinity*) is a routing policy where the load balancer attempts to send requests belonging to the same session back to the same backend. **`jvmRoute`** is a node identifier in Tomcat's configuration, typically appended to session IDs, allowing route-aware proxies to know which node owns that session.

This lesson focuses on coordinating Tomcat, proxies, and sessions; distinguishing sticky routing from replication/persistence; and designing failover, rollouts, and production observability.

## 2. Concepts to keep separate

| Concept | Objective | Primary component | What it does NOT guarantee |
|---|---|---|---|
| Load balancing | Distribute requests across backends | Reverse proxy / load balancer | Same-session requests always hit one node |
| Sticky sessions / affinity | Prefer sending same session to one backend | Proxy via cookie/hash/route | Preserving sessions if that node dies |
| `jvmRoute` | Attaches Tomcat `Engine` route name to session IDs | Tomcat Engine / Session Manager | Proxy understands the route without configuration |
| Session replication | Copies session state to peer nodes | Tomcat cluster / session manager | All attributes are compatible or updated instantaneously |
| Persistent/external session store | Stores state outside a single node's heap | Manager / Redis / database / session service | Zero need for concurrency strategy or security |
| Stateless application | Minimizes user state tied to a single node | App / IAM / data store | Requests no longer need authentication/authorization |

Sticky sessions solve **routing requests to where the session currently lives**. Replication or shared stores solve **allowing another node to retrieve that state when needed**. Those two goals are related, not identical.

An application that only reads from a database, uses no server-side sessions, or relies exclusively on properly verified tokens may not need affinity at all. Do not turn on sticky routing out of habit when nothing depends on node-local state.

## 3. Session IDs and the `JSESSIONID` cookie

When a Servlet calls:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "cart-42");
~~~

Tomcat creates or retrieves the existing `HttpSession`. Clients usually retain a `JSESSIONID` cookie, illustrated here:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=4F0A8B23C5.tomcatA; Path=/shop; Secure; HttpOnly
Content-Type: text/plain

OK
~~~

Subsequent request:

~~~http
GET /shop/cart HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=4F0A8B23C5.tomcatA

~~~

In this example, the portion before the dot is an opaque session identifier, and `.tomcatA` is the **route suffix** set by Tomcat when its `Engine` has `jvmRoute="tomcatA"`. Real session IDs must be sufficiently random and unpredictable; the string above is shortened strictly for readability.

Key points:

- Cookies usually carry only the session identifier—**not cart objects or authorization roles**.
- Cookie values are sensitive session credentials; never print them in logs or public dashboards.
- The route suffix is only a routing hint—**not proof of access rights**.
- If a browser clears cookies, changes `Path`/`Domain`, or blocks them due to `SameSite`/`Secure`, the proxy loses the route hint needed for affinity.
- Servlet containers can support URL-embedded session IDs via `;jsessionid=...` when cookies fail, though that carries distinct security trade-offs.

When multiple applications share one `Host`, design cookie `Path` and naming carefully to avoid session collisions across Contexts.

## 4. `jvmRoute` is configured at the `Engine` level

`jvmRoute` is an attribute of the **Tomcat `Engine`**, usually set in `conf/server.xml`. Node A example:

~~~xml
<Service name="Catalina">
    <Connector port="8080"
               address="10.20.10.11"
               protocol="org.apache.coyote.http11.Http11NioProtocol" />

    <Engine name="Catalina"
            defaultHost="shop.internal"
            jvmRoute="tomcatA">
        <Host name="shop.internal"
              appBase="webapps"
              unpackWARs="true"
              autoDeploy="false" />
    </Engine>
</Service>
~~~

Matching Node B:

~~~xml
<Engine name="Catalina"
        defaultHost="shop.internal"
        jvmRoute="tomcatB">
    <Host name="shop.internal"
          appBase="webapps"
          unpackWARs="true"
          autoDeploy="false" />
</Engine>
~~~

These fragments illustrate structure only; place `jvmRoute` inside your existing `server.xml` rather than creating duplicate `Engine`/`Service` blocks arbitrarily.

Operational rules:

1. Every Tomcat `Engine` sharing **the same backend pool** needs a distinct, stable route ID.
2. Each node's `jvmRoute` must match the route name used by the proxy to map that backend.
3. If running multiple instances on one host, never assign the same physical hostname as everyone's route.
4. When replacing Pods dynamically, establish a per-Pod/backend route ID lifecycle policy; never share one route across two live backends unless the proxy disambiguates them uniquely.
5. Changing `jvmRoute` while sessions remain active alters routing; treat it as a deployment change requiring testing.

**Configuring `jvmRoute` does not turn Tomcat into a load balancer.** It simply supplies an identifier for an upstream component to read and act upon. The proxy must be configured to match.

## 5. Route names must match on both ends

Simple mapping:

| Tomcat backend | Engine `jvmRoute` | Proxy route | Context |
|---|---|---|---|
| `10.20.10.11:8080` | `tomcatA` | `tomcatA` | `/shop` |
| `10.20.10.12:8080` | `tomcatB` | `tomcatB` | `/shop` |
| `10.20.10.13:8080` | `tomcatC` | `tomcatC` | `/shop` |

If Tomcat A issues `JSESSIONID=...tomcatA` while the proxy knows only a backend named `node01`, route-based affinity fails or falls back per proxy policy.

Do not treat the route suffix as an IP address or DNS record. It is a **routing label**; how labels map to backends belongs to the proxy. Short names unrelated to IPs work fine as long as they stay consistent and free of unintended collisions.

If one instance hosts multiple `Host`s and `Context`s under the same `Engine`, `jvmRoute` still lives on the `Engine`, not per Servlet or WAR.

## 6. Who selects the backend for the very first request?

An initial request has no `JSESSIONID`, so the proxy has no route suffix to look up. The proxy selects a backend using a load-balancing algorithm such as round robin, least connections, weighted selection, or another policy.

Flow:

~~~text
Request #1, no cookie yet
      |
      v
Proxy selects Tomcat B via load balancing
      |
      v
Tomcat B creates session S.tomcatB
      |
      v
Response Set-Cookie: JSESSIONID=S.tomcatB
      |
      v
Browser stores cookie

Request #2, carries cookie S.tomcatB
      |
      v
Proxy recognizes route tomcatB
      |
      v
Tomcat B processes and reads same session S
~~~

This highlights the difference between **initial backend selection** and **maintaining affinity**. Round robin works perfectly well for first requests; sticky policy then governs whether follow-up requests prefer the original backend.

If the first request creates no session because the Servlet never calls `getSession()`, no routing cookie is issued yet. The proxy may send the next request to a different node without losing state, because no server-side session exists yet. Once a later request creates a session, route affinity kicks in.

## 7. The proxy must actually parse the session route

A route-aware sticky proxy typically:

1. Reads the `Cookie` header.
2. Locates `JSESSIONID` for the matching Context.
3. Extracts the route suffix from the session ID or reads a dedicated routing token.
4. Looks up that route in its backend table.
5. Sends the request to that backend if available, or applies failover policy if unavailable.

Not every proxy understands `JSESSIONID=...tomcatA` out of the box. A "sticky sessions enabled" toggle in some proxies issues **its own separate persistence cookie** instead of parsing Tomcat's suffix. Distinguish those two mechanisms to avoid deploying a broken configuration.

Nor can IP affinity prove suffix routing works: requests from one IP may stick to node A even while a cookie points to `tomcatB`, depending on proxy configuration.

Verify directly with a node marker and protected access logs rather than assuming a dot inside the cookie means routing works.

## 8. Apache HTTP Server example with `mod_proxy_balancer`

Apache HTTP Server can load-balance HTTP across multiple Tomcats and label each backend member via `route`.

**Illustrative** configuration example:

~~~apache
<Proxy "balancer://shopcluster">
    BalancerMember "http://10.20.10.11:8080" route=tomcatA
    BalancerMember "http://10.20.10.12:8080" route=tomcatB
    ProxySet lbmethod=byrequests stickysession=JSESSIONID|jsessionid
</Proxy>

ProxyPreserveHost On

ProxyPass        "/shop/" "balancer://shopcluster/shop/"
ProxyPassReverse "/shop/" "balancer://shopcluster/shop/"
~~~

Paired with:

~~~xml
<!-- Node A -->
<Engine name="Catalina" defaultHost="shop.internal"
        jvmRoute="tomcatA">
    <!-- Host ... -->
</Engine>

<!-- Node B -->
<Engine name="Catalina" defaultHost="shop.internal"
        jvmRoute="tomcatB">
    <!-- Host ... -->
</Engine>
~~~

Explanation:

- `BalancerMember` declares each backend and its route name.
- `lbmethod=byrequests` picks backends when no stickiness applies.
- `stickysession=JSESSIONID|jsessionid` is the common Apache `mod_proxy_balancer` syntax reading session IDs from cookies or URL path parameters respectively.
- `ProxyPass` and `ProxyPassReverse` route URLs and rewrite certain backend redirect headers.
- `ProxyPreserveHost On` forwards the original `Host`, subject to virtual-host and trust policies.

Required Apache modules must be loaded, and exact syntax/capabilities must match your HTTP Server, `mod_proxy`, `mod_proxy_balancer`, and balancer method versions. This is not a complete vhost file: TLS, logging, timeouts, firewalls, header sanitization, and Manager restrictions must be configured separately.

**Security:** Backend port 8080 in this example must accept connections only from the proxy or approved internal sources. Never let Internet clients bypass the proxy and hit Tomcat directly when security controls sit at the proxy.

## 9. `mod_jk` and AJP: same principle, different protocol

In legacy Tomcat deployments or systems deliberately using AJP, Apache HTTP Server can use **`mod_jk`** with a worker configuration file.

Conceptual `workers.properties` example:

~~~properties
worker.list=shoplb

worker.tomcatA.type=ajp13
worker.tomcatA.host=10.20.10.11
worker.tomcatA.port=8009

worker.tomcatB.type=ajp13
worker.tomcatB.host=10.20.10.12
worker.tomcatB.port=8009

worker.shoplb.type=lb
worker.shoplb.balance_workers=tomcatA,tomcatB
worker.shoplb.sticky_session=1
~~~

Example Apache mount directives:

~~~apache
JkWorkersFile "/etc/httpd/conf/workers.properties"
JkMount "/shop/*" shoplb
~~~

In standard `mod_jk` setups, worker names inside the load balancer pair with Tomcat's `jvmRoute` for session stickiness. Hence worker names `tomcatA` and `tomcatB` match the Engine routes.

AJP carries its own security requirements: network isolation, binding Connectors to specific interfaces, configuring secrets required by your Tomcat version, and restricting request attributes. The snippet above **cannot** be copied as-is into production if the AJP Connector requires a `secret` not configured on the proxy.

Do not enable AJP solely to get sticky sessions. HTTP reverse proxies also support affinity while keeping cleaner protocol boundaries. Choose AJP only when backed by an evaluated technical need and operational familiarity.

## 10. Nginx and HAProxy: do not confuse affinity modes

Nginx, HAProxy, and cloud load balancers support various routing modes, yet you must not assume they all read `jvmRoute` out of `JSESSIONID` like Apache `mod_proxy_balancer`.

Common mechanisms:

| Mechanism | Data used for routing | Relationship to `jvmRoute` |
|---|---|---|
| IP hash | Client IP observed at proxy | Does not read `jvmRoute` automatically |
| Cookie hashing | One or more cookie values | May keep backend pinned by hash without parsing route suffix |
| Proxy-issued persistence cookie | Separate route cookie set by proxy | May not need `jvmRoute` at all |
| Route extraction from `JSESSIONID` | Suffix attached by backend to session ID | Needs explicit proxy support or parsing rules |
| Application-provided route token | Cookie/header issued by app for proxy | Requires separate security and lifecycle controls |

For example, Nginx OSS supports `ip_hash` or generic `hash` on upstreams, which is **not equivalent** to parsing `tomcatA` from `JSESSIONID`. Behind large NATs, IP hash collapses many users onto one node; when mobile IPs shift, affinity shifts too.

HAProxy offers cookie persistence and stick tables, though configuration varies by version, HTTP/TCP mode, and cookie strategy. Never copy a `cookie prefix` or `stick on` rule without testing actual cookie emission and routing.

**Rule:** document explicitly in operations docs "What is the proxy sticking on?" and prove it using a cookie jar and node marker—never rely on the vague label "sticky."

## 11. Route-suffix stickiness vs. proxy-cookie stickiness

Two conceptual patterns:

**A. Tomcat route suffix**

~~~text
Tomcat A sets cookie:
JSESSIONID=session123.tomcatA

Proxy reads tomcatA -> routes to backend A.
~~~

**B. Separate cookie issued by proxy**

~~~text
Tomcat sets:
JSESSIONID=session123

Proxy also sets:
BACKEND_ROUTE=tomcatA

Proxy reads BACKEND_ROUTE -> routes to backend A.
~~~

Either pattern keeps same-session requests on one backend when properly configured. Case B does not require Tomcat to append a suffix if the proxy tracks routes independently. Systems can also run both layers, though you must evaluate conflicts during failover or session rotation.

When the proxy issues its own cookie, align `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` with your HTTPS architecture. Route labels need not be cryptographic secrets, yet clients must never be able to manipulate route cookies to bypass security policies.

Under either approach, the backend must enforce authentication and authorization itself. A route cookie is not an authorization credential; it is only a routing hint.

## 12. Is session affinity a form of caching?

No. Affinity is a **backend selection** decision. Where session data resides still depends on the Session Manager and architecture.

Example:

~~~text
Client -> Proxy -> Tomcat A (session memory)
                        |
                        +-- userId
                        +-- cartId
                        +-- preference
~~~

If Tomcat A restarts, in-memory attributes vanish even if the proxy keeps routing `tomcatA` back to A. When requests hit A again after restart, old sessions survive only if persistence or replication exists under compatible conditions.

An ideal pattern for resilient applications stores only **small identifiers** in the session rather than large object graphs, keeping core business state in durable databases or services.

Never treat sticky sessions as a replacement for transactions, distributed locking, or idempotency. Two concurrent requests from the same user can hit **the same node** at once and race while mutating `HttpSession`; affinity does not solve thread safety.

## 13. Failover without replication

Suppose the browser holds `JSESSIONID=S.tomcatA` while A owns session `S`. When A stops:

~~~text
Browser cookie: S.tomcatA
          |
          v
Proxy sees tomcatA is DOWN
          |
          +--> Policy 1: return error / no failover
          |
          +--> Policy 2: route request to Tomcat B
                                    |
                                    v
                             No session S
                                    |
                                    v
                         Create new session or
                         prompt re-login
~~~

Response depends on balancer policy and application design:

- **Strict stickiness:** if the pinned backend is unavailable, the proxy refuses to shift the session elsewhere to avoid state loss or unpredictable side effects.
- **Failover allowed:** proxy sends to a healthy backend; missing session `S`, the app handles the uninitialized session cleanly.
- **Externalized state:** node B queries the shared store and resumes the session per shared design.
- **Replication:** B already holds a replicated copy via cluster sync, subject to sync lag and compatibility limits.

Never equate "load balancer supports failover" with "users never get logged out." If state lived only on A's heap, B cannot reconstruct A's session attributes from a cookie string alone.

## 14. Affinity, availability, and trade-offs

Evaluate separate goals:

| Goal | Sticky-only | Replicated / shared session | Minimal-state design |
|---|---|---|---|
| Avoid bouncing nodes mid-session | Good when route stays stable | Can still pair affinity to cut load | Often unnecessary |
| Keep sessions when a node crashes | Not guaranteed | Possible depending on sync & data | State reconstructible |
| Operational simplicity | Relatively simple | Higher complexity | Requires app redesign |
| Network/state overhead | Low session-copy cost | Replication/store overhead | Shifts cost to tokens/DB/cache |
| Elastic scale-out/scale-in | Constrained by pinned sessions | Better when cleanly architected | Usually most flexible |
| Risk when routes shift | Session lost without shared state | Reduced, though not zero | Lower when logic is stateless |

Sticky-only is a valid choice if the app tolerates re-login on node failure and recovers critical workflow state from durable storage. For strict HA SLAs or long-running workflows, evaluate replication, shared session stores, or moving business state into durable stores.

## 15. Session replication in Tomcat

Tomcat offers clustering and session managers capable of replicating session state across nodes in suitable setups. Well-known implementations across Tomcat branches include `DeltaManager` and `BackupManager`, though exact usage and behavior depend on version and topology.

Principles:

- Session mutations on node A propagate to node B over the cluster channel.
- Session attributes must support serialization/marshalling required by the Manager.
- Network latency, cluster membership changes, split-brains, and incompatible classes can slow or break replication.
- Replication does not turn `HttpSession` into an ACID transactional database.
- Sticky sessions often remain beneficial alongside replication to reduce sync chatter and write contention.

Never turn on clustering by copying an old XML snippet without understanding multicast/unicast membership, transport security, bind interfaces, Manager type, and cluster firewall rules.

A session-replicated cluster still requires real failover drills—do not stop testing after confirming the app boots.

## 16. `JvmRouteBinderValve` and rewriting routes after failover

In some Tomcat cluster setups, `JvmRouteBinderValve` updates the route suffix on a session ID when requests fail over to another node. This stops clients from repeatedly presenting the dead node's route and forcing proxy fallbacks on every request.

Conceptual flow:

~~~text
Initially:
  Cookie = S.tomcatA
  Node A owns session S.

Node A fails; proxy fails over to Node B.
  Node B accesses session S via replication.
  Route binder updates ID/route accordingly:
    S.tomcatA -> S.tomcatB

Client adopts updated cookie.
  Subsequent requests route directly to Node B.
~~~

This mechanism is **conditional** and depends on topology, Manager/cluster Valves, Tomcat version, and proxy cookie handling. Never assume single-node Tomcat or bare `jvmRoute` includes automatic route rebinding.

Changing session identifiers is security-sensitive. Test compatibility with old-session detection, URL session IDs, sticky routing, login/logout, and auditing. Never log raw session IDs just to verify route rebinding works.

If the proxy also rewrites route/session cookies on its own, avoid letting both proxy and Tomcat mutate the same cookie independently without a unified contract.

## 17. Disk session persistence is not failover

`StandardManager` can persist sessions across clean shutdown/startup cycles under certain conditions; `PersistentManager` supports pluggable Stores. Yet neither **automatically gives another node B a copy of A's sessions**.

Distinguish:

- **Same-instance restart:** sessions can reload after a clean shutdown if serialized cleanly, files remain intact, classes stay compatible, and sessions have not expired.
- **Failover to a different instance:** requires replication/shared storage or shared-state app design—not a local file sitting on A.
- **Crash or lost volume:** heap and local file state can vanish.
- **Deploying a new WAR:** serialized session attribute classes may fail deserialization even if copied over.

Sticky routing helps **hit the right node** while it stays alive; it does not turn local disk files into distributed state.

For critical durability, never keep primary payment, order, or core transaction state solely inside `HttpSession`.

## 18. Alternatives: external session stores and stateless design

Another architectural path moves session data into a shared store—such as framework-backed external session stores—or minimizes server-side session reliance.

~~~text
           Browser
              |
              v
        Load balancer
           /     \
          v       v
       Node A    Node B
          \       /
           v     v
        Shared session store
                |
                v
        Durable business data
~~~

Distinguish **shared session stores** from **business databases**: they have distinct lifecycles, TTLs, and consistency needs. Shared stores must address atomic updates, optimistic concurrency, expiration, eviction, encryption, and store availability.

If adopting stateless tokens such as JWT:

- Every request must still verify signatures, expiration, audience, issuer, and authorization.
- Revocation/logout, key rotation, and replay defenses must be designed explicitly.
- Never pack large sensitive or fast-changing state into tokens.
- Stateless tokens do not mean the overall architecture needs no database or cache.

Never swap stateful sessions for JWTs merely to avoid configuring sticky sessions; that is a major security and architectural shift requiring its own analysis.

## 19. Why are routes not user authentication?

Clients can edit the `.tomcatA` suffix in their `Cookie` header. Proxies may route elsewhere based on that modified suffix if configured to trust cookies. Therefore:

- Never embed roles, permissions, or user IDs into the route.
- Never treat "routed to backend A" as proof the user is logged in.
- Backends must still enforce high-entropy session IDs and real auth checks.
- Never grant internal privileges because a request arrived via a specific backend route.
- Network firewalls must still prevent clients from hitting Tomcat directly and bypassing proxy security controls.

If a client changes `.tomcatA` to `.tomcatB` while the session exists only on A, B must never treat the remaining ID prefix as a valid user. Safe behavior treats the session as nonexistent/new and prompts re-authentication per application rules.

Attackers may also send cookies with bogus routes to trigger routing errors or uneven load. Proxies need clear fallback/error handling and must never interpolate unvalidated routes into hostnames (preventing route-based SSRF).

## 20. Session fixation, ID rotation, and login/logout

Upon successful user authentication, prevent **session fixation** by rotating the session ID via container/framework APIs.

Jakarta Servlet example:

~~~java
HttpSession session = request.getSession();
request.changeSessionId();
session.setAttribute("userId", authenticatedUserId);
~~~

`changeSessionId()` replaces the identifier of the active session through the container. When Tomcat uses `jvmRoute`, the new session ID should preserve the node's route suffix; test proxy routing across login, logout, and framework upgrades.

On logout, invalidate the session per policy:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Notes:

- Deleting a cookie client-side and invalidating the server-side session are separate actions.
- Rotation changes the `JSESSIONID` value; proxies must not cache stale route bindings contrary to contract.
- The route suffix is not a secret, whereas the session ID itself **is** a secret.
- Never record full `Cookie` or `Set-Cookie` headers in access logs, distributed traces, or analytics.

Login flows often fire concurrent requests; test AJAX/WebSocket calls and overlapping requests carrying pre-rotation cookies.

## 21. Cookie `Path`, `Domain`, `Secure`, `HttpOnly`, and `SameSite`

Sticky routing relies on browsers actually sending the cookie on matching requests. Example:

~~~http
Set-Cookie: JSESSIONID=opaque.tomcatA; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

| Attribute | Meaning | Impact on affinity |
|---|---|---|
| `Path` | URL path scope for sending cookie | Wrong `Path` stops browsers from sending session ID |
| `Domain` | Hostname scope for sending cookie | Host changes or wrong `Domain` drops cookies |
| `Secure` | Send only over secure connections per browser rules | Requires accurate client-facing HTTPS |
| `HttpOnly` | Restricts JavaScript access to cookie | Does not block proxies from reading `Cookie`, protects session ID |
| `SameSite` | Restricts cross-site cookie transmission | Can affect SSO or embedded/cross-site flows |
| `Max-Age`/`Expires` | Cookie persistence lifetime | Cookie may expire before server session expires |

Tomcat and frameworks manage session cookies via `SessionCookieConfig`, Context `CookieProcessor`, or version-specific settings. Do not manually emit `Set-Cookie` for `JSESSIONID` in another Servlet without coordinating with container cookie generation, or duplicate cookies with conflicting `Path`/`Domain` can appear.

When TLS terminates at a reverse proxy, configure proxy-aware scheme and security flags accurately. Internal backend HTTP must never cause the app to issue session cookies without `Secure` when external users connect over HTTPS.

## 22. URL rewriting and `;jsessionid`

The Servlet API supports URL rewriting to embed session IDs in URLs when needed, for example:

~~~text
https://shop.example.com/shop/cart;jsessionid=opaque.tomcatA
~~~

Downsides of URL rewriting:

- Session IDs leak into browser history, `Referer` headers, proxy/access logs, and shared links.
- Complicates CDN/proxy caching and canonical URLs.
- Proxies must specifically support parsing routes from path parameters.
- Bookmarking or sharing URLs leaks active session credentials.

For modern web apps, prefer secure session cookies and **disable URL-based session tracking** unless strictly required. Proxies then deal solely with cookies or equivalent affinity tokens.

If legacy cookie-less clients force URL rewriting, audit security, proxy routing, link generation, encoding, and log redaction carefully. Never treat URL rewriting as a quick workaround when cookies fail due to misconfiguration.

## 23. Reverse proxy headers and backend path security

In this topology:

~~~text
Browser --HTTPS--> Proxy --HTTP/HTTPS--> Tomcat
~~~

Proxies may pass `X-Forwarded-For`, `X-Forwarded-Proto`, and `Host`. Yet forwarded headers **can be spoofed by clients** unless the proxy overwrites inbound headers and Tomcat trusts only authorized sources.

Requirements:

1. Only approved proxies can reach Tomcat backend ports.
2. Proxies normalize or strip client-supplied forwarded headers outside policy.
3. Tomcat configures `RemoteIpValve` or proxy-aware settings trusting strictly approved proxies.
4. Redirect URLs and cookie flags reflect external HTTPS and hostnames.
5. Never let public clients connect directly to 8080/8009 when security enforcement lives on the proxy.

Even with accurate proxy routing, a wrong `X-Forwarded-Proto` triggers redirect loops or causes browsers to drop `Secure` cookies—making affinity appear broken even though `jvmRoute` was fine.

When using AJP, enforce network isolation and Connector `secret`s. Sticky sessions do not make an AJP port safe if exposed to untrusted networks.

## 24. One Tomcat with multiple Contexts and multiple sessions

One `Engine` can host:

~~~text
Tomcat A, jvmRoute=tomcatA
  /shop
  /billing
  /reports
~~~

Each Context maintains its own Session Manager and session namespace. Sharing the `.tomcatA` suffix **does not mean** a `/shop` session grants access to `/billing`. Cookie `Path` and Context scoping must stay properly isolated.

Watch out if multiple Contexts set `JSESSIONID` with broad `Path=/` on the same Domain: browsers may send multiple cookies with the same name or the wrong cookie to an app—producing subtle bugs that are hard to trace.

Applications under one Engine can have differing affinity needs:

- `/shop` keeps state in session memory and needs stickiness.
- `/billing` is stateless and may not need stickiness.
- `/reports` runs async jobs and relies on worker queues rather than sessions.

Do not force affinity across an entire Host just for one Context if your proxy supports per-application route policies.

## 25. WebSocket, Server-Sent Events, and long-lived requests

Session affinity governs HTTP request routing, whereas WebSockets and streaming behave differently:

- **WebSocket:** once the handshake succeeds, a TCP/WebSocket connection stays pinned to the chosen backend for its lifetime. If that node dies, the socket breaks; sticky sessions cannot resurrect a live WebSocket tunnel.
- **Server-Sent Events (SSE):** long-lived HTTP stream; browsers reconnect automatically on drops. New connections need an appropriate backend if stream state lives per node.
- **Long polling:** sequential HTTP requests that may need affinity to read node-local state.
- **Long uploads/downloads:** draining needs sufficient grace time or explicit close handling.

When using WebSockets for interactive state, implement dedicated reconnect and state-sync protocols. Never assume a `jvmRoute` suffix in `JSESSIONID` guarantees reconnections recover missed messages.

## 26. How do health checks and readiness affect routing?

Load balancers need to know which backends accept new requests. Example:

~~~text
GET /shop/internal/health/ready
Expected: 200 when READY; 503 when NOT_READY
~~~

When a sticky-routed backend turns `NOT_READY`, the proxy faces a choice:

- Fail over to another backend: risks losing sessions if state is not shared.
- Return an error or wait: preserves local-state semantics but disrupts user experience.
- Retry after delay: safe only for retryable requests; never blindly retry non-idempotent `POST`s.
- Controlled drain: stop assigning new sessions while letting existing sessions wrap up if the node remains healthy.

Therefore, **health policy and affinity policy must be designed together**. Never tune probe `failureThreshold` without deciding how cookies pinned to an ejected node behave.

Readiness should probe the exact Context and critical prerequisites—never misuse admin-privileged Tomcat Manager endpoints merely to check port/app liveness.

## 27. Draining and rolling deployments

When taking node A out for updates:

~~~text
        Proxy pool: A, B, C
                  |
             A -> DRAINING
                  |
     Stop assigning new sessions to A
                  |
       Finish in-flight requests
                  |
     Existing sessions on A need a plan:
       - wait out completion,
       - migration/replication,
       - or accept re-creating sessions
                  |
             Stop / deploy A
                  |
             A -> READY
~~~

Trade-off: with sticky-only sessions and a 30-minute timeout, waiting for **every** session to expire naturally makes rollouts drag on forever. In most systems, you cannot simultaneously achieve instant rollouts, zero session replication, and zero session interruptions.

Practical choices:

1. **Rolling restarts with bounded drain windows:** accept that some idle users re-authenticate.
2. **Replication / external session stores:** minimize session loss during shifts.
3. **Blue/green:** keep old environments alive across a transition window with clear session/version routing.
4. **User-cohort canarying:** shift new sessions gradually instead of bouncing active sessions arbitrarily.
5. **Minimal-state design:** reduce dependence on node-bound session memory.

Before upgrading app versions, verify session attribute compatibility between old and new WARs. Byte-level replication succeeding does not prove the updated app can deserialize and interpret old session classes safely.

## 28. Scale-out, scale-in, and route stability

Autoscaling adds and removes backends dynamically. If route IDs are generated randomly on every boot without updating proxy mappings, existing session routes break.

Principles:

- A route ID represents **a backend's identity inside the pool**, needing uniqueness and sync with proxy service discovery.
- Proxy discovery must update route mappings as nodes join and leave.
- Never reuse the same route across two concurrently active nodes.
- If a route name is recycled after an old node dies, consider that stale session cookies may land on a fresh node lacking old state.
- Coordinate session/cookie TTLs, drain durations, and scale-in speeds.

In Kubernetes, Pod IPs and names are ephemeral. Never bake a static `jvmRoute="tomcatA"` into a container image scaled to 10 replicas if affinity expects unique routes. Use per-Pod/instance route injection or select an affinity mode suited to your Service/Gateway.

Kubernetes Service `sessionAffinity: ClientIP` is **IP-based affinity**, not `JSESSIONID` suffix parsing; it struggles when users share NAT or Pods churn. Do not confuse it with `jvmRoute` routing.

## 29. Observing affinity: what should you measure?

Useful metrics:

| Signal | Question answered |
|---|---|
| Requests per backend | Is load distributed fairly? |
| Affinity hit/miss | Are requests hitting their intended route/session backend? |
| Fallback/failover count | How many sessions shifted when backends turned unavailable? |
| New session rate | Did session creation spike right after deploys/failovers? |
| HTTP `401`/`403`/login redirects | Are users getting logged out or losing state? |
| Session count per node | Is one node accumulating disproportionate state? |
| Backend readiness & latency | Are sticky-loaded nodes saturating? |
| Unrecognized routes | Are proxies receiving stale or invalid route suffixes? |
| Session serialization/replication errors | Can standby nodes actually load replicated state? |
| Proxy `502`/`503` and retries | Are failover requests failing or duplicating work? |

**Never log full session IDs** to analyze affinity. Record backend labels, route IDs, affinity status, independent correlation IDs, and timestamps; if session correlation is needed for an approved investigation, mask or hash IDs per privacy and retention rules.

Route labels keep low cardinality when backend counts are controlled. Never use raw cookies, user IDs, or request IDs as metric labels—that causes cardinality explosions and leaks sensitive data.

## 30. Hands-on exercise: two Tomcat nodes and a cookie jar

**Objective:** verify route suffixes and affinity with a small lab app. Run only on staging environments you manage.

### Setup

1. Provision Tomcat A and B running the same test `shop.war`.
2. Set `jvmRoute="tomcatA"` on Engine A and `jvmRoute="tomcatB"` on Engine B.
3. Configure a proxy balancer with matching route mappings and valid health checks.
4. Leave session replication disabled initially so sticky vs. failover behavior is obvious.
5. Block backend access from networks outside the test scope.
6. Provide a way to identify which node served each request **without printing the full session ID**.

Lab Servlet example:

~~~java
package com.example.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/lab/affinity")
public class AffinityLabServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession();
        Integer visits = (Integer) session.getAttribute("visits");

        // Lab-only for sequential requests; not atomic
        // if concurrent requests share the same HttpSession.
        int next = (visits == null) ? 1 : visits + 1;
        session.setAttribute("visits", next);

        String node = System.getenv("HOSTNAME");
        if (node == null || node.isBlank()) {
            node = "node-unknown";
        }

        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Lab-Node", node);
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("visits=" + next);
        response.getWriter().println("isNew=" + session.isNew());
    }
}
~~~

On VMs, `HOSTNAME` may be unset or differ from Tomcat's route ID; set a dedicated node-marker env var if needed. Header `X-Lab-Node` in this example **is not authentication evidence** and must never drive authorization decisions.

### Sending requests with the same cookie jar

~~~bash
curl -i -c lab-cookies.txt -b lab-cookies.txt \
    https://shop.example.com/shop/lab/affinity

curl -i -c lab-cookies.txt -b lab-cookies.txt \
    https://shop.example.com/shop/lab/affinity

curl -i -c lab-cookies.txt -b lab-cookies.txt \
    https://shop.example.com/shop/lab/affinity
~~~

Expected results with working sticky sessions and healthy nodes:

- First request hits proxy-selected A or B.
- Cookie is saved by browser/curl under matching `Path`, `Secure`, and `Domain`.
- `X-Lab-Node` stays pinned to the same backend on subsequent requests.
- `visits` increments 1, 2, 3 across sequential calls as memory retains the session.
- `isNew` is `true` only on the initial call, then `false`.

**Protect `lab-cookies.txt`:** it contains a live session ID. Never commit it, never share it, and delete it per procedure after the lab. Never paste raw `Set-Cookie` headers into tickets or dashboards to report results.

### Testing failover

1. Pick the node currently holding the session and remove it from the pool cleanly.
2. Send the next request using the same cookie jar.
3. Observe whether the proxy returns an error or fails over to the surviving node.
4. When shifted to a node lacking session replication, observe `isNew` and `visits`.
5. Enable a properly designed state-sharing/replication mechanism in staging, repeat, and compare.
6. Verify how route suffixes/cookies/affinity behave once the original node rejoins the pool.

Never shut down a production node serving real users just to test session affinity. Keep every drill scoped and reversible.

## 31. Common error diagnosis table

| Symptom | Possible cause | What to check |
|---|---|---|
| Every request hits a different node despite `JSESSIONID` | Stickiness disabled on proxy or route suffix unsupported | Route config, cookie parsing, node marker |
| Cookie carries `.tomcatA` yet proxy routes to B | Route mismatch, A is down, or fallback policy triggered | Compare Engine `jvmRoute` and `BalancerMember` `route` |
| No suffix appears on `JSESSIONID` | Engine missing `jvmRoute`, app sets custom cookie, or proxy issues own cookie | Check `server.xml`, session creation, and live cookies |
| Cookie present yet every request creates a new session | Wrong cookie `Path`/`Domain`/`Secure`/`SameSite`, or ID missing in Manager | Test with cookie jar, check Context/cookies and Tomcat session logs |
| Session lost right after login | Session ID rotation, wrong redirect/proxy scheme, or wrong route | Trace login sequence and cookie flags safely |
| When A dies, all users on A log out | Sticky-only with RAM-only sessions on A | Consider replication/store or UX handling |
| When A dies, proxy returns `503` instead of B | Strict affinity or B is `NOT_READY` | Check failover policy and readiness probes |
| Two nodes share the same route | Image/config emits duplicate `jvmRoute` | Assign unique per-instance route IDs |
| Load piles onto one node | IP hash/NAT, long-lived sessions, or skewed weights | Measure session counts, request distribution, and balancing mode |
| Stale routes fail after autoscale | Old backend route deleted or new Pod lacks state | Service discovery, cookie TTL, failover |
| Route cookie right yet user gets `403` | Authorization lacks role—not necessarily lost session | Check Realm, security constraints, and `Principal` |
| WebSockets drop during rollout | Upgraded tunnel bound to closing backend | Design reconnect, drain timeout, and state recovery |
| AJP fails to connect | Firewall/secret/bind mismatch | Check network, Connector, and `mod_jk`/proxy config |
| Proxy redirects back to HTTP | Wrong forwarded scheme/host | Check trusted proxies and `RemoteIpValve` |
| Replication enabled yet sessions still vanish | Non-serializable attributes, cluster comm failure, version skew | Check Manager, cluster logs, class compatibility |

Investigation order: **client cookie → public proxy → route mapping → backend health → Engine `jvmRoute` → exact Host/Context → Session Manager → replication/store → business logic**. An HTTP `401` or `403` does not automatically mean sticky sessions broke; distinguish lost sessions from missing permissions.

## 32. Production checklist

**Design and configuration**

- Determine whether the app truly requires server-side session affinity.
- Pick one clear sticky mechanism: route suffix, proxy persistence cookie, IP hash, or explicit alternative.
- If using `jvmRoute`, configure a unique, stable value per Engine on each backend.
- Keep Tomcat route IDs aligned with proxy/`mod_jk` configurations.
- Ensure health/readiness and failover policies share a clear contract.
- Define behavior when a session's pinned node becomes unavailable.
- Verify `Host`, Context path, and cookie `Path`/`Domain`/`Secure`/`SameSite`.

**Security and data**

- Never treat route suffixes as authentication or authorization.
- Enforce HTTPS at the edge and protect backend hops per threat model.
- Block clients from bypassing proxies and distrust unauthorized forwarded headers.
- Protect `JSESSIONID`; never log or paste session IDs into tickets or metric labels.
- Rotate session IDs on login to prevent fixation.
- Never store critical business data solely inside session memory.

**Operations and testing**

- Test three sequential requests using a cookie jar and node marker.
- Test node failover both with and without replication/shared state.
- Test login/logout, URL rewriting (if enabled), session timeouts, and cookie rotation.
- Test rollouts, draining, autoscaling, and route ID stability during node replacement.
- Monitor abnormal new-session spikes, affinity hit/miss, fallbacks, error rates, and per-node load.
- Maintain a rollback plan when proxy and Engine `jvmRoute` configs fall out of sync.
- Consider eliminating stickiness once stateless architecture or shared session stores meet requirements.

## 33. Conclusion

**Sticky sessions** are a routing policy that steers same-session requests back to the backend holding their state. In Tomcat, **`jvmRoute`** supplies an Engine-level routing label typically appended after a dot in `JSESSIONID`. For this to work, the proxy must be explicitly configured to parse that route and map it to healthy backends.

Sticky routing **is not session replication, session persistence, authentication, or a guarantee of high availability**. When a node dies or gets replaced, applications lose local sessions unless paired with state sharing or other recovery mechanisms. Combine accurate route mapping, cookie security, proxy health/readiness, failover policies, draining, and multi-node testing before going to production. A scalable system knows precisely **where session state lives, who routes requests, and what happens when that backend disappears**.
