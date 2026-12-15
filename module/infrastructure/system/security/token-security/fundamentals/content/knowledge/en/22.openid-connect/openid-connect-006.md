# Authentication request in OpenID Connect

A web application has a **"Sign in with organization account"** button. When the user clicks it, the application should not collect a password and authenticate on the identity provider's behalf. Instead, it redirects the browser to the **OpenID Provider (OP)** using an **OpenID Connect Authentication Request**. This request tells the OP *which application is requesting sign-in, at what level the user needs to be authenticated, where to return the result, and which response belongs to the exact initiated session*.

For instance, `shop-web` opens a URL at `https://login.example.test/authorize` with `scope=openid`, `response_type=code`, `client_id=shop-web`, `redirect_uri`, `state`, `nonce`, and PKCE `code_challenge`. If successful, the OP returns an **authorization code** for the backend/client to exchange for an **ID token** and other tokens per policy. If the user cancels, the session expires, or the request is invalid, the OP returns an **appropriate error** rather than creating a fake login session.

In the **OpenID Connect** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, this lesson focuses on **constructing, sending, validating, and handling Authentication Requests** within the OAuth 2.0/OIDC trust model. Related topics include JWT and opaque tokens, access tokens and refresh tokens, token claims, issuer, audience, scope, validation, storage, revocation, and preventing theft/replay.

> **Core point:** **An Authentication Request is a request for authentication**, not proof that the user has logged in. Only after the RP validates the authorization response, exchanges the code properly, and **verifies the ID token** per OIDC may the RP establish a login session. Access tokens meant for APIs must be verified separately at the resource server.

## 1. Context: what does OIDC add to OAuth 2.0?

OAuth 2.0 is primarily a **resource access authorization** framework. OpenID Connect (OIDC) builds on OAuth 2.0 to provide an **identity authentication** layer: the client learns that the OP authenticated an End-User, when, and under which method/assurance level within the released claims.

| Concept | Role in OIDC/OAuth | Example |
| --- | --- | --- |
| **End-User** | User being authenticated at the OP | `user-123` |
| **Relying Party (RP)** | OAuth client consuming the authentication result from the OP | `shop-web` |
| **OpenID Provider (OP)** | Authorization server supporting OIDC, authenticating users and issuing ID tokens | `https://login.example.test` |
| **Authorization endpoint** | Where the browser is redirected to start an Authentication Request | `/authorize` |
| **Token endpoint** | Where the client exchanges an authorization code for tokens | `/token` |
| **UserInfo endpoint** | Flow/scope-dependent endpoint to fetch additional user claims | `/userinfo` |
| **Resource server (RS)** | API accepting access tokens per audience/scope | `orders-api` |

In OIDC, the RP typically uses an **ID token**, a JWT carrying claims describing the authentication event and subject. **An ID token is not an access token** and usually sets `aud` to the **RP's `client_id`**; whereas an access token intended for an RS/API must carry the right audience and permissions per the AS/RS contract.

### 1.1. How does an Authentication Request differ from a plain OAuth Authorization Request?

On the wire, both usually begin with a redirect to the **authorization endpoint**. For OIDC, however, the request must include **`openid` in `scope`** to request OIDC processing, and may include authentication-specific parameters such as:

- `nonce` to bind the ID token to the initial request.
- `prompt` to require/limit interactive login, consent, or account selection.
- `max_age` to bound the age of the last authentication.
- `acr_values` to suggest/request an authentication context class.
- `login_hint`, `id_token_hint`, `claims`, and UI options.

**`scope=openid` does not grant business API permissions.** It requests an OIDC Authentication Request and enables the RP to receive an ID token per the corresponding flow. Scopes `profile`/`email` request identity claims to the extent supported/allowed by the OP; scopes like `orders:read` carry API meaning only if defined and granted by AS/RS policy.

## 2. Where is the Authentication Request sent?

In **OIDC Authorization Code Flow**, the RP creates an authorization transaction, then redirects the browser to the authorization endpoint configured/discovered from a trusted OP:

```mermaid
sequenceDiagram
    actor U as End-User
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant API as Resource Server

    U->>RP: Select Sign in
    RP->>RP: Generate state, nonce, PKCE verifier/challenge
    RP-->>B: 302 to OP /authorize (Authentication Request)
    B->>OP: response_type=code, scope=openid, client_id, redirect_uri...
    OP->>OP: Verify client, redirect URI, request, login, policy
    OP->>U: Sign-in/consent when needed
    alt Success
        OP-->>B: Redirect callback?code=...&state=...
        B->>RP: Authorization response
        RP->>RP: Check state and issuer response per profile
        RP->>OP: POST /token: code + code_verifier + client auth if needed
        OP-->>RP: ID token + access token (and refresh per policy)
        RP->>RP: Verify ID token: iss, aud, exp, nonce if sent...
        RP-->>U: Establish valid login session
        RP->>API: Call API with right-audience/scope access token if needed
    else Denied or error
        OP-->>B: Error response to valid redirect URI
        B->>RP: error + state
        RP->>RP: Check correlation and handle error; do not call /token
    end
```

**The authorization code travels via the browser; the ID token and access token in code flow are typically received at the token endpoint.** A browser callback containing a code is insufficient to know who the user is. The RP itself must exchange the code and verify the ID token; the RS checks access tokens independently.

### 2.1. Is the RP a public or confidential client?

A **server-side web app/BFF** can be a **confidential client** if it can protect credentials for the token endpoint. An **SPA or mobile/native app** is typically a **public client** and cannot safely keep a `client_secret` embedded in JavaScript/binaries.

In both cases, Authorization Code Flow + **PKCE** is the right choice for modern protection. Confidential clients must also authenticate at the token endpoint if registration requires it. **`client_id` is sent publicly in the request**, not as a secret; knowing `client_id` does not prove the caller is the legitimate application.

## 3. Key parameters of an OIDC Authentication Request

A standard request combines inherited OAuth 2.0 parameters with OIDC extensions.

| Parameter | Requirement level in code flow | Meaning | Security note |
| --- | --- | --- | --- |
| `scope` | **Required**, contains `openid` | Activates OIDC; may include `profile`/`email` or API scopes | Never infer API permissions from requested scopes |
| `response_type` | **Required** | For code flow, `code` | Never fall back to implicit/hybrid without policy |
| `client_id` | **Required** | Identifies RP registration at OP | Public identifier, not proof of authentication |
| `redirect_uri` | **Required in OIDC Authentication Request** | Target where OP returns authorization response | Must match registered URI per profile |
| `state` | Optional in OIDC syntax yet **strongly recommended** | Binds response to transaction/session, prevents login CSRF/mix-up | CSPRNG, session-bound, one-time, no token leaks |
| `nonce` | **Optional in code flow**; required in OIDC flows returning ID token directly from authorization endpoint per profile | Binds ID token to Authentication Request, prevents replay/injection | If sent, OP reflects it in ID token and RP must match it |
| `response_mode` | Optional | Format/delivery mechanism for authorization response | Must be compatible with flow and RP config |
| `display` | Optional | UI presentation hint, e.g. `page`/`popup` | Not a security mechanism |
| `prompt` | Optional | Requires interaction or non-interaction | `none` must not be combined with other prompt values |
| `max_age` | Optional | Maximum seconds since last active authentication | OP must enforce auth freshness; ID token must carry `auth_time` when used |
| `ui_locales` | Optional | Preferred OP UI languages per BCP 47 | Preference only; never trust for authorization |
| `id_token_hint` | Optional | Previously issued ID token as hint to OP | Not proof the user just authenticated |
| `login_hint` | Optional | Hint of account/identifier attempting sign-in | May contain PII, proves no identity |
| `acr_values` | Optional | Preferred Authentication Context Class References | RP must verify actual `acr`, not treat request as fulfilled |
| `claims` | Optional, when supported by OP | Requests extra claims in ID token/UserInfo, optionally `essential` | Not every requested claim is guaranteed |
| `claims_locales` | Optional | Preferred languages for claim text | Does not decide permissions |

Parameters `request` or `request_uri` can be used with **Request Objects (JAR)** or **Pushed Authorization Requests (PAR)** per profile. They **must never be blindly accepted as arbitrary paths to attacker-specified JSON**.

### 3.1. Learning objective: understanding parameter groups

- **Identification and routing:** `client_id`, `redirect_uri`, `response_type`, `scope`.
- **Flow binding and anti-tampering:** `state`, `nonce`, PKCE `code_challenge`/`code_challenge_method`.
- **Experience/authentication requirements:** `prompt`, `max_age`, `acr_values`, `login_hint`, `display`.
- **Claim requests:** `claims`, `claims_locales`, `ui_locales`.
- **Protecting request contents:** Request Object, PAR, metadata/registration.

Do not treat every parameter as optional "for the OP to guess". A secure Authentication Request explicitly defines **issuer, endpoints, client registration, redirect URI, flow, scope, state, and PKCE**.

## 4. Example Authentication Request with Authorization Code + PKCE

Assume:

```text
Issuer/OP:      https://login.example.test
Client ID:      shop-web
Redirect URI:   https://app.example.test/oidc/callback
Scopes:         openid profile email
Response type:  code
PKCE method:    S256
```

The RP generates random values for `state`/`nonce` and a PKCE `code_verifier`, then computes `code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))` without padding per RFC 7636.

Illustrative HTTP redirect (URL wrapped across lines for readability; **do not copy line breaks literally into an HTTP request**):

```http
HTTP/1.1 302 Found
Location: https://login.example.test/authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&scope=openid%20profile%20email&state=<random-state>&nonce=<random-nonce>&code_challenge=<s256-challenge>&code_challenge_method=S256
Cache-Control: no-store
```

In this request:

1. `response_type=code` requests an **authorization code**, not returning an access token straight to the browser.
2. `scope` contains `openid`, making this an **OIDC Authentication Request**.
3. `client_id` identifies the registration checked by the OP, not a secret.
4. `redirect_uri` must match registration, never taken from user-supplied query inputs.
5. `state` links the callback to the current authorization transaction.
6. `nonce`, if sent by the RP, must be matched against the `nonce` claim in the ID token per OIDC.
7. `code_challenge` stops a thief who steals the authorization code from exchanging it without `code_verifier`.

**Never send `code_verifier` in the authorization URL.** The client keeps it for `POST /token`. Never place passwords, refresh tokens, client secrets, or active ID tokens into URLs to "help the OP sign in faster".

### 4.1. Must `scope` always be `openid profile email`?

No. Only **`openid`** is essential to get OIDC semantics. Additional scopes depend on need:

| Example scope | Requested info/permission | What must not be inferred |
| --- | --- | --- |
| `openid` | Identity authentication and ID token per flow | Grants no permission to read orders API |
| `profile` | Standard profile claims if OP releases them | Does not guarantee all profile claims are present |
| `email` | Email/email_verified claims when granted | Email is not a stable identifier replacing `iss+sub` |
| `phone` | Phone number claims when granted | Does not guarantee phone is verified |
| `address` | Address claim when granted | Does not guarantee data is fresh or trustworthy |
| `offline_access` | Requests offline access per OP policy | Does not guarantee a refresh token |
| `orders:read` | System-specific API scope, if defined by AS | Does not automatically grant access to all orders |

**Requested scope is an ask; granted scope is reality.** For APIs, the RS still verifies the access token has its `aud` and resource scopes/permissions.

## 5. `state`: binding the authorization response to the right session

A syntactically valid callback might look like:

```text
https://app.example.test/oidc/callback?code=abc...&state=s91...
```

Yet if the RP does not know **which browser session** or **which selected AS** that request belongs to, an attacker can attempt to inject another session's authorization response into the victim's session (*login CSRF*, *session swapping*, or *response injection*).

### 5.1. Using `state` properly

The RP should store an authorization transaction:

```text
OIDCTransaction {
    transaction_id,
    session_binding,
    state_random_or_digest,
    nonce_random_or_digest,
    pkce_verifier_reference,
    expected_issuer,
    expected_client_id,
    registered_redirect_uri,
    expected_response_mode,
    request_started_at,
    expires_at,
    consumed_at
}
```

**`state` needs an unpredictable CSPRNG value**, short lifetime, user-agent/session binding, and single-use handling. On callback:

1. Extract **exactly one** `state` from the response; reject duplicate/ambiguous parameters.
2. Match exactly against an active transaction for the corresponding browser/session.
3. Verify the **issuer/OP** that the transaction was created for.
4. Atomically mark the transaction consumed when processing per policy.
5. On success: exchange the code only after correlation passes; on error: handle safely without **creating a login session**.

**Never use `state` as a long-lived API secret.** Avoid placing access tokens, refresh tokens, passwords, or plaintext PII inside state. Callback queries can be logged or leaked via `Referer` if uncontrolled.

### 5.2. Can PKCE replace `state`?

PKCE primarily binds the **authorization code** to the client that created the code challenge. Some profiles/implementations combine measures to mitigate CSRF, yet for OIDC applications with multiple sessions and multiple OPs, **using session-bound state is clear and easy to verify**. Never drop state merely because "we already use PKCE" without proving how responses bind to sessions/issuers under your threat model.

### 5.3. Validate error callbacks too

A callback with `error=access_denied` is still **front-channel input**. If an attacker opens:

```text
/oidc/callback?error=access_denied&state=fake
```

The RP must not treat this as a genuine session event and delete accounts or log users out. **Verify state/correlation before acting**, not only on the code branch.

## 6. `nonce`: linking the ID token to the Authentication Request

`nonce` is an RP-generated value binding an ID token to a specific Authentication Request, limiting replay/token injection. In **plain Authorization Code Flow**, nonce is **optional in OIDC Core syntax** yet recommended when appropriate. In OIDC flows returning **an ID token directly from the authorization endpoint** (implicit/hybrid per profile), `nonce` is mandatory.

When the RP sends:

```text
nonce=rp-generated-random-nonce
```

and the OP returns an ID token with:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "exp": 1893456900,
  "iat": 1893456000,
  "nonce": "rp-generated-random-nonce"
}
```

The RP must **verify the `nonce` claim matches the transaction's value**, alongside signature, issuer, audience, expiry, and profile conditions. If nonce is missing/wrong when sent by the RP, never skip the check.

| Mechanism | Primary protection | Verification step | Does not replace |
| --- | --- | --- | --- |
| `state` | Correlates authorization response with initiated session | Front-channel callback | ID token verification, API permissions |
| `nonce` | Correlates ID token with Authentication Request | ID token validation | `state`/PKCE in all threat models |
| **PKCE** | Proves party exchanging code holds `code_verifier` | Token endpoint | Token validation and login policy |
| **Client authentication** | Authenticates confidential client at AS/token endpoint | Token request | User permissions or API permissions |

**Distinguish clearly:** an ID token with a matching `nonce` yet wrong `aud` is still rejected. An authorization callback with matching `state` whose code was stolen still relies on PKCE/token endpoint checks. These layers complement rather than merge into one.

## 7. `prompt`: requesting or restricting interaction

OIDC Core defines common `prompt` values:

| Value | Goal | Key point |
| --- | --- | --- |
| `none` | OP **must not show interactive UI** to the user | If silent completion fails, must return an appropriate OIDC error |
| `login` | Requests OP to re-authenticate user | Does not prove MFA was used; verify actual authentication result |
| `consent` | Requests OP to present consent when applicable | Consent follows OP policy; does not self-grant extra permissions |
| `select_account` | Requests OP to let user pick an account | Not an independent identity verification mechanism |

`prompt` can be a space-delimited list where supported. However, **`none` must not appear with other values**; for example, `prompt=none login` is a contradictory request.

### 7.1. `prompt=none`

The client wants to check login without showing a screen to the user:

```text
response_type=code
scope=openid
prompt=none
state=<correlation>
nonce=<nonce>
```

If the OP has no eligible login session, or needs consent/account selection, it cannot finish silently and may return:

- `login_required`: login/reauthentication required.
- `consent_required`: consent must be obtained.
- `account_selection_required`: user must select an account.
- `interaction_required`: other interaction needed.

The RP must check correlation and **stop silent retries** or guide the user into a valid interactive flow. Never loop `prompt=none` infinitely, and never assume an error means the user logged out on all devices.

**Modern limitation:** silent login via iframes/cross-site cookies can fail because browsers block third-party cookies or enforce privacy partitioning. `prompt=none` does not force browsers to send cookies. Design fallbacks around real OPs and browsers rather than stripping SameSite/CSRF protections to work around failures.

### 7.2. Does `prompt=login` replace strong authentication?

It asks the OP to perform re-login per profile semantics, **but does not guarantee** sufficient assurance for wire transfers or highly sensitive edits. For flows needing step-up, the RP must inspect **`auth_time`, `acr`, `amr`**, OP policy, and the current outcome.

### 7.3. `prompt=consent` differs from `scope`

`prompt=consent` requests **UI interaction/permission prompting**, not a scope. If the RP asks for `orders:read`, the OP still decides whether to allow that scope per client registration, user/grant, and resource policy. Hiding consent or the user clicking Allow never bypasses API boundaries.

## 8. `max_age` and `auth_time`: authentication freshness

**`max_age`** expresses the **maximum number of seconds since the user last actively authenticated at the OP** that the RP accepts. For instance, a general info page might accept a session from hours ago, whereas changing payment methods may require fresh authentication.

Authentication Request:

```text
max_age=300
```

Meaning: the RP does not want to rely on an active authentication **older than 300 seconds**. When `max_age` is requested, **the ID token must contain `auth_time`** per OIDC Core. The RP compares against current time, factoring in bounded clock skew and risk policy.

Example:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "iat": 1893456000,
  "exp": 1893456900,
  "auth_time": 1893455940,
  "nonce": "rp-generated-random-nonce"
}
```

If the RP receives the token at `1893456000` with `auth_time=1893455940`, the last active authentication was 60 seconds ago; `max_age=300` can pass if all other checks pass.

### 8.1. `max_age=0`

OIDC defines `max_age=0` as requiring reauthentication, equivalent in effect to `prompt=login` from the OP request perspective. `max_age`'s advantage is that it also yields the **`auth_time` claim for the RP to verify freshness**, instead of blindly trusting that sending a request parameter worked.

**Never use `iat` instead of `auth_time`.** `iat` is ID token issuance time; an OP can mint a new token from an old login session. A freshly minted token does not prove the user just reauthenticated.

### 8.2. Checking freshness at the RP

```text
requiredMaxAge = 300 seconds
now = RP.currentTime()
authTime = verifiedIdToken.auth_time

if authTime missing:
    reject when max_age was requested

if now - authTime > requiredMaxAge + allowedClockTolerance:
    reject or require step-up/re-authentication
```

This calculation is pseudocode; real policy accounts for authentication timestamp, token receipt time, clock skew, and operation security requirements. **Never accept an anomalously future `auth_time`** or a token with a bad signature/issuer simply because numeric timestamps fit.

## 9. `acr_values`, `acr`, and `amr`: authentication level and methods

Three easily confused concepts:

| Component | Where found? | Meaning |
| --- | --- | --- |
| `acr_values` | Authentication Request | List of **preferred** Authentication Context Class References, in preference order |
| `acr` | ID token | Actual Authentication Context Class Reference reported by OP for the event |
| `amr` | ID token | Authentication Methods References: methods used in authentication, e.g., password or OTP per registry/provider |

Example request:

```text
acr_values=urn:example:loa:high urn:example:loa:medium
```

These are **system-defined illustrative values**, not universal built-in levels across all OPs. The OP treats them as **preferences**, not a promise to satisfy the first value. For actions requiring mandatory assurance, the RP must verify **`acr` in the ID token** or use profiles/`claims` supported by the OP; if unsatisfied, deny the action or trigger step-up.

Example:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "exp": 1893456900,
  "iat": 1893456000,
  "acr": "urn:example:loa:medium",
  "amr": ["pwd", "otp"]
}
```

**Do not equate `amr` containing `otp` with high `acr` across every organization.** Assurance level depends on OP registration, method semantics, and policy. If an RP needs strong authentication, it must know how its OP defines `acr`/`amr`.

### 9.1. Does `acr_values` increase API permissions?

No. Authentication assurance and authorization are two separate layers:

```text
Did user authenticate strongly enough? -> OP, acr/amr/auth_time
Does token have API permission?         -> AS/RS, aud/scope/permissions
May user act on this object?           -> RS, owner/tenant/business rules
```

Even if the ID token carries `acr=high`, the RP still cannot turn it into an access token with `aud=payments-api` and scope `payments:refund`. The API must verify its access token and resource policies independently.

## 10. `login_hint`, `id_token_hint`, and account-selection experience

### 10.1. `login_hint`

`login_hint` can carry an email, phone number, or identifier for the OP to pre-fill or suggest an account. It exists solely to **reduce typing**:

```text
login_hint=user%40example.test
```

**Never treat `login_hint` as proof the user owns that email.** An attacker can edit the URL and send someone else's `login_hint`. The OP must execute normal authentication/authorization.

Because URLs can enter logs, traces, or history, **limit PII in query strings**. Consider PAR/JAR or suitable login flows to reduce exposure per your threat model.

### 10.2. `id_token_hint`

An RP may send a previously OP-issued ID token to **hint the session/subject** when requesting new authentication, particularly in specialized OIDC flows. The OP handles it per spec/profile and policy, never treating arbitrary browser-submitted values as new login authority.

Never use `id_token_hint` as an access token, refresh token, or bypass for authentication. If the token is expired, tampered with, or has wrong issuer/audience, the OP must follow profile rules rather than "trusting it because it looks like a JWT".

### 10.3. `display` and `ui_locales`

`display=page`, `display=popup`, or defined modes help the OP pick an appropriate UI. `ui_locales=vi en` prefers Vietnamese then English per localization syntax. Neither **alters** authentication, consent, grants, or token validation.

## 11. `claims` parameter: requesting granular information

When the OP supports `claims`, the RP can request specific claims in the ID token or UserInfo. Illustrative JSON **before URL-encoding**:

```json
{
  "id_token": {
    "auth_time": {"essential": true},
    "acr": {
      "essential": true,
      "values": ["urn:example:loa:high"]
    }
  },
  "userinfo": {
    "email": {"essential": true},
    "email_verified": null
  }
}
```

`essential` parameters carry special meaning in OIDC claims requests, yet **the client must still verify the actual response**. Never assume the OP will definitely return the claim or exact value just because the RP wrote `essential: true`. Some OPs may not support the claims parameter or cannot satisfy it; behavior follows spec/profile and policy. For operations requiring strict assurance, the RP must **fail closed** when required claims are missing.

### 11.1. ID token claims vs UserInfo claims

The ID token is authentication proof signed/protected by the OP and verified by the RP. The UserInfo endpoint returns extra claims, usually called with a **UserInfo-appropriate access token**; the RP must check that `sub` in the UserInfo response **matches `sub` from the verified ID token exactly**, preventing data from two different people from mixing.

**Never use email as the primary identity key.** Emails can change, be unverified, or be reused. In OIDC, the trustworthy identifier for a subject under an issuer is the **`(iss, sub)` pair**, while public/pairwise subject type depends on OP registration and policy.

### 11.2. When should you avoid `claims`?

If the app only needs standard sign-in, `scope=openid` and essential profile claims may suffice. Asking for excessive personal data increases privacy, consent, and storage risks. **Data minimization** applies to first-party and third-party RPs alike.

## 12. OIDC Discovery and client registration before building requests

A well-built RP does not hardcode arbitrary URLs received from the browser. OPs typically publish **OpenID Provider Configuration** via OIDC Discovery.

Example metadata address:

```text
https://login.example.test/.well-known/openid-configuration
```

Illustrative **abbreviated** metadata:

```json
{
  "issuer": "https://login.example.test",
  "authorization_endpoint": "https://login.example.test/authorize",
  "token_endpoint": "https://login.example.test/token",
  "jwks_uri": "https://login.example.test/keys",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "scopes_supported": ["openid", "profile", "email"]
}
```

This is an incomplete example of real OP metadata. The RP must select the OP from a **configured or reliably selected trusted issuer**, verify metadata matches the issuer, and enforce HTTPS/JWKS/algorithm allowlists; never read `issuer`, `jwks_uri`, or token endpoint from an untrusted callback query.

### 12.1. What does client registration contain?

| Registration metadata | Function | Relation to Authentication Request |
| --- | --- | --- |
| `client_id` | RP identifier | Included in the request |
| `redirect_uris` | Valid callbacks | `redirect_uri` must match |
| `response_types` | Allowed response types | E.g., `code` only |
| `grant_types` | Grants client may use | `authorization_code` for code flow |
| `token_endpoint_auth_method` | How confidential client proves identity | Never send client secret in auth request |
| `application_type` / subject type | Web/native app, public/pairwise subject per profile | Affects redirects and `sub` usage |
| Scope/resource policy | Permitted permissions | Does not auto-grant every scope client requests |

**First-party does not mean confidential.** An official SPA is still public; a partner backend can be confidential. Both need accurate registration, redirect URIs, and token/audience policies.

### 12.2. Exact redirect URI matching

For a web RP:

```text
Registered:
  https://app.example.test/oidc/callback

Accept:
  https://app.example.test/oidc/callback

Reject:
  https://app.example.test.evil.net/oidc/callback
  http://app.example.test/oidc/callback
  https://evil.example.net/callback
  https://app.example.test/oidc/callback/another
```

The OP must enforce registration/profile rules, avoiding prefix matching or wildcard hosts. Native apps have specific loopback port exceptions per RFC 8252; **never turn those exceptions into rules for web callbacks**.

**When `client_id` or `redirect_uri` is invalid, the OP must not redirect the browser to an untrusted URI just to report an error.** When client/redirect are valid yet the user declines or scope is invalid, the OP can return an error response to the verified URI.

## 13. Protecting Authentication Requests with PAR, JAR, and other profiles

### 13.1. Risks of passing all parameters via URL

Authorization URLs can appear in browser history, access logs, analytics, or referers unless protected. An attacker can also try modifying parameters as the request passes through the user-agent, such as `scope`, `prompt`, or `login_hint`.

**TLS protects transit**, yet does not stop users or untrusted client-side scripts/components from viewing or tampering with URLs. The AS must validate request parameters against registration and policy, **never trusting query params merely because they arrived over HTTPS**.

### 13.2. Pushed Authorization Requests (PAR, RFC 9126)

With **PAR**, the client sends authorization parameters to the AS's **PAR endpoint** over a protected back-channel; the AS returns a short-lived `request_uri` handle. The browser only needs to navigate to the authorization endpoint with `client_id` and `request_uri`.

```mermaid
sequenceDiagram
    participant RP as Relying Party
    participant OP as OP / Authorization Server
    participant B as Browser

    RP->>OP: POST PAR endpoint with Authentication Request parameters
    OP->>OP: Verify client, redirect_uri, request policy
    OP-->>RP: request_uri handle + expires_in
    RP-->>B: Redirect /authorize?client_id=...&request_uri=...
    B->>OP: Authorization request referencing request_uri
    OP->>OP: Resolve request_uri matching client, expiry, and policy
    OP-->>B: Login/consent, then callback code or error
```

PAR reduces sensitive parameters in browser URLs and limits certain tampering vectors, **yet does not replace** state, nonce, PKCE, redirect registration, client/grant policy, or ID token validation. `request_uri` is an expiring handle and should not be reused arbitrarily by the RP.

### 13.3. JWT-Secured Authorization Request (JAR, RFC 9101)

**JAR** packages authorization parameters into a **Request Object JWT** integrity-protected per profile. This lets the OP confirm whether parameters were altered and which RP sent them when signatures are verified.

However:

- A Request Object JWT **is not an ID token** and not an OAuth access token.
- The OP must verify issuer/audience, signature/algorithm, lifetime, and client binding per profile.
- Never trust key URLs supplied by the client inside the JWT header; use trust anchors/registration.
- Even a validly signed Request Object might **not be permitted** to request that scope or redirect URI.

PAR and JAR can be combined or mandated in high-assurance security profiles. **Do not assume every OP supports them**; check AS discovery/registration and contracts.

### 13.4. Response Mode and JARM

`response_mode` decides how the authorization response is delivered, including:

- **Query GET**: normal choice for code flow.
- **Form POST**: extension delivering the response via an HTML form POST to the callback.
- **JARM (RFC 9102)**: JWT-protected response profile when supported by AS/client, not a default feature of every Authentication Request.

If the callback uses cross-site `form_post`, RP cookies with `SameSite=Lax` generally **are not sent on cross-site POSTs**; design session correlation/CSRF accordingly. **Never drop state checks** to work around missing cookies.

## 14. Java pseudocode: RP building an Authentication Request

Below is **Java-like pseudocode**, not using Spring Security or a specific OIDC SDK API. Its goal is to highlight **trusted data sources** and authorization transaction persistence. In real applications, prefer a vetted OIDC client library.

```java
URI beginOidcLogin(BrowserSession session) {
    // 1. Read from verified configuration / discovery.
    OpenIdProvider op = providers.requireTrustedIssuer(
        "https://login.example.test"
    );
    RegisteredOidcClient client = clients.requireRegistered("shop-web");

    // 2. Generate random state/nonce and PKCE verifier for ONE flow.
    String state = secureRandom.urlSafeRandom(32);
    String nonce = secureRandom.urlSafeRandom(32);
    String codeVerifier = pkce.createVerifier();
    String codeChallenge = pkce.s256Challenge(codeVerifier);

    // 3. Persist context before redirecting browser to OP.
    OidcTransaction tx = new OidcTransaction(
        session.binding(),
        hash(state),
        nonce,
        codeVerifier,
        op.issuer(),
        client.clientId(),
        client.redirectUri(),
        clock.instant().plus(Duration.ofMinutes(5))
    );
    transactions.save(tx);

    // 4. Build URL only from configured endpoint/redirect.
    return uriBuilder.fromTrusted(op.authorizationEndpoint())
        .queryParam("response_type", "code")
        .queryParam("client_id", client.clientId())
        .queryParam("redirect_uri", client.redirectUri())
        .queryParam("scope", "openid profile email")
        .queryParam("state", state)
        .queryParam("nonce", nonce)
        .queryParam("code_challenge", codeChallenge)
        .queryParam("code_challenge_method", "S256")
        .buildWithCorrectEncoding();
}
```

### 14.1. Mandatory implementation conditions

- `providers.requireTrustedIssuer` must not discover arbitrary browser-requested issuers; use allowlist/selection logic defending against SSRF/metadata poisoning.
- `secureRandom.urlSafeRandom(32)` means drawing **32 strong random bytes** encoded safely for URLs; never use timestamps/Math.random/usernames as state/nonce.
- `hash(state)` is one way to store state for matching without retaining plaintext; enforce exact comparison and anti-guessing.
- Transactions must bind to the exact user-agent/browser session and remain short-lived; clean up on success/error/expiry.
- `client.redirectUri()` comes from registration, never from query `next=...` or an untrusted Host header.
- `buildWithCorrectEncoding` represents a standard URI builder avoiding ambiguous concatenation or double-encoding.
- With PAR/JAR, request construction changes per profile yet **state, nonce, client/redirect binding, and PKCE remain essential**.

### 14.2. Why not take the full URL from the frontend?

A flawed design:

```java
// WRONG: browser request decides OP and redirect.
String issuer = request.query("issuer");
String redirectUri = request.query("redirect_uri");
return redirect(issuer + "/authorize?redirect_uri=" + redirectUri);
```

An attacker can send users to a fake OP, another callback, or URLs with dangerous parameters. If a product genuinely lets users pick an organization IdP, use a controlled discovery and trust-bootstrap process, issuer binding, and exact redirect validation—never accept arbitrary URLs.

## 15. Java pseudocode: handling the callback and verifying the ID token

After the OP returns an authorization response, the RP must distinguish success/error:

```java
LoginResult oidcCallback(CallbackRequest callback) {
    callbackPolicy.rejectDuplicateOrAmbiguousParameters(callback);
    callbackPolicy.requireExpectedResponseMode(callback);

    String returnedState = callback.requireSingle("state");
    OidcTransaction tx = transactions.requireMatchingActive(
        callback.browserSessionBinding(),
        returnedState
    );
    if (tx.expired(clock.instant()) || tx.consumed()) {
        throw invalidCallback("Unknown or expired transaction");
    }

    // If profile requires issuer identification (RFC 9207),
    // verify callback iss before using code/token endpoint.
    issuerBinding.requireExpectedIfConfigured(
        callback.optionalSingle("iss"), tx.expectedIssuer()
    );

    boolean hasError = callback.hasSingle("error");
    boolean hasCode = callback.hasSingle("code");
    if (hasError == hasCode) {
        throw invalidCallback("Expected exactly one of error or code");
    }

    // Prevent two concurrent callbacks from using the same transaction.
    transactions.consumeOnce(tx.id());

    if (hasError) {
        return LoginResult.deniedOrFailed(
            safeMessages.forOAuthError(callback.requireSingle("error"))
        );
    }

    TokenResponse response = tokenClient.exchangeAuthorizationCode(
        tx.expectedIssuer(),
        callback.requireSingle("code"),
        tx.clientId(),
        tx.registeredRedirectUri(),
        tx.codeVerifier()
    );

    // Validator must use trusted issuer/JWKS/alg allowlist,
    // verify signature, iss, aud, exp, iat, and sent nonce.
    VerifiedIdToken idToken = idTokenVerifier.verify(
        response.idToken(),
        tx.expectedIssuer(),
        tx.clientId(),
        tx.nonce()
    );
    if (tx.requestedMaxAge().isPresent()) {
        authFreshness.requireSatisfied(
            idToken.authTime(), tx.requestedMaxAge().get()
        );
    }

    // Session identity comes from verified ID token,
    // never from code, URL, or client-asserted email.
    UserIdentity identity = new UserIdentity(
        idToken.issuer(),
        idToken.subject()
    );
    return sessions.createLoggedInSession(identity);
}
```

This snippet illustrates **verification order** only:

1. A valid authorization response for code flow must have **exactly one success/code or error path** per contract, never both at once.
2. Session-bound `state` and transaction are checked before handling errors or sending code to the token endpoint.
3. If issuer identification is supported/required, `iss` must be compared against the **OP chosen at initiation**; never use callback `iss` to select a new endpoint.
4. Code is exchanged **once**, using the exact transaction's `code_verifier` and client authentication if confidential.
5. RP validates the ID token per OIDC Core: signature, issuer, audience, expiry, issued-at/nonce, and other profile claims/constraints. For multi-audience ID tokens, check `azp` per OIDC rules.
6. `auth_time` must be verified if the RP requested `max_age` or the profile requires freshness.
7. If UserInfo is needed, UserInfo `sub` must **equal** ID token `sub`.
8. Never equate "login succeeded" with "allowed to call every API": access tokens and resource authorization remain independent.

**Do not copy pseudocode as a production implementation.** SSL/TLS handling, redirect/HTTP parsing, retries, token response caching, client assertions, key rotation, replay, and session fixation require concrete security libraries/profiles.

## 16. Verifying the ID token: what proves the user logged in?

An ID token is a JWT issued by an OP per OIDC; **JSON contents from Base64URL decoding are not inherently trustworthy**. The RP must use a validator aligned with the **issuer and client registration**.

### 16.1. Abbreviated ID token payload example

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "exp": 1893456900,
  "iat": 1893456000,
  "auth_time": 1893455940,
  "nonce": "rp-generated-random-nonce",
  "acr": "urn:example:loa:medium",
  "amr": ["pwd", "otp"]
}
```

This is **an illustrative payload only**, without JOSE header/signature. Meaning:

| Claim | Who must check / use | Common mistake |
| --- | --- | --- |
| `iss` | RP matches exact chosen issuer | Accepting ID token from another OP due to matching user name |
| `sub` | RP uses together with issuer as identity key | Substituting email as subject |
| `aud` | RP verifies inclusion of `client_id` | Using an ID token issued for another client |
| `exp` | RP rejects expired tokens | Creating session from expired token |
| `iat` | RP checks issued-at against profile and plausibility | Confusing `iat` with recent authentication |
| `nonce` | RP checks if request sent nonce | Replaying old/wrong-flow ID token |
| `auth_time` | RP checks when `max_age` requires | Skipping login freshness verification |
| `acr`/`amr` | RP evaluates assurance per policy if needed | Inferring MFA/high assurance from `acr_values` request alone |
| `azp` | RP applies OIDC rules when multi-audience/authorized party applies | Skipping authorized party check when profile requires |

### 16.2. `iss` differs from `aud`

A token:

```json
{
  "iss": "https://login.example.test",
  "aud": "other-client",
  "sub": "user-123"
}
```

even when signed by a trusted OP, is still **not an ID token intended for `shop-web`**. `iss` tells who issued it; `aud` tells which RP may accept it. Never check only signature and `sub`.

### 16.3. ID token does not replace access token

When calling `orders-api`:

```http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-for-orders-api>
```

**Never** place an ID token `aud=shop-web` in the `Authorization` header sent to an RS. For JWT access tokens, the RS validates signature, issuer, `aud=orders-api`, scope, and expiry; for opaque tokens, the RS uses introspection/equivalent contract. Afterward, it must still check **owner, tenant, role, and resource state**.

## 17. Returning errors when an Authentication Request does not complete

Authorization endpoint error codes can include:

| Error | Typical context | Client handling |
| --- | --- | --- |
| `invalid_request` | Missing/malformed parameter, invalid response mode/claims | Stop/fix configuration; never fake login |
| `unauthorized_client` | Client not permitted for flow | Check registration/grant |
| `invalid_scope` | Scope unsupported/disallowed | Request valid scopes, never self-broaden |
| `access_denied` | User or OP declined | Respect denial, never retry infinitely |
| `login_required` | `prompt=none` cannot complete while user is logged out | Switch to interactive flow if user wishes |
| `consent_required` | OP needs consent yet cannot obtain silently | Show appropriate flow |
| `account_selection_required` | User must select account | Start interactive flow if appropriate |
| `interaction_required` | Other interaction needed | Do not loop silent login |
| `server_error` / `temporarily_unavailable` | OP failure/temporary overload | Inform UI and apply bounded retries |

For requests with a **valid client and redirect URI**, the OP can redirect an error to the callback with `error` and `state` if sent. However, if **`client_id` is invalid or `redirect_uri` is unverified**, the OP **must not redirect to an untrusted URI** just to show an error. It may render an error page on the OP's own origin.

### 17.1. Example error callback

```http
HTTP/1.1 302 Found
Location: https://app.example.test/oidc/callback?error=login_required&state=<original-state>
Cache-Control: no-store
```

This is an **OIDC authorization error response**, not a JSON error from the token endpoint. The RP verifies state/issuer correlation before deciding UI. An HTTP `302` does not mean login succeeded.

### 17.2. Token endpoint errors are different

After a callback with code, if the RP sends the wrong `code_verifier` or an already-used/expired code, the token endpoint may return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

**`invalid_grant` at the token endpoint is not an authorization endpoint error redirect.** If confidential client authentication fails, `invalid_client` may be returned per OAuth. Never recover by dropping PKCE, reading tokens from URLs, or trusting an unverified old ID token.

## 18. Threat model and typical Authentication Request flaws

### 18.1. Login CSRF and session swapping

An attacker tricks the victim into submitting a callback `code`/`state` from another transaction. If the RP skips state and session binding, it may create a session for an unintended account. Check **correlation before token exchange** and apply anti-fixation cookie/session controls.

### 18.2. Authorization code interception and injection

An authorization code is a temporary credential; leaking it via browser history, open redirects, logs, or intercepted native redirects allows an attacker to attempt token exchange. **PKCE `S256`** ensures an attacker lacking `code_verifier` cannot exchange the code under the established binding. The AS must keep codes short-lived, single-use, and bound to client/redirect URI.

### 18.3. Mix-up across multiple OPs

An app supports login via OP A or OP B. If callbacks carry only a code and the RP guesses the AS from attacker input, the RP might send the code to the wrong token endpoint. Store `expected_issuer` per transaction, apply RFC 9207 issuer identification where appropriate, and always call trusted configured endpoints.

### 18.4. ID token substitution and cross-JWT confusion

A JWT signed by the OP might be an **ID token for another client** or an **access token for another API**. The RP must verify token type/profile, issuer, audience, and role-appropriate claims. Never use a generic "JWT signature valid" validator for all tokens.

### 18.5. Redirect URI/open redirect

If the OP accepts `redirect_uri=https://evil.example.net` from query parameters, codes can flow to the attacker. Even with registered URIs, if the RP callback freely redirects via `?next=https://evil...` and leaks `code`/`state`, an attack path remains. **Exact URI matching and locking down secret forwarding** are mandatory.

### 18.6. Prompt/assurance downgrade

The RP requests `acr_values=high` yet fails to verify the actual `acr`, or requests `max_age=0` yet checks only `iat`. A user could pass sensitive operations with low assurance. **The RP must check outcomes**, not just parameters sent.

### 18.7. Claim/user identity spoofing

`login_hint=user@example.test` or a profile email displayed in UI is not proof. The RP must not bind internal accounts solely from unverified `email` or browser input. Prefer **`iss+sub`** mapping, a secure account-linking process, and checking `email_verified` when using email for appropriate decisions.

### 18.8. SameSite/cookie correlation

An `HttpOnly; Secure; SameSite=Lax` session cookie is common for web RPs, yet GET callbacks from an OP behave differently cross-site than `form_post` callbacks. SameSite does not replace CSRF/state; same-site subdomains may still transmit cookies. Mitigate XSS independently and avoid exposing refresh tokens to scripts if they can remain server-side.

### 18.9. Replaying ID tokens and refresh tokens

An old ID token may still carry a valid signature yet not belong to the new Authentication Request; enforce `nonce`/session correlation and expiry. A stolen refresh token can mint access tokens unless blocked; enforce client binding, rotation/sender constraints, absolute/idle expiry, and revocation per AS policy.

## 19. Case study: admin portal login and step-up requirements

An e-commerce platform has:

```text
OP / Issuer:       https://login.shop.example.test
RP (admin web):    https://admin.shop.example.test
Client ID:         shop-admin
Callback:          https://admin.shop.example.test/oidc/callback
RS:                orders-api, payments-api
```

### 19.1. Normal login

RP sends:

```text
response_type=code
client_id=shop-admin
scope=openid profile
redirect_uri=https://admin.shop.example.test/oidc/callback
state=<random>
nonce=<random>
code_challenge=<s256>
code_challenge_method=S256
```

OP authenticates the user and returns a code. RP validates state and issuer, exchanges the code, and verifies the ID token has matching `iss`, `aud=shop-admin`, matching `nonce`, and valid expiry. RP then creates a web session **for that exact issuer/subject pair**. Logging in does not automatically permit issuing refunds.

### 19.2. Admin wants to issue a refund

The application requires fresh authentication with higher assurance. RP initiates a new Authentication Request with:

```text
max_age=300
acr_values=urn:example:loa:high
prompt=login
```

This is a **request** to the OP. Upon receiving the ID token, the RP must verify `auth_time` is recent enough and actual `acr` is within policy-permitted levels. If unsatisfied, RP denies the action or requires proper step-up.

Even when authentication freshness passes, the backend still needs an **access token with `aud=payments-api` and valid refund scope**, checking role, limits, tenant, and business approvals.

### 19.3. Opening login link with `prompt=none`

If the user's OP session expired yet RP tries `prompt=none`, OP may return `login_required`. RP must not redirect in an infinite loop. Instead, RP shows an interactive sign-in button; it must not assume the user lost all old API sessions, nor turn `login_hint` into proof of user identity.

### 19.4. Tampered callback

An attacker sends `/oidc/callback?code=fake&state=unknown` to the browser. RP finds no session-bound transaction and rejects **before** calling the token endpoint. This is why `state` and issuer must be stored at the RP rather than trusting callback query parameters as OP certification.

## 20. Authentication Request test matrix

| Test case | Scenario/input | Expected outcome |
| --- | --- | --- |
| Valid code flow | `response_type=code`, `scope=openid`, valid client/redirect | OP accepts request and processes per login/policy |
| Missing `openid` | Scope only `profile email` | Not treated as an OIDC Authentication Request |
| Missing `client_id` | RP unidentified | OP does not redirect to untrusted URI |
| Unregistered `client_id` | Fake client | Disallow authorization and ignore self-asserted redirect URI |
| External `redirect_uri` host | Points to attacker | Do not redirect error/code to that URI |
| Lookalike redirect | `app.example.test.evil.net` | Reject exact-match |
| Disallowed response type | Client registered code-only requests implicit/hybrid | Reject per authorization policy |
| Scope exceeds registration | Requests unauthorized admin scope | OP/AS does not grant beyond policy |
| Public `client_id` | Attacker copies RP's ID | Does not authenticate client/login on its own |
| Invalid PKCE challenge | Not valid S256 format | Request rejected per policy |
| Wrong PKCE verifier at /token | Valid code yet different verifier | Token endpoint returns error, typically `invalid_grant` |
| Altered `state` | Response carries state differing from transaction | RP rejects |
| Replayed `state` | Transaction already consumed | RP rejects |
| `state` from another browser | Callback submitted to session B | RP rejects |
| Mismatched `nonce` | ID token nonce differs from request | RP rejects ID token |
| Missing `nonce` after sending | ID token lacks nonce | RP rejects per contract |
| Code flow without sending `nonce` | Per OIDC Core nonce is optional | Not treated as missing-required; other correlation checks still needed |
| `prompt=none` without session | OP requires login UI | Returns `login_required`/appropriate OIDC code |
| `prompt=none consent` | Contradictory request | OP rejects `invalid_request` or appropriate error |
| `prompt=login` | SSO cookie already exists | OP performs requested re-authentication per profile |
| `max_age=300` | `auth_time` 600 seconds old | RP requires re-auth/rejects freshness |
| `max_age` sent yet `auth_time` missing | ID token omits mandatory claim | RP rejects |
| Fresh `iat`, stale `auth_time` | OP mints new token from old session | Do not treat `iat` as auth freshness |
| `acr_values=high`, result `acr=low` | OP did not meet requested level | RP denies high-assurance action |
| `login_hint` is someone else's email | Attacker modifies query | OP does not treat as authenticated |
| Untrusted `id_token_hint` | Self-signed JWT/wrong issuer | Never use to bypass login |
| `claims` marks `acr` essential | OP omits sufficient claim | RP fails closed if business requires |
| Missing/unverified email claim | RP attempts account linking | Do not attach account on guesswork |
| UserInfo `sub` differs from ID token `sub` | Claims belong to another user | RP refuses to combine results |
| Wrong ID token signature | Tampered JWT | RP rejects |
| Wrong ID token issuer | OP B token in OP A transaction | RP rejects |
| Wrong ID token audience | `aud=another-client` | RP rejects |
| Expired ID token | `now >= exp` | RP rejects |
| Multi-`aud` ID token | Missing/invalid `azp` per profile | RP runs full OIDC validation |
| Wrong RFC 9207 callback issuer | Response `iss` differs from expected issuer | RP rejects mix-up |
| Callback with both code and error | Ambiguous response | RP rejects |
| Error callback with fake `state` | User opens attacker-supplied error URL | RP does not alter session unlawfully |
| Wrong token endpoint auth | Confidential client uses wrong secret | Do not issue tokens; `invalid_client` error |
| OP discovery issuer mismatch | Metadata contains wrong issuer | RP rejects metadata |
| JWKS header points to attacker URL | JWT has rogue `jku` | Validator never fetches arbitrary keys |
| PAR `request_uri` wrong client | Client B uses Client A's handle | OP rejects per PAR/profile |
| Invalid JAR signature | Tampered Request Object | OP rejects |
| Valid JAR yet unauthorized scope | Signed Request Object asks excessive scope | OP still denies per policy |
| Form POST callback, missing Lax cookie | Cross-site POST | RP never drops state; design correlation properly |
| Access token used at wrong API | `aud=orders-api` sent to payments | RS rejects |
| ID token as API Bearer | `aud=shop-web` at orders-api | RS rejects type/audience |
| Revoked/rotated refresh token | Old token re-presented | AS rejects per lifecycle policy |
| Sensitive info in query/logs | Raw code, state, login hint PII | Minimize, redact, verify Referrer-Policy |

**End-to-end testing matters more than unit-testing URL builders alone.** Test browser redirects, GET and form POST callbacks if used, proxies/CDNs, OP discovery, clock skew, multiple OPs, and client types. Test signatures with JWTs genuinely signed by test keys; **decoding payloads does not replace cryptographic validation**.

## 21. Anti-patterns and how to avoid them

| Mistake | Risk | Proper design |
| --- | --- | --- |
| Omitting `openid` while expecting ID token | Confuses OAuth authorization with OIDC | Send `scope=openid` and appropriate OIDC profile |
| Using `response_type=token` for new logins | Token on front-channel, lacks modern protection | Prefer authorization code + PKCE |
| Taking `redirect_uri` from untrusted query | Open redirect/code leakage | Registered redirect URI exact-match |
| Treating `client_id` as secret | Anyone can copy it | Authenticate confidential client at token endpoint; public uses PKCE |
| Putting `client_secret`/`code_verifier` in auth URL | Credential leakage | Keep secret server-side and verifier for /token |
| `state` using user ID/timestamp | Predictable, login CSRF | CSPRNG, session-bound, one-time |
| Skipping state check on `error` | Attacker URL can disrupt session | Check correlation on both success and error |
| Creating session despite wrong ID token nonce | Token injection/replay | Match nonce when sent |
| Dropping all correlation because PKCE is enabled | Mix-up/session swapping | State/issuer binding per threat model |
| Trusting `prompt=login` as MFA success | Assurance downgrade | Check `acr`/`amr`/`auth_time` |
| Using `iat` instead of `auth_time` | Unknown when user last logged in | Verify auth_time when max_age requested |
| Granting refund because `acr_values` has high | Request does not prove outcome | Verify `acr` and policy at RP |
| Treating `login_hint` as proof of email | Account takeover/wrong linking | Hint only; verify identity properly |
| Using email as unique ID | Email changes/gets reused | Key identity by `iss+sub` |
| Skipping UserInfo `sub` check | Mixes another user's claims | Require UserInfo sub to match ID token |
| Trusting JWT just for valid signature | Token has wrong issuer/audience/type | Full OIDC validator |
| Sending ID token to API | Wrong token purpose/audience | RS validates access token independently |
| Picking OP/token endpoint from callback | OAuth mix-up/credential leak | Pin issuer/metadata per transaction |
| Infinite silent login iframe loop | Broken UX when third-party cookies blocked | Controlled interactive flow fallback |
| Using PAR/JAR to drop state, nonce, PKCE | Anti-tampering does not replace flow correlation | Defense in depth |
| Overly broad `claims` query | Unnecessary personal data collection | Data minimization and proper consent |
| Keeping refresh tokens in localStorage ignoring XSS | Malicious scripts can read token | BFF/server-side storage or explicit threat model |
| UI logout = all tokens revoked | Copied tokens may remain valid | Separate AS revocation/rotation/session policies |

## 22. Production deployment checklist

1. **OP selection:** Are issuer and metadata established from trusted sources; exact `issuer` verified; authorization/token/JWKS endpoints and algorithms allowlisted?
2. **Client registration:** Are `client_id`, redirect URI, response type, grant, auth method, and public/confidential status aligned? Are secrets excluded from browser URLs?
3. **Flow:** Using code + PKCE `S256`; never falling back to implicit/password just because some client was misconfigured?
4. **OIDC marker:** Does `scope` always contain `openid` for authentication; other scopes minimized per permission/consent?
5. **State/nonce:** Generated randomly with ample entropy, session-bound, expiring; transactions stored and checked/consumed on success/error?
6. **Redirect URI:** Exact-match per profile; OP never redirects to unverified URIs; RP avoids secondary open redirects leaking code/state?
7. **Prompt/freshness:** Handle `prompt=none` and OIDC errors cleanly; if `max_age` requested, verify `auth_time` and clock skew?
8. **Assurance:** `acr_values` is only a request; evaluate actual `acr`/`amr` and step-up policy before sensitive actions?
9. **Claims:** `claims`/`profile`/`email` follow data minimization; UserInfo `sub` matches ID token `sub`; never trust `login_hint` as credential?
10. **PAR/JAR/response mode:** When used, verify request object/handle client binding and expiry; handle form_post/SameSite callbacks without dropping correlation?
11. **Callback:** Reject duplicate/ambiguous params, wrong state/issuer, simultaneous code+error, and callback replay; call /token only on success?
12. **Token response:** Single-use code, valid PKCE verifier, valid confidential client auth; ID token validator verifies signature/issuer/audience/expiry/nonce/azp per profile?
13. **API boundary:** RS verifies JWT/opaque access token for issuer/audience/scope/type/expiry and owner/tenant permissions; rejects ID tokens?
14. **Token lifecycle:** Refresh token storage, client binding, rotation/sender constraints, absolute/idle expiry, and revocation per policy? Never equate session expiry with all API tokens revoked?
15. **Frontend security:** Proper `Secure; HttpOnly; SameSite` cookies, CSRF protection, XSS defenses, Referrer-Policy, URL cleanup, and no raw token logging?
16. **Audit and tests:** Monitor error rates, issuer mix-up, token validation failures, and replays; execute positive/negative tests across real browser/OP/RS?

## Summary

An **OIDC Authentication Request** is a request from a **Relying Party** to an **OpenID Provider** at the authorization endpoint requesting sign-in and claims per policy. At the core of Authorization Code Flow are `scope=openid`, `response_type=code`, `client_id`, `redirect_uri`, **`state` and PKCE to protect the flow**, plus `nonce` when used to bind the ID token to the request. Options like `prompt`, `max_age`, `acr_values`, `claims`, and `login_hint` influence how the OP authenticates and releases claims, yet **never prove the user has authenticated or been granted API permissions**.

After the callback, the RP must verify **state/issuer**, exchange the code with `code_verifier` and client authentication if needed, and then validate the ID token for **signature, issuer, audience, expiry, nonce, and auth_time/assurance** per profile. Access tokens and refresh tokens have **their own purpose, audience, lifetime, and protection policies**; an RS must never accept an ID token in place of an access token. **A solid Authentication Request is not merely a syntactically valid URL—it protects every boundary across the browser, OP, RP, and resource server.**

**References:** OpenID Connect Core 1.0 (Authentication Request, Authentication Response, ID Token Validation, Standard Claims, UserInfo, Prompt, and max_age); OpenID Connect Discovery 1.0; OpenID Connect Dynamic Client Registration 1.0; RFC 6749 (OAuth 2.0); RFC 7636 (PKCE); RFC 9700 (OAuth 2.0 Security Best Current Practice); RFC 9207 (Authorization Server Issuer Identification); RFC 9126 (Pushed Authorization Requests/PAR); RFC 9101 (JWT-Secured Authorization Request/JAR); RFC 9102 (JWT-Secured Authorization Response Mode/JARM); RFC 8252 (OAuth for Native Apps); RFC 8707 (Resource Indicators); RFC 9068 (JWT Access Token Profile); RFC 7662 (Introspection); RFC 7009 (Revocation); RFC 8705 (mTLS); RFC 9449 (DPoP); RFC 7519 (JWT).
