# Service and Service

In a multi-service architecture, **service-to-service authentication** is the process by which a receiving service verifies the identity of the calling service or workload. Even if both run inside the same data center, Kubernetes cluster, or private network, **a call between two services still crosses a trust boundary**. The receiving service must determine who the caller is, whether the proof is trustworthy, and which actions the caller is permitted to perform.

This lesson belongs to the **Trust boundary** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Knowledge of credentials, certificates, tokens, sessions, and identity federation applies directly to securing inter-service calls—while also defending against identity spoofing, endpoint phishing, replay, credential abuse, and over-privileged access. After this lesson, learners will be able to model trust boundaries, distinguish workload identity from user identity, select service authentication mechanisms, and design appropriate authorization flows.

## 1. What Is the Trust Boundary Between Two Services?

Suppose a learning platform has `learning-service` and `certificate-service`. When a user completes a course, `learning-service` calls `certificate-service` to issue a certificate.

- **Calling service** (*caller/client*) sends an HTTP/gRPC request claiming to be `learning-service`.
- **Receiving service** (*callee/resource server*) must verify that claim using verifiable evidence, such as an API-scoped access token or an mTLS client certificate.
- **Authorization policy** establishes that `learning-service` may request only permitted actions, such as issuing certificates for eligible profiles within approved tenants.
- **Business data** such as `learner_id`, `tenant_id`, or `course_id` in the body is not automatically trustworthy simply because a request arrived from a service with a familiar name.

Without checks, an attacker who compromises one container, exploits a network misconfiguration, or hijacks another service could send requests masquerading with another service's privileges.

### 1.1. Three Questions on Every Call

| Question | Check Layer | Example |
| --- | --- | --- |
| **Who is calling?** | Authentication (verifying service/workload identity). | Caller proves possession of the private key for identity `learning-service`, or holds a valid access token issued to that client. |
| **What is the caller allowed to do?** | Authorization (permissions by action, resource, tenant). | Allowed to issue certificates; not allowed to view billing data. |
| **Is the request trustworthy in the current context?** | Business, object-level, freshness, and abuse checks. | Learner has actually completed the course and the request has not been processed twice. |

**Internal networks, VPNs, source IPs, or DNS are not proof of workload identity.** They can serve as supplementary layers, but they do not replace credentials and receiver-side verification.

### 1.2. Service Identity Differs from User Identity

**User identity** represents a human using the system. **Workload identity / service identity** represents a process, service, or automated job. Examples:

| Entity | Identity | Possible Representations |
| --- | --- | --- |
| Logged-in learner | User identity | `user_id=usr-57`, account in tenant `t-8`. |
| Learning API | Workload identity | `spiffe://example.org/ns/learning/sa/learning` or client `learning-svc`. |
| Certificate API | Workload identity | `spiffe://example.org/ns/cert/sa/issuer` or resource `certificate-api`. |
| Scheduled certificate batch job | Workload identity | `certificate-batch` with dedicated privileges. |

A service can execute requests **on behalf of a user** or run **under its own service privileges**. These two cases must be distinguished during identity propagation and authorization checks.

## 2. Trust Flow Map

```mermaid
flowchart LR
    U["User"] -->|"Login: session or token"| G["API Gateway"]
    G -->|"Verified user principal"| L["Learning Service"]
    AS["Authorization Server / Workload IdP"] -->|"Issues access token or certificate"| L
    L -->|"mTLS + API-scoped access token"| C["Certificate Service"]
    C -->|"Queries with its own privileges"| DB[("Certificate Database")]
    C -->|"Result"| L
```

There are multiple boundaries in this flow, not just one:

1. **Client → gateway:** Must authenticate the user's session or token and guard against client-spoofed metadata.
2. **Gateway → learning-service:** `learning-service` must verify the identity forwarded by the gateway through a trusted internal mechanism; never accept arbitrary `X-User-Id` from the Internet.
3. **Learning-service → certificate-service:** `certificate-service` verifies the **calling service identity**, token/certificate, permission scope, tenant, and business preconditions.
4. **Certificate-service → database:** The database uses its own account/credentials with least privilege; this connection is also a trust boundary.
5. **IdP/authorization server → services:** Services trust only configured keys and issuers, validating token context or certificate lifecycles.

Service names are illustrative labels. Having “authenticated at the gateway” does not allow downstream components to skip necessary checks.

## 3. Establishing Trusted Service Identity

### 3.1. Every Workload Needs Its Own Identity and Credentials

A service identity should have:

- **A stable identifier within the trust domain:** e.g., client ID, service account identity, or SPIFFE ID; avoid equating identity with IP addresses or hostnames that change across deployments.
- **Credentials issued by a trusted authority:** private keys, short-lived certificates, signed service-account JWTs, or protected client authentication secrets.
- **Scoped usage:** which callers, environments, and tenants are accepted; never reuse production credentials in development.
- **Lifecycle:** issuance, renewal, rotation, revocation, and disabling when a service is decommissioned or compromised.

**Identity is not synonymous with hostname.** A service may run across multiple instances/IPs, while DNS names may point to proxies, load balancers, or misconfigured services. Receivers need cryptographic grounding or trusted authentication to know who the caller is.

### 3.2. Practical Ways to Provision Identity

| Mechanism | What Does the Service Prove? | What Must Be Checked? |
| --- | --- | --- |
| **mTLS with client certificate** | Control of the private key corresponding to an accepted client certificate. | Trust chain, identity inside certificate, validity period, issuance policy, privilege mapping, and revocation/re-issuance model. |
| **OAuth 2.0 client credentials** | Client authenticated with authorization server and received an access token with appropriate permissions. | Client authentication when requesting token; correct issuer, audience, expiration, and permissions at API. |
| **Workload/service-account JWT** | Presenting a token issued by a trusted workload identity system for a specific subject/audience. | Signature, `iss`, `sub`, `aud`, expiration, issuer/trust domain, and workload bindings. |
| **SPIFFE/SPIRE or service mesh identity** | Workload holds an infrastructure-issued certificate or identity document tied to workload identity. | Correct trust bundle, valid SPIFFE ID/SAN, caller allowlist policy, and trust domain boundaries. |
| **API key** | Caller presents a shared secret. | Entropy, secret protection, expiration, authorization, rotation, and abuse prevention. Not inherently cryptographic phishing/replay-resistant auth. |

A technical name alone does not guarantee safety. For example, a strongly signed JWT is still dangerous if the receiver accepts any issuer, skips `aud`, or omits authorization checks.

### 3.3. Never Pass Human Usernames/Passwords to Workloads

An automated process should never log in using an employee's personal account to call APIs. That is hard to revoke when the employee leaves, obscures accountability, and grants overly broad privileges.

Services need **dedicated workload identities** scoped to their tasks. If the system needs to know which human initiated an action, propagate **delegated user authorization context** via a secure mechanism rather than borrowing user credentials for indefinite service use.

## 4. First Mechanism: Mutual TLS (mTLS)

Standard TLS lets a client verify the server's identity via a server certificate. **Mutual TLS** requires both sides to verify each other's certificates, enabling the receiver to authenticate the client's identity at the **transport connection layer**.

```mermaid
sequenceDiagram
    participant A as Learning Service
    participant B as Certificate Service
    A->>B: Start TLS handshake
    B-->>A: Server certificate
    A->>A: Verify certificate/hostname/trust
    B-->>A: Request client certificate
    A->>B: Client certificate and proof of private key
    B->>B: Verify chain, identity, client policy
    Note over A,B: Protected TLS channel established after handshake
    A->>B: POST /certificates
    B->>B: Check permissions and business data
    B-->>A: Result
```

### 4.1. Key mTLS Verification Checks

- The client must verify the **server certificate**, matching hostname/SAN, and configured trust anchor. Never disable certificate verification “to make staging work.”
- The server verifies the **client certificate** is issued by a trusted authority, is currently valid, matches usage policies, and binds to an allowed identity.
- Map certificates to workload identities via standardized fields such as SPIFFE URI SAN; do not blindly trust arbitrary `Common Name` or email fields.
- Configure allowed trust domains/CAs. If an accepted CA issues certificates for multiple workloads, still enforce **specific identity** and permission checks rather than granting equal access to every certificate from that CA.
- Manage issuance, private keys, short lifetimes, and rotation. Certificate revocation follows different models: CRL/OCSP where applicable, or short-lived certificates combined with issuance/renewal controls.
- mTLS identifies the **peer connection/workload**, not every endpoint or record-level permission.

If TLS **terminates at a gateway/proxy**, backend services may see only the gateway as the TLS peer. Using the original client's identity requires a **trusted proxy identity-forwarding and protection mechanism**; never trust headers carrying certificates or caller IDs that external clients could inject.

### 4.2. When Is mTLS Sufficient?

mTLS can suffice for **transport-level workload authentication** when the receiver enforces explicit authorization policies on the proven identity. However, many systems also require **access tokens** to represent scopes, resource audiences, user contexts, or transactions. Combining mTLS and access tokens strengthens control, provided each mechanism's decision role is clearly defined.

## 5. Second Mechanism: OAuth 2.0 Client Credentials

With the OAuth 2.0 **client credentials grant**, a confidential client uses its own identity/credentials to request an **access token** from an authorization server to call a resource server. This is a common choice for services running **without direct user involvement**.

```mermaid
sequenceDiagram
    participant A as Learning Service
    participant AS as Authorization Server
    participant B as Certificate API
    A->>AS: Request token using client credentials
    AS->>AS: Authenticate client and evaluate permitted grants
    AS-->>A: Access token for certificate-api
    A->>B: Request with access token over TLS
    B->>B: Verify token, audience, scope, permission status
    B-->>A: API response
```

Illustrative token request (parameters and client auth method depend on the authorization server):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=certificate.issue
```

**Client authentication** must be performed using an agreed, protected mechanism such as mTLS or private key JWT; credentials are intentionally omitted from the HTTP snippet above. Never place real `client_secret` values in source code, query strings, or logs.

Suppose the authorization server issues a JWT access token with these claims:

```json
{
  "iss": "https://auth.example.org",
  "sub": "learning-svc",
  "aud": "certificate-api",
  "scope": "certificate.issue",
  "iat": 1795000000,
  "exp": 1795000300
}
```

These values are illustrative, not real tokens. An access token **does not grant unrestricted authority**: the Certificate API must validate token provenance/purpose and decide permissions against actual resources.

### 5.1. Validating Access Tokens at the Resource Server

For JWT access tokens accepted by a configured resource server, foundational checks include:

1. Accept only permitted formats and signing algorithms; use a trusted validation library and keys fetched from the **configured issuer**.
2. Verify signature, matching key, exact `iss`, and that `aud` contains the resource identifier of **this receiving API**.
3. Check `exp`, `nbf` if present, bounded clock skew, and other mandatory claims per the token contract.
4. Validate client/subject identity and required scopes/permissions; never infer from a bare `sub` string that the caller may access all data.
5. If the token is **sender-constrained**, verify the corresponding binding proof (mTLS or DPoP).
6. Check tenant, object-level permissions, and business rules; consider requiring fresh authorization state when permissions change dynamically.

If the access token is an **opaque token**, the API should use an authorized introspection/validation mechanism rather than attempting to decode it as a JWT. **OIDC ID tokens intended for client authentication** must never be repurposed as access tokens to call other APIs.

Pseudocode:

```text
authorizeServiceRequest(request):
    token = extractBearerAccessToken(request)
    claims = verifyAccessTokenForThisApi(
        token,
        trustedIssuer = "https://auth.example.org",
        expectedAudience = "certificate-api",
        acceptedAlgorithms = configuredAllowlist
    )

    require claims.subject is an allowed workload identity
    require hasScope(claims, "certificate.issue")
    require callerWorkloadIsActive(claims.subject)
    require request.tenantId is permitted for this workload
    require canIssueCertificateFor(request.learnerId, request.courseId)

    return performIssuanceIdempotently(request)
```

Pseudocode cannot replace full bearer validation, token binding, or application authorization policies. Use tested libraries and configure issuer, audience, key rotation, and claim requirements accurately.

### 5.2. Scope and Audience Solve Two Different Problems

- **Audience (`aud`):** specifies **which API/resource** the token is intended for. A token issued for `learning-api` must not be accepted by `certificate-api`.
- **Scope/permissions:** specifies **which set of actions** the authorized party may request at that resource—for instance `certificate.issue`, not all system privileges.
- **Object checks:** holding `certificate.issue` does not automatically authorize issuing certificates for any learner or tenant. Those rules are enforced by the API and business logic.

Because bearer access tokens can be **reused by any party holding them**, protect tokens carefully and consider sender-constrained tokens in high-risk environments.

## 6. Services Acting on Behalf of Users: Never Confuse the Principal

There are two distinct patterns:

1. **App-only / machine-to-machine:** A scheduled sync job. The caller proves `learning-svc` and the API grants only service-level permissions.
2. **On-behalf-of / delegated access:** User An clicks “Issue Certificate.” `learning-service` calls the Certificate API on behalf of An. The API may need to know the **initiator**, the **calling service**, the **delegated permissions**, and the **tenant**.

If the service simply forwards `user_id=An` in JSON without protected proof, the Certificate API cannot tell whether An truly authorized the action or the service merely asserted it.

```mermaid
flowchart TD
    U["Authenticated User An"] --> L["Learning Service"]
    L --> T{"Which call pattern applies?"}
    T -->|"Background task"| S["Service app-only token"]
    T -->|"Action by An"| D["Appropriate delegated token / token exchange"]
    S --> C["Certificate API: check service permissions"]
    D --> E["Certificate API: check caller + user + tenant permissions"]
```

Design options may include:

- **Token delegation / token exchange** supported by the IdP: a token targeted at the Certificate API conveying the subject and/or authorized actor with proper scope.
- **A trusted centralized authorization layer** issuing short-lived, signed internal assertions bound to caller, resource, and transaction.
- **Verified app-only business workflow** if the operation does not require user permissions at the Certificate API; even then, verify issuance eligibility and record the initiator from a trusted source.

Never blindly forward **arbitrary** user bearer tokens across services. Frontend tokens typically carry different audiences; forwarding them across boundaries risks token leakage, **confused deputy** vulnerabilities (a service tricked into exercising privileges the caller lacks), or turning intermediary services into overly privileged actors.

### 6.1. Confused Deputy in Service-to-Service Calls

Suppose `report-service` holds privileges to read reports across all tenants. A lower-privilege service calls:

```http
GET /internal/reports?tenant_id=tenant-other HTTP/1.1
Host: report.internal.example.org
```

If `report-service` verifies only that the caller is “a service with a valid internal token” without checking **which tenants the caller is allowed to query**, it lends its broad privileges to an unauthorized request.

Authorization must bind **caller identity, scope, tenant, target object, and business justification**. Never blindly trust an upstream-supplied `tenant_id`, and never share a single superuser identity across all services.

## 7. Replay, Token Theft, and Attacks on Service Boundaries

### 7.1. Bearer Token Replay

Standard bearer access tokens are designed to be usable **multiple times within their lifetime**. Consequently, every reuse of a token cannot automatically be treated as malicious replay or rejected on the second use via `jti`.

To limit **stolen tokens being replayed by unauthorized parties**, combine:

- TLS in transit; never pass tokens in URLs, logs, tracing, crash dumps, or public channels.
- Short lifetimes, minimal audience/scope, rotation, and revocation handling when needed.
- **Sender-constrained** tokens such as mTLS-bound access tokens or DPoP where supported by architecture and authorization server; the API must verify key-holder proof.
- Nonces/challenges, idempotency keys, or **single-use transaction identifiers for sensitive actions** according to business context.
- Rate limiting, anomaly detection, and preventing duplicate requests from issuing a certificate twice.

**DPoP** uses a per-request signed proof containing the HTTP method, URL, timestamp, proof identifier, and access token binding. The API must actually verify the proof, the token-bound key, and proof replay protection. Simply seeing a `DPoP` header is not enough.

### 7.2. Endpoint Spoofing or Credential Leakage

An attacker can trick a service into calling a spoofed host, untrusted endpoint, or client-controlled URL, causing the service to leak its token. Required defenses:

- Services must verify server certificates, hostnames, and trust anchors; never disable TLS verification.
- Send credentials only to **configured/allowlisted endpoints**, controlling redirects and proxies.
- Protect outbound calls against **SSRF** and never attach `Authorization` headers to arbitrary URLs.
- Use **distinct audience-scoped tokens** so credentials leaked to Service A have no value at Service B.
- Restrict workload egress and permissions to contain blast radius on compromise.

### 7.3. Compromised or Misbehaving Callers

Even valid mTLS or JWTs do not guarantee the caller's code is behaving correctly. A compromised container can still use real credentials to send malicious requests. Therefore, the resource server must retain business controls, input validation, quotas, and auditing. **Authentication identifies the caller; it does not replace authorization or abuse controls.**

## 8. Reverse Proxies, Gateways, and Service Meshes

A request may traverse ingress, gateways, sidecars, and proxies before reaching application code. To preserve trust boundaries, define **who performs which check and who is authorized to propagate verified identity**.

| Pattern | Typical Verification Point | Risk If Misunderstood |
| --- | --- | --- |
| Gateway verifies token then forwards identity | Gateway checks token at edge; backend receives protected assertion/headers over internal trust relationship. | Client injects `X-User-Id` if gateway fails to strip headers or backend allows direct access. |
| mTLS between service mesh sidecars | Sidecar authenticates workload peers; mesh policy governs service-to-service reachability. | App assumes “mTLS is on” means every endpoint or object is permitted. |
| mTLS terminates at ingress | Ingress verifies client cert; backend sees ingress as peer connection. | Backend trusts client certificates stuffed into client-controlled headers. |
| API validates JWT directly | API verifies issuer, audience, signature, scope, account, and tenant. | Services drift in configuration; some may accept wrong audience or issuer. |

If relying on internal headers like `X-Authenticated-Service` or `X-User-Id`, accept them only over authenticated network paths, strip all client-supplied values before the gateway writes new ones, protect the proxy → backend link, and block bypass paths. When stronger application-layer guarantees are required, use signed/context-bound assertions instead of unprotected headers.

**A service mesh can provide workload identity and mTLS**, but **it does not automatically enforce** row-level permissions, user role checks, or business authorization on request bodies.

## 9. Credential Lifecycle, State, and Operations

Service-to-service security depends on **maintaining trust post-deployment**, not just succeeding on the first handshake.

### 9.1. Provisioning and Managing Secrets/Keys

- Bind identities to real workloads via trusted provisioning (orchestrator, workload IdP, PKI, service mesh).
- Prefer short-lived credentials with controlled automated renewal; protect private keys in appropriate secret stores or hardware.
- Never hardcode private keys, tokens, or client secrets in repositories, images, logs, public environment variables, or dashboards.
- Enforce least privilege per environment and service; never share one credential across all apps.
- Rotate keys/certificates with overlap windows to avoid downtime, and maintain revocation procedures for compromise.

### 9.2. Privilege Changes or Disabling Workloads

With self-contained access tokens, revoking a client's permissions at the authorization server **does not necessarily invalidate already-issued tokens immediately**. Short TTLs, introspection, revocation lists, or fresh authorization checks at the resource server may be needed for sensitive operations.

With short-lived certificates, already-issued credentials remain valid until expiration, revocation via available infrastructure mechanisms, or trust changes. Never promise “instant revocation” unless the underlying technical mechanisms support it.

### 9.3. Observability and Auditing

Logs should capture the **verified caller identity**, resource server, method, 401/403 outcomes, relevant tenant, request/correlation ID, and authorization decisions where needed. Never log access tokens, private keys, full `Authorization` headers, OTPs, or unnecessary personal data.

Key signals to watch include requests from unknown workloads, wrong-`aud` tokens, expired certificates, spikes in 401/403 responses, abnormal call rates, cross-tenant attempts, and anomalous post-deployment activity.

## 10. Reference Design: `learning-service` Calling `certificate-service`

### 10.1. Functional and Security Requirements

A learning platform wants `learning-service` to call `certificate-service` to issue a certificate when a learner finishes a course.

| Goal | Reference Design |
| --- | --- |
| Caller identity | `learning-service` has its own workload identity issued by a trusted authority. |
| Channel protection | TLS; optionally mTLS if peer authentication is required and supported by infrastructure. |
| API permissions | Token with `aud=certificate-api`, scope `certificate.issue`, or equivalent policy bound to mTLS identity. |
| Tenant scope | Derive tenant from trusted context and verify caller permissions for that tenant. |
| Business conditions | Verify learner genuinely met completion criteria; validate certificate type and course. |
| Duplicate execution guard | Use an idempotency key tied to the issuance transaction, or uniqueness constraints per policy. |
| Logging | Record verified service caller, initiator if any, resource, tenant, and decision; do not log tokens. |
| Revocation | Provide mechanisms to disable token issuance or API policies and manage active credentials. |

### 10.2. Per-Request Analysis

Suppose the caller sends:

```http
POST /v1/certificates HTTP/1.1
Host: certificate-api.internal.example.org
Authorization: Bearer <access-token-for-certificate-api>
Content-Type: application/json
Idempotency-Key: issue-t8-usr57-course9

{
  "tenant_id": "t-8",
  "learner_id": "usr-57",
  "course_id": "course-9"
}
```

`<access-token-for-certificate-api>` is a placeholder, not an actual token.

The resource server must:

1. **Authenticate transport and access token:** Verify issuer, audience, expiration, signature/or introspection; when using mTLS, verify peer identity.
2. **Check caller permissions:** Caller must hold `certificate.issue`, be active, and be allowed to call this endpoint per policy.
3. **Validate tenant context:** Do not blindly trust `tenant_id` in the body; verify caller permissions in that tenant and that the account/learner belongs to it.
4. **Verify certificate issuance criteria:** Course completion source must be trusted; if real-world identity verification is required for the certificate, require corresponding identity assurance results.
5. **Prevent duplicate issuance:** Enforce idempotency inside a transaction so concurrent requests do not create duplicate certificates against policy.
6. **Record audit logs:** Log caller, tenant, learner, result, and correlation ID. Never log bearer tokens, secrets, or full sensitive profiles.

A **401 Unauthorized** response typically indicates missing or invalid authentication proof per the API protocol; **403 Forbidden** typically indicates the caller is authenticated but lacks required permissions. Avoid returning internal token/key details or leaking resource existence when that creates enumeration risks.

### 10.3. Trust Boundary Failure Tests

| Test | Expected Result |
| --- | --- |
| Token from unknown issuer or invalid signature | Rejected before business processing. |
| Valid token with `aud=learning-api` | Certificate API rejects for wrong audience. |
| Valid caller lacking `certificate.issue` | Denied permission to issue certificate. |
| Caller has scope but submits another organization's `tenant_id` | Denied for out-of-scope tenant. |
| Expired token | Rejected; never ignore expiration because request is internal. |
| Caller injects `X-User-Id: admin` | Does not alter the authenticated principal. |
| Same issuance request sent concurrently twice | Operation is idempotent per policy; no unintended duplicate issuance. |
| Revoked service key/certificate | Rejected according to infrastructure revocation/trust updates and real lifetime. |
| Suspended user while service still submits request on their behalf | Check user status and certificate eligibility, not caller alone. |

## 11. Service-to-Service Protection Checklist

- [ ] Diagram all service call paths, TLS termination points, and identity/authorization verification points.
- [ ] Define **dedicated workload identities** and trusted issuance sources per service and environment.
- [ ] Never treat internal networks, IPs, DNS, hostnames, or self-asserted headers as sufficient authentication proof.
- [ ] Protect channels with TLS; for mTLS, check certificate chains, peer identity, trust domains, and access policies.
- [ ] For access tokens, verify **issuer, signature/introspection, audience, expiration, scope, subject**, and token binding where present.
- [ ] Distinguish **app-only callers** from **user-delegated callers**; never use ID tokens as access tokens or blindly forward tokens.
- [ ] Evaluate permissions by endpoint, object, tenant, user context, and business preconditions.
- [ ] Enforce defenses against token theft, replay for appropriate transactions, rate limits, and idempotency.
- [ ] Prevent callers from forcing privileged services to act on arbitrary tenants or resources (*confused deputy*).
- [ ] Bind gateway/mesh identity headers to authenticated channels and restrict direct backend paths.
- [ ] Manage secrets, key/certificate rotation, expiration, lost credentials, and privilege revocation.
- [ ] Audit authentication/authorization decisions without logging tokens or private keys.
- [ ] Test wrong audience, wrong issuer, cross-tenant, expired tokens, disabled services, and duplicate requests.

## 12. Self-Check Questions

**1. Why must two services running inside the same private network still authenticate each other?**  
Because network location does not prove workload identity. A compromised instance, misrouted traffic, or missing network segmentation can still reach internal endpoints.

**2. If mTLS is enabled, can authorization checks in the API be skipped?**  
No. mTLS authenticates the peer and protects the channel; the API must still decide which actions that workload may perform, and on which tenants and objects.

**3. Can a Learning API token be used to call the Certificate API if its signature is valid?**  
No, if the token was issued for a different audience. The Certificate API must verify `aud` and reject tokens intended for other resources.

**4. Whose identity does a client credentials access token represent?**  
Typically the client/workload granted app-only permissions; it does not prove a user actively authorized the current transaction.

**5. Why is client-sent `X-User-Id` untrusted even when passing through a gateway?**  
Because clients can forge it. The gateway must strip client headers, authenticate the user, and attach fresh assertions/headers over a protected link where the backend validates the true source.

**6. Why is sending the same bearer token twice not necessarily malicious replay?**  
Standard bearer tokens are reusable within their validity window. Mitigating stolen-token reuse requires protecting tokens, sender constraining, or transaction-specific controls.

**7. Can a service granted the `certificate.issue` scope issue certificates for any tenant?**  
No. Scope specifies the action category; the API must still verify the caller is permitted to act on that specific tenant, learner, course, and business conditions.

**8. Why are revocation mechanisms or short lifetimes necessary even when credentials were issued legitimately?**  
Because a workload can be compromised, change responsibilities, or be decommissioned. Issued credentials may remain usable until expiration or revocation by deployed infrastructure mechanisms.

**Takeaway:** The **service → service** boundary requires verifying workload identity, scoping privileges by audience/scope/tenant/resource, and protecting credentials across their entire lifecycle. Authenticating with mTLS, tokens, or certificates is only the starting point; every service must retain control over which actions callers may perform, even behind a gateway or service mesh.
