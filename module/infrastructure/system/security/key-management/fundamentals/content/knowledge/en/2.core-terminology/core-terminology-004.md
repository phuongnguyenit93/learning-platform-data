# Public Key: What Is a Public Key and Why Must It Still Be Managed?

## 1. Public Key in the Cryptographic Key Management Picture

A **public key** is one component of an **asymmetric key pair**. The key pair consists of:

- **Public key:** designed to be shared with parties who need to use it; typically used to **verify digital signatures**, **encrypt data for the private key holder**, or participate in a **key agreement protocol**, depending on the algorithm type.
- **Private key:** must be strictly protected and access-controlled; can be used to **create signatures**, **decrypt**, or participate in key agreement, depending on the algorithm.

The two keys are mathematically related but not identical. With modern algorithms and parameters implemented properly, possessing the public key does not allow deriving the private key through ordinary practical methods.

**Key takeaway:** a public key does not need to be kept secret, yet it **must belong to the right subject, match the right purpose, and not be substituted**. Lifecycle management of public keys is a mandatory part of *key management*, alongside private key protection, permission control, rotation, revocation, and auditing.

### Opening Example: Bank Transfer Notification with a Tampered Public Key

Suppose an application fetches a bank's public key over an unauthenticated path and uses that key to check the signature on a wire transfer notification. An attacker controlling the network path replaces the real public key with one they generated and sends a fake notification accompanied by a signature created with the attacker's private key.

The signature check may still return **true** because the signature matches the fake public key. The signing algorithm was not broken: the system trusted **the wrong key**. Therefore, the security question is not just "Is the signature valid for this key?" but also "**Does this key genuinely belong to the bank authorized to sign?**".

After this lesson, learners can explain what a public key is, distinguish it from private keys and symmetric keys, select the right role for a public key in encryption/signing/key agreement, authenticate key origin, and design a public key management lifecycle for real-world systems.

## 2. Distinguishing Public Key, Private Key, and Symmetric Key

| Characteristic | Public key | Private key | Symmetric key |
| --- | --- | --- | --- |
| Model | One half of an asymmetric key pair | The other half of an asymmetric key pair | A single secret key used in both encryption and decryption directions |
| Secret? | Typically **no** | **Yes** | **Yes** |
| Typical operations | Verify signatures; encrypt to recipient; support key agreement | Digital signing; decryption; participate in key agreement | Encrypt and decrypt data, e.g., AES-GCM |
| Critical trust condition | Key must be bound to the right identity/subject, algorithm, and purpose | Must not be leaked or used without authorization | Must not be leaked; properly generated and used |
| Storage examples | X.509 certificate, JWKS, trusted public key store | KMS/HSM, secure keystore | KMS, secret manager, DEK wrapped by KEK |

Several misconceptions to avoid:

1. **A public key is not a password, API key, or access token.** Knowing a public key should never be treated as proof of permission to log in or call an API.
2. **A public key does not self-authenticate identity.** A key is mathematical data; a trust mechanism is needed to verify the key belongs to the right person, service, or organization.
3. **Not every public key can do everything.** An **Ed25519** key verifies signatures; an **X25519** key is for key agreement; an **RSA** key can participate in encryption or signing depending on algorithm and policy. Never swap usage purposes.
4. **Asymmetric encryption does not completely replace symmetric encryption.** In practice, large data is usually encrypted with a **symmetric DEK** (e.g., AES-GCM); asymmetric mechanisms only encrypt or encapsulate small key material, or establish session keys.

## 3. What Does a Public Key Do in Each Group of Cryptographic Mechanisms?

### 3.1. Digital Signature Verification: How Does a Public Key Check Who Signed?

A party holding the private key can generate a signature over a message's content; the recipient uses the corresponding public key to verify it.

~~~text
Signer:     Message + Private key --Sign--> Signature
Recipient:  Message + Signature + Public key --Verify--> Valid / Invalid
~~~

Example: a software distribution system signs a release manifest with a private key. Clients verify the signature using the publisher's **authenticated** public key. If the manifest is altered without a valid signature, verification fails.

When properly implemented, a signature helps verify **integrity** and **cryptographic authenticity of the party controlling the private key**. To conclude it is a specific publisher, the verifier must trust the binding between the public key and the publisher's identity.

Digital signatures **do not encrypt content**: anyone with the message can still read it unless the content is separately encrypted. A valid signature also does not inherently prove that a specific human approved a transaction, because a private key or signing service could be abused.

Examples of related algorithms/modes:

- **Ed25519:** digital signature algorithm; public key verifies, private key signs.
- **ECDSA:** elliptic-curve signature algorithm; random number generation per signature must be done properly (or use an appropriate deterministic implementation).
- **RSA-PSS:** recommended signature scheme for new RSA designs where ecosystem-appropriate; avoid defining custom signing based on raw RSA.

### 3.2. Encrypting to a Recipient: How Does a Public Key Let Anyone Send Confidential Data?

In public-key encryption, the sender encrypts with the **recipient's genuine public key**, and the recipient decrypts with the **corresponding private key**:

~~~text
Sender:     Plaintext + Recipient's Public key --Encrypt--> Ciphertext
Recipient:  Ciphertext + Own Private key --Decrypt--> Plaintext
~~~

If the public key is replaced with an attacker's key, the sender can end up encrypting data for **the wrong recipient** even though the encryption algorithm is completely secure.

Algorithm capabilities must be distinguished:

- **RSA-OAEP** can encrypt small amounts of data limited by key size and OAEP parameters; do not use RSA directly to encrypt entire large files.
- **X25519 is not a direct encryption algorithm.** It helps two parties compute a shared secret; the result is passed through an appropriate **KDF** to produce session keys before using authenticated symmetric encryption.
- Modern designs often use **hybrid public-key encryption** or a standardized **KEM/DEM** mechanism: the asymmetric part establishes/wraps the key, and the symmetric part protects the content.

**Limitation:** merely encrypting with the recipient's public key does not prove **who the sender is**. If the application needs sender authentication, signatures or an appropriate authentication mechanism must be added.

### 3.3. Key Agreement: Public Keys Are Not Necessarily Used for Encryption

Some protocols, such as (EC)DH or X25519, allow two sides to combine **their own private key** and **the other side's public key** to compute shared secret material. In a proper protocol, that secret is processed through a KDF and used to establish session keys; never use the raw agreement output directly as an AES key while skipping protocol-specified steps.

~~~mermaid
sequenceDiagram
    participant A as Client
    participant B as Server
    A->>B: A's ephemeral public key
    B->>A: B's ephemeral public key
    Note over A,B: Each side uses its own private key and the peer's public key
    A->>A: Compute shared secret, derive session keys
    B->>B: Compute shared secret, derive session keys
    Note over A,B: Protocol must authenticate peers and bind handshake transcript
~~~

**Eavesdropping protection does not equal impersonation protection.** Without authenticating public keys/the protocol, an active attacker in the middle can negotiate two separate session keys with both sides (*man-in-the-middle*).

In **TLS 1.3**, the server certificate primarily serves to authenticate server identity and sign the handshake; session keys are established from ephemeral key agreement. Modern TLS should not be described as "the browser takes the RSA public key from the certificate and encrypts the entire connection with RSA."

## 4. Why Must a Public Key Still Be Trusted?

### 4.1. Verifying a Signature Against an Arbitrary Key Is Not Enough

Mathematically, the verification check typically has the form:

~~~text
Verify(publicKey, message, signature) -> true | false
~~~

A **true** result only states that the signature corresponds to the **public key supplied to the verification function**. It does not answer on its own:

- Who generated the public key?
- Does the public key genuinely belong to the expected server, organization, or issuer?
- Is the key permitted to be used for this purpose?
- Is the key still trusted at the time of verification?

Therefore, systems must establish an **identity ↔ public key binding** (*identity binding*) through trustworthy distribution and authentication processes.

### 4.2. Digital Certificates and PKI

An **X.509 certificate** typically contains the subject's public key, subject information, issuing authority (CA), validity period, key usage constraints, and the issuer's digital signature.

A TLS server certificate verification process may need to check the **certificate path to a trust anchor**, certificate signatures, hostname, validity period, usage purpose, and revocation/status policy suited to the context. Checking only "is the certificate signature valid" is insufficient.

~~~mermaid
flowchart TD
    A["Trusted Trust anchor / Root CA"] --> B["Intermediate CA"]
    B --> C["Server certificate containing public key"]
    C --> D["Application checks chain, hostname, validity, key usage, and policy"]
    D --> E{"Trust conditions met?"}
    E -->|Yes| F["Use public key for the proper protocol"]
    E -->|No| G["Reject or handle per security policy"]
~~~

**Distinguishing three concepts:**

| Concept | What Is It? | Role |
| --- | --- | --- |
| **Public key** | Shareable mathematical key material | Signature verification, encrypting to recipient, or key agreement |
| **Certificate** | Signed data binding a public key to an identity and attributes | Helps the verifier authenticate the key–identity binding |
| **Trust anchor** | A securely configured or distributed point of trust | Foundation for evaluating a certificate's trust chain |

A public key can be shared in **SubjectPublicKeyInfo (SPKI)** format, such as PEM labeled **PUBLIC KEY**, **without an accompanying certificate**. In that case, the application must have another trust rule (for example, a key configured over a secure channel or bound to an authenticated account).

### 4.3. Other Ways to Trust a Public Key

- **Trust store / trusted configuration:** loading public keys or certificates verified via secure operational procedures.
- **Certificate pinning:** binding to a specific public key/certificate; useful in tightly controlled environments, though it can cause outages if rotation and backup mechanisms are not prepared.
- **JWKS** (JSON Web Key Set): servers publish a set of public keys in JWK format for token or signature verification systems. The JWKS endpoint must be authenticated via TLS and fetched only from configured trusted sources.
- **Fingerprint:** a hash digest (commonly SHA-256) of a canonical key representation, used to cross-check the key over an independent authenticated channel. A fingerprint is not a password and creates no trust if both the fingerprint and the key come from the same compromised source.
- **TOFU** (*trust on first use*): trusting a key on first contact and alerting when it changes; suitable in certain scenarios, but vulnerable to attack on the very first interaction.

**Key ID** (such as the **kid** field in JOSE/JWT) is primarily an **identifier for key selection**. A `kid` value does not prove key ownership, is not a signature, and should never allow clients to arbitrarily select an untrusted public key.

## 5. Lifecycle of a Public Key and Asymmetric Key Pair

A public key is easier to share than a private key, but that does not mean "broadcast once and forget." Both must be managed throughout their lifecycle.

| Phase | Tasks for Public Key | Tasks for Private Key and Controls |
| --- | --- | --- |
| **1. Generate key pair** | Select algorithm, parameters, purpose; assign key ID and subject | Generate key pair via trusted library or KMS/HSM; protect private key from inception |
| **2. Register/Provision** | Verify subject identity; issue certificate or place key into trust store/JWKS | Grant private key usage only to appropriate principals and operations |
| **3. Distribute** | Deliver public key over an authenticatable channel; manage fingerprints/certificate chains | Avoid distributing private key; restrict export and protect backups if needed |
| **4. Use** | Verify signatures, encrypt, or agree on keys with correct type/key usage | Sign/Decrypt/Derive permissions per least privilege; audit logs of sensitive operations |
| **5. Rotate** | Publish new key, manage versions and trust overlap period when needed | Create new private key, migrate workloads to new key; reduce permissions on old key |
| **6. Revoke** | Mark key/certificate untrusted; update trust store, CRL/OCSP, or key list per model | Disable or restrict corresponding private key operations; investigate affected scope |
| **7. Historical retention** | Retain public keys/certificate chains and necessary evidence to verify signed data per policy | Stop signing with private keys past their cryptoperiod; manage retention to decrypt old data if dependent |
| **8. Destroy** | Stop publishing/no longer trust key when unnecessary; public key may remain for historical verification | Securely destroy private key material and copies after inventorying dependencies |

### 5.1. Rotation Is More Than Swapping a PEM File

Suppose the **PaymentSigner** service uses key **K1** to sign webhooks; the **PaymentVerifier** service holds public key K1 to verify. When switching to **K2**, if the signer starts using K2 before the verifier knows K2, all new webhooks may be rejected. If the verifier drops K1 too early, old or in-flight messages may fail verification.

A planned process:

1. Generate **K2** and verify the key binding to PaymentSigner's identity.
2. Publish public key K2 through a trusted channel; verifiers accept K1/K2 during a **bounded transition window**, according to version and policy.
3. Switch the signing service to private key K2; attach a clear key ID to each signature so recipients locate the right key.
4. Monitor failed verification events and confirm peers have updated; after the allowed period, stop signing and remove K1 from keys permitted for verifying **new messages**.
5. Separately specify verification of signatures in historical records, requiring trusted signing timestamps if business logic must prove a signature was valid at an earlier point in time.

An old key with a **compromised private key** requires an emergency incident response process rather than maintaining a normal overlap window. Messages signed by an attacker after stealing the key can pass verification with the old public key.

### 5.2. Key Revocation, Certificate Expiration, and Historical Validity

These are three distinct concepts:

- **Certificate expiration:** the validity period stated in the certificate has ended. This does not automatically prove the private key was compromised, nor does it mean all previously valid historical signatures become forged.
- **Certificate/key revocation:** information indicates the certificate/key should no longer be trusted before its scheduled expiration. Verifiers need policies and effective status-checking channels; caching or offline verification can introduce delays.
- **Untrustworthy past signatures:** requires separate evaluation when a private key may have been compromised, based on exposure timeframe, trusted timestamps, and evidence retention rules. One cannot look solely at mathematical signature validity and conclude all old messages remain trustworthy.

For X.509 certificates, **CRL** and **OCSP** are two common mechanisms for providing revocation status, though checking behavior and handling when status services are unreachable depend on policy and application type. With **JWKS**, removing a key from the trusted list causes verifiers to reject signatures using that key once caches refresh.

## 6. Common Risks If Public Keys Are Mismanaged

| Mistake | Possible Consequence | Countermeasure |
| --- | --- | --- |
| Downloading a public key from an unauthenticated URL and trusting it immediately | Man-in-the-middle swaps key; verifies forged signatures or encrypts to wrong party | Proper TLS, matching certificate/trust anchor, verify fingerprint via trusted channel |
| Trusting any public key attached to a request | Sender generates own key pair, self-signs, and claims to be an authorized party | Bind key to issuer, account, or authenticated identity |
| Relying solely on the `kid` field | Attacker selects another key or exploits key-selector confusion | Look up keys only in a trusted set; pin allowed algorithm per key/purpose |
| Using a signing public key as an encryption key | Algorithm errors or misunderstood security guarantees | Classify keys by Sign, Verify, Encrypt, Decrypt, Derive; separate purposes |
| Not implementing a rotation plan | Key replacement causes outages; valid tokens/signatures get rejected | Version management, pre-publication phase, cache TTL, and monitoring |
| Having no revocation path | Keys of disabled subjects remain accepted | Revocation policy, updated trust lists, and incident notification mechanisms |
| Not controlling Sign calls in KMS/HSM | Non-exportable private keys are still used to sign unauthorized content | Least-privilege IAM, business validation before signing, auditing, and alerting |
| Blindly trusting a signature while skipping business logic | Valid signature from issuer does not mean a valid request | Check permissions, context, expiration, audience, nonce/replay per protocol |

Specifically, when using a public key to verify a **JWT**, in addition to verifying the signature, the system must check relevant claims such as **issuer**, **audience**, **expiration**, **not before** (when applicable), and business authorization. Never allow a token to specify an arbitrary URL to fetch verification keys, or trust an algorithm requested by untrusted input.

## 7. Java Example: Using a Public Key to Verify an Ed25519 Signature

The following example uses standard Java APIs (JDK 15 and above support Ed25519). It generates a key pair for illustration, signs a message with the private key, and verifies with the public key.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class PublicKeyDemo {
    public static void main(String[] args) throws Exception {
        // Demo: generate a key pair in memory.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        byte[] message = "transfer:order-1001:amount-250".getBytes(
                StandardCharsets.UTF_8);

        // Signer: only an authorized component may use the private key.
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        // Verifier: needs the signer's authenticated public key.
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        boolean valid = verifier.verify(signature);

        System.out.println("Signature valid: " + valid); // true

        // Modifying the message causes the old signature to fail verification.
        byte[] changedMessage = "transfer:order-1001:amount-999".getBytes(
                StandardCharsets.UTF_8);
        verifier.initVerify(pair.getPublic());
        verifier.update(changedMessage);
        System.out.println("Modified message valid: "
                + verifier.verify(signature)); // false
    }
}
~~~

This example proves the **correctness of signing/verification**, not the signer's identity: the program generates the entire key pair itself, so it naturally knows the corresponding public key. In real systems, the verifier must obtain the public key from an **authenticated source** (trust store, verified certificate, or trusted key configuration).

In production deployments:

- Consider generating, storing, and signing with **KMS/HSM** under strict policies; the private key does not necessarily need to be exported to the JVM.
- Tag keys with **key ID**, subject, purpose, state, and validity period; resolve rotation/revocation before issuance.
- Control permissions to call signing APIs: keeping the private key safe while letting any request get signed is a design flaw.
- Never log/export private keys, embed keys in source code, or regenerate key pairs on every service startup if keys must remain stable across deployments.
- If you want to use a public key for **encryption**, implement an encryption mechanism designed for that purpose; **do not use Ed25519 as an encryption algorithm**.

## 8. How Do Public Keys, KMS/HSM, and Envelope Encryption Relate?

In the **envelope encryption** model, data is usually encrypted with a symmetric **DEK (Data Encryption Key)**, while a **KEK (Key Encryption Key)** protects the DEK. Depending on architecture, you can use a symmetric KEK in KMS, or a mechanism that **wraps/encapsulates the DEK using the recipient's public key**.

~~~mermaid
flowchart LR
    M["Data to encrypt"] --> A["AES-GCM with random DEK"]
    A --> C["Ciphertext + nonce + tag"]
    K["Recipient's genuine public key"] --> W["Supported DEK wrapping/encapsulation mechanism"]
    D["DEK"] --> A
    D --> W
    W --> E["Wrapped DEK"]
    C --> S["Storage"]
    E --> S
    P["Private key protected in KMS/HSM"] -. "Only authorized party unwraps DEK" .-> E
~~~

Example: a system sends a file to a partner, creates a new DEK to encrypt the file, then encrypts/encapsulates the DEK with the partner's **verified** public key. The partner uses the corresponding private key per protocol to recover the DEK and decrypt the file. Never embed the partner's private key in the sending application.

With this architecture, you must still ensure:

1. The partner's public key is **the right key**, still valid, and permitted for the right purpose.
2. The chosen key-wrapping algorithm or KEM is a **standardized, appropriately authenticated mechanism**; do not invent your own cryptographic protocol.
3. The DEK is generated securely; nonce/IV and authenticated encryption are properly managed.
4. Authorization to use the private key at KMS/HSM is controlled by IAM, business policies, and auditing.
5. Rotation, revocation, and historical data decryption align with retention periods.

**Do not confuse KMS/HSM with proof of identity:** retrieving a public key from a KMS API does not inherently prove it belongs to the intended partner; users must still verify the account, ownership policy, or inter-organization key exchange process.

## 9. Auditing and Monitoring the Public Key Lifecycle

Even though public key material can be public, **creating, adding, replacing, authorizing, or revoking a trusted key** is a sensitive operation. There should be logs and alerts for:

- Who registers or replaces a public key of an account, service, or partner; what identity/authorization verification source was used.
- When a certificate/JWKS changes; which keys were added, removed, and which application scopes are affected.
- Certificate issuance, renewal, expiration, and revocation events; cache and update status at verifiers.
- Who requests **Sign/Decrypt/Derive** with a private key in KMS/HSM, from which workload, and whether the operation succeeded or was denied.
- Sudden spikes in invalid signature rates, unfamiliar keys appearing, or verification requests using non-existent key IDs.

Logs can include key ID, fingerprint, event, workload identity, timestamp, request ID, and outcome, but **never log private keys, plaintext DEKs, or sensitive data plaintext**. If placing a public key in logs to assist investigation, control size, integrity, and sensitivity of accompanying metadata.

## 10. Practical Scenario: Webhook Verification Service

A Java system receives webhooks from a payment provider. The provider sends payload, signature, and key ID, while publishing a set of public keys on a JWKS endpoint.

Principled secure workflow:

1. Register the provider's **trusted issuer and JWKS address** from vetted configuration; never take the endpoint from an arbitrary webhook header.
2. Fetch JWKS over HTTPS with proper certificate verification; manage caching and key refresh per policy.
3. Read the key ID from the webhook to **select** a key from the trusted set; the chosen key must have a permitted type and algorithm matching verification purpose.
4. Verify the signature over the **exact byte sequence the sender signed** (including canonicalization rules if the protocol has them), without modifying the body prior to checking.
5. Check timestamp, event ID, issuer, target account, and acceptance limits to prevent replays per provider specification.
6. Only **after the webhook is authenticated**, apply business processing and check for replay/already-processed state.
7. Log occurrences of missing keys, signature errors, keyset updates, and trust configuration changes; establish an emergency revoke procedure.

**Assumption to avoid:** "If the signature is valid, definitely transfer the money." The signature indicates the data was signed by the party holding the trusted private key; the system must still check whether the event is valid for its **order, amount, recipient, and transaction state**.

## 11. Checklist for Using Public Keys Properly

1. **Who** does this public key belong to, and how was that verified?
2. Which **Verify / Encrypt / Derive** operation does the key support; which algorithms are allowed?
3. Are public keys separated by **environment, subject, tenant, and purpose** when needed?
4. If there is a certificate, does the system check **trust chain, name, validity period, purpose, and appropriate revocation policy**?
5. If using JWKS, is the endpoint **pinned from a trusted source**; do `kid` controls and caching block unauthorized key substitution?
6. Is there a process for **pre-publishing new keys before cutover**, handling old keys, and emergency revocation?
7. Is there a plan to verify **historical signatures/data** after a key or certificate expires?
8. Where is the private key stored, who has **Sign / Decrypt / Derive** permission, and which events are audited?
9. Does the recipient check **business permissions, expiration, replay protection, and context** after cryptographic verification?
10. When key substitution or private key compromise is detected, can you **determine scope, disable, and recover** within an acceptable timeframe?

### Knowledge Self-Check

**Question 1.** If a public key is not a secret, why is an attacker replacing a public key on a website still dangerous?

**Answer:** Because users might encrypt data for the attacker or trust signatures created by the private key matching the fake public key. The authenticity and integrity of the key distribution path must be protected.

**Question 2.** A server receives a valid signature using a public key attached to the request itself. Has the sender been authenticated?

**Answer:** Not yet. `Verify` only confirms the signature matches the supplied key. You must verify that the key belongs to the right identity or issuer authorized to send the request.

**Question 3.** Can an Ed25519 public key be used directly to encrypt a document with AES-GCM?

**Answer:** No. Ed25519 is for signatures; AES-GCM uses a symmetric key. To exchange or wrap a DEK asymmetrically, an appropriate algorithm/protocol such as RSA-OAEP or a standardized KEM/DEM design is needed.

**Question 4.** When replacing public key K1 with K2, why must both signer and verifier coordinate?

**Answer:** If the signer uses K2 before the verifier trusts K2, new signatures are rejected. If K1 is dropped too early, old or queued messages cannot be verified under normal policy.

**Question 5.** A private key cannot be exported from an HSM. Can we assume there is zero risk of signature abuse?

**Answer:** No. A workload with overly broad Sign permissions can still ask the HSM to sign unauthorized content. You must enforce IAM, validate business requests, and audit.

## Summary

**A public key can be distributed widely, yet it cannot be trusted arbitrarily.** Security depends on the public key belonging to the right subject, matching the right algorithm and purpose, and still being authorized for use; the corresponding private key must be protected from leakage and abuse.

In practical key management, public keys connect **asymmetric cryptography**, **digital signatures**, **PKI/certificates**, **KMS/HSM**, **envelope encryption**, **IAM**, **rotation/revocation**, and **auditing**. The algorithm may be very strong, yet just one swapped public key or one misused private key permission is enough to make the entire security workflow fail.
