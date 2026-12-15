# Authorization Code flow

## 1. What problem does the Authorization Code flow solve?

In the **OAuth2 flows** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, the **Authorization Code flow** is an OAuth 2.0 flow that allows an application (client) to obtain an **access token** after the user is redirected to the **Authorization Server (AS)** to authenticate and complete the policy-governed authorization process. Instead of passing the access token directly through the browser redirect step, the AS issues a short-lived **authorization code**; the client exchanges that code at the **token endpoint** for tokens.

Consider the order management application **Shop Web**:

1. Alice selects **View Orders**.
2. Shop Web needs an access token for the **Orders API**, but should not ask Alice to give her password to Shop Web.
3. Shop Web redirects Alice to a trusted Authorization Server.
4. After authentication/authorization, the AS redirects the browser back to Shop Web's redirect URI with an **authorization code**.
5. Shop Web exchanges the code at the token endpoint, using **PKCE** and client authentication if it is a confidential client.
6. Shop Web calls the Orders API using an access token with the right audience and scope, typically via `Authorization: Bearer <ACCESS_TOKEN>`.

Crucially, **an authorization code is not an access token**. The code is a temporary, single-use grant that can only be exchanged when all flow bindings are satisfied. It must never be used to call a resource server and should not appear in logs or analytics tools.

### 1.1. Security objectives

A modern Authorization Code flow must achieve the following objectives:

- Prevent the **client from collecting the user's password** as part of a normal delegation flow.
- Avoid sending **access tokens over the front channel** (browser address bar/redirects).
- Bind the authorization response to the **original request, client, redirect URI, and issuer**.
- Use **PKCE** to prevent an attacker who intercepts an authorization code from exchanging it for tokens.
- Ensure the AS issues only the **subject, scope, resource/audience, and lifetime** authorized by the grant/policy.
- Enable the resource server to **independently verify the token and enforce object-level authorization**, rather than simply trusting the client.

**Note:** OAuth 2.0 is primarily an **authorization framework**; the OAuth Authorization Code flow by itself is not a complete login protocol for the client. If the client needs the authenticated user's identity, apply **OpenID Connect (OIDC)** with an ID token and OIDC verification rules.

### 1.2. Lesson scope

We focus on Authorization Code + **PKCE S256**, the trust boundaries of the client, Authorization Server, and resource server, as well as issuing and using access tokens, ID tokens (when OIDC is used), and refresh tokens. The terms **JWT/opaque** describe the access token format, not a type of OAuth flow.

## 2. Roles and endpoints in the flow

| Role or component | Responsibility |
|---|---|
| **Resource owner** | The user or principal with rights over the data; Alice in this example |
| **User agent** | The browser/device where Alice interacts with the AS and client |
| **OAuth client** | Shop Web, the application requesting access scope on behalf of the user |
| **Authorization Server (AS)** | Handles authentication/authorization context, validates the client/policy, and issues codes/tokens |
| **Resource Server (RS)** | Orders API, receives the access token, verifies the token, and enforces per-order permissions |
| **Authorization endpoint** | Receives the authorization request via the user agent, handles interaction, and returns a code or error |
| **Token endpoint** | Receives the authorization code along with required proof to issue an access token and other tokens when appropriate |
| **Redirect URI** | The callback endpoint registered by the client with the AS to receive the authorization response |

Example endpoints:

~~~text
Authorization endpoint: https://login.example.com/oauth2/authorize
Token endpoint:         https://login.example.com/oauth2/token
Redirect URI:           https://shop.example.com/login/oauth2/code/shop
Resource Server:        https://orders.example.com
~~~

These URLs are illustrative only. OAuth does not require every product to use these exact paths. The client must obtain the metadata/endpoints of a **trusted issuer**, rather than selecting an arbitrary token endpoint from untrusted redirect data.

### 2.1. Public clients and confidential clients

| Client type | Example | Ability to hold a client secret |
|---|---|---|
| **Public client** | SPA running in a browser; mobile/native app distributed to users | Secrets embedded in the app cannot be treated as long-term secrets |
| **Confidential client** | Web backend/BFF controlled by the organization with a secret manager | Can hold secrets/private keys and authenticate to the token endpoint |

**PKCE applies to the Authorization Code flow and is especially critical for public clients.** Under best current practice, PKCE should be used for all client types whenever possible, including confidential clients, to reduce code injection/interception risks. For confidential clients, **PKCE does not replace registered client authentication**. For public clients, `client_id` is only an identifier and does not prove that the running application holds a secret.

### 2.2. Three transport channels to distinguish

| Channel | Example | Key data |
|---|---|---|
| **Front channel** | Browser navigates to the authorization endpoint and returns to the redirect URI | Request metadata, **authorization code**, state, issuer when supported |
| **Back channel/token exchange** | Client sends an HTTP POST to the AS token endpoint | Code, code_verifier, client authentication when applicable; receives tokens |
| **Resource request** | Client calls the Orders API over HTTPS | **Access token** carried in the Authorization header |

**Never pass access tokens or refresh tokens through browser URLs just because the authorization code is permitted to travel through the redirect URI in this flow.**

## 3. Overall Authorization Code + PKCE diagram

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant B as Browser
    participant C as Shop Web / OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Wants to view orders
    C->>C: Generate state, code_verifier, code_challenge
    C-->>B: Redirect to AS /authorize
    B->>AS: response_type=code, client_id, redirect_uri, scope, state, PKCE
    AS->>AS: Authenticate Alice, policy/consent if needed
    AS->>AS: Bind code to client, redirect URI, PKCE, grant
    AS-->>B: 302 to redirect_uri with code, state, and issuer if supported
    B->>C: GET callback with code and state
    C->>C: Verify state/issuer and request context
    C->>AS: POST /token with code, redirect_uri, code_verifier, client auth if needed
    AS->>AS: Verify code unexpired, single-use, matching client, redirect, PKCE, and grant
    AS-->>C: Access token, ID/refresh token if eligible
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Verify token, audience, scope, resource permissions
    RS-->>C: Permitted data or denial
~~~

The diagram illustrates the logical flow. For an SPA, the client/AS/token endpoint steps may be executed by an SDK running in the browser; for a BFF, code exchange and token storage typically happen on the backend. Regardless of architecture, **the PKCE, client, redirect URI, issuer, and token issuance authorization bindings must still be enforced**.

### 3.1. Why is issuance split into two steps?

The AS does not return the access token directly in the redirect URL. Instead, a code is sent over the front channel and **exchanged only at the token endpoint** with the required proofs. This separation reduces the paths through which an access token could leak via URLs/history/scripts. However, the authorization code **is still sensitive**: it must have a short TTL, be single-use, and be bound to the exact client/redirect URI/PKCE.

## 4. Step 1: client creates the authorization request

The client must specify the **trusted issuer**, `client_id`, registered `redirect_uri`, requested scopes, and desired resource/audience within grant limits. For PKCE, the client generates a pair:

~~~text
code_verifier  = cryptographic random string unique to one authorization request
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

`code_verifier` must be kept private to the in-flight transaction and sent only to the **token endpoint** when exchanging the code. In the browser authorization request, the client sends **`code_challenge`**, never `code_verifier`.

### 4.1. Example /authorize URL

~~~http
GET /oauth2/authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&scope=openid%20orders%3Aread&state=<RANDOM_STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

This is an illustrative example; in real requests, placeholders are replaced with securely generated values and parameters must be HTTP/URL-encoded. `openid` in the example indicates this is also an **OIDC** request; if pure OAuth 2.0 is used only for API authorization, adding `openid` is not required.

| Parameter | Meaning |
|---|---|
| `response_type=code` | Requests an authorization code, not an access token in the redirect |
| `client_id` | Client identifier registered at the AS |
| `redirect_uri` | Callback URI that must comply with registration policy and match at the token endpoint |
| `scope` | Requested access scope, e.g. `orders:read`; including `openid` makes it an OIDC request |
| `state` | Binds the authorization response to the initiated request/session, mitigating CSRF/mix-up by design |
| `code_challenge` | Challenge derived from the verifier, binding the code to the client holding the verifier |
| `code_challenge_method=S256` | Uses SHA-256 instead of weaker methods |

In deployments supporting **Resource Indicators (RFC 8707)**, the client can also send the `resource` parameter per contract to request a token for a specific API; the AS must verify whether the client/grant is permitted to request that resource.

### 4.2. Example of computing PKCE S256 in Java

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceValues {
    private static final SecureRandom RANDOM = new SecureRandom();

    public record Pair(String verifier, String challenge) {}

    public static Pair create() throws Exception {
        byte[] entropy = new byte[32];     // 256 bits of entropy
        RANDOM.nextBytes(entropy);

        String verifier = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(entropy);

        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(verifier.getBytes(StandardCharsets.US_ASCII));

        String challenge = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);

        return new Pair(verifier, challenge);
    }
}
~~~

This code is meant to illustrate the calculation. RFC 7636 requires `code_verifier` to be **43–128 characters** from the allowed unreserved character set with adequate entropy; using 32 random bytes with unpadded Base64url encoding produces a 43-character verifier. Production applications should rely on a **maintained OAuth/OIDC SDK** to generate/store the verifier and bind it to the authorization request rather than building the entire security flow from scratch.

Do not use timestamps, user IDs, a fixed password, or `Math.random()` to generate `code_verifier`.

### 4.3. `state` and request context

The client generates `state` using unpredictable data bound to the originating session/request. Conceptual example:

~~~text
pending_authorization_request:
    state_hash
    issuer
    client_id
    redirect_uri
    code_verifier (protected against leakage)
    requested_scope
    created_at, expires_at
~~~

This is illustrative metadata, not a storage standard. When the callback returns, the client verifies `state`, `issuer`, that the request has not been consumed, and the associated session. **Never use a static `state` across all users** or merely encode a user ID and treat it as CSRF protection.

Some profiles may rely on PKCE/nonce and request binding to achieve CSRF protection per the BCP; if `state` is used, it must be generated and verified properly. **Do not skip request-response protection just because the application uses PKCE.**

## 5. Step 2: Authorization Server authenticates and issues an authorization code

The browser navigates to the issuer's authorization endpoint. The AS must:

1. Verify that the client exists, is permitted to use the Authorization Code flow, and has a valid redirect URI.
2. Validate PKCE parameters, scopes, resource/audience, and client-specific policy.
3. Authenticate Alice when required; reuse an SSO session if policy permits.
4. Apply consent or administrative approval where appropriate; **never grant permissions merely because the client requested them**.
5. Generate an unpredictable, short-lived authorization code bound to the client, redirect URI, PKCE, and the actually granted authorization.
6. Return the response to the registered redirect URI via the user agent.

**The AS is responsible for selecting the correct user/subject and granted scopes.** Including `login_hint`, `scope`, or `resource` in the client's request does not prove the client is entitled to choose the identity, admin rights, or audience.

### 5.1. Metadata to bind to the authorization code

A conceptual representation:

| Data | Purpose |
|---|---|
| `code_id`/`code_verifier_hash` or secure code identifier | Unpredictable code lookup |
| `client_id` | Ensures the code can only be redeemed by the exact client |
| `redirect_uri` | Bound to the redirect URI of the original authorization request |
| `code_challenge` + `method` | PKCE verification at the token endpoint |
| `subject` | Identity verified by the AS in the grant |
| `granted_scopes` | Actually granted scopes, not just what the client requested |
| `allowed_resources` | Resources/audiences permitted by the grant |
| `issued_at`, `expires_at` | Code lifetime |
| `used`/`consumed_at` | Prevents redeeming the code multiple times |
| `issuer`, `authorization_context` | Context protecting subsequent steps |

This is **illustrative metadata**, not a mandatory OAuth schema. A code may be an opaque value tied to server-side state or implemented differently by the AS, provided these security invariants are preserved.

### 5.2. Redirecting back to the client

Once Alice completes the required steps, the AS responds via the browser:

~~~http
HTTP/1.1 302 Found
Location: https://shop.example.com/login/oauth2/code/shop?code=<AUTHORIZATION_CODE>&state=<ORIGINAL_STATE>&iss=https%3A%2F%2Flogin.example.com
Cache-Control: no-store
~~~

`iss` in the example is the **authorization response issuer identifier** when the AS supports RFC 9207. The client should compare this issuer against the issuer saved from the original request to mitigate **authorization server mix-up** when working with multiple ASes. If the AS/client uses another profile-defined anti-mix-up mechanism, enforce that mechanism properly rather than deriving the issuer from an untrusted URL.

`state` in the response must match the corresponding request. Never use a code or state from another tab's flow to complete the current session.

**Having an authorization code in the callback URL does not mean an access token may be placed in URLs.** The code is designed to be single-use and requires PKCE/client/redirect binding before becoming a token. Still, the code remains a **sensitive credential**: do not log queries containing codes, send them to analytics, or forward them through open redirects.

### 5.3. Redirect URIs must be strictly controlled

The AS must validate redirect URIs according to the client profile and protocol rules:

- For standard web callbacks, use registered URIs and perform **exact** matching per policy.
- Do not use wildcards or prefix checks like `startsWith("https://shop.example.com")` that would accept `https://shop.example.com.attacker.test/...`.
- Do not allow the client to forward the code to another URL via an exploitable open redirect.
- Native app loopback URIs have a **dynamic port** exception under RFC 8252; handle it according to the profile rather than turning that exception into a wildcard for all redirects.
- At the token endpoint, match the `redirect_uri` of the code exchange request against the URI from the authorization request **when that parameter was used/required by the protocol**.

If the redirect URI is invalid, the AS must never send the authorization code or sensitive error details to that URI.

## 6. Step 3: client receives the callback and validates the response

The client receives the callback request from the browser. Before exchanging the code, it must:

1. Look up the pending authorization request using the protected state/session.
2. Verify that **`state`** matches, is unexpired, and has not been reused.
3. Verify that **`issuer`** matches the AS that initiated the flow and the appropriate client registration, especially when using multiple issuers.
4. Verify that the callback arrived at the expected redirect URI.
5. Check whether the response contains a code or a valid OAuth error, **never treating caller-added parameters as verified claims**.
6. Retrieve the exact `code_verifier` generated for the original request and prepare to exchange the code at **that issuer's fixed token endpoint**.

### 6.1. Never send a code to another issuer's token endpoint

Suppose a client supports both:

~~~text
https://login.company-a.example
https://login.partner-b.example
~~~

If a code from AS A is mistakenly sent to AS B's token endpoint, the client may leak the code or enable a **mix-up attack**. Therefore, the pending authorization request must maintain the mapping **issuer ↔ client registration ↔ redirect URI ↔ state/PKCE ↔ token endpoint**. Trust only configured AS metadata, never inferring the token endpoint from browser-supplied callback data.

### 6.2. Errors from the authorization endpoint

If the user denies consent, the AS may return an appropriate error response:

~~~http
HTTP/1.1 302 Found
Location: https://shop.example.com/login/oauth2/code/shop?error=access_denied&state=<ORIGINAL_STATE>
~~~

The client must verify state/issuer/context before processing the error and informing the user. Do not put secrets or sensitive internal details into an `error_description` in the URL. When the redirect URI is unsafe or invalid, the AS must handle the error directly on the AS rather than redirecting data to an untrusted destination.

## 7. Step 4: exchanging the authorization code at the token endpoint

After validating the callback, the client sends an **HTTP POST** directly to the trusted AS token endpoint. For a public client:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&client_id=shop-web&code_verifier=<CODE_VERIFIER>
~~~

This request carries **`code_verifier`**, not `code_challenge`. The AS recomputes the challenge using the method recorded with the authorization code and compares it against the challenge from the original request.

### 7.1. Confidential clients must also authenticate

For a backend/confidential client registered with secret-based client authentication, a request might use HTTP Basic:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <ENCODED_CLIENT_ID_AND_CLIENT_SECRET>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&code_verifier=<CODE_VERIFIER>
~~~

The Basic value is a placeholder. **Base64 is not encryption**, so the client secret must be kept in a backend/secret manager and transmitted over HTTPS. Other methods such as **`private_key_jwt`** and **mTLS client authentication** may be used if supported by the AS/client and registered.

**A public client cannot keep a long-term client secret confidential simply by embedding the secret in JavaScript or a mobile app.** `client_id` alone must never be treated as proof of confidential client authentication.

### 7.2. Mandatory checks at the token endpoint

| Check | What happens if it fails? |
|---|---|
| Client exists and is allowed to use `authorization_code` | No token is issued |
| Confidential client authenticates via registered method | No token is issued when client authentication fails |
| Code exists, is unexpired, and has not been used | Rejects invalid/expired/reused code |
| Code belongs to the exact client | Prevents another client from exchanging an intercepted code |
| Redirect URI matches the original code/request | Prevents code redemption against a wrong redirect |
| PKCE verifier matches stored challenge and S256 | Prevents an attacker holding only the code from exchanging it |
| Issuer/code issuance context matches | Prevents code/token mix-up |
| Scope, resource, and subject within the grant are valid | Prevents privilege escalation via token request parameters |
| Code is consumed **once only** | Prevents double redemption/race conditions |

**PKCE downgrade protection:** if the authorization request included a `code_challenge`, the token endpoint must not skip PKCE verification simply because the code exchange request omits `code_verifier`. The AS must also enforce a policy requiring PKCE for appropriate clients/flows so a request cannot strip the challenge to downgrade security.

### 7.3. Atomicity of authorization code consumption

A code may be submitted to the token endpoint nearly simultaneously by two requests:

~~~text
Request A reads code: unused
Request B reads code: unused
Request A requests access token
Request B also requests access token
~~~

If the AS merely checks status first and updates afterward without a transaction or compare-and-swap, it may issue two sets of tokens from the same code. The AS must **atomically consume the code once** and maintain consistent grant/token state.

Conceptual SQL example:

~~~sql
UPDATE authorization_codes
SET consumed_at = CURRENT_TIMESTAMP
WHERE code_hash = :verified_code_hash
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND client_id = :verified_client_id;
~~~

Only the transaction with valid state and a successful update may proceed to issue tokens; state updates and token issuance must be coordinated within a consistent transaction/design. A code must never be exchanged more than once. RFC 6749 describes how to handle code reuse, including denying the request and considering revoking tokens previously issued from that code where possible.

Do not build an OAuth protocol implementation from scratch using just a few SQL queries; use a maintained Authorization Server framework.

## 8. Step 5: Authorization Server returns tokens

An OAuth token response may look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "<REFRESH_TOKEN_IF_ISSUED>"
}
~~~

This example includes a refresh token; **not every grant or AS is required to issue a refresh token**. In an OIDC Authorization Code flow, the token response also includes an **ID token** per specification when the client makes a valid OIDC request.

### 8.1. Distinguishing the fields

| Field | Meaning |
|---|---|
| `access_token` | Credential to call a resource server matching the audience |
| `token_type` | E.g., `Bearer`; the client must use the issued token type properly |
| `expires_in` | Relative duration in seconds, not an epoch timestamp |
| `scope` | Actually granted scopes if returned; never assume every requested scope was approved |
| `refresh_token` | Optional per grant/policy; used at the token endpoint to obtain a new access token |
| `id_token` | When using OIDC Authorization Code flow, allows the client to verify the login result |

In a JWT access token, the `exp` claim is a **UTC NumericDate in seconds since epoch**, unlike `expires_in`, which is a **relative duration**. The client can estimate when to refresh, while the resource server checks time independently on each API request.

### 8.2. Preventing token response leakage

- Transmit token responses over HTTPS/TLS, never via callback URLs.
- Set appropriate anti-caching headers such as `Cache-Control: no-store` and `Pragma: no-cache`.
- Never log raw access tokens, refresh tokens, ID tokens, client secrets, codes, or `code_verifier` values.
- Restrict token access to the backend, SPA, mobile app, or BFF according to architecture.
- Never self-redirect with tokens in `Location`, fragments, queries, or `Referer`.

If the client uses a BFF, it can return only a protected session cookie to the browser and keep OAuth tokens on the backend. With a public browser client, token storage and XSS risks must be handled with extreme care.

### 8.3. OIDC nonce and ID token

If the application uses **OpenID Connect**, it typically adds `scope=openid` and may send a **nonce** depending on the profile/mechanism; the AS must include the nonce in the ID token accordingly per spec. The client validates the ID token, including issuer, audience, signature, timestamps, and nonce if used.

**Nonce is neither PKCE nor state.** They may appear together, but solve different problems: ID token replay/correlation, code interception, and request-response binding.

Never use an **ID token** as a bearer access token for the Orders API: the ID token's audience is typically the client, whereas an access token must target the resource server.

## 9. Step 6: using the access token to call the resource server

Once the token response is properly received by the client, it calls the Orders API:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS_API>
Accept: application/json
~~~

**The Authorization Code flow ends when the client receives the tokens**, but system security does not end there. The Orders API must independently verify the credential and enforce business authorization.

### 9.1. JWT vs. opaque access tokens

| Criterion | JWT access token | Opaque access token |
|---|---|---|
| Verification method | RS verifies signature and claims per issuer/profile | RS typically uses introspection or a trusted token service |
| Metadata | May include `iss`, `sub`, `aud`, `exp`, `iat`, `scope` | Not necessarily decodable from the token string itself |
| Revocation before expiry | Needs additional state mechanisms if RS verifies offline | Introspection can report `inactive`, subject to caching |
| Trust anchor | Issuer keys/contract | AS introspection endpoint and token state |
| Impact on Authorization Code flow | Does not change code request/exchange steps | Does not change code request/exchange steps |

Illustrative JWT access token payload:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": ["https://orders.example.com"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893492000,
  "exp": 1893492900,
  "jti": "at-example-001"
}
~~~

This is only a payload, **not a complete signed JWT**. For a JWT, the RS must verify algorithm/signature/issuer/token type, audience, timestamps, and scope. For an opaque token, the RS checks active status and required attributes per the introspection contract.

### 9.2. Scopes do not replace object-level permissions

~~~text
Access token:
    sub = alice-123
    aud = https://orders.example.com
    scope = orders:read

GET /api/orders/order-721  (Alice's order)
  -> May ALLOW if all other policies pass.

GET /api/orders/order-999  (Bob's order)
  -> DENY unless Alice has sharing or delegation rights.
~~~

The API must verify **principal + action + resource + context**, including ownership and tenant. Returning any order ID solely based on scope creates a **Broken Object Level Authorization (BOLA/IDOR)** vulnerability.

### 9.3. Never use a token for the wrong audience

An access token whose audience is the Orders API **must not be used** to call the Billing API simply because both APIs trust the same issuer. If multiple resources are needed, the AS must issue tokens with the appropriate audience or use token exchange/delegation per architecture. Downstream services must enforce caller permissions to avoid becoming a **confused deputy**.

## 10. When the access token expires: refresh and grant lifecycle

The client may be issued a refresh token depending on client type, grant, policy, and threat model. When the access token is near expiration:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=shop-web
~~~

For confidential clients, the token endpoint must also authenticate the client using its registered method. Refresh tokens must only be sent to the AS over a protected channel—**never** sent to the Orders API or placed in URLs/logs.

### 10.1. Refreshing cannot expand scope

Per RFC 6749, scopes requested in a refresh request **must not exceed the scope of the original grant**:

~~~text
Original grant: orders:read
Refresh request: orders:read orders:delete
=> Must NOT grant orders:delete simply because the refresh token is valid.
~~~

Adding sensitive permissions requires going through an appropriate new authorization/approval mechanism. **Refresh token rotation protects the credential; granting new scopes is an authorization change.**

### 10.2. Rotation and replay detection

Under the OAuth 2.0 Security BCP (RFC 9700), refresh tokens issued to **public clients** require **rotation or sender constraint** to mitigate reuse of stolen tokens:

~~~text
R1 ACTIVE --successful refresh--> R1 USED, R2 ACTIVE
R1 USED   --reused-------------> suspected replay, handle family
~~~

The AS can revoke the refresh token family to block further refreshes when an old token is reused. Implementation must account for concurrent requests, retries after timeouts, and atomic state transitions.

**Revoking a refresh token does not automatically invalidate all already-issued JWT access tokens immediately** if the RS validates offline without a denylist or session state. The architecture must account for TTL, introspection caches, and revocation mechanisms.

### 10.3. Logout and re-authentication

Logging out typically requires clearing client-side sessions/tokens and optionally invoking AS token revocation. For OIDC, logout has dedicated profiles. Never assume clearing a frontend cookie invalidates every unexpired access token at every resource server.

OIDC parameters such as `prompt` or `max_age` serve specific authentication/login requirements; they do not replace resource server checks of timestamps and permissions when receiving an access token.

## 11. Choosing deployment architecture by application type

| Application type | Common architecture | Key considerations |
|---|---|---|
| **Backend web app** | Authorization Code + PKCE with confidential client authentication | Tokens stored server-side; protect cookies and sessions |
| **Backend-for-Frontend (BFF)** | BFF acts as OAuth client; browser uses a session cookie | Reduces JavaScript exposure to OAuth tokens; still defend against CSRF and XSS |
| **Single Page Application (SPA)** | Public client + Authorization Code + PKCE | No trustworthy client secret in JS; protect token storage |
| **Native/mobile** | Public client + Authorization Code + PKCE | External browser and redirect URI per native profile |
| **Server-to-server without a user** | Client Credentials Grant, not Authorization Code | Workload/client permissions rather than user delegation |

### 11.1. SPA

For an SPA executing the Authorization Code flow directly:

- Use a maintained OAuth/OIDC SDK to generate PKCE verifier/challenge and state, and manage the callback.
- The Client ID may be public; never embed a client secret and treat it as confidential.
- Verify state/issuer and use the request's exact verifier to exchange the code.
- Never place access tokens or refresh tokens in URLs, fragments, or browser console/logs.
- Prevent XSS, minimize third-party scripts, apply CSP, and manage storage/refresh tokens per policy.
- Send bearer access tokens only to the resource server matching the audience over HTTPS.

The AS must support the token endpoint for browser clients per protocol and configure CORS appropriately if the architecture requires it. **CORS is not an authentication mechanism** and does not replace PKCE/client/grant validation.

### 11.2. BFF and web backends

A BFF can keep access/refresh tokens on the backend while the browser uses only a session cookie:

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Orders API
    U->>B: Open Shop Web
    B->>F: Initiate login
    F-->>B: Redirect to AS with PKCE challenge
    B->>AS: Authorization request
    AS-->>B: Redirect to BFF callback with code
    B->>F: Callback code/state
    F->>AS: Token request with verifier and client authentication
    AS-->>F: Access token and other tokens if issued
    F-->>B: Protected session cookie
    B->>F: Business request with cookie
    F->>API: Authorization: Bearer access_token
    API-->>F: Authorized data
    F-->>B: Response containing no OAuth token
~~~

Session cookies should be configured with **`Secure`, `HttpOnly`, `SameSite`**, and appropriate domain/path and expiry. The BFF needs **CSRF protection**, session fixation protection, and authorization checks. `HttpOnly` prevents JavaScript from reading the cookie, but does not prevent all XSS payloads from using the session to perform actions.

### 11.3. Native/mobile

Native apps should follow **RFC 8252**: use an external user agent or appropriate system browser rather than an embedded webview prompting the user for a password directly. Depending on the platform, redirects may use app-claimed HTTPS URIs, custom schemes, or loopback with appropriate controls. PKCE reduces the risk of another app intercepting the code and exchanging it for tokens.

Store refresh tokens in OS-protected credential storage when available, and do not embed long-term client secrets in distributed apps. Consider sender-constrained tokens such as DPoP if supported by the client and AS; this does not completely eliminate risk if the device itself is compromised.

### 11.4. Multiple resource servers and delegation

If Shop Web needs to call both the Orders API and Billing API, design **clear audiences/resources and scopes for each API**. Resource Indicators (RFC 8707) or token exchange (RFC 8693) may be used when supported by the AS/architecture. Do not reuse an Orders API token at the Billing API simply because they share an issuer.

A backend holding a service token more powerful than the user's permissions must not use that privilege to fulfill requests on resources outside Alice's rights. That is a **confused deputy** vulnerability; preserve actor/delegation context and enforce policy at each downstream hop.

## 12. Spring Security OAuth2 Client in Java

A Java backend can use **Spring Security OAuth2 Client and OIDC Login** instead of writing custom controllers to collect username/password, exchange codes, and manage sessions/PKCE.

### 12.1. Client registration

Illustrative `application.yml` for a confidential web client (containing no real secret):

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          shop:
            provider: company
            client-id: shop-web
            client-secret: ${OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders:read
        provider:
          company:
            issuer-uri: https://login.example.com
~~~

This is an **illustrative configuration**. Appropriate dependencies, OIDC discovery at the issuer, accurate client registration, and a secret manager are required. Never commit `OAUTH_CLIENT_SECRET` values into a repository. For OAuth ASes that do not support OIDC discovery, `authorization-uri`, `token-uri`, and other metadata may need to be configured explicitly per framework.

Having `orders:read` in the client registration does not force the AS to grant it. `issuer-uri` also **does not automatically determine the Orders API audience**; resource indicators/token policies or proper AS issuance rules must be configured.

### 12.2. SecurityFilterChain for a web backend

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ShopWebSecurity {
    @Bean
    SecurityFilterChain shopFilter(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public", "/health").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .oauth2Client(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This example is **not a complete production configuration**: session/CSRF settings, security headers, authorized client storage, consent/claim mapping, logout, and environment-appropriate token issuance rules must be added.

**Verify whether PKCE S256 is enabled for this client in your Spring Security version/configuration.** Do not assume PKCE is always enabled by default for confidential clients across every version; if needed, configure an appropriate `OAuth2AuthorizationRequestResolver` or `Customizer`.

### 12.3. Backend calling the Orders API after obtaining an access token

Once the OAuth2 Client obtains an access token for the Orders API, the backend can send the header:

~~~java
RestClient ordersClient = RestClient.builder()
    .baseUrl("https://orders.example.com")
    .build();

OrderSummary summary = ordersClient.get()
    .uri("/api/orders/{id}/summary", orderId)
    .headers(headers -> headers.setBearerAuth(accessToken))
    .retrieve()
    .body(OrderSummary.class);
~~~

`accessToken` is an illustrative variable retrieved from an authorized client/secure token store, not unvalidated callback data. Token refresh, TLS, redirects, timeouts, error handling, and log redaction must be managed. Spring Security provides components such as `OAuth2AuthorizedClientManager` to support the lifecycle; do not arbitrarily store secrets in the session or frontend.

### 12.4. Resource server is a separate configuration

The Orders API should use **Spring Security OAuth2 Resource Server** to verify JWT/opaque access tokens **independently** of Shop Web's use of `oauth2Login`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

Configuring the issuer is only the first step. The Orders API also needs an **expected audience validator**, token type/profile checks, scope authority mapping, owner/tenant/resource authorization, and revocation/cache policy where applicable.

**Never take the OIDC ID token from `oauth2Login` and send it to the Orders API** simply because the backend has authenticated Alice.

## 13. Threat model: attacks on the Authorization Code flow

The Authorization Code flow is secure only when multiple defense layers work together. The table below distinguishes attack vectors and primary defenses.

| Threat | How it happens | Core defense |
|---|---|---|
| **Authorization code interception** | Another app or component reads the code from a redirect | PKCE S256, profile-compliant redirect, short code TTL |
| **Code replay** | An already-exchanged code is submitted again | Single-use code, atomic consumption, reuse detection |
| **Authorization code injection** | A code from another flow is injected into the client's callback | State/request binding, PKCE, and issuer binding |
| **Login CSRF** | Victim is forced to complete a response initiated by the attacker | Request-response binding/CSRF protection, state when used |
| **Redirect URI manipulation** | AS redirects the code to an attacker-controlled URL | Strict URI registration, avoiding wildcards/prefixes and open redirects |
| **PKCE downgrade/stripping** | Client or attacker omits challenge/verifier so the code is exchanged without proof | AS requires and verifies PKCE per client/profile, no fallback |
| **Authorization Server mix-up** | Client sends AS A's code to AS B's token endpoint | Issuer identification/binding, token endpoint from trusted metadata |
| **Client impersonation** | Client secret leaks or a public app is treated as confidential | Proper client classification, appropriate client authentication, PKCE |
| **Scope/audience escalation** | AS issues scopes or resources merely because the client asked | Grants, client registration, consent, and policy at the AS |
| **Token substitution** | Client uses an ID token instead of an access token, or an API accepts wrong audience | Token type/profile, `iss`, `aud`, `scope`, and time validation |
| **Token leakage** | Tokens/codes are written into URLs, logs, telemetry, or caches | Back-channel token response, TLS, redaction, and safe storage |
| **Refresh token replay** | A copied refresh token is reused | Rotation or sender constraint, client binding, revocation |
| **Malicious client-side code** | XSS/third-party script reads tokens or acts in the session | CSP, XSS defense, BFF when appropriate, least-privilege tokens |
| **Downstream confused deputy** | A service uses a broad token to serve an unauthorized caller | Actor/delegation binding and per-resource authorization |

### 13.1. Does PKCE prevent every attack?

**No.** PKCE makes an intercepted authorization code difficult to exchange for tokens if the attacker lacks `code_verifier`; however:

- PKCE does not authenticate the user.
- PKCE does not replace client authentication for confidential clients.
- PKCE does not fix an open redirect URI or an overly permissive scope policy.
- PKCE does not protect an access token leaked after issuance.
- If an attacker controls the client environment deeply enough to steal both the code and the verifier, PKCE alone cannot stop them.
- PKCE does not replace issuer, audience, or resource permission checks at the Orders API.

PKCE is only one layer in the trust chain from **request → code → token → resource**.

### 13.2. Why not use the implicit flow for new applications?

In the historical implicit flow, the access token could appear directly in the authorization response via the browser (typically in the URL fragment). This puts the access token on the front channel, increasing exposure via scripts, history, telemetry, and browser mechanisms.

Under OAuth 2.0 Security Best Current Practice, modern applications should use **Authorization Code + PKCE** rather than new designs based on the implicit flow. Using a code does not eliminate every risk, but allows the AS to verify the client/PKCE and return tokens via the token endpoint.

### 13.3. Authorization Code flow is not ROPC

In the legacy Resource Owner Password Credentials Grant (ROPC), the application directly receives the username/password and sends them to the token endpoint. That is a completely different security boundary: the client sees the password and encourages confusion/phishing. The OAuth 2.0 Security BCP recommends against using ROPC.

The Authorization Code flow shifts user authentication responsibility to the trusted AS. Clients should never build their own fake-AS login form asking Alice for her password to "conveniently" exchange for tokens.

## 14. OAuth errors and step-by-step diagnostics

### 14.1. Errors from the authorization endpoint

If Alice denies permission, the AS may redirect the browser back to the client with:

~~~http
HTTP/1.1 302 Found
Location: https://shop.example.com/login/oauth2/code/shop?error=access_denied&state=<ORIGINAL_STATE>
~~~

The client must validate callback context before displaying a message. When the redirect URI is invalid, the AS must not redirect secrets or sensitive errors to an untrusted URI.

### 14.2. Errors from the token endpoint

| OAuth error | Typical cause | Where to inspect |
|---|---|---|
| `invalid_request` | Missing parameter, malformed request, or invalid duplicate parameters | Form encoding and required fields |
| `invalid_client` | Confidential client authentication failed | Secret, `private_key_jwt`, mTLS, registered method |
| `invalid_grant` | Invalid/expired/used code, mismatched client/redirect, or wrong PKCE | Code binding, TTL, verifier, and atomic redemption |
| `unauthorized_client` | Client is not authorized to use that grant type | Client registration, allowed grant types |
| `unsupported_grant_type` | AS does not support the requested grant type | AS policy/capabilities |
| `invalid_scope` | Invalid, unknown, or out-of-policy scope | Registration, policy/consent, exact scope names |

Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

Actual HTTP status/headers must follow OAuth rules for each error; `invalid_client` may carry specific status and `WWW-Authenticate` requirements. Never return raw codes, client secrets, verifiers, refresh tokens, or sensitive user details in error responses. Detailed technical reasons may be audited at the AS with proper redaction.

### 14.3. Errors at the resource server

An invalid or expired access token typically results in HTTP **401** and a Bearer challenge when appropriate:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
~~~

A valid token lacking sufficient scope typically results in HTTP **403** and may include `insufficient_scope`:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
~~~

For resources outside Alice's rights, the application may return 403 or 404 per existence-hiding policy. Do not infer from an OAuth callback HTTP status that requests to the Orders API will be authorized.

### 14.4. Debugging along the trust boundaries

If login succeeds but API calls return 401, check:

1. Did the client **receive an access token**, or only an ID token?
2. Does the token have the Orders API audience, or is it meant for another API?
3. Are the signature/issuer/JWKS and token type valid?
4. Are `exp`, `nbf`, and clock skew within bounds?
5. Is the resource server expecting a JWT while the AS issued an opaque token, or vice versa?
6. Did the `Authorization` header survive proxy hops to the API?

If the API returns 403, inspect the **actually granted scopes** and owner/tenant/action permissions. Never manually edit scopes in a JWT or disable audience validation as a "quick fix."

## 15. Authorization Code + PKCE test matrix

### 15.1. Authorization request and callback

| Case | Expected outcome |
|---|---|
| Valid client, exact redirect URI, PKCE S256, permitted scope | AS can begin authentication and authorization |
| Unregistered Client ID | Do not issue code |
| Client not allowed to use `authorization_code` | Reject per policy |
| Redirect URI not in registration | Reject; do not redirect code/sensitive errors to that URI |
| Redirect URI matches prefix only with different host | Reject |
| Client requires PKCE but omits `code_challenge` | Reject instead of downgrading |
| Malformed S256 challenge syntax | Reject request |
| Scope exceeds client authorization | AS rejects or omits disallowed scopes |
| Callback missing/mismatched `state` | Client rejects, does not exchange code |
| Callback arrives from an issuer different from initial issuer | Client rejects per anti-mix-up defense |
| Callback replayed after request already completed | Client rejects |
| User denies consent | Client receives valid error, no access token |

### 15.2. Token endpoint and single-use enforcement

| Case | Expected outcome |
|---|---|
| Code matches client, redirect, PKCE, unexpired, unused | Tokens can be issued within grant boundaries |
| Expired code | `invalid_grant` or profile-compliant response |
| Code exchanged a second time | Reject; handle replay per policy |
| Two concurrent requests exchange the same code | At most one successful issuance from the code |
| Code issued to client A but exchanged by client B | Reject |
| Client sends wrong verifier | Reject |
| Code exchange omits verifier when code was bound to a challenge | Reject |
| Client attempts to switch PKCE method to another method | Reject downgrade |
| Redirect URI at exchange differs from authorization request | Reject per protocol rules |
| Confidential client omits client authentication | Reject |
| Public client sends only `client_id` | Do not treat as authenticated confidential client |
| Client injects `subject=admin` or `scope=orders:delete` | Never grant subject/scope beyond the grant |

### 15.3. Access token, resource server, and OIDC

| Case | Expected outcome |
|---|---|
| Valid access token, matching `aud`/`scope`, principal owns resource | May ALLOW |
| Access token with valid signature but wrong issuer | DENY |
| Access token with valid issuer but wrong audience | DENY |
| Expired access token or before `nbf` | DENY per time and configured leeway |
| Opaque token introspection reports `inactive` | DENY |
| ID token sent to Orders API instead of access token | DENY due to wrong purpose/profile |
| Access token has `orders:read` but Alice requests Bob's order | DENY unless authorized |
| Client requests broad scope but AS grants narrow scope | Client must obey granted scope, not assume broad scope |
| Token leaked in URL/logs | Detected by redaction tests; trigger incident response |
| Refresh token reused after rotation | AS detects replay and handles family/grant |

### 15.4. Production observability signals

- Completion rate of authorization requests, errors from redirect/PKCE/state/issuer, and consent outcomes.
- Rate of token endpoint `invalid_grant` or `invalid_client` responses, safely categorized.
- Volume of access tokens issued by **client, audience, grant type, scope, and TTL** without logging raw tokens.
- Rate of 401s at the resource server from issuer/audience/time, and 403s from scope/resource authorization.
- Code reuse and refresh token reuse events.
- Clock skew across the AS, client/backend, and resource server.
- Redirect paths through proxies/CDNs and redaction health in tracing/APM.

Logs should contain only metadata needed for analysis under data protection policies. Never record raw authorization codes, `code_verifier`, access tokens, refresh tokens, ID tokens, client assertions, or secrets.

## 16. Reasoning scenarios

### Scenario A — intercepted code

Alice completes login and the AS redirects the code to a native app. A malicious app reads the code but does not have `code_verifier`.

**Question:** Can the attacker exchange the code for an access token?

**Answer:** If the AS enforces PKCE S256 and code/client/redirect binding properly, having only the code is insufficient. However, redirects and storage must still be protected so the verifier is not leaked as well.

### Scenario B — static state

Shop Web uses `state=123` for every login because the AS already supports PKCE.

**Question:** Does this provide sound request-response binding?

**Answer:** No. A static state does not securely bind to a specific session/request. The client should implement proper CSRF/request binding, such as an unpredictable session-bound state alongside profile-required PKCE/issuer checks.

### Scenario C — unlimited code exchanges

The token endpoint only checks whether the code is unexpired without tracking consumption state. Two concurrent requests both receive tokens.

**Question:** Where is the flaw?

**Answer:** Authorization codes must be single-use; atomic transactions/compare-and-swap and replay handling are required. A short TTL does not substitute for single-use enforcement.

### Scenario D — redirect to a lookalike domain

The client registers `https://shop.example.com/callback`, but the AS allows any URL with the prefix `https://shop.example.com`.

**Question:** What is the risk?

**Answer:** Uncontrolled prefix matching can lead to redirect URI manipulation, especially if there is an open redirect or faulty host parsing. URIs must be matched against registration per protocol rules.

### Scenario E — OAuth vs. login

The client receives an access token with `scope=orders:read` and treats claims inside the token as proof of browser login without performing OIDC validation.

**Question:** Is this appropriate?

**Answer:** OAuth access tokens are primarily intended for resource servers, not as a client login protocol. When verified user identity is needed, use an OIDC ID token with issuer/audience/nonce/time validation per profile.

### Scenario F — client requests extra scopes during refresh

Alice granted `orders:read`, and later the app uses the refresh token to request `orders:delete` as well.

**Question:** May the AS grant it?

**Answer:** Grants must not be expanded simply because a refresh token is valid. New permissions require going through an appropriate authorization/consent or approval flow.

### Scenario G — logged in, yet the API returns 401

Shop Web receives an ID token with audience `shop-web` and uses it to call the Orders API.

**Question:** What causes the 401 error?

**Answer:** The API did not receive an access token with the right purpose/audience. The client must obtain an access token intended for the Orders API rather than using an ID token as a bearer API credential.

### Scenario H — valid token, unauthorized resource

Alice holds an unexpired access token with the right audience and `orders:read` scope. She requests Bob's unshared order data.

**Question:** May the API return the data?

**Answer:** No. Authorization must evaluate principal, action, resource, and tenant; scope is only one condition.

### Scenario I — client using two ASes

Shop Web supports both issuer A and issuer B. The callback carries a code from A, but the client selects token endpoint B from an untrusted URL parameter.

**Question:** What needs protection?

**Answer:** This is an authorization server mix-up risk. The client must bind the issuer/token endpoint to the pending authorization request, use trusted metadata, and verify the authorization response issuer when applicable.

### Scenario J — code exchanged safely, but logs capture the token response

The system implements PKCE properly and the token endpoint succeeds, but HTTP debug logs record the raw refresh token and access token.

**Question:** Was PKCE enough to protect the system?

**Answer:** No. PKCE reduces the risk of an intercepted code being exchanged, but does not protect issued tokens that get logged. Redaction, secure storage, TTL/rotation/revocation, and credential exposure response are required.

## 17. Checklist for designing a secure Authorization Code flow

Before deploying an OAuth client and Authorization Server to production:

1. **Client registration:** accurate client type, allowed grant types, redirect URIs, and authentication method.
2. **PKCE:** fresh random verifier per request, `S256` used, AS enforces without skipping/downgrading.
3. **Request binding:** verify `state`/CSRF, issuer, and pending authorization request; use `nonce` when OIDC/profile requires.
4. **Authorization endpoint:** authenticate the user at the AS, grant scopes/resources strictly per policy and consent.
5. **Redirect:** strictly registered and validated URIs, no open redirects leaking codes.
6. **Authorization code:** short TTL, unpredictable, bound to client/redirect/PKCE/grant, atomically single-use.
7. **Token endpoint:** POST over HTTPS, authenticate confidential clients, reject invalid/expired/replayed codes.
8. **Token issuance:** issue access tokens with accurate subject/client/scope/audience, TTL, and token type/profile.
9. **OIDC:** verify ID token issuer, audience, signature, timestamps, and nonce if applicable; never use ID tokens to call APIs.
10. **Resource server:** verify JWT/opaque token, issuer, `aud`, `exp`/`nbf`, scope, and permissions on specific resources.
11. **Refresh:** grant cannot expand, rotation or sender constraint where required, revocation plan in place.
12. **Transport/storage:** never place tokens/codes/verifiers in logs or inappropriate URLs; TLS and secret storage enforced.
13. **Browser:** proper CORS (never treating CORS as authentication); CSP, XSS defense, and session/CSRF for BFFs.
14. **Operations:** key/secret rotation, code/reuse alerts, redaction, incident response, and negative test matrix.

**Summary:** The Authorization Code flow enables a client to obtain tokens from an Authorization Server using a **short-lived, single-use authorization code** rather than passing access tokens directly via browser redirects. **PKCE S256, state/request binding, issuer/redirect validation, and client authentication when applicable** protect the code exchange step. Once tokens are issued, the system must still protect **access tokens, refresh tokens, audience, scope, lifetimes, revocation, and resource/action permissions**. A secure token issuance flow is a chain of trust decisions, not just a single successful redirect.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code Grant, authorization endpoint, token endpoint, scopes, and refresh tokens.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE, `code_verifier`, `code_challenge`, and S256.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, redirect security, refresh replay, and modern OAuth flow protections.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): binding the issuer in the authorization response to prevent mix-up.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external browsers, redirect URIs, and native clients.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): metadata and trusted AS endpoint discovery.
- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126): pushing authorization requests over a back channel when supported by the profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for specific resources.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream tokens and delegation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, 401/403 responses, and access token transport.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims and token validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens/refresh tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP sender-constrained tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC Authorization Code flow, ID tokens, `nonce`, and login verification.
- [Spring Security Reference — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): implementing OAuth2/OIDC client login.
- [Spring Security Reference — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): client registration, authorized clients, and token lifecycle.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): guidance on securing OAuth flows.
