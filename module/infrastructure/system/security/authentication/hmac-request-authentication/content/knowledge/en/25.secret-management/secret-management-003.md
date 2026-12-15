# Secret Encryption in Shared Secret Management for HMAC Request Authentication

## 1. Why Must an HMAC Shared Secret Be Encrypted at Rest?

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, an HTTP client and server use a **shared secret** to authenticate requests with HMAC. The client builds a **canonical request** from method, raw URI/query, signed HTTP headers, and/or a digest of the raw body according to a byte-level contract; the server retrieves the exact secret and recomputes the HMAC. After comparing signatures, the system checks timestamp/nonce for replay protection, handles key rotation, tests proxies/gateways, and performs **separate authorization** on the actual action and resource.

The lesson **“Secret Encryption”** in the **“Secret management”** chapter focuses on a problem *prior* to HMAC verification: **where should the server store the shared secret, how should it be encrypted, who has permission to decrypt it, and what should be done if the encryption key or secret is compromised?**

If a database stores:

```text
key_id              client_id          hmac_secret
kid_checkout_v7     cli_checkout_42    plain_32_random_secret_bytes
```

then anyone obtaining a database copy, backup, or snapshot gets the raw secret and can **compute valid HMAC signatures** for new requests. Timestamps and nonces cannot save the system if an attacker already knows the shared secret: they can generate a fresh timestamp, a fresh nonce, and a new signature.

**Encryption at rest** aims to limit damage when *certain storage locations* are read without authorization. A sound design does not store secrets in plaintext in records; it stores **authenticated ciphertext**, along with encryption metadata, while the decryption key is managed inside a **separate trust boundary** such as KMS, Vault, or an HSM.

```text
Untrusted / less-trusted storage:
    key_id
    client_id
    secret_ciphertext_and_tag
    data_key_wrapped_by_KMS
    AES-GCM IV
    encryption_version

Trusted KMS / secret service:
    wrapping key (KEK) + access policy

Authorized HMAC verifier:
    unwrap data key, decrypt secret when permitted
    calculate HMAC over actual canonical request
    verify time/nonce, then authorize operation
```

**Do not confuse the two operations:**

- **Encrypting the shared secret at rest (`Secret encryption`):** protects the secret residing in a database, backup, or secret store against unauthorized access under a specific threat model.
- **Computing HMAC over an HTTP request:** proves the request was produced by a party knowing the shared secret and protects the integrity of signed fields; **it does not encrypt the HTTP body** and does not provide confidentiality in transit.

> **Principle:** Encryption at rest reduces the risk of secret exposure from storage, but **does not** fully protect against an attacker who controls a process authorized to call KMS decrypt or who steals the shared secret from the client. Securing HMAC requires combining encryption, IAM, TLS, key lifecycle, auditing, HMAC verification, replay protection, and authorization.

### Learning Objectives

After this lesson, you can:

1. Distinguish **HMAC signing key**, **data-encryption key (DEK)**, **key-encryption key (KEK)**, `keyId`, `secretRef`, and key version.
2. Explain **envelope encryption** and how to use **AES-256-GCM** to encrypt/authenticate secret bytes.
3. Design encryption context / **AAD** binding ciphertext to **trusted key ID, client ID, audience, and canonical request version**; avoid putting mutable state in AAD carelessly.
4. Use KMS/Vault/HSM with **least privilege**, never leaving plaintext DEKs/KEKs alongside ciphertext.
5. Write Java 17+ code to encrypt/decrypt a 32-byte secret using `AES/GCM/NoPadding`, a 12-byte IV, and a 128-bit tag.
6. Distinguish **rotating a KEK / rewrapping a DEK** from **rotating an HMAC shared secret / issuing a new key ID**.
7. Handle fail-closed behavior, caching, memory exposure, backup/restore, revocation, and KMS outage incidents.
8. Integrate signature checks, timestamp/nonce, proxy/gateway, and authorization without granting permissions merely because decryption succeeded.
9. Design tests for ciphertext tampering, AAD mismatch, wrong keys, concurrency, revocation, IAM, and recovery.

## 2. Threat Model: Who Does Encryption Protect Against, and Who Not?

There is no such thing as “the secret is encrypted so it is safe from all attacks.” You must define **what the attacker can obtain**.

| Scenario | How far does secret encryption protect? | Additional controls |
| --- | --- | --- |
| Attacker reads a copy of the DB table containing ciphertext, without KMS decrypt permission | **Can prevent recovering the plaintext secret** if crypto/keys/IAM are sound | Authenticated encryption, separate KMS, DB least privilege. |
| Backup/snapshot leak containing only ciphertext and wrapped DEK | Reduces secret exposure risk if KEK is not leaked | Backup encryption, policies and retention, avoid exporting KEK. |
| Attacker reads only source code, no credentials | Secrets should never appear in source | Secret scanning, CI policies, no hardcoded keys. |
| Attacker gains application permissions to call KMS decrypt arbitrarily | **Does not fully protect**; they can ask the app/KMS to decrypt | IAM scoped by service/key/context, host isolation, auditing, anomaly detection. |
| Attacker dumps JVM memory holding a loaded plaintext HMAC key | Encryption at rest **does not** remove plaintext from RAM | Runtime hardening, minimize lifetime, restrict dumps/debugging, non-exportable HSM. |
| Attacker obtains the secret on a legitimate client | Can sign new requests; server-side encryption **does not help** | Client secret hygiene, rotation/revocation, rate limits, authorization. |
| Attacker reads logs containing a request's `X-HMAC-Signature` | May replay if window/store has flaws; does not reveal secret | Redaction, TLS, atomic timestamp/nonce state. |
| Attacker modifies ciphertext/metadata in DB | AEAD/AAD can detect tampering or context swaps | Integrity-protected context, metadata ownership, fail-closed. |
| Attacker modifies client permissions/grants in IAM | Encrypting secrets does not block unauthorized grant edits | IAM authorization, auditing, change control, segregation of duties. |
| Attacker holds admin control over both KMS and database | Can bypass protection boundary | Separation of duties, approvals, HSM, monitored break-glass. |

### 2.1 “Database Encryption” Has Multiple Levels

There are at least four protection approaches that must not be equated:

- **Full-disk / volume encryption:** protects physical storage media or volume snapshots; legitimate apps reading the DB still see plaintext.
- **Transparent database encryption (TDE):** protects datafiles/backups as configured, yet a DB account with SELECT privileges typically reads decrypted values.
- **Application-level envelope encryption:** the DB holds **ciphertext of each shared secret**; the app must invoke KMS/secret provider under authorization to decrypt.
- **Vault/HSM-managed secret/key:** the app stores a **secret reference** and calls an authorized API; some HSMs/KMSs can **compute MACs without exporting the raw HMAC key**, reducing plaintext in the JVM.

Under the threat model “a read-only DB account is compromised while KMS permissions remain isolated,” application-level envelope encryption adds meaningful protection over TDE alone. However, if the verifier itself is compromised with permission to decrypt all secrets, encryption at rest **is not a sufficient boundary**.

### 2.2 You Cannot Replace an HMAC Secret with an Irreversible Hash

For password authentication, storing a salted one-way password hash works because the server compares the output of the submitted password. HMAC request authentication is different: the server must **compute the HMAC from the secret** or have a trusted MAC service compute/verify it.

```text
Password verification:
    stored one-way password verifier
    input password -> password KDF -> compare

HMAC request verification:
    trusted HMAC key (raw bytes or non-exportable handle)
    canonical request -> HMAC(key, request bytes) -> expected tag
```

You cannot arbitrarily store `SHA256(secret)` and use that hash as if it were the same secret: HMAC with `SHA256(secret)` uses **a different key**, and if every client knows how to derive that key, its security properties must be evaluated as a separate protocol. If only a hash is stored with no way to access the key material, the server cannot verify signatures under the original contract.

## 3. Distinguishing HMAC Key, DEK, KEK, Key ID, and Secret Reference

Consider a checkout application credential:

```text
keyId                 = kid_checkout_v7
clientId              = cli_checkout_42
audience              = payments-api/prod
hmacAlgorithm         = HmacSHA256
requestCanonical      = HMAC-REQUEST/SECRET-ENC-V1
hmacKeyPlaintext      = [32 random bytes]       # DO NOT store plaintext
dekPlaintext          = [32 random AES bytes]   # Transient only in trusted process
dekWrapped            = [ciphertext by KMS]     # May be stored alongside record
kekReference          = kms://security/prod/hmac-secret-wrap-key
secretCiphertext      = [AES-GCM ciphertext + authentication tag]
secretIv              = [12 random bytes]
encryptionFormat      = HMAC-SECRET-ENVELOPE/V1
```

| Component | Role | Who owns/manages it? | Sent in HTTP requests? |
| --- | --- | --- | --- |
| `keyId` | Public-ish selector to look up the right credential record | Credential registry | **Yes**, as a signed header/auth-param per contract. |
| `clientId` / principal | Client/actor identifier established after authentication | Trusted client directory/IAM | Not required; never trust client claims as principal. |
| **Raw HMAC key** | Secret for `HmacSHA256(canonical)` | Provisioned client + trusted server MAC service | **Never** send. |
| **DEK** | AES key encrypting the raw HMAC secret at rest | KMS-generated and/or trusted encryption component | **No**. |
| **KEK / wrapping key** | Protects the DEK when stored | KMS/HSM/key vault with dedicated key policy | **No**. |
| `wrappedDek` | Wrapped/encrypted DEK | Registry/DB may store ciphertext | **No**. |
| `secretRef` | Trusted path/identifier to stored secret/envelope | Server-side registry | **No** client-controlled selection. |
| **AES-GCM** IV/nonce | Ensures uniqueness of an AEAD encrypt operation | Encryption component | Not sent in HMAC HTTP requests. |
| `X-HMAC-Nonce` | Replay protection for an **HTTP signing attempt** | Client-generated, server atomically reserved | **Yes, and must be signed**. |
| `kekKeyVersion` | Identifies KEK/wrapping key version | KMS/key management | Not the HMAC key version. |

**Three names containing “key” must not be conflated:**

1. **HMAC key:** the secret issued to a client to generate request signatures.
2. **DEK:** the key encrypting the HMAC key **at rest**.
3. **KEK:** the higher-level key **encrypting the DEK**.

Never use **the raw HMAC secret itself as an AES encryption key**, never use the DEK as an HMAC signing secret, and never use `keyId` as an AES-GCM IV. Separating cryptographic key roles prevents algorithm confusion, limits compromise, and clarifies rotation.

### 3.1 Secret Encryption Is Not Secret Encoding

- Base64/hex **is only a byte representation**, providing no confidentiality.
- `AES/GCM/NoPadding` with an independent secret key produces **authenticated ciphertext**.
- `KMS wrap` protects the DEK so it can be stored beside the encrypted secret.
- `SHA-256(secret)` is a hash, not decryptable ciphertext.
- TLS encrypts **in transit**, not replacing encryption at rest.

A system storing `Base64(hmacSecret)` in a database column named `encrypted_secret` **is still storing an easily recoverable secret**, with zero cryptographic confidentiality.

## 4. Envelope Encryption: Two Key Tiers and One Secret Record

**Envelope encryption** uses a DEK to encrypt data and a KEK/KMS key to protect the DEK. Storing the wrapped DEK next to the data ciphertext is standard practice **when only KMS can unwrap it and decrypt permissions are controlled**.

```mermaid
flowchart TD
    A[Provisioning service needs to store 32-byte HMAC secret] --> B[KMS GenerateDataKey under trusted key/context]
    B --> C[Plaintext DEK in controlled memory]
    B --> D[Wrapped DEK from KMS]
    C --> E[AES-256-GCM Encrypt HMAC secret]
    A --> E
    F[Trusted immutable key binding] --> G[AAD / encryption context]
    G --> E
    E --> H[Ciphertext + 128-bit tag + random IV]
    H --> I[(Secret envelope store)]
    D --> I
    C --> J[Zeroize DEK best effort]
    I --> K[Verifier loads record by exact keyId]
    K --> L[KMS DecryptDataKey with trusted context]
    L --> M[AES-GCM Decrypt and verify tag/AAD]
    M --> N[Use raw secret for HMAC verification]
    N --> O[Discard plaintext copies best effort]
```

### 4.1 Encryption Steps at Provisioning Time

1. An **authorized** admin/workflow requests provisioning a key for `cli_checkout_42`.
2. The server allocates a unique key ID and generates a **32-byte raw HMAC secret** using a CSPRNG or HSM.
3. The server obtains **client/audience/canonical version** from approved metadata, not from an arbitrary request.
4. KMS generates a **32-byte plaintext DEK** plus a wrapped DEK under an authorized KEK.
5. The server generates a **fresh 12-byte AES-GCM IV** and builds AAD from the **trusted immutable binding**.
6. AES-256-GCM encrypts the raw HMAC secret with the DEK and AAD, producing `ciphertext||tag`.
7. Store **encryption version + wrapped DEK + KEK reference + IV + ciphertext/tag** in the secret store/registry within an appropriate consistency boundary.
8. Deliver the raw HMAC secret to the client once over a **secure provisioning channel**, limiting visibility; clear temporary plaintext from memory as far as possible and never log it.
9. If any step fails, do not mark the key `ACTIVE`; clean up orphan records/DEKs per runbook.

### 4.2 Decryption Steps During Request Verification

1. Ingress checks framing, duplicate headers, and byte limits; reads `keyId` as an **untrusted selector**.
2. Registry performs an **exact lookup** of `keyId` to get the client's key record, checking status/algorithm/audience/canonical version.
3. The verifier fetches the encrypted secret solely via **trusted `secretRef` / record ID**, never concatenating raw headers into a vault path.
4. KMS unwraps the DEK with the **trusted encryption context** using an identity holding appropriate `kms:Decrypt` access.
5. AES-GCM decrypts the ciphertext; both tag and AAD must pass. **Never return plaintext if the tag fails**.
6. Use the raw HMAC secret to compute the expected MAC over the canonical HTTP request **reconstructed by the server**.
7. Compare the full HMAC tag with an appropriate primitive; check clock, timestamp/nonce, and current key/client status, then create the principal.
8. Only after authentication does the system evaluate **authorization** on the actual tenant/resource.

Encrypting the secret **must not** alter the HMAC secret bytes provisioned to the client: after decryption, the verifier must use **the exact original raw bytes**. If the server uses the UTF-8 bytes of a Base64 ciphertext or wrapped DEK string as the HMAC key, the MAC will be wrong. On decryption failure, **fail closed** — never fall back to a “default secret” or accept unauthenticated requests.

### 4.3 When Managing Your Own Envelope Is Unnecessary

If a managed secret store already provides encryption at rest, scoped access, and proper auditing, the application may simply hold:

```text
keyId -> trusted secretRef
clientId, status, algorithm, canonicalVersion, audience
```

and invoke an equivalent `GetSecretValue` API during verification. There is no need to add a custom AES layer **just to appear extra secure** if doing so increases plaintext copies and IAM complexity. Additionally, when an HSM/KMS supports **HMAC signing/verification with non-exportable HMAC keys**, the raw key material can **never leave** the security device.

## 5. Storage Design and Binding: Ciphertext Must Not “Change Owners”

A subtle vulnerability occurs when the server stores ciphertext in table A without binding it to **keyId/clientId/audience**. An attacker with DB write access could **swap the ciphertext** of key A into record B; when the service decrypts it, it may use the wrong HMAC key and attribute verification to the wrong client.

The system needs two guardrails:

- **Trusted registry ownership:** `keyId → clientId/secretRef/audience/status` is system-managed metadata with integrity and restricted write access.
- **Authenticated encryption binding (AAD):** the ciphertext of the raw HMAC secret is bound to a set of **immutable** metadata; if ciphertext/key context is modified or records are swapped, **GCM authentication fails**.

### 5.1 Sample Database Schema

This is relational guidance SQL, not a complete production migration:

```sql
CREATE TABLE hmac_credentials (
    key_id              VARCHAR(96) PRIMARY KEY,
    client_id           VARCHAR(96) NOT NULL,
    audience            VARCHAR(128) NOT NULL,
    hmac_algorithm      VARCHAR(32) NOT NULL,
    canonical_version   VARCHAR(64) NOT NULL,
    key_status          VARCHAR(24) NOT NULL,
    key_revision        BIGINT NOT NULL,
    verify_not_before   TIMESTAMPTZ NOT NULL,
    verify_until        TIMESTAMPTZ NOT NULL,

    envelope_version    VARCHAR(48) NOT NULL,
    kek_ref             VARCHAR(256) NOT NULL,
    wrapped_dek         BYTEA NOT NULL,
    gcm_iv              BYTEA NOT NULL,
    secret_ciphertext   BYTEA NOT NULL,

    created_at          TIMESTAMPTZ NOT NULL,
    revoked_at          TIMESTAMPTZ,

    CHECK (hmac_algorithm = 'HmacSHA256'),
    CHECK (key_status IN ('STAGED','ACTIVE',
                         'VERIFY_ONLY','REVOKED')),
    CHECK (verify_not_before < verify_until)
);
```

In this example, `secret_ciphertext` stores `AES-GCM ciphertext||tag`, `gcm_iv` stores the exact 12-byte IV, and `wrapped_dek` is the KMS-returned blob. `BYTEA` is a PostgreSQL example; other RDBMSs have equivalent binary/blob types.

**Important:** SQL constraints alone do not prove the GCM IV is 12 bytes, the ciphertext format is valid, KMS policy is secure, or key ownership is immutable. The service must validate them and the database must enforce appropriate constraints, triggers, permissions, and auditing.

### 5.2 Which Fields Should AAD Bind?

In the `HMAC-SECRET-ENVELOPE/V1` example, AAD contains:

```text
encryption-domain-version = HMAC-SECRET-ENVELOPE/V1
keyId                     = kid_checkout_v7
clientId                  = cli_checkout_42
audience                  = payments-api/prod
hmacAlgorithm             = HmacSHA256
requestCanonicalVersion   = HMAC-REQUEST/SECRET-ENC-V1
```

Each component is **length-prefixed**, never joined with a delimiter that could appear inside values, and never taken directly from untrusted request JSON.

**Do not put `keyStatus` or `lastUsedAt` into AAD** if they change over time: when transitioning `ACTIVE → VERIFY_ONLY → REVOKED`, ciphertext would fail to decrypt if decryption passed the new status as AAD unless explicitly re-encrypted — an unnecessary, error-prone design. **Key status must be checked independently** by the registry/IAM.

If any metadata **already bound in AAD** must change, the workflow must **perform a controlled re-encryption or issue a new key**, never mutate metadata and hope GCM decrypts. Avoid taking AAD blindly from a DB row that an attacker can alter completely without trusted references/constraints: AAD only protects according to **data source integrity and the right key**.

### 5.3 Length-Prefixing Eliminates Ambiguity

Naive concatenation:

```text
keyId + ":" + clientId + ":" + audience
```

is ambiguous if identifiers may contain `:`. For each field, encode its UTF-8 byte length followed by its bytes to preserve boundaries:

```text
[2-byte length][UTF-8 value]
[2-byte length][UTF-8 value]
...
```

Two distinct tuples must never produce the same AAD byte sequence. AAD does not need to be secret, but must **remain intact and be authenticated by the GCM tag**.

## 6. AES-256-GCM: Choosing the Right Primitive and Parameters

AES-GCM is an **AEAD (authenticated encryption with associated data)** cipher. It provides **confidentiality** for plaintext and detects unauthorized tampering of ciphertext and AAD (up to negligible forgery probability) when used properly.

### 6.1 Parameters for This Lesson's Example

| Parameter | Sample value | Explanation |
| --- | --- | --- |
| AES key / DEK | 32 bytes = 256 bits, CSPRNG/KMS | **Distinct** from the 32-byte raw HMAC secret. |
| GCM IV | 12 bytes = 96 bits, fresh per encryption under a DEK | Never reuse a **(DEK, IV)** pair; uniqueness is a security invariant. |
| Authentication tag | 128 bits = 16 bytes | `GCMParameterSpec(128, iv)`. |
| Plaintext | 32-byte HMAC secret per lesson policy | Never use UTF-8 of a hex/Base64 string as the raw key. |
| AAD | Trusted immutable binding keyId/clientId/audience/... | Binds ciphertext to the right credential. |
| Java JCA output | `ciphertext \|\| GCM tag` | `Cipher.doFinal()` returns combined bytes per provider contract. |
| Envelope version | `HMAC-SECRET-ENVELOPE/V1` | Separate from HTTP canonical version and KEK version. |
| Wrapping | KMS encrypt/wrap of DEK | Plaintext KEK never resides in app/DB. |

**A GCM IV is not an HTTP replay nonce.** The IV serves encryption at rest; `X-HMAC-Nonce` detects duplicate HTTP requests. Using timestamps as IVs, fixing IV=0 across encryptions under the same DEK, or copying IVs between records breaks GCM.

**The most critical GCM rule:** Under any single DEK, **never reuse the same IV for two encryptions**. Generating a **fresh KMS-issued DEK per secret encryption** reduces multi-record IV management risk; you still need a proper 12-byte random IV and must ensure retry/re-encrypt workflows never accidentally reuse `(DEK, IV)`. For extreme scale or very high volumes under one DEK, implement explicit uniqueness/counter strategies and cryptographic review rather than relying solely on “low collision chance.”

### 6.2 Why Is Authenticated Encryption Required?

AES-CBC with custom padding does not authenticate ciphertext. Omitting a separate MAC or handling padding errors differently can enable padding oracle / tampering attacks. AES-GCM combines encryption and an authentication tag.

For example:

```text
Original:
  AAD = (keyId=A, client=A, audience=prod)
  IV  = IV1
  Ciphertext+tag = C1

Tamper ciphertext C1 -> C1':
  GCM authentication failure -> reject; no plaintext secret returned.

Swap C1 into record keyId=B, but use trusted AAD for B:
  authentication failure -> reject.

Use wrong DEK:
  authentication failure -> reject.
```

**Never ignore `AEADBadTagException`, never return partial plaintext**, and never attempt “best-effort decrypt” and proceed to compute HMAC. A decrypt error is a credential backend/integrity failure: fail closed, alert, and investigate — never treat it as a signal to try an unverified secret.

### 6.3 Do Not Roll Your Own Cryptography

Anti-patterns:

```text
encryptedSecret = secret XOR keyIdBytes                // insecure
encryptedSecret = Base64(secret)                       // encoding, not encryption
encryptedSecret = AES-ECB(secret)                      // leaks structure, no integrity
encryptedSecret = AES-CBC(secret) without integrity     // lacks authentication
DEK = SHA256(keyId)                                    // public, not secret
IV = 000000000000000000000000 for every encryption     // breaks GCM uniqueness
sameKey = both raw HMAC secret and AES DEK              // mixes key responsibilities
```

Prefer vetted libraries/managed services and standard AEAD APIs. The Java 17 example below **illustrates primitive usage**, and does not replace full KMS integration, secret provisioning, or production side-channel review.

## 7. Java 17+: Encrypting/Decrypting Raw HMAC Secrets with AES-GCM

Class `HmacSecretEnvelopeV1` illustrates the **local AEAD** layer once a **valid 32-byte DEK from a trusted source** is obtained. It **does not generate or wrap DEKs with KMS**, as each provider has distinct SDKs/IAM. Production workflows must obtain DEKs from KMS/Vault and protect them separately.

Code constraints:

- Encrypts only **32-byte raw HMAC secrets** for `HmacSHA256`.
- DEK must be exact 32 bytes, independent of the secret.
- IV generated by `SecureRandom` as **fresh 12 bytes**.
- 128-bit tag; ciphertext output must be exact **48 bytes** for 32-byte plaintext.
- AAD constructed from trusted binding using length-prefixed UTF-8.
- `Envelope` record clones arrays to prevent caller mutation of sealed data.
- Any mismatch/decrypt error is rejected; never falls back to an empty key.

### 7.1 `HmacSecretEnvelopeV1`

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSecretEnvelopeV1 {
    private static final int HMAC_SECRET_BYTES = 32;
    private static final int AES_256_BYTES = 32;
    private static final int GCM_IV_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;
    private static final int GCM_TAG_BYTES = 16;

    private static final SecureRandom RANDOM = new SecureRandom();
    public static final String FORMAT = "HMAC-SECRET-ENVELOPE/V1";

    private HmacSecretEnvelopeV1() {}

    // Populate ONLY from trusted credential metadata, never raw HTTP headers.
    public record Binding(
            String keyId,
            String clientId,
            String audience,
            String hmacAlgorithm,
            String requestCanonicalVersion) {

        public Binding {
            if (keyId == null
                    || !keyId.matches("[A-Za-z0-9._:-]{1,96}")
                    || clientId == null
                    || !clientId.matches("[A-Za-z0-9._:-]{1,96}")
                    || audience == null
                    || !audience.matches("[A-Za-z0-9._:/-]{1,128}")
                    || !"HmacSHA256".equals(hmacAlgorithm)
                    || !"HMAC-REQUEST/SECRET-ENC-V1"
                        .equals(requestCanonicalVersion)) {
                throw new IllegalArgumentException(
                        "Invalid immutable secret binding");
            }
        }
    }

    public record Envelope(
            byte[] iv,
            byte[] ciphertextAndTag) {

        public Envelope {
            iv = Objects.requireNonNull(iv, "iv").clone();
            ciphertextAndTag = Objects.requireNonNull(
                    ciphertextAndTag, "ciphertextAndTag").clone();
        }

        @Override
        public byte[] iv() {
            return iv.clone();
        }

        @Override
        public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    /**
     * rawSecret: 32-byte HMAC shared secret.
     * plaintextDek: 32-byte independent AES DEK from trusted KMS.
     * binding: immutable key/client/audience metadata from registry.
     *
     * Caller owns both inputs and must clear them according to lifecycle.
     * Call exactly once with a fresh DEK + fresh IV for each encryption.
     */
    public static Envelope encrypt(
            byte[] rawSecret,
            byte[] plaintextDek,
            Binding binding) throws GeneralSecurityException {

        Objects.requireNonNull(binding);
        validateSecretAndDek(rawSecret, plaintextDek);

        byte[] iv = new byte[GCM_IV_BYTES];
        RANDOM.nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        SecretKey aesKey = new SecretKeySpec(plaintextDek, "AES");
        cipher.init(Cipher.ENCRYPT_MODE, aesKey,
                new GCMParameterSpec(GCM_TAG_BITS, iv));
        cipher.updateAAD(aad(binding));

        byte[] sealed = cipher.doFinal(rawSecret);
        if (sealed.length != HMAC_SECRET_BYTES + GCM_TAG_BYTES) {
            throw new GeneralSecurityException(
                    "Unexpected AES-GCM ciphertext length");
        }
        return new Envelope(iv, sealed);
    }

    /**
     * If IV/ciphertext/AAD/DEK is altered, returns no plaintext.
     * AEAD authentication failure must be handled fail-closed.
     */
    public static byte[] decrypt(
            Envelope envelope,
            byte[] plaintextDek,
            Binding trustedBinding) throws GeneralSecurityException {

        Objects.requireNonNull(envelope);
        Objects.requireNonNull(trustedBinding);
        if (plaintextDek == null
                || plaintextDek.length != AES_256_BYTES) {
            throw new IllegalArgumentException("Invalid AES-256 DEK");
        }

        byte[] iv = envelope.iv();
        byte[] sealed = envelope.ciphertextAndTag();
        if (iv.length != GCM_IV_BYTES
                || sealed.length != HMAC_SECRET_BYTES + GCM_TAG_BYTES) {
            throw new IllegalArgumentException(
                    "Invalid secret envelope structure");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        SecretKey aesKey = new SecretKeySpec(plaintextDek, "AES");
        cipher.init(Cipher.DECRYPT_MODE, aesKey,
                new GCMParameterSpec(GCM_TAG_BITS, iv));
        cipher.updateAAD(aad(trustedBinding));

        // Wrong tag/AAD throws AEADBadTagException (subtype
        // of BadPaddingException). Never use corrupted plaintext.
        byte[] rawSecret = cipher.doFinal(sealed);
        if (rawSecret.length != HMAC_SECRET_BYTES) {
            throw new GeneralSecurityException(
                    "Unexpected HMAC secret length after decrypt");
        }
        return rawSecret;
    }

    private static void validateSecretAndDek(
            byte[] rawSecret, byte[] plaintextDek) {
        if (rawSecret == null
                || rawSecret.length != HMAC_SECRET_BYTES
                || plaintextDek == null
                || plaintextDek.length != AES_256_BYTES) {
            throw new IllegalArgumentException(
                    "Expected 32-byte HMAC secret and independent DEK");
        }
        // Caller/KMS provisioning must ensure independent key material.
    }

    /**
     * Each value is prefixed with a 2-byte unsigned big-endian length.
     * AAD must come from trusted immutable metadata, never HTTP claims.
     */
    private static byte[] aad(Binding binding) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        writePart(out, FORMAT);
        writePart(out, binding.keyId());
        writePart(out, binding.clientId());
        writePart(out, binding.audience());
        writePart(out, binding.hmacAlgorithm());
        writePart(out, binding.requestCanonicalVersion());
        return out.toByteArray();
    }

    private static void writePart(
            ByteArrayOutputStream out, String text) {
        byte[] value = text.getBytes(StandardCharsets.UTF_8);
        if (value.length > 512) {
            throw new IllegalArgumentException("AAD field too long");
        }
        out.write((value.length >>> 8) & 0xff);
        out.write(value.length & 0xff);
        out.write(value, 0, value.length);
    }
}
```

**Key points:**

1. `SecretKeySpec` receives the **plaintext DEK**, never the raw HMAC secret as the AES key. The system needs KMS/IAM to protect the DEK separately.
2. `Cipher.getInstance("AES/GCM/NoPadding")` uses **JCA/JCE**. GCM has no manual block padding; `doFinal` encrypts 32-byte plaintext into 32-byte ciphertext + 16-byte tag.
3. `cipher.updateAAD(aad(binding))` runs before `doFinal`, binding ciphertext to immutable key/client/audience/version.
4. `SecureRandom` generates a fresh IV on encryption. **Never reuse `(DEK, IV)`** across retries or re-encrypt operations.
5. `Envelope` clones arrays in its constructor and accessors. It only holds encrypted data; secret/decrypted DEK arrays and provider internal copies still require separate lifecycles.
6. `Binding` must come from a **trusted registry**. An attacker must never construct a binding using `X-Client-Id` or `X-Audience` to bypass ownership.
7. `decrypt` returns the raw secret **only after GCM tag verification succeeds**. Errors must propagate as infrastructure/integrity errors, **never** as a default secret.
8. `FORMAT` is the **encryption envelope version**, independent of the HTTP canonical version. When changing encryption formats, plan migration and backward compatibility per server policy.
9. The 32-byte HMAC secret is a **sample policy choice**; systems with different material lengths need corresponding versions/threat models, never silent truncation.
10. Clearing temporary `byte[]` is only **best effort**: JVM, providers, and OS may retain copies. If policy requires raw keys **never to leave an HSM**, use a non-exportable MAC service instead of this codec.

### 7.2 Note the Limitations of the Example

`HmacSecretEnvelopeV1` is a **primitive modeling only the AES-GCM piece**. It **does not**:

- Connect to KMS or enforce IAM authorization;
- Generate, wrap, or rewrap DEKs through a provider;
- Guarantee absence of plaintext secrets in heap/dumps;
- Persist records inside a DB transaction;
- Prove system-wide GCM nonce uniqueness;
- Handle client provisioning/rotation/revocation;
- Enforce authorization for HTTP requests.

Never copy an example using a random in-memory DEK into production and **store the plaintext DEK** alongside the envelope. If a plaintext DEK leaks from the same DB, secret encryption provides no protection under a database breach threat model.

## 8. Java 17+: Unit Testing Encrypt/Decrypt, Tampering, and AAD Mismatch

The test example uses **only in-memory random keys**, opens no files, and connects to no KMS. In production, DEKs must come from an approved key management system.

### 8.1 A Runnable Fixture on JDK 17

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;

public final class EnvelopeRoundTripExample {
    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        byte[] rawHmacSecret = new byte[32];
        byte[] dek = new byte[32];
        rng.nextBytes(rawHmacSecret);
        rng.nextBytes(dek);

        HmacSecretEnvelopeV1.Binding correct =
                new HmacSecretEnvelopeV1.Binding(
                    "kid_checkout_v7",
                    "cli_checkout_42",
                    "payments-api/prod",
                    "HmacSHA256",
                    "HMAC-REQUEST/SECRET-ENC-V1");

        byte[] recovered = null;
        try {
            var envelope = HmacSecretEnvelopeV1.encrypt(
                    rawHmacSecret, dek, correct);

            recovered = HmacSecretEnvelopeV1.decrypt(
                    envelope, dek, correct);
            if (!MessageDigest.isEqual(
                    rawHmacSecret, recovered)) {
                throw new AssertionError(
                        "HMAC secret did not round-trip");
            }

            // Alter ciphertext while keeping tag => AEAD must fail.
            byte[] tampered = envelope.ciphertextAndTag();
            tampered[0] ^= 0x01;
            var altered = new HmacSecretEnvelopeV1.Envelope(
                    envelope.iv(), tampered);

            expectTagFailure(() ->
                    HmacSecretEnvelopeV1.decrypt(
                            altered, dek, correct));

            // Swap client binding => AAD mismatch => fail.
            var wrongClient = new HmacSecretEnvelopeV1.Binding(
                    "kid_checkout_v7",
                    "cli_reconcile_42",
                    "payments-api/prod",
                    "HmacSHA256",
                    "HMAC-REQUEST/SECRET-ENC-V1");

            expectTagFailure(() ->
                    HmacSecretEnvelopeV1.decrypt(
                            envelope, dek, wrongClient));
        } finally {
            Arrays.fill(rawHmacSecret, (byte) 0);
            Arrays.fill(dek, (byte) 0);
            if (recovered != null) {
                Arrays.fill(recovered, (byte) 0);
            }
        }
    }

    @FunctionalInterface
    interface CheckedTask {
        void run() throws Exception;
    }

    private static void expectTagFailure(
            CheckedTask task) throws Exception {
        try {
            task.run();
            throw new AssertionError(
                    "Tampered secret envelope was accepted");
        } catch (AEADBadTagException expected) {
            // Expected: no plaintext returned.
        }
    }
}
```

**This test verifies functional correctness**, not that every execution path is constant-time or that production KMS is secure. Never log `rawHmacSecret` or `recovered` just to “inspect them.” For invalid ciphertext lengths, the codec may throw `IllegalArgumentException` before GCM runs, which must also be handled fail-closed.

### 8.2 Separating “Wrong AAD” from “Client Secret Error” in Telemetry

If AES-GCM decryption fails, the server **has no trusted raw HMAC secret** to verify the request. Do not return `invalid HMAC signature` and quietly try another secret, as that masks a data/key infrastructure failure. Internally you can record:

```text
hmac_secret_decrypt_integrity_failure
hmac_kms_unwrap_denied
hmac_kms_unavailable
hmac_key_registry_binding_mismatch
```

Public responses still must avoid leaking key existence/state, while ops must see that this is a **secret storage incident**, not a client canonicalization error.

## 9. Integrating KMS/Vault/HSM Without Exposing the KEK

In production, **the KEK should be managed outside the application**, and plaintext DEKs should exist only in time- and permission-bounded memory when local AES-GCM is needed.

### 9.1 Common Deployment Patterns

| Pattern | What does the server store? | Advantages | Considerations |
| --- | --- | --- | --- |
| **KMS envelope encryption** | Wrapped DEK, IV, AES-GCM ciphertext/tag, trusted metadata | Separates KEK from DB, provides KMS policy/audit; local AEAD encryption | Plaintext DEK and HMAC secret reside briefly in the JVM. |
| **Vault/secret manager** | Trusted `secretRef` and metadata mapping | Simplifies rotation, access, secret versioning, and auditing | `GetSecretValue` returns plaintext into process; depends on provider/IAM. |
| **HSM/non-exportable HMAC key** | Key handle / reference, policy | Can avoid exporting raw keys; reduces memory exposure | Not all providers support raw HMAC matching your contract; verify latency/quota/algorithms. |
| **Hardcoded AES KEK in config** | Both ciphertext and KEK easily compromised together | Quick to prototype, **not recommended** | Breaks separation of duties, secret rotation, and auditing. |

Do not assume every `KMS.encrypt`/`KMS.decrypt` can generate **HMAC tags**. Some services provide dedicated MAC APIs while others only support encryption/wrapping; your design must match actual capabilities.

### 9.2 Provisioning Pseudocode with KMS

```text
function provisionHmacCredential(trustedClient, requestPolicy):
    authorizeAdminToCreateCredential(trustedClient)
    keyId = registry.allocateNeverReusedKeyId()

    rawHmacSecret = secureRandom(32 bytes)
    immutableBinding = {
        keyId,
        trustedClient.clientId,
        serverSelectedAudience,
        hmacAlgorithm = HmacSHA256,
        requestCanonicalVersion = HMAC-REQUEST/SECRET-ENC-V1
    }

    trustedKekRef = policy.chooseWrappingKey(environment=prod)
    encryptionContext = stableContext(immutableBinding)

    // Provider returns plaintext DEK and a wrapped/encrypted DEK.
    dataKey = kms.generateDataKey(
        kekRef=trustedKekRef,
        keySizeBits=256,
        encryptionContext=encryptionContext
    )
    try:
        envelope = localAesGcmEncrypt(
            plaintext=rawHmacSecret,
            plaintextDek=dataKey.plaintext,
            aad=immutableBinding
        )
        registry.insertStagedKeyAndEnvelopeAtomically(
            keyId, immutableBinding, trustedKekRef,
            dataKey.wrapped, envelope)
        deliverSecretOnceOverAuthenticatedSecureChannel(
            trustedClient, rawHmacSecret)
        activateAfterPolicyAndDeliveryChecks(keyId)
    finally:
        clearBestEffort(dataKey.plaintext)
        clearBestEffort(rawHmacSecret)
```

`kms.generateDataKey` is a **conceptual API name**, not a built-in JDK method. Providers have different request types and semantics; some do not return a raw DEK or handle authenticated encryption context in provider-specific ways.

**Transaction note:** KMS calls do not participate in DB transactions; if the DB insert fails after `GenerateDataKey`, you may have an orphan wrapped key or no credential row. Ensure proper cleanup/retry and `STAGED` state. Never mark a key `ACTIVE` before the envelope is complete and client provisioning is confirmed.

### 9.3 Decryption Pseudocode During Verification

```text
function loadHmacSecretForVerify(untrustedKeyId):
    assert ingress checked exact one key ID + syntax
    keyRecord = registry.exactLookup(untrustedKeyId)

    if missing / revoked / wrong audience / wrong version:
        rejectAuthenticationGenerically()

    client = clientDirectory.exactLookup(keyRecord.clientId)
    if client disabled:
        rejectAuthenticationGenerically()

    binding = trustedImmutableBinding(keyRecord, client)
    wrappedDek = envelopeStore.get(keyRecord.secretRef).wrappedDek

    plaintextDek = kms.decryptDataKey(
        trustedKekRef=keyRecord.kekRef,
        wrappedDek=wrappedDek,
        encryptionContext=stableContext(binding)
    )
    try:
        rawSecret = localAesGcmDecrypt(
            storedCiphertextAndTag,
            storedGcmIv,
            plaintextDek,
            aad=binding)
        return aTrustedSecretHandleWithScopedLifetime(rawSecret)
    finally:
        clearBestEffort(plaintextDek)
```

`aTrustedSecretHandleWithScopedLifetime` is an abstraction here, not a JDK class. It must define who owns the plaintext, when it is cleared, and prevent arbitrary workers from retaining secrets indefinitely. Never create a global mutable `byte[]` readable/updatable by arbitrary code; if caching secrets, enforce explicit policies as in Section 12.

### 9.4 Least-Privilege IAM and Separation of Duties

| Identity | Required permissions | Permissions to deny |
| --- | --- | --- |
| Provisioning service | `GenerateDataKey`/encrypt with approved KEK, write STAGED credential | Arbitrarily decrypting keys of other clients/environments. |
| HMAC verifier service | Read metadata for exact audience; `DecryptDataKey` for allowed verify keys | Create/modify credential ownership, export KEK, alter key grants. |
| Rotation worker | Time-bound, audited rewrap/re-encrypt permissions | Reading unrelated business resources or authorization grants. |
| DBA/backup operator | Backup/restore ciphertext and schema | KMS Decrypt for all secrets unless strictly required. |
| Security admin | Approve revocations, update KMS policies, manage key lifecycle | Bulk querying plaintext secrets without review. |
| Metrics/log collector | Redacted telemetry only | Raw MACs, plaintext secrets, unnecessary wrapped DEKs. |

A KMS policy must enforce **strict scoping** by environment/service/tenant; when the provider supports encryption context, bind it to immutable key identity. Rate-limit decrypt calls, govern grants, audit `GenerateDataKey`/`Decrypt`, and require explicit approval for break-glass access.

## 10. Integrating Secret Encryption Into the HMAC Verifier Without Confusing Permissions

Encryption at rest is merely **how the raw secret reaches the HMAC cryptographic step**. It does not replace canonicalization or replay protection.

### 10.1 Illustrative HTTP Request Contract: SECRET-ENC-V1

Suppose `cli_checkout_42` has `keyId=kid_checkout_v7`. The system uses:

| Component | `HMAC-REQUEST/SECRET-ENC-V1` rule |
| --- | --- |
| HMAC algorithm | `HmacSHA256`, full 32-byte MAC, standard padded Base64 44 chars |
| Method | `POST`, exact executed HTTP method |
| Raw target | `/v1/tenants/t-42/payments?mode=instant`; no silent query decoding/sorting |
| Audience | `payments-api/prod` from server config/key metadata |
| Signed header | Singleton `Content-Type: application/json` |
| Key selector | Singleton `X-HMAC-Key-Id`, exact value signed |
| Timestamp | `X-HMAC-Timestamp` canonical ASCII Unix epoch seconds, signed |
| Replay nonce | `X-HMAC-Nonce` 16 random bytes / 32 lowercase hex, signed |
| Body | SHA-256 of raw application body bytes after HTTP framing, before content transforms |
| Encoding | 11 UTF-8 lines joined by LF, no trailing LF |
| Secret encryption | **Absent from the wire**: DEK/KEK/IV envelope is purely server-side |
| Authorization | Principal from trusted key/client registry after HMAC; permissions checked independently |

### 10.2 Canonical Request Consists of Exactly 11 Lines

```text
HMAC-REQUEST/SECRET-ENC-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=instant
audience:payments-api/prod
content-type:application/json
x-hmac-key-id:kid_checkout_v7
x-hmac-timestamp:1767268800
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
body-size:<actual-body-byte-count>
body-sha256:<hex-lowercase-SHA256-raw-body>
```

`1767268800` is a time fixture `2026-01-01T12:00:00Z`, not a valid default timestamp at another production time. The last two placeholders must be replaced by size/digest **computed from the actual `byte[]` sent**; the real signature must be computed rather than copying a sample placeholder string.

### 10.3 Signed HTTP Request Example

```http
POST /v1/tenants/t-42/payments?mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: kid_checkout_v7
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <base64-32-byte-hmac-sha256>

{"amountMinor":125000,"currency":"VND"}
```

The client already holds the provisioned raw HMAC secret and **does not need to know** which AES-GCM/KMS key the server stores it under. If the server rewraps the DEK from KEK v1 to v2, **the client does not need to re-sign just because the KEK changed** — the raw HMAC key is unchanged. However, when the raw HMAC key rotates to a new key ID, the client must receive the new secret and sign with the corresponding `keyId`.

### 10.4 Full Verification Pipeline

```mermaid
flowchart TD
    A[HTTP ingress] --> B[Validate framing, duplicate headers, size]
    B --> C[Exact lookup keyId -> trusted key/client record]
    C --> D{Key status, audience, algorithm, version allowed?}
    D -- No --> X[Reject authentication]
    D -- Yes --> E[Load encrypted envelope by trusted secretRef]
    E --> F[KMS unwrap DEK with trusted context]
    F --> G[AES-GCM decrypt + tag/AAD validation]
    G --> H{Secret decrypt successful?}
    H -- No --> U[Fail-closed + alert]
    H -- Yes --> I[Build canonical from actual HTTP request]
    I --> J[HMAC-SHA256 + timing-safe compare full tag]
    J --> K{HMAC valid?}
    K -- No --> X
    K -- Yes --> L[Clock health + timestamp + current key/client]
    L --> M{Freshness and status OK?}
    M -- No --> X
    M -- Yes --> N[Atomic reserve nonce in shared replay store]
    N --> O{New nonce and store healthy?}
    O -- No --> U
    O -- Yes --> P[Create authenticated principal]
    P --> Q[Authorization on actual action/tenant/resource]
    Q --> R{Authorized?}
    R -- No --> Y[Reject forbidden]
    R -- Yes --> S[Business/idempotency workflow]
```

### 10.5 Server Java 17 Pseudocode

```java
// PSEUDOCODE: components below are application-defined, not JDK.
ValidatedRequest req = ingress.parseStrict(http);
// Reject duplicate keyId/signature/timestamp/nonce/content-type,
// request smuggling/ambiguous framing and unsupported transforms.

KeyRecord key = keyRegistry.exactLookup(
        req.uniqueHeader("X-HMAC-Key-Id"));

if (key == null
        || !key.canVerifyNow()
        || !"payments-api/prod".equals(key.audience())
        || !"HmacSHA256".equals(key.algorithm())
        || !"HMAC-REQUEST/SECRET-ENC-V1"
            .equals(key.canonicalVersion())) {
    rejectAuthenticationGeneric();
    return;
}

ClientRecord client = clientDirectory.exactLookup(key.clientId());
if (client == null || !client.enabled()) {
    rejectAuthenticationGeneric();
    return;
}

// Read trusted encryption binding, do not trust raw X-Client-Id/Host.
SecretEnvelope stored = secretStore.getByTrustedRef(
        key.secretRef());

byte[] dek = kms.unwrapDataKey(
        key.kekRef(), stored.wrappedDek(),
        trustedEncryptionContext(key, client));
byte[] rawHmacSecret = null;

try {
    rawHmacSecret = HmacSecretEnvelopeV1.decrypt(
        stored.aesEnvelope(), dek,
        trustedAadBinding(key, client));

    byte[] canonical = canonicalizer.fromActualHttpRequest(
        req, key); // exactly 11 lines, raw body hash

    if (!hmacVerifier.fullTagEqualsConstantTime(
            rawHmacSecret, canonical, req.signature())) {
        rejectAuthenticationGeneric();
        return;
    }
} finally {
    clearBestEffort(dek);
    clearBestEffort(rawHmacSecret);
}

// Freshness/time/revocation/nonce must continue fail-closed.
if (!clockHealth.healthy()
        || !timestampPolicy.accepts(req.timestamp())
        || !keyRegistry.isStillCurrent(key)
        || !clientDirectory.isStillEnabled(client)) {
    rejectAuthenticationOrUnavailable();
    return;
}

if (!nonceStore.reserveAtomically(
        client.id(), key.audience(),
        req.nonce(), configuredNonceTtl)) {
    rejectReplayOrStoreUnavailable();
    return;
}

Principal principal = identity.fromVerifiedClient(client);
if (!authorization.canPerform(
        principal, req.actualAction(), req.actualResource())) {
    rejectForbidden();
    return;
}

businessService.process(principal, req);
```

**Note:** Never wrap the entire pipeline in a broad `catch (Exception)` and return `authentication=true`. KMS unwrap failure, AEAD tag failure, vault access denied, or nonce store outage **must all block the request from reaching business logic**. Categorize errors internally for alerting/recovery; keep public error messages free of secret existence and crypto details.

### 10.6 Encryption Does Not Grant Permissions to a Key

A client `cli_checkout_42` holding a valid HMAC secret can sign `POST /v1/tenants/t-99/payments`. Encrypting the secret at rest does not stop the key owner from **deliberately crafting a request to another tenant**. Without a grant on `t-99`, authorization must reject it.

**Authentication:** who can prove knowledge of the secret matching the key record?

**Authorization:** does that principal have permission `createPayment` on **the actual resource** processed by the controller/DB?

These are two independent decisions; decrypting ciphertext validly does not confer any admin role or special privilege.

## 11. Rotation: Three Types of “Key Rotation” That Must Not Be Equated

There are at least three distinct operations:

| Operation | What changes? | Does client need to change HMAC secret/key ID? | Goal |
| --- | --- | --- | --- |
| **KEK rotation / DEK rewrap** | Changes wrapping key or wrapped DEK; HMAC secret and DEK may stay the same | **No**, if the raw HMAC secret is unchanged | Limits wrapping-key exposure and meets crypto policy. |
| **DEK rotation / secret re-encryption** | Generates new DEK + new IV, re-encrypts **the same HMAC secret** | **No**, if raw secret is unchanged | Rotates data key protecting ciphertext; upgrades format/crypto policy. |
| **HMAC secret rotation** | Generates **fresh raw HMAC secret**, issues **new key ID** and new credential record | **Yes** | Revokes old key's signing ability; addresses compromise/credential lifetime. |

### 11.1 Rewrapping the DEK Is Not Equivalent to Revoking the HMAC Key

Suppose secret S of key `kid_checkout_v7` leaks from a client. Ops rewraps the DEK from KEK A to KEK B; the DB now holds new ciphertext or a new wrapped key, yet **S is still S**. An attacker who already knows S can still compute HMACs for every canonical request under v7 while v7 remains ACTIVE/VERIFY_ONLY.

**You must rotate the HMAC key material and revoke key v7.** Rewrapping the KEK only addresses risk at the encryption-at-rest layer; it **does not** revoke knowledge of a leaked plaintext secret.

### 11.2 Proper Rewrapping

A safe workflow:

```text
old wrapping KEK + wrapped DEK
       |
       v
KMS ReEncrypt / rewrap under new authorized KEK
       |
       v
new wrapped DEK + new trusted KEK reference
       |
       v
atomic record switch / dual-read migration as explicitly configured
       |
       v
verify decrypt via policy, audit revisions
       |
       v
retire old KEK only after all ciphertext/backups are recoverable
```

When the provider supports **KMS re-encrypt** without exporting the plaintext DEK to the application, prefer that feature. If DEK unwrap/re-wrap must happen in-process, bound its lifetime, audit, clean up, enforce IAM, and protect plaintext. Never let the verifier randomly try all KEK versions on error: use the `kekRef`/envelope version **from trusted metadata** and an explicit migration policy.

### 11.3 DEK Rotation / Re-Encrypting the Raw Secret

To rotate a DEK:

1. Verify the rotation worker's permissions and the record's state.
2. Use the old KEK to unwrap the old DEK and decrypt the raw HMAC secret via old AES-GCM inside a trusted process.
3. Have KMS generate a **fresh independent DEK**, generate a **fresh IV**, and encrypt the raw secret with AAD from trusted metadata.
4. Persist the new envelope atomically/versioned so readers never observe **new IV with old ciphertext**.
5. Verify decryption/integrity of the new record before cutover; check backup/rollback policy.
6. Wipe plaintext copies and retire the old wrapped DEK per retention/audit.
7. **Do not change `keyId`/`clientId`/`principal`** merely because the at-rest encryption key changed.

If AAD bindings change during migration, that is a **separate step** requiring trusted metadata mapping/approval. Never “fix” an AAD mismatch by dropping AAD.

### 11.4 Rotating the Raw HMAC Secret

```text
client = cli_checkout_42
  |
  +-- keyId kid_checkout_v7   VERIFY_ONLY, secret S7
  +-- keyId kid_checkout_v8   ACTIVE,      secret S8 (fresh)
```

S7 and S8 are **two distinct raw secrets**, each credential having its own envelope/DEK/wrapped DEK. The server performs an exact lookup by key ID; never try S7 then S8 if the client declares `kid_checkout_v8`. Once v7 is REVOKED, MACs computed with S7 are rejected even if mathematically valid.

The **replay domain** should be pinned to client/principal + audience per contract, not reset merely because the key version changed. Meanwhile, authorization checks the principal on the resource; changing keys never grants extra scopes.

## 12. Secret Caching and Memory: Encryption at Rest Has Blind Spots

Some verifiers decrypt the shared secret **on every request**; others cache the plaintext secret or key handle to reduce KMS latency. Both carry trade-offs.

### 12.1 What to Cache and for How Long?

| Approach | Benefit | Risk |
| --- | --- | --- |
| No plaintext caching; call KMS/secret manager per verify | Minimizes plaintext lifetime, simplifies revocation in many designs | KMS latency/cost, quotas, dependency availability. |
| Cache decrypted HMAC secret for seconds/minutes | Reduces latency and throughput load | Plaintext stays in JVM heap, stale after revoke, memory dumps. |
| Cache encrypted envelope + metadata | Less plaintext stored in process | Still needs KMS unwrap per verify; cached metadata status may go stale. |
| Cache non-exportable HSM key handle | Keeps raw key out of JVM if provider supports it | Handle/policy lifetime and HSM dependency must be managed. |
| Persist plaintext key to local file to “cache across restarts” | Fast | Usually breaks at-rest encryption and secret lifecycle. |

When caching raw secrets, specify:

- Scope the cache by **exact `keyId` + immutable key revision/secret version**, never by raw client claims.
- Bounded LRU/TTL, entry limits/quotas to prevent attackers from flooding cache with millions of key IDs.
- Revocation/client disabling must invalidate or override the cache via **authoritative status rechecks**.
- Never share cached key material between staging and production.
- Never write plaintext to swap/dumps/logs/metrics/exceptions; restrict diagnostic tools.
- Implement best-effort shutdown/eviction wiping of arrays if supported, without promising the JVM erases all copies.

### 12.2 Zeroization in Java Has Limits

`Arrays.fill(byteArray, (byte) 0)` can shorten the lifetime of some caller-owned plaintext copies. However:

- `SecretKeySpec` may copy key bytes; JCA providers may retain internal copies.
- JVM GC, JIT, heap dumps, swapping, or virtual memory can preserve data.
- Java `String` is immutable and unsuitable for long-lived secret storage because it is hard to clear.
- `getEncoded()` may allocate a new `byte[]` copy; manage ownership of that copy.
- Never store secrets in record `toString()`, logs, or serialize secret objects into traces.

**Primary defenses remain least privilege, process isolation, and minimizing exposure time and surface.** If your threat model forbids raw HMAC keys from ever appearing in the JVM, use an appropriate non-exportable HSM/MAC service.

### 12.3 “Decrypt on Every Request” Also Needs Quotas

An attacker can send a million requests with an existing `keyId` and invalid signatures; if the verifier calls KMS decrypt on all of them, this causes **KMS cost/latency DoS**.

Before calling KMS:

- Validate method, URI/framing, header occurrences, size limits, and signature encoding.
- Exact key lookup + policy status/audience/canonical version, and rate-limit per source/endpoint.
- Quota / bounded negative cache for random key IDs.
- Limit KMS unwrap concurrency and timeouts, with a **fail-closed** circuit breaker.
- Differentiate errors and metrics internally without leaking key existence in responses.

**Never accept bad MACs or bypass KMS when quotas exhaust.** Availability is solved via caching, quotas, and architecture — not by dropping authentication.

## 13. Backup/Restore, Disaster Recovery, and KEK Lifecycle

An encrypted secret record is only useful if the organization **can recover the DEK/KEK under policy** during an incident, without turning backups into a plaintext leak vector.

### 13.1 What Must a Backup Contain?

With envelope encryption, backups typically require:

```text
Credential metadata:
    keyId, clientId, principal binding, audience
    algorithm/canonical version/status/revisions

Encryption metadata:
    envelopeVersion
    trusted KEK reference / provider account+region identity
    wrapped DEK
    AES-GCM IV
    ciphertext + authentication tag
    immutable AAD binding fields

Operational recovery:
    authorization/ownership restoration process
    KMS access recovery and audited policy
    rotation/revocation log
```

Backups **must never contain plaintext secrets or plaintext KEKs** just to make recovery “easier.” If a KMS key is permanently destroyed, wrapped DEKs become **permanently undecryptable**. Plan KMS lifecycle, retention, deletion protection, DR regions, and controlled restore drills.

### 13.2 Multi-Region KMS and Encrypted Data

Issues to plan for:

- Is the KEK reference available in the DR region, or must it be rewrapped?
- Could ciphertext be replicated **without** decrypt permissions in the DR region?
- Does KMS replication/backup preserve policies/audits and encryption context?
- Do credential metadata and ciphertext match the same revision after failover?
- Could restore accidentally revert a `REVOKED` key back to `ACTIVE` or wipe the nonce replay store?
- Could a revoked secret “come back to life” by restoring an old DB snapshot?

**Never consider a ciphertext backup complete** if KMS/secret policies do not permit unwrapping at the recovery target. Conversely, never open `kms:Decrypt *` org-wide just to simplify DR. DR access needs least privilege, approvals, and periodic testing using **test credentials** without exposing production secrets.

### 13.3 KMS Deletion and Crypto-Shredding

Deleting a KEK can render ciphertext/wrapped DEKs undecryptable — which can be part of a **crypto-shredding** strategy, yet easily causes data loss if other secrets/backups still depend on that KEK. Never execute destructive deletion without a dependency graph, retention approval, migration/rewrap, and key-recovery policy.

**Revoking an HMAC key** does not necessarily delete the KEK: many other credentials may depend on the same KEK. Conversely, **revoking a client** must make the verifier reject that key/client even if the secret in KMS remains decryptable.

## 14. Error Handling, Observability, and Controlling Secret Leaks

### 14.1 Internal Error Classification

| Error category | Meaning | Safe reaction |
| --- | --- | --- |
| `KEY_ID_NOT_FOUND` | Selector has no trusted record | Generic authentication reject; never use a default secret. |
| `KEY_REVOKED_OR_EXPIRED` | Credential not permitted for verification | Reject, invalidate cache per policy. |
| `CLIENT_DISABLED` | Client ownership no longer valid | Reject **all keys** of the client. |
| `KMS_ACCESS_DENIED` | Verifier lacks unwrap permission | **Fail closed**, alert on policy/permission drift. |
| `KMS_UNAVAILABLE` | Vault/KMS outage/quota/network | **Fail closed**, optionally return 503 per policy. |
| `ENVELOPE_VERSION_UNSUPPORTED` | Unmigrated/unsupported ciphertext format | Reject, never try legacy ciphers automatically. |
| `AEAD_TAG_MISMATCH` | Wrong DEK/IV/ciphertext/AAD or tampering | Reject, alert on integrity incident; never output plaintext. |
| `HMAC_TAG_MISMATCH` | Key decrypted, but request MAC invalid | Reject authentication; do not reserve nonce. |
| `NONCE_ALREADY_USED` | HMAC passed, but signed attempt already used | Reject replay. |
| `NONCE_STORE_UNAVAILABLE` | Cannot prove uniqueness | **Fail closed**, never fall back to local Map. |
| `AUTHORIZATION_DENIED` | MAC/replay passed, but principal lacks permission | 403/404 per API/resource policy; no side effects. |

Never return details like “KMS A key version 7 is disabled” or full `secretRef`/AAD in HTTP responses. Public error normalization helps mitigate key enumeration. **Internal telemetry** still needs clear incident categories without containing secret bytes.

### 14.2 Data Never to Log

- Raw HMAC secrets, plaintext DEKs, plaintext KEKs;
- Base64/hex encodings of those keys, even “just the first 8 chars” without explicit policy;
- Full HTTP `Authorization`/`X-HMAC-Signature` headers since they may be replayed;
- Full canonical requests containing URLs/bodies/PII/sensitive tokens;
- KMS decrypt responses, raw ciphertext/full wrapped DEKs outside controlled environments;
- Stack traces/exception objects containing key material in messages;
- Client secrets in provisioning audit events.

Safer signals include **request correlation IDs**, outcome categories, bounded **authenticated and log-approved** key/client IDs, key revisions, envelope versions, KMS latency/availability, decrypt failure counts, cache hit ratios, and nonce replay counts. Unverified raw key IDs **do not prove that client sent the request**.

### 14.3 Metrics to Monitor

| Metric | Purpose |
| --- | --- |
| `hmac_kms_unwrap_latency_seconds` | Track latency/quota of security dependency. |
| `hmac_kms_access_denied_total` | Detect IAM drift or out-of-scope requests. |
| `hmac_envelope_aead_failure_total` | Alert on tampering, record swaps, or metadata mismatches. |
| `hmac_envelope_unsupported_version_total` | Detect incomplete migrations. |
| `hmac_secret_plaintext_cache_entries` | Monitor plaintext secret memory footprint. |
| `hmac_key_revocation_lag_seconds` | Verify revocation SLO across replicas. |
| `hmac_secret_rotation_due_total` | Track credentials approaching policy expiration. |
| `hmac_nonce_replay_total` | Distinguish replays from KMS/integrity errors. |
| `hmac_authorization_denied_total` | Detect authenticated requests lacking authorization. |

### 14.4 Diagnosing a KMS Outage

1. Check KMS/Vault health, quotas, and recent IAM grant changes.
2. Determine whether one wrapping key/region or all credentials are affected.
3. Never enable decryption bypass, and never switch to unapproved plaintext env var fallbacks.
4. If failover is required, use **pre-prepared and tested** DR keys/policies; never use a blind fallback KEK.
5. Shed/redirect traffic when unable to verify; return appropriate unavailable errors.
6. Govern any plaintext cache strictly per documented revocation/SLO rather than “cache forever to survive outages.”
7. Audit all policy or credential revision changes; prevent old restores from reviving revoked keys.
8. After recovery, verify test-only HMAC requests, clocks, nonce store, and end-to-end authorization.

## 15. Secret Encryption Anti-Patterns

| Anti-pattern | Risk | How to fix |
| --- | --- | --- |
| Storing raw HMAC secret plaintext in DB/JSON config | DB leak = credential leak | Use secret manager or envelope encryption. |
| Naming column `encrypted_secret` while storing Base64(secret) | Encoding only, no confidentiality | AEAD + protected DEK/KEK. |
| Storing ciphertext and plaintext DEK/KEK in the same DB | Loses key separation | KMS/HSM key management, wrapped DEK. |
| Hardcoding KEK in source or image/container | Source/image breach = decrypt everything | KMS, IAM, secret delivery/rotation. |
| Using `AES/ECB` or unauthenticated CBC | Undetected tampering / oracle attacks | AEAD such as AES-GCM with authenticated tag/AAD. |
| Reusing IV under the same DEK | Severely breaks GCM security | Fresh DEK / unique IV policy; audit encryption routines. |
| Using timestamp/HMAC nonce as GCM IV | Conflates two nonce types, easy reuse | Dedicated random 12-byte GCM IV; sign HTTP nonce separately. |
| Ignoring GCM tag check on decrypt error | Uses untrusted plaintext | Fail closed, never return partial plaintext. |
| Building AAD from user-supplied `X-Client-Id` | Record swap / identity confusion | Trusted immutable key/client mapping. |
| Not binding ciphertext to key ID/client/audience | Swapping encrypted secrets between records goes undetected | Stable AAD + KMS context + registry integrity. |
| Letting key ID build KMS path directly | Confused deputy / path traversal | Exact lookup of server-managed `secretRef`. |
| Rewrapping KEK and assuming HMAC secret rotated | Attacker holding old secret can still sign | Issue fresh HMAC secret / new key ID, revoke old key. |
| Rotating HMAC key by changing only key ID while keeping secret | Key compromise remains unresolved | Fresh independently random raw secret. |
| Caching plaintext secret indefinitely without invalidation | Revocation fails to take effect, memory exposure | Bounded TTL/revision, fresh status checks. |
| KMS outage → pick default key or skip HMAC | Authentication bypass | Fail closed + dependency resilience. |
| Secret decrypted → treat client as authorized for all resources | Bypasses authorization | Verify MAC/time/nonce then enforce policy on actual resource. |
| Sharing one HMAC key across multiple clients | Cannot distinguish signers, impersonation | Dedicated credential/secret per client. |
| Restoring old DB turns REVOKED key back to ACTIVE | Revoked credential resurrected | Post-restore security state reconciliation/invalidation. |

### 15.1 Why “Encrypting Twice” Is Not Automatically Twice as Secure

Two layers of encryption help only when there are distinct **threat boundaries and key management**. If both AES keys sit in the same environment variable accessible to the app/attacker, double encryption barely changes risk. Conversely, extra layers increase misconfiguration, delay rotation, and complicate recovery.

Prefer **one standard envelope/managed secret store design with separated permissions, authenticated encryption, auditing, and recovery procedures** over layered custom crypto.

## 16. Test Matrix for Secret Encryption and End-to-End HMAC

Testing should separate **AES-GCM primitives**, **KMS/secret storage integration**, **key lifecycle**, and **HTTP authentication/authorization**. Do not test circularly by only doing “encrypt then decrypt in the same process and compare secrets with a helper,” because KMS IAM, backups, metadata, and proxies can still be misconfigured.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| E01 | Generate 32-byte HMAC secret and 32-byte DEK independently via CSPRNG. | Two distinct key materials, never derived from key ID. |
| E02 | AES-256-GCM encrypt a 32-byte raw HMAC secret. | 12-byte IV, 48-byte `ciphertext\|\|tag` per ENVELOPE-V1. |
| E03 | Decrypt with matching DEK/IV/AAD. | Recovers exact 32 raw HMAC key bytes. |
| E04 | Flip one byte of ciphertext, keep old tag. | GCM tag fails, no plaintext returned. |
| E05 | Flip one byte of tag. | GCM tag fails, fail closed. |
| E06 | Alter envelope IV while keeping tag/ciphertext. | Authentication fails, secret unused. |
| E07 | Decrypt with a different DEK. | Authentication fails. |
| E08 | Pass different `clientId` in AAD. | Authentication fails; prevents swapping credentials between clients. |
| E09 | Pass different `keyId` in AAD. | Authentication fails; immutable mapping enforced. |
| E10 | Use staging audience instead of production. | AAD/KMS context mismatch; reject. |
| E11 | Use different canonical version in AAD. | Reject mismatch, never try multiple formats blindly. |
| E12 | Store plaintext DEK alongside DB ciphertext. | Security review blocks this architecture. |
| E13 | Store Base64(secret) and treat as encrypted. | Test/inspection detects directly recoverable secret. |
| E14 | Use raw HMAC secret as AES DEK. | Review catches cross-purpose key reuse. |
| E15 | Two AES encrypt operations reuse same `(DEK, IV)`. | Test/monitoring catches violation, block release. |
| E16 | KMS unwrap returns permission denied. | Fail closed + alert, never use default key. |
| E17 | KMS network timeout/outage. | Request never reaches business logic; may return 503 per policy. |
| E18 | KMS encrypt succeeds but DB insert fails. | Do not activate credential; safe cleanup/retry. |
| E19 | Ciphertext row has unknown envelope version. | Reject, never fall back to unapproved cipher/version. |
| E20 | Wrapped DEK and ciphertext swapped between two key records. | AAD/KMS context or GCM tag prevents acceptance. |
| E21 | Key record `clientId` mutated directly without re-encryption. | Reject mutation or AAD mismatch; owner must stay immutable. |
| E22 | Duplicate `keyId` during provisioning. | Unique constraint rejects; no overwrite. |
| E23 | Client ID from HTTP header differs from trusted registry. | Never used as AAD/principal; reject if policy forbids. |
| E24 | Secret provisioned but client has not verified provisioning. | Credential remains STAGED, never prematurely ACTIVE. |
| E25 | Key belongs to DISABLED client; envelope decrypts. | Reject even if secret is valid. |
| E26 | Key REVOKED while raw HMAC secret still decrypts. | Reject authentication, never create principal. |
| E27 | Key VERIFY_ONLY during grace period. | Verifiable per policy, not treated as ACTIVE for new issuance. |
| E28 | Client sends key ID v8 while computing MAC with secret v7. | Exact lookup v8; HMAC fails, no fallback to v7. |
| E29 | KEK rewrap succeeds, raw HMAC secret unchanged. | Client signatures still verify with the same key ID. |
| E30 | Only KEK rewrapped after raw HMAC secret leaked. | Incident test flags unresolved key compromise. |
| E31 | Rotate raw HMAC secret v7→v8. | New key ID + fresh secret, v7 revoked/expired per policy. |
| E32 | Re-encrypt same raw HMAC secret with new DEK. | New IV, new ciphertext; client-side MAC output unchanged. |
| E33 | Old KEK deleted before backup ciphertexts rewrapped. | Restore test fails; lifecycle blocks premature deletion. |
| E34 | Backup restored, yet KMS lacks matching KEK/context. | Fail closed; DR runbook documents key dependency. |
| E35 | Old snapshot restore reverts REVOKED key to ACTIVE. | Security state reconciled, revoked credential rejected. |
| E36 | Same request traverses HTTP/1.1 and HTTP/2 gateways. | Identical canonical bytes or reject rewrite; secret encryption independent. |
| E37 | Gateway decodes `%2F` to slash in raw path. | HMAC mismatch/reject, do not blame KMS. |
| E38 | JSON body reserialized after client signs. | Body digest/HMAC mismatch; at-rest decrypt still succeeded. |
| E39 | Timestamp modified in request while MAC omits that field. | Test catches protocol bug; timestamp must be signed. |
| E40 | Replay identical signed request within timestamp window. | Atomic nonce store blocks duplicate; encryption alone does not. |
| E41 | Nonce store times out while HMAC and decrypt both succeed. | Fail closed, no business execution. |
| E42 | Nonce TTL 300s with freshness `[-300,+30]`. | Test detects replay gap; TTL must be >= acceptance lifetime. |
| E43 | Multi-region nonce stores out of sync. | Test detects duplicate admission; consistency required. |
| E44 | Raw secret cache not invalidated after key revoke. | Reject; status/revision recheck/freshness policy enforced. |
| E45 | Attacker has read-only DB, no KMS Decrypt. | Cannot directly extract raw secret from ciphertext under threat model. |
| E46 | Attacker holds both DB and broad KMS Decrypt. | Threat model records breach; tighten least privilege/monitoring. |
| E47 | Attacker reads heap dump while verifier holds raw key. | Tests runtime hardening; never claim at-rest encryption protects RAM. |
| E48 | Raw shared secret accidentally logged during provisioning. | Secret scanning/log review catches it; rotate if leaked. |
| E49 | Client signs valid HMAC for out-of-grant tenant. | Authentication may pass, authorization DENIES. |
| E50 | One client credential shares raw secret with another client. | Security test catches cross-client impersonation risk. |
| E51 | AES-GCM decrypt error caught and returns 32 zero bytes. | Review/test blocks fallback; fail closed. |
| E52 | Same `keyId` points to different `secretRef` after revisionless cache update. | Detect record mismatch, refuse stale binding. |
| E53 | Secret manager grants decrypt without audience/env bounds. | IAM test denies cross-audience/cross-environment access. |
| E54 | High volume of MAC-invalid requests causes KMS quota exhaustion. | Rate limiting/quotas/admission control; never bypass auth. |
| E55 | Put mutable `keyStatus` in AAD then revoke key. | Test catches decrypt breakage; AAD uses immutable fields only. |
| E56 | Ciphertext length 31 bytes or IV length != 12. | Reject format before crypto; never use truncated plaintext. |
| E57 | Base64 signature decodes to 16 bytes while HMAC requires full 32. | Reject at transport; timing-safe compare full tag. |
| E58 | Two clients have similar keyIds differing only by case. | Exact lookup + stable binding, never normalize arbitrarily. |
| E59 | Gateway forwards unprotected `X-Verified-Principal`. | Strip/overwrite, trusted channel; backend enforces separate authz. |
| E60 | Independent Java/Go/Node interop fixture with same decrypted secret. | Canonical bytes/HMAC tag match; KMS/encryption leaves protocol intact. |

### 16.1 Golden Vectors Should Prove Both Layers

A comprehensive fixture should separate:

**A. Encryption-layer fixture:**

```text
envelopeVersion        = HMAC-SECRET-ENVELOPE/V1
binding.keyId          = kid_checkout_v7
binding.clientId       = cli_checkout_42
binding.audience       = payments-api/prod
binding.hmacAlgorithm  = HmacSHA256
binding.canonical      = HMAC-REQUEST/SECRET-ENC-V1
plaintextHmacSecret    = exact_test_only_32_bytes
plaintextDek           = exact_test_only_32_bytes
iv                     = exact_test_only_12_bytes
aad                    = exact_length_prefixed_utf8_tuple
ciphertextAndTag       = exact_AES256_GCM_test_vector
wrappedDek             = TEST_ONLY_KMS_or_mock_envelope
```

**B. HTTP-layer fixture:**

```text
keyId                  = kid_checkout_v7
method                 = POST
rawTarget              = /v1/tenants/t-42/payments?mode=instant
contentType            = application/json
timestamp              = 1767268800
nonce                  = 7d46b2dd65d618a32ba74de99da88d80
rawBody                = UTF8(exact_json_without_final_newline)
canonical              = 11_lines_UTF8_LF_without_final_LF
expectedRawMac         = HMAC_SHA256(plaintextHmacSecret, canonical)
signature              = standard_padded_base64(expectedRawMac)
verifiedClientId       = cli_checkout_42
authorization          = separately_evaluated_for_actual_resource
```

This is a **fixture structure**, not numerically computed vectors yet; a real test suite must populate **test-only** IV/DEK/secret along with independently computed ciphertext/tag, body digest, and expected HMAC. Never rely solely on calling `encrypt` then `decrypt` on the same class as complete proof of interoperability or storage security.

### 16.2 Negative Tests by Security Boundary

Assertions should verify **no side effects occur**:

```text
assert KMS_UNAVAILABLE -> NO_AUTHENTICATED_PRINCIPAL
assert AEAD_BAD_TAG -> NO_HMAC_VERIFICATION_WITH_FALLBACK_KEY
assert KEY_REVOKED -> NO_AUTHENTICATED_PRINCIPAL
assert BAD_HMAC -> NO_NONCE_RESERVATION
assert NONCE_REPLAY -> NO_BUSINESS_COMMIT
assert AUTHZ_DENY -> NO_RESOURCE_MUTATION
assert SECRET_ROTATED -> OLD_SECRET_NOT_ACCEPTED_AFTER_REVOKE
assert DB_RESTORE -> REVOKED_KEYS_STAY_REVOKED
```

Once assembled, also test concurrency, large body streaming, KMS throttling, stale caches, proxy rewrites, and failover. **The right key does not ensure valid business execution** if routing/authorization mismatches the signed resource.

## 17. Case Study: Database Stolen, KMS Misconfigured, and Ineffective Rotation

**Context:** A Java 17 payments API uses HMAC-SHA256. The ops team stores:

```text
hmac_keys:
   key_id, client_id, ciphertext_secret,
   base64_dek, gcm_iv, key_status
```

The DEK is `Base64`-encoded and stored directly in the DB beside the ciphertext. Ciphertext is encrypted with AES-GCM, yet developers **reused the same fixed IV** for every encryption under a reused DEK. KMS is used only to encrypt a backup copy, while the API verifier needs no KMS to decrypt the DB. Two clients of a tenant were issued **the exact same raw HMAC secret** to “save provisioning effort.”

After an incident, an attacker steals a DB dump. Ops immediately changes `kekRef` from KEK-v1 to KEK-v2 and declares secrets “rotated.” Yet the raw HMAC secrets on the clients **never changed**. At the same time, a gateway decodes HTTP/2 `:path` into a decoded URL, and the backend trusts a client-sendable `X-Verified-Client` header. The API accepts payment retries with new nonces while lacking an idempotency record.

### 17.1 Root-Cause Analysis

1. **Storing a Base64 DEK next to ciphertext offers zero protection.** The attacker Base64-decodes the raw AES DEK and decrypts the secret; this is a key-separation failure, not a Base64 library flaw.
2. **Fixed IV + reused DEK breaks the GCM uniqueness invariant.** Stop using that scheme immediately; prefer a dedicated DEK per encryption with fresh IVs, and re-evaluate all ciphertexts created under the broken scheme.
3. **KMS encrypting backups only does not protect DB dumps** when plaintext DEKs sit in the DB. Production requires wrapped DEKs with KMS decrypt policy, or an appropriate managed secret store.
4. **Two clients sharing one raw HMAC secret** cannot be distinguished by MAC generation capability. Client A can impersonate Client B if the server maps distinct key IDs to the same secret. Issue dedicated key material with immutable ownership.
5. **Changing a KEK reference does not rotate the raw HMAC secret.** An attacker who already obtained the secret can still sign; **revoke the old key IDs and issue new secrets** to clients.
6. **Gateway rewriting raw targets causes HMAC mismatches or route confusion.** Verify before rewriting, preserve signed bytes across trust boundaries, or version the canonical contract; never try multiple URL variants to make a MAC match.
7. **Self-asserted `X-Verified-Client` headers are untrusted.** The gateway must strip/overwrite them, and the backend must trust only authenticated context over a protected internal channel; authorization still checks the actual resource.
8. **A new nonce is not idempotency.** Two fresh retries can both charge a payment even though HMAC/time/nonce all pass. Require a signed idempotency key or server-side state with unique constraints/transactions/outbox/reconciliation per business rules.
9. **Overly broad or misconfigured KMS IAM** must separate provisioning, verifier, and rotation workers; DB operators should not have decrypt rights by default.
10. **Caches and backups must be audited:** after revocation, no replica may accept old keys via stale plaintext caches, and restores must never revive revoked keys.

### 17.2 Ordered Remediation Plan

```text
CONTAINMENT
  -> disable/revoke compromised HMAC credentials
  -> invalidate verifier caches and stop affected operations
  -> investigate DB access, KMS grants, logs, business side effects

KEY & IDENTITY RECOVERY
  -> generate independent new HMAC secret per client/key version
  -> allocate new never-reused keyIds
  -> deliver over authenticated secure provisioning channel
  -> enforce trusted keyId -> clientId/principal mapping

SECRET STORAGE FIX
  -> use KMS-managed wrapped DEK or managed secret manager
  -> AES-256-GCM with unique IV per DEK and stable trusted AAD
  -> migrate/validate encrypted records and backups
  -> remove plaintext DEK/secret copies from old stores

REQUEST PIPELINE
  -> strict HTTP ingress, raw canonical request
  -> exact key lookup, unwrap/decrypt, HMAC timing-safe verify
  -> timestamp + atomic nonce, key/client current
  -> actual-resource authorization + business idempotency

OPERATIONS
  -> least privilege KMS, revision/invalidation, audit
  -> DR/restore/rotation runbooks and test-only golden vectors
  -> alert on decrypt tag failure, access denied and replay
```

### 17.3 Self-Check Questions

1. How does **encrypting an HMAC secret at rest** differ from **signing an HTTP request with HMAC**?
2. Why does storing `Base64(secret)` in a database fail to satisfy encryption at rest?
3. What three roles do DEK, KEK, and raw HMAC key serve? Should they ever share bytes?
4. Is a `keyId` arriving in an HTTP header an authenticated client identity?
5. What fields does envelope encryption store beside the ciphertext?
6. If an attacker reads a DB dump without KMS decrypt access, what boundary protects the secret?
7. If an attacker compromises a JVM holding `kms:Decrypt`, does encryption at rest stop them from reading plaintext?
8. Why does AES-GCM require a unique IV per DEK and an authentication tag?
9. How does a GCM IV differ from the HTTP `X-HMAC-Nonce`?
10. What is AAD for, and why take `clientId`/`audience` from a trusted registry?
11. Why omit mutable `keyStatus` from AAD if it changes during rotation/revocation?
12. In Java 17, `AES/GCM/NoPadding` with a 128-bit tag encrypting a 32-byte secret yields how many ciphertext+tag bytes?
13. Does `AEADBadTagException` allow returning partial plaintext and continuing to compute HMAC?
14. Why does rewrapping a DEK under a new KEK **not** remediate a leaked raw HMAC secret?
15. Which values change when rotating an HMAC secret, and why never reuse key IDs?
16. When a client is DISABLED or key REVOKED, does a decrypted HMAC secret make a request valid?
17. Why do plaintext caches in the JVM need TTL/revision/invalidation while still carrying memory exposure?
18. Why must a KMS outage never be handled with a default secret or bypassing authentication?
19. When restoring a backup, how do you prevent a revoked key from coming back to life?
20. When an HTTP/2 gateway rewrites the URI, does encryption at rest help signatures match?
21. A client with a valid HMAC signs a request for an out-of-grant tenant; which control must deny it?
22. Can two requests with different nonces but the same payment intent cause a double charge?
23. Which tests prove ciphertext swapping between two client records is detected?
24. When using a non-exportable HSM MAC key, must the server receive raw HMAC secret bytes in the JVM?
25. If a KEK is permanently lost, what happens to wrapped DEKs and backups?
26. Why shouldn't DBA, verifier, and security admin share the same IAM principal?
27. Why should encryption golden vectors and HTTP HMAC golden vectors be tested separately?

**Takeaway:** **Secret encryption** protects **HMAC shared secrets at rest**, not replacing HTTP request signing/verification. A safe pattern uses **KMS/Vault/HSM**, separates **raw HMAC key – DEK – KEK**, encrypts the raw secret with **AES-256-GCM using a fresh IV and AAD bound to trusted immutable key/client/audience metadata**, and decrypts only inside an authorized trust boundary. **Rewrapping a KEK is not rotating an HMAC secret**: a leaked secret must be replaced with fresh material, a new key ID, and revocation of the old credential. During verification, the server still must exact-lookup the key ID, reconstruct the canonical request from actual HTTP, perform timing-safe full-tag comparison, verify timestamp/nonce, key/client status, and **authorization on the actual resource**; any decrypt/KMS/store failure must **fail closed**, never bypass.
