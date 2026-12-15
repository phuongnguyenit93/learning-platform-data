# Gateways and Backends — Authentication and Authorization Boundaries in Distributed Systems
 
> **Chapter:** Authentication in Distributed Systems  
> **Topic:** Gateways and backends

In distributed systems, requests typically pass through multiple components before reaching data: browser/mobile apps, CDNs or load balancers, API gateways, backend services, message brokers, and databases. Each component may lie within a different trust boundary. Consequently, authentication at the gateway is an important layer of control, yet it does not automatically prove every backend can trust the request, user identity, or access rights propagated by the gateway.

The **gateway** is typically the centralized entry point that terminates external TLS, verifies access tokens, enforces rate limits, routes traffic, and applies common policies. The **backend** executes business logic, checks permissions on resources, and accesses data. Secure design must clearly establish what the gateway is responsible for, what the backend must verify itself, how identity is propagated, and how service-to-service calls are authenticated.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting authentication, credentials, tokens, sessions, authorization boundaries, tenant context, SSO, and workload identity. Learners will model trust boundaries between gateways and backends, verify tokens for the right audience, safely propagate principals/delegation, protect internal APIs, and handle risks such as header spoofing, confused deputy, token replay, stale authorization, and request forgery.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain the role and limits of API gateways in distributed system authentication.
2. Distinguish user authentication, workload/service authentication, and per-resource authorization.
3. Design token validation flows at gateways and backends across issuer, audience, signature, expiry, and scope.
4. Choose how to propagate identity context via token delegation, token exchange, or authenticated internal metadata.
5. Distinguish user tokens, ID tokens, access tokens, service tokens, and workload identities.
6. Establish mTLS or workload identity mechanisms to authenticate gateways to backends.
7. Prevent clients from spoofing identity headers, tenant headers, or forwarded headers.
8. Apply defense in depth without turning the gateway into a single point of trust.
9. Handle authorization, revocation, caching, retries, asynchronous jobs, and failure modes.
10. Build a threat model, test plan, and production checklist for gateway/backend authentication.

## 2. Gateways and Backends in Distributed Architectures

An API gateway receives requests from clients and forwards them to one or more backends. It can provide TLS termination, routing, authentication, rate limiting, request size limits, WAF integration, and observability. Backend services implement business logic and typically know resource details, tenants, ownership, and authorization conditions.

~~~mermaid
flowchart LR
    C["Browser / Mobile / Partner"] --> E["Edge: CDN / Load balancer"]
    E --> G["API Gateway"]
    G --> A["Identity Provider / Token verifier"]
    G --> S1["Backend service A"]
    G --> S2["Backend service B"]
    S1 --> D1["Database / Resource store"]
    S2 --> D2["Database / Resource store"]
    S1 --> Q["Message broker"]
    Q --> W["Background worker"]
~~~

### 2.1. What Gateways Typically Do

- Verify access tokens or sessions per policy;
- Block requests lacking valid authentication;
- Enforce rate limits, quotas, and size limits;
- Normalize select request metadata;
- Select appropriate routes and backends;
- Record correlation IDs and security telemetry;
- Forward identity context per internal contract.

### 2.2. What Backends Must Still Do

- Authenticate the calling service or gateway;
- Verify tokens/context were issued for that specific backend;
- Check current account state, tenant membership, and authorization;
- Check resource ownership and object-level permissions;
- Validate inputs and business state;
- Re-check permissions at commit time for sensitive actions;
- Record audit logs by principal, actor, tenant, and action;
- Distrust client-supplied identity data.

### 2.3. Gateways Are Not Authorization Oracles

Gateways rarely hold enough business data to know whether a user can edit a specific transcript, view a learner's profile, or approve a payment. A gateway can verify tokens and enforce coarse-grained policies, while the backend must still check permissions on the resources it manages.

## 3. Identities Involved in a Request

A request traversing a gateway and backend can involve multiple principals:

| Identity | Role | Example |
| --- | --- | --- |
| **End user** | Authenticated end user | Instructor |
| **Client application** | Application sending the request | Web portal or mobile app |
| **Gateway workload** | Service handling and forwarding the request | API gateway instance |
| **Backend workload** | Service receiving the request | Grade service |
| **Delegated actor** | Identity acting on behalf of the user | Service A calling Service B on behalf of user |
| **Resource owner** | Owner of the resource | Tenant/school |

Never collapse these identities into a single user ID field. The backend needs to know who the end user is, which service is calling it, how far that service may represent the user, and what scope the resource belongs to.

### 3.1. Subject and Actor

- **Subject:** principal toward whom or on whose behalf an action is performed.
- **Actor:** entity directly sending the request or executing the action.
- **Client:** OAuth application that requested the token.
- **Audience:** resource server permitted to receive the token.

In a delegated call, the subject may be the user while the actor is the gateway or service A. If a backend sees only a user ID without authenticating the calling service, another workload could spoof the user context.

## 4. Trust Boundaries and Trust Models

A secure architecture must explicitly state which components are trusted, on what evidence, and within what scope.

~~~mermaid
flowchart TD
    U["Untrusted client network"] -->|TLS + access token| G["Gateway trust boundary"]
    G -->|mTLS + backend-scoped token| B["Backend trust boundary"]
    B -->|DB identity / scoped credentials| D["Data trust boundary"]
    G -->|Authenticated workload identity| I["Identity / token service"]
    B -->|Authenticated workload identity| I
~~~

### 4.1. Do Not Trust the Internal Network by Default

A service inside a private subnet can still be compromised, misconfigured, or called by an unintended workload. Network location is not proof of identity. Backends must authenticate calling services and verify tokens/context per policy.

### 4.2. TLS Termination at the Gateway

The gateway can terminate external TLS and then open a new TLS connection to the backend. If the gateway sends unencrypted HTTP over an internal network, requests can be eavesdropped on or tampered with if an attacker compromises a network segment. For sensitive data, use internal TLS, and mTLS when mutual authentication is needed.

### 4.3. Defining Trust Per Hop

Client-to-gateway, gateway-to-backend, and backend-to-backend are distinct connections. Each hop requires:
- The caller is authenticated;
- The receiver is authenticated;
- The token has an appropriate audience;
- Metadata travels over a trusted channel;
- Permissions and scope are bounded;
- Revocation and rotation mechanisms exist.

Never conclude that because the first hop used HTTPS, all subsequent hops are protected.

## 5. Authentication at the Gateway

The gateway can act as an OAuth2 resource server or integrate with token introspection/JWKS. It must validate access tokens before routing requests.

### 5.1. Basic Token Checks

For JWT access tokens, the gateway must verify:
- Signature using a trusted key from a configured issuer;
- Algorithm is on the allowlist and matches the key;
- Exact issuer;
- Audience includes the gateway/API or appropriate resource server;
- `exp` and `nbf` expiration times if present;
- Token type/profile matches the expected access token;
- Scope/permissions match the coarse-grained route;
- Client, tenant, or authentication context if required by policy.

Never select an algorithm solely from the token header. Never fetch JWKS from an arbitrary URL supplied by the token. Pin the issuer and configure trusted key sources.

### 5.2. JWT Access Tokens vs. ID Tokens

An ID token proves login results to an OIDC client. An access token is issued to access resource servers. API gateways should never accept an ID token as a bearer credential merely because it is a validly signed JWT.

A cryptographically valid token of the wrong type or wrong audience must still be rejected.

### 5.3. Opaque Tokens and Introspection

For opaque access tokens, the gateway can call an introspection endpoint to determine whether the token is active, along with its subject, client, scope, and audience per the authorization server contract. Secure the connection to the introspection service, cache results with appropriate TTLs, and handle outages per risk policy.

### 5.4. Token Validation Does Not Replace Authorization

A scope like `grades:read` may allow accessing a group of APIs, yet does not prove a user may read every gradebook. The gateway can check coarse scopes; the backend still checks tenant, resource ownership, roles, and current state.

## 6. Token Forwarding: Why Passing the Raw Token Can Be Dangerous

A simple implementation has the gateway forward the client's access token to every backend. This can work, depending on who the token was issued for and what permissions it contains.

Risks:
- A token with audience for API A gets sent to API B;
- Backend B accepts overly broad tokens;
- Client tokens leak into logs or tracing;
- A compromised backend uses the token to call other services;
- Tokens carry broader scopes than downstream requires;
- Backends cannot distinguish direct user calls from gateway delegation.

### 6.1. When Can Forwarding Be Acceptable?

If the token is issued for the exact resource server, all backends receiving it reside in the same trust boundary, and policy permits it, forwarding can be appropriate. Bound audience, scope, TTL, network paths, and secret handling; each backend still validates the token per contract.

### 6.2. When Is Token Exchange Needed?

When a gateway or service A calls backend B on behalf of a user, OAuth 2.0 Token Exchange or an IdP-supported on-behalf-of mechanism can be used. The new token contains:
- Audience specific to backend B;
- Minimal scope for the required business operation;
- Subject as the original user;
- Actor/client identifying the calling service;
- Short lifetime;
- Context/tenant bound per policy.

Never fabricate custom tokens or self-sign identity headers with a shared secret when standard token exchange/workload identity mechanisms exist.

## 7. Token Exchange and Delegation

Delegation lets a service perform actions on behalf of a user within bounded scope. It must preserve both the original user identity and the calling service.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant AS as Authorization Server
    participant B as Backend B
    C->>G: Request + user access token
    G->>G: Validate issuer, audience, expiry, scope
    G->>AS: Token exchange: subject token + target audience
    AS-->>G: Token scoped to Backend B
    G->>B: Request + delegated token over mTLS
    B->>B: Validate token and gateway workload
    B->>B: Authorize user + actor + resource
    B-->>G: Response
    G-->>C: Response
~~~

### 7.1. Subject Token

The subject token represents the original user or principal. The authorization server validates the token and policy before issuing a new token. The gateway should never assume every subject token sent by a client is eligible for exchange.

### 7.2. Actor Token or Actor Claim

Token exchange can represent the actor service. The backend needs to know which service is acting on behalf of the user. The actor claim must come from a trusted issuer and be verified, not be a JSON field inserted by the gateway that the backend skips checking.

### 7.3. Delegation Constraints

- Allow only registered target audiences;
- Minimal scopes;
- Short TTLs;
- Disallow uncontrolled delegation chains;
- Limit hop count or record the delegation chain;
- Prevent services from elevating subject privileges;
- Check tenant and resource scope at the backend;
- Audit actor and subject.

### 7.4. Impersonation vs. Delegation

Impersonation typically makes downstream see the service as if it were the user. Delegation preserves both the service actor and the user subject. When audits require knowing both the requester and the executing service, delegation provides clearer context.

## 8. Authenticating Gateways to Backends with mTLS

mTLS authenticates both client and server during the TLS handshake. The gateway verifies the backend's certificate; the backend verifies the gateway's certificate or corresponding workload identity.

### 8.1. Benefits

- Authenticates the calling workload via certificates;
- Encrypts traffic on every hop;
- Reduces the chance of rogue workloads calling internal endpoints;
- Can bind certificate identity to service accounts/namespaces;
- Supports rotation and short-lived certificates in service meshes/PKI.

### 8.2. What mTLS Does Not Do Automatically

mTLS does not prove the end user is authorized to access a resource. It only authenticates the workload/client certificate and protects the channel. Backends still must verify delegated user context and authorization.

### 8.3. Certificate Identity Mapping

Backends should map certificate identity/SPIFFE ID/SAN against an allowlist of service principals or policies. Never merely verify the certificate chains to a common CA and then allow every certificate under that CA to call every API.

### 8.4. TLS Termination and Re-Encryption

If the gateway terminates client-facing TLS, it must open a new TLS/mTLS connection to the backend. The backend cannot treat the original client certificate as the peer certificate of the internal connection once the gateway terminates TLS, unless a dedicated, verified proxy attestation mechanism exists.

Never forward the certificate subject in a header and trust it as mTLS proof. Headers are mere data; the backend must authenticate the gateway and check that metadata comes from a trusted source.

## 9. Workload Identity Across Services

In distributed systems, services need distinct identities rather than relying on a shared API key or trusting network IPs.

### 9.1. Workload Identity

Workload identities can be issued based on:
- Service accounts/namespaces;
- Container/VM platform identities;
- SPIFFE IDs or equivalents;
- Short-lived certificates;
- Cloud workload identity federation.

Credentials must be provisioned automatically, audience-restricted, and rotatable/revocable.

### 9.2. Least Privilege for Services

Service A should only hold rights to invoke necessary operations on Service B. Never issue a single internal token with admin scope to every microservice.

### 9.3. Never Use IPs as Service Identities

IPs/hostnames can change, be reused, or be shared via NAT. Network policies are useful defense in depth, but do not replace workload identity authentication.

## 10. Identity Context and Internal Headers

Some gateways inject headers like user ID, tenant ID, role, or scope for backends to read. This is easy to implement yet dangerous if backends cannot tell who created the headers.

### 10.1. Header Spoofing

Clients can pre-populate headers:
- `X-User-Id`;
- `X-Role`;
- `X-Tenant-Id`;
- `X-Authenticated-User`;
- `X-Forwarded-User`.

If the gateway appends new values without stripping client-supplied values, the backend may mistakenly read an attacker-controlled header.

### 10.2. Safe Rules

- The gateway must strip/overwrite all client-received identity headers;
- Backends accept traffic only from authenticated gateways/services;
- Internal channels use mTLS or workload identity;
- Metadata follows an explicit schema/contract;
- Backends verify issuer/signature if metadata is a token/signed assertion;
- Never treat tenant/user headers as sole proof without authenticated channels and trust contracts;
- Never allow clients to send roles or permissions for backends to honor.

### 10.3. Do Not Invent Ad-Hoc Signed Headers

An HMAC-signed header creates a custom protocol carrying key distribution, rotation, replay, canonicalization, audience, timestamp, and downgrade pitfalls. Prefer audience-scoped access tokens, token exchange, mTLS, or standard assertion mechanisms. If signed context must be used, design and review it rigorously.

## 11. Tenant Context Across Gateways and Backends

In multi-tenant SaaS, the tenant selector often arrives from host, path, or request. The gateway can perform initial tenant resolution, yet the backend must still verify membership and resource ownership.

### 11.1. Tenant Context is Not Permission

A verified tenant header only indicates which tenant the request targets. It does not prove the user is a member or the resource belongs to that tenant. The backend must check:
- Principal subject;
- Tenant active status;
- Membership active status;
- Role/permissions within the tenant;
- Resource tenant ownership;
- Permitted action.

### 11.2. Binding Tokens to Tenants

If a token contains a tenant claim, the backend must verify the token and its freshness. A user can hold different roles in tenants A and B; never apply tenant A's role claims when a request targets tenant B.

### 11.3. Tenant Switching

When a client switches tenants, the gateway/backend must re-resolve the tenant and check membership. Never reuse cached authorization from the prior tenant. Under concurrent requests, context must be bound to each request or specific token/session scope to avoid cross-tenant mix-ups.

## 12. Authorization Defense in Depth

Gateways can block requests lacking valid tokens or coarse-grained scopes. Backends understand domain resources and must make object-level decisions.

~~~mermaid
flowchart TD
    R["Request arrives at gateway"] --> G1["Validate access token"]
    G1 --> G2["Coarse route/scope policy"]
    G2 --> M["mTLS + workload identity"]
    M --> B1["Backend validate delegated token"]
    B1 --> B2["Check account + membership"]
    B2 --> B3["Check resource tenant + ownership"]
    B3 --> B4["Check action/role/ABAC"]
    B4 --> D{"Allowed?"}
    D -->|"Yes"| X["Execute business logic"]
    D -->|"No"| N["DENY + audit"]
~~~

### 12.1. Authentication and Authorization Are Separate Steps

Token validation at the gateway does not mean the request is authorized. Backends should not infer authorization merely because a request arrived via the gateway. Nor should backends check only the user ID while ignoring action and resource.

### 12.2. Policy Enforcement at the Backend

Every backend must determine:
- Which issuers/clients are accepted;
- Which audience belongs to the service;
- Which calling services may invoke endpoints;
- Which user subject is being represented;
- Which actions/resources/tenants are permitted;
- Whether authentication freshness/assurance is sufficient.

### 12.3. Internal Endpoints Are Not Inherently Safe

Internal endpoints can be reached via SSRF, compromised workloads, misconfigured ingress, or service mesh bypasses. Sensitive endpoints require appropriate authentication and authorization even when not exposed to the public Internet.

## 13. API Gateways and Backends in the BFF Pattern

A Backend-for-Frontend (BFF) can hold tokens server-side and issue session cookies to browsers. Browsers do not necessarily receive access tokens usable directly against every API.

### 13.1. Benefits

- Reduces exposure of access/refresh tokens in the browser;
- Enables server-side session management;
- Scopes tokens by backend and audience;
- Centralizes CSRF, cookie, and session lifecycle controls.

### 13.2. Risks

- The BFF becomes a sensitive component requiring hardening;
- Cookie sessions require CSRF protection;
- The BFF must authenticate downstream services and scopes;
- Avoid turning the BFF into an uncontrolled broadly privileged proxy;
- Session revocation and logout must stay synchronized.

### 13.3. A BFF Must Still Protect Backends

If a BFF calls backends using a broad service token, backends lose user context. Use delegation or verified policy context so backends know on whose behalf the action is performed.

## 14. Request Context, Tracing, and Auditing

Observability metadata helps track requests, but is not authentication evidence.

### 14.1. Correlation IDs and Trace Context

Trace IDs, span IDs, and correlation IDs link logs/traces. They may originate from clients and must be validated/normalized per policy. Never use trace IDs as identity, tenant authorization, or secrets.

### 14.2. Security Audit Context

Audit events can record:
- Subject/user reference;
- Actor/workload identity;
- Client application;
- Tenant;
- Action and resource reference;
- Required authentication method/context;
- Gateway/backend service;
- Decision and reason code;
- Correlation ID;
- Timestamp and policy version.

Never log access tokens, refresh tokens, session cookies, passwords, or private keys.

### 14.3. Preserving the Actor Chain

In a call chain `A -> B -> C`, audits should preserve:
- Original user;
- Service A as first actor;
- Service B as subsequent actor;
- Token audiences and scopes used;
- Request/correlation references.

Do not overwrite the subject with a service account and lose the original user when business accountability requires it.

## 15. Replay, Token Theft, and Sender Constraints

A bearer token can be used by anyone possessing it until it expires or is revoked. Gateways/backends must reduce theft and reuse opportunities.

### 15.1. Reducing Bearer Token Risk

- TLS on every hop;
- Never log tokens or place them in URLs;
- Short TTLs and minimal scopes;
- Protect secret stores and process memory;
- Revoke tokens/sessions upon compromise;
- Restrict audiences;
- Avoid passing tokens to services that do not need them.

### 15.2. Sender-Constrained Tokens

mTLS-bound access tokens or DPoP can be used depending on ecosystem support. Binding tokens to the client/caller's key makes stolen tokens harder to reuse from another client. Resource servers must properly verify proofs and bindings; enabling the claim without checking the proof is insufficient.

### 15.3. Replay in Service-to-Service Calls

For requests with financial impact or state changes, idempotency keys, request nonces, or transaction references may be needed. Idempotency does not replace authentication, though it prevents executing the same business operation repeatedly on retries or replays.

## 16. Revocation, Freshness, and Caching

In distributed systems, token/membership/role state can change while a request is in flight.

### 16.1. JWTs and Stale Authorization

Self-contained JWTs can be verified offline by backends until `exp`. If a user is locked out or membership is revoked after token issuance, backends may continue accepting old claims unless a freshness mechanism exists.

### 16.2. Update Mechanisms

- Short access token TTLs;
- Introspection for opaque tokens or sensitive actions;
- Session/authorization versions;
- Revocation events and cache invalidation;
- Online membership/role checks;
- Token exchange with short-lived audience/scope.

### 16.3. Cache Policy

Caching token validations or authorization decisions requires keys containing principal, audience, tenant, action/resource, and relevant versions. TTLs must align with revocation SLAs. Never cache solely by user ID across all backends or tenants.

### 16.4. In-Flight Requests

If a role or session is revoked after gateway validation but before backend commit, sensitive actions must re-check state at commit time. Clearly define which requests may finish after revocation and which must abort.

## 17. Failure Modes and Degraded Operation

Gateways, identity providers, introspection endpoints, service meshes, and backends can experience outages. Fail modes must depend on the action type.

| Incident | Safe Action to Apply |
| --- | --- |
| JWKS/issuer unreachable | Use valid cached keys per policy; never trust unverified new keys |
| Introspection outage | Fail closed for sensitive actions; use cached active entries only within approved TTL |
| mTLS certificate expired | Reject workload connection; recover via PKI/rotation |
| Gateway unavailable | Fail over to gateway sharing the same trust policy; never bypass authentication |
| Backend receives no identity context | Reject request; never guess user from other headers |
| Revocation event lost | Reconciliation/version checks detect stale state |
| Policy engine outage | Fail closed for high privileges; degraded mode only where pre-approved |
| Clock skew | Handle `exp`/`nbf` with clock sync and small controlled leeway |

Do not automatically allow all requests when gateways or identity providers fail. Certain low-risk operations may use degraded modes, provided scope and auditing are explicitly defined.

## 18. Retries, Queues, and Asynchronous Delegation

A request may turn into a message or background job. By then, the original HTTP connection and token may have expired before the job runs.

### 18.1. Do Not Place Raw Bearer Tokens in Queues

Tokens can leak via brokers, dead-letter queues, message dumps, or replays. Instead, store transaction references or issue short-lived delegated job credentials with specific audiences and scopes.

### 18.2. Job Identity

Jobs must identify:
- Worker's workload identity;
- Requesting actor/user;
- Verified tenant;
- Action and resource scope;
- Purpose and expiration time;
- Authorization policies to re-check;
- Idempotency/correlation references.

### 18.3. Reauthorizing on Execution

If membership or user permissions change before the job runs, policy must specify whether the job continues, cancels, or requires fresh approval. For sensitive data exports, re-check account, tenant, resource ownership, and authorization before generating artifacts.

## 19. Threat Model for Gateways and Backends

| Threat | How It Happens | Control |
| --- | --- | --- |
| Header spoofing | Client sends fake `X-User-ID`/`X-Role` | Gateway strips headers; backend authenticates gateway and tokens |
| Wrong audience | Token for API A sent to API B | Backend validates exact `aud` |
| ID token misuse | API accepts ID token as access token | Check token type/profile and audience |
| Confused deputy | Broadly privileged gateway/service acts for caller | Delegation, actor identity, and least privilege |
| Token replay | Bearer token stolen and reused | TLS, TTL, audience, sender constraints, revocation |
| Stale authorization | Revoked role/membership still in old token/cache | Versioning, introspection, and online checks |
| Internal network trust | Rogue workload calls private backend | mTLS/workload identity and service policies |
| Tenant spoofing | Caller alters tenant header/body | Server-side tenant resolution and membership checks |
| Gateway bypass | Client hits backend directly | Network policy + backend authentication |
| Token leakage | Tokens appear in logs/tracing | Redaction, secret handling, and access controls |
| Overbroad service token | One service calls every backend | Per-service audiences/scopes |
| Replay/duplicate action | Retries execute transactions multiple times | Idempotency and transaction binding |
| Queue context loss | Job lacks actor/tenant or token expired | Authenticated job identity and reauthorization |
| JWKS confusion | Trusting arbitrary key URLs or `kid` | Pin issuer/JWKS source, validate key selection |

## 20. Gateway and Backend Pseudocode

### 20.1. Gateway

~~~text
handle_external_request(request):
    remove_untrusted_identity_headers(request)
    client_token = extract_access_token(request)

    claims = validate_access_token(
        token = client_token,
        trusted_issuer = configured_issuer,
        expected_audience = gateway_resource,
        allowed_algorithms = configured_algorithms,
        required_token_type = ACCESS_TOKEN
    )
    require claims.active
    require route_scope_policy_allows(claims, request.route)

    tenant = resolve_tenant_from_trusted_selector(request)
    require membership_is_current(claims.subject, tenant)

    downstream_token = token_exchange_if_required(
        subject_token = client_token,
        target_audience = backend_resource,
        requested_scope = minimum_backend_scope,
        actor = gateway_workload_identity
    )

    return forward_over_mtls(
        request = request,
        token = downstream_token,
        verified_context = tenant_and_correlation_context
    )
~~~

### 20.2. Backend

~~~text
handle_internal_request(request, peer_identity):
    require peer_identity in allowed_gateway_workloads

    token = extract_backend_access_token(request)
    claims = validate_access_token(
        token,
        trusted_issuer = configured_issuer,
        expected_audience = this_backend,
        allowed_algorithms = configured_algorithms
    )

    require claims.actor identifies allowed caller
    require claims.subject is valid principal
    require token_scope_allows(claims, request.action)

    tenant = resolve_and_validate_tenant_context(request, claims)
    require current_membership(claims.subject, tenant)

    resource = load_resource(request.resource_id)
    require resource.tenant_id == tenant.id
    require authorization_policy_allows(
        subject = claims.subject,
        actor = claims.actor,
        tenant = tenant,
        action = request.action,
        resource = resource
    )

    return execute_with_audit_context()
~~~

This pseudocode illustrates principles. Production systems need vetted OAuth/OIDC libraries checking token profiles, clock skew, key rotation, parsing limits, transaction boundaries, error mapping, and policy versions. Never roll custom cryptography or JWT verification code.

## 21. Testing Gateway and Backend Authentication

Test in staging with simulated issuers, gateways, backends, and workload identities. Never use production tokens or real secrets.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Valid token | Access token with valid issuer/audience/expiry | Gateway accepts if scope is valid |
| Wrong issuer | Token from untrusted IdP | Gateway rejects |
| Wrong audience | Token for API A sent to API B | Backend rejects |
| ID token | Using ID token to call API | Rejected |
| Expired token | Expired token | Rejected |
| Wrong algorithm | Token uses `alg` outside allowlist | Rejected |
| Unknown key | `kid` missing from trusted JWKS | Rejected or JWKS refreshed per policy |
| JWKS outage | Identity provider temporarily fails | Use valid cache or fail closed per policy |
| Header spoof | Client sends fake `X-User-ID`/`X-Role` | Gateway strips/overwrites; backend does not trust |
| Direct backend | Client calls internal backend directly | Network/workload authentication rejects |
| mTLS identity | Valid gateway certificate | Backend verifies exact workload |
| Untrusted workload | Certificate from non-allowlisted workload | Backend rejects |
| Token forwarding | Token with API A audience forwarded to B | B rejects |
| Token exchange | Delegated token with audience B, minimal scope | B accepts if actor/user/policy are valid |
| Actor mismatch | Actor claim mismatches workload peer | Rejected |
| Confused deputy | Service A requests permissions outside delegation | Rejected |
| Tenant spoof | Alter tenant header/body | Membership/resource checks reject |
| Stale membership | Membership revoked after token issuance | Rejected within SLA |
| Replay | Reuse consumed request/transaction | Idempotency/nonce prevents duplicate processing |
| Cache leakage | Decision for user/tenant A used for B | Cache key/version prevents reuse |
| Queue token | Message contains sensitive bearer token | Policy check; prefer credential references |
| Background job | Actor loses membership before job executes | Reauthorize or cancel per policy |
| In-flight revoke | Revocation occurs before action commit | Re-check at commit per SLA |
| Log redaction | Debug/trace enabled | No tokens, cookies, or private keys logged |
| Gateway failover | Fail over to another gateway instance | Trust policy and key config remain consistent |

### 21.1. Security Invariants

- Gateways never forward client-controlled identity headers;
- Backends authenticate the calling workload on every hop;
- Tokens carry exact issuer, audience, type, expiry, and scope;
- ID tokens are never used in place of access tokens;
- Backends check subject, actor, tenant, resource, and action;
- Token exchange does not expand permissions beyond policy;
- Direct backend access cannot bypass gateway/backend authentication;
- Stale memberships, sessions, or roles are never honored indefinitely;
- Logs and queues contain no unnecessary bearer secrets.

## 22. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Authenticating only at the gateway | Backends called directly or callers spoofed | Backend authentication and network policies |
| Backends trusting `X-User-ID` | Users impersonated by clients | Authenticated context/tokens |
| Forwarding all tokens to all services | Tokens hold overly broad audience/scope | Token exchange and dedicated audiences |
| Accepting ID tokens as API tokens | Token purpose confusion | Validate token type/profile and `aud` |
| Trusting the private network | Compromised workloads call APIs | mTLS/workload identity |
| Treating mTLS as user auth | Valid services access wrong users/resources | Delegated user tokens and authorization |
| Checking scopes only at gateway | Missing resource ownership checks | Backend object-level authorization |
| Dropping the actor chain | Audits lose track of executing services | Subject + actor context |
| Unsanitized forwarded headers | Header spoofing | Strip/overwrite at gateway |
| Tokens in logs | Credential leakage | Redaction and secret scanning |
| No token revocation handling | Old tokens/sessions remain usable | TTL/version/introspection/revocation |
| Shared service secrets | Large blast radius and poor attribution | Dedicated workload identities |
| Queues holding bearer tokens | Token exposure or replay | Job identities and token exchange |
| Failing open during IdP outages | Authentication bypass | Risk-based fail modes |

## 23. Production Checklist

1. **Trust boundaries:** Does every client/gateway/backend/service hop have an explicit trust contract?
2. **Gateway:** Are tokens validated for issuer, audience, signature, type, expiry, and scope?
3. **Backend:** Do backends authenticate calling workloads and delegated tokens?
4. **Audience:** Does each resource server have its own audience or defined trust domain?
5. **Delegation:** Are subject and actor kept distinct, with minimal scope/TTL on token exchange?
6. **mTLS:** Are gateway/backend certificates verified, mapped to service identities, and rotated?
7. **Headers:** Are client identity/tenant/forwarded headers stripped or overwritten?
8. **Authorization:** Do backends verify membership, tenant, resource ownership, and action?
9. **Direct access:** Can backends be reached via unprotected bypass paths?
10. **Token lifecycle:** Do TTLs, revocation, refresh, caching, and key rotation have SLAs?
11. **Replay:** Are sender constraints, nonces, or idempotency used where appropriate?
12. **Async:** Do queues/jobs retain actor/tenant/purpose and reauthorize on execution?
13. **Observability:** Are traces/correlations kept distinct from identity, with log redaction active?
14. **Failure modes:** Do IdP, JWKS, introspection, gateway, or policy outages avoid failing open?
15. **Tenant:** Is tenant context resolved and verified at the backend?
16. **Operations:** Is there an inventory of workloads, certificates, service scopes, and owners?
17. **Testing:** Are direct backend access, header spoofing, wrong audience, stale tokens, replay, and confused deputy tested?

## 24. Scenario Exercise

A learning platform has an API gateway that verifies JWTs from an IdP. The gateway adds `X-User-ID`, `X-Role`, and `X-Tenant-ID` headers and calls three backends over HTTP within a private network. Backends check only these headers without validating tokens or calling services. One service can forward a user's raw bearer token to any backend. JWTs have a shared audience and a 12-hour TTL. When a user's membership is deleted, the gateway caches roles for 30 minutes.

**Requirements:**

1. Identify at least **eight risks** across trust boundaries, header propagation, token audience, and authorization.
2. Design gateway-to-backend mTLS and workload identity authentication.
3. Propose token exchange or delegation tokens with separate audiences/scopes.
4. Identify the subject, actor, tenant, and resource data backends must verify.
5. Design a mechanism to strip client-sent identity headers.
6. Propose how to handle old JWTs, cached memberships, and in-flight requests upon revocation.
7. Build tests for direct backend access, header spoofing, wrong audience, actor mismatch, and confused deputy.

**Reference guide:** private networks are not identities; backends must authenticate gateways/services; never trust unprotected identity headers; dedicated audiences and token exchange bound scopes; backends verify tenants/resources; membership freshness and revocation need SLAs; never log bearer tokens.

## 25. Key Takeaways

- Gateways are valuable entry-point controls, yet do not replace authentication and authorization at backends.
- Every hop requires caller authentication, peer authentication, appropriate token audience, and metadata from trusted sources.
- Access tokens belong to resource servers; ID tokens belong to OIDC clients and must not substitute for access tokens.
- Forwarding raw bearer tokens widens blast radius; token exchange/delegation scopes audience and permissions while preserving the actor chain.
- mTLS authenticates workloads and protects channels, not user resource permissions.
- Identity headers are trustworthy only when sanitized by the gateway, transmitted over authenticated channels, and verified by the backend per trust contract.
- Backends must check principal, actor, tenant, membership, resource ownership, and action.
- JWTs/caches can retain stale rights; TTLs, versioning, introspection, invalidation, and commit-time re-checks are required.
- Queues/background jobs require workload identity, actor/tenant context, and execution-time reauthorization.
- Observability metadata is not authentication evidence; never log tokens or secrets.

Gateways and backends cooperate securely when **the gateway verifies identity and constrains requests at ingress, the backend authenticates calling services and makes its own resource permission decisions, and tokens/context propagated between them carry explicit audience, scope, actor, and tenant**. Trust boundaries must be maintained across every hop, including queues and background workers, so no compromised component can assume another's identity or privileges.
