# UserInfo endpoint

A web application uses **OpenID Connect (OIDC)** to sign users in. After **Authorization Code + PKCE** succeeds, the OIDC Client receives an **ID token** to verify the user's identity and an **access token** issued by the Authorization Server/OpenID Provider (OP). The application wants to display the user's name, avatar, and email, so it calls the **UserInfo endpoint**.

A common misconception is: *"Because UserInfo returns an email and name, I can just call UserInfo and treat every field as proof of authentication and authorization."* That assumption is insecure. **UserInfo is an OAuth 2.0 Protected Resource** that accepts a valid access token and returns **claims about the End-User** subject to granted scopes, permissions, and OP policy. It does not replace **ID token validation**, does not prove the user just interacted when the API was called, does not guarantee every attribute is present, and does not prove permission to read/modify business resources.

Specifically, under **OpenID Connect Core 1.0**, the OIDC Client **MUST verify that `sub` in the UserInfo Response matches `sub` in the ID token exactly**; if they differ, it **must not use** those UserInfo values. This constraint is essential to prevent the application from attaching **user A's** profile info to **user B's** login session.

This lesson belongs to the **OpenID Connect** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. Its focus is the trust model among Client, OP, and Resource Server, ID/access/refresh token lifecycles, JWT/opaque tokens, claims, scope, audience, secure storage, token revocation, and preventing bearer credential leakage or replay.

## 1. Learning objectives

After completing this lesson, you will be able to:

1. Define the **UserInfo endpoint** and explain why it is an **OAuth 2.0 Protected Resource** in OIDC architecture.
2. Distinguish the roles of the **ID token**, **access token**, **refresh token**, and **UserInfo Response**.
3. Describe the Authorization Code + PKCE/OIDC flow: authenticate, exchange code, validate ID token, call UserInfo, and bind claims to the right user.
4. Locate the endpoint via **OIDC Discovery**, rather than trusting caller-supplied URLs.
5. Send HTTP GET or POST requests with a **Bearer access token**, handling success, expired tokens, and insufficient scopes.
6. Understand **Standard Claims** such as `sub`, `name`, `email`, `email_verified`, `picture`, `locale`, `address`, and when they may be absent.
7. Enforce **UserInfo `sub` == ID token `sub`** and detect issuer confusion, token substitution, and account confusion.
8. Analyze `openid`, `profile`, `email`, `address`, `phone`, the `claims` parameter, and consent/minimization policies.
9. Distinguish a **plain JSON** UserInfo Response from a **signed/encrypted JWT** response when both parties register that profile.
10. Apply endpoint security on both the OP and OIDC Client sides, with HTTP and Java examples, test matrices, and deployment checklists.

## 2. What is the UserInfo endpoint?

According to **OpenID Connect Core 1.0, §5.3**, the UserInfo endpoint is an **OAuth 2.0 Protected Resource** that returns **Claims about the Authenticated End-User** when presented with an access token issued through OpenID Connect Authentication.

In context:

- **OpenID Provider (OP)** authenticates the user and exposes OIDC endpoints.
- **OIDC Client/Relying Party (RP)** receives the ID token to verify login; if it needs profile attributes, it may call UserInfo.
- **UserInfo endpoint** is a Resource Server dedicated to supplying End-User claims per token and policy.
- **Access token** is the credential for calling UserInfo, **not the ID token** and not a refresh token.
- **UserInfo Response** contains the released attributes; `sub` is the binding point to the user authenticated in the ID token.

### 2.1. Architectural parties

| Role/component | Example | Responsibility |
|---|---|---|
| **End-User / Resource Owner** | `user-742` | Signs in and may authorize the client to access profile info per policy. |
| **OIDC Client / Relying Party** | `shop-web` or `shop-bff` | Validates ID token, calls UserInfo with access token, consumes claims safely. |
| **OpenID Provider (OP)** | `https://login.example.com` | Authenticates the user; serves as AS and exposes the UserInfo endpoint. |
| **Authorization Endpoint** | `/authorize` | User authentication/authorization flow. |
| **Token Endpoint** | `/token` | Exchanges authorization code, issues ID/access/refresh tokens per policy. |
| **UserInfo Endpoint** | `/userinfo` | Receives access token, returns user claims matching grant/token. |
| **Business application/other Resource Server** | `orders-api` | Validates API-specific access token and order permissions; **must not be replaced by reading UserInfo**. |

**A product may co-host the OP, Authorization Server, and UserInfo endpoint on the same domain**, yet protocol boundaries remain distinct. UserInfo accepts a bearer access token and returns claims; the token endpoint exchanges codes/refreshes; resource APIs enforce business permissions independently.

### 2.2. What UserInfo does not do

- Does not issue a new login result merely because someone presents a bearer token.
- Does not exchange a refresh token for an access token.
- Does not return passwords, private keys, client secrets, or a list of every admin privilege.
- Does not guarantee the client always receives full name, email, address, and phone number.
- Does not prove email is a stable identity key or that one person owns every resource.
- Does not replace ID token validation, CSRF/PKCE/state checks during login, or authorization at APIs.
- Does not imply an access token valid at UserInfo is valid at any other Resource Server.

## 3. ID token, access token, refresh token, and UserInfo: role separation

| Component | Who uses/verifies | Purpose | Must not be used in place of |
|---|---|---|---|
| **OIDC ID token** | **OIDC Client** | Authentication result for the End-User, with issuer/subject/audience/time and OIDC claims. | Access token calling UserInfo or APIs. |
| **OAuth access token** | **UserInfo endpoint or designated Resource Server** | Credential to access an authorized protected resource. | Proof of fresh login; permission for every API. |
| **OAuth refresh token** | **AS/OP token endpoint** | Requests a new access token within grant/client/policy limits when issued. | Token sent to UserInfo/RS. |
| **UserInfo Response** | **OIDC Client** | End-User claims linked to the ID token, used for display/profile sync per policy. | ID token validation or record-level permission checks. |
| **BFF session cookie** | Browser ↔ BFF | Looks up server-side application session. | OAuth access token at UserInfo. |

### 3.1. Comparing the two intended recipients via `aud`

Illustrative ID token:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "shop-web",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

`aud=shop-web` because the ID token is **intended for the OIDC Client**. It is **not a credential** to call UserInfo.

Illustrative JWT access token per OP profile:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "userinfo",
  "client_id": "shop-web",
  "scope": "openid profile email",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

`aud=userinfo` in this example is an **illustrative configuration choice**, not a mandatory audience for every OP. Some OPs issue opaque access tokens or use different audience profiles; the UserInfo endpoint must verify that the token **is accepted for that protected resource** per OP design.

**Do not manually inject `aud=orders-api` into a UserInfo access token** or use an ID token `aud=shop-web` as a profile-reading token solely because they share `sub`.

### 3.2. A UserInfo Response does not always have `aud`

For a typical JSON response:

~~~json
{
  "sub": "user-742",
  "name": "Nguyen Minh Anh",
  "picture": "https://images.example.com/avatar/user-742.png",
  "email": "minh.anh@example.net",
  "email_verified": true
}
~~~

These are **claims returned in an HTTP response**, not an access token or ID token itself. This JSON may lack `iss`/`aud`; trust is established via **HTTPS, a trusted OP endpoint, the access token used, and matching `sub` against the verified ID token**. If a JWT UserInfo Response is used, additional signature/issuer/audience checks apply per profile.

## 4. Authorization Code + PKCE flow and UserInfo's position

~~~mermaid
sequenceDiagram
    autonumber
    actor U as End-User
    participant B as Browser
    participant C as OIDC Client / BFF
    participant OP as OpenID Provider
    participant UI as UserInfo Endpoint
    participant API as Orders Resource Server

    U->>B: Select sign in
    B->>C: GET /login
    C->>C: Generate state, PKCE verifier, nonce if needed
    C-->>B: Redirect to OP /authorize, scope=openid profile email
    B->>OP: Authorization request
    OP->>U: Authenticate and consent per policy
    U-->>OP: Complete interaction
    OP-->>B: Redirect back to client with authorization code
    B->>C: Callback code + state
    C->>C: Verify state, issuer/transaction binding
    C->>OP: POST /token, code + PKCE + client auth if confidential
    OP-->>C: ID token + access token (+ refresh if issued)
    C->>C: Verify ID token per OIDC
    C->>UI: GET /userinfo, Bearer access token
    UI-->>C: JSON/JWT claims, with sub
    C->>C: Assert UserInfo.sub == IDToken.sub
    C-->>B: App session and appropriate profile display
    C->>API: Separate access token for Orders API if issued
    API->>API: Verify aud, scope, and order permissions
~~~

**UserInfo is called after obtaining an appropriate access token**, and is not a mandatory step to prove login in every application. An OIDC Client may have enough information from the ID token and skip calling UserInfo if no extra claims are needed.

### 4.1. What must happen before using UserInfo

1. Client starts an authorization transaction with `state` and PKCE, using the configured redirect URI/issuer; OIDC `nonce` per flow and profile when applicable.
2. OP authenticates the user and issues an authorization code within permitted scopes.
3. Client validates `state` and issuer/redirect binding, then exchanges the code at the token endpoint using `code_verifier`; confidential clients authenticate via their registered method.
4. Client validates the **ID token** per OIDC: signature/algorithm, `iss`, `aud`, expiration, `nonce` if applicable, and other flow conditions.
5. Client takes the **access token** from the valid token response and calls UserInfo at the trusted OP endpoint.
6. Client validates the UserInfo Response and **matches `sub` exactly** against the verified ID token.
7. Only then does it bind the profile claims to the logged-in user/session.

### 4.2. Vulnerability if UserInfo "logs in" the client on its own

If an application accepts a browser-supplied access token, calls a URL named `userinfo`, and uses the returned `email` to create an authenticated session **without verifying issuer, token purpose, ID token, and `sub` binding**, the app risks **login confusion/account linking vulnerabilities**.

UserInfo is a supplementary claim source within a **valid OIDC authentication context**, not any arbitrary API returning username JSON.

## 5. Discovering the UserInfo endpoint via OIDC Discovery

An OIDC Client must clearly know the **issuer of the OP it trusts** and the endpoints belonging to that issuer. Under **OpenID Connect Discovery**, the OP typically publishes metadata at:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: login.example.com
Accept: application/json
~~~

Illustrative document:

~~~json
{
  "issuer": "https://login.example.com",
  "authorization_endpoint": "https://login.example.com/oauth2/authorize",
  "token_endpoint": "https://login.example.com/oauth2/token",
  "userinfo_endpoint": "https://login.example.com/oidc/userinfo",
  "jwks_uri": "https://login.example.com/oauth2/jwks",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "scopes_supported": ["openid", "profile", "email", "address", "phone"],
  "claims_supported": [
    "sub", "name", "preferred_username",
    "picture", "email", "email_verified", "locale", "updated_at"
  ]
}
~~~

**This is illustrative metadata, not a description of a specific provider.** Attributes like `scopes_supported`/`claims_supported` may be absent; listing them in metadata does not guarantee every claim will be returned for every user/client.

### 5.1. Verify metadata, do not merely look for strings ending in `/userinfo`

The client must:

- Start from a **trusted issuer** via configuration/tenant registration, not from a self-asserted URL in a request.
- Fetch metadata over HTTPS, checking TLS certificate and hostname.
- Verify the `issuer` field **matches exactly** the expected issuer per OIDC rules.
- Accept only a trusted `userinfo_endpoint` per the app's SSRF/egress policy; never send access tokens to arbitrary hostnames.
- Keep issuer and endpoints consistent with the authorization transaction, especially when integrating multiple OPs.
- Disable automatic redirects when an HTTP client sends a bearer token to another URL; prevent `Authorization` headers from leaking to untrusted origins.
- Never assume `userinfo_endpoint = issuer + "/userinfo"` across every provider.

### 5.2. Multi-OP and issuer mix-up

Suppose an app supports `login-a.example.com` and `login-b.example.com`. An ID token from OP A must not be used to associate a UserInfo response from OP B, even if emails match.

Session binding:

~~~text
login_transaction:
  expected_issuer = https://login-a.example.com
  client_id       = shop-web-a
  state_reference = ...
  id_token_sub    = user-742
  userinfo_uri    = trusted metadata from issuer A
~~~

**Never read the UserInfo URL from browser input or unverified ID token contents.** The client calls only the endpoint of the OP verified in that exact authorization transaction.

## 6. HTTP requests to UserInfo: GET, POST, and Bearer tokens

Per OIDC Core, the UserInfo endpoint **supports HTTP GET and HTTP POST**. The client sends the access token per **OAuth 2.0 Bearer Token Usage (RFC 6750)**; the common secure practice is **Authorization: Bearer** over HTTPS.

### 6.1. HTTP GET is recommended when retrieving claims

~~~http
GET /oidc/userinfo HTTP/1.1
Host: login.example.com
Authorization: Bearer ACCESS_TOKEN_FOR_USERINFO_EXAMPLE
Accept: application/json
~~~

Illustrative JSON response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "sub": "user-742",
  "name": "Nguyen Minh Anh",
  "email": "minh.anh@example.net",
  "email_verified": true,
  "locale": "vi-VN"
}
~~~

The Bearer token in the example is a **dummy string**. Never place real values in docs, logs, URLs, or screenshots. Response metadata/cache policies must align with privacy policies and HTTP standards; clients must prevent cross-user caching mistakes.

### 6.2. HTTP POST is also valid

~~~http
POST /oidc/userinfo HTTP/1.1
Host: login.example.com
Authorization: Bearer ACCESS_TOKEN_FOR_USERINFO_EXAMPLE
Accept: application/json
Content-Length: 0
~~~

Do not assume "UserInfo is GET-only" when writing a standard OIDC OP. Whether the client chooses GET or POST, **the decisive factor is a valid bearer token authorized for UserInfo**, not a method that looks like a login.

### 6.3. Do not place access tokens in query strings

**Avoid:**

~~~http
GET /oidc/userinfo?access_token=SECRET_REAL_TOKEN HTTP/1.1
Host: login.example.com
~~~

Tokens in URLs can leak via access logs, tracing, browser history, referrers, proxies, analytics, or emails. **RFC 6750** describes multiple ways to pass bearer tokens, yet query parameters pose high exposure risk and should be avoided when the Authorization header is available.

Never send a refresh token to UserInfo. If the access token expires, the client must handle it through the **token endpoint** per grant and policy, not substitute a refresh token as a bearer credential.

### 6.4. Connections and token sources must respect boundaries

- Call UserInfo **only** over TLS/HTTPS to a trusted endpoint, without disabling certificate/hostname validation.
- The access token used for this endpoint must come from the **appropriate authorization transaction/authorized-client state**, never from a user-supplied URL.
- Never forward an ID token or client assertion instead of an access token.
- Never attach a bearer token automatically to every HTTP request in a shared client that might hit other hosts.
- Confirm token lifetime and policy with the provider; UserInfo can return `401` when the access token expires even if the browser session still exists.

## 7. UserInfo Response: `sub` and Standard Claims

A typical UserInfo JSON response:

~~~json
{
  "sub": "user-742",
  "name": "Nguyen Minh Anh",
  "given_name": "Minh Anh",
  "family_name": "Nguyen",
  "preferred_username": "minhanh",
  "profile": "https://profiles.example.com/minhanh",
  "picture": "https://images.example.com/avatar/user-742.png",
  "website": "https://example.net",
  "email": "minh.anh@example.net",
  "email_verified": true,
  "gender": "female",
  "birthdate": "1996-04-17",
  "zoneinfo": "Asia/Ho_Chi_Minh",
  "locale": "vi-VN",
  "phone_number": "+84 9xx xxx xxx",
  "phone_number_verified": false,
  "address": {
    "formatted": "Ho Chi Minh City, Viet Nam",
    "country": "Viet Nam"
  },
  "updated_at": 1893452400
}
~~~

This is an **illustrative composite of many claims** for reading practice. Most apps should not request every claim in this example—especially birthdate, phone, and address—without a legitimate authorized purpose.

### 7.1. Standard Claim groups to recognize

| Claim | Type/meaning | Usage notes |
|---|---|---|
| `sub` | String, OP-issued subject identifier. | **Mandatory** in UserInfo response; must match ID token `sub` exactly. |
| `name` | String, full display name. | Mutable; do not use as identity key. |
| `given_name`, `family_name`, `middle_name` | String, name components. | May not fit all cultures and may be absent. |
| `nickname`, `preferred_username` | String, preferred nickname/username. | Not guaranteed unique, immutable, or verified. |
| `profile`, `picture`, `website` | URL strings. | Profile data, not automatically safe to fetch or render as HTML. |
| `email` | String, email address. | Mutable/reusable; do not use as primary identity key. |
| `email_verified` | Boolean, OP's email verification status. | Depends on OP criteria; **not MFA, proof of current ownership, or authorization**. |
| `gender`, `birthdate` | Strings per profile. | Potentially sensitive personal data; request only when truly needed. |
| `zoneinfo`, `locale` | Strings, preferred time zone and language. | Useful for display; requires fallback and validation. |
| `phone_number` | String, phone number. | Do not use as an immutable account key. |
| `phone_number_verified` | Boolean, phone verification status. | Does not imply user currently holds the device or completed MFA for this transaction. |
| `address` | JSON object with OIDC address components. | May require privacy protection and retention limits. |
| `updated_at` | Number, timestamp of user info per OP. | Not the ID token's `auth_time` or `iat`. |

### 7.2. `sub` differs from email, username, and phone number

If `user-742` changes email from `old@example.net` to `new@example.net`, `sub` under the same issuer/subject policy remains the user's stable OIDC identifier by contract. If an app uses email as its account linking key, changing/reusing emails can cause **account takeover/account confusion**.

Commonly used linking key:

~~~text
external_identity_key = (trusted_issuer, verified_sub)
~~~

With pairwise subject identifiers, `sub` can differ across clients/sector identifiers; never auto-merge accounts across apps simply because names/emails match. A multi-issuer system must **not** use `sub` alone as a global user ID.

### 7.3. Claims may be absent or null

`profile`, `email`, `phone_number`, and other fields **must not be assumed always present**. An OP may return only a subset because:

- The user lacks that info.
- The client did not request the relevant scope/claims.
- The user/admin withheld consent or privacy policy denied it.
- The OP does not support the claim or source it from that data store.
- The data is unverified, deleted, or restricted for that recipient.

Clients should tolerate missing fields, apply safe display fallbacks, and never infer `email_verified=true` when the claim is absent.

### 7.4. Names and profile URLs are untrusted data for rendering

Even though UserInfo comes from a trusted OP, values like `name`, `profile`, and `picture` may contain user-controlled data. When rendering in HTML, apply **output encoding**; when displaying images/URLs, enforce URL safety policies and load only from allowed domains to prevent XSS/SSRF/HTML injection.

**Trusting the authentication source does not make every string from that source safe for every sink.**

## 8. Mandatory rule: UserInfo `sub` must match ID token `sub`

This is a particularly crucial check mandated by OIDC Core for clients:

> The `sub` value in the UserInfo Response **must be verified to match exactly** the `sub` value in the ID token. If they do not match, the values in the UserInfo Response **must not be used**.

### 8.1. Valid example

Verified ID token:

~~~json
{
  "iss": "https://login.example.com",
  "aud": "shop-web",
  "sub": "user-742",
  "exp": 1893453000,
  "iat": 1893452400
}
~~~

UserInfo returns:

~~~json
{
  "sub": "user-742",
  "name": "Minh Anh",
  "email": "minh.anh@example.net"
}
~~~

The client may use profile claims per app policy after validating endpoint/token/response, **because `sub` matches exactly** the user authenticated in the ID token.

### 8.2. Invalid example

ID token `sub=user-742`, UserInfo:

~~~json
{
  "sub": "admin-001",
  "name": "System Administrator",
  "email": "admin@example.net"
}
~~~

**You must reject the UserInfo claims.** Never "fix" this by:

- Switching the session principal from `user-742` to `admin-001`.
- Keeping the original user while accepting `admin-001`'s email/role.
- Comparing only email or username instead of `sub`.
- Treating two subjects as equal despite case differences or arbitrary string normalization.
- Falling back to another issuer's UserInfo endpoint until a matching email is found.

### 8.3. Exact match, no normalization

~~~text
ID Token sub:    "user-742"
UserInfo sub:    "user-742"        -> MATCH

ID Token sub:    "User-742"
UserInfo sub:    "user-742"        -> MISMATCH

ID Token sub:    "user-742"
UserInfo sub:    " user-742 "      -> MISMATCH

ID Token sub:    "user-742"
UserInfo sub:    "user-742-extra"  -> MISMATCH
~~~

Do not trim whitespace, lowercase, strip accents, match prefixes/substrings, or map `sub` to email to "rescue" a response. If the OP genuinely misbehaves, handle it via incident/trust policy rather than loosening subject binding in the client.

### 8.4. Why verify `sub` when already using HTTPS?

HTTPS authenticates the connection to the trusted endpoint and protects the response in transit. It **does not prove the response belongs to the session's End-User** when there is a chance that:

- **User B's** access token was misused in user A's session due to a token store/cache bug.
- Concurrent requests crossed authorized client/grant references.
- A provider or proxy misconfigured user context.
- Token responses or UserInfo data were swapped across tenants/clients.
- The client accidentally called another issuer's UserInfo endpoint.

The `sub` check is the final barrier against **subject confusion**. It complements issuer, audience, token validity, and authorization transaction checks rather than replacing them.

## 9. Do not use UserInfo to replace authorization

Suppose the user has:

~~~text
ID token:
  iss = https://login.example.com
  sub = user-742
  aud = shop-web

UserInfo:
  sub = user-742
  email = minh.anh@example.net
  email_verified = true

Orders API request:
  GET /tenants/tenant-anpha/orders/99
~~~

UserInfo confirms the profile info associated with this user per the OP. It **does not** state that user-742 belongs to tenant Anpha, holds scope `orders:read`, may view order-99, or may approve refunds.

The Resource Server must still check:

1. **Access token intended for Orders API**, matching issuer/audience, valid lifetime, and token purpose.
2. `scope`/permissions issued by the AS, per RS contract.
3. Tenant membership and role in the **target tenant**.
4. Ownership, ACL, or object-level policy on **order-99**.
5. Business state, step-up/reauthentication requirements for sensitive actions if needed.

### 9.1. `email_verified=true` does not grant admin permissions

An email belonging to a corporate domain or `email_verified=true` **does not** grant access to corporate data. Email domains may not equal membership/roles and can change. Even if a system uses domain as an onboarding signal, independent tenant/permission policies and verification steps are still mandatory.

### 9.2. UserInfo is a claims API, not an "admin API"

Standard UserInfo returns claims authorized for the client. It **must not** by default allow a client to:

- Reset user passwords.
- Administer users/roles/tenants.
- Read data for arbitrary accounts.
- Perform actions on other APIs just because `scope=openid` is present.
- Query info about arbitrary users via `?sub=target_user`.

Identity management functions are **separate APIs with separate permissions, separate audiences, and separate policies**. Never turn UserInfo into "look up any user" using a generic client ID and bearer token.

## 10. Scopes, `claims` parameter, and consent govern UserInfo data

In OIDC, common scopes related to UserInfo include `openid`, `profile`, `email`, `address`, and `phone`. **Requested scopes** do not mean **every claim in those groups is always returned**.

### 10.1. Illustrative authorization request

~~~http
GET /oauth2/authorize?response_type=code&
  client_id=shop-web&
  redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
  scope=openid%20profile%20email&
  state=TRANSACTION_STATE_EXAMPLE&
  code_challenge=S256_CHALLENGE_EXAMPLE&
  code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

The request is wrapped across lines for readability; in production it must be validly URL-encoded as a single HTTPS URL. `openid` distinguishes an **OIDC authentication** request from plain OAuth. `profile` and `email` request corresponding claim groups if permitted by the OP. `state` and PKCE protect the authorization flow, **not UserInfo scopes**.

**Do not request `address`/`phone`/`birthdate` if the app only displays name and avatar.** Pick minimal scopes, and define processing purpose and retention before requesting more personal data.

### 10.2. Meaning of each scope

| Scope | Typically associated information | Points to remember |
|---|---|---|
| `openid` | Enables OpenID Connect; requests ID token per flow. | Does not guarantee name/email/phone are returned. |
| `profile` | `name`, `family_name`, `given_name`, `middle_name`, `nickname`, `preferred_username`, `profile`, `picture`, `website`, `gender`, `birthdate`, `zoneinfo`, `locale`, `updated_at`. | OP may return only a subset depending on user and policy. |
| `email` | `email`, `email_verified`. | Does not guarantee email exists or `email_verified=true`. |
| `address` | `address` object. | Personal info; weigh legitimate need. |
| `phone` | `phone_number`, `phone_number_verified`. | Never use phone number as an immutable user ID. |

The table lists **standard claim groups** under OIDC, not a mandate forcing the OP to return all of them. AS-granted `scope` may also be narrowed; always inspect actual token responses and policies.

### 10.3. OIDC `claims` parameter

When supported by the OP, OIDC lets a client specify desired claims in the **ID Token** or **UserInfo Response**. Example JSON structure of the `claims` request parameter:

~~~json
{
  "userinfo": {
    "given_name": null,
    "family_name": null,
    "email": {
      "essential": true
    }
  },
  "id_token": {
    "auth_time": {
      "essential": true
    }
  }
}
~~~

The client **URL-encodes the entire JSON** into the `claims` parameter on the authorization request per OIDC; never send this raw object as a header to the UserInfo endpoint. `essential` expresses importance in processing claims per OIDC, **not a way to compel the OP to disclose data against consent/policy**.

A claim may still be absent or withheld despite being requested; the app must handle missing fields/errors per the OP contract. Never escalate privileges or bypass policies to "satisfy essential".

### 10.4. Consent does not mean unlimited data use

Users may see a screen allowing a client to read profile info. Yet the OP/AS must still enforce:

- Client registration, grant, and intended recipient.
- Approved scopes/claims and user/organizational policy.
- Valid consent when needed, plus revocation capability.
- Actually shareable data and verification level.
- Privacy protection policies, retention limits, and purpose limitation.

**Never use UserInfo to bypass permissions:** if a client only holds `openid profile`, it must not "try" querying others' phone numbers or addresses by appending `?sub=...` or `?scope=phone` to a UserInfo request.

### 10.5. `offline_access` and refresh tokens are separate

OIDC `offline_access` relates to requesting a refresh token per OP policy. It **is not a group of UserInfo claims** and does not let UserInfo pull data for all users after browsers close.

If issued a refresh token, the client can obtain a new access token at the **token endpoint**, then call UserInfo while the new access token is authorized. The OP may have revoked consent, scopes, or permissions in the meantime.

## 11. UserInfo responses as JSON, signed JWT, or encrypted JWT

Not every UserInfo response shares the same format. OIDC Core permits **plain JSON responses** or **signed and/or encrypted JWT** responses per OP/Client registration and configuration.

### 11.1. Common case: JSON over HTTPS

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "sub": "user-742",
  "name": "Nguyen Minh Anh",
  "email": "minh.anh@example.net"
}
~~~

With plain JSON, the client **has no separate JWS signature on the response to check**. Trust stems from the **verified TLS endpoint**, the bearer token sent to the right OP, and crucially that **`sub` matches the ID token**. JSON fetched from an arbitrary HTTP endpoint cannot authenticate a user.

### 11.2. Signed UserInfo Response

A client can register a **signed UserInfo Response** via metadata/profile, such as an appropriate `userinfo_signed_response_alg`. The OP returns claims as a **signed JWT**; the client must verify the JWS and OIDC conditions before using the claims.

Illustrative payload (not a signed JWT):

~~~json
{
  "iss": "https://login.example.com",
  "aud": "shop-web",
  "sub": "user-742",
  "name": "Nguyen Minh Anh",
  "email": "minh.anh@example.net"
}
~~~

Key steps:

1. Accept signed responses only if **agreed via registration/profile**; never trust arbitrary `alg` values.
2. Verify the signature with the trusted OP key and registered algorithm, never fetching keys from an arbitrary URL in the JWT header.
3. Validate `iss`, `aud`, and required claims per **signed UserInfo response** rules, without confusing response `aud` with **access token** audience.
4. If the response/profile includes expiration, verify timestamps per semantics.
5. **Still compare `sub` exactly against ID token `sub`**, even when the JWS signature is valid.

**A signed UserInfo JWT is not an ID token.** It serves a different purpose and must not be used like an access token to call APIs.

### 11.3. Encrypted UserInfo Response

If client/OP register encrypted responses (e.g., `userinfo_encrypted_response_alg` and `userinfo_encrypted_response_enc` per profile), the OP can encrypt claims so only the intended client can read them. The app must:

- Hold the appropriate decryption key and protect the private key securely.
- Enforce allowed encryption/key algorithms; reject unexpected formats.
- If the response is **both signed and encrypted**, decrypt and verify the inner signature in the proper order/profile.
- Never equate "decryption succeeded" with verified signature/issuer/subject.
- Match `sub` against the ID token before using data.

For signed/encrypted responses, HTTP `Content-Type` is typically `application/jwt` per OIDC. A plain JSON parser cannot parse JWT Compact Serialization, so the OIDC Client must know and apply the configured response mode.

### 11.4. Reject arbitrary algorithms or key sources

JWT UserInfo Responses still carry normal JWT risks: `alg=none`, algorithm/key confusion, forged `kid`, `jku`/`x5u` pointing to untrusted URLs, mishandled nested JWTs, and cross-purpose response reuse.

**A valid JWT signature from another issuer is still insufficient.** The client must bind the response to the **right OP, right client, and right session user**.

## 12. Security checks on the OP's UserInfo endpoint

UserInfo is not just a JSON-returning controller. Because it is a protected resource, the OP must enforce policy when receiving an **access token**.

### 12.1. Minimum verification chain

~~~mermaid
flowchart TD
    A[Client calls UserInfo over HTTPS] --> B{Access token via Bearer scheme?}
    B -- No --> R[401 or appropriate OAuth Bearer error]
    B -- Yes --> C{Token valid for UserInfo?}
    C -- No --> R
    C -- Yes --> D{Issuer, client, audience/resource, expiry, and state valid?}
    D -- No --> R
    D -- Yes --> E{Which claims do grant/scopes/consent allow?}
    E -- Insufficient --> F[Restrict claims or appropriate policy error]
    E -- Sufficient --> G[Look up token subject's profile]
    G --> H[Apply data minimization, privacy, and response policy]
    H --> I[Return JSON or JWT per registration, always with sub]
~~~

Real deployments may split validations across Authorization Server, API gateway, token introspection, and UserInfo app. **Never skip a required security boundary just because the endpoint runs on the same host as the OP.**

### 12.2. Token validation

For a **JWT access token**, the endpoint checks:

- Issuer and public signing key/trust source; signature/algorithm.
- Token purpose/profile is access token, not ID token or refresh token.
- Audience/resource binding **per the OP's UserInfo contract**; never assume every OP uses `aud=userinfo`.
- `exp`, `nbf`, time bounds, and status/revocation if applicable.
- Client/grant/context and scopes authorized to read claims.
- Sender proof/binding if the token is DPoP/mTLS-bound per supported profile.

For an **opaque access token**, the endpoint looks up the token or introspects via a trusted component, checking `active`/client/subject/scopes/expiry and policy. `active=true` does not replace remaining resource/scope checks.

### 12.3. Determine subject from the token, not caller input

**Wrong:**

~~~text
GET /userinfo?sub=admin-001
Authorization: Bearer <TOKEN_OF_user-742>

server:
  return findUser(request.sub)
~~~

**Correct in principle:**

~~~text
token = validateAccessToken(request)
subject = token.boundAuthenticatedEndUser
allowedClaims = policy.allowedClaims(token.client, token.scopes, token.grant)
return subjectProfile(subject).project(allowedClaims, include="sub")
~~~

Derive the End-User from the **AS-verified token/grant**, never from a `user_id`/`sub` query parameter, custom header, or body. An admin API reading other users needs a **separate** authentication/authorization contract rather than "upgrading" UserInfo.

### 12.4. Do not return every claim just because the token has `openid`

Restrict claims based on scopes, claims requests, consent, and policy. Avoid returning phone numbers, birthdates, addresses, or internal roles/entitlements when unrequested. Sensitive fields need corresponding audit/retention controls.

`scope=openid` pertains to OIDC authentication, **not a wildcard "read all PII"**.

### 12.5. Prevent leaks via caches, logs, and errors

- Avoid caching personal data across users/clients/tenants; never use a cache key consisting only of path `/userinfo`.
- If caching at the edge, apply proper response headers and user/credential-scoped cache keys; disable public caching by default.
- Never log raw `Authorization: Bearer`, access tokens, ID tokens, sensitive UserInfo bodies, or full profile JWTs.
- Apply rate limiting, anomaly detection, TLS, timeouts, and response size caps.
- Never return detailed errors revealing "this subject's email address" when a token is invalid.

### 12.6. Sender-constrained tokens do not replace user consent

DPoP/mTLS can curb replay of a copied token without the proof/key, yet **grant, subject, scope, and privacy policy** must still be enforced. Possessing a client key does not grant it permission to read every user's UserInfo.

## 13. Client-side integration: Java 17 and Jackson example

The example below illustrates a **BFF/server-side OIDC Client** that has:

- **Previously verified the ID token** per OIDC standards.
- Obtained `verifiedIdTokenSub` from the verified ID token, not from a browser body.
- Obtained an access token from valid authorized-client state.
- Configured a **trusted static UserInfo URI** from verified issuer metadata.
- Handled **JSON UserInfo Response**, not signed/encrypted JWT mode.

### 13.1. Java HTTP client checking JSON and `sub`

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public final class OidcUserInfoClient {
    // Obtain URI from verified issuer metadata, not from browser requests.
    private static final URI TRUSTED_USERINFO_URI =
        URI.create("https://login.example.com/oidc/userinfo");

    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private final ObjectMapper mapper = new ObjectMapper();

    public UserProfile fetch(
            String accessToken,
            String verifiedIdTokenSub
    ) throws IOException, InterruptedException {

        if (accessToken == null || accessToken.isBlank() ||
                verifiedIdTokenSub == null || verifiedIdTokenSub.isBlank()) {
            throw new SecurityException("missing_oidc_context");
        }

        HttpRequest request = HttpRequest.newBuilder(TRUSTED_USERINFO_URI)
            .GET()
            .timeout(Duration.ofSeconds(5))
            .header("Authorization", "Bearer " + accessToken)
            .header("Accept", "application/json")
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() != 200) {
            // Do not log Authorization header, token, or response body.
            throw new SecurityException("userinfo_unavailable");
        }

        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("")
            .toLowerCase(Locale.ROOT);

        if (!contentType.startsWith("application/json")) {
            throw new SecurityException("unexpected_userinfo_format");
        }

        JsonNode body = mapper.readTree(response.body());
        JsonNode subject = body.path("sub");

        // Core OIDC requirement: EXACT sub binding.
        if (!subject.isTextual() ||
                !subject.textValue().equals(verifiedIdTokenSub)) {
            throw new SecurityException("userinfo_subject_mismatch");
        }

        JsonNode emailVerified = body.path("email_verified");
        boolean verified = emailVerified.isBoolean()
            && emailVerified.booleanValue();

        String displayName = body.path("name").isTextual()
            ? body.path("name").textValue() : null;

        String email = body.path("email").isTextual()
            ? body.path("email").textValue() : null;

        return new UserProfile(
            verifiedIdTokenSub, displayName, email, verified
        );
    }

    public record UserProfile(
        String subject,
        String displayName,
        String email,
        boolean emailVerified
    ) {}
}
~~~

**Intentional limitations of this example:**

1. `verifiedIdTokenSub` must originate from a **fully verified ID token** within the same login transaction. This method does **not** validate the ID token or issuer itself.
2. Only handles `application/json`. If the provider registers signed/encrypted UserInfo JWTs, use appropriate validators/cryptography instead of bolting on an ad-hoc parser branch.
3. `BodyHandlers.ofString` does not bound response size; production code needs a **response size cap**, content handling, circuit breaker, and timeout/rate controls.
4. HTTPS/trusted host is hardcoded in the example; production reads metadata from a trusted issuer and enforces SSRF/redirect defenses. The client is configured **never to follow redirects**.
5. The method does not handle token refresh, OIDC login correlation, mTLS/DPoP proofs, or caching; those belong to authorized-client/session design.
6. Email/name are **profile data**, never used directly to assign permissions or automatically link accounts across issuers.
7. Never log access tokens, response bodies, or PII payloads in audit errors.

**Prefer a maintained OIDC client library** over hand-rolling security-critical parsing/validation with an HTTP client. This snippet helps learners pinpoint **the exact `sub` check** and data boundaries.

### 13.2. Keep two keys: identity and display information

An application can store:

~~~text
principal_identity:
  issuer       = https://login.example.com
  subject      = user-742

display_profile:
  name         = Nguyen Minh Anh
  email        = minh.anh@example.net
  verified     = true
  last_synced  = 2026-11-23T00:00:00Z
~~~

When email changes, do not create a new account if `(iss, sub)` still refers to the same user. When UserInfo lacks email, never clear or set `email_verified=true` without basis; apply dedicated sync/profile rules.

## 14. Spring Security OAuth2 Login / OIDC UserInfo

In Spring Security applications, you can use **OAuth2 Login** with an OIDC Provider and matching client registration. Spring provides components such as **OidcUserService** and **OidcUser** to work with ID tokens/UserInfo.

### 14.1. Illustrative SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2Login(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());

        return http.build();
    }
}
~~~

This snippet **does not configure the OP on its own**: the app also needs client registration with accurate issuer/client ID/secret if confidential, redirect URI, scopes, and Spring OAuth2 Client dependencies. Never disable CSRF just because a BFF returns JSON; browser session cookies have their own CSRF threat model.

### 14.2. Reading OIDC principal info

~~~java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
public class ProfileController {

    @GetMapping("/profile")
    public Map<String, Object> profile(
            @AuthenticationPrincipal OidcUser oidcUser) {

        // ID token has already been verified during the OIDC login flow.
        String stableSubject = oidcUser.getIdToken().getSubject();

        // Expose only a minimal set of fields.
        return Map.of(
            "subject", stableSubject,
            "displayName", oidcUser.getFullName() == null
                ? "" : oidcUser.getFullName()
        );
    }
}
~~~

**Considerations when using Spring:**

- Spring may fetch UserInfo depending on token/scopes/registration/version-specific behavior; never assume every login calls UserInfo.
- `OidcUser` can merge claims from the ID token and UserInfo. When distinguishing claim provenance and trustworthiness is necessary, inspect `getIdToken()`/`getUserInfo()` and check library contracts.
- The OIDC framework must verify the ID token and **bind UserInfo `sub` to the ID token**; if replacing with a custom user service/mapper, never accidentally drop this check.
- Never expose `OidcUser.getIdToken().getTokenValue()`, access tokens, or refresh tokens to the browser.
- `getFullName()` is display data only; never use it as an account key or permission.

### 14.3. When customizing OidcUserService

If an app must enrich domain data from a database, the proper flow is:

~~~text
OIDC login verified
  -> verified ID token (iss, sub)
  -> UserInfo retrieved/validated if needed
  -> resolve local account by trusted (iss, sub)
  -> query local tenant membership/roles from authoritative store
  -> construct application principal/authorities under policy
~~~

**Never read `email_verified` or `preferred_username` from UserInfo to auto-grant admin roles.** Local user mapping and tenant authorization must rely on trusted data and independent lifecycles, not simple email matching.

If using a custom OIDC user service, verify APIs and behaviors for your actual Spring Security version, including token requests, UserInfo sub validation, and claim merging; never hand-code HTTP calls that bypass framework-provided OIDC validators.

## 15. Caching, changing data, and UserInfo lifecycle

Profile data can change without requiring the user to log in again—such as updating an avatar, name, email, or phone. Yet UserInfo is not a real-time stream, and **the OP does not guarantee an immediate sync mechanism for every client**.

### 15.1. Should you call UserInfo on every API request?

Usually **no**. Calling UserInfo on every request to "re-verify the user" can:

- Introduce latency and OP availability dependencies.
- Increase network overhead/rate limits.
- Spread personal data unnecessarily.
- Not raise user assurance (no new authentication event occurs).
- Not replace API authorization.

Apps can fetch profile at login, refresh per a chosen TTL, or update when users edit profiles, as needed. Use **server-side caching keyed by principal/issuer/client** and information security policies.

### 15.2. Cache keys must distinguish identity

**Wrong:**

~~~text
cacheKey = "/userinfo"
cacheKey = email
cacheKey = sub only, across all issuers
~~~

**Architecturally safer:**

~~~text
cacheKey = (trusted_issuer, verified_sub, client_or_audience_context)
cacheTTL = policy-defined duration
cacheInvalidation = profile update / logout / consent change if applicable
~~~

`client_or_audience_context` in the cache key matters because two clients may receive **different claim subsets** based on consent. Identical `sub` does not guarantee identical data visibility or identical pairwise subject contexts.

### 15.3. An email update is not proof of a new identity

If UserInfo returns a different email than before, the client should update profile attributes per policy. Never auto-merge into another local account solely because the new email matches an existing account; account linking needs dedicated authentication/ownership checks to prevent takeover.

### 15.4. Logout, revocation, and token expiry

- **BFF session logout**: destroys the application-side session; does not automatically guarantee all OP access tokens are revoked.
- **Expired access token**: UserInfo may return `401 invalid_token`; the client can refresh if grant/policy allows.
- **Revoked refresh token**: cannot obtain a new access token; requires reauthorization/reauthentication per policy.
- **Consent withdrawn**: OP may stop releasing claims or tokens per policy; client caches need matching invalidation/TTLs.
- **Email/role changed**: do not assume old JWTs auto-update. Role/tenant authorization should query the app/RS's authoritative store.

**Never use a UserInfo refresh as a mechanism to prove the user session still has valid MFA.** If fresh MFA is needed, evaluate OIDC `auth_time`, `acr`/`amr`, and step-up/reauthentication per policy.

## 16. Handling UserInfo errors vs token endpoint errors

UserInfo is a **protected resource**, so errors returned when calling UserInfo follow **OAuth 2.0 Bearer Token Usage (RFC 6750)**. Do not confuse them with `invalid_grant` or `invalid_client` returned by the token endpoint.

### 16.1. Expired or invalid access token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="userinfo", error="invalid_token"
Cache-Control: no-store
~~~

This can happen because the access token expired, was revoked, has the wrong issuer/resource, is malformed, or is rejected by the OP. The client should:

1. Verify the request went to the right **trusted UserInfo endpoint**.
2. Never log raw bearer tokens or embed tokens in error messages.
3. If authorized-client grants allow, consider **refreshing the access token at the token endpoint**, not at UserInfo.
4. Retry only within a bounded retry policy; if the grant was revoked, prompt for reauthorization/login when appropriate.
5. Never fall back to sending an ID token, refresh token, or client secret as a bearer token.

### 16.2. Access token lacks sufficient permissions

A response when a valid token lacks permission per RFC 6750 may look like:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="userinfo", error="insufficient_scope"
Cache-Control: no-store
~~~

**Never self-escalate scopes by appending them to the HTTP UserInfo request**; permissions come from authorization/grant/consent at the OP. If new claims are needed, start an authorization flow requesting permissions per rules and policy. Many OPs simply return a subset of claims instead of `insufficient_scope`, so clients **must not assume every field is always present**.

### 16.3. Error and safe response table

| Event | Reasonable handling | What never to do |
|---|---|---|
| `401 invalid_token` | Check grant/access token, refresh or re-auth if policy permits. | Substitute ID token or retry infinitely. |
| `403 insufficient_scope` | Request valid permissions via authorization flow when genuinely needed. | Bypass consent or call admin APIs with the old token. |
| TLS/hostname validation failure | Abort request, investigate configuration/issuer. | Disable certificate validation. |
| UserInfo returns HTTP 3xx redirect | Handle only per trusted endpoint policy; avoid leaking Authorization. | Automatically follow arbitrary URLs with the bearer token. |
| Malformed JSON/missing `sub` | Reject response. | Use email as a fallback subject. |
| UserInfo `sub` differs from ID token | Reject all UserInfo claims, audit subject binding failure. | Switch session user to match response. |
| `Content-Type` differs from registered format | Abort, handle per configured response profile. | Try parsing arbitrary JWTs or skip signature verification. |
| HTTP `429`/rate limit | Apply backoff/circuit breaker per policy. | Spam the endpoint or leak access token in logs. |
| HTTP `5xx`/timeout | Retry with limits while checking token lifetime/OP health. | Serve another user's data from a shared cache. |
| `email` claim absent | Show fallback or prompt for info per UX policy. | Invent a dummy email and mark it verified. |

### 16.4. Do not force re-login on every request via UserInfo

UserInfo might be unavailable during an OP outage even when the BFF session and other resource access tokens remain valid. The app needs a clear **degradation policy**: e.g., allow displaying valid cached profile info within an allowed window without granting new permissions; for sensitive actions, enforce state/reauth when policy requires.

Never treat a failure to fetch an avatar or display name as a reason to silently switch the principal to another account.

## 17. Threat model: common mistakes when implementing UserInfo

| Mistake/attack | Example | Consequence | Mitigation |
|---|---|---|---|
| **Skipping `sub` match** | ID token A yet UserInfo B. | Attaches B's email/role to A's session. | Exact `sub` match, reject entire response on mismatch. |
| **Using email as subject** | Logging in by `email` instead of `(iss,sub)`. | Account confusion/takeover on email change/reassignment. | Identity key via issuer and verified subject. |
| **Confusing ID token with access token** | Sending ID token as Bearer to UserInfo. | Token confusion, wrong audience/purpose. | OP/RS check token type and audience; client uses access token. |
| **Wrong OP/issuer** | Token/URL from OP A in OP B session. | Cross-provider user mix-up. | Discovery/issuer binding, verified ID token, right OP's UserInfo URI. |
| **Wrong-principal token store** | Shared cache key across two sessions. | User A reads B's UserInfo. | Authorized-client state per grant/session; `sub` check. |
| **Bearer token in query** | `/userinfo?access_token=...`. | Token leak via logs/referrer/proxies. | `Authorization: Bearer` over HTTPS. |
| **Unverified signed response** | Parser reads any UserInfo JWT. | Attacker forges claims. | Verify JWS with registered keys/alg/profile. |
| **Confusing JSON and JWT** | `application/jwt` response parsed as JSON. | Skipped validation or login failures. | Registered response mode/Content-Type. |
| **Trusting arbitrary `jku`/`x5u`** | JWT header points to attacker public key. | Key confusion/JWT forgery. | Use trusted issuer keys only, algorithm allowlist. |
| **UserInfo as authorization engine** | `email_verified=true` auto-grants admin. | Tenant/resource privilege escalation. | UserInfo for profile; role/membership from authoritative policy. |
| **Over-scoping** | Client asks `phone address` just to show an avatar. | Unnecessary PII collection. | Data minimization and consent. |
| **Assuming every claim exists** | App crashes when `email` is absent. | Login/UX failures and unsafe fallbacks. | Nullable parsing, type validation, fallbacks. |
| **Profile data XSS** | Rendering `name` as raw HTML. | XSS in user session. | Output encoding, CSP, URL validation. |
| **Profile image/URL SSRF** | Backend blindly fetches arbitrary `picture` URLs. | Access to internal resources. | Safe URL proxy/allowlist, network egress policy. |
| **Shared profile cache** | CDN caches `/userinfo` without user/token key. | PII leak across users/clients. | No public cache, user/client-scoped cache. |
| **HTTP client follows redirects with Bearer** | 302 to attacker origin. | Access token disclosure. | Trusted endpoint, no cross-origin auth forwarding. |
| **Treating `email_verified` as MFA** | Allowing wire transfer because email is verified. | Step-up authentication bypass. | Check `auth_time`/`acr`/`amr` and fresh auth policy. |
| **Confusing profile and permissions** | UserInfo carries unverified custom `role=admin`. | Privilege escalation. | Trusted issuer/claim policy and independent authorization. |
| **Logging UserInfo responses** | Debug HTTP client logs email, phone. | PII leak and identity correlation. | Field-level allowlist/redaction, retention/RBAC. |
| **Unbounded response size** | Compromised OP/proxy returns huge JSON. | Memory exhaustion or DoS. | Size cap, timeouts, parser constraints, rate limits. |

### 17.1. A stolen bearer token does not prove user presence

If an attacker holds an unexpired access token valid for UserInfo, the attacker can attempt to read corresponding claims at the OP. Returning the right `sub` **does not prove the user just logged in before the attacker's request**; it only indicates which subject the OP bound to that token.

Protect tokens with:

- Reasonable access-token TTLs, minimal scopes, and narrow audiences.
- HTTPS, protected authorized-client stores, avoiding unnecessary long-lived tokens in browser `localStorage`.
- BFF with server-side tokens where suitable, `Secure`/`HttpOnly`/`SameSite` cookies, and CSRF/XSS defenses.
- Sender-constrained tokens such as **DPoP/mTLS** when OP/client support the right profile; the UserInfo endpoint must validate proof if present.
- Revocation/state checks and anomaly detection when tokens leak.

**A validly signed token can still be replayed if it is a bearer token and gets stolen.** Signatures do not prove the current sender owns the original device.

### 17.2. OIDC Clients must not trust every URL inside profile claims

`picture`, `website`, and `profile` are returned profile data, **not trusted endpoints to receive bearer tokens**. Never send the UserInfo access token to a `picture` URL to "fetch the avatar". If the backend fetches images, use a dedicated proxy with SSRF defenses, size/file-type limits, and no Authorization headers.

### 17.3. Claims do not confer permanent permissions

Custom claims like `groups` or `roles` if returned by an OP in UserInfo can be stale, incomplete, or purely informational. If an app uses them for authorization, there must be a **signed/verified claim contract, exact issuer, update/revocation mechanism, tenant mapping, and current data checks**. Never assign permissions by email/username or arbitrary JSON groups.

## 18. Advanced: Aggregated and Distributed Claims

OIDC Core defines **Aggregated Claims** and **Distributed Claims** mechanisms in supporting profiles, allowing claims to come from another source instead of sitting directly inside the UserInfo Response.

### 18.1. Example Aggregated Claims structure

Illustrative response:

~~~json
{
  "sub": "user-742",
  "name": "Nguyen Minh Anh",
  "_claim_names": {
    "email": "src1"
  },
  "_claim_sources": {
    "src1": {
      "JWT": "SIGNED_AGGREGATED_CLAIMS_EXAMPLE"
    }
  }
}
~~~

`_claim_names` maps claim names to a source; `_claim_sources` supplies source metadata. This is **not a direct `email` string**. Clients should process this only if they support the profile and implement validation for the source/JWT response.

### 18.2. Distributed Claims and SSRF/token leakage risks

With distributed claims, a source may specify an endpoint for the client to query. If a client blindly takes URLs and sends credentials from a UserInfo response or browser to **arbitrary hostnames**:

- It risks **SSRF** against internal networks, metadata services, or private resources.
- It can leak the access token meant for the claim source.
- It can mix claims from untrusted issuers/sources.
- It can accept another person's `sub` or attributes.

Enforce a **source trust policy**, TLS, URL allowlists/egress restrictions, scope/consent, and response/binding validation per specification. **Never automatically follow arbitrary `endpoint` fields or forward the UserInfo bearer token to third-party URLs.**

### 18.3. When are they needed?

Most CRUD apps using OIDC login need only `sub` and a few profile claims; they do not need aggregated/distributed claims. Implement them only when the OP/profile genuinely requires them and a vetted library/threat model supports them.

**Added complexity does not equal stronger authentication.** What remains paramount is a verified ID token, subject binding, and separate authorization.

## 19. Real-world scenario: multi-tenant SaaS application

An order-management app `shop-web` has user `user-742`. The user authenticated at the OP and uses the app in tenant Beta.

~~~text
OP issuer:
  https://login.example.com

OIDC Client:
  shop-web

Verified ID token:
  iss = https://login.example.com
  aud = shop-web
  sub = user-742

UserInfo endpoint:
  https://login.example.com/oidc/userinfo

UserInfo Response:
  sub = user-742
  name = Minh Anh
  email = minh.anh@example.net
  email_verified = true

Local application authorization:
  tenant-beta: orders.viewer
  tenant-anpha: no membership

Orders API access token:
  aud = orders-api
  scope = orders:read
~~~

### 19.1. Viewing the profile page

The client may display name/email after validating the ID token and matching UserInfo `sub`. If email changes while `(iss,sub)` stays constant, it remains the same OIDC identity by contract; the profile may be re-synced.

### 19.2. Accessing Beta orders

The Orders Resource Server checks the access token, tenant Beta membership, scope, and record permissions. UserInfo is **not where read access to orders is granted**.

### 19.3. Changing the tenant in the URL

If the browser changes `/tenants/beta/orders` to `/tenants/anpha/orders`, UserInfo `email_verified=true` or `sub=user-742` **does not allow access to tenant Anpha**. The API must deny if policy grants no membership.

### 19.4. Logging in via another OP with the same email

If issuer B returns `sub=user-999` with the same email `minh.anh@example.net`, the app must not auto-merge both OIDC identities into one account. A **dedicated account-linking flow** with ownership verification and auditing is required.

### 19.5. OP changes email release policy

If UserInfo returns only `sub` and `name` today, the app must not fail open by grabbing an email from another session or forcing `email_verified=true`. Depending on UX, it can display a profile without email and prompt the user to provide/verify one per app rules.

## 20. OIDC UserInfo test matrix

Tests must cover the **OIDC Client**, **UserInfo Resource Server**, and **authorization backend**. Each test should use dedicated test data, fresh profile-compliant tokens, and **never reuse sessions/tokens from other cases** to skew results.

### 20.1. Client validation tests

| Scenario | Expected outcome |
|---|---|
| Valid ID token, matching UserInfo JSON `sub` | Client may consume permitted claims. |
| UserInfo missing `sub` | Reject response, do not substitute email. |
| UserInfo `sub` differs from ID token `sub` | Reject **all** UserInfo claims. |
| `sub` differs only by case | Reject because match is not exact. |
| `sub` has differing leading/trailing whitespace | Reject, do not auto-normalize. |
| ID token signature/issuer/audience unverified | Do not use UserInfo as fallback proof of login. |
| ID token from OP A, UserInfo from OP B | Reject mix-up and never send token to wrong OP. |
| Token belongs to user B in user A's session | `sub` match catches and blocks attaching wrong claims. |
| UserInfo email changes, `sub` stays same | Preserve identity key, update profile per policy. |
| Same email yet different `(iss,sub)` | Do not auto-link accounts. |
| `email_verified` missing | Do not default to `true`. |
| `email_verified` is string `"true"` instead of boolean | Handle schema type mismatch, do not treat as true. |
| `name` or `picture` contains malicious HTML/URL payload | Output encoding/URL policy blocks XSS/SSRF. |
| Oversized JSON/excessive nesting depth | Enforce size/parser limits without resource exhaustion. |
| Response Content-Type differs from registered JSON mode | Reject or process per configured JWT mode. |
| Signed UserInfo JWT bad signature | Reject. |
| Signed JWT `iss`/`aud` mismatch | Reject. |
| Signed JWT has `alg=none` outside allowlist | Reject. |
| Encrypted JWT decrypts yet inner signature invalid when required | Reject. |
| Signed UserInfo JWT valid signature yet `sub` differs from ID token | Still reject UserInfo claims. |
| UserInfo endpoint returns 302 to attacker origin | Do not forward bearer token to new host. |

### 20.2. UserInfo endpoint security tests

| Scenario | Expected outcome |
|---|---|
| Missing access token | `401`/Bearer challenge per policy. |
| Random/invalid access token | `invalid_token`, return no claims. |
| Expired/revoked access token | Reject per state/expiry policy. |
| ID token sent as bearer | Reject wrong token purpose/audience. |
| Refresh token sent as bearer | Reject. |
| Access token intended for `orders-api` | Reject at UserInfo if disallowed by OP resource policy. |
| Valid UserInfo AT lacking needed consent/scope | Return permitted subset only or policy error. |
| User A access token + `?sub=user-B` | Never return B's profile. |
| User A access token + `X-User-Id=user-B` | Never switch subject. |
| Client B bearer token with cache shared with client A | Never leak claims across clients. |
| Out-of-scope claim, e.g., phone with only `openid` | Do not disclose unauthorized data. |
| Signed response registered for client A used at client B | Reject wrong audience/client. |
| Sender-bound token missing DPoP/mTLS proof when required | Reject. |
| CORS request from disallowed origin | Do not expose browser access outside policy; CORS never replaces bearer auth. |
| Valid UserInfo GET and POST | OP handles both methods per OIDC profile. |
| Requests exceed rate limit | Throttle per policy without leaking tokens in logs. |

### 20.3. Authorization/API tests

| Scenario | Expected outcome |
|---|---|
| UserInfo returns `email_verified=true` yet user lacks admin role | Do not grant admin role. |
| UserInfo matches `sub` yet user not in tenant Anpha | Orders API denies access to Anpha. |
| Scope `openid profile email`, missing `orders:read` | Do not allow calling Orders API via UserInfo alone. |
| UserInfo `name` contains text "administrator" | Do not grant permissions from text. |
| UserInfo fetch succeeds yet Orders access token expired | Orders API validates its token independently and rejects when expired. |
| OP session active yet BFF session logged out | BFF rejects old cookie and does not use cached profile to grant access. |
| User removed from tenant after login | RS checks current policy/state, never trusting cached UserInfo as live permission. |

### 20.4. Subject binding test pseudocode

~~~text
test "userinfo subject must exactly match verified ID token":
    verifiedIdToken = makeVerifiedIdToken(
        issuer = trustedIssuer,
        audience = registeredClientId,
        sub = "user-742"
    )

    goodResponse = fetchUserInfoWithMatchingAccessToken()
    assert goodResponse.sub == "user-742"
    assert client.acceptsUserInfo(goodResponse, verifiedIdToken)

    wrongResponse = {sub:"user-999", email:"admin@example.net"}
    assert client.rejectsEntireUserInfo(wrongResponse, verifiedIdToken)

    missingSubject = {email:"minh.anh@example.net"}
    assert client.rejectsEntireUserInfo(missingSubject, verifiedIdToken)

    caseChanged = {sub:"User-742"}
    assert client.rejectsEntireUserInfo(caseChanged, verifiedIdToken)

test "userinfo cannot authorize another tenant":
    idToken.sub = "user-742"
    userinfo.sub = "user-742"
    localMembership = {"tenant-beta":"viewer"}
    token.scope = "orders:read"

    assert GET("/tenants/tenant-anpha/orders/99") is denied
~~~

This is pseudocode. Real integration tests must use valid token/JWS signatures and endpoint responses against a test issuer, asserting HTTP statuses/headers rather than mocking a parser function that skips verification steps.

## 21. Practice exercises and scenario questions

### 21.1. Exercise 1 — Matching UserInfo with the ID token

OIDC Client `shop-web` verified ID token:

~~~json
{
  "iss": "https://login.example.com",
  "aud": "shop-web",
  "sub": "user-742",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

The client sequentially receives UserInfo Responses:

~~~json
{"sub":"user-742","name":"Minh Anh","email":"minh.anh@example.net"}
~~~

~~~json
{"sub":"User-742","name":"Minh Anh"}
~~~

~~~json
{"name":"Minh Anh","email":"minh.anh@example.net"}
~~~

**Question:** Which response may be used assuming endpoint, token, and other response validations pass?

**Answer:** Only the first response has an exact `sub` match. The second differs in case; the third lacks `sub`. **Never use email, name, or arbitrary normalization to substitute for subject binding.**

### 21.2. Exercise 2 — Does `email_verified` make a user an admin?

A UserInfo Response for a user:

~~~json
{
  "sub": "user-742",
  "email": "minh.anh@company.example",
  "email_verified": true
}
~~~

The app sees domain `company.example` and grants `TENANT_ADMIN`.

**Answer:** This is an authorization flaw. `email_verified` reflects email verification per the OP; it **does not prove the user is a tenant admin, is not MFA, and is not an authorization grant**. Permissions must be checked against the tenant/resource's authoritative source.

### 21.3. Exercise 3 — Picking the right token

~~~text
Token A: ID token JWT, aud=shop-web, sub=user-742
Token B: Access token issued for UserInfo, possibly opaque
Token C: Refresh token stored in backend authorized-client store
~~~

**Questions and answers:**

1. **Which token goes to UserInfo?** Token B, if valid for UserInfo per OP policy.
2. **Which token requests a new access token?** Token C at the **token endpoint** when the grant permits.
3. **Which token does the client use to verify authentication?** ID token A, after validating per OIDC.
4. **Can token B be sent to Orders API?** Not automatically; an access token with Orders API's audience/scope is needed.
5. **Can the UserInfo response replace the ID token?** No; UserInfo supplements profile claims and requires subject binding to the ID token.

### 21.4. Exercise 4 — Matching `sub` but wrong response format

The client registered to require **signed UserInfo JWT**. The OP returns unsigned `application/json`, though `sub` matches.

**Answer:** Never downgrade to unsigned JSON when the security contract requires signed responses. Enforce response mode, signature/issuer/audience, and `sub` binding. If the provider changed configuration, evaluate and update registration through proper governance rather than skipping validation to let login succeed.

### 21.5. Exercise 5 — Cache shared between two users

~~~text
Session A:
  verified ID token sub=user-101
  authorized-client reference A

Session B:
  verified ID token sub=user-202
  authorized-client reference B

Bug:
  cacheKey = "shop-web"
  session A receives user-202's UserInfo from cache.
~~~

**Answer:** The client must reject UserInfo because `sub` differs. Fix the token/cache repository to partition by issuer, subject, client, and consent context; do not merely overwrite the display name while keeping user B's email/claims. Add concurrency tests across login sessions.

### 21.6. Exercise 6 — Same user, wrong tenant

~~~text
ID token:
  sub=user-742
  aud=shop-web

UserInfo:
  sub=user-742
  email_verified=true

Local permissions:
  tenant-beta  = viewer
  tenant-anpha = no membership
~~~

**Question:** Does valid UserInfo allow accessing `/tenants/tenant-anpha/orders/99`?

**Answer:** No. Orders API must check an Orders-intended access token, scope, and membership/ownership/ACL in tenant Anpha. UserInfo does not replace Resource Server authorization.

### 21.7. Exercise 7 — Designing a BFF using OIDC

An app only needs to show name, avatar, and email. Draft a design answering:

1. Which minimal scopes should be requested, assuming OP support?
2. From what source may the UserInfo URL be retrieved, and how should issuer/HTTPS be verified?
3. When does the client validate the ID token, and when does it compare UserInfo `sub`?
4. What key/TTL and invalidation should the profile cache use?
5. Should the backend fetch the `picture` URL, and what SSRF risks exist?
6. If the OP omits email, how do UI and account data handle it?
7. When tokens expire while the BFF session remains active, how does the app respond?
8. What negative tests prove user B's token cannot attach to session A?

**Hint:** Consider `openid profile email` when needed; Authorization Code + PKCE, trusted issuer metadata, OIDC ID token verification, exact subject binding, privacy-aware caching, missing-claim handling, grant-based token refresh, and independent API authorization.

## 22. Secure UserInfo implementation checklist

- [ ] Recognize UserInfo as an **OAuth 2.0 Protected Resource**, not a token endpoint or standalone user authentication source.
- [ ] OIDC Client uses a valid authentication flow (typically Authorization Code + PKCE), `state`/issuer binding, and ID token validation.
- [ ] Clearly separate **ID token**, UserInfo access token, refresh token, and browser/BFF session.
- [ ] Never send ID tokens, refresh tokens, client assertions, or client secrets as bearer tokens to UserInfo.
- [ ] Obtain `userinfo_endpoint` from **trusted issuer** metadata, validate TLS/hostname, and prevent SSRF/redirect token leakage.
- [ ] Do not assume every OP's path by appending `/userinfo`.
- [ ] Send access token via **`Authorization: Bearer` over HTTPS**, never in query strings.
- [ ] OP UserInfo supports GET/POST per OIDC and validates access tokens per profile/issuer/resource/scopes.
- [ ] OP always binds profile lookup to the **verified token/grant subject**, never to caller-supplied `?sub=...`.
- [ ] UserInfo response contains `sub`, and the Client **matches it exactly** against `sub` in the verified ID token.
- [ ] If `sub` is missing or differs, the client **rejects all UserInfo claims**.
- [ ] Never normalize `sub` or substitute email, preferred_username, or phone.
- [ ] Identity key uses trusted issuer and verified subject; cross-issuer account linking uses a separate flow.
- [ ] Never assume `name`, `email`, `picture`, `phone_number`, or `email_verified` are always present.
- [ ] Validate claim types; missing `email_verified` must never default to `true`.
- [ ] Request minimal scopes/claims only; `openid` does not grant permission to read all personal data.
- [ ] Maintain policies for consent, revocation, retention, and data minimization.
- [ ] For signed/encrypted UserInfo JWTs, verify response mode, signature, issuer, audience, algorithms/keys, and decrypt per profile.
- [ ] Never downgrade from signed UserInfo responses to unsigned JSON when the contract requires signing.
- [ ] Never treat UserInfo `email_verified` or custom groups/roles as admin permissions without a trusted authorization contract.
- [ ] Business Resource Servers still check `iss`, `aud`, `exp`, `scope`, token purpose, and tenant/object-level policies independently.
- [ ] For browser/BFF, protect sessions with proper cookies, CSRF/XSS defenses, and server-side token storage.
- [ ] UserInfo client enforces timeouts, response size caps, no untrusted redirects with bearer tokens, and bounded retries.
- [ ] Cache claims keyed by issuer, subject, client/claims context, with suitable TTL and invalidation.
- [ ] Never log raw access tokens, ID tokens, UserInfo PII, Authorization headers, or JWT responses in telemetry.
- [ ] If using aggregated/distributed claims, verify sources and prevent SSRF/credential forwarding.
- [ ] Include tests for missing `sub`, wrong `sub`, issuer confusion, wrong token, missing claims, invalid JWTs, cache mix-up, and tenant authorization.
- [ ] When proof of subject/trust is insufficient, **fail closed** and never replace the authenticated principal with UserInfo data.

**Remember:** The **UserInfo endpoint** is an **OAuth 2.0 Protected Resource** in OIDC where the Client presents a valid access token to retrieve End-User claims. **The ID token verifies authentication at the OIDC Client; UserInfo supplies supplementary profile claims; business Resource Servers enforce permissions on individual resources.** The mandatory check is that **UserInfo `sub` must match ID token `sub` exactly**. Never use email/profile info as proof of authorization, never send bearer tokens to untrusted URLs, and never skip authorization checks just because UserInfo returned `200 OK`.

## 23. Standards and references

- **OpenID Connect Core 1.0:** `3.1` Authorization Code Flow, `5.1` Standard Claims, `5.3` UserInfo Endpoint (request, response, subject binding), `5.4` scope/claims mapping, `5.5` claims request parameter, and `5.6` Aggregated/Distributed Claims.
- **OpenID Connect Discovery 1.0:** `issuer`, `userinfo_endpoint`, `jwks_uri`, `scopes_supported`, and claims/endpoint metadata.
- **OpenID Connect Dynamic Client Registration 1.0:** `userinfo_signed_response_alg`, `userinfo_encrypted_response_alg`, and `userinfo_encrypted_response_enc`.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, authorization code, access/refresh tokens, grants, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer Authorization header, `invalid_token`, `insufficient_scope`, and bearer token handling.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** binding authorization code and code verifier/challenge.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `iat`.
- **RFC 8725 — JSON Web Token Best Current Practices:** preventing algorithm/key confusion, issuer/audience validation, and token substitution.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access JWT and Resource Server validation, distinct from OIDC ID token/JWT UserInfo.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque access tokens and `active` metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants at the Authorization Server.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience targeting, restricting where tokens may be used.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth authorization flows and stolen/replayed tokens.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer binding and mix-up defense.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS and certificate-bound access tokens.
- **OWASP OAuth 2.0 Cheat Sheet / Session Management Cheat Sheet:** protecting logins, browser sessions, CSRF/XSS, and token storage.
- **OWASP API Security Top 10:** Broken Object Level Authorization and authorization independent of profile claims.
- **Spring Security Reference — OAuth2 Login/OpenID Connect:** `OidcUserService`, `OidcUser`, client registration, and authority mapping.
