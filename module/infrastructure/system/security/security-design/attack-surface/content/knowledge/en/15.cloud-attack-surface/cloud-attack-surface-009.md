# API Gateway

An API gateway is the point that receives, controls, and routes API requests between clients and backend services. In cloud environments, gateways typically sit at the Internet perimeter, private networks, VPCs/VNets, service meshes, or between application domains. They can perform TLS termination, authentication, token validation, traffic limiting, request/response transformation, route-based routing, and telemetry collection.

Gateways are a critical component of the cloud attack surface because they concentrate many entry points into the system. A flawed route configuration can expose backends intended solely for internal networks; an authentication policy missing audience or scope checks can allow tokens to be misused across APIs; an unsafe request transformation can alter data meaning; and a compromised control plane can modify routes, policies, or upstreams at scale.

A gateway must not be treated as the sole layer of defense. Gateways help enforce consistent policies at the edge, yet backends still require proper authentication and authorization, input validation, resource limits, and data protection. Requests may traverse multiple gateways, proxies, CDNs, WAFs, and service meshes; each layer needs a clear contract for identity, headers, TLS, timeouts, and request interpretation.

This lesson covers how to inventory cloud API gateways, separate the data plane from the control plane, protect routes and upstreams, design authentication and authorization, handle JWT/OAuth/mTLS, control request normalization and protocol translation, mitigate SSRF and request smuggling, configure rate limits/WAF/CORS/caching, protect internal and multi-tenant APIs, monitor changes, and test within approved scope.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of an API gateway in cloud architecture and the attack surface.
- Distinguish the data plane, control plane, management endpoints, and developer portals.
- Inventory listeners, hostnames, routes, methods, upstreams, integrations, and API versions.
- Design route exposure and network paths following the principle of least privilege.
- Validate tokens accurately for issuer, audience, signature, expiration, and key rotation.
- Enforce authorization by scope, role, tenant, and resource at both gateway and backend.
- Distinguish API keys from identity authentication mechanisms.
- Configure TLS, mTLS, CORS, WAF, rate limits, and quotas appropriately.
- Identify risks from request smuggling, path normalization, header spoofing, and SSRF.
- Control caching, request/response transformations, payload sizes, and timeouts.
- Protect the control plane, route deployments, secrets, and IaC pipelines.
- Test gateways and backend integrations within approved scope.

## 1. API gateways in cloud architecture

An API gateway typically provides a stable entry point for multiple backends. Clients call a public or internal hostname; the gateway applies policies and forwards requests to services, functions, containers, serverless integrations, or third-party systems.

Common functions:

- TLS termination and certificate management.
- Routing by hostname, path, method, header, or version.
- Authentication via JWT, OAuth/OIDC, API keys, mTLS, or integrated identity mechanisms.
- Coarse-grained authorization such as scopes or product subscriptions.
- Rate limiting, quotas, throttling, and abuse prevention.
- Request/response transformations and protocol translation.
- WAF integration, bot control, and DDoS protection.
- Caching, compression, and response shaping.
- Logging, metrics, tracing, and developer portals.
- Connecting to backends via private networks, VPC links, service endpoints, or service meshes.

A gateway can be a managed cloud service, self-operated reverse proxy, ingress controller, or gateway deployed in Kubernetes. Regardless of the model, manage both data plane configurations and control plane permissions to alter configurations.

### 1.1. Reference request flow

~~~mermaid
flowchart LR
    C[Client / partner] --> DNS[DNS and edge]
    DNS --> W[WAF / DDoS controls]
    W --> G[API gateway data plane]
    G --> A[Authentication and policy]
    A --> R[Route and transform]
    R --> U[Private upstream]
    U --> S[Application service]
    S --> D[(Data and downstream services)]
    CP[Control plane / IaC] --> G
    O[Logs, metrics, traces] <-->|Telemetry| G
    O <-->|Service telemetry| S
~~~

A gateway may be a reverse proxy or managed proxy layer, yet it must explicitly define which requests are accepted, which identities are trusted, which routes are exposed, and which backends can be called.

### 1.2. Data plane and control plane

| Plane | Components | Primary risks |
|---|---|---|
| Data plane | Listeners, routes, policy runtime, proxies, upstream connections | Unauthorized requests, route bypasses, resource exhaustion |
| Control plane | Management APIs, console, configuration service, deployment pipelines | Unauthorized changes to routes, policies, certificates, or secrets |
| Developer portal | API catalog, docs, subscriptions, key issuance | Exposure of internal APIs, flawed key issuance, sensitive docs |
| Observability plane | Logs, metrics, traces, analytics | Exposure of tokens, PII, payloads, and topology |
| Integration plane | VPC links, private endpoints, service meshes, function integrations | Flawed trust boundaries, overly broad workload permissions |

A secure data plane can be negated if an attacker compromises control plane admin permissions. Conversely, a well-protected control plane still creates risk if listeners expose debug routes or backend bypasses exist.

## 2. Building an API gateway inventory

The inventory must reflect both client-facing endpoints and configurations behind the gateway. Recording only hostnames or gateway names is insufficient.

For each gateway or API product, record:

- Asset ID, environment, owner, and business criticality.
- Provider, region, account/project/subscription, and network zone.
- Public/private listeners, hostnames, ports, and protocols.
- API product, stage, version, and deployment identifier.
- Route paths, HTTP methods, hostname matching, and route priorities.
- Upstream services, functions, URLs, private links, or integration targets.
- Authentication mechanism, issuer, audience, scopes, and key references.
- Authorization policy, tenant boundaries, and resource ownership model.
- WAF, rate limits, quotas, cache, CORS, and transformation policies.
- TLS certificates, cipher policies, and mTLS trust configurations.
- Control plane roles, service identities, and deployment pipelines.
- Log destinations, retention, masking, metrics, and alerts.
- Last review, exposure changes, and testing evidence.

Do not put real secrets, private keys, bearer tokens, or API keys into the inventory. Use secret references, key IDs, and metadata sufficient for traceability.

### 2.1. API discovery and shadow APIs

APIs may exist outside the official catalog due to legacy deployments, experimental stages, secondary hostnames, debug routes, old versions, or other gateways. An inventory must reconcile multiple sources:

- Gateway route configurations and deployed stages.
- DNS records and certificate inventories.
- Cloud resource inventories and load balancer listeners.
- API specifications, OpenAPI documents, and developer portals.
- WAF logs, access logs, and service mesh telemetry.
- Backend route registries and deployment manifests.
- Cloud accounts/projects and network flow records.

Do not assume an API absent from the developer portal does not exist. Unused routes must have owners and traffic verified before decommissioning.

### 2.2. API lifecycle

Every API needs an explicit status: draft, test, active, deprecated, retired. Older API versions may still receive traffic even after new clients migrate. Set sunset dates, owners, and procedures to revoke routes, DNS, certificates, keys, policies, and backend permissions.

## 3. Classifying exposure and network paths

Gateways may be public on the Internet, private inside a VPC/VNet, reachable only from corporate networks, or strictly service-to-service. Public/private settings must reflect real need.

| Exposure type | Expected callers | Reference controls |
|---|---|---|
| Public API | Browsers, mobile apps, partners | WAF/DDoS, TLS, auth, rate limits, API authorization |
| Partner API | Registered partners | mTLS/OAuth client identity, dedicated quotas, contracts |
| Internal API | Workloads or users inside organizational networks | Private listeners, identity-aware access, segmentation |
| Service-to-service | Specific workloads | Workload identities, mTLS, least privilege |
| Admin API | Platform/security operators | Management networks, strong auth, MFA, privileged roles |
| Diagnostic API | Monitoring/SRE | Read-only roles, restricted networks, minimal output |

Private endpoints do not authenticate callers on their own. Private networks can be compromised, peering can widen reachability, or an internal workload can be compromised. Pair identity and authorization with network segmentation.

### 3.1. Do not expose backends directly unintentionally

If clients can reach backend origins directly, gateway policies can be bypassed. Check:

- Whether backend listeners have public IPs or public DNS.
- Whether security groups/firewalls permit access only from the gateway or authorized workloads.
- Whether services have unintended ingress/NodePort/LoadBalancer exposure.
- Whether serverless functions have public invoke URLs.
- Whether storage or admin endpoints have independent access paths.
- Whether legacy DNS records or origin hostnames remain active.

Backends should accept connections only from the gateway or authorized workloads while independently authenticating and authorizing requests. Blocking direct access does not replace backend authorization checks.

## 4. Routes, methods, and upstream configurations

Route mappings determine which service handles each request. Route errors can expose debug endpoints, send requests to the wrong upstream, or cause sensitive routes to inherit weaker policies.

### 4.1. Route inventory

For each route, identify:

- Hostname and path pattern.
- Allowed methods.
- Version and stage.
- Authentication and authorization policies.
- Upstream target and port.
- Request/response transformations.
- Timeouts, retries, and connection pools.
- Body sizes, header limits, and content types.
- WAF/rate limits/quotas.
- Cache policy.
- Owner and deployment source.

### 4.2. Specific routes vs. wildcard routes

Wildcard routes such as catch-alls can match unintended paths. If specific routes lack dedicated policies or precedence order is wrong, requests can fall into general routes and reach inappropriate backends.

Principles:

- Prefer explicit, specific routes.
- Use wildcards only when backed by an evaluated requirement.
- Reject unsupported HTTP methods.
- Never route debug/admin paths through public listeners.
- Review route precedence and fallbacks.
- Test encoded paths, trailing slashes, and path normalization.
- Remove legacy routes and unused integrations.

### 4.3. Upstream targets

Upstreams should come from managed configuration, never arbitrary URLs taken from requests. For dynamic routing, map an allowlisted identifier to registered upstreams. Never let headers, query parameters, or JSON bodies directly choose hostnames, ports, or schemes.

This mitigates SSRF and stops the gateway from acting as a proxy to metadata endpoints, control planes, or internal networks. If multi-region failover is needed, configure valid target sets and dedicated health policies rather than letting callers specify targets.

## 5. Authentication at the gateway

A gateway can verify identity before forwarding requests. However, gateway authentication is meaningful only if backends understand the forwarded identity context and refuse spoofed client headers.

Common options:

- OAuth 2.0 access tokens.
- OpenID Connect tokens in appropriate flows.
- JWT validation at the gateway.
- Opaque token introspection.
- Mutual TLS client certificates.
- API keys for application identification and quotas.
- Cloud workload identities or signed requests.
- Session cookies via BFF/reverse proxies.

Select mechanisms based on client types, trust boundaries, key management capabilities, and revocation requirements. Never treat a static API key as proof that a user is logged in or authorized for all resources.

### 5.1. JWT validation

When a gateway validates JWTs, check at minimum:

- Signature using an allowlisted algorithm.
- Issuer matching the expected identity provider.
- Audience matching the API or resource server.
- Valid expiration (`exp`) and not-before (`nbf`).
- Key ID (`kid`) mapped to trusted issuer keys.
- Required claims and token type per defined profile.
- Scopes/roles required for the route.
- Tenant/client bindings if required by the system.

Never merely decode a JWT and trust its claims. Never let tokens choose arbitrary algorithms or JWKS sources. Reject unsigned tokens. Check for algorithm confusion and how libraries handle key types.

### 5.2. JWKS and key rotation

Gateways may fetch public keys from JWKS endpoints. Requirements:

- Configure issuer/JWKS URLs from trusted configuration.
- Cache keys with reasonable TTLs.
- Handle unknown `kid` values without causing fetch storms.
- Support rotation and overlap windows per policy.
- Never let request headers control the JWKS URL.
- Monitor key fetch failures and signature validation errors.
- Maintain procedures to revoke or replace keys upon compromise.

When an identity provider rotates keys, the gateway must update rapidly enough without fetching keys synchronously on every single request.

### 5.3. Opaque tokens and introspection

Opaque tokens do not contain locally verifiable claims. Gateways can call an introspection endpoint to learn whether a token is active and which scopes are granted. Enforce timeouts, short caching, circuit breakers, and protect the credentials the gateway uses to call introspection.

If introspection fails, explicitly define fail-closed vs. degraded behavior based on risk. Never assume a token is valid when its status cannot be verified, unless the architecture has an approved policy with bounded impact.

### 5.4. API keys

API keys generally identify clients/apps or enforce quotas. They can be copied and replayed, so:

- Do not treat API keys as user authentication.
- Do not embed secret keys in public frontends.
- Scope keys by API product, method, quota, and environment.
- Support rotation/revocation and `last-used` metadata.
- Never write keys to logs.
- Prefer secret managers and separate keys per integration.
- Pair with OAuth or mTLS when stronger identities are required.

## 6. Authorization and tenant isolation

Authentication answers who is calling; authorization answers which actions that principal can perform on which resources. Gateways can verify scopes or product subscriptions, yet many decisions require business data only the backend possesses.

### 6.1. Layered authorization

- Gateways verify routes, methods, audiences, coarse-grained scopes, and client policies.
- Backends verify permissions on objects, tenants, owners, states, and business rules.
- The data layer enforces row-level security or access boundaries where appropriate.
- Background workers verify service identities and per-resource permissions.
- Admin APIs use separate privileged roles, auditing, and step-up authentication where needed.

Do not consider a scope like `api.read` sufficient to read every record. Backends must verify the user/tenant owns or is authorized for the exact object.

### 6.2. Tenant identity

Do not trust tenant IDs in queries, paths, bodies, or custom headers merely because requests transited the gateway. Tenants must bind to verified principals and server-side policies. If the gateway injects identity headers, strip matching client-supplied headers and configure private backends to accept gateway-authenticated headers exclusively.

### 6.3. Header identity propagation

Gateways frequently forward user/client context via headers. Design requirements:

- Strip client-supplied identity headers before generating internal headers.
- Use internal header names with explicit contracts.
- Sign or protect contexts when traversing multiple trust boundaries.
- Constrain backends to accept traffic only from authenticated gateways.
- Do not forward entire raw tokens if backends need only principal/scope.
- Verify issuer, subject, tenant, and audience before emitting contexts.
- Handle duplicate headers and case differences consistently.

Backends must never trust `X-User` or `X-Tenant` headers from any source capable of calling them directly. Prefer network identities paired with token exchange or signed identity contexts per architecture.

## 7. TLS, mTLS, and certificate lifecycle

TLS protects confidentiality and integrity on each hop. If a gateway terminates TLS and calls backends over plain HTTP, data between the gateway and backend is unencrypted on that hop.

### 7.1. TLS at the edge and upstream

- Require HTTPS for public APIs.
- Use platform-supported secure TLS versions and cipher policies.
- Automate certificate renewal and track expirations.
- Verify upstream hostnames and certificates.
- Avoid disabling certificate validation to work around connection errors.
- Encrypt gateway-to-backend traffic with TLS or appropriately evaluated private networks.
- Document TLS termination points and where plaintext can appear.

Private networks do not replace TLS if the threat model requires data-in-transit protection.

### 7.2. Mutual TLS

mTLS authenticates workloads or partners at the connection layer. Manage:

- Trust stores and CAs.
- Subject/SAN mapping to client identities.
- Certificate expirations and rotation.
- Revocation and handling compromised certificates.
- Authorization based on verified identities.
- TLS termination across gateways, service meshes, and backends.
- Never trust self-declared certificate subjects if chains are invalid.

mTLS authenticates the connection peer; backends still enforce route and resource authorization.

## 8. Request normalization and protocol consistency

Gateways, WAFs, and backends may interpret requests differently. Discrepancies in paths, headers, body framing, or encodings can create policy bypasses.

### 8.1. Path normalization

Risks arise when layers differ on how they process:

- Percent-encoding and double encoding.
- Dot segments such as single dots and double dots.
- Encoded slashes or backslashes.
- Duplicate slashes and trailing slashes.
- Unicode normalization.
- Path case sensitivity.
- Semicolon/path parameters.
- Duplicate query parameters or varying parameter order.

Gateways and backends must agree on canonicalization. Authorization must apply to the exact resource the backend processes. Never let a WAF inspect one path while the backend router resolves it to another.

### 8.2. HTTP request smuggling and parser disagreement

Request smuggling can arise when front-end proxies and back-end servers disagree on request boundaries, particularly with `Content-Length`, `Transfer-Encoding`, duplicate headers, or protocol translation.

Controls:

- Run updated gateways/proxies with proven request framing handling.
- Strip or normalize conflicting framing headers.
- Reject requests with framing ambiguity.
- Never forward hop-by-hop headers verbatim.
- Inspect HTTP/1.1, HTTP/2, and HTTP/3 behavior at every hop.
- Configure connection reuse and upstream protocols per vendor recommendations.
- Test in authorized environments against the real proxy chain.

Do not assume HTTP/2 on the client side means backends also speak HTTP/2. Gateways may downgrade or translate protocols; evaluate the entire chain.

### 8.3. Duplicate and hop-by-hop headers

Duplicate headers may be resolved differently by proxies, WAFs, and backends. Pay special attention to `Host`, `Content-Length`, `Transfer-Encoding`, `Authorization`, `Forwarded`, `X-Forwarded-For`, and identity headers.

Gateways must have rules to normalize or reject sensitive duplicate headers. Strip hop-by-hop headers per protocol and trust forwarded headers only from authenticated proxies.

## 9. SSRF and dynamic upstream routing

A gateway or API aggregation layer may fetch URLs or invoke upstreams on a client's behalf. If callers control destinations, the gateway can become an SSRF proxy.

Risk sources:

- URLs inside queries/bodies/headers.
- Callback URLs or webhook destinations.
- Unrestricted dynamic service discovery.
- Improperly forwarded `Host` or `:authority` headers.
- Request transformations choosing upstreams from untrusted input.
- Plugins or custom authorizers calling request-controlled URLs.
- Redirects from upstreams to internal addresses.

Controls:

- Retrieve upstream hosts/ports/schemes from registries or allowlist configurations.
- Never let callers set backend URLs.
- Block loopback, link-local, metadata endpoints, and unpermitted private ranges in URL-fetch features.
- Verify DNS resolution and handle DNS rebinding per architecture.
- Validate redirects and cap redirect follows.
- Egress firewalls permit gateways to call only required destinations.
- Never send credentials to untrusted hosts.
- Isolate plugin/integration permissions and limit outbound networking.

If a product proxies customer-registered URLs, implement onboarding and endpoint ownership verification, allowlists, egress isolation, and re-validation when DNS or certificates change.

## 10. WAF, DDoS, and abuse protection

WAFs help detect or block malicious request patterns at the edge, yet do not replace authorization, validation, or backend hardening.

### 10.1. WAF policies

- Enable managed rule sets suited to the API type.
- Transition detection/block modes via a testing process.
- Tune false positives using narrow per-route and per-rule exceptions.
- Never disable an entire rule set to resolve a single error.
- Review body inspection size limits and content types.
- Protect upload APIs and large-payload endpoints separately.
- Track rule versions and policy changes.
- Verify whether the WAF inspects requests post-normalization.

### 10.2. DDoS and rate limiting

Apply rate limiting across multiple dimensions:

- IP/network source.
- Authenticated principal or client ID.
- API key/product.
- Tenant.
- Route and method.
- Concurrent requests.
- Request cost or payload size.
- Burst and sustained rates.

Do not limit solely by IP since multiple users share NATs or attackers distribute across sources. For public APIs, combine edge DDoS controls, gateway quotas, backend concurrency limits, and appropriate queuing.

### 10.3. Distributed rate limits

When a gateway spans multiple instances/regions, local rate limits can multiply by instance count. Understand provider semantics: whether quotas are global, per-region, per-key, or eventually consistent. Place independent backend protections around expensive or financially impactful operations.

## 11. CORS and browser access

CORS dictates which browser JavaScript origins can read cross-origin responses. CORS is not authentication and does not stop non-browser clients from calling APIs.

Principles:

- Allowlist specific origins.
- Never reflect arbitrary `Origin` headers.
- Never combine wildcard origins with credentialed responses.
- Permit only required methods and headers.
- Control preflight and cache durations.
- Explicitly define cookie credentials and CSRF protections.
- Never use CORS to replace authorization.
- Verify origins per environment and API version.

If an API is strictly server-to-server, do not enable broad CORS. If using cross-site cookies, evaluate `SameSite`, CSRF tokens, and `Origin` validation.

## 12. Caching and sensitive data

Gateway caching improves performance yet easily leaks data if cache keys omit necessary context or private responses are shared.

Before enabling caching, determine:

- Whether responses vary by user, tenant, role, or entitlement.
- Which paths, queries, and headers compose cache keys.
- Whether authorization is evaluated before cache lookup.
- Whether caches separate private and public responses.
- How `Vary` and query normalization behave.
- How invalidation runs when data or permissions change.
- TTLs and stale response policies.
- Caching across gateway, CDN, browser, and backend layers.

Never cache responses holding private data or tokens without explicit partitioning and invalidation designs. For authenticated endpoints, default to no caching until cache keys and authorization order are proven safe.

## 13. Request/response transformations

Gateways can add, strip, or rewrite headers, queries, bodies, and statuses. Transformations execute code or policies on every route request, requiring review like application logic.

Risks:

- Stripping auth headers or injecting faulty identity headers.
- Body transformations dropping security-critical fields.
- Altering content types or encodings.
- Passing untrusted data into templates or expressions.
- Logging or forwarding tokens.
- Dynamically selecting upstreams.
- Turning backend errors into success responses.
- Breaking CORS or cache headers.
- Modifying paths after authorization has already been evaluated.

Use only needed transformations, keeping rules simple and versioned. Test every change against request/response contracts, security policies, and malformed inputs.

## 14. Payload sizes, timeouts, and connection management

Gateways are appropriate places to enforce early resource caps, provided limits align with backend and client contracts.

Controls include:

- Maximum request body and header sizes.
- Maximum URL/path/query lengths.
- Allowed content types and encodings.
- Upload caps and streaming policies.
- Connection timeouts, upstream timeouts, and total request deadlines.
- Idle timeouts and keep-alives.
- Retry policies and retryable methods/statuses.
- Maximum concurrent connections/requests.
- Compression and decompression limits.
- WebSocket/gRPC message sizes and idle policies.

Retries can duplicate side effects if the backend processed a request but the gateway lost the response. Retry only idempotent operations or requests with idempotency keys and clear semantics. Do not automatically retry every POST or payment request.

## 15. API versioning, deprecation, and shadow routes

Legacy versions may carry weaker policies or point to unmaintained backends. Gateway inventories must link versions to owners, backend releases, and sunset dates.

Requirements:

- Explicit versioning contracts.
- Prevent legacy routes from inadvertently inheriting weak auth policies.
- Inspect versions consistently across headers, paths, or media types.
- Track traffic by version.
- Announce deprecation and sunset timelines.
- Revoke old hostnames, routes, keys, and certificates.
- Remove outdated API specifications or documentation.
- Hunt for shadow APIs and uncatalogued routes.

Do not keep routes alive merely because short-term traffic is observed or missed. Check owners, batch jobs, partner contracts, and historical usage before decommissioning.

## 16. Developer portals and API specifications

Developer portals publish API catalogs, schemas, examples, subscriptions, and API key issuance. A misconfigured portal can expose internal endpoints or docs containing sample secrets.

Controls:

- Classify API catalogs into public, partner, and internal.
- Restrict portal access roles.
- Never publish OpenAPI documents containing internal server URLs, internal hostnames, or secrets.
- Never use real sample credentials.
- Review API specifications prior to import/deployment.
- Inspect policies automatically generated from imports.
- Protect subscriptions, key issuance, and app registrations.
- Review deprecated API versions.
- Audit catalog and product access changes.

OpenAPI describes a contract; it does not guarantee implementations enforce security schemes properly. Verify actual live routes and backend behavior, not solely spec files.

## 17. Control plane and gateway configuration

The control plane typically allows creating gateways, listeners, routes, policies, certificates, integrations, plugins, and access roles. It is a high-impact asset because one change can widen exposure across many APIs.

### 17.1. Identity and privileged access

- Require SSO and MFA for administrators.
- Separate read-only, deploy, security policy, and owner roles.
- Restrict permissions to create/edit public listeners.
- Use just-in-time privileges where supported by the platform.
- Never use personal long-lived access keys in pipelines.
- Separate production and non-production accounts/projects.
- Audit console, admin APIs, and role assignments.
- Revoke permissions when personnel or workloads change.

### 17.2. IaC and deployment pipelines

Managing gateways via Infrastructure as Code enables review, versioning, and rollbacks. However, over-privileged pipelines can deploy public routes or weak policies.

Requirements:

- Review changes to routes, auth, networking, and upstreams.
- Scan configurations for public exposure, wildcard routes, and insecure TLS.
- Scope pipeline identities by environment.
- Protect state files and secret references.
- Require approvals for sensitive production changes.
- Enable drift detection.
- Maintain rollbacks and post-deployment checks.
- Record deployment IDs linked to route/config versions.

Never let pipelines accept arbitrary configurations from untrusted pull requests and execute them with production privileges.

### 17.3. Secrets and certificates

Gateways may hold API keys, OAuth client secrets, private keys, backend credentials, and certificates. Use appropriate secret managers/KMS/HSMs, restrict read access, rotate, and audit. Avoid putting secrets into plaintext configs, environment dumps, or access logs.

## 18. Logging, metrics, and tracing

Gateways see requests at the edge and produce valuable telemetry. However, logging full requests can leak tokens, cookies, PII, or business payloads.

Record:

- Timestamps, request IDs, and trace IDs.
- Gateway, environment, route, and API version.
- Method, status code, and latency.
- Upstream service reference.
- Safe caller identity, client ID, or principal reference.
- Authorization decision and policy version.
- Rate-limit/WAF decision.
- Payload size and retry count.
- TLS/mTLS outcomes at an appropriate level of detail.
- Correlation IDs and deployment/config versions.

Do not log by default:

- `Authorization` headers, bearer tokens, API keys, or cookies.
- Passwords, client secrets, private keys.
- Full bodies containing personal data or secrets.
- Signed URLs and callback credentials.
- Sensitive identity headers.
- Query parameters that may contain tokens.

Apply masking, sampling, access controls, and retention. Structure logs to prevent log injection; bound lengths and sanitize control characters in client-supplied values.

## 19. Cloud-specific integrations

Each cloud provider uses specific product names and semantics. Whether using a managed service or self-operated gateway, review:

- API Gateway services and stages/deployments.
- Application Load Balancers or network load balancers.
- WAF associations and DDoS protections.
- PrivateLink/VPC Link/private integrations.
- Serverless function invocation permissions.
- IAM roles for the gateway and integrations.
- Resource policies, endpoint policies, and security groups.
- Cloud DNS, custom domains, and certificate managers.
- Cloud logging, metrics, and audit trails.
- Cross-account/project integrations.

Do not grant broad function invocation or backend access permissions just because the gateway calls one integration. Bind resource permissions to the exact gateway identity, stage, or resource ARN per provider model. Inspect cross-account and private endpoint policies.

## 20. WebSocket, gRPC, and alternative API types

Not all APIs are simple HTTP request/response flows. WebSocket, gRPC, GraphQL, and streaming endpoints carry distinct semantics.

### 20.1. WebSocket

- Authenticate at handshake and check origin for browser clients.
- Verify authorization per channel/action, not just at connection time.
- Cap connection counts, message sizes, and idle times.
- Support session revocation and closing connections when permissions change.
- Never trust client-supplied message types or tenant fields.
- Control ping/pong and reconnect storms.

### 20.2. gRPC

- Enforce TLS/mTLS and validate metadata.
- Check service/method authorization.
- Cap message sizes, deadlines, and concurrent streams.
- Verify HTTP/2 behavior across the proxy chain.
- Never log metadata containing tokens.
- Inspect reflection endpoints and expose only when needed.

### 20.3. GraphQL

- Cap query depth, complexity, aliases, and batch sizes.
- Enforce authorization in resolvers/resources.
- Disable public introspection if required by policy, though never treat it as authorization.
- Limit persisted queries or operation allowlists where appropriate.
- Protect field-level access and avoid resolvers triggering unbounded N+1 or fan-out queries.

## 21. Testing API gateways within approved scope

Testing uses authorized APIs, hostnames, client identities, tokens, and test data. Never fuzz or send load to production, partner, or other-tenant APIs without explicit scope.

### 21.1. Inventory and route exposure

- List hostnames, listeners, routes, methods, stages, and backends.
- Inspect wildcard and fallback routes.
- Verify debug/admin routes are not public.
- Confirm backend origins cannot bypass the gateway.
- Reconcile API catalogs with traffic and cloud inventories.
- Inspect legacy API versions and unowned routes.

### 21.2. Authentication and authorization

- Tokens with bad signatures, issuers, audiences, or expirations must be rejected.
- Test unknown `kid` values and key rotation behavior.
- Valid tokens missing scopes must be rejected.
- API keys must not grant user permissions beyond contract.
- Invalid or expired mTLS certificates must be rejected.
- Modifying tenant/resource IDs must not return out-of-privilege data.
- Client-supplied identity headers must not be trusted by backends.
- Backends must reject direct requests outside the gateway trust boundary.

### 21.3. Request parsing and transformations

- Check path encoding, dot segments, duplicate slashes, and trailing slashes.
- Test duplicate `Host`, `Authorization`, and framing headers in approved test harnesses.
- Verify request smuggling protections across the proxy chain.
- Check content types, body sizes, and header sizes.
- Confirm transformations do not strip auth/tenant fields.
- Verify redirects and dynamic upstreams do not introduce SSRF.
- Verify response headers and CORS policies match contracts.

### 21.4. Abuse protections and caching

- Test rate limits by IP, principal, tenant, and route.
- Verify distributed quotas per provider semantics.
- Test concurrent requests and backend timeouts.
- Verify retries do not duplicate side effects.
- Confirm caches never serve user A's responses to user B.
- Check WAF rules and per-route exceptions.
- Test large request bodies, compression, and streaming limits.

### 21.5. Control plane and observability

- Verify unauthorized roles cannot modify routes or policies.
- Confirm pipelines deploy only to the intended environment.
- Confirm production changes require approvals and auditing.
- Ensure secrets do not appear in config exports or logs.
- Confirm diagnostic and management APIs are not public.
- Test deployment rollbacks and drift detection.
- Verify logs contain no tokens, cookies, or sensitive payloads.

### 21.6. Stop conditions

Stop testing if requests hit out-of-scope backends, APIs, tenants, or hostnames; uncover real data; trigger business side effects; cause significant load or errors; or cause unplanned production configuration changes. Record request ID, route, environment, timestamp, and outcome; never record tokens or secrets. Report to contacts per Rules of Engagement.

## 22. Example: public API gateway for an ordering app

A mobile app calls a public API gateway. The gateway validates access tokens from an identity provider, rate-limits per client and route, and forwards requests to an order service via private integration. The order service enforces per-order permissions and stores data.

| Component | Design | Controls |
|---|---|---|
| Public listener | HTTPS custom domain | TLS certificate, WAF, and DDoS protection |
| Authentication | OAuth access token | Issuer, audience, signature, expiry, and key rotation |
| Gateway authorization | Scopes `orders.read`/`orders.write` | Method and route policies |
| Client quotas | Per-client and per-route | Burst, sustained rate, and concurrency |
| Upstream | Private integration to order service | Backend not public, dedicated gateway identity |
| Backend authorization | Principal + tenant + order owner | Object-level permission checks |
| Header propagation | Gateway generates identity context | Strip spoofed client headers; backend trusts only gateway |
| Caching | Do not cache personal responses by default | Private data isolation |
| Logging | Request ID, route, status, latency | Mask tokens, cookies, and PII |
| Control plane | IaC pipeline | Reviews, approvals, least-privilege roles, and drift detection |

Processing flow:

1. Client connects over HTTPS and presents an access token.
2. WAF and edge protections inspect the request at the perimeter.
3. Gateway validates the token and enforces route/method policies.
4. Gateway strips client-supplied identity headers and builds a verified context.
5. Gateway forwards the request via private integration to the order service.
6. Order service validates the context and enforces order and tenant permissions.
7. Service executes appropriate idempotent operations and returns a response.
8. Gateway records masked telemetry and returns the result to the client.

If gateway policies fail or the token lacks scopes, the request must be denied before reaching the backend. If the backend is called directly from another network, the backend must still independently authenticate callers and enforce authorization.

## 23. Sample API gateway control profile

The YAML below illustrates a public API gateway with private upstreams. Replace values with verified configurations and policies.

~~~yaml
api_gateway:
  id: orders-public-api
  environment: production
  owner: api-platform-team
  exposure:
    listener: public_https
    hostname: api.example.com
    tls_required: true
    backend_direct_public_access: forbidden
  routes:
    - id: orders-read
      path: /v1/orders/*
      methods:
        - GET
      upstream: private-order-service
      authentication: oauth_access_token
      required_scope:
        - orders.read
      cache: disabled_for_private_data
    - id: orders-write
      path: /v1/orders
      methods:
        - POST
      upstream: private-order-service
      authentication: oauth_access_token
      required_scope:
        - orders.write
      idempotency: required
  token_validation:
    issuer: configured_identity_provider
    audience: orders-api
    signature: required
    algorithms: allowlist
    expiry: required
    jwks_source: trusted_configuration
  authorization:
    tenant_from_verified_identity: true
    object_level_check_in_backend: required
    client_identity_header: gateway_generated_only
  network:
    upstream_private: true
    egress_allowlist: required
    caller_supplied_upstream: forbidden
  protections:
    waf: enabled
    ddos_protection: enabled
    rate_limit: policy_defined
    request_size_limit: policy_defined
    upstream_timeout: policy_defined
    retry_non_idempotent: forbidden
    cors_origins: explicit_allowlist
  control_plane:
    sso_mfa: required
    privileged_roles: least_privilege
    production_change_approval: required
    configuration_as_code: required
    drift_detection: enabled
  observability:
    request_id: required
    log_authorization_header: false
    log_cookie: false
    log_full_body: false
    record_route_and_policy_version: true
  review:
    last_verified: "2026-11-28"
    test_suite: api-gateway-security
~~~

`policy_defined` fields must be specified according to SLOs, throughput, business criticality, and provider semantics. Examples do not replace inspecting actual configurations, IAM permissions, and backend connection paths.

## 24. Monitoring metrics

Gateway telemetry should support detecting abuse, misconfigurations, and exposure changes.

| Metric | What to observe |
|---|---|
| Request volume by route | Traffic by hostname, route, method, and client |
| Authentication failure rate | Invalid tokens, invalid issuer/audience, introspection failures |
| Authorization denial rate | Requests missing scopes or lacking resource permissions |
| Rate-limit events | Requests throttled by principal/tenant/route |
| WAF block/challenge rate | Detected request patterns and abnormal spikes |
| Upstream latency/errors | Latency and failures per backend |
| 4xx/5xx distribution | Error ratios by route and version |
| Unknown route attempts | Requests to unregistered paths or methods |
| Public backend exposure | Backend listeners or origins directly reachable |
| Certificate expiry/rotation | Expiring certificates or failed rotations |
| Config drift | Divergence between deployed configurations and actual state |
| Admin changes | Modifications to routes, policies, secrets, certificates, and roles |
| Sensitive logging findings | Tokens, cookies, PII, or bodies appearing in logs |
| API version traffic | Traffic still hitting deprecated versions |

Establish baselines by route, client, tenant, region, and time. Releases or partner onboarding can shift traffic; check change records before concluding an attack is underway.

## 25. Common mistakes

**Trusting the gateway as the sole authorization layer.** Backends may be callable directly or traffic may arrive via other paths. Keep authorization in backends and protect origins.

**Decoding JWTs without verifying signatures.** Claims can be forged. Validate issuer, audience, expiration, algorithms, and keys.

**Using API keys as user identities.** Keys typically identify applications and quotas, not user rights on resources.

**Trusting client-supplied identity headers.** Headers can be spoofed. Strip incoming headers, generate verified contexts, and lock down backend calling paths.

**Letting callers choose upstream URLs.** The gateway can become an SSRF proxy. Use upstream registries/allowlists and egress controls.

**Using overly broad wildcard routes.** New routes or debug endpoints may be exposed unintentionally. Review route precedence and method allowlists.

**Using only private networks for authentication.** Internal workloads can be compromised. Pair network segmentation with workload identities and authorization.

**Ignoring path normalization and duplicate headers.** Gateways/WAFs/backends can parse requests differently. Normalize or reject ambiguous requests.

**Enabling caching on all GET requests.** GETs can return user- or tenant-specific data. Verify cache keys, authorization order, and invalidation.

**Using CORS as authentication.** CORS only governs browser response access. APIs still require authentication and authorization.

**Retrying all requests.** Retrying POSTs or non-idempotent operations can duplicate side effects. Define retry semantics and idempotency.

**Exposing diagnostic or management APIs.** Endpoints can reveal topology or allow configuration changes. Separate listeners and restrict identities.

**Protecting the data plane while neglecting the control plane.** Deployment rights can open public routes or alter auth policies. Protect IAM, pipelines, IaC, and auditing.

**Relying solely on OpenAPI specs.** Specs may not reflect real routes or runtime policies. Reconcile against deployed configurations and backend behavior.

## 26. API gateway review workflow

A review cycle can proceed in this sequence:

1. List gateways, listeners, hostnames, stages, API products, versions, and owners.
2. Gather routes, methods, upstreams, integrations, transformations, and deployment versions.
3. Classify public, partner, internal, service-to-service, admin, and diagnostic exposure.
4. Inspect backend origins, private integrations, DNS, and gateway bypass paths.
5. Review JWT/OAuth/API keys/mTLS, issuers, audiences, scopes, key rotation, and revocation.
6. Verify tenant identities, header propagation, and object-level authorization in backends.
7. Inspect wildcard routes, path normalization, duplicate headers, request framing, and protocol translation.
8. Review upstream allowlists, redirects, SSRF, egress policies, and TLS validation.
9. Check WAF, DDoS, rate limits, quotas, CORS, caching, payload sizes, timeouts, and retries.
10. Review control plane IAM, developer portals, secrets, certificates, IaC pipelines, and drift detection.
11. Check logging, masking, metrics, tracing, API versions, and shadow routes.
12. Execute scoped testing using authorized test clients, tokens, and backends.
13. Document findings, evidence, owners, priorities, and remediation deadlines.
14. Update the attack surface inventory after every route, exposure, identity, or upstream change.

Every gateway needs an owner, network exposure, listeners, route inventory, upstream map, identity policies, authorization contracts, control plane roles, certificate/secret references, WAF/rate policies, logging policies, and test evidence. Maintaining these records lets organizations determine which APIs are open, who can call them, where requests route, and who holds power to change protective policies.

## Conclusion

An API gateway is a centralized control point in the cloud as well as a high-impact asset. Protecting a gateway requires governing both the data plane and the control plane: inventorying routes and upstreams; restricting public exposure; verifying tokens and client identities; authorizing by route, tenant, and resource; enforcing TLS/mTLS; normalizing requests; preventing SSRF and parser disagreements; applying appropriate WAF, rate limit, quota, and cache policies; and securing pipelines, secrets, and management configurations. Backends must still enforce per-resource permissions and distrust spoofable headers. Reconciling gateway inventories with cloud networks, API catalogs, IAM, and telemetry reduces route bypasses, backend exposure, API abuse, and unauthorized configuration changes.
