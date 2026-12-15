# Random IV — Random Initialization Vectors in Cryptography

## 1. What Is a Random IV?

An **Initialization Vector (IV)** is an additional input value to a **cryptographic algorithm and mode of operation**. An IV keeps separate encryption operations distinct even when using the exact same secret key. A **Random IV** is an IV generated using a random source meeting cryptographic requirements—typically a **Cryptographically Secure Pseudorandom Number Generator (CSPRNG)**.

For example, a Java system encrypts two records with identical contents using **AES-GCM** and the same **Data Encryption Key (DEK)**. By using two distinct valid IVs/nonces, the system produces two different ciphertexts and avoids reusing the same encryption state.

However, **"a random IV" does not mean "a guaranteed unique IV."** Two independent random generations still carry a non-zero probability of collision. Depending on the mode, the requirement may be **unpredictability**, **uniqueness under the same key**, or both. Therefore, a single IV rule cannot be applied blindly to every algorithm.

In the **Secure randomness** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, choosing, generating, and managing IVs is inseparable from protecting keys across their lifecycle: **generation, provisioning, storage, usage, rotation, revocation, and destruction**. A 256-bit AES key can still be used insecurely if the IV/nonce is generated improperly, regardless of whether the key resides in a **KMS/HSM** or is protected via **envelope encryption**.

> **Key point:** An IV is usually not a secret. What must be ensured is **the correct size, compliance with the mode's randomness/uniqueness rules, and avoiding dangerous encryption-state repetition under the same key**.

## 2. Distinguishing IV, Nonce, Key, Salt, and Authentication Tag

These terms frequently appear together yet serve different roles.

| Component | Role | Needs secrecy? | Typical requirements |
| --- | --- | --- | --- |
| **Encryption key / DEK** | Secret governing encryption and decryption | **Yes** | Generated with sufficient entropy, protected via KMS/HSM or equivalent |
| **IV** | Initializes the state of an encryption mode | Usually **no** | Mode-dependent: unpredictable random or unique |
| **Nonce** | Number used once within a key/protocol scope | Usually **no** | Never reused when the algorithm requires uniqueness |
| **Salt** | Value differentiating KDF/password-hashing inputs | **No** in ordinary cases | Randomly generated or per KDF spec; distinct from IV |
| **Authentication tag** | Verifies ciphertext and AAD in AEAD | **No** | Must be verified before accepting plaintext |
| **AAD** | Context authenticated but not encrypted by AEAD | **Not hidden** | Binds ciphertext to the exact tenant, record, or purpose |

**IV and nonce may be used almost interchangeably in documentation for some modes**, yet not all IVs share the same rules. Always check the definition of the specific mode and API.

In **AES-GCM**:

- **AES-256** specifies a key length of **256 bits = 32 bytes**.
- **96-bit IV/nonce = 12 bytes** is the commonly used size with efficient processing in GCM.
- **128-bit tag = 16 bytes** is a common authentication tag choice.
- **AES block size** is always **128 bits = 16 bytes**, independent of AES-128 vs. AES-256.

The three numbers **256 / 96 / 128 bits** in an AES-256-GCM configuration are not interchangeable. Increasing key size does not fix nonce repetition.

### 2.1. Is an IV a Secret?

For AES-CBC, AES-GCM, and many common mechanisms, **an IV does not need to be kept secret**. It can sit next to the ciphertext in a database or transmitted message. However, the IV must be **properly bound to the ciphertext, key ID, and context** by design.

If an application stores an IV in a config file and reuses it across all records, "keeping the IV hidden" does not make that usage secure. Conversely, storing a properly generated IV publicly is usually completely appropriate.

### 2.2. Randomness Differs from Uniqueness

**Randomness** refers to drawing values from an unpredictable distribution. **Uniqueness** refers to two uses never receiving the same value within the required separation scope.

- Generating 12 bytes with **`SecureRandom`** yields cryptographically random IVs, yet **does not guarantee absolute non-collision**.
- Using a properly allocated counter can yield **unique** nonces that are **predictable**.
- A mode like **CBC** requires an **unpredictable** IV when encrypting in relevant threat models; never replace a random IV with a simple counter merely because counters do not collide.
- A mode like **GCM** requires **non-repeating IVs under the same key**; IVs can be created via random mechanisms or unique deterministic mechanisms, each with different conditions.

**Do not conflate** "random IV" with "unique IV" in design documents.

## 3. IV Rules Depend on the Cipher Mode

| Mode / Algorithm | Common size | Critical IV/nonce rule | Notes |
| --- | --- | --- | --- |
| **AES-CBC** | IV equals AES block size: **16 bytes** | IV must be **unpredictable** at encryption; typically freshly random per ciphertext | CBC is not self-authenticating; needs proper MAC or migration to AEAD |
| **AES-CTR** | Total counter block equals AES block size: **16 bytes** | **Never repeat counter blocks under the same key**, even across messages | Avoid counter overflow, repeated prefixes, or overlapping counter ranges |
| **AES-GCM** | Typically **12 bytes** | **Never reuse IV/nonce under the same key**; if random, manage collision probability and invocation limits | AEAD; always verify tag and AAD |
| **ChaCha20-Poly1305** | Typically **12-byte** nonce for IETF variant | **Unique nonce under the same key** | Not an AES mode; still requires nonce management |
| **AES-ECB** | No IV | **Should not be used for application data encryption** | Reveals repeating block patterns; cannot be "patched" by adding a custom IV |
| **AES-XTS** | Tweak per storage data unit | Tweak rules differ from GCM's random nonce model | Intended for storage device encryption, not a replacement for AEAD on messages |

**Conclusion:** Never hard-default a system to "IV is always 12 random bytes" if protocols also involve CBC, CTR, or other mechanisms. Sizes and rules must be chosen from **the specific mode and specification used**, not merely key length.

### 3.1. AES-CBC: The IV Must Be Unpredictable

In CBC, the first plaintext block is combined with the IV before encryption. If an adversary can predict or influence the IV in certain attack models, confidentiality can be compromised.

Common practice is to generate a **fresh 16-byte random IV for each encryption**. Never use an all-zero IV, timestamp, or simple counter in place of a random IV when the design requires unpredictability.

CBC **does not automatically detect ciphertext modification**. Without authentication, modifying the IV can predictably alter the first decrypted plaintext block. Thus, if CBC must remain in legacy systems, pair it with a proper authentication mechanism protecting **the IV alongside ciphertext and essential metadata**, while handling decryption errors without padding-oracle leaks. For new designs, prefer **AEAD** wherever possible.

### 3.2. AES-CTR: Never Repeat Keystreams

CTR generates a keystream from the **secret key and counter blocks**. If two messages reuse the same counter block under the same key, they reuse part of the keystream and can expose relationships between plaintexts.

Hence, the question is not only "Is the IV random?" but **whether the entire sequence of counter blocks is unique across all messages and all blocks under the same key**. You must manage counter spaces, size limits, restarts, partitioning across processes, and overflow.

CTR also does not provide integrity on its own. Altering ciphertext produces altered plaintext upon decryption. Never use unauthenticated CTR in place of AEAD when authenticity is needed.

### 3.3. AES-GCM: Uniqueness Is Survival-Critical

GCM is **Authenticated Encryption with Associated Data (AEAD)**: it encrypts plaintext and computes an authentication tag covering ciphertext and AAD. In GCM, **reusing the same IV under the same key** is a severe cryptographic failure that can destroy confidentiality and authenticity.

**Two different IVs may be used with the same DEK within GCM's policies and limits**; **an identical IV used with two genuinely independent DEKs is not a collision within the same key scope**. However, key ID assignment must ensure two services do not silently share the same underlying key material while thinking they have two independent keys.

A 96-bit IV is widely supported in AES-GCM. Some providers accept other IV lengths per specification, yet **do not pick a different size** to dodge uniqueness management or assume longer IVs are always safer.

### 3.4. Do Not Confuse a Valid Tag with Replay Protection

An attacker can replay **the exact ciphertext, IV, tag, and AAD** from an older message. AEAD will verify successfully because the message was not altered. That is a **replay**, not a tag computation flaw.

If the application must prevent replayed transactions, bind **request IDs, sequence numbers, versions, timestamps, or business state** into authenticated data and validate them at the protocol/application layer. An encryption IV **does not automatically act as a replay protection mechanism**.

## 4. Where Should Random IVs Come From?

The IV generation source must meet the mode's requirements. For cryptographic random IVs, use the platform's **CSPRNG**, such as **`java.security.SecureRandom`** in Java, or random generation mechanisms provided by KMS/HSM when appropriate.

### 4.1. Recommended and Prohibited Choices

| Generation method | Assessment | Reason |
| --- | --- | --- |
| **`SecureRandom.nextBytes(byte[])`** | Suitable for examples and many Java systems | Uses a pseudorandom generator designed for cryptography |
| **KMS/HSM-generated IV or nonce** | Can be suitable if supported by API and clearly documented | Integrates with vendor protection boundary and policies |
| **Unique counter with durable partitioning** | Suitable for modes permitting unique deterministic nonces | Must guarantee zero collisions under the key across restarts, clones, and failovers |
| **`java.util.Random` / `Math.random()`** | **Never use for cryptographic random IVs** | Not designed as a cryptographic random source |
| **`System.currentTimeMillis()`** | **Unsuitable** | Predictable; can collide across concurrent requests/instances |
| **Constants, all-zero IV, fixed config IV** | **Never reuse under the same key** in modes requiring fresh IVs | Breaks required uniqueness/unpredictability |
| **Arbitrary UUID truncated/padded to IV** | **Avoid choosing merely for convenience** | UUID formats contain fixed bits and semantics misaligned with mode requirements |

**`SecureRandom` is not `Math.random`.** In Java, these classes differ not just in API but in security goals. Never use a predictable RNG merely because the data is subsequently encrypted with AES.

### 4.2. Do Not Manually Seed with Time or Predictable Values

An anti-pattern is initializing a cryptographic generator with a **timestamp, user ID, or request ID** treated as a primary source of randomness. That does not provide trustworthy entropy.

In modern Java environments, let **`SecureRandom`** use the supported provider/OS mechanisms by design. If the system has specific FIPS, HSM, or DRBG requirements, choose the provider and initialization per policy/spec rather than replacing them with a homemade random function.

### 4.3. A Random IV Does Not Solve Key Management

If a DEK is hardcoded or printed in logs, an attacker holding the DEK can still decrypt data even if every ciphertext has a proper random IV. Likewise, if every workload holds `Decrypt` permission across all tenants, strong IVs cannot compensate for broken authorization.

You must combine **CSPRNG, AEAD, key protection, least privilege, monitoring, and key lifecycle governance**.

## 5. IV Collision Probability Under Random Generation

An IV with **n uniform random bits** yields \(2^n\) possible values. When generating **q independent values** of the same length, the probability of at least one colliding pair can be estimated via the birthday bound when the probability is small:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{n+1}}
\]

For a **96-bit random IV** in AES-GCM:

| Number of IV generations under one key | Approximate collision probability (ideal model) |
| ---: | ---: |
| **1 million** | \(6.3 \times 10^{-18}\) |
| **1 billion** | \(6.3 \times 10^{-12}\) |
| **2³²** (~4.3 billion) | \(1.2 \times 10^{-10}\) |

These numbers **are not recommended usage targets**. They only illustrate that probability is non-zero and grows roughly with the square of generation count. The table assumes **IVs are genuinely random, independent, and uniformly distributed**; a faulty RNG, bad snapshot, duplicate counter, or flawed partitioning can create much higher risk.

**GCM standards and profiles impose specific limits on encryption count per key, data size, and IV construction.** In particular, with RNG-based IV construction, adhere to the invocation budget of the applicable standard; never treat the birthday formula as a license for unlimited encryption. When a system generates huge record volumes under one DEK, **set a safe usage threshold below the limit** and rotate to a fresh DEK in a controlled manner.

### 5.1. Random Does Not Guarantee Uniqueness Across Multiple Machines

Suppose 20 instances encrypt simultaneously using the **same DEK**. Collision probability must be computed across the **total encryption count of all 20 instances under that DEK**, not per individual instance.

Two machines sharing one key can generate the same nonce even while each machine's RNG works properly. Thus, the design must manage a **global encryption budget per key ID**, or use a deterministic unique nonce strategy across the entire key-usage domain.

## 6. Two IV Management Strategies for Distributed Systems

### 6.1. Strategy A — CSPRNG Random IV

Suitable for many systems where encryption counts per key are well bounded:

1. Select the algorithm/mode, e.g., **AES-256-GCM with 96-bit IV**.
2. Generate 12 fresh bytes with `SecureRandom` **for every encryption**.
3. Store the IV alongside ciphertext, tag, and key ID/version.
4. **Count, budget, or cap** total usages under the same DEK across all instances; rotate prior to the approved threshold.
5. Monitor encryption errors, KMS errors, provider configurations, and the environment's random generation health.

Pros: easy to integrate into stateless applications with no per-message counter persistence. Cons: **does not strictly guarantee uniqueness**, requiring acceptance and management of collision probability and usage limits.

### 6.2. Strategy B — Deterministic Yet Unique Nonce

Some modes, including GCM's deterministic IV construction when strictly adhering to specifications, can use nonces built from a **uniquely allocated prefix + incrementing counter**. Per-nonce randomness is then unnecessary.

~~~text
Conceptual example specifically for modes permitting deterministic nonces:

nonce = uniqueInstancePrefix || monotonicallyIncreasingCounter

uniqueInstancePrefix:
    uniquely allocated to each thread/instance sharing the DEK
monotonicallyIncreasingCounter:
    must never repeat, even after restart or failover

When switching DEK: nonce space is managed per the new DEK.
When counter nears overflow: halt or rotate prior to wrap-around.
~~~

**Operational risks:**

- Two instances receive duplicate prefixes or overlapping counter ranges.
- A process restores from an old snapshot, reverting its counter to already-used values.
- The counter resets after deployment, failover, or backup restoration.
- A process reuses a DEK while a registry believes it is a distinct key.

If choosing this approach, design **unique prefix/counter allocation, durable state persistence, or safe partitioning**, strictly matching the mode's IV rules. **Never replace CBC's random IV with a predictable counter** merely because that strategy is valid for a GCM variant.

### 6.3. Can a Fresh Key Be Used Per Record?

**Envelope encryption** can generate a **fresh DEK** per object/file or data group. That lowers usages per DEK, partitions incident blast radius, and streamlines key rotation.

However, generating fresh DEKs does not remove all IV obligations: **every encryption must still obey mode rules**. If the same DEK is used to re-encrypt a record, a compliant nonce must be generated per policy. Do not assume a DEK is always fresh if caching or pooling can reuse keys.

## 7. Java: Generating Random IVs and Encrypting with AES-GCM

The following example demonstrates a clear API for symmetric encryption:

- Generate an **AES-256 DEK** with `KeyGenerator` and `SecureRandom`.
- Generate a fresh **12-byte IV** inside every encryption call.
- Encrypt and decrypt with **AES/GCM/NoPadding** and a **128-bit tag**.
- Use **AAD** to bind data to the right record.
- Reject modified ciphertexts via authentication tag verification.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class RandomIvDemo {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();
    private static final int IV_BYTES = 12;    // 96-bit GCM nonce
    private static final int TAG_BITS = 128;   // 128-bit authentication tag

    private RandomIvDemo() {}

    static final class Envelope {
        final String keyId;
        final byte[] iv;
        final byte[] ciphertextWithTag;

        Envelope(String keyId, byte[] iv, byte[] ciphertextWithTag) {
            this.keyId = keyId;
            this.iv = iv.clone();
            this.ciphertextWithTag = ciphertextWithTag.clone();
        }
    }

    static SecretKey newAes256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, SECURE_RANDOM);
        return generator.generateKey();
    }

    static Envelope encrypt(
            SecretKey dek, String keyId, byte[] plaintext, byte[] aad
    ) throws Exception {
        byte[] iv = new byte[IV_BYTES];
        SECURE_RANDOM.nextBytes(iv); // Fresh random IV for this encryption

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad);
        byte[] ciphertextWithTag = cipher.doFinal(plaintext);

        return new Envelope(keyId, iv, ciphertextWithTag);
    }

    static byte[] decrypt(
            SecretKey dek, String expectedKeyId, Envelope envelope, byte[] aad
    ) throws Exception {
        if (!expectedKeyId.equals(envelope.keyId)) {
            throw new SecurityException("Wrong key version");
        }
        if (envelope.iv.length != IV_BYTES) {
            throw new SecurityException("Invalid IV length");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, envelope.iv));
        cipher.updateAAD(aad);

        // doFinal verifies the tag before returning plaintext to the application.
        return cipher.doFinal(envelope.ciphertextWithTag);
    }

    public static void main(String[] args) throws Exception {
        SecretKey dek = newAes256Key();
        String keyId = "dek-prod-v1"; // Example; in practice from key registry/KMS
        byte[] aad = "tenant=42|record=invoice-100|schema=v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Data to be protected"
                .getBytes(StandardCharsets.UTF_8);

        Envelope envelope = encrypt(dek, keyId, plaintext, aad);
        byte[] restored = decrypt(dek, keyId, envelope, aad);
        System.out.println("Decryption valid: "
                + Arrays.equals(plaintext, restored));

        byte[] modified = envelope.ciphertextWithTag.clone();
        modified[0] ^= 1;
        Envelope tampered = new Envelope(keyId, envelope.iv, modified);

        try {
            decrypt(dek, keyId, tampered, aad);
            throw new AssertionError("Tampering must be rejected");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampering rejected");
        }
    }
}
~~~

**Expected output:**

~~~text
Decryption valid: true
Tampering rejected
~~~

### 7.1. Explanation of Key Components

1. **`SecureRandom.nextBytes(iv)`** creates a fresh IV for the current encryption call. In the example, the IV is 12 bytes per AES-GCM configuration.
2. **`KeyGenerator.init(256, ...)`** sets the AES-256 key size, **not the IV size**.
3. **`GCMParameterSpec(128, iv)`** specifies a 128-bit tag, **not** an AES-128 key.
4. **`updateAAD(aad)`** binds the ciphertext to authenticated context. On read, AAD must match byte-for-byte; applications should construct AAD from trusted business context rather than blindly trusting arbitrary client fields.
5. **`doFinal`** on decryption checks the tag. If ciphertext/tag/AAD was modified, reject the result rather than processing unauthenticated plaintext.
6. **`Envelope`** carries key ID and IV/ciphertext; production code needs format versioning, size limits, and explicit serialization.

**Example limitations:** A single `SecureRandom` call does not guarantee zero collisions across all records. Production systems must enforce per-key usage limits and nonce policies across all instances. The example also generates keys in memory for demonstration; it omits KMS/HSM, persistence, IAM, auditing, key version management, and recovery.

### 7.2. Insecure Code Patterns

~~~java
// DO NOT USE: fixed IV repeated under the same DEK across GCM records.
byte[] iv = new byte[12];

// DO NOT USE: ordinary random source.
new java.util.Random().nextBytes(iv);

// DO NOT USE: turning timestamp into an IV assuming it is random.
// Collisions or prediction can still occur.
~~~

With CBC, an incrementing counter can produce distinct IVs yet still **fails the unpredictability requirement**. With CTR/GCM, checking only that "the IV differs from the immediately preceding record" is insufficient; non-repetition must hold across **the entire history under the same key**.

## 8. How to Store IVs Alongside Ciphertext and Metadata

The IV is typically stored right alongside the ciphertext. An explicit envelope format helps services read the proper algorithm, version, key, and context:

~~~json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyId": "dek-prod-v1",
  "ivBase64": "<12-byte-IV-encoded-as-Base64>",
  "ciphertextAndTagBase64": "<ciphertext-and-tag>",
  "wrappedDekBase64": "<DEK-protected-by-KEK>",
  "context": {
    "tenantId": "tenant-42",
    "recordId": "invoice-100"
  }
}
~~~

This is an **illustrative example, not a mandatory standard schema**. In practice:

- **The IV usually needs no separate encryption.** Base64 is merely encoding; it makes neither the IV nor the data more secret.
- **Ciphertext and tag** may be stored combined or in separate fields depending on the library; decryption must match the exact format.
- **Key ID and version** select the right DEK/KEK and support reading older data after rotation.
- **Algorithm/mode** must be validated against an approved policy; never allow metadata to be altered to a weak algorithm and accepted automatically.
- **AAD** should bind tenant ID, record ID, format version, or required purpose using clear canonical rules. Those fields are not kept confidential by AAD alone.
- **Wrapped DEK** must be protected by an appropriate wrapping mechanism; never store a plaintext DEK next to ciphertext.
- If an attacker swaps an older valid envelope in place of a newer record, **AEAD cannot inherently detect replay/rollback** unless the application validates record ID/version/trusted state.

In GCM, the IV participates directly in the algorithm's authentication calculation. Do not assume you must feed the IV into AAD a second time to achieve authenticity; what matters is **verifying the tag properly, binding exact metadata, and protecting business context**.

## 9. KMS/HSM and Envelope Encryption: Who Generates the IV?

In **envelope encryption**, a **DEK** encrypts data via AES-GCM; a **KEK** resides in KMS/HSM or an equivalent protection boundary to wrap/unwrap the DEK.

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant KMS as KMS/HSM
    participant Store as Data store
    App->>KMS: GenerateDataKey or key request per policy
    KMS-->>App: Temporary plaintext DEK + wrapped DEK
    Note over App: Generate fresh random IV via CSPRNG
    Note over App: AES-GCM with DEK, IV, and AAD
    App->>Store: Store IV, ciphertext, tag, wrapped DEK, key ID
    App->>Store: Read envelope
    Store-->>App: IV, ciphertext, tag, wrapped DEK
    App->>KMS: Unwrap DEK per permissions and context
    KMS-->>App: Plaintext DEK if allowed
    Note over App: Verify tag/AAD and decrypt
~~~

In the flow above, **the application generates the IV** because it executes AES-GCM locally. If using a **direct KMS/HSM `Encrypt` API**, the provider may select the IV/nonce and ciphertext format internally; read the API documentation rather than assuming you can supply an IV or parse an IV from output in an arbitrary layout.

**Provisioning a DEK and provisioning an IV are two separate steps.** KMS keeping a KEK safe does not mean it automatically guarantees IV uniqueness when the application encrypts with the DEK.

### 9.1. Access Control and Key Scoping

For multi-tenant systems:

- Separate DEKs/KEKs by data domain where appropriate to limit blast radius.
- Workloads may call `GenerateDataKey`/`Encrypt`/`Decrypt`/`Unwrap` only under least privilege.
- Check **record read authorization** before decrypting; never equate having KMS permission with permission to read all data.
- Track total usage counts for **each DEK**, including when multiple instances share one key.
- Log audit records by **key ID, workload, operation, timestamp, outcome, and rotation events** without logging raw DEKs or plaintext.

For **random IVs**, logs can record operational metrics such as encryption counts, policy/limit breaches, provider errors, and key identifiers. Do not log plaintext or secrets just to investigate an IV incident.

## 10. How Does Key Lifecycle Tie Into IVs?

| Stage | Key and IV controls needed | Common mistake |
| --- | --- | --- |
| **Create DEK** | Generate via CSPRNG/KMS/HSM; assign key ID, algorithm, and nonce strategy | Reusing old key material while declaring a new key ID |
| **Provision** | Deliver/assign DEK to right workload; track shared-key scope | Two independent systems sharing a DEK with uncoordinated IV management |
| **Store** | Keep wrapped key and metadata; store IV with ciphertext in explicit format | Losing the IV, truncating it, or mixing up IVs across records |
| **Use** | Generate IV per mode, non-repeating under same key when required; check tag/AAD | Hardcoding IVs, weak RNGs, reusing counters after restart |
| **Rotate** | Create fresh DEK with fresh nonce budget; retain old versions for valid reads | Rotating alias while keeping old key and resetting counters |
| **Revoke** | Block usage of compromised or suspect keys; investigate affected ciphertexts | Blocking one instance while another keeps encrypting |
| **Destroy** | Confirm no data still needs decryption under old key; handle copies/backups | Destroying keys before historical data is migrated |

### 10.1. DEK Rotation and Fresh IVs

When a system replaces **DEK v1** with **DEK v2**, the IV space is tracked per the new key. Records encrypted with v1 still require **key ID v1 and the used IV** to decrypt if policy permits.

**Rotating a KEK** by rewrapping a DEK does not change the DEK itself encrypting the data. Therefore, **the IV usage budget under that DEK does not reset** upon KEK rotation alone. To move fully to a fresh DEK, dependent data must be re-encrypted under a protected migration plan.

### 10.2. What to Do When Duplicate IVs/Nonces Are Suspected?

Reusing a GCM nonce under the same key can have severe consequences. You cannot "fix" it completely by swapping the IV stored in the database after ciphertext creation: the old ciphertext and tag were computed from the earlier IV.

Response procedures should:

1. **Pause** new encryptions under the suspect DEK; isolate the faulty nonce-generation config.
2. Identify the **key ID**, encryption calls, involved IVs, instance count, timeframe, data, and affected tenants.
3. Assess confidentiality exposure or forgery risk given the mode, attack conditions, and adversary access to ciphertexts.
4. **Generate a fresh DEK** and deploy a compliant nonce strategy; re-encrypt necessary data by priority and policy.
5. Where needed, inspect records at risk of tampering and trigger revocation/recovery steps.
6. Fix the root bug such as weak RNG, counter reset, cloning/snapshot, or shared-key permissions; add monitoring to prevent recurrence.

**Do not conclude all data was read solely upon detecting a nonce collision**, yet do not treat it as a minor warning either. Evaluate consequences based on algorithm, data, and adversary access.

## 11. Practical Scenario: Multi-Instance Java System

A platform has 12 Java instances concurrently encrypting customer records with a cached **AES-256-GCM DEK**, where each record gets an instance-generated IV. The system runs across regions, supports autoscaling, and may restore from snapshots during incidents.

### 11.1. Risks to Spot

- **Per-instance counting:** If key usage limits are counted only per instance, total encryptions under the DEK are underestimated.
- **Counter reset:** If using a counter nonce and an instance restarts, the counter may revert to zero and cause repetition.
- **Config cloning:** A snapshot may retain identical key material and nonce/counter state, causing multiple instances to reuse the same range.
- **Static key alias:** After rotation, an alias points to a new DEK, yet ciphertext metadata omits version, making old DEKs impossible to select for decryption.
- **Missing tenant authorization check:** A workload can unwrap another tenant's DEK even though nonces and tags are valid.

### 11.2. Implementation Approaches

**If choosing random IVs:**

1. Each encryption generates 12 fresh bytes via `SecureRandom`.
2. Centralize or budget **encryption count quotas per key ID** across all instances.
3. Define safe rotation thresholds and force fresh DEK issuance before crossing limits.
4. Maintain an envelope format holding key ID/version, nonce, ciphertext/tag, and metadata to verify AAD.
5. Monitor deployment distribution, key caches, encrypt/decrypt errors, and recovery capability.

**If choosing unique counter-based IVs:**

1. Assign each instance a **unique counter/prefix space per DEK** via a reliable allocator.
2. Ensure counters persist cleanly across crash/restart/restore without reissuing spent values.
3. Guard against counter overflow and range reallocation; halt encryption whenever uniqueness cannot be proven.
4. Verify IV structure complies with the target mode's standard—never apply the same scheme mechanically to CBC.

### 11.3. Test Cases to Run

| Test | Expected result |
| --- | --- |
| Encrypt same plaintext twice under same DEK with fresh IVs | IVs differ in ordinary runs; **do not treat this test as absolute uniqueness proof** |
| Flip one bit in ciphertext or tag | AES-GCM verification fails; no plaintext returned |
| Alter AAD / record ID | Decryption fails or authorization/context check rejects |
| Decrypt with wrong DEK version | Invalid tag or key ID selection rule blocks processing |
| Restart multiple instances using counter nonces | Zero repeated counter blocks/nonces under the same DEK |
| Key rotation during active requests | Consistent reads/writes; old and new versions never confused |
| One tenant requests decryption of another tenant's data | Denied by authorization and/or KMS policy |
| KMS or RNG source failure | Fail closed; never fall back to a fixed IV |

**Note:** With random IVs, testing a few thousand runs without collision is a functional smoke check, not proof of uniqueness across all future traffic. Combine design analysis, usage limits, and cryptographic policy.

## 12. Common Mistakes When Using Random IVs

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using an all-zero IV for all AES-GCM calls | Nonce reuse under the same key; severe risk | Generate a fresh mode-compliant IV or use a unique nonce allocator |
| Using `Math.random` or timestamps as IV | Predictable or colliding; not cryptographic randomness | `SecureRandom`/CSPRNG with exact size |
| Confusing key size with IV size | Provider errors or non-standard configuration | Keep key, IV, block, and tag sizes distinct |
| Treating random IVs as always unique | Ignores birthday collisions and encryption budgets | Per-DEK usage limits, rotation, and nonce strategy |
| Counting IVs per individual instance | Underestimates system-wide risk on a shared DEK | Track per key ID across all instances/regions |
| Resetting counter nonces after restart/restore | Replays spent nonces under the same key | Persist or allocate state durably with safe partitioning |
| Using predictable counter IVs for AES-CBC | Fails unpredictability requirement | Generate random IVs matching CBC requirements |
| Using unauthenticated CBC/CTR | Ciphertext/IV can be tampered with undetected | Prefer AEAD or properly engineered authentication |
| Keeping IV secret while reusing it under the same DEK | Does not fix nonce reuse flaw | Enforce uniqueness/unpredictability, not IV secrecy |
| Omitting IV when saving records | Lacks parameters needed for proper decryption | Save IV and version inside envelope |
| Rotating KEK then resetting old DEK's IV counter | Can collide nonces if the DEK did not change | Tie nonce state to the DEK itself, not just the KEK |
| Letting all workloads share one DEK | Increases key-compromise blast radius and IV coordination burden | Scope keys by tenant/purpose with least privilege |
| Assuming AEAD inherently stops replay | Valid older ciphertexts can be re-submitted | Include request ID/version/state and validate business logic |
| Falling back to a default IV on RNG/KMS errors | Repeats encryption state precisely during outages | Fail closed, alert, and handle errors |

## 13. Random IV Design Checklist

Before deploying encryption to production, answer:

1. **Mode:** Are you using AES-CBC, CTR, GCM, ChaCha20-Poly1305, or another mode? What are its IV/nonce rules?
2. **Size:** Does IV length match the mode and provider? Are key, block, IV, and tag sizes kept distinct?
3. **Source:** Do random IVs come from an appropriate CSPRNG/`SecureRandom` rather than timestamps, ordinary `Random`, or hardcoded values?
4. **Uniqueness/unpredictability:** For CBC, is the IV unpredictable? For GCM/CTR, is non-repetition under the same key controlled?
5. **Distributed state:** If multiple instances share a DEK, who manages total encryption counts, counter spaces, and collision risk?
6. **Limits:** Are there per-key nonce budgets, data-length limits, rotation policies, and pre-threshold alerts?
7. **Storage:** Are IV, ciphertext, tag, algorithm, key ID/version, and wrapped DEK stored in a clear format?
8. **Context:** Does AAD/metadata bind the right tenant, record, version, or purpose where needed?
9. **Decryption:** Is the tag verified before using plaintext, and are all invalid ciphertexts rejected?
10. **Permissions:** Who can call `Encrypt`/`Decrypt`, `GenerateDataKey`, `Unwrap`, or `Rotate`? Do KMS/HSM and app enforce least privilege?
11. **Incidents:** If duplicate IVs are suspected, can you identify affected DEKs and ciphertexts, halt usage, replace keys, and investigate?
12. **Auditing:** Can key IDs, operations, versions, and nonce errors be traced without logging raw keys/DEKs or plaintext?

## 14. Takeaways

- A **Random IV** is an initialization vector generated by a cryptographic random source, yet **random does not mean guaranteed unique**.
- For **AES-CBC**, IVs typically need to be **unpredictable random, 16 bytes long**; for **AES-GCM**, **12-byte** IVs are standard and **must never be reused under the same key**.
- For **AES-CTR**, avoid repeating **counter blocks**; for **ChaCha20-Poly1305**, manage per-key unique nonces. IV rules **depend on the mode**.
- **`SecureRandom`** is appropriate for generating random IVs in many Java applications. Never use **`Math.random`, `java.util.Random`, timestamps, or fixed IVs** for this purpose.
- **An IV is not a key and usually needs no secrecy.** Store the IV alongside ciphertext/tag/key ID; ensure AEAD authentication and context binding per policy.
- **KMS/HSM, envelope encryption, authorization, and DEK/KEK lifecycles** protect keys; they **do not automatically fix nonce reuse** when the application performs encryption itself.
- In multi-instance systems, manage nonce budgets, rotation, and recovery **across the entire scope sharing a DEK**.

Secure Random IV design starts with three questions: **Does this mode require a random IV or a unique IV? How is that rule guaranteed under the same key, including after restarts and across multiple machines? When the rule is broken, how will the system detect, halt usage, and remediate the incident?**
