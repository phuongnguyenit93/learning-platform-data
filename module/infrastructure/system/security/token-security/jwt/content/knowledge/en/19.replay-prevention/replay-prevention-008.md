# DPoP and mTLS in Profiles Supporting Token Binding

## 1. Why Bind Tokens to the Sender?

Bearer-style access tokens have an important characteristic: any party holding the token string can attempt to use it at a resource server, provided the token remains valid and the request meets other conditions. If the token is exposed in logs, memory, browsers, devices, or transit, an attacker can replay the token from another client.

Example:

~~~text
1. Legitimate client receives access token A1.
2. A1 is copied from a storage location or log.
3. Attacker sends A1 to the API from their own device.
4. The API only verifies signature, issuer, audience, and exp.
5. The API accepts A1 because it does not know whether the current sender is the client that received the token.
~~~

TLS protects data in transit over a single connection, yet a bearer token itself can still be reused if stolen at an endpoint, in logs, or from storage. One way to reduce this risk is **sender-constrained tokens**: the token is bound to a client key or certificate. When using the token, the client must prove possession of the corresponding key.

Two common OAuth mechanisms supporting this model are:

- **DPoP (Demonstrating Proof of Possession):** the client signs a proof JWT for each request using an asymmetric key; the token is bound to the public key's thumbprint.
- **mTLS certificate-bound access token:** the access token is bound to a client certificate; the resource server verifies whether the certificate used on the TLS connection matches the token.

Core principle:

> **Sender constraints make mere token possession insufficient: the client must also prove possession of the key or certificate attached to the token.**

This article falls within general OAuth 2.0, JWT, and anti-replay Security. DPoP and mTLS can apply to various types of access tokens; tokens may be JWT or opaque depending on the profile. The content is independent of any specific programming language or framework.

## 2. Bearer Tokens and Sender-Constrained Tokens

### 2.1. Bearer Tokens

With a bearer token, the client typically sends:

~~~http
GET /accounts/ACC-100 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

The resource server checks the token and determines permissions. If an attacker obtains the token, they can send the exact same token from another device.

### 2.2. Sender-Constrained Tokens

With a sender-constrained token, the Authorization Server attaches the token to a cryptographic credential of the client:

~~~text
Access token T
    |
    +---- bound to public key/certificate K

Request:
    access token T
    + proof of possession of K
~~~

The resource server verifies both the token and the proof of possession. An isolated stolen token copy is not enough to pass this check.

### 2.3. Sender Constraints Do Not Replace Authorization

Binding a token to a key only answers the question "does the request prove possession of the key attached to the token?". The API must still verify:

- Token signature or active status.
- Issuer and audience.
- Expiration and token profile.
- Scopes or permissions.
- Tenant, owner, and permissions on the specific object.
- Business state of the resource.

A client holding the right key can still send a request to read a resource the user is not authorized to read. Sender constraints prevent token reuse by parties lacking the key; they do not automatically grant access rights.

## 3. How Does DPoP Work?

DPoP is an application-layer proof-of-possession mechanism defined in RFC 9449. The client generates an asymmetric key pair and uses the private key to sign a JWT proof for the request. The public key is placed in the proof's JOSE header so the server can verify the signature.

When issuing an access token, the Authorization Server binds the token to the public key's thumbprint. When calling the resource server, the client sends the access token alongside a fresh DPoP proof. The resource server checks the proof and confirms the public key inside the proof is the exact key bound to the token.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Generate key pair Kpriv/Kpub
    C->>AS: Token request + DPoP proof signed with Kpriv
    AS->>AS: Verify proof and client/grant
    AS->>AS: Compute JWK thumbprint of Kpub
    AS-->>C: Access token with cnf.jkt + token_type DPoP
    C->>C: Create fresh proof for each API request
    C->>RS: Authorization: DPoP token + DPoP proof
    RS->>RS: Verify proof, ath, htm, htu, iat, jti
    RS->>RS: Match thumbprint against cnf.jkt
    RS-->>C: Result if token and authorization policy are valid
~~~

### 3.1. DPoP Key Pair

The client holds the private key and publishes the public key in the proof. DPoP uses asymmetric signing algorithms; never use a shared HMAC secret as a joint proof key between client and server.

The public key must be represented as a JWK. Private key material must not be included in the proof.

Illustrative header example:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "public-x-coordinate",
    "y": "public-y-coordinate"
  }
}
~~~

This is illustrative data, not a real signed proof JWT. `typ` identifies a DPoP proof; `alg` is a supported asymmetric algorithm; `jwk` holds the public key used to verify the signature.

### 3.2. Access Token Bound to the Public Key

The Authorization Server computes the JWK thumbprint per RFC 7638 and embeds that value into the access token's `cnf.jkt` confirmation claim.

Illustrative access token payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/accounts",
  "exp": 1900003600,
  "scope": "account:read",
  "cnf": {
    "jkt": "base64url-jwk-thumbprint"
  }
}
~~~

`cnf.jkt` is the thumbprint of the public key used to sign the DPoP proof. It binds the access token to that key pair. With opaque access tokens, the resource server can obtain `cnf` details via introspection or an equivalent verification mechanism.

### 3.3. A Thumbprint Is Not an Arbitrary Fingerprint

The JWK thumbprint must be computed per the RFC 7638 standard rules over the required public key members for that key type. Do not hash raw JWK JSON in an arbitrary byte order, because property ordering or extraneous fields can change the output.

The Authorization Server and resource server must apply identical thumbprint rules. If they compute differently, legitimate clients may be rejected or tokens bound to the wrong key.

## 4. Structure of a DPoP Proof JWT

A DPoP proof is a JWT signed by the client for a specific HTTP request. The proof is not an access token and does not replace an access token.

A proof for a request to a resource server might have the payload:

~~~json
{
  "jti": "proof-id-unique-9281",
  "htm": "GET",
  "htu": "https://api.example.test/accounts/ACC-100",
  "iat": 1900000100,
  "ath": "base64url-sha256-of-access-token",
  "nonce": "server-issued-nonce"
}
~~~

Key claims:

| Claim | Meaning |
| --- | --- |
| `jti` | Unique identifier of the proof to assist replay detection. |
| `htm` | HTTP method the proof was created for, e.g., GET or POST. |
| `htu` | HTTP URI of the target endpoint per DPoP rules; excludes query and fragment. |
| `iat` | Timestamp when the proof was created. |
| `ath` | Hash of the access token sent to the resource server. |
| `nonce` | Nonce issued by the Authorization Server or resource server if required by the server. |

`ath` is required when a DPoP proof accompanies an access token to a resource server. At the token endpoint, the proof is not paired with a presented access token, so `ath` is normally absent.

### 4.1. jti: Unique Proof Identifier

The client generates a fresh `jti` for every proof. Never reuse a single proof JWT across multiple requests.

The server can record accepted thumbprint and `jti` pairs for a period of time:

~~~text
replay_cache_key = (jkt, jti)
~~~

When the same proof appears a second time while still valid, the server rejects it because the proof has already been used. Writing to the replay cache must be atomic so two concurrent requests cannot both pass the check.

### 4.2. htm: Binding the HTTP Method

`htm` must match the actual request method. A proof generated for GET cannot be reused for POST.

The server must match exactly per DPoP rules and never normalize methods in a way that alters request semantics.

### 4.3. htu: Binding the Target URI

`htu` identifies the target endpoint URI. Under DPoP, query strings and fragments are excluded from `htu`. Thus, the proof binds to the method and endpoint URI per the standard's definition, though it is not a signature over the full HTTP message.

Example:

~~~text
Request URL:
https://api.example.test/accounts/ACC-100?view=summary

DPoP htu:
https://api.example.test/accounts/ACC-100
~~~

The resource server must determine the target URI using the exact method agreed upon by client and proxy. Never trust client-supplied forwarded host/scheme headers when the API sits behind a reverse proxy.

### 4.4. iat: Limiting Proof Age

`iat` indicates when the proof was created. The server must bound the acceptance window so old proofs cannot be replayed indefinitely.

Client and server clocks can drift, requiring reasonable clock skew. A wider acceptance window gives stolen proofs longer to be retried; too narrow a window causes legitimate clients to fail due to clock drift or slow networks.

### 4.5. ath: Attaching the Proof to the Right Access Token

When calling a resource server, the proof includes `ath` computed from the access token:

\[
ath = BASE64URL(SHA256(ASCII(access\_token)))
\]

The server recomputes this value from the received token and matches it. This stops an attacker from taking a valid DPoP proof and pairing it with another access token.

`ath` is the hash of the transmitted access token string, not the hash of a decoded JWT payload.

### 4.6. nonce: Server-Issued Challenge

The Authorization Server or resource server can require the client to include a nonce in the proof. The server sends the nonce via the `DPoP-Nonce` response header; the client must generate a fresh proof containing the matching `nonce` claim.

Nonces allow the server to demand proofs tied to a recent challenge, reducing the attacker's ability to pre-compute proofs or replay old proofs out of context. Nonces do not replace checking `jti`, time, method, URI, and token binding.

## 5. DPoP at the Token Endpoint

A client can send a DPoP proof to the Authorization Server when requesting an access token. The Authorization Server verifies the proof, computes the public key's thumbprint, and binds the issued access token to that key.

Illustrative request:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-dpop-proof>

grant_type=authorization_code&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback
~~~

Illustrative response:

~~~json
{
  "access_token": "<dpop-bound-access-token>",
  "token_type": "DPoP",
  "expires_in": 300
}
~~~

The token endpoint must still verify the grant, client authentication if applicable, redirect URI, and other OAuth conditions. The DPoP proof proves the client holds the corresponding private key; it does not replace all client authentication methods.

### 5.1. Proof for the Token Endpoint

The proof must bind to the token endpoint's method and URI. The Authorization Server verifies the signature with the public JWK in the header and checks `typ`, `alg`, `jti`, `htm`, `htu`, `iat`, and `nonce` if required.

If the token endpoint issues a token bound to the DPoP key, it puts the corresponding thumbprint into `cnf.jkt`. The client must continue using the same key pair when calling the resource server.

### 5.2. DPoP Does Not Equal Client Authentication

A public client can use DPoP to prove it holds the key bound to the token. That does not turn a public client into a confidential client and does not create a client secret.

For confidential clients, DPoP can complement client authentication. The Authorization Server still authenticates the client per its registered method and verifies the DPoP proof per policy.

## 6. DPoP at the Resource Server

When calling an API, the client creates a fresh proof for that request and sends it alongside the access token.

Illustrative request:

~~~http
GET /accounts/ACC-100 HTTP/1.1
Host: api.example.test
Authorization: DPoP <access-token>
DPoP: <new-signed-dpop-proof>
~~~

With a DPoP-bound access token, the client uses the `DPoP` authentication scheme to present the access token. Never switch to `Bearer` and drop the proof.

The resource server must:

1. Validate the access token by issuer, audience, lifetime, profile, and signature/introspection.
2. Identify the token's `cnf.jkt`.
3. Read the DPoP proof from the `DPoP` header.
4. Verify `typ` is `dpop+jwt` and the algorithm is in the asymmetric allowlist.
5. Verify the proof signature using the public JWK in the header.
6. Compute the public JWK thumbprint and compare against `cnf.jkt`.
7. Verify `htm` and `htu` match the request.
8. Verify `iat`, `jti`, and `nonce` if required.
9. Recompute `ath` and compare against the claim in the proof.
10. Only then evaluate scopes, tenant, and permissions on the resource.

### 6.1. Do Not Accept a Public Key That Does Not Match the Token

An attacker can generate their own key pair and sign a valid proof with their own private key. A valid proof signature alone is insufficient. The public key's thumbprint must match `cnf.jkt` embedded in the access token.

If they do not match, the request is rejected even though the proof has a valid signature.

### 6.2. Do Not Reuse Proofs

Each HTTP request requires a fresh proof with a new `jti` and matching method/URI. Never cache one proof and re-send it across multiple requests.

### 6.3. DPoP Proofs Do Not Sign the Entire Request Body

Core DPoP claims bind method, endpoint URI, timestamp, and access token. They are not a mechanism for signing every header or body. If the application needs body content integrity protection, use an appropriate mechanism and an explicit contract.

## 7. Replay Detection for DPoP Proofs

DPoP supports replay detection using `jti`, timestamps, and nonces. An implementation should combine these elements.

### 7.1. Replay Cache

The resource server can store accepted proofs:

~~~text
key = (jkt, jti)
value = accepted_at
TTL = proof_acceptance_window + clock_skew
~~~

The operation must be equivalent to insert-if-absent. If the key already exists, the proof is rejected.

Do not use a single-instance in-memory cache if the same API runs across multiple instances/regions and an attacker can replay to another instance. A shared replay store or an architecture ensuring requests with the same key always hit a consistent state zone is required.

### 7.2. Nonces and jti Complement Each Other

- `jti` helps detect that the exact same proof was already used.
- `iat` bounds proof age.
- `nonce` enables the server to issue fresh challenges.
- `htm`, `htu`, and `ath` tie the proof to a specific request and token.

Do not treat a static, indefinitely valid nonce as complete replay protection. Nonces must be managed under policies governing lifetime, scope, and reusability.

### 7.3. Unknown Nonce or Proof Missing Nonce

If the server requires a nonce, a proof missing a nonce or carrying a wrong nonce must be rejected. The server can return a response requesting a fresh nonce so the client creates another proof.

The client must not edit claims inside an old proof because doing so invalidates the signature. It must build and sign a brand-new proof JWT.

### 7.4. Replay Stores and Consistency

For distributed systems:

- `jti` must be recorded atomically before allowing the request.
- Instances must share the same key namespace and TTL rules.
- Cache retention must cover at least the window during which proofs can be accepted.
- Synchronize clocks across nodes.
- Rate-limit invalid proofs and nonce challenges.
- Never let a cache outage automatically turn replay checks into `ALLOW`.

## 8. DPoP with Refresh Tokens

DPoP is not only useful for access tokens. The Authorization Server can bind a refresh token to a DPoP key and demand a proof when the client uses the refresh token.

When refreshing:

- Client sends the refresh token to the token endpoint.
- Client sends a fresh DPoP proof signed with the bound key.
- Authorization Server verifies the proof and key binding.
- Server checks the refresh token, client/grant, and scopes per policy.
- If rotation is enabled, the server issues the next refresh token with appropriate binding.

If a refresh token is stolen while the attacker lacks the private key, sender constraints reduce the attacker's ability to use the token. If an attacker obtains both the token and the ability to use the private key, the system still needs rotation, reuse detection, and incident response.

DPoP key rotation must be designed carefully: a token bound to an old thumbprint does not automatically migrate to a new key. Clients need a re-issuance process or a binding transition flow supported by the Authorization Server.

## 9. How Do mTLS Certificate-Bound Access Tokens Work?

Mutual TLS (mTLS) is TLS where client and server authenticate each other's certificates. In OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens (RFC 8705), the Authorization Server can bind an access token to the X.509 certificate used by the client.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: TLS handshake + client certificate
    C->>AS: Token request
    AS->>AS: Verify client/certificate and grant
    AS->>AS: Compute SHA-256 thumbprint of certificate
    AS-->>C: Access token with cnf.x5t#S256
    C->>RS: TLS handshake + same client certificate
    C->>RS: Authorization: Bearer access token
    RS->>RS: Match certificate thumbprint against cnf.x5t#S256
    RS-->>C: Accept if binding and policy are valid
~~~

Unlike DPoP, proof of possession in mTLS comes from the TLS handshake and the client certificate's private key. The client does not need to generate a separate DPoP proof JWT for each HTTP request.

### 9.1. Confirmation Claim cnf.x5t#S256

A certificate-bound access token may contain:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "service-17",
  "aud": "https://api.example.test/payments",
  "exp": 1900003600,
  "cnf": {
    "x5t#S256": "base64url-sha256-certificate-thumbprint"
  }
}
~~~

`x5t#S256` is the SHA-256 thumbprint of the client's X.509 certificate formatted per RFC 8705. It is computed from the certificate's DER encoding and then Base64url-encoded without padding.

The resource server extracts the verified client certificate from the TLS connection, computes its thumbprint, and compares it against `cnf.x5t#S256`.

### 9.2. Tokens May Be JWT or Opaque

Certificate binding does not require the access token to be a JWT. If the token is opaque, the resource server can use introspection or an Authorization Server-supported mechanism to fetch the confirmation claim and token status.

If the token is a JWT, the resource server must verify its signature, issuer, audience, and standard claims before trusting `cnf`.

### 9.3. How the Access Token Is Presented

With a certificate-bound access token, the client can still use the normal OAuth access token presentation method, typically:

~~~http
Authorization: Bearer <certificate-bound-access-token>
~~~

The binding check rests on the connection's TLS client certificate. The token must not be accepted if the certificate used on the connection does not match the thumbprint bound inside the token.

## 10. Distinguishing mTLS Client Authentication from Certificate-Bound Tokens

These two features are related but not synonymous.

### 10.1. mTLS Client Authentication at the Token Endpoint

The Authorization Server can use a client certificate to authenticate a confidential client. In OAuth, methods like `tls_client_auth` and `self_signed_tls_client_auth` are defined for client authentication.

Its purpose is to answer:

> Which client is calling the token endpoint?

### 10.2. Certificate-Bound Access Tokens

The Authorization Server can bind an access token to a certificate. The resource server checks whether the client presenting the token is using that exact certificate.

Its purpose is to answer:

> Does the party using the access token prove possession of the certificate bound to the token?

### 10.3. Using One Without the Other Is Possible

A client might authenticate with mTLS at the token endpoint while receiving an access token without certificate binding. In that case, authenticating the client at issuance does not automatically make the access token sender-constrained.

Conversely, the Authorization Server may issue a certificate-bound token under an appropriate policy; the resource server must still check the certificate on the connection when the token is used.

During design, configure and test both behaviors separately. Do not infer certificate-bound access tokens solely because the token endpoint performs TLS client authentication.

## 11. Verifying Certificate Binding at the Resource Server

A resource server accepting certificate-bound tokens must:

1. Establish TLS with the client and require a client certificate per configuration.
2. Verify certificate chain, validity, key usage, extended key usage, and trust policy.
3. Identify the exact client certificate used on the TLS connection.
4. Validate the access token per profile, issuer, audience, and lifetime.
5. Read `cnf.x5t#S256` from the verified token or trusted introspection response.
6. Compute the SHA-256 thumbprint of the client certificate.
7. Perform an exact match between both values.
8. Proceed to check scopes, tenant, and resource authorization.

If the client certificate is missing or the thumbprint mismatches, reject the request even if the bearer token has a valid signature.

### 11.1. Which Certificate Is Used to Compute the Thumbprint?

Binding applies to the client certificate used under RFC 8705. Never select an intermediate CA or root CA in place of the client's leaf certificate. Use the exact certificate object identified by TLS authentication as the client certificate.

### 11.2. Chain Validation and Binding Are Two Separate Tasks

- Certificate path validation answers whether the certificate is trusted per PKI/trust settings.
- Certificate thumbprint comparison answers whether the presented certificate is the exact certificate bound to the token.

Comparing only the thumbprint without validating the certificate under trust policy is insufficient. Conversely, a valid CA-issued certificate is insufficient if its thumbprint mismatches the token.

### 11.3. Never Use Subject DN as the Sole Binding

A Subject Distinguished Name can collide, change, or be reissued. Certificate-bound tokens use thumbprints to bind to a specific certificate. Never replace it with matching CN, SAN, or service name strings when the contract requires certificate thumbprints.

## 12. mTLS Behind Reverse Proxies or TLS Termination

mTLS has an important deployment requirement: the resource server must know which certificate the client actually used on the authenticated connection.

If TLS terminates at an API Gateway or load balancer, the connection from Gateway to backend API is a separate TLS connection. The backend typically sees only the Gateway's certificate, not automatically the original client's certificate.

### 12.1. Forwarded Certificate Header Risks

A proxy might pass certificate details via a header:

~~~http
X-Client-Cert: <certificate-information>
~~~

If the backend trusts this header without verifying its source, a client can send a forged header to impersonate any certificate thumbprint.

### 12.2. Deployment Patterns

- **TLS passthrough:** keep the TLS connection intact all the way to the component verifying client certificates, if the architecture allows.
- **Gateway enforces binding checks:** the Gateway verifies both the token and client certificate, then forwards the verified result over an authenticated internal channel; the backend trusts only the Gateway under an explicit contract.
- **Trusted certificate forwarding:** the proxy strips client-supplied headers, inserts verified metadata itself, and the backend accepts connections exclusively from the proxy via mTLS or equivalent service identity.

Never leave a direct access path from clients to the backend if it relies on proxy-injected headers. Protect header integrity, restrict origins, and prevent spoofing.

### 12.3. Service Mesh Does Not Automatically Solve User Binding

A service mesh may use mTLS to authenticate workloads between services. That proves the calling service's workload identity, but does not automatically prove a user's access token is bound to the matching client certificate.

Distinguish:

- The workload certificate of a service-to-service connection.
- The client certificate bound to an access token.
- The subject/user represented by the token.

If the same mTLS layer serves multiple purposes, the contract must specify which certificate is checked against `cnf.x5t#S256`.

## 13. Lifecycle of DPoP Keys and mTLS Certificates

Sender-constrained tokens work only while the client retains the matching key or certificate throughout the token's lifetime.

### 13.1. DPoP Key Lifecycle

The client must:

- Generate a key pair using supported algorithms and key lengths.
- Store the private key in appropriate storage.
- Never transmit the private key to the Authorization Server.
- Use the matching key pair for the bound token.
- Handle lost, deleted, or compromised keys.
- Obtain a new token if switching to another key pair.

If a token carries `cnf.jkt` bound to key A, a proof signed with key B is invalid even if both keys were generated by the same application.

### 13.2. Non-Exportable DPoP Keys Are Not Invulnerable

Storing private keys in secure hardware or non-exportable keystores reduces the chance an attacker extracts raw private keys. However, malware or XSS can still try to ask the client environment to sign proofs if it controls the application or holds permissions to invoke signing operations.

Therefore, key protection must pair with:

- Minimizing XSS and malware attack surfaces.
- Restricting permissions to invoke key operations.
- Checking origin/application context if supported by the platform.
- Rotation and revocation when a device is compromised.
- Appropriate token lifetimes.

### 13.3. Certificate Rotation

With mTLS certificate-bound tokens, the thumbprint ties to a specific certificate. When a certificate is reissued, its thumbprint normally changes even if the same public key is kept, because the DER-encoded certificate changed.

Therefore:

1. Issue or register the new certificate.
2. Acquire a new access token bound to the new thumbprint.
3. Allow old tokens to use the old certificate during a transition window if policy permits.
4. Shift traffic to the new certificate.
5. Retire the old certificate and revoke old tokens per policy.

Never assume a new certificate automatically works with tokens bound to an old certificate.

### 13.4. Private Key Loss or Compromise

If a DPoP private key or mTLS certificate private key is exposed, an attacker can forge proofs or establish corresponding TLS client authentication. You must:

- Revoke tokens/grants bound to the key.
- Mark the key/certificate compromised.
- Issue a new key/certificate.
- Invalidate old bindings to the extent supported by the system.
- Audit issued access tokens and usage scope.
- Log audit trails and execute incident response.

## 14. Comparing DPoP and mTLS

| Criterion | DPoP | mTLS Certificate-Bound Token |
| --- | --- | --- |
| Proof mechanism | JWT proof signed with private key per request. | Client certificate in TLS handshake. |
| Token binding | `cnf.jkt` containing JWK thumbprint. | `cnf.x5t#S256` containing certificate thumbprint. |
| Proof on API request | Fresh `DPoP` header per request. | Client certificate authenticated on TLS connection. |
| Authorization header | `DPoP <access-token>`. | Typically `Bearer <access-token>` over mTLS connection. |
| Method/URI binding | Proof includes `htm` and `htu`. | No dedicated per-method/URI claims inside certificate binding. |
| Replay detection | `jti`, `iat`, `nonce`, and replay cache. | TLS proof-of-possession and TLS protections; no DPoP-style per-HTTP-request `jti`. |
| TLS client cert dependency | No. Standard TLS is still required. | Yes. |
| Suitable clients | Public clients, mobile, browsers, or clients struggling with cert management. | Confidential clients, workloads/services, or environments with mature PKI. |
| Proxy deployment | Needs external URI handling and trusted forwarded headers. | Needs preserving or securely forwarding verified certificate identity. |
| Credential lifecycle | Manage key pairs and thumbprints. | Manage certificates, chains, private keys, and thumbprints. |
| Main limitation | Anyone controlling signing ops can create proofs; proofs do not sign full bodies. | Complex TLS termination and certificate lifecycles; private key compromise remains dangerous. |

### 14.1. When to Choose DPoP?

DPoP is typically suitable when:

- Clients are public clients where deploying client certificates is difficult.
- Application-layer binding is needed without relying on mTLS client authentication.
- Clients can keep private keys reasonably secure.
- The system can generate and validate per-request proofs.
- Replay caches, nonces, and clock policies can be operated.

### 14.2. When to Choose mTLS?

mTLS is typically suitable when:

- Clients are managed backend services or workloads.
- The organization has PKI and certificate issuance/revocation workflows.
- Client certificates can be enforced end-to-end or handled via trusted proxies.
- Connection-layer workload authentication is desired.
- Certificate private keys can be protected via HSM, TPM, or appropriate keystores.

### 14.3. Can Both Be Combined?

A system can use mTLS to authenticate service-to-service connections and DPoP to bind access tokens to client keys. However, clearly define what each mechanism protects and avoid creating overlapping bindings that are hard to operate.

Combining helps only when the threat model demands it and all parties genuinely verify both. Enabling both while a proxy layer skips binding creates a false sense of security.

## 15. What DPoP and mTLS Do Not Solve

Sender constraints reduce the usability of an isolated stolen token, but do not eliminate all attack vectors.

### 15.1. Attacker Controls the Client

If an attacker controls the device, process, or application authorized to use the private key, they can instruct the client to sign proofs or use the certificate to establish connections. Non-exportable keys complicate extraction but do not prevent unauthorized signing calls.

### 15.2. Both Token and Private Key Exposed

If an attacker obtains both the token and the private key, sender constraints may no longer protect. Revoke tokens/keys, rotate credentials, and investigate the scope of compromise.

### 15.3. Replay Within the Acceptance Window

DPoP proofs can be replayed if the server skips checking `jti`, proof age, or nonces. mTLS provides proof-of-possession at the TLS layer, yet does not stop an authorized client from submitting the same business operation twice.

For side-effecting transactions, APIs still need idempotency keys, transaction controls, or business deduplication.

### 15.4. Compromise of Authorization Server or Issuer

If an attacker compromises the issuer or access token signing key, they can mint tokens bound to keys they control. Sender constraints do not replace protecting the Authorization Server, signing keys, and trust settings.

### 15.5. Broken Authorization

A token bound to the right key may still carry overly broad scopes or be used against unauthorized objects. The API must still perform object-level authorization.

## 16. Pseudocode: Verifying a DPoP-Bound Access Token

The example below illustrates logical steps at the resource server. JWT, JWK, hash, URI, and replay store functions are conceptual; production implementations must use vetted standard libraries.

~~~text
function verifyDpopRequest(request):
    accessToken = extractAuthorizationToken(request)
    if authorizationScheme(request) != "DPoP":
        return REJECT

    token = validateAccessToken(
        accessToken,
        trustedIssuer = configuredIssuer,
        expectedAudience = thisResourceServer
    )
    if token.failed:
        return REJECT

    expectedJkt = token.claims.cnf.jkt
    if expectedJkt is missing:
        return REJECT

    proof = parseJwt(request.headers["DPoP"])
    if proof.header.typ != "dpop+jwt":
        return REJECT
    if proof.header.alg not in asymmetricDpopAlgorithmAllowlist:
        return REJECT
    if proof.header.jwk contains private key material:
        return REJECT

    publicKey = parsePublicJwk(proof.header.jwk)
    if not verifyJwtSignature(proof, publicKey):
        return REJECT

    actualJkt = jwkThumbprint(publicKey)
    if actualJkt != expectedJkt:
        return REJECT

    if proof.claims.htm != request.method:
        return REJECT
    if proof.claims.htu != canonicalDpopTargetUri(request):
        return REJECT
    if not proofIssuedWithinAllowedWindow(proof.claims.iat):
        return REJECT

    expectedAth = base64url(sha256(ascii(accessToken)))
    if proof.claims.ath != expectedAth:
        return REJECT

    if serverRequiresNonce and not validNonce(proof.claims.nonce):
        return CHALLENGE_WITH_DPOP_NONCE

    replayKey = (actualJkt, proof.claims.jti)
    if not replayStore.insertIfAbsent(replayKey, proofExpiry):
        return REJECT_REPLAY

    return VERIFIED_SENDER_AND_TOKEN(token)
~~~

Once proof and token pass, the resource server must still evaluate scopes, tenant, owner, action, and resource policies. `canonicalDpopTargetUri` must use verified external URI info if requests pass through a proxy; never rely on arbitrary client-sent forwarded headers.

## 17. Pseudocode: Verifying an mTLS Certificate-Bound Token

~~~text
function verifyMtlsBoundRequest(request, tlsConnection):
    accessToken = extractBearerToken(request)
    token = validateAccessTokenOrIntrospect(
        accessToken,
        trustedIssuer = configuredIssuer,
        expectedAudience = thisResourceServer
    )
    if token.failed:
        return REJECT

    expectedThumbprint = token.claims.cnf["x5t#S256"]
    if expectedThumbprint is missing:
        return REJECT_IF_CERTIFICATE_BOUND_TOKEN_REQUIRED

    clientCertificate = tlsConnection.verifiedClientCertificate
    if clientCertificate is missing:
        return REJECT

    if not validateCertificatePathAndUsage(clientCertificate):
        return REJECT

    actualThumbprint = base64url(
        sha256(derEncode(clientCertificate))
    )
    if actualThumbprint != expectedThumbprint:
        return REJECT

    return VERIFIED_SENDER_AND_TOKEN(token)
~~~

If TLS terminates at a proxy, `verifiedClientCertificate` is trustworthy only when the backend receives verified details over an authenticated internal channel, the proxy strips any forged headers, and the backend cannot be reached directly bypassing the proxy. After binding succeeds, the API must still enforce resource authorization.

## 18. Common Implementation Mistakes

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Using a DPoP proof as an access token | Proofs do not carry API access permissions instead of tokens. | Send access token and proof per protocol. |
| Presenting a DPoP-bound token with `Bearer` | Skips sender proof and violates authentication scheme. | Use `Authorization: DPoP` alongside the proof header. |
| Reusing one proof across multiple requests | Proof replay or method/URI mismatch. | Generate a fresh proof and fresh `jti` per request. |
| Failing to verify `cnf.jkt` | Attacker signs proof with their key and pairs a stolen token. | Compare public JWK thumbprint against token binding. |
| Failing to verify `ath` | Valid proof can be paired with a different access token. | Recompute hash of the access token. |
| Ignoring `htm` or `htu` | Proof can be used for a different request. | Match method and URI per RFC 9449. |
| No replay cache for `jti` | Same proof can be re-sent within the time window. | Atomic replay detection and appropriate TTL. |
| Using a static indefinite nonce | Challenge loses freshness. | Manage nonces with policies and short lifecycles. |
| Accepting public JWKs containing private material | Key leakage or malformed proof. | Accept only public JWKs in proofs. |
| Allowing arbitrary algorithms from header | Algorithm confusion or weak algorithms. | Independent allowlist of asymmetric algorithms. |
| Ignoring reverse proxies when checking `htu` | Legitimate clients rejected or URI spoofing. | Use external URI from authenticated proxies and unified canonicalization. |
| Treating mTLS client authentication as certificate-bound tokens | Access tokens may remain plain bearer tokens. | Verify `cnf.x5t#S256` and certificates at the resource server. |
| Trusting client-supplied certificate headers | Certificate impersonation. | Proxy strips client headers; backend authenticates proxy. |
| Matching Subject DN instead of thumbprint | Different certificates can share the same name. | Match certificate thumbprints per RFC 8705. |
| Failing to manage certificate rotation | Old tokens mismatch new certificates. | Issue new tokens and allow controlled overlap. |
| Treating sender constraints as authorization | Key-holding users access unauthorized objects. | Verify scopes, tenant, and object policies. |

## 19. DPoP and mTLS Testing Scenarios

### 19.1. Basic DPoP Proof Tests

~~~text
Access token cnf.jkt matches proof public JWK
    -> proceed with proof validation

Proof signed with a different key
    -> reject

typ is not dpop+jwt
    -> reject

alg not in allowlist
    -> reject

Proof has private key material in jwk
    -> reject

Proof htm or htu mismatches request
    -> reject

ath mismatches access token
    -> reject
~~~

### 19.2. Replay and Nonce Tests

- Same `jti` and same key sent twice.
- Two concurrent requests using the same proof.
- Stale proof outside the `iat` window.
- Missing nonce when required by the server.
- Wrong or expired nonce.
- Client receives `DPoP-Nonce` and builds a fresh proof.
- Replay cache loses connection or two regions are out of sync.

Verify that a proof is never accepted a second time and replay store failures never silently turn into `ALLOW`.

### 19.3. Token Endpoint and Refresh Tests

- Token request with a valid DPoP proof.
- Proof using the wrong token endpoint method or URI.
- Refresh token bound to key A while request is signed with key B.
- New access token carries `cnf.jkt` matching the key used.
- Refresh token rotation preserves binding per policy.
- Revoked key or lost client key triggers the re-issuance flow.

### 19.4. mTLS Tests

- Client uses the exact certificate bound to the token.
- Client uses a different certificate sharing the same Subject DN.
- Expired certificate or untrusted chain.
- Token missing `cnf.x5t#S256` on an endpoint requiring certificate-bound tokens.
- Certificate reissued with a different DER encoding.
- Proxy terminates TLS while client spoofs forwarded certificate header.
- Backend called directly bypassing the trusted proxy.
- Certificate rotation during overlap period.

### 19.5. Post-Binding Authorization Tests

- Both token and key/certificate valid, yet missing scope.
- Valid token/key, yet wrong tenant.
- User has read permission but invokes a delete action.
- Resource belongs to another owner.
- Expired token or mismatched audience.

Valid sender proofs must never cause any of these requests to succeed automatically.

## 20. Selection and Operations Checklist

Before adopting DPoP or mTLS, answer:

1. **Threat model:** do you need to mitigate isolated token theft, request replay, or full client compromise?
2. **Client type:** is the client public or confidential; can it manage private keys/certificates?
3. **Token binding:** use `cnf.jkt` or `cnf.x5t#S256`; do both issuer and resource server support the corresponding profile?
4. **Key lifecycle:** how are keys generated, stored, rotated, revoked, and recovered?
5. **Proof validation:** does DPoP verify `typ`, `alg`, `jwk`, `jti`, `htm`, `htu`, `iat`, `ath`, and `nonce`?
6. **Replay state:** is the replay cache atomic and shared across instances/regions?
7. **Nonce:** does the server need nonces; do nonces have explicit lifetimes and scopes?
8. **TLS:** are all tokens and proofs transmitted over TLS?
9. **Proxy:** are external URIs and certificate identities forwarded across a secure trust boundary?
10. **Refresh token:** are refresh tokens sender-constrained or protected by rotation/reuse detection per policy?
11. **Rotation:** do new keys/certificates have a transition workflow without leaving unprotected gaps?
12. **Authorization:** after binding succeeds, does the API continue checking scopes, tenants, and object policies?
13. **Failure handling:** how are invalid proofs, missing nonces, replay cache errors, or certificate mismatches handled?
14. **Observability:** do metrics/audits exist for proof failures, replays, thumbprint mismatches, and key/cert rotations?
15. **Testing:** are there tests for attackers holding only the token, attackers holding both token and key, proxy spoofing, races, and multi-region replays?

## 21. Core Takeaways

- Bearer tokens can be used by whoever holds them; sender constraints additionally require proof of possessing a key or certificate.
- DPoP uses per-request private-key-signed proof JWTs and binds access tokens via `cnf.jkt`.
- DPoP proofs must be checked for `typ`, `alg`, public `jwk`, `jti`, `htm`, `htu`, `iat`, `ath`, and `nonce` when required.
- The resource server must compare the JWK thumbprint against `cnf.jkt`; a valid proof signature from an arbitrary key is insufficient.
- Replay caches and nonces complement each other; caches must be atomic and consistent across instances.
- mTLS certificate-bound tokens use `cnf.x5t#S256` to bind tokens to client certificates authenticated in TLS.
- mTLS client authentication at the token endpoint does not automatically mean issued access tokens are certificate-bound.
- TLS termination and forwarded certificate headers require a protected trust boundary.
- DPoP and mTLS mitigate isolated token theft, but do not replace endpoint protection, private key protection, Authorization Server hardening, and authorization policies.
- Public clients require refresh token replay detection per OAuth Security BCP; rotation and sender constraints are the options highlighted in RFC 9700.

**Technical references:** RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession, DPoP); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 7638 (JSON Web Key Thumbprint); RFC 7517 (JSON Web Key); RFC 7519 (JSON Web Token); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 6750 (The OAuth 2.0 Authorization Framework: Bearer Token Usage). These standards define binding mechanisms and token presentation; key/certificate management, replay stores, proxy trust, and incident response must be implemented according to your specific threat model.
