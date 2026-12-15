# Authentication response

## Learning objectives

In module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, learners build a trust model and understand secure token lifecycles: distinguishing JWT from opaque tokens, access tokens from refresh tokens, authentication and authorization in OAuth 2.0/OIDC, validating claims, scope, audience, issuer, timestamps, storage, revocation, and preventing theft/replay. In the **OpenID Connect** chapter, the lesson **"Authentication response"** answers the question: **what can an application trust when a user authenticates via an OpenID Provider, and which messages must it verify before establishing a login session?**

After this lesson, you will be able to:

- Distinguish the **OIDC Authentication Response at the authorization endpoint**, the **token response** at the token endpoint, and the **ID Token** — three related yet non-identical concepts.
- Explain the **Authorization Code + PKCE** flow: browser receives `code`/`state`, client exchanges the code, then verifies the ID Token before creating a session.
- Recognize `response_type=code`, **implicit/hybrid** variants in OIDC Core, `response_mode=query`, `fragment`, and `form_post`; understand why implicit should not be chosen for new designs.
- Verify the ID Token from a trusted source: **signature and algorithm, `iss`, `sub`, `aud`/`azp`, `exp`, `iat`, `nonce`**, plus `auth_time`/`acr`/`amr` when policy requires.
- Understand the role of **`state`, PKCE, issuer binding**, `nonce`, `at_hash`, and `c_hash` in preventing login CSRF, code/token substitution, replay, and front-channel confusion.
- Distinguish **logged in** from **authorized to access APIs**, avoiding sending ID Tokens to Resource Servers or blindly accepting access tokens as proof of OIDC login.
- Handle error responses `access_denied`, `login_required`, `consent_required`, and `interaction_required` in a fail-closed manner.
- Design testing, logging/redaction, BFF session management, and response procedures when an authentication response shows signs of being invalid.

> **Principle:** **An OIDC client/Relying Party establishes a user session only after correlating the authorization response with an initiated transaction and verifying the ID Token from a trusted OP.** Seeing `code`, `id_token`, or `sub` in a URL/JSON **is not enough** to trust that the user logged in.

## 1. What does "Authentication response" refer to in OIDC?

**OpenID Connect (OIDC)** adds an identity authentication layer onto OAuth 2.0. When an application requests `scope=openid` under a supported flow, the **OpenID Provider (OP)** acts as the Authorization Server; the **Relying Party (RP)** is the OIDC client receiving and validating the authentication result.

In OIDC, the word *response* appears in several places:

| Concept | Transport | Visible parties | Contents in Code Flow? |
| --- | --- | --- | --- |
| **Authentication/Authorization Response** | **Front-channel**, OP redirects browser to client's `redirect_uri`. | Browser and RP callback endpoint. | `code` and `state` on success; or `error` and `state` on failure. |
| **Token Response** | **Token endpoint**, code exchange via protocol HTTP request, typically on a backend/BFF back-channel. | OIDC client (or SPA public client runtime if config allows). | `id_token`, `access_token`, `token_type`, `expires_in`; `refresh_token` if issued. |
| **ID Token** | **JWT assertion** issued by the OP, typically inside the token response in Code Flow. | **RP** must verify signature/claims. | Asserts authentication info of the subject for the right `aud` (client), not a pass to call every API. |
| **UserInfo Response** | RP calls the **UserInfo endpoint** with an appropriate access token when needed. | RP. | Claims about the user per scope and policy; **`sub` must match the ID Token**. |
| **Resource Server Response** | API accepts an OAuth access token intended for that resource. | OAuth client and API. | Business data, **not proof of OIDC login by itself**. |

**Do not confuse them:** in **Authorization Code Flow**, the callback `/callback?code=...&state=...` **does not yet carry the ID Token**. The client must exchange the code at the token endpoint, receive the ID Token, and **verify** it. In legacy **implicit/hybrid** OIDC flows, the ID Token can traverse the front-channel; that has a different threat model requiring hash-binding checks and should be avoided in new designs.

### 1.1. OIDC client vs Resource Server

- **RP/OIDC client** verifies the ID Token: OP issuer, audience equal to the client, subject, nonce, and authentication conditions.
- **Resource Server** verifies the **access token**: AS issuer, API audience, expiration, token type, scope, and object/tenant permissions.
- **Refresh tokens** are sent **only to the AS token endpoint** to refresh tokens; never present them at UserInfo/Orders API.
- An authorization code is a **short-lived, single-use** credential to exchange for tokens, **never a bearer API token**.

A validly signed, unexpired ID Token **does not mean** Orders API should accept it. Nor does an access token containing `sub` **turn into an ID Token** for the RP to sign a user in.

## 2. Authorization Code + PKCE: where does the response live?

This is the preferred flow for most user-facing web apps, SPAs, and native clients, with additional client authentication on confidential backends when required by the AS.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as OIDC Client / BFF
    participant OP as OpenID Provider / AS
    participant API as Orders Resource Server
    U->>RP: Select sign in
    RP->>RP: Generate state, code_verifier, S256 challenge, nonce when used
    RP-->>B: Redirect to OP authorization endpoint
    B->>OP: GET /authorize?response_type=code&scope=openid...
    OP->>OP: Login/SSO + MFA if policy requires
    OP->>OP: Consent and check client/resource/scope
    OP-->>B: 302 to redirect_uri?code=K&state=S
    B->>RP: GET /callback?code=K&state=S
    RP->>RP: Check pending transaction, state, and expected issuer
    RP->>OP: POST /token with code K + PKCE verifier<br/>+ client auth if confidential
    OP->>OP: Check single-use code, TTL, client, redirect, PKCE
    OP-->>RP: ID Token + Access Token (+ RT if policy grants)
    RP->>RP: Verify ID Token (signature/iss/aud/nonce/time)
    RP->>RP: Create user session, store AT/RT per threat model
    RP->>API: Authorization: Bearer access_token
    API->>API: Verify AT iss/aud/exp/scope + order permissions
```

Reading left to right:

1. Client creates a **pending authentication transaction** with `state`/PKCE/issuer/redirect/nonce before redirecting.
2. User authenticates **at the OP/IdP**, using SSO, password, passkey, MFA, or federation; the client **never receives the password**.
3. OP issues an **authorization code** once authentication/authorization conditions are complete.
4. Browser brings the response back to the client; **the client checks the callback** before sending the code to the token endpoint.
5. OP validates the code and PKCE, authenticates confidential clients when needed, and issues tokens.
6. **Client verifies the ID Token before trusting the subject** and establishing an app session.
7. Client uses an **API-dedicated access token**; the API independently verifies the token and data permissions.

### 2.1. Sample Authorization Request

Abbreviated parameter example for learning structure (`<...>` strings are placeholders, not real credentials):

```http
GET /authorize?response_type=code&client_id=portal-bff&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<unpredictable-state>&code_challenge=<s256-challenge>&code_challenge_method=S256&nonce=<random-nonce> HTTP/1.1
Host: identity.example.com
```

Meaning:

- `response_type=code`: expects a **code**, **not** requesting an access token directly in the redirect.
- `scope=openid`: requests OIDC Authentication, alongside AS-permitted scopes.
- `client_id`: registration identifier, **not** proof that a confidential client authenticated.
- `redirect_uri`: verified by the OP against client registration.
- `state`: binds callback to transaction/browser session, mitigating login CSRF.
- `code_challenge` with `S256`: binds code exchange to the client-held verifier, mitigating code interception.
- `nonce`: if sent, the client must verify it in the returned ID Token per OIDC; **mandatory in OIDC implicit/hybrid flows**, per profile.

**Never place passwords, refresh tokens, or bearer access tokens in the authorization URL.** Authorization requests may be logged by browsers/OPs/gateways; use minimal parameters and redaction.

### 2.2. Successful Authentication Response at the callback

```http
HTTP/1.1 302 Found
Location: https://portal.example.com/callback?code=<one-time-authorization-code>&state=<original-state>
Cache-Control: no-store
```

This is the **front-channel response** of Authorization Code Flow. `code` is **single-use**, short-lived, and bound to client/redirect/PKCE. It **remains a sensitive credential** even though it is not a bearer access token.

The client callback must ensure:

- An active, unexpired pending transaction exists **bound to the browser session**.
- `state` matches the transaction; actual issuer matches the expected OP (e.g., RFC 9207 mechanism if supported by OP).
- Never accept callbacks of unknown origin, never reuse `code` twice, and never send queries containing code to analytics/logs.
- If the callback carries `error`, handle the error; **never** create a user session from a failed response.

### 2.3. Token Request and Token Response

Example confidential BFF registered with OP client authentication:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&code_verifier=<original-verifier>
```

For a **public client**, never embed a shared `client_secret` in an SPA/native app; token requests per registration include `client_id`/PKCE and appropriate protocol parameters. **Client authentication is not user authentication**: the secret/key authenticates the application, whereas the ID Token represents user authentication.

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<orders-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "id_token": "<signed-oidc-id-token>",
  "scope": "openid profile orders:read",
  "refresh_token": "<optional-refresh-token>"
}
```

`refresh_token` in the example is **conditional on grant/policy**; never assume every Code Flow returns a refresh token. In OIDC, a successful Code Flow token response **must include an ID Token**. Access tokens may be **JWT or opaque** depending on AS/RS profile; **never use decoding a JWT access token as a substitute for OIDC login verification**.

**The two `expires_in` fields have different purposes:** in an OAuth token response it describes access token lifetime, not authorization code, ID Token, or refresh token lifetimes.

## 3. `response_type` and Authentication Response forms

OIDC Core describes several response types. This knowledge helps maintain legacy systems; **it does not mean all of them should be enabled for new applications**.

| OIDC Flow | Typical `response_type` | Response at authorization endpoint | Where does ID Token reach client? |
| --- | --- | --- | --- |
| **Authorization Code** | `code` | `code`, `state`, or error. | **Token endpoint** after code exchange. |
| **Implicit — ID Token only** | `id_token` | `id_token` and `state` per profile. | **Front-channel**, usually fragment. |
| **Implicit — ID + Access Token** | `id_token token` | ID Token, access token, `state`/related attributes. | **Front-channel**. |
| **Hybrid — Code + ID Token** | `code id_token` | Code and ID Token simultaneously. | **Front-channel** for the initial ID Token. |
| **Hybrid — Code + Access Token** | `code token` | Code and access token; ID Token received upon code exchange. | **Token endpoint** for the ID Token. |
| **Hybrid — Code + ID + Access Token** | `code id_token token` | Code, ID Token, and access token in same response. | ID Token arrives on **front-channel**. |

**Selection guidance:** for new browser/native client applications, prefer **Authorization Code + PKCE**, adding a confidential BFF if tokens should stay server-side. Implicit types send credentials over the front-channel, increasing token exposure risk, inviting replay/substitution, and complicating browser log/memory protection. **Never enable implicit just to "log in without a backend"**: public clients can still use Code + PKCE when properly configured.

### 3.1. Why does Hybrid have `c_hash` and `at_hash`?

In certain **Hybrid/Implicit** flows, the authorization response delivers an **ID Token alongside an authorization code or access token**. The RP must verify the ID Token binds to those front-channel values:

- **`c_hash`:** hash of the authorization code, mandatory in an ID Token issued **from the authorization endpoint** when `code` appears in the response per OIDC Core.
- **`at_hash`:** hash of the access token, mandatory in an ID Token issued **from the authorization endpoint** when an access token appears in the same response per OIDC Core.
- Hashes are computed from the token/code using the **hash algorithm linked to the ID Token's JWS `alg`**, taking the **left-most half** of the digest and Base64url-encoding without padding per OIDC definition.
- These claims **do not replace** verifying the ID Token signature, issuer, audience, nonce, transaction state, and individual tokens.

For example: if `response_type=code id_token`, the RP must check `c_hash` in the front-channel ID Token against the received `code`. If `response_type=id_token token`, the RP must check `at_hash` against the front-channel access token.

For an **ID Token received at the token endpoint in Authorization Code Flow**, `at_hash` is **not mandatory** as in the front-channel case. If the OP supplies `at_hash` and the client verifies it, do so per profile; **do not reject every Code Flow simply because the ID Token lacks `at_hash`**.

### 3.2. Do we need implicit/hybrid to support SSO?

No. **SSO belongs to authentication state at the OP**, not forcing `response_type=id_token`. Authorization Code + PKCE still works seamlessly with SSO sessions, passkeys, MFA, and federation. If the user already has an eligible OP session, the OP can fulfill the authorization request without asking for a password again.

## 4. Response modes: `query`, `fragment`, and `form_post`

`response_type` specifies **what artifacts are returned**, whereas `response_mode` specifies **how the authentication response is transported** from OP to redirect URI per supported profile.

| `response_mode` | Transport path | Notes |
| --- | --- | --- |
| **`query`** | Redirect URI carries parameters after `?`. | Commonly used with `response_type=code`; **queries with codes** require log redaction and open-redirect prevention. |
| **`fragment`** | URI fragment after `#`, accessible to browser JavaScript; fragments usually are not sent to HTTP servers. | Default for certain legacy implicit/hybrid flows; **do not treat fragments as secret vaults safe from XSS**. |
| **`form_post`** (OIDC Form Post Response Mode) | OP returns an HTML form that auto-POSTs to the redirect URI. | Client must handle POST callbacks, CSRF/transaction binding, body limits, and cookies/SameSite; avoid logging bodies. |

Example Code Flow query response:

```text
https://portal.example.com/callback?code=<short-code>&state=<state>
```

Example legacy fragment flow:

```text
https://app.example.com/callback#id_token=<signed-id-token>&state=<state>
```

Fragments are not automatically sent in the HTTP request target, yet can still be read by browser scripts, exposed via XSS/extensions/history, or leaked by how the app handles URLs. **Never use fragments to bypass bearer token protections.**

### 4.1. Is `form_post` completely safe?

No. `form_post` avoids putting response parameters into URL queries/fragments in certain architectures, but:

- Callbacks must still **bind `state`/issuer** to the initiated transaction; never treat any POST as coming from a trusted OP.
- Browser cross-site auto-POSTs interact with `SameSite` cookie rules. The RP must design session/transaction storage and CSRF appropriately, rather than loosening cookies to `SameSite=None` across all routes.
- Reverse proxies/APMs may log **request bodies**; codes/ID Tokens still require redaction.
- Enforce body size limits, content types, origin/redirect routes, and never create sessions before verifying the ID Token.

**Never choose `response_mode=query` when the flow returns ID Tokens/access tokens over the front-channel.** For response types containing `id_token`/`token`, OIDC Core restricts delivery modes; avoid placing long-lived credentials in query strings. If the AS supports `form_post` or extended response modes, the client must follow registered metadata/profiles.

## 5. ID Token: contents of authentication proof

An OIDC ID Token is a **JWT** issued by the OP for the RP. It holds claims letting the RP verify **who the OP authenticated, for which client, and when**, once signatures and OIDC conditions are verified.

Illustrative payload (not a complete JWT and contains no signature):

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "portal-bff",
  "exp": 1800000900,
  "iat": 1800000000,
  "nonce": "nonce-from-this-login-transaction",
  "auth_time": 1799999700,
  "acr": "urn:example:assurance:high",
  "amr": ["pwd", "otp"]
}
```

Timestamps and assurance values in this example **do not represent real user events**; `acr`/`amr` depend on the OP's profile and provider.

| Claim | Meaning | Control at RP |
| --- | --- | --- |
| **`iss`** | Identifier of the issuing OP. | Match **exactly** the selected/trusted issuer for the transaction; never pick OP from unverified token contents. |
| **`sub`** | Stable subject identifier within the issuer context. | Identify user by the **(`iss`, `sub`)** pair; never use email as the default identity key. |
| **`aud`** | Audience of the ID Token, typically containing RP's `client_id`. | Must contain the verifying RP's client ID, **not a Resource Server audience**. |
| **`azp`** | Authorized party when the token has multiple audiences or profile requires it. | Check `azp` and client ID per OIDC; enforce strict policies on multiple audiences. |
| **`exp`** | ID Token expiration time (NumericDate). | Reject expired tokens, allowing only bounded clock skew per policy. |
| **`iat`** | ID Token issuance time. | Check data type and time plausibility; never treat `iat` as user login time. |
| **`nonce`** | Links ID Token to the authentication request. | Match stored nonce if request sent nonce; in implicit/hybrid, nonce is an essential profile requirement. |
| **`auth_time`** | Time user authenticated at the OP. | Used for `max_age`/fresh login policy; distinct from token issuance time. |
| **`acr`** | Authentication Context Class Reference. | If assurance level is required, check against that exact OP's semantics/policy. |
| **`amr`** | Authentication Methods References. | When present, describes OP-reported methods; never assume identical `amr` across OPs implies identical assurance. |
| **`at_hash`** | Hash binding of the access token in relevant flows. | Mandatory in front-channel cases per OIDC; see section 3. |
| **`c_hash`** | Hash binding of the authorization code in hybrid responses. | Verify when a front-channel ID Token is issued alongside a code. |

**Never automatically treat any JWT with `iss`/`sub`/`aud` as a valid ID Token.** It must come from an **initiated OIDC flow**, using the right signature/alg/issuer, audience, nonce/transaction/timestamps, and profile rules. A JWT access token may use similar claim names, yet its purpose and audience **differ**.

### 5.1. Why not use `email` as the account key?

`sub` is the subject's identifier under the issuer. Email/display name can change, might not be verified, can collide, or be omitted; pairwise subject identifiers can also differ across clients for the same user per OP policy. Account binding should use verified **`iss` + `sub`**, with an explicit linking/migration workflow when needed.

If the RP calls UserInfo to retrieve `email`/`name`, **it is mandatory to verify `sub` in the UserInfo Response equals `sub` in the ID Token** before consuming claims to avoid token/user confusion.

### 5.2. Authentication freshness and fresh tokens are two different things

A token issued at 10:00 does not mean the user typed credentials at 10:00. The OP might have reused an SSO session created at 09:00.

```text
auth_time = 09:00  (user completed authentication)
iat       = 10:00  (new ID Token issued)
exp       = 10:15  (ID Token expires)
```

To require sufficiently recent login for sensitive operations, the RP needs **`max_age`**, verifying **`auth_time`** on the verified ID Token, and appropriate assurance/step-up policies. Never infer MFA from `response_type=code`, `scope`, or an unexpired ID Token.

## 6. ID Token verification workflow before creating a session

This is a **logical checklist** for an OIDC RP; production systems need a vetted OIDC library enforcing the OP's profile:

1. **Receive token from trusted transaction source:** callback `state`/issuer bound, code exchanged at the OP's right token endpoint; never accept an ID Token from arbitrary page input.
2. **Parse header/payload as untrusted data:** enforce size limits, JWT format, and claim types. Use `kid` only to pick a **key from the configured issuer's JWKS**, never downloading JWKS from arbitrary URLs inside the token.
3. **Verify algorithm and signature:** allow only registered/permitted `alg` values, signature verified with a trusted key; reject `alg=none` absent explicitly negotiated special profile conditions.
4. **Verify `iss`:** matches exactly the expected OP identifier for the transaction.
5. **Verify `aud`/`azp`:** `aud` contains exact `client_id`; check `azp` per OIDC when multiple audiences or the claim is present. A strict RP policy can reject multi-audience tokens lacking an appropriate `azp`.
6. **Verify `exp`/`iat` and bounded clock skew:** reject expired tokens, implausible issued times, or lifetimes outside policy.
7. **Verify `nonce`:** if nonce was sent in the Authentication Request, the ID Token must reflect the right nonce per profile; compare against the nonce stored in **that transaction**, never a self-asserted callback value.
8. **Verify `auth_time` and assurance** when `max_age` or `acr`/step-up policy requires; never infer MFA levels from scope names.
9. **Verify `at_hash`/`c_hash` when required** by flow (especially ID Tokens issued at the authorization endpoint alongside access token/code).
10. **Only after all conditions pass**, use `iss` + `sub` to set the session subject, rotate the session ID, manage the token vault, and audit.

### 6.1. Checking audience and `azp` in context

RP with `client_id=portal-bff`:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": ["portal-bff", "another-audience"],
  "azp": "portal-bff",
  "exp": 1800000900,
  "iat": 1800000000
}
```

Abbreviated example, **not a full ID Token**. With multiple audiences, the RP must verify its `client_id` appears in `aud`, and check `azp` per OIDC and local policy. If `aud=api://orders` **without** `portal-bff`, the token must be rejected for login even if validly signed.

### 6.2. Never let unverified data decide connection endpoints

**Dangerous mistake:** reading `iss` or `jku`/`x5u` from an unverified JWT and making an HTTP request to that URL for keys. That invites SSRF, trusted-issuer bypass, or confusion across multiple OPs.

Instead, the RP already chose the **expected issuer** from trusted registration/discovery at authentication start; the JWKS URI must come from **verified and allowlisted** OP metadata with configuration binding. Key rotation should use bounded caching/refreshes, never trusting a foreign issuer's key merely because `kid` matches.

## 7. `state`, `nonce`, PKCE, and issuer binding: four distinct layers

OIDC typically generates multiple random values before redirecting. Never treat them as interchangeable.

| Value/control | Where does it appear? | What does it protect? | What it does not solve alone |
| --- | --- | --- | --- |
| **`state`** | Authentication Request → Authentication Response. | Links callback to the right transaction/browser session, preventing login CSRF and response injection. | Does not verify ID Token signature or prevent code interception. |
| **PKCE `code_verifier`/`code_challenge`** | Challenge at authorization endpoint; verifier at token endpoint. | Binds **authorization code exchange** to the client holding the transaction's verifier. | Does not authenticate subject and does not protect AT/RT stolen after issuance. |
| **OIDC `nonce`** | Authentication Request → `nonce` claim in ID Token per profile. | Links **ID Token** to Authentication Request, curbing ID Token replay/substitution. | Does not replace callback `state`/session binding or code PKCE. |
| **Issuer binding** | Expected issuer in transaction, issuer assertion/ID Token metadata. | Prevents accepting responses from wrong OP or exchanging codes at rogue endpoints when supporting multiple ASs. | Does not grant consent, scopes, or API access permissions. |

**Example RP-side transaction:**

```json
{
  "transaction_ref": "login-tx-9d3c",
  "browser_session_ref": "pending-session-ref",
  "expected_issuer": "https://identity.example.com",
  "client_id": "portal-bff",
  "redirect_uri": "https://portal.example.com/callback",
  "response_type": "code",
  "state_ref": "state-ref-in-private-store",
  "nonce_ref": "nonce-ref-in-private-store",
  "pkce_method": "S256",
  "pkce_verifier_ref": "protected-verifier-ref",
  "created_at": "2027-01-15T10:00:00Z",
  "status": "PENDING"
}
```

This is **illustrative metadata**: raw `state`/`nonce`/`code_verifier` values must exist where the RP or SDK can check them, yet **never enter public audit logs**. In production, the transaction store needs TTLs, encryption/access control, browser session binding, and one-time consumption.

### 7.1. Login CSRF / unsolicited authentication response

An attacker tries to push their own authorization response into the victim's browser so the app creates a session for the wrong account. If the RP merely sees `code=...` and exchanges it for an ID Token without checking **transaction state**, it risks **session swapping/login CSRF**.

A secure callback must:

1. Look up the pending transaction **of the current browser**, never an arbitrary transaction controlled by query parameters.
2. Verify `state` matches, is unexpired, and is unconsumed.
3. Confirm expected issuer/endpoint; never send code/verifier to a token endpoint outside trust configuration.
4. If `error` is present, handle error without creating a session.
5. If code is present, exchange code with PKCE and client authentication if applicable, then verify the ID Token.
6. Create/rotate the session **only when prior steps PASS**; invalidate or consume the pending transaction to block replay.

**Never verify `state` after already creating the login session.** A processing-order flaw can turn an unsolicited response into a trusted identity.

### 7.2. AS mix-up when an RP supports multiple OPs

Suppose an RP integrates `identity.example.com` and `login.partner.example`. If a callback carries only a code and the RP does not know which OP issued it, it could submit code/verifier to the wrong token endpoint (authorization server mix-up).

**Mitigation:** when initiating the request, store **expected issuer** and trusted token endpoint with the transaction. Verify the issuer in the authorization response per **RFC 9207** if supported by the OP or an equivalent profile defense, and then **verify `iss` in the ID Token** after token exchange. Never pick the token endpoint from an unverified `iss`.

In a multi-OP system, `state` must also pinpoint the right **transaction/OP**, not merely signify "a login page was opened at some point".

### 7.3. Single-use nonce and its limits

If the RP sends `nonce=N1`, the ID Token must carry the corresponding bound value per OIDC; the RP must reject an ID Token carrying `nonce=N2` or missing nonce when required by profile. Nonce needs high entropy and **must be bound to the transaction**, not a system-wide constant.

`nonce` **does not replace PKCE**. In Code Flow, nonce binds the ID Token when used; PKCE protects code exchange. In implicit/hybrid deployments, `nonce` is a key OIDC requirement to mitigate token replay, yet still does not make front-channel access tokens a preferred design.

### 7.4. Replayed callbacks

Callbacks can be replayed via browser reload, network retries, or an attacker:

```text
T0  GET /callback?code=K&state=S
T1  RP verifies state and exchanges code successfully.
T2  RP consumes transaction, establishes session.
T3  GET /callback?code=K&state=S a second time.
```

At T3, the RP must **reject/not create a new session from an already-used response**. The OP must also reject reuse of the authorization code. Never retry code exchange indefinitely when `invalid_grant` occurs.

## 8. Authentication Error Response and `prompt=none`

An OP can reject a request before issuing code/tokens: user denies consent, login requires interaction, client is invalid, or policy disallows it. **An error response must also be transaction-bound**, never treated as a signal that "the user logged in".

### 8.1. `access_denied` error at the authorization endpoint

When the redirect URI is verified and the OP is permitted to return errors there:

```http
HTTP/1.1 302 Found
Location: https://portal.example.com/callback?error=access_denied&state=<original-state>
Cache-Control: no-store
```

The RP must check `state` just as on success, then record an **authorization denied** outcome without creating a session, exchanging a code, or echoing raw URLs/tickets with sensitive parameters.

**Important:** when `redirect_uri` is invalid or does not belong to the client, the OP **must not redirect to an attacker-supplied URI** just to deliver errors. In that case, the OP handles the error on its own domain or appropriate secure channel.

### 8.2. `prompt=none` and OIDC errors

`prompt=none` asks the OP to process authentication/authorization **without user interaction**. It **does not mean** bypassing authentication, consent, or MFA policy.

```http
GET /authorize?response_type=code&scope=openid&client_id=portal-bff&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&state=<state>&code_challenge=<challenge>&code_challenge_method=S256&prompt=none HTTP/1.1
Host: identity.example.com
```

If unable to complete silently, the OP may return:

| Error | Meaning in OIDC | Appropriate action |
| --- | --- | --- |
| **`login_required`** | Login/reauthentication needed while `prompt=none` forbids interaction. | RP transitions to a controlled interactive login if UX permits. |
| **`consent_required`** | User consent needed and cannot be obtained silently. | Start an authorization request with valid interaction/consent. |
| **`interaction_required`** | Other interaction needed such as step-up, method choice, or policy. | Never assume user is logged in; start a suitable fresh flow. |
| **`account_selection_required`** | OP needs user to choose an account. | Switch to an interactive flow and verify the final subject. |

These errors do not imply a wrong password. The RP **must not retry `prompt=none` continuously**, must not log in with a stale invalid access token, and must not fall back to **ROPC/password grant** to avoid interaction.

### 8.3. Other OAuth errors that may appear

| Error code | Common source | Note |
| --- | --- | --- |
| `invalid_request` | Missing/malformed auth request parameter or invalid token request. | Do not return credential, verifier, or code details. |
| `invalid_scope` | Client requests scope disallowed by AS. | Never self-grant missing scopes by tampering with JWTs. |
| `unsupported_response_type` | OP does not support requested response type. | Choose flow per OP metadata and client registration. |
| `unauthorized_client` | Client not permitted to use that flow/grant. | Never embed a shared secret in an SPA to "make it confidential". |
| `server_error` / `temporarily_unavailable` | OP error or temporary unavailability. | Controlled retry with a **new** transaction if needed. |
| `invalid_grant` (token endpoint) | Bad/expired/used code, redirect/PKCE, or binding mismatch. | Never create a session; never retry code infinitely. |
| `invalid_client` (token endpoint) | Confidential client authentication failed. | Fix registration/secret/key; never turn into admin access. |

**Do not confuse** authorization endpoint errors with token endpoint errors. For `response_type=code`, authorization endpoint errors return to the RP via the browser; token endpoint errors are direct HTTP responses to the client exchanging the code.

### 8.4. Rule for session creation on errors

A dangerous situation:

```text
RP sees callback with valid query state
-> creates user session from self-asserted login_hint/sub
-> OP returned access_denied or token exchange failed
```

This is **fail-open**. Sessions may be created only after a **valid authorization transaction, successful code exchange, and ID Token verification against the right OP/client/subject** per profile. If the user already held an old session, error handling must never elevate privileges or switch accounts erroneously.

## 9. Legacy implicit/hybrid: verifying `at_hash` and `c_hash`

Flows delivering an ID Token in the authorization response need extra checks because tokens/codes traverse the browser front-channel. This section supports **reading legacy systems** and migrations, **not recommending new implicit deployments**.

### 9.1. When is a hash claim mandatory?

| Authentication Response | Front-channel ID Token? | Required hash verification |
| --- | --- | --- |
| `response_type=id_token` | Yes. | No companion code/access token requiring `c_hash`/`at_hash`. Still verify signature, issuer, audience, nonce, expiry. |
| `response_type=id_token token` | Yes, with access token. | **`at_hash`** of the access token received from the authorization endpoint. |
| `response_type=code id_token` | Yes, with code. | **`c_hash`** of the authorization code received in the same response. |
| `response_type=code id_token token` | Yes, with code and access token. | **`c_hash` and `at_hash`** per profile. |
| `response_type=code` | No; ID Token from token endpoint. | `c_hash` is not a front-channel requirement; `at_hash` in token response depends on case/profile. |
| `response_type=code token` | No front-channel ID Token; ID Token arrives at token endpoint. | Do not misapply front-channel ID Token hash rules to responses lacking an ID Token there. |

Deploy legacy response types only when OP/client profiles strictly require them and proper threat models/validators exist. Never "optimize" an app by enabling `id_token token` just to save one HTTP request.

### 9.2. Computing hash binding with `RS256`

For an ID Token signed with `RS256`, compute the matching hash as:

```text
digest = SHA-256(ASCII(authorization_code or access_token))
left_half = first 16 bytes of the 32-byte digest
hash_claim = BASE64URL-ENCODE(left_half) without padding

c_hash  = hash_claim(authorization_code)
at_hash = hash_claim(access_token)
```

**Never** run `SHA256` over the JWT payload or issuer. Use the **exact raw byte representation of the code/access token** as received. For other JWS algorithms, the hash algorithm must match the OIDC specification/profile rather than assuming every `alg` uses SHA-256.

Java pseudocode for testing purposes:

```java
String oidcHashForRs256(String tokenOrCode) throws Exception {
    byte[] value = tokenOrCode.getBytes(StandardCharsets.US_ASCII);
    byte[] digest = MessageDigest.getInstance("SHA-256").digest(value);
    byte[] leftHalf = Arrays.copyOf(digest, digest.length / 2);
    return Base64.getUrlEncoder().withoutPadding()
        .encodeToString(leftHalf);
}

// After verifying ID Token signature and claims:
requireEqual(idToken.claim("c_hash"), oidcHashForRs256(codeFromCallback));
requireEqual(idToken.claim("at_hash"), oidcHashForRs256(accessTokenFromCallback));
```

This is **RS256 illustrative only**. In production, use an **OIDC library** understanding flows/algs, validating required claims and input encoding. Do not call both `requireEqual` assertions unless the flow returns both code and access token alongside the ID Token; check only the hashes actually required.

### 9.3. Does hash binding replace PKCE or state?

**No.** `at_hash`/`c_hash` bind front-channel values to the **verified ID Token**. PKCE protects authorization code exchange at the token endpoint; `state` protects transaction/callback binding, and `nonce` binds the ID Token to the request. A proper hybrid app still needs every control applicable to that profile.

If an RP receives a front-channel ID Token with a valid `c_hash` yet wrong `nonce`, it **must still reject**. If `state` is wrong, never "rescue" the response because `at_hash` matches.

## 10. Pattern for handling Authentication Response in a Java BFF

In a **Backend for Frontend (BFF)**, the browser only goes through redirect/callback and receives a **session cookie**; the backend holds client credentials, PKCE verifiers, token responses, and refresh tokens in a suitable server-side store.

### 10.1. Callback handler pseudocode

This is **illustrative logic**, not built-in Java/Spring APIs or production code; use a vetted OAuth/OIDC SDK.

```java
void handleOidcCallback(HttpRequest request, HttpResponse response) {
    PendingLogin tx = pendingLoginStore.forCurrentBrowserSession(request);
    requireNotExpiredAndNotConsumed(tx);

    // State must match transaction initiated by this exact browser.
    requireEqual(tx.state(), request.query("state"));
    verifyAuthorizationResponseIssuerIfSupported(request, tx.expectedIssuer());

    if (request.query("error") != null) {
        pendingLoginStore.consume(tx);
        throw publicSafeOidcError(request.query("error"));
    }

    String authorizationCode = requireNonEmpty(request.query("code"));

    // Token endpoint comes from transaction's trusted OP config.
    TokenResponse tokenResponse = trustedOidcClient.exchangeCode(
        tx.expectedTokenEndpoint(),
        authorizationCode,
        tx.redirectUri(),
        tx.codeVerifier(),
        tx.confidentialClientAuthentication()
    );

    VerifiedIdToken id = trustedOidcVerifier.verify(
        tokenResponse.idToken(),
        tx.expectedIssuer(),
        tx.clientId(),
        tx.expectedNonce(),
        tx.requiredAuthTimeAndAcrPolicy()
    );

    // Subject identity is bound to the issuer.
    SubjectKey subjectKey = new SubjectKey(id.issuer(), id.subject());

    // Pseudocode: must handle concurrency atomically.
    pendingLoginStore.consume(tx);
    Session session = sessionService.createWithRotatedSessionId(subjectKey);
    tokenVault.store(session.id(), tokenResponse); // Never expose raw AT/RT to JS.

    response.setProtectedSessionCookie(session.id());
    response.redirectToValidatedInternalReturnPath(tx.returnPath());
}
```

**Architectural notes:**

- `verifyAuthorizationResponseIssuerIfSupported` compares only against the pre-selected issuer; never treat an unverified query `iss` as the source for JWKS/token endpoints.
- `trustedOidcVerifier.verify` must verify signature/`alg`/issuer/audience/expiry/nonce and profile rules; **never just parse Base64URL**.
- Callback and session creation must enforce **one-time** state, TTL, and concurrency safety between two HTTP requests. The abbreviated snippet does not fully depict atomicity/transactions.
- Never assign `sub` from an arbitrary access token during OIDC login; token type/audience must match.
- In `response_mode=form_post`, the callback reads the **form body** instead of `query` while still verifying the exact same bindings and CSRF/transaction protections.

### 10.2. Spring Security and production libraries

In Java/Spring, use the framework's **OAuth 2.0 Login/OIDC client** or an equivalent library so the system handles:

- Authorization request repository (`state`, PKCE) and callback verification.
- Client registration, trusted issuer/JWKS, client authentication, and code exchange.
- ID Token validation, OIDC principal, and user sessions per configuration.
- OAuth/OIDC errors, cookies/sessions/CSRF, and logout aligned with the threat model.

**Business authorization** must still be added: API scopes/audiences, owner/tenant/ACLs, fresh MFA requirements, and data protection. Never treat a valid OIDC principal as an automatic pass to `/admin`.

### 10.3. Multiple tabs and concurrent logins

If a user opens two login tabs:

```text
Tab A -> stateA, nonceA, codeVerifierA, issuerA
Tab B -> stateB, nonceB, codeVerifierB, issuerB

Callback A: must use only transaction A.
Callback B: must use only transaction B.
```

Never store a shared `currentNonce`/`currentVerifier` variable where Tab B overwrites Tab A. If Callback A receives nonce B or verifier B, the RP must reject the transaction, **never skipping checks because "login succeeded at the OP"**.

## 11. Establishing RP sessions after Authentication Response

An **OP session** and an **RP application session** are distinct:

- An OP session tracks whether the user authenticated at the OP/IdP and can use SSO per policy.
- An RP session is created once the RP receives an **Authentication Response for a valid transaction** and verifies the ID Token.
- Logging out of the RP **does not automatically log out of the OP/SSO everywhere**, and conversely an OP session expiring does not immediately invalidate the RP session unless sync/session policies exist.

### 11.1. Sample session cookie

```http
Set-Cookie: __Host-rp-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

In production deployments:

- `Secure` requires encrypted transport per browser rules.
- `HttpOnly` limits JS reading the cookie value, **yet does not stop XSS from issuing requests using the active session**.
- `SameSite` mitigates certain CSRF vectors; state-changing requests still need CSRF protection/Origin policies per architecture.
- `__Host-` requires `Secure`, `Path=/`, and no `Domain` attribute in supporting browsers.
- Rotate session ID after login/privilege escalation, enforce inactivity/absolute TTLs, handle logout/revocation, and isolate sessions across tenants/accounts when needed.

This cookie **should not contain raw ID Tokens, access tokens, refresh tokens, or client secrets** in a value the browser sends to unnecessary endpoints. The BFF stores tokens in a **server-side token vault**, while the browser holds a session reference.

### 11.2. Refresh and post-login token lifecycle

When an access token expires:

1. The RP/BFF uses a refresh token **if issued** to obtain a new access token at the AS token endpoint, per binding and policy.
2. If the refresh token is revoked/reused/expired, the RP handles session/reauthentication safely; never fall back to ROPC.
3. When public clients receive refresh tokens, the AS needs replay protection via **rotation or sender-constraining** per OAuth Security BCP.
4. Revoking a refresh token does not immediately make every already-issued JWT access token fail at an RS doing offline signature/`exp` checks.
5. A new ID Token issued during refresh can still reflect an **older authentication event**; never infer from a successful refresh that the user just completed MFA again.

**Never send a refresh token to call a Resource Server.** The RS must verify JWT access tokens or opaque introspection for issuer, audience, expiration, scope, and resource permissions.

### 11.3. Logout and OP sessions

OIDC includes front-channel/back-channel/RP-initiated logout mechanisms depending on OP profile and system support. Never assume every OP supports the same mechanism. A design must distinguish:

- **RP logout:** close the app session, delete cookies/sessions, revoke AT/RT if supported by policy and endpoints.
- **OP logout:** terminate the SSO session at the Identity Provider per supported mechanism; may affect multiple RPs.
- **Session expiry:** RP sessions must still expire per the app's own policy, even if the OP session remains open.
- **Token revocation:** refresh token family/AT per AS/RS capabilities, not merely clearing browser caches.

Never trust `sid` or logout state from unverified claims; when using Session Management/Logout specs, apply all profile-specific validators.

## 12. Common mistakes when handling Authentication Responses

| Anti-pattern | Why is it wrong? | Remediation |
| --- | --- | --- |
| Callback has `code`, immediately create user session. | Code unexchanged, no ID Token verified; vulnerable to injection/replay. | Verify `state`/issuer, code exchange/PKCE, and ID Token before session. |
| Base64URL-decode ID Token and trust `sub` without verifying signature. | Readable JWT payload is not proof from OP. | Verify JWT/JWE/JWS per profile with trusted issuer keys. |
| Skip `iss` check because `aud` matches. | Token from another OP may be accepted wrongly. | Bind expected issuer in transaction and ID Token validator. |
| ID Token has `aud` of Billing API yet still logs into `portal-bff`. | ID Token is not aimed at this RP. | `aud` must contain exact client ID, right `azp` where applicable. |
| Treat `client_id` or `login_hint` in callback as user subject. | Client/request inputs, not user authentication proof. | Use only `iss`+`sub` from verified ID Token, with safe account binding. |
| Skip `nonce` because token is signed. | Unchecked binding between response and request increases replay/substitution. | For transactions with nonce, verify exact claim; obey implicit/hybrid rules. |
| Use one static `nonce` for all logins. | Nonce no longer isolates transactions, widening replay window. | CSPRNG and transaction-specific nonce. |
| Verify `state` without binding to browser session. | Another user's response can match a state in a shared pool. | Bind transaction to session/browser and consume once. |
| Public SPA hardcodes client secret and claims confidential. | Secret can be extracted from bundle. | Use public client Code + PKCE or true confidential BFF. |
| Trust ID Token with fresh `iat` as meaning user just did MFA. | Token may be minted from an old SSO session. | Verify `auth_time`, `acr`/`amr`, and verified assurance policies. |
| Accept old ID Token for new login while `exp` remains valid. | Missing transaction/nonce binding; risks session swapping. | Accept only within valid flow/protocol context, preventing replay. |
| Omit `c_hash`/`at_hash` in hybrid with front-channel token/code. | Fails to detect swapped code/AT relative to ID Token. | Enforce required hash claims per OIDC flow. |
| Require `at_hash` on every Code Flow ID Token from token endpoint. | Causes false rejections of valid ID Tokens lacking optional claim. | Distinguish front-channel hash rules from token-endpoint responses. |
| Use ID Token as `Authorization: Bearer` to APIs. | Wrong token purpose/audience; API suffers token confusion. | RS accepts only profile/`aud`-compliant access tokens. |
| Use unverified `email` as sole user key. | Emails change/get reused, not immutable identifiers. | Use `iss`+`sub` and proper account-linking workflows. |
| On `prompt=none` error, fall back to password grant. | Passes user password through client, breaking trust model. | Prompt interactive OP login or indicate sign-in is required. |
| RP selects token endpoint/JWKS from unverified response URL. | Leads to AS mix-up/SSRF/token exfiltration. | Use only pre-selected issuer/metadata and trust allowlists. |
| On OP `access_denied`, RP still keeps new admin session. | Error flow is not successful authentication. | Never elevate/create sessions; audit denial neutrally. |
| Log full callback URLs or token responses. | Leaks codes/ID Tokens/AT/RT to gateways/APMs/analytics. | Redact at every layer; log only safe correlation/references. |

### 12.1. Misunderstanding authentication vs authorization

```text
authentication_status = ID_TOKEN_VERIFIED
user_identity         = (issuer, subject)
requested_scope       = orders:read orders:admin
granted_scope         = orders:read
access_token_audience = api://orders

API request:
  PATCH /orders/101 -> require orders:write + object policy

Result: deny if scope/permission is missing, even if user logged in.
```

OIDC authentication answers **"which subject did the OP authenticate?"**. OAuth access tokens and Resource Server policies answer **"what may the client/subject do on this resource?"**. Both questions relate yet never replace each other.

## 13. Threat model: stolen, swapped, or replayed responses

### 13.1. Code interception

An attacker steals an authorization code from browser history, proxy logs, or redirect chains. While unexpired and lacking PKCE, the attacker tries exchanging it. With **PKCE `S256`**, a stolen code alone cannot be exchanged without the matching verifier.

**Prevention:** HTTPS, registered redirect URI matching, `state`, PKCE, short-lived single-use codes, redaction from gateway to APM. Never leak `code_verifier` alongside code in telemetry.

### 13.2. ID Token substitution / replay

An attacker feeds the RP a signed ID Token belonging to **another client/nonce/transaction**. If the RP checks only signature/`exp` while skipping `aud`/`nonce`, it may establish a session for the wrong subject.

**Prevention:** verify expected issuer, audience, per-request nonce, `auth_time`/acr if required, and one-time transaction state. Never accept ID Tokens from arbitrary request bodies as login proof unless implementing an explicitly authorized and fully verified profile.

### 13.3. Authorization Server mix-up

An RP uses multiple OPs, callbacks fail to bind expected issuers, or an attacker swaps ID Tokens/callbacks so the RP posts the code to the wrong token endpoint.

**Prevention:** each transaction stores its registered OP/issuer and token endpoint; bind issuer in the authorization response (RFC 9207 or equivalent profile control) and verify `iss` in the ID Token.

### 13.4. Login CSRF and account confusion

An attacker tricks the RP into accepting a response for the attacker's account inside the victim's browser session. Users sometimes end up logged into another account and leak data unintentionally.

**Prevention:** unpredictable `state`, session binding, PKCE, nonce, account binding, session ID rotation, and never reading subjects from query/email.

### 13.5. XSS in SPAs

Even with proper Code + PKCE, an XSS script in the browser can read/use active access tokens/ID Tokens in JS runtime or abuse the session. Neither `nonce` nor PKCE revokes execution capabilities of a compromised script.

**Prevention:** defense-in-depth XSS controls, platform CSP/Trusted Types, dependency hygiene, short token lifetimes, avoiding raw refresh tokens in JS-accessible storage when safer options exist, and considering a server-side BFF.

### 13.6. Compromised backend/BFF

A confidential client storing tokens/secrets backend-side is not invulnerable: over-privileged secret managers, APM token dumps, SSRF to token endpoints, session hijacking, or confused deputies can still lead to token theft/cross-tenant access.

**Prevention:** least privilege, encrypted/IAM-controlled token vaults, log redaction, strict issuer/redirect allowlists, session CSRF/Origin checks, mTLS/DPoP when suitable, and data permission checks at the RS.

### 13.7. Hash binding does not replace issuer verification

A `c_hash` matching a code is worthless if extracted from an **unverified ID Token** or an issuer the RP does not trust. Verification order must guarantee **trusted OP, signature/alg/claims**, and only then use `c_hash`/`at_hash` to bind front-channel artifacts.

```mermaid
flowchart TD
    A["OIDC Authentication Response<br/>arrives at callback"] --> B{"Pending transaction<br/>+ state valid?"}
    B -- No --> X["Reject, never create session"]
    B -- Yes --> C{"Expected issuer<br/>matches?"}
    C -- No --> X
    C -- Yes --> D{"OAuth/OIDC error present?"}
    D -- Yes --> E["Handle error safely<br/>no login"]
    D -- No --> F["Code exchange or<br/>front-channel validation per flow"]
    F --> G{"ID Token signature, iss,<br/>aud, exp, nonce valid?"}
    G -- No --> X
    G -- Yes --> H{"auth_time/acr, at_hash/c_hash<br/>valid if profile requires?"}
    H -- No --> X
    H -- Yes --> I["Establish session with (iss,sub)<br/>and proper app permissions"]
    I --> J["Call RS with separate access token<br/>RS re-checks aud/scope/object"]
```

General diagram; in **Code Flow**, the ID Token arrives via the token endpoint. In **legacy implicit/hybrid**, tokens may arrive via the front-channel, making flow-specific hash checks essential.

## 14. Practice scenario: RP, OP, and two APIs

Assume system:

```text
Trusted OIDC OP / issuer: https://identity.example.com
OIDC client:             portal-bff
OIDC redirect_uri:       https://portal.example.com/callback
Orders Resource Server:  api://orders
Billing Resource Server: api://billing
OIDC scopes:             openid profile
OAuth scopes:            orders:read, billing:approve
Flow:                    authorization_code + PKCE
```

### 14.1. User logs in for the first time

RP generates state/verifier/nonce and redirects to OP. User authenticates at OP; OP issues code, RP validates callback, exchanges code, verifies ID Token `iss=https://identity.example.com`, `aud=portal-bff`, nonce, and timestamps. RP establishes its own app session for `(iss,sub)` and calls Orders using an access token with `aud=api://orders`.

**Never collect user passwords at portal BFF** and never use the ID Token to call Orders API.

### 14.2. User already has an OP SSO session

RP starts a fresh Code + PKCE flow; OP reuses an active SSO session and returns a code without prompting for a password again. The ID Token has a fresh `iat` yet an older `auth_time`. If the portal requires fresh authentication to approve an invoice, it must apply `max_age`/assurance and verify the outcome rather than assuming "just did MFA" from the new code.

### 14.3. User denies order-read permission

OP returns `error=access_denied` with matching `state`. RP records the denial, skips code exchange, and never creates a new session from unverified claims. If the user had a prior app session, RP handles it per business policy, **never self-granting the denied scope**.

### 14.4. Client receives ID Token `aud=another-client`

Signature valid, issuer valid, exp valid, yet `aud` **does not contain `portal-bff`**. RP **must reject**, creating no session; this is cross-client token confusion.

### 14.5. User sends Orders access token to Billing

Orders access token carries `aud=api://orders`; Billing API expects `aud=api://billing`. Even though the same user's ID Token verified at the portal, Billing **must not accept** the Orders AT. The client must obtain a grant/token targeting Billing; the RS still verifies `scope=billing:approve`, tenant/owner, and business rules.

### 14.6. UserInfo returns a different subject than the ID Token

RP verifies ID Token `sub=user-42`, calls UserInfo with an access token, and receives `sub=user-99`. RP must **refuse to consume the UserInfo Response** because the subject does not match the verified ID Token. Never attach another subject's email/name to the current account.

### 14.7. Two concurrent logins: mixed-up nonces

Tab A starts with nonce A, Tab B starts with nonce B. Callback A receives an ID Token carrying nonce A, yet a bug uses code B/verifier B. PKCE/transaction checks or RP nonce validation must catch the mismatch. Maintain **state→issuer/nonce/verifier** strictly per transaction rather than overwriting shared variables.

### 14.8. OP returns `login_required` on `prompt=none`

No eligible SSO session exists. RP does not treat this as a wrong password, creates no session, and does not switch to ROPC. It can start a fresh interactive authentication flow per UX and policy, with **fresh state/PKCE/nonce**.

## 15. Authentication Response test matrix

Test setup:

```text
Expected issuer:       https://identity.example.com
OIDC client ID:        portal-bff
Redirect URI:          https://portal.example.com/callback
ID Token audience:     portal-bff
Access token audience: api://orders
New flow:              response_type=code + PKCE S256
Transaction:           stateS, nonceN, verifierV
```

Use only **test users and dummy tokens** in authorized environments. Never dump passwords, OTPs, real ID Tokens, access/refresh tokens, or raw codes/verifiers into test reports, screenshots, or issue trackers.

| Scenario | Expected outcome |
| --- | --- |
| Code Flow: valid callback `code` and `state`, PKCE code exchange succeeds, ID Token validates. | RP creates app session for `(iss,sub)`; uses **separate** access token for APIs. |
| Callback lacks pending transaction for current browser. | **Reject**, no code exchange, no session created. |
| Callback `state` wrong/missing/consumed. | Reject login CSRF/replay; never use code to create session. |
| Callback carries `error=access_denied` with valid `state`. | Log denial safely; **never** create new session or grant scopes. |
| Redirect URI unregistered/differs from AS-trusted value. | OP does not redirect code/error to arbitrary URI. |
| Authorization code expired or already exchanged once. | Token endpoint rejects `invalid_grant`; RP never retries same code infinitely. |
| PKCE `code_verifier` mismatches `code_challenge`. | OP rejects exchange; issues no ID Token/AT/RT. |
| Confidential client presents wrong secret/key. | OP rejects client authentication; issues no tokens. |
| ID Token has valid JSON JWT payload yet bad signature. | **Reject**, never create user principal. |
| ID Token uses `alg` outside allowlist/negotiated metadata. | Reject algorithm confusion; never trust self-asserted key/alg. |
| JWT header unknown `kid`, claims contain untrusted JWKS URL. | Never fetch keys from attacker URL; verify trusted issuer JWKS per policy. |
| ID Token `iss` belongs to another OP. | Reject even if `aud`/`sub`/signature are valid for that other OP. |
| ID Token `aud=another-client`. | Reject because `aud` lacks `portal-bff`. |
| ID Token multi-audience, `azp` differs from `portal-bff`. | Reject per OIDC/client policy; never accept token issued for another authorized party. |
| ID Token `exp` past or `iat` unreasonable outside policy. | Reject time validation; never allow unbounded clock skew. |
| Authentication Request sent nonce N, ID Token missing or carries nonce M. | Reject per nonce binding/profile. |
| Nonce string matches yet belongs to another pending transaction. | Reject because transaction/browser state mismatches. |
| User has SSO session; OP issues fresh ID Token with stale `auth_time`. | RP does not infer recent reauthentication; applies `max_age`/assurance if needed. |
| RP requires `max_age` yet token lacks `auth_time`. | Reject or handle per OIDC profile requirements; never confirm freshness. |
| RP requires high assurance, verified `acr` fails policy. | Deny step-up operation; request stronger authentication if supported. |
| ID Token has `amr` yet OP/profile defines no semantics for values. | Never assume same assurance as another provider. |
| UserInfo `sub` differs from ID Token `sub`. | Discard UserInfo claims, log anomaly safely. |
| `response_type=code id_token` ID Token lacks mandatory `c_hash`. | Reject hybrid response; never trust front-channel code. |
| Hybrid `c_hash` mismatches authorization code. | Reject code substitution. |
| Implicit/hybrid returns access token with ID Token yet missing/bad `at_hash` when mandatory. | Reject front-channel response. |
| Code Flow ID Token from token endpoint **lacks** `at_hash`. | Do not reject solely for lacking an optional claim in this case. |
| Client receives front-channel ID Token via fragment without checking `state`/`nonce`. | Security test FAILS; never create session. |
| OP returns `prompt=none` → `login_required`. | RP creates no new session; starts interactive login only when appropriate. |
| OP returns `prompt=none` → `consent_required`. | Never self-grant permissions; interactive consent per policy. |
| Browser POSTs `form_post` to callback with wrong `state`. | RP rejects; never trust POST just because path matches. |
| Browser replays callback code/state a second time. | Transaction consumed; no session created/re-exchanged. |
| RP supports two OPs and callback originates from unexpected issuer. | Reject AS mix-up before sending code/verifier to wrong destination. |
| RP login succeeds yet Orders access token sent to Billing API. | Billing rejects wrong `aud`/resource. |
| RP puts ID Token in `Authorization: Bearer` to Orders. | Orders rejects cross-token confusion. |
| Valid access token lacks scope or user does not own order. | RS denies access; authentication never replaces object-level authorization. |
| SPA stores raw refresh token in `localStorage` and XSS reads it. | Threat model test highlights risk; apply proper storage and replay protections. |
| Gateway logs full callback query or token endpoint response. | Security test FAILS; redact code, state, ID Token, AT/RT, and client credentials from the edge. |
| RP logout deletes cookie while refresh token/server session stays active. | Test revocation/session cleanup per policy; never assume token is invalidated automatically. |

### 15.1. Logic-level unit/integration test examples

```java
// JUnit pseudocode; fixtures/validators mocked for illustration.
@Test
void rejectsIdTokenFromOtherAudience() {
    FakeIdToken token = idTokenFixture
        .withIssuer("https://identity.example.com")
        .withAudience("another-client")
        .signedByTrustedTestKey();

    assertOidcRejected(() -> rpVerifier.verify(
        token, expectedIssuer, "portal-bff", nonceForCurrentTx));
}

@Test
void rejectsWrongNonce() {
    FakeIdToken token = idTokenFixture
        .withAudience("portal-bff")
        .withNonce("nonce-from-another-login")
        .signedByTrustedTestKey();

    assertOidcRejected(() -> rpVerifier.verify(
        token, expectedIssuer, "portal-bff", nonceForCurrentTx));
}

@Test
void callbackWithInvalidStateDoesNotCreateSession() {
    assertAuthorizationRejected(() ->
        rpCallback.handle("code-from-op", "wrong-state"));
    assertFalse(sessionRepository.createdForCurrentRequest());
}

@Test
void hybridRejectsWrongCodeHash() {
    FakeIdToken frontChannelIdToken = hybridFixture
        .withCodeHashOf("code-A")
        .signedByTrustedTestKey();

    assertOidcRejected(() ->
        hybridValidator.validate(frontChannelIdToken, "code-B"));
}
```

Classes `FakeIdToken`, `rpVerifier`, `rpCallback`, and `hybridValidator` are **test doubles**, not Spring Security APIs. Real integration tests need a lab/mock OP, keys, redirect URIs, PKCE, session cookies, nonces, and controlled key rotation.

### 15.2. Testing time boundaries

For `exp`/`iat`/`auth_time`, tests should use a **controllable clock**:

```text
ID Token exp = 10:15:00 UTC
RP clock     = 10:14:59 UTC -> acceptable if all other checks PASS
RP clock     = 10:15:00 UTC -> evaluate token expired per policy
RP clock     = 10:16:00 UTC -> reject, unless explicit bounded clock skew applies

max_age = 300 seconds
stale auth_time -> insufficient freshness despite fresh iat.
```

Clock skew tolerance must be **strictly bounded**, never allowing expired ID Tokens to stay valid indefinitely. Production must validate exact OIDC/SDK time checks rather than naive text comparisons.

## 16. Self-check questions

1. How does an OIDC Authentication Response in Code Flow differ from a Token Response?
2. When a callback carries a valid `code` and `state`, can the RP create a session yet? Why?
3. What does an ID Token prove, and what is an OAuth access token used for?
4. Why can't `state`, `nonce`, and PKCE completely replace one another?
5. When an RP integrates multiple OPs, at which steps must the issuer be bound?
6. For RP `client_id=portal-bff`, is an ID Token with `aud=api://orders` valid for login?
7. When must an RP inspect `azp`, and why must multiple audiences be handled carefully?
8. How do `auth_time` and `iat` differ? Does `prompt=login` prove MFA?
9. In which front-channel cases are `c_hash` and `at_hash` used?
10. Must a Code Flow ID Token from the token endpoint always include `at_hash`?
11. When the OP returns `login_required` for `prompt=none`, what should the client do?
12. Why must a UserInfo Response whose `sub` differs from the ID Token be rejected?
13. Why shouldn't an RP download JWKS from a URL specified in an unverified JWT header?
14. Is an OIDC-authenticated user automatically allowed to write every order in an API?
15. Does RP logout necessarily log out OP SSO or revoke every issued JWT access token?

**Answer hints:**

1. Authentication Response is the front-channel redirect with code/state or error; token response is the code-exchange output carrying ID Token/AT and optionally RT.
2. Not yet. Transaction/issuer binding, PKCE code exchange, and ID Token verification are required before creating a session.
3. ID Token serves RP authentication verification; access token serves Resource Server API authorization.
4. `state` binds callback to session, PKCE binds code exchange to verifier, `nonce` binds ID Token to authentication request.
5. Expected issuer must be stored from the request, checked on the authorization response per profile, and verified against ID Token `iss` after exchange.
6. No. ID Token `aud` must contain the RP's client ID, not just an API audience.
7. In multi-audience tokens/`azp` cases per OIDC; prevents tokens issued for another authorized party from being accepted.
8. `auth_time` is when the user actually authenticated at the OP; `iat` is when the token was issued. `prompt=login` does not prove MFA by itself.
9. `c_hash` when code accompanies a front-channel ID Token; `at_hash` when an access token accompanies a front-channel ID Token per OIDC Core.
10. No. Front-channel hash binding rules differ from Code Flow ID Tokens at the token endpoint.
11. Do not create a new session; when UX allows, start a new interactive flow per policy.
12. Because subject mismatch signals potential token substitution or cross-account data linkage.
13. Prevents SSRF/issuer spoofing and trust bypass; use metadata/JWKS only from a trusted issuer.
14. No. The RS must still verify an AT with right audience/scope and object-level authorization.
15. Not automatically. OP session, RP session, and access/refresh tokens have separate lifecycles/revocation per profile.

## 17. Implementation checklist

- [ ] Use **Authorization Code + PKCE `S256`** for new user-facing OIDC clients; never choose implicit just to skip a backend.
- [ ] Authentication Request sends `scope=openid`, `response_type=code`, `state`, PKCE, and `nonce` when required by profile/policy.
- [ ] Select OP/issuer and redirect URI **from trusted config**, never building endpoints from unverified callbacks/JWTs.
- [ ] Verify callback `state` bound to right browser session/transaction, TTL, unconsumed status, and expected issuer.
- [ ] Never create user sessions solely from callback `code`, `state`, `login_hint`, or unverified JSON.
- [ ] Exchange code at the right token endpoint; AS checks single-use code, client/redirect binding, PKCE, and client authentication if confidential.
- [ ] OIDC RP **verifies JWS/alg/JWKS signature** from trusted issuer; never accept `alg=none` outside controlled profiles.
- [ ] Verify ID Token `iss`, `aud`/`azp`, `exp`, `iat`, `sub`, `nonce` per transaction and profile.
- [ ] When fresh auth/assurance is required, verify `auth_time`, `acr`/`amr` per OP policy; never infer MFA from `iat` or code.
- [ ] For legacy implicit/hybrid, verify `at_hash`/`c_hash` in front-channel cases; do not misapply rules to Code Flow ID Tokens at the token endpoint.
- [ ] If using UserInfo, **UserInfo `sub` must match ID Token `sub`**; never use unverified email as the account key.
- [ ] Create RP session using verified **(`iss`, `sub`)** pair, rotate session ID, and set appropriate `Secure`/`HttpOnly`/`SameSite` cookies.
- [ ] Defend against login CSRF, AS mix-up, open redirects, code interception, token substitution, and replay.
- [ ] Handle authorization errors and `prompt=none`/`login_required`/`consent_required` **without** creating sessions or falling back to ROPC.
- [ ] With `response_mode=form_post`, process POST callbacks with proper transaction/cookie/CSRF checks, no body logging, and never treat POST as OP authentication.
- [ ] Never place raw ID Tokens, access/refresh tokens, authorization codes, verifiers, nonces, session cookies, or secrets in URLs/queries/logs/APMs/tickets.
- [ ] With a BFF, keep AT/RT and client credentials server-side with browser holding only session reference; defend against XSS, CSRF, and protect the token vault.
- [ ] With a public SPA, never embed shared client secrets; mitigate JS token exposure and refresh token replay via rotation/sender-constraining when AS issues RTs.
- [ ] RS accepts **access tokens** with matching `iss`, `aud`, token type, `exp`, scope, and owner/tenant/object policies; rejects ID Tokens as API bearer tokens.
- [ ] Manage logout, refresh/revocation, and TTLs for OP sessions/RP sessions/tokens independently; never assume revoking an RT invalidates every JWT AT.
- [ ] Test both success and negative paths: wrong state/nonce/issuer/aud/azp/signature/exp, wrong code/PKCE, hash binding, prompt=none, UserInfo mismatch, and cross-tenant API calls.

## Foundational references

- **OpenID Connect Core 1.0:** `3.1` Authorization Code Flow, `3.2` Implicit Flow, `3.3` Hybrid Flow, Authentication Responses, ID Token Validation, UserInfo, `nonce`/`auth_time`/`acr`/`amr`, `at_hash`, and `c_hash`.
- **OpenID Connect Discovery 1.0:** OP metadata, issuer, authorization/token/UserInfo endpoints, JWKS, and supported response types/modes.
- **OAuth 2.0 Form Post Response Mode:** returning authorization responses via form POST and redirect/CSRF protections.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** authorization endpoint, code grant, token endpoint, client authentication, and OAuth errors.
- **RFC 7636 — Proof Key for Code Exchange:** `code_verifier`, `code_challenge`, `S256`, and code-interception protection.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** PKCE, CSRF/AS mix-up defense, refresh token protection, and avoiding deprecated flows.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer identification in authorization responses when supported, mitigating mix-up.
- **RFC 7519 — JSON Web Token (JWT):** JWT claim types and time/issuer/audience checks.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** distinguishing access token profiles from ID Tokens used by OIDC RPs.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer` over HTTPS for Resource Servers, avoiding URL queries containing tokens.
- **RFC 7662 / RFC 7009:** Token Introspection and Token Revocation, handling opaque tokens/revocation state where supported.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting targeted resource/audience limits when AS supports it.
- **RFC 9449 / RFC 8705:** DPoP and mutual TLS sender-constrained access tokens per profile.
- **OWASP OAuth 2.0 Cheat Sheet / OIDC guidance:** checking state, PKCE, nonce, redirects, token storage, XSS, and session security.

**Remember:** An **Authentication Response** in OIDC is not automatically a valid ID Token: in **Authorization Code + PKCE**, the OP redirects **`code`/`state`** to the RP, the RP exchanges the code at the token endpoint, and then **verifies the ID Token** for issuer, signature, client audience, expiration, nonce, and authentication policy before establishing a session. Legacy implicit/hybrid flows introduce extra front-channel risks and require `at_hash`/`c_hash` checks in context. **Successful login is distinct from API permission**: Resource Servers must still verify **access tokens for right issuer, audience, scope, token type, expiration, and resource permissions**, while protecting storage, refresh, and revocation throughout the entire token lifecycle.
