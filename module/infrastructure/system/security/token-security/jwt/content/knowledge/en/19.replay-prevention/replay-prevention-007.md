# The cnf Claim and Its Relationship to the Token Holder's Key

Standard JWTs are commonly used as bearer tokens: any party holding the token can send it to the resource server within its granted lifetime and scope. If a token is copied from logs, browser storage, a device, or a compromised connection, an attacker can replay the token without knowing the user's password. The **confirmation claim `cnf`** allows the issuer to bind a token to a key or credential belonging to the token holder. The presenter must then prove possession of the corresponding key rather than simply sending the JWT string.

This lesson belongs to the **Replay Prevention** chapter of the **Security - JSON Web Token (JWT)** module. It focuses on the relationship between the `cnf` claim, the token holder's public key, and proof-of-possession, applying to general security systems independently of programming language or framework.

## 1. Objectives and Principles

After this lesson, the reader will be able to:

1. Distinguish an issuer's JWT signing key from a token holder's proof-of-possession key.
2. Explain the role of the `cnf` claim and common forms of key binding.
3. Understand `cnf.jwk`, `cnf.jkt`, and `cnf.x5t#S256` across relevant profiles.
4. Describe how DPoP and mTLS prove the caller possesses the key bound to the token.
5. Design flows for token issuance, token presentation, and proof verification.
6. Detect replay, key substitution, bearer fallback, and certificate/proxy misconfigurations.
7. Manage holder key lifecycle, rotation, revocation, and token transitions.

**Principle:** the JWT signature verifies the token was issued by the issuer; `cnf` identifies the key that the token presenter must prove possession of. These are two distinct roles, and both must be checked before granting access.

## 2. Bearer Tokens and Proof-of-Possession

With a bearer token, usage rights depend solely on possessing the token. The server does not ask the caller to prove another secret or private key.

With proof-of-possession (PoP), the token is bound to a holder's key. When calling an API, the holder must generate a proof using the corresponding private key or establish a TLS connection using the certificate bound to the token.

| Characteristic | Bearer Token | Key-Bound Token (PoP) |
| --- | --- | --- |
| Usage requirement | Holding a valid token | Holding a valid token and proving possession of the bound key |
| When only the token is stolen | Attacker can replay within valid lifetime/scope | Attacker lacking the private key/certificate generally cannot generate a valid proof |
| Additional component | No per-request proof required | DPoP proof, mTLS client certificate, or equivalent PoP mechanism |
| Operations | Simpler | Requires managing holder keys, proof validation, and replay defenses |
| Limitation | Token is a transferable credential | Does not protect if the private key is also stolen or the attacker controls signing operations |

PoP reduces the value of an isolated stolen token copy. It does not automatically stop malware, XSS, or attackers controlling a device from using the valid key itself to create proofs.

## 3. Two Keys with Different Roles

A JWT can involve at least two key pairs:

1. **Issuer signing key:** the authorization server/issuer's private key used to sign JWTs; the resource server uses the issuer's public key to verify the signature.
2. **Holder key:** the client, device, or workload's private key; its public key or thumbprint is embedded in the token via `cnf`.

Example:

~~~text
Authorization Server:
  issuer_private_key -> signs JWT

JWT:
  iss = https://id.example.test/
  sub = user-123
  aud = orders-api
  cnf = key info of the token holder

Client / token holder:
  holder_private_key -> generates proof for request

Resource Server:
  issuer_public_key -> verifies JWT signature
  cnf + holder proof -> verifies the presenter owns the registered key
~~~

Do not confuse `cnf` with the `kid` of the issuer signing key. `kid` in the JOSE header usually helps select the key to verify the JWT's signature; `cnf` binds the token to the holder's key or credential.

Ordinarily, never reuse an issuer signing key as a holder key. The two keys serve different principals, purposes, and lifecycles; separate permissions and manage them independently.

## 4. What Is the Confirmation Claim `cnf`?

`cnf` is a registered claim defined in RFC 7800. This claim carries confirmation key details or the confirmation method that the JWT presenter must prove possession of. `cnf` is typically a JSON object; specific members depend on the binding method and protocol profile.

Illustrative example with a public JWK:

~~~json
{
  "iss": "https://id.example.test/",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1794859200,
  "cnf": {
    "jwk": {
      "kty": "EC",
      "crv": "P-256",
      "x": "base64url-public-x",
      "y": "base64url-public-y"
    }
  }
}
~~~

The JWT issuer signs the entire payload, so `cnf` is protected by the issuer's signature. The resource server trusts the `cnf` value only after verifying the JWT and validating issuer, audience, expiration, and relevant policies.

`cnf` **is not a proof**. It only states which key must be used to produce the proof. The proof is sent or demonstrated in the request according to the chosen PoP mechanism.

## 5. Ways to Represent Keys in `cnf`

Different profiles and extensions define members suited to their confirmation method. Common forms:

| Member | Meaning | Typical Profile/Application |
| --- | --- | --- |
| `jwk` | Contains the holder's public JSON Web Key | General confirmation method per RFC 7800 |
| `jkt` | JWK thumbprint of the holder's public key | DPoP per RFC 9449 |
| `x5t#S256` | SHA-256 thumbprint of the client X.509 certificate | OAuth mutual-TLS certificate-bound access token per RFC 8705 |

Do not pick a member arbitrarily and assume every client/verifier understands it. Issuer, client, and resource server must agree on the same profile and proof generation rules.

### 5.1. `cnf.jwk`: Embedding the Public Key in the Token

`jwk` contains the holder's public key. The verifier can use this key to verify proofs signed by the corresponding private key.

Example:

~~~json
{
  "cnf": {
    "jwk": {
      "kty": "EC",
      "crv": "P-256",
      "x": "public-coordinate-x",
      "y": "public-coordinate-y"
    }
  }
}
~~~

Only public parameters belong in the token. For EC, never include the private scalar `d`; for RSA, never include private parameters; for OKP, never include the private key `d`. A public JWK is not secret, yet its key type, curve, algorithm, and size must still be validated.

### 5.2. `cnf.jkt`: Referencing via JWK Thumbprint

Instead of embedding the entire public JWK, a token can carry the key's thumbprint. DPoP uses `cnf.jkt` to bind the access token to the public key used during the DPoP flow.

The thumbprint is computed according to the JWK canonicalization rules in RFC 7638, typically using SHA-256 and Base64url encoding. It represents the public key; it is not an arbitrary hash of serialized JWK JSON.

Example:

~~~json
{
  "cnf": {
    "jkt": "base64url-sha256-jwk-thumbprint"
  }
}
~~~

When the client sends a DPoP proof, the resource server extracts the public JWK from the proof's protected header, computes its thumbprint per RFC 7638, and compares it against `cnf.jkt` in the access token.

### 5.3. `cnf.x5t#S256`: Binding to a Certificate

In OAuth mutual-TLS certificate-bound access tokens, `cnf.x5t#S256` carries the SHA-256 thumbprint of the client certificate. The resource server retrieves the client certificate authenticated during the TLS handshake and compares its thumbprint with the claim in the token.

Example:

~~~json
{
  "cnf": {
    "x5t#S256": "base64url-sha256-client-certificate-thumbprint"
  }
}
~~~

This is the thumbprint of the **client certificate** used to prove the caller's identity/key, not the server's TLS certificate. The resource server must know which certificate was actually authenticated on the active connection.

## 6. Flow for Binding a Token to a Holder Key

A PoP flow typically consists of these stages:

1. **Holder creates or holds a key:** the client/device/workload generates a key pair or holds a client certificate; the private key stays inside the holder's environment.
2. **Holder registers public key or certificate:** the public key, thumbprint, or corresponding proof is sent during the authorization/token flow.
3. **Issuer authenticates the request:** the issuer verifies the client/user/grant and checks the holder's key possession per profile.
4. **Issuer issues the token:** the JWT contains the corresponding `cnf` and is signed by the issuer.
5. **Holder sends a request:** the client sends the access token alongside a proof or establishes an mTLS connection using the bound certificate.
6. **Resource server verifies:** validates the JWT signature/claims, checks `cnf`, and verifies the proof/certificate.
7. **Resource server prevents replay:** validates freshness, nonces, request binding, or proof state per profile.

Do not accept a self-asserted public key from a client and copy it into `cnf` without verifying that the request belongs to the rightful client/grant. If an attacker can swap the public key during token issuance, PoP binding loses its purpose.

## 7. DPoP: Using a Proof JWT to Prove Key Possession

Demonstrating Proof of Possession (DPoP) is an OAuth mechanism binding an access token to a client's public key. The client signs a DPoP proof JWT with the corresponding private key for the request. The issued access token can carry `cnf.jkt` containing that public key's thumbprint.

### 7.1. Structure of a DPoP Proof

A DPoP proof is a separate JWT with headers and claims per RFC 9449. The header typically contains:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "public-coordinate-x",
    "y": "public-coordinate-y"
  }
}
~~~

The proof is signed with the private key matching the public JWK in the header. Important claims include:

| Claim | Role |
| --- | --- |
| `jti` | Unique identifier of the proof, supporting replay detection. |
| `htm` | HTTP method of the request, e.g., POST. |
| `htu` | Target HTTP URI per DPoP rules, excluding query and fragment. |
| `iat` | Timestamp when the proof was created. |
| `nonce` | Server-issued challenge value when required by profile/flow. |
| `ath` | Hash of the access token in DPoP proofs sent to protected resources. |

Do not use a DPoP proof as an access token. A proof binds a request to the holder key and request context; the access token carries the issuer-granted access permissions.

### 7.2. Relationship Between `cnf.jkt` and the Proof

Suppose an access token contains:

~~~json
{
  "cnf": {
    "jkt": "thumbprint-of-client-public-key"
  }
}
~~~

The client creates a DPoP proof with the public JWK in its header. The resource server:

1. Verifies the access token using the issuer public key.
2. Reads `cnf.jkt` only after the token is verified.
3. Computes the JWK thumbprint of the public key in the DPoP proof.
4. Compares that thumbprint with `cnf.jkt`.
5. Verifies the proof signature using the corresponding public key.
6. Validates request method, target URI, timestamp, nonce if present, and `ath`.
7. Verifies the proof has not already been accepted under the replay policy.

If the thumbprints do not match, the proof does not belong to the key bound to the access token, and the request must be rejected.

### 7.3. `ath` Binds the Proof to the Access Token

When a DPoP proof is sent to a protected resource, the `ath` claim binds the proof to that specific access token. The value is computed as SHA-256 over the ASCII bytes of the access token, then Base64url-encoded per RFC 9449.

This prevents taking a valid proof for one token and arbitrarily pairing it with another access token. The resource server must recompute and compare it per standard rules; never trust a client-supplied `ath` without verifying it.

### 7.4. Example DPoP Request

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <access-token>
DPoP: <signed-dpop-proof-jwt>
~~~

The Authorization scheme is `DPoP` in a DPoP flow, not `Bearer`. The resource server must demand the proper proof and never silently accept the same access token as a bearer token when the proof is missing or invalid.

## 8. mTLS-Bound Access Tokens

Mutual TLS (mTLS) authenticates both server and client during the TLS handshake. With certificate-bound access tokens, the authorization server binds the access token to the client certificate used during token issuance.

### 8.1. High-Level Flow

1. Client possesses a private key and X.509 certificate.
2. Client establishes a TLS connection and proves possession of the private key via the handshake.
3. Authorization server verifies the client certificate against trust policy.
4. Authorization server issues a token containing the certificate's `cnf.x5t#S256`.
5. Client sends the access token over a matching mTLS connection.
6. Resource server verifies the client certificate on the connection and compares its thumbprint against the claim.

### 8.2. Certificate Verification

The resource server must verify:

- The TLS handshake successfully authenticated the client certificate.
- Certificate chain, validity, usage, and trust policy are satisfied.
- The certificate's SHA-256 thumbprint matches `cnf.x5t#S256`.
- The certificate belongs to the expected client/credential profile and has not been revoked per policy.
- Token is unexpired, and issuer/audience/scopes are valid.

An HTTP header containing a self-reported certificate fingerprint from the client is not mTLS proof. Proof must come from an authenticated TLS connection.

### 8.3. TLS Termination at Proxies

If a load balancer or reverse proxy terminates TLS before the resource server, the backend may not directly observe the TLS client certificate. In that case:

- The proxy must authenticate the client certificate.
- Certificate details are forwarded to the backend over a trusted, integrity-protected channel.
- The proxy must strip/overwrite any certificate headers sent by external clients.
- The backend trusts metadata only from authenticated proxies, never headers of the same name from arbitrary sources.
- Consider mTLS between proxy and backend or equivalent attestation mechanisms.

If the certificate cannot be proven at the original connection, never treat the request as mTLS-bound merely because a header carries a thumbprint.

## 9. Comparing DPoP and mTLS

| Criterion | DPoP | mTLS-Bound Token |
| --- | --- | --- |
| Proof | JWT proof signed per request | Client certificate authenticated in TLS handshake |
| Holder key | Client's asymmetric key | Private key corresponding to client certificate |
| Token binding | `cnf.jkt` | `cnf.x5t#S256` |
| Request binding | Method, URI, timestamp, token hash, and nonce per profile | TLS connection/certificate; does not bind proofs to individual HTTP methods/URIs like DPoP |
| Infrastructure | Client generates proofs and server verifies | Requires end-to-end TLS client authentication across proxies/gateways |
| Best suited for | Public clients, native apps, and certain SPA/API flows | Workload/service-to-service and certificate-managed environments |
| Replay control | `jti`, `iat`, nonce, `ath`, and replay cache | Bound to private key/certificate possession; still requires TLS/session policies |
| Operations | Client key management and proof validation | PKI management, certificate issuance, renewal, and TLS termination |

Both mechanisms aim to reduce the usability of an isolated stolen token. The choice depends on clients, TLS infrastructure, private key protection capability, and operational needs.

## 10. Verification Order at the Resource Server

The resource server should enforce a clear, fail-closed sequence:

1. Identify the token profile and sender-constraining method required by the endpoint.
2. Parse the JWT with size/structure limits; do not use claims before verification.
3. Verify issuer signature, algorithm allowlist, `iss`, `aud`, `exp`, `nbf`, and policy claims.
4. Require `cnf` with valid structure and the profile's expected member.
5. Obtain holder proof from the DPoP proof or TLS client certificate.
6. Compare the key thumbprint/certificate thumbprint with `cnf`.
7. Verify the proof signature or TLS client authentication.
8. Check request binding, freshness, nonce, and replay state.
9. Check scopes/permissions and business policies.
10. Only then execute side effects or return protected data.

Never skip PoP and fall back to bearer mode if the proof is missing, invalidly signed, mismatched in thumbprint, or mismatched with the request. An endpoint requiring sender-constrained tokens must enforce that requirement on every request within the profile.

## 11. Replay Protection for DPoP Proofs

Proof JWTs can also be stolen and replayed. Therefore, checking only the proof signature is insufficient.

Controls:

- `iat`: accept proofs only within a short time window per policy.
- `jti`: require a unique proof identifier.
- Replay cache: record composite keys such as holder thumbprint and accepted `jti` during the relevant window.
- Nonce: server can require proofs to carry a fresh nonce to curb pre-generated proofs or out-of-flow replays.
- `htm` and `htu`: proof must bind to the actual request method and URI.
- `ath`: proof at the resource server must bind to the exact access token.

A replay cache in a multi-instance system requires atomic check-and-write operations. If each instance keeps a separate cache, the same proof could be sent to another instance and accepted again. Use a distributed store or request partitioning with equivalent guarantees.

Replay entry retention must cover the period during which the proof can still be accepted, accounting for clock skew and nonce policy. Do not keep indefinitely if unneeded; nor delete prematurely.

## 12. Selecting and Protecting Holder Keys

The holder key determines the strength of PoP binding. Embedding a public key in `cnf` helps little if the private key is easily copied or shared across all clients.

### 12.1. Requirements for the Key Pair

- Use algorithms and key sizes/curves allowed by the profile.
- Generate private keys via a CSPRNG or OS/KMS/HSM security primitives.
- Keep private keys in secure storage or hardware when feasible.
- Never transmit private keys to the authorization server or resource server.
- Never write private keys to logs, telemetry, crash dumps, or unprotected backups.
- Use dedicated keys per client/device/workload or appropriate trust boundary.
- Never reuse an issuer signing key as a holder key.

### 12.2. Hardware-Backed and Non-Exportable Keys

Devices can store private keys inside Secure Enclave, TPM, hardware keystores, or HSMs. Non-exportable keys make extracting raw private material harder, though they do not stop a compromised application from invoking signing APIs. Enforce invocation permissions, attestation if supported by the profile, and anomalous usage detection.

### 12.3. One Key for Multiple Tokens

A single holder key can bind multiple access tokens within the same client/session if policy permits. However, consider:

- Blast radius if the key is compromised.
- Ability to revoke tokens per individual grant.
- Correlation across applications or tenants.
- How to rotate keys without disrupting all active sessions.

Do not share one private key across multiple users or organizations simply to reduce key count.

## 13. Token Issuance and Verifying Key Possession

The issuer must know that the public key in `cnf` genuinely belongs to the authenticated client/grant. How this is verified depends on the profile:

- With DPoP, the client sends a proof to the token endpoint; the authorization server verifies the proof and extracts the public key/thumbprint.
- With mTLS, the authorization server verifies the client certificate in the TLS handshake and binds the token to the certificate.
- With other JWK mechanisms, the issuer needs an appropriate registration/attestation or proof-of-possession step before trusting the public key.

Never allow a client to send an arbitrary `cnf` in a request and have the issuer copy it directly into the access token without verifying the link between key and client. If an attacker can bind a token for someone else's grant to an attacker-controlled public key, binding fails to protect the true principal.

`cnf` must be constructed from verified results at the authorization server and signed inside the token. The resource server must never accept a client-sent `cnf` header overriding the signed claim.

## 14. Key Rotation and Changing Holder Keys

Issued tokens are bound to specific key material or certificates. When the holder changes keys, old tokens do not automatically transfer to the new key.

Reference workflow:

1. Holder generates a new key pair/certificate.
2. Client re-runs authentication/key registration per profile.
3. Authorization server issues a new token with `cnf` matching the new key.
4. Client switches requests to the new token and new proof.
5. Old tokens remain valid strictly with the old key until expired or revoked.
6. Once the transition window closes, revoke old credentials and retire the key/certificate per policy.

If the old private key is compromised, do not wait for normal TTL expiry. Revoke associated tokens/grants, stop trusting the key binding, and issue new tokens after re-authentication.

### 14.1. Certificate Renewal in mTLS

Certificate renewal typically produces a new certificate with a different thumbprint, even if subject attributes remain identical. Tokens bound to the old thumbprint are not automatically accepted on connections using the new certificate. Clients need tokens bound to the new certificate or a profile-supported transition mechanism.

## 15. Revocation and Handling Holder Key Compromise

Scenarios:

- Access token exposed while the holder private key remains safe.
- Holder private key exported or copied.
- Application compromised and attacker can invoke signing operations.
- Client certificate stolen or misissued.
- Proxy/TLS termination misrepresenting certificate identity.

Response should include:

1. Identify affected issuer, client, tokens/grants, key thumbprint, or certificate serial/thumbprint.
2. Revoke tokens, refresh-token families, client credentials, or certificates within the blast radius.
3. Block issuing new tokens bound to the compromised holder key.
4. Update trust/revocation state and caches at resource servers.
5. Generate new keys/certificates and issue fresh tokens after authentication.
6. Investigate requests/proofs used during the compromise window.
7. Check whether other applications or tenants share the same key.

If only the access token leaked while the attacker lacks the holder key, PoP can prevent replay. Even so, assess the leak source and revoke the token if there is any risk the attacker obtained the private key or can invoke the signer.

## 16. Protection Limits and Scenarios Where PoP Is Insufficient

PoP raises the bar for attackers, but does not turn the client into an invulnerable environment.

- **Stolen private key:** an attacker holding both token and key can generate valid proofs.
- **XSS or malware controlling the client:** an attacker can call key signing APIs even when the key is non-exportable.
- **Request relay:** an attacker can forward requests to a legitimate client/device holding the key if the application can be driven remotely.
- **Broken request binding:** if the server fails to properly check method, URI, token hash, or nonce, proofs can be used out of context.
- **Unshared replay cache:** proofs can be replayed across other instances.
- **Misconfigured TLS proxy:** backend trusts forged client-sent certificate headers.
- **Bearer fallback:** endpoints accepting tokens when proofs are missing nullify binding.
- **Shared keys:** compromising one client impacts many tokens/clients sharing that key.

For browser clients, PoP does not replace XSS defense and CSRF defense. Malicious JavaScript in the same origin can drive the application and ask the key to sign proofs; automatically sent cookies still require appropriate CSRF policies.

## 17. Verification Errors and Handling

| Situation | Handling |
| --- | --- |
| Token lacks `cnf` while endpoint requires PoP | Reject; do not downgrade to bearer. |
| Malformed `cnf` or missing required member | Reject and log internal reason code. |
| DPoP proof lacks valid public JWK | Reject proof. |
| JWK thumbprint mismatches `cnf.jkt` | Reject request. |
| Invalid DPoP proof signature | Reject request. |
| `htm` or `htu` mismatches request | Reject request. |
| `ath` mismatches access token | Reject request. |
| Proof too old or `iat` violates policy | Reject request. |
| `jti` already used | Reject replay. |
| Required nonce missing/wrong | Reject or re-challenge per profile. |
| mTLS certificate thumbprint mismatches `cnf.x5t#S256` | Reject request. |
| Backend cannot verify certificate metadata from proxy | Reject per fail-closed policy. |
| Holder key revoked | Reject token/proof per revocation policy. |

Public responses should follow protocol-appropriate errors without leaking thumbprints, internal key IDs, comparison details, or cache state. Internal logs can record reason codes and normalized key references, never raw tokens or private material.

## 18. End-to-End DPoP Example

Suppose a mobile client generates an EC key pair. The private key is kept in secure storage; the public key is used in DPoP proofs.

**Step 1 — Token Issuance**

- Client sends a token request with a DPoP proof.
- Authorization server verifies the proof and extracts the JWK thumbprint.
- Authorization server issues a JWT access token containing `cnf.jkt`.

**Step 2 — API Call**

- Client sends the access token in `Authorization: DPoP`.
- Client generates a fresh proof JWT for the current method and URI.
- The proof is signed with the holder's private key and contains `jti`, `htm`, `htu`, `iat`, `ath`, plus `nonce` if required.

**Step 3 — Resource Server Verification**

- Verify issuer signature and access token claims.
- Compute the thumbprint of the public JWK in the DPoP proof.
- Compare against `cnf.jkt`.
- Verify proof signature and request binding.
- Validate `ath`, freshness, nonce, and replay cache.
- Validate scopes/permissions before executing the action.

If an attacker merely copies the access token without the private key, the attacker cannot forge a valid proof for a new request. If an attacker replays an intercepted proof, `jti`, freshness, nonce, and request binding help detect or limit reuse.

## 19. End-to-End mTLS Example

Suppose a workload calls an internal API over mTLS:

1. Workload holds a client certificate and private key.
2. Authorization server verifies the certificate during the TLS handshake when issuing the token.
3. Signed access token includes `cnf.x5t#S256` holding the certificate thumbprint.
4. Workload calls the resource server over mTLS using the corresponding certificate.
5. Resource server validates the token, obtains the client certificate from the authenticated TLS session, and computes its thumbprint.
6. If the thumbprint matches the claim, proceed to check audience, scopes, and policy.
7. If the certificate differs, the request is rejected even though the bearer token has a valid signature.

When a proxy terminates TLS, the backend may only use certificate metadata if the proxy authenticated the certificate and passed metadata over a trusted channel. Client-supplied headers are not evidence.

## 20. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Remediation |
| --- | --- | --- |
| Confusing issuer signing key with holder key | Wrong key used to verify proofs or exposing token signing rights. | Separate key purpose, owner, and lifecycle. |
| Treating `cnf` as proof | Claim present without requiring the holder to prove key possession. | Verify DPoP proof or mTLS certificate on requests. |
| Trusting `cnf` before verifying JWT signature | Attackers can alter binding claims. | Read claims only after the JWT is verified. |
| Trusting arbitrary public JWKs in requests | Attackers pick their own key and sign proofs with it. | Compare thumbprint against signed `cnf` inside the token. |
| Putting private keys inside `cnf.jwk` | Exposes holder key to any party reading the token. | Include public parameters only. |
| Using `kid` instead of thumbprint binding | `kid` is a lookup hint, not a standardized thumbprint binding of key material. | Use `jkt` or `x5t#S256` per profile. |
| Allowing bearer fallback when proof fails | Attackers can bypass PoP. | Fail closed for tokens/profiles requiring sender-constraining. |
| Skipping DPoP `ath` validation | Proofs could be paired with a different access token. | Recompute and verify `ath` per RFC 9449. |
| Missing replay cache for `jti` | Stolen proofs can be replayed within the freshness window. | Shared replay cache or equivalent atomic mechanism. |
| Trusting client-sent certificate headers | Attackers self-assert certificate thumbprints. | Trust certificates only from TLS handshake or authenticated proxies. |
| Sharing holder keys across many clients | Compromising one client affects many tokens. | Separate keys per client/device/trust boundary. |
| Rotating holder keys while keeping old tokens | `cnf` no longer matches current key. | Issue new tokens and transition in a controlled manner. |

## 21. Implementation Checklist

**Tokens and key binding**

- [ ] Clearly distinguish issuer signing keys and holder keys.
- [ ] `cnf` is generated by the issuer and protected by the JWT signature.
- [ ] `jwk`, `jkt`, or `x5t#S256` members match the active profile.
- [ ] No private key material exists in JWTs or public JWKs.
- [ ] Holder keys are bound to the proper client/grant after verifying possession.

**DPoP**

- [ ] Proofs use header `typ=dpop+jwt` and an allowed asymmetric algorithm.
- [ ] Proof JWK thumbprint matches `cnf.jkt`.
- [ ] Proof signature is verified.
- [ ] `htm`, `htu`, `iat`, `jti`, `ath`, and nonce are checked per profile.
- [ ] Replay cache operates consistently across multiple instances.
- [ ] No bearer fallback when proofs are missing or invalid.

**mTLS**

- [ ] Client certificates are verified in the TLS handshake.
- [ ] Certificate thumbprint matches `cnf.x5t#S256`.
- [ ] TLS termination/proxies pass certificate metadata over trusted channels.
- [ ] Client-supplied certificate headers are stripped or overwritten at the trust boundary.
- [ ] Certificate renewal and revocation include processes for issuing new tokens.

**Lifecycle and operations**

- [ ] Private holder keys are protected and never logged.
- [ ] Processes exist for rotation, revocation, and handling compromise.
- [ ] Tests cover stolen tokens lacking the holder key.
- [ ] Tests cover proof replay, key mismatch, and certificate mismatch.
- [ ] Logs use safe reason codes without writing JWTs or private material.

## 22. Standard References

- [RFC 7800 — Proof-of-Possession Key Semantics for JSON Web Tokens (JWTs)](https://www.rfc-editor.org/rfc/rfc7800): the confirmation claim `cnf` and ways to represent holder keys.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): how to compute canonical JWK thumbprints.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof JWTs, `cnf.jkt`, `ath`, nonces, and replay considerations.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and `cnf.x5t#S256`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures protecting JWTs/JWS.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): public key representation and JWK members.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security best practices.

**Remember:** the issuer signs the JWT with the issuer's key; `cnf` binds the token to the holder's key. DPoP verifies the proof JWT and `cnf.jkt` thumbprint; mTLS verifies the client certificate and `cnf.x5t#S256`. Accept the token only after verifying both the issuer's token and proof of key possession, while enforcing freshness, anti-replay, and holder key lifecycle controls.
