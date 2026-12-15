# Data pseudonymization

## 1. What problem does data pseudonymization solve?

**Data pseudonymization** replaces one or more identifiers with substitute values, called pseudonyms, to reduce the ability to tie processed data back to original identities. For instance, an analytics store holds `learner_pseudo` instead of operational emails or account IDs. This aligns with [NIST's definition of pseudonymization](https://csrc.nist.gov/glossary/term/pseudonymization).

Pseudonymization helps when multiple events of the same subject must be analyzed while most processors do not need to know who that person is. However, dropping names and emails does not automatically make data anonymous. Mapping tables, secret keys, permission to call transformation services, or auxiliary data can still identify subjects.

In the Data protection chapter of the security requirements module, the main question is: **who is permitted to link which data, within what scope, by what mechanism, and how must that be proven?** Picking a transformation function is only part of the answer.

After this lesson, learners can:

- Distinguish pseudonymization from display masking, encryption, and anonymization.
- Choose pseudonym stability scope based on processing purpose and threat model.
- Specify protections for keys, mapping tables, and re-identification permissions.
- Write testable requirements for data pipelines, lifecycle, and incident response.

All names, identifiers, durations, and thresholds in the examples below belong to a hypothetical system; they are not universal thresholds.

## 2. Distinguish easily confused concepts

| Concept | Illustrative objective | What needs verification |
|---|---|---|
| Pseudonymization | Analyze by subject without giving analysts original identifiers | Are linkage scope, auxiliary info, and access rights actually constrained? |
| Display masking | UI shows only part of an address or phone number | Do APIs, exports, DOM, and logs still expose full values? |
| Encryption | Protect content with keys | Who can decrypt, and is data decrypted where unnecessary? |
| Anonymization | Reduce identifiability per risk model of data use or publication | Were identifiability and linkage with other data assessed? |
| Authorization | Decide which subject may read or perform actions | Are permissions checked per resource and tenant? |

Measures can work together. For example, mapping tables are encrypted; analysts read only pseudonymized datasets; operational UIs also mask pseudonyms when full display is unnecessary.

A pseudonym is not an access token. Knowing `learner_pseudo` must not grant access to a learner's profile. An API accepting pseudonyms still requires authentication, authorization, and tenant checks like any other API.

Nor should every internal code be treated as a properly protected pseudonym. Account IDs shared across CRM, public URLs, logs, and analytics warehouses become convenient identity bridges.

## 3. Scenario: learning progress analytics

A learning platform wants to measure weekly course completion rates. Analysts need to join events for the same learner within a tenant, without needing emails, real names, or operational account IDs.

Illustrative input event:

```json
{
  "tenantId": "tenant-demo-a",
  "accountId": "account-demo-17",
  "email": "learner17@example.invalid",
  "courseId": "course-java-demo",
  "occurredAt": "2026-01-12T09:42:13Z",
  "eventType": "LESSON_COMPLETED"
}
```

Illustrative target record:

```json
{
  "tenantId": "tenant-demo-a",
  "learnerPseudo": "ps_v3_example_only",
  "courseId": "course-java-demo",
  "eventWeek": "2026-W03",
  "eventType": "LESSON_COMPLETED"
}
```

`ps_v3_example_only` only illustrates formatting, not valid cryptographic output. Converting timestamps to weeks is a separate granularity-reduction step, not an automatic effect of pseudonymization.

Decisions to lock before implementation:

1. Is the pseudonym stable across all progress-tracking reports or only within one analysis run?
2. May the same account across two tenants be linked?
3. May learning data be joined with marketing campaigns?
4. Who is allowed to look up the original account for support or investigation?
5. How are exports, backups, and test environments handled?

If business requirements need only group counts, consider outputting aggregated data instead of creating a person-level dataset with stable pseudonyms. Do not introduce long-term linkability merely because the technique is convenient.

## 4. Threat model and auxiliary information

Pseudonymization must tie to a specific adversary and protection boundary. No single guarantee covers every compromise scenario.

| Risk code | Scenario | Consequences to limit |
|---|---|---|
| R1 | Recipient obtains pseudonymized export | Identification via leftover identifiers or auxiliary data |
| R2 | Processor knows a list of likely emails or phone numbers | Guessing inputs and matching pseudonyms |
| R3 | Two parties receive the same system-wide stable pseudonym | Joining two datasets beyond approved purpose |
| R4 | Analyst account calls mapping service or reads keys | Bulk re-identification |
| R5 | Pipeline fails and falls back to outputting original data | Identifier leakage in destination stores or staging |
| R6 | Backup restore or old data replay | Resurrecting deleted mappings or restricted linkages |
| R7 | Race conditions, collisions, or wrong normalization | Merging two subjects' data or splitting one subject into multiple profiles |

Assets needing protection include original identifiers, mapping tables, keys, transformation-call permissions, re-identification permissions, the pseudonymized dataset itself, and metadata aiding joins across datasets.

A **quasi-identifier** is an attribute that can aid identification when combined with other attributes; see [NIST's definition](https://csrc.nist.gov/glossary/term/quasi_identifier). In this example, overly fine study timestamps, small courses, or free-text descriptions can make a record easy to match against external info.

Therefore, requirements do not stop at swapping `accountId`. Evaluate the entire field set, joinability, and access conditions. If an adversary compromises both the analytics store and mapping vault, mapping-based pseudonymization no longer provides the expected boundary between them.

## 5. Pseudonym scope is an architectural decision

### 5.1. Stability and linkability

Stable pseudonyms enable joining events over time, while also letting recipients track the same subject longer. These two goals require an explicit trade-off.

A profile might specify:

```text
scope = tenant + approved purpose + data generation
```

For example, `learning-progress` and `marketing-analysis` are two separate purposes. Without permission to join both purposes, the system must use separate namespaces, keys, or mappings accordingly, while controlling other join paths.

Changing pseudonyms between two datasets removes only one direct bridge. Remaining attributes may still allow linkage; do not claim different pseudonyms mean datasets are impossible to link.

### 5.2. Who decides the scope?

A trusted service must determine tenant and purpose from workload identity and policy. Do not blindly accept caller-supplied `purpose` values and issue pseudonyms for arbitrary domains.

If an analyst can invoke another department's profile with any identifier they guess, separating profiles loses nearly all meaning.

Environments must also be specified. Do not use production keys, mappings, or stable pseudonyms to create test data if the goal is isolating dev environments from real identities.

### 5.3. Changes to original identifiers

Emails can change or be reassigned. If the goal is tracking the same account over time, input should usually be the stable internal account ID from the authoritative source rather than email.

Specify handling for merges, splits, account deletion followed by recreation, and tenant transfers. Never merge two subjects simply because the same email string appeared at different times.

## 6. Choose mechanisms by need, not by algorithm name alone

ENISA analyzes pseudonymization techniques and policies alongside attacks such as dictionary probing and brute force; see [Pseudonymisation techniques and best practices](https://www.enisa.europa.eu/publications/pseudonymisation-techniques-and-best-practices). Choices below are illustrative designs for the learning scenario and must be tailored to each system's risk model.

| Mechanism | Suitable when | Additional requirements to specify |
|---|---|---|
| Random token and mapping vault | Need stable substitute IDs with controlled reverse lookup | Cryptographic randomness, uniqueness, consistency, mapping access control |
| Context-scoped HMAC over identifier | Need repeatable stable pseudonyms without storing mappings for transforms | Secret key, domain separation, input normalization, transform service restrictions |
| Key-managed encryption transform | Need input recovery via decryption permission | Cryptographic profile, key management, context auth, decryption controls |
| Direct hash of predictable identifiers | Insufficient to resist guessing in this example | Must change design rather than lengthening hash output |

### 6.1. Why `SHA-256(email)` is insufficient

A party knowing candidate emails can hash each email and compare. They do not need to invert the hash function to find a likely match.

Adding a public salt does not stop anyone holding the salt from testing candidates. Salts can serve specific purposes in a design, but must not be described as a secret key recipients lack.

Never invent `hash(secret + identifier)` and treat it as equivalent to a standard keyed-hash construction. If choosing HMAC, use vetted cryptographic libraries and approved profiles; [RFC 2104](https://www.rfc-editor.org/rfc/rfc2104.html#section-2) defines HMAC construction from hash functions and secret keys.

### 6.2. HMAC also needs usage boundaries

HMAC has no decryption operation returning the input. However, a party holding the key can compute pseudonyms for candidates and compare. A party without the key allowed to call the transform service arbitrarily can also exploit it as an oracle to probe identifiers.

Thus, protecting the key while leaving a transform API open to analysts still fails R2 and R4. Rate limits help curb abuse; call permissions and source-data scoping are essential parts of the contract.

## 7. Example scoped HMAC profile

The illustrative profile chooses HMAC-SHA-256 with a cryptographically generated 256-bit secret key, using the full 256-bit output encoded in base64url. This is a choice for the example, not a claim that every problem needs the same parameters.

```text
createPseudonym(workloadIdentity, sourceRecord):
    policy = authorizeProfile(workloadIdentity, sourceRecord.tenant)
    require sourceRecord belongs to the authorized source

    subject = canonicalInternalAccountId(sourceRecord.accountId)
    message = lengthPrefixedUtf8Encode(
        "learning-pseudonym",
        policy.profileVersion,
        policy.tenant,
        policy.purpose,
        policy.dataGeneration,
        subject
    )

    keyHandle = approvedKeyHandle(policy.keyVersion)
    tag = HMAC_SHA256(keyHandle, message)
    return policy.publicVersionPrefix + base64url(tag)
```

Pseudocode shows the contract, not a library implementation. `lengthPrefixedUtf8Encode` encodes each field with explicit length, avoiding ambiguities like concatenating `ab` + `c` vs. `a` + `bc`. Normalization, encoding, and versioning must match across producers.

Accompanying requirements for the profile:

- Never write keys into source code, public configs, target datasets, or logs.
- Never export raw keys to consumers; key usage permissions are scoped by workload and profile.
- Tenant, purpose, and version are determined from trusted policy.
- Do not truncate outputs to fit database columns without evaluating collisions.
- Never turn pseudonyms into authentication proof or access credentials.
- Maintain test vectors for encoding and stability within the same profile.

Checking “two distinct inputs produce two distinct outputs” on a sample set does not prove zero collisions. Output length, expected data scale, and collision impact belong in the design.

If identity lookup from a pseudonym is still needed, point to an authoritative lookup source or managed mapping. Do not add an “HMAC decrypt” endpoint, since HMAC provides no such operation.

## 8. Example mapping vault for random tokens

Another approach issues random tokens per scope and stores the relationship to the original subject. The example contract requires the same subject within the same scope to receive one stable token, while different scopes have separate mappings.

```text
(scope, internalSubject) -> randomPseudonym
(scope, randomPseudonym) -> protectedSourceReference
```

Tokens can be generated from 128 random bits using a CSPRNG in the illustrative profile. That size does not replace uniqueness checks in the vault. Two concurrent requests must not create two active mappings for the same subject when stability is required.

Issuance flow must guarantee:

1. Authenticate workload and determine permitted scope.
2. Look up active mapping in the protected vault.
3. If absent, generate a CSPRNG candidate and create the mapping atomically.
4. Enforce uniqueness constraints for both `(scope, subject)` and `(scope, token)` per storage design.
5. On conflict because another request created the mapping, return the established mapping; if a token collides with another subject, regenerate within defined bounds.
6. If unable to complete, halt processing or quarantine the record; never return original identifiers as fallback values.

Lookup columns and indexes in the vault are also sensitive data. Encrypting one column while leaving an original-identifier copy in an index, cache, or log still leaks the linkage path.

Decide backup, recovery, replication, and emergency access for the vault as well. Moving mappings into another database while sharing a full-privilege account with the analytics store achieves no real separation.

## 9. Data separation architecture and re-identification permissions

```mermaid
flowchart LR
    S[Source system with identifiers] --> P[Pseudonymization service]
    P --> Q[Schema and policy validation]
    Q --> A[Pseudonymized analytics store]
    P --> V[Mapping vault if required by profile]
    P --> K[Key management service]
    AN[Analyst] --> A
    OP[Authorized handler] --> R[Controlled re-identification flow]
    R --> V
    R --> AU[Protected audit]
```

The diagram does not imply every profile needs a vault. With HMAC, the service still depends on identifier sources and key usage permissions; with random tokens, the vault is critical for maintaining linkage.

An illustrative permission matrix:

| Role/workload | Read analytics dataset | Submit source data to transform | Reverse-lookup identity | Key management |
|---|---|---|---|---|
| Analyst | Per granted dataset | No | No | No |
| Profile-granted pipeline | Not broadly by default | Only granted sources and scope | No | Only needed crypto operations |
| Case handler | Per case needs | Not by default | Per case, purpose, and duration | No |
| Key administrator | Not by default | Not by default | Not by default | Per admin duties |

Separation of duties must be enforced via IAM, service accounts, key policies, and network/data permissions. Giving roles different names is insufficient if one account can grant itself all those permissions.

Re-identification flows must bind to case ID, purpose, tenant, record count, and requester. High-risk operations may require step-up authentication or independent approval per policy. Responses return only info needed for the case, never bulk-exporting the mapping.

## 10. Pipelines, logging, and failure behavior

### 10.1. Target schemas must be allowlisted

Do not copy all input fields and merely drop `email`. A new field like `supportComment`, `profileUrl`, or `deviceDescription` can inject identifiers into the store without the transform code knowing.

Requirements should enforce allowlisted output schemas, schema change management, and re-evaluation of free-text fields. Filtering column names is only one check; identifiers can sit inside permitted fields' contents.

In the example, `email`, `accountId`, and full IP address are absent from the approved progress-analytics schema. If another purpose truly needs them, it must go through a separate decision and matching controls.

### 10.2. Never fall back to original data

When the key service, vault, or policy is unavailable, the pipeline must stop or place records in protected quarantine. Never emit `accountId` into `learnerPseudo`, use a default key, or temporarily hash with an ad-hoc formula unknown to consumers.

Quarantine areas, dead-letter queues, retry payloads, and temp files can hold original data. They need access controls, encryption, retention periods, and deletion workflows matching source data.

### 10.3. Logs must not become a second mapping vault

Avoid logging original identifiers and pseudonyms together. Never write raw payloads, key material, or re-identification responses into ordinary traces.

Audits can record the event, workload or operator, profile, policy version, case ID, outcome, and reason code. Pseudonyms in audits can still aid linkage and therefore still require access restrictions and retention limits.

Example event without original identities:

```yaml
eventType: REIDENTIFICATION_REQUEST_EVALUATED
caseId: case-demo-82
tenantId: tenant-demo-a
profileId: learning-progress-v3
requesterAuditId: operator-demo-4
requestedRecordCount: 1
decision: DENY
reasonCode: PURPOSE_NOT_AUTHORIZED
correlationId: trace-demo-913
```

If mandatory auditing fails to record, behavior of the re-identification operation must be defined beforehand. Do not let a requirement that “every reverse lookup is audited” be bypassed simply because logging fails.

## 11. Lifecycle: rotation, deletion, and recovery

### 11.1. Distinguish types of key rotation

Rotating a wrapping or storage-encryption key protecting a vault can preserve pseudonyms if mapping data stays unchanged. Rotating an HMAC key used to generate pseudonyms typically changes outputs for the same input.

Thus, a requirement to “rotate keys periodically” must specify key type, historical data impact, and version migration. Do not collapse all key rotations into one generic behavior.

If consumers need to bridge old and new data, the conversion mechanism itself is a sensitive bridge. Constrain its users, scope, and lifetime; never publish two pseudonym generations simultaneously to everyone just for migration convenience.

### 11.2. Retention and deletion

Maintain separate policies for source data, pseudonymized datasets, mappings, keys, audits, intermediate files, and backups. Keeping mappings longer than datasets may be unnecessary; deleting mappings earlier than legitimate need can break support or data correction.

Deleting a mapping does not prove the dataset is anonymous. Copies of mappings, other sources, indirect attributes, or shared pseudonyms can still allow linkage.

Destroying a shared HMAC key to fulfill one subject's request can impact an entire scope and still fails to remove already-published outputs. Design workflows to find, delete, or restrict records per request rather than treating key destruction as per-person deletion.

### 11.3. Recovery and incident handling

Backup restores must reapply deletions, permission revocations, and relevant policy versions before returning data to service. A backup still holding mappings must not inadvertently reopen removed reverse-lookup paths.

When suspecting key or vault compromise, procedures must identify affected scope, block abused permissions, preserve evidence, assess exported data, and decide on creating a new pseudonym generation. Creating a new generation does not recall old exports that already left control.

Test restores in isolated environments. Never use restore operations as a shortcut to bring production mappings into broader-privilege dev accounts.

## 12. Turning risks into verifiable requirements

A complete requirement should state: data subject/object, purpose, permitted principals, enforcement boundary, failure behavior, metrics, and evidence. Never just write “data must be pseudonymized.”

The requirement set below belongs to the learning progress analytics scenario:

| ID | Requirement | Risks and acceptance evidence |
|---|---|---|
| PSEUDO-01 | Progress dataset contains only fields in approved schema; excludes direct identifiers removed from purpose | R1, R5; inspect schema and canary markers in outputs and error branches |
| PSEUDO-02 | Pseudonyms are stable within same tenant, purpose, and generation; namespaces are not shared across separated scopes | R3; scoped test vectors and audit of alternate join paths |
| PSEUDO-03 | Pseudonym profiles and input sources are granted per workload; analysts have no arbitrary transform permission | R2, R4; inspect effective policies and call with ungranted workloads |
| PSEUDO-04 | Keys and vaults are excluded from dataset consumers' read rights; only granted workloads use needed operations | R4; reconcile IAM, key policies, DB permissions, and denied-access tests |
| PSEUDO-05 | Random-token issuance guarantees stable, unique mappings per contract even under concurrent requests | R7; verify committed state across workers and force conflicts |
| PSEUDO-06 | Key, vault, or policy failures halt publication or quarantine; never substitute original identifiers | R5; fault injection per dependency and inspect destination stores, logs, queues |
| PSEUDO-07 | Re-identification executes only for valid tenant, case, and purpose with policy-compliant audit | R4; allowed, denied, expired-permission, and audit-unavailable cases |
| PSEUDO-08 | Each dataset has a defined profile and transform version; migrations never expose bridges outside authorized users | R3, R6; inspect manifests, consumers, and dual-generation datasets |
| PSEUDO-09 | Retention, deletion, and restore policies cover mappings, intermediate data, and backups | R1, R6; deletion and restore drills across published scope |
| PSEUDO-10 | Before opening datasets to new recipients or adding identifying attributes, re-assess linkage risk | R1, R3; schema change records and auxiliary-data evaluation per recipient model |

More detailed specification example for one requirement:

```yaml
id: PSEUDO-06
asset: learning-progress-export
threats:
  - R5
precondition: Input batch contains direct identifiers
requiredBehavior:
  - Stop publication when the approved transform is unavailable
  - Retain retry data only in the protected quarantine
  - Never substitute source account IDs for pseudonyms
measurement:
  consumerObjectsPublishedForFailedBatch: 0
  directIdentifierCanaryMatchesInConsumerOutputs: 0
evidence:
  - Dependency failure test report
  - Destination and temporary-storage inspection
owner: data-platform
```

A missing canary only proves that test case did not leak the planted value; it does not prove all identifier types are excluded. Combine schema checks, permissions, data paths, and risk-representative cases.

Timing goals must tie to architecture. For example, if requiring re-identification permissions to expire across all instances within at most 5 minutes of revocation, account for permission caches, active sessions, and workload credentials; do not merely update one policy row at the source.

## 13. Test and evidence matrix

These are test design criteria, not QA results of a specific implementation.

| Scenario | Expected outcome |
|---|---|
| Same subject, same valid profile, processed on two workers | Same pseudonym per stability contract |
| Same subject, different tenant or purpose needing isolation | Does not reuse shared mapping/profile; test vectors confirm scoped output |
| Caller alters tenant or purpose in payload | Does not exceed policy-granted scope |
| Analyst reads vault, uses keys, or calls transform API | Denied at corresponding enforcement point |
| Analyst passes pseudonym as ID on profile API | Receives no data without resource permissions |
| Two requests create mapping for same subject concurrently | Only one mapping effective per contract |
| Token generator returns colliding candidate in test | Does not assign same token to two subjects; bounded retry or safe failure |
| Email changes while authoritative account ID stays unchanged | Linkage behavior matches published profile |
| New field or PII in free-text field appears | Blocked, stripped, or handled per specified policy before output |
| Vault, key service, or policy fails | No output substitutes original identifiers |
| Retry, dead-letter, crash, and debug flows | No original data leaks outside permitted zones |
| Re-identification with valid case or wrong tenant | Only eligible case receives minimal info |
| Reverse-lookup permission expires or is revoked | Denied within specified time budget |
| Rotation and migration across two generations | Consumers use right version; bridge exists only within granted scope |
| Backup restore after deletion/restriction decision | Decisions reapplied before serving data |
| Combining remaining attributes with auxiliary data in permitted assessment | Residual risk recorded and handled per sharing criteria |

Evidence must come from the right boundary. An API returning `403` does not prove analysts lack vault access via databases, snapshots, or other operational accounts. A clean output file also does not prove logs and staging areas are clean.

For data intended for publication or wide sharing, assess risk by sharing model and re-identification likelihood rather than relying on the label “pseudonymized.” [NIST SP 800-188](https://csrc.nist.gov/pubs/sp/800/188/final) presents governance and evaluation approaches for de-identification, including sharing models and risk metrics.

## 14. Common specification mistakes

- **“Just hash all emails.”** Lacks input-guessing model, transform-call permissions, and controls on other fields.
- **“One shared pseudonym is convenient for all departments.”** Creates purpose-linking capability beyond approved needs.
- **“Vault is on another server so permissions are separated.”** Fails to check shared accounts, backups, IAM, and key admin rights.
- **“HMAC is irreversible so identification is impossible.”** Ignores candidate probing via keys or oracles and auxiliary data.
- **“Key rotation does not affect reports.”** Fails to distinguish vault-protection keys from pseudonym-generation keys.
- **“No names means production data can go into test.”** Fails to evaluate mappings, keys, behavior, and production linkage.
- **“Deleting mappings makes data anonymous.”** Ignores copies, indirect data, and other join paths.
- **“Pseudonyms are hard to guess so APIs need no permission checks.”** Confuses identifiers with credentials and authorization.

A good specification preserves exactly the linkability needed by the business while stating who is prevented from identifying subjects, which information must stay isolated, and which guarantees hold across errors, migrations, and restores. When those conditions tie to risks and acceptance evidence, pseudonymization becomes an implementable, verifiable data protection requirement.
