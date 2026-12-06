# Establishing Version Consistency Using Cookies, Headers, or Appropriate Identifiers

During Rolling Update, Blue-Green, or Canary rollouts, a single user may send multiple requests within one journey. If the router picks a version independently for each request, the user may hit `v1` on the first step and switch to `v2` on the next. This causes failures when the two versions store sessions differently, process stateful workflows differently, or are not yet fully compatible.

To keep the journey consistent, the system can bind a stable identifier to a user or session and then use a cookie, trusted header, or identity key to select the same version group across multiple requests. This lesson belongs to the **Traffic Routing** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` and focuses on selecting affinity keys, protecting routing metadata, configuring cookies/headers, and managing the limits of session stickiness on Kubernetes or cloud platforms.

## 1. What Is Version Consistency?

Suppose a user starts creating an order on `checkout-api:v1`. The first request creates temporary state, the next confirms the address, and the final request completes payment. If the second request is routed to `v2` and `v2` does not understand the session or state created by `v1`, the journey can fail.

**Version affinity** (binding a user/session to a version) is a rule ensuring requests sharing the same identifier key are sent to the same version or cohort for a defined duration. The key can be a cookie, a trusted header, a user ID, a tenant ID, or an authenticated session identifier.

```text
User / Client
       |
       | Cookie / identity / trusted header
       v
Gateway / Router
       |
       +---- cohort=stable ----> Service stable ----> Pods v1
       |
       +---- cohort=canary ----> Service canary ----> Pods v2
```

For example, a gateway assigns a browser session to the `canary-v2` cohort. Subsequent requests carrying the same routing cookie remain in that cohort, even if overall traffic weight increases from 5% to 10%. When Canary needs to stop, the gateway can shift this cohort back to stable according to the designed policy.

Affinity keeps routing paths consistent. It does not automatically synchronize sessions, databases, caches, or messages between versions; nor does it guarantee a user always hits the exact same Pod. Clearly distinguish **version affinity** from **instance affinity**.

## 2. Comparing Version Affinity, Session Affinity, and Load Balancing

These concepts are related but solve different problems:

| Concept | Typical Key | Purpose | Example |
| --- | --- | --- | --- |
| Load balancing | Round-robin, least connections, hash, or weight algorithm | Distribute load across backends | Spread requests across multiple healthy Pods |
| Session affinity / sticky session | Load balancer cookie, source IP, or session key | Keep a client attached to one backend/instance | Browser keeps hitting the same target |
| Version affinity | Cohort cookie, user/tenant ID, or release key | Keep a journey attached to one version/version group | Canary user stays on `v2` |
| Session store | Session ID and shared storage | Persist session state so any instance can read it | Redis or database storing the shopping cart |

Load balancer sticky sessions typically select the same target instance. If that target instance is removed from the pool or becomes unhealthy, the load balancer may pick another target. That does not mean the user stays on the same release. Conversely, version affinity selects the `v2` cohort, and the load balancer can still distribute requests across multiple `v2` Pods.

A sound design typically uses version affinity to select the version group, then applies normal load balancing inside that group. Session state should be stored in shared storage or made compatible across versions so a single Pod failure does not break the entire journey.

## 3. Choosing the Right Identifier Key

An affinity key must stay stable throughout the journey, have an appropriate scope, and resist spoofing. No single key fits every client.

| Key | Best Used When | Pros | Risks / Limitations |
| --- | --- | --- | --- |
| Session/cohort cookie | Browsers or web apps | Persists across requests; scopeable by domain/path | Can be cleared or expire; not automatically shared across domains; cookie must be protected |
| Authenticated User ID | Logged-in users | Consistent across devices if identity is shared | Avoid exposing raw IDs; one user may have multiple sessions or tenants |
| Tenant/organization ID | SaaS with per-tenant data and policies | Keeps everyone in a tenant on the same cohort if needed | One large tenant can skew load; check multi-user impact |
| Trusted internal header | API gateway or service-to-service | Easy to propagate cohort across services | Clients can spoof it if the gateway does not strip and overwrite inbound headers |
| Signed token claim | APIs using JWT/OIDC or similar tokens | Carries cohort inside a verified claim | Changing cohorts may require reissuing tokens; never put sensitive data in claims |
| Hash of stable identifier | Repeatable bucketing is needed | Same key consistently enters the same cohort without storing per-user mappings | Changing salt/algorithm shifts users across groups |
| Source IP | Clients without any other identity | Easy to read at network layer | NAT, proxies, mobile networks, and IP changes make it unstable; may group many users |

Avoid using request IDs, timestamps, or a fresh random number per request as an affinity key; each request could land in a different group. IP address should not be the default choice for end users because many users can share an IP behind NAT and a single user can change IPs across networks.

### Choosing by Application Type

- **Unauthenticated browser:** use a random cohort cookie with an appropriate lifetime, issued by a trusted gateway or application.
- **Authenticated browser:** use an authenticated user ID or session ID; the cookie can hold a cohort code rather than account details.
- **API client:** use a tenant ID or a claim in the access token if grouping rules tie to accounts/tenants.
- **Service-to-service:** propagate the release cohort via an internal header set by the gateway or authoritative service.
- **Multi-tenant application:** choose tenant affinity when you must avoid splitting one tenant across multiple versions within the same workflow; evaluate large tenants and isolated tenants separately.

Choose the key according to the unit that requires consistency: a browser session, a user, a tenant, or a business workflow. Pinning an entire tenant to the same version helps protect shared data, but a large tenant could push Canary exposure past planned limits.

## 4. Cookie-Based Routing

Cookies work well for browsers because the client automatically sends them on subsequent requests matching the domain and path. Affinity cookies can be issued by a load balancer, gateway, or application.

A cookie should carry only a cohort code or short token, such as `release_cohort=canary-v2`. Avoid embedding emails, names, plaintext user IDs, permissions, or business data inside a routing cookie. If the cookie value influences security or authorization decisions, verify integrity using a signature or authenticated token.

Protective attributes to consider:

- `Secure`: transmit the cookie only over HTTPS.
- `HttpOnly`: prevent client-side JavaScript from reading the cookie if script access is unnecessary.
- `SameSite`: control whether the cookie is sent in cross-site contexts; choose `Lax`, `Strict`, or `None` based on actual login and integration flows. `SameSite=None` requires `Secure` in modern browsers.
- `Path` and `Domain`: restrict where the cookie is sent; avoid overly broad scopes.
- `Max-Age` or `Expires`: define how long cohort affinity lasts; do not let cookies outlive the release policy.

Example response setting a cohort cookie:

```http
Set-Cookie: release_cohort=canary-v2; Path=/; Max-Age=86400; Secure; HttpOnly; SameSite=Lax
```

This example fits an HTTPS browser app that does not require cross-site cookie delivery. The 24-hour lifetime is illustrative; choose a lifetime matching session lifecycles and rollback windows. If users need longer-running journeys, design controlled renewal and revocation.

### Assigning a Cohort on the First Request

When the first request arrives without a cookie, the gateway or application must choose a default group. It can select stable, pick a cohort by hashing an available identifier, or issue a random code and store a mapping. It then responds with `Set-Cookie` so subsequent requests reuse that decision.

If the gateway must pick a backend before the request reaches the application, issuing the cookie in the first response could cause the first request to hit stable while later requests hit Canary. If that is unacceptable, assign the cohort directly at the gateway, identity service, or edge worker prior to upstream selection.

### NGINX Cookie-Based Routing Example

The illustrative configuration below uses the `release_cohort` cookie to pick an upstream. The `map` and `upstream` blocks belong inside NGINX's `http` context:

```nginx
map $cookie_release_cohort $checkout_backend {
    default   checkout_stable;
    canary-v2 checkout_canary;
}

upstream checkout_stable {
    server checkout-stable.internal:8080;
}

upstream checkout_canary {
    server checkout-canary.internal:8080;
}

server {
    listen 443 ssl;
    server_name checkout.example.com;

    location / {
        proxy_pass http://$checkout_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Release-Cohort $cookie_release_cohort;
    }
}
```

In this example, a missing or unrecognized cookie goes to stable. Only `canary-v2` selects the Canary upstream. A production config also requires TLS, timeouts, logging, health monitoring, and a proper cookie issuance policy. Validate with `nginx -t` before reloading and verify actual requests reach the intended upstream.

Never trust a client-modified cookie if its value grants access to unauthorized features. Even when a cohort only guides routing, restrict valid system-issued cohorts and validate signatures or server-side mappings where needed.

## 5. Header-Based Routing

Headers work well for APIs and service-to-service calls because cohort information can propagate across multiple layers. For instance, the gateway determines a user belongs to Canary and adds an internal header `X-Release-Cohort: canary-v2` before forwarding to the backend.

Crucially, affinity headers must be generated by a trusted component. If a client can send `X-Release-Cohort: canary-v2` directly and the gateway preserves it, users can opt themselves into Canary or force selection of an unauthorized backend.

The edge workflow should be:

1. Strip client-sent routing headers coming from the Internet, such as `X-Release-Cohort`.
2. Authenticate the user/tenant or inspect a verified cookie.
3. Evaluate the cohort policy at the gateway or identity layer.
4. Overwrite the header with an authorized internal value.
5. Restrict backends via network policy or mTLS to accept headers only from trusted gateways/services.
6. Log the cohort/release without logging raw tokens, cookies, or credentials.

Example Gateway API `HTTPRoute` routing on a header attached by a trusted gateway:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - headers:
            - type: Exact
              name: x-release-cohort
              value: canary-v2
      backendRefs:
        - name: checkout-canary
          port: 80
    - backendRefs:
        - name: checkout-stable
          port: 80
```

This example assumes the Gateway API controller supports `HTTPRoute` header matching and both Services exist. The first rule picks Canary when the header is exactly `canary-v2`; the fallback rule routes to stable. The gateway must strip/overwrite incoming headers before route evaluation. If the controller has specific precedence rules or extensions, check its implementation docs and route status.

Do not pass routing headers over public networks without authentication. Across multiple internal services, define which services may set or modify cohort headers and how to handle missing, malformed, or expired headers.

## 6. Routing by User ID, Tenant ID, or Stable Hash

If users are logged in, the router can use an authenticated identifier for consistent cohorting. A common pattern hashes a stable key with a salt/seed and maps the result to a bucket.

Example logic:

```text
identity = authenticated_user_id
bucket = stable_hash(identity, rollout_seed) modulo 100

if bucket < 5:
    cohort = "canary-v2"
else:
    cohort = "stable"
```

With the same `identity` and `rollout_seed`, the outcome stays consistent across requests. `rollout_seed` should be managed as release config; changing the seed mid-rollout shifts users between cohorts. If you need to scale from 5% to 10% while keeping existing Canary users in Canary, bucket design must ensure new users are added incrementally without reshuffling the full mapping.

Do not use an unkeyed hash to protect sensitive data. If IDs are predictable, a plain hash can be reversed by guessing candidate IDs. Use HMAC with a securely managed secret or a randomized server-side cohort mapping if guessing must be prevented. Never ship the secret to clients.

### Incremental Bucketing Example

Suppose a hash produces buckets from 0 to 99:

| Bucket | Cohort at 5% | Cohort when expanded to 10% |
| --- | --- | --- |
| 0–4 | Canary | Canary |
| 5–9 | Stable | Canary |
| 10–99 | Stable | Stable |

This partition keeps the existing cohort unchanged during expansion. When scaling down from 10% to 5%, users in buckets 5–9 return to stable; verify their sessions and data remain compatible with stable.

For tenants, using `tenant_id` keeps everyone in an organization on the same release. However, tenant bucketing can create skewed distributions if a few tenants account for most traffic. Measure per-tenant requests and load before choosing this key.

## 7. Maintaining Cohort Consistency Across Services

In a microservice architecture, a request to `checkout-api` might call `pricing-service`, `inventory-service`, and `promotion-service`. If each service picks a version independently using different algorithms or cookies, a journey could traverse an untested combination of versions.

When cross-service version affinity is needed:

- Designate a single authoritative component to assign the cohort, usually the edge gateway or release router.
- Propagate the cohort via internal headers or authenticated RPC metadata.
- Define which services must honor the cohort and which can use the shared stable version.
- Maintain API/event contract compatibility between versions; affinity does not replace contract compatibility.
- Include `trace_id`, `release_id`, and `cohort` in traces/logs to follow the entire request chain.
- Handle callbacks, webhooks, and message queues, since they may not carry browser cookies.

Not every microservice needs to run the same release version. You can pin only services with interdependent behavior or data changes while unchanged services remain on shared stable. Overly broad pinning increases the number of version combinations to operate and can cause load imbalances.

For event-driven workflows, messages must carry appropriate version/schema metadata. Consumers must understand messages already sitting in the queue; passing a cohort header in HTTP does not retroactively alter previously published messages.

## 8. Cookie/Header Affinity and Session State

A common design mistake is treating an affinity cookie as session storage. A cohort cookie only answers "which version group should this request go to?"; it does not store or synchronize carts, checkout state, or user data.

If session state lives in a Pod's memory, sticky routing keeps requests hitting that Pod under normal conditions, yet Pods can restart, reschedule, or leave the pool—losing the user's session. More durable approaches include:

- Storing sessions in a shared store like Redis or a database with proper TTLs and access controls.
- Using short-lived signed stateless tokens when data is suitable for inclusion in a token.
- Ensuring both old and new versions can read the session format during the rollout/rollback window.
- Designing session migration or fallback when the session schema changes.
- Using idempotency keys on writes so retries after reconnects do not duplicate transactions.

Do not embed sensitive data in a cookie just because browsers resend cookies automatically. `HttpOnly` blocks JavaScript access but does not encrypt the cookie; `Secure` protects transport over HTTPS without validating integrity. Data requiring integrity must be signed or placed in an authenticated token; data requiring confidentiality must be properly encrypted.

## 9. Limitations and Cases Where Affinity Is Lost

Affinity is not a permanent guarantee. The following events can cause a request to switch groups:

- The user clears cookies, uses private browsing, or switches browsers/devices.
- Cookies expire, domain/path changes, or browser policies block them.
- The user logs out, logs into another account, or switches tenants.
- An internal header is dropped because an intermediate proxy fails to forward it.
- A token expires or is reissued with a different cohort claim.
- A backend is marked unhealthy, removed, or runs out of capacity.
- The router changes its seed, hash algorithm, or mapping table.
- Canary is halted and policy actively returns the cohort to stable.

Define fallback behavior when a key is missing or invalid. Typically, requests without a cohort should default to stable; never send a request to Canary just because a cookie/header could not be read. If a cohort has been revoked, the router should fall back to a supported release and log that decision.

Affinity can also skew load. If a heavy tenant or high-activity group gets pinned to one Pod, that backend can overload even when overall user share is small. Applying affinity at the version level and load-balancing across multiple Pods within that version reduces the risk compared to pinning to a single instance.

## 10. Revoking or Shifting Cohorts on Rollback

When Canary fails, operations need a way to move the Canary cohort back to stable. Changing global weights alone may be insufficient if cookies or headers continue forcing users into Canary.

A revocation policy should define:

1. The list of currently supported cohorts/releases and their states.
2. How `canary-v2` is marked invalid.
3. How routers handle old cookies/headers: override to stable, delete cookies, or update server-side mappings.
4. How long gateways/proxies take to pick up the new policy.
5. How long-lived connections and in-flight requests already on Canary are handled.
6. How sessions and data written by Canary are inspected.

For example, if the gateway receives `release_cohort=canary-v2` after that release has been revoked, it can pick stable and issue an updated cookie:

```http
Set-Cookie: release_cohort=stable; Path=/; Max-Age=86400; Secure; HttpOnly; SameSite=Lax
```

If using user/tenant hashing, update the rollout policy so the Canary cohort drops to 0%. If using server-side mappings, update the mapping or release status. Ensure all routers share the same policy version and log the change.

Returning users to stable is safe only when stable can read current data and sessions. If Canary wrote incompatible schemas or states, roll forward or migrate/repair data before forcing all users back to the old version.

## 11. Kubernetes Lab: Keeping a Cohort on Canary

**Context:** `checkout-api:v1` is stable and `checkout-api:v2` is Canary. The system has a Gateway API controller supporting header matching, two separate Services, and an edge gateway that authenticates users and sets `X-Release-Cohort`.

### Part A — Prepare Two Backends

1. Create separate Deployments and Services for stable and Canary.
2. Attach distinct labels/release IDs to observe metrics and logs.
3. Confirm both versions have sufficient capacity, passing readiness, and compatible data.
4. Test each Service directly in a test environment.

### Part B — Assign the Cohort

1. At the edge gateway, strip any client-sent `X-Release-Cohort` header.
2. Authenticate the user or tenant and apply the rollout policy.
3. Set `X-Release-Cohort: canary-v2` for the chosen cohort; all other requests receive `stable` or no header.
4. Configure an HTTPRoute sending `canary-v2` to the Canary Service and the default route to the stable Service.
5. Verify repeated calls from the same user/tenant consistently stay in the same cohort.

### Part C — Test Boundaries

1. Send a request with a spoofed client header and verify the gateway overwrites it.
2. Clear cookies or log in as a different user; verify proper fallback behavior.
3. Call an internal downstream service and confirm the cohort propagates via trusted metadata.
4. Terminate one Canary Pod; verify the load balancer picks another Pod in the same cohort without changing versions.
5. Verify the session remains readable after requests move to a different Pod.

### Part D — Revoke the Canary Cohort

1. Mark `canary-v2` as unsupported in the rollout policy.
2. Route that cohort to stable and issue updated cookies/headers if needed.
3. Verify new requests no longer hit Canary, even when clients send old cookies.
4. Drain open requests and reconcile transactions processed by Canary.

### Verification Log

| Check | Evidence to Record |
| --- | --- |
| Affinity key | Cookie, user ID, tenant ID, token claim, or internal header; rationale |
| Pinning scope | Session, user, tenant, or entire workflow |
| Assignment rule | Hash/seed, mapping, or gateway policy and default value |
| Input protection | Can clients spoof headers/cookies; how validation/overwriting works |
| Consistency | Does the same identifier stay in the same cohort across requests/services |
| Session state | Where sessions live, TTL, cross-version/cross-Pod readability |
| Fallback | Behavior on missing, expired, or revoked cohort cookies/headers |
| Rollback | Time to return cohort to stable, remaining connections, and data reconciliation |

## 12. Lab Completion Criteria

Learners complete the lesson when they can:

1. Explain version affinity and distinguish it from load balancing, sticky sessions, and session stores.
2. Select an appropriate identifier key for browsers, APIs, users, or tenants.
3. Design cookies with appropriate lifetimes and protective flags without embedding unnecessary sensitive data.
4. Route by header only after the gateway strips client headers and re-sets them using a trusted policy.
5. Use user/tenant IDs or stable hashing to keep cohorts consistent across requests.
6. Propagate cohorts service-to-service and account for related callbacks and queues.
7. Explain why affinity does not replace a session store or data compatibility.
8. Handle stale cookies/headers when Canary is revoked and verify requests return to stable.

Cookies, headers, and identifiers are merely carriers for routing keys. For a consistent user journey, keys must be stable and trustworthy, routers must enforce a unified policy, and sessions and business data must be engineered to survive version changes and backend failures.
