# Designing API Authentication, Authorization, and Quotas on Alibaba Cloud

> **Chapter:** API and Workflow Orchestration
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Learning context:** Building and operating applications on Alibaba Cloud across account, permissions, VPC, ECS, OSS, database, container, serverless, and event services. Focus is on secure, scalable, observable, and cost-controlled architecture.

An online learning platform runs a **Spring Boot** application on **ACK/ECS**, web/mobile UIs, **ApsaraDB RDS** storing enrollments, **OSS** storing course materials, and partner APIs. A partner wants to call `GET /v1/courses` and `POST /v1/enrollments`; a student wants to view **their own** progress. Placing an API Gateway in front of the backend without proper permission and load-limit design still leaves three critical failure modes:

- A valid login token belonging to student A is used to call `GET /v1/students/B/progress` and view student B's data.
- A partner API key issued for reading the catalog calls enrollment-write endpoints or is used across tenant boundaries.
- An authenticated client sends 30,000 requests/second, exhausting the RDS/OSS connection pools and causing all customers to time out despite having no unauthorized access.

The solution requires **three separate decisions**:

1. **Authentication (AuthN):** *who* is calling the API and is their identity proof valid?
2. **Authorization (AuthZ):** what is the authenticated principal *permitted to do* with a route, tenant, and **specific object**?
3. **Quota/throttling:** how much *usage budget* does the principal have over time, cost, and downstream capacity? When exceeded, how does the system respond?

This lesson uses **Alibaba Cloud Cloud-native API Gateway** as the managed gateway example, combined with **RAM**, **VPC/ACK**, **Spring Security**, **RDS**, **CloudMonitor/SLS**, and application-side limits. Sample policies, QPS, quotas, and time limits are **assumed for learning**; they are not Alibaba Cloud SLAs or pricing quotes.

**Product update as of 29/11/2026:** **API Gateway (Traditional Version)** ended new purchases on **23/08/2026**, will end renewals/version upgrades on **21/03/2027**, and is scheduled for complete discontinuation on **21/09/2027** (UTC+8). Alibaba Cloud recommends migrating to **Cloud-native API Gateway**. This lesson prioritizes the new product while still distinguishing Traditional Gateway capabilities for systems undergoing migration.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish AuthN, AuthZ, rate limits, concurrency limits, periodic quotas, billing quotas, and WAF.
2. Draw the trust boundary `Client → Cloud-native API Gateway → Spring Boot → RDS/OSS`, specifying checks at the gateway vs backend.
3. Choose **Global Authentication** for B2C use cases or **Consumer Authentication + Consumer Authorization** for B2B.
4. Choose authentication mechanisms among **API key, JWT, HMAC, OIDC/OAuth 2.0, custom authorizer, mTLS** suited to client types.
5. Design JWT verification covering **signature, algorithm allowlist, issuer, audience, exp/nbf/iat, kid/JWKS, and key rotation**.
6. Distinguish **OAuth access tokens**, **OIDC ID tokens**, refresh tokens, and API keys; avoid misusing token types.
7. Combine **RBAC, ABAC, scopes, resource ownership, and tenant isolation**; apply default deny and least privilege.
8. Build a permission map by endpoint and action, determining when to return `401`, `403`, `404`, or `429`.
9. Design route-wide, per-consumer, per-tenant, per-IP, concurrent request throttling, and daily/monthly quotas; recognize per-gateway-node calculation pitfalls.
10. Distinguish **Cloud-native API Gateway QPS policies** from **AI Gateway token/credit quotas** and custom-built business API quotas.
11. Integrate Spring Boot OAuth2 Resource Server/JWT and enforce object-level permissions at the service/repository layer.
12. Design rotation/revocation, secret protection, WAF, VPC, RAM, auditing, alerting, fault injection, and runbooks.
13. Practice three gateway, quota, and tenant authorization labs and execute a non-production-impacting test matrix.

## 2. Three distinct questions: AuthN, AuthZ, and quota

| Question | Concept | Trusted inputs | Outcome |
|---|---|---|---|
| "Who is calling?" | **Authentication** | Valid JWT signature, session/OIDC, HMAC, mTLS client cert, API key | Verified principal/consumer identity |
| "What permissions?" | **API authorization** | Consumer grants, role/scope, policy, tenant ownership from trusted source | Permit/deny for route/action/object |
| "How fast/often?" | **Throttling** | Counter per route/consumer/tenant/time window | Admit or HTTP 429 when rate exceeded |
| "How much total usage left?" | **Quota** | Metered requests/credits/tokens per billing cycle | Accept or reject when allocation exhausted |
| "Can the system sustain load?" | **Capacity protection** | Concurrency, CPU, RDS connections, downstream latency | Backpressure, 429/503/circuit breaker |
| "Does request show attack signs?" | **WAF/bot/IP rules** | IP/rules/signatures/behavior | Block/challenge per policy |

A client holding a correctly signed JWT **does not mean** it can read every course. A principal granted `courses:read` **does not mean** it still has quota or the backend still has capacity. Conversely, having plenty of quota remaining **does not replace** identity authentication.

### 2.1. Distinguishing HTTP status codes

| Code | Common scenario | Notes |
|---|---|---|
| `400 Bad Request` | Missing field, invalid ID format, malformed request | Do not mechanically turn validation errors into 401 |
| `401 Unauthorized` | Missing/invalid/expired credentials | May include `WWW-Authenticate` for Bearer |
| `403 Forbidden` | Principal is known but denied route/action permission | Do not expose unnecessary object details |
| `404 Not Found` | Object does not exist; or intentionally hiding existence when unauthorized | Policy must be consistent to avoid enumeration |
| `409 Conflict` | Version/state/business conflict violation | Do not retry blindly |
| `429 Too Many Requests` | Rate/usage threshold exceeded | `Retry-After` if known, quota headers per contract |
| `503 Service Unavailable` | Backend/gateway temporarily unable to serve | Retry budget; may use `Retry-After` |
| `502/504` | Gateway/backend error response or timeout | Separate gateway/upstream monitoring |

**Do not return 403 for quota exhaustion merely because the principal has a valid identity** if the system represents traffic throttling with 429. For **periodic billing quotas**, the contract must clearly define status codes and response bodies; some services return dedicated codes when exceeding usage budgets.

## 3. Layered architecture: Gateway is a PEP, backend still enforces business rules

### 3.1. Reference diagram

```mermaid
flowchart LR
    C["Web/Mobile / Partner API"] --> DNS["DNS + HTTPS/WAF"]
    DNS --> G["Cloud-native API Gateway\nAuthN + route AuthZ + limits"]
    IDP["OIDC Provider / Identity service\nJWKS, token issuer"] -.-> G
    G --> APP["Spring Boot on ACK/ECS\nRBAC/ABAC + object ownership"]
    APP --> DB[("ApsaraDB RDS\nsource of truth")]
    APP --> OSS[("OSS/private objects")]
    G --> OBS["SLS/CloudMonitor/Tracing"]
    APP --> OBS
    APP --> CACHE[("Optional Redis/Tair\nquota/cache")]
```

- **Gateway** acts as a *policy enforcement point (PEP)* for ingress identity, consumer route permissions, throttling, and certain security policies.
- **Identity Provider (IdP)/Authorization Server** handles user authentication, login, token issuance, and JWKS/rotation. The gateway typically **verifies** tokens rather than storing user passwords itself.
- **Backend** enforces **business** checks: does this student own this progress record, which tenant does the partner belong to, can the user purchase the course? Those change frequently in RDS.
- **RAM** governs Alibaba Cloud resources; **database grants** control RDS access; **ACK RBAC** controls Kubernetes permissions; none of these three grant permissions to API end users automatically.
- **Observability** must record both gateway deny/429 and application deny/forbidden events, without logging tokens or PII.
- **TLS/VPC** limits the attack surface; if the backend exposes a direct public endpoint, callers can bypass the gateway and defeat AuthN/AuthZ/quotas.

### 3.2. Logical order on the request path

```mermaid
sequenceDiagram
    participant U as Client
    participant G as Cloud-native API Gateway
    participant I as Identity/JWKS
    participant A as Spring Boot API
    participant D as RDS
    U->>G: GET /v1/students/42/progress + Bearer
    G->>I: Resolve trusted JWKS (cached/controlled)
    I-->>G: Public key
    G->>G: Verify identity + route authorization
    G->>G: Apply rate/concurrency controls
    alt Reject
      G-->>U: 401 / 403 / 429
    else Admit
      G->>A: Forward request with trusted identity
      A->>A: Validate token/context, scope and tenant ownership
      A->>D: SELECT ... WHERE tenant_id=? AND student_id=?
      D-->>A: Authorized data only
      A-->>U: 200 (via gateway)
    end
```

The diagram illustrates **separation of responsibilities**, not a fixed execution order imposed across all gateway plugins; in practice, authentication, rate limiting, WAF, CORS, and rewrites follow the configured **plugin execution order** and policies. Ensure reject paths do not consume backend resources, and **never trust client-supplied identity headers**.

### 3.3. Threat model

| Actor/Risk | Control |
|---|---|
| Anonymous bot scanning APIs | WAF/IP rules, public endpoint quotas, syntax validation |
| Forged/wrong-`aud` token | Signature + pinned algorithm + issuer/audience validation |
| Stolen JWT/Key | TLS, short TTL, rotation/revocation, misuse monitoring |
| Partner with key attempting unauthorized write | Route/operation consumer authorization, backend scopes |
| User A accessing User B's object | Tenant/owner AuthZ **in service + SQL query** |
| Spoofed `X-User-Id` headers | Drop/overwrite inbound identity headers at trusted proxy |
| One tenant flooding the API | Per-tenant rate limit + global hard cap + concurrency |
| Per-node quota counter overrun | Distributed enforcement or conservative budget |
| Revoked user holding long-lived token | Short token TTL, authoritative checks, revocation/version policy |
| RDS overload after retries | Bulkhead, circuit breaker, bounded retries, quotas |
| Gateway outage with public backend | Private backend, bypass-denying network policy |

## 4. Choosing the right Alibaba Cloud product for the 2026 lifecycle

### 4.1. Traditional API Gateway is on a retirement roadmap

Per the official **23/07/2026** announcement:

| Milestone (UTC+8) | Change | Action |
|---|---|---|
| **23/08/2026** | End of new purchases for Traditional API Gateway | Do not choose for new projects |
| **21/03/2027** | End of renewals and version upgrades | Complete canary/migration testing early |
| **21/09/2027** | Complete termination of Traditional service | Cut over domains/traffic, verify permissions and quotas |

Source: [Alibaba Cloud API Gateway Traditional — Product introduction/retirement](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway).

**Migrating is not just renaming the service:** in Traditional, an **API Group** roughly corresponds to a Cloud-native **API**, while a Traditional **API** corresponds to an **Operation** in the Cloud-native REST API model. AppKey/AppSecret and AppCode/HMAC/rules may require mapping, regeneration, or policy recreation.

Sources: [Migrate Traditional → Cloud-native (manual)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway), [Migration tool overview](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-to-cloud-native-api-gateway-tool-migration).

### 4.2. Cloud-native API Gateway and AI Gateway serve different purposes

| Product | Focus | Relevance to this lesson |
|---|---|---|
| **Cloud-native API Gateway** | Ingress/API lifecycle, route/operation, ACK/Nacos service discovery, authentication, throttling, WAF, mTLS | **Primary choice** for business/partner REST APIs |
| **AI Gateway** | Model/Agent/MCP APIs, consumer auth, token/credits, LLM FinOps, model-related policies | When APIs invoke models and quotas bill by tokens/credits |
| **API Gateway Traditional** | Legacy App/AppCode/SDK authorizer/throttling | Existing systems and migration only |
| **ALB/Ingress** | L7 load balancing/routing | Does not natively replace full consumer AuthZ/quota catalogs |
| **WAF 3.0** | Web/API/bot attack mitigation | Complements Gateway, **does not** replace user business permissions |
| **RAM/STS** | Permissions on **Alibaba Cloud management** APIs | Does not replace public customer API authz |
| **MSE cloud-native gateway** | Microservices gateway/plugin line with separate docs | Similar concepts, but console/parameters may differ from APIG Cloud-native |

Do not copy **Traditional/AppKey** or **AI Gateway quotas** documentation and paste it into the **Cloud-native API Gateway** console without verifying the exact Edition and API type. Alibaba Cloud has several similarly named gateways, but their **resource hierarchies and policies** are not always identical.

Sources: [Cloud-native API Gateway overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/what-is-cloud-native-api-gateway), [Product comparison](https://www.alibabacloud.com/help/en/api-gateway/product-overview/).

## 5. Authentication: choosing mechanisms by client type and risk

| Mechanism | Proof of identity | When to use | Key limitations |
|---|---|---|---|
| **API key** | Random secret sent with request | Simple, low-risk partner machine-to-machine | Bearer secret—anyone who leaks it can use it; conveys no end-user identity |
| **HMAC / AK-SK signature** | Request signed using shared secret | B2B needing request tamper detection | Canonicalization, replay protection, and key rotation are complex |
| **JWT Bearer access token** | Signed JWT from trusted issuer | Web/mobile/resource APIs, service-to-service | Must validate claims; token leakage/revocation |
| **OAuth 2.0** | Authorization code/client credentials → access token | Delegated access, machine-to-machine | Scope/audience/token-type policy |
| **OpenID Connect (OIDC)** | User login via IdP, ID token/session | B2C SSO, browser apps | ID token does not automatically equal an API access token |
| **mTLS** | Client cert + mutual TLS authentication | High-assurance B2B/service-to-service | PKI, cert rotation, CRL/identity mapping |
| **Custom authorization service** | Gateway calls external decision endpoint | Opaque tokens/proprietary auth/policy | Latency, availability, fail-open/closed semantics |

### 5.1. An API key may suffice, but it is not a user-login solution

An API key only identifies the **app/consumer**; it does not prove the end user behind the client is authorized to take course X. Never embed static secrets in browser JavaScript or public mobile binaries, and avoid query strings unless specifically reviewed (easily leaked in logs/browser history/referrers). Prefer HTTPS headers, rotation, per-partner keys, scopes, and per-consumer quotas.

2026 Cloud-native Gateway documentation supports **API key, JWT, and HMAC** for consumer authentication on REST APIs; create consumers and **grant routes/APIs** individually. Sources: [Manage consumers](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/creating-a-consumer), [Authentication policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy).

### 5.2. What does HMAC accomplish?

HMAC signs a **canonical request** containing method/path/query/headers/body digest/timestamp per a defined protocol. The gateway recomputes the signature with the consumer's secret; if contents are altered after signing, the signature mismatches.

However:
- **HMAC does not automatically prevent replay** if a valid signed request can be resent intact; you need a timestamp window and nonce/requestId/idempotency.
- Client and server canonicalization must agree on Unicode, URL encoding, header casing, body hashing, and query ordering.
- The secret is **never** sent over the network, only the signature + public key ID; secrets must live in a secret manager.
- If the API Gateway HMAC plugin has its own format/signing policy, use the **official SDK/docs**, not homegrown pseudocode.

### 5.3. mTLS strengthens device/service binding, not business AuthZ

mTLS verifies the client certificate, making it well suited for trusted partner systems. However, a certificate issued to "partner-A" does not mean partner-A can POST to every tenant. You still must map certificate identity → principal, assign roles/scopes/route grants, and enforce quotas and object-level policies. Verify cert renewal, trust anchors, revoked certs, SNI/hostnames, and backend mTLS if choosing end-to-end.

## 6. JWT: validating both signatures and usage context

A JWT typically has three parts `header.payload.signature` (Base64url encoded); claims are **not encrypted** in a standard JWT/JWS, so clients can read the payload. **Never place passwords, OTPs, card data, or sensitive PII inside a JWT** merely because it is signed.

### 6.1. Conceptual claims example

```json
{
  "iss": "https://idp.example.invalid/",
  "sub": "student-1001",
  "aud": "lms-course-api",
  "iat": 1795924800,
  "nbf": 1795924800,
  "exp": 1795925700,
  "jti": "token-0029",
  "scope": "courses.read progress.read",
  "tenant_id": "t-13",
  "roles": ["STUDENT"]
}
```

This is an **illustrative payload, not a signed token, and it grants no real permissions**. The `iat/nbf/exp` numbers merely illustrate Unix timestamps; production must issue tokens with accurate current timestamps. APIs/backends must never trust claims until the signature and validator succeed.

### 6.2. Minimum verifier checklist

1. Parse tokens with size/depth bounds; reject malformed tokens.
2. Accept only algorithms on a **configured allowlist** (e.g., RS256/ES256); strictly reject `alg=none` or algorithm confusion.
3. Fetch public keys from a **configured trusted issuer JWKS**, never from an untrusted URL inside token claims/headers.
4. Verify `kid` matches a real key with the right issuer/algorithm/key usage; do not accept arbitrary external keys.
5. Verify the JWS signature properly, not just base64 decoding.
6. Verify `iss` matches the **exact trusted issuer string** and `aud` contains the expected resource/API identifier; prevent tokens issued for other APIs from being accepted.
7. Verify `exp`, `nbf`, and `iat` with a **small, policy-defined** clock skew; reject expired or invalid "future" tokens.
8. Verify token type/use, scopes, and subject/tenant; do not conflate OIDC ID tokens with access tokens.
9. Verify principal/tenant active business status when needed (revocation, suspended user, security policy version).
10. Reject on JWKS/issuer config failures rather than failing open; plan key caching and rotation.
11. If a proxy forwards identity, strip client-supplied identity headers and accept info only from the trusted gateway.
12. For data permissions, read authorization state from an authoritative source (RDS/entitlements), not just a role snapshot in a long-lived JWT.

### 6.3. B2C Global Authentication and JWT

Cloud-native API Gateway can configure **Global Authentication**: JWT, OIDC, or custom authentication services. In 06/2026 docs, JWT configuration references JWKS/issuer/subject per method; **do not assume a gateway ingress JWT policy automatically checks every business `aud`/`roles` requirement** unless configured and tested. Backend resource servers should independently verify audience/scope/ownership per the risk model.

Sources: [Global authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/global-authentication-1/), [JWT authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-jwt-authentication).

### 6.4. JWT revocation is a practical problem

A stateless JWT issued with a 24-hour `exp` remains accepted after a user is locked out until expiry, unless you maintain a denylist/token version/revocation state. Choose:

- Short-lived access tokens (e.g., 15 minutes in lab) + secure refresh token rotation.
- Session/consent revocation at the IdP and application entitlement checks for sensitive operations.
- Security-event cache invalidation or principal `tokenVersion`/`rolesVersion` when required.
- Key rotation by issuer `kid` with overlapping JWKS during transitions.
- Emergency revocation of a compromised key invalidating all tokens signed by that key.

Do not treat "password changed" as a guarantee that all old JWTs stop working unless resource APIs enforce the corresponding revocation policy.

## 7. OAuth 2.0 and OIDC: which token serves which purpose?

### 7.1. Distinguishing token types

| Artifact | Used for | Should NOT be used for |
|---|---|---|
| **Authorization code** | Browser callback exchanged for tokens at token endpoint | Calling business APIs directly |
| **Access token** | Calling resource servers/APIs per audience/scope | Concluding a browser logged in without proper identity validation |
| **ID token (OIDC)** | Proving identity/login to the **OIDC client** per client ID audience | Replacing access tokens for arbitrary REST APIs |
| **Refresh token** | Obtaining new access tokens per client/session policy | Sending to resource APIs; never log or embed in public scripts |
| **API key** | Identifying consumer/partner application | Proving end-user identity or object ownership |
| **RAM STS token** | Calling Alibaba Cloud APIs per RAM actions/resources | Authorizing students in custom business APIs |

**OAuth 2.0** is an authorization framework; **OIDC** adds user authentication/ID tokens. For browser/mobile apps, prefer **Authorization Code + PKCE** per modern recommendations, with `state`/`nonce` and a redirect URI allowlist; avoid implicit/password grants as defaults. For machine-to-machine, **Client Credentials** fits when no end user is involved.

### 7.2. OIDC browser login sequence

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Cloud-native API Gateway
    participant I as OIDC IdP
    participant A as Spring Boot
    B->>G: GET protected route
    G-->>B: Redirect to authorization endpoint
    B->>I: Login + consent (state, PKCE/nonce)
    I-->>B: Redirect callback code
    B->>G: Callback with code
    G->>I: Token exchange (secure channel)
    I-->>G: ID/access token per protocol
    G-->>B: Secure session cookie / login result
    B->>G: GET protected resource + session
    G->>G: Verify identity/session
    G->>A: Forward trusted request
    A->>A: Authorize tenant + object
    A-->>B: Response via gateway
```

The gateway supports OIDC flows with IdP/callbacks/session cookies per documentation; you must configure **cookie Domain/Secure/HttpOnly/SameSite**, CSRF protection, and redirect host allowlists for real browser apps. In the Cloud-native OIDC guide, the callback path is documented as `/oauth2/callback`; do not hardcode paths outside product-specific documentation.

Source: [Cloud-native API Gateway OIDC (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-oidc-authentication).

### 7.3. B2B machine-to-machine

Partner internal services calling APIs can use:
- API key/HMAC with consumer grants when simple integration is sufficient.
- OAuth2 client-credentials access token with `aud=lms-partner-api` and scopes `courses.read` and `enrollments.create`.
- mTLS to verify workload identity at the network hop.

**Never map `sub=partner-app` to a student user**; application identity differs from end-user identity. If a partner acts on behalf of a student, you need a user delegation/on-behalf-of contract and full auditing.

## 8. Consumer Authentication and Consumer Authorization on Cloud-native API Gateway

### 8.1. B2B is not just flipping one Authentication switch

Per 2026 Cloud-native docs:

1. Create a **Consumer** with an API key/JWT/HMAC authentication method.
2. On the appropriate API/route, **enable the Consumer Authentication policy**.
3. Under **Consumer Authorization**, grant the consumer access to the required APIs/routes/operations.
4. Publish/republish policies per API type/version when prompted by the console; verify runtime behavior on each instance.
5. Run **positive and negative test cases** for each consumer.

**Important:** enabling Consumer Authentication without **granting authorization** leaves the API **deny by default**; in API/route management docs, some configuration changes require republishing to take effect. Never "fix an incident" by disabling auth so every partner can get through.

### 8.2. B2B permission matrix

| Consumer | `GET /v1/courses` | `POST /v1/enrollments` | `GET /v1/admin/reports` |
|---|---|---|---|
| `partner-readonly` | Allow | Deny | Deny |
| `partner-enrollment` | Allow | Allow, tenant scoped | Deny |
| `partner-analytics` | Deny | Deny | Allow per scope contract |
| Anonymous | Deny (except published public routes) | Deny | Deny |

A partner granted `POST /v1/enrollments` must still have **tenantId, productId, replay/idempotency, and credit/payment rules** checked at the backend. **Gateway route-level authorization does not know about individual business objects.**

### 8.3. Global Authentication B2C vs Consumer Auth B2B

| Criterion | Global Authentication | Consumer Authentication |
|---|---|---|
| Persona | Logged-in B2C end users/SSO | Partners, applications, tenant API consumers |
| Scope | Instance/domain/path with blacklist/whitelist exemptions | API/route/operation + consumer grants |
| JWT config | Trusted issuer/JWKS and global policy | Consumer identity, key/JWKS + grants |
| Grant setup | Paths require/bypass auth per policy | **Must assign Consumer Authorization separately** |
| Backend AuthZ still needed? | **Yes**: user scope/resource ownership | **Yes**: tenant/object/action |
| Risk | Inverted whitelist/blacklist exposing private paths | Auth enabled without grants → deny all |

In Global Authentication, **Whitelist Mode** per docs is *a list of paths that **bypass** auth*, while paths outside the list require auth; **Blacklist Mode** is paths that **require** auth, while others may bypass. The word "whitelist" is easily misread in reverse: write tests for both public and private routes before rollout.

Sources: [Consumer Authentication & Authorization (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication), [Consumer Authorization (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/authorized-consumer), [Manage consumers](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/creating-a-consumer).

### 8.4. Authorization scope

Cloud-native API Gateway manages permissions by **REST Operation**, **HTTP Route**, or **API** depending on API type. Grant least privilege; avoid granting an entire API when only one GET operation is needed. Scope environments/instances correctly so staging credentials cannot work in production. Maintain a change log of grants, revocations, and route/version publications.

## 9. Backend authorization: RBAC, ABAC, scopes, and object-level checks

### 9.1. RBAC is only the first layer

**RBAC (Role-Based Access Control)** assigns permissions by role:

- `STUDENT`: `courses:read`, `progress:read_self`.
- `INSTRUCTOR`: `courses:manage_owned`, `students:read_enrolled`.
- `TENANT_ADMIN`: `users:manage_tenant`, `reports:read_tenant`.
- `PLATFORM_ADMIN`: select system-wide actions with audit and special approval.
- `PARTNER_READONLY`: `courses:read_public`.

Problem: user A and user B both hold `STUDENT`, yet user A **must not view B's progress**. Checking only roles leads to **Broken Object Level Authorization (BOLA/IDOR)**.

### 9.2. ABAC, ReBAC, and resource ownership

**ABAC (Attribute-Based Access Control)** evaluates decisions using subject, object, action, and context:

```text
authorize(subject, action, resource, environment) -> PERMIT | DENY

Example:
  subject.tenantId = resource.tenantId
  AND action = "progress:read"
  AND (
    subject.studentId = resource.studentId
    OR subject has "progress:read_any_tenant" with approved role
  )
  AND subject.status = ACTIVE
  AND resource.visibility = ALLOWED
```

**ReBAC (Relationship-Based Access Control)** models relationships, e.g., an instructor may view data only for students currently enrolled in their class. Relationship checks may require querying an authoritative database or policy engine.

Key rules: **default deny**, enforce authorization on **every object**, not just list endpoints. If an API supports batch IDs, authorize **each record individually** rather than checking the role once and returning all rows.

### 9.3. Data queries must be tenant-scoped

Dangerous approach:

```sql
-- Wrong: filtering only by client-supplied ID.
SELECT student_id, completed_lessons
FROM course_progress
WHERE student_id = ?;
```

Safer approach (paired with authorization checks):

```sql
SELECT student_id, course_id, completed_lessons
FROM course_progress
WHERE tenant_id = ?
  AND student_id = ?
  AND course_id = ?;
```

Obtain `tenant_id` from a **trusted authenticated principal/entitlement context**, not a client-supplied `X-Tenant-Id`. Filtering by tenant alone is insufficient if student A could read student B within the same tenant; also enforce **ownership/membership policies**.

### 9.4. API privilege matrix with actions and objects

| Route | Required scope | Object condition | Audit trail |
|---|---|---|---|
| `GET /v1/courses` | `courses.read` or public policy | Public courses only, tenant filtered | Anonymous/consumer |
| `GET /v1/students/{id}/progress` | `progress.read` | `studentId == principal` or instructor relation | Actor, student, outcome |
| `POST /v1/enrollments` | `enrollments.create` | Tenant match, anti-replay, eligibility, billing | Idempotency key, actor |
| `GET /v1/tenants/{id}/reports` | `reports.read` | Authorized tenant, data sensitivity | Filters/export/action |
| `DELETE /v1/courses/{id}` | `courses.delete` | Owner/admin in tenant, approval | Change and reason |
| `GET /health` | Public only when safe | Never expose secrets/internal topology | Health status |
| `POST /admin/quotas` | Internal admin permission | Change approval and owner | Before/after quota |

**Never accept an `admin` role claim from an arbitrary tenant-issued JWT** as a platform admin. Role values must be interpreted against **trusted issuer + audience + tenant + resource server**.

## 10. Separating permissions: RAM, gateway consumers, JWT scopes, and RDS

A project has at least four independent identity planes:

| Identity | Issued where? | What can it do? |
|---|---|---|
| **DevOps RAM role** | Alibaba Cloud RAM policies | Create/edit Cloud-native Gateway, WAF, SLS, ACK resources |
| **Gateway Consumer "partner-a"** | Gateway Consumers + Authorizations | Call granted APIs/operations |
| **End-user/OIDC subject** | IdP/OAuth authorization server | Holds identity + scopes/claims |
| **RDS app account** | Database GRANT/role | `SELECT/INSERT/UPDATE` on specific tables/schemas |
| **ACK ServiceAccount/K8s RBAC** | ACK | Access Kubernetes resources; RRSA can assume RAM role per setup |
| **OSS RAM role/STS** | RAM/OSS bucket policy | Read/write objects in specific buckets/prefixes |

**There is no rule saying "RAM FullAccess ⇒ API consumer can call every route"**. A RAM administrator can *configure* the gateway; that is entirely separate from a client holding a valid token/authorization or permission to read RDS rows.

### 10.1. Operational least privilege

- Gateway owners manage policies; security reviews AuthN/AuthZ changes; DevOps deploys routes; business owners approve partner scopes.
- CI/CD accounts only hold deploy permissions for that environment's resources/instances; never grant Cloud-wide wildcards.
- Spring Boot connects to RDS via a least-privilege DB role; never use root.
- SLS logs and tracing have separate IAM controls restricting export/unmasking.
- Workload credentials should use RAM roles/STS (for Alibaba Cloud APIs); database/JWT keys are managed via KMS/Secrets Manager.

### 10.2. Token identity does not grant cloud resource permissions

User B holding a `course.read` JWT cannot upload directly to OSS using that token. The backend must verify authorization and then use the **service's RAM role** to access OSS under policy, or issue a short-lived STS/signed URL scoped to the exact object prefix and expiration.

## 11. API keys, HMAC, and key lifecycles

### 11.1. Consumer API keys

Partners receive a **random high-entropy API key**; the gateway accepts it only over HTTPS. Each partner/environment gets its own secret; attach quotas and authorizations to the **consumer identity**, never a single global key shared across customers.

Cloud-native docs provide the key-auth plugin and consumer keys, allowing **key references** in plugins instead of plaintext; key reference requires official plugin ≥2.1.10 and custom plugin ≥2.1.11 per **07/2026** docs, and consumer key references support API key authentication. Sources: [Reference keys](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/reference-key), [key-auth plugin](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-auth-plug-ins).

**API keys in URL query strings** easily leak into logs/proxies/caches/referrers, so new apps should use gateway/SDK-supported credential headers. Never embed permanent API keys in SPAs or mobile apps where they can be reverse engineered.

### 11.2. Zero-downtime rotation procedure

1. Inventory consumer ID, owner, routes, expiration, and last-used time.
2. Generate a new key for the consumer or corresponding credential, **without logging the secret**.
3. Allow old+new keys during a transition window **if supported by policy/edition**; otherwise plan a cutover.
4. Deliver the new key via a secret manager/out-of-band secure channel.
5. Canary requests with the new key, verifying AuthN/AuthZ/quotas.
6. Monitor request ratio using the old key; set a cutoff deadline.
7. Revoke the old key and verify `401/403` responses when using it.
8. Audit the event, and execute emergency revocation immediately upon leak rather than waiting for scheduled rotation.

If a key leaks, **lowering throttling does not substitute for revocation**. An attacker can still exfiltrate data within the permitted rate.

### 11.3. Separate HMAC anti-replay from business idempotency

A valid signed `POST /enrollments` request can be replayed verbatim within the timestamp acceptance window. The gateway signature only proves integrity and possession of the secret; the business app also needs:

- A nonce or request ID cache/durable table with a TTL covering the replay window.
- A timestamp freshness policy (e.g., a few minutes, defined by contract).
- Business `Idempotency-Key` so an enrollment/payment is never recorded twice.
- Signature coverage across method/path/query/selected headers/body so the body cannot be altered while keeping the signature valid.
- Exact alignment with the **gateway product's HMAC scheme**: canonical formats and headers differ between Traditional/AppKey and Cloud-native/HMAC.

**Do not invent custom HMAC algorithms when official SDKs are available.**

## 12. OAuth/OIDC token lifecycle, sessions, and revocation incidents

### 12.1. TTL and refresh

An illustrative learning configuration:

- Access token TTL = 15 minutes.
- Refresh token rotation + reuse detection per IdP policy.
- Absolute session lifetime = a few hours or one day depending on risk.
- Sign-in auditing + logout/session revocation.
- Step-up authentication/MFA for admin actions or sensitive exports.

These values are **not Alibaba Cloud defaults**. When using gateway OIDC cookie sessions, enforce CSRF protection for browser state-changing operations, `Secure/HttpOnly/SameSite` cookies, and proper domain scoping.

### 12.2. JWKS rotation

```mermaid
sequenceDiagram
    participant IDP as Trusted issuer
    participant G as Gateway / Resource Server
    participant C as Client
    IDP->>IDP: Generate key K2, keep K1 overlap
    IDP->>G: Publish JWKS K1 + K2
    G->>G: Refresh trusted JWKS/cache
    IDP->>C: Issue short-lived JWT kid=K2
    C->>G: Bearer JWT kid=K2
    G->>G: Verify with K2, iss/aud/exp
    G-->>C: Valid API result
    IDP->>IDP: Retire K1 after max token TTL + skew
```

Never fetch an arbitrary JWKS URL supplied by a caller in a `jku` header: that invites SSRF and key substitution. Fetch only from the **trust-configured issuer**; validate TLS and cache with bounds. If K1 is compromised, immediate revocation invalidates existing JWTs signed by K1, requiring incident communication and a reauthentication plan.

### 12.3. Logout does not immediately invalidate JWTs

With browser OIDC, logout may clear the gateway cookie while issued API access tokens remain valid elsewhere until `exp`. Use revocation policies, denylists, introspection, or token versions for high-risk use cases. Payment/admin operations may need to re-query authoritative entitlements even when the token signature is valid.

## 13. Rate limiting vs periodic quotas vs concurrency

| Limit type | Budget | Example | Typically enforced where |
|---|---|---|---|
| **Route QPS/RPS** | Requests/second per route | `GET /courses` 600 QPS gateway-wide | Gateway traffic control |
| **Per-consumer QPS** | Requests/second per identity | Partner A 20 QPS, B 100 QPS | Consumer-aware plugin/counter |
| **Per-user/per-tenant QPS** | Requests/second per verified user/tenant | Tenant t-13 50 QPS | Trusted identity → limiter |
| **IP-based limit** | Requests/second per source IP | Anonymous search 10 QPS/IP | WAF/gateway (with trusted proxy IP) |
| **Concurrency** | Simultaneous in-flight requests | Max 80 report queries | Gateway concurrency + backend bulkhead |
| **Daily/monthly quota** | Total requests/credits per billing period | Partner A 100,000 requests/month | Durable quota service/dedicated AI gateway features |
| **Spend/cost quota** | USD/credits or tokens | AI model calls 5M tokens/month | **AI Gateway FinOps**, application metering |
| **Downstream safety cap** | DB pool, OSS TPS, CPU | RDS handles max 150 writes/s | App queue/bulkhead/admission control |

**Throttling protects instantaneous velocity; quotas protect total periodic consumption; concurrency protects active in-flight operations.** A customer with a 10M requests/month quota can still send 500,000 requests in 1 second, taking down the system if QPS and concurrency limits are missing.

### 13.1. Comparing two request patterns

- Client A sends 100 requests evenly over 1 minute.
- Client B sends 100 requests in 50 milliseconds, then idles for 59.95 seconds.

Both average **100 requests/minute**, yet B creates a massive burst. Identical minute-level quotas do not shield the backend from B; you need token buckets/leaky buckets/concurrency controls.

### 13.2. Traffic plane vs billing plane

Should a `401` request deduct quota? Should a `500` request refund? Should a bulk `POST /batch` processing 1,000 objects count as 1 request or 1,000 units? There is no automatic answer: you need a **metering contract**.

Precise recommendations:

- Rate-limit requests before they reach the backend, optionally counting invalid/bot traffic against IP limits.
- Meter billing quotas by **accepted business operations** or **cost units** per product contract.
- For cost-heavy/reporting/AI endpoints, counting requests alone is insufficient; limit scanned bytes, rows, tokens, or compute credits.
- Idempotent retries must not be double-billed when the contract guarantees exactly-once billing.

## 14. Cloud-native API Gateway traffic throttling: QPS, concurrency, circuit breaking

June **2026** Cloud-native API Gateway documentation describes route policies including:

1. **Traffic Control:** caps overall QPS; when exceeded, returns `429` by default or a configured fallback response/redirect.
2. **Concurrency Control:** caps **concurrently executing requests**; rejects new requests when the threshold is reached.
3. **Circuit Breaking:** detects slow-call ratio or exception ratio within a statistical window, temporarily rejects, and probes recovery to protect the backend.

When configuring **Return Specific Content**, the default HTTP status for all three policies is **429** (customizable). Redirects are also available for some web use cases, though **never redirect payment POSTs to another URL** as a protection mechanism.

Source: [Configure throttling policies](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy).

### 14.1. The per-node threshold trap

Per the same documentation, gateway-level throttling thresholds are divided across nodes as:

```text
perNodeThreshold = ceil(gatewayLevelQps / numberOfNodes)

Example:
gatewayLevelQps = 1001
numberOfNodes = 2

perNodeThreshold = ceil(1001/2) = 501
Two nodes can accept 501 + 501 = 1002 in a window.
```

This is the **documented threshold allocation mechanism**, **not a strict global exact cap**. Due to rounding, autoscaling, rolling windows, and local counters, actual accepted requests at window boundaries can differ from expectations. When SLAs/contracts require a **hard aggregate limit** across multiple nodes/regions, consider a distributed limiter (Redis/Tair/atomic store) or synchronized quota service with an explicit failure mode.

### 14.2. Concurrency guards are not rate limits

If an average backend request takes 200 ms and the system receives 300 QPS, expected in-flight concurrency is roughly:

```text
L = λ × W  (Little's Law under steady state)
  = 300 requests/s × 0.2 s
  ≈ 60 concurrent requests
```

When p95 rises to 2 seconds due to a slow RDS, in-flight requests surge dramatically even if incoming QPS stays constant. Thus **QPS thresholds and concurrency thresholds complement each other**. Do not treat 60 as a capacity guarantee: verify peak bursts, p95/p99, queues, retries, and pool overhead.

### 14.3. Circuit breakers do not replace quotas

A circuit breaker trips when upstream is **unhealthy**, whereas a quota rejects a specific client even when upstream is healthy. When open, the gateway may return 429/503/fallback per policy; do not label all 429s as abuse when they originate from concurrency or circuit-breaker rules. Build dashboards split by **throttle_reason**, gateway/upstream source, route, and consumer.

## 15. Per-consumer limits via key-rate-limit and header spoofing risks

Cloud-native API Gateway includes the **key-rate-limit** plugin matching a key from an HTTP **header** or **URL parameter**, enforcing `query_per_second/minute/hour/day` per key.

Documented plugin syntax example:

```yaml
limit_by_header: x-ca-key
limit_keys:
  - key: partner-a-key-identifier
    query_per_second: 20
  - key: partner-b-key-identifier
    query_per_hour: 1000
```

**Use fake example identifiers only**; never place actual secrets in policies or logs. In production, verify whether the plugin reads `x-ca-key` from the raw client credential or a trusted normalized identity, and establish a matching security contract. If the limiter keys on a **client-chosen header**, attackers can rotate headers to bypass quotas. The gateway/authentication layer must bind requests to an authenticated consumer or overwrite the header with a trusted identity before the limiter runs.

Source: [Key-rate-limit plugin (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin).

### 15.1. Plugin-specific limits do not guarantee distributed consistency

A `query_per_day=1000` rule in a local/plugin counter cannot be assumed to enforce **1,000 requests/day globally across all nodes**. Verify **counter scope, eviction, windows, failover, and enforcement accuracy** for the specific plugin and version. Cloud-native docs provide `cluster-key-rate-limit` backed by Redis to coordinate across Higress instances; check dependencies/Redis topology and auth before relying on it for hard budgets.

### 15.2. Illustrative per-consumer business tiers

| Tier | QPS/consumer | Burst tokens | Concurrency | Monthly business requests |
|---|---:|---:|---:|---:|
| Free trial | 5 | 10 | 2 | 2,000 |
| Standard partner | 50 | 100 | 20 | 150,000 |
| Enterprise | 200 | 500 | 80 | 2,000,000 |

**These figures are proposed design targets, not API Gateway defaults.** Combine gateway route QPS + per-consumer QPS plugins with a **quota service** for monthly requests. Backend RDS/OSS still need independent guardrails.

## 16. Metering periodic business API quotas: never treat a volatile counter as a billing contract

### 16.1. Data model

A typical API quota requires:

- Verified `consumer_id`.
- `plan_id` (trial/standard/enterprise).
- `metric` (accepted requests, successful operations, created enrollments, bytes, report credits).
- `period_id` (e.g., `2026-11` in the contracted timezone).
- `limit`, `used`, `reserved`, and `updated_at`.
- `request_id/idempotency_key` to prevent double charging.
- `policy_version`/`effective_at` for mid-cycle plan changes.

```mermaid
flowchart TD
    REQ["Verified consumer + requestId"] --> AUTH{"AuthN + AuthZ passed?"}
    AUTH -->|"No"| DENY["401/403 - no business quota charge"]
    AUTH -->|"Yes"| RATE{"QPS/concurrency allowed?"}
    RATE -->|"No"| TOO["429 with retry guidance"]
    RATE -->|"Yes"| Q{"Quota reserve atomically?"}
    Q -->|"No"| EX["Quota exhausted response"]
    Q -->|"Yes"| APP["Execute business operation\nidempotently"]
    APP --> RESULT{"Success/Failure/Unknown"}
    RESULT -->|"Success"| COMMIT["Commit metering record + result"]
    RESULT -->|"Failure"| REFUND["Apply contract refund/release policy"]
    RESULT -->|"Unknown"| REC["Reconcile with requestId\nno double debit"]
```

This diagram is a **reference design**, not a built-in Cloud-native Gateway feature for arbitrary business requests. Rate limiting belongs at the gateway, whereas billing quotas often require a **durable metering service** and database transactions.

### 16.2. Atomicity across Pods

If two Pods both read `used=999` against limit=1000, see "1 remaining," and increment `used`, both could be admitted ⇒ over quota.

Mitigations:

- Atomic DB conditional updates/row locks paired with a unique per-requestId row inside a transaction.
- Redis/Tair atomic Lua/INCR with TTL for fast paths, **never as the sole source of truth for billing ledgers** where failover/eviction could lose counts.
- Distributed ledger/quota service managing reservation/capture/refund.
- Explicit tolerance bounds if choosing eventual consistency over hard caps (e.g., slight overage during node partitions).
- Period resets aligned to contracted timezones, DST, and cycle boundaries rather than each Pod's local clock.

### 16.3. MySQL pseudo-SQL for conditional quota reservation

```sql
-- Conceptual SQL; must be paired with an idempotency table + transaction.
UPDATE api_quota_usage
SET reserved = reserved + 1
WHERE consumer_id = ?
  AND period_id = ?
  AND metric = 'accepted_request'
  AND used + reserved < quota_limit;

-- Check rows_affected = 1 before starting business side effects.
-- Do not run standalone outside an idempotent/deduped transaction.
```

**Note:** updating a single row is atomic in a transactional DB, but if `requestId` is retried without a unique reservation row, it can still reserve twice. Billing contracts must define 4xx/5xx/refund rules and unknown-outcome handling.

## 17. AI Gateway consumer quotas vs Cloud-native REST API quotas

Alibaba Cloud **AI Gateway** offers FinOps consumer quotas in **Tokens** or **Credits**, capped per **day/week/month or custom days**. Documentation updated **20/10/2026** requires:

- Engine **≥2.1.21**.
- Not **Serverless (Legacy)**.
- Consumer already created.
- SLS enabled to view usage statistics.
- Consumer/token/credit quotas and rule conflicts governed by specific scopes/configs.

In the docs, **quotas** govern **total tokens/credits per cycle**, while **throttling** governs instantaneous QPS/concurrency. **This is an AI Gateway FinOps feature**; do not expect the same quota UI by default on Cloud-native API Gateway REST APIs.

Sources: [Manage consumer quotas — AI Gateway (10/2026)](https://www.alibabacloud.com/help/en/api-gateway/consumer-quotas-management), [AI Gateway throttling](https://www.alibabacloud.com/help/en/api-gateway/ai-gateway/user-guide/current-limiting).

### 17.1. When are token/credit quotas useful?

A Spring AI chat API incurs widely varying LLM costs depending on model and input/output tokens:

- Client A makes 10 requests × 100 tokens.
- Client B makes 10 requests × 100,000 tokens.

**Same request count, vastly different cost.** Model APIs need token/credit budgets and concurrency caps, whereas CRUD business APIs fit quotas on `enrollments.create`/`reports.run` or requests. Do not log sensitive LLM payloads into quota counters, and do not assume token metadata exists on arbitrary custom endpoints.

## 18. Rate-limiting algorithms: choosing by burst and precision

### 18.1. Fixed window

Counter over a fixed 1-second window:

```text
key = rate:consumerA:2026-11-29T05:00:01Z
count += 1
deny if count > limit
```

Simple and cheap, but vulnerable to **boundary bursts**: 100 requests at the end of second 1 plus 100 at the start of second 2 are both admitted within milliseconds.

### 18.2. Sliding window

Counts events/requests over the **last 60 seconds** rather than a calendar minute. More accurate for rolling intervals, at the cost of extra memory/CPU or approximation error, impacting high-cardinality Redis usage. If storing per-user sliding logs, bound data structures with TTLs and caps.

### 18.3. Token bucket

```text
bucket capacity B
refill rate r tokens/second

on request at time now:
   tokens = min(B, tokens + r * (now-lastRefill))
   if tokens >= cost:
       tokens -= cost
       allow
   else:
       deny or queue with bounded deadline
   lastRefill = now
```

Permits bursts up to `B` while capping average refill at ≤`r`. For instance, a 10 tokens/s plan with a 20-token bucket allows a 20-request burst when full. When requests have uneven costs (a 10 GiB report scan vs a cheap GET), each request can consume weighted tokens per cost policy.

### 18.4. Leaky bucket and concurrency semaphore

- **Leaky bucket:** drains at a steady rate with a bounded queue; smooths traffic at the expense of added latency.
- **Concurrency semaphore:** permits at most N in-flight operations, releasing on completion/timeout. Forgetting to release can deadlock the queue.
- **Distributed token bucket:** atomic clock/counter on Redis/Tair or consistency-backed gateway plugins; avoids per-Pod buckets multiplying total quota by Pod count.
- **Local limiter:** low latency and easy to run, but easily oversubscribed on autoscale.
- **Hierarchical limiter:** global cap → tenant cap → consumer cap → route cap → backend resource limit.

No rate-limiting algorithm prevents token theft or BOLA; limiters are purely a resource-protection layer.

## 19. Designing quotas with timezones, resets, and usage transparency

### 19.1. Quota cycles

| Plan | Cycle example | Deadline/reset | Challenges to solve |
|---|---|---|---|
| Trial | 2,000 requests/7 days | From activation timestamp | Trial reuse/new-account abuse |
| Partner daily | 10,000 calls/day | Per contracted timezone | Timezone/DST/cycle boundary |
| Monthly | 100,000 accepted requests | Calendar month, chosen timezone | 28–31 day months, mid-cycle plan changes |
| Annual credits | 1,000,000 credits/year | Renewal date | Carry-over/refunds and cancellations |
| AI model tokens | 5M input/output tokens/month | AI Gateway FinOps support | Token metering/cost model/version |

**A request arriving right at 00:00** must be accounted into **exactly one cycle**, never double-counted when retried across two Pods. Store `period_start`/`period_end` in UTC aligned to the business timezone contract, backed by a ledger/idempotency store.

### 19.2. Quota response headers and body

You can define a custom API contract:

```json
{
  "error": "quota_exceeded",
  "message": "Monthly API request allocation exhausted",
  "consumer": "partner-a",
  "metric": "accepted_request",
  "limit": 100000,
  "remaining": 0,
  "periodEnd": "2026-12-01T00:00:00+07:00",
  "requestId": "req-0031"
}
```

**Do not assume Cloud-native Gateway returns this JSON/headers by default**; this is an **application-designed illustrative schema**. Only compute `remaining` after consumer authentication to avoid leaking other tenants' usage. If emitting `Retry-After`/RateLimit headers, base them on the contract and actual counters; never advertise a reset time the system does not actually enforce.

### 19.3. Mid-cycle plan changes

If a partner buys 50,000 extra credits mid-month:

- Update the limit with audit trail, `effective_at`, and owner/approval.
- Do not reset `used` to 0 if the contract is an add-on.
- On downgrades, define whether changes take effect immediately or next cycle.
- Deduplicate payment/order events so credits are not added twice.
- When the quota service experiences an outage, decide fail-closed vs emergency budget based on risk.

## 20. Combining policies: AuthN before AuthZ, then limit by principal

Desired **logical order** for a protected partner API:

```mermaid
flowchart TD
    REQUEST["HTTPS request"] --> WAF["WAF / edge filtering\nIP + bot rules"]
    WAF --> AUTHN{"Verify token/key/signature?"}
    AUTHN -->|"No"| X401["401"]
    AUTHN -->|"Yes"| AUTHZ{"Consumer route grant + scopes?"}
    AUTHZ -->|"No"| X403["403"]
    AUTHZ -->|"Yes"| R{"Per-consumer + global rate limit?"}
    R -->|"No"| X429["429"]
    R -->|"Yes"| Q{"Business monthly quota?"}
    Q -->|"No"| QERR["Quota exhausted contract response"]
    Q -->|"Yes"| APP["Backend resource authorization\n+ transactional logic"]
    APP --> DB["RDS / OSS / events"]
```

**This represents architectural logic, not a guarantee of every Gateway plugin's execution order.** In practice, WAF/global IP rate limiting often runs **before** authentication to blunt DDoS, whereas per-consumer limiters require an authenticated identity. Test plugin order, headers, and failure paths for your product and Edition.

### 20.1. Avoiding broken double authorization

- Gateway checks partner `courses.read`; backend checks owner/tenant and may re-validate the JWT.
- Backend must not trust `X-Principal` from the Internet. The gateway must strip/overwrite sensitive headers and the backend must accept traffic only over trusted gateway networks/mTLS.
- If the backend validates the same JWT, version-control shared issuer/audience/policy configs to avoid "gateway allows but app denies" during rollouts.
- Intentional defense-in-depth denies at both layers are safer than bypasses; monitor mismatch rates and reconcile policies.
- If gateway policies fail or JWKS becomes unreachable, never automatically fall back to anonymous access.

### 20.2. Public routes still need abuse protection

`/v1/courses/public` may allow anonymous access, yet still requires WAF, per-IP/risk limits, caching, pagination caps, search complexity limits, and global capacity guards. "Public" means no login required; it **does not** mean unlimited QPS or skipping schema validation.

## 21. Spring Boot 3: OAuth2 Resource Server protecting internal APIs

**Role:** Cloud-native API Gateway blocks invalid credentials/routes early, while Spring Boot re-checks scopes, audience, and business authorization. This reduces blast radius from misconfigured routes or direct backend bypasses.

### 21.1. Resource Server configuration

The project uses `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, and `spring-boot-starter-validation` with a matching JDBC/RDS driver (versions managed via Spring Boot BOM).

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${LMS_ISSUER_URI}
          jwk-set-uri: ${LMS_JWKS_URI}
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_APP_USERNAME}
    password: ${DB_APP_PASSWORD}
    hikari:
      maximum-pool-size: 12

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

- `issuer-uri` and `jwk-set-uri` are **trusted config values**, never URLs read from a JWT header. You may configure issuer URI alone to discover JWKS via OIDC metadata when appropriate.
- Audience validation **must be added** per resource identifier; do not assume issuer validation alone suffices.
- Never commit DB passwords/private keys or log tokens; use a secret manager/runtime env and RAM roles for cloud service access.
- `prometheus`/metrics endpoints should not be unauthenticated public routes; restrict to monitoring networks/roles.

### 21.2. Route-level scope enforcement

```java
// Spring Security 6 / Spring Boot 3 skeleton; imports required.
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            // ONLY stateless Bearer APIs should consider disabling CSRF.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/v1/courses/public")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/v1/courses/**")
                    .hasAuthority("SCOPE_courses.read")
                .requestMatchers(HttpMethod.POST, "/v1/enrollments")
                    .hasAuthority("SCOPE_enrollments.create")
                .requestMatchers("/v1/admin/**")
                    .hasAuthority("SCOPE_admin.manage")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

Spring Security maps JWT `scope/scp` to `SCOPE_*` authorities by default; if the IdP uses custom claims, configure a dedicated `JwtAuthenticationConverter`. The backend must **enforce scopes and tenant/object checks**, not merely valid bearer tokens.

**CSRF:** disabling CSRF applies strictly to stateless APIs not relying on browser cookies. For gateway OIDC browser sessions/cookies, retain CSRF protection, SameSite/Secure, and origin checks. Never copy `disable()` into a session-based app.

### 21.3. Explicit JWT audience validation

```java
// Spring Security 6 structural pseudocode, excluding imports/beans.
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience().contains("lms-course-api")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
              new OAuth2Error("invalid_token", "Invalid audience", null));

NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withJwkSetUri(trustedJwksUri).build();
decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
    JwtValidators.createDefaultWithIssuer(trustedIssuer),
    audienceValidator));
// Register this decoder as @Bean JwtDecoder in a real application.
```

Enforce an algorithm allowlist, reject `alg=none`, verify `iss/aud/exp/nbf/kid`, clock skew, trusted JWKS TLS, and key rotation. A token issued for one API **must not be accepted by another API** solely because they share an issuer.

## 22. Tenant and object authorization: preventing BOLA/IDOR

### 22.1. Valid route does not mean valid object

```java
// UNSAFE EXAMPLE: checks route role only, ignores ownership.
@GetMapping("/v1/students/{studentId}/progress")
public ProgressView get(@PathVariable String studentId) {
    return repository.findByStudentId(studentId);
}
```

Student A holding `progress.read` could simply swap the URL to Student B's ID. Gateway consumer grants only understand routes/operations, not RDS ownership relations.

### 22.2. Better tenant/ownership check pattern

```java
// SKELETON: requires imports, DTO, repository/policy implementations.
@GetMapping("/v1/students/{studentId}/progress")
public ProgressView get(
        @PathVariable String studentId,
        JwtAuthenticationToken authentication) {
    Jwt jwt = authentication.getToken(); // already verified by Resource Server
    String tenantId = jwt.getClaimAsString("tenant_id");
    String callerStudentId = jwt.getClaimAsString("student_id");
    if (tenantId == null || callerStudentId == null) {
        throw new AccessDeniedException("Missing identity");
    }
    boolean self = studentId.equals(callerStudentId);
    boolean instructorCanRead = membershipPolicy.canReadStudent(
        jwt.getSubject(), tenantId, studentId); // authoritative DB membership

    if (!self && !instructorCanRead) {
        throw new AccessDeniedException("Object not authorized");
    }
    return repository.findByTenantIdAndStudentId(tenantId, studentId)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
}
```

**Never trust** `tenant_id` from client-supplied query strings or headers. JWT claims must come from a verified issuer, and frequently changing relationships like "does this instructor still teach this class?" must read an authoritative store or cache with invalidation. For batch APIs, verify every row and action.

### 22.3. Scoped SQL queries

```sql
-- Wrong due to missing tenant + business authorization:
SELECT completed_lessons FROM course_progress WHERE student_id = ?;

-- Better, after app verifies principal is authorized to read:
SELECT completed_lessons
FROM course_progress
WHERE tenant_id = ?
  AND student_id = ?
  AND course_id = ?;
```

If returning 404 to hide existence of unauthorized objects, keep the policy consistent and avoid timing/error discrepancies that leak sensitive state.

## 23. Business API quotas in Spring Boot/RDS: reservation and dedup

### 23.1. Model

An API `POST /v1/enrollments` with a quota of 1,000 accepted operations/month can follow:

```text
1. Verify JWT / API consumer, scopes, and tenant.
2. Parse/validate Idempotency-Key, scoped to consumer.
3. If requestId was already processed, return stored result and do NOT deduct quota again.
4. Atomically reserve one quota unit in the current period.
5. Run RDS enrollment transaction, validate business invariants.
6. Capture or release quota based on outcome and contract.
7. If timeout/unknown outcome: reconcile requestId and business result.
8. Audit and expose remaining quota without leaking other tenants' info.
```

Separating the quota ledger from the enrollment business DB creates a **distributed transaction problem**; use same-DB transactions, outbox/reservation sagas, or reconciliation. Never promise hard exactly-once billing if your architecture relies solely on a volatile Redis counter.

### 23.2. Lab MySQL schema

```sql
-- InnoDB LAB only, excludes full business transactions.
CREATE TABLE api_quota_usage (
    consumer_id VARCHAR(64) NOT NULL,
    period_id VARCHAR(32) NOT NULL,
    metric VARCHAR(64) NOT NULL,
    quota_limit BIGINT NOT NULL,
    used BIGINT NOT NULL DEFAULT 0,
    reserved BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_id, period_id, metric)
) ENGINE=InnoDB;

CREATE TABLE api_quota_request (
    consumer_id VARCHAR(64) NOT NULL,
    request_id VARCHAR(128) NOT NULL,
    period_id VARCHAR(32) NOT NULL,
    metric VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    units BIGINT NOT NULL,
    PRIMARY KEY (consumer_id, request_id)
) ENGINE=InnoDB;
```

`consumer_id` comes from trusted identity and `period_id` from server clock/contract timezone, never arbitrarily from clients. The atomic conditional `UPDATE` from section 16 must pair with a transaction and unique requestId. Unknown outcomes must query durable status before retrying to avoid double charging.

### 23.3. Deduction and refund policies

| Scenario | Illustrative contract handling |
|---|---|
| Missing token / 403 before business logic | Do not deduct business operation quota |
| Exceeded gateway QPS | 429; typically do not deduct accepted business quota |
| DB COMMIT succeeded, client timed out | Operation occurred; retry with same idempotency key returns stored result |
| DB rolled back before business effect | Release reservation/refund per policy |
| Partial batch success | Meter accepted items/attempts per published contract |
| Quota store outage | Fail closed or grant bounded emergency credits with audit |
| Mid-cycle plan change | Add-on/effective_at/approval; do not wrongly reset `used` |

**Never return `"remaining=0"` before confirming the quota transaction committed**; under concurrent quota usage, clients may see stale figures if the API reads an eventually consistent cache.

## 24. WAF, mTLS, IP controls, CORS, and CSRF: non-interchangeable layers

### 24.1. WAF 3.0

Cloud-native API Gateway integrates **WAF 3.0** at the instance/route level. Per 06/2026 docs, enabling WAF can **restart the gateway instance**, and WAF has **separate billing** even if integration itself adds no fee. WAF helps block SQL injection, XSS, and bot/HTTP floods, **not whether user A can read user B's progress**.

Source: [Cloud-native API Gateway WAF](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-web-application-firewall).

### 24.2. IP allowlists

IP rules help with B2B partners using static egress CIDRs, but:
- Many end users share NAT, and VPNs/proxies change source IPs.
- `X-Forwarded-For` can be spoofed by clients if proxies do not strip/normalize it.
- "Coming from an allowed IP" does not prove consumer identity or resource permissions.
- Never open public instances/`0.0.0.0/0` just because VPC/whitelist config isn't working yet.

### 24.3. CORS and browser security

CORS governs which JavaScript origins a **browser** permits to read responses; `curl` and service-to-service callers ignore it. Never configure `Access-Control-Allow-Origin: *` alongside credentials; use an explicit origin allowlist. `OPTIONS` preflight requires dedicated handling, while real `POST/GET` calls still require auth and limits.

With cookie sessions, **CSRF tokens/SameSite** are required on state-changing routes. With Bearer tokens in JS, mind XSS/token theft and Content Security Policy. HSTS does not replace TLS verification, and CORS does not replace authorization.

### 24.4. HTTP headers must stay within the trusted boundary

The gateway should strip/overwrite headers like `X-User-Id`, `X-Tenant-Id`, and `X-Consumer-Id` when they carry identity. The backend trusts headers only over an **authenticated internal hop** (VPC/mTLS/network policy) or re-verifies the JWT. If a second reverse proxy sits in front, audit the full chain of trust.

## 25. API contracts, OpenAPI, and policy rollouts

### 25.1. Every operation must specify security explicitly

A complete API contract covers method/path, request/response schemas, security schemes, scopes, tenant/object rules, allowed payload/query complexity, quota/QPS/burst, 401/403/429/503 errors, idempotency/retries, versioning, owner, and data classification.

### 25.2. Illustrative OpenAPI 3

```yaml
openapi: 3.0.3
info:
  title: LMS Course API
  version: 1.0.0
servers:
  - url: https://api.example.invalid
components:
  securitySchemes:
    LMSBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT
paths:
  /v1/courses:
    get:
      security:
        - LMSBearer: []
      responses:
        "200":
          description: Authorized course list
        "401":
          description: Missing or invalid access token
        "403":
          description: Forbidden
        "429":
          description: Too many requests
```

**A spec documents the contract; it does not enforce gateway policies** without IaC/console deployment mappings. OAuth scopes/audience/issuer require more detail than a bare HTTP Bearer scheme, and public GET routes must explicitly declare `security: []` rather than being randomly opened in the UI.

### 25.3. Policy rollout procedure

1. Version-control route/policy definitions, **never committing secrets**.
2. Security-review diffs: public/private routes, scopes, grants, whitelists, quotas.
3. Deploy to a staging instance with a synthetic issuer/consumers; test deny cases.
4. Verify API version/operation mappings and republish policies per API type.
5. Canary by consumer/route/instance, monitoring 401/403/429/5xx and backend latency.
6. Roll back along an approved path rather than "turning off all auth" during an incident.
7. Audit grant/revoke changes, billing quotas, and policy versions.
8. When adding new operations, **default deny** rather than inheriting allow-all.

## 26. Lab A — B2C Global Authentication on Cloud-native API Gateway

**Objective:** separate public and protected routes, verify JWT/OIDC/cookies and object-level authorization without real users.

### 26.1. Prerequisites

- Cloud-native API Gateway lab in the right Region/Edition, account permitted to create instances/routes/policies.
- Mock Spring Boot on ECS/ACK/Function Compute containing synthetic student data only.
- Dedicated test issuer/JWKS with TLS, tokens signed with lab keys; never use production private keys.
- Lab HTTPS domain, private gateway→backend path, appropriate VPC/allowlists.
- SLS/CloudMonitor sampling/retention and budget; full cleanup plan.

### 26.2. Steps

1. Create a test HTTP/REST API with `GET /v1/courses/public` and `GET /v1/students/{id}/progress`.
2. Under **Instance → Security Management → Global Authentication**, select JWT or OIDC per use case.
3. Configure issuer/JWKS/cookies/callbacks per docs; never accept unsigned tokens.
4. Use **Whitelist Mode** specifically for paths **bypassing authentication** such as `/v1/courses/public`. Do not misinterpret it as "only whitelisted routes get authenticated."
5. Test anonymous GET public → 200 with synthetic data.
6. Test anonymous GET progress → 401 or login redirect per mode.
7. Bad signature/wrong issuer/expired token → reject.
8. Valid token for student A reading object B → backend 403/404.
9. Token with wrong audience → backend resource server rejects.
10. Verify direct private backend endpoint is unreachable from the Internet.
11. Enable token-redacted access logs, verifying 401/403 and success counters.
12. Clean up all test policies/routes/instances/credentials.

**Outcome achieved:** authentication at the gateway, object-level authorization at the backend, public route exception leaves admin routes protected, zero direct network bypass.

## 27. Lab B — B2B Consumer Authentication and Consumer Authorization

**Objective:** two consumers authenticated with valid credentials can invoke **only their granted operations**.

### 27.1. Topology and permission matrix

- `GET /v1/courses`: partner reads catalog.
- `POST /v1/enrollments`: partner submits enrollment via API.
- `GET /v1/admin/reports`: internal admin only.
- `partner-readonly-lab`: granted GET courses.
- `partner-writer-lab`: granted GET courses + POST enrollments.
- Each consumer has separate credentials (API key/JWT/HMAC supported for the API type).

### 27.2. Practice on Cloud-native API Gateway

1. Create lab REST API/operations backed by a mock service.
2. Under **Consumers**, create two consumers with distinct credentials; store secrets outside source code.
3. Enable **Consumer Authentication** for the operations/routes per API type docs.
4. **Before granting Consumer Authorization**, test requests → **deny by default**.
5. Grant `partner-readonly-lab` GET courses, strictly excluding POST.
6. Grant `partner-writer-lab` GET and POST, excluding admin.
7. Publish/republish the policy if required by console/API type; confirm unpublished changes are not yet effective.
8. Call GET as readonly → pass.
9. Call POST as readonly → deny.
10. Call POST as writer for another tenant → backend deny.
11. Revoke GET from readonly → subsequent calls denied.
12. Rotate one consumer's key and verify the old key stops working; delete lab resources.

### 27.3. Evidence to record

| Test | Expected |
|---|---|
| AuthN enabled, no grants | Denied |
| Invalid key/token | Invalid credential denied |
| Readonly consumer GET | Allowed |
| Readonly consumer POST | 403/denied |
| Writer POST owned tenant | Allowed if business validation passes |
| Writer POST other tenant | Backend denied |
| Admin route | Inaccessible to both partners |
| Revoked key | Denied after policy propagation |
| Non-existent consumer | Denied, not treated as "guest" |

Never use a cloud administrator RAM AccessKey/SecretKey to call **business APIs** in place of Gateway Consumer credentials.

Sources: [Consumer authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication), [Consumer authorization](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/authorized-consumer).

## 28. Lab C — Route QPS, per-consumer, and concurrency throttling

**Objective:** an authorized consumer can still receive `429` when sending too fast or exhausting concurrency.

### 28.1. Setup

- Lab Cloud-native API Gateway, HTTP route pointing to a **mock backend** capable of artificial delays.
- Approved internal load tool with hard caps on requests and duration; never target public/production endpoints.
- SLS/metrics recording gateway 2xx/4xx/429/upstream response times.
- Two fake consumer keys or a properly normalized trusted identity header.

### 28.2. Practice

1. Configure route Traffic Control to **20 QPS** (lab value).
2. Configure Concurrency Control to **5 concurrent requests** (lab value).
3. Configure key-rate-limit per consumer `partner-readonly=5 QPS`, `partner-writer=15 QPS` if supported by policy edition.
4. Send a steady 10 QPS to the fast mock backend; measure accepted/rejected.
5. Send a bounded burst of max 50 QPS for no more than 20 seconds; observe gateway 429s.
6. Set mock backend delay to 2 seconds, send 10 concurrent requests, and verify concurrency rejections.
7. With two gateway nodes, explain how `ceil(globalThreshold/nodeCount)` affects observations; do not expect an exact hard cap at window boundaries.
8. Attempt to spoof `X-Consumer-Id` from the client when using the key plugin; the system **must not shift quota to another consumer**.
9. Enable bounded retry/backoff on the client honoring `Retry-After` if in contract; avoid tight retry loops.
10. Roll back policies, confirm backend recovery and no residual 429s.

### 28.3. Discussion

- A 20 QPS rate limit differs from a 10,000-request monthly quota.
- A route whose queries take 5 seconds can saturate concurrency even while QPS stays below threshold.
- Without authentication, client-supplied consumer headers cannot serve as billing identities.
- Overall QPS caps protect the instance while per-consumer limits ensure fairness; backends still need DB pool guards.

## 29. Lab D — Periodic quota, concurrency races, and idempotency

**Objective:** 5 accepted enrollments/month quota; retries sharing an Idempotency-Key do not deduct twice.

### 29.1. Synthetic dataset

- Consumer `partner-a-lab`, period `2026-11`, `quota_limit=5`.
- Lab database containing `api_quota_usage`/`api_quota_request` tables from section 23.
- Mock Spring Boot endpoint `POST /lab/enrollments` accepting synthetic business IDs.
- Client supplies a unique Idempotency-Key per logical operation.

### 29.2. Steps

1. Initialize used/reserved = 0.
2. Send 5 distinct logical requests (succeeding) → used=5.
3. 6th new request → quota exhausted response per contract.
4. Retry a succeeded logical request with the same key/payload → returns stored result, used stays 5.
5. Retry same key with different payload → conflict/deny to prevent key misuse.
6. Reset dataset, set used=4; send **two concurrent requests** → at most one new request accepted under the hard cap.
7. Test RDS rollback: release quota reservation per policy.
8. Test unknown outcome (client timeout after DB COMMIT) and reconcile via requestId.
9. Advance period to `2026-12` using a test clock; confirm no double-charging across timezone boundaries.
10. Test mid-cycle credit add-on, approval/effective_at, and before/after audit.
11. Confirm gateway QPS limits still enforce even while monthly quota remains.
12. Clean up lab data and accounts.

**Never rely on a volatile Redis counter as sole billing proof** when failover/eviction can lose usage, and never expose public quota admin endpoints to tenants.

## 30. Lab E — JWT rotation, header spoofing, and regressions

**Objective:** valid token signatures still require proper context, and key rotation must not open an "auth bypass."

1. Test issuer K1/JWKS; student A token has `courses.read` only.
2. Valid course GET route returns right tenant's data.
3. Token with `aud=unrelated-api`, expired/future `nbf`, signed with unknown key, or `alg=none` → reject.
4. Token with `courses.read` calling `POST /enrollments` → 403 missing scope.
5. Valid scopes for A accessing student B's progress → backend 403/404.
6. Publish JWKS K1+K2 from trusted IdP and verify K2 during the overlap window.
7. Retire K1 after max token lifetime/skew; enforce reauth once K1 tokens are no longer policy-valid.
8. Revoke user A in RDS entitlements; sensitive endpoints deny even before JWT expiration.
9. Send forged `X-User-Id: admin`, `X-Tenant-Id: t-other`; backend must ignore them.
10. Verify direct private backend endpoint is unreachable from the Internet.
11. Any token/secret appearing in logs → mark fail, delete/rotate/sanitize.
12. Review WAF false positives and CORS preflight without "fixing" them by disabling all security.

Use **fake credentials, synthetic data, and your own lab instances only**; never probe unauthorized external services or generate load against shared environments.

## 31. Observing AuthN, AuthZ, quotas, and gateway errors

### 31.1. Essential metrics

| Metric | Safe labels | Meaning |
|---|---|---|
| `gateway_requests_total` | route, status class | Baseline QPS/burst |
| `authn_failed_total` | missing/expired/invalid_signature/jwks | Token issues/attacks |
| `authz_denied_total` | route, policy category | Unauthorized partners |
| `object_access_denied_total` | endpoint, anonymized tenant tier | BOLA/IDOR |
| `rate_limited_total` | route, policy reason | QPS/concurrency |
| `quota_exhausted_total` | plan, quota metric | Product usage |
| `quota_reserved_inflight` | plan | Stuck reservations |
| `quota_reconciliation_diff` | period, operation type | Billing correctness |
| `jwks_unknown_kid_total` | trusted issuer group | Key rotation failures |
| `oauth_login_errors_total` | reason | Callback/SSO problems |
| `gateway_upstream_p95` | route, service | Availability/performance |
| `rds_pool_pending` | app, pool | DB saturation |
| `waf_block_total` | WAF rule group | Attacks or false positives |
| `security_policy_change_total` | policy type, environment | Compliance/auditing |

**Never attach tokens/secrets/studentIds/emails to Prometheus labels or access logs**; high-cardinality metrics inflate costs and logging raw credentials leaks secrets. Investigate specific principals using access-controlled, retention-bounded audit logs.

### 31.2. Cloud-native Gateway observability

The service supports business/resource monitoring, **SLS access logs**, Managed Service for OpenTelemetry tracing, and metrics delivery. **09/2026** docs state the gateway does not charge separately for **log delivery**, though **SLS charges for log storage/queries**; gateway tracing adds no separate gateway fee while OpenTelemetry service billing applies.

Sources: [Observation and Analysis](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/observation-analysis/), [Enable log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery), [Enable tracing](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-link-tracing).

### 31.3. Never lump all 429s into a single bucket

Separate:
- Route overall QPS.
- Consumer-specific QPS.
- Concurrency limits.
- Business quota exhaustion.
- WAF/risk mitigation.
- Circuit breakers triggered by slow/failing backends.

Looking solely at HTTP `429`, operators might mistakenly raise monthly quotas while the **RDS connection pool is actually full**. Log `policy_source`/`reason` from gateway/backend in compliance with privacy policies.

### 31.4. Illustrative learning SLOs

```text
GET /v1/courses p95:                  < 150 ms
POST /v1/enrollments p95:            < 400 ms
Unauthorized 2xx after deny tests:   0
Cross-tenant leak test failures:      0
Quota duplicate debits:              0
Policy rollout propagation target:   < 60 s
Gateway availability target:          99.9% monthly
RDS pending connections:             below capacity threshold
```

These targets are **lab suggestions**, not Alibaba Cloud SLAs. In security, "0 measured violations" does not prove zero vulnerabilities; maintain threat modeling, regular testing, and audits.

## 32. Capacity estimation and Total Cost of Ownership (TCO)

### 32.1. TCO model

```text
Monthly API security and usage TCO =
    Cloud-native API Gateway instance/compute/traffic
  + WAF 3.0 protection and security rule usage
  + SLS access logs, metrics, traces and retention
  + IdP/OIDC licensing, MFA and user directory
  + KMS/Secrets Manager / key rotation
  + Redis/Tair counters if distributed throttling is needed
  + RDS durable business quota and idempotency ledger
  + ACK/ECS/Function Compute request CPU, memory, network
  + RDS/OSS downstream IOPS, storage and service fees
  + CI/IaC deployment, audits, on-call and incident cost
```

Every API call can traverse WAF + gateway + app + RDS plus logs/traces. Enabling 100% sampling/retention on full traffic can push **SLS/observability costs** beyond estimates. Obtain **real pricing by Region, SKU, instance Edition, and usage** from Alibaba Cloud Pricing/Billing rather than treating lab numbers as quotes.

### 32.2. Average QPS is insufficient for sizing

Suppose total volume is 8,640,000 requests/day:

```text
Average RPS = 8,640,000 / 86,400 = 100 RPS.

If peak factor = 20:
Peak RPS = 2,000 RPS.

If 20% of requests run heavy RDS queries:
Peak heavy requests ≈ 400 RPS before caching/limits.
```

Measure actual peak factors from logs/traffic rather than assuming a universal 20x multiplier. Sizing must evaluate **request/response bytes, TLS, signature/JWT verification overhead, per-route QPS, p99 backend latency, gateway nodes, WAF overhead, 429 storms, and logging/tracing**.

### 32.3. Monthly quota vs API instance sizing

A partner allotted 1 million requests/month averages about 0.386 QPS spread evenly over 30 days, yet can fire the entire million in 5 minutes without rate limiting. Throttling/capacity must size for **peak**; quotas/billing track **total usage**. Never size a gateway cluster from monthly quotas and assume safety.

### 32.4. Key management failures also carry cost

JWT rotation/JWKS outages, leaked API keys, WAF false positives, and policy mismatches cause downtime and breaches. A low-compute-cost setup lacking auditability and rollback can yield a higher TCO. Prioritize **data minimization, automated tests, controlled rollouts, and incident drills**, not just gateway instance size.

## 33. Migrating from Traditional Gateway to Cloud-native: re-verify all permissions and quotas

### 33.1. Why you cannot simply swap DNS

Traditional Gateway relies on **AppCode/AppKey/AppSecret**, API groups, API authorization, and throttling plugins. Cloud-native Gateway uses **Consumers/Consumer Authorization**, HTTP/REST APIs/Operations, and distinct policies/plugins. Both tool-assisted and manual migrations require **re-mapping identities and grants**, never assuming identical runtime behavior.

Per **08/2026** Alibaba docs, the migration tool can copy instance configs, custom domains, and supported Apps/API groups/APIs, **without automatically shifting live traffic**; DNS/traffic cutover happens only after validation.

Sources: [Traditional → Cloud-native manual migration](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway), [Migration tool scope](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-to-cloud-native-api-gateway-tool-migration).

### 33.2. Pre-canary verification checklist

1. Inventory all Traditional API groups, APIs, Apps, authorizations, and secrets.
2. Map **API Group → Cloud-native API**, **API → Operation** per docs.
3. Map App/AppKey/AppCode/HMAC/JWT semantics to new Consumers/auth configs.
4. Verify app-grant scopes across routes/operations/instances and stages.
5. Verify Global Authentication exemptions and protected domains.
6. Verify API path rewrites/versioning, mTLS/TLS, and private backend routing.
7. Verify throttling quotas, per-app/per-user rules, and distributed vs node-local counters.
8. Verify WAF/real-IP trust chains, SLS logs/metrics, and tracing.
9. Re-verify OIDC/JWT issuer/audience, client IDs, and key rotation policies.
10. Run negative test suites to catch "unintentionally public APIs" prior to DNS cutover.
11. Canary 1–5% traffic/approved consumers (example), watching 401/403/429, latency, and cost.
12. Cut over DNS only once routes, app ownership, permissions, and traffic quotas match/are approved.
13. Retain rollback TTLs and the source instance until legacy traffic drains and DNS caches clear.
14. Plan completion ahead of **21/09/2027** rather than waiting for final shutdown day.

### 33.3. Throttling migration traps

In Traditional, throttling plugins limit API/App/user/custom parameters, and binding order affects precedence. Cloud-native route throttling and key-rate-limit configure differently; write out the **contract** first (consumer A ≤20 QPS, tenant B ≤100 QPS, overall ≤500, monthly billing quota...) before implementing. Never blindly copy the number `20` without understanding *scope/time window/node consistency*.

Source: [Traditional Gateway throttling plugin (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/throttling-2).

## 34. Incident runbooks for authentication, authorization, and quotas

### 34.1. Sudden spike in 401 errors

1. Correlate spike timing with IdP JWKS rotation, token expiry, or gateway policy deployments.
2. Separate `missing`, `expired`, `invalid_signature`, `unknown_kid`, and `invalid_issuer/audience`.
3. Check clock synchronization and accepted small skew.
4. Check issuer JWKS endpoint TLS/DNS/availability and cache TTL.
5. If a new key is missing from the trusted set, restore JWKS overlap/refresh; **never enable signature skipping**.
6. If a consumer key is compromised, perform controlled revoke/rotate without waiting for token expiry.
7. Confirm whether 401 originated at the gateway or backend using traces/requestIds.
8. Record incident owner, affected users/consumers, and reauthentication playbook.

### 34.2. Spike in 403 errors after deploy

1. Check if Consumer Authentication is enabled without created/republished grants.
2. Check Global whitelist/blacklist direction and route/domain matching.
3. Check source identity claims and scope mapping converters.
4. Check RDS tenant membership/ownership without granting `admin` to bypass.
5. Confirm whether a newly added route is intentionally hitting default deny.
6. Canary-roll back the policy rather than disabling AuthZ globally.
7. Distinguish gateway 403 vs application 403 vs WAF 403; each has a distinct owner.
8. Audit policy changes and confirm no unauthorized access occurred during the error window.

### 34.3. Spike in 429 or quota exhausted errors

1. Identify which limiter blocked the request: route, global, consumer, concurrency, business quota, or AI tokens.
2. Check measured QPS, burst, active requests, p99 latency, node count, and per-node rounding.
3. Check for spoofed headers, wrong key mappings, or plan changes on consumer identities.
4. Check quota usage/reservations/ledger for double-charging on retries.
5. Check RDS/OSS headroom. Never raise limits just to "make 429s disappear" if the backend is already saturated.
6. Return `Retry-After` and apply client backoff if allowed by contract/metrics.
7. For critical services, use time-bounded, approved, audited emergency quotas; never unlimited bypasses.
8. Calculate billing/credit adjustments if metering erred.
9. Canary-deploy fixes, monitoring 2xx/429/5xx and tail latencies.
10. Document root cause and add regression tests to the pipeline.

### 34.4. Suspected cross-tenant data leak

1. Stop or isolate the affected operation per incident protocol; prioritize halting exposure.
2. Identify principals, tenants, resource IDs, timeframe, and PII-masked access log evidence.
3. Block any direct backend bypass and revoke compromised keys/tokens if necessary.
4. Inspect object authorization in **Spring services/repositories** and SQL predicates.
5. Inspect cache keys for cached responses lacking tenant/user permission scoping.
6. Audit who accessed logs/BI/exports per security/privacy procedures.
7. Fix policies and re-run BOLA tests rather than adding route-level scopes alone.
8. Reconcile data and fulfill notification obligations under applicable policy/law.

## 35. Symptom-based troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| 401 with new JWT after rotation | Stale JWKS/unknown kid | K1/K2 overlap, trusted issuer/cache |
| 401 with valid token from another IdP | Wrong `iss`/`aud` | Resource audience/issuer allowlist |
| Valid B2B Consumer API key gets 403 | Missing Consumer Authorization grant | Create grant & publish policy |
| User OIDC login loops in redirects | Redirect URI/cookie domain/SameSite/clock | Callback, Secure cookie, issuer config |
| Global Whitelist leaves `/admin` unauthenticated | Misread bypass path/route matching | Whitelist public exemptions only, deny tests |
| B2B HMAC signature fails | Canonicalization, encoding, timestamp | SDK/docs, request hash, skew |
| Valid B2B HMAC replays multiple times | Missing nonce/idempotency | Anti-replay store, business requestId |
| Spring JWT passes signature yet 403 on all GETs | Scope mapping/`SCOPE_` prefix | JwtAuthenticationConverter & claims |
| Spring JWT accepts token for another API | Missing audience validator | Enforce issuer+aud+token type |
| API lets user A read B's progress | Broken object authorization | Tenant/owner relation & SQL predicate |
| Admin claim from partner JWT becomes full admin | Wrong trust/role mapping | Issuer+aud+tenant scoped role vocabulary |
| Public route returns 401 | Auth exemption mismatch | Host/path, publish/republish |
| Direct backend URL returns data outside gateway | Public network/bypass | Private VPC/SG and backend auth |
| Self-supplied `X-Tenant-Id` grants access | Trusted header spoofing | Strip/overwrite headers, JWT verification |
| 429 at low QPS | Concurrency limit/elevated backend p99 | In-flight, circuit, pool metrics |
| Global QPS 1001 lets two nodes accept 1002 | Per-node ceil rounding | Document scope, distributed hard cap |
| Per-tenant limiter bypassed by header swap | Key read from client-controlled value | Bind to verified consumer identity |
| Client within quota still denied | Window boundary/clock skew/counter bug | UTC period ID, atomic counters |
| Monthly quota increments twice per request | Missing unique idempotency row | Dedup requestId + transaction |
| Quota store down rejects all traffic | Fail-closed policy without fallback | Bounded/audited emergency policy |
| Quota resets 7 hours early/late | Timezone mismatch | UTC storage + contract timezone |
| Wrong `Retry-After` guidance | Header computed independently of enforcement | Align with limiter reset/window |
| High WAF 403s after policy update | False positives | Rule ID, staging samples, canary |
| CORS fails in browser but curl works | Origin/preflight policy | CORS is not AuthZ, OPTIONS config |
| Cookie-based POST hit by CSRF | Improperly disabled CSRF | CSRF token + SameSite and method rules |
| API key appears in SLS logs | Missing log redaction | Remove/rotate key, access logs policy |
| Backend missing from traces | Sampling/trace context | W3C traceparent propagation |
| Rising JWT verifier latency | Remote JWKS fetch per request | Cache trusted JWKS, bounded refresh |
| New gateway policy ineffective | Not republished or wrong instance | Check deployment scope/runtime |
| Cannot buy new Traditional API Gateway | 2026 product sunset | Migrate to Cloud-native |
| AI Gateway quota credits missing on Cloud-native REST API | Confused two products | Implement business quota or use AI Gateway |
| RAM FullAccess fails business API with 403 | Confused RAM with consumer grants | Gateway identity vs IAM |
| RDS connections exhausted despite low gateway QPS | Expensive queries/long latency/retries | Concurrency, DB pool bulkhead |

**Never broaden permissions or open all routes before pinpointing the exact 401/403/429 source.** Investigate policies/metrics, perform controlled rollbacks, and preserve audit evidence.

## 36. 56-case security test matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| T1 | Protected route without token | 401 or login redirect per auth method |
| T2 | Exact public route without token | Allowed yet still abuse-protected |
| T3 | Token with bad signature | Reject |
| T4 | Token `alg=none` | Reject |
| T5 | Expired token | Reject |
| T6 | Token `nbf` in future | Reject if beyond skew |
| T7 | Untrusted token issuer | Reject |
| T8 | Token `aud` for another API | Reject |
| T9 | Unknown JWKS kid | Bounded reject/refresh, never bypass |
| T10 | Valid K1→K2 JWKS overlap | Valid tokens accepted during overlap |
| T11 | K1 revoked after compromise | K1 no longer trusted |
| T12 | User logged out while JWT unexpired | Revocation/short TTL policy enforced on sensitive ops |
| T13 | OAuth access token put into OIDC client ID Token slot | Reject wrong token type |
| T14 | ID token used as API access token | Resource server rejects if not meeting access token contract |
| T15 | OAuth auth code without PKCE in public client | Fail security design |
| T16 | Overly broad OIDC cookie domain | Fail policy, restrict scope |
| T17 | Global auth Whitelist public exemptions | Protected routes still require auth |
| T18 | Global Blacklist protects only one route | Unlisted routes may bypass, requires review |
| T19 | Consumer Auth enabled without grants | Deny by default |
| T20 | Partner readonly calls GET | Allowed with valid credential |
| T21 | Partner readonly calls POST | Forbidden |
| T22 | Partner writer calls POST for another tenant | Backend deny |
| T23 | Revoked consumer uses old key | Deny after policy propagation |
| T24 | API key sent over insecure HTTP | Fail security, HTTPS required |
| T25 | HMAC signed request with modified body | Signature verification fails |
| T26 | HMAC signed request replayed in window | Nonce/idempotency blocks duplicate effect |
| T27 | RAM admin role without gateway consumer grant | No automatic access to business API |
| T28 | JWT `role=INSTRUCTOR` reads non-class student | Object-level deny |
| T29 | Student A reads B in same tenant | Object-level deny |
| T30 | Student A reads student with same ID in another tenant | Tenant-scope deny |
| T31 | Client sends `X-User-Id: admin` | Header stripped/ignored |
| T32 | Direct public backend bypasses gateway | Fail security design; enforce private route |
| T33 | Public GET flooded by bots | WAF/IP/route limiter blocks/throttles |
| T34 | Route QPS exceeds threshold | 429/fallback per policy |
| T35 | 1001 gateway QPS, two nodes | Per-node ceil 501, do not assert global exact 1001 |
| T36 | Concurrency limit 5, 10 slow requests | Bounded reject/queue per policy |
| T37 | Consumer swaps limiter identity header | Cannot evade or shift quota to another consumer |
| T38 | Token bucket B=20, refill 10/s | Burst ≤20 when full, average limited |
| T39 | Fixed-window boundary burst | Boundary burst weakness recognized |
| T40 | Monthly quota=5 accepted, 6th request | Exhausted per contract |
| T41 | Retry same Idempotency-Key/payload | No double charge |
| T42 | Retry same key, different payload | Conflict/deny |
| T43 | Two concurrent requests with 1 credit left | Only one accepted under hard cap |
| T44 | DB COMMIT succeeds, client times out | Reconcile, no duplicate creation/charge |
| T45 | DB rollback before side effect | Release reservation per policy |
| T46 | Quota reset timezone +07 | Cycle split per contract |
| T47 | Mid-cycle plan change | Audit effective_at, do not wrongly reset usage |
| T48 | AI Gateway token quota expected on Cloud-native REST route | Feature not natively present |
| T49 | WAF rule blocks valid request | Canary/false-positive control |
| T50 | Browser CORS allowed without auth | Request still rejected 401/403 |
| T51 | Browser cookie POST without CSRF protection | Fail security design |
| T52 | Security log contains raw Authorization header | Fail; redaction/rotation |
| T53 | SLS high-cardinality label by token/jti | Fail observability/cost |
| T54 | Migrating AppCode/AppKey from Traditional | Verify mapping/grants/quotas, no blind copy |
| T55 | New API operation added without explicit grant | Default deny |
| T56 | Gateway/IdP outage lacks fallback policy | Fail closed with recovery plan; never open anonymous |

**Only test invalid JWT/token forgery and high loads in authorized labs.** Never target external services, never send real PII/secrets in payloads, and never disable WAF/auth/limits in production to "test."

## 37. Case study: multi-tenant online learning platform and partner APIs

**Assumed scenario:** a platform serves 1 million students, 200 training organizations, and 40 API partners. Apps run on ACK and RDS/OSS behind Cloud-native API Gateway. Requirements: students read only their own progress, instructors read only classes they teach, partners enroll only within authorized tenants, AI reports have token limits, and no single partner may exhaust RDS capacity.

### 37.1. Personas

| Persona | AuthN | AuthZ | Throttle/quota |
|---|---|---|---|
| Web/mobile student | OIDC/OAuth2 JWT access token | Scope + student object ownership | Per-user/IP/global; anti-bot |
| Instructor/tenant admin | OIDC JWT, MFA/step-up for risky ops | RBAC + class/tenant ABAC/ReBAC | Per-tenant; export cap |
| Server-to-server partner | Consumer API key/HMAC/OAuth client credentials | Consumer route grants + partner tenant boundary | Tier QPS, concurrency, monthly ledger |
| Gateway Ops/DevOps | Alibaba RAM with approval and audit | RAM policies, not business end-user permission | Cloud API quotas + change controls |
| AI reporting consumer | AI Gateway supported auth | Scope/model/tenant | Token/Credits FinOps quota if using AI Gateway |

### 37.2. Sample policy matrix

| API | Student | Instructor | Readonly partner | Writer partner |
|---|---|---|---|---|
| `GET /v1/courses` | Public/allow | Allow | Allow | Allow |
| `GET /v1/students/{id}/progress` | Self | Assigned students | Deny | Deny |
| `POST /v1/enrollments` | Self per business rules | Role-dependent | Deny | Tenant scoped |
| `GET /v1/tenants/{id}/reports` | Deny | Authorized tenant | Deny | Deny |
| `POST /v1/admin/quotas` | Deny | Deny | Deny | Deny |

### 37.3. Four design options

| Option | Architecture | Pros | Risks |
|---|---|---|---|
| A — Gateway JWT check only | Verify JWT + forward all | Simple | BOLA/object access, unclear hard quota caps |
| B — Gateway AuthN/AuthZ + Spring RBAC/ABAC | Route grants + object checks | Domain-safe | Policy/audit synchronization needed |
| C — Add per-consumer gateway rate limiting | B + QPS, concurrency | Tenant fairness/backend protection | Node-local counters/hard quotas |
| D — Add durable quota ledger & AI FinOps when needed | C + monthly metering/idempotency | Usage contracts and billing | Cost/complexity/reconciliation |

**Evolve B → C → D only when the business genuinely needs billing quotas;** A fails object-level authorization. Do not build complex distributed billing quota systems without actual billing/hard-cap requirements.

### 37.4. Exercise deliverables

1. Draw the end-to-end gateway/IdP/ACK/RDS/OSS/SLS diagram.
2. Distinguish Cloud-native API Gateway from Traditional (with 2026–2027 retirement dates).
3. Design consumer identities, OAuth scopes, and route grants.
4. Design student/instructor/tenant ABAC, explaining BOLA and tenant isolation.
5. Choose JWT validation policy (signature, issuer, audience, expiration, key rotation).
6. Design HMAC/API key rotation for B2B partners.
7. Choose route QPS, per-tenant, concurrency rate limits, and fallbacks.
8. Propose monthly quota metering + idempotency and timezone resets.
9. Compare when to use AI Gateway Token/Credits quotas vs business quotas.
10. Build a regression suite from the 56 tests with evidence and owners.
11. Calculate peak/sustained capacity from request mix and backend latency.
12. Set up monitoring for 401/403/429/5xx/latency/quota discrepancies.
13. Estimate TCO across Gateway/WAF/SLS/IdP/Redis/RDS/ACK by Region.
14. Establish canary/rollback and emergency revoke/incident processes.
15. Verify no direct backend network bypass and no secrets leaked in logs.

### 37.5. Architecture Decision Record (template)

```text
Decision ID / review date:
API product, Edition, Region, instance:
Traditional migration required? Deadline:
Client categories (B2C/B2B/internal):
Trusted issuer, access token audience:
Auth method per client and key rotation:
Consumer grants per API/Route/Operation:
RBAC/ABAC/tenant object checks:
Public routes and explicit exemptions:
Global route QPS / concurrency:
Per-consumer/tenant key limiter:
Distributed counter consistency:
Quota plan, metric, billing period/time zone:
Idempotency key, ledger and refund policy:
Failure behavior (IdP/Gateway/quota outage):
WAF/IP/CORS/CSRF/mTLS and private connectivity:
SLO p95/p99, 401/403/429/5xx budgets:
Logging/audit retention, trace sampling:
Security incident and revoke runbook:
TCO and scale at peak x5:
POC evidence, open risks, owner, re-evaluation:
```

## 38. Self-check questions

1. **What is Authentication?** Verifying the caller's identity.
2. **What is Authorization?** Deciding what the caller may do on a route/object/context.
3. **How do Quotas differ from QPS?** Total periodic usage vs instantaneous request rate.
4. **Does a valid JWT signature permit calling every API?** No, issuer/audience/scopes/resource checks still apply.
5. **Is an OIDC ID token an access token by default?** No, it authenticates the client session.
6. **Is an API key enough for a B2B partner?** No, route grants, object/tenant checks, and limits are needed.
7. **Does RAM FullAccess automatically grant business API access?** No.
8. **How do Global Authentication and Consumer Auth differ?** Unified B2C login vs B2B consumer grants.
9. **What happens if Consumer Auth is enabled without grants?** Deny by default.
10. **What does Global Auth Whitelist Mode mean?** Whitelisted paths **bypass** auth; everything else requires auth.
11. **What is BOLA?** Accessing an unauthorized object while authenticated.
12. **Is the RBAC role STUDENT enough to protect student IDs?** No, ownership/ABAC is required.
13. **Why filter by tenant in SQL?** Prevents cross-tenant data leaks and enforces scoping.
14. **Are JWT payloads encrypted?** Standard JWS tokens are signed only, not encrypted.
15. **Is JWT `alg=none` valid?** Must be rejected.
16. **What is the role of JWT `aud`?** Binds the token to its intended resource/API.
17. **What should happen on an unknown JWK `kid`?** Perform bounded JWKS refresh from the trusted issuer, then reject if missing.
18. **Does logout immediately invalidate JWTs?** Not by default; needs revocation/short TTL policies.
19. **Does HMAC automatically prevent replay?** No, needs timestamps/nonces/idempotency.
20. **Should an API key be placed in public SPA scripts?** No, it can be extracted.
21. **Does mTLS replace object authorization?** No.
22. **Does an IP allowlist replace authentication?** No.
23. **Does CORS protect APIs from curl?** No.
24. **Do cookie-based POSTs need CSRF protection?** Yes, per session design.
25. **Do 429s only indicate abuse?** No, they can stem from concurrency or policy limits.
26. **Does a 1M/month quota stop a 100k QPS spike?** No.
27. **With 2 gateway nodes and a 1001 QPS cap, is the exact global limit 1001?** Not by default; per-node ceil rounding allows 501×2.
28. **Is a per-consumer limiter keyed on client-controlled headers risky?** Yes, easy to spoof identity.
29. **What does token bucket capacity B represent?** Maximum burst allowed when full.
30. **Do fixed-window limits suffer boundary bursts?** Yes.
31. **Should monthly quota stores rely solely on volatile Redis?** Not for billing-critical ledgers.
32. **Should retries with the same Idempotency-Key deduct quota again?** No, per deduplication contracts.
33. **Do quota resets need a timezone?** Yes, an explicit boundary/timezone contract.
34. **Are AI Gateway Credits/Token quotas built into Cloud-native REST APIs?** No.
35. **Can Traditional API Gateway still be newly purchased in late 2026?** No, ended 23/08/2026.
36. **When does Traditional Gateway completely shut down?** 21/09/2027 UTC+8 per announcement.
37. **Can WAF replace user authorization?** No.
38. **Does Gateway AuthN replace Spring Boot object checks?** No.
39. **Can JWT private keys be committed to a repo?** No.
40. **Is "0 logged failures" enough for security SLOs?** No, testing/threat modeling/audits are required.

## 39. Official references and standards (verified 29/11/2026)

The links below help verify **products, Editions, Regions, API types, plugin versions, and effective dates**. Alibaba Cloud docs and UIs evolve; always read the current version before operating production.

1. [Traditional API Gateway — Product introduction/retirement dates (07/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway): end of new purchases 23/08/2026, renewals 21/03/2027, full discontinuation 21/09/2027.
2. [Traditional → Cloud-native migration (manual)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway): map API Group/API to API/Operation.
3. [Gateway migration tool overview](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-to-cloud-native-api-gateway-tool-migration): migration resource scope, separate traffic cutover.
4. [Cloud-native API Gateway — Overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/what-is-cloud-native-api-gateway): ingress/API lifecycle, mTLS, WAF, routes.
5. [Alibaba Cloud API Gateway — Product comparison](https://www.alibabacloud.com/help/en/api-gateway/product-overview/): Cloud-native vs AI Gateway.
6. [Cloud-native API Gateway — Consumer Authentication & Authorization (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication): Global Auth vs consumer grants, JWT/HMAC.
7. [Manage consumers (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/creating-a-consumer): API Key/JWT/HMAC consumer identity.
8. [Configure a consumer auth policy (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy): REST API authentication and republishing.
9. [Consumer Authorization (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/authorized-consumer): grants by API/route/operation.
10. [Global Authentication (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/global-authentication-1/): JWT/OIDC/custom, bypass paths.
11. [JWT authentication (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-jwt-authentication): JWKS/issuer/sub.
12. [OIDC Authentication (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-oidc-authentication): IdP callback, cookie session, login.
13. [Custom authentication (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-self-built-authentication): external auth service/opaque tokens.
14. [Reference keys (07/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/reference-key): secrets references & plugin version requirements.
15. [Key-auth plugin](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-auth-plug-ins): API key credential handling.
16. [Configure throttling policies (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy): route QPS/concurrency/circuit breaker, per-node formula.
17. [Key-rate-limit plugin (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin): request header/param and time window keys.
18. [Cloud-native throttling plug-ins](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/flow-control/): key-rate-limit, cluster-key-rate-limit/Redis.
19. [AI Gateway consumer quotas (10/2026)](https://www.alibabacloud.com/help/en/api-gateway/consumer-quotas-management): tokens/credits per cycle, engine prerequisites.
20. [AI Gateway throttling (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/ai-gateway/user-guide/current-limiting): QPS/concurrency/token-based throttling for model APIs.
21. [Cloud-native Gateway WAF 3.0 (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-web-application-firewall): instance/route WAF integration.
22. [Cloud-native observation and analysis](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/observation-analysis/): metrics, access logs, tracing.
23. [Enable Gateway access log delivery (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery): SLS metering/retention.
24. [Enable Gateway tracing (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-link-tracing): OpenTelemetry/SkyWalking and sampling.
25. [Traditional Gateway authentication](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authentication/): legacy AppCode/AppKey/JWT.
26. [Traditional Gateway authorization](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authorization): legacy Apps/API grants.
27. [Traditional Gateway throttling plugin (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/throttling-2): legacy quota/rate controls and binding scope.
28. [Spring Security OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer, audience, JWT decoding, authority mapping.
29. [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): OAuth security guidance and deprecated unsafe flows.
30. [JSON Web Token — RFC 7519](https://www.rfc-editor.org/rfc/rfc7519): JWT structure/claims.
31. [OAuth 2.0 Bearer Token Usage — RFC 6750](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, `WWW-Authenticate` and errors.
32. [OAuth 2.0 for Browser-Based Apps — RFC 9700 / BCP](https://www.ietf.org/archive/id/draft-ietf-oauth-browser-based-apps-26.html): Browser flow/cookie/PKCE guidance (draft; verify current publication status before operational use).
33. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): retrieve pricing by Region/SKU/usage, not a substitute for benchmarks.

**Remember:** **AuthN** verifies **who is calling**, **AuthZ** decides **what they can call and on which data**, and **QPS/concurrency/quotas** determine **how much they can use and when to limit**. On Alibaba Cloud in 2026, prioritize **Cloud-native API Gateway**, apply **Consumer Authentication + Authorization** for B2B and **Global Authentication JWT/OIDC** for B2C where appropriate; always enforce **tenant/object checks in the backend**, layer **rate limits**, and distinguish **periodic business quotas** from **AI Gateway Token/Credits FinOps**. Good security also requires key rotation, auditing, WAF, private networking, and rollback—not just an enabled API Gateway policy.
