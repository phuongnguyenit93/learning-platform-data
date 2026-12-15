# Redirect URI validation

## 1. Opening scenario: one wrong character can send an authorization code to the wrong place

An order management web application uses **OAuth 2.0 Authorization Code + PKCE**. The authorization server (AS) has registered the application's official callback:

```text
https://client.example.com/oauth/callback
```

When a user signs in and approves access, the AS sends the browser back to the callback with a short-lived **authorization code**. However, if the AS checks only by prefix, an attacker can supply:

```text
https://client.example.com.evil.invalid/oauth/callback
```

This string **starts with** `https://client.example.com`, yet the actual host is `client.example.com.evil.invalid`, not `client.example.com`. Without exact validation, the AS could send the authorization response somewhere unauthorized by the client.

Similarly, loose matching on path, port, scheme, query, or URI encodings can turn a legitimate callback into an **open redirect, authorization code leakage, login CSRF, or authorization response injection**. PKCE reduces the risk of redeeming an intercepted code, but **never justifies skipping redirect URI validation**.

> **Core rule:** The authorization server must confirm a **redirect URI that is registered and permitted for that exact OAuth client** before sending an authorization response. Under the OAuth 2.0 Security Best Current Practice, the standard rule is **exact string matching**, with a defined exception for **the port of loopback redirect URIs in native apps**. Never relax this to "same domain," "same prefix," wildcards, or permissive regexes.

This lesson belongs to the **Authorization Code** chapter in the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The topic connects directly to authorization servers, OAuth 2.0/OIDC, PKCE, JWT/opaque access tokens, scopes, audiences, the token issuance–verification–storage–revocation lifecycle, and reducing credential theft or replay.

## 2. Learning objectives

After this lesson, you will be able to:

1. Distinguish **registered redirect URI**, **requested redirect URI**, **effective redirect URI**, callback endpoints, and post-login internal navigation targets.
2. Explain why **exact matching** is safer than prefix/subdomain/wildcard matching, and when native apps have a loopback port exception.
3. Inspect URI structure: scheme, authority, host, port, path, query, fragment, userinfo, and encoding.
4. State the rule **never redirect errors to an unverified URI**.
5. Explain how the AS binds the authorization code to the client, PKCE challenge, and redirect URI, then checks them at the token endpoint.
6. Distinguish redirect URI validation at the AS from `state`/issuer/nonce checks at the OAuth/OIDC client.
7. Identify open redirects, callback CSRF, mix-up, URI parsing differentials, and URL-encoding flaws.
8. Outline a validator and production-like test matrix for web, SPA, BFF, and native apps.

## 3. Reviewing the Authorization Code flow and where redirect URI sits

The four core OAuth 2.0 roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity able to delegate access to protected resources | Order management user |
| **OAuth client** | Initiates authorization requests and exchanges codes for tokens | `orders-web` |
| **Authorization server (AS)** | Checks client, grant, redirect, PKCE, user/consent/policy; issues codes and tokens | `auth.example.com` |
| **Resource server (RS)** | Validates access tokens and API permissions | Orders API |

The **Redirect URI** is the address to which the **AS returns the user agent to the OAuth client** after interaction at the authorization endpoint. It is neither the URI the client calls to obtain refresh tokens nor the access token's audience.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Select sign in / connect
    C->>B: Redirect to authorization endpoint
    B->>AS: GET /authorize?client_id=...&redirect_uri=...&code_challenge=...
    AS->>AS: Validate client and registered redirect_uri
    AS->>U: Authentication / consent if needed
    U-->>AS: Complete interaction
    AS-->>B: 302 Location: validated_callback?code=...&state=...
    B->>C: Callback with authorization code
    C->>C: Verify state, issuer, and transaction
    C->>AS: POST /token: code + code_verifier (+ client auth if needed)
    AS->>AS: Check code, client, redirect URI binding, PKCE
    AS-->>C: Access token with matching audience/scope
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Verify token, audience, lifetime, and resource permissions
    RS-->>C: Result if authorized
```

In this flow:

- **At the authorization endpoint**, the AS checks whether the **response destination** belongs to the client's registered list.
- **At the callback**, the client checks that the **result belongs to the exact transaction and issuer**.
- **At the token endpoint**, the AS checks that the **code is redeemed only by the right client and satisfies code bindings**.
- **At the resource server**, the API checks the **access token**, never relying on redirect URIs to decide record permissions.

These four checks **do not replace one another**.

## 4. Three URI concepts that are easily confused

### 4.1. Registered redirect URI

A URI registered by the client with the AS through a trusted administrative process, e.g.:

```text
client_id = orders-web

registered_redirect_uris = [
  "https://client.example.com/oauth/callback",
  "https://client.example.com/account/connect/callback"
]
```

The AS stores this configuration in a **trusted client registry**. A client may register multiple valid redirect URIs if policy allows; having multiple URIs **does not mean** any arbitrary URI on the same origin is allowed.

### 4.2. Requested redirect URI

The URI specified by the client in the authorization request:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fclient.example.com%2Foauth%2Fcallback&state=<random_state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

Once the HTTP query is parsed per protocol, the `redirect_uri` value is:

```text
https://client.example.com/oauth/callback
```

**Requested** does not mean **trusted**: the AS must look up `orders-web`'s registration and match against it.

### 4.3. Effective / validated redirect URI

The URI the AS **has verified as valid** for delivering the response. For standard web clients, this URI must match a registered redirect URI verbatim under modern policy.

### 4.4. Post-login return URLs are not OAuth redirect URIs

For example, after a valid callback finishes, the application wants to send the user to:

```text
/orders/123
/dashboard
/settings
```

These paths are **in-app navigation**, not dynamic OAuth redirect URIs. Never do:

```text
redirect_uri=https://client.example.com/orders/123
redirect_uri=https://client.example.com/dashboard
redirect_uri=https://client.example.com/settings
```

just to remember which page the user was viewing.

A safer solution:

1. Use **one stable registered callback**.
2. Generate a random `state` bound to the authorization transaction.
3. Store the **validated relative return path** keyed by `state` in a trusted session store.
4. After processing callback, `state`, tokens, and session, navigate to the policy-approved internal path.

If using `return_to`, `next`, or `continue`, never accept arbitrary external URLs; otherwise you create an open redirect in the application itself.

## 5. URI structure: understand before matching

A typical HTTP(S) URI:

```text
https://client.example.com:443/oauth/callback?flow=connect#section
  |             |          |       |            |          |
scheme         host       port    path         query     fragment
```

Relevant components:

| Component | Example | Control |
| --- | --- | --- |
| Scheme | `https` | Production web redirects normally require HTTPS; never downgrade to HTTP |
| Authority / host | `client.example.com` | Never allow prefix/suffix matching or unapproved subdomain wildcards |
| Port | `443` or registered port | Distinguish ports via exact matching; specific exception for native loopback |
| Path | `/oauth/callback` | Must match registered path, not just host |
| Query | `?flow=connect` | If part of the registered URI, preserve verbatim during matching |
| Fragment | `#section` | OAuth redirect endpoint URIs **must not contain fragments** |
| Userinfo | `user@host` | Must not appear in callbacks; prevents host confusion and credentials in URLs |

In an HTTP request to the AS, the `redirect_uri` string is typically **percent-encoded as a query/form parameter value**. The AS must parse the outer HTTP parameter layer **exactly once**, then compare the resulting URI against the registered string.

### 5.1. URI parameter encoding vs. URI content are two separate layers

Suppose the registered callback includes a static query:

```text
https://client.example.com/oauth/callback?flow=connect
```

When placed inside the outer query of the authorization endpoint, this value becomes:

```text
redirect_uri=https%3A%2F%2Fclient.example.com%2Foauth%2Fcallback%3Fflow%3Dconnect
```

The AS parses the **outer request parameter** into the inner URI before comparing. Never decode `%252F` into `/` repeatedly, or apply different decode/normalization passes between validation and building the `Location` header.

**Warning:** "Exact string matching" does not mean comparing the **raw percent-encoded bytes of the outer authorization URL** against the registered URI. Compare the **redirect URI parameter value parsed exactly once** per HTTP/protocol rules—not a subsequently normalized or reconstructed variant.

### 5.2. Never assume similar URIs are equivalent

The pairs below differ under exact matching:

| URI A | URI B | Should they be assumed equivalent? |
| --- | --- | --- |
| `https://app.example/cb` | `https://app.example/cb/` | **No** — path differs |
| `https://app.example/cb` | `https://app.example/CB` | **No** — path case differs |
| `https://app.example/cb` | `https://app.example:443/cb` | **No** — strings differ, even if default port is network-equivalent |
| `https://app.example/cb` | `http://app.example/cb` | **No** — scheme differs, TLS downgrade |
| `https://app.example/cb` | `https://app.example/cb?x=1` | **No** — query differs |
| `https://app.example/a%2Fb` | `https://app.example/a/b` | **No** — encoding/path differs |
| `https://app.example/cb` | `https://sub.app.example/cb` | **No** — host differs |
| `https://app.example/cb` | `https://app.example.evil.invalid/cb` | **No** — host differs |

Two URIs may behave similarly in **how a browser sends requests** yet are not equivalent as **registered redirect URIs** under exact matching. Most vulnerabilities arise from developers trying to be "helpful" by trimming trailing slashes, lowercasing paths, or stripping default ports.

## 6. Registration and exact-matching principles

### 6.1. Accepting redirect URIs during client registration

For web apps/SPAs/BFFs, a secure policy typically:

1. Allows only **absolute URIs** with valid syntax.
2. Requires **HTTPS** for production web redirects.
3. Forbids fragments.
4. Forbids userinfo or ambiguous hosts.
5. Rejects wildcards, regexes, relative schemes, or hostless URLs.
6. Verifies **ownership/control** of the redirect URI during client registration, especially for third-party clients.
7. Checks that the domain/host is controlled by the client owner and not prone to subdomain takeover.
8. Limits URI count, length, and registry edit permissions; callback updates must be controlled administrative actions.
9. Clearly separates **web redirects**, **native loopback**, **private-use custom schemes**, and **claimed HTTPS/app links**.
10. Enforces stricter profiles (OIDC/FAPI/financial apps) when applicable.

Note that **registering a redirect URI** does not approve the entire origin. If an open redirect endpoint exists on the registered domain, the AS and client must still evaluate that risk.

### 6.2. Matching at the authorization endpoint

Mental flow:

```text
requestedClientId
  -> look up trusted client registration
requestedRedirectUri
  -> parse once per protocol
  -> validate structure/constraints
  -> exact-match against that client's registered URIs
  -> lock in validatedRedirectUri
  -> only then proceed to login/consent and send authorization response
```

**Never** use:

```javascript
// Wrong: same prefix does not mean same host or same path.
redirectUri.startsWith("https://client.example.com");

// Wrong: any subdomain works, including hijacked subdomains.
redirectUri.endsWith(".example.com");

// Wrong: matching host allows any arbitrary callback path.
new URL(redirectUri).hostname === "client.example.com";
```

**Use** exact string membership against the client's registered URI list after proper request parsing and redirect-type checks:

```text
if registeredRedirectUrisFor(clientId).contains(requestedRedirectUriValue):
    VALID
else:
    INVALID
```

This is the rule for **standard web redirects**; **native loopback port** handling is a separate exception described later.

### 6.3. Why never use wildcards?

A flawed policy:

```text
allowed_redirect_uri = https://*.example.com/*
```

Can route authorization responses to:

- A subdomain controlled by another partner or tenant.
- A subdomain pointing to a third-party service via CNAME.
- A legacy hostname vulnerable to subdomain takeover.
- An endpoint hosting an open redirect or user-supplied JavaScript.
- A staging/development environment with weaker controls than production.

**TLS alone does not prove a host belongs to the right OAuth client.** A lookalike domain or another subdomain can have a valid HTTPS certificate and still not be a registered redirect URI.

## 7. Validate redirect URI **before redirecting errors too**

An easily missed rule: the AS must protect not only **success redirects**, but also **error redirects**.

Suppose an attacker sends:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fevil.invalid%2Fcollect&scope=orders%3Aread HTTP/1.1
Host: auth.example.com
```

When the AS sees the URI is not in registration, it **must never return**:

```http
HTTP/1.1 302 Found
Location: https://evil.invalid/collect?error=invalid_request
```

Even without a code, redirecting to an untrusted target is an **open redirect**. It can also convince users that the AS endorsed navigating to the attacker's site and interact dangerously with other login/consent flows.

### 7.1. Proper response when the URI is untrusted

- Reject the authorization request.
- Render an error message **on the AS origin** or another AS-controlled safe channel.
- Never reflect the unverified URI into the `Location` header.
- Never send authorization codes, access tokens, ID tokens, or state/credentials to that URI.
- Log required audit metadata **without logging raw credentials or sensitive URLs**.

If the client ID does not exist or registration cannot be resolved, the AS **cannot** use the request-supplied `redirect_uri` to report the error either.

### 7.2. When the URI is valid but permission is denied

Once the AS has verified a valid redirect URI, the user may deny consent:

```http
HTTP/1.1 302 Found
Location: https://client.example.com/oauth/callback?error=access_denied&state=<original_state>
Cache-Control: no-store
```

This is an **authorization error response** sent to a valid callback. The client must still verify `state` before acting on the error or login. Response parameters must be properly encoded to avoid header injection or query confusion.

### 7.3. HTTP status and error display

OAuth defines error codes such as `invalid_request`, `unauthorized_client`, `access_denied`, and `invalid_scope`. Yet **not every error is sent via redirect**. Invalid redirect URIs must be handled locally at the AS without sending the browser to that URI; the exact HTTP status/error page depends on profile and implementation.

Do not expose another client's registration details or internal failure reasons that aid enumeration. A generic error page with a request ID is usually enough for the user; internal audits can record `redirect_uri_mismatch`.

## 8. Redirect URIs must belong to the exact client

If the AS serves multiple clients:

```text
Client A: orders-web
  https://client.example.com/oauth/callback

Client B: partner-portal
  https://partner.example.org/oauth/callback
```

The AS must never keep a **system-wide callback allowlist** and check only whether the URI belongs to *some* client. It must check:

```text
(request.client_id, request.redirect_uri)
   belongs to the exact client registration and flow
```

That Client B owns a valid URI does not permit Client A to route responses to B's URI.

### 8.1. Client ID is an identifier, not a secret

In browser-based SPAs, `client_id` regularly appears in URLs and **is not secret**. Knowing a valid client's `client_id` grants no right to route that client's authorization code to another URI.

The AS must verify the client registration alongside the redirect URI; at the token endpoint, confidential clients also require client authentication, while public clients require PKCE and policy bindings.

### 8.2. Never take redirect URIs from caller-supplied headers

Anti-patterns:

```text
redirect = request.headers["Referer"]
redirect = request.headers["Origin"]
redirect = request.headers["Host"] + "/callback"
redirect = request.query["return_to"]
```

None of these **replace a registered redirect URI**. `Host`, `X-Forwarded-Host`, and `Forwarded` can also be spoofed unless strictly controlled by trusted proxies.

For an AS behind a reverse proxy, public URLs should be configured from a **trusted issuer/endpoint config** rather than assembled from arbitrary forwarded headers.

## 9. Binding the redirect URI to the authorization code and token endpoint

Validation at the authorization endpoint alone is not enough. The authorization code must store or cryptographically bind critical constraints:

- Which **client** owns the code.
- Which **callback URI** was selected and verified.
- Which PKCE **code challenge and method** were used.
- Which **scopes/resources and subject/grant** were approved.
- Which **issuer/AS** issued it.
- Lifetime, **unused/used** state, and other protections.

When the client brings the code to the token endpoint, the AS must verify all those bindings.

### 9.1. Authorization request

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fclient.example.com%2Foauth%2Fcallback&state=<state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

The AS verifies:

```text
client_id = orders-web
redirect_uri = https://client.example.com/oauth/callback
PKCE challenge = <challenge>
granted scopes = orders:read
```

and issues an authorization code carrying those bindings.

### 9.2. Token request

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-web&code=<authorization_code>&redirect_uri=https%3A%2F%2Fclient.example.com%2Foauth%2Fcallback&code_verifier=<verifier>
```

Per RFC 6749, if `redirect_uri` was present in the authorization request, `redirect_uri` in the token request **must also be present and match verbatim** the value used when the code was issued. Modern profiles may impose stricter requirements, so clients should send consistent URIs across both steps.

The AS must check **code → client → redirect URI → PKCE verifier** per grant conditions, never checking only the token request URI while ignoring what was bound to the code.

### 9.3. Why re-verify at the token endpoint?

An intercepted or misrouted code must never become "a code usable at any callback or client." Bindings reduce the risk of:

- Client B redeeming a code issued to Client A.
- Using a code from one URI flow in a different URI flow.
- Injecting a code from another transaction into a callback.
- Redeeming a code without the bound PKCE verifier.
- Reusing an already-consumed code.

**PKCE does not replace redirect matching.** PKCE stops someone who only grabbed the code from redeeming it without the verifier, yet the AS must still protect redirect destinations and code bindings. Dropping redirect matching because "PKCE is enabled" breaks security boundaries.

### 9.4. When the client omits `redirect_uri`

RFC 6749 allows omitting `redirect_uri` in certain cases when a registered URI is unambiguous, though exact requirements depend on AS/profile. Never automatically pick **the first URI in the list** if a client registered multiple callbacks without an explicit rule.

A simple, auditable policy for web clients is **requiring the client to send the exact `redirect_uri` in the authorization request** and resend the same value at the token endpoint. If a profile permits omission, the AS must resolve a valid registered URI and protect its binding accordingly.

## 10. PKCE, state, nonce, and issuer: complementary defense layers

### 10.1. PKCE protects the code exchange

With Authorization Code + PKCE (RFC 7636):

```text
code_verifier = random string generated by client
code_challenge = BASE64URL(SHA256(ASCII(code_verifier))) without padding

/authorize receives code_challenge and method=S256
/token receives authorization_code + code_verifier
AS recomputes and matches before issuing tokens
```

PKCE reduces authorization code interception risk. Yet if the AS sends an authorization response to an unregistered URI, **OAuth's communication boundary is already breached**. Never use PKCE as an excuse to allow wildcard or prefix redirect URIs.

### 10.2. State protects the callback transaction

The OAuth client should generate an unpredictable `state`, store it bound to the browser/session/authorization transaction, and match it on callback. If the response `state` mismatches, the client must reject without exchanging the code or creating a session.

`state` mitigates **callback CSRF, login CSRF, and authorization response injection**. However, `state` **does not prove the AS validated the redirect URI properly**. Both are needed.

### 10.3. Nonce in OIDC

OIDC includes `nonce` to bind the ID token to the authentication request when used/required by profile. The OIDC client checks `nonce` after validating the ID token.

**Never** equate:

- Redirect URI: **where** the AS sends the authorization response.
- State: **which** client transaction receives the response.
- PKCE: **who holds the verifier** to exchange the authorization code.
- Issuer: **which AS** issued the outcome.
- Nonce: **which authentication request** the ID token belongs to.

### 10.4. Issuer prevents AS mix-up

Clients supporting multiple authorization servers must bind the transaction to the **selected issuer before redirecting**, and can verify the issuer in the authorization response per RFC 9207 when supported by the AS.

Never take `token_endpoint` from a user-supplied callback/issuer query without comparing against trusted metadata. A valid client redirect URI **does not automatically prevent all AS mix-up attacks**.

## 11. URI anomalies that can defeat validators

### 11.1. Host prefix/suffix

```text
Registered:
  https://client.example.com/callback

Must reject:
  https://client.example.com.evil.invalid/callback
  https://evil-client.example.com/callback
  https://client-example.com/callback
```

Prefix string comparisons are a classic bug. Standard host parsers help inspect structure yet **do not replace exact membership**.

### 11.2. Userinfo and the `@` character

```text
https://client.example.com@evil.invalid/callback
```

A casual reader sees `client.example.com`, yet in URI syntax the portion before `@` is **userinfo**, and the actual host is `evil.invalid`.

Registered redirect URIs must omit userinfo and be strictly checked. However, **do not just block `@`** as a makeshift defense: many encoding/parsing variants exist. Use a trusted parser **and** exact matching.

### 11.3. Path prefix and traversal

```text
Registered:
  https://client.example.com/callback

Must reject:
  https://client.example.com/callback/next
  https://client.example.com/callback.evil
  https://client.example.com/callback/../redirect
  https://client.example.com/%63allback
```

Servers and frameworks may normalize paths, decode percent-encodings, or resolve dot segments differently. Validation and redirect response construction must never rely on **two different URI interpretations**.

### 11.4. Scheme and downgrade

```text
Registered:
  https://client.example.com/callback

Never accept silently:
  http://client.example.com/callback
```

Switching HTTPS to HTTP exposes codes/`state` to network eavesdropping or tampering and breaks the TLS boundary. Some **native loopback redirects** are permitted to use HTTP over loopback, yet **that is not a general exception for web clients**.

### 11.5. Port and default port

```text
https://client.example.com/callback
https://client.example.com:443/callback
https://client.example.com:8443/callback
```

Even though port 443 is the HTTPS default at the transport layer, **the registered strings differ** under exact matching. Do not strip or alter ports to "help users" unless specified by profile.

### 11.6. Query string and parameter order

```text
https://client.example.com/callback?a=1&b=2
https://client.example.com/callback?b=2&a=1
```

An application may process both parameters identically, yet **these are two distinct URI strings**. Never reorder query parameters or strip extra parameters to force a registration match.

If a registered URI already carries a query:

```text
https://client.example.com/callback?flow=connect
```

the authorization server must append response parameters like `code` and `state` by building a valid URL that preserves the original query without overwriting or duplicating parameters and breaking the callback. **Registering URIs without queries unless genuinely needed** is simpler.

### 11.7. Fragment

```text
https://client.example.com/callback#access_token=...
```

Registered redirect endpoint URIs **must not include fragments**. Although OAuth response modes may place fragments in **authorization responses** in some legacy flows, that is **not** a reason to register a callback URI that already contains a fragment.

In modern Authorization Code flows, clients normally receive `code` in query parameters or another supported response mode, never issuing access tokens directly via fragments like legacy implicit flow.

### 11.8. Unicode and IDNA

Unicode domains have IDNA/Punycode representations; Unicode strings also have multiple normalization forms. If one component matches strings without IDNA handling while browsers resolve hosts differently, a **parser differential** emerges.

Safe design:

- Set a clear registration policy, preferring controlled ASCII/canonical hosts.
- Verify host ownership upon registration.
- **Store the chosen form consistently** in the registry; never normalize a requested URI into a different string right before matching.
- Test Unicode, punycode, casing, encoded dots, and edge cases against your real parser/stack.
- Never treat visually lookalike characters as proof two hostnames share an origin.

### 11.9. Double decoding and percent encoding

Example:

```text
/callback
/%63allback
/%2563allback
```

These may resolve to the same path after varying numbers of decoding passes, yet must never be **decoded multiple times and treated as equivalent**. Outer query decoding and URI component decoding are two distinct layers.

A dangerous anti-pattern:

```text
validRedirect = normalize(decode(decode(requestedUri)))
sendLocation  = requestedUri
```

The AS validates a transformed URI yet redirects using the raw original string, creating semantic drift. Exact matching on the properly parsed value, using that same `validatedRedirectUri` variable for the response, prevents this class of bug.

## 12. Native applications: conditional loopback port exception

Not all clients are web applications. **Native apps** use the system browser/external user-agent with distinct redirect URI types per RFC 8252.

### 12.1. Loopback interface redirect

A native app can open a local HTTP listener on the loopback interface to receive the callback:

```text
http://127.0.0.1:51723/oauth/callback
http://[::1]:51723/oauth/callback
```

The **port** may be dynamically assigned by the OS each time the app launches. Therefore, **RFC 8252 permits the AS to accept varying requested ports for native app loopback IP redirect URIs**; OAuth Security BCP treats this as a **specific exception** to exact matching.

Policy example:

```text
Registered/native loopback callback:
  http://127.0.0.1/oauth/callback

Requested redirect:
  http://127.0.0.1:51723/oauth/callback

Accept under native-loopback profile if:
  - client is registered as a native app with loopback redirect;
  - scheme/loopback IP and path/query match registration;
  - only PORT is allowed to vary;
  - all other checks, PKCE, and client/grant are valid.
```

Never turn this exception into "native apps may pick any host." Reject:

```text
http://evil.invalid:51723/oauth/callback
http://192.168.1.10:51723/oauth/callback
http://localhost.attacker.invalid:51723/oauth/callback
```

merely because they carry a similar port.

### 12.2. Loopback IP literals vs. `localhost`

RFC 8252 advises preferring **loopback IP literals** such as `127.0.0.1` or `[::1]` over the hostname `localhost` because `localhost` resolution can vary across environments. Depending on AS/profile, `localhost` may be explicitly configured, yet **never generalize the exception to any hostname containing the word `localhost`**.

Native apps should:

1. Pick an available port on the genuine loopback interface.
2. Start the listener before navigating to the AS.
3. Send the redirect URI with the chosen port.
4. Accept callbacks strictly on the loopback interface, protecting the transaction.
5. Verify `state`, PKCE, issuer, and code.
6. Shut down the listener once finished or upon timeout.

**A dynamic port is not a security secret.** PKCE and transaction validation remain essential to defend against code interception or callback injection.

### 12.3. Private-use URI schemes

A native app may register a private-use scheme:

```text
com.example.orders:/oauth2redirect
```

Verify strictly per profile/registration and platform guidelines. Private-use URI schemes carry the risk of **another app registering the same scheme or intercepting callbacks** depending on OS; PKCE is a critical mitigation yet cannot guarantee full safety on a compromised device.

Never grant wildcards like:

```text
com.example.orders:*
```

or accept an arbitrary private-use scheme simply because the client claims a corporate-looking scheme name.

### 12.4. Claimed HTTPS / App Links / Universal Links

Some native apps use HTTPS URIs bound by the OS to the application via domain ownership verification:

```text
https://app.example.com/oauth/callback
```

The AS must still check the registered URI and client. The OS must be configured to verify the domain/app association. Never treat **claimed HTTPS** as permission for any HTTPS callback requested by the client.

### 12.5. Rules table by client type

| Client | Typical callback | Primary checks | Exception |
| --- | --- | --- | --- |
| Confidential web app / BFF | `https://client.example.com/callback` | Exact registered URI, HTTPS, code/PKCE | Never relax |
| Public SPA | `https://spa.example.com/callback` | Exact URI, state, PKCE S256 | Never relax |
| Native loopback IPv4 | `http://127.0.0.1:port/callback` | IP literal + path/query per registration, PKCE | **Dynamic port** per RFC 8252 |
| Native loopback IPv6 | `http://[::1]:port/callback` | IP literal + path/query, PKCE | **Dynamic port** per RFC 8252 |
| Native private scheme | `com.example.app:/callback` | Registered scheme/URI, external user-agent, PKCE | No default wildcard |
| Native claimed HTTPS | `https://app.example.com/callback` | Exact URI + OS domain association | Never accept other hosts |

**Never apply the native-loopback port exception to web `https://client.example.com:port/...`**, even if developers want to run multiple dev servers. Dev/test callbacks should be explicitly registered under separate client/environment configurations.

## 13. Web SPA, BFF, and OIDC: how do callbacks differ?

### 13.1. Public SPA client

In an SPA running entirely in the browser:

- Client is a **public client**; never treat JS-embedded secrets as trusted credentials.
- Use **Authorization Code + PKCE S256**.
- HTTPS redirect URI matching exact registered origin/path.
- Client checks `state` and issuer on callback.
- Token requests from the browser may need AS CORS support, yet **CORS does not authenticate the client**.
- Protect access/refresh tokens against XSS, storage risks, and use rotation/sender-constraining if RTs are issued.

The AS must not accept dynamic `redirect_uri` values just because an SPA deploys across many subdomains. Register controlled URIs explicitly and manage client registrations per environment.

### 13.2. Backend-for-Frontend

A BFF can keep OAuth tokens server-side. The browser receives a BFF-controlled **session cookie**, never directly receiving OAuth refresh tokens.

Flow:

```text
Browser -> BFF (start login)
BFF -> browser redirect -> AS /authorize
AS -> browser -> BFF callback with code + state
BFF verify state/issuer -> AS /token (code + PKCE/client auth)
AS -> BFF access token, refresh token if issued
BFF keeps OAuth credentials server-side
Browser -> BFF via HttpOnly Secure session cookie
```

The BFF callback must also have an exact registered URI with matching scheme/host/path. The backend must not construct `redirect_uri` from a caller-set `X-Forwarded-Host` header and trust it.

**CSP, CSRF, `HttpOnly`, `Secure`, `SameSite`, and session fixation protections** remain vital because a BFF protects one layer without stopping XSS from acting inside a valid session.

### 13.3. OIDC client

In OpenID Connect, the client can receive an **ID token** at the token endpoint after the Authorization Code flow. The ID token usually has `aud` containing the OAuth client ID, along with `iss`, `sub`, `exp`, and `nonce`/`auth_time` rules depending on the flow.

**The redirect URI remains the client's callback URI**, not the Orders API audience. Do not confuse them:

```text
OIDC ID token audience -> client ID
OAuth access token audience -> resource server/API
OAuth redirect URI -> where client receives authorization response
```

OIDC mandates registering/validating redirect URIs per OIDC Core. A secure profile enforces OIDC rules—typically exact matching—without relaxing into wildcards. OIDC implicit/hybrid flows have different response modes, yet **never make unregistered URIs valid**.

### 13.4. Multiple authorization servers

If an app supports Google/enterprise IdPs/ASs by contract:

- Each issuer has trusted metadata and authorization/token endpoints.
- Callback transactions must record the **selected issuer**.
- Verify `state` and authorization response issuer (e.g., RFC 9207 when supported).
- Never take issuer/token endpoints from a caller-controlled `?issuer=...` query without binding.
- Use **separate redirect URIs per AS** by design if needed to mitigate mix-up.
- Every callback URI must exist in the corresponding client registration at each AS.

A valid client callback URI does not prevent AS mix-up if the client mistakenly exchanges the code at another issuer's token endpoint.

## 14. URL builders, encoding, and safe query parsing

### 14.1. Never concatenate URLs arbitrarily

A dangerous example:

```javascript
const url = "/authorize?client_id=" + clientId
  + "&redirect_uri=" + redirectUri
  + "&state=" + state;
```

If values contain `&`, `?`, `#`, or unencoded percent signs, the request can be misparsed. That affects which `redirect_uri` the AS sees and can cause **parameter pollution**.

Browser construction example:

```javascript
// Example building an authorization URL; omits transaction store and full OAuth client.
const authorizationUrl = new URL("https://auth.example.com/authorize");

authorizationUrl.searchParams.set("response_type", "code");
authorizationUrl.searchParams.set("client_id", "orders-spa");
authorizationUrl.searchParams.set(
  "redirect_uri",
  "https://client.example.com/oauth/callback"
);
authorizationUrl.searchParams.set("scope", "orders:read");
authorizationUrl.searchParams.set("state", stateFromSecureTransaction);
authorizationUrl.searchParams.set("code_challenge", pkceChallenge);
authorizationUrl.searchParams.set("code_challenge_method", "S256");

// Use the properly encoded URL to navigate the browser.
// Never log the full URL if it contains sensitive state/transaction data.
```

**Example limitations:** `stateFromSecureTransaction` and `pkceChallenge` must already be validly generated/persisted. The client must take the authorization endpoint from a trusted issuer/configuration, never from an arbitrary request parameter.

### 14.2. Duplicate `redirect_uri` parameters

A request carrying two values:

```text
redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback
&redirect_uri=https%3A%2F%2Fevil.invalid%2Fcollect
```

can be parsed differently by proxies and frameworks: taking first, last, concatenating, or producing an array. If the AS validates the first value yet uses the second to construct `Location`, the code goes to the wrong destination.

Safe policy is to **reject requests with duplicate or ambiguous `redirect_uri` parameters** instead of picking arbitrarily. With PAR/JAR, also prevent conflicts between inner request object values and outer parameters per profile.

### 14.3. Single-pass HTTP parameter parsing

Correct handling:

```text
Outer authorization request encoded:
  redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback

Framework parses query parameter:
  "https://client.example.com/callback"

AS compares EXACT against trusted registry:
  "https://client.example.com/callback"

AS uses that exact validated URI as the Location base.
```

Incorrect handling:

```text
AS parses query
  -> decodes a second time
  -> strips slash or lowercases path
  -> compares with allowed URI
  -> redirects using the raw unnormalized original value
```

Test directly against your **runtime's actual URI/query parser** (Java Servlet, reverse proxy, HTTP library). Apply canonicalization at registration time if needed, never turning runtime exact comparison into equivalence guesswork.

## 15. Java example: exact redirect URI validator for web clients

The snippet below illustrates **only the HTTPS callback validation check for web clients**. It **does not** handle the native loopback exception and **is not** a complete OAuth AS.

```java
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Map;
import java.util.Set;

public final class WebRedirectUriValidator {

    private final Map<String, Set<String>> redirectUrisByClient;

    public WebRedirectUriValidator(
            Map<String, Set<String>> trustedRegistrations) {
        this.redirectUrisByClient = Map.copyOf(trustedRegistrations);
    }

    /**
     * requestedRedirectUri is the HTTP parameter value parsed by the framework
     * exactly once; NOT the percent-encoded outer query string.
     */
    public boolean isAllowed(String clientId, String requestedRedirectUri) {
        if (clientId == null || requestedRedirectUri == null) {
            return false;
        }

        Set<String> registered = redirectUrisByClient.get(clientId);
        if (registered == null || !registered.contains(requestedRedirectUri)) {
            return false;
        }

        try {
            URI uri = new URI(requestedRedirectUri);

            // Illustrative constraint for web client HTTPS callbacks.
            if (!uri.isAbsolute()
                    || !"https".equals(uri.getScheme())
                    || uri.getHost() == null
                    || uri.getRawAuthority() == null
                    || uri.getRawUserInfo() != null
                    || uri.getRawFragment() != null) {
                return false;
            }

            return true;
        } catch (URISyntaxException ex) {
            return false;
        }
    }
}
```

Example usage with a trusted registry:

```java
import java.util.Map;
import java.util.Set;

var validator = new WebRedirectUriValidator(Map.of(
    "orders-web", Set.of(
        "https://client.example.com/oauth/callback",
        "https://client.example.com/account/connect/callback"
    )
));

boolean valid = validator.isAllowed(
    "orders-web",
    "https://client.example.com/oauth/callback"
); // true

boolean invalidHost = validator.isAllowed(
    "orders-web",
    "https://client.example.com.evil.invalid/oauth/callback"
); // false

boolean invalidSlash = validator.isAllowed(
    "orders-web",
    "https://client.example.com/oauth/callback/"
); // false
```

**These are two standalone snippets:** the `var` example illustrates code inside an appropriate Java method; it is not top-level file syntax. In real implementations, place it inside a class/test/method.

### 15.1. Key limitations of the illustrative validator

- The registry in the example is a static `Map`; production must query a **trusted client registry** with secure registration, administration, and input validation.
- `Map.copyOf` does not make nested `Set`s immutable deep copies if a caller later mutates mutable sets. In production, copy or ensure registry data is immutable.
- It **does not** support native loopback, claimed HTTPS app links, or private-use schemes; each needs its **own profile**.
- It does not enforce HTTP parameter count/length limits, duplicate keys, Unicode/IDNA policies, registration ownership, TLS downgrade at proxies, or logging hygiene.
- It does not issue codes, authenticate users/clients, check `state`/PKCE, handle OAuth error responses, or sign JWTs.
- It does not handle absent `redirect_uri` when permitted by spec/profile, nor guarantee the real callback has no open redirect.
- Structural checks **after** exact membership are defense-in-depth; registered URIs must also be validated at registration time.
- HTTPS-only is a **web production** policy, not blindly imposed on every native app.

**Never call `URI.normalize()`, `toLowerCase()`, a second `URLDecoder.decode()`, or strip port 443 before calling `contains`.** Those operations alter the semantics of exact comparison.

### 15.2. Native loopback needs a separate validator

Separate pseudocode:

```text
function validateNativeLoopback(clientRegistration, requestedUri):
    require clientRegistration.type == NATIVE
    require clientRegistration.loopbackRedirectAllowed

    u = parseUriStrictly(requestedUri)
    require scheme == "http"
    require host literal == registered loopback IP (127.0.0.1 or [::1])
    require valid requested TCP port
    require no userinfo and no fragment
    require path, query and remaining components match registration
    # Only PORT may vary per RFC 8252.
    require registration belongs to exact client
    return validatedUri
```

**Never** use `uri.getHost().endsWith("localhost")` or ignore the entire authority. Check IPv4/IPv6 literals explicitly, normalize IP syntax per policy, block non-loopback addresses, and prevent username/host encoding tricks.

## 16. Authorization endpoint processing sequence at the AS

A secure AS must validate redirects very early, before emitting any authorization response or creating an authorization session that could return to an untrusted URI.

```mermaid
flowchart TD
    A["Authorization request arrives at AS"] --> B{"Valid registered client_id?"}
    B -- "No" --> E1["Safe error at AS origin"]
    B -- "Yes" --> C{"redirect_uri matches registration and client profile?"}
    C -- "No" --> E1
    C -- "Yes" --> D["Lock in validatedRedirectUri"]
    D --> F{"Valid response_type, PKCE, scope/resource?"}
    F -- "No" --> G["OAuth error to validated callback when profile permits"]
    F -- "Yes" --> H["User auth / consent per policy"]
    H --> I{"Approved?"}
    I -- "No" --> G
    I -- "Yes" --> J["Issue short-lived code, bind client/redirect/PKCE"]
    J --> K["Redirect to validated callback with code/state"]
```

### 16.1. AS-side pseudocode

```text
function handleAuthorizationRequest(httpRequest):
    parsed = parseAndLimitHttpAuthorizationRequest(httpRequest)
    if parsed.hasDuplicateOrAmbiguousRedirectUri:
        return safeLocalErrorPage()

    client = trustedClientRegistry.find(parsed.clientId)
    if client missing:
        return safeLocalErrorPage()

    effectiveRedirect = validateAndResolveRegisteredRedirect(
        client = client,
        requested = parsed.redirectUri,
        clientProfile = client.type
    )

    if effectiveRedirect invalid:
        return safeLocalErrorPage()  # NEVER redirect to requested URI

    if not allowedResponseType(client, parsed.responseType):
        return oauthErrorTo(effectiveRedirect, "unauthorized_client")

    if not validPkceAndOtherRequestParameters(parsed, client):
        return oauthErrorTo(effectiveRedirect, "invalid_request")

    approved = authenticateAndAuthorizeUserIfNeeded(
        client, parsed.scope, parsed.resource, consentPolicy()
    )

    if not approved:
        return oauthErrorTo(effectiveRedirect, "access_denied")

    code = issueShortLivedSingleUseCode(
        clientId = client.id,
        boundRedirectUri = effectiveRedirect,
        pkceChallenge = parsed.codeChallenge,
        pkceMethod = parsed.codeChallengeMethod,
        subject = approved.subject,
        grantedScopes = approved.scopes,
        approvedResource = approved.resource,
        issuer = trustedIssuer
    )

    return buildOAuthRedirectResponse(
        validatedRedirect = effectiveRedirect,
        code = code,
        state = parsed.state
    )
```

This is **educational pseudocode**, not production-ready. Production requires full OAuth/OIDC error handling, session CSRF, consent, login, risk/MFA, PAR/JAR, auditing, expiry/replay, HTTP response modes, atomicity, and multi-issuer config.

**Never pass `parsed.redirectUri` directly into the Location builder after validating a separate variable.** Always use the exact verified `effectiveRedirect` to prevent validation-to-use mismatches.

### 16.2. Token endpoint must continue verifying

```text
function redeemAuthorizationCode(tokenRequest):
    client = authenticateOrValidateClient(tokenRequest)
    codeRecord = loadSingleUseCode(tokenRequest.code)

    reject if code missing, expired or consumed
    reject if codeRecord.clientId != client.id
    reject if redirect_uri does not satisfy codeRecord.boundRedirect rules
    reject if codeRecord.pkceChallenge does not match verifier
    reject if grant/client/policy no longer permits issuance as applicable

    mark code consumed atomically
    issue least-privilege access token with correct audience and scopes
```

Each step protects a separate boundary. Never skip client binding because the redirect matched, or skip PKCE because the client has an HTTPS callback.

## 17. PAR and JAR: URIs must still be verified

**Pushed Authorization Requests (PAR, RFC 9126)** allow the client to push the authorization request to the AS PAR endpoint and then use a short-lived `request_uri` when redirecting the browser to the authorization endpoint.

**JWT-Secured Authorization Request (JAR, RFC 9101)** protects the request via a signed JWT request object per profile.

Both improve front-channel integrity and brevity, yet:

1. The AS must still validate **client registration and redirect URI** inside the pushed/signed payload.
2. PAR's `request_uri` is neither an OAuth redirect URI nor an access token.
3. Never let an outer `redirect_uri` outside the request object/on the front channel **override** the verified inner value in violation of profile.
4. The token endpoint must still verify code/PKCE/client/redirect bindings.
5. The client callback must still verify `state`/issuer and token permissions.
6. PAR/JAR may require lifetimes, anti-replay, audience/issuer checks on the request object, and dedicated endpoint protections.

### 17.1. PAR example

```text
Client -> AS /par:
  response_type=code
  client_id=orders-web
  redirect_uri=https://client.example.com/oauth/callback
  scope=orders:read
  code_challenge=...
  state=...

AS -> Client:
  request_uri=urn:ietf:params:oauth:request_uri:<opaque_reference>

Client -> Browser -> AS /authorize:
  client_id=orders-web
  request_uri=<opaque_reference>
```

The AS must track which client and request this reference URI belongs to, and whether it is valid and unexpired. The fact that the AS issued the reference URI **does not allow callbacks to become arbitrarily dynamic**.

### 17.2. JAR and conflicting parameters

If a signed request object contains:

```json
{
  "client_id": "orders-web",
  "redirect_uri": "https://client.example.com/oauth/callback",
  "response_type": "code"
}
```

while an outer parameter sends `redirect_uri=https://evil.invalid/collect`, the AS must handle it **per JAR/profile rules** and never pick the broader value. The robust rule is never allowing unprotected outer data to override verified fields inside the request object.

## 18. Open redirect on the client: AS exact matching alone is not enough

Suppose the AS redirects only to the registered callback:

```text
https://client.example.com/oauth/callback
```

Yet the application's callback supports:

```text
/callback?next=https://evil.invalid/
```

and after receiving the code, the application redirects the browser to `next` while **preserving the query/code** or copying URLs. This can leak authorization codes or session state.

### 18.1. Specific callback flaws

- Treating `next`/`returnUrl` as any arbitrary external URL.
- Sending the entire `window.location.href` to analytics.
- Forwarding `?code=...&state=...` intact to another route or domain.
- Creating a session before verifying `state`/issuer and the PKCE transaction.
- Allowing XSS on the callback to read/steal codes, verifiers, or tokens in browser context.
- Recording authorization codes in proxy/app access logs with long retention.
- Letting a client-side router alter/canonicalize the path before the code is processed.
- Allowing internal redirects to user-controlled paths that subsequently turn into external redirects.

### 18.2. Callback design to reduce risk

1. Callback has a specific, exact-registered URI.
2. Verify `state` and transaction against the **exact session**.
3. Verify issuer per profile when needed.
4. Exchange the code with PKCE at the right token endpoint.
5. Never log codes, verifiers, access tokens, or full callback URLs.
6. Remove/minimize code presence in browser history after safe processing (e.g., clean redirect or History API per architecture).
7. Navigate only to a **validated relative path** after login finishes.
8. Configure appropriate CSP, `Referrer-Policy`, output encoding, and CSRF/session controls.

**OAuth `redirect_uri` validation at the AS** and **open redirect prevention at the client** must go hand in hand. One layer does not prove the other is secure.

## 19. BFF/gateway behind a reverse proxy: the `Host` header trap

A real-world flaw in apps deployed behind ingress:

```text
public URL: https://app.example.com/oauth/callback

backend receives:
  Host: internal-service:8080
  X-Forwarded-Host: app.example.com
  X-Forwarded-Proto: https
```

If an app builds its redirect URI from `request.getHeader("Host")` or `X-Forwarded-Host` without a trust boundary, callers can manipulate the host/protocol used in authorization requests.

Consequences:

- Unpredictable `redirect_uri_mismatch` rejections from the AS.
- Callbacks generated with spoofed hosts or wrong environments.
- Potential combinations with open redirects, cache poisoning, or login confusion.

**Recommendation:** OAuth clients should configure **environment-fixed** redirect URIs from trusted deployment config, not built from headers directly controllable by internet requests. If forwarded headers are needed, trust only explicitly configured proxies, strip caller-sent headers, and restrict hosts against a real allowlist.

### 19.1. Staging vs. production differences

Example:

```text
Dev:     http://127.0.0.1:5173/callback
Staging: https://staging.client.example.com/callback
Prod:    https://client.example.com/callback
```

These are **three distinct URIs** and must never share a wildcard with production permissions. Maintain separate client registrations and policies per environment.

For local SPA development, the AS may support separate localhost/loopback redirects per policy, yet never generalize the native loopback exception to web production.

### 19.2. Multi-tenant configuration

A SaaS app hosts tenants at:

```text
tenant-a.client.example.com
tenant-b.client.example.com
```

Do not let an attacker pass `tenant=evil.invalid` and make the AS send codes to that host. If per-tenant callbacks are genuinely required:

- Manage registered URIs strictly per trusted client/tenant.
- Control tenant domain ownership and lifecycle when tenants are deleted.
- Separate client registrations along trust boundaries where appropriate.
- Avoid wildcards and prohibit arbitrary dynamic hosts.
- Consider a centralized callback on one trusted domain that routes internally after `state` validation.

## 20. Common flaws and misconceptions

| Flaw | Consequence | Mitigation |
| --- | --- | --- |
| `startsWith` matching | Spoofed host/path sharing prefix accepted | Exact string matching |
| Matching hostname only without path/query | Any callback on the host accepted | Match entire registered URI |
| Using wildcard `https://*.example.com/*` | Other/hijacked subdomains receive responses | Specific URIs, ownership policy |
| Redirecting errors to invalid URI | Open redirect at AS | Error page at AS origin |
| Global allowlist instead of per-client | Client A uses Client B's callback | Registry bound to `client_id` |
| Accepting `http` instead of `https` for web | TLS downgrade | HTTPS for production web |
| Stripping port/default port before matching | Unregistered URI treated as valid | Exact match; only defined native-loopback exception |
| Double-decoding | Parser differential, URI mutation | Parse outer parameter once |
| Duplicate `redirect_uri` | Parsers choose first/last differently | Reject ambiguous parameters |
| Calling `URI.normalize()` before matching | Path differing from registered string accepted | Match unmodified parsed value |
| Allowing userinfo/fragments in URI | Host confusion, broken callbacks | Structural checks and registration validation |
| Deriving URI from `Host`/`Referer` | Header spoofing | Trusted configuration |
| Skipping PKCE because redirect is valid | Code interception risk | PKCE S256 |
| Skipping redirect validation because PKCE is used | Authorization response lands in wrong place | Both layers required |
| Token endpoint skips code-to-client binding | Cross-client code redemption | Code/client binding |
| Token endpoint skips redirect URI check | Code exchanged across transactions | Enforce redirect binding |
| Client skips `state` | Login CSRF, response injection | `state`/session/transaction |
| Multi-AS client skips issuer binding | AS mix-up | Issuer binding / RFC 9207 |
| Client callback has open redirect | Code/credentials forwarded out | Validated internal return paths only |
| Callback logs full URL | Code/`state` exposure | Redact URLs/params |
| SPA uses `client_secret` to replace validation | Public client secret exposed | PKCE and registration |
| Allowing native-loopback to vary all components | Attacker host/path receives code | Only port varies per profile |
| Confusing ID token audience with redirect URI | Token-type confusion | Separate OIDC/RS validation |
| Disabling implicit while callback still reads fragment tokens | Legacy credential exposure | Switch to code + PKCE, disable legacy |
| Treating PAR/JAR as skipping redirect validation | Request can still hold malicious URIs | Validate per client/profile |

## 21. Authorization endpoint test matrix

Assume `orders-web` is a web client with only two registered redirect URIs:

```text
https://client.example.com/oauth/callback
https://client.example.com/account/connect/callback
```

The AS requires Authorization Code + PKCE S256 and exact HTTPS redirect matching.

| Scenario | Expected outcome | Property |
| --- | --- | --- |
| Exact match with first URI | Allow authorization to proceed | Happy path |
| Exact match with second URI | Allow per registration | Controlled multiple callbacks |
| Unregistered URI | Reject at AS, do not redirect to that URI | Strict matching |
| Nonexistent Client ID | Ignore request `redirect_uri` | Trusted registration |
| Client B sends Client A's callback | Reject | Client-specific registry |
| Domain suffix `client.example.com.evil.invalid` | Reject | Prefix bypass |
| Host with userinfo `client.example.com@evil.invalid` | Reject | Host confusion |
| Host `evil-client.example.com` | Reject | Different host |
| `http` instead of `https` | Reject | TLS/scheme |
| Port `:443` added when unregistered | Reject | Exact port |
| Port `:8443` differing from registration | Reject | Exact port |
| Trailing slash on path | Reject | Exact path |
| Different path casing | Reject | Exact path |
| Path with `..` segments | Reject | No normalization bypass |
| Path with `%2F` differing from registered URI | Reject | Percent-encoding |
| Extra query `next=...` | Reject if URI is not registered | Exact query |
| Reordered query parameters | Reject under exact string matching | Query ordering |
| URI containing fragment | Reject | No fragment |
| Relative URI `/callback` | Reject | Absolute URI |
| Strange scheme `javascript:` | Reject | Scheme policy |
| URI with newlines/control chars | Reject | Header injection prevention |
| Two `redirect_uri` parameters | Reject ambiguous request | Parameter pollution |
| Double-decoded percent encoding | Must not match unregistered variant | Parser consistency |
| Unicode/IDNA host differing from registered form | Never assume equivalence | Host canonicalization policy |
| Wrong Redirect URI while user not logged in | Never redirect externally even on error | Error safety |
| Valid Redirect URI yet user denies consent | OAuth error to valid URI | Safe authorization error |
| Wrong scope and valid URI | Profile OAuth error to validated callback | Separation of concerns |
| Code issued with URI A, token request sends URI B | Reject token exchange | Redirect binding |
| Code issued to Client A, Client B exchanges | Reject | Client binding |
| Code wrong PKCE verifier | Reject | PKCE |
| Already-used code resubmitted | Reject | Single-use code |
| Wrong callback `state` | Client rejects, creates no session | CSRF defense |
| Callback `state` from another session | Client rejects | Login CSRF |
| Callback issuer differs from transaction | Client rejects | Mix-up defense |
| OIDC nonce mismatch | OIDC client rejects ID token | Authentication request binding |
| Client callback has open redirect | Never forwards code/token to external host | Client hardening |
| AS behind reverse proxy with Host spoofing | Callback still uses trusted config | Header trust |
| Dev URI used with prod client | Reject per prod registration | Environment isolation |
| Native app IPv4 loopback with dynamic port | Accept if RFC 8252 profile & rest matches | Native exception |
| Native app loopback changes host to LAN IP | Reject | Loopback limitation |
| Native app loopback changes path | Reject | Port-only exception |
| Unregistered native custom scheme | Reject | Platform/profile |
| PAR `request_uri` belonging to another client | Reject | PAR/client binding |
| JAR has different URI outside request object | Handle safely per profile, no arbitrary override | Parameter integrity |
| Very long URI / excessive parameters | Reject per input limits without leaking secrets | DoS protection |
| Callback URL appears in raw logs | Test fails | Secret minimization |

### 21.1. Multi-layer testing

Do not test only an `isAllowedRedirect()` helper. Integrate end-to-end:

```text
Browser
  -> CDN / reverse proxy / AS authorization endpoint
  -> client registration lookup
  -> redirect validation
  -> login/consent
  -> authorization code issuance
  -> browser callback
  -> client state/issuer verification
  -> token endpoint code/client/redirect/PKCE validation
  -> resource server access-token validation
```

Use **test accounts/test tokens**. Never put production codes, verifiers, JWTs, session cookies, or refresh tokens into CI logs.

### 21.2. Property-based / fuzz testing

Generate mutated URIs from the original callback:

- Mutate individual host characters.
- Insert dots, userinfo `@`, ports, fragments.
- Vary path/scheme casing, trailing slashes, encoded slashes, dot segments.
- Add/remove/reorder query parameters.
- Test percent-encoding and Unicode.
- Create duplicate `redirect_uri` parameters, empty/oversized inputs.
- Exercise different browser/client/proxy frameworks to uncover parser differentials.

Testing invariant for web clients: **only URIs present in the verified registration may ever serve as OAuth response destinations**, with zero "looks equivalent" heuristics.

## 22. Two real-world scenarios

### 22.1. Case study A: prefix-match sends authorization code off-host

**Registration:**

```text
https://login.client.example.com/callback
```

**Flawed validator:**

```javascript
requestedRedirect.startsWith("https://login.client.example.com")
```

**Malicious request:**

```text
https://login.client.example.com.evil.invalid/callback
```

**Sequence:**

1. Attacker learns the app's public `client_id`.
2. Attacker crafts an authorization request with a spoofed redirect URI sharing the prefix.
3. AS runs the flawed validator and routes the authorization response to the attacker's host.
4. The authorization code leaks to an unintended destination.
5. PKCE may block code exchange if the attacker lacks the verifier, yet cannot undo the AS sending the response outside the trust boundary.

**Remediation:**

- Exact-match against the registered URIs of **that specific client**.
- Reject without redirecting when the URI is invalid.
- Enforce code–client–redirect–PKCE binding at the token endpoint.
- Enforce short authorization code TTLs, single-use, and audit invalid-URI events.

### 22.2. Case study B: developers want to redirect directly to the viewed page

The app has many internal pages and the dev team proposes:

```text
redirect_uri=https://client.example.com/orders/123
redirect_uri=https://client.example.com/orders/456
redirect_uri=https://client.example.com/settings
```

They ask the AS to allow all paths under `client.example.com`.

**Problem:** loosening paths creates a sprawling boundary; an internal route with an open redirect or user-controlled content could receive codes. The AS also struggles to audit which endpoints actually handle credentials.

**Better design:**

```text
Fixed OAuth redirect URI:
  https://client.example.com/oauth/callback

Client session:
  pendingState = random
  pendingReturnPath = "/orders/123"

AS callback:
  /oauth/callback?code=...&state=...

Client:
  validate state/issuer
  exchange code with PKCE
  establish session
  redirect to validated relative path "/orders/123"
```

If an external return URL is genuinely required by business logic, enforce an allowlist/ownership check and separate authorization; **never use the return URL as the AS `redirect_uri`**.

## 23. Error handling and secure logging

### 23.1. Never expose sensitive URIs alongside credentials

Avoid logging raw:

- `/authorize` queries containing sensitive `state`/`request_uri`.
- Callback URLs containing `code`.
- Token endpoint requests containing `code_verifier`.
- `Authorization: Bearer` headers or refresh tokens.
- Session cookies and client secrets.

Internal audit logs may record:

```json
{
  "event": "oauth_redirect_uri_mismatch",
  "client_id": "orders-web",
  "request_id": "req-730a",
  "policy": "exact_match_required",
  "action": "rejected_at_authorization_server",
  "timestamp": "2026-11-23T03:00:00Z"
}
```

This is **illustrative metadata**. Depending on threat model and privacy policy, hash/mask client identifiers and avoid logging raw requested URIs if they carry sensitive queries.

### 23.2. Anomaly alerts

- Sudden spike in requests rejected for `redirect_uri_mismatch`.
- Repeated attempts with hostnames resembling a valid domain plus a suffix.
- Requests downgrading HTTPS to HTTP or probing extra ports.
- Authorization code attempts from unregistered clients/callbacks.
- Unexpected changes to client registrations/redirect URIs.
- Callback URLs appearing in proxy or analytics logs.
- Codes/verifiers exposed in bug reports or HAR captures.

Protect logs, viewer permissions, retention, and rate limits so auditing never becomes a credential leak vector.

### 23.3. Avoid disclosing client registration details

Error responses sent to attackers must not list:

```text
"Allowed redirect URIs for orders-web are:
  https://client.example.com/oauth/callback
  https://client.example.com/internal/callback"
```

The proper response is a **generic error** with a request ID so admins/client owners can inspect details in an authenticated admin channel.

## 24. Quick review checklist

1. **Registry:** Does each client have explicit registered redirect URIs with verified edit rights/ownership?
2. **Exact matching:** Are web/SPA/BFF redirects matched verbatim against registration per RFC 9700?
3. **Native exception:** Is only the **loopback IP dynamic port** permitted within the right native profile, without relaxing host/path?
4. **HTTPS:** Do web callbacks enforce TLS, allowing HTTP only in policy-approved exceptions/environments?
5. **No fragment:** Are fragments forbidden in registered redirect URIs?
6. **No wildcards:** Are prefix/suffix/regex/subdomain wildcards eliminated?
7. **Encoding:** Are outer parameters parsed once, with no arbitrary double-decoding or re-serialization?
8. **Duplicate keys:** Are duplicate/ambiguous `redirect_uri` parameters rejected?
9. **Invalid redirect errors:** Are unverified URIs rejected locally at the AS without redirecting errors to them?
10. **Binding:** Is the authorization code bound to client, validated redirect URI, PKCE challenge, grant, and issuer?
11. **Token endpoint:** Are client and redirect bindings verified during code exchange alongside PKCE?
12. **State:** Does the client callback check `state` once per session/transaction?
13. **Issuer/OIDC:** Do multi-AS setups bind issuers; are OIDC nonce/ID tokens verified separately?
14. **Return path:** Is post-login navigation separated from OAuth `redirect_uri`, free of open redirects?
15. **Host trust:** Do clients/BFFs avoid constructing callbacks from untrusted `Host`/`X-Forwarded-*` headers?
16. **PAR/JAR:** Are redirect URIs inside pushed/signed requests still validated against client and profile?
17. **Scope/audience:** Does the AS issue least-privilege access tokens for the right API; does the RS check `aud`, `iss`, `exp`, scope, and data permissions?
18. **Secrets/logging:** Are codes, verifiers, raw tokens, cookies, and full callback URLs kept out of logs?
19. **Environments:** Are dev/staging/prod registrations isolated with no production wildcards?
20. **Testing:** Have prefix attacks, userinfo, encoded paths, ports, fragments, duplicate parameters, AS mix-up, and native loopback all been tested?

## 25. Summary

**Redirect URI validation** ensures the authorization server sends authorization responses solely to **callback addresses registered for that exact OAuth client**. In the Authorization Code flow, loose checks like `startsWith`, "same domain," subdomain wildcards, or aggressive URL normalization can send authorization codes to the wrong destination. Under the OAuth Security BCP, **exact string matching** is the core rule; the **dynamic port exception for native app loopback redirect URIs** must remain strictly bounded per RFC 8252.

Most importantly, **an invalid URI must never be used to redirect even error messages**. The AS must reject at its own trusted origin; when the URI is valid, the code must be bound to client/redirect/PKCE and re-verified at the token endpoint. The OAuth client must still verify `state`, issuer, and transaction; the callback must avoid open redirects, XSS, and code leaks. The resource server independently checks the access token, audience, and data permissions.

A secure system does not merely "redirect back to a callback." It preserves trust boundaries end-to-end:

```text
Trusted client registration
   -> Exact redirect validation at AS
   -> Authorization code bound to client/URI/PKCE
   -> Verified callback state/issuer at client
   -> Token endpoint checks code bindings
   -> Access token with matching audience/scope
   -> Resource server checks token and permissions
```

## Further standards and reading

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** redirect endpoints, authorization code grant, token endpoint, and `redirect_uri` rules.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** exact redirect URI matching, PKCE, open redirectors, and OAuth hardening.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agent, private-use schemes, claimed HTTPS URIs, and native-loopback port exception.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** code challenge, verifier, and code binding.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer identification in authorization responses to mitigate mix-up.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** trusted issuer and authorization/token endpoints.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests (PAR):** pushing authorization requests and client binding.
- **RFC 9101 — JWT-Secured Authorization Request (JAR):** protecting authorization request objects.
- **RFC 9396 — OAuth 2.0 Rich Authorization Requests:** structured authorization requests; does not waive redirect validation.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token checks at RS.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token exposure risks and presenting tokens to APIs.
- **OpenID Connect Core:** redirect URI registration, ID tokens, and `state`/`nonce` per OIDC flow.
- **OWASP OAuth2 Cheat Sheet / Unvalidated Redirects and Forwards Cheat Sheet:** open redirect defenses and OAuth client checks.
