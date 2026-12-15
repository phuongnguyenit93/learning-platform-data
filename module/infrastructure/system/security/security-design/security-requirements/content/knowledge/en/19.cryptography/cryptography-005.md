# Authenticated Encryption

## 1. Why Is Confidentiality Encryption Alone Not Enough?

Suppose a system encrypts a record before storing it in a database. If the mechanism only protects confidentiality, someone able to modify the ciphertext can still alter the decrypted data without the application properly detecting it.

Requirements must address two questions:

1. Can someone without the key read the plaintext?
2. Does the application detect whether the encrypted data or related context has been altered?

Authenticated encryption combines confidentiality protection with keyed integrity checking and message authentication. AEAD, short for Authenticated Encryption with Associated Data, also allows authenticating a portion of unencrypted contextual data.

The AEAD interface model is described in [RFC 5116](https://www.rfc-editor.org/rfc/rfc5116.html).

In security requirements design, one should not simply write "encrypt with AES." Mode, parameters, nonce provisioning, context data, error handling, and key lifecycle must all be specified. A correct algorithm name cannot compensate for misuse.

### 1.1. Assets and Threat Scenarios

Assets that may need AEAD:

- Record or document contents stored outside trusted zones.
- Sensitive data fields within a record.
- Messages needing application-layer protection.
- Data in object storage or backups.
- An encrypted envelope transmitted between components.

Scenarios to consider:

| Scenario | Objective to achieve |
|---|---|
| Reading ciphertext from storage | Cannot recover plaintext without the key |
| Modifying part of ciphertext | Rejects tampered content |
| Moving ciphertext to another object | Does not decrypt as valid data in wrong context |
| Changing algorithm or version metadata | Does not cause out-of-policy downgrade |
| Restoring an older valid copy | Needs separate freshness control if business requires it |
| Key or nonce misused | Detected, bounded, and handled per design |

AEAD addresses part of this model. Items such as rollback, decryption authorization, and key management require additional controls.

### 1.2. "Authenticated" Does Not Mean User Authentication

A valid tag indicates the data matches the message generation operation under the key and corresponding inputs, within the security assumptions of the mechanism used.

It does not by itself prove:

- Who the API caller is.
- That the caller has permission to read the record.
- Which party among those sharing the key created the message.
- That the message is the latest version.
- That the internal data is valid from a business standpoint.

Because symmetric keys are used, parties capable of creating tags with the same key cannot be distinguished as in a digital signature model. Do not use AEAD as evidence of non-repudiation for individual identities.

## 2. Input and Output Model

An encryption operation can be described as:

```text
C = Encrypt(K, N, P, A)
```

And a decryption operation:

```text
Decrypt(K, N, C, A) → P or FAIL
```

| Symbol | Meaning | Must be kept secret? |
|---|---|---|
| K | Secret key | Yes |
| N | Nonce or IV per algorithm | Usually not; must satisfy usage rules |
| P | Plaintext | Per data classification |
| A | Additional authenticated data, or AAD | Not encrypted by AEAD |
| C | Encrypted output with authentication info per format | Can be stored or transmitted outside trusted zone per threat model |

The decryption interface yields only valid plaintext or failure, rather than treating unverified data as a usable result. This is an important property of the [authenticated decryption interface in RFC 5116 §2.2](https://www.rfc-editor.org/rfc/rfc5116.html#section-2.2).

### 2.1. Authentication Tag

An implementation may return ciphertext and tag separately, or combine them into a single output. Concrete envelope formats must be specified so components interpret them identically.

Do not arbitrarily truncate tags to save space if the system's cryptographic profile does not allow it. Tag length, data volume, and failed verification attempts relate to the authentication guarantee level.

An invalid tag must cause the operation to fail. Do not return "plausible-looking" plaintext, ignore errors, or try an unauthenticated mechanism to salvage data.

### 2.2. A Nonce Is Neither a Key Nor a Password Salt

Nonces are commonly stored alongside ciphertext for decryption. A public nonce does not by itself break confidentiality.

However, nonces have algorithm-specific usage requirements. For AES-GCM, not repeating nonces when encrypting with the same key is an essential condition.

Salt in password hashing has a different purpose and lifecycle. Do not use the two terms interchangeably or apply salt generation rules as if they automatically satisfy the nonce contract of every AEAD.

### 2.3. AAD Is Not Encrypted

If `tenantId`, record type, or a business label is put into AAD, those values are not kept confidential by AEAD.

AAD fits data that needs binding into integrity verification yet may exist in plaintext under policy. If context content itself is secret, choose a different representation or move the secret part into plaintext per design.

## 3. Choosing a Profile Instead of a Generic Name

A cryptographic profile is a set of parameters specified together.

Example hypothetical application profile:

```text
Purpose: encrypt a small data value at the application layer
Algorithm: AES-GCM
Key: AES 256-bit, managed by key component
Nonce: 96-bit, issued via controlled mechanism
Tag: 128-bit
AAD: context format version 1
Envelope: version 1, with size limits
Decryption: do not output plaintext prior to successful verification
```

This is an example for expressing requirements, not a configuration applicable to every environment.

GCM is an AEAD mode specified by NIST in [SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final). When a system must conform to a specific baseline or certification regime, the applicable document version, provider, deployment environment, and verification process must all be specified; selecting the name AES-GCM alone does not prove compliance.

### 3.1. Decisions to Record in the Profile

- Permitted algorithm and parameters.
- Key source and key usage scope.
- How nonces are generated and guaranteed across all instances.
- Appropriate limits on encryption count, data volume, and verification failures.
- Maximum sizes for plaintext, AAD, and envelope.
- How AAD is serialized.
- Ciphertext/tag format.
- Version and old-key management mechanism.
- Behavior when errors occur or the key component is unavailable.

Do not let callers arbitrarily choose mode, tag length, or algorithm from a string in the request.

### 3.2. Do Not Stitch Primitives Together to Replace AEAD

Encrypting with an arbitrary mode and appending a checksum does not automatically create secure authenticated encryption. An unkeyed hash can be recomputed by whoever alters the data.

Even combining encryption and MAC requires proper design regarding keys, operation order, encoding, and errors. For typical applications, use a maintained library's AEAD interface rather than building a new protocol from primitives.

## 4. Nonces: Requirements Across the Entire Key Lifecycle

### 4.1. Scope of Uniqueness Is the Actual Key

For AES-GCM, rules must be evaluated against the actual cryptographic key, not merely a `keyId` label.

If two aliases point to the same key material, switching aliases does not make a previously used nonce new. If two services share a key, they also share the same nonce usage domain.

A requirement can read:

> Every new encryption using the same AES-GCM key must be supplied a nonce by a mechanism guaranteeing no reuse outside approved risk limits. Control scope covers all instances, processes, deployment regions, and retry paths using that key.

For GCM, nonce reuse can break both confidentiality and authentication. Nonce guidance and usage constraints appear in [NIST SP 800-38D, section 8 and related appendices](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-38d.pdf).

### 4.2. Two Strategies Requiring Design

| Strategy | What must be proven |
|---|---|
| Stateful nonce allocator | No duplicates across concurrency, crashes, restarts, and restores |
| Nonce from cryptographic random source | Appropriate generator, evaluated usage budget, and collision risk |

An in-memory counter is insufficient if the key persists across process restarts. A timestamp also does not automatically create uniqueness when multiple requests or instances can share the same moment.

With random nonces, collision probability is nonzero. Specifications should not simply say "use SecureRandom so collisions are impossible." Per-key budgets and profile-appropriate key replacement strategies must be defined.

### 4.3. Backup and State Restoration

A system using a counter might back up both keys and nonce allocation state. If restored to an older counter while continuing to use the old key, previously issued values can be reissued.

Recovery requirements must address this scenario with a designed mechanism, such as:

- Not reusing already allocated nonce ranges.
- Assigning authoritative namespaces to instances.
- Maintaining rollback-resistant allocation state appropriately.
- Rotating to a new key when continued safety cannot be proven.

Options must be evaluated with the architecture, not by prepending an arbitrary prefix and considering the problem solved.

### 4.4. Retrying Does Not Mean Re-Encrypting with the Old Nonce

If ciphertext has already been generated validly yet saving to storage fails, two distinct behaviors are possible:

- Rewrite the exact envelope already generated, without running a new encryption operation.
- Run a new encryption operation, which must request a suitable nonce for the new run.

Do not call encryption again with the old nonce as a default retry behavior.

Decrypting a valid envelope again is not reusing a nonce for encryption. Replay and uniqueness are two different issues.

### 4.5. When a Nonce Cannot Be Issued

If the allocator fails, loses state, or hits limits, the system must stop new encryptions per policy.

Do not fall back to an all-zero nonce, current time, or a freshly reset counter. An availability error must not silently turn into a violation of the algorithm's security conditions.

## 5. AAD: Binding Data to Context

### 5.1. Preventing Ciphertext Transplantation to Another Object

Suppose two documents share the same data key. If ciphertext from document A is copied into document B's slot, decryption may still succeed if the application does not bind object context.

An AAD design may use:

```text
formatVersion
purpose
tenantId
objectId
fieldName
contentVersion
```

When reading document B, the service reconstructs expected AAD from trusted context B. Ciphertext created for A does not match that AAD.

Crucially, expected context must come from the object and permissions the service has established, rather than being copied straight from metadata self-declared by the party supplying the ciphertext.

### 5.2. Authenticating a Claim Does Not Prove the Claim Is Appropriate

An envelope can carry `tenantId` in its header and bind it into the tag. That only serves the intended goal if the service also checks `tenantId` against the tenant authorized in the request.

If the service always uses `tenantId` from the envelope to decrypt and return data to any caller, a valid tag does not prevent cross-tenant access.

Proper flow:

```text
Authenticate and check authorization
    → determine expected object/tenant
    → construct expected AAD
    → select permitted key
    → verify and decrypt
    → use plaintext
```

### 5.3. AAD Encoding Must Be Unambiguous

Unstructured string concatenation:

```text
tenantId + objectId
```

can allow different field tuples to produce the same byte string.

Designs need a deterministic format, such as fixed-length fields or encoding with clearly described lengths, types, and order. If JSON is used, appropriate canonicalization rules are required; do not assume all serializers always emit identical bytes.

RFC 5116 requires multi-component input construction to be unambiguous. This is why specifications must address bytes, charsets, ordering, and versions rather than just listing field names.

### 5.4. Choose Stable Attributes

If `title` is placed in AAD, changing the title may require regenerating ciphertext or having a designed transition mechanism.

Some attributes should remain stable across ciphertext lifetime; others need to change independently. Identify this upfront so operations does not end up removing AAD checks when data changes.

Putting a timestamp into AAD does not automatically make data expire. The system must still check time against a trusted clock and policy when expiration is a requirement.

## 6. Envelopes and Metadata Management

### 6.1. A Format Needs a Contract

A logical envelope may contain:

```json
{
  "version": 1,
  "profile": "document-aead-v1",
  "keyVersion": "managed-key-version",
  "nonce": "<encoded-bytes>",
  "ciphertextAndTag": "<encoded-bytes>"
}
```

This is a model example, not actual encrypted data.

Must specify:

- Mandatory fields.
- Encoding form, padding, and canonicalization rules if any.
- Maximum lengths before and after decoding.
- Permitted profiles and versions.
- How security-relevant metadata is bound.
- How expected AAD is constructed.
- Behavior for missing or extra fields per schema.

Base64 only represents bytes. It does not replace encryption, tags, or data origin authentication.

### 6.2. Metadata Is Not Trusted Merely Because It Parsed

`version` or `keyVersion` may need to be read first to select the processing path. Yet those values remain untrusted input until properly validated.

Do not allow `keyVersion` to be an arbitrary URL to a key service. Resolvers must only access key references within configured scope.

Do not allow `profile` to pick an unauthenticated legacy algorithm or a weaker tag configuration. Each version must map to a finite profile managed by the application.

### 6.3. Bind Metadata at the Right Layer

Information like format version, purpose, and data key identifier may need to be bound into AAD per profile.

If using envelope encryption where a DEK is wrapped by a KEK, distinguish:

- Content encrypted with the DEK.
- Authenticated metadata of the content.
- Wrapped DEK and wrapping-layer metadata.
- Fields permitted to change during rewrapping.

Do not mechanically put all mutable metadata into AAD. If you want to change the KEK while keeping data ciphertext unchanged, the format must support that while still protecting necessary bindings.

## 7. Java Example: AES-GCM Primitive with Allocated Nonce

The Java 17+ snippet below illustrates calling JCA. It receives nonces from a trusted allocator in an outer layer; it does not implement distributed uniqueness, key management, or authorization itself.

The illustrative profile uses a 12-byte nonce, 128-bit tag, and a small data limit.

```java
import java.security.GeneralSecurityException;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmPrimitive {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final int MAX_PLAINTEXT_BYTES = 1_048_576;
    private static final int MAX_AAD_BYTES = 4_096;

    private AesGcmPrimitive() {
    }

    // freshNonce has been allocated specifically for this encryption,
    // within the domain of the exact key material, not chosen by the request.
    public static byte[] encryptWithAllocatedNonce(
            SecretKey key,
            byte[] freshNonce,
            byte[] plaintext,
            byte[] aad
    ) throws GeneralSecurityException {
        Objects.requireNonNull(key, "key");
        requireNonce(freshNonce);
        requireLength(plaintext, MAX_PLAINTEXT_BYTES, "plaintext");
        requireLength(aad, MAX_AAD_BYTES, "aad");

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                key,
                new GCMParameterSpec(TAG_BITS, freshNonce)
        );
        cipher.updateAAD(aad);

        return cipher.doFinal(plaintext);
    }

    // expectedAad is constructed from verified application context.
    public static byte[] decrypt(
            SecretKey key,
            byte[] storedNonce,
            byte[] ciphertextAndTag,
            byte[] expectedAad
    ) throws GeneralSecurityException {
        Objects.requireNonNull(key, "key");
        requireNonce(storedNonce);
        requireLength(expectedAad, MAX_AAD_BYTES, "expectedAad");
        requireLength(
                ciphertextAndTag,
                MAX_PLAINTEXT_BYTES + TAG_BYTES,
                "ciphertextAndTag"
        );

        if (ciphertextAndTag.length < TAG_BYTES) {
            throw new IllegalArgumentException("Invalid encrypted value");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                key,
                new GCMParameterSpec(TAG_BITS, storedNonce)
        );
        cipher.updateAAD(expectedAad);

        // Return result only after doFinal succeeds.
        return cipher.doFinal(ciphertextAndTag);
    }

    private static void requireNonce(byte[] nonce) {
        Objects.requireNonNull(nonce, "nonce");

        if (nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid nonce length");
        }
    }

    private static void requireLength(
            byte[] value,
            int maximum,
            String name
    ) {
        Objects.requireNonNull(value, name);

        if (value.length > maximum) {
            throw new IllegalArgumentException("Invalid " + name + " length");
        }
    }
}
```

JCA describes transformations, `updateAAD` ordering, and tag attachment/checking in the [Cipher API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Cipher.html). The tag length parameter of [GCMParameterSpec](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html) is in bits, whereas the nonce buffer in the example is in bytes.

### 7.1. Contracts That the Code Does Not Prove on Its Own

- The key is generated or supplied per profile and permitted for this purpose.
- `freshNonce` is fresh within the key domain, even across multiple instances.
- AAD has deterministic encoding and proper context.
- Input arrays are not concurrently mutated by the caller during processing.
- Envelopes are persisted completely and atomically per storage requirements.
- The caller has been checked for permissions prior to decryption.
- Errors are translated into controlled responses without leaking data.
- Per-key budgets are tracked outside the primitive snippet.

Checking nonce length only verifies size, not uniqueness. Do not expose this function as a public API letting users supply arbitrary keys, nonces, and data to encrypt freely.

### 7.2. Tag Errors Must Block Plaintext Usage

When a tag is rejected, the provider may throw `AEADBadTagException` within JCA's exception hierarchy.

The application layer must not catch the error and then:

- Return a partially decrypted buffer.
- Strip the tag and retry with another mode.
- Use empty AAD to salvage data.
- Try every tenant or every key until a result appears.
- Mark data authentic just because decryption yielded seemingly valid JSON.

Distinguish configuration errors, key service errors, and data authentication errors for operations, without returning unnecessary sensitive details to callers.

### 7.3. Do Not Release Plaintext Before Verification

For small data, the example calls `doFinal` once and returns results only upon success.

For large files or streaming, do not assume every streaming API automatically provides the boundary "only use authenticated plaintext." Choose an appropriately designed streaming AEAD format or library.

If splitting into authenticated records, the design must also control ordering, file identifier, record position, and whole-data truncation. Do not simply encrypt each chunk independently and assume the file is complete and properly ordered.

## 8. Guarantees AEAD Does Not Provide Alone

### 8.1. Replay and Rollback

An old yet valid ciphertext can still pass tag verification.

If the business needs to prevent:

- Replacing a newer copy with an older copy.
- Re-executing an already processed command.
- Reading data after expiration time.
- Restoring old permission state.

then appropriate sequences, versions, expiries, or anti-replay states are required.

Simply adding `contentVersion` to AAD is insufficient if both the version and ciphertext can be rolled back together. A trusted source determining the current version under the threat model is needed.

### 8.2. Authorization

Someone may know an `objectId` and submit another person's valid envelope. The service must still authenticate and check tenant and object permissions.

Do not provide a general-purpose decryption endpoint for all callers merely because ciphertexts carry tags. The ability to invoke decrypt is a sensitive permission requiring restriction and auditing.

### 8.3. Decrypted Data

After successful verification, plaintext may still hold business-invalid data or content unsuitable for the output context.

If plaintext is HTML, a valid tag does not permit inserting it straight into the DOM. If it is a payment command, state and permission checks are still needed. Cryptographic integrity does not replace validation or output encoding.

### 8.4. Metadata and Length

AEAD does not by default hide plaintext length or all envelope attributes. Key references, nonces, AAD, and ciphertext sizes may reveal metadata depending on format.

If the threat model requires reducing length or identifier leakage, additional design is required. Do not claim "it is encrypted so storage knows nothing."

### 8.5. Key Compromise

If a key is stolen, protection of data under that key is impacted according to the attacker's capabilities. Tags do not protect against someone who already holds full ability to generate valid data with the key.

Key access controls, permission separation, usage monitoring, and response procedures are needed. Do not place keys next to ciphertext in the same configuration file sharing identical access permissions and consider the storage-read threat model solved.

## 9. Key Management and Migration

### 9.1. Separate Usage Purposes

A single key should not be used arbitrarily across encryption, MAC signing, or environments.

Designs must define scope:

- Production and test environments.
- Tenant or resource group if required.
- Data purpose.
- Profile version.
- Encrypt and decrypt permissions of each workload.

Separating keys reduces blast radius when one domain is compromised and makes nonce domains easier to manage, yet does not replace authorization.

### 9.2. Rotation Is Not Just Changing One Config Variable

Distinguish:

- New key used for new encryption.
- Old key permitted only to decrypt existing data.
- Data re-encrypted or DEK rewrapped.
- Point at which decryption with the old key stops being allowed.
- Backups and data retention periods.

Deleting keys before handling needed data and backups can cause the system to lose recoverability. Keeping old keys indefinitely without control can fail risk-reduction objectives.

### 9.3. Migration from Unauthenticated Formats

Do not automatically treat legacy data as valid merely because decryption succeeds. An older tagless mode does not provide the same integrity evidence.

A migration plan needs:

- Format distinction via controlled metadata.
- Restrictions on who and which paths can process legacy data.
- A way to assess origin and integrity of old data to the extent possible.
- Logging of conversion results and errors.
- No automatic legacy retry when a new-format tag fails.

If every AEAD error triggers a legacy fallback, someone tampering with the envelope can exploit the weaker path.

### 9.4. When the Key Service Is Unavailable

Choose clear behavior for encrypt and decrypt:

- Halt with a controlled error.
- Bounded retries by error type.
- Do not use default keys or test keys.
- Do not temporarily write plaintext to unprotected storage.
- Do not skip verification to increase availability.

Key caching choices, lifetimes, and in-memory access permissions must be evaluated separately. Primitive code snippets do not solve key infrastructure outages on their own.

## 10. Translating Decisions into Verifiable Requirements

### 10.1. Vague Statement

> Sensitive data must be encrypted securely.

This statement says nothing about integrity, nonces, AAD, or when plaintext may be used.

### 10.2. Profile Requirement

> Record content fields must be encrypted using the product's managed AEAD profile. The profile specifies algorithm, key size, nonce length, tag length, AAD format, and envelope. Callers must not select modes or reduce tag lengths via requests.

### 10.3. Nonce Requirement

> Every new encryption under the same key material must use a nonce provided by an authoritative nonce-issuing component per profile. The mechanism must handle concurrency, restarts, restores, and retries. When an appropriate nonce cannot be issued or key usage budgets are reached, the system must not create new ciphertexts with that key.

### 10.4. AAD Requirement

> Expected AAD must bind data to tenant, object, purpose, and version per the published schema. Context is reconstructed from verified permissions and resources, not solely from caller-supplied metadata. Encoding is versioned and unambiguous.

### 10.5. Decryption Requirement

> Plaintext must only be used or returned after verification succeeds. When an envelope is malformed, a tag is wrong, or context mismatches, no plaintext or business side effects based on unverified data are emitted.

### 10.6. Parser and Resource Requirement

> Envelope size limits are checked before expensive decoding or large memory allocations. Profiles, key references, and versions outside the allowlist are rejected. A single request must not trigger key-guessing sequences or fetch keys from arbitrary destinations.

### 10.7. Traceability Template

```text
ID: CRYPTO-AEAD-01
Assets:
    record content and context integrity
Risk:
    reading, altering, or transplanting ciphertext out of scope
Profile:
    managed data profile
Nonce:
    issued per key domain and designed lifecycle
AAD:
    tenant + object + purpose + version
Usage boundary:
    only after successful authenticated decryption
Evidence:
    round trip, data tampering, wrong context, restart, and rotation
Owners:
    data, application, and key platform teams
```

## 11. Risk and Evidence Matrix

| Risk | Control | Acceptance evidence |
|---|---|---|
| Reading ciphertext from storage | AEAD with protected key | No plaintext in out-of-scope storage |
| Altering ciphertext or tag | Verify before use | Altered data yields no valid results or side effects |
| Moving envelope to another object | Expected AAD from trusted context | Wrong tenant/object/purpose rejected |
| Nonce collision across instances | Suitable allocator or random budget | Verification of allocation design, limits, and concurrency |
| Counter rollback after restore | Nonce/key recovery policy | No re-encryption within already used nonce domain |
| Caller chooses weak algorithm | Profile allowlist | No downgrade via metadata |
| Bad tag triggers fallback | Do not rescue data via weak path | Errors remain in failed state |
| Replay of old valid copy | Separate freshness/rollback control | Old versions handled per policy |
| Successful decrypt with wrong permissions | Independent authorization | Out-of-scope caller receives no plaintext |
| Oversized input exhausts resources | Pre-parse/decode limits | No out-of-budget allocations or key service calls |

## 12. Verification Design

The scenarios in this section are criteria for implementations, not test results already run for a specific system.

### 12.1. Round Trip

With synthetic data:

```text
Decrypt(K, N, Encrypt(K, N, P, A), A) = P
```

Must cover empty plaintext if profile allows, binary data, contract-encoded Unicode, and boundary sizes.

Round-trip does not prove complete security. Two functions sharing a formatting bug can still recover data inside one program while failing the profile or interoperability with other components.

### 12.2. Input Modification

Check these cases:

| Modification | Expected result |
|---|---|
| Ciphertext modified | Authentication rejected |
| Tag modified or missing | Rejected; no plaintext released |
| Incorrect nonce | Data not accepted |
| Different AAD | Data not accepted |
| Different key used | Data not accepted |
| Different tenant/object context | Does not decrypt as authorized data |
| Invalid envelope version/profile | Rejected per policy |
| Out-of-scope key reference | Does not call arbitrary keys |
| Payload too large | Rejected before over-budget work |

Authentication guarantees carry probabilistic bounds per cryptographic mechanism; do not phrase them as a mathematical assertion that no forgery can ever exist. Operational criteria must match the chosen profile and usage limits.

### 12.3. Checking No Plaintext Before Failure

Do not check only exceptions. Observe:

- Response contains no plaintext.
- Output files are not published.
- No plaintext written to error logs.
- No business events emitted from unverified data.
- Business parsers do not consume partially decrypted buffers.
- Caches do not store unaccepted results.

This is evidence of the usage boundary, not merely of library calls.

### 12.4. Architectural Nonce Checks

Scenarios:

- Multiple threads request nonces concurrently.
- Multiple instances use the same key.
- Process crashes after issuing nonce but before saving ciphertext.
- Retry after a storage failure.
- Restart or restore from snapshot.
- Counter or quota reaches its limit.
- Alias changes while key material remains unchanged.
- Loss of nonce-issuing service.

Seeing no duplicates in a million random samples does not prove uniqueness for all uses. Evidence must include design, state domain, and budget in addition to behavioral tests.

### 12.5. Known-Answer and Interoperability

If primitive or provider verification against a profile is needed, published vectors with fixed test data may be used. Those fixed keys and nonces belong strictly to test suites and must not enter real encryption paths.

Verify envelope and AAD formats across services or languages, especially:

- Byte order.
- Charset.
- Number and version representations.
- Tag placement or concatenation method.
- Base64 variant.
- Canonicalization rules.

Do not resolve discrepancies by trying multiple encodings until one succeeds; fix the concrete byte contract.

### 12.6. Rotation and Recovery

Must verify:

- New data uses the expected key version.
- Old data remains decryptable within the allowed timeframe.
- Retired keys do not continue encrypting out of policy.
- Envelopes mid-migration are not written incompletely.
- Backups remain recoverable as committed.
- Restores do not roll back nonces and subsequently encrypt wrongly.
- Impact of key retirement is understood beforehand.

## 13. Observability, Incidents, and Common Mistakes

### 13.1. Observe Adequately Without Exposing Secrets

Can monitor:

- Encryption counts by profile and key version.
- Allocator state and nonce budget.
- Malformed envelope error counts.
- Data authentication failure counts.
- Key service or provider errors.
- Rotation and migration status.

Do not log key material, plaintext, or entire sensitive envelopes for debugging. Key references and AAD also require classification; do not assume they can always be public merely because they are unencrypted.

### 13.2. When Nonce Repetition Is Suspected

Halt or restrict new encryptions using the relevant key per procedure, determine usage domain, and assess affected data.

Do not simply change a random seed and keep treating old ciphertexts as completely safe. Violations can compromise guarantees under that key, so handle per cryptographic assessment and appropriate incident response.

### 13.3. When Tags Start Failing in Bulk

Causes can include data corruption, wrong AAD, wrong key version, migration bugs, or tampering.

Do not disable tag checks to restore availability. Classify errors using minimal metadata and check configuration, key, encoding, or storage changes.

### 13.4. Mistakes to Avoid

- Using AES without specifying mode and tag.
- Using a fixed nonce for all records.
- Using timestamps as proof of non-duplication.
- Managing nonces only per process while sharing keys system-wide.
- Letting AAD come solely from caller claims.
- Decrypting and using plaintext before tag verification.
- Using AEAD to replace authorization.
- Treating a valid tag as latest data.
- Automatically falling back to an unauthenticated format on error.
- Deleting keys before handling data and backups still needing them.
- Inventing a streaming format by concatenating chunks arbitrarily.
- Putting keys or plaintext into logs to troubleshoot errors.

## 14. Key Takeaways

Authenticated encryption combines confidentiality with message authentication; AEAD also binds unencrypted context into integrity verification.

Proper usage requires a complete profile, protected key sources, nonces meeting algorithm conditions, unambiguously encoded AAD, and a boundary prohibiting plaintext release prior to successful verification.

Security requirements must cover the full lifecycle: concurrency, restarts, retries, restores, rotation, and migration. Replay, authorization, post-decryption data, and metadata leakage still require separate design. A correct Cipher call is only one part of a system meeting those requirements.
