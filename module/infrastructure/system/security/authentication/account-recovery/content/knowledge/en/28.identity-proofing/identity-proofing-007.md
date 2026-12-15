# Identity proofing retention — Managing retention periods for identity proofing data

## 1. Objectives and scope

In the **Identity Proofing** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, retention is the policy and mechanism deciding where identity proofing data is kept, for what purpose, for how long, and how its lifecycle ends.

When a user loses their password, MFA, passkey, or authentication device, recovery may generate document photos, extracted data, selfies, videos, matching results, review decisions, and audit records. These items help resolve a sensitive request while creating additional risk if over-collected or kept without an end point.

This lesson focuses on enforceable retention design: classifying data, defining timelines, controlling exceptions, deleting across multiple systems, and verifying completion status. Models and pseudocode are design examples, not mandatory retention schedules for every organization.

The central principle is: **keep the right data needed for an accepted purpose, protect it throughout its retention period, and execute end-of-life disposition everywhere within the scope of responsibility.**

## 2. Retention differs from evidence validity and access permissions

### 2.1. Lifetimes that must be separated

| Concept | Question answered | Example |
| --- | --- | --- |
| Data retention | Until when is data permitted or required to be kept? | Document photo follows the retention schedule of that case type |
| Proof or challenge validity | Is the output still accepted for a verification step? | Code sent for an attempt has expired |
| Verification result freshness | Is an old result sufficient for the current decision? | Previously proofed record requires re-evaluation |
| Recovery grant lifetime | Can the recovery permission still be used? | Grant strictly for re-enrolling MFA |
| Session validity | Is the session still permitted access? | Session revoked after recovery |
| Evidence download URL lifetime | Can the link still open the object? | Temporary signed URL expired |

A photo still residing in storage does not mean proof from that photo suffices to grant rights today. An expired URL does not mean the object was deleted. A consumed grant does not mean all case data must vanish immediately.

A design reusing one `expires_at` field for all of the above meanings easily leads to retaining data too long or granting permissions wrongly.

### 2.2. Encryption and access limits do not replace deletion schedules

Encryption protects content. Authorization restricts who can read it. Retention determines why and for how long content continues to be kept.

“Encrypted” does not create a basis for keeping document photos forever. “Readable only by security staff” also fails to describe when data outlives its purpose.

Conversely, scheduling deletion does not replace access controls in the meantime. A photo scheduled for deletion tomorrow still needs protection today.

## 3. Basis for building retention policies

### 3.1. There is no universal day count for all proofing data

Periods must be determined by purpose, data category, proofing profile, applicable requirements, and service model. This lesson does not prescribe 30, 90, or 365 days as a universal rule.

NIST SP 800-63A-4 requires documented procedures for retaining, protecting, and disposing of personal, sensitive, and biometric data; this also covers service termination or transfer. [NIST SP 800-63A-4 — Identity Service Documentation and Records](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#identity-service-documentation-and-records)

In implementation, product, security, operations, and legal or records teams must agree on an owned schedule. Do not let a developer pick a duration simply because a bucket has a default lifecycle option.

### 3.2. Purposes must be specific and verifiable

A purpose might be:

- Completing an active recovery case.
- Resolving an appeal window defined by policy.
- Substantiating a proofing decision with a minimal record.
- Supporting a scoped, authorized investigation.
- Maintaining mandatory data under an active profile.

“Might be useful later” is not a sufficiently specific description for a retention schedule. Using data for another purpose such as model training is a separate processing decision requiring evaluation; permission does not arise automatically just because data resides in the system.

### 3.3. Conflicting requirements must be resolved explicitly

A minimum retention requirement and a maximum retention limit from purpose or another rule may coexist. When two requirements conflict, the system must flag it for policy owners to resolve.

Do not blindly pick the longest duration for all data categories while ignoring corresponding limits. Nor should you pick the shortest duration and delete records that must be preserved.

The outcome must become a versioned policy with approved scope and rationale, rather than arbitrary logic buried in a cron job.

## 4. Inventorying data and all copies

### 4.1. One case involves multiple data categories

| Data category | Role | Retention question |
| --- | --- | --- |
| Original document photos or scans | Input evidence | Is full retention needed after the decision? |
| Cropped images, thumbnails, enhanced versions | Processing derivatives | Do they expire alongside the source? |
| OCR and extracted attributes | Validation data | Which fields need continued retention? |
| Selfies, videos, and biometric samples | Verification or accepted purpose | Which sample types are stored per profile? |
| Templates or embeddings | Derived data usable for matching | Are they still linkable or identifying? |
| Provider results | Technical and decision basis | Do they contain unnecessary raw data? |
| Proofing decision records | Explain outcomes and profile | Can minimal records be kept instead of photos? |
| Consent and notice versions | Record what was disclosed or accepted | Which fields must be retained? |
| Access and change audit logs | Investigation, abuse detection | What independent retention schedule is needed? |
| Incomplete uploads | Temporary data | Who cleans up without a completed case? |

Do not attach one blanket TTL to the case and assume every component shares the same need. Original photos may lose purpose before decision records; biometric samples serving a profile may carry different conditions.

### 4.2. Finding data outside the business database

Inventory scope may include:

~~~text
object storage and object versions
databases, read replicas, and history tables
caches, search indexes, and vector stores
temporary uploads and OCR processing areas
queues, retry payloads, and dead-letter queues
logs, traces, crash dumps, and APM
providers and downstream processors
tickets, exports, and support tools
backups, snapshots, and test restores
~~~

If sensitive data enters telemetry or tickets, that is a copy requiring governance, not a reason to exclude it from retention scope.

A better approach is avoiding unnecessary copies from the start: queues carry references only, logs record event codes only, and staff use authorized viewers instead of downloading photos locally.

### 4.3. Derived data does not automatically become anonymous

Removing full names while keeping a case ID linkable back to an account remains linkable data. Hashing document numbers also does not automatically anonymize data, especially when the value space is guessable or lookup tables remain.

Biometric templates, embeddings, and anti-fraud signals must be assessed by actual usability and linkability. Do not label them “technical data only” to keep forever.

Statistical data should only be treated as anonymized after an appropriate assessment of re-identification risk and combinable datasets.

## 5. Separating raw evidence from decision records

### 5.1. Do not copy whole photos into audit logs

A minimal decision record might contain:

~~~text
assessment_reference
account_or_applicant_reference
case_reference
framework_and_revision
profile_reference
proofing_type
validation_and_verification_method_references
decision
decision_time
policy_version
authorized_decision_maker_reference
retention_policy_reference
~~~

Which fields are genuinely necessary must be specified by policy. Account IDs and references still require authorization, retention schedules, and protection; minimal does not mean public.

NIST describes information to maintain in subscriber accounts, including proofing step records, achieved levels, and related consents; account termination must accompany data handling under documented retention and destruction policies. [NIST SP 800-63A-4 — Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/)

### 5.2. Deleting photos must not rewrite decision history

If photos completed end-of-life disposition per policy, the record can reflect:

~~~text
proofing_decision = PASSED_UNDER_PROFILE_P
raw_evidence_availability = PURGED_UNDER_POLICY_V
~~~

Do not alter historical results to “never proofed” just to explain why photos are gone. Also do not claim validation can be re-run on a deleted file.

When fresh proofing is needed, the system requires re-collection through proper context and authorization. Old results do not automatically turn into a new recovery grant.

### 5.3. Some profiles require keeping specific data types

One cannot enforce a rule that “all biometrics are deleted immediately after matching” and still claim compliance with every profile. SP 800-63A-4 includes requirements to collect and retain biometric samples at IAL3 for purposes stated in the standard. [NIST SP 800-63A-4 — IAL3 Attribute Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial/#attribute-requirements)

This does not grant permission to keep all photos, videos, and derivatives indefinitely. Exact data, purpose, and applicable schedules must be defined.

## 6. Representing retention schedules by data category and event

### 6.1. What components does a retention rule need?

~~~text
RetentionRule
    policy_id
    policy_version
    data_category
    processing_purpose
    applicable_profile_or_context
    retention_anchor_event
    approved_retention_duration_or_end_condition
    permitted_disposition
    hold_handling
    deletion_service_objective
    owner
~~~

Values can be durations or clearly specified end conditions. Using a condition like “until service relationship ends” requires an event and mechanism actually recording it.

Never use `null` as an implicit way to retain forever. Missing rules must block configuration or require an owned exception to resolve.

### 6.2. Choosing meaningful anchors

Anchors can be:

- Upload accepted.
- Attempt abandoned or expired.
- Case decided.
- Case closed after appeals handling.
- Account terminated.
- A hold released.

Do not reset the timer every time someone opens a viewer, retries an API, or edits an internal tag. If an activity is not a policy-defined event, it creates no new retention purpose.

Cases that never close also need handling: case expiration, periodic review, and termination paths for abandoned records. Measuring only from `case_closed_at` when a case stays `OPEN` can retain data indefinitely due to a business-logic bug.

### 6.3. Distinguishing eligible for deletion from deleted

A data record may store:

~~~text
retention_anchor_at
retention_policy_id
retention_policy_version
scheduled_disposition_at
disposition_state
disposition_started_at
active_storage_purged_at
provider_purge_state
backup_disposition_state
disposition_completed_at
~~~

Field names vary by product. They must clarify scheduled time, processing progress, and completed scope.

Nightly schedulers can introduce lag past the due date. Lag must be defined and measured; do not claim “deleted on time” simply because an item was enqueued.

### 6.4. Conceptual configuration example

~~~yaml
policy_id: proofing-recovery-evidence
policy_version: 4

rules:
  - category: TEMPORARY_UPLOAD
    anchor: UPLOAD_ACCEPTED
    duration: APPROVED_TEMP_UPLOAD_DURATION
    disposition: PURGE_ALL_TEMPORARY_COPIES

  - category: RAW_DOCUMENT_IMAGE
    anchor: CASE_DISPOSITION_FINALIZED
    duration: APPROVED_RAW_EVIDENCE_DURATION
    disposition: PURGE_RAW_AND_LINKED_DERIVATIVES

  - category: PROOFING_DECISION_RECORD
    anchor: RECORDS_POLICY_DEFINED_EVENT
    duration: APPROVED_DECISION_RECORD_DURATION
    disposition: DELETE_OR_MINIMIZE_AS_APPROVED

hold:
  authority_required: true
  scoped_to_relevant_assets: true
  periodic_review_required: true
~~~

This is a learning model. Durations are placeholders for approved values, not configuration names of an off-the-shelf product.

Rules for original photos must not be applied mechanically to data belonging to another active profile requirement or purpose.

## 7. Holds and retention exceptions

### 7.1. Holds require scope and authority

A validly applied legal or investigative hold can pause disposition of certain data. A hold record should specify:

~~~text
hold_reference
authorized_issuer
reason_category
scope
effective_at
review_at
release_condition
released_at
~~~

Sensitive details of an investigation can reside in a system with separate permissions. Do not place full details in metadata readable by every support agent.

Do not let any staff member enter a “fraud” note to hold entire records indefinitely.

### 7.2. Holds do not expand usage permissions

Data held for an incident does not automatically become usable for marketing, model training, or unrelated support.

A hold also does not mean all credentials and sessions of the account must stay valid. Retaining evidence and revoking access rights are two separate decisions.

### 7.3. Releasing a hold must return to the disposition schedule

When a hold ends, the scheduler must re-evaluate past-due data. Do not restart the full retention period from the release date by default unless policy specifies so.

If a piece of data serves multiple valid purposes, the system must determine which parts still require retention. A hold on one photo does not automatically extend all exports or all cases of the same person.

## 8. Protecting data while still retained

### 8.1. Access by task and status

Support staff often only need to know what a case is waiting on; they do not necessarily need to download all documents.

An evidence viewer may require:

- Permissions matching tenant and case type.
- An actively assigned task.
- An access reason where needed.
- An authentication context satisfying policy.
- Audit logging of view or export actions.
- Time-limited access.

Temporary signed links must fit purpose and expiration. However, revocation behavior of an already-issued URL depends on the storage mechanism; do not assume removing application permissions immediately invalidates old URLs.

### 8.2. Limiting operationally created copies

Avoid sending document photos into internal chat, support emails, or issue trackers. If workflows allow exports, know where exports go, who owns them, and their lifecycle.

Proofing data should not be used verbatim in development or demo environments. A backup restored for inspection also needs its own access and handling policy.

Encryption and key management must accompany controls over who can decrypt. Storage read permissions should not implicitly grant decryption rights for all evidence.

## 9. Verifiable deletion pipeline

### 9.1. Illustrative data lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> RETAINED
    RETAINED --> ELIGIBLE_FOR_DISPOSITION: Due per policy
    ELIGIBLE_FOR_DISPOSITION --> ON_HOLD: Valid hold exists
    ON_HOLD --> ELIGIBLE_FOR_DISPOSITION: Released and re-evaluated
    ELIGIBLE_FOR_DISPOSITION --> PURGE_PENDING: Create disposition plan
    PURGE_PENDING --> PURGING: Re-check conditions
    PURGING --> PARTIALLY_PURGED: Incomplete across all systems
    PARTIALLY_PURGED --> PURGING: Controlled retry
    PURGING --> PURGED_WITHIN_DECLARED_SCOPE: Confirmed within scope
    PURGED_WITHIN_DECLARED_SCOPE --> [*]
~~~

A single `deleted = true` state struggles to represent cases where primary storage is deleted yet the provider is still processing.

The final state specifies declared scope because not every system supports instant item-level deletion inside backups. Remaining parts must have clear policies and statuses, never hidden under the word “deleted”.

### 9.2. Execution steps

1. Identify due assets and active rules.
2. Load ownership, data links, and current holds.
3. Create a versioned, identified disposition plan.
4. Prevent or coordinate operations that could create extra copies within the scope being deleted.
5. Process primary storage, derivatives, caches, indexes, and inventoried locations.
6. Request execution from processors and collect appropriate statuses.
7. Track backups per defined policy.
8. Reconcile outcomes, record minimal receipts, and alert on overdue items.

Do not treat an HTTP 202 from a provider as confirmation that all copies were purged. Understand the exact API contract: accepted, scheduled, or completed within what scope.

### 9.3. Preventing races with uploads, reviews, and new holds

A hold might be created after the scheduler selects an asset. An OCR worker might generate a thumbnail after the original photo was deleted.

Coordinate impactful points using versions, statuses, and proper concurrency controls:

- Uploads and callbacks must check whether the case or asset still accepts data.
- Derivative-creating workers must respect generation and disposition state.
- Deletion workers re-check holds before irreversible steps.
- Hold creation and deletion progression require clear linearization rules in the authoritative system.
- Late results must not resurrect purged data.

Not every external service can join a single database transaction. Define acceptance points, intermediate states, and compensation or rejection when conditions are no longer met.

### 9.4. Conceptual pseudocode

~~~text
disposeProofingAsset(assetReference, expectedGeneration):
    asset = loadAssetFromAuthoritativeRegistry(assetReference)
    requireCorrectTenantAndOwnership(asset)

    decision = evaluateCurrentRetentionAndHold(asset)
    if decision is not eligible:
        recordDeferredDispositionWithoutCopyingEvidence()
        return

    plan = claimDispositionPlanAtomically(
        asset, expectedGeneration, decision.policyVersion
    )

    coordinateNoNewCopiesAndRecheckHold(plan)

    for location in plan.requiredLocations:
        result = disposeUsingSupportedMechanism(location, plan)
        persistLocationResult(plan, location, result)

    if allDeclaredCompletionConditionsMet(plan):
        recordMinimalDispositionReceipt(plan)
        markCompletedForDeclaredScope(plan)
    else:
        keepPartialStateAndScheduleRetryOrEscalation(plan)
~~~

This pseudocode describes responsibilities, not full production code. A deletion failure must not cause the system to mark success and exclude the asset from all subsequent scans.

### 9.5. Retries must be safe

Deletion commands must be idempotent or recognize prior execution. “Object not found” can be an acceptable outcome if the exact object, version, and scope were verified.

Never let a worker delete arbitrary paths sent by a client. The server registry must determine resources permitted for processing.

If deduplication or shared objects exist, verify remaining active links before deleting physical content. Do not let one case's purge destroy evidence still needed by another case, or share objects across tenants without safe boundaries.

## 10. Soft delete, object versions, backups, and encryption keys

### 10.1. Soft delete only changes visibility

Hiding a row from standard queries does not delete content in the database, history tables, replicas, or backups.

For versioned object storage, deleting the current object may leave prior versions intact. Understand the storage mechanism in use and verify which versions fall within processing scope.

A lifecycle rule is an implementation component, not a substitute for registries, holds, and outcome reconciliation.

### 10.2. Backups need a realistic contract

Some systems cannot delete individual records from immutable backups immediately. Policy must specify:

- How long backups are retained.
- Who has permission to restore and into which environments.
- How data past its purpose is restricted from use.
- How deletion requirements are re-applied after restore.
- When backup media reaches end-of-life and is destroyed.
- Which scope cannot yet be confirmed as immediately purged.

Do not use “backups are an exception” to ignore the entire lifecycle. Nor promise instant deletion of all copies when the architecture cannot deliver it.

### 10.3. Restores must not restore read access to deleted data

An old snapshot may contain assets the live system already purged. Restore procedures must reconcile against a protected disposition history or tombstone before exposing data to business flows.

Tombstones need only minimal data to enforce non-resurrection, with their own access controls and lifecycle. Never copy entire photos or document numbers into tombstones.

If the deletion registry itself is restored to an earlier point without a trusted reconciliation source, non-resurrection controls can be defeated.

### 10.4. Crypto-erasure requires conditions, not just calling key deletion

Destroying key material can be part of data disposal if encryption design, key scope, and all key copies meet defined goals.

Consider:

- Is the key shared with data that still must be retained?
- Are there key copies or key recovery capabilities?
- Is plaintext present in caches, exports, or other systems?
- Do backups retain keys or data decryptable by other keys?
- Has key destruction completed in the key management mechanism, or was it only scheduled?

Do not conclude data is unrecoverable solely because a key is labeled “disabled”. Temporary disabling and destruction are two different states.

## 11. Proofing providers and downstream processors

### 11.1. Deleting in the application is not enough

Providers may hold raw data, derivatives, results, logs, and data at subprocessors. Integration must account for what is sent and each party's handling obligations.

Questions to resolve before production launch:

- For what purpose does the provider keep each data category?
- Are retention settings configurable per tenant, profile, or case?
- Which data categories and copies does the deletion API cover?
- Which parts have independent schedules or deletion restrictions?
- Can data be used for secondary purposes?
- What status or proof confirms deletion completion?
- Upon contract termination or provider switch, how is data handled?

These details must be reflected in the product's policy. Do not publish shorter retention timelines than reality simply because the application database deletes earlier than the provider.

### 11.2. Provider errors are states requiring tracking

If the deletion API is unavailable, the system must keep the plan incomplete, retry with rate limits, and escalate per handling targets.

Application receipts should distinguish:

~~~text
application_active_storage = PURGED
provider_request = ACCEPTED
provider_completion = PENDING
backup_scope = SCHEDULED_UNDER_POLICY
~~~

No need to expose these infrastructure details on every user screen. Yet operations teams must see enough not to misstate the processed scope.

## 12. Deletion requests, notices, and biometrics

### 12.1. Verifying request authority while avoiding impossible loops

A user undergoing recovery may lack standard authentication factors. Do not require the exact lost factor as the sole path to accept data requests by default.

A risk-appropriate verification workflow is needed. At the same time, outsiders must not be able to delete someone else's evidence or destroy investigative records merely by knowing an email.

Verification levels, exceptions, and items not yet deletable must have basis, authority, and notices aligned with applicable requirements.

### 12.2. Distinguishing what users request from executable scope

A request may result in:

- Deleting data whose purpose has ended.
- Restricting processing while resolving the request.
- Retaining certain minimal records under valid basis.
- Explaining data covered by holds or separate schedules.
- Re-collecting evidence if the user resumes a workflow requiring the deleted data.

Do not promise full proofing functionality remains intact after removing data a mandatory profile requires maintaining. Nor use that as a pretext to expand retention across all data categories.

### 12.3. Extra clarity for biometric data

In SP 800-63A-4, CSPs using biometrics must publish usage disclosures, maintain a deletion process, and define default retention periods; handling deletion requests also considers applicable constraints. These requirements must be read alongside the specific profile. [NIST SP 800-63A-4 — Requirements for the Use of Biometrics](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-use-of-biometrics)

Notices should not merely say “stored securely”. Participants need to understand data categories, purposes, schedules or retention conditions, how to request handling, and relevant limitations.

Storing a consent record does not authorize using data for every future purpose.

## 13. Auditing deletion and operational observability

### 13.1. Deletion proof must not become an evidence copy

A minimal receipt may contain:

~~~text
disposition_plan_reference
asset_reference_under_controlled_access
data_category
policy_id_and_version
approved_scope
location_result_references
started_at
completed_at_if_applicable
remaining_scope_and_reason
authorized_exception_reference_if_any
~~~

Never embed OCR text, photos, or access tokens into the receipt just to prove they were deleted.

Audit records still require integrity, authorization, and their own retention schedule. OWASP notes log disposal must cover temporary logs, copies, extracts, and backups along with corresponding retention requirements. [OWASP Logging Cheat Sheet — Disposal of Logs](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#disposal-of-logs)

### 13.2. Measuring what reveals gaps

Useful metrics:

- Number of overdue assets with incomplete disposition.
- Time from due date to purge across each system.
- Number of copies lacking an owner or retention rule.
- Number of partial plans and their reasons.
- Number of holds past their review date.
- Percentage of provider requests lacking completion confirmation.
- Instances where deleted data reappeared after restore.
- Evidence accesses after case closure or expiration.

Do not use “number of DELETE commands sent” alone as a success metric. Sending a command does not prove content across every scope was disposed of.

### 13.3. Policy changes require impact assessment

When shortening retention, plan disposition of backlogged assets. When extending, establish proper basis and authority rather than changing a parameter to hold all old data.

Policy versions explain past decisions, yet do not mean old policies apply forever. Define transition rules and re-evaluation scope.

Rollouts need reconciliation and error-halting capability, because actual purges are typically irreversible via config changes.

## 14. End-to-end examples

### 14.1. Completing recovery after losing a phone

Minh submits a document and selfie for an MFA re-enrollment case.

Once the case completes, the system evaluates each data category against its schedule. Original photos and crops may reach end-of-life before the decision record. If the provider still holds copies, status must not claim all scopes are purged.

Keeping a minimal decision record does not allow reusing the consumed enrollment grant.

### 14.2. Case abandoned after upload

Lan uploads photos and then abandons the workflow. If the schedule starts only upon case closure, data can get stuck.

The system needs policies for temporary uploads and abandoned cases, disposing of them even without a proofing outcome. Do not retain photos solely because they never reached a completed state.

### 14.3. Hold applied to part of a case

An incident requires retaining some of Ha's assets for investigation. The hold has defined scope, an authorized issuer, and scheduled review.

Data outside hold scope continues normal evaluation. Once the hold ends, the system returns to disposition decisions under applicable rules without automatically granting a full new cycle.

### 14.4. Restore resurfaces purged data

Operations restores a snapshot taken before Phuc's data was deleted.

Before exposing data to the application, the workflow reconciles against a trusted disposition source and re-applies needed restrictions or deletions. Restored environments must not become a backdoor to read end-of-life evidence.

### 14.5. Provider accepted but has not completed deletion request

The application deletes internal objects and the provider returns an accepted status.

The plan remains partial, awaits completion per contract, and alerts if targets are exceeded. Staff must not interpret “accepted” as “all data has been deleted”.

## 15. Verification scenarios during implementation

| Scenario | Expected outcome |
| --- | --- |
| Signed URL expired while object still exists | Do not report object as purged |
| Recovery grant expired | Do not use it to infer evidence retention |
| Case never closes | Mechanism exists for abandoned cases and temporary data |
| Staff open viewer multiple times | Does not auto-extend retention without a rule |
| Original photo deleted yet thumbnails or OCR remain | Declared scope incomplete |
| Object storage has old versions | Handle versions within scope |
| Database soft-delete executed | Do not treat physical content as gone |
| Hold appears while worker is processing | Coordination point and re-check exist before irreversible step |
| Derivative-creating callback arrives after purge | Does not resurrect data |
| Provider returns accepted only | Continue tracking completion result |
| Provider errors or one location fails | Keep partial state and retry or escalate |
| Retry same deletion plan | No side effects outside exact asset and scope |
| Shared object still has valid links | Do not delete content needed for another scope |
| Immutable backups still hold data | Follow separate policy; do not promise instant purge |
| Restore from old snapshot | Apply disposition before serving data |
| Key is only disabled | Do not infer crypto-erasure completed |
| Plaintext or other key copies exist | Data unrecoverability unproven |
| Hash or embedding still linkable to person | Do not auto-classify as anonymous |
| Profile requires keeping specific data | Do not auto-delete and still claim profile compliance |
| Deletion request from unverified caller | Do not allow destroying someone else's case |
| User lost authentication factors | Appropriate request-handling path exists, not an impossible step |
| Inspect logs, queues, and tickets | No evidence copies outside inventory |
| Deletion audit records | Contain none of the data meant to be deleted |

This table serves as criteria for the implementation team to verify, not confirmation that any specific system has been tested.

## 16. Key takeaways

- Retention is data lifecycle, distinct from token TTL, proofing freshness, and session validity.
- Schedule by data category, purpose, and event; not just by a single case column.
- Inventory raw data, derivatives, providers, logs, exports, and backups.
- Keep minimal decision records when justified, not entire evidence bundles by default.
- Holds need scope, authority, and review; they create no unrelated usage rights.
- A deletion request or soft-delete flag does not prove purge completion.
- Track status per location, handle retries, and prevent data resurrection via callbacks or restores.
- Claim only the completion scope that the system has verifiable basis to confirm.
