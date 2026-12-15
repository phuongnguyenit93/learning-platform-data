# Open Redirect: Redirect Vulnerabilities in OAuth 2.0/OIDC and Token Security

## 1. What Is an Open Redirect and Why Does It Affect Tokens?

An **open redirect** occurs when an application uses a caller-controlled address to redirect the browser to another page without validating the destination against a trusted policy. Returning an HTTP `302` or `303` itself is legitimate functionality; the vulnerability lies in **handing control of the target URL to untrusted input**.

Example of a "return to previous page after login" feature:

```http
GET /login?next=https%3A%2F%2Fattacker.example%2Flanding HTTP/1.1
Host: app.example.com
```

If the server takes `next` verbatim and returns:

```http
HTTP/1.1 302 Found
Location: https://attacker.example/landing
```

then a link starting at `https://app.example.com` can steer the user to an attacker-controlled website. This is the classic open redirect example.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, open redirects matter because OAuth 2.0/OIDC authentication flows rely on a **redirect chain across the browser, the OAuth client (relying party), and the Authorization Server (AS)/OpenID Provider (OP)**. If a redirect point is abused or `redirect_uri` validation is lax, consequences can include:

- Leading users from a trusted domain to a spoofed page to phish credentials or consent.
- Sending an authorization response containing `code`, `state`, or (in legacy flows) tokens to an unintended destination, **when the flow and URL construction allow data to travel along**.
- Leaking authentication data via URLs, intermediate pages, scripts, browser history, or logs if sensitive data is placed in URLs.
- Sending users to unexpected locations after login/logout, causing session confusion, breaking app flows, or serving as a stepping stone for another attack.

**Important distinction:** an open redirect **does not automatically mean** an access token was stolen. Exploitability depends on the redirect point, the authorization response contents, flow type, token storage location, PKCE, how the callback processes codes, and other protections.

## 2. Identifying Redirect Points

| Redirect Point | Who Decides the Destination | Meaning in OAuth/OIDC | Risk if Arbitrary URLs Are Accepted |
| --- | --- | --- | --- |
| `redirect_uri` in `/authorize` | OAuth client registers with AS/OP; AS must match | Address where AS returns browser with `code`/`state` post-auth | Authorization response may go to an attacker-controlled page |
| Client callback, e.g., `/oauth/callback` | Client handles response | Validates `state`, exchanges `code`, verifies ID Token, creates session | May forward response or tokens before verification |
| Post-login return parameter, e.g., `next`, `returnUrl` | Client application | Routes users to their intended screen | Open redirect/phishing, occasionally data leakage via URL |
| Utility redirect endpoint, e.g., `/redirect?url=...` | Application or intermediary service | Navigates to another resource | Abusable if registered as `redirect_uri` or on sensitive flows |
| `post_logout_redirect_uri` in OIDC RP-Initiated Logout | RP registered destination at OP | After OP terminates session, redirects browser back to RP | Redirects to unexpected websites after logout |
| Frontend-handled link | JavaScript reads query/hash and assigns `location` | In-app navigation | Can be a **client-side open redirect** even if backend returns no `302` |

A simple open redirect in a Java Servlet:

```java
// UNSAFE example: solely for recognizing the flaw.
String target = request.getParameter("next");
response.sendRedirect(target);
```

If `target` comes from a query, body, cookie, or an unvalidated value inside `state`, the caller controls the destination. Moving the redirect from server to JavaScript does not eliminate the risk:

```javascript
// UNSAFE example.
const target = new URLSearchParams(location.search).get("next");
if (target) location.assign(target);
```

Both examples omit target URL validation.

## 3. Trust Boundaries in the Authorization Code Flow

The recommended flow for modern web apps is generally **Authorization Code Flow + PKCE**, paired with `state` (and `nonce` when using OIDC):

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant C as OAuth Client / RP
    participant A as Authorization Server / OP
    U->>C: GET /login (screen to return to)
    C->>C: Create state, PKCE verifier/challenge, nonce if OIDC
    C->>C: Store transaction and vetted return target
    C-->>U: Redirect to /authorize with registered redirect_uri
    U->>A: Authentication request
    A->>A: Validate client, redirect_uri, request
    A-->>U: Redirect to callback?code=...&state=...
    U->>C: Invoke client callback
    C->>C: Verify state and issuer, consume transaction
    C->>A: Exchange code with PKCE code_verifier
    A-->>C: Token response
    C->>C: Verify ID Token if OIDC; establish session
    C-->>U: Redirect to permitted internal route
```

Separate three decisions:

1. **The AS/OP decides valid callback addresses** by comparing `redirect_uri` in the authorization request against the client's registered URIs.
2. **The client decides whether to accept the authorization response** by matching `state` to the session transaction, binding the issuer, exchanging the code at the right token endpoint, and verifying tokens.
3. **The application decides the post-login screen** from a list of permitted paths, never trusting a destination supplied by the callback or browser.

The third point is frequently overlooked because developers assume "once authenticated, redirecting anywhere is fine." Yet a secure callback can still end in an open redirect if it obeys an arbitrary `next`.

### 3.1. Why Can't "Same Domain" Serve as Proof of Safety?

Suppose the AS permits only:

```text
https://app.example.com/oauth/redirect?target=https://attacker.example/collect
```

If `/oauth/redirect` itself is an open redirect endpoint, the AS completes its redirect to a URL on the client's domain, and **that endpoint forwards the browser elsewhere**. Exact matching is meaningful only when the registered URI is truly a safe, fixed endpoint that does not forward authentication data externally.

A URI like `https://app.example.com/redirect?to=...` should therefore never be registered as an OAuth callback, even though it belongs to the app's domain.

## 4. Attack Chains to Understand Properly

### 4.1. Authorization Server Validates `redirect_uri` Weakly

Scenario: the AS lets a client register `https://client.example.com/oauth/callback` yet accepts any URL starting with `https://client.example.com` in authorization requests. A URL such as:

```text
https://client.example.com.attacker.example/callback
```

does **not** belong to hostname `client.example.com`. If the AS delivers the authorization response there, the attacker can receive the authorization code or response data.

When a code leaks, PKCE S256 reduces the chance of exchanging it for tokens if the attacker lacks the matching `code_verifier`. Yet PKCE does not turn loose `redirect_uri` validation into a safe setup: data exposure risks and chained vulnerabilities remain.

### 4.2. OAuth Client Has an Open Redirect at the Callback or Intermediary Endpoint

Scenario: the client registers a valid response-handling endpoint, yet after receiving `code`/`state` redirects to an arbitrary `next`, or uses another redirector as its callback. Impact varies by processing order:

- If the client **exchanges the code for tokens, verifies them, and strips sensitive parameters** before navigating, an external redirect may primarily create a phishing vector—still needs blocking.
- If the client **forwards the raw query containing the authorization code** to another target or reflects the code into the new URL, the code can leak.
- In legacy flows placing tokens in fragments (`#access_token=...`), browser/script fragment handling across redirects can let tokens follow along or be read by external pages; never rely on fragment behavior to protect tokens.

Never infer that every `302` on a callback leaks the code: inspect the actual `Location` and whether data gets forwarded.

### 4.3. Return URL Stuffed into `state`

`state` exists to bind an authorization response to its initiating request; it is **not a place to blindly trust a return URL**. Common design mistake:

```text
state = "https://attacker.example/after-login"
...
after callback: redirect(state)
```

Or the app encodes a full URL inside `state` without integrity protection and session binding. An attacker can send a victim through an authentication flow ending at a destination of the attacker's choosing.

Better pattern: generate an unpredictable random `state` and store a server-side transaction record holding `state`, session ID, approved route key, PKCE verifier, nonce, and expiry. On callback, verify and **consume the transaction once**, then pick the destination from the vetted record.

### 4.4. Open Redirect Assisting Phishing

A URL starting at a trusted domain lowers the victim's suspicion:

```text
https://app.example.com/go?next=https%3A%2F%2Fattacker.example%2Ffake-login
```

The user is steered to a spoofed page. This is a risk even when the URL does not leak tokens automatically. Attackers leverage domain trust to trick users into entering passwords, OTPs, or granting access.

### 4.5. Logout Redirects

OIDC RP-Initiated Logout can use `post_logout_redirect_uri` to return the browser to the RP. The OP must validate that value per client registration; clients likewise must not implement "logout succeeded, now redirect to arbitrary `next`." Ending a session successfully does not make an external URL trustworthy.

## 5. Protecting `redirect_uri` at the Authorization Server

Per OAuth 2.0 Security Best Current Practice (RFC 9700), the baseline check at the authorization endpoint is **exact matching** against registered URIs, with standard-defined exceptions such as variable ports on native app loopback redirect URIs per RFC 8252.

| Validation Approach | Assessment | Why |
| --- | --- | --- |
| Exact URI string match against registered redirect URIs | Recommended for web clients | Prevents unexpected host/path/query differences |
| Checking hostname with `startsWith` only | Dangerous | Bypassable via lookalike hostnames or userinfo |
| Allowing wildcards `https://*.example.com/*` | Avoid | Expands surface to subdomains or open-redirect endpoints |
| Checking `endsWith("example.com")` only | Insufficient | Can accept wrong domains without dot-boundary and full URI policy |
| Allowing any URL once `client_id` is valid | Unsafe | Sends authorization responses outside the registered client |
| Exact URL match where target endpoint is a redirector | Still risky | Valid endpoint forwards data onward elsewhere |

Illustrative rule check at the AS:

```java
// Pseudocode: registered list comes from trusted client data.
Set<String> registeredUris = registeredClient.redirectUris();
String requestedUri = authorizationRequest.redirectUri();

if (requestedUri == null || !registeredUris.contains(requestedUri)) {
    // Render error at the AS; DO NOT redirect to requestedUri.
    renderLocalAuthorizationError();
    return;
}

// Proceed to validate client, response_type, scope, PKCE, consent...
```

This is a **policy illustration**, not a complete authorization server. In systems supporting multiple valid redirect forms, a maintained OAuth library must enforce the corresponding standard rules. If `redirect_uri` is omitted, the AS acts per protocol/profile rules and client registration—never pulling a value from a user-supplied URL.

Accompanying principles:

1. **Register concrete URIs**, preferring HTTPS for web clients. Use custom schemes/loopback only for native apps per applicable profiles and RFCs.
2. **Never redirect to `redirect_uri` when URI validation fails.** Display errors locally on the AS so the AS itself never becomes an open redirector.
3. **Never register an open redirect endpoint as a callback.** Being on the registration list does not guarantee the endpoint is safe.
4. **Bind authorization codes to client and redirect URI**, validate redirect URIs at the token endpoint per protocol rules, and enforce single-use short-lived codes.
5. **Require or use PKCE S256 per appropriate profile**, and check `state`/issuer at the client; PKCE, `state`, and `nonce` protect different stages.

## 6. Protecting Post-Login Navigation Inside the Client

### 6.1. Safest Option: Route IDs Instead of User-Supplied URLs

If the product only needs to return to a few known screens, accept a **route key** and map it to a fixed internal path. This eliminates complex URL parsing entirely.

Java example:

```java
import java.util.Map;

public final class PostLoginRoutes {
    private static final Map<String, String> ROUTES = Map.of(
        "home", "/app/home",
        "orders", "/app/orders",
        "profile", "/app/profile"
    );

    private PostLoginRoutes() {}

    public static String resolve(String requestedRoute) {
        return ROUTES.getOrDefault(requestedRoute, "/app/home");
    }
}
```

Within a server-side session flow:

```java
// Start login: routeKey from the request is merely a selection key.
String approvedReturnPath = PostLoginRoutes.resolve(requestedRouteKey);
String state = cryptographicallyRandomState();

// Store state, sessionId, approvedReturnPath, PKCE verifier,
// expected issuer, OIDC nonce (if used), expiresAt.
loginAttemptStore.save(state, sessionId, approvedReturnPath /* ... */);

// Callback: verify state + session, issuer, code/PKCE, tokens first.
// consumeAtomically must return only an unconsumed transaction.
LoginAttempt attempt = loginAttemptStore.consumeAtomically(sessionId, callbackState)
    .orElseThrow(() -> new SecurityException("Invalid or replayed state"));

verifyOAuthCallbackAndCreateSession(attempt, callbackParams);

// Only the destination picked from the route map is used.
response.sendRedirect(attempt.approvedReturnPath());
```

`cryptographicallyRandomState`, `loginAttemptStore`, and `verifyOAuthCallbackAndCreateSession` are **illustrative** APIs, not built into the JDK. Production implementations should use a maintained OAuth/OIDC library verifying `state`, issuer, PKCE, and ID Tokens for OIDC.

If the application must return to parameterized paths like `/app/orders/42`, store the validated business ID and construct the URL via a trusted **route builder** encoding each segment. Never pass a full client-supplied URL into `Location`.

### 6.2. When Dynamic Internal Paths Must Be Accepted

**Application-relative paths** may be allowed under strict validation, accounting for browser and framework URL parsing quirks. For example:

- `/app/orders` can be valid if within the permitted route group.
- Strings starting with `//` are **scheme-relative URLs**: `//attacker.example/path` takes the browser off the current domain.
- Backslashes `\`, percent encoding, double encoding, and Unicode sequences frequently cause discrepancies across filters, proxies, frameworks, and browsers.
- Paths like `/app/../redirect` or normalized paths differing from the initially checked path must be handled consistently.
- Inspect queries and fragments separately; never let a query like `?next=https://...` trigger a redirector on the destination page.

Thus `target.startsWith("/")` **is insufficient**; at minimum block `//`, backslashes, and ambiguous encodings, normalize first, and verify exact route/prefix segment boundaries. When URL input cannot be verified cleanly, route IDs are far less error-prone.

### 6.3. Intentional Redirects to External Services

If business requirements compel redirecting users to specific partner services, register a **fixed list of target URLs** and let clients select by key:

```java
import java.net.URI;
import java.util.Map;

public final class ExternalDestinations {
    private static final Map<String, URI> DESTINATIONS = Map.of(
        "help", URI.create("https://support.example.com/help"),
        "docs", URI.create("https://docs.example.com/start")
    );

    private ExternalDestinations() {}

    public static URI resolve(String destinationId) {
        return DESTINATIONS.get(destinationId);
    }
}
```

If the key is unknown, reject or route to a safe internal page. Never build dynamic URLs like `"https://partner.example/" + userInput` where the path portion could redirect externally or invoke unintended endpoints. For flows leaving sensitive apps, consider an interstitial notice page.

**Never** rely on substring whitelists, userinfo tricks, ad-hoc regexes, or domain-suffix assumptions. For instance, `https://app.example.com@attacker.example/path` displays the familiar domain before `@`, yet the actual hostname is `attacker.example`.

## 7. URL Validation Edge Cases Easily Bypassed

| Attacker-Supplied Input (Illustrative) | Why It Is Dangerous | Required Check |
| --- | --- | --- |
| `https://app.example.com.attacker.example` | Looks like a matching prefix, different host | Exact URI/host matching per policy |
| `https://app.example.com@attacker.example` | Portion before `@` is userinfo, not host | Never use prefix checks; reject userinfo when unneeded |
| `//attacker.example/path` | Browsers resolve under current scheme to external host | Reject scheme-relative URLs as local paths |
| `\\attacker.example\path` | Some parsers/normalizers treat backslashes like slashes | Never rely on inconsistent parsers; block ambiguous forms |
| `%2F%2Fattacker.example` | Downstream decoding can produce `//` | Block/normalize consistently; avoid double decoding |
| `https://app.example.com/redirect?to=https://attacker.example` | Initial host is valid, target endpoint is a redirector | Audit endpoint behavior; never register redirectors |
| `javascript:alert(1)`, `data:text/html,...` | Not safe HTTP(S) navigation | Allow only permitted schemes or use route IDs |
| `/app/../redirect?to=...` | Dot segments can shift route post-normalization | Normalize paths and check final route |
| `https://аpp.example.com` (Cyrillic lookalike) | Unicode domains cause visual spoofing | Validate verified host identity and restrict homographs |

These values explain flawed filtering mechanics. Final URL resolution depends on browsers, proxies, and frameworks; testing must verify the **actual `Location` and final origin**, not merely compare input strings.

Distinguish **canonicalization for host comparison** from OAuth's **exact `redirect_uri` matching**. The AS should not rewrite or normalize URIs on its own in ways that collapse two distinct `redirect_uri` strings into one accepted value.

## 8. Which Token Security Mechanisms Are Relevant?

| Mechanism | What It Helps Limit | What Still Must Be Checked |
| --- | --- | --- |
| Exact `redirect_uri` registration/matching | Stops AS from sending authorization responses to unregistered callbacks | Registered callback must not be an open redirector |
| Authorization Code + PKCE S256 | Stolen authorization code is hard to exchange without verifier | Client must still protect verifier, check `state` and tokens |
| Session-bound single-use `state` | Mitigates login CSRF and cross-transaction callbacks | Never use raw `state` as redirect target; does not replace allowlists |
| OIDC `nonce` | Binds ID Token to the matching authentication request | Does not stop page redirects or all access-token replay |
| Issuer binding, `iss`/`aud` validation | Mitigates mix-up and wrong-issuer/audience tokens | Keep tokens out of URLs/logs; check exact token type |
| Least-privilege `scope`, `aud`, short-lived tokens | Shrinks blast radius and window if a token leaks | Does not eliminate open redirects |
| DPoP/mTLS sender constraints | Copied tokens are hard to use without keys/certs | Does not save flows where both token and private key leak; does not stop phishing |
| Refresh token rotation/reuse detection | Helps detect reuse of rotated refresh tokens | Protect refresh token storage and revocation mechanisms |
| Keeping tokens out of URLs/logs | Limits leaks via referrers, history, proxies/analytics | Control XSS, CSRF, storage, and token recipients |

**Both JWTs and opaque tokens can leak via open redirects** if an application places token values where they can be forwarded or read. Signed JWTs guarantee integrity and issuer origin; signatures do not keep payloads confidential. Opaque tokens expose no readable claims, yet generally remain valuable bearer secrets.

Never use an **ID Token** as an access token to call APIs. RSs must validate access tokens per the appropriate token type/profile, including issuer, audience, lifetime, permissions, and sender-constraint mechanisms where present.

## 9. Java/Spring Practice: Patterns to Avoid and Patterns to Use

### 9.1. Anti-Pattern: Trusting `returnUrl` from Callback

```java
// UNSAFE. Callers can pick arbitrary external addresses.
@GetMapping("/oauth/callback")
public void callback(HttpServletRequest request, HttpServletResponse response)
        throws IOException {
    String returnUrl = request.getParameter("returnUrl");
    response.sendRedirect(returnUrl);
}
```

This snippet omits OAuth verification completely; it exists purely to show the redirect flaw. Adding "check that `code` is present" does not make the callback safe.

### 9.2. Anti-Pattern: Prefix Check Only

```java
// UNSAFE.
String returnUrl = request.getParameter("returnUrl");
if (returnUrl != null && returnUrl.startsWith("https://app.example.com")) {
    response.sendRedirect(returnUrl);
}
```

`https://app.example.com.attacker.example` passes this check despite not belonging to the system. Likewise, `contains("example.com")` provides zero origin binding.

### 9.3. Recommended Pattern: Return Destination Stored in Verified Transaction

With Spring Security OAuth2 Client / OIDC Client, use the framework's authorization request resolver and authentication success handler, configure a fixed `redirect-uri`, and persist `state`/PKCE in a trusted transaction store. On authentication success, resolve an approved route ID, for example:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;

// Example handler after Spring Security has authenticated successfully.
// approvedRouteKey must come from a login-attempt store bound to state/session
// verified by the framework or a trusted OAuth flow.
public final class ApprovedRouteSuccessHandler
        implements AuthenticationSuccessHandler {

    private final ApprovedRouteLookup routeLookup;

    public ApprovedRouteSuccessHandler(ApprovedRouteLookup routeLookup) {
        this.routeLookup = routeLookup;
    }

    @Override
    public void onAuthenticationSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication
    ) throws IOException {
        String routeKey = routeLookup.consumeApprovedRouteForAuthenticatedAttempt(
            request, authentication
        );
        String internalPath = PostLoginRoutes.resolve(routeKey);
        response.sendRedirect(response.encodeRedirectURL(internalPath));
    }
}

// ApprovedRouteLookup is an application-defined interface retrieving the
// session-bound authenticated transaction, never reading arbitrary queries.
```

This is a **component illustration**, not a complete Spring application: `ApprovedRouteLookup` and the transaction store must be implemented and tested by the application. Integration details vary across Spring Security versions. Ensure `routeKey` is never read from callback queries or modifiable post-authentication; otherwise open redirect can re-emerge at the navigation layer.

## 10. Testing for Open Redirects

Test across **entry point – input value – actual `Location` – final origin – whether sensitive data was transmitted**. The cases below serve both unit/integration tests and authorized security testing.

| Test Case | Safe Expectation |
| --- | --- |
| `next=https://attacker.example` | Rejected or defaulted to a fixed internal route |
| `next=//attacker.example` | No `Location` pointing to external host |
| `next=\\attacker.example\path` | Rejected if parser could treat it as external address |
| `next=https://app.example.com.attacker.example` | Not treated as application host |
| `next=https://app.example.com@attacker.example` | Not treated as application host |
| `next=javascript:...` or `data:...` | Never used as redirect target |
| `next=%2F%2Fattacker.example`, double encoding | Cannot bypass checks after decoding layers |
| `next=/app/../redirect?to=...` | Final route checked post-normalization; never hits redirector |
| Unregistered `redirect_uri` at AS | AS renders local error; never redirects to invalid URI |
| URI with right host but differing path/query from registration | Rejected under exact-matching rules |
| Client callback gets unknown, wrong-session, or reused `state` | Rejected; never exchanges code or creates session |
| Client callback gets `code` plus unlisted `returnUrl` | Never uses arbitrary `returnUrl` to redirect |
| Valid callback | Exchanges code with PKCE, verifies ID Token if OIDC, navigates to stored route |
| Attempting to put a redirect endpoint in registered redirect URI | Never forwards code/token/query to external page |
| Unregistered OIDC `post_logout_redirect_uri` | Logout flow refuses redirect to that URL |
| Frontend parses query/hash to redirect | Script refuses navigating to out-of-policy external origins |

Test across **AS**, **OAuth client**, **frontend**, **reverse proxies**, and logout handlers if present. Testing only the initial `Location` string is insufficient: multi-hop redirects can still lead to external targets.

When simulating OAuth flows, never put real tokens into test URLs, logs, or URL-sharing tools. Use test tenants/environments, test accounts, and least-privilege tokens.

## 11. Responding to Open Redirects Discovered in Auth Flows

1. **Scope the endpoint:** identify which input controls the redirect, trigger conditions, involved client/AS/OP, and whether the endpoint is registered as a `redirect_uri` or `post_logout_redirect_uri`.
2. **Determine potentially exposed data:** `code`, `state`, ID Token, access token, refresh token, cookies, or internal parameters. Inspect query/fragment forwarding, `Referer`, and logs without assuming token leakage automatically.
3. **Block exploitation:** restrict navigation to approved routes/URLs, disable redirector endpoints if needed, and remove risky URIs from OAuth registrations without breaking valid callbacks.
4. **Assess code exchange and token usability:** was PKCE S256 active, had codes expired or been consumed once, are tokens still unexpired, which audience/scopes apply, and did refresh tokens leak?
5. **Revoke per impact:** revoke sessions, grants, refresh tokens, or access tokens via available mechanisms; RSs verifying JWTs offline may not see revocations immediately without supporting controls.
6. **Investigate and monitor:** audit auth/token/API events, alert on anomalous redirects, and watch for token reuse; never copy raw tokens into tickets/chats/logs.
7. **Prevent recurrence:** add tests for ambiguous URIs, exact `redirect_uri` matching, registered URI ownership checks, OAuth config change controls, and code reviews of `sendRedirect`/`location.assign`.

Do not try to merely "hide ugly URLs" by encoding without changing destination selection: browsers or intermediate layers may decode and redirect anyway. Fix the **destination trust policy**.

## 12. Scenario Questions

**Scenario A.** The AS checks only `redirect_uri.startsWith("https://client.example.com")`. Why is this flawed, and does it still need fixing if the client uses PKCE?

**Hint:** A URI under `client.example.com.attacker.example` passes the prefix check; PKCE can restrict exchanging a stolen code yet does not replace exact matching or prevent phishing.

**Scenario B.** Before login, the app reads query `next`, stores it in `state`, and after callback runs `response.sendRedirect(state)`. Why might matching `state` still be insufficient?

**Hint:** `state` may match the transaction, yet the destination value was chosen by the attacker from the start. Bind `state` to the session and store an **approved route** separately from `state`.

**Scenario C.** After login, the backend redirects to an external URL via `302`; the access token lives in a separate `HttpOnly` cookie. Does the token leak immediately via `Location`?

**Hint:** You cannot conclude tokens automatically leak from the redirect alone. Inspect cookie scope, query/fragment, referrer, scripts, redirect chains, and client transmissions. Still, open redirect remains a bug to fix due to phishing and chaining risks.

## 13. Key Takeaways

- **Open redirects** occur when untrusted input dictates redirect destinations—a particular risk in multi-redirect OAuth/OIDC transactions.
- **The AS** must verify `redirect_uri` against registrations with exact matching, never redirecting to invalid URIs and never registering open redirectors as callbacks.
- **The client** must verify `state`/session, PKCE, issuer, and tokens, then redirect users only to **approved destinations**. Fixed route IDs and URL lookup tables cut down mistakes.
- **PKCE, `state`, OIDC `nonce`, JWT/opaque verification, `aud`, and `scope`** protect different layers; none of them fixes open redirects alone.
- **Never put tokens in URLs or logs.** Evaluate the entire redirect chain and URL-processing layers to gauge real token leakage risk.
- On login/logout endpoints, test tricky inputs (`//`, `@`, percent encoding, backslashes, dot segments), frontend redirects, and reverse proxy configs.

**Reference standards:** OAuth 2.0 (RFC 6749); OAuth 2.0 Security Best Current Practice (RFC 9700); Proof Key for Code Exchange – PKCE (RFC 7636); OAuth 2.0 for Native Apps (RFC 8252); OAuth 2.0 Authorization Server Issuer Identification (RFC 9207); OpenID Connect Core 1.0; OpenID Connect RP-Initiated Logout 1.0.
