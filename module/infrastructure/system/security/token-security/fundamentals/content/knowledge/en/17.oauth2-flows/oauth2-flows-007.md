# Implicit flow and why it is discouraged

## 1. Opening scenario: an access token appears in the browser URL

A legacy Single-Page Application (SPA) uses OAuth 2.0 to read orders. When the user clicks **Sign in / Connect Account**, the application redirects the browser to the authorization server (AS) requesting `response_type=token`.

After the user signs in and consents to permissions, the AS redirects the browser back to:

```text
https://client.example.com/callback
  #access_token=<bearer_access_token>
  &token_type=Bearer
  &expires_in=600
  &state=<original_state>
```

Everything from `#` onward is called the **URI fragment**. JavaScript at `client.example.com` can read the fragment to extract the access token and call the Orders API.

This flow was historically called the **OAuth 2.0 Implicit Grant**, or simply the *implicit flow*. The critical difference is: **the access token is returned directly in the authorization response over the browser/front channel**. There is no step where the client uses a short-lived authorization code together with a PKCE verifier to exchange for tokens at the token endpoint.

If the token is a **bearer token** and is captured by XSS malware, a browser extension, faulty URL handling, or third-party code, an attacker can use that token to call the resource server within its scope/audience and lifetime. Even if the access token is a validly signed JWT, that **does not prevent someone else from replaying the stolen bearer string**.

> **Early conclusion:** For new OAuth applications, **do not choose the implicit grant**. Use **Authorization Code + PKCE** (and where appropriate, a BFF/backend managing tokens) to avoid returning access tokens directly in the authorization response. The modern approach still requires XSS defenses, token protection, callback validation, and API authorization; PKCE does not solve every risk on its own.

This lesson belongs to the **OAuth2 flows** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It explains how the implicit flow works, why it is discouraged, how it differs from OIDC implicit/hybrid flows, and how to migrate safely to modern OAuth 2.0/OIDC. Accompanying concepts include JWTs, opaque tokens, access/refresh tokens, issuer, scope, audience, the issuance–verification–revocation lifecycle, and preventing token theft or replay.

## 2. Learning objectives

After this lesson, you will be able to:

1. Interpret `response_type=token` and distinguish the authorization endpoint from the token endpoint.
2. Accurately describe how **URL fragments** are handled by browsers, avoiding the false claim that fragments are always sent to the web server.
3. Identify the risks of placing access tokens in the **front channel**, especially as bearer tokens.
4. Explain why the implicit flow **cannot support a PKCE-bound authorization code exchange**.
5. Understand that the OAuth 2.0 implicit grant **must not issue a refresh token** per RFC 6749.
6. Distinguish the OAuth implicit grant from **OIDC implicit/hybrid** response types.
7. Design **Authorization Code + PKCE** cleanly across SPAs, native clients, or BFFs.
8. Create a migration checklist and test matrix for applications still using the implicit flow.

## 3. Reviewing the roles in OAuth 2.0

| Role | Function | Example |
| --- | --- | --- |
| **Resource owner** | Party authorized to grant resource access under policy | User who owns the orders |
| **Client** | Application requesting and exercising granted permissions | Web SPA or BFF |
| **Authorization server (AS)** | Processes authorization requests and issues tokens per grant/policy | `https://auth.example.com` |
| **Resource server (RS)** | API verifying access tokens and data permissions | Orders API |

The browser is the **user agent** mediating navigation, not automatically a resource server or authorization server. In a pure SPA, most OAuth client code runs inside the browser, making it a **public client**: a client secret embedded in JavaScript can never be treated as confidential.

Be sure to distinguish:

- **Authorization endpoint**, typically `/authorize`: where the browser navigates for login/consent interaction and receives the authorization response.
- **Token endpoint**, typically `/token`: where the client sends a token request under a valid grant, such as exchanging an authorization code with a PKCE verifier for an access token.
- **Resource endpoint**: business API receiving an access token with the right audience.

Actual URL names are published by the AS via metadata or trusted configuration; `/authorize` and `/token` are simply common conventions.

## 4. How does the OAuth 2.0 implicit grant work?

### 4.1. Authorization request with `response_type=token`

Under the original OAuth 2.0 specification (RFC 6749), the client initiates a browser navigation to the AS:

```http
GET /authorize?response_type=token&client_id=orders-spa&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&scope=orders%3Aread&state=<random_state> HTTP/1.1
Host: auth.example.com
```

Parameter breakdown:

| Parameter | Meaning | What to watch out for |
| --- | --- | --- |
| `response_type=token` | Requests an access token immediately from the authorization endpoint | Defining hallmark of the OAuth implicit grant |
| `client_id` | Registered client identifier | Not a client secret |
| `redirect_uri` | Client callback URI | AS must strictly validate against registered URIs |
| `scope` | Permissions requested by the client | AS does not have to grant everything requested |
| `state` | Links the authorization response to the client's transaction/session | Mitigates callback CSRF and response injection when used properly |

`<random_state>` is only an illustrative placeholder. In real systems, the value must be unpredictably generated, bound to the browser session, and verified at callback.

### 4.2. AS interacts with the user, then redirects the token

After authenticating the user and evaluating the grant, client, resource, and consent, the AS may return:

```http
HTTP/1.1 302 Found
Location: https://client.example.com/callback#access_token=<token>&token_type=Bearer&expires_in=600&state=<original_state>
Cache-Control: no-store
```

This response comes from the **authorization endpoint**, not a JSON response at the token endpoint. The simplified example assumes the AS issues a bearer access token for the Orders API; the token still needs proper scope, audience, lifetime, and architectural constraints.

**A crucial detail:** In the subsequent HTTP request to `client.example.com`, the browser **does not send the URI fragment** as part of the request-target. Typically the server receives only `/callback`, while the fragment stays in the user agent's URL where page JavaScript can read it via `window.location.hash`.

Therefore, never say "a token in the fragment is always automatically sent to the web server, proxies, or `Referer`." The real risk is that **the token is present in the browser/front channel** and can be accessed or leaked by same-origin scripts, extensions, URL handling, browser history, telemetry, certain redirects, or other client-side mechanisms.

### 4.3. SPA extracts the token and calls the API

A legacy application might do:

```javascript
// Illustrates legacy behavior ONLY — NOT guidance for new OAuth implementations.
const fragment = new URLSearchParams(window.location.hash.slice(1));
const accessToken = fragment.get("access_token");
const returnedState = fragment.get("state");

// Legacy client must still check state, token type, transaction, etc.
// Never treat an unverified fragment/accessToken as proof of trust.
// Never log or send accessToken to other URLs.
```

After extracting the token, the client calls:

```http
GET /orders HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
```

The Orders API must **verify the token independently**: JWT signature or trusted introspection, issuer, audience, expiration, token type/profile, scope, and record-level permissions. The user clicking "Allow" at the AS **does not replace authorization at the resource server**.

### 4.4. Implicit flow diagram

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser / SPA
    participant AS as Authorization Server
    participant API as Orders API
    U->>B: Select sign in or connect
    B->>AS: GET /authorize?response_type=token&...
    AS->>U: Login, consent if needed
    U-->>AS: Complete interaction
    AS-->>B: Redirect callback#access_token=AT0&state=...
    Note over B: JavaScript sees fragment containing AT0
    B->>B: Check state, handle AT0
    B->>API: Authorization: Bearer AT0
    API->>API: Verify issuer, audience, exp, scope, permissions
    API-->>B: Return data if valid
```

**What is missing from the diagram:** There is no `authorization_code + code_verifier -> /token` step. This structural absence means the implicit flow has no way to apply **PKCE to an authorization code exchange**, and the access token travels through the browser response.

## 5. Why was implicit once popular?

When OAuth 2.0 was published (RFC 6749, 2012), JavaScript applications running entirely in browsers faced practical constraints:

- SPAs are public clients unable to hold a server-side client secret.
- Cross-origin browser HTTP calls to a token endpoint and CORS support were not consistently implemented by ASes.
- Developers wanted tokens in a single redirect without a token endpoint code-exchange step.
- Frontend architectures often avoided maintaining a backend solely for OAuth handling.

Thus, the implicit grant was designed as a minimalist shortcut to deliver access tokens directly to the user agent/client.

**The modern context has changed:** Authorization Code + PKCE is widely supported, token endpoints can enable CORS for browser-based clients when appropriate, and BFF/token-mediating backend patterns are well established. Historical convenience no longer outweighs the risk of issuing access tokens via authorization responses.

### 5.1. "Deprecated" or "discouraged"?

Use precise terminology:

- **RFC 6749** remains the original specification describing the implicit grant.
- **OAuth 2.0 Security Best Current Practice (RFC 9700)** recommends that clients **do not use the implicit grant or other response types that return access tokens in the authorization response**.
- Newer platforms favor **Authorization Code + PKCE**, though support or removal of implicit varies across ASes and legacy systems.
- Some **OIDC implicit/hybrid** specifications still exist at the protocol level; that does not mean they should be chosen for new applications.

Avoid absolute claims like "every server in the world has banned `response_type=token`" or "every implicit token will inevitably be stolen." The reason to avoid it is its **larger token-exposure surface and lack of modern code-exchange binding layers**.

## 6. Primary risk: the access token travels through the front channel

### 6.1. The front channel is hard to fully lock down

An authorization response passes through the browser, where all of the following may execute:

- The SPA's own JavaScript.
- Embedded third-party library code.
- Browser extensions with page access.
- Session-recording or telemetry tools if misconfigured or overly privileged.
- Application-written redirect, callback, and URL-management logic.

A bearer access token is a **directly usable credential**. Anyone possessing it can try presenting it to the matching resource server within its granted scope and lifetime unless sender constraints or other controls apply.

When the AS returns the access token directly in the fragment, the client forces a live credential **into the front-channel environment** merely to complete authorization.

### 6.2. URL fragments differ from HTTP headers and query strings

Distinguish them clearly:

| Location | How the browser normally transmits it | Exposure vectors |
| --- | --- | --- |
| **URL fragment** `#access_token=...` | Excluded from the HTTP request-target sent to the destination server | JavaScript, URL bar/history, extensions, faulty URL/redirect handling |
| **Query string** `?access_token=...` | Included in the request-target sent to the server | Server/proxy logs, history, caches, analytics, `Referer` per policy |
| **Authorization header** | Sent by browser/HTTP client to the target API | Proxy/server logs if unredacted, network without TLS, scripts if token held in JS |
| **Request body** | Sent in the request payload to an endpoint | Server logs/tracing if misconfigured, TLS/body policies |
| **HttpOnly session cookie** | Browser sends automatically to matching origin/path | CSRF/session abuse; JS cannot read via `document.cookie` yet can still trigger requests |

**Never claim fragments always appear in the `Referer` header:** browsers normally strip fragments from HTTP requests and `Referer`. Even so, having the fragment remain in browser state or get **actively copied by code** elsewhere still leaks tokens.

### 6.3. XSS at the callback is especially dangerous

If the callback page has an XSS vulnerability, malicious code can read `window.location.hash` while the access token is sitting there:

```text
AS redirect -> https://client.example.com/callback#access_token=AT0

Browser loads callback page
  -> trusted client JS reads fragment
  -> injected JS can also read fragment
  -> attacker captures bearer AT0
  -> attempts to call Orders API until token is rejected
```

With Authorization Code + PKCE, the callback receives primarily a **code**, which is hard to exchange on its own without the verifier. If an SPA suffers same-origin XSS, the attacker may still try accessing the verifier or newly fetched tokens, so **PKCE mitigates one layer of risk without completely solving XSS**.

### 6.4. Third-party scripts and browser extensions

An analytics library or widget loaded into the same page context can wield broad JavaScript access. If compromised or loosely controlled, tokens in the fragment or memory can be accessed.

Controls such as CSP, dependency governance, and Trusted Types reduce some attack paths, yet **delivering access tokens via the fragment still exposes the token directly at the browser callback**.

### 6.5. Redirect handling and fragment leakage

A callback with an open redirect, misordered redirects, or code copying `window.location.href` wholesale to another target can leak the fragment.

Keep this nuanced: **not every HTTP redirect automatically forwards fragments to arbitrary servers**. However, **fragment inheritance across certain redirect chains** and application logic that builds destination URLs with fragments/queries pose real risks. Never put credentials in URLs and never rely on complex redirect chains to keep them safe.

Callbacks must prevent open redirects, set appropriate `Referrer-Policy`, keep token-bearing callback URLs out of analytics, and avoid storing or rendering full URIs.

## 7. A leaked bearer token can be replayed

### 7.1. A valid JWT signature does not stop token theft

Suppose a JWT access token contains:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "exp": 1900000600,
  "scope": "orders:read"
}
```

When the Orders API verifies the signature successfully, it knows the token came from the issuer and was not tampered with per key/profile. Yet for a **bearer token**, the API cannot automatically tell whether the presenter is the original browser.

An attacker holding a copy can:

1. Present the token to the Orders API matching the audience.
2. Read data permitted by `orders:read` unless another layer stops them.
3. Continue until `exp` is reached or the token is invalidated by a revocation mechanism.

**JWT vs. opaque does not determine bearer replay:** a copied opaque token can likewise be replayed if resource server introspection accepts it. Token format is no substitute for sender-constraining.

### 7.2. An access token with the right audience still needs business authorization

Even with a valid token, the resource server must still check:

- Token targets the **right API** via `aud`/resource binding.
- Token holds sufficient `scope` for the operation.
- Principal/client holds **current** rights on the tenant/record.
- Account, grant, or token has not been revoked per policy.
- DPoP/mTLS proof if the access token is key-bound.

Shortening token TTLs and narrowing scopes/audiences limits blast radius after leakage, but does not cure the flaw of **delivering the token straight through the front channel**.

## 8. Missing code exchange: why PKCE does not apply here

### 8.1. PKCE protects an authorization code

In Authorization Code + PKCE:

```text
Client generates secret code_verifier for one transaction
  -> computes code_challenge = BASE64URL(SHA256(ASCII(verifier)))
  -> sends challenge to /authorize
  -> receives authorization code at callback
  -> sends code + verifier to /token
  -> AS verifies verifier before issuing tokens
```

PKCE reduces the risk of an **intercepted authorization code** being redeemed by a party lacking the verifier. It also helps mitigate certain code-injection/substitution attacks when properly combined with transaction binding and issuer/redirect validation.

### 8.2. Implicit has no code to bind with PKCE

In the OAuth implicit grant:

```text
/authorize?response_type=token
  -> AS returns access_token immediately in redirect fragment
  -> no authorization_code to send to /token
  -> no /token step verifying code_verifier
```

Consequently, you cannot simply "turn on PKCE" for `response_type=token` and expect it to work **as it does in the authorization code grant**. An AS might accept extra PKCE parameters in a custom request, but **that does not change the implicit delivery nature** if the access token is still returned in the authorization response.

### 8.3. Client authentication is no magic bullet either

In a confidential client's Authorization Code flow, the token endpoint authenticates the client. A pure SPA is a public client, so it normally **cannot hold a client secret** and relies on PKCE alongside other bindings.

Do not say "Code + PKCE is safe because the client always authenticates with a secret." The primary advantages over implicit are that **tokens stay out of the authorization response** and code exchange enforces **verifier binding**, though public clients still face XSS and token-storage risks.

## 9. Refresh tokens and session persistence limits

Per **RFC 6749**, the authorization server **must not issue a refresh token in the implicit grant**.

The practical rationale aligns with the threat model: implicit returns the access token directly over the front channel; issuing long-lived refresh tokens over that same path would drastically amplify an attacker's ability to maintain persistent access from a stolen credential.

Still, **lacking a refresh token does not make implicit safe**. Applications can still leak active access tokens; to sustain sessions, clients may have to trigger fresh authorization requests.

### 9.1. "Silent renew" in legacy SPAs

Some applications previously used a **hidden iframe** pointing to the authorization endpoint with `prompt=none` (in OIDC) to obtain fresh tokens using the AS's session cookie.

Limitations:

- Third-party cookie restrictions and anti-tracking defenses break iframe-based silent renew across many modern browsers.
- Iframe/cross-site flows introduce separate CSP, framing, cookie, CORS, and CSRF considerations.
- Repeatedly pulling fresh access tokens over the front channel still leaves front-channel exposure unresolved.
- Sessions/consent may expire or require user interaction; the AS must return an appropriate error rather than silently re-issuing forever.

**Never cite the inconvenience of silent renew as an excuse to put refresh tokens in fragments or URLs.** In modern architectures, Code + PKCE with RT rotation/sender-constraining (when issued) or a BFF is far more suitable.

### 9.2. Refresh tokens in Code + PKCE

When using the authorization code grant, the AS **may** issue a refresh token depending on client type, consent/grant, and policy; not every code flow automatically receives an RT.

When a public client is issued an RT, the OAuth Security BCP requires appropriate anti-replay protections, such as:

- **Refresh token rotation + reuse detection**.
- **Sender-constrained refresh tokens** bound to a key/certificate per profile.

Refresh tokens must go only to the **token endpoint**, never to the Orders API or authorization URLs. Rotation limits ongoing abuse of a copied RT, though it does not instantaneously invalidate already-issued unexpired JWT access tokens.

## 10. State, nonce, issuer, and callbacks must still be checked

A common wrong answer is: "Implicit already uses `state`, so it's secure." `state` solves a **different problem** from access token protection.

### 10.1. State and authorization response injection

The client generates an unpredictable random `state`, stores it bound to the transaction/browser session, and matches it on callback.

If the client skips `state`, an attacker can inject an attacker-initiated authorization response into the victim's browser, causing **login CSRF, session confusion, or attaching tokens to the wrong account**.

Even when `state` is verified properly, the access token **still sits in the browser fragment**. `state` does not encrypt the token, bind it to a private key, or stop XSS from reading it.

### 10.2. Authorization server mix-up

A client may integrate multiple ASes. Without binding the authorization request to the **chosen issuer**, a callback from another AS can be misrouted.

In modern flows, enforce transaction issuer binding and, where supported, **RFC 9207 issuer identification** in the authorization response or an equivalent BCP mechanism. Never pick the token endpoint from an untrusted callback query/fragment parameter.

Eliminating the implicit flow is even more important in multi-AS architectures rather than trying to patch around it with ad-hoc unverified checks.

### 10.3. OIDC nonce

In specific OIDC response types, `nonce` binds the ID token to the authentication request and must be verified per OIDC. However, `nonce` **does not turn a bearer access token sent in a fragment into a sender-constrained token**.

Keep these distinct:

| Value | Primary verifier | Which boundary does it protect? |
| --- | --- | --- |
| `state` | OAuth client at callback | Request/response transaction, CSRF |
| PKCE `code_verifier` | AS at token endpoint | Authorization code exchange |
| OIDC `nonce` | OIDC client when validating ID token | Authentication request / ID token binding |
| `iss` response | OAuth client when supported | AS mix-up |
| Access token `aud` | Resource server | Where the token is permitted to be used |
| Sender constraint `cnf`/proof | RS/AS per profile | Proof that the presenter possesses the bound key |

## 11. Distinguishing OAuth implicit from OIDC implicit/hybrid

This is one of the most frequent areas of confusion.

### 11.1. OAuth 2.0 implicit grant

Characteristics:

```text
response_type=token
=> authorization response contains access_token
=> typically in the URL fragment
=> no authorization code exchange
```

This is the flow RFC 9700 recommends clients **not use**.

### 11.2. OIDC implicit flow

OpenID Connect Core defines implicit response types such as:

```text
response_type=id_token
response_type=id_token token
```

- `id_token`: an ID token can be returned over the front channel; **it is not an access token**.
- `id_token token`: both an ID token and an access token can be returned over the front channel.
- OIDC rules covering `nonce`, signature, issuer, audience, timestamps, and token hashes must be enforced per response type/profile.

**Never claim every OIDC implicit response necessarily carries an access token:** `response_type=id_token` does not request an access token the way `id_token token` does.

Nevertheless, with OIDC implicit, front-channel token delivery and browser attack surface still require scrutiny. Modern designs generally select **OIDC Authorization Code + PKCE** instead of OIDC implicit.

### 11.3. OIDC hybrid flow

OIDC hybrid can use these response types:

```text
response_type=code id_token
response_type=code token
response_type=code id_token token
```

They combine an authorization code with certain tokens or ID tokens in the front channel. Do not equate hybrid with OAuth `response_type=token`, nor assume that seeing `code` in the response means **all front-channel token exposure risks are gone**.

If the goal is avoiding **access tokens** in authorization responses, choose a flow/profile that never returns access tokens over the front channel—typically **`response_type=code` + PKCE**.

### 11.4. Comparison table

| Flow/response type | Authorization response | Code exchange step? | Access token over front channel? | Guidance |
| --- | --- | --- | --- | --- |
| OAuth implicit `token` | Access token | No | **Yes** | Avoid in new designs |
| OAuth code `code` | Authorization code | **Yes** | **No** | Preferred with PKCE |
| OIDC implicit `id_token` | ID token | No | No under this response type | Assess front-channel risk; usually prefer code flow |
| OIDC implicit `id_token token` | ID token + access token | No | **Yes** | Avoid when code flow is available |
| OIDC hybrid `code id_token` | Code + ID token | Yes | No under this response type | Use only if profile genuinely requires it |
| OIDC hybrid `code token` | Code + access token | Yes | **Yes** | Front-channel AT remains a risk |
| OIDC hybrid `code id_token token` | Code + ID token + access token | Yes | **Yes** | Front-channel AT remains a risk |

**An ID token must never be used as an Orders API access token merely because both are JWTs.** The OIDC client validates ID tokens under its rules, whereas the RS validates access tokens against API issuer/audience/profile requirements.

## 12. Recommended replacement: Authorization Code + PKCE

### 12.1. How is the new flow different?

The client redirects the browser to the authorization endpoint with:

```text
response_type=code
code_challenge=BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method=S256
state=<transaction_bound_random_value>
```

The AS returns:

```text
https://client.example.com/callback?code=<authorization_code>&state=<state>
```

The client validates the callback and then sends:

```text
POST /token
grant_type=authorization_code
code=<authorization_code>
code_verifier=<original_verifier>
redirect_uri=<registered_redirect_uri>
client_id=<public_client_id>   # as applicable per AS/profile
```

The AS verifies the unused code, client/grant, redirect binding, and PKCE verifier before issuing the access token. The token reaches the client via the **token endpoint response**, never inside an authorization redirect fragment.

### 12.2. Comparison diagram

```mermaid
flowchart TB
    subgraph OLD["Implicit legacy"]
      A["Browser -> /authorize: response_type=token"] --> B["Redirect #access_token=AT"]
      B --> C["JavaScript receives bearer AT directly"]
    end
    subgraph NEW["Authorization Code + PKCE"]
      D["Client generates verifier/challenge"] --> E["Browser -> /authorize: response_type=code + challenge"]
      E --> F["Redirect ?code=...&state=..."]
      F --> G["Client -> /token: code + verifier"]
      G --> H["AS verifies PKCE, returns AT via token endpoint"]
    end
```

**Both** flows require TLS, exact redirect URIs, state/transaction checks, AS/issuer binding, and resource server validation. Code + PKCE **does not** automatically eliminate XSS risks in an SPA holding ATs in JavaScript.

## 13. Complete example of Authorization Code + PKCE

### 13.1. Step 1 — generate verifier, challenge, and state

Java example generating secure values:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    private static String randomBase64Url(int byteCount) {
        byte[] bytes = new byte[byteCount];
        RNG.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args) throws Exception {
        // 32 random bytes -> 43 Base64url characters.
        String verifier = randomBase64Url(32);
        String state = randomBase64Url(32);

        byte[] sha256 = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        String challenge = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(sha256);

        // Never print real verifiers, states, authorization codes, or tokens.
        System.out.println("PKCE method=S256");
        System.out.println("challenge length=" + challenge.length());

        // Persist verifier + state in a protected transaction/session store.
        // Build URIs using a URL builder rather than arbitrary string concatenation.
    }
}
```

This code **only illustrates value generation**. A real OAuth client must manage issuer, redirect, transaction expiration/one-time use, browser sessions, token response validation, OAuth errors, and storage security.

Per RFC 7636, PKCE verifiers follow strict syntax and length constraints; 32 random bytes unpadded Base64url-encoded yield 43 characters within the valid range. `S256` operates on ASCII bytes of the verifier, not arbitrary Unicode strings.

### 13.2. Step 2 — authorization request

```http
GET /authorize?response_type=code&client_id=orders-spa&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&scope=orders%3Aread&state=<state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

The AS must validate the registered client, redirect URI, flow/response type, and scope/resource policy. Clients must never divert requests to an AS or redirect URI outside trusted lists.

### 13.3. Step 3 — authorization response

```http
HTTP/1.1 302 Found
Location: https://client.example.com/callback?code=<short_lived_code>&state=<same_state>
Cache-Control: no-store
```

The client must verify `state` **before exchanging the code**, along with issuer identification if supported or when using multiple ASes. Codes must be short-lived and single-use.

The authorization code in the query string is still a **sensitive intermediate credential**. Never send full callback URLs to analytics, logs, or issue trackers; clean the query string safely after handling.

### 13.4. Step 4 — token request

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-spa&code=<code>&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&code_verifier=<verifier>
```

This illustrates a public client. Confidential clients/BFFs also require registered client authentication. Never embed a client secret inside SPA JavaScript code.

### 13.5. Step 5 — token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<orders_access_token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Refresh tokens or ID tokens appear only when the AS/OP decides to issue them per grant/OIDC profile—never assume they appear in every response.

For an SPA calling a cross-origin token endpoint directly, the AS must **configure proper CORS support**. CORS does not authenticate clients; client/grant/PKCE and issuance rules must still be fully enforced.

### 13.6. Step 6 — calling the resource server

```http
GET /orders HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <orders_access_token>
```

The Orders API does not accept a token simply because the client completed PKCE. The resource server must validate the access token, issuer, audience, timestamps, scope, token type, and record-level permissions per policy.

## 14. Architectural choice: direct SPA, token-mediating backend, or BFF?

### 14.1. SPA directly holding the access token

In a browser-based public client:

```text
Browser SPA
  -> /authorize?response_type=code&code_challenge=...
  -> callback receives code
  -> fetch /token with code_verifier
  -> receive access token in JavaScript
  -> call Orders API
```

The improvement over implicit is that **the token skips the authorization redirect** and code exchange enforces PKCE binding.

However:

- Same-origin XSS can read tokens wherever JS can access them or call APIs using active privileges.
- Browser extensions and third-party scripts still pose risks.
- Storage choices (memory, `sessionStorage`, `localStorage`, IndexedDB) carry trade-offs between persistence and JS readability.
- If refresh tokens are issued, rotation or sender-constraining plus multi-tab/worker coordination are needed.

Never say "Code + PKCE makes `localStorage` completely safe." It improves **how tokens are obtained**, without solving **where tokens are stored**.

### 14.2. BFF keeping OAuth tokens server-side

A **Backend-for-Frontend (BFF)** can operate as a confidential OAuth client:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Orders API
    B->>F: Start login
    F-->>B: Redirect /authorize?response_type=code...
    B->>AS: Authorization request
    AS-->>B: Redirect to BFF callback with code
    B->>F: Callback code + state
    F->>AS: Token request code + PKCE + client auth if needed
    AS-->>F: Access token + refresh token if issued
    F->>F: Store OAuth tokens server-side; create session
    F-->>B: HttpOnly, Secure session cookie
    B->>F: Call app using session cookie
    F->>API: Call Orders API with access token
    API-->>F: Valid response
    F-->>B: Data
```

The benefit is that **JavaScript never directly receives OAuth refresh/access tokens** when the BFF is properly implemented. The browser uses only a session credential.

In return, the BFF must protect:

- Session cookies with `Secure`, `HttpOnly`, `SameSite` as appropriate to context.
- CSRF on state-changing endpoints.
- XSS can still trigger requests via the session, even without reading the RT.
- Server-side token vault, client secret/private key, and refresh rotation.
- Synchronizing refreshes across pods, revoking sessions, and restricting access tokens to target APIs.

### 14.3. Token-mediating backend

Some systems keep refresh tokens on the backend while still **returning access tokens to the browser** to call APIs directly. This differs from a full BFF:

- Reduces JS exposure to long-lived RTs.
- Access tokens still appear in the frontend.
- Backend endpoints minting/serving ATs from a session cookie must defend against CSRF, session abuse, and lack of rate limiting.
- AT scope/audience must remain narrowly bounded to the actual task.

Choose an architecture based on threat model, data sensitivity, operational maturity, and UX—**not solely** on minimizing HTTP round trips.

### 14.4. Quick comparison

| Model | Token in authorization fragment? | Does JS see OAuth access tokens? | Where refresh tokens are managed |
| --- | --- | --- | --- |
| Legacy implicit SPA | **Yes** | Yes | No RT in standard implicit grant |
| Modern code + PKCE SPA | No | Usually yes | Browser if AS issues RT |
| Token-mediating backend | No | Potentially yes | Backend |
| BFF code + PKCE | No | No in a full BFF design | Backend |

## 15. ID tokens, access tokens, and token-type confusion

With OIDC, a client can receive an **ID token** after an authorization code flow. The ID token serves to **verify authentication outcomes** at the OIDC client.

| Credential type | Intended recipient | Proper usage |
| --- | --- | --- |
| **Authorization code** | Client exchanging at token endpoint | Request tokens after AS validates bindings |
| **Access token** | RS matching audience | Call protected APIs |
| **ID token** | OIDC client; `aud` is normally client ID | Verify user login event |
| **Refresh token** | AS/token endpoint | Request fresh ATs within grant scope |

Mistake:

```text
ID token has sub=user-123 and valid signature
  -> app sends ID token as Bearer to Orders API
  -> Orders API checks only signature and sub
  -> confuses ID token with access token
```

Resource servers must verify **token type/profile and audience**. A validly signed ID token from the same AS **is not** a valid Orders API access token.

Implicit/hybrid flows carry multiple JWT types over the front channel, making **cross-token confusion** risks especially important to review. Code + PKCE does not exempt token-type validation either.

## 16. JWT, opaque tokens, and audience do not make implicit safe

### 16.1. JWT access tokens

A signed JWT might carry:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "exp": 1900000600,
  "scope": "orders:read"
}
```

AS and RS must adhere to their real profile; the JSON above **is not a complete signed token**. Even with a valid JWT signature, anyone acquiring the **bearer JWT** can still try presenting it to that audience.

Never pack unnecessary PII or bloated roles/groups just because the token reaches the browser. JWS payloads are generally readable via Base64url decoding; signatures do not encrypt contents.

### 16.2. Opaque access tokens

An opaque token can be a random handle that the resource server looks up via introspection or an authoritative store. It hides claims from the client and shrinks token size, yet a stolen bearer opaque token **can still be replayed** if AS/RS introspection accepts it.

Never claim switching implicit from JWT to opaque **eliminates front-channel leakage**. How the token gets delivered to the browser **remains unchanged**.

### 16.3. Scope, audience, TTL, and current permissions

Regardless of format, access tokens need:

- **Minimal scopes** for the function.
- **Exact resource audience**, avoiding unnecessary expansion.
- **Risk-appropriate TTL** and revocation support.
- Resource server checks on **current resource permissions** where required.
- Never reuse an Orders token against Payments.

Limiting post-leakage damage matters, yet the root fix remains **avoiding flows that return access tokens in authorization responses**.

## 17. DPoP/mTLS and why not to rely on them to keep implicit

**Sender-constrained access tokens** like DPoP (RFC 9449) or mTLS-bound tokens (RFC 8705) reduce the utility of a **copied token string on its own** if the attacker lacks the corresponding private key/certificate.

However:

- Tokens must still be issued and used under a compliant OAuth profile.
- Client/AS/RS must actually verify bindings and per-request proofs.
- Powerful XSS can still **command key usage** or invoke APIs inside the live session even with non-exportable keys.
- You cannot simply "enable DPoP on implicit flow" and equate it to Code + PKCE; the missing code exchange remains.
- mTLS is usually impractical for browser-based SPA clients compared to backend/service workloads.

**Migrate off implicit first**, then evaluate sender-constraining as an added hardening layer based on threat model and AS/RS support.

## 18. Migrating from implicit to Authorization Code + PKCE

### 18.1. Inventory step

Before changing code:

1. Identify all clients still requesting `response_type=token`.
2. Locate callbacks reading `window.location.hash` to extract access tokens.
3. Inventory ASes/issuers, redirect URIs, client IDs, and `dev/staging/prod` environments.
4. Document current scopes, audiences, token types, TTLs, storage, and refresh mechanisms.
5. Audit SSO/silent iframe renew setups, implicit SDKs, and browser compatibility.
6. Check whether any OIDC flows use `id_token token` or hybrid front-channel tokens.
7. Assess how APIs currently verify `aud`, `iss`, `exp`, token type, and scopes.
8. Check whether logging/analytics capture URL fragments, callback URLs, or tokens.

Never remove implicit only in UI code and assume all clients migrated. Inspect **AS-side per-client configurations** and OAuth library code paths.

### 18.2. Practical transition plan

| Step | Action | Security control |
| --- | --- | --- |
| 1 | Switch application to `response_type=code` | No access tokens issued at authorization endpoint |
| 2 | Enable Authorization Code + PKCE S256 on AS | Token requests must prove verifier |
| 3 | Register exact `redirect_uri` | No wildcards/open redirects |
| 4 | Generate `state` and transaction binding | Prevent callback CSRF/session mix-up |
| 5 | Bind issuers for multi-AS clients | Prevent AS mix-up |
| 6 | Update callback to accept only valid codes/errors | Reject access tokens in fragments |
| 7 | Call the right issuer's token endpoint | TLS, PKCE, client auth if needed, CORS for SPAs |
| 8 | Evaluate AT/RT storage | Consider BFF or threat-model-aligned storage policy |
| 9 | Enforce refresh-token protection if issued | Rotation/reuse detection or sender-constraining |
| 10 | Verify API validation | Issuer, audience, type, `exp`, scope, resource ACLs |
| 11 | Protect logs/telemetry/history | No credential recording |
| 12 | Disable implicit grant on migrated clients | Prevent unsafe fallbacks |

### 18.3. Avoid fallback downgrades

An anti-pattern:

```text
try Authorization Code + PKCE
  if token endpoint CORS/error:
      fallback response_type=token
```

CORS or configuration errors during code exchange **must be fixed in the AS/client deployment**, never "worked around" by downgrading back to implicit. If an outage occurs, fail safely rather than issuing tokens over the front channel.

### 18.4. Safe rollout

- Enable the new flow in test environments with production-equivalent AS settings.
- Segment metrics by response type, client version, and issuer.
- Deploy callbacks capable of code/PKCE before disabling old configurations.
- Once migration is verified, remove `response_type=token` permission from those clients.
- Check older app/mobile versions still active; plan session transitions per policy.
- Revoke or shorten lifetimes on legacy tokens if required by an incident or security goal; remember disabling implicit **does not automatically invalidate already-issued access tokens**.
- Never log raw codes, ATs, RTs, or verifiers during diagnostics.

## 19. Case study: internal reporting SPA

### 19.1. Before migration

The `reports-spa` app:

```text
AS /authorize?response_type=token&scope=reports:read
  -> /callback#access_token=AT0
  -> JavaScript saves AT0 into localStorage
  -> Reports API
```

Problems:

- Access token appears in the callback URL fragment.
- Same-origin JS can read the token; `localStorage` provides no XSS defense.
- App lacks a PKCE-bound code exchange.
- Expired ATs require hitting the authorization endpoint/silent renew again.
- Overstuffed groups/roles claims inflate token size and claim exposure.

### 19.2. After migration

One option:

```text
AS /authorize?response_type=code&code_challenge=...
  -> /callback?code=...&state=...
  -> client verifies state/issuer
  -> /token? [POST form body with code + code_verifier]
  -> receives AT scoped to Reports audience, scope reports:read
  -> Reports API verifies AT + resource authorization
```

**Never place access tokens in the token request's query string.** `/token?` in the sketch is just diagrammatic shorthand for the endpoint; actual requests must use HTTP POST with a form body or profile-compliant token endpoint mechanism.

A **BFF** can also be chosen to keep OAuth AT/RT server-side, reducing frontend token storage exposure. In a direct SPA, XSS defenses and storage controls remain mandatory.

### 19.3. What to measure during migration

- Success rate of `state`/issuer verification on authorization callbacks.
- PKCE code exchange success/failure rates.
- CORS errors at the token endpoint (if called directly by browser).
- Remaining volume of legacy `response_type=token` requests.
- `aud`, `scope`, and token-type errors at the Reports API.
- `invalid_grant` rates from reused codes or refresh token rotation.
- Whether logs/telemetry still capture callback URLs or tokens.

Never include raw credentials, emails, or PII beyond operational needs in metrics.

## 20. Case study: authorization response injection

### 20.1. Legacy implicit with weak state

Suppose an SPA validates `state` against a fixed string without browser session binding. An attacker obtains an access token for their own account and injects a callback containing that token and state into the victim's browser.

The app can mistake the attacker's token for the victim's session, causing user actions in the UI to save under the attacker's account. That is **login CSRF / authorization response injection**.

### 20.2. What Code + PKCE helps with—and what it doesn't

A modern flow should:

1. Generate a unique `state` and PKCE verifier **per authorization transaction**.
2. Bind state/verifier to the browser session and issuer.
3. Accept callbacks only when `state` matches an unconsumed transaction.
4. Exchange the code at the token endpoint with the verifier.
5. Verify OIDC ID token and nonce when used per profile.
6. Establish the session only after fully validating the token response.

PKCE prevents an attacker holding only a code from easily exchanging it. Yet if the app **skips state/session verification** or suffers XSS, separate attack vectors remain. Complementary controls are mandatory; never treat PKCE as replacing all of them.

## 21. Endpoint-specific error handling

Errors to distinguish:

| Error | Where it occurs | Meaning |
| --- | --- | --- |
| `access_denied` | Authorization response | User/AS denied the grant |
| `invalid_request` | Authorization/token endpoint depending on context | Malformed/invalid request |
| `invalid_scope` | AS | Scope invalid or disallowed by policy |
| `invalid_grant` | Token endpoint | Code/RT invalid, expired, reused, or client/grant mismatch |
| `invalid_client` | Token endpoint | Client authentication failed |
| `401 invalid_token` | Resource server | Access token invalid for API |
| `403 insufficient_scope` | Resource server | Access token valid, lacks required scope |

Clients must not react to every error with a redirect or refresh loop. Legacy apps often loop infinitely to `/authorize?response_type=token` when cookies/consent fail; migrated apps should enforce **controlled re-authentication** instead of unbounded silent renew.

### 21.1. Handling fragments while legacy clients remain supported

During transition, callbacks may still encounter legacy fragments. Risk-reduction practices:

- Never establish a valid session from a fragment failing transaction/state checks.
- Never send `access_token` to logs, analytics, or error reporting.
- Never copy the fragment into another service's query/body.
- Never redirect to external URLs while the fragment still holds a token.
- If brief support is genuinely unavoidable, set a hard AS cutoff date.
- Once migration finishes, **reject legacy implicit responses** rather than routing them into new code paths.

These are **transitional mitigations**, not a recommendation to build new implicit flows.

## 22. Common misconceptions

| Misconception | Why is it wrong? | Accurate understanding |
| --- | --- | --- |
| "Implicit is safe because the token sits after `#`." | Browser JS/extensions/URL handling can still steal it | Fragments skip HTTP requests yet remain in the front channel |
| "Fragments always show up in `Referer`." | Browsers normally strip fragments from HTTP `Referer` | Actual risks: JS, history, redirects/code copying |
| "Implicit is the best standard OAuth login for SPAs." | Security BCP recommends avoiding it | Use Code + PKCE; consider BFF |
| "Adding PKCE params to `response_type=token` suffices." | There is no authorization code exchange | Use `response_type=code` + PKCE |
| "Public clients lack secrets so they must use implicit." | PKCE secures code exchange without bundled secrets | Public SPA clients can use Code + PKCE |
| "Code + PKCE stops all XSS." | Compromised JS can still abuse sessions/tokens | Requires CSP, output encoding, storage/BFF, least privilege |
| "Implicit issues long-lived refresh tokens for convenience." | RFC 6749 forbids RTs in implicit grant | Use code grant if RT is needed, with proper RT protection |
| "Signed JWTs cannot be replayed." | Signatures don't bind bearer presenters | Short TTLs, PoP where needed, revocation |
| "Opaque tokens instantly make implicit safe." | Tokens still travel through the front channel | Change the flow, not just the format |
| "OIDC implicit always includes an access token." | `response_type=id_token` doesn't request an AT | Distinguish the response types |
| "Having `code` in hybrid prevents AT leakage." | Hybrid `code token` still sends AT via front channel | Pick code-only response to avoid front-channel ATs |
| "User consent means the API allows everything." | Token scopes and record permissions need separate checks | Independent RS validation/authorization |
| "CORS authenticates the SPA." | CORS does not prove the client holds a secret | Client registration, PKCE, policy |
| "`localStorage` is safe if tokens are short-lived." | Same-origin XSS can usually read it | Threat model; consider memory/BFF |
| "Turning off implicit revokes all old tokens." | Already-issued ATs may still be unexpired | Revocation/introspection/TTL policy |
| "Valid issuer means every API accepts the token." | Missing audience validation | RS checks `aud` and scope |

## 23. Security test matrix

Assume the new client `orders-spa` uses Authorization Code + PKCE S256 with AS `https://auth.example.com` and the Orders API. Legacy client `orders-spa-old` previously used implicit.

| Test case | Expected result | Property verified |
| --- | --- | --- |
| New client sends `response_type=code` | AS handles per registration | New flow selection |
| New client tries `response_type=token` post-migration | AS rejects | No implicit fallback |
| Unmigrated legacy client per policy | Time-boxed support only; never default-enabled | Deprecation plan |
| Callback delivers `#access_token` to new client | Does not establish session from fragment | Token delivery isolation |
| Code callback with session-matching `state` | Proceeds to token exchange | State binding |
| Callback with wrong `state` | Reject | CSRF defense |
| Callback with already-used `state` | Reject | One-time transaction |
| Stolen authorization code without verifier | Token endpoint rejects | PKCE |
| Wrong PKCE verifier | Token endpoint rejects | Verifier binding |
| Same code + verifier submitted twice | Token endpoint rejects replay | Single-use code |
| Code issued to Client A redeemed by Client B | Reject | Client binding |
| Wrong redirect URI | AS refuses to redirect to untrusted URI | Open redirect prevention |
| Code callback with wrong issuer | Client rejects | AS mix-up defense |
| OIDC `nonce` mismatch | Client rejects ID token | OIDC binding |
| OIDC implicit `id_token` | Not confused with access token | Flow differentiation |
| OIDC hybrid `code token` | Test confirms AT still travels front channel | Risk awareness |
| ID token sent to Orders API | API rejects | Token-type isolation |
| Access token with wrong `aud` | API rejects | Audience validation |
| Access token with right `aud` but missing scope | API denies action | Scope validation |
| Expired/revoked AT | API rejects per policy | Lifecycle enforcement |
| Copied Bearer AT | Test confirms TTL/aud/scope bounds and PoP if enabled | Replay threat model |
| RT issued to public client | Rotation/sender constraint per profile | Refresh replay protection |
| Two tabs refresh same RT concurrently | No unlawful refresh race | Single-flight/family |
| Token endpoint lacks CORS required by SPA | Client surfaces error; never downgrades | Safe migration |
| XSS at callback | Verify no AT appears in code-flow fragment | Reduced exposure |
| Third-party script tries reading browser tokens | Configured boundaries hold; review risk | XSS/third-party threat |
| Callback has open redirect | No code/token leaked to external origin | URL safety |
| Token/fragment leaked to analytics | Test **fails** | No secret logging |
| Hidden iframe silent renew fails | No infinite redirect loop | Browser cookie restrictions |
| Browser closed/reloaded mid-auth-flow | Transaction rejected across mismatched session | Session binding |
| Token issued with broader scope than requested | Reject or follow explicit policy; never over-grant | Least privilege |
| Switch JWT to opaque inside legacy implicit | Do not mark front-channel risk as fixed | Format vs. flow |
| BFF puts OAuth RT in browser cookie | Security review flags design flaw | Server-side token boundary |
| Gateway accepts ID/AT under wrong profile | Reject | Cross-JWT confusion |
| AS fails during token exchange | Client fails safely; no implicit fallback | Fail closed |

### 23.1. End-to-end testing

An integration test should cover the full path:

```text
Browser initiates login
  -> client generates state + PKCE verifier
  -> browser visits /authorize with response_type=code
  -> AS authenticates/consents and returns code
  -> client verifies state + issuer
  -> client calls /token with code_verifier
  -> AS issues access token with minimal scope/audience
  -> client calls Orders API
  -> RS verifies token and enforces resource permissions
  -> logout/refresh/revocation per policy
```

Never test only "AS returns 302" and conclude the system is secure. A bug in the callback, token endpoint, storage, or API validator can undermine the new flow.

## 24. Migration and operational checklist

1. **Discovery:** Does the client load endpoints/issuers from trusted metadata?
2. **Flow:** Do production clients reject `response_type=token`?
3. **PKCE:** Does the code flow enforce `S256` and does the AS verify the verifier?
4. **Redirect:** Are registered URIs strictly exact-matched without wildcards/open redirects?
5. **State:** Is random `state` bound to browser session/transaction with one-time validation?
6. **Issuer:** Do multi-AS clients bind issuers and defend against mix-up?
7. **OIDC:** Are ID tokens, `nonce`, and client ID audiences verified without mistaking ID tokens for access tokens?
8. **Front channel:** Do authorization callbacks no longer carry access tokens in fragments?
9. **Token endpoint:** Are code, PKCE, client/grant, and CORS (for direct SPAs) verified?
10. **Client type:** Are SPA/public clients free of hardcoded client secrets?
11. **Token format:** Do JWT/opaque access tokens adhere to profile without unneeded sensitive claims?
12. **Scope/audience:** Does the AS grant minimal rights and the RS check target resource and record permissions?
13. **Storage:** Have XSS and browser storage been assessed; is a BFF warranted?
14. **Refresh:** If RTs are issued, are rotation/reuse detection or sender constraints plus TTL/grant limits enforced?
15. **PoP:** If using DPoP/mTLS, do RS/AS verify real proofs rather than decorative claims?
16. **URL/logs:** Are raw tokens, codes, verifiers, and session secrets excluded from browser analytics/URL logs?
17. **Errors:** Does the client distinguish `access_denied`, `invalid_grant`, `401`, and `403` without looping or falling back?
18. **Rollout:** Has implicit been disabled on the AS for migrated clients and old SDKs audited?
19. **Revocation:** Is there a plan for unexpired legacy access tokens and sessions needing revocation?
20. **Testing:** Have callback XSS, code interception, state mismatch, mix-up, token-type confusion, and replay been tested?

## 25. Summary

The **OAuth 2.0 implicit grant** (`response_type=token`) delivers the access token **directly in the browser authorization response**, usually inside the **URL fragment**. Although fragments are typically omitted from HTTP request-targets sent to web servers, the token still passes through the front channel, where JavaScript, extensions, URL handling, and client components can expose it. With bearer tokens, a stolen copy can be replayed until rejected. Implicit also **lacks an authorization code exchange step for PKCE binding** and **cannot issue refresh tokens** under RFC 6749.

The right choice for new applications is **Authorization Code + PKCE S256**, paired with `state`, redirect URI, issuer, and OIDC `nonce` checks where needed, plus resource server access token verification and post-issuance token protections. For browsers, evaluate a **BFF** to minimize OAuth credentials exposed to JavaScript. Never merely switch JWT to opaque, tweak TTLs, or tack a PKCE parameter onto an implicit request and assume the risk vanished.

**Migrating off implicit changes a fundamental trust boundary: access tokens are no longer handed out directly in authorization responses.** That is a foundational improvement, though overall security still depends on token storage, XSS/CSRF defenses, least privilege, audience enforcement, revocation, and per-request resource permissions.

## Authoritative standards for further reading

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** defines the implicit grant (Section 4.2), authorization code grant, token endpoint, and access/refresh tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommends avoiding response types that deliver access tokens in authorization responses, alongside PKCE and OAuth protections.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** S256 code verifier/challenge and code exchange protection.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** preventing authorization server mix-up.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** trusted issuer and endpoint configuration.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting bearer access tokens and risks of bearer exposure.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claim/profile requirements and validation for JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying status and metadata of opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens under OAuth.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** key-bound tokens and per-request proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens for supporting profiles.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests (PAR):** keeping sensitive authorization parameters off the front channel when needed.
- **OpenID Connect Core:** distinguishing code, implicit, and hybrid response types plus ID token/nonce rules.
- **OWASP OAuth2 Cheat Sheet / Cross Site Scripting Prevention Cheat Sheet:** implementation notes and XSS controls in web applications.
