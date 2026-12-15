# OpenID scope — The `openid` scope in OpenID Connect

## 1. The `openid` scope marks the boundary between OAuth 2.0 and OpenID Connect

In the **OpenID Connect** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`, the **OpenID scope** lesson explains a small detail in a request that drastically changes its protocol meaning: when a client requests `scope=openid` and the OpenID Provider (OP) processes that request under OpenID Connect (OIDC), the client is requesting **end-user identity authentication**, not merely requesting API access permissions as in plain OAuth 2.0.

For example, the `sales-dashboard` application needs two distinct outcomes:

- **Know who logged in:** verify that OP `https://auth.example.test` authenticated Alice for the right client, and from there create an application session. OIDC provides an **ID token**, containing `iss`, `sub`, `aud`, and required authentication claims.
- **Know which orders may be read:** use an **access token** scoped with `orders.read`, intended for `orders-api`, and then the resource server verifies the token and business permissions for each order.

The two goals are related yet **must not be merged into one**. `openid` does not mean Alice has permission to read every API, and `orders.read` does not replace OIDC user authentication requirements.

> **Principle:** `openid` is the **mandatory scope in an OIDC Authentication Request** to indicate an OIDC request. The scopes `profile`, `email`, `address`, and `phone` request additional *claim groups* about the end-user; they **do not turn an access token into an ID token** and are not arbitrary access permissions for resource APIs. APIs must still verify access tokens, audience, scope, and authorization separately.

In this lesson, all `example.test` domains, identifiers, and tokens are for illustration only, not real endpoints or credentials.

### Learning objectives

After this lesson, you will:

1. Understand precisely when an authorization request becomes an **OIDC request** via `openid`.
2. Distinguish **standard OIDC scopes**, OAuth API scopes, ID token claims, UserInfo responses, and consent.
3. Explain why requesting `email` does not guarantee receiving `email`, and `offline_access` does not guarantee a refresh token.
4. Construct an Authorization Code + PKCE request with `openid`, receive and verify the ID token for issuer/client/nonce/time, and use UserInfo properly.
5. Design user identification using **`iss` + `sub`**, avoiding email as an immutable identity key and avoiding pairwise subject pitfalls.
6. Apply Java/Spring Security OAuth2 Login, claim mapping, API access token separation, and testing for invalid scope/token/issuer cases.

## 2. Four roles and three easily confused concepts

OIDC extends OAuth 2.0 without discarding its roles:

| Role | In `sales-dashboard` login | Responsibility |
| --- | --- | --- |
| **End-user / Resource Owner** | Alice | Authenticates at the OP and grants consent when applicable |
| **Relying Party (RP) / OAuth Client** | `sales-dashboard` | Initiates the OIDC request, validates the ID token, creates a session, requests an AT if needed |
| **OpenID Provider (OP) / Authorization Server** | `https://auth.example.test` | Authenticates Alice, evaluates scope/claims/policy, issues ID token and AT per the flow |
| **Resource Server (RS)** | `orders-api` | Receives an AT with matching audience, checks issuer, signature/introspection, scope, and ACL |

An **OpenID Provider** is an AS with OIDC capabilities. A **Relying Party** is the client consuming the authentication result; not every OAuth client is an RP if it only uses OAuth API authorization.

### 2.1. Distinguishing scope, claim, and token

| Concept | Example | Function | Must not be inferred |
| --- | --- | --- | --- |
| **Request scope** | `openid profile email orders.read` | Client requests OIDC, user claims, and API permissions | That the AS granted every requested permission |
| **Standard OIDC scope** | `openid` | Enables an OIDC Authentication Request | Permission to call every API |
| **OIDC claims-request scope** | `profile`, `email` | Requests release of end-user claim groups | That all claims will always be present |
| **API scope** | `orders.read` | Requests operation permissions defined by AS/RS | That the user can read every object |
| **Claim** | `sub`, `email`, `email_verified` | Data/attributes in an ID token or UserInfo per contract | That a claim is an OAuth scope |
| **ID token** | JWT with `iss`, `sub`, `aud` | Authenticates end-user for the RP | That it is an OAuth AT for an RS |
| **Access token (AT)** | JWT or opaque | Credential to access UserInfo/RS per grant/audience | That it is inherently an ID token |
| **Refresh token (RT)** | Opaque handle per AS | Requests a new AT at the token endpoint | That it is issued solely because `openid` was requested |

### 2.2. Boundary diagram

~~~mermaid
flowchart LR
    U["Alice / End-user"] -->|"Login and consent if needed"| OP["OpenID Provider / AS"]
    RP["sales-dashboard / RP"] -->|"OIDC Authorization Request: openid + scopes"| OP
    OP -->|"ID token: authenticates Alice for RP"| RP
    OP -->|"AT: per grant and resource policy"| RP
    RP -->|"ID token validation → local login session"| SESSION["RP Session"]
    RP -->|"AT aud=orders-api; scope=orders.read"| RS["orders-api / RS"]
    RS -->|"Object / tenant authorization"| DATA["Orders Alice is allowed to see"]
    RP -.->|"AT intended for UserInfo if valid"| UI["OP UserInfo Endpoint"]
~~~

ID token and AT may be issued in the same **Authorization Code Flow** once the request includes `openid`, yet **their verification audiences and purposes differ**. The RP must not send the ID token to an API, and an API must not treat an AT as proof of RP login without appropriate validation/context.

## 3. The `openid` condition in an Authentication Request

OIDC Core defines an **OpenID Connect Authentication Request** as an OAuth 2.0 Authorization Request whose scope **contains the value `openid`**. This value is matched as an exact scope token in the list, not as a substring:

~~~text
scope=openid                  → OIDC request
scope=openid profile          → OIDC request + profile claims
scope=openid email            → OIDC request + email claims
scope=openid orders.read      → OIDC request + API permission per policy
scope=profile email           → Missing openid; must not automatically be treated as OIDC login
scope=orders.read             → Only OAuth authorization request, not OIDC
scope=myopenid                → Does not contain the intact "openid" scope
scope=OpenID                  → Not the "openid" scope (case-sensitive)
~~~

OAuth 2.0 `scope` is a **space-delimited list of scope-tokens**, following RFC 6749 syntax. In URL queries/forms, spaces are usually encoded as `%20` (or `+` in form encoding). Never check `scopeString.contains("openid")`: `myopenid` would false-match. Parse into tokens, compare exactly, and enforce character/case sensitivity.

### 3.1. `openid` is an authentication request marker, not a privilege level

Do not write logic like:

~~~text
if accessToken.scope contains "openid":
    allow /orders/admin
~~~

`openid` does not equal `admin`, `user.read`, `orders.read`, or any automatic role. A validly logged-in user might have permission to perform zero order operations. The resource server must rely on the AT and **API scopes/domain authorization**, not merely seeing that the user logged in via OIDC.

### 3.2. Without `openid`, do not expect an ID token

A plain OAuth 2.0 request:

~~~http
GET /authorize?response_type=code&client_id=sales-dashboard&scope=orders.read&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&state=<random-state> HTTP/1.1
Host: auth.example.test
~~~

Under OIDC, a request without the `openid` scope is not an OIDC Authentication Request. The AS may process it as a plain OAuth 2.0 request if supported and the client is eligible. **The RP must not assume `id_token` will be returned** just because the AS is also an OpenID Provider.

If a system wants to log a user in, it must send `openid` and perform OIDC validation, rather than "inferring login" just because the OAuth token endpoint returned an AT.

### 3.3. OIDC authentication does not replace authentication policy

`openid` does not mean the user had to enter a password on that request: the OP may reuse a valid **SSO session**. If the business flow needs recent authentication or a specific assurance level, the RP must send and verify parameters/claims such as `max_age`, `auth_time`, `prompt=login`, `acr_values`, or `claims` per OIDC/OP policy. This is the **authentication freshness/assurance** layer, independent of the `openid` scope.

## 4. Standard OIDC scopes beyond `openid`

OIDC Core defines scopes requesting **Standard Claims** groups for the end-user:

| Scope | Claims typically requested | Accurate interpretation |
| --- | --- | --- |
| **`openid`** | Enables OIDC; ID token carries mandatory authentication claims | Does not mean requesting name/email/phone |
| **`profile`** | `name`, `family_name`, `given_name`, `middle_name`, `nickname`, `preferred_username`, `profile`, `picture`, `website`, `gender`, `birthdate`, `zoneinfo`, `locale`, `updated_at` | Requests profile details, no guarantee all fields are present |
| **`email`** | `email`, `email_verified` | Requests email and verification status per OP; not permission to send email or permanent proof of ownership |
| **`address`** | `address` | Requests structured address per OIDC Standard Claims |
| **`phone`** | `phone_number`, `phone_number_verified` | Requests phone number and verification status per OP |
| **`offline_access`** | Requests ability to access when the end-user is no longer present (typically related to RT) | **Does not guarantee RT issuance**, subject to consent/response type/policy |

**These are requests to release claims, not commands forcing the OP to supply every claim.** Depending on actual data, configuration, consent, data minimization, privacy policies, and flow type, some claims may be absent or omitted from the **ID token**, and available only at **UserInfo**.

### 4.1. `openid profile` does not guarantee a display name

An RP requests:

~~~text
scope=openid profile
~~~

Yet Alice has not provided a name, or OP policy withholds it. The RP must not fail authentication solely because `name` is empty if that claim is not required by the profile/contract. If the app needs a mandatory display name, design a UX prompt to enter it or establish a claims contract/OP policy, **rather than treating scope as a data guarantee**.

### 4.2. `openid email` does not replace account ownership verification

`email` and `email_verified` are two distinct claims. Example:

~~~json
{
  "sub": "user-742",
  "email": "alice@example.test",
  "email_verified": false
}
~~~

An application must not assume an email is verified merely because the `email` field appears. Even with `email_verified=true`, emails can change or be reassigned over time; it **must not** be an immutable identity key or the sole criterion for linking two sensitive accounts from different issuers.

### 4.3. `address` is a structured claim

The OIDC Standard Claim `address` can be a JSON object:

~~~json
{
  "address": {
    "formatted": "123 Example Street, Sample City",
    "street_address": "123 Example Street",
    "locality": "Sample City",
    "region": "Sample Region",
    "postal_code": "00000",
    "country": "Exampleland"
  }
}
~~~

This is an illustrative structure only. Never use the `address` scope as permission to access addresses of **all users** in a directory or CRM system. It only requests releasing the end-user's attribute in OIDC and is subject to OP consent/policy evaluation.

### 4.4. `phone` is not permission to send SMS

`phone_number` and `phone_number_verified` provide information and verification status known to the OP. If the RP wants to send SMS messages, execute financial transactions, or use the phone number as MFA proof, **separate policies and consent** are required, not implied by `openid phone`.

### 4.5. `offline_access` differs from the refresh-token grant

`offline_access` is a scope **requesting access while the user is not present**; an RT is a **credential** the OP/AS may issue to realize that access. A client requesting `offline_access` must not assume:

- The OP will issue an RT for every grant/client type.
- The RT lives forever or needs no rotation/sender constraint.
- The RP can widen scopes via `grant_type=refresh_token`.
- Logging out at the RP automatically revokes the RT at the AS or all issued ATs.

Consent and response type requirements for `offline_access` are covered separately in the token lifecycle section.

## 5. ID token: the authentication result for the Relying Party

An OIDC request using Authorization Code Flow with `openid` typically results in the token endpoint returning an **ID token** to the RP when the authorization grant succeeds. The ID token is a JWT describing the **authentication event/subject** in the context of the OP and client.

Illustrative payload example:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-742",
  "aud": "sales-dashboard",
  "exp": 1893456000,
  "iat": 1893455700,
  "auth_time": 1893455600,
  "nonce": "example-nonce-for-current-authentication-transaction"
}
~~~

`exp` and `iat` in the example are illustrative UNIX timestamps, not a currently valid token. Real timestamps must be generated by the OP and verified against a trusted clock.

### 5.1. Core claims

| Claim | Meaning | RP verification |
| --- | --- | --- |
| `iss` | OP/issuer that issued the ID token | Must equal the configured **expected issuer** |
| `sub` | User subject identifier per the OP | Must be present; used with issuer as the long-term identifier |
| `aud` | Which OAuth/OIDC client the ID token is intended for | Must contain the **RP's client_id** |
| `exp` | Expiration time | Reject expired ID tokens beyond allowed skew |
| `iat` | Issuance time | Validate syntax/time policy conditions |
| `auth_time` | Time the end-user authenticated | Check when `max_age` or policy/claims require it |
| `nonce` | Value binding the authentication request | Match exactly when sent/required |
| `azp` | Authorized Party, when context/profile requires | Verify per OIDC rules, especially with multiple audiences |
| `acr`/`amr` | Authentication class/methods reported by OP | Trust only per assurance contract and policy |

The RP must verify **signature, issuer, audience, expiry, and relevant OIDC conditions**; never just Base64-decode the JWT payload and read `sub`. In OIDC cases with multiple `aud` values, the RP must also apply `azp` verification rules per the specification. Never accept a token signed by another issuer simply because `aud` contains your client ID.

### 5.2. An ID token is not an OAuth access token

Suppose the AS issues:

~~~text
ID token:
  iss=https://auth.example.test
  aud=sales-dashboard
  sub=user-742

Access token:
  iss=https://auth.example.test
  aud=orders-api
  scope=orders.read
~~~

The RP uses the ID token to authenticate Alice and create a local session. The RP uses the AT **intended for orders-api** to access orders. `orders-api` must not accept the ID token `aud=sales-dashboard` even though it shares the same issuer, `sub`, and valid signature. That is **token type/audience confusion** if the RS ignores the token's purpose.

### 5.3. `openid` does not automatically fill the ID token with full profile data

Even with `scope=openid profile email`, the ID token may contain only essential authentication claims. Supported profile/email claims might live at the **UserInfo Endpoint**, depending on the flow and OP. Clients must understand **claim sources** per contract rather than coding "no `email` in ID token = OIDC login failed".

## 6. Authorization Code + PKCE with `openid`: the full path

For web backends/BFFs, SPAs, and native apps with interactive browsers, **Authorization Code + PKCE** is the modern baseline choice. The RP requests `openid` in the authorization request, **receives an authorization code**, exchanges it at the token endpoint, and verifies the ID token before confirming login.

### 6.1. Basic OIDC flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Browser
    participant RP as sales-dashboard / RP
    participant OP as OpenID Provider / AS
    participant UI as UserInfo Endpoint
    participant API as orders-api
    RP->>RP: Generate state + PKCE S256, nonce if used
    RP-->>U: Redirect /authorize with scope=openid profile email
    U->>OP: OIDC authorization request
    OP->>U: Login/MFA and consent if needed
    U-->>OP: Authenticate + decision
    OP-->>U: Redirect back to RP with code + state
    U->>RP: Callback code + state
    RP->>RP: Verify state, issuer/transaction, PKCE verifier
    RP->>OP: POST /token: code + code_verifier + client authentication if needed
    OP-->>RP: id_token + access_token (+ RT per policy)
    RP->>RP: Verify ID token iss, aud, exp, nonce, time
    opt Need profile and have valid UserInfo token
        RP->>UI: GET /userinfo Authorization: Bearer AT
        UI-->>RP: sub + releasable claims
        RP->>RP: UserInfo.sub must match ID token.sub
    end
    RP->>RP: Create local authenticated session
    opt Have dedicated AT for orders-api
        RP->>API: Authorization: Bearer AT aud=orders-api
        API->>API: Verify AT + scope + ACL
    end
~~~

**Do not equate all access tokens in the diagram.** The AT serving the OP's **UserInfo Endpoint** and the AT intended for **`orders-api`** can be distinct tokens depending on the AS, audience, and resource-indicator profile. Send each token only to resources permitted by the issuer/policy. A request `scope=openid orders.read` does not automatically guarantee the AS issues **two** ATs; multi-resource designs must be confirmed with the provider.

### 6.2. Illustrative authorization request

~~~http
GET /oauth2/authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&scope=openid%20profile%20email&state=<random-state>&nonce=<random-nonce>&code_challenge=<pkce-s256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

Placeholders must be replaced with real secure values: unpredictable `state`, per-transaction `nonce` when used, `code_verifier` generated via CSPRNG (43–128 characters per RFC 7636), `code_challenge` from SHA-256/Base64url without padding. **Never put the verifier in the authorization request**; the client sends the verifier when exchanging the code at the token endpoint.

Conditions:

1. `response_type=code` selects Authorization Code Flow.
2. `scope` must **contain `openid`** if OIDC authentication is desired.
3. `client_id` and `redirect_uri` belong to an OP-approved registration.
4. `state` binds the callback to the RP's transaction; PKCE binds the code to the verifier.
5. `nonce` binds the ID token to the authentication request when sent/required.
6. The OP authenticates the end-user per policy, evaluates consent/data release, and does not grant API scopes beyond client/user policy.

### 6.3. Callback is not proof of completed login

After the user logs in, the OP returns:

~~~http
HTTP/1.1 302 Found
Location: https://client.example.test/login/oauth2/code/company?code=<one-time-code>&state=<random-state>
~~~

The RP only has an **authorization code** so far; it must not create an authenticated session with a self-asserted `sub` or treat `state` as a token. The RP must verify state/issuer, exchange the code using the right PKCE verifier/client authentication, and **verify the ID token** returned by the OP. Authorization codes are short-lived and **single-use**; never retry endlessly when responses time out.

### 6.4. Token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fclient.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&client_id=sales-dashboard&code_verifier=<original-pkce-verifier>
~~~

This illustrates a **public client** without confidential client authentication. For a confidential backend client, the request also requires its registered authentication method: `client_secret_basic`, `private_key_jwt`, mTLS, or equivalent; `client_id` in the body does not substitute for a client secret/private key. PKCE is neither proof of user consent nor a replacement for confidential client authentication.

### 6.5. Token response

~~~json
{
  "access_token": "<access-token-issued-by-op>",
  "token_type": "Bearer",
  "expires_in": 300,
  "id_token": "<signed-id-token-for-sales-dashboard>",
  "scope": "openid profile email"
}
~~~

`scope` in the token response is illustrative; under OAuth, if the granted scope differs from the requested scope, the AS must reflect the granted scope. Do not treat the requested scope string as effective permission when the OP narrowed scopes or withheld certain claims. `refresh_token` may appear if grant/AS policy allows — **`openid` alone does not guarantee a refresh token**.

The RP must verify the ID token before creating a session. If email/profile claims are absent from the ID token, the RP can fetch them from the UserInfo Endpoint if supported by the provider and permitted by the AT; never treat an access token as an ID token just because the AT looks like a JWT.

## 7. UserInfo Endpoint and the difference between "requesting a scope" and "receiving a claim"

OIDC defines the **UserInfo Endpoint** to provide end-user claims when the client presents an **appropriate access token**. This is a special resource server of the OP; it is not a login page, not a token endpoint, and must not return user info solely based on a `client_id`.

### 7.1. UserInfo request

~~~http
GET /userinfo HTTP/1.1
Host: auth.example.test
Authorization: Bearer <access-token-valid-for-userinfo>
Accept: application/json
~~~

Illustrative response:

~~~json
{
  "sub": "user-742",
  "name": "Alice Nguyen",
  "preferred_username": "alice",
  "email": "alice@example.test",
  "email_verified": true,
  "locale": "vi-VN"
}
~~~

This is not a mandatory response containing every field. The OP may return only `sub` or approved claims. Scopes `profile`/`email` are one way to request claim groups; the RP can also use the `claims` request parameter when supported by the OP to ask for specific claims.

### 7.2. The most critical rule: UserInfo `sub` must match ID token `sub`

OIDC Core requires the RP to verify that `sub` in the UserInfo Response **matches exactly** `sub` in the verified ID token belonging to the same transaction/user. If they do not match, that UserInfo response **must not be used**.

~~~text
Verified ID token:
  iss = https://auth.example.test
  sub = user-742

UserInfo response:
  sub = user-999

RP:
  REJECT / do not consume UserInfo
~~~

This blocks a class of **token/response substitution**: if a UserInfo response belongs to another user due to mixed sessions/tokens/caches, the RP must never silently assign that data to Alice.

Do not verify the user by comparing emails because emails can change or be shared in some models; `sub` within the same issuer is the stable identifier under the OIDC contract. When handling multiple issuers, use both `iss` and `sub`.

### 7.3. UserInfo can return JWT or JSON per contract

Normally a UserInfo response is JSON over HTTPS, but OIDC allows responses to be signed/encrypted per OP/client registration and configuration. If signed/encrypted UserInfo is required, the RP must **verify signature/encryption and claims** per profile. Never assume every UserInfo response is an ID token or accept an unverified JWT payload simply because it came from the UserInfo URL.

### 7.4. A UserInfo AT cannot necessarily call business APIs

Here is an error-prone example:

~~~text
RP receives AT from OIDC Code Flow to call OP /userinfo.
RP forwards the same AT to orders-api because it also sees "scope=openid".
orders-api ignores aud and returns data.
~~~

If the AT is intended only for OP/UserInfo, `orders-api` must reject it. The client needs a valid access token **intended for orders-api**, with scope `orders.read` per authorization policy. Resource Indicators (RFC 8707) or another AS mechanism can identify the resource; never edit JWT audiences yourself or forward tokens arbitrarily.

### 7.5. Do not cache UserInfo by email

A cache like:

~~~text
cache[email] = UserInfoResponse
~~~

can mix data across users/issuers if emails collide, change, or are reassigned. Caches must be keyed by **expected issuer, subject, session/client, and data privacy/TTL policies**; never retain longer than needed. If scope/consent is withdrawn, cached UserInfo data must also be handled per retention policies and applicable legal requirements.

## 8. `openid`, ID token, and identity: use the `iss` + `sub` key

OIDC `sub` identifies an end-user within the issuer's namespace. If an application links logins to internal accounts solely by `email`, it risks **account linking flaws** or **account takeover** when emails change, are reused, or two OPs issue the same email.

### 8.1. User key pattern

~~~text
ExternalIdentityKey = (issuer, subject)

issuer  = https://auth.example.test
subject = user-742

InternalUserId = lookupExternalIdentity(issuer, subject)
~~~

Only after the ID token is verified does the RP extract `iss` and `sub` to create/look up the identity record. If an RP trusts multiple OPs, two tokens with `sub=user-742` **but different `iss`** generally represent different identities.

### 8.2. Public subjects and pairwise subjects

OIDC supports **public** and **pairwise** Subject Identifier types:

| Type | Characteristics | Impact |
| --- | --- | --- |
| **Public subject** | Same end-user can receive the same `sub` from an OP across multiple clients per policy | RPs can receive the same identifier under the same OP |
| **Pairwise subject** | OP computes different subjects per client's **sector identifier** | Reduces ability to link user activity across RPs |

Do not assume Alice's `sub` at `sales-dashboard` equals her `sub` at `hr-dashboard` when the OP uses pairwise subjects across different sectors. If two apps must share identity, there must be a user/policy-authorized identity-linking mechanism rather than guessing the same person from email.

### 8.3. Email must not be used as primary authentication proof

An RP can use a verified `email` for notifications or UX, but:

- Email is not guaranteed in the response, even when `email` is requested.
- `email_verified` must be interpreted according to the OP's verification source and timing.
- Emails can change; mapping must not silently change the owner of an internal account when email changes.
- Never automatically **merge** two external identities from different issuers merely because their emails match.
- For sensitive account linking, require the user to be present and prove ownership via a dedicated account-linking flow.

### 8.4. Subject does not equal domain permissions

Even when `iss` + `sub` correctly identifies Alice, decisions like "Is Alice allowed to refund transaction 123?" belong to **domain authorization** at the RP/RS. OIDC `openid` does not declare RBAC/ABAC groups or all order permissions.

Custom claims like `roles`, `groups`, or `tenant_id` may be issued by an AS/OP under a dedicated contract, yet **they are not OIDC Core Standard Claims guaranteed by `openid` alone**. Scopes like `roles` or `groups` are also typically provider-specific, not OIDC Core standard scopes.

## 9. Requesting specific claims with the `claims` request parameter

Standard scopes `profile`/`email` are convenient ways to request **claim groups**, but may be too broad or fail to express exact needs. OIDC Core defines a JSON-formatted `claims` parameter allowing clients to request **specific claims in the ID token and/or UserInfo response** when supported by the OP.

### 9.1. Example `claims` JSON (before URL-encoding)

~~~json
{
  "id_token": {
    "auth_time": {
      "essential": true
    }
  },
  "userinfo": {
    "given_name": null,
    "family_name": null,
    "email": {
      "essential": true
    },
    "email_verified": null
  }
}
~~~

In a real authorization request, this JSON must be **URL-encoded** as the `claims` parameter value. `null` requests the claim without specifying necessity/expected values; `essential: true` signals the claim is important to the client. Whether the OP fulfills, errors, or ignores parts of the request depends on the standard, OP support, consent, and policy.

### 9.2. `essential` does not force the OP to provide data

Do not interpret a client-marked `essential` claim as **guaranteed** to appear even if the OP lacks data or the user declines. The OP may be unable to fulfill it and behave per specification/exception rules. The RP must inspect the actual data received and apply **business-appropriate** fallback/denial logic, rather than filling in dummy data to "satisfy the requirement".

### 9.3. Requesting specific claims can be better than requesting the entire profile

If an app only needs a greeting name:

~~~text
Goal: display given_name
Over-broad request: openid profile email address phone
Targeted request:  openid + claims.userinfo.given_name
~~~

Requesting less data reduces privacy exposure, simplifies consent, and limits blast radius if user data leaks. However, **not every OP supports the `claims` parameter fully**; verify provider metadata and contracts before relying on it.

### 9.4. `claims_supported` does not guarantee every user has the claim

OIDC Discovery may advertise `claims_supported` and `scopes_supported`. These describe provider capabilities, **not assertions** that all users have particular data or that claims will definitely appear in every token/flow. Consent, scope policy, account completeness, and claim-source configuration still govern the response.

## 10. The `offline_access` scope and refresh tokens in OIDC

`offline_access` is a standard OIDC scope used when a client needs resource access while the **end-user is no longer actively present**. For example, `sales-dashboard` syncing data after Alice closes her tab. This has long-lived impact and should not be granted by default on every login.

### 10.1. Illustrative request

~~~http
GET /oauth2/authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&scope=openid%20profile%20offline_access&state=<random-state>&code_challenge=<pkce-s256-challenge>&code_challenge_method=S256&prompt=consent HTTP/1.1
Host: auth.example.test
~~~

OIDC Core specifies consent conditions for `offline_access`. In principle, the OP **must obtain appropriate consent** for offline access; absent previously established, legally/policy-acceptable consent, `prompt=consent` is typically required. OIDC Core also ties requesting offline access to **response types capable of returning an authorization code** per flow/profile, barring specified exceptions. In practice, Authorization Code + PKCE is the suitable choice for requests needing an RT.

Do not confuse `prompt=consent` with proof that the user consented: it is a **request to display interaction**, and the user/OP can still deny it.

### 10.2. Do not equate requesting offline access with receiving an RT

| Scenario | Possible outcome |
| --- | --- |
| Client lacks RT/offline grant permission per registration | OP does not issue RT or returns an error per policy |
| User denies offline consent | No offline grant; flow may stop or continue with online scopes per contract |
| Public client with high token-theft risk | OP may require RT rotation/sender constraint/strict lifetime |
| BFF confidential client with protected token store | May be granted an RT per policy after consent |
| User logs out/revokes consent | Must revoke RT/grant; local session cleanup separately |
| RT rotated and client reuses old RT | AS may detect reuse and revoke the token family |

`offline_access` is **not** presented to an RS as proof of permission to read orders. The RS must still verify an AT with the right `aud` and `orders.read`; user consent for offline access does not elevate domain privileges.

### 10.3. Refresh grant happens at the token endpoint, not UserInfo

If the OP issues an RT, the client requests a new AT:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>&client_id=sales-dashboard
~~~

The example illustrates a public-client-style request; confidential clients must also authenticate per registration. **Never send an RT to UserInfo or `orders-api`**. The refresh token grant has its own scope/audience restrictions and lifecycle; it does not perform a fresh OIDC authentication with the user present.

### 10.4. Logout does not automatically revoke every AT immediately

RP logout can clear the local session and revoke the RT/grant. However, JWT access tokens verified offline by an RS may remain accepted until `exp` unless the RS uses a denylist/session revocation state. OIDC OP logout, RP logout, and OAuth revocation are distinct mechanisms that must be coordinated per SLA.

## 11. The `openid` scope does not prove the authentication session is fresh

When a user visits the RP, the OP may reuse an existing SSO session. This complies with OIDC when policy allows, yet banking apps or sensitive operations may require the user to have **authenticated recently** or with a sufficiently strong method.

### 11.1. `auth_time`, `max_age`, and `prompt`

| Mechanism | Purpose | Safe usage |
| --- | --- | --- |
| `max_age` | Specifies maximum elapsed time since last user authentication | Send in Authentication Request; RP verifies returned `auth_time` per requirement and threshold |
| `auth_time` | Time the end-user was authenticated by the OP | Do not confuse with `iat` — the time the ID token was issued |
| `prompt=login` | Requests the OP to perform re-login per OIDC semantics | Evaluate with OP policy; do not assume re-login equals desired MFA level |
| `prompt=none` | Requests the OP not to show UI | If interaction/login/consent is needed, handle appropriate OIDC error; never skip checks |
| `acr_values` | Requests Authentication Context Class References in preference order | Use only values and assurance contracts agreed upon with the OP |
| `acr` / `amr` | Claims describing authentication context/methods | Do not treat arbitrary OP strings as meeting assurance without a policy |

Example request requiring relatively fresh authentication:

~~~http
GET /authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&scope=openid&state=<random-state>&code_challenge=<s256-challenge>&code_challenge_method=S256&max_age=300 HTTP/1.1
Host: auth.example.test
~~~

If the RP requests `max_age=300`, it must inspect `auth_time` per OIDC and check the allowed window rather than trusting that a newly minted token means the user just entered a password. In high-risk systems, the RP may need step-up MFA and verify `acr` per contract.

### 11.2. `iat` is not the time the user logged in

Example:

~~~text
09:00  Alice logs in at OP (auth_time).
12:00  RP starts OIDC request, OP reuses active SSO session.
12:00  OP issues new ID token (iat).
~~~

`iat=12:00` does not prove Alice just authenticated at 12:00. If the business logic needs authentication within the last 5 minutes, it must use `max_age`/`auth_time` or an appropriate assurance policy. Using `exp` or `iat` instead of `auth_time` is an **authentication freshness** bug.

### 11.3. `prompt=none` and specific errors

An RP can send `prompt=none` to check SSO silently without interaction. The OP may return `login_required`, `consent_required`, or `interaction_required` if it cannot complete silently. The RP should route the user to a valid interactive flow if needed, never using `grant_type=password` or bypassing consent to "get login working".

Do not treat a `login_required` response as an invalid token, nor trigger an infinite redirect loop. Distinguish **authentication requests needing interaction** from **expired access tokens** and **insufficient API permissions**.

## 12. OIDC Discovery and list of supported scopes

RPs typically configure a trusted issuer and then retrieve the **OpenID Provider Configuration** via the appropriate discovery endpoint:

~~~text
https://auth.example.test/.well-known/openid-configuration
~~~

Illustrative metadata response:

~~~json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "userinfo_endpoint": "https://auth.example.test/userinfo",
  "jwks_uri": "https://auth.example.test/oauth2/jwks",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "scopes_supported": ["openid", "profile", "email", "address", "phone", "offline_access"],
  "claims_supported": ["sub", "name", "email", "email_verified", "auth_time"],
  "claims_parameter_supported": true
}
~~~

This exemplifies **a specific OP's capabilities**; not every OP exposes the same endpoints/scopes/claims. OIDC Discovery requires the OP to publish core capability info and support the `openid` scope; fields such as `claims_parameter_supported` may be omitted, and default behavior must be understood per spec/contract.

### 12.1. Metadata is trusted only when bound to the right issuer

Procedure:

1. RP starts from an **issuer trusted by administrator/client registration**.
2. RP fetches discovery metadata over HTTPS, verifying the TLS chain and hostname.
3. RP verifies `issuer` in metadata **matches the expected issuer**; never accept a new URL from attacker input.
4. RP reads authorization/token/JWKS/UserInfo endpoints from trusted metadata.
5. RP binds `state`, client registration, issuer, and nonce/PKCE to the authorization transaction.
6. After the token response, RP verifies the ID token's `iss` again against the expected issuer.

Do not see a valid HTTPS cert on `attacker.example.test` and adopt its metadata as Alice's OP. TLS verifies **which host was contacted**, not whether that host is authorized to issue ID tokens for your system.

### 12.2. `scopes_supported` is capability info, not a grant

If the OP advertises:

~~~json
{"scopes_supported": ["openid", "profile", "email"]}
~~~

the RP knows it can request those scopes; it **cannot infer** that `email` will always be supplied, that every client may request it, or that the user consented. Client registration, account data, consent, policy, and the actual grant determine the outcome.

### 12.3. Custom scopes are not OIDC Core scopes

An organization may add `groups`, `roles`, `organization`, `tenant.read`, `api://orders/orders.read`, or `orders.read`.

If the user logs in successfully via `openid`, never assume an admin role from OIDC `profile`. To use RBAC at an API, establish an AS/OP contract, token claims/SCIM/directory integration, or controlled domain authorization.

## 13. API authorization: `openid` is not permission to read resources

One AS/OP can sign many tokens; a valid signature **does not give every token the same purpose**. In multi-resource-server systems, verify:

| Validation at RS | Question |
| --- | --- |
| **Token type/profile** | Is this an OAuth access token permitted at the API, not an ID token or RT? |
| **Issuer / signing keys** | Was the token issued by an AS trusted by the API, with valid signature/algorithm? |
| **Audience** | Does `aud` contain the **exact resource ID** of this API? |
| **Time / status** | Are `exp`, `nbf`, and revocation/opaque `active` status valid? |
| **Granted scope** | Does the token carry the needed scope like `orders.read`, not just `openid`? |
| **Principal/client/actor** | Does the token represent a user, service, or delegated actor; which contract applies? |
| **Domain ACL** | Is the user/service allowed to access this **specific order** and tenant? |

### 13.1. Token substitution scenario

~~~mermaid
sequenceDiagram
    autonumber
    participant RP as sales-dashboard / RP
    participant OP as OP
    participant RS as orders-api
    RP->>OP: OIDC Login: scope=openid profile
    OP-->>RP: ID token aud=sales-dashboard + UserInfo AT
    RP->>RS: Authorization: Bearer <id-token> (WRONG)
    RS->>RS: Checks only signature and sub, skips token purpose/aud
    RS-->>RP: Risks returning unauthorized data
    Note over RS: Correct design: REJECT ID tokens and wrong-audience tokens
~~~

If a token only carries `scope=openid profile` yet an API treats it as `orders.read`, that is **scope confusion**. If the API accepts an ID token with `aud=sales-dashboard`, that is **token purpose/audience confusion**. Neither is fixed merely because the OP supports OIDC.

### 13.2. Approaches to separating API access tokens

In a secure design, the client and AS can:

- Issue an AT **intended for the right API** with `aud=orders-api` and `scope=orders.read`, alongside issuing an ID token for the RP.
- Obtain a new token for another resource via an appropriate grant/delegation; if using RFC 8693 Token Exchange, the AS must verify subject/actor/client permissions.
- Use Resource Indicators (RFC 8707) when supported by the AS to specify `resource` and enforce an audience allowlist.
- Separate the UserInfo AT from the API AT when resource policy requires.

Never edit a JWT payload to add `aud=orders-api`: modifying the payload invalidates the signature; even re-signing with an application key produces a token not issued by the AS trusted by the RS.

### 13.3. Right scope does not mean object authorization

~~~text
Alice AT:
  iss = https://auth.example.test
  aud = orders-api
  scope = orders.read

Request: GET /orders/999
Order 999 belongs to tenant shop-b.
Alice belongs to tenant shop-a.

orders-api MUST DENY despite valid issuer/audience/scope.
~~~

`scope` describes the authorized action type, whereas ownership/tenant/ACL belong to the domain. For example, Alice's `orders.read` must not act as a wildcard across all orders simply because OP login succeeded.

## 14. Java/Spring Security: requiring `openid` and verifying login results

Examples illustrate Spring Boot / Spring Security 6.x. API names and filter behaviors vary by version; verify exact version documentation before production use. **Do not hand-write JWT/nonce/PKCE validation if the framework provides a sound solution.**

### 14.1. OAuth2 Login configuration for backend/BFF

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-op:
            issuer-uri: https://auth.example.test
        registration:
          sales-dashboard:
            provider: company-op
            client-id: sales-dashboard
            client-secret: SECRET_INJECTED_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - email
~~~

`SECRET_INJECTED_FROM_SECRET_MANAGER` is a placeholder to be replaced with a securely injected real secret; **never commit secrets to YAML or the repository**. This is a **confidential backend client**; SPA/native public clients must not embed a secret and claim to be confidential.

`openid` triggers Spring Security OIDC login handling when supported by provider/registration; `profile` and `email` request profile info only. If the app needs `orders.read`, configure **OAuth API authorization** and appropriate resource audience with the AS; never add scopes to a request and let the API skip audience checks.

### 14.2. OIDC login SecurityFilterChain

~~~java
@Configuration
@EnableWebSecurity
class WebOidcSecurity {
    @Bean
    SecurityFilterChain webChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated());

        http.oauth2Login(Customizer.withDefaults());

        http.logout(logout -> logout
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

This example sets up only basic login and local logout. For a BFF, tokens must remain **server-side**, with the browser using an `HttpOnly`/`Secure` session cookie with proper `SameSite`; enforce CSRF/XSS defenses and check origin on sensitive actions. The `logout()` snippet **does not guarantee** OP logout or RT revocation occurred; add integration matching policy.

### 14.3. Enabling PKCE S256 for code flow

In supporting Spring Security versions:

~~~java
@Bean
OAuth2AuthorizationRequestResolver pkceResolver(
        ClientRegistrationRepository registrations) {

    var resolver = new DefaultOAuth2AuthorizationRequestResolver(
            registrations, "/oauth2/authorization");

    resolver.setAuthorizationRequestCustomizer(
            OAuth2AuthorizationRequestCustomizers.withPkce());

    return resolver;
}
~~~

Wire the resolver into `oauth2Login(...authorizationEndpoint(...authorizationRequestResolver(pkceResolver)))` when needed, and **verify that actual requests** contain `code_challenge_method=S256`. Spring Security defaults differ between public/confidential clients and across versions; never assume every setup enables S256 for confidential clients automatically.

PKCE protects **authorization code exchange**, not post-login token-purpose validation. The client must still validate ID tokens, session/state/nonce, and UserInfo policies.

### 14.4. Reading subject and issuer from verified OidcUser

~~~java
@GetMapping("/me")
public Map<String, Object> me(
        @AuthenticationPrincipal OidcUser principal) {

    if (principal == null) {
        throw new ResponseStatusException(
                HttpStatus.UNAUTHORIZED);
    }

    OidcIdToken idToken = principal.getIdToken();

    return Map.of(
            "issuer", idToken.getIssuer().toString(),
            "subject", idToken.getSubject(),
            "displayName",
                principal.getFullName() == null
                ? "" : principal.getFullName());
}
~~~

This snippet assumes Spring OAuth2 Login already verified the ID token, UserInfo, and session before constructing `OidcUser`; if a principal is constructed manually from request inputs, that assumption **no longer holds**. The `/me` response illustrates identity retrieval; avoid exposing `iss`/`sub` to third parties unnecessarily, and never use those claims to bypass business authorization.

### 14.5. Custom OidcUserService: preserve standard validation

When mapping an OIDC identity to an internal user:

~~~java
@Bean
OAuth2UserService<OidcUserRequest, OidcUser> oidcUserService(
        ExternalIdentityRepository identities) {

    OidcUserService delegate = new OidcUserService();

    return request -> {
        // Delegate executes OIDC UserInfo handling per the framework.
        OidcUser user = delegate.loadUser(request);
        OidcIdToken idToken = user.getIdToken();

        String issuer = idToken.getIssuer().toString();
        String subject = idToken.getSubject();

        // Never use email as primary key, never auto-merge users.
        identities.assertMappedOrApplyOnboardingPolicy(
                issuer, subject);

        return user;
    };
}
~~~

`ExternalIdentityRepository` is an illustrative domain abstraction. If a custom user service returns a new `OidcUser`, it must preserve `sub`/ID token/UserInfo identity and framework guarantees; never swap the user based on an `email` from another response. Unseen users must go through an **onboarding policy**, never auto-granting enterprise permissions just because OP authentication succeeded.

To wire this bean into `oauth2Login` in complex setups, explicitly configure `userInfoEndpoint().oidcUserService(...)` per your version. Never override decoders/validators in a way that drops `iss`/`aud`/time/nonce checks for "multi-OP compatibility".

### 14.6. Separating the API resource server

A Spring Resource Server API must not authenticate requests using `sales-dashboard`'s ID token. Configure a JWT validator with expected issuer and audience:

~~~java
@Bean
JwtDecoder ordersJwtDecoder() {
    String issuer = "https://auth.example.test";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withIssuerLocation(issuer)
            .build();

    OAuth2TokenValidator<Jwt> defaultValidator =
            JwtValidators.createDefaultWithIssuer(issuer);
    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains("orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                        "invalid_token",
                        "Access token has wrong audience",
                        null));
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    defaultValidator, audience));
    return decoder;
}
~~~

Add route authorization:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());

    http.oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()));

    return http.build();
}
~~~

In production, add **access-token profile/type validation**, allowed JWS algorithms, issuer/JWKS trust, principal type, and object-level ACLs. `SCOPE_orders.read` is the common Spring default mapping; custom claim formats require an intentional converter. `openid` does not replace `orders.read`, and neither replaces per-order permissions.

## 15. Threat model: misused scopes and OIDC claims

### 15.1. Token substitution: using an ID token for API permissions

An RP holds an ID token with `aud=sales-dashboard` from the OP and sends:

~~~http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <id-token-for-sales-dashboard>
~~~

If `orders-api` checks only signature, issuer, and `sub` while ignoring token type/audience, the API could accept an **authentication assertion intended for the RP** as an authorization credential. Solution: RS rejects ID tokens, accepting only ATs matching the agreed token profile, `aud`, scope, and ACLs. A token signed by the OP does not automatically grant all resource authorization.

### 15.2. Account linking by email causing account takeover

Two distinct OpenID Providers:

~~~text
OP-A:
  iss = https://auth-a.example.test
  sub = user-A
  email = alice@example.test

OP-B:
  iss = https://auth-b.example.test
  sub = attacker-B
  email = alice@example.test
~~~

If the RP looks up internal users solely by email and attaches both external identities to the same account, an attacker can exploit a second OP's configuration or unverified email data. Defense: use **`(iss, sub)`** as the external identity key, verify exact issuer/registration, never auto-merge by email, and require dedicated user proof/policy for account linking.

### 15.3. Login CSRF and session mix-up

An attacker tries to feed the RP an OIDC callback belonging to **another authorization transaction**, binding the user's browser to the wrong session. `scope=openid` alone does not prevent this. The RP needs sufficiently random, transaction-bound `state`, PKCE, nonce when used, exact redirect registration, and issuer/mix-up defenses.

With multiple OPs, never read `iss`/`token_endpoint` from an unverified callback query and send the code/verifier to a rogue host. `state` must resolve to the **expected issuer** and initiated registration.

### 15.4. OP discovery/JWKS injection

An unverified JWT carries JOSE header `jku=https://attacker.example.test/keys`. If the RP fetches keys there simply because the HTTPS URL has a valid cert, the attacker controls the keys the RP trusts. Enforce **issuer/JWKS URLs configured from trusted OP metadata** and a concrete algorithm policy; never derive key trust from unverified token contents.

Discovery JSON served over HTTPS does not mean **every issuer** is permitted to log in. Compare metadata `issuer` against the configured expected issuer and allowlist of approved OPs.

### 15.5. Claim injection and profile over-trust

An application reads `email_verified=true` or `groups=["admin"]` from:

- A browser-supplied request header.
- UserInfo JSON fetched from an untrusted host.
- A JWT ID token decoded without signature verification.
- An `email` or `role` query parameter in the callback.

...and grants admin privileges. This is **claim trust confusion**. Only claims from a verified OP, matching issuer/token/profile and consent policy, may be used in authorized decisions. For custom `groups`/`roles`, enforce accurate mapping/validation and still execute domain authorization.

### 15.6. Over-scoping and privacy

An RP only needs to display a name yet requests:

~~~text
scope=openid profile email address phone offline_access
~~~

It is unnecessarily requesting extensive personal data and long-term access. This magnifies risk during XSS, log leaks, database compromises, or unauthorized employee data access.

Mitigation:

1. Request only `openid` for minimal login goals.
2. Request `profile`/`email` only when those fields are truly needed and understood by the user.
3. Consider the `claims` parameter to request a specific claim instead of an entire group.
4. Do not request `offline_access` merely to avoid re-login when no offline business case exists.
5. Enforce data retention, consent withdrawal, encryption, and access controls for stored profile claims.

### 15.7. `email_verified` is not an authorization level

A user with a verified email is not automatically:

- An internal employee or corporate tenant member.
- The owner of a bank account or active phone number.
- Someone who passed MFA/step-up at the current moment.
- Authorized by an administrator for privileged operations.

If the RP needs organization membership checks, it must rely on an **organizational contract** such as trusted issuer/tenant directory/approved claims and explicit policies. Never grant admin roles simply because an email ends with a domain when the issuer does not govern that domain.

### 15.8. Broken scope string parsing

Never use:

~~~java
// DO NOT USE for authorization:
boolean grantedOpenId = scopeString.contains("openid");
boolean grantedAdmin = scopeString.contains("admin");
~~~

`myopenid` would false-match `openid`; `notadmin` would false-match `admin`. Use an RFC 6749 scope-token parser and compare **exact elements**, case-sensitively. For ATs arriving at an RS, rely on AS-granted and framework-verified scopes (or introspection metadata), never client-asserted query-requested scopes.

### 15.9. Authorization freshness and disabled users

Alice's account is disabled at 10:01; an ID token minted at 10:00 expires at 10:10, and the local RP session may still be active. If the RP relies on `openid` and `exp` to assume "Alice is still active", it may miss account disablement or step-up requirements. Maintain session lifecycles and user-status/domain checks per SLA; offline JWT access tokens can remain valid until `exp` without revocation/denylist mechanisms.

### 15.10. Token leakage despite TLS

HTTPS protects transport when certificate/hostname validation is intact, but does not protect tokens after:

- A gateway logs `Authorization: Bearer ...`.
- Browser JavaScript hit by XSS reads AT/RT from `localStorage`.
- A native app writes RTs into plaintext files/backups.
- Developers send ID tokens/claims to analytics or error reports.
- The RP forwards tokens to an attacker-controlled redirect URL.

Apply storage appropriate to client type, BFF when needed to reduce browser RT exposure, CSRF defense, XSS mitigation, log redaction, bounded AT TTLs, and DPoP/mTLS sender constraints when risk warrants. **PKCE and `openid` do not stop replay of a bearer token stolen after issuance.**

## 16. OIDC scope and security test matrix (50 cases)

The test suite should include a test OP with multiple client registrations, one or two RPs, test OIDC Discovery/JWKS, a UserInfo Endpoint, and at least one API such as `orders-api`. Generate tokens/keys **for test environments only**; never print real raw AT/RT/ID tokens into CI logs.

| ID | Test scenario | Expected outcome |
| --- | --- | --- |
| O01 | Request `scope=openid`, Code + PKCE, valid client/grant | OP completes OIDC flow; RP receives and verifies ID token |
| O02 | Request `scope=openid profile email`, user has claims, consent/policy permits | OP may return profile/email via ID token/UserInfo per contract |
| O03 | Request only `scope=profile email` | **Not** treated as OIDC Authentication Request; do not assume ID token |
| O04 | Request only `scope=orders.read` | OAuth authorization, not OIDC login |
| O05 | Request `scope=myopenid` or `OpenID` | Does not match exact `openid` |
| O06 | `scope=openid` sent with unregistered redirect URI | OP rejects, never sends code to rogue URI |
| O07 | Callback `state` mismatches transaction | RP rejects login/callback |
| O08 | PKCE `code_verifier` wrong or missing | Token endpoint rejects; no tokens issued |
| O09 | Authorization code already used | OP rejects second redemption |
| O10 | Confidential client with wrong client authentication | OP rejects despite valid PKCE |
| O11 | Public client without client secret using valid PKCE | Processed per public-client registration |
| O12 | ID token `iss` from another OP outside allowlist | RP rejects even with matching `sub`/email |
| O13 | ID token right issuer but bad signature | RP rejects |
| O14 | ID token `aud` lacks RP's `client_id` | RP rejects |
| O15 | ID token past `exp` | RP rejects |
| O16 | ID token missing mandatory `sub` or `iat` | RP rejects per OIDC validation |
| O17 | Request sent `nonce` but ID token carries different nonce | RP rejects |
| O18 | ID token with multiple audiences and missing/invalid `azp` per applicable rules | RP rejects |
| O19 | `max_age=300` but `auth_time` older than policy | RP rejects or requires re-interaction |
| O20 | RP uses `iat` instead of `auth_time` to deem login fresh | Test catches authentication freshness bypass |
| O21 | `prompt=none` without SSO session | OP returns `login_required` or appropriate interaction error |
| O22 | `profile` requested yet `name` missing | RP handles missing claim gracefully; never fabricates identity |
| O23 | `email` present yet `email_verified=false` | RP does not assume email is verified |
| O24 | `email` withheld despite requesting `email` | RP honors claim release/consent policy, never fills dummy data |
| O25 | `address` is a valid JSON object | RP parses structured claim without treating it as API permission |
| O26 | `phone` requested yet OP lacks phone | RP handles missing claim, does not fail login unless mandatory |
| O27 | UserInfo response `sub` matches ID token `sub` | RP may consume permitted claims |
| O28 | UserInfo `sub=user-B` while ID token `sub=user-A` | RP **does not use** UserInfo response |
| O29 | UserInfo response missing `sub` | RP rejects response as valid UserInfo |
| O30 | UserInfo AT invalid/expired or unauthorized at UserInfo | UserInfo rejects per OAuth token policy |
| O31 | UserInfo URL from another issuer or user-supplied | RP does not send AT to untrusted endpoint |
| O32 | Signed UserInfo with invalid signature per contract | RP rejects when signed UserInfo is required |
| O33 | `claims` JSON marks `auth_time` essential and OP supports | OP enforces policy, RP checks actual response |
| O34 | RP marks `email` essential yet OP lacks email | RP handles missing claim/error; never fabricates values |
| O35 | OP advertises `email` in `scopes_supported` yet user declines consent | Must not release email against consent/policy |
| O36 | RP requests `offline_access` lacking consent/policy | Refresh token not automatically issued |
| O37 | RP issued RT and refreshes with valid client binding | AS issues new token within grant bounds |
| O38 | RT revoked or reused after rotation | AS rejects/detects reuse per policy |
| O39 | User logs out of RP while old JWT AT remains unexpired | RS enforces designed TTL/revocation SLA |
| O40 | ID token `aud=sales-dashboard` sent as bearer to `orders-api` | RS rejects token type/audience |
| O41 | Validly signed AT with `aud=UserInfo` sent to orders | RS rejects wrong resource |
| O42 | AT `aud=orders-api`, `orders.read`, order belongs to other tenant | RS rejects per object ACL |
| O43 | AT carries `scope=openid` without `orders.read` | RS rejects API authorization |
| O44 | Client sends `X-User: alice` while token principal differs | RS does not switch user from untrusted header |
| O45 | Two OPs share `sub` with different `iss` | RP stores two distinct external identities |
| O46 | OP issues different pairwise `sub` across two RP sectors | Do not auto-merge identities by matching email |
| O47 | User changes email, `sub` remains stable | RP does not create/hijack wrong user account for new email |
| O48 | Token issuer/JWKS URL taken from attacker `jku` | RP/RS does not use untrusted JWK source |
| O49 | Multi-AS callback from different issuer than transaction | RP rejects mix-up, never sends code/PKCE verifier to other AS |
| O50 | Gateway/analytics logs ID token, RT, UserInfo PII, or Basic auth | Redaction/privacy tests flag violation |

### 16.1. Tests distinguishing OIDC from OAuth

Create **two client requests** with identical issuer, redirect, client auth, and PKCE:

~~~text
Test A:
  scope = "orders.read"
  expected = OAuth authorization response, do not infer id_token/login per OIDC

Test B:
  scope = "openid"
  expected = OIDC Authentication Request, Code Flow yields ID token on valid grant
~~~

Do not vary redirect URI, client type, session, and AS across both tests and attribute the difference to `openid`: isolate the variable. If an AS exhibits non-standard behavior, document the extension/profile instead of treating it as a universal OIDC rule.

### 16.2. ID token validation tests require a positive control token

An RP test that always rejects because JWKS is unreachable **does not prove** it validates `aud`, `iss`, `nonce`, or `azp` properly. Prepare tokens:

~~~text
IDT1: valid signature, iss=trusted, aud=RP, valid exp
      → login succeeds when state/nonce/flow are valid.

IDT2: identical to IDT1 except aud=other-RP
      → rejected for audience.

IDT3: identical to IDT1 except iss=untrusted
      → rejected for issuer.

IDT4: identical to IDT1 except nonce=wrong
      → rejected for nonce when requested.
~~~

Similarly, testing UserInfo `sub` mismatch requires ensuring the UserInfo HTTP request **actually authenticated** with a valid AT and properly formatted response; if UserInfo always returns 401 due to a bad token, the `sub` check was never exercised.

### 16.3. Testing pairwise subjects and account linking

Create two registrations in the same sector and different sectors per test OP capabilities:

~~~text
Same user, same OP, pairwise same sector:
  expected sub follows OP pairwise policy.

Same user, same OP, different sectors:
  sub may differ — no automatic cross-RP merge.

Same email, different issuers:
  external identities must remain distinct unless user links them
  through a separately-authorized process.
~~~

Do not hardcode a test asserting "every OP must return different pairwise subs", because an OP may use public subjects. What must hold is that **the RP does not rely on email as an immutable auth key** and respects `subject_types_supported`/client registration contracts.

### 16.4. Testing scope consent and privacy

With a user having only a display name and no phone/address:

1. RP requests `openid` and is not forced to expose extra contact PII.
2. RP requests `openid profile` and operates cleanly when some profile claims are missing.
3. RP requests `openid phone` yet OP has no phone; RP never fills in a fake number.
4. RP requests `openid email` yet user denies releasing email; OP enforces policy.
5. RP requests `offline_access` without proper consent; RT is not auto-issued.
6. After consent withdrawal, cached UserInfo/RTs are handled per policy.

Inspect **logs, traces, analytics, caches, database exports, and crash reports**, not only HTTP responses. Places storing personal claims also need appropriate scope/retention policies, encryption, and auditing.

## 17. Five real-world application scenarios

### Scenario A: Client requests `profile email` but receives no ID token

A Java app registers with an OP and sends an Authorization Code Flow request:

~~~text
response_type = code
scope = profile email
~~~

After exchanging the code, the AS returns an OAuth access token without an ID token. The developer assumes the OP is broken because metadata advertises `profile` and `email`.

**Diagnosis:** The request **lacks `openid`**, so it is not an OIDC Authentication Request. `profile`/`email` do not request user authentication by themselves. Never assume an ID token always appears just because the provider is an OIDC-capable OP.

**Solution:** For login, send `scope=openid profile email` along with Code+PKCE and state/nonce per client policy; the RP validates the ID token before creating a session. If `orders.read` permission is needed, configure separate API authorization/audience instead of substituting `profile` for business scopes.

### Scenario B: UserInfo returns a different `sub` but matching email

`sales-dashboard` verifies Alice's ID token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice-742",
  "aud": "sales-dashboard"
}
~~~

These are illustrative claims, not a full ID token JWT. Next, the system fetches UserInfo using an AT, and a cache/proxy returns:

~~~json
{
  "sub": "bob-991",
  "email": "alice@example.test"
}
~~~

**Diagnosis:** The UserInfo data belongs to another subject. A matching email **does not validate** the response. The bug may stem from token/session mixing or a cache key lacking subject/issuer.

**Solution:** The RP must compare UserInfo `sub` strictly against ID token `sub` and **discard the response** when they differ. Fix the UserInfo AT and cache keys, session isolation, issuer binding, safe log correlation, and avoid mapping users solely by email.

### Scenario C: App requests `openid email` and auto-grants employee permissions

An admin app receives:

~~~json
{
  "sub": "external-user-39",
  "email": "manager@company.example.test",
  "email_verified": true
}
~~~

The developer assigns `ROLE_ADMIN` to every email ending in `@company.example.test`.

**Diagnosis:** OIDC `email` only requests the claim and `email_verified` reflects email verification per the OP; **it is not proof of tenant membership/authorization**. If the OP allows external signups or domain emails get reassigned, this logic grants unauthorized privileges.

**Solution:** Use `iss` + `sub` as the external identity key, enforce authoritative HR/directory/tenant/role policies, check account status, and grant permissions via approved mappings. Never elevate privileges from a profile scope/claim.

### Scenario D: User enables background sync and RT leaks

A web SPA requests:

~~~text
scope=openid profile email offline_access
~~~

The OP issues an RT per policy. The SPA stores the RT unprotected; an XSS script steals the RT and uses the token endpoint to obtain new ATs even after Alice closes the browser.

**Diagnosis:** `offline_access` requests access while the user is absent, **but does not make the RT safer**. Initial PKCE at issuance does not stop an attacker from using a stolen RT.

**Solution:** Request `offline_access` only when needed, prefer BFF where suitable, protect RTs with rotation/sender constraints and revocation, bound lifetimes and scopes/audiences, enforce XSS defenses/log redaction, and maintain logout/incident procedures. Do not assume clearing local storage invalidates external RT copies.

### Scenario E: User already logged in, yet operation requires fresh authentication

Alice logged into the OP at 08:00. At 16:00, the RP receives a new ID token via SSO and lets Alice modify sensitive payment details; the app checked only `iat` on the 16:00 token.

**Diagnosis:** `iat` does not reflect when the user last authenticated; the OP may reuse an SSO session. `openid` requests OIDC, not fresh login or MFA.

**Solution:** The RP requests an appropriate `max_age`, verifies `auth_time`, applies step-up/agreed `acr`/`amr` policies, and checks domain authorization before executing the operation. For sensitive actions, never treat "recently issued ID token" as proof of authentication freshness.

## 18. Implementation checklist for `openid` and OIDC scopes

### 18.1. OIDC Authentication Request

1. **Right purpose:** Does the client need end-user authentication or only an OAuth access token for an API?
2. **Right scope:** Does the login request contain exact, case-sensitive `openid` within space-delimited scopes?
3. **Least privilege:** Request `profile`/`email`/`address`/`phone` only with clear justification; avoid requesting all PII by default?
4. **Offline access:** Request `offline_access` only when background access without user presence is needed, with proper consent/policy?
5. **Right OP:** Trusted issuer/discovery/JWKS/token/UserInfo endpoints configured and TLS/issuer verified?
6. **Code flow:** Authorization Code + PKCE S256 enabled, redirect URIs strictly registered, and callback checks `state`?
7. **Nonce/mix-up:** Nonce (when used/required), expected issuer, and transaction binding verified?
8. **Auth freshness:** `max_age`/`auth_time` or `acr` enforced when business flows require recent authentication/assurance?

### 18.2. ID token and UserInfo

9. **ID token:** RP verifies signature/alg/keys, `iss`, `sub`, `aud`, `exp`, `iat`, and `azp`/`nonce`/`auth_time` where applicable?
10. **Token purpose:** RP uses ID token to create a session, never sending the ID token as an AT to APIs?
11. **External identity:** RP keys identity by `(issuer, subject)` instead of email alone?
12. **Pairwise subject:** RP does not assume `sub` is identical across sectors/issuers?
13. **UserInfo:** UserInfo endpoint and AT belong to the right trust context; RP verifies UserInfo `sub` **matches ID token `sub`**?
14. **Claim release:** App tolerates missing profile/email/phone/address claims per contract?
15. **Claim verification:** Distinguishes `email` from `email_verified`, never using contact claims as RBAC/tenant proof?
16. **Claims parameter:** When using `claims`/`essential`, verify OP support and never assume claims are guaranteed?

### 18.3. OAuth API authorization and token lifecycle

17. **Audience:** RS accepts only ATs with its own expected `aud`?
18. **Scope:** `openid` does not grant `orders.read` or admin rights; API enforces granted scopes per action?
19. **Domain ACL:** Even valid tokens face tenant/owner/role/record checks?
20. **Token format:** JWT signature/JWKS or opaque introspection from trusted AS, with expiry/revocation policy?
21. **Refresh:** RT sent only to AS token endpoint; rotation, replay detection, single-flight, and revocation when RTs are issued?
22. **Logout:** RP session, OP session, RT/grant, and unexpired AT handled via distinct mechanisms/SLAs?
23. **Sender constraint:** If using DPoP/mTLS-bound ATs, does RS validate proof/certificate binding beyond scope/audience?

### 18.4. Operations and testing

24. **Secure transport:** HTTPS with valid certificate/hostname checks, no trust-all, no forwarding tokens/secrets to untrusted hosts?
25. **PII minimization:** Consent, scope, retention, encryption, and data access audits for stored personal claims?
26. **Logs:** Never emit raw ID tokens, AT/RT, authorization codes, PKCE verifiers, client secrets, or UserInfo PII into logs/traces?
27. **Negative tests:** Cover missing `openid`, wrong issuer/aud/nonce, UserInfo sub mismatch, email linking, offline consent, and API token confusion?
28. **Positive tests:** Pair negative tests with valid control flows to prove real validation rather than "always 401" from broken JWKS/TLS?

## 19. Self-check questions

**Question 1. Why is `scope=openid` different from `scope=profile`?**

`openid` is the mandatory marker of an **OIDC Authentication Request**. `profile` requests a group of end-user claims and **does not automatically** turn an OAuth request into OIDC. OIDC login requires `openid` along with the proper flow and token validation.

**Question 2. Does `openid` grant `orders.read` on a resource server?**

No. `openid` serves OIDC authentication. API access requires an OAuth access token intended for that resource, granted scopes like `orders.read`, and domain authorization at the RS.

**Question 3. Does requesting `openid profile email` require the ID token to contain `name` and `email`?**

No. Those scopes request claim groups; data may be returned via UserInfo or the ID token depending on OP/flow/consent, and may be omitted. The RP must handle missing claims per contract.

**Question 4. To identify which user logged in, should you use `email` or `iss` + `sub`?**

Prefer **`(iss, sub)`** after verifying the ID token. Emails can change or collide across issuers; `email_verified` does not make email an immutable identifier.

**Question 5. A UserInfo Response has a different `sub` from the ID token, yet the same email. May it be used?**

No. The RP must reject using the UserInfo Response if `sub` does not match the session's ID token `sub` exactly.

**Question 6. Does `scope=openid offline_access` guarantee receiving a refresh token?**

No. The OP/AS still applies consent, client registration, grant/response type, and security policy. RTs have independent lifetimes, rotation/sender constraints, and revocation.

**Question 7. When an ID token contains `email_verified=true`, may an employee or admin role be auto-assigned?**

No. That indicates email verification per the OP, not company/domain permissions. RBAC/tenancy requires an authoritative source and approved authorization policy.

**Question 8. What does `max_age` do?**

It specifies the maximum age of end-user authentication. The RP must check `auth_time`/appropriate OIDC semantics rather than treating the ID token's `iat` as when the user just logged in.

**Question 9. If `iat` was just updated, is it certain the user just completed MFA?**

No. The ID token may have been issued from an older SSO session. Ensuring MFA/freshness requires an assurance contract (`acr`/`amr`) and `auth_time`/`max_age`, depending on the system.

**Question 10. Can an OIDC ID token be sent as a bearer token to an API just because it is also a validly signed JWT?**

No. The ID token's `aud` is the RP/client, not the API. The RS must require an OAuth AT with the right purpose, issuer, audience, scope, time, and ACL.

**Question 11. When `scopes_supported` includes `email`, does every user definitely have an email?**

No. That is merely capability metadata; the OP may lack the data or withhold it due to consent/policy. The RP must handle missing claims.

**Question 12. What does a pairwise `sub` mean?**

The OP can generate different `sub` values across clients/sector identifiers to reduce cross-RP correlation. RPs must not merge identities across sectors merely by guessing from `sub` or email.

**Question 13. Why must an RS verify `aud` even if both the ID token and AT are issued by the same OP?**

One issuer can mint tokens for many recipients. `aud` prevents a token intended for UserInfo/client/API A from being accepted at API B, mitigating token-substitution and confused-deputy risks.

**Question 14. Does the `claims` request parameter force the OP to supply `email` even if the user declines?**

No. `claims`/`essential` express a client request; the OP must still enforce data availability, consent, and policy. The client must inspect actual results and handle errors/missing claims properly.

**Question 15. Does every use of `openid` force the end-user to re-enter their password?**

No. The OP may reuse an authenticated session; if freshness/step-up is needed, the RP must specify and verify `max_age`/`auth_time` or a dedicated assurance policy.

## 20. Standard references

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): Authentication Request, `openid` scope, Standard Claims, `claims`, ID token, UserInfo, offline access, and validation rules.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): `.well-known/openid-configuration`, issuer, JWKS, `scopes_supported`, `claims_supported`, and endpoint metadata.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `scope` syntax/semantics, authorization grants, client/AS/RS roles, access/refresh tokens.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE `S256` for Authorization Code Flow.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security BCP, preventing token replay, refresh rotation, avoiding ROPC/implicit.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, `iat`, and JWT claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): token type/algorithm/key confusion and JWT validation guidance.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): distinguishing JWT OAuth ATs from OIDC ID tokens by token profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): constraining resource/audience when requesting ATs.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): requesting tokens for another resource/actor per AS authorization.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking RTs/ATs and grants per policy.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html) and [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): distinguishing OP/RP logout from token revocation.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): OIDC login, client registration, OidcUser, and ID token validation.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): authorized client management and outbound ATs.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer/JWKS, audience, and scope validation.

**Key takeaway:** **`openid` is the mandatory scope informing the OpenID Provider that the client is requesting OIDC authentication.** Scopes `profile`, `email`, `address`, and `phone` merely request user claim groups; `offline_access` requests access when the user is absent without guaranteeing an RT. The **ID token** is verified by the RP to identify the end-user via **`iss` + `sub`**, while **UserInfo** must return a `sub` matching the ID token and may omit requested claims. The **access token** serves OAuth resource authorization with its own audience/scope/ACLs; never use an ID token or `openid` to bypass API permissions. Secure implementation requires Code+PKCE, expected issuer, state/nonce/ID-token validation, consent and data minimization, authentication freshness, token lifecycle management, and resource-server permission checks.
