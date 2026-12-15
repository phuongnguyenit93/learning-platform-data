# Cryptography testing: verifying cryptographic requirements in a system

## 1. What does cryptography testing aim to prove?

**Cryptography testing** in security requirements testing is the set of activities verifying that the system uses cryptographic mechanisms for the right purpose, under the right policy, and within the specified scope. It does not merely check whether an encryption function can decrypt data back.

A successful encrypt-then-decrypt test does not answer critical questions: is modified data rejected, is organization context bound properly, who can use the keys, can old keys still recover backups, and does a key service error cause the app to fall back to storing plaintext?

In the security requirements module, the output must be evidence tied to each commitment on confidentiality, integrity, origin authentication, connection identity, and key lifecycle. That evidence serves design and release decisions; it is not a mathematical proof that an algorithm is secure against every adversary.

After this lesson, learners can:

- Turn protection objectives into cryptographic requirements with clear acceptance criteria.
- Separate testing of primitives, library integration, protocols, and business flows.
- Design positive, negative, and failure cases for encryption, verification, keys, and connections.
- Identify what cannot be concluded solely from functional tests or data samples.
- Link evidence to risks, architecture, configuration, and deployment versions.

Terms, identifiers, and configurations in the examples serve learning. In real deployments, algorithms, parameters, and lifetimes must follow the cryptographic policy approved by the organization for the time, data, and environment of application.

## 2. Start from objectives and requirements, not algorithm names

### 2.1. Distinguishing properties to protect

| Objective | Mechanisms potentially involved | What must be verified |
| --- | --- | --- |
| Data confidentiality | Encryption at rest or in transit | Unauthorized subjects cannot obtain plaintext through in-scope paths |
| Data integrity and authenticity | Authenticated encryption, MAC, or signatures | Data tampering or wrong context usage is detected and handled properly |
| Peer identity verification | Authentication mechanisms in protected channels | Right counterparty and expected identity, not merely an encrypted channel |
| Stored password protection | Password-derivation or hashing functions per policy | Stored in right format, parameters, and verifies passwords properly |
| Key usage isolation | Key service, identities, and access policies | Only authorized identities perform the right operations with the right keys |
| Recoverability | Encrypted backups, keys, and required configuration | Valid data can be restored without opening wrong access permissions |

Encryption does not replace authorization. An unauthorized user can still receive plaintext if the application decrypts and returns data without checking permissions. Conversely, encrypted data does not automatically have integrity if the chosen mechanism lacks that property or the application ignores verification results.

### 2.2. Examples of verifiable requirements

| Identifier | Illustrative commitment | Required evidence |
| --- | --- | --- |
| CR-01 | Report files must use policy-permitted confidentiality and integrity protection mechanisms | Configuration, actual call paths, data-tampering tests, and error handling |
| CR-02 | Ciphertext must be bound to the right organization, resource, and format version | Context-swap, resource-swap, and permission-check path tests |
| CR-03 | Only authorized identities may use cryptographic operations corresponding to a key | Policy inspection and testing out-of-scope identities |
| CR-04 | Nonce generation and usage must satisfy the rules of the chosen mechanism | Design review, concurrency, restart, and state-recovery tests |
| CR-05 | All in-scope connections must meet protected-channel policy and verify the right peer | Valid connection, wrong identity, and disallowed configuration tests |
| CR-06 | Key rotation must not render retainable records unexpectedly unreadable | Old data, new data, permissions, and recovery tests |
| CR-07 | Passwords must be stored using policy-compliant password-derivation or hashing mechanisms, never plaintext | Record inspection, parameters, and verification behavior |

The sentences above are summaries. Full specifications must state data scope, enforcement layer, policy and version, authoritative sources, failure behavior, and detailed criteria. Do not use the phrase "strong encryption" as the sole expected outcome.

## 3. Organizing test layers and sources of expected results

### 3.1. Do not write custom primitives for production

Applications normally integrate selected and vetted cryptographic libraries or services. Testing focuses on selection, configuration, proper usage, and end-to-end flow behavior. An application team should not treat writing a custom algorithm and running a few sample inputs through it as a substitute for specialist cryptographic review.

| Verification layer | Primary question | Limitations |
| --- | --- | --- |
| Primitive or provider | Do results match selected reference test vectors? | Does not prove the application manages keys and permissions properly |
| Integration layer | Are modes, parameters, formats, and errors handled properly? | May not cover real deployment configuration |
| Key service and permissions | Which identity can use which key, when, and via which operation? | Right policy does not prove no plaintext exists in other flows |
| Connection protocol | Are peer, policy, and handshake conditions verified properly? | Right connection does not automatically prove business authorization |
| End-to-end flow | How is data protected from ingestion to storage, reading, export, and recovery? | Covers only the evaluated version, configuration, and scenarios |

### 3.2. Reference vectors vs round-trip tests

A round-trip test decrypts the just-encrypted result and compares with input. It helps check basic compatibility, yet both sides failing in the same way can still match.

Reference vectors with known answers give a more independent comparison. Test records must note the source, version, dataset, and specific mechanism covered by the vectors. Do not use a vector for another mode or format and treat it as complete verification.

For randomized or nonce-dependent mechanisms, exact output comparison requires fixed inputs defined per the test specification. Never put a test suite's fixed nonces or keys into production configuration.

### 3.3. Mocks prove only the contract they simulate

A key-service mock can help test timeout branches, permission denials, or response formats. It does not prove real permission policies, real keys, or the behavior of the deployed service.

Distinguish tests using test doubles from integration tests using test keys and controlled configurations. Each result must state which layer was verified; avoid closing a real-environment key-usage-permission requirement with a single mocked case.

## 4. Testing authenticated encryption and context binding

### 4.1. Test the valid path, yet do not stop there

For authenticated encryption mechanisms, you typically need to check plaintext, ciphertext, nonce, authentication tag, and associated data if used by the mechanism. Associated data, commonly called AAD, is authenticated alongside ciphertext yet is not thereby kept confidential.

A baseline case set includes:

- Encrypting and decrypting exact data with a valid key and context.
- Empty data if permitted by contract, data with zero bytes, and binary data.
- Unicode data and data passing through real serialization steps.
- Ciphertext modified, missing, truncated, or appended across each format layer.
- Authentication tag missing, wrong length, or altered.
- Wrong nonce or associated context differing from encryption time.
- Wrong key or key version unusable per policy.

Expected outcomes are not merely an error. For a report specified to require full verification before publication, the system must not return usable plaintext, create downloadable files, or log unauthenticated content before denying.

### 4.2. Binding to the right organization and resource

Suppose a report belongs to organization A and resource R. Authenticated context may include organization ID, resource ID, and format version per the chosen design. When swapped to organization B or another resource, decryption must not succeed under the new context.

Check how context is encoded into bytes. Ambiguous string concatenation or inconsistent field ordering can cause two distinct contexts to be parsed identically, or make valid data unreadable. Use explicit, versioned encoding rules and test relevant empty, missing, or wrong-type values.

AAD does not replace authorization. If the app lets an unauthorized user arbitrarily request encryption or decryption under another organization's context, the cryptographic mechanism verifying context properly does not protect the business boundary.

### 4.3. Integrity alone does not prevent replay

An old yet intact message may still verify cryptographically. If business rules forbid reprocessing, separate requirements are needed for sequence numbers, transaction IDs, deadlines, or used state, along with replay tests.

Do not write tests requiring every subsequent decryption of the same ciphertext to fail if the contract allows multiple reads. Distinguish data authenticity from freshness and uniqueness of a business action.

### 4.4. Streaming and chunked data

If a format splits data into separately authenticated chunks, know whether the commitment is per-chunk integrity or whole-object integrity. Test reordering, dropping chunks, duplicating chunks, truncating trailing chunks, and swapping chunks between two objects within design scope.

One chunk authenticating successfully does not automatically prove the entire report is complete. If requirements allow publishing only complete objects, there must be a way to confirm full structure and completion before marking the resource ready.

## 5. Nonces, randomness, and what data samples cannot prove

### 5.1. Nonce rules depend on the chosen mechanism

Some mechanisms require non-repeating nonces with the same key; others have specific requirements on randomness, structure, or how initialization values are used. Do not apply one blanket rule across every algorithm or mode.

For a design requiring per-key uniqueness, testing should examine:

- Multiple threads or multiple nodes encrypting under the same key scope.
- Process restarts or restoring snapshots containing stale counter state.
- Retries after lost responses when the operation already executed.
- Key rotation and how uniqueness scope is defined per key version.
- Cloned environments or configurations causing multiple generators to share state.

Checking that no duplicates appeared in a large sample is evidence only for that sample. It does not prove the design guarantees uniqueness under all conditions, especially after rollback or distributed concurrency.

### 5.2. Do not use simple randomness tests as security certification

A string looking random or passing a few statistical checks does not prove the randomness source is suitable for cryptography. Verify the app uses an approved source, uses no fixed seed outside test environments, and handles unavailability of the required source properly.

If requirements select a randomized encryption mechanism, verify encryptions are organized per design and the randomness source is actually used. Do not apply "every ciphertext must differ" to a deterministic mechanism permitted by contract.

### 5.3. Design review accompanies failure testing

For counters or nonce-issuing state, inspect durable persistence and cross-node coordination. Restart and rollback cases must be designed deliberately; merely calling the encrypt function many times in one process will not hit these bugs.

If there is insufficient basis to evaluate a mechanism's safety conditions, keep the requirement in an insufficient-evidence state and route the design part to qualified specialists. Do not infer effectiveness merely because the library threw no error.

## 6. Testing the full key lifecycle

### 6.1. Creation, storage, usage, and permission limits

A key can be algorithmically sound yet exposed or used outside its intended purpose. Tests must verify permitted identities, permitted operations, data scope, and actual key policies.

| Stage | Cases to consider | Expected outcome per requirement |
| --- | --- | --- |
| Creation or import | Creating with wrong parameters, importing untrusted source, using test config | Rejected or blocked per policy |
| Storage and distribution | Keys or key material appearing in configs, logs, temporary files | Absent outside permitted locations and identities |
| Usage | Right identity, wrong org, wrong operation, different environment | Only granted combinations succeed |
| Rotation | New data uses new version, old data read per policy | No loss of valid readability or wrong key usage |
| Revocation or disabling | Key blocked from use, sessions or caches still holding rights or key material | Behavior meets specified limits and conditions |
| Recovery and retirement | Primary service loss, key restoration, ceasing data retention | Satisfies approved recovery and lifecycle requirements |

An identity allowed to encrypt is not implicitly allowed to decrypt, administer, or export keys. Test each real operation rather than treating one successful call as verifying the entire policy.

### 6.2. Envelope encryption and data keys

In an envelope encryption model, data is typically protected by a data key; the data key is further protected by a wrapping key or key management service. Tests must distinguish wrapped data keys from plaintext data keys and version-selection metadata.

Notable cases include swapping wrapped data keys between two objects, wrong wrapping key version, tampered metadata, key service denials, and mid-step errors. Key-retrieval failures must never make the app store or return plaintext as a fallback mode.

If caching keys or access results exists, specifications must state validity duration and conditions, revocation method, identity scope, and behavior when the key service fails. Disabling a key at the source does not prove every place holding key material stops using it immediately.

### 6.3. Rotation does not mean immediately deleting old keys

New keys can be used for new data while old keys remain needed to read retainable data. Tests must follow transition policy; do not assume all old data must be re-encrypted immediately or all old keys deleted immediately.

If requirements demand stopping reads after a key-destruction decision, examine all key versions, copies, caches, and recovery paths within scope. Do not merely delete one reference in the app and conclude data everywhere is unreadable.

### 6.4. Recovering encrypted data requires both keys and permissions

Drills must check data backups, metadata, key versions, service identities, and configurations sufficient to decrypt properly in the permitted recovery environment. Simultaneously confirm revoked permissions are not reopened or loosened merely to make the drill pass.

If backups remain yet required keys are lost or cannot be validly used, recovery objectives may fail. This is a requirement and design gap, not an error skippable because the backup step reported success.

## 7. Testing data-in-transit protection

### 7.1. Identifying every connection segment in scope

A protected connection between browser and TLS termination point does not prove downstream segments to the app or data store also meet policy. Map connection segments, where protection terminates, and which identities must be verified on each segment.

| Connection path | What to check |
| --- | --- |
| User to ingress | Channel policy, certificates, and expected server identity |
| Ingress to services | Whether internal segments fall under protection requirements, how peers are verified |
| Service to data or key store | Client-side configuration, target identity, and app permissions |
| Background job to external service | No verification-skipping config, no data leaks via redirects |
| Mutually authenticated connections | Exact identity of each side and mapping that identity to permitted rights |

### 7.2. Valid, wrong-identity, and prohibited-configuration cases

Prepare controlled test certificates and environments to verify: valid peer, expired or not-yet-valid certificate, hostname or identity mismatch, untrusted chain, and missing client certificate when required by contract.

Also test rejecting protocol versions, configurations, or cipher paths disallowed by policy. Exact values must come from the active policy; a list embedded in a lesson does not replace updating against policy.

When testing a client, verify that exact client's verification configuration. If the test tool disables certificate verification just to connect, the result does not prove the app verifies server identity properly.

### 7.3. Failures must occur before exposing protected data

Do not check only whether the connection eventually errors out. Confirm secrets or sensitive data are not sent over an unauthorized segment before redirecting, retrying, or failing.

An encrypted channel to the wrong peer can still leak data. Hence, "handshake succeeded" or "TLS enabled" is insufficient to close requirements on proper connection identity.

## 8. Testing signatures, MACs, and hash functions

### 8.1. Verifying the right bytes and the right trust source

For signatures or MACs, tests need valid data, modified data, modified signature or MAC, missing required fields, wrong key, and wrong context per chosen mechanism. Pin down exactly which bytes are protected and rules for representing structured data.

If headers or metadata select algorithms, keys, or versions, do not let untrusted data choose to bypass policy. Test choices outside the allowed list and bindings between keys, issuers, or objects trusted by the system.

Two JSON documents can be semantically equivalent yet differ in bytes. Design must specify signing raw bytes or a canonical form; test against that exact contract rather than re-serializing and expecting every representation to be accepted.

### 8.2. Valid signatures are insufficient for business acceptance

A validly signed message may still be intended for another recipient, expired, or already processed. If the system uses tokens or messages with such semantics, separate cases are needed for issuer, audience, lifetime, purpose, and replay per requirements.

Do not confuse cryptographic verification errors with authorization errors, yet test that they coordinate properly across the full flow. Messages may be used only when every mandatory condition is met.

### 8.3. Plain hash functions do not authenticate senders

A checksum or digest without a secret can help detect accidental changes when a trusted reference value exists. If an attacker can alter both data and the accompanying digest, mere comparison provides no origin authentication like an appropriate MAC or signature.

Therefore, "integrity check" requirements must clarify what an adversary can alter and which sources are trusted. Do not use a matching digest test to close an active-tampering protection requirement when the threat model is unsatisfied.

## 9. Testing password storage and verification

### 9.1. Do not confuse passwords with data needing decryption back

For password storage requirements, mechanisms normally aim to verify input without storing plaintext passwords or designing decryption back to recover passwords. Check the password-derivation or hashing mechanism, storage format, and parameters against the chosen policy.

A fast hash meant for checksums is not automatically suitable for offline password-guessing resistance. Functional tests alone cannot conclude parameters offer adequate protection; evaluate policy, resources, and threat model.

### 9.2. Cases to include

- Correct password verifies; wrong password is rejected.
- Same password stored across different records follows specified salting, without accidentally using fixed config outside test environments.
- Salts and parameters are stored in the right format; salts are not treated as secrets replacing keys.
- Legacy parameters remain handled per migration policy; upgrades do not unexpectedly break valid logins.
- Empty, long, Unicode inputs and alternate representations are handled under a consistent contract.
- Passwords and sensitive material do not appear in logs, error reports, or shared test data.
- Resource limits and behavior under many concurrent verification requests meet operational and anti-abuse requirements.

Do not strip whitespace, fold case, or normalize passwords yourself unless specified by contract. Tests must verify exactly how the system ingests and represents inputs, preventing registration and login from using two different rules.

### 9.3. Conclusions must match scope

A record lacking an easily searchable plaintext string does not prove the right mechanism was used. Inspect configuration, execution paths, and actual formats. Conversely, never copy real passwords into log-search tools to gather evidence; use controlled test data.

## 10. End-to-end example: protecting learner reports

### 10.1. Flow and test context

Suppose a worker generates reports for organization A. The app encrypts reports using an approved authenticated mechanism, stores versioned metadata, and serves plaintext only after checking permissions. The key service manages required operations; logs retain only identifiers and outcomes, without contents or secrets.

```mermaid
flowchart LR
    W[Report generation worker] --> E[Encryption and context layer]
    E --> S[Ciphertext and metadata store]
    E --> K[Key service]
    U[User] --> A[Identity and permission check]
    A --> D[Read and verify before serving content]
    D --> S
    D --> K
    D --> L[Secret-free audit]
```

You need organizations A and B, separate resources, authorized and unauthorized identities, test keys or test key references, identifiable binary data, and a controlled evidence store.

### 10.2. Pseudocode for a negative case group

The following describes test intent across real integration layers in a test environment. `rejectWithoutPlaintext` must check errors, outputs, and related side effects; it does not merely catch any exception.

```text
contextA = encodeContext(tenant=A, object=R1, format=1)
contextB = encodeContext(tenant=B, object=R1, format=1)

blob = encrypt(testKeyA, samplePlaintext, contextA)
assert decrypt(testKeyA, blob, contextA) == samplePlaintext

rejectWithoutPlaintext(
    decrypt(testKeyA, alterCiphertext(blob), contextA))

rejectWithoutPlaintext(
    decrypt(testKeyA, alterAuthenticationTag(blob), contextA))

rejectWithoutPlaintext(
    decrypt(testKeyA, blob, contextB))

rejectWithoutPlaintext(
    decrypt(differentTestKey, blob, contextA))

assert unauthorizedIdentity.cannotReadReport(R1)
assert unauthorizedIdentity.cannotUseKey(testKeyA)
assert noSecretOrPlaintextInLogs()
```

`differentTestKey` must genuinely be a different key per confirmed fixtures. Tampering operations should alter the exact part under test while keeping other parts valid where possible, so it is clear you are testing cryptographic verification rather than format parsing errors.

### 10.3. Extending to failures and lifecycle

| Case group | Condition | What must be observed |
| --- | --- | --- |
| Data permissions | Person A references report B | Denied before disclosing content, without using broad service permissions to read on their behalf |
| Context | Swapping metadata or ciphertext between two reports | Data not accepted under wrong context |
| Key service failure | Timeout, permission denial, or unusable key | Does not fall back to plaintext storage, does not publish incomplete resources |
| Rotation | Creating reports before and after key version change | New data uses new config, old data read per policy |
| Recovery | Restoring ciphertext store and required dependencies | Permitted data readable, current permissions still respected |
| Audit | Cryptographic successes and failures | Appropriate events present, no exposed keys, tokens, or report data |

## 11. Data boundaries, failures, and resources

### 11.1. Input data and formats

Test empty data if permitted, near-limit sizes, binary data, missing or wrong-type metadata, unsupported format versions, and invalid field lengths. If the format declares lengths, verify against actual data and truncation behavior.

Do not assume empty data is always forbidden or always permitted. A mechanism may support inputs the app disallows; expected outcomes must obey both library contracts and business requirements at the corresponding layer.

### 11.2. Do not let errors create leak paths

Verification failures must not cause the app to try a weaker out-of-policy mechanism or return unauthenticated data. Check fallback branches, retries, error messages, and temporary data cleanup.

External messages should follow contract, exposing no key material or content. Diagnostic details may be logged in controlled locations if allowed, yet must never turn logs into plaintext copies.

### 11.3. Performance must be measured under secure config

Measure latency and resources with the exact approved cryptographic config, representative data sizes, and suitable concurrency. Faster results achieved by disabling verification, lowering parameters outside policy, or skipping certificate checks are not improvements meeting requirements.

For resource testing, environment limits and test data must be controlled. Timeouts must be distinguished from verification errors or corrupted data to avoid false conclusions and infinite retry loops.

## 12. Evidence and conclusion boundaries

### 12.1. Record of a verification run

Record requirement ID, cryptographic policy and version, library or provider, configuration, build, environment, test key reference, vector source if used, test data, and results. Store only appropriate key identifiers or metadata, never secret keys in routine records.

Clearly distinguish functional testing, configuration inspection, design review, and drills. A single "PASS" row does not show which evidence type or execution path was checked.

Link example:

```text
Risk of swapping ciphertext between two organizations
  -> CR-02: bind organization and resource context
  -> Context encoding design, permission checks, and metadata
  -> Cases swapping org, swapping resource, wrong version, and modified data
  -> Results by build, configuration, and integration layer
  -> Assessment of remaining gaps and release decision
```

### 12.2. What cannot be concluded from a few tests

- Successful encrypt-then-decrypt does not prove the algorithm, key management, and full flow are secure.
- Not finding plaintext strings in one sample does not prove all copies are encrypted.
- Seeing no duplicate nonces in a sample does not prove the design cannot reuse nonces.
- Statistical randomness results do not certify a source suitable for cryptography.
- A timing measurement does not prove absence of timing side channels; such assessments require specialized design and methodology.
- One TLS scanner result does not prove every client in the application properly verifies target identity.
- A passing result in a test environment does not automatically apply to another environment's key config and permissions.

When changing providers, policies, formats, nonce mechanisms, key services, TLS configurations, or recovery procedures, evaluate impact on old evidence. Not every change forces rerunning all cases, yet impacted parts must be identified and verified appropriately.

### 12.3. Conditions to close a requirement

Conclude passing within scope only when all mandatory criteria have appropriate evidence and relevant paths are covered. If only round-trips were tested without key permissions or verification failures, keep status partial or insufficient evidence.

Residual risks and exceptions, if any, must be reported separately per authority. Never use risk acceptance to turn a failed check into a pass.

## 13. Common testing mistakes

| Mistake | Why insufficient or dangerous | Fix |
| --- | --- | --- |
| Testing only encrypt then decrypt | Both sides may share wrong config; misses integrity and permissions | Add suitable vectors, negative cases, and full-flow tests |
| Concluding security because ciphertexts differ | Does not prove randomness source, nonce, or right mode | Evaluate mechanism rules and value-generation design |
| Using fixed fixture keys outside test environments | Turns test data into production configuration | Separate key sources and permissions by environment; inspect deployed config |
| Modifying data yet asserting only an exception | Error may occur in parser or leak data beforehand | Identify target layer and observe outputs and state |
| Treating right AAD as right authorization | Unauthorized callers may ask the service to use the right context for them | Check business permissions and key permissions separately |
| Enabling TLS yet skipping peer verification | May encrypt to the wrong party | Check identity, trust chain, and client config |
| Using digests as origin-authentication evidence | Adversaries can alter both data and digest if source is untrusted | Specify threat model and proper authentication mechanism |
| Closing permission requirements after mocked key passes | Real policy and identities remain untested in the evaluation environment | Have controlled integration checks |
| Rotating to new keys and dropping old keys immediately | Can break readability of retainable data | Test transition and recovery policies |
| Storing plaintext on KMS errors to keep service up | Drops mandatory protection property | Specify safe failure behavior and test fallback branches |
| Benchmarking with weaker config | Does not measure deployable configuration | Measure with real policy, parameters, and conditions |
| Putting real keys or real data into reports | Creates another secret exposure point | Use test data and authorized references |

## 14. Practice and handoff conditions

### 14.1. Test-suite design exercise

A service stores reports for multiple organizations, using authenticated encryption and a key management service. Workers have permission to create reports; the download API has permission to read after checking the user. The team plans to add key rotation, update client TLS configs, and restore reports from backups.

Perform the following:

1. Write separate requirements for confidentiality, integrity, organization context, key usage permissions, and failure behavior.
2. Select needed evidence layers; state which cases use mocks and which must use real integration in the test environment.
3. Design cases for valid data, modified ciphertext, modified tag, wrong key, and wrong context.
4. Explain why AAD checks do not substitute for report-read permission checks.
5. Identify nonce rules of the chosen mechanism and how to evaluate concurrency, restarts, and rollbacks.
6. Write cases rejecting TLS peers with wrong identity and disallowed configurations per active policy.
7. Test data before and after rotation, plus key service unavailability.
8. Design a recovery drill covering keys, metadata, identities, and current permissions.
9. Record evidence, conclusion boundaries, and residual risks for each requirement.

You do not need to pick algorithms or parameters yourself just to finish the exercise. If those inputs remain undecided, log them as design questions requiring confirmation before finalizing acceptance criteria.

### 14.2. Handoff checkpoints

- Protection objectives and threat models are clearly distinguished.
- Policies, mechanisms, parameters, and applicability scope have sources and versions.
- Appropriate independent checks exist, not only round-trip tests.
- Tampering, wrong context, wrong key, and verification-failure cases are covered.
- Failures neither leak plaintext nor create unintended valid resources.
- Nonce rules and randomness sources are evaluated via design alongside relevant tests.
- Key permissions, rotation, revocation, caches, and recovery are tested per requirements.
- Transport channels test both policy and peer identity across in-scope segments.
- Audits and evidence contain no secrets or out-of-scope real data.
- Results tie cleanly to builds, configurations, environments, and conclusion boundaries.

A useful cryptography test suite shows which protection properties the system enforced, on which data and paths, with what evidence. It also clarifies parts still dependent on design, policy, cryptographic expertise, and operations so release decisions never rest on a lone encryption function running successfully.
