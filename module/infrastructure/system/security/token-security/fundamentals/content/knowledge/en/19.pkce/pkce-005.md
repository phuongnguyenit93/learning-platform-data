# PKCE request and token exchange

## 1. What does PKCE protect in OAuth 2.0?

In the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, applications may use OAuth 2.0 to obtain **access tokens** for APIs, and OpenID Connect (OIDC) to authenticate users. **Proof Key for Code Exchange (PKCE)** per RFC 7636 adds a proof to the **Authorization Code grant**: the party redeeming the authorization code at the token endpoint must know a random secret value committed at the start of the authorization request.

An authorization code is returned via a browser, redirect URI, or handoff mechanism between an application and the OS. If an attacker obtains the code before the legitimate client redeems it, and the token endpoint requires only the **code**, the attacker can attempt to exchange it for an access token/refresh token. With proper PKCE, a stolen code **by itself** is insufficient: the AS additionally verifies `code_verifier`, which the legitimate client generated and retained since initiating the transaction.

Example of application `sales-dashboard` using a browser to request scope `orders.read` for `orders-api` from AS `https://auth.example.test`:

~~~text
Client generates random code_verifier (kept secret).
Client computes code_challenge = BASE64URL(SHA256(code_verifier)).
Client sends code_challenge in /authorize.
AS binds code_challenge to the authorization code.
Client receives code via redirect.
Client POSTs code + code_verifier to /token.
AS recomputes challenge and compares; only then issues token.
~~~

**PKCE does not make an authorization code or access token immune to theft.** It reduces the ability to **redeem an intercepted authorization code**; an issued bearer access token can still be replayed if exposed. Nor does it replace redirect URI validation, client authentication, `state`, OIDC `nonce`, issuer, audience, scope, expiration, or authorization at the resource server.

> **Central rule:** **`code_challenge` travels in the authorization request; `code_verifier` is sent only to the token endpoint over a secure connection when exchanging the code.** The AS must bind both values to the **exact same authorization code** and reject any exchange failing that binding.

### Objectives after this lesson

1. Understand the structure of `code_verifier`, `code_challenge`, and `code_challenge_method=S256`.
2. Construct both HTTP requests accurately: **authorization request** and **code-exchange token request**.
3. Explain how the AS stores challenges per transaction, verifies the verifier, and enforces single-use codes.
4. Distinguish PKCE from `state`, OIDC `nonce`, client secret, redirect URI, and RFC 8693 Token Exchange.
5. Implement with Java/Spring Security and test code interception, mismatch, downgrade, and concurrency failures.
6. Understand the boundary for continuing to protect JWT/opaque access tokens and refresh tokens after PKCE succeeds.

## 2. Roles and terminology in the PKCE flow

PKCE appears in the OAuth **Authorization Code** flow, involving these roles:

| Role/value | Function | Example |
| --- | --- | --- |
| **Resource Owner** | Entity authorized to grant access to resources | Alice |
| **Client** | Application requesting access, initiates PKCE | `sales-dashboard` |
| **Authorization Server (AS)** | Handles authorization requests, issues codes and tokens | `auth.example.test` |
| **Resource Server (RS)** | API validating access tokens and deciding permissions | `orders-api` |
| **`code_verifier`** | Random secret per authorization transaction, kept client-side | 43–128 unreserved chars |
| **`code_challenge`** | Public commitment derived from verifier, sent to AS | Base64url of SHA-256(verifier) |
| **`code_challenge_method`** | Algorithm AS uses to check verifier | `S256` |
| **`authorization_code`** | Short-lived, single-use credential exchanged for tokens | `CODE-EXAMPLE` |
| **`state`** | Binds authorization response to transaction/CSRF defense | Per-session random state |
| **`nonce` (OIDC)** | Binds ID token to authentication request in applicable profiles | Random nonce |

**Public clients** such as SPAs, mobile, and desktop apps cannot protect a client secret embedded in distributed code. PKCE enables public clients to use the code flow without relying on a shared secret. **Confidential clients** such as backends/BFFs can hold client credentials and should still use PKCE; the two mechanisms mitigate different risks.

### 2.1. PKCE binds to one transaction, not globally to the app

Alice opens two login tabs in the same client:

~~~text
Tab A: state-A, verifier-A, challenge-A
Tab B: state-B, verifier-B, challenge-B
~~~

Each callback must retrieve the **exact verifier** for its own authorization transaction. A static `code_verifier` for the entire app, all users, or the entire runtime defeats code-interception protection. A client with thousands of users must never share one verifier across all logins.

### 2.2. PKCE differs from passwords and JWT signatures

`code_verifier` is proof for **exchanging one authorization code**, not a user password, client secret, JWT signing private key, or refresh token. The AS uses code/verifier to decide token issuance; afterward, the RS does not ask for `code_verifier` when the client calls the API. The RS verifies the **access token** via JWT/JWKS or opaque introspection, then checks `iss`, `aud`, `exp`, `scope`, and business permissions.

## 3. Generating `code_verifier` and `code_challenge` per RFC 7636

### 3.1. Syntax and entropy rules

RFC 7636 specifies `code_verifier` as a string of **43–128 characters** from the URI **unreserved** set:

~~~text
ALPHA / DIGIT / "-" / "." / "_" / "~"
~~~

The verifier must have high entropy and be created with a **cryptographically secure random number generator (CSPRNG)**. The RFC-recommended approach is to generate **32 random octets** (256 bits) and **Base64url-encode without padding**, yielding **43 characters**. Do not use timestamps, single UUIDs, usernames, a counter, `Math.random()`, or the hash of a predictable value like a session ID.

Mathematical expression:

\[
\text{code\_verifier}=\operatorname{BASE64URL\_NO\_PAD}(\operatorname{CSPRNG}(32\ \text{bytes}))
\]

**A length of 43 characters does not itself prove randomness**. A string of 43 `"A"`s meets the character count yet is not a secure verifier. Use a genuine CSPRNG; do not restrict verifier entropy by drawing from only a few characters.

### 3.2. The `S256` method

With `code_challenge_method=S256`:

\[
\text{code\_challenge}=\operatorname{BASE64URL\_NO\_PAD}(
\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier})))
\]

Steps:

1. Represent the verifier as **ASCII octets** of the unreserved string.
2. Compute **SHA-256** over those exact bytes.
3. Encode the digest using **URL-safe** Base64: `+` becomes `-` and `/` becomes `_`; **omit `=` padding**.
4. Send the challenge and method `S256` to the authorization endpoint. **Do not send the verifier in the authorization URL.**

An S256 code challenge from SHA-256 (32 bytes) is always **43 characters** of unpadded Base64url.

### 3.3. RFC 7636 test vector

RFC 7636 Appendix B includes a value pair to verify encoding logic:

~~~text
code_verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge_method:
S256

code_challenge:
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

This is a **public test vector** and **must not be used as a real verifier**. If your program does not produce the matching challenge from the verifier above, check ASCII encoding, SHA-256, Base64url, and padding removal.

### 3.4. `plain` and downgrade

RFC 7636 also defines `plain`, i.e., `code_challenge=code_verifier`, yet `plain` exposes the verifier value in the authorization request. For new deployments, use **`S256`** and never silently fall back to `plain` or skip PKCE when an AS reports lack of support. If a client can use `S256`, letting an attacker downgrade the method undermines the protection goal.

The AS must store the **accepted method alongside the challenge**. Never trust a method arbitrarily declared by the client **at code exchange** to alter how validation runs; the token endpoint must apply the method bound to the authorization code at issuance.

### 3.5. Invalid input cases

The AS/client must reject:

- Verifiers under 43 or over 128 characters per RFC 7636.
- Characters outside the unreserved set, such as spaces, `+`, `/`, or `=` padding.
- Verifiers mangled by improper URL/form decoding, containing Unicode or line breaks.
- Challenges with invalid syntax/length for the method, or disallowed methods.
- Token requests missing a verifier when the code has PKCE bound.
- Attempts to use `plain` against a client/AS policy requiring `S256`.

Never use a string sanitizer to "fix" a malformed verifier into a different value; altering the verifier breaks challenge matching. **Regenerate the authorization transaction** when verifier data is corrupt.

## 4. Complete request sequence: /authorize → redirect → /token

### 4.1. Timeline diagram

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as orders-api
    C->>C: Generate state, code_verifier, code_challenge=S256
    C->>U: Redirect to authorization endpoint
    U->>AS: GET /authorize: client_id, redirect_uri, state, challenge, S256
    AS->>AS: Validate client, redirect, scope/resource, and policy
    AS->>U: Authentication, consent if needed
    U-->>AS: Complete login/consent
    AS->>AS: Generate authorization code + bind challenge/method/client/redirect
    AS-->>U: 302 to registered redirect_uri?code=...&state=...
    U->>C: Callback with code + state
    C->>C: Match state and retrieve exact verifier for transaction
    C->>AS: POST /token: code + code_verifier + client auth when needed
    AS->>AS: Verify single-use code, client, redirect, S256, grant
    AS-->>C: access_token (+ id_token/refresh_token if issued)
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Validate AT, iss, aud, exp, scope, domain ACL
    RS-->>C: Permitted resources
~~~

Crucial distinction: **the front-channel browser authorization request contains the challenge**, whereas the **token request** sends the verifier over an HTTPS channel from client to AS. An authorization code leaked from the redirect is insufficient for an attacker when PKCE binds properly.

### 4.2. Step A: create the transaction

The client prepares:

~~~text
expected_issuer = https://auth.example.test
client_id       = sales-dashboard
redirect_uri    = https://client.example.test/login/oauth2/code/company
requested_scope = openid orders.read
requested_aud   = orders-api (if AS supports resource indicator)
state           = random, bound to browser/session transaction
code_verifier   = random unreserved, 43–128 characters
code_challenge  = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

**Store the secret transaction in a place suited to the client type**:

- Backend/BFF: server-side session store; the browser receives only a session cookie.
- SPA: short-lived transaction cache partitioned by `state`, protected against XSS and tab collisions; never leak verifier to analytics/logs.
- Native: temporary protected state in app memory/secure storage if spanning app lifecycle, with OS redirect binding.

Never write `code_verifier` into authorization URLs, callback query strings, local analytics, proxy access logs, or error messages.

### 4.3. Step B: authorization request with challenge

Illustrative request; in practice parameters must be URL-encoded:

~~~http
GET /oauth2/authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&scope=openid%20orders.read&state=<opaque-state>&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

The AS must verify:

1. Client ID is registered and **`response_type=code`** is permitted.
2. `redirect_uri` matches a registered URI per policy, not an open redirect.
3. Requested scope/resource is valid for the client and RO permissions/consent.
4. `code_challenge` has valid format and `code_challenge_method=S256` is supported/required.
5. Transaction is bound to the AS issuer and required user authentication/authorization state.

The AS **does not assume the client owns the verifier just by seeing the challenge**: proof occurs **later**, at the token endpoint, when the client presents the verifier.

### 4.4. Step C: redirect response with authorization code

Once the user completes authentication/consent as applicable, the AS returns the callback:

~~~http
HTTP/1.1 302 Found
Location: https://client.example.test/login/oauth2/code/company?code=<one-time-authorization-code>&state=<opaque-state>
Cache-Control: no-store
~~~

The client verifies `state`, issuer/transaction binding, and callback conditions. The authorization code should be protected from logs, browser analytics, and referrer leakage; redirects must not route the code through open redirects or third-party scripts. PKCE **reduces the impact of code interception** yet does not justify intentionally exposing codes.

### 4.5. Step D: token request carrying code + verifier

A **public client** such as an SPA/native app sends a form request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=sales-dashboard&code=<one-time-authorization-code>&redirect_uri=https%3A%2F%2Fclient.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
~~~

In real requests, a public client must not treat a static client secret inside its bundle as confidential. For a **confidential client**, the token request must also use registered **client authentication** (e.g., `client_secret_basic`, private-key JWT, or mTLS) without putting secrets in the URL. When the authorization request included `redirect_uri`, the token endpoint checks the matching value per OAuth rules; do not swap in an arbitrary redirect URI during exchange.

**Send the verifier only to the trusted AS token endpoint over TLS with certificate/hostname validation.** Never place the verifier in authorization requests, HTTP Referer, custom headers sent to an RS, or another token-accepting endpoint.

### 4.6. Step E: AS validates PKCE before issuance

Logically, the AS performs:

~~~text
stored = lookupAuthorizationCode(code)
require stored is present, not expired, not consumed
require token request client matches stored client binding
require redirect URI binding matches authorization request
require code_verifier present and valid syntax

if stored.method == "S256":
    expected = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
else:
    reject unless a separately-approved method is supported

require constantTimeEquals(expected, stored.code_challenge)
atomically consume authorization code
issue access token with approved aud/scope/TTL
issue id_token and/or refresh_token only if grant + policy allow
~~~

This is **pseudo-code describing guarantees**, not a replacement for an OAuth library/transaction manager. Checking the code and **marking it used** must be race-safe across all AS nodes; two requests with the same code must never both mint tokens. If the verifier is wrong, the AS must reject the request and issue no AT/RT.

### 4.7. Step F: token response result

Example AS response:

~~~json
{
  "access_token": "<access-token-for-orders-api>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

With OIDC, `id_token` may be included; per grant and AS policy, `refresh_token` may also appear. **`code_verifier` must never be turned into a claim inside the access token for the resource server to verify.** PKCE binds **authorization code redemption at the AS**, not bearer token verification at the RS.

After receiving tokens, the client must store AT/RT according to client type and send AT only to the **right resource**. The RS validates issuer, JWT signature or opaque introspection, audience, expiration, scope, and subject/tenant/ACL; valid PKCE does not automatically make all of those valid.

## 5. "Token exchange" here does not mean RFC 8693

In the phrase **PKCE request and token exchange**, *exchange* primarily refers to **exchanging an authorization code for tokens** using `grant_type=authorization_code`. OAuth 2.0 also has a separate grant named **Token Exchange** under RFC 8693, used to obtain new tokens from a subject/actor token in service-to-service delegation scenarios.

| Criterion | Authorization code exchange with PKCE | RFC 8693 Token Exchange |
| --- | --- | --- |
| Grant type | `authorization_code` | `urn:ietf:params:oauth:grant-type:token-exchange` |
| Source credential | Authorization code, plus `code_verifier` | `subject_token`, optionally `actor_token` per profile |
| Why use it? | Complete user authorization flow to obtain AT | Controlled transition/contextualization of permissions to a new resource/actor |
| Characteristic params | `code`, `redirect_uri`, `code_verifier` | `subject_token`, `subject_token_type`, `resource`/`audience`, requested token type |
| Security rules | PKCE S256, redirect/client binding, one-time code | AS verifies subject/actor, client, permissions, audience, and delegated scope |
| Used for public SPA/native login? | Yes, this is the canonical case | Does not replace the login/code flow |
| Can self-escalate privileges? | No | Also no; requires explicit AS policy |

Example RFC 8693 *token exchange* (distinct from PKCE requests):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <service-client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<access-token-for-orders>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fpayments.example.test%2F&scope=payments.read
~~~

This request has no `code_verifier` because it is **not exchanging an authorization code**. Token Exchange is not necessarily available on every AS. When service A calls service B on behalf of a user, obtain a token with **audience B** and evaluate subject/actor per RFC 8693/provider, rather than forwarding an `aud=A` token to B and skipping audience validation.

## 6. Attack analysis: code interception and PKCE protection

### 6.1. Without PKCE

Suppose a native app uses the redirect scheme `com.example.sales:/oauth2redirect`. A malicious app on the same device hijacks the callback:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant C as Legitimate Native App
    participant AS as Authorization Server
    participant X as Malicious App
    C->>AS: Authorization request without PKCE
    AS->>U: Authentication / consent
    AS-->>X: OS misroutes callback containing CODE-1
    X->>AS: POST /token: code=CODE-1
    AS-->>X: Access token if other grants/bindings bypassed
    Note over X,AS: Without PKCE, a stolen code may be sufficient
~~~

Some code flows have **client authentication** and other bindings that can still prevent attacks in specific setups. The diagram highlights the particular risk of **public clients lacking a protected secret** and why PKCE binds codes to a dedicated verifier, rather than claiming every non-PKCE authorization code is unconditionally exchangeable.

### 6.2. With PKCE S256

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant X as Attacker capturing code
    C->>C: Generate verifier V; challenge C256=SHA256(V)
    C->>AS: /authorize?code_challenge=C256&method=S256
    AS->>AS: Store challenge binding on authorization code CODE-1
    AS-->>X: Attacker sees CODE-1
    X->>AS: /token: code=CODE-1, fake verifier Vx
    AS->>AS: S256(Vx) mismatches C256
    AS-->>X: invalid_grant / request rejected
    C->>AS: /token: CODE-1 + verifier V
    AS->>AS: Verify V, code unused, client/redirect
    AS-->>C: Tokens if grant remains valid
~~~

The AS may invalidate the code by policy after a failed attempt to mitigate online guessing/races; if an attacker submits a wrong verifier first, the real client may have to sign in again. **Protecting confidentiality and safe authorization outweighs keeping every callback succeeding.**

### 6.3. Which risks does PKCE reduce, and which does it not?

| Scenario | How does PKCE help? | Additional controls |
| --- | --- | --- |
| Attacker intercepts only the authorization code | Lacks verifier so cannot exchange code | Redirect URI, single-use code, client binding, TLS |
| Another app hijacks private URI callback | Can prevent code exchange while verifier stays secret | External browser, OS app links, `state`, and issuer binding |
| Malicious JavaScript steals **both code and verifier** | **Insufficient protection** | XSS mitigation, CSP, BFF, transaction storage |
| Attacker reads public challenge from /authorize | Practically infeasible to deduce strong verifier from S256 | 256-bit CSPRNG, avoid plain |
| Attacker changes authorization method to `plain` | Could expose verifier if AS/client allows downgrade | Client sends S256, AS requires S256 and blocks downgrade |
| Attacker steals access token post-issuance | PKCE **does not** prevent bearer replay | TLS, secure storage, AT TTL, DPoP/mTLS sender constraint |
| Attacker uses ID token as AT | PKCE does not enforce token purpose at RS | Token type, expected audience, OIDC/RS validation |
| Client calls wrong token endpoint due to mix-up/SSRF | May expose verifier/code to rogue endpoint | Trusted issuer, metadata validation, TLS, mix-up protection |
| Client escalates scope/audience | PKCE does not govern granted privileges | AS scope/resource policy and RS authorization |

### 6.4. Seeing the challenge does not mean knowing the verifier

With S256 and a random 256-bit verifier, the challenge can appear in the authorization URL and be observed while still remaining infeasible to brute force for the verifier. **Verifier secrecy** is what makes PKCE effective. If a client uses a trivial verifier like `"123456789..."` or sends the verifier in a browser query, an attacker can recover it even if S256 was declared.

### 6.5. PKCE cannot compensate for open redirects

If an AS accepts an arbitrary redirect URI such as `https://attacker.example.test/callback`, the authorization code can be sent straight to the attacker. PKCE might still block the code exchange if the attacker lacks the verifier, yet open redirects introduce authentication/response injection/phishing risks and reduce security to a single layer. **Redirect URI allowlists and exact matching policies remain mandatory.**

## 7. `state`, OIDC `nonce`, client authentication, and PKCE differ

Protection mechanisms operate across distinct boundaries:

| Mechanism | Created/checked where? | Primary objective | Common mistake |
| --- | --- | --- | --- |
| **PKCE** | Client creates challenge/verifier; AS checks at token endpoint | Bind authorization code to transaction verifier | Thinking PKCE replaces CSRF, client auth, or login |
| **`state`** | Client creates and verifies on authorization callback | Bind response to request/CSRF; support transaction correlation | Using static state or skipping state check |
| **OIDC `nonce`** | Client sends in auth request; verifies ID token when applicable | Bind ID token to authentication request/replay defense | Treating nonce as scope or replacing `state` everywhere |
| **Client authentication** | Confidential client proves identity at AS token endpoint | Verify registered OAuth client secret/key/certificate | Embedding `client_secret` in SPA and calling it confidential |
| **Redirect URI binding** | AS checks at auth and token steps | Prevent codes from being returned/exchanged for unregistered URIs | Allowing wildcard/open redirects |
| **Issuer/mix-up protection** | Client binds transaction to expected AS issuer | Prevent sending code/verifier to wrong AS | Trusting a user-controlled `iss` or token endpoint |
| **Token validation at RS** | Resource server | Verify token was issued for **this exact RS** with sufficient permissions | Checking signature only, skipping `aud`/scope/domain ACL |

### 7.1. State and PKCE can both be necessary

A client can implement PKCE accurately yet still accept a callback from **a different authorization transaction** if it skips checking `state` or issuer. PKCE must not be used as an excuse to drop client CSRF/mix-up protections. Conversely, a valid `state` does not stop an attacker who obtained a code and can exchange it at the AS without PKCE/proper bindings.

### 7.2. `nonce` belongs to OIDC semantics

When using `scope=openid` to authenticate a user, the client receives an ID token and must verify claims per the OIDC profile: issuer, audience, signature, timestamps, and `nonce` if sent/required. **Never use the ID token's `nonce` in place of `code_verifier`**; the token endpoint does not compute challenges from OIDC nonces.

### 7.3. PKCE on a confidential client is not a duplicate of client secret

A client secret or private-key JWT authenticates the **registered client**. PKCE confirms the party exchanging the code knows the **verifier of that specific authorization transaction**. If a browser-side code is intercepted, client authentication alone does not close all injection paths, whereas PKCE protects the code–transaction relationship. These mechanisms apply **together**, not as an either-or choice.

### 7.4. Layers of defense with multi-AS setups

If a client supports two ASs (`auth-a.example.test` and `auth-b.example.test`), each transaction must track:

~~~text
state → expected_issuer
      → client_registration
      → redirect_uri
      → code_verifier
      → requested_scope/resource
      → created_at / expiry
~~~

When a callback arrives, the client matches state and transaction issuer, never sending code/verifier to a different token endpoint. RFC 9207 defines issuer identification in authorization responses when supported by the AS; an app may also apply other mix-up defenses suited to its profile. **Never construct the token endpoint URL directly from an untrusted claim/request.**

## 8. How must the authorization server bind and consume the code?

A secure AS cannot simply store a `code → user_id` table. It must also check:

| Binding component | Reason |
| --- | --- |
| Authorization code ID / hashed secret | Look up the right transaction, avoid raw codes in storage/logs |
| Issuer, client ID | Which client/AS owns the code; prevent other clients from exchanging it |
| Redirect URI | Lock where the code was returned, verify on token request as needed |
| PKCE challenge and method | Prevent a second request from altering challenge/method |
| User/subject and authorization grant | Identify RO and approved consent/policy |
| Granted scopes and resource/audience | Never issue tokens exceeding authorized scope |
| Created/expiry/status | Short-lived, single-use, revocable code |
| Authentication/session context | Enforce session/assurance policies when required by AS |

### 8.1. Pseudo-state machine

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> EXPIRED: ttl exceeded
    ISSUED --> CONSUMED: Valid code + verifier + binding, atomic
    ISSUED --> REVOKED: Grant/session invalidated
    CONSUMED --> REUSE_DETECTED: Same code submitted again
    EXPIRED --> [*]
    REVOKED --> [*]
    REUSE_DETECTED --> [*]
~~~

This is a logical state model. An AS may choose to invalidate a code after multiple wrong verifier attempts; exact policies depend on security and anti-guessing requirements. Regardless of internal state names, **the same authorization code must never successfully exchange for tokens twice**.

### 8.2. Two concurrent requests exchanging the same code

~~~mermaid
sequenceDiagram
    autonumber
    participant C1 as Request A
    participant C2 as Request B
    participant AS as Multi-node token endpoint
    participant S as Shared grant storage
    par Concurrent redeem
        C1->>AS: CODE-1 + valid verifier
        C2->>AS: CODE-1 + valid verifier
    end
    AS->>S: Atomic compare-and-consume CODE-1
    S-->>AS: Only one request wins
    AS-->>C1: One request can receive tokens
    AS-->>C2: The other receives invalid_grant
~~~

In practice either request A or B may win; the diagram only illustrates **single-winner**. Use database transactions/compare-and-swap/centralized state or an appropriate multi-node mechanism. `synchronized` locks within a single JVM are insufficient when the AS scales horizontally.

### 8.3. Token issuance should share consistency with consumption

If an AS marks a code used and crashes before committing tokens, the client may lose a valid login attempt, yet **single-use must still never be broken** to unsafe-issue tokens a second time. The AS must design consistency across code consumption, issuance records, and recovery per storage architecture, avoiding states where one code yields multiple outcomes.

RFC 6749 requires authorization codes to be single-use. If an AS detects code reuse, it must reject it, and should revoke tokens previously issued from that code **if possible**, given the risk of code tampering or replay.

### 8.4. PKCE verification must not downgrade on errors

An AS might encounter an error case:

~~~text
authorization record: method=S256, challenge=C
token request:        code=CODE-1, code_verifier missing
UNSAFE fallback:      "PKCE failed; check client secret only"
~~~

If client registration requires PKCE or the authorization code has a challenge bound, a missing/wrong verifier **can never be treated as success**. Never skip PKCE because a client has a secret or because an AS node failed to read the challenge record. Missing/failed bindings must fail closed.

### 8.5. Store the verifier on the AS or client?

Normally the AS **stores challenge and method**, without needing to store plaintext `code_verifier`, because the client holds the verifier and presents it only at code exchange. The client never sends the verifier beforehand. This model avoids needlessly storing another secret on the AS. Any request body containing a verifier at the token endpoint must still be redacted from logs/tracing.

## 9. Common protocol errors during code exchange

| Scenario | Common error/outcome | Right behavior |
| --- | --- | --- |
| Missing or wrong `code_verifier` | Typically `invalid_grant` or equivalent AS error | Reject; issue no tokens |
| Malformed verifier syntax | `invalid_request` or `invalid_grant` depending on check location/profile | Reject; fix client rather than falling back |
| Used/expired authorization code | `invalid_grant` | Stop retrying same code; initiate new transaction |
| Code bound to client A yet B tries to exchange | `invalid_grant`/`invalid_client` per actual error | Reject cross-client binding |
| Redirect URI mismatch | `invalid_grant` or corresponding protocol error | Reject |
| Wrong confidential client auth | `invalid_client` | Never drop client auth or proceed as pseudo-public |
| Initial scope/resource request invalid | Authorization error per policy/`invalid_scope` as applicable | Do not self-escalate scope |
| Token endpoint timeout | AS may have committed, outcome unknown | Never blindly retry a single-use credential |
| Client uses token with wrong `aud` at API | Common `401 invalid_token` | Do not treat as PKCE error; request right audience via valid grant |
| API token valid yet lacks scope | Common `403 insufficient_scope` | Request valid permissions; do not alter verifier to escalate |

Exact error codes may vary by specification/step and AS; never write client logic assuming every PKCE failure returns a single HTTP status code. What matters is **issuing no tokens when binding fails** and leaking no raw codes, verifiers, or tokens in error messages.

### 9.1. Unknown outcome after HTTP timeout

Client sends:

~~~text
POST /token(CODE-1, V) → AS validated and issued tokens
AS → sends HTTP 200 yet network resets before client receives it
Client sees only timeout
~~~

If the client resends the same code, the AS may return `invalid_grant` because the code was consumed. **A timeout does not prove the request went unprocessed**. Clients should execute one redeem request per transaction, persist results/sessions immediately on success, and handle duplicate callbacks via stored state. If recovery is impossible, a fresh authorization flow may be needed; never ask the AS to relax single-use to re-issue tokens.

### 9.2. Do not confuse retries with code replay

Safe retries depend on grant semantics. `client_credentials` can request fresh tokens repeatedly using caching/single-flight; `authorization_code` is a **single-use** credential where retrying after an unknown outcome needs special handling. PKCE does not allow an authorization code to be used multiple times.

### 9.3. Safe error observability

Token endpoint logs may record:

~~~text
oauth_token_redemption_failed
grant_type=authorization_code
client_id=sales-dashboard
reason=PKCE_MISMATCH
correlation_id=<opaque-reference>
~~~

Do not log:

~~~text
code=<raw-authorization-code>
code_verifier=<raw-secret-verifier>
Authorization: Basic <client-credentials>
access_token=<raw-access-token>
refresh_token=<raw-refresh-token>
~~~

`correlation_id` should be a non-secret reference unusable as a credential. If event correlation is needed, use appropriate protected metadata/credential fingerprints; never put raw verifiers in logs just to debug.

## 10. PKCE across client types: SPA, native, and BFF

PKCE belongs to the Authorization Code flow, yet **how the verifier is protected and the code exchanged depends on client type**.

| Client | Who generates verifier? | Who stores verifier? | Who POSTs `/token`? | Primary risk |
| --- | --- | --- | --- | --- |
| **Pure browser SPA** | JavaScript app or trusted SDK | Temporary browser transaction storage | Browser public client | XSS, malicious extensions, multi-tab mix-up, and logged verifier |
| **Native mobile** | App with OS CSPRNG | App memory/secure storage when needed | Native public client | Redirect URI hijack, embedded webview, secrets in binary |
| **Desktop/CLI** | App/CLI with CSPRNG | Local runtime, transaction-bound | App public client | Loopback listener hijack, shell logs/history, insecure file cache |
| **Server-rendered web app** | Backend | Server session/token transaction store | Backend confidential client | Session fixation/CSRF, stale transaction, secret leak |
| **BFF** | Backend | Backend session store | Backend confidential client | Cookie/session CSRF/XSS, distributed session race |

### 10.1. SPA: public client, no embedded client secret

In an SPA, `code_verifier` is still created to protect the code, yet **it is not a safe secret against malicious JavaScript running on the same origin**. An XSS exploit can read transaction state, steal the verifier, or act directly on the session. Therefore:

- Prefer maintained OAuth/OIDC client libraries supporting Authorization Code + PKCE and proper state/issuer/nonce per profile.
- Create a verifier **per authorization request**, never a shared multi-tab global singleton.
- Mitigate XSS via encoding, proper CSP, dependency hygiene, and restricting third-party code.
- Keep verifiers/tokens out of URLs/analytics; protect refresh tokens per AS policy (rotation or sender constraint if applicable).
- If long-lived RTs are needed without keeping tokens in JS, consider a BFF.

### 10.2. Native: external browser and redirect URI

RFC 8252 recommends native apps use an **external user-agent** instead of an embedded webview. For redirects:

~~~text
App-claimed HTTPS URI: https://app.example.test/oauth/callback
Private-use URI scheme: com.example.sales:/oauth2redirect
Desktop loopback URI:   http://127.0.0.1:53621/callback
~~~

Native loopback HTTP on the device itself is an exception permitted by the profile for **local redirect URIs**, never plaintext HTTP to AS token endpoints/APIs. PKCE protects the code if another app attempts to receive the callback, yet the app must still:

1. Use OS-bound redirects/app links whenever possible.
2. Bind loopback listeners to `127.0.0.1`/`[::1]`, never exposing ports to the external network.
3. Verify `state` and expected issuer; use the verifier matching the exact authorization transaction.
4. Call the token endpoint over HTTPS with certificate/hostname validation.
5. Store access/refresh tokens in appropriate secure storage; avoid hardcoding secrets in the binary.

### 10.3. BFF: browser receives neither verifier nor OAuth tokens

In the BFF model, the backend manages the authorization transaction:

~~~text
Browser            BFF                       AS
   | GET /login      |                        |
   |---------------->| Gen V,C,state          |
   |<----------------| 302 /authorize (C)     |
   |----------------------------------------->|
   |<-----------------------------------------| 302 code,state
   | GET /callback   |                        |
   |---------------->| Load V by state        |
   |                 | POST /token(code,V)    |
   |                 |----------------------->|
   |                 |<-----------------------| AT/RT
   |<----------------| Session cookie         |
~~~

The browser may see the code in the callback URL, yet **must never receive `code_verifier` or RT from the backend in responses**. Token stores, session cookies, and CSRF defenses must be designed separately. An `HttpOnly` session cookie reduces JavaScript's ability to read the cookie directly, yet does not stop XSS from issuing requests on the user's behalf.

### 10.4. Do not misapply PKCE to Client Credentials or Refresh Token Grants

PKCE protects **authorization code redemption**. A service using `grant_type=client_credentials` has no authorization code to bind a challenge/verifier; it needs **client authentication and AS policy**, audience/scope. A client using `grant_type=refresh_token` must protect the refresh token, client binding, rotation/reuse detection, and timeouts/races, never sending a verifier from an old code flow to automatically make refreshing secure.

PKCE also **does not replace** DPoP/mTLS-bound access tokens. After the AS issues an AT, if bearer replay prevention is needed, use sender constraints per profile and verify proof at the RS; do not require the RS to hold the verifier.

## 11. Java 17+: generating PKCE S256 with CSPRNG

This is a plain Java example using CSPRNG, SHA-256, unpadded Base64url, and ASCII. In production, prefer maintained OAuth SDKs/frameworks to avoid duplicated code, though understanding the algorithm helps audit implementations.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class Pkce {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder BASE64_URL =
            Base64.getUrlEncoder().withoutPadding();

    public record Pair(String verifier, String challenge) {}

    public static Pair generate() {
        byte[] randomBytes = new byte[32]; // 256-bit entropy
        RANDOM.nextBytes(randomBytes);
        String verifier = BASE64_URL.encodeToString(randomBytes);
        String challenge = s256Challenge(verifier);
        return new Pair(verifier, challenge);
    }

    public static String s256Challenge(String verifier) {
        if (verifier == null
                || !verifier.matches("[A-Za-z0-9._~-]{43,128}")) {
            throw new IllegalArgumentException(
                    "Invalid PKCE code_verifier format");
        }

        byte[] input = verifier.getBytes(StandardCharsets.US_ASCII);
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(input);
            return BASE64_URL.encodeToString(digest);
        } catch (NoSuchAlgorithmException impossibleInNormalJava) {
            throw new IllegalStateException(
                    "SHA-256 is required by this environment",
                    impossibleInNormalJava);
        }
    }

    private Pkce() {}
}
~~~

**Points to note:**

- 32 bytes from `SecureRandom` are Base64url-encoded without padding into a 43-char verifier; no need to build random strings and then hash a predictable value.
- Regex `[A-Za-z0-9._~-]{43,128}` checks syntax, **not real entropy**. Randomness must rely on the CSPRNG source when creating the verifier.
- `StandardCharsets.US_ASCII` is right because unreserved contains only ASCII. Do not use the platform default charset.
- `Base64.getUrlEncoder().withoutPadding()` avoids `+`, `/`, and `=`, which are unsuitable for S256 challenges.
- `MessageDigest.getInstance("SHA-256")` is not a JWT signature; it simply creates a one-way commitment.
- Never log `Pair` objects (default records have `toString` exposing the verifier). In production, use a transaction class preventing secret serialization/logging, never print `pair` in debuggers/traces, and wipe state upon completion.

### 11.1. Testing against RFC 7636 Appendix B

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class PkceTest {
    @Test
    void matchesPublishedTestVector() {
        String verifier =
                "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
        assertEquals(
                "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
                Pkce.s256Challenge(verifier));
    }

    @Test
    void producesFreshWellFormedPairs() {
        Pkce.Pair a = Pkce.generate();
        Pkce.Pair b = Pkce.generate();
        assertTrue(a.verifier().matches("[A-Za-z0-9._~-]{43,128}"));
        assertEquals(43, a.challenge().length());
        assertEquals(Pkce.s256Challenge(a.verifier()), a.challenge());
        // Distinctness check serves as a smoke test;
        // security relies on CSPRNG rather than a single trial.
        assertTrue(!a.verifier().equals(b.verifier()));
    }
}
~~~

### 11.2. Storing transactions properly

On the client side, a transaction record might contain:

~~~json
{
  "state_ref": "<opaque-state-reference>",
  "expected_issuer": "https://auth.example.test",
  "registration_id": "sales-dashboard",
  "redirect_uri": "https://client.example.test/callback",
  "code_verifier": "<protected-verifier>",
  "challenge_method": "S256",
  "created_at": "2026-11-23T02:00:00Z",
  "consumed": false
}
~~~

The record above is illustrative, not a standard structure. `state_ref` must have appropriate randomness/transaction binding; the verifier must live in storage suited to the client type, with a short TTL, and **be deleted/consumed when the callback finishes or fails**. In multi-instance backends, do not keep the verifier only in one instance's memory if callbacks can hit another instance; use a protected shared session/transaction store or properly designed sticky routing.

### 11.3. Never use `toString` to debug the verifier

Java libraries may auto-serialize records/objects in debug logs or HTTP traces. If storing `Pair(verifier,challenge)`, avoid passing the object directly to logs. Even with trace spans, never set `code_verifier` or the authorization code as attributes. If debugging is needed, log safely:

~~~text
auth_txn_id = <non-secret-correlation-id>
pkce_method = S256
pkce_challenge_present = true
result = PKCE_VERIFIED | PKCE_MISMATCH | CODE_EXPIRED
~~~

## 12. Spring Security OAuth2 Client: enabling PKCE for code flow

Spring Security provides OAuth2 Login/OAuth2 Client abstractions to build authorization requests, exchange authorization codes, manage authorized clients, and integrate OIDC. **Avoid hand-rolling URLs, storing codes/verifiers manually, and posting tokens yourself when the framework handles it cleanly for your version.**

### 12.1. Backend client registration

Configuration example for a confidential client:

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-as:
            issuer-uri: https://auth.example.test
        registration:
          sales-dashboard:
            provider: company-as
            client-id: sales-dashboard
            client-secret: PLACEHOLDER_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders.read
~~~

`PLACEHOLDER_FROM_SECRET_MANAGER` is a **placeholder**, not a real client secret. Inject secrets from trusted storage, protect TLS endpoints, and never return secrets to the browser. `issuer-uri` uses trusted discovery metadata per framework; with multiple IdPs, bind the exact issuer/registration on callback.

### 12.2. AuthorizationRequestResolver using `withPkce()`

In Spring Security 6.x, customize the authorization request resolver to add PKCE to the code flow:

~~~java
@Configuration
@EnableWebSecurity
class OAuthLoginSecurity {

    @Bean
    OAuth2AuthorizationRequestResolver pkceResolver(
            ClientRegistrationRepository registrations) {

        DefaultOAuth2AuthorizationRequestResolver resolver =
                new DefaultOAuth2AuthorizationRequestResolver(
                        registrations,
                        "/oauth2/authorization");

        resolver.setAuthorizationRequestCustomizer(
                OAuth2AuthorizationRequestCustomizers.withPkce());
        return resolver;
    }

    @Bean
    SecurityFilterChain webSecurity(
            HttpSecurity http,
            OAuth2AuthorizationRequestResolver pkceResolver)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated());

        http.oauth2Login(login -> login
                .authorizationEndpoint(endpoint ->
                        endpoint.authorizationRequestResolver(pkceResolver)));

        return http.build();
    }
}
~~~

Meaning:

1. The resolver builds the registration's OAuth authorization request, adding `code_challenge` and `code_challenge_method=S256` per customizer.
2. The framework stores `code_verifier` as part of the authorization transaction to use when exchanging the code at the token endpoint per configured integration.
3. **Actually verify** that the authorization URL carries challenge/method and POST `/token` sends the verifier after callback, especially with custom session repositories, different Spring Security versions, or multiple nodes.
4. For **public clients**, built-in PKCE support may vary by client authentication method/version; verify the `S256` requirement with your AS and client registration. Never rely on assuming every framework version enables the exact same default.
5. This snippet needs imports and Spring OAuth2 client dependencies; it is not a complete setup for session/CSRF/multi-AS/BFF logout.

### 12.3. Inspecting authorization transaction storage

In a web session-based client, `OAuth2AuthorizationRequestRepository` links the authorization request to the callback. If replaced with a custom repository (database/Redis/cookie), protect:

- `state` with sufficient randomness, bound to the right browser/session, and single-use.
- `code_verifier` stored **with the transaction** and retrieved accurately at callback.
- Never encode the verifier **in plaintext inside URLs or unprotected client-visible cookies**.
- TTL, concurrency across browser tabs, and callback replay.
- Never send the verifier to a different AS when issuer/registration mismatches.

If the framework stores the authorization request in the HTTP session, disabling session storage or overriding the repository without PKCE attributes can cause `invalid_grant` at redemption. Never "fix" this by removing PKCE when callbacks lose sessions; fix transaction persistence.

### 12.4. OIDC integration

When adding the `openid` scope, Spring Security OAuth2 Login can process OIDC ID tokens per framework configuration. The client must still verify `iss`, `aud`, signature, expiry, and `nonce` per profile/transaction where applicable. The token used to call APIs **must be the access token**, not the ID token; the AT must have the right audience/scopes.

**PKCE is verified at the AS during code exchange; OIDC ID token validation occurs on the client.** Both steps may run in one login flow without conflating their roles.

## 13. Spring Authorization Server: enforcing PKCE at the AS

An AS must reject authorization/token requests violating PKCE policy. Spring Authorization Server offers `ClientSettings.requireProofKey(true)` on client registrations in supporting versions.

Example **public client** with authorization code + PKCE:

~~~java
RegisteredClient publicClient = RegisteredClient
        .withId(UUID.randomUUID().toString())
        .clientId("public-mobile-client")
        .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
        .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("com.example.sales:/oauth2redirect")
        .scope("orders.read")
        .clientSettings(ClientSettings.builder()
                .requireProofKey(true)
                .requireAuthorizationConsent(true)
                .build())
        .build();
~~~

This snippet assumes imports, AS authorization providers, and registration storage are configured. `ClientAuthenticationMethod.NONE` suits **public clients without a client secret**; do not apply it to confidential clients in place of their registered authentication method. `requireProofKey(true)` is an AS policy requiring PKCE, not an instruction to auto-generate verifiers for clients.

When the AS runs multiple nodes:

- The authorization code record must include client, redirect, scope/resource, and PKCE binding.
- Nodes must share storage or appropriate coordination so a code is redeemed **only once**.
- Challenge/verifier mismatches must not issue AT/RT.
- Never choose `plain` when the client/AS requires `S256`.
- Client/issuer/redirect bindings must not be skipped when requests pass through different proxies.
- All errors must be handled safely without returning verifiers/codes/tokens in response bodies/logs.

### 13.1. Independent issuer/JWKS checks

PKCE protects token issuance. If the AS signs JWT access tokens, the RS must still trust the right issuer, JWKS/signing keys, `aud`, `exp`, scope, and token profile. If the AS issues opaque tokens, the RS uses a configured and authenticated introspection endpoint; `active=true` does not automatically grant access to every resource.

**Enabling PKCE on the AS does not mean the resource server can skip token validation.**

### 13.2. PKCE is not a refresh token rotation mechanism

After a successful authorization code flow, the AS may issue an RT to the client per grant/policy. RT rotation, sender constraints, and replay detection are a **separate** concern, never automatically solved just because the initial code flow used `S256`. On logout, revoke RTs/grants per policy; never mint a new RT to "replace" a logged-out token.

### 13.3. Boundary with Resource Indicators

If a client requests `resource=https://orders.example.test/` under RFC 8707, the AS must verify the client/grant is authorized to request tokens for orders. PKCE does not elevate client privileges, and a successful code exchange **does not** prove scope/audience validity. At the resource server, the API must verify its own audience and object-level authorization.

## 14. Process for verifying a PKCE flow in integration

When integrating a new client with an AS, observe **both steps** without leaking verifiers/credentials to logs. Technical checklist:

### 14.1. Before opening the browser

1. Client registration points to the **trusted issuer/authorization endpoint/token endpoint** over HTTPS; server certificates are properly validated.
2. Client is permitted `authorization_code` and its registered redirect URI by the AS.
3. Client creates a **fresh** verifier per transaction, S256 challenge, and random state.
4. Challenge appears in `/authorize` request; verifier does **not** appear in the URL.
5. Transaction storage holds the exact verifier for the session, issuer, client, and state.

### 14.2. After callback

1. Client verifies the callback belongs to the right session/state, expected issuer, and redirect.
2. Client retrieves the verifier from transaction storage, **never accepting a verifier injected via query params or another tab**.
3. Token request `POST /token` uses form encoding with `grant_type=authorization_code`, code, verifier, and matching redirect URI/client binding.
4. Confidential clients also authenticate with their registered method; public clients do not use embedded secrets.
5. AS validates binding and consumes the code atomically; client stores results securely and discards the transaction.

### 14.3. After token issuance

1. Client uses the AT only with RSs permitted by AS audience/resource policy.
2. RS verifies JWT/JWKS or opaque introspection, matching issuer, audience, expiry, scope, subject/client/actor per profile.
3. RS enforces tenant/object-level authorization; never trusts a single scope alone.
4. RT (if issued) is protected with rotation/sender constraint/revocation per policy, separate from PKCE.
5. Gateway/SDK/APM never logs raw codes, verifiers, ATs, RTs, client secrets, or private keys.

### 14.4. Failures distinguishable through observation

| Failure point | Symptom | What to check first |
| --- | --- | --- |
| Authorization request | AS rejects for missing challenge/method | Does client registration require PKCE? Does URL include `code_challenge` and `S256`? |
| Callback | State transaction not found | Lost session store, multiple tabs, CSRF/mix-up? |
| Token request | `invalid_grant` on first code exchange | Correct verifier, code, redirect, client binding? |
| Token request | `invalid_client` | Wrong confidential client auth; unrelated to PKCE hash |
| Token request | `invalid_grant` only on retry | Code already consumed successfully in prior request? |
| JWT validation | `invalid_token` due to wrong audience | Token issuance/resource indicator, not fixing verifier |
| API authorization | `insufficient_scope` / 403 | AS issued narrow scope, RS domain permissions |
| Refresh | RT reuse/`invalid_grant` | Refresh rotation race, not changing PKCE verifier |

Proper debugging distinguishes **authorization transaction**, **token issuance**, and **resource-server authorization**. Trying to fix API errors by disabling PKCE is addressing the wrong layer.

## 15. PKCE test matrix: valid, invalid, and race conditions

In the test environment, set up a test AS with inspectable code storage, public/confidential client registrations, test JWT/opaque tokens, and tooling to simulate callbacks/interception. Keep test keys separate; never place production credentials in test suites or outputs.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| P01 | Generate verifier from 32 CSPRNG bytes | 43-char unpadded Base64url string, entropy from CSPRNG |
| P02 | Compute challenge from RFC 7636 Appendix B | Exact match `E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM` |
| P03 | Two consecutive authorization transactions | Independent verifiers/states, no shared set |
| P04 | Verifier with 42 characters | Client/AS rejects invalid syntax |
| P05 | Verifier with 129 characters | Rejected |
| P06 | Verifier containing `+`, `/`, or `=` padding | Rejected per RFC 7636 syntax |
| P07 | Verifier containing Unicode or whitespace | Rejected, no silent normalization |
| P08 | S256 challenge computed with standard Base64 instead of URL-safe | Test catches mismatch or invalid characters |
| P09 | Challenge computed with SHA-256 over wrong charset bytes | RFC vector fails; fix algorithm |
| P10 | Authorization request with valid S256 challenge/method | AS stores binding with authorization code |
| P11 | Authorization request omits challenge for PKCE-required client | AS rejects, no silent downgrade |
| P12 | Client requests `plain` when AS requires S256 | AS rejects |
| P13 | Attacker alters method in authorization request to plain | S256 policy prevents downgrade from succeeding |
| P14 | Client sends verifier in `/authorize` instead of challenge | Test flags secret leakage and invalid request |
| P15 | Callback has valid code/state and valid verifier | Code exchanged for AT per grant/policy |
| P16 | Callback `state` is wrong | Client rejects, sends no token request |
| P17 | Callback belongs to Tab A yet client uses Tab B verifier | AS rejects mismatch; issues no tokens |
| P18 | Token request omits `code_verifier` for code with challenge | AS rejects, issues no tokens |
| P19 | Token request uses wrong verifier | AS rejects (typically `invalid_grant`) |
| P20 | Token request supplies a different challenge to override stored challenge | AS ignores/rejects override; verifier must match stored binding |
| P21 | Expired authorization code | AS rejects |
| P22 | Authorization code submitted a second time after success | AS rejects per single-use |
| P23 | Two AS nodes concurrently redeem same code/verifier | **At most one request succeeds** |
| P24 | Public client A's code exchanged by client B | AS rejects cross-client binding |
| P25 | Token request has wrong redirect URI bound to code | AS rejects |
| P26 | Confidential client passes PKCE yet wrong client secret/private-key assertion | AS rejects client authentication |
| P27 | Public client lacks static client secret yet has valid PKCE | Permitted per public registration; missing secret is not an error |
| P28 | Token request lacks TLS certificate validation | Test blocks/flags insecure configuration |
| P29 | Token endpoint returns redirect to unfamiliar origin | Client does not forward code/verifier/client secret there |
| P30 | Browser callback carries forged code from another issuer | Client blocks via state/issuer/mix-up binding |
| P31 | Attacker intercepts code without verifier | Cannot exchange code for tokens |
| P32 | Attacker observes public challenge | Practically infeasible to derive CSPRNG S256 verifier |
| P33 | Verifier accidentally appears in logs/traces | Redaction test fails, must fix |
| P34 | Valid code/verifier yet client requests out-of-policy scope | AS does not issue scopes beyond policy |
| P35 | Valid code/verifier yet RS receives AT with wrong audience | RS rejects AT |
| P36 | OIDC ID token sent as AT to API | RS rejects token purpose/audience |
| P37 | AS exchanges code successfully yet client loses HTTP response | Retry does not issue tokens a second time from same code; recovery per grant |
| P38 | Client receives duplicate callback after saving valid session | Does not redeem code again; uses completed session |
| P39 | OIDC ID token has nonce differing from transaction | Client rejects OIDC authentication even though PKCE passed |
| P40 | SPA hit by XSS reads both verifier and code | Test demonstrates PKCE cannot stop when both secrets leak; XSS defense needed |
| P41 | Native redirect received by another app lacking verifier | Cannot exchange code due to PKCE/AS binding |
| P42 | BFF sends verifier/refresh token to frontend | Violates BFF architecture; test verifies response holds no credentials |
| P43 | RT rotation race after initial PKCE succeeds | Needs single-flight/reuse detection; PKCE does not handle it |
| P44 | Client credentials sends `code_verifier` without auth code | Must not treat PKCE as proof replacing client auth |
| P45 | RFC 8693 token exchange lacks subject/actor authorization | AS rejects; never confuse with code redemption |
| P46 | PKCE succeeds yet object belongs to another tenant | RS rejects per domain ACL |

### 15.1. Positive/negative tests must isolate root cause

If testing P19 while the AS always returns `invalid_client` due to a bad secret, "PKCE mismatch rejected" is **not proven**. Prepare:

~~~text
Test A:
  client, code, redirect, scope, PKCE verifier all valid
  → Receives token

Test B:
  Identical to Test A in all other conditions, replace verifier with wrong value
  → AS rejects, issues no token

Test C:
  Generate fresh code/verifier; first redemption valid
  → Receives token
  Submit same code a second time
  → AS rejects single-use
~~~

**Do not** share an authorization code between Test A and Test B if tests run in non-deterministic order and the AS consumes/revokes codes on failure; each test should have its own authorization transaction fixture or controlled sequence.

### 15.2. Multi-tab/multi-instance testing

For SPAs:

~~~text
Tab A opens login → state-A, verifier-A
Tab B opens login → state-B, verifier-B
Callback B arrives first: retrieves exact verifier-B
Callback A arrives later: retrieves exact verifier-A
Never read a global "lastVerifier" and use it for both.
~~~

For multi-Pod BFFs:

~~~text
Authorization request hits Pod-1 → stores verifier in shared session store.
Callback hits Pod-2              → finds state and verifier for right session.
AS token request                 → valid verifier and client binding.
Duplicate callback               → transaction already consumed; does not re-exchange code.
~~~

Double-submit tests need a barrier so **two requests truly reach the AS simultaneously**; client single-flight tests conversely verify the client does not send duplicate requests when one result can be shared. These are two protective test types on opposite sides.

### 15.3. Resource server testing

PKCE is verified **at the AS**, yet do not skip RS tests:

~~~json
{
  "valid_for_orders": {
    "iss": "https://auth.example.test",
    "aud": ["orders-api"],
    "scope": "orders.read"
  },
  "wrong_resource": {
    "iss": "https://auth.example.test",
    "aud": ["payments-api"],
    "scope": "orders.read"
  }
}
~~~

Both JSON objects are descriptive claims, **not signed JWTs**. With trusted test keys/issuer, both access tokens could be issued through valid code+PKCE per AS policy, yet **`orders-api` must accept only tokens matching its own audience** and domain ACL. This illustrates that PKCE and RS authorization are independent responsibilities.

## 16. Four deployment scenarios and remedies

### Scenario A: Native app reports `invalid_grant` only on some devices

App `sales-mobile` uses PKCE. On certain devices, the app starts login in session A, yet when the browser returns, a new activity/process fails to read A's `code_verifier`; the app generates verifier B and POSTs code A + verifier B. The AS returns `invalid_grant`.

**Analysis:** the AS rejected properly because the proof mismatched. The bug lies in **transaction persistence/binding** on the native client, not an "overly strict" AS.

**Solution:** persist the verifier in a protected transaction store surviving activity lifecycles, bind state/issuer/redirect, never generate a new verifier for an old callback; cancel the broken transaction and restart authorization if the original verifier is lost.

### Scenario B: Multi-tab SPA shares one `code_verifier`

A developer stores a global `currentVerifier` variable in localStorage. Alice opens login in Tab A and Tab B. B overwrites A's verifier; callback A receives code A yet the app sends verifier B.

**Analysis:** PKCE is not broken; transaction storage failing to isolate tabs/states caused the client to send the wrong proof. Using a static verifier as a "workaround" destroys entropy and PKCE binding.

**Solution:** create and store verifiers **per authorization transaction**, looked up by state/session; verify callbacks, consume transactions, and protect storage from XSS.

### Scenario C: Confidential BFF skips PKCE because it has a client secret

Backend `sales-dashboard` uses Authorization Code without sending a code challenge because "the token endpoint already uses Basic Auth". Attack paths involving code interception/injection remain a concern in the architecture, especially across redirects/proxies/browsers.

**Analysis:** client authentication verifies the **application**, whereas PKCE binds the **code to the transaction**. These are complementary defenses and must not be treated as equivalent.

**Solution:** enable S256 on the authorization request resolver, require PKCE at the AS for appropriate registrations, validate state/issuer/callback/session, keep the verifier server-side, and test HTTP `/authorize` + `/token`.

### Scenario D: PKCE passes yet service accepts ID token as access token

Alice logs in via OIDC Code + PKCE successfully. The client receives ID token `aud=sales-dashboard` and access token `aud=orders-api`. Due to a bug, the frontend uses the ID token as a bearer token calling `orders-api`; the API checks only signature and `sub`, returning data.

**Analysis:** PKCE properly protected the **authorization code redemption stage**, yet does not guard against **token purpose/audience confusion** at the RS.

**Solution:** the client sends the proper AT issued for orders; the RS enforces the access-token profile, `iss`, signature or introspection, expected `aud`, `exp`, scope, and object permissions. PKCE does not replace these validators.

## 17. Checklist for secure PKCE deployment in production

### 17.1. Client registration and authorization requests

1. **Right flow:** client uses Authorization Code + PKCE, never defaulting to implicit or Resource Owner Password Credentials.
2. **Clear client type:** SPA/native are public; backend/BFF can be confidential when protecting credentials properly; never embed static secrets in public clients.
3. **Trusted AS:** issuer, authorization/token endpoints, and metadata come from trusted configuration; client never extracts URLs from unverified codes/JWTs.
4. **Redirect URI:** exact registration, no wildcards/open redirects; native apps follow RFC 8252 redirect profiles.
5. **PKCE S256:** client generates a fresh `code_verifier` per transaction with a 256-bit CSPRNG, using ASCII/SHA-256/unpadded Base64url.
6. **No downgrade:** AS enforces S256 when set by policy; never falls back to `plain` or no-PKCE on error.
7. **Transaction binding:** challenge/method, `state`, issuer, client, redirect URI, scope, and resource are bound to the authorization transaction.
8. **No verifier leak:** authorization request carries only `code_challenge` and method, never the raw verifier.

### 17.2. Token endpoint and AS

9. **Single-use code:** short-lived authorization code, only one redemption wins across all AS nodes.
10. **PKCE binding:** AS matches verifier against challenge/method stored with the code; token request cannot override binding.
11. **Client binding:** AS verifies client ID/authentication, redirect URI, and grant per RFC/registration.
12. **Scope/audience:** tokens carry only granted scopes and permitted resources; passing S256 never lets clients elevate privileges.
13. **Error handling:** mismatched/missing verifiers, expired/reused codes, wrong clients, or bad redirects are all rejected without issuing tokens.
14. **Unknown outcome:** POST timeouts can occur after the AS committed; client never blindly retries the same code.
15. **Logging:** token endpoint and reverse proxies never record raw codes, verifiers, access tokens, refresh tokens, or client secrets.
16. **Transport:** use HTTPS with certificate/hostname validation; never automatically forward credentials on redirects to other hosts.

### 17.3. After receiving tokens

17. **Token purpose:** client uses OAuth access token to call APIs, never OIDC ID token or refresh token.
18. **RS validation:** JWT/JWKS or opaque introspection from trusted AS, `iss`, `aud`, `exp`, scope, and token profile.
19. **Domain authorization:** API verifies tenant, owner, object-level ACL, and actor/service policy.
20. **RT lifecycle:** if refresh tokens exist, AS/client enforce rotation or sender constraints/reuse detection per policy, single-flight, and revocation.
21. **Token storage:** browser/native/backend store tokens per threat model, limiting XSS/log leaks and credential persistence.
22. **Replay/threat model:** if a bearer AT is stolen, PKCE cannot block replay; consider DPoP/mTLS-bound tokens when risk warrants.
23. **QA:** tests cover RFC vector, positive/negative PKCE, cross-client, code replay, multi-tab, multi-node, issuer mix-up, and RS audience.

## 18. Self-check questions

**Q1. How do `code_verifier` and `code_challenge` differ?**

`code_verifier` is a random string retained by the client in the authorization transaction. `code_challenge` is a public value derived from the verifier via S256 and sent in `/authorize`. At `/token`, the client sends the verifier; the AS recomputes and compares against the challenge bound to the code.

**Q2. Why do 32 random bytes produce a 43-character verifier?**

Base64url encodes 256 bits into 43 characters when omitting padding. This is a recommended way to satisfy RFC 7636's 43–128 length and high entropy.

**Q3. Is `code_challenge_method=plain` as secure as S256?**

No. `plain` exposes the verifier value in the front-channel authorization request. Modern deployments should use S256 and anti-downgrade policies.

**Q4. Can the client send `code_verifier` in `/authorize` to make validation easier for the AS?**

No. Doing so risks exposing the verifier right at the start of the flow. `/authorize` carries challenge/method; `/token` carries the verifier over HTTPS.

**Q5. When an attacker obtains only the authorization code without the verifier, what happens?**

If the AS binds PKCE properly, a token request with a missing/wrong verifier is rejected. This is PKCE's core defense against code interception.

**Q6. Does PKCE replace `state` and OIDC `nonce`?**

No. PKCE binds code redemption, `state` binds the callback to the authorization transaction/CSRF defense, and OIDC `nonce` provides ID token authentication binding where applicable.

**Q7. Does a confidential client already using `client_secret_basic` still need PKCE?**

PKCE should still be applied in Authorization Code flows per modern practice, because client authentication verifies the application while PKCE binds a **specific authorization code** to the transaction. Never treat one as a duplicate of the other.

**Q8. Why might a callback return a valid code yet the token endpoint return `invalid_grant`?**

The verifier may be wrong or lost, the code expired/already used, redirect URI/client binding mismatched, or the grant was invalidated. Diagnose safely rather than disabling PKCE as a "fix".

**Q9. If a token request times out, can the client keep resending the same code until it gets 200?**

No. The AS may have already consumed the code and issued tokens while the response was lost. The client must handle unknown outcomes/single-use and start a fresh authorization transaction if needed.

**Q10. After PKCE succeeds, can APIs skip checking `aud` because the code was protected?**

No. PKCE only protects code redemption at the AS. Resource servers must still require access tokens with the right issuer/audience/expiry/scope and business permissions.

**Q11. Is RFC 8693 Token Exchange the same request as `grant_type=authorization_code` + `code_verifier`?**

No. RFC 8693 uses `subject_token` and optional actor context to request policy-governed tokens for another context. PKCE applies to authorization code redemption, not implicitly to RFC 8693 Token Exchange.

**Q12. Does an SPA with a strong verifier prevent XSS from stealing access tokens?**

Not yet. XSS can steal the verifier if running inside the app or steal the AT post-issuance. XSS defense, suitable token storage, TTL, rotation/revocation, and sender constraints are needed when required.

**Q13. Can one verifier be used for all users to avoid state mismatches across tabs?**

No. Verifiers must be generated uniquely with high entropy per authorization transaction. Fix transaction storage/multi-tab binding rather than reusing secrets.

**Q14. Do Client Credentials or Refresh Token Grants need to send `code_challenge`?**

No, not under PKCE RFC 7636. Those grants do not redeem an authorization code; they have their own client/credential bindings and replay protections.

## 19. Reference standards

- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): defines `code_verifier`, `code_challenge`, `S256`, syntax, and Appendix B test vector.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code grant, client/redirect binding, token endpoint, and single-use codes.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE recommendations, code injection/replay defenses, modern OAuth risk reduction.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external user-agent, native redirect URIs, PKCE, and loopback.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer identification and mitigating mix-up across ASs.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization/token endpoints and metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for specific resources/audiences.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): distinguishing token exchange grant from code redemption/PKCE.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, scope, lifetime, and access-token profile.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): protecting bearer tokens when calling resource APIs and error responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): opaque access tokens, status, and revocation.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens post-issuance.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, OIDC nonce, and client verification conditions.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html), [OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): authorization request resolvers, PKCE, and token handling.
- [Spring Authorization Server — Core Model Components](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): client settings and proof-key requirements.

**Key takeaway:** **PKCE S256 binds an authorization code to a random verifier known only to the client of that authorization transaction.** The client sends `code_challenge` in the authorization request, retains `code_verifier`, and presents it in `POST /token` with `grant_type=authorization_code`; the AS verifies challenge/method/client/redirect and **consumes the code strictly once**. PKCE protects **authorization code exchange**, not RFC 8693 Token Exchange or automatic protection against theft/replay after AT/RT issuance. Complete system defense requires combining PKCE with `state`/OIDC `nonce`, client/issuer/redirect binding, TLS, audience/scope/TTL, token storage, refresh-token lifecycle, and business-level authorization at the resource server.
