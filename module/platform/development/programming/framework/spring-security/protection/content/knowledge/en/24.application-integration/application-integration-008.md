# Distinguishing CSRF Tokens from state, nonce, and PKCE in OAuth/OIDC

## Learning Objectives

This lesson belongs to the **Application Integration** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. After completing it, learners can:

- Accurately describe **four easily confused values**: the Spring Security CSRF token, OAuth 2.0 `state`, OIDC `nonce`, and PKCE `code_verifier`/`code_challenge`.
- Identify the **generator**, **storage location**, **transmission path**, **verifier**, **consumption timing**, and **primary threats mitigated** for each value.
- Analyze login CSRF, authorization response injection, authorization code interception, code substitution, ID token replay, and browser-session request forgery; explain why those attacks are distinct.
- Trace an **Authorization Code + OIDC + PKCE** flow from the IdP redirect to the callback, token exchange, ID token checks, and application session establishment.
- Explain how **`SameSite=Lax/Strict/None`**, top-level GET callbacks, cross-site `form_post` POSTs, browser cookies, and Spring Security's authorization request repositories interact.
- Configure and test **`oauth2Login` + authorization request repositories** separately from **`csrf` + `CsrfTokenRepository`** in both **Servlet/Spring MVC** and **Reactive/WebFlux**.
- Identify when the OAuth Security Best Current Practice allows **properly bound PKCE** to serve as authorization-flow CSRF protection, without falsely concluding PKCE always replaces `state` or form CSRF tokens.
- Distinguish all of the above from **authorization codes, ID tokens, access tokens, refresh tokens, session IDs**, and API permissions.
- Write a test matrix covering **valid, invalid, expired, cross-session, and replayed** cases, separating Spring test helpers from test IdP and real browser checks.
- Diagnose `invalid_state_parameter`, `authorization_request_not_found`, `invalid_nonce`, `invalid_grant`, `403 CSRF`, `SameSite`, redirect URI, and proxy issues without disabling security layers.

## 1. The Problem: Four "Token" Values Across Three Different Boundaries

Suppose a Spring application at `https://app.example.com` uses OpenID Connect to authenticate via `https://login.identity.example`. After signing in, the user uses the web app to update a shipping address. An SPA or worker may also call separate APIs.

Within one session, several values can coexist:

~~~text
state          = value sent by the RP in the authorization redirect,
                 returned in the authorization response
nonce          = OIDC authentication request value,
                 matched against a claim inside the ID token
code_verifier  = PKCE secret kept by the client,
                 sent when exchanging the authorization code for tokens
_csrf          = anti-forgery token for business POST requests
JSESSIONID     = browser session identifier cookie at the RP
~~~

**These values are not equivalent, do not travel on the same requests, and do not share the same lifecycle.**

A user can:

1. Complete a completely valid login with proper `state`, `nonce`, and PKCE.
2. Receive a **session cookie** from the RP.
3. Visit another website that causes the browser to automatically dispatch a state-changing POST carrying that session cookie.
4. If the RP disabled CSRF on business POSTs, the mutation can execute even though the earlier OAuth/OIDC handshake was rock-solid.

Conversely, if `_csrf` works perfectly on every RP form yet the **OAuth callback skips `state`/`nonce`/PKCE**, an attacker can inject a forged login response or abuse an authorization code from another flow. **Correct tokens on one boundary do not protect another boundary.**

### 1.1. Three Boundaries to Remember

~~~mermaid
flowchart LR
    subgraph L1["Boundary A: Browser ↔ RP, post-login"]
      B[Browser session cookie] --> R[Spring web POST]
      T[Issued CSRF token] --> R
    end
    subgraph L2["Boundary B: RP ↔ IdP via redirects"]
      S[OAuth state] --> C[Authorization callback]
      N[OIDC nonce] --> I[ID token verification]
    end
    subgraph L3["Boundary C: Client ↔ Token Endpoint"]
      P[PKCE code verifier] --> X[Authorization code exchange]
    end
~~~

- **A:** "Was this POST intentionally submitted by an authorized RP page within this browser session?"
- **B:** "Do this authorization response and ID token belong to the **login flow** initiated by the RP for the right IdP/client/user context?"
- **C:** "Does the caller exchanging the **authorization code** hold the verifier for the exact authorization request that created the challenge?"

These questions relate to one another, yet **cannot be answered by a single generic `token` variable**.

### 1.2. Examples of Dangerous Misconceptions

| Misconception | Why it is wrong | Accurate understanding |
|---|---|---|
| "OIDC login already has `state`, so CSRF tokens aren't needed." | `state` only binds the authorization response to the login request. | Post-login cookie-authenticated POSTs still need anti-CSRF. |
| "We have Spring `_csrf`, so the OAuth callback doesn't need `state`." | Form CSRF tokens do not validate `code`/`state` on GET callbacks. | Callbacks require correlation and protocol checks. |
| "`nonce` is just another CSRF token." | `nonce` sits inside the OIDC ID token per flow to curb ID token replay/substitution. | Never put `nonce` into business form POSTs as `_csrf`. |
| "PKCE is a CSRF token in the URL." | PKCE binds **code ↔ verifier** and sends the verifier to the token endpoint. | Never use the verifier in hidden form fields or callback queries. |
| "A validly signed JWT ID token means the OAuth response belongs to this session." | Signatures alone do not prove the response matches the active request. | Verify issuer, audience, timestamps, `nonce`, and callback correlation. |
| "`SameSite=Strict` replaces all tokens." | Cookie policies only govern automatic browser cookie attachment by context. | CSRF and OAuth/OIDC protocol checks remain required. |
| "CORS blocks IdP redirects, so open `*`." | Redirect navigations do not require browser CORS. | Check callback URIs, cookies, and protocol validation. |
| "PKCE always replaces `state` for every client." | Under BCP, that holds only under strict PKCE enforcement and request-binding conditions. | Choose per spec/client/issuer while preserving other checks. |

## 2. Complete Comparison Table: Who Generates, Holds, and Checks?

| Mechanism | Where generated? | Storage / transport path | Verified by | Primary attack blocked | Typical lifetime |
|---|---|---|---|---|---|
| **Spring CSRF token** | RP / Spring Security, via `CsrfTokenRepository` | Expected token in repository/session/cookie per policy; submitted token in field/header of unsafe requests | `CsrfFilter`/`CsrfWebFilter` at RP | Cross-site request forgery when browsers automatically send session cookies | Per repository/session/token lifecycle; may rotate |
| **OAuth `state`** | OAuth client / RP | Stored with bound expected authorization request; travels through authorize redirect and callback | OAuth client / RP on callback | Login CSRF, response injection, flow mix-ups | Single **authorization transaction**, high entropy, one-time |
| **OIDC `nonce`** | OIDC client / RP | Sent in OIDC auth request; ID token carries `nonce` claim; client stores expected nonce | OIDC client / RP when validating ID token | Binds ID token to authentication request; curbs replay/token substitution | Single authentication request / ID token validation |
| **PKCE `code_verifier`** | OAuth client | Kept secret on client; sent to **token endpoint**, never to authorize endpoint | Authorization Server at token endpoint | Code interception/substitution; can help resist authorization CSRF under BCP rules | Single code flow; single-use |
| **PKCE `code_challenge`** | Derived by client from verifier | Sent in authorization request; AS binds to code | Authorization Server on code exchange | Same PKCE binding; not a user-identifying secret | Same authorization code transaction |

### 2.1. Do Not Equate "Random Value" with "Secret"

- `state` must be **unpredictable** and **bound to the originating client/browser**, yet it travels openly in authorize/callback URLs—do not treat `state` as a client secret.
- `nonce` is sent to the IdP and visible in the request; the expected value must stay bound to the right login transaction.
- `code_verifier` must stay confidential on the client until token exchange. `code_challenge` is its public derivative, typically using `S256`.
- CSRF tokens appear in HTML forms or authorized JS headers. They are not passwords or access tokens; their anti-forgery strength stems from cross-site attackers **being unable to read the context-bound token**.
- Session IDs are credentials; **never reuse the raw session ID as a CSRF token** or OAuth `state`.

### 2.2. Which Request Actually Carries Which Value?

| Stage | HTTP request | Relevant data |
|---|---|---|
| Start login | Browser → RP: `GET /oauth2/authorization/corporate` | RP creates authorization request and expected `state`; OIDC `nonce`/PKCE if configured |
| Go to IdP | Browser → IdP: top-level GET authorize | `client_id`, `redirect_uri`, `state`, `scope=openid`, `nonce`, `code_challenge` |
| Callback | Browser → RP: `GET /login/oauth2/code/corporate?code=...&state=...` | `code` + `state` + RP cookie if browser policy allows |
| Exchange code | RP backend → IdP token endpoint | `grant_type=authorization_code`, `code`, `redirect_uri`, `code_verifier`, client auth if needed |
| Token response | IdP → RP backend | ID token + access token (plus refresh token if issued) |
| ID token check | RP | `nonce` claim checked against expected, plus signature/issuer/audience/expiry/etc. |
| RP serves post-login page | RP → Browser | Session cookie, HTML potentially embedding a CSRF token/form |
| Data mutation | Browser → RP: POST/PUT/PATCH/DELETE | Session cookie + submitted `_csrf`/`X-CSRF-TOKEN` |
| M2M API | Worker → Resource Server | `Authorization: Bearer` access token—not `state`/`nonce`/`_csrf` |

## 3. Scenario A — CSRF on Post-Login Business POSTs

### 3.1. The Attack Relies on Ambient Credentials

Alice is logged into the RP. Her browser holds:

~~~http
Set-Cookie: JSESSIONID=opaque-session; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

An external site tricks the browser into sending:

~~~http
POST /account/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=alice-session
Content-Type: application/x-www-form-urlencoded

email=attacker-controlled@example.invalid
~~~

Depending on `SameSite` and cross-site/cross-origin context, the browser may or may not attach the cookie; **`SameSite=Lax` reduces many vectors without eliminating CSRF** (e.g., same-site cross-origin subdomains or policy/method/path shifts).

If the server authenticates via cookies and processes unsafe POSTs **without checking a token**, an attacker can mutate data under Alice's identity whenever the browser attaches the ambient credential.

### 3.2. CSRF Tokens Are Verified at the RP

The browser loads a legitimate form from the RP:

~~~html
<form method="post" action="/account/email">
  <label>Email <input name="email" type="email"></label>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save Changes</button>
</form>
~~~

On POST, `CsrfFilter` or `CsrfWebFilter` compares the submitted token against the expected token via its repository/handler. Requests missing or altering the token are rejected (typically `403`) before the controller mutates anything.

**Remember:** `_csrf` is issued for the application/session/browser request. It does not come from the authorization code, does not need to be minted by the IdP, and is not an ID token claim.

### 3.3. OAuth `state` Does Not Protect This POST

The `state` from the earlier OAuth login was already consumed at callback and is never submitted in the email-change form. Even if an old `state` were persisted, it is not bound to this new POST and does not replace Spring's CSRF repository.

On cookie-using Browser/BFF endpoints, **keep CSRF enabled after OIDC login**. If a Resource Server API genuinely accepts only client-attached Bearer headers, evaluate CSRF under that separate credential contract rather than jumping to conclusions because the API uses JSON or JWTs.

## 4. Scenario B — Login CSRF and Authorization Response Injection

### 4.1. How Does This Differ from "State-Changing Business POSTs"?

An attacker tries to force a victim's browser to sign into the RP **under the attacker's account** or inject an **authorization code/response from a different login transaction** into the victim's browser. When the victim continues working, sensitive data may be saved into the wrong account, or the attacker may exploit session mix-up/identity confusion.

~~~mermaid
sequenceDiagram
    actor A as Attacker
    participant IA as IdP
    actor V as Victim Browser
    participant RP as Spring Relying Party

    A->>IA: Generate authorization response for flow A
    IA-->>A: code_A, state_A per protocol
    A->>V: Trick victim into visiting callback with code_A/state_A
    V->>RP: GET callback + victim V's cookie
    RP->>RP: Look up V's expected authorization request
    alt State/correlation does not belong to V
        RP-->>V: Reject; establish no login session
    else RP skips correlation check
        RP->>IA: May exchange code from wrong flow
        RP-->>V: Login/account confusion risk
    end
~~~

An attacker does not need to read the victim's cookie to attempt injecting an authorization response. Therefore, callbacks must correlate strictly with a **request initiated by that exact client/browser**.

### 4.2. How Is `state` Generated and Stored?

When initiating login, the RP generates high-entropy `state` and saves the **expected authorization request** in the session or an equivalently bound repository:

~~~text
Browser A's session:
  expected state: a9...random
  registrationId: corporate
  expected redirect URI: https://app.example.com/login/oauth2/code/corporate

Browser B's session:
  expected state: b7...random
  registrationId: corporate

Callback arrives with state=a9... and session B cookie
  -> matching expected request not found
  -> fail closed; no login.
~~~

Checking `state` by **comparing it to another query parameter supplied in the same request** is pointless. Never treat the incoming `state` as a global lookup key to pull any user's expected request without verifying it belongs to the current browser.

### 4.3. Why Is `state` Still Effective Despite Appearing in URLs?

`state` is **not a static secret** like a client secret; it is an unpredictable value bound to an active request. Key protections include:

- Strong entropy / unpredictability.
- Binding to the exact browser session, `ClientRegistration`, issuer, and redirect URI.
- Short TTL and single-use / replay prevention.
- Never reusing `state` across multiple login flows.
- Never letting attackers control the repository or overwrite expected requests.
- Avoiding logging raw `state`/`code` alongside cookies to prevent unnecessary correlation leaks.

### 4.4. `state` Does Not Validate the ID Token

A matching callback `state` proves the response belongs to the expected authorization request—it **does not prove** the ID token carries a valid signature, issuer, audience, or `nonce`. Every downstream protocol check must still run.

## 5. Scenario C — OIDC ID Token Replay/Substitution and `nonce`

### 5.1. ID Tokens Have a Different Purpose from Authorization Responses

An OIDC ID token is a JWT carrying claims about the authentication event and subject. The RP must validate the full ID token contract (varying by flow/claims):

~~~json
{
  "iss": "https://login.identity.example",
  "sub": "user-42",
  "aud": "spring-web-client",
  "exp": 1810000000,
  "iat": 1809999400,
  "nonce": "EXPECTED_NONCE_FROM_REQUEST"
}
~~~

Timestamps and issuer here are illustrative fixtures, **not a real signed ID token**. The RP must never trust raw Base64-decoded JSON without verifying JWS signatures, issuer, audience, and timestamps.

### 5.2. `nonce` Binds the Token to the OIDC Authentication Request

During login, the client generates a `nonce`, includes it in the authorization request, and stores the expected `nonce` in the correlation context. If the ID token contains a `nonce` mismatching the expected value, the RP must reject login per OIDC policy.

~~~text
Browser session S initiates login:
  expected nonce = N1

IdP issues ID token:
  nonce = N2

N1 != N2
  -> do not create authenticated session,
     even if the token has a valid signature and right issuer.
~~~

`nonce` mitigates token replay and substitution across authentication requests. **`nonce` does not prove the client is authorized to exchange the authorization code** (that is PKCE/client auth's role), nor does it protect post-login business POSTs.

### 5.3. When Is `nonce` Mandatory?

OIDC Core requires `nonce` in flows such as implicit/hybrid; in the Authorization Code flow, `nonce` is conditionally recommended/profile-governed, and **whenever the client sends `nonce`, it must validate the matching token claim**. Never assume every OAuth2 Authorization Code request has `nonce`: without `openid`, the flow may not even be OIDC.

In Spring Security, inspect your client registration, flow, and version to verify OIDC `nonce` generation, transmission, and validation in practice. Never replace the ID token validator with a decoder that only checks JWT signatures.

### 5.4. Issuer+Subject and Account Linking

Two IdPs can both issue `sub="42"` for two unrelated people. `nonce` alone does not prevent **account misbinding** if the app maps users solely by `sub`.

In multi-provider federation, key identities on **`iss + sub`** paired with an explicit, controlled account-linking workflow. Never map admin roles directly from email addresses or unverified claims outside your IdP contract.

## 6. Scenario D — Authorization Code Interception and PKCE

### 6.1. What Does PKCE Stop?

In the Authorization Code flow, the IdP returns the **authorization code** via a browser redirect. Especially on public/native clients, codes can leak through redirect handlers, custom URI scheme hijacking, logs, or hostile environments.

If an attacker intercepts the authorization code, PKCE requires the caller exchanging it at the token endpoint to prove knowledge of the **`code_verifier` bound to the original authorization request**. An attacker holding only the code without the matching verifier cannot exchange it for tokens, provided the Authorization Server properly enforces PKCE.

~~~mermaid
sequenceDiagram
    participant C as OAuth Client/RP
    participant B as Browser
    participant AS as Authorization Server
    participant A as Attacker

    C->>C: Generate code_verifier V, code_challenge C = S256(V)
    C->>B: Redirect authorize with state S and challenge C
    B->>AS: GET /authorize?...code_challenge=C
    AS->>AS: Bind challenge C to authorization code K
    AS-->>B: 302 callback?code=K&state=S
    B->>C: GET callback with K, S
    A-->>A: Learns code K via a leaked channel
    A->>AS: POST token: code=K, verifier=V_attacker
    AS-->>A: invalid_grant or PKCE failure
    C->>AS: POST token: code=K, verifier=V
    AS->>AS: S256(V) matches C; check code/client/redirect
    AS-->>C: Access token / ID token per flow
~~~

This diagram illustrates an **intercepted-code-only attack**, assuming the attacker does not also control the client session or steal `V`. If a client leaks **both the authorization code and the verifier**, PKCE alone cannot stop exchange; additional storage, transport, and boundary defenses are required.

### 6.2. The Two PKCE Values Are Not Interchangeable

Standard derivation formula:

\[
\operatorname{code\_challenge}
= \operatorname{BASE64URL\_NO\_PAD}(
  \operatorname{SHA256}(
    \operatorname{ASCII}(\operatorname{code\_verifier})
  )
)
\]

In the authorization request:

~~~http
GET /authorize?response_type=code&client_id=web-rp&redirect_uri=https%3A%2F%2Fapp.example.com%2Flogin%2Foauth2%2Fcode%2Fcorporate&state=S&code_challenge=CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: login.identity.example
~~~

In the token request:

~~~http
POST /token HTTP/1.1
Host: login.identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=K&redirect_uri=https%3A%2F%2Fapp.example.com%2Flogin%2Foauth2%2Fcode%2Fcorporate&code_verifier=ORIGINAL_VERIFIER
~~~

- `code_challenge` is not secret and travels to the authorization endpoint.
- `code_verifier` is **never sent to the authorization endpoint**; the client retains it until the token endpoint call.
- Prefer `S256` over `plain` whenever supported; modern security profiles require `S256`.
- The Authorization Server must validate code, client, `redirect_uri`, and verifier—never accepting a missing verifier when a challenge was registered.
- Authorization codes must remain **single-use and short-lived**; PKCE does not turn codes into reusable tokens.

### 6.3. Generating High-Entropy Verifiers

Java **algorithm illustration** (unnecessary to hand-roll when Spring OAuth2 Client handles PKCE):

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

final class PkceUtility {

    private static final SecureRandom RANDOM = new SecureRandom();

    static String newVerifier() {
        byte[] random = new byte[32]; // 256-bit entropy
        RANDOM.nextBytes(random);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random);
    }

    static String s256Challenge(String verifier) throws Exception {
        byte[] bytes = verifier.getBytes(StandardCharsets.US_ASCII);
        byte[] digest =
            MessageDigest.getInstance("SHA-256").digest(bytes);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
    }
}
~~~

`newVerifier()` produces a 43-character Base64URL string from 32 random bytes, within RFC 7636 length bounds. Never use timestamps, usernames, session IDs, or predictable strings. Notice this helper **does not manage storage or lifetime**; the client must bind each verifier to its exact authorization transaction.

### 6.4. Why Client Code Should Not Hand-Roll Protocol Parameters

Custom implementations routinely fail by:

- Creating a verifier/challenge without storing the verifier per flow;
- Putting the verifier into redirect URLs or logs;
- Reusing one static verifier across logins;
- Assuming the IdP enforces PKCE without verifying it;
- Accepting authorization codes unbound to client/`redirect_uri`;
- Writing custom callback handlers that drop `state` or OIDC checks;
- Multi-tab race conditions pairing flow A's code with flow B's verifier.

Prefer **Spring Security OAuth2 Client** or vetted OIDC SDKs. Customize only for concrete needs, backed by negative tests against your Authorization Server.

## 7. Key Nuance: PKCE Can Satisfy OAuth `state` Under Strict Conditions, Never All CSRF

### 7.1. Avoid Two Extreme Claims

Both statements below are inaccurate:

- "PKCE **never** protects against CSRF." False, because PKCE binds an authorization response/code to the current flow's verifier, and **OAuth 2.0 Security Best Current Practice (RFC 9700)** recognizes PKCE as authorization-flow CSRF protection when the client **ensures** the Authorization Server supports and strictly enforces PKCE.
- "Once PKCE is enabled, you **never** need `state` or `_csrf`." False, because that substitution is **conditional**, `state` also serves correlation/navigation purposes, and Spring CSRF tokens protect **post-login business POSTs**—a completely different attack surface.

### 7.2. When Does PKCE Contribute to Authorization CSRF Defense?

PKCE can stop a client from exchanging a code minted in an **attacker's** flow, because that code binds to the attacker's challenge while the RP/client holds its own flow's verifier. That defense holds only if:

1. The client generates a **fresh random verifier per authorization transaction**.
2. The verifier is stored bound to the **exact active user agent/session and authorization request**.
3. The Authorization Server **guarantees PKCE support and enforcement**, never silently downgrading when challenge/verifier are omitted.
4. Token exchange always sends the **exact flow's verifier**.
5. The client never allows callbacks to inject an attacker-supplied verifier or read another session's verifier.
6. Redirect URIs, issuer/provider bindings, token validation, and replay defenses remain intact.

Whenever a client cannot guarantee every condition—or integrates multiple Authorization Servers with differing profiles—**session/browser-bound `state` remains the simplest, easiest-to-audit defense**.

### 7.3. `state` Can Also Serve Non-CSRF Correlation

Clients can use `state` as a lookup key to the original authorization request (provider, `redirect_uri`, timestamp, intended local return path) without embedding sensitive business data inside `state` itself.

When tracking a return path:

~~~text
state = random correlation value S
server-side store:
  S -> {
    original authorized client registration,
    expected callback,
    local post-login path "/dashboard"
  }
~~~

Never embed `https://attacker.example` inside `state` and redirect blindly after login. Return paths must come from an allowlisted **local path** or managed destination.

### 7.4. PKCE Never Replaces Spring CSRF Tokens

Even in an OAuth flow where PKCE provides full authorization CSRF protection, once the RP sets `JSESSIONID`:

~~~http
POST /account/email
Cookie: JSESSIONID=SESSION_OF_ALICE
Content-Type: application/x-www-form-urlencoded

email=changed@example.invalid
~~~

carries no authorization code, never calls the token endpoint, and involves no PKCE challenge/verifier for the Authorization Server to check. Thus **PKCE cannot validate this POST**. The RP must enforce `CsrfFilter`/`CsrfWebFilter` (or an intentionally engineered equivalent if genuinely warranted).

### 7.5. Never Treat `state`, `nonce`, or `code_verifier` as Session Authentication

`state`, `nonce`, and `code_verifier` are **single-transaction artifacts**. They never grant API access or prove a user is authenticated across ongoing requests—only a valid `SecurityContext`/session or Bearer access token does. Never repurpose them as passwords, session cookies, or long-lived API keys.

## 8. Putting Together a Complete Authorization Transaction

Assume client/RP `spring-web-client` uses OIDC Authorization Code + PKCE with IdP `https://login.identity.example`.

### 8.1. Sequence Showing Every Value

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant B as Browser
    participant RP as Spring RP
    participant AS as OIDC Provider
    participant API as RP business controller

    U->>B: Select Corporate login
    B->>RP: GET /oauth2/authorization/corporate
    RP->>RP: state=S; nonce=N; verifier=V; challenge=SHA256(V)
    RP->>RP: Store expected authorization request for browser session
    RP-->>B: 302 /authorize?state=S&nonce=N&code_challenge=C
    B->>AS: Top-level GET /authorize
    AS->>AS: Login/MFA/consent and record challenge C
    AS-->>B: 302 RP callback?code=K&state=S
    B->>RP: GET callback with K, S, and session cookie if permitted
    RP->>RP: Load expected request, check state S
    RP->>AS: POST /token code=K&code_verifier=V + client auth
    AS->>AS: Verify code/client/redirect/PKCE
    AS-->>RP: ID token with nonce N, access token
    RP->>RP: Validate signature, iss, aud, exp, and nonce N
    RP->>RP: Authentication + session fixation protection
    RP-->>B: Redirect /account + session cookie
    B->>RP: GET /account with session
    RP-->>B: HTML form + Spring CSRF token T
    U->>B: Submit change
    B->>API: POST /account/email Cookie session + _csrf=T
    API->>API: CsrfFilter, authentication, and authorization
    API-->>B: Success/redirect per business logic
~~~

**Four values consumed at four distinct checkpoints:**

- `S (state)`: callback correlation.
- `N (nonce)`: ID token validation.
- `V (verifier)`: PKCE check at the token endpoint.
- `T (CSRF token)`: business POST at the RP after login.

### 8.2. How Are Attack Chains Blocked?

| Attacker action | Expected blocking layer | When is that layer insufficient? |
|---|---|---|
| Sends callback with `state` from another session | `state`/correlation repository | If RP drops binding or accepts arbitrary `state` |
| Substitutes an ID token with an old flow's `nonce` | OIDC `nonce` and ID token validator | If `nonce` isn't sent/checked or custom decoder skips checks |
| Steals code without verifier | PKCE at AS token endpoint | If verifier also leaked or AS skips PKCE check |
| Uses API X's access token to log into RP Y | Audience / token-type checks | If RP mistakes access tokens for ID tokens |
| Tricks logged-in browser into POSTing email change | Spring CSRF filter + authz | If endpoint skips CSRF or treats session auth as sufficient |
| Uses validly signed JWT from another issuer | Issuer binding and allowlisted registrations | If RP trusts attacker-supplied keys or issuers |
| Sends cross-site POST callback when `Lax` cookie omitted | Fail-closed correlation | If RP drops `state`/PKCE to "fix" errors |
| Sends GET to a side-effecting endpoint | HTTP method semantics + server design | If GET mutates state while CSRF skips GET by default |

### 8.3. Takeaway from the Flow

Login succeeds **only after every required protocol authentication step passes**—never merely because a callback carries `code` and a session cookie exists. Likewise, a business POST runs **only after session auth, CSRF validation, and business authorization all succeed**.

## 9. Lifecycle, Storage, and Single-Use Semantics of the Four Mechanisms

### 9.1. `state`/`nonce`/Verifier Belong to the Authorization Request

Reference storage model:

~~~text
authorization_transaction_id: random identifier
client_registration_id: corporate
browser_session_reference: SESSION-A
issuer: https://login.identity.example
redirect_uri: https://app.example.com/login/oauth2/code/corporate
expected_state: S
expected_nonce: N
code_verifier: V     # secret; server-side only for BFF/RP
created_at: ...
expires_at: ...
consumed: false
post_login_path: /dashboard
~~~

This is a conceptual schema, **not a fixed Spring Security class layout**. Actual Spring `OAuth2AuthorizationRequest` and repository implementations manage equivalent properties/attributes per version and configuration.

**Requirements:**

- Without an active transaction record, callbacks must never "auto-login."
- Never share `state` or `verifier` across users or clients.
- Enforce TTLs and eviction/cleanup.
- Enforce single-use consumption to block replay.
- Correlate exact issuer, registration, and redirect URI—not merely a matching `state` string.
- For multi-tab usage, explicitly decide whether the repository supports one or multiple concurrent pending requests and handle races safely.
- Never write raw verifiers, nonces, or codes to telemetry.

### 9.2. CSRF Tokens Follow the Session/Request Handler, Not OAuth Transactions

In Spring Servlet, expected CSRF tokens live in `HttpSessionCsrfTokenRepository` or `CookieCsrfTokenRepository` per architecture; request handlers may XOR-mask rendered tokens against BREACH in HTML. In WebFlux, `WebSession`-backed repositories and `CsrfWebFilter` perform equivalent roles.

A CSRF token's lifetime can span a session and clear or rotate upon login/logout. Neither assume **one token per request** nor assume **it never rotates**; verify behavior against your actual repository, handler, and framework version.

### 9.3. Session Fixation and Stale Tabs

After login succeeds, session fixation protection can rotate the session ID and refresh/clear CSRF tokens. Forms rendered in tabs opened prior to login will rightly receive `403` when submitted afterward.

**Never** copy the consumed OAuth `state` into `_csrf` to make old forms pass. Reload or re-bootstrap the token for the active session.

### 9.4. A Stateless Authorization Request Repository Still Needs Correlation

A public SPA client may keep `code_verifier`/`state` in browser-managed storage per its OAuth SDK; a BFF may use a signed/encrypted correlation cookie. Even without `HttpSession`, the client must still prove the authorization response corresponds to the **exact originating browser request**, issuer, and redirect, without tampering, leakage, or replay.

"Stateless" describes where state is stored—**never an excuse to skip `state`, `nonce`, or PKCE validation**.

## 10. Servlet Spring Security: Two Repositories, Two Filters, Two Goals

### 10.1. Dependencies and Assumptions

Scenario: Spring Boot Servlet/Spring MVC acting as an **OIDC Relying Party** with browser sessions:

~~~text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-oauth2-client
spring-boot-starter-thymeleaf       # if rendering HTML forms
spring-boot-starter-test           # test
spring-security-test               # test
~~~

Spring OAuth2 Client handles authorize redirects, request storage, callbacks, code exchange, and OIDC login. Spring's CSRF filter protects **unsafe browser requests**. Do not confuse OAuth2 Resource Server JWT validation with `oauth2Login()`; they serve different roles.

### 10.2. Baseline OIDC ClientRegistration

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          corporate:
            provider: corporate-idp
            client-id: ${CORPORATE_CLIENT_ID}
            client-secret: ${CORPORATE_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            scope:
              - openid
              - profile
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
        provider:
          corporate-idp:
            issuer-uri: https://login.identity.example/realms/corporate
~~~

- `openid` makes this an **OIDC** flow, not plain OAuth 2.0.
- `redirect-uri` is the public HTTPS callback registered with the IdP; `{baseUrl}` must resolve to the trusted external host/scheme.
- `client-secret` is for **confidential clients**; store in a secret manager/environment, never in source control.
- Public/native/SPA clients use different client auth and PKCE profiles; never put a confidential RP's client secret in JavaScript.
- `issuer-uri` must identify a trusted IdP; never accept arbitrary issuer discovery URLs from user requests.
- Spring Security/Authorization Servers may enable PKCE automatically depending on client type and version. **Inspect the actual HTTP redirect for `code_challenge`/`S256` rather than assuming.**

### 10.3. HttpSecurity Enabling Both OAuth2 Login and CSRF

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OidcAndCsrfServletSecurity {

    @Bean
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/login", "/assets/**", "/error").permitAll()
                .requestMatchers("/account/**").authenticated()
                .anyRequest().authenticated()
            )
            .oauth2Login(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

In this configuration:

- `GET /oauth2/authorization/corporate` goes through **`OAuth2AuthorizationRequestRedirectFilter`**: builds the authorization request, `state`, and OIDC/PKCE parameters per flow/config.
- `GET /login/oauth2/code/corporate?code=...&state=...` goes through **`OAuth2LoginAuthenticationFilter`**: retrieves the expected request and runs validation + code exchange.
- `POST /account/email` goes through **`CsrfFilter`**: requires a valid token from `CsrfTokenRepository` plus authentication and authorization.
- Although `GET` is a safe HTTP method in the default CSRF matcher, **that never means OAuth GET callbacks skip `state` validation**.
- Enabling `oauth2Login()` **does not imply** `csrf().disable()`.

### 10.4. Two Independent Repositories

| Task | Spring Servlet API | Governs |
|---|---|---|
| Store authorization request / expected `state` | `AuthorizationRequestRepository<OAuth2AuthorizationRequest>`, typically `HttpSessionOAuth2AuthorizationRequestRepository` | Correct login flow and callback |
| Store expected `_csrf` | `CsrfTokenRepository`, typically `HttpSessionCsrfTokenRepository` | Unsafe browser POSTs after/outside login |
| Store authenticated `SecurityContext` | `SecurityContextRepository` per session/security-context config | Authentication on subsequent HTTP requests |
| Validate OIDC ID token | OIDC login providers / ID token validators | Signature, issuer, audience, timestamps, `nonce` per flow |
| Verify PKCE on token exchange | Authorization Server | `code_verifier` matching the code's challenge |

**Even when both repositories use `HttpSession`, their data, lifecycles, and consuming filters remain completely separate.** Never apply `SessionCreationPolicy.STATELESS` blindly to a browser login chain; it breaks authorization request correlation and post-login persistence.

### 10.5. Customizing PKCE via AuthorizationRequestResolver When Needed

On Spring Security versions providing `OAuth2AuthorizationRequestCustomizers.withPkce()`, you can **explicitly enable PKCE** on authorize requests:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.DefaultOAuth2AuthorizationRequestResolver;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestCustomizers;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestRedirectFilter;

// Snippet inside a configuration method or @Bean factory:
DefaultOAuth2AuthorizationRequestResolver resolver =
    new DefaultOAuth2AuthorizationRequestResolver(
        registrations,
        OAuth2AuthorizationRequestRedirectFilter
            .DEFAULT_AUTHORIZATION_REQUEST_BASE_URI);

resolver.setAuthorizationRequestCustomizer(
    OAuth2AuthorizationRequestCustomizers.withPkce());
~~~

Wire the resolver into OAuth2 Login:

~~~java
.oauth2Login(oauth -> oauth
    .authorizationEndpoint(endpoint -> endpoint
        .authorizationRequestResolver(resolver)))
~~~

**Important conditions:** `registrations` must be the injected `ClientRegistrationRepository`, instantiated in the right context without clobbering other customizers. This is an **extension-point snippet**; verify exact method signatures and imports against your project's Spring Security version. The provider must enforce PKCE, and the client must preserve the **exact authorization request's verifier** for token exchange.

For public clients or defaults where PKCE is already active, avoid double-configuring or replacing resolvers unnecessarily. Test that authorize redirects emit `code_challenge`, token exchanges send `code_verifier`, and wrong verifiers fail.

### 10.6. Customizing the Authorization Request Repository Does Not Replace the CSRF Repo

~~~java
import org.springframework.security.oauth2.client.web.HttpSessionOAuth2AuthorizationRequestRepository;

HttpSessionOAuth2AuthorizationRequestRepository authRequestRepository =
    new HttpSessionOAuth2AuthorizationRequestRepository();

// DSL snippet:
.oauth2Login(login -> login
    .authorizationEndpoint(endpoint -> endpoint
        .authorizationRequestRepository(authRequestRepository)))
~~~

This is the **`state`/authorization transaction** repository, not a `CsrfTokenRepository`. Any custom repository must handle concurrency, single-use semantics, expiration, browser binding, and PKCE verifiers—never store `state` in a global `Map<String,Object>` accessible by any session.

**Key point:** Spring provides sensible default integration; customize the repository only for concrete multi-tab, cross-node, storage, or IdP response-mode requirements backed by dedicated tests.

## 11. Servlet: Form/SPA Tokens After OIDC Login

### 11.1. Thymeleaf Hidden CSRF Input

A controller requiring authentication on `/account/**` renders a form:

~~~html
<form action="/account/email" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save Changes</button>
</form>
~~~

`_csrf` is a request attribute supplied by Spring Security per stack/config. Some Thymeleaf/Spring setups auto-inject the hidden CSRF field when using `th:action`; **inspect the rendered HTML** to avoid duplicate fields.

Never inject `state`, `nonce`, or PKCE verifiers from the login transaction into forms. Those artifacts were already consumed and **must never be reused** for business POSTs.

### 11.2. Session-Based SPA Sending CSRF Header

For a same-origin browser SPA calling the RP:

~~~javascript
const response = await fetch("/account/email", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfFromApp
  },
  body: JSON.stringify({ email: "alice@example.invalid" })
});
~~~

`csrfFromApp` comes from HTML, a bootstrap endpoint, or a cookie repository per policy. Modern Spring Security Servlet can **defer token loading** and emit **XOR-masked tokens**; if an SPA reads raw tokens from a cookie, configure the request handler appropriately for raw vs. expected tokens. Never resolve mismatches by **disabling CSRF** or putting OAuth `state` into the header.

### 11.3. Different Tokens Visible in the Network Tab

After logging in, DevTools shows:

~~~text
GET  /oauth2/authorization/corporate
302  Location: IdP authorize?state=S&nonce=N&code_challenge=C

GET  /login/oauth2/code/corporate?code=K&state=S
302  Location: /account

GET  /account
200  HTML with hidden _csrf=T (or SPA bootstrap)

POST /account/email
Cookie: JSESSIONID=AUTHENTICATED_SESSION
X-CSRF-TOKEN: T
~~~

If a trace ever shows `code_verifier` attached to `POST /account/email`, that signals **protocol confusion**. Verifiers belong strictly to token endpoint code exchanges, never browser business requests on a server-side RP.

## 12. SameSite and Redirects: Lost State Never Justifies Dropping State

### 12.1. GET Callbacks Depend on Browser Cookies

When the RP uses `HttpSessionOAuth2AuthorizationRequestRepository`, expected `state` is resolved via the session cookie.

~~~mermaid
flowchart TD
    A[Browser calls RP and gets session cookie] --> B[RP creates state S and redirects to IdP]
    B --> C[IdP top-level redirect GET callback]
    C --> D{Did browser send RP cookie?}
    D -->|Yes| E[RP loads expected authorization request]
    D -->|No| F[Authorization request not found]
    E --> G{Does state S match?}
    G -->|Yes| H[Exchange code + validate OIDC]
    G -->|No| I[Reject state mismatch]
    F --> J[No login; fix cookie or repository]
~~~

At callback time:

- `SameSite=Lax` cookies are usually **sent** on cross-site top-level GETs when `Domain`, `Path`, and `Secure` match.
- `SameSite=Strict` cookies are usually **withheld** on cross-site navigations back to the RP.
- `SameSite=None; Secure` permits additional cross-site contexts while remaining bound by browser privacy/third-party cookie rules.
- If hostname, `Path`, or expiry is wrong, `Lax` won't help—the cookie won't reach the RP.
- Having a valid `code` and `state` **never lets the RP skip correlation when the cookie is missing**.

### 12.2. Form POST Callbacks Differ from GET

An IdP may support `response_mode=form_post`:

~~~http
POST /login/oauth2/code/corporate HTTP/1.1
Host: app.example.com
Origin: https://login.identity.example
Content-Type: application/x-www-form-urlencoded

code=K&state=S
~~~

On cross-site POSTs, `SameSite=Lax` RP cookies are **typically omitted**, preventing the session-backed repository from finding the expected `state`, verifier, and `nonce`.

To support `form_post` properly, you must ensure **all** of these simultaneously:

1. The OAuth2 Login callback handler supports POST/`form_post` parsing;
2. The cookie/correlation mechanism survives cross-site POSTs (e.g., `SameSite=None; Secure` or a redesigned correlation store);
3. The CSRF filter does not reject **only this valid protocol POST callback**, while keeping all business POSTs protected;
4. Full `state`, `nonce`, PKCE, issuer, audience, and code validation runs;
5. Multi-browser testing covers different vendors and third-party cookie policies.

Never assume `csrf.ignoringRequestMatchers("/login/oauth2/code/**")` alone adds `form_post` support to Spring. **Relax CSRF only after verifying the handler and protocol validators**, scoped tightly by method, path, and provider.

### 12.3. Browser Defaults and Lax Exceptions

Some browsers grant a brief POST compatibility grace period for **cookies that omit `SameSite`**, which cannot serve as a security contract for **explicit `SameSite=Lax`**. Always verify actual `Set-Cookie` and request `Cookie` headers rather than guessing from cookie lists.

### 12.4. CORS Cannot Fix Callback Failures

OAuth authorize redirects and callbacks are **browser navigations**, not JavaScript fetches reading responses from a cross-origin IdP. CORS does not govern whether RP session cookies travel on top-level GET/POST callbacks. Setting `Access-Control-Allow-Origin: *` never restores lost `state`; it only weakens security on APIs if misapplied.

## 13. Redirect URIs, Proxies, and Session Stores: Factors Outside Tokens

### 13.1. Keep the Public Callback URL Consistent

~~~text
Browser → RP:        https://app.example.com
Reverse proxy → app: http://spring-app:8080
Registered callback: https://app.example.com/login/oauth2/code/corporate
~~~

If the app computes `redirect_uri` as `http://spring-app:8080/...`, the IdP rejects it with mismatch or sends callbacks to a host lacking the cookie. Register the exact public URI; behind a trusted proxy, configure forwarded scheme/host handling and **strip spoofed forwarded headers from Internet clients**.

Example Spring Boot setting:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

This property **does not make forwarded headers trustworthy by itself**. Infrastructure must control which proxies set those headers, block direct backend access, and validate public hosts.

### 13.2. Session on Node A, Callback on Node B

If the authorization request lives only in node A's `HttpSession` and the callback reaches node B without shared state, **`state` lookup fails**.

Use Spring Session/a shared backing store, sticky sessions with failover awareness, or a reliable custom transaction repository. Keep TTLs long enough for MFA/consent, and never drop `state` validation to silence cluster issues.

### 13.3. Multiple Tabs / Multiple Pending Login Transactions

A user starts logging into provider A in tab 1 and provider B in tab 2; callbacks may arrive out of order.

Some default repositories store only one expected authorization request or overwrite prior ones; **verify behavior on your exact version** rather than assuming concurrent flows work. Any custom multi-request repository must index by `state` alongside browser binding, enforce replay protection, and isolate each transaction's verifier and `nonce`.

### 13.4. Never Use Open Redirects as Return Paths

After login, the RP may redirect the user to a chosen page, yet must never trust `next=https://attacker.example` or arbitrary schemes/protocol-relative URLs. Allowlist and canonicalize local paths, and never embed authorization codes, `state`, or ID tokens in return URLs.

## 14. Reactive/WebFlux: Same Boundaries, Different APIs from Servlet

### 14.1. Comparison Table

| Capability | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| CSRF repository | `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| Session-backed token repo | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Browser session | `HttpSession` | `WebSession` |
| OAuth auth request repo | `AuthorizationRequestRepository<OAuth2AuthorizationRequest>` | `ServerAuthorizationRequestRepository<OAuth2AuthorizationRequest>` |
| Session-backed auth repo | `HttpSessionOAuth2AuthorizationRequestRepository` | `WebSessionOAuth2ServerAuthorizationRequestRepository` |
| Client registration | `ClientRegistrationRepository` | `ReactiveClientRegistrationRepository` |
| OAuth2 login | `oauth2Login()` | `oauth2Login()` on reactive builder |
| Cookie resolver | Servlet container / Spring Session | `CookieWebSessionIdResolver` or Spring Session |
| Testing | `MockMvc` | `WebTestClient` |

Browsers do not care whether the backend runs blocking threads or Reactor: `SameSite`, redirects, CSRF, and OIDC `state`/`nonce`/PKCE follow the exact same threat model. Never confuse `ServerCsrfTokenRepository` with the `state`-storing repository.

### 14.2. Configuring Reactive OAuth2 Login with CSRF

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class OidcReactiveBoundarySecurity {

    @Bean
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**", "/error")
                    .permitAll()
                .pathMatchers("/account/**").authenticated()
                .anyExchange().authenticated()
            )
            .oauth2Login(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

OAuth2 Login binds its authorization request repository to the browser/`WebSession` as designed. After callback, the browser holds the `SESSION` cookie and `CsrfWebFilter` guards unsafe business requests. `NoOpServerSecurityContextRepository` belongs strictly on intentional bearer-only stateless chains—**never drop it onto a browser login chain**.

### 14.3. WebSession Cookies for Top-Level GET Callbacks

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));

        return resolver;
    }
}
~~~

This applies when your Spring Framework version supports `addCookieInitializer` and this resolver actually issues cookies. If Spring Session or a custom serializer manages cookies, configure attributes there and verify `Set-Cookie` on the public HTTPS host.

`Lax` suits most OIDC top-level GET callbacks yet usually withholds cookies on cross-site `form_post`. **Disabling CSRF application-wide never fixes a missing `state`/authorization request.**

### 14.4. OIDC Authorization Requests and CSRF Tokens Share WebSession Yet Have Separate Jobs

~~~text
WebSession bound to browser A:
  OAuth2 authorization request:
    expected state S
    expected OIDC nonce N (if flow sends it)
    PKCE verifier V (if flow uses PKCE)

  CSRF token repository:
    expected submitted token T

  Post-login SecurityContext:
    authenticated principal
~~~

These items illustrate a **conceptual model**, not exact `WebSession` attribute names. Any custom reactive repository must maintain `state`/issuer/registration/redirect/browser correlation, `nonce`/verifier integrity, TTLs, single-use/replay defense, and non-blocking execution.

### 14.5. Reactive Controller Rendering a Form CSRF Token

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveAccountFormController {

    @GetMapping("/account/email")
    Mono<Rendering> form(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf =
            exchange.getAttribute(CsrfToken.class.getName());

        return csrf.map(token ->
            Rendering.view("account/email")
                .modelAttribute("_csrf", token)
                .build());
    }
}
~~~

This assumes `CsrfWebFilter` populates the attribute on that route in your Spring version; test controller/view integration in practice. Never call `block()`, and never replace `_csrf` with OAuth `state`, `nonce`, or PKCE verifiers. Across login/logout rotations, stale forms/tokens may rightly be rejected.

### 14.6. Verify PKCE/nonce in Reactive via Protocol Tests

- Confirm authorize redirects emit `code_challenge` and `code_challenge_method=S256` when PKCE is required.
- Confirm the token endpoint validates the verifier and rejects mismatches.
- Confirm OIDC `nonce` is sent and verified per flow/profile.
- Confirm callbacks from another session or wrong `state` are rejected before creating an authenticated `WebSession`.
- Confirm custom reactive resolvers/repositories never drop correlation or run blocking I/O on the event loop.

Never copy Servlet's `DefaultOAuth2AuthorizationRequestResolver` verbatim into WebFlux; use the reactive equivalents for your Spring Security version.

## 15. Do Not Confuse Them with Codes, Tokens, and Cookies

### 15.1. Authorization Codes Are Short-Lived Exchange Artifacts

Issued by the Authorization Server and exchanged once at the token endpoint, a code is neither an access token nor a session ID. PKCE blocks attackers who intercept the code without knowing the verifier; `state` verifies the response belongs to the expected transaction; `nonce` validates the ID token.

### 15.2. ID Tokens Serve Only Their Intended Audience and OIDC Role

An ID token is an authentication assertion for the OIDC client requiring signature, issuer, audience, timestamp, and `nonce` checks where specified. Never reuse it as an access token against arbitrary Resource Servers. A valid `nonce` never compensates for a wrong issuer or audience.

### 15.3. Access Tokens Are Scoped API Credentials

Access tokens typically travel in `Authorization: Bearer` to Resource Servers. Enforce issuer, audience, scopes, expiry, client/user authorities, and resource ACLs. Genuinely bearer-only APIs with zero ambient browser credentials may qualify for cookie-CSRF exemption, yet token theft, XSS, and replay remain distinct risks.

### 15.4. Refresh Tokens and Session IDs Are Not CSRF Tokens

Refresh tokens obtain new access tokens; if a refresh API accepts an **ambient cookie**, evaluate CSRF for that leg. `JSESSIONID`/`SESSION` is the RP's ambient session credential; `HttpOnly` never stops browsers from sending it. Never put refresh tokens, session IDs, or access tokens into `_csrf` fields just to "reuse" a secret.

### 15.5. Once Login Finishes, OAuth `state` May Be Gone

`state`, `nonce`, and verifiers from the authorization transaction are normally consumed or cleared. Post-login business POSTs **carry none of them**—they carry the session cookie and the submitted CSRF token. That is why OAuth2 Login and Spring CSRF must be configured and tested independently.

## 16. Hybrid Systems: Browser OIDC + M2M Bearer

### 16.1. Two Servlet SecurityFilterChains

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain integrations(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/integrations/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST, "/integrations/jobs")
                .hasAuthority("SCOPE_jobs:write")
            .anyRequest().authenticated()
        )
        .sessionManagement(s -> s
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .formLogin(AbstractHttpConfigurer::disable)
        .httpBasic(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(oauth -> oauth
            .jwt(Customizer.withDefaults()))
        .csrf(AbstractHttpConfigurer::disable)
        .build();
}

@Bean
@Order(2)
SecurityFilterChain browser(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated()
        )
        .oauth2Login(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
~~~

This is an **alternative snippet** for dual-client applications—never place it alongside another configuration creating conflicting matchers or ordering. Spring selects **only the first matching chain**:

- `/login/oauth2/code/**` enters the browser OAuth2 Login chain using `state`/`nonce`/PKCE.
- `/account/**` uses browser sessions and CSRF.
- `/integrations/**` may exempt CSRF only if genuinely bearer-only with zero session-cookie/Basic/SSO-gateway fallbacks.
- M2M JWT access tokens still enforce signature, issuer, audience, expiry, scopes, and object-level authorization.

### 16.2. Two-Way Boundary Tests

~~~text
Logged-in browser:
  POST /integrations/jobs with Cookie: JSESSIONID=... only
  -> must NOT authenticate as a machine principal

M2M worker holding access token:
  POST /account/email with Authorization: Bearer ... only
  -> must NOT act as a browser OIDC authenticated user
~~~

If both a Cookie and a Bearer header appear together, define explicit credential precedence, audit custom filters/gateways, and test that fallbacks never escalate privileges.

### 16.3. Reactive Counterpart

Reactive apps can pair `@Order(1)` `SecurityWebFilterChain` + `ServerWebExchangeMatchers.pathMatchers("/integrations/**")` for the bearer-only Resource Server with a browser fallback running `oauth2Login` + `csrf`. Ensure no custom `WebFilter` turns browser cookies into M2M auth inside CSRF-exempt routes.

## 17. CORS, CSP, HSTS, HTTP Firewall, and Proxies: Enforce at the Right Layer

### 17.1. CORS Does Not Govern OAuth Redirects

| Request | Browser CORS applies? | What to check |
|---|---|---|
| Browser top-level redirect RP → IdP authorize | No CORS needed | Trusted issuer, redirect URI, `state`/PKCE |
| Browser top-level GET callback IdP → RP | No CORS needed | Cookie `SameSite`, `state`, `nonce`, code |
| Browser form POST callback `form_post` | CORS does not block ordinary form navigations | Cookies, callback handler, protocol checks |
| RP backend POST token endpoint | No browser CORS | TLS, client auth, code+PKCE |
| Cross-origin SPA JS `fetch` to API | Yes | CORS, credential mode, CSRF if session-cookie |
| M2M HTTP client → Resource API | No | Bearer token + TLS + authorization |

When a callback fails with `authorization_request_not_found`, never add `Access-Control-Allow-Origin: *`—inspect cookies, repositories, matchers, and proxies.

### 17.2. CSP Mitigates XSS Without Replacing Protocol Checks

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

Apply CSP to the **real login/app shell HTML**, not merely API JSON responses. Tune `form-action`/`connect-src` for your UI and IdP flows. Same-origin XSS on the RP can abuse sessions, CSRF tokens, or DOM-exposed OAuth data; CSP, output escaping, and DOM hardening curb that risk, **yet never replace `state`/`nonce`/PKCE**.

### 17.3. HTTPS/HSTS, Cookies, and Forwarded Headers

RP, IdP authorize/token endpoints, and callbacks all need trustworthy HTTPS/TLS. Session cookies should carry `Secure; HttpOnly; SameSite` with matching `Domain`/`Path`. HSTS upgrades browser schemes per host policy; enable `includeSubDomains`/preload only once all subdomains are ready.

Proxies must never trust attacker-sent `Forwarded`/`X-Forwarded-Host` headers; if Spring builds `{baseUrl}` from spoofed headers, callback URLs break or redirect to untrusted hosts.

### 17.4. HTTP Firewall and Callback Matchers

A typical callback:

~~~text
/login/oauth2/code/corporate?code=...&state=...
~~~

Proxy path rewrites, encoded slashes, semicolons, duplicate slashes, or differing context paths can keep callbacks from matching the OAuth2 Login filter. Trace **public URL → upstream URL → Spring security matcher**; never weaken `StrictHttpFirewall` or mark `/**` `permitAll` to "fix `state` mismatches."

### 17.5. Browser Third-Party Cookies Differ from Top-Level Redirects

Iframe silent SSO and front-channel logout can hit third-party cookie blocks even when top-level IdP login succeeds. `SameSite=None; Secure` does not guarantee cookies survive inside iframes across all browsers. Never disable `state`, `nonce`, PKCE, or CSRF to work around silent-iframe cookie issues.

### 17.6. Referrer, Caching, and Logging

Callback URLs carry `code` and `state`; token exchanges carry `code_verifier`, client credentials, and tokens. Enforce an appropriate `Referrer-Policy`, `Cache-Control: no-store` on sensitive auth responses, and strict log redaction. Never log raw authorization codes, `state`, `nonce`, verifiers, session cookies, ID/access/refresh tokens, client secrets, or full signed URLs.

## 18. Five Attack Scenarios: Picking the Right Defense

### 18.1. Login CSRF

~~~text
Attacker holds callback code K_A + state S_A from their own flow.
Victim holds session V with expected state S_V.
Attacker forces victim to GET callback?code=K_A&state=S_A.

RP looks up expected request in session V:
  S_V != S_A -> rejected; no login.
~~~

**Defense:** `state` + browser/session correlation, optionally reinforced by compliant PKCE. Spring `_csrf` on post-login forms does not protect GET callbacks.

### 18.2. Intercepted Authorization Code

~~~text
Attacker learns code K.
Authorization Server bound K to challenge C = S256(verifier V).
Attacker lacks V and sends verifier A.
S256(A) != C -> token endpoint rejects.
~~~

**Defense:** PKCE enforced at the AS. `state` alone cannot stop an attacker holding a stolen public-client code from exchanging it if the AS fails to enforce PKCE.

### 18.3. Old ID Token Substituted into a New Login

~~~text
Current flow's expected nonce = N2.
Old ID token is validly signed yet carries nonce N1.
N1 != N2 -> OIDC client rejects per flow.
~~~

**Defense:** `nonce` when required by flow, alongside signature, issuer, audience, and timestamp checks. Never use `nonce` as a form CSRF token.

### 18.4. Forged Browser POST After OIDC Login

~~~text
Alice is logged into RP; browser holds session cookie.
Attacker tricks browser into POST /account/email.
Valid submitted _csrf is missing.
CsrfFilter/CsrfWebFilter rejects; data unchanged.
~~~

**Defense:** Spring CSRF. The earlier authorization transaction's `state`/`nonce`/verifier have already finished their job.

### 18.5. Account Mix-Up Across Two Issuers

~~~text
IdP A issues sub=123 for Alice.
IdP B issues sub=123 for Bob.
RP maps users solely by sub=123 -> wrong account!
~~~

**Defense:** `issuer + subject` identity keying, trusted provider correlation, and controlled account-linking policies. No single random token can fix broken identity mapping.

### 18.6. Refresh Endpoint Protected Under the Wrong Model

~~~text
POST /auth/refresh
Cookie: REFRESH_TOKEN=browser-cookie

Endpoint accepts ambient cookies and alters token lifecycles.
~~~

Evaluate CSRF, `SameSite`, Origin/Fetch Metadata, and refresh rotation/replay detection separately. Never exempt every OAuth-related POST simply because a bearer-only API elsewhere is exempt from CSRF.

## 19. Test Matrix: Proving Each Boundary Independently

| ID | Input / scenario | Primary check | Required outcome |
|---|---|---|---|
| **T-01** | Two `GET authorize` calls | `state` uniqueness | Each flow gets high-entropy `state`; never hardcoded |
| **T-02** | Authorization request with PKCE `S256` | PKCE initiation | Emits `code_challenge`/`method` when profile requires |
| **T-03** | OIDC request sending `nonce` | `nonce` initiation | Expected `nonce` bound to that exact flow |
| **T-04** | Callback with matching `state`/cookie/session | `state` correlation | Proceeds to code exchange |
| **T-05** | Callback missing `state` | `state` validation | Rejected; no login |
| **T-06** | Callback with wrong `state` | `state` validation | Rejected; no login |
| **T-07** | Flow A's `state` with session B | Browser binding | No session swapping |
| **T-08** | Replayed `code`/`state` callback | Single-use semantics | Cannot log in a second time |
| **T-09** | Callback after session timeout | Repository expiration | Fails closed; never auto-recovers stale `state` |
| **T-10** | IdP A callback processed as IdP B | Issuer/registration binding | Cannot log into wrong provider |
| **T-11** | Used/expired authorization code | Code validation | Token endpoint rejects |
| **T-12** | Code + matching verifier | PKCE | Exchanges code if all other checks pass |
| **T-13** | Code + wrong verifier | PKCE | Token endpoint rejects |
| **T-14** | Code with challenge, missing verifier | PKCE downgrade resistance | Rejected |
| **T-15** | Verifier from another flow | PKCE transaction binding | Rejected |
| **T-16** | ID token with matching `nonce` | OIDC `nonce` | Passes `nonce` check |
| **T-17** | ID token with wrong `nonce` | OIDC `nonce` | Login rejected |
| **T-18** | Replayed ID token from old flow | `nonce`/replay | Rejected |
| **T-19** | ID token with bad signature | JWT validation | Rejected |
| **T-20** | ID token with wrong issuer | Issuer validation | Rejected |
| **T-21** | ID token with wrong audience/client ID | Audience validation | Rejected |
| **T-22** | Expired ID token or premature `nbf` | Time validation | Rejected |
| **T-23** | Successful login accessing protected page | RP session | Accurate authenticated principal |
| **T-24** | Business POST with valid CSRF | Spring CSRF + authz | Proceeds only if user is authorized |
| **T-25** | Business POST missing CSRF | Spring CSRF | `403`, zero side effects |
| **T-26** | Business POST with wrong CSRF | Spring CSRF | `403`, zero side effects |
| **T-27** | Session B's CSRF token sent with session A | Token/repository binding | Rejected |
| **T-28** | Pre-login form submitted after session rotation | CSRF lifecycle | Not bypassed; clean reload UX |
| **T-29** | Browser GET callback with `Lax` | Browser `SameSite` | Cookie reaches RP when scope aligns |
| **T-30** | Browser `form_post` POST with `Lax` | Browser `SameSite` | Cookie normally withheld; fails closed |
| **T-31** | Browser GET callback with `Strict` | Browser `SameSite` | Does not rely on `Strict` cookie arriving cross-site |
| **T-32** | Callback host/`Path` outside cookie scope | Cookie scope | Never skips `state` validation |
| **T-33** | Redirect URI with wrong host/scheme | IdP / proxy | Rejected/mismatch; never allows arbitrary callbacks |
| **T-34** | Callback hits a different node | Session store | Consistent correlation if architecture supports clustering |
| **T-35** | Two tabs initiate logins concurrently | Repository concurrency | Never mixes `state`/verifier/`nonce` |
| **T-36** | M2M Bearer API receives browser cookie only | Credential isolation | Not authenticated |
| **T-37** | Browser account API receives machine Bearer only | Credential isolation | Never becomes RP web user |
| **T-38** | Local logout missing CSRF | Spring CSRF | Not forcibly logged out |
| **T-39** | Code/`state`/verifier in proxy logs | Sensitive-data hygiene | Redacted |
| **T-40** | Two issuers sharing `sub` | Identity/account linking | Never maps to the wrong person |

**Testing focus:** After any failed callback, zero authenticated sessions exist; after any CSRF-blocked POST, zero DB mutations occur; wrong PKCE verifiers yield zero tokens; wrong `nonce` creates zero OIDC principals.

### 19.1. Classifying 401, 403, Redirects, and OAuth Errors

- **`403` on `POST /account/email`:** typically CSRF or authorization; inspect filters and exceptions.
- **`authorization_request_not_found` or `state` mismatch on OAuth callback:** cookie/session/repository/`state` correlation—not business POST `_csrf`.
- **`invalid_grant` from token endpoint:** expired/reused code, `redirect_uri`/client/PKCE mismatch, or AS policy; inspect the token request.
- **OIDC `nonce`/issuer/audience failure:** post-exchange token validation; never "fix" by marking callbacks `permitAll`.
- **`302 /login?error`:** failure handlers can obscure root errors; inspect **redacted** logs and failure types.
- **`401` on M2M API:** Resource Server Bearer token failure—do not confuse with RP login ID token `nonce`.

### 19.2. Before-and-After Negative Assertions

~~~text
Before: authenticated session user = none
Send callback with another session's state
Expected: no authenticated session created, no account linked.

Before: Alice's email = alice@old.example
Send POST /account/email under Alice's session, missing _csrf
Expected: HTTP 403, email unchanged, no EmailChanged event emitted.

Send token exchange with code K and wrong verifier
Expected: token endpoint returns no access/ID token; code never
produces a successful login.
~~~

Never stop at asserting HTTP status codes while ignoring side effects and session identities. For test-provider token grants, also verify single-use code/replay and Authorization Server state.

## 20. MockMvc: Testing Spring CSRF and OAuth2 Login Initiation on Servlet

### 20.1. Testing Post-Login Form POSTs with `oidcLogin()`

`spring-security-test` provides `oidcLogin()` to simulate an OIDC principal per request. Assuming `GET /account` returns `200` and `POST /account/email` updates and redirects:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OidcVsCsrfServletTests {

    @Autowired MockMvc mvc;

    @Test
    void oidcPrincipalCanReadOwnAccount() throws Exception {
        mvc.perform(get("/account").with(oidcLogin()))
            .andExpect(status().isOk());
    }

    @Test
    void oidcLoginDoesNotExemptBusinessPostFromCsrf()
            throws Exception {

        mvc.perform(post("/account/email")
                .with(oidcLogin())
                .param("email", "must-not-save@example.invalid"))
            .andExpect(status().isForbidden());
    }

    @Test
    void correctCsrfCanReachBusinessController()
            throws Exception {

        mvc.perform(post("/account/email")
                .with(oidcLogin())
                .with(csrf())
                .param("email", "alice@example.invalid"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void wrongCsrfIsRejectedEvenWithOidcPrincipal()
            throws Exception {

        mvc.perform(post("/account/email")
                .with(oidcLogin())
                .with(csrf().useInvalidToken())
                .param("email", "must-not-save@example.invalid"))
            .andExpect(status().isForbidden());
    }
}
~~~

**Scope of evidence:** `oidcLogin()` injects mock authentication. It **never runs** authorization redirects, `state` comparison, `nonce` checks, PKCE, cryptographic JWT validation, browser `SameSite`, or session rotation. This test demonstrates that **both OAuth/OIDC principals and Spring CSRF tokens must be satisfied**.

Positive tests still require matching controllers/services and permissions; verify DB/events stay untouched on rejections.

### 20.2. Testing Authorize Redirect Includes `state` (Without Proving Callback)

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OAuthAuthorizationRequestServletTests {

    @Autowired MockMvc mvc;

    @Test
    void authorizationRequestContainsState() throws Exception {
        MvcResult result = mvc.perform(
                get("/oauth2/authorization/corporate"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        String location =
            result.getResponse().getHeader("Location");

        assertNotNull(location);
        assertTrue(location.startsWith(
            "https://login.identity.example/"));
        assertTrue(location.contains("state="));
        assertTrue(location.contains("redirect_uri="));

        // When profile/AS supports PKCE S256 and the client enables it:
        assertTrue(location.contains("code_challenge="));
        assertTrue(location.contains("code_challenge_method=S256"));
    }
}
~~~

**Conditions:** The test profile defines the provider authorize URI shown, enables PKCE, and avoids hitting production IdPs (stub discovery metadata if needed offline). Never log full `Location` headers containing raw `state` or parameters.

**Goal of test:** Proves `state` and `code_challenge` are **emitted** properly. It does not prove callbacks work, verifiers exchange into tokens, or OIDC `nonce` is verified.

### 20.3. Cross-Session `state` Tests Belong at Integration Level

`MockMvc` can preserve a `MockHttpSession` from GET initiation and test a callback with wrong `state`, yet without a stubbed token endpoint it cannot exercise code exchange. Strongest scenario:

~~~text
Session A:
  GET /oauth2/authorization/corporate -> state A

Session B:
  GET /oauth2/authorization/corporate -> state B

Callback into session B with state A and A's code:
  -> creates no authenticated session.

Callback into session A with state A yet wrong code/verifier:
  -> token endpoint rejects; no login.
~~~

Use a test IdP, backend stubs, and the real authorization request store. **Never** inject `SecurityContext` via `oidcLogin()` to call the callback and assume `state` validation executed.

## 21. WebTestClient: Separating CSRF Tests from OIDC Protocol in WebFlux

### 21.1. `mockOidcLogin()` Does Not Verify Real Tokens

`WebTestClient` with `spring-security-test` injects a mock OIDC principal similarly to `MockMvc` in Servlet.

Assuming `GET /account/me` returns `200` and `POST /account/email` returns `204` when authorized:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class OidcVsCsrfReactiveTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void authenticatedOidcUserCanRead() {
        client().mutateWith(mockOidcLogin())
            .get().uri("/account/me")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void postWithoutCsrfFailsEvenAfterOidcLogin() {
        client().mutateWith(mockOidcLogin())
            .post().uri("/account/email")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"email\":\"must-not-save@example.invalid\"}")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void postWithCsrfCanProceedIfAuthorized() {
        client().mutateWith(mockOidcLogin())
            .mutateWith(csrf())
            .post().uri("/account/email")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"email\":\"alice@example.invalid\"}")
            .exchange()
            .expectStatus().isNoContent();
    }
}
~~~

This is an **illustrative security-chain integration test** with explicit assumptions about controllers and domain/fake services. Adjust status assertions to match your redirect/JSON contract.

**Limitations:** `mockOidcLogin()` skips OIDC redirects, `state`/`nonce`/PKCE, and cryptographic validation. Browser cookies, `WebSession` persistence, and issuer behavior require separate test layers. Positive cases still rely on business authorization; a valid CSRF token never grants resource permissions.

### 21.2. `state` Correlation in WebSession

A real integration test initializes two `WebSession`/cookie jars:

~~~text
WebSession A:
  GET /oauth2/authorization/corporate
    -> expected state SA, nonce NA, verifier VA
    -> 302 IdP

WebSession B:
  GET /oauth2/authorization/corporate
    -> expected state SB, nonce NB, verifier VB
    -> 302 IdP

Callback to B with A's code and state SA
    -> cannot restore expected transaction inside B
    -> creates no authenticated WebSession.

Callback to A with state SA, valid code, yet ID token nonce NB
    -> rejected during token validation.
~~~

`WebTestClient` can send cookies manually, yet **is not a browser engine** and does not evaluate `SameSite` like Chrome/Firefox/Safari. Its purpose here is verifying **repository/server-side correlation**.

### 21.3. Reactive Integration Must Also Test Concurrency

- Parallel flows within one `WebSession` must never cross-wire verifiers/`state`/`nonce`; if the repository supports only one pending request, fail closed with clear UX.
- Callbacks landing on another node must locate the right `WebSession` when shared storage or affinity is configured.
- Expired pre-login sessions must never turn into successful logins.
- Custom reactive token-exchange or authorization-request repositories must never block the Reactor event loop.
- Logout must clear/rotate `WebSession` properly, while business POSTs missing CSRF remain rejected.
- Browser and Bearer API routes must match their exact `SecurityWebFilterChain` per `@Order`.

## 22. Integration Testing Against a Test Authorization Server: Proving Real PKCE/nonce

### 22.1. Why Are Mocks Alone Insufficient?

`oidcLogin()`, `mockOidcLogin()`, and mock JWT principals skip the very steps you need to verify: **whether real/fake codes are issued, whether the AS enforces PKCE, whether the client retains the verifier, whether `nonce` matches, and whether signatures/issuers/audiences are validated**.

For deep assurance, run a controlled **test issuer/Authorization Server** (such as a containerized IdP or test server exposing metadata, authorize, token, and JWKS endpoints). Never use production accounts or client secrets.

### 22.2. Components of a Test IdP

~~~text
Test authorization endpoint:
  /authorize
  - accepts client_id/redirect_uri/state/nonce/challenge
  - issues single-use, short-TTL code
  - binds code -> registered client, redirect URI, S256 challenge

Test token endpoint:
  /token
  - verifies client authentication per profile
  - enforces single-use code, TTL, redirect_uri
  - verifies code_verifier matches challenge
  - issues ID token signed with test private key

Test JWKS/metadata:
  /.well-known/openid-configuration
  /jwks
  - serves test public JWKs and exact issuer identifier
~~~

You do not have to write an Authorization Server from scratch if a test IdP can simulate token/PKCE failures. The goal is **observing real validation**, not stubbing a blind `200 OK` token endpoint that ignores verifiers.

### 22.3. Minimum Integration Test Sequence

1. `GET /oauth2/authorization/corporate` through the RP; save the **session cookie** and capture authorize URL, `state`, `nonce`, and `code_challenge` inside the test without logging secrets.
2. Test AS receives the authorization request, validates client/redirect/scopes/challenge, and issues code `K` bound to the challenge.
3. Send callback `GET /login/oauth2/code/corporate?code=K&state=S` with the **same session cookie**.
4. RP loads the expected authorization request, checks `state`, and sends the token request with `code_verifier`.
5. Test AS verifies `S256(verifier) == challenge`, code, client, and redirect, returning a signed ID token with expected `nonce`.
6. RP validates ID token signature, issuer, audience, timestamps, and `nonce`, creates the login session, and redirects internally.
7. GET a protected route with the new session and verify accurate user identity mapping.
8. POST a business route with missing/wrong CSRF; verify `403` and **zero data mutations**.
9. Repeat negative cases: wrong/cross-session `state`, wrong/missing verifier, code reuse/expiry, wrong `nonce`, wrong issuer/audience/signature, and cross-provider identity mix-up.
10. Verify sensitive-data redaction in server and proxy logs.

### 22.4. Exact Failure Conditions to Simulate

| Fault injected in test IdP | Expected error | Mechanism verified |
|---|---|---|
| `state` differs from expected | Callback rejected | `state`/correlation |
| Code bound to challenge A, verifier B sent | `invalid_grant` or PKCE failure | Server PKCE enforcement |
| Missing verifier when code required PKCE | Token endpoint rejects | PKCE downgrade prevention |
| ID token `nonce` differs from expected | OIDC authentication failure | `nonce` |
| ID token signed by untrusted key | Authentication failure | Signature / JWK trust |
| ID token wrong `iss` | Authentication failure | Issuer |
| ID token `aud` omits client ID | Authentication failure | Audience |
| ID token `exp` already past | Authentication failure | Expiration |
| Same code exchanged twice | Token endpoint rejects second attempt | Single-use code |
| Valid `nonce` with wrong issuer | Authentication failure | `nonce` never replaces issuer |
| Valid `state` with wrong `nonce` | Authentication failure | `state` never replaces `nonce` |

**Note:** Some OAuth security profiles allow PKCE as authorization-flow CSRF protection when fully enforced; tests relying on that BCP must reflect true client/AS binding. Never remove `state` from Spring just to test PKCE unless the client is genuinely designed for that profile.

### 22.5. Why a Stub Decoder Is Still Not Enough

If a stubbed token endpoint returns a dummy ID token and a mocked Spring OIDC decoder waves it through, you are only testing request routing. To verify signatures, JWKS, and issuers, keep the RP's **real validator** wired to test keys/JWKs and intentionally mint bad tokens with a test signer.

Never put test private signing keys into production configuration, and never use a production issuer to mint "bad" tokens during testing.

## 23. Browser E2E: Verifying Real Cookies on GET/POST Callbacks

### 23.1. Preparing Two HTTPS Sites

Illustrative test environment:

~~~text
RP:          https://app.example.test
Test IdP:    https://login.other.test
API:         https://app.example.test/account
RP Cookie:   JSESSIONID=...; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

Configure valid hostnames, TLS certificates, and two genuinely distinct **schemeful sites**. Use test identities and secrets; never capture HAR files containing production codes, `state`, or tokens.

### 23.2. GET Callback with Lax

1. Browser calls `GET /oauth2/authorization/corporate`; RP creates expected `state` and session cookie.
2. Network shows `302 Location` to the test IdP with `state` and PKCE challenge when configured.
3. Test IdP completes sign-in and issues a **top-level GET callback** to the RP.
4. Inspect the **actual callback request** to verify the RP cookie traveled (`HttpOnly` hiding it from `document.cookie` is normal).
5. RP validates `state`, verifier, and `nonce` and establishes the session; session fixation protection may rotate the session ID.
6. Business POST with the new CSRF token succeeds; POST missing/altering the token gets `403` with zero side effects.

### 23.3. Cross-Site `form_post` with Lax

1. Switch the test IdP to `response_mode=form_post`.
2. Browser submits the POST form to the RP callback from the IdP site.
3. `SameSite=Lax` RP cookie is **normally omitted from the POST**; inspect DevTools excluded-cookie warnings.
4. RP reports `authorization_request_not_found` or `403` if the CSRF filter blocks it.
5. **Fail closed**: never synthesize expected `state` or log the user in based solely on `code` when the session is missing.
6. If `form_post` must be supported, design `SameSite=None; Secure` or alternative correlation, a POST-capable handler, and a **protocol-only** CSRF exemption with full `state`/`nonce`/PKCE validation.
7. Re-run negative tests to ensure attacker-injected responses are still blocked.

### 23.4. Strict GET, Cookie Path/Domain, and Wrong Redirect URIs

Test each failure mode:

- `SameSite=Strict` RP cookie with an IdP cross-site top-level GET callback;
- `Path=/web` cookie when the callback hits `/login/oauth2/code/corporate`;
- RP initiated on `app.example.test` while callback lands on `www.app.example.test` with a host-only cookie;
- Spring computing `redirect_uri` as `http://spring:8080` behind an HTTPS reverse proxy;
- IdP callback with a trailing slash or path mismatching registration;
- Session expiring during slow user MFA;
- Callback hitting a node unable to read the expected `state` repository.

**Goal:** The RP must fail closed whenever correlation fails; adjusting `SameSite`, proxies, or paths exists to deliver valid state **into verified handlers**, never to bypass handlers.

### 23.5. Same-Origin vs. Same-Site

A frontend at `https://app.example.test` and API at `https://api.example.test` are **cross-origin yet potentially same-site**. A host-only cookie for `app.example.test` will not automatically travel to the API host even when `SameSite` permits it, and SPA `fetch` remains governed by CORS.

Never confuse "cookie not sent in cross-origin fetch" with "OAuth redirect `state` is broken"—evaluate **HTTP method, top-level navigation, origin/site, `Domain`/`Path`, and `credentials`** per case.

### 23.6. Browser Privacy Policies and Iframes

Iframe silent login can hit third-party cookie restrictions even when top-level OAuth code login succeeds. Because browser state partitioning varies across vendors and versions, record browser/profile/same-site/cross-site settings in your test matrix. Never mistake a silent-SSO cookie block for a `nonce` mismatch or PKCE failure.

## 24. Troubleshooting: Telling state, nonce, PKCE, and CSRF Apart

| Symptom | Likely layer | How to check without leaking secrets |
|---|---|---|
| `authorization_request_not_found` on callback | Authorization request repo / cookie | Did browser send session cookie with right `Domain`/`Path`/`SameSite`/`Secure`/TTL? |
| `state` parameter missing | OAuth callback | Did IdP redirect include `state`? Did callback matcher parse it cleanly? |
| `state` mismatch | OAuth callback correlation | Inspect active flow, session, multiple tabs, replay, and provider mapping |
| Callback from another session still logs in | **Response-injection vulnerability** | Audit custom repo, expected request binding, and `state` validation |
| Callback without `state` still logs in | **Critical design flaw** | Never fall back to accepting uncorrelated codes |
| `invalid_grant` at token endpoint | AS code exchange | Check expired/reused code, client/`redirect_uri`/verifier mismatch |
| Code challenge sent yet verifier missing | PKCE client token request | Check verifier storage/retrieval for the active flow |
| Verifier fails challenge check | PKCE AS verification | Check request correlation and `S256` computation |
| Code challenge sent yet AS accepts wrong verifier | **PKCE not enforced** | Fix AS configuration and fail closed; never claim PKCE stops CSRF |
| ID token invalid `nonce` | OIDC token validation | Check expected `nonce`, token claim, session, and replay |
| Validly signed JWT still fails ID token check | OIDC issuer/audience/time/`nonce` | Inspect `iss`, `aud`, `exp`, `nonce`, and flow |
| ID token from unknown issuer accepted | **Trust configuration flaw** | Tighten trusted issuers, `ClientRegistration`, JWKs, and validators |
| Post-login POST `/account` gets `403` | Spring CSRF or business authorization | Does submitted `_csrf` match session token? Did controller run? |
| Pre-login form submitted after login gets `403` | CSRF / session lifecycle | Did token/session rotate upon authentication? |
| RP cookie omitted on `form_post` | Browser `SameSite` | `Lax` + cross-site POST, callback handler/exemption/correlation |
| RP cookie omitted on GET callback | Cookie `Domain`/`Path`/`Secure`/`Strict`/expiry | Inspect callback request headers; never check `document.cookie` for `HttpOnly` |
| Intermittent `state` failure after MFA | Session timeout or store eviction | Inspect pre-login session TTL and store/repository cleanup |
| `state` fails only when scaling nodes | Unshared sessions | Configure shared store/affinity, compatible serializers, and key rotation |
| Fails only when two tabs log in concurrently | Repository overwrite/concurrency | Handle multiple pending requests and replay safely |
| `redirect_uri_mismatch` | RP / IdP / proxy | Check trusted public scheme/host/path and registration |
| App emits `http://spring:8080` in `Location` | Proxy forwarded headers | Check forwarding strategy, trusted proxy, and ingress rewrites |
| Callback returns `404` or SPA HTML | HTTP firewall / matcher / proxy path | Compare public vs. upstream URLs and OAuth filter matching |
| Login from IdP A maps to IdP B account | Account / issuer mix-up | Enforce `issuer + sub` mapping and registration binding |
| OAuth callback gets `403` CSRF | POST form callback | Confirm `form_post` support and narrow protocol CSRF exemption |
| GET login callback blocked by CORS config | Misdiagnosis | Top-level navigations need no browser CORS |
| Silent SSO iframe cookie failure | Browser third-party cookie policy | Compare top-level vs. iframe; leave `state`/PKCE intact |
| Local logout lets user log right back in | IdP session still active | RP local logout differs from RP-initiated/back-channel logout |
| `401` on M2M API | Resource Server bearer token | Unrelated to browser `_csrf` or ID token `nonce` |
| `code`/`state` appears in proxy logs | Data leakage | Redact queries/headers, tighten retention and log access |
| Business POST succeeds without CSRF | **Session endpoint vulnerability** | Audit chains/order/`csrf.disable()`/ignore matchers and zero-side-effect tests |
| Machine token authenticates web session | **Credential fallback** | Separate browser/M2M chains; test Cookie+Bearer precedence |

### 24.1. 10-Step Triage Process for Federated Login Failures

~~~text
1. Pinpoint the failing stage: GET authorize, GET/POST callback,
   token exchange, ID token validation, or business POST?

2. Verify public URI/method and matched security chain
   (Servlet/Reactive, context path, proxy rewrites).

3. Verify redirect to the right IdP/ClientRegistration:
   client_id, redirect_uri, response_type, scope,
   S256 code_challenge when required.

4. Inspect whether the browser callback carries the RP session cookie:
   SameSite, Domain, Path, Secure, expiry, top-level vs. POST.

5. Inspect the authorization request repository:
   does expected state exist, which session/registration owns it,
   did another tab overwrite it or the session store drop it?

6. Verify state/callback correlation:
   missing/mismatch/replay must fail closed.

7. If reaching the token endpoint:
   verify code TTL/single-use, client auth, redirect_uri,
   PKCE verifier/challenge, and downgrade prevention.

8. Once token response returns to the RP:
   verify ID token signature, trusted issuer, audience/client_id,
   flow-appropriate nonce, timestamps, and account linking.

9. If login succeeded yet business POST fails:
   check session rotation, CSRF repo/handler, submitted _csrf,
   route authorization, and object-level permissions.

10. Run negative tests and redact logs:
    never log raw code/state/verifier/cookie/token/secret.
~~~

### 24.2. Quick Decision Flowchart

~~~mermaid
flowchart TD
    A[Login or POST fails] --> B{Which stage?}
    B -->|Authorize redirect| C[ClientRegistration, issuer, PKCE challenge, redirect URI]
    B -->|RP callback| D{Expected authorization request present?}
    D -->|No| E[Cookie SameSite/Path/Domain/TTL, repository, proxy, node]
    D -->|Yes| F{Does state match?}
    F -->|No| G[Reject; audit correlation/replay]
    F -->|Yes| H[Token endpoint: code, PKCE verifier, client auth]
    H --> I{Token exchange passed?}
    I -->|No| J[invalid_grant, code reuse, redirect URI, PKCE]
    I -->|Yes| K[OIDC ID token: signature, iss, aud, nonce, time]
    B -->|Business POST| L[Session auth + CSRF token + authorization]
    K --> M{OIDC claims passed?}
    M -->|No| N[Fail login; no session created]
    M -->|Yes| O[Establish browser session and enforce CSRF on POSTs]
~~~

**Never fix box H/J by removing box F**, and never fix box L by putting OAuth `state` into POSTs. Multi-layer bugs must be diagnosed at the exact failing request.

## 25. Technical Checklist Before Shipping OAuth/OIDC and CSRF to Production

| Item | Acceptance criterion |
|---|---|
| **Trusted IdPs** | Allowlisted `registrationId`/issuers; no arbitrary dynamic issuers |
| **Redirect URI** | Exact public HTTPS URI; no wildcards or open redirects |
| **Authorization request** | High-entropy `state` stored with browser/session binding |
| **State validator** | Callback compares expected `state` with single-use/replay defense |
| **`nonce`** | Created/verified per OIDC flow/profile; never bypasses ID token checks |
| **PKCE** | Fresh random verifier per transaction; valid `S256` challenge |
| **PKCE AS enforcement** | Token endpoint rejects missing/wrong verifiers without downgrading |
| **Codes** | Short TTL, single-use, matching client/`redirect_uri` |
| **ID token trust** | Signature/JWKs, `iss`, `aud`, timestamps, and `nonce` verified |
| **Identity** | Keyed on `issuer + sub` with explicit account linking and role/tenant rules |
| **RP cookies** | `Secure`, `HttpOnly`, `SameSite`, and `Domain`/`Path`/expiry aligned with callbacks |
| **GET callbacks** | Real top-level GET carries `Lax` session cookie as needed |
| **`form_post`** | If used, POST handler, cookies, and narrow CSRF exemption thoroughly tested |
| **Session rotation** | Fixation protection enabled; authenticated browser session persisted |
| **Post-login CSRF** | Unsafe session-cookie endpoints validate `_csrf`/header |
| **CSRF token handler** | Matches Thymeleaf/XOR/deferred/raw SPA needs for your version |
| **Logout** | Local POST uses CSRF; OIDC federated logout handled as its own flow |
| **CORS** | Used solely for cross-origin browser fetches, never to fix OAuth redirects |
| **CSP** | Emitted on real browser HTML, never substituted for CSRF/token checks |
| **HSTS / TLS** | HTTPS from browsers to RP and IdP; trusted proxy headers |
| **HTTP firewall** | Callback paths/methods immune to rewrite/normalization bypasses |
| **Multiple nodes** | Shared session/repository or affinity failing closed |
| **Multiple tabs** | Concurrent authorization requests isolated without mixing verifiers |
| **Multiple providers** | Zero issuer mix-ups; clean account mapping |
| **M2M coexistence** | Bearer-only chain rejects browser cookies and vice versa |
| **Logs** | Zero raw codes, `state`, `nonce`, verifiers, cookies, tokens, or client secrets |
| **Tests** | Positive + negative matrix for `state`, `nonce`, PKCE, CSRF, zero side effects |
| **Browser E2E** | Real HTTPS tests comparing `SameSite` top-level GET vs. cross-site `form_post` |
| **Change review** | Regression run triggered by changes to IdP, redirect URI, `SameSite`, repo, TTL, or Spring version |

### 25.1. Security Request Diagnostic Sheet

~~~text
Request type: authorize redirect / callback / token exchange / business POST
HTTP method:
Public RP URL:
Security chain:
ClientRegistration / issuer:
Browser origin/site:
RP Cookie Domain/Path/SameSite/Secure:
Expected authorization request exists? yes/no
State validation outcome: pass/fail/not-applicable
Nonce validation outcome: pass/fail/not-applicable
PKCE verifier outcome: pass/fail/not-applicable
Spring CSRF token outcome: pass/fail/not-applicable
Authenticated principal:
Business authorization outcome:
No-side-effects assertion:
Log redaction verified:
~~~

Never record **actual raw values** of `state`, `nonce`, verifiers, codes, sessions, or tokens in sheets or tickets. Record only error types, safe correlation IDs, timestamps, and redacted metadata.

### 25.2. Review Checklist Before Replacing the Authorization Request Repository

Before swapping `HttpSessionOAuth2AuthorizationRequestRepository` for a cookie or distributed store:

- Prove the originating browser/request can retrieve the exact expected `state`.
- Define single vs. multiple pending auth requests, races, and overwrite rules.
- Enforce TTLs and cleanup when users abandon login at the IdP or close the browser.
- Protect `nonce` and verifiers per transaction so JS and third parties never read secrets.
- Sign/encrypt correlation cookies where needed against tampering/reading; set `Secure`/`HttpOnly`/`SameSite`/`Path`.
- Never treat query `state` as an unauthenticated lookup key exposing another user's flow data.
- Guarantee single-use consumption and replay protection even across concurrent nodes.
- Keep the CSRF token repository completely decoupled from OAuth callback verification.

## 26. Practice Exercises with Guided Solutions

### Exercise 1 — One Word "Token," Four Different Roles

A developer proposes:

~~~text
- Store OAuth state in the session.
- Reuse state as the hidden _csrf field on all forms.
- Send that same state as the PKCE code_verifier.
- Reuse state as the OIDC nonce.
~~~

**Question:** What is wrong with this design?

**Suggested answer:** It reuses a single value across protocols with completely different boundaries and lifecycles. `state` correlates callbacks, `nonce` binds ID tokens, PKCE `code_verifier` is a confidential exchange secret, and the CSRF token protects unsafe browser requests. Reusing one value creates tight coupling, leaks secrets (e.g., putting a PKCE verifier in URLs/forms), enables replay, and breaks token lifecycles. Let each mechanism generate, store, and validate its own value in its proper repository and flow.

### Exercise 2 — Attacker's Callback Forced into Alice's Session

Alice initiates login at the RP with expected `state` `SA`. An attacker holds `code` `KB` and `state` `SB` from another flow and tricks Alice into loading the callback with `KB`/`SB`.

**Question:** Which check blocks this before a session is created?

**Suggested answer:** The RP looks up Alice's expected authorization request by her session, compares `SB` against `SA`, and rejects on mismatch. PKCE can add defense-in-depth if `KB` is bound to a different verifier, yet correlation validation must never be dropped unless the client is rigorously architected under the compliant authorization-CSRF profile.

### Exercise 3 — Code Leaked While `state` Matches

An authorization code leaks from a callback URL. The attacker does not know the verifier, yet holds both `code` and `state`.

**Question:** Which mechanism prevents the attacker from exchanging the code for tokens?

**Suggested answer:** PKCE, when the AS binds the code to an `S256` challenge and enforces a matching `code_verifier` at the token endpoint. `state` is not a token-endpoint credential; client authentication, exact `redirect_uri` matching, short single-use code TTLs, and TLS also play critical roles.

### Exercise 4 — Validly Signed ID Token with Mismatched `nonce`

The RP's authorization request sent `nonce` `N_CURRENT`. The returned ID token has a valid signature, issuer, and audience, yet carries `nonce` `N_PREVIOUS`.

**Suggested answer:** Whenever `nonce` is sent/required in an OIDC flow, the client must reject the token because it is not bound to the active request. Never work around it by removing the `nonce` validator or taking the expected `nonce` from the incoming token itself.

### Exercise 5 — OIDC Login Passes, Yet Email POST Lacks CSRF

Alice logs in via OIDC with valid `code`, `state`, `nonce`, and verifier. Later, another website tricks her browser into submitting `POST /account/email` with her session cookie and no `_csrf`.

**Suggested answer:** The RP must run its own CSRF validation and reject the request without mutating data. Completed login-handshake protections say nothing about the legitimacy of subsequent POSTs.

### Exercise 6 — `Lax` Cookie and `form_post`

An RP uses an `HttpSession`-backed authorization request repo and `SameSite=Lax` cookies. The IdP uses `response_mode=form_post` for cross-site POST callbacks. Spring reports `authorization_request_not_found`.

**Suggested answer:** Browsers omit `Lax` cookies on cross-site POSTs, losing `state`/verifier/`nonce` correlation. Check whether the handler supports `form_post`, verify cookie policy, exact callback routing, and the CSRF filter. If required, design `None; Secure` or alternative correlation with safeguards plus a narrow protocol CSRF exemption—**never** drop `state`/PKCE/`nonce` or disable CSRF app-wide.

### Exercise 7 — Does BCP Let PKCE Replace `state` Everywhere?

A team says: "RFC 9700 lets PKCE replace `state`, so let's delete `state` from every OAuth client."

**Suggested answer:** That statement omits critical prerequisites. PKCE only provides authorization-flow CSRF protection when the client verifies the AS supports and strictly enforces PKCE, binds verifiers cleanly per transaction, prevents downgrades, and keeps all other checks active. Do not strip `state` from Spring without an equivalent verified profile—and even when PKCE satisfies authorization CSRF, **never drop `_csrf` on business POSTs**.

### Exercise 8 — Multi-Tab Logins Mix Up Verifiers

A user starts login A (`state` `SA`, verifier `VA`), then login B (`state` `SB`, verifier `VB`). Callback A returns after the repository kept only B; the developer tries exchanging code A with `VB`.

**Suggested answer:** The token endpoint must reject the PKCE mismatch. Fix properly with a repository supporting concurrent pending transactions or clear fail-closed UX—never use a global verifier or disable PKCE for multi-tab users.

### Exercise 9 — Different Issuers Share Subject Values

IdP A and IdP B both issue `sub="123"` for two different users. Logging in via IdP B links into IdP A's account.

**Suggested answer:** That is an account-mapping/issuer-confusion bug, not `state` or `_csrf`. Key accounts by `issuer + sub` with explicit account-linking rules and registration/issuer binding.

### Exercise 10 — Form POST Carries Valid CSRF Yet Controller Should Deny

Alice has a valid CSRF token and logged-in session and submits `POST /projects/99/delete`. Project 99 belongs to Bob.

**Suggested answer:** CSRF proves anti-forgery intent, **never object-level authorization**. Controllers/services must verify principal/tenant/resource ACLs, returning `403`/`404` per policy with zero side effects.

### Exercise 11 — CORS Wildcard to Fix a Callback

An OIDC GET callback fails because the session cookie has `Path=/app` while the callback hits `/login/oauth2/code/corporate`. The team adds wildcard CORS to every route.

**Suggested answer:** CORS does not govern top-level navigations or cookie `Path`. Fix the cookie `Path`, public callback URL, and repository; wildcard credentialed CORS only breaks API security policies.

### Exercise 12 — Writing Meaningful Negative Tests

Design three tests:

1. Callback with valid `code` yet **wrong `state`**.
2. Callback with valid `state` yet **wrong ID token `nonce`**.
3. Business POST with valid OIDC session yet **wrong CSRF token**.

**Acceptance criteria:** Test 1 creates no authenticated session; test 2 creates no authenticated session even though code exchange occurred; test 3 returns `403` with zero side effects. Choose the right test tier: callback/IdP integration for (1)–(2), and `MockMvc`/`WebTestClient` + business service fixtures for (3).

## 27. Self-Assessment Questions

**Question 1.** Does OAuth `state` protect a profile-update POST after OIDC login?

**Answer:** Not automatically. `state` binds an authorization response to an OAuth flow's request; POSTs authenticated by browser session cookies still require a Spring CSRF token and business authorization.

**Question 2.** Does the IdP emit Spring's CSRF token inside the ID token?

**Answer:** No. It belongs to the RP's `CsrfTokenRepository`, submitted via form fields or headers to Spring's `CsrfFilter`/`CsrfWebFilter`; the IdP never issues it.

**Question 3.** When is OIDC `nonce` checked?

**Answer:** When the RP validates the ID token per an OIDC flow/profile that sent or requires `nonce`, alongside signature, issuer, audience, and time claims. It is never compared against `_csrf` form fields.

**Question 4.** Is the PKCE verifier sent to the authorize endpoint or the token endpoint?

**Answer:** The verifier stays on the client and is sent to the **token endpoint** during code exchange. The authorize endpoint receives only the derived `code_challenge` (typically `S256`) and method.

**Question 5.** If an attacker learns the authorization code without knowing the verifier, what blocks code exchange?

**Answer:** PKCE, provided the Authorization Server bound the challenge to the code and enforces the matching verifier at the token endpoint. Short single-use code TTLs, client/redirect matching, and TLS remain vital.

**Question 6.** Because `state`, `nonce`, and `code_verifier` are all random strings, should they share the same string?

**Answer:** No. They serve different goals, travel on different channels, are verified by different parties, and have distinct lifecycles; generate and track each independently.

**Question 7.** Can PKCE act as authorization-flow CSRF protection under RFC 9700?

**Answer:** Yes, **on condition** that the client guarantees the AS supports and strictly enforces PKCE, binds verifiers properly per transaction, and prevents downgrades. Never stretch that statement into skipping CSRF tokens on browser business POSTs.

**Question 8.** Is a callback with valid `state` yet an ID token carrying the wrong audience valid?

**Answer:** No. Valid `state` never replaces ID token signature, issuer, or audience checks. The RP must reject tokens not intended for that client.

**Question 9.** What if an ID token has a valid signature and matching `nonce` yet comes from an untrusted issuer?

**Answer:** It must be rejected. `nonce` binds a token to an authentication transaction—it never turns an untrusted issuer into a trusted one.

**Question 10.** Should the session ID be reused as OAuth `state` or a CSRF token?

**Answer:** No. The session ID is a credential that should never be exposed in URLs or forms; `state` and CSRF tokens must be generated and bound specifically for their own roles.

**Question 11.** Why does `SameSite=Lax` usually work with top-level GET OAuth callbacks yet break cross-site `form_post`?

**Answer:** Browsers normally send `Lax` cookies on cross-site top-level safe GETs, yet omit them on cross-site POSTs. When `state`/verifier/`nonce` live in the session, omitting the cookie breaks correlation.

**Question 12.** Can you fix `authorization_request_not_found` by dropping `state` validation?

**Answer:** No. Doing so invites login CSRF and response injection. Inspect cookies, session stores, TTLs, client registrations, callback matchers, and proxies instead.

**Question 13.** Does `oidcLogin()` in `MockMvc` verify a real IdP's PKCE and `nonce` validation?

**Answer:** No. It mocks an authenticated principal; use a real/test IdP, token endpoint, and decoder/validator to test PKCE and signature/`nonce`/issuer/audience checks.

**Question 14.** Does `WebTestClient` enforce browser `SameSite` cookie rules automatically?

**Answer:** No. It passes cookies manually to exercise server-side handlers; real browser engines are required to verify whether cross-site GET/POST requests attach cookies.

**Question 15.** Does CORS control whether the IdP can perform a top-level redirect to the RP callback?

**Answer:** No. Redirect navigations are not XHR/`fetch` calls. CORS governs cross-origin JS requests; callbacks are secured via `state`, protocol checks, and cookie correlation.

**Question 16.** Does a valid CSRF token mean a user can delete another tenant's resource?

**Answer:** No. CSRF tokens verify request intent in cookie-authenticated contexts; object-level authorization must still be enforced separately.

**Question 17.** If code `K` carries a PKCE challenge yet the token endpoint accepts a wrong verifier, is the client protected by PKCE?

**Answer:** No. The Authorization Server must **enforce** PKCE and block downgrades; merely putting a challenge on the URL is insufficient.

**Question 18.** In multi-provider OIDC login, why not map users solely by `sub`?

**Answer:** `sub` is unique only within a single issuer; two issuers can assign the same `sub` string to different people. Key users on `issuer + sub` with explicit account-linking rules.

**Question 19.** Is `SessionCreationPolicy.STATELESS` always appropriate for browser OAuth2 Login?

**Answer:** No. Session-backed authorization request repositories and browser `SecurityContext`s require proper state storage; blindly forcing stateless breaks `state`/`nonce`/verifier correlation and post-login sessions. Use stateless only with an explicit architecture designed for it.

**Question 20.** How do you tell an AS token-endpoint `invalid_grant` apart from a business-POST `403` CSRF failure?

**Answer:** `invalid_grant` occurs during authorization code exchange/PKCE/client/redirect verification at the AS, whereas `403` CSRF occurs at the RP filter protecting cookie-authenticated POSTs. Pinpoint the failing request and stage before changing config.

## Conclusion

In a Spring Security system integrating OAuth2/OIDC, **CSRF tokens, `state`, `nonce`, and PKCE are not four aliases for the same secret**:

- **Spring CSRF tokens** protect application unsafe requests whenever browsers automatically send session cookies.
- **OAuth `state`** correlates authorization callbacks with the originating request/client/browser context and helps block login CSRF and response injection.
- **OIDC `nonce`** binds the ID token to the authentication request per OIDC flow to curb replay and substitution, without replacing signature/issuer/audience checks.
- **PKCE `code_verifier`/`code_challenge`** binds the authorization code to the client's verifier against interception/substitution; it **can** contribute authorization-flow CSRF protection under strict OAuth Security BCP conditions, yet **never replaces** CSRF tokens on business POSTs.

On **Servlet/Spring MVC**, the OAuth2 authorization request repository, `HttpSecurity.oauth2Login`, `HttpSession`, and `CsrfTokenRepository`/`CsrfFilter` each serve distinct goals. On **Reactive/WebFlux**, their counterparts are `ServerHttpSecurity.oauth2Login`, `WebSession`, reactive authorization request repositories, and `CsrfWebFilter`. Coexisting in one session does not make their values interchangeable.

Browser **`SameSite`**, redirect URIs, TLS/HSTS, CSP, CORS, HTTP firewalls, proxies, state repositories, and security chains determine whether tokens travel and validate at the right boundaries. GET callbacks with `Lax` cookies, cross-site `form_post`, multi-tab concurrency, clustering, logout, and M2M bearer-only APIs must each be verified against their own threat models.

**The true test of mastery is verifying required failures:** mismatched `state` never logs in; mismatched `nonce` never logs in; wrong PKCE verifiers never exchange codes; browser POSTs missing `_csrf` write zero data; wrong issuers/audiences are rejected; and lost cookies/sessions never disable correlation. That embodies the **SPRING_SECURITY_HTTP_PROTECTION** integration principle: each defense layer performs its exact job **without masking another layer's failure by turning off verification**.

## References

- [Spring Security — OAuth 2.0 Login Core (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/core.html): `oauth2Login` and OIDC clients.
- [Spring Security — Advanced OAuth 2.0 Login (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/advanced.html): authorization request resolvers, request repositories, and endpoints.
- [Spring Security — OAuth 2.0 Login (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/login/core.html): Reactive OAuth2 Login and `WebSession`.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): repositories, masked tokens, SPAs, and login/logout.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and `WebSession`.
- [Spring Security — OAuth2 Client PKCE (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorization-grants.html): PKCE with Authorization Code clients and client configuration.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization codes, `state`, and redirect URIs.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): verifiers/challenges, entropy, and `S256`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): CSRF protection, PKCE conditions, redirect URIs, and mix-up defenses.
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): mitigating issuer mix-up.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `nonce`, authorization code flow, and token validation.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer metadata and JWKs discovery.
- [OWASP — OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): `state`, PKCE, redirects, and OAuth client security.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): token patterns, `SameSite`, and defense in depth.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `SameSite`, `Secure`, `HttpOnly`, `Domain`, and `Path`.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): browser cross-origin fetches and preflights vs. top-level redirects.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe methods and response status semantics.
