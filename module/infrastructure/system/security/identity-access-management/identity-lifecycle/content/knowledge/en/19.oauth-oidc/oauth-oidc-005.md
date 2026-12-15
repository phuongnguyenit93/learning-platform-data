# Resource Servers in OAuth 2.0 and OIDC: Protecting APIs and Enforcing Access Permissions

> **Chapter:** OAuth and OIDC  
> **Lesson:** Resource Server  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management under **Joiner–Mover–Leaver (JML)**, from identity verification and account creation to granting, adjusting, and revoking permissions. Content connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

## 1. What Is a Resource Server?

Suppose employee Mai logs into an invoice management application. Mai sees the web UI and wants to load the list of invoices for the Hanoi branch. The browser or application backend may call the API `GET /invoices`. To serve the request, the API must answer at least two questions:

1. Does the request carry **valid authorization proof intended for this API**?
2. Is the subject in that proof **permitted to view the specific invoices being requested**?

In **OAuth 2.0**, a *Resource Server (RS)* is a server hosting or providing **protected resources**, capable of receiving and validating access tokens to process requests appropriately. In practice, an RS is typically an HTTP API, though the concept is not limited to a single type of software.

**A resource server is not the default place to verify passwords, mint ID tokens, register users, or issue access tokens.** Those responsibilities belong to other components, such as the Authorization Server (AS), Identity Provider (IdP), or IAM/provisioning system, depending on architecture.

Example:

- `billing-api` is an RS serving invoices.
- `reporting-api` is an RS serving reports.
- The Authorization Server issues access tokens to clients permitted to call the API.
- The RS validates tokens for **correct issuer, audience, token type, lifetime, and usage constraints**, then evaluates **permissions on the actual action and resource**.

A valid token is only an input to the decision. Not every token with a valid signature is permitted to call every API, and not every user with `invoice.read` may view all invoices.

## 2. Distinguishing Resource Server from Other OAuth/OIDC Components

| Component | Primary Responsibility | Do Not Confuse With |
|---|---|---|
| **Resource Owner** | Entity authorized to permit resource access under the OAuth model | Not always the party directly calling the API |
| **Client** | Application requesting or using tokens to access the RS | Not automatically the Resource Owner |
| **Authorization Server (AS)** | Authenticates clients/conditions as needed, processes authorization grants, issues tokens | Not automatically the API storing all business data |
| **Identity Provider (IdP)** | Authenticates identities and delivers authentication results, typically via OIDC/SAML | Does not replace permission checks on individual invoices |
| **OpenID Connect Relying Party (RP)** | Client using OIDC to authenticate users | Must not use ID tokens as API access tokens |
| **Resource Server (RS)** | Receives access tokens and protects endpoints/data | Does not self-issue tokens merely by validating JWTs |
| **Identity Governance / Provisioning** | Manages users, groups, roles, and permissions per JML, possibly using SCIM/APIs | Not the OAuth protocol for calling resources |
| **Policy Decision Point / Policy Enforcement Point** | Makes / enforces authorization decisions; may sit in the API, gateway, or policy service | Not necessarily two separate products |

In OIDC, an Authorization Server supporting OIDC also acts as an **OpenID Provider (OP)** when emitting protocol authentication details. Yet an RS may serve APIs that do not use OIDC at all, such as APIs invoked via OAuth Client Credentials.

### 2.1. OAuth Primarily Solves Authorization; OIDC Adds Identity

- **OAuth 2.0:** defines an authorization framework for a client to obtain and use access tokens to call resources within granted scopes.
- **OIDC:** an identity layer built on OAuth 2.0, adding ID tokens and user authentication rules.
- **RS:** primarily cares about **access tokens** and API access policies; it should not accept OIDC ID tokens in place of access tokens.

OAuth does not by itself prove a user completed MFA to a desired level. If an API decision requires authentication context, there must be a trusted contract regarding the source and how that data is conveyed/checked, rather than reading an arbitrary browser-supplied field.

## 3. Flow of Accessing a Resource Server

Suppose a CRM application has client `crm-web`, Authorization Server `login.corp.example`, and API `crm-api`.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client / CRM Web
    participant AS as Authorization Server / IdP
    participant RS as Resource Server / CRM API
    U->>C: Open CRM and request to view tickets
    C->>AS: Initiate supported OAuth/OIDC flow
    AS->>U: Authenticate and evaluate access conditions
    U-->>AS: Complete required method
    AS-->>C: Authorization result
    C->>AS: Exchange authorization code with appropriate proof
    AS-->>C: Access token for CRM API
    C->>RS: GET /tickets with access token
    RS->>RS: Validate token, audience, lifetime, and policy
    RS->>RS: Check permissions per ticket/tenant
    RS-->>C: 200 authorized data or 401/403
~~~

This is a simplified **Authorization Code Flow**; in public deployments, PKCE and other flow protections must follow appropriate configuration. Tokens may be stored and sent by a backend-for-frontend (BFF) instead of directly by the browser, depending on architecture.

### 3.1. Client Credentials Flow

An RS does not always serve requests on behalf of a user. A scheduled application `invoice-sync` can use the **Client Credentials Grant** to request a token with machine-to-machine permissions. The AS issues a token to the client/workload per trust and policy; the RS must recognize this as an **application principal** rather than assuming an employee is operating.

~~~mermaid
sequenceDiagram
    participant W as Workload / Invoice Sync
    participant AS as Authorization Server
    participant RS as Resource Server
    W->>AS: Token request with valid client authentication
    AS->>AS: Validate client, scopes, audience, and policy
    AS-->>W: Access token for billing-api
    W->>RS: GET /export with access token
    RS->>RS: Validate token and app-only permissions
    RS-->>W: Scoped data or denial
~~~

Do not use an employee's personal account and interactive OTP/MFA for automated jobs. Workloads should have dedicated principals, credentials/trusts, owners, and lifecycles.

## 4. What Token Types Does a Resource Server Receive?

### 4.1. Access Token

An **access token** is the credential presented by a client to an RS when accessing protected resources. The AS defines the format and verification rules; the RS must rely on a formal integration contract.

Tokens may be:

- **Opaque/reference token:** a string without self-decoding meaning at the RS; the RS typically uses token introspection or an established validation mechanism.
- **JWT access token:** a signed token containing claims validated by the RS against an AS profile/contract.
- **Sender-constrained token:** a token bound to a client key/certificate such as DPoP or mutual TLS, if supported by both AS and RS.

Never assume a three-segment dot-separated string is **automatically trustworthy**. Tokens must be thoroughly validated and of the right type.

### 4.2. ID Token in OIDC

An **ID token** proves a user authentication event for a designated OIDC client/RP. Its audience is typically the **client ID**. An RS must not accept an ID token for calling an API merely because it carries a signature from the same IdP.

| Token Type | Primary Recipient | Purpose |
|---|---|---|
| **ID token** | OIDC client/RP | User authentication info and result |
| **Access token** | Resource Server/API with matching audience | Authorization to access protected resources |
| **Refresh token** | Client interacting with Authorization Server per policy | Obtain new access tokens; normally not sent to RS |

The API must reject misused ID tokens, even if they contain email, username, or groups.

### 4.3. Access Tokens Need Not Be JWTs

OAuth 2.0 does not require every access token to use the JWT format. Some platforms use reference tokens; that is not a design flaw. What matters is that the RS has a reliable way to **confirm validity, intended purpose, subject, permissions, and status**.

## 5. Bearer Tokens and Protecting Tokens in Transit

With a **bearer token**, any party possessing a valid token can use it within policy until it expires or is revoked, unless additional binding measures apply.

Simple HTTP example:

~~~http
GET /v1/invoices/INV-2048 HTTP/1.1
Host: billing-api.example
Authorization: Bearer <access-token>
Accept: application/json
~~~

`<access-token>` is a placeholder, not a real token. Requests must use **HTTPS/TLS** and appropriate safeguards; never place tokens in URL query parameters to avoid exposure in logs, browser history, or referrer headers.

Principles:

- Never log raw tokens in logs, exceptions, traces, analytics, or error screenshots.
- Never issue tokens to unauthorized clients or wrong audiences.
- Restrict token scopes, lifetimes, and permissions to need.
- Never arbitrarily pass an access token downstream merely because services are “internal.”
- Never rely on Base64 decoding a JWT to conclude a token is verified.
- When using sender-constrained tokens, the RS must also verify **proof of key possession** per profile, not just the access token signature.

### 5.1. Do Not Accept Tokens from Uncontrolled Locations

For HTTP bearer transport, the `Authorization: Bearer` header is the common choice. Avoid arbitrarily accepting tokens simultaneously from headers, cookies, URLs, and body fields, which makes token precedence ambiguous and increases leakage risk.

If a gateway or BFF forwards identity to a backend, redesign the trust boundary: the backend trusts only **information verified by the gateway over a protected internal channel**, never an `X-User-Role: admin` header set by an Internet client.

## 6. JWT Access Tokens: What Must a Resource Server Verify?

Suppose an Authorization Server issues a **JWT access token** under an explicit contract/profile. Illustrative payload:

~~~json
{
  "iss": "https://login.corp.example/tenant-a",
  "sub": "employee-1042",
  "aud": "https://api.corp.example/billing",
  "exp": 1795400400,
  "iat": 1795400100,
  "nbf": 1795400100,
  "jti": "jwt-access-2026-2048",
  "client_id": "billing-web",
  "scope": "invoice.read invoice.approve",
  "tenant_id": "tenant-a"
}
~~~

This is **mock** data explaining claims, not a valid access token, nor does it represent all mandatory claims of any specific profile.

### 6.1. Minimum Verification Checklist

1. **Signature algorithm:** accept only algorithms configured by the AS and RS for that token type; reject `alg=none` or unexpected algorithms.
2. **Signature:** verify with a trusted key distributed via configuration/metadata/JWKS of an approved issuer; never trust an arbitrary key URL directed by the input token.
3. **Issuer (`iss`):** match an allowed issuer for the right environment/tenant. Sharing a vendor does not make every tenant trustworthy.
4. **Audience (`aud`):** must contain the matching RS/API identifier per contract; reject tokens issued for other APIs.
5. **Lifetime (`exp`, `nbf`, and time rules):** token is within its valid window, allowing only bounded clock skew.
6. **Token type/profile:** distinguish JWT access tokens from ID tokens or JWTs used for other purposes; if `typ` is present, interpret only per approved profile.
7. **Subject and client:** interpret `sub`, `client_id`, or equivalent claims per issuer semantics, distinguishing delegated users from app-only.
8. **Scopes/permissions:** use only verified claims with contracted semantics matching the action.
9. **Tenant/resource constraints:** validate tenant, region, owner, and conditions on the requested resource.
10. **Token binding:** if sender-constrained, verify DPoP/mTLS proof or certificate per configured mechanism.

**Not all illustrative claims are mandatory in every access token**, and some systems use `scp`, `roles`, or custom claims instead of `scope`. Never assume one provider's claim semantics apply to another.

### 6.2. Guard Against Token Substitution and Algorithm Confusion

A system may use the same IdP to issue ID tokens to web clients and access tokens to APIs. If an RS validates signatures while skipping audience checks, a token meant for another client can be misused. This is **token substitution**.

Similarly, an RS must never let token-carried `alg`, `kid`, `jku`, or arbitrary URLs control trusted key selection without safeguards. JWKS must come from verified issuer configuration, with policies for rotation, caching, and handling unrecognized keys.

### 6.3. Distinguish `sub` in User vs. App-Only Tokens

In delegated user access, `sub` can identify a user per issuer. In client credentials, depending on the authorization server/profile, `sub` may represent a client or technical principal. **Never assume `sub` is always an employee ID**.

To avoid mis-granting permissions, an API should clearly define:

- Which tokens carry an AS-confirmed user context?
- Which tokens are app-only?
- Which scopes/roles belong to users and which belong to workloads?
- Is impersonation/delegation allowed, and is there separate authorization evidence?

Never use email or display name as an identity key for database permission checks.

## 7. Opaque Tokens and Token Introspection

With **opaque access tokens**, an RS typically cannot verify them locally via JWT signatures. It must use **token introspection** or a verification channel supported and configured by the authorization server.

In introspection (e.g., OAuth 2.0 Token Introspection), the RS authenticates to the AS via an approved mechanism, queries token status, and receives relevant info.

**Illustrative** introspection response example:

~~~json
{
  "active": true,
  "client_id": "billing-web",
  "sub": "employee-1042",
  "scope": "invoice.read",
  "aud": "https://api.corp.example/billing",
  "iss": "https://login.corp.example/tenant-a",
  "exp": 1795400400
}
~~~

Never treat `active=true` as blanket permission for every operation. The RS must still verify audience, scope, tenant, user/account state, or required contract conditions, and enforce resource authorization.

### 7.1. Introspection Responses Are Not Client Input

The RS trusts only responses from the configured introspection endpoint over a protected channel with proper **client authentication/authorization**. Never allow callers to submit `{"active":true}` JSON or choose arbitrary introspection endpoints.

### 7.2. Caching and Revocation Limits

Introspection may require a network request per call or bounded result caching. This creates trade-offs:

- **No cache:** reflects status updates faster but increases latency/network dependency.
- **Short-TTL cache:** reduces load, though a revoked token can remain accepted until cache TTL expires.
- **Overly long cache:** widens the residual access window after Mover/Leaver.

Caching decisions should weigh resource risk, token lifetime, AS contract, and incident handling. When introspection is unavailable, sensitive APIs must not default to permitting unverified tokens (*fail-open*).

### 7.3. Offline JWT Verification Also Has Limits

JWTs can be validated locally by an RS without querying the AS per request. However, a valid signature and `exp` **do not reveal** whether a user just left or had permissions revoked, unless the RS employs additional status checks, revocation lists, short-lived tokens, or appropriate re-evaluation policies.

**JWT vs. opaque token is not a contest over “which is absolutely secure.”** The choice must pair with strategies for revocation, sessions, latency, caching, and authorization rules.

## 8. Sender-Constrained Access Tokens: DPoP and Mutual TLS

Bearer tokens risk replay if stolen. Some architectures support **sender-constrained tokens**: tokens bound to proof that the client possesses a key.

### 8.1. DPoP (Demonstrating Proof of Possession)

With DPoP, the client creates a JWT-formatted proof signed with its private key and sends it alongside the request. The access token can include binding metadata to the public key, such as `cnf.jkt`, per the profile contract.

The resource server must perform appropriate checks:

- The DPoP proof signature matches the public key published inside the proof.
- The access token is bound to the matching public key/thumbprint.
- HTTP method and target URI match the values inside the proof.
- Timestamps, proof identifiers, and replay protections (e.g., `jti`, `iat`, `nonce` when applicable).
- Access token binding to the proof per profile requirements (such as `ath` when required).

**Merely seeing a `DPoP` header is insufficient** to claim proof-of-possession. The full relationship among proof, access token, and request must be verified.

### 8.2. Mutual TLS (mTLS)

With mTLS sender-constrained access tokens, tokens can bind to a client certificate per profile, such as `cnf.x5t#S256` confirmation info. The RS must verify the mTLS connection/certificate and its binding to the token.

If TLS terminates at a reverse proxy, design a **trusted internal channel** to pass certificate evidence to the RS rather than trusting certificate headers supplied by Internet clients. Support for mTLS across gateways, meshes, and apps must be verified per deployment.

### 8.3. Extra Protection Does Not Replace Authorization

Sender-constrained tokens mitigate certain stolen-token replay risks. They **do not** elevate a client to admin, fix IDOR/BOLA bugs, or revoke stale permissions. Scopes, tenants, roles, and resource permissions still must be checked.

## 9. Scopes, Roles, and Per-Object Permissions

Resource servers must distinguish **authorization scopes on an access token** from **business permissions on real resources**.

For example, `invoice.read` indicates the client is allowed to invoke invoice-reading functionality per policy. It **does not prove** the user may read invoices of every branch or every customer.

| Control Layer | Question | Example |
|---|---|---|
| Token validity | Is the credential valid for this API? | `iss`, signature, `aud`, `exp` |
| Coarse-grained scope | May the client/token invoke this category of function? | `invoice.read` |
| RBAC | Does the principal hold the required business role? | `billing.viewer` |
| ABAC | Do subject, object, action, and environment attributes align? | `principal.region == invoice.region` |
| Object-level authorization | Is the user/client permitted for the **specific invoice**? | `invoice.tenantId == principal.tenantId` |
| SoD / transaction controls | Is there a conflict between creation and approval? | Cannot approve own created payment |
| Auth assurance / step-up | Does the operation require strong/recent MFA? | Approving sensitive disbursements |
| Device / context | Do device, network, or risk signals satisfy policy? | Managed + compliant if policy requires |

A token carrying `scope=invoice.read` is not sufficient to fetch `/invoices/{id}` if the object belongs to another tenant. Skipping object-level checks creates **Broken Object Level Authorization (BOLA/IDOR)** risks.

### 9.1. Enforcing Authorization at the RS or Appropriate Trust Layer

A gateway can handle initial token and scope checks; however, the RS must still ensure **permissions on the specific resource** are enforced. If policies reside in a centralized service, the RS must pass sufficient context and receive trusted decisions rather than assuming the gateway knows every business detail.

### 9.2. Scope Does Not Equal Consent for All Data

In OAuth, a grant/consent for a client and policy does not create access rights to a record forbidden by the resource owner or business unit. APIs must combine token scopes with entitlements, ownership, and organizational constraints.

## 10. Example Request Handling at a Resource Server

Suppose an API exposes `GET /v1/invoices/{invoiceId}`. We need to validate the token and authorize access to the requested invoice.

~~~text
function getInvoice(request):
    token = extractExpectedAccessToken(request)

    proof = verifyTokenWithConfiguredIssuer(token)

    if not proof.valid:
        return HTTP_401_UNAUTHORIZED

    if not proof.isAccessTokenFor("billing-api"):
        return HTTP_401_UNAUTHORIZED

    if not proof.scopeAllows("invoice.read"):
        return HTTP_403_FORBIDDEN

    principal = resolveTrustedPrincipal(proof)
    if not principal.isActive:
        return HTTP_403_FORBIDDEN

    invoice = loadInvoiceFromProtectedStore(request.invoiceId)
    if invoice is NONE:
        return HTTP_404_NOT_FOUND

    if invoice.tenantId != principal.tenantId:
        return DENY_WITH_NON_DISCLOSING_RESPONSE

    if not policyAllows(principal, "invoice.read", invoice, request.context):
        return HTTP_403_FORBIDDEN

    return HTTP_200_WITH_ALLOWED_INVOICE_FIELDS(invoice)
~~~

This is **training pseudocode**, not production code. In practice:

- Do not return object data before checking tenant/owner.
- Never trust client-supplied `tenantId` or `role` without verifying against a trusted source.
- For out-of-bounds resources, 404 may be used to avoid disclosing existence per policy, provided responses are consistent and resist error/timing inference.
- High-privilege actions may require fresher state than token claims or additional authentication.
- Checking DPoP/mTLS proofs, token types, and session details must occur inside `verifyTokenWithConfiguredIssuer` per the real contract.

### 10.1. Why Check Every Request?

Attackers can bypass the web UI and call APIs directly. Hiding an “Approve” button provides zero protection if `POST /invoices/approve` lacks server-side policy enforcement.

Authorization middleware can assist with common checks, while **invoice.owner/tenant/SoD** checks typically require endpoint-specific business data. Correct authorization must never depend on which UI screen a user navigated through.

## 11. HTTP 401 and 403: Returning Proper Errors When Blocked

Resource Servers use HTTP status codes to signal error conditions without leaking sensitive information.

| Situation | Typical Code | Meaning |
|---|---|---|
| No suitable access credential supplied | **401 Unauthorized** | Valid access authentication/authorization credential required |
| Access token invalid or expired | **401** | Token cannot be accepted |
| Valid token, missing required scope | **403 Forbidden** | Credential present, insufficient permissions |
| Valid token, principal not allowed to view object | **403** or **404** per policy | Access denied and consider avoiding object disclosure |
| Endpoint exists, caller forbidden by policy | **403** | Insufficient business permissions |

With bearer tokens under applicable profiles, an RS may return `WWW-Authenticate`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing-api", error="invalid_token"
Content-Type: application/json

{"error":"unauthorized"}
~~~

When missing a scope, illustrative example:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="billing-api", error="insufficient_scope", scope="invoice.approve"
Content-Type: application/json

{"error":"forbidden"}
~~~

Use `WWW-Authenticate`, error codes, and attributes only per supported protocol/contract. Never expose tokens, internal policy details, or user data in public error messages. **HTTP 401 is historically named “Unauthorized” but typically signifies an invalid/missing access credential**; 403 indicates insufficient authorization.

## 12. Resource Servers, API Gateways, and Microservices

A large system may comprise multiple Resource Servers, such as `billing-api`, `customer-api`, and `reporting-api`. A gateway can validate common conditions, yet trust boundaries must be defined.

~~~mermaid
flowchart LR
    C[Client] --> G[API Gateway / Edge]
    G --> B[Billing Resource Server]
    G --> R[Reporting Resource Server]
    B --> P[Policy / IAM data]
    R --> P
    B --> DB1[(Billing records)]
    R --> DB2[(Reports)]
    AS[Authorization Server / IdP] -->|JWKS / introspection / policy contract| G
    AS -->|Issuer config / token validation| B
    AS -->|Issuer config / token validation| R
~~~

### 12.1. A Gateway Does Not Replace Backend Checks by Default

If a gateway only sees `scope=invoice.read`, it does not necessarily know which tenant owns a given invoice. The backend must continue checking object-level permissions or rely on a trusted policy mechanism proven to cover that data.

If a backend trusts an `X-Authenticated-User` header from a gateway, ensure:

- No direct Internet path reaches the backend to spoof headers.
- The gateway strips or overwrites client-supplied headers.
- The gateway–backend channel is authenticated and integrity-protected.
- The backend verifies the gateway's identity, forwarded data scope, and trust boundaries.

### 12.2. Do Not Forward Raw Tokens Across Every API

A token issued for `billing-api` should not be accepted by `reporting-api` merely because they share an issuer. APIs must have distinct audiences and permissions. When backend A must call backend B, choose a proper design:

- A token specifically scoped/targeted for API B via a compatible OAuth mechanism.
- OAuth token exchange or on-behalf-of flow when supported by the AS with explicit delegation rights.
- Workload A's client credentials if the action is part of the application's own responsibilities.
- Narrowing permissions/scopes at API B and avoiding ungrounded user identity forwarding.

Never take a “shortcut” by disabling audience checks.

### 12.3. Resource Indicators and Restricted Audience

Some systems support **resource indicators** so clients request access tokens targeting a specific RS. Design should avoid “works-everywhere” tokens when APIs have distinct data boundaries and risk profiles. Usage of the `resource` parameter or specific audiences depends on AS support.

## 13. Multi-Tenant Resource Servers

A single RS may serve multiple companies or tenants. This is an easy place for data leaks despite valid tokens.

For example, `billing-api` serves `tenant-A` and `tenant-B`. A `tenant-A` user with `invoice.read` must not view `tenant-B` invoices by changing the invoice ID in the URL.

Key requirements:

1. Tokens are issued by an allowlisted issuer/tenant.
2. Accounts or service principals are bound to the proper tenant per an authoritative source.
3. Client-supplied paths, queries, or `tenantId` headers are verified, never trusted blindly.
4. Repository/database queries enforce tenant filtering safely without bypasses.
5. Roles/entitlements bind to the appropriate tenant/resource rather than using an un-namespaced `admin` role across all tenants.
6. In B2B federation, external groups never automatically become internal admin rights.
7. Audits log principal, requested tenant, and actual resource tenant per data protection policy.

### 13.1. Avoid Confusing Identical `sub` Values Across Issuers

Two issuers can both emit `sub=123`. Resource servers or identity mapping services must key by **`(trusted issuer, subject)`**, never matching records solely by `sub`, email, or display name.

### 13.2. Do Not Read Roles from a Wrong-Audience Token

Even roles/grants from a trusted issuer can have different meanings across APIs. Each RS needs **its own claims/permission contract**. A `roles=["admin"]` claim meant for portal A must not be interpreted as admin permission on billing API B.

## 14. Resource Server in the Joiner Lifecycle

During Joiner, a new employee must be verified, provisioned an account, granted the right permissions, and able to call APIs after their effective date.

Illustrative flow:

1. **Authoritative source** creates an employee identity with a stable ID, status, and start date.
2. **IdP/AS** registers the identity and configures authentication (appropriate SSO/MFA).
3. **IAM/IGA** computes groups, roles, and entitlements per job, tenant, and approvers.
4. **SCIM/API provisioning** can create accounts/sync groups to target systems, if supported.
5. **Authorization Server** issues access tokens only with appropriate audience/scope per policy, avoiding high-privilege defaults.
6. **Resource Server** checks both the token and business/resource permissions on incoming requests.
7. **Reconciliation** confirms the user can call permitted APIs and is denied unauthorized endpoints/tenants.
8. **Audit** stores the Joiner event, approvals, effective timestamp, and verification outcomes.

**Do not confuse SCIM and OAuth:** SCIM primarily syncs accounts/groups; OAuth access tokens are used when calling an RS. A new account created via SCIM does not mean the user already has permission to read all records in an API.

### 14.1. Accounts Created Before the Start Date

Accounts and policies may be staged ahead of the start date, but **the RS or policy source must ensure access takes effect only at the right time**. If tokens are issued early or roles synced early, sensitive APIs must enforce effective-date rules per design.

## 15. Resource Server in the Mover Lifecycle

Mover occurs when a user changes position, scope, approval rights, or team. Prior permissions may become invalid while the user remains active.

For example, employee An transfers from the Hanoi branch to Da Nang:

| Attribute/Permission | Before Mover | Approved After Mover | What RS Must Ensure |
|---|---|---|---|
| `region` | HN | DN | Deny reading HN invoices if no longer authorized |
| `invoice.read` | Yes | Yes | Scope may remain, yet object-level filter must change |
| `invoice.approve` | Yes | No | Deny approval endpoint at API |
| `accountStatus` | ACTIVE | ACTIVE | Do not lock the entire account while still employed |
| Old sessions/tokens | May contain HN/approve claims | No longer valid for old permissions | Refresh/revoke or check new policy per design |

If the RS relies entirely on a multi-hour JWT carrying `region=HN`, the user can keep viewing old data until token expiration. This is **residual access after Mover**.

Measures commonly considered:

- Risk-appropriate short token lifetimes.
- Checking current entitlements/status at the RS or Policy Decision Point for sensitive operations.
- Introspection or event-driven invalidation if architecture supports it.
- Session/revocation mechanisms aligned with AS and gateway.
- Reconciling state on APIs and targets after entitlements change.

### 15.1. Effective Permissions Are Not Solely Inside Scopes

If the `invoice.read` scope does not change when a user switches branches, **tenant/region conditions must still be enforced at the backend**. A token omitting `region` is not necessarily flawed; the RS can fetch permission attributes from another trusted source. What matters is the source and freshness of policy, not just claim structure.

### 15.2. Step-Up When Moving into a Sensitive Role

When an employee receives payment approval rights, the RS may require proof of **higher assurance** or a **sufficiently fresh authentication**. This condition should be backed by the IdP/AS under a clear contract; the RS must never turn a client-set HTTP header into MFA verification.

**Having a valid token + approval scope is not enough on its own:** role, limits, SoD, tenant, effective timing, and required assurance must all pass.

## 16. Resource Server in the Leaver Lifecycle and Token Revocation

When an employee leaves, the organization usually aims to terminate access as close to the effective timestamp as risk requires. Yet components can operate independently:

- IdP/AS blocks new authentication and token issuance.
- SCIM/API disables accounts and removes groups/roles in applications.
- RS may still receive **already-issued access tokens**.
- SaaS apps may retain local sessions.
- Workloads or API keys previously managed by the employee may persist.

### 16.1. The “Unexpired Token” Problem

Suppose Binh holds a JWT access token expiring at 17:30; Binh leaves at 17:00. If the RS checks only signature and `exp`, the token can continue working until 17:30 even though the IdP account is disabled.

This does not mean the RS broke a JWT profile, rather that **the lifecycle design does not meet desired revocation timing** if policy demands immediate blocking.

Platform-dependent solutions include:

- Short-lived access tokens with TTLs proportional to risk.
- Introspection or revocation/status checks for sensitive APIs.
- Checking current account/entitlement status during authorization.
- Token binding to reduce replayability of stolen tokens.
- Terminating sessions and refresh tokens to block minting new credentials.
- Emergency locking or containment at the gateway/API during incidents.

### 16.2. Do Not Confuse States

| State | What Is Achieved | What Is Not Automatically Guaranteed |
|---|---|---|
| `IDP_DISABLED` | New auth/token issuance via IdP blocked per config | Old access tokens, sessions, or local logins invalidated |
| `SCIM_USER_INACTIVE` | Target account updated per provider | All local sessions/API keys/roles revoked |
| `REFRESH_TOKEN_REVOKED` | Client cannot use revoked refresh token to obtain new tokens | Old access tokens expired |
| `JWT_EXPIRED` | That specific JWT is no longer valid per `exp` | All other credentials gone |
| `RESOURCE_ACCESS_DENIED` | One test request blocked by RS | All other endpoints/tenants/credential paths blocked |
| `VERIFIED_DEPROVISIONED` | Target status evidence meets closure criteria | Valid only for the defined scope and verification timestamp |

### 16.3. Deprovisioning Failure at the RS

When IAM sends a role removal yet the backend still permits the action, investigate:

1. Is the RS accepting an old token with pre-Mover/Leaver claims?
2. Does permission persist via a nested group or direct grant?
3. Does the policy cache have an overly long TTL?
4. Is the API missing status or object-level permission checks?
5. Did the SCIM connector update the right account ID?
6. Is another client using a separate service account/API key?
7. Was the gateway updated while an internal service still has a bypass path?

Do not close a ticket simply because a revoke call returned HTTP 200. Readback and resource permission testing must match risk and effective rights.

## 17. Service Accounts, Workloads, and App-Only Access

A Resource Server can receive access tokens not representing an interactive user. With **Client Credentials**, the token represents permissions granted by the AS to a client/service principal under contract.

Consider a `report-generator` job needing permission to read statistics:

| Component | Illustrative Example | Control |
|---|---|---|
| Workload principal | `svc-report-generator-prod` | Clear owner, never shared with employee accounts |
| Authorization method | Client Credentials + strong client authentication | Protected secrets/keys/certificates/federation |
| Target audience | `reporting-api` | Token not usable for billing API |
| Scope | `report.aggregate.read` | Restricted to necessary functionality |
| Allowed dataset | Approved tenants/reports | API verifies actual resources |
| Credential lifecycle | Rotation/expiry/revoke | No indefinite static secrets |
| Audit | Client ID and workload context | Never misattributed as an employee's action |

### 17.1. Do Not Confuse Client Authentication with User Authentication

A client can prove its identity with mTLS, private-key JWT, or another client authentication method. That does not prove a human passed MFA. If an API is called on a **delegated user** basis, use appropriate flows and claims rather than turning an app-only token into a user token.

### 17.2. Do Not Self-Escalate from a Service Identity

A service principal with `report.aggregate.read` must not be allowed to call `user.delete` merely because it runs in the same cluster. Least privilege applies equally to **machine-to-machine** traffic.

### 17.3. JML for Workloads

- **Joiner:** register principal, owner, audience, scope, trust, and credential limits.
- **Mover:** service changes environment/API/owner; assess old vs. new permissions to avoid lingering overlap.
- **Leaver:** revoke secrets/keys, access grants, trust bindings, client registration, and roles; verify at AS and RS.

When an engineer leaves, do not delete every running workload just because they once owned it. **Hand over ownership**, revoke the engineer's personal credentials, and manage the service principal independently per business need.

## 18. Operations: Performance, JWKS, Introspection, and Dependency Failures

A Resource Server must protect APIs while maintaining reliable availability.

### 18.1. JWKS Rotation and Caching

With JWTs, the AS typically publishes public keys via JWKS per contract. The RS must:

- Pin valid issuers and JWKS sources per configuration.
- Cache keys with bounded lifetimes and refresh per policy.
- Handle new `kid` values safely when the AS rotates keys.
- Never let a token header redirect the RS to an untrusted JWKS URL.
- Retire expired/revoked keys rather than retaining trust indefinitely.
- Monitor signature verification errors after rotations.

If a new key has not yet propagated, the RS may temporarily reject valid tokens. Coordinate rollouts between AS and RS; **never fix it by disabling signature checks**.

### 18.2. Introspection and Network Outages

When introspection is disrupted:

- Separate token validation errors from AS connectivity errors in logs/monitoring.
- Apply timeouts, bounded circuit breakers/retries, and appropriate quotas.
- Set cache TTLs based on policy; never artificially extend token lifetimes.
- For sensitive resources, never let unverified tokens through just to preserve “uptime.”
- Return server/retry errors when verification is impossible, rather than falsely claiming a token is definitely invalid without evidence.

### 18.3. Policy Freshness

Even when a JWT is valid, permission data can lag. Every decision must define where policy comes from and how long it is cached.

For example, a production admin API may require checking roles/approvals near execution time, whereas an internal news endpoint may rely on longer-lived session/cache windows. No single TTL fits every resource.

### 18.4. Clock Skew and Time Validation

A small clock skew allowance may be needed per policy when checking `exp`/`nbf`, but never widen the window so far that expired tokens remain accepted too long. Systems must synchronize clocks and monitor anomalies.

## 19. Auditing and Observability of the Resource Server

An RS must be able to explain **why a request was allowed or denied** without leaking tokens or sensitive data.

| Field/Category | Purpose | Notes |
|---|---|---|
| Correlation/request ID | Correlate requests across client, gateway, API, and IAM | Never use the token as an ID |
| API/resource/action | Identify the requested operation | Avoid logging sensitive data payloads |
| Trusted issuer, audience | Track credential source and target API | Avoid logging unnecessary user data |
| Principal ID / client ID | Trace user/app of the right type | Use standard IDs or pseudonyms per policy |
| Token reference / `jti` when suitable | Support investigation and revocation per design | Never log verbatim access tokens |
| Policy version | Explain evaluated RBAC/ABAC/SoD | Needs owned versioning |
| Decision/result | `ALLOW`, `DENY`, `STEP_UP`, or verification error | Distinguish 401/403, policy denial, system failure |
| Tenant/resource scope | Detect cross-tenant access | Minimize personal data logging per purpose |
| Auth context/device risk | Explain assurance requirements | Only from trusted sources when needed |
| Lifecycle event | Correlate with Joiner/Mover/Leaver | Detect access after termination timestamps |

**Illustrative** JSON example, not a mandatory schema:

~~~json
{
  "requestId": "req-billing-2026-0005",
  "resourceServer": "billing-api",
  "action": "invoice.read",
  "resourceRef": "invoice-ref-2048",
  "trustedIssuer": "corp-tenant-a",
  "audience": "billing-api",
  "principalType": "USER",
  "principalRef": "employee-1042",
  "tenantRef": "tenant-a",
  "authorizationPolicy": "billing-rbac-abac-v8",
  "lifecycleState": "ACTIVE",
  "decision": "ALLOW",
  "verifiedAt": "2026-11-23T09:00:00+07:00",
  "correlationId": "IAM-ACCESS-5005"
}
~~~

If a request is rejected due to an invalid JWT, log a categorized error code **without** recording the token, unnecessary public claims, or passwords. Audits require read/write access protection, retention rules, and tamper detection.

### 19.1. Metrics Worth Tracking

- 401 rate from missing/invalid tokens, separating integration errors from anomalous behavior.
- 403 rate from missing scope/role/tenant, segmented by endpoint and risk tier.
- Requests using tokens with wrong audiences or unapproved issuers.
- JWT/introspection validation latency and AS/JWKS dependency error rates.
- Sensitive requests after Mover/Leaver events compared against expected permissions at that time.
- Authorization outcomes served from caches exceeding policy freshness.
- Ownerless or expired service principals/API tokens.
- Verified RS deprovisioning reconciliation rate.

Do not treat every 401/403 as an attack. They can also result from unauthorized users, normal token expiration, or application misconfigurations.

## 20. Common Security Mistakes at Resource Servers

| Design Flaw | Example | Prevention |
|---|---|---|
| Accepting ID tokens as API access tokens | Web client sends ID token to read invoices | Distinguish token types and audiences, validate profiles |
| Skipping audience validation | CRM token used to call billing API | API verifies exact `aud` |
| Trusting all issuers from same vendor | External tenant mints valid JWT | Allowlist specific issuers/tenants |
| Decoding JWT without verification | Using `role=admin` claim without signature check | Trusted verification library and algorithm/key config |
| Trusting client-supplied claims | Header `X-Role: admin` | Protected trust boundary, never take rights from client assertions |
| Checking only scope | `invoice.read` lets user view any tenant's invoices | Object-level authorization by tenant/owner |
| Hiding only UI buttons | Approve API lacks authorization | Server/API enforcement |
| Overly long token lifetime | Mover lost rights yet old JWT lasts hours | Appropriate TTL, risk-based revocation/status checks |
| Fail-open introspection | AS network failure → allow all bearer tokens | Fail-closed for protected resources |
| Using stale groups/roles | IdP removes group yet RS trusts stale cache | Policy freshness, readback, and session control |
| Ignoring DPoP/mTLS proofs | Accepting sender-constrained token as plain bearer | Verify binding and proof/certificate |
| Passing tokens in URLs/logs | Proxy logs contain access tokens | `Authorization` header/TLS, redact data |
| Forwarding tokens across APIs indiscriminately | Billing token sent to reporting API | Separate audiences, token exchange when permitted |
| Treating app-only token as user token | Service identity holds “user admin” role | Separate principal types and scopes |
| Forgetting old access after Leaver | API still allows access via old tokens/sessions | Deprovisioning and effective permission checks |

### 20.1. A Token Is Not a “Forever Trusted” Certificate

The RS must know whether a token remains appropriate **at request time**. A valid signature does not prove the user is currently active, the environment remains compliant, the role has not been revoked, or the requested data belongs to them.

### 20.2. Authorization Must Prevent Both Under-Privilege and Over-Privilege

Blocking valid requests causes outages; allowing over-privileged requests causes leaks. Testing should cover both directions: **positive tests** for valid behavior and **negative tests** for invalid tokens/permissions.

## 21. Case Study: Invoices API Across Three JML Phases

### 21.1. Joiner — Allowed to Read Hanoi Invoices

Employee Mai joins the Hanoi accounting branch. HRIS confirms identity and effective date. IAM/IdP provisions her account, appropriate authentication, and the `billing.viewer` role within the company tenant.

When Mai uses the web client to call `GET /v1/invoices/INV-HN-01`:

1. AS issues an access token with audience `billing-api` and scope `invoice.read` per policy.
2. RS validates the token, accepted issuer/tenant, lifetime, and binding if any.
3. RS verifies `billing.viewer`, tenant, and invoice region.
4. API returns only the data fields Mai is permitted to view.

**Negative test:** switching the invoice ID to a Da Nang invoice must be denied or non-disclosed per policy even with the same token.

### 21.2. Mover — Transferring to Da Nang

Mai transfers branches. IAM updates `region=DN`, roles/groups, and permissions per effective date while revoking Hanoi permissions.

If the old token still carries HN, the RS must apply its designed strategy: short-lived tokens, fresh entitlement checks, or invalidation/revocation mechanisms. Never simply add the DN group and leave Mai able to view both branches indefinitely.

**Negative test:** old tokens/sessions must not continue opening HN data in violation of policy beyond the SLA-committed revocation window.

### 21.3. Leaver — Terminating API Access

Mai leaves the company. The IdP locks new logins, the provisioning engine disables target application accounts, removes groups/roles, and handles sessions/credentials.

The RS must block permissions after the effective timestamp aligned with risk policy; if immediate verification is not yet possible, the workflow reflects `PENDING_VERIFICATION` or `PARTIAL` rather than marking complete.

**Negative test:** requests using unexpired tokens or old sessions must still be handled per Leaver policy, never silently keeping access merely because the JWT signature verifies.

### 21.4. Keeping a Workload Running

The `invoice-reporting-prod` job serving the company has a business owner and its own service principal. When Mai leaves, **do not automatically delete the service principal just because Mai previously managed the job**. Hand over ownership, revoke Mai's personal credentials, and evaluate the workload lifecycle independently.

## 22. Test Matrix for Resource Servers

| Scenario | Expected Outcome to Verify |
|---|---|
| No access token sent | 401 or handled per endpoint protection contract |
| Forged JWT signature | Reject |
| Unapproved `alg`/key | Reject |
| Unknown issuer or non-allowlisted tenant | Reject |
| Audience of another API | Reject |
| ID token sent instead of access token | Reject |
| Expired or not-yet-valid token | Reject |
| Token missing required scope | 403 |
| Has scope, lacks role | 403 |
| Has role, accesses another tenant's invoice | Reject; no data leak |
| User disabled after Leaver | Block per revocation policy and required SLA |
| Role downgraded after Mover | Cannot exercise old permissions after revocation milestone |
| App-only token hits user-only endpoint | Reject if app-only unsupported |
| Token requires DPoP, proof missing/invalid | Reject per DPoP profile |
| mTLS-bound token with different certificate | Reject |
| Introspection returns `active=false` | Reject |
| Introspection/JWKS unavailable | Handle safely per policy, never fail-open |
| Gateway validated, backend called directly | Backend does not trust spoofed headers |
| Unrecognized group/role claim | Never auto-grant admin |
| SCIM removed user, direct grant remains | Detect/revoke residual access path |
| BFF calls downstream API with wrong audience | Do not bypass audience; select proper token flow |
| Old token carries pre-Mover tenant/region | No privilege bypass against current policy |
| Valid scope, owned object, active account | Return exact authorized data and audit appropriately |

Tests must use authorized test accounts/resources, never sending real tokens to public logging tools. For sensitive data permissions, test **actual API behavior**, not just token inspection.

## 23. Resource Server Implementation Checklist

When building or auditing an API that accepts OAuth access tokens:

1. **Identify RS:** Which API protects which resources, who is the owner, and what is the sensitivity level?
2. **Define trust:** Which issuers/tenants/authorization servers alone are accepted?
3. **Token type:** Which profiles for JWT, opaque, bearer, or sender-constrained tokens are supported?
4. **Signatures and keys:** Does JWT validation check algorithms, signatures, issuers, and JWKS from trusted sources?
5. **Audience:** Does the access token carry the API's exact `aud`, rejecting ID tokens or tokens meant for other APIs?
6. **Lifetime:** Are `exp`, `nbf`, clock skew, and status verified appropriately?
7. **Introspection:** If using opaque tokens, is the verification channel protected with safe caching and retries?
8. **Proof-of-possession:** Are DPoP/mTLS fully verified when tokens require binding?
9. **Scopes:** Does the API map clearly which actions require which scopes?
10. **RBAC/ABAC:** Are tenant, region, object, owner, and SoD permissions enforced server-side?
11. **Principal type:** Are delegated users and app-only clients separated without conflating roles?
12. **SSO/OIDC:** Are ID tokens excluded from API calls; is there a clear contract for auth context?
13. **SCIM:** Is account/group provisioning separated from runtime RS permission checks?
14. **Joiner:** Do roles/entitlements take effect at the right time with positive/negative tests?
15. **Mover:** Are old permissions, groups, and claims in tokens/caches handled and verified?
16. **Leaver:** Are new logins, unexpired tokens/sessions, and target permissions blocked within risk SLA?
17. **Backend/gateway:** Are bypass paths closed and spoofed client headers rejected?
18. **Multi-tenant:** Are issuer namespaces, tenants, and object-level ownership verified?
19. **Workload:** Do service principals have audiences/scopes/owners, credential rotation, and decommissioning?
20. **Observability:** Are metrics tracked for 401/403, validation failures, stale policy, and post-Leaver access?
21. **Audit:** Are tokens/secrets kept out of logs while recording events, policy versions, authorization outcomes, and correlations?
22. **Incidents:** If AS/JWKS/introspection are unavailable, are fail-safe behavior and escalation defined?
23. **Readback:** Can effective permissions be verified at the RS rather than blindly trusting dispatched IAM commands?

---

**Key Takeaway:** **The Resource Server is where resources are protected and API access decisions are enforced** in OAuth 2.0. It must verify access tokens for the right issuer, audience, lifetime, token type, and binding proof if applicable; then evaluate **scopes combined with RBAC/ABAC and permissions on the actual resource**. OIDC handles user authentication and SCIM handles identity and group provisioning, yet neither **replaces authorization at the RS**. Only by linking RS controls with **Joiner–Mover–Leaver**, token/session/entitlement update and revocation mechanisms, and auditing/readback can a system reduce over-provisioning and **residual access**.
