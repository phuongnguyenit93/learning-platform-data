# Sticky Sessions and Routing Trade-Offs

Sticky sessions, or session affinity, is a policy that prefers routing related requests to the same backend. In an identity system, it can help reduce remote state reads or transfers over the network, yet it can also skew load and prolong dependence on a slow node. Routing policy needs to be evaluated alongside Keycloak version, session storage approach, request types, and failover mechanisms.

Within the **HA and Performance** chapter, this lesson explains sticky sessions in Keycloak and the trade-offs of routing choices. The content applies to OIDC/SAML, multi-step logins, refresh tokens, and general cluster operations; it does not depend on Java or Spring.

## 1. Objectives and Version Notes

After this lesson, learners can:

- Distinguish session affinity from authentication, session storage, and cache synchronization.
- Identify which requests carry browser cookies and which usually do not.
- Explain the route cookie mechanism historically used in Keycloak.
- Compare cookie affinity, source IP affinity, and non-sticky load distribution.
- Design fallbacks, readiness, and draining so affinity does not break fault tolerance.
- Measure actual benefits before adding or retaining a sticky policy.

An important point is that recommendations have changed across versions. Current reverse proxy documentation states that after optimizations since Keycloak 26.6, sticky sessions no longer provide substantial benefits proportional to complex proxy configuration, and recommends preferring even load distribution. Options that attach routes to cookies were marked deprecated starting in 26.8. [Keycloak — Sticky sessions](https://www.keycloak.org/server/reverseproxy#_sticky_sessions).

Therefore, do not treat sticky sessions as mandatory for every Keycloak cluster. For older systems or specific topologies, you still need to understand the mechanism and measure before changing a running policy.

## 2. Affinity Decides Request Destination, Not Identity

A load balancer can create an association:

```text
Client routing key → preferred backend
```

The key can be a load-balancer-generated cookie, a route inside an application cookie, source IP, or another designed value. That association only helps select a backend; Keycloak must still validate the request and credentials per protocol.

| Concept | Role |
|---|---|
| Affinity | Prefers selecting the same backend for a group of requests |
| Session storage | Stores authentication/session state in cache or database per architecture |
| Cache replication/distribution | Makes state servable across nodes per the cache mechanism |
| Authentication | Verifies the user or client |
| Authorization | Checks permission to perform an operation |
| Health-aware routing | Sends traffic only to backends eligible to serve |

A routing hint cookie must never become proof that a user is logged in. Someone able to modify a route does not thereby gain permission to read that node's data or bypass token validation.

Sticky sessions are also not a backup. If state existed only on one node and that node is lost, a cookie pointing to it cannot recover the data.

## 3. Not All Keycloak Flows Share the Same Routing Profile

An OIDC login session typically consists of requests from the browser and requests from the application backend:

```text
Browser
    → authorization endpoint / login steps / IdP callback

Application backend
    → token endpoint to exchange code or refresh token
```

Browser cookies are not automatically sent by the application backend with every token request. The same user can be associated with multiple requests that lack a common affinity key across every segment.

| Request Type | Affinity-Related Characteristics |
|---|---|
| Login page, OTP, some authentication steps | Browser may send cookies per domain/path/policy |
| Callback from IdP via browser | Depends on both cookies and redirect/binding context |
| Authorization code exchange | Usually an application backchannel request |
| Refresh token | Usually carries no Keycloak browser cookie |
| Client Credentials | Client-to-server request, no browser session |
| Introspection or token exchange | Client- and protocol-dependent, does not use login cookies by default |
| Backchannel logout | Server-to-server request per the relevant flow |

Keycloak documentation notes that many backchannel calls and token refreshes do not use cookies and are still distributed across nodes. [Keycloak — Routing and current sticky-session guidance](https://www.keycloak.org/server/reverseproxy#_sticky_sessions).

If most load consists of refreshes or machine-to-machine requests, adding a browser sticky cookie may impact only a small fraction of total load. Measure the proportion of requests that actually carry the affinity key.

## 4. Why Sticky Sessions Used to Help with Caching

In earlier models, authentication sessions were distributed to owners in cache. When a request landed on a node unfavorable for the needed entry, that node had to perform a remote lookup or move state.

Conceptual example:

```text
Request 1 → node A → state has owner on node B
Request 2 → node C → again must fetch/update state over the network

If routed appropriately to node B:
Subsequent request → node B → reduces corresponding remote access hops
```

Benefits could include reduced intra-cluster round-trips, distributed processing CPU, and state transfer traffic. However, owners and state placement depend on version/cache; do not assume the node receiving the first request is always the fixed owner for the entire lifecycle.

### Route in `AUTH_SESSION_ID`

Keycloak used to append the node's route to the `AUTH_SESSION_ID` cookie, in an illustrative format like:

```text
<session-identifier>.<node-route>
```

A proxy could read the route and map it to a backend. This describes a legacy mechanism to recognize when inspecting an existing deployment, not a format to build new integrations around without checking the version.

In current releases with placement and authentication session processing optimizations, the cost of switching nodes has dropped. A complex affinity setup just to parse a cookie suffix may carry more operational overhead than actual benefit.

Do not parse the session identifier as a business key, log full cookies, or rely on internal structure as a stable API.

## 5. Comparing Routing Approaches

| Approach | Advantages | Trade-offs |
|---|---|---|
| Non-sticky distribution, e.g., round-robin/least-connections per proxy capability | Utilizes new nodes and reduces session dependence on one node | Requires cluster/session architecture to handle node switching properly |
| Load balancer's own cookie | Decoupled from Keycloak's internal cookie format | Adds another cookie, binding lifecycle, and behavior when backend dies |
| Reading route from application cookie | Can follow placement advertised by legacy mechanism | Version-dependent, node mapping, and format has changed/been deprecated |
| Source IP affinity | No HTTP cookie changes needed | Easily skewed by NAT/proxies, IP changes, and wrong IP observation layer |
| Consistent hashing by a chosen key | Reduces remapping during some backend set changes | Does not automatically understand load levels or health of individual sessions |

No single algorithm solves every condition automatically. Least-connections also only sees connection counts per implementation, not the CPU cost of a password check. A fast refresh request and a heavy authentication step do not have equal cost.

### Source IP Requires Special Consideration

Thousands of users behind NAT can share one IP and get funneled onto a single node. Mobile or VPN users can change IPs mid-flow. If the load balancer sits behind another ingress or proxy, the IP it sees may be an intermediate hop.

Kubernetes Services offer `sessionAffinity: ClientIP`, yet that is a Service mechanism operating on the source address seen at that layer; it does not mean per-Keycloak-user affinity. [Kubernetes — Service session affinity](https://kubernetes.io/docs/reference/networking/virtual-ips/#session-affinity).

Do not enable ClientIP across multiple layers and assume they pick the same key. One layer may pin by proxy while another pins by each browser's cookie.

## 6. Locality Gains Can Trade Off for Load Skew

Affinity typically pins a set of requests to a chosen backend. When sessions carry uneven load, equal session counts do not mean equal request counts or CPU usage.

Hypothetical example of a system totaling 1,000 requests/second across four nodes:

| Node | Illustrative Distribution Under Skewed Stickiness |
|---|---:|
| A | 450 requests/second |
| B | 230 requests/second |
| C | 180 requests/second |
| D | 140 requests/second |

If A is overloaded while D has spare capacity, affinity can keep users bound to A experiencing high latency. Unused total cluster capacity does not guarantee every user gets good service.

This is an illustrative argument, not a Keycloak benchmark. Actual skew depends on request types, initial assignment algorithm, cookie lifetime, per-session load, and fallback policy.

### Scale-Out Does Not Automatically Rebalance Pinned Sessions

Adding node E may only receive new sessions, while a large share of existing bindings stay on A–D. A long-lived sticky policy can leave new nodes idle while older nodes stay overloaded.

If you aggressively remap many sessions to balance load, the system may have to move or load more state in a short time. Measure both sides: load distribution and node-switching cost.

### Stickiness Does Not Reduce Database Load by Default

Affinity can alter locality, yet many operations still need the database or IdP. If the bottleneck sits at the shared database, pinning browsers does not raise database throughput. Nor can you assume increasing affinity reduces all reads when session caching is disabled or the architecture has changed.

## 7. Health and Fallback Must Override Binding

A cookie still pointing to a backend ineligible to serve must be handled. Never keep users pinned indefinitely to a dead node just because the binding has not expired.

Illustrative logic flow for an affinity-enabled proxy:

```text
Receive request
    → obtain set of currently eligible backends
    → read binding if present
    → check whether binding maps to a valid and eligible backend
        ├─ valid: may select preferred backend per policy
        └─ invalid: select another backend from eligible set
    → update binding if mechanism requires
```

This is pseudocode of a routing contract, not configuration for a specific product. Verify what the proxy actually does when a cookie is invalid, a backend is deleted, readiness fails, or draining finishes.

| Event | Behavior to Define |
|---|---|
| Cookie points to a deleted node | Drop old binding and pick a valid target |
| Node accepts TCP, but is not ready | Do not keep preferring the node solely due to affinity |
| All backends unready | Return controlled error per design; do not default to sending back to failed node |
| Cookie tampered or unparseable | Reject or ignore safely, never pick an arbitrary target |
| Node comes back | Does it receive traffic immediately, need warm-up, or gradual weight ramp? |

Fallback only changes where the request goes. Whether the flow continues still depends on data: whether the session is in the database, an owner still exists, or transient authentication state was lost.

## 8. Session Storage Determines Continuity After Node Switch

With persistent sessions, user/client sessions are stored in the database and may be cached per configuration. In-progress authentication sessions or other data may use different storage paths depending on version and features. [Keycloak — Session caching and persistence](https://www.keycloak.org/server/caching#_user_session_caching).

Therefore, distinguish:

- Users already holding an SSO session and accessing another application.
- Browsers mid-way through a multi-step login flow.
- Application backends using refresh tokens.
- Flows needing single-use tokens or transient state.

One flow may continue on another node while another needs to restart. Do not use the result of a refresh request to promise zero loss of OTP steps when an owner is lost.

Sticky sessions do not fix a partitioned cluster. If A and B fail to exchange state/invalidations properly, affinity may hide symptoms for some users without delivering consistency.

Similarly, enabling `cache=local` across multiple instances and adding stickiness does not create an HA cluster equivalent to a supported configuration. During failover, state residing only on the old node may not exist on the new node.

## 9. Draining and Rolling Updates Need Dedicated Policy

During maintenance, you may need to stop assigning new traffic to a node, wait for in-flight requests to finish, and then stop the node. The concrete contract between readiness, draining, and affinity must be explicitly designed.

A conceptual sequence:

```text
Mark node for planned removal
    → stop creating new bindings/traffic per proxy capability
    → allow a bounded drain phase if architecture supports it
    → remove from active backend pool upon reaching defined condition
    → graceful stop
    → confirm cluster and remaining nodes are stable
```

If readiness reports the node is no longer serving, do not let a cookie override that decision. If you want a phase serving only existing requests/bindings, the proxy must have a dedicated drain state that is properly understood rather than conflating it with all health states.

Keycloak advises load balancers to respect readiness when draining traffic and ensure graceful shutdown during rolling updates. Running mixed versions concurrently must also be verified separately; sticky sessions do not make two incompatible versions compatible. [Keycloak Operator — Rolling update prerequisites](https://www.keycloak.org/operator/rolling-updates).

Do not wait for browser session cookies to expire to finish maintenance if that duration is too long. Set drain limits based on in-flight requests, flow behavior, and verified operational targets.

## 10. Multi-Tier Proxies and TLS Models

An ingress path may include CDN/WAF, load balancer, ingress, Service, and sidecar. Specify clearly which tier owns affinity, which key it uses, and whether it selects a node directly or only selects an intermediate proxy.

```text
Client → edge LB → ingress → Service → Keycloak Pod
```

If the edge LB pins to an ingress, yet the ingress distributes every request to a different Pod, edge affinity does not equal pinning to a Keycloak node. Conversely, adding ClientIP at the Service layer can funnel all requests from one ingress into a single Pod.

### TLS Termination or Re-Encrypt

An HTTP proxy terminating TLS can read or set cookies per product capabilities. It must also set forwarded headers accurately, protect backends, and handle hostname/path consistently.

### TLS Passthrough

A TCP proxy passing TLS straight through cannot read HTTP cookies inside. Do not configure cookie affinity at this layer and expect it to parse `AUTH_SESSION_ID`. If connection/IP-level affinity is needed, evaluate those exact properties and their limitations properly. [Keycloak — TLS proxy modes](https://www.keycloak.org/server/reverseproxy#_tls_termination_modes).

Do not combine tiers by guesswork. For each test request, verify the path and final backend; that is the basis for knowing where policies actually take effect.

## 11. Routing Cookies Must Be Managed Safely

Load-balancer-generated cookies have their own lifecycle, distinct from Keycloak's session cookies. Define name, domain, path, expiration, and behavior when backends change.

| Attribute/Policy | What to Evaluate |
|---|---|
| Cookie name | Avoid colliding with or overwriting Keycloak/application cookies |
| Domain and path | Send only within needed scope, matching public hostname/prefix |
| Secure | Appropriate for public HTTPS paths |
| HttpOnly | Should script access be blocked per usage model? |
| SameSite | Compatible with real redirects/bindings and browser policies |
| TTL | Do not prolong binding beyond need or create hard-to-maintain dependencies |
| Value and mapping | Reference registered backends only; never become an arbitrary target URL |

Do not weaken Keycloak cookie protections just to get a sticky experiment working. If cookies drop on callback, inspect domain, path, scheme, forwarded headers, and browser policies first.

A route cookie must never be used directly to construct an arbitrary upstream hostname/IP. The proxy should map routes against a managed, health-checked backend pool; client-supplied data has no right to open a connection to arbitrary targets.

Do not log raw `Cookie` or `Set-Cookie` headers. When observability is needed, log backend ID, route selection reason, and request ID within permitted data levels. Cookies containing session identifiers must be treated as sensitive data.

## 12. Evaluate Against Specific Workloads and Targets

Before choosing affinity, write an explicit hypothesis—for example: an older deployment with multi-step authentication is generating significant remote cache traffic; test affinity to see if p95 improves while keeping load balanced and failover intact.

For current deployments favoring even load distribution, verify that baseline first. Do not add stickiness merely because an old ingress template came with an annotation.

Metrics to compare:

| Group | Example Measurements |
|---|---|
| Flow quality | Login success, callback errors, unexpected session expirations |
| Latency | p50/p95/p99 across login, refresh, and machine-to-machine flows |
| Load distribution | Requests, CPU, queues, and pool waits per node |
| Intra-cluster | Remote access, state movement, network traffic, and transport errors |
| Shared infrastructure | Database activity, IdP latency, and resource limits |
| Fault tolerance | Detection time, failed requests, and recovery time on node loss |
| Operations | Scale-out time, drain behavior, and configuration complexity |

Session count per node does not adequately represent load. A node with fewer sessions but many CPU-heavy authentication steps can be busier than a node with many idle sessions.

Keep version, data, resources, and workload identical when comparing policies. Do not change cache mode, replica count, and affinity simultaneously and attribute every difference to sticky sessions.

## 13. Controlled Routing Policy Transition

If stickiness is currently enabled and you want to remove or change it, understand the existing binding first:

- Is it created by Keycloak, the ingress, or the load balancer?
- Do cookies persist in browsers longer than expected?
- Do backend IDs change when Pods restart?
- Are multiple tiers applying affinity simultaneously?
- Which flows currently depend on it because the cluster is misconfigured?

A transition procedure may include:

1. Confirm version and session/cache model.
2. Verify the cluster works properly without relying on request pinning to hide bugs.
3. Measure baseline alongside the proportion of requests carrying the affinity key.
4. Test the new policy in a representative environment.
5. Verify login, callback, refresh, logout, and failover.
6. Roll out bounded within the permitted architectural scope.
7. Monitor per node and handle stale cookies/bindings per plan.

For deprecated route options, check upgrade guides and remove dependent configurations on an appropriate schedule. Do not add a new cookie parser to the system just to preserve an internal mechanism scheduled for removal.

Rolling back a routing policy is usually easier than rolling back data, yet it can still shift users across nodes or force flow restarts. Have stop thresholds and a mechanism to revert to the prior proxy configuration if results fall short.

## 14. Practice Matrix

Use synthetic accounts and a test environment capable of routing to and observing individual nodes. Do not print real cookies or tokens in reports.

| Scenario | Results to Verify |
|---|---|
| Multi-step login with cookies | Know which node receives requests; flow completes properly |
| Cookie-less token/refresh | Distributed and processed properly without relying on browser stickiness |
| Missing, expired, or tampered cookie | Controlled fallback, no arbitrary upstream selection |
| Target node lost | Binding does not trap users on failed node indefinitely |
| Unready node | Receives no traffic just because a cookie still points to it |
| Scaling up nodes | New capacity is utilized as expected without prolonged unplanned skew |
| Draining a node | No unintended new requests; maintenance finishes within limits |
| Many users behind same NAT | Detect load concentration if source IP affinity is used |
| Relevant IdP/SAML callback | Cookies and routing compatible with real browser policies |
| Multi-tier proxy | Final backend follows policy, not just an intermediate hop |
| TLS passthrough | Do not expect a TCP proxy to read encrypted cookies |

Measure both normal state and single-node loss state. A configuration that looks fast with all nodes healthy yet slows failover or pins users to an overloaded node has not met HA goals.

## 15. Diagnostics and Selection Criteria

| Phenomenon | What to Investigate |
|---|---|
| One node busy, new node nearly idle | Long-lived binding, IP affinity concentration, or wrong proxy tier selected |
| Sticky enabled, yet requests still switch Pods | Cookie not sent, broken mapping, or additional balancing layer |
| Users pinned to unready node | Priority order of health vs. affinity in the proxy |
| Sessions lost when node changes | Check state/cache/persistence; do not blame only missing stickiness |
| Browser works, yet refresh still fails | Backchannel lacks the same cookie or shared dependency has issues |
| Fails only after scale/rollout | Stale backend IDs, unmapped routes, inadequate drain, or rebalancing |
| Cookie lost on callback | Domain/path/scheme/SameSite and forwarded headers |

The decision must record Keycloak version, balancing algorithm, affinity-owning tier if any, routing key, TTL, health override, fallback, and drain method. Tie decisions to metrics rather than treating a sticky cookie as an HA completion criterion.

In current Keycloak versions, prefer starting with even load distribution per version guidance and verifying all flows. Retain or add affinity only when there is a measurable benefit and clear failover behavior; session continuity must still rest on proper state storage and cluster architecture.