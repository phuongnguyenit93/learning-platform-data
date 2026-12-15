# Scopes in OAuth 2.0 and OpenID Connect: Bounding Access Across the IAM Identity Lifecycle

## 1. What Is a Scope and What Problem Does It Solve?

In **OAuth 2.0**, **scope** expresses **the range of access requested by a client or granted by an authorization server**, typically appearing as a set of permission identifier strings. The goal is to prevent an application from receiving unbounded privileges merely to perform specific API operations.

For instance, a report aggregation app that only needs to read data can request the **`reports:read`** scope instead of both **`reports:write`** and **`reports:admin`**. The authorization server decides whether to grant requested scopes based on policy, grant, account, and client configuration. Afterward, the **resource server (API)** must check scopes **alongside other authorization conditions** before permitting an operation.

Scopes are particularly important for **Joiner–Mover–Leaver (JML)** identity lifecycle management:

- **Joiner:** new applications and accounts receive only the minimal scope required for approved duties.
- **Mover:** permissions tied to old roles must be withdrawn; old scopes or grants may persist if not re-evaluated.
- **Leaver:** block new token issuance, revoke grants/refresh tokens, handle unexpired access tokens, and reconcile API permissions.

In an **Identity and Access Management (IAM)** system, scopes connect OAuth/OIDC with **Identity Providers (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, and auditing**. However, keep the core rule in mind:

> **A token carrying the required scope is only one condition for considering access; it is not a license to access all resources of that kind.**

## 2. Distinguishing Scope, Role, Entitlement, Claim, and Audience

The following concepts often appear together yet answer different questions.

| Concept | Question Answered | Example | Limitation |
| --- | --- | --- | --- |
| **Scope** | Which API operations is the client/token limited to requesting? | **`reports:read`** | Does not specify which individual reports a user may read |
| **Role (RBAC)** | Which role-based duties/privileges does the subject hold? | **`Analyst`**, **`FinanceAdmin`** | Requires mapping roles to real permissions on resources |
| **Entitlement** | Which specific permissions does the subject hold in a target system? | Read Atlas workspace | May exist outside OAuth tokens |
| **Attribute (ABAC)** | Which attributes influence the decision? | `organizationId`, `projectId`, `employmentStatus` | Must come from trusted, sufficiently fresh sources |
| **Claim** | What information does a token/response carry? | `sub`, `aud`, `iss`, `exp`, `scope` | Claims are trustworthy only after token verification in the right context |
| **Audience** | Which API/resource server is the token intended for? | `https://api.example.invalid` | Scope does not replace audience checks |
| **Consent/approval** | Who agreed or approved the client to use permissions? | Approval to read reports | Does not prove the target resource permits access |
| **Policy decision** | Is the current request permitted? | Allow/Deny for `report-42` | Must be enforced at the resource protection point |

For example, user Lan holds the `Analyst` role in organization A, and the token carries **`reports:read`**. The API must still reject a request to read a report belonging to organization B if Lan lacks matching membership or entitlement. The same scope can call the API for many resources, yet **per-resource rights** must be decided by the authorization layer.

## 3. The Four Main Roles in OAuth 2.0

| Role | Responsibility |
| --- | --- |
| **Resource owner** | Entity authorized to permit resource access under the applicable model and policy |
| **Client** | Application requesting delegated access permissions |
| **Authorization server** | Authenticates/enforces policies, manages grants, and issues tokens |
| **Resource server** | API hosting or serving resources, enforcing token validation and access rights |

In enterprise user scenarios, the resource owner is typically the user under OAuth, yet **authority to approve resource access may rest with the organization or data owner**. Users cannot grant clients permissions they themselves do not hold. In a **client credentials** flow, the client acts under a machine identity; a human user is not always present to consent.

~~~mermaid
flowchart LR
    U["User / resource owner"] -->|"Authenticate, consent when needed"| AS["Authorization Server / IdP"]
    C["OAuth client"] -->|"Request scopes and grant"| AS
    AS -->|"Issue access token with granted scopes"| C
    C -->|"Call API with access token"| API["Resource Server / API"]
    API --> V["Verify token, audience, scope, RBAC/ABAC"]
    V --> D{"Allowed?"}
    D -->|"Yes"| R["Authorized resource"]
    D -->|"No"| X["403 / appropriate error"]
    HR["HRIS / authoritative sponsor"] --> IAM["IAM/IGA: lifecycle, entitlements"]
    IAM --> AS
    IAM --> V
~~~

The diagram is a responsibility model. In a concrete product, the IdP and authorization server may share one platform, while the policy engine may reside in a gateway, service, or both.

## 4. Scope Syntax and How Authorization Servers Grant Permissions

In OAuth 2.0, a scope value is usually a **space-delimited list of strings**. Individual scope names are defined by the authorization server/resource server; the OAuth standard does not mandate universal meanings for strings like **`read`** or **`admin`**.

Example requested scope set:

~~~text
reports:read reports:export
~~~

In a URL query, spaces must be **URL-encoded**, for example:

~~~text
scope=reports%3Aread%20reports%3Aexport
~~~

Key rules:

1. **Scope names are case-sensitive** as strings, so **`reports:read`** and **`Reports:Read`** should not automatically be treated as equivalent.
2. **Scope ordering carries no authorization semantics**; compare sets of values per authorization server definitions.
3. **Requesting does not guarantee granting.** The authorization server may grant fewer scopes, deny, or require approval per policy.
4. **Scopes may be omitted on request** if the authorization server defines default scopes; never assume defaults are safe.
5. If granted scopes differ from requested scopes, the token response must inform the client of the actually granted scopes per protocol rules.
6. Every API must have an **explicit scope contract**. Never infer scope names from HTTP methods or route paths.

### Requested Scope Differs from Granted Scope

Example where client requests:

~~~text
requested: reports:read reports:export
granted:   reports:read
~~~

The client must not assume it holds export permission simply because it asked for it. If export is needed, handle the missing privilege cleanly, request a valid grant, or inform the user the feature is unavailable; **never retry the API repeatedly with the same token as if the scope changed**.

## 5. Designing Scope Names: Clear Enough Without Over-Broadening

Scopes should reflect **API capabilities** or the access boundary a client needs, with documented semantics.

| Design | Example | Assessment |
| --- | --- | --- |
| Separating read/write | **`documents:read`**, **`documents:write`** | Easy to enforce least privilege |
| Separating high-risk operations | **`payments:approve`** | Should pair with role checks, approvals, and extra step-up |
| Separating functional resources | **`users:read`**, **`audit:read`** | Avoid overly broad catch-alls like **`all`** |
| Broad privileged scope | **`admin`** | Hard to bound without explicit API, tenant, and policy |
| Hyper-granular scope | **`report:42:read`** | Causes scope explosion; object rights belong in policy/entitlements |
| Project-contextual scope | **`project:read`** | Still must verify which projects the user may view |

**There is no mandatory rule for colons, dots, or prefixes** in custom API scope names. Organizations should standardize naming conventions, versioning, who may register new scopes, API owners, and migration policies when semantics evolve.

Overly coarse scopes lead to **overprivilege**; per-object scopes bloat tokens, complicate management, and hinder consistent revocation. Design works best when **scopes bound client-level actions** while **RBAC/ABAC and entitlements** bound subjects, resources, and context.

## 6. Authorization Code + PKCE: Where Are Scopes Requested?

For interactive apps using OIDC, **Authorization Code Flow combined with PKCE** is commonly recommended across client types. Scopes are requested at the authorization endpoint, and the authorization server validates client, user, and policy before issuing codes/tokens.

~~~mermaid
sequenceDiagram
    actor User as User
    participant App as Client / Application
    participant AS as Authorization Server / IdP
    participant API as Resource Server
    User->>App: Open report-viewing feature
    App->>AS: Authorization request with scope, state, PKCE
    AS->>User: Authenticate / consent if needed
    AS->>AS: Validate requested permissions and policy
    AS-->>App: Authorization code via valid redirect
    App->>AS: Exchange code with code_verifier and client auth if needed
    AS-->>App: Tokens and actually granted scopes
    App->>API: GET report with access token
    API->>API: Validate token, audience, scope, tenant, and permissions
    API-->>App: Authorized data or access error
~~~

Illustrative authorization request example (placeholder host and values, do not use verbatim):

~~~http
GET /authorize?response_type=code&client_id=report-client
  &redirect_uri=https%3A%2F%2Fapp.example.invalid%2Fcallback
  &scope=openid%20profile%20reports%3Aread
  &state=STATE_PLACEHOLDER
  &nonce=NONCE_PLACEHOLDER
  &code_challenge=CHALLENGE_PLACEHOLDER
  &code_challenge_method=S256 HTTP/1.1
Host: login.example.invalid
~~~

Request lines are wrapped for readability; when transmitted, queries must be encoded on one line per HTTP standards. **`state`**, **`nonce`**, and **`code_challenge`** must be generated and verified per protocol. Clients must never put client secrets in URLs.

**PKCE** protects authorization code exchange, **not replacing scope checks or API authorization**. The **`openid`** scope turns the request into an OIDC authentication request; other scopes may be granted or denied depending on registration/policy.

## 7. Scopes in OIDC: `openid`, `profile`, `email`, and `offline_access`

In **OpenID Connect**, several scopes have standard meanings for authentication requests and **claims**:

| OIDC Scope | Core Meaning | What Not to Infer |
| --- | --- | --- |
| **`openid`** | Requests OIDC handling to receive authentication info / ID token per supported flow | Does not grant access to enterprise APIs |
| **`profile`** | Requests supported standard profile claims | Does not guarantee every claim exists or stays fresh |
| **`email`** | Requests email-related claims | `email_verified` holds only per verifier rules/source; never replaces stable IDs |
| **`address`** | Requests OIDC address claims | Does not grant reading all address records out of scope |
| **`phone`** | Requests phone-related claims | Does not prove current phone ownership in all cases |
| **`offline_access`** | Requests refresh token capability for offline access when user is absent | Does not guarantee refresh token issuance; depends on consent, policy, and client |

**`openid`** is special to OIDC. Without **`openid`**, an ordinary OAuth authorization request **does not become an OIDC login** merely because the client wants to read a name or email.

Profile scopes like **`profile`/`email`** request user information; they are **not RBAC roles**, nor do they grant access to financial reports or HR management.

### Holding a Scope Does Not Mean Every Claim Appears in the ID Token

Whether claims appear in the **ID token**, **UserInfo response**, or elsewhere depends on OIDC rules, the request, and the provider. Never write logic assuming “`profile` was requested so the ID token definitely contains `department`, `manager`, and every HR field.” Internal fields such as `departmentId` or `employmentStatus` require explicit claim-mapping contracts and authoritative sources.

When using **`offline_access`**, the authorization server must apply corresponding policy/consent rules; OIDC defines specific requirements for requesting offline access, such as explicit consent where applicable. Clients cannot assume adding **`offline_access`** yields endless refresh tokens.

## 8. Scope Is Not Audience: Preventing Cross-API Token Misuse

**Audience (`aud`)** identifies **which resource server** a token is meant for. **Scope** restricts actions within the granted context. Both must be checked.

Suppose there are:

- Reports API: **`https://reports.example.invalid`**
- HR API: **`https://hr.example.invalid`**
- A shared scope named **`read`**

A token issued for the Reports API cannot automatically work at the HR API merely because both recognize the string **`read`**. The HR API must reject it if the **audience does not match**; the authorization server should also avoid issuing tokens with overly broad resource audiences.

| Check | Why Needed |
| --- | --- |
| **`iss`** | Token was issued by the right trusted authorization server |
| **`aud` / resource binding** | Token is truly meant for the current API |
| **`exp`, `nbf`, `iat` when applicable** | Token is within its valid window |
| **Signature or introspection** | Verifies token per token type / AS mechanism |
| **`scope`** | Token carries the capability required by the API |
| **`sub` / client identity** | Identifies the acting subject or client |
| **`tenant`/resource/role/ABAC** | Whether the subject may access the specific resource |
| **Revocation/policy freshness** | Permissions or grant were not revoked after Mover/Leaver |

In architectures with multiple resource servers, consider OAuth 2.0 **Resource Indicators** (RFC 8707) if supported by the authorization server, specifying the target API when requesting tokens. Never assume identical scope names validate tokens across different audiences.

## 9. How Are Scopes Represented Inside Access Tokens?

OAuth 2.0 does not require all access tokens to be JWTs. Two models are common:

1. **Opaque access token:** the API validates the token via the authorization server or state store; granted scopes can be retrieved via **token introspection** when supported.
2. **Self-contained access token**, such as a JWT: the API verifies the signature and reads relevant claims per the issuer's token profile/contract.

**Illustrative payload** JSON example, not a signed token and insufficient for authentication:

~~~json
{
  "iss": "https://login.example.invalid",
  "sub": "iam-user-482",
  "aud": "https://reports.example.invalid",
  "client_id": "report-client",
  "scope": "reports:read reports:export",
  "exp": 1796086800,
  "iat": 1796083200
}
~~~

In practice, some platforms use a string **`scope`** claim, while others use **`scp`** or array representations per their own profile. Never assume all tokens share identical scope claim shapes; APIs must follow the **issuer's token profile contract** and verify the token fully before reading claims.

**Being able to read JSON text does not make a token trustworthy.** Never decode a JWT client-side as authorization proof; the resource server must check signature or introspection, issuer, audience, and other configured conditions.

## 10. How Must a Resource Server Validate Scopes?

The API is the final decision enforcement point for every request. A minimum rule:

~~~text
authorize(request):
    token = extractBearerOrBoundAccessToken(request)
    validation = validateToken(
        token,
        trustedIssuer,
        expectedAudience,
        validityAndRevocationPolicy
    )
    if not validation.valid:
        return UNAUTHORIZED

    requiredScope = scopeContractFor(request.route, request.method)
    if not validation.grantedScopes.contains(requiredScope):
        return FORBIDDEN_INSUFFICIENT_SCOPE

    identity = resolveSubjectOrWorkload(validation)
    resource = resolveTargetResource(request)
    if not policy.allows(
        identity,
        resource,
        request.action,
        currentRoleAndAttributes(identity),
        request.tenantContext
    ):
        return FORBIDDEN

    return ALLOW
~~~

Pseudocode expresses responsibilities, not a specific OAuth library. If an endpoint requires **multiple scopes** or **any of several scopes**, document AND/OR rules clearly. Never use substring matching like “`read` appears inside `reports:read-all`” to claim scope satisfaction; parse into **distinct scope tokens**.

### Insufficient Scope Errors

When a token is valid yet lacks the required scope, the resource server may respond with **403 Forbidden** and **`insufficient_scope`** per the Bearer token mechanism (RFC 6750), if aligned with information-disclosure policy:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports", error="insufficient_scope", scope="reports:read"
~~~

**401 Unauthorized** fits missing/invalid credentials, whereas **403 Forbidden** fits authenticated requests lacking sufficient permissions. Follow the API profile and avoid revealing too much about sensitive resources.

## 11. Scope, Consent, Admin Approval, and Granted Rights

A client can request scopes at the authorization endpoint, yet granting depends on:

- Is the client **registered** to use that scope?
- Does the authorization server allow this client/grant type to request that scope?
- Was the user authenticated to the required level?
- Does the subject hold an eligible work relationship and **entitlement**?
- Is **user consent**, **administrator consent**, resource owner approval, or organizational approval required?
- Is prior consent/grant still valid, or must it be re-solicited when scopes change?
- Do time, environment, tenant, or regulatory constraints restrict the scope?

Not every OAuth flow shows an “Allow/Deny” prompt to users. For internal apps, enterprises may configure **admin approval** or centralized grant policies. With **client credentials**, there is no interactive user at issuance time; the authorization server grants scopes to the client/workload per policy.

**Consent is not final authorization over data.** A user can agree to let an app request **`reports:read`**, yet if their account may only view Project Atlas, the API must still block queries for Project Nova reports.

## 12. Least Privilege and Scope Creep

**Least privilege** grants the minimum scope needed for approved functionality. **Scope creep** happens when an application accumulates or retains more scopes than current needs justify.

| Sign | Risk | Control |
| --- | --- | --- |
| Client requests **`admin`** just to read data | Overbroad access on token leak | Replace with dedicated read scopes; split apps |
| Single token spans unrelated APIs | Expanded blast radius | Bind audience/resource and separate grants |
| Old scopes remain after feature removal | Unneeded privileges persist | Review grants, downscope, and revoke |
| Long-lived refresh token with broad scopes | New tokens can be minted indefinitely | Lifetime policy, rotation/revocation, and reviews |
| Granting scopes by user group without checking new roles | Movers keep old privileges | Recompute entitlements and effective access |
| Identical scopes across tenants | Cross-tenant data exposure | Enforce tenant checks at resource server |

An application needing only to read reports for 10 minutes should not hold **`offline_access`** and long-lived refresh tokens. If background processing is needed, evaluate the proper grant, scope, and workload identity rather than grabbing broad refresh tokens to avoid user interaction.

## 13. Scope and RBAC: Role Permissions Are Not Inherently Inside Scopes

**RBAC (Role-Based Access Control)** determines entitlements by role and organizational scope. Scope bounds what the client/token may **request** from the API.

Example:

| Subject | Role | Scope on Token | Resource | Result |
| --- | --- | --- | --- | --- |
| Lan | Analyst in organization A | `reports:read` | Report A-01 | Permitted if other conditions pass |
| Lan | Analyst in organization A | `reports:read` | Report B-09 | Denied if outside Lan's approved scope |
| Lan | Analyst in organization A | `reports:write` | Report A-01 | Denied writing if role lacks write rights |
| Minh | FinanceAdmin in organization A | `reports:read` | Report A-01 | Read-only per scope; admin role does not exceed token scope |

An access decision can be expressed as:

~~~text
ALLOW = token_valid
    AND audience_matches
    AND required_scope_granted
    AND subject_has_required_role_or_entitlement
    AND resource_is_in_authorized_tenant
    AND ABAC_conditions_satisfied
    AND no_higher_priority_deny
~~~

Avoid **encoding every role as a scope** and assuming any client holding that scope owns the role. Human roles, client scopes, and resource entitlements must be governed via separate authoritative sources and intersected at the API.

## 14. Scope and ABAC: Conditions That Change Over Time

**ABAC (Attribute-Based Access Control)** evaluates attributes of subjects, resources, actions, and context. Crucial IAM attributes include:

- Employment status and employment type from **HRIS** or authoritative sponsor.
- Department, job code, project assignment, and organization per authoritative source.
- Data classification, resource sensitivity, owner, tenant, and processing purpose.
- Effective timestamps, approval state, device posture, or session freshness.

**Scope does not replace ABAC.** A token carrying **`documents:read`** does not prove the user is still on Project Atlas today merely because they received the token yesterday. When HR updates Mover or Leaver, resource servers need a strategy to re-evaluate rights or revoke tokens accordingly.

In particular, if an access token is a **self-contained JWT validated offline**, claims like `department` or `role` can remain **stale until token expiration**. If rapid revocation is required, use introspection, denylists, security epochs, policy rechecks, or risk-evaluated TTLs; never treat an IdP claim update as proof every API updated permissions.

## 15. Scope and Organization/Tenant Isolation

In multi-tenant applications, holding **`invoices:read`** does not specify which tenant's invoices may be read.

Example request:

~~~http
GET /organizations/org-b/invoices/42 HTTP/1.1
Host: billing.example.invalid
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
~~~

The API must execute **all** applicable checks:

1. Is the token valid and meant for the billing API?
2. Does the granted scope permit reading invoices?
3. Does the identity or workload hold an **active** membership/entitlement in **`org-b`**?
4. Does invoice 42 truly belong to `org-b` and permit access?
5. Do any ABAC/approval or data policies restrict the action?
6. Was the token or session revoked, downgraded, or expired?

**`org-b` in the URL is client-requested input**, not proof the client has rights to `org-b`. Cross-check against verified backend identity and resource data. A client operating in tenant A must not switch the URL to tenant B and claim access merely because it holds **`invoices:read`**.

## 16. How Scopes Differ for User-Delegated Access vs. Client Credentials

### 16.1. User-Delegated Access

In Authorization Code Flow, the client gets an access token after the user authenticates and permissions are approved per policy. The token or grant record ties to both **the user subject** and **the client**. The resource server must check both **client/token scope** and **user effective permissions**.

Example: a mobile app holds **`tasks:read`**, yet the user may only view tasks in active projects. If the user leaves a project, the API must block access to those tasks even if the token still carries the scope.

### 16.2. Client Credentials for Workloads

In the **client credentials** flow, a machine app authenticates as a **client/workload**, not on behalf of a logged-in employee. The authorization server can grant scopes suited to the registered client; the resource server must verify **workload identity**, environment, audience, and resource permissions.

| Attribute | User-Delegated Access | Client Credentials |
| --- | --- | --- |
| Central subject | User and delegated client | Client/workload |
| Authentication factor | User may use IdP/SSO/MFA | Machine credential: secret, private key, mTLS, federation… |
| Scope grant basis | Grant, consent/policy, user entitlements | Client registration, policy, and workload permissions |
| Lifecycle | JML and consent/grant status | App lifecycle, owner, environment, and secrets |
| Revocation points | Account, refresh token, session, grant, and entitlements | Client/grant, machine credential, token, and workload rights |

Do not require an employee's MFA push for every bot API call. Service accounts need **clear owners, minimal scopes, protected credentials, independent lifecycles**, and revocation policies when the app or task ends.

## 17. Scopes in the Joiner Lifecycle

During **Joiner**, IAM ingests identities from HRIS/sponsors, verifies subjects, and prepares accounts. Scopes must be evaluated on **both the client side and user side**:

1. **Verify source:** HR or sponsor confirms the employee/contractor, organization, start date, and duties.
2. **Correlate identity:** use appropriate `personId`, `workerId`, `employmentId`, and `identityId`, never merging solely on email.
3. **Identify required apps:** which OAuth clients genuinely need API access for the job?
4. **Apply least privilege:** allow clients to request only registered scopes; allow users to act only on entitled resources.
5. **Enforce authentication and approval:** IdP/SSO/MFA or admin approval if required by the resource.
6. **Provisioning:** sync users/groups via SCIM/API if supported by the app; distinguish provisioning from scope grants.
7. **Verification:** read back accounts, groups, grants, and effective access results at the API.
8. **Enforce effective dates:** if pre-creating accounts before day one, prevent premature or overdue usage of accounts/grants.

**Example:** a new hire is granted access to read Project Atlas reports. The reporting client holds **`reports:read`**, the employee holds the `Analyst` role in Atlas, and the API allows Atlas report reads only when both layers pass.

A system logging “SSO succeeded” or “SCIM created account” is **insufficient** to prove scopes or effective permissions are configured correctly.

## 18. Scopes in the Mover Lifecycle: Avoiding Accumulated Privileges

**Mover** occurs when a user changes roles, departments, projects, or organizations. Previous permissions may become inappropriate while old tokens and consents/grants remain active.

For example, Lan transfers from Project Atlas analytics to Nova operations. IAM must:

- Verify the change from the authoritative source and its effective timestamp.
- Review old and new roles/entitlements under RBAC/ABAC.
- Revoke **Atlas permissions**, not merely add Nova.
- Evaluate active OAuth grants and client scopes; privileged scopes or unneeded grants must be reduced/revoked where supported.
- Address **refresh tokens** that could mint tokens with old permissions, and unexpired access tokens/JWTs carrying stale claims.
- Reconcile APIs, groups, direct ACLs, and application sessions.

If **`reports:read`** remains valid for Nova, it does not necessarily have to be removed from the client; the API must recompute **permitted projects**. Conversely, if Lan no longer performs data exports, **`reports:export`** or its associated grant must not persist without basis.

**Do not equate “scope in token” with “current organizational rights.”** If the user retains another valid employment relationship, do not disable the entire identity when only one project or legal entity relationship ends.

## 19. Scopes in the Leaver Lifecycle: Revocation and Residual Access

When HRIS or an authoritative sponsor confirms **Leaver**, the organization must block all access paths stemming from the ended work relationship.

| Artifact | Action to Consider | Evidence to Read Back |
| --- | --- | --- |
| IdP account | Lock login at effective timestamp | Account status and inability to reauthenticate |
| OAuth grant/consent | Revoke invalid delegations | Grant can no longer mint new permissions |
| Refresh token | Revoke by client/identity/grant | Cannot be spent for new access tokens |
| Access token | Block at resource server before expiry if required by policy | API rejects revoked tokens/rights |
| SSO/application session | Terminate sessions at IdP/RP/SP | Sessions no longer honored |
| Group/role/entitlement | Revoke per RBAC/ABAC and HR source | Effective permissions at applications |
| Local PAT/API key | Revoke via product mechanism | Credential no longer accepted |
| Leaver-owned workloads | Transfer owner and review secrets/scopes | No residual personal credentials remain |

**RFC 7009** specifies requesting authorization servers to revoke tokens; exact handling of grants/access/refresh tokens varies by system. **RFC 7662** specifies token introspection, helping resource servers query token status. For offline JWTs, dedicated blocking or acceptable TTL limits are required. **Revoking refresh tokens does not guarantee old access tokens immediately stop working.**

**SCIM deactivation** updates accounts/users/groups if supported by the app, **without proving application tokens or sessions were revoked**. Closing Leaver must rely on evidence at mandatory target systems, not just HR record status.

## 20. Common Security Risks with Scopes

| Risk | Scenario | Control |
| --- | --- | --- |
| **Overbroad scope** | Read-only client receives `admin` | Fine-grained scopes, approvals, periodic reviews |
| **Client requests excessive rights** | Client adds sensitive scopes on upgrade | Registration/consent/admin approval, diffs, and alerts |
| **Misconfiguration scope escalation** | AS grants scopes outside client policy | Enforce allowed scopes at authorization server |
| **Audience confusion** | API A's token used at API B | Validate `aud`, issuer, resource binding |
| **Tenant isolation bypass** | Read scope used to view other tenants' data | Backend RBAC/ABAC and tenant checks |
| **Misplaced client trust** | App uses claims from unverified tokens | Signature/introspection, `iss`/`aud`/`exp`, PKCE, client binding |
| **Overprivileged refresh token** | Client keeps minting broad-scope tokens | Token/grant lifecycle, rotation/revocation, reviews |
| **Token replay** | Copied bearer token replayed | TLS, secure storage, token TTL, sender-constrained tokens if supported |
| **Stale scopes/roles after Mover** | JWT retains old permissions | Re-evaluate policy, revoke, epochs, or status checks |
| **Residual access after Leaver** | IdP disabled yet PAT/SaaS stays active | Reconcile all targets and credentials |
| **Data leaks via broad claims** | Client granted unneeded profile claims | Data minimization, OIDC claim policies, auditing |

OAuth 2.0 is an **authorization framework**, not a replacement for strong authentication or privilege controls. In OIDC, verify login flows and authentication bindings; at APIs, enforce **scopes and actual authorization**.

## 21. Error Handling and Scope Validation

Common errors:

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Authorization request gets **`invalid_scope`** | Nonexistent scope, disallowed for client/AS, or bad syntax | Check registration and authorization server config |
| Token issued with fewer scopes than requested | Authorization server applied downscoping policy | Inspect `granted` scope; adjust features/consent properly |
| API returns **`insufficient_scope`** | Valid token lacking required API scope | Request approved scope via workflow; never self-elevate |
| API returns **`invalid_token`** | Token expired, wrong audience/issuer, or revoked per mechanism | Check issuance, lifetime, validation without exposing token |
| Holds scope yet still gets 403 | Role/entitlement/tenant/ABAC failed | Check target authorization; do not treat scope as full access |
| Right scope yet hits wrong tenant | API lacks resource ownership checks | Fix backend/tenant controls; audit accessed records |
| Mover removed group yet old token works | Self-contained token or stale policy cache | Design revocation / policy freshness |
| Leaver still calls PAT | PAT outside central IdP/OAuth grants | Revoke at SaaS/DevOps and verify |

**Never log raw access tokens, refresh tokens, ID tokens, authorization codes, client secrets, or session cookies** to debug scopes. Use transaction IDs, protected token IDs, filtered claims/metadata, and verification statuses.

## 22. Auditing and Observing Scopes in Operations

An access decision should trace back from **HR source → identity → client registration/grant → token → API → resource**.

Illustrative audit record example, not a mandatory schema:

~~~json
{
  "eventId": "oauth-access-2026-091",
  "identityRef": "iam-user-482",
  "clientId": "report-client",
  "authorizationServer": "https://login.example.invalid",
  "resourceServer": "https://reports.example.invalid",
  "requestedScopes": ["reports:read", "reports:export"],
  "grantedScopes": ["reports:read"],
  "requestedAction": "READ",
  "resourceRef": "org-a/report-42",
  "roleCheck": "PASSED",
  "tenantCheck": "PASSED",
  "scopeCheck": "PASSED",
  "authorizationDecision": "ALLOW",
  "occurredAt": "2026-11-23T09:30:00+07:00"
}
~~~

Not every access needs full token contents or user payloads logged. Log **identity ref, client, API, required vs. granted scopes, policy version, decision type, timestamp, and correlation ID** sufficient for investigation. Restrict log access and retention per policy.

Useful metrics:

- **Overprivileged clients:** count of clients holding broader scopes than assessed need.
- **Unused/stale grants:** grants no longer used or with expired owners/approvals.
- **Scope request denial rate:** share of scope requests rejected by policy/config.
- **Insufficient-scope responses:** signals of misconfigured or under-scoped clients.
- **Scope drift after Mover:** client/token rights or entitlements no longer matching new role.
- **Residual access after Leaver:** rights/APIs still accepting access past revocation milestone.
- **Unverified target access:** APIs/apps lacking effective access verification evidence.

A low error rate does not prove security: an API that skips scope checks generates zero **`insufficient_scope`** errors even while vulnerable. Combine **allow/deny testing, configuration reviews, and behavioral auditing**.

## 23. Practical Scenario: Reading Reports via a Third-Party Application

**Context:** An enterprise deploys a report-aggregation app for staff. The IdP supports OIDC/OAuth; the app has client ID **`report-client`**, requesting **`openid profile reports:read reports:export`**. Employee An belongs to organization A with role `Analyst`, allowed only to read reports in Project Atlas. Export is not yet approved by the data owner.

### Step 1: Granted Scope

The authorization server evaluates client registration, policy, and approvals, granting only:

~~~text
openid profile reports:read
~~~

This is an illustrative example; real deployments must distinguish scopes tied to the OIDC identity request from scopes actually included/granted in the API access token. The client must not assume it received **`reports:export`** merely by asking for it.

### Step 2: Calling the Reports API

The app sends a valid access token to the Reports API. The API checks **issuer/audience/lifetime/scope**, then verifies An remains an `Analyst` in organization A and the report belongs to Project Atlas. If all pass, the read request succeeds.

### Step 3: Attempting to Open a Project Nova Report

The **`reports:read`** scope is still in the token, yet An lacks Project Nova entitlements. The API must **deny**, never permitting access merely because it is the same API or the client holds consent.

### Step 4: Export Feature

The client was not granted **`reports:export`**. The export API must reject for insufficient scope. Even if that scope is later granted, the API must still verify whether An has permission to export the specific resource and meets approval/step-up rules if required by policy.

### Step 5: An Transfers and Later Leaves

When An **Movers** to Project Nova, IAM recomputes entitlements, updates groups and rights, and checks old tokens/grants. **`reports:read`** may stay if still needed, yet the API must enforce the new project boundary.

When An **Leavers**, IAM blocks login, revokes related grants/refresh tokens, and handles sessions/access tokens at target systems. SCIM helps deprovision accounts but does not replace verifying APIs no longer honor old permissions.

### Self-Check Questions

**Question 1:** Does holding **`reports:read`** permit reading reports across every organization?

**Answer:** No. The API must verify audience, roles/entitlements, tenant, resource, and ABAC conditions.

**Question 2:** Does the **`openid`** scope automatically grant permission to call the Reports API?

**Answer:** No. It is a special scope requesting OIDC processing; APIs require separate scopes and actual access rights.

**Question 3:** A client requests four scopes and is granted only three; can it exercise all four?

**Answer:** No. Operate within the **granted** scope set and handle missing features per policy.

**Question 4:** A user consents to **`reports:export`**; can they now export all data?

**Answer:** No. Consent neither elevates user entitlements nor bypasses resource policies.

**Question 5:** Does removing an IdP role after Mover immediately strip scopes from all old JWTs?

**Answer:** Not automatically. You need to understand how the API validates tokens and its revocation/effective-permission policies.

## 24. Scope Design Checklist in IAM

| Question | Required Evidence |
| --- | --- |
| Does every scope have documented semantics, resource owner, and purpose? | Scope catalog and API contract |
| Do scopes follow least privilege? | Separate read/write/admin; avoid broad unnecessary rights |
| Is the client allowed to request that scope? | Client registration, allowed grants, AS policy |
| Do granted scopes match requests/approvals? | Requested vs. granted, consent/admin approval when needed |
| Are scopes distinguished from audiences? | Resource server validates exact `aud`/issuer and API boundaries |
| Are scopes distinguished from roles/entitlements? | Backend/resource-server RBAC/ABAC |
| Is tenant/organization isolation enforced? | Membership, ownership, and resource-level policies |
| Are OIDC scopes prevented from acting as roles? | `openid`/`profile`/`email` are identity scopes, not business entitlements |
| Is `offline_access` valid and necessary? | Grant policy, consent, refresh token lifecycle |
| Are actual scopes validated inside valid tokens? | Properly configured JWT profile or introspection |
| Are scope escalation and grant drift prevented? | Allowed scopes, reviews on client/version/role changes |
| Does Joiner grant the right initial permissions? | Identity proofing, client policy, access readback |
| Does Mover revoke old rights/claims/grants? | Recompute effective access, revoke/recheck |
| Does Leaver block tokens and sessions? | IdP, grants, refresh/access tokens, sessions, and API verification |
| Do workloads have separate scopes and owners? | Client credentials/federation, TTLs, least privilege |
| Are residual access audits and reconciliations performed? | Source events, token metadata, API decisions, exception owners |

## 25. Summary

**Scope** is the core **OAuth 2.0** tool for describing **the access boundaries a client requests and is granted**. In **OpenID Connect**, scopes such as **`openid`, `profile`, `email`, and `offline_access`** carry specific meanings for identification, claims, and offline access. Do not confuse **scope with role, entitlement, claim, audience, or consent**, and never treat scope as the final access decision for all resources.

Across the **Joiner–Mover–Leaver** lifecycle, **HRIS/authoritative sponsors** provide work status; **IAM/IGA** governs identities and permissions; **IdP/Authorization Servers** enforce policies and issue tokens; **SSO/OIDC** supports login; **SCIM** handles user/group provisioning; and **RBAC/ABAC and resource servers** enforce resource-level rights. **Client/workload identities** need dedicated scopes and grants with clear owners, lifetimes, and revocation. Only by verifying **granted scope, audience, resource policy, and token/session state at target systems** can an organization reliably enforce least privilege and cut **residual access**.
