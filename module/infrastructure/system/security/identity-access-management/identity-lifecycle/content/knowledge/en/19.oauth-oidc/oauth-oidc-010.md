# OIDC Discovery: Finding OpenID Provider Configuration Safely in the IAM Lifecycle

**OIDC discovery** is the mechanism enabling a **Relying Party (RP)** — an application using OpenID Connect (OIDC) — to fetch and understand **metadata published by an OpenID Provider (OP)** instead of manually configuring every endpoint and capability. Metadata is typically served as JSON at `/.well-known/openid-configuration` constructed from the **issuer**. From this, the RP learns where to start authentication, where to exchange authorization codes for tokens, where to fetch public keys to verify signatures, and which capabilities the OP advertises.

For example, a company runs an IdP with **issuer** `https://login.example.invalid/workforce`. The RP is configured to trust this issuer, queries OIDC metadata at `https://login.example.invalid/workforce/.well-known/openid-configuration`, checks that the `issuer` field matches exactly, and then uses the appropriate endpoints. When the IdP rotates signing keys, metadata points to the **JWKS URI**, where the RP downloads current public keys to validate ID tokens. However, **fetching metadata successfully does not automatically mean every returned URL or token is trustworthy**.

This lesson belongs to the **OAuth and OIDC** chapter of the **IAM identity lifecycle management** module under the **Joiner–Mover–Leaver (JML)** model. The focus is the discovery mechanism, **trust boundaries**, **verifying issuers/keys/tokens**, operating multiple IdPs/tenants, and connecting **IdP, SSO, SCIM, RBAC/ABAC**, service accounts, auditing, and residual access control. The goal is not merely “knowing the well-known URL,” but **knowing when discovered data can be used and when it must be rejected**.

> **Foundational thesis:** Discovery supplies **configuration details about an OP already selected by policy**; it does not verify user identities, register clients, create application accounts, or prove a user is permitted to access resources.

## 1. Concepts That Must Be Separated

| Concept | Responsibility | Do Not Confuse With |
| --- | --- | --- |
| **OpenID Provider (OP)** | Service authenticating users and supplying OIDC identity results. | Applications consuming OIDC. |
| **Issuer (`iss`)** | Identifier of the OP, used to verify where an ID token was issued. | Company display name or email domain. |
| **Relying Party (RP)** | OIDC application requesting and verifying authentication results. | Any resource server verifying only access tokens. |
| **OIDC Provider Discovery** | Fetching OP metadata at a well-known URL derived from the issuer. | Searching arbitrarily across Internet IdPs. |
| **Issuer discovery / WebFinger** | Can help locate an issuer from an input identifier in permitted models. | Proof that the person supplying the input owns that account. |
| **Home realm / IdP discovery** | Decides which IdP a user/tenant is routed to. | Metadata discovery after selecting an issuer. |
| **OIDC client registration** | Registering client, redirect URIs, client auth method, and policies. | Happening automatically merely because metadata exists. |
| **JWKS** | JSON Web Key Set, public keys published by the OP for supported functions. | User secrets, employee IDs, or access tokens. |
| **SCIM provisioning** | Creating/updating/disabling Users/Groups in target systems when supported. | OIDC login or OIDC discovery. |
| **Authorization (RBAC/ABAC)** | Deciding what an authenticated subject may do on resources. | Verifying an ID token signature. |

### 1.1. Where Do OIDC and OAuth 2.0 Differ?

**OAuth 2.0** is primarily an authorization framework: a client obtains resource access via an authorization server under an appropriate grant. **OIDC** adds an identity layer over OAuth 2.0: the RP requests the `openid` scope, receives and validates an **ID token** per OIDC rules, and may additionally call UserInfo if supported.

**OIDC discovery** describes **OpenID Provider metadata**. An **OAuth 2.0 Authorization Server** may also publish metadata under **RFC 8414**. The two documents and well-known URI construction rules are related yet **must not be assumed identical**, especially when the issuer contains a path; see section 3.

### 1.2. The Issuer Address Is the OP's Identity

An issuer can be an HTTPS URL with a path, such as `https://login.example.invalid/workforce`. A multi-tenant product may publish distinct issuers per tenant. In OIDC, the RP must verify that **the `issuer` in metadata** equals the designated issuer, and **`iss` in the ID token** matches the issuer the RP trusts for that transaction.

Do not shorten an issuer to its hostname or do fuzzy matching. The following two issuers are not automatically equivalent:

~~~text
https://login.example.invalid/tenant-a
https://login.example.invalid/tenant-b
~~~

Even with the same hostname and OP software, they can represent **two distinct identity boundaries**. Avoid accepting tokens from tenant B merely because signing keys or domain names resemble tenant A.

## 2. Discovery Flow from Issuer to Login Session

~~~mermaid
sequenceDiagram
    autonumber
    participant RP as Application / RP
    participant REG as Tenant / Issuer Registry
    participant OP as OpenID Provider
    participant JWKS as JWKS Endpoint
    participant USER as User's Browser
    RP->>REG: Select permitted issuer for tenant
    REG-->>RP: https://login.example.invalid/workforce
    RP->>OP: GET issuer + /.well-known/openid-configuration
    OP-->>RP: Provider Metadata JSON
    RP->>RP: Validate exact issuer, endpoints, and capabilities
    RP->>JWKS: GET jwks_uri when needed
    JWKS-->>RP: Public JSON Web Keys
    RP->>RP: Select algorithm/key per policy
    USER->>RP: Start login
    RP-->>USER: Redirect to authorization_endpoint with state + PKCE
    USER->>OP: Authenticate, MFA, consent/policy per flow
    OP-->>USER: Callback with authorization code + state
    USER->>RP: Deliver callback
    RP->>OP: Valid token request + code_verifier
    OP-->>RP: ID token and tokens per flow
    RP->>RP: Validate signature, iss, aud, exp, nonce when needed
    RP->>RP: Link identity/account, check lifecycle and permissions
~~~

Checkpoints in the diagram span **multiple stages**: choosing the OP; loading/validating config; authenticating; verifying the ID token; and only then linking accounts and authorizing. **Never skip token validation** merely because metadata was fetched over HTTPS.

### 2.1. Responsibilities at Each Layer

1. **Identity/tenant registry:** decides which issuer is allowed for an app/unit. This is a **trust decision**.
2. **Discovery client:** fetches metadata for the right issuer and validates published config. This is **capability discovery**.
3. **OIDC client:** builds authorization requests and completes flows, preventing CSRF/replay per profile. This is **executing authentication**.
4. **Token verifier:** validates ID tokens from a trusted OP per policy. This is **verifying identity proof**.
5. **IAM/application:** links subjects to accounts, checks JML status and RBAC/ABAC rights. This is **lifecycle governance and authorization**.
6. **Auditing/reconciliation:** proves grant/revocation decisions are reflected across target systems.

If one layer fails, never compensate by disabling checks at another layer.

## 3. Well-Known URL: Constructing the OIDC Discovery Address

In **OpenID Connect Discovery 1.0**, metadata is accessed from an issuer by **appending `/.well-known/openid-configuration` to the issuer path** per specification rules.

| Approved Issuer | OIDC Discovery URL |
| --- | --- |
| `https://id.example.invalid` | `https://id.example.invalid/.well-known/openid-configuration` |
| `https://id.example.invalid/workforce` | `https://id.example.invalid/workforce/.well-known/openid-configuration` |
| `https://id.example.invalid/tenant-a` | `https://id.example.invalid/tenant-a/.well-known/openid-configuration` |

**Note:** These URLs are **illustrative examples**, not live endpoints. Never guess an issuer from a URL pattern, hostname, or email domain alone; choose an authoritative issuer first, then construct the discovery URL.

### 3.1. Do Not Confuse OIDC Discovery Rules with RFC 8414

**OAuth 2.0 Authorization Server Metadata (RFC 8414)** uses a different well-known pattern. Particularly when an issuer has a path, where the well-known segment sits in an OAuth metadata URL **can differ** from how OIDC Discovery 1.0 places `openid-configuration`.

Example with issuer `https://id.example.invalid/workforce`:

~~~text
OIDC Discovery 1.0:
https://id.example.invalid/workforce/.well-known/openid-configuration

RFC 8414 OAuth Authorization Server Metadata:
https://id.example.invalid/.well-known/oauth-authorization-server/workforce
~~~

**Do not swap the two addresses merely because both are well-known metadata.** An OP may serve multiple metadata endpoints per capability, yet the RP must pick the **mechanism and address** matching the active protocol/client, validate `issuer`, and reject wrong-tenant metadata.

### 3.2. Baseline Requirements When Fetching Metadata

- Use **HTTPS/TLS** under an appropriate trust model; disallow unprotected HTTP for ordinary OIDC issuers.
- Restrict fetch targets to **configured issuers or those selected from a trusted tenant registry**.
- Validate URLs, hosts, redirects, and network access policies to prevent **Server-Side Request Forgery (SSRF)** from user input.
- Verify HTTP status, JSON content type, size/time limits, parsing errors, and required fields.
- Reject metadata whose `issuer` differs from the requested issuer, even across tenant/path, scheme, or hostname.
- Do not assume all endpoints share the same hostname; if the OP advertises a different-host endpoint, verify it against trust contracts and security policies.
- Implement cache bounds, outage handling, and monitoring for metadata changes.

**Especially in multi-tenant setups:** Never let users submit `issuer=https://arbitrary.example/` and have the backend fetch it, treating any returned JSON as trusted. That introduces both **SSRF** and **issuer mix-up / token confusion**.

## 4. What Does Provider Metadata Contain?

An OIDC Discovery document includes fields defined by OpenID Connect Discovery 1.0 alongside optional attributes or vendor extensions. The RP must specify which fields are **mandatory for its supported profile** and which are optional features.

### 4.1. Particularly Important Fields

| Metadata Field | Role | What to Verify |
| --- | --- | --- |
| `issuer` | OP identifier. | **Exact match** with RP-approved issuer; ID token `iss` must also match. |
| `authorization_endpoint` | Where browsers send authorization requests. | Valid URL, compliant with HTTPS and trust policy. |
| `token_endpoint` | Where clients exchange authorization codes or execute supported grants. | Required for Authorization Code; verify client authentication and TLS. |
| `jwks_uri` | Location of public JSON Web Key Set. | Trusted source, cache/rotation governance; use only permitted keys. |
| `response_types_supported` | `response_type` values advertised by the OP. | Includes `code` if the RP uses Authorization Code flow. |
| `subject_types_supported` | Supported subject identifier types, such as `public`/`pairwise`. | Understand client/sector-specific `sub` variations under pairwise. |
| `id_token_signing_alg_values_supported` | ID token signing algorithms supported by the OP. | Intersect with RP's **algorithm allowlist**; never auto-accept `none`. |
| `scopes_supported` | Scopes advertised as supported by the OP. | Capability info only; does not prove the client was granted scopes. |
| `claims_supported` | Claims the OP advertises it may provide. | Does not guarantee every claim is always present or returned to every user. |
| `userinfo_endpoint` | Endpoint to fetch user claims when supported. | Appropriate scope/token rights; match `sub` per OIDC rules. |
| `token_endpoint_auth_methods_supported` | How clients authenticate to the token endpoint. | Use the method registered/allowed for the client. |
| `code_challenge_methods_supported` | PKCE methods advertised when this metadata is supported. | If using PKCE, prefer `S256` per security profile. |
| `acr_values_supported` | Authentication Context Class values potentially supported. | Semantics defined by OP/policy; do not treat strings as assurance without evaluation. |
| `end_session_endpoint` | Logout endpoint potentially advertised by extension. | Do not assume all OPs support federated logout identically. |

**Note on mandatory status:** fields like `issuer`, `authorization_endpoint`, `jwks_uri`, `response_types_supported`, `subject_types_supported`, and `id_token_signing_alg_values_supported` are core under OIDC Discovery; `token_endpoint` necessity depends on supported flows, and **Authorization Code** definitely requires a usable token endpoint. Never assume every row in the table is mandatory across every provider or protocol.

### 4.2. Minimal Metadata JSON Example for Authorization Code

~~~json
{
  "issuer": "https://login.example.invalid/workforce",
  "authorization_endpoint": "https://login.example.invalid/workforce/oauth2/authorize",
  "token_endpoint": "https://login.example.invalid/workforce/oauth2/token",
  "jwks_uri": "https://login.example.invalid/workforce/keys",
  "userinfo_endpoint": "https://login.example.invalid/workforce/userinfo",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "scopes_supported": ["openid", "profile", "email"],
  "claims_supported": ["sub", "iss", "aud", "exp", "iat", "name", "email"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"],
  "code_challenge_methods_supported": ["S256"]
}
~~~

This is an **educational example**, not metadata pulled from a real IdP. A provider may advertise additional algorithms, grants, response types, endpoints, subject types, and extensions. The RP must verify **compatibility across metadata, client registration, and security policy**, rather than picking “the weakest method so login works.”

### 4.3. Metadata Describes Capabilities, Not Grants

- OP advertising `email` in `scopes_supported` **does not mean** every RP may fetch everyone's email.
- OP advertising `userinfo_endpoint` **does not mean** users hold rights to every API.
- OP advertising `code` in `response_types_supported` **does not mean** the client registered a valid redirect URI.
- OP advertising `groups` in `claims_supported` (as an extension) **does not mean** all application roles come automatically from claims.
- Having `jwks_uri` **does not mean** every JWT signed by a key found there has a valid issuer/audience.

**Discovery ≠ registration ≠ authentication ≠ authorization.** This is the single most critical distinction to prevent “working” configurations that lack real controls.

## 5. `jwks_uri` and ID Token Signature Verification

### 5.1. What Is JWKS?

A **JSON Web Key Set (JWKS)** is a document containing one or more JWKs. When an OP signs ID tokens with asymmetric algorithms, the RP typically downloads **public keys** from `jwks_uri` and uses them to verify signatures. Common JWK attributes:

| Attribute | Meaning |
| --- | --- |
| `kid` | Key ID, helps select the matching key in a key set; not an issuer identifier. |
| `kty` | Key type such as `RSA` or `EC`. |
| `use` | Intended key usage if published (e.g., `sig`). |
| `alg` | Intended algorithm if published. |
| `n`, `e` | Public RSA key components in matching JWKs. |
| `crv`, `x`, `y` | Public EC key components in matching JWKs. |

**Abbreviated** JWKS example explaining structure (invalid key size, unusable for real verification):

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "illustrative-modulus-not-a-real-key",
      "e": "AQAB"
    }
  ]
}
~~~

**Never copy this sample into production.** Real systems require valid OP-provided keys, TLS/trust verification, algorithm compatibility, and rotation updates. The OP's private key is **never** published in JWKS.

### 5.2. Picking the Right Key Is Not Enough to Accept a Token

When the RP receives an ID token, it must validate per OIDC Core and the active profile, including at minimum:

1. Token is the **expected type** (ID token) processed in the right flow/object.
2. Signature verifies with a key **bound to the trusted issuer** and an allowed algorithm.
3. Token's `iss` **matches exactly** the issuer selected by the RP for the transaction.
4. `aud` contains the RP's **client ID**; when multiple audiences exist, check associated rules such as `azp` when applicable.
5. `exp` is unexpired; other time fields like `iat` and `auth_time` are checked when required by profile/policy.
6. `nonce` matches if the RP sent a nonce and the profile requires verification.
7. Subject `sub` links to the right application account/identity per authoritative data sources.

**Note:** `kid` only helps look up a key within a single JWKS. If two issuers happen to share a `kid`, **never borrow another issuer's key**. Never fetch a `jku`, `x5u`, or arbitrary key URL from an untrusted JWT header unless governed by strict design and allowlists.

### 5.3. Key Rotation Readiness

An OP can add a new signing key before switching to it, retain the old key while old tokens remain valid, and then remove the old key per policy. The RP must:

- Cache JWKS with bounded lifetimes to avoid per-request fetches that add load or create DoS vectors.
- Perform bounded refreshes upon encountering an unknown `kid`, rate-limiting to prevent thundering-herd fetches.
- Preserve the **`issuer → metadata → jwks_uri → JWKS`** binding during refreshes.
- Never accept tokens lacking valid signatures when the JWKS endpoint fails.
- Monitor abnormal metadata/JWKS changes, certificate/trust errors, or sudden widespread token rejections.
- Test rotation with **key overlap windows** and the RP's actual caching behavior.

**Never fix an “unknown `kid`” error by turning off signature validation.** Investigate the JWKS URI, key ID, cache, issuer, rotation timing, and key distribution plan between OP and RP.

## 6. Initiating OIDC Authorization Code After Discovery

Once metadata and client configuration are valid, the RP can start the OIDC flow via `authorization_endpoint`. Modern apps typically use **Authorization Code flow** with **PKCE** under applicable security configs.

~~~mermaid
flowchart TD
    A["Issuer/tenant configured as trusted"] --> B["Fetch and validate OIDC metadata"]
    B --> C["Verify authorization/token/JWKS and allowed algorithms"]
    C --> D["RP generates state, nonce when needed, PKCE challenge"]
    D --> E["Browser visits authorization_endpoint"]
    E --> F["IdP: account, MFA, conditional access"]
    F --> G["Redirect to registered redirect_uri with code/state"]
    G --> H{"State and initial session valid?"}
    H -->|No| DENY["Reject, write audit"]
    H -->|Yes| I["Exchange code at token_endpoint + code_verifier"]
    I --> J{"ID token validation passed?"}
    J -->|No| DENY
    J -->|Yes| K["Link iss + sub to identity/account"]
    K --> L["Check JML state and RBAC/ABAC"]
    L --> M["Create session/grant scoped access"]
~~~

### 6.1. Logical Request Example

~~~text
GET https://login.example.invalid/workforce/oauth2/authorize
  ?response_type=code
  &client_id=finance-portal
  &redirect_uri=https%3A%2F%2Ffinance.example.invalid%2Foidc%2Fcallback
  &scope=openid%20profile
  &state=<random-state-bound-to-login-transaction>
  &nonce=<nonce-for-id-token-binding>
  &code_challenge=<derived-from-code-verifier>
  &code_challenge_method=S256
~~~

This is a parameter illustration, **not a runnable URL**. The RP must manage `state`, `nonce`, and `code_verifier` per session and profile; token endpoint, client authentication, and redirect URIs must match **registered client data**. Discovery endpoints **do not create client IDs, client secrets, or redirect URIs on an organization's behalf**.

### 6.2. Distinguishing Token Types

| Artifact | Purpose | Warning |
| --- | --- | --- |
| **ID token** | RP receives OP's identity result. | Never use as an access token for APIs; validate per OIDC. |
| **Access token** | Client calls resource server per granted scope/rights. | May be JWT or opaque depending on setup; do not mechanically apply ID token rules to all access tokens. |
| **Refresh token** | Request new tokens per grant/policy and protection rules. | Has its own lifecycle and revocation policy. |
| **RP session cookie** | Maintain app session after login. | May outlive group/role changes unless re-evaluated. |
| **SCIM provisioning token** | Connector managing Users/Groups at targets via protected API. | Separate technical credential, not an employee ID token. |

Discovery does not confirm whether an access token meant for another API works here. The **Resource Server** must enforce token validation and authorization matching its accepted token/API types, audience, and issuer.

## 7. Two Steps of Discovery: Selecting the Issuer and Fetching Metadata

In practice, “OIDC discovery” often refers to two distinct steps:

### 7.1. Provider Configuration Discovery

The RP **already knows the issuer** or picks it from a trusted catalog. It uses `/.well-known/openid-configuration` to discover endpoints, algorithms, and capabilities. This is the core pattern for most enterprise applications: **trusted issuer first, metadata fetched second.**

### 7.2. Issuer Discovery via WebFinger in Supported Models

OIDC Discovery also describes using **WebFinger** to locate an issuer from a user hint such as `acct:an@example.invalid` when architecture, IdP, and policy permit. Conceptual response structure:

~~~json
{
  "subject": "acct:an@example.invalid",
  "links": [
    {
      "rel": "http://openid.net/specs/connect/1.0/issuer",
      "href": "https://login.example.invalid/workforce"
    }
  ]
}
~~~

**WebFinger is neither proof that the person typing the identifier owns the account**, nor permission for the RP to trust any discovered issuer URL. Issuer selection must still be bounded by a **tenant allowlist, verified domain mapping, partner policy, and network access limits**. If an external discovery source returns an unfamiliar issuer, never auto-trust it.

### 7.3. Home Realm Discovery and Multi-Tenant Registry

In a multi-organization system, the process typically follows:

~~~text
1. Identify permitted tenant (e.g., tenant ID from app configuration).
2. Select registered issuer for that tenant.
3. Fetch OIDC metadata for that issuer.
4. Verify metadata.issuer === selected issuer.
5. Use endpoints/keys tied to that issuer.
6. Create login transaction bound to tenant + issuer + client ID.
7. On callback: verify state, iss, aud, and client context.
8. Only then link (iss, sub) to target account.
~~~

**An email domain typed on a login screen is a routing hint, not an authentication signal.** In B2B/multi-tenant setups, enforce domain verification and organizational mapping; never treat any arbitrary email domain as a valid OP.

## 8. Issuer and Subject: Safe User Linking

### 8.1. Use `(iss, sub)` Instead of Email Alone

In OIDC, `sub` identifies a subject **within an issuer's scope**. Applications should store account correlations keyed by **`(iss, sub)`** (or an equivalent mapping with the same boundary), never relying solely on email, full name, or employee ID.

Example:

| Info | Illustrative Value | Meaning |
| --- | --- | --- |
| `iss` | `https://login.example.invalid/workforce` | Authenticating OP/tenant. |
| `sub` | `sub-A8192` | OP-defined subject within issuer scope. |
| IAM identity ID | `person-2048` | Internal IAM/IGA identity record. |
| Employee identifier | `004281` | HR key per HRIS and defined scope. |
| Application account ID | `finance-user-882` | Target account in Finance Portal. |
| SCIM `User.id` | `scim-user-342` | Resource ID issued by the SCIM service provider. |

These fields may point to the same employee yet **are not synonymous**. Emails can change; employee identifiers may differ across rehires or legal entities; `sub` can vary across RPs if the provider uses **pairwise subjects**.

### 8.2. Public Subject vs. Pairwise Subject

- **Public subject:** OP may emit the same `sub` for a person across appropriately configured clients.
- **Pairwise subject:** OP generates different `sub` values per RP mechanism/sector to hinder cross-RP user correlation.

`subject_types_supported` metadata reveals which types the OP can support; it **does not uniquely determine what `sub` value** a given user will receive. Before changing client registrations, issuers, sectors, or pairwise policies, assess impacts on account linking.

**Never auto-merge** two subjects solely by matching email. Cross-application person-level linking must use authoritative IAM sources and controlled verification with an audit trail.

## 9. OIDC Discovery in Joiner–Mover–Leaver

### 9.1. Joiner: OP Discovered, Yet Account May Not Exist

When HRIS creates a new hire record, IAM runs proofing/enrollment and account provisioning per policy. **Discovery can work flawlessly**, yet login still fails because:

- IdP account is not created or not yet active.
- User has not completed MFA.
- SSO client/redirect URI is misconfigured.
- Application has not received SCIM/API User provisioning.
- `(iss, sub)` is not mapped to the target account.
- Application entitlements are not yet approved.

Thus, during Joiner, treat **metadata/trust**, **login flow**, **account binding**, and **permissions** as separate checks. Never disable token validation or self-grant roles to work around a “user not found” error.

### 9.2. Mover: Issuer May Stay the Same While Entitlements Change

Someone transferring from Operations to Finance usually retains the same OP and issuer, while roles/departments/groups in HR/IdP/apps change:

1. HRIS sends an effective Mover event.
2. IAM computes **desired access** per RBAC/ABAC, assignments, and exceptions.
3. Provisioning/SCIM updates application groups/roles.
4. RP keeps using discovery from the **existing issuer** if the identity stays on the same OP.
5. Applications must review old access rights and live sessions/tokens.

**OIDC discovery does not “automatically detect that a user changed roles.”** It only refreshes OP metadata. Updating permissions requires business data, JML events, provisioning, policy evaluation, and reconciliation.

### 9.3. Leaver: Discovery Still Succeeds When Accounts Are Locked

After HR confirms Leaver, the IdP continues serving the exact same metadata and JWKS URLs for everyone else. This is **completely normal**. An RP must never interpret `openid-configuration` returning HTTP 200 as meaning a departed employee's account may log in.

Leaver workflows must:
- Disable/block the IdP account on time.
- Revoke groups/entitlements and target application accounts per policy.
- Assess local logins, sessions, access/refresh tokens, API keys, and standalone credentials.
- Verify actual state at targets; never rely solely on IdP login denial.
- Record evidence and assign remediation owners for targets retaining residual access.

**Blocking a leaver's login is expected**, yet remaining residual access paths must still be closed.

### 9.4. Rehire and Issuer Migration

If a user is rehired, IAM must verify person/employment history and decide whether to reuse or create an account per policy. A trickier case is **switching IdP/issuer** during mergers or tenant migrations.

**Changing issuers can change `(iss, sub)`**, even for the same human. Never map new subjects to old accounts via email alone. A migration plan needs:
- Mapping from verified HR/identity sources.
- Rules for issuing new and retiring old OP accounts/subjects.
- Preserving audit history and account bindings.
- Updating client registrations, redirect URIs/trust/issuers, and RP metadata.
- Checking remaining live sessions/tokens from the old issuer per policy.
- Reconciling entitlements without reviving ungrounded old rights.

## 10. How IdP, SSO, SCIM, RBAC/ABAC, and Discovery Work Together

~~~mermaid
flowchart LR
    HR["HRIS/Contractor source"] --> IAM["IAM/IGA: JML + policies"]
    IAM --> IDP["IdP/OP: accounts, AuthN, MFA"]
    IAM --> SCIM["SCIM/API/manual provisioning"]
    SCIM --> APP["Application accounts, groups, roles"]
    RP["Application / RP"] --> META["OIDC discovery metadata"]
    META --> IDP
    RP --> JWKS["jwks_uri + trusted public keys"]
    JWKS --> IDP
    RP --> LOGIN["OIDC AuthN flow"]
    LOGIN --> IDP
    LOGIN --> APP
    APP --> AUTHZ["Authorization: RBAC/ABAC"]
    AUTHZ --> AUDIT["Readback, access review, audit"]
    AUDIT --> IAM
~~~

The diagram is conceptual, not a literal network routing chart. Interfaces may use separate connectors, clients, and tenants.

| Piece | Solves | Does Not Solve |
| --- | --- | --- |
| **OIDC Discovery** | OP advertises issuer, endpoints, algorithms, and key locations. | Does not grant business rights or lock Leavers. |
| **OIDC Authentication** | OP authenticates; RP validates ID token/login. | Does not ensure User provisioning across all apps. |
| **SSO** | Users reuse centralized authentication sessions across federated apps. | Does not automatically revoke local sessions, tokens, or credentials everywhere. |
| **SCIM** | Manages User/Group resources per provider capability. | Does not replace token validation or prove identity proofing. |
| **RBAC/ABAC** | Decides whether actions/resources are permitted by roles/attributes/context. | Does not replace identity authentication. |
| **Access review/reconciliation** | Verifies permissions remain valid and observed state matches policy. | Does not fix trust/metadata automatically without change control. |

### 10.1. Service Accounts and Workloads

A **workload identity/service account** can use OAuth 2.0 client credentials, private-key JWT, mTLS, or workload federation; that **is not automatically an OIDC human login flow with an ID token**. An authorization server may publish OAuth metadata, yet that does not mean every service account has a human `sub` or needs an SSO portal.

For non-human identities:
- Establish a clear workload owner, purpose, rights, secrets/certificates, and trust bindings.
- Pick the right authorization server/issuer and audience per API contract.
- Validate access tokens for the right token type and resource server policy.
- Manage rotation/revocation and deprovisioning across the workload lifecycle.
- When a human owner becomes a Mover/Leaver, transfer ownership and revoke personal admin rights rather than blindly deleting needed service credentials.

## 11. Discovery Security: Dangerous Mistakes Easily Overlooked

| Risk | How It Happens | Control |
| --- | --- | --- |
| **SSRF from arbitrary issuer URL** | Backend fetches metadata from a user-supplied URL, potentially targeting internal networks. | Issuer allowlist/tenant registry, network and redirect controls, host/scheme restrictions. |
| **Issuer mix-up** | RP pulls metadata/tokens from another tenant yet accepts them as the expected issuer. | Exact match between metadata issuer and ID token `iss`; bind login transaction to tenant. |
| **Algorithm confusion** | RP accepts token-declared algorithms or `none` against policy. | Algorithm allowlist, JWS verification matching key type/policy, never arbitrarily downgrade assurance. |
| **JWKS trust confusion** | Using `kid` without issuer binding, or fetching `jku` from JWT headers. | Separate trusted key set per issuer; fetch only from controlled JWKS URIs. |
| **Untrusted metadata redirect** | Well-known endpoint redirects to an unvetted destination. | Control redirects/TLS/domains; prevent silent trust shifts. |
| **Tampered endpoint config** | OP or config compromised, metadata points to rogue token endpoint. | Change monitoring, owner approvals, policy on cross-domain endpoints. |
| **Stale JWKS/cache** | Key rotation causes RP to reject new tokens or honor retired keys too long. | Bounded TTL/refresh, overlapping rotation, safe fallback. |
| **Account linking via email** | RP auto-merges accounts sharing an email across issuers. | Bind via `(iss, sub)`; identity linking from verified sources. |
| **Misusing metadata as authorization** | RP sees supported scopes/claims and auto-grants roles. | Separate metadata, client grants, and app-side RBAC/ABAC. |
| **Unsafe outage handling** | Endpoint failure leads app to bypass signature/issuer validation to keep logins up. | Fail-safe; bounded last-known-good only when approved; never fail-open. |
| **Secrets/tokens in debug logs** | Logging full OAuth responses/headers/credentials. | Log reason codes/correlation IDs; redact and enforce retention. |

### 11.1. “Has HTTPS” Is Not Enough for Trust

HTTPS protects the channel and verifies server identity under TLS config, yet **any website with a valid HTTPS cert can serve JSON**. The RP should trust metadata only when the issuer **is allowed by policy** and the metadata passes validation checks.

If an application supports multiple organizations, use a tenant registry or controlled discovery mechanism; never enable “accept any issuer with a valid cert.”

### 11.2. Do Not Let Metadata Mutate Client Trust Unboundedly

OIDC discovery can automate **endpoint discovery** or **public key rotation**. Yet changing root issuers, client registrations, redirect URIs, or algorithm policies may require governance/approval based on risk. An OP advertising a new algorithm does not mean the RP should immediately accept it.

## 12. Caching, Outages, and Rotation: Resilient Discovery Operations

### 12.1. Metadata Cache and JWKS Cache Are Two Separate Layers

| Cache | Contents | Purpose | Risk |
| --- | --- | --- | --- |
| **Provider metadata cache** | Issuer, endpoint URLs, capabilities, advertised algorithms. | Avoid calling well-known on every login and reduce network dependency. | Stale metadata points to outdated redirect/token endpoints after config changes. |
| **JWKS cache** | OP's public keys. | Fast token validation and reduced load on JWKS endpoint. | Unknown `kid` during rotation or honoring keys past policy. |
| **Session/token cache** | Sessions and token info per architecture. | Maintain login state and performance. | Sessions outlive role changes/Leaver without a revocation policy. |

**Do not conflate logic:** refreshing JWKS solves unknown `kid` errors, not unprovisioned accounts; refreshing metadata discovers new endpoints, not locking a departed user's session.

### 12.2. When Provider Metadata Is Unavailable

Systems can hit timeouts, TLS/DNS errors, 5xx responses, or corrupt JSON. Responses depend on policy and risk tier:

1. **Never switch issuers** to an unfamiliar provider just to keep logins flowing.
2. **Never disable signature, audience, or issuer validation**.
3. If permitted by design, rely on **previously verified last-known-good metadata/JWKS** within **controlled scope and duration**, never indefinitely.
4. If essential trust info is missing, **fail closed on new flows cleanly** or show a service error instead of allowing “unverified” logins.
5. Alert operators, log correlation IDs, and inspect dependencies and certificates/networks.
6. After recovery, refresh under control, inspect diffs, and run appropriate smoke tests.

The objective is balancing **availability** with **security assurance**, preventing outages from turning into token-validation bypasses.

### 12.3. When the Provider Rotates Signing Keys

Expected sequence example:

~~~text
T0  OP publishes key K_old in JWKS and signs ID tokens with it.
T1  OP adds K_new to JWKS (keeping K_old during overlap).
T2  OP begins signing new ID tokens with K_new.
T3  RP sees new kid -> bounded JWKS refresh -> verifies with K_new.
T4  Unexpired old tokens continue verifying with K_old per policy.
T5  After an appropriate window, OP removes K_old and RP refreshes cache.
~~~

This is a **reference scenario**, not a mandatory rotation schedule for every provider. If the OP removes `K_old` too early or the RP caches `K_old` too long, logins may fail transiently. Coordinate TTLs, token lifetimes, change procedures, and monitoring of `kid`/verification errors.

## 13. Pseudocode for Safe RP Discovery Implementation

The pseudocode below illustrates **configuration initialization** and **ID token validation**; it is not production code or advice to build custom crypto libraries. In practice, use tested, maintained OIDC libraries.

~~~text
function initializeTrustedProvider(tenantId):
    issuer = trustedTenantRegistry.lookupIssuer(tenantId)
    require issuer is configured and HTTPS
    require issuer has no query or fragment

    discoveryUri = oidcDiscoveryUriForIssuer(issuer)
    metadata = fetchJsonWithLimitsAndTrustedNetworkPolicy(discoveryUri)
    require metadata.issuer == issuer

    require validHttpsEndpoint(metadata.authorization_endpoint)
    require validHttpsEndpoint(metadata.token_endpoint)
    require validHttpsEndpoint(metadata.jwks_uri)
    require "code" in metadata.response_types_supported

    allowedAlgorithms = intersection(
        metadata.id_token_signing_alg_values_supported,
        applicationSecurityPolicy.allowedIdTokenAlgorithms
    )
    require allowedAlgorithms is not empty

    keys = loadJwksFromTrustedUri(metadata.jwks_uri)
    cacheProviderBoundToIssuer(tenantId, issuer, metadata, keys, allowedAlgorithms)
    return READY

function validateIdToken(tenantId, originalLoginTransaction, idToken):
    provider = loadTrustedProvider(tenantId)
    require originalLoginTransaction.issuer == provider.issuer
    require originalLoginTransaction.clientId == configuredClientId(tenantId)

    verifiedToken = oidcLibrary.verifySignatureAndClaims(
        idToken,
        allowedAlgorithms = provider.allowedAlgorithms,
        trustedKeys = provider.jwks,
        expectedIssuer = provider.issuer,
        expectedAudience = configuredClientId(tenantId),
        expectedNonce = originalLoginTransaction.nonceIfUsed,
        timePolicy = applicationSecurityPolicy.tokenTimeChecks
    )
    require verifiedToken is valid
    require verifiedToken.subject is present

    binding = lookupAccountByIssuerAndSub(provider.issuer, verifiedToken.sub)
    require binding is verified and belongsToExpectedTenant(tenantId)
    require currentLifecycleStateAllowsAccess(binding.identity)

    return establishApplicationSessionSubjectToAuthorization(binding)
~~~

Production steps also require: secure `state`/PKCE storage; client authentication at the token endpoint per profile; checking `azp`, `auth_time`, and other claims as appropriate; replay defenses; cache/key-rotation/concurrency management; network error handling; per-request authorization; and session protection. **Never replace a standard OIDC library with a toy signature helper.**

### 13.1. Set of Invariants to Maintain

- **Trust invariant:** `metadata.issuer === configuredIssuer`.
- **Token invariant:** `token.iss === configuredIssuer` and `token.aud` targets the handling client.
- **Key invariant:** verification keys belong to the **trusted provider** and algorithms permitted by the RP.
- **Account invariant:** `(iss, sub)` maps to the right verified target identity/account.
- **Lifecycle invariant:** workforce/account state and effective timestamps permit current access.
- **Authorization invariant:** resource rights are checked separately, not inferred from login success alone.

## 14. Troubleshooting: Reading Errors at the Right Layer

| Symptom | Possible Cause | Right Investigation Path |
| --- | --- | --- |
| `404` calling well-known | Wrong path, provider lacks OIDC Discovery at that URL, wrong issuer. | Compare registered issuer, URL construction rule, and OP docs. |
| Metadata has different `issuer` | Wrong tenant/path chosen, bad redirect or trust config. | Reject; check tenant registry and issuer rather than “fuzzy accepting.” |
| Metadata parse error | HTML/proxy response, corrupt JSON, service down. | HTTP status, content type, proxy/routing, parse bounds, and logs. |
| Missing `authorization_endpoint`/`jwks_uri` | Metadata breaks profile or provider omitted fields. | Check OIDC contract and source config; never invent URLs. |
| Missing `code` in response types | Provider/profile does not support active flow. | Assess capabilities and pick an allowed flow rather than disabling checks. |
| `unknown kid` | Key rotation, stale JWKS cache, or wrong issuer. | Bounded refresh; inspect `jwks_uri` and signing keys. |
| `invalid signature` | Wrong key, wrong algorithm, token not from expected OP. | Verify right issuer/keys; never drop signature validation. |
| `invalid issuer` | ID token belongs to another tenant or OP changed issuer. | Block token; investigate registry/migration and trust changes. |
| `invalid audience` | Token meant for another client. | Check client ID and flow; never reuse another app's ID token. |
| `state`/`nonce` mismatch | Callback unbound to login transaction, broken session/cookie, or attack. | Check `state`, `nonce`, cookies/sessions; never drop anti-CSRF. |
| IdP login succeeds, app reports user not found | Account unprovisioned, wrong `(iss,sub)` mapping, SCIM error. | IAM identity binding, target account, provisioning readback. |
| OIDC login succeeds, yet API returns 403 | Missing scope/entitlement or RBAC/ABAC denial. | Investigate AuthZ at resource server; do not reset credentials. |
| Leaver opens app via old session | App session/token unrevoked or local account remains. | Target deprovisioning, session/credential review, reconciliation. |

### 14.1. Investigating by Correlation ID

A login flow may traverse RP → tenant registry → discovery cache → authorization endpoint → token endpoint → JWKS → account mapping → AuthZ. Log **request/correlation ID, `issuerRef`, `clientId`, metadata version/refresh time, `kid`, outcome, and target account ID**, without writing access tokens, refresh tokens, client secrets, private keys, or full ID tokens to logs.

A single correlation ID **is not automatically propagated across every system**; when needed, operations must stitch events via request ID, timestamp, client ID, and account/identity references under data protection policies.

## 15. Auditing, Monitoring, and Accountability

### 15.1. Evidence to Retain

| Event | Appropriate Audit Content | Question Answered |
| --- | --- | --- |
| **Issuer registered/modified** | Tenant, before/after issuer, owner, approval, timestamp. | Who authorized the RP to trust an IdP? |
| **Discovery fetch/cache update** | `IssuerRef`, well-known URL, status, metadata fingerprint/version, timestamp. | Which configuration is the RP relying on? |
| **Endpoint/algorithm change** | Controlled before/after values, policy outcome, reviewer. | Why did the RP alter token/JWKS sources or signing capabilities? |
| **JWKS refresh/rotation** | `IssuerRef`, `kid`, fetch/validation result, cache state. | Did tokens fail due to key rotation or trust issues? |
| **OIDC login outcome** | Correlation ID, client, issuer, reason category, subject ref when present. | Did the flow complete AuthN/validation? |
| **Account binding** | IAM identity ID, `(iss,sub)`, target account ID, verification source. | Who is accessing which account? |
| **JML change and readback** | HR event, effective time, SCIM/API job, actual entitlements. | Were role/relationship changes reflected at targets? |

**Protect logs:** public metadata/JWKS do not make all OAuth traces public information. Tokens, secrets, recovery codes, identity-proofing docs, and private data must not go verbatim into logs. Retention and log access must follow applicable policies.

### 15.2. Operational Metrics

| Metric | Suggested Definition | What Not to Infer |
| --- | --- | --- |
| **Discovery success rate** | Valid metadata fetches ÷ total fetches in scope. | Does not equal login success rate. |
| **Issuer mismatch count** | Times metadata/token issuer mismatched trusted config. | Not every mismatch is an attack; may be misconfig, yet always investigate. |
| **JWKS refresh failure** | Rate of failed or overdue JWKS refreshes. | Never justifies dropping signature validation when elevated. |
| **Unknown-kid recovery time** | Time from new key appearance until RP validates cleanly per policy. | Does not mean another issuer's tokens would be accepted. |
| **Federation login error rate** | Token/callback/config errors ÷ OIDC flows in scope. | Do not lump AuthZ 403s into AuthN failures. |
| **Provisioning-related login failure** | Authenticated logins where app account/mapping isn't ready. | Password resets will not fix broken SCIM. |
| **JML residual-access closure** | Access paths slated for blocking verified blocked on time. | Working metadata does not mean Leavers retain permission. |
| **Unreviewed issuer change** | Trust/endpoint/algorithm changes lacking policy-required owner or approval. | Not merely an ops bug; potential trust boundary risk. |

## 16. End-to-End Scenario: Two Tenants and a Role Change

**Context:** A company runs Finance Portal and a multi-tenant IdP:
- **Tenant A** uses issuer `https://login.example.invalid/tenant-a`.
- **Tenant B** uses issuer `https://login.example.invalid/tenant-b`.
- Finance Portal supports OIDC Authorization Code, PKCE, IdP SSO, and receives account data from IAM/SCIM.
- Employee **Mai** belongs to Tenant A, IAM identity `person-2048`, target account `finance-user-882`.

### 16.1. Joiner: Right Issuer Login, Missing Account

1. IAM picks Tenant A's issuer from HR/tenant registry configuration.
2. RP fetches `/tenant-a/.well-known/openid-configuration`, checks `issuer`, and downloads JWKS.
3. Mai authenticates via IdP and completes MFA.
4. RP validates the ID token with `iss=.../tenant-a`, matching audience and signature.
5. Finance Portal still reports **“user not provisioned”** because a SCIM User-creation job failed.

**Diagnosis:** OIDC discovery and AuthN worked; the failure is in **SCIM/account binding**. IAM must fix provisioning and confirm the target User and approved rights. Never disable signatures, switch issuer to B, or grant out-of-policy roles.

### 16.2. Mover: Role Change Without Issuer Change

Mai moves from general accounting to auditing. Tenant A and the OP do not change, so **OIDC discovery metadata does not necessarily change**. However:
- IAM must remove old accounting entitlements.
- Grant new auditing rights per RBAC/ABAC and approvals/SoD.
- Reconciliation must locate lingering direct rights in the app.
- Issued sessions/tokens must be evaluated per policy when sensitive roles shift.

If Mai can still use a bookmark to open old accounting reports, that is an **authorization and residual access** failure, not a discovery bug.

### 16.3. Leaver: OP Still Publishes Metadata

Mai leaves and her IdP account is disabled. Tenant A's `openid-configuration` URL remains reachable because it serves the **entire tenant**. One cannot infer from this that Mai's account remains active. IAM must:
1. Block AuthN on time.
2. Deprovision app groups/roles and local accounts.
3. Check sessions, tokens, and other API paths.
4. Read back actual state, preserving evidence and owners for remaining gaps.

### 16.4. Multi-Tenant Wrong-Issuer Incident

After a change, the RP fetches Tenant B's metadata while keeping the login transaction bound to Tenant A. If the RP checks only hostname and accepts a `iss=.../tenant-b` token, a Tenant B user could be **mis-bound across trust/accounts** into Tenant A.

Mandatory controls:
- Bind **tenant → issuer → metadata → key set**.
- Reject mismatched metadata issuers.
- Verify ID token `iss`, `aud`, signature, and request context.
- Link subjects by **`(iss,sub)`**, never using email as sole basis.
- Audit configurations, deployments, and mismatch events.

### 16.5. Illustrative Audit Event

~~~json
{
  "eventId": "oidc-discovery-audit-901",
  "timestamp": "2026-11-23T09:45:00+07:00",
  "tenant": "tenant-a",
  "issuerExpected": "https://login.example.invalid/tenant-a",
  "discovery": {
    "uri": "https://login.example.invalid/tenant-a/.well-known/openid-configuration",
    "httpResult": 200,
    "issuerObserved": "https://login.example.invalid/tenant-a",
    "validation": "PASSED",
    "jwksRefresh": "PASSED"
  },
  "relyingParty": {
    "clientId": "finance-portal",
    "policyRef": "oidc-rp-security-v4"
  },
  "lifecycleContext": {
    "identityRef": "person-2048",
    "accountBindingRef": "finance-user-882"
  },
  "verification": {
    "status": "CONFIGURATION_TRUST_VERIFIED",
    "applicationEntitlementState": "CHECKED_SEPARATELY"
  }
}
~~~

This is an **illustrative schema**. A successful discovery config check does not mean a specific login succeeded or an account holds sufficient permissions. In real auditing, separate **metadata verification** from **authentication events** and **entitlement reconciliation**.

## 17. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Guessing issuer from hostname/email. | Picks wrong OP/tenant, crosses trust boundaries. | Tenant registry and verified issuers. |
| Fetching well-known at arbitrary URL from client input. | SSRF or ingesting untrusted metadata. | Issuer allowlist; control requests and redirects. |
| Confusing OIDC path rules with RFC 8414. | 404 or pulling wrong profile metadata. | Build URIs per active spec and issuer path. |
| Checking HTTPS only, skipping `issuer` match. | Could accept another provider/tenant's metadata. | Exact `issuer` validation. |
| Using another issuer's JWKS key on matching `kid`. | Accepts or rejects wrong tokens. | Scope JWKS per issuer; verify `alg`/key. |
| Accepting any token-declared `alg`. | Algorithm confusion or policy downgrade risk. | Explicit allowlist; profile-compliant signature verification. |
| Dropping validation on unknown `kid`. | Opens risk of accepting forged tokens. | Bounded JWKS refresh; investigate rotation. |
| Treating `claims_supported` as always-granted claims/rights. | Mis-mapped permissions or data leaks. | Separate metadata, scopes, consent, and RBAC/ABAC. |
| Treating WebFinger responses as identity proof. | Wrong-person linking or trusting arbitrary issuers. | Controlled discovery, identity proofing, and verified mapping. |
| Mapping accounts by email instead of `(iss,sub)`. | Account takeover/mismatch when email or issuer changes. | Trusted subject binding and auditing. |
| Treating successful discovery as Leaver locked. | Misses live sessions/local tokens. | Separate JML deprovisioning and target readback. |
| Treating OIDC metadata as an SCIM account creator. | User logs in yet app says not provisioned. | Implement proper provisioning and reconcile. |
| Service account using human ID token as API credential. | Wrong token type, breaks workload lifecycle. | OAuth/workload identity flow and dedicated permissions. |

## 18. Implementation Checklist and Practice Questions

### 18.1. Pre-Production Checklist for an RP

- [ ] Issuer is selected from a **trusted configuration/tenant registry**, never an arbitrary URL.
- [ ] `/.well-known/openid-configuration` URL is constructed per **OIDC Discovery 1.0** and actual issuer path.
- [ ] Metadata is fetched via HTTPS with network/size/timeout limits and safe redirect handling.
- [ ] `metadata.issuer` matches the allowed issuer **exactly**.
- [ ] `authorization_endpoint`, `token_endpoint`, `jwks_uri`, and flow-required fields are verified.
- [ ] `response_types_supported` includes the RP's type; algorithms fall within policy allowlist.
- [ ] JWKS is fetched/cached per issuer, supporting controlled key rotation.
- [ ] RP validates ID tokens: signature, issuer, audience, timing, `nonce`/`azp` when applicable.
- [ ] Authorization Code flow uses `state`/PKCE and proper client registration/redirect URIs.
- [ ] Discovery, client registration, SCIM provisioning, and RBAC/ABAC are not conflated.
- [ ] Application accounts link via **`(iss,sub)`** or an equivalent verified mapping.
- [ ] Multi-issuer/multi-tenant support prevents mix-ups or trusting cross-organization tokens.
- [ ] Cache/last-known-good/outage policies never bypass token checks.
- [ ] Joiner creates/links accounts on time; Mover removes old rights; Leaver closes required access paths.
- [ ] Audit retains owner, issuer, config/key versions, correlation, and outcomes without logging secrets/full tokens.
- [ ] Tested against key rotation, issuer mismatch, invalid signature/audience, SCIM failure, and Leaver sessions.

### 18.2. Scenario A — Well-Known URL of a Path-Based Issuer

An RP trusts issuer `https://id.example.invalid/office`, yet an operator configures metadata URL `https://id.example.invalid/.well-known/openid-configuration/office`. Identify why this can break OIDC Discovery 1.0, write the correct address, distinguish RFC 8414 rules, and describe how to verify `issuer` inside the JSON.

### 18.3. Scenario B — Multi-Tenant Issuer Mix-Up

An application serves Tenants A and B. Both OPs share hostname `login.example.invalid` with different issuer paths. Should B's ID token be accepted for A's login request if its signature verifies and emails match? Describe the invariants for **issuer, audience, key set, and `(iss,sub)`**.

### 18.4. Scenario C — Key Rotation Causes Login Failures

The IdP just switched to a new `kid`. The RP reports “unknown key ID.” Outline the procedure to check JWKS, cache TTL, issuer, `alg` policy, bounded retries, and how to avoid DoS without disabling signature validation.

### 18.5. Scenario D — OIDC Login Succeeds, Missing App Account

A Joiner completes MFA and the RP validates the ID token cleanly, yet Finance Portal reports “user not found.” Why won't editing the well-known URL fix this? Identify the IAM identity data, `(iss,sub)` mapping, SCIM tasks, and permissions to read back.

### 18.6. Scenario E — Leaver and Live Tokens

The IdP locks a departing employee's account, yet an API still accepts a previously issued access token. Distinguish **OIDC discovery/JWKS** from **token authorization/enforcement**, and explain how to evaluate session/token revocation and offboarding completion evidence.

### 18.7. Scenario F — WebFinger from Self-Declared Email

A client receives `user@unknown.example.invalid`, queries WebFinger, discovers an unregistered issuer, and wants to trust that provider automatically. Analyze SSRF, issuer trust, and account linking risks, and design a safe OP selection policy.

**Key Takeaway:** **OIDC discovery tells the RP what configuration a pre-selected OP advertises**, via `/.well-known/openid-configuration` metadata and links to JWKS. Security comes from **selecting authoritative issuers, validating metadata/ID tokens strictly, binding issuer–key–client–subject, managing caches/rotation, and rejecting untrusted configs**. In the IAM lifecycle, discovery coordinates with—yet **never replaces**—identity proofing, SSO AuthN, SCIM account provisioning, RBAC/ABAC, access reviews, and Joiner–Mover–Leaver revocation.
