# Test Data Subject Flow: Testing the Data Subject Request Lifecycle from Intake to Verified Completion

> **Chapter:** Testing  
> **Topic:** Test data subject flow  
> **Module:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope. Learners apply masking, collection limitation, retention, data deletion, and protection for logs, copies, and test data throughout the entire lifecycle.

## Learning Objectives

After completing this lesson, learners can:

1. Explain **data subject flow** and the testing scope for individual data requests—from intake, verification, and assessment to execution, notification, and evidence.
2. Separate **rights under applicable regulations/contracts/policies** from technical implementation; never assume every subject shares identical rights or every request must be granted and finished within one hardcoded timeframe.
3. Author test matrices spanning **request type × actor × subject × tenant × source/derived copies × processor × retention/hold × outcome** with verifiable expected results.
4. Test **risk-proportional identity verification**, delegated authority, account recovery, multiple identifiers, and minimizing personal proof collected while handling requests.
5. Design test flows for **access/data copies, rectification, erasure/deletion, processing restriction, objection, consent withdrawal, portability**, and ineligible scenarios.
6. Trace personal data across **databases, object storage, logs, caches, search/OCR, analytics, AI/RAG, event streams, backups, test environments, and third parties** rather than checking only the source table.
7. Distinguish **REQUEST_ACCEPTED, REQUEST_APPROVED, WORK_APPLIED, TARGET_VERIFIED, and RESPONSE_DELIVERED**; detect false completion caused by ACKs or single-step execution.
8. Test **retention exceptions, preservation holds, identity conflicts, shared multi-subject records, stale replays, retries/idempotency, concurrency, failure recovery, and restore reconciliation**.
9. Practice **SQL metadata ledgers, JSON event contracts, Java/Spring Boot workflow skeletons, policy-as-code YAML, and JUnit tests** using completely synthetic data.
10. Evaluate **response security**, cross-subject disclosure risks, audit log minimization, and stop criteria when scope remains unclear.
11. Build a **regression suite and synthetic end-to-end case study** for a multi-tenant delivery platform.
12. Produce release checklists, measure coverage, and mark **PARTIAL/UNKNOWN** wherever per-target outcomes remain unproven.

## 1. What Is Test Data Subject Flow?

**Test data subject flow** validates the entire processing pipeline for requests submitted by individuals whose data an organization handles—such as requests to view data, correct errors, delete eligible records, or object to specific processing purposes. The focus is not an endpoint returning an HTTP status code, but ensuring **the right person, right authority, right data, right decision, right execution, right recipient, and right evidence**.

A request typically traverses:

~~~text
Intake / request registration
  -> identity and representation verification
  -> determine applicable right and scope
  -> inventory & resolve subject identifiers
  -> evaluate retention, hold, conflicts and exemptions
  -> execute on each authorized data target
  -> verify effective changes and downstream copies
  -> send minimal secure response
  -> keep scoped decision/evidence and review leftovers
~~~

For instance, a customer requests deletion of contact data from completed orders. If one service nulls out `phone` in the **customers** table while leaving it in **shipment_events, proof PDFs, support tickets, search indexes, BI exports, and vendor caches**, the system cannot claim everything related was disposed. Outcome status may read **PARTIAL** or reflect an approved exception.

### 1.1. A Flow Differs from a Single API Operation

| Component | Verifiable Individually | Does Not Prove |
| --- | --- | --- |
| `POST /subject-requests` | Request parsed, validated, accepted | Identity authentic or scope complete |
| Identity verifier | Actor supplied sufficient proof for case | Legal right automatically approved |
| Policy engine | Produced reasoned decision | Downstream targets executed |
| Deletion worker | One store reported cleanup | Caches/backups/vendors handled |
| Email notification | Status notice dispatched | Right recipient, secure link, no extra leakage |
| Audit ticket | Logged certain steps | Entire request verified end-to-end |
| Green dashboard | Metrics report no errors | Uninventoried targets do not exist |

### 1.2. Data Subject Flows Are More Than Erasure

Learners must also validate **access, rectification, processing restriction, objection, portability, and consent withdrawal** where applicable. Mistakenly deleting a record slated for rectification harms integrity, whereas exporting data to the wrong recipient creates a far worse incident than halting an unverified request.

### 1.3. Never Equate "Valid Request" with "Delete Everything"

A valid request can result in **full execution, partial execution, reasoned denial, clarification pause, or interim restriction during review**. Outcomes depend on laws, contracts, and context. Never invent blanket mandates wiping every log, financial transaction, evidence document, or backup immediately.

## 2. Rights Scope and Legal Assumptions When Writing Tests

Concepts such as **access, rectification, erasure, restriction, objection, portability, and consent withdrawal** appear across many privacy frameworks, yet **eligibility conditions, exceptions, deadlines, and formats vary** by jurisdiction, controller/processor role, contracts, data category, and context.

### 2.1. Classifying Rule Sources

| Rule Source | Example Factors | How Tests Use It |
| --- | --- | --- |
| Applicable law/regulation | Eligibility, response timelines, exceptions, notice rules | Reference legal/privacy-approved `legalRuleRef` |
| Contract / DPA | Assistance obligations, roles, subprocessors | Reference `contractRef`/`processorRef` |
| Internal policy | Retention, classification, verification tiers | `PolicyVersion` and owner |
| Business workflow | Fulfillment, disputes, billing, support | `PurposeRef`, `caseRef`, expected states |
| Security controls | Tenant isolation, authentication, auditing | Technical acceptance gates |
| Lifecycle decisions | Holds, corrections, retention exceptions | Authoritative current decision ledger |

**Never** assume a "Delete my data" UI button mandates instant global wiping, nor assume a nightly retention cleanup job satisfies every subject-rights workflow.

### 2.2. Testing Against Configured and Approved Rules

Example metadata:

~~~yaml
rule_context:
  jurisdiction_ref: LEGAL_REVIEW_REQUIRED
  applicable_rights_ref: SUBJECT_RIGHTS_POLICY_V4
  response_time_policy_ref: TIME_POLICY_V4
  verification_policy_ref: IDENTITY_ASSURANCE_V3
  retention_exception_ref: DATA_RETENTION_DECISIONS
  responsible_owner_ref: PRIVACY_OPERATIONS
~~~

This represents **hypothetical test metadata**, making zero claims about statutory obligations in any jurisdiction. Tests confirm the system resolves exact rule versions and outputs policy-consistent decisions pre-approved by business and legal owners.

### 2.3. Within What Scope Are Rights Granted?

Subjects entitled to view their own records do not gain access to **internal employee notes, other people's personal details, confidential documents, or operational secrets**. Requesting contact correction grants no authority to modify payment settlement amounts. Never let **`subjectRef`** bypass authorization.

### 2.4. Deadlines Are Never Hardcoded Day Counts

Where policies set response deadlines, calculate from the **authoritative start trigger** accounting for extensions, clarification pauses, identity-proof delays, or local calendar rules. Avoid asserting universal 30/60/90-day constants; parameterize via **`deadlinePolicyRef`** and injected clocks.

## 3. Standard Lifecycle: Intake, Verify, Decide, Execute, Verify, Respond

~~~mermaid
flowchart TD
    A[Receive request] --> B[Validate format and minimum metadata]
    B --> C[Verify identity and authority]
    C --> D[Resolve rights, scope, jurisdiction and policy]
    D --> E[Discover data assets and copies]
    E --> F[Evaluate conflicts, retention and holds]
    F --> G{Decision}
    G -->|Approved| H[Execute per target]
    G -->|Needs more information| I[Safe clarification channel]
    G -->|Not approved| J[Reasoned response according to policy]
    H --> K[Verify effective target outcomes]
    K --> L{All required targets resolved?}
    L -->|Yes| M[Deliver scoped secure response]
    L -->|No| N[Track partial/unknown and escalate]
    N --> K
    M --> O[Retain minimal audit and review]
    I --> C
~~~

### 3.1. Six Test Checkpoints

1. **Intake:** Never collect ID cards, selfies, or phone numbers upfront unless justified; enforce `requestRef` and idempotency.
2. **Verification:** Confirm requester authority over target data/subject using risk-proportional assurance.
3. **Decision:** Resolve right/purpose, record scope, and valid exceptions/holds.
4. **Execution:** Dispatch scoped `operation/record/field/version` instructions per target.
5. **Verification:** Gather target-side effectiveness proof rather than trusting ACKs.
6. **Response & Evidence:** Notify the verified recipient via secure channels while keeping audit logs minimal.

### 3.2. One Request Branches Across Targets

Within one deletion request, **contact tables** may purge, **accounting records** stay preserved under rule exceptions, **analytics stores** need checking, and **vendor backups** report limited evidence. A single boolean `deleted=true` invites misleading replies.

### 3.3. Separate Workflow Progress from Data State

**REQUEST_APPROVED** is not **DATA_DELETED**. **DELETE_APPLIED** is not **DELETE_VERIFIED**. **NOTIFICATION_SENT** is not **NOTIFICATION_RECEIVED**. Store workflow states independently from per-target disposition/verification states.

## 4. Roles and Trust Boundaries

| Role | Responsibility | Testing Risks |
| --- | --- | --- |
| Data subject | Subject directly tied to the personal data | Account takeover, stale identity |
| Representative/guardian/agent | Acts on subject's behalf when authorized | Expired delegation, overbroad scope |
| Privacy/case officer | Assesses requests and rules under policy | Overprivileged reads, out-of-bounds approvals |
| Identity service | Establishes proportional identity assurance | Excess doc collection, verification bypass |
| Data owner | Governs assets, retention, corrections | Blind spots over downstream copies |
| Subject resolution service | Maps identifiers across assets | Collisions on names/phones, cross-tenant errors |
| Execution worker | Applies edits, deletes, restrictions, exports | Idempotency, scoping, retries |
| Processor/third party | Executes assigned steps and reports back | Lingering vendor and subprocessor copies |
| Evidence verifier | Confirms target state | Overclaiming beyond observation bounds |
| Response gateway | Delivers notices and data exports | Wrong recipient, bearer links, leakage |
| Security/audit | Monitors permissions and actions | Alerts/logs capturing raw PII |
| SRE/recovery | Restores infrastructure after outages | Restores resurrecting deleted records |

### 4.1. Actor Authority Is Versioned Data

Prior authorizations expire when tenants change, delegations lapse, or accounts lock. Tests must validate **current effective permissions** rather than reusing month-old approvals unchecked.

### 4.2. Intake Reviewer vs. Decision Approver

High-risk or sensitive actions may demand separation of duties under policy. Test **role permissions, escalation sign-offs, and break-glass audits**—never assume every support agent may wipe tenant data arbitrarily.

### 4.3. External Processors Are Not Data Owners

A SaaS vendor receiving user requests may need to escalate to the controlling organization rather than unilaterally deciding outcomes. Test **routing and contractual obligations** instead of inferring legal authority from vendor tooling.

## 5. Inventory and Lineage: Which Assets Does a Request Touch?

Subject data stretches far beyond a single **users** table:

| Target | Likely Data | Test Focus |
| --- | --- | --- |
| Identity/auth DB | `AccountRef`, email, MFA devices | Scope, security metadata, revocation |
| Order/service DB | Contact, addresses, orders, notes | Per-field updates/deletions |
| Document/object store | Delivery proofs, PDFs, images, attachments | Text layers, versions, ACLs |
| OCR/search index | Extracted prose, thumbnails, tokens | Derived-copy consistency |
| Cache/Redis | Cached profiles, statuses, session maps | Scoped key/tenant invalidation |
| Event broker/outbox/DLQ | Old raw payloads, before/after images, retries | Replay/resurrection defense |
| BI/analytics | Export rows, joined IDs, aggregates | Linkability/retention |
| CRM/support tickets | Threads, attachments, agent notes | Mixed third-party interests |
| Logs/APM/SIEM | Request bodies, tokens, trace baggage | Purpose/hold/access bounds |
| AI/RAG/vector stores | Prompts, chunks, embeddings | Source/derived deletion scope |
| Email/SMS/notifications | Contact copies, delivery history | Recipient, purpose, retention |
| Test/staging | Production-derived snapshots, screenshots | Zero unauthorized copies |
| Backup/DR | Snapshots and replicas | Current-policy restore gates |
| Cloud/SaaS partners | Operational and subprocessor stores | Per-recipient contracts/evidence |

### 5.1. Follow the Data Graph, Not Table Names Alone

An `orderRef` can travel into file paths, Kafka keys, CRM notes, and invoice exports. Trace **lineage, asset mappings, and active scope** rather than executing `DELETE FROM customer WHERE email=...` and declaring done.

### 5.2. Track Historical Mutation Points

Modified fields persist in **event logs, CDC streams, object versions, and search caches**. Tests distinguish **legitimately retained audit history** from **serving projections** requiring prompt updates under approved semantics.

### 5.3. Report Incomplete Inventories Honestly

When vendor backup deletion support is unknown, never declare universal deletion. Log **`target UNKNOWN`, owner, reason, next review milestone, and evidence bounds**.

## 6. Intake: Accepting Requests Without Over-Collection

Subject portals frequently demand ID uploads, contact details, and long essays upfront before checking whether they are needed. **Data minimization governs rights execution too.**

### 6.1. Suggested Minimal Metadata

~~~json
{
  "requestRef": "DSR-SYN-041",
  "requestType": "ACCESS",
  "requesterSessionRef": "SYN-SESSION-01",
  "submittedChannel": "AUTHENTICATED_PORTAL",
  "requestedScopeRef": "SELF_ACCOUNT_DATA",
  "policyVersion": "SUBJECT-FLOW-V4",
  "receivedAt": "2026-11-30T09:00:00Z"
}
~~~

All references are synthetic. DSR (data subject request) is an illustrative notation carrying zero built-in statutory assumptions. Since `sessionRef` and `requestRef` stay linkable, apply ACLs and retention.

### 6.2. Intake Checks

- Valid requests omitting optional fields proceed unless strictly mandatory.
- Never insert **full identity documents** into audit logs.
- Keep subject emails/phones out of URL query strings and metric labels.
- Deduplicate retries carrying identical idempotency keys instead of spawning multiple tickets.
- Never confirm/disclose another account's existence on unknown identifier inputs.
- Enforce payload size, content type, and attachment limits per policy.
- Never push raw request bodies directly to external monitoring or AI tools.
- Ignore/reject caller-supplied `tenantRef` or `subjectRef` claims lacking ownership.
- Support accessible alternative intake channels where policy requires, maintaining equivalent assurance.
- Unauthenticated responses never hint whether an email/phone owns an account.

### 6.3. Avoid One-Size-Fits-All Verification Forms

Updating a delivery address inside an authenticated session rarely warrants uploading ID documents like exporting sensitive history to a brand-new address does. Apply **risk-proportional verification** instead of blanket collection.

## 7. Verifying Identity and Delegated Authority

Verification blocks unauthorized data theft or malicious erasure. Yet forcing **government ID scans, selfies, bank digits, and address histories** onto routine low-risk sessions constitutes **excess collection**.

### 7.1. Context Matrix

| Scenario | Test Focus | Assumption to Reject |
| --- | --- | --- |
| Authenticated self-service | Request bound to verified session/subject | Basic login automatically suffices for bulk exports |
| Recent password reset | Policy step-up or risk hold | Account takeover is impossible |
| Anonymous email intake | Verify via trusted channel prior to disclosure | `Reply-To` header proves ownership |
| Business/individual agent | Authority document/ref and scope bounds | Single letter grants permanent future access |
| Parent/guardian | Eligibility verified per applicable rule | Shared surname proves guardianship |
| Compromised account | Freeze high-risk exports/deletions | Deletion requests are necessarily authentic |
| Multi-account linkage | Resolve subjects using trusted evidence | Shared phone guarantees single individual |
| Identical names | Disambiguate without leaking peers | Full name is a unique primary key |
| Lost access to old email | Approved recovery workflow | Send export to stale unverified address |
| Tenant transfer | Re-evaluate ownership | Actor spans all tenants |
| Third-party forwarded DSR | Validate processor routing/handoff | Vendor decides controller rights independently |

### 7.2. Anti-Enumeration Tests

When an unauthenticated caller asks "does email X have records?", APIs must avoid confirming account existence. Return **generic acknowledgments/secure verification steps** per policy without logging raw inputs for triage.

### 7.3. Subject Identity Spans Beyond Email

Individuals change emails and phone numbers; phone numbers recycle to new owners. Link records solely via **trusted account mappings and authoritative evidence**—never bulk-merge by shared names/phones lacking provenance.

### 7.4. Authority Proofs Carry Lifecycles

Delegations valid for **one single request** do not authorize future exports. Test **scope, expiration, revocation, approval versions, auditing**, and post-purpose disposal of verification attachments.

## 8. Threat Model for Data Subject Flows

| Risk | Fictional Example | Control / Test Required |
| --- | --- | --- |
| Unauthorized access export | User A pulls B's export | Identity + row/tenant enforcement |
| Over-verification | Every requester forced to upload ID scan | Progressive/minimal verification |
| Enumeration | API hints whether email holds an account | Generic non-disclosing responses |
| Flawed identity graph | Merges two people sharing one phone | Disambiguation and provenance |
| Over-inclusive discovery | Exports internal agent notes and third parties | Field filtering and redaction |
| Wrong-person erasure | Deletes B due to name collision | Verified stable subject binding |
| Hidden partial deletion | Worker deletes `users` row only | Per-target ledger and evidence |
| Retention/hold bypass | Deletes financial records under legal duty | Scoped preservation and restriction |
| Overbroad infinite holds | Freezes entire account under generic hold | Scoped holds and review triggers |
| Stale replay | Kafka V1 re-emits deleted contact | Current policy/version reconciliation |
| Vendor ACK mistaken as complete | SaaS returns HTTP 202 | Per-target verification tiers |
| Backup resurrection | Old snapshot restores deleted contact | Current deletion/correction re-application |
| Response leakage | CSV export leaks Tenant B rows | Recipient verification + byte inspection |
| Audit log leakage | Ticket prints raw ID/card values | Metadata-only audit logging |
| Excess test copies | QA restores production snapshot | Synthetic fixtures and source guards |
| Concurrency races | Simultaneous DELETE and UPDATE | Locking, versioning, idempotency |
| Unmet SLA clocks | Open ticket prematurely marked CLOSED | Policy clock tracking and exception states |
| Withdrawal gaps | Pending AI training continues using data | Purpose suspension gates |
| Opaque external copies | Unassessed vendor subprocessors | Honest `UNKNOWN` + contract reviews |

### 8.1. Data Subject Flows Are High-Risk Security Workflows

Both **exporting** and **erasing** personal records carry severe consequences. Access bugs leak PII; deletion bugs wipe others' records or required evidence. Verify **confidentiality, integrity, availability, and purpose restrictions** together.

### 8.2. Rights Differ Across Domains

Customers viewing shipping status cannot arbitrarily alter accounting ledgers, internal notes, fraud flags, or recipient identities. Test **field-level access and exclusions/redactions** per governing rule.

## 9. Synthetic Datasets and Copy Graphs for Testing

Never test using live people, production backups, real delivery proofs, or callable phone numbers. Build **wholly fictional identities, tenants, assets, and copies** inside network-isolated environments.

### 9.1. Simulated Fixture Set

~~~yaml
fixtureSetRef: SYN-DATA-SUBJECT-FLOW-V3
sourceDataUsed: false
moduleRef: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

subjects:
  - subjectRef: SYN-PERSON-A
    tenantRef: SYN-TENANT-A
    accountRef: SYN-ACCOUNT-A
    currentContactMarker: SYN-CONTACT-A
  - subjectRef: SYN-PERSON-B
    tenantRef: SYN-TENANT-B
    accountRef: SYN-ACCOUNT-B
    currentContactMarker: SYN-CONTACT-B

orders:
  - tenantRef: SYN-TENANT-A
    orderRef: SYN-ORDER-041
    subjectRef: SYN-PERSON-A
    status: DELIVERED
  - tenantRef: SYN-TENANT-B
    orderRef: SYN-ORDER-041
    subjectRef: SYN-PERSON-B
    status: IN_TRANSIT

assetCopies:
  - targetRef: PRIMARY-DB
  - targetRef: OBJECT-PROOF
  - targetRef: SEARCH-INDEX
  - targetRef: KAFKA-OUTBOX
  - targetRef: TEST-SUPPORT-SAAS
  - targetRef: BACKUP-SNAPSHOT

cases:
  - caseRef: SYN-DSR-ACCESS-A
    requestType: ACCESS
    requesterRef: SYN-PERSON-A
  - caseRef: SYN-DSR-DELETE-B
    requestType: DELETE
    requesterRef: SYN-PERSON-B

liveRecipientEgress: forbidden
productionCredentials: forbidden
cleanupPolicyRef: SYNTHETIC-LAB-LIFECYCLE
~~~

This is an **illustrative fixture**, not an executable seed script. Seed sufficient FKs, constraints, and versions in integration suites to verify transitions without fabricating hundreds of thousands of filler rows.

### 9.2. Deliberate ID Collisions

Distinct tenants commonly share **identical local `orderRef` values**. Globally unique test IDs let missing-tenant SQL bugs slip past. Explicitly verify Actor A **cannot view, delete, or modify** B's record despite matching `orderRef`.

### 9.3. Small Yet Rich Case Variety

Cover **active accounts, closed accounts, corrected contacts, expired purposes, synthetic lawful holds, pending vendor copies, stale Kafka events, legacy object versions, and unknown backups** rather than repetitive dummy rows.

### 9.4. Synthetic Does Not Imply Public

Test manifests, internal field maps, and reports still reveal architectures, fake tokens, and policy internals. Enforce access controls and retention, and **bar real outbound emails/SMS**.

## 10. Test Matrix: Request Type × Context × Expected Outcome

| Request / Context | Illustrative Decision | What to Verify |
| --- | --- | --- |
| Authenticated self `ACCESS` | Resolve scope and emit permitted export | Zero foreign-tenant rows |
| Anonymous `ACCESS` sans verification | Require verification | Zero account-existence leaks |
| Valid `RECTIFY` on active contact | Update approved fields | History/derived copies reconciled cleanly |
| `RECTIFY` targeting another tenant | Deny | Zero wrong-tenant mutations |
| `DELETE` eligible profile data | Run across approved targets | Per-target absence/effect proven |
| `DELETE` hitting held record | Preserve/restrict per rule | No blind purge and no ongoing misuse |
| `RESTRICT` contested purpose | Halt designated processing | Scheduled exports/AI jobs blocked |
| `OBJECT` analytics processing | Assess grounds; halt where valid | Unrelated essential workflows stay alive |
| `WITHDRAW_CONSENT` for one purpose | Disable target purpose if valid | Never wipe unrelated lawful records blindly |
| `PORTABILITY` eligible subset | Approved machine-readable export | Excludes third-party PII and secrets |
| Duplicate submission | Idempotent response | Never spawns duplicate irreversible jobs |
| Correction overlapping deletion | Version/concurrency precedence | No data resurrection |
| Unreachable processor | `PENDING`/`PARTIAL` + escalate | Never claims global `VERIFIED` |
| Post-deletion snapshot restore | Reapply current ledger decisions | Zero stale data served |
| Vendor reports deleted | Record evidence tier | Distinguish ACK from verified purge |

**Table entries are illustrative only**, never substituting for real legal/policy mandates. Expected outputs trace strictly to **approved rights and retention policies**.

### 10.1. Tailor Success Criteria to Request Type

`ACCESS` tests verify scoped exports rather than deletion; `DELETE` responses should avoid echoing full PII back to requesters; `RESTRICT` may retain vaulted records while **blocking disallowed downstream jobs**.

### 10.2. Test Beyond Happy Paths

Highest risk concentrates in **wrong actors, wrong tenants, ambiguous identities, duplicates, hold conflicts, timeouts, stale replays, and misdelivered exports**. Testing a lone row deletion leaves the flow unverified.

## 11. Testing Access and Copy Requests (Access Flow)

Access requests inform subjects about processing and supply authorized copies under **applicable rules/policies**. Never let "Download my data" leak peers' records or full backend schemas.

### 11.1. Verification Sequence

~~~text
Authenticated actor -> Request ACCESS
  -> Identity/representation verification
  -> Determine rights, purpose and applicable scope
  -> Subject-to-asset resolution and tenant checks
  -> Field inclusion, exclusion and redaction decisions
  -> Versioned export, secure delivery and expiry
  -> Verify actual bytes/rows/recipient and temp cleanup
~~~

### 11.2. Access Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| User A requests own records | Strictly A's authorized assets/fields |
| A and B share local `orderRef` | Zero rows from B |
| Anonymous email requests info | Zero account-existence hint pre-verification |
| Representative scoped to Case X | Exports Case X only |
| Revoked representative | Denied |
| Shared ticket mixing people | Third-party details redacted/excluded cleanly |
| PDF hides peer text/metadata | Byte/content checks catch leak |
| Internal fraud notes or secrets | Excluded despite matching `customerRef` |
| JSON/CSV carries unapproved columns | Fails schema/contract gate |
| Delivery email changed mid-flight | Re-verify recipient and channel |
| Export URL shared with Actor B | B denied effectively |
| Export job times out mid-build | Partial file withheld, never marked complete |
| Source mutates during export | Enforces consistency/version policy |
| Export link expires | Blocks new fetches while tracking downloads |
| Subject reports missing fields | Audit lineage, coverage, and scope decisions |

### 11.3. Inspect Actual File Bytes, Not Just HTTP Status

Verify **nested JSON, hidden XLSX sheets, PDF text layers, comments, ZIP contents, signed URLs, version manifests, field labels, and tenant refs**. HTTP 200 proves nothing about payload hygiene. Keep raw exports out of logs and unverified channels.

### 11.4. Minimal Secure Delivery

Deliver exports strictly to **authenticated recipients over verified channels within time/access bounds**, logging safe audit refs. Expiring a URL does not reclaim downloaded files; "export ready" differs from "subject received."

### 11.5. Field-Level Privilege Granularity

Permitting delivery-status viewing never entitles exporting **secrets, others' personal info, investigation notes, or restricted exceptions**. Base exclusions/redactions on policy rather than fragile field denylists.

## 12. Testing Rectification Flows (Updating Inaccurate Data)

Rectification updates authoritative records and active serving projections consistently—without letting callers alter **immutable financial ledgers or preserved evidence** arbitrarily.

### 12.1. Targets Impacted

Correcting a synthetic `recipientPhone` touches **Account DB, Shipment DB, courier assignments, caches, notification lookups, search indexes, support SaaS, and event queues**. Specify per target whether to update, invalidate, notify, or retain protected history.

### 12.2. Rectification Test Matrix

| Case | Expected |
| --- | --- |
| A edits own permitted field | Authoritative source/field updated |
| A attempts editing B's contact | Denied; B untouched |
| Caller edits immutable payment ledger | Reviewed/denied per policy |
| Queued notification holds old phone | Re-checks current state before send |
| Cache/search keeps stale phone | Reconciled/invalidated |
| Concurrent edits clash | Version/conflict resolution applied |
| Same edit sent twice | Idempotent outcome |
| Vendor returns HTTP 202 | Tracks `applied`/`verified` separately |
| Offline courier sync pushes old phone | Resolves against current value/version |
| Protected historical proof | Preserved/restricted or linked to correction annotation |
| Requester lacks sufficient proof | Minimal clarification without disclosure |
| Replay emits old event | Never overwrites newer corrected state |

### 12.3. Verifying Optimistic Locking

A worker reading `profileVersion=4` must fail updating when DB sits at `5`. Test **compare-and-set, authorization, conflict codes, and safe retries**, particularly when corrections race deletions.

### 12.4. Minimal Auditing

Log **`fieldCategory, decisionRef, versionBefore/versionAfter, targetRef, status`** instead of broadcasting raw old/new contacts to general SIEMs. Store value histories solely where authorized inside restricted vaults.

### 12.5. Historical Records Are Not Always Silently Rewritten

Certain archival evidence must preserve historical state linked via correction annotations rather than overwriting past bytes. Rules depend on data class, purpose, duties, and approved policy.

## 13. Testing Erasure and Deletion Flows

Approved `DELETE` requests translate into **per-target operations and scopes** rather than one blind `DELETE FROM account` followed by "done."

### 13.1. Diverse Operations

| Operation | What Happened | What Remains Unproven |
| --- | --- | --- |
| Hard delete | Deleted row in one target | Downstream copies purged |
| Soft delete | Marked inactive | Raw bytes wiped |
| Masking | Obscured for viewer | Source deleted |
| Processing restriction | Blocked specific purpose | Bytes deleted |
| Anonymization/aggregation | Transformed representation | Zero residual linkability |
| Crypto-erasure | Destroyed specific key path | Plaintext copies vanished |
| TTL expiration | Awaiting storage lifecycle | Immediate physical erasure |
| Stream tombstone | Emitted broker delete state | DLQs/backups/subscribers clean |
| Link/token revocation | Blocked future access | Existing downloads vanished |
| Derived copy cleanup | Cleared index/OCR/chunks | Authoritative source handled |

### 13.2. Example Per-Target Verdict

~~~text
DSR DELETE SYN-PERSON-A:
  account DB          APPLIED, verified field absent
  active cache        INVALIDATED, effective read denied
  search/OCR index    PENDING verification
  retained invoice    EXCEPTION with scoped policyRef
  vendor SaaS         ACK_ONLY
  backup snapshot     RESTORE_RECONCILIATION_PENDING

Overall: PARTIAL; not "all personal data erased"
~~~

This model is illustrative and dictates no universal legal retention or erasure mandate.

### 13.3. Testing Retention and Preservation Holds

- Does the hold bind strictly to **asset/field/purpose/time scope** rather than freezing the entire account?
- Does it record valid reason codes and authorized approvers?
- Are held records locked against ongoing marketing/AI misuse?
- Are unheld fields still disposed as decided?
- Does lifting/expiring a hold trigger follow-up review?
- Do responses explain exceptions accurately without exposing third-party facts?

### 13.4. Preventing Post-Deletion Resurrection

Test **Kafka V1 replays, CDC backfills, backup restores, mobile offline syncs, stale vendor caches, snapshot reindexes, and duplicate deletes**—each guarded by **current decision ledgers, ordering/idempotency checks, and serving probes**.

### 13.5. ACK Differs from Verified Disposal

**`REQUESTED → APPLIED_REPORTED → TARGET_VERIFIED`** denote distinct milestones. Never report `VERIFIED` upon HTTP 202, queue ACKs, or single-DB row counts. Whenever direct inspection is impossible, record evidence types and bounds transparently.

## 14. Testing Processing Restriction Flows

Restrictions (where applicable) curb **purposes or operations** without necessarily wiping records. Treat restriction independently from **Restricted classification labels**.

### 14.1. Illustrative Scope

~~~text
Subject: SYN-PERSON-A
Contested address:
  analytics use          STOP
  marketing export       STOP
  ordinary serving       REVIEW pending correction
  restricted evidence    preserve if policy permits
  security recovery      evaluate separately
~~~

This illustrates scoping rather than universal default entitlements.

### 14.2. Paths to Verify

- APIs and BI honor restrictions on barred purposes.
- Scheduled exports/campaigns re-check active restrictions before dispatch.
- AI/RAG pipelines omit restricted entries from retrieval contexts.
- Search, materialized views, and caches sync current restriction flags.
- Vendors/subprocessors receive notices or enforce limits where required.
- Admin/bulk exports cannot bypass gates.
- Lifting restrictions resumes only authorized purposes, never all processing blindly.
- Stale replays cannot clear restriction flags.
- Quarantine/holds uphold access and retention limits.

### 14.3. Dynamic State Changes

Restrictions shift following corrections, new rulings, or expirations. Test **effective timestamps, authenticated approvers, policy versions, precedence conflicts, and queued jobs**—never trust raw client checkboxes.

## 15. Testing Objections and Consent Withdrawals

Objections and withdrawals typically target **specific purposes and legal bases**, not blanket erasure of every historical record.

### 15.1. Purpose Matrix

| Case | Expectation |
| --- | --- |
| Consent withdrawn for analytics (when consent-based) | Halt future analytics within scope |
| Valid objection to marketing | Stop marketing exports/campaigns for subject |
| Same field needed for active fulfillment | Assess separately; do not wipe groundlessly |
| Queued marketing email not yet sent | Re-check latest decision pre-send |
| Synced SaaS audiences | Downstream suppression/removal per rules |
| Mobile SDK offline batches | Suppress barred events instead of flushing |
| Subsequent re-consent | New versioned effective decision |
| Purpose A withdrawn while B stays valid | Keep B running normally |
| Unauthorized agent triggers action | Deny |
| Snapshot restore revives stale consent flag | Reapply current decision ledger |

### 15.2. Purpose-Specific State Machine

~~~text
PURPOSE_CONSENT_ACTIVE
  -> WITHDRAWAL_REQUESTED
  -> VERIFIED_REQUESTER_AND_RIGHT
  -> PURPOSE_DISABLED_IN_SOURCE
  -> DOWNSTREAM_PROPAGATION_PENDING
  -> PER_TARGET_VERIFIED
~~~

Refused or inapplicable requests follow dedicated policy transitions. Never let background syncs overwrite withdrawn flags with stale snapshots.

### 15.3. Minimize Suppression Lists

Retaining a **suppression reference** to prevent unwanted re-contact requires minimal identifiers, tight purpose bounds, security, and retention—never keep entire contact profiles or blast suppression lists indiscriminately to vendors.

### 15.4. Withdrawal Need Not Rewrite Past History

Treatment of data processed pre-withdrawal depends on governing rules. Test **new collection, ongoing processing, downstream obligations, and retention exceptions** individually rather than fabricating absolute retroactive erasure.

## 16. Testing Data Portability and Export Flows

Where portability applies, outputs must deliver **the right subset for the right subject in machine-readable format over secure channels**—never full database dumps.

### 16.1. Illustrative Export Descriptor

~~~json
{
  "exportRef": "SYN-PORT-041",
  "subjectRef": "SYN-PERSON-A",
  "scopeRef": "APPROVED_PORTABLE_FIELDS",
  "format": "application/json",
  "schemaVersion": "SUBJECT-EXPORT-V3",
  "dataVersionRef": "SYN-SNAPSHOT-V5",
  "intendedRecipientRef": "VERIFIED-SUBJECT",
  "temporaryArtifactPolicyRef": "EXPORT-TEMP-LIFECYCLE"
}
~~~

This descriptor is hypothetical; actual schemas depend on applicable portability rules.

### 16.2. Output Integrity and Privacy Checks

- JSON/CSV includes exact authorized fields, types, and machine-readable formatting.
- Zero cross-tenant leakage despite identical local IDs.
- Excludes internal secrets, staff notes, and third-party personal data.
- Inspects hidden XLSX sheets, PDF text layers, ZIP metadata, and temp files.
- Pins consistent snapshot versions and export windows.
- Re-verifies authorized recipients right before delivery.
- Keeps raw subject IDs/tokens out of URL query params; enforces link expiry and ACLs.
- Confirms wrong-recipient fetches fail with effective denials.
- Never sends incomplete failed exports marked COMPLETE.
- Tracks downloads and vendor transfers within scope.
- Cleans up expired temp files per policy.
- Re-runs never duplicate exports across unintended recipients.

### 16.3. Access Differs from Portability

Both rights carry distinct eligibility and field boundaries. Even when sharing an exporter service, define **separate contracts per `requestType`** rather than one shared `SELECT *`.

## 17. Derived Data, Multi-Subject Records, and Linkability

Data subject flows must cover **OCR text, search indexes, support threads, analytics tables, vector embeddings, pseudonyms, and shared multi-person records** beyond raw account columns.

~~~mermaid
flowchart LR
    A[Subject SYN-A] --> B[(Account/Order DB)]
    B --> C[Proof PDF / OCR]
    B --> D[Broker/outbox]
    B --> E[Support SaaS]
    C --> F[Search/vector index]
    D --> G[BI warehouse]
    B --> H[Courier partner]
    I[Current subject decision ledger] --> B
    I --> C
    I --> D
    I --> E
    I --> F
    I --> G
    I --> H
~~~

### 17.1. Synthetic Subject Graphs

Minimal suites link **source orders, versioned PDFs, OCR text, search records, BI projections, Kafka events, and vendor copies** under one `subjectRef` using strictly testable synthetic refs.

### 17.2. Pseudonyms Remain Non-Anonymous

Scoped tokens, hashed `customerRef`s, and HMAC keys remain linkable. Verify **vault ACLs, cross-vendor token reuse, mapping retention, and derived copies**—deleting names never anonymizes every derivative.

### 17.3. Shared Multi-Subject Data

One support ticket can involve Customer A, Agent B, and Courier C. Blindly exporting or wiping the whole thread exposes or destroys others' data. Test **field/paragraph redaction, exclusion logic, case boundaries, and preservation rules**.

### 17.4. Aggregates Still Require Evaluation

Single-person regional counts or differencing-prone metrics stay linkable. Assess **disclosure risk, sensitivity, and rights scope** before excluding aggregates from inventories.

### 17.5. Vector Indexes and AI Caches

Deleting PDFs from object storage fails to clear chunks, embeddings, prompt/completion logs, or provider caches. Trace **derived-copy lineage, outbound AI payloads, retrieval queries, purge proofs, and restore interactions**.

## 18. Identity Resolution Across Multiple Accounts and Changing Identifiers

Naive lookups via `WHERE email = :input` routinely drop records or merge unrelated individuals.

| Case | Risk | Expected Behavior |
| --- | --- | --- |
| Two subjects share identical names | Cross-subject merge | Block automatic merges |
| Recycled phone number | Confuses old and new owners | Temporal ownership checks |
| Email changed over time | Misses historical orders | Authoritative identity history map |
| Multiple valid accounts per person | Incomplete coverage | Scoped resolution graph |
| Shared household address | Pulls relatives' records | Field/record disambiguation |
| Tenant transfer | Stale pointers | Authoritative current mapping |
| Guest order sans account | Resolver misses record | Case-verified relation lookup |
| Vendor uses distinct alias | Processor copy skipped | Recipient mapping/lineage |
| Representative scoped to 1 case | Over-expands account scope | Scope-bounded authority |
| Duplicate web/mobile submissions | Concurrent duplicate runs | Trusted deduplication |
| Compromised account | Unauthorized export/wipe | Step-up and recovery gates |
| Resolver yields 2 distinct candidates | Deletes wrong individual | Halt / `NEEDS_REVIEW` |

### 18.1. Test Precision and Completeness Separately

Finding 20 rows proves neither all 20 belong to the subject nor that vendor/backup/support copies were found. Track **wrong-subject inclusion** independently from **known-fixture coverage**.

### 18.2. Fail Safely Under Ambiguous Identity

Never pick the first matching candidate blindly to edit or delete. Request minimal clarification per policy without hinting at sibling candidates' identities or accounts.

### 18.3. Never Turn Identity Proofs into Raw Audit Baggage

When high-risk cases require ID photos, minimize **fields/uploads, viewer access, retention, and scanning partners**—never attach ID scans to public support tickets or general logs.

## 19. Processor, Vendor, and Third-Party Flow Tests

Subject data flows across **CRM SaaS, courier partners, payment processors, email vendors, outsourced support, and AI/OCR tools** with differing responsibilities under law and contracts.

### 19.1. Vendor Task Contract Fields

| Field | Purpose |
| --- | --- |
| `processorRef` + `accountRef` | Pinpoints exact external system |
| `agreement/roleRef` | Defines controller/processor obligations |
| `purposeRef` | Original authorized processing context |
| `subjectMappingRef` | External alias resolving exact subject |
| `targetAssetRef` | Exact file/record/index |
| `requestedOperation` | `ACCESS`/`CORRECT`/`DELETE`/`RESTRICT`... |
| `decisionRef`/`version` | Active authoritative decision |
| `idempotencyKey` | Prevents duplicate execution |
| `retention/holdRef` | Active exception bounds |
| `responseStatus` | `ACK`/`APPLIED`/`FAILED`/`UNSUPPORTED` |
| `verificationEvidenceRef` | Target-level evidence pointer |
| `subprocessorRefs` | Onward downstream recipients |
| `escalationOwner` | Owner when vendor lacks support |

### 19.2. Async Vendor States

~~~text
Our system SEND DELETE task to Vendor A
  -> Vendor returns HTTP 202: ACCEPTED
  -> Callback says APPLIED
  -> Backup/subprocessor status not verified

Local state:
  VENDOR_ACK = true
  VENDOR_MAIN_DATA_APPLIED = reported
  OVERALL = PARTIAL / UNKNOWN where evidence missing
~~~

HTTP 202 or closed vendor tickets never prove universal physical erasure. Record **exact evidence tiers and coverage limits**.

### 19.3. Missing APIs Do Not Excuse Skipping Targets

Where vendors process requests via manual support, workflows must emit **`MANUAL_REVIEW_REQUIRED` with `caseRef`, owner, and next step**—never fabricate `APPLIED`. Evaluate vendor/subprocessor copies under contractual scope instead of inventing endpoints.

### 19.4. Minimize Control-Plane Payloads

Deletion/correction messages need only **opaque refs, targets, operations, `decisionVersion`, and auth proofs**—never re-broadcast full phones or addresses. Privacy control flows must not leak raw PII themselves.

### 19.5. Partner Offboarding

Revoke OAuth grants, external users, API keys, scheduled exports, object shares, and legacy integrations, verifying effective denials. Disabling partner accounts never erases previously downloaded files.

## 20. Backups, Restores, Logs, and Controlled Retention

Backups and evidence preservation intersect tightly with corrections, deletions, and restrictions. Tests confirm **restored environments enforce current decisions** rather than demanding impossible immediate physical wipes across immutable snapshots.

### 20.1. Restore Gate

~~~text
RESTORE_COMPLETED
  -> Load authoritative current subject decisions
  -> Identify stale records affected by correction/delete/restrict
  -> Apply target-specific reconciliation and ACL policy
  -> Verify effective serving/access and outgoing jobs
  -> Open traffic only after required checks
~~~

**Technical restore readiness never implies privacy lifecycle reconciliation.**

### 20.2. Related Verification Scenarios

- Backups holding old contacts do not re-expose them over restored APIs.
- Kafka replays cannot reactivate withdrawn consent flags.
- Search reindexes from snapshots respect current delete/correction versions.
- Old cached tokens/signed URLs cannot unlock revoked access.
- Audit logs enforce independent retention/holds without copying raw payloads.
- Pending vendor backups are explicitly surfaced.
- Holds never authorize continuing unrelated marketing copies.
- KMS revocation never falsely claims exported plaintexts vanished.
- Stale retention rules inside backups cannot override current ledgers.
- Drill recoveries actively rather than trusting static YAML.

### 20.3. Per-Target Disposition Evaluation

Source DBs may read `VERIFIED` while snapshots remain in valid recovery cycles under **verified restore gates** and SaaS providers remain `ACK`-only. Overall completion must never claim universal perfection while targets stay pending.

### 20.4. Audit Stores Are Governed Datasets

Proving request handling never requires copying **passport scans, old/new phones, full exports, or entire rows**. Store **`requestRef`, actor role category, rule version, `targetRef`, action/outcome, and `evidenceRef`** under strict classification, ACLs, retention, and access logs.

### 20.5. Source Holds and Expiries Authoritatively

Holds activate, extend, and lift dynamically. Test **ownership, reason codes, scopes, expiration reviews, and non-held targets**—never let a single boolean freeze whole accounts indefinitely.

## 21. Retention Exceptions, Legal Holds, and Conditional Decisions

Certain records must be **preserved, restricted, or handled specially** despite deletion requests. Tests distinguish **narrow valid exceptions** from **indefinite stalling**.

### 21.1. Conflict Matrix

| Data / State | Upon `DELETE` Request | Expected Test Outcome |
| --- | --- | --- |
| Expired-purpose marketing profile | Eligible for deletion | Scope approved; copy targets verified |
| Invoice under legal retention duty | Valid rule exception | Preserve narrowly; bar unrelated processing |
| Open fraud case | Authorized evidence hold | Confined access; track review/expiry |
| Unrelated support note | Must not inherit hold | Dispose per approved policy |
| Snapshot lacking per-record delete | Restore/process guards | Time-bound lifecycle + per-target status |
| Wrong-tenant record | Outside requester authority | Untouched |
| Multi-subject document | Selective handling required | Neither erase nor leak blindly |
| Conflicting double classification | Policy conflict | Escalate with evidence; no silent allow |
| Expired retention alongside active hold | Hold overrides for exact scope | Precedence documented clearly |
| Hold lifted | Triggers follow-up review | Never stay dormant indefinitely |

### 21.2. Decision Explanations

Exceptions specify **`ruleRef`, `affectedTargetRef`, field/category scope, `reasonCode`, owner, effective window, review trigger, and `allowedOperations`** without dumping sensitive raw justifications into broad logs. Responses communicate outcomes proportionally without leaking protected secrets.

### 21.3. Preservation Is Distinct from Processing Access

Evidence retained in protected vaults remains off-limits to **marketing jobs, AI training, BI exports, or casual support views**. Test cross-purpose access denials under active holds.

### 21.4. Avoid Arbitrary Hardcoded Retention Days

Timelines require **authoritative policy**, not a blanket 30-day rule across all rights and categories. Parameterize via **`deadlinePolicyRef`/`retentionPolicyRef`**.

## 22. Response Channels and Minimized Replies

Even clean backend execution turns into a severe failure if **exports or notices reach the wrong person**. Test responses as active **data-sharing flows**.

### 22.1. Test Scenarios

- Exports emailed to outdated or unverified addresses.
- Download URLs missing authenticated actor checks.
- Bearer tokens in signed URLs leaking into logs, tickets, or forwards.
- Download links reused by unintended recipients.
- JSON exports leaking Tenant B via missing tenant joins.
- Error responses disclosing existence of sibling subjects.
- Delegated representatives receiving full history instead of Case X.
- Reply-all support threads exposing requester ID attachments.
- CSV/XLSX/PDF exports sneaking extra fields, hidden tabs, or annotations.
- Notices claiming "all deleted" while SaaS remains unverified.
- Completion notices dispatched before async tasks finish.
- Status URLs allowing sequential ID enumeration.

### 22.2. Minimal Safe Response Example

~~~json
{
  "requestRef": "DSR-SYN-041",
  "requestType": "DELETE",
  "decisionState": "APPROVED_FOR_SCOPED_TARGETS",
  "overallProcessingState": "PARTIAL",
  "availableResultRef": "VERIFIED-PORTAL-CASE-041",
  "nextActionCode": "DOWNSTREAM_REVIEW_PENDING",
  "policyVersion": "SUBJECT-FLOW-V4"
}
~~~

This sanitized illustration contains zero PII or formal legal phrasing. Real user notices explain **what completed, what stays held on valid grounds, next steps, and support channels** under policy without leaking internal vendor layouts.

### 22.3. Secure Recipient Verification

Before releasing sensitive exports or outcomes, re-verify **current authenticated actors, active delegation, verified delivery channels, and link expiration**. Internal service correlation IDs never establish end-recipient authorization.

### 22.4. Delivery Audit Scope

Log dispatch time, `recipientRef`, `messageRef`, `resultCode`, and fetch events where visible. **Provider accepted message** never proves subject receipt, and generating links proves no download occurred.

## 23. State Machine: Separating Workflow, Decisions, and Target Outcomes

Minimal state machines track **intake, verified identity, policy decision, dispatch, execution, verification, and response**, alongside clarification and exception branches.

~~~mermaid
flowchart TD
    A[RECEIVED] --> B[IDENTITY_REVIEW]
    B -->|Pass| C[POLICY_EVALUATION]
    B -->|Needs proof| D[NEEDS_CLARIFICATION]
    D --> B
    B -->|Not authorized| E[DENIED_WITH_REASON]
    C -->|Approved| F[DISCOVERY_AND_PLANNING]
    C -->|Not applicable| E
    F --> G[EXECUTION_IN_PROGRESS]
    G --> H[PER_TARGET_VERIFICATION]
    H -->|All required verified| I[READY_TO_RESPOND]
    H -->|Partial/pending| J[PARTIAL_AND_ESCALATION]
    J --> H
    I --> K[RESPONSE_DELIVERY]
    K --> L[CLOSED_WITH_EVIDENCE]
    E --> K
~~~

### 23.1. Ticket State Differs from Target State

| RequestState | TargetState | Permitted Conclusion |
| --- | --- | --- |
| `EXECUTION_IN_PROGRESS` | `NOT_STARTED` | Task not started yet |
| `EXECUTION_IN_PROGRESS` | `REQUESTED` | Dispatched |
| `VERIFICATION` | `APPLIED` | Target reported mutation |
| `VERIFICATION` | `VERIFIED` | Effective target proof gathered |
| `PARTIAL` | `EXCEPTION` | Justified retention/exception applied |
| `PARTIAL` | `UNKNOWN` | Lacks evidence |
| `RESPONSE_DELIVERY` | `VERIFIED` | Verified subset delivered per policy |
| `CLOSED_WITH_EVIDENCE` | `VERIFIED`/`EXCEPTION` | Decided/explained within scope |
| `CLOSED_WITH_LIMITATIONS` | `UNKNOWN`/`EXTERNAL_PENDING` | Must not claim universal completion |

**CLOSED** never implies "every physical copy erased" when policy closes with documented caveats. Status reporting must maintain this distinction.

### 23.2. Concurrency Race Prevention

When source data edits during planned deletions or restrictions trigger mid-export, enforce **data/decision version checks**, optimistic locking, and precedence ordering so stale workers never overwrite current decisions.

### 23.3. Scoped Idempotency Keys

Duplicate requests reuse `requestRef`/`idempotencyKey` to return current state. Never allow **Actor B** to pass A's idempotency key to fetch A's response. Scope keys to **`trustedRequester + operation + subject + context`** with bounded retention.

### 23.4. Meaningful Partial States

Timeouts or unverified backups should settle into **`PENDING`, `FAILED_RETRYABLE`, `EXCEPTION`, `UNKNOWN`, or `PARTIAL`** with owners and retry hooks rather than flipping prematurely to `FAILED` or `COMPLETE`. Alert on stalled cases.

## 24. Deadlines, Escalation, and Policy Clocks

Testing data subject flows verifies **compliance with configured time rules**, never invented universal SLAs. Deadlines factor timezones, calendar conventions, suspension/clarification pauses, and escalations.

### 24.1. Suggested Deadline Metadata

~~~yaml
deadlineTracking:
  requestReceivedAt: "2026-11-30T09:00:00Z"
  policyRef: SUBJECT-REQUEST-TIME-V4
  clockZoneRef: APPROVED_LEGAL_CONTEXT
  identityVerificationCompletedAt: null
  clarificationRequestedAt: null
  policyDeadlineAt: null
  extensionDecisionRef: null
  escalatedAt: null
  status: AWAITING_POLICY_CALCULATION
~~~

Timestamps and refs are synthetic. Never trust **client clocks**; test using injected time sources.

### 24.2. Time Edge Cases

| Case | Expected |
| --- | --- |
| Submitted near midnight/timezone cutoff | Rule-accurate deadline |
| Leap day / DST transitions | Accurate calendar math |
| Clarification requested | Suspend/resume only if policy allows |
| Late identity verification | Does not distort trusted start triggers |
| Approved extension | Logged evidence, version, and notice |
| Approaching/missed deadline | Escalation and alert |
| Slow external processor | Internal owner alerted |
| Assigned reviewer offboarded | Reassign ownership |
| Duplicate request | Never resets policy clock improperly |
| Subject withdraws request | Clean closure/side effects per rules |
| System clock skew | Prevents inverted state ordering |
| Replayed/restored old ticket | Never resets current clocks or decisions |

### 24.3. Deadline Monitoring Without Data Hoards

Dashboards require **`requestRef`, category, owner, deadline band, risk tier, and outcome**—never ID scans or raw source records. Keep even `requestRef` views restricted by role.

### 24.4. Separate Retries from Subject Communication

When vendor cleanups remain `PENDING`, subjects still need timely updates per policy. Test **partial transparency, limitation notices, and secure delivery** rather than stalling indefinitely or reporting fake completion.

## 25. Java 17: Domain-Level State and Decision Models

These Java snippets serve as **illustrative skeletons**—not runnable services, and not built during authoring step 4. They decouple request states, target outcomes, and decisions from coarse booleans.

### 25.1. Enums and Records

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

enum SubjectRequestType {
    ACCESS,
    RECTIFY,
    DELETE,
    RESTRICT,
    OBJECT,
    WITHDRAW_CONSENT,
    PORTABILITY
}

enum SubjectRequestState {
    RECEIVED,
    IDENTITY_REVIEW,
    NEEDS_CLARIFICATION,
    POLICY_EVALUATION,
    DISCOVERY_AND_PLANNING,
    EXECUTION_IN_PROGRESS,
    PER_TARGET_VERIFICATION,
    PARTIAL_AND_ESCALATION,
    READY_TO_RESPOND,
    RESPONSE_DELIVERY,
    CLOSED_WITH_EVIDENCE,
    DENIED_WITH_REASON
}

enum TargetOutcome {
    NOT_STARTED,
    REQUESTED,
    APPLIED_REPORTED,
    VERIFIED,
    FAILED_RETRYABLE,
    EXCEPTION_APPROVED,
    PENDING_EXTERNAL,
    UNKNOWN
}

record SubjectCaseRef(
        String requestRef,
        String subjectRef,
        String tenantRef,
        SubjectRequestType type,
        String policyVersion,
        Instant receivedAt) {}

record TargetCaseResult(
        String targetRef,
        String operationRef,
        TargetOutcome outcome,
        String evidenceRef,
        String decisionVersion) {}

record SubjectFlowDecision(
        String decisionRef,
        boolean approved,
        String reasonCode,
        String decisionVersion,
        List<String> authorizedTargetRefs) {}
~~~

### 25.2. Never Populate `subjectRef` Directly from Caller Input

Caller-supplied JSON `subjectRef` values are untrusted claims. Servers must establish verified subject bindings, actor identity, and tenant ownership from trusted directories before creating `SubjectCaseRef`. Never rely on HTTP query `sessionId` alone.

### 25.3. Aggregation Must Separate ACK from VERIFIED

~~~java
import java.util.List;

public final class SubjectTargetStatus {
    public static boolean allRequiredVerified(
            List<TargetCaseResult> results) {
        if (results == null || results.isEmpty()) {
            return false;
        }
        return results.stream().allMatch(
            item -> item.outcome() == TargetOutcome.VERIFIED);
    }

    public static boolean anyUnresolved(
            List<TargetCaseResult> results) {
        return results == null || results.isEmpty()
                || results.stream().anyMatch(item ->
                    item.outcome() == TargetOutcome.UNKNOWN
                    || item.outcome() == TargetOutcome.PENDING_EXTERNAL
                    || item.outcome() == TargetOutcome.FAILED_RETRYABLE
                    || item.outcome() == TargetOutcome.REQUESTED
                    || item.outcome() == TargetOutcome.APPLIED_REPORTED);
    }
}
~~~

This example is **deliberately conservative**. Production workflows may count `EXCEPTION_APPROVED` targets as policy-resolved alongside explicit exception verification, checking **required target inventories, disposition semantics, and verified proofs** separately. Never read `VERIFIED` as universal physical erasure.

### 25.4. Test Completeness and Versioning

Newly onboarded inventory targets must not silently drop out of expected target sets leaving requests falsely `CLOSED`. Policy or classification shifts require reviewing `policyVersion`, `decisionVersion`, and mappings.

## 26. Java/Spring Boot: Orchestration Separating Verify, Decide, and Execute

Spring Boot controllers simply accept validated envelopes and delegate to **domain services resolving verified identities and rights**—never exposing raw `DELETE ?tenantRef=...` paths directly to clients.

### 26.1. Boundary Interfaces

~~~java
// Java 17, schematic interfaces: not a complete runnable app.
record RequesterPrincipal(
        String actorRef,
        String authenticatedTenantRef) {}

record IntakeCommand(
        SubjectRequestType type,
        String requestedScopeRef,
        String idempotencyKey) {}

record VerifiedSubjectContext(
        String actorRef,
        String subjectRef,
        String tenantRef,
        String verificationRef) {}

interface SubjectIdentityVerifier {
    VerifiedSubjectContext requireVerified(
            RequesterPrincipal actor,
            IntakeCommand command);
}

interface SubjectRightsPolicy {
    SubjectFlowDecision evaluate(
            VerifiedSubjectContext verified,
            SubjectRequestType type,
            String requestedScopeRef);
}

interface TargetPlanner {
    java.util.List<String> planTargets(
            VerifiedSubjectContext verified,
            SubjectFlowDecision decision);
}

interface SubjectCaseRepository {
    SubjectCaseRef createOrGet(
            VerifiedSubjectContext verified,
            IntakeCommand command,
            SubjectFlowDecision decision);
}

interface SubjectJobDispatcher {
    void dispatch(SubjectCaseRef request,
                  SubjectFlowDecision decision,
                  java.util.List<String> targetRefs);
}
~~~

### 26.2. Orchestration Service

~~~java
public final class SubjectFlowService {
    private final SubjectIdentityVerifier verifier;
    private final SubjectRightsPolicy rightsPolicy;
    private final TargetPlanner planner;
    private final SubjectCaseRepository repository;
    private final SubjectJobDispatcher dispatcher;

    public SubjectFlowService(
            SubjectIdentityVerifier verifier,
            SubjectRightsPolicy rightsPolicy,
            TargetPlanner planner,
            SubjectCaseRepository repository,
            SubjectJobDispatcher dispatcher) {
        this.verifier = verifier;
        this.rightsPolicy = rightsPolicy;
        this.planner = planner;
        this.repository = repository;
        this.dispatcher = dispatcher;
    }

    public String submit(
            RequesterPrincipal actor,
            IntakeCommand command) {
        VerifiedSubjectContext verified =
                verifier.requireVerified(actor, command);
        SubjectFlowDecision decision =
                rightsPolicy.evaluate(
                    verified,
                    command.type(),
                    command.requestedScopeRef());

        if (!decision.approved()) {
            // A real implementation records and returns
            // a safe reasoned outcome; no data operation.
            return "DECISION_NOT_APPROVED";
        }

        var targets = planner.planTargets(verified, decision);
        if (targets.isEmpty()) {
            return "NO_AUTHORIZED_TARGETS_REVIEW";
        }

        SubjectCaseRef subjectCase =
                repository.createOrGet(
                    verified, command, decision);
        dispatcher.dispatch(subjectCase, decision, targets);
        return subjectCase.requestRef();
    }
}
~~~

This is **domain-level Java pseudocode** omitting DB transactions, Kafka outboxes, idempotent dispatchers, access logs, deadlines, error handling, response controllers, and retries. Production implementations need **atomic case+outbox persistence, trusted tenant binding, per-target idempotency, fresh auth checks, metadata-only audits, and monitoring**.

### 26.3. Never Expose Request A's `decisionRef` to Requester B

Client-supplied `requestRef` or `idempotencyKey` values never replace **authenticated ownership and active privileges**. Re-verify actors and subject bindings on every `getStatus`, `downloadExport`, and `retry` endpoint.

### 26.4. Separate Decisions from Execution

Workers receive only **authorized `subjectRef`, operation, `targetRef`, and expected `dataVersion`/`policyVersion`**. Workers must neither expand target sets via `SELECT *` nor re-read raw intake identity documents.

### 26.5. Test Paths Bypassing Controllers

Internal admin routes, scheduled jobs, and queue consumers often touch repositories directly. Test **effective IAM, trusted event identities, enforcement points, and bypass routes**—not solely MockMvc happy paths.

## 27. PostgreSQL SQL: Metadata-Only Ledger with Keys and Versions

Ledgers track cases and targets without holding PII fields. This sandbox example illustrates design concepts rather than a ready-to-run production migration.

### 27.1. Request Metadata Tables

~~~sql
CREATE TABLE subject_request_case (
    request_ref       TEXT PRIMARY KEY,
    requester_ref     TEXT NOT NULL,
    subject_ref       TEXT NOT NULL,
    tenant_ref        TEXT NOT NULL,
    request_type      TEXT NOT NULL,
    policy_version    TEXT NOT NULL,
    decision_ref      TEXT,
    request_state     TEXT NOT NULL,
    request_version   BIGINT NOT NULL DEFAULT 1,
    received_at       TIMESTAMPTZ NOT NULL,
    updated_at        TIMESTAMPTZ NOT NULL,
    CHECK (request_version > 0),
    CHECK (request_type IN (
        'ACCESS', 'RECTIFY', 'DELETE', 'RESTRICT',
        'OBJECT', 'WITHDRAW_CONSENT', 'PORTABILITY'
    ))
);

CREATE TABLE subject_target_result (
    request_ref       TEXT NOT NULL
                      REFERENCES subject_request_case(request_ref),
    target_ref        TEXT NOT NULL,
    operation_ref     TEXT NOT NULL,
    decision_version  TEXT NOT NULL,
    target_state      TEXT NOT NULL,
    evidence_ref      TEXT,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (request_ref, target_ref, operation_ref),
    CHECK (attempt_count >= 0)
);
~~~

Because stored refs remain **linkable metadata**, apply ACLs, retention, auditing, and encryption. Never store user documents, phones, raw exports, bearer tokens, or old/new values inside ledger tables.

### 27.2. Atomic Compare-and-Set State Transitions

~~~sql
UPDATE subject_request_case
SET request_state = 'EXECUTION_IN_PROGRESS',
    request_version = request_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE request_ref = :request_ref
  AND request_version = :expected_version
  AND request_state = 'DISCOVERY_AND_PLANNING';
-- Require exactly 1 affected row, otherwise retry/review current state.
~~~

This illustrates **optimistic locking**; distributed DBs, external vendors, and authorization still require orchestrators, outboxes, and end-to-end tests.

### 27.3. Target Row Presence Does Not Equal Verified

~~~sql
SELECT target_ref, operation_ref, target_state,
       decision_version, evidence_ref
FROM subject_target_result
WHERE request_ref = :request_ref
ORDER BY target_ref, operation_ref;
~~~

`APPLIED_REPORTED` differs from `VERIFIED`; `EXCEPTION_APPROVED` clears policy only with review and evidence. Reconcile ledgers against **expected target inventories captured at approved planning** rather than counting existing rows blindly.

### 27.4. Metadata Queries Still Require Tenant/Role Controls

Guessable `requestRef`s leak sibling request existence even on `SELECT` queries. Enforce **trusted actor-to-requester and tenant checks** instead of treating opaque IDs as bearer authorization.

### 27.5. Never Delete Live Assets Directly with Demo SQL

Data operations must flow through **governed domain workflows checking reasons, holds, and retention**—never `DELETE FROM orders WHERE subject_ref = ...` inside a UI test. Isolate labs using ephemeral DBs and synthetic fixtures.

## 28. Policy-as-Code for Test Data Subject Flow

This pseudo-YAML outlines test expectations—**not native config for Spring Security, privacy SaaS, or legal engines**.

~~~yaml
policy_id: test_data_subject_flow
version: 4
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_request_type: review
  missing_verified_identity: deny_data_disclosure
  unverified_representation: deny_acted_for_subject
  unknown_subject_mapping: needs_clarification
  ambiguous_subject_mapping: stop_and_review
  client_supplied_tenant_authority: forbidden
  broad_export_all_fields: forbidden
  raw_identity_proof_in_logs: forbidden
  policy_unavailable: queue_for_safe_review
  external_ack_as_completed: forbidden
  missing_target_inventory: partial_or_unknown
  restore_without_current_decision_reconciliation: forbidden

request_rules:
  - type: ACCESS
    require:
      - verified_subject_binding
      - approved_field_and_record_scope
      - secure_recipient_delivery
    verification:
      - correct_tenant_and_subject
      - exact_export_bytes_and_fields
      - temp_file_retention

  - type: RECTIFY
    require:
      - authorized_editable_field
      - current_data_version
      - downstream_projection_review
    verification:
      - authoritative_source_updated
      - stale_cache_reconciled

  - type: DELETE
    require:
      - approved_per_target_decision
      - retention_and_hold_review
      - current_replay_restore_guard
    verification:
      - target_effectiveness_evidence
      - external_copy_status
      - no_wrong_subject_deletion

  - type: RESTRICT
    require:
      - purpose_operation_scope
      - authorized_decision
    verification:
      - blocked_processing_and_exports
      - permitted_preservation_separate

  - type: OBJECT
    require:
      - applicable_rights_rule_ref
      - processing_purpose_ref
    verification:
      - purpose_bound_outcome
      - downstream_propagation

  - type: WITHDRAW_CONSENT
    require:
      - consent_source_of_truth
      - verified_requester
      - applicable_purpose_ref
    verification:
      - future_processing_disabled_if_applicable
      - old_queue_and_sdk_flush_review

  - type: PORTABILITY
    require:
      - applicable_rights_rule_ref
      - approved_machine_readable_field_set
      - verified_delivery_destination
    verification:
      - export_content_and_scope
      - secure_expiry_and_cleanup

assurance:
  synthetic_multitenant_fixtures: required
  test_same_local_id_cross_tenant: true
  test_identity_collision_and_representation: true
  test_idempotency_and_concurrent_updates: true
  test_retention_hold_precedence: true
  test_external_processors_and_subprocessors: true
  test_backup_restore_reconciliation: true
  test_minimal_audit_and_safe_responses: true
  require_per_target_evidence_and_limitations: true
  deadline_policy_from_approved_rule: required
~~~

### 28.1. Default Deny Never Justifies Arbitrary Rejection of Valid Rights

Insufficient proof should request **minimal clarification over safe channels** (`NEEDS_CLARIFICATION`/`REVIEW`) with clear resumption paths and deadline tracking—never permanently rejecting legitimate requesters or demanding unnecessary proof.

### 28.2. Field and Asset Decisions Diverge

Granting `ACCESS` over basic profile columns never opens full internal support notes; approving `DELETE` for marketing data leaves held financial evidence protected. Policy tests enforce **per-category/per-target decisions**.

### 28.3. Versions Form Part of Evidence

Decisions executed under `policyVersion=4` and `sourceVersion=5` must pin versions; if laws, policies, or recipients shift mid-queue, trigger **re-evaluation of authorized scope**. Never silently honor stale policy snapshots.

## 29. Messaging/Event Contracts: Scaling Control Planes Without Raw Leaks

Distributed workflows emit `SubjectActionRequested`, `SubjectActionApplied`, and `VerificationResult` events—omitting raw PII or identity proof files.

### 29.1. Minimal Request Event

~~~json
{
  "eventType": "SubjectTargetActionRequested",
  "eventRef": "SYN-DSR-EVT-041",
  "requestRef": "SYN-DSR-041",
  "targetRef": "SYN-SUPPORT-SAAS",
  "operation": "RESTRICT",
  "subjectMappingRef": "SYN-PARTNER-ALIAS-041",
  "decisionRef": "SYN-DECISION-041",
  "decisionVersion": "V4",
  "idempotencyRef": "SYN-OP-041"
}
~~~

Zero phone numbers, addresses, bearer tokens, or source dumps. Because `subjectMappingRef` remains linkable, enforce **recipient scoping, ACLs, and retention**.

### 29.2. Validate Consumer Authority

Consumers validate **trusted producers/workloads, request/target scope, decision versions, and operation rights** before touching any record—never process unauthenticated client events blindly.

### 29.3. Per-Target Idempotency

At-least-once delivery duplicates `operationRef`s; workers enforce idempotency and track receipts. Conversely, newer **`decisionVersion` operations** on the same subject represent fresh instructions and must not be dropped by overly coarse deduplication.

### 29.4. Out-of-Order Corrections and Deletions

Test **`CORRECT V4` arriving after `DELETE V5`**; old corrections must never resurrect deleted values. Resolve precedence against the authoritative ledger rather than unsynchronized service clocks.

### 29.5. DLQs and Inboxes Are Copies

DLQs capturing full event envelopes risk persisting prohibited payloads. Enforce **minimal payloads, safe error codes, bounded retries/TTLs/ACLs**, and replay gates respecting current lifecycle decisions.

## 30. JUnit: Testing State Aggregation and Conflict Handling

JUnit Jupiter tests for Section 25 classes—**unit testing aggregation logic only**, proving nothing about DBs, Kafka, vendors, or backups.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class SubjectTargetStatusTest {

    private TargetCaseResult result(
            String target,
            TargetOutcome outcome) {
        return new TargetCaseResult(
            target,
            "DELETE",
            outcome,
            "SYN-EVIDENCE-" + target,
            "V4");
    }

    @Test
    void allVerifiedOnlyWhenEveryRequiredTargetVerified() {
        var outcomes = List.of(
            result("SOURCE_DB", TargetOutcome.VERIFIED),
            result("SEARCH", TargetOutcome.VERIFIED));

        assertTrue(
            SubjectTargetStatus.allRequiredVerified(outcomes));
        assertFalse(
            SubjectTargetStatus.anyUnresolved(outcomes));
    }

    @Test
    void vendorAckIsNotCompletion() {
        var outcomes = List.of(
            result("SOURCE_DB", TargetOutcome.VERIFIED),
            result("VENDOR", TargetOutcome.APPLIED_REPORTED));

        assertFalse(
            SubjectTargetStatus.allRequiredVerified(outcomes));
        assertTrue(
            SubjectTargetStatus.anyUnresolved(outcomes));
    }

    @Test
    void noTargetsIsNotFullSuccess() {
        assertFalse(
            SubjectTargetStatus.allRequiredVerified(List.of()));
        assertTrue(
            SubjectTargetStatus.anyUnresolved(List.of()));
    }

    @Test
    void unknownBackupMustStayUnresolved() {
        var outcomes = List.of(
            result("SOURCE_DB", TargetOutcome.VERIFIED),
            result("BACKUP", TargetOutcome.UNKNOWN));

        assertTrue(
            SubjectTargetStatus.anyUnresolved(outcomes));
    }
}
~~~

### 30.1. Essential Integration Tests to Add

- Verified identity bindings and delegated authority against identity providers.
- Cross-tenant A/B collisions sharing local `orderRef`.
- Dynamic target planners covering all source and derived assets.
- HTTP responses scrubbed of out-of-scope PII.
- DB transaction/optimistic-lock conflicts.
- Kafka duplicates, out-of-order delivery, and replays.
- Processor timeouts, HTTP ACKs, and per-target states.
- Pre-deletion snapshot restores.
- Unauthorized link download denials.
- Actual search/index/AI/SaaS copy mutations.
- Minimal logs/APM and clean CI artifacts.

### 30.2. Never Treat Synthetic Unit Passes as Legal Compliance

JUnit verifies **pure logic over fixtures**. It certifies neither statutory compliance, deadlines, real vendor capabilities, nor inventory completeness—authority flows from approved policies.

### 30.3. Documentation Authoring Scope

This authoring step strictly writes Markdown documentation; Java/SQL snippets illustrate concepts rather than modifying runnable repositories—integration builds and Content QA occur in dedicated downstream stages.

## 31. API Contracts and Secure Response Testing

Data subject APIs must bind **input types, identity gates, allowed operations, idempotency, and response visibility**. Valid OpenAPI/JSON Shapes alone prove nothing about caller authorization.

### 31.1. Suggested Request Envelope

~~~json
{
  "requestType": "ACCESS",
  "requestedScopeRef": "MY_ACCOUNT_DATA",
  "clientRequestRef": "SYN-CLIENT-041"
}
~~~

Reject/ignore caller-provided `verifiedSubjectRef`, `serverTenantAuthority`, or `policyDecision=APPROVED`—resolve them strictly server-side post-verification.

### 31.2. Illustrative JSON Schema

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SubjectDataRequestV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "requestType",
    "requestedScopeRef",
    "clientRequestRef"
  ],
  "properties": {
    "requestType": {
      "enum": [
        "ACCESS",
        "RECTIFY",
        "DELETE",
        "RESTRICT",
        "OBJECT",
        "WITHDRAW_CONSENT",
        "PORTABILITY"
      ]
    },
    "requestedScopeRef": {
      "type": "string",
      "maxLength": 80,
      "minLength": 1
    },
    "clientRequestRef": {
      "type": "string",
      "maxLength": 100,
      "minLength": 1
    }
  }
}
~~~

This illustrates a sample request envelope; real `RECTIFY` APIs require dedicated field-change schemas and secure proof upload flows instead of stuffing arbitrary raw fields into one generic JSON. `additionalProperties: false` blocks extra properties at parser level while authorization remains independent.

### 31.3. HTTP Endpoints to Test

| API | Verification Focus |
| --- | --- |
| `POST /data-requests` | Input validation, identity, idempotency, zero raw logging |
| `GET /data-requests/{ref}` | Strictly authorized requesters/delegates |
| `POST /data-requests/{ref}/evidence` | Bounded permissible proof, isolated storage |
| `POST /data-requests/{ref}/clarification` | Zero account enumeration or cross-subject leakage |
| `GET /data-requests/{ref}/export` | Authenticated, active scope, exact verified bytes |
| `POST /data-requests/{ref}/cancel` | Policy-bound cancellation without blind history wiping |
| Internal dispatch endpoint | Trusted workload auth; zero client spoofing |
| Processor callback endpoint | Verified sender signature/mTLS and version/op scope |
| Admin reviewer decision | Scoped role, SoD, and audit |
| Retry/reprocess endpoint | Enforces current policy and active holds |

These endpoint paths illustrate design patterns, not existing APIs. HTTP 202 signals **`accepted/pending`** with a scoped `requestRef`, never completion.

### 31.4. Negative API Checks

- Actor A calls `GET` on B's request: `DENY`.
- Caller injects fake `subjectRef`/`tenantRef` in JSON: ignored/rejected.
- Caller drops a passport scan into an ordinary comment: bounded/quarantined.
- Caller spoofs `X-Forwarded-User` or trace baggage: zero privileges granted.
- Actor B replays A's idempotency key in `POST`: never leaks A's state or export.
- Export URL pasted into another browser: denied per scope.
- Status endpoint returns full affected rows: `FAIL`.
- Query params leak emails or ID proofs into access logs: `FAIL`.
- Unsigned/unauthenticated processor callback: `DENY`.
- Oversized/disallowed attachment: safe error without secret logging.

## 32. Test Oracles and Data Quality: Defining PASS

A **test oracle** determines expected outcomes independently from the system under test. Relying solely on the service returning `COMPLETED` hides defects.

### 32.1. Oracle Layers

| Oracle | Source of Truth | What It Verifies |
| --- | --- | --- |
| Rights oracle | Approved legal/policy fixtures | Context-specific eligibility and exclusions |
| Identity oracle | Synthetic actor-subject maps | Zero cross-subject reads/edits/deletes |
| Data-graph oracle | Seeded manifest lineage | Required source and derived targets |
| Field oracle | Approved export/edit contracts | Exact included vs. excluded fields |
| State oracle | Transition rules | Prevents invalid `REQUESTED → VERIFIED` jumps |
| Version oracle | Data and decision versions | Prevents stale overwrites and replays |
| Timing oracle | Deadline policy + injected `Clock` | Calendar rules, extensions, escalations |
| Delivery oracle | Independent test sinks | Exports/notices land strictly at intended sinks |
| Lifecycle oracle | Scoped target states and probes | Retention, holds, and dispositions |
| Security oracle | Effective IAM/tenant gates | Unauthorized calls denied |

### 32.2. Never Reuse Implementation Logic as the Oracle

Calling the production eligibility helper to compute expected test assertions lets shared bugs pass silently. Source expectations from **owner-reviewed fixture tables** and assert actual sink/DB outcomes independently.

### 32.3. Separate Completeness from Correctness

An access export may hold exact permitted columns yet **omit required vendor records**, or cover every store while leaking peer rows. Measure **known-fixture target coverage**, wrong-subject inclusion, and unsupported targets separately.

### 32.4. Golden Snapshots

Maintain **synthetic golden schemas/datasets**, never production dumps. Update golden files only upon schema reviews by data owners—never let new entity fields leak silently into exports.

### 32.5. Metamorphic Testing

Vary synthetic tenants/actors over structurally similar data:

- Swap Actor A for B on the same `requestRef`: B denied.
- Seed unrelated Tenant C rows: A's export remains unchanged.
- Add a Restricted column to source tables: A's export omits it until approved.
- Add a new processor copy: Planner flags it or marks `UNKNOWN` rather than skipping silently.
- Bump `dataVersion` between verify and execute: Worker refuses stale overwrite.
- Place an unrelated hold on B: A's eligible delete proceeds unaffected.

## 33. Observability, Metrics, and Evidence Without Spawning New PII

**Dashboards, alerts, and forensic trails** easily evolve into secondary PII hoards. Keep telemetry strictly minimized.

### 33.1. Illustrative Audit Event

~~~json
{
  "eventRef": "SYN-DSR-AUDIT-041",
  "requestRef": "SYN-DSR-041",
  "requestType": "DELETE",
  "stateTransition": "EXECUTION_TO_VERIFICATION",
  "policyVersion": "SUBJECT-FLOW-V4",
  "targetCategory": "SEARCH_INDEX",
  "outcomeCode": "PENDING_VERIFICATION",
  "evidenceRef": "SYN-EVID-041",
  "eventAt": "2026-11-30T09:00:00Z"
}
~~~

Zero requester emails, raw identity documents, full exports, old/new contacts, or tokens. Because `requestRef` remains linkable, protect audit stores with ACLs and retention.

### 33.2. Key Metrics

| Metric | Goal | Limitation |
| --- | --- | --- |
| Requests by type/state | Workload and backlog visibility | Never proves completion |
| Pending identity verifications | Expose bottlenecks | Never log raw proof |
| Unresolved subject mappings | Identity graph health | May reflect genuine ambiguity |
| At-risk deadlines by policy band | Timely escalation | No universal fixed deadline |
| Per-target applied vs. verified | Execution quality | Target inventories may have gaps |
| Processor ACK-only counts | Surface external gaps | Visibility differs by vendor |
| Retention exception ages | Track long-lived holds | Exceptions may be fully lawful |
| Post-delete replay blocks | Resurrection defenses | Zero misses coverage gaps |
| Wrong-tenant negative test pass rate | Authorization regressions | Synthetic checks are non-exhaustive |
| Export delivery failures | Channel reliability/security | Provider ACK ≠ user fetch |
| Partial/unknown states | Honest backlog visibility | Every entry needs an owner |
| Reopen-after-close counts | Detect premature closure | Demands root-cause analysis |
| PII-free audit scan rate | Telemetry minimization | Regex carries false negatives |
| Restore reconciliation outcomes | Recovery safety | Backups retain independent cycles |

### 33.3. Ban High-Cardinality Personal Labels

Prometheus/APM labels must exclude `customerId`, email, phone, raw `requestRef`, and `documentRef`. Stick to `requestType`, owner team, `policyVersion`, stage, target category, outcome, and risk band, inspecting restricted case views for triage.

### 33.4. Uninspected Coverage Reads UNKNOWN

Dashboards boasting 100% CLOSED tickets while omitting vendor copies distort reality. Surface **inventory coverage, verification method, evidence age, and pending downstreams** alongside completion ratios.

### 33.5. Safe Alerts

Alerting `"SYN-DSR-041 pending at vendor"` helps; attaching old addresses or passport images creates a leak. Push **safe `evidenceRef`, owners, and runbooks** to paging/chat systems.

## 34. Negative Security Testing for Data Subject Flows

Rights portals attract attackers seeking unauthorized exports or malicious erasures; build rich unauthorized negative suites.

### 34.1. Security Matrix

| Risk | Negative Test | Pass Criteria |
| --- | --- | --- |
| Account takeover | Post-password-reset high-risk export | Step-up/review triggered per policy |
| User enumeration | Unknown email/account probe | Zero existence hints |
| IDOR | `GET` peer's `requestRef` | `DENY` |
| Cross-tenant collision | Shared `orderRef` across A/B | Zero cross-subject access/mutation |
| Mass assignment | Client sends `approved=true` | Ignored/rejected |
| Callback replay | Replays old vendor applied event | Version check blocks |
| Forged callback | External caller reports deleted | Signed auth/mTLS verified |
| Broken delegation | Expired agent submits old token | `DENY` |
| Forged consent | Client posts `GRANTED` directly | Authoritative consent store wins |
| Policy bypass | Internal job skips approval gate | Effective authz enforced |
| Bulk export | One DSR tries dumping whole table | Row/field bounds enforced |
| Link theft | Browser B opens A's download URL | Auth/expiry blocks |
| Correction race | Edit lands after `DELETE` version | Rejected/reconciled |
| Double-delete retry | Duplicate task delivery | Idempotent and scoped |
| Cross-tenant alias | Subject alias resolves to B | `DENY` |
| Log exfiltration | Raw proof lands in APM | Telemetry scan fails |
| Excess verification | Demands ID scan unnecessarily | Minimization review flags |
| Path traversal | Filename injects `../` | Canonical sanitization |
| CSV formula injection | Prose cell launches spreadsheet formula | Output encoding verified |
| Request flood | Mass ticket/download spam | Rate/quota/abuse guards |
| Restore bypass | Traffic opens pre-reconciliation | Restore gate denies |
| Overbroad service role | Worker can wipe unrelated targets | IAM/policy denies |

### 34.2. Never Run Pen-Test Probes Against Live Customer Data

Use synthetic accounts/tenants inside authorized labs. Never test cross-user exports, delete real records, or brute-force production endpoints just for proof—obtain explicit scope and authorization.

### 34.3. DLP Does Not Replace Authorization

DLP inspects patterns without knowing whether `subjectRef` belongs to the caller. Test **identity, authorization, row/field scoping, and DLP** as complementary layers.

### 34.4. Client-Side Masking Is Not Enough

Hiding phones in browser views leaves raw JSON exports exposed. Verify **network bytes, downloadable files, backend projections, DB roles, caches, logs, and vendor payloads** rather than UI screenshots alone.

## 35. Asynchronous Failures, Retries, Recovery, and Safe Rollbacks

Cross-system workflows spanning vendors, brokers, SQL, and object stores rarely share single ACID transactions. Design for **partial failure** without corrupting data or misleading subjects.

### 35.1. Failure Injection

| Failure | Expected Test Outcome |
| --- | --- |
| DB commit succeeds then response times out | Retry returns identical `requestRef` |
| Identity verifier times out | Blocks export/delete; `NEEDS_RETRY`/`REVIEW` |
| Policy registry down | Blocks unconditional `APPROVE` |
| Planner returns subset of known targets | Coverage check flags partial/fail |
| Outbox publish fails | Durable retry carrying zero raw PII |
| Vendor HTTP 202 then silence | `PENDING_EXTERNAL`, escalates |
| Ambiguous vendor HTTP 500 post-apply | Idempotent retry/status query |
| Search purge lags asynchronously | Withholds `VERIFIED` until proven |
| Cache invalidation fails | Serving path considered unverified |
| Backup restore overlaps open request | Reconciles current decision ledger |
| Deadline scheduler double-fires | Zero duplicate harmful mutations |
| Correction overlaps deletion | Version/precedence decides cleanly |
| Code deploy shifts schema mid-export | Pins export contract version |
| Reviewer approval expires mid-queue | Halts stale execution |
| Notice delivery fails | Accurately sets `response_delivery` status |
| Legal hold arrives post-planning | Re-evaluates ahead of destructive steps |
| Partial export archive created | Withheld, never delivered as complete |

### 35.2. Saga-Style Versioned Orchestration

Use durable steps, idempotency, explicit per-target outcomes, and backoff retries. Note **compensating transactions cannot recreate deleted personal data** contrary to new decisions—align compensation strictly with policy.

### 35.3. Timeouts Do Not Mean Unapplied

Timed-out vendor calls may have executed remotely; retries must be **idempotent, scoped, and versioned**. Never spawn fresh requests with altered operations "just to be sure," risking wrong-resource hits.

### 35.4. Code Rollbacks Must Not Reopen Restricted Data

Rolling back application code could reintroduce unprojected entity serializers or omit new restriction checks. Test **safe rollback paths, policy compatibility, old-code gates, and data reconciliation** prior to declaring recovery.

### 35.5. Communicating Partial Outcomes Honestly

Policy dictates exact wording and timing. Technically, systems must represent **partial/unresolved targets, escalations, next actions, and reasoned exceptions** honestly rather than squeezing workflows into `SUCCESS`/`ERROR`.

## 36. Incident Playbook for Misrouted Flows or Disclosure Risk

Data subject workflows can trigger **privacy/security incidents** even on authentic requests—such as cross-tenant `ACCESS` exports, deleting someone else's data, or reporting completion while vendors retain active profiles.

### 36.1. Triage and Containment Steps

1. **Intake finding:** Log `requestRef`, type, state, actor category, impacted targets, and symptom.
2. **Assess evidence tier:** Sandbox bug, live incident, suspected defect, or confirmed exposure.
3. **Verify subject binding:** Requester, delegate, tenant, resource, `verificationRef`, and `policyVersion`.
4. **Contain ongoing impact:** Kill export links, pause unsafe queues/replays, revoke grants, halt cleanup jobs, quarantine artifacts.
5. **Restrict evidence access:** Keep tickets metadata-only; place any essential raw samples inside audited vaults.
6. **Inventory affected copies:** Primary DB, caches, exports, recipients, object files, brokers/DLQs, support/analytics vendors, backups.
7. **Pinpoint failing stage:** Intake, identity, eligibility/policy, discovery, execution, verification, delivery, or restore.
8. **Evaluate data integrity:** Wrong-subject edits/deletions, lost required records, corrupted consent/hold flags?
9. **Restore lawfully:** Approved targeted recovery reconciling current policies—never resurrecting other subjects' deleted data.
10. **Handle credentials/links:** Rotate/revoke leaked tokens; remember URL revocation leaves local downloads intact.
11. **Fix root cause:** Tenant filters, policy versioning, idempotency, role permissions, serializers, restore gates.
12. **Run regression tests:** Re-verify synthetic failure alongside adjacent negative/security cases.
13. **Coordinate downstreams:** Instruct scoped processors/vendors without broadcasting raw info widely.
14. **Assess notification duties:** Escalate to legal/privacy/incident owners per governing policy without fabricating deadlines.
15. **Close with limits:** Document verified outcomes, partial/unknown targets, evidence types, owners, and next reviews.
16. **Prevent recurrence:** Tighten CI/schema gates, telemetry, runbooks, and owner cadences.

### 36.2. Safe Finding Template

~~~json
{
  "findingRef": "SYN-DSR-FINDING-041",
  "requestRef": "SYN-DSR-041",
  "requestType": "ACCESS",
  "failureStage": "RESPONSE_DELIVERY",
  "reasonCode": "WRONG_RECIPIENT_SUSPECTED",
  "classificationCategory": "PERSONAL_CONTACT",
  "impactState": "UNDER_INVESTIGATION",
  "evidenceRef": "SYN-EVID-RESTRICTED-041",
  "policyVersion": "SUBJECT-FLOW-V4",
  "ownerRef": "PRIVACY-OPERATIONS"
}
~~~

Zero emails, passport scans, request bodies, full exports, or contacts. Entirely synthetic illustration.

### 36.3. Not Every Finding Equals a Breach

Lab synthetic failures are engineering defects; delivering a production export to an unintended recipient can be a severe incident. Classify by **actual exposure, sensitivity, recipients, scope, and permissions** rather than rigid rules of thumb.

### 36.4. Balancing Recovery Against Valid Deletions

If a worker over-deletes records, never overwrite production wholesale from old snapshots and silently undo valid deletions/withdrawals. Apply **targeted recovery reconciled against current policies and scoped evidence**.

## 37. End-to-End Matrix for Test Data Subject Flow

| Scenario | Expectation |
| --- | --- |
| `ACCESS` from authenticated Subject A | Scoped export and verified delivery |
| `ACCESS` from unverified anonymous email | Zero account-existence hints |
| A fetches B's `requestRef` | `DENY` |
| A and B share local `orderRef` | Zero reads/deletes/edits on B |
| Client sends `tenantRef=B` | Ignored as authority |
| Client sets `identityVerified=true` | Ignored/rejected |
| Export right after password reset | Step-up/risk review per policy |
| Delegate holds Case X authority | Exports Case X only |
| Expired delegate scope | `DENY` |
| Delegate queries another person's status | `DENY` |
| Identity graph finds two candidates on same phone | `NEEDS_REVIEW`, no auto-pick |
| Prior email now owned by someone else | Rejected as current identity proof |
| Subject owns two valid accounts | Accurate mapping and inventory |
| Guest order without login account | Case-verified identity lookup |
| Duplicate request submission | Idempotent, zero double execution |
| B sends A's `idempotencyKey` | Denied A's state or export |
| Unknown request type | `REVIEW`/validation fail, never default `DELETE` |
| Rights policy unavailable | Never auto-approves |
| `ACCESS` payload sneaks extra fields | Schema/projection rejects |
| `RECTIFY` attempts non-editable field | Reviewed/denied per scope |
| Valid field rectification | Authoritative source and required copies updated |
| Edit hits version conflict | Rejects stale overwrite |
| Pending notification holds stale phone | Re-checks current value/version |
| Search index misses rectification update | Remains pending/fail |
| `DELETE` eligible contact field | Scoped source/derived targets disposed |
| `DELETE affectedRowCount=1` | Insufficient to declare all targets clean |
| `DELETE` hits Subject B by mistake | Security/integrity `FAIL` |
| `DELETE` encounters valid hold | Scoped exception + restricted preservation |
| Blanket hold freezes unrelated rows | Hold-scope test `FAIL` |
| Planner omits OCR on eligible delete | Completeness `FAIL`/`PARTIAL` |
| Search cleared while backup stays pending | Overall `PARTIAL` |
| Vendor delete returns HTTP 202 | `ACK_ONLY`, never `VERIFIED` |
| Duplicate delete event delivered twice | Idempotent results |
| Old `CORRECT` arrives post-`DELETE` | Zero resurrection |
| `RESTRICT` analytics purpose | Analytics queries/exports blocked |
| `RESTRICT` allows lawful evidence preservation | Purpose-granular decision |
| Background BI ignores restriction flag | `FAIL` |
| Unapproved restriction lift | `DENY` |
| Valid `OBJECT` to marketing | Purpose decision + downstream sync |
| Objection leaves security processing intact | Evaluates separate purposes independently |
| `WITHDRAW` analytics consent | Halts future collection/forwarding if applicable |
| Mobile offline flush post-withdrawal | Current purpose policy blocks |
| Stale restore post-withdrawal | Never flips consent back to `GRANTED` |
| Logged re-consent | Fresh version/scope; no silent retroactive use |
| Valid `PORTABILITY` request | Approved machine-readable subset |
| Portability CSV/XLSX leaks B's hidden sheet | `FAIL` |
| Portability export leaks raw JWT | `FAIL` |
| Portability notice emailed to wrong person | Secure delivery `FAIL` |
| `ACCESS` output leaks third-party notes | Redaction/exclusion `FAIL` |
| Export download link lacks authentication | Effective ACL test `FAIL` |
| Expired export link cached publicly on CDN | `FAIL`/target pending |
| Worker times out leaving partial file | Withheld, never delivered as complete |
| Request status IDOR | `DENY` |
| Status endpoint enumeration | Safe generic response |
| Deadline nears/hits per policy | Escalation/notice; zero false closures |
| Cutoff near midnight/leap day | Calendar-aware check |
| Clarification pauses clock per policy | Exact state and evidence |
| Processor lacks `DELETE` API | Manual review state, never fake applied |
| Wrong processor alias mapping | `DENY`/incident finding |
| Spoofed processor callback | Signature/auth check blocks |
| Processor ACKs without evidence | Scoped `PARTIAL`/`UNKNOWN` |
| Undocumented subprocessor holds copy | Inventory/review triggered |
| Mixed-subject CRM thread | Excludes/redacts third-party data |
| PDF visible layer clean while OCR leaks PII | Derived-scan/lineage catch |
| AI vector store retains deleted chunks | Target incomplete |
| Hashed `contactRef` remains linkable | Classification/mapping review |
| Tiny-cell BI aggregate | Inference check |
| Control-plane Kafka message packs raw contact | Minimization `FAIL` |
| Kafka V1 retry arrives post-DELETE V2 | Current decision blocks resurrection |
| DLQ keeps raw event | Copy tracked/disposed |
| Restored DB opens traffic pre-reconciliation | Restore gate `FAIL` |
| Restored DB preserves held evidence safely | Access/restriction checks pass |
| Offboarded test account still pulls exports | Revocation check `FAIL` |
| Audit stores passport scan | Log minimization `FAIL` |
| SIEM label uses customer email | Telemetry privacy `FAIL` |
| CI uses production snapshot | Provenance check `FAIL` |
| Test contact reachable live | Sandbox safety check `FAIL` |
| Worker runs unrestricted as DB superuser | Least-privilege check `FAIL` |
| API nested metadata sneaks raw ID | Input minimization/security `FAIL` |
| Valid JSON shape on wrong subject | Authorization `FAIL` |
| Notice says all done while processor pending | Truthful reporting `FAIL` |
| Source clean while vendor history `UNKNOWN` | Overall `PARTIAL`/`UNKNOWN` |
| Source asset added post-planner release | Inventory coverage review |
| Case closed lacking owner/`evidenceRef` | Governance `FAIL` |
| Sandbox passes while vendor prod API differs | Explicit scope/coverage caveat |
| All-green dashboard hiding `UNKNOWN` targets | Monitoring acceptance `FAIL` |

### 37.1. Given–When–Then: Cross-Tenant Access

~~~text
Given:
  - SYN-PERSON-A and SYN-PERSON-B
  - tenants SYN-A and SYN-B share local orderRef "041"
  - A is authenticated only for SYN-A resources
When:
  - A requests ACCESS for own data
Then:
  - export excludes all B records and identifiers
  - A cannot get B export via requestRef change
  - audit stores safe metadata without raw contact
~~~

### 37.2. Given–When–Then: Retention Exception

~~~text
Given:
  - subject A has an eligible marketing contact record
  - a separate invoice asset has approved preservation requirement
When:
  - DELETE request is approved for eligible targets
Then:
  - contact target is disposed and verified in scope
  - invoice retains restricted access under decisionRef
  - support/export/analytics don't keep using deleted contact
  - response reflects scoped decisions, not universal erasure
~~~

### 37.3. Given–When–Then: Async Vendor and Backup

~~~text
Given:
  - source DB deletion verified
  - vendor returns HTTP 202
  - backup restore verification not completed
When:
  - aggregate workflow state is computed
Then:
  - vendor is ACK/PENDING, not VERIFIED
  - backup is PENDING or UNKNOWN by evidence
  - overall remains PARTIAL
  - deadline/escalation and next owner are tracked
~~~

### 37.4. Given–When–Then: Stale Replay and Correction

~~~text
Given:
  - contact V3 is corrected to V4
  - later approved deletion decision V5 exists
  - a delayed event replays V3 from broker
When:
  - consumer processes the delayed event
Then:
  - it consults authoritative current policy/version
  - does not recreate old contact or undo deletion
  - records idempotent/rejected outcome with safe evidence
~~~

### 37.5. Assert Outcomes by Behavior, Never UI Banners Alone

Clicking "success" in a UI without querying target stores, recipients, caches/indexes, and ledgers misses downstream failures. Rely on **independent target observers, effective access probes, byte inspections, and per-target evidence** in the sandbox.

## 38. Case Study: Data Subject Requests on a Multi-Tenant Delivery Platform

### 38.1. Hypothetical Architecture

~~~text
Customer portal
  -> Identity and request intake
  -> Privacy request orchestrator (Spring Boot)
  -> Account/Order/Shipment databases
  -> File/Object proof-of-delivery store
  -> Outbox/Kafka and retry/DLQ
  -> Search/OCR/AI/RAG
  -> Analytics/BI warehouse
  -> Courier, CRM, notification SaaS
  -> Retention/hold and backup/restore workflow
~~~

Users request **access to delivery data**, **rectification of contact details**, and **deletion of specific subsets upon purpose expiry**. Each constitutes an independent flow rather than one universal delete button.

### 38.2. Synthetic Dataset and Policies

| Asset | `SYN-A` | `SYN-B` | Expected Scope |
| --- | --- | --- | --- |
| Account | `SYN-ACC-A` | `SYN-ACC-B` | Subject-specific |
| Order `localRef` | `041` | `041` | Tenant + resource key |
| Phone marker | `SYN-CONTACT-A` | `SYN-CONTACT-B` | Approved contact routes only |
| Proof PDF | `SYN-PROOF-A` | `SYN-PROOF-B` | Exact subject/version |
| Search record | `SYN-INDEX-A` | `SYN-INDEX-B` | Derived-copy lifecycle |
| Kafka event | `SYN-EVENT-A-V1` | `SYN-EVENT-B-V1` | Current-version guard |
| Courier alias | `SYN-PARTNER-A` | `SYN-PARTNER-B` | Recipient-scoped mapping |
| Invoice | `SYN-INVOICE-A` | `SYN-INVOICE-B` | Hold/retention review |
| SaaS record | `SYN-CRM-A` | `SYN-CRM-B` | Processor callback/verification |
| Backup snapshot | `SYN-SNAPSHOT-V3` | `SYN-SNAPSHOT-V3` | Restore reconciliation |

### 38.3. Flow 1 — ACCESS

1. A authenticates cleanly and opens a new `requestRef`.
2. Verifier confirms A and account binding.
3. Planner locates scoped Account, Order, Proof, and Support assets.
4. Exporter generates **policy-approved JSON/CSV fields**.
5. PDF inspection strips B's records and internal unapproved columns.
6. Download links bind to session/re-verification rules.
7. Browser B fetches A's URL: `DENY`.
8. Responses/audits omit raw export contents.
9. Temporary export files obey scoped lifecycles.
10. Record dispatch and expiry without claiming user read the file.

### 38.4. Flow 2 — RECTIFY

1. A requests updating `contactMarker` A.
2. Policy verifies editable fields and source version.
3. Account source commits V4.
4. Notification/courier caches refresh current mappings.
5. A delayed Kafka V3 notification arrives late.
6. Consumers consult current `dataVersion` and drop stale markers.
7. Search reindexes; SaaS vendor returns ACK pending verification.
8. B's contact stays untouched despite matching `localOrderRef`.
9. Audit records `fieldCategory`/version without raw old/new markers.
10. Status reads `PARTIAL` until vendor confirms effective update.

### 38.5. Flow 3 — DELETE

1. A reaches purpose end on contact/marketing fields.
2. Retention/legal rules mandate keeping invoice evidence under restricted access.
3. Deletion plan spans primary DB, caches, indexes, events/derivatives, CRM/vendors, and backup gates.
4. Workers purge/suppress eligible targets with versioned operations.
5. One target times out post-commit; idempotent retry finishes cleanly.
6. Vendor returns HTTP 202; remains unverified.
7. Stale Kafka V1 replay gets blocked/re-projected under current decisions.
8. Pre-delete backup restores apply the ledger ahead of serving.
9. Case response accurately communicates verified, held, and pending scopes.
10. Refuses to say "all data deleted" while external unknowns linger.

### 38.6. Execution Flow

~~~mermaid
flowchart TD
    A[Verified synthetic subject] --> B[Request type and purpose decision]
    B --> C[Authoritative subject-to-asset graph]
    C --> D[Scoped per-target plan]
    D --> E[(Primary DB)]
    D --> F[Cache and search/OCR]
    D --> G[Outbox, Kafka and DLQ]
    D --> H[CRM/courier processors]
    D --> I[Backup/restore gate]
    J[Retention and hold policy] --> B
    J --> D
    E --> K[Independent verifiers]
    F --> K
    G --> K
    H --> K
    I --> K
    K --> L[Per-target evidence ledger]
    L --> M[Truthful secure response]
~~~

### 38.7. Simulated Acceptance Results

~~~text
IDENTITY_AND_REPRESENTATIVE_VERIFICATION: VERIFIED
ACCESS_EXPORT_TENANT_SCOPE:             VERIFIED
ACCESS_SECURE_DELIVERY:                 VERIFIED
CORRECTION_SOURCE_VERSION:              VERIFIED
CORRECTION_SEARCH_REINDEX:              VERIFIED
DELETION_SOURCE_TARGET:                 VERIFIED
DELETION_REPLAY_GUARD:                  VERIFIED
INVOICE_HOLD_SCOPE:                     VERIFIED_EXCEPTION
VENDOR_CRM_DISPOSITION:                 ACK_ONLY
BACKUP_RESTORE_RECONCILIATION:           PENDING
OLD_ANALYTICS_EXPORT:                   UNKNOWN
OVERALL:                                PARTIAL
~~~

This represents **simulated output**, not facts about a real deployment. Even with backend targets `VERIFIED`, **overall remains `PARTIAL`** whenever vendors or copies lack evidence.

### 38.8. Practice Questions

1. Why does an `ACCESS` export sent to the right email still FAIL if it leaks Tenant B records?
2. What risks stem from excessive identity verification?
3. How do erasure and processing restriction requests differ?
4. Why do legal holds prohibit unrelated processing reuse?
5. When should source corrections annotate rather than rewrite historical proofs?
6. How do you distinguish multi-account individuals from two people sharing a phone number?
7. Why is `deleted=true` insufficient across 10 targets?
8. What safeguards must wrap retries after a vendor HTTP timeout?
9. What must be verified across OCR/vector stores after deleting a PDF?
10. Why do tokenized IDs often stay inside request scope?
11. When must delegated representative authority be re-evaluated?
12. Across which file formats must export bytes be verified?
13. How do you report status when primary DB is clean yet vendor backup is `UNKNOWN`?
14. How can stale Kafka events resurrect phone numbers?
15. From which rules must request deadlines derive?
16. When is `CLOSED_WITH_LIMITATIONS` accurate instead of `VERIFIED`?
17. What unaddressed exposure can a "100% tickets closed" dashboard hide?
18. Should data subject control events carry raw identity proofs?

## 39. Test Data Subject Flow Checklist

- **Metadata:** Module/service and topic scope applied accurately.
- **Applicable rules:** Legal/contract/policy refs owned explicitly; zero invented rights/deadlines.
- **Request types:** `ACCESS`/`RECTIFY`/`DELETE`/`RESTRICT`/`OBJECT`/`WITHDRAW`/`PORTABILITY` covered per applicability.
- **Identity:** Risk-proportional verification without excess doc collection.
- **Representatives:** Delegation scoped, time-bound, and revocable.
- **Enumeration:** Anonymous intake avoids revealing account existence.
- **Tenancy:** Actor/subject/resource bindings resolved from trusted sources.
- **Collisions:** Synthetic A/B share local IDs to test tenant boundaries.
- **Inventory:** Covers source, derived, caches, brokers, vendors, and backups.
- **Lineage:** Covers OCR/PDF, search, AI/vectors, BI, support tickets, and onward transfers.
- **Purposes:** Per-operation and per-category decisions rather than global privileges.
- **Field/row scope:** Zero default `SELECT *` or full-entity exports.
- **Data minimization:** Intake and request proof attachments keep minimal fields.
- **Classification:** Unknown/Restricted tags and mismatches routed for review.
- **Access/exports:** File bytes verified across JSON/CSV/PDF alongside recipient ACLs and expiry.
- **Rectification:** Editable fields verified alongside versioning, caches, and vendor syncs.
- **Deletion:** Per-target dispositions without false universal-deletion claims.
- **Restriction:** Purpose/action enforcement separated from sensitivity labels.
- **Objections/withdrawals:** Authoritative consent/purpose stores and queued jobs checked.
- **Portability:** Scoped machine-readable outputs and secure delivery verified if applicable.
- **Retention:** Approved holds/exceptions enforced cleanly with accurate partial disposition.
- **Identity graph:** Multiple accounts, shared contacts, and ambiguities handled safely.
- **Third parties:** Processor roles, callbacks, subprocessor copies, and ACK limits tracked.
- **Messaging:** Authenticated consumers, minimal payloads, and idempotency enforced.
- **Concurrency:** Overlapping deletes/edits guarded by expected versions.
- **Replays:** Stale events blocked from resurrecting restricted/deleted records.
- **Restores:** Current decisions reapplied prior to opening traffic.
- **Audits:** Zero raw ID proofs, phones, exports, or JWTs in logs/metrics.
- **Deadlines:** Policy-derived clocks using injected time sources with clear escalation.
- **Responses:** Verified recipients, secure channels, truthful partial disclosures.
- **Evidence:** `REQUESTED`/`APPLIED`/`VERIFIED`/`EXCEPTION`/`PARTIAL`/`UNKNOWN` kept distinct.
- **Test data:** Purely synthetic; zero production PII, credentials, or live contacts.
- **Negative tests:** Wrong tenants, forgeries, IDOR, stale delegates, leaked URLs.
- **CI:** Schema, policy, processor, and SDK updates trigger regressions.
- **Operational faults:** Timeouts, backpressure, retries, and safe rollbacks tested.
- **Coverage:** Missing targets/unknown vendors never roll up as `PASS`.
- **Incidents:** Assigned owners, containment, restricted evidence, and safe recovery.
- **Closure:** Scoped rights, limits, and residual risks documented transparently.

## 40. Summary

**Test data subject flow** validates the end-to-end handling of individual data requests rather than isolated delete or export endpoints. Systems must demonstrate **the right subject, applicable rights and criteria, exact data/tenant/field bounds, per-target decisions, accurate execution, independent verification, and secure delivery**. Each right yields distinct semantics—access, correction, deletion, restriction, objection, withdrawal, and portability cannot collapse into one generic "manage data" API.

An effective pipeline follows **approved rights/policy and data classification → minimal identity/delegation verification → subject resolution and lineage discovery → per-field/record/purpose/retention decisions → versioned per-target execution → independent verification covering processors and copies → truthful secure responses → minimal audits/monitoring → lifecycle reconciliation across retries, replays, and restores**. Test suites rely on **multi-tenant synthetic fixtures with collisions**, checking happy paths, faults, concurrency, holds, corrections, and third-party dependencies.

Accepting a request, finishing a worker job, receiving a vendor HTTP 202, or clearing one primary row **never proves cross-system completion**. Wherever targets remain unclear, vendors offer ACKs only, restores lack reconciliation, or copies stay unverified, mark **`PENDING`, `PARTIAL`, or `UNKNOWN`** with explicit owners and evidence rather than issuing blanket completion claims. This discipline ensures classification, minimization, masking, access controls, retention, and deletion hold coherently throughout the data lifecycle.
