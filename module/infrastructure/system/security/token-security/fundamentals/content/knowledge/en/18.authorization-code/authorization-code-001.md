# Authorization request parameters

In the **OAuth 2.0 Authorization Code Flow**, the client does not start by sending the user's password or requesting an access token directly from the browser. It redirects the user to the **authorization endpoint** of the authorization server (AS) along with a set of parameters describing **which client is requesting access, which response to receive, where to return the result, the requested scope of permissions, and how to bind the result to the initiating session**.

For example, an order management application wants to sign in a user via OpenID Connect (OIDC) and then call the Orders API. An initial request might include `response_type=code`, `client_id`, `redirect_uri`, `scope=openid orders.read`, `state`, `code_challenge`, and `code_challenge_method=S256`. If the client gets a critical parameter wrong, the authorization code could be stolen, returned to the wrong destination, bound to the wrong session, or fail during token exchange.

This lesson belongs to the **Authorization Code** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The focus is on **authorization request parameters** and their relationship to trust models, issuing and verifying access/refresh tokens, JWT/opaque tokens, audience, scope, OAuth 2.0/OIDC, storage, revocation, and preventing token theft/replay.

> **Principle:** An authorization request is a **request for permission**, not permission already granted. The authorization server must independently verify the client, redirect URI, PKCE, grant/consent, and policy; the resource server must independently verify the access token and enforce authorization when an actual request arrives.

## 1. Placing the authorization request in the flow

The roles:

- **Resource owner:** the entity holding authority over the data, typically the user.
- **Client:** the application requesting access to resources on behalf of the user or under a supported grant.
- **Authorization server (AS)/OpenID Provider (OP):** the party that authenticates the user when needed, decides whether to grant access, and issues authorization codes and tokens.
- **Resource server (RS):** the API that accepts access tokens with the right issuer, audience, scope, and resource policy.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OAuth/OIDC client
    participant AS as Authorization server / OP
    participant RS as Orders API
    U->>C: Select Sign in / Connect data
    C->>C: Generate state, PKCE verifier/challenge, nonce if OIDC
    C->>AS: Authorization request (response_type=code, ...)
    AS->>U: Authenticate and/or prompt consent per policy
    U-->>AS: Complete interaction
    AS-->>C: Redirect to redirect_uri with code + state
    C->>C: Verify state/issuer and original transaction
    C->>AS: POST token endpoint (code + code_verifier)
    AS-->>C: Access token, optional refresh token, ID token if OIDC
    C->>RS: Send access token to the intended API
    RS->>RS: Verify token + resource authorization
    RS-->>C: Data or 401/403
~~~

**Two HTTP requests must be distinguished:**

1. **Authorization request:** goes through the user-agent (browser) to the **authorization endpoint**, usually a `GET` with query parameters; the primary result is an **authorization code** or an error.
2. **Token request:** the client sends a `POST` to the **token endpoint**, exchanging the code and PKCE verifier for tokens; a confidential client must also perform client authentication as required.

Do not send `code_verifier`, a client secret, or a refresh token in the authorization request query. `code_verifier` must only be sent to the **token endpoint** when exchanging the code.

## 2. What does a complete authorization request look like?

Suppose an SPA is registered with the AS:

| Value | Example |
| --- | --- |
| Authorization endpoint | `https://auth.example.com/oauth2/authorize` |
| Client ID | `orders-spa` |
| Redirect URI | `https://app.example.com/auth/callback` |
| Intended resource/API | `https://api.example.com/orders` |
| Requested permissions | `openid profile orders.read` |
| OAuth client type | Public client, using Authorization Code + PKCE |

Illustrative request wrapped across lines for readability:

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=orders-spa
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fauth%2Fcallback
  &scope=openid%20profile%20orders.read
  &state=<cryptographically-random-value>
  &code_challenge=<base64url-sha256-of-verifier>
  &code_challenge_method=S256
  &nonce=<cryptographically-random-oidc-nonce>
  &resource=https%3A%2F%2Fapi.example.com%2Forders HTTP/1.1
Host: auth.example.com
~~~

In an actual request, the query string must be on **a single line**, each value must be URL-encoded, and `resource` should only be used when the AS supports **RFC 8707**. `nonce` belongs to OIDC and is useful when the client uses `scope=openid`. The placeholders are not allowed in production; the client must generate them using a cryptographic random source.

### 2.1. Parameter summary table

| Parameter | Role | Requirement level / context |
| --- | --- | --- |
| **`response_type=code`** | Requests an authorization code | Required for the Authorization Code Flow |
| **`client_id`** | Identifies the client registration at the AS | Required |
| **`redirect_uri`** | Address that receives the authorization response | Required in OIDC Code Flow; OAuth 2.0 has rules depending on registration |
| **`scope`** | Requested permission scope; `openid` if using OIDC | Depends on profile; `openid` is required for OIDC requests |
| **`state`** | Binds the response to the transaction initiated by the client | Strongly recommended by OAuth; used in browser flows per anti-CSRF/mix-up policy |
| **`code_challenge`** | PKCE commitment derived from the secret `code_verifier` | Required when using PKCE; mandated by modern profiles/policies for public clients |
| **`code_challenge_method=S256`** | Specifies how the challenge is generated | Should use `S256`, never downgrade arbitrarily to `plain` |
| **`nonce`** | Binds an OIDC event to the ID token | Optional in OIDC Code Flow, should be used when additional anti-replay/mix-up protection is needed |
| **`prompt`, `max_age`** | Controls OIDC interaction/authentication freshness requirements | Optional, only when using OIDC and supported by the provider |
| **`login_hint`, `acr_values`** | Hints the account or desired authentication assurance level | Optional in OIDC; actual results must be verified |
| **`resource`** | Specifies the desired resource indicator/audience | RFC 8707 extension when supported by the AS |
| **`authorization_details`** | Requests rich, structured authorization permissions | RFC 9396 extension when supported by the AS |
| **`response_mode`** | Selects how the AS delivers the authorization response | Optional based on OIDC/OAuth response-mode support |
| **`request`, `request_uri`** | Request Object (JAR) or reference to a pushed request (PAR) | Only when the AS/client implements the corresponding extension |

**Putting a parameter in the URL does not mean the AS will grant the corresponding permission.** The AS must verify client registration, requested permissions, user consent, policy, and token limits. Unsupported parameters may be rejected, ignored per specification, or behave differently depending on the profile; the client needs to understand the contract of the **specific issuer**.

## 3. `response_type=code`: distinguishing a code from an access token

~~~text
response_type=code
~~~

This value asks the AS to return an **authorization code**, not an access token directly from the authorization endpoint. An authorization code:

- Has a **short** lifetime and is single-use as required by the protocol;
- Is bound to the `client_id`, redirect URI, and PKCE challenge when present;
- Is not a credential for calling the Orders API;
- Must be exchanged by the client at the token endpoint using a valid request.

**Do not confuse `response_type` with `grant_type`:**

~~~text
Authorization endpoint:
  response_type=code

Token endpoint:
  grant_type=authorization_code
~~~

Values such as `response_type=token` or combinations of multiple response types belong to other flows. For modern clients, Authorization Code + PKCE is generally preferred over issuing access tokens directly in the front-channel (implicit flow), reducing the risk of tokens appearing in browser redirects.

## 4. `client_id`: a client identifier, not a client secret

~~~text
client_id=orders-spa
~~~

`client_id` is an identifier issued by the AS when registering an OAuth client. It is **not a secret** and may appear in URLs, logs, and browser history. The AS uses it to:

- Look up the client registration and client type: **public** or **confidential**;
- Verify registered redirect URIs;
- Check allowed grant/response types, scopes, token policies, and PKCE requirements;
- Apply client-specific settings such as response modes, OIDC claims, and authentication method.

A **public client** (SPA/native) cannot keep a client secret secure in code distributed to users. Do not put `client_secret` in JavaScript or in the authorization request.

A **confidential client** (BFF/Java server) can keep credentials on the backend and **authenticate at the token endpoint** using a client secret, `private_key_jwt`, mTLS, or another registered method. The presence of `client_id` in the URL **does not prove** that the caller owns the confidential client.

## 5. `redirect_uri`: the boundary against authorization code theft

~~~text
redirect_uri=https://app.example.com/auth/callback
~~~

After the user completes authorization, the AS redirects the user-agent to this URI with `code`/`state` or an error. Because a code could be exchanged for tokens if proper bindings are missing, the **redirect URI is a critical security boundary**.

### 5.1. Accept only registered addresses

The AS must compare the redirect URI according to registration/profile rules. For standard HTTP redirect URIs, **exact string matching** is the safe standard approach; do not use host wildcards, patterns with attacker-controlled subdomains, or substring comparisons.

| Configuration | Assessment | Explanation |
| --- | --- | --- |
| `https://app.example.com/auth/callback` | Appropriate when exact-registered | HTTPS and a fixed response-handling path |
| `https://*.example.com/callback` | Should not be used | An untrusted subdomain could receive the code |
| `https://app.example.com/redirect?to=...` | High risk if open redirect | The code could be forwarded elsewhere |
| `https://attacker.example/callback` | Must not be accepted | Not part of client registration |
| `http://127.0.0.1:<dynamic-port>/callback` | Conditional exception for native apps | Loopback redirect per RFC 8252 with separate registration/port rules |

Per RFC 9700, URI matching must follow exact matching principles, with a **limited exception for the port of loopback redirects in native apps**. Do not generalize that exception to web SPAs or wildcard hostnames.

### 5.2. Return the exact `redirect_uri` when exchanging the code

In OAuth 2.0, when an authorization request includes `redirect_uri`, the token request must use the exact same value if required, and the AS must bind the code to the redirect URI per contract.

~~~text
Authorization request:
  redirect_uri=https://app.example.com/auth/callback

Token request:
  redirect_uri=https://app.example.com/auth/callback
~~~

Do not replace it with an internal URL like `http://localhost:8080` during token exchange unless that is actually the registered URI for the flow. Behind a reverse proxy, configure a **trusted public origin**; do not construct redirect URIs from spoofed `X-Forwarded-Host` or caller `Host` headers.

### 5.3. Do not use the redirect endpoint as an open redirect

If the callback accepts `?next=https://attacker.example` and redirects freely, the code, `state`, or token response could leak via the URL/referrer or lose context. The callback should process the code, strip the query from the browser URL, and only navigate to **local allowlisted paths**. Do not put bearer access tokens in redirect queries.

## 6. `scope`: requesting permissions, not guaranteed rights

~~~text
scope=openid profile orders.read
~~~

`scope` is a **space-separated** list of scope values, URL-encoded in the query. The AS checks whether the requested scopes fall within the client's registered scope, user/consent, and policy. The token response may grant a **narrower set of permissions** than requested.

| Scope value | Profile-dependent meaning |
| --- | --- |
| `openid` | Marks the request as an **OIDC authentication request** |
| `profile` | OIDC scope requesting profile claims per specification/consent |
| `email` | OIDC scope related to email claims |
| `orders.read` | Illustrative API scope; semantics defined by AS/RS |
| `orders.write` | Illustrative API scope for write operations |
| `offline_access` | OIDC scope related to requesting offline access per OP policy |

**`offline_access` does not guarantee that a refresh token will be issued.** The OP decides based on grant, client type, consent, session, and policy; OIDC has specific requirements when requesting offline access, such as conditions related to `prompt=consent`.

The client must not assume "I sent `scope=orders.write`, so the token definitely has write permission." When using an access token, the resource server must check the **actually granted scope** or introspection metadata, as well as tenant/ownership permissions.

### 6.1. Scope is not identical to role

A `scope=orders.read` permits evaluating read functionality on the Orders API, but it does not automatically grant permission to read **all** orders of every tenant. `ROLE_ADMIN` may be a contextual internal permission and cannot simply be inferred from the scope requested by the client.

~~~text
Authorization request: scope=orders.read
Access token:          scope=orders.read, tenant_id=acme
API request:           GET /tenants/globex/orders/42

Conclusion: DENY if the token/user does not have permission on Globex.
~~~

## 7. `state`: binding the callback to the original transaction

~~~text
state=<unguessable-random-value>
~~~

`state` is an opaque value generated by the **client** before redirecting, used to correlate the authorization response with the **authorization request/session** that was initiated. When the callback arrives, the client must verify that the received `state` matches a pending transaction and **has not been used**.

### 7.1. Why does `state` matter?

If a client accepts any `code` in the callback without binding it to an initiating session, an attacker can try to direct a victim's browser to a callback containing the attacker's code or mix responses across issuers. The result can be **login CSRF**, session confusion, or grant mix-up.

`state` must not be treated as a user ID, API authorization credential, access token, or a place to store secrets in the URL. It is solely a **correlation/CSRF value**, yet it still needs to be sufficiently unpredictable and short-lived.

### 7.2. Secure practices

1. Generate `state` using a **CSPRNG** (e.g., 128–256 random bits), not timestamps or `Math.random()`.
2. Store a transaction record bound to the session/tab containing `state`, issuer, client, redirect URI, PKCE verifier, nonce, and creation timestamp.
3. On callback, compare `state` with the transaction; if missing, mismatched, expired, already used, or ambiguous due to multiple values, **reject**.
4. Mark the transaction as consumed and delete PKCE data after processing; do not allow callback replay.
5. If multiple issuers are supported, `state` needs to be bound to the **expected issuer**; add mix-up defenses per RFC 9207/profile.

In OAuth 2.0, `state` is **recommended** rather than strictly mandatory for every model. Some profiles rely on PKCE and other binding mechanisms to satisfy CSRF protection. However, **for browser applications, using `state` properly is a clear and easily testable design practice**.

### 7.3. Do not embed an unchecked business return URL in `state`

Wrong:

~~~text
state=https://attacker.example/receive
~~~

If the client redirects to the URL in `state` after the callback without validation, it creates an **open redirect**. Keep `state` as a random value mapped to an **allowlisted local path** in the server/client transaction, and never redirect to arbitrary origins.

## 8. PKCE: `code_challenge` and `code_challenge_method`

**Proof Key for Code Exchange (PKCE, RFC 7636)** binds an authorization code to a secret generated by the client before starting the authorization request. This prevents a party that only intercepts the authorization code from exchanging it for tokens without knowing `code_verifier`.

~~~mermaid
flowchart LR
    A["Client generates random\ncode_verifier"] --> B["code_challenge =\nBASE64URL(SHA256(verifier))"]
    B --> C["Authorization request:\nchallenge + S256"]
    C --> D["AS binds challenge\nto authorization code"]
    D --> E["Token request:\ncode + code_verifier"]
    E --> F{"AS verifies\nchallenge matches?"}
    F -->|No| G["Reject token request"]
    F -->|Yes| H["Continue verifying\ngrant/client/redirect"]
~~~

### 8.1. Parameters sent to the authorization endpoint

~~~text
code_challenge=<base64url-encoded-sha256-verifier>
code_challenge_method=S256
~~~

The `code_verifier` value **must not be sent in the authorization request**. It only appears in the **token request**, where the AS recomputes and compares it against the challenge stored with the code.

Per RFC 7636, a code verifier consists of 43–128 unreserved characters from `[A-Z]`, `[a-z]`, `[0-9]`, `-`, `.`, `_`, `~`. A common approach is generating 32 random bytes and Base64url-encoding without padding to obtain 43 characters.

### 8.2. How is S256 computed?

\[
\texttt{code\_challenge}
= \operatorname{BASE64URL\_NO\_PAD}
\bigl(\operatorname{SHA256}(\operatorname{ASCII}(\texttt{code\_verifier}))\bigr)
\]

**Do not confuse `code_challenge` with `state` or `nonce`.** These values have distinct responsibilities and should be generated independently.

### 8.3. Why avoid `plain`?

`code_challenge_method=plain` is a historical option in PKCE, but it does not provide strong protection if an attacker observes the authorization request and intercepts the code under the relevant threat model. Modern profiles/best practices prefer **`S256`**. A client must not silently downgrade from S256 to plain upon AS errors without an approved policy.

**PKCE does not prove who the user is**, nor does it replace user authentication, MFA, redirect URI validation, state/CSRF defense, or client authentication for confidential clients. It protects the **code exchange step** against a class of code interception attacks.

## 9. `nonce` in the OIDC Authorization Code Flow

When `scope` includes `openid`, the OP may issue an **ID token** at the token endpoint. `nonce` is a value generated by the OIDC client to bind the ID token to an authentication session/request, mitigating replay and transaction confusion.

~~~text
scope=openid profile
nonce=<unguessable-random-nonce>
~~~

In the **OIDC Code Flow**, `nonce` may be optional per OIDC Core, but if the client sent `nonce`, it must **verify the `nonce` value inside the ID token** after validating the ID token (issuer, signature, audience, expiry, and other required claims).

| Value | Created by | Verified where? | Protects against what? |
| --- | --- | --- | --- |
| `state` | Client | Authorization response callback | Response/session correlation and CSRF/mix-up defenses |
| `code_verifier` + PKCE challenge | Client | Token endpoint verifies verifier | Authorization code interception |
| `nonce` | OIDC client | ID token validation at client | Binds ID token to the authentication request |

The ID token is intended for the **OIDC client**, typically with `aud=client_id`; the access token is intended for the **resource server/API**, typically with its own audience. Do not use an ID token as a Bearer token to call an API simply because the nonce matches.

## 10. `prompt`, `max_age`, `login_hint`, and `acr_values`

The parameters below belong to the **OIDC Authentication Request**, not mandatory fields of a pure OAuth Authorization Code Flow:

| Parameter | Example | Meaning | Notes |
| --- | --- | --- | --- |
| `prompt` | `login` | Requests the OP to prompt re-authentication | Does not prove MFA was completed |
| `prompt` | `consent` | Requests displaying consent per OP policy | Does not allow the client to self-grant scopes |
| `prompt` | `none` | Requests no interactive UI to be shown | May return `login_required` or `interaction_required` |
| `prompt` | `select_account` | Requests the OP to allow account selection | Behavior depends on OP |
| `max_age` | `300` | Requires authentication freshness of at most 300 seconds | Client must check `auth_time` in the ID token |
| `login_hint` | `user@example.com` | Hints the account to the OP | Not proof of identity |
| `acr_values` | `urn:example:loa:2` | Requests desired authentication assurance/context level | Client needs to verify returned `acr` or matching policy |
| `ui_locales` | `vi en` | UI language hint | Not a security control |

### 10.1. `max_age` is not the access token TTL

Suppose a user logs in at 09:00. At 10:00, the client requests `max_age=300` for a sensitive action. The client needs to rely on **`auth_time` attested by the OP** and policy to check authentication freshness; **do not use `iat` of the access token or ID token as a substitute**.

`prompt=login` requests re-authentication, but **does not inherently guarantee MFA**. If the business logic requires step-up authentication, there must be a contract for `acr`/`amr`, OP rules, and proper verification of the result.

### 10.2. `prompt=none` is not a guaranteed login mechanism

If the OP has no suitable SSO session or must obtain consent/step-up, it may return an error instead of a code. Browsers may block third-party cookies/iframes; therefore, one should not rely on silent iframe flows as a guaranteed way to restore a session without interaction.

## 11. `resource`: which API is the access token requested for?

OAuth scopes are not always sufficient to indicate the **resource server/audience**. **RFC 8707 — Resource Indicators for OAuth 2.0** defines the `resource` parameter so the client can request a token targeted at a specific resource when supported by the AS.

~~~text
resource=https://api.example.com/orders
~~~

The AS may use `resource` to determine the audience and scope down the token. However, **the client does not have the right to supply any arbitrary URL and receive a token to access it**: the resource indicator must be accepted by the AS based on registration, consent/grant, and policy.

| Concept | Example | Who makes the final decision? |
| --- | --- | --- |
| Requested scope | `orders.read` | AS grants per grant/policy; RS enforces permissions |
| Requested resource | `https://api.example.com/orders` | AS determines allowed targets |
| Token audience (`aud`) | `https://api.example.com/orders` | Issued by AS, must be validated by RS |

If a client sends an access token to the Payments API when the token only has `aud` for the Orders API, the Payments API must reject it **even if the signature is valid**.

**RFC 8707 permits multiple `resource` parameters in some cases**, though whether a token is issued for multiple resources depends on policy. Clients and APIs must not infer audience solely from the initial request; they must check the actual token/introspection result.

### 11.1. Resource indicator differs from `redirect_uri`

`redirect_uri` is where **the client receives the code**. `resource` is where **the access token is intended to be used**. They can be two different domains:

~~~text
redirect_uri = https://app.example.com/auth/callback
resource     = https://api.example.com/orders
~~~

Do not put an API URL into `redirect_uri` or make a callback URL the resource audience unless that is genuinely the AS contract.

## 12. `authorization_details`: structured authorization requests

When simple scopes like `payments.write` cannot describe enough context (amount, recipient, transaction type), **Rich Authorization Requests (RAR, RFC 9396)** provide the `authorization_details` parameter.

**Illustrative** JSON example before URL-encoding:

~~~json
[
  {
    "type": "payment_initiation",
    "actions": ["initiate"],
    "locations": ["https://api.example.com/payments"],
    "instructedAmount": {
      "currency": "VND",
      "amount": "500000"
    }
  }
]
~~~

The AS must understand the **registered/agreed `type`**, evaluate policies and consent, and issue an appropriate token/authorization details. The business fields in the example are **not a universal mandatory schema for every RAR profile**.

**Do not treat JSON sent by the client as granted permission.** The RS must verify the permissions/constraints actually confirmed by the AS, while also checking resource data, transaction binding, and replay risk.

For requests containing substantial sensitive data, **do not send huge JSON payloads or PII in the URL**. Consider PAR/JAR and minimizing data exposed in the front-channel if infrastructure supports it.

## 13. `response_mode`: how does the AS bring the code back?

By default in the Authorization Code Flow, the AS typically returns the result via **query parameters** at `redirect_uri`:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/auth/callback?code=<one-time-code>&state=<matching-state>
Cache-Control: no-store
~~~

Some OPs support `response_mode=form_post` to submit the response via an HTML form POST to the callback, or **JWT Secured Authorization Response Mode (JARM)** with a profile-signed response.

| Response mode | Meaning | Notes |
| --- | --- | --- |
| `query` | Code/state in the redirect URI query | Clean the URL, avoid logs/referrer leaks and open redirects |
| `form_post` | Browser POSTs response via an HTML form | Requires a POST callback endpoint and flow-appropriate CSRF protection |
| `jwt`/JARM modes | Authorization response packaged/signed as a JWT | Requires validating issuer, audience, signature, expiration, and state |

Do not arbitrarily set a `response_mode` unsupported by the AS. **Do not use a fragment containing an access token** as a shortcut back to the implicit flow.

### 13.1. Callback receives an error instead of a code

For example, the user denies consent:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/auth/callback?error=access_denied&state=<matching-state>
~~~

The client must verify `state` even when receiving an error, cancel/close the transaction appropriately, and display a safe message. Do not assume every callback carries `code`; also never insert an unsanitized `error_description` directly into HTML via `innerHTML`.

## 14. PAR and JAR: protecting complex requests

When an authorization request has many parameters or sensitive data, a long URL can be logged, altered, copied, or exceed browser/proxy limits. Two useful extensions:

### 14.1. Pushed Authorization Requests (PAR, RFC 9126)

The client sends the authorization request **directly over the back-channel** to the AS PAR endpoint, receives a temporary `request_uri`, and directs the user-agent to the authorization endpoint with that reference.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client/BFF
    participant AS as Authorization server
    participant B as Browser
    C->>AS: POST PAR endpoint: registered params + PKCE
    AS->>AS: Validate client/request per policy
    AS-->>C: request_uri + expires_in
    C->>B: Redirect browser to authorize URL
    B->>AS: GET /authorize?client_id=...&request_uri=...
    AS->>AS: Retrieve pushed request and validate
    AS-->>B: Login/consent then callback with code/state
~~~

A resulting browser authorization request might look like:

~~~text
https://auth.example.com/oauth2/authorize
  ?client_id=orders-bff
  &request_uri=urn%3Aietf%3Aparams%3Aoauth%3Arequest_uri%3A...
~~~

`request_uri` in PAR is an **AS-issued, time-limited reference**, not an arbitrary URL that a caller asks the AS to fetch. How the client authenticates at the PAR endpoint depends on the client type/profile; the AS must still bind the parameters to the client.

### 14.2. JWT-Secured Authorization Request (JAR, RFC 9101)

JAR uses a **JWT Request Object** to encapsulate and optionally protect the integrity/authenticity of the authorization request per profile. The AS must verify issuer/audience, signature/algorithms, expiration, and appropriate claim-processing rules.

**PAR and JAR can be combined**, though they solve different problems:

- **PAR:** reduces sensitive parameters/long URLs in the front-channel and lets the AS validate the request before the browser is redirected.
- **JAR:** binds authorization request contents via a signed/verified object.

Do not blindly trust any JWT in `request`; do not accept an arbitrary `request_uri` from a caller as a network endpoint to fetch, which would enable SSRF.

## 15. Building an authorization request securely in JavaScript

The snippet below illustrates a **public SPA client** generating `state`, PKCE verifier/challenge, and `nonce` using Web Crypto, then storing a **short-lived authorization transaction** to verify the callback after redirect. Client registration, issuer, and URLs are trusted constants. This is illustrative code and must be combined with a vetted OAuth/OIDC library in real production systems.

~~~javascript
const AS_AUTHORIZE = "https://auth.example.com/oauth2/authorize";
const ISSUER = "https://auth.example.com";
const CLIENT_ID = "orders-spa";
const REDIRECT_URI = "https://app.example.com/auth/callback";
const ORDERS_RESOURCE = "https://api.example.com/orders";

function randomBase64Url(byteLength = 32) {
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);
  let binary = "";
  for (const b of bytes) binary += String.fromCharCode(b);
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

async function pkceS256(verifier) {
  const input = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest("SHA-256", input);
  let binary = "";
  for (const b of new Uint8Array(digest)) {
    binary += String.fromCharCode(b);
  }
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

export async function beginAuthorization() {
  const state = randomBase64Url();
  const nonce = randomBase64Url();
  const verifier = randomBase64Url();
  const challenge = await pkceS256(verifier);

  const pending = {
    issuer: ISSUER,
    redirectUri: REDIRECT_URI,
    verifier,
    nonce,
    createdAt: Date.now()
  };

  // Only keep the short-lived transaction across the redirect.
  // DO NOT store access/refresh tokens in sessionStorage.
  sessionStorage.setItem(
    "oauth.tx." + state,
    JSON.stringify(pending)
  );

  const url = new URL(AS_AUTHORIZE);
  url.searchParams.set("response_type", "code");
  url.searchParams.set("client_id", CLIENT_ID);
  url.searchParams.set("redirect_uri", REDIRECT_URI);
  url.searchParams.set("scope", "openid profile orders.read");
  url.searchParams.set("state", state);
  url.searchParams.set("code_challenge", challenge);
  url.searchParams.set("code_challenge_method", "S256");
  url.searchParams.set("nonce", nonce);

  // Enable only if the AS is configured to support RFC 8707.
  url.searchParams.set("resource", ORDERS_RESOURCE);
  location.assign(url.toString());
}
~~~

### 15.1. Why store the transaction in `sessionStorage`?

After a full-page redirect to the AS, the previous JavaScript document is typically destroyed. **`code_verifier` must survive until the callback receives the code**; `state` and `nonce` must also be compared. Some SPA libraries use per-tab storage for the **short-lived transaction**; this is **different** from persisting access/refresh tokens in Web Storage.

However, `sessionStorage` is still accessible to same-origin scripts; **XSS can steal the PKCE verifier**. A BFF can hold the transaction in a server-side session to limit secrets in the browser. Always delete the transaction after processing, enforce a short TTL, and never serialize this data into logs.

### 15.2. When the callback returns

Client pseudocode:

~~~text
1. Parse callback query or registered response mode.
2. Read state; if missing or no matching transaction -> reject.
3. Check that transaction is unexpired, and matches expected issuer and redirectUri.
4. If the AS supports iss in the authorization response (RFC 9207):
   must match expected issuer; prevent mix-up per profile.
5. If error is present: handle error and terminate transaction.
6. If code is present: mark transaction as used, retrieve verifier.
7. POST to token endpoint with matching client/grant/redirect and verifier.
8. If OIDC: verify ID token (iss, aud, exp, nonce, etc.).
9. Store access token securely and send only to the resource with matching audience.
10. Remove code/state/error from displayed URL; do not log credentials.
~~~

In practice, use an OAuth2/OIDC library with proper PKCE, state, issuer binding, and token validation support; do not hand-roll protocol security parsers in a few lines of code and treat an example as a production library.

## 16. Token request: matching parameters, never mixing the two endpoints

After the authorization response:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/auth/callback?code=<one-time-code>&state=<matching-state>
~~~

The public SPA client sends the code exchange request (when the AS allows public clients to call the token endpoint directly with appropriate CORS configuration):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code
&client_id=orders-spa
&code=<authorization-code>
&redirect_uri=https%3A%2F%2Fapp.example.com%2Fauth%2Fcallback
&code_verifier=<original-pkce-verifier>
~~~

The body above is wrapped **for illustration only**; an actual form request must be encoded properly as a single string. A **confidential client** performs registered client authentication at the token endpoint and should still use PKCE.

Illustrative token response:

~~~json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read",
  "id_token": "<oidc-id-token-if-openid-request>"
}
~~~

A refresh token may be issued **per policy**, not as a mandatory outcome of every authorization code exchange. `id_token` is only present per the OIDC profile/flow; the access token may be JWT or opaque.

**Note:** `expires_in` is the token validity duration in the response, not an authorization request parameter. `exp`, `iat`, `nbf`, and `aud` are typically token claims/metadata, **not values the client can freely set** in the authorization request.

## 17. Authorization response `iss` and mix-up protection across multiple issuers

If a client signs in with multiple AS/OPs, an attacker may try to **swap authorization responses** across issuers. Accepting only `code` and `state` without strictly binding the endpoint/issuer can cause the client to send the code or verifier to the wrong destination.

**RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification** defines the `iss` authorization response parameter, enabling the client to match the issuer returning the response against the issuer of the initiated transaction.

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/auth/callback
  ?code=<code>
  &state=<matching-state>
  &iss=https%3A%2F%2Fauth.example.com
~~~

The example is wrapped for readability. When the AS/profile supports `iss`:

- The client saves the **expected issuer** in the transaction at startup.
- The callback compares the returned `iss` against the registered issuer, never trusting an arbitrary issuer from the response to discover a token endpoint.
- If `iss` mismatches or is missing in violation of the contract, **reject** rather than continuing.
- The token endpoint URL must also come from trusted metadata for the **corresponding issuer**.

For legacy ASs that do not support `iss`, a multi-issuer client must apply **equivalent mix-up defenses** per profile/threat model, such as distinct redirect URIs per issuer and strict request/issuer binding. Never send a code to a token endpoint obtained from unverified data.

## 18. Storing and protecting authorization codes, state, and tokens

Each value has a different lifecycle and risk profile:

| Value | Travels via browser URL? | Where should it be kept? | When to discard? |
| --- | --- | --- | --- |
| `client_id` | Yes | Public config | Not a secret |
| `state` | Yes | Short-lived session-bound transaction | After callback/timeout |
| `code_challenge` | Yes | Can be public in the request | After AS completes grant |
| `code_verifier` | **No** in authorization URL | Protected client/BFF transaction | After token exchange/timeout |
| Authorization code | Yes in callback URL query in query mode | Process once, do not store long-term | Immediately after code exchange |
| OIDC `nonce` | Yes | Client/BFF transaction | After validating ID token |
| Access token | **No** in authorization request URL | Suitable memory/vault/BFF token store | Upon expiration/logout/revocation |
| Refresh token | **No** in authorization URL/API calls | Protected store per client type | Rotation/revocation/expiration |
| Client secret | **No** in frontend/authorization URL | Backend secret manager | Rotation per policy |

**Never record authorization codes, code verifiers, access tokens, or refresh tokens in access logs, analytics, query history, tracing, or bug reports.** A callback query containing a code should be processed promptly and cleaned from the URL using an appropriate mechanism after validating the response; server/proxy logs must still be protected.

### 18.1. XSS and cross-origin handling

XSS on an SPA can read transaction storage or hijack the application while authorization is in progress. XSS prevention, CSP/Trusted Types where applicable, restricting third-party scripts, and controlling redirects are critical layers of defense.

CORS only governs browser cross-origin access; it **does not authenticate a client** and does not replace PKCE, state, or token validation. A token endpoint for an SPA only supports CORS per AS policy; a BFF can perform token exchange server-to-server.

## 19. Common errors and handling

| Error | When does it appear? | How to handle |
| --- | --- | --- |
| `invalid_request` | Missing/wrong parameter, malformed request | Check `response_type`, `client_id`, redirect, PKCE, encoding |
| `unauthorized_client` | Client not permitted to use response/grant type | Fix registration/policy, do not relax permissions |
| `invalid_scope` | Scope unsupported/disallowed | Request valid scopes per AS and consent |
| `access_denied` | User/AS denied grant | Handle UX gracefully, do not force-retry grant requests |
| `login_required` | OIDC `prompt=none` cannot sign in silently | Use interactive sign-in when permitted |
| `consent_required` | OIDC needs consent but request forbids interaction | Allow consent through a valid flow |
| `invalid_grant` at token endpoint | Code expired, already used, wrong redirect/client/PKCE | Start a new flow, do not replay the code |
| `invalid_client` at token endpoint | Client authentication failed | Check secret/key/mTLS on the backend |
| `state` mismatch | Callback not bound to transaction | Reject, alert, and delete transaction |
| `iss` differs from expected issuer | Mix-up or multi-AS misconfiguration | Reject, do not send code/verifier to unknown token endpoint |
| Callback missing code, has error | AS returned an error | Verify `state` and handle safely |

### 19.1. The AS must not redirect freely on invalid redirect URI

If a request contains an invalid `redirect_uri`, the AS **must not** send an authorization code or an error containing sensitive data to an attacker's URI. The AS should display a safe error directly or handle it per profile **without redirecting to an unverified URI**.

### 19.2. HTTP errors are distinct from authorization response errors

The authorization endpoint may redirect to the callback with `error=access_denied`, whereas the token endpoint typically returns a JSON error with an appropriate HTTP 400/401. Do not confuse a front-channel `state` error with a Bearer `401 invalid_token` from the resource server during an API call.

## 20. Real-world scenarios

**Scenario A — Code leaked via browser history while PKCE is active.**

An attacker learns the authorization code but **does not have the code verifier**. The AS rejects the attacker's token request because the challenge does not match. The client still needs to protect the code URL, since PKCE is not an excuse to log or expose codes.

**Scenario B — Redirect URI is an open redirect.**

The client registers `https://app.example.com/redirect`, but the endpoint allows `?to=https://attacker.example`. This is a dangerous design; use a fixed callback, do not forward codes to other origins, and enforce exact matching at the AS.

**Scenario C — App sends `scope=orders.write` but receives `orders.read`.**

The AS only grants allowed scopes. The client must not ignore the granted scope; the API rejects write operations when the token lacks sufficient permissions.

**Scenario D — SPA has multiple tabs with callbacks carrying different states.**

Two tabs initiate separate authorization transactions. If the client keeps only **one** global state variable, callbacks can get mixed up. Store transactions keyed by `state` with a TTL, and verify the exact tab/session.

**Scenario E — Mobile app uses a loopback redirect.**

A native app uses `http://127.0.0.1:<port>/callback` per RFC 8252 and PKCE. This is a controlled exception for native loopback, not a license to allow wildcard redirects for web apps.

**Scenario F — OIDC `max_age=300` without MFA occurring.**

`max_age` requires fresh authentication, not a specific MFA method by itself. The client must verify `auth_time` and `acr`/`amr` levels when step-up policy requires them.

**Scenario G — Client attempts to log in via another OP using an old response.**

If a client supports multiple issuers, bind `state` to the issuer and verify `iss` in the response when present per RFC 9207; never change the token endpoint based on untrusted parameters.

**Scenario H — Token has the right scope but calls the wrong audience.**

The AS issues an access token for the Orders API. The client sends it to the Payments API. The Payments API must reject it even if the token carries a similarly named scope, because the audience differs.

## 21. Required tests

| Test case | Expectation |
| --- | --- |
| `response_type=code`, valid client/redirect | AS processes per authorized flow |
| Missing `client_id` | AS rejects request |
| Non-existent or unauthorized `client_id` | No code issued |
| Redirect URI differs from registered value | Do not redirect code/sensitive errors to fake URI |
| Redirect contains wildcard/open redirect | Disallowed by AS per policy |
| Request without PKCE when client requires PKCE | Rejected or no code issued per profile |
| Valid PKCE `S256` | Token endpoint verifies verifier successfully |
| Wrong or missing PKCE verifier | Cannot exchange code |
| PKCE downgraded from `S256` to `plain` against policy | Downgrade rejected |
| Authorization code used twice | Second attempt rejected |
| Missing/wrong/expired/used `state` | Callback rejected |
| Error callback with mismatched `state` | Response rejected |
| Multi-AS client, `iss` differs from expected | Mix-up blocked; code not sent to another AS |
| `nonce` sent, ID token nonce wrong | Client rejects ID token |
| `scope=openid` with valid ID token | Client verifies iss/aud/signature/nonce per policy |
| Disallowed `scope` | AS does not grant beyond client/grant |
| Unregistered `resource` | AS rejects or applies policy, does not issue arbitrary audience |
| API receives token with wrong `aud` | Rejected |
| Valid scope but object belongs to another tenant | Object-level authorization rejected |
| `prompt=none` when consent/login is needed | OP returns appropriate OIDC error, no bypass |
| `max_age` requires fresh authentication | Check `auth_time`/step-up policy |
| PAR request URI expired or belongs to another client | Rejected |
| Invalid JAR signature/claims | Request Object rejected |
| Callback query contains code | Processed once and stripped from URL/logs |
| Reverse proxy sends spoofed external host | Do not build `redirect_uri` from spoofed header |
| Public client contains client secret in JS | Security check fails |
| Same code/transaction replayed after logout | Rejected |
| Token response missing access token or wrong token type | Client handles error, does not treat as valid login |
| Access token sent to wrong API or revoked | Resource server rejects per policy |

When writing integration tests, use **test AS/OP fixtures and test credentials**; do not paste real codes/tokens into logs or bug reports. Unit tests that only mock `Authentication` are insufficient to prove that state, PKCE, and redirect validation actually work.

## 22. Authorization request implementation checklist

1. **Register the client with the right type:** public/confidential; `client_id`, grant, response types, redirect URIs, and client authentication.
2. **Use Authorization Code + PKCE:** `response_type=code`, random code verifier, S256 challenge, and verification at the token endpoint.
3. **Lock down `redirect_uri`:** exact registration, HTTPS for web, compliant native loopback exception; no open redirects.
4. **Bind the callback:** random `state`, TTL, session/tab-bound transaction, one-time consumption, and issuer binding.
5. **If using OIDC:** `scope=openid`, policy-based nonce, ID token verification, distinguishing `auth_time` from `iat`.
6. **Limit scopes:** request only necessary permissions; never assume the AS grants every requested scope.
7. **Limit resource/audience:** use RFC 8707 when supported; resource servers verify the actual token `aud`.
8. **Use extension parameters only with a contract:** `prompt`, `max_age`, `acr_values`, `authorization_details`, `response_mode`, PAR/JAR.
9. **Do not leak credentials:** client secrets, `code_verifier`, and tokens must not appear in URLs, logs, analytics, or undesigned persistent browser state.
10. **Exchange code at the right endpoint:** `grant_type=authorization_code`, code, matching redirect URI, and PKCE verifier; confidential clients must authenticate.
11. **Separate ID tokens and access tokens:** OIDC clients verify ID tokens; APIs verify JWT/opaque access tokens, issuer, audience, timestamps, and scopes.
12. **Enforce authorization at the API:** check tenant, role, ownership, resource state, and revocation; the code flow does not replace authorization.
13. **Control multiple issuers:** RFC 9207 `iss` or equivalent mix-up protection; never pick a token endpoint from an arbitrary response.
14. **Run negative tests:** redirect injection, state mismatch, PKCE failure, code reuse, wrong audience, malicious issuer, and frontend/proxy flaws.

## 23. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization endpoint, `response_type`, `client_id`, `redirect_uri`, `scope`, `state`, and code exchange.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_challenge`, `code_challenge_method`, `code_verifier`, and S256.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, redirect validation, mix-up, token theft/replay, and OAuth security profiles.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): native redirects, loopback, and external user-agent.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC Authentication Request, `openid`, `nonce`, `prompt`, `max_age`, `auth_time`.
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): `iss` parameter in the authorization response for mix-up defense.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter and audience/resource binding.
- [RFC 9396 — Rich Authorization Requests (RAR)](https://www.rfc-editor.org/rfc/rfc9396): `authorization_details` parameter for structured permissions.
- [RFC 9126 — Pushed Authorization Requests (PAR)](https://www.rfc-editor.org/rfc/rfc9126): sending authorization requests over the back-channel before browser redirect.
- [RFC 9101 — JWT-Secured Authorization Request (JAR)](https://www.rfc-editor.org/rfc/rfc9101): protecting authorization request contents with a JWT Request Object.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted discovery for authorization/token/PAR endpoints and metadata.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying JWT access tokens at resource servers.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transporting access tokens and Bearer validation.
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): client registration and authorization code login with Java/Spring.

**Remember:** **Authorization request parameters determine how a client requests an authorization code**, not directly granting API permissions. `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, and PKCE must be generated, registered, and verified properly; OIDC adds `openid`, `nonce`, and authentication parameters; extensions such as `resource`, PAR/JAR/RAR are used only per AS contract. After the callback, the client must **bind state/issuer, exchange the code once with PKCE, and protect tokens**, while the resource server must still verify issuer, audience, timestamps, scope, and resource-level permissions.
