# Proof Key for Code Exchange

**Proof Key for Code Exchange (PKCE, pronounced roughly like "pixy")** is an extension to the **OAuth 2.0 Authorization Code Flow**, standardized in **RFC 7636**, designed to make a **stolen authorization code harder to exchange for a token**. Instead of merely presenting the authorization code (`code`) to the token endpoint, the client must also prove that it possesses a random secret value committed at the start of the flow: **`code_verifier`**.

For example, a mobile app opens the system browser for the user to sign in. The authorization server returns the code via the app redirect URI. Another application might try to intercept or capture that code. If the authorization code has no additional binding, an attacker can attempt to exchange the code for an access token. With PKCE **`S256`**, the authorization server only accepts the party that sends the correct `code_verifier` corresponding to the `code_challenge` bound to the code at issuance.

This lesson belongs to the **PKCE** chapter, topic **“Proof Key for Code Exchange”**, in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content connects PKCE to the trust model, the lifecycle of JWT/opaque access tokens and refresh tokens, OAuth 2.0/OpenID Connect (OIDC), issuer, audience, scope, secure storage, revocation, and preventing code/token theft or replay.

> **Core point:** PKCE binds the **authorization code to the transaction of the client that initiated the flow**. PKCE is **not** a JWT signature, does not authenticate the user's identity, does not replace scope/audience validation, and does not automatically bind the access token to a device after the token has been issued.

## 1. What problem does PKCE solve?

In the Authorization Code Flow, the client sequentially:

1. Redirects the user to the **authorization endpoint** of the authorization server (AS).
2. The user is authenticated and/or grants consent according to AS policy.
3. The AS returns a **short-lived, single-use authorization code** via callback.
4. The client exchanges the code at the **token endpoint** to receive an access token (and other tokens when allowed by the profile).

The authorization response typically travels over the **front-channel**, i.e., the browser and redirect mechanisms that the client does not strictly control. The code can be exposed through app link/URI scheme interception, open redirects, logs, browser history, extensions, callback bugs, or a compromised device.

**Primary threat:** an attacker obtains the code of a flow initiated by a legitimate client, then attempts to send that code to the token endpoint **before** the legitimate client does.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate Client
    participant AS as Authorization server
    participant X as Attacker
    C->>AS: Authorization request
    AS-->>C: Authorization code (front-channel)
    Note over X,C: Attacker obtains a copy of the code
    X->>AS: POST /token with stolen code
    AS-->>X: Risk of returning access token if binding is missing
~~~

In the case **without PKCE** or an equivalent protection mechanism, the token endpoint may rely solely on the code, client registration, redirect URI, and client authentication (if it is a confidential client). For a **public client** that cannot keep a client secret safe, protection against code interception is especially important.

### 1.1. What is a public client?

| Client type | Example | Why is PKCE useful? |
| --- | --- | --- |
| **Public SPA** | JavaScript application in the browser | No confidential client secret in JS; must bind the code to the initiation |
| **Native mobile/desktop** | iOS, Android, desktop app | Redirect URI/app link can be intercepted, misconfigured, or abused |
| **Confidential web/BFF** | Java/Spring backend holding credentials | Client authentication is still required; PKCE adds an extra layer of defense against code injection/interception |
| **Machine-to-machine client credentials** | Service requesting tokens without browser/code | **Not** the Authorization Code Flow; there is no code to use PKCE with |

**Modern recommendation:** use PKCE with the **Authorization Code Flow** for both public and confidential clients when supported by the AS, and especially require it for public clients per applicable policies/best practices. PKCE **does not turn a public client into a confidential client**.

## 2. Three values to distinguish

| Name | Created by | Where does it appear? | Property |
| --- | --- | --- | --- |
| **`code_verifier`** | OAuth client before redirecting | Stored temporarily on client side; sent in the **token request** | Random, unpredictable secret string |
| **`code_challenge`** | Client derived from verifier | **Authorization request** | Commitment to the verifier; with `S256`, it is Base64url(SHA-256(verifier)) |
| **`code_challenge_method`** | Client chooses a method supported by AS | **Authorization request** | For example **`S256`**; not a JWT signing algorithm |

Do not confuse with:

- `code`: **authorization code** issued by the AS **after** the flow is authorized.
- `state`: value correlating the authorization response with the client transaction/session.
- `nonce`: OIDC value binding the **ID token** to the authentication request.
- `client_secret`: credential used for **confidential client authentication**; not `code_verifier`.
- `access_token`: credential used to call the **resource server**, not a PKCE proof.

### 2.1. The S256 formula

\[
\texttt{code\_challenge}
=\operatorname{BASE64URL\_NO\_PADDING}
  \left(\operatorname{SHA256}
  \left(\operatorname{ASCII}(\texttt{code\_verifier})\right)\right)
\]

**Explanation:** the client takes the verifier string in the specified ASCII character set, computes the SHA-256 hash (32 bytes), Base64url-encodes it, and **omits the `=` padding**. The result typically has **43 characters** for a SHA-256 digest.

**`S256` is not two-way encryption:** the AS does not need to decrypt the challenge to obtain the verifier; it simply recomputes the challenge from the verifier when the client exchanges the code and compares them.

### 2.2. Test vector from RFC 7636

Public example in RFC 7636:

~~~text
code_verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge (S256):
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

This is a **test vector**, not a verifier for use in production. If your code produces a different challenge, it is usually due to ASCII/UTF-8 encoding errors, standard Base64 instead of Base64url, `=` padding, a hidden newline, or hashing the wrong content.

## 3. How does PKCE work in two steps?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant B as Browser
    participant AS as Authorization server
    C->>C: Generate verifier using CSPRNG
    C->>C: challenge = BASE64URL(SHA256(verifier))
    C->>B: Navigate to authorization URL
    B->>AS: response_type=code + challenge + S256
    AS->>AS: Validate client, redirect_uri, consent
    AS->>AS: Store challenge/method bound to code
    AS-->>B: Redirect callback?code=...&state=...
    B-->>C: Authorization code
    C->>C: Validate state/issuer and retrieve stored verifier
    C->>AS: POST token: code + code_verifier
    AS->>AS: Check code unused, client, redirect
    AS->>AS: Recompute challenge from verifier and compare
    alt All conditions valid
        AS-->>C: Access token (+ tokens per profile)
    else Any condition fails
        AS-->>C: invalid_grant / appropriate error
    end
~~~

**Critical binding constraint:** the AS must store the `S256` method and `code_challenge` **alongside the authorization code/transaction**. When exchanging the code, a new challenge sent by the caller must never be used to replace the original challenge.

### 3.1. Authorization request

Example query with line breaks for readability:

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=orders-spa
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
  &scope=openid%20orders.read
  &state=<random-state>
  &code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

The actual request is on a single query line and must be properly URL-encoded. `response_type=code`, `client_id`, `redirect_uri`, `scope`, and `state` are other parameters of the authorization request; PKCE **only adds** challenge/method.

In production, **generate a new verifier for every authorization transaction**. Do not reuse the test verifier above or a single shared verifier across all users.

### 3.2. Authorization response

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?code=<one-time-code>&state=<state>
Cache-Control: no-store
~~~

Before exchanging the code, the client must:

- Verify `state` bound to the current authorization request; also check **issuer mix-up defense** if multiple ASs are supported.
- Verify that the callback/redirect URI matches the initiated transaction.
- Retrieve the **verifier for that exact transaction**, not a newly generated verifier or one from another tab.
- Keep the code short-lived; do not store it in logs, analytics, URLs of other domains, or error reports.

### 3.3. Token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code
&client_id=orders-spa
&code=<one-time-code>
&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
~~~

The body in the example has line breaks **only for presentation**. The real request must be properly form-encoded. For a confidential client, the client must also **authenticate itself** using its registered method; PKCE does not replace that.

The AS computes:

~~~text
computed = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
expected = code.code_challenge

if computed != expected:
    reject token request
else:
    continue normal checks (client, redirect, expiry, one-time, policy)
~~~

**Only after all required conditions pass** does the AS issue tokens. `code_verifier` is not a parameter for the client to decide scope or issuer.

## 4. Rules for generating `code_verifier` per RFC 7636

RFC 7636 specifies the syntax of the verifier:

~~~abnf
code-verifier = 43*128unreserved
unreserved   = ALPHA / DIGIT / "-" / "." / "_" / "~"
~~~

This means:

- Length of **43 to 128 characters**.
- Uses only ASCII letters, digits, and `-`, `.`, `_`, `~`.
- Generated using a **cryptographically secure random number generator (CSPRNG)** with sufficient entropy.
- The recommended approach is to generate **32 random bytes** (256 bits), then Base64url-encode without padding, producing a **43-character** string.

| Generation method | Assessment | Why? |
| --- | --- | --- |
| 32 bytes CSPRNG + Base64url without padding | **Good** | Sufficient entropy, valid syntax |
| 64 bytes CSPRNG + Base64url without padding | Good | Around 86 characters, within limits |
| `Math.random()` + timestamp | **Insecure** | Does not guarantee unpredictable entropy |
| Username/email/session ID | **Insecure** | Predictable or correlates to the user |
| Hard-coded string in application | **Insecure** | Reused across sessions; others may know it |
| A single verifier for all tabs/users | **Insecure** | Loses per-authorization-transaction binding |
| 20-character verifier | **Invalid** | Violates RFC 7636 syntax |

**There is no requirement to "hash the verifier before storing it" like storing a password** on the client. The verifier is a short-lived secret that must be kept intact to send to the token endpoint. If stored in a backend/session store, access must be protected and it must be deleted upon completion/timeout.

## 5. Java 17: generating a compliant verifier and challenge

The Java example uses `SecureRandom`, `MessageDigest`, and `Base64.getUrlEncoder().withoutPadding()`. This is a self-contained snippet for demonstrating PKCE generation, not a full OAuth library:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceSupport {
    private static final SecureRandom RNG = new SecureRandom();
    private static final Base64.Encoder BASE64_URL =
        Base64.getUrlEncoder().withoutPadding();

    private PkceSupport() {}

    public static String generateVerifier() {
        byte[] random = new byte[32]; // 256-bit entropy
        RNG.nextBytes(random);
        return BASE64_URL.encodeToString(random); // 43 chars
    }

    public static String challengeS256(String verifier) {
        if (verifier == null
                || verifier.length() < 43
                || verifier.length() > 128
                || !verifier.matches("[A-Za-z0-9._~-]+")) {
            throw new IllegalArgumentException("Invalid PKCE verifier");
        }

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
            return BASE64_URL.encodeToString(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    public static void main(String[] args) {
        String verifier = generateVerifier();
        String challenge = challengeS256(verifier);

        // Only display NON-sensitive information when debugging.
        System.out.println("Verifier length: " + verifier.length());
        System.out.println("Challenge length: " + challenge.length());
    }
}
~~~

**Do not print the actual value of `verifier` to logs** in a real application. Printing the length in the demo helps verify syntax without leaking credentials. In the real flow, the client associates the verifier with `state` and the transaction using appropriate storage/session, then sends the verifier once at the token endpoint.

### 5.1. Testing Java against the RFC test vector

~~~java
String verifier =
    "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
String expected =
    "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";

if (!expected.equals(PkceSupport.challengeS256(verifier))) {
    throw new AssertionError("PKCE S256 implementation mismatch");
}
~~~

The test vector is **public** data; do not use it as a verifier in a production session. In real unit tests, check length, valid characters, distinctness across multiple verifiers, and invalid input cases.

## 6. JavaScript in the browser: Web Crypto instead of `Math.random()`

Example using Web Crypto in a **secure context (HTTPS)**:

~~~javascript
function base64url(bytes) {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

function newCodeVerifier() {
  const random = new Uint8Array(32);
  crypto.getRandomValues(random);
  return base64url(random);
}

async function s256Challenge(verifier) {
  const ascii = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest("SHA-256", ascii);
  return base64url(new Uint8Array(digest));
}

async function beginAuthorization() {
  const verifier = newCodeVerifier();
  const challenge = await s256Challenge(verifier);

  const state = base64url(crypto.getRandomValues(new Uint8Array(32)));
  const nonce = base64url(crypto.getRandomValues(new Uint8Array(32)));

  // Short-lived authorization transaction, not token storage.
  const tx = {
    verifier,
    nonce,
    issuer: "https://auth.example.com",
    createdAt: Date.now()
  };
  sessionStorage.setItem("oauth.tx." + state, JSON.stringify(tx));

  const url = new URL("https://auth.example.com/oauth2/authorize");
  url.searchParams.set("response_type", "code");
  url.searchParams.set("client_id", "orders-spa");
  url.searchParams.set(
    "redirect_uri", "https://app.example.com/callback"
  );
  url.searchParams.set("scope", "openid orders.read");
  url.searchParams.set("state", state);
  url.searchParams.set("nonce", nonce);
  url.searchParams.set("code_challenge", challenge);
  url.searchParams.set("code_challenge_method", "S256");
  location.assign(url.toString());
}
~~~

**Limitations of the example:**

1. Uses CSPRNG for `verifier`, `state`, and `nonce`; each value has a **different** purpose.
2. `sessionStorage` is only an example of storing a **temporary authorization transaction** across a full-page redirect; it is not the recommended store for access/refresh tokens.
3. If XSS runs on the same origin, an attacker can read transaction storage. **PKCE does not protect against JavaScript-controlling XSS**, so DOM XSS must be prevented, third-party scripts protected, and CSP/Trusted Types used where appropriate.
4. There must be a callback handler that checks `state`, issuer, and TTL and marks the transaction as single-use; this snippet **does not yet include** callback/token exchange.
5. The authorization endpoint, client registration, and redirect URI must come from **trusted configuration**, not arbitrary URL parameters sent by an attacker.
6. In production, use a maintained OAuth/OIDC library that supports PKCE/state/issuer-mix-up defense; the sample code only shows **how to generate the values**.

### 6.1. Why not keep the verifier only in a JavaScript variable?

The browser typically **navigates to the authorization server and returns**, destroying the initial SPA document. If the verifier only resides in a closure variable of the old document, the callback will **no longer have the value** to exchange the code.

Depending on the threat model:

- **BFF/Java backend:** keeping the PKCE verifier and transaction in a **server-side session** is a strong option when a trusted backend exists.
- **SPA:** a library may use `sessionStorage` or an equivalent mechanism **only for the short-lived transaction**. Protect against XSS, enforce TTL, and delete after processing.
- **Native app:** keep the verifier in memory/storage according to the application and platform lifecycle, never exposing it via URL/intent/logs.

Do not equate "temporarily storing the PKCE verifier for the callback" with "being allowed to store long-lived access tokens in localStorage".

## 7. What must the authorization server store and verify?

The AS needs to **bind PKCE to the authorization code** when issuing the code. A logical record might include:

~~~text
AuthorizationCodeRecord:
  code_hash           = HMAC or digest of the random code
  client_id           = orders-spa
  redirect_uri        = https://app.example.com/callback
  code_challenge      = E9Melhoa...
  method              = S256
  scope_granted       = orders.read
  resource_audience   = https://api.example.com/orders
  subject             = user-42
  issued_at           = ...
  expires_at          = ...
  consumed            = false
~~~

This is an **illustrative data model**, not a mandatory OAuth schema. The code must have high entropy, a short expiration, and **single-use** semantics. The AS should avoid storing plaintext codes if it can look them up using a secure digest/HMAC.

### 7.1. Verification at the token endpoint

When receiving a token request, the AS must:

1. Identify the client, perform **client authentication** if it is a confidential client, and verify the correct grant type.
2. Verify that the code was **issued to the right client**, is unexpired, unused, and not revoked.
3. Verify that `redirect_uri` matches the value bound to the authorization code and OAuth/profile rules.
4. If the code has PKCE bound, require `code_verifier` with valid syntax.
5. Apply the exact **stored `code_challenge_method`**, recompute the challenge, and compare securely.
6. Verify the authorization grant, scopes/resource, and token issuance policy.
7. Mark the code as consumed **atomically**, preventing two concurrent token requests from both succeeding.
8. Only when all conditions pass, issue access/refresh/ID tokens per policy; do not return the verifier/code in the response.

**Do not allow the client to change `code_challenge_method` in the token request** to choose a more convenient verification method. The AS must use the method **committed during the authorization request**.

### 7.2. Atomic one-time use and replay

Two concurrent requests submit the same code:

~~~text
Request A: code=X, verifier=V
Request B: code=X, verifier=V

AS checks code X is unused using transaction/CAS/lock.
Result: AT MOST one code exchange succeeds.
The remaining request is rejected.
~~~

If checking `consumed=false` and then updating across non-atomic statements, two AS nodes could both issue tokens. Implementations must use transactions, constraints, or compare-and-swap, and have a policy for handling **reused codes** (for example, investigating/revoking related tokens when required by standards and the threat model).

**PKCE does not replace the one-time nature of an authorization code.** It only binds the party holding the code to the right verifier.

## 8. `S256` and `plain`: permitted policies

RFC 7636 defines two methods:

| Method | Formula | Usage assessment |
| --- | --- | --- |
| **`S256`** | `BASE64URL(SHA256(ASCII(verifier)))` | **Preferred**, avoids exposing the verifier from the authorization request alone |
| **`plain`** | `challenge = verifier` | Legacy compatibility in certain constrained contexts; do not use by default |

With `plain`, if an attacker sees the authorization request containing `code_challenge`, the attacker also knows the verifier itself. This removes an important PKCE protection against certain front-channel eavesdropping/logging scenarios.

**Do not automatically fall back from `S256` to `plain`** if the authorization server or client encounters an error. If the system requires `S256`, requests with `plain` or a missing method must be rejected by policy.

### 8.1. What does a missing method mean?

According to **RFC 7636**, if `code_challenge` is present but `code_challenge_method` is omitted, the syntactic default value is **`plain`**. Therefore, a client wanting `S256` must **explicitly send `code_challenge_method=S256`**.

An AS that only allows `S256` should reject requests missing the method rather than silently treating them as equally secure.

### 8.2. "Hash" is not synonymous with a digital signature

SHA-256 in PKCE is a one-way hash function used to create a **commitment**. It does **not** use a private key, JWS `alg`, or JWKS. A JWT access token may be signed with RS256/ES256 or be an opaque token; **PKCE does not depend on the final access token format**.

## 9. PKCE and `state`: different and complementary

A common source of confusion is assuming that "if we have PKCE, we don't need `state`" or "if we have `state`, we don't need PKCE".

| Mechanism | When is it created? | Who verifies it? | Primary protection |
| --- | --- | --- | --- |
| **PKCE verifier/challenge** | Before authorization request | **Authorization server at token endpoint** | Authorization code theft / flow binding |
| **`state`** | Before authorization request | **Client at callback** | Correlating authorization response to transaction, CSRF/callback confusion |
| **OIDC `nonce`** | Before OIDC request | **OIDC client after verifying ID token** | Binding ID token to authentication request |
| **Issuer response `iss`** | Returned by AS in authorization response when supported | **Client at callback** | Preventing authorization-server mix-up |

Some properly configured PKCE setups can serve as **a CSRF defense component** under suitable security BCPs/profiles; however, that requires strict transaction binding by client/AS. **Using a random `state` and validating it remains clear, easily auditable practice**, especially for browser callbacks and multi-transaction flows.

### 9.1. Why is callback verification still needed?

A forged callback:

~~~http
GET /callback?code=<attacker-code>&state=<unknown-state> HTTP/1.1
Host: app.example.com
~~~

If the client does not check state/transaction and instead tries to fetch a verifier from another session, it can cause login CSRF, session confusion, or unexpected token request failures. **Do not fetch the "latest" verifier from a global variable** when multiple tabs/flows are running.

### 9.2. An OIDC ID token is not an access token

When using `scope=openid`, the OP may return an **ID token** at the token endpoint. The client must verify `iss`, `aud=client_id`, signature, `exp`, `nonce` (if requested), and claims per profile. Access tokens used to call APIs must carry the **resource server's audience**; do not use an ID token in place of an access token even if PKCE succeeded.

## 10. PKCE and redirect URI: both are needed

**Redirect URI matching** restricts where the AS sends the authorization response; PKCE restricts who can **exchange the code** once they know it. These are two distinct layers of protection:

~~~text
AS /authorize:
  client_id = orders-spa
  redirect_uri = https://app.example.com/callback  (registered)
  code_challenge = C
  method = S256

AS /token:
  same client_id
  valid, unused code
  matching redirect_uri
  verifier proves C
~~~

**Do not replace exact redirect URI validation with PKCE.** If the AS allows `redirect_uri=https://attacker.example` or has an open redirect, an attacker gains additional ways to obtain codes and cause session confusion; token/transaction risks remain.

| Risk | Related control |
| --- | --- |
| Redirect URI pointing to an unregistered host | AS validates registered redirect URI |
| Code intercepted at callback | PKCE S256, one-time/short-lived code |
| Callback attached to the wrong session | `state`, transaction binding |
| Sending code to another issuer's token endpoint | Issuer binding/`iss` or mix-up defense |
| Callback is an open redirect | Client allowlists return paths, does not redirect arbitrarily |
| Access token sent to the wrong API | RS validates `aud`, `iss`, `scope`, and type |

For native apps, **RFC 8252** specifies practices for using an external user-agent and appropriate redirects; loopback URIs have a port exception under standard conditions. PKCE is especially meaningful when URI schemes/app links can be contested.

## 11. How does PKCE differ across SPA, native, and BFF/Java?

### 11.1. SPA running in the browser

- Use **Authorization Code + PKCE S256**.
- Do not embed a client secret in JavaScript.
- Keep temporary transaction/verifier state and protect callback `state`, issuer, and TTL.
- Access tokens should be short-lived and stored according to the threat model; consider **in-memory** instead of persistent Web Storage.
- If refresh tokens are used for a public client, replay protections such as **refresh token rotation or sender constraints** are needed per applicable policy/standards.
- Browser XSS can abuse the session or read active storage; PKCE does not eliminate that.

### 11.2. Native mobile/desktop

- Open the authorization request using the **system browser / external user-agent**, not a self-managed embedded password form.
- Use **PKCE S256** and a redirect URI matching the native-app profile (app links/universal links/loopback where appropriate).
- Keep the verifier in appropriate memory/OS storage until the callback arrives; do not log code/verifier.
- Do not rely on a client secret embedded in the binary; an attacker can reverse-engineer it.
- Token storage after code exchange should be separated: short-lived access tokens and refresh tokens in secure platform storage when needed.

### 11.3. Backend for Frontend and Spring Boot

- The Java backend holds the PKCE transaction and client credentials in a **protected server-side session/token store**.
- The browser receives a **Secure, HttpOnly, appropriately SameSite** session cookie instead of raw OAuth tokens when the architecture allows.
- The backend handles the callback, validates state and issuer, and exchanges the code with `code_verifier`.
- A confidential client still performs **client authentication** at the token endpoint; PKCE is an additional layer of defense.
- Do not skip CSRF/session protection just because of an `HttpOnly` cookie; the backend must also enforce authorization at every API.

**Spring Security OAuth2 Client** can manage authorization code login and PKCE depending on registration/client settings and the version used. **Verify actual behavior** rather than assuming "every client enables PKCE S256 automatically" without integration tests.

## 12. Secure transaction storage pattern

A client/BFF-side transaction record might look like:

~~~json
{
  "state_ref": "opaque-random-state",
  "issuer": "https://auth.example.com",
  "client_id": "orders-spa",
  "redirect_uri": "https://app.example.com/callback",
  "code_verifier": "<random-verifier>",
  "nonce": "<random-oidc-nonce>",
  "created_at": "2026-11-23T02:00:00Z",
  "status": "PENDING"
}
~~~

**This is illustrative JSON**, not production data. `code_verifier` is a short-lived secret; state/nonce must also be accurately bound to the session.

### 12.1. Transaction invariants

1. Each `state` maps to **one** verifier and one expected issuer.
2. Has a short **TTL**; do not accept callbacks after the transaction expires.
3. **One-time consumption:** the callback is processed once even if the browser resubmits the URL.
4. Concurrent tabs/flows must have **separate transaction keys**; do not overwrite a global variable.
5. Do not echo the verifier/secret back to an untrusted client or write it into URLs/logs.
6. If the token exchange fails, cancel the transaction/flow appropriately; **do not reuse an authorization code** rejected by the token endpoint.

### 12.2. When redirects lose memory

In an SPA, a full-page redirect can destroy the JS document, causing a verifier stored only in a closure to disappear. Choose appropriate temporary storage or use a BFF. **The storage for the verifier does not have to be the same as the storage for the access token** after the flow finishes.

### 12.3. CSRF with session cookies in a BFF

Having the OAuth callback carry state/PKCE does not automatically make all BFF routes safe against CSRF. State-changing requests using session cookies still require CSRF defense, appropriate Origin/SameSite settings, and object-level authorization.

## 13. Which attacks does PKCE prevent?

| Scenario | Does PKCE S256 help? | Limitation |
| --- | --- | --- |
| Attacker only knows the **authorization code** | **Yes**, does not know the matching verifier | Code must still be single-use/short-lived |
| Attacker sees the **authorization request/challenge** | **Yes**, S256 does not directly reveal the verifier | Challenge must be derived from a high-entropy verifier |
| Redirect URI is changed to an attacker domain | PKCE reduces code exchange likelihood but **does not solve everything** | AS must validate registered redirect URIs |
| Attacker obtains **both code and verifier** | **Insufficient** | Must prevent XSS/log leaks/device compromise |
| Attacker obtains an **issued Bearer access token** | **No** | Token TTL/audience/scope, storage, DPoP/mTLS, revocation |
| Attacker obtains a **refresh token** | **No** | Refresh token rotation/sender constraint |
| Client sends code to the **wrong AS (mix-up)** | **Insufficient** | State/issuer binding/RFC 9207 |
| Resource server ignores `aud` | **No** | RS must validate issuer/audience/type/scope |
| XSS runs inside an open SPA | **Insufficient** | XSS can read storage/call APIs |
| User is tricked into consenting to a malicious client | Not PKCE's focus | Client registration, consent, phishing defenses |
| Code is replayed concurrently | PKCE does not replace one-time semantics | AS must consume codes atomically |

**PKCE is not a sender-constrained access token.** After the AS has issued tokens, protecting Bearer tokens from replay requires other measures such as short lifetimes, narrow audiences, secure storage, and DPoP/mTLS if supported.

## 14. Common PKCE mistakes

### 14.1. Using standard Base64 instead of Base64url

Wrong:

~~~text
Base64 standard:  + / =
Base64url:        - _   (no padding)
~~~

In PKCE `S256`, the digest must be encoded as **Base64url without padding**. Do not send a hex SHA-256 string as the challenge. The RFC test vector is a quick way to verify.

### 14.2. Hashing the wrong bytes for the verifier

SHA-256 must receive the **ASCII bytes of the verifier**, not the bytes of the initial random data, not Base64-decode(verifier) before hashing, and without adding a newline.

~~~text
CORRECT:
  verifier text -> ASCII bytes -> SHA-256 -> Base64url

WRONG:
  random bytes -> SHA-256 -> Base64url
  (when the verifier has already been encoded into a different string)
~~~

If the client and AS use different formulas, the token endpoint will return an error even though the user signed in successfully.

### 14.3. Generating a new verifier before exchanging the code

Wrong:

~~~text
/authorize: verifier = V1; challenge = S256(V1)
/token:     verifier = V2 (newly generated)
=> S256(V2) != S256(V1): invalid_grant
~~~

**Correct:** keep the exact verifier of the original transaction until the code is exchanged, then delete it.

### 14.4. Putting `code_verifier` in the authorization URL

Wrong:

~~~text
/authorize?...&code_verifier=<secret>
~~~

**Correct:** the authorization request only contains `code_challenge` and `code_challenge_method`; the verifier is sent **later** over the back-channel at the token endpoint.

### 14.5. Omitting `code_challenge_method` while assuming it is still S256

According to RFC 7636, when the method is missing, the default corresponds to **`plain`**. Clients wanting S256 must specify it explicitly.

### 14.6. Treating state, nonce, and verifier as the same value

These values have different roles and exposure scopes. It is best to **generate them independently**, never copy one random string across all fields, and never log them together in an easily searchable record.

### 14.7. Accepting token requests without PKCE for "compatibility"

If the AS/client already requires PKCE, a code missing a challenge must not be exchanged like a normal grant. A **PKCE downgrade attack** can occur if a fallback path allows bypassing the proof. Enforce the PKCE requirement per client/profile and code.

### 14.8. Using PKCE as an excuse to skip redirect URI checks

PKCE only partially mitigates code interception. Fake, wildcard, or open redirect URIs still pose risks; the AS needs exact matching per standards/proper exceptions, and the client must handle callbacks safely.

## 15. Error codes and diagnostics

| Symptom | Detection layer | Likely cause |
| --- | --- | --- |
| `invalid_request` at authorization endpoint | AS | Malformed PKCE challenge syntax, missing required parameter, unsupported method per policy |
| `invalid_grant` at token endpoint | AS | Expired/used code, mismatched verifier, wrong client/redirect |
| `invalid_client` | AS token endpoint | Confidential client authentication failed |
| Callback reports state mismatch | OAuth client | Transaction not found, CSRF/callback mix-up, TTL expired |
| Authorization response `iss` mismatch | OAuth client | Wrong issuer or mix-up |
| `401 invalid_token` when calling API | Resource server | Invalid/expired access token, wrong issuer/audience/signature |
| `403 insufficient_scope` | Resource server | Valid token but lacks required scope |
| Browser reports CORS at token endpoint | Browser/AS CORS | Token endpoint disallows SPA origin or preflight misconfigured |

**Do not read `invalid_grant` as "wrong user password".** It is usually an error at the **authorization code exchange** step, including PKCE, redirect URI, expiration, and one-time use. For diagnostics, use a transaction ID, client alias, error category, and challenge length/method info; **do not log codes/verifiers/tokens**.

## 16. PKCE in the ecosystem of JWT, opaque tokens, scope, and audience

PKCE operates **before tokens are issued**; it does not dictate whether the resulting token is JWT or opaque.

~~~mermaid
flowchart TD
    A["Authorization request + PKCE S256"] --> B["AS issues authorization code"]
    B --> C["Client exchanges code + valid verifier"]
    C --> D{"Token type decided by AS"}
    D --> E["JWT access token"]
    D --> F["Opaque access token"]
    E --> G["RS verifies signature,\niss, aud, exp, scope"]
    F --> H["RS introspection / lookup,\nactive, aud, scope"]
    G --> I["Resource authorization:\ntenant, owner, policy"]
    H --> I
~~~

### 16.1. Requested scope differs from granted scope

The client may request `scope=orders.read orders.write`, while the AS grants only `orders.read` based on consent and policy. Successful PKCE **does not force the AS to grant every scope**. The resource server relies on the actual token/introspection.

### 16.2. Audience chosen by the AS

The client may use a resource indicator (RFC 8707) to request an access token for the Orders API; the AS determines the granted audience. The RS must check that `aud` matches itself, even if the token was issued via a code flow with PKCE.

### 16.3. Refresh tokens are not protected by PKCE after issuance

If the AS issues a refresh token, subsequent refreshes use `grant_type=refresh_token` and **do not re-run PKCE for an authorization code**. Refresh tokens require secure storage, rotation/sender constraints per policy, TTL, and revocation.

### 16.4. OAuth token validation does not end at PKCE

An access token with a valid signature and scope still requires checking:

- `iss`/trusted issuer and JWS algorithm/key for JWTs;
- `aud`/resource server;
- `exp`, `nbf`, token type/profile;
- scope/role per contract, user/service principal;
- tenant, record ownership, actual permissions, and revocation status;
- sender constraint (DPoP/mTLS) if required by the token.

## 17. PKCE and mechanisms it cannot replace

| Mechanism | What does it protect? | Does PKCE replace it? |
| --- | --- | --- |
| **Client authentication** | Verifies confidential client at token endpoint | **No** |
| **`state`/transaction binding** | Binds callback to initiating session, CSRF/mix-up defense | Does not replace entirely; required per profile |
| **OIDC `nonce`** | Binds ID token to authentication request | **No** |
| **Redirect URI validation** | Prevents AS from sending code to wrong destination | **No** |
| **PAR/JAR** | Reduces exposure/tampering of authorization request parameters | **No** |
| **Access token signature/introspection** | Proves token was issued by AS and is still valid | **No** |
| **DPoP/mTLS-bound access token** | Binds token to sender's key/certificate | **No** |
| **Refresh token rotation** | Detects replay of old refresh tokens | **No** |
| **MFA/step-up** | User authentication assurance level | **No** |
| **Object-level authorization** | Permissions on data, tenant, and business logic | **No** |

PKCE must be viewed as **one layer in a defense-in-depth trust model**, not an "OAuth is already secure" label for every API and token.

## 18. PKCE with reverse proxies, PAR, and multi-issuer setups

### 18.1. Reverse proxies and public redirect URIs

If a Java BFF sits behind an ingress, the public `redirect_uri` might be `https://app.example.com/login/oauth2/code/provider`, while the backend receives requests from `http://bff:8080`. Configure **public origin and trusted forwarding** properly. Do not construct redirect URIs from a spoofed `X-Forwarded-Host` or relax the AS redirect allowlist.

PKCE cannot fix callbacks sent to the wrong host or token exchanges using the wrong `redirect_uri`.

### 18.2. Do PAR/JAR replace PKCE?

**PAR (RFC 9126)** pushes the authorization request to the AS over a back-channel; **JAR (RFC 9101)** can protect payload integrity with a Request Object. Even when the authorization request is protected, **the code still needs to be exchanged safely at the token endpoint**. Therefore, PKCE retains its independent role.

### 18.3. Multi-issuer setups and token endpoint mix-up

A client supporting multiple OPs must store the **expected issuer** in the transaction and verify the response issuer when supported by the profile (such as `iss` per RFC 9207). Do not choose the token endpoint based on a callback query parameter. If code/verifier are sent to the wrong AS, PKCE is not enough to protect the overall credentials and authentication flow.

## 19. Real-world scenarios

**Scenario A — Mobile authorization code intercepted.** App A starts a flow with a random verifier; app B hijacks the custom URI callback and receives the code.

**Analysis:** if B only has the code, the AS must reject the token request for missing/wrong verifier. App redirect registration, an external user-agent, proper URI schemes/app links, and a secure device are still required.

**Scenario B — SPA code exchange fails with `invalid_grant` after reload.** The verifier lived only in a JS variable, and the old document was destroyed during the redirect to the OP.

**Analysis:** the callback lacks the original transaction's verifier. Use suitable short-lived transaction storage or a BFF/server session; do not generate a new verifier at the callback.

**Scenario C — Login succeeds but Orders API returns 403.** PKCE succeeded, token only has `orders.read`; the client calls POST to create an order.

**Analysis:** PKCE verifies the code exchange, it does not grant `orders.write`. The API rejects based on scope and policy.

**Scenario D — Authorization server accepts `plain` despite client expecting S256.** A token endpoint route/subsystem uses a different default policy.

**Analysis:** the implementation is vulnerable to downgrade. Bind the method to the code and client policy; run negative tests for both missing method and missing challenge.

**Scenario E — Attacker obtains both code and verifier from logs.** A proxy logs callback URLs, and the frontend logs transaction state/verifier.

**Analysis:** PKCE does not protect when the proof is also leaked. Redact logs, restrict access permissions, investigate root causes, and handle affected credentials.

**Scenario F — Two tabs logging in concurrently.** Tab A has state/verifier A; tab B has state/verifier B.

**Analysis:** if the app uses a global `currentVerifier`, callback A might mistakenly exchange using verifier B. Store transactions keyed by state, with TTL and one-time consumption.

**Scenario G — Native app has a hard-coded client secret.** Developers think a secret in the binary replaces PKCE.

**Analysis:** secrets can be extracted; a native app is a public client under the standard threat model. Use PKCE, registered redirects, and appropriate OS token storage.

**Scenario H — Bearer access token stolen after code flow.** An attacker sees the token in a network log and calls the API.

**Analysis:** PKCE finished its job earlier and does not prevent bearer replay. TTL, issuer/audience/scope validation, token protection, revocation, and sender constraints should be considered.

## 20. Mandatory test suite

| Test case | Expectation |
| --- | --- |
| New verifier generated from 32 CSPRNG bytes | 43 Base64url characters, no `=` |
| RFC 7636 test vector verifier | Challenge equals `E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM` |
| Verifier shorter than 43 or longer than 128 chars | Rejected or request not built |
| Verifier containing non-unreserved characters | Rejected |
| Challenge containing Base64 `=` padding | Rejected/mismatched per standard policy |
| Authorization request with `S256` and valid challenge | AS stores it alongside the code |
| Token request with valid verifier, code/redirect/client | Code exchanged **once** successfully |
| Token request missing verifier for code with bound challenge | Rejected |
| Token request with wrong verifier | `invalid_grant` or corresponding standard error |
| Client generates a new verifier at callback | Cannot exchange code |
| Auth request missing `code_challenge_method` when AS enforces S256 | Rejected, not assumed to be S256 |
| Attacker changes method from S256 to plain | Does not allow code to be exchanged for token |
| Reused authorization code | Rejected, prevents replay |
| Two concurrent token requests using the same code | At most one request succeeds |
| Stolen code without verifier | Attacker cannot exchange for token |
| Both code and verifier exposed | Recognize PKCE limit; incident response and log protection |
| Unregistered redirect URI | AS does not issue code to wrong URI |
| Token request alters redirect URI | Rejected per code/redirect binding |
| Callback missing/wrong/expired `state` | Client rejects, does not exchange code |
| Wrong OIDC `nonce` in ID token | Client rejects ID token |
| Multi-issuer `iss` response differs from transaction | Rejected, wrong token endpoint not used |
| SPA reload loses verifier | Safe recovery flow, no silent fallback |
| Multiple tabs/transactions | Verifier/state never mixed up |
| Public client embeds `client_secret` | Security check fails |
| Token valid under PKCE but wrong `aud` | API rejects |
| Token has valid scope but targets another tenant's data | API rejects object authorization |
| Access token revoked or past `exp` | API rejects per validation/revocation policy |
| Refresh token rotation reuse | AS handles per token family/replay policy, not using PKCE instead |

### 20.1. Testing at which layers?

- **Unit tests:** verifier generation, challenge algorithm, syntax/length, RFC vector.
- **Authorization integration tests:** AS accepts `code_challenge`, binds code and verifier, rejects wrong method/verifier.
- **Browser/native integration tests:** redirects, state, transaction storage, one-time callback, cross-tab, and issuer binding.
- **Token endpoint concurrency tests:** two requests with one code, only one succeeds.
- **Resource server authorization tests:** JWT/opaque validation, audience/scope, and ownership independent of PKCE.

**Mocking an authenticated principal does not prove PKCE is secure.** The actual `/authorize` → callback → `/token` path must be tested in a test environment.

### 20.2. Do not turn tests into a secret leak source

Use test verifiers/codes/tokens; never place real tokens in bug reports, console logs, CI artifacts, or screenshots. To debug challenge comparison, use the **public test vector** and measure lengths instead of logging session secrets.

## 21. Production checklist

1. **Identify client type:** public SPA/native or confidential BFF; PKCE pairs with the Authorization Code Flow.
2. **Use `S256` explicitly:** AS supports/enforces it per policy; no silent fallback to `plain`.
3. **Unpredictable verifier:** CSPRNG with at least appropriate entropy (good practice 32 bytes), 43–128 unreserved characters.
4. **One verifier per flow:** no hard-coding, no reuse across users/tabs/sessions.
5. **Scope transaction storage properly:** `state`, verifier, issuer, redirect URI, nonce, TTL; delete after callback/timeout.
6. **Proper authorization request:** `response_type=code`, client ID, registered redirect URI, scope, state, challenge, and S256.
7. **Proper token request:** code, code verifier, matching client/redirect, and confidential client authentication when required.
8. **AS binds code atomically:** short lifetime, one-time use, immutable PKCE method/challenge, prevents token issuance race.
9. **Secure callback:** state/issuer binding, appropriate `invalid_grant` errors, no logging of code/verifier.
10. **Protect redirects:** exact match, HTTPS for web, loopback/native exceptions per profile; prevent open redirects.
11. **If OIDC:** validate ID token/nonce and step-up claims as needed; do not use ID tokens to call APIs.
12. **Protect tokens after issuance:** secure access token storage, refresh rotation/sender constraints, revocation, appropriate TTL.
13. **RS still validates:** JWT signature/algorithm or opaque introspection, issuer, audience, scope, and resource permissions.
14. **Mitigate XSS/log leaks:** CSP, dependency controls, redaction at proxy/client/backend, and never put secrets in URLs.
15. **Negative testing:** wrong verifier, code reuse, S256/plain downgrade, callback mismatch, wrong issuer, token replay.

## 22. References

- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): verifier syntax, `S256` formula, `plain`, authorization code binding, and test vector.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code, client registration, redirect URI, token endpoint, `state`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE best practices, authorization code injection/interception, mix-up, and refresh token protection.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): native apps, external user-agent, loopback redirect, and PKCE.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): `iss` response to mitigate multi-issuer mix-up.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `nonce`, ID token validation, and OIDC authentication flow.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): access token resource/audience.
- [RFC 9126 — Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126): back-channel request submission; complements, does not replace PKCE.
- [RFC 9101 — JWT-Secured Authorization Request](https://www.rfc-editor.org/rfc/rfc9101): Request Object and authorization request integrity.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens and post-issuance replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound access tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation at the resource server.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): OAuth2 client registration, authorization code flow, and Java/Spring applications.

**Remember:** **PKCE (RFC 7636) ensures a stolen authorization code alone is insufficient to obtain a token**, by requiring the client to prove the `code_verifier` matching the **`S256`** `code_challenge` bound to the code. Generate a fresh verifier with a CSPRNG per flow, keep it strictly within the appropriate transaction, verify state/issuer/redirect, and require the AS to verify PKCE along with one-time code and client policies. **PKCE does not protect access tokens after issuance**: APIs must still verify issuer, audience, expiration, scope, data-level permissions, and required token theft/replay defenses.
