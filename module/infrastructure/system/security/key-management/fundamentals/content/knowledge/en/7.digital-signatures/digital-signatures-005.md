# Signature verification

> **Chapter:** Digital signatures  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is signature verification?

**Signature verification** is the process of checking whether a **digital signature** is valid for the **exact message and the right public key** under specified algorithms and parameters. In asymmetric cryptography, the signer generates the signature using a **private key**, while the verifier uses the corresponding **public key**.

For example, a system receives an electronic invoice with an RSA-PSS signature. The system must verify: do the invoice contents match the exact signed bytes, is the signature valid under the matching public key, does that public key actually belong to an accepted issuer, and is that issuer authorized to issue this invoice type?

Crucially: **a mathematically valid signature does not automatically prove identity, business authorization, signing time, or data confidentiality**. Signature verification in real systems must be a **multi-layered verification chain**, not a single `verify(signature)` call.

~~~text
                         Original message
                               |
                               v
    Right public key ----> Verify(algorithm, params, message, signature)
                               |
                    true / false cryptographically
                               |
              Check key -> identity binding
                               |
            Check expiration, revocation, policy
                               |
              Check business authorization, context
                               |
                     Accept or reject
~~~

### Learning objectives

- Accurately understand inputs/outputs of signature verification.
- Distinguish **cryptographic validity**, **key/identity trust**, and **business authorization**.
- Know how to verify RSA-PSS, ECDSA, and Ed25519 signatures using appropriate libraries.
- Avoid errors in data formatting, algorithm selection, key selection, and certificate checks.
- Connect signature verification to KMS/HSM, public key distribution, cryptoperiod, rotation, revocation, and auditing.

## 2. What can a digital signature prove?

A standard digital signature scheme typically has three operations: key generation, signing, and verification.

~~~text
(publicKey, privateKey) = KeyGen()
signature = Sign(privateKey, message)
valid = Verify(publicKey, message, signature)
~~~

If `valid = true`, the direct conclusion is: **the signature corresponds to the supplied message and public key, under the executed scheme and parameters**. To go further, the application must have evidence of the public key's origin.

| Claim | Is `Verify = true` enough? | Additional conditions |
| --- | --- | --- |
| Message matches signature under chosen public key | **Yes, under scheme's security assumptions** | Permitted algorithm, right parameters, secure implementation |
| Message was not modified since signing | Yes for the **exact signed bytes/scope** | No omitted fields and no altered byte encoding |
| Signer is organization A | **No** | Authenticate binding between public key and organization A |
| Organization A is authorized for the transaction | **No** | Check business policies and authorization |
| Signature was created on the declared date | **No** | Trusted time evidence if required |
| Message was not eavesdropped | **No** | Separate encryption (TLS, AES-GCM, ChaCha20-Poly1305...) |
| Message was not replayed | **No** | Nonce, sequence number, transaction ID, and anti-replay |
| Signature certainly has legal effect | **No** | Policies, applicable regulations, identity workflows, and evidence |

**Comparison with HMAC:** HMAC uses a shared secret key for parties creating and checking MACs. Digital signatures use a private key to sign and a public key to verify, allowing verification capability to be distributed broadly without granting signing authority. However, practical evidentiary value or non-repudiation still depends on private key custody, identity binding, and evidence systems.

## 3. Steps of a secure verification workflow

### 3.1. Identify the exact signed content

The message entering the verification function is **a specific byte sequence**, not an abstract concept of "equivalent" content. For instance, two JSON documents with identical data yet different field order or whitespace can produce different signatures:

~~~json
{"orderId":"O-42","amount":500}
~~~

~~~json
{"amount":500,"orderId":"O-42"}
~~~

If signing JSON, the system must agree on **canonicalization/serialization rules** (Unicode encoding, numbers, field order, escaping, field types, schema/version), or directly sign the **exact payload bytes** stored and transmitted by both sides.

For PDF, XML, JSON Web Signature (JWS), or other container formats, follow **that format's rules for determining the signed data range**. Never arbitrarily normalize a message upon receipt, as this can break interoperability or skip data that ought to be signed.

### 3.2. Determine allowed algorithms and parameters

A message may carry an algorithm name so the recipient knows how to verify, yet **values sent externally must never dictate security policy**. Maintain an approved algorithm allowlist per object type, issuer, and protocol version.

For example:

- **Ed25519:** use the standard Ed25519 scheme; do not pre-hash with SHA-256 and pass it to Ed25519 as if it were the same message.
- **RSA-PSS:** agree on hash, MGF1 hash, salt length, and matching parameters.
- **ECDSA:** agree on curve, hash function, and signature format (ASN.1 DER or fixed `r || s` per protocol).
- **JWS/JWT:** distinguish `RS256`, `PS256`, `ES256`, and `EdDSA`; do not treat them as interchangeable names.

Prevent **algorithm confusion**, **downgrades** (falling back to weak modes), and accepting `alg=none` where signatures are mandatory.

### 3.3. Select the public key from a trusted source

The chosen key must belong to the **right issuer, subject, tenant, purpose, and version**. A key ID like `kid` is only a **selector**, not proof of trust. If an application takes `kid` from a token and fetches keys from any URL specified by the token, an attacker can redirect the system to their own key.

Valid public key sources when authenticated:

| Source | How trust is established |
| --- | --- |
| **X.509 certificates / PKI** | Verify chain to an approved trust anchor, identity, and policy |
| **Issuer's JWKS** | Pre-configured issuer/JWKS URL, fetched over authenticated HTTPS with cache policy |
| **Internal key registry** | Controls over who registers/rotates keys, service/tenant bindings, and audit history |
| **Fingerprint/pinning** | Fingerprint or SPKI pin provisioned via an independent trusted channel |
| **SSH host key/host certificate** | Trusted via TOFU policy with extra verification, or a trusted SSH CA |

**Public keys need not be secret; binding the public key to an identity must be authenticated.** Just because a key arrives in the same request as the signature does not mean it may be used to trust the claimed identity.

### 3.4. Execute cryptographic verification

The library takes the exact public key, message, signature, and parameters and returns a result. On failure, **reject** rather than trying multiple disallowed algorithms/keys or swallowing exceptions.

For most APIs, **signing and then verifying with a self-generated key pair** only tests that the algorithm runs—**it does not test key trust**. Trust must be solved separately.

### 3.5. Check trust, policy, and business authorization

Even when the signature is valid, verify:

1. Does the public key belong to the **right subject** and right trust domain?
2. Is the key/certificate permitted for this **signing purpose** at the relevant time and context?
3. Is the certificate valid under policies for **trust path, validity period, key usage, EKU, and revocation status**?
4. Does the signed content cover **transaction ID, tenant, amount, object, format version, and purpose** needing binding?
5. Does the signer hold **business authorization** to perform that action?
6. Is the message **replayed, expired, out of order, or processed twice**?

**Accept only after all mandatory checks pass.**

~~~mermaid
flowchart TD
    A[Receive message + signature + key ID] --> B[Validate format and size limits]
    B --> C[Identify algorithm in allowlist]
    C --> D[Select public key from configured trust domain]
    D --> E{Identity/key binding valid?}
    E -->|No| X[Reject and audit]
    E -->|Yes| F[Verify over exact content bytes]
    F --> G{Signature valid?}
    G -->|No| X
    G -->|Yes| H[Check PKI, validity, revocation, timestamp]
    H --> I{Meets trust policy?}
    I -->|No| X
    I -->|Yes| J[Check permissions, context, replay]
    J --> K{Authorized to execute?}
    K -->|No| X
    K -->|Yes| Y[Accept and audit]
~~~

The diagram separates logic for clarity; in actual implementations, trust checks may run prior to the cryptographic signature operation. What matters is skipping no layer and performing no business action before the verification chain completes.

## 4. Algorithms commonly used in signature verification

| Scheme | Key and characteristics | Important implementation checks |
| --- | --- | --- |
| **Ed25519** | EdDSA family, efficient, fixed 64-byte signature in standard form | Use right scheme and message bytes; do not add incompatible preprocessing |
| **ECDSA** | Elliptic curve based (e.g., P-256); signature has two numbers `r`, `s` | Right curve/hash, right DER or P1363 format, protocol encoding rules |
| **RSA-PSS** | RSA scheme with probabilistic encoding, typically SHA-256 or higher per policy | Right hash, MGF1, salt length; right RSA public key |
| **RSA PKCS#1 v1.5 signature** | Traditional RSA signing scheme, still found in legacy systems | Allow only when policy/protocol supports it; do not confuse with RSA PKCS#1 v1.5 encryption |

Algorithm choice should rely on **system standards, compatibility needs, security level, key usage policies, and data longevity**. Never compare merely by public key bit count; RSA and elliptic curves offer different security levels at the same byte size.

### 4.1. RSA-PSS

With RSA-PSS, signer and recipient must agree on **hash algorithm, MGF1 hash, salt length, and trailer field** per protocol. For instance, `SHA-256 / MGF1-SHA-256 / saltLength=32` can be an explicit configuration, yet never assume every library selects the right defaults when merely invoking the generic name `RSASSA-PSS`.

**RSA-PSS is for signing and verifying, not encryption.** RSA-OAEP serves encryption/wrapping small keys; mixing the two purposes or trying to "decrypt a signature to get the hash" is a flawed design.

### 4.2. ECDSA

ECDSA requires a public key on the proper curve and a signature containing two mathematical values `r`, `s`. JCA libraries commonly accept ECDSA signatures in **ASN.1 DER** for `SHA256withECDSA`; whereas JWS `ES256` represents `r || s` in fixed width, so **never pass Base64url from a JWS straight to a DER API without proper format conversion**.

Some ecosystems also mandate **low-S** normalization to reduce equivalent representations or ECDSA signature malleability. That is a **protocol-specific** requirement and cannot be arbitrarily imposed on every historical signature.

### 4.3. Ed25519

Ed25519 offers a straightforward sign/verify API, standard **64-byte** signatures, and standard **32-byte** public keys. In Java, `Signature.getInstance("Ed25519")` executes the standard scheme over the supplied bytes. **Ed25519 and Ed25519ph** are distinct variants; do not hash the message in the application and assume it equates to Ed25519ph.

If the system uses X.509 certificates carrying Ed25519 keys, ensure the **trust stack/PKI supports the algorithm**, rather than only verifying raw data signatures.

## 5. Signed data formatting: the hardest error to spot

To verify, the recipient must recreate the exact **byte input** used by the signer. There are three practical ways:

1. **Directly sign the serialized payload** and transmit/store those exact intact payload bytes.
2. **Canonicalize before signing** following a standard clearly understood by both sides.
3. **Use an encapsulating signature protocol** (JWS, XMLDSig, CMS/PKCS#7, COSE...) and dedicated libraries compliant with that protocol's rules.

Do not sign only an arbitrary subset of a message. For example, a payment API payload:

~~~json
{
  "tenantId": "tenant-42",
  "orderId": "order-1001",
  "amountMinor": 50000,
  "currency": "VND",
  "schemaVersion": 2
}
~~~

If only `orderId` and `amountMinor` are signed without binding `tenantId`, `currency`, and `schemaVersion` as business requires, an attacker can try reusing the signature in **another context** even though the signed bytes remain unchanged.

Use:

- **Domain separation:** include protocol/purpose name (e.g., `PAYMENT_APPROVAL_V2`) in the signed data with unambiguous encoding.
- **Canonical serialization:** explicit data types, lengths, byte order, Unicode, number formatting, field ordering, and version.
- **Transaction binding:** cover tenant, object, action, amount, timestamp/expiration, or nonce if needed.
- **Anti-replay:** check unique processed IDs, time bounds, and ordering at the application layer.

**Never reuse one valid signature for two different meanings** merely because two places share the same public key.

## 6. PKI: verifying a signature differs from verifying a certificate

When using X.509 certificates, **document signature verification** and **certificate verification** are two separate tasks:

- **Document signature verification:** checks whether the message carries a valid signature under the signer's public key.
- **Certificate/path validation:** checks whether the certificate chains up to an approved CA/trust anchor, has matching identity, valid dates and purpose, and satisfies required revocation checks.

~~~mermaid
flowchart LR
    Root[Configured trust anchor] --> Intermediate[Intermediate CA]
    Intermediate --> Leaf[Signer certificate]
    Leaf --> Pub[Signer public key]
    Pub --> Verify[Verify signature over exact data bytes]
    Rules[Chain, identity, KU/EKU, validity, revocation, policy] --> Trust[Trust decision]
    Leaf --> Trust
    Verify --> Result{Accept?}
    Trust --> Result
    Result -->|Both pass| OK[Proceed to business checks]
    Result -->|Any failure| Reject[Reject]
~~~

**Self-signed certificates** are trusted only when the public key/trust anchor was installed and verified through a secure process. A certificate generated and self-signed by just anyone is insufficient proof of identity.

### 6.1. Key Usage and Extended Key Usage

A certificate may carry constraints on **key usage** (e.g., `digitalSignature`) or **Extended Key Usage** for specific purposes. The system must not use a public key merely because the signature math checks out if the certificate was not issued for that purpose under policy.

### 6.2. Certificate revocation and current status

**CRL** and **OCSP** are common mechanisms to check revoked certificates; availability, network error handling, and fail-open/fail-closed behavior vary by environment. In sensitive systems, explicitly specify **whether to accept when revocation cannot be checked**; do not assume TLS or JCA libraries enable full revocation checking everywhere by default.

**Key compromise** can allow signatures to be created by unauthorized parties. Simply running `Verify` against the old public key will not reveal who holds the private key.

### 6.3. Historical signatures and trusted timestamps

Today's certificate expiration date **does not automatically invalidate every signature created earlier**. Inspecting multi-year records requires evaluating:

- Was the signature valid under the key and algorithm at the relevant time?
- Is there a **timestamp from a trusted source** or suitable time evidence? A self-declared `signedAt` field from the signer is **insufficient**.
- What evidence establishes the certificate and revocation status at the evaluation point?
- Is it necessary to preserve **certificate chains, OCSP/CRL info, timestamp tokens, and historical validation policies**?
- Have algorithms weakened over time, requiring evidence/archive renewal per applicable standards?

Long-term verification requires a **long-term validation preservation workflow** appropriate to the format and policy, not merely calling `Verify` once and saving a permanent `true` flag.

## 7. Java 17 example: verifying Ed25519

Java 17 supports Ed25519 via JCA with a suitable provider. The example below **generates key pairs and signatures within the same program for ease of learning**, then tests a valid signature, a modified message, and a wrong public key.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;

public class SignatureVerificationDemo {
    static byte[] signForDemo(KeyPair keyPair, byte[] message)
            throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keyPair.getPrivate());
        signer.update(message);
        return signer.sign();
    }

    static boolean verifyEd25519(
            PublicKey trustedPublicKey, byte[] message, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedPublicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        // Test key pairs only; production must obtain public keys
        // via approved PKI/registry/trust store.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair signerKeyPair = generator.generateKeyPair();
        KeyPair unrelatedKeyPair = generator.generateKeyPair();

        byte[] message = "PAYMENT_APPROVAL_V2|tenant-42|order-1001|50000"
                .getBytes(StandardCharsets.UTF_8);
        byte[] signature = signForDemo(signerKeyPair, message);

        boolean valid = verifyEd25519(
                signerKeyPair.getPublic(), message, signature);
        if (!valid) {
            throw new AssertionError("Valid signature rejected");
        }

        byte[] tampered = "PAYMENT_APPROVAL_V2|tenant-42|order-1001|90000"
                .getBytes(StandardCharsets.UTF_8);
        if (verifyEd25519(
                signerKeyPair.getPublic(), tampered, signature)) {
            throw new AssertionError("Modified message accepted");
        }

        if (verifyEd25519(
                unrelatedKeyPair.getPublic(), message, signature)) {
            throw new AssertionError("Unrelated public key accepted");
        }

        System.out.println("Ed25519 signature checks passed");
    }
}
~~~

**Important limitation:** generating a key pair inside the program is **not how trust is established in production**. If an application accepts message, signature, and public key from the same untrusted request and checks only `verify = true`, an attacker can generate all three components. The public key must be **bound to a trusted issuer/identity before accepting the signature**.

### 7.1. Variant with RSA-PSS

When the system requires RSA-PSS, configure verification parameters explicitly per protocol. The snippet below demonstrates **SHA-256 with MGF1-SHA-256 and a 32-byte salt**:

~~~java
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public class RsaPssVerification {
    static boolean verify(
            PublicKey trustedRsaPublicKey, byte[] message, byte[] signature)
            throws Exception {
        PSSParameterSpec params = new PSSParameterSpec(
                "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
                32, PSSParameterSpec.TRAILER_FIELD_BC);

        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(params);
        verifier.initVerify(trustedRsaPublicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }
}
~~~

This is an **illustrative** configuration; signer and verifier must agree precisely on the parameters defined by the protocol standard or system profile. Do not use RSA-OAEP to verify signatures and do not implement raw RSA modular exponentiation manually.

### 7.2. Additional checks beyond Java `Signature.verify`

`java.security.Signature` **only verifies cryptography**. Accepting real transactions requires combining components such as `CertPathValidator`/PKIX with chosen trust anchors, format-appropriate JWS/CMS/XMLDSig libraries, trusted public key stores, claims validation, and business policies. Do not build a full PKI validator from `X509Certificate.verify` alone, because that call **is insufficient** for path validation, hostname/identity, key usage, and revocation.

## 8. Signature verification with JWT/JWS and distributed systems

With **JSON Web Signature (JWS)**, data is signed according to JWS encoding rules. JWTs can carry JWS signatures. For common compact JWS:

~~~text
BASE64URL(protectedHeader) . BASE64URL(payload) . BASE64URL(signature)

Signing input is typically:
BASE64URL(protectedHeader) + "." + BASE64URL(payload)
~~~

Never assume a verifier can simply parse the JSON payload and re-serialize it to verify: the signature typically covers **the exact encoded segments** per spec. Other JWS serializations have their own encoding rules; use a maintained JOSE library.

### Verification layers for JWT

1. **Permit only required algorithms:** e.g., issuer A signs only with `RS256` or `PS256` per config; never accept arbitrary `alg` values.
2. **Pick key within issuer A's key set:** `kid` is strictly a selector. Never load keys from a URL self-supplied by the token if that URL is outside trusted config.
3. **Verify signature:** via a JWS/JWT library matching the algorithm and signature format.
4. **Validate claims:** `iss`, `aud`, `exp`, `nbf`, and `sub`/scope/tenant per policy.
5. **Check business authorization:** a verified token does not mean the subject can access every record.
6. **Constrain JWKS caching/refresh:** ensure rotation flows and network errors do not create bypasses or DoS via fake `kid` values.

~~~mermaid
sequenceDiagram
    participant Iss as Issuer
    participant Key as KMS/HSM or signing keystore
    participant Registry as Trusted JWKS / registry
    participant API as API verifier
    Iss->>Key: Sign(encoded token claims)
    Key-->>Iss: Signature + key ID
    Iss-->>API: JWT/JWS
    API->>Registry: Fetch public key for right issuer/kid
    Registry-->>API: Key set and status
    API->>API: Verify JWS + check iss/aud/exp
    API->>API: Check scope, tenant, replay if needed
    API-->>Iss: Accept or reject
~~~

In this model, **KMS/HSM manages the private key used for signing**, while verification uses **the public key** retrieved from an authenticated registry. There is no need to grant `Sign` permissions or export private keys to verifiers.

## 9. Key management for the verification process

Signature verification may look like "using only public keys," yet it still depends on the full key management lifecycle:

| Stage | Impact on verifying side |
| --- | --- |
| **Generation** | Key pair must be generated securely with policy-compliant algorithm and length |
| **Provisioning** | Public key/chain must be distributed via a source with clear identity and publish rights |
| **Storage** | Verifier stores/caches public keys, trust anchors, and policies against tampering; signer protects private key |
| **Use** | Validate right signing purpose, algorithm, message, and business authorization |
| **Rotation** | Receive new public key before or as signer switches keys; avoid breaking verification |
| **Retire/revoke** | Stop trusting compromised or disallowed keys per policy; handle caches and issued tokens |
| **Destruction/retention** | Signing private key can be destroyed when no longer needed to sign; public keys and historical evidence may need longer retention |
| **Audit** | Record key ID, issuer, algorithm, result, rejection reason, and request ID without logging secrets |

### 9.1. Signature cryptoperiod

A private key may be permitted to **create new signatures** only for a defined window, while the public key remains used to **verify historical signatures** afterward. The two windows are not identical; you must account for proving **signing time** and **key status at the relevant time** per policy.

Retaining a public key to check old records **does not mean continuing to accept new signatures created with a retired private key**. Without trusted time evidence, distinguishing a valid old signature from a newly forged one can be difficult or impossible using signature math alone.

### 9.2. Rotation and private key incident handling

Normal workflow:

1. Generate new key and configure purpose/permissions in KMS/HSM.
2. Publish new public key via authenticated PKI/JWKS/key registry.
3. Let verifiers update trusted key sets per schedule and cache policy.
4. Switch signer to new private key; attach matching key ID/version.
5. Retain or archive old public key evidence to check historical data within permitted scope; retire from new-transaction verification upon expiration.

If a **private key leaks**, do not wait for schedule: assess signatures at risk of forgery, disable signing permissions, revoke appropriate bindings/certificates, rotate keys, and handle affected transactions. **Changing a key ID or removing a key from JWKS does not guarantee every caching verifier stops trusting it immediately.** Notifications, forced cache refreshes, or shortened token lifetimes are needed depending on architecture.

### 9.3. Auditing and access control

The signer side must log **who/what called `Sign`**, on what data type, with which key, outcome, and granting policy. The verifier side should log **issuer, key ID, algorithm, policy version, request ID, verdict, and generalized error code**. Avoid putting full sensitive messages, access tokens, private keys, or DEKs in logs. Never let a valid signature override business authorization checks.

## 10. Real-world scenario: verifying electronic invoices

A commerce platform receives invoices from multiple partners. Each partner holds a private signing key protected by KMS/HSM or an appropriate device/keystore, while the receiving platform stores public keys and trust policies per partner.

**Receipt and verification flow:**

1. The ingestion layer determines the expected partner from the authenticated channel and metadata, **not solely from a signer name inside the payload**.
2. The system reads the document in its exact signed format and identifies the exact byte range covered by the signature.
3. The system selects the public key/certificate from the trusted registry by partner, key ID, and signing purpose.
4. The library verifies the signature using RSA-PSS, ECDSA, or Ed25519 under the approved scheme.
5. If using PKI, the system validates certificate/chain, expiration, key usage, and revocation info per policy; for historical records, it evaluates trusted time evidence.
6. The business layer confirms the partner is authorized to issue invoices, order ID and amount match, and the invoice has not been processed before.
7. The system saves the result, policy version, public key/cert reference, and evidence for traceability.

**If the signature is valid yet the amount differs from the contract:** still **reject at the business layer**. The signature only proves the message was signed by the matching key; it does not make a policy-violating transaction valid.

**If the signature fails because the sender changed JSON serialization:** fix the formatting/signing agreement on both sides—**never bypass `Verify`** to keep processing.

**If the partner just rotated keys:** the verifier must use the new version's public key and continue handling older invoices per defined policy; never trust a public key attached arbitrarily by an unfamiliar invoice.

**If a partner's private key leaks:** the organization must assess the affected time window, process revocation and trust-change notifications, review anomalous invoices, and decide historical handling based on time evidence. Recomputing `signatureValid = true` after the incident is insufficient to prove an invoice was genuinely issued by the partner before key compromise.

## 11. Common errors

| Error | Consequence | Prevention |
| --- | --- | --- |
| Accepting a public key sent alongside the message to verify itself | Attacker self-generates key and valid forged signature | Select keys from trusted PKI/JWKS/registry |
| Passing `Verify` and skipping business permissions | Accepts signed yet unauthorized actions | Separate signature, identity, and authorization checks |
| Signing JSON one way, verifying re-serialized JSON another way | Signature errors or omitted fields | Use original bytes, canonicalization, or standard JWS/CMS |
| Letting header/token choose any algorithm | Algorithm confusion or accepting weak algorithms | Allowlist by issuer and purpose |
| Confusing ECDSA DER and JWS P1363 formats | Valid signature fails verification; format handling bugs | Convert cleanly using protocol libraries |
| Passing SHA-256 digest into an API that already hashes internally | Double hashing or verifying different content than signed | Understand signing/verifying API contract and encoding |
| Calling only `X509Certificate.verify` while skipping PKIX | Incomplete checks for trust chain, identity, expiration, revocation | Use appropriate path validation/policy |
| Not preserving time evidence for long-lived signatures | Hard to prove signature predated key compromise/revocation | Store trusted timestamps and evidence per policy |
| Trusting self-declared `signedAt` fields | Signing date can be forged | Use independent time evidence when needed |
| Treating valid signatures as anti-replay | Valid transactions can be replayed | Check transaction ID, nonce, sequence/expiry |
| Rotating while verifier caches know only old key | Rejects new transactions; system outage | Pre-publish, refresh JWKS/registry, test |
| Compromised private key trusted indefinitely for new signatures | May accept attacker-forged signatures | Revoke/change binding, handle tokens/caches, investigate |
| Logging full sensitive payloads or tokens to audit | Expands data exposure scope | Log only needed metadata, control audit access |

## 12. Secure implementation checklist

- [ ] Are the **exact message and byte scope** signed clearly defined, including version and context?
- [ ] Is there an allowlist of permitted algorithms/schemes and parameters by issuer/purpose?
- [ ] Is the public key fetched from an **authenticated trust domain**, never trusting keys self-designated by unverified data?
- [ ] Is Key ID/`kid` used as a selector within the right issuer/tenant rather than proof of identity?
- [ ] Are maintained signature libraries used instead of custom RSA/ECDSA/EdDSA implementations?
- [ ] Are certificate paths, identity, key usage/EKU, validity, and revocation checked per policy when using PKI?
- [ ] Is document signature checking distinguished from certificate validation and business authorization checks?
- [ ] Is replay, duplicate transaction, or expired-message protection present when required by the application?
- [ ] For long-term verification, are trusted timestamps, certificate chains, and appropriate status evidence retained?
- [ ] Is there a plan for signer key rotation, publishing new public keys, and updating verifier caches?
- [ ] Is there an incident process for compromised private keys distinguishing new signatures from historical evidence?
- [ ] Does KMS/HSM enforce least-privilege signing rights; are verifiers denied private keys or unneeded `Sign` permissions?
- [ ] Do audit logs capture key ID, algorithm, verdict, policy version, and request ID without leaking secrets?
- [ ] Have modified messages, modified signatures, wrong keys, wrong algorithms, expired/revoked certs, and replay cases been tested?

## 13. Self-check questions

**1. When `Signature.verify` returns true, can we conclude the signer is company A?**  
No. That only states the signature is valid for the provided public key under the algorithm/data bytes. You must verify that the public key belongs to company A and has an appropriate usage purpose.

**2. Why can two JSON documents with identical data yet different field order cause signature mismatch?**  
Because signatures normally operate on **specific bytes**, without automatically treating two JSON representations as semantically equivalent. Agree on serialization/canonicalization or sign exact transmitted bytes.

**3. Do RSA-PSS and RSA-OAEP serve the same purpose?**  
No. RSA-PSS is for signing/verifying; RSA-OAEP is for encrypting/decrypting small data or wrapping keys.

**4. Why must a public key not be picked from a URL self-specified by a JWT?**  
Because an attacker can control the URL to feed the verifier a fake key. Public keys must come from the issuer's configured and authenticated key set.

**5. Do digital signatures prevent replay?**  
Not automatically. A valid signature over the same message remains valid when replayed; the application must check IDs, time, nonces, or transaction states.

**6. Does a certificate expiring today mean all signatures created last year are invalid?**  
Not by default. Historical verification depends on signing-time evidence, certificate status at the relevant time, and acceptance policies.

**7. Why don't verifiers normally need `Sign` permission in KMS?**  
Because verification uses the public key, whereas `Sign` uses the private key. Separating permissions limits signature forgery if a verifier is compromised.

**8. Can a validly signed invoice be considered approved for payment?**  
No. A signature is only evidence of integrity/signing origin. Signing authority, transaction value, partner status, and approval workflows still must be checked independently.

## Key takeaway

**Signature verification checks a digital signature against exact message bytes using the right public key, algorithm, and parameters; that is only the cryptographic check layer.** To accept a transaction, the system also must **authenticate the public key origin, validate certificate/key status, verify context and business authorization, prevent replay**, and manage historical evidence when needed. Solid designs link **asymmetric cryptography, digital signatures, KMS/HSM, private key lifecycles, public key distribution, cryptoperiod, rotation, revocation, access control, and auditing**. No strong signature algorithm can compensate for trusting a public key under the wrong identity or skipping an approval workflow.
