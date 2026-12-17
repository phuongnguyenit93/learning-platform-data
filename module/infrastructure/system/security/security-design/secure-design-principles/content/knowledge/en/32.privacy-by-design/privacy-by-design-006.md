# Right to Delete and Retention: Designing Safe Data Erasure Rights and Retention Limits

## 1. Problem Statement: Data Should Not Exist Forever Just Because Systems Can Store It

A customer closes their account and requests deletion of their personal data. The application deletes the row in the users table and returns `"Deleted successfully."` Yet the customer's email still lives in the search index, analytics profiles, application logs, CSV exports, data warehouse, and backups. A month later, operations restores an old snapshot, accidentally bringing part of the deleted profile back into the system.

This scenario shows that **the right to delete (right to erasure)** and **retention / storage limitation** must be designed across the entire data lifecycle. A single SQL `DELETE` statement is insufficient proof that privacy has been enforced.

Within the **Secure Design Principles** module, this is a **privacy by design** problem combined with **least privilege, secure defaults, defense in depth, trust boundaries, attack surface reduction, and fail secure**. Good design ensures:

- Data is collected and stored only for defined purposes.
- Expiration, deletion, or anonymization rules exist from data creation.
- Authorized individuals can submit deletion requests that are verified and processed under applicable rules.
- Unmanaged copies are avoided and deleted data cannot reappear.
- Processing can be evidenced without creating another store of sensitive personal data.

**Scope Note:** the right to delete is not absolute across all laws or situations. Document retention obligations, evidence preservation, dispute handling, system security, or remaining valid processing bases may apply. This lesson covers technical design methods; concrete durations and exceptions must be determined by legal/policy teams based on product, jurisdiction, and data class.

### Learning Objectives

After this lesson, learners can:

1. Distinguish on-demand deletion from scheduled retention deletion, soft deletion, hard deletion, anonymization, and crypto-erasure.
2. Construct a data map, retention/deletion policies, and controlled exception handling.
3. Design secure deletion request workflows spanning multiple systems and verifying outcomes.
4. Resolve tensions among deletion rights, backups, disaster recovery, audits, and retention obligations.
5. Identify risks of leakage, wrongful deletion, incomplete deletion, and data resurrection via sync or restore.

## 2. Concepts That Must Not Be Equated

| Concept | Meaning | Design Consequence |
| --- | --- | --- |
| **Right to delete / erasure** | Request to erase data tied to a subject under applicable conditions | Requires intake, verification, decisioning, execution, and response |
| **Retention** | Rule keeping a data category for a specific purpose for a duration or until an event | Requires policies, start triggers, expiration dates, and automated enforcement |
| **Storage limitation** | Do not keep identifiable data longer than necessary for valid purposes | Must evaluate copies, exports, metadata, and derived data |
| **Data minimization** | Collect only needed data at appropriate granularity | Reduces locations and records requiring later deletion |
| **Soft delete** | Mark records as no longer served | Does not mean data has been removed from storage |
| **Hard delete** | Remove records from the target store per storage mechanism | Snapshots, replicas, logs, versions, or backups may persist |
| **Anonymization** | Transform data so it is no longer linked to individuals by reasonable means | Must evaluate real-world re-identification risk |
| **Pseudonymization** | Replace identifiers with substitute codes while linkability remains | Typically still managed as personal data |
| **Crypto-erasure** | Render ciphertext unreadable by destroying appropriately scoped keys | Effective only if every relevant copy relies on unrecoverable keys |
| **Legal hold / retention exception** | Temporarily preserve a dataset under valid requirements despite normal expiry | Requires scope, basis, owner, review date, and dedicated authority |

Two parallel flows operate: **subject-requested deletion** and **automated expiration at retention end**. Both pass through the same data catalog, policy decision logic, execution actions, and evidence mechanisms.

### Deletion Rights Differ from Consent Withdrawal

A user withdrawing marketing consent may need messaging halted immediately per policy. However, invoice data from transactions may still require retention under an independent obligation. The system must evaluate **purpose, basis, and dataset**, rather than assuming a "Withdraw Consent" button should wipe the entire account immediately.

Similarly, a user may request account deletion while remaining a party to transactions with others. The system may need to strip unneeded identifiers, unlink records, restrict access to retained parts, and clearly communicate what cannot yet be deleted. Final handling depends on applicable policy rather than an isolated endpoint decision.

## 3. Retention Is a Design Policy, Not End-of-Quarter Cleanup

A useful retention policy must specify:

1. **Data category**: user profiles, delivery addresses, access logs, invoices, chat transcripts, analytics data, etc.
2. **Processing purpose**: service delivery, security, accounting, support, research, or other valid obligations.
3. **Basis and approver**: which policy permits or requires retention.
4. **Clock start trigger**: at collection, transaction completion, account closure, or case closure.
5. **End condition**: concrete time boundary or verified business event.
6. **Action at expiry**: delete, verifiable anonymization, de-identification, or move to restricted archive.
7. **Exceptions**: legal hold, disputes, investigations, minimum retention mandates, or approved security risks.
8. **Execution scope**: all systems and copies requiring handling, including processors.
9. **Evidence**: outcomes, failures, exception statuses, and auditability.

### Illustrative Policy Table

The durations below are **assumptions for a sample product**, not legal periods or default recommendations:

| Data Group | Purpose | Start Event | Sample Rule | Action at Expiry |
| --- | --- | --- | --- | --- |
| User profiles no longer needed for service | Account management | Valid account closure | Workflow deletion, 30-day internal processing window | Delete or document exception |
| Error logs with identifiable IDs | Operations and debugging | Log creation date | Retain 30 days if policy permits | Auto-expire and purge/de-identify |
| Granular analytics data | Product improvement | Collection date | Retain 90 days while purpose remains | Delete or aggregate non-re-identifiably |
| Routine backups | DR and incident recovery | Snapshot date | 45-day rolling cycle | Expire and purge per platform capability |
| Invoices and transaction records | Financial obligations | Policy-defined event | Per verified legal requirements, unfixed in example | Retain boundedly then delete on schedule |
| Records under legal hold | Authorized evidence preservation | Hold approval | Until hold release and reassessment | Delete portions lacking retention basis |

Never generalize a "30-day period" from an example across every country, record type, or customer. **Policies must be versioned and owned**; when policies change, determine how legacy records are impacted and whether retroactive application applies.

### Easy-to-Miss Timestamp Bugs

- Using account signup date as the clock start for all data, even invoices or transactions created years later.
- Leaving timestamp fields un-updated so records never expire.
- Automatically "extending retention" on every data read without an approved reason.
- Inconsistent timezones or event definitions causing premature deletion or over-retention.
- Setting replica, cache, and object storage TTLs longer than primary policy without tracking exceptions.
- Letting each microservice pick a different duration and interpretation.

Store event timestamps in a standardized format alongside policy version and retention reason, then compute expiration dates using tested policy functions. **Never let clients send an arbitrary expiration date and treat it as a trusted retention decision.**

## 4. Data Inventory: You Cannot Delete What You Cannot Locate

The first step in deletion architecture is building a **data lineage map**. For a single user identifier, data can reside in:

- Transactional databases, relational tables, and JSON inside free-text columns.
- Search indexes, caches, CDNs, session stores, object storage, and downloadable artifacts.
- Event buses, message queues, dead-letter queues, replay logs, and downstream consumers.
- Analytics stores, data lakes, staging tables, predictive models, feature stores, and training datasets.
- APM, tracing, metrics, application logs, audit logs, support tools, and monitoring vendors.
- Backups, snapshots, replicas, DR environments, and manual exports.
- Third-party providers, integration partners, or contractual subprocessors.
- End-user devices, offline caches, and clients syncing after prolonged disconnection.

Not every location holds identifiable personal data, yet each must be **systematically audited**, because IPs, device IDs, hashed IDs, attribute combinations, or request logs can still link back to an individual.

### Sample Data Inventory Entry

| Inventory Field | Example Entry |
| --- | --- |
| Dataset / owner | `customer_profile` — Accounts Team |
| Subject and lookup keys | `account_id`; related `subject_id` mapping tables |
| Purpose / basis | Account provision, customer support, security |
| Storage / copies | Primary DB, replica, search, analytics, backup |
| Subprocessors | Email system and contracted support provider |
| Classification | PII, sensitive, or aggregated records |
| Retention limit | Policy ID, version, trigger event, and deadline |
| Deletion mechanism | API, purge job, TTL, controlled manual handling |
| Verification | Non-queryability checks, result logs, reconciliation |
| Exceptions / risks | Dispute records, active-cycle backups, offline devices |

**Common Weakness:** maintaining only a direct `account_id → profile` mapping while emails remain in orders, surrogate IDs sit in analytics events, and raw rows live in the warehouse. Deletion architecture must map every path linked to a subject while preventing any user from deleting another subject's data.

## 5. Modeling the Data Lifecycle from Creation

When creating new data, systems should know its **purpose, retention limit, and expiration action**. This cuts down "orphaned" records waiting for someone to write a batch job later.

~~~mermaid
flowchart TD
    A["Collect with purpose and policy"] --> B["Store data + retention metadata"]
    B --> C["Use within scope; monitor access"]
    C --> D{"Deletion request or expiration?"}
    D -->|"Not yet"| C
    D -->|"Yes"| E["Verify and evaluate retention basis"]
    E --> F{"Approved exception?"}
    F -->|"Yes"| G["Retain required subset, restrict access, set review date"]
    G --> H["Review or release hold"]
    H --> E
    F -->|"No"| I["Delete/anonymize within scope and fan-out"]
    I --> J["Verify each target + record outcome"]
    J --> K["Close request once criteria met"]
~~~

One implementation pattern attaches lifecycle metadata attributes:

~~~json
{
  "data_category": "profile_contact",
  "subject_reference": "subject-ref-8fa7",
  "purpose": "account_service",
  "policy_id": "POL-PROFILE-4",
  "policy_version": 3,
  "retention_trigger": "account_closure",
  "triggered_at": "2026-10-01T10:00:00Z",
  "eligible_for_deletion_at": "2026-10-31T10:00:00Z",
  "exception_reference": null
}
~~~

This is an illustrative model, not a universal schema. Dates are synthetic examples. Never expose full purpose histories and raw identifiers in public metadata records. **Metadata itself can be personal data** if linkable to a subject.

### Eligibility Time vs. Actual Completion Time

**Eligible for deletion** is when no policy basis remains to retain data. **Deletion completed** is when required actions have actually finished or been classified as valid exceptions with clear limits and evidence. The two timestamps differ: jobs can lag, external systems can fail, or backups follow independent rotation cycles.

Systems must track this lag and never turn "job accepted" into a claim that "data has vanished everywhere."

## 6. Designing the Deletion Request Workflow

End-to-end flow:

~~~mermaid
flowchart TB
    User["Subject or valid representative"] --> Portal["Deletion request channel"]
    Portal --> Verify["Authenticate and verify authority"]
    Verify --> Case["Case manager: request ID, scope, and deadline"]
    Case --> Policy["Policy / legal exception evaluator"]
    Policy --> Decision{"Decision per data group"}
    Decision -->|"Delete"| Orchestrator["Deletion orchestrator + durable work queue"]
    Decision -->|"Retain with valid basis"| Hold["Restricted store + review schedule"]
    Decision -->|"Need more info"| Pending["Pending status; reasonable supplemental request"]
    Orchestrator --> DB["Primary DB / object storage"]
    Orchestrator --> Search["Search / cache / CDN"]
    Orchestrator --> Analytics["Warehouse / derived data"]
    Orchestrator --> Partners["Processors / partners"]
    Orchestrator --> Backup["Backup expiry + replay safeguards"]
    DB --> Receipt["Evidence / per-system status"]
    Search --> Receipt
    Analytics --> Receipt
    Partners --> Receipt
    Backup --> Receipt
    Receipt --> Case
    Hold --> Case
    Pending --> Case
    Case --> Response["Accurate response to requester"]
~~~

Core components:

1. **Intake:** accept requests on supported channels, issuing a tracking ID and receipt timestamp.
2. **Identity/authority verification:** confirm requester is the subject or authorized representative without over-collecting sensitive ID documents.
3. **Policy decision:** determine what can be deleted, what must be kept, the basis, and exception approvers.
4. **Deletion orchestration:** dispatch tasks to every data store and processor with retries and independent status tracking.
5. **Verification:** collect evidence that target actions completed within scope.
6. **Communication:** report results, retained portions, pending items, and appeal/escalation paths per policy.

Never cram this workflow into a short-timeout synchronous endpoint. It spans multiple steps requiring **durable workflows**, consistent state, and safe, idempotent retries.

## 7. Deletion Request States and Communication

Illustrative state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Received: Request received
    Received --> Verification: Verify authority
    Verification --> Rejected: Invalid / unauthorized
    Verification --> PolicyReview: Verification passed
    PolicyReview --> NeedsInfo: Reasonable info needed
    NeedsInfo --> PolicyReview: Info provided
    PolicyReview --> Processing: Data eligible for deletion
    PolicyReview --> RetentionException: Only retainable data present
    Processing --> Verifying: Systems responded
    Verifying --> Processing: Retries needed / incomplete
    Verifying --> Completed: Completion criteria met
    Verifying --> Partial: Exceptions or incomplete targets remain
    RetentionException --> Partial: Notice and review schedule set
    Partial --> Processing: Exception expired / retry succeeded
    Rejected --> [*]
    Completed --> [*]
~~~

Technical states must be explicitly defined:

| State | Meaning | Permitted User Communication |
| --- | --- | --- |
| `Received` | Request received and durably persisted | "Request received" |
| `Verification` | Verifying requester identity and scope | "Verification required" |
| `PolicyReview` | Evaluating purposes and exceptions | "Under review" |
| `Processing` | Deletion actions executing across systems | "In progress; not yet complete" |
| `Verifying` | Reconciling deletions and partner responses | "Verifying outcomes" |
| `Partial` / `Exception` | Some deleted; some retained or still pending | "Partially processed," noting remaining scope appropriately |
| `Completed` | Defined completion criteria for the request satisfied | "Completed within communicated processing scope" |
| `Rejected` | Evaluated conditions not satisfied | State appropriate reason and appeal path |

A single request can hold multiple sub-states per system or data class. Never collapse everything into an `is_deleted` boolean, which cannot express legal holds, aging backups, or unconfirmed partners.

## 8. Verifying Identity and Scope Before Deletion

Deletion can be irreversible. If an attacker spoofs a subject, the system can destroy someone else's data. Therefore, deletion workflows must verify **who is authorized to delete which data**.

Designs must:

- Use authenticated session identity where possible, requiring step-up verification for high-impact deletion.
- Offer an alternative verification path for users locked out of their accounts instead of rejecting them automatically.
- Enforce subject–data–tenant relationships; never trust client-asserted `subject_id` or `tenant_id`.
- For representatives, verify authority basis and delegation scope per policy.
- Prevent account enumeration and status leaks in public responses.
- Apply rate limiting, abuse monitoring, and CSRF/session-hijacking defenses per channel.
- Collect **minimum sufficient identity proof**; set short retention, restrict access, and purge verification documents once purpose ends.

### Trust Boundary Example

User A submits a request containing User B's `subject_id`. If the server reads `subject_id` from the request body and fans out deletions, that is a critical authorization flaw. The server must resolve **subject scope** from verified identity and trusted ownership; support agents require dedicated privilege policies, approvals, and audits.

For enterprise accounts, a tenant admin's authority over corporate tenant data does not automatically authorize deleting personal data linked to an employee's account across other products. Enforce boundaries based on actual roles and data ownership.

## 9. Verifiable Evaluation of Retention Exceptions

**Not deleting** a dataset required under a valid obligation can be the right choice; **retaining an entire account indefinitely** because one invoice must be kept is usually over-broad design.

A policy engine should evaluate by **dataset/purpose/record**, not solely at the account level:

| Question | Decision to Record |
| --- | --- |
| Is the data still needed to deliver a requested service? | Yes/no, which purpose |
| Is retention required under an applicable policy? | Record type, basis, duration, owner |
| Is there an active legal hold or valid dispute? | Case ID, scope, approver, review schedule |
| Can unneeded identifiers be removed while keeping business records? | Which fields to delete, what replaces them |
| Can access be restricted while retention continues? | Which roles allowed, which systems |
| When does the retained portion expire? | Trigger and action once conditions end |

Example: a customer closes their account, yet transaction records must stay under a verified obligation. The system can delete marketing phone numbers and session tokens, strip recommendation profiles, isolate transaction records into a restricted access zone, and retain only fields needed for that obligation. Explain retained items in plain language without leaking others' data.

**Legal hold is not a "keep forever" flag.** It requires an accountable owner, minimal scope, review cadence, and release flow; once released, active deletion policies must apply immediately.

## 10. Deletion Techniques: Choosing Based on Guarantees

| Technique | How It Works | Limitations to Understand |
| --- | --- | --- |
| **Soft delete / tombstone** | Marks data unservable and schedules purge | Original rows still exist; requires purge schedule and access guards |
| **Hard delete** | Removes records or objects via storage APIs | Snapshots, versions, replicas, and underlying storage have separate lifecycles |
| **TTL / lifecycle expiration** | Auto-expires per configured policy | Introduces lag; may not ensure immediate removal or cover all copies |
| **Field-level deletion** | Clears identifying attributes lacking purpose | Remaining attributes may still re-identify if joined externally |
| **Anonymization** | Removes ability to identify subjects by reasonable means | Must assess re-identification risk; small/rare cohorts stay risky |
| **Crypto-erasure** | Destroys decryption keys with matching scope | Ineffective if keys survive in backups or plaintext exists elsewhere |
| **Partition/table expiration** | Drops entire datasets by time boundary | Must ensure unexpired or held records are not prematurely wiped |

### Soft Delete Is Only an Intermediate Step

Example: set `deleted_at` and block serving queries, then dispatch purge commands downstream. Soft deletion helps cut access immediately and supports async cleanup, yet it is not proof of erasure. If a query omits the `deleted_at` filter, deleted data resurfaces. Enforce default query scopes, row-level security or isolation, cross-layer tests, and monitored purge workers.

### Anonymization Differs from Pseudonymization

Replacing email with a deterministic hash does not automatically make data anonymous. If the same hash can be recomputed from emails, or fields like birthdate, postal code, and timestamp combine to identify a person, linkability risk remains. Evaluate context, auxiliary datasets, cohort sizes, join paths, and available re-identification methods.

Until true anonymity is substantiated, continue governing records as **personal data** with retention limits.

### Crypto-Erasure Has Strict Preconditions

Destroying per-subject or per-group encryption keys can render ciphertext unreadable in immutable backups. However, you must prove:

1. Every target copy is genuinely encrypted with keys inside the destroyed scope.
2. No plaintext copies, exports, caches, or escrowed backup keys remain to restore decryption.
3. Destroyed keys are not shared with other users' records that must remain readable.
4. Destruction does not violate valid retention rules or active legal holds.
5. Storage mechanisms retain no recovery path via KMS/HSM snapshots or backups.

Renaming an alias, temporarily disabling a key, or deleting a pointer is not crypto-erasure while key material remains recoverable.

## 11. Cross-System Deletion: Consistency and Retries

A single person's data may span dozens of systems. Do not email teams for manual deletion with no reconciliation criteria. A **deletion orchestrator** should typically:

- Determine target scope from the inventory and active policy version.
- Dispatch messages carrying request ID, data category, subject scope, and approved action.
- Enforce **idempotent** retries to avoid corrupt side effects.
- Track per-target state: pending, in progress, completed, exception, failed.
- Detect lags or failures and escalate to owners.
- Reconcile outcomes via appropriate target verification checks.
- Prevent any service from mistakenly deleting records of another tenant.

### Example Orchestration Message

~~~json
{
  "request_id": "delreq-2026-000184",
  "action": "delete_subject_data",
  "policy_version": 6,
  "scope": {
    "tenant_ref": "tenant-42",
    "subject_ref": "subject-internal-ref-84",
    "dataset": "customer_profile"
  },
  "decision_reference": "decision-495",
  "issued_at": "2026-12-03T04:00:00Z"
}
~~~

This example uses internal references. `subject_ref` itself can still be personal data when linkable to a person; therefore queues and audits require appropriate permissions, encryption, and retention. Never put emails, street addresses, IDs, or profile payloads into deletion events when targets only need an internal key to delete.

### Do Not Equate "Message Received" with "Deleted"

A consumer acknowledging a queue message before committing deletion causes the orchestrator to mark completion prematurely. Each service needs a **completion contract**: action taken, affected records/partitions, dependent tables, data version, checks passed, and archived evidence.

Duplicate or out-of-order messages must never recreate data. Persist idempotency keys and processing states durably, design crash recovery, monitor dead-letter queues, and keep sensitive payloads out of DLQs.

## 12. Handling Resurrection from Streams and Copies

**Resurrection** happens when deleted data is reintroduced by ETL jobs, event replays, offline devices, or old restores.

Typical sources:

1. CDC pipelines replaying old insert/update events and recreating rows.
2. Warehouses rebuilt from raw data lakes still holding PII.
3. Search indexes rebuilt from pre-deletion snapshots.
4. Offline clients syncing cached records after account closure.
5. DR replicas promoted without replaying the deletion journal.
6. Partners returning previously fetched identity attributes after deletion requests.

### Anti-Resurrection Strategies

- Place **tombstones or suppression markers** on ingestion paths durable enough to block plausible replays.
- Track generation/version or authoritative event timestamps to reject events older than deletion decisions; never trust mutable client timestamps.
- When rebuilding indexes or warehouses, apply active deletion decisions before serving.
- During backup/DR restores, run **reconciliation** against a protected deletion journal and verify before opening access.
- Block offline client syncs for closed subjects; never recreate accounts from stale queued actions.
- Bound deletion marker retention to actual replay/snapshot windows; **never store markers forever by default**.

Tombstones containing linkable identifiers can themselves be personal data. Anti-resurrection designs should keep **minimum metadata**, establish a valid basis, restrict access, and enforce clear expiration rather than building a permanent "list of everyone ever deleted."

## 13. Backups and Disaster Recovery: Deletion Is Part of Restore

Backups are often immutable for a cycle or difficult to edit row-by-row. Promising "every byte in every backup disappeared immediately" may misrepresent platform capabilities.

A backup handling policy should define:

| Component | Required Rule |
| --- | --- |
| **Backup lifecycle** | Lifespan, access controls, expiration mechanism, and purge verification |
| **Backup access** | Restricted to authorized DR personnel/systems; prohibit routine lookup usage |
| **Restore gating** | Isolate restored environments until active deletion decisions are reapplied |
| **Deletion journal** | Minimum metadata needed to reapply deletions without leaking deleted content |
| **DR drills** | Practice restores and verify deleted data never returns to service |
| **Vendor behavior** | Understand exact snapshot, object version, and backup deletion semantics of target platforms |
| **Exceptions** | Ensure data kept under valid obligations is preserved accurately |

### Safe Recovery Example

~~~mermaid
flowchart TD
    A["Data incident / recovery needed"] --> B["Restore snapshot into isolated environment"]
    B --> C["Load trusted policy and deletion journal"]
    C --> D["Reapply deletion/retention decisions per scope"]
    D --> E["Rebuild dependent search, cache, warehouse"]
    E --> F{"Verified zero resurrection and tenant isolation?"}
    F -->|"No"| G["Halt cutover, remediate discrepancies"]
    F -->|"Yes"| H["Promote service under controls + audit"]
~~~

Availability recovery and privacy compliance must be tested together. If an old snapshot holds records slated for deletion, workflows must prevent them from returning to production before reconciliation. Mandatory retained records must also stay intact; blindly "re-deleting everything" can violate business and legal obligations.

### Do Not Treat Backup Encryption as Proof of Erasure

Encryption protects confidentiality if backups are stolen. While keys remain accessible and data recoverable, backups are not technically erased. Crypto-erasure applies only when key architecture and copies satisfy all preconditions and align with destruction policies.

## 14. Logs, Audits, and Evidence Must Not Create New Privacy Risks

Deletion workflows must prove **which request was processed, who approved, which systems completed, and what exceptions remain**. Yet copying personal profiles into tickets, logs, or confirmation emails accidentally creates new hard-to-delete stores.

Preferred evidence:

- Request ID, policy version, data category, receipt timestamp, and decision.
- Approver role, exception basis, target list, status, and verification timestamp.
- Verification checks or checksums/manifests containing zero plaintext deleted data.
- Aggregate metrics: counts of targets completed, lagging, failed, or held.
- Minimal subject linkage reference needed for auditing, strictly protected and separately retention-bounded.

**Never** write full documents, emails, addresses, tokens, or secrets into logs merely to prove an API deleted them. If raw data is required as evidence in exceptional cases, establish a valid basis, isolate permissions, and enforce a strict expiration.

Audit logs themselves require privacy and retention governance. Log immutability may be vital for anti-fraud yet does not automatically justify keeping every identifier indefinitely.

## 15. Deletion API and Orchestration: Design Example

The intake API should respond promptly with accurate status. Cross-system execution belongs in durable, policy-driven background workflows.

### Illustrative Interface

~~~http
POST /v1/privacy/deletion-requests
Authorization: Bearer <session-token>
Idempotency-Key: delreq-client-opaque-key
Content-Type: application/json

{
  "scope": "my_account_data",
  "reason": "account_closure"
}
~~~

Appropriate response after **successfully persisting the request**, prior to execution:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "delreq-2026-000184",
  "status": "received",
  "message": "Request received; verifying and processing."
}
~~~

Status `202` indicates acceptance for processing; **it does not mean data has been deleted**. Final status requires a polling API or authorized notifications. Workflows should also accommodate users unable to sign in via separate verification, rather than forcing access to locked accounts.

### Server-Side Processing Pseudocode

~~~typescript
type DeletionInput = {
  scope: "my_account_data";
  reason?: "account_closure" | "privacy_request";
  idempotencyKey: string;
};

async function requestDeletion(
  actor: AuthenticatedUser,
  input: DeletionInput
): Promise<{ requestId: string; status: "received" }> {
  // Subject and tenant must come from verified identity,
  // never from an arbitrary subject_id in the client request.
  const subject = await resolveSubjectOwnedBy(actor);
  if (!subject) throw new SafeAuthorizationError();

  validateRequestShape(input);
  // Create case and outbox event atomically, preventing duplicate submissions.
  const deletionCase = await transaction(async (tx) => {
    return tx.upsertDeletionCaseAndOutbox({
      actorId: actor.id,
      subjectRef: subject.internalRef,
      tenantRef: subject.tenantRef,
      scope: input.scope,
      reason: input.reason ?? "privacy_request",
      idempotencyKey: input.idempotencyKey
    });
  });

  return { requestId: deletionCase.id, status: "received" };
}

async function processDeletionCase(caseId: string) {
  const deletionCase = await loadDeletionCase(caseId);
  const decision = await evaluatePolicyAndRetention(deletionCase);
  // Policy error => cannot delete yet; hold with SLA/escalation controls,
  // never skip exceptions or falsely declare completion.
  if (decision.kind === "unavailable") {
    await markCasePendingReview(caseId);
    return;
  }
  const tasks = await createIdempotentTargetTasks(caseId, decision);
  await dispatchTasksReliably(tasks);
  await updateCaseFromVerifiedTargetResults(caseId);
}
~~~

This is **architectural pseudocode**, not production-ready code. Real implementations must handle representative verification, per-dataset policies, races between permission changes and deletion, delivery guarantees, outboxes, retries, worker privilege bounds, rate limits, auditing, and termination criteria.

### Crucial Conditions for Worker Design

1. Workers hold deletion permissions **strictly for their managed domain dataset**; never grant platform-wide admin credentials to one job.
2. Policy decisions bind to request ID and version; workers never expand scope on their own.
3. Each target executes idempotently and verifies tenant/subject at execution boundaries.
4. On service errors, cases stay pending/retrying under monitoring—never marked completed.
5. If a new legal hold arises mid-deletion, enforce version locking and policy re-evaluation to prevent unlawful erasure.
6. Never report overall `"success"` while critical replicas or partners remain unconfirmed.
7. Never allow unauthenticated partner webhooks to forge completion status.

## 16. Securing the Deletion Pipeline Itself

A flawed deletion API can be weaponized for sabotage or irreversible data destruction. Privacy never justifies bypassing authentication and integrity controls.

### Abbreviated Threat Model

| Adversary / Failure | Goal or Error | Control |
| --- | --- | --- |
| Session hijacker | Delete victim profile or probe account existence | AuthN, step-up auth, CSRF protection, alerts, rate limits |
| Cross-tenant user | Submit another user's subject ID | Derive subject from trusted identity; tenant authorization |
| High-privilege insider | Bulk deletion or audit tampering | JIT privilege, approvals, SoD, controlled immutable audits |
| Buggy consumer | Delete wrong user's records | Scope validation, idempotency, transactions, canary tests |
| Untrusted partner | Forge ACKs or stall | Webhook authentication, signatures/trust, reconciliation, escalation |
| Old backup | Resurrect deleted data | Restore gating, deletion journal replay, DR testing |
| Replay job | Re-ingest old records | Lifecycle-bounded tombstones/suppression markers and version checks |
| Policy engine outage | Erase held records or stall forever | Pause unapproved mutations, hold pending, track SLA |

### Two Types of Safety to Balance

- **Preventing wrongful deletion:** never execute deletion without verifying subject, scope, and policy conditions; never trust clients or over-privileged workers.
- **Preventing missed deletion:** never drop requests, report false completion, or leave pending forever; enforce deadlines, alerts, accountable owners, and exception workflows.

"Fail secure" here means **refusing unauthorized operations** while preserving legitimate requests and communicating delays honestly—not indefinitely ignoring user rights simply because a policy service is down.

## 17. Coordinating with Processors and Exported Data

Core applications often integrate with email marketing, CRMs, payments, support, analytics, and other processors. Clicking "Delete Account" does not automatically delete data already transferred to them.

Designs must include:

1. An inventory mapping which partners receive which data and their contractual processing roles.
2. Contracts/procedures defining deletion, retention, response SLAs, and applicable exceptions.
3. Authenticated request dispatch using appropriate identifiers without over-exposing data.
4. Status and response evidence tracking; distinguish request ACK from processing completion.
5. Escalations when partners fail to respond, change APIs, or cannot delete specific copies.
6. Offboarding plans to clean up residual data when discontinuing integrations instead of leaving data stranded in unmanaged vendor accounts.

For downloads stored on user devices or data shared with independent third parties, organizations may lack control over every copy. Assess actual obligations and technical reach under policy; **never promise deletion where enforcement is impossible**.

## 18. Designing the Requester Experience

Privacy by design goes beyond batch jobs. Users must understand what they are requesting, service consequences, and how to track progress.

### Essential UI Elements

- Easily discoverable deletion buttons/flows; avoid dark patterns forcing users through pointless loops.
- Scope explanation: account, profile data, activity logs, related copies, and portions potentially retained.
- Clear warnings on irreversible consequences, especially lost data and features post-deletion.
- Proportionate identity verification, including paths for users locked out of accounts.
- Receipt confirmation with tracking ID, status lookup channel, and realistic policy-aligned timelines.
- Plain-language status and outcomes, explaining specific exceptions appropriately.
- Contact, appeal, or supplemental-info channels as required.

**Avoid messaging like:** "We deleted all your data from our systems and all copies" while targets remain pending or backups await expiration. While in progress, state: "Your request has been recorded; some systems are still executing per policy."

### Should Users Confirm Once or Multiple Times?

For irreversible actions, provide contextual confirmation. Yet forcing users to read identical warnings repeatedly adds no security. Match friction to risk and avoid artificial barriers against legitimate rights requests.

## 19. Verifying the System: Observe Outcomes Instead of Trusting HTTP 200

A job returning success proves only that code ran. Testing deletion rights and retention requires verifying copies, exception rules, and anti-resurrection safeguards.

### Essential Test Scenarios

1. **Valid request:** verified subject; erasable data disappears from serving paths and storage sources.
2. **Spoofed request:** A submits B's subject ID; no deletion occurs and B's existence is not leaked.
3. **Retention exception:** an invoice stays under valid hold while unneeded marketing info is deleted.
4. **Multiple data versions:** record versions, search indexes, caches, object versions, and warehouses stop serving deleted data.
5. **Retries and duplicates:** repeated identical requests never cause cross-deletion or conflicting cases.
6. **Mid-flight failures:** one service disconnects; case remains pending with retries and escalation.
7. **Backup restore:** restore an old snapshot into an isolated environment and prove the deletion journal blocks resurrection.
8. **Event replay:** replay old records; tombstones/version checks prevent recreating deleted data.
9. **Expired legal hold:** records released from hold are re-evaluated and deleted per active policy, never kept indefinitely.
10. **Scheduled expiration:** data past retention auto-purges even without user requests.
11. **Partners:** genuine responses verified; spoofed ACKs cannot mark completion.
12. **Audit privacy:** logs never re-store emails, secrets, or deleted profiles.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| Deletion completion latency | Elapsed time from valid request receipt to meeting completion criteria |
| Retention expiry lag | Delay between deletion eligibility and actual completion |
| Pending/failed targets | Count of unprocessed, overdue, or errored targets |
| Verified coverage | Percentage of data stores with tested deletion paths and drills |
| Resurrection incidents | Count of deleted records reappearing after replay/restore |
| Valid exceptions under review | Active held exceptions reviewed on schedule |
| Data minimization drift | Newly collected data or copies lacking attached retention policies |

Measure latency across **percentiles** and break down by system, data category, and retention basis instead of relying on a single average. One lagging job in a rarely touched store still creates real exposure. Mandatory deadlines must reflect actual policy rather than test metrics.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Deleting only primary database | PII persists in search, analytics, backups | Data lineage and per-target orchestration |
| Treating soft delete as erased | Data remains in storage | Actual purges, access controls, and retention |
| Single global `deleted` flag | Cannot model obligation-driven retention | Per-dataset, purpose, and exception decisions |
| Omitting policy version | Cannot explain why records stayed or vanished | Versioned, owned policies with evidence |
| Keeping data indefinitely "just in case" | Violates minimization; increases breach impact | Purpose-bound retention and periodic reviews |
| Ignoring replays and DR | Data resurrects after restore | Deletion journals, restore gating, and testing |
| Deleting data under valid legal hold | Loss of mandatory evidence/records | Evaluate hold scopes in policy decisions |
| Copying profiles into audits/tickets | Spawns unmanaged PII stores | Minimal evidence, protection, and TTLs |
| Trusting client `subject_id` | Deletes other users' data | Server-side authz per subject/tenant |
| ACKing immediately on message receipt | False completion reporting | Completion contracts and target verification |
| Calling hashed emails anonymous | Re-identifiable and still linkable | Assess real anonymization conditions |
| Keeping tombstones forever | Turns deletion logs into permanent ID stores | Bound retention to replay windows, scope, and purpose |
| Failing to disclose non-deletable data | Misleads users; fails audits | Disclose scope, exceptions, and processing status |

## 21. Integrated Application Scenarios

### Scenario A — SaaS Account Closure with Retained Invoices

**Context:** User requests account deletion. Profile, marketing preferences, invoices, and security logs coexist.

**Design:** run per-group policy decisions. Delete profile and marketing info lacking purpose; revoke sessions/tokens; restrict invoices under valid retention basis; de-identify logs where viable; attach review schedules to retained portions. Communicate completed and retained parts clearly.

**Pitfall:** deleting all invoices solely because "Delete Account" was clicked, or using one invoice as an excuse to keep the full profile forever.

### Scenario B — Rebuilding the Data Warehouse from Raw Sources

**Context:** Customer rows were deleted in OLTP, yet a warehouse job replays raw event files holding old IDs.

**Design:** maintain data lineage, feed deletion decisions into rebuild pipelines, filter/reprocess datasets within deletion scope, and ensure tombstones and version checks block stale replays. Post-rebuild, verify using controlled synthetic test subjects.

**Pitfall:** deleting only current warehouse tables while ignoring raw sources and rebuild scripts.

### Scenario C — Ransomware Recovery

**Context:** DR restores from last week's backup. Several deletion requests completed during that week.

**Design:** restore into an isolated zone, replay the protected deletion journal, rebuild indexes/caches, and verify zero previously completed deletions resurface before reopening production.

**Pitfall:** prioritizing RTO by exposing the snapshot directly, inadvertently republishing erased profiles.

### Scenario D — Model Training Datasets

**Context:** User behavior was copied into training and evaluation datasets. A user requests deletion after data entered the pipeline.

**Design:** inventory data sources and dataset versions, enforce exclusion policies for future training runs, delete or process copies within controllable scope, and evaluate remaining impacts against technical capabilities and obligations. If a trained model cannot verifiably erase an individual's influence, never claim "deleted from the model" without an appropriate assessment method.

**Pitfall:** equating deleting a row from a training table with erasing all influence inside trained model weights.

## 22. Pre-Deployment Architecture Review Checklist

- [ ] Purpose, basis, owner, and scope are documented for every personal data group.
- [ ] Inventory and data lineage cover dependent stores, partners, backups, and DR environments.
- [ ] Every data group defines retention triggers, policy versions, expiry actions, and approvers.
- [ ] Deletion request channels are accessible, verify identity proportionately, and prevent cross-tenant deletion.
- [ ] Decisions evaluate per dataset/purpose; exceptions have valid bases, minimal scope, and review schedules.
- [ ] Soft delete is never treated as purge proof; physical deletion or appropriate mechanisms run on schedule.
- [ ] Anonymization/pseudonymization and crypto-erasure are evaluated against real re-identification and recovery risk.
- [ ] Durable orchestration, retries, idempotency, per-target states, and completion contracts exist.
- [ ] Search, caches, CDNs, logs, warehouses, event streams, and subprocessors are fully covered.
- [ ] Replays, offline syncs, and restores cannot resurrect deleted data.
- [ ] Backup lifecycles and recovery workflows meet policy; never claim erasure while decryption paths remain.
- [ ] Deletion workers hold minimal privileges; authorization never relies on client inputs.
- [ ] User communications distinguish received, in-progress, completed, and exception states.
- [ ] Audits substantiate execution without retaining redundant PII copies.
- [ ] Tests cover on-demand deletion, scheduled deletion, legal holds, failures, cross-tenant attempts, and restores.
- [ ] Accountable owners, completion criteria, deadlines, and backlog monitoring are established.

## 23. Design Exercise

**Context:** An e-commerce platform operates these stores:

- OLTP holding accounts, addresses, carts, and invoices.
- Search indexing names, emails, and recently viewed products.
- Event bus storing order and behavioral events.
- Warehouse updated nightly with analytics datasets.
- Daily backups kept on an assumed 45-day internal cycle.
- Email marketing vendor and customer support vendor.

A customer requests data deletion while an order dispute is open. Operations wants to close the ticket as soon as the OLTP account deletion succeeds.

### Questions

1. Which data must be classified separately? Which parts are affected by the dispute?
2. Which systems can still hold copies after OLTP deletion?
3. How do you prevent the warehouse or backups from recreating data?
4. When may status `completed` be returned, and what should the notice say?
5. What controls prevent a forged request from deleting another account?

### Solution Hints

**Step 1 — Build a decision matrix.** Separate profile, delivery addresses, marketing, carts, invoices, disputed transactions, logs, and analytics events. Identify purpose, basis, triggers, exceptions, limits, and owners for each. Retain only genuinely required dispute/record items under valid decisions with restricted access.

**Step 2 — Open a deletion case.** Verify requester, derive subject/tenant from trusted identity, evaluate per policy version, and dispatch idempotent tasks across OLTP, search, events/warehouse, vendors, and backup mechanisms.

**Step 3 — Purge or restrict.** Revoke tokens and normal access paths; delete or process expired-purpose data; isolate dispute-related records into a restricted access zone with a review schedule. Never delete valid invoices via a blind `account_deleted` flag.

**Step 4 — Prevent resurrection.** Apply deletion decisions during warehouse rebuilds and event replays. For backups, enforce lifecycle limits and restore gating; test restoring pre-request snapshots and running reconciliation in an isolated environment.

**Step 5 — Verify and communicate.** Confirm outcomes per target, distinguishing retained items from pending ones. If vendors have not confirmed, never claim full completion. Once retained items lose their basis, re-trigger policy evaluation to delete on time.

### Pass Criteria

Solutions must satisfy **both sides**: never prematurely erase mandatory records, and never over-retain erasable data. Provide per-target evidence, anti-resurrection safeguards, and honest communication to requesters. Assumed legal durations must be verified rather than treating example numbers as rules.

## 24. Conclusion

**Right to delete** and **retention** are architectural capabilities woven across the entire data lifecycle. Erasure rights require verification, basis evaluation, fan-out execution, reconciliation, and accurate communication; retention requires policies defining clear purposes, durations, exceptions, and automatic expiration. Both must span replicas, derived systems, partners, and disaster recovery.

Secure design does not stop at asking "is there a `DELETE` query?" It asks: **Why does this data exist, until when, where does it live, who authorizes keeping or deleting it, how does the system prove completion, and what prevents it from coming back?** Only when those answers are realized through least privilege, secure defaults, defense in depth, and trustworthy tests does privacy become a true property of the product.
