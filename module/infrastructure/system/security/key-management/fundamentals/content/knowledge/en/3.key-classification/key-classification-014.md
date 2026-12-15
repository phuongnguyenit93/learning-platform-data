# Derived Key: What Is It, How Is It Created, and How Is It Managed?

## 1. Derived Keys in Cryptographic Key Classification

A **derived key** is a cryptographic key computed from one or more inputs using a **Key Derivation Function (KDF)**. The input can be high-entropy secret key material, a shared secret from a key agreement protocol, or a human-created password—yet **each input type demands an appropriate KDF mechanism**.

For instance, a secure data transport application obtains a shared secret from X25519 key agreement. It needs two distinct keys: one to encrypt client → server data and another for server → client. Using the exact same raw byte sequence for both complicates purpose separation and risk containment. A KDF lets both parties derive two keys with **distinct context labels**, ensuring both produce matching results given identical inputs and rules.

~~~text
Input Keying Material (IKM)
        |
        v
KDF + salt + context / purpose label
        |
        +--> Derived key A: client -> server encryption
        |
        +--> Derived key B: server -> client encryption
        |
        +--> Derived key C: message authentication
~~~

A derived key **remains a secret key whenever its intended use requires secrecy**. Being computed rather than directly randomly generated does not make it immune to exposure, unauthorized access, or algorithm misuse. Therefore, derived keys belong in **key classification** and must be governed across the full key lifecycle: generation, provisioning, storage, usage, rotation, revocation, destruction, and auditing.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **derived keys**, **DEKs**, **KEKs**, root keys, and session keys.
2. Explain the roles of **IKM, salt, context/info, output length, key ID, and KDF version**.
3. Choose accurately among **HKDF**, password-based KDFs like **Argon2id, scrypt, or PBKDF2**, and protocol-specific KDFs.
4. Analyze **domain separation**, entropy, and the risks of deriving multiple keys from one input.
5. Design a derived key lifecycle integrated with **KMS/HSM, envelope encryption, IAM, and auditing**.
6. Understand a Java example implementing HKDF-SHA256 to generate purpose-isolated keys.

## 2. How Does a Derived Key Differ from a DEK, KEK, and Root Key?

A key can be classified **by origin** and **by role**. These two dimensions are not mutually exclusive.

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Derived key** | **How** was the key formed? | A 256-bit key derived via HKDF from a session shared secret |
| **Randomly generated key** | Was the key generated directly at random? | AES-256 DEK from a KMS CSPRNG |
| **DEK (Data Encryption Key)** | **What** is the key used for? | AES-GCM key encrypting invoice contents |
| **KEK (Key Encryption Key)** | **What** is the key used for? | Key wrapping DEKs in envelope encryption |
| **Session/traffic key** | Which session or traffic does it protect? | One-direction encryption key in TLS |
| **Root/master key** | What hierarchical role does it hold? | Controlled secret used to derive child keys |

**A derived key can certainly serve as a DEK, KEK, or session key.** The word "derived" does not indicate permissions or encryption algorithm; the role must be defined explicitly in metadata and policies.

For example, a high-entropy root secret feeds a KDF to generate a child key for a reporting service. That child key can serve as a KEK wrapping DEKs. However, not every system should export a root secret to applications: secure architectures typically hold sensitive keys inside **KMS/HSM** and use derivation APIs (if available) or **GenerateDataKey / Wrap / Unwrap** instead.

### Two Designs Using Keys Differently

~~~mermaid
flowchart TB
    subgraph D["Key derivation"]
        R["High-entropy root secret"] --> F["KDF + salt + info"]
        F --> A["Derived DEK for scope A"]
        F --> B["Derived key for auth B"]
    end
    subgraph E["Envelope encryption"]
        K["KEK kept in KMS/HSM"] --> W["Wrap/Unwrap"]
        G["Random DEK"] --> W
        W --> WD["Wrapped DEK stored with ciphertext"]
        G --> C["Encrypt data"]
    end
~~~

The two approaches can be combined, yet are not identical. **Key derivation** computes a new key from secret input material; **key wrapping** encrypts an existing key using a key-protecting key. Deriving a KEK and using that KEK to wrap a DEK are **two distinct operations**.

## 3. Key Derivation Mechanics: Inputs and Security Properties

A general KDF can be represented conceptually as:

~~~text
derivedKey = KDF(secretInput, salt, context/info, outputLength, parameters)
~~~

Depending on the KDF family, not all parameters appear or carry identical semantics.

| Component | Meaning | Practical Requirements |
| --- | --- | --- |
| **IKM / secret input** | Input keying material, such as a random secret or shared secret | Needs sufficient entropy, secrecy, and compatibility with the KDF type |
| **Salt** | Auxiliary value separating derivations, preventing identical input reuse, and aiding KDF goals | Usually **non-secret**; generated and stored per KDF standard; never confuse with key |
| **Info / context / label** | Specifies purpose, protocol, environment, role, tenant, or version | Well-structured, unambiguous; bind to trusted identity/business context |
| **Output length** | Number of output key bytes | Matches consuming algorithm, e.g., 32 bytes for AES-256 |
| **Parameters / version** | KDF family, hash function, iteration/memory cost, algorithm settings | Persist version to re-derive keys and migrate safely |

**Salt does not substitute for secret input entropy.** If a user picks password "123456," adding a random salt does not turn it into a 256-bit secret. Conversely, given strong cryptographic input, a properly designed KDF produces outputs suitable as keys for one or more purposes within its security guarantees.

A KDF is **deterministic** for identical input, salt, and info: identical parameters yield identical keys. This property allows two protocol peers to compute the same session key and lets systems re-derive keys when needed. As a consequence, **input, salt/info, and version must be managed consistently**; altering a single byte yields a different key, breaking decryption of old ciphertexts.

### 3.1. You Cannot "Increase Entropy" Merely by Hashing Repeatedly

Suppose a root secret has only 20 bits of actual entropy. Hashing it with SHA-256 to obtain a 32-byte output does not create a 256-bit secret: an attacker can still brute-force the small weak input space. A KDF can **extract and distribute existing randomness** cleanly; it cannot turn a guessable password into a secret matching a random key.

When the secret source is a password, use a **password-based KDF** that slows guessing with compute/memory costs alongside account protections. When the source is already **strong random key material**, HKDF is usually preferable to an expensive password KDF.

### 3.2. Domain Separation: One Secret Source, Distinct Purposes

Using one AES key for both data encryption and MACs, or sharing one traffic key across both network directions, can break security via cross-protocol interactions. **Domain separation** creates distinct input domains so child keys for purpose A never collide with those for B (barring negligible probability under KDF guarantees).

~~~text
HKDF-Expand(PRK, info="myapp/v1|invoice|encrypt", 32) --> key A
HKDF-Expand(PRK, info="myapp/v1|invoice|mac",     32) --> key B
HKDF-Expand(PRK, info="myapp/v1|audit|mac",       32) --> key C
~~~

Labels should state **protocol/app, purpose, role, version, and context** where applicable. Never concatenate strings ambiguously. For instance, `"ab|c"` and `"a|bc"` must never collapse into identical byte sequences; use **length-prefixing**, TLV, or a canonicalized byte encoding.

Purpose separation does not replace access control. If an attacker steals the **root secret**, they can generally derive every child key for which they know salt and info; those parameters are usually non-secret.

## 4. Major KDF Families and When to Use Them

| Family / Mechanism | Typical Input Source | Characteristics and Use Cases |
| --- | --- | --- |
| **HKDF (RFC 5869)** | High-entropy cryptographic material: (EC)DH shared secrets, random root keys | Extract then Expand; supports domain separation via info; widely used in protocols and child-key derivation |
| **PBKDF2 (RFC 8018)** | User-entered passwords or passphrases | PRF with iteration count and salt; broad compatibility when mandated by policy |
| **Argon2id (RFC 9106)** | Passwords, low-entropy secrets | Memory-hard KDF with time/memory/parallelism parameters; often preferred for new password handling where supported |
| **scrypt (RFC 7914)** | Passwords | Tunable memory and CPU costs; useful where appropriately supported |
| **NIST SP 800-108 KDFs** | Secret key for derivation purposes | PRF-based KDF modes such as HMAC or CMAC, with label and context |
| **Protocol-integrated KDF** | Key schedule of TLS or another protocol | Must follow **full specification**, including labels, transcript, secrets, and directions |

Choosing a KDF must reflect **threat model, input entropy, purpose, standards, and trusted libraries**. Never invent a "KDF" by concatenating a password with a timestamp and calling SHA-256 once.

Likewise, never reuse **the exact same input and context** across multiple protocols without domain separation. Even when both use HMAC-SHA256 underneath, TLS key-schedule rules or a specific KMS API differ from an application's custom HKDF invocation.

## 5. HKDF: Extract Then Expand

HKDF is specified in **RFC 5869** and has two steps:

1. **Extract:** derives a pseudorandom key (**PRK**) from IKM and salt.
2. **Expand:** expands the PRK into output keying material (**OKM**) using info and target length.

With HKDF-SHA256:

~~~text
PRK = HMAC-SHA256(salt, IKM)                # Extract

T(0) = empty
T(1) = HMAC-SHA256(PRK, T(0) || info || 0x01)
T(2) = HMAC-SHA256(PRK, T(1) || info || 0x02)
...
OKM  = first L bytes of T(1) || T(2) || ...
~~~

Here **||** denotes byte concatenation, and block counters are single bytes starting at **1**. With SHA-256, PRK is 32 bytes and RFC 5869 limits OKM to at most **255 × 32 = 8160 bytes**. An AES-256 key needs **32 bytes**, requiring just one output block.

### 5.1. Role of Salt

HKDF permits omitting salt, in which case the RFC defaults to an all-zero byte string of length HashLen. Nonetheless, **supplying an appropriate salt is recommended when permitted by the protocol**, because an IKM-independent salt strengthens security properties of Extract. Salt can usually be stored publicly alongside metadata.

Unlike password-based KDF salts, HKDF salt must never compensate for a guessable secret input. Prefer high-entropy IKM generated or agreed upon properly.

**Do not confuse salt with an AES-GCM nonce.** Salt participates in key creation; a nonce participates in a single encryption call. Both have different rules and reuse hazards. Even when each record gets its own derived key, respect the encryption cipher's nonce/IV constraints.

### 5.2. Role of Info and Output Length

**Info** holds context that the deriving party binds into the output key. It can include:

- protocol/application version;
- purpose such as **encrypt**, **authentication**, or **KEK**;
- direction **client-to-server** or **server-to-client**;
- authenticated tenant or object identifier;
- key version or policy ID.

Info is normally **non-secret**, so never put passwords, private keys, or sensitive data into labels/metadata. If context originates from untrusted inputs, verify business authorization first.

**Never derive 32+ bytes and slice arbitrarily into multiple keys for unrelated purposes** without a standardized splitting specification. If a long output is partitioned into subkeys, segment boundaries and lengths must be explicitly defined; a cleaner pattern is **using distinct info values** per key.

## 6. Derived Keys from Passwords vs. HKDF for Strong Key Material

A password or passphrase typically has low entropy and faces offline brute-force guessing if an attacker captures salts, ciphertexts, or verifiers. Hence for passwords, use a **KDF engineered to make guessing expensive**, such as **Argon2id**, **scrypt**, or **PBKDF2** depending on compatibility/policy requirements.

~~~text
password + random salt + cost parameters
          |
          v
Password-based KDF
          |
          +--> Derived key (e.g., for an appropriate encryption scheme)
~~~

### 6.1. Salts and Parameters Can Be Stored Publicly

Salts must conform to the KDF standard, using unique values to prevent two users with identical passwords from getting identical outputs without re-guessing. Persist **algorithm name, version, salt, CPU/memory cost, and output length** to re-derive or verify later.

Tune costs to fit resource budgets and brute-force resistance; benchmark on real infrastructure and update as security policies evolve. With memory-hard algorithms like Argon2id/scrypt, guard against **DoS** if many concurrent requests are allowed.

### 6.2. Password-Based Encryption vs. Login Password Storage Are Two Distinct Problems

| Problem | What the System Needs | Notes |
| --- | --- | --- |
| **Encrypting files with a passphrase** | Derive symmetric key to encrypt and re-derive when user enters passphrase | Use tuned password-based KDF, salt, AEAD; plan for lost passphrases |
| **Verifying login passwords** | Check password **without recovering** original password | Use dedicated one-way password hashing, usually Argon2id or approved equivalent; store parameterized verifier/hash |
| **Deriving session keys from ECDH** | Generate protocol keys from cryptographic shared secret | HKDF per protocol key schedule, not PBKDF2 by default |
| **Deriving child keys from a 256-bit root secret** | Separate keys by app, purpose, and version | HKDF or standard KDF; guard root secret as a high-tier key |

**PBKDF2, Argon2id, scrypt, and HKDF are not interchangeable.** A fast KDF like HKDF provides no resistance against dictionary attacks on weak passwords. Conversely, an expensive password KDF does not replace peer authentication in a key agreement protocol.

In multi-tenant data architectures requiring long-term encryption, **random DEKs wrapped with KMS-managed KEKs** are generally far preferable to basing system-wide decryption on a hard-to-control password.

## 7. Derived Keys in Asymmetric Cryptography and Digital Signatures

### 7.1. (EC)DH Key Agreement

In ECDH/X25519 key agreement, two sides use their own private key and the peer's valid public key to compute a **shared secret**. Typically, the shared secret feeds a **protocol KDF**; the resulting traffic keys perform authenticated encryption.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Ephemeral client public key
    S->>C: Ephemeral server public key + authentication proof
    Note over C,S: Authenticate peer and bind transcript per protocol
    C->>C: Shared secret from client private + server public
    S->>S: Shared secret from server private + client public
    C->>C: KDF(shared secret, transcript, labels) -> traffic keys
    S->>S: KDF(shared secret, transcript, labels) -> traffic keys
    Note over C,S: Use AEAD with traffic keys and valid nonces
~~~

Without **peer/public-key authentication**, a man-in-the-middle establishes two separate shared secrets with the two parties. A strong KDF **cannot stop man-in-the-middle attacks on its own**. Furthermore, the protocol's key schedule must handle anomalous/invalid inputs per specification; never roll your own X25519, TLS, or handshake instead of vetted libraries.

### 7.2. Signing Keys Should Not Swap Roles

Public/private keys meant for digital signatures (e.g., Ed25519) must not automatically be treated as inputs for ECDH or wrapping. Every key must bind to its **algorithm, key usage, key version**, and trusted identity.

If a system uses a KDF to generate **seeds for multiple signing keys**, that mechanism requires dedicated cryptographic design and standards. Never take a 32-byte derived AES key and assume it is a valid private key for arbitrary algorithms. Different key types carry distinct structures, validity rules, and security requirements.

## 8. Derived Key Lifecycle Management

The secret source may sit at a higher tier while derived keys serve per session, service, or object. Management of **root/IKM and derived keys** must remain coordinated.

| Stage | Required Practice | If Done Wrong |
| --- | --- | --- |
| **Creation / initialization** | Match KDF to input entropy, algorithm, salt, info, and length; generate root/IKM safely | Weak passwords still yield guessable keys; two roles accidentally share a key |
| **Permission provisioning** | Authenticate principal/workload before granting derivation or key usage rights | Abused to derive keys for other tenants or unintended purposes |
| **Storage** | Protect IKM/root; decide whether to persist derived keys or re-derive; store needed public metadata | Lost salt/info/version breaks decryption; keys logged in plaintext |
| **Usage** | Enforce key usage, domain, cryptoperiod; follow cipher nonce/IV and AAD rules | Cross-protocol key reuse, nonce reuse, cross-tenant decryption |
| **Rotation** | Migrate root/IKM or key schedule/version deliberately; preserve read paths for old data | Historical data can no longer reconstruct keys |
| **Revocation** | Disable derivation and source-secret permissions; evaluate cached/issued derived keys | Compromised party retains old child keys or still uses root |
| **Destruction and recovery** | Inventory data/dependencies/backups; erase root or child keys on schedule; test restores | Destroying root wipes out unbacked/unwrapped child keys; keeping too long widens exposure |

### 8.1. Do Derived Keys Need to Be Stored?

Two patterns are common:

- **Re-derive on demand:** guard IKM/root safely and store **salt, info, algorithm, version**. Pros: avoids storing every child key in plaintext. Cons: root compromise has wide blast radius, and losing root prevents recreating any child key.
- **Store derived keys as wrapped keys:** derive once inside a trusted boundary, then wrap with a KEK so access is decoupled from the original secret. This requires managing key wrapping and copies of derived keys.

Never assume the first approach is always safer. For example, pushing a **shared tenant-wide root secret** into Java application containers just to re-derive DEKs creates a massive single point of failure. KMS/HSM, permission isolation, and envelope encryption typically offer tighter control.

### 8.2. Rotation When Root or KDF Version Changes

Suppose record A is encrypted using:

~~~text
DEK-A = HKDF(root-v1, salt-A, info=("invoice", "tenant-42", "v1"), 32)
~~~

After rotation, new records use **root-v2**. Record A **does not automatically migrate** to root-v2. Reading A still requires inputs for root-v1, or **decrypting and re-encrypting** data under a new key. If the record stored only ciphertext without salt, info, or version, recoverability is broken.

Distinct operations:

| Operation | Result | Limitation |
| --- | --- | --- |
| **Change root/IKM** | Newly derived keys differ when derived under the new root | Ciphertexts using old derived keys still need legacy decryption path |
| **Change salt/info/KDF version** | Different key derived even with unchanged root | Must retain legacy metadata to decrypt historical data |
| **Rewrap stored derived key/DEK** | Replaces KEK wrapper, keeps identical key value | Does not remove risk if the derived key itself leaked |
| **Re-encrypt data with new DEK** | Replaces content-protecting key and ciphertext | Requires safe rollout, integrity verification, and rollback/restore plan |
| **Destroy root** | Unable to re-derive child keys not preserved independently | Can cause mass data loss |

**Note on root compromise:** if an attacker copied root-v1 along with public salt/info, they can locally re-derive v1 child keys. Routing new requests to root-v2 **does not invalidate** old copies; assess impact and usually re-encrypt affected sensitive data.

### 8.3. Do Not Assume Derived Keys Inherently Have Forward Secrecy

If every session key is derived from **one long-term root** and public parameters, later compromise of that root enables recomputing past session keys and decrypting recorded traffic. **Forward secrecy** depends on protocol design, ephemeral secret inputs, prompt secret erasure, and other security assumptions—it does not appear merely from using HKDF.

## 9. Java 17+ Example: Deriving Two Purpose-Separated Keys with HKDF-SHA256

The example below illustrates **RFC 5869** HKDF directly using standard Java **JCA/JCE** APIs. It generates a random 32-byte IKM and 32-byte salt, then derives an **AES-256 key** for invoice encryption and an **HMAC key** for event authentication under two distinct labels.

**Limitations:** this code illustrates the algorithm and domain separation, not a KMS/HSM deployment. In production, use a trusted HKDF library or KMS derivation API where supported; avoid pulling high-sensitivity root secrets out of KMS/HSM into the JVM solely to call this code.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DerivedKeyHkdfDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String HMAC = "HmacSHA256";
    private static final int HASH_LEN = 32; // SHA-256 output = 32 bytes

    public static void main(String[] args) throws Exception {
        // Demo only: generating random IKM locally.
        // Production may require KMS/HSM management of root/IKM.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        RANDOM.nextBytes(ikm);
        RANDOM.nextBytes(salt);

        byte[] prk = null;
        byte[] aesKey = null;
        byte[] authKey = null;
        try {
            // Step 1: Extract.
            prk = extract(salt, ikm);

            // Step 2: Expand with info carrying distinct purpose labels.
            byte[] encryptInfo =
                encodeInfo("billing-v1", "invoice-aes-256-gcm", "tenant-42");
            byte[] authInfo =
                encodeInfo("billing-v1", "event-hmac-sha256", "tenant-42");

            aesKey = expand(prk, encryptInfo, 32);
            authKey = expand(prk, authInfo, 32);

            System.out.println("AES key length: " + aesKey.length);
            System.out.println("Auth key length: " + authKey.length);
            System.out.println("Different derived keys: "
                + !Arrays.equals(aesKey, authKey));

            // Never print key bytes. In real systems, use aesKey with
            // approved algorithm/policy and valid AES-GCM nonces.
        } finally {
            Arrays.fill(ikm, (byte) 0);
            if (prk != null) Arrays.fill(prk, (byte) 0);
            if (aesKey != null) Arrays.fill(aesKey, (byte) 0);
            if (authKey != null) Arrays.fill(authKey, (byte) 0);
        }

        // Salt is public metadata: if re-derivation is needed,
        // persist salt alongside KDF version and info.
    }

    // RFC 5869 HKDF-Extract(salt, IKM).
    // Here salt is always 32 random bytes.
    private static byte[] extract(byte[] salt, byte[] ikm)
            throws Exception {
        Mac mac = Mac.getInstance(HMAC);
        mac.init(new SecretKeySpec(salt, HMAC));
        return mac.doFinal(ikm);
    }

    // RFC 5869 HKDF-Expand(PRK, info, L).
    private static byte[] expand(byte[] prk, byte[] info, int length)
            throws Exception {
        if (length < 0 || length > 255 * HASH_LEN) {
            throw new IllegalArgumentException("Invalid HKDF length");
        }

        Mac mac = Mac.getInstance(HMAC);
        mac.init(new SecretKeySpec(prk, HMAC));

        byte[] output = new byte[length];
        byte[] previous = new byte[0]; // T(0) is empty string.
        int written = 0;
        int counter = 1;

        try {
            while (written < length) {
                mac.reset();
                mac.update(previous);
                mac.update(info);
                mac.update((byte) counter);
                byte[] next = mac.doFinal();

                Arrays.fill(previous, (byte) 0);
                previous = next;

                int n = Math.min(next.length, length - written);
                System.arraycopy(next, 0, output, written, n);
                written += n;
                counter++;
            }
            return output;
        } finally {
            Arrays.fill(previous, (byte) 0);
        }
    }

    // Length-prefix each component to prevent ambiguous labels/contexts.
    private static byte[] encodeInfo(
            String appVersion, String purpose, String tenant) {
        byte[] a = appVersion.getBytes(StandardCharsets.UTF_8);
        byte[] b = purpose.getBytes(StandardCharsets.UTF_8);
        byte[] c = tenant.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(12 + a.length + b.length + c.length)
            .putInt(a.length).put(a)
            .putInt(b.length).put(b)
            .putInt(c.length).put(c)
            .array();
    }
}
~~~

### 9.1. Why This Code Works

1. **IKM is 32 random bytes**, fitting an HKDF example over strong cryptographic material. Never swap IKM for a weak password string.
2. **Extract** uses HMAC-SHA256 with salt as the HMAC key to produce PRK.
3. **Expand** iteratively computes T(1), T(2), ... with info and a one-byte counter; outputs the exact requested byte count within the 255-block limit.
4. Two distinct **info** values yield two independent keys for two purposes. Exact cipher modes and key usage still require enforcement at the application layer.
5. **Length-prefixing** keeps labels unambiguous when encoding multiple values.
6. Key-bearing arrays are zeroed out where possible to shorten lifetime. Inside the JVM, objects like **SecretKeySpec**, `Mac` providers, and internal buffers can retain copies; array zeroing **cannot guarantee scrubbing all copies**.

**Operational warning:** each execution of this demo generates fresh IKM and salt, so it cannot reproduce previous keys. In systems needing long-term decryption, never regenerate a new IKM on every restart without a key/data migration plan. Also, hardcoding **tenant-42** as context here is not authorization; real tenant IDs must originate from authenticated identities.

### 9.2. If Using Derived Keys for AES-GCM Encryption

Once a 256-bit AES key is derived, the application can invoke Java's `Cipher` API with `AES/GCM/NoPadding`, GCM-compliant nonces, authentication tags, and matching AAD. **Every encryption under the same AES key must use a non-repeating nonce**; typically a 96-bit nonce is governed by a uniqueness strategy. Store nonce and tag with ciphertext, verifying the tag before accepting plaintext.

Never place source secrets or derived keys in logs, URLs, metric labels, or plaintext databases. Never reuse one derived key across multiple algorithms merely because it happens to be 32 bytes.

## 10. Combining Derived Keys with KMS, HSM, and Envelope Encryption

In enterprise infrastructure, root secrets and high-tier keys demand tighter controls than child keys. A secure design can rely on:

- **HSM:** manages root/private key material and performs cryptographic operations inside a hardware boundary where appropriate derivation APIs are supported.
- **KMS:** enforces identity, per-key-ID permissions, key policies, versioning, rotation, auditing, and may offer derivation APIs or **GenerateDataKey/Wrap/Unwrap** depending on the service.
- **Envelope encryption:** uses random DEKs to encrypt data, with DEKs wrapped under KMS KEKs. This is the mainstream way to avoid exporting root keys to applications.
- **IAM and business layer:** ensures workloads only create/use keys matching the right tenant, data, and purpose. A KMS cannot infer end-user invoice read permissions unless the application enforces them.
- **Auditing:** tracks root creation/administration, key derivation, unwrapping, policy changes, rotation, and revocation, while avoiding storing key material or secret context.

For example, a multi-tenant design wants to derive **tenant-specific KEKs** from a root secret. Before choosing this path, answer: does your KMS/HSM platform support deriving KEKs **without exporting the root**? How is tenant ID bound to an authenticated identity? When the root leaks or rotates, how will all tenants' KEKs and wrapped DEKs migrate? Is there a plan to partition roots by environment/domain to cap blast radius?

Without a trustworthy derivation mechanism, **creating independent KEKs in KMS** and wrapping DEKs is often far easier to authorize, rotate, and revoke than distributing a shared root across applications.

### 10.1. Record Metadata When Using Derived Keys

Suppose an application intentionally encrypts a record using a derived key computed from a KMS/HSM-managed root. It needs enough **non-secret** metadata to re-derive the exact key or migrate data:

~~~json
{
  "ciphertext": "<base64 ciphertext and authentication tag>",
  "nonce": "<base64 nonce for AES-GCM>",
  "rootKeyRef": "billing-root-v3",
  "kdf": "HKDF-SHA256",
  "kdfVersion": 1,
  "salt": "<base64 salt>",
  "infoFormat": "length-prefixed-utf8-v1",
  "purpose": "invoice-aes-256-gcm",
  "tenantId": "tenant-42",
  "invoiceId": "inv-0088",
  "cipher": "AES-256-GCM"
}
~~~

This illustrative record holds no real ciphertext. **Plaintext root secrets and derived keys must never be stored in it.** Metadata such as tenant, invoice, and key reference must be authenticated/protected against tampering by design (e.g., binding context in AEAD AAD and access policies). Never treat all metadata fields as inherently trustworthy when clients can edit them.

If the actual design uses **wrapped DEKs**, the record should store **wrapped DEK and KEK ID/version**, eliminating the need to store salt/info from a custom HKDF scheme.

## 11. Common Mistakes and Incident Scenarios

| Mistake | Why Dangerous? | Remediation |
| --- | --- | --- |
| **Using SHA-256(password) as an AES key** | Weak passwords stay vulnerable to offline dictionary attacks | Use a benchmarked password-based KDF with salt and cost; prefer random/KMS keys where feasible |
| **Feeding weak passwords straight to HKDF** | HKDF is fast and not built to resist password guessing | Use Argon2id/scrypt/PBKDF2 per policy and requirements |
| **Using identical info across all purposes** | Risks key overlap across distinct usage domains | Use versioned, explicit domain-separation labels |
| **Taking info tenant ID directly from client input** | Attackers can request unauthorized derivation domains | Authenticate identity, enforce tenant and source-key authorization |
| **Forgetting to store salt/context/version** | Cannot re-derive keys to decrypt legacy ciphertexts | Design metadata and migrations before release |
| **Distributing long-term roots into every container** | Compromising one process leaks all child keys | Use KMS/HSM, partition secret sources, restrict root export |
| **Assuming rotating root makes old data safe** | Attackers holding old root + ciphertext can still derive old keys | Assess scope, issue new DEKs, and re-encrypt where needed |
| **Believing derived keys give forward secrecy automatically** | Compromising a long-term root can recover past session keys | Use protocols with ephemeral secrets and secure disposal |
| **Using derived keys with the wrong algorithm** | Having 32 bytes does not qualify a key for every key type | Bind algorithm, key usage, and validate parameters |
| **Reusing AES-GCM nonces with the same derived key** | Severe loss of confidentiality and integrity | Guarantee unique nonces, cap encryptions per key |

### Scenario A: Compromise of One Tenant's Child Key

Suppose a system derives separate AES keys for tenants A and B via HKDF from one root with explicit tenant-labeled info. If an attacker compromises only **A's derived key**, sound KDF properties and domain separation can make recovering the root or computing B's key infeasible in practice. Nevertheless, **tenant A's data under that compromised key** remains exposed. Revoke access to the compromised key, inspect copied ciphertexts, and re-encrypt as needed.

### Scenario B: Compromise of Shared Root Secret

If an attacker obtains the root secret along with publicly stored salt/info, they can recompute **many derived keys**. This is a high-blast-radius incident: lock down source permissions, investigate history, issue a new root, triage every dependent dataset/child key, and plan re-encryption or replacement protections. Merely changing info label strings does not fix previously exposed keys.

### Scenario C: Changing KDF While Forgetting Versioning

A record was encrypted with an HKDF-SHA256 derived key; later the app switches to a new KDF and applies it by default to all records. The result is wrong keys and AES-GCM authentication failures. The solution is per-record **versioning**, retaining legacy decryption logic during controlled transitions, and testing backup restores before removing old paths.

## 12. Derived Key Design Checklist

1. **Source:** How much actual entropy does the secret input carry—is it a password, random key material, or a protocol shared secret?
2. **KDF choice:** Is HKDF used for strong cryptographic key material and a password-based KDF for passwords?
3. **Purpose:** Does each derived key have an explicit role and algorithm (DEK, KEK, MAC, session key, etc.)?
4. **Separation:** Does `info` carry unambiguous, properly encoded app/version/purpose/direction/tenant labels where needed?
5. **Metadata:** Are salt, info format, KDF algorithm, cost, output length, and key version persisted safely for recovery?
6. **Permissions:** Who can use the root or request derivations; can that principal derive keys for other tenants/purposes?
7. **Protection:** Are roots, plaintext derived keys, and sensitive data kept out of source code, logs, and co-privileged backups?
8. **Usage:** Are nonces/IVs, AAD, auth tags, and child-key usage limits enforced?
9. **Rotation:** How will legacy data and backups decrypt when rotating the root, salt/info format, or KDF version?
10. **Incidents:** If a root or derived key leaks, can affected ciphertexts, data, and workloads be inventoried for re-encryption/revocation?
11. **Availability:** Would losing the root or metadata prevent recovery; have restore procedures been tested?
12. **Auditing:** Are derivation permission changes, KDF changes, root updates, disabling, and destruction logged without leaking secrets?

### Self-Check Questions

**Question 1.** Must a derived key always be a DEK?

**Answer:** No. "Derived" describes how the key was created; a derived key can act as a DEK, KEK, MAC key, or session key depending on design.

**Question 2.** Should a weak password be passed to HKDF(password, salt, info) to obtain an AES-256 key with 256-bit security?

**Answer:** No. HKDF adds no entropy to a password and is not built to slow guessing attacks. Use a suitable password-based KDF or prefer securely managed random DEKs.

**Question 3.** Two parties use identical IKM and salt yet different info values in HKDF. Will the output keys match?

**Answer:** Normally they differ due to HKDF's domain-separation property, with negligible collision probability within security bounds and proper usage. Both sides must agree explicitly on `info`.

**Question 4.** When a root secret leaks, is switching to a new root for new data and leaving old ciphertexts untouched sufficient?

**Answer:** Insufficient if old data's confidentiality must be protected. Anyone holding the old root and public parameters can re-derive prior child keys. Evaluate affected data and typically re-encrypt under uncompromised keys.

**Question 5.** Do derived keys automatically guarantee forward secrecy?

**Answer:** No. Forward secrecy must be designed into the protocol and ephemeral secret handling. Deriving session keys from a long-term root and retaining that root can expose past sessions later.

**Question 6.** Why must key rotation designs preserve KDF version, salt, and info for historical data?

**Answer:** Because KDFs are deterministic over their inputs. Missing or altering a single parameter produces a different key, causing authentication/decryption of old ciphertexts to fail.

## Conclusion

**A derived key is a key computed from secret input material via a KDF with explicit parameters and context.** Used properly, KDFs enable key purpose separation, session key derivation, and hierarchical management; they cannot cure weak secret inputs, missing peer authentication, overly broad permissions, or broken nonce designs.

Using derived keys safely in Java systems and enterprise infrastructure requires protecting roots/IKM, selecting HKDF vs. password-based KDFs accurately, enforcing domain separation, managing metadata/versioning, planning rotation and recovery, and integrating **KMS/HSM, envelope encryption, IAM, and auditing**. Algorithmic strength pays off only when the full key lifecycle and usage permissions are strictly governed.
