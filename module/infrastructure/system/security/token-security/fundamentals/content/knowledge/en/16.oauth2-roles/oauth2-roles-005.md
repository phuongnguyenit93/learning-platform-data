# User-agent and redirect

In OAuth 2.0, the **user-agent** is typically the browser or web-browsing component controlled by the user. It routes the user from the **client** to the **authorization server (AS)** to authenticate, review permission requests, and return to the client's **redirect URI**. The user-agent is a **front-channel transport**, **not one of the four core roles** of OAuth 2.0. Because the browser sits between distinct systems, every value passing through a redirect must be treated as observable, modifiable, or replayable data until the appropriate bindings are verified.

In the **Authorization Code Flow**, the AS does not return access tokens directly in the redirect URL. Once authentication and authorization satisfy policy, the AS sends a **short-lived, single-use authorization code** to the registered redirect URI; the client then exchanges the code at the **token endpoint** over an appropriate HTTP POST connection with **PKCE**. A redirect **does not prove the client is allowed to do everything**: the client must still validate `state`, issuer binding, the code exchange, tokens, audience, scope, and resource policies.

**Core message:** *the user-agent facilitates the interactive step, while the authorization server and client are responsible for protecting trust boundaries*. Redirect only to registered URIs, bind responses to the original request, keep tokens/secrets out of URLs, and never let arbitrary redirects become a channel for stealing authorization codes.

This lesson belongs to the **OAuth2 roles** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: covering trust models and lifecycles of JWTs, opaque tokens, and access/refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; as well as issuance, claims validation, scope, audience, storage, revocation, and preventing token theft or replay. The focus here is the **user-agent role and redirect flow**, not how to issue JWTs manually.

## 1. Learning objectives

After this lesson, you will be able to:

1. Identify the **four OAuth 2.0 roles** and explain where the user-agent fits in their interactions.
2. Distinguish the **authorization endpoint**, **redirect URI**, **token endpoint**, and **resource server**.
3. Describe Authorization Code + PKCE step-by-step through the user-agent without conflating **front-channel codes** with **back-channel token exchanges**.
4. Understand how the AS matches `redirect_uri` against registered URIs, and why wildcards, open redirects, and host mismatches leak codes.
5. Distinguish the responsibilities of `state`, PKCE `code_challenge`/`code_verifier`, OIDC `nonce`, and issuer binding.
6. Analyze **authorization code interception/injection, login CSRF, mix-up, phishing, token leakage, and session fixation** risks alongside their mitigations.
7. Design redirects for **server-side web apps, SPAs/BFFs, and native mobile apps** according to each client's security boundary.
8. Read Java/Spring Security OAuth2 Client configurations, handle callbacks, and test both success and failure paths.
9. Diagnose `redirect_uri_mismatch`, state mismatches, PKCE failures, and audience mismatches **without logging tokens or authorization codes**.

## 2. The four OAuth 2.0 roles and the position of the user-agent

Per RFC 6749, OAuth 2.0 defines these roles:

| Role | Primary responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity authorized to grant access to a resource; typically a user | Owner of the orders |
| **Client** | Application requesting permissions and using access tokens per granted authority | Web app `storefront` |
| **Authorization server** | Authenticates/authorizes per policy, issues authorization codes and tokens | `https://id.example.test` |
| **Resource server** | Protects APIs and verifies access tokens/permissions before returning resources | `orders-api` |

**The user-agent is not a fifth OAuth 2.0 role per RFC 6749.** It is the medium through which the resource owner interacts with the client and AS in certain flows—most commonly a **web browser**. On mobile devices, the user-agent should be the system browser rather than an in-app embedded WebView.

Because the user-agent executes HTTP navigation, it can observe **URLs**, navigation state, domain-scoped cookies, HTML pages, and callback parameters. It is a **less trusted channel than direct backend-to-AS communication**; consequently, front-channel codes and data must always be bound to the requesting session and used only as intended.

```mermaid
flowchart LR
    U[Resource owner / User] --> UA[User-agent / Browser]
    UA -->|Navigates to /authorize| AS[Authorization Server]
    UA -->|Callback redirect + code| C[Client]
    C -->|POST /token + code + PKCE| AS
    AS -->|Token response| C
    C -->|Access token with proper audience| RS[Resource Server]
    RS -->|API data / deny| C
```

**Two distinct exchange channels**:

- **Front-channel:** AS ↔ user-agent ↔ client via redirects. Can be inspected or tampered with via browsers, history, extensions, or pages/tools depending on the threat model.
- **Back-channel:** client backend ↔ AS token endpoint over HTTPS; secrets must remain within protected environments. For public SPAs/mobile apps, token requests may originate from the device yet must still adhere to HTTPS, PKCE, and public client policies.

Do not assume "back-channel" means every client has a backend holding secrets. **SPAs and native apps are public clients in many architectures**, so they cannot safely store client secrets like a confidential server.

## 3. From browser to authorization server: the basic flow

Suppose a user wants to sign in to an order management app:

- **Client:** `storefront` at `https://app.example.test`.
- **AS/IdP:** `https://id.example.test`.
- **Registered Redirect URI:** `https://app.example.test/login/oauth2/code/storefront`.
- **Resource server:** `orders-api`; the access token targets this API.

Hostnames here are **examples**; they are not real login systems.

### 3.1. Step 1: the client prepares the authorization request

The client initiates an **authorization transaction** and stores binding state in the appropriate location:

- An unguessable `state` to correlate the callback with the transaction and defend against certain forms of CSRF.
- A random PKCE `code_verifier` for **this specific transaction**, deriving `code_challenge` using `S256`.
- Expected issuer/AS, `client_id`, redirect URI, scope/resource, and the corresponding browser session.
- If using OIDC and required by profile/flow, generate and store `nonce` to match against the ID token.

Example authorization URL split across lines for readability:

```http
GET /authorize?response_type=code
    &client_id=storefront
    &redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foauth2%2Fcode%2Fstorefront
    &scope=openid%20profile%20orders%3Aread
    &state=STATE_THU_NGHIEM_NGAU_NHIEN
    &code_challenge=CHALLENGE_S256_THU_NGHIEM
    &code_challenge_method=S256 HTTP/1.1
Host: id.example.test
```

In a real request, the URI must be **properly encoded on a single valid line**; `STATE...` and `CHALLENGE...` are placeholders and do not meet production entropy requirements. The authorization request may include additional parameters per profile, such as OIDC `nonce`, RFC 8707 `resource`, or `prompt`.

**Never put `code_verifier` in the authorization URL.** Send only `code_challenge`; retain the verifier to prove authorization to exchange the code at the token endpoint.

### 3.2. Step 2: the user-agent opens the authorization endpoint

The browser navigates to the AS. The AS may:

1. Verify whether the client and redirect URI are permitted.
2. Authenticate the user via password, passkey, MFA, or by reusing an SSO session compliant with policy.
3. Inform the user which permission scopes the app requests and prompt for consent when needed.
4. Check grant, scope/resource/audience, and AS-enforced conditions.

This is where **the AS makes the decision**, not the browser granting itself permissions. A client cannot pass `scope=admin` in a query or render a custom "Allow" button to force the AS to issue permissions against policy.

If mandatory authentication/MFA/consent **is not completed**, the AS **must not return an authorization code representing an approved grant**, and certainly must not issue access/refresh tokens usable for the pending permissions.

### 3.3. Step 3: the authorization server redirects back to the client

Once the grant is resolved successfully, the AS directs the user-agent to the **validated redirect URI**, carrying the authorization code and the `state` value if the client sent one:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login/oauth2/code/storefront?code=CODE_THU_NGHIEM&state=STATE_THU_NGHIEM_NGAU_NHIEN
Cache-Control: no-store
```

Status 302 illustrates only one redirect style. Choosing HTTP redirect status codes requires examining request/method and security; see the section on 303/307 below.

**An authorization code is not an access token.** Because the browser sees the code in the URL, the code must be short-lived, single-use, and bound to client/redirect URI and PKCE. Never place access tokens or refresh tokens in `Location` during Authorization Code Flow.

If the client used `state`, the callback must match the transaction's state **exactly**. If it mismatches or no matching transaction is found, do not proceed with code exchange.

### 3.4. Step 4: the client validates the callback and exchanges the code

The client handles the callback:

1. Looks up the **previously** initiated transaction using session/state.
2. Verifies `state`, issuer/AS context if applicable, and that the callback path matches client registration.
3. Rejects errors/mismatches/reused codes; never trust a `code` simply because it appeared in the query string.
4. Sends an HTTP POST using **that exact transaction's `code_verifier`** to the **trusted token endpoint**.
5. The AS verifies the code is unexpired, unused, matches the client, bound redirect URI, and PKCE `S256`.
6. The AS issues tokens per grant and policy; the client verifies token type, issuer, audience, expiration, and OIDC claims when applicable.

Illustrative token request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=CODE_THU_NGHIEM&redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foauth2%2Fcode%2Fstorefront&client_id=storefront&code_verifier=VERIFIER_THU_NGHIEM
```

**Confidential clients must perform appropriate client authentication** matching registration, such as HTTP Basic, `private_key_jwt`, or mTLS. The form above illustrates grant parameters only. In production, `code_verifier` must be a properly generated original string, not a placeholder.

### 3.5. Step 5: the client calls the resource server

After obtaining an access token, the client calls the API via the appropriate mechanism:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_THU_NGHIEM>
```

The resource server must verify an **access token with the right audience**, issuer, lifetime, JWT signature or opaque introspection, scope, and resource policies. An OIDC ID token with the client as `aud` must never be used in place of an access token to call an API.

```mermaid
sequenceDiagram
    actor U as Resource owner
    participant B as User-agent
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>B: Chooses sign in
    B->>C: GET /login
    C->>C: Generates state, verifier; saves transaction
    C-->>B: Redirects to /authorize + challenge
    B->>AS: GET /authorize
    AS->>U: Authentication, MFA, consent if needed
    U-->>AS: Completes conditions
    AS-->>B: Redirects to callback with code + state
    B->>C: GET callback?code=...&state=...
    C->>C: Validates state, issuer, transaction
    C->>AS: POST /token + code + verifier
    AS->>AS: Verifies client, code, redirect binding, PKCE
    AS-->>C: JSON access token (+ ID/refresh if issued)
    C->>RS: Access token via Authorization header
    RS->>RS: Validates iss, aud, exp, scope, policy
    RS-->>C: Data if permitted
```

## 4. Redirect URI is a security boundary

The **Redirect URI** is the **client's** callback address where the AS delivers authorization responses through the user-agent. It is distinct from the **AS authorization endpoint**, the **token endpoint**, and the **API URL**.

| Address | Owner | Type of data received |
| --- | --- | --- |
| `https://id.example.test/authorize` | Authorization server | Authorization requests from client via user-agent |
| `https://app.example.test/login/oauth2/code/storefront` | OAuth client | Authorization responses, typically containing `code` and `state` |
| `https://id.example.test/oauth2/token` | Authorization server | POST requests exchanging authorization codes / refresh grants |
| `https://api.example.test/api/orders` | Resource server | Access tokens intended for the API |

The AS must store **registered redirect URIs** per `client_id`. Never trust a request-supplied `redirect_uri` without validating it against registration and profile rules.

### 4.1. Exact URI matching

Modern OAuth models should enforce **exact redirect URI matching** against client registration; narrow exceptions have dedicated rules, such as **loopback redirect URIs with dynamic ports for native apps** under RFC 8252/RFC 9700. For example, if the registered callback is:

```text
https://app.example.test/oauth/callback
```

The following values **must not automatically be treated as the same URI**:

```text
https://app.example.test/oauth/callback/
https://app.example.test/oauth/other
https://app.example.test.evil.test/oauth/callback
https://evil.test/oauth/callback
http://app.example.test/oauth/callback
https://app.example.test/oauth/callback?next=https://evil.test
```

Even if certain URIs appear similar after browser normalization at another layer, the AS **must not** apply rules like "same host is enough", `startsWith`, "strip trailing slashes", or "any subdomain URL". A small discrepancy in path, query, or scheme can route the code to an unintended endpoint.

A callback identifier may include registered query parameters per OAuth constraints; **registered redirect URIs must not contain fragments**. When constructing the redirect response, the AS must append response parameters per URI rules without overwriting parameters or switching to a client-supplied domain.

### 4.2. Wildcards, prefixes, and path traversal

The following patterns are dangerous without strict protective profiles:

- Allowing `https://*.example.test/*` across all organizational OAuth clients.
- Accepting any callback starting with `https://app.example.test`.
- Accepting `http://` because "the upstream proxy terminates TLS".
- Allowing arbitrary `next`, `returnUrl`, or path suffixes leading elsewhere.
- Writing custom URL parsers that create mismatches among AS, proxy, and browser regarding percent-encoding, `@` signs, or Unicode hostnames.

**Wrong example:**

```java
// WRONG: "https://app.example.test.evil.test/steal"
// also starts with the checked prefix.
boolean allowed =
    requestedRedirect.startsWith("https://app.example.test");
```

**Right approach:** select from an **exact allowlist bound to the client ID** after parsing under standard profile rules, with narrow exceptions only for specified native app patterns. Never rely on loose substrings or broad regexes as an authorization mechanism.

### 4.3. Open redirects inside the client itself

Even when the AS only sends codes to a registered callback, danger remains if that callback redirects onward to an attacker-controlled URL:

```text
Registered redirect_uri:
  https://app.example.test/oauth/callback

Callback has feature:
  /oauth/callback?next=https://evil.test/collect
```

If the app/AS builds the forward redirect carelessly, the authorization code or state can leak into the subsequent redirect, referrer, logs, or JavaScript on the destination page. To reduce risk:

- Make the OAuth callback a **dedicated endpoint**, never an open redirector.
- After processing the code, remove code/state from the visible URL before loading external components whenever possible.
- Restrict `next` to controlled internal routes or a strict allowlist—never arbitrary absolute URLs.
- Never include `code`, `state`, or access/refresh tokens in forwarding `Location` headers.
- Set an appropriate `Referrer-Policy` and third-party asset loading policy on the callback page.

## 5. Role of `state`: preventing transaction mix-ups and CSRF

`state` is a value sent by the client in the authorization request that the AS returns **unchanged** in the authorization response when present. The client uses it to identify **which transaction** started in that browser owns the callback.

### 5.1. What the client must do

1. Generate an unguessable `state` or use an equivalent framework/protocol safeguard.
2. Bind `state` to the **browser session** and the client-initiated authorization transaction.
3. Store each transaction separately in case the user opens multiple tabs.
4. On callback, perform an exact match against the transaction's issued state—never adopt a new state from the request as "valid".
5. Consume the transaction upon use or expiration; reject late callbacks.

```text
startLogin():
    tx = newAuthorizationTransaction()
    tx.state = secureRandomOpaqueValue()
    tx.pkceVerifier = secureRandomPkceVerifier()
    tx.expectedIssuer = configuredIssuer
    tx.clientId = configuredClientId
    tx.redirectUri = registeredRedirectUri
    persistForThisBrowserSession(tx, shortTTL)
    redirectToAuthorizationEndpoint(tx)

handleCallback(code, returnedState):
    tx = findPendingTransactionForCurrentBrowser(returnedState)
    require tx exists and not expired or consumed
    require returnedState equals tx.state
    require issuer response/context matches tx.expectedIssuer
    exchangeCodeUsing(tx.pkceVerifier, tx.clientId, tx.redirectUri)
    consume(tx)
```

This is **pseudocode**; use trusted OAuth/OIDC libraries to handle state/PKCE rather than building a custom transaction manager in production.

### 5.2. Why is login CSRF dangerous?

In a **login CSRF** or **authorization response injection** attack, an attacker tricks the victim's browser into receiving an OAuth callback from a transaction the victim never initiated. Without state/binding verification, the victim's session may be bound to the attacker's account or grant, causing identity confusion, leakage of data entered by the victim, or other attack variants.

**Never use a single hardcoded `state` across sessions.** Likewise, never assume `state` alone stops every form of code injection; PKCE, code/client/redirect binding, and issuer checks provide complementary layers.

### 5.3. Is `state` a credential?

`state` is typically not an access token, yet it remains a **transaction-protection value**; leaking or predicting `state` weakens CSRF/response-injection defenses. Avoid logging full `state` values or stuffing personal data/secrets into plaintext `state`. To retain application context like a post-login return path, store that data server-side tied to `state` rather than letting the browser modify it freely.

## 6. PKCE: protecting authorization codes over the front-channel

**Proof Key for Code Exchange (PKCE, RFC 7636)** binds an authorization code to a per-transaction random secret `code_verifier` generated by the client.

### 6.1. How does `S256` work?

From `code_verifier`:

```text
code_challenge =
    BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))

code_challenge_method = S256
```

The client sends **`code_challenge`** to the authorization endpoint. After receiving the code at the redirect callback, the client sends **`code_verifier`** to the token endpoint. The AS checks:

```text
S256(receivedCodeVerifier) == challengeBoundToAuthorizationCode
```

If an attacker steals only the authorization code from a URL/log **without the verifier**, the token endpoint rejects the exchange when the AS properly enforces PKCE. **PKCE does not make authorization codes safe to log**, nor does it stop XSS if an attacker already controls the environment holding the verifier.

### 6.2. Common PKCE mistakes

| Mistake | Consequence |
| --- | --- |
| Reusing a fixed verifier across logins | Breaks per-transaction binding; weakens protection |
| Sending the verifier in the authorization URL | Exposes the secret that must be held until the token request |
| Generating a new verifier at callback time | Fails to match the original challenge |
| Failing to bind the challenge to the authorization code at AS | Allows bypassing or mixing up PKCE |
| Letting clients request `plain` to bypass `S256` | Reduces protection if server/policy fails to restrict |
| Allowing PKCE downgrade when token request omits verifier | Breaks code binding if the AS received a challenge |
| Logging `code_verifier` in HTTP clients/interceptors | Exposes the proof needed to exchange the code |

**Use PKCE for Authorization Code Flow per modern OAuth profiles**, even when confidential clients can add client authentication. For public clients, PKCE is especially critical because no secret can be kept confidential inside distributed client code.

### 6.3. PKCE, state, and nonce do not replace each other

| Mechanism | Primary binding | Where? |
| --- | --- | --- |
| **`state`** | Binds callback to the initiating authorization transaction/browser, mitigating CSRF/session confusion | Authorization request and redirect response |
| **PKCE** | Binds authorization code to the transaction's verifier | Challenge at authorize; verifier at token request |
| **OIDC `nonce`** | Binds ID token to the OIDC authentication request when used | OIDC request and claim inside ID token |
| **Issuer binding / `iss`** | Ensures response/token belongs to the expected AS | Transaction, authorization response when supported, token validation |
| **Registered `redirect_uri`** | Ensures authorization response reaches only permitted client callbacks | Client registration, authorize, and code exchange |

Under security best practices, PKCE helps counter certain CSRF vectors when both client and AS enforce binding; however, **never arbitrarily discard transaction/`state` design** when frameworks and flows rely on it. OIDC `nonce` must be checked per flow/profile conditions and not conflated with `state`.

## 7. OIDC: redirect means login and identity authentication, not just permission granting

**OpenID Connect (OIDC)** builds on OAuth 2.0 to deliver user authentication results to relying parties. With **OIDC Authorization Code Flow**, a client can request:

```text
response_type=code
scope=openid profile email
client_id=web-client-123
redirect_uri=https://app.example.test/login/oauth2/code/oidc
state=...
nonce=...  (when used by flow/profile)
```

After callback and code exchange, the token response may include an **ID token** and an access token per OIDC. The client must:

- Verify the **ID token** from a trusted issuer, checking signature/algorithm, `aud` containing the client ID, timestamps, and required claims per OIDC.
- Verify `nonce` when required/used; never trust an ID token solely because it contains `sub`.
- Never use an ID token as a Bearer token to call business APIs.
- Use an access token with matching `aud` and scope for the resource server; resource policies are still enforced at the API.

### 7.1. SSO sessions and MFA are not decided by the user-agent

A browser may hold an AS session cookie enabling SSO reuse. However, **the AS** determines whether the session is sufficiently strong, expired, or requires MFA/step-up per `max_age`, `acr_values`, or policy. Seeing a successful redirect does not guarantee full assurance if the AS was misconfigured.

If a sensitive scope requires MFA while the current session is single-factor, the AS must complete step-up **before issuing the corresponding grant**. On the client, never trust a query parameter `mfa=true` to infer the IdP verified a second factor.

### 7.2. An OIDC callback is not an ordinary login page

A callback receiving code/state must **verify transaction, issuer, and code exchange** before creating an application session. Never establish a full login session merely upon receiving `GET /callback?code=...`; anyone can send a GET request to that URL. Application sessions may only be established after OAuth/OIDC results are properly verified.

## 8. Authorization responses and redirect modes

### 8.1. Query, fragment, and `form_post`

Response delivery mechanisms vary by flow and response mode:

| Response mode | How data travels through user-agent | Considerations |
| --- | --- | --- |
| **Query** in standard Authorization Code Flow | `?code=...&state=...` in redirect URI | Code may appear in URL/browser history/logs; requires PKCE, state, and clean callbacks |
| **Fragment** in legacy front-channel token flows | `#access_token=...` or similar data | Exposes tokens to browser scripts; avoid Implicit Flow in modern designs |
| **`form_post`** per extension/profile (e.g., OIDC) | Browser submits authorization response via HTML form POST to callback | Needs CSRF/session/SameSite handling per profile; **not** a token endpoint form |

**The token endpoint remains a direct POST to the AS with `application/x-www-form-urlencoded`**, completely distinct from a `form_post` browser callback POST. Never conflate the two protocols just because both use form-encoded bodies.

### 8.2. 302, 303, and the danger of 307

HTTP redirects have multiple status codes with different method/body behaviors:

- **302 Found** typically turns into GET in many browser scenarios, though historical/method-handling nuances exist.
- **303 See Other** directs the client to issue a GET request to the target URL after a POST; suitable when switching the browser to GET after handling credentials/consent.
- **307 Temporary Redirect** preserves the method and body of the preceding request.

**Critical hazard:** if the AS receives an **HTTP POST containing a password/OTP** and returns **307** to the client callback, the user-agent can **resubmit the credential-bearing body** directly to the client's redirect URI. That is a severe flaw. Security BCP warns that redirect status code selection can leak credentials; when redirecting the user-agent away from an endpoint that received a credential POST, use safe GET-switching behavior (typically **303**) instead of 307/308 body preservation.

This **does not mean** every OAuth response must use 303; pick status codes per flow, request method, and framework. The invariant rule is **never forward login/secret bodies to a client's redirect URI**.

### 8.3. Prevent browsers from caching sensitive pages/callbacks

At endpoints handling codes, tokens, or sensitive identity data, use `Cache-Control: no-store` and appropriate headers, plus a `Referrer-Policy` limiting URL leakage. Block third-party scripts/assets on callback pages until code/state are safely handled; if an intermediate page is used, avoid writing codes to HTML, analytics, or logs.

**Merely stripping the code from the URL after reading it is insufficient**: the URL may already have been recorded at ingress or in browser history. Defense-in-depth combines: short-lived/single-use codes + PKCE + state + strict redirects + no logging + referrer/redirect hygiene.

## 9. A successful redirect does not prove the user granted every scope

An authorization request might contain:

```text
scope=openid orders:read orders:cancel
```

The AS may:

- Reject the request wholly or partially per protocol/policy.
- Grant **only** `openid orders:read` based on user choice or policy.
- Require reauthentication or MFA to grant `orders:cancel`.

The client must rely solely on the **granted scope** from the token response/verified token, not treat the initial query as granted permissions. The resource server must also verify `aud` and specific resource policies.

A redirect carrying a `code` does not tell the API "the user can cancel orders" if the token exchanged from that code lacks `orders:cancel` or resource policy forbids it.

### 9.1. Error authorization responses

If the user denies consent, the AS may redirect back to the **verified URI** with `error=access_denied` and the associated `state`:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login/oauth2/code/storefront?error=access_denied&state=STATE_THU_NGHIEM
```

The client must recognize the error and **must not create a session or access token** merely because the callback was invoked.

**Crucial note:** if `redirect_uri` is invalid or does not belong to the registered client, the AS **must not redirect the user-agent to that untrusted URI just to report an error**, as doing so turns the AS into an open redirect. Display the error via a safe mechanism/page on the AS itself.

## 10. Attacks associated with user-agents and redirects

### 10.1. Authorization code interception

An attacker captures a code from callback URLs, redirect handlers, logs, custom URI schemes, or the browser environment. If the client/AS omits PKCE or mishandles code binding, the attacker may attempt to exchange the code for tokens.

**Mitigation:** PKCE `S256`, short-lived/single-use codes, client/redirect URI binding, HTTPS, and avoiding code logging; for native apps, prefer redirect mechanisms with hijack resistance.

### 10.2. Open redirects and callback phishing

An attacker exploits weak `redirect_uri` validation or an open redirect inside the client's own callback to forward traffic to an attacker-controlled host. The user sees the legitimate AS page, yet the code lands elsewhere.

**Mitigation:** registered exact-match callbacks, blocking open redirects, controlling `next`, and keeping sensitive fragments/queries out of secondary redirects.

### 10.3. Login CSRF and authorization response injection

An attacker forces the victim's browser to hit a callback containing a code from a different transaction. If the client fails to bind `state` to the session or check PKCE, the victim may be logged into an unintended session/identity.

**Mitigation:** single-use state/transactions, PKCE, session binding, anti-code-injection, issuer verification, and OIDC token validation after exchange.

### 10.4. Authorization server mix-up

A client integrating with **multiple ASs** may be tricked into sending a code or token request to the wrong AS if it fails to bind authorization responses to the **expected issuer**. This can leak codes/credentials to the wrong destination or cause the client to trust responses from an unintended AS.

**Mitigation:** track the chosen issuer/authorization server **per transaction**; use the **issuer identifier in authorization responses** per RFC 9207 when supported, or profile-permitted mix-up defenses, and verify the token issuer. Never let callbacks select token endpoint URLs from untrusted values.

### 10.5. XSS and malicious browser extensions

If a web client stores verifiers, state, access tokens, or refresh tokens in an exposed JavaScript environment, XSS can steal or abuse them. Malicious browser extensions can also inspect URLs or page contents depending on granted permissions.

**Mitigation:** XSS defenses/CSP, controlling third-party scripts, keeping tokens off browsers with a BFF where appropriate, hardened session cookies, referrer hygiene, and extension permission awareness. **PKCE does not render XSS harmless.**

### 10.6. Redirect body replay via 307/308

An AS or intermediary issues a redirect preserving the POST body after a user submits a password, forwarding credentials to the client callback.

**Mitigation:** never redirect credential POSTs using method/body-preserving status codes; use safe response semantics and test actual redirect chains in a browser.

### 10.7. Token leakage via URLs

Access/refresh tokens appear in URL queries/fragments, secondary callback redirects, analytics, or `Referer`. Anyone reading URLs/logs can copy bearer tokens.

**Mitigation:** Authorization Code + PKCE instead of Implicit/front-channel access-token delivery in modern apps; never place tokens in URLs, avoid logging full callback URIs, and protect token responses/refresh storage.

## 11. Browser cookies, SameSite, CSRF, and CORS

### 11.1. Client session cookies

A server-side web client can store authorization transactions server-side while the browser holds a session cookie. Cookies should be configured per architecture:

- `Secure` for HTTPS-only transmission.
- `HttpOnly` so JavaScript cannot read the session cookie value.
- `SameSite` aligned with the **callback redirect style** and CSRF defenses.
- Scoped `Path`/`Domain` and lifetime, rotating session IDs after login per risk.

**`SameSite=Lax`** typically accommodates top-level cross-site GET callback navigations, whereas flows using **`form_post`** may require different cookie/correlation designs because cross-site POSTs face SameSite restrictions. Never downgrade all cookies to `SameSite=None` just to fix a callback error; if `None` is required, pair it with `Secure` and strong CSRF/session protections.

`HttpOnly` does not stop all CSRF or XSS from issuing requests on the user's behalf. Cookie flags are one defense layer, not a substitute for state/PKCE and token validation.

### 11.2. Authorization redirects differ from CORS

A **top-level browser navigation** to the AS and callback via HTTP redirect does not behave like an XMLHttpRequest/fetch CORS call. **CORS is not a `redirect_uri` protection mechanism** and does not replace state/PKCE.

- CORS controls whether JavaScript from another origin may read **cross-origin HTTP responses** in the browser per policy.
- Redirect URI validation controls **where the AS is allowed to send authorization responses**.
- PKCE/transaction state binds codes and callbacks to transactions.

For SPAs calling a token endpoint directly, the AS may need appropriate CORS support **on the token endpoint**, yet never enable `Access-Control-Allow-Origin: *` with credentials everywhere or treat client origin as authentication proof.

### 11.3. Referrer policy and URL history

A callback containing `code` can leak if the callback page loads third-party resources or redirects onward when misconfigured. Best practices:

1. Keep the callback page/endpoint minimal; run no analytics while `code` remains in the URL.
2. Set a `Referrer-Policy` limiting sensitive URL disclosure.
3. Once processed cleanly, redirect the user to a clean URL without `code`/`state`.
4. Never keep authorization codes, access tokens, or refresh tokens in fragments/queries for ongoing use.
5. Disable full request URI logging at proxies/nginx/APM for callbacks.

## 12. Server-side web app, SPA, BFF, and native app

### 12.1. Server-side confidential web client

In this architecture:

- The browser visits the AS and receives the redirect callback at the **client's backend**.
- The backend stores `state`/PKCE verifier and performs code exchange.
- Access/refresh tokens can remain server-side; the browser holds only an application session cookie.
- The backend calls APIs with proper audience/scope on behalf of the user session per granted authority.

The advantage is keeping tokens/secrets away from JavaScript, though you must still guard against CSRF, session fixation, cookie theft, SSRF, open redirects, and backend storage/log exposure.

### 12.2. SPA/public browser client

An SPA can perform Authorization Code + PKCE and handle callbacks in JavaScript per profile; it cannot protect a **client secret** inside the bundle. It needs:

- PKCE `S256` and proper transaction state.
- Protected redirect URIs, safe browser storage, script execution controls, and XSS defenses.
- Avoid Implicit Flow placing access tokens in fragment URLs merely for convenience.
- Evaluate refresh token exposure; apply rotation/sender-constraining and AS policy if refresh tokens are issued.
- Consider a **BFF** to shift token storage server-side if product security goals and scope warrant it.

### 12.3. BFF — Backend for Frontend

A BFF is a backend client variant holding OAuth tokens while the browser maintains a session cookie with the BFF. In this setup:

```mermaid
flowchart LR
    B[Browser] -->|Session cookie| F[BFF]
    B -->|Navigation| AS[Authorization Server]
    AS -->|Callback code| B
    B -->|Callback| F
    F -->|Code exchange + refresh| AS
    F -->|Access token| API[Protected API]
```

Because the browser sends cookies to the BFF, robust CSRF defenses are required; the BFF must also protect refresh tokens and avoid logging credentials. A BFF reduces token exposure to JavaScript in many setups, **without eliminating all XSS or CSRF risks**.

### 12.4. Native mobile/desktop: use external user-agent

Per RFC 8252, native apps should use an **external user-agent** such as the system browser for OAuth authorization rather than an embedded WebView collecting passwords:

- The system browser lets the IdP enforce login/MFA and manage sessions in a more trustworthy environment.
- The app never directly sees the user's password.
- PKCE binds the authorization code to the app's specific session.
- Redirect callbacks are handled via app-claimed HTTPS links, custom schemes, or loopback interfaces per platform/profile.

Each redirect style carries distinct risks and requires appropriate registration and checks.

## 13. Native app redirect URIs: exceptions to understand correctly

### 13.1. Claimed HTTPS URIs

Mobile apps can use **app-claimed HTTPS redirect URIs** (e.g., universal links/app links). The OS associates an HTTPS domain with the app per platform mechanisms. The benefit is that the AS can use standard HTTPS identifiers, though domain association must be configured accurately and callbacks must not fall back to an unprotected website.

### 13.2. Private-use URI schemes

Example:

```text
com.example.app:/oauth2redirect
```

Another app might register the same scheme on certain platforms, enabling **code interception**. PKCE is essential here: a stolen code without the verifier cannot be exchanged for tokens if the AS enforces PKCE properly. Use recognizable schemes following platform guidance and test for callback hijacking.

### 13.3. Loopback redirects

Desktop/native apps can use loopback URIs:

```text
http://127.0.0.1:49152/callback
http://[::1]:49152/callback
```

The port may be a **dynamic port** opened by the app on the loopback interface. This is a **standardized exception** for native app redirect URI matching: the AS may allow the **port** portion to vary when registered as a loopback URI, while scheme/host/path and other components must still match per profile.

Pitfalls to avoid:

- Never apply this exception broadly to allow `http://` callbacks for web clients.
- Never bind the listener to all network interfaces instead of loopback unnecessarily.
- Never omit PKCE thinking "127.0.0.1 is only on the user's machine"; other processes/apps on the same machine can interfere.
- Never accept arbitrary paths/hosts just because dynamic ports are permitted.

## 14. One client with multiple authorization servers: preventing mix-up

Suppose an app supports signing in with AS-A and AS-B. Each time login starts, the client must store the **expected issuer and exact AS endpoints**:

```text
Transaction T-1:
  selectedIssuer = https://id-a.example.test
  clientId = storefront-a
  redirectUri = https://app.example.test/oauth/callback/a
  state = state-for-T1
  pkceVerifier = verifier-for-T1
```

When the callback arrives, the client must not inspect `state` and guess the issuer from browser-supplied query/provider names. Match the issuer/authorization response against the **AS chosen at transaction start**. When RFC 9207 is supported, the `iss` issuer identifier parameter in the authorization response helps defend against **authorization server mix-up** when properly checked.

Additional defenses:

- Use **distinct redirect URIs** for different ASs where practical (a form of mix-up defense).
- Never derive the token endpoint URL from an `iss` asserted in the callback without matching trusted configuration.
- Verify issuer and audience of ID tokens/access tokens per profile after code exchange.
- Never send AS-A's client secret, code, or PKCE verifier to AS-B's token endpoint.
- Protect every AS's callback with state/PKCE/issuer binding, even if an AS is only for internal staff.

**Never treat identical `sub` values across different ASs as the same user.** Identity requires issuer context and explicit mapping policies, especially during account linking.

## 15. Java/Spring Security OAuth2 Client: configuring redirects

**Spring Security OAuth2 Client** supports Authorization Code Flow, callback handling, state/PKCE, and token exchange depending on version/configuration. Prefer vetted framework capabilities over assembling authorize URLs and storing codes/verifiers manually.

Example Spring Boot server-side web client:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          storefront:
            provider: example-oidc
            client-id: storefront
            # Confidential client: configure secret via a secret manager.
            # Never commit real secrets to repositories or logs.
            client-secret: REPLACE_WITH_SERVER_SIDE_SECRET
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders:read
        provider:
          example-oidc:
            issuer-uri: https://id.example.test
```

This is an **illustrative configuration**; never commit placeholder secrets as production values. When using discovery, metadata from the issuer must be verified; the resolved redirect URI after rendering `baseUrl` must match the URI registered at the AS.

### 15.1. Basic filter chain configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {
    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/public/**", "/error").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2Login(Customizer.withDefaults());
        return http.build();
    }
}
```

With common Spring Security defaults, the login initiation path takes the form:

```text
/oauth2/authorization/storefront
```

And the callback:

```text
/login/oauth2/code/storefront
```

These paths depend on custom security configuration and version, not OAuth constants. Always verify the registered `redirect-uri`, Spring Security version, client secret setup, PKCE, state, and OIDC checks in your actual environment.

### 15.2. Reverse proxies and `baseUrl`

An app running internally at `http://localhost:8080` with public URL `https://app.example.test` may generate wrong callbacks if forwarded headers are mishandled. Ensure you:

1. Configure external base URL / forwarded header handling to **trust only managed proxies**.
2. Strip/overwrite client-supplied `Forwarded`/`X-Forwarded-*` headers at the proxy edge.
3. Register the public, HTTPS, exact-path redirect URI at the AS.
4. Test real callbacks through the gateway/staging environment, not only on a local machine.

**Never allow an attacker to alter `Host` or `X-Forwarded-Host` to make the app construct redirect URIs pointing to an attacker's domain.** If using dynamic per-tenant callbacks, enforce a host/tenant allowlist tied to client registration rather than trusting raw Host headers.

### 15.3. Avoid custom success handlers that leak credentials

After OAuth login, an app might redirect the user back to their starting page. A success handler must never do:

```java
// WRONG: placing access token in URL after login.
response.sendRedirect(
    "/home?access_token=" + oauth2AccessToken.getTokenValue()
);
```

Store tokens in a **server-side authorized client store** or an appropriately designed mechanism, then redirect to a clean internal URL. Never place raw ID tokens, refresh tokens, code verifiers, or access tokens into unprotected flash attributes, logs, URLs, or analytics.

## 16. Java: secure callback handling model

Do not reimplement full OAuth manually via custom controllers, though Java pseudocode helps illustrate **when session establishment is permitted**.

```java
public LoginResult handleAuthorizationCallback(
    HttpServletRequest request,
    String authorizationCode,
    String returnedState
) {
    LoginTransaction tx = loginTransactions.findForBrowser(
        request.getSession(false), returnedState
    ).orElseThrow(InvalidOAuthResponseException::new);

    if (tx.isExpired()
            || tx.isConsumed()
            || !constantTimeMatches(returnedState, tx.state())) {
        throw new InvalidOAuthResponseException();
    }

    // expectedIssuer, redirectUri, and token endpoint come from registration
    // saved with the transaction, NEVER from arbitrary query strings.
    verifyAuthorizationResponseIssuerIfApplicable(request, tx);

    TokenResult tokens = oauthClient.exchangeCode(
        tx.expectedTokenEndpoint(),
        authorizationCode,
        tx.pkceVerifier(),
        tx.clientId(),
        tx.redirectUri()
    );

    // Verify token profile / OIDC ID token and claims against client/issuer.
    verifiedTokenService.validate(tokens, tx);
    loginTransactions.consumeAtomically(tx.id());
    sessionService.establishAuthenticatedSession(tx, tokens);

    return LoginResult.success();
}
```

**This is illustrative code, not a standalone runnable snippet**: interfaces/helpers are hypothetical and omit full concurrency, error responses, multi-tab support, state storage, browser sessions, session rotation, and commit ordering. Real applications should rely on **Spring Security OAuth2 Client** and vetted handlers.

Key points:

- **Never establish an authenticated session immediately upon seeing a callback with `code`.**
- **Never exchange the code if `state`/transaction/issuer validation fails**.
- **Never let the callback choose the token endpoint**.
- **Never log codes/verifiers/tokens/ID tokens** on errors.
- **Never turn a previously used code or late callback into a new session**.

## 17. Testing redirect URI, state, PKCE, and issuer

### 17.1. Minimum test matrix

| Case | Input / context | Expected outcome |
| --- | --- | --- |
| Normal sign-in | Registered redirect, valid state, valid PKCE, permitted grant | Client verifies tokens and creates session |
| Wrong `redirect_uri` | URI outside registration | AS rejects; never redirects to unknown URI |
| Callback missing `state` | Transaction sent state | Client rejects, no token exchange |
| Callback with random state | No matching transaction | Client rejects |
| Callback state from another tab | Wrong browser/transaction binding | Client does not use wrong verifier |
| Callback replay | Previously used code/state | Does not create unauthorized new grant/session |
| Wrong PKCE verifier | Valid code, verifier fails challenge | Token endpoint returns `invalid_grant` |
| Missing PKCE verifier | Flow required PKCE | Token endpoint rejects |
| Expired code | Code past AS lifetime | Token endpoint rejects |
| Different client ID | Code issued to another client | Token endpoint rejects |
| Wrong redirect URI at exchange | Differs from bound URI | Token endpoint rejects |
| Different AS issuer | Callback/response from wrong AS | Client rejects or handles mix-up defense properly |
| Requested scope not granted | Client asked `orders:cancel`, AS withheld | API forbids cancel |
| Wrong token audience | Access token for API A sent to API B | B rejects |
| ID token sent to API | OIDC token with client aud | RS rejects |
| Denied consent | `error=access_denied` | No authenticated session created |
| Incomplete MFA | AS still at pending step | No code/token issued for insufficient grant |
| Open redirect in callback | `next` points to attacker host | Does not forward code/token to that host |
| Callback loads third-party analytics | URL still contains `code` | No code leaked via `Referer`/telemetry |
| 307 after password POST | Redirect preserves POST body | Test catches and blocks password leakage |
| Redirect via untrusted Host | Spoofed Host header | Does not generate attacker redirect URI |
| Dynamic native loopback port | Registered loopback URI per profile | Allows only port changes per valid exception |
| Native custom scheme hijack | Another app intercepts code | PKCE stops code exchange without verifier |
| Proxy access logs | Callback URL with test code | Does not log verbatim code/state |

### 17.2. A "state mismatch" test must also assert side effects

In a server-side client test, do not merely assert that the callback returned HTTP 400. Verify:

- **The token endpoint was not called** with the mismatched-transaction code.
- No authenticated session or user identity was written.
- No new refresh token was issued or authorized client saved on bad state.
- Authorization code, state, PKCE verifier, and raw token responses were not logged.

Unit test pseudocode:

```java
@Test
void callbackWithUnknownStateMustNotExchangeCode() {
    LoginTransaction existing = pendingTransaction("expected-state");
    transactionStore.save(existing);

    assertThrows(InvalidOAuthResponseException.class, () ->
        loginCallbackService.handle(
            browserSession(existing),
            "CODE_TEST_ONLY",
            "attacker-chosen-state"
        )
    );

    verifyNoInteractions(tokenEndpointClient);
    verifyNoInteractions(authenticatedSessionWriter);
}
```

Helpers/fixtures in the example are **abstractions to illustrate the test**, not an existing library. Integration testing against a test OAuth provider must verify real browser and proxy behavior.

### 17.3. End-to-end tests across front-channel and back-channel

1. Client creates a transaction with random state/verifier and opens the authorization URL.
2. Browser completes login/MFA/consent at the test AS.
3. Verify the AS redirects only to the registered callback, passing `code` and `state` per profile.
4. Client verifies state/issuer and sends **form-urlencoded POST** with code/verifier over TLS to the right token endpoint.
5. AS rejects reusing a code, wrong verifiers, or altered redirect URIs.
6. Client verifies ID token if OIDC; resource server verifies access token audience/scope.
7. Repeat negative paths for `access_denied`, expired code, state mismatch, issuer mix-up, 307 redirects, and open redirects.
8. Inspect log sinks: codes, verifiers, state, and access/refresh/ID tokens **must not appear verbatim**.

## 18. Diagnosing redirect and OAuth login errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| AS reports `redirect_uri_mismatch` | Request URI differs from registration in path, scheme, slash, or reverse proxy | Exact URI match and proper external base URL config |
| Browser returns to callback but login fails | `state` mismatch/expired transaction or lost session cookie | Check session binding, SameSite, and TTL; never disable state validation |
| `invalid_grant` after callback | Code reused/expired, wrong PKCE verifier, or wrong redirect URI on exchange | Check transaction binding and retry with a fresh code |
| Login fails only across multiple tabs | Using one global verifier/state variable | Store transactions separately per state/tab |
| Errors only after domain/proxy changes | Wrong Host/Forwarded headers or HTTP callback instead of HTTPS | Fix trusted proxy config and registration |
| Invalid OIDC ID token | `iss`, `aud`, `nonce`, or timestamps wrong | Verify matching profile/registration; never skip checks |
| Callback from wrong AS | Multi-AS mix-up or misconfigured client | Bind issuer/token endpoint per transaction |
| 401 at API after successful login | Access token wrong audience/expired/issuer or not an access token | Check token issuance and resource server configuration |
| 403 at API after successful login | Scope/role/policy does not allow action | Check granted scope and owner/tenant; never equate login with full permission |
| Browser redirect loop | Session cookie not saved or flow/state fails and restarts | Check cookie/SameSite/callback and retry policies |
| Code appears in access logs | Proxy logs full request URI | Stop leak source, handle exposed codes/tokens per incident response, use route templates |
| Native callback fails to return to app | Misconfigured scheme/app link/loopback listener | Check platform registration and PKCE/redirect matching |

### 18.1. Safe logging during debugging

Values safe to log per policy:

```json
{
  "event": "oauth_callback_rejected",
  "client_registration": "storefront",
  "service": "web-app",
  "request_id": "request-test-12",
  "reason_code": "STATE_MISMATCH",
  "result": "DENIED"
}
```

This is illustrative metadata. Never log:

- Full authorization URLs if carrying `state` or user data.
- Callback URLs containing `code` or `state`.
- PKCE `code_verifier`, OIDC `nonce`, client secrets/`client_assertion`.
- Access tokens, refresh tokens, ID tokens, or raw token responses.
- Session cookies, HTTP `Authorization` headers, or full HTTP exchanges.

If a real token leak is suspected, revoke the grant/refresh token and address active access tokens, log sinks, and copies per incident response; **changing log formats alone does not invalidate already leaked credentials**.

## 19. Practice exercises

### Exercise A — Identify each role

A user visits `shop.example.test`, is redirected by the browser to `id.example.test`, returns to `shop.example.test/callback`, and the application calls `orders-api`.

Identify the **resource owner**, **client**, **authorization server**, **resource server**, and **user-agent**. Who decides granted scopes, and who checks permission to read order 123?

**Guidance:** the user-agent is the browser carrying redirects; the AS decides grant/scope; the RS checks the token and policy on the specific order.

### Exercise B — Spot the redirect URI vulnerability

An AS allows any `redirect_uri` starting with:

```text
https://app.example.test
```

Explain why `https://app.example.test.evil.test/steal` passes the prefix check, what happens to the authorization code, and how to fix it using a registered redirect URI allowlist/exact matching.

**Passing criteria:** do not use `startsWith` or broad host wildcards; disallowed URIs must be rejected **without redirecting to them**.

### Exercise C — Handling an unexpected callback

User A's browser has an active transaction:

```text
state = state-A
pkce_verifier = verifier-A
issuer = https://id-a.example.test
```

A request arrives:

```text
/callback?code=code-from-other-flow&state=state-B
```

List the steps the client must take, whether the code may be sent to the token endpoint, and which audit events should be logged.

**Guidance:** state mismatch → reject, no token exchange, no login session created. Log reason code without logging actual code/state.

### Exercise D — Comparing state, PKCE, and nonce

Fill in the comparison for three scenarios:

1. An attacker forces a callback from another transaction into the victim's browser.
2. An attacker obtains an authorization code without the PKCE verifier.
3. An OIDC ID token is replayed from a different authentication in a context requiring `nonce`.

Identify the primary control and what other checks remain necessary. **Do not answer that a single value protects every case.**

### Exercise E — Native apps and loopback

A desktop app registers a loopback callback with a dynamic port and uses the system browser. Describe:

- How the app binds the listener strictly to loopback.
- How the AS applies the **port**-matching exception per RFC 8252.
- Why PKCE and single-use codes remain mandatory.
- Why the loopback exception must not serve as a license to accept `http://` callbacks for web clients.

### Exercise F — 307 redirect incident after password POST

An AS receives a login form `POST /login` containing a password. The server then responds with **307** to the client's OAuth callback.

Analyze what the browser might send to the callback and propose an appropriate status/flow. Write a test verifying no raw password/OTP appears in the request reaching the client callback.

**Passing criteria:** understand 307 preserves method/body and prevent forwarding credential POSTs to the client.

### Exercise G — Multi-provider issuer mix-up

An application integrates two OIDC issuers. The client stores `state` but omits the expected issuer, choosing the token endpoint from a `provider` query parameter on the callback.

Fix the design: save issuer/client/token endpoint in the transaction at start, validate the authorization response issuer per profile/RFC 9207 when supported, and never send codes/verifiers to a callback-selected endpoint.

### Exercise H — Evaluate SPA vs. BFF design

An SPA needs to call multiple APIs and maintain long-lived refresh tokens. Compare two options:

- The SPA handles PKCE code exchange itself, stores tokens in the browser, and calls APIs.
- A BFF holds access/refresh tokens server-side, while the browser only sends session cookies to the BFF.

Analyze **XSS, CSRF, SameSite, token storage, audience/scope, rollback/logout, and logging**. Select the approach matching product risks without assuming a BFF automatically solves everything.

## 20. Pre-deployment checklist

- [ ] Accurately identified the **four OAuth 2.0 roles**; user-agent is only an interaction/front-channel transport, not the AS or RS.
- [ ] Using Authorization Code + PKCE per modern profiles; not substituting front-channel fragment/query access tokens.
- [ ] Each authorization transaction has its own state/PKCE verifier bound to browser/session, client, issuer, and redirect URI.
- [ ] `code_challenge` sent at authorize, `code_verifier` only at token request; AS verifies PKCE against the code.
- [ ] Authorization responses sent only to **validated registered redirect URIs**; exact matching per profile, with native loopback exception limited to port.
- [ ] No broad wildcard/prefix redirect URIs or callback open redirects to attacker domains.
- [ ] AS never redirects errors to a disallowed `redirect_uri`.
- [ ] Client validates state/transaction/issuer prior to code exchange; never establishes sessions from raw `code`.
- [ ] Authorization codes are short-lived, single-use, bound to client, redirect URI, and PKCE.
- [ ] Token endpoint URLs come from trusted issuer/registration config, never directly from unverified callbacks/queries/JWTs.
- [ ] With multiple ASs, issuer binding/mix-up defenses exist; `iss` verified on responses/tokens per profile.
- [ ] OIDC client validates ID token, client ID audience, lifetime, `nonce` when applicable; never uses ID tokens as API access tokens.
- [ ] AS completes authentication/MFA/consent and evaluates granted scopes before issuing codes/tokens.
- [ ] Resource server checks JWT signature or opaque introspection, issuer, audience, expiration, token type, scope, and resource policy.
- [ ] Callback page loads no third-party scripts/analytics while code/state remain in URL; referrer/log hygiene applied and redirects to a clean URL.
- [ ] Never uses 307/308 to redirect POSTs containing passwords/OTPs from AS to client callback.
- [ ] Browser cookies use `Secure`, `HttpOnly`, `SameSite`, and CSRF protection appropriate to GET callbacks or `form_post`; security flags are not carelessly weakened.
- [ ] Server-side web app/SPA/BFF/native client architecture matches threat model; public clients do not rely on embedded client secrets.
- [ ] Native apps prefer external user-agents, app-claimed HTTPS/custom schemes/loopback per RFC 8252, and PKCE.
- [ ] Reverse proxies trust forwarded headers only from managed proxies; attacker `Host` headers cannot construct redirect URIs.
- [ ] CORS and redirect URI validation are handled as **two distinct problems**.
- [ ] Never log authorization codes, state, PKCE verifiers, nonces, access/refresh/ID tokens, or full callback URLs.
- [ ] Tests cover state mismatch, open redirects, prefix collisions, wrong issuers, PKCE failures, replay, cookie/SameSite, 307 credential leaks, and wrong audiences.

## 21. Self-check questions

**1. Is the user-agent a fifth OAuth 2.0 role?** No. OAuth 2.0 has four core roles; the user-agent is the medium enabling users and clients/ASs to interact via redirects.

**2. Are the authorization endpoint and redirect URI the same place?** No. The authorization endpoint belongs to the AS; the redirect URI is the client's callback.

**3. Is it appropriate for the AS to return an access token directly in the callback URL during Authorization Code Flow?** No. The AS returns an authorization code; the client exchanges it at the token endpoint with required checks.

**4. Why shouldn't `redirect_uri` permit arbitrary prefixes or wildcards?** Because an attacker can pick a URI sharing the prefix or another host to capture codes/responses unintentionally.

**5. What is `state` used for?** Binding callbacks to the initiating authorization transaction/browser, helping prevent CSRF and session confusion.

**6. Where are PKCE `code_challenge` and `code_verifier` sent?** Challenge in the authorization request; verifier in the token request so the AS checks code binding.

**7. If a callback has a syntactically valid code but wrong state, should the client exchange the code?** No. It must reject before calling the token endpoint.

**8. Can an OAuth client sign in a user with an ID token and then send that ID token as Bearer to the Orders API?** No. ID tokens are for the OIDC client; APIs must receive access tokens matching their audience/profile.

**9. Does CORS replace redirect URI validation?** No. CORS governs cross-origin fetches; redirect URI validation limits where the AS sends authorization responses.

**10. Why shouldn't an AS use HTTP 307 after a password POST to redirect to the client callback?** 307 preserves method/body, risking forwarding the password/OTP to the callback.

**11. Can a native app using a loopback redirect vary its port dynamically?** Yes, under the RFC 8252 native loopback exception; never relax other URI components or omit PKCE.

**12. Because the browser sees the code in the URL, does that mean the code needs no protection?** No. The code still needs short lifetime, single-use, PKCE, state, and log/referrer leak protection.

**13. What extra checks does multi-provider OAuth need?** Binding issuer/AS to transactions and defending against AS mix-up; never choosing token endpoints from untrusted callback parameters.

**14. Does successful login automatically grant permission to view every order?** No. The AS decides granted scopes; the RS still checks audience, scope, and policy on each order.

**15. Is `SameSite=Lax` always suitable for every OIDC callback mode?** No. Cross-site `form_post` and other flows have different cookie requirements; design per response mode and CSRF defense.

**16. Can a client rely on a URL opened by the user-agent to confirm MFA completed?** No. The AS must authenticate per policy, and the client only establishes sessions after verifying grant/token/OIDC checks.

## 22. Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** four OAuth roles, authorization endpoint, redirection endpoint, authorization code grant, state.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_challenge`, `code_verifier`, protecting codes over front-channel.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agent, app-claimed HTTPS, private-use schemes, and loopback redirect/port exception.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** `iss` parameter in authorization responses to prevent mix-up.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** redirect URIs, PKCE, CSRF, mix-up, redirect codes, and modern flow security.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying intended resource/audience when requesting permissions.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests:** protecting and transmitting authorization request parameters via a pushed request mechanism when supported by AS.
- **RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR):** integrity-protected representation of authorization requests per profile.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending access tokens to resource servers and risks of token exposure via URIs/logs.
- **OpenID Connect Core 1.0:** ID token, nonce, OAuth-based login, authorization responses, and callback checks.
- **OWASP OAuth 2.0 Security Cheat Sheet:** implementation controls for redirects, state, PKCE, and token protection.

**Conclusion:** the user-agent guides the user through the authorization server and back to the client, yet it **is neither the authenticating nor the authorizing party**. Treat redirects as a **trust boundary**: the AS only sends responses to **registered redirect URIs**, the client only exchanges codes after verifying **state, PKCE, and issuer binding**, and then uses an **access token with the proper audience/scope** at the API. A smooth redirect or a callback containing `code` **is not enough** to prove the user was authorized; every step must be verified and credentials must never leak through URLs, logs, or secondary redirects.
