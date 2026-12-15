# Do Not Invent Custom Algorithms

## 1. Objective and Scope

In product development, "do not invent custom cryptographic algorithms" means never replacing analyzed and reliably implemented mechanisms with a transformation devised by the application team. This principle applies not only to a new encryption function, but also to stitching primitives yourself into a scheme or protocol with unvetted guarantees.

For example, using AES in a piece of code does not automatically prove the entire design is secure. Development teams can still get mode, nonces, tag checks, context binding, or key management wrong. A collection of good parts does not automatically form a good whole.

In the security requirements module, the goal is converting this principle into implementation constraints and acceptance evidence: which mechanisms are permitted, through which components they are invoked, which parameters must be preserved, which changes require review, and what happens when the mechanism is unavailable.

After this lesson, learners can:

- Distinguish algorithms, schemes, protocols, implementations, and deployment profiles.
- Recognize designs that "have encryption" yet lack basis for required security properties.
- Specify approved libraries and profiles instead of custom-invented algorithms.
- Define application responsibilities for keys, nonces, context, and data lifecycles.
- Write acceptance criteria going beyond encrypting and decrypting back successfully.

This lesson addresses systems protecting real data. Studying or implementing primitives yourself for learning can occur in experimental settings, yet learning outputs never automatically become mechanisms permitted in production.

## 2. Identifying Exactly What Is Being Designed

### 2.1. Five Layers to Distinguish

| Layer | Examples | Security question |
| --- | --- | --- |
| Primitive / base algorithm | Block cipher, hash, KDF, signature | Which properties does that mechanism provide, and under what assumptions? |
| Scheme or mode | AEAD, password hashing scheme | Do inputs, parameters, and combinations meet the objective? |
| Protocol | How parties exchange messages and confirm peers | Who is talking to whom, and how are ordering, freshness, and errors handled? |
| Implementation | Library, provider, or module executing calculations | Is it the right mechanism, still maintained, and suited to the deployment environment? |
| Application profile | Configuration of algorithm, keys, nonces, format, and context | Which exact conditions does the project use, and with what evidence? |

AES is a block cipher described in FIPS 197. Having a block cipher specification does not by itself provide a complete design for application document storage or message exchange. [NIST: FIPS 197](https://csrc.nist.gov/pubs/fips/197/final)

### 2.2. Both Ways of "Rolling Your Own" Create Risk

An obvious way is inventing transformations like string reversal, XORing with a fixed pattern then Base64-encoding, and calling it encryption.

A subtler way is picking standard components and assembling them yourself: building a custom handshake, designing custom sender proofs, appending a hash instead of an authentication tag, or handling errors along a branch leaking information.

In both cases, the application team may be taking on cryptographic analysis responsibilities that ordinary functional tests cannot verify.

### 2.3. What Applications Must Still Design

Applications must still choose data needing protection, authorized readers, processing locations, permitted profiles, and key operations. They must also design metadata storage structures, record versioning, and migration flows.

Those tasks are not prohibited by the principle. The boundary is that they must preserve the chosen mechanism's conditions and be evaluated under a threat model rather than adding an unsubstantiated cryptographic formula.

## 3. Why Functional Correctness Is Not Enough

### 3.1. Round-Trip Proves Only a Narrow Relationship

A test of the form:

```text
decrypt(encrypt(message)) == message
```

is useful for checking compatibility between two processing paths. It does not by itself prove someone lacking the key cannot read the data, cannot alter messages, or cannot replay an old message.

A completely reversible encoding also passes this test. Two functions sharing the same bug can match each other in tests yet fail interoperability with specifications or independent implementations.

### 3.2. Attackers Are Not Restricted to Normal Operations

A threat model may allow a party to read many ciphertexts, flip a byte, change metadata, move records across tenants, or replay a valid message. Those actions do not appear in tests that merely create and read one record.

Therefore, required properties and in-scope adversarial inputs must be defined. Ciphertext "looking random" or being visually unreadable cannot serve as security proof.

### 3.3. Hiding Formulas Does Not Replace Cryptographic Design

A system should never rely solely on outsiders not knowing how data is transformed. Source code, binaries, traffic, or storage formats can be analyzed or exposed over a product's lifecycle.

The protection model must hold when mechanisms and formats are known, while secrets designed to stay confidential remain within their protection boundaries. Hiding implementations can be an operational layer, not the sole basis for cryptographic security.

### 3.4. Local Code Reviews Do Not Equal Cryptographic Analysis

A reviewer can confirm code is clean, syntax-error-free, and calls the right APIs without being able to evaluate a new scheme. Analyzing a mechanism's properties requires knowledge, assumptions, and scope distinct from routine code review.

Accordingly, OWASP advises against custom cryptographic algorithms in applications and favors suitable mechanisms reliably implemented. [OWASP: Custom Algorithms](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html#custom-algorithms)

## 4. Start from Objectives, Not Algorithm Names

### 4.1. Objectives Cannot Substitute for One Another

| Objective | Question to ask | Examples of confusion |
| --- | --- | --- |
| Data confidentiality | Who must not read plaintext? | Using Base64 and calling it encryption |
| Data integrity/authentication | Are invalid modifications detected? | Encrypting without tamper-detection guarantees |
| Peer identification | Which peer are keys or evidence bound to? | Assuming knowing how to encrypt identifies the sender |
| Anti-replay | Are old valid messages still accepted? | Treating valid tags as proof of message freshness |
| Password verification | Does it increase offline guessing costs? | Single fast hash instead of password KDF |
| Authorization | Is the principal permitted this action on this resource? | Treating ability to decrypt as business permission |

A mechanism may satisfy multiple objectives, yet needs basis for each objective. Never assign extra properties merely because a mechanism carries names like "secure," "encrypted," or "signed."

### 4.2. Pick Suitable Schemes Instead of Assembling Protocols Yourself

If protecting a communication channel is needed, evaluate supported channel protocols rather than just encrypting bodies and designing all peer-confirmation and error steps yourself.

If hybrid encryption to a recipient's public key is needed, specifications like HPKE describe combining KEM, KDF, and AEAD. Selecting a scheme still requires examining application modes and objectives; do not assume every mode authenticates senders. [RFC 9180: Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html)

The examples above merely illustrate finding an analyzed construction for the right need. No single scheme name replaces overall system design.

### 4.3. Limits of AEAD Properties

AEAD combines confidentiality protection with integrity/authentication checks within the key and specified inputs. Associated data is authenticated but not encrypted. [RFC 5116: AEAD interface](https://www.rfc-editor.org/rfc/rfc5116.html#section-2)

Applications still must determine whom keys belong to, which context is bound, and whether anti-replay is needed. An unaltered old ciphertext can still pass cryptographic checks when resubmitted.

Additional properties like nonce-misuse resistance should not be assumed for every AEAD. RFC 9771 distinguishes these properties to avoid assigning identical guarantees to every algorithm labeled AEAD. [RFC 9771: Properties of AEAD Algorithms](https://www.rfc-editor.org/rfc/rfc9771.html)

## 5. Use Standard Mechanisms While Preserving Usage Conditions

### 5.1. Specify Complete Schemes and Parameters

A requirement to "use AES" lacks mode, parameters, key management, and error handling. A profile should specify the data protection operation used, policy key length, nonce/tag, format, and data limits.

If choosing an AEAD like AES-GCM, do not replace authentication tags with hashes, truncate tags arbitrarily, or skip tag checks to tolerate corrupted data. Preserve the profile's exact interfaces and conditions.

### 5.2. Keys Must Come from the Right Source and Purpose

Never use a source-code constant or a caller-supplied value in place of product keys. Key usage permissions, key states, purposes, and versions must reside in the key management contract.

Using standard libraries does not automatically fix key exposure or overly broad decryption permissions. If a service accepts any key ID from requests and decrypts for any caller, authorization flaws persist even if cryptographic math is right.

### 5.3. Nonce Is an Architectural Condition

With GCM, never reuse nonces/IVs across different encryptions under the same key. The JDK also notes the requirement for distinct IVs when reusing keys for GCM encryption. [Java SE 21: Cipher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html)

A nonce length check verifies only shape, not uniqueness. Account for multiple instances, restarts, backup restores, and key usage limits per the approved nonce design.

Do not rely solely on system time or a per-process local counter reset on restart and assume collisions are impossible. Nonce allocation schemes must meet the profile across the entire key-sharing scope.

### 5.4. Bind Context When Required

Suppose records belonging to tenants A and B use the same encryption method. If the threat model includes moving ciphertext between records, the application may need to bind tenant, resource ID, data type, or format version using suitable associated data.

Context bytes must be built from verified information and unambiguous serialization. Never concatenate strings arbitrarily so different field triples yield identical byte strings.

Context used for verification must also never be copied verbatim from sender-declared metadata if the goal is confirming the record belongs to the resource the caller may access. The application needs its own trusted expected values.

### 5.5. Use Only Authenticated Plaintext

Decryption paths must preserve scheme conditions: unauthenticated data must never become business outputs. With multi-part or streaming processing, never release unauthenticated plaintext to other components merely because some bytes decoded.

Tag errors, wrong keys, or wrong contexts must never turn into a "try treating input as plaintext" branch. That fallback can destroy the very objective encryption was added to protect.

## 6. Specifying Security Requirements

### 6.1. Foundational Requirement

```text
REQ-CRYPTO-DESIGN-01 — Approved Cryptographic Mechanisms

Every cryptographic function protecting product data must use a scheme/profile
evaluated for the corresponding objective and threat model, through an approved
implementation remaining within the system's maintenance scope.

Do not use custom-invented algorithms, primitive modifications, or new cryptographic
combinations assembled by the application team instead of this mechanism in product paths.

Integration code must preserve profile conditions on keys, nonces, parameters,
context, authentication checks, and usage limits. Errors must never create
protection-bypassing branches or switch automatically to out-of-policy mechanisms.
```

### 6.2. Evidence-Generating Requirements

| Code | Requirement content | Acceptance evidence |
| --- | --- | --- |
| REQ-CRYPTO-DESIGN-02 | Each use case must state required properties and the scheme meeting those properties | Threat model and design decision |
| REQ-CRYPTO-DESIGN-03 | Algorithms/profiles are chosen from a finite registry controlled by the system | Registry and implementation selection flow |
| REQ-CRYPTO-DESIGN-04 | Security-affecting parameters must be explicitly recorded and versioned | Profiles, metadata, and effective configurations |
| REQ-CRYPTO-DESIGN-05 | Key sources, usage permissions, and nonces must satisfy profiles across the full topology | Key management, nonce allocation, and concurrency scenarios |
| REQ-CRYPTO-DESIGN-06 | Unauthenticated data must never be emitted as valid plaintext | Tampered ciphertext, tag, or context cases |
| REQ-CRYPTO-DESIGN-07 | Properties not provided by the scheme must have separate mechanisms if the use case requires | Decisions on replay, peer identity, and authorization |
| REQ-CRYPTO-DESIGN-08 | Changing algorithms, libraries, providers, or formats must be evaluated across change scope | Change records and compatibility results |
| REQ-CRYPTO-DESIGN-09 | No automatic fallback to plaintext or weak out-of-policy profiles | Error flows and missing-capability cases |

These requirements do not force product teams to re-prove the security of a standard primitive. They require using the chosen mechanism properly and providing evidence for the integration responsibilities the system actually holds.

## 7. Java Example: Calling an Implementation Instead of Writing an Algorithm

### 7.1. Illustrative Profile

The example picks a fixed AES-GCM profile, 12-byte nonce, 128-bit authentication tag, and max 1 MiB plaintext per call. Numbers are choices of the illustrative profile, not thresholds applicable to every product.

Keys must be obtained from a key management component with proper permissions and purposes. Nonces for each encryption must come from a mechanism satisfying profile requirements across the entire key-sharing scope; the class below checks only length, without guaranteeing uniqueness.

```java
import java.security.GeneralSecurityException;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AeadLibraryExample {

    private static final String TRANSFORMATION = "AES/GCM/NoPadding";
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final int MAX_PLAINTEXT_BYTES = 1_048_576;

    private AeadLibraryExample() {
    }

    public static byte[] seal(
            SecretKey key,
            byte[] uniqueNonce,
            byte[] context,
            byte[] plaintext) throws GeneralSecurityException {

        Objects.requireNonNull(plaintext, "plaintext");
        if (plaintext.length > MAX_PLAINTEXT_BYTES) {
            throw new GeneralSecurityException("Input exceeds profile limit");
        }

        return run(Cipher.ENCRYPT_MODE, key, uniqueNonce, context, plaintext);
    }

    public static byte[] open(
            SecretKey key,
            byte[] nonce,
            byte[] expectedContext,
            byte[] ciphertextAndTag) throws GeneralSecurityException {

        Objects.requireNonNull(ciphertextAndTag, "ciphertextAndTag");
        if (ciphertextAndTag.length < TAG_BYTES
                || ciphertextAndTag.length
                        > MAX_PLAINTEXT_BYTES + TAG_BYTES) {
            throw new GeneralSecurityException("Invalid envelope size");
        }

        return run(
                Cipher.DECRYPT_MODE,
                key,
                nonce,
                expectedContext,
                ciphertextAndTag);
    }

    private static byte[] run(
            int mode,
            SecretKey key,
            byte[] nonce,
            byte[] context,
            byte[] input) throws GeneralSecurityException {

        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(nonce, "nonce");
        Objects.requireNonNull(context, "context");

        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid nonce size");
        }

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(mode, key, new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(context);
        return cipher.doFinal(input);
    }
}
```

`GCMParameterSpec` accepts tag length in bits and IV/nonce as a byte array. The code does not compute tags manually, implement AES itself, or alter GCM structure. [Java SE 21: GCMParameterSpec](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html)

### 7.2. Constraints Reflected in the Code

Transformation is chosen by profile constant, not taken from a caller-sent `algorithm` field. Input and nonce sizes are checked prior to performing operations.

AAD is supplied before processing data. With the JDK's GCM API, encryption output carries the tag for the decryption path to verify; applications need not create an extra replacement hash. [Java SE 21: Cipher, AEAD](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html)

`open` returns data only if `doFinal` completes. When the authentication tag cannot be verified, AEAD APIs may throw `AEADBadTagException`; the integration layer must handle it as rejected data, not turn it into valid plaintext. [Java SE 21: AEADBadTagException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/AEADBadTagException.html)

### 7.3. What the Code Does Not Prove

The illustrative class does not authorize key usage, generate nonces, or persist key IDs or envelopes. Nor does it provide sender authentication, anti-replay, auditing, or migration.

If callers pass the same nonce across two encryptions with the same key, the code may still run while the design violates a critical condition. This is why integration flows must be verified, rather than merely reading algorithm names and array lengths.

`expectedContext` must come from an application-verified context following profile serialization. If taken from self-declared data without checking, the application may still accept a record moved out of scope even though its tag is valid.

`NoPadding` in this transformation is not a directive to skip tag checks. Never add padding yourself or swap modes to "fix" undecryptable data; keep the exact profile and identify the root cause.

### 7.4. Do Not Use a Wrapper as Evidence Replacing the Whole Design

A centralized wrapper can reduce places choosing algorithms freely and unify error handling. However, the wrapper calling the right library is only part of the evidence.

Applications must prove the inputs the wrapper depends on actually satisfy the contract: right key, suitable nonce, exact context, and authorized caller. Libraries cannot infer business conditions they know nothing about.

## 8. Application Formats and Boundaries with Homegrown Schemes

### 8.1. A Data Envelope May Be Needed

A document storage system may need metadata such as:

```text
profileId
formatVersion
keyId
nonce
ciphertextAndTag
```

Storing these fields does not automatically mean inventing an algorithm. What needs evaluation is each field's meaning, key selection, metadata binding, and whether parser bounds preserve the scheme's guarantees.

If a format or protocol already fits the use case, evaluate using its implementation instead of inventing another hard-to-interoperate format. If a custom application envelope is needed, keep it in an encapsulation and versioning role without adding unvetted cryptographic transformations.

### 8.2. Do Not Let Envelopes Dictate Protection Levels

A `profileId` field in data helps select a known profile, not license to request any algorithm the provider supports. Registries must restrict which profiles may write new data, which may only read during transitions, and which are rejected.

Never pass strings straight from envelopes into an API like `Cipher.getInstance` and assume the provider will decide whether a mechanism suits the product. Ability to run an algorithm does not mean that algorithm is permitted for this use case.

### 8.3. Reconcile Metadata Against Expected Context

Key IDs must resolve within the key scope permitted to the service and caller. Resource IDs or tenants in metadata must be checked against business requests rather than creating read permissions themselves.

If version or document type participates in deciding how plaintext is interpreted, define how those details are protected in the profile. A field affecting semantics should not be treated as harmless merely because it sits outside ciphertext.

### 8.4. Anti-Replay Is a Separate Requirement

A valid tag proves cryptographic conditions of the input tuple, not that the message was never processed before. If single execution is required, mechanisms like message IDs and appropriately designed processed states are needed.

Timestamps also do not automatically stop replays within the valid window. Freshness conditions, state storage, and cross-instance consistency must be specified separately rather than adding a time field and claiming the protocol is replay-proof.

## 9. Process for Selecting and Changing Mechanisms

### 9.1. Minimal Decision Record

A cryptographic decision should answer:

1. Which data and actors lie within the threat model?
2. Is confidentiality, integrity, peer identification, anti-replay, or another property needed?
3. Which scheme/profile provides the needed properties and under what conditions?
4. Which implementation, version, and provider are used?
5. Who controls keys, nonces, parameters, and context?
6. How are malformed data, unavailable mechanisms, and old versions handled?
7. What evidence confirms the system's implementation and integration?

Do not replace the record with a sentence like "used strong algorithms." Unanswered fields are usually where application teams accidentally invent missing pieces themselves.

### 9.2. Libraries Need Clear Sources and Lifecycles

Specify dependency sources, deployed versions, update capability, and used API scope. Snippets copied from blog posts, code generators, or unmaintained repositories do not automatically become implementations with suitable evidence.

If implementations have provider, hardware, or environmental constraints, deployment profiles must record them accurately. Never infer all builds share identical properties merely because algorithm names match.

Never patch cryptographic core library code to fix compatibility bugs or speed things up without re-evaluating the change. If the problem lies in encoding, key IDs, or data formats, fix it at that exact boundary.

### 9.3. Crypto Agility Is Not Automatically Accepting All Algorithms

Agility is the ability to transition in a controlled manner when policies change, not opening a field letting callers pick any mechanism. New-write sets and old-read sets must be managed independently.

Transition plans must define how profiles are identified, old data read, new data created, old key usage retained or retired, and verified post-migration.

When a mechanism is no longer allowed, decryption failures must never trigger a branch trying weaker profiles sequentially. Compatibility must rely on validated metadata and policy, not "whichever decodes works."

### 9.4. If No Suitable Mechanism Exists Yet

Narrow or clarify requirements, evaluate existing schemes, revisit architecture, and seek specialist review for missing pieces. Never fill gaps with a custom formula accompanied only by a warning comment.

Research activities may serve different goals, yet must stay isolated from product data-protection paths. Conditions for promoting research results into deployment must be established separately; application-team functional tests do not grant those conditions.

## 10. Acceptance Matrix

### 10.1. Verifying Properties Rather Than Just Round-Trips

| Scenario | Expectation per sample profile | Evidence |
| --- | --- | --- |
| Valid data, right key and context | Recovers exact plaintext | Compatibility results and profile |
| Tampered ciphertext or tag | Does not return valid plaintext | Authentication error and no business effects from that data |
| Wrong key or expected context | Data rejected | Verification outcomes and key usage scope |
| Wrong nonce size or oversized data | Rejected per limits before needless computation | Validation branch and resource consumption |
| Multi-instance encryption path | Preserves per-key nonce rules and usage limits | Allocation design, races, restarts, and recovery |
| Unknown or disallowed profile | Never auto-selects another transformation | Registry and error flow |
| Provider or key service failure | Never saves plaintext or lowers protection to proceed | Data impact and error responses |
| Moving record to another tenant/resource | Blocked when use case requires scope binding | Expected context and authorization |
| Resending valid message | Follows separate replay policy strictly | Business state, not just tag |
| Old data after upgrade | Readable only within permitted legacy profile scope | Migration and retirement plan |

Not every row is solved by algorithms. The matrix shows which parts schemes, registries, key management, or business logic must provide.

### 10.2. Use Test Vectors and Independent Verification in Their Right Roles

Published test vectors for algorithms or schemes help check implementation outputs against independent values. Compatibility checks against another implementation can catch bugs missed when two custom functions share flaws.

However, passing test vectors does not prove absence of side-channel bugs, proper key management, or security of an entire custom-assembled protocol. This is scoped evidence, not a license to invent a new scheme.

### 10.3. Verifying Handling of Unauthenticated Data

```text
Given:
  A record created using an approved AEAD profile.
  The service may use plaintext only after data authentication succeeds.

When:
  The record's ciphertext, tag, or protected context is altered.

Then:
  No plaintext is emitted as a valid result.
  No business events or updates occur based on unauthenticated data.
  No branch turns input into plaintext or skips tag verification.
  Errors are observed per policy without leaking keys or sensitive contents.
```

### 10.4. Verify Nonces Beyond a Single Sample Set

Generating many nonces without duplicates is a useful check, yet does not prove uniqueness across a key's full lifecycle. Inspect state sources, cross-instance partitioning, re-issuance conditions, and post-recovery behavior.

If the profile uses an approved random scheme, examine random sources and that scheme's key usage limits. If stateful, examine how reissuing identical nonce spaces after restarts or restores is prevented.

### 10.5. Inventory and Change Evidence

Cryptographic usage inventories should identify callers, profiles, implementations, and keys/key sources by role. They help locate direct provider calls or custom code sitting outside approved wrappers.

Do not rely solely on searching for an algorithm name in source code. Custom data-transformation logic or homegrown protocols might never mention "crypto," while an algorithm name appearing might just be test data.

## 11. Arguments Insufficient to Permit Custom Crypto

### 11.1. "Nobody Knows Our Algorithm Yet"

That is an assumption about accessibility, not proof of the mechanism's properties. Protection boundaries must never collapse merely because the transformation method becomes known.

### 11.2. "Encrypted Twice So It Is Stronger"

Layer counts do not automatically create better guarantees. Key usage, nonces, authentication ordering, errors, and usage limits can make combinations weaker or harder to verify.

### 11.3. "Has AES and SHA So Surely Secure"

Primitive names do not prove schemes. Unkeyed hashes do not serve as MACs, and block ciphers do not authenticate peers or block replays automatically.

### 11.4. "The Library Allows It, So Policy Allows It"

Providers may support many mechanisms for compatibility. Which set is permitted for the system's new data must be decided by policy.

### 11.5. "It Is Just a Wrapper, So No Review Needed"

Wrappers can choose wrong profiles, reuse nonces, pass wrong contexts, or handle errors improperly. They do not write primitives themselves yet remain a critical part of the protection path.

### 11.6. "Seeing No Exploits Means Safe Enough"

Absence of observation does not confirm cryptographic security. Mechanisms with analytical basis and proper integration evidence are needed rather than waiting for incidents to evaluate designs.

## 12. Sample Requirements Record

```text
Use case:
  Protect security-requiring content stored by tenant and resource.

Properties:
  Content confidentiality against parties lacking key usage permissions.
  Detection of data modification and out-of-contract context transfers.
  Read permissions and freshness checked independently when required.

Design:
  Approved AEAD scheme/profile via a maintained implementation.
  No primitive modifications, no inventing new modes, tags, or crypto protocols.
  Keys from managed sources; nonces meet profile across full key scope.
  Context constructed from verified expected data and clear serialization.

Format and lifecycle:
  Profile ID, key ID, and format version have a finite registry.
  New-write, legacy-read, and rejection sets separated.
  Migration, rotation, backups, and error handling have concrete contracts.

Evidence:
  Design decisions, implementation sources, effective profiles,
  test vectors/compatibility, data tampering, wrong context, nonces, provider failures,
  and absence of plaintext or business effects on authentication failure.
```

The principle of not inventing custom algorithms succeeds when application teams use a justified mechanism for the exact need and preserve its conditions in implementation. Security requirements must govern both scheme selection and integration so standard algorithm names never mask an unverified homegrown assembly.
