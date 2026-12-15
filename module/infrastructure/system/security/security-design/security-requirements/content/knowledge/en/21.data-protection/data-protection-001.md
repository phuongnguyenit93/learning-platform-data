# Data protection requirement

## 1. Data protection requirements must be more specific than “data must be secure”

A system might encrypt its database yet still return another learner's information through an API. It might enforce permissions properly on the main screen yet leave export files public. It might also delete a record in the database while copies remain in the search index, logs, and generated reports.

A **data protection requirement** is a requirement that specifies which data must be protected, against which risks, in which operations and states, through verifiable system behavior and related operational procedures.

In the security requirements module, the goal is to turn a general wish into statements clear enough to design, implement, and verify:

```text
Data and purpose of use
    → risks to data and relevant subjects
    → specific protection requirements
    → enforcement points and owners
    → acceptance and maintenance evidence
```

Weak example:

> The system must protect learner information.

Implementable and verifiable example:

> When a learner reads learning progress, the server returns only records belonging to the tenant and account the learner is authorized to access; response fields are restricted to the approved schema. This check applies to the detail API, list API, and corresponding export path, regardless of whether the UI displays the data.

The second example states the actor, data group, mandatory behavior, and paths to verify. Operational thresholds and exceptions, if any, still need to be added per specific feature.

## 2. Protection goals are not limited to confidentiality

Data protection needs to consider multiple data properties:

| Property | Question | Example on a learning platform |
| --- | --- | --- |
| Confidentiality | Who is allowed to know the data or part of the data? | Learners cannot read other people's private submissions |
| Integrity | Who is allowed to modify it, through which flow, and how is tampering detected? | Clients cannot set graded scores themselves |
| Availability | Can needed data be accessed and restored in time? | Progress is not lost beyond the chosen recovery objective |
| Purpose alignment and minimization | Does this feature need to collect, use, or share this portion of data? | Progress reports do not need login tokens or home addresses |
| Accountability / traceability | Can key activities be identified without exposing additional data? | Knowing who created an export and within which course scope |
| Controlled lifecycle | Under what rules are data retained, transferred, deleted, and restored? | Expired export files can no longer be downloaded via old URLs |

Public data still has integrity and availability requirements. A course description does not need to be confidential, yet unauthorized modification can impact learners. Conversely, private data can still create risk if used beyond its intended purpose even without unauthorized access.

The [NIST Privacy Framework](https://www.nist.gov/privacy-framework) approaches privacy through managing risks to individuals. In project design, this raises a separate question alongside anti-leakage controls: does an authorized processing activity create unintended impacts for the person the data describes?

All goals should not be lumped into a single “encrypted” checkbox. Encryption, access control, business correctness, and data lifecycle have different completion criteria.

## 3. Identify data, owners, and purpose before choosing tools

Suppose a multi-tenant learning platform processes the following groups:

| Data group | Illustrative purpose | Business owner to identify |
| --- | --- | --- |
| Account profile | Identify learners and contact them for selected features | Account management unit |
| Learning progress | Display lesson completion progress | Learning product owner |
| Submissions and grades | Grading, feedback, and result tracking within course scope | Assessment feature owner |
| Public course catalog | Present published content | Content management unit |
| Logs and security events | Diagnostics, reconciliation, and abuse detection | Operations/security unit per policy |
| Export files | Serve a report with a specific requester and recipient | Report owner |

These groups are only examples. A project must confirm which party decides purpose, classification, usage permissions, and retention duration. Database operators are not automatically authorized to decide to expose all data in a database.

### Questions to answer for each field or field group

1. Why does the feature need this data?
2. Which source provides it, and which source is considered authoritative?
3. Does the data describe an individual, an organization, or a system secret?
4. Who may read, create, update, export, or request deletion?
5. Which derived copies may retain the same information?
6. What event starts or ends the retention period?
7. What happens if the data is exposed, corrupted, or unavailable?

Do not collect a field just because it might be useful in the future without an approved purpose and accountability decision. Every added field also increases the paths that must be protected, tested, retained, and handled during an incident.

## 4. Classify by impact and context

Labels such as public, internal, sensitive, or restricted can help map policies, but labels must have definitions and owners. Protection levels should not be inferred from column names alone.

An illustrative impact matrix:

| Data | If exposed | If improperly modified | If unavailable |
| --- | --- | --- | --- |
| Public course catalog | May have low confidentiality impact | May publish false content or information | Learners cannot find courses |
| Account email | May aid identity linking or phishing | May send notifications to the wrong person | Some contact flows fail to work |
| Private progress and submissions | Exposes personal activity or content | Records wrong results and experience | Cannot continue or reconcile learning progress |
| Assessment grades | Exposes results outside authorized scope | May distort learning conclusions | Cannot provide required reports |
| System tokens or keys | May grant unauthorized access | May break authentication/cryptographic mechanisms | Dependent services fail to operate |

Classification must consider combined data. A learner ID without a name can still be linked to another list. Statistics for a very small group may allow inferring information about individuals.

Do not automatically treat hashed, partially masked, or pseudonymized data as anonymous data. Requirements must describe the transformation and any remaining linkage/inference risks within the usage context.

### Classification and permissions are not the same table

A “sensitive” label indicates a data property under policy. It does not specify which learner, instructor, or workload is allowed to act on each resource.

The system still needs relationships to tenant, course, learner, and task. An instructor allowed to read results for their own class is not automatically allowed to read all data with the same label across the platform.

## 5. Track data across its entire lifecycle

A learning progress flow can create multiple stored copies:

```text
Learner application
    → Progress processing API
        ├── Primary database
        ├── Cache or search index
        ├── Events/processing queues
        ├── Reports and export files
        └── Selective logs/traces

Durable stores
    → Replicas / snapshots / backups
    → Recovery environments per granted permissions
```

Because one source branches into many copies, protection requirements cannot stop at the primary database. Each copy has its own authorized readers, retention duration, and exposure surface.

An inventory may include the following fields:

```yaml
dataGroup: learner-progress
purpose: show-and-report-authorized-learning-progress
owner: learning-product-team
authoritativeSource: progress-service
scopeDimensions:
  - tenant
  - learner
  - course
copies:
  - primary-store
  - progress-cache
  - reporting-export
  - protected-backup
policyProfile: learner-progress-profile-v1
```

This is a requirement description example, not a system schema or file to create in a project. Logical names must be mapped to real components before being used for acceptance verification.

### Derived data still has an owner

A search index containing emails, a CSV file with grades, or payloads in a dead-letter queue can all hold information requiring protection. Do not treat them as “technical data” and exclude them from the feature's policy.

Inventory steps include collection, validation, use, storage, copying, sharing, aggregation, export, retention, deletion, and recovery. Places that do not exist in the architecture should be recorded as not applicable with appropriate evidence rather than silently left blank.

## 6. Turn risks into verifiable requirements

A requirement should contain the following components:

| Component | Content to state |
| --- | --- |
| ID and objective | What the requirement protects and which risk it relates to |
| Data scope | Data group, fields, resources, and copies |
| Subject/context | Who performs the action, which tenant/relationship, and for what purpose |
| Mandatory behavior | How the system must allow, deny, or transform data |
| Enforcement point | Authoritative component that enforces the condition |
| Parameters | Decided timeouts, limits, profiles, or thresholds |
| Failure behavior | What happens when policy cannot be determined or dependencies are unavailable |
| Owner and evidence | Who implements it and how it is verified |
| Exceptions | Scope, rationale, expiration, and governance if policy permits |

Example derived from a risk:

```text
Risk:
  An instructor downloads a report containing class data outside their assigned scope.

Requirement:
  The reporting service must determine scope from authoritative identity and assignments.
  It must generate and serve files containing only rows and fields within the permitted representation.
  Permissions must be checked at the points specified by the job/download contract.

Evidence:
  Test two instructors in two courses, one whose assignment was revoked,
  a request with a tampered courseId/tenantId, and a file generated before a permission change.
```

Do not turn requirements into tool-description statements like “use an encryption library.” Tools must be tied to the security condition to uphold. If a tool is replaced, the protection objective must remain intact or change through the project's governance process.

## 7. Collect and process within proper scope

Data minimization starts before storage. If a feature only needs a learner ID and completion status, do not send the entire profile to every worker or analytics service.

A collection requirement can specify:

- The accepted field set and the purpose of each group.
- Size and content-type limits.
- How unsupported fields are handled.
- Values the server must compute itself or fetch from an authoritative source.
- Places where raw payloads must not be copied.

For example, a submission API may accept answers but must not accept `finalScore` as an authoritative value from the client. A field visible in a response does not mean the client has permission to write that field back.

Validation preserves data structure and constraints, but it does not replace access control or purpose policy. A well-formed email can still be unnecessary for a progress report.

### Do not reinterpret purpose from a request parameter

A client may send `purpose=analytics` or `role=teacher`, but that value does not grant corresponding processing authority. Permitted purpose must bind to the verified feature and principal, not an arbitrary label in the body.

When launching a new analytics feature, re-evaluate fields, recipients, and inference potential rather than assuming all data already in the system is ready for the new feature.

## 8. Object-level, property-level, and tenant permissions

Data protection must connect to authorization. The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) covers least privilege, deny by default, and per-request permission checks. These principles must map to the application's resources and relationships.

Example data-read matrix:

| Subject | Resource scope | Representation that may be granted |
| --- | --- | --- |
| Learner | Own progress within valid tenant/course | Progress fields and results published per feature |
| Instructor | Assigned classes/courses | Task-scoped reports, without automatically including account secrets |
| Support | Assigned cases and scope | Minimal information for the support task |
| Grading workload | Submissions belonging to assigned jobs | Data needed for grading, not all personal profiles |
| Public user | Publicly published content | Public catalog and content per schema |

This table only illustrates a permission model. A project must confirm conditions such as assignment status, result publication time, and specific tenant relationships.

### Checking the resource alone is not enough for every field

[OWASP API Security on property-level authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/) emphasizes exposing and allowing edits only on permitted properties. Accordingly, a learner authorized to read their own profile still has no reason to receive a password hash, reset token, or internal processing notes.

Applications should define output representations using an allowlist. Do not serialize entire entities and rely on the frontend to hide fields. Nested objects, arrays, metadata, and headers are also part of the output to verify.

### Caches and download paths must preserve the same boundaries

If the same URL returns different representations by identity, shared caches must not replay a broader-privilege representation to another person. An unguessable download URL also cannot replace policy on recipients, expiration, and read permissions.

Requirements must cover direct access paths to files/objects if those paths exist. Protecting the link-generation API while leaving files public still leaves a gap in the data flow.

## 9. Confidentiality, integrity, and availability require appropriate controls

### Protection in transit and at rest

Identify in-scope transit hops and storage locations, endpoint identities, cryptographic profiles, and key usage permissions. The [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) notes choosing encryption layers according to the threat model and minimizing sensitive data retained.

Volume/database encryption can protect a stored copy against certain data extraction methods, but it does not stop an account with valid query permissions from reading plaintext. Application-layer encryption also does not replace permission checks before decrypting and exposing results.

Requirements must cover key dependencies, backups, and behavior when encryption/decryption is impossible. Do not allow plaintext storage as an off-policy fallback just to keep a task from throwing an error.

### Business data integrity

For grades, requirements can include:

- An authoritative source allowed to compute and modify results.
- Adjustment permissions with appropriate reasons/audit events.
- Version checks to prevent out-of-policy concurrent overwrites.
- Consistency between submissions, results, and publication state.
- How modified data or invalid payloads are detected and handled.

Encryption or a checksum does not prove a grade value is business-valid. If a client submits the grade itself and the server trusts it, the data can be encrypted completely properly yet be semantically wrong.

### Availability and bounded recovery

Recovery objectives need to state the dataset, acceptable data loss, time to restore usability, and dependencies such as keys, policies, or format versions.

A technically complete backup is insufficient if the target environment lacks keys or if restoring exposes unreleased results. Evidence must verify both valid reads and rejection of unauthorized access after recovery.

## 10. Retention and deletion must have anchors and scope

“Keep data as long as needed” or “delete after some time” is not specific enough to implement. Requirements must state:

1. The event that starts the clock.
2. The retention duration decided by policy.
3. Which data records and copies are in scope.
4. Execution deadline and how lag is measured.
5. Which conditional exceptions are permitted.
6. Completion evidence and handling of failed jobs.

### Distinguishing access expiration from physical deletion

In a hypothetical export policy:

```text
Export files may be downloaded for at most 24 hours from successful creation.
After that point, all download paths under the contract must deny access.
Artifacts in active storage are purged within the next 1 hour.
Backups follow their separately defined retention policy.
```

These numbers are only design examples, not universal durations for all learning data. A project must decide them based on feature needs, risks, and applicable obligations.

An expired URL does not prove the file was deleted. A deleted file in primary storage also does not prove every cache or other export copy has been handled.

### Deletion is a workflow across copies

A deletion flow may need to update databases, caches, search indexes, export files, and copies sent to other systems. If these cannot execute atomically, progress state, controlled retries, and backlog reconciliation are required.

Do not mark deletion complete just because a primary row was deleted. Conversely, do not promise instant deletion of every byte in an architecture with historical backups without a mechanism to fulfill it.

### Restores must not resurrect data outside current policy

Backups may reflect a point in time prior to a deletion or permission-revocation decision. Runbooks must reconcile current decisions before returning restored data to service.

The source recording deletions/revocations must also be protected and usable in recovery scenarios. If the sole record lies inside the old snapshot itself, the system may lose the information needed to enforce current policy.

## 11. Non-production data and external recipients

### Development and testing environments

Copying a production database to a test environment does not become safe just because the environment is called staging. The set of privileged users, debugging tools, backups, and data export paths may differ completely.

A project requirement may choose synthetic data as the default for development. If data derived from production must be used, clearly decide the field set, transformations, permissions, storage location, retention, and re-linkage risk checks.

Masking names while keeping emails, stable identifiers, free-form submissions, and detailed history may still allow identification. Do not treat a single run of a masking script as sufficient evidence for all data-sharing purposes.

### Analytics services or partner integrations

Each outbound data flow needs:

- Permitted recipients and endpoints.
- Field set and transmission purpose.
- Authentication, transport protection, and access control mechanisms.
- Retention, error handling, and sharing termination policies under the chosen contract.
- Ability to identify or reconcile sent data.

Do not send entire entities just because a partner API accepts flexible JSON. When an analytics feature only needs completion counts, individual learners' contact profiles do not become necessary.

Webhook payloads, queue events, and support attachments are also data export paths. They require the same inventory and scoping decisions rather than being treated as technical details outside data protection.

## 12. Logging and auditing must not create another sensitive data store

A system needs operational traceability without logging every value. The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) lists items to exclude or protect when logging—such as tokens, passwords, keys, and sensitive data—while also noting protection of log access and integrity.

In the illustrative platform, an export event may need a job ID, verified principal, course scope, record count, and outcome. It typically does not need the entire CSV, raw request, or download token.

An observability contract should specify:

- Mandatory events and permitted data fields.
- Which identifiers aid correlation without becoming credentials.
- Read permissions, retention period, and log/trace destinations.
- Size, type, and untrusted-data handling limits.
- Behavior when the observability system fails.
- Which operations require durable audit evidence under a separate policy.

Do not treat a business error as permission to log full user content for debugging. Do not put emails, raw URLs containing data, or unbounded identifiers into metric labels just because a tool allows it.

### Audits also need data minimization

An audit log with overly broad read permissions can become a side channel for reading progress or grades outside the main feature. Data policy must follow information into the audit store, including exports from audit tools.

If the business needs to retain evidence after source data is deleted, identify the minimal information still needed and the retention duration of that evidence itself. Do not keep full payloads indefinitely under an “audit” label without a purpose decision.

## 13. Failure behavior is part of protection requirements

Scenarios that need specification include:

- Failure to load policy or determine the authoritative tenant.
- Inability to encrypt protected data or use a key.
- Failure to produce mandatory evidence for a sensitive operation.
- Deletion, export, or migration jobs completing only partially.
- A recipient service failing to acknowledge an outcome.
- Caches holding stale data or policy beyond the selected limit.

The system must not assign a shared fallback tenant, expose all fields, or write plaintext to an off-policy temporary path to bypass an error. Instead, deny, wait, retry, or recovery behavior must be defined per operation.

Not every logging failure forces every feature to halt. However, if a project requirement specifies that sensitive exports may run only after durable evidence is recorded, the error path of that operation must uphold that condition.

Error responses need enough information for clients to handle per contract, without containing other people's data, credentials, raw entities, or non-public infrastructure details.

## 14. Example from policy to enforcement point

Suppose a progress-reading endpoint has the following logic flow:

```text
readLearnerProgress(request):
    principal = establishVerifiedIdentity(request)
    resource = resolveResourceWithinAuthorizedScope(principal, request.resourceRef)
    policy = resolveApplicableDataPolicy(principal, resource, "read-progress")

    if policy cannot be established or does not allow the action:
        return controlledDenialWithoutProtectedData()

    data = loadOnlyDataRequiredByPolicy(resource, policy)
    responseView = buildAllowlistedResponse(data, policy.allowedFields)

    recordApprovedAuditMetadata(principal, resource, policy)
    return encodeAccordingToResponseContract(responseView)
```

This is pseudocode for responsibilities, not an implementation framework or advice that an arbitrary `purpose` string sent by the client can be trusted.

Key points to note:

- Identity is verified before being used as a decision source.
- Resource references must be resolved within authorized scope, not merely looked up by ID.
- Policy determines response fields on the server.
- Observed data is permitted metadata, not full content.
- Other paths such as export or search require corresponding enforcement points.

A shared helper can reduce omissions, yet every real execution path still needs checking. Having a function named `protectData()` does not prove controllers, background jobs, and download paths all use it correctly.

## 15. Sample requirements for progress and export features

### DP-LRN-01 — Progress read scope

> The server returns only progress belonging to authorized learner–tenant–course relationships. Tenant and identity used for decisions are not taken solely from self-declared values in the request. List, detail, and nested-data endpoints follow the same policy.

Evidence includes learners A/B, another tenant, guessable IDs, revoked accounts, and equivalent endpoints.

### DP-LRN-02 — Response field set

> Progress responses contain only properties in the approved representation. Adding internal fields to an entity does not automatically change API output.

Evidence includes checking field sets at every level, a new internal field in test data, and related error responses.

### DP-LRN-03 — Grade integrity

> Only components assigned grading or adjustment authority can produce authoritative grade values. Grade attributes sent by unauthorized clients must not auto-bind to result state.

Evidence includes requests with extra fields, unauthorized principals, concurrent updates, and adjustment trails per policy.

### DP-LRN-04 — Time-limited exports

> Export files contain only rows/fields within the assigned scope and have a published access expiration. Permissions at creation, job execution, and download are handled per contract; permission changes during that window have defined behavior.

Evidence includes jobs created before assignment revocation, direct object downloads, expired URLs, and caches warmed by a broader-privilege principal.

### DP-LRN-05 — Copy lifecycle

> Retention expiration decisions apply across the inventory of copies and derived data. Workflows must record backlogs, retries, and reconciliation results; historical restores do not automatically re-expose data outside current policy.

Evidence includes databases, caches, indexes, exports, and restore scenarios from backups predating deletion decisions.

The requirements above are design examples and do not replace formal policies of a specific educational platform.

## 16. Verifiable baseline requirement catalog

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| DP-01 | Maintain an inventory of data groups, purposes, owners, authoritative sources, and copies | Reconcile feature flows against stores, exports, and integrations |
| DP-02 | Classification reflects confidentiality, integrity, availability impacts, and combined context | Impact matrix mapped to specific policies |
| DP-03 | Collect and transmit only fields needed for permitted purposes | Inspect input schemas, job payloads, and outbound service flows |
| DP-04 | Resource, property, and tenant permissions are enforced at authoritative points | Test valid/invalid principals and scope-tampering requests |
| DP-05 | Output representations use allowlisted field sets at all levels | Inspect response structures, errors, metadata, and nested data |
| DP-06 | Transit hops and stores needing protection have defined profiles and key dependencies | Configuration, behavior, and access tests matching the threat model |
| DP-07 | Authoritative business values cannot be overwritten out of policy | Test extra inputs, write permissions, versions, and consistency |
| DP-08 | Caches, download links, and object storage preserve recipient/expiration boundaries | Warm caches with multiple principals, test direct download paths and expiration |
| DP-09 | Retention has triggers, scope, execution deadlines, and reconciliation mechanisms | Measure workflows on test data around and past thresholds |
| DP-10 | Deletion covers identified copies and partial-completion states | Reconcile databases, indexes, caches, exports, and relevant recipients |
| DP-11 | Backup/restore preserves readability along with current permissions and lifecycle decisions | Restore drills with old data, revoked permissions, and required keys |
| DP-12 | Non-production data and external transfers have dedicated profiles | Inspect field sets, recipients, transformations, permissions, and retention |
| DP-13 | Logs/traces/audits have allowlisted data catalogs and read permissions | Use synthetic canary markers to check success and error flows |
| DP-14 | Policy/key/job failures do not open access or create off-policy plaintext fallbacks | Induce controlled failures and observe actual test data state |
| DP-15 | Exceptions and feature changes have owners, scope, and review deadlines | Reconcile policies, regression tests, and inventory changes |

ID names can vary by project, but every requirement must trace back to risk, enforcement point, and evidence. “Used a security tool” is not a sufficiently clear acceptance state.

## 17. Illustrative acceptance scenarios

### 17.1. Learner does not receive out-of-scope progress

```text
Given:
  Learner A has access to A's progress in a specified tenant.
  Test data exists for learner B and another tenant.

When:
  A alters the resource or tenant reference in a read request.

Then:
  The server returns no out-of-scope data.
  No nested fields, totals, or metadata violate disclosure policy.
  A's valid read path still returns the permitted representation.
```

### 17.2. Entity gains an internal field

```text
Given:
  The progress response profile is approved.
  The test data source adds internalReviewNote.

When:
  The API generates detail, list, and corresponding export responses.

Then:
  The new field does not appear outside the contract.
  Verification does not check only that the UI hid that field.
```

### 17.3. Assignment revoked before export is downloaded

```text
Given:
  Instructor G created an export within granted scope.
  The related assignment is subsequently revoked.
  The download contract requires checking current permissions.

When:
  G requests to download the file.

Then:
  Permissions are evaluated per the selected contract.
  No direct object path or cache bypasses the decision.
  Audit records the outcome without logging file contents or credentials.
```

### 17.4. Deleting a data group with derived copies

```text
Given:
  A policy deletion decision exists and no active exception applies to the test dataset.
  The inventory includes a database, cache, search index, and export files.

When:
  The deletion workflow runs up to the published completion deadline.

Then:
  Data-serving paths reflect the policy state accurately.
  Results for each copy are reconciled.
  A failed job is not masked by an overall completed status.
```

### 17.5. Restoring from a backup predating a lifecycle decision

```text
Given:
  A test backup was created before a deletion or permission-revocation decision.
  The recovery procedure has the required source of current state.

When:
  Restore is executed in a verification environment.

Then:
  Data is readable accurately within permitted scope.
  Old permissions or out-of-policy data are not automatically returned to service.
  Results demonstrate both recoverability and data boundaries.
```

## 18. Evidence and limits of conclusions

An evidence set should combine:

| Verification level | What to observe |
| --- | --- |
| Data contracts | Fields, types, principals, purposes, and durations clearly defined |
| Real call paths | APIs, jobs, files, search, error responses, and integrations enforce matching policies |
| Principals/tenants | Not only valid principals, but also out-of-scope cases |
| Lifecycle states | Before/after expiration, revocation, deletion, and recovery |
| Storage and keys | Mechanisms are active and read/decrypt permissions stay within boundaries |
| Observability channels | No data leakage via logs, traces, reports, or support tools |
| Operations | Owners, backlog handling, alerts, and remediation capabilities are realistic |

Use synthetic data with easily recognizable markers to trace where information travels. Do not include real personal data or credentials in reports to prove they were detected.

A UI screenshot with few fields does not prove the API does not over-return. A successful backup restore does not prove permissions are right. A search finding no plaintext strings is not complete cryptographic proof. Each conclusion must state the test boundaries and checked dependencies.

If a requirement cannot yet be measured or lacks clear ownership, it is not mature enough to mark complete with a generic “secured” comment.

## 19. Maintaining requirements as features and data change

When adding a field, export, index, or partner, the team must review purpose, classification, and copy paths. When changing instructor permissions, caching mechanisms, or recovery procedures, check historical states still held by users and systems.

Exceptions should have scope, owners, rationale, and review deadlines under policy. Do not let temporary workarounds like full-payload logging or indefinite export retention become permanent configurations without an explicit decision.

Data protection design achieves its goal when data is collected and used within proper scope, maintains required confidentiality/integrity/availability, and ends its lifecycle under reconcilable rules. Requirements must follow data through every copy and processing path; one strong control at the database or main screen cannot substitute for whole-system behavior.
