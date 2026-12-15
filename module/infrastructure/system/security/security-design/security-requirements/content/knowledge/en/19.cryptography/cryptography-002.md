# Choosing Approved Algorithms

## 1. "Approved" Must Answer By Whom and For What

A requirement such as "use strong encryption algorithms" is insufficient for implementation or acceptance. It does not state whom the data must be protected from, whether confidentiality or authentication is needed, which mode the algorithm uses, where keys are created, or who has authority to accept that choice.

**Choosing approved algorithms** means selecting a cryptographic mechanism within the system's applicable policy, for the right purpose, with the right parameter set, and executed by an implementation that meets requirements. Approval is not merely seeing an algorithm name appear in a document or library.

At least four layers must be distinguished:

| Layer | Question to answer |
| --- | --- |
| Standards and policy basis | Which source authorizes this usage, and under which version? |
| Algorithm and profile | What are the specific algorithm, mode, parameters, format, and limits? |
| Implementation | Which library, provider, or module executes it, and in what configuration? |
| System decision | Who approves it for the data, environment, and lifecycle under consideration? |

For example, AES is a family of algorithms standardized in [FIPS 197](https://csrc.nist.gov/pubs/fips/197/final). That does not automatically make every call to `AES` in Java a secure storage design, nor does it prove the application meets a cryptographic module validation requirement.

In the security requirements design module, the output should be a traceable decision: which assets and threats lead to which profile, what usage constraints apply, and where acceptance evidence is generated.

## 2. Start from the Objective, Not the Algorithm Name

### 2.1. Each Purpose Requires an Appropriate Mechanism Type

| Need | Suitable mechanism type to evaluate | What should not be inferred |
| --- | --- | --- |
| Keep content confidential and detect tampering | Authenticated encryption, usually as AEAD | Having encryption means having integrity |
| Authenticate messages between parties sharing a secret | MAC under an approved profile | Unkeyed hashes always replace MACs |
| Verify signatures using a public key | Digital signatures and a key trust model | Every function named RSA is a complete signing mechanism |
| Check a digest from an already trusted source | Purpose-appropriate hash function | An attacker cannot alter both data and digest |
| Store password verification data | Appropriate password hashing or password-based KDF | One round of SHA-256 suffices because it has SHA in its name |
| Establish or derive keys | Approved key establishment protocols and KDFs | Any KDF turns every weak password into a strong key |
| Protect connections | Approved protocol and cryptographic configuration | Stitching encryption, MAC, and handshake yourself is simpler than using a protocol |

Base64, compression, or format conversion is not security encryption. An obfuscation layer may make data hard to read visually but does not provide the confidentiality expected from cryptography.

An unkeyed hash also does not authenticate origin when an attacker can alter both the data and the accompanying hash value. If the requirement is to detect tampering by a party lacking a key, an appropriate authentication mechanism and trust model must be chosen.

### 2.2. Define Protection Duration and Scope

Before selecting a profile, answer:

- How long must the data remain confidential?
- Can an attacker obtain a database copy, modify ciphertext, or control an application component?
- Does the content need to be read back, only verified, or shared among multiple parties?
- Does the data reside in a single tenant or across multiple tenants sharing infrastructure?
- Are there compatibility, hardware, module validation, or partner requirements?
- How do data volume, operation count, and recoverability affect keys and nonces?

Disk encryption, database encryption, and application-level field encryption have different protection boundaries. Choosing the same algorithm name does not make them protect against the same type of compromise. Where plaintext appears and which component has key usage permissions must be identified.

## 3. Defining the Approval Basis and Update Process

### 3.1. Standards Are Inputs to Decisions

A cryptographic policy may be based on standards bodies, contractual requirements, platform capabilities, and internal risk assessments. Records must clearly state the source, version, review date, and applicable scope.

Algorithm and key length transition guidance is an important document category because usage status can change by purpose and over time. For example, [NIST SP 800-131A Rev. 2](https://csrc.nist.gov/pubs/sp/800/131/a/r2/final) provides guidance on transitioning to stronger algorithms and keys. During actual approval, check document status, revisions, and update notices applicable at decision time; do not assume a version cited in a lesson is always the latest.

A draft, a final specification, and a notice of planned revision do not play the same role. Do not mark something "standardized" merely because a proposal was published for comment. Conversely, having a planned revision does not automatically mean every deployment under the current final version must immediately be deemed unusable.

### 3.2. Approval Must Be Purpose-Specific

An algorithm may be permitted for verifying legacy data but prohibited for new generation. A hash function may also be used within a different mechanism with different assumptions; do not lump all usages together just because they share a hash name.

For instance, an internal policy for new systems might disallow MD5 or SHA-1 for signatures and collision-resistance-dependent purposes while having a separate process to handle historical records. That must be a decision with clear purpose and status, not a string search that deletes all legacy references automatically.

Do not put custom-invented algorithms, modified variants, or unvetted primitive combinations into a profile merely because simple unit tests pass. Cryptographic properties are not proven by encrypting and decrypting back accurately.

### 3.3. Designate Someone Responsible for Maintaining the Catalog

An algorithm catalog needs an owner and a review mechanism when standards change, library vulnerabilities arise, partner requirements shift, or data lifecycles change. Approving once with no one receiving new advisories causes the catalog to become outdated rapidly.

A dedicated team may publish shared profiles; product teams remain responsible for applying the right profile to their data and processing paths. Having an organization-level list does not prove every service is using it correctly.

## 4. Approving a Complete Profile

### 4.1. An Algorithm Name Is Only the Starting Point

A profile should specify:

| Component | Examples of content to lock down |
| --- | --- |
| Purpose | Encrypting stored records; authenticating callbacks; signing artifacts |
| Primitive and construction | Specific AEAD, MAC, signature, or KDF |
| Algorithm and mode | Not merely generic AES or RSA |
| Key | Key type, length, generation source, permitted purposes |
| Parameters | Appropriate nonce/IV, tag, padding, curve, hash, or work factor |
| Usage limits | Per-message size, operation count, cryptoperiod, and error budget |
| Format | Envelope version, key ID, ciphertext, tag, and metadata |
| Authenticated context | How tenant, record, version, or purpose is bound |
| Implementation | Accepted provider/module, version, environment, and configuration |
| Error behavior | No weaker fallback; no releasing plaintext on authentication failure |
| Transition | How old data is read, new data is created, and retirement happens |

No single parameter set fits all types of cryptography. Required fields must follow the construction; for example, an AEAD nonce does not serve as a password hashing salt.

### 4.2. Example Storage Encryption Profile

Suppose the platform stores sensitive report notes. After assessment, the organization selects an illustrative profile:

```yaml
profileId: report-storage-aead-v1
purpose: authenticated_encryption_for_report_notes
status: encrypt_and_decrypt
algorithm: AES
mode: GCM
keyBits: 256
nonceBits: 96
tagBits: 128
maxPlaintextBytes: 1048576
keyPolicyRef: report-data-key-policy-v1
noncePolicyRef: gcm-nonce-allocation-policy-v1
usageLimitsRef: gcm-key-usage-budget-v1
contextEncodingRef: report-envelope-context-v1
providerPolicyRef: production-crypto-provider-policy-v1
onAuthenticationFailure: reject_without_plaintext
fallbackProfile: none
```

These values are choices for the example, not mandatory defaults for every application. AES-128, AES-192, and AES-256 all belong to the AES standard; choosing 256 bits here does not mean every use of AES-128 is weak or disallowed.

References like `noncePolicyRef`, `usageLimitsRef`, and `providerPolicyRef` must resolve to policies with concrete values before implementation. One cannot accept a profile whose critical dependencies are blank merely because the YAML above parses.

### 4.3. Mode and Authentication Must Match the Objective

AES-GCM is an authenticated encryption with associated data mechanism; GCM and GMAC modes are described in [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final). Choosing a mode is a separate decision from choosing the AES primitive.

Do not replace GCM with ECB or CBC merely because a provider does not support the chosen configuration. ECB does not satisfy this record-protection profile; CBC alone does not provide the same authentication property. If another construction is needed, it must have its own reviewed profile rather than arbitrarily bolting on a MAC.

Prioritizing authenticated encryption and avoiding custom cryptographic mechanism design are discussed in the [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html).

## 5. Keys, Nonces, and Associated Data Are Profile Conditions

### 5.1. Key Length Does Not Compensate for Bad Key Management

A 256-bit key hard-coded in a repository or stored alongside data with identical access permissions does not create the desired protection boundary. Similarly, a predictable 32-character string does not inherently possess 256 bits of entropy.

Requirements must link the profile to policies for key generation, storage, usage, rotation, and revocation. With a KMS/HSM or managed key store, key usage permissions must be controlled by service and purpose, not just application configuration read permissions.

Do not share one key across all roles such as data encryption, MAC, and token protection if the profile does not permit it. Separating purposes and contexts helps prevent a cryptographic capability in one place from being used to affect another protocol.

### 5.2. GCM Requires Non-Repeating Nonces Under the Same Key

A nonce is not a secret, yet uniqueness per key is a critical condition. Generating a 12-byte array that looks random does not by itself prove this condition at multi-instance, restart, and backup-restore scale.

A nonce policy must answer:

- Who generates or allocates the nonce, the application or a managed cryptographic service?
- Which nonce construction and corresponding usage limits apply?
- How do multiple instances sharing the same key coordinate?
- Do retries consume a new nonce or reuse an already completed operation?
- Can rollbacks, environment cloning, and restores repeat nonce generator state?
- When the budget is reached or uniqueness cannot be guaranteed, how does the system halt or rotate keys?

Do not use a bare timestamp, a reused ID, or an arbitrarily reset counter as proof. With random nonces, evaluate collision probability and total per-key limits; with structured nonces, prove allocation logic and durable state.

A test generating a few thousand unique nonces only catches certain implementation bugs. It does not prove collisions never occur or replace usage budget analysis.

### 5.3. AAD Binds Context, Does Not Replace Authorization

Associated data can bind ciphertext to a tenant, record, purpose, or envelope version. This helps detect moving a valid ciphertext from one context to another if the design enforces it properly.

AAD is authenticated but not encrypted by AEAD. Do not put secrets into it and assume they remain confidential. AAD encoding must clearly define bytes, ordering, and length; concatenating strings with an ambiguous delimiter can cause inconsistent interpretations.

When decrypting, the expected tenant and record must come from context already checked for permissions. If all AAD information is taken from the envelope itself without checking against the resource being read, the application may still accept a valid relocated ciphertext.

AAD also does not automatically prevent replay. If the business requires detecting old records being reintroduced, appropriate versioning or stateful mechanisms must be bound and verification specified.

## 6. Distinguishing Algorithms, Libraries, and Validated Modules

### 6.1. Having an Implementation Does Not Mean Having Approval

A JDK can provide many algorithms and modes, including mechanisms not within the product's policy. `getInstance()` succeeding only proves a matching implementation was found in that environment.

It is necessary to identify which provider is actually selected, which version, which configuration, and whether it changes when dependencies or runtimes are upgraded. Do not allow provider ordering to inadvertently cause production to use a different implementation from the verified environment if a specific provider is mandated.

Maintained libraries, standard primitives, and high-level APIs reduce errors, but do not by themselves prove the integration protects keys, nonces, metadata, and error paths properly.

### 6.2. FIPS Validation Is a Specifically Scoped Requirement

If the system has a requirement to use a validated cryptographic module, records must match the specific module, version, operating environment, security policy, operating mode, and appropriate certification status.

Do not infer from "this algorithm is AES," "the library supports FIPS," or "has algorithm certification" that "the entire application meets FIPS requirements." The [NIST Cryptographic Module Validation Program](https://csrc.nist.gov/projects/cryptographic-module-validation-program) evaluates modules; the [CMVP FAQ](https://csrc.nist.gov/projects/cryptographic-module-validation-program/faqs) also distinguishes algorithm validation steps within the module validation process.

Conformance claims must be based on actual evidence scope. An application self-running a known-answer test does not produce module certification. A validated module also does not by itself prove the product's overall authorization and data management design is correct.

Status and acceptance conditions can change over time. Records require scheduled status rechecks rather than keeping an old certificate number from years ago without reviewing applicable conditions.

## 7. Mapping Other Purposes to Dedicated Profiles

### 7.1. MAC and Hash

A MAC profile may choose HMAC-SHA-256 along with policies for keys, tag length, message format, and anti-replay. It must not use the same key as the encryption profile merely because both functions belong to the same service.

If authenticating a callback is needed, choosing HMAC alone is insufficient. It is necessary to specify which bytes are MACed, timestamps or business nonces, acceptance windows, and how signatures are compared. Two parties may compute valid HMACs over different representations and fail to integrate; an ambiguous representation can even cause semantic vulnerabilities.

For artifact digests, the trusted source of the digest or the signature covering it must be identified. A strong hash does not protect a file if an attacker can replace both the file and its accompanying public hash value without another binding.

### 7.2. Digital Signatures

A signature profile must specify algorithm family, parameters, hash where applicable, signature encoding type, key source, and verification key trust model. ECDSA on a specific curve or RSA-PSS with locked-down parameters are more complete decisions than the two labels "ECC" and "RSA."

Candidate examples for an organization to evaluate might be ECDSA P-256 with SHA-256 or RSA-PSS with finalized keys and parameters. They are not automatically approved just because they appear in an example. Standards, security level, recipient capability, and implementations must be checked. [FIPS 186-5, Digital Signature Standard](https://csrc.nist.gov/pubs/fips/186-5/final) is one standard reference on digital signatures.

Do not directly compare RSA bit counts with AES key bit counts to conclude which mechanism is stronger. Algorithm families have different attack models and security strength assessments.

A valid signature is only meaningful when the verification key matches the trusted identity or role, the message matches the right context, and conditions such as expiration, version, or anti-replay are handled. If an attacker submits both the public key and the signature, verifying with that same key does not authenticate them as an authorized subject.

### 7.3. Passwords Do Not Use Record-Encryption Profiles

Password verification data requires password hashing with appropriate salt and cost. A fast hash function like SHA-256 does not become a suitable choice simply by iterating an arbitrary number of times or concatenating a secret in a custom design.

Argon2id or an appropriate PBKDF2 profile may be considered depending on policy and applicable constraints. Parameter sets must be evaluated under expected authentication load, with DoS-limiting bounds and upgrade mechanisms when users log in or change passwords. See [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

A generally suitable choice for password hashing does not automatically meet every module validation requirement of a specific environment. Both the mechanism and implementation must be checked, rather than applying a blanket approval label to every product using the same algorithm name.

## 8. Managing Status for New Creation and Historical Data

A catalog with only an "allowed" column easily causes confusion. Operation purpose and lifecycle should be separated:

| Illustrative status | Create new ciphertext/signature | Read or verify old data |
| --- | --- | --- |
| Approved for new creation and use | Allowed within scope | Allowed per profile |
| Read/decrypt/verify historical only | No new creation allowed | Only within approved scope and timeframe |
| Pending transition | Only replacement profile creates new | Legacy path controlled for migration |
| Retired | Not allowed | Handled per finalized retention or recovery plan |
| Unrecognized or unapproved | Not allowed | Do not try a default algorithm automatically |

Status names may differ, but behavior must be clear. "Deprecated" must not be interpreted as "still use for new data if convenient." Nor should all old keys be destroyed automatically when policy requires reading historical data within a valid retention period.

A requirement may state:

> After the profile transition time, all new writes use profile B. Profile A may only decrypt identified historical records within permitted scope. The service must not fall back from B to A when encryption fails. Disabling read capability for A occurs only after transition and recovery conditions are accepted.

Timelines, data scope, and approvers must be specific in actual records. Do not leave an operational catalog relying only on memory that "this algorithm used to be used."

## 9. Envelope Formats and Preventing Out-of-Policy Algorithm Selection

### 9.1. Version Formats to Enable Transition

An illustrative envelope may contain:

```text
formatVersion
profileId
keyId
nonce
ciphertextAndTag
```

`profileId` references a server-controlled configuration. It is not an arbitrary JCA name passed directly into `Cipher.getInstance()`. `keyId` must also be restricted to permitted key domains and checked for permissions, rather than becoming an arbitrary KMS address or key source.

Metadata requires size limits, format rules, and appropriate authentication policies. When a profile or version is unrecognized, reject along the designed error path instead of trying every algorithm sequentially until one "decodes."

### 9.2. Do Not Let Untrusted Data Choose Strength

If a client can request `algorithm=AES/ECB/PKCS5Padding` or `tagBits=32`, an allowlist checking only the name AES is insufficient. Policy must apply to the effective profile and parameters.

Even envelopes already stored in the database can be tampered data in the threat model. Parse strictly, restrict options, and bind metadata with authentication according to the construction. Do not assume stored fields are inherently more trustworthy than network requests.

Conversely, profile names need not be hidden as secrets. Secrecy primarily resides in keys and elements designed to be secret. Disclosing standard algorithms must not compromise expected security properties.

## 10. Java Example: Explicit Transformation and Fixed Parameters

### 10.1. Avoid Relying on Default Modes

The following snippet does not adequately express the example's profile:

```java
Cipher cipher = Cipher.getInstance("AES");
```

Under Java APIs, when only the algorithm name is specified, mode and padding may use provider defaults. Do not rely on an unverified default to conclude the application uses GCM.

An excerpt explicitly expressing the approved choice:

```java
// Preconditions guaranteed by approved cryptographic infrastructure:
// - approvedProvider meets environment policy.
// - dataKey is an AES key of valid length, purpose, and allowed status.
// - reservedNonce is 12 bytes and never previously used with dataKey for encryption.
// - contextBytes follows the published AAD encoding.
// - plaintext is within the profile's size budget.

Cipher cipher = Cipher.getInstance(
        "AES/GCM/NoPadding", approvedProvider);

GCMParameterSpec parameters = new GCMParameterSpec(
        128, reservedNonce);

cipher.init(Cipher.ENCRYPT_MODE, dataKey, parameters);
cipher.updateAAD(contextBytes);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
```

The numbers 128 and 12 bytes express the tag and nonce of the illustrative profile, not in the same unit. This code does not allocate nonces, create keys, or verify the provider; preconditions are not considered satisfied merely because they are written in comments.

Do not call `getEncoded()` just to force-export a hardware-managed key if the design requires non-exportable keys. Metadata about key type and length must come from a trusted key manager source or environment-appropriate mechanism.

### 10.2. Release Plaintext Only After Successful Authentication

When decrypting AEAD, the tag must be verified and failures converted into errors, not empty data or fallback paths. In Java, `doFinal` performs tag verification and may throw `AEADBadTagException` on mismatch. The [Java SE 21 Cipher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html) documentation also states GCM's unique IV requirement and the order of supplying AAD.

Implementation requirements should state:

> Unauthenticated plaintext must not be passed to business parsers, returned in responses, persisted officially, or used to produce side effects. When authentication fails, the service must not try weaker modes or return partial decryption results.

For large data and streaming, use a construction or library supporting appropriate authentication semantics. Do not chain a `Cipher.update()` loop and assume every byte received before the tag is already trustworthy.

### 10.3. Provider Errors Are Not a Reason to Downgrade

If production lacks a transformation or the key manager is unavailable, the system must follow the designed error or recovery path. Do not switch to an arbitrary provider, CBC, plaintext, or a hard-coded fallback key so the operation continues succeeding.

If multiple providers are allowed, the list and switching conditions must be approved, compatibility-tested, and preserve the same profile. "Has fallback" must not mean "whatever the library supports."

## 11. Crypto Agility Is Controlled Transition Capability

Crypto agility is not a configuration field letting callers pick algorithms arbitrarily. It is the ability to change profiles, keys, or implementations through a process with clear versioning, evidence, and transition conditions.

A transition plan needs to answer:

- From what point do new writes use the new profile?
- Is old data migrated proactively or on read?
- How do we avoid partially re-encrypting and writing mismatched metadata?
- Which backups or historical records require keeping old keys?
- Can rolled-back code read new data or must it be blocked?
- When an old profile is deemed no longer acceptable, within what timeframe can it be disabled?

Do not lose data just to remove an algorithm name from source code. Readability, integrity, backup copies, and migration status must be verified before revoking or destroying keys under policy.

### Post-Quantum Transition Considerations

Data requiring long-term confidentiality should be considered in the algorithm roadmap, even before immediate application changes occur. Distinguish roles: [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) standardizes ML-KEM for establishing shared secrets; [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) standardizes ML-DSA and [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final) standardizes SLH-DSA for digital signatures.

A KEM is not a drop-in replacement for AES to encrypt entire reports. Parameter selection, protocol integration, hybrid models where applicable, and implementations require approved profiles along with interoperability evidence. Do not assemble new algorithms yourself simply because they have individual standards.

The goal at the requirements level is knowing where the system uses cryptography, which protection lifetimes matter, and how transitions can happen. Claiming "we have a PQC library" does not prove a deployed protocol has the desired properties.

## 12. Requirements Set Ready to Hand Off to the Implementation Team

| Code | Illustrative requirement | Expected acceptance evidence |
| --- | --- | --- |
| CRYPTO-ALG-01 | Every cryptographic operation must map to an approved profile by purpose and environment | Crypto inventory, effective configuration, and call paths |
| CRYPTO-ALG-02 | Unrecognized profiles or those disallowed for the current operation must be rejected | Unknown profile, deprecated, and new-creation-with-read-only-profile cases |
| CRYPTO-ALG-03 | Effective algorithms, modes, and parameters must belong to the profile | Provider verification, key metadata, nonce, tag, or corresponding parameters |
| CRYPTO-ALG-04 | Implementation or configuration errors must not cause out-of-policy downgrades | Removing provider or profile and observing the error path |
| CRYPTO-ALG-05 | Keys and nonces must satisfy linked policies, including multi-instance and recovery | Allocation design verification, usage budgets, restarts, and restores |
| CRYPTO-ALG-06 | Ciphertext authentication failure must not release plaintext or commit business state | Tampered ciphertext, tag, AAD cases and side-effect checks |
| CRYPTO-ALG-07 | Profile/key selection metadata must not expand permissions or algorithms | Out-of-scope key ID, wrong-purpose profile, and modified envelope cases |
| CRYPTO-ALG-08 | Profile transition paths and historical data verification must exist | Migration, policy-based rollback, and backup restore |
| CRYPTO-ALG-09 | Module validation requirements, if any, must be demonstrated on the deployed configuration | Certificate, security policy, environment, and mode matching |
| CRYPTO-ALG-10 | Catalog must have an owner, approval source, and update mechanism | Decision records, policy versions, and change history |

Algorithm requirements must accompany key and architecture requirements. Do not mark overall data protection complete merely because CRYPTO-ALG-03 has a proper transformation string in code.

## 13. Acceptance Plan: Prove Proper Use, Proper Rejection, and Recoverability

The cases below form a verification plan for the illustrative note-storage profile, not results already executed on a specific system.

| Case | Condition | Observed outcome required |
| --- | --- | --- |
| Valid profile | Key, nonce, AAD, and data conform to policy | Encrypts/decrypts properly and metadata stays consistent |
| Unknown profile | Substitute out-of-catalog `profileId` | Rejected; does not try a default algorithm |
| Wrong purpose | Use key/profile from another function | Cannot be used outside granted scope |
| Wrong parameters | Nonce, tag, or parameters violate profile | Rejected before releasing trusted results |
| Modified data | Alter one byte of ciphertext or tag | Authentication error; no plaintext released |
| Changed context | Alter expected tenant, record, or version | Does not accept ciphertext for wrong context |
| Out-of-scope key ID | Envelope selects another tenant's or purpose's key | Does not grant key usage from metadata |
| Missing provider | Environment lacks allowed implementation | No weaker fallback or plaintext |
| Read-only profile | Request new creation with legacy profile | Blocked while properly scoped historical read path follows policy |
| Multi-instance | Nodes share the same key | Nonce mechanism and aggregate budget match design |
| Restart/restore | Restore nonce generator state or deployment | No nonce reuse under the same key outside approved constructions |
| Budget exhausted | Reach key usage or size limit | Halt/rotate per policy; do not continue unbounded |
| Migration | Read old, write new, interrupt mid-transfer | No data loss or mismatched version writes |
| Backup | Restore data from different key eras | Retained portion remains readable per established permissions and lifecycle |

### 13.1. Round-Trip Is Not Enough

`decrypt(encrypt(data)) == data` proves only a functional property under test conditions. A mechanism using a fixed IV or unsuitable mode can also pass this case.

Negative testing, effective configuration checks, test vectors where appropriate, and evaluation of external conditions such as nonce uniqueness, key purpose, KMS permissions, and error paths are necessary. Implementation test vectors do not replace integration verification or module validation if that is a separate requirement.

### 13.2. Do Not Use String Scanning as Sole Evidence

Searching for `MD5`, `SHA1`, or `ECB` in source code can assist reviews, but does not fully reflect dynamic configuration, transitive libraries, KMS, or historical data. A string appearing in a rejection test differs from one used to produce live data.

Conversely, finding no dangerous strings does not prove the profile is right. Algorithms may be chosen via aliases, external configuration, or provider defaults. Evidence must tie to actual runtime execution paths and environments.

### 13.3. Evidence Must Cover Scope Without Containing Secrets

Records may store profile IDs, non-secret key versions per policy, provider/versions, releases, approved configurations, and test case results. Do not store sensitive plaintext, raw keys, or KMS credentials just to prove code called encryption.

Public error messages should follow a contract limiting unnecessary disclosure; detailed causes are logged where access permissions are appropriate. Do not claim the entire error path is constant-time simply because errors share the same message; if that property is needed, separate design and verification are required.

## 14. Exception Approval and Algorithm Incident Handling

A legacy system may not be able to migrate immediately due to partners or data formats. Exceptions must record purpose, data, scope, expiration, risk acceptor, compensating controls, and exit plan. Do not add an algorithm to a global allowlist just to solve an isolated integration.

When vulnerability advisories or policy changes occur, the cryptographic inventory must help locate affected services, purposes, providers, keys, and datasets. It must be clear how to disable new writes, switch profiles, rotate keys, and preserve recovery reads according to risk level.

Do not assume changing an algorithm always resolves key exposure. If a key was taken, prior data may have lost confidentiality; response plans must assess affected assets and scope, not merely change a transformation constant.

Conversely, rotating keys does not fix a construction using wrong nonces or lacking authentication if the flaw repeats with the new key. Design or implementation root causes must be fixed before considering the change complete.

## 15. A Concise Decision Record for Architecture

```text
Asset: report notes requiring confidentiality and tamper detection.
Threats: exposed storage backup, modified ciphertext, cross-tenant data transfer.

Selected profile:
  - AEAD per approved catalog for storage purpose.
  - Primitive, mode, key, nonce, tag, and limits clearly defined.
  - Provider/module and environment have matching evidence.

Constraints:
  - Keys managed and authorized by purpose.
  - Non-repeating nonces per profile construction and budget.
  - Context encoded consistently and authenticated with AAD where applicable.
  - No plaintext usage before authentication succeeds.
  - No out-of-policy downgrade on error.

Lifecycle:
  - Separate states for new writes, historical reads, and retirement.
  - Envelope versioning, migration, restore, and policy maintenance owner.

Verification:
  - Positive cases, modified ciphertext/tag/context, wrong key/purpose/profile.
  - Restarts, multi-instance, usage limits, and recovery.
  - Evidence of effective runtime configuration, not just algorithm names in code.
```

Choosing approved algorithms means picking the right mechanism for the objective, the right profile for the usage, and the right implementation for the environment. Only when decisions are linked to keys, parameters, lifecycles, and evidence can cryptographic requirements be implemented and verified rather than stopping at an algorithm name assumed to be strong.
