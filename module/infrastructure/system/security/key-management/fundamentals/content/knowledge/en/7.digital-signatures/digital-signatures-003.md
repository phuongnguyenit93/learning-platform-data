# Verification key: digital signature verification keys and establishing trust

## 1. Why is a verification key needed?

Suppose a Java service receives a digitally signed **payment notification**. The service calls the signature verification function and gets **true**. Is that enough to conclude the notification was sent by the legitimate payment provider?

**Not enough.** The signature check only answers whether **the signature matches the message and the supplied verification key**. If an attacker can insert their own **fake verification key** into the system and sign a message with the corresponding private key, verification can also return true. The algorithm was not broken; the flaw lies in the **origin and trusted authority of the verification key**.

A **verification key** is the key used to **check a digital signature**. In asymmetric digital signature systems such as **Ed25519, ECDSA, or RSA-PSS**, the verification key is usually the **public key** corresponding to the signer's **private signing key**. Public keys can be shared, yet the system must prove the key truly belongs to the **right identity and right purpose**.

~~~text
Issuer:
    Message + private signing key ──Sign──> Signature

Recipient:
    Message + signature + trusted verification key
              └──────── Verify ────────> true / false

If using a verification key substituted by an attacker:
    Verify may return true, but the signer identity is untrusted.
~~~

This lesson sits in the **Digital signatures** chapter of the key management module. It connects signature algorithms with **PKI/certificates, JWKS, KMS/HSM, authorization, rotation, revocation, auditing, and incident response**.

### Learning objectives

After this lesson, you can:

1. Distinguish verification key, signing key, public key, private key, certificate, and HMAC key.
2. Explain what **`Verify = true`** proves and what it does not prove.
3. Select and validate verification keys via trust stores, digital certificates, trust configs, or JWKS.
4. Check **algorithm, key usage, issuer identity, version, and allowed scope** before trusting a signature.
5. Design the verification key lifecycle: registration, distribution, usage, rotation, revocation, historical retention, and destruction.
6. Use Java 17 signature APIs to verify Ed25519 with properly formatted public keys.
7. Identify risks of key substitution, algorithm confusion, stale key caches, replay, and signing-permission abuse in KMS/HSM.

## 2. What is a verification key? Distinguishing key roles

### 2.1. Signing key and verification key

In asymmetric digital signatures, the **signing key** is typically the **private key**; the **verification key** is the **corresponding public key**.

| Criterion | Signing key | Verification key |
| --- | --- | --- |
| Role | Creates signatures on messages | Verifies signatures on messages |
| Secret? | **Yes**, must be protected | Normally **no**, can be distributed |
| Authorized users | Only specific workloads/people with signing rights | Parties permitted to verify |
| Primary risks | Leakage or abuse to sign forged messages | Substitution, wrong identity binding, overly broad trust, or failure to revoke |
| Common storage | KMS/HSM, protected private keystore | Trust store, X.509 certificates, JWKS, public key config |
| Lifecycle | Generate, grant signing rights, rotate, disable, destroy | Register identity, publish, update, revoke trust, retain history |

A key pair has a mathematical relationship: a signature created with the private key is checked by the corresponding public key. In properly implemented modern algorithms, the private key cannot practically be derived from the public key using conventional techniques.

**Crucially:** the fact that a public key is not secret **does not mean trust store contents can be modified freely**. If an attacker replaces the public key an application uses to verify, they can alter whom the application considers to have "validly signed."

### 2.2. Is a verification key always a public key?

Within **asymmetric digital signatures**, yes. However, the term "key used to verify" is sometimes used broadly for other mechanisms:

- **HMAC/MAC:** the verifier must hold the same **symmetric secret key** as the MAC creator, unless a key management service provides a `VerifyMac` API separating permissions without exposing key material. This is **MAC verification**, not a public-key digital signature.
- **Ed25519, ECDSA, RSA-PSS:** the verifier uses a **public verification key**, which can be published; the signer uses the private signing key.
- **Plain hash (SHA-256):** has no verification key. The verifier merely compares digests and must obtain a **trusted reference digest** to defend against intentional tampering.
- **AES-GCM:** uses the same secret symmetric key to encrypt and decrypt and checks an AEAD authentication tag; not a digital signature.

Thus, when hearing "verification key," ask immediately: **verifying an asymmetric digital signature, a MAC, or an authentication tag?** This lesson focuses on **digital signature verification keys**.

### 2.3. Public key, certificate, and key ID are not synonymous

| Concept | Nature | Limitations |
| --- | --- | --- |
| **Verification key** | Public key used with an allowed `Verify` algorithm | Does not prove who owns the key by itself |
| **X.509 certificate** | Contains public key and metadata signed by an issuer | Must validate chain, identity, expiration, key usage, policy |
| **Trust anchor** | Pre-configured root of trust | Must be distributed and changed via secure processes |
| **Key ID / `kid`** | Identifier to locate a key in a known set | Not proof of ownership or a signature |
| **Key fingerprint** | Digest of a public key/key structure in a defined format | Useful only if the reference fingerprint comes from a trusted source |
| **JWKS** | Collection of public keys in JSON Web Key Set format | URL, contents, cache, and issuer must be authenticated per policy |

A **verification key is mathematical data**. Certificates, trust stores, and key registration workflows provide the **context to decide whether to trust that key**.

## 3. What does `Verify` actually check?

A `Verify` function can be described conceptually as:

~~~text
Verify(verificationKey, messageBytes, signatureBytes) -> true | false
~~~

Each parameter has a specific meaning:

- **verificationKey:** exact public key of the configured signature algorithm.
- **messageBytes:** the exact bytes the signer signed, or input per the specified signing scheme.
- **signatureBytes:** signature produced by the matching algorithm.
- **Algorithm and parameters:** Ed25519, ECDSA, RSA-PSS, signature format, hash, and related parameters if any.

A result of **true** proves cryptographic consistency among **message, signature, and key** under the assumption that the algorithm is secure and implemented correctly. To conclude "issuer A signed this," the system also must validate that **the key is authorized for issuer A**.

### 3.1. What `Verify` does not prove by itself

1. **Does not prove identity if the key has not been authenticated.** Anyone can generate a key pair and create a valid signature under that pair.
2. **Does not prove the message is fresh.** Old messages and signatures can be replayed intact.
3. **Does not prove the signer has authority for the business action.** A service holding a signing key might erroneously sign unapproved content.
4. **Does not guarantee content confidentiality.** Recipients and third parties can still read the message without separate encryption.
5. **Does not prove a specific human actively consented.** The private key could be used automatically, leaked, or abused by a workload authorized to sign.
6. **Does not prove the signature was valid at a historical point in time.** Requires timing rules, revocation status, and proper signing-time evidence.
7. **Does not prevent altering context outside the signed message.** If tenant ID or processing purpose sits in an unsigned header, the body signature can remain valid when the header is altered.

In legally significant workflows, the **evidentiary value of a digital signature** also depends on identity policies, key custody responsibilities, approval processes, timestamps, and applicable regulations. Never infer that `Verify = true` automatically equals legal non-repudiation.

### 3.2. Exact bytes are mandatory

If the sender signs:

~~~text
{"invoice":"154","amount":250}
~~~

and the recipient reformats it into:

~~~text
{ "amount": 250, "invoice": "154" }
~~~

the two JSON objects may be data-equivalent, yet **differ in bytes**. Standard signature checks will fail if given different bytes from those signed.

Common causes:

- Converting UTF-8 to another encoding.
- Converting LF to CRLF.
- Adding/removing whitespace or reordering JSON fields.
- Changing Unicode escaping or number formatting.
- Parsing and re-serializing an HTTP body instead of checking raw bytes per spec.
- Signing a header set while the verifier omits or reorders headers differently from the spec.

**Solution:** agree on a deterministic **serialization/canonicalization**, or verify directly over the **original protocol-specified bytes**. Do not invent ad-hoc normalization rules independently in each service.

## 4. Which algorithms use a verification key?

### 4.1. Common signature schemes

| Algorithm | Verification key | Notes |
| --- | --- | --- |
| **Ed25519** | Ed25519 public key | EdDSA signature, supported in modern JDKs; never use as an encryption key or X25519 |
| **ECDSA** (e.g., P-256 with SHA-256) | Public key on matching curve | Must use matching curve/hash/signature format; signer must handle signing nonce properly |
| **RSA-PSS** | RSA public key | Configure consistent hash, MGF1, salt length parameters; never use raw RSA |
| **RSA PKCS#1 v1.5 signature** | RSA public key | May appear for compatibility; use per policy/protocol, avoid mixing with PSS |
| **Other standardized algorithms** | Public key per respective algorithm | Verify support level, policy, format, and trust distribution |

**The algorithm name is not decorative metadata.** It determines how the public key, signature, and message are interpreted. An RSA public key is not automatically accepted for every signing mode.

### 4.2. Algorithm confusion and downgrade

If an application trusts a client-supplied **`alg`** string without matching it against policy, an attacker can attempt to force the verifier to use a different algorithm or confuse key types.

For example, in the JWT/JOSE ecosystem, permitting the **`none`** algorithm when a signature is required, or confusing asymmetric keys with HMAC keys, can cause severe vulnerabilities in misconfigured systems. Modern libraries typically include protections, yet **applications must still pin an allowlist of permitted algorithms** and bind the algorithm to key type, issuer, audience, and use case.

**Never infer from an untrusted token that the system should accept a new key type.** Headers may only provide a hint to pick a key **within the trusted configured set**.

### 4.3. Signature encoding must also match

ECDSA signatures can have multiple representations across protocols, such as **ASN.1 DER** or fixed-length concatenation of two integers per JOSE. If sender and recipient disagree on encoding, verification can fail even when the key and data are right.

With **Ed25519**, signatures have an algorithm-fixed format. When using JCA **`Signature.getInstance("Ed25519")`**, let the standard provider handle signature details rather than slicing or converting signature bytes manually.

**Do not hash a message yourself and call an arbitrary signing/verifying API** without knowing whether that API hashes internally or expects a prehash. Pure Ed25519 and Ed25519ph have different rules; RSA-PSS also has its own parameters.

## 5. How to authenticate a verification key?

A secure system needs to enforce the binding:

~~~text
(Verification key, algorithm, usage)
              +
(Owner/issuer, authorized purpose, trust policy)
              +
(Valid lifecycle state, version, constraints)
              =
Key authorized to verify a specific message
~~~

### 5.1. Trust stores and trust configuration

For services with known providers, one approach is **configuring the provider's public key or certificate** into a trust store through an approved process. When the verifier starts, it uses only keys from that trusted configuration.

Controls needed:

- Who is authorized to **add, replace, or delete** verification keys in the trust store?
- Are changes approved and audited?
- Which issuer, tenant, purpose, and environment is the key bound to?
- Can a dev/staging key ever verify production messages?
- Are there versions and update mechanisms when the signer rotates or revokes keys?

**A trust store need not be secret; it must be protected against unauthorized modification.**

### 5.2. X.509 certificates and PKI

An X.509 certificate binds a public key to subject details with an issuer's signature. A PKI-based verifier must check elements appropriate to the context:

1. Certificate chain from subject certificate to a known **trust anchor**.
2. Signatures on the certificates along the path.
3. Required identity: hostname, organization/identifier, or application-specific constraints.
4. Validity period and **Basic Constraints, Key Usage, Extended Key Usage** constraints when applicable.
5. Revocation status via **CRL/OCSP or the corresponding policy mechanism**, plus how unreachable status info is handled.
6. Whether the key is permitted for **this signature verification purpose**.

**It is insufficient** to read a public key from any certificate attached to a request and simply call `Verify`. An attacker can generate their own certificate or key pair. The certificate must be validated within a **specific trust model**, not merely by checking the certificate's own signature.

In TLS, trust policy binds to server certificates and domain names. In software release systems, trust policy may bind to a **publisher or release-signing role**. These two policies are not automatically interchangeable.

### 5.3. JWKS and the `kid` field

Many OAuth/OIDC/JWT systems use a **JSON Web Key Set (JWKS)** to publish an issuer's current public keys. The verifier can select a key based on **`kid`** (key ID) in the token header.

Illustrative format of an Ed25519 JWK:

~~~json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "kid": "issuer-signing-2026-v2",
  "use": "sig",
  "alg": "EdDSA",
  "x": "<base64url public-key bytes>"
}
~~~

This is **not a usable key**; the `x` field needs an actual public key in JWK format. In real systems, a JWKS contains a **`keys`** array of JWKs; never place private key values in a public JWKS.

Protection rules:

- **Pre-configure trusted issuers and JWKS endpoints**, normally over HTTPS with certificate and domain validation.
- Do not fetch keys from **`jku`/`x5u`** URLs or other URLs specified by an untrusted token without strict whitelist/validation policies.
- **`kid` is only a selector** to search within the trusted key set; it is neither a signature nor proof of identity.
- Bind the chosen key to **issuer, algorithm, key type, key use, and policy**; never simply match a `kid` string across any issuer.
- Manage **cache TTL**, refresh on rotation, and endpoint failure handling without falling back to unauthenticated sources.
- Prevent attackers from using `kid` to construct uncontrolled file paths, queries, or resource names.

For JWTs, **a valid signature is not enough**. The verifier also must validate issuer, audience, expiration (`exp`, `nbf` when present), token type, and business permissions per spec. A token valid for application A is not automatically valid for application B.

### 5.4. Fingerprints and pinning

A **fingerprint** is typically the SHA-256 digest of a defined key representation (such as **SubjectPublicKeyInfo DER**). The recipient can compare the fingerprint against a value supplied over an **independent authenticated channel**.

If both the public key and the fingerprint come from the same compromised website, comparing them only verifies consistency of two forged values. A fingerprint does not create trust by itself.

**Pinning** fixes keys or fingerprints into an application to narrow the accepted key set in certain models; however, you must plan **backup pins, rotation, and emergency recovery**, otherwise legitimate key changes can cause service outages.

## 6. Verification keys in a complete verification flow

Example: **InvoiceVerifier** receives signed invoices from **BillingIssuer**.

~~~mermaid
sequenceDiagram
    participant I as BillingIssuer
    participant V as InvoiceVerifier
    participant T as Trusted trust store / JWKS
    I->>I: Select message bytes per protocol
    I->>I: Sign with protected private key
    I-->>V: message + signature + key ID
    V->>V: Determine expected issuer and business operation
    V->>T: Fetch verification key belonging to allowed issuer
    T-->>V: Public key + algorithm/use/version/trust metadata
    V->>V: Check key policy, status, algorithm
    V->>V: Verify(signature, exact message bytes, public key)
    V->>V: Check timestamp/nonce/event ID against replay
    V->>V: Check tenant, invoice ID, and business permissions
    V-->>I: Accept or reject per policy
~~~

Here, **an untrusted message must never dictate which key will be trusted**. Key ID only helps pick the right key from an authenticated source.

### 6.1. Sign security-significant fields

If a message contains:

~~~json
{
  "issuer": "billing-partner",
  "tenantId": "tenant-42",
  "invoiceId": "inv-1001",
  "amount": 250000,
  "currency": "VND",
  "issuedAt": "2026-11-28T02:00:00Z",
  "eventId": "evt-1001"
}
~~~

then the protocol must define the **exact bytes signed**. If tenant, amount, issuer, or event ID are used to make decisions yet sit **outside the signed/authenticated part**, an attacker can alter them while the signature on the rest remains valid.

Also verify that **BillingIssuer** itself is authorized to sign for that tenant, account, and transaction type. Another issuer's verification key must not be substituted simply because the signature matches a key supplied in the request.

### 6.2. Wrong processing order can cause harm

**Wrong way:** receive message, read `kid` in header, fetch key from an arbitrary address in header, see `Verify = true`, then update balance.

**Right way:** determine the allowed issuer from configuration/trust policy, select the issuer's key from the authenticated set, check algorithm/status, verify exact bytes, and only then check **freshness, replay, and business authorization** before impactful actions.

Do not use unverified messages to trigger business side effects or persist critical data. Reading a small amount of **untrusted** metadata to route verification may be necessary, but treat it as a hint and apply size limits, safe parsing, and fixed policies.

## 7. Java 17 example: verifying Ed25519 with a verification key

The snippet below illustrates having a **trusted public key** from an authenticated configuration source. In this standalone demo, the program generates a key pair to provide test data; in production, the private key must stay on the signing side while the verifier loads only **approved public keys**, never taking public keys from the request under inspection.

APIs used:

- **`KeyPairGenerator("Ed25519")`**: generates a demo key pair.
- **`Signature("Ed25519")`**: signs with private key or verifies with public key.
- **`KeyFactory("Ed25519") + X509EncodedKeySpec`**: reconstructs a public key from its **X.509 SubjectPublicKeyInfo DER** representation. This is **not a full X.509 certificate**.
- **`Base64`**: encodes the DER public key to a string to illustrate configuration/exchange; it provides neither authentication nor confidentiality.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Base64;
import java.security.spec.X509EncodedKeySpec;

public final class VerificationKeyDemo {

    // Production: load base64 SPKI DER from authenticated trust configuration.
    // Never call this method with a key supplied by an untrusted request.
    public static PublicKey loadTrustedEd25519Key(String base64Spki)
            throws Exception {
        byte[] encoded = Base64.getDecoder().decode(base64Spki);
        KeyFactory factory = KeyFactory.getInstance("Ed25519");
        return factory.generatePublic(new X509EncodedKeySpec(encoded));
    }

    public static boolean verifyEd25519(
            PublicKey trustedKey, byte[] exactMessage, byte[] signatureBytes)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedKey);
        verifier.update(exactMessage);
        return verifier.verify(signatureBytes);
    }

    public static void main(String[] args) throws Exception {
        // Demo simulates publisher creating a key pair.
        // Production: private key is held in signing service / KMS/HSM.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair publisher = generator.generateKeyPair();

        byte[] message = "issuer=billing;invoice=154;amount=250000"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(publisher.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        // Simulates registering the public key via a trusted admin channel.
        // Base64 does not prove identity; trust here is a demo ASSUMPTION.
        String trustedSpki = Base64.getEncoder().encodeToString(
                publisher.getPublic().getEncoded());
        PublicKey trustedKey = loadTrustedEd25519Key(trustedSpki);

        System.out.println("Valid signature: " +
                verifyEd25519(trustedKey, message, signature));

        byte[] changed = "issuer=billing;invoice=154;amount=999999"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("Modified message: " +
                verifyEd25519(trustedKey, changed, signature));

        // Another party generates a key pair and signs the same message.
        KeyPair impostor = generator.generateKeyPair();
        signer.initSign(impostor.getPrivate());
        signer.update(message);
        byte[] fakeSignature = signer.sign();

        // Verifier retains the publisher's trusted public key.
        System.out.println("Wrong signer key: " +
                verifyEd25519(trustedKey, message, fakeSignature));
    }
}
~~~

Expected output:

~~~text
Valid signature: true
Modified message: false
Wrong signer key: false
~~~

### 7.1. Why the example is right yet still insufficient for production

- **Correct math:** the signature was created with the publisher's private key; the matching public key verifies successfully.
- **Detects content changes:** modifying part of the message invalidates the old signature.
- **Detects wrong keys:** a signature created with the impostor's private key does not match the trusted public key.
- **Trust limitation:** the demo creates and registers the key within one process; in real life, the verifier must authenticate the **public key registration process** via trust store/certificate/JWKS policy.
- **Business limitations:** lacks issuer whitelist, timestamp, nonce, event ID, anti-replay, tenant control, message-type binding, or business authorization.
- **Operational limitations:** lacks key ID, rotation, revocation, auditing, versioning, and certificate expiration management.

### 7.2. Notes when loading keys in Java

**SPKI is not a certificate.** `X509EncodedKeySpec` is a structure holding a public key encoded as SubjectPublicKeyInfo. To validate an X.509 certificate or certificate chain, use appropriate certificate-checking APIs and mechanisms such as `CertificateFactory` and `CertPathValidator`/`PKIXParameters` with appropriate trust anchors/policies; merely parsing a public key out of a certificate does not make that certificate trustworthy.

If the public key is stored in PEM format:

~~~text
-----BEGIN PUBLIC KEY-----
<base64 SubjectPublicKeyInfo DER>
-----END PUBLIC KEY-----
~~~

parse the PEM framing properly and decode the base64 section. **Do not** use a `PRIVATE KEY` label for a verification key, and do not convert Ed25519 JWK bytes into SPKI by assuming the two formats are identical. When using JWKS, use a vetted JWK/JOSE handler with explicit issuer/`alg` policies.

**Do not pick a public key with "take the first key" logic** when multiple valid versions exist. Select by trusted source, key ID, and policy, and handle missing keys or conflicting records explicitly.

## 8. Verification key lifecycle

A verification key does not need secrecy like a private signing key, yet **its trust must have a lifecycle**. A key whose bytes are intact may no longer be permitted to verify new messages because it was rotated, revoked, or its subject's authorization changed.

| Phase | Verification key | Signing key and related mechanisms |
| --- | --- | --- |
| **Key pair generation** | Public key created alongside private key, with algorithm, ID, purpose | Private key generated and protected with strong controls |
| **Registration** | Verify owner/authorization, control process of adding key to trust | Grant signing permissions to right workload and allowed content |
| **Provisioning/distribution** | Publish public key/certificate over authenticated channel | Do not publish private key; do not over-grant `Sign` |
| **Usage** | Verify with right issuer, algorithm, key usage, message bytes | Perform business checks before signing, audit sensitive `Sign` ops |
| **Rotation** | Publish new key first, use key ID/version, maintain bounded overlap | Switch signer to new private key, stop signing with old key |
| **Revocation/disabling** | Remove from allowed key set, update trust store/cert status/cache | Disable or revoke access to compromised private key |
| **Historical retention** | May retain public key, certificate, chain, revocation/timestamp evidence for historical checks | Stop new signing; decide private key retention/destruction per policy |
| **Destruction** | Remove unneeded configs or stop trusting; may retain public key for old records | Destroy private key and copies after dependency inventory |

### 8.1. Rotation requires coordination on both sides

Suppose **PaymentSigner** has been signing events with private key **K1**. Recipient **PaymentVerifier** trusts public key K1. The provider wants to transition to K2.

~~~mermaid
sequenceDiagram
    participant S as PaymentSigner
    participant T as Trusted key distribution
    participant V as PaymentVerifier
    S->>T: Register approved public K2
    T-->>V: Publish K2 alongside K1 with key ID/version
    V->>V: Authenticate key source; update trusted key set
    S->>S: Switch signing to private K2
    S-->>V: Message + signature K2 + kid=K2
    V->>V: Pick K2 in trusted set, Verify + business checks
    Note over S,V: Within valid window, K1 may handle in-flight old messages
    S->>S: Stop new signing with K1
    T-->>V: Narrow then remove K1 from policy for new messages
~~~

A controlled process:

1. **Generate/register K2:** verify subject, algorithm, purpose, and administrative permissions.
2. **Pre-publish K2:** verifiers are updated via a trusted source before the signer starts using K2.
3. **Switch signing:** new messages use private K2, accompanied by the protocol-defined key ID.
4. **Short overlap period:** verifiers can verify K1 and K2 per policy, while still enforcing timestamps, event IDs, and allowed validity windows.
5. **Remove K1 from new-message verification:** end of transition window; handle historical records separately if business requires.
6. **Check caches and dependent systems:** monitor signature verification failure rates and un-updated verifiers.

**Do not assume** every verifier picks up the new key immediately once JWKS or trust stores change. Cache TTLs, endpoint reachability, deployment order, and clock synchronization can cause widespread verification failures.

### 8.2. Emergency revocation when the private signing key leaks

If private K1 is stolen, attackers can generate **valid signatures using K1**. This is not a public-key mismatch issue: every verifier still trusting K1 may accept forged signatures.

Required actions:

- Block **`Sign` permissions** or disable the private key per KMS/HSM capabilities; investigate the leak source.
- Stop trusting **verification key K1 for new messages** under the active trust mechanism; revoke certificates if present.
- Proactively update trust stores/JWKS; address clients with stale caches, active sessions, and offline systems.
- Analyze the **exposure window** and potentially forged signatures/events.
- Generate/register a replacement key and test `Verify` capability before shifting business traffic.
- Evaluate **historical signatures** separately using signing time, trusted timestamps, and key-status evidence at signing time if required.

**Merely deleting K1 from JWKS does not delete forged tokens/signatures already created by attackers**, especially if verifiers cache old keys or data has already been processed. Coordinate revocation, expirations, replay protections, and remediation of affected transactions.

### 8.3. Certificate expiration vs. key revocation

- **Certificate expiry** indicates the stated validity period has ended. It does not prove private key compromise by itself.
- **Revocation** signals that a key/certificate is no longer trusted under policy during a period.
- **Historical signature validation** may require proof that the signature existed and the key/certificate was valid at an earlier point in time, which cannot be deduced solely by calling `Verify` against a stored public key.

Thus, if signed documents must remain provable for years, design appropriate **trusted timestamps, chain validation, revocation evidence, and archival policies**. A signature file that remains mathematically valid does not by itself satisfy requirements to prove signing time and authority.

## 9. How do KMS/HSM and signing key protection affect verifiers?

**KMS (Key Management Service)** and **HSM (Hardware Security Module)** typically help protect the **private signing key**; the verification key on the receiving side can be published more broadly. Both sides have distinct roles yet must comply with policy together.

~~~mermaid
flowchart LR
    A["App needing to sign message"] --> B["Check business authorization"]
    B --> K["KMS/HSM: Sign with private key"]
    K --> S["Signature + key ID"]
    M["Canonicalized message"] --> S
    S --> V["Verifier"]
    T["Trusted public verification key + policy"] --> V
    V --> R{"Verify + authorization + freshness?"}
    R -->|Pass| OK["Accept message"]
    R -->|Fail| NO["Reject / log event"]
~~~

**Keeping private keys non-exportable in an HSM** reduces key material leakage risk, yet **does not ensure every generated signature is business-authorized**. A workload with overly broad `Sign` access can use the legitimate private key to sign unauthorized content. Therefore:

- **Signing workload:** granted `Sign` only for required keys and purposes; validates content allowed to be signed.
- **Key administrator:** manages policy/rotation; does not automatically get rights to sign arbitrary content or read data.
- **Verifier:** needs only trusted public keys; needs neither private key read access nor `Sign` permissions.
- **Auditor:** monitors key creation/transition/revocation events and `Sign` operations; needs no private key material.

A KMS/HSM may also provide a `Verify` API, but a true return from that API **does not replace validating the key's identity/authorization**. Do not treat every key existing in KMS as authorized to sign for every issuer.

### 9.1. Verification key and envelope encryption serve different roles

In **envelope encryption**, the system uses a **DEK** to encrypt data and a **KEK** to protect the DEK, potentially via KMS/HSM. A digital signature verification key **does not directly decrypt data or wrap DEKs**.

Example:

- A record storage service uses an **AES-GCM DEK** to encrypt content and a **KMS KEK** to wrap the DEK.
- When exporting a manifest listing record digests, the service uses its **private signing key** to sign the manifest.
- A partner uses an **authenticated public verification key** to `Verify` the manifest; only when properly authorized does it use the decryption mechanism for records.

Thus, **confidentiality**, **integrity/authenticity**, and **access authorization** are independent layers that can combine:

| Goal | Appropriate tool |
|---|---|
| Content confidentiality | AES-GCM with DEK or suitable encryption mechanism |
| Protecting DEKs | KEK and key wrapping in KMS/HSM |
| Verifying manifest/message origin | Digital signature + trusted verification key |
| Allowing an account to read records | IAM and business authorization |
| Tracing signing/decryption | Audit logs, key ID/version, and alerts |

**Do not use an Ed25519 verification key as a KEK to wrap data.** Ed25519 is a signature algorithm, not an encryption or key-agreement algorithm.

## 10. Designing key IDs, metadata, and trusted sources

An organization may manage multiple verification key versions for one issuer or across many issuers. Without metadata, verifiers can pick the wrong key.

### 10.1. Illustrative verification key registry

~~~json
{
  "issuer": "billing-partner",
  "keyId": "billing-signing-v4",
  "algorithm": "Ed25519",
  "keyUse": "verify-invoice-event",
  "environment": "production",
  "trustSource": "approved-partner-onboarding",
  "verificationKeyRef": "trust-store:billing-signing-v4",
  "state": "ACTIVE",
  "effectiveFrom": "2026-11-15T00:00:00Z"
}
~~~

This is an **illustrative metadata model**, not a mandatory JWKS/X.509 standard. The public key itself can be stored via SPKI PEM, JWK, or certificate in the corresponding format.

Each record should specify:

- **Owner/issuer:** entity authorized to issue signatures.
- **Algorithm/key type:** which algorithm the key belongs to and which scheme checks it.
- **Usage/purpose:** signatures on artifacts, webhooks, invoices, or another message type.
- **Environment/tenant:** where the key is trusted.
- **Key ID/version:** supports rotation, caching, auditing, and historical key lookup.
- **Trust origin:** who verified identity and approved the key.
- **State/time policy:** pending activation, active, suspended, revoked, or retained solely for historical verification.

**Do not allow these security policy fields to be altered directly via input from the requester asking for `Verify`.**

### 10.2. Trusted keys must be managed as security configuration

Actions that should be treated as sensitive security changes:

1. Adding a new verification key for a production issuer.
2. Changing a trusted JWKS address.
3. Changing allowed key usage or algorithms.
4. Allowing an issuer to sign on behalf of another tenant or service.
5. Re-enabling a revoked key.
6. Disabling certificate revocation/hostname/policy checks or changing failure mode to "ignore errors."

Each change should require **authorization, approval, an audit trail, and a rollback plan**. Public key configuration does not require secrecy, yet must be protected for **integrity and modification privileges**.

## 11. Real-world scenario: verifying payment webhooks

Suppose **PaymentGateway** sends a webhook to **OrderService**:

~~~text
POST /payments/webhook
Headers:
  X-Key-Id: gateway-signing-v3
  X-Signature: <base64 signature>
  X-Timestamp: <issued timestamp>

Body:
  {"orderId":"O-1001","status":"PAID","amount":250000}
~~~

This is an illustrative example, not describing a specific vendor protocol. **The protocol's own documentation** must define the signing algorithm, signed byte range, signature encoding, and freshness checks. Never assume the signature covers only the body.

### Secure processing flow

1. **Route issuer:** endpoint/webhook configuration identifies the authorized provider PaymentGateway rather than accepting an arbitrary issuer and trusting it immediately.
2. **Constrain input:** validate header/body sizes, key ID/signature formats, and rate limits.
3. **Select verification key:** fetch the corresponding public key from a **trusted key registry or configured JWKS endpoint**, strictly within PaymentGateway's key set.
4. **Check policy:** matching algorithm, `ACTIVE` state, purpose `"payment-webhook"`, valid timing/version; `kid` is not a source of trust.
5. **Construct exact signed bytes:** per protocol convention, including timestamp, body, and any other fields required to be protected.
6. **Verify signature:** on failure, reject; never try skipping the signature, switching algorithms, or fetching another key from a request-supplied URL.
7. **Check anti-replay:** timestamp within window, event ID/idempotency key unprocessed; never treat a valid signature as proof of freshness.
8. **Business checks:** does order ID exist, do amount/currency match, is the state transition valid, and is the gateway authorized to confirm this order?
9. **Log:** key ID, issuer, request ID, standardized rejection reason; never log secrets or entire sensitive payloads.
10. **Handle rotation:** support new gateway keys when authenticated; do not keep old keys indefinitely.

### What happens if step 3 is missing?

An attacker generates an Ed25519 pair, puts their public key in an arbitrary field with the request, and signs a `"PAID"` body. If OrderService uses that very public key to `Verify` and then updates the order, all cryptographic checks can return **true**. The flaw lies in **deciding to trust a fake public key**, not in Ed25519.

### What happens if step 8 is missing?

The real Gateway signs a cryptographically valid notification, yet the notification references an **order ID not belonging to the current customer flow**. If OrderService skips authorization and business-state checks, it may still update the wrong order. A verification key is only one layer of message-origin authentication.

## 12. Threat model and common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting a public key attached to a request without authentication | Attacker self-signs and supplies their own verification key | Registry/trust store/certificate/JWKS with fixed issuer |
| Trusting `kid` as proof of identity | Picks wrong key across issuers or tenants | `kid` selects only within **trusted key set of right issuer**, plus policy checks |
| Letting tokens specify arbitrary `jku`/`x5u` | Can load keys from attacker sources or cause SSRF | Configured/whitelisted endpoints, HTTPS and source validation |
| Letting clients choose unconstrained algorithms | Algorithm confusion or downgrade | Fixed algorithm allowlist, check key type/use |
| Only verifying signature while skipping issuer/audience | Tokens valid for other systems are accepted | Check claims, purpose, audience, and authorization |
| Signing body while processing unprotected headers | Headers/tenant/purpose altered while signature still matches | Full signed-bytes spec, consistent canonicalization |
| Re-verifying from JSON re-serialized with different bytes | Valid signatures rejected or wrong data chosen | Verify exact bytes per protocol, canonical format |
| Lacking freshness/idempotency | Replay of validly signed messages | Timestamp, nonce/event ID, state, and expiration |
| Caching JWKS for too long | Verifiers continue trusting revoked old keys | TTL, urgent push/refresh, policy when endpoint fails |
| Removing old keys too early during rotation | In-flight messages or old records rejected | Bounded overlap, versioning, historical verify policy |
| Non-exportable private signing key yet overly broad `Sign` | Workload compromise still signs fake content | IAM least privilege, business approvals, auditing |
| Using verification keys as data encryption keys | Wrong cryptographic purpose | Separate Sign/Verify from DEK/KEK and Encrypt/Decrypt |
| Letting any admin edit trust store without audit | Keys swapped without leaving a trace | Protect config integrity, separation of duties, approvals |

### 12.1. Key substitution

**Key substitution** occurs when an attacker replaces the verification key used for an identity. They do not need the real private key; they only need to make the verifier trust a private/public key pair they control.

The core defense is **authenticating and governing public key sources**: trust anchors, exact issuers, key registries, registration workflows, protected config modification rights, and auditing.

### 12.2. Replay and expired signatures

A signature valid yesterday can remain mathematically valid today. If a `"transfer funds"` message is reprocessed without state controls, the signature only prevents data tampering rather than repeated execution.

Add **timestamps, nonces, event IDs, sequences, or token expirations** per protocol, and ensure security-relevant values lie inside the signed/authenticated part. Time checks must account for clock skew and explicit window policies.

### 12.3. Signed data when the private key is abused

Even when the verification key comes from the right source, content can still be signed illegitimately if the signing service is compromised. The system must validate authorization and business meaning **before the `Sign` step**, restrict KMS/HSM APIs, monitor anomalous signing events, and be ready to revoke keys.

## 13. Auditing and verification key incident response

**Events that should be logged:**

- Registering or replacing a public verification key for an issuer/tenant.
- Changing a trusted JWKS URL, trust anchor, algorithm allowlist, or key usage.
- Issuing/renewing/revoking certificates; adding or removing key versions.
- **`Sign`** operations using private keys in KMS/HSM: principal, key ID, purpose, outcome; never log private keys.
- Rates of invalid signatures, missing `kid`, mismatched issuer, disallowed algorithms, and replayed requests.
- Verifiers still using expired/revoked keys after policy updates.

Logs can record **timestamp, principal, key ID/version, issuer, request ID, policy version, `Verify` result, rejection reason**. Never log private signing keys, HMAC secrets, plaintext DEKs/KEKs, access tokens, or sensitive payloads merely for debugging.

### Incident scenario: production verification key was replaced

1. **Isolate trust changes:** halt further updates, restore the trusted key source after verification, and preserve evidence.
2. **Assess scope:** which applications received the fake verification key, since when, and which messages/tokens were verified?
3. **Stop new processing:** disable the affected key/issuer in verification systems; address at-risk caches and active sessions.
4. **Evaluate transactions:** identify events accepted under the fake key; execute business remediation and notification workflows per policy.
5. **Investigate modification rights:** accounts, CI/CD, secret/config management, JWKS endpoint changes, and admin logs.
6. **Recover safely:** re-register the legitimate key, test end-to-end, tighten approvals/permissions, and monitor subsequent changes.

If the incident is a **leak of the real private signing key**, simultaneously revoke signing permissions, assess the window during which forged signatures could be created, replace the private/public key pair, and notify relevant verifiers.

## 14. Verification key design and operations checklist

1. **Goal:** Are you verifying a digital signature, or an HMAC/AEAD tag? Do the algorithm and key match the role?
2. **Identity:** Which issuer/subject owns the public key, and via which trusted source was it verified?
3. **Distribution:** Are trust stores, certificates, JWKS, or pinning configured and updated securely?
4. **Policy:** Do the key's purpose, environment, tenant, algorithm, key usage, and state match?
5. **Key selector:** Does `kid` only pick within a trusted set, or can clients specify arbitrary keys/URLs?
6. **Certificate:** If using PKI, are chain, identity, validity, usage, and revocation checked appropriately?
7. **Data:** Do signer and verifier operate on the exact same message bytes or canonicalization standard?
8. **Signature encoding:** Are signature format and algorithm parameters agreed upon?
9. **Freshness:** Are timestamps/nonces/event IDs present against replay and rollback where business requires?
10. **Business authorization:** Is a valid signature checked alongside issuer, audience, and resource permissions?
11. **Rotation:** Have you pre-published new keys and controlled overlap, cache TTLs, and old-key retirement timing?
12. **Compromise:** Are emergency revocation, cache clearing, and identification of accepted forged messages covered?
13. **Historical verification:** Does long-lived data require retaining public keys/certificates and timestamp/revocation evidence?
14. **Signing key:** Is the private key protected in KMS/HSM with least-privilege IAM and `Sign` auditing?
15. **Auditing:** Are trust additions/changes, `Verify` failures, and suspicious events monitored without leaking secrets?
16. **Testing:** Have you tested right/wrong keys, modified messages, unknown `kid`, disallowed `alg`, expired certs, replay, and rotation?

## 15. Self-check questions

**Q1. An Ed25519 signature gives `Verify = true` with a public key sent directly in the request. Is the sender authenticated?**

**Answer:** Not yet. The signature matches that key mathematically, but the system does not know whether the key belongs to an authorized sender. The key must be fetched from or matched against a trusted source bound to the issuer.

**Q2. Why must a trust store still be protected even though verification keys are public keys?**

**Answer:** Public keys do not need secrecy, yet the trust store determines which keys are trusted. If an attacker can swap keys, they can place their own key on the accepted list and create forged signatures.

**Q3. Does `kid` in JWT/JWKS prove the token was signed by the official issuer?**

**Answer:** No. `kid` is only a key selection identifier. You must pick a key within the trusted set of the right issuer, verify the signature, and check claims, algorithm, key usage, and permissions.

**Q4. Can an Ed25519 public key be used to encrypt a DEK like RSA-OAEP?**

**Answer:** No. Ed25519 is a digital signature algorithm. Wrapping a DEK requires an appropriate key wrapping/public-key encryption/KEM mechanism; never swap algorithms merely because both use public/private keys.

**Q5. Why doesn't a valid signature automatically prevent a webhook from being processed twice?**

**Answer:** An old message along with its signature can be replayed intact. The system needs timestamps/nonces/event IDs, idempotency states, or sequences per protocol.

**Q6. What happens if private signing key K1 is switched directly to K2 without notifying the verification side?**

**Answer:** Verifiers not yet trusting public K2 may reject all new signatures. Publish K2 via an authenticated channel before switching the signer, then manage the overlap window and revoke K1.

**Q7. Private K1 leaked, yet K1's certificate has not expired. Can signatures from K1 continue to be accepted until expiry?**

**Answer:** No. Anyone holding private K1 can sign forged messages. Perform revocation/disabling per policy, update verifiers, analyze affected messages, and replace the key.

**Q8. An HSM keeps the private signing key non-exportable. Is the system completely safe from unauthorized signatures?**

**Answer:** No. A service with `Sign` access can be abused to ask the HSM to sign invalid content. Protect API access, validate business rules before signing, and record audit logs.

**Q9. Why might an X.509 certificate containing the right public key still be untrusted?**

**Answer:** The certificate might be issued by an untrusted CA, expired, have the wrong identity or key usage, or be revoked. Validate the certificate against the application's trust policy.

**Q10. Once a document-signing certificate expires, do all older document signatures automatically become forged?**

**Answer:** No. Historical signature checks need a policy with signing-time evidence, certificate/revocation status at signing time, and related records; mathematical `Verify` and point-in-time trust are two separate layers.

## Conclusion

**A verification key is the public key used to check a digital signature, yet `Verify` itself does not decide whom a key belongs to or who is authorized to sign a message.** Guaranteeing origin requires combining **a valid signature + an authenticated verification key + issuer/algorithm/key-usage policies + business and freshness checks**.

In a secure key management system, verification keys must be registered and distributed via **trusted trust stores, PKI, or JWKS**, with **key IDs, versions, rotation, revocation, and auditing**. The corresponding private signing key must be protected in **KMS/HSM** or an equivalent boundary with restricted `Sign` permissions. **A strong signature algorithm is insufficient if the system trusts the wrong verification key; security starts with the right decision on which keys are allowed to be trusted.**
