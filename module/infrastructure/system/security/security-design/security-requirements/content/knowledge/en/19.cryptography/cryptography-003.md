# Encryption at Rest

## 1. Who Does Storage Encryption Need to Protect Against?

A system may use HTTPS for every API yet still store records, attachments, or backups in a readable form if someone obtains the storage medium. Protecting transit paths does not automatically protect data copies already written to storage.

**Encryption at rest** is encrypting data while it is stored. The objective is to prevent a party lacking permission to use the appropriate key from recovering content from the stored copy they obtained, within the defined threat model.

Saying "data must be encrypted at rest" is insufficient for implementation. One must answer:

1. Which data needs protection, and what copies of it exist?
2. Can an attacker obtain disks, snapshots, backups, database read permissions, or application execution permissions?
3. At which layer does encryption happen, and where does data return to plaintext?
4. Who is allowed to use or administer keys?
5. If the key service fails, a key is revoked, or the primary environment is lost, how does the system behave?
6. What evidence confirms both confidentiality and proper recoverability?

In the security requirements module, the starting point is data risk and verifiability. An algorithm name or a storage service checkbox is only one part of the design.

## 2. Distinguishing Objectives Often Conflated

| Objective or mechanism | What it solves | What must not be automatically inferred |
| --- | --- | --- |
| Encryption in transit | Protects a transmission hop between endpoints | Stored copies on disk are also encrypted |
| Encryption at rest | Protects stored copies per chosen mechanism and key permissions | Users authorized to read through the application cannot receive plaintext |
| Access control | Decides which operations a principal is allowed to perform | Data copies extracted externally remain unreadable |
| Encoding, such as Base64 | Converts data representation | Content is kept confidential |
| Hashing | Produces hash values for a specific purpose | Can be decrypted to recover original data |
| Data minimization | Avoids storing or exposing unnecessary data | All remaining data is automatically protected |

If an application needs to read back a shipping address, encryption can be an appropriate component. If an application only needs to check passwords, requirements usually belong to dedicated password hashing rather than storing passwords with reversible encryption. [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) emphasizes starting from a threat model, minimizing stored data, and choosing the right protection layer.

Each objective requires its own completion criteria. Do not use HTTPS evidence or a hash operation as a substitute for encryption evidence on stored records that require recovery.

## 3. Choosing the Encryption Layer by Attack Boundary

Encryption can be placed at multiple layers. The design must state who sees plaintext at each layer and what permissions the attacker is assumed to hold.

| Layer | Architecture example | Boundary to analyze |
| --- | --- | --- |
| Device, volume, or filesystem | Disk encrypted and unlocked while the system runs | Loss of physical media versus access to an unlocked machine |
| Storage service | Objects or blocks stored encrypted by the service | Permission to fetch objects via service API versus permission to use keys |
| Database | File/page/log encryption per product mechanism | Files extracted outside the system versus valid queries through the database |
| Application | Fields or documents encrypted before sending to storage | Database/storage can hold ciphertext while only authorized services decrypt |
| User-side client | Client encrypts before the server receives it | Key distribution, recovery, sharing, and what processing the server can still perform |

For example, [Microsoft's documentation on TDE](https://learn.microsoft.com/en-us/sql/relational-databases/security/encryption/transparent-data-encryption) describes encrypting/decrypting data file and log file I/O, along with separate requirements for key-protecting materials during recovery. This is a product-specific mechanism; one should not generalize that enabling database encryption automatically covers every export or auxiliary application file.

A project requirement may be:

> Storage snapshots copied externally, when unaccompanied by policy-granted key permissions, must not allow recovery of record contents within the defined scope.

Another requirement may be stronger:

> Principals with only object store read permission must not receive plaintext document contents; decryption must pass through a separate service identity and key policy.

The two requirements are not equivalent. A mechanism satisfying the first requirement may fail the second if the object store API decrypts automatically for authorized readers.

### Do Not Treat the "Default Encryption" Label as the Entire Contract

Platforms have different key management models and encryption scopes. For example, [Google Cloud's default encryption documentation](https://cloud.google.com/docs/security/encryption/default-encryption) distinguishes platform-managed keys from options with varying levels of customer control.

In a project, verify the exact service, data types, key usage permissions, and replication mechanisms. Do not infer from a generic statement that the organization already has the ability to audit, rotate, or destroy keys per all of its requirements.

## 4. Inventory Must Follow the Data, Not Just the Primary Database

A record may pass through many storage locations before its lifecycle ends. Encrypting only the primary table can still expose exports or intermediate copies.

Example inventory for a document storage feature:

| Where data is held | Data that may exist | What must be confirmed |
| --- | --- | --- |
| Primary database | Metadata, sensitive fields, document references | Mechanism, encryption status, and read permissions |
| File/object store | Document contents and old versions | Object policies, keys, and copies |
| Replicas or standby regions | Read-serving copies, recovery copies | Configuration and key usability at destination |
| Snapshots and backups | Point-in-time data | Encryption, retention, keys needed for restore |
| Exports and reports | CSV, PDF, archives, or downloadable files | Lifetime, storage location, allowed recipients |
| Search indexes | Snippets, searchable fields, derived data | Scope of information exposed through indexes |
| Durable queues and dead-letter | Job payloads, error events | Which data is written and for how long |
| Persistent caches | Cache snapshots or recovery logs | Distinguish in-memory data from copies written to disk |
| Temp files and processing dirs | Content after upload, conversion, or extraction | Protection layer, cleanup, and access permissions |
| Logs, traces, and diagnostics | Field values, requests, errors, or dumps | Data minimization, read permissions, and protection of stored logs |

This catalog is an inventory example, not a claim that every system has each component. Unused locations should be documented explicitly rather than skipped because no one checked.

For each item, the specification should include owner, data classification, retention period, encryption mechanism, key source, and actual status evidence. Derived fields must also be examined: an index without the original file can still hold enough content to leak information.

## 5. Threat Model for Data at Rest

Suppose a multi-tenant internal document management system. The design team needs to distinguish the following attacker capabilities:

| Assumed attacker capability | Question to verify |
| --- | --- |
| Holds a disk copy or snapshot without key permissions | Can content be recovered outside the system? |
| Holds object storage read permission without app decryption permission | Does the read path automatically return plaintext or retain ciphertext? |
| Holds database credentials able to SELECT | Which data is auto-decrypted by the database and which remains protected at another layer? |
| Compromises a service permitted to decrypt | What scope of documents and tenants can that service access? |
| Holds key policy administration permissions | Can they grant themselves key usage or break recoverability? |
| Holds old backups along with old key material | How do rotation, key retention, and revocation policies apply? |
| Can alter ciphertext or metadata | Does the system detect tampering and reject processing? |

Do not set a goal of "protect against every admin" if the architecture still lets an admin grant themselves both data retrieval and decryption permissions without other controls. Nor claim encryption keeps data confidential against a compromised process already authorized to read plaintext.

A sound model states remaining assumptions clearly. For instance, application-level encryption can reduce risks from storage read permissions, yet the application still needs authorization and least-privilege limits on decryption capability.

## 6. Envelope Encryption and the Roles of Key Types

Envelope encryption separates the data encryption key from the key protecting that key. The **DEK** is the key used for data; the **KEK** protects the DEK. The wrapped DEK can travel alongside the ciphertext, while DEK recovery permissions are controlled via the key system. This model is explained in [Cloud KMS envelope encryption documentation](https://cloud.google.com/kms/docs/envelope-encryption).

Conceptual diagram:

```text
Plaintext content ── using DEK ──> Encrypted content
                                     │
DEK ── protected by KEK ───────────> Wrapped DEK
                                     │
                           Store versioned envelope

On read:
Valid permissions → key system recovers DEK
                  → verify and decrypt content
                  → use plaintext within authorized scope
```

Security requirement questions do not vanish when using this model:

- Does one DEK serve a document, a data group, or which unit?
- Under what rules is a KEK bound to a tenant or environment?
- Which identities may wrap, unwrap, and administer keys?
- In which process does plaintext DEK exist, and for how long?
- What metadata is needed to read back, and how is it verified?
- When a key is no longer used for new writes, how is old data handled?

In the project's illustrative profile, KEKs may be held in a KMS/HSM under a mechanism that never exports key material to the application. Plaintext DEKs may still need to appear in the process performing data encryption. Therefore, never conclude that "using KMS" means no sensitive keys exist in application memory.

## 7. Confidentiality, Integrity, and Data Context

If the application encrypts documents itself, the design usually needs both content confidentiality and tamper detection. AEAD primitives provide authenticated encryption; associated data is authenticated but not kept confidential. These properties are described in [Tink AEAD documentation](https://developers.google.com/tink/aead).

For example, a project may want ciphertext for document A not to be accepted as document B or moved from one tenant to another. The design can bind the expected context using the associated data mechanism of the chosen profile.

An illustrative context set:

```json
{
  "purpose": "document-content",
  "tenantRef": "tenant-demo-01",
  "documentRef": "doc-demo-1042",
  "formatVersion": 1
}
```

Values must be chosen according to metadata policy. Do not place passwords, document content, or personal information into associated data merely because it sits near the encryption operation.

For a specific service, the meaning of "context" must be read from its exact documentation. For instance, [AWS KMS encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html) is not encrypted and may appear in audit logs. Do not assume cryptographic metadata is a confidentiality channel.

### Expected Context Must Not Come Solely from an Untrusted Envelope

Suppose a request is authorized to read tenant A's document. If the application reads a tampered `tenantRef` from the envelope and uses it as the sole source of truth, the binding fails to reflect the resource the request is actually permitted to access.

In the illustrative design, expected context must be constructed from the authoritative identity, resource, and metadata of the processing flow. The envelope provides the data needed for decryption, but does not by itself authorize the tenant or document recorded within it.

### Nonce, IV, and Key Usage Limits

Ciphers have different rules regarding nonces/IVs, sizes, and usage counts under a single key. The profile must choose approved algorithms and implementations and specify how those limits are respected.

Do not set a fixed nonce for easy testing, derive a nonce arbitrarily from a record ID, or assume write retries can always reuse all prior material. Use library nonce management or a design verified for the specific profile.

For large files or chunked processing, chunk boundaries, ordering, and whole-stream authentication must follow a properly designed format. Do not split a file yourself and repeat a cryptographic parameter across all parts.

### Ciphertext Authentication Does Not Equal Business Anti-Rollback

An old yet valid ciphertext can still pass cryptographic checks. If the business must prevent unauthorized restoration of an older version, the system needs appropriate version or current-state controls.

Do not use a valid tag as proof that data is the latest version or that the caller is authorized to view it.

## 8. Storage Formats Must Support Version Management

An illustrative envelope may contain:

```json
{
  "formatVersion": 1,
  "cryptoProfile": "document-aead-v1",
  "keyRef": "tenant-demo-document-key",
  "wrappedDataKey": "<encoded-wrapped-key>",
  "payload": "<encoded-authenticated-ciphertext>"
}
```

This is an illustrative model, not a mandatory vendor format. Depending on the library, nonce and tag may reside inside the payload or be represented as separate fields. Placeholders contain no real material.

Project requirements must define:

1. The catalog of profiles and versions allowed for reading and writing.
2. Bounded parsing, size checks, and rejection of unsupported data.
3. How keys are selected from the allowed catalog, not from an arbitrary URL or path in the stored record.
4. Which metadata is cryptographically bound.
5. How envelopes and business metadata are updated consistently on write.
6. How data is transitioned without creating an uncontrolled plaintext fallback branch.

A key or profile name in a stored record does not prove it is permitted for the current request. Resolving a key reference must pass through trust policy and tenant/environment scoping.

Do not try decrypting across a sequence of arbitrary profiles and return the first one that parses. Nor treat a parse failure as certain proof that data belongs to an old plaintext format.

## 9. Controlled Write and Read Flows

The pseudocode below expresses the responsibilities of an application-level envelope architecture, not a cryptographic implementation to copy instead of a library.

### Write Flow

```text
storeDocument(identity, documentRef, plaintext):
    authorizeDocumentWrite(identity, documentRef)
    enforceInputAndClassificationPolicy(plaintext)

    profile = selectApprovedProfile(identity, documentRef)
    context = buildExpectedContextFromTrustedState(identity, documentRef, profile)
    keyMaterial = obtainDataKeyUnderApprovedKeyPolicy(profile, context)

    try:
        sealedPayload = approvedEncryption.encrypt(
            keyMaterial.plaintextDataKey,
            plaintext,
            context
        )

        envelope = encodeVersionedEnvelope(
            profile,
            keyMaterial.wrappedDataKey,
            sealedPayload
        )

        persistAccordingToConsistencyContract(documentRef, envelope)
    finally:
        releaseSensitiveMaterialAccordingToRuntimeCapabilities(keyMaterial)
```

### Read Flow

```text
readDocument(identity, documentRef):
    authorizeDocumentRead(identity, documentRef)
    envelope = readEnvelopeForAuthorizedResource(documentRef)
    profile = validateAndResolveAllowedProfile(envelope, identity, documentRef)
    context = buildExpectedContextFromTrustedState(identity, documentRef, profile)
    keyMaterial = recoverDataKeyUnderApprovedKeyPolicy(envelope, profile, context)

    try:
        plaintext = approvedEncryption.decryptAndVerify(
            keyMaterial,
            envelope.payload,
            context
        )
        return exposeOnlyThroughAuthorizedOutput(plaintext)
    finally:
        releaseSensitiveMaterialAccordingToRuntimeCapabilities(keyMaterial)
```

In an actual implementation, ensure data is not used as valid before the corresponding verification step finishes. For streaming, this behavior must follow the guarantees of the chosen primitive and stream format.

The name of a sensitive-material cleanup function is not a promise that the runtime erased every copy in memory. Especially in Java, objects, strings, and runtime activity can create copies beyond direct control. Requirements should reflect practical capabilities, limit retention, and protect diagnostics rather than promising absolute erasure without evidence.

## 10. Data Permissions and Key Permissions Must Be Evaluated Together

One principal may be permitted to retrieve ciphertext without being permitted to decrypt. Another principal may hold key administration permissions without needing to read business contents directly. The design must distinguish these permissions clearly.

Example matrix for the document project:

| Principal | Read stored data | Use decryption key | Administer keys | Purpose |
| --- | --- | --- | --- | --- |
| Document service | Within granted scope | Per profile and policy | Not by default | Serve authorized requests |
| Backup service | Data needed for backup | Only if genuinely required by design | Not by default | Create and verify backups |
| Storage administrator | Per operational duties | Not inferred from storage permissions | Not by default | Manage storage infrastructure |
| Key administrator | Per granted duties | Can be separated from key usage | Per change procedure | Manage key lifecycle |
| Recovery job | Per granted drill/incident session | Exact keys and scope needed for recovery | Not by default | Controlled restore |

This is an example of separation of duties, not a ready-made IAM model for every product. Check whether a principal can grant itself additional permissions or take another path to combine data and key permissions.

### Multiple Tenants Are Not Automatically Isolated Just by Having Multiple Key IDs

One key per tenant can aid separation, yet if the same service is allowed to decrypt every key without checking tenant, distinct key names will not fix cross-access bugs.

Requirements must bind authoritative identity, resource, key reference, and context. A client sending a tenant ID must not be treated as authorizing selection of the corresponding key.

Environment scoping must also be clear: production data and keys should not automatically flow into development environments merely because a restore tool supports it.

## 11. Rotation, Rewrapping, and Re-Encryption Are Different Operations

In a multi-layer key model, "rotated" can refer to several things:

| Operation | What changes | Question to verify |
| --- | --- | --- |
| Selecting a key or version for new writes | Policy for subsequent encryptions | Does new data actually use the approved choice? |
| Replacing key material inside the key service | Current active material per provider mechanism | How is old data read? |
| Rewrapping DEKs | The wrapped copy of the data key | Do data ciphertext and metadata remain consistent? |
| Re-encrypting payloads | Ciphertext and possibly DEK/profile | Is there complete migration, verification, and partial-failure recovery? |

For example, [AWS KMS describes rotation](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html) as changing the active material while continuing to use corresponding material to decrypt older ciphertexts. Therefore, a rotation event must not be treated as proof that every payload and every backup has been re-encrypted.

Project requirements should state triggers, deadlines, and scope for each change type. Triggers may include policy schedules, suspected key exposure, profile changes, or environment moves.

### Migration Requires State and Verifiability

A plan may partition data into version groups, write new data under the target profile, and convert old data via a tracked job. Mid-flight failures, concurrent requests, and records updated while migration runs must all be handled.

Do not rely only on "majority converted" percentages to declare completion if requirements cover the entire dataset. Inventory remaining items, historical copies, and owned exceptions.

During compatibility windows, support for reading old data must have clear format boundaries and deadlines. Do not open a plaintext-guessing branch for every decryption failure.

## 12. Backup and Recovery Must Include Key Dependencies

An existing backup file is insufficient to prove the system can recover. Besides data, the target environment may need the right key material or key service permissions, metadata, format versions, and related configuration.

For a specific product like SQL Server TDE, [Microsoft states requirements to preserve certificates and private keys to reopen protected backups](https://learn.microsoft.com/en-us/sql/relational-databases/security/encryption/transparent-data-encryption#tde-and-backups). Actual dependencies of other platforms must be confirmed per the exact mechanism in use.

A project recovery requirement should state:

1. The dataset and point in time to recover.
2. Which keys or versions remain needed for backups within retention.
3. Who is granted recovery permissions and in which environment.
4. How key permissions are restored without arbitrarily distributing plaintext material.
5. Acceptable recovery time and data loss objectives per system goals.
6. How accurate data is verified without placing sensitive content into test reports.

Drills should run in a controlled environment with appropriate data. Do not treat the application still reading the current database as proof that backups in another region can be opened after losing the primary environment.

### Old Copies Remain Within Requirement Scope

If an old export or backup still stores plaintext, enabling encryption for new data does not automatically protect old copies. Plans must determine how pre-change copies are handled under retention and granted operational permissions.

Do not delete key material still needed for backups simply because active payloads moved to a new profile. Retiring a key for writes and no longer needing it for reads are two distinct milestones.

## 13. When the Key Service or Decryption Operations Fail

Scenarios requiring explicit specification include:

- Key service unavailable or timing out.
- Service identity no longer permitted to use the key.
- Key reference outside the allowed catalog.
- Required key or version unusable in its current state.
- Ciphertext, tag, or context failing checks.
- Stored record missing or having invalid metadata.

A mandatory property in the illustrative design is **not falling back to storing or returning out-of-policy plaintext to preserve availability**.

If data requiring protection cannot be encrypted, the write path must fail per contract or use a pre-approved, protected buffering path. Do not temporarily write plaintext into an uninventoried directory while promising to encrypt it later.

If verification and decryption fail, do not return empty data as if successful, do not substitute an arbitrary old copy, and do not send key details or stored contents in error responses.

### Key Caching Changes Revocation Latency

If the application caches DEKs or material usable for decryption, changing permissions in the key service does not necessarily block operations immediately inside processes already holding that material. Caching decrypted plaintext creates another dependency.

Policies must specify scope, retention duration, and invalidation behavior. Do not promise "key revocation takes effect instantly everywhere" if the design still holds uncontrolled copies of key material or plaintext.

Retry capability must also tie to operation consistency. A timeout while saving an envelope does not prove data was not written; recovery mechanisms must avoid creating duplicates or desynchronizing metadata.

## 14. Key Deletion and Data Deletion Cannot Be Equated

Organizations may use removing decryption capability as part of a data end-of-lifecycle strategy. To be meaningful, one must know which keys actually protect the dataset, where copies of key material exist, and whether plaintext already exists outside that layer.

A key shared across multiple tenants or data groups may be unsuitable for deleting an individual record. Conversely, deleting only a wrapped DEK copy in the active database does not address historical copies that may still hold the same information.

Requirements must define:

- The unit of data to which the deletion policy applies.
- The relationship between that unit and the key system.
- Related backups, replicas, exports, and caches.
- Authorization workflow and dependency checks prior to hard-to-reverse operations.
- Completion evidence and limitations of the conclusion.

Do not run production key-destruction tests to prove the mechanism. Tests impacting recoverability must use test data and test keys in an appropriate environment with defined verification goals.

## 15. Plaintext Still Appears Where Legitimate Use Occurs

When a service is permitted to decrypt for processing, plaintext can enter memory, serializers, responses, processing files, or external libraries. Storage encryption does not reduce responsibility for controlling these paths.

For example, a pipeline decrypting a document and logging full content for diagnostics has created a new storage location. A file converter may write temporary files outside protected volumes. A search index may store overly broad snippets.

Therefore, additional requirements should include:

- Decrypt only the portion of data needed for the authorized task.
- Limit plaintext retention time and read permissions on processing channels.
- Do not put key material or sensitive content into logs/traces by default.
- Manage temp files, dumps, and diagnostics under the inventory.
- Apply authorization and data minimization before constructing responses.
- Protect transit paths between components as data moves.

Encryption also does not necessarily hide all metadata such as size, timestamps, record counts, or access patterns. If those details are sensitive under the threat model, separate requirements are needed rather than assuming ciphertext hides everything.

### Search Needs Are Not a Reason to Swap Cryptographic Mechanisms Arbitrarily

An application may need to search by a protected field. Do not switch to a deterministic mode or create hashes of predictable data merely to make queries work.

Designs for searching protected data must state pattern-leakage possibilities, candidate datasets, and query permissions. If a feature does not need to keep full content, data minimization or changing the business model can be part of the solution.

## 16. Verifiable Security Requirements Template

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| REST-ENC-01 | An inventory exists of storage locations for classified data requiring protection, including copies and derived data | Cross-check data flows against databases, files, backups, exports, and intermediate channels |
| REST-ENC-02 | Each data group has a threat model and an encryption layer matching assumed attacker capabilities | Documentation explicitly noting where plaintext appears and permissions encryption does not replace |
| REST-ENC-03 | Algorithm profiles, libraries, and parameters are controlled; no custom-invented mechanisms | Profile catalog and execution paths match active configuration |
| REST-ENC-04 | Data permissions, key usage permissions, and key administration permissions are separated by duty | Permission testing across different identities in verification environment |
| REST-ENC-05 | Application-stored records have versioned formats and appropriate context binding | Testing invalid metadata, wrong context, and moving stored records across resources/tenants |
| REST-ENC-06 | Nonces and usage limits are managed per profile, including retries and large file handling | Cross-checking library mechanisms, allocation rules, and write paths |
| REST-ENC-07 | Key or verification errors do not create plaintext fallbacks or false-success data | Controlled fault injection checking both storage and output |
| REST-ENC-08 | Rotation, rewrapping, and re-encryption have separate scopes and completion criteria | Reporting by version, backlog, and related copies |
| REST-ENC-09 | Backups are protected and restorable with required permissions, keys, and metadata | Recovery drill in defined target environment |
| REST-ENC-10 | Caching policies for key material and plaintext state revocation impact limits | Measuring behavior when key permissions/usability change under test conditions |
| REST-ENC-11 | Logs, temp files, indexes, and diagnostics do not become out-of-policy plaintext stores | Checks using identifiable synthetic data and appropriate access controls |
| REST-ENC-12 | Retiring or destroying keys includes data/backup dependency checks and dedicated authorization | Dependency records and test evidence on test keys and test data |

These are project specification examples, not certifications of compliance with a legal standard or specific product. Each requirement must be bound to real data, owners, and verification environments.

## 17. Illustrative Acceptance Scenarios

### 17.1. Stored Copy Copied Without Key Permissions

```text
Given:
  A test document within the defined encryption scope.
  A stored copy matching the layer and format under evaluation.
  A test identity lacking permission to recover the required key.

When:
  Attempting to access the stored copy in an authorized verification environment.

Then:
  Plaintext content cannot be recovered through paths within requirement scope.
  No plaintext key material accompanies the stored copy outside policy.
  Conclusions clearly record which storage layer and permissions were tested.
```

### 17.2. Authorized Read and Cross-Tenant Read

```text
Given:
  Documents belonging to tenant A and tenant B.
  A request authorized only for A's document.

When:
  The processing flow encounters a key reference or envelope belonging to B.

Then:
  Policy prevents selecting the key and decrypting merely because metadata self-declares B.
  B's content is not returned.
  A's valid flow still reads the correct data per granted permissions.
```

### 17.3. Ciphertext or Context Altered

```text
Given:
  A document profile authenticating ciphertext and context.
  A synthetic dataset for modification tests.

When:
  Modifying payload, authentication material, or context per test scenario.

Then:
  Content is not used as verified data.
  No fallback to plaintext or unapproved profiles.
  Error responses and logs contain no keys or document content.
```

### 17.4. Key Service Unavailable

```text
Given:
  A write path needing to encrypt data classified for protection.
  No cached material still valid under policy for that operation.

When:
  The key service fails to satisfy the request.

Then:
  The processing path does not store plaintext outside an approved mechanism.
  The client receives an error result per availability contract.
  Success is not reported when data has not been stored as required.
```

### 17.5. Backup Recovery After Key Change

```text
Given:
  A test backup created under a prior profile or key version.
  The system now has a different policy for new writes.

When:
  Performing a restore in an authorized environment per runbook.

Then:
  All dependencies needed to accurately read data per recovery objective are present.
  No need to copy plaintext to out-of-policy locations to complete the test.
  Report identifies which old data/keys still need to be retained.
```

## 18. Technical Evidence and Limits of Conclusions

| Evidence | What it can support | What it does not prove alone |
| --- | --- | --- |
| Encryption-enabled config | Policy declared on a resource | All old data and all copies have finished migrating |
| Platform encryption status | Progress/status of the corresponding layer | Exports or other storage locations share the same protection |
| Successful read-back | Ability to use data along the test path | Unauthorized principals are also blocked properly |
| Missing-key-permission test | One permission boundary works per scenario | All principals and all bypass paths are covered |
| Data-tampering test | Profile detects tested deviations | Data is always latest or business logic is always correct |
| Successful restore | Tested backup and dependencies can recover | All retention points and all target regions are supported |
| No plaintext marker found | Supporting signal for storage-path checks | Complete cryptographic proof solely from byte observation |

Do not judge encryption quality by whether ciphertext "looks random" or just because data was converted to Base64. Evidence must combine profiles, configurations, permissions, behaviors, and actual data paths.

When a transparent encryption layer decrypts automatically for valid clients, a logical export may reflect the authorized read path rather than the physical state of the stored copy. Tests must select the exact boundary to evaluate rather than using one read path to infer conclusions for another layer.

Tests should use synthetic data and permissions granted for the verification environment. Real record contents or real key material should not be put into reports as evidence.

## 19. Maintaining Requirements as the System Changes

When adding an export, search index, queue, or standby region, the team must update the data inventory and key dependencies before considering the new feature to have inherited full protection. When changing providers or libraries, maintain readability for data across versions still within retention.

When service permissions change, evaluate both storage retrieval permissions and decryption permissions. When introducing caches to reduce latency, re-examine revocation effective times. When planning data deletion or key retirement, inspect historical copies and remaining recovery needs.

Encryption at rest meets its goal when stored copies are properly protected against defined attacker capabilities, key usage permissions are controllable, and data remains recoverable as committed. Suitable algorithms, complete data scope, key management, and recovery evidence must form the requirement together; no single component replaces the rest.
