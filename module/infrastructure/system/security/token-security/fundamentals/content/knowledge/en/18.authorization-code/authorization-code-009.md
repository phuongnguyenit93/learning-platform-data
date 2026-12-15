# Client authentication at token endpoint

A web application uses **Authorization Code + PKCE** to sign in users via OAuth 2.0/OpenID Connect (OIDC). After the user is redirected back to the application with a `code`, the application sends a request to the **token endpoint** to exchange the code for an access token. Here there are two **distinct** security questions:

1. **Can the Authorization Server verify which OAuth client is exchanging the code?** This is **client authentication at token endpoint**.
2. **Does the party sending the exchange request prove knowledge of the `code_verifier` bound to the original authorization request?** This is **PKCE verification**.

For a **confidential client** such as a backend/BFF capable of protecting a secret or private key, the Authorization Server (AS) typically **must authenticate the OAuth client** at the token endpoint using a registered method such as `client_secret_basic`, `private_key_jwt`, or mutual TLS. For a **public client** such as a browser-based app or mobile app, the client cannot keep a long-lived shared client secret confidential from the device user; the AS must still **bind the authorization code to `client_id`, `redirect_uri` when applicable, and PKCE**, yet must never treat merely sending `client_id` as proof of client authentication.

If an AS issues an access token solely because a caller knows an authorization code without **properly checking the client, PKCE, and code bindings**, an attacker can attempt to exchange an intercepted/stolen code or misuse another client. If client authentication succeeds yet the AS **fails to check `aud`, `scope`, and grant**, tokens can still be issued with wrong permissions. These defensive layers **complement one another**, never replacing each other.

This lesson belongs to the **Authorization Code** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, focusing specifically on **Client authentication at token endpoint**. It connects to OAuth 2.0/OIDC trust models, JWT and opaque tokens, access/refresh tokens, claim verification, scope, audience, storage, revocation, and preventing theft or replay.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what client authentication at the token endpoint is, when it occurs in the Authorization Code flow, and how it differs from **resource owner** authentication.
2. Distinguish **confidential clients** from **public clients**, and explain why client secrets must never be embedded in SPAs/mobile apps as trusted secrets.
3. Distinguish **client authentication**, **client identification**, **PKCE**, **authorization code binding**, and **sender-constrained tokens**.
4. Compare `client_secret_basic`, `client_secret_post`, `client_secret_jwt`, `private_key_jwt`, `tls_client_auth`, and `none`.
5. Analyze HTTP token requests/responses, JWT client assertion structure, mTLS authentication, and OAuth error codes.
6. Describe the order in which the AS must check the client, authorization code, redirect URI, PKCE, grant, and permissions before issuing tokens.
7. Design secret/private-key protection, rotation, discovery/registration configuration, auditing, and defenses against token leaks/replay.
8. Configure or test Spring Authorization Server examples, catching code substitution, client impersonation, and authentication downgrades.

## 2. What is client authentication?

In OAuth 2.0, an **OAuth client** is an application requesting access to protected resources, typically on behalf of a user or under granted service permissions. When the client calls the token endpoint, the AS must identify which **registered client** is participating and, if the client can authenticate, verify that client's **authentication proof**.

### 2.1. Four roles in the flow

| Role | Responsibility | Is it authenticated at the token endpoint? |
|---|---|---|
| **Resource Owner (RO)** | Entity with authority to grant access to resources; in user flows, typically the end user. | Not directly as the OAuth client. The user authenticates via the Authorization Server/OP during the authorization flow. |
| **OAuth Client** | Application receiving the code, presenting code and PKCE verifier, and optionally presenting client credentials. | **Yes** for confidential clients; public clients can only be identified/bound via appropriate mechanisms. |
| **Authorization Server (AS)** | Issues authorization codes, authenticates clients/grants, and issues tokens. | It is the party **authenticating the client**, not a caller validating its own secret. |
| **Resource Server (RS)** | Receives access tokens and protects APIs by issuer, audience, scope, expiry, and object-level policy. | **No**, not the Authorization Code flow's token endpoint; it never receives client secrets or authorization codes. |

Three forms of authentication/authorization must stay separate:

- **User authentication:** AS/OP verifies the user via passkey, password, MFA, SSO, etc.
- **Client authentication:** AS verifies the confidential client is using the right registered secret/private key/certificate.
- **Resource authorization:** RS checks the access token and permissions for the specific request.

An authenticated client **does not mean** the client is granted `scope=payments:refund` or access to every tenant. Conversely, a user completing login/MFA **does not replace** client authentication for a confidential backend client.

### 2.2. `client_id` is only an identifier, not a secret

For instance, `client_id=shop-bff` helps the AS look up the client registration. Yet an attacker can also learn `shop-bff` from JavaScript, URLs, or public metadata. **Merely knowing the client ID does not prove the request sender is the `shop-bff` backend**.

For confidential clients, the AS must verify a **registered authentication method** before allowing code exchange. For public clients, the AS lacks such a trusted client secret; the AS must strictly verify code binding/PKCE and never inflate trust in `client_id`.

### 2.3. Token endpoint differs from authorization endpoint

~~~text
Authorization endpoint:
  /authorize
  -> User interacts with AS/OP.
  -> AS issues authorization code to client via redirect URI.

Token endpoint:
  /token or /oauth2/token, per AS configuration
  -> OAuth client directly sends code and code_verifier.
  -> Confidential client authenticates using registered method.
  -> AS checks code/client/redirect/PKCE, then issues tokens if permitted.

Resource Server:
  /api/orders/42
  -> Client sends access token (Bearer or sender-constrained).
  -> API checks token, scope, audience, and record permissions.
~~~

**Never send client secrets, private keys, or authorization codes to the Resource Server**. Those belong to interactions with the AS, not API authorization proofs.

## 3. Authorization Code flow: where client authentication fits

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as OAuth Client / BFF
    participant AS as Authorization Server / OP
    participant RS as Orders Resource Server
    U->>B: Select sign in
    B->>C: GET /login
    C->>C: Generate state, PKCE verifier + challenge
    C-->>B: Redirect to /authorize
    B->>AS: Authorization request (client_id, redirect_uri, state, challenge)
    AS->>U: Authenticate and prompt consent if needed
    U-->>AS: Complete interaction
    AS-->>B: Redirect to callback with code and state
    B->>C: GET /callback?code=...&state=...
    C->>C: Check state and callback bindings
    C->>AS: POST /token: code, redirect_uri, code_verifier + client authentication
    AS->>AS: Authenticate client per registration
    AS->>AS: Verify single-use code, client binding, redirect_uri, and PKCE
    AS-->>C: Access token and other tokens if policy permits
    C->>RS: Access token intended for orders-api
    RS->>RS: Verify iss, aud, scope, time, resource policy
    RS-->>C: Result
~~~

**Essential point to recognize:** client authentication happens on the **POST request to the token endpoint**, *after* the client receives the authorization code. PKCE proof is also verified at this step, yet **PKCE and client authentication are two distinct checks**.

### 3.1. Before the token request: how is the authorization code bound?

When issuing an authorization code, the AS must store or protect contextual metadata, such as:

~~~text
authorization_code_record:
  code_hash:          ...
  client_id:          shop-bff
  redirect_uri:       https://shop.example.com/login/oauth2/code/shop
  code_challenge:     BASE64URL(SHA256(original_code_verifier))
  challenge_method:   S256
  subject:            user-742
  approved_scope:     orders:read
  approved_resource:  orders-api
  issued_at:          ...
  expires_at:         ...
  status:             UNUSED
~~~

This is an **illustrative schema**, not a mandatory structure for every AS. The goal is that when the code is redeemed, the AS has enough state to verify **the right client, the right redirect URI when specified, valid PKCE, and single-use**.

Authorization codes should be **short-lived**, unpredictable, and single-use; if a different client than the original one exchanges the code or the code was already used, the AS must reject.

### 3.2. Example authorization request

~~~http
GET /oauth2/authorize?response_type=code&
  client_id=shop-bff&
  redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&
  scope=openid%20orders%3Aread&
  resource=https%3A%2F%2Fapi.example.com%2Forders&
  state=RANDOM_STATE_EXAMPLE&
  code_challenge=BASE64URL_SHA256_VERIFIER_EXAMPLE&
  code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

The request is wrapped across lines for readability. In production it must be **one properly encoded URL over HTTPS**. `state` must be generated, stored, and checked in context; `code_challenge` must actually derive from a sufficiently random `code_verifier` per RFC 7636. `resource` belongs to RFC 8707 and is used only when the AS supports it.

**Never** pass a client secret in the authorization URL; browser history, referrers, logs, extensions, and proxies can capture URLs. Client authentication takes place at the **token endpoint** using an appropriate mechanism.

## 4. Confidential clients and public clients

### 4.1. Classification by ability to protect credentials

| Client type | Examples | Ability to protect secrets | Token endpoint handling |
|---|---|---|---|
| **Confidential web backend/BFF** | `shop-bff` running on organization-controlled servers | Can keep secrets/private keys/certs outside direct access of users/browsers. | AS authenticates client using registered method while checking code/PKCE. |
| **Confidential service** | Server daemon/integration gateway | Can protect credentials via secret manager/HSM or mTLS. | AS authenticates at token endpoint for allowed grants; Authorization Code used only when user interaction applies. |
| **Public browser SPA** | JavaScript running in browser | Any long-lived secret embedded in JS can be read. | `token_endpoint_auth_method=none` or equivalent; AS checks `client_id`, code binding, PKCE, and policy. |
| **Public native/mobile app** | App distributed to user phones/desktops | Cannot protect an embedded shared client secret like a backend. | Identifies client, checks redirect URI/PKCE; may add key-possession/attestation per profile without turning embedded secrets into confidential secrets. |
| **Input-constrained device** | TV/IoT depending on grant | Capabilities vary by hardware | Use suitable grant/client type; do not blindly apply Authorization Code flow. |

**Confidential vs. public does not depend strictly on whether an app has a UI**, but on whether the AS can rely on the client's credential protection. A single product can pair a **confidential BFF client** on the server with a **public browser** holding only a session cookie.

### 4.2. Why never embed `client_secret` in an SPA/mobile app?

If a code bundle contains:

~~~javascript
// BAD EXAMPLE: never embed a shared client secret in a public app.
const clientId = "shop-mobile";
const clientSecret = "HARD_CODED_SECRET_EXAMPLE";
~~~

a user or attacker can read the source/binary, decompile, hook the runtime, or extract network requests. Obfuscation does not turn that value into a **secret known only to the backend and AS**.

If the AS treats that secret as confidential-client authentication, any copy of the app can impersonate the client. Register it properly as a **public client** and use Authorization Code + PKCE, safe redirect URIs, and appropriate refresh token policies. Additional key-possession or attestation mechanisms can be layered if designed and supported, evaluated independently.

### 4.3. Do confidential clients still need PKCE?

**Yes, both can and should be used.** Client authentication proves the backend is calling the token endpoint with valid credentials; PKCE proves the party exchanging the authorization code knows the verifier bound to the initiating request. They mitigate **different classes of attacks**.

For public clients, PKCE is a primary line of defense because no trusted shared secret exists. For confidential clients, client authentication **does not make PKCE pointless**: PKCE still mitigates code injection/interception in other scenarios.

## 5. Client authentication methods at the token endpoint

OAuth/OIDC defines or extends several `token_endpoint_auth_method` values. Clients must use the **method registered and supported by the AS**; never probe methods randomly until one works.

| Method | Proof | Suitable for | Notes |
|---|---|---|---|
| `client_secret_basic` | Client ID and secret in HTTP Basic Authorization header. | Confidential clients with shared secret. | Widely used in OAuth 2.0; needs TLS, proper Basic encoding, and avoiding header logs. |
| `client_secret_post` | `client_id` and `client_secret` in token request form body. | Only when permitted by AS/provider, e.g., legacy compatibility. | Secret easily leaks into body logs; OAuth advises against it when better choices exist. |
| `client_secret_jwt` | JWT assertion signed using **shared client secret**. | Confidential clients with JWT assertion/HMAC policy. | Must check HS algorithm, audience, exp, and binding; shares shared-secret management risks. |
| `private_key_jwt` | JWT assertion signed using the client's **private key**. | Confidential clients with key pairs/JWKS. | AS verifies via registered public key; supports key rotation and anti-replay. |
| `tls_client_auth` | Client certificate verified via mutual TLS. | Confidential services with PKI/mTLS. | AS binds cert to client registration; protect TLS termination/proxies. |
| `self_signed_tls_client_auth` | Self-signed client cert matched to registered public key/cert per profile. | Confidential clients managing their own certs. | Do not trust arbitrary self-signed certs; requires explicit trust/binding. |
| `none` | **No client authentication**. | Public clients registered with `none`. | AS still checks `client_id`/authorization code binding/PKCE; never treats client ID as secret. |

**Standards scope note:** `client_secret_basic` and `client_secret_post` are in OAuth 2.0; JWT client assertion methods relate to RFC 7523/OIDC, and mTLS is in RFC 8705. Support for specific methods depends on AS metadata/configuration. Additional extensions may exist outside this table.

### 5.1. Do not use two methods simultaneously

OAuth 2.0 forbids clients from using **more than one** authentication method in a single token request. For example, sending HTTP Basic for client A alongside `client_secret` for client B in the body is contradictory/invalid; the AS must reject safely rather than picking arbitrarily.

**Never allow fallback from confidential to `none`** when a secret fails. That is a dangerous *authentication downgrade* flaw.

### 5.2. How does the AS know which method is permitted?

A typical organization:

~~~yaml
# Illustrative policy, NOT direct library configuration.
clients:
  shop-bff:
    type: confidential
    tokenEndpointAuthMethod: client_secret_basic
    grants: [authorization_code, refresh_token]
    redirectUris:
      - https://shop.example.com/login/oauth2/code/shop
    requirePkce: true
    allowedAudiences: [orders-api]
    allowedScopes: [openid, orders:read]

  shop-spa:
    type: public
    tokenEndpointAuthMethod: none
    grants: [authorization_code]
    redirectUris:
      - https://spa.example.com/callback
    requirePkce: true
    allowedAudiences: [orders-api]
    allowedScopes: [openid, orders:read]

  billing-bff:
    type: confidential
    tokenEndpointAuthMethod: private_key_jwt
    grants: [authorization_code, refresh_token]
    requirePkce: true
    clientJwksUri: https://billing.example.com/oauth-jwks.json
~~~

This is an **illustrative registration/policy**, not runnable Spring YAML. Registered method, client type, grants, redirect URIs, resource/scopes, and PKCE requirements must all be checked **for the exact same client**, avoiding mixing permissions across clients.

### 5.3. Authorization Server metadata

An AS may publish metadata per **RFC 8414** or OIDC Discovery, including endpoints and `token_endpoint_auth_methods_supported` when supported. Clients should consume metadata from a **trusted issuer**, never taking an arbitrary `token_endpoint` URL from user requests.

Example:

~~~json
{
  "issuer": "https://login.example.com",
  "authorization_endpoint": "https://login.example.com/oauth2/authorize",
  "token_endpoint": "https://login.example.com/oauth2/token",
  "jwks_uri": "https://login.example.com/oauth2/jwks",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt",
    "tls_client_auth"
  ]
}
~~~

**Supported** does not mean **every client is permitted to use** all three methods. Each client's registered method remains a separate constraint. The AS's `jwks_uri` is normally for AS signing/metadata keys; it **is not where the AS fetches a client's public key** to verify `private_key_jwt`—configure the client's keys separately.

## 6. `client_secret_basic`: HTTP Basic at the token endpoint

This is the common method for **confidential clients** with a secret:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <BASE64_OF_PROPERLY_ENCODED_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&
code=AUTH_CODE_EXAMPLE&
redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&
code_verifier=ORIGINAL_RANDOM_PKCE_VERIFIER
~~~

Bracketed/uppercase tokens are **placeholders unusable outside a demo**. Use real HTTPS and a properly URL-encoded form body, never putting tokens or secrets in query strings.

### 6.1. How is the Basic secret constructed?

Per **RFC 6749 §2.3.1**, for OAuth clients using HTTP Basic, `client_id` and `client_secret` are each **`application/x-www-form-urlencoded` encoded separately** before joining:

~~~text
encodedClientId = formUrlEncode(client_id)
encodedSecret   = formUrlEncode(client_secret)
credentials     = encodedClientId + ":" + encodedSecret
basicValue      = Base64(UTF8(credentials))

HTTP header:
  Authorization: Basic <basicValue>
~~~

Do not just concatenate raw strings and Base64-encode if `client_id`/secret contains special characters like `:`, `+`, or spaces; use a standard-compliant OAuth client library rather than hand-rolling Basic handling.

**Base64 does not encrypt the secret.** Only TLS protects credentials in transit; servers, proxies, and tracing can still leak secrets if raw `Authorization` headers are logged. Never log `client_secret`, Basic headers, or Base64 strings.

### 6.2. How does the AS verify Basic?

The AS must:

1. Parse the Basic header strictly per protocol and enforce size limits.
2. Locate the client registration and confirm `client_secret_basic` is permitted.
3. Verify the secret securely without leaking secrets or excessively distinguishing "client ID exists."
4. Verify client is active, `authorization_code` grant is registered, and the code was issued to that exact client.
5. Check redirect URI/PKCE as described below before issuing tokens.

Having a valid secret **does not mean** any code can be exchanged. A code issued to `shop-spa` must not be exchanged by `shop-bff`, even if `shop-bff` authenticates successfully.

### 6.3. Why never send the client secret in the URL?

Example to **avoid strictly**:

~~~http
POST /oauth2/token?client_id=shop-bff&client_secret=LEAKED_EXAMPLE HTTP/1.1
Host: login.example.com
~~~

Query strings leak into browser history, reverse proxy access logs, `url.full` traces, analytics, and gateways. The HTTP stack before the app may record them before redaction runs. Credentials must reside inside an AS-supported auth mechanism **over TLS**, never in URLs.

## 7. `client_secret_post` and the body logging problem

For an AS supporting the legacy/provider-specific `client_secret_post` method:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&
code=AUTH_CODE_EXAMPLE&
redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&
code_verifier=ORIGINAL_RANDOM_PKCE_VERIFIER&
client_id=shop-bff&
client_secret=SECRET_EXAMPLE_ONLY
~~~

Do not use this if the client is registered with `client_secret_basic`; **never send both Basic and a form-body secret**.

OAuth 2.0 allows passing client credentials in the request body under certain conditions, yet **discourages it** when better options exist. Practical reasons:

- Token endpoint form bodies are easily captured in full by request-logging/debug middleware.
- HTTP client errors may attach raw form bodies to exceptions, messages, or traces.
- Reverse proxies or APMs configured for body capture may store secrets in telemetry.
- Moving secrets into URLs or arbitrary JSON is not a compliant workaround.

If you must support this method, enforce **deny-by-default body logging** on the token endpoint, lock down telemetry across app, proxy, and collectors, and restrict access and retention. Usually `client_secret_basic` or stronger methods suited to your provider and architecture are preferable.

## 8. `private_key_jwt`: authenticating with a JWT client assertion

Instead of sharing a long-lived client secret with the AS, a confidential client can hold a **private key** and register a trusted **public key/JWKS** so the AS verifies JWTs signed by that private key.

### 8.1. Illustrative token request

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&
code=AUTH_CODE_EXAMPLE&
redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&
code_verifier=ORIGINAL_RANDOM_PKCE_VERIFIER&
client_id=shop-bff&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=SIGNED_CLIENT_ASSERTION_JWT_EXAMPLE
~~~

`client_assertion` is a **JWT signed by the client to authenticate to the AS**, **not** an access token issued by the AS for a Resource Server, and **not** an OIDC ID token authenticating an end user.

### 8.2. Typical claims in a client assertion

Illustrative protected JWS header:

~~~json
{
  "alg": "RS256",
  "kid": "shop-bff-signing-key-2026"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "shop-bff",
  "sub": "shop-bff",
  "aud": "https://login.example.com/oauth2/token",
  "iat": 1893452400,
  "exp": 1893452460,
  "jti": "assertion-req-92c1"
}
~~~

Rules to understand:

| Field | Role | How to verify |
|---|---|---|
| `iss` | Issuer of the client assertion, typically the **client ID** per client auth profile. | AS checks exact match with registered client. |
| `sub` | Subject of the assertion, **client ID** when using JWT for client authentication. | AS checks same client, not end-user `sub`. |
| `aud` | AS/token endpoint audience agreed by both parties per RFC 7523/profile. | Exact match with AS-accepted value; never confuse with Resource Server audience. |
| `exp` | Assertion expiration time. | Must be valid and short per policy; reject expired assertions. |
| `iat` / `nbf` | Issued-at / not-before time if used. | Validate reasonably with clock skew. |
| `jti` | Assertion identifier to detect replay if used. | AS should cache/reject already-used assertion IDs within appropriate window. |
| `kid` | Helps select the client's public key. | Choose only from **trusted client keys**; never fetch untrusted URLs from assertion. |
| `alg` | Signing algorithm. | Allowlist registered algorithms; never trust arbitrary choice from header. |

**Detail on `aud`:** some profiles use the token endpoint URL while others allow the AS identifier matching metadata; **client and AS must agree on the accepted value**. Never copy `aud=orders-api` from an access token into a client assertion, because the assertion is for the **AS**, not the Orders API.

### 8.3. A JWT client assertion must not become a long-lived shared bearer secret

Each request needs a short-lived assertion and, per policy, a unique `jti` against replay. If a client reuses the same assertion for too long, someone who copies it can try presenting it at the token endpoint. The AS must:

1. Verify signature using the **public key registered for that exact client**.
2. Verify `iss`/`sub`/`aud`/`exp` and required claims per profile.
3. Enforce an algorithm allowlist, rejecting `alg=none` or key confusion.
4. Check `jti` against replay when required by policy, enforcing rate limits and time windows.
5. Independently verify client state, grant, and **authorization code binding**.
6. Rotate keys and handle `kid`/JWKS overlap per published policy.

**Never select a public key from an arbitrary URL in the assertion header**, such as `jku`/`x5u` sent by the client, without an explicit trust boundary and allowlist. A client with multiple keys needs controlled key rotation, not an open door to trust an attacker-supplied public key.

### 8.4. How does `client_secret_jwt` differ?

`client_secret_jwt` also uses a JWT assertion, yet signs it with a **shared secret** (typically HMAC per profile) rather than an asymmetric private key. Since the AS holds the matching secret, both sides can generate signatures; there is no public/private key separation as in `private_key_jwt`.

It is still **client authentication** and requires checking `iss`, `sub`, `aud`, `exp`, algorithm, and anti-replay/time window. Never confuse a client assertion with a user's JWT access token simply because both have three Base64URL segments.

## 9. Mutual TLS: `tls_client_auth` and `self_signed_tls_client_auth`

With **mutual TLS (mTLS)**, the client proves possession of the private key matching a client certificate during the TLS handshake; the AS determines whether that certificate **matches a registered client**.

Two common methods in RFC 8705:

- `tls_client_auth`: AS validates the client certificate against PKI/trust policy and matching registered attributes.
- `self_signed_tls_client_auth`: client uses a self-signed certificate that **must match** a registered certificate/public key; this does not mean the AS trusts arbitrary self-signed certs.

### 9.1. An mTLS request carries no client secret in the form

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTH_CODE_EXAMPLE&
redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&
code_verifier=ORIGINAL_RANDOM_PKCE_VERIFIER&
client_id=shop-bff
~~~

**The mTLS proof is not in the example body**: it resides in the TLS handshake and certificate verified by the AS/trusted TLS termination. The AS must map the **right certificate ↔ right client**; `client_id` in the body remains merely an identifier bound to the certificate, not authentication proof on its own.

### 9.2. Be careful with reverse proxies / TLS termination

If mTLS terminates at a gateway in front of the AS:

- Trust client certificate details forwarded only by a **trusted, authenticated proxy**.
- Never trust raw headers like `X-Client-Cert` from the Internet if attackers can set them directly.
- Protect the proxy–AS link and properly configure the chain of trust and header stripping/overwriting.
- Enforce certificate revocation/rotation, mapping, and client status per policy.
- Do not confuse a client certificate for **client authentication** with certificate-bound **access tokens**: if the RS needs sender-constrained tokens, the RS must verify that binding too.

### 9.3. Do mTLS and DPoP replace PKCE?

No. **mTLS** at the token endpoint can serve for client authentication, or bind access tokens to a certificate per profile. **DPoP (RFC 9449)** proves key possession per request and can bind tokens per policy; it **does not turn a public client into a confidential client with a shared secret** and does not replace PKCE/code binding.

In the Authorization Code flow, **PKCE enforces a specific code binding**. A system may simultaneously need PKCE, client authentication, and sender-constrained access tokens to address distinct threats.

## 10. PKCE and client authentication solve two different problems

This is central: **do not conflate** PKCE, client identification, client authentication, and access-token validation at the Resource Server.

| Mechanism | Proof | Primary risk mitigated | Does it authenticate the client? |
|---|---|---|---|
| `client_id` | Registered client identifier. | Looking up registration, binding code to client. | **No**: client ID is not a secret. |
| **PKCE S256** | Exchanger knows `code_verifier` matching original challenge. | Stealing authorization code alone is insufficient to exchange it. | **Not OAuth client authentication**; binds one authorization transaction. |
| `client_secret_basic` | Knowledge of registered shared client secret. | Impersonating a confidential client. | **Yes**. |
| `private_key_jwt` | Assertion signed with private key, verified via registered public key. | Impersonating client lacking private key, plus assertion replay when checked. | **Yes**. |
| mTLS client authentication | Presenting certificate and proving private key in TLS handshake. | Impersonating a confidential client. | **Yes** when using a compliant client auth profile. |
| DPoP | Proof signed with sender key binding request/token per spec. | Limiting reuse of copied tokens without the key. | **Not confidential client authentication on its own**. |
| RS access-token validation | Signature/introspection, issuer, audience, expiry, scope, permissions. | Using tokens on wrong API, insufficient rights, or expired. | No: this is token verification and API authorization. |

### 10.1. What if the authorization code is stolen?

Suppose an attacker acquires only `code=C1`:

- With a public client using **PKCE S256**, the attacker lacks `code_verifier=V1`, so the AS must reject code exchange requests missing or mismatching the verifier.
- With a confidential client using **PKCE + client authentication**, the attacker would also need valid client credentials to pass client authentication.
- If the client leaks **both code and verifier**, or the AS skips code/client binding checks, risk remains. PKCE does not cure every attack.
- If a backend is compromised and the attacker obtains the client secret/private key, you must rely on TLS, key protection, token binding, monitoring, and revocation.

**No single check replaces all the others.** Client authentication, PKCE, redirect URI, single-use codes, state/issuer binding, and token validation reinforce each other.

### 10.2. Java: generating a PKCE verifier and S256 challenge

Code illustrating **PKCE**, not client authentication:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class Pkce {
    private static final SecureRandom RANDOM = new SecureRandom();

    private Pkce() {}

    public static String newVerifier() {
        byte[] random = new byte[32];
        RANDOM.nextBytes(random);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random);
    }

    public static String s256Challenge(String verifier)
            throws NoSuchAlgorithmException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
    }
}
~~~

For example, 32 random bytes become a 43-character unpadded Base64URL `code_verifier`. The client computes `code_challenge=S256(verifier)` and sends the challenge in the authorization request; **only during code exchange** does it send the verifier. The AS recomputes and matches against the challenge bound to the code.

Never log the verifier, never put the verifier in the authorization URL, and never reuse one fixed verifier across logins. In real projects, **prefer an OAuth library with standard PKCE support** instead of hand-rolling protocol pieces.

## 11. Comparing two token requests: confidential vs. public

Suppose the AS registers:

~~~text
Client shop-bff:
  type = confidential
  token endpoint auth method = client_secret_basic
  grant = authorization_code
  redirect URI = https://shop.example.com/login/oauth2/code/shop
  PKCE = S256

Client shop-spa:
  type = public
  token endpoint auth method = none
  grant = authorization_code
  redirect URI = https://spa.example.com/callback
  PKCE = S256
~~~

### 11.1. Confidential backend: Basic + PKCE

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <VALID_BASIC_AUTH_FOR_shop-bff>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=CODE_ISSUED_TO_shop-bff&
redirect_uri=https%3A%2F%2Fshop.example.com%2Flogin%2Foauth2%2Fcode%2Fshop&
code_verifier=VERIFIER_BOUND_TO_THIS_CODE
~~~

The AS authenticates `shop-bff` from Basic, then checks that the **authorization code actually belongs to `shop-bff`**, the redirect URI matches, and the verifier matches.

### 11.2. Public SPA: `none` + PKCE

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=CODE_ISSUED_TO_shop-spa&
client_id=shop-spa&
redirect_uri=https%3A%2F%2Fspa.example.com%2Fcallback&
code_verifier=VERIFIER_BOUND_TO_THIS_CODE
~~~

There is no client secret. The AS uses `client_id` to identify the public client, confirms `none` is registered, and verifies the code was issued to **this exact client**, redirect URI, and PKCE.

### 11.3. Exchanging codes across two clients must be rejected

If `shop-bff` passes Basic auth yet sends `CODE_ISSUED_TO_shop-spa`, the AS must **reject**. If `shop-spa` sends `shop-bff`'s code, the AS must also reject. Knowing a `client_id` or callback URI **does not** prove ownership of a code issued to another client.

Client authentication answers **which client is calling**; code binding answers **which client this authorization code was issued to**.

### 11.4. Never share one secret across multiple clients

Each confidential client should have its own registration, credentials, scopes/grants, and rotation lifecycle. A public client does not become confidential by sharing the same secret inside JavaScript or binaries. A shared secret creates a large blast radius upon exposure and complicates per-client revocation.

## 12. How does the Authorization Server process a token request?

When receiving an Authorization Code Grant request, the AS must verify every layer before returning success.

### 12.1. Verification steps

1. **Receive request over TLS**, at the right token endpoint, HTTP POST, and valid `Content-Type`/form encoding; enforce size/rate limits.
2. **Detect exactly one** client authentication method: Basic, form secret, JWT assertion, mTLS, or `none` per client registration. Never pick arbitrarily when conflicting credentials appear.
3. **Look up active client registration**, verifying confidential/public type, authentication method, and `authorization_code` grant allowance.
4. **Authenticate confidential client** using registered secret, JWT assertion, or certificate; for public clients, identify client without pretending `client_id` is a password.
5. **Look up authorization code** that is unexpired, unexchanged, and **belongs to the requesting client**.
6. **Verify `redirect_uri`** against code/authorization request binding and protocol rules.
7. **Verify PKCE verifier** against the code's challenge; never skip PKCE because a secret succeeded.
8. **Enforce single-use code consumption** with an atomic state transition.
9. **Check initially authorized grant, principal, resource, scope, audience, and security policy**.
10. **Issue tokens** with proper issuer, audience, scope, TTL, and token profile; return non-cacheable response without logging secrets.

Execution order at the AS may be tuned to resist enumeration and ensure transaction safety, yet **every mandatory condition must pass** before tokens are validly issued.

### 12.2. Pseudocode

~~~text
function redeemAuthorizationCode(request, tlsContext):
    require HTTPS POST to configured token endpoint
    require request.grant_type == "authorization_code"

    authMethod = detectClientAuthenticationMethod(request, tlsContext)
    if methods conflict or more than one method:
        reject invalid_request

    client = lookupRegisteredClient(authMethod, request, tlsContext)
    if client missing or disabled:
        reject invalid_client

    if authMethod != client.registeredTokenEndpointAuthMethod:
        reject invalid_client

    if client is CONFIDENTIAL:
        verifyRegisteredClientCredentials(client, authMethod)
    else:
        assert authMethod == NONE
        assert request.client_id == client.client_id

    require client.allowsGrant("authorization_code")

    code = readCodeBySecureLookup(request.code)
    if code missing or expired or already used:
        reject invalid_grant
    if code.client_id != client.id:
        reject invalid_grant
    if !matchesRedirectUriBinding(code, request.redirect_uri):
        reject invalid_grant
    if !verifyPkce(code, request.code_verifier):
        reject invalid_grant

    claimsAndGrant = validateOriginalAuthorizationAndPolicy(
        client, code.principal, code.scopes, code.resource
    )
    if not permitted:
        reject

    atomicallyConsumeCodeAndRecordIssuedTokens(code, claimsAndGrant)
    return oauthTokenResponse()
~~~

This is **educational pseudocode**, not a complete server. Client authentication and grant validation may execute across distinct filters/validators. Never read `request.user_id`, `request.tenant_id`, or `request.scope` outside the grant and assign them directly into an access token.

### 12.3. A code is single-use, even under race conditions

Unsafe example:

~~~text
Request A: SELECT C1 with status=UNUSED
Request B: SELECT C1 with status=UNUSED
Request A: Issue A1
Request B: Issue A2
Request A: UPDATE C1 status=USED
Request B: UPDATE C1 status=USED
~~~

Without atomicity, one code can be exchanged twice. The AS needs appropriate transactions/compare-and-set/locks so **only one** request transitions C1 from `UNUSED` to `USED`.

RFC 6749 requires rejecting reuse of an authorization code and recommends considering revoking tokens issued from that code when reuse is detected.

### 12.4. Client authentication does not let the client pick `sub`/`aud` arbitrarily

A code exchange request attempts to inject:

~~~text
sub=user-admin
tenant=tenant-anpha
scope=payments:refund
aud=payments-api
~~~

The AS must not treat these values as authoritative merely because the client secret is valid. Principal, grant, tenant policy, scope, and audience must come from the **approved authorization transaction** and AS policy.

## 13. Token response and boundaries on granted permissions

If all checks pass, the AS can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_EXAMPLE_ONLY",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

`refresh_token` may be present if grant/policy allows. With OIDC, `id_token` may be present when OIDC request/profile requirements are satisfied.

**Client authentication proves application identity**, not self-granting scope or audience. The AS must issue tokens per grant, resource owner/consent, and policy.

### 13.1. Illustrative JWT access token

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-bff",
  "scope": "orders:read",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893453000,
  "jti": "access-92b1"
}
~~~

This is an **unsigned illustrative payload**. `client_id=shop-bff` identifies the OAuth client, not the resource owner or access token `aud`. `aud=orders-api` identifies the Resource Server, while `scope=orders:read` bounds permissions.

A validly signed JWS **does not mean the payload is encrypted**. Never embed client secrets, private keys, or unnecessary sensitive data in access tokens.

### 13.2. Opaque access token

If the AS issues an opaque token, the RS can inspect metadata via introspection:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-bff",
  "scope": "orders:read",
  "exp": 1893453000
}
~~~

Fields beyond `active` depend on the AS/profile. `active=true` does not mean access to every API or endpoint. The Resource Server must still verify issuer, audience, scope, expiration, and object-level policies.

### 13.3. OIDC ID token differs from access token

An ID token normally carries `aud=shop-bff` because it is intended for the **OIDC Client**. An access token for the Orders API carries `aud=orders-api`. The OIDC Client checks `iss`, `aud`, signature, expiry, and flow conditions like `nonce` when applicable; the Resource Server **never accepts an ID token** as an access token.

### 13.4. Resource Server must still validate independently

The Orders API must check the access token per profile/issuer/audience, scope, validity, tenant membership, and per-order rights. If sender binding applies, the RS must verify proof as well. **A confidential client authenticating successfully at the token endpoint does not mean the user can read all orders.**

## 14. Token endpoint errors: distinguishing client errors from grant errors

An Authorization Server must return standard OAuth error codes **without leaking secrets, authorization codes, or client registration internals**.

| Scenario | Common OAuth error | Notes |
|---|---|---|
| Wrong confidential client secret or missing required auth | `invalid_client` | When using Authorization header, `401` response must include matching `WWW-Authenticate` scheme. |
| JWT client assertion bad signature, `iss`/`sub`/`aud`/`exp` | `invalid_client` | Never expose private keys, secrets, or exact key policy. |
| mTLS cert mismatches registered client | `invalid_client` or TLS failure | May fail during handshake before the OAuth handler executes. |
| Two client auth methods in one request | `invalid_request` | Never pick one method arbitrarily. |
| Missing `grant_type`, `code`, or malformed form | `invalid_request` | Do not proceed with token issuance. |
| Client not allowed Authorization Code Grant | `unauthorized_client` | Valid client auth does not automatically allow every grant. |
| Grant type unsupported by AS | `unsupported_grant_type` | Per token endpoint capabilities/policy. |
| Nonexistent, expired, or already-used code | `invalid_grant` | Never disclose which client owned the code. |
| Code issued to another client | `invalid_grant` | Prevents code substitution. |
| `redirect_uri` mismatches issued code | `invalid_grant` | Enforce exact binding. |
| Missing/wrong PKCE verifier | `invalid_grant` | Never fall back to skipping PKCE. |
| Requested scope invalid per profile | `invalid_scope` or matching grant error | Never escalate scope beyond authorization. |
| Unacceptable resource indicator | `invalid_target` when AS supports RFC 8707 | Never issue tokens with arbitrary audience. |

This table covers common cases; exact error codes and HTTP statuses depend on conditions and applicable specs. For example, a failed mTLS handshake may **not produce an OAuth JSON response at all**.

### 14.1. Example `invalid_client` with Basic

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token-endpoint"
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
~~~

Never put `client_secret`, `client_assertion`, or raw Authorization headers in `error_description`. When using HTTP Basic, `401` and its challenge are part of the OAuth contract. Never try switching to `none` to bypass a Basic error.

### 14.2. Example `invalid_grant`

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

Clients should not retry the same code endlessly. If the code is wrong or already used, usually a new authorization flow must start. Never log codes, verifiers, or tokens to "compare" them in production.

### 14.3. Avoid client-existence enumeration through errors

Messages like "valid client ID but wrong secret," "client ID not found," or "client key expired" help attackers enumerate registrations. The AS should balance OAuth standards with **not exposing unnecessary internal details**. Investigation data should use error codes and trace IDs in restricted audits without echoing secrets.

## 15. Protecting shared secrets, private keys, and certificates

### 15.1. Managing confidential client secrets

- Generate high-entropy credentials, provision through trusted pipelines, and **never embed raw secrets in repositories, logs, SPAs/mobile apps, or Docker images**.
- At runtime, use a secret manager or equivalent; avoid placing secrets in process arguments, URLs, exceptions, traces, or metrics.
- Restrict which service accounts/roles can read secrets, separating dev/staging/production.
- AS verifies secrets via secure storage (e.g., encoded with a suitable password encoder), avoiding plaintext storage when unnecessary.
- Maintain a **rotation/revocation** plan, expiration policy, and recovery procedure if a client secret leaks.
- Never send client secrets to Resource Servers, authorization URLs, browsers, or observers outside the AS boundary.

**Rotation must be coordinated between AS and OAuth client.** Some providers allow overlapping secrets while others do not; never assume every AS supports dual secrets or auto-rotates on deploy.

### 15.2. `private_key_jwt` and key trust

With JWT client authentication:

- Client protects the private key, e.g., in HSM/KMS or a secure key store.
- AS trusts **only managed public keys/JWKS attached to the registered client**, never arbitrary `jku`/`x5u` from assertions.
- `kid` selects from trusted keys; `alg` must be in the client/profile allowlist, preventing `none`/algorithm confusion.
- Assertions carry short `exp`, exact AS/token endpoint `aud`, matching `iss`/`sub` client ID, and `jti`/replay policy if used.
- Key rotation includes overlap for in-flight requests and procedures to revoke compromised keys.

Do not share the **client private key** with the **AS JWT access token signing key** merely because they use the same algorithm. Those two keys have distinct trust boundaries and compromise impacts.

### 15.3. mTLS through a gateway/reverse proxy

When client certificate validation happens at an API Gateway:

1. AS must know which gateways are trusted and which certificate fields the gateway verified.
2. Gateway **strips/overwrites** any self-supplied certificate headers from the Internet.
3. Proxy–AS connections are protected and allow only authenticated proxies.
4. AS maps subject/public key/cert accurately to the client registration.
5. Expired/revoked/rotated certs trigger corresponding authentication policy rejections.
6. If access tokens are later certificate-bound, the RS must verify that binding too, not just the AS.

Never trust a raw `X-Client-Cert` header alone to authenticate a client; an attacker could forge that header if trust boundaries are misconfigured.

### 15.4. Keep credentials out of telemetry

Sources to filter or exclude from collection:

~~~text
Authorization: Basic ...
client_secret
client_assertion
private_key / PEM / keystore passphrase
authorization_code
code_verifier
access_token / refresh_token / id_token
Cookie / Set-Cookie
DPoP proof
full request/response body of token endpoint
full callback URL query with code and state
~~~

**Prefer excluding at the source.** Redacting only in the dashboard leaves copies in log files, agents, collectors, APM, and backups. A regex looking only for JWTs misses Basic secrets and opaque authorization codes.

Safe log example:

~~~json
{
  "event": "oauth_token_client_auth_failed",
  "issuer": "https://login.example.com",
  "client_ref": "shop-bff",
  "auth_method": "client_secret_basic",
  "grant_type": "authorization_code",
  "error": "invalid_client",
  "trace_id": "b7d9f1225a6e4c7ab30d2189444b5f60"
}
~~~

`client_ref` can be logged if audit policy permits; never use secrets/tokens as correlation IDs. Never log raw codes, Basic headers, or client assertion JWTs.

## 16. Token endpoint, issuer, and preventing Authorization Server confusion

Applications may sign in via multiple IdPs/ASs. A callback carrying a code must remain bound to the **AS that initiated the authorization transaction**; sending codes or confidential credentials to the wrong token endpoint leaks secrets or enables *mix-up* attacks.

### 16.1. Bindings a transaction should hold

~~~text
state                    = high-entropy request identifier
expected_issuer          = https://login.example.com
client_id                = shop-bff
redirect_uri             = https://shop.example.com/login/oauth2/code/shop
token_endpoint           = https://login.example.com/oauth2/token
pkce_verifier_reference  = transaction-local secret
created_at / expires_at  = ...
consumed                 = false
~~~

The client must check `state` and bind the authorization response to the created issuer/client/redirect transaction. When the AS supports **RFC 9207**, `iss` in the authorization response helps prevent mix-up per profile; the client must verify it accurately rather than ignoring it.

**Never take `token_endpoint` URLs from callback queries, emails, user input, or unverified tokens.** Call only endpoints configured/discovered from trusted issuers with full TLS certificate/hostname validation. Never disable TLS checks to "exchange codes faster."

### 16.2. `redirect_uri` is a separate binding on the code

A valid client secret **does not permit** exchanging a code issued for another redirect URI. In the code flow, if `redirect_uri` was in the authorization request, the token request must resend it and the AS verifies the exact match per protocol.

The AS must validate redirect URIs against client registration and code binding. Avoid wildcards/open redirects leaking codes; native apps follow profile-specific redirect rules rather than loose global matching across all client types.

### 16.3. A code does not allow expanding scope/audience at the token endpoint

A code issued for `orders:read` and `orders-api` cannot become a `payments:refund`/`payments-api` token simply because the confidential client authenticated successfully. The AS must enforce the approved grant, RFC 8707 resource indicators if applicable, scopes/tenants, and current policy.

## 17. Spring Authorization Server example: client registration

In the Java ecosystem, Spring Authorization Server provides **RegisteredClient**, **ClientAuthenticationMethod**, **AuthorizationGrantType**, and **ClientSettings** abstractions. Use the framework to authenticate at the token endpoint rather than manually parsing every client secret, JWT, and mTLS proof.

The code below illustrates **registration**, not a complete standalone AS. You still need matching Spring/Spring Boot versions, keys/issuer/security filter chains, and persistent repositories.

### 17.1. Confidential backend: Basic and PKCE

~~~java
import java.util.UUID;

import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;

public final class ClientRegistrationExamples {
    private ClientRegistrationExamples() {}

    public static RegisteredClient confidentialBackend(
            String encodedSecretFromProtectedSource) {

        return RegisteredClient.withId(UUID.randomUUID().toString())
            .clientId("shop-bff")
            .clientSecret(encodedSecretFromProtectedSource)
            .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC
            )
            .authorizationGrantType(
                AuthorizationGrantType.AUTHORIZATION_CODE
            )
            .authorizationGrantType(
                AuthorizationGrantType.REFRESH_TOKEN
            )
            .redirectUri(
                "https://shop.example.com/login/oauth2/code/shop"
            )
            .scope("openid")
            .scope("orders:read")
            .clientSettings(
                ClientSettings.builder()
                    .requireProofKey(true)
                    .requireAuthorizationConsent(true)
                    .build()
            )
            .build();
    }
}
~~~

Explanation:

- `shop-bff` is registered with `CLIENT_SECRET_BASIC`, and must not accept `none` simply because the secret mismatches.
- `encodedSecretFromProtectedSource` is formatted for the AS's password encoder/secret verification, **not a raw secret exposed in web UIs**.
- `requireProofKey(true)` mandates PKCE, **in addition to** client authentication.
- `AUTHORIZATION_CODE` and `REFRESH_TOKEN` grants are registered, which does not obligate the AS to issue a refresh token on every login.
- Client registration scopes restrict only what the client **may request**, without granting rights for every user/tenant.
- Consent handling must fit policy and the app; `requireAuthorizationConsent(true)` here is merely illustrative.

**Important:** `UUID.randomUUID()` in the builder only illustrates a record ID. In production, use a **stable registration ID in a persistent repository**, never regenerating registrations on every restart and losing or scrambling authorization/grant records.

### 17.2. Public browser client: `none` and PKCE

~~~java
import java.util.UUID;

import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;

public final class PublicClientExample {
    private PublicClientExample() {}

    public static RegisteredClient browserSpa() {
        return RegisteredClient.withId(UUID.randomUUID().toString())
            .clientId("shop-spa")
            .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
            .authorizationGrantType(
                AuthorizationGrantType.AUTHORIZATION_CODE
            )
            .redirectUri("https://spa.example.com/callback")
            .scope("openid")
            .scope("orders:read")
            .clientSettings(
                ClientSettings.builder()
                    .requireProofKey(true)
                    .build()
            )
            .build();
    }
}
~~~

There is no `clientSecret(...)`. The AS **still verifies** client ID, code binding, redirect URI, PKCE, and grant. `ClientAuthenticationMethod.NONE` means the public client **has no client authentication credentials under that method**, not that authorization code checks are skipped.

### 17.3. Client-side registration must match server

In Spring Security OAuth2 Client/BFF, declare the exact same `client_id`, `client_authentication_method`, redirect URI, and token endpoint as the AS. If the AS registered Basic, the client must not silently switch to POST or `none` upon seeing `invalid_client`.

The OAuth Client library handles form encoding, PKCE, token handling, and callback validation; prefer its built-in abstractions. Concurrently, the token store must protect access/refresh tokens, CSRF/sessions must fit BFF architecture, and secret rotation must be supported.

### 17.4. Private JWT/mTLS require dedicated configuration

Simply switching a registration field to `PRIVATE_KEY_JWT` or `TLS_CLIENT_AUTH` **does not automatically supply keys or certificates**. The AS must verify client assertions via trusted JWKs/certificates; the client must sign assertions or present certs properly. Test key rotation, algorithms, audience, replay, and proxy trust.

## 18. Common design flaws and attacks

| Flaw or attack type | Example | What must be blocked |
|---|---|---|
| **Client impersonation** | Attacker knows `client_id=shop-bff` and posts form token request directly. | Confidential clients must present valid AS-verified credentials. |
| **Public client pretending confidential** | SPA embeds a secret in JavaScript/binary. | Register accurate client type; never treat embedded secrets as confidential. |
| **Authentication downgrade** | Basic fails, AS silently falls back to `none` or `client_secret_post`. | Method must match registration, no fallback. |
| **Multiple auth methods** | Basic for client A, body `client_secret` for client B. | Reject conflicts; never pick arbitrarily. |
| **Wrong-client code substitution** | Client A uses authorization code issued to B. | Check code/client binding after authenticating client. |
| **Code interception** | Attacker steals code via logs/open redirect. | PKCE S256, redirect URI/single-use code, TLS. |
| **PKCE bypass** | AS checks secret only and skips `code_verifier`. | Verify verifier whenever code has challenge, regardless of Basic/JWT/mTLS. |
| **PKCE downgrade** | Flow altered to omit challenge and AS accepts it. | AS/registration policy mandates PKCE and blocks stripping challenges. |
| **Redirect mismatch** | Code issued for callback A, exchanged with redirect B. | Exact redirect URI binding. |
| **Authorization code replay** | Two requests exchange C1 into two access tokens. | Single-use code via transaction/CAS, handle reuse. |
| **Mix-up across multiple ASs** | Code from IdP A sent to IdP B's token endpoint. | State/issuer/endpoint binding, verify RFC 9207 when supported. |
| **Client secret in URL** | `?client_secret=...` at token endpoint. | Never accept/log credentials in queries; TLS and strict schemas. |
| **JWT assertion wrong `aud`** | `private_key_jwt` sets `aud=orders-api` instead of AS. | AS checks exact client assertion audience. |
| **JWT algorithm/key confusion** | Assertion has `alg=none` or `kid` pointing to attacker key. | Accept only registered algorithms and public keys for that client. |
| **Assertion replay** | Attacker replays unexpired JWT client assertion. | Short lifetime, `jti`/replay cache per policy, rate limits. |
| **mTLS proxy spoofing** | Attacker injects `X-Client-Cert` header. | Trust only authenticated proxies; strip untrusted headers. |
| **Scope/audience escalation** | Token endpoint copies `scope=admin` from form despite code having `orders:read`. | Issue tokens strictly within grant and client/resource policies. |
| **ID token confusion** | RS accepts ID token with `aud=shop-bff` as access token. | RS checks token purpose, issuer, audience, scope. |
| **Credential leakage via APM** | HTTP client wire logger records Basic header or JWT assertion. | Never collect secrets; scrub per field before export. |
| **Uncoordinated secret rotation** | Client rotates secret before AS updates. | Coordinated rollout/overlap/rollback per provider with alerts. |
| **Confidential client compromised** | Attacker obtains both secret and code verifier. | Key stores, least privilege, anomaly detection, revocation, defense in depth. |

### 18.1. Successful client authentication is not permission to override grants

Suppose `shop-bff` passes Basic auth properly yet requests:

~~~text
grant_type=authorization_code
code=CODE_FOR_DIFFERENT_CLIENT
scope=payments:refund
resource=https://api.example.com/payments
~~~

The AS must block this due to **code/client binding** and disallowed scope/grant. A confidential client is not an "Authorization Server superuser." If the system mints a signed JWT with wrong scope/audience, that remains an **issuance flaw** unfixable merely by strengthening client secrets.

### 18.2. Do not treat client credentials as a logged-in Resource Owner

A backend can authenticate itself at the token endpoint in the Authorization Code flow, yet the **user** must have been properly authenticated/authorized in the prior authorization flow. If the AS uses successful client authentication to set `sub=admin` arbitrarily, it has confused **client identity** with the **grant principal**.

In the `client_credentials` grant, a service principal has its own semantics. Never arbitrarily assign an end-user `sub` or use a client secret to "impersonate" every user.

### 18.3. DPoP or mTLS does not replace client registration

Sender-constrained tokens reduce the risk of a copied token being used elsewhere without the key, yet the **AS must still know which grant/client received the token**, and the RS must check audience/scope/purpose and binding.

A well-signed DPoP proof does not permit skipping authorization code, PKCE, scope, consent, or resource owner policies.

## 19. Token endpoint testing strategy

To test a client authentication implementation, merely sending a fake nonexistent code and seeing `invalid_grant` **is insufficient**: the request could be rejected for the fake code before ever reaching client authentication logic. Tests must prepare **valid, unused authorization codes bound to specific clients, methods, and verifiers**, then vary one condition at a time to prove the AS actually enforces each check.

### 19.1. Preparing test fixtures

~~~text
Issuer: https://login.example.com

Confidential client:
  id = shop-bff
  method = client_secret_basic
  secret = test-only credential from test vault
  redirect = https://shop.example.com/login/oauth2/code/shop

Public client:
  id = shop-spa
  method = none
  redirect = https://spa.example.com/callback

Authorization Code C1:
  issued to shop-bff
  redirect = registered shop-bff callback
  PKCE challenge = S256(V1)
  scopes = orders:read
  resource = orders-api
  status = UNUSED
  not expired

Authorization Code C2:
  issued to shop-spa
  redirect = registered shop-spa callback
  PKCE challenge = S256(V2)
  scopes = orders:read
  resource = orders-api
  status = UNUSED
  not expired
~~~

All tokens/secrets in tests must be **synthetic values isolated from production**. Since each test consumes a code, fixtures must mint fresh codes; **never reuse C1** across tests and mistake `invalid_grant` for the condition under test.

### 19.2. Positive and negative test matrix

| Test | Varied input | Expectation |
|---|---|---|
| **Confidential success** | Valid Basic + C1 + V1 + matching redirect URI | Issues tokens with grant's scope/audience. |
| **Public success** | `client_id=shop-spa`, method `none` + C2 + V2 | Issues tokens per public-client policy. |
| Wrong Basic secret | Valid C1/V1 yet wrong Basic | Issues no token, appropriate `invalid_client` error. |
| Missing Basic on confidential client | Valid C1/V1 yet no client auth | Issues no token; no fallback to `none`. |
| Right Basic yet another client's code | `shop-bff` + C2/V2 | Reject due to code/client mismatch. |
| Public client pretends to have secret | `shop-spa` + fake `client_secret` | Does not treat secret as confidential credential; rejects wrong method. |
| Wrong Client ID | C2/V2 yet `client_id=another-client` | Reject due to binding. |
| Two auth methods | Basic + `client_secret` in body | Reject, do not pick arbitrarily. |
| Disabled client | `shop-bff` disabled even with valid secret | Issue no access tokens. |
| Disallowed grant | Client not permitted `authorization_code` | `unauthorized_client`/appropriate error. |
| Nonexistent code | Random code | `invalid_grant`, issue no tokens. |
| Expired code | C1 expired per test clock | Reject. |
| Already-exchanged code | Reuse C1 after success | Reject; handle reuse per policy. |
| Two requests exchanging C1 concurrently | Parallel token requests | At most one valid code consumption succeeds. |
| Wrong PKCE verifier | Valid Basic, code C1, verifier != V1 | `invalid_grant`; no PKCE bypass. |
| Missing PKCE verifier | C1 has challenge yet request omits verifier | Reject. |
| PKCE method downgraded | Challenge stripped despite registration requiring PKCE | Issue no code/tokens per policy. |
| Redirect URI mismatch | Valid Basic, C1, altered redirect host/path | `invalid_grant`. |
| Redirect URI with open redirect/bad wildcard | Unregistered authorization request/callback | Reject per registration/profile. |
| Client assertion invalid signature | Tested `private_key_jwt` client signed with unknown key | `invalid_client`. |
| Assertion `iss` or `sub` differs from client ID | Impersonating client assertion | Reject. |
| Assertion wrong `aud` | `aud=orders-api` instead of AS/token endpoint | Reject. |
| Expired assertion | `exp` in the past | Reject. |
| Assertion reuse | Same `jti`/assertion resubmitted within policy window | Reject per replay protection. |
| Disallowed assertion algorithm | `alg=none` or algorithm outside allowlist | Reject. |
| mTLS missing certificate | mTLS-registered client without cert | TLS/authentication fails. |
| mTLS cert from another registration | Valid cert belonging to a different client | Do not authenticate claimed client. |
| Spoofed proxy cert header | Request carries `X-Client-Cert` not from trusted proxy | Do not accept as mTLS. |
| Issuer mix-up | Code from AS A sent to AS B token endpoint | Blocked by transaction/issuer binding. |
| Client requests scope beyond grant | Code has `orders:read`, requests `payments:refund` | Do not issue overprivileged scope. |
| Target resource outside grant | Change `resource` to Payments | Do not issue Payments token per policy. |
| Successful token response | Returned token has right `client_id`/`aud`/`scope` | Claims/metadata match grant. |
| ID token sent to Resource Server | OIDC `aud=shop-bff` | RS rejects wrong token purpose/audience. |
| Secret in error response | Send wrong canary secret | No secret/code/verifier echoed in response/logs/traces. |
| Token endpoint without TLS | Plain HTTP request or invalid TLS cert | Never send/accept unprotected credentials. |

### 19.3. Testing concurrency cases

~~~text
test "authorization code is single-use":
    C1 = issueValidCode(client=shop-bff, pkceChallenge=S256(V1))
    runInParallel(
        redeem(C1, clientAuth=validBasic, verifier=V1),
        redeem(C1, clientAuth=validBasic, verifier=V1)
    )
    assert exactly one valid successful code redemption
    assert second redemption is rejected
    assert code record has no two independent issued-token branches

test "client mismatch even with valid secret":
    C2 = issueValidCode(client=shop-spa, pkceChallenge=S256(V2))
    result = redeem(C2, clientAuth=validShopBffBasic, verifier=V2)
    assert result is not a successful token response
    assert no access token was issued for C2 to shop-bff

test "PKCE cannot be bypassed with Basic":
    C1 = issueValidCode(client=shop-bff, pkceChallenge=S256(V1))
    result = redeem(C1, clientAuth=validShopBffBasic, verifier=wrongV)
    assert result is invalid_grant
~~~

Pseudocode does not replace real framework tests. Use test clocks and suitable in-memory/persistent stores to prove atomicity rather than relying on lucky timing or `Thread.sleep`.

### 19.4. Testing key/certificate rotation and telemetry

Beyond standard requests, simulate:

- Old/new secrets within the policy rotation window; past overlap, old secret is rejected.
- Old/new client JWK `kid` with proper key registration/refresh while rejecting unknown `kid`.
- Already-used client assertion `jti` and replayed requests.
- Near-expiry, revoked, untrusted-chain mTLS certs, or misconfigured proxies.
- APM configured to capture HTTP headers/bodies; use canaries to verify no client secrets, codes, verifiers, or assertions are recorded.
- Multi-instance AS exchanging the same code concurrently: only one succeeds.
- Client auth method rollbacks/deploys: never accidentally fall back to `none` or enable `client_secret_post` for every client.

## 20. Case studies

### Exercise 1 — Classify clients and choose methods

A system comprises:

~~~text
shop-bff:     Java backend, has Secret Manager and HTTPS
shop-spa:     Browser JavaScript, no dedicated backend
shop-mobile:  Native app distributed to users
billing-bff:  Backend with KMS/HSM managing private key
partner-api:  Confidential server with PKI and mTLS
~~~

Propose `token_endpoint_auth_method`:

1. `shop-bff`: can use `client_secret_basic`, `private_key_jwt`, or mTLS depending on AS; require PKCE for the Authorization Code flow.
2. `shop-spa`: `none` with PKCE S256 and safe redirect URIs; never embed a shared secret.
3. `shop-mobile`: public client with PKCE and native-app redirect rules; never treat secrets embedded in binaries as confidential credentials.
4. `billing-bff`: `private_key_jwt` if supported by AS and public JWK is registered.
5. `partner-api`: mTLS client authentication if PKI and AS are properly deployed; note this is not necessarily Authorization Code flow if the service only uses client credentials.

**Never pick a method just because its name sounds "safest"**; assess key protection capability, threat model, key rotation, TLS termination, libraries, and what the AS genuinely supports.

### Exercise 2 — Find the flaws in an Authorization Server

Given flawed pseudocode:

~~~text
function exchange(code, client_id, client_secret, code_verifier):
    if knownClientId(client_id):
        principal = decodeCodeWithoutVerification(code).userId
        return signAccessToken(
            sub = principal,
            aud = request.aud,
            scope = request.scope,
            exp = now + 24h
        )
~~~

Issues:

- Does not verify secret or registered method; only checks known client ID.
- Does not check confidential/public client type.
- Does not verify which client received the code, redirect URI, TTL, or single-use.
- Does not verify PKCE verifier/challenge.
- Does not verify issuer, grant/consent, or subject from a trusted source.
- Copies audience/scope from the request without policy checks.
- Does not bound TTL per resource, lacks auditing/revocation.
- Signing the JWT makes an overprivileged token **validly signed** without fixing the authorization flaw.

Fix it following the algorithm in Section 12, then write tests proving no token is issued when each binding is violated.

### Exercise 3 — Distinguish three JWTs

A system observes three JWTs:

~~~text
JWT X:
  iss=shop-bff, sub=shop-bff, aud=https://login.example.com/oauth2/token
  signed by shop-bff private key

JWT Y:
  iss=https://login.example.com, sub=user-742, aud=shop-bff
  signed by AS/OP

JWT Z:
  iss=https://login.example.com, sub=user-742, aud=orders-api
  scope=orders:read, signed by AS
~~~

- **JWT X**: client assertion for `private_key_jwt`; verified by AS to authenticate the client.
- **JWT Y**: resembles an OIDC ID token for the client; must be verified per OIDC profile, not just the few claims shown.
- **JWT Z**: resembles a JWT access token for the Orders API; verified by RS per access-token profile, scope/audience, and record permissions.

**Never** send X or Y as an access token to the Orders API. A valid signature is insufficient; **purpose and audience** must match.

### Exercise 4 — Post-deployment incident

A BFF switches from `client_secret_basic` to `client_secret_post` after encountering `invalid_client`; some users can no longer exchange authorization codes for tokens. Logs are currently capturing the entire form body of token requests.

Action steps:

1. Check client registration/metadata to confirm the **allowed method**; never switch methods to work around errors.
2. Diagnose rotated/unsynced secrets, Basic encoding bugs, or proxy header stripping.
3. **Stop logging form-body secrets**, and investigate affected logs, collectors, APM, and backups.
4. If credentials were exposed, rotate/revoke per playbook and assess potential code/token abuse.
5. Fix configuration/client library and run positive/negative tests on authentication method and PKCE.
6. Alert on `invalid_client` separately from `invalid_grant`, without logging raw credentials.

### Exercise 5 — Designing anti-downgrade tests

Client `shop-bff` is registered as confidential/Basic + PKCE. Test four requests using newly issued valid codes:

~~~text
A. Basic correct + code correct + verifier correct
B. Basic missing + code correct + verifier correct
C. Basic wrong + code correct + verifier correct
D. Basic correct + code correct + verifier wrong
~~~

Expectation: **A may succeed**, **B/C issue no tokens due to client authentication**, **D issues no tokens due to PKCE**. Add a case with valid Basic yet another client's code to prove independent code/client binding.

## 21. Implementation checklist

- [ ] Clearly separated user authentication, OAuth client authentication, PKCE, access-token validation, and RS authorization.
- [ ] Every client has its own registration specifying client type, grants, auth method, redirect URIs, and allowed scopes/resources.
- [ ] Confidential clients authenticate at the token endpoint using their registered method; never fall back to `none` when credentials fail.
- [ ] Public clients contain no fake shared secrets in JavaScript/mobile binaries; use Authorization Code + PKCE per profile.
- [ ] `client_id` is treated as a public identifier, not a security credential.
- [ ] Token endpoint accepts HTTPS only with full TLS validation; never accepts client secrets in URL queries.
- [ ] Never use more than one client authentication method in a single request.
- [ ] If using `client_secret_basic`, Basic encoding/UTF-8 and form encoding comply with RFC 6749.
- [ ] If using `client_secret_post` due to provider requirements, token bodies are excluded from logs/traces.
- [ ] If using `private_key_jwt`, verify registered public keys, `iss`/`sub`/`aud`/`exp`, algorithms, and replay policy.
- [ ] If using mTLS, certificates are properly verified/mapped to clients, with safe proxy trust and key rotation.
- [ ] Codes are issued for the right client, right redirect URI, unexpired, unused, and matching PKCE verifier.
- [ ] Codes are redeemed exactly once under concurrent requests.
- [ ] AS verifies grant/consent, principal, scope, audience/resource, and token TTL before issuing tokens.
- [ ] Never use ID tokens, client assertions, or refresh tokens as Resource Server access tokens.
- [ ] RS verifies access token issuer, signature/introspection, audience, token purpose, expiry, scope, and per-resource/tenant rights.
- [ ] Client secrets/private keys are stored securely with planned rotation/revocation; never hardcoded or unnecessarily shared across clients.
- [ ] Authorization responses/callbacks bind `state`, issuer, and right token endpoint; prevent mix-up.
- [ ] Logs/traces/APM contain no codes, verifiers, secrets, assertions, authorization headers, or access/refresh tokens.
- [ ] Negative cases tested: wrong client, wrong method, missing credentials, wrong redirect, PKCE mismatch, code reuse, scope/aud escalation, bad JWT assertions, and mTLS spoofing.
- [ ] Whenever client/grant/credentials fail verification, AS **fails closed** and returns appropriate OAuth errors.

**Remember:** **Client authentication at token endpoint** is how the **Authorization Server** verifies an OAuth client, which is especially critical for confidential clients. It **differs from PKCE**, which binds the code exchanger to the initial authorization request; **differs from user authentication**, which verifies the Resource Owner; and **differs from Resource Server validation**, which validates access tokens and data permissions. A secure Authorization Code flow needs the **right client/method, code bound to client/redirect URI, valid PKCE, single-use codes, and AS-approved grant/scope/audience**. No single layer replaces the others.

### Reference standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `2.1` client types, `2.3` client authentication, `3.2.1` token endpoint client authentication, and `4.1.3` authorization code token requests.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** code verifier/challenge, S256, and code interception defense.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** PKCE, client security, anti-code-injection/mix-up, token protection.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT client assertions, `iss`/`sub`/`aud`/`exp`, and signature validation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** `tls_client_auth`, `self_signed_tls_client_auth`, and token binding.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovery of token endpoints and authentication methods.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer identification in authorization responses.
- **RFC 8252 — OAuth 2.0 for Native Apps:** native client classification and redirect URI/PKCE.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession, distinct from client authentication/PKCE.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter and audience constraints.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access JWT claims and Resource Server validation.
- **RFC 7519 — JSON Web Token (JWT):** claims structure, `iss`, `sub`, `aud`, `exp`.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm/key confusion and claims verification.
- **RFC 7662 — OAuth 2.0 Token Introspection:** status and metadata of opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens and limiting abuse upon exposure.
- **OpenID Connect Core 1.0 / OpenID Connect Discovery:** client authentication methods, ID tokens, and relationship to OAuth clients.
- **Spring Authorization Server Reference / Spring Security OAuth2 Client Reference:** `RegisteredClient`, `ClientAuthenticationMethod`, PKCE, and token endpoint configuration.
- **OWASP OAuth 2.0 Cheat Sheet / Secrets Management Cheat Sheet:** protecting client credentials, redirects, PKCE, logging, and rotation.
