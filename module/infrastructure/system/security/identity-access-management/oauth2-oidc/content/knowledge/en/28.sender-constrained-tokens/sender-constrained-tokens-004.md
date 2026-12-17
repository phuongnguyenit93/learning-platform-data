# Confirmation Claims and Checking Keys Bound to Tokens

Bearer access tokens carry an important characteristic: any party holding the token can use it within its validity lifetime and permission scope. If a token leaks through logs, a device, a proxy, or another application, an attacker can replay it from elsewhere.

Sender-constrained tokens reduce this risk by binding the token to a specific key or certificate. When using the token, the client must prove it possesses the corresponding private key. The resource server verifies both the access token and the proof of key possession before processing the request.

In OAuth 2.0 standards, the **confirmation claim** is named `cnf`. This claim describes the confirmation information the resource server uses to identify which key the token is bound to. Two common mechanisms are:

- **Mutual TLS (mTLS):** the token is bound to a client certificate; the resource server checks the certificate presented in the TLS handshake.
- **Demonstrating Proof of Possession (DPoP):** the client signs a proof JWT with its private key; the resource server verifies the signature and matches the public key against `cnf` in the token.

This lesson explains the meaning of `cnf`, how to check keys bound to access tokens, token issuance and usage flows, and operational requirements to avoid turning sender constraints into a merely superficial check.

After this lesson, learners will be able to:

- Explain why stolen bearer tokens can be replayed.
- Describe the role of the `cnf` confirmation claim in access tokens.
- Distinguish between mTLS certificate thumbprints and DPoP JWK thumbprints.
- Explain how the authorization server binds tokens and how the resource server verifies proof of key possession.
- List the required checks for DPoP proofs and client certificates.
- Design key storage, rotation, and revocation aligned with device or session lifecycles.
- Identify pitfalls such as ignoring `cnf`, falling back to bearer, or trusting client-supplied certificate headers.

## 1. Why Bind Tokens to the Sender?

Bearer access tokens operate on the principle that whoever holds the token can present it. With a standard request, the client sends:

~~~http
GET /api/accounts/4821 HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
~~~

The API validates the token, checking audience, expiration, scope, and resource permissions. If the token is valid, the API may accept the request. However, the token does not itself prove the request came from the original device or application.

An attacker can obtain a token through several paths:

- Application or proxy logs accidentally recording the `Authorization` header.
- Malware or another application reading token storage.
- Token exposure in diagnostic tools, crash reports, or backups.
- An intermediary system being compromised and leaking tokens.
- A user copying a token into an insecure environment.

If the token alone suffices, an attacker can replay it from another machine until the token expires or is revoked. Sender binding adds a condition: the caller must hold the private key or certificate corresponding to the confirmation data attached to the token.

### 1.1. Bearer Tokens vs. Sender-Constrained Tokens

| Characteristic | Bearer Token | Sender-Constrained Token |
|---|---|---|
| Usage Requirement | Valid token | Valid token plus proof of possession of the bound key |
| When Token Is Stolen | Can be replayed from elsewhere | Token alone is usually insufficient for use |
| Additional Proof | None required | mTLS certificate or DPoP proof |
| Resource Server Requirement | Verify token and permissions | Verify token, permissions, and binding/proof |
| Remaining Risk | Token copied and replayed | Private key exposed, device compromised, or flawed proof checks |

Sender constraints do not make a token harmless if exposed. If an attacker captures both the token and the private key, or can coerce a compromised application into signing proofs on their behalf, they can still use the token. The goal is to ensure that stealing the access token alone is not enough for access.

## 2. The Confirmation Claim `cnf`

RFC 7800 defines the `cnf` confirmation claim to represent confirmation data for a key or certificate bound to a JWT. In OAuth, this claim can appear inside a JWT access token. For opaque access tokens, the resource server can obtain the corresponding information from a verified introspection response.

An example token payload with DPoP binding:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "accounts-api",
  "scope": "accounts:read",
  "exp": 1796400000,
  "cnf": {
    "jkt": "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
  }
}
~~~

In this example, `cnf.jkt` is the JWK thumbprint of the public key used for DPoP. The resource server must check that the proof is signed by the exact key with that thumbprint.

Another example for an mTLS certificate-bound access token:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "service-42",
  "aud": "payments-api",
  "scope": "payments:create",
  "exp": 1796400000,
  "cnf": {
    "x5t#S256": "W8n3k7xYqP0mV4aC2dE6fG9hJ1lN5rT8uB0cD3eF6gA"
  }
}
~~~

In this case, `cnf.x5t#S256` holds the SHA-256 thumbprint of the X.509 certificate bound to the token. The resource server compares this value against the thumbprint of the client certificate presented on the TLS connection.

These two examples illustrate two distinct confirmation methods. Do not treat `jkt` and `x5t#S256` as two names for the same data:

- `jkt`: thumbprint of a JSON Web Key, typically used in DPoP.
- `x5t#S256`: SHA-256 thumbprint of an X.509 certificate, used in certificate-bound tokens.

### 2.1. `cnf` Is Not Proof of Key Possession

`cnf` only states which key or certificate the token is bound to. It does not itself prove that the sender of the current request holds the private key.

Proof of possession is generated when the request is sent:

- With mTLS, the client completes the TLS handshake and proves it holds the private key corresponding to the certificate.
- With DPoP, the client generates a proof JWT and signs it with the private key; the server verifies the signature using the public key.

Thus, the verification process has two parts:

1. Verify the access token or introspection result in order to trust the `cnf` claim.
2. Verify the proof of key possession in the request and match it against the information in `cnf`.

If a token lacks `cnf` on an endpoint requiring a sender constraint, or if the proof does not match, the resource server must reject the request. Never infer a key from a request body or a client-declared header.

### 2.2. The Source of `cnf` Data Must Be Trustworthy

The resource server uses `cnf` only after:

- Verifying the JWT access token signature with a trusted issuer's key, or
- Calling a configured introspection endpoint, authenticating the connection, and validating the response per contract.

Do not trust a `cnf` claim from a JWT that has merely been decoded without verification. Do not trust a `cnf` field sent separately by the client in JSON or headers. If using a gateway to validate tokens, forwarding the verification result down to APIs must occur over a protected internal channel and accept only information generated by the trusted gateway.

## 3. Two Common Key-Binding Mechanisms

### 3.1. mTLS Certificate-Bound Access Tokens

With mTLS, the client has an X.509 certificate and a corresponding private key. When establishing a TLS connection to the authorization server or resource server, the client presents the certificate. During the handshake, the client proves possession of the corresponding private key.

The authorization server can bind the access token to the certificate thumbprint. The resource server requires the client to present the matching certificate when using the token.

Confirmation data typically looks like:

~~~json
{
  "cnf": {
    "x5t#S256": "<base64url-encoded-sha256-certificate-thumbprint>"
  }
}
~~~

Verification sequence at the resource server:

1. Accept the TLS connection with a client certificate.
2. Verify the certificate against the trust store and PKI policy: certificate chain, validity period, key usage, and revocation status as required.
3. Verify the access token.
4. Extract `cnf.x5t#S256` from the verified token or introspection response.
5. Compute SHA-256 over the DER encoding of the presented certificate, then encode the result as unpadded Base64URL per thumbprint rules.
6. Exactly compare the computed thumbprint with the value in `cnf`.
7. Proceed to check scope, audience, and business permissions only after binding succeeds.

A certificate may be PKI-valid yet not be the certificate bound to the token. Conversely, a matching thumbprint value does not replace checking whether the certificate is trusted, unexpired, and authorized for the appropriate usage.

With certificate-bound tokens, the HTTP request typically still uses:

~~~http
Authorization: Bearer <access-token>
~~~

Proof of key possession is provided at the TLS layer via the client certificate. This differs from DPoP, where the client sends a proof JWT at the HTTP layer.

### 3.2. DPoP-Bound Access Tokens

DPoP is an application-layer mechanism defined in RFC 9449. The client generates an asymmetric key pair and keeps the private key. When requesting a token or calling an API, the client creates a DPoP proof JWT signed with the private key.

The authorization server binds the access token to the public key by placing the JWK thumbprint in `cnf.jkt`. When the resource server receives the token, it checks the proof and confirms that the key inside the proof has a thumbprint matching `cnf.jkt`.

Example access token payload:

~~~json
{
  "iss": "https://identity.example.com",
  "aud": "orders-api",
  "scope": "orders:read",
  "cnf": {
    "jkt": "<thumbprint-of-dpop-public-jwk>"
  }
}
~~~

The DPoP proof is a separate JWT, not the access token. The proof has its own header and claims:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-key-x>",
    "y": "<public-key-y>"
  }
}
~~~

Claims inside the proof typically include:

| Claim | Meaning |
|---|---|
| `jti` | Unique identifier of the proof, helping detect replay |
| `htm` | HTTP method of the request, e.g., GET or POST |
| `htu` | Target HTTP URI per DPoP rules |
| `iat` | Timestamp when the proof was created |
| `ath` | Hash of the access token when the proof is sent with a token to a resource server |
| `nonce` | Nonce value provided by the server if required by the server |

The `jwk` header contains the public key, not the private key. The algorithm must be an allowed asymmetric signature algorithm; the server must not trust a weak algorithm or an algorithm chosen arbitrarily by the token outside an allowlist.

A request to a resource server may look like:

~~~http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: DPoP <access-token>
DPoP: <signed-dpop-proof-jwt>
~~~

For a DPoP-bound access token, the client uses the `DPoP` scheme in the `Authorization` header and sends the proof in the `DPoP` header. Do not switch to the `Bearer` scheme to bypass sending a proof.

## 4. Resource Server Checking of DPoP Proofs

When receiving a DPoP-bound request, the resource server must check both the access token and the proof simultaneously. Checking only one of them is insufficient.

### 4.1. Proof Structure and Signature Checks

Basic steps:

1. Read the DPoP proof from the `DPoP` header.
2. Check that the JWT header has `typ=dpop+jwt`.
3. Check that `alg` belongs to the allowlist of asymmetric algorithms.
4. Extract the public JWK from the `jwk` header, validate its structure, and reject any private key parameters.
5. Verify the proof signature using that public JWK.
6. Compute the JWK thumbprint per RFC 7638.
7. Compare the thumbprint against `cnf.jkt` in the verified access token.

If the thumbprint does not match, the proof does not prove possession of the key bound to the token. The resource server must reject the request.

### 4.2. Checking the Request Bound by the Proof

After verifying the signature, the server checks the claims:

- `htm` must match the actual HTTP method.
- `htu` must match the target URI per DPoP normalization rules, including scheme, host, port, and path; omit query and fragment from the comparison per the standard's rules.
- `iat` must fall within an acceptable time window.
- `jti` must be a unique proof identifier; the server must record seen proofs within the anti-replay window.
- `ath` must match the hash of the access token being sent when the proof is used at a resource server.
- `nonce`, if required by the server, must match a currently valid server-issued nonce.

`ath` binds the proof to the exact access token in use. Without checking `ath`, a valid proof could be paired with a different token in certain scenarios. `htm` and `htu` bind the proof to the method and target URI; they do not sign the entire request body content.

### 4.3. Replay Protection

DPoP proofs can be stolen or replayed if the system does not enforce timing and `jti` controls. Resource servers should:

- Bound clock skew for `iat`.
- Reject proofs that are too old or carry an unreasonable future timestamp.
- Maintain an anti-replay cache for `jti` values seen within the acceptance window.
- Scope cache entries by key or thumbprint and validity period.
- Use server nonces when the threat model demands stronger replay resistance.

Nonces allow the server to require a fresh proof tied to a server-issued value. Clients must handle nonce challenges and generate fresh proofs. Nonces do not replace verifying the signature, `jti`, `iat`, `htm`, `htu`, and `ath`.

### 4.4. When Proxies or Gateways Are Present

DPoP checks the target URI. If requests pass through a reverse proxy, gateway, or load balancer, the resource server must know the public URI the client actually called. Do not blindly read `X-Forwarded-Host` or `X-Forwarded-Proto` from untrusted requests to construct the URI for comparison.

Use forwarded headers only when they are overwritten by a trusted proxy and the connection to the proxy is protected. Canonical URI configuration must be consistent across client, gateway, and resource server; otherwise, valid proofs may be rejected or spoofed URIs may be accepted.

## 5. Resource Server Checking of mTLS Binding

With mTLS-bound tokens, the client certificate appears in the TLS connection. The resource server validates the certificate and matches the thumbprint.

A simplified flow:

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant RS as Resource server

    C->>AS: Token request over mTLS + client certificate
    AS->>AS: Verify certificate and issue thumbprint-bound token
    AS-->>C: Access token with cnf.x5t#S256
    C->>RS: HTTPS/mTLS + Authorization: Bearer token
    RS->>RS: Verify client certificate
    RS->>RS: Verify access token
    RS->>RS: Compare certificate thumbprint with cnf
    RS->>RS: Check audience, scope, and resource permissions
    RS-->>C: API response
~~~

Distinct verification steps to separate:

- **TLS certificate validation:** does the certificate have a trusted chain, valid expiration, proper key usage, and satisfy PKI policy?
- **Possession verification:** did the TLS handshake prove the peer holds the corresponding private key?
- **Token validation:** does the access token have a valid signature or state, and correct issuer, audience, and expiration?
- **Binding verification:** does the certificate thumbprint in the TLS connection match `cnf.x5t#S256`?
- **Authorization:** does the token have the scope and permissions for the requested resource?

If TLS is terminated at a load balancer, the backend may not directly see the client certificate. A clear trust boundary must then be designed:

- The gateway performs mTLS and validates the certificate.
- The gateway strips any externally sent certificate headers from the client.
- The gateway forwards the verification result over a protected internal channel, or re-establishes mTLS to the backend.
- The backend trusts only certificate identity data produced by the authenticated gateway.

Do not allow clients to send headers like `X-Client-Cert` and treat them as mTLS proof. If an attacker can set that header, the entire binding can be forged.

## 6. How Does the Authorization Server Bind Tokens?

Sender constraints must be applied during token issuance. If the authorization server simply issues a regular bearer access token and the resource server unilaterally demands an unbound key, neither party has a reliable way to determine which key is authorized.

### 6.1. With DPoP

1. The client generates a key pair and keeps the private key.
2. The client sends an authorization code or refresh token to the token endpoint along with a DPoP proof.
3. The authorization server verifies the proof and extracts the public JWK.
4. The authorization server computes the JWK thumbprint and embeds it in `cnf.jkt` of the access token.
5. The client uses the same private key to sign proofs when calling the resource server.

If the token endpoint returns a DPoP-bound access token, the response typically specifies token type `DPoP`. The client must retain the matching private key for the entire usage lifetime of the token.

### 6.2. With mTLS

1. The client connects to the token endpoint over TLS with a client certificate.
2. The authorization server validates the certificate against its trust configuration.
3. When issuing a certificate-bound token, the authorization server computes the certificate thumbprint and puts it in `cnf.x5t#S256`.
4. The client calls the resource server over TLS and presents the matching certificate.
5. The resource server compares the thumbprint against the claim in the token.

OAuth client authentication at the token endpoint and binding an access token to a certificate are related aspects that should not automatically be conflated. The system must explicitly configure which certificate authenticates the client, which certificate is bound into the token, and which certificate the resource server must require.

### 6.3. With Opaque Access Tokens

The resource server cannot directly read claims from an opaque token. It calls the introspection endpoint using the resource server's credentials and checks the response. If the authorization server returns `cnf`, the resource server uses that data to verify the binding.

Introspection responses must also be protected. Never call an arbitrary client-supplied endpoint, never trust unauthenticated responses, and never cache longer than policy permits. If caching token status or `cnf`, account for revocation and key rotation timings.

## 7. Key Management and Device Lifecycle

Sender-constrained tokens are only valuable when private keys are well protected. Keys should be generated per application, device, or session according to architecture; avoid sharing a single private key across multiple users or installations.

### 7.1. Storing Private Keys

For DPoP on devices:

- Prefer generating keys inside secure hardware or OS-protected keystores when supported by the platform.
- Mark keys as non-exportable whenever possible and compatible with requirements.
- Restrict key access permissions to the specific process or application that needs it.
- Avoid exporting private keys to files or storing them in configs, logs, or regular backups.
- Evaluate key availability after device locking, reboots, or biometric state changes.

For mTLS, client certificate private keys require similar protection. Deploying certificate provisioning, renewal, and revocation requires key governance and PKI processes.

Secure hardware strengthens key protection but offers no absolute guarantee. If an application or device is compromised, an attacker may attempt to invoke signing functions on the application's behalf without ever extracting the key.

### 7.2. Rotating and Replacing Keys

When a key is rotated, tokens bound to the old key do not automatically transfer to the new key. An appropriate workflow must be followed:

1. Generate the new key and verify usability.
2. Request the authorization server to issue new tokens bound to the new key via supported mechanisms.
3. Transition the application to the new token.
4. Revoke old tokens or bindings when no longer needed.
5. Delete the old key per policy and retain necessary audit events.

If an mTLS certificate is renewed, ensure new tokens are bound to the new certificate thumbprint. Old tokens may continue requiring the old certificate until expiration or revocation. Never swap a certificate client-side and expect old tokens to remain valid.

### 7.3. Lost Device or Suspected Key Compromise

When a device is lost or a key shows signs of compromise:

- Revoke associated refresh tokens, grants, or sessions at the authorization server.
- Revoke the certificate if using PKI and appropriate mechanisms exist.
- Stop issuing new tokens bound to the suspected key.
- Consider revoking active access tokens or shortening token lifetimes.
- Wipe local credentials if the application can still execute commands.
- Require re-authentication and establish a new binding on a trusted device.

Do not merely delete the token from the device and assume copies of the key or token elsewhere vanish as well. Server-side revocation and certificate/key lifecycle management are essential.

## 8. Limitations and Residual Risks

Sender constraints reduce the usability of an isolated stolen token, but they do not replace other security layers.

**Compromised device:** Malware can read tokens, call the application to sign DPoP proofs, or control the process holding the key. Secure hardware reduces key extraction risk but cannot prevent all forms of signing abuse.

**Key and token compromised together:** If an attacker obtains both, binding no longer prevents usage. Anomaly detection, short lifetimes, and revocation are needed.

**Incomplete proof checks:** If a server verifies only the DPoP signature while skipping thumbprint, `ath`, URI, or replay caching, proofs can be misused out of context.

**Fallback to bearer:** If an endpoint accepts a key-bound token without requiring a proof or certificate, an attacker can bypass the protection. Never silently downgrade to `Bearer` when a proof is invalid.

**Untrusted proxies:** Client-supplied forwarded certificate or URI headers can corrupt verification outcomes. Trust boundaries and proxy configurations must be controlled.

**Clock skew:** DPoP validates `iat`, so skewed clocks can cause valid requests to fail or widen the replay window. Time synchronization and bounded clock skew are required.

**Unprotected TLS:** DPoP does not replace TLS. Tokens, proofs, and request data still need transport protection.

**Flawed authorization:** Valid binding only proves the sender holds the matching key. The API must still verify issuer, audience, scope, tenant, and per-resource permissions.

## 9. Comparing mTLS and DPoP

| Criterion | mTLS Certificate-Bound Token | DPoP-Bound Token |
|---|---|---|
| Proof of Possession | Client certificate in TLS handshake | JWT proof signed with private key |
| Binding Data | `cnf.x5t#S256` | `cnf.jkt` |
| Compared Identifier | SHA-256 thumbprint of X.509 certificate | JWK thumbprint of public key |
| Operating Layer | TLS transport | HTTP/application |
| API Call Header | Typically `Authorization: Bearer` with mTLS | `Authorization: DPoP` with `DPoP` header |
| Operations | Requires PKI, certificate issuance, and management | Requires key, proof, nonce, and replay cache management |
| Infrastructure | Suitable when system controls TLS client authentication | Useful for public clients and environments where mTLS is hard to deploy |
| Primary Risks | Private key/certificate leak or proxy misconfiguration | Private key leak, proof replay, or incomplete proof checks |

The choice depends on the client and infrastructure:

- Backend services or enterprise environments controlling PKI and TLS may fit mTLS well.
- Native apps or public clients can use DPoP if they can securely hold private keys and sign proofs.
- Systems with diverse client types can support both, provided they clearly define how tokens are bound per method and how the resource server validates them.

Do not conclude that DPoP is always more secure than mTLS or vice versa. Implementation quality, key protection, replay controls, and infrastructure configuration determine real-world effectiveness.

## 10. Common Implementation Mistakes

### Decoding Only to Read `cnf`

**Mistake:** The API decodes the JWT, reads `cnf.jkt`, and trusts the indicated key.

**Risk:** An attacker can alter the payload or swap tokens to inject a key they control.

**Fix:** Verify the JWT signature and standard claims before using `cnf`; for opaque tokens, use authenticated introspection.

### Checking Proof Without Comparing Thumbprint

**Mistake:** The DPoP proof has a valid signature so the API accepts it without comparing the public key against `cnf.jkt`.

**Risk:** Any arbitrary key can generate a valid proof for a token that does not belong to it.

**Fix:** Compute the JWK thumbprint of the public key in the proof and compare it strictly with `cnf.jkt`.

### Skipping `ath` or URI Checks

**Mistake:** The API verifies the proof signature but ignores `ath`, `htm`, or `htu`.

**Risk:** A proof can be paired with a different access token or reused in a different request.

**Fix:** Check the access token hash, method, and URI per DPoP rules; also check timestamp, `jti`, and `nonce` where applicable.

### Not Recording Used `jti` Values

**Mistake:** The server checks `iat` only and lacks a replay cache.

**Risk:** An attacker can replay the proof within its valid time window.

**Fix:** Use a unique `jti` and record used proofs across the acceptance window, coordinated across resource server instances.

### Checking Only That Certificate Thumbprint Matches

**Mistake:** The API compares thumbprints without verifying the chain, expiration, or certificate status.

**Risk:** Untrusted or expired certificates might be accepted if binding data is mishandled.

**Fix:** Perform full PKI and TLS client authentication verification first, then compare `cnf.x5t#S256`.

### Trusting Client-Supplied Certificate Headers

**Mistake:** The backend accepts `X-Client-Cert` from any request and treats it as a verified certificate.

**Risk:** A client can fabricate the header to spoof a certificate identity.

**Fix:** Trust only data generated by a trusted mTLS gateway after the gateway strips externally supplied headers of the same name and transmits over a protected internal channel.

### Falling Back to Bearer When Proof Fails

**Mistake:** If the DPoP proof is missing or invalid, the API retries validating the same token as `Bearer`.

**Risk:** An attacker only needs the token to bypass the sender constraint.

**Fix:** DPoP-bound tokens must require valid proofs. mTLS tokens must require matching certificates. Never downgrade mechanisms.

### Sharing One Key Across Multiple Devices

**Mistake:** A single DPoP private key or certificate is installed across all devices.

**Risk:** A single compromised device exposes the key for all users and makes per-device revocation difficult.

**Fix:** Generate dedicated keys per device, installation, or session per governance model; manage revocation and rotation independently.

## 11. Sender-Constrained Token Audit Checklist

| Area | Verification Question |
|---|---|
| Token validation | Is the token's signature or introspection verified before reading `cnf`? |
| Binding type | Does the system know whether the token uses DPoP or mTLS without confusing `jkt` and `x5t#S256`? |
| DPoP signature | Does the proof have valid `typ`, `alg`, and signature? |
| DPoP binding | Does the public JWK thumbprint match `cnf.jkt`? |
| DPoP request | Are `htm`, `htu`, `iat`, `jti`, `ath`, and `nonce` checked as required? |
| Replay | Is a replay cache shared across instances where needed? |
| mTLS certificate | Are the certificate chain, expiration, usage, and revocation status verified? |
| mTLS binding | Does the certificate thumbprint match `cnf.x5t#S256`? |
| Proxy | Are forwarded certificate and URI headers trusted only from authenticated proxies? |
| Key storage | Are private keys protected with an appropriate keystore or HSM? |
| Lifecycle | Are processes in place for rotation, revocation, and lost-device handling? |
| Failure handling | Are missing or invalid proofs/bindings rejected without falling back to bearer? |
| Authorization | After binding, does the API still enforce audience, scope, and resource permissions? |
| Observability | Do logs strip tokens, private keys, sensitive proofs, and certificate material? |

Security tests should include:

1. Access token with tampered `cnf` claim or invalid signature.
2. DPoP proof signed with a key different from `cnf.jkt`.
3. DPoP proof with `htm` or `htu` mismatching the request.
4. `ath` mismatching the sent access token.
5. Previously used `jti` or `iat` outside the allowed window.
6. Wrong, missing, or expired nonce when the server requires a nonce.
7. mTLS certificate with a thumbprint different from `cnf.x5t#S256`.
8. Expired, untrusted, or revoked certificate.
9. Gateway receiving forged certificate headers from an external client.
10. Sender-constrained token sent without proof/certificate and not falling back to `Bearer`.
11. Key rotated while old tokens remain bound to the old key.
12. Resource server running multiple instances with an inconsistent replay cache.

## 12. Real-World Scenario

An order management application used bearer access tokens to call APIs. During an incident investigation, the team discovered the `Authorization` header appearing in a proxy's logs. The token was still valid and carried customer data read scopes. Anyone obtaining the logs could try using the token from another machine.

The team migrated to DPoP-bound access tokens. The app generated a dedicated key pair on the device, sent proofs to the token endpoint, and received access tokens with the matching `cnf.jkt`. On every API call, the app created a fresh DPoP proof bound to the method, URI, and access token.

The resource server verified the access token, checked the proof signature, computed the JWK thumbprint, and matched it against `cnf.jkt`. The server also validated `htm`, `htu`, `iat`, `jti`, `ath`, and nonces per policy. When the team tested sending a stolen token without the private key, the request was rejected. When a proof was replayed, the replay cache caught the reused `jti`.

In another backend system, the team used mTLS certificate-bound tokens. Tokens were bound to the client certificate thumbprint. The API accepted the token only when the TLS connection presented the matching verified certificate. A token copied to a machine lacking the corresponding private key could not be used successfully.

Both mechanisms achieved the same goal via two different forms of proof. The team maintained sensible token lifetimes, protected keys, managed revocation, and enforced business authorization at the API. Sender constraints added proof of key possession to token usage; they did not replace authorization decisions.

## 13. Self-Check

**Scenario 1:** Does an access token having `cnf.jkt` mean the resource server can accept requests without a DPoP proof?

No. `cnf.jkt` only identifies the public key bound to the token. The client must still prove possession of the private key with a valid proof, and the resource server must match the thumbprint.

**Scenario 2:** A DPoP proof has a valid signature, but it was signed with a key different from the one in `cnf.jkt`. Should the request be accepted?

No. The proof proves possession of a key, but not the key bound to the access token. The resource server must reject it.

**Scenario 3:** An mTLS certificate has a thumbprint matching `cnf.x5t#S256`, but the certificate chain is untrusted. Should it be accepted?

No. Thumbprint binding does not replace PKI validation. The certificate must be verified against the trust store, expiration, usage, and revocation policy.

**Scenario 4:** A properly signed DPoP proof has a valid `iat`, but its `jti` already appears in the replay cache. What should the server do?

Reject the proof because it has already been used. Each proof must have a unique identifier, and the server must prevent replays within the acceptance window.

**Scenario 5:** An API receives a DPoP-bound token, but the `DPoP` header is missing. Can it try validating the token as `Bearer` to improve compatibility?

No. Doing so defeats the sender constraint. The API must reject requests missing proof of key possession for the mechanism required by the token.

## 14. Key Principles to Remember

- `cnf` indicates the key or certificate bound to a token; it does not itself prove key possession.
- The resource server must verify the token before trusting `cnf`.
- For DPoP, `cnf.jkt` must match the JWK thumbprint of the public key in the verified proof.
- For mTLS, `cnf.x5t#S256` must match the thumbprint of the client certificate verified in TLS.
- DPoP requires verifying signature, method, URI, timestamp, `jti`, `ath`, and `nonce` where applicable.
- mTLS requires verifying certificate chain, usage, expiration, status, and proof of private key possession.
- Never fall back a sender-constrained token to `Bearer` when the proof or certificate is invalid.
- Protect private keys, manage rotation and revocation, and continue enforcing audience, scope, and business permissions at the API.
