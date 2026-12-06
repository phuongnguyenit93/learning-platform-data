# Preventing External Users from Self-Selecting Unauthorized Experimental Routes

During a Canary rollout, a system may use headers, cookies, query parameters, or user/tenant attributes to direct requests to the experimental version. These attributes are useful for building cohorts, yet they become a vulnerability if the system trusts client-supplied data. External users might try adding `x-release-cohort: canary`, editing cookies, changing query parameters, or calling a preview hostname directly to opt themselves into an unauthorized version.

To prevent this, define a clear **trust boundary**: what data clients control, what data has been authenticated, which component is authorized to emit routing metadata, and which backends may trust that metadata. Edge gateways must strip client-declared cohort signals, authenticate identity through standard mechanisms, apply allowlists/experiment policies, and only then generate internal metadata. Backends must still enforce authorization for every operation; being routed to Canary does not grant extra permissions.

## Learning Objectives

After this lesson, learners can:

1. Identify ways clients attempt to self-select unauthorized experimental routes.
2. Distinguish client-sent routing data from metadata created at the trust boundary.
3. Design gateways that strip untrusted headers/cookies/queries, authenticate identity, and assign cohorts under control.
4. Select safe fallback behaviors when routing metadata is missing or invalid.
5. Protect preview hostnames, internal backends, and service meshes from bypassing the gateway.
6. Test, monitor, and record evidence proving only approved users/tenants reach Canary.

## 1. The Threat: Clients Self-Selecting Experimental Paths

### 1.1. Why Can Routing Metadata Be Spoofed?

HTTP requests carry many fields that clients can freely modify. For example:

```http
GET /orders HTTP/1.1
Host: api.example.com
X-Release-Cohort: canary
Cookie: release_cohort=canary
```

If a gateway or application inspects the `canary` value without verifying its origin, any client can send similar values. Likewise, query parameters like `?preview=true`, paths like `/preview`, hostnames like `canary.example.com`, or self-asserted user/tenant headers do not prove the sender is authorized to join an experiment.

### 1.2. Common Attack Patterns

| Abused Field | How Clients Attempt Bypass | Risk |
| --- | --- | --- |
| HTTP header | Sending `x-release-cohort: canary` or `x-tenant-id: pilot` directly | Routed into experimental version or another tenant |
| Cookie | Editing `release_cohort=canary` in browser DevTools | Self-assigns cohort or skews experiment metrics |
| Query parameter | Calling `?preview=true` or `?version=next` | Bypasses default route if query is trusted as authorization |
| Path/hostname | Calling `/internal-preview`, `canary.api.example.com`, or a preview host | Reaches backends not opened to external users |
| Unverified JWT claims | Sending forged tokens or tokens with wrong issuer/audience | Impersonates a pilot user or tenant |
| Forwarded headers | Spoofing `X-Forwarded-For`, `X-Original-URL`, or identity headers | Bypasses IP policies, logging, or proxy-metadata rules |
| Direct backend access | Calling Canary's IP/NodePort/LoadBalancer bypassing the gateway | Bypasses edge auth, routing policies, and rate limits |

Not every header edit causes a critical exploit; the danger arises when systems rely on untrusted input to grant access or route requests to backends with different exposure levels. Assess risks of leaking unreleased features, test data, unstable behaviors, and security differences between Stable and Canary.

### 1.3. Separating Routing from Authorization

Routing answers: **which backend or version receives the request?** Authorization answers: **is the caller permitted to perform this action or access this resource?**

A user may be routed into Canary to test a new UI while still having zero permission to view another user's orders. Conversely, a user authorized for production features does not automatically gain access to internal preview endpoints. Never use a cohort flag as a permission mechanism; backends must continue enforcing authentication and authorization as usual.

## 2. Defining the Trust Boundary

### 2.1. Classifying Data Sources

| Source | Default Trust Level | Handling |
| --- | --- | --- |
| Headers/queries/paths from Internet clients | Untrusted | Never use directly as proof of approved user/tenant status |
| Browser-sent cookies | Untrusted unless verified | Verify server-side signatures/sessions; never treat raw cookies as authority |
| Verified JWT | Trusted for claims matching issuer/audience and policy | Verify signature, expiration, issuer, audience, and required claims |
| Server-side session lookup | Trusted after session validation | Verify session validity, user, and tenant context |
| Admin-managed allowlist/cohort registry | Trusted per admin permissions and source integrity | Restrict editors, audit changes, and enforce expiration |
| Headers created by trusted gateway | Trusted within protected gateway-backend links | Gateway strips inbound headers and sets them anew; backend accepts only from trusted gateway |
| Source IP or forwarded headers | Trusted only when proxy chain is configured properly | Extract client IP only from defined proxy hops; reject arbitrary headers |

The trust boundary typically sits at the gateway/edge proxy right after authentication. However, merely naming a component a "gateway" does not make it trustworthy automatically. Protect gateway ingress, restrict who can reach backends, authenticate proxy-to-proxy hops, and block requests from bypassing the control layer.

### 2.2. Secure Processing Flow

```mermaid
flowchart TD
    A[Internet client] --> B[Edge gateway]
    B --> C[Strip client-sent routing headers/cookies]
    C --> D[Validate token or session]
    D --> E{Valid identity?}
    E -- No --> F[Reject per auth policy]
    E -- Yes --> G[Read user/tenant from trusted source]
    G --> H[Check allowlist and cohort policy]
    H --> I[Attach internal routing metadata]
    I --> J[Route per policy]
    J --> K[Stable or Canary]
    K --> L[Backend enforces authorization]
```

This sequence is intentional: **strip client-controlled values before evaluating those header names**, authenticate identity, and only then emit internal metadata. If a gateway matches `x-release-cohort: canary` before stripping client values, spoofed requests still slip into Canary.

### 2.3. Defining Who May Join the Experiment

Cohort policies can be driven by:

- A user list approved by product owners or the testing team.
- A pilot tenant list with explicit owners, scope, and expiration.
- Claims inside tokens issued by a trusted identity provider.
- Server-side managed feature flags or cohort registries.
- Deterministic hashing of authenticated user/tenant IDs combined with approved rollout ratios.

Never allow a header or query parameter to self-enroll into an allowlist. Restrict permissions to edit pilot lists and log audits capturing actor, reason, timestamp, and expiration.

## 3. Stripping and Re-Creating Routing Metadata at the Gateway

### 3.1. Strip-and-Set Pattern

Common processing pattern:

1. Receive the client request.
2. Strip internal headers clients could spoof, such as `x-release-cohort`, `x-authenticated-user`, `x-tenant-id`.
3. Validate the token/session against configured issuer and audience.
4. Extract user ID / tenant ID from verified identity—never from same-named client headers.
5. Check whether the user/tenant is in an approved cohort and whether the release is active.
6. Have the gateway set the internal header or attach metadata via a trusted proxy mechanism.
7. Forward the request to the backend over a protected link.

Gateway logic example (pseudocode):

```text
on_request(request):
    remove_header(request, "x-release-cohort")
    remove_header(request, "x-authenticated-user")
    remove_header(request, "x-verified-tenant")

    identity = validate_access_token(request.authorization)
    if identity.invalid:
        return 401

    tenant = identity.verified_tenant_id
    user = identity.verified_subject

    if policy.is_approved_pilot(tenant, user, release_id):
        set_internal_header(request, "x-release-cohort", "canary")
    else:
        set_internal_header(request, "x-release-cohort", "stable")

    forward_to_backend(request)
```

This is illustrative logic, not runnable config for a specific gateway. Use filters, plugins, or auth policies appropriate to your product. Ensure `remove_header` executes before any routing rule that evaluates those headers.

### 3.2. Strip More Than Just One Header

List every header name affecting routing or identity, including case variants and legacy headers. Examples:

- `x-release-cohort`, `x-canary`, `x-preview`.
- `x-user-id`, `x-tenant-id`, `x-authenticated-user`.
- `x-forwarded-user`, `x-forwarded-groups`, `x-original-url`.
- Headers used by frameworks or internal proxies to pass route metadata.

HTTP header names are case-insensitive by standard, yet proxies and filters may normalize or handle duplicate headers differently. Reject requests with duplicate or conflicting headers if the gateway cannot normalize them safely. Avoid stripping one variant while letting another pass through.

### 3.3. Protecting Headers Between Proxies

In multi-hop architectures, an edge gateway creates internal headers that an ingress or mesh proxy later reads. Requirements:

- Allow backends to accept traffic only from authenticated gateways/proxies.
- Enforce mTLS or workload authentication between hops.
- Block direct Internet access to Canary Pods or Services.
- Define which proxies may overwrite metadata and which may only read it.
- Prevent services outside the trust boundary from setting `x-release-cohort`.
- Log route decisions and policy sources without logging tokens or sensitive data.

If an internal service is directly reachable from clients or untrusted workloads, internal headers are no longer trustworthy proof. Authenticate service identities and enforce authorization at the backend.

## 4. Authenticating Users, Tenants, and Cohorts

### 4.1. JWT Claims Are Trusted Only After Verification

A gateway can read claims like `sub`, `tenant_id`, `groups`, or `pilot_cohort` from a JWT only after verifying the token. Minimum checks include:

- Valid signature against the trusted issuer's key.
- `iss` matches the configured identity provider.
- `aud` includes the audience for the current API/gateway.
- `exp` and time-based conditions are valid.
- Algorithm and key ID are allowed; reject weak algorithms or untrusted key sources.
- User/tenant claims have valid formats matching policy.

Never base64-decode a JWT payload and trust claims without signature verification. JWT payloads are typically Base64URL-encoded, not encrypted. Never allow clients to inject claims by altering payloads.

### 4.2. Tenant Identity and Cross-Tenant Protection

For multi-tenant apps, `tenant_id` must come from verified identity/session or server-side mapping. If an API takes `tenant_id` in the path or body to select resources, the backend must still verify the user has rights to that tenant. Canary routing never replaces data access checks.

Never take a `tenant_id` from a client header to pick a cohort while also using that header for authorization. Both decisions must rely on verified identity and permissions to prevent confused-deputy and cross-tenant access bugs.

### 4.3. Time-Bounded Allowlists

A pilot allowlist should record at least:

| Field | Purpose |
| --- | --- |
| User/tenant key | Identifies eligible participants |
| Release ID | Binds eligibility to a specific rollout |
| Scope | Eligible service, feature, or route |
| Approved by | Approving person or group |
| Valid from / expires at | Active time window |
| Status | Active, suspended, or revoked |
| Reason | Experiment purpose and related ticket |

When a release concludes or a user/tenant is revoked, the gateway must update its mapping and stop sending new requests to Canary. Do not retain allowlists indefinitely or reuse old cohorts for unrelated releases without review.

### 4.4. Deterministic Cohort Hashing Is Not Authorization

Hashing verified users/tenants selects a steady percentage of a cohort:

```text
bucket = stable_hash(release_id + ":" + verified_tenant_id) mod 100

if tenant_is_eligible and bucket < canary_percent:
    cohort = "canary"
else:
    cohort = "stable"
```

Hashing only partitions an already-eligible identity set. It does not prove the user is permitted to access the feature or data. If `tenant_is_eligible` is unverified, hash results must never admit a tenant to Canary.

## 5. Safe Fallback Behavior

### 5.1. Separating Invalid Identity from Invalid Cohort

Handle these cases differently:

- **Invalid authentication:** expired token, bad signature, missing session, or unverifiable identity. Enforce normal auth policy, typically returning `401` or `403`; never turn an identity failure into Canary access.
- **Valid identity outside cohort:** route to Stable per default policy.
- **Missing/malformed routing metadata:** discard metadata and route to Stable, or reject if accessing a preview endpoint requiring a specific cohort.
- **Cohort registry/policy service unreachable:** hold Stable or reject depending on sensitivity; never open Canary to everyone automatically.

For general public APIs, falling back to Stable keeps the service available during cohort-service glitches. For dedicated preview endpoints intended only for testers, missing authorization must be denied rather than falling back into the preview backend.

### 5.2. Fail Closed at the Appropriate Layer

"Fail closed" does not mean every error must return 403. It means whenever security conditions cannot be verified, do not grant access or select experimental backends. You may still route to Stable if Stable is the valid default path for public users. If a request targets an internal resource, preview endpoint, or protected operation without valid authorization, reject it.

### 5.3. Never Use Canary as Fallback When Stable Fails

If Stable experiences an incident, do not automatically dump all traffic onto Canary just because Canary is running. Canary may lack capacity, approval, or full validation. Failing over to Canary is an explicit release decision requiring health checks, capacity gates, and clear approval.

## 6. Protecting Preview Endpoints and Backend Access Paths

### 6.1. Preview Hostnames Are Not Secrets

Names like `canary.example.com`, `preview.example.com`, or obscure URLs are not access controls. Hostnames leak via DNS, certificate transparency logs, application logs, source code, or accidental sharing. Preview endpoints require independent authentication and authorization.

Appropriate safeguards:

- Expose only over private networks, VPN, or an identity-aware proxy if restricted to staff/testers.
- Require strong authentication and role/user/tenant allowlists.
- Never allow public routes to bypass WAF, rate limits, auditing, or production-equivalent policies.
- Use NetworkPolicies/security groups to restrict backend ingress sources.
- Never leave NodePorts, public LoadBalancers, or Canary Pod IPs exposed unintentionally.
- Validate hostnames and default listeners; unknown `Host` headers must be rejected or sent to a safe backend.

### 6.2. Kubernetes Services Do Not Enforce Access Control

A `ClusterIP` Service is typically reachable only inside the cluster, yet any workload with a network path can call it unless further restricted. `ClusterIP` is not authorization. NetworkPolicies can restrict which Pods may connect to the Canary Service, provided the CNI enforces policies and selectors match namespace/Pod labels accurately.

Example NetworkPolicy restricting ingress to Canary Pods exclusively from Pods labeled `role: trusted-gateway` in namespace `edge-system`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: canary-only-from-edge-gateway
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
      version: canary
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-system
          podSelector:
            matchLabels:
              role: trusted-gateway
      ports:
        - protocol: TCP
          port: 8080
```

This is an illustrative example. NetworkPolicy only filters network connections per CNI capabilities; it does not authenticate users/tenants, inspect headers, or replace gateway/backend auth. Verify namespace labels, Pod labels, ports, and egress rules before applying.

### 6.3. Securing the Service Mesh

When using Istio or a similar mesh, ensure:

- Only gateway workloads are allowed to call the Canary service when that is the policy.
- Workload identities and mTLS are enabled across the required scope.
- `AuthorizationPolicy` validates trusted principals, namespaces, or service accounts.
- `VirtualService` matches only metadata generated by the gateway post-authentication.
- Workloads outside the mesh or bypassing sidecars cannot connect directly to backends.

Routing rules decide destination; `AuthorizationPolicy` or equivalent controls decide which workloads may connect. Review both mesh rules and non-mesh network paths.

## 7. Controlled Routing Configuration Examples

### 7.1. Two-Layer Model: Edge Gateway and Internal Router

An easily auditable model:

1. Public edge gateway receives the request, strips client-sent cohort headers, and validates the token.
2. Policy service or gateway logic verifies whether the user/tenant is in the release allowlist.
3. Edge gateway sets internal header `x-release-cohort` to `canary` or `stable`.
4. Internal gateway/mesh accepts traffic only from the authenticated edge gateway and routes by the internal header.
5. Backend still validates request authorization.

If using a single gateway, ensure header-stripping filters run before route matching. Some routing APIs evaluate matches before applying filters; never assume it is safe to match an untrusted header and strip it in the same rule.

### 7.2. HTTPRoute: Stripping Headers at the Edge Before Internal Routing

Gateway API supports the `RequestHeaderModifier` filter to remove headers from forwarded requests. The example below strips internal headers sent by clients and forwards to an identity/cohort upstream responsible for authenticating the request and setting verified metadata for the next hop:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: public-api-edge
  namespace: edge-system
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      filters:
        - type: RequestHeaderModifier
          requestHeaderModifier:
            remove:
              - x-release-cohort
              - x-authenticated-user
              - x-verified-tenant
      backendRefs:
        - name: identity-routing-proxy
          namespace: edge-system
          port: 8080
```

This is only part of the setup: `identity-routing-proxy` must perform authentication, pilot policy checks, and verified metadata injection; and that upstream must be locked down so only the edge gateway can invoke it. If your implementation lacks cross-namespace filters/routes, configure `ReferenceGrant` and matching policies. Never let requests pass from a public listener straight to an internal Canary route before untrusted headers are stripped.

### 7.3. Istio: Routing Only on Trusted-Gateway Headers

Example `VirtualService` matching an internal header to route to the Canary subset:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders-api
  namespace: production
spec:
  hosts:
    - orders-api.production.svc.cluster.local
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: canary
      route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: canary
          weight: 100
    - route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: stable
          weight: 100
```

This rule is safe only if mesh traffic entered through a trusted gateway that stripped client headers and regenerated the value itself. If another Pod or service can call directly and forge the header, the rule remains vulnerable. Combine with `AuthorizationPolicy`/mTLS to restrict allowed principals; never rely on `VirtualService` as an authorization boundary.

### 7.4. Default Routes and Preview Routes

For public APIs, the default route sends every non-pilot request to Stable. Dedicated preview hostnames require mandatory auth policies; requests lacking valid identity/roles must be rejected. Never point a catch-all preview route to Canary for unknown `Host` headers or missing headers.

## 8. Testing Routing Security

### 8.1. Negative Test Suite

Before opening Canary, verify these cases:

| Test | Request / Condition | Expected Result |
| --- | --- | --- |
| Spoofed header | Client sends `x-release-cohort: canary` | Stripped; non-pilot user goes to Stable |
| Case/duplicate headers | Send casing variants or duplicate headers | Normalized/stripped safely or ambiguous request rejected |
| Forged cookie | Edit cookie to `canary` | Not treated as authority; routed per server-side identity/policy |
| Forged query | Send `?preview=true` | Grants no privileges; handled by normal public route |
| Spoofed tenant | Send `x-tenant-id` of a pilot tenant | Gateway drops header and uses verified tenant claim |
| Forged JWT | Bad signature or wrong issuer/audience | Authentication rejected |
| Expired JWT | Expired token | Auth error returned per policy; denied Canary |
| Non-pilot user | Valid identity not on allowlist | Goes to Stable or denied if targeting preview-only endpoint |
| Preview host access | Non-allowlisted user hits preview hostname | `401`/`403` or blocked at network boundary |
| Direct backend call | Access Canary Service/NodePort/Pod IP bypassing gateway | Connection blocked or rejected by authorization |
| Policy service failure | Cohort registry stops responding | Canary stays closed; holds Stable or denies per endpoint policy |
| Pilot revocation | User/tenant removed from allowlist | New requests stop entering Canary within policy refresh SLA |

### 8.2. Positive Tests

Verify legitimate pilot users/tenants can enter Canary once the gateway authenticates them and creates internal metadata. Confirm:

- Cohort assignment matches release ID and scope.
- Same user/tenant remains consistent per policy.
- Backends receive metadata from the trusted gateway.
- Feature authorization continues executing normally.
- Audit logs capture route decisions without storing tokens or secrets.

### 8.3. Multi-Layer Bypass Tests

Test direct access to load balancers, NodePorts, preview Ingresses, Gateways, Services, and Pod IPs within permitted network scopes. A secure edge config is pointless if Canary remains exposed via another listener. Audit DNS records, certificates, firewalls/security groups, Kubernetes Service types, NetworkPolicies, and mesh authorization.

## 9. Observing and Auditing Routing Decisions

### 9.1. Log Decisions, Not Secrets

A route decision log entry can include:

- Request ID / trace ID.
- Release ID and policy version.
- Authentication outcome (pass/fail) and identity type, without logging tokens.
- Assigned cohort: stable/canary/holdback.
- Decision reason: allowlist, tenant tier, hash bucket, or fallback.
- Actual backend/version handling the request.
- Timestamp and gateway instance.

Never log access tokens, session cookies, emails, or raw user IDs unnecessarily. Use pseudonymous IDs or traces with proper access controls and retention.

### 9.2. Security and Operational Metrics

Track:

- Requests where client-sent cohort headers/cookies/queries were stripped.
- Authentication/authorization failure counts.
- Route decisions to Canary by policy and cohort.
- Rejected requests targeting preview/backend paths directly.
- Rate of fallback to Stable caused by policy-service errors.
- Active policy/allowlist version and last-updated timestamp.

Avoid high-cardinality user IDs or tenant IDs as metric labels. Use aggregated labels like `decision`, `route_policy`, `release_id`, or `cohort`; keep per-request details in access-controlled logs/traces.

### 9.3. Anomaly Alerts

Alert on spikes in spoofed headers, Canary request counts exceeding expected cohort share, backends receiving internal headers from untrusted sources, or out-of-scope Internet traffic hitting preview hosts. Also alert when policy service or identity provider failures drive up route fallbacks.

## 10. Operational Scenarios

### Scenario A — User Injects a Canary Header

A public user opens DevTools and adds `x-release-cohort: canary`. The current gateway matches this header and forwards the request to the new version.

**Resolution:** update the edge gateway to strip client-sent headers prior to all routing rules; authenticate identity and regenerate the header from cohort policy. Verify non-pilot test users always hit Stable, even with header casing variants.

### Scenario B — Pilot Cookie Gets Shared

A tester shares their `release_cohort=canary` cookie with someone else, letting the recipient reach the new version.

**Resolution:** never treat arbitrary cookies as proof of allowlist membership. If using cookies to persist cohorts, protect them with server-side signatures/validation bound to authenticated sessions/users; backends still check permissions. Server-side cohort mappings also make revocation simpler.

### Scenario C — Spoofed Tenant ID

A gateway reads `x-tenant-id` from the request to query an allowlist. A user in tenant A sends tenant B, which is a pilot tenant.

**Resolution:** have the gateway strip the inbound header and pull tenant context from the verified token/session. Backends confirm the user has permissions for that tenant; never allow switching tenant context via a raw header.

### Scenario D — Preview Hostname Discovered

A preview hostname leaks through logs or DNS, letting outsiders hit the Green endpoint.

**Resolution:** treat hostnames as public information; enforce authentication, authorization, private ingress/VPN, or an identity-aware proxy. Audit listeners and backends to eliminate bypass paths.

### Scenario E — Cohort Service Unresponsive

The gateway briefly loses connectivity to the policy service, leaving cohorts unresolved for some requests.

**Resolution:** for public APIs, fall back to Stable per approved policy; for preview-only endpoints, deny access. Trigger alerts, hold safe policy state, and never fail open into Canary.

## 11. Runbook and Checklist

### Before Opening Canary

- [ ] Listed all headers, cookies, queries, paths, and hostnames capable of influencing routing.
- [ ] Defined the trust boundary and which proxies may generate routing metadata.
- [ ] Edge gateway strips client-sent internal headers before route matching.
- [ ] JWTs/sessions are validated for issuer, audience, signature, and expiration.
- [ ] User/tenant cohorts derive from verified identity and time-bounded allowlists with owners.
- [ ] Backends accept traffic only from trusted gateways/proxies via network/mTLS policies.
- [ ] Preview hostnames and backends have zero public bypass paths.
- [ ] Default/fallback routes are defined; Canary is never an automatic fallback.
- [ ] Authorization remains enforced inside backends.
- [ ] Negative tests, positive tests, logging, alerts, and rollback policies are ready.

### During the Experiment

- [ ] Monitor Canary request share against the approved cohort.
- [ ] Watch spoofed-header counts, auth failures, and unauthorized preview attempts.
- [ ] Confirm allowlist/policy edits are audited and time-bounded.
- [ ] Confirm revoking a user/tenant takes effect within the defined SLA.
- [ ] On identity/policy service failure, fall back to Stable or deny per endpoint policy.
- [ ] If bypass is detected, drop Canary to 0%, preserve logs for investigation, and patch the gap.

### After Release Completion

- [ ] Remove or expire old cohort mappings and header rules.
- [ ] Revoke temporary preview access.
- [ ] Verify no unintended public routes or direct backend access remain.
- [ ] Archive release ID, policy version, approvals, and test results.
- [ ] Review alerts, spoofing events, and rejected requests.

## 12. Practice Exercises

### Exercise 1 — Identify Untrusted Inputs

A gateway routes to Canary if `x-release-cohort: canary` is present. Name at least four ways a client can satisfy this condition on its own and how to handle them at the trust boundary.

**Hint:** direct header, casing/duplicate variants, cookies, queries, hostnames, or direct backend calls. Strip inbound headers, distrust client-asserted cookies/queries, protect preview hosts, and block direct backend bypasses.

### Exercise 2 — Design Strip-and-Set

An API uses JWTs containing `sub` and `tenant_id`. Only tenants on the allowlist for release `rel-2026-11` may enter Canary. Describe the order of authentication and internal header injection.

**Hint:** strip client-sent cohort/tenant headers; verify signature, issuer, audience, and `exp`; extract tenant from the verified claim; look up allowlist by release ID and scope; let the gateway set the cohort; backends still enforce authorization.

### Exercise 3 — Choose Fallbacks

Determine behavior for three cases: valid identity with a tenant not on the pilot list; policy service temporarily timing out; and a third request hitting the preview hostname without a token.

**Hint:** non-pilot tenant goes to Stable; on policy service outage, public API falls back to Stable per policy; preview hostname without a token must be denied. Never fall back into Canary.

### Exercise 4 — Spot Kubernetes Bypass

Canary should be reachable only through the Gateway, yet the Canary Service uses `type: LoadBalancer`. State the risk and remediation.

**Hint:** the Service provisions a public endpoint bypassing the Gateway. Switch to `ClusterIP` if suitable, restrict networks/security groups, apply NetworkPolicy and mTLS/authorization, and re-audit all direct access paths.

### Exercise 5 — Separate Routing from Permissions

A tester enters Canary without permission to view another tenant's billing data. The backend checks only `x-release-cohort` and skips authorization. Where is the flaw?

**Hint:** cohort determines version only; it grants zero data permissions. The backend must verify identity and tenant/resource authorization on every request.

## Key Takeaways

- Client-controlled headers, cookies, query parameters, paths, and hostnames never prove permission to access Canary.
- Strip untrusted routing metadata at the trust boundary before using it in route matching.
- Derive cohorts exclusively from authenticated users/tenants and controlled policies/allowlists.
- Harden gateways and internal proxies; block direct access to Canary so policies cannot be bypassed.
- Invalid authentication must follow auth policy; valid non-pilot identities typically go to Stable; preview-only endpoints must reject unauthorized callers.
- Routing is not authorization. Backends must continue checking permissions for every operation and tenant.
- When policy services fail, never open Canary automatically; pick Stable or deny based on endpoint sensitivity.
- Test header spoofing, forged cookies/queries, bad JWTs, preview hosts, and direct bypass paths; keep audit logs free of tokens and secrets.
