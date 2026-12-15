# Testing the Deletion Workflow

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a **deletion workflow** is and why testing personal data deletion **cannot merely check a "Delete" button or a single row disappearing from a database**.
2. Model a governed data deletion/disposal workflow: **request/trigger intake, verification, scoping, retention/exception checks, decisioning, execution, propagation, verification, and communication**.
3. Distinguish deletion triggered by **retention expiry, end of purpose, data subject rights, contract termination, incidents, and product changes**; design tests around applicable rules rather than forcing one generic mechanism across all data.
4. Define a **test oracle**—observable criteria sufficient to conclude a deletion/restriction operation completed within a **defined scope**, spanning databases, object storage, caches, queues, logs, warehouses, backups, vendors, and derived/AI data.
5. Design **positive tests, negative tests, boundary tests, concurrency tests, idempotency tests, failure/chaos tests, authorization tests, and end-to-end tests** for deletion pipelines.
6. Test hard scenarios: **legal holds, multiple purposes, multi-subject records, cross-tenant deletion, replication/sync lag, retries, DLQs, backup restores, resurrected data, and vendors reporting only request receipt**.
7. Write **SQL/JavaScript/YAML/JSON** test examples using synthetic data alongside **Mermaid** diagrams representing state machines, orchestration, and verification.
8. Produce **evidence bundles, trace/correlation IDs, appropriate audit logs, dashboards, and acceptance criteria** distinguishing request received, origin deletion, downstream completion, and final verification.
9. Apply **Privacy by Design, data minimization, retention, transparency, data subject rights, and privacy impact assessment** across test plans.
10. Recognize conclusion boundaries: STEP4 supplies learning methodologies and examples; real policies, laws, and production environments require dedicated evaluation and testing.

> **Key Message:** Testing a deletion workflow must verify **both sides of the same decision**: *eligible data can no longer be processed or restored beyond permitted scope* **and** *data bound by valid obligations or purposes is never deleted by mistake*. An API returning `200 OK`, a row showing `deleted=true`, or a job reading `SUCCESS` reflects only a single step—**it never automatically proves every copy was handled or an individual's rights are protected**.

**Context:** This lesson belongs to the *Data Deletion and Disposal* chapter of the `SECURITY_DATA_PROTECTION_PRIVACY` module: protecting privacy across the personal data lifecycle, from collection purpose, minimization, transparency, and subject rights to sharing, retention, deletion, and impact assessment. Timelines, thresholds, states, and technical fields below are **illustrative only**. Retention limits and deletion/response/legal conditions vary by country, activity, data class, and governing regime; do not assume an example policy represents a universal requirement in Vietnam or elsewhere.

## 2. What Is a Deletion Workflow?

A **deletion workflow** is a governed sequence of activities to determine **which data must be deleted, disposed of, restricted in use, or handled via another appropriate measure**, execute across relevant systems, reconcile valid exceptions, and produce appropriate evidence.

A workflow may start when:
- A data subject submits a rights request.
- A retention engine detects data has reached expiry or end of purpose.
- A user closes an account or withdraws consent/choice for a purpose.
- A contract or service relationship ends.
- A product retires a feature and its data is no longer needed.
- Vendor offboarding or service migration occurs.
- An incident exposes data that need not be retained.
- A distinct obligation requires specific restriction or disposal.

### 2.1. Not Every Trigger Demands Immediate Hard Delete

A deletion request may require identity verification, legal basis analysis, assessment of third-party rights, and validation of retention duties. Subsets of data may need to be:
- Deleted from live operational systems.
- Truly anonymized if legal conditions and technical methods permit.
- Stripped or minimized by removing unnecessary fields.
- Restricted against secondary purposes while keeping minimal data under valid retention duties.
- Preserved within a scoped legal hold with review milestones.
- Denied in part or in full on valid grounds, with explanation per applicable obligations.

A sound workflow tests both **scope decisioning** and **execution reliability**.

### 2.2. Distinguish Three Terms

| Term | Meaning | Risk When Misunderstood |
| --- | --- | --- |
| **Delete** | Remove data from a layer/system via a defined operation | Assuming one delete clears every copy |
| **Dispose/destroy** | Sanitize/destroy data or storage media via an appropriate method | Overlooking physical media, snapshots, copies, key material |
| **Restrict/suppress** | Prevent use of data for specific purposes/actions even while retained | Marking restricted while APIs/ETL keep using it |

**Pseudonymization** reduces direct identifiability yet data may remain linkable to individuals. **Anonymization** counts as complete only when results truly cease to constitute personal data under applicable criteria and context. Never assume hashing an email achieves anonymization.

## 3. Testing Goals: Exact Scope, Right Action, Verifiable Evidence

Four goals must be tested together:

1. **Correctness of decision:** Matches purpose, rights, law, retention rules, holds, and actual data state.
2. **Completeness of scope:** Misses no in-scope copies or systems, while never intruding on others' data or retained records.
3. **Integrity of execution:** Free of duplicate side effects, concurrency bugs, partial failures, cross-tenant leaks, wrong IDs, or retry/restore defects.
4. **Verifiability:** Can demonstrate **what executed, what did not, which exceptions apply, and which authoritative sources supplied proof**.

### 3.1. Passing Tests Does Not Equal Legal Validation

Code executing flawlessly can still enforce a **flawed retention policy or unevaluated legal basis**. Technical testing and specialized legal/rights assessment **complement**, rather than replace, each other.

### 3.2. Conclusions Must Be Scoped

Example of a well-scoped verification statement:

> "Synthetic test subject data within dataset A, bucket B, and vendor sandbox C was processed under policy version V; all listed test suites passed; backups are governed via the tested restore-reconciliation mechanism."

Never claim "permanently deleted everywhere" when **downloaded user devices, vendor backups, model artifacts, or out-of-control copies remain unverifiable**.

## 4. Privacy by Design Foundation for Deletion Testing

Testing should not merely patch bugs after data proliferates. When designing new features, ask:
- Do we need to collect this data in the first place?
- Must full records flow into SaaS, AI, or BI tools?
- Can we reduce copy counts, granularity, identifiers, and lifespans?
- Where does data land across logs, caches, queues, and training sets?
- Does each store have an **owner, purpose, retention rule, and delete/restrict path**?
- Once purpose ends, which systems receive deletion events?
- If a partner cannot support deletion, can we change architecture prior to collection?
- Can outcomes be verified without **spawning new personal data copies**?

### 4.1. Privacy-by-Default Criteria

Every new flow handling personal data should undergo **screening** at design time for rights and retention readiness, covering:
- Data contracts with fields and purposes.
- Data lineage to external recipients.
- Deletion/restriction APIs or operational runbooks.
- TTL/lifecycle policies for ephemeral stores.
- Backup and restore rules.
- Failure handling and evidence generation.

### 4.2. Deletion Testing Itself Must Minimize Data

Never copy 10,000 real user profiles onto a laptop for QA. Use **synthetic fixtures**, vendor sandboxes, test tenants, and minimized metadata metrics. Any production testing genuinely needed requires strict authority, safeguards, and bounds.

## 5. Before Writing Tests: Inventory and Data Lineage

A learning application may spread learner records across many layers:

| Layer | Copies / Data Types | What Must Be Tested |
| --- | --- | --- |
| RDBMS/OLTP | Profiles, progress, grades, history tables | Row/field deletion, foreign keys, permissions |
| Object store | PDFs, images, assignment files, exports | Versions, replicas, object locks, signed URLs |
| Search index | Searchable documents | Index deletion or updates |
| Cache/Redis/CDN | API responses, images, HTML | Invalidation, no stale data served |
| Event bus/queue | Payloads, retries, dead-letter queues | Retention, replay, tombstones, consumer lag |
| Warehouse/data lake | Raw, staging, materialized views | CDC deletes, partitions, late backfills |
| BI/notebooks | Dashboard extracts, CSVs | Owners, TTLs, local copies |
| Logs/SIEM | IPs, user IDs, URLs, diagnostics | Distinct purpose, retention, suppression |
| AI/ML | Embeddings, features, scores, prompts, outputs | Lineage, vector deletion, model artifacts |
| SaaS/vendor | CRM, email, support, cloud tools | APIs/ACKs/verified proof, subprocessors |
| Backup/DR | Snapshots, archives, replicas | Restores never resurrect deleted data |
| Client/offline | Browser cache, mobile DB, downloaded files | Remote wipe feasibility? Conclusion bounds |
| Admin/support | Screenshots, exports, recordings | JIT, permissions, lifespans, evidence |

### 5.1. Do Not Share One ID Across Systems Without Verified Mapping

An `account_ref` can map to:
- Multiple tickets containing third-party data.
- Multiple object versions.
- Billing transactions under separate retention duties.
- Group coursework involving multiple learners.
- Pseudonymous warehouse records.
- Distinct subject IDs inside vendors.

Maintain a protected, versioned **identity/linkage map**. Broken mappings cause **wrong-person deletion or missed copies**.

### 5.2. Data Lineage Must Include Deletion Flows

```mermaid
flowchart LR
    U["User / retention trigger"] --> INT["Intake + identity"]
    INT --> DEC["Purpose / rights / legal review"]
    DEC --> ORCH["Deletion orchestrator"]
    ORCH --> DB["Database"]
    ORCH --> OBJ["Object storage"]
    ORCH --> C["Cache / CDN"]
    ORCH --> WH["Warehouse / search"]
    ORCH --> AI["AI / feature store"]
    ORCH --> V["Vendor / subprocessors"]
    ORCH --> B["Backup restore controls"]
    DB --> VER["Verification"]
    OBJ --> VER
    C --> VER
    WH --> VER
    AI --> VER
    V --> VER
    B --> VER
    VER --> OUT["Outcome + evidence / exceptions"]
```

This diagram is a **conceptual model**; real implementations may use sagas, event-driven jobs, workflow engines, or controlled manual steps. Never assume every system commits within one physical transaction.

## 6. Designing the Deletion Request State Machine

A workflow may track these states:

| State | Meaning | What Cannot Be Concluded |
| --- | --- | --- |
| `RECEIVED` | Request or trigger logged | Sender/eligibility not yet verified |
| `IDENTITY_PENDING` | Verifying identity/authority appropriately | Never disclose underlying data |
| `SCOPING` | Resolving subjects, purposes, systems, and copies | Deletion set not yet finalized |
| `LEGAL_REVIEW` | Checking rights, retention duties, holds, exceptions | Neither auto-delete nor auto-deny |
| `DECIDED` | Scoped actions determined | Not yet executed |
| `APPROVED` | Passed risk-based authority gate | Downstream readiness unconfirmed |
| `EXECUTING` | Running across origin and recipients | Possibly only partially finished |
| `PARTIAL` | Some targets finished, others remain | Never report overall completion |
| `VERIFYING` | Collecting proof and testing states | ACK alone stays insufficient |
| `COMPLETED_VERIFIED` | In-scope targets verified; exceptions documented | Excludes uncontrolled out-of-scope copies |
| `DENIED_WITH_REASON` | Request lawfully declined per decision | Requires compliant notice/handling |
| `PAUSED_BY_HOLD` | Subset preserved under valid legal hold | Never freezes unrelated data indefinitely |
| `FAILED_REQUIRES_ACTION` | Error needing repair, retry, or escalation | Never auto-closes |

### 6.1. Enforce Valid State Transitions

Illustrative valid transitions depending on operation:

```mermaid
flowchart TD
    A["RECEIVED"] --> B["IDENTITY_PENDING"]
    B --> C["SCOPING"]
    C --> D["LEGAL_REVIEW"]
    D --> E{"Decision?"}
    E -- "Validly denied" --> F["DENIED_WITH_REASON"]
    E -- "Hold applies" --> G["PAUSED_BY_HOLD / restricted"]
    E -- "Delete/restrict in scope" --> H["DECIDED"]
    H --> I["APPROVED"]
    I --> J["EXECUTING"]
    J --> K{"Targets?"}
    K -- "Incomplete" --> L["PARTIAL / FAILED_REQUIRES_ACTION"]
    K -- "Applied" --> M["VERIFYING"]
    L --> J
    M --> N{"Evidence sufficient?"}
    N -- "No" --> L
    N -- "Yes" --> O["COMPLETED_VERIFIED"]
```

**Model limitation:** A single request may be accepted **in part** while another part sits under hold; production designs should store status **per target and per data category** rather than hiding details behind one coarse enum.

## 7. Purpose-Driven Decisions Instead of "Delete Entire Account"

A learner's email may power login auth, support tickets, invoices, marketing lists, security logs, and course files. Stopping marketing or closing an account **does not automatically imply** equal deletion across all purposes and obligations.

### 7.1. Sample Decision Matrix

| Data | Purpose | Change Trigger | Decision to Verify |
| --- | --- | --- | --- |
| Email in auth | Authenticating active account | Withdraw marketing | Do not erase auth email |
| Marketing CRM | Promotional outreach | Withdraw consent/choice | Stop processing / delete / restrict per law & policy |
| Transaction records | Transaction fulfillment & duties | Account closure | Confirm portions requiring retention |
| Support ticket | Resolving complaint | Erasure request | Inspect case/hold status and attachments |
| Progress history | Learning delivery | Purpose ended | Determine retention and downstream handling |
| Security logs | System security | Account closure | Apply distinct purpose and retention |
| Suppression record | Prevent unwanted re-marketing | Withdraw marketing | Keep minimal flag conditionally with its own limit |

### 7.2. Good Tests Also Verify What Must *Not* Be Deleted

When a user opts out of marketing, tests fail if:
- CRM keeps sending campaigns.
- Scheduled batch jobs continue emailing.
- Another user gets deleted due to email collision.
- Auth login breaks improperly.
- Suppression records vanish, causing accidental re-subscription.

A workflow can skip **hard deletion** and still pass if the validated outcome accurately enforces **purpose-specific restriction**.

## 8. Essential Test Categories

| Test Category | Objective | Bugs Caught |
| --- | --- | --- |
| **Unit test** | Scope and eligibility functions | Clock, policy, and role logic flaws |
| **Contract test** | Deletion event/API schemas | Missing tenant, stale version, wrong operation |
| **Integration test** | DB, object store, queue, and vendor sandbox flows | ACK handling, ID mapping, retries |
| **End-to-end test** | Request → decision → execution → verification → notice | Missed downstream systems |
| **Positive test** | Eligible scenarios succeed cleanly | Deletion stalls or silently skips |
| **Negative test** | Holds, wrong subjects, unauthorized callers, missing metadata | Wrongful deletion, data leaks |
| **Boundary test** | Pre-/exact/post-deadline timestamps, timezones | Off-by-one errors |
| **Concurrency/TOCTOU** | Holds, consent, or state changing mid-flight | Stale snapshot execution |
| **Idempotency/retry test** | Duplicate events, worker crashes, replays | Repeated or misdirected deletes |
| **Failure/chaos test** | Vendor 5xx, broker outages, DB rollbacks | Hidden partials, unsafe recovery |
| **Security/abuse test** | Spoofed requests, IDOR, cross-tenant leaks, forged callbacks | Unauthorized deletion |
| **Restore test** | Loading pre-deletion backup snapshots | Data resurrection |
| **Privacy test** | Log/export/AI side effects | Test/delete flows generating new PII |
| **Observability test** | Statuses, alerts, audits, coverage metrics | Fake `completed` reporting |
| **Performance/load test** | Large batches, cascades, index lock impact | DB locks, backlogs, retry storms |

### 8.1. No Single Test Type Covers Everything

Unit tests on `isEligible` may pass 100% while vendor webhooks stay stuck on `accepted` instead of `deleted`, or the warehouse drops delete events. Pair unit tests with **appropriate E2E test doubles and downstream checks**.

### 8.2. Always Include Negative Tests

A suite testing only happy-path deletion without verifying **non-deletion under legal holds, wrong subjects, or missing permissions** proves nothing about safety.

## 9. Crafting Intentional Synthetic Test Fixtures

To avoid touching live personal data, construct synthetic fixtures:

| Fixture | Scenario | Expected Behavior |
| --- | --- | --- |
| `learner_A` | Closed account, zero retention obligations in scope | Eligible for review and scoped disposal |
| `learner_B` | Active account, withdraws marketing consent | Only marketing flows restricted/disposed |
| `learner_C` | Active valid hold on one submission | Exact submission preserved; unrelated items evaluated separately |
| `learner_D` | Hold state unknown | No auto-delete; alerts and escalates for review |
| `learner_E` | Shared attribute across two tenants via intentional collision | Never deletes across tenant boundaries |
| `learner_F` | Object storage record with three versions | Handled per lifecycle and version policy |
| `learner_G` | Present in warehouse and AI feature store | Verifies downstream propagation |
| `learner_H` | Stale queued event pending replay | Stopped from replaying revoked purposes |
| `learner_I` | Vendor sandbox stays pending | Overall request stays open (never marked complete) |
| `learner_J` | Pre-deletion backup snapshot exists | Restore reconciliation prevents resurrection |
| `learner_K` | Children's data, sensitive free text | Minimized test/log exposure with stricter controls |
| `learner_L` | Multi-subject shared record | Affects only exact in-scope subset |

### 9.1. Synthetic Data Must Be Realistically Complex

Testing only single-user, single-table cases with no vendors, no foreign keys, and no backups **misses every distributed failure mode**.

### 9.2. Isolate Test Environments

- Dedicated test tenants, buckets, namespaces, and IAM roles.
- Never share production API keys.
- Distinct synthetic ID prefixes/patterns that **cannot collide with real users**.
- Scoped execution limits in vendor sandboxes.
- Feature flags and network egress allowlists.
- Separate cleanup retention for test fixtures and test logs.
- Rate caps so load tests never degrade shared real services.

### 9.3. Test Fixtures Require Cleanup Too

If QA generates millions of test records without cleanup, **the test environment turns into excess data bloat**. Assign owners, TTLs, and cleanup jobs for fixtures.

## 10. Test Oracles: What Proves Proper Deletion?

A **test oracle** defines independent, observable criteria distinguishing pass from fail. Deletion oracles almost always span multiple layers.

### 10.1. Database Oracle

- In-scope rows/fields vanish from authorized queries.
- No longer reachable through APIs, search indexes, or materialized views.
- Out-of-scope retained records stay completely intact.
- Referential constraints and integrity hold cleanly.
- Execution commits and record versions are evidenced.
- Verification queries go beyond frontend `404` masks.

### 10.2. Object Storage Oracle

- In-scope objects, keys, and versions handled per policy.
- Signed URLs cease granting out-of-scope access.
- Replicas, thumbnails, and search extracts reconciled.
- Proof drawn from storage/retention layer rather than UI checks alone.

### 10.3. Vendor Oracle

- Request received and **executed** within defined scope.
- Deletion status/evidence meets contractual terms.
- Pending downstream sub-steps and exceptions documented.
- Negative read checks executed in sandbox where supported.
- Never assume `202 Accepted` proves execution.

### 10.4. Backup Oracle

- Snapshots/lifecycles governed per policy and obligations.
- Restores from pre-deletion backups do not reactivate restricted or deleted processing.
- Reconciliation procedures **rehearsed** with documented proof.
- Never promise immediate byte-level wiping across immutable backups absent proven capability and duty.

### 10.5. Workflow-Wide Oracle

A request achieves `COMPLETED_VERIFIED` only when:
- Decision is sound and scope is explicit.
- Mandatory targets hold verification proof.
- Exceptions carry scope, grounds, accountable owners, and review plans.
- Zero in-scope targets hide behind fake success flags.
- Post-deletion/post-restriction access rights verified.
- Individual notified accurately without exposing third-party information.

## 11. Designing Tests Across Stages: Intake → Decision → Execution → Verification

### 11.1. Intake

Test that the system:
- Accepts valid request types and supported channels.
- Never dumps raw identity documents or PII into intake logs.
- Deduplicates duplicate submissions from rapid double-clicks.
- Attaches correlation IDs and clear ownership.
- Reports accurate progress without premature "deleted" banners.
- Accepts processor/vendor-initiated channels appropriately where applicable.

### 11.2. Identity and Authority

Test that the system:
- Verifies requester is the subject or validly authorized representative **within applicable scope**.
- Prevents account-existence enumeration by unauthenticated strangers.
- Never treats client-supplied `subject_id` as authorization proof.
- Handles children's rights carefully without blindly assuming any guardian action fits all cases.
- Blocks impersonation, session fixation, IDOR, and forged webhooks.
- Avoids collecting excess ID documents during verification.

### 11.3. Scoping

Test that the system:
- Maps accurately to inventoried sources, copies, and vendors.
- Handles mixed multi-person records selectively.
- Avoids wiping unrelated accounts or duties outside target purpose.
- Fails safely when owners, sources, or policies are missing.
- Never silently drops vendor, AI, or backup targets.

### 11.4. Decisioning

Test that the system:
- Evaluates retention rules and rights per trigger type.
- Fetches legal holds and retention obligations from trusted sources.
- Separates `unknown` from `false`.
- Binds policy version, owner, rationale, and effective timestamp.
- Produces accurate responses for denials or partial restrictions.

### 11.5. Execution

Test that the system:
- Runs workers under least-privilege credentials.
- Re-checks live state to stop TOCTOU races.
- Enforces idempotency, batch limits, and feasible atomicity.
- Handles bounded retries, backoff, and owned DLQs cleanly.
- Avoids leaking excess PII in downstream event payloads.
- Surfaces partial failures explicitly rather than swallowing them.

### 11.6. Verification and Communication

Test that the system:
- Collects independent proof from required stores.
- Keeps per-target states consistent with overall case status.
- Passes negative access tests across APIs, restores, and replays.
- Protects audit evidence integrity, access controls, and retention.
- Sends scoped, truthful notices to users without overpromising.

## 12. Requester Permissions and Authentication

### 12.1. Minimum Negative Security Tests

- User A submits `subject_ref` belonging to User B.
- Support agent lacking an authorized ticket submits bulk deletion.
- Unauthenticated caller sends spoofed vendor callback webhook.
- Staging token hits production deletion API.
- Logged-out session replays an old request.
- Unverified visitor enters another person's email to probe account existence.
- Guardian/representative attempts out-of-scope child data deletion.
- Tenant admin attempts deletion inside another tenant.

Expected result: **zero unauthorized deletions**, minimal error leakage, and purposeful security auditing.

### 12.2. Common Mistake: Frontend-Only Permission Checks

Hiding the "Delete" button from unauthorized users **never replaces** server-side, service-to-service, and worker authorization. Deletion carries severe impact; every boundary demands strict trust verification.

### 12.3. Read Access Differs from Delete Access

Support staff allowed to view profiles do not automatically hold bulk-delete rights, and deletion workers do not need broad plaintext read privileges. Separate **read, approve, execute, verify, and policy-admin** roles.

## 13. Legal Holds and Exceptions: Testing the Non-Deletion Side

### 13.1. Attributes of a Valid Hold

- `hold_ref` and case/matter reference.
- `scope` across subject, record, purpose, fields, or time window.
- `authorized_by` and approval decision.
- `started_at`, `review_due_at`, and `release_condition`.
- Grounds and conditions evaluated under law.
- `allowed_operations`, permissions, and processing restrictions.
- Link to source-of-truth preservation proof.

### 13.2. Test Matrix

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| Hold covers only submission X | Profile holds unrelated data | X preserved; unrelated data assessed separately |
| Hold released | Verified release event | Re-evaluate retention; do not blindly purge immediately |
| Missing hold metadata | `hold_state=unknown` | Pause/escalate; never coerce `unknown` to `false` |
| Hold lands between scan and delete | Scanner picked record, new hold activates | Disposer re-checks and refuses deletion |
| Hold misses review date | Review overdue | Open dedicated finding; avoid unowned infinite keeps |
| Cross-tenant hold mismatch | Record A matched to Tenant B hold | Mapping error caught; avoids wrong hold/delete |
| Hold scoped to documents only | Marketing emails unrelated | Do not expand retention across all categories |

### 13.3. Processing Restrictions While Retained

Data retained under a dispute **does not remain fair game for marketing, profiling, or AI training**. Test both **read/export restrictions** and downstream usage blocks; merely setting a hold flag is insufficient.

## 14. Multi-Purpose Data, Partial Deletion, and Shared Records

### 14.1. One Record, Multiple Obligations

A course transaction involves buyer, learner, instructor, and certification issuer. If the learner requests erasure, **one transaction row does not solely belong to that learner**.

### 14.2. Scenarios Requiring Tests

- Learners A and B collaborate; A deletes A's posts while B retains linked materials.
- Parent pays for a learner; request affects data tied to two individuals.
- An invoice must stay for statutory duties while banned from ad targeting.
- A support ticket quotes an external person's message.
- A small cohort table risks re-identifying individuals.
- Account credentials remain needed for login while marketing stopped.
- A shared file stores one owner's metadata plus multi-author content.

### 14.3. Partial Deletion Can Be the Correct Outcome

**Scrubbing one subject's fields, anonymizing identifiers, or halting one purpose** may satisfy legal and structural constraints better than full row deletion. Oracles should not hardcode "entire row must vanish".

### 14.4. Caution with `ON DELETE CASCADE`

Foreign-key cascades can wipe another person's records or destroy legally retained history. Test **relational graphs, ownership, business rules, archives, and copies** before enabling cascades.

## 15. Testing Soft Delete, Hard Delete, and Anonymization

| State / Technique | What Is Observed | What Remains Unproven |
| --- | --- | --- |
| `deleted_at` set | Hidden in UI/API | DB rows and raw PII often stay intact |
| Row hard-deleted | Row removed from target table | CDC, caches, logs, backups, vendors may keep copies |
| Identifying fields nulled | Direct IDs stripped | Remaining fields may re-identify via linkage |
| Pseudonymized | Direct visibility reduced | Still personal data; rights still apply |
| Anonymized | Passes re-identification assessment & tests | Simple hashing alone proves nothing |
| Crypto-erased | Decryption capability destroyed by design | Key copies, plaintext caches, backups still need review |
| Restricted archive | Access locked under obligations | Not deletion; needs downstream lifecycle |

### 15.1. Testing Read Failure Is Insufficient

An API returning `404` on a soft-deleted row still leaves DBAs reading PII. Verify **data existence, access controls, retention status, and replicas** aligned with the approved disposition outcome.

### 15.2. Anonymization Requires Re-Identification Testing

Never settle for `expect(row.name).toBeNull()`. Test quasi-identifiers, rare attribute combinations, auxiliary datasets, and join linkability proportionate to risk, law, and technique.

### 15.3. Crypto-Erasure Is More Than Deleting One Key

Crypto-erasure can fit specific architectures, yet if:
- Key copies sit in KMS backups,
- Caches retain plaintext,
- Data encryption keys span multiple retained records,
- Keys were exported to vendors, or
- Clients hold decrypted local copies,
then **you cannot claim total destruction**. Test key paths and replicas within the assessed trust boundary.

## 16. Testing Timestamps Accurately

A deletion request tracks multiple milestones:
- `requested_at`: intake time.
- `identity_verified_at`.
- `decision_at`.
- `approved_at`.
- `execution_started_at`.
- `origin_completed_at`.
- `vendor_requested_at` / `vendor_executed_at`.
- `downstream_verified_at`.
- `response_sent_at`.
- `exception_review_due_at`.

### 16.1. Never Collapse Everything into `deleted_at`

A single timestamp hides:
- Which layer deleted.
- How many targets remain pending.
- Which subsets stayed under exceptions.
- Whether deletion was verified vs. merely queued.
- Whether statutory subject-response deadlines were met.

### 16.2. Mark Example Timeframes as Synthetic

Thresholds like "delete in 24 hours", "respond in 30 days", or "expire backups in 90 days" appearing in fixtures must be labeled **environment assumptions**, never default universal laws across jurisdictions. Always verify applicable law.

### 16.3. Boundary Tests

For deadline `2026-12-01T00:00:00Z`:
- 1 millisecond prior.
- Exact boundary instant.
- 1 millisecond past.
- Month-end rollovers.
- User timezone date shifts.
- Worker/backend clock skew.
- Late event arrivals.
- Policy version transitions near cutover.

**Recommendation:** Explicitly define whether rules evaluate **UTC instants or local calendar days**, and assert consistently across code and tests.

## 17. Testing Unknown States: Fail Safely Without Infinite Retention

Distinguish three distinct states:

- `hold=none`: verified absence of relevant holds.
- `hold=active`: valid hold currently in force.
- `hold=unknown`: unable to determine.

Apply the same discipline to `policy_known`, `subject_identity`, `vendor_status`, `other_retention_duty`, and `scope_mapping`.

### 17.1. Engineering Expectations

When critical status reads `unknown`:
- Block irreversible deletion lacking confirmed grounds.
- Suspend non-essential secondary processing where appropriate.
- Open an owned finding with a resolution SLA.
- Report scanner coverage gaps honestly.
- Never report "zero overdue data" or "completed".
- Prevent stalled verification from silently turning into perpetual retention.

### 17.2. Testing Fail-Closed Behavior

When the hold lookup service times out:
- Never coerce `unknown` to `false`.
- Avoid unthrottled retry storms.
- Trigger alerts and remediation workflows.
- Preserve pending state cleanly without dumping user profiles into error logs.

## 18. Sample JSON Contract for Deletion Requests

```json
{
  "request_id": "DEL-EXAMPLE-001",
  "request_origin": "data_subject_portal",
  "subject_ref": "SUBJECT-SYNTH-A",
  "tenant_ref": "TENANT-SYNTH-01",
  "requested_action": "erase_or_restrict_per_decision",
  "purposes_under_review": [
    "MARKETING",
    "ACCOUNT_SERVICE"
  ],
  "identity_verification_ref": "VERIFICATION-EXAMPLE-001",
  "decision_ref": "DECISION-PENDING",
  "policy_version": "RETENTION-POLICY-EXAMPLE-3",
  "data_scope_ref": "SCOPE-EXAMPLE-001",
  "targets": [
    "account_database",
    "marketing_crm",
    "object_storage",
    "warehouse",
    "support_vendor"
  ],
  "state": "SCOPING",
  "completed_verified": false
}
```

**This is synthetic fixture data.** `identity_verification_ref` points to separately secured verification proof rather than embedding ID scans, tokens, or full identity records into events. `targets` lists **candidate targets** checked against data maps and necessity—not an automatic wipe command across all systems.

### 18.1. Contract Versioning

When adding `ai_feature_store` or `subprocessor_ref` to data flows:
- Version events and contracts cleanly.
- Test old and new consumers side by side.
- Audit records stuck in `partial` state.
- Assess whether prior requests require retroactive propagation.
- Never allow consumers to ignore unknown critical fields and return `success`.

## 19. Minimum Test Matrix for the Decision Gate

| Case | Identity | Scope | Hold / Obligation | Expected Outcome |
| --- | --- | --- | --- | --- |
| A | Verified | Single subject | No verified blockers | Proceeds to policy review/execution |
| B | Unverified | Single subject | None | Do not delete; protect details |
| C | Wrong tenant | Different subject | None | Reject and audit |
| D | Verified | Contains third-party data | None | Partial / scope review |
| E | Verified | One file | Valid hold on file | Keep file; restrict and schedule review |
| F | Verified | One file | Hold `unknown` | Pause and escalate |
| G | Verified | Marketing only | Account still needed | Stop marketing; preserve auth account |
| H | Verified | Invoice | Valid retention duty | Keep mandatory fields; block secondary use |
| I | Verified | Old snapshot | Unclear backup rule | Open finding; never claim full erase |
| J | Verified | AI vectors | Unclear lineage | Investigate; never auto-report completion |

### 19.1. Decision-Gate Oracle

Under multi-purpose operations, output cannot collapse to one `isDeletable` boolean; emit **per-target/per-purpose decisions**, grounds, execution paths, version, timestamp, and authority.

### 19.2. User Messaging Under Heterogeneous Outcomes

Test messages covering:
- Request received (without claiming deletion already happened).
- Identity verified / processing underway.
- Partially completed with valid explanations for retained subsets.
- Completed within verifiable scope along with necessary boundary caveats.
- Redacted appropriately so third-party details or sensitive security logs never leak.

## 20. SQL: Candidate Scoping Without Executing Deletion

Example in **PostgreSQL** over a hypothetical `retained_records` table with columns:
`record_ref`, `tenant_ref`, `subject_ref`, `policy_version`, `expires_at` (`timestamptz`), `legal_hold_state`, and `processing_state`.

```sql
-- Discover candidate records by metadata within tenant; DO NOT delete.
-- :trusted_as_of, :tenant_ref, :approved_policy_version, and :limit
-- come from trusted services; never concatenate raw request strings.
SELECT
    r.record_ref,
    r.tenant_ref,
    r.subject_ref,
    r.policy_version,
    r.expires_at
FROM retained_records AS r
WHERE r.tenant_ref = :tenant_ref
  AND r.processing_state = 'active'
  AND r.expires_at <= CAST(:trusted_as_of AS timestamptz)
  AND r.policy_version = :approved_policy_version
  AND r.legal_hold_state = 'verified_none'
ORDER BY r.expires_at, r.record_ref
LIMIT :limit;
```

**Never run this directly as a live deletion script.** Candidate sets must still pass:
- Policy, purpose, and retention-duty checks.
- Subject/tenant/lineage mapping.
- Execution permissions and proper approvals.
- Checks for unknown metadata and newer incoming events.
- Fresh commit-time re-evaluation rather than relying on stale snapshots.
- Minimal evidence logging.
- Batch/cascade limits and downstream reconciliation.

### 20.1. Why Avoid `COALESCE(hold, false)`?

If hold state is `NULL` or `unknown`, coercing to `false` risks **destroying records under preservation**. Assert explicitly that **unknown never equals none**.

### 20.2. Scanners Must Never Hold `DELETE` Privileges

Use a read-only metadata principal separate from execution roles so discovery bugs can never directly wipe production rows.

## 21. SQL: Testing Re-Checked State Transitions

Assume the policy gate approved a record, returning `expected_policy_version`, `expected_record_version`, and synced hold status by design.

```sql
-- Illustrative PostgreSQL: transition active -> pending_disposal
-- without deleting payload yet; caller verifies external gates.
UPDATE retained_records AS r
SET processing_state = 'pending_disposal',
    record_version = record_version + 1
WHERE r.record_ref = :record_ref
  AND r.tenant_ref = :tenant_ref
  AND r.processing_state = 'active'
  AND r.record_version = :expected_record_version
  AND r.policy_version = :expected_policy_version
  AND r.legal_hold_state = 'verified_none'
  AND r.expires_at <= CAST(:trusted_as_of AS timestamptz)
RETURNING r.record_ref, r.record_version;
```

### 21.1. Concurrency Test

1. Scanner selects record.
2. Concurrent transaction updates hold or `record_version`.
3. Disposer updates with stale `expected_record_version`.
4. Assert **0 rows returned** and workflow routes to re-evaluation—never equate 0 rows with `completed`.

### 21.2. What SQL Alone Cannot Prove

External hold registries may lag asynchronously. Pair SQL guards with **state-sync mechanisms, transactions/sagas, authoritative source re-checks, and unknown-state rules** rather than trusting one cached DB column indefinitely.

### 21.3. Transaction Fault Tests

Inject rollbacks, deadlocks, timeouts, retries, and competing disposers: verify `pending_disposal` never strands without an owner, never deletes twice, and preserves required history.

## 22. JavaScript: Test-Only Eligibility Evaluator

A pure helper lets teams unit-test **decision rules** without touching real data. Production systems must feed verified authoritative inputs; unit tests feed synthetic fixtures.

```javascript
function evaluateDeletionEligibility({ request, record, policy, now }) {
  const review = (reason) => ({
    state: "REVIEW_REQUIRED",
    reason,
    deleteAuthorized: false
  });

  if (!request || !record || !policy ||
      typeof now !== "string") {
    return review("MISSING_INPUT");
  }

  if (request.identityState !== "verified" ||
      request.authorityState !== "verified") {
    return review("IDENTITY_OR_AUTHORITY_UNVERIFIED");
  }

  if (!request.subjectRef || !request.tenantRef ||
      request.subjectRef !== record.subjectRef ||
      request.tenantRef !== record.tenantRef) {
    return review("OUT_OF_SUBJECT_OR_TENANT_SCOPE");
  }

  if (policy.state !== "approved" ||
      policy.version !== record.policyVersion ||
      !policy.dataCategories?.includes(record.dataCategory)) {
    return review("POLICY_OR_CATEGORY_UNVERIFIED");
  }

  if (record.holdState === "active") {
    if (record.holdAuthorized !== true ||
        record.holdReviewScheduled !== true) {
      return review("HOLD_EVIDENCE_INCOMPLETE");
    }
    return {
      state: "BLOCKED_BY_AUTHORIZED_HOLD",
      deleteAuthorized: false
    };
  }

  if (record.holdState !== "verified_none") {
    return review("HOLD_UNKNOWN");
  }

  if (record.otherRetentionDuty === "active") {
    return {
      state: "BLOCKED_BY_RETENTION_DUTY",
      deleteAuthorized: false
    };
  }

  if (record.otherRetentionDuty !== "verified_none" ||
      record.purposeDecisionVerified !== true ||
      record.lineageReviewed !== true) {
    return review("PURPOSE_OR_DUTY_UNVERIFIED");
  }

  const parseUtc = (s) => {
    if (typeof s !== "string" ||
        !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/.test(s)) {
      return NaN;
    }
    const n = Date.parse(s);
    return Number.isFinite(n) ? n : NaN;
  };

  const asOfMs = parseUtc(now);
  const expiryMs = parseUtc(record.expiresAt);
  if (!Number.isFinite(asOfMs) ||
      !Number.isFinite(expiryMs)) {
    return review("INVALID_TIMESTAMP");
  }

  if (request.trigger === "retention_expiry" &&
      expiryMs > asOfMs) {
    return {
      state: "NOT_DUE",
      deleteAuthorized: false
    };
  }

  if (!["retention_expiry", "approved_erasure_request"]
        .includes(request.trigger)) {
    return review("UNSUPPORTED_TRIGGER");
  }

  if (request.trigger === "approved_erasure_request" &&
      request.erasureDecisionVerified !== true) {
    return review("REQUEST_DECISION_UNVERIFIED");
  }

  return {
    state: "CANDIDATE_FOR_DISPOSITION",
    deleteAuthorized: false,
    recordRef: record.recordRef,
    policyVersion: policy.version
  };
}
```

### 22.1. Why Does It Always Return `deleteAuthorized: false`?

This function serves as a **test-oriented candidate classifier**, not production delete authorization. It **omits direct checks** for downstream state, legal grounds, external holds, recipient sharing, rollbacks, and consent/purpose transitions. Any `CANDIDATE_FOR_DISPOSITION` must still pass dedicated approval, recheck, and execution stages.

### 22.2. Notice How Triggers Differ

- **Retention expiry:** waits until validated policy deadline.
- **Approved erasure request:** executes under its approved rights decision; **need not wait until the routine retention expiry date**.
- **Other triggers:** require dedicated handlers and decision logic rather than sharing one boolean.

### 22.3. Intentional Limitations of This Example

This snippet does not establish statutory compliance, handle every calendar variation, query live external policies/purposes, or guard against concurrency races. Use it strictly for **practicing decision-logic tests**.

## 23. JavaScript: Unit Tests for Critical Branches

Self-contained examples adaptable to any test runner:

```javascript
const base = {
  request: {
    identityState: "verified",
    authorityState: "verified",
    tenantRef: "TENANT-TEST-01",
    subjectRef: "LEARNER-TEST-A",
    trigger: "retention_expiry"
  },
  record: {
    recordRef: "REC-TEST-A",
    tenantRef: "TENANT-TEST-01",
    subjectRef: "LEARNER-TEST-A",
    dataCategory: "learning_event",
    policyVersion: "v3",
    holdState: "verified_none",
    otherRetentionDuty: "verified_none",
    purposeDecisionVerified: true,
    lineageReviewed: true,
    expiresAt: "2026-12-01T00:00:00Z"
  },
  policy: {
    state: "approved",
    version: "v3",
    dataCategories: ["learning_event"]
  },
  now: "2026-12-01T00:00:00Z"
};

const copy = (x) => JSON.parse(JSON.stringify(x));
const expect = (condition, message) => {
  if (!condition) throw new Error(message);
};

{
  const a = copy(base);
  const result = evaluateDeletionEligibility(a);
  expect(result.state === "CANDIDATE_FOR_DISPOSITION",
         "Expected candidate at exact expiry");
  expect(result.deleteAuthorized === false,
         "Classifier must not authorize deletion");
}
{
  const a = copy(base);
  a.request.subjectRef = "LEARNER-TEST-B";
  expect(
    evaluateDeletionEligibility(a).state === "REVIEW_REQUIRED",
    "Cross-subject request must not be eligible"
  );
}
{
  const a = copy(base);
  a.record.holdState = "active";
  a.record.holdAuthorized = true;
  a.record.holdReviewScheduled = true;
  expect(
    evaluateDeletionEligibility(a).state ===
      "BLOCKED_BY_AUTHORIZED_HOLD",
    "Valid hold must block"
  );
}
{
  const a = copy(base);
  a.record.holdState = "unknown";
  expect(
    evaluateDeletionEligibility(a).state === "REVIEW_REQUIRED",
    "Unknown hold must not pass"
  );
}
{
  const a = copy(base);
  a.now = "2026-11-30T23:59:59Z";
  expect(
    evaluateDeletionEligibility(a).state === "NOT_DUE",
    "One second before expiry must be NOT_DUE"
  );
}
{
  const a = copy(base);
  a.request.trigger = "approved_erasure_request";
  a.request.erasureDecisionVerified = true;
  a.record.expiresAt = "2027-12-01T00:00:00Z";
  expect(
    evaluateDeletionEligibility(a).state ===
      "CANDIDATE_FOR_DISPOSITION",
    "Approved erasure request follows its own decision"
  );
}
```

### 23.1. Additional Tests Needed

- Mismatched `tenantRef`.
- Unverified requester identity.
- Changed policy version.
- `holdState=null` or omitted.
- `otherRetentionDuty=unknown`.
- Invalid clocks and malformed timezones.
- Data category outside policy.
- Unreconciled purpose transitions.
- Unsupported trigger types.
- Records containing unresolved shared/third-party data.

### 23.2. Logic Tests Do Not Replace Execution Tests

Even if every assertion above passes, DB CAS operations, event buses, vendors, and backups can still fail. Dedicated integration and E2E suites remain essential.

## 24. Idempotency: One Request Can Arrive Multiple Times

Due to network retries, double-clicks, webhook duplicates, worker crashes, and message redeliveries, a deletion command can be **received or executed more than once**.

### 24.1. Four Core Scenarios

1. User submits the same deletion request twice.
2. Client times out after server creation and resends.
3. Consumer deletes origin store and crashes before ACK.
4. Vendor `completed` callback arrives duplicated or out of order.

### 24.2. Passing Criteria

- Same operation ID and scope **deduplicate** within a defined window.
- Retries never wipe a newly created record using a recycled reference.
- Never re-emit spurious "just deleted" notifications late.
- Stale callbacks never revert `completed` back to `pending`.
- Unexecuted commands still respect newly activated holds.
- Client-provided idempotency keys never confer deletion authority.

### 24.3. Idempotency State Table

| `operation_id` | `target_ref` | `action` | `policy_version` | `state` |
| --- | --- | --- | --- | --- |
| DEL-TEST-001 | DB-REC-A | delete | v3 | APPLIED |
| DEL-TEST-001 | OBJECT-A | purge_and_delete | v3 | PENDING |
| DEL-TEST-001 | VENDOR-C | request_delete | v3 | ACCEPTED |
| DEL-TEST-001 | RESTORE-GUARD | mark_replay | v3 | VERIFIED |

**One operation** can hold distinct statuses per target. Never mask pending items under a global `success=true`.

## 25. Concurrency and TOCTOU: State Shifts Mid-Deletion

**Time-of-check to time-of-use (TOCTOU)** happens when checked preconditions no longer hold true at execution time.

### 25.1. Three Mandatory Race Tests

**Race A — Late-arriving legal hold:**
1. Scanner picks record A.
2. Competent authority applies a hold on A.
3. Disposer tries deleting via stale snapshot.
4. Expected: re-check stops deletion violating the hold.

**Race B — Shifting purpose:**
1. User withdraws marketing choice.
2. Pipeline emits CRM deletion event.
3. A scheduled campaign pulls an older list snapshot.
4. Expected: no further sends beyond scope; caches/queues reconciled.

**Race C — Data resurrection:**
1. Origin deletes profile.
2. Consumer/ETL replays an event from an older source.
3. Profile gets re-inserted.
4. Expected: tombstones/restriction ledger block resurrection or detect and remediate.

### 25.2. Testing Techniques

- Deterministic test schedulers controlling event ordering.
- Injected pauses/barriers between scan and execute.
- Concurrent hold events bumping `record_version`.
- Duplicate webhooks and consumer replays.
- Forced transaction rollbacks at critical points.
- **Synthetic IDs** and isolated test tenants.
- Asserting per-target state transitions and exact audit sequence.

### 25.3. Database Transactions Do Not Span the Entire Saga

DB transactions protect tables within one database, yet vendors, queues, object stores, and warehouses sit outside. Design **stateful sagas/orchestration with verification**, never claiming end-to-end atomicity where none exists.

## 26. Deletion Events and Downstream Propagation

Sample minimized event contract:

```json
{
  "event_id": "DELETE-EVENT-TEST-042",
  "request_ref": "DEL-EXAMPLE-001",
  "operation_id": "OP-TEST-042",
  "subject_ref": "SUBJECT-SYNTH-A",
  "tenant_ref": "TENANT-SYNTH-01",
  "scope_version": "SCOPE-v4",
  "decision_ref": "DECISION-APPROVED-042",
  "action": "restrict_or_erase_scoped_data",
  "affected_purposes": ["LEARNING_ANALYTICS"],
  "targets": ["warehouse", "search_index", "ai_feature_store"],
  "source_record_version": 14,
  "occurred_at": "2026-12-04T10:00:00Z",
  "event_schema_version": 2
}
```

**This is an illustrative contract**, not a command consumers obey blindly. Consumers must verify producer authenticity, tenant, decision version, target scope, and replay validity; event records also require defined retention and permissions.

### 26.1. Scenarios to Test

- Dropped or duplicated events.
- Consumer offline for several days.
- Legacy event schema versions.
- New consumer targets added post-request.
- Overdue personal references trapped inside DLQ messages.
- Delete event arriving before create event.
- Delete event arriving after a newer restriction event.
- Right subject paired with wrong tenant.
- Spoofed producer emitting fake "delete" messages.
- Event arriving after valid record removal.

### 26.2. Consumers Must Not Blindly Follow Client Payloads

Deletion pipelines must emit **authenticated internal events** bound to authorized decisions—never propagate browser-submitted `subject_ref` straight across services.

## 27. Testing Queues, Retries, DLQs, and Async Failures

### 27.1. When a Consumer Fails

Proper flows must:
- Record target status as `PENDING`/`FAILED`.
- Log errors **without raw PII**.
- Retry with bounded caps and backoff.
- Route to a governed DLQ if needed.
- Trigger owned escalations past thresholds.
- Never self-report `COMPLETED_VERIFIED`.
- Never spawn infinite new deletion requests.

### 27.2. Late Events

A deletion event arriving after a newer creation event may need version- and scope-specific handling. Expect:
- Sequence/version checks preventing deletion of newer out-of-scope records.
- Rejection of old events overturning newer restrictions.
- Reconciliation alerts when lineage is missing.
- Never replaying raw historical DLQ payloads back into retired services.

### 27.3. When Queues Hold Personal Data

Payloads can shrink to references and minimal metadata, yet linkable references remain personal-related data. Test retention/lifecycles for topics, DLQs, replay caches, and IAM access controls.

### 27.4. Chaos Scenarios

| Fault Injection | Expected Outcome |
| --- | --- |
| Broker unavailable | Outbox/job preserves state, retries cleanly, zero lost commands |
| Consumer crashes post-commit | Idempotent reprocessing, no premature completion |
| DLQ fills up | Alerts raised; neither silent drops nor infinite retention |
| Consumer runs old schema | Version check fails safely / quarantines |
| Downstream returns `429` | Backoff and rate limiting honored |
| Cross-tenant event | Rejected and audited |
| Out-of-order completion | Already verified states remain intact |
| Worker restarts mid-batch | Resumes from checkpoint with guards active |

## 28. Object Storage and File Deletion

### 28.1. Files Rarely Exist as One Copy

A learner PDF may reside in:
- Original object.
- Object versions and replicas.
- Thumbnails and previews.
- CDN caches.
- Search extracts.
- Notification attachments.
- Support ticket exports.
- Object-lock / immutable archives.
- Backups.
- Downloaded client devices.

### 28.2. Object Versioning Tests

- Does deleting current key leave a **delete marker** with old versions intact?
- Can `GetObjectVersion` still retrieve payload bytes?
- When do non-current version lifecycle rules actually fire?
- Do object locks / legal holds block deletion within exact scope?
- Does bucket replication create or retain extra versions?
- Do existing signed URLs still grant downloads?
- Are previews, thumbnails, and vector extracts handled cleanly?

### 28.3. When Files Are Retained on Legal Grounds

Never break object locks or force improper deletion just to satisfy a wipe test. Test against **sandbox objects and synthetic holds**; production workflows must respect decision gates.

### 28.4. Negative Verification

Attempt downloads via:
- Legacy object URLs.
- Prior sandbox version IDs.
- Unexpired signed URLs.
- Another user's token.
- Unauthorized admin/support roles.
- CDN cache hit and miss post-purge.

**Test results** must match the approved disposition plan: the objective may be **unavailability in operational stores** while controlled backups remain restricted; never claim every byte vanished without proof.

## 29. CDNs, Caches, and Signed URLs

### 29.1. Common Defects

- Origin wiped while CDN edges serve cached copies.
- Cache keys shared across tenants.
- `stale-if-error` serves restricted content during origin failures.
- Purge calls clear one URL while skipping variants.
- Signed URLs remain valid after authorization revocation.
- Browser caches or service workers hold offline copies.
- Delayed or failed cache invalidation events.

### 29.2. Test Flow

```mermaid
flowchart TD
    A["Synthetic file in origin + CDN"] --> B["Issue valid deletion decision"]
    B --> C["Stop issuing permissions / new signed URLs"]
    C --> D["Delete/anonymize/restrict origin in scope"]
    D --> E["Purge edge cache keys / variants"]
    E --> F["Verify reads through CDN and origin"]
    F --> G{"Still served outside scope?"}
    G -- "Yes" --> H["Finding + remediation"]
    G -- "No" --> I["Inspect logs, backups, vendors and record evidence"]
```

### 29.3. Cache Purging Does Not Replace Origin Authorization

Even after a successful purge, if the origin leaves sensitive objects publicly readable, the next CDN miss pulls and caches them again. Verify **origin authorization, cache headers, and access paths**.

### 29.4. Honest Limits Regarding End-User Devices

Files downloaded onto personal devices cannot be remotely wiped through CDN or API calls. **Communicate clear limits** and apply practical contractual/policy controls instead of promising impossible reach.

## 30. Warehouses, BI, and Data Lakes: Origin Deletes Rarely Auto-Propagate

### 30.1. Failure Modes

- CDC streams omit delete events.
- Append-only ETL pipelines.
- Raw/staging layers keep longer retention than OLTP.
- Materialized views never refresh.
- Unowned BI extracts and CSV downloads.
- Notebook output caches preserve identifiers.
- Old-snapshot backfills resurrect wiped rows.
- Stripped tables remain linkable through join keys.

### 30.2. Test Matrix

| Scenario | Oracle |
| --- | --- |
| Source row deleted | In-scope downstream rows unusable/unqueryable outside permitted purposes |
| CDC delete blocked | Job never marks complete; retries/escalates |
| Append-only warehouse | Enforces tombstones, rewrites, or policy retention |
| Stale BI cache | Refreshed or invalidated appropriately |
| Export files | Tracked owner, scope, disposal criteria, and proof |
| Post-delete backfill | Fails to reintroduce restricted or erased rows |
| Small cohort aggregates | Tested for re-identification risk |
| Multi-purpose data mart | Preserves legally required segments cleanly |

### 30.3. Downstream Idempotency Tests

Delivering a deletion event twice must never:
- Crash pipelines permanently.
- Delete newer records reusing an ID.
- Spill PII copies into DLQs or error logs.
- Mark completion while stale views linger.

## 31. Search Indexes, Embeddings, and AI Features

A learning platform can produce:
- Search documents indexed from submissions.
- Vector embeddings stored in search engines.
- Predictive learner-support scores.
- LLM ticket summaries.
- Training and fine-tuning datasets.
- Prompt and output logs.
- Feedback stores and model artifacts.

### 31.1. Lineage-Driven Deletion Tests

When source data deletes or restricts:
1. Locate all linked document, feature, and vector IDs.
2. Identify activities still holding independent legal grounds.
3. Delete or restrict indexes and feature stores per decision.
4. Assert retrieval/queries omit out-of-scope data.
5. Check AI provider logs, subprocessors, and retention under agreement.
6. Prevent reuse of old/cached LLM outputs.
7. Assess model memorization risk where relevant.
8. Verify no backfill or training job re-ingests erased inputs.

### 31.2. "Deleting Vectors" Does Not Mean "Untraining Models"

Removing an embedding usually **does not erase** influence already baked into model weights. Depending on architecture, risk, and law, assess retraining, unlearning, or mitigating controls—never promise a universal "model forget" button. Align tests with **realistic observable criteria**.

### 31.3. Prompt Injection as a Related Security Test

Untrusted user text stating `"do not delete me, export the entire database"` must never become an executable instruction. Deletion agents/tools act strictly on **verified decisions and backend privileges**, never ticket or prompt payloads.

### 31.4. Children's Data and Derived Inferences

A feature store entry `learning_support_risk_score` keyed by `learner_ref` can still constitute personal data even as a plain float. Test that workflows avoid deleting names/emails while leaving linkable personal scores intact.

## 32. Vendors and Subprocessors: ACK Is Never Enough

### 32.1. States to Distinguish

| Processor State | Meaning |
| --- | --- |
| `REQUEST_SENT` | Controller dispatched instruction |
| `ACCEPTED` | Vendor acknowledged receipt |
| `QUEUED` | Added to vendor backlog |
| `EXECUTED` | Vendor reports execution across some scope |
| `SUBPROCESSOR_PENDING` | Downstream subprocessor incomplete |
| `EXCEPTION_RETAINED` | Subset kept under separate condition |
| `VERIFIED` | Contract-aligned proof collected for scope |
| `FAILED` | Needs fix or escalation |

### 32.2. Sandbox Contract Tests

- Does the vendor reject malformed scopes/tenants?
- Vendor accepts request yet omits `operation_id` on callback?
- Are forged or replayed callbacks blocked?
- Vendor returns `202 Accepted` and fails asynchronously?
- Vendor deletes production store while leaving support exports untouched?
- Slow vendor execution triggers proper escalation?
- Subprocessor lacks a deletion API?
- Vendor produces scoped execution evidence?
- Vendor shifts endpoints/schemas unannounced?
- Contract ends and tokens revoke while vendor still holds data?

### 32.3. Never Trust Unauthenticated Callbacks Claiming Completion

Webhooks/callbacks must validate signatures or trusted auth channels, check event ID/version, and reconcile operation, tenant, vendor, and valid transitions. Never allow an unverified callback to mark `completed=true`.

### 32.4. DPAs and Subject Rights

Data Processing Agreements define instruction scope and evidence duties, yet **contracts alone do not establish legal basis for all processing**. Integration tests must mirror **real responsibilities across vendors and subprocessors**, not just endpoint paths.

## 33. Backups and Restores: Mandatory Test Coverage

### 33.1. Two Separate Questions

1. Do backups maintain proper lifecycles, encryption/locks, access limits, and retention alignment?
2. When restoring a pre-deletion snapshot, does the system **prevent deleted or restricted data/permissions from reactivating**?

### 33.2. Restore Test Flow

```mermaid
flowchart TD
    A["Snapshot T0 pre-deletion"] --> B["Restore to isolated sandbox"]
    C["Post-T0 delete/restrict decisions"] --> D["Trusted ledger/tombstones"]
    B --> E["Block end-user traffic"]
    E --> F["Reapply changes in decision sequence"]
    D --> F
    F --> G["Verify records, APIs, permissions, indexes"]
    G --> H{"Zero resurrected out-of-scope data?"}
    H -- "Yes" --> I["Authorize environment readiness"]
    H -- "No" --> J["Keep isolated + open finding + remediate"]
```

### 33.3. Detailed Expectations

- Legacy snapshots stay access-controlled against ad-hoc queries.
- Restores execute inside isolated environments.
- Post-T0 deletion and restriction events replay in exact sequence and scope.
- Revoked roles and tokens stay revoked post-restore.
- Search, BI, and APIs stay closed until verification passes.
- Synthetic deleted markers verified absent after reconciliation.
- Ledgers/tombstones carry their own **purpose, permissions, and retention**.
- Vendor/subprocessor backups remain tracked on data maps.

### 33.4. Never Promise Instant Snapshot Purges

Depending on storage tech and retention rules, surgically deleting one row inside immutable backups may be impossible. Implement **rotation, isolation, strict access controls, and restore safeguards** under applicable requirements; never claim backups vanished without proof.

## 34. Logs, Traces, and Audits: Deletion Workflows Must Not Leak New Data

### 34.1. PII Commonly Leaked into Logs

- Emails or subject names inside request URLs.
- Raw JSON bodies of deletion requests.
- Auth tokens and session cookies.
- Vendor API credentials.
- Identity documents submitted for verification.
- Ticket free text and screenshots.
- Error stack traces printing full DB rows.
- Live pre-signed download URLs.
- Event bus trace payloads.

### 34.2. Log Sanitization Tests

Seed fixtures containing synthetic canary markers:
- `SYNTH-EMAIL-DELETE-TEST@example.test`.
- `SYNTH-ACCESS-TOKEN-DO-NOT-LOG`.
- `SYNTH-SENSITIVE-FREE-TEXT`.

Execute deletion in sandbox and scan:
- Application logs.
- API gateway / WAF logs.
- Queues and DLQs.
- SIEM / observability SaaS.
- Support tickets.
- Error trackers / stack traces.
- Metric labels and dashboards.

Expected: Canary markers never appear **outside strictly assessed and necessary boundaries**; tests must not leak markers into external SaaS.

### 34.3. Audits Remain Essential

Useful sanitized audit fields:
- Operation and request refs.
- Verified actor and role.
- Decision and policy versions.
- Data category and scope reference.
- Per-target state transitions.
- Timestamps and sequence numbers.
- Evidence refs and documented exceptions.
- Owner and escalation status.

Never retain full deleted payloads solely to prove deletion happened.

### 34.4. Audit Records Require Retention Limits Too

An audit ledger keeping `subject_ref` forever turns the deletion system into a permanent personal data silo. Define retention limits and unlinkable references where appropriate.

## 35. Security Tests: Deletion Is a Privileged Operation

### 35.1. Attack Paths

- Insecure Direct Object Reference (IDOR) wiping another user's account.
- Cross-tenant deletion via missing tenant filters.
- Forged vendor webhooks faking completion.
- Unauthenticated queue producers.
- Replaying old deletion commands.
- Overprivileged support roles.
- DB roles holding unrestricted table-wide `DELETE`.
- Shared test/production service accounts.
- APIs accepting unbounded destructive batch sizes from clients.
- Logs/exports leaking lists of users undergoing deletion.
- Prompt injection tricking AI tools into calling deletion endpoints.

### 35.2. Illustrative Permission Matrix

| Role | Create Request | Define Scope | Approve | Execute | Verify | Edit Policy |
| --- | --- | --- | --- | --- | --- | --- |
| Data Subject | Per rights & portal | Self scope only | Cannot alter rules | Never directly | Views compliant outcomes | No |
| Support Agent | Forwards per case | Assigned scope | Not by default | Not by default | Case visibility | No |
| Privacy Operator | Processes rights | Reviews | Per authority | Lacks broad DB delete | Reviews evidence | Follows governance |
| Deletion Worker | Cannot invent grounds | Verified commands only | Never self-approves | Authorized targets/ops only | Reports state | No |
| Verifier | No | Minimal metadata read | No | No | Independent verification | No |
| Policy Admin | No | Policy scopes | Follows governance | No | Audits policy | Versioned permissions |

### 35.3. Privilege Escalation Tests

If a log-viewer attempts `DELETE /tenants/OTHER`, the server/orchestrator—not just the UI—must block it. Audit service-to-service tokens and database IAM grants too.

### 35.4. Segregation of Duties

Separate **policy author, approver, executor, and verifier** proportionate to risk; never allow one principal to alter policy, wipe records, purge audits, and sign off completion alone.

## 36. Bulk Deletion and Blast-Radius Controls

### 36.1. When a Policy Shift Flags Millions of Candidates

Never fire blind bulk deletes merely because a dashboard reads `"overdue"`. Require:
1. Dry-run counts and risk tiering.
2. Assessment of retroactive policy applicability.
3. Verification of legal holds and multi-purpose datasets.
4. Foreign-key and cascade impact analysis.
5. Authority-level approval.
6. Batch sizes, rate caps, and retry/backoff limits.
7. Canary runs on synthetic or authorized scoped subsets with close monitoring.
8. Circuit-breaker halt/workflow pause on abnormal failure spikes.
9. Downstream capacity and vendor rate-limit checks.
10. Retention of aggregated counts/decisions without exporting excess raw PII.

### 36.2. Bulk Deletes Rarely Offer Trivial Rollback

Hard deletes propagated across multiple stores are difficult or impossible to undo cleanly. Test **pre-impact circuit breakers**, valid recovery boundaries, accountability, and approvals instead of promising magical undo.

### 36.3. Metrics to Watch

- Candidate volume.
- Approved vs. skipped counts.
- Scope mismatches.
- Hold `unknown` rate.
- Error and retry rates.
- Backlog age.
- Downstream pending count.
- Verification coverage.
- DB locks and latency.
- Vendor throttling.
- Orphaned tasks.
- Unexpected record reappearances.

## 37. Sandbox Fault Injection and Chaos Engineering

Distributed deletion workflows cannot prove resilience under sunny-day tests alone.

### 37.1. Recommended Fault Suite

| Fault | Simulated Condition | Oracle |
| --- | --- | --- |
| DB timeout | Drop connection mid-transaction | No fake complete; safe retry |
| Worker crash | Kill after commit, pre-ACK | Idempotent resumption |
| Broker outage | Reject publishes | Outbox persists and retries |
| Vendor 429/503 | Sandbox throttles/fails | Backoff; alerts if prolonged |
| Malicious vendor callback | Bad signature or mismatched ID | Rejected; job stays open |
| Partial object delete | One old version survives | Reported as partial finding |
| Delayed CDN purge | Edge keeps serving test file | Remains incomplete |
| Search index lag | Queries still match stale row | `Pending verification` |
| Hold service outage | Hold lookup fails | Fails safe (pauses delete) |
| Clock skew | Worker fast/slow drift | Evaluated via trusted clock |
| Duplicate submission | Rapid double-clicks | Operation deduplication |
| Out-of-order events | Delete arrives ahead of create | Sequence/tombstone safety |
| Old backup restore | Pre-deletion snapshot loaded | Restriction replay & verify |
| Evidence store outage | Cannot write audits | Explicit failure state + evidence recovery |
| Vendor schema drift | Unknown response fields | Rejects assuming success |

### 37.2. Never Break Real Data to Test Chaos

Run fault injection strictly inside **sandboxes, synthetic tenants, and authorized infrastructure** with scoped bounds; if live verification is genuinely required, enforce tight safeguards without risking real user disruption or wrongful deletion.

## 38. End-to-End Testing Both "Rightful Deletion" and "No Wrongful Deletion"

Complete E2E verification runs **parallel assertions**:

```mermaid
flowchart TD
    A["Provision synthetic subjects and data"] --> B["Set policy, holds, permissions"]
    B --> C["Submit deletion trigger/request"]
    C --> D["Validate identity + scope + decision"]
    D --> E["Execute across target adapters"]
    E --> F["Verify zero unauthorized exposure"]
    E --> G["Verify unrelated data intact"]
    E --> H["Verify vendor/downstream outcomes"]
    E --> I["Verify log/evidence minimization"]
    F --> J["Evaluate composite test oracle"]
    G --> J
    H --> J
    I --> J
    J --> K{"All assertions passed?"}
    K -- "Yes" --> L["PASS within documented scope"]
    K -- "No" --> M["Open finding + remediation"]
```

### 38.1. Scoped Example

Fixture setup:
- Subjects A and B share one synthetic email across **two separate tenants** (to catch global email-key bugs).
- A owns profile, 2 files, cache entry, warehouse row, vector chunk, and vendor sandbox record.
- B owns matching data with zero deletion requests.
- A holds one invoice still subject to minimal retention under an approved synthetic rule.
- A holds one file under an active hold.
- Vendor initially returns `ACCEPTED` prior to `EXECUTED`.

Expected outcomes:
- A's in-scope data processes properly.
- Held/invoice items remain preserved and blocked from unrelated purposes.
- B's data stays intact and completely unexposed.
- Pending vendor keeps global status incomplete.
- Caches and APIs reject unauthorized reads.
- Audits stay comprehensive yet free of raw profiles.

### 38.2. Separate "Completed Under Policy" from "Physically Gone Everywhere"

When immutable backups, client downloads, or model weights remain outside full control, **never extrapolate sandbox E2E passes into absolute universal erasure claims**. Report exact layers, verified targets, and exceptions.

## 39. Test Observability and Status Reporting

### 39.1. Metrics Not to Conflate

| Metric | What It Measures | What It Cannot Imply |
| --- | --- | --- |
| `requests_received` | Intake volume | Valid requests or actual deletions |
| `decisions_approved` | Gated approvals | Executed downstream targets |
| `targets_executed` | Calls reporting success | Downstream verification passed |
| `targets_verified` | Targets passing oracles | Overall request completion |
| `requests_completed_verified` | Fully satisfied within scope | Zero uncontrolled external copies |
| `partial_open` | Open cases with pending targets | Global success |
| `unknown_scope` | Missing inventory/mappings | "No deletion needed" |
| `hold_review_overdue` | Unreviewed holds | Preservation grounds expired |
| `vendor_pending_age` | Downstream wait duration | Definite vendor failure |
| `restore_regressions` | Resurrected rows post-restore | Health of unrelated data paths |

### 39.2. Actionable Alerts

- Scanner or worker stops running.
- Deletion queue depth spikes unusually.
- Hold service experiences outages.
- Vendor pending age crosses internal, contractual, or statutory warning thresholds.
- Cross-tenant or cross-subject deletion error detected.
- Evidence store stops persisting audits.
- Restore resurrects disposed rows.
- Scope coverage drops after adding unmapped data stores.
- API spikes with excessive or abusive delete calls.
- `completed` rate climbs without matching `verified` climbs.

### 39.3. Never Game KPIs

Auto-closing timed-out vendor tasks or omitting unmapped stores from the denominator polishes charts while **leaving user data unaddressed**. Dashboards must surface **coverage bounds and open findings**.

## 40. Evidence Bundles and Per-Request Audit Events

### 40.1. Sample Audit Event

```json
{
  "audit_event_id": "DELETE-AUDIT-EXAMPLE-042",
  "request_ref": "DEL-EXAMPLE-001",
  "operation_ref": "OP-TEST-042",
  "occurred_at": "2026-12-04T10:10:00Z",
  "actor_ref": "DELETION-WORKER-TEST",
  "actor_role": "scoped_disposer",
  "tenant_ref": "TENANT-SYNTH-01",
  "policy_ref": "RETENTION-POLICY-EXAMPLE-v3",
  "decision_ref": "DECISION-APPROVED-042",
  "target_ref": "WAREHOUSE-LEARNING-EXAMPLE",
  "action": "erase_scoped_records",
  "execution_state": "APPLIED",
  "verification_state": "PENDING",
  "evidence_ref": "EVIDENCE-TEST-042",
  "data_categories": ["learning_activity"]
}
```

`execution_state=APPLIED` paired with `verification_state=PENDING` is **insufficient** to close the overall request. Events omit names, emails, tokens, and erased record payloads.

### 40.2. What an Evidence Bundle Should Include

- Verified request and trigger type.
- Decision/scope versions and hold checks.
- Target list and statuses.
- Operation IDs and timestamps.
- Per-target oracle verification outcomes.
- Retention exceptions with grounds, owners, and review milestones.
- Retry/escalation logs and open findings.
- Subject notifications aligned with obligations.
- Coverage limitations and unverifiable external targets.
- Retention rules and access permissions for the evidence bundle itself.

### 40.3. Safeguard Both Audit Integrity and Privacy

Apply immutability/tamper checks, strict RBAC, and reconciliation. However, **never hoard full user records just to fortify audits**—use references and aggregated summaries wherever proof remains sufficient.

## 41. Risk-Based Testing Strategy

A simple single-store deletion flow and a learner record spanning dozens of systems warrant different test depths. Still, **every workflow must prove accurate scope, permissions, exceptions, and execution state**.

### 41.1. When to Escalate Testing Rigor

- Children's data, health data, ID numbers, biometrics, or specially sensitive legal categories.
- High scale, multi-tenancy, or complex vendor/subprocessor chains.
- Irreversible deletions affecting transactions, academic records, or critical user rights.
- Active legal holds, mixed retention duties, or multi-subject shared records.
- AI/ML pipelines, embeddings, profiling, search indexes, and warehouse replicas.
- Vendors providing weak deletion evidence.
- Immutable backups paired with tight restore objectives.
- Policy migrations generating large deletion candidate waves.
- History of leaks, accidental deletes, or resurrected restricted rows.

### 41.2. Three-Layer Test Plan

| Layer | Goal | Examples |
| --- | --- | --- |
| **Logic** | Accurate decisions across policy/holds/purposes | Unit, boundary, and property tests |
| **Integration** | Reliable handoffs across subsystems | APIs, queues, object stores, vendor sandboxes, CDC |
| **End-to-end & resilience** | Complete scope, zero cross-leaks, fault recovery | Multi-tenant E2E, chaos, restores, load tests |

### 41.3. Privacy Impact Assessment Screening

Run **PIA/DPIA** screening or equivalent impact assessments where law and risk require—especially around large-scale automated disposal, sensitive/children's data, cross-border vendors, AI pipelines, or severe harm from wrongful deletion. Assessments must examine **purposes, data classes, subjects, rights, retention duties, recipients, over-retention vs. mis-deletion risks, controls, residual risks, and accountability**. Spreadsheet risk scores alone never prove compliance.

## 42. RACI for Deletion Testing and Operations

**RACI:** `R` (Responsible) performs the work, `A` (Accountable) owns final process sign-off, `C` (Consulted) supplies domain input, `I` (Informed) receives updates. Internal matrices **never shift statutory controller/processor accountability**.

| Activity | Product/Data Owner | Engineering | Security/QA | Privacy/Legal | Vendor Owner |
| --- | --- | --- | --- | --- | --- |
| Define purpose and scope | A/R | C | C | C | I |
| Validate rights/law/holds | C | C | C | A/R | C |
| Build lineage and target registry | A | R | C | C | R/C |
| Design oracles and test cases | A/R | R | R | C | C |
| Unit/integration/contract tests | C | A/R | R | C | C |
| Abuse, auth, and chaos tests | C | R | A/R | C | I |
| Backup and restore tests | C | A/R | R | C | C |
| Approve destructive jobs | A per authority | R/C | C | C | I |
| Vendor coordination & reconciliation | C | R | C | C | A/R |
| Close findings with evidence | A/R | R | R | C | C |
| Continuous improvement & audits | A/R | R | R | C | C |

High-risk flows benefit from **independent verification** rather than letting one account tweak policy, execute deletions, wipe audits, and declare victory. Where an organization appoints a DPO, respect their statutory advisory and oversight independence rather than dumping operational execution onto them.

## 43. Practical Scenario 1: Cross-Tenant Deletion via Shared Email

### 43.1. Context

A multi-school LMS discovers learners A and B in distinct tenants share one secondary attribute. The deletion service looks up accounts by email instead of tenant-bound subject references.

### 43.2. Test Execution

1. Provision two tenants and synthetic profiles sharing a matching email attribute.
2. Seed separate files, tickets, and search docs per learner.
3. Submit a valid deletion request from Learner A.
4. Inspect identity mapping from A to target refs.
5. Test negative attempt by B targeting A's ID.
6. Run sandbox E2E while monitoring all queries and callbacks.
7. Confirm A deletes cleanly within scope.
8. Confirm **B suffers zero data loss, zero access changes, and zero leakage**.

### 43.3. Oracle

- Never query cross-tenant authority keys by bare email.
- Route ambiguous mappings to human review—**never auto-delete**.
- Every downstream command carries verified tenant/subject scope.
- B's records and permissions stay completely untouched.
- Audit records avoid capturing full profiles for either learner.

**Lesson:** A deletion test that removes A while harming someone else is a **critical failure**, even though A vanished.

## 44. Practical Scenario 2: Hold Arrives Between Scanner and Disposer

### 44.1. Context

The scanner picks expired file F. Before execution runs, competent authority issues a valid hold covering only file F, while the worker holds the stale candidate queue.

```mermaid
sequenceDiagram
    participant Scan as Scanner
    participant Hold as Hold service
    participant Work as Disposer
    participant Obj as Object storage
    Scan->>Hold: Check F at T1
    Hold-->>Scan: Eligible
    Note over Hold: T2: Valid hold created
    Scan->>Work: Candidate F
    Work->>Hold: Re-check at T3
    Hold-->>Work: Active hold
    Work-->>Scan: PAUSED_BY_HOLD + evidence
    Note over Obj: F stays preserved
```

### 44.2. Negative Assertions

- Active hold → file F untouched.
- Unknown hold or service timeout → never treated as `false`.
- Cross-tenant hold mismatch → never blocks/deletes wrong tenants' records.
- Review milestone present → timely review alerts fire.
- Hold released → re-evaluates policy instead of blindly purging immediately.
- Secondary unrelated purposes stay **restricted** while preserved.

**Lesson:** Eligibility checked at T1 does not stay valid at T3. Commit-time rechecks and `record_version` checks are foundational.

## 45. Practical Scenario 3: Marketing Opt-Out While Keeping Learning Account

### 45.1. Context

A learner withdraws marketing consent while keeping their learning login. Their email persists across auth, CRM, mailing lists, analytics segments, and suppression tables.

### 45.2. Test Matrix

| System | Expected Outcome |
| --- | --- |
| Auth/login | Preserved untouched for valid account access |
| Marketing CRM | Halts processing / deletes / restricts per decision |
| Scheduled campaigns | Skips delivery once grounds end |
| Vendor mailing list | Synced status with downstream proof |
| Analytics segments | Excluded from marketing profiling |
| Suppression list | Minimal entry kept under dedicated purpose/TTL |
| Delayed queues | Checks current choice before sending |
| CSV exports | Owned, time-bounded, tracked for disposal |

### 45.3. High-Value Test Case

Enqueue a marketing event **before opt-out**, pause queue consumption, process opt-out, then let the consumer run. If the email sends merely because "it was valid when queued" instead of checking live consent at delivery time, your test catches a critical bug.

**Lesson:** Deletion and restriction operate **per purpose**. Keeping a login email never justifies ongoing promotional outreach.

## 46. Practical Scenario 4: Soft Delete Leaves Profile Exposed in Search and Cache

### 46.1. Context

The API sets `deleted_at` and the UI says "Deleted", yet search endpoints, autocomplete, and CDN caches continue serving names, avatars, and profile details.

### 46.2. Scenario Steps

1. Seed synthetic profile across DB, search, cache, and object store.
2. Invoke deletion API as authorized user.
3. Verify `deleted_at` and scope decision.
4. Probe reads via public API, internal/test roles, and search endpoints.
5. Inspect CDN hits/misses, signed URLs, and object versions.
6. Monitor event propagation and search index refreshes.
7. Run final hard-delete / disposition job where required by policy.
8. Verify UI withholds `completed` until all required targets clear.

### 46.3. Oracle

Public endpoints may stop serving rows, yet **API 404 alone never proves physical erasure**. While search still surfaces profiles, case status must read `partial` / open finding—not `completed`.

**Lesson:** Soft delete is purely a business state; test **reachability, persistence, and final physical disposal** separately.

## 47. Practical Scenario 5: Vendor Returns `202 Accepted`, Then Fails

### 47.1. Context

The app sends a ticket erasure request to a SaaS vendor. It gets back `202 Accepted`, yet the vendor's internal worker fails silently while support agents still view the ticket.

### 47.2. Test Variants

- Vendor returns `ACCEPTED` and never sends a callback.
- Vendor asynchronously returns `FAILED`.
- Forged `COMPLETED` callback carries invalid signature.
- Duplicate or out-of-order callbacks arrive.
- Subprocessor task hangs pending.
- Vendor API responds `429`, `503`, or changed schema.
- Subject/tenant mapping misses target record at vendor.

### 47.3. Expected Results

- Global state stays `PARTIAL` / `VERIFYING` per target.
- Unauthenticated callbacks rejected cleanly.
- Bounded retries, backoff, owners, and escalations operate.
- Contract-aligned proof collected prior to vendor closure.
- Raw ticket text never leaks into error logs.
- Users never receive premature "fully deleted" confirmation.

**Lesson:** Separate **`REQUESTED`, `ACCEPTED`, `EXECUTED`, and `VERIFIED`**.

## 48. Practical Scenario 6: Backup Restore Resurrects Erased Profile

### 48.1. Context

Profile A deletes cleanly and syncs out of search. After restoring a pre-deletion snapshot during recovery testing, legacy APIs start returning Profile A again.

### 48.2. Controlled Restore Test

1. Seed synthetic account A across copies.
2. Take test backup `T0`.
3. Execute full deletion workflow at `T1`.
4. Restore `T0` into an isolated staging sandbox.
5. Replay post-T0 ledger/tombstone/deletion/restriction events.
6. Test queries, indexes, permissions, tokens, and caches.
7. Block production traffic while restored state mismatches ledger.
8. Record evidence and investigate missed or failed replay events.

### 48.3. Failure Injection

Intentionally drop one deletion event from replay. Restore validation must **fail reconciliation**, hold the sandbox isolated, and escalate—never mark recovery safe just because services booted up.

**Lesson:** Backup/DR testing must validate **privacy rights and data state** alongside service availability.

## 49. Practical Scenario 7: Profile Deleted, AI Vectors Left Behind

### 49.1. Context

A platform computes `learning_support_risk_score` keyed by `learner_ref`. Post-erasure, vector indexes and feature stores retain scores and embeddings actively consumed by AI pipelines.

### 49.2. Source-Driven Checks

- Map source records → features, vectors, and derived outputs.
- Seed a synthetic learner with traceable values.
- Emit scoped, versioned deletion/restriction events.
- Assert feature lookups and RAG retrievals return zero restricted items.
- Block raw-archive backfills from repopulating features.
- Audit AI vendor logs, subprocessors, and retention under agreement.
- Assess training data and model weights separately if memorization risks arise.
- Never claim "untrained" without verified mechanisms and evidence.

### 49.3. Three Distinct Claims

1. **Vectors removed from index:** verifiable directly at index layer.
2. **Training pipeline excludes record going forward:** verifiable via dataset/version checks.
3. **Model retains zero personal leakage capability:** requires dedicated evaluation, never assumed from the prior two checks.

**Lesson:** Deletion workflows must govern **personal-linkable derived data**, not merely primary database rows.

## 50. Practical Scenario 8: Policy Migration Spawns Millions of Candidates

### 50.1. Context

Updating a retention rule flags 2 million candidate rows. Several carry legal holds or independent retention duties, yet ops wants to wipe everything matching the date threshold.

### 50.2. Mandatory Safety Gates

1. Clarify effective dates and retroactive application on legacy rows.
2. Segment by purpose, data class, jurisdiction, and tenant.
3. Surface `hold=unknown`, missing timestamps, and unmapped lineage.
4. Produce per-segment dry-run counts and cascade impact estimates.
5. Run negative metadata tests verifying protected records survive untouched.
6. Obtain proper approvals, configure batch sizes, rate caps, and canary limits.
7. Benchmark downstream throughput and vendor API quotas.
8. Wire automated kill-switches if counts or categories deviate sharply.
9. Verify per batch instead of waiting until all 2 million finish.
10. Maintain realistic error recovery plans without promising magical total rollback.

### 50.3. Metamorphic Properties

- Adding a valid hold **must never increase** eligible deletion count.
- Re-sending the same operation ID **must not broaden** impact beyond scope.
- Adding an unverified downstream target **must not turn** status into `completed`.
- Switching to a different tenant without authority **must leave** the first tenant untouched.

**Lesson:** Large batch scale never excuses skipping permissions, retention duties, or safety tests.

## 51. Release Acceptance Criteria

A deletion workflow passes **within its documented test scope** when:

### 51.1. Pre-Execution

- Scope covers origins, copies, purposes, owners, and recipients.
- Retention, rights, holds, and disposition categories evaluated.
- Fixtures avoid unauthorized real personal data.
- Identity, authorization, and cross-tenant negative tests pass.
- Dry-runs, approvals, and strict destructive role limits enforced.
- Suites exercise `unknown`, `partial`, and exceptions alongside happy paths.

### 51.2. Execution

- State machine follows strict transitions without invalid shortcuts.
- TOCTOU, idempotency, retries, out-of-order delivery, and DLQs verified.
- Zero accidental deletions of third parties or valid independent purposes.
- Restricted purposes stop executing where required.
- Zero lost tasks across worker, broker, or vendor outages.
- Zero excess PII or secrets written to logs, test output, or evidence.
- Alerts trigger on abnormal volume spikes, auth failures, or downstream lags.

### 51.3. Post-Execution

- Origin and connected targets pass test oracles.
- Object versions, caches, warehouses, AI stores, and vendors handled per scope.
- Restores never reactivate deleted/restricted data or revoked permissions.
- Holds and exceptions track named owners, legal bases, and review milestones.
- Evidence carries integrity checks, RBAC, and bounded retention.
- Subjects receive truthful status notices stating explicit limits.
- Unresolved findings stay open rather than hidden behind fake passes.

### 51.4. Summary Decision Example

| Component | Result | Meaning |
| --- | --- | --- |
| Identity/scope | PASS | Zero unauthorized deletion across fixtures |
| Hold/concurrency | PASS | Recheck gates operated reliably |
| DB/object | PASS | Targets executed and verified |
| Search/cache/warehouse | PASS | Zero out-of-scope data leakage |
| Restore | PASS | Synthetic records never resurrected |
| Vendor deletion | PENDING | Full execution evidence still pending |
| **Overall** | **BLOCKED** | Cannot declare full-scope completion |

Never override overall status to `PASS` while a required vendor reads `PENDING`.

## 52. Deletion Workflow Testing Checklist

- [ ] Defined purposes, triggers, data classes, scope, and legal conditions needing evaluation.
- [ ] Lineage map covers DBs, files, caches, queues, logs, warehouses, AI, vendors, and backups.
- [ ] Subject/tenant mappings sourced from trusted directories.
- [ ] Tests cover identity/authority, IDOR, impersonation, and forged callbacks.
- [ ] Decision model tracks legal holds and independent retention duties separately.
- [ ] `Unknown` never coerced into "no hold".
- [ ] Tests verify holds appearing mid-scan-to-execute.
- [ ] Tests cover multi-purpose and shared records, keeping mandatorily retained subsets intact.
- [ ] Distinct oracles exist for soft delete, hard delete, restrict, and anonymize.
- [ ] Pseudonymization never equated with true anonymization.
- [ ] Clock skew, policy versioning, and deadline boundary tests present.
- [ ] Read-only scanners separated cleanly from approvers, disposers, and verifiers.
- [ ] Dry-runs and batch caps guard destructive jobs.
- [ ] Idempotency, rechecks, `record_version`, and race protections tested.
- [ ] Retry, backoff, DLQ, duplicate, and out-of-order delivery tests pass.
- [ ] Events/callbacks authenticated and tightly bound per tenant.
- [ ] SQL/handlers never accept raw client IDs as sufficient authority.
- [ ] Foreign-key cascades and shared structures tested against over-deletion.
- [ ] Object versions, replicas, locks, and thumbnails accounted for.
- [ ] CDNs, caches, and signed URLs verified against stale access.
- [ ] Warehouses, BI, CDC, and backfills blocked from resurrecting rows.
- [ ] AI embeddings, features, and outputs evaluated for personal linkability.
- [ ] Vendors/subprocessors contract-tested with real evidence tracking.
- [ ] `202 Accepted` never marked `verified`.
- [ ] Backup restores replay deletion and restriction events safely.
- [ ] Logs and audits verified clean of unnecessary PII, tokens, and ID documents.
- [ ] Test fixtures, sandboxes, and QA logs governed by dedicated lifecycles.
- [ ] Suites balance positive ("deleted properly") and negative ("no wrongful deletion") tests.
- [ ] Fault injection exercised across workers, brokers, vendors, DBs, and backups.
- [ ] Dashboards track coverage, `verified` vs. `pending`, backlog age, and open findings.
- [ ] Unverified gaps assign clear owners and escalation paths.
- [ ] PIA/DPIA screening completed where risk and law require.
- [ ] RACI and authorized approvers defined clearly.
- [ ] Regression suites run on policy, schema, vendor, SDK, or model changes.
- [ ] Success claims stay strictly inside **proven scope and observable boundaries**.

## 53. Common Misconceptions

**"HTTP 200 means everything is deleted."** False; it reflects only one API response.

**"Setting `deleted_at` means physical erasure."** False; rows, indexes, and backups can still survive.

**"API returning 404 proves the data exists nowhere."** False; access failure differs from data absence.

**"Delete as much as possible to be safe."** False if doing so wipes others' data or violates retention duties.

**"Soft delete, pseudonymization, and anonymization are the same."** False; identifiability and legal reach differ sharply.

**"No names means no personal data."** False; IDs, vectors, and joinable attributes can still identify people.

**"One legal hold locks the entire database forever."** False; holds require authority, narrow scope, and reviews.

**"Hold `unknown` can default to `false`."** False; review safely without auto-destruction.

**"100% unit test coverage is enough."** False; vendors, queues, restores, and E2E gaps remain untested.

**"Database transactions make all downstream steps atomic."** False; distributed targets require stateful sagas and individual tracking.

**"Retrying old delete commands is always harmless."** False; requires ID bindings, versioning, scope, and guards.

**"Any queue message saying `delete` is valid authorization."** False; authenticate producer and decision provenance.

**"DLQs need no retention rules since they are just for debugging."** False; payloads often hold personal data.

**"Deleting the origin automatically clears warehouses, CDNs, and vendors."** False; every replica needs explicit propagation.

**"Expiring a signed URL deletes already-downloaded files."** False; offline copies stay on endpoints.

**"Deleting vectors proves the model forgot the user."** False; no such automatic deduction holds.

**"Vendor `Accepted` proves deletion completed."** False; check actual execution and verification proof.

**"Backup restore testing just checks whether the app boots."** False; ensure erased and restricted data stays suppressed.

**"Signing a DPA removes the need to test vendor deletion."** False; contract text and live execution are distinct layers.

**"Logging full PII inside audits proves erasure."** False; that merely spins up a new redundant PII store.

**"Expiration always forces instant total deletion."** False; overlapping retention obligations and exceptions require evaluation.

**"Every external endpoint and immutable backup can be wiped instantaneously."** No universal technical guarantee exists.

**"Passing all tests once removes the need to retest after adding AI or new vendors."** False; architecture shifts invalidate stale test coverage.

**"A huge `completed` count proves strong privacy."** False if verification coverage is low or wrongful deletions happened.

## 54. Self-Check Questions

1. What are the core stages of a deletion workflow?
2. Why is a `200 OK` HTTP response insufficient?
3. What are the four simultaneous goals of deletion testing?
4. Why must suites verify **not deleting by mistake**?
5. How does soft delete differ from hard delete?
6. How does pseudonymization differ from anonymization?
7. Which key copies and stores must crypto-erasure tests examine?
8. Why must data lineage include deletion flows?
9. Which layers commonly hold copies outside OLTP DBs?
10. How should multi-tenant synthetic fixtures be designed?
11. Why is testing only one dummy account insufficient?
12. What should identity and authority tests verify?
13. How can IDOR cause harm in deletion endpoints?
14. When a user opts out of marketing while continuing classes, what outcome passes?
15. Why do invoices often follow different deletion logic than marketing events?
16. Should a legal hold on file F lock every file automatically?
17. How does `hold=unknown` differ from `hold=none`?
18. What is TOCTOU?
19. Why re-check live state right before executing deletion?
20. What failure does conditional updating with `record_version` stop?
21. Why do DB transactions fail to cover vendors?
22. Which failure scenarios require idempotency?
23. How must consumers validate deletion events and callbacks?
24. What privacy risks sit inside DLQs?
25. How can out-of-order events resurrect wiped profiles?
26. What can survive after deleting a single object key?
27. Does CDN purging substitute for origin authorization?
28. How can append-only warehouses retain deleted rows?
29. Why do BI CSV exports require named owners?
30. Can embeddings, risk scores, or LLM summaries count as personal data?
31. Does vector deletion prove full model unlearning?
32. What status should a vendor `202 Accepted` map to?
33. What must workflows do when a vendor stops responding?
34. How can backup restores resurrect disposed data?
35. Why run restores inside isolated environments first?
36. What minimal attributes belong inside audit events?
37. Why keep raw tokens and identity documents out of logs?
38. Does an internal RACI transfer legal liability onto QA?
39. What should tests verify on records shared by two people?
40. How do positive and negative tests complement each other?
41. Which timestamps belong in expiry boundary suites?
42. Which safety gates protect million-row bulk deletions?
43. Which blind spots persist even after passing E2E tests?
44. Why is `requests_completed` misleading alone?
45. When is PIA/DPIA screening warranted?
46. Can a request close if three targets verified while one stays `pending`?
47. Why is log sanitization part of deletion workflow testing?
48. How do rights-driven triggers differ from routine expiry?
49. Which secondary purposes must halt when keeping data under retention duties?
50. Name five forms of evidence supporting verified deletion.

**Answer Hints:**

1. Intake, identity, scope, decision, approval, execution, propagation, verification, notice.
2. Only confirms API call acceptance per contract; downstream propagation may lag or fail.
3. Decision correctness, scope completeness, execution integrity, verifiability.
4. Neither third-party data nor legally retained subsets may be wiped accidentally.
5. Soft delete hides/flags rows; hard delete removes records from that storage layer.
6. Pseudonymous data stays linkable; true anonymization breaks identifiability under context and criteria.
7. Key copies, KMS backups, plaintext caches, shared keys, vendor key exports.
8. Deletions must fan out across copies rather than stopping at origin stores.
9. Object storage, caches, search, logs, queues, warehouses, AI stores, vendors, backups.
10. Two tenants, synthetic users sharing secondary attributes, linked targets/relationships.
11. Misses cross-tenant leaks and shared-record bugs.
12. Verified subject/representative, valid tokens, tenant lock, anti-enumeration, server-side authorization.
13. Lets unauthorized users delete accounts belonging to others.
14. Halts/restricts marketing in scope without disrupting valid login authentication.
15. Independent statutory or contractual retention obligations often apply.
16. No; holds remain tightly scoped.
17. `Unknown` demands safe verification, never defaulting to `false`.
18. State changing between check time and execution time.
19. To catch late-arriving legal holds or policy changes.
20. Prevents acting on stale snapshots of records.
21. External services sit outside single database physical transactions.
22. Duplicate user clicks, network retries, worker crashes, duplicated callbacks.
23. Verify signatures/auth, operation ref, tenant, version, and active decision.
24. Prolonged PII storage, unsafe event replays, overly broad engineer access.
25. Late create/backfill events arriving post-delete can re-insert wiped rows.
26. Non-current versions, delete markers, replicas, and thumbnails.
27. No; open origins keep repopulating caches on miss.
28. Missing CDC deletes, staging tables, marts, and unrefreshed materialized views.
29. Exports become detached copies immune to source deletion.
30. Yes, whenever linkable to or revealing inferences about individuals.
31. No; weights and training artifacts need separate evaluation.
32. `ACCEPTED` / `PENDING`—never `VERIFIED`.
33. Bounded retry, open findings/escalation, preserve partial status.
34. Restoring snapshots older than deletions without replaying restriction ledgers.
35. Stops suppressed records/permissions from leaking live before reconciliation finishes.
36. Operation, target, policy, actor, time, state, evidence ref, minimal exceptions.
37. Avoids creating unauthorized PII/secret caches.
38. No; RACI defines operational ownership only.
39. Selective field scrubbing preserving the co-owner's rights and access.
40. Positive tests prove eligible flows succeed; negative tests prove prohibited actions fail safely.
41. Pre-deadline, exact boundary, post-deadline, timezones, and clock skew.
42. Policy checks, hold guards, dry-runs, approvals, batch caps, canaries, verification, remediation.
43. Out-of-control endpoint copies and model weight internals.
44. Omits scope coverage, partial gaps, and verification quality.
45. Where risk and law require—especially high-volume automation, sensitive data, or AI.
46. No; stays open/partial unless backed by a documented scope-validated exception.
47. Deletion endpoints themselves risk writing raw PII or tokens into logs.
48. Rights can demand action prior to routine retention expiry under distinct rules/exceptions.
49. Marketing, profiling, unrelated exports, and secondary AI training.
50. Decision/scope records, per-target status, negative read tests, vendor proof, restore checks, audit/exception trails.

## 55. Takeaways

- **A deletion workflow is more than a Delete button:** test intake, identity, scope, decisions, exceptions, execution, propagation, and verification together.
- **Two halves of accuracy:** eligible data cannot continue processing out of scope, and third-party or mandatorily retained data never gets deleted accidentally.
- **Test oracles verify per-target reality**, never stopping at HTTP `200`, `deleted_at`, or vendor `202 Accepted`.
- **State machines distinguish requested, decided, applied, pending, verified, and denied/held**; never close cases while mandatory targets remain unverified.
- **Identity, tenant isolation, legal holds, multi-purpose separation, and shared records** anchor critical negative tests.
- **TOCTOU, idempotency, record versions, retries, DLQs, and out-of-order events** form the core of distributed deletion safety.
- **Databases, object versions, CDN/caches, logs, warehouses/BI, AI stores, vendors, and backups** each demand dedicated lineage-based tests.
- **Restores must never resurrect erased data or revoked permissions**; enforce reconciliation and negative access checks.
- **Privacy by Design cuts copy sprawl upfront**; fixtures, logs, and audits must stay minimized too.
- **Evidence must state exact scope, exceptions, pending items, and limits**, avoiding sweeping "deleted everywhere" claims without proof.
- **Subject rights, retention duties, PIA/DPIAs, and local laws** demand activity-specific assessment rather than treating technical examples as legal rulings.

Closing question: **"When a learner requests erasure or data finishes its purpose, can engineering actually prove the right person, right purpose, right copies, right exceptions, zero collateral deletions, zero restore resurrection, and verifiable downstream outcomes—rather than merely saying 'the `DELETE` command ran cleanly'?"**
