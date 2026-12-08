# Inconsistent policies between gateway and origin

In API architectures, requests typically pass through multiple layers before reaching the application: CDN, load balancer, API gateway, reverse proxy, service mesh, and origin service. Each layer may enforce part of the security controls, such as TLS, authentication, authorization, WAF, rate limiting, body size limits, or path checks.

Risk arises when these layers interpret requests differently or enforce inconsistent policies. The gateway may block `/admin`, while the origin still permits direct access. The gateway may verify JWTs, while the origin trusts a client-supplied `X-User-Role` header. The gateway may restrict to `POST`, while the origin still accepts `PUT` or method overrides. The gateway and origin may normalize URLs differently, causing a request to be checked as a regular route by the gateway but processed as an administrative endpoint by the origin.

**The gateway is an important policy enforcement point, but the origin must still protect its own resources and business logic.** All layers must agree on how requests, identities, permissions, resource limits, and error behaviors are interpreted. If the gateway is the only layer enforcing controls, any direct access path or configuration drift can bypass the entire security boundary.

## 1. Where do the gateway and origin sit in the request flow?

The gateway usually serves as a centralized entry point to route requests, validate tokens, enforce quotas, apply WAF rules, log traffic, and forward requests to the backend. The origin is the service or server that actually provides the API and executes data/business operations. A system may have multiple intermediary proxies, so it is essential to define exact trust boundaries and where each policy is enforced.

```mermaid
flowchart LR
    C[Client] --> CDN[CDN / Edge]
    CDN --> GW[API Gateway / Reverse Proxy]
    GW --> M[Service Mesh / Internal Proxy]
    M --> O[Origin API]
    O --> DB[(Database / Services)]
    GW -.->|Policy, routing, limits| GLOG[Gateway logs]
    O -.->|Business authZ, validation| OLOG[Origin audit]
```

For example, a `GET /api/accounts/acc-17` request may flow through these layers:

1. The CDN terminates public TLS and forwards the request.
2. The gateway validates the access token, checks quotas, and routes to `account-api`.
3. The service mesh verifies the workload identity of the gateway or direct calling proxy.
4. The origin verifies the token or validated identity assertion, determines the principal, and checks permission to read the specific account.
5. The origin checks tenant membership, business state, filters fields, and queries data.

Not every system needs every layer. What matters is having an accurate flow diagram, knowing where TLS terminates, which headers are added or stripped, which identity is forwarded, and which policy is enforced at each hop.

### 1.1. Distinguishing gateway policy and origin policy

| Layer | Typical responsibilities | Control examples |
|---|---|---|
| CDN/edge | Edge traffic filtering, TLS, caching, and DDoS mitigation | TLS policy, WAF rules, cache behavior |
| API gateway | API entry point, routing, and shared policies | Token validation, client quotas, route/method allowlists |
| Service mesh/proxy | Securing service-to-service communication | mTLS, workload identity, network authorization |
| Origin service | Protecting specific data and business logic | Object/function authorization, validation, business limits |
| Data layer | Enforcing data access and integrity constraints | Tenant scoping, transactions, row-level controls if applicable |

The gateway is well suited for broad policies and filtering bad traffic before it enters the system. The origin understands data, state, and business relationships and must enforce conditions only it knows. Neither layer can fully replace the other.

### 1.2. Policies must be assigned clear ownership

It is not necessary to duplicate every check at every layer. Define which controls are mandatory at the gateway, which must live at the origin, and which are shared via a trusted mechanism.

For example:

- The gateway verifies token signature, issuer, audience, and expiration before forwarding requests.
- The origin still checks that the principal has `account:read` on the specific account and tenant.
- The gateway enforces client and route quotas; the origin caps query cost, batch size, and returned object count.
- The gateway strips client-supplied identity headers; the origin trusts assertions only from the gateway over an authenticated channel.
- The origin does not rely on a UI route or WAF rule to protect sensitive actions.

Policies need an owner, a source of truth, versioning, and tests. If the gateway and origin are configured manually in isolation, divergence accumulates over time.

## 2. Common forms of policy inconsistency

Typical examples:

| Gateway | Origin | Risk |
|---|---|---|
| Blocks `/admin/*` | Origin still exposes admin endpoints via another ingress | Bypassing the gateway or using route aliases |
| Allows only `GET` | Origin accepts `POST`, `PUT`, `PATCH`, `DELETE` | Invoking unintended actions |
| Verifies JWT | Origin trusts unauthenticated `X-User-Id` or `X-Role` | Spoofing principals/roles |
| Enforces 1 MB body limit | Origin accepts larger bodies via internal/direct path | Resource exhaustion |
| Rate limits by API key | Origin lacks cost or concurrency limits | Abuse via valid credentials or bypass paths |
| Normalizes paths by one rule | Origin decodes/normalizes again by a different rule | Route confusion and authorization bypass |
| Enforces TLS at edge | Origin HTTP port is reachable from a broad network | Internal traffic interception/spoofing |
| Caches responses by URL | Origin produces user/tenant-specific responses | One user's data served to another |
| Gateway hides internal errors | Origin returns stack traces via a secondary ingress | Implementation detail leakage |

Inconsistencies can stem from configuration mistakes, software version differences, new routes missing policies, lingering legacy ingresses, or wrong assumptions about proxy-forwarded headers.

## 3. Direct origin access: the gateway ceases to be a boundary

A common architectural mistake is assuming every request reaching the origin passed through the gateway. In reality, the origin may still be reachable from the Internet, a broad internal network, a VPN, a legacy load balancer, or another service.

Example:

```text
Internet --> api.example.com --> Gateway --> account-api

Yet the origin also has the address:
Internet / partner network --> account-origin.internal.example
```

If `account-origin.internal.example` can be called directly, attackers can bypass the gateway's WAF, rate limits, authentication, or route policies.

### 3.1. Restricting network paths to the origin

Common controls:

- Place the origin in a private network or subnet without public ingress when architecture allows.
- Configure firewalls/security groups to allow connections to origin ports only from identified gateways, load balancers, or service meshes.
- Remove unused public listeners or legacy ingresses.
- Use mTLS between the gateway/proxy and origin to authenticate calling workloads directly.
- When using private links, tunnels, or overlay networks, still verify workload identity and application-layer policies.
- Inspect both IPv4 and IPv6; do not restrict only IPv4 while leaving the origin public over IPv6.

Network restrictions reduce bypass paths, but do not grant business permissions. A compromised gateway or hijacked internal workload can still call the origin; the origin must enforce action and resource checks for the verified principal.

### 3.2. Auditing all ingresses and listeners

An origin may have multiple listeners or entry paths:

- Public load balancers and internal load balancers.
- Coexisting HTTP and HTTPS ports.
- IPv4 and IPv6.
- Kubernetes Services, Ingresses, NodePorts, or port-forwards.
- Debug/management ports.
- Sidecars, service mesh gateways, or legacy reverse proxies.
- Endpoints for health checks or batch workers.

Inventory both active listeners and listeners created automatically by the platform. Never inspect only public DNS or the primary gateway configuration.

### 3.3. Default virtual hosts and unmatched routes

If the origin uses virtual hosts, requests with a mismatched `Host` may fall into a default server block. The default route should not serve application content, directory listings, or administrative pages. Configure the default host to reject requests or return a minimal response, and validate `Host`/SNI against an allowlist.

Do not rely on client-supplied `Host` headers to select tenants, callback URLs, or trusted base URLs unless the proxy has verified and normalized that header.

## 4. Authentication must remain consistent across hops

The gateway may validate an access token and pass principal details to the origin. Risk arises when the origin does not verify where those details came from or trusts headers forged by clients.

Unsafe example:

```http
GET /api/admin/users HTTP/1.1
Host: origin.internal
X-User-Id: admin-1
X-User-Role: ADMIN
```

If the origin trusts these headers without verifying the gateway or token, callers can self-assert high-privilege identities.

### 4.1. Two common patterns

**Pattern A: the origin verifies the access token itself.** The gateway forwards the original token or a token issued for the origin's exact audience. The origin validates signature, issuer, audience, expiry, and scopes per policy.

**Pattern B: the gateway verifies and forwards an identity assertion.** The gateway authenticates the token and then produces a signed assertion or passes the principal over a trusted mTLS channel. The origin accepts assertions only from identified gateways, verifies issuer, audience, timestamps, and signature, and prevents clients from injecting forged assertions directly.

Do not ambiguously mix these two patterns. For example, if the gateway verifies tokens yet the origin prioritizes `X-Role` when present, an untrusted header can override the verified identity.

### 4.2. Stripping client-supplied headers before adding trusted headers

If the gateway uses headers to forward principal data, it must strip any incoming headers with those names from the client and regenerate them from verified information. Internal headers might look like:

```text
X-Authenticated-Subject
X-Authenticated-Client
X-Authenticated-Tenant
X-Identity-Issuer
```

These header names are examples only. Avoid names easily confused with public headers or overridable by clients. Better yet, use signed assertions or a well-defined internal identity protocol combined with mTLS and network restrictions.

The origin must reject requests whose identity assertions are missing, have wrong issuer/audience, are expired, or arrive from untrusted peers. Never treat identity headers as trustworthy simply because a request appears to come from the internal network.

### 4.3. Audience and delegation

A token meant for the gateway is not necessarily valid for the origin. If the origin receives an access token, the token must carry an audience appropriate for that API. Never use ID tokens as access tokens and never forward tokens to services outside the intended audience.

If the gateway calls the origin on a user's behalf, the origin must know the direct caller is the gateway workload and that the user context was authorized. Use token exchange or contractual assertions. Never pass a self-declared `userId` and treat it as delegation.

## 5. Authorization must be enforced at the origin

The gateway can verify broad scopes like `accounts.read`, but usually does not know the relationship between a principal and a specific account. The origin must enforce object-, function-, and field-level permissions based on business data.

Example:

```pseudo
principal = verifiedPrincipal(request)
account = accountRepository.findWithinTenant(accountId, principal.tenantId)

if account is missing:
    denyAccordingToDisclosurePolicy

if not authorization.can(principal, "account:read", account):
    deny

return accountResponseFor(principal, account)
```

Do not assume that passing through the gateway means a user is authorized to read every object. The gateway checks identity or coarse scopes; the origin determines specific permissions and checks business state.

### 5.1. Function-level authorization

A route like `/api/admin/users/{id}/disable` requires a specific permission such as `user:disable`. Never rely on the gateway exposing the route only to certain clients or the UI hiding admin menus. The origin must verify permissions before executing side effects.

### 5.2. Object-level authorization

The origin must bind IDs to tenant, owner, and relationships. If the gateway filters a `tenantId` query parameter while the origin trusts a body field or another route parameter, requests can escape scope. Principal and tenant must come from the verified context; object relationships must be checked in the service/data layer.

### 5.3. Property-level authorization

Gateways generally do not understand response field-level permissions. The origin must use DTOs/allowlists and filter sensitive fields before returning data. Never serialize raw entities merely because the gateway authenticated the user.

## 6. Consistent URL, path, and HTTP method normalization

A request can be interpreted differently by the gateway and origin if they decode or normalize paths differently. This is a source of route bypasses, access control mismatches, and sometimes HTTP request smuggling.

Patterns to test:

- Double slashes: `/api//admin`.
- Dot segments: `/api/public/../admin`.
- Percent encoding: `%2f`, `%2e`, `%252f`, or multi-encoded characters.
- Backslashes `\` across environments/frameworks with different handling.
- Case sensitivity and trailing slashes.
- Semicolons/path parameters or matrix parameters.
- Unicode normalization and IDN when routes contain Unicode components.
- Duplicate slashes, encoded null bytes, or control characters rejected differently by proxies and frameworks.

For instance, the gateway may evaluate the raw path `/api/public/%2e%2e/admin` as a public route, while the origin decodes and normalizes it to `/api/admin`. Policy was then evaluated on a different route than the one executed.

### 6.1. A single canonicalization rule

The system should agree on:

1. Which layer is responsible for parsing the request target and decoding the path.
2. Which encoding forms are accepted or rejected.
3. The order of decoding, dot-segment normalization, and route matching.
4. Whether the path used for authorization, logging, cache keys, and routing is identical.
5. Whether ambiguous or malformed requests are rejected early.

Do not decode multiple times across layers. A safe approach is often to reject paths with invalid or ambiguous encodings, then pass a single canonical path for routing and policy evaluation. Test according to the actual behavior of your proxy and framework.

### 6.2. HTTP methods and method override

The gateway and origin must agree on supported methods. Check `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`, and any custom methods. Never assume only `POST` causes side effects.

Some frameworks support method overrides via query parameters or headers such as `X-HTTP-Method-Override`. If the gateway ignores overrides while the origin honors them, callers can turn a gateway-permitted request into a different action. Disable method override if unused; if needed, normalize before authorization and accept overrides only from defined sources.

### 6.3. Route rewrites and aliases

The gateway may rewrite `/v1/users` to `/internal/user-service/users`. Policies must attach to the actual route/action, not just the public path. Inspect every alias, legacy API version, and internal route so one endpoint is not protected while another performing the same function lacks rules.

## 7. Request smuggling and parser discrepancies across layers

HTTP request smuggling can occur when the proxy/gateway and origin disagree on request boundaries. One layer may use `Content-Length`, another may process `Transfer-Encoding`, or HTTP/2-to-HTTP/1 translation may differ. Attackers can make part of a request be parsed as the next request or routed to a backend under a different policy.

Areas to control:

- Reject requests with ambiguous framing or conflicting framing headers.
- Normalize and validate `Content-Length`/`Transfer-Encoding` with compliant parsers.
- Keep proxies, gateways, and servers updated against known request smuggling variants.
- Exercise care when translating HTTP/2 to HTTP/1.1; verify how the gateway constructs backend requests.
- Reject duplicate sensitive headers that could be interpreted differently across hops.
- Test connection reuse, keep-alive, pipelining, and backend pools under actual configurations.

Do not hand-roll HTTP parsers or use regexes to determine request boundaries. Use up-to-date implementations and configure proxies/backends according to vendor guidance. Invalid requests must be rejected at the first layer before forwarding.

## 8. Headers, Host, Forwarded, and trust boundaries

Proxies often add headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, or `X-Forwarded-Host`. Origins may use them to construct absolute URLs, identify client IPs, issue redirects, or enforce policies. If the origin trusts client-supplied headers, attackers can spoof source or scheme.

### 8.1. Forwarded headers

The gateway must strip or overwrite client-supplied forwarded headers under a clear rule. The origin should trust headers only when added by proxies in a configured trust list. Across multiple proxies, determine the exact hop count and how `X-Forwarded-For`/`Forwarded` chains are parsed.

Do not arbitrarily pick the first or last element. When requests traverse a CDN, load balancer, and gateway, each layer may append different addresses. Use a trusted proxy list and a parsing algorithm matched to the topology.

### 8.2. Host and scheme

The `Host` header can influence absolute URLs, password reset links, OAuth redirects, or tenant routing. Both gateway and origin must allowlist valid hostnames and verify TLS SNI/certificates per configuration. Never use an arbitrary `Host` header to generate emailed URLs or redirects.

`X-Forwarded-Proto: https` is trustworthy only when overwritten by a trusted proxy and the origin accepts traffic solely from that proxy. If clients can send this header themselves, the origin may mistake insecure HTTP requests for HTTPS and issue improper cookies or redirects.

### 8.3. IP allowlists

An IP allowlist at the gateway is insufficient if the origin is public or has other ingresses. If the origin uses IP addresses to identify the gateway, restrict network paths and combine with mTLS/workload identity. IPs can change during autoscaling or NAT; manage allowlists with automated mechanisms, assign owners, and test after infrastructure changes.

## 9. TLS and mTLS between gateway and origin

Terminating TLS at the edge centralizes certificate management, yet the segment from gateway to origin remains a trust boundary. If traffic crosses a shared network or hosts untrusted workloads, internal HTTP traffic can be eavesdropped on or spoofed.

Options:

- TLS from gateway to origin with server certificates verified for hostname/SAN.
- mTLS so the origin verifies the gateway workload and the gateway verifies the origin.
- Service mesh automatically issuing/rotating workload certificates and enforcing connection policies.
- Additional network segmentation so only required workloads can connect.

When using mTLS, the origin must not allow every internal certificate to call every route. Certificates authenticate workloads; authorization policies must still restrict actions and resources. Separate trust domains across dev/staging/production and rotate certificates safely.

Never disable certificate verification to “fix internal connection errors.” Never use `verify=false`, trust-all managers, or skip hostname verification. If certificates fail, fix the trust chain, SAN, SNI, and rotation.

## 10. Rate limits, quotas, and resource limits at both layers

The gateway is well suited for blocking bursts early, enforcing quotas per API key/client/tenant, and shielding services from excessive traffic. However, the origin still needs execution-cost limits because:

- Internal or direct origin paths may bypass the gateway.
- A single valid request can still trigger expensive queries, huge batches, or massive responses.
- The gateway sees only request counts, not necessarily database cost or business actions.
- A compromised legitimate client may operate within shared quotas.

### 10.1. Dividing responsibilities

| Control | Gateway | Origin |
|---|---|---|
| Rate limit by IP/client/API key | Can be enforced at edge | Can supplement by principal/tenant/action |
| Quota by tenant/contract | Suitable for aggregate quotas | Checks business quotas and actual usage |
| Body size | Enforced early | Re-checks parser/domain limits as needed |
| Page size/batch size | Can apply defaults | Must validate against business rules and resource cost |
| Concurrency/queue | Limits upstream/connections | Limits workers, DB pools, and operations |
| Timeouts | Connection/response timeouts across hops | Deadlines for DB and downstream calls |

Do not assume gateway limits automatically protect the origin. Test each ingress and verify that the same policy applies or the origin maintains equivalent safeguards.

### 10.2. Retries and idempotency

The gateway or client may retry requests on timeout. If the origin processes non-idempotent transactions, retries can create duplicate payments or orders. Define which layer retries, cap retry attempts, use exponential backoff with jitter, and require idempotency keys for applicable actions.

The gateway should not blindly retry every `POST` just because an upstream timed out; the origin may have already committed side effects while the response was lost. The origin must persist idempotency state and return consistent results.

## 11. Body size, content type, timeouts, and decompression

The gateway and origin must align on request body limits, header limits, multipart uploads, content types, and timeouts. If the gateway caps bodies at 1 MB while the origin allows 100 MB, a direct ingress becomes a resource exhaustion path. If the gateway limits compressed size while the origin decompresses without bounds, a small payload can expand into massive data.

Controls:

- Limit both compressed and decompressed body sizes.
- Limit header count, header length, and multipart part count.
- Validate `Content-Type` and actual format at the origin; do not trust extensions or headers alone.
- Set timeouts for reading requests, application processing, and downstream dependencies.
- Bound uploads, streaming, and incomplete requests.
- Avoid conflicting proxy and origin timeouts that leave requests hanging or trigger retry loops.

The gateway can reject oversized requests early; the origin must still validate structure and domain inputs. A request under the byte limit can still contain deeply nested JSON, excessive array elements, or costly query expressions.

## 12. WAF, CORS, and security headers do not replace origin authorization

A WAF can detect common attack patterns such as injection payloads, scanners, or anomalous requests. However, a WAF does not fully understand per-object permissions and business flows. False positives can block legitimate requests; false negatives can miss novel payloads or alternative encodings.

CORS is a browser mechanism controlling which origins' JavaScript can read responses. It does not prevent `curl`, mobile apps, or server-to-server clients from calling the API. Never use a CORS allowlist as authorization.

Security headers like HSTS, CSP, `X-Content-Type-Options`, and `Referrer-Policy` serve specific roles in browser security. They do not prove a user has permission to access an object or action on the origin API.

The gateway can inject security headers, but the origin and endpoints served through other ingresses must also be configured properly. Avoid adding duplicate headers or conflicting values across layers; designate a single header owner and inspect the final response.

## 13. Cache policies must align with identity and responses

Gateways/CDNs can cache responses to reduce load. If a response depends on principal, tenant, role, or object permissions, caching strictly by URL can serve one user's data to another.

Example:

1. Alice calls `GET /api/profile` and receives her personal data.
2. The gateway caches the response by URL.
3. Bob calls the same URL and receives Alice's response without running origin authorization.

For private responses, use `Cache-Control: private` or `no-store` as required. If caching at the gateway is needed, the cache key must include every dimension affecting representation and authorization; this requires careful design because tokens/roles can change. Invalidate caches when permissions or data change.

Do not cache authentication/authorization error responses or responses containing `Set-Cookie` in a way shareable across users. Test `GET`, `HEAD`, `ETag`, `304 Not Modified`, `Vary`, CDNs, and origin caches. `Vary: Authorization` does not replace verifying actual cache behavior.

## 14. Error handling and information exposure at each layer

The gateway might return standardized JSON errors while the origin returns stack traces or debug pages when reached directly. This creates inconsistencies that confuse clients and can leak frameworks, file paths, SQL, or internal hostnames.

Align on:

- Public status codes and error schemas.
- Request IDs / correlation IDs to aid investigation.
- Error messages free of stack traces, tokens, secrets, or internal data.
- Keeping technical details inside access-controlled internal logs.
- Error handling when the gateway cannot reach the origin.
- Ensuring default error pages and debug endpoints are never public.

Do not turn every error into `200 OK` or return fake success responses. Clients need to distinguish authentication, authorization, validation, rate-limit, and dependency-failure errors to handle them properly.

## 15. Example policy split between gateway and origin

An illustrative policy for an account management API:

```yaml
gateway:
  upstream: account-api
  publicRoute: /api/accounts/*
  methods: [GET, POST, PATCH]
  authentication:
    type: bearer-jwt
    issuer: https://identity.example.com
    audience: account-api
  rateLimit:
    key: client-and-route
    limit: 120
    window: 1m
  requestLimits:
    bodyBytes: 1048576
  originTransport:
    tls: required
    clientIdentity: gateway-workload

origin:
  requireTrustedIngress: true
  requireVerifiedPrincipal: true
  authorization:
    objectPolicy: account-owner-or-delegated-access
    fieldPolicy: account-response-allowlist
    functionPermissions:
      - account:read
      - account:update
  validation:
    maxPageSize: 100
    maxBatchSize: 20
  resourceLimits:
    queryTimeoutMs: 2000
    concurrentExportsPerTenant: 2
```

This is a conceptual example, not a standard schema for any specific gateway or framework. Values must be tuned to SLOs, system capacity, and client contracts. The key point is that gateway and origin have complementary responsibilities and agree on identity and route/action semantics.

### 15.1. Do not rely solely on gateway configuration

The origin can verify:

```pseudo
if request.peer is not trustedGatewayWorkload:
    rejectConnection

principal = verifyTrustedIdentityAssertion(request)
if principal is invalid:
    rejectAuthentication

route = canonicalRoute(request)
action = mapRouteAndMethodToBusinessAction(route, request.method)

if not authorization.can(principal, action, resource, context):
    rejectAuthorization

validateRequestAndBusinessLimits(request)
executeBusinessOperation()
```

The origin should not blindly trust `X-Authenticated-Role` or `X-Forwarded-User` simply because the header is present. `verifyTrustedIdentityAssertion` must verify the sender, signature/issuer/audience/timestamps, or token per architecture.

## 16. Configuration management and preventing policy drift

Policy inconsistency often arises when gateway and origin are deployed by different teams, configurations live in scattered places, or new routes are not updated across all layers.

Helpful practices:

- Manage routes, methods, auth policies, quotas, and body limits as configuration as code.
- Define an owner and source of truth for each API/route.
- Use shared templates/modules for gateway and service bootstrapping while allowing origin-specific business policies.
- Review changes to routes, methods, audiences, header trust, and ingresses as security changes.
- Version policies and record who changed what, why, and when.
- Use canary or staged rollouts when changing gateway/mesh policies.
- Detect drift between desired configuration and running configuration.
- Remove legacy endpoints, listeners, DNS records, and ingresses once migrations finish.

Do not copy a shared policy file across services and let each one modify it uncontrolled. Policy bundles or generated configs can help, provided tests verify the outputs of each gateway/origin.

### 16.1. Checking policies at build and deploy time

CI/CD can verify:

- Every public route has explicit authentication requirements, except approved public endpoints.
- Every sensitive action has an origin authorization rule.
- No public ingress exists outside the intended gateway.
- No default allow or overly broad wildcard routes exist.
- Body, header, timeout, retry, and cache policies remain within approved bounds.
- Hostnames, issuers, audiences, trust bundles, and mTLS profiles match the environment.
- Production configurations do not enable debug mode or trust-all certificates.

Static checks do not replace integration tests. Test real traffic across hops to verify proxy rewrites, header stripping, and route matching.

## 17. Testing gateway-origin consistency

Tests should compare the same request sent through the public gateway and a controlled origin call path in a test environment. Never open the origin publicly just to test; use a network test runner inside the private environment.

### 17.1. Basic test matrix

| Scenario | Through gateway | Direct origin call in test | Expected result |
|---|---|---|---|
| Missing credentials | Rejected per policy | Unreachable or rejected | No bypass path |
| Wrong issuer/audience/expired token | Rejected | Origin also rejects invalid assertion/token | Action not executed |
| Forged `X-Role: ADMIN` header | Ignored | Origin rejects untrusted assertion | No privilege escalation |
| Valid user, wrong tenant/object | Origin denies object | Origin still denies | No BOLA |
| Unsupported method | Gateway rejects | Origin rejects | No method bypass |
| Encoded path/dot segment/duplicate slash | Same canonicalization or rejected | Origin does not route to sensitive endpoint | No path confusion |
| Oversized body | Capped at edge | Origin also caps | No resource bypass |
| Request smuggling/ambiguous framing | Rejected at proxy | No parser disagreement | No unintended backend requests |
| Private response cached | Cache not mis-shared | Origin responds per principal | No cross-user leak |
| Origin ingress bypassing gateway | N/A | Blocked by network/mTLS policy | Cannot bypass edge |

### 17.2. Testing route normalization

Write tests for the canonical path and encoding variants, such as:

```text
/api/accounts/acc-17
/api//accounts/acc-17
/api/public/../admin/users
/api/%2e%2e/admin/users
/api%2fadmin/users
/api/accounts%252fadmin
```

Expected behavior must align with your actual framework and proxy. Rejecting non-canonical forms is often preferable to trying to support them. What matters is that the gateway never inspects one route while the origin executes another.

### 17.3. Testing header spoofing and TLS

- Send forged `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` headers from clients.
- Send forged identity headers such as `X-User-Id`, `X-Role`, or `X-Authenticated-Subject`.
- Connect to the origin with an untrusted certificate, wrong-SAN certificate, or without a client certificate when mTLS is mandatory.
- Probe the origin via IPv4, IPv6, old hostnames, and internal ingresses.
- Verify the origin trusts only authorized proxies/workloads and rejects direct requests outside policy.

### 17.4. Testing caching and retries

- Warm the cache with a high-privilege user, then request with a low-privilege user.
- Test `GET`/`HEAD`, `ETag`, and `304` to inspect cached representations.
- Induce a timeout after origin commit to verify gateway retries do not create duplicate transactions.
- Verify `Retry-After`, rate limits, and quotas are consistent between gateway and origin.

## 18. Logging, monitoring, and divergence detection

To investigate policy mismatches, propagate correlation IDs across all hops. Gateway and origin logs should share the same request ID or trace ID to pinpoint where a request was interpreted or handled differently.

Fields to record:

- Normalized route template, method, and API version.
- Gateway route/policy ID and origin service/version.
- Verified principal/client/tenant at an appropriate identifier level.
- Authentication, authorization, rate-limit, and validation outcomes.
- Peer workload identity or ingress path.
- Request ID/trace ID, status, latency, and reason code.
- Applied policy version / config revision.

Do not log access tokens, API keys, session cookies, private keys, or sensitive payloads. Forwarded headers may contain personal IPs; store them strictly per data and retention policies.

Signals to monitor:

- Requests reaching the origin without a gateway identity or from unexpected network paths.
- Cases where the gateway rejects requests yet the origin logs similar requests succeeding.
- Uninventoried routes/methods or deprecated API versions still receiving calls.
- Divergent authentication/authorization decisions between gateway and origin.
- Spikes in 401/403/404 responses, unusual path encodings, or duplicate headers.
- Origin traffic diverging from gateway-forwarded traffic volume.
- Unplanned version skew between gateway and origin policy revisions.
- Expiring certificates, mTLS handshake failures, or newly appearing direct ingresses.

Do not compare raw total request counts alone; retries, health checks, internal calls, and cache hits naturally shift totals. Use request IDs/trace IDs and traffic classification to surface meaningful discrepancies.

## 19. Pre-release checklist for gateway or origin changes

- [ ] Maintain a complete diagram of hops from client to origin and all other ingresses.
- [ ] Origin is non-public or accepts traffic solely from trusted sources/proxies/workloads.
- [ ] IPv4, IPv6, listeners, ports, load balancers, and legacy ingresses have been audited.
- [ ] Default virtual hosts reject invalid hosts; `Host`/SNI are allowlisted.
- [ ] TLS/mTLS between gateway and origin verifies certificates/SANs; verification is never disabled.
- [ ] Client-supplied identity/forwarded headers are stripped or overwritten at trusted proxies.
- [ ] Origin trusts identity assertions only from authenticated sources and verifies issuer/audience/time/signature.
- [ ] Authentication and audiences match each origin API.
- [ ] Origin enforces function, object, tenant, and field authorization before side effects/responses.
- [ ] Gateway and origin agree on path normalization, methods, method overrides, and route rewrites.
- [ ] Request framing/duplicate headers are handled consistently by parsers; proxies/backends are up to date.
- [ ] Body, header, upload, decompression, timeout, concurrency, and retry limits exist at both layers.
- [ ] Rate limits/quotas cover multiple dimensions; origin protects business costs and dependencies.
- [ ] WAF/CORS/security headers are not treated as replacements for authorization.
- [ ] Cache policies do not share responses by URL when data depends on principal/tenant.
- [ ] Error responses do not leak stack traces or internal information through secondary ingresses.
- [ ] Configurations are managed/versioned with owners, reviews, and drift detection.
- [ ] Integration tests cover both gateway paths and controlled origin paths for bypass cases.
- [ ] Logs/traces carry end-to-end correlation IDs without credentials or sensitive payloads.

## 20. Key takeaways

The gateway and origin carry different responsibilities yet must remain consistent. The gateway controls entry points, routing, coarse authentication, WAF, and traffic limits. The origin understands data and business logic and must therefore enforce function-, object-, tenant-, and field-level permissions while validating inputs and bounding execution costs.

Never assume all requests arrive via the gateway. Close or restrict direct ingresses, check both IPv4/IPv6, management ports, and old listeners. When the gateway passes identity via headers, strip client-supplied headers and protect assertions with mTLS, signatures, or equivalent trust mechanisms. Never trust `X-Role`, `X-Forwarded-For`, or `X-Forwarded-Proto` without verifying their origin.

The gateway and origin must align on how paths, methods, headers, request framing, body limits, timeouts, caching, and retries are handled. A route protected at the gateway can still be bypassed through an alias or differing normalization at the origin. Manage policy as code, run integration tests across hops, and monitor drift to catch divergence after deployment.

A practical check is to send the exact same suite of requests—valid, unauthenticated, wrong role, wrong tenant, and abnormal path encodings—through both the gateway and a test origin ingress. Results must match the defined policy; the origin must never permit a request that was only blocked by a gateway rule that could be bypassed.

## References

- OWASP API Security Top 10 (2023) — API8:2023 Security Misconfiguration.
- OWASP REST Security Cheat Sheet — TLS, access control, HTTP methods, and error handling.
- OWASP HTTP Headers Cheat Sheet — forwarded headers and security headers.
- RFC 9110 — HTTP Semantics: request target, method, fields, and representation.
- RFC 9112 — HTTP/1.1: message syntax and routing.
- RFC 9113 — HTTP/2: framing and protocol behavior.
- RFC 8446 — TLS 1.3.
- OWASP Web Security Testing Guide — configuration, access control, and request smuggling testing.
