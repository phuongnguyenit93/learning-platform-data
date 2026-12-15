# Label-Based Retention Policy – Data Retention Policies Based on Labels

A **label-based retention policy** uses **data classification labels (data labels)** as one input to determine, apply, and verify retention, access restriction, expiration handling, and deletion rules throughout the data lifecycle. Labels help systems understand how strictly an object must be protected, whether special data categories apply, and which processing paths require tight controls. However, **sensitivity labels do not independently determine the number of days, months, or years data may be retained**.

For example, an authentication token may be labeled RESTRICTED and need to exist only briefly for operational purposes. A financial voucher may also carry a high protection label yet require retention for a justified period under business or applicable obligations. Conversely, a published PUBLIC bulletin does not automatically need permanent storage. Determining duration requires examining **purpose, record type, triggering events, legal/policy basis or obligations, deletion request status, and system policy**.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, label-based retention connects **inventory, classification, minimization, processing purpose, and sharing scope** with concrete actions: limiting replication, masking/redaction, TTLs, archiving, access restriction, deletion, recording evidence, and governing logs, caches, backups, exports, and test data.

> **Core Principle:** Use labels to select **protective controls and handling workflows**, while choosing retention/deletion periods based on **purpose, data category, obligations, and approved decisions**. Never use labels as an excuse to retain data indefinitely or delete data subject to a valid retention obligation.

## 1. Which Questions Does a Retention Policy Answer?

**Data retention** is keeping data within the scope and timeframe needed for an appropriate purpose or obligation. **Data disposal/deletion** comprises the actions taken when data no longer needs retention—such as deletion, expiration, copy destruction, permission revocation, or policy-compliant transformation if that satisfies purpose and rules.

A retention policy must answer at least:

1. **Which data?** Which assets, fields, documents, records, logs, exports, or copies are in scope?
2. **Which purpose?** Used for transactions, support, operations, security investigation, auditing, testing, or something else?
3. **Why is it kept?** Which processing basis, practical need, or obligation applies?
4. **When does the clock start?** Creation date, ticket closure, delivery completion, contract termination, or another verified event?
5. **When is expiration evaluated?** A duration, a business milestone, changed conditions, or end of purpose?
6. **What happens on expiration?** Delete, move to controlled archive, reduce granularity, or keep a minimal subset for another obligation?
7. **What exceptions exist?** Legal holds, authorized investigations, disputes, or obligation-specific periods?
8. **Who and which systems enforce it?** Owner, policy engine, TTL jobs, object stores, consumers, or partners?
9. **How is it verified?** Job reports, reconciliation results, audit events, copy states, and exception statuses?

A label like CONFIDENTIAL may signal that **read access and deletion logs must be restricted**, yet it answers none of the questions about clock start or justification for keeping data.

## 2. Distinguishing Sensitivity Label, Data Category, Purpose, and Retention Class

Many organizations overload a single label field to represent different types of metadata. This causes systems to misapply lifecycle rules.

| Component | Question | Example | Role in Retention |
| --- | --- | --- | --- |
| **Sensitivity label** | What impact follows data disclosure? | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Governs safeguards during storage, transfer, deletion, and audit. |
| **Data category** | What kind of content is it? | CONTACT_DATA, AUTH_SECRET, FINANCIAL_DATA, FREE_TEXT | Helps choose record types and specialized rules. |
| **Processing purpose** | What is the data used for? | ORDER_FULFILLMENT, SUPPORT_RESOLUTION | Determines necessity and when purpose ends. |
| **Record/retention class** | Which lifecycle class does the record belong to? | SUPPORT_TICKET, REPORT_STAGING, SECURITY_AUDIT | Binds duration, retention trigger, and end-of-life action. |
| **Legal/contractual obligation** | Are there specific mandates to retain or limit? | Reviewed obligation reference | May impose distinct requirements; verify against applicable rules. |
| **Review state** | Has the decision been approved? | PENDING_REVIEW, APPROVED, EXPIRED | Governs whether automated enforcement is permitted. |
| **Hold state** | Is there a valid suspension of deletion? | ACTIVE_HOLD, NONE | May defer specific deletions within approved scope. |

**Retention class** must not be confused with **sensitivity class**. A RESTRICTED document might belong to a record class requiring long-term retention within permitted scope; a RESTRICTED token might have a very short lifespan. Two datasets with the same sensitivity label can have completely different retention policies.

Likewise, a PUBLIC label may allow governed publication, yet does not authorize keeping originals, processing records, or generation metadata indefinitely.

## 3. Label and Lifecycle Handling Matrix

The following matrix **illustrates safeguards** and does not prescribe fixed retention days per label.

| Safeguard | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Read access while retained** | Per approved publication scope | Internal need-to-know staff | Authorized roles and purposes | Very narrow designated group |
| **Storage protection** | Protect integrity and publication source | Access control and internal storage zones | Narrow permissions, encryption where appropriate, access monitoring | Special safeguards, strict privilege/key governance |
| **Temporary copies and exports** | Scoped to the copy's purpose | Per internal policy | Evaluate fields, recipient, TTL, and location | Avoid creating copies; exceptions require approval and tight control |
| **Expiration handling** | Per record class and purpose | Per record class and purpose | Per record class and purpose, strict verification | Per record class and purpose, enhanced verification/monitoring |
| **Deletion audit** | Per risk and policy | Record necessary events | Record refs/counts/outcome without logging content | Verify permissions, approver, and authorized reconciliation as needed |
| **Backup/restore** | Ensure appropriate integrity | Governed backup lifecycle | Content-aligned protection, controlled restore | Special restore controls, prevent leaking sensitive copies |

Examples do not replace an organization's actual classification matrix. For instance, a PUBLIC file used in critical operations may demand high integrity and availability; PUBLIC does not mean arbitrary deletion or skipping backups.

**Rule of practice:** Higher sensitivity generally demands tighter copy and permission limits, but retention duration **has no mandatory linear relationship** with sensitivity. Retention may be short or long depending on specific purpose and obligations.

## 4. Multi-Condition Duration Decision Model

A retention policy should connect multiple approved information sources:

~~~text
Retention decision =
    processing purpose
  + record type / data category
  + legal, contractual, or valid operational obligations
  + retention clock start event
  + usage and lifecycle state
  + authorized holds / exceptions
  + copy locations and system limitations
  + label-driven protection requirements
~~~

This is a **mental model**, not an arithmetic sum. Some conditions determine **how long data is kept**, others determine **where it is kept and who can read it**, and others determine **whether it may be deleted at evaluation time**.

### Examples with Identical Sensitivity but Different Retention

| Asset | Illustrative Sensitivity | Purpose / Record Type | Appropriate Trigger | How Duration Is Determined |
| --- | --- | --- | --- | --- |
| Log file with accidentally logged token | RESTRICTED | Security incident & exposed-secret handling | Discovery/incident timestamp | Per incident process, obligations, and evidence needs; avoid excess storage. |
| Verification record with ID documents | RESTRICTED | Permitted verification for specific cases | Case completion or closure | Per identified obligations and verification purpose. |
| Support ticket containing email | CONFIDENTIAL | Handling and tracking customer requests | Ticket closed/resolved | Per approved support record policy. |
| Contact channel cache | CONFIDENTIAL | Temporary read acceleration | Cache creation, update, or invalidation | Per cache-purpose TTL and invalidation rules. |
| Approved aggregate metrics | INTERNAL or assessed level | Operational reporting | Reporting period / end of need | Per reporting purpose, not defaulted to source data. |
| Published FAQ document | PUBLIC | Official information delivery | Version replacement or unpublishing | Per document publishing/archiving policy. |

Do not infer exact retention durations from these examples. Where processing falls under record-keeping, accounting, data protection, or evidentiary rules, responsible owners must **verify applicable frameworks** and document the policy rationale.

## 5. Retention Clock: When Does the Timer Start?

A common error is using **createdAt** for every record, even while the record remains actively used. Good policy explicitly defines **retention triggers**.

| Trigger | Used When | Questions to Clarify |
| --- | --- | --- |
| **CREATED_AT** | Temp files, caches, events with TTL from creation | Are creation timestamps consistent across systems? |
| **LAST_ACTIVITY_AT** | Data tied to last interaction | Which actions count as activity, and can it extend endlessly? |
| **TICKET_CLOSED_AT** | Support records tracked from resolution | If a ticket reopens, does the clock reset? |
| **ORDER_COMPLETED_AT** | Transaction records tracked after completion | Which SoR confirms the "completed" state? |
| **CONTRACT_TERMINATED_AT** | Records tied to end of relationship | Are there multiple or sequential contracts/obligations? |
| **PURPOSE_ENDED_AT** | Reused or test datasets ending objective | Who confirms purpose ended and were recipients notified? |
| **EXPLICIT_EXPIRY_AT** | Tokens, temporary links, or self-expiring sessions | Is expiry recorded from an authoritative source and protected from client extension? |

**TTL** is merely an enforcement tool; it does not prove valid retention duration. If an object store sets a 30-day TTL while the purpose requires immediate deletion after processing, that configuration retains excess data. Conversely, setting too short a TTL on assets under retention obligations can destroy required evidence.

### Example of a Reopened Ticket

Suppose policy starts retention from the final closure. A ticket closes on day A, reopens on day B, and closes again on day C. Systems must distinguish **first closure**, **last closure**, and decision version. Never arbitrarily pick `MAX(createdAt, updatedAt)` if `updatedAt` also changes during technical syncs unrelated to purpose.

When a trigger is unclear, route the state to review instead of arbitrarily computing expiration from a copy's system clock.

## 6. Policy Precedence: Handling Multiple Applicable Rules

An asset may serve multiple purposes and rules—for example, a ticket serving support while also having audit elements for incident investigation. You cannot simply pick the longest or shortest duration without knowing **data scope and obligations**.

Conflict evaluation workflow:

1. **Identify approved purposes and obligations** per record type or field.
2. **Separate data with differing scopes:** full ticket body, compact audit events, and aggregate statistics may need distinct retention.
3. **Check retention mandates or storage limits**, start triggers, and validity periods.
4. **Verify legal holds/exceptions** apply to the exact assets and timeframe.
5. **Minimize what continues to be held:** if only proof of an event is needed, do not retain entire sensitive attachments by default.
6. **Record decisions with owner, reviewer, reasonRef, and policy version** when resolving exceptions or conflicts.
7. **Apply across copies** and verify no restore path reintroduces disposed data.

For instance, an organization might keep **minimal audit metadata** for a valid need after deleting unneeded ticket drafts—yet must avoid arguing "audit remains" as an excuse to keep all attachments.

### Policy States Should Have Clear Semantics

- **ACTIVE:** policy is approved and eligible for enforcement.
- **PENDING_REVIEW:** missing basis/trigger/owner or conflicted; do not auto-delete or extend duration.
- **EXPIRED:** prior policy superseded by replacement version through governance.
- **HOLD_ACTIVE:** specific asset set is under a valid hold.
- **EXCEPTION_APPROVED:** approved exception specifying scope, timing, and controls.
- **DELETION_PENDING/COMPLETED/FAILED:** execution states, not sensitivity labels.

Do not equate **an approved policy** with **a successfully executed job**. Those are two separate kinds of evidence.

## 7. Label-Based Retention Policy Architecture

~~~mermaid
flowchart TD
    A["Data inventory + SoR + lineage"] --> B["Sensitivity/category labels + version"]
    C["Purpose registry + record class"] --> D["Retention policy decision point"]
    B --> D
    E["Approved obligations/holds/exceptions"] --> D
    F["Lifecycle events from authoritative sources"] --> D
    D --> G{"Sufficient info and due?"}
    G -->|Unclear| H["PENDING_REVIEW and restrict operations"]
    G -->|Not yet due| I["Continue protection, monitoring, and re-evaluation"]
    G -->|Valid hold| J["Retain within hold scope + periodic review"]
    G -->|Due and actionable| K["Policy enforcement: delete / transform / conditional archive"]
    K --> L["Process source and related copies"]
    L --> M["Reconcile, minimal audit, retry, and exceptions"]
    M --> N["Close record upon complete verification"]
~~~

Core components:

| Component | Role |
| --- | --- |
| **Data catalog / inventory** | Assets, owners, labels, record types, SoR, copies, recipients. |
| **Purpose/obligation registry** | Basis for retention periods and storage/keeping conditions per business and mandates. |
| **Policy decision point (PDP)** | Evaluates rules, triggers, holds, and versions to decide appropriate actions. |
| **Policy enforcement point (PEP)** | Enforces TTL, deletion, lifecycle, export restrictions, or archiving per permissions. |
| **Lineage/consumer registry** | Identifies caches, indexes, queues, export files, backups, and partners holding related data. |
| **Evidence/audit store** | Stores references, policy version, actor/job, timestamp, scope, and status. |
| **Exception/review workflow** | Resolves assets lacking metadata, under holds, or failing disposal. |

**Policy engines should not trust client-supplied labels, purposes, or expiries** if those values could weaken safeguards or trigger deletion. Query authoritative sources, authenticate changes, and record decision revisions.

## 8. Versioned Retention Policy Configuration Example

The following YAML is an **educational model**, not standard syntax executed natively by a platform. Concrete durations must be replaced with organization-approved policies.

~~~yaml
retentionGovernance:
  policyRegistryRef: DATA_RETENTION_POLICIES
  version: "2.0"
  ownerRole: data_governance
  defaultWhenUnknown: PENDING_REVIEW
  unknownLabelAction: RESTRICT_SHARING_AND_REVIEW
  denyClientControlledExpiryExtension: true

  labelVocabularyRef: DATA_LABELS@2.0
  protectionBySensitivity:
    PUBLIC:
      handlingPolicyRef: PUBLIC_HANDLING
    INTERNAL:
      handlingPolicyRef: INTERNAL_HANDLING
    CONFIDENTIAL:
      handlingPolicyRef: CONFIDENTIAL_HANDLING
      deletionAuditRequired: true
    RESTRICTED:
      handlingPolicyRef: RESTRICTED_HANDLING
      deletionAuditRequired: true
      privilegedActionReviewRef: RESTRICTED_DELETION_REVIEW

  retentionClasses:
    - id: SUPPORT_TICKET
      purposeRef: SUPPORT_RESOLUTION
      dataCategoryRefs: [CONTACT_DATA, FREE_TEXT]
      startTrigger: TICKET_CLOSED_AT
      durationPolicyRef: SUPPORT_RECORD_RETENTION
      onExpiry: DELETE_OR_REDUCE_AS_APPROVED
      copyPropagationRef: SUPPORT_DATA_LINEAGE
    - id: DELIVERY_REPORT_STAGING
      purposeRef: DELIVERY_METRICS
      startTrigger: CREATED_AT
      durationPolicyRef: APPROVED_REPORT_STAGING_TTL
      onExpiry: DELETE_TEMPORARY_COPY
      copyPropagationRef: REPORT_STAGING_LINEAGE
    - id: SECURITY_AUDIT
      purposeRef: SECURITY_INVESTIGATION
      startTrigger: EVENT_AT
      durationPolicyRef: SECURITY_AUDIT_RETENTION
      onExpiry: DISPOSE_IF_NO_VALID_HOLD
      copyPropagationRef: SECURITY_LOG_LINEAGE

  holdPolicy:
    requiresApprovedDecision: true
    requiresScopeAndReviewDate: true
    holdDecisionRegistryRef: DATA_HOLDS

  evidence:
    recordPolicyVersion: true
    recordActionAndOutcome: true
    prohibitRawSensitivePayload: true
~~~

`durationPolicyRef` is a **reference to an approved policy**, not an implicit duration. Label vocabularies and retention policies are versioned separately; modifying `handlingPolicyRef` does not automatically alter retention times.

### Example Asset Metadata

~~~yaml
dataAsset:
  assetRef: support-ticket-attachment
  dataOwner: support_operations
  technicalOwner: support_platform
  sourceOfRecordRef: support-service
  label:
    sensitivity: CONFIDENTIAL
    categories: [DOCUMENT_ATTACHMENT, CONTACT_DATA]
    vocabularyRef: DATA_LABELS@2.0
    reviewStatus: APPROVED
  purposes:
    - SUPPORT_RESOLUTION
  retention:
    classRef: SUPPORT_TICKET
    policyRef: DATA_RETENTION_POLICIES@2.0
    startTrigger: TICKET_CLOSED_AT
    triggerSourceRef: support-ticket-workflow
    expireAt: PENDING_APPROVED_TRIGGER
    holdState: NONE
    enforcementStatus: NOT_DUE
  lineageRef: SUPPORT_ATTACHMENT_COPIES
  reviewTriggers:
    - purpose_change
    - new_data_category
    - retention_policy_change
    - hold_change
    - copy_location_change
~~~

Do not treat `APPROVED` in the example as real authorization. An operational workflow must verify authority, asset scope, basis, and policy version before permitting automated processing.

## 9. Retention at Field, Record, and Dataset Granularity

An asset may contain multiple data types with distinct purposes and obligations. Applying one retention period across an entire database risks keeping excess data or deleting too little.

| Granularity | Advantage | Caution Needed |
| --- | --- | --- |
| **Field/attribute** | Can strip unneeded addresses/emails while retaining valid metadata | Must prevent raw access via other endpoints and update indexes/copies. |
| **Record** | Suits individual orders, tickets, or sessions with separate triggers | Must identify owner, business state, and start timestamp. |
| **Dataset/table** | Easy uniform lifecycle configuration | May mix multiple purposes, sensitivities, or non-due records. |
| **Document/file** | Easy tracking of objects, versions, ACLs, and deletion | Documents may hold mixed fields/third-party data; full deletion may not fit. |
| **Partition/bucket** | Supports bulk group/TTL deletion at scale | Data sharing a partition must genuinely have compatible rules. |

For example, a ticket system stores `contactEmail`, `customerMessage`, error type, and status audits. When support ends, content or attachments might need deletion ahead of separately evaluated metadata. Yet that must be dictated by a **valid retention policy**, not merely because `contactEmail` has high sensitivity.

To design the right granularity, inventory **actual permissions and deletion capabilities**: for a mixed PDF not supporting partial field deletion, you may need to transform and store a controlled redacted version instead of deleting one field in place.

## 10. Enforcing Expiry, Deletion, and Evidence

Merely having an `expireAt` field does not guarantee deletion. Pipelines must handle states and failures:

~~~mermaid
flowchart LR
    A["Scheduler receives due asset"] --> B["Check policy, purpose, version, and hold"]
    B --> C{"Processing decision"}
    C -->|Insufficient info| R["Route to review"]
    C -->|Valid hold| H["Defer action within hold scope"]
    C -->|Deletable/transformable| D["Execute on SoR"]
    D --> E["Propagate to consumers, caches, indexes, exports"]
    E --> F{"Targets confirmed?"}
    F -->|No| G["Retry, alert error, and reconcile"]
    G --> E
    F -->|Yes| I["Store minimal audit and close task"]
~~~

Key principles:

- **Idempotency:** re-running a deletion job must not corrupt other data or resurrect old copies.
- **Re-check at execution time:** holds or policies may change between scheduler selection and deletion.
- **Scope consistency:** delete only approved assets, records, and versions; guard against cross-tenant/account errors.
- **Controlled retries:** failures must record status and alert, never silently mark complete.
- **Least privilege:** deletion execution accounts hold only scoped permissions, not unnecessary global admin rights.
- **No payloads in logs:** audits record `assetRef`, `retentionPolicyRef`, timestamp, action type, outcome, targets, and counts—never the deleted data.
- **Reconciliation:** retain evidence that each source and consumer executed, or explicitly record remaining exceptions.

### Evaluation Pseudocode with Holds and Policies

~~~text
function processRetentionCandidate(assetRef, authenticatedJob):
    assertAuthorizedRetentionWorker(authenticatedJob)

    asset = trustedCatalog.getAsset(assetRef)
    if asset is null:
        recordSafeError(assetRef, "ASSET_NOT_FOUND")
        return

    decision = trustedRetentionPolicy.evaluate(
        assetRef = assetRef,
        sensitivityRef = asset.approvedLabelRef,
        purposes = asset.approvedPurposes,
        recordClass = asset.retentionClass,
        lifecycleEvents = trustedSoR.getEvents(assetRef),
        policyVersion = asset.retentionPolicyRef,
        holdState = trustedHoldRegistry.getActiveHold(assetRef)
    )

    if decision.status == "UNKNOWN" or decision.status == "REVIEW_REQUIRED":
        queueForAuthorizedReview(assetRef, decision.reasonCode)
        return

    if decision.status == "HOLD_ACTIVE" or not decision.isDue:
        recordSafeRetentionState(assetRef, decision.status)
        return

    assert decision.action in approvedDeletionActions
    assertPolicyAndHoldStillValid(assetRef, decision)

    result = trustedSoR.applyRetentionAction(
        assetRef = assetRef,
        action = decision.action,
        expectedAssetRevision = asset.revision
    )

    if result.success:
        propagateActionToApprovedCopies(
            sourceRef = assetRef,
            lineageRef = asset.lineageRef,
            decisionRef = decision.reference
        )

    reconcileOutcomesAndAuditWithoutPayload(assetRef, decision)
~~~

This pseudocode does not replace organizational authorization, distributed transactions, or hold workflows. Real environments must address concurrency, multi-record batches, async callbacks, cache invalidation, retries/DLQs, and backup checks. **Never delete simply because a client altered a label downward or tampered with a retention period.**

## 11. Retention for Logs and Audit Events

Logs are a common source of unexpected data copies. Diagnostic or investigative logs **should not contain full request bodies, emails, addresses, OTPs, tokens, or attachments** unless required for the purpose.

| Log Type | Illustrative Purpose | Labels and Lifecycle to Consider |
| --- | --- | --- |
| **Application event log** | Observe functional operations | Log event/status codes instead of payloads; retention per operational purpose. |
| **Security audit log** | Investigate and trace security actions | Protect integrity, special read rights, and retention per obligations/purpose. |
| **HTTP access log** | Monitor errors and traffic | URLs/queries may contain identifiers or tokens; redact before writing. |
| **Debug/trace** | Short-term incident analysis | Enable only under control, limiting scope, access, and duration. |
| **Job/deletion audit** | Prove retention actions executed | Store references, policy version, and outcomes; do not re-store deleted data. |

Example of a safer audit event:

~~~json
{
  "event": "retention_action_completed",
  "assetRef": "opaque-asset-ref",
  "retentionPolicyRef": "SUPPORT_RECORD_RETENTION",
  "labelRef": "CONFIDENTIAL",
  "action": "DELETE_TEMPORARY_COPY",
  "outcome": "SUCCESS",
  "processedItems": 1,
  "correlationId": "retention-job-081"
}
~~~

Even with opaque references, events can link back to real records via the catalog and require contextual protection. Do not unconditionally delete audits alongside source data if review obligations require keeping valid metadata under a separate scope. Yet never use "audit" as an excuse to hold identifiers and raw content indefinitely.

## 12. Caches, Queues, Temporary Files, Exports, and Search Indexes

Secondary destinations often have independent TTLs, yet **a TTL does not mean duration aligns with source purpose**. Data maps must document them as copies with owners and lifecycles.

| Location | Characteristic Risk | Control |
| --- | --- | --- |
| **Cache** | Retains email/address after profile change or deletion request | Minimize fields, set appropriate TTL, event-driven invalidation. |
| **Queue/retry/DLQ** | Sensitive payloads linger when workers fail | Send only needed fields, cap retry/age, restrict DLQ access. |
| **Staging/temporary file** | CSVs/OCR text sit ownerless in temp directories | Clean up on both success and failure, independent sweepers, orphan alerts. |
| **Search index** | Snippets or full text remain searchable after source deletion | Sync deletes/updates, enforce permissions on search results. |
| **Dashboard/export** | Users download files elsewhere, losing labels/metadata | Restrict exports, record recipients, link/file expiry, track copies. |
| **Derived dataset** | Reports or aggregates kept under mismatched source periods | Assess purpose and identifiability of derived outputs separately. |
| **External processor** | Recipient keeps copies after contract or purpose ends | Contractual processing bounds, return/delete demands, evidence, and valid exceptions. |

**Deleting from the SoR does not equal deleting across all consumers.** Systems must distinguish self-controlled copies, vendor-held copies, transactional snapshots needing retention, non-granular immutable stores, and validly published releases.

If data is classified RESTRICTED, a staging file containing raw payloads still requires proportionate protection even if its expected lifetime is only minutes.

## 13. Backups, Archives, and Restores

Backups exist for incident recovery, while archives may retain records for business purposes or obligations. They may share storage technology yet have **different deletion policies and capabilities**.

### Decisions to Document

1. **Which data categories do backups contain?** Labels, sources, snapshot timestamps, and linkability.
2. **Rotation lifecycle:** under which backup policy, who approves it, and when do snapshots expire?
3. **Selective deletion capability:** does the technology allow per-record deletion or only full snapshot expiry?
4. **Holds/exceptions:** if a backup must be retained for an obligation, what are its scope and review dates?
5. **Restore:** who may execute it, and is there a process to reapply completed updates/deletions?
6. **Protection:** read access, encryption, key management, off-site copies, restore operation logging.

Never claim "deleted from all backups" if the technology only supports rolling expiration. Document **current constraints**, snapshot expiration rules, access prevention, and safeguards ensuring validly disposed data does not silently resurrect on restore.

When backups hold CONFIDENTIAL or RESTRICTED data, permission and protection rules must reflect **the recoverable content**, not a generic "backup-internal" label.

## 14. Retention for Test and Training Data

A frequent mistake is using real production data in development/test and assuming a **TEST** environment label lowers sensitivity. Environment labels and sensitivity are separate axes.

| Data Type | Design Recommendation | What to Evaluate |
| --- | --- | --- |
| **Synthetic data** | Prefer whenever behavior can be reproduced without real data | Avoid accidental resemblance to real individuals; never embed real tokens. |
| **Redacted sample** | Reduce fields and records to fit scenario | Any residual identifiability/linkability, and where is the original kept? |
| **Production copy under exception** | Strictly scoped, restricted access, TTL, and cleanup | Purpose, approver, environment, backups, logs, and third-party targets. |
| **Train/evaluation dataset** | Inventory sources, versions, purpose, model artifacts, and retention | Copies, checkpoints, notebooks, embeddings, providers. |
| **Build artifact / test log** | Never embed real records or secrets in build reports | CI storage, user permissions, caches, and published artifacts. |

**Never assume hashing, masking, pseudonymization, or embeddings make data anonymous.** Derived labels and retention must reflect remaining content, re-identification risk, intended use, and assessed decisions.

When testing concludes, dispose of datasets, temp files, search indexes, notebooks, container volumes, test logs, and related backups in scope—not merely one folder visible to developers.

## 15. Legal Holds and Time-Bounded Exceptions

A **hold** is an approved mechanism to suspend or adjust certain deletions for a **defined scope of data** due to valid reasons such as investigations, disputes, or preservation obligations. A hold does not automatically authorize retaining all organizational data indefinitely.

A hold record requires:

- **holdId** and reviewed reason/basis.
- **Scope:** assets, record classes, persons/orders/tickets, or applicable date ranges.
- **Requester, approver, and review owner.**
- **Effective timestamp, termination conditions, and review schedule.**
- **Additional controls:** access rights, processing restrictions, sharing limits, and protection of held data.
- **Post-hold release outcome:** re-evaluate retention under active policy, neither deleting immediately by default nor holding forever.

### Hold Processing Flow

~~~text
Retention candidate is due
       |
       v
Check authorized active hold in trusted registry
       |
       +-- Hold covers this asset and action --> Defer scoped action
       |                                   Log reasonRef and review date
       |
       +-- No applicable hold --> Recheck retention policy and permissions
                                         |
                                         v
                                  Apply approved action
~~~

Once a hold lifts, the system must **re-evaluate from scratch**: which purposes remain, which obligations remain, and which policies and copies apply? Do not use the hold creation date as a new retention start date without an approved rule.

## 16. Policy Versioning, Label Changes, and Migration

Labels, retention policies, schemas, and labeling decisions can change at different times.

| Component | Version Example | Check When Changing |
| --- | --- | --- |
| **Label vocabulary** | DATA_LABELS@2.0 | Which codes are valid; any aliases or new levels? |
| **Assignment revision** | support-file revision 5 | Did content, sensitivity, or category change? |
| **Retention policy** | DATA_RETENTION@3.1 | Did triggers, keep/delete rules, or copy handling change? |
| **Handling policy** | DATA_HANDLING@4.0 | Did permissions, masking, export, sharing, or deletion controls change? |
| **Schema / record class** | SUPPORT_RECORD@2 | Are there new fields with distinct purposes/lifecycles? |
| **Enforcement deployment** | retention-worker@6 | Which policy version is actually active in production? |

**Changing a label does not automatically change retention.** For example, when a ticket file upgrades from INTERNAL to CONFIDENTIAL upon discovering an email, protections and copies must be reviewed; retention still depends on record class, purpose, and current obligations. If those factors change, update retention policy via its own workflow.

### Safe Rollout of Policy Changes

1. Identify affected policies and assets, and locate where copies exist.
2. Verify obligations, purposes, triggers, label versions, and real deletion capabilities.
3. Approve changes with owners and supporting evidence.
4. Test in synthetic environments to verify **no erroneous deletion** and **no excess retention**.
5. Roll out in stages/canary; check active jobs and HOLD states.
6. Reconcile active policy versions across schedulers, SoRs, object storage, and consumers.
7. Log migration details, execution outcomes, exceptions, and safe recovery options.

**Rollbacks must not resurrect deleted data or loosen validly tightened permissions.** If an older policy had different periods, rollback must inspect current data and obligations rather than simply swapping config files.

## 17. Testing and Monitoring Label-Based Retention Policies

A policy is trustworthy only when verified end-to-end from inputs to post-disposal copies.

| Test Scenario | Expected Outcome |
| --- | --- |
| Asset has `sensitivity=RESTRICTED` across different record classes | Retention follows class/purpose/obligation; high safeguards preserved appropriately. |
| PUBLIC file whose purpose has ended | Not retained indefinitely solely due to PUBLIC label. |
| Asset missing purpose or retention trigger | Does not invent arbitrary expiry; routes to owner review. |
| Unrecognized label | Not treated as PUBLIC and sharing is not opened. |
| Newly expired token and audit record with distinct obligations | Secret and audit processed under two separate policies. |
| Ticket reopened after closure | Recalculates timestamp per defined trigger, not merely `updatedAt`. |
| Active legal hold on a scope | Objects within hold not deleted; out-of-scope objects processed properly. |
| Hold lifted | Re-evaluates policy/expiry and resumes proper workflow. |
| Deletion job retries after network error | Idempotent; does not delete unrelated objects. |
| SoR deleted while search index or cache still holds data | Mismatch detected, retried/reconciled, incomplete status reported. |
| Queue and DLQ exceed retention | Cleaned up and monitored; sensitive payloads not kept indefinitely. |
| Export file lacks label metadata | Not treated as PUBLIC; controlled with target policy attached. |
| Old backup restored | Does not improperly resurrect deleted/masked data or revoked permissions. |
| Test run completed | In-scope datasets, logs, caches, and copies disposed of. |
| Policy version changes mid-scheduler run | Worker re-checks policy/hold and constrains actions. |

### Tracking Metrics

- Percentage of assets with valid owner, label, retention class, purpose, trigger, and `policyRef`.
- Count of **PENDING_REVIEW** assets due to missing retention rules or conflicts.
- Count of overdue records by source and enforcement lag.
- Failed deletion jobs, retry counts, and unreconciled copy data.
- Count of staging files, caches, DLQs, exports, or test datasets persisting past approved scope.
- Open holds, overdue review dates, or unclear ownership.
- Percentage of consumers, object stores, and backup policies on approved versions.
- Instances where restores revived data that should no longer be used.

Metrics must also be minimized: use references, statuses, and counts; never replicate PII or tokens into retention audit dashboards.

## 18. Lab Exercise: Designing Label-Based Retention for a Support System

An e-commerce platform has these assets:

~~~text
customer-profile:
  contactEmail, mobilePhone, preferredChannel
  sensitivity = CONFIDENTIAL

support-tickets:
  ticketId, customerMessage, issueType, createdAt, closedAt
  sensitivity = CONFIDENTIAL

support-attachments:
  PDFs/images potentially containing documents, contact details
  sensitivity = CONFIDENTIAL or RESTRICTED depending on content

delivery-report-staging:
  Weekly aggregated CSV, occasionally containing emails from misconfigured exports
  sensitivity = PENDING_REVIEW

application-debug-log:
  status and correlationId, occasionally containing request bodies
  sensitivity = requires evaluation based on actual content

security-audit:
  actorRef, eventRef, action, timestamp
  sensitivity = CONFIDENTIAL per example

backup-and-test:
  snapshots and copies for recovery/testing
  sensitivity = depends on copied data
~~~

The product team proposes: "Keep all RESTRICTED data for 7 years to be safe, CONFIDENTIAL for 1 year, INTERNAL for 90 days, and PUBLIC forever." This is **unsubstantiated reasoning**: duration depends on purpose, record type, and obligations, and cannot be derived solely from sensitivity.

### Tasks

1. Explain why fixed durations tied solely to the four labels can simultaneously over-retain and wrongly delete.
2. Propose **retention class, purpose, trigger, and policy owner** for each asset.
3. Identify data that must be minimized before applying retention.
4. Design the handling flow when a ticket is closed with a valid deletion request while a hold exists on a subset of records.
5. Specify how to handle copies in caches, indexes, queues, exports, logs, backups, and tests.
6. Propose tests, metrics, and evidence proving retention jobs work.

### Solution Guidance

**Question 1 – Labels are not clocks.** A RESTRICTED token may need rapid expiration, whereas a highly protected record may carry distinct retention obligations. A PUBLIC file whose purpose has ended need not live forever. Never pick durations from sensitivity without purpose and obligations.

**Question 2 – Policy matrix.** `customer-profile` needs a contact-channel lifecycle policy; `support-tickets` needs a closure-state trigger; `support-attachments` require content-specific and obligation reviews; staging needs a short temporary-purpose expiry; audits need a separate traceability rule; backups/tests need copy governance and dedicated lifecycles. Concrete periods are entered only when backed by approved policies/sources.

**Question 3 – Minimize first.** If reports only need weekly ticket counts, omit email and `customerMessage` from staging. Logs keep only debugging metadata, avoiding request bodies with personal data or tokens. Tests prefer synthetic data.

**Question 4 – Scoped holds.** Verify the deletion request and applicable obligations, checking which tickets are under approved holds. Defer only held actions while protecting retained data; process non-held items per policy. Once holds lift, re-evaluate retention and copies rather than defaulting to permanent deletion or indefinite storage.

**Question 5 – Copy lifecycle.** Data maps must list caches, search indexes, retries/DLQs, CSV reports, debug logs, partner stores, backups, and test environments. Each copy needs an owner, permissions, policy version, expiry/invalidation, and reconciliation outcomes; backups follow separate lifecycles with controlled restores.

**Question 6 – Verification.** Test assets missing metadata, multiple purposes, holds, reopened tickets, idempotent deletion, consumer failures, mid-job policy updates, and backup restores. Audits use `assetRef` and outcomes; metrics reflect incomplete work rather than claiming total deletion while unverified targets remain.

## 19. Common Mistakes

| Mistake | Why It Is Wrong | Improvement |
| --- | --- | --- |
| RESTRICTED is always kept longest | Labels reflect disclosure risk, not default lifespan | Base on purpose, record class, and obligations. |
| PUBLIC is kept forever | Being public does not mean indefinite storage is needed | Apply purpose-based lifecycles. |
| A CONFIDENTIAL label suffices to decide deletion | Lacks triggers, owners, and legal/policy basis | Combine multi-axis metadata. |
| Apply TTL only to the primary database | Logs/caches/exports/indexes/backups still retain data | Inventory, data map, and handle copies. |
| Legal hold applies across the entire system | Leads to over-retaining unrelated data | Scoped holds with decisions and review dates. |
| Job success means everything is deleted | Failed consumers or unexpired backups may persist | Audit per target, reconcile, and report exceptions. |
| Using `updatedAt` for every record's expiration | Value may change due to unrelated technical syncs | Define business triggers from SoRs. |
| Once encrypted, data can be kept arbitrarily long | Encryption does not remove minimization requirements | Limit duration and purpose independently. |
| Masking always anonymizes data | Linkability and mapping tables may remain | Evaluate derived assets and recipients. |
| Test/logs are assumed low-sensitivity by default | May contain production data or tokens | Classify by content, apply TTLs and cleanup. |
| Roll back policy by restoring a snapshot | May reopen revoked data or permissions | Reconcile current policies and requests post-restore. |
| Store raw payloads in deletion audits | Recreates a copy of disposed data | Log minimal metadata with appropriate access controls. |

## 20. Self-Assessment Checklist

- Have I distinguished **sensitivity label, data category, processing purpose, record class, and retention policy**?
- Do I understand why **labels do not independently determine retention days**?
- Does the policy state **triggers, owners, basis/obligations, and calculation rules** appropriately?
- Are there rules when data serves **multiple purposes** or has conflicting obligations/holds?
- Does assigning a high label **tighten permissions and copy controls** without automatically extending retention?
- Are there separate policies for **source, staging, cache, queue, DLQ, index, export, log, backup, and test**?
- Is there **scoped hold handling** with approvals, review dates, and post-lift re-evaluation?
- Does the policy engine use **metadata from trusted sources**, rejecting client-altered `expireAt` or labels?
- Do deletion jobs enforce **idempotency, execution-time policy checks, retries, reconciliation, and minimal audits**?
- When labels change or derived data is created, are **purposes and retention re-evaluated** instead of blindly inherited?
- When restoring backups, are mechanisms in place to prevent **unauthorized resurrection of validly disposed data**?
- Are **vocabulary, retention policy, assignment, and enforcement versions** managed separately?
- Do metrics expose **overdue items, failures, unprocessed copies, and unreviewed holds** rather than just job success counts?
- Can I explain **who approved the policy, why data is kept/deleted, and provide per-target disposal evidence**?

**Expected Learning Outcome:** Learners can design retention policies using classification labels as one control axis while determining durations from concrete purposes, record classes, obligations, and triggers; build proper metadata and policy versioning; enforce deletion/reduction with holds, authorization, auditing, and reconciliation; and govern logs, copies, backups, test data, and all related destinations across the data protection lifecycle.
