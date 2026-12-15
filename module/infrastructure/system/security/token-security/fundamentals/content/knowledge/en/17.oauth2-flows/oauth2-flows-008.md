# Redirect URI and exact matching

Suppose the application **shop-web** uses OAuth 2.0 for login and permission to read orders. After the user grants permission, the Authorization Server redirects the browser to an application address, such as **https://app.example.org/oauth/callback**, carrying an **authorization code**. What happens if an attacker can trick the Authorization Server into sending that code to **https://attacker.example/collect** instead of the registered address? The authorization code can leak before the legitimate client ever receives it; controls like PKCE can hinder exchanging the code, but do not make misdirected redirects safe.

A **Redirect URI** is the callback address the Authorization Server uses to return the authorization response to the client through the browser in redirect-based flows. **Exact matching** is the principle of comparing the redirect URI in an authorization request against a **registered, permitted URI for that exact client**, rejecting addresses that are merely "similar," share a partial domain, or match broad wildcards.

This lesson belongs to the **OAuth2 flows** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It situates redirect URIs inside the trust model and token lifecycle: Authorization Code + PKCE, OAuth 2.0/OIDC, issuer/client binding, access tokens and refresh tokens, claims, audience, scope, storage, revocation, and preventing code/token theft or replay.

After this lesson, you will understand the callback security boundary, distinguish URI validation at the authorization endpoint from binding at the token endpoint, know which mismatches must be rejected, handle the native app loopback redirect exception, prevent open redirects/mix-up, and build a test matrix for real systems.

## 1. What problem does the Redirect URI solve?

In the **Authorization Code Flow**, the client does not receive an access token as soon as the user finishes signing in. Instead, the Authorization Server returns a short-lived **authorization code** to the client via the user agent. The Redirect URI specifies **where that code and flow state are delivered**.

| Component | Role | What must be trusted |
|---|---|---|
| **Resource Owner / user** | Interacts for authentication, consent, or authorization policy when required | Login UI and name of the application/resources being authorized |
| **Client / Relying Party** | Starts the flow, creates state/PKCE, receives code at callback, exchanges code for tokens | Callback address controlled by the application itself |
| **Authorization Server (AS)** | Validates client, redirect URI, grant, user/authorization; issues codes/tokens | List of redirect URIs registered per client |
| **Resource Server (RS)** | Receives access tokens to protect APIs | Issuer, audience, lifetime, scope, and resource policy |

Example:

~~~text
Authorization Server: https://auth.example.org
OAuth client_id:      shop-web
Registered redirect:  https://app.example.org/oauth/callback
Resource Server:      https://orders.example.org
Expected audience:    orders-api
~~~

**The Redirect URI is not the token endpoint.** The callback belongs to **shop-web**. The token endpoint belongs to the **Authorization Server**. After receiving the code, shop-web uses the token endpoint to obtain an access token; it must never send the code to the Orders API in place of an access token.

**Nor is the Redirect URI the audience.** An access token's audience normally identifies the Resource Server, such as **orders-api**; the redirect URI identifies where the authorization response returns to the OAuth client. Those two values can be completely different URIs and are never interchangeable.

## 2. Authorization Code + PKCE flow: the URI appears at two points

~~~mermaid
sequenceDiagram
    actor U as User / Browser
    participant C as shop-web / Client
    participant A as Authorization endpoint
    participant T as Token endpoint
    participant R as Orders API
    U->>C: Start OAuth connection
    C->>C: Generate state and PKCE verifier/challenge
    C->>A: Authorization request with registered redirect_uri
    A->>A: Check client_id and exact redirect URI
    A->>U: Authenticate / consent if needed
    U-->>A: Complete
    A-->>U: Redirect to valid callback with code + state
    U->>C: GET /oauth/callback?code=...&state=...
    C->>C: Verify state and flow context
    C->>T: POST authorization_code + code_verifier + redirect_uri
    T->>T: Verify code, client, redirect binding, PKCE, single-use
    T-->>C: Access token and other tokens when permitted
    C->>R: Bearer access token for orders-api
    R-->>C: Result after verifying issuer/audience/scope/policy
~~~

In this flow, **the callback binding must be protected twice**:

1. **At the authorization endpoint:** before sending the authorization response, the AS confirms the `redirect_uri` in the request is **an exact entry in that `client_id`'s allowlist**.
2. **At the token endpoint:** when the code is exchanged for tokens, the AS verifies the code is bound to the **client** and the **exact `redirect_uri` used in the authorization request**, alongside PKCE and code state.

If the Authorization Server checks the redirect URI only in step 1 without binding the code to client/URI at exchange, attackers can exploit inconsistent exchange paths. If it checks only at the token endpoint after already redirecting the code to an attacker-controlled address, the temporary secret has already been leaked.

**PKCE and exact matching complement each other; neither replaces the other.** Exact matching restricts which destination can receive the authorization response. PKCE proves the party exchanging the code holds the **`code_verifier`** matching the initial request's challenge.

## 3. What does exact matching actually compare?

An Authorization Server should maintain an explicit set of **registered redirect URIs per OAuth client**. Upon receiving `redirect_uri`, it must match against the registered set using **exact URI string comparison** as required by OAuth security best current practice (**RFC 9700**), rather than prefix matching, suffix matching, broad wildcards, or substring domain checks.

Per **RFC 6749**, when the full redirect URI is registered, comparing the URI in the authorization request uses **simple string comparison**. Modern security guidance tightens full-URI registration/matching, with a controlled exception for **native app loopback redirects** covered below.

Suppose **shop-web** registered only:

~~~text
https://app.example.org/oauth/callback
~~~

| Requested URI | Accepted? | Why? |
|---|---|---|
| **https://app.example.org/oauth/callback** | **Yes** | Matches the registered URI |
| **https://app.example.org/oauth/callback/** | **No** | Extra trailing slash |
| **https://app.example.org/oauth/callback2** | **No** | Matches path prefix only |
| **https://app.example.org/oauth/callback?next=/orders** | **No** | Adds unregistered query string |
| **https://app.example.org/oauth/callback#done** | **No** | Redirect URIs containing fragments are invalid for OAuth registration |
| **http://app.example.org/oauth/callback** | **No** | Different scheme; HTTP is insecure for normal web callbacks |
| **https://login.app.example.org/oauth/callback** | **No** | Different host |
| **https://app.example.org.evil.example/oauth/callback** | **No** | Attacker-controlled host |
| **https://APP.example.org/oauth/callback** | **No** | Does not match the registered string, even if URI parsers treat hostnames case-insensitively |
| **https://app.example.org:443/oauth/callback** | **No** | Explicit port differs from the registered string |
| **https://app.example.org/oauth/callback%2F** | **No** | Different URI string; never auto-decode/normalize and accept |

This comparison applies to the **URI value after decoding the HTTP parameter transport layer**. For instance, `redirect_uri=https%3A%2F%2Fapp.example.org%2Foauth%2Fcallback` in the authorization request query decodes to URI value **https://app.example.org/oauth/callback**. **Never** compare the raw percent-encoded form/query parameter directly against the registered URI string; conversely, **never** arbitrarily normalize URI contents after extracting the parameter value.

**The policy should be easy to explain: if the URI is not in the client's exact list, reject it.** Whether a browser might ultimately reach the same page via DNS, secondary redirects, or HTTP normalization **does not make an unregistered URI registered**.

## 4. Redirect URI registration: configuration is the root of trust

Illustrative logical configuration on the Authorization Server:

~~~yaml
oauthClients:
  shop-web:
    allowedRedirectUris:
      - https://app.example.org/oauth/callback
      - https://admin.example.org/auth/return
    allowedGrantTypes:
      - authorization_code
    requirePkceS256: true
~~~

This is only an **illustrative model**, not a specific vendor's config format. With **two redirect URIs** in the allowlist, the client can pick either of the **two exact registered spellings** and cannot add a third via query parameters.

Key rules:

- Redirect URIs must be managed as **OAuth client configuration**, not browser-supplied data.
- For web apps, register **HTTPS URIs** on domains controlled by the application; avoid unprotected endpoints or open redirects.
- URIs must be **absolute URIs** and **must not contain fragments** per core OAuth rules.
- Each environment (**production/staging/development**) should have separate appropriate redirect configs; never allow production clients to redirect to localhost or test machines by default.
- Avoid patterns like **https://*.example.org/** or **https://app.example.org/** that grant blanket access to arbitrary paths/queries.
- Never rely on host substring checks like **`endsWith("example.org")`**; **example.org.attacker.test** or lookalike domains can bypass careless checks.

### What if a client has multiple valid callbacks?

A client can register **multiple explicit URIs**, provided the app and AS support them. Selecting the callback for an authorization request must stay bound to **that exact OAuth transaction**, never mixing in a random redirect URI from another request.

If a URI is unregistered, **never auto-add it to the allowlist just because the client asked**. Modifying client registration is an administrative operation or authenticated registration flow subject to ownership/authorization checks and auditing.

### Never use redirect URIs as an arbitrary tenant-selection mechanism

In multi-tenant applications, instead of letting clients send **https://{tenant}.example.org/callback** with wildcards, explicitly register the permitted callbacks or use a single fixed system callback and look up the tenant from protected **transaction state**. The tenant receiving the outcome must be tied to the OAuth session and tenant authentication, not an unverified caller string.

## 5. Complete authorization request: client, callback, state, and PKCE

Minimal illustrative HTTP request:

~~~http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fapp.example.org%2Foauth%2Fcallback&scope=orders%3Aread&state=<opaque-random-state>&code_challenge=<base64url-S256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.org
~~~

The AS must validate `client_id`, the registered URI, response type/flow, requested scopes, and policy constraints. With PKCE, `code_challenge` is sent in the authorization request while its matching secret `code_verifier` remains with the client until code exchange. With OIDC, the request carries profile-required parameters such as `openid` in scope and `nonce` where appropriate.

`state` is generated by the client to link the response to the initiating transaction. Use an unpredictable random value bound to the browser/session/transaction, verify it before using the code, and accept it once only per policy. `state` does not replace exact redirect validation or PKCE.

### How must the AS handle an invalid callback?

If `redirect_uri` in the authorization request is **missing when required, malformed, mismatched with the client, or unverifiable**, the Authorization Server must **never redirect the browser to that URI**—not even to report an OAuth error. RFC 6749 explicitly prohibits redirecting to an unverified URI when the client identifier or redirect URI is invalid.

Instead, the AS should render an error page on the **Authorization Server itself** or deny the request without leaking authorization codes, state, or user data to untrusted URLs.

Never generate a response like:

~~~text
302 Location: <unverified-redirect-uri>?error=invalid_request
~~~

Even when "only sending an error," redirecting to arbitrary destinations turns the AS into an **open redirector**, enabling phishing and leaking attached parameters.

## 6. Receiving the callback: the client must also check state and transaction

Suppose the AS validates the URI and redirects properly to:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.org/oauth/callback?code=<one-time-code>&state=<original-state>
~~~

Upon reaching the callback, the client **must not treat the presence of a code as a successful login**. Essential steps:

1. Locate the **previously initiated OAuth transaction** in the exact browser/session and verify `state` matches.
2. Distinguish a **valid authorization response** from unexpected requests, error responses, already-used states, or expired transactions.
3. Confirm the active AS/issuer per configuration and appropriate **authorization server mix-up** defenses.
4. Retrieve the transaction's exact **`code_verifier`**, never reusing a random verifier from another request.
5. Send the code to the **exact issuer's token endpoint**, with client authentication, redirect URI binding, and PKCE per profile.
6. Establish the login session only after validating the **token response** and verifying identity claims per OIDC if this is a login flow.

**`state` is not the place to store access tokens or refresh tokens.** If the application needs to return users to a specific page after login, store a **relative return path** in server-side session state keyed by `state`, and validate the internal path before redirecting. Never redirect blindly to an arbitrary `returnUrl=https://...` parameter.

### OIDC: `nonce` and ID tokens are not access tokens

In OIDC, the **ID token** proves authentication outcomes to the **client**. The client must verify issuer, audience containing `client_id`, signature, expiry, and flow constraints including **`nonce` when required**. An ID token is not a Bearer access token for the Orders API; the API needs its own access token with the right audience.

`state` protects the link between the authorization response and the transaction; `nonce` protects specific ID token/OIDC flow requirements. Never treat them as two names for the same security check.

## 7. Token endpoint: `redirect_uri` is part of the code binding

After the callback, the client sends the token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fapp.example.org%2Foauth%2Fcallback&client_id=shop-web&code_verifier=<original-verifier>
~~~

This illustrates a **public client**; confidential clients must authenticate via their AS-registered method. RFC 6749 specifies that if `redirect_uri` was included in the authorization request, the token request must also include `redirect_uri` and its value must be **identical** to the original value. The AS must bind the code to the **client** it was issued to, and reject expired, already-used, or revoked codes.

Illustrative bindings in authorization code state:

~~~text
code_id:           code-example-81
client_id:         shop-web
redirect_uri:      https://app.example.org/oauth/callback
code_challenge:    <S256 challenge>
scope:             orders:read
approved_resource: orders-api
expires_at:        <short-lived timestamp>
consumed:          false
~~~

This state is an architectural illustration; in practice the AS may store or protect it differently. At code exchange, the AS must verify **exact client + exact redirect URI + exact PKCE verifier + valid single-use code**, not merely check whether the code looks syntactically valid.

### Example mismatch at the token endpoint

Authorization request used:

~~~text
https://app.example.org/oauth/callback
~~~

Token request sends:

~~~text
https://app.example.org/oauth/callback/
~~~

The two strings are not identical. Because the initial URI was the first value, the token endpoint must **reject the code exchange** per redirect URI binding—never strip the trailing slash to "help the client out."

**An authorization code is a short-lived, single-use credential.** PKCE reduces the risk of exchanging stolen codes, but does not permit extending lifetimes, reusing codes, or bypassing URI bindings.

## 8. Exact matching does not prevent open redirects inside the callback

Suppose the AS allows only the callback:

~~~text
https://app.example.org/oauth/callback
~~~

Yet the app's callback endpoint runs logic like:

~~~text
GET /oauth/callback?code=...&state=...&next=https://attacker.example
=> HTTP 302 Location: https://attacker.example?code=...
~~~

That is an **open redirect on the client**. Even though the AS redirected cleanly to the registered URI, application logic **forwards the code or session data** to the attacker's address.

Do not rely solely on the AS's redirect configuration: the client must harden its **callback handler**. Rules:

- The callback only receives and processes the OAuth response; **never forward query parameters containing `code`/`state`** to arbitrary domains.
- Never construct `Location` headers from unvalidated `next`, `returnTo`, `continue`, or `redirect` values.
- For post-login navigation, allow only **vetted relative paths** or URLs in an ultra-strict allowlist, **never carrying codes/state/tokens along**.
- Strip `code`/`state` from the browser URL once safely processed, keeping them out of analytics, session replay, referrers, or error logs.
- Minimize third-party scripts on the callback and set an appropriate `Referrer-Policy` such as `no-referrer` where needed to block leaking code/state URLs.
- Avoid displaying errors by printing the entire callback URL, authorization code, state, or tokens into the DOM.

**Exact matching validates where the AS is permitted to return responses; it cannot stop a buggy callback from forwarding data onward.** Hardening the callback is the client's responsibility.

## 9. Why are prefix, subdomain, or wildcard matching dangerous?

Several anti-patterns:

~~~text
requestedRedirect.startsWith("https://app.example.org")
requestedRedirect.includes("example.org")
requestedRedirect.endsWith("example.org")
registeredPattern = "https://*.example.org/*"
~~~

These checks open distinct vulnerabilities:

| Flawed check | Confusable value | Problem |
|---|---|---|
| **`startsWith(https://app.example.org)`** | `https://app.example.org.attacker.example/collect` | Completely different domain sharing only a string prefix |
| **Substring contains `example.org`** | `https://example.org.attacker.example/cb` | String contains the domain name, yet host is unowned |
| **Allow any subdomain** | `https://abandoned.example.org/cb` | Subdomain may be less protected or taken over |
| **Allow any path on same host** | `https://app.example.org/open-redirect?next=...` | Expands surface to unintended endpoints |
| **Auto-strip trailing slash** | `/oauth/callback` vs. `/oauth/callback/` | AS accepts an unregistered value |
| **Match after arbitrary normalization** | Path encoding, dots, query variants | Proxy/server normalizers may interpret URIs differently |
| **Allow HTTP instead of HTTPS** | `http://app.example.org/oauth/callback` | Eavesdropping/tampering risk in transit |

Never assume **"an address that looks like a valid URL"** suffices. Compare against the **client's registered values**, never deriving trust from `Host`, `Origin`, `Referer`, or domain names embedded in query parameters.

### Distinguishing the request URI from the post-redirect HTTP request

When the AS redirects to a registered callback that already includes a query parameter:

~~~text
Registered URI:
https://app.example.org/oauth/callback?channel=web

Authorization response:
https://app.example.org/oauth/callback?channel=web&code=<code>&state=<state>
~~~

**Do not compare the entire post-redirect callback request URL against the registered URI** and reject it just because `code`/`state` were appended; those are valid response parameters added by the AS per the response mode. Exact matching at the AS compares the **client-requested `redirect_uri`** against registered URIs **before** appending response parameters. The client parses the callback per flow and verifies `state`/`code`, never treating added response parameters as a registration mismatch.

## 10. Native apps: loopback port exceptions must be tightly scoped

Native apps have a special constraint: they may run an HTTP listener on the device's **loopback interface** using an **OS-assigned ephemeral port**. **OAuth 2.0 for Native Apps (RFC 8252)** and OAuth security guidance allow a **port-only exception** for native **loopback IP redirect URIs**.

For instance, an app registers a loopback redirect URI and picks a random port at runtime:

~~~text
Registered native callback:
http://127.0.0.1:38120/oauth2/callback

Actual callback at runtime:
http://127.0.0.1:52341/oauth2/callback
~~~

Under a native loopback profile permitting dynamic ports, the AS may allow **differences in port**, while **scheme, loopback host literal, path, and other components must still conform strictly**. Some systems store a placeholder port rather than a fixed port; exact representation depends on the AS/profile.

Crucial caveats:

- This exception applies **solely to native app loopback redirects** per profile—**never as a port wildcard for production web apps**.
- Use **loopback IP literals** such as `127.0.0.1` or `[::1]`; RFC 8252 advises against `localhost` to avoid name-resolution dependencies.
- Allowing **dynamic ports** never permits arbitrary hosts, unfamiliar subdomains, arbitrary paths, or external network IPs.
- Native apps still require **Authorization Code + PKCE** and must protect state/code/verifier.
- Loopback HTTP is an exception because traffic stays on the local loopback interface, **not permission to use plain HTTP over the Internet**.

### Custom URI schemes and claimed HTTPS

Native apps may register private-use URI schemes or use **claimed HTTPS redirects** where supported by the OS. Custom schemes risk another app on the device registering the same scheme and intercepting redirects, making PKCE and app-identity verification critical. Claimed HTTPS provides OS-enforced domain-to-app association, provided domain ownership is properly configured and verified.

**Never grant the loopback exception to any redirect URI containing the substring `localhost` or `127.0.0.1`.** Parse the URI host properly and verify the permitted client type/profile.

## 11. Reverse proxies, HTTPS termination, and callback URLs in practice

Applications behind a load balancer or reverse proxy often see internal requests arriving as **http://service:8080**, while users hit **https://app.example.org**. If a framework builds `redirect_uri` from the internal request URL, the AS will reject it for failing registration matching. This is a common config bug and **must never be "fixed" by loosening AS matching**.

Safe design:

1. Register a **stable public HTTPS callback URI** at the AS.
2. Configure the OAuth client to use that explicit public callback URI or governed base URL.
3. Trust **`Forwarded` / `X-Forwarded-Host` / `X-Forwarded-Proto`** headers only when set by trusted proxies under explicit app policy.
4. Never let external Internet callers inject `Host`/`Forwarded` headers to control `redirect_uri` or `Location` responses.
5. For multi-domain/tenant setups, maintain explicit allowlists mapped to verified clients/tenants.

Pseudocode for a client that never builds callbacks from raw request headers:

~~~text
beginOAuthLogin(session):
    flow = createOneTimeTransaction(state, pkceVerifier)
    redirectUri = configuredPublicCallbackForClient("shop-web")

    authorizationUrl = buildAuthorizationRequest(
        trustedAuthorizationEndpoint,
        clientId = "shop-web",
        redirectUri = redirectUri,
        state = flow.state,
        codeChallenge = S256(flow.pkceVerifier)
    )
    persistTransactionBoundToSession(flow, redirectUri)
    redirectBrowser(authorizationUrl)

onOAuthCallback(request, session):
    flow = requireMatchingUnusedState(request.state, session)
    tokens = exchangeCodeAtTrustedTokenEndpoint(
        code = request.code,
        clientId = "shop-web",
        redirectUri = flow.redirectUri,
        codeVerifier = flow.pkceVerifier
    )
    validateTokenResponseForExpectedIssuerAndClient(tokens)
    completeSessionWithoutExposingCodeOrTokens()
~~~

This is **architectural pseudocode**, not a drop-in OAuth library. Notice the client preserves **`redirectUri` bound to the original transaction**, rather than reconstructing it from the incoming callback URL which a proxy might rewrite or a caller might manipulate.

## 12. Multiple Authorization Servers and mix-up risk

An application may let users log in through multiple OpenID Providers/Authorization Servers. When it does, checking only redirect URI and state can still fail if the client misidentifies the **issuer** of an authorization response.

**Authorization server mix-up** happens when a client confuses a response/grant from one AS with another, potentially sending the code or sensitive credentials to the wrong token endpoint if session and issuer tracking are weak.

Essential controls:

- Each OAuth transaction records the **expected Authorization Server/issuer**, its token endpoint, and matching client config.
- On callback, the client calls only **the token endpoint belonging to the transaction's chosen issuer**, never reading URL parameters from untrusted queries.
- Apply profile-supported mix-up defenses, such as **issuer identification in the authorization response (RFC 9207)** or an equivalent mechanism, validating the issuer strictly.
- With OIDC, validate the **ID token's issuer**, client audience, and flow-specific bindings.
- Consider **distinct redirect URIs** per AS when required by architecture/profile or when response issuer identification is unavailable; shared callbacks demand strict session context tracking.

An authorization code issued by Issuer A **must never be sent to Issuer B's token endpoint**. Encrypting or signing tokens afterward cannot undo a token request sent to the wrong party, which can leak the code and client credentials.

## 13. Which checks belong on the AS vs. the client?

### At the Authorization Server

| Checkpoint | Required action | What to avoid |
|---|---|---|
| **Client registration** | Maintain exact callback allowlist per client | Letting callers register URIs dynamically without governance/auth |
| **Authorization request** | Verify client, redirect URI, flow, scope, and PKCE per profile | Prefix/wildcard matching, redirecting to unregistered URIs |
| **Authorization response** | Send code/state only to validated callback | Redirecting codes/errors to untrusted URLs |
| **Token request** | Code matches client/redirect/PKCE, unexpired, single-use | Accepting differently normalized URIs, exchanging codes multiple times |
| **Token issuance** | Access token carries right issuer, audience, scope, lifetime | Issuing privileges directly from request inputs without grant checks |

### At the OAuth client

| Checkpoint | Required action | What to avoid |
|---|---|---|
| **Flow initiation** | Use configured redirect URI; generate per-transaction state/PKCE | Building URIs from untrusted `Host`/`next` |
| **Callback** | Verify state, issuer/mix-up, active flow, code/error | Accepting unexpected callbacks and creating sessions |
| **Code exchange** | Send code to the right issuer's token endpoint using original `redirect_uri`/verifier | Sending code to wrong AS or dropping PKCE |
| **Post-login navigation** | Vetted relative return paths; strip secrets from browser URL | Open redirects or leaking code/state to unfamiliar domains |
| **Token storage** | Protect access/refresh/ID tokens; never log credentials | Putting tokens in analytics, URLs, local debug, or tickets |

**Checking both sides is not redundant.** The AS governs where responses go and code-exchange validity; the client protects its session and response handling. The Resource Server then verifies the access token after issuance.

## 14. Java: exact matching at the Authorization Server

Java example illustrating the **exact string comparison principle**:

~~~java
import java.util.Set;

public final class RedirectUriCheck {
    private static final Set<String> ALLOWED_FOR_SHOP_WEB = Set.of(
            "https://app.example.org/oauth/callback",
            "https://admin.example.org/auth/return"
    );

    public static boolean isRegistered(String clientId, String redirectUri) {
        if (!"shop-web".equals(clientId) || redirectUri == null) {
            return false;
        }
        return ALLOWED_FOR_SHOP_WEB.contains(redirectUri);
    }
}
~~~

The example intentionally uses a fixed URI set and implicit `String.equals` via `Set.contains`. **Never** use `startsWith`, `contains`, wildcard regexes, URI normalization, or host-only checks. In real systems, registered URIs must be managed in a trusted client registry, validated as fragment-free absolute URIs at registration, and paired with security-profile checks, native loopback exceptions, PKCE, and code bindings; this snippet **does not replace a compliant Authorization Server**.

### Test cases for the Java example

~~~text
isRegistered("shop-web", "https://app.example.org/oauth/callback")
=> true

isRegistered("shop-web", "https://app.example.org/oauth/callback/")
=> false

isRegistered("shop-web", "https://app.example.org.evil.example/callback")
=> false

isRegistered("other-client", "https://app.example.org/oauth/callback")
=> false
~~~

**Never build an entire OAuth authorization server from scratch** around a URI check function. Maintained libraries and frameworks are needed to enforce grants/clients, PKCE, issuer, code state, client authentication, threat-model controls, and current profile requirements.

## 15. Common anti-patterns

1. **Wildcard redirect URIs:** accepting arbitrary paths/subdomains allows any endpoint with an open redirect or hijacked subdomain to receive codes.
2. **Prefix matching:** `https://app.example.org.evil.example` passes because it starts with the legitimate host string.
3. **Client self-declares redirect URI on every request:** turns untrusted caller input into trust configuration.
4. **Skipping `redirect_uri` binding at the token endpoint:** codes can be exchanged under a URI context differing from the original transaction.
5. **Relying solely on `state`:** `state` can match even if the redirect URI sent it elsewhere; PKCE/`state` never justify skipping exact matching.
6. **Omitting PKCE:** intercepted codes become easier to exchange, especially for public clients.
7. **Using HTTP for production web callbacks:** codes/tokens travel unencrypted; native loopback exceptions do not apply.
8. **Open redirect in the callback:** receives the code at the registered URI, then forwards code/state elsewhere.
9. **Trusting caller `Forwarded`/`Host` headers:** lets external callers control generated callback URLs.
10. **Shared callback across multiple ASes without issuer binding:** risks mix-up and sending codes to the wrong token endpoint.
11. **Allowing arbitrary extra query params in `redirect_uri`:** clients stuff caller-chosen `next`/tenant/url values into the callback, breaking exact registration and exposing codes.
12. **Confusing the authorization request URI with the post-redirect callback URL:** comparing the URI after the AS appends `code`/`state` triggers spurious errors or prompts relaxing matching rules.
13. **Leaking code/state into logs and analytics:** raw callback URLs recorded in access logs, tracing, session replay, or `Referer`.
14. **Accepting ID tokens as access tokens:** wrong purpose; APIs must verify token type and audience independently of the redirect flow.

## 16. Redirect URI security test matrix

| Test case | Expected result |
|---|---|
| Authorization request uses exact registered URI | Passes redirect validation; proceeds to flow checks |
| URI omitted when required by profile/registration | Reject; do not redirect to an unverified URI |
| URI not in client's registered list | Reject and never send code/error to that URI |
| Client B requests Client A's registered URI | Reject because allowlist binds to `client_id` |
| Valid URI with altered trailing slash | Reject |
| Hostname matches prefix yet belongs to a different domain | Reject |
| Same host with unregistered path or extra query | Reject |
| Scheme downgraded from HTTPS to HTTP | Reject for web clients |
| URI contains a fragment | Reject per OAuth redirect URI rules |
| URI adds unregistered explicit default port | Reject |
| URI contains percent-encoding variants or altered normalization | Never normalize and accept; compare exact URI value |
| Native loopback URI varies ephemeral port per supported profile | Accept **port difference only** per exception |
| Web redirect URI varies port dynamically | Reject unless that exact value is registered |
| Valid authorization code, but token request sends different `redirect_uri` | Reject code exchange |
| Already-exchanged code submitted again | Reject replay |
| Code matches URI but PKCE verifier is wrong | Reject |
| Client callback receives unknown or already-used `state` | Do not create session; reject response |
| Client callback open-redirects to an arbitrary domain | Never forward code/state/token to another domain |
| Authorization request picks Issuer A, callback processed as Issuer B | Reject/block mix-up |
| Proxy rewrite makes client build `http://internal:8080` callback | Fix public callback configuration; **never** relax AS |
| Callback URL appears in logs with code/state | Redact/omit secrets; telemetry tests find no raw code/state |
| Authorization response appends code and state to registered URI | Client parses response params cleanly without failing registration |
| Valid callback exchanges code for Orders API access token | RS still checks issuer, audience, scope, expiry, and resource rights |

For negative tests, verify **no authorization code is dispatched to the wrong URI**, **no tokens are issued from invalid codes**, and **no API data is returned**. Use test domains/credentials in authorized environments; never redirect real users to out-of-scope addresses during testing.

## 17. Design and operations checklist

1. **Registration:** Does every OAuth client have an explicit redirect URI allowlist with no wildcards or prefixes?
2. **Ownership:** Are callback domains/paths governed and hardened against open redirects?
3. **HTTPS:** Do web callbacks enforce HTTPS, with native app exceptions handled strictly under RFC 8252?
4. **Exact matching:** Does the AS compare exact URI strings after decoding HTTP parameter transport without arbitrary normalization?
5. **Client binding:** Is the callback tied to the exact `client_id`, and does the token endpoint bind the code to that client?
6. **Redirect binding:** When the authorization request includes `redirect_uri`, does the token request send the **exact identical value**?
7. **PKCE:** Does the Authorization Code Flow enforce PKCE (prefer `S256`), keeping `code_verifier` secret and matching the challenge?
8. **`state`:** Does the client create an unpredictable `state` bound to the transaction/session and validate the response?
9. **OIDC:** Are `nonce`/ID token checks kept distinct from `state`, access tokens, and API audiences?
10. **Mix-up:** With multiple ASes, does the client bind issuer/token endpoint per transaction with anti-mix-up controls?
11. **Reverse proxy:** Is the public callback URI pinned or derived solely from trusted proxy headers rather than caller-supplied `Host`?
12. **Post-login:** Are arbitrary `next`/`returnTo` parameters prevented from forwarding code/state or creating open redirects?
13. **Token issuance:** Are codes short-lived, single-use, validated for PKCE/client/redirect, and access tokens scoped to exact issuer/audience/scope?
14. **Observability:** Do gateways, callbacks, AS, APM, and analytics avoid logging raw codes, states, and tokens?
15. **Incident response:** If a callback is compromised or codes/tokens leak, can you block redirects, revoke grants/tokens, and audit copies?
16. **Tests:** Have wrong URIs, encoding variants, native ports, wrong issuers, wrong PKCE, code replay, and open redirects been tested?

## 18. Self-assessment questions

**1. What is the Redirect URI used for in the Authorization Code Flow?** It is the permitted callback address where the Authorization Server sends the authorization response (typically `code` and `state`) back to the client via the browser.

**2. Why can't you validate with `startsWith("https://app.example.org")`?** Because a URI with host **app.example.org.attacker.example** shares the exact same string prefix yet belongs to a different domain; only exact matching against registered URIs prevents this.

**3. If an app registers `/oauth/callback`, may it use `/oauth/callback/`?** No, under exact matching; the trailing slash makes the URI string differ from the registered value.

**4. Is a URI encoded as `https%3A%2F%2F...` in an authorization request a different URI?** No. That encoding is just HTTP parameter transport. The AS extracts the `redirect_uri` value and matches that URI string against registration, rather than comparing raw percent-encoded queries.

**5. What should the AS do if `redirect_uri` is invalid?** Reject the request and **never redirect the user to an unverified URI**, even to return an OAuth error.

**6. Does PKCE replace exact redirect URI matching?** No. Exact matching protects where the response is delivered; PKCE binds code exchange to the verifier. Both remain essential alongside client/issuer/state controls.

**7. Why must the token endpoint know which `redirect_uri` was originally used?** To verify the code is exchanged in the exact callback/client context in which it was issued; when `redirect_uri` appeared in the authorization request, the token request must send the identical value per RFC 6749.

**8. May dynamic ports be permitted for all `localhost` callbacks?** No. The dynamic port exception applies strictly to **native loopback IP redirects** per profile—not port wildcards for production web apps or arbitrary hostnames.

**9. If the AS redirects correctly, is it safe for the callback itself to have an open redirect?** No. The client could forward `code`/`state` to an unintended domain; callback logic and post-login navigation must be hardened.

**10. After the callback receives a code, must the Resource Server still verify access tokens?** Yes. The client exchanges the code at the AS; the Resource Server verifies the access token's issuer, audience, expiry, scope, and resource permissions.

**Key takeaway:** **The Redirect URI is the security boundary governing where authorization responses are sent; exact matching forces the AS to return responses only to registered callbacks of the exact client.** Authorization Code + PKCE still needs **`state`, code binding, token endpoint verification, and issuer validation**, while the client must prevent **open redirects, code leakage, and mix-up**. Dynamic port exceptions apply strictly to native loopback redirects per profile. Once an access token is issued, **the Resource Server remains responsible for verifying the token and enforcing per-resource authorization**; a valid callback never proves API permissions on its own.
