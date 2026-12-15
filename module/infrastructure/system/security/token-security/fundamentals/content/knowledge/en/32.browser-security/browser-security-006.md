# PKCE for Public Browser Clients

## 1. What Problem Does PKCE Solve in the Browser?

A web application running JavaScript in the browser, such as a **Single Page Application (SPA)**, is typically a **public OAuth client**: application code is delivered to the user's device, and anyone can inspect the source, analyze network traffic they generate, or extract values embedded in the bundle. Therefore, the application **cannot keep a long-lived client secret confidential** like a backend with protected secret storage. Placing **client_secret** in JavaScript, frontend-bundled environment variables, or public configuration files does not turn an SPA into a confidential client.

In the **OAuth 2.0 Authorization Code Flow**, the client redirects the user to the **authorization server (AS)**, receives an **authorization code** via redirect, and sends that code to the token endpoint to exchange for an access token and, if issued, a refresh token. If an attacker obtains the authorization code and can exchange it, they can obtain tokens issued for the application and access resources.

**Proof Key for Code Exchange (PKCE, RFC 7636)** binds the authorization code to a **random secret generated per transaction**, called the **code_verifier**. The client sends only a derived hash **code_challenge** in the authorization request, retains the code_verifier, and proves possession of it when exchanging the code at the token endpoint. The AS accepts the code only if the verifier matches the recorded challenge.

PKCE is especially important for public browser clients because:

- There is no need to store a static client secret in the browser.
- It reduces the ability to exchange an **intercepted/leaked authorization code** when the attacker lacks the code_verifier.
- It links the **code request** step with the **code exchange** step within the same transaction.
- It can be combined with checks for **state**, **issuer**, **OIDC nonce**, **redirect URI**, **scope**, **audience**, **token lifetime**, and **sender-constraining**.

**Core limitation:** PKCE protects the **authorization code exchange**. It does **not** protect the entire browser session, does not by itself stop XSS or malicious JavaScript, does not replace access token/ID token validation, and does not guarantee that issued access/refresh tokens cannot be stolen afterward.

## 2. Where Do Public Browser Clients Fit in the OAuth/OIDC Model?

| Component | Role | What Needs to Be Controlled |
|---|---|---|
| **Browser + SPA** | Public client initiating authorization requests, holding short-lived verifiers, handling callbacks, and possibly calling APIs | Login transaction, state/nonce, code_verifier, tokens, and JavaScript limitations |
| **Authorization server / OpenID Provider** | Authenticates the user, receives code_challenge, issues authorization code, verifies verifier, issues tokens | Authorization code must be bound to client and PKCE transaction, single-use only |
| **Resource server** | Receives access token and makes API access decisions | Issuer, audience, expiration, scope/permissions, token binding, and policy-based revocation |
| **Backend for Frontend (BFF), if present** | Backend executing the OAuth flow and holding tokens server-side instead of JavaScript | Session cookie protection, CSRF, session/token management, never leaking tokens to frontend |

A **public client** still has a **client_id** identifying the registered application, but client_id is public metadata, not a password. PKCE does not prove that the request sender is a "genuine" copy of the app: any program knowing client_id can initiate its own flow. PKCE proves only that the code-exchange request possesses the **verifier corresponding to the challenge bound when the code was issued**.

Some systems use OAuth for login (OIDC) and then establish a **local session cookie**; others have the SPA hold access tokens to call APIs. In both cases, clearly identify **which credential is actually used at each trust boundary**:

- **Authorization code:** temporary, single-use code exchanged at the token endpoint.
- **Access token:** grants permission to access a resource server with the proper audience and scopes; may be JWT or opaque.
- **Refresh token:** used to request new access tokens at the AS; requires protection and its own lifecycle/revocation.
- **ID token:** when using OIDC, conveys the authentication result to the OIDC client; does not by default substitute for an API access token.
- **Session cookie:** if the app or BFF manages sessions, this credential may be auto-sent by the browser to the backend and must be defended against CSRF, session fixation, and session hijacking.

## 3. Threat Model: Leaked Authorization Code

Suppose an SPA registers client_id **browser-app** with the AS. After successful login, the AS redirects to:

~~~text
https://app.example.test/oauth/callback?code=CODE_A&state=STATE_A
~~~

If another party observes **CODE_A**, they may attempt to call the token endpoint to exchange it for tokens. Codes can leak through logs, misconfigured redirects, malware, browser extensions, third-party code, or callback-handling bugs. Exact redirect URI validation and HTTPS reduce risk but do not replace protection at the exchange step.

**Without PKCE**, a public client typically has no secret to protect the token request. If the AS checks only the code, client_id, and redirect_uri, an attacker with those values can attempt to redeem the code ahead of the legitimate app.

**With PKCE**, the AS stored **code_challenge** alongside the code. A thief holding only CODE_A without the corresponding **code_verifier** is rejected at the token endpoint. If the attacker obtains both the code **and** the verifier (for instance, via XSS reading JavaScript memory/state), PKCE no longer provides that boundary.

~~~mermaid
sequenceDiagram
    participant B as Browser SPA
    participant AS as Authorization Server
    participant X as Code thief
    B->>B: Generate code_verifier V and challenge C
    B->>AS: Authorization request with C, method=S256
    AS-->>B: Redirect callback with code A
    X->>AS: Exchange A, missing V or sending wrong verifier
    AS-->>X: invalid_grant; no tokens issued
    B->>AS: Exchange A with code_verifier V
    AS->>AS: SHA256(V) matches C bound to A
    AS-->>B: Token response per granted permissions
~~~

In practice, if a code has already been successfully exchanged by an attacker, it is no longer valid for the client; error messages do not distinguish "stolen code" from "already-used code" to avoid leaking internal state.

## 4. PKCE Mechanism with the S256 Method

### 4.1. Two Key Values

- **code_verifier:** a high-entropy random string generated by the client per authorization transaction. Per RFC 7636, length is **43–128 characters**, using unreserved characters: letters, digits, hyphen, period, underscore, and tilde.
- **code_challenge:** a value derived from the verifier. With method **S256**, the challenge is computed as:

~~~text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

**BASE64URL-ENCODE** here means URL-safe encoding **without "=" padding**. Never send the raw code_verifier to the authorization endpoint. The **plain** method sets the challenge equal to the verifier, so it provides no protection against someone observing the authorization request as S256 does; public browser clients should require **S256** and never silently downgrade to plain.

A common approach is generating **32 random bytes with a CSPRNG** and unpadded base64url encoding them: the result is **43 characters** and provides **256 bits of entropy** prior to encoding. Do not use username, current timestamp, Math.random(), a hardcoded constant in source code, or a shared verifier across logins.

### 4.2. Lifecycle of a Transaction

1. The SPA generates a fresh **code_verifier V**, **code_challenge C = S256(V)**, and random **state** for the transaction.
2. The SPA stores V along with state, expected issuer, redirect URI, creation timestamp, and **nonce** if OIDC uses nonce.
3. The browser redirects to the **trusted configured authorization endpoint**, carrying response_type=code, client_id, redirect_uri, scope, state, code_challenge, and code_challenge_method=S256.
4. The AS authenticates the user/obtains consent per policy and issues an **authorization code A** bound to **client_id, redirect_uri, and C**.
5. The browser receives the callback with **code A** and **state**; the client verifies that the callback matches the transaction, issuer (if applicable), expiration, and checks for anomalous requests.
6. The SPA sends **A and V** to the **expected AS token endpoint**. The AS computes S256(V), compares it with stored C, and confirms the code is unused/unexpired and satisfies all constraints.
7. If valid, the AS **consumes the code once** and issues tokens per authorization. The client discards sensitive transaction data and handles tokens according to the chosen architecture.

~~~mermaid
sequenceDiagram
    participant SPA as Browser public client
    participant AS as Authorization Server
    participant API as Resource Server
    SPA->>SPA: V = random(32 bytes); C = base64url(SHA256(V))
    SPA->>SPA: Store V, state, expected issuer for transaction
    SPA->>AS: GET /authorize?response_type=code&code_challenge=C&method=S256...
    AS-->>SPA: Redirect ?code=A&state=STATE
    SPA->>SPA: Verify state, issuer, and transaction
    SPA->>AS: POST /token: code=A, code_verifier=V, client_id
    AS->>AS: Code unused, matching client/redirect, S256(V)=C
    AS-->>SPA: access token; ID/refresh token if issued
    SPA->>API: API request with access token for proper audience
    API-->>SPA: Result per scope and authorization
~~~

PKCE verifies the **link between code and verifier**, not what the user is allowed to do at the API. The AS and RS must still enforce token type, issuer, audience, scope, lifetime, and revocation policies.

## 5. Generating Verifier and Challenge in Browser JavaScript

Modern browsers provide the **Web Crypto API**. The following example uses **crypto.getRandomValues** and **crypto.subtle.digest**, requiring no third-party cryptography libraries. This code is illustrative for frontends running in a **secure context**; it does not include full production transaction storage, callback handling, or token verification.

~~~javascript
function base64url(bytes) {
  const binary = Array.from(bytes, (byte) => String.fromCharCode(byte)).join("");
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

function secureRandomBase64url(byteCount = 32) {
  const bytes = new Uint8Array(byteCount);
  crypto.getRandomValues(bytes);
  return base64url(bytes);
}

async function createPkcePair() {
  // 32 random bytes -> 43-char verifier, 256 bits of entropy.
  const codeVerifier = secureRandomBase64url(32);
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(codeVerifier)
  );
  const codeChallenge = base64url(new Uint8Array(digest));

  return { codeVerifier, codeChallenge, codeChallengeMethod: "S256" };
}

// Single-use per authorization transaction.
const { codeVerifier, codeChallenge } = await createPkcePair();
const state = secureRandomBase64url(32);
const nonce = secureRandomBase64url(32); // When OIDC nonce is required
~~~

**Logic check:** the verifier is an ASCII string from the valid character set. SHA-256 hashes the bytes of the verifier string; the challenge is the unpadded base64url encoding of the 32-byte digest. Hashing binary bytes or mistakenly encoding as standard Base64 can cause the AS to reject the verifier.

**Do not use** Math.random() to generate verifier, state, or nonce. **Do not write** sensitive verifier/challenge values to debug logs. While the challenge appears in the authorization URL and is not considered a secret, the verifier must only be sent to the **intended token endpoint** during code exchange.

### 5.1. Initiating the Authorization Request

~~~javascript
const issuer = "https://identity.example.test"; // Trusted configuration
const clientId = "browser-app";
const redirectUri = "https://app.example.test/oauth/callback";
const tokenEndpoint = issuer + "/token";
const authorizeEndpoint = issuer + "/authorize";

const { codeVerifier, codeChallenge } = await createPkcePair();
const state = secureRandomBase64url(32);
const nonce = secureRandomBase64url(32);
const transaction = {
  expectedIssuer: issuer,
  clientId,
  redirectUri,
  tokenEndpoint,
  codeVerifier,
  nonce,
  createdAt: Date.now()
};

// Illustrates short-lived storage only. Same-origin XSS can still read it.
// Each state is a distinct key to support multiple tabs/parallel transactions.
sessionStorage.setItem("oauth_tx_" + state, JSON.stringify(transaction));

const url = new URL(authorizeEndpoint);
url.searchParams.set("response_type", "code");
url.searchParams.set("client_id", clientId);
url.searchParams.set("redirect_uri", redirectUri);
url.searchParams.set("scope", "openid profile");
url.searchParams.set("state", state);
url.searchParams.set("nonce", nonce);
url.searchParams.set("code_challenge", codeChallenge);
url.searchParams.set("code_challenge_method", "S256");

window.location.assign(url.toString());
~~~

The URLs above are dummy examples. In real systems, endpoints must come from **verified metadata** or trusted configuration for the exact issuer rather than naive path concatenation if the AS uses different paths. Using **sessionStorage** preserves the verifier across a redirect in the same tab, but does not keep the verifier secret from **XSS, malicious extensions, or same-origin JavaScript**. A BFF architecture keeps the verifier server-side, reducing sensitive credentials exposed in the browser.

**Do not reuse** a single verifier across logins, store verifiers permanently in localStorage, or send the verifier in the authorization URL. For parallel transactions, each must have its own state and verifier; never hold a single global variable that a new request can overwrite.

## 6. Sample HTTP Requests

### 6.1. Authorization Request: Send Challenge Only

~~~http
GET /authorize?response_type=code&client_id=browser-app&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=openid%20profile&state=<STATE>&nonce=<NONCE>&code_challenge=<CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

The AS may then redirect:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=<AUTH_CODE>&state=<STATE>&iss=https%3A%2F%2Fidentity.example.test
Cache-Control: no-store
~~~

The **iss** parameter in the authorization response assumes the AS supports **RFC 9207**. Multi-AS clients must validate the returned issuer against the transaction's expected issuer or apply equivalent **authorization server mix-up** mitigations. Never select a token endpoint from an unverified URL parameter in the callback.

### 6.2. Token Request: Send Verifier

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTH_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&client_id=browser-app&code_verifier=<VERIFIER>
~~~

The token endpoint verifies:

- The authorization code exists, **has not been used**, is unexpired, and belongs to the right client.
- The **redirect_uri** in the token request matches the value bound to the authorization code per protocol/AS requirements.
- The recorded method for the code is **S256**, the verifier is syntactically valid, and **BASE64URL(SHA256(ASCII(verifier)))** matches the challenge stored when issuing the code.
- Any additional client authentication and security conditions required by the flow/client type.

Public browser clients **do not send client_secret** and must not invent an embedded frontend secret. If an endpoint registered as a public client still demands client_secret from the AS, review the client registration and the AS's browser-client configuration.

When the verifier is wrong or the code is invalid, the token endpoint should return **invalid_grant** per OAuth; it must not issue tokens or "retry with plain." Typical error response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
~~~

**Authorization codes must be single-use.** Once a code exchange succeeds, subsequent attempts using the same code must be rejected even with the valid verifier. PKCE adds protection to the code but does not replace code lifetime limits, client binding, redirect URI binding, or single-use enforcement.

## 7. Handling Callbacks Safely in an SPA

The callback is where the browser receives **code**, **state**, or **error**. The client should execute checks in order to avoid sending a code to the wrong AS or mixing up transactions:

1. Receive **code/state** via the configured response mode. For query-based redirects, avoid letting unnecessary scripts and analytics trackers collect the callback URL.
2. Verify **state** matches an active, unexpired, unconsumed pending transaction belonging to the logical tab/session. Reject missing, duplicate, or unknown state values.
3. Read **expectedIssuer, clientId, tokenEndpoint, redirectUri, codeVerifier** from the transaction. Do not read these from arbitrary URL parameters to override configuration.
4. If the AS uses **RFC 9207**, verify **iss in the authorization response** matches the expected issuer **before exchanging the code**.
5. Remove sensitive parameters from the displayed URL when feasible, e.g., via the History API after extracting and validating callback data, without breaking page refreshes/recovery.
6. Send code and verifier to the **exact token endpoint** over HTTPS with CORS; record completion only after the AS returns valid tokens.
7. If using OIDC, validate the **ID token** for issuer, audience matching client_id, signature, expiry, and corresponding **nonce**; use a vetted OIDC library for protocol verification.
8. Clear code_verifier, state, nonce, and transaction state on completion or failure; prevent **callback replay** and do not automatically retry the token request with the same code after an ambiguous outcome.

Minimal **pseudocode**:

~~~text
handleCallback(response):
    require exactlyOneValidState(response.state)
    tx = findPendingTransaction(response.state)
    require tx exists && !tx.expired && !tx.consumed

    if response.error exists:
        expireTransaction(tx)
        return genericLoginError

    require response.code exists
    require correctIssuerForAuthorizationResponse(response, tx)
    require tx.tokenEndpoint is registered trusted endpoint

    markTransactionExchanging(tx)
    tokens = POST tx.tokenEndpoint(
        grant_type = authorization_code,
        code = response.code,
        client_id = tx.clientId,
        redirect_uri = tx.redirectUri,
        code_verifier = tx.codeVerifier
    )

    require validTokenResponse(tokens, tx)
    if OIDC:
        validateIdTokenIssuerAudienceSignatureNonce(tokens.id_token, tx)
    consumeAndDeleteTransaction(tx)
    establishApplicationState(tokens)
~~~

In an SPA, marking a transaction processed via **sessionStorage** alone does not defend against same-origin malicious code, though it mitigates double-callback bugs and accidental duplicate code submissions by app logic. In multi-tab or multi-instance setups, race conditions must be managed; the AS remains the authority enforcing **single-use** authorization codes.

### 7.1. Why Check State If PKCE Is Already Used?

**PKCE** proves verifier possession at code exchange. **state** binds the authorization response to the **login transaction the client initiated**, commonly serving CSRF defense and request context correlation. Certain profiles allow PKCE to cover part of the CSRF objective when supported by the AS; in browser clients, maintaining an unpredictable state bound to the transaction still improves testability, observability, and context isolation.

Especially with multiple issuers, **a valid state alone does not verify the issuer**. The client must know which AS was expected to issue the code and use protocol-defined authorization response issuer identification.

### 7.2. How Does OIDC Nonce Differ from PKCE?

In OIDC, **nonce** binds the ID token to the corresponding authentication request; the client must validate the value returned inside the ID token per the active profile. Nonce is not a verifier for exchanging an authorization code, and **code_verifier** does not replace checking the ID token's signature, audience, issuer, or nonce.

Do not send an ID token to an API simply because it is a validly signed JWT. The **access token** is the credential for resource servers; APIs must enforce **audience, scope, and token type** per their configuration.

## 8. Authorization Server Configuration for Browser Clients

PKCE is secure only when the AS **enforces** every binding; if the frontend generates a proper challenge but the backend token endpoint accepts exchanges without a verifier, the mechanism is bypassed.

Key implementation requirements:

- Register the SPA as a **public client**, with a **client_id** and policy-compliant redirect URIs. Never assume a secret can remain confidential in JavaScript.
- Require **Authorization Code Flow with PKCE S256** for that client; reject requests missing code_challenge, missing method, or using disallowed methods per policy.
- At code issuance, record **code_challenge + method + client_id + redirect_uri** (and other authorization constraints) in trusted state bound to the code.
- At the token endpoint, validate the verifier syntax and **compare against the stored challenge**; never allow the client to alter the code's method or challenge during exchange.
- Codes must be **short-lived and single-use**, protected against race conditions across multiple server instances.
- Validate **exact redirect_uri** against registration; disallow uncontrolled wildcards/open redirects.
- Enforce HTTPS for authorization, callback, and token endpoints (except controlled testing environments).
- If multiple AS instances exist, provide/configure **issuer metadata** and mix-up defenses; never let the callback choose an arbitrary AS.
- Issued tokens must be restricted in scope, audience, lifetime, and bound to the proper client/grant. Valid PKCE **is never a reason to grant broader privileges**.

### 8.1. CORS at the Token Endpoint

If an SPA makes a direct cross-origin **fetch** to the token endpoint, the browser enforces **CORS**. The AS must support this call pattern when serving browser clients, typically allowing registered origins and required methods/headers.

CORS is a **browser policy governing JavaScript access to cross-origin responses**; it is **not client authentication** and does not prove the caller is the genuine SPA. Non-browser programs can still send HTTP requests directly to the token endpoint; therefore, the server **must enforce code, verifier, client_id, redirect_uri, and all other checks** regardless of how tight CORS is.

Avoid reflecting arbitrary Origins when policy forbids it. Never use "CORS blocks it" as an excuse for omitting PKCE. If the token endpoint does not support CORS for SPAs, adopt a compliant client/AS architecture such as a BFF rather than exposing secrets in the frontend.

## 9. Does PKCE Solve Access Token or Refresh Token Storage?

**No.** PKCE protects the **authorization code exchange**. Once the AS issues tokens, security depends on **where tokens are stored, how they are sent, and how they are verified**.

| Location / Architecture | Benefits | Limitations |
|---|---|---|
| **SPA keeps access token in memory** | Limits persistence across tab close/refresh | XSS/malicious code in the same origin can still read tokens or make requests as the user |
| **sessionStorage** | Scoped to tab and survives reload/redirect in some cases | Same-origin JavaScript can read it; XSS remains a threat |
| **localStorage** | Convenient, persists across browser restarts | Any compromised same-origin JavaScript can read and steal it; should not be treated as a secret vault |
| **HttpOnly cookie with BFF** | Frontend JavaScript does not directly read server-side tokens; browser holds only a session cookie | Must defend against CSRF, session fixation, cookie threats, XSS-driven actions, and session lifecycle issues |
| **Sender-constrained token (DPoP)** | Reduces the value of leaked access/refresh tokens without the corresponding key | Does not stop XSS from asking the browser to sign proofs; keys and proof replay checks must be managed |
| **Refresh token rotation** | Can detect reuse of an already-used refresh token | Requires family state, concurrency handling, revocation, and appropriate refresh-token issuance policies |

If the AS issues a **refresh token** to a browser client, apply **sender-constraining or refresh token rotation** per OAuth 2.0 Security BCP (RFC 9700), limiting lifetime and scope. Never grant unbounded refresh tokens without leak/reuse protections. Verify expiry policies, revocation support, logout handling, and token-loss recovery.

In a **BFF** model, the backend is typically a **confidential OAuth client** (if capable of keeping a secret and authenticating appropriately) or at least the component holding code_verifier and tokens server-side. The browser calls the BFF with a session cookie, and the BFF calls APIs with an access token. This architecture reduces token exposure in JavaScript, though **CSRF protection, session fixation defense, and session locking** remain vital.

**Relationship to JWT and opaque tokens:** the format of the issued access token does not change how PKCE works. JWTs require trusted signature verification plus issuer/audience/exp/scope checks; opaque tokens require trusted introspection/lookup. Never let PKCE success skip checks at the resource server.

## 10. Attacks PKCE Does Not Prevent by Itself

| Scenario | How far does PKCE help? | Additional Controls |
|---|---|---|
| Another party obtains **authorization code** without verifier | Blocks code exchange if AS validates S256 properly | HTTPS, exact redirect URI, short-lived code |
| Attacker obtains **both code and verifier** | Cannot stop code exchange via PKCE alone | XSS defenses, minimize third-party scripts, transaction protection, device hygiene |
| Active XSS inside SPA origin | Can read verifier/tokens or hijack the flow | CSP, output escaping, minimal third-party scripts, SRI where applicable, dependency audits |
| AS allows omitting verifier during exchange | PKCE is bypassed | Enforce PKCE at AS; negative test cases |
| Attacker forces client to use **plain** or drop challenge | Can defeat S256 protection | Enforce S256 only, disallow downgrade |
| Authorization response from **wrong AS** | PKCE does not bind the issuer itself | RFC 9207 / mix-up defenses, trusted issuer configuration |
| Token issued with wrong audience/scope | PKCE is not authorization verification | Least-privilege AS issuance; RS checks aud/scope and policy |
| Access token stolen post-login | Does not protect already-issued tokens | Short lifetime, sender-constraining, avoid URL/log leaks |
| Refresh token leaked or replayed | Does not detect refresh token reuse | Rotation, token family, sender-constraining, revocation |
| Session cookie fixation at BFF | PKCE does not rotate session cookies | Rotate session ID on login, invalidate old ID |
| OAuth login CSRF / code injection | PKCE helps bind code to transaction, not all variants | state, issuer, redirect URI, nonce for OIDC, transaction verification |

**Remember:** replay defense at the **code exchange** step does not equal replay defense for subsequent bearer tokens. Every credential has its own **intended recipient, storage boundary, lifecycle, and validation rules**.

## 11. Common Implementation Mistakes

### 11.1. Sharing a Single Verifier

~~~text
Wrong:
  const CODE_VERIFIER = "hard-coded-value-for-all-users-and-logins"

Right:
  login attempt #1: verifier V1, state S1
  login attempt #2: verifier V2, state S2
  V1 and V2 are independent, random, each bound solely to its own transaction
~~~

A static or reused verifier loses most protection once one transaction is observed. For multi-tab flows, avoid storing a single `sessionStorage` key named **code_verifier** that a second login tab overwrites.

### 11.2. Generating a Low-Entropy Verifier

~~~javascript
// Insecure:
const verifier = Date.now().toString() + Math.random().toString();

// Use CSPRNG:
const verifier = secureRandomBase64url(32);
~~~

PKCE requires a practically unguessable secret. SHA-256 does not "rescue" a verifier derived from predictable inputs.

### 11.3. Sending the Verifier in the Authorization Request

~~~text
Wrong:
  /authorize?...&code_verifier=V

Right:
  /authorize?...&code_challenge=S256(V)&code_challenge_method=S256
  /token: code_verifier=V
~~~

If the verifier travels in the authorization request, any observer sees both code_challenge and verifier, severely undermining PKCE protection.

### 11.4. Trusting Redirect or Issuer from the Callback

~~~text
Wrong:
  tokenEndpoint = query.get("token_endpoint")
  issuer = query.get("issuer")
  POST code to that URL

Right:
  tx = transactionStore.get(validatedState)
  expectedIssuer = tx.expectedIssuer
  tokenEndpoint = trustedMetadata[expectedIssuer].tokenEndpoint
  verify response issuer before POSTing code
~~~

This also prevents **authorization server mix-up**: never let unverified callback data dictate where to send authorization codes or verifiers.

### 11.5. Forgetting to Strip the Authorization Code from the URL

A callback containing a code in its query string can appear in history, logs, or analytics. The client should process and clean the URL early, set Referrer-Policy, and avoid loading third-party scripts on the callback. However, URL cleanup does not replace **single-use, short-lived** codes and **enforced PKCE** at the AS.

### 11.6. Treating CORS as Client Authentication

CORS only limits browser script access to cross-origin responses; it does not make a JavaScript SPA a confidential secret holder. Non-browser requests do not follow CORS. Public clients still require PKCE and AS-side OAuth validation.

## 12. PKCE Test Suite for Public Browser Clients

### 12.1. Integration Test Matrix

| Case | Test Input | Expected Outcome |
|---|---|---|
| **Valid S256 flow** | Challenge from verifier V, unused code, matching client/redirect | Tokens issued per granted permissions |
| **Missing code_verifier** | Token request without verifier | Rejected, no tokens issued |
| **Mismatched verifier** | Code created with V1, token request sends V2 | Rejected with appropriate invalid_grant |
| **Malformed verifier** | Too short, too long, or invalid characters | Rejected |
| **Invalid method** | Authorization request missing method or requesting plain when policy requires S256 | Rejected, no downgrade |
| **Missing challenge** | Public client requests authorization code without PKCE | AS rejects per mandatory PKCE policy |
| **Reused authorization code** | Exchange A successfully, then resend A with valid verifier | Subsequent attempt rejected |
| **Expired code** | Token request after code timeout | Rejected |
| **Code belongs to another client** | Use client_id B to exchange client A's code | Rejected |
| **Redirect URI mismatch** | Token request sends redirect URI differing from transaction | Rejected |
| **Unknown or reused state** | Callback with non-matching state | Client does not send token request |
| **Issuer mismatch** | State for AS_A, response iss=AS_B | Client does not send code/verifier to token endpoint B |
| **Concurrent tabs** | Two logins creating two transactions | No verifier overwrite; each callback exchanges only its own code |
| **ID token nonce mismatch** | OIDC returns nonce differing from transaction | Login rejected |
| **Valid CORS** | Allowed origin SPA calls token endpoint | Browser receives response per allowed config |
| **Disallowed CORS origin** | Disallowed browser origin | Browser cannot read response; AS still enforces OAuth checks on all HTTP requests |
| **Wrong token aud/scope** | Cryptographically valid token lacking API audience/scope | RS rejects |
| **Refresh token reuse** | Rotation: resubmit already-used token | AS detects reuse and revokes family per policy |

### 12.2. Testing the S256 Formula

Validate Web Crypto output against the **test vector in RFC 7636**:

~~~text
code_verifier:
  dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

S256(code_verifier):
  E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

The values above are **public test vectors**—never use them as real verifiers. If JavaScript produces a different challenge, inspect encoding (ASCII/UTF-8 for valid verifier characters), SHA-256, base64url translation, and removal of "=" padding.

### 12.3. Browser and API Testing

Beyond formula unit tests, run end-to-end tests in a **real browser** or harness accurately modeling redirects, sessionStorage, and CORS. Simulate concurrent logins, refreshing on the callback page, error callbacks, popup logins, and browser Back navigation. Verify every token request targets the **exact expected AS** and the app never resends code/verifier after transaction completion.

When inspecting logs or network captures in test environments, redact **authorization codes, verifiers, access tokens, and refresh tokens** from exported or shared artifacts; passing tests does not make it safe to expose credentials.

## 13. Verifiable Implementation Guide

For an SPA using OAuth 2.0/OIDC, the engineering team can verify:

1. **Client registration:** public client, exact redirect URI, Authorization Code + PKCE S256 enforced; no client secret in bundle.
2. **Flow initiation:** each login creates fresh high-entropy verifier/state, plus nonce if OIDC requires; values bound to the transaction and issuer.
3. **Authorization request:** sends S256 challenge, never verifier; targets trusted authorization endpoint with proper scope.
4. **Callback:** checks state and issuer before exchanging code; rejects invalid/expired/reused callbacks.
5. **Token request:** POSTs to configured token endpoint with exact verifier, single-use code; CORS configured appropriately.
6. **Receiving tokens:** validates ID token per OIDC if present; never uses ID token as an access token.
7. **API calls:** uses access token with matching audience/scope; resource server validates issuer, aud, exp, and permissions.
8. **Token storage:** assesses XSS risk, third-party scripts, and BFF suitability; limits browser credential lifetime.
9. **Refresh/logout:** if refresh tokens exist, enforces rotation or sender-constraining; revokes and clears state per policy.
10. **Monitoring and testing:** includes negative tests for missing/wrong verifier, downgrade, state/issuer mismatch, concurrency, code replay, and log leakage.

Production applications should rely on a maintained OAuth/OIDC library supporting PKCE, state, nonce, issuer validation, and compliant callback handling. Writing a challenge helper is simple, whereas **the full authentication protocol** spans many rules that ad-hoc snippets easily miss.

## 14. Knowledge Check

1. Why is an SPA running in a browser a public client even when JavaScript is minified and served over HTTPS?
2. How do code_verifier and code_challenge differ? Why does the authorization request send only the challenge?
3. Why is generating 32 bytes with **crypto.getRandomValues** appropriate while Math.random() is not?
4. What is the exact **S256** formula? Does base64url include trailing "=" padding?
5. If an attacker has the authorization code without the verifier, how must the token endpoint respond?
6. If an attacker obtains **both code and verifier** via XSS, what can PKCE still protect?
7. Why must the token endpoint never be chosen from a URL taken directly from the callback?
8. What distinct roles do **state**, **PKCE**, **OIDC nonce**, and **issuer identification** serve?
9. Can CORS replace client authentication or PKCE? Why or why not?
10. After successful code exchange, what access token fields must the resource server verify?
11. Why can an SPA using PKCE still suffer refresh token theft? What policy should govern refresh tokens?
12. When a user opens two login tabs simultaneously, what bug occurs if only a single verifier key is stored?
13. How does a BFF change where access tokens and code_verifier live, and why do BFF session cookies still require protection?
14. Write a test scenario proving that a once-used code cannot be exchanged again even with the correct verifier.

**Key takeaway:** For **public browser clients**, use **Authorization Code Flow + PKCE S256** to bind the authorization code to a random **per-transaction** verifier. The AS must enforce that binding at exchange time. The client must still validate state/issuer/nonce, and post-login tokens and sessions require appropriate storage, validation, least-privilege scoping, revocation, and replay defenses.

## References

- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** specifies code_verifier, code_challenge, S256, validation, and test vector.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization code grant, token endpoint, redirect URI, state, and client types.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** PKCE guidance, authorization code/refresh token protection, issuer mix-up, and modern OAuth threats.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** authorization response iss parameter to mitigate issuer mix-up.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** authorization server metadata and endpoints.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** mechanism binding access/refresh tokens to keys to limit stolen-token use.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** validating JWT access tokens by issuer, audience, expiration, client, and token type.
- **OpenID Connect Core 1.0:** ID token validation and nonce in OIDC flows.
- **OWASP OAuth 2.0 Cheat Sheet and OAuth 2.0 for Browser-Based Apps guidance:** implementing OAuth/PKCE in browsers, token storage models, and web app security.
