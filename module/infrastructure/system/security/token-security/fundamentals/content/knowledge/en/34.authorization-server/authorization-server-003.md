# Client Authentication

## 1. Opening Scenario: Does a `client_id` String Authenticate a Client?

A company implements OAuth 2.0 for its Orders system. The Authorization Server (AS) issues access tokens to two types of applications:

- **Orders BFF** running on the company's servers, able to protect secrets/private keys.
- **Orders SPA** running inside users' browsers, whose JavaScript can be downloaded and inspected publicly.

When a client calls the token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<authorization_code>&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
client_id=orders-web
```

The AS can see that **the request claims to be from client `orders-web`**, yet has no proof that the caller actually possesses `orders-web`'s secret or key. `client_id` is an **identifier**, not a password or proof of private-key possession.

If `orders-web` is a **public client**, a request **without client authentication** may be completely valid per registration. The AS must still verify the authorization code, redirect URI, PKCE `code_verifier`, client binding, and other policies. If `orders-web` is a **confidential client** registered to require `private_key_jwt`, the request above fails to meet the requirement.

One engineer suggests putting the BFF's `client_secret` into the JavaScript bundle so the SPA "also becomes a confidential client." That is a **design flaw**: users and attackers can download and read the bundle, so a static secret embedded in a browser cannot uniquely prove application identity.

Another engineer says: "We have PKCE, so we don't need to authenticate the BFF client anymore." This is also a **misconception**: PKCE binds the **authorization code** to the party holding `code_verifier` for that transaction, whereas client authentication proves the caller is the **registered client** via a supported method. For confidential clients in the authorization code flow, both mechanisms can be used **together**.

> **Key point:** Client authentication answers: "Does this request provide AS-accepted proof that the caller is acting with the identity of the registered OAuth client?" It is **distinct from** user authentication, `client_id` identification, PKCE, and access-token validation at the Resource Server.

The **"Client authentication"** lesson belongs to the **Authorization server** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. Within the module scope, we connect client authentication to the **security token trust model and lifecycle**, JWT and opaque tokens, access/refresh tokens, OAuth 2.0/OpenID Connect, issuance, validating claims/scopes/audiences, revocation, and preventing token theft/replay.

## 2. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish OAuth **client identification, client authentication, user authentication, authorization grant**, and resource-server token validation.
2. Explain when a client is **confidential** or **public** based on its ability to keep credentials secret in its execution environment.
3. Recognize `client_secret_basic`, `client_secret_post`, `client_secret_jwt`, `private_key_jwt`, `tls_client_auth`, `self_signed_tls_client_auth`, and `none`.
4. Understand how the AS pins authentication methods to **client registration** rather than letting requests opt into a weaker method.
5. Interpret HTTP Basic for OAuth, form-urlencoded representation, TLS, and credential log-redaction practices.
6. Understand JWT **client assertions**: `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, `alg/kid` headers, signatures, and replay protection.
7. Distinguish **JWTs used for client authentication** from ID tokens, JWT access tokens, and JWT authorization grant assertions.
8. Understand OAuth **mutual TLS**, including PKI-based and self-signed certificate authentication, as well as certificate-bound access tokens.
9. Explain why **PKCE, DPoP, redirect URIs, CORS, and `client_id`** do not automatically substitute for client authentication.
10. Design an AS token endpoint with an **authentication pipeline**, grant binding, atomic state, and OAuth error handling.
11. Manage client secrets/keys: issuance, secure storage, rotation, revocation, credential compromise, and multi-tenant isolation.
12. Test impersonation, JWT assertion replay, key substitution, token/code theft, refresh-token misuse, and cross-client grant confusion.

## 3. Four OAuth Roles and Client Authentication Boundaries

OAuth 2.0 defines four roles:

| Role | Function | Relationship to Client Authentication |
| --- | --- | --- |
| **Resource Owner** | Entity capable of granting access to resources | Typically the user; **not** the OAuth client |
| **Client** | Application requesting tokens/resource access | May need to prove identity to the AS |
| **Authorization Server (AS)** | Authenticates/authorizes grants and issues tokens | Verifies client if method/endpoint requires |
| **Resource Server (RS)** | Provides protected APIs/resources | Validates access tokens/sender proofs; does not by default use the client's `client_secret` |

```mermaid
sequenceDiagram
    actor U as Resource Owner
    participant B as Browser
    participant C as OAuth Client (BFF)
    participant AS as Authorization Server
    participant RS as Orders API

    U->>B: Select login
    B->>AS: Authorization request (client_id, redirect_uri, PKCE)
    AS->>U: User authentication + consent/policy
    AS-->>B: Redirect authorization code
    B->>C: Callback with code and state
    C->>AS: POST /token + code + PKCE verifier + client authentication
    AS->>AS: Verify client and authorization code binding
    AS-->>C: Access token (+ RT/ID token per grant/profile)
    C->>RS: Authorization: Bearer AT
    RS->>RS: Validate AT, audience, scope, and resource authorization
    RS-->>C: Protected response
```

In the diagram, **user login** and **client authentication with the AS** are two separate steps. A client can authenticate successfully yet still be denied an access token if **the authorization code is invalid, scope was not granted, the grant was revoked, or the resource owner denied consent**.

## 4. Five Different Questions Easily Confused

| Question | Typical Data / Mechanism | Who Verifies? |
| --- | --- | --- |
| **Client identification:** "Which app name is the caller claiming?" | `client_id` | AS |
| **Client authentication:** "Does the caller hold proof for that client?" | Secret, private-key JWT assertion, mTLS certificate | AS |
| **User authentication:** "Who is the user?" | Login, passkey, MFA, OP session | AS/OP/IdP |
| **Authorization grant:** "Which permissions were granted under which flow?" | Authorization code, refresh token, client credentials policy | AS |
| **Access-token validation:** "What permissions does this API request carry?" | AT signature/introspection, `iss/aud/exp/scope/cnf` | RS |

### 4.1. An Authenticated Client Does Not Automatically Have Permission

Suppose client `orders-bff` authenticates successfully with its private key, yet sends:

```text
grant_type=refresh_token
refresh_token=<refresh_token_of_a_different_client>
```

The AS must **reject** because the RT is bound to a different **client/grant**, even though `orders-bff` is a legitimate confidential client.

**Client authentication is a prerequisite in many flows, not a license to request any token.**

### 4.2. `client_id` Is Public by Design

Client IDs can appear in authorization requests:

```text
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  code_challenge=<challenge>&
  code_challenge_method=S256
```

`client_id` itself cannot serve as a shared secret. A request declaring `client_id=orders-web` does not prove it is that app, just as writing a name on a form does not verify identity.

### 4.3. Every Authentication Method Is a Trust Contract

If a client registered:

```text
client_id = orders-bff
token_endpoint_auth_method = private_key_jwt
allowed_jws_algorithms = [PS256]
registered_jwks = <trusted public signing key set>
```

then a request with `client_id=orders-bff` and an invented `client_secret_post` **must not be accepted** merely because the server supports that method for other clients. Changing methods requires an authenticated, governed administrative or dynamic registration update.

## 5. Confidential vs. Public Clients: Classified by Execution Environment

OAuth 2.0 distinguishes:

- **Confidential client:** Capable of keeping client credentials confidential from the AS's perspective, or using a protected authentication method per registration.
- **Public client:** Unable to keep client credentials secret under the standard threat model of its execution environment.

### 5.1. Example Comparison

| Application | Typical Classification | Reason |
| --- | --- | --- |
| Backend web app/BFF | **Confidential** | Secrets/private keys stored server-side |
| Daemon/service-to-service | **Confidential** | Credentials reside in a managed runtime |
| Server-side batch job | **Confidential** if credentials are properly protected | Source/secrets never distributed to end users |
| Pure browser SPA | **Public** | JS code and embedded credentials are observable |
| Native mobile app installed on user devices | **Public** under the standard model | Binaries/configs can be extracted |
| Desktop CLI distributed to users | **Public** unless per-installation hardware/protected secrets trusted by AS exist | Client code/secrets can be copied |
| TV/IoT device with hardware/per-device cert registration | **Depends on deployment/profile** | May have trustworthy hardware key protection; never infer from device label alone |

**Classification does not depend solely on framework names.** A "web app" can contain both a **public frontend** and a **confidential BFF**; those are two distinct trust boundaries.

### 5.2. Why Cannot a Secret Embedded in an SPA Authenticate the Client?

```js
// WRONG: anyone downloading the JS bundle can read this value.
const clientId = "orders-spa";
const clientSecret = "my-super-secret-in-public-bundle";
```

Minifying, obfuscating, or encrypting the secret with a key also shipped in the bundle **does not make it confidential**. The AS cannot tell a legitimate user apart from an attacker who copied the exact same secret.

### 5.3. Native Apps With "One Secret for Every Installation"

If an APK/IPA embeds the same client secret on all devices, an attacker extracting it once can impersonate every installation. Some environments use **per-instance keys, hardware-backed attestation, or dynamic registration** to raise assurance; those are specialized designs with explicit threat models/key lifecycles, **not a reason to label every mobile app confidential**.

### 5.4. Public Clients Still Require Strict Controls

For public clients, the AS may accept `token_endpoint_auth_method=none`, yet must still enforce:

- Registered `client_id` and allowed grant types policy.
- Strict redirect URI matching for Authorization Code.
- **PKCE `S256`** to bind the authorization code to the code verifier where applicable.
- Single-use, short-lived authorization codes with client and redirect binding.
- RT rotation or sender-constraining per OAuth Security BCP.
- Scope/resource/audience limits.
- User authentication/consent and risk policies.
- Rate limits, telemetry, and revocation.

**No client authentication ≠ no security checks.**

## 6. Common Client Authentication Methods

| Method | Evidence | Primarily Suited For | Trade-Offs / Notes |
| --- | --- | --- | --- |
| `client_secret_basic` | Shared secret via HTTP Basic Authorization | Confidential clients | Widely supported; secret needs vault/TLS; watch header logging |
| `client_secret_post` | Shared secret in form body | Confidential clients | Restrict use if better options exist; body logging/leakage risks |
| `client_secret_jwt` | HMAC-signed JWT client assertion | Confidential clients | Shared key; JWT `aud/exp/jti` and alg validation |
| `private_key_jwt` | Asymmetric-signed JWT client assertion | Confidential clients | Registered public verification key; private key rotation/replay checks |
| `tls_client_auth` | Client certificate verified by CA/trust chain and identity binding | Confidential/mTLS profiles | Certificate PKI, TLS termination, cert lifecycle |
| `self_signed_tls_client_auth` | Client proves possession of private key for registered cert | Confidential/mTLS profiles | Client cert registration/pinning, key rotation |
| `none` | No authentication proof; `client_id` only identifies | Public clients | PKCE/grant checks still required; disallow `client_credentials` by default |

Which methods an AS supports depends on **server metadata, client registration, endpoint**, and OAuth/OIDC/profile versions. This table does not claim every AS implements all of them.

### 6.1. Secret-Based vs. Asymmetric Authentication

```text
Shared secret:
   Client and AS both know secret.
   Either holder can create valid MAC/shared-secret proof.

Asymmetric:
   Client signs with its private key.
   AS verifies using a registered public key.
   AS does not need client's private signing key.
```

Asymmetric methods reduce the need to distribute **client signing secrets** to the AS. Still, the AS must manage **registered key binding**, expiry/replay/key rotation, and never trust arbitrary keys supplied inside requests.

### 6.2. Do Not Send Multiple Methods Simultaneously

A token endpoint request must not simultaneously include:

```http
Authorization: Basic <client_credentials>
```

and:

```text
client_secret=<another_secret>
client_assertion=<jwt_assertion>
```

to let the server "try whichever method works." OAuth 2.0 restricts using **multiple authentication methods in the same request**. The AS should reject ambiguity and avoid algorithm/method downgrade fallbacks.

### 6.3. One Client, Multiple Credentials During Rotation

An AS may allow a client to hold **multiple credential versions of the same method** during an overlap period—for instance, two registered public signing keys `kid=old/new`. That is **different** from allowing a request to switch arbitrarily between `private_key_jwt` and `client_secret_post`.

## 7. `client_secret_basic` Under OAuth 2.0

**HTTP Basic authentication** uses the header:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-of-form-encoded-client-id-colon-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders.read
```

This is a **format template**, not real credentials.

### 7.1. Using Basic Differs From Sending `client_id` Directly

The AS uses `client_id` to look up the registration. The Basic header carries **proof of the shared secret**, assuming the secret has not leaked and was issued to the right client. That is why it differs from public-client requests bearing only `client_id`.

### 7.2. Encoding OAuth Client Credentials in Basic

Per RFC 6749 §2.3.1, `client_id` and `client_secret` are **separately encoded** using `application/x-www-form-urlencoded`, concatenated with `:`, and then encoded with **standard HTTP Basic Base64**, not Base64url.

```text
client_id_raw     = orders:bff
client_secret_raw = p@ss:word+1

id_encoded     = formEncode(client_id_raw)
secret_encoded = formEncode(client_secret_raw)

userpass = id_encoded + ":" + secret_encoded
Authorization = "Basic " + BASE64(UTF8(userpass))
```

If an ID/secret contains `:`, spaces, or special characters, encoding before concatenation prevents ambiguity. **Never simply code `Base64(client_id + ":" + client_secret)` assuming it is always right.**

### 7.3. Is a Secret in Basic Encrypted?

**Base64 is not encryption.** The Basic header is merely an encoding. HTTPS/TLS authenticating the AS endpoint, suppressing `Authorization` header logs, and never sending credentials across redirects/untrusted hosts are mandatory.

### 7.4. Avoid `client_secret` in URLs

Wrong:

```text
https://auth.example.com/token?client_id=orders-bff&client_secret=...
```

HTTP URI queries leak in logs, browser history, and telemetry. Use POST and the registered method.

### 7.5. A Client Secret Does Not Prove Who the User Is

A `client_credentials` request:

```text
grant_type=client_credentials
client authentication: orders-worker
scope=orders.read
```

typically issues tokens under the **client/service identity**, creating no user authentication since no user logged in. In Authorization Code flow, user authentication occurs separately at the AS/OP.

## 8. `client_secret_post`: Supported Yet Requires Caution

A confidential client can submit credentials in the form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=orders-worker&
client_secret=<client_secret>&
scope=orders.read
```

### 8.1. Operational Risks

- Request bodies may be captured by application/framework logs or APM tools.
- Form parsers/middleware often store raw payloads for debugging.
- Secrets can leak via traces/crash dumps.
- Misconfigured proxies/caches/loggers may expose request bodies.

RFC 6749 allows body credentials in certain cases, yet **discourages this method compared to HTTP Basic when Basic is usable**. The AS must enforce its own policy rather than treating this method as safer simply because headers lack the secret.

### 8.2. Do Not Confuse Form Bodies With JWT Client Assertions

The form fields:

```text
client_id=orders-worker
client_secret=<secret>
```

are shared-secret POST authentication. By contrast:

```text
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
client_assertion=<signed_JWT>
```

is a **JWT client assertion**; being sent inside a form body does not make it `client_secret_post`.

## 9. `private_key_jwt`: Asymmetric Signatures as Client Assertions

In OAuth/OIDC, a confidential client can register a **public signing key** (JWK/JWKS) with the AS and use its **private signing key** to sign a JWT client assertion whenever calling supported endpoints.

```mermaid
sequenceDiagram
    participant C as Orders BFF
    participant K as Client private-key signer/KMS
    participant AS as Authorization Server
    participant REG as Trusted client registration

    C->>K: Sign short-lived client assertion
    K-->>C: Signed JWT assertion
    C->>AS: POST /token + client_assertion
    AS->>REG: Resolve client and registered public key(s)
    REG-->>AS: Bound keys and auth method = private_key_jwt
    AS->>AS: Verify assertion signature + claims + anti-replay
    AS->>AS: Validate grant/code/RT and client binding
    AS-->>C: Token response or OAuth error
```

### 9.1. What Does a JWT Client Assertion Look Like?

Illustrative protected header:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "orders-bff-signing-2026-01"
}
```

Illustrative claims (timestamps are placeholder data):

```json
{
  "iss": "orders-bff",
  "sub": "orders-bff",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1900000000,
  "exp": 1900000060,
  "jti": "assertion-unique-9fe2"
}
```

Typical claim meanings:

| Claim | Role |
| --- | --- |
| `iss` | Assertion issuer; in this client-authentication profile, typically the **client ID** |
| `sub` | Subject; in this profile, typically the **client ID** |
| `aud` | AS/token endpoint audience per profile/registration |
| `exp` | Assertion expiration; should be short and verified by AS |
| `iat` | Assertion issuance timestamp; supports freshness policy |
| `jti` | Unique ID enabling AS assertion replay detection when required by profile/policy |
| `nbf` | "Not before" if present; must be verified by AS |
| `alg/kid` | Algorithm/key selector resolved against registered trust config |

**Never use the fake timestamps above in real tests** if they lie in the past or far future. Clients must mint assertions at current time with an appropriate clock-skew policy.

### 9.2. Sending the Assertion to the Token Endpoint

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&
scope=orders.read&
client_id=orders-bff&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=<signed_jwt>
```

When using `application/x-www-form-urlencoded`, values must be properly form-encoded; line breaks in the example are purely for readability.

### 9.3. What Must the AS Verify?

1. Client ID maps to a registration that **exists, is active, and allows `private_key_jwt`**.
2. JWT assertion conforms to the exact **JOSE profile** and allowed signing algorithms.
3. Key `kid` is selected strictly from **that client's registered public keys**, never fetched from untrusted `jku/x5u`.
4. Signature is valid under the **trusted registered key**, matching key type/use/alg.
5. `iss` and `sub` match **client identity** per RFC 7523/OIDC profile; never accept another client's assertion.
6. `aud` matches the **expected AS audience** per profile; reject assertions meant for another AS or endpoint unless allowed by registration rules.
7. `exp` is unexpired, and `iat/nbf` satisfy clock/freshness policies.
8. `jti` uniqueness/replay policy when required, scoped by issuer/client identity and acceptance window.
9. JWT **client assertion** serves **only for client authentication**; it never grants resource owner grants or scopes itself.
10. Grant-specific checks: code/PKCE/redirect, RT/client binding, allowed grants/scopes/resources.

### 9.4. `kid` Does Not Prove Client Identity

Wrong:

```text
client_assertion.header.kid = "some-key"
AS downloads attacker-provided JWK URL
AS sees valid signature under attacker key
AS treats iss=orders-bff as authenticated
```

Right: use only keys **registered by the client via a trusted channel**, bound to client ID, key IDs, algorithm allowlist, and rotation status.

### 9.5. JWT Assertions Are Not OAuth Access Tokens

A signed client assertion has the visual shape of a **three-part JWS JWT**, just like a JWT access token. However:

- A client assertion's `aud` targets the **AS/token endpoint** per profile.
- `sub` is typically **`client_id`**, not the user accessing Orders.
- It lacks access-token/ID-token semantics.
- RSs must never accept assertions as `Authorization: Bearer`.
- ASs must never accept ID tokens or JWT ATs as client assertions.

This is a classic example of **cross-JWT/token-type confusion**.

## 10. `client_secret_jwt`: JWT Assertions Signed With a Shared Secret

`client_secret_jwt` also submits a JWT client assertion, except the signature is an **HMAC/MAC using the client secret** shared with the AS.

```text
Confidential Client:
  client_id = orders-worker
  shared client secret = K
  client assertion JWS alg = HS256 (example)
  signature/MAC = HMAC(K, signing_input)

Authorization Server:
  look up registered client secret K
  verify JWS MAC
  verify iss/sub/aud/exp/jti and registered policy
```

### 10.1. How Does It Differ From `private_key_jwt`?

| Property | `client_secret_jwt` | `private_key_jwt` |
| --- | --- | --- |
| Cryptographic method | HMAC/shared secret | Asymmetric signature |
| What does AS hold? | Shared secret or equivalent verification capability | Registered public key |
| What does client hold? | Shared secret | Private signing key |
| Can AS forge a valid assertion if holding signing material? | Yes, due to shared secret | No / private key stays off the AS |
| Key rollover | Rotate shared secrets | Rotate keypairs/registered JWKS |
| JWT claim checks | Required | Required |
| JWT replay defense | Required per profile/policy | Required per profile/policy |
| JS browser suitability | Not a safe static secret | Never embed static private signing keys in JS bundles |

Using `client_secret_jwt` does not make a client secret inherently confidential just because it is wrapped in a JWT. It gains short-lived assertion/audience binding while still relying on a **client-held shared secret**.

### 10.2. Secret Entropy and Algorithm Policy

An HMAC client assertion is only secure if the secret has sufficient entropy, is properly managed, and uses an appropriate algorithm. Never choose weak secrets like `password123` or accept `alg=none`. The AS must pin `alg` to registration rather than trying every algorithm until a signature passes.

## 11. mTLS: Authenticating Clients via Certificates/Private Keys

**Mutual TLS (mTLS)** is TLS where **both server and client** perform certificate-based authentication per profile. OAuth 2.0 mTLS client authentication is specified in **RFC 8705**.

```mermaid
sequenceDiagram
    participant C as Confidential OAuth Client
    participant T as AS TLS endpoint / trusted edge
    participant AS as AS token endpoint
    C->>T: TLS handshake + client certificate proof
    T->>T: Validate certificate/key possession and trust
    T->>AS: Authenticated TLS client identity (trusted channel)
    AS->>AS: Map cert to registered client_id/auth method
    AS->>AS: Validate grant and token policy
    AS-->>C: OAuth token response
```

### 11.1. Two OAuth mTLS Methods

| Method | Trust Anchor | Core Verification |
| --- | --- | --- |
| `tls_client_auth` | PKI/trusted CA/certificate subject binding | Certificate valid under PKI and matches registered identity/SAN |
| `self_signed_tls_client_auth` | Public certificate/key registered for the client | Client proves possession of the corresponding cert's private key; cert matches registration |

Do not assume both methods share identical PKI validation rules. They differ in how **certificates bind to OAuth registrations**.

### 11.2. Distinguishing Client Authentication From Certificate-Bound ATs

RFC 8705 also defines **certificate-bound access tokens**. Two separate capabilities:

1. **mTLS client authentication at the AS**: client uses a TLS certificate so the AS authenticates the client when requesting tokens.
2. **mTLS-bound access token at the RS**: RS checks that the API caller's TLS client certificate matches the token confirmation binding (e.g., `cnf["x5t#S256"]`).

An AS may require two separate checks across two endpoints. **Authenticating the client at the AS does not automatically prove API calls to the RS present the right certificate**, and a bearer access token does not become sender-constrained merely because it was obtained over mTLS.

### 11.3. TLS Termination at a Gateway

If client TLS terminates at a gateway:

- The gateway must genuinely verify the client certificate and key-holder proof.
- The AS backend accepts verified identity only over a **trusted authenticated internal channel**.
- Strip or overwrite certificate identity headers supplied by Internet callers.
- Never treat client-supplied `X-Client-Cert` or `X-Forwarded-Client-Cert` headers as cryptographic authentication.
- Preserve end-to-end issuer/client binding across reverse proxies and load balancers.
- Handle mTLS endpoint aliases/metadata per RFC 8705 if published by the AS.

### 11.4. Certificate Rollover

Client certificates have independent expiration, revocation, and rotation lifecycles. During rotation:

- Register the new certificate/key before sending requests with it.
- Map certificate identities accurately to the owning client.
- Support short controlled overlap if policy permits.
- Never let a certificate valid for client A authenticate as client B.
- Monitor key/certificate compromise, TLS trust-chain updates, and expiry.

## 12. DPoP Is Not Client Authentication by Default

**DPoP (RFC 9449)** uses proof-of-possession of a key to bind tokens to HTTP requests.

Specifically:

- A DPoP proof can be presented at the token endpoint so the AS binds AT/RTs to that key.
- A DPoP-bound AT must be accompanied by a valid proof at the RS.
- DPoP proofs include `htm/htu/iat/jti` and additional claims such as `ath/nonce` depending on endpoint/profile.

However, **a DPoP proof self-created by a public client with a public JWK in the header does not prove the caller is a registered confidential client**. Anyone can generate a keypair and sign a fresh proof; there is no **key ↔ client registration** binding under an OAuth client auth method.

```text
DPoP:
  "I can sign with this key for this HTTP request."

Client authentication:
  "This signing/secret/certificate proof is registered and trusted
   for THIS OAuth client identity."

These statements may be combined in certain profiles,
but one does not automatically imply the other.
```

Never extract a `jwk` from a DPoP proof and treat it as a registered `private_key_jwt` public key without **trusted registration/binding**.

## 13. PKCE Is Transaction Proof, Not a Client Secret

**PKCE (RFC 7636)** protects the Authorization Code flow using `code_challenge/code_verifier`. The client creates a high-entropy verifier, sends the challenge in the authorization request, and sends the verifier at the token endpoint.

```text
Authorization request:
  client_id=C
  code_challenge=BASE64URL(SHA256(code_verifier))
  code_challenge_method=S256

Token request:
  grant_type=authorization_code
  code=C0
  client_id=C (public client, if required)
  code_verifier=original_high_entropy_verifier
```

The AS verifies code/challenge/verifier alongside client/redirect/grant bindings. PKCE proves the party exchanging the code knows the verifier **tied to that authorization request**; it **does not create a static secret authenticating the overall client identity**.

### 13.1. Confidential Clients Can Still Use PKCE

Example BFF:

```text
client_authentication = private_key_jwt
authorization_code_protection = PKCE S256

Both apply:
  client has registered private signing key
  request has code verifier for this login transaction
```

**Never drop PKCE just because a confidential client has a client secret**, especially when security BCPs/profiles require or recommend PKCE.

### 13.2. Lacking a Client Secret Does Not Mean `client_id` Alone Suffices

Authorization Code flows for public clients must enforce appropriate protections:

- Valid client registration and redirect URI.
- PKCE `S256`.
- Code expiration and single use.
- State/issuer binding for callbacks, OIDC nonce when applicable.
- Token endpoint grant binding.
- No permissive fallback to code-only exchange when PKCE is expected.

### 13.3. OAuth Client Authentication vs. OIDC User Authentication

An OIDC **ID token** proves an authentication event/user claims to a Relying Party per profile. It **must not be used in place of a client assertion to authenticate a confidential client** unless an explicit extension/trust contract states otherwise—never accept a token merely because it carries an OP signature.

## 14. At Which Endpoints Does Client Authentication Occur?

Not every Authorization Server endpoint shares the same policy.

| Endpoint | Purpose | Client Authentication / Identification |
| --- | --- | --- |
| **Authorization endpoint** `/authorize` | User/AS processes authorization request | Typically uses `client_id` to **identify**; never send client secrets through browsers |
| **Token endpoint** `/token` | Exchange code/refresh token or request token per grant | Confidential clients must authenticate via registered method; public clients use `none` + grant protections |
| **Token revocation** `/revoke` (RFC 7009) | Revoke token/grant | Confidential client auth per policy; public client identification/binding |
| **Token introspection** `/introspect` (RFC 7662) | RS/authorized caller checks token state | Endpoint **must be protected/authorized**; uses client auth or another AS-defined mechanism |
| **Pushed Authorization Request (PAR)** `/par` (RFC 9126) | Client pushes authorization parameters directly to AS | Authenticates client when applicable/required by registration/profile |
| **Device authorization endpoint** (RFC 8628) | Initiates Device Authorization Grant | Public clients may identify; confidential clients authenticate when required |
| **UserInfo** in OIDC | Supplies authenticated user claims | Typically protected by access token; **not token endpoint client authentication** |
| **JWKS/metadata endpoint** | Publishes public configuration/keys | Typically public; key trust rests on trusted issuer/config |

### 14.1. Why Not Send Client Secrets to `/authorize`?

The authorization endpoint is accessed via the **user-agent/front-channel**:

```text
Browser URL:
  https://auth.example.com/authorize?
  response_type=code&
  client_id=orders-bff&
  redirect_uri=...&
  state=...&
  code_challenge=...
```

Putting `client_secret` in the URL exposes it in browser history, proxies, logs, referrers, and developer tools. Confidential clients keep secrets on the backend and use them at appropriate back-channel endpoints.

### 14.2. Does a Resource Server Need Client Secrets?

**No.** An RS primarily validates **access tokens** using issuer trust, JWT public keys, introspection, or token proofs (DPoP/mTLS). The RS should not collect OAuth clients' `client_secret` values to "check ATs." The AS signing key used for access tokens is distinct from a **client private key** used to create `private_key_jwt`.

### 14.3. Introspection Authentication Need Not Be the "Token's Client"

An RS can authenticate using **the RS's own credentials** at the AS introspection endpoint; those credentials can differ from the OAuth client that received the token. The AS must authorize introspection callers to prevent token-existence/PII leakage.

### 14.4. Revocation and Revocation Authorization

An authenticated client must not be allowed to revoke another client's token merely by knowing the token string. The AS must enforce token ownership, client/grant binding, and RFC 7009 handling. Returning `200` for revoked/unknown tokens helps avoid confirming token existence.

## 15. Client Registration as the Source of Truth for Authentication Policy

A registration might include:

```json
{
  "client_id": "orders-bff",
  "client_type": "confidential",
  "token_endpoint_auth_method": "private_key_jwt",
  "token_endpoint_auth_signing_alg": "PS256",
  "redirect_uris": ["https://app.example.com/oauth/callback"],
  "grant_types": ["authorization_code", "refresh_token"],
  "jwks_uri": "https://app.example.com/oauth/client-jwks.json"
}
```

**Illustrative example**, not a complete schema or metadata guaranteed across every AS. Fields like `client_type` depend on the registration standard/server. Actual required fields follow the AS contract.

### 15.1. Registration Differs From Token-Supplied Claims

```text
Trusted client registration:
   method=private_key_jwt
   allowed_algs=[PS256]
   signing_key_set=<registered keys>
   allowed_grants=[authorization_code, refresh_token]

Untrusted token request:
   client_id=orders-bff
   assertion.header.alg=PS256
   assertion.header.kid=key-01
```

The AS uses the request to **select a candidate**, not let the request **alter policy**. If the JWT header says `alg=HS256` while registration allows only PS256, reject. If an untrusted `jku` points to an attacker JWKS, never swap key sets.

### 15.2. AS Discovery Metadata

OAuth Authorization Server Metadata (RFC 8414) and OIDC Discovery may publish:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/oauth2/token",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt",
    "tls_client_auth"
  ],
  "token_endpoint_auth_signing_alg_values_supported": [
    "PS256",
    "RS256"
  ]
}
```

Metadata states **which methods/algorithms the server supports**; it does not let every client arbitrarily use all of them. **Client registration** defines the specific client's method, keys, and permissions.

### 15.3. When Registration Omits the Method Field

Some registration standards define **default values** (for instance, OAuth Dynamic Client Registration specifies a default `token_endpoint_auth_method` within that standard's scope). The AS must apply the exact profile default rather than guessing methods by trying secret, JWT, mTLS, and finally `none`.

### 15.4. Public Client `none` Is an Intentional Choice

```json
{
  "client_id": "orders-spa",
  "token_endpoint_auth_method": "none",
  "grant_types": ["authorization_code", "refresh_token"],
  "redirect_uris": ["https://app.example.com/callback"]
}
```

The AS still uses `client_id` to look up registration and bind grants. **Never put a shared secret into an SPA request just to make the client "look more secure."**

## 16. Client Authentication and Authorization Code Validation

For the Authorization Code Grant, secure token exchange requires:

1. Authenticate the client **if confidential and required by method**.
2. Verify the authorization code belongs to the **exact client** to which it was issued.
3. Verify `redirect_uri` if bound in the authorization request/flow.
4. Verify PKCE `code_verifier` against the stored `code_challenge`.
5. Verify the code is **unexpired, unused, and unrevoked**.
6. Verify issuer/authorization transaction/grant state.
7. **Atomically consume the code** so two exchanges cannot both succeed.
8. Issue tokens with policy-compliant audience, scope, subject/client binding, and expiration.

### 16.1. Why Is Client Authentication Alone Insufficient Against Code Injection?

An attacker can attempt to inject a code from another transaction into a client's callback. If the AS checks only the private-key assertion without binding the code to client/redirect/PKCE, users can suffer session/account confusion.

```text
Correct boundary:
  registered client authentication
  + authorization code bound to same client
  + PKCE verifier for same authorization request
  + redirect URI / state / issuer checks
  + single-use issuance
```

### 16.2. Client A Cannot Exchange Client B's Code

```text
code C_B issued for client B
client A authenticates successfully at token endpoint
client A submits C_B
AS rejects: grant belongs to another client
```

Even if both clients belong to the same company, code grant binding must never be bypassed based on organization/tenant name.

### 16.3. Public Clients Must Also Bind Codes to Client IDs

Lacking confidential proof does not give the AS license to skip code binding. A request with `client_id=B` presenting a code issued to A must be rejected; PKCE does not make a code transferable across owners.

## 17. Client Authentication and Refresh-Token Lifecycle

A refresh token (RT) lets a client obtain new ATs, so client impersonation at the token endpoint can prolong grant abuse.

### 17.1. RTs Are Bound to a Client

An AS checks:

```text
refresh_token RT:
  grant_id = G
  client_id = orders-bff
  token_family_id = F
  subject = user-123
  allowed_scope = orders:read
  allowed_resource = orders-api
  state = ACTIVE
```

When receiving:

```text
authenticated_client_id = billing-worker
grant_type=refresh_token
refresh_token=RT
```

The AS must reject because client B does not own an RT issued to A. Being a valid confidential client confers no right to "exchange arbitrary RTs."

### 17.2. What Does a Leaked Shared Client Secret Imply?

If an attacker learns `orders-bff`'s secret:

- They can authenticate as that client at permitted endpoints if extra controls are absent.
- They could pair it with simultaneously stolen RTs/codes to mint tokens if other grant bindings/methods do not block them.
- They **do not automatically obtain every user's tokens**: corresponding codes/grants/RTs or service grants are still required.
- `client_credentials` can be abused directly if that grant is enabled for the client.

That is why **least-privilege grants/scopes, credential storage, and rotation** matter.

### 17.3. Refresh-Token Rotation Does Not Replace Client Authentication

```text
RT0 + correct confidential client authentication
  -> atomic consume RT0
  -> AT1 + RT1

RT0 reuse
  -> invalid_grant / reuse detection
  -> possible family revocation
```

The AS needs both **client identity** and **single-use RT/family state**. Verifying a JWT client assertion alone does not stop RT0 from being used twice if the rotation transaction is broken.

### 17.4. Public RTs Need Replay Protections

Public clients lack static secrets. RFC 9700 requires public-client refresh token protection via **sender-constraining or rotation** under applicable conditions. The AS binds RTs to client/grant and enforces timeouts/revocation.

## 18. Client Credentials Grant: Not User Login

OAuth `grant_type=client_credentials` uses client authentication/authorization to issue an access token for the client itself or per configured service arrangement.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

### 18.1. What Is Issued?

The access token may carry the identity/capabilities of the **service client**, e.g.:

```json
{
  "iss": "https://auth.example.com",
  "sub": "orders-batch-worker",
  "aud": "https://orders-api.example.com",
  "scope": "orders.read",
  "exp": 1900003600
}
```

Exact claims/profile depend on the AS. **Do not assume `sub` is always a real human user** in a client-credentials token; the RS must distinguish user-delegated vs. service-to-service token semantics.

### 18.2. AS Must Verify Allowed Grants

A confidential client registered solely for `authorization_code` must not send `grant_type=client_credentials` to obtain service tokens unless granted. The AS must verify the authenticated client, allowed grants/scopes/resources/audiences, tenant policy, quotas, and token lifetime.

### 18.3. Do Not Issue an RT Unless Necessary

RFC 6749 on the Client Credentials Grant states a refresh token **SHOULD NOT** be included in the response. A confidential client can re-authenticate to request an AT, so RTs usually add unnecessary risk and complexity.

## 19. Defending Against JWT Client Assertion Replay

A `private_key_jwt` assertion with a valid signature can still be copied and replayed while `exp` remains valid. **A signature proves the key holder signed the message; it does not prove the message is used only once.**

```text
T0  orders-bff signs assertion J0:
      iss=orders-bff, aud=AS, jti=abc, exp=T0+60s
T1  AS accepts J0 to authenticate the client.
T2  Attacker captures a copy of J0 and replays it.
T3  If AS only checks signature + exp, the assertion remains valid.
```

### 19.1. `jti` Scoped by Client and Issuer

Many ASs require client assertions to carry a **unique `jti`** and maintain a replay cache across the acceptance window. Specific `jti` rules depend on RFC/profile/AS policy; do not claim every client assertion in every profile follows identical rules.

Replay key logic:

```text
replay_key = HMAC(
  server_replay_key,
  lengthPrefix(as_issuer, client_id, assertion_jti)
)
```

Verify claims, signature, and key/algorithm trust **before** inserting the assertion into the cache so attackers cannot flood the cache with untrusted data.

### 19.2. Atomic Insert-If-Absent

Wrong:

```text
if not cache.exists(clientId, jti):
    issueToken()
    cache.put(clientId, jti)
```

Two AS pods can check simultaneously and both issue tokens. Right:

```text
verifySignatureAndClaims()
inserted = atomicInsertIfAbsent(replayKey, ttl)
if not inserted:
    reject("invalid_client")
validateGrantAndIssueToken()
```

Redis concept example:

```text
SET client-assertion-replay:<keyed-digest> "1" NX EX 120
```

A 120-second TTL is illustrative only; it must cover the accepted lifetime plus clock-skew margin. A Redis timeout is not `key absent` and must never result in fail-open behavior.

### 19.3. Do Not Apply Single-Use to Basic Secrets

`client_secret_basic` reuses the same secret across requests. Never block the second request merely because it uses the same secret: unlike JWT assertion `jti` or single-use refresh tokens. If a secret leaks, rotate/revoke it and manage risk rather than caching `seen:client_id`.

### 19.4. Retrying Client Assertions Differs From Retrying Grants

On a network error, a client may mint a fresh assertion per profile, yet the old authorization code or RT might **already be consumed**. Never retry blindly:

- New JWT assertion J1 may be fresh and valid.
- Authorization code C0 is single-use.
- RT rotation RT0 permits only one successful consumption.
- Client-credentials requests can issue multiple ATs if the client is authorized.

These are **different single-use boundaries**.

## 20. Client Assertion Audience and Cross-AS Confusion

A client integrates with multiple ASs:

```text
AS-A: https://auth.example.com/oauth2/token
AS-B: https://login.partner.example/oauth/token
```

AS-B must never accept a client assertion signed for AS-A merely because both trust the same public signing key.

- `aud` must contain the **exact audience specified by profile/registration**.
- Never use substring or loose prefix comparison.
- Never take expected audience from attacker-controlled `Host` or forwarded headers.
- If an AS has issuer URLs/token endpoint aliases, configure audience rules explicitly.
- Never substitute key trust for client/tenant/issuer binding checks.

**Note:** Some profiles require `aud` to be the token endpoint URL; some ASs/profiles permit the issuer identifier. Follow exact audience values per agreed profile rather than normalizing to "equivalent-looking" URLs.

## 21. Validation Pipeline at the AS Token Endpoint

```mermaid
flowchart TD
  A["POST token request over TLS"] --> B{"Valid HTTP/form shape?"}
  B -- "No" --> X["Safe OAuth error"]
  B -- "Yes" --> C["Resolve registered client"]
  C --> D{"Method matches registration?"}
  D -- "No" --> X
  D -- "Yes" --> E["Verify Basic/JWT/mTLS or explicit none"]
  E --> F{"Client active and proof valid?"}
  F -- "No" --> X
  F -- "Yes" --> G{"Grant type allowed?"}
  G -- "No" --> X
  G -- "Yes" --> H["Grant/code/RT binding + PKCE + state"]
  H --> I{"Scopes, subject, resources, expiry valid?"}
  I -- "No" --> X
  I -- "Yes" --> J["Atomic grant/code/RT state transition"]
  J --> K["Issue tokens, minimal audit"]
```

Some implementations may reorder parsing/lookup, yet **never issue tokens** before all mandatory checks succeed.

### 21.1. Input Validation

- HTTPS, POST, and `Content-Type` matching the endpoint profile.
- Limit body size, form field counts, duplicate parameters, and ambiguous credentials.
- Bound JWT assertion byte sizes, JSON depth, and algorithm allowlists.
- `kid` is purely a selector in a trusted key set, never a URL/path.
- Prevent untrusted `jku/x5u` key substitution/SSRF.
- Rate-limit repeated `invalid_client` attempts; bound key-cache/KMS timeouts.
- Atomic grant/code/refresh-token state operations.
- Token response `Cache-Control: no-store` as appropriate per OAuth.
- Redact raw secrets/assertions/tokens from logs.

### 21.2. Active Client Differs From Valid Signature

A **SUSPENDED** client, one stripped of `client_credentials`, or one using a retired signing key must be rejected even if the JWT is cryptographically valid. Similarly, a PKI-valid mTLS certificate is insufficient if its subject/key does not match the registered client.

## 22. Data Model for Client Credentials and Grant Binding

```text
ClientRegistration:
  issuer_id, client_id, tenant_id
  client_type, active_status
  token_endpoint_auth_method
  registered_secret_version(s)
  allowed_jws_algorithms, registered_public_jwks
  registered_tls_certificate_identity
  allowed_grants, scopes, audiences, resources
  redirect_uris, version

AuthorizationCode:
  code_digest, client_id, issuer_id
  redirect_uri, pkce_challenge
  grant_id, issued_at, expires_at, consumed_at

RefreshTokenFamily:
  family_id, client_id, issuer_id
  current_rt_digest, grant_id, sender_binding
  status, version, expiration

AssertionReplay:
  issuer_id, client_id, assertion_jti_keyed_digest
  accepted_until
```

This is a logical model, not the only schema. Depending on the AS, secrets may reside in a managed vault/HSM, registered public JWKs in a trusted client registry, and replay keys in a distributed cache with atomicity guarantees.

### 22.1. Never Derive Identity From an Untrusted JWT Claim

A request with:

```text
client_id=orders-bff
client_assertion.iss=billing-worker
client_assertion.sub=billing-worker
```

cannot authenticate as `orders-bff` merely because the form `client_id` says so. Assertion claims, registered keys, authenticated caller, and client ID must agree.

### 22.2. Updating `jwks_uri` Is a Security-Critical Operation

If an attacker can update a client registration to `jwks_uri=https://attacker.example/jwks`, they can mint valid assertions signed by **keys they registered without authorization**. Protect client registration management with authentication, ownership/tenant authorization, auditing, reviews, and change notifications.

## 23. Credential Lifecycle

### 23.1. Onboarding

1. Verify admin ownership of client and tenant.
2. Issue `client_id` under issuer namespace.
3. Choose method matching trust boundary; never put secrets in SPAs.
4. For shared secrets: generate high entropy via CSPRNG.
5. For private keys: client retains private key in KMS/HSM/vault; AS receives registered public key.
6. For mTLS: register certificate identity/key per RFC 8705 profile.
7. Configure least-privilege allowed grant types/scopes/audiences.
8. Set rotation/expiration and compromise-response policies.
9. Never place secrets in Git, frontend JS bundles, logs, or support tickets.
10. Audit credential creation/updates with minimal metadata.

### 23.2. Shared Secret Management

`client_secret_basic/post` can verify via properly designed server-side secret verifiers/digests. `client_secret_jwt` with HMAC requires the AS to possess corresponding key material/cryptographic verification capability: **a hash used for Basic verification is not automatically usable as an HMAC signing key**.

Never share the same shared secret across multiple clients/tenants/environments.

### 23.3. Rotation With Overlap

```text
K1 accepted
  |
Register K2 securely
  |
Deploy client nodes using K2
  |
Observe K2 success, K1 use declines
  |
Disable K1
  |
Retire/delete K1 and monitor
```

During a **key compromise** incident, emergency disabling of K1 may be required despite availability impact, alongside revoking tokens/grants per threat model.

### 23.4. Distributed Caches and Emergency Disabling

If AS node B still caches a revoked public key, attackers may keep authenticating. Require authoritative registration/key state, cache invalidation and bounded TTLs, monotonic versions, multi-region propagation security SLOs, and fail-closed behavior.

## 24. Security Pitfalls Matrix for Client Authentication

| Pitfall | Risk | Mitigation |
| --- | --- | --- |
| Treating `client_id` as a secret | Client impersonation | ID is a public identifier |
| Static secret in SPA/mobile bundle | Easily extracted | Public client PKCE or trusted per-installation mechanism |
| Confidential client downgraded to `none` | Auth bypass | Pin registration method |
| AS tries Basic→JWT→none when one fails | Authentication confusion | Reject method mismatches |
| Weak secret | Brute force | High-entropy random + rotation/rate limits |
| HTTP Basic header logged | Secret leak | Redaction at AS/gateway/proxy |
| `client_secret_post` body logged | Secret leak | Never log credential form bodies |
| `client_secret_jwt` with weak HMAC key | Forged assertion | Adequate key entropy, alg policy |
| JWT `alg=none` | Unsigned assertion | Reject |
| HS256/RS256 confusion | Attacker can forge signatures | Algorithm and key-type pinning |
| Untrusted `jku/x5u` | Key substitution/SSRF | Registered JWKS only |
| `kid` used as file path | Path/key injection | Bounded key selector |
| Assertion `aud` targets wrong AS | Cross-AS replay | Exact expected audience |
| Non-atomic `jti` replay check | Double acceptance | Atomic cache across full scope |
| mTLS cert identity from Internet header | Spoofing | Trusted TLS termination and channel |
| Any self-signed cert accepted | Fake client | Registered cert/key comparison |
| Client auth passes, grant binding skipped | Cross-client code/RT misuse | Bind code/RT to client |
| RT family revoked yet issuer still refreshes | Token issuance after logout | Authoritative family state |
| Client credentials grant issued to public client | Service impersonation | Confidential client and grant policy |
| DPoP proof treated as registered client auth | Attacker generates arbitrary keys | Explicit binding/auth method |
| PKCE treated as client secret | Confused security boundaries | PKCE transaction proof + client auth when needed |
| Secret leak addressed only by user logout | Client remains impersonated | Rotate client credential + assess grants |
| Unauthenticated credential registration updates | Key/method takeover | Admin authZ, audit, alerts |

## 25. OAuth Token Endpoint Errors

| Error | Semantics | Example |
| --- | --- | --- |
| `invalid_client` | Client authentication failed, missing, or unsupported method | Wrong Basic secret, JWT signature fail |
| `invalid_request` | Malformed request, duplicate parameters/multiple credentials | Basic + `client_secret` in same request |
| `unauthorized_client` | Client not permitted to use grant | Client Credentials Grant not granted |
| `unsupported_grant_type` | AS does not support grant type | Unknown custom grant |
| `invalid_grant` | Code/RT/grant invalid, expired, revoked, mismatched | RT belongs to another client |
| `invalid_scope` | Requested scope invalid/excessive | Out-of-bounds scope |
| `server_error`/`temporarily_unavailable` when applicable | AS/dependency outage | KMS, DB unavailable |

### 25.1. HTTP 401 and Challenges

RFC 6749 permits `invalid_client` to return HTTP 401; when the client used an HTTP `Authorization` header, the response must follow the corresponding HTTP authentication handling.

Basic example:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
WWW-Authenticate: Basic realm="oauth-token-endpoint"

{"error":"invalid_client"}
```

JWT/mTLS do not default to the same Basic challenge shown above. Avoid error bodies revealing client existence, secret prefixes, registered key details, or RT owners.

### 25.2. Distinguishing AS Errors From RS Errors

- `invalid_client`: client failed authentication at AS.
- `invalid_grant`: client may have authenticated, yet code/RT/grant is invalid.
- `invalid_token`: typically an AT error at the RS under bearer/DPoP schemes.
- `insufficient_scope`: insufficient token/API authorization.

Never turn every error into "user session expired" when in reality a service client's secret was rotated.

### 25.3. Failed KMS/Replay Cache Must Never Downgrade

If the private-key verification provider or replay cache is unavailable, the AS **must never issue tokens by skipping verification**. Return controlled service errors, alert, use retry/backoff, KMS HA, and incident policies.

## 26. Java 17: Calling the Token Endpoint With `client_secret_basic`

This example is for a **confidential backend** authorized for `client_credentials` using `client_secret_basic`. It is **not intended for browser JavaScript or mobile binaries**.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class BasicClientCredentialsClient {
    private final URI tokenEndpoint;
    private final String clientId;
    private final String clientSecret;
    private final HttpClient http;

    public BasicClientCredentialsClient(
            URI trustedTokenEndpoint,
            String clientId,
            String clientSecret) {

        if (!"https".equalsIgnoreCase(
                trustedTokenEndpoint.getScheme())) {
            throw new IllegalArgumentException("HTTPS is required");
        }
        if (clientId == null || clientId.isBlank()
                || clientSecret == null || clientSecret.isBlank()) {
            throw new IllegalArgumentException("Missing client credential");
        }

        this.tokenEndpoint = trustedTokenEndpoint;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
        this.http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private static String form(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private String basicAuthorization() {
        // OAuth RFC 6749: form-encode both components separately.
        String userpass = form(clientId) + ":" + form(clientSecret);
        return "Basic " + Base64.getEncoder().encodeToString(
                userpass.getBytes(StandardCharsets.UTF_8));
    }

    public String requestServiceToken() throws Exception {
        // Only if THIS registered client is allowed this grant/scope.
        String formBody =
                "grant_type=client_credentials&scope=orders.read";

        HttpRequest request = HttpRequest.newBuilder(tokenEndpoint)
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", basicAuthorization())
                .header("Content-Type",
                        "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        formBody, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            // Do NOT include body, Basic header or secrets in logs.
            throw new IllegalStateException(
                    "Token endpoint error, HTTP "
                    + response.statusCode());
        }

        // Demonstration: parse/validate token response using
        // a vetted OAuth client library before storing/using it.
        return response.body();
    }
}
```

### 26.1. What Does the Example Get Right?

- Never puts credentials in URLs.
- HTTP Basic uses **standard Base64** with `client_id` and `client_secret` form-encoded separately.
- Sends `POST` with form body.
- Enforces HTTPS scheme and disables redirect following.
- Never prints raw secrets/headers/token responses to logs.
- Distinguishes HTTP response status from request success.

### 26.2. Not Yet a Production Client

1. Lacks **trusted host/issuer allowlist** checks beyond the HTTPS scheme.
2. Lacks secret manager/rotation/versioning.
3. Lacks response byte limits or strict JSON token response parsing.
4. Lacks `token_type/expires_in/scope` validation or secure AT storage.
5. Lacks circuit breakers/rate-limiting/retry/backoff.
6. Lacks machine-readable handling of `invalid_client`, `unauthorized_client`, `temporarily_unavailable`.
7. Lacks service-level authorization and JWT/opaque token validation at RS.
8. Has no refresh-token state since this grant should generally not return RTs.
9. `String` holding secrets in the JVM lacks zeroization guarantees.
10. Unusable in browsers/public clients.

**In real applications, prefer a vetted OAuth client library**, secret injection from a vault, and verified endpoint discovery/configuration.

## 27. Java 17: Creating a `private_key_jwt` Client Assertion for Study

This example **illustrates JWS RS256 signing** with Java Cryptography Architecture. It is **not advice to hand-roll a JOSE library**. Both AS and client must register and accept **RS256** if chosen; many deployments use **PS256** or another registration-specified algorithm.

### 27.1. Short-Lived Assertion Signing Example

```java
import java.nio.charset.StandardCharsets;
import java.security.PrivateKey;
import java.security.Signature;
import java.time.Instant;
import java.util.Base64;
import java.util.UUID;

public final class ExamplePrivateKeyJwtAssertion {
    private ExamplePrivateKeyJwtAssertion() {}

    private static String base64url(String value) {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    public static String signForTrustedTokenEndpoint(
            PrivateKey clientPrivateSigningKey) throws Exception {

        // Trusted, fixed values for this EDUCATIONAL example.
        // Production: use a vetted JOSE/JWT library and JSON encoder.
        // Never concatenate untrusted text into JWT JSON.
        String header =
                "{\"alg\":\"RS256\","
                + "\"typ\":\"JWT\","
                + "\"kid\":\"orders-bff-signing-01\"}";

        long now = Instant.now().getEpochSecond();
        String jti = UUID.randomUUID().toString();

        String claims =
                "{\"iss\":\"orders-bff\","
                + "\"sub\":\"orders-bff\","
                + "\"aud\":\"https://auth.example.com/oauth2/token\","
                + "\"iat\":" + now + ","
                + "\"exp\":" + (now + 60) + ","
                + "\"jti\":\"" + jti + "\"}";

        String signingInput = base64url(header) + "."
                + base64url(claims);

        Signature signer = Signature.getInstance("SHA256withRSA");
        signer.initSign(clientPrivateSigningKey);
        signer.update(signingInput.getBytes(
                StandardCharsets.US_ASCII));

        String signature = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(signer.sign());

        return signingInput + "." + signature;
    }
}
```

### 27.2. Sending the JWT Assertion

Once `signForTrustedTokenEndpoint` returns a compact JWS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&
client_id=orders-bff&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=<url_form_encoded_signed_jwt>
```

If the client authenticates via `private_key_jwt`, the AS verifies the registered public key, assertion claims, audience, expiry/replay policy, and then checks whether `client_credentials` is allowed.

### 27.3. Important Limitations

- Demo uses `alg=RS256`; never permit RS256 if registration allows only PS256.
- `PrivateKey` must come from a **trusted key vault/HSM/KMS**, never embedded in source.
- Lacks general JSON serialization, key loading, JWK handling, or JOSE header validation.
- UUID v4 `jti` provides reasonable entropy for the identifier; replay store policy remains the AS's responsibility.
- `aud` is a **trusted configured URL**, never taken from caller input.
- Assertion validity is short per accepted skew/lifetime policy.
- Never use JWT client assertions **as access tokens**.
- Never log JWT assertions because within their validity window they act as **client credentials**.
- If a response is lost, generating a fresh assertion **does not** permit reusing a consumed code/RT.
- Does not implement mTLS, DPoP, OAuth token response parsing, or grant binding.

## 28. Java 17: AS Policy Abstraction for Client Authentication

One server-side structure to avoid parsers granting privileges on their own:

```java
import java.util.Set;

record RegisteredClient(
        String clientId,
        String issuerId,
        String tenantId,
        String authMethod,
        Set<String> allowedGrants,
        boolean active) {}

record AuthenticatedClient(
        String clientId,
        String issuerId,
        String tenantId,
        String authMethod) {}

interface ClientRegistrationStore {
    RegisteredClient findActiveById(
            String issuerId, String untrustedClientId);
}

interface ClientCredentialVerifier {
    // Verifies exactly the method registered for this client.
    // This is NOT a parser that trusts assertion claims.
    AuthenticatedClient authenticate(
            RegisteredClient registration,
            TokenRequestContext request);
}

interface TokenRequestContext {
    String issuerId();
    String declaredClientId();
    String requestedGrantType();

    // Other request accessors must be bounded and input-validated.
}
```

These are **architectural interfaces**; several declarations belong in separate files in real Java. Implementations must handle Basic/JWT/mTLS/`none` per registered policy, never constructing an `AuthenticatedClient` from `client_id` when confidential auth fails.

### 28.1. Grant Handler Accepts Only Policy-Authenticated/Identified Identities

```java
public final class ExampleGrantGuard {
    public void requireAllowedGrant(
            RegisteredClient registration,
            AuthenticatedClient caller,
            String grantType) {

        if (!registration.active()) {
            throw new SecurityException("Client disabled");
        }
        if (!registration.clientId().equals(caller.clientId())
                || !registration.issuerId().equals(caller.issuerId())
                || !registration.tenantId().equals(caller.tenantId())) {
            throw new SecurityException("Client identity mismatch");
        }
        if (!registration.allowedGrants().contains(grantType)) {
            throw new SecurityException("Grant not allowed");
        }
    }
}
```

**Insufficient to issue tokens:** still requires code/RT verification, PKCE, client/grant bindings, scopes/resources, atomic transitions, signing/access token generation, logging, and error mapping.

### 28.2. Avoid "One Validator for Every JWT"

Do not:

```text
parseJwt(client_assertion)
  -> claims.get("sub")
  -> assume authenticated
```

Better:

```text
ClientAssertionValidator:
  verify signing key from registered client
  verify iss/sub/aud/time/alg/jti/replay
  return AuthenticatedClient

AccessTokenValidator at RS:
  verify AS-issued AT for RS audience/scope/token type

IdTokenValidator at RP:
  verify OP-issued ID token/nonce/authentication transaction
```

A validly signed JWT must still never be used in the wrong role.

## 29. Distributed Consistency: Multiple AS Nodes and Key Caches

### 29.1. JWT Assertion Replay Cache

If the replay cache lives only inside a pod:

```text
AS pod A: assertion J0 jti=abc -> first seen -> accept
AS pod B: assertion J0 jti=abc -> first seen -> accept
```

Both instances allow it through. If the security requirement is cluster-wide single-use client assertions, use a shared atomic store, guaranteed deterministic routing, or consistent coordination.

### 29.2. Key Revocation and Cache Versions

```text
T0 K1 is a registered public verification key
T1 Compromise reported; K1 disabled at registration store
T2 AS Pod A reads new status K1 DISABLED
T3 AS Pod B uses stale K1 ACTIVE cache for 10 minutes
```

AS-B can be impersonated during the stale cache window without invalidation/SLOs. Emergency disable designs must include:

- Monotonic registration versions.
- Trusted key-store propagation.
- Short bounded cache TTLs or push invalidation.
- Node startup/refresh behavior.
- Alerts when signed assertions use retired keys.
- Fail-closed behavior if key status cannot be verified per threat model.

### 29.3. KMS/HSM Availability

If the AS verifies JWTs with cached public keys, it may not need an HSM to sign client assertions on the AS; the **client signer** typically needs KMS/HSM private keys. However, the AS may use HSM/KMS for secret MAC verification or issuing access/ID tokens.

Distinguish outages:

- Client private-key signer down → client cannot mint new assertions.
- AS registered JWKS/key store down → AS cannot verify new registrations or update key trust.
- AS token signer down → client may authenticate yet AS cannot issue ATs.
- AS replay store down → cannot guarantee assertion anti-replay per policy.

**Never relax client authentication merely because of a dependency outage.**

### 29.4. Global Issuer/Client Namespacing

Two AS issuers sharing `client_id="orders-bff"` do not automatically share registrations/keys. Every cache/policy must key by **`(issuer, client_id)`** or an internal unique identifier, never `client_id` alone across tenants/issuers.

## 30. Multi-Tenant and Service-to-Service Permissions

An enterprise has:

```text
Issuer Corp-AS
  Tenant Alpha
    orders-worker
    billing-worker
  Tenant Beta
    orders-worker

Partner Issuer
  orders-worker
```

A request with `client_id=orders-worker` does not uniquely identify a tenant/issuer if the AS architecture permits duplicate names. The AS must determine trust context from **endpoint/issuer registration and authenticated proof**, never from an attacker-supplied `tenant_id`.

### 30.1. Never Grant Scopes Merely Because the Client Authenticated

```text
Client Alpha orders-worker:
  allowed_scopes = orders:read
  requested_scope = invoices:write
```

The AS must deny/downscope per contract. **Authenticated identity ≠ allowed privileges.**

### 30.2. Service Access Tokens Are Not User Delegation

A client-credentials token representing a service identity does not mean user U consented to reading U's account. Resource-level policies must govern:

- Which endpoints can the service client call?
- Are there tenant/environment restrictions?
- Is there an actual resource-owner subject/delegation?
- Can it act on behalf of a user, or is it app-only?
- Are audits/approvals needed for sensitive operations?

### 30.3. Preventing Confused Deputy Across Downstream Services

If BFF A receives an AT for Orders API, never forward that same token to Payments API when `aud` mismatches. The AS must issue **audience/resource-specific ATs**; RSs always verify token issuer/audience/type/authorization.

Client authentication at the AS only proves the caller per client registration; it does not replace RS authorization.

## 31. Incident Scenarios and Response

### 31.1. Confidential Client Secret Appears in CI Logs

**Context:** The `orders-bff` deployment pipeline prints `client_secret` in build logs. Someone with log access copies the secret.

**Response:**

1. Remove log exposure, restrict access and retention.
2. Identify the client/environment/tenant using the secret.
3. Register credential K2, deploy replacing K1, or revoke K1 immediately per risk.
4. Check token endpoint audits for client impersonation.
5. Assess tokens/grants issued during the exposure window.
6. Revoke suspicious tokens/grants and rotate additional credentials if exposed.
7. Confirm no secrets exist in frontend bundles, screenshots, or tickets.
8. Do not merely ask users to log out to "clear the client secret."

### 31.2. Attacker Registers Their Own Public Key for Another Client

**Context:** The client registration update API lacks authorization. An attacker changes `orders-bff`'s `jwks_uri` to their own origin, then signs `private_key_jwt` assertions with their own key.

**Analysis:** JWT signature verification succeeds because **registration trust was altered without authorization**. The bug lies in **client registration management authorization**, not the JWT algorithm.

**Defense:** RBAC/ABAC on client registrations, approvals/logging, key-change notifications, allowlisted HTTPS key URLs, and emergency rollback.

### 31.3. Client Assertion Captured and Replayed

**Context:** An API gateway logs `client_assertion`. The assertion remains valid for 90 seconds; an attacker replays that JWT.

**Defense:** Redact credential form fields, short assertion lifetimes, exact `aud`, registered signature keys, `jti` uniqueness/replay cache when required by policy, atomic cross-node store, and rate limits.

**Note:** If the token request uses `client_credentials`, an attacker can reuse a still-valid assertion to obtain ATs unless the AS enforces appropriate replay defenses.

### 31.4. mTLS Proxy Trusts Forged Header

**Context:** The AS backend reads `X-Client-Cert-Subject` from the network; the gateway fails to strip caller-supplied headers. An attacker sends a forged header matching `billing-worker`'s cert.

**Bug:** An HTTP header does not prove private-key possession. Only trusted TLS termination performing authN may attach client certificate identity over an internal authenticated channel; backends must never trust Internet-supplied identities.

### 31.5. Public SPA Forced to Send a Client Secret

**Context:** A legacy AS demands `client_secret_post` for an SPA. The team hardcodes the secret in JS.

**Assessment:** There is no real confidential proof; attackers can extract the secret. Register a public client `none` with Authorization Code + PKCE, or move token exchange to a confidential BFF. Minification/obfuscation will not fix it.

### 31.6. Rotation Causes Outage for Service Clients

**Context:** The AS retires K1 immediately upon publishing K2, yet one pod of `orders-worker` is still using K1.

**Remediation:** Key overlap rollout policy; verify all pods/regions have switched; monotonic registered versions; monitor `invalid_client`; maintain emergency disable for compromises. Never enable anonymous grants to mask outages.

## 32. Client Authentication Security Test Matrix

Assume issuer `https://auth.example.com` with token endpoint `https://auth.example.com/oauth2/token`. Confidential client `orders-bff` uses `private_key_jwt`, service client `orders-worker` uses `client_secret_basic`; `orders-spa` is a public client using `none` + Authorization Code + PKCE. JWT-secret and mTLS cases use dedicated test clients when the AS supports those methods.

The AS maintains trusted registrations, allowed grants/scopes, RT family state, a JWT assertion replay store, and multiple token endpoint nodes; the RS verifies access-token issuer/audience/type/scope/resource permissions. **Use only test credentials/tokens in authorized environments.** If an AS does not implement a method, the right behavior is rejection—never enable a method just for a test.

### 32.1. Client Identification and Registration

| # | Test Case | Expected Outcome |
| --- | --- | --- |
| 1 | Confidential client sends only `client_id` | Not treated as authenticated client |
| 2 | Public SPA `none` sends valid `client_id` | Proceeds only to grant/PKCE checks |
| 3 | SPA bundle contains static `client_secret` | Security review flags secret as non-confidential |
| 4 | Native app across all installs shares one client secret | Client proof is untrustworthy |
| 5 | BFF with registered private key | Client auth succeeds when assertion/claims valid |
| 6 | SUSPENDED client signs valid assertion | AS rejects |
| 7 | Client A uses B's `client_id` with A's secret | AS rejects |
| 8 | Client changes tenant via body parameter | AS ignores untrusted tenant claim |
| 9 | Issuer A/B share same `client_id` | Registration lookup isolated by issuer |
| 10 | Registered `private_key_jwt` yet sends Basic | Rejects method mismatch |
| 11 | Registered `client_secret_basic` yet sends `none` | Rejects downgrade |
| 12 | Two client authentication methods in one request | Rejects ambiguity |
| 13 | Duplicate `client_id` form params | Strict parser rejects |
| 14 | Client requests scope exceeding registration | Never grants out-of-bounds scope |
| 15 | Client requests grant outside registration | `unauthorized_client` per policy |
| 16 | Unauthorized API call modifies client JWKS URL | Rejects registration takeover |
| 17 | Authorized admin updates method/keys | AuthZ and audit pass |
| 18 | Client secret in authorization front-channel URL | Security test flags leak |
| 19 | Client ID in authorization URL | Not flagged as secret leak |
| 20 | Two clients share same key ID string | Key lookup scoped per client |

### 32.2. Basic and `client_secret_post`

| # | Test Case | Expected Outcome |
| --- | --- | --- |
| 21 | Valid Basic header and TLS | Client authentication succeeds |
| 22 | Wrong Basic secret | `invalid_client` |
| 23 | Missing Basic credential on confidential method | `invalid_client` |
| 24 | Basic uses Base64url instead of standard Base64 | Handled strictly per HTTP Basic standard |
| 25 | Client ID contains colon | Form-encode ID before colon concatenation |
| 26 | Secret contains space/plus/colon | Form-encode secret properly |
| 27 | Secret in URI query | Security test fails |
| 28 | Token endpoint without HTTPS | Rejected |
| 29 | Proxy logs raw `Authorization` | Redaction test fails |
| 30 | Client secret appears in error | Privacy test fails |
| 31 | `client_secret_post` matching registered method | Verifies secret and grant |
| 32 | `client_secret_post` when only Basic allowed | Rejects method mismatch |
| 33 | Duplicate `client_secret` body fields | Rejects ambiguity |
| 34 | Basic and body `client_secret` in same request | Rejects multiple methods |
| 35 | Weak secret like `password123` | Policy rejects |
| 36 | Retired K1 still sent | AS rejects after cutoff |
| 37 | K2 active during overlap | AS accepts per registration |
| 38 | Vault unavailable | Never falls back to hardcoded secret |
| 39 | Two requests reuse same Basic secret | Allowed; not a single-use secret |
| 40 | HTTP 401 Basic challenge | `WWW-Authenticate` per RFC 6749 |

### 32.3. JWT Client Assertions, Signatures, and Replay

| # | Test Case | Expected Outcome |
| --- | --- | --- |
| 41 | `private_key_jwt` matching registered public key | Signature passes prior to grant checks |
| 42 | JWT assertion invalid signature | `invalid_client` |
| 43 | JWT `iss` differs from client ID | Reject |
| 44 | JWT `sub` differs from client ID | Reject |
| 45 | JWT `aud` targets different AS | Reject cross-AS replay |
| 46 | JWT `aud` matches prefix only | Reject |
| 47 | JWT `exp` expired | Reject |
| 48 | JWT `nbf` in future beyond skew | Reject |
| 49 | JWT `iat` too old per policy | Reject |
| 50 | JWT `alg=none` | Reject unsigned assertion |
| 51 | Registered PS256 yet assertion uses HS256 | Reject algorithm downgrade |
| 52 | RSA public bytes used as HMAC secret | Reject key-type confusion |
| 53 | Header `jku` points to attacker JWKS | Never trust unregistered key URL |
| 54 | Header `x5u` points to cloud metadata | Block SSRF/untrusted source |
| 55 | Header `kid` is a filesystem path | Never load files from `kid` |
| 56 | Retired registered key signs JWT | Reject per key retirement |
| 57 | Same `jti` assertion submitted twice | Replay gate rejects when required by policy |
| 58 | Same `jti` concurrently across two AS pods | One atomic registration succeeds |
| 59 | Replay cache outage | Fails closed when mandatory |
| 60 | `client_secret_jwt` uses another client's HMAC key | Reject |

### 32.4. mTLS, PKCE, DPoP, and Public Clients

| # | Test Case | Expected Outcome |
| --- | --- | --- |
| 61 | `tls_client_auth` cert PKI valid and matching SAN | AS authenticates exact client |
| 62 | CA-trusted cert with subject mismatch | Reject |
| 63 | `self_signed_tls_client_auth` registered cert | AS verifies proof/key registration |
| 64 | Unregistered self-signed cert | Reject |
| 65 | Client cert expired/revoked | Reject per certificate policy |
| 66 | Forged `X-Client-Cert` from Internet | Backend ignores header |
| 67 | Gateway fails to strip spoofed cert header | Security test fails |
| 68 | mTLS private key mismatches certificate | TLS auth fails |
| 69 | Client A certificate with `client_id` B | Reject |
| 70 | mTLS cert rotation with overlap | AS enforces registered cert status |
| 71 | mTLS-bound AT used with wrong certificate at RS | RS rejects proof binding |
| 72 | AS mTLS auth yet bearer AT not cert-bound | Do not assume AT is sender-constrained |
| 73 | Public SPA uses Code + PKCE `S256` | Can exchange code if code/client bindings match |
| 74 | Public SPA omits PKCE when required | AS rejects |
| 75 | Wrong PKCE verifier | `invalid_grant` per profile |
| 76 | Confidential BFF auth valid yet PKCE wrong | Reject grant |
| 77 | New DPoP key unregistered as client auth | Not treated as `private_key_jwt` |
| 78 | DPoP public request with valid proof | Can sender-bind token; does not become confidential |
| 79 | SPA has `client_secret` despite PKCE | Secret remains public |
| 80 | Device authorization public client | Client identification and policy, no static secret |

### 32.5. Grant/Client Binding and Token Validation

| # | Test Case | Expected Outcome |
| --- | --- | --- |
| 81 | Valid client auth and valid client code | Still requires PKCE/redirect/one-use checks |
| 82 | Client A auth valid yet submits client B code | Reject |
| 83 | Expired code despite valid client auth | Reject |
| 84 | Two requests submit same authorization code | Only one atomic consume succeeds |
| 85 | Redirect URI mismatches code binding | Reject |
| 86 | PKCE mismatches issued code | Reject |
| 87 | OIDC callback `state` invalid | RP does not establish login session |
| 88 | Client A uses client B's RT | AS rejects |
| 89 | REVOKED RT family despite valid token signature | AS rejects |
| 90 | Two parallel RT0 refreshes | At most one rotation succeeds |
| 91 | Consumed RT0 re-presented | Reuse detection |
| 92 | Fresh JWT assertion with old RT | Does not mint second successor |
| 93 | Client Credentials Grant missing from allowed grants | Reject |
| 94 | Client Credentials AT represents service | Do not assume subject is a human user |
| 95 | Public client `none` requests `client_credentials` | Reject |
| 96 | Client Credentials Grant returns RT without justification | Flag SHOULD NOT violation |
| 97 | JWT client assertion sent to RS as bearer | RS rejects token type |
| 98 | OIDC ID token used as client assertion | AS rejects |
| 99 | AT signature valid yet `aud` wrong | RS rejects |
| 100 | AT valid scope yet object belongs to another tenant | RS rejects business authorization |

### 32.6. Distributed Operations, Errors, and Incidents

| # | Test Case | Expected Outcome |
| --- | --- | --- |
| 101 | AS pod B caches retired K1 | Test detects key-revocation SLO breach |
| 102 | Phased key rotation K1 to K2 | New credential works, old retired |
| 103 | Client registration SUSPENDED | Reject even if credential verifies |
| 104 | Token signing KMS outage | Never issues ATs or downgrades auth |
| 105 | Assertion replay store outage | Fails closed when mandatory |
| 106 | Unverified JWT floods replay cache | Verify before registering in replay store |
| 107 | Repeated `invalid_client` attempts | Rate limits and abuse telemetry |
| 108 | Error response leaks secret prefix | Security test fails |
| 109 | Error response leaks RT owner | Privacy test fails |
| 110 | Wrong grant mapped as "invalid client" in audit | Diagnostic policy distinguishes internally |
| 111 | Huge JWT/assertion | Bounded parser rejects |
| 112 | Client Credentials retry after timeout | Re-authenticates; never bypasses grant policy |
| 113 | Consumed authorization code retried | Rejects despite new assertion |
| 114 | Consumed RT retried after rotation | Does not bypass reuse detection |
| 115 | Revocation endpoint lacks confidential client auth | Rejects per RFC 7009 policy |
| 116 | Introspection caller lacks permissions | Discloses no token activity |
| 117 | CI logs contain client secret | Incident response/rotation |
| 118 | Attacker changes JWKS registration without permission | Registry authZ blocks |
| 119 | Shared cache merges client IDs across issuers | Namespace with issuer/tenant |
| 120 | Audit contains raw client JWT assertion | Redaction test fails |

### 32.7. End-to-End Integration Tests

A thorough test suite should run across multiple AS nodes, reverse proxies, and client runtimes rather than mocking a single validator:

```text
Phase A — confidential client
  Register orders-bff with private_key_jwt and a trusted public JWK.
  Sign a short-lived JWT client assertion using its private key.
  POST /token with assertion, authorization code and PKCE verifier.
  Verify signature/iss/sub/aud/exp plus code/client/redirect/PKCE.

Phase B — public client
  Register orders-spa with token_endpoint_auth_method=none.
  Use Authorization Code + PKCE S256 and correct redirect URI.
  Confirm valid flow works without shared secret.
  Confirm client_credentials is rejected for public client.

Phase C — client impersonation and replay
  Replay exact client JWT assertion concurrently across AS nodes.
  Assert replay policy prevents duplicate when required.
  Send assertion with wrong AS audience or unregistered key.
  Attempt jku/kid key injection and method downgrade.

Phase D — authorization grants
  Exchange code belonging to another client: reject.
  Refresh using RT owned by another client: reject.
  Rotate same RT twice concurrently: only one succeeds.
  Revoke grant during refresh: no successor after revoke cutoff.

Phase E — credential rotation and outages
  Rotate Basic secret, JWT signing key and mTLS cert in staging.
  Verify all AS nodes see new/retired credential status.
  Simulate registration store, replay cache and KMS outages.
  Verify no fail-open or fallback to method=none.

Phase F — gateway and observability
  Validate TLS and mTLS termination identity propagation.
  Inject spoofed certificate headers from untrusted origin.
  Inspect proxy/BFF/AS/APM logs for credential leakage.
  Verify invalid_client errors avoid client existence/PII disclosure.
```

**Core invariants to assert:** (1) only the exact registered client method is accepted; (2) client authentication never skips grant bindings; (3) token issuance after code/RT state transitions is atomic; (4) disabled/compromised keys cease being accepted within the revocation SLO; (5) raw secrets/assertions never appear in logs.

## 33. Pre-Production Checklist for the Authorization Server

1. **Client classification:** Public/confidential assigned based on runtime and credential protection capability?
2. **Client ID:** `client_id` treated strictly as an identifier, never a secret?
3. **Registration:** Every client defines method, grant types, scopes, audiences, issuer/tenant, and active status?
4. **Method pinning:** AS never downgrades from a failed method to `none` or another method?
5. **Single mechanism:** Token requests rejected if carrying multiple client authentication methods?
6. **HTTP Basic:** ID/secret form-encoded separately, standard Base64, over HTTPS?
7. **Client secret:** Generated with sufficient entropy, stored in vault, absent from Git/CI logs?
8. **Public clients:** No static client secrets hardcoded in SPAs/native apps?
9. **Public flow:** Authorization Code + PKCE, code/redirect/client binding, and state/issuer validation?
10. **JWT assertion:** `client_assertion_type`, JWT structure, and claims follow exact profile?
11. **JWT trust:** Key `alg/kty/kid/use` belong to registered client, never fetching attacker `jku/x5u`?
12. **JWT claims:** `iss/sub/aud/exp/iat/nbf` match registration/time/audience profile?
13. **JWT replay:** `jti` uniqueness and distributed atomic cache when required by AS?
14. **HMAC:** `client_secret_jwt` uses high-entropy shared key and allowlisted algorithm?
15. **Asymmetric:** `private_key_jwt` private key kept secret by client; public key registered/trusted?
16. **mTLS:** `tls_client_auth/self_signed_tls_client_auth` mapped accurately to certificate identities?
17. **TLS gateway:** Certificate identity headers from Internet stripped; backend trusts only authenticated channel?
18. **mTLS-bound AT:** RS verifies certificate binding if AT follows sender-constrained profile?
19. **DPoP:** Public DPoP proofs never confused with registered confidential client authentication?
20. **User separation:** Client authentication never mistaken for user login/consent?
21. **Code exchange:** Code belongs to authenticated/identified client with matching PKCE and redirect binding?
22. **Code atomicity:** Authorization code exchanges succeed at most once across all AS nodes?
23. **RT binding:** RT belongs to client/grant/family with expiry/revocation/rotation/sender binding verified?
24. **RT atomicity:** Concurrent refreshes yield at most one valid successor?
25. **Grant policy:** Client credentials restricted to authorized confidential clients; no RTs issued by default?
26. **Scope/resource:** Client auth never grants elevated scopes or access to arbitrary audiences?
27. **Token type:** Client assertions, access tokens, ID tokens, and refresh tokens never confused?
28. **RS validation:** RS checks issuer, audience, type, scope, and current object-level authorization?
29. **Registration API:** Updates to JWKS, secrets, and auth methods require admin authZ, audits, and rollback?
30. **Key lifecycle:** K1→K2 overlap/retirement tested across all nodes/regions?
31. **Emergency revoke:** Compromised secrets/keys/certs disabled with cache invalidation meeting SLO?
32. **Data isolation:** Key caches and policies isolated by `(issuer, client ID, tenant)`?
33. **Secret redaction:** `Authorization`, `client_secret`, `client_assertion`, and private keys absent from logs?
34. **Error mapping:** `invalid_client/invalid_request/invalid_grant/unauthorized_client` properly distinguished?
35. **No enumeration:** Public errors never reveal client existence, secret prefixes, or grant owners?
36. **Rate limits:** Brute-force and assertion-flood attempts throttled without unnecessary availability loss?
37. **Fail closed:** KMS, key store, and replay cache outages never weaken authentication?
38. **Audit:** Security events record client refs/method/version/outcome without raw secrets?
39. **Compliance:** Methods/profiles checked against RFC 6749, 7523, 8414, 8705, and OIDC deployment if used?
40. **Testing:** 120-case matrix and integration tests executed across multiple AS nodes/gateways?

## 34. Summary

**Client authentication** is the mechanism by which an Authorization Server verifies that a caller is acting with the identity of a registered OAuth client using a **method and credential trusted by the AS**. `client_id` is a public identifier, **not authentication proof**.

A **confidential client** can be required to use `client_secret_basic`, `client_secret_post`, `client_secret_jwt`, `private_key_jwt`, or OAuth mTLS per registration. A **public client** such as a pure SPA or typical native app cannot guard a static secret in its bundle; it may register `none` and must still adhere to PKCE, client/code bindings, replay/refresh-token rotation, and grant policies.

Most importantly, keep four control layers separate:

- **Client authentication:** does the secret, JWT assertion, or mTLS proof belong to the exact registered client?
- **Grant validation:** does the authorization code/RT/grant belong to that client, remain unexpired, unused, unrevoked, and pass PKCE binding?
- **Token issuance/validation:** are AT/ID tokens issued and verified for the right issuer, audience, purpose, scope, sender binding, and expiration?
- **Resource authorization:** does the user/client have permission for the specific resource, tenant, and business operation?

PKCE binds the authorization transaction; DPoP/mTLS sender constraints mitigate replay per profile; JWT client assertions prove possession of a key/secret and require audience/freshness/replay validation. **No single mechanism replaces all the others.**

A reliably operated AS **pins client authentication methods, validates registered keys/algs/audiences, binds codes/RTs to clients, maintains atomic state, protects secrets, rotates keys, and refuses to fail open**. This is the foundation for secure OAuth 2.0/OIDC token systems.

## Standards for Further Study

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client types, client authentication, token endpoint, authorization code and client-credentials grants.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth grants, refresh token rotation/sender binding, code interception, and client security.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT assertion issuer/subject/audience/signature and client auth.
- **RFC 7521 — Assertion Framework for OAuth 2.0 Client Authentication and Authorization Grants:** extension framework for OAuth assertions.
- **RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol:** registering OAuth clients and authentication metadata.
- **RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol:** protecting updates to client registrations/credentials.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovery, issuer, token endpoint, and supported auth methods/algorithms.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client certificate auth and token confirmation binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** per-request key proof and sender-constrained token semantics.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** code verifier/challenge, distinct from client secrets.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests:** PAR endpoint and applicable client authentication.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** public/confidential clients in device flows.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation endpoint and client handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protecting the introspection endpoint and token-active data.
- **RFC 7515 — JSON Web Signature (JWS):** protected headers, signatures/MACs, key selection.
- **RFC 7517 — JSON Web Key (JWK):** registered public keys, `kid`, and JWKS.
- **RFC 7519 — JSON Web Token (JWT):** `iss/sub/aud/exp/iat/nbf/jti` claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm/key confusion, type substitution, strict validation.
- **OpenID Connect Core 1.0 — Client Authentication:** `client_secret_jwt/private_key_jwt` and distinguishing ID tokens.
- **OpenID Connect Discovery 1.0 / Dynamic Client Registration 1.0:** issuer metadata, token endpoint auth methods, and registered client keys.
- **OWASP OAuth2 Cheat Sheet / Secrets Management Cheat Sheet / REST Security Cheat Sheet:** credential storage, transport security, OAuth client controls, and logging.
