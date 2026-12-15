# Sensitive field encryption

## 1. From data protection goals to acceptance requirements

A system stores customer profiles containing personal identifiers, contact info, and support notes. The database has disk encryption enabled, yet a reporting account can still run queries to extract all personal identifiers. A logical data dump also contains readable values.

A requirement stating “sensitive data must be encrypted” does not specify which risk is mitigated. Disk encryption protects against certain device-loss or physical media-copying scenarios; it does not prevent someone authorized to query through the database engine from seeing the data.

**Sensitive field encryption** places protection mechanisms on specific attributes. In application-layer field encryption designs, the application turns plaintext into ciphertext before writing to storage. Database readers receive only ciphertext unless they also hold permissions or access to decryption keys.

In the Data protection chapter, the job does not stop at picking an algorithm. Security goals and threat models must become concrete requirements on:

- Which fields are encrypted and when.
- Which components hold or use keys.
- Who may request decryption, for which records, and for what purpose.
- How modified or context-swapped ciphertext is detected.
- Effects on search, logging, backup, recovery, and operations.
- Which evidence allows concluding the system meets requirements.

This lesson focuses on application-layer field encryption. If a project uses database or driver column-encryption features, the same boundaries must still be defined: which component sees plaintext, which holds keys, and what evidence proves access is restricted.

## 2. Distinguish controls often lumped together as “encryption”

| Control | Primary effect | Limits to state in requirements |
|---|---|---|
| TLS | Protects data over a properly configured connection | Plaintext still exists at both connection endpoints |
| Disk encryption or TDE | Protects physical storage in corresponding scenarios | Valid read access via database engine may still receive plaintext |
| Application-layer field encryption | Keeps ciphertext in database and covered storage flows | Services authorized to decrypt can still see plaintext |
| Masking | Limits portion of information displayed | Does not prove original values are encrypted at rest |
| Hashing | Produces one-way values for suitable purposes | Does not replace encryption when business logic must recover original values |
| Tokenization | Replaces values with tokens and manages mappings separately | Mapping vault and access rights become critical boundaries |

Do not use reversible encryption to store ordinary login passwords. Passwords require dedicated password hashing with salts and appropriate cost parameters. Personal identifiers that must be read back for business logic are a different problem.

Masking and field encryption can both be necessary: the database stores ciphertext, authorized services return only trailing characters to normal screens, and full-view flows require dedicated permissions. Record read access does not automatically include permission to view every sensitive field.

## 3. Lock down threat model and protection limits

### 3.1. A verifiable objective

Design objective example:

> Logical dumps of the profile database must not contain plaintext of the personal identifier field. Accounts with database read-only privileges, lacking permission to call the decryption service or use keys, cannot recover original values from protected fields using their granted access.

This scope must include primary columns, history records, temp tables, read replicas, exported data, and identified flows. Encrypting a column while storing the same value in an audit table fails the objective.

Do not claim “if the database is breached, data is always safe.” If an attacker also compromises a service identity authorized to decrypt, they can use the decryption path granted to that identity. The threat model must distinguish both possibilities.

### 3.2. Risk and design decision table

| Scenario | Control to specify | Residual limits |
|---|---|---|
| Database read-only account compromised | Encrypt before storage; keep keys separate from data | Metadata, length, and unencrypted fields may still leak |
| User with DB write rights alters ciphertext | Authenticated encryption; integrity error handling | Attacker can still delete data or cause outages |
| Ciphertext copied to another record or tenant | Bind context using AAD | Does not replace record-level authorization |
| Valid old ciphertext overwrites newer version | Anti-rollback mechanism if in threat model | Ciphertext authentication alone does not prove freshness |
| Support account views too much data | Decryption permission by object, field, and purpose | Authorized viewers can still copy plaintext they see |
| Application service compromised | Least privilege, key scoping, monitoring, isolation | Field encryption does not protect plaintext inside that process |
| Keys or KMS unavailable | Failure policy, redundancy, backups, recovery drills | Never trade off by falling back to plaintext storage |

Encryption does not fully solve availability. Ciphertext can be deleted, keys can be lost, and decryption requests can be denied. These risks belong in recovery requirements.

## 4. Field inventory and full data lifecycle

For each field, record at least:

| Attribute | Example description |
|---|---|
| Business name | Customer personal identifier |
| Sensitivity and impact | Directly linkable to an individual |
| Read-back need | Only authorized verification flow needs full value |
| Input sources | Profile ingestion API and controlled import tasks |
| Storage or copy locations | Database, change history, queues, backups, export files |
| Plaintext usage points | Verification service and full-view permissioned screens |
| Query needs | Exact match; no sorting or range queries required |
| Retention period | Per project-approved data policy |
| Owners | Business team and control-accountable team |
| Evidence | Write-flow checks, decryption authorization, recovery |

Do not log the same value “for easier support” after deciding to encrypt it. Inventories must follow real paths, not just column names.

Data contract decisions must also be clear:

- Are absent values and empty strings treated differently?
- Which types, max lengths, and Unicode representations are accepted?
- Does normalization occur before encryption or only before building search indexes?
- Does the API return the full value, masked value, or omit the field?
- How does deleting a record affect indexes, caches, and copies?

Authenticated encryption increases storage size due to nonces, tags, and metadata. Base64 expands representation further. Calculate byte budgets after encoding rather than looking only at input character counts.

## 5. Reference architecture and key boundaries

A reference architecture can be described as:

```text
Authenticated caller
        |
        v
API checking object, field, and purpose permissions
        |
        v
Sensitive data processing service
        |                        |
        |                        +--> Key management service
        |                             using workload identity
        v
Database: ciphertext + metadata + wrapped DEK
```

Plaintext exists at ingestion points and during necessary business operations. The goal is bounding the time, components, and permissions able to access plaintext—not claiming plaintext never exists.

A common pattern is **envelope encryption**:

1. Use a data encryption key (DEK) to encrypt a field or defined group of data.
2. Use a key encryption key (KEK) inside the key management service to wrap the DEK.
3. Store ciphertext and the wrapped DEK with required metadata.
4. On read, authorized components request unwrapping the DEK and decrypt data within context.

The KEK never needs to leave the key management service in this pattern. Plaintext DEKs can appear in application memory if the application performs data encryption itself; requirements must acknowledge and control that point.

DEK granularity is an architectural decision. One DEK shared across many records simplifies operations yet enlarges blast radius on key compromise and nonce-management demands. Per-tenant, per-group, or per-record DEKs carry different costs and isolation properties. Do not assume every system must have a separate key per field.

Keys and ciphertext must have distinct access boundaries. If a single dump contains both ciphertext and plaintext DEKs, renaming the key column adds no protection.

## 6. Specifying authenticated encryption and nonce rules

### 6.1. Select an approved suite

Field encryption must protect both confidentiality and tamper detection. A suitable choice in many designs is Authenticated Encryption with Associated Data (AEAD).

Example project configuration:

```text
suite: AES-256-GCM
nonceLength: 12 bytes
authenticationTagLength: 16 bytes
plaintextEncoding: UTF-8
```

This is an illustrative configuration, not a universal requirement for every product. Projects must lock down corresponding libraries, providers, formats, and protocol versions. Do not build custom cryptography or stitch primitives together when libraries provide vetted mechanisms.

Never use AES-ECB for data fields. Never use an encryption-only mode lacking integrity authentication while still claiming to detect all tampering.

### 6.2. Nonces must be managed per actual key

With AES-GCM, never reuse the same nonce for distinct encryptions under the same key. Nonces need not be secret, yet non-reuse is a core security requirement.

If using 96-bit random nonces, generate them via a suitable cryptographic random source. Randomness does not guarantee zero collisions absolutely; cap invocations per key per evaluation of the suite and system scale.

Operational requirements must account for:

- Multiple instances sharing one DEK.
- Retries, record updates, and migrations.
- Process restarts, snapshot restores, and environment cloning.
- Total encryption calls over a key's lifetime.
- Ability to monitor and rotate keys before exceeding usage budgets.

If using counters for nonces, solve cross-instance uniqueness and state recovery. In-memory counters that reset on restart are insufficient.

When updating values or re-encrypting under different AAD, generate a fresh nonce per the chosen mechanism. Never use the record ID directly as a nonce just because the ID is unique: the same record can be encrypted multiple times under the same key.

## 7. Binding ciphertext to the right context with AAD

**AAD** (Additional Authenticated Data) is authenticated alongside ciphertext without being encrypted by the AEAD operation. It is useful for binding data to business context.

Example context for a field:

```text
applicationDomain = customer-profile
payloadVersion    = 1
dataSchemaVersion = 3
tenantId          = tenant-a
recordId          = customer-1042
fieldName         = personalIdentifier
```

The service must construct AAD from trusted context: verified tenant, accessed record ID, and code-controlled field name. Do not take all AAD fields from the client or from the database envelope itself and assume they accurately describe the target object.

If customer A's ciphertext is copied to customer B, B's decryption service must supply B's AAD. The tag must fail verification because context changed.

### 7.1. AAD representation must be unambiguous

Simple string concatenation can allow different tuples to yield identical byte sequences. Canonical encoding is needed: e.g., fixed field order with explicit component lengths.

Encrypting and decrypting parties must agree on types, encoding, order, defaults, and versions. Never rely on arbitrary JSON key ordering or locale-dependent date formatting.

If changing tenant, ID, or field name is an authorized business operation, provide a flow that decrypts under the old context and re-encrypts under the new context. One cannot simply copy ciphertext to a new location and expect it to stay valid.

### 7.2. AAD does not perform authorization or anti-rollback

AAD binds data to context; it does not decide whether the caller is authorized to view data in that context. Authorization still runs before decryption.

Valid old ciphertext with the same AAD will still authenticate successfully. If the threat model includes rollback by someone able to modify the database, add latest-version verification against a trusted state source.

Putting a version number inside the same record is insufficient if an attacker can restore both old ciphertext and old version number together. Freshness sources must be designed against that capability.

AAD may be stored or visible as metadata. Never place secrets or full personal data inside AAD and assume they are hidden.

## 8. Storage formats need versioning and bounds

An illustrative envelope:

```json
{
  "version": 1,
  "suite": "AES-256-GCM",
  "dataSchemaVersion": 3,
  "keyRef": "profile-kek-generation-7",
  "wrappedDek": "<base64 of wrapped DEK>",
  "nonce": "<base64 of 12-byte nonce>",
  "ciphertextAndTag": "<base64 of ciphertext with tag>"
}
```

Angle-bracketed values are descriptions, not test ciphertext. This is an illustrative design format.

Parser and crypto-adapter requirements must specify:

- Accept only versions and suites within a server-controlled allowlist.
- Bound envelope and field sizes before large allocations or key-service calls.
- Validate Base64 representation, nonce length, and minimum ciphertext-plus-tag length.
- Route `keyRef` only to keys permitted for the workload, environment, and purpose.
- Never treat a record's `keyRef` as an arbitrary URL or call to an external service.
- Reconstruct expected context; verify the tag and return plaintext only after full authentication succeeds.
- Define policies for reading legacy versions and rejecting retired versions.

Metadata affecting how data is interpreted, such as protocol and schema versions, must be bound by appropriate authenticated design. Never let a database-editable field select a weaker decryption branch.

DEK wrapping must protect wrapped-key integrity and use appropriate context if the key service supports it. Metadata that must change during rewrap should be separated from immutable context bound in data ciphertext AAD; otherwise changing it may require re-encrypting data.

Do not log full envelopes as a substitute for avoiding plaintext logging. Ciphertext, `keyRef`, and metadata also require access governance, retention limits, and linkability management.

## 9. Write, read, and error-handling flows

### 9.1. Write flow

1. Authenticate caller and verify permission to edit the object and sensitive field.
2. Validate input type, length, and business rules.
3. Determine tenant, record ID, and schema version from trusted sources.
4. Select or generate DEK per decided granularity; select suite from server policy.
5. Allocate nonce and build canonical AAD.
6. Encrypt via library; construct versioned envelope.
7. Persist ciphertext, metadata, and permitted derived indexes consistently.
8. Emit events or write audits with minimal data; never put plaintext into outboxes.

If record IDs are database-generated, design how to obtain a stable ID before building AAD or use another immutable identifier. Never drop `recordId` from context binding merely for write-flow convenience.

If encryption or key wrapping fails, the field write must fail per contract. Never silently fall back to a plaintext backup column.

### 9.2. Read flow

1. Authenticate caller and verify object, field, tenant, and purpose permissions.
2. Read ciphertext, validate structure, and choose keys allowed by policy.
3. Construct AAD from current access context.
4. Unwrap DEK or use an authorized key-management operation.
5. Decrypt and authenticate completely; on failure, return no plaintext.
6. Return only the representation granted to the caller: full, masked, or field omitted.
7. Record sensitive access event per the feature's audit requirements.

Read paths via batches, exports, support tools, and background jobs must undergo equivalent controls. Protecting only the user-facing API does not stop an over-privileged job from exporting everything.

### 9.3. Error contract

| Scenario | Behavior to specify |
|---|---|
| Caller lacks permission | Deny before decryption; do not call key-unwrap path for that field |
| Invalid tag or AAD mismatch | Return no plaintext; record integrity error with minimal metadata |
| Unrecognized version or suite | Reject per policy; do not guess or downgrade |
| Key service timeout | Apply timeout, bounded retry, and chosen error contract |
| Key disabled | Stop read paths needing that key; alert operations per defined mechanism |
| Malformed envelope | Controlled rejection without leaking stack traces or key material |

Distinguish integrity errors from genuinely absent data. Returning an empty string on decryption failure can cause business logic to overwrite data or make wrong decisions.

External error messages must avoid details aiding probing or revealing key internals. Internal observability must still classify causes adequately for remediation without logging plaintext.

## 10. Java example at the AEAD boundary

The snippet below illustrates AES-GCM operations via Java's cryptographic API. It assumes a valid DEK, a nonce allocated per policy, and AAD constructed from trusted context.

```java
// Required imports:
// javax.crypto.Cipher
// javax.crypto.SecretKey
// javax.crypto.spec.GCMParameterSpec

// Inputs supplied by service layer:
// SecretKey dek;          // AES-256 key in the illustrative configuration
// byte[] nonce;           // 12 bytes, never repeated under the same key
// byte[] aad;             // canonical context
// byte[] plaintextUtf8;   // valid data per contract

Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
encryptor.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(128, nonce));
encryptor.updateAAD(aad);
byte[] ciphertextAndTag = encryptor.doFinal(plaintextUtf8);

// On read path: nonce comes from validated envelope;
// aad is reconstructed from the record's expected context.
Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
decryptor.init(Cipher.DECRYPT_MODE, dek, new GCMParameterSpec(128, nonce));
decryptor.updateAAD(aad);
byte[] verifiedPlaintext = decryptor.doFinal(ciphertextAndTag);

// Use verifiedPlaintext only after doFinal completes successfully.
```

In `GCMParameterSpec`, `128` is the tag length in bits, corresponding to 16 bytes. Used this way, the provider's output contains ciphertext followed by the tag; storage formats must match this representation.

If the tag is invalid, the decryption path must handle the authentication error with no fallback using unauthenticated data. Never consume intermediate output from a decryption stream before tag verification completes.

This snippet does not implement authorization, nonce generation, key management, AAD encoding, versioning, or auditing. Those belong to service design with dedicated tests. Nor is it a complete utility class to copy into production.

Plaintext DEKs and plaintext data can reside in memory. In Java, never promise that clearing a `String` variable or assigning `null` guarantees wiping every copy from memory. Minimize copies, limit retention time, and control heap dumps, core dumps, and diagnostic privileges according to risk.

## 11. Search, indexes, and information that can still leak

### 11.1. Never sacrifice protection goals to preserve legacy queries

Randomized encryption makes two equal values produce different ciphertexts. Therefore, legacy equality, prefix, range, sort, or full-text queries cannot be expected to keep working on ciphertext.

If the proposed solution is adding a plaintext search column, re-evaluate the objective. Data is no longer protected against database read accounts under the initial requirement.

Options include reducing search functionality, using a search service with controlled boundaries, tokenization, or derived indexes tailored to a specific need.

### 11.2. Keyed exact-match indexes

A blind index for equality can use a keyed MAC over canonical representations of values, with appropriate domain and tenant binding. Design-level example:

```text
indexInput = canonicalEncode(
    purpose = personal-identifier-exact-match,
    tenantId,
    normalizedValue,
    indexVersion
)

searchToken = HMAC(indexKey, indexInput)
```

Never replace canonical encoding with ambiguous concatenation. Never reuse raw data-encryption keys for indexing. Index keys must have separately specified purpose, access permissions, and lifecycle; if using key derivation, use an approved mechanism.

Unhashed or unkeyed hashes of small-domain data can be probed via candidate lists. Keyed HMAC prevents database-only holders from computing tokens for all candidates without the key, yet does not erase all risks:

- Tokens reveal equality within the designed scope.
- Frequencies and relationships across records can still leak.
- Abused search APIs can act as candidate-checking oracles.
- Compromised index keys allow recomputing tokens for guessable values.
- Wrong normalization can map distinct business values to the same input token.

After matching candidates, the service still checks permissions, decrypts, and verifies values per contract. Explicitly decide behavior for multiple candidates or index–ciphertext mismatches.

Normalization is a business decision per data type. For example, do not strip diacritics or lowercase every value just for search convenience.

### 11.3. Length and metadata

Field encryption does not hide length, update timestamps, field presence, record counts, or equality relationships created by indexes. If those properties are sensitive under the threat model, evaluate suitable mechanisms such as well-designed padding.

Do not invent ad-hoc padding and treat it as a complete fix. It introduces costs, decoding rules, and limits requiring verification.

## 12. Key lifecycle, rotation, and migration

### 12.1. Distinguish rewrapping from re-encrypting data

| Operation | What changes | What must not be assumed |
|---|---|---|
| Rotate KEK and rewrap DEK | DEK protection layer and corresponding metadata | Data ciphertext has not necessarily changed |
| Rotate DEK and re-encrypt field | Data key, nonce, and ciphertext | Old backups have not necessarily been updated |
| Rotate index key | Search tokens and index version | Legacy search flows may stop working |
| Change suite or AAD version | Read/write protocol and potentially all ciphertext | Old readers may not understand new data |

Rewrapping may avoid decrypting and re-encrypting every field if envelope design and key services support it. Still, verify compatibility of authenticated contexts and `keyRef` policies rather than assuming all metadata can change independently.

### 12.2. Key states and permission policies

Distinguish ability to encrypt new data, ability to decrypt historical data, disabled state, and destroyed state. Exact states depend on the platform, while application contracts must stay clear.

Write services use only keys or generations permitted for encryption. Read services may need a bounded set of historical versions during transitions. Never try every key in the system to guess which one reads a record.

Separating key-lifecycle administration from data-read rights is a useful control. Also evaluate policy-modification rights that could self-grant access; merely naming two separate roles does not prove self-escalation is blocked.

In-memory DEK caches reduce latency yet affect responsiveness on permission revocation or key deactivation. Specify TTL, capacity bounds, process permissions, and maximum time a plaintext DEK can remain usable after revocation.

### 12.3. Migrating existing plaintext data

A migration plan can include:

1. Finalize schema, versions, parsers, and compatible read paths for the transition window.
2. Update write paths so no new plaintext records appear outside migration policy.
3. Encrypt legacy data in batches with checkpoints and access controls.
4. Verify counts, errors, AAD contexts, and readability on test data.
5. Handle indexes, CDC, replicas, history tables, temp files, and backups within agreed scope.
6. Remove plaintext read paths once completion criteria pass.
7. Reduce or remove migration privileges upon completion.

If two data forms coexist temporarily, set a deadline and concrete exit criteria. A plaintext column kept “for rollback” must not persist indefinitely without being logged as an open risk.

Migrations must be idempotent by design. Never double-encrypt ciphertext as if it were plaintext because record status wasn't checked.

## 13. Logging, backups, recovery, and deletion

### 13.1. Observability without leaking content

Audits may need actor or workload, action type, purpose code, object reference, permission decision, key generation, and result code. Each audit field must be assessed for sensitivity and retention.

Never log plaintext, plaintext DEKs, credentials, or full requests holding sensitive data. Also inspect exceptions, tracing, APM, dead-letter queues, caches, and debug files within feature scope.

A “decryption succeeded” event does not prove a user saw the data; a “request succeeded” event does not prove no unauthorized decryption occurred. Audit requirements must clarify what each event represents.

### 13.2. Backups must pair with key recoverability

Database backups containing ciphertext cannot restore service if required keys are lost. Conversely, backups containing both plaintext DEKs and data defeat boundary separation.

Recovery plans must specify:

- Key generations needed to read data at each retained backup point.
- Permissions and procedures to grant access in recovery environments.
- Integrity checks and AAD context reconciliation.
- Data protection during drills outside the primary environment.
- RTO and RPO measurement conditions for encrypted flows.
- Re-restricting permissions and disposing of restored copies after drills.

A meaningful drill reads sample encrypted data across retained key generations using authorized identities. Meanwhile, backup-read-only identities must have no path to obtain plaintext on their own.

### 13.3. Data deletion and limits of crypto-shredding

Key destruction can render ciphertext undecryptable if no key copies or alternate recovery paths remain. This condition must be verified, not inferred solely from changing an alias.

A DEK shared across many records cannot be destroyed to delete a single record while keeping remaining records readable. A wrapped DEK deleted from the live database may still persist in backups; if the corresponding KEK remains usable, historical data can still be read.

Distinguish deleting from live systems, backup retention expiration, revoking permissions, and destroying key material. Never use one action to claim every form of data deletion is complete.

## 14. Sample security requirements

The following codes are examples for specifications. Projects must replace field names, scope, thresholds, and environments with finalized values; never leave key decisions as “to be considered.”

| ID | Verifiable requirement | Acceptance evidence |
|---|---|---|
| SFE-01 | All in-scope `personalIdentifier` write paths store only encrypted envelopes in database, history, and outbox | API, import, batch tests; inspect stores using synthetic markers |
| SFE-02 | Cipher suite and version allowlist are fixed server-side by policy; data cannot select outside algorithms | Tests with unsupported suites/versions and deployment configs |
| SFE-03 | Nonces are never reused under the same DEK; allocation strategy and key budgets cover multi-instance, retry, and restart | Nonce allocation design, key lifecycle configs, and operational tests |
| SFE-04 | Ciphertext binds to chosen domain, tenant, record, field, and schema version | Swapping ciphertext across contexts fails authentication |
| SFE-05 | Callers decrypt fields only after object, field, and applicable purpose permissions pass | Role/tenant/purpose matrix; verify key unwrap is not called when denied |
| SFE-06 | Invalid tags, AAD, and envelopes yield no plaintext output and never fall back to plaintext storage | Corrupt each component; inspect responses, DB, and events |
| SFE-07 | Plaintext DEKs are never durably stored in databases, config files, or operational artifacts in scope | Audit configs, key-wrapping flows, and listed stores |
| SFE-08 | `KeyRef` maps only to permitted keys and environments; callers cannot specify out-of-scope keys | Invalid `keyRef`, cross-tenant key, and cross-environment key tests |
| SFE-09 | In-scope logs, traces, errors, durable caches, and DLQs contain no field plaintext | Check channels using synthetic markers and error paths |
| SFE-10 | Search uses only approved derived mechanisms with accepted leakage policies | Index design, search authorization, and verify no auxiliary plaintext exists |
| SFE-11 | Key rotation creates no new data under write-retired generations; legacy data reads per policy | Cross-generation read/write tests and migration report |
| SFE-12 | When KMS fails, times out, or permissions revoke, system upholds error contract without storing or returning unauthorized plaintext | Fault injection; inspect database, queues, responses, and telemetry |
| SFE-13 | Retained backups have controlled recovery paths for both data and corresponding keys | Restore drill across multi-generation keys measuring RTO/RPO |
| SFE-14 | Permission revocation, key caching, and key destruction have observable effective deadlines and conditions | Cache/TTL tests, revoked identities, post-change accessibility checks |
| SFE-15 | Migration completion means no active plaintext paths remain outside documented exceptions | Migration coverage report, read/write paths, and remaining copies |
| SFE-16 | Size limits, key-call latency, and operational budgets are defined before acceptance | Boundary-size, load, and failure tests in finalized environment |

Concretizing SFE-12:

> When unable to unwrap a DEK within the service timeout budget, the profile-update API returns an error per contract without committing changes to `personalIdentifier` and without emitting events containing plaintext. Unrelated fields may update independently only if transaction contracts allow and corresponding tests are defined.

Performance specification example for a project: at 200 requests/second, with finalized synthetic payload sizes and documented cache state, added p95 latency on the field-read path does not exceed 25 ms in cache-hit scenarios. Cache-miss, timeout, and key-rotation scenarios have separate benchmarks and thresholds. These figures illustrate how to write measurable requirements, not cryptographic security thresholds or guarantees for every architecture.

## 15. Risk-based test matrix and conclusion criteria

| Case group | Action | Expected result |
|---|---|---|
| Happy path | Encrypt then read back valid synthetic data | Business value recovers accurately within permitted context |
| Randomization | Encrypt same value multiple times with freshly allocated nonces | Decrypts properly; test data shows no nonce reuse |
| Integrity | Flip bytes in ciphertext or tag | Decryption fails; returns no plaintext |
| Wrong key | Use another DEK in isolated test | Authentication fails with no fallback |
| Wrong context | Swap ciphertext across tenants, records, or fields | Fails to decrypt at target location |
| Authorization | Caller in same tenant lacking field-view permission | Denied before decryption path |
| Tenant isolation | Tenant A caller requests tenant B data | Returns no data; performs no key unwrap for that request |
| Versioning | Out-of-allowlist suite/version and invalid metadata | Controlled rejection |
| Data boundaries | Null, empty, Unicode, max size, and oversized inputs | Matches contract; no column overflow or unbounded allocation |
| Dependency faults | Timeouts, missing permissions, or disabled keys | Policy-compliant failure; no fallback plaintext |
| Logging | Exercise both success and error branches with markers | Plaintext markers absent from forbidden channels |
| Key rotation | Read legacy data, write new data, and run migration | Uses permitted keys only; no read loss in supported scope |
| Backups | Restore data spanning multiple key generations | Readable by valid identities; DB-read-only identity stays restricted |
| Search | Query by token and check permissions on candidates | Right semantics, right tenant, no auxiliary plaintext |
| Revocation | Decrypt before and after revocation, including warm cache | Effective window matches measured policy |

A single “encrypt then decrypt returns original” test covers only a tiny fraction. Test tags, AAD, authorization, parsers, versioning, error paths, and operations.

Likewise, sampling many non-colliding nonces does not mathematically prove the mechanism never collides. Evaluate nonce-allocation design, key scope, and operational limits. Testing helps uncover implementation defects without replacing collision-risk analysis.

When verifying absence of plaintext in storage or logs, document observed sources and branches. Not finding a marker in one log file does not prove the entire system stores zero plaintext anywhere.

Mark PASS only when tests reach verification points and collect sufficient evidence. If error branches went unobserved, KMS was unavailable, or restores were not run, outcomes must reflect untested or insufficient evidence.

## 16. Case study: multi-tenant customer profiles

A platform has three user groups:

- Support staff need to view names and masked personal identifiers.
- Verification staff need to view full personal identifiers for assigned cases.
- Reporting teams need only profile counts by status.

Primary risks are reporting accounts reading the entire database, support staff using APIs to read full values, and ciphertext copied across two tenants.

### 16.1. Design decisions

The database stores encrypted envelopes for `personalIdentifier`. Reporting accounts have no permission to use keys or call decryption paths. Support flows receive masked data per design; never grant bulk decryption rights merely to render list screens.

If masked data is stored separately, include it in the data inventory and evaluate disclosed information. Encrypting the full field does not make separately stored masked portions non-sensitive.

The verification service checks roles, assigned case scope, and tenant prior to decryption. AAD binds ciphertext to tenant, record, and field name. Audits record full-view actions with purpose codes and controlled record references.

Exact-match lookup needs are served via a separately keyed index after leakage assessment. Statistical reports use minimal required data without passing through decryption by default.

### 16.2. Goal, design, and test traceability

| Risk | Requirements | Implementing components | Acceptance cases |
|---|---|---|---|
| DB dump exposes personal identifiers | SFE-01, SFE-07, SFE-09 | Encryptor, key management, storage flows | Inspect dumps and storage channels with synthetic data |
| Support views full values | SFE-05 | Field-access policy and API responses | Support caller denied full-view path prior to decryption |
| Ciphertext copied to another tenant | SFE-04, SFE-06 | AAD builder and AEAD adapter | Swap ciphertext; authentication fails |
| Key incident loses data | SFE-11, SFE-13 | Key and recovery procedures | Restore pre-rotation data with authorized identity |
| Search creates auxiliary plaintext | SFE-10 | Index and query services | Inspect storage, tokens, search permissions, candidate matching |

The architecture achieves stated objectives only when all corresponding data-usage paths are verified. If an internal support tool still exports plaintext outside policy, a protection boundary is missing even if cryptographic primitives work properly.

## 17. Specification exercise

An HR system must store payroll bank-account details and identity document numbers. Accounting needs to export payroll details, support needs only the last four characters, and a nightly sync job currently logs full requests.

Complete the following tasks:

1. Write two protection objectives specifying attacker capabilities and protection limits.
2. Build a data copy inventory including logs, queues, export files, and backups.
3. Choose DEK granularity; explain blast radius and operational cost.
4. Define AAD, canonical encoding, and the flow when a record transfers tenants.
5. Write decryption-permission requirements for support, accounting, and background jobs.
6. Finalize search policy and acceptable derived leakage.
7. Write error contracts for KMS timeout, invalid tag, and disabled key.
8. Design migration without leaving auxiliary plaintext columns around indefinitely.
9. Choose at least six test cases with clear observation points and oracles.
10. Describe a recovery drill alongside key destruction or revocation conditions.

A strong specification lets developers know where to place controls, testers know what behavior is right, and operators know how to handle incidents without breaking data protection goals.
