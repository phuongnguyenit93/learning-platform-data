# Token Signing Keys

## Learning Objectives

After this lesson, you will be able to:

- Explain how token signing keys protect the integrity and issuer authenticity of tokens.
- Distinguish signing tokens with HMAC from signing with an asymmetric private key.
- Distinguish signed tokens (JWS) from encrypted tokens (JWE), and understand that signatures do not conceal payloads.
- Choose appropriate algorithms, key sizes, key types, and trust boundaries for issuers and verifiers.
- Manage `kid`, JWKS, private keys, public keys, HSM/KMS, and signing permissions.
- Verify signatures alongside issuer, audience, expiration, and critical claims before accepting a token.
- Design rotation, overlap, retirement, revocation, and emergency response when a signing key is compromised.
- Integrate signing keys with Java JCA, KeyStore, HSM/KMS, and auditing workflows.

## 1. What Is a Token Signing Key?

A token signing key is a cryptographic key used to create a digital signature or message authentication code (MAC) over a token. Recipients verify the signature/MAC to confirm that the token has not been tampered with and was created by a party holding the corresponding key.

In OAuth 2.0/OpenID Connect systems, access tokens or ID tokens are often represented as JWTs. A JWT signed using JSON Web Signature (JWS) can be verified by resource servers, API gateways, or relying parties. The token signing key is part of the trust relationship between the issuer and the verifier.

Signing does not encrypt the payload. Anyone holding the token can usually read the header and payload of a compact JWS because they are merely Base64URL-encoded. Signatures protect integrity and key-based issuer authenticity; they do not provide confidentiality. If the payload contains data that must stay confidential, use an appropriate confidentiality mechanism such as JWE or application-layer data encryption.

## 2. Where Does a Token Signing Key Sit in the Trust Model?

The issuer creates a token and signs it with the signing key. The verifier receives the token, obtains the authorized key corresponding to the issuer, and verifies the signature before trusting claims.

```mermaid
flowchart LR
    ISS[Token issuer] --> SK[Signing key]
    SK --> SIGN[Sign token]
    SIGN --> TOK[Signed token / JWS]
    TOK --> API[Resource server / verifier]
    JWKS[Trusted JWKS or configured public key] --> VERIFY[Verify signature]
    API --> VERIFY
    VERIFY --> CLAIMS[Validate issuer, audience, time and claims]
    CLAIMS --> AUTH[Authorize request]
```

The signing key alone does not decide what a user is allowed to do. A token with a valid signature can still be expired, have the wrong audience or issuer, be revoked by policy, or contain inappropriate scopes. Verifiers must check both the signature and the token context.

## 3. Token Signing Keys vs. Token Encryption Keys

Signing and encryption address two different goals:

| Attribute | Signing Key | Encryption Key |
|---|---|---|
| Goal | Integrity and issuer authenticity | Confidentiality; with AEAD, also integrity |
| Asymmetric model | Private key signs, public key verifies | Public key encrypts, private key decrypts |
| Symmetric model | Secret key generates and verifies MAC | Secret key encrypts and decrypts |
| Side requiring secrecy | Private signing key or HMAC secret | Encryption/decryption key depending on model |
| Distribution | Public verification key can be published | Decryption key must stay within authorized scope |
| Common token format | JWS | JWE |

Do not use the same key for token signing and data encryption. Separating purposes reduces blast radius, simplifies access permissions, and allows independent rotation.

## 4. JWS, JWT, and JWE

JWT is a format for representing claims. A JWT can be protected using JWS or JWE:

- **JWS:** signs or MACs the token data. A compact JWS typically has three parts: protected header, payload, and signature/MAC.
- **JWE:** encrypts the token contents, optionally accompanied by an authentication tag and key management metadata. A compact JWE typically has five parts.
- **Nested JWT:** a token can be signed and then encrypted, or encrypt signed content, according to a defined profile.

Compact JWS has the structure:

```text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature-or-mac)
```

The signing input is the first two Base64URL parts joined by a dot. Verifiers must verify the exact bytes per JWS serialization, without parsing JSON and re-serializing it in a custom way before checking the signature.

## 5. HMAC Signing Keys

HMAC uses a shared secret key between the issuer and the verifier. The issuer computes a MAC over the signing input; the verifier uses the same key to recompute and compare.

Example JWS algorithms:

- `HS256`: HMAC with SHA-256.
- `HS384`: HMAC with SHA-384.
- `HS512`: HMAC with SHA-512.

HMAC's advantages are simplicity and efficiency. Its trust-boundary drawback is crucial: any verifier holding the secret key can forge valid tokens. If multiple API services hold the same HMAC secret, every service has the capability to mint tokens like the issuer.

HMAC is suitable when issuer and verifiers reside in the same small trust domain, secret governance is strict, and it is acceptable for all secret holders to have signing authority. For multiple independent verifiers, partner systems, or microservices with distinct privileges, asymmetric signing generally makes privilege separation easier.

## 6. Asymmetric Signing Keys

With asymmetric signatures, the issuer holds the private key to sign. Verifiers only need the public key to verify.

Common JWS algorithms:

| JWS Algorithm | Key Pair | Notes |
|---|---|---|
| `RS256` | RSA private/public | RSA PKCS#1 v1.5 with SHA-256; widely supported |
| `PS256` | RSA private/public | RSA-PSS with SHA-256; requires compatible provider and profile |
| `ES256` | EC P-256 private/public | ECDSA with SHA-256; JWS signature uses a specific encoding |
| `EdDSA` | Ed25519 or Ed448 depending on profile | Verify library, provider, and profile support |

Public keys can be distributed via JWKS or an authenticated trust configuration. Verifiers cannot create new signatures if they only have the public key. Hence asymmetric signing fits scenarios where many resource servers need to verify tokens while only one or a few issuers are authorized to sign.

## 7. Choosing Between HMAC and Asymmetric Signing

| Criterion | HMAC | Asymmetric |
|---|---|---|
| Key material at verifier | Must hold the shared secret | Needs only the public key |
| Who can issue tokens? | Any party holding the shared secret | The party holding the private key |
| Key distribution | Must protect the secret to every verifier | Can publish public keys via a trusted channel |
| Computational cost | Typically low | Depends on RSA/EC/EdDSA; usually higher than HMAC |
| Impact if a verifier is compromised | A verifier with the shared secret can also mint tokens; usually requires rotating the secret across the entire trust domain | Verifier only holds the public key so it has no signing capability; handle permissions and data of the compromised verifier |
| Suitability | Small single trust domain | Multiple verifiers or multiple organizations |

The decision should be based on the number of verifiers, team independence, ability to protect private keys, and authorization requirements. Never choose HMAC merely for configuration convenience if it grants every API service the ability to mint tokens.

## 8. Algorithms and Key Strength

Algorithms must be on an allowlist enforced by both issuer and verifier. Never let a token dictate which algorithm the verifier executes.

General guidelines:

- HMAC: use randomly generated keys with high entropy; for `HS256`, keys should have at least 256 bits of entropy.
- RSA: use modulus sizes meeting current security baselines; do not use 1024-bit RSA for new systems.
- ECDSA: use profile-approved curves, e.g., P-256 for `ES256`.
- EdDSA: verify support across libraries/providers and token-consuming systems.
- Reject `none` on endpoints requiring signatures; avoid deprecated signature algorithms such as RSA with SHA-1. Do not confuse `RSA1_5` (a JWE key-management algorithm) with JWS signing algorithms.

FIPS or compliance mandates may restrict algorithms, providers, key sizes, and operational environments. An algorithm name appearing in a standard does not prove an implementation is validated.

## 9. Signing Keys and Verification Keys

For asymmetric signing:

- The private key must be strictly protected, usable only by the issuer or signing service.
- The public key can be distributed to verifiers, but its origin must be authenticated and bound clearly to an issuer/key ID.
- The public key does not need confidentiality, but its integrity and provenance must be ensured.

For HMAC:

- The secret must be protected at both issuer and verifiers.
- Every verifier holding the secret means that verifier can sign tokens.
- If a verifier is compromised, evaluate the entire trust domain sharing that secret.

Never store private signing keys in source code, container images, repositories, or unprotected configuration files. Restrict key export; prefer HSM/KMS when centralized protection or non-exportability is needed.

## 10. `kid`: Key Identifier in the Token Header

A JWS protected header may contain a `kid` (Key ID) so the verifier can select the right key from a trusted key set.

Example header:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "issuer-signing-2026-02"
}
```

`kid` is only an identifier, not proof that a key is trustworthy. The verifier must look up `kid` in a key set configured for the verified issuer. Never use `kid` to access arbitrary file paths, run unrestricted database queries, or fetch public keys from a URL supplied by the token.

If `kid` does not exist, is duplicated, or maps to a key mismatched with the issuer/algorithm, the verifier must reject the token. Never fall back to arbitrary keys just so a signature verifies.

## 11. JWKS and Public Key Distribution

A JSON Web Key Set (JWKS) is a collection of public keys represented as JWKs. An issuer can publish its JWKS at an endpoint configured in trusted metadata, such as OpenID Provider Configuration.

Verifiers typically:

1. Identify the issuer from configuration or an established trust relationship.
2. Fetch the JWKS from the trusted configured endpoint over TLS.
3. Cache keys by policy and `kid`.
4. Select keys with matching `use`, `key_ops`, `kty`, `alg`, and `kid`.
5. When encountering a new `kid`, refresh the JWKS under rate limits to support rotation.

Never trust `jku`, `x5u`, or arbitrary URLs in token headers unless the application enforces a strict allowlist policy and source authentication. If an attacker controls the key retrieval URL, they can serve their own keys to make the verifier accept forged tokens.

## 12. Claims to Verify After the Signature

A valid signature only proves the token matches the key. Verifiers must still validate claims according to the protocol and use case.

| Claim | Verification |
|---|---|
| `iss` | Issuer matches the trusted configured issuer |
| `aud` | Audience includes the current service/client |
| `exp` | Token has not expired, accounting for a small policy-defined clock skew |
| `nbf` | Token has reached its not-before valid time |
| `iat` | Issued-at time is reasonable, not excessively far in the future |
| `sub` | Subject is valid and mapped to the right identity |
| `scope` / `roles` | Grants only privileges permitted by the resource server |
| `jti` | Can be used for replay protection/denylist if supported by the system |

Never accept a token solely because signature verification succeeded. Authorization must still check the resource, tenant, action, and policy for the current request.

## 13. Algorithm Confusion and Header Validation

Verifiers must maintain an algorithm allowlist configured per issuer/use case. Never read `alg` and accept every algorithm supported by the library.

Dangerous flaws:

- Accepting `alg: none` or unsigned tokens on endpoints requiring signed tokens.
- Confusing asymmetric algorithms with HMAC and using public key bytes as an HMAC secret.
- Allowing tokens to select weaker or out-of-policy algorithms.
- Selecting keys without checking `kty`, `use`, `key_ops`, `alg`, or issuer.
- Trusting `jku`, `x5u`, or `jwk` in headers without a trust policy.
- Ignoring critical headers or processing unrecognized extensions.
- Parsing tokens without size limits, enabling DoS.

Algorithm, key type, curve, key size, and token type must be enforced by server configuration. If a token does not match the profile, reject it.

## 14. JWTs Are Not Encrypted by Default

Compact JWS only Base64URL-encodes the header and payload. Base64URL is not encryption. Anyone holding the token can decode both parts.

Never put passwords, private data, secrets, API credentials, or unnecessary personal data into JWTs. Include only the minimum claims required by verifiers. When confidentiality is needed, use JWE or opaque reference tokens with introspection.

Do not confuse signing with encryption: signing protects integrity and origin; encryption protects content from anyone lacking the decryption key.

## 15. HMAC Key Management

An HMAC signing secret is a symmetric key. You should:

- Generate it from a CSPRNG with sufficient entropy; never use passwords or UUIDs as secrets.
- Store it in a secret manager/KMS/HSM; never commit it to source.
- Restrict which services can read it or invoke HMAC operations.
- Separate secrets by issuer, environment, and purpose.
- Never share secrets across development, staging, and production.
- Version secrets and plan overlap during rotation.
- Track all copies in verifiers, caches, backups, and deployment configurations.

If there are many resource servers, consider asymmetric signing to avoid distributing signing authority to every verifier.

## 16. Private Signing Keys in KeyStore/HSM/KMS

Private signing keys can be stored in:

- A Java KeyStore such as PKCS12 or a provider-specific store.
- A PKCS#11 token/HSM with a non-exportable key handle.
- A KMS providing a remote signing API.
- A dedicated signing service fronting an HSM/KMS and enforcing authorization.

Not every KeyStore type/provider supports every key type or protection level. Verify whether the private key is exportable, whether the certificate chain matches, and whether the provider executes signing inside the protected boundary.

When using KMS remote signing, the application sends the signing input or digest per the API and receives the signature. Understand clearly whether the API expects raw messages or digests, the digest algorithm, padding, encoding, and size limits. Never double-hash or sign the wrong representation.

## 17. Separating Token Issuance from Verification Privileges

Asymmetric signing enables designing permissions as follows:

- The issuer/signing service has permission to call private key sign operations.
- Resource servers receive only the public key and verify.
- Key administrators manage lifecycle without necessarily having permission to mint tokens.
- Auditors read logs without permission to sign or export keys.

Apply least privilege, dedicated service identities, network policies, and approvals for key changes. Never give an API gateway signing rights if it only needs to verify tokens.

With HMAC, a verifier holding the secret has the ability to generate MACs. If issuer and verifier must be separated, HMAC does not provide cryptographic privilege separation; an asymmetric key or an intermediary signing service must be used.

## 18. Signing Key Rotation

Rotation requires coordinating the issuer and verifiers to avoid disrupting verification of valid tokens.

Typical asymmetric workflow:

1. Generate a new key pair inside the HSM/KMS or appropriate boundary.
2. Assign a new `kid` and update inventory.
3. Publish the new public key in the JWKS before beginning to sign with the new private key.
4. Wait for verifiers to refresh/cache the key set and confirm the new key is ready.
5. Switch the issuer to sign new tokens with the new key.
6. Retain the old public key in the JWKS to verify previously issued tokens.
7. Wait for old tokens to expire plus clock skew and cache propagation windows.
8. Remove the old public key from the JWKS once no valid tokens depend on it.
9. Disable/retire the old private key per policy and keep audit evidence.

```mermaid
sequenceDiagram
    participant K as KMS/HSM
    participant I as Issuer
    participant J as JWKS endpoint
    participant V as Verifier
    K->>K: Generate key pair v2
    K-->>J: Publish public key v2
    J-->>V: JWKS includes v1 and v2
    V->>V: Refresh and cache both keys
    I->>I: Switch signing to private key v2
    I-->>V: Issue tokens with kid=v2
    V->>V: Verify v2; retain v1 for old tokens
    Note over J,V: Remove v1 after token expiry and cache window
```

Never delete the old public key immediately when switching the issuer to a new key. Verifiers still need the old key to verify unexpired tokens.

## 19. HMAC Secret Rotation

With HMAC, the issuer and every verifier must synchronize the secret. Rotation can use key versions or `kid` in the protected header:

1. Generate a new secret via CSPRNG/KMS.
2. Distribute the new secret to the issuer and verifiers via a secret management channel.
3. Configure verifiers to accept both the old and new secrets during overlap.
4. Switch the issuer to the new secret.
5. Monitor token issuance and verifier adoption.
6. Wait for old tokens to expire and remove the old secret from all services.
7. Verify caches, backups, CI/CD, and configuration copies have been updated.

If a verifier is compromised, the old secret must be treated as potentially exposed. Evaluate revoking all tokens signed by that secret and rotate faster than the normal schedule.

## 20. Token Lifetime vs. Signing Key Lifetime

Token lifetime and signing key lifetime are two distinct concepts:

- Token lifetime governs how long a token is accepted.
- Signing key lifetime governs how long a key is used to sign, verify, or retained to verify historical tokens.

A private key may stop signing while its public key must remain available to verify old tokens. Do not retire verification keys too early. Conversely, keeping old keys in a JWKS indefinitely increases the trust surface and complicates key compromise handling.

Short token lifetimes limit impact when a token is stolen, but do not replace key rotation or revocation. Access tokens and refresh tokens typically have different lifetime policies.

## 21. Revocation and Handling Already-Issued Tokens

Signed JWTs are typically verified offline; resource servers do not query the issuer on every request. In exchange, revoking a specific token is harder than with opaque tokens.

Ways to reduce how long a token remains valid:

- Short access token lifetimes.
- Denylists keyed by `jti` or token hash for tokens needing revocation.
- Introspection or centralized session checks.
- User/session version or security stamp checked at the verifier.
- Rotating signing keys on key compromise while rejecting the old `kid`.
- Revoking refresh tokens and requiring re-authentication.

Rotating a signing key does not automatically cause every verifier to reject old tokens if the old public key remains in the JWKS. To block tokens from a compromised key, remove or mark the key revoked per policy, force verifiers to refresh/purge caches, and plan how already-issued tokens are handled.

## 22. Private Signing Key Compromise

If a private signing key is exposed, an attacker can mint validly signed tokens. Impact depends on issuer, audience, scopes, token lifetime, and how verifiers validate claims.

Response workflow:

1. Identify the `kid`, key ID, issuer, timestamp, and suspected compromise scope.
2. Stop signing with the affected key and disable the key per KMS/HSM semantics.
3. Generate a new key pair within a trusted boundary.
4. Update the JWKS/trust configuration so verifiers pick up the new key.
5. Reject the old key under emergency policy; do not retain it merely because tokens have not expired if the key is compromised.
6. Revoke refresh tokens/sessions and require re-authentication based on risk.
7. Inspect signing operation logs, KMS audits, access policies, and build/deploy systems.
8. Notify affected relying parties via approved channels.
9. Check backups, caches, replicas, and private key copies.
10. Document the incident timeline, root cause, and corrective actions.

If availability must be preserved, use a standby key that was pre-provisioned with its public key pre-distributed. Never continue trusting a compromised key solely to avoid verification errors.

## 23. `kid` and JWKS Caches During Incidents

Verifiers may cache JWKS for a period. When a key is revoked urgently, stale caches may continue accepting tokens.

Define:

- Cache TTL and how refreshes occur when a `kid` is not found.
- Emergency cache purge mechanisms.
- Whether invalidation events can be pushed or TTL must elapse.
- Whether the JWKS endpoint sits behind a CDN/proxy cache.
- How offline verifiers or those unable to reach the issuer behave.
- Whether a denylist of compromised `kid`s exists to reject immediately even with stale JWKS caches.

Never refresh the JWKS without rate limits whenever an unknown `kid` arrives; attackers can trigger a request storm. Use rate limiting, single-flight refresh, and negative lookup caching per policy.

## 24. Token Signing Keys vs. TLS Certificate Keys

A TLS certificate private key authenticates an endpoint during a TLS handshake. A token signing key signs tokens at the application layer. The two keys have different lifecycles and trust domains.

Never default to sharing the same private key for TLS and JWT signing. Separating keys helps:

- Reduce blast radius if one service or protocol is compromised.
- Maintain independent cryptoperiods, rotation, and usage permissions.
- Simplify auditing and distinguish signing purposes.
- Avoid using certificates/keys with policies or algorithms unsuitable for token signing.

A certificate can contain a public key used for signature verification, yet verifiers still need to validate the chain, EKU/key usage, and trust policy if the profile is X.509-based. Never trust a certificate merely because it appears in a token header.

## 25. Java JCA: Signing and Verifying Data with RSA

Java JCA provides `Signature` for signing and verification. The example below uses RSA with SHA-256 to illustrate the operation; production must choose algorithms based on token profile, security baseline, and provider.

```java
import java.nio.charset.StandardCharsets;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Base64;

public final class TokenSignatureDemo {
    private TokenSignatureDemo() {}

    public static String sign(byte[] signingInput, PrivateKey privateKey)
            throws Exception {
        Signature signer = Signature.getInstance("SHA256withRSA");
        signer.initSign(privateKey);
        signer.update(signingInput);
        byte[] signature = signer.sign();
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(signature);
    }

    public static boolean verify(byte[] signingInput, String encodedSignature,
                                 PublicKey publicKey) throws Exception {
        byte[] signature = Base64.getUrlDecoder().decode(encodedSignature);
        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(publicKey);
        verifier.update(signingInput);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        // Load keys from a protected KeyStore/HSM integration in real systems.
        PrivateKey privateKey = loadIssuerPrivateKey();
        PublicKey publicKey = loadTrustedVerificationKey();

        String protectedHeader = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6ImsxIn0";
        String payload = "eyJpc3MiOiJodHRwczovL2lkLmV4YW1wbGUiLCJhdWQiOiJhcGkiLCJleHAiOjE5MDAwMDAwMDB9";
        byte[] signingInput = (protectedHeader + "." + payload)
                .getBytes(StandardCharsets.US_ASCII);

        String signature = sign(signingInput, privateKey);
        if (!verify(signingInput, signature, publicKey)) {
            throw new SecurityException("Signature verification failed");
        }
        System.out.println("JWS signing input verified");
    }

    private static PrivateKey loadIssuerPrivateKey() {
        throw new UnsupportedOperationException("Integrate with KeyStore/HSM/KMS");
    }

    private static PublicKey loadTrustedVerificationKey() {
        throw new UnsupportedOperationException("Load from trusted issuer key set");
    }
}
```

This is an example of JCA `Signature` operations, not a complete JWT library. The `load...` methods are integration points to implement with KeyStore/HSM/KMS. Production must use a maintained JOSE/JWT library to parse compact serialization, enforce algorithm allowlists, validate headers/claims, and handle key selection. Never build a custom JWT parser by splitting strings and trusting the payload.

`SHA256withRSA` generally corresponds to JWS `RS256` when signature representation and encoding are handled properly. If using `PS256`, configure RSA-PSS parameters per the JOSE profile; never swap algorithm names mechanically.

## 26. Java: HMAC Signing and Trust Domain Limits

The following example illustrates HMAC-SHA-256 over a signing input. In production, the key must be randomly generated with high entropy and retrieved from a secret manager/KMS/HSM. Every verifier holding this secret can generate valid MACs.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacTokenDemo {
    private HmacTokenDemo() {}

    public static byte[] sign(byte[] signingInput, SecretKey secret)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(secret);
        return mac.doFinal(signingInput);
    }

    public static boolean verify(byte[] signingInput, byte[] suppliedMac,
                                 SecretKey secret) throws Exception {
        byte[] expected = sign(signingInput, secret);
        return java.security.MessageDigest.isEqual(expected, suppliedMac);
    }
}
```

In JWS `HS256`, the MAC is Base64URL-encoded in the signature segment. Use an appropriate constant-time comparison to avoid timing leaks. Do not compare strings using `String.equals` if it leaks information about the position of differing bytes.

## 27. Key Inventory for Token Signing

A signing key inventory should record:

| Field | Purpose |
|---|---|
| Key ID / `kid` | Stable, unique identifier |
| Issuer | Token issuer permitted to use the key |
| Algorithm | Permitted JWS algorithm |
| Key type/curve/size | RSA, EC, OKP, or octet/HMAC and parameters |
| Key reference | HSM/KMS key ID, KeyStore alias, or secret reference |
| Status | Planned, active-sign, verify-only, retired, revoked, destroyed |
| Validity window | Permitted signing and verification time windows |
| JWKS publication | Publication/removal timestamps for public keys |
| Token max lifetime | Duration verification keys must remain after signing stops |
| Owner/approver | Responsible party and approver |
| Backup/recovery | Recovery procedure per policy |
| Audit reference | Ceremony, rotation, and incident records |

Never store raw private keys in inventory. Key references must point to a protected key management system.

## 28. Auditing Signing Operations

Signing keys have the authority to issue identity and authorization claims; therefore, signing operations must be audited.

Record:

- Issuer/service identity requesting the signature.
- Key ID and version.
- Algorithm and signing operation ID.
- Timestamp, environment, and request correlation ID.
- Approval or policy decision where applicable.
- Success/failure outcome and non-sensitive error code.
- Changes to key state, JWKS, providers, KMS policies, and roles.

Never log private keys, HMAC secrets, full access tokens, or sensitive payloads. If token correlation is needed, use `jti` or a policy-computed fingerprint, avoiding turning logs into a bearer token store.

## 29. Anti-Patterns to Avoid

1. **Using one HMAC secret across multiple independent verifiers.** Every verifier gains token-minting rights.
2. **Sharing a TLS private key and a token signing key.** Both protocols have distinct trust boundaries and lifecycles.
3. **Trusting `alg` from the token.** Attackers can force verifiers to use out-of-policy algorithms.
4. **Accepting `alg: none`.** Tokens are no longer authenticated by a signature.
5. **Blindly trusting `kid` or `jku`.** Can select attacker-controlled keys or cause SSRF.
6. **Verifying only the signature while skipping `iss`, `aud`, `exp`, `nbf`.** A validly signed token may not be intended for the current service.
7. **Putting sensitive data in JWS payloads.** Base64URL is not encryption.
8. **Deleting the old public key immediately upon rotation.** Unexpired tokens fail verification.
9. **Keeping a compromised public key in the JWKS.** Forged tokens continue to be accepted.
10. **Not rate-limiting JWKS refreshes.** Random `kid`s can trigger a request storm.
11. **Storing private keys in source or images.** Every build or backup becomes a key copy.
12. **Failing to separate issuer and verifier.** Signing authority spreads beyond necessity.
13. **Lacking emergency rotation.** Incidents undermine token trust for an extended period.
14. **Writing custom production JWT parsers/signature formats.** Easy to get serialization, algorithm policy, and claim validation wrong.

## 30. Case Study: Issuer Issuing Access Tokens for Multiple APIs

A platform has an identity service issuing access tokens for multiple independent APIs. Initially, all APIs shared an HMAC secret. When one API was compromised, the attacker extracted the secret and could mint tokens with arbitrary scopes that verifiers accepted.

The team migrated to asymmetric signing. The identity service holds an RSA private key in a KMS/HSM; APIs fetch only public keys from a JWKS endpoint configured in trusted issuer metadata. Tokens carry `kid`, `iss`, `aud`, `exp`, `nbf`, `sub`, and scopes. Each API accepts only configured issuers and audiences, and enforces resource-level authorization.

During rotation, the team publishes the new public key before the issuer switches to signing with the new key. APIs refresh the JWKS, retain the old key to verify unexpired access tokens, and remove the old key after the overlap. When an old private key was detected as compromised, the team rejected the old `kid`, revoked related refresh tokens/sessions, and forced users to re-authenticate per risk policy.

## 31. Implementation Checklist

- [ ] Define token format and profile: JWS, JWE, JWT, or opaque token.
- [ ] Choose HMAC or asymmetric based on trust boundaries and number of verifiers.
- [ ] Enforce an algorithm allowlist at both issuer and verifier.
- [ ] Separate signing keys from TLS keys, encryption keys, and CA keys.
- [ ] Keep private keys/HMAC secrets in an appropriate KMS/HSM/secret manager.
- [ ] Ensure `kid` is unique, inventoried, and never treated as a trust anchor.
- [ ] Configure JWKS endpoints from trusted metadata, TLS-protected, with clear cache policies.
- [ ] Never trust `jku`, `x5u`, `jwk`, or arbitrary token-supplied URLs.
- [ ] Verify signature, issuer, audience, expiration, and required claims in verifiers.
- [ ] Enforce authorization over scopes/roles/resources/tenants separately.
- [ ] Ensure JWS payloads contain no secrets or confidential data.
- [ ] Implement rotation with publish-before-use, overlap, and retirement criteria.
- [ ] Maintain emergency reject/revoke procedures for signing key compromise.
- [ ] Rate-limit JWKS cache refreshes, use single-flight, and maintain purge procedures.
- [ ] Audit signing operations and key lifecycles without logging sensitive keys/tokens.
- [ ] Test negative cases: `alg` mismatch, unknown `kid`, wrong issuer/audience, expired, tampered.
- [ ] Maintain recovery, backup, and destruction policies for keys.

## 32. Self-Check Questions

**1. What is a token signing key used for?**

It creates a signature or MAC on a token to protect integrity and provide key-based issuer authenticity.

**2. Does a JWS signature encrypt the payload?**

No. The header and payload are Base64URL-encoded; anyone holding the token can read them.

**3. How does JWS differ from JWE?**

JWS signs/MACs to protect integrity and authenticity; JWE encrypts content to protect confidentiality.

**4. What trust drawback does HMAC signing have?**

Every verifier holding the shared secret has the ability to forge valid tokens.

**5. Why is asymmetric signing suited for many verifiers?**

Verifiers only need the public key, while the signing private key stays with the issuer.

**6. Is `kid` proof that a key is trustworthy?**

No. It is merely an identifier for looking up a key in an already trusted key set.

**7. What is JWKS used for?**

JWKS distributes a set of public keys so verifiers can validate signatures, commonly supporting rotation with multiple keys.

**8. Why should `jku` in a token header not be trusted?**

Attackers can point verifiers to an attacker-controlled key set or trigger SSRF.

**9. What must a verifier check besides the signature?**

Issuer, audience, `exp`, `nbf`, `iat`, subject, scopes/roles, and relevant policies.

**10. Why must algorithms be allowlisted?**

So a token cannot force a verifier to use weak algorithms or algorithms incompatible with the key type.

**11. When can an old public key be removed from JWKS?**

After the last valid token signed by that key has expired plus cache/clock-skew windows, unless a compromise requires early rejection.

**12. How does `RS256` differ from `PS256`?**

`RS256` uses RSA PKCS#1 v1.5 with SHA-256; `PS256` uses RSA-PSS with SHA-256.

**13. Is token lifetime the same as key lifetime?**

No. A key may stop signing while its public key must remain to verify old tokens.

**14. What happens if a private signing key is exposed?**

Attackers can mint valid tokens; immediately stop signing, reject the old key, rotate, handle tokens/sessions, and investigate audits.

**15. Does rotating a signing key automatically revoke all old JWTs?**

No. Verifiers continue accepting old tokens as long as the old public key remains trusted and tokens have not expired.

**16. Why shouldn't TLS keys and JWT signing keys be shared?**

The two protocols have different purposes, trust boundaries, and rotations; sharing them expands the blast radius.

**17. How do HSM/KMS support token signing?**

They hold private keys inside a protected boundary and execute signing via API/provider without exporting raw keys.

**18. Why shouldn't you write a custom production JWT parser?**

JWS serialization, algorithm policy, key selection, and claim validation are error-prone; use a maintained JOSE/JWT library.

**19. What is the impact if an HMAC verifier is compromised?**

Because the verifier holds the shared secret, an attacker can use it to forge tokens within the same trust domain.

**20. Does a token with a valid signature mean the request is authorized?**

No. The resource server must still validate audience, scopes, tenant, resource, and authorization policies.

## 33. Conclusion

Token signing keys are the foundation enabling issuers to mint tokens that verifiers can validate. HMAC is simple yet grants signing authority to every party holding the shared secret; asymmetric signing separates the private signing key from the public verification key and is usually better suited for multiple independent verifiers. JWS protects integrity and origin, not payload secrecy.

A secure implementation must allowlist algorithms, bind keys to issuers and `kid`s, verify signatures alongside claims, protect private keys in KeyStore/HSM/KMS, distribute JWKS over trusted channels, and coordinate rotation with token lifetimes and caches. When a key is compromised, the system must be able to reject the key and handle already-issued tokens/sessions. A signing key only fulfills its role when governed as a cryptographic asset with a clear owner, purpose, access policy, audit trail, and lifecycle.
