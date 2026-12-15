# OAuth2 in IAM: Access Delegation, Tokens, and Identity Lifecycle

**OAuth 2.0** is an **authorization** framework that allows an application to obtain limited access to a resource or API without collecting the resource owner's password. Instead of sharing enterprise passwords across multiple applications, an **Authorization Server (AS)** can issue an **access token** with an appropriate scope, audience, and lifetime; the **Resource Server (RS)** validates the token and policies before serving data.

The lesson **“OAuth2 in IAM”** belongs to the **OAuth and OIDC** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module examines identity lifecycle management under the **Joiner–Mover–Leaver (JML)** model: from identity verification, account creation, and entitlement provisioning to review and revocation upon role changes. Within that picture, OAuth 2.0 must be connected to the **Identity Provider (IdP), Single Sign-On (SSO), OpenID Connect (OIDC), SCIM, RBAC/ABAC, service identities, auditing**, and mechanisms to reduce **residual access**.

**Introductory scenario:** An employee uses an expense management application to view assigned invoices. The application redirects the user to the IdP to log in, requests permission to call the invoices API, and receives an access token. The API still must check the token, role, tenant, and each individual invoice. If the user transfers departments or leaves the organization, **live tokens and sessions** can become residual access paths if revocation design stops at removing IdP groups.

## 1. What Problem Does OAuth 2.0 Solve?

Before OAuth, an integrated application might be required to hold a user's password or use a shared account to access an API. This approach carries many risks:

- Third-party applications must hold **sensitive credentials** outside the IdP's scope of control.
- It is difficult to restrict permissions by **application**, **resource**, and **purpose**.
- It is difficult to revoke a single client's access without changing the user's password.
- It is difficult to manage sessions, credential lifetimes, approvals, and audit evidence.
- When an employee becomes a Mover/Leaver, it is hard to determine which applications still retain access paths.

OAuth 2.0 provides a **token-based authorization** model with control points such as client registration, scopes, grants, token lifetime, audience, and revocation. Every decision still depends on the capabilities and policies of the Authorization Server, Resource Server, and IAM system.

**OAuth 2.0 does not by itself define a complete user login protocol.** If an application needs to know who the user is through a standardized login flow, **OpenID Connect (OIDC)** built on top of OAuth 2.0 is typically used. This is the most important distinction to remember.

## 2. The Four Roles of OAuth 2.0

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Entity with authority to permit access to a resource under the applicable model and policy. | A user or business owner. |
| **Client** | Application requesting a token to call an API. | Web app, mobile app, backend service. |
| **Authorization Server (AS)** | Authenticates/evaluates conditions when needed, issues tokens after a valid grant. | An IdP with OAuth/OIDC authorization server capabilities. |
| **Resource Server (RS)** | API holding or protecting resources; validates tokens and enforces access decisions. | Invoices API, CRM API, data store. |

~~~mermaid
flowchart LR
    U["User / Resource Owner"] --> C["Client App"]
    C -->|"Authorization request"| AS["Authorization Server / IdP"]
    U -->|"Authenticate and consent/approve per policy"| AS
    AS -->|"Access token"| C
    C -->|"Access token + API request"| RS["Resource Server / API"]
    RS -->|"Validate token + RBAC/ABAC + resource"| PDP["Policy / Identity data"]
    RS -->|"Authorized data"| C
~~~

These roles are **logical roles**, not necessarily four separate servers. An IdP may simultaneously implement the Authorization Server; an application and an API may belong to the same product, yet the security boundary between **client** and **resource server** must still be preserved.

### Do Not Confuse Client Roles with User Identity

In a user-involved authorization flow, an access token may reflect the permissions the client is allowed to exercise in a user-bound context. In the **client credentials** flow, the token may represent only the **client/workload** itself, with **no interactive user**. An API must not assume that every token represents an employee.

## 3. OAuth 2.0, OIDC, SSO, and Authorization: Where Do They Differ?

| Mechanism | Question Solved | Typical Components | Key Limitations to Remember |
| --- | --- | --- | --- |
| **OAuth 2.0** | Which APIs is the client allowed to access and with what scope? | AS, access token, RS, scopes. | Does not by itself provide an authenticated user identity under the OIDC model. |
| **OIDC** | Who is the authenticated user, and in what context? | ID token, UserInfo, nonce, auth_time, acr/amr when present. | An ID token is not an access token for calling arbitrary APIs. |
| **SSO** | Can a user reuse a centralized authentication session across multiple apps? | IdP, OIDC or SAML, session. | SSO does not automatically guarantee that permissions and accounts in every app are updated. |
| **SCIM** | How are users and groups created, updated, and deactivated in target systems? | SCIM Users/Groups, provisioning connector. | Not a login flow or access token issuance mechanism. |
| **RBAC/ABAC** | What actions can a subject perform on a specific resource? | Policy Decision/Enforcement Point. | A broad scope or valid token does not replace object-level authorization. |
| **JML governance** | How do permissions and accounts change upon joining, moving roles, or leaving? | HRIS, IAM/IGA, IdP, connectors, and audit. | Token expiration alone cannot be treated as the sole revocation strategy for all cases. |

### Two Common Tokens Encountered with OIDC

- **Access token** is intended for the **resource server**; the client sends it when calling an API. It can be an opaque string or a structured token such as a JWT depending on the system.
- **ID token** is issued by OIDC to the **client/relying party**, carrying assertions about the end-user's authentication event. The application must validate the ID token per OIDC and must not use it as a credential in place of an access token at an API.

**Incorrect example:** An application sees an access token containing an email or username field and treats it as trustworthy proof of login. An access token may not be designed for the client to parse, may not contain a user, and does not necessarily carry the attributes required to authenticate an identity at the client. When login is needed, use **OIDC according to the appropriate profile**.

## 4. Core Concepts: Grant, Scope, Audience, and Token

| Concept | Meaning | Security Notes |
| --- | --- | --- |
| **Grant** | Authorization basis/flow allowing a client to request an access token. | Only use a grant type appropriate to the client and risk profile. |
| **Scope** | Level of API access granted as agreed between AS and RS. | Scope does not by itself decide permissions on individual records or tenants. |
| **Audience / resource** | API or system that is the valid intended recipient of the token. | An RS must not accept tokens intended for another API. |
| **Access token** | Credential the client sends to access resources. | Must be protected like a secret if it is a bearer token; limit lifetime. |
| **Refresh token** | Credential allowing the client to obtain a new access token when permitted by the AS. | Do not send to an RS; protect strongly, and support revocation/rotation. |
| **Authorization code** | Temporary code the client exchanges for tokens in the Authorization Code flow. | Not an access token; single-use, short-lived, bound to client/redirect/PKCE. |
| **Client ID** | Registered identifier of the client. | Not a secret; must not be used as a client authentication factor. |
| **Client secret** | Authentication secret of a confidential client when applicable. | Must not be embedded in frontend JavaScript or mobile apps. |
| **Consent** | Approval to grant certain permissions under the AS model. | May be replaced by or paired with admin approval under enterprise policy. |

**Scopes carry semantics defined by the API**: for example, `invoice.read`, `invoice.write`, or `payment.approve`. The AS granting `invoice.read` does not mean the user can view **all invoices**. The RS must still verify owner, organization, tenant, record status, and business rules.

## 5. Choosing the Right Authorization Grant

| Flow/Grant | When to Use | Represented Party | Requirements and Notes |
| --- | --- | --- | --- |
| **Authorization Code + PKCE** | Web app, SPA, mobile, or user-facing application. | Client acting in a user-authorized context. | Use PKCE, registered redirect URI, state/correlation; protect tokens. |
| **Client Credentials** | Server-to-server, batch job, workload without an interactive user. | The client/workload itself. | Client authentication, narrow scope/audience, credential rotation or federation. |
| **Refresh Token** | Renewing an access token when the AS has issued an appropriate refresh token. | Client holding an approved grant. | Protect, apply rotation/sender constraint when appropriate, and revoke on events. |
| **Device Authorization Grant** | Devices with limited input capabilities or browser support. | User approving via another device per flow design. | User code, verification URI, expiry/polling, phishing and device-takeover defenses. |
| **Authorization Code without PKCE** | Exists in legacy deployments. | Depends on client. | Should not be chosen for new designs when PKCE is supported; follow current security guidance. |
| **Implicit Grant** | Legacy flow returning tokens via the authorization endpoint. | Older browser clients. | Avoid for new designs due to front-channel token exposure risks. |
| **Resource Owner Password Credentials** | Legacy flow passing username/password directly to the client. | Client holds the user's password. | Do not use in new designs; defeats password isolation and MFA/federation support. |

Many deployments also use **extension grants** (such as token exchange or JWT bearer) for specialized scenarios. These require their own trust contracts and threat models, and are not inherently safer than a properly designed standard flow.

### Public Clients vs. Confidential Clients

- **Public clients** cannot reliably keep a long-lived client secret confidential, such as mobile apps or JavaScript running in a browser. A client secret embedded in an application distributed to users is **not a secret**.
- **Confidential clients** can authenticate securely to the AS using a client secret, private key, or mTLS within a protected server environment.
- **PKCE does not replace client authentication** for confidential clients; it binds the authorization code to the transaction/holder of the code verifier.

Do not infer security solely from a label like “backend” or “mobile”: evaluate where credentials are stored, the threat model, and the deployment model.

## 6. Authorization Code + PKCE: Recommended Flow for Users

**PKCE (Proof Key for Code Exchange)** helps block the exchange of a stolen authorization code by binding the code to a **code verifier** generated by the client for the transaction. In modern deployments, the **S256** challenge method should be used.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as Client
    participant AS as Authorization Server / IdP
    participant RS as Resource Server / API
    U->>C: Open application
    C->>C: Generate state and PKCE code_verifier
    C-->>B: Redirect authorize + code_challenge
    B->>AS: Authorization request
    AS->>U: Login/MFA if required by policy
    AS->>AS: Verify client, scope, consent/approval
    AS-->>B: Redirect back to client with authorization code + state
    B->>C: Registered callback
    C->>C: Verify state and transaction
    C->>AS: POST token: code + code_verifier
    AS->>AS: Validate code, client, redirect_uri, and PKCE
    AS-->>C: Access token (+ ID token/refresh token when applicable)
    C->>RS: API request with access token
    RS->>RS: Validate token, audience, scope, RBAC/ABAC
    RS-->>C: Authorized result
~~~

Detailed flow:

1. **Pre-registered client:** The AS knows the client ID, allowed redirect URIs, grant types, client authentication method (if confidential), and scope policies.
2. **Generate transaction:** The client creates an unpredictable `state` and a **random `code_verifier` with sufficient entropy**. For PKCE S256, `code_challenge` is the base64url encoding of `SHA-256(code_verifier)`.
3. **Redirect to authorization endpoint:** The request contains `client_id`, `response_type=code`, `redirect_uri`, `scope`, `state`, `code_challenge`, and `code_challenge_method=S256`.
4. **AS verifies the user when needed:** Uses IdP/SSO, MFA, and appropriate approval steps; authorization is not merely password checking.
5. **AS redirects back to client:** Returns a short-lived, single-use code along with `state` to a controlled redirect URI.
6. **Client checks state:** Correlates the callback with the transaction it initiated, preventing CSRF/login injection; does not exchange a code at a callback for the wrong session.
7. **Client calls token endpoint:** Sends `code` and `code_verifier` over a protected channel; confidential clients also authenticate as registered.
8. **AS verifies PKCE and constraints:** Only the holder of the matching `code_verifier` can exchange the code; the code cannot be reused.
9. **Client calls API:** Attaches the access token in the `Authorization` header; the RS independently validates and checks permissions.

With **OIDC**, the client must also enforce ID token validation and **nonce when required by the flow/design**, rather than assuming `state` alone suffices for every profile. OIDC can return an ID token to establish the client login session, whereas the OAuth access token serves only API access.

### What PKCE Solves and Does Not Solve

- Mitigates **authorization code interception**: someone who obtains the code without the `code_verifier` cannot easily exchange it for tokens.
- Does not replace **redirect URI validation**, **`state`**, **issuer** checks to prevent authorization server mix-up, or protecting tokens after issuance.
- Does not automatically stop an attacker who has already compromised the application/device, secret store, or user session.
- Does not grant business permissions at the API: it only helps protect the token issuance process.

## 7. HTTP Example: Authorization and Code-for-Token Exchange

The example below uses hypothetical endpoints, is **not a production request**, and contains no usable credentials.

~~~http
GET /oauth2/authorize?
    response_type=code&
    client_id=expense-portal&
    redirect_uri=https%3A%2F%2Fexpense.example.org%2Fcallback&
    scope=invoice.read%20openid%20profile&
    state=RANDOM_TRANSACTION_STATE&
    code_challenge=BASE64URL_SHA256_OF_RANDOM_VERIFIER&
    code_challenge_method=S256 HTTP/1.1
Host: idp.example.org
~~~

Line breaks in the GET request are **for readability only**; when actually sent, query parameters reside on a single properly encoded URL. For pure OAuth, the `openid` scope is unnecessary; when **`openid`** is included, the client is requesting an OIDC flow if supported by the AS.

After the user authenticates, the AS redirects the browser to the registered redirect URI:

~~~http
HTTP/1.1 302 Found
Location: https://expense.example.org/callback?code=ONE_TIME_CODE&state=RANDOM_TRANSACTION_STATE
~~~

The client checks `state` and exchanges the code for tokens:

~~~http
POST /oauth2/token HTTP/1.1
Host: idp.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <confidential-client-auth-if-applicable>

grant_type=authorization_code&
code=ONE_TIME_CODE&
redirect_uri=https%3A%2F%2Fexpense.example.org%2Fcallback&
code_verifier=ORIGINAL_RANDOM_CODE_VERIFIER
~~~

In a public client, **do not send a client secret embedded in frontend/mobile code**; client identification must follow the AS contract, such as sending `client_id` at the token endpoint. For confidential clients, the authentication method must match configuration and does not necessarily use Basic auth in every deployment.

Illustrative response:

~~~json
{
  "access_token": "EXAMPLE_ACCESS_TOKEN_NOT_REAL",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "invoice.read",
  "refresh_token": "OPTIONAL_REFRESH_TOKEN_NOT_REAL",
  "id_token": "OPTIONAL_OIDC_ID_TOKEN_NOT_REAL"
}
~~~

**Refresh tokens and ID tokens are not always issued.** An ID token belongs only to an appropriate OIDC flow and is not automatically present in pure OAuth 2.0. The 900-second lifetime is illustrative, not a mandatory standard requirement.

The client can call the API:

~~~http
GET /api/v1/invoices?status=approved HTTP/1.1
Host: finance-api.example.org
Authorization: Bearer <access-token-for-finance-api>
Accept: application/json
~~~

**Never place access tokens in query strings, local logs, navigation URLs, or support tickets.** A bearer token can be used by any party that possesses it unless additional sender-constrained bindings are enforced.

## 8. Distinguishing Authorization Server, IdP, and API Authorization

An IdP often doubles as the Authorization Server, but the token issuance decision is **not** the final decision for every resource.

| Step | Responsible System | Outcome |
| --- | --- | --- |
| Identity proofing / enrollment | HRIS, IAM/IGA, proofing workflows. | Establishes the true identity and authenticators. |
| Authentication / SSO | IdP. | Authentication session, MFA, or trusted context. |
| OAuth grant evaluation | Authorization Server. | Client/scope/resource permitted under policy. |
| Access token validation | Resource Server/gateway. | Valid source, audience, lifetime, and bindings. |
| Object-level authorization | API/application or PDP/PEP. | Whether the subject can read/modify the **specific object**. |
| Provisioning/deprovisioning | IAM/IGA, SCIM/connectors. | Target system accounts and entitlements align with JML. |

**Example:** The AS grants the `invoice.read` scope. The Finance API must still verify that the employee belongs to the current tenant and may only read invoices with an appropriate status/unit. The API must not skip tenant checks merely because the access token contains the `invoice.read` scope.

## 9. Access Tokens: Opaque, JWT, and Audience

An access token can be:

- **Opaque token:** an unstructured string that the RS must validate through a designed mechanism, such as **token introspection** or a gateway/trust service.
- **JWT access token:** a structured, signed token allowing the RS to verify integrity and claims locally **if the AS and RS agree on a corresponding profile**.
- **Sender-constrained token:** a token bound to proof of possession of a client key/certificate (such as DPoP or mTLS when deployed), reducing impact if the token string is stolen without the corresponding key.

**Never assume every access token is a JWT.** Clients should generally treat access tokens as opaque strings intended for the RS, without arbitrarily decoding them to make user or authorization decisions.

### Illustrative JWT Access Token

~~~json
{
  "iss": "https://idp.example.org",
  "sub": "person-4821",
  "aud": "https://finance-api.example.org",
  "exp": 1795000000,
  "iat": 1794999100,
  "jti": "access-example-284",
  "scope": "invoice.read",
  "client_id": "expense-portal"
}
~~~

The payload is **mock data** to explain fields, not a real signed token. An actual token may use different claim names or omit some of the claims above. When validating a JWT access token, the RS must:

1. Verify the signature using an **allowed key/algorithm** of a trusted issuer; never trust algorithms or keys arbitrarily specified by the token itself.
2. Verify **issuer**, **audience**, **expiration**, **not-before** when present, profile requirements, and allowed time windows.
3. Verify **token type**, client, and scope/resource per the API contract; never mistakenly accept an ID token, refresh token, or token intended for another API.
4. Verify sender constraints such as DPoP/mTLS if the token belongs to a bound type.
5. Verify **subject status, effective permissions, and target resource** per application policy.
6. Have an update/revocation mechanism within the required timeframe; a valid signature does not mean current permissions still exist.

**JWKS** or Authorization Server public key metadata must be fetched and cached from a trusted source. A `kid` field in a JWT does not permit an RS to use any key URL suggested by the token without applying a trust policy.

### Token Confusion and Wrong Audience

A valid token issued for CRM should not be accepted by the Finance API. If an API checks only the signature and ignores `aud`, an attacker can replay a token from one application against another (**token substitution / confused deputy**). Therefore, every RS must verify audience/resource and appropriate scope, and validate tokens independently of the client.

## 10. Scope Does Not Replace RBAC/ABAC

In IAM, **scope** typically expresses **the capability granted to a client on an API**. However, access conditions can also depend on the user, business roles, workforce status, and the resource itself.

Example:

| Control Layer | Illustrative Data | Question |
| --- | --- | --- |
| OAuth token | `scope=invoice.read` | Is the client allowed to request reading the invoices API? |
| IAM role | `FINANCE_INVOICE_READER` | Does the user have the invoice-reading function? |
| ABAC subject | `tenant=vn, department=Finance` | Are current attributes appropriate? |
| ABAC resource | `invoice.tenant=vn, status=APPROVED` | Is this object within allowed boundaries? |
| Lifecycle | `employmentStatus=ACTIVE` | Is the user still eligible for access? |
| Session assurance | MFA/reauthentication context | Does this operation require stronger authentication? |

A backend policy:

~~~yaml
policyId: finance-invoice-read
token:
  requiredAudience: finance-api
  requiredScope: invoice.read
subject:
  employmentStatus: ACTIVE
  role: FINANCE_INVOICE_READER
resource:
  tenantMustMatchSubject: true
  statusAllowed:
    - APPROVED
action: READ
fallback: DENY
~~~

This YAML is an **illustrative business model**, not a configuration for any real product. Role, tenant, and employment status checks must come from a **trusted source**, not from headers or body fields supplied by the client.

### Permissions Can Change While a Token Is Still Valid

An employee who just moved out of Finance may still hold an access token containing the `invoice.read` scope. In that case, the API must check **current permissions** or enforce a designed token revocation/version/TTL mechanism. A scope granted at the beginning of a session must never be treated as an indefinite license to use old permissions.

## 11. Secure Client Design: Redirect URI, State, PKCE, and Secrets

Risks frequently arise right in client implementation:

| Surface | Common Mistake | Protection |
| --- | --- | --- |
| **Redirect URI** | Allowing wildcards or redirecting to attacker-controlled domains. | Register and match URIs exactly per profile; allow only standardized exceptions for native apps. |
| **state** | Not validating or not binding to a session/transaction. | Generate randomly, store server-side or with equivalent protection, check once with TTL. |
| **PKCE** | Reusing a static verifier, omitting `code_verifier`, or allowing weak methods unnecessarily. | Generate a fresh verifier per transaction, use S256, block code replay. |
| **Client secret** | Embedding secrets in SPA/mobile/distributed user applications. | Public clients must not rely on extractable secrets; confidential clients keep credentials server-side. |
| **Authorization code** | Logging callback URLs or reusing codes. | Do not log codes, exchange once, keep TTL short, and protect callbacks. |
| **Bearer access token** | Placing tokens in `localStorage` without a threat model, URLs, analytics, or logs. | Prefer an appropriate storage model; consider Backend-for-Frontend and secure cookies. |
| **Refresh token** | Storing long-term without rotation/revocation or client protection. | Manage token lifecycle; apply rotation or sender constraints suited to the platform. |
| **Issuer mix-up** | Client accepts a response from a different AS than the one that started the transaction. | Bind issuer and AS to the transaction; verify issuer info per profile. |
| **CSRF / login CSRF** | Attacker forces a callback authenticating with their session into the victim's browser. | Bind and properly validate `state` or an equivalent mechanism per profile. |

### SPA and Backend-for-Frontend (BFF)

For browser clients, JavaScript running in the browser can be impacted by XSS and malicious extensions. A **Backend-for-Frontend** pattern keeps OAuth tokens on the backend and uses a secure session cookie for the browser, reducing direct token exposure to JavaScript. However, a BFF must still protect against **CSRF, XSS, cookie attacks, session fixation, backend token storage exposure, and authorization bugs**.

If an SPA holds tokens directly, it must have a clear threat model, use Authorization Code + PKCE, and limit where, how long, and how broadly tokens live. **No browser token storage method guarantees absolute safety against XSS**.

## 12. Refresh Tokens, Rotation, and Access Revocation

Access tokens typically have short lifetimes to narrow the exposure window. A **refresh token** lets a client obtain a new access token without necessarily forcing the user to log in again, but it also creates a high-value credential that requires dedicated management.

### Refresh Token Lifecycle

~~~mermaid
flowchart LR
    A["AS issues access token and refresh token when policy allows"] --> B["Client uses access token to call API"]
    B --> C{"Access token expiring/expired?"}
    C -->|Yes| D["Client presents refresh token at token endpoint"]
    D --> E{"Grant, client, and token still valid?"}
    E -->|Yes| F["AS issues new access token; rotates refresh token if configured"]
    E -->|No| G["Reject, clear local grant, may require re-login"]
    F --> B
~~~

Controls:

1. Issue refresh tokens only to clients and grants that genuinely need them.
2. Limit lifetime, scope, audience, device/session binding, and inactivity per policy.
3. **Refresh token rotation** can issue a new token and invalidate the old one; detecting reuse of an old token signals a potential compromise.
4. For clients unable to hold a secret, use rotation or a **sender constraint** mechanism aligned with applicable security requirements.
5. Protect the refresh token store; never send refresh tokens to an API Resource Server.
6. Revoke refresh tokens/grants when a user changes status, loses a device, leaves the organization, or during an incident.
7. Handle network errors and race conditions so the client does not inadvertently reuse an already-rotated refresh token.

**Refresh tokens are not always included in OAuth responses**; issuance depends on grant, client, AS policy, and scope/conditions. OAuth 2.0 **Token Revocation** and **Token Introspection** are common extensions for credential control, though support details depend on the platform.

### Does Locking an IdP Account Immediately Invalidate Every JWT Access Token?

Not by default. If a resource server validates a self-contained JWT via signature, expiry, and scopes without checking current status or a denylist, the token can continue to be accepted until expiration. One or more mechanisms are required:

- Short access token TTL aligned with SLA.
- Introspection or grant/account status lookups when supported by the architecture.
- Revocation lists, token versions, or current entitlement checks for sensitive APIs.
- Revoking refresh tokens to block issuing **new tokens**, while also addressing already-issued access tokens and sessions.
- Immediate denial at the gateway/RS during severe events if required by policy.

**Do not treat refresh token revocation as proof that current access tokens are already rejected by the RS.** Closing a Leaver workflow requires readback or verifying effective access at the enforcement point.

## 13. Client Credentials: OAuth 2.0 for Service Accounts and Workloads

Many IAM interactions involve no user opening a browser: a job transferring data between two systems, a service syncing HRIS into IGA, or CI/CD calling a deployment API. For these cases, the **Client Credentials Grant** lets an authenticated client request an access token representing the **client itself**, not acting on behalf of an employee.

~~~mermaid
sequenceDiagram
    participant W as Workload / Service client
    participant AS as Authorization Server
    participant RS as Resource Server
    W->>AS: POST token: client_credentials + client authentication
    AS->>AS: Validate client, scope, audience, policy
    AS-->>W: Access token for workload
    W->>RS: API request + access token
    RS->>RS: Validate issuer/audience/scope + workload policy
    RS-->>W: Authorized result
~~~

Illustrative request:

~~~http
POST /oauth2/token HTTP/1.1
Host: idp.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <confidential-client-credential-placeholder>

grant_type=client_credentials&scope=invoice.sync
~~~

In some platforms, clients can authenticate using **`private_key_jwt`, mTLS**, or **workload identity federation** instead of a static client secret. Exact request formatting and additional fields depend on AS configuration. **Never put real secrets into source code or documentation.**

### Distinguishing Client Identity from User Identity

| Attribute | User-Bound Authorization Code | Client Credentials |
| --- | --- | --- |
| Interactive user present | Usually yes. | No. |
| Who is authorized | Client within a grant context involving a resource owner. | The workload/client itself. |
| Primary authenticator | User authentication at AS/IdP, plus client authentication when applicable. | Client authentication / workload proof. |
| Token may carry user subject | Possible per profile. | Do not assume a user exists. |
| Authorization check | Scope **and** user/role/resource policy. | Scope **and** workload/service/tenant/resource policy. |
| Revocation under JML | Evaluate user grants, sessions, and accounts. | Evaluate owner, client credential, trust policy, and service lifecycle. |

**Do not create a fake employee account to run a job** with interactive MFA such that “a user has to tap Push every time cron runs.” For workloads, use a technical identity with an owner, least-privilege scope, short-lived/rotated credentials, auditing, and a revocation plan.

### Client Credentials and Least Privilege

For example, the `invoice-sync` service only needs to read approved invoices of tenant `VN` and write sync status. Even if the AS grants the `invoice.sync` scope, the RS must still enforce a **client allowlist, tenant boundary, and resource checks**, preventing the client from reading payroll tables or creating payment approvals.

A compromised client credential enables an attacker to obtain fresh tokens, so keys must be protected in a vault/HSM or workload identity system, anomalous token issuance rates must be monitored, and a rapid **client credential/trust revocation** procedure must exist.

## 14. Integrating OAuth 2.0 with IdP, OIDC, and SSO

In an organization, the Authorization Server is typically coupled with the IdP to leverage **centralized login, MFA, account lifecycle, and access policies**. When a client needs to verify a user's identity, the flow is implemented with **OIDC**.

~~~mermaid
flowchart LR
    HR["HRIS / identity source"] --> IAM["IAM / IGA"]
    IAM --> IDP["IdP + OAuth Authorization Server"]
    IAM --> SCIM["SCIM provisioning"]
    SCIM --> APP["Application / API"]
    USER["User"] --> CLIENT["OIDC client / application"]
    CLIENT --> IDP
    IDP -->|"ID token + access token per flow"| CLIENT
    CLIENT -->|"Access token"| API["Resource Server"]
    API --> POLICY["RBAC / ABAC / JML state"]
    IDP --> AUDIT["Audit"]
    API --> AUDIT
~~~

### ID Token and UserInfo

OIDC adds the **ID token** with standard claims such as issuer, subject, audience, expiration, and issued-at time; it may also include **`auth_time`, `acr`, `amr`, `nonce`** depending on conditions/flow. The client must verify **signature, issuer, audience, expiry, nonce, and other OIDC requirements** suited to the client type and flow. **UserInfo** can provide permitted user attributes, which must likewise be protected and checked for subject consistency with the ID token per profile.

The ID token is for the **relying party/client**, not a token for an RS API to treat as access authorization. Conversely, an access token is for the RS; clients should not treat it as an openly readable identity profile format.

### SSO Does Not Mean API Authorization

Successfully logging into an SSO portal does not guarantee that a person:

- Is approved to use every application.
- Has scopes granted for that client.
- Holds an RBAC role on the API being called.
- May view data belonging to another tenant.
- Still has a valid employment relationship if their status changed without session re-evaluation.

This is why **IdP authentication**, **OAuth grant**, **API authorization**, and **JML deprovisioning** must be controlled independently, even when housed within the same IAM platform.

## 15. Authorization Scopes, Consent, and Approvals in the Enterprise

In consumer apps, users may consent to let a client read their own data. In enterprise IAM, **the resource owner and end user do not always have authority to self-approve every grant**. Regulations may require admin consent, business owner approval, SoD, or data classification checks.

A governance structure may include:

| Request Type | Who Decides? | Additional Controls |
| --- | --- | --- |
| Personal calendar app requesting basic scopes | AS policy and user per service model. | Least privilege, scope visibility, grant revocation. |
| SaaS app requesting to read Finance data | Business owner and IAM/IGA per policy. | Tenant restriction, approval, audit, vendor contract. |
| Service client requesting admin scopes | Workload owner, security approver. | Strong client authentication, environment limits, validity period. |
| Client expanding previously granted scopes | Change workflow / new consent when needed. | Never silently elevate privileges via UI config alone. |
| High-risk operations | Resource policy and assurance policy. | Recent authentication/step-up and SoD. |

**A consent screen does not replace business authorization.** A user might consent to a client using `invoice.read`, yet cannot grant permission to read someone else's invoices if business policy forbids it. Conversely, an IdP/AS must not automatically grant sensitive scopes merely because a client requested that scope string in the URL.

### Scope Creep

Clients can gradually accumulate unnecessary scopes. Periodically review:

1. Which clients are still active and have a valid owner?
2. Which scopes have been granted, are actually used, and have documented justification?
3. Are there any APIs/resources/audiences beyond the registered purpose?
4. Have grants belonging to Mover/Leaver users been revoked?
5. Can scopes be downgraded, clients separated by environment, or replaced with workload identity?

## 16. OAuth and Joiner–Mover–Leaver

OAuth in IAM is not just handing out tokens at login. **HR/IGA sources and subject status** must influence new token issuance, refresh permission, and API decisions.

| Event | Accounts and Grants | Tokens/Sessions | Effective Authorization |
| --- | --- | --- | --- |
| **Joiner** | Verify identity, create account for the right person, register needed clients/permissions. | Issue/allow tokens only when effective date, authentication, and policy conditions are met. | Grant least-privilege scopes/roles per approval; do not expose data before start date. |
| **Mover** | Update groups/roles, remove obsolete scopes/grants, enforce SoD. | Revoke or restrict affected grants and sessions; handle old tokens within SLA. | API checks new role permissions, blocking old permissions from still-valid tokens. |
| **Leaver** | Disable account/IdP, revoke related grants and apps, deprovision via SCIM/API. | Revoke refresh tokens, sessions, and handle circulating access tokens. | RS denies access after revocation milestone; check standalone apps/API keys. |
| **Rehire** | Re-link identity via authoritative source, grant new permissions after review. | Do not restore obsolete old grants/refresh tokens. | Do not automatically revert to permissions from previous employment. |
| **Compromise** | Assess user/client/account, temporarily block or revoke trust. | Revoke tokens and rotate credentials, investigate sessions/APIs. | Block high-risk actions, monitor unauthorized usage. |

### Joiner: Do Not Issue Tokens Just Because an Account Exists

HRIS may create an employee record before the start date. IAM/IGA may stage accounts and SCIM users in an inactive state, but the AS/RS must not grant or accept business access merely because the account exists. Preconditions may include **identity proofing, effective date, active status, MFA enrollment, and approval**.

### Mover: Changing Scopes Alone Is Not Enough

Tuong moves from Sales to Finance. The IdP removes the Sales group, yet a prior client still holds a refresh token with a CRM grant scoped to `customer.export`. If the AS still allows refresh or the RS only looks at an old JWT, Tuong can continue exporting data outside his duties.

On Mover, it is necessary to:

- Update desired entitlements, groups, and allowed scopes/grants.
- Revoke or re-bind affected refresh tokens/grants, ensuring no new tokens are issued with old permissions.
- Ensure APIs check current entitlements and user/tenant-scoped resources.
- Define the window during which old access tokens could remain valid and handle it per SLA.
- Check SoD before granting new permissions that conflict with old ones.

### Leaver: Access Tokens Can Persist After IdP Disablement

For a self-contained JWT bearer token, blocking IdP login and revoking refresh tokens **does not automatically delete already-issued tokens**. An RS checking only signature and `exp` may accept the token until expiration. The organization must define an **acceptable latency**, select revocation/current-state check mechanisms, and **verify actual API paths**.

If the user still holds **personal access tokens**, local accounts, SaaS sessions, or vault permissions, those paths must be handled separately during deprovisioning. OAuth does not replace inventory and account reconciliation.

## 17. Java Pseudocode: Verifying Access Tokens and Permissions at the API

In Spring Security or an equivalent resource server platform, standard library components should be used to validate tokens. The following code is **pseudocode for conceptual reasoning**, not a complete production API:

~~~java
// Token has already been verified for signature or introspection by a trusted verifier.
// Never trust claims from client-supplied JSON.
InvoiceDto getInvoice(TrustedAccessToken token, String invoiceId) {
    if (!token.isValid()
            || !token.issuerEquals("https://idp.example.org")
            || !token.hasAudience("finance-api")
            || !token.hasScope("invoice.read")) {
        throw new AccessDeniedException("invalid_or_insufficient_token");
    }

    // Block tokens used as the wrong type or from an unauthorized client.
    if (!token.isAccessToken()
            || !clientPolicy.isApprovedForApi(token.clientId(), "finance-api")) {
        throw new AccessDeniedException("client_not_allowed");
    }

    WorkforceIdentity subject = identityRegistry.current(token.subjectId());
    if (subject == null || !subject.isActive()) {
        throw new AccessDeniedException("identity_not_active");
    }

    Invoice invoice = invoiceRepository.requireById(invoiceId);
    if (!authorizationPolicy.hasRole(subject, "FINANCE_INVOICE_READER")
            || !authorizationPolicy.sameTenant(subject, invoice)
            || !authorizationPolicy.mayReadInvoice(subject, invoice)) {
        throw new AccessDeniedException("resource_not_authorized");
    }

    audit.recordInvoiceRead(
        subject.id(), token.clientId(), invoice.id(), token.safeReference());
    return invoiceMapper.toAllowedDto(invoice);
}
~~~

When a token represents a **workload** via Client Credentials, do not call `identityRegistry.current(token.subjectId())` as if the subject were an employee. The backend must have a **separate policy branch** for service principals, workload identity, tenant, API scopes, and resources. This is why **token type/grant/client identity and user context** must be explicitly modeled.

### Separating Control Steps

~~~text
Authentication/Token Validation:
  valid issuer + signature/introspection + audience + expiry
  correct token type + client binding/sender constraint when required

OAuth Grant Evaluation:
  client granted matching scope for resource
  grant not revoked, audience permitted

Business Authorization:
  active subject/workload + role/ABAC + object/tenant
  SoD, effective dates, transaction conditions

Lifecycle:
  latest Joiner/Mover/Leaver status
  reject revoked permissions even if token was once valid
~~~

A successfully validated access token does not mean the **request must be accepted**. Token validation and business authorization must be two independently testable and monitorable layers.

## 18. Java Pseudocode: Orchestrating Grant Revocation on Leaver

The goal of the Leaver flow is to **prevent new token issuance and address circulating tokens**:

~~~java
// Pseudocode: HR/IGA status comes from a verified source.
RevocationReport onLeaver(TrustedLifecycleEvent event) {
    lifecyclePolicy.assertTrusted(event);
    WorkforceState current = hrRepository.currentState(event.subjectId());

    if (!current.isLeaverEffective()
            || event.revision() < lifecycleLedger.currentRevision(event.subjectId())) {
        return RevocationReport.blocked("not_effective_or_stale");
    }

    // Do not just disable login: revoke grants and refresh tokens.
    idp.disableInteractiveLogin(event.subjectId());
    authorizationServer.revokeAffectedGrants(event.subjectId());
    authorizationServer.invalidateRefreshTokens(event.subjectId());
    sessionService.revokeSessions(event.subjectId());

    // SCIM/connectors handle accounts/roles across applications.
    provisioningCoordinator.deprovisionRequiredTargets(event.subjectId());

    // Check Resource Servers via designed mechanisms:
    // introspection, denylist, current entitlement checks, token TTL...
    RevocationReport report = revocationVerifier.checkEffectiveAccess(
        event.subjectId(), event.effectiveAt());

    if (!report.allMandatoryTargetsVerified()) {
        incidentWorkflow.scheduleRemediation(report);
    }
    audit.persistWithoutSecrets(report);
    return report;
}
~~~

This is only a **logical diagram**. Actual IdP/AS APIs may not support revoking every type of already-issued access token; **coverage gaps** and compensating controls must be explicitly represented instead of self-reporting immediate revocation. The **VERIFIED** status is finalized only after obtaining policy-compliant evidence of effectiveness, not simply after a successful API call.

## 19. Threat Model: Common OAuth 2.0 Security Flaws

| Threat/Flaw | Consequence | Appropriate Control |
| --- | --- | --- |
| **Authorization code interception** | Attacker captures code from redirect. | PKCE S256, exact callback URI, single-use code, and short TTL. |
| **Loose redirect URI** | Code/token redirected to untrusted domain. | Exact redirect matching per profile, callback checks, and open-redirect prevention. |
| **CSRF/login CSRF** | Browser receives an authorization result not belonging to its transaction. | `state` and transaction binding, cookie/session protection. |
| **Authorization server mix-up** | Client exchanges code/token with the wrong AS. | Bind transaction to expected issuer/AS and verify response issuer. |
| **Client impersonation** | Public client ID treated like a secret. | Confidential client authentication; PKCE for public clients. |
| **Token leakage** | Bearer token exposed via URLs, logs, analytics, browser, or repos. | TLS, keep tokens out of URLs, secret handling, sender constraints. |
| **Token substitution/audience confusion** | CRM token accepted by Finance API. | Verify `aud`, issuer, token type, scope, and RS trust. |
| **Weak JWT validation** | Forged tokens or wrong-issuer tokens accepted. | Standard library, algorithm allowlist, trusted JWKS, and claim validation. |
| **Overbroad scopes** | Client holds privileges exceeding integration needs. | Least privilege, admin approval, periodic review, and grant revocation. |
| **Broken object authorization** | Holding `invoice.read` allows viewing another tenant's invoices. | Enforce RBAC/ABAC and object checks at backend/PEP. |
| **Refresh token replay** | Attacker uses stolen token to obtain multiple new access tokens. | Rotation or sender constraint, reuse detection, revoke token family per policy. |
| **Stale token after Mover/Leaver** | Old permissions persist despite HR/IGA status change. | Current-state check, short TTL, introspection/revocation, and readback. |
| **ROPC/implicit legacy** | Password exposure or tokens exposed in front channel. | Migrate to Authorization Code + PKCE and appropriate mechanisms. |
| **Client secret in SPA** | Anyone can extract the secret and impersonate the client. | Never place secrets in distributed clients; use public client/BFF model. |
| **Ownerless service principal** | Grants/keys live long after the application is retired. | Inventory, owner reviews, rotation/decommissioning. |

**Do not reduce all attacks to “password leaked.”** OAuth has trust boundaries spanning client, Authorization Server, Resource Server, browser, tokens, and IAM sources; failure at any boundary can undermine controls.

### When to Choose Sender-Constrained Tokens

A bearer token can be presented by anyone holding the token string. **DPoP** or **OAuth mTLS** can bind a token to a client's key/certificate in architectures that support it, reducing the risk of token replay by someone who only possesses the string. In return, it requires key management, time/replay windows, proof validation, and client compatibility. These **do not eliminate** risks when an application itself is compromised or API authorization is broken.

## 20. Auditing, Monitoring, and Reconciliation

For OAuth in IAM, effective auditing must trace **user or workload → client → grant → token → API → resource** and back to HR/IGA events.

| Log Source | Metadata to Collect | Audit Question |
| --- | --- | --- |
| **Client registration** | Client ID, owner, environment, redirect URIs, credential type, allowed grants/scopes. | Who registered and is accountable for this client? |
| **Authorization request** | Transaction ID, issuer, client, scope/resource, policy result. | Which permissions did the client request, and in what context? |
| **Authentication/SSO** | Subject ID, `auth_time`, verified method/assurance, result. | Was the user authenticated properly under policy? |
| **Token issuance** | Client, grant type, audience, scopes, token reference, timestamp, and TTL. | What credential scope did the AS issue? |
| **Refresh/revocation** | Token family/metadata, rotate/revoke outcome, reason, and timestamp. | Why was a token still renewed or blocked? |
| **Resource access** | Subject/workload, client, audience, action, resource ref, allow/deny, policy version. | Which permissions and resources drove the API decision? |
| **JML changes** | HR event, `effectiveAt`, revision, roles before/after, deprovision readback. | On Mover/Leaver, which access paths remained? |
| **Service identity** | Owner, workload, secret/certificate reference, rotation/expiry, scope. | Are there ownerless or expired credentials? |

**Do not log raw access tokens, refresh tokens, client secrets, authorization codes, PKCE verifiers, passwords, or session cookies.** For tokens, use safe IDs/references (when allowed by profile) or protected reference hashes for correlation, avoiding turning logs into credential stores.

### Useful Operational Metrics

- **Token issuance by client/grant:** token issuance volume and variance, separating `client_credentials` from user-facing flows.
- **Unexpected scope growth:** clients/grants acquiring sensitive scopes beyond baseline.
- **Invalid audience/issuer attempts:** API rejections for wrong-issuer or wrong-API tokens.
- **PKCE/redirect validation failures:** risk of misconfigured or attacked authorization flows.
- **Refresh token reuse signals:** detection events where a rotated token was reused.
- **Client credential age:** secrets/certificates nearing expiration or lacking an owner.
- **Lifecycle revocation latency:** time from Mover/Leaver `effectiveAt` until the RS stops allowing old permissions.
- **Orphaned grants:** grants/tokens/clients tied to invalid users or workloads.
- **Deprovisioning verification coverage:** percentage of APIs and target systems with revocation evidence.

A dashboard tracking only revoked token counts **does not prove security**: if an RS still accepts old JWTs or non-OAuth API keys remain, deprovisioning has not met its goal.

## 21. Practical Scenario: Integrating a Finance Application and Handling Mover

### Context

The company deploys **Expense Portal** so employees can view approved invoices. Users log in centrally with OIDC; the backend obtains an OAuth access token to call the **Finance API**. Finance compliance forbids reading another tenant's documents and forbids payment approval by unauthorized personnel.

### Step 1 – Client Registration and Policy

The IAM team registers client `expense-portal` with an exact redirect URI, Authorization Code + PKCE, `invoice.read` scope, and an appropriate authentication profile. The client secret (if any) resides strictly in the confidential backend. The Finance API accepts tokens with the right issuer and `aud`, then evaluates RBAC/ABAC.

### Step 2 – Joiner

Lan joins Finance. HRIS sends subject ID, effective date, and role; IAM/IGA verifies and provisions an IdP account with approved entitlements. The app may pre-provision the user via SCIM, but denies access before the effective date. Lan enrolls MFA/passkey through protected enrollment.

### Step 3 – Login and Token Acquisition

Lan opens Expense Portal; the client generates `state` and PKCE verifier and sends an authorization request. The IdP requires authentication per policy and issues a code. The client exchanges the code with PKCE for tokens; with OIDC, the client verifies the ID token to establish a session and sends an appropriately scoped/audience access token to the Finance API.

The API requires both the `invoice.read` scope **and** the matching Finance role, checking that the invoice belongs to the right tenant. If Lan tries to call the API for another tenant's invoice using a valid token, the API must deny it.

### Step 4 – Mover to Another Department

After several months, Lan transfers to Sales. IAM/IGA removes Finance roles, replaces entitlements with Sales roles, and reviews Expense Portal OAuth grants. An unexpired Finance access token might still exist in the browser/application. Therefore:

1. The AS blocks issuing new tokens or refreshing disallowed grants.
2. The RS checks current entitlements and user status within SLA.
3. Affected sessions and tokens are revoked/restricted where supported by the platform.
4. SCIM/connectors update Finance SaaS; IAM reads back roles and effective access.
5. Controlled testing confirms the Finance API no longer returns data to Lan.

**Do not simply change an IdP group and mark Mover complete.**

### Step 5 – Leaver

When Lan leaves the company, HRIS emits a Leaver event. IAM disables the IdP account, revokes related grants/refresh tokens, revokes sessions, deprovisions applications, and instructs RSs to block access. Then it performs readback across accounts, permissions, local sessions, and API credentials in the inventory.

### Step 6 – Auditing Results

The IAM team records the HR event ID, effective timestamp, user/client mapping, number of grants revoked, Finance API authorization check outcomes, `verifiedAt` timestamp, and any unresolved exceptions. If the API still accepts an old token or an account exists outside OAuth, the record remains in a remediation-needed state.

## 22. OAuth 2.0 Test Suite in IAM

| ID | Test Scenario | Expected Outcome |
| --- | --- | --- |
| O01 | Valid Authorization Code + PKCE S256, correct `state` and redirect. | Client exchanges code once; RS accepts token matching audience. |
| O02 | Client sends code with wrong `code_verifier`. | Token endpoint rejects. |
| O03 | Reusing an authorization code already exchanged for tokens. | Code replay rejected. |
| O04 | Callback carries a `state` different from the original transaction. | Client refuses to exchange code or establish session. |
| O05 | Redirect URI is not on the registered list. | AS rejects authorization request per policy. |
| O06 | Public SPA embeds a client secret in its bundle and claims to be confidential. | Design flagged insecure; do not rely on extractable secrets. |
| O07 | Finance API receives a token with an audience intended for CRM. | RS rejects despite valid issuer signature. |
| O08 | JWT access token has invalid signature, wrong issuer, or is expired. | RS rejects. |
| O09 | Client sends an ID token instead of an access token to the Finance API. | RS rejects due to wrong token type/audience. |
| O10 | Client sends access token in query string. | Security design/test fails; require `Authorization` header or standard mechanism. |
| O11 | Token has `invoice.read` scope, but user lacks Finance role. | RS denies action. |
| O12 | Finance user holds role but accesses another tenant's invoice. | Resource-level ABAC denies. |
| O13 | Client requests unapproved `payment.approve` scope. | AS refuses to grant out-of-policy scope. |
| O14 | Refresh token is rotated and old token is reused. | Enforce reuse detection/revocation per policy; do not issue unauthorized tokens. |
| O15 | User is disabled but holds a self-contained JWT access token. | RS blocks access per designed revocation/current-state/SLA mechanism; record evidence. |
| O16 | Stale Mover event arrives after Leaver. | Do not recreate grants or roles; check revision and latest HR state. |
| O17 | Client Credentials token is treated as a user token with a fake user ID assigned. | Block flawed assumption; enforce dedicated workload policy. |
| O18 | Service client requests a token with scope exceeding staging boundaries. | AS/RS denies unapproved production privileges. |
| O19 | Client secret is rotated or revoked. | Old credential cannot obtain new tokens; valid new credential succeeds. |
| O20 | BFF handles valid callback, but session cookie lacks CSRF protection. | Security test fails until CSRF/session policy is fixed. |
| O21 | AS returns response from an issuer different from the one selected for the transaction. | Client detects mix-up and rejects. |
| O22 | SCIM disables user, but an application-specific API key remains active. | Deprovisioning incomplete; revoke key and verify. |
| O23 | API receives an opaque token and tries to parse it directly as JWT. | Incorrect design; use appropriate introspection/trust path. |
| O24 | JWT specifies `alg` or key reference outside allowlist. | Verifier rejects; never fetch keys from token-controlled sources. |
| O25 | User logs in via SSO before Joiner effective date. | No business access granted; lifecycle gating remains enforced. |

### Positive Control and Negative Tests

Before concluding that a token was rejected for audience or permission reasons, confirm the API is operational using an **authorized positive control**. HTTP 404/503 caused by a wrong URL or service outage does not prove OAuth validation works. Test logs should record **reason codes and safe metadata**, without storing real tokens.

## 23. Self-Check Questions

**Question 1.** Is OAuth 2.0 a complete user login protocol?

**Answer:** No. OAuth 2.0 is a resource access authorization framework. **OIDC** adds a standardized user authentication layer using ID tokens, UserInfo, and corresponding validation rules.

**Question 2.** Does an access token with the `invoice.read` scope allow reading every invoice in the company?

**Answer:** No. Scope is only part of the granted API capability. The Resource Server must still check subject/client, tenant, role, invoice attributes, and business policy.

**Question 3.** What problem does PKCE solve? Does it replace `state` or redirect URI validation?

**Answer:** PKCE binds the authorization code to a `code_verifier`, reducing the risk of a stolen code being exchanged for tokens. It **does not replace** `state` checks, redirect URI validation, issuer validation, or token/session protection.

**Question 4.** Why should a client secret not be placed in mobile apps or SPAs?

**Answer:** Code/applications distributed to users allow secrets to be extracted; they cannot be treated as confidential client credentials. Use a public client + PKCE model or a backend that protects the secret.

**Question 5.** How do an access token and an ID token differ?

**Answer:** An access token is used to call an authorized **Resource Server**. An **OIDC** ID token is for the client to verify the user authentication event. Do not use an ID token as an API access token.

**Question 6.** Why can a JWT access token still work after a Leaver's IdP account has been locked?

**Answer:** If the API only checks signature and `exp`, an unexpired self-contained token can still be accepted. Revocation/current-state checking within SLA and permission verification at the RS are required.

**Question 7.** Does Client Credentials mean a service account is logging in on behalf of a specific employee?

**Answer:** No. Client Credentials primarily represents the **client/workload itself**; it must have separate technical permissions and lifecycle governance. Do not assign user roles to workload tokens arbitrarily.

**Question 8.** Does OAuth 2.0 replace SCIM in Joiner–Mover–Leaver?

**Answer:** No. OAuth issues tokens for API access; SCIM/connectors synchronize accounts and groups. IAM still needs to manage grants, sessions, entitlements, and actual permissions across each target system.

**Question 9.** If a departing user's refresh token has been revoked, can all access tokens be marked revoked?

**Answer:** Not yet. Revoking a refresh token blocks issuing new access tokens under that grant, but already-issued access tokens may still be accepted. RS paths, sessions, and standalone credentials must be checked.

**Question 10.** Why can a JWT token with a valid signature from the AS still be rejected at the Finance API?

**Answer:** The token may have the wrong audience, scope, token type, workforce status, or insufficient permissions on the specific resource. A valid signature is only one condition for accepting a request.

## 24. Implementation Checklist and Reference Standards

Checklist before deploying OAuth 2.0 to production:

1. **Define purpose:** Does the app need pure API authorization or also user login via OIDC?
2. **Inventory roles:** Client, AS, RS, subjects, workloads, and trust sources.
3. **Choose grant:** Prefer Authorization Code + PKCE for user-facing apps; Client Credentials for suitable workloads; avoid weak legacy flows for new systems.
4. **Register client:** Redirect URI, scope, audience, client authentication, and owner per environment.
5. **Protect flow:** `state`, PKCE S256, exact redirect, issuer binding, single-use code, and short lifetime.
6. **Validate tokens:** Issuer, audience, signature/introspection, expiry, scopes, token type, sender constraint when applicable.
7. **Separate business authorization:** RBAC/ABAC, SoD, tenant/resource, and user/workload status.
8. **Manage credentials:** Access/refresh tokens, client secrets/keys, rotation, incident response, and revocation.
9. **Integrate JML:** Provision accounts/grants on Joiner, adjust and revoke old permissions on Mover, block all live paths on Leaver.
10. **Reconcile and audit:** Store evidence safely, measure revocation latency, and test actual API access paths under control.

Foundational standard documents useful for verifying technical requirements:

| Document | Topic |
| --- | --- |
| **RFC 6749** | OAuth 2.0 Authorization Framework. |
| **RFC 6750** | Bearer Token Usage. |
| **RFC 7636** | Proof Key for Code Exchange (PKCE). |
| **RFC 8252** | OAuth 2.0 for Native Apps. |
| **RFC 8414** | Authorization Server Metadata. |
| **RFC 9700** | OAuth 2.0 Security Best Current Practice. |
| **RFC 7009** | OAuth 2.0 Token Revocation. |
| **RFC 7662** | OAuth 2.0 Token Introspection. |
| **RFC 9068** | JWT Profile for OAuth 2.0 Access Tokens. |
| **OpenID Connect Core 1.0** | Authentication layer on OAuth 2.0, ID token, and UserInfo. |

When implementing products or ensuring standards compliance, **read the official specifications, keep library versions up to date, and check provider profiles**, rather than relying on brief lesson snippets.

---

**Key Takeaway:** **OAuth 2.0 manages delegation allowing clients to access APIs with tokens; OIDC adds user identity authentication.** An IAM system must protect both **token issuance flows (Authorization Code + PKCE or Client Credentials as needed), token validation, scope/audience, RBAC/ABAC, lifecycle of grants/sessions/credentials, and auditing**. In **Joiner–Mover–Leaver**, the goal is not only issuing tokens on time, but also **preventing old permissions from remaining effective at the Resource Server after a role or organizational relationship has changed**.
