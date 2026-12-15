# Public Key Distribution

> **Chapter:** Asymmetric Cryptography  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is Public Key Distribution?

**Public key distribution** is the process of delivering an entity's **public key** to the right relying party while providing a trustworthy basis for the recipient to verify that **the key genuinely belongs to the claimed entity**. The entity may be a user, an HTTPS server, an internal service, an IoT device, or a document-signing organization.

Asymmetric cryptography uses **public/private key pairs**. A public key can be published widely, whereas a private key must be strictly protected. However, **not needing to keep a public key secret does not mean you can trust every public key received over the network**.

Suppose Alice wants to send confidential info to Bob. If Alice downloads a public key labeled "Bob's" from an untrusted source and encrypts data, an attacker may have replaced that key with their own public key. Alice will produce valid ciphertext, yet **encrypt for the wrong person**. Likewise, when verifying a digital signature, if an application blindly accepts a public key provided by the message sender, an attacker can generate their own key pair and signature and impersonate someone else.

Therefore, the design objective consists of two **distinct** tasks:

1. **Distributing the key value:** the recipient obtains the exact public-key bytes and associated algorithm parameters.
2. **Authenticating the key-to-identity binding:** the recipient has evidence to trust that the public key belongs to the intended entity, matches its purpose, and complies with key usage policies.

A TLS-encrypted connection protects downloading a public key **from an authenticated endpoint**. It does not prove by itself that the key content published by that endpoint genuinely belongs to another user, tenant, or service. You must define the responsibility boundary of the **key publishing source**.

## 2. Distinguishing Public Availability, Authentication, and Authorization

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Confidentiality** | Must the public key bytes be hidden? | Usually **no**; public keys are designed to be shared |
| **Integrity** | Was the key tampered with in transit? | Checking certificate signatures, using authenticated HTTPS |
| **Authenticity** | Does the key actually belong to the right subject? | Verifying TLS certificate has matching hostname |
| **Authorization** | Is the key-using subject permitted to perform this business action? | Signature is valid, yet signer is still unauthorized to approve an expense |
| **Freshness** | Has this key been rotated, revoked, or retired from this purpose? | JWKS updated after rotation; revoked certificate |
| **Availability** | Can the system fetch the right key when needed, even during incidents? | Controlled caching and key-version rollover mechanisms |

**A signature passing verification only proves validity with respect to the public key used for checking**. To conclude "Bob signed," the system must also authenticate the public key's binding to Bob and evaluate Bob's business permissions.

### Public Key, Fingerprint, Certificate, and Key ID

| Component | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Public key** | Cryptographic material used to verify signatures, encrypt for a recipient, or perform asymmetric operations | Does not carry trustworthy proof of identity by itself |
| **Key fingerprint** | Hash of a deterministic key representation (commonly SHA-256 of SPKI) | A fingerprint provided by the **same untrusted source** does not make the key trustworthy |
| **X.509 certificate** | Digitally signed document binding a public key to identifiers/attributes and validity period | Must not be trusted merely because a file is X.509-formatted |
| **Trust anchor** | Pre-installed/securely provisioned root of trust, e.g., root CA or pinned key | Never take a trust anchor arbitrarily from the party being verified |
| **Key ID / version / `kid`** | Label helping select a key within a key set | An externally supplied label is **not** proof authenticating the key |

When generating fingerprints, standardize **what is hashed and its canonical format**. SHA-256 over the full DER certificate differs from SHA-256 over the **SubjectPublicKeyInfo (SPKI)** of the public key inside that same certificate. Those two pin types behave differently when a certificate is re-issued while keeping the same key pair.

## 3. Primary Threat: Public Key Substitution

A man-in-the-middle (MITM) attacker can intercept or tamper with the key distribution channel if the channel is unprotected or the key source is unauthenticated.

~~~mermaid
sequenceDiagram
    participant A as Alice
    participant M as Attacker
    participant B as Bob
    A->>M: Request Bob's public key
    M-->>A: M's public key, labeled Bob
    A->>M: Encrypt secret using M's public key
    Note over M: M decrypts using M's private key
    M->>B: May forward, alter, or drop data
~~~

Without verifying the binding between Bob and the public key, RSA-OAEP or any strong asymmetric cipher **still operates mathematically correctly yet protects data for the wrong recipient**.

For digital signatures, the analogous scenario is an attacker distributing their own public key claiming it belongs to a legitimate organization. Verifiers observe the signature is "valid" under the forged key and mistake it for the organization's signature. **The flaw is in distributing and trusting the public key**, not necessarily in RSA-PSS, ECDSA, or Ed25519.

Related risks include:

- **Key substitution:** replacing the real public key with a fake key.
- **Stale key:** application continues using a key that is no longer trusted, revoked, or past policy expiration.
- **Key confusion:** mistakenly using a key from another environment, tenant, purpose, or algorithm.
- **Unauthorized enrollment:** attacker registers a new key under someone else's account/identity.
- **Trust-store compromise:** injecting a rogue CA or public key into the trusted source list.
- **Rollback:** forcing an application back onto an older key list or trust policy.

Every distribution mechanism must address how to counter these risks and how to handle trust evidence when it is no longer valid.

## 4. Common Public Key Distribution Models

| Model | How Origin Is Authenticated | Suitable When | Points to Watch |
| --- | --- | --- | --- |
| **PKI / X.509 certificates** | CA signs certificate; recipient verifies trust path and identity | HTTPS, mTLS, server/service identities | Trust anchors, SAN, validity, key usage, revocation |
| **Out-of-band fingerprint verification** | Compare fingerprint via an independent trusted channel | Direct key exchange, small systems, device onboarding | Verification channel must be genuinely independent and trustworthy |
| **Key pinning** | Application pre-stores allowed public keys/SPKI hashes | Controlled deployment environments for apps/devices | Rotation and recovery if pins become invalid |
| **TOFU (Trust On First Use)** | Record key on first encounter; alert if key changes | SSH host keys in certain workflows | First connection still faces MITM risk |
| **JWKS / key directory** | Fetch public key set from authenticated, trustedly configured endpoint | JWT/OIDC verification, internal signing services | Never trust token-supplied URL/`kid`; handle cache/rotation |
| **Signed key directory / key transparency** | Key lists and changes are signed or logged in auditable logs | Messaging platforms, multi-identity ecosystems | Policies to detect key changes, monitoring, and traceability |
| **DNSSEC/DANE (when deployed properly)** | DNSSEC builds an authentication chain for DNS/TLSA records | Environments with supporting infrastructure and clients | Never treat plain DNS without DNSSEC as an authenticated key source |

**No single distribution method fits every system.** Choose based on number of entities, automation level, revocation requirements, client capabilities, and trust boundaries.

## 5. PKI and X.509 Certificates: The Common Model for Servers

In PKI (Public Key Infrastructure), a **Certificate Authority (CA)** issues X.509 certificates attesting to the binding between a public key and an identity/attributes. Clients have a pre-configured set of **trust anchors** (e.g., root CAs trusted by the OS/JDK), enabling them to verify a certificate chain from the server back to a trusted CA.

~~~mermaid
flowchart TD
    Root[Root CA in trust store] -->|Verifies cert signature| Intermediate[Intermediate CA]
    Intermediate -->|Verifies cert signature| Leaf[Service certificate]
    Leaf --> Pub[Service public key]
    Leaf --> SAN[DNS identifier in Subject Alternative Name]
    Policy[Validity, key usage, EKU, algorithm, revocation] --> Decision{Trusted?}
    Pub --> Decision
    SAN --> Decision
    Root --> Decision
    Decision -->|Pass| Accept[Accept public key for matching purpose]
    Decision -->|Fail| Reject[Reject connection / verification]
~~~

### 5.1. Critical Checks

Compliant HTTPS/mTLS clients must enforce per policy:

1. **Certificate path:** signatures across the chain are valid and lead to an approved trust anchor.
2. **Exact identity:** target hostname matches the appropriate DNS name in **Subject Alternative Name (SAN)**; never check only public key or display names.
3. **Validity and algorithms:** certificate is within validity period; algorithms/key policies meet requirements.
4. **Key usage:** key usage and Extended Key Usage (EKU) match, e.g., server or client authentication.
5. **Revocation status when applicable:** CRL, OCSP, OCSP stapling, or ecosystem mechanism applied per configuration/policy.
6. **Application policy:** is the authenticated identity authorized to access that exact service/resource?

**A certificate signature is only meaningful if the trust path is properly validated.** Anyone can create a self-signed certificate with any key pair; a certificate "verifying its own signature" does not make the subject trustworthy.

### 5.2. Role of Certificate Transparency (CT)

**Certificate Transparency** logs and monitors certificates in publicly auditable logs, useful for detecting misissued or anomalous public TLS certificates. CT **adds observability** and does not replace client verification of trust chains, hostnames, validity, and trust policies. Whether CT is mandatory depends on the client/certificate ecosystem.

### 5.3. Separate Authentication Keys from Session Keys

In TLS 1.3, the public key in a server certificate is typically used to **verify the server's handshake signature**. **Symmetric traffic keys** protecting connection data derive from the key schedule, normally with contributions from ephemeral (EC)DHE. Never conclude that "HTTPS uses the RSA public key to encrypt all HTTP traffic."

**Public key distribution** establishes which server is trusted; **session key establishment** creates traffic-protection keys; **application authorization** decides whether a user or service may access data. All three layers must succeed together.

## 6. Distribution via Fingerprint, Pinning, and TOFU

### 6.1. Out-of-Band Fingerprints

In small networks or device onboarding, two parties can exchange public keys over a normal network and then **compare SHA-256 fingerprints over an independent trusted channel**: e.g., on-site provisioning, origin-authenticated QR codes, or a protected administrative channel.

~~~text
Party A receives public key K from distribution channel.
Compute f = SHA-256(SPKI(K)).
Compare f with fingerprint received via independent trusted channel.
Accept K only when both values match and identity/purpose are valid.
~~~

If an untrusted website publishes both a public key and a fingerprint side by side, comparing the two values on that same site **proves nothing about origin**: an attacker can modify both.

### 6.2. Key Pinning

**Pinning** means software pre-configures one or more approved public key/SPKI values and rejects connections or mismatched keys. Pinning can make sense where an organization controls configuration rollout and maintains transition plans.

The biggest operational risk is **rotation**: if a server changes keys before clients receive the new pin via a trusted channel, connections can fail en masse. Plan pin-update workflows, overlap windows, recovery, and testing. Homebrew pinning for mass-market apps easily causes outages without reliable update mechanisms; for standard HTTPS, **the platform's standard PKI/hostname validation is usually the right starting point**.

### 6.3. TOFU in SSH

When an SSH client connects to a server for the first time, it can record the **host public key** in `known_hosts`. Later, if the host key changes, the client warns. This is **Trust On First Use**:

- Helps detect **unexpected key changes after initial trust**.
- Does not fully protect against MITM **on the very first connection**.
- Requires out-of-band fingerprint verification or **SSH host certificates** with a trusted CA when higher security is required.

Never automatically suppress host-key mismatch warnings just to let connections proceed. It might be legitimate rotation, or it might be a rogue server.

## 7. JWKS, JWT, and Signing Service Public Keys

OAuth 2.0/OIDC systems or JWT-signing services commonly publish public keys as a **JSON Web Key Set (JWKS)** so recipients can verify token signatures. A public JWK may hold fields like `kty`, `kid`, `use`, `alg`, and key parameters; e.g., public RSA parameters are `n` and `e`.

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "issuer-signing-v3",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

This is a **format illustration**, not a usable public key. JWT algorithms have distinct verification semantics (e.g., RS256 uses RSASSA-PKCS1-v1_5 with SHA-256; PS256 uses RSA-PSS with SHA-256) and must not be swapped arbitrarily.

### Trustworthy Verification Sequence

1. **Pre-configure allowed issuer and JWKS URL:** fetch metadata over authenticated HTTPS from an approved issuer.
2. **Fetch and cache JWKS:** respect caching policy, size/latency bounds, and refresh during rotation per workflow.
3. **Treat `kid` as a selector:** look up only within **the trusted issuer's key set**; never use `kid` or `jku` from a token as an arbitrary URL to fetch keys.
4. **Lock down allowed algorithms:** check key type, `alg`, matching `use`/`key_ops` purpose; defend against **algorithm confusion**, never accepting `alg=none` when signatures are required.
5. **Verify signature and claims:** validate `iss`, `aud`, `exp`, `nbf`, and relevant application claims per policy; valid signature verification alone does not grant arbitrary access.

**Never accept a public key embedded directly by an untrusted token** to verify that token's own signature. If a token can point to an attacker's key source, the system loses its issuer trust boundary.

### JWKS Rotation

Typically, an issuer publishes **the new key before signing with it**, allowing verifiers to fetch and cache it; next, the issuer switches to signing with the new key while retaining the old public key long enough for valid existing tokens. When a key is compromised, revocation policy may require shortening acceptance windows and invalidating affected tokens.

Never bypass JWT validation errors just because a `kid` is missing from cache; the system should refresh from the **trusted JWKS source** per policy and reject if no valid key is found. Caching and JWKS endpoints must also prevent unbounded outbound queries when attackers send many bogus `kid` values.

## 8. Public Key Distribution Flow Between Services

For instance, **Billing** service signs invoices with its private key and **Archive** service needs the public key to verify. Within an enterprise, an internal **key registry** or internal PKI can be designed.

~~~mermaid
sequenceDiagram
    participant Admin as Key management team
    participant KMS as KMS/HSM
    participant Registry as Authenticated key registry
    participant Billing as Billing
    participant Archive as Archive
    Admin->>KMS: Generate/provision signing key pair
    KMS-->>Admin: Key ID + public key/certificate
    Admin->>Registry: Publish service + key + version binding
    Billing->>KMS: Authorized Sign(document)
    KMS-->>Billing: Signature + key ID
    Billing->>Archive: Document + signature + key ID
    Archive->>Registry: Fetch public key by issuer/key ID via trusted channel
    Registry-->>Archive: Public key and metadata
    Archive->>Archive: Verify binding, algorithm, policy, signature
~~~

**Key ID alone is insufficient to trust a key.** The registry must authenticate who/what registers keys, control publish/revoke permissions, and prove record origin. Archive must fetch keys only from approved registries and ensure the signing service identity matches the data being verified.

### Metadata to Manage

| Field | Meaning |
| --- | --- |
| `owner` / `subject` | Identity of person, server, workload, or tenant owning the key |
| `keyId` / `version` | Identifier and version; not a trust source on its own |
| `algorithm` / `parameters` | RSA-PSS, ECDSA, Ed25519, RSA-OAEP… and mandatory parameters |
| `purpose` | `SIGN`, `VERIFY`, `ENCRYPT`, `KEY_AGREEMENT`... |
| `publicKey` / `certificateChain` | Public material in a standardized format |
| `fingerprint` | Comparison value per specified hash and format |
| `issuedAt`, `notBefore`, `notAfter` | Issuance timestamp and policy usage bounds |
| `status` / `revocationReason` | Active, retired, revoked, or equivalent status |
| `issuer` / `trustPolicy` | Publishing source and binding authentication mechanism |
| `auditMetadata` | Publisher identity, approvals, change log, and request ID |

A secure registry needs tamper-resistant update controls, must block registering keys for unowned subjects, and retain audit history. The registry never needs to hold private keys: **private keys stay in protected KMS/HSM/keystores**, while the registry distributes public keys and metadata.

## 9. Java 17 Example: Checking Server Public Key and SPKI Fingerprint

This example uses **Java 17's `HttpClient`** to connect over HTTPS with the JDK's default TLS validation config. Once the handshake succeeds, it reads the **public key in the leaf certificate**, computes SHA-256 over the SPKI representation, and compares it with a fingerprint provisioned **from an independent trusted onboarding channel**.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.MessageDigest;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.HexFormat;
import javax.net.ssl.SSLSession;

public class PublicKeyDistributionDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Provide a pre-approved SHA-256 SPKI fingerprint in hex");
        }

        // Fingerprint must come from a trusted channel, never copied
        // directly from the page being checked.
        byte[] expectedSpkiHash = HexFormat.of().parseHex(
                args[0].replace(":", ""));
        if (expectedSpkiHash.length != 32) {
            throw new IllegalArgumentException("SHA-256 must be 32 bytes");
        }

        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/"))
                .GET()
                .build();

        // JDK default TLS validates trust chain/hostname
        // per runtime policy and trust store.
        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());
        SSLSession tls = response.sslSession()
                .orElseThrow(() ->
                    new IllegalStateException("Missing TLS session"));

        Certificate[] peerChain = tls.getPeerCertificates();
        X509Certificate leaf = (X509Certificate) peerChain[0];
        byte[] spki = leaf.getPublicKey().getEncoded();
        byte[] actualSpkiHash = MessageDigest.getInstance("SHA-256")
                .digest(spki);

        if (!MessageDigest.isEqual(expectedSpkiHash, actualSpkiHash)) {
            throw new SecurityException("Untrusted public key: pin mismatch");
        }
        System.out.println("TLS and pre-approved public key matched");
    }
}
~~~

This code illustrates **public-key distribution using TLS validation plus an approved pin**; it is not a custom PKI checker. In the example, `example.com` is an illustrative endpoint, while the real fingerprint must be supplied via a trusted workflow. If the server re-issues its certificate with a new key pair, the pin must update per the rotation process; mismatches must be investigated.

**Important notes:**

1. **Never disable hostname verification or trust validation** in the JDK just to make an example "run." Never install a `TrustManager` that accepts all certificates.
2. **SPKI pins differ from certificate pins:** an SPKI pin stays identical if a new certificate keeps the same public key; a certificate fingerprint changes whenever the certificate is re-issued.
3. **Pins need safe fallback/update mechanisms.** A single hardcoded pin can cause outages upon rotation; apps should normally start with standard PKI and add pinning only for specific requirements.
4. **A TLS server public key is not automatically an application signing key.** To verify invoice signatures or JWTs, load dedicated keys via an authenticated registry/JWKS and verify issuer binding—never grab the leaf TLS certificate's public key to verify business signatures.
5. **Never treat a successful HTTP response as sufficient business authorization.** An authenticated public key serves only policy-permitted purposes.
6. **Never authenticate a key with a fingerprint supplied by the key sender itself.** Fingerprints work only when an independent anchor of trust already exists.

## 10. Public Key Distribution in the Key Management Lifecycle

Public key distribution does not stop after initial publication. It ties directly to **generation, provisioning, usage, rotation, revocation, destruction, and auditing**.

### 10.1. Generation and Provisioning

Systems generate key pairs using secure libraries or appropriate KMS/HSMs, assigning owners and purposes. Only the public key and appropriate metadata are exported to verifiers or senders. **Private keys must be protected and permissioned separately**, never shipped alongside public keys "for convenience."

Onboarding workflows must verify **who is authorized to register a key for which identity**, including approvals or proof of possession as required. Proof of possessing a private key shows the registrant controls the pair, yet **does not prove identity** without a subject verification process.

### 10.2. Rotation and Transition

When moving from `key-v1` to `key-v2`, a common sequence:

1. Generate the new key pair inside an appropriate protected boundary and verify policy.
2. **Publish the new public key via a trusted channel beforehand** before signing/encrypting with the new key, if the application model allows.
3. Allow verifiers/clients to ingest and cache the new public key during a controlled overlap window.
4. Switch new signing/encrypting operations to the new version; store key ID/version alongside signatures or ciphertexts.
5. Retain the old public key to verify historical records or still-valid tokens per policy; for decryption keys, plan controlled retention of the **old private key** or data migration.
6. Remove the old key from acceptance sets **when dependencies and policies permit**; record the decision, timestamp, and approver.

**Do not equate "removing a public key from JWKS" with "destroying the private key."** Those are two separate actions: one stops verifiers from recognizing signatures, while the other concerns the secret material and sign/decrypt capability.

### 10.3. Revocation and Handling Key Compromise

If a **signing private key leaks**, anyone holding a copy can forge signatures as the owner. Revoke or update trust for the matching public key/certificate, replace the private key, and investigate potential forged signatures. Exact revocation mechanisms depend on PKI, JWKS, SSH CA, or internal registries; deleting a public key file on one host does not ensure all clients stopped trusting it.

If a **decryption private key leaks**, an attacker can decrypt ciphertexts made for that public key if they have the ciphertexts; replacing the public key only protects **new data** from continuing to use the old key. Assess captured ciphertexts, DEKs/wrapped DEKs, and re-encryption needs.

If **only a public key is shared widely** when it was already meant to be public, that is **not a private key exposure incident**. The real risk lies in **a public key being substituted or bound to the wrong identity**.

### 10.4. Cryptoperiod and Historical Verification

A key pair may stop being permitted for **new signatures or new encryptions**, yet the public key remains necessary to check old signatures; historical verification also depends on signing time, certificate status, timestamp evidence, and trust policies. For decryption keys, keeping only the public key **is not enough** to read old ciphertexts: the matching private key or prior data migration is required.

Hence, retention policies must separately account for **new-protection lifetime**, **old-data processing duration**, and **retention of key/cert evidence**.

## 11. Real-World Example: Distributing E-Invoice Signing Keys

An invoicing platform has an **Issuer** service signing with RSA-PSS or an approved signing algorithm; partner **Verifier** services must verify received invoices.

**When registering an issuer:**

- The organization verifies the issuer's identity ownership; the private key is generated/stored inside a KMS/HSM or appropriate boundary.
- The public key/certificate is published to an authenticated registry containing issuer ID, key ID, `VERIFY` purpose, algorithm, validity period, and change history.
- Verifiers are configured to trust the registry/CA through an independent channel; never automatically trust a public key embedded in an invoice unless the issuing origin is verified.

**When receiving an invoice:** the verifier fetches the exact public key bound to the issuer and version, checks status/policy, verifies the signature over **exact canonicalized content bytes**, and only then executes business rules. An invoice with a valid signature can still be rejected if the signer is unauthorized to issue that invoice type.

**During rotation:** the issuer publishes the new key early, verification services refresh caches, new invoices use the new key, and historical records remain verifiable under historical policy. Removing the old key from active issuance does not erase the obligation to verify already-issued invoices.

**When a forged or compromised private key is discovered:** the registry revokes the problematic binding, sends notifications to verifiers, preserves audit evidence, and assesses affected invoices/signatures. Changing only the public-key download URL without addressing client caches/trust allows partners to keep accepting the old key.

This scenario shows that **public key distribution is part of identity and trust management**, tightly coupled with **digital signatures, KMS/HSM, access control, cryptoperiods, rotation, and auditing**.

## 12. Common Implementation Mistakes

| Mistake | Why Is It Dangerous? | Mitigation |
| --- | --- | --- |
| Trusting a public key just because the file downloaded | MITM can swap keys before encryption/verification | Authenticate origin via PKI, pins, or another trusted channel |
| Trusting a fingerprint posted next to the public key on an untrusted page | Attacker can alter both key and fingerprint | Verify fingerprint via an independent trusted source |
| Checking cert signature while skipping trust chain/hostname | May accept self-signed certs or valid-CA certs for the wrong host | Use standard TLS/PKIX; verify identity and policy |
| Ignoring SSH host-key change warnings | Could be MITM or unauthorized server replacement | Verify changes via administrative workflows |
| Letting JWT specify its own JWKS URL or public key for verification | Easy to pick attacker-controlled keys, even causing SSRF | Pin allowed issuers/JWKS, validate TLS and algorithms |
| Treating `kid` as proof of key ownership | Can select keys from another tenant/issuer | `kid` is only a selector within a verified trust domain |
| Rotating keys without an overlap phase | Clients haven't fetched the new key yet; verification fails | Publish early, manage caches and transition windows |
| Keeping old keys trusted forever | Gives attackers extra time to abuse leaked keys | Validity/revocation policies, bounded retention, historical checks |
| Deleting old public keys/certs before preserving evidence | Cannot verify historical records as required | Retain controlled trust evidence and historical verification policies |
| Assuming TLS proves all JWKS payload data is legitimate | HTTPS authenticates the server, yet the source could publish a key for the wrong subject | Control publish permissions, audit registry, verify issuer |
| Logging full public keys without control | Does not leak key secrecy, yet bloats data, causes mis-tracing, and clutters ops | Log key IDs/fingerprints as needed per data policy |
| Assuming a verifier holding a public key implies business authorization | A valid signature can still violate permissions or policies | Enforce authorization independently |

## 13. Design and Operations Checklist

- [ ] Defined **who this public key belongs to** and who is authorized to publish/replace the binding?
- [ ] Selected an explicit trust mechanism: PKI, out-of-band pin/fingerprint, SSH CA/TOFU, or registry/JWKS?
- [ ] Do clients verify the **exact identity, algorithm, purpose, validity, and status** of keys/certificates?
- [ ] Are trust anchors distributed and updated via **authenticated channels**, never taken arbitrarily from requests?
- [ ] Never disabled certificate, hostname, SSH host key, or registry signature checks?
- [ ] For JWTs, does `kid` only select within a trusted issuer, `alg` sit in an allowlist, and claims get verified?
- [ ] Does metadata include `keyId`, version, issuer/subject, algorithm, purpose, timestamps, and status as needed?
- [ ] Are private keys protected separately via KMS/HSM/keystores with least-privilege `Sign`/`Decrypt`?
- [ ] Does rotation include early publication, cache/client updates, and retaining old keys for valid windows?
- [ ] Is there a process for revocation, incident notification, removing trust, and handling caches on private-key compromise?
- [ ] Accounted for data encrypted to old keys and historical signatures needing verification?
- [ ] Do audits log who registered/changed/revoked keys, who used private keys, when, and outcomes?
- [ ] Tested MITM, wrong-hostname/tenant keys, expired certs, unknown `kid`, and pin mismatches?

## 14. Self-Check Questions

**1. If public keys are meant to be public, why must distribution be protected?**  
Because what needs protection is **integrity and origin**. If an attacker swaps keys, data can be encrypted for the wrong party or forged signatures accepted as valid.

**2. Is a SHA-256 fingerprint taken from the same page hosting the key enough to authenticate identity?**  
No. Fingerprints or bindings must arrive through an independent trusted source; otherwise, an attacker can alter both.

**3. Can self-signed X.509 certificates be used inside internal systems?**  
Yes, when public keys/trust anchors are provisioned and pinned via a trusted process. However, **self-signed** creates no automatic trust; clients still need explicit trust configuration and proper identity validation.

**4. Why is `kid` in a JWT insufficient to decide a key is trustworthy?**  
Because `kid` is a label controllable by the token creator. Use it only to select a key within the JWKS set of a pre-configured, authenticated issuer.

**5. When a signing service rotates private keys, can all old public keys be deleted right away?**  
Not by default. Unexpired tokens and historical signatures may still need old keys for verification per policy. However, if a key was compromised, early revocation and exception handling may be necessary.

**6. If a decryption private key leaks, does publishing a new public key solve legacy data?**  
No. Legacy ciphertexts/wrapped DEKs captured by an attacker can still be decrypted. Assess scope and rotate keys/re-encrypt data as needed.

**7. Does TLS guarantee a third party's public key inside an HTTP response is always trustworthy?**  
No. TLS authenticates the endpoint and protects transport, yet that endpoint must still be authorized to publish the third party's binding and adhere to auditing policies.

## Key Takeaways

**Public key distribution is the process of distributing public keys with trustworthy evidence that the key belongs to the right subject and is used for the right purpose.** Keys can be public, yet **the binding between identity and key must be authenticated**. Mechanisms like **PKI/X.509, trust anchors, out-of-band fingerprints, pinning, SSH TOFU/host certificates, and JWKS** address different contexts. Safe operation requires pairing public key distribution with **private key protection in KMS/HSM**, least privilege, rotation, revocation, cryptoperiods, versioning, auditing, and business authorization. Strong RSA or ECC algorithms cannot compensate for an application mistakenly trusting an attacker's public key.
