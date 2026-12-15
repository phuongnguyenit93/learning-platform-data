# MAC keys — Secret keys used to authenticate messages

## 1. What is a MAC key and why does it matter?

A **MAC key** is a secret key used by a **Message Authentication Code (MAC)** algorithm to generate and verify message authentication codes. The legitimate sender and receiver know or have permission to use the same key material, or corresponding keys per a designed symmetric protocol. A valid authentication code indicates that the message was created using a trusted key and has not been altered within the scope of the algorithm, authenticated data, and context.

For instance, a payment service sends an order-status webhook. Sending only JSON containing order status allows third parties to alter amounts, statuses, or fabricate fake requests. When two services share a **sufficiently strong MAC key**, the sender computes an HMAC over the content and specified context fields; the receiver recomputes the HMAC using the corresponding key and accepts the message only if the check values match.

In the **Hashes and MACs** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, understanding goes beyond calling an HMAC function. A MAC key must be properly generated, distributed to the right parties, kept secret, restricted in usage scope, rotated, revoked, and destroyed under control. Mechanisms like **KMS/HSM, access control, auditing**, and sometimes **envelope encryption** help systems accomplish these tasks.

> **Core point:** MAC keys produce authentication proof **between parties trusting a shared secret**. MACs do not encrypt data, do not identify one specific sender within a group sharing the key, and do not stop old messages from being replayed on their own.

## 2. MAC keys, MAC tags, and protected messages

A typical MAC scheme has two operations:

~~~text
tag = MAC.Generate(secretKey, messageBytes)

isValid = MAC.Verify(secretKey, messageBytes, receivedTag)
~~~

Where:

| Term | Meaning | Protection requirement |
| --- | --- | --- |
| **MAC key** | Secret used by the MAC algorithm | Must remain secret, sufficient entropy, exact scope and purpose |
| **Message bytes** | Byte sequence fed into the MAC calculation | Both sides must agree on exact representation and protected fields |
| **MAC tag** | Result of the MAC computation | Can travel with the message, yet must be verified properly before acceptance |
| **Algorithm / key ID** | Algorithm and key identifier used to compute the tag | Must be managed; never allow untrusted parties to downgrade configs |
| **Context** | Purpose, tenant, protocol version, timestamp, business nonce… | Must be included in MAC-authenticated data if security decisions depend on them |

~~~mermaid
sequenceDiagram
    participant A as Sending service A
    participant B as Receiving service B
    Note over A,B: Same MAC key provisioned over secure channel
    A->>A: tag = HMAC(key, message + context)
    A->>B: message + context + keyId + tag
    B->>B: Validate keyId and reconstruct exact message bytes
    B->>B: expectedTag = HMAC(key, message + context)
    B->>B: Safe tag comparison and replay check
    alt Valid, unseen, and authorized
        B-->>A: Accept
    else Invalid tag, expired, or duplicate request
        B-->>A: Reject
    end
~~~

**Because tags are not secrets**, an adversary observing a tag does not directly learn the MAC key when the MAC scheme is strong and properly used. However, **if the key leaks**, the adversary can forge valid tags for fake messages. Protecting the MAC key is just as critical as choosing the algorithm.

### 2.1. Integrity and authentication differ from confidentiality

MAC detects message tampering and proves the tag creator could use the right key. It **does not make plaintext confidential**: observers can still read JSON or HTTP bodies without an appropriate encryption layer such as TLS or AEAD.

When both **confidentiality and content authentication** are needed, prefer an **AEAD** mechanism such as AES-GCM or ChaCha20-Poly1305 per protocol design. In AEAD, the authentication tag is built into authenticated encryption; applications do not automatically need to add an external HMAC key.

### 2.2. MAC is not a digital signature

Because both A and B can produce valid HMACs with a shared secret, upon successful verification B can conclude only that **a principal authorized to use the key** created the tag. B cannot use that tag as independent cryptographic proof that only A could have signed it.

For **digital signatures**, the signer's private key stays secret and verifiers use an authenticated public key. This model fits when third parties must verify signature origin under an identity policy. MACs typically fit service-to-service communication that already shares secrets and seeks high-performance message authentication.

## 3. Distinguishing hashes, MACs, digital signatures, and AEAD

| Mechanism | Has secret key? | Primary protection | Hides content? | Notes |
| --- | --- | --- | --- | --- |
| **Plain SHA-256** | No | Computes hash value; detects changes when original digest is protected independently | No | Adversary altering message can recompute hash, so plain hash does not authenticate sender |
| **HMAC-SHA-256** | Yes: MAC key | Integrity and authentication via shared secret | No | All parties holding the same secret can create tags |
| **AES-CMAC / AES-GMAC** | Yes: AES key | MAC with each mechanism's properties and conditions | No | GMAC requires proper nonce/IV rules |
| **Digital signature** | Yes: signer's private key | Integrity, signature verification via public key | No | Public key must bind to signer's real identity |
| **AES-GCM (AEAD)** | Yes: secret encryption key | Encryption + authentication of ciphertext and AAD | **Yes**, for encrypted plaintext | Tag belongs to AEAD; nonces must be managed properly |

A hash such as **SHA-256(message)** uses no secret. An attacker modifying the message can recompute SHA-256 of the altered version. Conversely, HMAC uses a secret key in a standardized construction so outsiders cannot easily forge new tags without knowing the key.

**Never build a MAC by directly concatenating key and message and hashing**, such as SHA-256(key \|\| message) or SHA-256(message \|\| key). Naive constructions can suffer attacks depending on hash characteristics and byte concatenation. Use HMAC, CMAC, GMAC, KMAC, or a standardized mechanism suited to your requirements.

## 4. Which key types do MAC algorithms use?

### 4.1. HMAC: hash-based MAC

**HMAC (Hash-based Message Authentication Code)** combines a secret key and a cryptographic hash function in a defined construction, such as **HMAC-SHA-256** or **HMAC-SHA-384**.

Simple mental model:

~~~text
tag = HMAC-SHA-256(macKey, messageBytes)
~~~

Points to remember:

- HMAC-SHA-256 typically produces a **full 256-bit (32-byte) tag**; this is the output size and **does not mandate the MAC key itself be 256 bits**.
- For new designs, a randomly generated **256-bit (32-byte)** HMAC key is a common, easy-to-manage configuration; actual security still depends on entropy, accepted tag length, and usage.
- HMAC specifies rules for handling long/short keys per standard. Increasing key length beyond a reasonable point **does not indefinitely increase strength**, especially if source entropy stays low.
- Truncated tags may be used **only if the protocol explicitly specifies it** and forgery probability, request rate limits, and security policies have been evaluated; never arbitrarily chop tags to save bandwidth.

HMAC is commonly used in webhooks, service-to-service request authentication, KDFs, and network protocols. Although both appear in HKDF, a **MAC key for message authentication** and a **key/PRK used in key derivation** must be managed for their distinct purposes.

### 4.2. AES-CMAC: block-cipher-based MAC

**CMAC (Cipher-based MAC)** can use AES as its underlying primitive. Its MAC key is an AES key with valid lengths of **128, 192, or 256 bits**, depending on algorithm/provider/policy. AES-CMAC produces a tag up to the AES block size of **128 bits**, typically governed or truncated by protocol.

Never use the same AES key for both **data encryption** and **CMAC** as two independent purposes unless the design includes a valid key-separation mechanism. Prefer distinct keys or derive purpose-separated subkeys via a standardized KDF.

### 4.3. AES-GMAC: GCM-based MAC

**GMAC** is message authentication based on GCM mode without encrypting plaintext. Its MAC key is an appropriate AES key, while **nonce/IV is a critical parameter** and not the MAC key.

For GMAC/GCM, **reusing the same nonce with the same key** can lead to catastrophic security breaks. Do not choose GMAC merely because an AES key already exists if the application lacks reliable nonce management. When choosing algorithms, review usage count limits, IV generation rules, and applicable standard requirements.

### 4.4. Poly1305 and one-time mechanisms

**Poly1305** is a one-time-key message authentication code. When using standalone Poly1305, you must strictly obey **never reusing the same one-time key** across different messages. In **ChaCha20-Poly1305**, the per-message Poly1305 key is derived per protocol from the ChaCha20 key and nonce; hence nonces must also be managed strictly.

Never take a fixed secret string and reuse it as a Poly1305 key across messages. That mistake differs from HMAC, which is designed to reuse a secret key across many messages within reasonable usage bounds.

### 4.5. KMAC and other options

**KMAC** is a MAC family built on SHA-3/cSHAKE with key, output length, and customization string parameters per specification. Support across JDKs, providers, or KMS/HSMs may differ from HMAC. When selecting an algorithm, know the exact **MAC family**, key length and type, parameters, target security level, and real interoperability.

## 5. Choosing MAC key sizes and generating keys securely

### 5.1. Key size does not equal tag length

| Example | MAC key size | Tag length | Key points to note |
| --- | --- | --- | --- |
| HMAC-SHA-256 with 32-byte random key | **256 bits** | Full **256 bits** | Both numbers match in this config but serve different roles |
| HMAC-SHA-256 with 64-byte random key | **512 bits** | Full **256 bits** | A longer key does not lengthen the SHA-256 digest |
| AES-CMAC with AES-128 | **128 bits** | Up to **128 bits** | Tag can be truncated per appropriate protocol |
| AES-GMAC with AES-256 | **256 bits** | Typically **128 bits** | Must also manage nonces/IVs accurately |
| Standalone Poly1305 | **256-bit** one-time key per spec | **128 bits** | Never reuse one-time keys across multiple messages |

**Entropy (unpredictability)** matters more than a variable simply holding the expected byte count. A 32-byte HMAC key generated by an appropriate **CSPRNG** ideally holds 256 bits of entropy. A short password padded to 32 bytes only has the entropy of the original password.

### 5.2. How to generate MAC keys?

For service-provisioned keys:

1. Select a supported MAC algorithm, target security level, and key length per standard/protocol.
2. Generate key material via a **CSPRNG** or **KMS/HSM** with the right capability; never use timestamps, ordinary random functions, order IDs, or predictable strings.
3. Attach **key ID, version, algorithm, owner, purpose, state**, and access policies.
4. Provision to the exact workload over authenticated, protected channels; avoid exposing plaintext keys over email, chat, Git, or container images.
5. Isolate keys by environment, partner, tenant, and purpose when blast-radius containment is needed.

If compelled to use a user password as the source secret, apply an appropriate **password-based KDF** with salt and guessing-resistant parameters. A KDF raises attack cost but **cannot fully compensate for weak entropy**. For server-to-server communication, always prefer **long random keys** over human-chosen passwords.

### 5.3. Separating keys by purpose

One system may simultaneously contain:

- **DEK:** symmetric key encrypting data, e.g., AES-GCM.
- **KEK:** key protecting or wrapping DEKs, and optionally wrapping MAC keys in a suitable design.
- **MAC key:** secret generating/verifying message authentication codes.
- **Digital signature private key:** asymmetric signing key, distinct from a shared MAC key.
- **Root key:** top-level key in a key hierarchy capable of protecting multiple keys.

Never use a single key across all roles merely to store fewer secrets. When one root secret must yield multiple subkeys, use a standardized KDF such as HKDF with **distinct purpose labels and contexts**, plus version management. Key derivation still demands a sufficiently strong root secret and proper revocation procedures.

~~~mermaid
flowchart TD
    R["Root secret<br/>Strictly protected"] --> KDF["Standardized KDF<br/>Domain separation via context"]
    KDF --> M1["MAC key for Partner A webhooks"]
    KDF --> M2["MAC key for Partner B webhooks"]
    KDF --> E["Separate encryption key"]
    M1 --> T1["HMAC for A's messages"]
    M2 --> T2["HMAC for B's messages"]
    E --> C["Data encryption"]
~~~

The diagram illustrates **domain separation**. Not every KMS supports deriving subkeys from a root secret; nor should you invent multi-tier key hierarchies yourself when a standard protocol/KMS already satisfies the requirement.

## 6. Defining the exact data authenticated by MAC

A MAC tag protects **only the bytes actually passed into the computation**. If sender and receiver disagree on representation, valid messages can be rejected; worse, an ambiguous field concatenation can let an attacker alter interpretation while keeping the exact same bytes.

Example of weak concatenation:

~~~text
MAC(key, userId || amount)

userId="12", amount="345" -> "12345"
userId="123", amount="45" -> "12345"
~~~

Two distinct data pairs produce the exact same input string **due to ambiguous concatenation**, even though HMAC itself was not broken. Use a **canonical, unambiguous** format: field lengths, schema-driven binary encoding, escaped delimiters, or a mutually agreed serialization standard.

When authenticating HTTP requests/webhooks, decide explicitly:

- **Method, path, and query:** Are they inside the MAC? How are URL encoding, casing, and query order normalized?
- **HTTP body:** Authenticate exact received bytes or canonical JSON? If one side parses and re-serializes JSON, whitespace or field order changes can break the tag.
- **Timestamp and request ID/business nonce:** Are they MACed alongside the message to prevent tampering?
- **Tenant, recipient, purpose, and API version:** Are they included in authenticated data to prevent cross-context message shifting?
- **Key ID and algorithm:** Which trusted config determines the key set and algorithm? Are client-requested weak algorithms rejected?

**Never MAC only the payload** if authorization, amounts, environments, or recipients are decided by headers/paths outside the payload. Those fields must also be authenticated or bound by another trusted mechanism.

### 6.1. Context separation (domain separation)

If a MAC key must serve multiple formats due to system constraints, design **purpose labels and versions** into the authenticated data—for example, a fixed, protocol-unique prefix. Better still is using **separate MAC keys for each protocol or purpose**.

For instance, the same content bytes might appear in both a refund notice and an order confirmation. If both use the same key and MAC input without a request-type label, a tag from one context can be misinterpreted in the other.

## 7. Java practice: creating and verifying HMAC-SHA-256

Java supports HMAC through the **Java Cryptography Architecture (JCA)** via **javax.crypto.Mac**. The example below demonstrates:

1. Generating **32 random bytes** as a MAC key instead of deriving from a password.
2. Computing **HMAC-SHA-256** over the exact message bytes alongside a fixed context label.
3. Checking the full tag with **MessageDigest.isEqual** to minimize content-dependent comparison timing risks.
4. Rejecting the message when a single byte is modified.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

public final class MacKeyDemo {
    private static final byte[] DOMAIN =
            "orders-webhook:v1".getBytes(StandardCharsets.UTF_8);
    private static final int TAG_SIZE_BYTES = 32; // Full HMAC-SHA-256

    private MacKeyDemo() {}

    static SecretKey newHmacKey() {
        byte[] raw = new byte[32]; // 256 random bits
        new SecureRandom().nextBytes(raw);
        try {
            // SecretKeySpec retains a copy of the key bytes in this example.
            return new SecretKeySpec(raw, "HmacSHA256");
        } finally {
            Arrays.fill(raw, (byte) 0);
        }
    }

    static byte[] computeTag(SecretKey key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);

        // Domain separation: fixed length prefix and domain content.
        mac.update((byte) DOMAIN.length);
        mac.update(DOMAIN);
        mac.update(message);
        return mac.doFinal();
    }

    static boolean verifyTag(
            SecretKey key, byte[] message, byte[] suppliedTag
    ) throws GeneralSecurityException {
        if (suppliedTag == null || suppliedTag.length != TAG_SIZE_BYTES) {
            return false;
        }
        byte[] expected = computeTag(key, message);
        return MessageDigest.isEqual(expected, suppliedTag);
    }

    public static void main(String[] args) throws Exception {
        SecretKey key = newHmacKey();
        byte[] payload = "orderId=42;status=PAID"
                .getBytes(StandardCharsets.UTF_8);

        byte[] tag = computeTag(key, payload);
        System.out.println("Original valid: "
                + verifyTag(key, payload, tag));

        byte[] tampered = Arrays.copyOf(payload, payload.length);
        tampered[tampered.length - 1] ^= 1;
        System.out.println("Modified valid: "
                + verifyTag(key, tampered, tag));
    }
}
~~~

Expected output:

~~~text
Original valid: true
Modified valid: false
~~~

**Security notes on the example:**

- HMAC-SHA-256 produces a **32-byte** tag; the demo key is also 32 bytes, though the two sizes have different meanings.
- **computeTag** instantiates a **fresh Mac object** per call. Mac objects are stateful and must not be shared concurrently across threads without safe synchronization.
- **MessageDigest.isEqual** is designed to compare digests in a way that reduces timing dependence on content; the tag-length check can reject early because the required length is fixed. Never hand-write a loop that returns immediately on the first differing byte.
- The **orders-webhook:v1** prefix separates tag purpose. In a real protocol, also manage algorithm, key ID/version, sender ID, method/path, and serialization rules for the entire message.
- **Arrays.fill** wipes only one temporary array held by the application. It does not guarantee wiping all copies created by the JVM/provider; never log keys and avoid retaining secrets in memory longer than needed.
- The example only checks byte modification. **It lacks replay protection and business authorization**; both must live at the application layer.

In production, MAC keys must not be regenerated on every application startup and lost: sender and receiver need a secret **provisioned, stored, versioned, and recoverable** under key management procedures. If using a KMS/HSM supporting internal HMAC creation and verification, applications can call that API instead of loading key bytes into memory; actual support depends on the service.

## 8. Webhook example: authenticating content and preventing replay

Suppose a service delivers order status notifications to a partner system. The system explicitly defines its signing input:

~~~text
signature-input (illustrative format, must be specified precisely):
  protocolVersion
  senderId
  method
  canonicalPath
  issuedAt
  requestId
  SHA-256(rawBody)

tag = HMAC-SHA-256(macKeyForSender, canonicalEncode(signature-input))

Accompanying headers:
  Key-Id: partner-a-v3
  Timestamp: ...
  Request-Id: ...
  Signature: <tag encoded per specified format>
~~~

This is an **illustrative protocol layout**, not a universal standard format. Choose an unambiguous encoding (e.g., length-prefixed fields), protect timestamp/requestId inside the HMAC-authenticated data, and trust key IDs only against a configured list; never take a key ID from the request to arbitrarily look up a broadly privileged secret.

**The recipient** should execute these steps:

1. Validate schema, request size, and allowed algorithm/version; identify the exact partner, tenant, and accepted MAC key.
2. Reconstruct **canonical bytes** per specification from the received request. For raw bodies, verify the exact received bytes without re-serializing JSON differently.
3. Recompute the MAC and use an appropriate tag-comparison function; reject invalid tags or invalid tag lengths.
4. Check the **allowed time window** for timestamp and whether **requestId was already processed**; recording anti-replay state must be atomic across instances.
5. Check business permissions: is the sender allowed to act on this order, is the state transition valid, and does the data belong to the right tenant?
6. Process business logic idempotently, log necessary metadata, and avoid logging MAC keys/credentials/sensitive plaintext.

### 8.1. Why doesn't a MAC block replays by itself?

An attacker can copy a **valid message + tag** and resend it intact. The HMAC remains valid because no bytes changed. If this is a refund command, reprocessing can cause damage.

To block replays, put timestamp, requestId, version, or sequence number inside the MACed data and enforce **time limits + a store tracking used requests**. Using timestamps alone without remembering requestIds is normally insufficient to block replays inside the same time window.

### 8.2. Why doesn't MAC authentication replace authorization?

A partner with a valid MAC key can send a cryptographically valid request yet **lack permission** to modify another partner's order. Check the sender–tenant–resource relationship and business permissions. When multiple partners share one MAC key, attributing incidents and revoking a single partner becomes harder; **separate keys per partner** whenever possible.

## 9. MAC keys in KMS/HSM and envelope encryption

### 9.1. Where to store MAC keys?

A system may use:

- **KMS/HSM with MAC capability:** Generates and verifies HMACs inside a secure boundary without exporting key material to the application, if the service supports the corresponding algorithm and APIs.
- **Managed secret store:** Stores protected MAC keys, restricts access to authorized workloads, delivers over authenticated channels, and prevents exposure in logs/builds.
- **Envelope encryption:** Protects a MAC key as a secret wrapped under a KEK, unwrapping it only inside authorized application contexts when needed.

Not every **KMS key** can serve as an HMAC key. A KMS may separate **symmetric encryption keys** from **HMAC keys**, with different purposes, sizes, APIs, and policies. Never use an existing AES KEK directly for HMAC simply because both are symmetric secrets.

~~~mermaid
flowchart LR
    A["Workload A"] --> AUTH["AuthN + usage permissions"]
    B["Workload B"] --> AUTH
    AUTH --> KMS["KMS/HSM or secret store"]
    KMS --> MAC["Purpose-bound MAC key"]
    MAC --> G["Generate / Verify MAC"]
    G --> AUDIT["Audit: key ID, actor, action, result"]
~~~

If the MAC key cannot be exported from the HSM, sender/receiver can call GenerateMac/VerifyMac APIs when the design permits. If secret copies must be distributed to an independent partner, establish an **approved export/provisioning mechanism** or pick a different cryptographic model. **Never export root keys or weaken non-exportable policies merely for "easy integration."**

### 9.2. Access boundaries and auditing

Distinguish permissions:

- **Generate MAC:** Can forge valid tags for new messages, making it a sensitive privilege.
- **Verify MAC:** Checks tags via key or service; restrict by request, key, and business scope.
- **Manage key:** Create, update policies, rotate, disable, or delete keys.
- **Export/import key:** Typically the most sensitive; allow only when model and policy genuinely demand it.

Logs should capture **who**, **which operation**, **key ID/version**, **outcome**, and relevant context. Never log plaintext MAC keys, key copies, auth tokens, or unnecessary sensitive business data. Alert on anomalies such as repeated Verify failures, Generate calls from unfamiliar workloads, or out-of-process permission changes.

## 10. MAC key lifecycle: generation to destruction

| Stage | Goal and tasks | Mistakes to avoid |
| --- | --- | --- |
| **Generation** | Choose appropriate HMAC/CMAC/GMAC; generate keys with sufficient entropy and algorithm length | Keys from short passwords, timestamps, non-cryptographic RNGs |
| **Provisioning** | Bind key to exact partner/workload, tenant, purpose; deliver via trusted channel | Sending keys via email/chat, committing to Git, sharing one key across all partners |
| **Storage** | Encrypt/wrap or retain inside KMS/HSM; restrict access, controlled backups | Placing raw keys in source, container images, public config files |
| **Usage** | MAC exact bytes and context, restrict permissions, verify tags, block replays | Omitting critical fields, unsafe tag comparison, reusing GMAC nonces |
| **Rotation** | Create new key, sign new items with new key, bounded old-key verification during transition | Abrupt key swap rejecting all valid in-flight webhooks |
| **Revocation / disabling** | Stop creating or verifying with compromised key per response plan; flush caches and copies | Deleting one env var while other instances keep using the key |
| **Destruction** | Confirm no business/records still need old-key checks; clean copies and backups per policy | Destroying before verification window ends, or leaving revoked keys lingering unchecked |

### 10.1. Zero-downtime communication rotation

Suppose services use MAC key version **v1** and want to migrate to **v2**:

1. Generate v2 with a secure random source, store in KMS/HSM or secret store, attach key ID and policy.
2. Distribute v2 to the right parties and test authentication in approved environments.
3. Switch the **sender to generating tags exclusively with v2** at the designated time.
4. During a controlled transition window, the receiver can **verify with v2 and v1** based on key ID, constrained by expiration and valid traffic.
5. Monitor v1 message rates and partner/instance status, then stop accepting v1 once the window ends.
6. Disable and destroy v1 when no valid verification obligations remain, cleaning caches/copies/backups per policy.

**Never try all stored keys endlessly** per request. Use controlled key IDs, constrain allowed versions, track errors, and avoid turning the Verify API into a key-discovery oracle. Key IDs select keys, yet **are not standalone proof of authenticity** if an attacker can swap them freely.

### 10.2. When a MAC key is compromised

If an adversary obtains the MAC key, they can **forge tags** for messages the system will accept under that key. Standard procedures usually include:

- Block or restrict principals/services potentially abusing the key; investigate leak vectors and preserve logs.
- Identify affected partners, tenants, purposes, and exposure timeframes.
- Generate, distribute, and activate a new key; revoke or stop accepting the old key rapidly per incident severity.
- Audit messages/transactions accepted during the impact window for forgery, replay, or business tampering.
- Remediate the leak source across source code, logs, backups, IAM/policies, build pipelines, and copies before closing response.

**Replacing a MAC key does not automatically undo already-processed fraudulent transactions**, nor hide plaintext messages already transmitted. Incidents must be assessed at both cryptographic and business layers.

## 11. Common implementation mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Sending only SHA-256(message) to "authenticate" | Anyone modifying message can compute new hash | Use secret-keyed MAC or digital signature per requirements |
| Using a guessable password as HMAC key | Key can be guessed from observed messages/tags | Use CSPRNG/KMS; protect entropy and lifecycle |
| Comparing tags byte-by-byte returning on first mismatch | Can leak tag bytes via timing under suitable attack models | Use safe digest comparison API, enforce tag length |
| Computing HMAC over ambiguous concatenated strings | Different field sets yield identical signed bytes | Canonical encoding, length-prefix, or standardized serialization |
| Omitting path, timestamp, or tenant from MAC | Messages can be shifted across contexts | Bind all fields affecting security/authorization decisions |
| Assuming a valid tag means no replay | Old messages still carry valid tags | Authenticated timestamps, unique request IDs, and replay store |
| Sharing one MAC key across all partners | Hard to revoke one partner, widens blast radius | Separate keys, key IDs, and permissions per partner/tenant |
| Reusing same key for AES-GCM and HMAC arbitrarily | Mixes purposes, hard to analyze security of combination | Separate keys or KDF with domain separation |
| Reusing GMAC nonces under the same key | Forgery risk and breaks security guarantees | Strict nonce management, usage limits, and rotation |
| Reusing a one-time Poly1305 key across messages | Violates Poly1305 security assumptions | Use standard one-time key derivation per protocol |
| Rotating on only one instance | Unstable send/verify errors and old version lingers | Coordinate versions, caches, and old-key acceptance limits |
| Storing MAC keys in logs or deployment images | Key exposure leads to message forgery | Secrets/KMS/HSM, restrict export, and audit |

## 12. Checklist for reviewing MAC keys in real systems

When reviewing a service using MACs, answer:

1. **Algorithm:** HMAC-SHA-256, CMAC, GMAC, or Poly1305? Why chosen, and does it meet the protocol?
2. **Key source:** Was the MAC key generated via high-entropy CSPRNG/KMS/HSM or a guessable string?
3. **Lengths:** Are key size, tag size, nonce/IV, and target security level clearly distinguished?
4. **Distribution:** Which parties hold the same MAC key? Are keys separated by tenant/partner/environment/purpose?
5. **Signed data:** Are canonical bytes specified, binding method, path, body, context, time, and ID as needed?
6. **Tag check:** Are algorithm, version, and length validated and compared via a safe API?
7. **Replay/authorization:** Are anti-replay and business permission checks enforced after MAC validation?
8. **Storage:** Is the key protected in KMS/HSM/secret store; kept out of source, logs, dumps, and unprotected backups?
9. **Lifecycle:** Are key ID/version, rotation overlap windows, revocation/destruction flows, and restore tests (if needed) defined?
10. **Auditing:** Can you trace who generated/verified/modified key permissions and spot anomalies without leaking secrets?

## 13. Takeaways

- **A MAC key is a secret used to create/verify message authentication codes.** MAC protects integrity and shared-secret authenticity; **it does not encrypt data**.
- **HMAC-SHA-256** is a common choice; 256-bit random keys are convenient in many designs. **Key size differs from tag size and entropy**.
- **HMAC, CMAC, GMAC, and Poly1305** have different key-usage rules. In particular, GMAC/GCM depends on nonce management; standalone Poly1305 mandates one-time keys.
- **A valid tag does not prove a unique sender, stop replays, or replace authorization.** Bind exact message bytes, context, timestamp/request ID, and business permissions.
- **KMS/HSM, key separation, auditing, and the generation–provisioning–storage–usage–rotation–revocation–destruction process** determine real-world MAC key protection.

When designing a MAC mechanism for a Java system, start with three questions: **Who may hold or use the MAC key? Which exact bytes and context are authenticated? What happens if the key leaks or must rotate?** Answering these three clearly prevents many mistakes that strong algorithm choices alone cannot solve.
