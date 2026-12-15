# Delegated Permissions From User to Client

In OAuth 2.0, **delegated authorization** allows an application (**client**) to access a user's protected resources through an **access token**, within boundaries accepted by the Authorization Server (AS), the authorizing party, and the Resource Server (API). The client does not need to collect and store the user's password to call third-party APIs.

This is core material of the **Authorization** section in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: understanding the token trust model and lifecycle, distinguishing JWT/opaque and access/refresh tokens, and understanding how **scope**, **audience**, **claims**, storage, revocation, and preventing stolen or replayed tokens affect what permissions a client can actually exercise.

A guiding question throughout this lesson is: **"What is application A allowed to do with user B's resources, at API C, at this time?"** Having an access token does not mean accessing all data; user consent does not mean permissions exceeding system policies.

## 1. What Is Delegation and Why Is It Needed?

Suppose a third-party application **ReportReader** needs to read certain files on the **FileBox** service to generate reports. The old, dangerous approach is asking users to type their FileBox password directly into ReportReader. Then the app could exercise far more privileges than needed, passwords are hard to scope per API, and revocation is usually messy.

With OAuth 2.0, ReportReader redirects the user to FileBox's **Authorization Server**. After checking identity and permissions, the AS may ask the user whether to allow ReportReader to **read files**. If the request is allowed, ReportReader receives an access token for the FileBox API with appropriate scope. ReportReader never needs to know the FileBox password.

**A delegated permission has three characteristics:**

1. **Has a delegated party:** the client receives access rights under a specific grant.
2. **Has boundaries:** operation types, resources, user/tenant, audience, and lifetime are all constrained by policy.
3. **Can end or change:** tokens expire, grants get revoked, clients get blocked, users lose permissions, or policies change.

Do not misunderstand delegation as "transferring all of the user's rights" or "the client becomes the user". OAuth 2.0 grants the client **bounded access capabilities**; identifying the user, deciding permissions, and enforcing policies remain divided among trusted systems.

## 2. Roles in a Delegated Authorization Flow

| Component | Responsibility | Must Never Be Assumed |
|---|---|---|
| **Resource owner / authorizing party** | Has authority to grant or is governed by resource access grant policies | Any signed-in person is entitled to delegate any data |
| **End user** | May be the resource owner or a user of organization-managed resources | End users can always self-grant scopes exceeding org policy |
| **Client** | Application wanting to use a protected API, e.g., ReportReader | Client gets all user permissions or can claim to be the user |
| **Authorization Server (AS)** | Authenticates as needed, manages grants, decides token issuance and revocation | Consent UI alone is sufficient to bypass policy |
| **Resource Server (RS)** | API holding data, verifies tokens, and enforces permissions on each resource | A validly signed JWT permits any operation |
| **Browser / user agent** | Orchestrates redirects through authorization endpoint and callback | Browser itself is trusted to hold arbitrary secrets |

In an enterprise, granted permissions may be governed by **admin consent**, administrative configuration, or organizational policy. A user seeing a permission prompt cannot implicitly authorize access to data outside their authority.

### Trust Boundaries

~~~mermaid
flowchart LR
    U["User / authorizing party"]
    C["Client: ReportReader"]
    AS["Authorization Server"]
    API["Resource Server: FileBox API"]
    DB[("Files and ACL/tenant policy")]

    U -->|"Sign in / authorize as needed"| AS
    C -->|"Request authorization grant"| AS
    AS -->|"Code then bounded token"| C
    C -->|"Access token for this API"| API
    API -->|"Check per-object permissions"| DB
    API -->|"Permitted result"| C
~~~

The user never hands their password to the client; tokens issued to the client must target a specific API. The API continues enforcing resource permissions for the subject rather than treating the grant as a skeleton key to the entire data store.

## 3. OAuth Delegation Differs From Authentication and Impersonation

| Concept | Primary Question | Example |
|---|---|---|
| **Authentication** | Who just proved their identity to whom? | Lan signs in at FileBox's AS |
| **Delegated authorization** | Which operations on which resources is the client allowed to perform? | ReportReader can read some of Lan's files |
| **Authorization enforcement** | Does the current request hold sufficient permissions? | FileBox API only returns files Lan is permitted to view |
| **Impersonation** | One component acts under another subject's identity via a permitted mechanism | An internal system holding a separately controlled "act-as/login-as" privilege |

OAuth 2.0 is an **authorization framework**. A bare OAuth access token is not necessarily proof that the user just signed in or provides complete user identity info to the client. When a client needs user sign-in and standardized authentication claims, **OpenID Connect (OIDC)** adds an **ID token** and dedicated verification rules.

Also distinguish two scenarios:

- **User-delegated access:** the application accesses resources under a user-bound authorization grant, within granted bounds. The access token may contain `sub` representing the user per profile.
- **Client credentials:** a service uses the **client's own** identity and permissions to obtain a token; no user is delegating during that issuance. Never infer a user exists solely because a token has a valid signature.

## 4. Effective Permissions Are the Intersection of Multiple Conditions

Many systems fail by checking only `scope` or reading only `sub`. A safe decision evaluates simultaneously:

- **Baseline user/owner rights:** does the user have permission to view this file?
- **Registered client rights:** is the client allowed to request and use this grant/scope?
- **Permissions delegated in the grant:** which action types did the resource owner/admin approve?
- **Token constraints:** issuer, audience, scope, token type, lifetime, revocation status, and sender constraint if any.
- **Resource Server policy:** tenant boundary, ACL, ownership relationships, data classification, and context-based controls.

A simple mental model (not a complete formula for every authorization engine):

~~~text
Allowed(request) =
    valid_access_token_for_this_API
    AND requested_operation_in_granted_scope
    AND client_allowed_by_policy
    AND user_or_subject_allowed_on_target_resource
    AND organization_and_context_policy_pass
~~~

For example, ReportReader holds scope `files:read`, yet the user can only read `file-17`. When the client calls `GET /files/file-99` belonging to another tenant, the API must deny it even though the scope looks sufficient. **Scope usually bounds token privilege categories; it does not by itself guarantee rights on individual data objects.**

### Scope, Audience, Consent, and ACL Are Not the Same Thing

| Mechanism | What Does It Constrain? | Question the API or AS Answers |
|---|---|---|
| **Scope** | Operations/access range granted by AS per API contract | Does the token have `files:read` or `files:write`? |
| **Audience (`aud`)** | Intended Resource Server receiving the token | Is the token meant for this FileBox API? |
| **Consent/grant** | Resource owner/admin/policy approving a client to use a set of rights | Has ReportReader been delegated access at the required level? |
| **ACL/RBAC/ABAC/ReBAC** | Resource permissions, roles, attributes, relationships, and context | Is this user permitted to view this specific file? |
| **Token lifetime/state** | When the token remains valid | Has the token expired or been revoked? |

Scope names like `files:read` are merely examples. Each AS/API must define the **exact semantics** of scopes, required rights, and policy mappings. Identically named scopes across two services do not allow cross-service use.

## 5. Authorization Code + PKCE: How a User Delegates Access to a Client

For third-party applications with interactive users, **Authorization Code flow with PKCE** is the standard flow. The example below illustrates a **public client** (a native app using a claimed HTTPS redirect URI routed back to the app by the OS) with `client_id=report-reader`. If the client is a confidential backend, the token endpoint also requires client authentication per its registered method.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Lan
    participant C as Client: ReportReader
    participant AS as FileBox Authorization Server
    participant API as FileBox Resource Server

    U->>C: Choose to import files to build report
    C->>C: Generate state + code_verifier + code_challenge
    C->>AS: /authorize (client_id, scope, state, PKCE)
    AS->>U: Authenticate if needed
    AS->>AS: Verify client, permissions, and policy
    AS->>U: Request consent if needed
    U-->>AS: Allow read within appropriate scope
    AS-->>C: Redirect callback with code + state
    C->>C: Verify state
    C->>AS: /token (code, client_id, code_verifier)
    AS->>AS: Verify code, client, redirect, PKCE, and grant
    AS-->>C: Access token (+ refresh token if permitted)
    C->>API: GET /files/file-17 + Bearer access token
    API->>API: Verify token, scope, audience, ACL/tenant
    API-->>C: Return permitted file contents
~~~

### 5.1. Client Requests Permissions

The client sends the user to the authorization endpoint via a browser/system browser with an illustrative request:

~~~http
GET /authorize?response_type=code&client_id=report-reader&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&scope=files%3Aread&state=<RANDOM_STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: auth.filebox.example.test
~~~

Some systems also support `resource` per **RFC 8707** to specify the target API, such as `https://api.filebox.example.test`. This parameter must be supported and validated by the AS per policy; never assume every AS understands or honors it.

Key semantics:

- `client_id` identifies the registered client, not a secret.
- `redirect_uri` must match the callback registered/accepted under policy.
- `scope=files:read` is a **permission request**, not AS approval.
- `state` must be randomly generated by the client, bound to the transaction, and verified on callback to prevent response mix-ups/login CSRF.
- `code_challenge` with S256 is derived from the secret `code_verifier`; the verifier is sent only at the token endpoint, never in the authorization request.

### 5.2. AS Authenticates, Evaluates Grant and Consent

The AS validates the client, redirect URI, request, previously granted permissions, re-authentication requirements, account/tenant, and policy. If the user is not signed in, the AS performs authentication on the AS's own domain. When consent is required, the UI must clearly state which app is requesting which permissions, with sufficient specificity for the user to understand the decision.

The AS **does not necessarily prompt for consent every time**. Pre-existing grants, admin consent, or organizational policies may govern. What is mandatory is that **issued privileges are valid under policy**, not that a screen with an "Allow" button always appears.

If the user declines, the AS returns an appropriate authorization error (such as `access_denied` via callback per rules) and issues neither code nor tokens for the rejected request. If the approved scope is narrower than originally requested, the client must abide by the actual granted scope/grant; never assume it received all requested scopes.

### 5.3. AS Issues Authorization Code and Tokens

Once conditions are satisfied, the AS redirects to the registered callback:

~~~http
HTTP/1.1 302 Found
Location: https://client.example.test/callback?code=<AUTH_CODE>&state=<ORIGINAL_STATE>
~~~

The client checks `state` against the pending authorization transaction. The client sends the code to the token endpoint over TLS:

~~~http
POST /token HTTP/1.1
Host: auth.filebox.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTH_CODE>&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&client_id=report-reader&code_verifier=<ORIGINAL_CODE_VERIFIER>
~~~

The AS must confirm the authorization code is unexpired, unused, and bound to the right client, redirect URI, and PKCE challenge. The code is **single-use**, not an access token. When valid, the AS issues tokens:

~~~json
{
  "access_token": "<OPAQUE_OR_JWT_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "files:read"
}
~~~

This is an illustrative response; the AS may return a refresh token if policy permits and the client qualifies. OIDC only adds an ID token in appropriate OIDC flows, e.g., when `openid` is included; ID tokens are not proof of authorization to call FileBox API.

**Key point:** the client must rely on the permissions **granted in the response/token**, not the list of permissions it originally requested, to decide which API calls are valid.

## 6. How Does an Access Token Represent Delegated Permissions?

An **access token** is the artifact the client presents to an API. Two common styles exist:

| Format | How the API Checks It | Permission Update / Revocation Capability |
|---|---|---|
| **JWT access token** (often JWS-signed) | Verify signature, issuer, audience, timestamps, token type/profile, scopes, and permission policy | Signed claims usually remain fixed until expiration; revoking early requires extra state |
| **Opaque access token** | Introspection or state lookup mechanism trusted by the API | AS can reflect current entitlements/revocation; API-side caching can introduce lag |

JWT and opaque are **formats or verification mechanisms**, whereas delegated access is an **authorization model**. There is no rule that user-delegated access must use JWTs; opaque tokens can represent the exact same grant.

### Illustrative Delegated JWT Access Token

Suppose the AS issues a JWT access token under a profile accepting the claims below:

~~~json
{
  "iss": "https://auth.filebox.example.test",
  "sub": "user-lan-42",
  "aud": "https://api.filebox.example.test",
  "client_id": "report-reader",
  "scope": "files:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000600,
  "jti": "filebox-at-789"
}
~~~

The example shows only the **payload**, not a signed JWT. Timestamps are illustrative Unix seconds; field names and representations depend on the AS profile.

| Claim | Meaning in Example | Mistake to Avoid |
|---|---|---|
| `iss` | Issuing AS | Accepting any issuer as long as some signature verifies |
| `sub` | User subject per this token contract | Assuming `sub` means the same thing across every grant or issuer |
| `aud` | FileBox API permitted to accept token | Sending a FileBox token to Billing API |
| `client_id` | Client issued the access token per profile | Mistaking `client_id` for the human user's identity |
| `scope` | Granted operation category rights | Using `files:read` to edit/delete files or read another tenant's files |
| `exp` / `nbf` | Expiration / not-before timestamps | Ignoring timestamps or arbitrarily extending token life on the client |
| `jti` | Unique JWT identifier, if present | Treating this ID alone as proof the token has not been revoked |

In other profiles, field names may be `scp`, `azp`, custom claims, or introspection fields. Never guess formats: API and client must follow the **configured token contract**, clearly understanding actor/subject/client semantics for that grant.

**Signed JWTs are not encrypted by default.** Base64url decoding reveals the payload without proving the issuer or claims are trustworthy; the API must verify the signature using trusted keys and allowlisted algorithms. Never place passwords, refresh tokens, or unnecessary private data into readable payloads.

### When the Token Is Opaque

The API can send the token to the AS's introspection endpoint over a properly secured connection with client authentication:

~~~http
POST /introspect HTTP/1.1
Host: auth.filebox.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <RESOURCE_SERVER_AUTHENTICATION>

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS may return token state and attributes permitted for the API to see:

~~~json
{
  "active": true,
  "iss": "https://auth.filebox.example.test",
  "sub": "user-lan-42",
  "client_id": "report-reader",
  "aud": "https://api.filebox.example.test",
  "scope": "files:read",
  "exp": 1800000600
}
~~~

`active: true` is only one part of the decision. The API still must check audience, scope, subject/client per profile, and permissions on each file. Introspection responses are data from a trusted source over an authenticated channel; never trust spoofed responses or arbitrary token strings presented by the client.

## 7. Which Permissions Must the Resource Server Check?

Suppose ReportReader calls:

~~~http
GET /files/file-17 HTTP/1.1
Host: api.filebox.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

The API must determine:

1. Is there a properly formatted access token in `Authorization`? If missing or malformed, return the appropriate authentication error.
2. Is the access token valid? For JWTs, verify signature/`iss`/`aud`/lifetime/token type; for opaque tokens, use introspection or equivalent state. Never trust claims before verification.
3. Does scope permit **reading** files? `files:read` may suffice for the GET endpoint per contract; `files:write` does not implicitly grant read access unless the API explicitly defines it.
4. Does the delegated user/subject have permission to view **file-17** at request time? Check ACL/tenant/policy.
5. Is the client constrained by specific resources, data types, or policies? If AS/RS impose granular client/tenant/consent/resource bounds, the API must enforce them too.
6. Has the token been revoked, blocked, or required to pass sender constraints? If the design mandates it, verify status/key-possession proof accordingly.

Explanatory pseudocode:

~~~text
function readFile(request, fileId):
    token = extractBearerAccessToken(request.headers)
    if token is missing:
        return 401

    principal = validateAccessToken(
        token,
        expectedIssuer = "https://auth.filebox.example.test",
        expectedAudience = "https://api.filebox.example.test",
        requiredTokenType = "access",
        requiredTimeChecks = true
    )
    if principal invalid:
        return 401

    if "files:read" not in principal.scopes:
        return 403

    file = repository.findById(fileId)
    if file is missing:
        return 404

    if file.tenantId != principal.authorizedTenant:
        return 404  // example per policy hiding resource existence

    if not accessPolicy.canRead(
        subject = principal.userSubject,
        client = principal.clientId,
        file = file,
        delegationContext = principal.grantContext
    ):
        return 403

    return 200, file.allowedProjection()
~~~

This is pseudocode, **not** a specific library or language API; `grantContext` and `authorizedTenant` exist only if the system issues or retrieves corresponding trusted info. If the token lacks sufficient context, the API must query server-side policy/state or design proper bindings, never fabricating missing data.

A classic bug is **Broken Object Level Authorization (BOLA/IDOR)**: the API verifies the JWT and `scope` and returns data by ID without checking whether the user/tenant has rights to that object. Properly scoped delegation still cannot compensate for omitting this check.

### Common Error Responses

| Scenario | Appropriate Response | Meaning |
|---|---|---|
| Missing token or invalid/expired token | `401 Unauthorized` with `WWW-Authenticate: Bearer` when applicable | Client needs valid credentials |
| Valid token but missing `files:read` | Usually `403 Forbidden`; may include Bearer error `insufficient_scope` | Client lacks operation permission |
| Token has scope but file belongs to another tenant | `403` or `404` per information-hiding policy | Valid token does not imply object permission |
| User denied permission at AS | Authorization response carries error such as `access_denied` | Client must not self-grant denied scopes |

An insufficient-scope error is not a reason for a client to endlessly refresh tokens. Refreshing under the same grant must not automatically expand granted permissions.

## 8. Consent and Delegation Scope Must Be Understandable and Minimal

In systems displaying a consent screen, users should receive clear information: **which application**, **which resources**, **which operations**, **for what duration/ongoing access**, and **how to revoke** if supported by the product.

Example:

| Client Requests | Explanation to User | Assessment |
|---|---|---|
| `files:read` | "Read files you select or files permitted by policy" | Appropriate if bound to specific files/data sources |
| `files:write` | "Create, modify, or delete files" | Unnecessary for read-only or aggregation features |
| `offline_access` (OIDC when supported) | "Maintain access while you are not actively using the app", per policy | Clearly explain refresh token issuance and revocation |
| Full tenant admin rights | "Manage all organization content" | Only authorized admins/policies can grant within proper boundaries |

These are **illustrative scopes**, not a universal standard list. `offline_access` is an OIDC scope requesting a refresh token subject to OP/policy rules; never assume requesting a scope guarantees receiving a refresh token.

**Consent fatigue** happens when users repeatedly face confusing permission dialogs and click accept out of habit. To reduce risk:

- Request only permissions needed for the active feature; request additional permissions only when the user triggers a new task (**incremental authorization**) if supported by the AS.
- Provide descriptions closely matching actual impact; separate read and write rights.
- Never alter app names or use misleading provider logos; avoid redirecting users to login pages other than the trusted AS.
- Provide a place to review authorized apps, grant timestamps, and revocation controls, per system capabilities.
- When access must be limited to a single file, folder, or transaction, broad scopes alone may fall short; use resource policies and/or fine-grained authorization mechanisms.

### Fine-Grained Delegation Beyond Scope

Some AS implementations support **Rich Authorization Requests (RAR, RFC 9396)** with `authorization_details` to express structured permissions finer than a scope string, such as task types, target objects, and business parameters. This is an **AS-dependent capability** that both AS and RS must understand; clients cannot arbitrarily inject JSON and treat it as granted rights.

Example of a business-layer constraint object:

~~~json
{
  "type": "file_access",
  "actions": ["read"],
  "locations": ["https://api.filebox.example.test/files/file-17"]
}
~~~

This illustrates the concept, **not an official FileBox RAR profile**. Specific field names and values must be defined in the AS/RS contract. Even when a request specifies `file-17`, the API must still verify actual permissions and data state.

## 9. Distinguishing Access Tokens, Refresh Tokens, and ID Tokens in Delegated Access

| Token | Presented to Whom? | Function | Risk When Misused |
|---|---|---|---|
| **Access token** | Resource Server with matching audience | Lets client call API within valid grant/scope | Sent to wrong API, leaked bearer token, object-level privilege bypass |
| **Refresh token** | AS token endpoint | Obtain new access tokens within grant/policy limits | Sent to APIs, stolen to maintain persistent access |
| **ID token (OIDC)** | Client / Relying Party | Convey user authentication event details to client | Used as access token or mistaking client `aud` for API `aud` |

A **refresh token** is not "unlimited authority". It can expire, be rotated, or be revoked when the user removes access, the client loses trust, or policies change. Every refresh must obey the granted scope and current issuance conditions; never expand scopes beyond authorized bounds.

An **ID token** appears only in OIDC flows; in pure delegated OAuth examples, the client does not necessarily receive an ID token. APIs must never accept an ID token whose `aud` is the client in place of an access token whose `aud` is the Resource Server.

If an application wants both "Sign in with FileBox" and "Read your files", OIDC and OAuth authorization can be combined in one architecture, while keeping both purposes and verification checks strictly separated.

## 10. Grant Lifecycle, Token Lifecycle, and Revocation Decisions

A delegated grant can outlive a single access token, and token expiration does not necessarily terminate the underlying authorization grant.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Client requests permission
    Requested --> Denied: User/admin/policy denies
    Requested --> Authorized: Grant permitted
    Authorized --> Active: AS issues access token
    Active --> Active: New access token while grant remains valid
    Active --> Suspended: Token expired / policy blocks
    Suspended --> Active: New token issued if grant valid
    Authorized --> Revoked: Authorizing party/AS revokes
    Active --> Revoked: Grant/refresh token revoked
    Suspended --> Revoked: Grant revoked
    Denied --> [*]
    Revoked --> [*]
~~~

The diagram is a conceptual model: in practice **grants, access tokens, and refresh tokens have independent states**. An access token expiring does not turn the grant into "denied"; revoking a grant does not automatically vanish a JWT from devices holding copies.

Example:

1. **10:00:** User grants ReportReader `files:read`.
2. **10:01:** AS issues a 10-minute access token.
3. **10:08:** ReportReader calls API; API verifies token and ACL.
4. **10:09:** Client uses valid refresh token to obtain a new access token expiring at 10:19.
5. **10:11:** Original access token expires; API rejects the old token.
6. **10:12:** User revokes access in "Connected apps". AS invalidates the grant/refresh token per policy; the newer access token may require API introspection, denylist, or state-distribution mechanisms for early rejection.
7. **10:15:** If the newer access token is a self-validated JWT, the API performs no revocation status check, and the token is still unexpired (until 10:19), a copy could still work; design must choose an acceptable revocation lag.

**Expiration (`exp`)** is the token's timestamp limit; **revocation** is an explicit invalidation by state/policy. With opaque tokens and introspection, the AS can return `active:false` after revocation. If the API caches introspection, revocation effect lags until the cache expires. With self-validated JWTs, short lifetimes, denylists/session state, or other supporting mechanisms are needed if near-instant revocation is mandatory.

### Refresh Token Rotation and Reuse

If the AS enforces **refresh token rotation**, the client presents refresh token RT1 to receive a new access token and RT2; RT1 becomes invalid. If the AS sees RT1 reused, it may indicate replay and policy can revoke the entire token family/session. Clients must coordinate concurrent refresh requests to avoid false reuse triggered by two parallel requests sending RT1.

For public clients, AS implementations should apply modern security controls such as **refresh token rotation or sender-constrained refresh tokens** when issuing refresh tokens. Delegated privileges remain constrained by the authorizing party, consent/grant, and policy.

## 11. Protecting Delegated Tokens From Theft or Replay

A **bearer access token** can be used by whoever holds it, within server-accepted constraints. Therefore, when leaked via logs, XSS, URLs, storage, or malware, attackers can call APIs as the client until the token expires or is blocked.

| Threat | Impact on Delegation | Mitigation |
|---|---|---|
| **Phishing / consent phishing** | User tricked into granting access to malicious client | Clear client identity display, verify AS origin, warn on sensitive scopes, admin policy |
| **Access token leak** | Attacker uses token while unexpired | HTTPS, never log tokens, keep tokens out of URLs, short TTL, minimal scope/audience |
| **Refresh token leak** | Attacker keeps minting new access tokens unless blocked | Protect storage, rotation/reuse detection, sender constraint, grant revocation |
| **Replay** | Copied bearer token resent multiple times | DPoP/mTLS where supported, state/ID checks if applicable, anomaly monitoring |
| **Token substitution** | ID token or API A access token sent to API B | Verify token type, issuer, audience, scope, profile |
| **Confused deputy** | Client/API tricked into exercising its own rights for unauthorized request | Bind tokens to audience, client, subject, resource, and action; check at every hop |
| **BOLA/IDOR** | Client reads unauthorized objects despite read scope | ACL/tenant/resource policy on every request |
| **Overbroad grant** | Read-only app receives write/delete rights | Least privilege, incremental authorization, specific scopes/resources |
| **JWT verification bypass** | API only decodes payload or accepts unsafe algorithms | Verify signature with trusted issuer keys, allowlist algorithms, validate claims |

### Where Should Tokens Be Stored?

- **Web apps using Backend-for-Frontend (BFF):** store access/refresh tokens server-side; browser holds a `Secure`/`HttpOnly`/`SameSite` session cookie; prevent CSRF/XSS and protect sessions.
- **Browser SPA:** avoid storing long-lived tokens in JavaScript-accessible storage; in-memory tokens remain exposed during XSS. Consider BFF to protect refresh tokens.
- **Native mobile:** use OS secure secret storage (Keychain/Keystore) and system-browser login flows; avoid embedding client secrets as real secrets inside binaries.
- **Server-side clients:** protect client credentials, keys, and refresh tokens in secret stores with access limits and encryption; never place them in source code, logs, analytics, or error reports.

**DPoP** and **mTLS** are ways to **sender-constrain** tokens, requiring requests to include proof of key possession. They mitigate reuse of a lone copied token, yet do not replace scope, audience, ACL, policy, or revocation checks.

## 12. When One API Calls Another API on Behalf of a User

Suppose ReportReader calls FileBox API to read a file, and FileBox API then needs to call Search API. A common mistake is **forwarding the raw FileBox access token to Search API**, even though the token's `aud` is only FileBox. Search API must reject tokens not intended for it.

Design options include:

1. **Separate permissions and tokens per resource:** the client requests appropriate permissions for each API; the AS issues access tokens with the audience matching each specific API.
2. **Delegated token exchange / on-behalf-of where supported:** a trusted component requests another token from the AS to call the downstream API via **RFC 8693 Token Exchange** or an AS-supported equivalent. The AS must verify subject token, actor/client, purpose, audience, and policy; the new token carries appropriate privileges.
3. **Service-identity access when business logic warrants it:** an API can use its own client credentials for internal tasks when the permission model allows. Never label that as "user-consented access" when no user grant actually exists.

Target example for the second token:

~~~text
Token A: iss = FileBox AS, aud = FileBox API, scope = files:read
Token B: iss = Trusted AS, aud = Search API, scope = index:search

FileBox API -> Search API:
    Do not send Token A in place of Token B.
    Send Token B only when the AS has authorized the corresponding permission exchange/transition.
~~~

**Token exchange is not a way to self-escalate.** If the user only has permission to read file A, the downstream token must not become permission to read all indexes or edit files. Preserve delegation context and bind actor/subject per profile, with boundaries enforced by both the AS and downstream API.

## 13. Resource-Level Permission Decision Examples

Suppose Lan uses ReportReader and FileBox holds this data:

| File | Tenant | Lan's Rights | Notes |
|---|---|---|---|
| `file-17` | `acme` | Read | File shared with Lan |
| `file-18` | `acme` | Read and edit | File owned by Lan |
| `file-99` | `other-org` | None | File belongs to another tenant |

The AS issued ReportReader an access token for `https://api.filebox.example.test` with scope `files:read`, currently unexpired and accepted by the API. Decisions:

| Request From ReportReader | Outcome | Reason |
|---|---|---|
| `GET /files/file-17` | Allowed | Valid token, sufficient read scope, user can read file |
| `GET /files/file-18` | Allowed | Token has sufficient read scope, user can read file |
| `PATCH /files/file-18` | Denied | User can edit, yet **client/token was only delegated read access** |
| `GET /files/file-99` | Denied | Token has read scope, yet user/tenant lacks rights |
| `GET /billing/invoices` on Billing API | Denied | Wrong audience; FileBox token is not for Billing API |
| `GET /files/file-17` after token expires | Denied | `exp` passed; client needs a new valid token |
| `GET /files/file-17` after user revokes grant | Denied **once API detects revocation** | Immediacy depends on token/state/cache mechanism |

### Misconceptions to Spot

1. **"User logged in, so the client can call every API?"** No. Login proves identity in one system; delegated access requires appropriate grant, scope, audience, and policy.
2. **"User has admin rights, so a `files:read` token can edit files?"** No. User rights never expand the token's scope.
3. **"Matching scope is enough to GET anyone's file?"** No. ACL, tenant, and data policies are required.
4. **"ID token has `sub` and a good signature, so APIs can use it for authorization?"** No. ID tokens are for clients; APIs require proper access tokens.
5. **"When a user revokes access, issued JWTs immediately stop working?"** Not by default. Effect depends on AS/RS architecture and status checking.
6. **"Exchanging a refresh token lets the client ask for `files:write`?"** No. Refresh honors existing grant/policy; extra privileges require proper authorization.

## 14. Delegated Authorization Implementation Checklist

When integrating third-party clients or building a Resource Server accepting AS-issued access tokens, verify:

1. **Right flow:** use Authorization Code + PKCE for user-facing apps; authenticate confidential clients properly; never harvest passwords for other service accounts.
2. **Right client and callback:** `client_id` is registered, redirect URI is matched, `state` binds to the transaction; PKCE verifier is checked by the AS.
3. **Right authority:** user/admin/policy is authorized to grant that access; consent is meaningful and never exceeds baseline rights.
4. **Right scope and resource:** request/issue only needed permissions; APIs understand scopes, audiences, and enforce object/tenant authorization.
5. **Right token:** access tokens go to APIs; ID tokens stay with OIDC clients; refresh tokens go only to the token endpoint.
6. **Right security validation:** JWTs must verify issuer/signature/algorithm/`aud`/timestamps; opaque tokens must use trusted introspection/state lookups.
7. **Right storage and transport:** HTTPS, `Authorization: Bearer` where applicable, no tokens in URLs/logs, protected refresh tokens, sender constraints when warranted.
8. **Right lifecycle:** TTL, refresh rotation, revocation, introspection cache, tenant permission changes, and logout have well-defined behavior.
9. **Right per-request checks:** check action, resource ownership, tenant, and policy; prevent BOLA/IDOR.
10. **Right downstream calls:** never spray tokens to APIs with different audiences or escalate via token exchange.

**Key Takeaway:** delegated authorization gives a client **a bounded, approved set of rights** to act on resources. Effective permission exists only when **the token is valid, client and grant are permitted, the user/subject holds authority, the API matches audience, and resource-level policies all allow it**. Protecting delegation spans from the moment the user grants consent until the token expires or the grant is revoked.

### Reference Standards

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): resource owner, authorization grant, scope, client, and tokens.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): guidance for mitigating OAuth risks.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes to the requesting client.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): explicitly specifying target resources/APIs.
- [RFC 9396 — Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): structured authorization details.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) and [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): revoking and determining token state.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens in service-to-service calls per policy.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): distinguishing OIDC ID tokens from OAuth access tokens.
