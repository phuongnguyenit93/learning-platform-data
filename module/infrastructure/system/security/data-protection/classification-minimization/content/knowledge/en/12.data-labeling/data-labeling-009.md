# Label version – Managing Data Label Versions

**Label version** is metadata indicating which version of **label definitions, handling rules, labeling assignments, or label-transmission contracts** applies and within what scope it is effective. Versioning enables an organization to explain why an asset received a given sensitivity tier in the past, identify which systems already understand updated rules, and prevent legacy copies or services from applying wrong policies.

For example, an initial label vocabulary has PUBLIC, INTERNAL, and CONFIDENTIAL. Later the organization adds RESTRICTED for secret keys and certain high-risk records. If a CSV export service still runs old rules, it might fail to recognize RESTRICTED and route data through standard sharing channels. A system storing only label strings without versions or safe handling for unknown values struggles to prevent this scenario.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, managing Label versions maintains results across **inventory, sensitivity classification, defining processing purposes, and sharing restrictions** through multiple system changes. This directly affects masking, collection limitation, retention, deletion, and protecting logs, exports, backups, and test data throughout the lifecycle.

> **Main point:** label versions are not merely for display or documentation. They must tie to verifiable protection decisions, accountable owners, validity states, applicability scopes, and safe compatibility mechanisms.

## 1. Why do label versions matter?

In practice, an asset can be written to a database, emitted in events, copied to caches, indexed in search, exported to files, and stored in backups. Each system may deploy on different schedules, understand different label sets, or retain historical classification decisions.

Without tracking versions, it is very hard to answer:

- At the time a file was exported, what **definition and protection requirements** did CONFIDENTIAL carry?
- Was the dataset re-evaluated when a sensitive field was added?
- Do event consumers already recognize the RESTRICTED code or only the old three tiers?
- Who approved a protection downgrade, and based on what evidence?
- After an incident, copies created under which policy version must be inspected?
- When rolling back an app, could the old version relax permissions on data recently escalated?
- When restoring a backup, do labels inside the snapshot still align with current definitions and policies?

Version management delivers **historical traceability**, **safe rollout mechanisms**, and **inputs for re-evaluation**. It does not itself replace authorization, encryption, masking, or deletion workflows.

## 2. Distinguishing version types commonly conflated

A single field named `labelVersion` is rarely enough to explain the full state.

| Version type | What changes? | Example | Inspection question |
| --- | --- | --- | --- |
| **Vocabulary version** | Standard code set, names, definitions, aliases, tier order | DATA_LABELS@2.0 | Does RESTRICTED exist and what does it mean? |
| **Handling policy version** | Controls enforced per label: read, export, share, masking | DATA_HANDLING@4.1 | For CONFIDENTIAL, who is permitted to export? |
| **Label assignment revision** | Labeling decision for **a specific asset/field/copy** | support-ticket-label revision 7 | Which tier does this asset carry, approved by whom? |
| **Asset/schema version** | Source content or structure; field lists may change | support-ticket schema v3 | Does a new field alter the required label? |
| **Metadata contract version** | How labels are transmitted and verified via API/event/file | label-envelope v2 | Do consumers understand new metadata fields? |
| **Detector/rule version** | Automated detection ruleset proposing labels | pii-scanner-rules 2026-11 | Under which rules did the machine suggest a label? |
| **Decision/evidence revision** | Approval record, risk review, or exception | decision DEC-104 revision 2 | Why was the prior decision replaced? |

**Example:** renaming the display label for CONFIDENTIAL from "Mật" to "Bảo mật" may be a change in vocabulary display metadata. It **does not necessarily** alter individual asset label assignments. Conversely, discovering a production token inside a file requires re-evaluating that asset and producing a new **assignment revision**, even when the vocabulary did not change.

### Four things to store separately

1. **What is the label?** Canonical ID and vocabulary version explain the definition.
2. **What controls does the label require?** Policy version specifies handling requirements.
3. **Who assigned it and when?** Revision of the decision applied to the asset.
4. **How do apps send/receive labels?** Metadata contract version and supported values.

Separating these clarifies when only display updates are needed, when new policies must ship, when assets need reclassification, and when consumers need upgrades.

## 3. Stable label codes, while definitions must be versioned

A **canonical label ID** is a code used for cross-system integration, such as INTERNAL, CONFIDENTIAL, or RESTRICTED. Users may see Vietnamese or English display names, yet code and policies should rely on governed canonical codes.

### Do not reuse old codes for different meanings

Suppose in version 1, INTERNAL means "internal to the organization, viewable only by relevant roles." If the next version silently changes it to "every employee may view" while other systems keep the old definition, sharing decisions diverge. Changes in meaning or protection boundaries must be **assessed, versioned, and rolled out under control**—never just editing one description line.

Example changes:

| Change | Common impact | Action required |
| --- | --- | --- |
| Fixing typo in display name | UI only, no definition change | Record revision and check UI; do not change permissions. |
| Adding Vietnamese translation | Display metadata | Keep canonical ID; verify UI mapping. |
| Adding RESTRICTED label | Legacy consumers may not recognize code | Upgrade compatibility, update policies, handle unknowns. |
| Shifting criteria from CONFIDENTIAL to RESTRICTED for a record type | May change which assets need classification and controls | Impact assessment, migration, and revisit assignments. |
| Merging legacy PRIVATE into CONFIDENTIAL | Meanings may not match | Build evidence-backed mapping, isolate uncertain cases. |
| Deprecating INTERNAL_ONLY | Old records still hold the code | Mark DEPRECATED with clear transition period. |
| Updating policy allowing exports | Direct impact on permissions and recipients | Version handling policy, test permissions, separate approval. |

Do not assume PRIVATE, PROTECTED, and CONFIDENTIAL are synonyms. **Aliases require mapping decisions** from verified sources; unclear legacy meanings require `PENDING_REVIEW`.

## 4. Designing codes and versioning strategies

An organization may use sequential numbers, release dates, or **Semantic Versioning** for config artifacts. There is no rule requiring every label vocabulary to use SemVer; what matters is **clearly defining version-bump and compatibility rules**.

### Example MAJOR.MINOR.PATCH convention

| Change type | Example | Reference handling |
| --- | --- | --- |
| **PATCH** | Wording tweak not altering meaning or boundaries | Update docs and verify interpretation remains unchanged. |
| **MINOR** | Adding new category where consumers support safe unknown handling | Test compatibility and update affected services. |
| **MAJOR** | Changing label meaning, removing code, or changing evaluation model | Approved migration, upgrade producers/consumers, review old labels. |

This is a **suggested convention**, not a technical guarantee. "Adding one label" can still break compatibility for a consumer using a closed enum. Therefore **a MINOR label does not automatically guarantee safe rollout**: decisions depend on real behavior at destination systems.

### Every version needs metadata

A vocabulary release should include:

- Stable **vocabularyId**, distinct version, and immutable artifact digest if supported.
- **status:** DRAFT, ACTIVE, DEPRECATED, or RETIRED per organizational rules.
- **effectiveFrom** and validity conditions; avoid confusing approval date with deployment date.
- **owner, approver, changeReason**, referencing decision records.
- **changelog** detailing added, redefined, retired codes, or alias updates.
- **compatibility rules** for producers, consumers, and policy engines.
- **migration/rollback reference** if changes affect data or permissions.

A version already used to make decisions must **be preserved for traceability**. Never silently edit an existing artifact while keeping the same version; if fixes are needed, issue a new revision or history-tracked erratum.

## 5. Label vocabularies and handling policies need separate lifecycles

**Vocabulary** answers "What does CONFIDENTIAL mean?" **Handling policy** answers "Which authorized roles may read, export, send to vendors, log, or copy?" The relationship between the two must be defined and tested.

Suppose vocabulary stays at `DATA_LABELS@2.0`, yet the business tightens export permissions for CONFIDENTIAL after discovering sharing risks. Then:

- Canonical IDs may **stay unchanged**.
- Many datasets' assignments may **not need label changes**.
- **Handling policy must bump version** and roll out to all relevant enforcement points.
- Tests must verify APIs, export tools, and service accounts enforce the new rules.

If a system checks only `vocabularyVersion` and assumes policies are unchanged, it may miss new protection requirements.

### Version relationship matrix

| Vocabulary | Handling policy | Asset | Conclusion |
| --- | --- | --- | --- |
| LABELS@1.0 | HANDLING@1.0 | Ticket labeled CONFIDENTIAL | Behavior follows initial active rules. |
| LABELS@1.0 | HANDLING@1.1 | Same ticket, same label | Export rights changed without changing assignment. |
| LABELS@2.0 | HANDLING@2.0 | Ticket with new `identityDocument` field | Re-evaluate sensitivity and update label if needed. |
| LABELS@2.0 | HANDLING@2.0 | Copy using `LABELS@1.0` metadata | Need approved mapping or deny high-risk sharing; do not assume equivalence. |

Recording a separate version on every business data row is unnecessary if using a **trusted catalog and policy registry**. However, which version drove decisions and copies must remain traceable—especially for exports, audits, and long-retained data.

## 6. Assignment revision: decision history on an asset

**Assignment revision** tracks the history of labels assigned to an asset, not the list of labels in the vocabulary. It answers:

- Which asset, content version, or schema version was evaluated?
- Which sensitivity tier and categories were decided?
- Which processing purposes, access scopes, and recipients were reviewed?
- Who proposed, who approved, based on which evidence?
- When did the decision take effect, and has it been superseded?
- Which enforcement workflows applied the label to stores and copies?

### Example history for one asset

| Assignment revision | Situation | Label and rationale | Action |
| --- | --- | --- | --- |
| **r1** | Dataset has only ticket type and timestamp | INTERNAL, no direct identifiers under current assessment | Approve for operational reporting. |
| **r2** | Added `contactEmail` to dataset | CONFIDENTIAL, contains personal contact info | Tighten read/export rights, review recipients. |
| **r3** | Live token discovered in ticket text | Requires RESTRICTED protection where token resides; incident response | Block generating source, inspect copies, assess secret revocation. |
| **r4** | Aggregate table created without ticket text | Assessed separately, never auto-downgraded | Review linkability and approve derived artifact. |

In this example, **DATA_LABELS@2.0** can stay constant across r1–r4. Changes occurred in **asset content and labeling decisions**.

For changes reducing protection, run a **downgrade review**: prove content or context changed sufficiently, verify whether originals or mapping tables remain, evaluate re-identifiability, and confirm approval authority. Never use "encrypted" or "moved to test" as downgrade reasons.

## 7. Effective timestamps and historical traceability

A single change can have multiple timestamps:

| Timestamp field | Meaning | Example |
| --- | --- | --- |
| **decidedAt** | When authorized person made the decision | 09:00 |
| **effectiveFrom** | When decision is permitted to take effect | 10:00 |
| **deployedAt** | When software or policy deployed in an environment | 10:15 |
| **observedAt** | When monitoring actually observed the new version | 10:20 |
| **supersededAt** | When assignment/policy was replaced by a newer one | Next day |
| **recordedAt** | When metadata was saved in the catalog | 09:03 |

These timestamps can differ. For instance, a decision is approved at 09:00 yet an old consumer has not updated by 10:00. Never rely on one `updatedAt` field to assume policies deployed everywhere cleanly.

In audits, distinguish **effective decision** from **version actually used by enforcement points**. This is vital input when investigating unauthorized exports or incidents from incomplete policy rollouts.

### Do not silently rewrite history

If an old assignment is found wrong, record a corrective decision with rationale linked to the prior revision. Retain metadata snapshots or immutable references to explain historical conclusions. This does not mean storing raw personal data forever: decision audits must also be minimized with appropriate retention.

## 8. Reference metadata for label versions

The template below describes **vocabulary**, **handling policy**, **asset assignment**, and **enforcement state**. This is design metadata, not ready-to-run syntax for a specific product.

~~~yaml
labelGovernance:
  vocabulary:
    id: DATA_LABELS
    version: "2.0.0"
    status: ACTIVE
    effectiveFrom: "2026-11-30T08:00:00Z"
    ownerRole: data_governance
    values:
      - PUBLIC
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    migrationRef: LABELS_V2_MIGRATION

  handlingPolicy:
    id: DATA_HANDLING
    version: "4.1.0"
    vocabularyRef: "DATA_LABELS@2.0.0"
    status: ACTIVE
    policyDecisionRef: DEC-HANDLING-042

assetLabel:
  assetRef: support-attachments
  sourceSystem: support-service
  assetSchemaRef: "support-attachment-schema@3"
  sensitivity: CONFIDENTIAL
  categories: [DOCUMENT_ATTACHMENT, FREE_TEXT]
  vocabularyRef: "DATA_LABELS@2.0.0"
  assignmentRevision: 7
  reviewStatus: APPROVED
  reasonRef: CLASSIFICATION_ASSESSMENT_051
  assignedByRole: data_owner
  approvedAt: "2026-11-30T08:30:00Z"
  effectiveFrom: "2026-11-30T09:00:00Z"
  supersedesRevision: 6
  handlingPolicyRef: "DATA_HANDLING@4.1.0"
  purposeRefs: [SUPPORT_RESOLUTION]
  retentionPolicyRef: SUPPORT_ATTACHMENT_RETENTION
  reviewTriggers:
    - new_sensitive_field
    - new_processing_purpose
    - new_external_recipient
    - detector_finding_changed

enforcementObservation:
  serviceRef: support-export-service
  metadataContractRef: "LABEL_ENVELOPE@2"
  observedVocabularyRef: "DATA_LABELS@2.0.0"
  observedHandlingPolicyRef: "DATA_HANDLING@4.1.0"
  observationStatus: VERIFIED
  observedAt: "2026-11-30T09:05:00Z"
~~~

**Note:** `reviewStatus=APPROVED` in the example is an illustrative placeholder. In real environments, authorized personnel must confirm content, scope, and basis. `observationStatus=VERIFIED` must be backed by verification evidence, not merely self-reported by the service. Assets containing `FREE_TEXT` documents require re-evaluation if unexpected sensitive data appears.

Metadata catalogs and policy registries should avoid storing **real document payloads or secrets** merely to prove labels. Use `assetRef`, `decisionRef`, `schemaRef`, verification codes, and summaries sufficient for traceability.

## 9. Exchanging labels across APIs, events, files, and external systems

Every data transfer path needs a contract on **how producers attach labels**, **how consumers verify them**, and **how incompatibility is handled**.

### Example versioned event metadata

~~~json
{
  "eventType": "SupportTicketChanged",
  "eventId": "evt-9c31",
  "metadataContractVersion": 2,
  "classification": {
    "label": "CONFIDENTIAL",
    "vocabularyRef": "DATA_LABELS@2.0.0",
    "assignmentRevision": 7,
    "policyRef": "DATA_HANDLING@4.1.0"
  },
  "purposeRef": "SUPPORT_RESOLUTION",
  "payload": {
    "ticketRef": "T-84",
    "issueType": "DELIVERY_DELAY"
  }
}
~~~

Events should include only fields needed by consumers. Never dump entire customer profiles into events hoping the CONFIDENTIAL label prevents misuse.

**Distrust label metadata self-declared by external clients.** When receiving data, authenticate sources, check sender rights, validate contracts, and reconcile labels against authoritative policies/sources. If metadata drives authorization, ensure it cannot be arbitrarily tampered with undetected.

### CSV, PDF, or export files

Not every format has standard label support preserved by all tools. On export:

- Record labels and versions in a trusted catalog or file-management log.
- Set view, download, sharing, and expiration rules by **actual file content**.
- Verify whether target tools preserve labels or need another mapping mechanism.
- Never put secrets or personal info in filenames just for recognition.
- If metadata is dropped, **do not treat the file as PUBLIC** or apply broad default permissions.

For copies from third parties, document label mapping rules and data handling obligations. A sender using the word "internal" does not mean it equals your organization's INTERNAL label.

## 10. Compatibility across versions

**Backward compatibility:** newer systems read and process older data/labels under safe rules. **Forward compatibility:** older systems may encounter data/labels produced by newer versions and must follow predefined handling.

| Producer | Consumer | Situation | Handling direction |
| --- | --- | --- | --- |
| LABELS@1 | LABELS@1 | Same supported code set and policy | Still check purpose, fields, rights, policy version. |
| LABELS@1 | LABELS@2 | New consumer reading old labels | Approved mapping per old definition; trace original. |
| LABELS@2 | LABELS@1 | Producer sends RESTRICTED unknown to old consumer | Do not default to INTERNAL/CONFIDENTIAL; block high-risk sharing or use safe mapping gateway. |
| LABELS@2 | LABELS@2 | Same vocabulary, differing policy versions | Check active enforcement policy; not just label ID. |
| External label | Internal | Unclear PRIVATE/SENSITIVE codes | Pending confirmation, apply conservative protections. |

**Fail-safe on unknown:** when encountering an unrecognized label or version, systems must never default to broader permissions. Depending on flow, reject, quarantine, or store minimally while blocking reads/exports until reviewed. Specific policies must consider availability: a critical queue might temporarily buffer messages for reprocessing without spreading sensitive payloads.

### Distinguishing contract errors from business errors

A service may parse the string `"RESTRICTED"` yet still lack permission to return that content to a user. **Understanding a label** differs from **being authorized to use data**. Checks must combine actor, purpose, scope, action, recipient, and policy approval status.

## 11. Controlled migration between two versions

Migration is not merely changing a label string in a database. It can impact thousands of assets, copies, DLP rules, APIs, data warehouses, export tools, and partners.

~~~mermaid
flowchart TD
    A["Propose new label or policy version"] --> B["Analyze changes and impact"]
    B --> C["Inventory assets, producers, consumers, and copies"]
    C --> D["Approve mappings, controls, and rollback"]
    D --> E["Deploy registry/validators supporting old versions too"]
    E --> F["Upgrade enforcement before expanding emitted data"]
    F --> G["Migrate metadata and assignments with checks"]
    G --> H["Canary, permission tests, and destination reconciliation"]
    H --> I{"Compatibility and protection pass?"}
    I -->|No| J["Block risky sharing and fix / safe rollback"]
    J --> H
    I -->|Yes| K["Activate new version in force"]
    K --> L["Monitor drift, legacy versions, and copies"]
    L --> M["Retire old support per approved plan"]
~~~

### Practical rollout workflow

1. **Assess change scope:** definition change, added code, handling change, assignment change, or metadata structure?
2. **Inventory dependencies:** apps, jobs, APIs, message brokers, object storage, catalogs, DLP, dashboards, exports, backups, tests, and partners.
3. **Build mapping tables:** which old code maps to which new code, which cases cannot auto-map, and who approves.
4. **Place security guardrails:** services not yet understanding the new version must not widen read/export access; rollback configs must never relax permissions.
5. **Deploy ability to read the new version:** update registries, validators, PDPs, and consumers before producers widely emit new values.
6. **Relabel where needed:** follow approved rules, record assignment revisions, avoid overwriting history.
7. **Canary and test:** roll out to a small approved scope, testing both positive and negative paths.
8. **Backfill, reconcile, and handle copies:** verify metadata on indexes, caches, files, derived tables; log unreachable locations as gaps.
9. **Activate, monitor, and retire old versions:** after confirming no dependent consumers remain or exceptions are governed.

The order "consumers understand and protect data first, producers emit new labels second" is usually safe. However, specific migrations must account for architecture, transactions, and environments; services may need a **dual-support phase** or temporary translation gateways.

## 12. Reclassification and downgrades: preserving protection history

Assignment changes can be **upgrades** (increasing protection) or **downgrades** (reducing tier). Clearly record rationale and copy impacts.

### When increasing sensitivity

Suppose a dataset was marked INTERNAL, then emails and private content are discovered:

- Re-determine the label by content and policy; CONFIDENTIAL or higher may be needed per assessment.
- Block/restrict existing access paths before further exports occur.
- Inspect copies created under the old assignment, including caches, CSVs, indexes, logs, and test environments.
- Assess recipients and when data was shared; execute incident procedures if leakage evidence exists.
- Save the new revision, `decisionRef`, effective timestamp, and remediation outcomes.

### When lowering sensitivity

A transformed artifact does not auto-downgrade by deleting names or hashing. Ask:

1. Which sensitive fields and linkability remain?
2. Can data be re-identified from other sources, keys/mapping tables, or overly small groups?
3. Where do originals still exist, and who has access?
4. Do purposes, recipients, and applicable regulations permit the lower protection level?
5. Who approved the conclusion, with verification evidence and transformation version?

When downgrading **a derived copy**, never automatically downgrade originals, logs, backups, or prior exports. Each location may hold different content and must be evaluated in its own scope.

## 13. Pseudocode enforcement on version mismatch

The pseudocode below illustrates relationships among registry, assignment, and policy. It is **not a complete implementation**; real systems must authenticate and authorize, prevent metadata spoofing, verify resource rights, and protect policy sources.

~~~text
function authorizeExport(principal, assetRef, purposeRef,
                         requestedFields, recipientRef):
    assertAuthenticated(principal)

    assignment = trustedCatalog.getActiveAssignment(assetRef)
    if assignment is null or assignment.reviewStatus != "APPROVED":
        deny("No approved classification")

    vocabulary = trustedRegistry.resolve(assignment.vocabularyRef)
    if vocabulary is null or not vocabulary.activeOrSupported:
        deny("Unknown or unsupported label vocabulary")

    label = vocabulary.resolveSensitivity(assignment.sensitivity)
    if label is null:
        deny("Unknown sensitivity label")

    policy = trustedPolicyRegistry.resolve(assignment.handlingPolicyRef)
    if policy is null or not policy.approvedForEnforcement:
        deny("Handling policy not available")

    if not policy.canExport(
        principal = principal,
        asset = assetRef,
        fields = requestedFields,
        purpose = purposeRef,
        recipient = recipientRef,
        label = label
    ):
        deny("Export outside approved scope")

    result = dataService.queryAuthorizedRows(
        assetRef, requestedFields, principal, purposeRef
    )
    output = policy.applyRequiredProjectionAndMasking(
        result, recipientRef
    )
    safeAuditEvent(
        actorRef = principal.reference,
        assetRef = assetRef,
        assignmentRevision = assignment.revision,
        vocabularyRef = assignment.vocabularyRef,
        policyRef = assignment.handlingPolicyRef,
        purposeRef = purposeRef,
        decision = "ALLOW_EXPORT"
    )
    return output
~~~

**Race condition case:** assignment metadata may change between check and export completion. High-risk systems require version/epoch checks, consistent snapshots, or re-validating policies right before final emission, depending on architecture.

Export outputs must carry **controlled label metadata** and continue to be governed post-creation, including download rights, recipients, duration, and deletion. Audits should store references and outcomes, never logging full data.

## 14. Rollback and recovery after label changes

Rolling back code or registries is not simply restoring everything to an old state. If the new version identified RESTRICTED data, reverting to an old policy permitting broad export can cause exposure.

Distinguish:

- **Feature rollback:** disable new label/event emission paths or features using them.
- **Metadata contract rollback:** revert to a supported format when doing so preserves protection meaning.
- **Policy enforcement rollback:** perform only while maintaining mandatory protections; never auto-relax permissions.
- **Assignment rollback:** any protection-lowering change requires a fresh review, not merely resetting revision numbers.

### Safe rollback checklist

1. Which versions are currently running across producers, consumers, and enforcement points?
2. Did new rules tighten permissions or identify higher-sensitivity data?
3. Can **new protection rules** be kept active while pausing new features?
4. Could copies/events/files emitted under the new version be misread by old consumers?
5. Do queues, DLQs, backups, or caches hold new metadata that must be blocked from processing?
6. Who approves the rollback plan and verifies permissions post-rollback?
7. Is there evidence of actual system state and unresolved exceptions?

**Restoring from backups** follows the same principle. Snapshots may contain old assignments. On recovery, reconcile with the registry and current decisions; never use old labels inside a snapshot to reopen sharing paths restricted by newer policies.

## 15. Label versions across the data lifecycle

A single label decision can affect many copy types and uses. The following table helps avoid blind spots during version upgrades.

| Lifecycle point | Version-mismatch risk | Control |
| --- | --- | --- |
| **Collection** | New forms or schemas add fields without updated labels | Review fields, necessity, purpose, and classification pre-release. |
| **Database / SoR** | Old assignment no longer reflects current schema | Trigger reclassification; attach `schemaRef` and assignment revision. |
| **API** | Old consumers misparse enums or lack field-level permissions | Contract versioning, validators, purpose-based access, projection. |
| **Events / queues / DLQ** | New messages carry new labels; old workers mishandle or replay old messages | Consumer version checks, quarantine unsupported, proper retention. |
| **Caches / read models / indexes** | Copy labels or permissions not updated | Propagation, invalidation, and label/permission reconciliation. |
| **CSV / PDF exports** | Label metadata stripped or aliases interpreted differently | Catalog reference, separate sharing rules, post-export checks. |
| **Logging / tracing** | Old policy logs newly sensitive fields | Schema allowlist, source redaction, log pipeline checks. |
| **Backup / archive** | Restores old labels or expired data | Govern snapshot schedules, reconcile current policies, controlled restore. |
| **Dev/test** | Old production copies still hold sensitive data yet treated as test | Prefer synthetic data; assess labels by real content. |
| **Retention / deletion** | New policy changes retention/deletion scope while copies follow old rules | Track distinct `policyRef`, process source and copies, log exceptions. |

**Retention must not be inferred solely from label version.** Retention periods depend on purposes, obligations, and separately versioned retention policies. Sensitivity labels affect storage protection, yet do not automatically dictate how long data is kept.

Similarly, **changing a label does not delete excess data**. When unneeded contact info is found in an export, dropping non-purpose fields or creating aggregates is usually better than simply raising the label to keep copying everything.

## 16. Testing version compatibility and deployment quality

| Test scenario | Expected outcome |
| --- | --- |
| Producer emits RESTRICTED label unsupported by consumer | Does not auto-drop to INTERNAL/CONFIDENTIAL; blocks high-risk sharing/handling or isolates. |
| Consumer reads legacy PRIVATE label lacking mapping | Does not auto-infer equivalence; creates review request. |
| Change `displayNameVi` of CONFIDENTIAL | Canonical ID and controls unchanged; UI shows updated translation properly. |
| Change handling policy while vocabulary stays constant | Export rights actually change per new policy; verified by tests. |
| Add `contactEmail` field to reporting dataset | Triggers new assignment evaluation; does not leak field via API/export. |
| Pseudonymized dataset proposed for downgrade | Requires linkage review and approval; does not auto-lower tier. |
| Receive new-version event then replay from old DLQ | Validator supports version or quarantines safely; never bypasses policy. |
| App rollback after tightening policy | Does not reopen restricted read/export permissions. |
| Restore backup containing old labels | Reconciles data and current decisions before sharing. |
| Generate CSV from CONFIDENTIAL source | Export stays protected per content; does not lose policy just from missing tags. |
| Asset has `reviewStatus=PENDING_REVIEW` | Never treated as PUBLIC or auto-permitted for broad sharing. |
| Scanner updates detector version | Generates proposals/reviews per rules; does not auto-overwrite approved assignments. |
| API receives client-tampered label metadata | Distrusts it for privilege escalation; validates via trusted registry. |
| New decision active yet one service undeployed | Out-of-sync alert, restricts related operations; never reports rollout complete. |

### Monitoring metrics

- Percentage of services and policy enforcement points running **supported versions**.
- Count of unrecognized label codes or `vocabularyRef` values.
- Count of assets holding stale assignment revisions relative to current schemas and decisions.
- Count of events in DLQs due to incompatible contracts/labels.
- Count of exports or copies **lacking linked metadata and policies**.
- Count of downgrade requests pending review and rejected requests.
- Access-control test pass rate after deploy or rollback.
- Propagation lag of label and policy changes to caches, indexes, and warehouses.
- Percentage of data with lineage back to sources and classification decisions.

Measurements should use reference codes, states, and counts; never create extra logs containing customer data or secrets just to prove label states.

## 17. Case study exercise: upgrading labels in a support system

A support platform currently has:

~~~text
Vocabulary V1:
  PUBLIC, INTERNAL, CONFIDENTIAL

Handling V1:
  CONFIDENTIAL -> support staff can view assigned tickets,
                  can export with general permissions

Support service:
  ticketId, issueType, customerMessage, contactEmail
  assignment revision r3 = CONFIDENTIAL

Search index:
  ticket docs, snippets, contactEmail

Export worker:
  only understands Vocabulary V1; no per-field checks

Notification queue:
  holds old messages referencing tickets

Vocabulary V2 (proposed):
  adds RESTRICTED

Handling V2 (proposed):
  RESTRICTED -> special permissions required, no direct export
  CONFIDENTIAL -> export requires purpose-based approval
~~~

A new scan detects some tickets containing **ID document images** and some tickets containing **accidentally pasted access tokens** inside `customerMessage`. The dev team wants to switch all tickets to RESTRICTED immediately, deploy Vocabulary V2 first, and update services later.

### Tasks

1. Distinguish which versions must change and why.
2. Identify the risks of "emitting Vocabulary V2 first, updating consumers later."
3. Design a phased migration covering policies, legacy data, exports, and copies.
4. Explain how to set assignment revisions for tickets holding documents or tokens.
5. State conditions under which a report **containing only monthly ticket counts** can receive a lower label.
6. List pre-release tests and rollback verification checks.

### Reference solution guide

**Question 1 – Separate versions.** Adding RESTRICTED changes the vocabulary. New export rules change the handling policy. Tickets holding ID images or tokens must be assessed and receive new assignment revisions matching content. If event label envelopes change, metadata contracts need their own version. Detector rules should also record versions when scan outputs feed decisions.

**Question 2 – Legacy consumer risk.** An export worker unaware of RESTRICTED might ignore the new label or coerce it to a lower tier, exposing data. Adding validators/mappings and deny guardrails before broad emission of the new label is mandatory. Never rely on promises to "upgrade the worker in the next release."

**Question 3 – Migration.** Map dependencies across support service, search index, export worker, queues, logs, backups, and test tools. Upgrade policy enforcement and version awareness in consumers; verify permissions and exports; record old/new mappings; relabel at-risk assets; inspect already-exported copies; monitor incompatibility errors and complete migration with evidence.

**Question 4 – Revisions and incident response.** Tickets with ID images may require a higher tier per policy; tokens pasted in text must be handled as secret exposure—stopping generation and evaluating token revocation/rotation plus copies. Never auto-delete evidence needed for investigation. New assignments record rationale, `decisionRef`, and reviewer; retain old label history for traceability.

**Question 5 – Aggregate report.** Keep only counts and reporting period; examine inference from small groups and source-combination capability. Data owner approves the derived label. Downgrading an aggregate report **does not mean** downgrading original support tickets or the search index.

**Question 6 – Testing.** RESTRICTED events reaching old consumers must be safely blocked; exporting RESTRICTED tickets denied; exporting CONFIDENTIAL follows purpose and approvals; indexes and copies carry matching rights; logs exclude tokens; queue replays never bypass policies; rollbacks do not reopen broad exports; backup restores do not turn old classification decisions into active policies.

## 18. Mistakes to avoid

| Mistake | Why unsafe or inaccurate | Improvement |
| --- | --- | --- |
| Storing only labels without versions or decisions | Cannot reconstruct historical meaning and rationale | Store `vocabularyRef`, `assignmentRevision`, `decisionRef`. |
| Merging all version types into one number | Unclear whether policy, schema, or assignment changed | Version each artifact separately and link them. |
| Redefining an old label under the same version | Consumers interpret differently over time | Issue a new version and assess compatibility. |
| Assuming MINOR is always compatible | Closed consumer enums can fail on added labels | Run real compatibility tests. |
| Defaulting unrecognized labels to INTERNAL | Risk of exposing RESTRICTED data | Block or quarantine high-risk operations; approved mappings. |
| Labeling RESTRICTED while still exporting raw data | Labels do not enforce controls by themselves | Policy enforcement, field minimization, permission checks. |
| Changing assignment and assuming copies updated | Indexes, exports, backups hold old content/metadata | Data maps, propagation, and per-destination reconciliation. |
| Rolling back policies regardless of permissions | Reopens previously closed leak paths | Roll back features while keeping proper protection guardrails. |
| Auto-downgrading after masking | Re-identification or mapping tables may remain | Assess derived risks and require downgrade approval. |
| Using label version as retention period | Purpose/obligations go unexamined | Attach independent `retentionPolicyRef`. |
| Testing only happy paths | Errors/retries/restores easily use stale versions | Test DLQs, crashes, exports, backups, and rollbacks. |

## 19. Self-assessment checklist

- Have I separated **vocabulary version, handling policy version, assignment revision, schema version, and contract version**?
- Do canonical IDs maintain stable meanings, while semantic shifts are **versioned and approved**?
- Does every version have an **owner, status, effective date, changelog, and migration/rollback docs**?
- Can I explain why an asset carried a specific label at **a point in the past**?
- Does modified or merged data trigger **reclassification** instead of keeping old labels blindly?
- Do unknown labels or faulty version metadata trigger **safe handling**, never defaulting to PUBLIC/INTERNAL?
- Do consumers and enforcement points understand new labels/policies **before producers expand emitted data**?
- Are legacy alias mappings approved with deadlines to retire deprecated codes?
- Does every downgrade decision include **content evaluation, linkability checks, and a reviewer**?
- Do APIs, events, indexes, caches, CSVs, logs, backups, and tests **propagate and protect labels per content**?
- Are retention and deletion managed by **purpose and separate lifecycle policies**, not inferred from version numbers?
- Are there tests for **unknown labels, old events, DLQ replays, rollbacks, restores, and export permission changes**?
- Are there metrics showing **which systems hold old versions, which assets need review, and which copies remain unreconciled**?

**Expected learning outcome:** learners can distinguish and govern label-related version types, design metadata to trace classification decisions, evaluate producer/consumer compatibility, plan migrations and rollbacks without relaxing permissions improperly, and verify label enforcement across APIs, events, logs, copies, test data, retention, and deletion workflows across the entire lifecycle.
