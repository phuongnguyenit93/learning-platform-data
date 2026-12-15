# Public client protection

A single-page application (SPA) running JavaScript in a browser or a mobile app installed on a user's device needs to sign in via OAuth 2.0/OIDC. The application can publish its `client_id`, yet **cannot keep a shared client secret as a trustworthy secret**: JavaScript source is downloaded to the device, and mobile binaries can be decompiled. How, then, does the Authorization Server (AS) avoid issuing tokens to someone who just intercepted the **authorization code** on the redirect path?

**PKCE (Proof Key for Code Exchange, pronounced "pixy")** solves a key part of this problem by binding the authorization code to a **short-lived, random per-transaction secret**: `code_verifier`. The client sends a **`code_challenge`** derived from the verifier in the authorization request, yet sends the **actual verifier** only at the token endpoint. When exchanging the code, the AS verifies the two values match. A party holding only the code from the callback **does not satisfy** the requirements to exchange the code for tokens.

**PKCE does not turn a public client into a confidential client and does not make an access token sender-constrained.** If an attacker obtains both code and verifier, executes JavaScript within the SPA's own origin, steals the access token after issuance, or hijacks the user session, PKCE alone does not resolve it. This lesson places PKCE alongside redirect URI validation, `state`, issuer binding, token storage, refresh token rotation, and authorization checks at the Resource Server.

This is the **“Public client protection”** lesson in the **PKCE** chapter of the **Security Token Security Fundamentals** module. Objective: understand *what a public client is protected against, where the limits lie, and how to implement PKCE S256* across the OAuth 2.0/OIDC lifecycle, whether the AS issues JWT or opaque access tokens.

## 1. What is a public client? Why is client ID not enough?

OAuth 2.0 classifies clients by **their ability to keep credentials secret**, not by whether an app has a polished UI or runs on a phone.

| Client type | Example | Can it protect a shared client secret from end users? | Primary strategy |
|---|---|---|---|
| **Public browser client** | Vue/React SPA running in browser | **No**: JS, bundles, and runtime data can be inspected by users | Authorization Code + PKCE; protect callback, JS, tokens, and session |
| **Public native client** | Android, iOS, desktop app installed on device | **Cannot be assumed**: secrets embedded in binaries can be extracted | External browser + Authorization Code + PKCE; secure native redirects |
| **Confidential web client / BFF** | Backend holding secret/private key server-side | **Yes**, provided infrastructure and secret storage are protected | Client authentication **and** PKCE, session/CSRF protection |
| **Confidential workload** | Service-to-service worker | **Yes**, via workload identity/private key/secret manager | Client Credentials or suitable grant; PKCE irrelevant without authorization code |

`client_id` is a **public identifier issued by the AS to the client**. It selects the client registration: redirect URIs, grant types, scopes, client authentication method, and policy. It **does not prove** the request came from a "genuine" app build.

For instance, an attacker copies `client_id=mobile-invoices` from the app binary and initiates an authorization request themselves. That alone does not grant the attacker Alice's/An's tokens. The AS still requires user authentication/consent, ensures the authorization code matches the request, checks PKCE, and validates the redirect URI. Yet PKCE **does not prove an app binary is authentic**: a legitimate public client lacks a shared secret to serve as a unique secret anchor.

### Public client does not mean "no security needed"

Not being able to hold a **shared secret** does not mean skipping defenses. The client still needs:

- Exact `redirect_uri` registration verified by the AS.
- Per-authorization `state`/transaction creation; callback verification.
- PKCE `S256` with verifier protection until code exchange.
- Expected issuer/AS validation with multiple providers, and ID token verification if using OIDC.
- No leakage of access/refresh tokens via URLs, logs, telemetry, or untrusted JavaScript.
- Tight scopes, audience, expiry, and data permissions; refresh token protection per BCP.

## 2. Which step in OAuth 2.0 does PKCE protect?

The Authorization Code Flow comprises two authorization-data issuance steps:

1. **Authorization endpoint**: browser navigates to the AS, user authenticates/consents; AS returns an **authorization code** via the client's redirect URI.
2. **Token endpoint**: client sends the code to the AS to exchange for an access token, and potentially an ID token/refresh token per grant.

**Without PKCE:** an intercepted code can be submitted at the token endpoint, especially since public clients lack a confidential client authentication method.

**With PKCE S256:** the AS bound the code to a challenge; the token endpoint additionally requires the **matching verifier**. A code alone cannot exchange for tokens.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User An
    participant C as SPA / Mobile Public Client
    participant B as Browser / External User Agent
    participant AS as Authorization Server
    participant X as Attacker with code only
    C->>C: Generate secret verifier V, challenge=S256(V)
    C->>B: Initiate authorization request
    B->>AS: client_id, redirect_uri, state, challenge, method=S256
    AS->>AS: Validate client, redirect URI, policy/PKCE
    AS->>U: Login and consent
    U-->>AS: Complete
    AS-->>B: Redirect with code C0 and state
    B-->>C: Callback with code C0
    Note over X: Attacker intercepts C0
    X->>AS: POST /token: code C0, wrong/missing verifier
    AS-->>X: invalid_grant; no token issued
    C->>C: Validate state, issuer/transaction
    C->>AS: POST /token: code C0 + verifier V
    AS->>AS: Verify single-use code, client/redirect, and S256(V)
    AS-->>C: Access token if all conditions valid
~~~

The diagram depicts an attacker holding only the code and an illustrative request order. If the attacker submits the code with a wrong verifier before the client, the AS may block/log abuse or fail the transaction per policy; that **grants the attacker no tokens**. If the attacker already obtained **the verifier as well**, PKCE's protection condition is bypassed.

**PKCE protects authorization code exchange**, not every API call using an access token. Once issued, a copied bearer access token can be used at the right Resource Server within its lifetime and granted scope unless sender-constraining or revocation stops it.

## 3. `code_verifier`: short-lived per-transaction secret

According to **RFC 7636**, `code_verifier` is a high-entropy random string used **exclusively for a single authorization request**, with length **43–128 characters** from the URI unreserved character set: ASCII letters, digits, `-`, `.`, `_`, and `~`.

A safe, simple approach:

1. Use a **CSPRNG** (cryptographically secure random number generator) to generate **32 random bytes**.
2. Base64URL-encode **without padding** into a **43-character** string.
3. Store the verifier with the pending transaction on the client; **never send the verifier in the authorization URL**.
4. Delete or mark the transaction consumed after callback/code exchange; never reuse verifiers across logins.

~~~text
Authorization transaction T1:
  client_id        = invoice-spa
  expected_issuer  = https://auth.example.test
  redirect_uri     = https://app.example.test/oauth2/callback
  state            = random-state-S1
  code_verifier    = random-verifier-V1 (SECRET)
  code_challenge   = S256(V1) (PUBLIC COMMITMENT)
  expires_at       = short deadline
~~~

**Never use** `Math.random()`, timestamps, user IDs, emails, device IDs, predictable UUIDs, or a hardcoded string shared across sessions as a PKCE verifier. Browser CSPRNG is `crypto.getRandomValues`; Java uses `SecureRandom`; native platforms use supported cryptographic randomness sources.

### `state` and `code_verifier` should not be the same string

These two values serve distinct purposes:

- **`state`** is sent and returned over the front channel so the client correlates callbacks with authorization requests, mitigating login CSRF/callback injection; it is **exposed** in URLs.
- **`code_verifier`** must stay off the front channel and be presented **only at the token endpoint** over TLS to prove the transaction created the challenge.

Generate both from an independent CSPRNG and bind them to the same transaction. Never use the public `state` directly as the verifier, because an attacker could already read the secret you need to protect.

## 4. How do `code_challenge` and `S256` work?

With the `S256` method:

\[
\operatorname{code\_challenge} =
  \operatorname{BASE64URL\_NO\_PADDING}
  \bigl(\operatorname{SHA256}(\operatorname{ASCII}(\operatorname{code\_verifier}))\bigr)
\]

RFC 7636 defines it as **SHA-256 over the ASCII string of the verifier**, encoding the result as **Base64URL, omitting `=` padding**. Since SHA-256 returns 32 bytes, the encoded challenge is always **43 characters**.

~~~text
Verifier V (held solely by client in transaction)
    |
    | ASCII encoding
    v
SHA-256(V) -> 32-byte digest
    |
    | BASE64URL, without "=" padding
    v
Challenge C (sent to authorization endpoint)

AS stores C with authorization code.
On code exchange: AS recomputes S256(V') and compares to stored C.
~~~

### Verification example from RFC 7636

This is the **standard test vector** from RFC 7636 to verify implementations:

~~~text
code_verifier:
  dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge_method:
  S256

code_challenge:
  E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

This string is a **public test vector**, not a verifier for real users. In production, every authorization transaction must generate a fresh verifier.

### Should `plain` be used?

RFC 7636 includes the `plain` method, where the challenge is the verifier itself; when both verifier and code appear on the front channel, risk of simultaneous interception rises. For modern public clients, **prefer and enforce `S256`** per security policy, never silently downgrading from `S256` to `plain` just because an AS returned an error.

When AS/client intend `S256`, omitting `code_challenge_method` may trigger specification defaults in some implementations; never rely on ambiguous defaults. **Declare `code_challenge_method=S256` explicitly** and verify the AS recorded that exact method.

## 5. Two enforcement points at the Authorization Server

For PKCE to work, the AS must **require PKCE at the authorization endpoint** and **verify the challenge at the token endpoint**, with state bound to the same authorization code.

### 5.1. Upon receiving the authorization request

~~~http
GET /authorize?response_type=code&client_id=invoice-spa&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth2%2Fcallback&scope=invoice%3Aread&state=<state-redacted>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

The AS must check:

| Control | Why is it critical? |
|---|---|
| Client is registered and permitted `response_type=code` | Selects the right policy; self-asserted `client_id` is insufficient |
| `redirect_uri` matches client registration | Prevents sending codes to rogue URIs |
| Public client has PKCE `S256` per policy | Prevents issuing "unprotected" codes easily exchanged later |
| `code_challenge` has valid syntax/length for method | Prevents malformed challenges/bypasses |
| Scope/resource and consent are valid | Prevents privilege escalation via client request |
| AS stores challenge and method with authorization code | Token endpoint knows expected PKCE proof from trusted source |
| Authorization code is short-lived and single-use | Limits replay and code forwarding |

### 5.2. Upon receiving the token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=invoice-spa&
code=<authorization-code-redacted>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth2%2Fcallback&
code_verifier=<verifier-redacted>
~~~

The AS must look up the issued code and **reliably** check:

1. The code exists, is unexpired, and is **unused**; enforce atomic single-use in multi-instance environments.
2. The code was issued to the **exact client ID**; confidential clients must also authenticate per registration if applicable.
3. `redirect_uri` matches the URI used in the authorization request per OAuth contract.
4. The code's PKCE challenge/method exist and are valid; **recompute S256 from the supplied verifier** and compare against the stored challenge.
5. Granted grant, scope, subject, and resource/audience remain within policy; never escalate privileges from token request params.
6. After all checks pass, **consume the code exactly once** in a consistent transaction, then issue tokens.

**Important:** Never accept a token request missing the verifier when the code requires PKCE. Nor allow the client to send a verifier and supply a matching challenge at the token endpoint as if proving anything; the challenge **must be bound during the original authorization request**.

## 6. Trust diagram: what does PKCE not replace?

| Mechanism | What it protects | Does PKCE replace it? |
|---|---|---|
| **Client authentication** | Confidential client proves its credential at AS | **No** |
| **Redirect URI validation** | Prevents routing authorization code to rogue callbacks | **No** |
| **`state` / transaction correlation** | Rejects callbacks outside pending request/session | **Not completely**; must apply CSRF defenses per profile |
| **Issuer binding / mix-up defense** | Prevents sending codes to wrong AS or treating AS A responses as B's | **No** |
| **OIDC `nonce`/ID token validation** | Links ID token to authentication request; checks issuer/audience | **No** |
| **Access token validation** | RS checks signature/introspection, `iss`, `aud`, `exp`, `scope` | **No** |
| **Object-level authorization** | API checks user/tenant permissions on data | **No** |
| **Refresh token rotation/sender-constraining** | Mitigates stolen refresh token replay | **No** |
| **DPoP/mTLS sender-constrained access token** | Requires key/certificate proof when using access tokens | **No** |
| **TLS/XSS/storage protection** | Reduces runtime exposure of codes, verifiers, and tokens | **No** |

### PKCE offers incomplete defense when attackers control client runtime

An attacker executing JavaScript in the **same SPA origin** can:

- Read the verifier from memory/storage if malicious code runs at the right time.
- Initiate another authorization transaction from inside the SPA.
- Steal the access token post-exchange or call APIs directly with app privileges.
- Exfiltrate responses, scopes, or tokens to another host.

PKCE has no way to "distinguish good from malicious JavaScript in the same origin". Prevent **XSS**, limit third-party scripts, configure appropriate CSP, consider a BFF, and protect token chains across trust boundaries.

### PKCE also does not turn a bearer token into proof of possession

If an access token is **Bearer**, anyone holding the valid token string can try calling the target RS within its audience/scope/expiry, even without knowing the `code_verifier` used earlier. PKCE protects **token issuance via code**, not **every subsequent API request**. If defense against standalone copied access tokens is required, consider **DPoP (RFC 9449)** or **certificate-bound tokens (RFC 8705)** enforced at the RS.

## 7. SPA public client: PKCE in a JavaScript environment

An SPA must never embed a `client_secret` in JavaScript bundles, build env vars pushed to CDNs, or source maps. Even if named `SECRET`, users can download and read it at runtime.

### SPA design workflow

1. When the user clicks **Sign in**, generate a **fresh `state` and `code_verifier`** using `crypto.getRandomValues`.
2. Compute `code_challenge` via Web Crypto SHA-256 and unpadded Base64URL.
3. Store pending transaction per browser session/tab, including expected issuer, client ID, redirect URI, verifier, state, and TTL; keep inaccessible to cross-origin scripts.
4. Use **top-level navigation/redirect** to the trusted authorization endpoint; avoid AJAX "fetching login forms and copying HTML" unless explicitly supported by the AS profile.
5. On callback, extract code and state; validate the transaction **before** exchanging the code.
6. Send code + verifier to the token endpoint over HTTPS per client registration; if cross-origin from the browser, the AS must configure appropriate CORS.
7. Retain access and refresh tokens per threat model; avoid persisting long-lived secrets in JavaScript-readable storage unnecessarily.

~~~mermaid
flowchart TD
    S["SPA: user starts login"] --> G["CSPRNG: state and verifier V"]
    G --> H["S256(V) into challenge C"]
    H --> A["Browser redirects to AS with C and state"]
    A --> B["AS validates client, redirect, and PKCE policy"]
    B --> D["AS issues one-time authorization code"]
    D --> E["Browser callback: code and state"]
    E --> F{"State/issuer/transaction valid?"}
    F -- "No" --> Z["Reject callback; do not exchange code"]
    F -- "Yes" --> T["POST /token: code + verifier V"]
    T --> K{"AS checks S256(V)=C and code binding?"}
    K -- "No" --> X["invalid_grant"]
    K -- "Yes" --> R["Issue access token per grant"]
~~~

### Where to store the verifier?

`code_verifier` only needs to survive **one authorization transaction**, not as a long-lived credential. In SPAs with full-page redirects, preserve the pending transaction across navigation away and back: use **per-tab session storage** or transaction/session management provided by a trusted OAuth client SDK; if using cookies/BFF, keep the verifier **server-side**.

No browser storage is completely immune to XSS if same-origin JavaScript can read/control the transaction. `sessionStorage` scopes lifetime to a tab yet **does not block XSS**. `localStorage` persists longer and tends to concentrate secrets. If the transaction is lost when the browser returns, **initiate a fresh flow** rather than dropping PKCE to "auto-recover login".

### CORS is not OAuth authentication

The authorization endpoint is typically reached via **browser navigation**. For a public SPA, the **token endpoint** may require CORS when the SPA uses cross-origin `fetch` to exchange the code; CORS policy is an AS decision. CORS lets JavaScript from a specific origin read responses; it **does not** prove a public client holds a secret, replace `redirect_uri` validation/PKCE, or protect APIs against `curl` with a leaked token.

If the AS does not allow token endpoint CORS for browser clients, never bypass it with an uncontrolled open proxy; consider a **BFF or another client architecture** supported by the AS.

## 8. Native apps: PKCE stops code interception at redirect

Mobile/desktop apps are public clients because attackers can extract credentials from binaries or intercept certain callback paths. **RFC 8252** describes native redirect patterns and recommends an **external user-agent** instead of embedding login inside an app-controlled WebView.

| Redirect type | Example | Risk | Mitigation |
|---|---|---|---|
| **Private-use URI scheme** | `com.example.invoice:/oauth2redirect` | Another app can register the same scheme to receive codes | PKCE S256, state, OS association policy if available |
| **App-claimed HTTPS redirect** | `https://login.example.test/mobile/callback` | Misconfigured association or domain | OS-verified association, PKCE, and callback validation |
| **Loopback interface** | `http://127.0.0.1:53217/callback` | Another app can race port/listener; accidental public bind | Bind loopback only, dynamic port per RFC 8252, PKCE, and state |

### Loopback ports are a bounded exception

For native apps, the AS must allow varying **ports** on loopback URIs when applying RFC 8252. This is a **port** exception, not permission for wildcard hosts/paths or public HTTP callbacks.

~~~text
Registered native loopback:
  http://127.0.0.1/callback

Runtime authorization request:
  redirect_uri=http://127.0.0.1:53217/callback

Must remain constrained:
  scheme = http (for local loopback only in this profile)
  host   = 127.0.0.1
  path   = /callback
  port   = dynamic permitted
~~~

Prefer literal loopback IP addresses like `127.0.0.1` or `[::1]` over relying on `localhost` and name resolution trust. Listeners must genuinely bind to loopback, never all interfaces.

### What if another app intercepts the code?

Suppose a rogue app registers the same URI scheme and receives callback `code=C0`. If the legitimate client used PKCE S256, the rogue app **lacks verifier V0**, and the token endpoint will refuse to issue tokens from C0 alone. That is a core threat model making PKCE essential for native apps.

However, if the rogue app also steals the verifier from the real app's memory/IPC/logs, or controls the app itself, PKCE is insufficient. Native clients need secure storage for long-lived credentials, restricted debug logs, isolated IPC, app updates, and runtime protection.

## 9. `state`, issuer, nonce, and injection vectors

PKCE mitigates code interception, yet secure OAuth integration must also handle **login CSRF, code injection, and AS mix-up**.

### 9.1. State links callback to request

A pending transaction should hold:

~~~text
PendingAuth(T1):
  state           = random S1
  client_id       = invoice-spa
  issuer          = https://auth.example.test
  redirect_uri    = https://app.example.test/oauth2/callback
  code_verifier   = random V1
  created_at      = trusted client time
  consumed        = false
~~~

The client must reject callbacks if state is missing, wrong, expired, or already consumed. Mark transactions single-use so parallel callbacks cannot both attempt code exchange. **Never accept a code from another tab/session just because the callback hostname matches**.

### 9.2. AS mix-up

When a client supports multiple ASs, an attacker may try causing a code from AS A to be sent to AS B's token endpoint. The client must bind the **expected issuer/AS to the transaction**. If the AS supports **RFC 9207**, match the authorization response's `iss` parameter against the stored issuer; otherwise apply profile-appropriate mix-up defenses (e.g., distinct per-provider redirect URIs and transaction binding).

Never pull the token endpoint from an unverified `provider` query parameter in the callback. For OIDC, verify ID token `iss` and `aud` per profile after token exchange.

### 9.3. OIDC `nonce`

`nonce` binds an ID token to an authentication request in applicable OIDC flows and helps prevent ID token replay. It **does not replace PKCE**: having a valid ID token does not prove the prior authorization code was exchanged for the right transaction if AS/client skipped PKCE. Conversely, PKCE does not replace checking ID token issuer, audience, signature, expiry, and nonce.

### 9.4. Client injection and app impersonation

An attacker can initiate **their own authorization request** using a public `client_id` and a `code_verifier` they generated. PKCE protects the **attacker's** transaction; it does not prove their app is the genuine binary. The AS must still enforce exact redirect URIs, user interaction, consent, policies, and anti-abuse signals; app attestation, if used, is a **complementary layer**, not a replacement for PKCE and authorization.

## 10. PKCE and bearer/refresh token security are separate stages

An authorization code can be exchanged for a **JWT** or **opaque** access token. PKCE is agnostic to access token format and does not replace resource server token validation.

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "client_id": "invoice-spa",
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

This is an **illustrative JWT payload**. Invoice API must check signature/issuer, `aud`, timestamps, token type, `scope`, and per-invoice permissions. For opaque tokens, the RS may use trusted introspection per RFC 7662. Having the AS verify PKCE **never permits the RS to skip authorization checks**.

| Incident | Does PKCE solve it? | Required additions |
|---|---|---|
| Rogue app steals only the **authorization code** | **Can block code exchange** if verifier remains secret | Single-use code, redirect matching, TLS |
| Attacker steals **code + verifier** | **Insufficient** | Protect runtime, XSS/IPC/logs, issuer/client binding |
| Bearer access token stolen post-issuance | **No** | Short TTL, narrow audience/scope, sender-constraining, revocation/monitoring |
| Refresh token stolen | **No** | Rotation/reuse detection or sender-constraining per BCP; secure storage |
| Token with `aud=api-B` replayed at api-A | **No** | RS verifies audience and issuer |
| Token has scope yet accesses another tenant's object | **No** | Object-level authorization at RS |
| AS issues code to unregistered redirect URI | **No** | Exact redirect URI matching |
| XSS in SPA's origin | **No** | Output encoding, complementary CSP, minimize script privileges, BFF if appropriate |
| Code exchanged twice across AS replicas | **Not directly** | Atomic single-use authorization code |

**Sender-constrained access tokens** via DPoP or mTLS require key/certificate proof at **API call time**. They serve a different goal from PKCE, which verifies the transaction **before token issuance**. In high-security models, both layers can be combined.

## 11. Java 17: generating standard PKCE verifier and challenge

The snippet below uses `SecureRandom`, `MessageDigest`, and **unpadded** Base64URL to generate an S256 PKCE pair. No real secrets or tokens belong in examples.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class Pkce {
    private static final SecureRandom RNG = new SecureRandom();

    public record Pair(String verifier, String challenge) {}

    public static Pair create() {
        byte[] random = new byte[32]; // 256 bits of entropy
        RNG.nextBytes(random);

        String verifier = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random); // 43 valid characters
        String challenge = challengeS256(verifier);
        return new Pair(verifier, challenge);
    }

    public static String challengeS256(String verifier) {
        if (verifier == null || !verifier.matches(
                "[A-Za-z0-9._~-]{43,128}")) {
            throw new IllegalArgumentException("Invalid PKCE verifier");
        }
        try {
            byte[] ascii = verifier.getBytes(StandardCharsets.US_ASCII);
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(ascii);
            return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    private Pkce() {}
}
~~~

Usage:

~~~java
Pkce.Pair pair = Pkce.create();
// Authorization request:
//   code_challenge = pair.challenge()
//   code_challenge_method = S256
// Token request (after callback state verified):
//   code_verifier = pair.verifier()
~~~

**Example security notes:** `verifier` is a transaction credential; never log it to console, emit to telemetry, or persist it after the flow ends. Java `String` instances stay in RAM until GC; if your threat model requires minimizing memory inspection exposure, use an SDK/runtime with stronger secret handling and restrict dumps/diagnostics.

### Verifying with the RFC test vector

~~~java
String verifier =
    "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
String expected =
    "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";

if (!expected.equals(Pkce.challengeS256(verifier))) {
    throw new AssertionError("PKCE S256 implementation mismatch");
}
~~~

The test vector is **public** data solely for verifying the algorithm. Never use it as a runtime verifier. In production, clients should rely on a trusted OAuth/OIDC library to handle transactions, redirects, state, token exchange, and storage; this helper only illustrates **deriving the challenge**.

## 12. AS pseudocode: binding challenge to code, preventing downgrade

~~~text
onAuthorize(request):
    client = registry.find(request.client_id)
    if not client or grant not allowed:
        reject safely (do not redirect to untrusted URI)

    redirect = validateExactRegisteredRedirect(client, request.redirect_uri)
    if redirect invalid:
        reject safely

    if client is public and PKCE S256 is required:
        if missing challenge or method != "S256":
            reject safely

    validate challenge syntax, scope, resource and other parameters
    authenticate user; apply consent and policy

    code = issueShortLivedSingleUseCode(
        clientId=client.id,
        redirectUri=redirect,
        pkceChallenge=request.code_challenge,
        pkceMethod=request.code_challenge_method,
        grantedScopes=approvedScopes,
        subject=authenticatedUser
    )
    redirect browser with code and state

onToken(request):
    authenticate confidential client or apply public client binding
    record = lookupAuthorizationCode(request.code)
    if record absent, expired, used, or bound to other client:
        return invalid_grant
    if request.redirect_uri does not match record.redirectUri:
        return invalid_grant
    if record.pkceMethod == S256:
        if missing verifier or S256(verifier) != record.pkceChallenge:
            return invalid_grant
    else if policy requires PKCE S256:
        return invalid_grant

    atomically consume code once within a safe transaction
    issue tokens restricted to approved grant and current policy
~~~

This pseudocode expresses **invariants**, not production AS code. Ensure there is no path like "code lacks PKCE yet token request has a verifier, so allow it" and never check a challenge supplied by the caller at the token endpoint. If multiple methods are supported, the AS applies the **method stored with the code**, never a new method proposed in the token request.

### Challenge comparisons must be safe

The AS should compute S256(verifier) and compare against the stored challenge using a suitable comparison from a trusted library; avoid rolling custom encoding logic prone to bugs, timing/error leaks, or partial matches. More importantly, the challenge must not be controlled by the current token request, and authorization codes must be **atomically single-use**.

## 13. Protocol errors, retries, and client reactions

If the client sends a wrong verifier or an invalid/expired/used code, the token endpoint usually returns the OAuth **`invalid_grant`** error per RFC 6749:

~~~http
HTTP/1.1 400 Bad Request
Cache-Control: no-store
Pragma: no-cache
Content-Type: application/json

{"error":"invalid_grant"}
~~~

Errors to distinguish:

| Scenario | What should the client do? | What must it not do? |
|---|---|---|
| `invalid_grant` due to wrong code/verifier | End transaction, start a fresh authorization flow when appropriate | Repeatedly retry same code or drop PKCE |
| State/callback mismatch | Reject immediately, log minimal event | Exchange code first and check state afterward |
| Redirect URI rejected by AS | Verify registration and exact URI | Open wildcards or divert code to another URI |
| AS does not support `S256` under current config | Review AS/SDK/profile; use a BCP-compliant setup | Drop to `plain` "to make it work" without risk assessment |
| Token endpoint returns `429` | Honor `Retry-After`/backoff per policy, mind code TTL | Flood requests or assume infinite code reuse |
| Token response lost in transit | Handle indeterminate transaction; may initiate new flow | Assume code is unused and issue tokens multiple times |
| Wrong confidential client secret/credential | Fix client authentication config securely | Use public `client_id` in place of credentials |

PKCE does not allow an authorization code to be exchanged multiple times. In distributed systems, the **AS must consume codes atomically**, and clients must recognize that a timeout does not prove the token endpoint skipped processing the request.

### Never log verifiers or tokens when debugging

Metadata you may log:

~~~text
GOOD:
  event=oauth_pkce_exchange_failed
  client_registration=invoice-spa
  grant_type=authorization_code
  error=invalid_grant
  request_id=correlation-id
  step=token_exchange

NEVER:
  code=<raw-code>
  code_verifier=<raw-verifier>
  Authorization: Bearer <raw-access-token>
  refresh_token=<raw-refresh-token>
~~~

`code_challenge` is designed to be public, yet there is still no need to use it as a high-cardinality metric label. Correlation IDs must be securely generated and contain no secrets or unnecessary PII.

## 14. Common mistakes when protecting public clients

| Mistake | Why is it insecure? | Remediation |
|---|---|---|
| Embedding `client_secret` in SPA/mobile | Can be extracted; no longer a server-side secret | Public client + PKCE, or BFF holding credentials |
| Relying solely on `client_id` | Public ID anyone can copy | Registration, state/PKCE, code/client binding |
| Static verifier for all logins | One leak compromises multiple transactions | Fresh CSPRNG verifier per transaction |
| Using weak randomness or too short | Predictable verifier | 32-byte CSPRNG, 43-char Base64URL |
| Sending verifier in authorization URL | Observer on front channel gets both code and verifier | Send only challenge; send verifier only at token endpoint |
| Using `plain` for easier compatibility | Challenge can expose verifier | Enforce S256 per modern policy |
| AS allows public client to skip PKCE | Intercepted code can be exchanged for tokens | Require PKCE when issuing code, validate at token endpoint |
| AS fails to store challenge with code | Token endpoint lacks a trusted source to verify | Bind method/challenge in authorization grant |
| Token endpoint trusts caller-supplied challenge | Attacker with code can forge a new verifier/challenge pair | Use only the challenge bound to the code |
| AS skips binding code to `client_id` | Client A's code can be redeemed by B | Enforce code client binding and client auth as needed |
| Redirect URI uses wildcards/substrings | Code can land on attacker host/path | Exact registered redirect URI, controlled native loopback exception |
| Skipping `state`/issuer binding | Login CSRF/code injection/mix-up | State/transaction/issuer checks before code exchange |
| Using native embedded WebView for login | App can see credentials/login content, breaking trust boundary | External user-agent per RFC 8252 |
| Logging/tracking verifier/tokens | Tokens or PKCE proofs can be extracted | Redact, restrict storage/runtime exposure |
| Thinking PKCE stops bearer access token theft | PKCE protects only code exchange | TTL, scope/aud, DPoP/mTLS, XSS defense |
| Failing to handle authorization code races | Two AS replicas can issue two token sets | Atomic single-use, concurrency testing |

## 15. Test matrix: public client protection with PKCE

System assumptions:

~~~text
Issuer:        https://auth.example.test
Client:        invoice-spa (public)
Redirect URI:  https://app.example.test/oauth2/callback
Flow:          Authorization Code + PKCE S256
Resource:      invoice-api
Allowed scope: invoice:read
~~~

| Test case | Input/action | Expected outcome |
|---|---|---|
| **Valid flow** | State, code, verifier, redirect all valid | Access token issued with right scope/audience; single-use code |
| **Omitted `code_challenge`** | Public client requests code without PKCE | AS rejects per policy, issues no weak code |
| **Omitted `code_challenge_method`** | Policy requires explicit S256 | Rejected or handled per profile; no downgrade |
| **Using `plain`** | Client requests `plain` under S256-only policy | AS rejects |
| **Short 10-char verifier** | Token request sends non-RFC verifier | Rejected |
| **Valid-format 43-char wrong verifier** | Does not match challenge | `invalid_grant`, no token issued |
| **Matching verifier** | Same S256 transaction | Exchanged at most once successfully |
| **Intercepted code only** | Attacker uses code without verifier | No tokens issued to attacker |
| **Both code and verifier** | Simulates compromised client runtime | PKCE cannot stop alone; additional layers needed |
| **Reused old verifier** | Old transaction's V1 with code C2 | Mismatches C2's challenge |
| **Double code redemption** | Two AS replicas process concurrently | At most one request gets tokens |
| **Expired code** | Request after expiry | `invalid_grant` |
| **Another client's code** | App A's code exchanged by client B | AS rejects |
| **Different redirect URI** | Token request URI mismatches authorization step | AS rejects |
| **Attacker redirect** | Authorization request targets attacker.invalid | AS does not forward code to rogue URI |
| **Altered state** | Callback state outside browser session | Client rejects prior to code exchange |
| **State replay** | Callback for already-completed transaction | Client rejects |
| **Mix-up between AS A/B** | Callback issuer differs from expected AS | Client rejects or triggers proper mix-up defense |
| **Native custom-scheme collision** | Another app receives authorization code | Cannot exchange code without verifier |
| **Native dynamic loopback port** | Port varies, host/path valid | AS applies scoped RFC 8252 exception |
| **XSS in SPA** | Malicious script reads verifier/token | Test flags risk; PKCE must not be claimed to block XSS |
| **Wrong JWT audience** | `aud=profile-api` sent to Invoice API | Resource Server rejects |
| **Missing scope** | Token has `invoice:read` yet API needs `invoice:delete` | Resource Server rejects |
| **Cross-tenant** | Valid access token reads another tenant's invoice | Resource Server rejects per object-level authorization |
| **Leaked refresh token** | Attacker presents refresh token at AS | Rotation/reuse detection or sender-constraining per policy |
| **Token endpoint CORS** | SPA fetches token endpoint cross-origin | CORS allowlist when AS supports; PKCE still verified |
| **Logs/telemetry** | Inspect logs post-exchange | No plaintext code, verifier, or access/refresh tokens |

## 16. Case exercise: code intercepted on mobile app return

An Android app `invoice-mobile` registers as a public client with the AS. It uses redirect scheme `com.example.invoice:/oauth2redirect` and PKCE S256.

~~~text
Client starts authorization flow:
  client_id = invoice-mobile
  redirect_uri = com.example.invoice:/oauth2redirect
  state = S1
  verifier = V1 (kept in app)
  challenge = S256(V1) (sent to AS)

AS issues code C1 for this transaction.

A malicious app on the same device claims the scheme and receives C1.
~~~

**Q1. Can the attacker holding C1 exchange it for an access token?**

Normally **no**, provided the AS enforced PKCE S256, stored the challenge with C1, and the attacker lacks V1. Sending the code with any other verifier fails at the token endpoint.

**Q2. Why not embed a client secret in the APK instead of PKCE?**

Because the APK can be decompiled to extract the shared secret. Once extracted, that secret no longer proves a specific app instance. PKCE creates a **short-lived per-transaction secret** without relying on a shared client secret.

**Q3. What if the malicious app reads both C1 and V1?**

PKCE is insufficient because the attacker holds both prerequisites for code exchange. Protect IPC/runtime, apply appropriate app integrity controls, minimize verifier exposure, protect redirects, and enforce defense-in-depth; if tokens were issued, handle revocation/binding.

**Q4. What if the AS sends the authorization code to a different redirect URI without checking registration?**

PKCE may still block some interception cases, yet the **AS violated the redirect URI boundary**. The AS must verify registered URIs and reject unknown ones. Never use PKCE to excuse open redirects.

**Q5. If an attacker steals the bearer access token after code exchange, does V1 help the RS reject it?**

No. The RS does not use verifier V1 to validate bearer API requests. The RS must verify token issuer/audience/expiry/scope/owner, optionally adding sender-constrained tokens and revocation per policy.

**Q6. With two requests carrying C1 and valid V1, can the AS issue two token sets?**

No. Authorization codes must be short-lived and **single-use**, with atomic consumption across AS instances. PKCE does not replace code replay protection.

**Q7. What if the app switches to a loopback redirect with a port that changes on every launch?**

The AS may accept dynamic ports under the RFC 8252 exception for native loopback while still enforcing scheme, literal loopback host, and path per registration, alongside requiring PKCE. This exception never extends to uncontrolled web callbacks.

## 17. Checklist for implementing PKCE for public clients

1. **Correctly classify public clients:** SPAs/native apps must never treat embedded client secrets as confidential credentials?
2. **Choose Authorization Code Flow:** avoid implicit flow to bypass code exchange or PKCE?
3. **Mandate PKCE S256 at the AS:** challenge/method required at code issuance and bound to the record?
4. **CSPRNG for verifier:** every transaction has a fresh 43–128 char valid, high-entropy verifier, never reused?
5. **Compute challenge properly:** unpadded `BASE64URL(SHA256(ASCII(verifier)))`, no hex digests or standard Base64?
6. **Keep verifier out of front channel:** never put it in `/authorize`, callback URLs, `state`, logs, or telemetry?
7. **Exact-match redirect URI:** per client registration; native loopback exception strictly limited to profile-allowed ports?
8. **State/issuer/transaction binding:** callback matched to right session, client, expected AS, with replay prevention?
9. **Thorough token endpoint checks:** code matches client/redirect, unused/unexpired; verifier matches stored challenge/method?
10. **Confidential auth never skipped:** for clients with secrets/keys, AS still authenticates properly, with PKCE as an extra layer?
11. **Native uses external browser:** private-use schemes/app-claimed HTTPS/loopback configured safely, avoiding arbitrary embedded WebViews?
12. **SPA handles XSS/CORS/storage:** browser CORS on token endpoint if needed, JS avoids excessive secret retention, and BFF planned for high risk?
13. **Post-issuance access token security:** JWT/opaque verified by RS for issuer, audience, scope, expiry, tenant/owner rights, and revocation per policy?
14. **Refresh token security:** rotation/reuse detection or sender-constraining where applicable; never assume PKCE protects refresh tokens?
15. **Anti-race/abuse intact:** atomic single-use codes, issuance rate limits, logging metadata instead of raw codes/verifiers/tokens?
16. **Test negative paths:** missing PKCE, `plain` downgrade, wrong verifier, code replay, wrong redirect, wrong state, mix-up, native interception, XSS, and token theft?

**Remember:** **a public client cannot rely on a shared client secret to prove authenticity**, so PKCE S256 creates a proof **unique to each Authorization Code transaction**: the client publishes `code_challenge` and retains `code_verifier`, while the AS issues tokens only if the verifier matches the challenge stored with the code. This defends against **authorization code interception**, not an excuse to drop `state`, redirect URI matching, client/grant validation, or single-use codes. Once tokens are issued, **Bearer/JWT/opaque token security, refresh token protection, and Resource Server authorization** must still be designed independently.

### Standards and references

- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** `code_verifier` format, `S256`, test vector, and token endpoint checks.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** public/confidential clients, Authorization Code Flow, client identifiers, and token endpoint.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** PKCE in modern flows, redirect validation, code injection, token theft, and refresh token protection.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agent, app-claimed HTTPS, private-use schemes, and loopback redirects.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** `iss` parameter mitigating AS mix-up.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constraining distinct from PKCE.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-based client authentication/token binding.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** issuer, audience, client, and scope of JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque access token status and context at RS.
- **OpenID Connect Core 1.0:** ID tokens, issuer, audience, and nonce in OIDC.
- **OWASP OAuth 2.0 Cheat Sheet:** guidance on design, PKCE, state, redirect URIs, and token handling.
