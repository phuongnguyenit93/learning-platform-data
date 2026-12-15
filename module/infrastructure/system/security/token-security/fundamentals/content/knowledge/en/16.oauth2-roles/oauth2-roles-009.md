# Authorization endpoint

## 1. What is the authorization endpoint?

In OAuth 2.0, the **authorization endpoint** (commonly named `/authorize`) is the interface provided by the **authorization server (AS)** so the **resource owner/user interacts via a user agent** to approve or deny an access request initiated by a client. In the **Authorization Code** flow, succeeding at this endpoint typically produces a **short-lived authorization code**, which the client then exchanges at the **token endpoint** for tokens.

For example, a web application wants user permission to read orders:

```text
User/Browser -> Authorization Endpoint (/authorize)
             -> Authenticates user when needed
             -> Validates client, scope, resource, consent/policy
             -> Returns authorization code to registered redirect_uri

OAuth Client -> Token Endpoint (/token)
             -> Exchanges authorization code + PKCE verifier
             -> Receives access token (and other tokens if issued)
             
OAuth Client -> Orders API (resource server)
             -> Presents access token with matching audience
             -> API validates and authorizes
```

**Do not equate:** "The user clicked Allow at the authorization endpoint" with "every API must accept any token from the client". The authorization endpoint is only **one segment of the trust chain**; the AS also checks the grant on token issuance, and the resource server checks issuer, audience, lifetime, scope, resource permissions, and revocation status where needed.

> **Key point:** The authorization endpoint **initiates and handles interactive authorization with the user agent**, not where a client sends a refresh token to fetch a new access token. In modern standard Authorization Code flows, access tokens are obtained from the **token endpoint** in a separate transaction.

This **"Authorization endpoint"** lesson belongs to the **OAuth2 roles** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It situates this endpoint within OAuth 2.0/OIDC roles and the security token lifecycle, linking JWTs, opaque access tokens, refresh tokens, `scope`, `audience`, issuance, storage, revocation, and preventing token theft or replay.

## 2. How do the four OAuth 2.0 roles interact?

OAuth 2.0 separates four functional roles, even though one product may fulfill multiple roles in practice:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Party capable of granting access to a protected resource | User with rights to orders |
| **Client** | Software requesting and using access permissions | Web portal, mobile app, backend job |
| **Authorization server (AS)** | Authenticates/authorizes per grant and policy, issues tokens | `https://auth.example.com` |
| **Resource server (RS)** | Stores or serves protected resources, verifies access tokens and permissions | Orders API |

A web browser **is not a fifth OAuth role in the protocol sense**. The browser is the **user agent** used to direct the user to the AS and return responses to the client. In an SPA, client code may run inside the browser; in a BFF app, the main OAuth client code can run on the backend while the browser carries only user interaction and session cookies.

```mermaid
sequenceDiagram
    actor U as Resource Owner
    participant UA as Browser / User Agent
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Wants to connect/login and view orders
    C-->>UA: Directs to AS authorization endpoint
    UA->>AS: Authorization request
    AS->>U: Prompts login/consent if policy requires
    U-->>AS: Completes valid interaction
    AS-->>UA: Redirects to client with authorization code
    UA->>C: Callback with code and state
    C->>AS: Token request with code + PKCE verifier
    AS-->>C: Access token with valid scope/resource
    C->>RS: Calls API with access token
    RS->>RS: Verifies token, audience, scope, and permissions
    RS-->>C: Permitted data
```

**The resource owner is not necessarily an interactive user present in every grant.** For example, `client_credentials` usually serves a client/workload with no user login step at the authorization endpoint. Therefore, **not every OAuth flow goes through `/authorize`**.

### 2.1. "Authorization" in two different places

The word *authorization* is sometimes used for two distinct decisions:

1. **At the AS:** which grant/token with which scopes/resources can the client receive?
2. **At the RS:** is this specific request permitted to edit order 42 in tenant Alpha?

The outcome at the AS establishes the **token's upper bound** per policy, yet never replaces RS checks on resource permissions and the principal's current rights.

## 3. Distinguishing easily confused endpoints

| Endpoint | Provider | Primary caller | Purpose |
| --- | --- | --- | --- |
| **Authorization endpoint** | AS | Browser/user agent via redirect | Interactive authentication, consent/authorization; returns code or appropriate response |
| **Token endpoint** | AS | OAuth client | Exchanges authorization codes, refresh tokens, or supported grants to issue tokens |
| **Pushed Authorization Request (PAR) endpoint** | AS if supported | OAuth client | Pushes authorization request parameters over a direct channel, returning `request_uri` |
| **Token revocation endpoint** | AS if supported | Permitted OAuth client | Requests token revocation |
| **Token introspection endpoint** | AS if supported | Authorized RS/client per policy | Queries token status and metadata |
| **UserInfo endpoint** | OIDC provider if implementing OIDC | Client with matching access token | Returns user claims per OIDC protocol |
| **Protected resource endpoint** | RS | Client with access token | Accesses business data |

Illustrative URLs:

```text
Authorization: https://auth.example.com/authorize
Token:         https://auth.example.com/token
Introspection: https://auth.example.com/introspect
Revocation:    https://auth.example.com/revoke
Orders API:    https://orders-api.example.com/orders
```

**Path names are not fixed by the OAuth standard.** An AS may use `/oauth2/authorize`, `/protocol/openid-connect/auth`, or another path. Never guess endpoints from a domain name; clients should use **trusted issuer metadata/configuration** and official URLs published by the AS.

### 3.1. OAuth Authorization Server Metadata

RFC 8414 defines OAuth authorization server metadata containing fields such as `issuer`, `authorization_endpoint`, `token_endpoint`, and published capabilities.

For OIDC, **OpenID Provider Configuration** serves discovery at the corresponding OIDC endpoint. Discovery addresses and URL construction follow the defined profile/issuer; **never** accept URLs from untrusted requests to fetch configurations or keys automatically.

Simplified metadata example (illustrative):

```json
{
  "issuer": "https://auth.example.com",
  "authorization_endpoint": "https://auth.example.com/authorize",
  "token_endpoint": "https://auth.example.com/token",
  "response_types_supported": ["code"],
  "code_challenge_methods_supported": ["S256"]
}
```

Clients must **bind metadata to a chosen trusted issuer**, enforce TLS, and prevent confusion when working with multiple authorization servers.

## 4. Why is the authorization endpoint called through a browser?

In the authorization code flow, the client needs the user to interact directly with the AS when required to:

- Sign in with an AS-supported method (password, passkey, MFA, SSO session, etc.).
- Review what permissions the client is requesting.
- Grant or deny consent when policy requires.
- Return to the app with a **bounded and verifiable** outcome.

**Clients must never ask users to enter their AS password into a client-owned form to "fetch a code on their behalf".** Redirecting to the AS preserves the credential boundary: users respond to challenges on the AS itself, not through a third-party client.

### 4.1. Front channel and back channel

**Front channel** travels through the user agent/browser:

```text
Client -> Browser redirect -> AS /authorize
AS -> Browser redirect -> Client redirect_uri?code=...&state=...
```

**Back channel** (or direct request to the token endpoint) is executed by the OAuth client:

```text
Client -> AS /token
          grant_type=authorization_code
          code=...
          code_verifier=...
          client authentication when required
AS -> Client
      access_token, expires_in, token_type, ...
```

In pure browser-based SPAs, the token request may be a direct browser `fetch` requiring proper CORS; that is still the **token endpoint**, not the authorization endpoint. Distinguish "back channel" by **protocol role and purpose**, not as always implying a secret backend exists.

### 4.2. Never pass user credentials through the client

When a user signs in at the AS, the client normally receives only an **authorization code** and subsequently tokens within granted boundaries. The client should never see the user's IdP password or MFA secret. If an app prompts for IdP credentials on its own page to initiate OAuth, reconsider the architecture due to phishing and credential-leakage risks.

## 5. What does an authorization request contain?

For a basic **Authorization Code Grant**, the client triggers a request to the authorization endpoint via browser navigation.

Example URL with encoded parameters:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&scope=orders%3Aread&state=<random_state>&code_challenge=<s256_challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

`<random_state>` and `<s256_challenge>` are placeholders, **not production values**.

| Parameter | Role | Critical security point |
| --- | --- | --- |
| `response_type=code` | Requests an authorization code | Do not switch to flows returning access tokens via front channel |
| `client_id` | Registered OAuth client identifier | **Not a secret**; does not prove the client is authenticated |
| `redirect_uri` | Destination where client expects the response | Must be strictly validated by AS against registered URIs |
| `scope` | Permissions/ranges the client asks for | **Requesting** is not **being granted** |
| `state` | Value used by client to correlate request and callback | Must be unguessable, bound to transaction/session, and verified |
| `code_challenge` | Value derived from the code verifier | AS must store/bind it to the authorization code |
| `code_challenge_method=S256` | PKCE algorithm | Prefer S256; block downgrades per policy |
| `resource` | Resource Indicators, if supported by AS | AS must validate allowed resource, never blindly copy into audience |
| `nonce` | OIDC value if used by flow/client | Binds ID token and mitigates replay per OIDC rules |
| `prompt`, `max_age` | OIDC options when supported | Governs interaction/re-authentication; grants no API permissions by itself |

**Not all parameters above are mandatory in every OAuth request.** Requirements and support depend on grant, AS, PKCE/BCP, OIDC, and metadata. For instance, `redirect_uri` may have rules allowing omission when a single URI is unambiguously registered; even then, the AS must select a single exact destination per contract.

### 5.1. GET or POST?

In OAuth 2.0 (RFC 6749), the authorization endpoint must support **HTTP GET**; the AS may also support **POST** per specification. In common web flows, clients navigate the browser to the authorization URL, making GET widespread.

**Never place bearer access tokens, refresh tokens, client secrets, or passwords in the authorization URL.** Query parameters leak into browser history, extensions, CDN/proxy logs, and telemetry. Requests should carry only **permission proposals**, nonces/challenges, and non-long-lived binding values.

### 5.2. Scopes are decided by the AS, not self-granted by the client

Suppose a client requests:

```text
scope=orders:read orders:write payments:refund
```

If the client is registered only for `orders:read` and the user can only view orders, the AS must never **grant everything by default** just because the query contained those scopes. The AS must evaluate client registration, grant, user/workload, consent, target resource, and policy.

If the AS grants fewer scopes than requested, the OAuth 2.0 token response must communicate the **actually granted scopes** as required. Resource servers still check business permissions on requests rather than treating a consent screen as proof the user can modify all data.

## 6. PKCE at the authorization endpoint and token endpoint

**Proof Key for Code Exchange (PKCE, RFC 7636)** binds an authorization code to a client-generated **code verifier**. With method `S256`:

```text
code_verifier:  valid random string kept secret by client for the transaction
code_challenge = BASE64URL(SHA256(ASCII(code_verifier))) without padding

/authorize receives: code_challenge, code_challenge_method
/token receives:     authorization_code, code_verifier
```

The AS stores or protects the link between the authorization code and `code_challenge`. When the client brings the code to the token endpoint, the AS recomputes the challenge from the verifier and compares per profile.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant UA as Browser
    participant AS as Authorization Server
    C->>C: Generates code_verifier + state
    C->>C: Computes code_challenge = S256(verifier)
    C-->>UA: Redirects to /authorize with code_challenge
    UA->>AS: Authorization request
    AS->>AS: Verifies client/redirect/scope and user interaction
    AS-->>UA: Redirects back to client with authorization code
    UA->>C: Receives code + state
    C->>C: Validates state and transaction
    C->>AS: POST /token with code + code_verifier
    AS->>AS: Verifies unexpired/unused code + PKCE binding
    AS-->>C: Access token if all checks pass
```

### 6.1. Java example generating verifier and challenge

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceExample {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    private static String randomUrlSafe(int byteCount) {
        byte[] bytes = new byte[byteCount];
        SECURE_RANDOM.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args) throws Exception {
        // 32 random bytes -> 43 Base64url chars, valid for verifier.
        String codeVerifier = randomUrlSafe(32);
        String state = randomUrlSafe(32);

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(codeVerifier.getBytes(StandardCharsets.US_ASCII));

        String codeChallenge = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);

        // Log metadata only; NEVER log actual verifier, state, or code.
        System.out.println("code_challenge_method=S256");
        System.out.println("challenge length=" + codeChallenge.length());
        System.out.println("state length=" + state.length());

        // Persist codeVerifier and state in a protected transaction store.
        // Build authorization request using a proper URI/query builder.
    }
}
```

This is only a **value-generation example**, not a complete OAuth client. You need transaction management, storage, redirect URIs, sessions, exact state verification, callback handling, token endpoint requests, and error handling via a proper library.

### 6.2. PKCE is not "code encryption"

The authorization code may still appear in the redirect URI over the front channel. **PKCE ensures someone stealing only the code cannot easily exchange it for tokens without the verifier.** It does not encrypt the code, replace TLS, control scope/audience by itself, or protect refresh tokens from theft.

Clients using PKCE must never put `code_verifier` in the authorization URL, browser history, or logs. The verifier remains on the **client side executing the token request**, bound to the exact transaction.

### 6.3. Preventing downgrade and reuse

The AS must:

- Accept `S256` per profile and require PKCE for clients/grants when mandated by policy.
- Bind the code challenge to the **specific authorization code**.
- Ensure token requests cannot omit the verifier when the code was issued with PKCE.
- Never silently downgrade from `S256` to `plain` against policy.
- Enforce **single-use** authorization codes; replayed codes must be rejected and handled per policy.
- Bind the code to the exact client and `redirect_uri` where applicable.

OAuth 2.0 Security BCP (RFC 9700) strengthens guidance to use PKCE even for confidential clients. Never rely solely on client secrets to stop authorization code interception or substitution.

## 7. `redirect_uri`: the most critical checkpoint

The authorization endpoint normally returns outcomes by redirecting the browser to a client URI. If the AS accepts arbitrary `redirect_uri` values:

```text
GET /authorize?
    client_id=legitimate-client
    &redirect_uri=https://attacker.example/callback
    &response_type=code
```

The AS can deliver the **authorization code** or sensitive data directly to an attacker-controlled location. This creates a severe **authorization code leakage/open redirect** risk.

### 7.1. Pre-registration and strict matching

The AS needs **registered redirect URIs** per client and must validate requests per standard/profile. Key principles:

- Never allow redirects to arbitrary domains just for sharing a prefix.
- Never treat `https://client.example.com` and `https://client.example.com.evil.invalid` as the same destination.
- Never use broad wildcards like `https://*.example.com/*` to cover all redirects.
- Never trust user-supplied redirect URIs outside registration.
- Never rely on HTTP `Referer` or `Host` as proof an address is approved.
- Per security BCP, prefer **exact string matching**, with narrow standard exceptions such as dynamic port handling on native loopback redirects.

Example configuration:

```yaml
client_id: "orders-web"
registered_redirect_uris:
  - "https://client.example.com/oauth/callback"
  - "https://client.example.com/account/connect/callback"
```

This is a **descriptive configuration**, not an executable file for a specific AS.

### 7.2. Never return errors through an untrusted redirect URI

If a request carries an invalid `redirect_uri`, the AS **must not redirect the browser to that URI** to report the error, as doing so creates an open redirect or leaks data. The AS should display a safe error page on the **AS origin** or handle it per profile.

If the redirect URI **was validated** yet the user denies consent, the AS can deliver an **authorization error response** back to the verified client URI along with `state` if supplied.

### 7.3. Open redirects inside the client application itself

Even a registered URI becomes unsafe if the client endpoint acts as an open redirect:

```text
https://client.example.com/callback?next=https://attacker.example/
```

If the callback immediately forwards `code` and arbitrary parameters onto `next`, the code can leak. The client callback must **process code/state first, never reflect credentials in redirects**, avoid open redirects, and control `Referrer-Policy`, logs, and URL cleanup.

## 8. `state` and preventing callback CSRF

An OAuth client must correlate authorization responses with **requests it initiated itself**. The `state` parameter is commonly used to mitigate **cross-site request forgery (CSRF)** and authorization response injection.

A sound pattern:

1. Before redirecting, the client generates an unguessable random `state`.
2. The client stores `state` **bound to the browser transaction/session**, alongside issuer, redirect URI, and PKCE verifier.
3. Send `state` in the authorization request.
4. The callback must bring back the exact `state` of an active transaction.
5. The client verifies exact equality and **marks the transaction consumed** prior to or during code exchange.
6. Missing/wrong/mismatched state → reject callback and attach no wrong session.

```text
Transaction before redirect:
  state = s-unique
  pkceVerifier = v-unique
  issuer = https://auth.example.com
  redirectUri = https://client.example.com/callback
  sessionBinding = browser-session-42

Callback:
  /callback?code=c-123&state=s-unique

Client:
  compare callback.state with transaction.state
  verify binding/session/expiry/one-time-use
  perform token exchange only when valid
```

**Never use** a static `state=123`, user IDs, predictable timestamps, or raw `returnUrl` values as state. To retain internal navigation targets, store them **server-side keyed by random state** or use integrity-protected structures suited to the threat model.

### 8.1. How do `state` and PKCE relate?

Both correlate transactions, yet are not identical:

| Mechanism | Primary binding | Checked where? |
| --- | --- | --- |
| `state` | Authorization response/callback to client transaction | **OAuth client** at redirect callback |
| PKCE `code_challenge/code_verifier` | Authorization code to client's secret verifier | **AS** at token endpoint |
| `nonce` in OIDC | ID token to authentication request when required/used by profile | **OIDC client** after verifying ID token |
| `iss` in authorization response (RFC 9207) | Authorization result to corresponding issuer | **Client** on receiving response to prevent AS mix-up |

Some profiles/apps properly leverage PKCE as part of CSRF defense, yet **omitting `state`** requires explicit grounding in BCP and specifications—never assume "we have PKCE so we can skip callback validation". For ordinary apps, `state` bound to session and transaction remains clear and valuable.

### 8.2. Verify `state` before establishing an application session

Never create a new user session, attach tokens to a signed-in user, or navigate to private data **before verifying the callback**. Binding failures enable login CSRF, session swapping, or linking an attacker's account into the victim's browser.

## 9. Authorization code response

When all conditions pass at the AS in Authorization Code flow, the AS generates an authorization code and redirects the browser back to the client:

```http
HTTP/1.1 302 Found
Location: https://client.example.com/callback?code=<short_lived_code>&state=<original_state>
Cache-Control: no-store
```

The authorization code:

- Is **short-lived** and exchangeable only once.
- Is bound to the **client** it was issued to.
- Is bound to `redirect_uri` when required by profile/request.
- Is bound to `code_challenge`/PKCE verifier when PKCE is used.
- Is not an access token for calling APIs.
- Must never become a long-lived secret; keep codes out of logs, URL history, and app tracking wherever possible.

The AS may add `iss` per RFC 9207 when supported. Clients must validate responses per contract and never accept unfamiliar parameters as token-issuance proof.

### 9.1. Code is an intermediate outcome, not "blanket authorization"

Receiving a code in the browser **does not prove the API granted data access**. The client must still send the code to the token endpoint, where the AS checks single-use, client binding, redirect URI/PKCE, and policy. The issued access token may carry **narrower scope/resource than requested**, or the token request may fail if the grant is no longer valid.

### 9.2. Sample token request

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization_code>&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&client_id=orders-web&code_verifier=<original_verifier>
```

This example shows a **public client with PKCE**. For confidential clients, the AS must authenticate the client per its registered method (e.g., token endpoint authentication); never pass client secrets in URLs or public client JavaScript.

`redirect_uri` in the token request must match the authorization request/code binding per profile. Clients cannot swap URIs to exchange a code for another callback.

### 9.3. Illustrative token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access_token_for_orders>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

A refresh token appears **only if the AS decides to issue one** per client, grant, consent, and policy. Never assume every `/authorize` flow guarantees a refresh token from `/token`.

## 10. Authorization error responses: rejecting in the right place

Users may deny consent, fail to sign in, or the AS may disallow requested scopes/resources.

**Once the redirect URI is verified as valid**, the AS can redirect errors per OAuth:

```http
HTTP/1.1 302 Found
Location: https://client.example.com/callback?error=access_denied&state=<original_state>
Cache-Control: no-store
```

Common OAuth authorization endpoint error codes include:

| `error` | General meaning | Handling guidance |
| --- | --- | --- |
| `access_denied` | Resource owner or AS denied authorization | Client gets no tokens; UX explains appropriately |
| `invalid_request` | Missing/malformed parameter or invalid structure | Fix client request |
| `unauthorized_client` | Client is not permitted to use this authorization request type | Check registration/grant |
| `unsupported_response_type` | AS does not support the requested `response_type` | Use a published flow |
| `invalid_scope` | Invalid, unsupported, or policy-disallowed scope | Adjust scope or grant |
| `server_error` | AS failed due to server error | Do not self-authorize; retry per contract |
| `temporarily_unavailable` | AS temporarily overloaded or under maintenance | Inform user; do not bypass |
| OIDC `login_required` | Request cannot be satisfied without login, often with `prompt=none` | Switch to permitted interactive flow |
| OIDC `consent_required` | Consent needed yet request forbade interaction | Initiate interactive flow if appropriate |
| OIDC `interaction_required` | Other interaction needed per OIDC | Handle on client per protocol |

**Not all errors are redirected.** When client ID or `redirect_uri` is unverified, redirecting to a request-supplied URL is unsafe. Nor should error responses expose account details, internal policies, or AS secrets to the client.

### 10.1. Do not confuse authorize errors with API errors

- `error=access_denied` from the authorization endpoint: **no authorization code issued because authorization was denied**.
- `invalid_grant` from the token endpoint: bad, expired, reused, or invalid code/refresh token for the grant.
- `401 invalid_token` from Orders API: access token rejected by the resource server.
- `403 insufficient_scope` from Orders API: valid token lacking required scope for the operation.

Clients must not react to every error by "retrying refresh tokens endlessly". Error handling must match the **exact endpoint and error category**.

## 11. Authorization endpoint in OpenID Connect

**OpenID Connect (OIDC)** builds an identity authentication layer on OAuth 2.0. When a client requests the `openid` scope, the request becomes an OIDC request under protocol rules, and the authorization endpoint can process OIDC parameters as well:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<state>&nonce=<nonce>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

### 11.1. User authentication does not equate to API authorization

The AS/OP can authenticate users via passkey, MFA, SSO session, or other methods. The resulting **OIDC ID token** (normally returned at the token endpoint in code flow) informs the **OIDC client** about the authentication event.

The access token, by contrast, serves the **resource server**. Orders API must never accept an ID token as an access token even if both share an issuer or carry a familiar `sub`.

| Token | Intended recipient | Used for what? |
| --- | --- | --- |
| **Authorization code** | Exchanged by OAuth client at token endpoint | Intermediate proof of an authorization transaction |
| **ID token** | OIDC client; `aud` typically contains client ID | Client verifies user authentication details |
| **Access token** | Resource server matching audience | Accessing protected resources |
| **Refresh token** | Authorization server | Obtaining new access tokens within grant bounds |

### 11.2. `nonce`, `auth_time`, `max_age`

- **`nonce`:** generated and sent by client in authorization request; when profile/flow uses nonce, client must verify the `nonce` claim in the verified ID token to bind authentication results to the request.
- **`max_age`:** when supported per OIDC, limits acceptable authentication age; may require the OP to re-authenticate the user.
- **`auth_time`:** ID token claim recording authentication timestamp per OIDC; does not mean current roles/tenants/ACLs were refreshed.
- **`prompt=none`:** requests silent processing without interactive UI; if impossible, the OP returns the appropriate OIDC error instead of rendering UI against the request.

**Re-authenticating a user does not prove they remain authorized to issue refunds or modify tenant data.** Authorization still depends on scopes/grants and RS policies.

### 11.3. `offline_access` does not automatically grant a refresh token

In OIDC, `offline_access` requests access while the user is not present, subject to consent/policy conditions. Requesting this scope **does not force the AS to issue a refresh token**. When issued, RTs must be protected via rotation or sender-constraining per threat model and security requirements.

## 12. Least privilege, resources, and audiences

The authorization endpoint receives **permission requests**, not unilateral client dictates of final token bindings.

### 12.1. Requested scopes vs. granted scopes

Suppose a client requests:

```text
orders:read orders:write payments:refund
```

The AS grants only `orders:read` per client/user and resource policies. After exchanging the code, the resulting access token might be:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "iat": 1900000000,
  "exp": 1900000600,
  "scope": "orders:read"
}
```

This is an **illustrative JWT payload, unsigned and incomplete relative to full token profiles**, especially RFC 9068. Both JWT and opaque access tokens require equivalent policies: issuer, audience, lifetime, scope, and grant rights.

If the AS **narrows scope** relative to the request, the client must read actually granted scopes from the OAuth response. Clients must never manually inject `orders:write` into a JWT or assume user consent suffices for every action.

### 12.2. Resource Indicators (RFC 8707)

When supported by the AS, the authorization request can specify the intended resource via the `resource` parameter:

```text
response_type=code
client_id=orders-web
resource=https://orders-api.example.com
scope=orders:read
...
```

The AS must confirm this resource falls within token issuance policy and client permissions. The request's `resource` value **is not an order forcing the AS to copy it verbatim into `aud`**, because audience mapping depends on the AS/RS profile.

When a client needs multiple APIs, prefer requesting **separate per-audience tokens** to limit leak blast radius. Multi-audience tokens should be issued only when genuinely aligned with policy.

### 12.3. RAR for structured authorization requests

Rich Authorization Requests (RFC 9396) can use `authorization_details` to express finer-grained rights than simple scopes, such as refunding a specific transaction:

```json
{
  "authorization_details": [
    {
      "type": "payment_refund",
      "actions": ["refund"],
      "transaction_id": "payment-456",
      "max_amount": "250000",
      "currency": "VND"
    }
  ]
}
```

This is an **illustrative application profile**, not a universal API schema. A client proposing an amount does not mean the AS grants that amount; both AS and RS must check policies and transaction context.

## 13. Consent and authentication UX: AS must stay in control

### 13.1. Authorization endpoint is not "agree to everything"

A well-designed flow clearly conveys what the client is asking for:

- Which client is requesting permission?
- Which resources/APIs are targeted?
- Which rights are read, write, delete, or financial actions?
- Which permissions are allowed by the registered client and current user?
- Is additional interaction/step-up required?

The AS may rely on **prior consent**, first-party/trusted-client policies, or organizational rules to decide whether to render a consent screen. **Not every OAuth request must show a consent UI**, yet every grant must obey issuance policy.

### 13.2. Distinguishing login and consent

- **Authentication:** who the user is / to what assurance level they authenticated.
- **Consent:** whether the user approves the client accessing specified permissions under policy.
- **Authorization decision:** whether the AS allows the scope/resource/grant considering client, user, and policy.
- **Resource authorization:** the RS deciding what a specific request may do with data.

Consent cannot elevate a user's rights past policy; a user permitted only to read orders cannot grant a client refund rights they do not possess.

### 13.3. Defending against phishing and clickjacking

The authorization endpoint and login/consent pages are **high-trust boundaries**:

- Enforce HTTPS/TLS, HSTS, and appropriate traffic-interception defenses.
- Protect sensitive pages from clickjacking using `Content-Security-Policy: frame-ancestors` and compatible headers as needed.
- Never allow clients to supply HTML/JavaScript executing on the AS origin via request parameters.
- Never include credentials or OTP codes in redirect URLs.
- Render registered client identity from trusted AS records, never trusting client names/icons passed in query params.
- Enforce CSRF protection on login/consent forms when AS cookies handle state changes.
- Audit open redirect risks across login/logout pages and navigation paths.

## 14. Specific threats at the authorization endpoint

### 14.1. Authorization code interception

Attackers may steal codes from callback URLs, logs, or hijacked URI handlers. With PKCE, an intercepted code cannot easily be exchanged without the verifier. Still, combine with:

- Registered redirect URIs with strict matching.
- Short-lived, single-use codes.
- Client binding + PKCE verification at the token endpoint.
- TLS and log masking.
- Callback endpoints free of open redirects.
- Protecting verifiers and transactions.

### 14.2. Authorization response injection and login CSRF

An attacker obtains a code for the **attacker's account** and tricks the victim's browser callback into consuming it. Without client state/transaction checks, the victim can be silently logged into the attacker's account.

Consequences include victims unwittingly entering data into the attacker's account. Mitigations:

- Bind responses to transactions/browser sessions using `state` or profile-verified CSRF protections.
- Verify issuer and PKCE properly.
- Never treat an arbitrary code arriving via URL as an automatically valid login request.
- Mark transactions complete and reject replay.

### 14.3. Authorization server mix-up

A client supporting multiple ASs can receive a callback from AS X yet assume it came from AS Y, sending the code to the wrong token endpoint. This can leak codes or authorization context.

Mitigations:

- Bind transactions to the **selected issuer** before redirecting.
- Use **issuer identification in authorization responses** (RFC 9207) when supported by AS and client.
- Match response `iss` against the transaction's issuer.
- Maintain **separate redirect URIs per AS** per architecture/BCP when needed.
- Never switch token endpoints dynamically from untrusted callback parameters.

**`state` alone does not guarantee defense against every mix-up variant** unless the client also binds issuer and endpoints. Choose protections matching the profile and AS capabilities.

### 14.4. Redirect URI tampering

Risk: the AS uses `startsWith("https://client.example.com")` instead of exact matching. An attacker supplies:

```text
https://client.example.com.evil.invalid/callback
```

This value **does not belong to origin** `https://client.example.com`. Prefix matching is a security flaw, not "flexibility".

### 14.5. Scope escalation

The client alters the authorization URL to add `payments:refund`, `admin`, or another resource. The AS must verify **client registration, resource owner, consent, and live policy**; never grant extra permissions just because the URL listed them.

### 14.6. Token substitution: ID token vs. access token?

Clients or APIs get confused when sharing JWT issuers:

- ID token `aud=client_id` must not call Orders API.
- Access token `aud=Orders API` does not replace an ID token for OIDC login verification.
- Authorization codes must never be sent to resource servers.
- Refresh tokens must never be sent in `Authorization: Bearer` to Orders API.

**Token type, audience, and profile are distinct boundaries.**

## 15. PAR: Pushed Authorization Requests

When authorization requests carry many parameters or sensitive/complex payloads, **Pushed Authorization Requests (RFC 9126)** allow the client to **send request contents directly to the AS** before browser navigation.

Conceptual flow:

1. Client pushes authorization parameters to the **PAR endpoint** over a protected direct connection.
2. AS checks applicable conditions, stores/represents the request, and returns a short-lived `request_uri`.
3. Client redirects the browser to the authorization endpoint with `client_id` and `request_uri`.
4. AS retrieves the pushed request, proceeds with authentication/consent, and returns the outcome per flow.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant UA as Browser
    C->>AS: POST PAR endpoint with authorization parameters
    AS->>AS: Validates client/request per policy
    AS-->>C: request_uri + expires_in
    C-->>UA: Redirects /authorize?client_id=...&request_uri=...
    UA->>AS: Authorization request referencing PAR
    AS->>AS: Reads pushed request, login/consent if needed
    AS-->>UA: Redirects back to client with code + state
    UA->>C: Callback
    C->>AS: Exchanges code at /token, PKCE/client auth
```

PAR keeps **full authorization parameters** out of browser URLs and can improve request integrity depending on policy. However:

- PAR **is not the token endpoint**, and `request_uri` is not an access token.
- `request_uri` lifetime and usage follow profile rules.
- The AS must bind requests to the client and disallow unauthorized modifications.
- Never assume parameters pushed via PAR equal granted permissions.
- PAR does not replace PKCE, callback validation, `state`, issuer binding, or access-token validation.

Illustrative PAR response:

```json
{
  "request_uri": "urn:ietf:params:oauth:request_uri:example-opaque-reference",
  "expires_in": 90
}
```

Values and TTL are illustrative; actual request URIs are generated by the AS.

## 16. JAR: JWT-Secured Authorization Request

**JWT-Secured Authorization Request (JAR, RFC 9101)** sends authorization request parameters as a JWT **request object**, usually signed to protect integrity and origin per profile.

Options include:

- `request`: embeds the request object directly if permitted by profile.
- `request_uri`: references the request object via a supported mechanism.
- Combining JAR and PAR in defined deployment architectures.

JAR reduces the risk of authorization parameters being tampered with in transit, yet the AS must still check:

1. Request object signature/trust against client registration.
2. Mandatory claims and parameters, timestamps, and request object issuer/audience per profile.
3. `redirect_uri`, client ID, scope, resource, and policy.
4. Preventing **parameter pollution** when outer parameters conflict with inner request object claims.
5. Replay/expiration, size bounds, and safe input parsing.

**A JWT request object is not a JWT access token.** It is an **authorization request representation**, not proof the user granted access or that a resource server must accept any token.

### 16.1. When to use PAR/JAR?

| Problem | Mechanism that can help |
| --- | --- |
| Very long authorization URLs | PAR keeps parameters off the front channel |
| Need integrity protection on requests | Verified JAR request objects, or profile mandates |
| Need client binding and early validation | PAR with appropriate client authentication/policy |
| Complex authorization details | RAR combined with PAR/JAR by design |
| Need user login/consent and authorization code | **Must still** pass through authorization endpoint, callback checks, and token endpoint |

Never adopt PAR/JAR thinking it replaces redirect, `state`, or PKCE controls. Those layers protect **distinct boundaries**.

## 17. Browser, SPA, BFF, and mobile: how do they differ?

### 17.1. Pure browser SPA

An SPA is a **public client** when all code and credentials execute in the browser. It typically:

- Directs the browser to the authorization endpoint.
- Receives the code at a redirect URI on the SPA origin.
- Checks `state` and holds the PKCE verifier per transaction.
- Calls the token endpoint via CORS if permitted by AS, sending the code verifier.
- Holds tokens per threat model and calls RSs with matching audience.
- Never embeds a client secret in JS as a secret.

**Main risk:** XSS can hijack sessions, steal JS-accessible access/refresh tokens, or call APIs on the user's behalf. The authorization endpoint cannot stop XSS once tokens are issued.

### 17.2. Backend-for-Frontend (BFF)

A BFF acts as a server-side OAuth client:

```text
Browser -> BFF -> redirect /authorize
AS -> Browser -> BFF callback with code
BFF -> /token -> gets AT/RT, stores server-side
Browser -> BFF via HttpOnly session cookie
BFF -> Orders API with AT matching audience
```

The benefit is keeping OAuth refresh tokens out of the browser. Trade-offs include server session stores, cookies, CSRF defenses, and backend refresh synchronization.

**The BFF must still validate `state`, redirect URI, PKCE, configured client authentication, and login CSRF.** Having a BFF never justifies skipping authorization response validation.

### 17.3. Native/mobile

Native apps use the **system browser/external user-agent** to interact with the AS rather than collecting IdP passwords in an untrusted embedded WebView. Redirects can use claimed HTTPS URIs or loopback/private-use schemes per profile/platform.

RFC 8252 describes specific considerations; certain native loopback redirects permit a **port exception** when matching registration, which must never be broadened into arbitrary wildcards for web clients.

Mobile apps are also public clients when distributed binaries cannot hold long-lived shared secrets.

### 17.4. Workloads needing no authorize endpoint

`client_credentials` calls the token endpoint directly for the **client/workload's own permissions**, needing no user agent or authorization code. Never build fake browser redirects for batch jobs just because flows are informally called "OAuth login".

## 18. Authorization endpoint and credential protection

### 18.1. What can leak over the front channel?

Authorization requests and responses can pass through:

- Browser history / URL bar.
- Proxy, AS, and client callback HTTP access logs.
- Browser extensions.
- Client-side telemetry/analytics.
- Referrers or unsafe onward redirects.

**An authorization code remains a sensitive credential despite its short lifetime.** Never log verbatim codes, states, PKCE verifiers, or sensitive request URIs. Never paste full callback URLs containing codes into issue trackers.

### 18.2. HTTP headers and security policies

Apply where appropriate:

- HTTPS/TLS and HSTS per deployment.
- `Cache-Control: no-store` on sensitive responses.
- Restrictive `Referrer-Policy` to avoid leaking query parameters.
- CSP and XSS defenses on login, consent, and callback pages.
- Clickjacking protection on sensitive interactive pages.
- AS/BFF session cookies with `Secure`, `HttpOnly`, `SameSite`, and CSRF defenses.

Do not confuse AS session cookies with OAuth access tokens. AS cookies maintain the **AS authentication session**, whereas token issuance to clients remains governed by grant, consent, and policy.

### 18.3. Header size and query length

If an authorization URL carries excessive `scope`, `claims`, `authorization_details`, or other metadata, browsers/gateways can hit URL/request-target limits. **PAR** keeps complex requests off the URL when supported by the AS.

Never move **access tokens** into query parameters to work around `Authorization` header issues at a resource server. Those are distinct protocol endpoints, and tokens in URLs carry high leakage risk.

## 19. Once the authorization code is issued, what else must the AS check?

At the **token endpoint**, the AS must still check:

- Does the authorization code exist and remain **unexpired/unused**?
- Was the code issued to **this exact client**?
- Does `redirect_uri` in the grant match the URI bound to the code?
- Does `code_verifier` match the registered `code_challenge`?
- Did confidential client authentication pass per policy?
- Do consent/grant, resource/scope, and client/principal status still satisfy rules?
- Does the issued access token target the right audience and granted scopes within current policy?
- If OIDC, does the ID token carry the right issuer/audience and required claims/profile?

**Never treat a freshly issued authorization code as forcing the AS to emit tokens unconditionally.** A front-channel code must still pass every token endpoint constraint.

### 19.1. JWT or opaque access token after exchanging the code?

The AS may issue:

| Access token form | Characteristics | Resource server verification |
| --- | --- | --- |
| **Signed JWT access token** | Self-contained claims and signature | Verifies signature, `iss`, `aud`, time, token type/profile, scope, and permissions |
| **Opaque access token** | String opaque to client/RS | Trusted introspection/lookup, `active` status, audience, scope, TTL, and policy |
| **Sender-constrained access token** | Bound to key/certificate | Beyond token checks, verifies DPoP/mTLS proof per profile |

**The authorization endpoint does not decide RS verification alone.** Token profile, issuance policy, and RS validation must align by design.

### 19.2. Refresh tokens and long-lived lifecycles

If the client receives a refresh token, it is used solely at the AS token endpoint. The AS must bind it to client/grant and scope/resource, enforcing replay defenses via rotation or sender-constraining where applicable—especially for public clients per RFC 9700.

Clients never pass refresh tokens to `/authorize` or callback URLs. Revocation, logout, or role changes may require supplementary mechanisms to block already-issued access tokens early; claims inside old JWTs **do not mutate on their own**.

## 20. Pseudocode for secure authorization endpoint handling

### 20.1. Authorization endpoint on the AS side

```text
function handleAuthorizationRequest(browserRequest):
    request = parseAndLimitAuthorizationRequest(browserRequest)

    client = trustedClientRegistry.find(request.client_id)
    if client missing:
        return showSafeErrorOnAuthorizationServer()

    # MUST validate redirect URI before any response can be sent to it.
    if not registeredRedirectUriMatches(client, request.redirect_uri):
        return showSafeErrorOnAuthorizationServer()

    if not responseTypeAllowed(client, request.response_type):
        return redirectValidatedError("unauthorized_client", request.state)

    if not validPkceParametersForPolicy(request):
        return redirectValidatedError("invalid_request", request.state)

    if not validScopesAndResourcesForClient(request, client):
        return redirectValidatedError("invalid_scope", request.state)

    # Consent/authentication checks must never rely on
    # client-supplied claims/roles.
    user = authenticateViaAuthorizationServerSessionIfRequired()
    if authenticationCannotBeCompletedUnderRequestPolicy():
        return redirectValidatedError(oidcOrOAuthError(), request.state)

    granted = evaluateAuthorization(
        client = client,
        subject = user,
        requestedScopes = request.scope,
        requestedResource = request.resource,
        consent = verifiedConsentOrPolicyDecision()
    )

    if not granted.allowed:
        return redirectValidatedError("access_denied", request.state)

    code = issueShortLivedSingleUseCode(
        boundClient = client,
        boundRedirect = validatedRedirectUri(),
        boundChallenge = request.code_challenge,
        grantedScopes = granted.scopes,
        grantedResource = granted.resource,
        subject = user,
        boundIssuer = trustedIssuer()
    )

    return redirectToValidatedClientCallback(
        code = code,
        state = request.state,
        issuer = trustedIssuerIfResponseIdentificationEnabled()
    )
```

This is **educational pseudocode**, not an OAuth server library for direct deployment. It omits request object/PAR structures, AS form CSRF defenses, session/`auth_time`, risk/MFA, auditing, replay/transaction controls, detailed error redirection rules, cross-node synchronization, and RFC/profile edge cases.

**Specifically:** Never handle a "redirect URI mismatch" by returning `error=invalid_request` to that same URI. Errors must be rendered/rejected on the AS's own safe origin whenever no valid redirect URI exists.

### 20.2. Callback on the OAuth client side

```text
function handleOAuthCallback(callbackRequest, browserSession):
    transaction = loadPendingAuthorizationTransaction(browserSession)

    if transaction missing or transaction.expired:
        rejectCallback()

    if not exactStateMatches(callbackRequest.state, transaction.state):
        rejectCallback()

    if not issuerResponseMatchesTrustedTransaction(
        callbackRequest, transaction.issuer
    ):
        rejectCallback()

    if callbackRequest.error exists:
        finishTransactionWithoutIssuingSession()
        showSafeOAuthError()

    if callbackRequest.code missing:
        rejectCallback()

    # Never derive token endpoint from the callback URL.
    tokenResponse = postToTrustedTokenEndpoint(
        issuer = transaction.issuer,
        code = callbackRequest.code,
        redirectUri = transaction.redirectUri,
        codeVerifier = transaction.codeVerifier,
        clientAuthentication = configuredMethodIfRequired()
    )

    validateTokenResponseAndOidcIdTokenIfApplicable(tokenResponse)
    completeTransactionOnce()
    establishApplicationSessionSafely(tokenResponse)
```

Clients should strip/minimize the lifetime of query strings containing authorization codes in browser URLs after safe handling. Never grant extra permissions or pick wrong accounts from an unverified `sub` in an ID token.

## 21. Common implementation flaws

| Flaw | Consequence | Remedy |
| --- | --- | --- |
| Accepting any `redirect_uri` | Codes or errors sent to attacker pages | Strict registration and URI matching |
| Using `startsWith` on redirect URI | Spoofed domains sharing prefix accepted | Exact matching per BCP with explicit exceptions |
| Redirecting errors to unverified URIs | Open redirect/leak | Display error on AS origin |
| Failing to bind `state` to browser session | Login CSRF, code injection | Unguessable state, transaction binding, single-use check |
| Using PKCE yet allowing omitted `code_verifier` on exchange | Intercepted codes can be abused | AS mandates challenge/verifier binding validation |
| Allowing PKCE downgrade against policy | Weakens code-interception protection | `S256` and profile enforcement |
| Multi-use authorization codes | Replay and repeated token issuance | Single-use codes and reuse handling |
| Code usable by another client | Cross-client code misuse | Bind codes to exact client |
| Multiple ASs without issuer binding | Authorization server mix-up | RFC 9207 or equivalent BCP controls |
| Requested client scope becomes granted scope | Excess privilege | Client/grant/user/consent/resource policy |
| Confusing `client_id` with client secret | Public client treated as authenticated | Proper client authentication at token endpoint |
| Collecting user passwords in client app | Exposes IdP credentials | Browser interacts directly with AS login |
| Accepting ID tokens as RS access tokens | Cross-token confusion | Token type separation and audience validation |
| Putting access tokens in authorization URLs | Token leakage via URLs/logs | Permit only authorized request parameters |
| Logging verbatim codes/PKCE verifiers | Credential leakage | Redact URLs/logs, protect transaction data |
| Assuming `prompt=none` always succeeds | Bypasses login/consent policies | Return proper OIDC error if interaction required |
| Using unprotected `state` as return URL | Open redirect or CSRF | Generate random state + server-side mapping |
| Treating PAR `request_uri` as a token | Credential type confusion | Request reference only; still requires authorize/token |
| Skipping RS checks after user consent | Unauthorized resource access | RS checks tokens + record-level permissions |
| Sending refresh tokens to Orders API | Misuse of credential | Present RTs only at AS token endpoint |
| Frontend hardcoding client secret | Public secret exposure | Public clients use PKCE; confidential secrets stay server-side |

## 22. Authorization endpoint test matrix

Use a **test authorization server** with client `orders-web` registered for callback `https://client.example.com/callback`, supporting Authorization Code + PKCE S256 and resource Orders API. The cases below illustrate contract/profile testing; never use production accounts or tokens.

| Case | Expected outcome | Check |
| --- | --- | --- |
| Valid request with code+PKCE, user approves | Redirects to callback with `code` and matching state | Happy path |
| Unregistered client ID | Safe error on AS, no arbitrary redirect | Trusted registration |
| Unregistered redirect URI | Does not redirect to that URI | Open redirect prevention |
| URI with matching prefix domain | Reject | Exact redirect matching |
| Valid URI but user denies consent | Redirects `error=access_denied` to valid URI | Authorization refusal |
| Missing/invalid `response_type` | Appropriate OAuth error | Grant/response policy |
| Client disallowed authorization code grant | Reject | Client policy |
| Unregistered scope | Reject or narrow per policy | Least privilege |
| Client requests Payments resource when only Orders allowed | Withhold wrong resource rights | Resource validation |
| Valid PKCE S256 | Code exchanges with matching verifier | PKCE binding |
| Wrong PKCE verifier | Token endpoint rejects exchange | Code interception defense |
| Code missing PKCE when required by profile | Authorization/token request rejected | No downgrade |
| Two token requests using same authorization code | Both cannot succeed | Single-use code |
| Code exchanged by another client | Reject | Client binding |
| `redirect_uri` at token request differs from bound URI | Reject | Redirect binding |
| Callback missing required `state` | Client rejects | CSRF binding |
| Callback `state` from another browser session | Client rejects | Login CSRF |
| Replayed callback state after one use | Client rejects replay | One-time transaction |
| Client supporting 2 ASs receives callback from wrong issuer | Client rejects | Mix-up prevention |
| OIDC `nonce` mismatches ID token | Client rejects | OIDC replay binding |
| OIDC `prompt=none` yet login required | Returns proper OIDC error | No forced interaction |
| OIDC `max_age` demands fresh authentication | OP triggers re-auth per policy | Authentication freshness |
| Missing `openid` yet client treats access token as ID token | Client rejects as valid OIDC login | Token type |
| Valid request to PAR endpoint | Returns `request_uri`, usable at authorize | PAR |
| Expired PAR `request_uri` | Reject | PAR expiration |
| Invalid JAR signature | Reject | Request object integrity |
| Conflicting inner/outer JAR params | Handled per profile, never picks broader rights | Parameter integrity |
| Authorization request URL contains secret | Test policy detects/eliminates | Secret leakage |
| Callback attempts open redirect carrying code | Never leaks code to external domain | Callback hardening |
| Error path supplies untrusted `redirect_uri` | Does not redirect | Error safety |
| Code appears in access logs | Test fails, requires redaction | Logging secrecy |
| Authorization endpoint targeted by iframe clickjacking | Framing policy blocks per threat model | UI protection |
| Login/consent form lacks CSRF protection | Test fails | AS session security |
| Access token has wrong `aud` for Orders API | RS rejects despite authorize success | Audience validation |
| Valid access token lacks write scope | RS rejects write operations | Scope/authorization |
| Token used at resource server after revocation | Rejected per revocation contract and TTL | Token lifecycle |
| Confidential client token request lacks authentication | Rejected per policy | Client authentication |
| Browser SPA sends hardcoded client secret | Security review flags error | Public-client model |
| Authorization endpoint flooded with oversized URLs/headers | Bounded and handled without leaking credentials | DoS/resource budgets |

### 22.1. End-to-end testing along the full path

Do not stop at `/authorize` controller tests. Test **end-to-end**:

```text
User agent
  -> authorization request
  -> login/consent
  -> redirect callback
  -> state/issuer/PKCE binding
  -> token endpoint
  -> token validation
  -> Orders API access
  -> logout/revocation when needed
```

An authorization endpoint returning `302` accurately **is not enough** to declare the flow secure if the client skips `state`, the token endpoint permits code reuse, or Orders API skips audience checks.

## 23. Practical scenario: client wants Orders and Payments

Suppose `orders-web` needs to display orders and later adds refund functionality:

**Insecure design:**

- Right at login, the client requests `orders:read payments:refund users:admin`.
- The AS shows an "Allow all" screen.
- The token receives a broad audience spanning Orders, Payments, and Users APIs.
- Resource servers check only the signature, skipping dedicated audience and per-resource checks.

As a result, a single leaked access token exposes massive privileges.

**Better design:**

1. In the initial authorization request, request **only `orders:read`** for Orders API.
2. The AS checks client registration, user policy, and consent if needed; returns an authorization code.
3. The client exchanges the code at the token endpoint with PKCE, receiving an access token with exact audience and sensible lifetime.
4. When the user actually triggers a refund, initiate an **additional authorization flow** or AS-supported scope/resource upgrade with strict policy and step-up auth when needed.
5. Payments API checks Payments audience, refund scope, current user rights, and tenant/transaction/limit rules.
6. Refresh tokens, if issued, never escalate scope/resource upon refresh.

The authorization endpoint is the starting point for **requesting and bounding permissions**, never a convenience tool to grab "highest possible permissions" upfront.

## 24. Design or review checklist

1. **AS metadata:** Does the client obtain `authorization_endpoint` from a trusted issuer per the right profile?
2. **Accurate roles:** Are AS, client, resource owner, user agent, and RS clearly separated?
3. **Right flow:** Does the request use `response_type=code` and PKCE where required by policy, avoiding legacy implicit flows?
4. **Client registration:** Does the AS verify client ID, grant/response types, redirect URIs, and allowed scopes/resources?
5. **Redirect:** Exact URI matching per profile with no wildcards or open redirects?
6. **Error routing:** When redirect URI is invalid, does the AS reject on its own origin without redirecting to an attacker URI?
7. **CSRF:** Does the client generate `state`/transactions and bind callbacks to browser session, code verifier, and issuer?
8. **PKCE:** Proper `S256` challenge, protected verifier, and non-bypassable code binding?
9. **Code:** Short-lived, single-use authorization codes bound to client/redirect/PKCE?
10. **Mix-up:** With multiple ASs, does the client verify response issuer or equivalent BCP controls?
11. **User interaction:** Does the AS handle authentication/consent/step-up per policy without trusting query roles?
12. **Scopes/resources:** Least-privilege tokens, exact audience, never reused across unrelated APIs?
13. **OIDC:** When using OIDC, are ID token, `nonce`, `aud`, and `auth_time` checked per profile, never sending ID tokens to APIs?
14. **PAR/JAR:** If used, are request URIs/objects bound, verified, and time/size-bounded?
15. **Transport:** Keep access/refresh tokens, verifiers, and client secrets out of URLs and logs; proper HTTPS and security headers?
16. **Token endpoint:** Does code exchange verify PKCE, client binding, redirect URI, expiration, and single-use?
17. **Resource server:** Are signature/introspection, issuer, audience, scope, state, and data permissions checked?
18. **Refresh/logout:** Policies for refresh rotation/sender-constraining, session/revocation, and stale claims where needed?
19. **Monitoring:** Audits include correlation IDs and denial reasons without logging verbatim credentials?
20. **Tests:** Covered callback injection, state mismatch, redirect URI tampering, AS mix-up, code replay, and token-type confusion?

## 25. Conclusion

**The authorization endpoint connects the OAuth client, browser/user agent, resource owner, and authorization server to process authorization requests.** In the **Authorization Code + PKCE** flow, it receives authorization requests, enforces client/scope/resource policies, performs interactive login/consent when needed, and returns an **authorization code** via a registered redirect URI. The **token endpoint** then exchanges that code and issues access tokens; the **resource server** verifies tokens and enforces data permissions.

A secure system needs more than `/authorize` returning the right redirect. It requires **strict redirect URI matching, state/callback binding, PKCE S256, single-use codes, anti-mix-up issuer checks, least-privilege consent/policy, OIDC token-type separation, claim management, and token lifecycle controls**. These safeguards interlock while protecting **distinct trust boundaries**.

## Standards for further reading

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization endpoint, authorization code grant, token endpoint, redirects, and scopes.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** code verifier, S256, PKCE binding.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth authorization codes, PKCE, redirect URIs, and security practices.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer in authorization responses to prevent authorization server mix-up.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** issuer and endpoint/capability metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** identifying intended resource recipients for access tokens.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests:** pushing authorization requests via the PAR endpoint.
- **RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR):** integrity-protected request objects.
- **RFC 9396 — OAuth 2.0 Rich Authorization Requests:** `authorization_details` and structured permissions.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agents and redirect URIs for native apps.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and resource server validation rules for JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque token status and metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens and grants.
- **OpenID Connect Core:** `openid`, ID tokens, `nonce`, `auth_time`, `prompt`, and `max_age`.
