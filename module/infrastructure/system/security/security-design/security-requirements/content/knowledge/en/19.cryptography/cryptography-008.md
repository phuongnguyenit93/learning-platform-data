# Key Derivation

## 1. What Problem Does Key Derivation Need to Solve?

An application may need to generate an encryption key from a user's password, or derive multiple keys with different purposes from a managed root secret. Both scenarios are called **key derivation**, yet they have different input sources and security requirements.

A **Key Derivation Function**, abbreviated **KDF**, is a mechanism that generates key material from an input secret along with specified parameters. Outputs must fit the intended usage, while the entire process must preserve assumptions about entropy, context, and secret lifecycle.

In security requirements design, saying "hash the password to get a key" or "use HKDF" is insufficient. One must answer:

1. How is the input secret generated, and to what extent can an attacker guess it?
2. Is the goal to make password guessing expensive or to separate keys from a strong secret source?
3. What meaning do salt, cost parameters, and context carry in the chosen profile?
4. Is the output key used for exactly one role or reused across multiple purposes?
5. Which data must be retained to re-derive and recover data?
6. If the root secret is exposed, the password changes, or the profile changes, how does the system transition?

The target result is an implementable and verifiable contract, not just a library call yielding a byte array of sufficient length.

## 2. Two KDF Groups That Must Be Distinguished

| Input source | Main problem | Design direction |
| --- | --- | --- |
| Human-chosen password | Input may belong to a guessable set tested offline | Password-based KDF with appropriate salt and cost |
| High-entropy random secret | Need to normalize or split material across purposes | Protocol/profile-based KDF such as HKDF |
| Secret established via key exchange protocol | Need to turn shared secret into usable keys bound to context | Use KDF matching the exact chosen protocol spec |
| Public values like email, user ID, or timestamp | No input secret to protect | Cannot turn into a secret key merely with a public KDF |

A long string does not necessarily have high entropy. Base64 of a short password still carries that password's limits. A UUID or system-issued identifier must also not be assumed by default to be a key source with suitable cryptographic properties.

### Output Length Is Not Input Entropy

If a user picks a password from a small set, producing 32 bytes does not force an attacker to search all possibilities of a random 256-bit key. They can try candidate passwords and run the exact same derivation procedure.

Similarly, stretching a weak root key into multiple long keys does not create new secrets independent of the original source. Input entropy requirements must be placed ahead of output length requirements.

## 3. Minimal Threat Model

Suppose an application stores a password-unlocked document vault and another service derives purpose-specific keys from a root secret. The design team should analyze at least:

| Assumed attacker capability | Question to answer |
| --- | --- |
| Obtains ciphertext with salt and metadata | What is the offline password guessing cost under the evaluated model? |
| Alters KDF metadata | Can they force a weaker profile or trigger excessive resource consumption? |
| Obtains a child key | Can it be reused for another function or allow scope expansion? |
| Obtains the root secret | What is the scope of derivable keys and affected data? |
| Knows or chooses tenant ID/context | Can public values alter key usage authorization decisions? |
| Holds an old data copy | Which profiles and secrets still permit recovering it? |
| Triggers many concurrent derivation requests | Are memory, CPU, and queues pushed over budget? |

Do not merely describe "KDF resists brute force." For a password source, what needs measuring is cost per attempt and practical password limits. For a strong source, what needs verifying may primarily be context separation, root management, and implementation correctness.

## 4. Password-Based KDF: Increasing Guessing Cost Without Eliminating Guessing Risk

A password-based KDF takes a password and parameters to produce a derived value. Profiles must choose a suitable mechanism rather than using a single fast hash or iterating hashes under a custom formula.

PBKDF2 models password, salt, iteration count, PRF, and output length; these parameters are presented in [RFC 8018, section 5.2](https://www.rfc-editor.org/rfc/rfc8018#section-5.2). If PBKDF2 is chosen, PRF and parameters must be explicitly specified rather than relying on an unmonitored default.

Argon2 is a memory-hard function family. For a profile using Argon2id, variant, version, memory budget, pass count, parallelism, and output length must be specified. [RFC 9106](https://www.rfc-editor.org/rfc/rfc9106) describes the parameters and test vectors for this function family.

Do not pick a function solely because it exists in the current runtime. Nor pick an ultra-low cost merely so an endpoint runs quickly during single-user testing.

### Profiles Must Be Calibrated on the Real Environment

[OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) emphasizes balancing work factors with system capacity and evaluating costs on appropriate infrastructure. Parameter recommendations can change; projects must manage profiles and review cycles rather than copying an old number as an indefinite commitment.

In project design, calibration should state:

- The set of devices or servers that must be supported.
- Target latency for legitimate operations.
- Memory and CPU budget per operation.
- Concurrent operation count and behavior when queues are full.
- Request limits and online anti-abuse measures.
- Who is responsible for re-evaluating when infrastructure or threat models change.

There is no single optimal parameter set for every server, mobile phone, and in-browser client. A profile is accepted only when it satisfies both the chosen protection level and concrete operational conditions.

### Offline and Online Are Two Different Scenarios

Endpoint rate limiting helps reduce certain online attempts. It does not limit the hardware of someone who already obtained ciphertext and metadata and tests passwords offline.

If the encrypted format has a result-verification mechanism, an attacker can use that mechanism to tell whether a candidate password matches. KDFs increase the cost of that testing process, yet do not automatically make an easily guessed password secure.

If the system adds a separate server secret to the design, describe that secret's impact on access control, backups, recovery, and incidents. Do not call it a salt and assume properties identical to a public salt.

## 5. Salt, Context, and Nonce Do Not Share the Same Role

| Value | Role in design | What should not be confused |
| --- | --- | --- |
| Password | Secret that may need guessing slowdown | Not a random key merely because it was encoded |
| Root secret or IKM | Secret source for a profile-based KDF | Must not be replaced by a public identifier |
| Password-based KDF salt | Separates derivations, preventing computation reuse across differently salted records | Not a secret replacing the password |
| Salt in HKDF | Input to the Extract step per spec/profile | Do not apply all password-salt rules verbatim to every HKDF protocol |
| Context or info | Binds key to purpose and context | Does not create access permissions or secret entropy on its own |
| Encryption nonce/IV | Parameter of the encryption mechanism using the key | KDF salt does not automatically satisfy cipher nonce rules |
| Additional server secret | Separate secret component if the design uses one | Must not be stored and managed like public metadata |

For the project's password-based profile, specify how salts are generated using a suitable cryptographic random source, their length, and regeneration scope. Salts usually must be stored alongside metadata so keys can be re-derived; not needing to be secret does not make metadata integrity unimportant.

Do not use the same fixed salt across the entire user store just to simplify the database. Do not use user ID as a random substitute without profile basis. When creating a new independent encrypted object, salt generation rules must be enforced per the chosen contract.

In a protocol specifying a concrete HKDF salt or handling when salt is absent, implementations must follow that protocol. Do not alter parameters on one side and expect both parties to derive identical outputs.

## 6. HKDF and Its Limits

HKDF has two steps: Extract and Expand. Extract produces a PRK from IKM and salt; Expand produces output material based on PRK, info, and length. `info` supports context binding. HKDF is not designed to slow down password guessing; it does not increase the inherent entropy of its inputs. [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869) clearly describes this distinction.

Conceptual formulas:

```text
PRK = HKDF-Extract(salt, IKM)
OKM = HKDF-Expand(PRK, info, L)
```

`L` is the byte count of output material in this representation. With HKDF, output is bounded by hash size; profiles must enforce mechanism and library limits, not merely check `L > 0`.

Do not replace a password-based KDF with HKDF merely because HKDF produces keys of the right size. If a design starts from a password, a controlled password-based step may be required before splitting keys by purpose, and the entire composition must belong to a defined profile.

For secrets from key exchange, a KDF also does not authenticate peers or fix an insecure exchange protocol on its own. Public key and identity checks must belong to the chosen protocol and library.

## 7. Domain Separation: Splitting Keys by Clear Purpose

Suppose a service needs one key to protect content and another key for an independent MAC function. The exact same byte array should not be used directly for both merely because both accept that length.

An illustrative derivation schedule might be:

```text
Managed root secret
    → profile-permitted derivation step
        ├── context: document-encryption / suite-A / version-1
        └── context: event-authentication / suite-B / version-1
```

This is an example of purpose separation, not a requirement to stitch encryption and MAC yourself instead of using an appropriate AEAD primitive. Which keys actually need to exist must be decided by the architecture.

### Context Must Have an Unambiguous Structure

Example logical context:

```text
encode_fields(
    protocolVersion = 1,
    service = "document-service",
    purpose = "document-encryption",
    tenantRef = "tenant-demo-01",
    algorithmProfile = "approved-suite-A",
    outputLengthBytes = 32
)
```

`encode_fields` represents a defined and version-managed field encoding method. It is not advice to concatenate strings arbitrarily with a delimiter character.

Requirements must specify:

- Field names and order or a corresponding canonicalization format.
- Units, types, and length limits of each field.
- Handling of absent fields versus empty fields.
- How strings and numbers are represented.
- Which fields originate from authoritative state.
- How versions change without accidentally reusing the same context for another purpose.

Do not rely on "two JSON objects looking alike" if serialization is not fixed for cryptographic operations. Ordering, encoding, and normalization rules must yield identical bytes across interoperating implementations.

### Changing Length Is Not an Independent Purpose-Separation Mechanism

With HKDF-Expand keeping identical PRK and info, changing `L` can yield prefix-related outputs. Therefore, one should not take 16 bytes for purpose A and 32 bytes for purpose B with identical inputs and treat them as two independent domains.

Project specifications should use distinct purpose labels and include necessary attributes in context per the chosen derivation schedule. Key length is a profile parameter, not a replacement for usage labels.

## 8. Child Keys Do Not Automatically Create Authorization Boundaries

A multi-tenant system may derive keys by tenant ID. That does not mean anyone knowing a tenant ID is permitted to request the corresponding key.

The processing flow must check identity and resource permissions before deciding which context is permitted. Do not take a value from the request body as an authoritative source for root-secret usage permissions.

Example:

```text
Request from principal A
    → verify identity and resource permissions
    → determine tenant from authoritative state
    → select permitted profile and secret source
    → construct exact-purpose context
    → derive and use key within task scope
```

### The Root Determines Blast Radius

If the same root can generate keys for multiple tenants, compromising the root or overly broad root-usage permissions can affect multiple tenants. Distinct tenant labels aid context separation, yet do not turn a shared root into completely independent root secrets.

If requirements call for per-tenant revocation, deletion, or delegated administration, verify whether the key tree satisfies that goal. Separate key material boundaries or usage policies may be needed instead of merely adding tenant ID to context.

Similarly, do not use a single child key as both an encryption key and an unconstrained root for other tasks. Roles and further derivation scopes must be defined if the architecture genuinely requires a multi-level key tree.

## 9. Derivation Metadata Is Part of the Data Format

To read back a password-protected object, the application may need salt, profile ID, and related parameters. To derive from a managed root, it may need root version, context version, and profile catalog.

Illustrative metadata:

```json
{
  "formatVersion": 1,
  "kdfProfile": "vault-password-profile-3",
  "salt": "<encoded-random-salt>",
  "contextVersion": 1,
  "keyLengthBytes": 32,
  "encryptedPayload": "<encoded-authenticated-payload>"
}
```

This is a hypothetical format. Placeholders are not real cryptographic values. `kdfProfile` must map to a concrete parameter set managed and retained long enough for data reading needs.

### Do Not Trust Parameters Merely Because They Sit in an Application File

A tampered stored record could demand huge iteration counts, over-budget memory, or unreasonable output lengths. Structure, types, sizes, and policy bounds must be validated before running resource-intensive operations.

Conversely, letting callers arbitrarily choose low iteration counts or weak profiles can let the system create new data failing policy. Profiles for new writes and profiles permitted for reading legacy data should be managed separately.

If metadata is authenticated alongside ciphertext, that verification may happen only after deriving the key. Thus, pre-KDF bounds checks remain necessary; one cannot rely on an authentication step at the end to protect against all prior cost.

### Public Metadata Can Still Be Sensitive

Salts and purpose labels are usually non-secret, yet context can contain information about tenants, objects, or users. Include only necessary values in the format and examine where they will be stored or logged.

Do not stuff passwords, root secrets, or output keys into metadata for debugging or recovery convenience.

## 10. Password Contracts and Cross-Implementation Interoperability

A KDF operates on a deterministic input representation. Two programs receiving the same displayed string yet converting it to different bytes can produce different keys.

Requirements should explicitly state:

1. Whether input data is bytes or strings per interface.
2. Which encoding and Unicode rules the protocol selects.
3. Whether normalization occurs, and which version governs that behavior.
4. Whether NUL characters or invalid sequences are permitted per interface.
5. Whether length limits count characters, code units, or bytes.
6. No silent trimming, case folding, or truncation.

Do not start normalizing passwords after a library version upgrade if legacy behavior did not. Doing so can prevent users from unlocking data even when entering the password they always used.

In Java, APIs such as `PBEKeySpec` have rules regarding character arrays, internal copies, and `clearPassword()`. Details must be understood per [Java PBEKeySpec documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html), the PBE mechanism, and the chosen provider; do not assume all mechanisms always interpret characters identically.

API-shape integration example:

```text
PBEKeySpec(
    passwordCharacters,
    saltBytes,
    approvedIterationCount,
    outputKeyLengthBits
)
```

This is not a complete PBKDF2 configuration: PRF, provider, policy, and output usage are still needed. Also note that parameter names in bits on this interface differ from bytes in many other specifications and APIs. A 32-byte key corresponds to 256 bits, not 32 bits.

Standard test vectors and project-format-specific vectors help catch encoding, unit, and version bugs. Two programs both producing a 32-byte output do not prove they interoperate properly.

## 11. Two Illustrative Processing Flows

The pseudocode below describes responsibilities, not cryptographic implementations replacing approved libraries.

### 11.1. Creating a Password-Unlocked Vault

```text
createVault(identity, password, plaintext):
    authorizeVaultCreation(identity)
    profile = selectTrustedWriteProfile()
    validatePasswordInputAccordingToProfile(password, profile)
    salt = generateSaltAccordingToProfile(profile)

    derivedSecret = approvedPasswordKdf.derive(password, salt, profile)

    try:
        context = buildVersionedContextFromTrustedState(identity, profile)
        encryptionKey = derivePurposeKeyIfProfileRequires(derivedSecret, context)
        payload = approvedEncryption.encryptAndAuthenticate(
            encryptionKey,
            plaintext,
            authenticatedMetadata(profile, salt, context)
        )
        persistVersionedVault(profile, salt, context, payload)
    finally:
        releaseSensitiveMaterialAccordingToRuntimeCapabilities()
```

Profiles may choose to encrypt directly with an appropriate key or use the derived key to protect a random DEK. The two models affect password changes and the volume of data requiring re-encryption differently.

### 11.2. Deriving a Key from Root for a Service Operation

```text
usePurposeKey(identity, resourceRef, operation):
    resource = resolveAuthorizedResource(identity, resourceRef, operation)
    profile = selectTrustedServiceProfile(resource, operation)
    context = encodeApprovedContext(resource, operation, profile)

    rootCapability = obtainAuthorizedRootCapability(profile, resource)
    purposeKey = approvedKdf.derive(rootCapability, context, profile)

    try:
        performOnlyApprovedOperation(purposeKey, resource, operation)
    finally:
        releaseSensitiveMaterialAccordingToRuntimeCapabilities()
```

In a deployment, the root may be used through a service or hardware instead of bringing plaintext material into the application. Requirements must accurately reflect the chosen mechanism's capabilities rather than promising every KMS implements the same KDF type or identical interface.

In both flows, derivation failures must never cause the system to switch to a fixed key, truncated password, or weaker algorithm to continue processing.

## 12. Resource Management Is Part of KDF Requirements

A mechanism designed to consume CPU/memory intentionally also needs protection against system resource abuse.

For password-using profiles, the project should specify:

- Allowed set of profiles and parameter sets.
- Acceptable memory ceilings, pass/iteration counts, and output lengths on read.
- Input size limits and handling of malformed data.
- Concurrent operation counts, queue budgets, and overload rejection behavior.
- Rate-limiting policies or access conditions for online call paths.
- How latency is measured across supported devices.

Never let a metadata value request gigabyte allocations before validation. Nor automatically lower cost below policy when the server is busy; doing so alters the security properties of generated data.

If caching derived outputs to reduce latency, the cache holds sensitive material. Define scope, lifetime, access permissions, and effects when passwords or root usage permissions change.

KDF latency is not a caller authentication mechanism. A party already permitted to call an endpoint still needs appropriate limits; a slow request does not automatically become trustworthy.

## 13. Never Use Password Verifiers as Encryption Keys

Values stored to verify logins and keys used to unlock data serve different purposes. Never take the database password verifier directly as an encryption key out of reuse convenience.

If a party obtains the database verifier, such a design turns that stored value itself into data-unlocking material rather than still requiring the user's secret as originally intended.

If a product needs both password-based login and decryption, the architecture must clearly specify how purposes, corresponding salts/profiles, and secrets actually known to each component are separated. Do not stitch a login hash together with a cipher yourself and assume you have a secure password vault system.

Deriving different values from the same password by profile also does not erase risks from the password itself. If another path exposes a weaker verifier allowing password recovery, data using the same password may continue to be affected.

## 14. Password Changes, Profile Upgrades, and Recoverability

### Changing Passwords Is Not Just Editing Metadata

If data is encrypted directly with a key derived from the old password, a new password produces different material. One cannot merely overwrite salt or profile ID and expect old ciphertext to open automatically.

A model using a random DEK protected by a password-derived key may only need to rewrap the DEK instead of re-encrypting all data. However, this still requires authorization, output checks, consistency, and mid-failure recovery.

### Raising Parameters Requires Migration

When upgrading a password-based profile, determine when sufficient secrets exist to migrate data, which objects remain on old profiles, and how completion is tracked. For user-side encrypted vaults, the server may be unable to migrate automatically without the password or another designed recovery mechanism.

Do not infer from upgrading write configuration that old data has moved. Legacy read profiles need clear support timelines and policies, not an indefinite fallback branch accepting any weak parameter.

### Forgot Password and Account Reset

Resetting a login credential does not automatically recover keys the user no longer knows. If product requirements demand data recovery after forgetting a password, a separate recovery architecture with its own threat model and authorities is needed.

Recoverability may simultaneously introduce another principal capable of opening data. That is a design decision that must be stated honestly; one cannot promise both that nobody else can decrypt and that everything is always resettable with no secret dependencies.

## 15. Root Compromise, Revocation, and Limits of Deterministic Derivation

For a deterministic derivation schedule, keeping the same root secret and required inputs allows regenerating identical material per profile. That helps reproducibility, yet carries consequences for revocation and deletion.

### Changing a Label Does Not Fix Root Compromise

If an adversary already holds the root and profile, changing `version-1` to `version-2` in public context does not automatically produce a new secret beyond their reach. When a root is compromised, remediation must consider replacing the secret source and data protected under the old source.

Do not describe incrementing a version number as rotating secret material if the root did not change. Operational terminology must reflect the actual operation.

### Deleting Child Keys Does Not Guarantee Data Cannot Be Reopened

If the root and context still exist, deleting a child key copy in cache or database may not prevent re-derivation. A requirement to erase decryption capability must examine all secret sources and copies capable of regenerating that material.

If multiple objects share one root, do not assume an individual object can be destroyed by destroying the root without affecting other objects. Key structure must match the product's revocation and retention units.

### No Automatic Forward Secrecy

A design retaining a long-lived root alongside historical metadata can allow regenerating old keys if the root is compromised. Adding public dates or request IDs into context does not automatically create forward secrecy.

If the goal is limiting impact on historical data, an appropriate secret lifecycle design and separate evidence are required. Do not attribute that property to a KDF merely because output keys differ.

## 16. Protecting Key Material and Diagnostic Information

Passwords, roots, PRKs, and derived keys are all material needing protection matching their roles. Do not log inputs/outputs to compare two implementations in environments using real secrets.

Operational requirements should include:

- Do not store passwords or roots alongside ciphertext in directly usable form outside policy.
- Retain derived material only within task scope or approved caches.
- Do not include key-holding arrays or objects in error message contents.
- Protect heap dumps, crash dumps, traces, and support tools capable of capturing memory.
- Clean up copies per runtime capability without claiming every copy is erased if unsubstantiated.
- Record profile codes, versions, and outcomes without exposing secrets.

Public messages should suffice for clients to handle errors without revealing keys or internal details. Protected diagnostic channels must distinguish situations such as unsupported profile, out-of-bounds parameters, unavailable key source, and data failing verification.

Do not use the application returning a single generic message as proof that all leakage channels or cost issues are solved. Observability and resource limits must still be verified separately.

## 17. Verifiable Security Requirements Template

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| KDF-01 | Every derivation use case is classified by secret source and usage purpose | Inventory clearly specifying password-based, root-based, or protocol profile |
| KDF-02 | KDF, parameters, encoding, and lengths have a version-managed profile | Configurations and implementations map to the exact same rule set |
| KDF-03 | Password-based profiles have policy-chosen salts and costs benchmarked on supported environments | Calibration report, latency, and appropriate concurrency limits |
| KDF-04 | HKDF or fast hashes are never used as password-guessing slowdown mechanisms | Cross-check input sources and actual derivation paths |
| KDF-05 | Key usage purposes are separated by a clear derivation schedule | Inspect labels, contexts, key roles, and usage paths |
| KDF-06 | Context has unambiguous encoding and draws authoritative values from authoritative sources | Interop vectors and attempts to alter tenant/purpose from requests |
| KDF-07 | Metadata undergoes bounded parsing before resource-intensive operations | Testing memory, iterations, and lengths over thresholds without unbounded allocation |
| KDF-08 | New-write profiles and legacy read capabilities are managed separately without arbitrary downgrades | Testing weak profiles, unknown profiles, and legacy data migration |
| KDF-09 | Password changes, root changes, and profile upgrades have consistent data-transition plans | Pre/post-change reads, mid-flight failures, and backlog checks |
| KDF-10 | Roots and derived keys never exceed defined permission scopes, environments, or retention durations | Inspect call permissions, caches, log channels, and diagnostic data |
| KDF-11 | Revocation/deletion requirements account for regeneration from roots and copies | Key tree analysis, retention, and tests with synthetic material |
| KDF-12 | Correctness is cross-checked with appropriate vectors, not solely internal round-trips | Matching independent vectors and interop across required implementations |

Requirements are project examples. Profiles, entropy sources, resource thresholds, and owners must be populated with concrete decisions before serving as official gates.

## 18. Illustrative Acceptance Scenarios

### 18.1. Reproducing Outputs Accurately per Profile

```text
Given:
  A synthetic test vector with defined inputs and parameters.
  The implementation uses the corresponding profile.

When:
  Deriving per published encoding and units.

Then:
  Output matches the vector's expected value.
  Verified not solely by the same implementation that generated initial data.
  No real secrets recorded as evidence.
```

### 18.2. Purpose Separation

```text
Given:
  The same test root permitted for two purposes under an approved schedule.
  Two purpose contexts encoded per profile.

When:
  Deriving and using keys per purpose.

Then:
  Each operation uses the exact specified branch and key type.
  The same output is never reused directly for another role.
  Context structure is verified, not merely observing two different output strings.
```

### 18.3. Load-Inducing Metadata Parameters

```text
Given:
  A test data record with metadata exceeding policy limits.

When:
  The system attempts to open that record.

Then:
  The request is rejected in a controlled manner before over-budget KDF work.
  Parameters are never lowered automatically to continue as a success.
  Responses and logs contain no password, root, or output key.
```

### 18.4. Changing Password

```text
Given:
  A test vault protected under the current profile.
  An authorized user executes the password change flow.

When:
  Transitioning protection to the new password per design.

Then:
  Data still recovers accurately under the new context after completion.
  Consistent behavior if an error occurs mid-way.
  Never merely swap salt/profile metadata while ignoring data-protecting material.
```

### 18.5. Root Replaced After Incident

```text
Given:
  The old test root is treated as exposed in a drill scenario.
  A plan exists to replace the secret source and migrate data.

When:
  Executing the transition procedure in an authorized environment.

Then:
  A new label under the old root is never considered incident remediation complete.
  Reports distinguish new data, old data, and remaining related copies.
  Revocation/recovery objectives are evaluated against exact scope.
```

## 19. Verification Matrix to Prepare

| Verification group | What to confirm |
| --- | --- |
| Standard or independent vectors | Algorithm, parameters, and encoding are implemented accurately |
| Bits versus bytes | No wrong-sized keys due to unit confusion |
| Unicode passwords, whitespace, and special chars | No trimming, truncation, or representation changes outside contract |
| Fresh salts and stored salts | Allocated, stored, and reproduced accurately per profile |
| Purpose, tenant, algorithm, and version | Context separates domains properly and requests cannot self-authorize |
| Corrupted metadata or unknown profile | Bounded rejection; no fallback to fixed hashes/keys |
| Huge or overly weak parameters | Resource ceilings and write/read policies enforced |
| Many concurrent requests | CPU, memory, and queues stay within approved budgets |
| Password/root/profile changes | Data and metadata transition consistently with partial-failure handling |
| Backups and recovery environments | Retain required profiles, parameters, and authorized secrets to open data |
| Caches and logs | Do not expose or retain material beyond published scope |
| Revocation and deletion | Do not overlook regeneration capability from surviving secret sources |

An encrypt–decrypt test using the same KDF function can succeed even when both sides share an encoding bug. Thus, round-trips are useful evidence yet do not replace independent vectors and interoperability checks.

Two contexts producing two differing outputs also do not constitute full proof of key separation. Design, chosen algorithm, secret sources, and how implementations consume outputs must all be inspected.

## 20. Maintaining Requirements Across the Cryptographic Lifecycle

When adding a key usage purpose, the team must extend the derivation schedule under versioned rules rather than reusing an existing output. When swapping libraries or providers, maintain compatibility with data within its retention period.

When changing password policies or adjusting costs, distinguish new-write configurations from existing data. When planning revocation or deletion, inspect which secrets can still regenerate keys rather than looking solely at stored key objects.

Key derivation design meets its objective when secret sources match the mechanism, purposes are cleanly separated, parameters are controlled, and recoverability is described honestly. KDFs produce key material under chosen assumptions; entropy, usage permissions, root management, and data lifecycles must still be safeguarded by the entire design.
