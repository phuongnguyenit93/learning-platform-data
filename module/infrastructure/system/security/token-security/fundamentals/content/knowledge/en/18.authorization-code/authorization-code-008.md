# Code exchange at token endpoint

## 1. What does exchanging an authorization code for tokens actually verify?

In the **Authorization Code** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson focuses on the most sensitive step after the Authorization Server (AS) returns an authorization code: **the client sends the code to the token endpoint to obtain an access token**. This step turns a **temporary, short-lived, single-use** authorization artifact into credentials capable of calling APIs.

Suppose Alice signs in and approves the **Shop Web** application to read orders. The Authorization Server redirects the browser back to:

~~~http
HTTP/1.1 302 Found
Location: https://shop.example.com/login/oauth2/code/shop?code=<AUTHORIZATION_CODE>&state=<STATE>
~~~

At this moment, Shop Web **must not treat the code as an access token**, must not send the code to the Orders API, and must not trust browser-supplied parameters as verified identity. The client must:

1. Verify that the authorization response belongs to the right pending request/session using `state` or a profile-compliant binding mechanism.
2. Identify the **exact issuer and token endpoint** of the initiated request.
3. Retrieve the exact `code_verifier` generated before redirecting to the AS.
4. Send an HTTP POST to the token endpoint over TLS, including the code, redirect URI, and client authentication if it is a confidential client.
5. Accept tokens **only after the AS verifies the code, client, PKCE, grant, and issuance policies**.

**Trust model:** the code travels through the **front channel** via the browser, whereas the token request/response uses a direct connection to the AS. PKCE and other bindings prevent someone who merely steals the code from a redirect from bringing it to the AS to obtain tokens.

### 1.1. How this lesson differs from the Authorization Code flow overview

The Authorization Code flow overview traces the journey from authorization request to API. Specifically, **code exchange at token endpoint** dives deep into:

- The HTTP contract of the token request and token response (RFC 6749).
- The difference between `code_challenge` and `code_verifier` (RFC 7636).
- Client authentication, code-to-client binding, and redirect URI binding.
- Atomically verifying that the code is **unexpired, matches the grant, and has not been used**.
- Preventing scope, audience, subject, or permission escalation during code exchange.
- `invalid_grant`, `invalid_client`, replay, retries, race conditions, and auditing.
- Properly receiving access tokens, ID tokens when OIDC applies, and refresh tokens if issued.

## 2. Three roles and two communication channels

| Component | Responsibility |
|---|---|
| **OAuth client** | Receives callback, verifies context, and sends token request with valid proofs |
| **Authorization Server** | Owns token endpoint; authenticates client, checks code/PKCE, and issues tokens per grant |
| **Resource Server** | Receives issued access token, verifies issuer/audience/scope and resource permissions |
| **Browser (user agent)** | Carries user to authorization endpoint and brings code back to redirect URI |

Distinguish the channels:

~~~text
FRONT CHANNEL (Browser)
  AS --redirect--> Client callback: code + state (+ iss if profile supports)

TOKEN REQUEST / BACK CHANNEL
  Client --HTTPS POST /token--> AS: code + code_verifier + client proof
  AS --HTTPS JSON response--> Client: access_token, ...

RESOURCE REQUEST
  Client --Authorization: Bearer access_token--> Orders API
~~~

Never move access tokens, ID tokens, or refresh tokens into callback URLs just because the authorization code goes through a redirect. **The authorization code is also a sensitive credential** and requires a short TTL plus protection against logging, replay, and open redirects.

### 2.1. Public and confidential clients

| Client type | Examples | Proof at token endpoint |
|---|---|---|
| **Public client** | SPA, native/mobile | `client_id` for identification, PKCE verifier; no reliable shared secret |
| **Confidential client** | Backend web, BFF | PKCE verifier **and** client authentication via registered method |

A client secret embedded in JavaScript or a mobile app can be extracted by users; it **does not turn a public client into a confidential client**. `client_id` is an identifier, not a secret proving the sender.

### 2.2. Protecting the issuing endpoint does not mean trusting the browser

A client must never take an arbitrary `iss`, `token_endpoint`, or `client_id` from a callback URL and exchange the code at a browser-specified address. The token endpoint must come from the **client registration/metadata of a trusted issuer** tied to the original authorization request.

If an app supports multiple ASs, it must prevent **authorization server mix-up**. RFC 9207 defines the `iss` parameter in authorization responses when supported; the client must compare it against the expected issuer. Equivalent profile-appropriate mix-up defenses may be used, but never skip issuer boundaries.

## 3. Code exchange diagram from callback to token issuance

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    Note over C,AS: Previously C generated code_verifier and sent S256 code_challenge
    AS-->>B: Redirect callback with authorization code + state
    B->>C: GET redirect_uri?code=...&state=...
    C->>C: Verify state, issuer, session, and pending request
    C->>AS: POST /token: grant_type, code, redirect_uri, code_verifier + client auth if needed
    AS->>AS: Authenticate client and allowed grant
    AS->>AS: Check code unexpired, matching client/redirect URI, unused
    AS->>AS: Verify PKCE S256 and granted scopes/resources
    AS->>AS: Consume code once, commit state
    AS-->>C: JSON: access token, refresh/ID token if granted
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Verify token, audience, scope, principal/action/resource
    RS-->>C: ALLOW or DENY
~~~

In this diagram, **the AS may issue tokens only after every authorization condition passes**. A validly signed token issued to the wrong client, wrong subject, or wrong audience is still a severe issuance flaw.

## 4. Before exchange: what is the code bound to?

When handling an authorization request, the AS issues the code for a specific client and authorization outcome. A code is not a free-floating voucher any app can swap for Alice's tokens.

**Illustrative AS-side** metadata example:

~~~json
{
  "code_record_id": "ac-4f99",
  "client_id": "shop-web",
  "redirect_uri": "https://shop.example.com/login/oauth2/code/shop",
  "code_challenge": "<S256_CHALLENGE>",
  "code_challenge_method": "S256",
  "subject": "alice-123",
  "granted_scopes": ["orders:read"],
  "allowed_resources": ["https://orders.example.com"],
  "issued_at": "2030-01-01T10:00:00Z",
  "expires_at": "2030-01-01T10:05:00Z",
  "status": "ACTIVE"
}
~~~

This is **not a standard OAuth schema**, nor an authorization code payload exposed to the client. The AS may store it server-side or use another integrity-protected mechanism, provided these invariants hold:

1. **Unpredictable code:** sufficient entropy, not derived from user IDs or simple timestamps.
2. **Short-lived code:** exists only long enough for a single redirect and exchange.
3. **Belongs to one client:** cannot be transferred to another client simply because the other client knows the code string.
4. **Bound to original redirect URI:** token request must obey matching rules.
5. **Bound to PKCE challenge:** verifier is checked exclusively against the challenge of that exact authorization request.
6. **Bound to grant/subject/scope/resource:** the token endpoint must never take new permissions from client-supplied fields.
7. **Single-use code:** requires status checking and atomic consumption, even under concurrent requests.

Raw codes need not be stored in the database if a verifier/hash or secure lookup from a high-entropy random code can be used. Protect this data from uncontrolled logs and backups.

### 4.1. `code_verifier` and `code_challenge` are not the same value

With PKCE S256:

~~~text
code_verifier  = random secret string generated by client for one request
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
~~~

The **authorization request** sends `code_challenge`, whereas the **token request** sends `code_verifier`. The AS checks the verifier against the challenge bound to the code at issuance.

Never send the verifier in the authorization request URL, never reuse one static verifier across users/sessions, and never silently downgrade to `plain` because a code failed to exchange. RFC 7636 requires verifiers of **43–128 characters** from the allowed set; modern deployments should prefer **S256**.

### 4.2. Client must store pending request context

Example client state managed in a suitable session/store:

~~~text
pending_authorization:
    state
    issuer
    client_registration_id
    redirect_uri
    code_verifier
    requested_scopes/resources
    created_at, expires_at
    consumed = false
~~~

`state` should be unpredictable, bound to the request/session, and verified at callback when used. OIDC `nonce` is a separate mechanism binding the ID token to the authentication request per profile; **`nonce` does not replace PKCE or `state`**.

When a callback has the wrong `state` or issuer, the client should **stop before the token request** to avoid sending codes to the wrong AS or binding a session to an unrelated response.

## 5. Proper HTTP request at the token endpoint

Per RFC 6749 Section 4.1.3, the client sends an **HTTP POST** to the token endpoint over TLS with **`application/x-www-form-urlencoded`** parameters. Authorization codes, client credentials, and PKCE verifiers are sensitive and should never appear in query strings.

### 5.1. Public client using Authorization Code + PKCE

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&client_id=shop-spa&code_verifier=<CODE_VERIFIER>
~~~

Placeholders are for study only. The token request in the example contains:

| Parameter | Purpose |
|---|---|
| `grant_type=authorization_code` | Selects the authorization code exchange grant |
| `code` | Single-use authorization code just issued by the AS |
| `redirect_uri` | Matches the original authorization request URI per OAuth rules |
| `client_id` | Identifies a client not authenticating with a secret-based method |
| `code_verifier` | PKCE proof verified against the challenge bound to the code |

**Never send `code_challenge` in the token request instead of `code_verifier`.** The client already sent the challenge earlier; the token endpoint needs the verifier to recompute and compare.

### 5.2. Confidential client: PKCE plus client authentication

For a confidential web backend registered with `client_secret_basic`:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <BASE64_OF_ENCODED_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&code_verifier=<CODE_VERIFIER>
~~~

In OAuth Basic auth, client ID and client secret must each be `application/x-www-form-urlencoded` encoded before joining them as username/password for Basic (RFC 6749 §2.3.1). **Base64 is not encryption**. Secrets must remain on the backend/secret manager, travel over TLS, and never appear in browser bundles.

Never send `client_secret_basic`, `client_secret_post`, and a client assertion simultaneously and expect the AS to pick whichever works. Client authentication must match the **exact registered method** permitted by the AS; conflicting authentication mechanisms must be rejected per contract.

### 5.3. Redirect URI in the token request: a common failure point

If `redirect_uri` was included in the authorization request, RFC 6749 requires the token request to include it as well and **match verbatim** the value from the authorization step. Match per specification/profile and registration rules—never treat a similar-looking path as equivalent.

Example:

~~~text
Authorization request:
  redirect_uri = https://shop.example.com/callback

Token request:
  redirect_uri = https://shop.example.com/callback
  => Eligible to pass URI check.

Token request:
  redirect_uri = https://shop.example.com/callback/other
  => DENY.

Token request:
  redirect_uri = https://shop.example.com.attacker.test/callback
  => DENY.
~~~

Do not check with `startsWith`, compare only hostnames, ignore paths, or accept generic wildcards. Some native app profiles such as loopback redirects have specification exceptions (e.g., dynamic port at registration), **not an exemption from matching the URI bound to the code**.

If `redirect_uri` was omitted in the authorization request, rules differ per RFC 6749 and AS configuration; never assume the token endpoint may substitute an arbitrary redirect URI. **The simplest consistent implementation always sends and binds a specific redirect URI in both steps when permitted/required by the profile.**

### 5.4. Never add arbitrary scopes, subjects, or audiences during exchange

A token request using the `authorization_code` grant is not a fresh authorization request. A client must not sneak in:

~~~text
scope=orders:admin
sub=another-user
aud=https://payments.example.com
~~~

expecting the AS to grant new permissions. The AS must derive subject, granted scopes, and allowed resources **from the approved grant**; any extension like resource indicators or audience selection (if supported at the token endpoint) must be bounded by the grant/policy and must never escalate privileges.

## 6. PKCE verification at the token endpoint

PKCE (RFC 7636) ensures that someone who only grabs the code from the front channel **cannot exchange it for tokens** without a valid verifier.

### 6.1. S256 verification flow

The client generates the verifier from a cryptographic random source and computes the challenge:

~~~text
challenge = BASE64URL_NO_PADDING(SHA256(ASCII(verifier)))
~~~

The Authorization Server stores the challenge bound to the code. When a token request arrives:

1. The AS looks up the code and verified metadata.
2. The AS reads the **PKCE method from the authorization request record**, never trusting a new method claimed by the token request.
3. The AS validates verifier syntax and length per profile.
4. The AS computes the challenge from the verifier.
5. The AS compares the computed challenge against the **stored challenge** using a comparison API suitable for secret data.
6. If the verifier is wrong or missing, **issue no tokens**.

~~~mermaid
flowchart TD
    A[Token request: code + verifier] --> B[Look up code record]
    B --> C{Code valid and belongs to client?}
    C -- No --> X[Reject invalid_grant]
    C -- Yes --> D[Load stored code_challenge and method]
    D --> E[Compute S256 challenge from verifier]
    E --> F{Challenge matches?}
    F -- No --> X
    F -- Yes --> G[Verify grant, resource, and single-use]
    G --> H[Issue tokens with exact permissions]
~~~

### 6.2. Java example illustrating the verification check

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.regex.Pattern;

public final class PkceVerifier {
    private static final Pattern ALLOWED =
        Pattern.compile("^[A-Za-z0-9._~-]{43,128}$");

    public static boolean matchesS256(
            String codeVerifier,
            String storedCodeChallenge) throws Exception {

        if (codeVerifier == null
                || !ALLOWED.matcher(codeVerifier).matches()) {
            return false;
        }

        byte[] digest = MessageDigest.getInstance("SHA-256").digest(
            codeVerifier.getBytes(StandardCharsets.US_ASCII));

        String calculated = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);

        if (storedCodeChallenge == null) {
            return false;
        }
        return MessageDigest.isEqual(
            calculated.getBytes(StandardCharsets.US_ASCII),
            storedCodeChallenge.getBytes(StandardCharsets.US_ASCII));
    }
}
~~~

This **illustrates only the PKCE comparison**, not a production token endpoint: it omits client auth, code lookup, issuer, redirect URI, single-use transaction handling, error semantics, and S256 enforcement policy. **Never use this snippet in place of an Authorization Server framework**. The AS must persist the method/challenge from the authorization request and prevent PKCE downgrades.

### 6.3. Why never fall back when the verifier fails?

Example of a dangerous design:

~~~java
// WRONG: code was issued with a PKCE challenge.
if (codeVerifier == null || !pkceMatches) {
    return issueTokenFromCodeWithoutPkce(code);
}
~~~

A fallback branch renders all PKCE protection meaningless. If the code requires PKCE, **a missing or wrong verifier must be rejected**. If a client is registered for a flow requiring PKCE, the AS must also reject authorization requests missing a challenge rather than issuing an unbound code.

PKCE **does not replace**:

- Client authentication for confidential clients.
- Redirect URI, issuer, and state/request binding checks.
- Scope/audience issuance rules and resource permissions.
- Protecting access tokens/refresh tokens after issuance.
- Preventing XSS/malware capable of reading both the code and verifier.

## 7. Client authentication at the token endpoint

The token endpoint must distinguish **identifying a public client** from **authenticating a confidential client**. PKCE proves the requester knows the verifier from the authorization request; client authentication proves the confidential client holds its registered credentials.

### 7.1. Common methods

| Method | Evidence presented | Suitable for | Notes |
|---|---|---|---|
| `client_secret_basic` | Client ID and secret in HTTP Basic Authorization header. | Confidential clients with shared secrets. | Widespread in OAuth 2.0; requires TLS, proper Basic encoding, and no header logging. |
| `client_secret_post` (if supported) | `client_id` and `client_secret` in token request form body. | Only when permitted by AS/provider, e.g. legacy compatibility. | Secret easily lands in body logs; OAuth recommends against it when better options exist. |
| `private_key_jwt` | JWT assertion signed by the client's **private key**. | Confidential clients with key pairs/JWKS. | AS verifies via registered public key; supports key rotation and anti-replay. |
| `tls_client_auth` | Client certificate authenticated via mutual TLS. | Confidential services with PKI/mTLS. | AS binds cert to client registration; secure TLS termination/proxies. |
| `self_signed_tls_client_auth` | Self-signed client cert matched to registered public key/cert per profile. | Confidential clients managing own certificates. | Never trust arbitrary self-signed certs; requires explicit trust/binding. |
| `none` | **No client authentication**. | Public clients registered as `none`. | AS still checks `client_id`/code binding/PKCE; never treats client ID as a secret. |

**Standards scope note:** `client_secret_basic` and `client_secret_post` are in OAuth 2.0; JWT client assertion methods relate to RFC 7523/OIDC, while mTLS is in RFC 8705. Support for specific methods depends on AS metadata/configuration. Additional extension mechanisms may exist beyond this table.

### 7.2. Client assertions and replay

With `private_key_jwt`, the assertion is signed by the client's private key. The AS must verify signature, client identifier, audience pointing to the token endpoint, expiration, and `jti`/replay per profile. An unexpired yet already-used assertion can indicate replay if the system enforces single-use assertions; design corresponding anti-replay protections.

Never put a client's private key in the frontend, repositories, debug logs, or share it across tenants when policy forbids it. Manage key rotation, secret storage, and client registration as part of the trust boundary.

### 7.3. What is `client_id` for in a public client?

The Client ID tells the AS **which client the code was issued to**, enabling registration and grant lookups. Anyone can know a public app's ID; supplying only the ID does not make a token request strongly authenticated.

The AS must still verify that the code **belongs to that exact client ID**, even though the public client has no secret. A code issued to App A cannot be exchanged by App B simply by sending B's `client_id`.

## 8. Single-use codes: preventing races and replay across instances

Once PKCE/client/redirect pass, the code may still be exchanged **only once**. If two concurrent HTTP requests submit the same code, the AS must never issue two independent sets of tokens.

### 8.1. Typical race condition

~~~text
Node A: SELECT code => ACTIVE
Node B: SELECT code => ACTIVE
Node A: issue token A1, mark USED
Node B: issue token A2, mark USED
=> Two issuances from one code: VIOLATES SINGLE-USE.
~~~

Checking `status=ACTIVE` at the start of the request and updating status after signing tokens is insufficient. You need **transactions/row locks, compare-and-swap, or an equivalently consistent storage primitive**.

### 8.2. Conditional updates and transactions

Conceptual SQL example:

~~~sql
UPDATE authorization_codes
SET consumed_at = CURRENT_TIMESTAMP,
    status = 'USED'
WHERE code_hash = :verified_code_hash
  AND client_id = :verified_client_id
  AND status = 'ACTIVE'
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
~~~

The update succeeds only if the code is still ACTIVE, unexpired, and belongs to the right client. **One transaction** must verify the affected row count; any competing request must reject. Even so, a single UPDATE alone is not enough for **consistency of the grant and issued credentials**: the AS must coordinate marking the code, writing authorization/token state, and returning the outcome in a fail-closed flow.

With multiple AS nodes and lagging database replicas, node-local caches cannot enforce cluster-wide single-use. You need shared state with appropriate consistency guarantees, ensuring at most one successful consumption.

### 8.3. Retrying after a timeout

Scenario:

~~~text
T0: Client sends code + verifier.
T1: AS validates and commits code=USED, issues tokens.
T2: Network timeout; client does not receive token response.
T3: Client retries old code.
T4: AS rejects because code is already USED.
~~~

This is an essential **fail-closed behavior**. Clients should not infinitely retry the same authorization code or assume "on timeout the code is still valid." Usually, **start a new authorization flow** or use a dedicated, securely designed recovery flow rather than reopening reuse of the same code.

When the AS detects code replay, it cannot always tell which request came from the legitimate party. RFC 6749 requires rejecting reuse and notes revoking tokens previously issued from that code **when possible**. Design code→grant/token lineage to respond to incidents based on risk.

## 9. Token issuance: granting the right subject, scope, and audience

Code exchange is not purely a cryptographic check. Before issuing tokens, the AS must determine **which permissions were granted in the authorization grant** and whether those permissions remain permitted under current policy.

Suppose the original authorization request asked for:

~~~text
client_id = shop-web
scope = orders:read orders:delete
resource = https://orders.example.com
~~~

If policy/consent allowed only `orders:read`, the AS may have denied the request or approved a narrower subset per protocol/contract. **The token endpoint must never re-grant `orders:delete` merely because the client holds a valid code.**

### 9.1. Four elements that must stay bound

| Element | Trusted data source | Issuance rule |
|---|---|---|
| **Subject** (`sub`) | User/session/authorization authenticated by AS in the authorization grant | Never let the client declare a different subject |
| **Client** (`client_id`) | Client registration and code-to-client binding | Tokens must bind to the client that was issued the code |
| **Scope** | Permissions granted by AS after consent/policy | Never exceed granted scopes; enforce least privilege |
| **Resource/audience** (`aud`) | AS policy, client eligibility, granted resources | Never turn an Orders API code into a Payments API token |

Additionally, the AS must establish **issuer, token type/profile, lifetime, grant/session state, tenant, and token binding conditions**. A properly signed JWT with wrong claims is an AS-backed credential carrying unauthorized permissions.

### 9.2. Audience and resource indicators

In multi-API architectures, clients can ask for tokens targeting a specific resource via **RFC 8707 Resource Indicators** when supported by the AS. Being permitted to call the token endpoint **does not mean** the client can obtain tokens for every resource it names.

~~~text
Authorization grant for:
  resource = https://orders.example.com
  scope = orders:read

Token endpoint receives code bound to that grant.

Issued access token:
  aud = https://orders.example.com
  scope = orders:read

=> Must never silently flip to aud=https://payments.example.com.
~~~

A multi-audience token may fit certain designs, yet cross-API reuse risks must be actively evaluated; **never create multi-audience tokens by default just for convenience**.

### 9.3. Context and tenant

If the AS serves multiple tenants, the grant must establish which tenant or delegated scope the principal belongs to. Clients must not send `tenant_id=another-tenant` at the token endpoint and receive another tenant's permissions.

The resource server must still check **principal + action + resource + context**. A token with `orders:read` does not let Alice read Bob's orders merely because both belong to the same API.

## 10. Token response: access token, ID token, and refresh token

Upon success, the token endpoint returns a **JSON response** over HTTPS. Example OAuth bearer response:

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

**Not every Authorization Code flow receives a refresh token.** The AS decides based on client type, policy, grant, and security conditions. In a valid OIDC Authorization Code flow, the token response also includes an **ID token** per OIDC specification.

### 10.1. Distinguishing fields in the response

| Field | Meaning |
|---|---|
| `access_token` | Credential used to call a resource server with matching audience |
| `token_type` | How the access token is used, e.g., Bearer; for DPoP-bound tokens may be DPoP per profile |
| `expires_in` | Relative lifetime **in seconds** |
| `scope` | Actually granted scopes when this field is present in the response |
| `refresh_token` | Optional credential used at AS/token endpoint to obtain new access tokens |
| `id_token` | In OIDC, for the client to verify login info; never replaces an API access token |

If the client requested `orders:read orders:delete` yet the AS granted only `orders:read`, the client must **evaluate the response and authorized client state using the actual granted permissions**. The client must never mark the user as having delete permission based on the original request parameters.

`expires_in` is a relative number of seconds. In a JWT, `exp` is an absolute timestamp as a NumericDate (UTC seconds). Never confuse seconds and milliseconds when handling TTLs.

### 10.2. JWT access tokens and opaque access tokens

**Illustrative JWT access token** payload, not a complete signed JWT:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": ["https://orders.example.com"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893492000,
  "exp": 1893492900,
  "jti": "at-demo-8c91"
}
~~~

The resource server must verify **signature, algorithm/keys, issuer, audience, timestamps, token type, scope, and object-specific permissions** before granting access. If the AS issues an **opaque access token**, the RS uses introspection or an agreed validation mechanism, never assuming it can decode it as a JWT.

**The access token format does not alter code-validation requirements at the token endpoint.** JWT vs. opaque is a post-issuance access-token representation/verification choice, while code exchange maintains independent preconditions.

### 10.3. OIDC ID token and nonce

When the client uses **OpenID Connect** (typically with `openid` in scope), the Authorization Code token endpoint may return:

~~~json
{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "id_token": "<SIGNED_ID_TOKEN>"
}
~~~

The ID token is for the **client to verify authentication results**. The client must verify signature (or equivalent mechanism), issuer, audience matching client, timestamps, authorized party if applicable, and **`nonce` when `nonce` was sent/required per profile**. Never send the ID token as a Bearer credential to the Orders API.

**Nonce, state, and PKCE differ:** nonce binds authentication results/ID tokens; state (or equivalent) binds authorization responses to requests; PKCE binds authorization codes to verifiers.

### 10.4. How are refresh tokens protected?

Refresh tokens must never enter URLs, browser history, analytics, or logs. When an AS issues a refresh token to a public client, RFC 9700 requires replay protection via **refresh token rotation or sender-constrained refresh tokens** per profile. Combine refresh token rotation, protected storage, TTL/idle/absolute lifetimes, client binding, and revocation.

~~~text
R1 ACTIVE --successful refresh--> R1 USED, R2 ACTIVE
R1 USED   --reused-------------> suspected replay, handle family/grant
~~~

Revoking a refresh token **does not automatically invalidate offline-validated JWT access tokens** previously issued unless the RS performs additional state checks.

### 10.5. Protecting the token response

- Use HTTPS/TLS and connect to the token endpoint of the right issuer.
- For responses containing tokens/secrets, include `Cache-Control: no-store` and `Pragma: no-cache` per OAuth 2.0.
- Never place tokens in response `Location`, query strings, fragments, or JavaScript console.
- Never log raw JSON responses at gateways, HTTP SDKs, APM, proxies, or crash reporters.
- Restrict token access by client type; consider a BFF to avoid exposing access/refresh tokens to browser JavaScript.
- Send access tokens only to resource servers with matching audience via the `Authorization` header or profile-specified transport.

## 11. Token endpoint errors and their meaning

When validation fails, the AS returns an **OAuth error**, never issuing partial tokens. Common errors:

| Error | Typical situation |
|---|---|
| `invalid_request` | Missing/invalid required parameter, malformed syntax, or invalid duplicate parameters |
| `invalid_client` | Confidential client authentication failed, invalid method/credentials |
| `invalid_grant` | Code wrong, expired, already used, wrong client, redirect mismatch, or wrong PKCE verifier |
| `unauthorized_client` | Client not permitted to use the Authorization Code grant |
| `unsupported_grant_type` | AS does not support the requested grant type |
| `invalid_scope` | Unknown, invalid, or disallowed scope in the request context |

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

**Distinguishing `invalid_client` from `invalid_grant`:**

- `invalid_client`: the client failed to authenticate at the token endpoint.
- `invalid_grant`: the grant/code cannot be exchanged for tokens, even if the client authenticated properly.

Per RFC 6749, `invalid_client` has specific status/header rules, such as **HTTP 401** with `WWW-Authenticate` when the client used an Authorization header. Never return secrets, code verifiers, subjects, or full internal failure details in `error_description` to prevent credential probing.

### 11.1. Safe error handling on the client

- `invalid_grant`: never infinitely retry the same code; investigate wrong state, PKCE, redirect, or used code and start a new authorization flow when needed.
- `invalid_client`: verify client registration/secret/keys on the backend; never try a weaker client authentication method as a fallback.
- `invalid_request`: check form encoding, required fields, and code/verifier transmission.
- `invalid_scope`: check granted permissions; never expand permissions or tamper with JWT claims.
- HTTP 5xx / network timeout: controlled retries at the **flow** level; never assume a code remains reusable after the AS may have processed it successfully.

Never write authorization codes, raw tokens, `code_verifier`, or client secrets into error logs for debugging.

### 11.2. Token endpoint errors differ from resource server errors

| Step | Error example | Consequence |
|---|---|---|
| **Token endpoint** | `invalid_grant` | No access token issued from code |
| **Orders API** | `invalid_token`, HTTP 401 | Access token has invalid signature/audience/expiry or missing credential |
| **Orders API** | `insufficient_scope`, HTTP 403 | Token is valid yet lacks required action scope |
| **Orders API** | 403 or 404 per policy | Subject lacks permission on the specific resource |

Never resolve a 401 at the Orders API by disabling audience validation; ensure the token was issued for the right API and uses the right credential type.

## 12. Java design example for the token endpoint

**This is pseudocode illustrating responsibilities, not a production OAuth implementation.** Classes like `VerifiedClient`, `AuthorizationCodeStore`, `CodeGrant`, `TokenPolicy`, and `TokenService` are application-defined concepts. In real deployments, prefer a maintained Authorization Server framework instead of writing token issuance and crypto yourself.

### 12.1. Bad example: signing a token merely because a code exists

~~~java
// WRONG: skips client, PKCE, redirect, and single-use checks.
TokenResponse exchange(TokenRequest req) {
    CodeGrant grant = codeStore.find(req.code());
    if (grant == null) {
        throw new InvalidGrantException();
    }
    return tokenService.issueForSubject(
        grant.subject(),
        req.requestedScope(),
        req.requestedAudience());
}
~~~

This system can issue client-declared scopes/audiences, let another party redeem an intercepted code, or mint two tokens from one code. A valid JWT signature **cannot rescue a bad issuance decision**.

### 12.2. Breaking the exchange into verification steps

~~~java
// Pseudocode: do not hand-roll OAuth protocol/cryptography from scratch.
TokenResponse exchangeCode(
        HttpRequest request,
        Instant now) {

    // 1. Identify and authenticate confidential client if applicable.
    VerifiedClient client = clientAuthenticator.verify(request);
    require(client.allowedGrants().contains("authorization_code"));

    // 2. Look up code, then lock grant/code inside transaction.
    CodeLookup lookup = codeStore.secureLookup(request.code());
    require(lookup != null);

    ConsumedGrant consumed = transaction.run(() -> {
        CodeGrant grant = codeStore.lockAndRead(lookup.id());

        require(grant.status() == ACTIVE);
        require(now.isBefore(grant.expiresAt()));
        require(grant.clientId().equals(client.id()));

        redirectValidator.verifyOriginalBinding(
            grant.redirectUri(), request.redirectUri());
        pkceVerifier.verify(
            grant.codeChallenge(),
            grant.codeChallengeMethod(),
            request.codeVerifier());

        ApprovedPermissions allowed = tokenPolicy.evaluate(
            client,
            grant.subject(),
            grant.grantedScopes(),
            grant.allowedResources());

        // Consume-once and grant state must commit consistently.
        codeStore.markConsumed(grant.id(), now);
        return new ConsumedGrant(grant, allowed);
    });

    // Fail-closed: if token issuance fails, code remains consumed;
    // client must initiate a new flow, never reuse the same code.
    return tokenService.issueWithinApprovedGrant(consumed);
}
~~~

This example clarifies the sequence **client → code → redirect/PKCE → scope/audience → consume-once → issue**. However, when translating to a real architecture, keep in mind:

- `require(...)` represents checks producing proper OAuth errors, not throwing arbitrary HTTP 500s.
- Code consumption must be **atomic across the entire cluster**; row locks do not help if nodes read from stale replicas.
- **Saving grant/token state, signing tokens, committing, and returning HTTP responses** must follow a transactional/fail-closed design consistent with your framework: two requests must never both receive tokens from one code.
- If a code is replayed, the AS must reject and audit; if revoking already-issued tokens, the revocation state change must **commit** even though the response returns an error.
- Never reissue tokens from an already-USED code simply because a client reports a timeout.
- Issuer, client method, client registration, resource indicators, policy, and error responses must be enforced by the framework per deployment profile.

### 12.3. Single-use conditional update in SQL

~~~sql
-- Illustrative; PKCE/client/redirect checks occur per policy.
UPDATE authorization_codes
SET status = 'USED',
    consumed_at = CURRENT_TIMESTAMP
WHERE code_hash = :verified_code_hash
  AND client_id = :verified_client_id
  AND status = 'ACTIVE'
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
~~~

The application must verify affected rows equal 1; if 0, reject with `invalid_grant`. One SQL statement cannot capture all of token issuance/rollback/revocation, yet **the conditional state transition** illustrates single-use enforcement.

### 12.4. Reuse handling path must not roll back accidentally

Suppose the AS issued tokens from code C1. Another request resubmits C1, and the AS wants to revoke tokens issued under C1:

~~~text
BEGIN TRANSACTION
  lock code C1
  detect C1 == USED
  revoke related grants/tokens if policy requires and possible
  insert redacted audit event
COMMIT
respond invalid_grant
~~~

**Do not throw an exception that rolls back revocation/audit writes** inside a default transaction and then claim revocation happened. Use transaction boundaries or result types that commit security state **before returning the error**. Never log raw codes or issued access/refresh tokens.

## 13. Spring Security: client and authorization server are separate roles

In Java, separate the functional frameworks:

| Spring component | Responsibility |
|---|---|
| **Spring Security OAuth2 Client/OIDC Login** | Builds authorization requests, saves requests, handles callbacks, exchanges codes, manages authorized clients |
| **Spring Authorization Server** | Provides authorization/token endpoints, client registration, client authentication, and token issuance |
| **Spring Security OAuth2 Resource Server** | Validates JWT/opaque access tokens when APIs are called |

A backend using OAuth2 Login **does not automatically become an Authorization Server**. And a resource server that can decode JWTs **should not accept authorization codes and mint refresh tokens itself** without an issuer role.

### 13.1. Configuring the OAuth2 client

Illustrative `application.yml` configuration for a confidential web client:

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
              - orders:read
        provider:
          company:
            issuer-uri: https://login.example.com
~~~

This is an **illustrative configuration**, containing no real secrets. Real systems need client registration at the AS, properly registered redirect URIs, secrets from a protected vault, appropriate dependencies, and OIDC/AS metadata. `issuer-uri` identifies the issuer; **it does not force the AS to grant the Orders API audience**—explicit resource/audience policies are required.

### 13.2. OAuth2 Login using Authorization Code

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ShopWebSecurity {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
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

This snippet omits full session/CSRF, login failure handling, cookie policy, authorized client storage, logout, and production security details. Verify that **PKCE S256 is configured and enforced** for the client type in your **exact Spring Security version**; never assume the framework enables PKCE for every confidential client automatically.

### 13.3. Never implement `/token` as a custom plain controller

An incorrect approach:

~~~java
// WRONG: not a compliant OAuth token endpoint.
@PostMapping("/token")
public String token(@RequestParam String code) {
    return jwtSigner.sign(code);
}
~~~

The code must be verified by the AS for grant, client, redirect URI, PKCE, single-use, and actual permissions. Signing the code string into a JWT is no substitute. With Spring Authorization Server, let the framework manage the token endpoint and required validations, adding validators/policies matching your system's needs.

### 13.4. Resource server validates tokens after exchange

The Orders API has its own separate configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

This configures only the issuer. The resource server must also add an **expected audience validator**, check token type/profile, expiry, scope mapping, and authorization by order ID/tenant/owner. If the AS issues opaque tokens, configure introspection. **Never use `oauth2Login`'s ID token to call the Orders API.**

### 13.5. Calling the API with an access token, never passing the code

The backend can use Spring `RestClient` with a fixed base URL after receiving an access token with the right audience:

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

`accessToken` is supplied by the OAuth2 authorized client/token lifecycle, never taken from an unverified callback URL. Enforce TLS, timeouts, redirect allowlists, refresh policies, and log redaction. Never send authorization codes or refresh tokens to the Orders API.

## 14. Threat model focused on code exchange

A token endpoint can return a validly signed JWT and still be insecure if **client selection, grant checks, or permission decisions** are flawed. Consider the following threats together.

| Attack / flaw | What the attacker tries to achieve | Defensive requirement |
|---|---|---|
| **Intercept authorization code** | Steal code from callback and exchange for tokens | PKCE S256, client/code binding, secure redirects |
| **Code injection** | Plant code from attacker's session into victim's callback | State/request binding, PKCE, issuer verification |
| **Code replay** | Reuse an already-exchanged code | Atomic single-use, reject `invalid_grant`, track grant |
| **Code redemption race** | Exchange same code concurrently at two AS nodes | Consistent transactions/compare-and-swap |
| **PKCE downgrade/stripping** | Omit challenge or verifier so AS skips check | Block downgrades at authorization and token endpoints |
| **Redirect URI substitution** | Exchange code with a different redirect URI | Code-bound redirect URI, strict registration |
| **Client impersonation** | Use another client's code or leaked secret | Client binding/authentication and secret rotation |
| **Authorization Server mix-up** | Client sends code to a different AS | Issuer/request binding, trusted metadata/token endpoints |
| **Scope/audience escalation** | Request token with privileges exceeding grant | AS enforces granted scope/resource policies |
| **Token substitution** | Use ID token as access token or wrong audience | Token typing/claims validation at RS |
| **Credential leakage** | Read code/verifier/secret/token from logs/URLs | TLS, redaction, protected browser/BFF storage |
| **Retry ambiguity** | Client re-exchanges code after network timeout | Fail-closed, single-use code, controlled flow restart |
| **DoS / brute force** | Guess codes, probe credentials, or exhaust AS resources | Entropy, TTL, rate limits, resource controls, monitoring |
| **Downstream confused deputy** | Broadly privileged service serves unauthorized user request | Delegation context and resource/action authorization |

### 14.1. Code stolen before exchange

Attacker holds the code but not the verifier:

~~~text
Attacker knows:
    code = C1

AS stores:
    code_challenge = S256(V1)

Attacker lacks:
    code_verifier = V1

POST /token with C1 and wrong verifier
    => DENY, issue no access token.
~~~

If the attacker acquires both **code and verifier**, PKCE alone cannot fully protect you. Protect client sessions, scripts, redirect URIs, storage, and anything authorized to read pending authorization state.

### 14.2. Attacker exchanges the code first and replay detection triggers

If an AS lacks PKCE or client secrets leak, an attacker may exchange the code ahead of the legitimate client. When the legitimate client tries to exchange the code, the AS sees USED and rejects it. **One cannot assume the first request was the legitimate client merely because it arrived first.** Link codes to issued tokens/grants, evaluate revocation, and investigate.

### 14.3. Logs and telemetry are part of the trust boundary

Never log raw:

~~~text
GET /callback?code=<AUTHORIZATION_CODE>&state=<STATE>
POST body: code_verifier=<SECRET>
Authorization: Basic <CLIENT_CREDENTIALS>
HTTP 200 token response: access_token=<SECRET>, refresh_token=<SECRET>
~~~

Controlled metadata that can be logged:

~~~text
traceId
issuerId
clientId
grantType=authorization_code
authRequestId (contains no secrets)
result=SUCCESS | FAILURE
failureCategory=CODE_EXPIRED | PKCE_MISMATCH | REPLAY | ...
latencyBucket
tokenType
scopeNames/audienceIds if policy allows
~~~

Even `clientId`, `subjectId`, IP addresses, and scopes may be personal or sensitive data; manage retention and access controls. Never rely on logs containing real tokens to debug a PKCE error.

## 15. Token endpoint test matrix

### 15.1. Protecting client, code, and PKCE

| Scenario | Expected outcome |
|---|---|
| Valid unexpired code, matching client, redirect URI, PKCE S256 | Issues tokens within grant bounds |
| Nonexistent code | `invalid_grant`; reveal nothing extra about user |
| Expired code | Reject |
| Already-used code | Reject and handle replay per policy |
| Two concurrent requests using same code | **At most one** exchange succeeds |
| Client A's code submitted by Client B | Reject |
| Unauthenticated confidential client | `invalid_client` or contract error |
| Confidential client uses auth method differing from registration | Reject |
| Public client sends `client_id` pretending it has a secret | Never treat `client_id` as secret proof |
| Code has PKCE challenge, token request omits verifier | Reject; no downgrade |
| Wrong code verifier | Reject |
| Code verifier wrong length/character set | Reject |
| Authorization request used S256, token request tries changing method | AS uses stored method; reject mismatch |
| Redirect URI in token request differs from original URI | Reject |
| Request missing/wrong `grant_type` | Do not exchange code for tokens |
| Request has duplicate or malformed parameters | Reject per OAuth error contract |

### 15.2. Issuance policy and token response

| Scenario | Expected outcome |
|---|---|
| Client requests scope broader than AS granted | Token reflects only allowed permissions or AS rejects |
| Client tries declaring `sub=admin` at token endpoint | Grant subject unchanged |
| Code for Orders API requests Payments API audience | Do not expand resource permissions |
| Grant from Tenant A used to request Tenant B | Reject per policy |
| Successful token response | TLS, JSON, and proper anti-cache headers |
| Access token JWT has wrong `iss`, `aud`, `scope`, `exp` | Tests catch issuance flaw |
| OIDC code flow yet ID token has wrong issuer/audience/nonce | Client rejects ID token |
| Resource server receives ID token instead of access token | Reject |
| Opaque token inactive on introspection | Resource server rejects |
| Access token has sufficient scope yet user lacks rights on order ID | Resource server rejects |
| Refresh token issued to public client | Rotation or sender constraint per security BCP |

### 15.3. Races, retries, and infrastructure

- Fire 10–100 concurrent token requests with the same code across multiple AS instances; **only one transaction consumes the code successfully**.
- When the AS commits `code=USED` and the response drops, the client cannot arbitrarily re-exchange the code.
- When a code is reused, audit/revocation (if policy requires) is **committed**, not rolled back by the exception returned to the caller.
- Oversized requests and malformed forms are rejected with bounded resource usage.
- Rate limits curb brute force/DoS without breaking legitimate users behind NAT or across browser tabs.
- Token endpoint enforces HTTPS; no codes, verifiers, client secrets, or tokens in queries.
- CDN/API gateway/APM/error loggers and client HTTP loggers never record credentials.
- Clock skew and TTLs are tested; expired codes cannot be redeemed merely because one node's clock is off.
- Callback and token endpoint maintain proper issuer binding when clients support multiple ASs.
- AS key rotation never causes the RS to accept keys from arbitrary issuers; new JWTs validate against trusted keys.

### 15.4. Separating token endpoint tests from resource server tests

A token endpoint returning HTTP 200 **does not prove** the Orders API allows reading `order-721`. Two test suites are needed:

1. **Issuance tests:** code/grant/client/PKCE/redirect are checked properly and tokens are issued with valid permissions.
2. **Resource authorization tests:** RS verifies tokens and policies, rejecting unauthorized tenants/owners/actions.

Lacking the second suite leaves BOLA/IDOR risks. Lacking the first risks the issuer granting broad tokens to the wrong client.

## 16. Self-check scenarios

### A. Code and verifier from different requests

Shop Web receives code `C1` from Tab A, yet picks Tab B's `code_verifier` when calling the token endpoint.

**Outcome?** The AS must reject because C1's PKCE challenge does not match Tab B's verifier. Clients must keep pending authorization state per request/tab rather than in a single overwritable global variable.

### B. Valid client secret, wrong PKCE

A confidential client authenticates successfully with its secret, yet sends the wrong verifier for a PKCE-bound code.

**Outcome?** Issue no tokens. Client authentication and PKCE are independent conditions; a valid secret does not bypass PKCE.

### C. Token request omits redirect URI

The authorization request included `redirect_uri=https://shop.example.com/callback`. The client exchanges the code without sending `redirect_uri`.

**Outcome?** Per RFC 6749, when the URI was included in the authorization request, the token request must contain that exact value. The AS must reject if missing or mismatched.

### D. Two requests with the same code

Two backend instances concurrently send token requests using the same unexpired code.

**Outcome?** At most one request may consume the code. The AS requires atomic single-use; checking ACTIVE before signing is insufficient.

### E. Browser callback supplies the token endpoint

The callback includes query `token_endpoint=https://other.example.net/token` and the client uses that URL immediately to send the code.

**Outcome?** Unsafe. The token endpoint must come from trusted issuer/client registration; never let the browser dictate where to send codes, verifiers, or client secrets.

### F. Code exchanged successfully, yet insufficient permissions for order

Alice receives a valid access token with `orders:read` scope, yet requests Bob's order.

**Outcome?** The API must reject unless sharing/delegation rights exist. A successful code exchange only proves the grant was issued properly; scope does not replace ownership/resource authorization.

### G. OIDC ID token used as a Bearer access token

Shop Web receives an `id_token` whose audience is `shop-web`, then sends it to the Orders API.

**Outcome?** The API must reject due to wrong purpose/profile/audience. An OIDC ID token is for the client verifying login; the API needs an access token intended for itself.

### H. Network timeout after tokens are issued

The AS commits code USED and returns tokens, yet the response drops. The client retries the same code and receives `invalid_grant`.

**Outcome?** This can be a safe consequence of single-use. The client must not retry infinitely; start a new authorization flow or use a purpose-built recovery mechanism without arbitrarily permitting code reuse.

### I. Access token issued with excessive scope

Alice approved only `orders:read`, yet the token endpoint returns an access token with `orders:admin`.

**Outcome?** This is a severe AS policy flaw; stop faulty issuance, assess issued tokens, and evaluate revocation. A valid JWT signature cannot fix a broken authorization decision.

### J. Multi-node AS with separate local caches

Node A writes code USED into A's cache, while Node B does not see the update and still issues tokens.

**Outcome?** Single-use state lacks cluster-wide consistency. Use a shared store or synchronization guaranteeing two requests never both exchange the same code.

## 17. Key takeaways and pre-production checklist

A **secure code exchange** preserves this chain of conditions:

~~~text
Valid authorization callback
    |
    v
Matching state / issuer / pending request
    |
    v
POST /token over HTTPS to trusted issuer
    |
    v
Valid client identity / authentication and allowed grant
    |
    v
Code exists, matches client & redirect URI, unexpired
    |
    v
PKCE verifier matches challenge from authorization request
    |
    v
Code atomically consumed once
    |
    v
Access token carries only approved subject/scope/audience
    |
    v
Client protects tokens and RS verifies token + resource authorization
~~~

Before going live, verify:

1. **Right issuer?** Token endpoint sourced from trusted metadata, never from an arbitrary callback?
2. **Right client?** Public vs. confidential, grant type, client authentication method?
3. **Right code?** Unexpired, issued by right AS, belongs to client, unused?
4. **Right redirect URI?** Bound to original authorization request?
5. **Right PKCE?** S256, verifier from same request, no downgrades?
6. **Right grant?** No escalation of subject, scope, audience, or tenant?
7. **Single-use enforced?** Multi-node atomicity, replay handling, and auditing?
8. **Proper token response?** TLS, JSON, `no-store`, token type, TTL, ID/refresh if issued?
9. **Proper at RS?** Issuer, audience, scope, timestamps, ownership, and resource/action?
10. **Sound operations?** Log redaction, rate limiting, key rotation, retries, and incident response?

**Conclusion:** code exchange is the **boundary converting a short-lived authorization code into usable credentials**. The token endpoint must verify **client, code, redirect URI, PKCE, grant, and single-use** before issuing access tokens. The client must protect request–response bindings and token storage; the resource server must still verify **issuer, audience, scope, timestamps, and per-resource permissions**. Skipping any link can turn a properly signed JWT into improperly granted access.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, §4.1.3–4.1.4](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.3): authorization code exchange at token endpoint and token responses.
- [RFC 6749 — Token Endpoint Error Response, §5.2](https://www.rfc-editor.org/rfc/rfc6749#section-5.2): error codes and OAuth response rules.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): verifier, challenge, S256, and code interception.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, code injection, redirects, refresh replay, and modern OAuth security.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): preventing authorization server mix-up.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): redirects, external browser, and PKCE for native clients.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovering trusted endpoints/issuers.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): tokens targeted at specific resources.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream tokens/delegation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer and resource server errors.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, issuer, audience, scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation requests.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC code flow, ID token, nonce, and token endpoint.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): authorized clients and token management.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): implementing authorization/token endpoints in Java.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): secure OAuth practices.
