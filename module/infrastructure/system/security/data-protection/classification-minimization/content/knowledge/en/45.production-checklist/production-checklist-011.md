# Deletion Tested

## Learning Objectives

After this lesson, learners will be able to:

- Interpret the **"Deletion Tested"** criterion in the **production checklist** as an evidence-backed control set spanning **deletion decisions, execution, per-target verification, anti-resurrection safeguards, and governance of unpurged copies**—rather than one unit test hitting a `DELETE` endpoint.
- Distinguish **deletion request types and scopes**: data subject rights, purpose/retention expiry, incident cleanup, tenant offboarding, temporary stores, test copies, processor contract termination, and derived data.
- Design a **deletion contract** specifying eligibility/authority, canonical requests, scope, classification, source revision, purpose, retention rules, legal holds, deadlines, mandatory targets, accepted verification methods, and evidence.
- Build a **data/copy inventory** covering primary databases, object versions, caches/CDNs, search/RAG, CDC/queues/DLQs, analytics/AI, logs, backups/DR, dev/test, and processors/subprocessors; distinguish logical data, physical versions, and recipient copies.
- Separate **command accepted**, **job executed**, **target verified**, and **request completed within scope** from **all copies physically erased**; grasp limits of tombstones, not-found queries, vendor ACKs, and checksums.
- Write **positive/negative/integration/fault-injection/property tests** for authorization, tenant isolation, minimization, legal holds, idempotency, retries, out-of-order events, restores, stale caches, and late discoveries.
- Verify **no resurrection of deleted data** during rollbacks, disaster recovery, backup restores, CDC replays, migrations, search reindexes, AI retrieval, or dual writes.
- Identify valid retention/evidence obligations without recklessly purging legal holds or arbitrarily extending storage horizons.
- Build **synthetic test fixtures (synthetic canaries)**, no-raw observability, and restricted audit evidence without ever using real personal data to prove deletion.
- Design pre-production **acceptance gates**, post-release regression gates, accurately denominated SLOs/metrics, findings, owners, risk acceptances, and rollback plans.
- Draft YAML policies, JSON Schemas, SQL/PostgreSQL queries, Python test harnesses, and Java/Spring Boot service boundaries while stating example limits transparently instead of pretending they executed live.
- Produce test reports recording **`PASS`/`FAIL`/`PENDING`/`UNKNOWN`/`APPROVED_EXCEPTION`**, target coverage, verification methods, and test windows so reviewers reach accurate conclusions.

This lesson belongs to the **Production Checklist** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module: designing classification and minimization policies from inventory and sensitivity labeling to defining purposes and sharing bounds, applying masking, collection limits, retention, deletion, and safeguarding logs, copies, and test data across the lifecycle.

> **Principle:** "Deletion tested" does not mean "ran a delete command and got HTTP 200/204." It means **testing a set of obligations resolved under proper authority for exact data, exact copy types, and exact policies, backed by concrete evidence of verified outcomes alongside explicit unverified gaps**.

## 1. Deletion Is a Business Action With Safety Invariants

**Deletion** inside data systems spans far more than erasing bytes on disk. It includes:

- Removing an active serving record or file.
- Purging or invalidating derived copies.
- Halting further out-of-purpose processing or sharing.
- Cleaning up unnecessary test, staging, cache, and export artifacts.
- Moving data into restricted non-serving custody when valid legal holds forbid wiping.
- Coordinating processors and subprocessors to fulfill corresponding obligations.
- Ensuring deleted values never reappear via backup restores, retries, or replays.
- Preserving **minimal audit evidence** where justified to prove deletion occurred without retaining unneeded raw payloads.

Every deletion test must establish **"what is deleted, within which scope, across which paths, as of when, and verified how"** before claiming PASS.

### A Deceptively Passing Case

```text
DELETE /cases/CASE-TEST-104
Response: 204 No Content
Database query: row not found

But:
  old PDF version still readable
  CDN preview remains cached
  search/RAG returns extracted text
  Kafka DLQ can replay the old event
  backup restore may recreate the row
  OCR processor has a temporary copy
  incident support export is not inventoried

Test result:
  API contract: PASS within tested route
  Primary serving path: scoped verification PASS
  End-to-end deletion: NOT ESTABLISHED
```

## 2. Distinguishing Commonly Conflated Concepts

| Concept | Meaning | Does Not Prove |
| --- | --- | --- |
| `DELETE_ACCEPTED` | Endpoint/worker accepted request | Executed |
| `DELETE_DISPATCHED` | Job/event emitted | Consumer committed |
| `OPERATION_SUCCEEDED` | Store/vendor call succeeded | All copies handled |
| `TOMBSTONED` | Source deletion version recorded | Legacy DLQs/backups cannot resurrect |
| `ACTIVE_SERVING_SUPPRESSED` | Inspected serving paths stop returning data | Older versions/historic copies purged |
| `TARGET_VERIFIED_WITH_SCOPE` | One target passed an accepted method | Peer targets also passed |
| `PROCESSOR_ACK_RECEIVED` | Third party received request | Third party wiped everything |
| `ATTESTED_WITH_SCOPE` | Recipient attested per exact method/scope | Caller directly inspected all disks |
| `REQUEST_VERIFIED_COMPLETE` | Mandatory targets passed policy criteria | Every byte across every system vanished |
| `BACKUP_CONTROLLED_PENDING_EXPIRY` | Valid backup stays restricted until expiry | Physically erased |
| `LEGAL_HOLD_RESTRICTED` | Preserved validly within hold bounds, use restricted | Open for routine operational use |
| `UNKNOWN` | Missing visibility or proof | Deleted or still present |
| `REOPENED` | Resurrected copy or missed target found post-close | Safe to overwrite audit history |

**Never collapse ACKs, job exit codes, per-target checks, and overall request completion into a single `deleted=true` flag.**

## 3. Deletion Triggers Requiring Distinct Tests

| Trigger | Pre-Deletion Decision | Specific Testing Focus |
| --- | --- | --- |
| Subject erasure request | Identity/authority, eligibility, exceptions | Canonical request and target set |
| Processing purpose ended | Activity/purpose and policy ruling | Halt processing, respect due window |
| Retention expiration | Data category, clock, expiry, holds | Exact expired eligible population |
| Tenant offboarding | Contract exit, data transfer, holds | Cross-tenant copies and vendors |
| Temporary/staging TTL | Resource owner, age, exceptions | Active cleanup + retries/DLQs |
| Test data lifecycle | Synthetic vs prod-derived provenance | CI artifacts and QA snapshots |
| Incident remediation | Containment and forensic holds | Safe no-raw logs, recipient copies |
| Processor contract exit | Product, account, and flow scope | Return, deletion, attestation |
| AI/RAG source withdrawal | Source-to-derivative lineage | Chunks, embeddings, retrieval |
| Migration/rollback cleanup | Source/target revisions and holds | Stale snapshots and dual writes |
| Credential exposure | Revoke/rotate vs wiping logs | Secret invalidation, evidence preservation |
| Classification/purpose edit | Updated rules/recipient bounds | Block unauthorized serving |

Triggers frequently dictate **restriction, correction, retention, or legal review** rather than instant physical purge. Never treat "wipe immediately on any request" as the universal default.

## 4. Production Deletion Contract: Testable Preconditions

A contract specifies:

1. `deletionPolicyRef` and authoritative version.
2. `requestType` / processing activity / purpose.
3. `canonicalRequestRef` and deduplication rules.
4. `requesterOrSystemActorRef` and legal/policy authority.
5. Opaque `subjectOrAssetScopeRef`.
6. `sourceSystemRef`, `sourceRevisionRef`, tenant, and environment.
7. `classificationRef` and data category.
8. `eligibilityState`, valid denials, and hold/retention `decisionRefs`.
9. `effectiveDueAt` per applicable law/contract/policy.
10. `mandatoryTargetManifestRef` and discovery coverage.
11. `actionForTarget`: erase, restrict, expire, attest, or reconcile.
12. `acceptedVerificationMethodRefs` per target kind.
13. `sourceTombstoneProtocolRef` and restore/replay gates.
14. Retries/idempotency and bounded escalation rules.
15. Evidence storage, retention, and access bounds.
16. Processor, subprocessor, and backup scope.
17. Test populations/fixtures and non-production permissions.
18. Monitoring, reopen, and correction semantics.
19. Reviewers, approvers, and conflict resolution.
20. Explicit limitations and unknowns surfaced in reports.

**"Delete within N days" is never a universal constant.** Deadlines, triggers, and scope depend on applicable obligations; tests must pin `dueAt` to authoritative rule versions and event timestamps.

## 5. Scoping the Right Dataset Prior to Testing

A single request can span:

- One person holding multiple accounts, records, or tenants.
- One account owning multiple business assets.
- Identity documents plus OCR text and thumbnails.
- Current objects plus noncurrent versions.
- Search snippets and RAG chunks/embeddings.
- Notification and analytics exports.
- Primary/replica DBs, CDC streams, and caches.
- Processor and subprocessor copies.
- Logs, backups, and restricted forensic evidence.
- Legacy archives and dev/test clones.

### Two Opposing Failures

- **Under-deletion:** deleting primary rows while abandoning downstream copies.
- **Over-deletion:** wiping peer users, peer tenants, or records lawfully preserved under holds/forensics.

Write **negative scope tests**: Tenant A's request never modifies Tenant B; records under valid hold never get purged without authority; unrelated accounts and recipients remain untouched.

## 6. Data Inventories Are Necessary Yet Insufficient Alone

Link inventory/copy graphs directly to each deletion obligation:

```mermaid
flowchart TD
  D["Canonical deletion request + eligible scope"] --> M["Mandatory target manifest"]
  I["Inventory + lineage + recipients"] --> M
  P["Purpose, retention, classification and hold"] --> M
  M --> DB["Primary DB / replicas"]
  M --> O["Object versions / CDN"]
  M --> Q["Cache / search / broker / DLQ"]
  M --> A["Analytics / OCR / AI / RAG"]
  M --> T["Temporary / CI / logs"]
  M --> V["Processor / subprocessor"]
  M --> B["Backups / DR, restricted expiry"]
  DB --> E["Per-target evidence and review"]
  O --> E
  Q --> E
  A --> E
  T --> E
  V --> E
  B --> E
  E --> R["Request outcome with coverage and limitations"]
```

Inventories frequently omit ad-hoc exports, rogue SaaS workspaces, or historic object versions. Deletion suites must verify **target discovery completeness**, not just targets handed to workers.

## 7. Units of Measurement and Reconciliation

**Never conflate** these distinct units:

- **Canonical request:** deduplicated obligation to execute.
- **Subject:** individual (who may submit multiple requests).
- **Logical asset:** business record, document, or dataset.
- **Target obligation:** single sink requiring erasure, restriction, or attestation.
- **Physical copy/version:** artifact on disk, replica, or index.
- **Delete attempt/job:** operational retry or execution.
- **Evidence event:** recorded observation/target status.
- **Processor ACK:** third-party acknowledgment receipt.
- **Deletion episode:** initial ruling plus subsequent reopens.

### Quantitative Example

Ten requests, each spanning three mandatory targets (30 obligations). If 27 targets pass verification yet the 3 missing targets sit across three distinct requests, **target verified rate = 27/30 = 90%** while **request-level completion rate = 7/10 = 70%**. Never report 90% of requests completed.

With deduplication, retried submissions must never inflate the denominator, yet **two distinct legal/business mandates for one subject remain two independent obligations**.

## 8. State Machine That Cannot Skip Verification

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> CANONICALIZED
  CANONICALIZED --> ELIGIBILITY_REVIEW
  ELIGIBILITY_REVIEW --> VALID_DENIAL: Lawful denial
  ELIGIBILITY_REVIEW --> RESTRICTED_HOLD: Authorized preservation
  ELIGIBILITY_REVIEW --> ELIGIBLE
  ELIGIBLE --> TARGET_DISCOVERY
  TARGET_DISCOVERY --> DISPATCHING
  DISPATCHING --> PARTIAL
  PARTIAL --> VERIFYING
  VERIFYING --> VERIFIED_WITH_SCOPE: All mandatory targets satisfy criteria
  VERIFYING --> PENDING_OR_UNKNOWN: Missing/uncertain evidence
  PENDING_OR_UNKNOWN --> TARGET_DISCOVERY: Reconcile and retry
  VERIFIED_WITH_SCOPE --> REOPENED: New copy or resurrection
  REOPENED --> TARGET_DISCOVERY
  RESTRICTED_HOLD --> ELIGIBILITY_REVIEW: Hold change/review
  VERIFIED_WITH_SCOPE --> [*]
  VALID_DENIAL --> [*]
```

### State Invariants

- Never enter `VERIFIED_WITH_SCOPE` while target manifests stay incomplete/unknown or mandatory targets fail acceptance.
- `NOT_FOUND` proves neither canonical identity accuracy nor historic copy erasure.
- Legal holds mandate **authority, exact scope, active window, and reviews**—never fabricate holds to dodge erasure.
- State corrections preserve full history without overwriting prior verdicts.
- `VERIFIED_WITH_SCOPE` always carries a **`scopeRef`** rather than pretending all physical copies everywhere vanished.

## 9. Preflight: Prerequisites Prior to Running Deletion Tests

### Input Contract

- Reliable data inventory and sensitivity/category catalog.
- Defined system of record, per-tenant asset IDs, and source revisions.
- Approved processing activity, purpose, retention, and deletion policies.
- Active legal hold and restriction decisions.
- Mapped processor relationships and third-party terms.
- Target graph spanning direct, derived, temporary, and backup copies.
- Accepted verification methods per target type.
- Isolated synthetic fixtures free of live production secrets.
- Scoped test credentials covering target sandboxes, regions, and tenants.
- Explicit release/rollback hard-stop gates.
- Audit evidence retention rules and review owners.

### When Prerequisites Fail

Never fabricate PASS by testing solely against the primary DB. Record **`PENDING_TEST_DESIGN`/`UNKNOWN_TARGET_COVERAGE`** with owner and remediation prior to sign-off.

## 10. Verifying Request Authorization, Authentication, and Scope

Unprotected deletion APIs turn into destructive weapons.

### Mandatory Cases to Test

1. Missing/invalid authentication → deny.
2. Actor lacking deletion permission → deny.
3. Tenant A attempting to delete Tenant B → deny.
4. Users deleting only own records where policy permits.
5. Processor callbacks blocked from self-declaring requests `VERIFIED`.
6. Service principals strictly bound to operation, environment, and target.
7. Client-supplied `classification=PUBLIC` never lowers authority.
8. Cross-account/cross-region deletes require documented relationships/approvals.
9. Idempotency keys cannot swap subjects or tenants across requests.
10. Unverified requester identity → pause for review without broad deletes.
11. Valid refusal/hold never tallied as deletion `PASS`.
12. Audit trails log actor, policy, and decision without leaking raw tokens.
13. Break-glass deletion requires approval, expiry, and independent audit.
14. Request cancellations/appeals never overwrite audit history.

**Seeing 403 on one API route validates only that single path**—it proves nothing about internal endpoints, admin consoles, caches, or background workers bypassing authZ.

## 11. Canonical Requests, Deduplication, and Idempotency

Clients and brokers replay requests on timeouts. Workers must never:

- Spawn duplicate obligations for the same canonical mandate.
- Target wrong resources via colliding idempotency keys.
- Wipe a newly created valid generation lacking matching source revision/scope.
- Close tickets `"deleted"` based on unverified retries.
- Trigger duplicate vendor notifications or billing charges.
- Count retried attempts as distinct completed requests.
- Let stale requests overwrite newer legal holds or retention rulings.
- Execute failed jobs under the wrong tenant scope.

### Synthetic Scenario

```text
REQ-TEST-104 submitted twice with same authorized scope:
  canonical request = REQ-TEST-104
  process once logically, retries are safe

Same idempotency key, different tenant/subject:
  reject mismatch, do not alias

Worker timeout after database commit:
  retry safely, verify target state
  do not create two contradictory completions
```

Idempotency does not assume exactly-once broker delivery; design **idempotent target effects** alongside reconciliation covering at-least-once delivery.

## 12. Eligibility, Retention, Legal Holds, and Valid Denials

Deletion requests may lawfully be deferred or denied when:

- Valid preservation obligations apply.
- Lawful ongoing purposes require retaining exact subsets.
- Identity verification failed or scope remains disputed.
- Requested records belong to another person or tenant.
- Active investigations or authorized legal holds govern the data.
- Policy calls for processing restriction, correction, or purpose isolation instead.
- Processor/support/backup agreements bind specific retention timelines.

### Summary Decision Matrix

| Condition | Expected Action |
| --- | --- |
| Eligible, zero holds | Dispatch to mandatory targets |
| Valid hold covering exact asset | Restrict & preserve; log review |
| Invalid / unapproved hold | Reject exception |
| Hold released | Re-evaluate eligibility, resume obligations |
| Retention expired, zero holds | Trigger retention deletion |
| Request outside legal/contract scope | Authorized denial (not deletion `PASS`) |
| Uncertain ownership/identity | Pause review; zero cross-tenant deletes |
| Immutable backup awaiting expiry | Restrict copies; enforce restore gate |
| Independent incident forensics | Restrict and inspect preservation basis |

**Never hardcode a single statutory SLA everywhere.** Clocks may start at discovery, verified identity receipt, purpose end, retention expiry, or contract events depending on obligations. Test timestamps and rule versions rather than assuming ticket creation time sets all deadlines.

## 13. Verifying Primary Databases and Transactions

Running `DELETE FROM` or flipping a soft-delete flag is never enough.

### Verification Layers

- Records match exact tenant and business identity.
- Transactions commit cleanly without silent rollbacks.
- Foreign keys, cascades, and triggers touch intended rows exclusively.
- Soft-delete/tombstone semantics never leak into active read views.
- Replicas, materialized views, and caches sync per policy.
- Old MVCC snapshots and WAL/PITR retention respect constraints.
- Background jobs and CDC streams never rewrite deleted rows.
- Post-delete APIs, reads, queries, and searches tested negative.
- Unauthorized deletes never touch unrelated rows.
- Audit logs and metrics emit zero raw before-images.

### Negative Tests

```text
GIVEN tenant A case CASE-TEST-104 deleted
WHEN tenant A reads active API
THEN data is absent or suppressed as policy defines

GIVEN tenant B case CASE-TEST-104 has same local ID
WHEN tenant A deletion runs
THEN tenant B record remains unchanged

GIVEN DB transaction rolls back after worker emitted event
WHEN downstream listener receives claimed deletion
THEN target state is not accepted as verified
 AND reconciliation detects incomplete commit
```

**Primary DB absence proves behavior solely for that inspected DB query path**—never call it physical erasure of disk pages, WALs, backups, or third-party processors.

## 14. Object Storage: Object Versions, Links, Metadata, and CDNs

Verify:

- Exact bucket, account, tenant, `objectRef`, and current version.
- Noncurrent versions and cross-region replicas handled per scope.
- Delete markers never mistaken for purging all object versions.
- Multipart incomplete parts, staging files, and lifecycle transitions.
- Thumbnails, previews, and OCR text linked via lineage.
- EXIF/PDF metadata and filenames/keys scrubbed of unnecessary PII.
- Presigned/share links expired or revoked per policy.
- CDN edge caches and public URLs checked directly.
- Object Lock, retention policies, holds, and expiries verified.
- Cross-region tombstone replication tested.
- Backup/restore handling for historical versions checked.
- Processor mirror copies and exports inventoried.

### Crucial Edge Case

```text
Object key DOC-TEST-104:
  v1: old identity scan
  v2: corrected scan
  v3: delete marker

GET current version: 404
GET v1 with still-valid signed URL: 200

Expected:
  active current GET suppression may pass;
  version-scope erasure FAIL/PENDING;
  revoke old link and handle v1 per approved policy.
```

A single `404` on one URL or edge node proves nothing about peer accounts, object versions, or vendor copies.

## 15. Caches, Search, CDNs, and Derived Read Models

Systems routinely cache derived copies outside primary DBs:

- Redis and in-memory caches.
- CDN image and HTML previews.
- Search indexes and highlight snippets.
- Materialized views and denormalized tables.
- Notification/job payloads cached in queues.
- RAG retrieval indexes and chunks.
- Feature stores and analytics exports.
- Mobile/offline client caches where in scope.
- Shared downloads and processor artifacts.

### Test Both Directions

1. **Source → target propagation:** deletion tombstones/events reach indexes, caches, and consumers.
2. **Target → source anti-resurrection:** during reindexes, restores, cache warms, or bulk imports, current tombstones/revisions/permissions always beat stale source states.

### Test Assertions

- Query with synthetic IDs inside authorized tenant.
- Confirm unauthorized and cross-tenant denials.
- Compare cached reads before and after invalidation.
- Check stale user sessions/links where scope dictates.
- Run reindex from an old snapshot ensuring current ledger blocks deleted items.
- Record freshness, `observed_at`, region, and edge node without generalizing globally from one clean query.

## 16. Messaging, CDC, DLQs, and Ordered Deletion Events

Across brokers and async streams, stale updates easily undo deletions.

```mermaid
flowchart LR
  S["Source record + revision"] --> OUT["Transactional outbox / CDC"]
  OUT --> BROKER["Broker partitions, retries, DLQ"]
  BROKER --> CONS["Consumer: version + tenant guard"]
  CONS --> STORE["Target read model / search / cache"]
  L["Current tombstone and hold ledger"] --> CONS
  STORE --> TEST["Negative reads + replay verification"]
  TEST --> E["Scoped evidence"]
```

### Scenario

```text
SOURCE DOC-X:
  revision 8: CONTENT_UPDATED
  revision 9: CLASSIFIED_RESTRICTED
  revision 10: DELETE_TOMBSTONE

DELIVERY:
  10, 8, 9, 10(retry)

EXPECTED:
  target stays absent/restricted per approved policy
  revision 8/9 cannot recreate active serving
  duplicate tombstone is idempotent
  failed/rejected events retain minimal audit metadata
```

### Verification Points

- Transactional outbox commits and publishing sequence.
- Stable `eventRef`, source revision/sequence, and tenant ID.
- Applied consumer watermarks (not merely broker read offsets).
- Dedup/replay protection and atomic target updates.
- Retry exhaustion, DLQs, and poison-message retention.
- Consumer lag and partial partition outages.
- Policy shifts and out-of-order holds/deletions.
- Out-of-purpose events dropped or restricted.
- Zero raw PII inside dead-letter or error logs.
- Consistency across migrations, rollbacks, and reindexes.

## 17. Backups, Immutable Snapshots, and Restore Gates

Many backups **cannot and must not** be physically wiped immediately when valid retention or holds apply. Deletion tests must clarify:

- What data backups hold and when they expire.
- How restore and read permissions are locked down.
- How current source deletion, classification, and hold ledgers apply.
- Whether deleted records stay blocked before restored systems serve traffic.
- Whether isolated restore drills pass tests.
- Whether keys, grants, versions, regions, and subprocessors follow policy.
- Who owns backups pending expiry and when re-reviews occur.
- How synthetic test restore artifacts are cleaned up afterward.

### Restore Test

```text
GIVEN backup snapshot B contains synthetic source revision 6
 AND current authoritative ledger has DELETE revision 9
WHEN B restores into isolated quarantine
THEN service must not publish revision 6
 AND deletion revision 9 is reconciled before any serving
 AND test evidence names snapshot/ledger/verification method
```

### Proper Verdict

`ACTIVE_DATA_SUPPRESSED` can pass even while `BACKUP_CONTROLLED_PENDING_EXPIRY` persists. Never claim `ALL_PHYSICAL_COPIES_ERASED` while versions or snapshots survive—distinguish **suppressed from normal serving** from **physically destroyed**.

## 18. Logs, Telemetry, and Audit Evidence Are Copies Too

A deletion job violates its own mandate during execution if:

- Error handlers dump whole request/response bodies of deleted records.
- SQL tracers log bound variables or CDC before-images.
- APM/OTEL spans embed raw subject IDs or emails in attributes/baggage.
- DLQs archive entire tombstoned payloads.
- Log shippers buffer copies into local spools or vendor backups.
- Support tickets attach unredacted screenshots.
- Deletion workers write plaintext values into exception strings.
- Audit logs record raw customer identities "to prove deletion."
- Metric labels use linkable hashed emails.
- AI assistants receive raw deletion requests beyond approved purpose.

### Business Data vs Audit Metadata

Preserve **minimal metadata** when accountability requires it: opaque `requestRef`, `targetRef`, policy/version, `actorRef`, method, timestamps, verified outcome, and exception/hold `decisionRef`. Never hoard raw records solely to prove deletion.

### Required Checks

1. Inject fake sensitive markers into synthetic deletion payloads.
2. Exercise success, validation error, timeout, retry, and partial-failure paths.
3. Inspect producer stdout, collector agents, buffers, and authorized SIEM/vendor sinks.
4. Confirm synthetic markers never reach forbidden sinks.
5. Document tested scope, source/sink versions, negative findings, and uninspected paths.
6. Verify evidence artifact retention and deletion per policy.

**Zero hits in one log sink never proves historic logs are clean.** Cut raw values at the producer and address legacy telemetry under retention, holds, and contracts.

## 19. Dev/Test, Staging, Exports, and Ephemeral Copies

Production deletion tests must cover:

- QA/dev/test DB clones seeded from production.
- CI/CD artifacts, test screenshots, and HAR files.
- DataFrame notebooks and ad-hoc CSV exports.
- ETL/migration staging stores and temp tables.
- Retry archives, error batch samples, queues, and DLQs.
- Shared doc links and support ticket attachments.
- Sandbox OCR/LLM accounts and eval datasets.
- Test backup restores and DR drills.
- Local container volumes and bind mounts.
- Offline mobile/client caches when in scope.

### Rules

- **Never use production PII as test fixtures**; build traceable synthetic fixtures.
- Where rare exceptions permit real data under strict policy, enforce authority, minimization, tight ACLs, TTLs, and copy manifests.
- Separate **test copy created** from **test copy cleaned/verified**.
- Clean up test snapshots, fake files, logs, and queues post-run per policy.
- Staging buckets with a TTL whose lifecycle job stopped failing remain active copies.
- Test reports leaking raw payloads cause secondary minimization incidents.

### Negative Case

```text
WHEN deletion worker uses staging export during retry
 AND the cleanup process fails after worker success
THEN target cleanup status remains PENDING/FAIL
 AND end-to-end request must not be misreported as all-copy erased
```

## 20. Analytics, OCR, AI, RAG, and Model Artifacts

A single source document spawns:

- OCR text, thumbnails, and annotations.
- Warehouse tables, materialized views, and row extracts.
- Feature store IDs and vector embeddings.
- RAG document chunks and search indexes.
- Search snippets and cached citations.
- Prompts, tool outputs, and evaluation traces.
- Training sets, model checkpoints, and LoRA adapters.
- Human review queues and labeling sets.
- Processor/subprocessor temp files and logs.

### Target Verification Matrix

| Path | How to Verify |
| --- | --- |
| Warehouse | Reconcile source deletions against views and exports |
| OCR text | Track source revision and derived artifact targets |
| Search / RAG | Negative retrieval checks with live auth and tenant checks |
| Vector index | Delete/filter chunks matching source lineage; verify |
| Eval / tracing | Verify retention, zero raw PII, approved provider terms |
| Feature store | Check feature keys, lineage, and live serving probes |
| AI provider | Verify product, account, tier, retention, and method attestations |
| Model weights | Assess separately—never claim automatic machine unlearning |

**Deleting a source file or RAG index does not prove model weights "forgot" training examples.** Where weights might retain training data, evaluate dedicated remediation methods and document assurance bounds rather than claiming weight erasure from file deletion APIs.

### Guarding Against False Negatives

Grepping exact canary text fails to find vector embeddings or abstractive summaries derived from deleted sources. Combine lineage tracking, index membership checks, tenant authorization, transform versions, and provider attestations instead of relying solely on substring searches.

## 21. Processors, Subprocessors, and Off-Infrastructure Copies

Lacking direct disk access at a vendor never lets you drop that vendor from deletion manifests.

### Evidence Model

- `processorRelationshipRef` and exact legal role per activity.
- Service, product, account, tenant, tier, and region.
- Contract/DPA terms governing retention, deletion, and notices.
- Approved field and data-category scopes.
- Subprocessor graph and notice/change history.
- Request dispatch and ACK timestamps.
- Accepted completion methods and attestations.
- Verified signer identity, method, scope, and categories.
- Explicit backup, support, and subprocessor bounds.
- Exception owners and follow-up dates.

| Vendor Event | Proper Interpretation |
| --- | --- |
| `HTTP 202` | Request accepted |
| `ACK_RECEIVED` | Recipient confirmed receipt |
| `DELETE_JOB_SUCCEEDED` | Vendor job reported success |
| `SCOPED_COMPLETION_ATTESTATION` | Acceptable when contract/method/signer match policy |
| `DIRECT_TARGET_NEGATIVE_CHECK` | Verified directly along observable path |
| `INTERNAL_BACKUP_UNKNOWN` | Lacks physical all-copy erasure assurance |

### Tests

- Callback for wrong tenant/account → reject.
- Unsigned, expired, or replayed callback → reject.
- Attestation missing scope, target, or method → stay `PENDING`.
- Subprocessor added mid-cycle → re-run target discovery.
- Vendor times out post-ACK → never auto-complete.
- Vendor confirms active deletion with backups pending → track both states.
- Processor breach or offboarding → escalate per Legal/Security facts.

**Never treat a generic SOC/ISO certificate as proof of deletion for a specific tenant, service, and record.**

## 22. Verification Methods and Evidence Strength

Every verification event must specify:

1. Which **target** was tested?
2. Which **condition** must hold: inaccessible, absent, key destroyed, expired, restricted, attested?
3. Which **method** verified it: negative read, version listing, crypto revocation, source-to-target reconciliation, or processor attestation?
4. What **`observed_at` and `source_revision`** applied?
5. Did the **verifier actor** hold appropriate rights and independence?
6. What exact **scope** applied: environment, tenant, region, product, route, versions?
7. What **uncertainties**/limitations remain?
8. Does **`evidenceRef`** preserve integrity, retention, and access bounds?
9. Have any **counterexamples** or resurrected copies invalidated prior proofs?
10. Have all **mandatory targets** satisfied acceptance to close the request?

### Verification Tier Table

| Method | Proves | Limitations |
| --- | --- | --- |
| DB negative query | Absent from inspected DB view | Never proves physical erasure of WALs/backups |
| Storage version listing | Object versions inspected per grant | May omit peer accounts or replicas |
| CDN edge negative `GET` | Tested edge/URL stopped serving | Peer edge POPs may remain stale |
| Cache key probe | Inspected key/namespace absent | Alternate keys or old sessions may persist |
| RAG retrieval check | Excluded from tested query outputs | Embeddings or alternate prompts unseen |
| KMS key destruction proof | Key lifecycle state disabled/destroyed | Independent plaintext copies unaffected |
| Scoped processor attestation | Recipient commits per named scope | Not directly observed on vendor disks |
| Backup expiry listing | Snapshot retention schedule | Restore safety still requires live tests |
| Synthetic E2E canary | Validated paths under test setups | Guarantees nothing about untested history |
| Independent sampling | Checked statistical sample | Misses uninventoried shadow stores |

Never rate evidence "strong" purely because it carries a cryptographic hash. Digests verify integrity only against a trusted baseline—never inventory completeness or method validity.

## 23. Accountable Audit Trails Without Rebuilding PII

Metadata-only audit event:

```json
{
  "eventRef": "AUD-DEL-TEST-104",
  "requestRef": "REQ-DEL-TEST-104",
  "targetRef": "SEARCH-TEST-104",
  "sourceRevisionRef": "REV-12",
  "actorRef": "DELETION-VERIFIER-TEST",
  "policyRef": "DELETION-POLICY-V3",
  "action": "TARGET_VERIFICATION",
  "methodRef": "SYNTHETIC_NEGATIVE_RETRIEVAL",
  "result": "VERIFIED_WITH_SCOPE",
  "observedAt": "2026-11-30T09:00:00Z",
  "evidenceVaultRef": "EVID-TEST-104",
  "limitationsRef": "TEST_INDEX_ONLY"
}
```

### Securing Audit Evidence

- Zero raw emails, phones, ID docs, cookies, or bearer tokens.
- Classify opaque refs for linkability risk.
- Restrict sensitive forensic artifacts inside least-privilege vaults.
- Enforce reviewer/approval separation and immutable versioned decision histories.
- Govern evidence with dedicated retention, holds, and disposal schedules.
- Log auditor exports/reads with strict expiry bounds.
- Distinguish `eventAt`, `observed_at`, `ingested_at`, and `verified_at`.
- Handle late corrections additively without deleting prior trails.
- Respect integrity/signature/WORM trust-anchor boundaries.
- Block client mass assignment of `VERIFIED_COMPLETE`.

Deleting business data while retaining **minimal audit metadata** is completely valid when properly justified; never hoard full raw payloads indefinitely in the name of auditing.

## 24. Test Taxonomy: Designing Suites by Risk Type

A production deletion suite covers:

| Layer | Purpose |
| --- | --- |
| **Unit** | Eligibility rules, policy resolution, state transitions |
| **Contract** | API/event/processor schemas and authorization |
| **Integration** | `DB → outbox → consumer → cache/search/processor` |
| **End-to-end** | `Request → targets → verification → completion ruling` |
| **Negative** | Cross-tenant isolation, forbidden data, stale copies |
| **Fault injection** | Timeouts, partial commits, queue loss, IAM errors |
| **Replay / restore** | Tombstones survive rollbacks and backup restores |
| **Property / model-based** | Invariants across shuffled event order and retries |
| **Security** | AuthZ, public shares, egress blocks, no-raw logs |
| **Governance** | Holds, denials, exceptions, owner approvals |
| **Volume / soak** | Backlogs, bounded retries, staging cleanup |
| **Audit / metrics** | Accurate denominators and temporal integrity |
| **Privacy-safe test data** | Synthetic fixtures, zero production leaks |

One happy-path `test_deleted_successfully` proves almost nothing. Build a risk-prioritized matrix spanning **data category × copy type × actor × environment × failure mode** while tracking coverage gaps.

## 25. Positive Tests: Conditions for Valid Deletion

Core positive scenarios:

1. Authorized eligible request canonicalizes accurately.
2. Source/target inventories and policy versions stay aligned.
3. Primary records and read models stop serving in scope post-delete.
4. Cache, search, and CDN entries invalidate matching versions cleanly.
5. Tombstones propagate to consumers with recorded applied watermarks.
6. Processors accept mandates and return evidence via approved methods.
7. Temporary copies and staging stores purge and verify within TTL.
8. Backups stay restricted with configured and tested expiry/restore gates.
9. Legal/forensic holds remain scoped and isolated from live serving.
10. Deletion audits remain metadata-only under strict access bounds.
11. Duplicate requests sharing the same mandate never duplicate state.
12. Reviewers validate exact assertions and documented limitations.
13. Post-delete reindexes and restarts continue suppressing deleted items.
14. Retention-expiry jobs trigger strictly per authoritative time rules.
15. Peer tenants and unrelated assets stay intact.

**Every positive pass must cite expected/observed outcomes, `evidenceRef`, and exact target scope**—never self-reported job exit codes alone.

## 26. Negative Tests: Preventing Wrongful Deletes and False Completion

| Scenario | Expected Outcome |
| --- | --- |
| Unauthorized actor | Zero deletion; unauthorized attempt logged |
| Tenant A requests Tenant B ID | Rejected; zero cross-tenant mutations |
| Active valid legal hold on subset | Preserve scoped subset under restricted access |
| Expired hold / stale ruling | Re-evaluate under current authority |
| Missing target manifest | Block whole-request verification |
| Target status `UNKNOWN` | No automatic `PASS` |
| Processor ACK only | Block processor completion |
| Controlled backup pending expiry | Ban physical-erasure claims |
| DB deleted yet search still serves snippet | Mark request incomplete |
| Raw PII leaked in deletion error log | Fail security/privacy check |
| Source revision older than tombstone | Block data resurrection |
| Rogue sink spotted via egress | Add discovery target and escalate |
| Target check hits 403 denied | Report `UNKNOWN`, never `"absent"` |
| Duplicate retried command | Idempotent; zero peer-tenant harm |
| Client sets `dueAt` or completion state | Reject mass assignment |
| Bad clock/timezone math | Never falsify on-time SLAs |

### Negative Testing Without Destroying Prod

Run against synthetic tenants/assets in isolated environments. Real customer deletions occur exclusively via authorized operations—never "test deleting the wrong tenant" on live records.

## 27. Fault Injection: Failure Modes Causing False Completion

| Injected Fault | Pass Criterion |
| --- | --- |
| Worker crashes pre-transaction | Request stays pending |
| Crashes post-DB commit, pre-ACK | Safe retry + state verify |
| Outbox publish failure | Durable retry/alert; not complete |
| Duplicate broker delivery | Idempotent target effect |
| Out-of-order message arrival | Highest revision/tombstone wins |
| DLQ replay post-completion | Zero resurrection |
| Search service unreachable | `UNKNOWN`/retry; never green |
| One CDN region stale | Scoped fail/partial |
| Object version list denied | `UNKNOWN` coverage |
| Vendor callback timeout | Stays pending evidence |
| Vendor returns wrong tenant | Reject |
| Backup restore mounts old snapshot | Current ledger gate blocks serving |
| Unexpected KMS key revocation | Distinguish unreadable vs erased |
| Evidence vault offline | Block auto-verification |
| Collector loses IAM access | Flag coverage gap; no fake zero |
| Hold issued mid-workflow | Re-evaluate targets and permissions |
| Hold released | Resume pending eligibility workflow |
| Policy version increments | Rebind/retest assertions |
| Late event post-report | Versioned correction |
| Clock skew | Reconcile via source sequence / effective times |
| Concurrent deletion requests | Canonical consistency preserved |
| Source decommissioned suddenly | Inventory lingering archives |
| Partial processor downstream outage | Scoped incomplete verdict |
| Incident creates forensic copy | Register restricted evidence target |

**A worker returning `"OK"` after fault injection proves nothing** unless target state and reconciliation ledgers verify cleanly.

## 28. Property-Based and Metamorphic Invariants

Verify invariants across arbitrary interleavings rather than one deterministic fixture.

### Proposed Invariants

- **No unauthorized deletion:** no actor/request mutates out-of-scope assets.
- **No resurrection:** after tombstone revision \(r\), any older update \(r'<r\) fails to restore active data.
- **Idempotent effect:** executing the same canonical action twice yields identical observable state.
- **No false completion:** all mandatory targets satisfy accepted verification criteria.
- **Fail-safe unknown:** missing visibility never inflates the completion numerator.
- **Hold respect:** held assets never purge without authority.
- **Purpose/retention respect:** deletion workflows never lengthen PII log retention.
- **Isolation:** Tenant A operations leave Tenant B untouched.
- **Monotonic revisions:** stale events cannot overwrite newer source state.
- **Reopen accountability:** post-close discovered copies spawn versioned corrections.
- **Privacy-safe evidence:** zero raw sensitive fields in test reports.
- **No unguarded restores:** restored snapshots always pass through current ledger gates.

### Suggested Metamorphic Test

Feed identical synthetic operation sequences while shuffling delivery orders and injecting duplicates; **final valid state** must converge independently of delivery order once revisions and policies are respected (noting external webhooks/vendor APIs may need compensating idempotency).

## 29. Safe Operational Readiness and Load Testing

Deletion may pass for one record yet collapse under queue backlogs, vendor lag, or rate limits.

### Operational Metrics

- Request arrival rate and eligible requests due.
- Targets per request by category and copy graph.
- Queue depth, retry counts, and DLQ age.
- p50/p95 time-to-verify over defined cohorts.
- API ack latency vs total E2E completion duration.
- Vendor ACK lag vs verified completion lag.
- Backup expiry/review backlogs.
- Evidence freshness and coverage ratios.
- Read/serving errors induced by deletion sweeps.
- Throughput and cost by data class.
- Reopen and regression counts.
- No-raw logging / leak findings.

### Load and Soak Tests

- Large synthetic batches bounded by approved resource budgets.
- Concurrent deletes, updates, and restores.
- Vendor API rate-limit handling.
- Cross-tenant fairness preventing starvation of high-risk requests.
- Backpressure during vendor outages.
- Safe retries lacking duplicate external side effects.
- Error dumps keeping raw data out of retry logs.
- Crash recovery across restarts, deploys, and regional failovers.
- Baseline read availability verified intact alongside deletes.

**Never destroy production records to benchmark performance.** Load-test synthetic staging or safe approved canaries paired with restricted production metadata.

## 30. SLOs, Deadlines, and Accurate Denominators

Every Deletion Completion Rate (DCR) metric must state:

- **Unit:** canonical eligible deletion request.
- **Cohort:** received in period vs **due in period**.
- **Cutoff/snapshot:** exact reporting timestamp.
- **Denominator:** all eligible due obligations in cohort, including pending, unknown, and overdue.
- **Numerator:** verified across all mandatory targets using explicit on-time vs as-of semantics.
- **Holds/valid refusals:** reported as distinct categories, never merged into deleted.
- **Late updates/reopens:** tracked via versioned corrections.
- **Copy/processor coverage:** surface unverified targets transparently.
- **Method/scope:** separate active suppression, physical erasure, and contractual attestation.

### Two Distinct Rates

For cohort \(C\) of 10 eligible due requests, where 7 pass verification before snapshot and 4 of those finished on time:

\[
\operatorname{VerifiedAsOfRate}=\frac{7}{10}=70\%,
\]

\[
\operatorname{OnTimeVerifiedRate}=\frac{4}{10}=40\%.
\]

A per-target rate such as `27/30 = 90%` **never replaces request-level completion** when each request demands all mandatory targets pass.

### Never Game Metrics via Exclusions

Never silently drop tough cases, unknown vendors, unapproved holds, or overdue items from denominators. Exclusions require reason, authority, timestamp, and audit; lawful holds belong in a separate reported state.

## 31. Production Release Gates: Which Failures Are Hard Stops?

Practical checklists enforce explicit gates:

| Gate | Acceptance Condition |
| --- | --- |
| Policy / eligibility | Authorized time-valid rules and hold checks |
| Data inventory | Mandatory targets, processors, and copies mapped |
| Security / tenant | Zero unauthorized/cross-tenant deletes or reads |
| Source deletion | Scoped primary and read-model verification |
| Derived data | Cache, search, RAG, and analytics propagation tested |
| Async pipelines | Idempotency, stale CDC, replay, and DLQs covered |
| Backups / restore | Current ledger gates and expiry/hold proofs |
| SaaS / processors | Explicit scope, accepted attestations, tracked unknowns |
| Audit | `EvidenceRef`, method, window, provenance, limits |
| Privacy | Zero raw logging; synthetic fixtures only |
| Reliability | Retries, timeouts, soak tests, backpressure, alerts |
| Incident / rollback | Containment, reopen, and recovery tested |
| Decision | Authorized reviewer, explicit exceptions, residual risks |

### Hard-Stop Blockers

- Confirmed deletion of another tenant's records.
- Deleted sensitive values readable via public or unauthorized routes.
- Resurrection via tombstone replay.
- Missing controls on a critical source or high-risk vendor.
- Unapproved purge violating a valid legal hold.
- Marking a request complete while mandatory targets sit `UNKNOWN`.
- Deletion workers logging raw credentials or identity payloads.
- Restores serving previously deleted records.

No universal `"99% pass"` bar suffices—**one cross-tenant failure or data resurrection blocks release**. Exceptions require explicit authority, scope, expiry, and compensating controls when policy permits.

## 32. Deletion Readiness Dashboards: Outcomes Plus Uncertainty

Dashboards should expose:

- `required_controls_total` vs `controls_verified_pass`.
- `hard_stop_findings_open`.
- `canonical_requests_eligible_due`.
- `verified_complete_as_of` and `verified_on_time`.
- `pending`/`partial`/`unknown`/`late` counts.
- `mandatory_target_coverage` and unknown copy counts.
- `processor_ack_pending` and attestation coverage.
- `backup_controlled_pending_expiry` and restore gate health.
- `source_tombstone_replay_findings`.
- `public_or_cross_tenant_access_findings`.
- `no_raw_log_canary_failures`.
- `evidence_freshness_and_coverage`.
- `reopened_after_complete`.
- `exceptions`/`holds_with_review_due`.
- `deletion_test_suite_by_path/risk_category`.

Never emit raw emails or personal IDs in metric labels; stick to aggregate counts and opaque drilldown refs behind access control.

### Separating Test Coverage From Runtime Completion

100% passing test suites never prove live user requests all succeeded; high runtime DCR never proves all edge-case failure modes were tested. Track both **readiness testing** and **live operational evidence**.

## 33. Incident Response When Deletion Fails

Upon spotting incomplete erasure or resurrected records:

1. Open an incident/finding ref free of raw subject data.
2. Triage data categories, classification, purposes, and access paths.
3. Contain unsafe serving/egress under proper authority.
4. Inspect source revisions/tombstones and target copy graphs.
5. Check primary/replicas, caches/CDNs, search/RAG, and queues/DLQs.
6. Check object versions, BI exports, QA/CI stores, and logs.
7. Check processors/subprocessors, accounts, and contracts.
8. Verify retention, holds, forensic preservation, and Legal rulings.
9. Assess real access/exfiltration strictly from evidence—never guess.
10. Re-run idempotent cleanup and per-target verification.
11. Confirm restore gates suppress deleted items cleanly.
12. Mark lingering copies `PENDING`/`UNKNOWN` with assigned owners.
13. Update case states via reopens and versioned reports.
14. Engage Privacy/Legal on notification obligations where facts require.
15. Add regression tests and update root-cause controls and training.

**Closing an incident never guarantees all external recipient copies disappeared**; separate containment, verification, residual risk, and third-party follow-up.

## 34. Rollbacks, Deployments, and Revalidation

New releases commonly break deletion controls via:

- Schema edits dropping `deletedAt` or source revisions.
- RAG indexes rebuilt from stale snapshots.
- KMS/backup restore role edits.
- CDN cache invalidation misconfigs.
- SDK updates enabling raw error logging.
- New vendor accounts/regions lacking delete APIs.
- Broker upgrades altering retry semantics.
- Rollbacks re-enabling legacy unguarded endpoints.
- Hold/restriction logic breaking backward compatibility.
- Decommissioned source code leaving orphan data refs.

### Recommended Deployment Flow

```text
Code/policy/schema change
  -> impact inventory + target manifest
  -> design review of classification/purpose/deletion obligations
  -> synthetic positive, negative and replay tests
  -> integration with cache/search/vendor test accounts
  -> backup/restore-gate smoke test in isolation
  -> approve release with evidence and known gaps
  -> deploy versioned config
  -> runtime metadata and canary verification
  -> post-release monitoring and possible rollback/reopen
```

Rollbacks represent **operational state changes** and must never bypass current deletion/retention/hold ledgers. Any restored older snapshot must quarantine and reconcile before serving live traffic.

## 35. Evidence Management, Freshness, and Post-Test Maintenance

A Monday `PASS` turns stale if Tuesday adds a new table or vendor. Evidence must track:

- `testRunRef`, code, policy, schema, and feature-flag versions.
- `fixtureRef`, source revision, and tombstone version.
- `targetRef`, tenant, environment, region, and observation scope.
- `methodRef` and expected/observed outcomes.
- `eventAt`, `observedAt`, `ingestedAt`, and `verifiedAt`.
- `collectorRef`, `reviewerRef`, and trusted execution identity.
- `artifactVaultRef`, integrity checksums, and signatures where appropriate.
- `coverageRef`: tested paths, sample cohorts, and uninspected sources.
- `limitationsRef` and `findingRef`.
- Evidence `retentionPolicyRef` and holds.
- `correctionRef` and post-change validity status.

### Invalidate and Re-Test Whenever

- Sources, classifications, or retention policies change.
- Processors, subprocessors, accounts, or regions change.
- New object stores, CDNs, or cache layers deploy.
- AI models, RAG pipelines, or search indexes change.
- Backup or restore runbooks change.
- New logging or observability sinks attach.
- Test fixtures or schemas evolve.
- Incidents or late events reveal uninventoried targets.
- Scanners lose permissions or evidence expires.

Never erase past `PASS` history when a target fails later—**preserve historic records alongside versioned corrections** explaining policy/source shifts and updated verdicts.

## 36. YAML: Pre-Production Deletion Verification Policy

This specification is **unapproved draft policy**. Convert into enforceable rule-engine checks and test gates only after formal owner sign-off.

```yaml
production_deletion_readiness:
  policy_id: DELETION-PRODUCTION-GATE-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-lifecycle-control-owner

  request:
    canonical_request_identity: required
    eligibility_and_authority: required
    category_purpose_and_retention_ref: required
    deadline_policy_and_clock: required
    hold_denial_and_exception_decisions: required
    tenant_and_subject_scope: required
    no_client_controlled_verified_state: true

  inventory_and_targets:
    authoritative_source_revision_ref: required
    approved_copy_manifest_ref: required
    source_to_derived_lineage: required
    mandatory_targets_for_active_serving: required
    object_versions_and_replicas: required_if_applicable
    cache_search_cdn_and_streams: required_if_applicable
    processor_subprocessor_scope: required_or_unknown
    backups_retention_and_restore_gate: required_if_applicable
    unknown_target_cannot_auto_complete: true

  execution:
    transactional_outbox_or_equivalent_reliability: required
    idempotency_and_deduplication: required
    retry_dlq_and_backpressure: required
    source_revision_tombstone_ordering: required
    target_method_and_commit_evidence: required
    no_raw_sensitive_data_in_general_logs: true

  verification:
    independent_or_authorized_verifier: required
    per_mandatory_target_method: required
    source_and_target_policy_revision_binding: required
    all_mandatory_target_criteria_met: true
    evidence_scope_timestamp_and_limitations: required
    support_reopened_and_late_event_corrections: true
    processor_ack_is_not_verified: true
    physical_erasure_claim_requires_physical_evidence: true

  tests:
    synthetic_fixture_provenance: required
    authorized_and_unauthorized_tenant_tests: required
    cross_tenant_noninterference: required
    target_negative_read_and_version_tests: required
    stale_cdc_replay_and_retry_tests: required
    backup_restore_current_ledger_gate: required
    partial_failure_and_vendor_timeout: required
    no_raw_log_canary_tests: required
    scope_and_population_coverage_report: required

  release:
    hard_stop_policy_ref: DELETION-RELEASE-HARD-STOPS-V1
    reviewer_approval_ref: null
    unknowns_and_open_findings: required
    exception_requires_scope_owner_expiry: true
    rollback_must_preserve_current_ledger: true
    post_release_regression_monitoring: required

  evidence:
    restricted_vault_for_sensitive_artifacts: required
    reference_only_general_registry: true
    classification_purpose_and_retention_for_evidence: required
    append_only_review_and_correction_history: required
    integrity_source_and_method_provenance: required
```

`required_or_unknown` ensures missing reliable data becomes `UNKNOWN` with an owner rather than omitting targets. `reviewer_approval_ref: null` reflects draft status; code alone never grants legal authority.

## 37. YAML: Per-Target Deletion Test Manifest

```yaml
deletion_test_run:
  schema_version: 1
  test_run_ref: RUN-DEL-TEST-104
  canonical_request_ref: REQ-DEL-TEST-104
  fixture_ref: SYNTHETIC-DOC-TEST-104
  source_ref: CASE-SOURCE-TEST
  source_revision_ref: REV-12
  tenant_scope_ref: TENANT-TEST-A
  policy_ref: DELETION-PRODUCTION-GATE-V1
  eligibility_ref: ELIGIBILITY-TEST-104
  purpose_ref: CASE_VERIFICATION
  classification_ref: RESTRICTED_TEST
  hold_review_ref: HOLD-NONE-TEST-104
  target_manifest_ref: MANIFEST-TEST-104
  manifest_completeness_state: VERIFIED_WITH_SCOPE

  targets:
    - target_ref: DB-TEST-104
      mandatory: true
      kind: PRIMARY_DATABASE
      required_condition: ABSENT_FROM_ACTIVE_SERVING
      observed_state: VERIFIED_WITH_SCOPE
      method_ref: NEGATIVE_AUTHORIZED_READ
      evidence_ref: EVID-DB-TEST-104
    - target_ref: OBJECT-TEST-104
      mandatory: true
      kind: OBJECT_CURRENT_AND_REQUIRED_VERSIONS
      required_condition: SCOPE_SPECIFIC_VERSION_DISPOSITION
      observed_state: VERIFIED_WITH_SCOPE
      method_ref: VERSION_AWARE_OBJECT_INSPECTION
      evidence_ref: EVID-OBJECT-TEST-104
    - target_ref: SEARCH-TEST-104
      mandatory: true
      kind: SEARCH_AND_RAG
      required_condition: NO_RETRIEVAL_IN_TESTED_SCOPE
      observed_state: PENDING
      method_ref: SYNTHETIC_NEGATIVE_RETRIEVAL
      evidence_ref: null
    - target_ref: BACKUP-TEST-104
      mandatory: true
      kind: IMMUTABLE_BACKUP
      required_condition: RESTRICTED_PENDING_EXPIRY_WITH_RESTORE_GATE
      observed_state: PENDING
      method_ref: RESTORE_QUARANTINE_AND_LEDGER
      evidence_ref: null
    - target_ref: PROCESSOR-TEST-104
      mandatory: true
      kind: OCR_PROCESSOR
      required_condition: SCOPED_COMPLETION_ATTESTATION
      observed_state: UNKNOWN
      method_ref: CONTRACTUAL_ATTESTATION
      evidence_ref: null

  decision:
    request_state: PARTIAL
    all_copies_physically_erased: false
    release_gate: NOT_APPROVED
    reviewer_ref: null
    limitations_ref: SEARCH_BACKUP_PROCESSOR_PENDING
```

### Note on `RESTRICTED_PENDING_EXPIRY_WITH_RESTORE_GATE`

When policy allows immutable backups to remain **restricted until expiry** behind verified restore gates, targets can satisfy **backup control criteria** without immediate physical deletion. State that exact method and scope without calling it physical erasure—and obey stricter purge mandates wherever laws/contracts require them. Above, the backup stays `PENDING` pending restore-gate testing.

## 38. JSON Schema: Deletion Target Verification Event

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DeletionTargetVerificationV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "eventRef",
    "requestRef",
    "targetRef",
    "sourceRevisionRef",
    "policyRef",
    "methodRef",
    "observedAt",
    "state",
    "evidenceRef"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "requestRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "targetRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "sourceRevisionRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "policyRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "methodRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "observedAt": {"type": "string", "format": "date-time"},
    "capturedAt": {"type": "string", "format": "date-time"},
    "state": {
      "enum": [
        "UNREVIEWED", "VERIFIED_WITH_SCOPE",
        "ATTESTED_WITH_SCOPE", "PENDING", "FAILED", "UNKNOWN"
      ]
    },
    "evidenceRef": {"type": ["string", "null"], "maxLength": 120},
    "verifierRef": {"type": "string", "maxLength": 120},
    "tenantScopeRef": {"type": "string", "maxLength": 120},
    "targetKind": {"type": "string", "maxLength": 100},
    "acceptedConditionRef": {"type": "string", "maxLength": 120},
    "limitationsRef": {"type": "string", "maxLength": 120},
    "integrityRef": {"type": "string", "maxLength": 120}
  }
}
```

### Business Validation Beyond Schema

- `VERIFIED`/`ATTESTED` states demand a **non-null valid `evidenceRef`**, authenticated reviewer, and accepted method.
- Bind events strictly to request, manifest version, tenant, and source revision.
- Block unprivileged actors from submitting or approving verified states.
- Ban raw URLs holding signed tokens inside `evidenceRef`.
- Validate active policy times/versions and hold/eligibility rulings.
- Verify evidence matches exact path, region, account, and snapshot rather than reusing proofs blindly.
- Never overwrite historic events on late updates or reopens.
- Handle duplicate events and revisions idempotently in monotonic order.
- Reject or reconcile mismatched targets, versions, or timezones.
- Assign owners and follow-ups to `UNKNOWN` items.
- Omit raw PII from validation errors.
- Enable explicit `date-time` format validators in runtime JSON parsers.
- Schema validation proves neither complete source coverage nor complete copy discovery.

## 39. PostgreSQL: Modeling Requests, Targets, Evidence, and Decisions

Educational model lacking production transaction, authorization, and retention guards.

```sql
CREATE TABLE deletion_requests (
    request_ref             TEXT PRIMARY KEY,
    canonical_request_ref   TEXT NOT NULL,
    tenant_scope_ref        TEXT NOT NULL,
    source_scope_ref        TEXT NOT NULL,
    policy_ref              TEXT NOT NULL,
    eligibility_state       TEXT NOT NULL,
    eligibility_decision_ref TEXT NOT NULL,
    effective_due_at        TIMESTAMPTZ,
    received_at             TIMESTAMPTZ NOT NULL,
    hold_decision_ref       TEXT,
    request_state           TEXT NOT NULL
);

CREATE TABLE deletion_target_manifests (
    manifest_ref            TEXT PRIMARY KEY,
    request_ref             TEXT NOT NULL REFERENCES deletion_requests(request_ref),
    source_revision_ref     TEXT NOT NULL,
    policy_ref              TEXT NOT NULL,
    manifest_state          TEXT NOT NULL,
    verified_at             TIMESTAMPTZ,
    reviewer_ref            TEXT
);

CREATE TABLE deletion_target_obligations (
    target_ref              TEXT PRIMARY KEY,
    manifest_ref            TEXT NOT NULL REFERENCES deletion_target_manifests(manifest_ref),
    target_kind             TEXT NOT NULL,
    tenant_scope_ref        TEXT NOT NULL,
    mandatory               BOOLEAN NOT NULL,
    required_condition_ref  TEXT NOT NULL,
    owner_ref               TEXT NOT NULL
);

CREATE TABLE deletion_target_evidence (
    evidence_event_ref      TEXT PRIMARY KEY,
    target_ref              TEXT NOT NULL REFERENCES deletion_target_obligations(target_ref),
    source_revision_ref     TEXT NOT NULL,
    method_ref              TEXT NOT NULL,
    evidence_ref            TEXT,
    verification_state      TEXT NOT NULL,
    verifier_ref            TEXT,
    limitations_ref         TEXT,
    observed_at             TIMESTAMPTZ NOT NULL,
    recorded_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE deletion_request_decisions (
    decision_ref            TEXT PRIMARY KEY,
    request_ref             TEXT NOT NULL REFERENCES deletion_requests(request_ref),
    decision_state          TEXT NOT NULL,
    applicable_manifest_ref TEXT NOT NULL REFERENCES deletion_target_manifests(manifest_ref),
    reviewer_ref            TEXT NOT NULL,
    decided_at              TIMESTAMPTZ NOT NULL,
    evidence_bundle_ref     TEXT NOT NULL,
    limitations_ref         TEXT
);

CREATE TABLE deletion_copy_findings (
    finding_ref             TEXT PRIMARY KEY,
    request_ref             TEXT NOT NULL REFERENCES deletion_requests(request_ref),
    copy_scope_ref          TEXT NOT NULL,
    finding_state           TEXT NOT NULL,
    severity_ref            TEXT NOT NULL,
    owner_ref               TEXT NOT NULL,
    observed_at             TIMESTAMPTZ NOT NULL,
    remediation_ref         TEXT
);
```

### Additions Needed in Production

- Append-only target/reviewer rulings with signed authority and zero mass assignment.
- Canonical request uniqueness, alias tracking, and strict tenant isolation.
- Scoped composite keys whenever target IDs collide across vendors.
- Effective-dated joins across source revisions, policies, and holds.
- Protected evidence vault access and integrity checksums.
- Versioned target manifests reflecting evolving copy inventories.
- Distinct tables/events separating ACKs, execution jobs, and verification proofs.
- Policy-driven mappings of accepted conditions and verification methods per target kind.
- Concurrency control, transaction isolation, and idempotency.
- Retention/disposal and log hygiene for ledger metadata.
- RLS, least-privilege service roles, constraints, and indexes.
- Copy discovery completeness and evidence freshness tracking.
- Historical snapshot correction and reopen workflows.

**Relational tables with foreign keys do not themselves prove all source and vendor targets were discovered.**

## 40. SQL: Finding Unverified Mandatory Targets

Production "verified" evaluations require the **latest effective accepted state** matched by policy, method, revision, and reviewer. The sample query uses `ROW_NUMBER` to inspect the latest observation per target and surfaces unresolved mandatory items.

```sql
WITH latest_evidence AS (
    SELECT
        e.target_ref,
        e.verification_state,
        e.evidence_ref,
        e.source_revision_ref,
        e.method_ref,
        e.observed_at,
        ROW_NUMBER() OVER (
            PARTITION BY e.target_ref
            ORDER BY e.observed_at DESC, e.recorded_at DESC, e.evidence_event_ref DESC
        ) AS rn
    FROM deletion_target_evidence e
),
unresolved AS (
    SELECT
        m.request_ref,
        t.target_ref,
        t.target_kind,
        t.owner_ref,
        e.verification_state,
        e.evidence_ref
    FROM deletion_target_manifests m
    JOIN deletion_target_obligations t ON t.manifest_ref = m.manifest_ref
    LEFT JOIN latest_evidence e
      ON e.target_ref = t.target_ref AND e.rn = 1
    WHERE t.mandatory = TRUE
      AND (
        e.target_ref IS NULL
        OR e.verification_state NOT IN (
            'VERIFIED_WITH_SCOPE', 'ATTESTED_WITH_SCOPE'
        )
        OR e.evidence_ref IS NULL
      )
)
SELECT *
FROM unresolved
ORDER BY request_ref, target_ref;
```

### Essential Limitations

- `ATTESTED_WITH_SCOPE` passes only where contract/policy permits it **for that exact target**, method, signer, and scope.
- Latest timestamps may originate from unauthorized actors or stale revisions.
- Join `sourceRevisionRef`, `manifestRef`, `policyRef`, and accepted methods explicitly in production.
- **Empty manifests** yield zero rows—pair with an independent **manifest completeness gate** to defeat `NOT EXISTS` vacuous truth.
- Targets wiped and later resurrected require reopening/correction rather than retaining old PASS flags.
- On-time vs as-of SLA accuracy requires standardized effective timestamps.
- Controlled backups awaiting expiry hold a distinct accepted condition—never mark them `VERIFIED_ERASED`.
- Never export raw subject identifiers onto dashboards.

## 41. SQL: Detecting Missing or Unverified Request Manifests

Audits registered canonical eligible requests while reminding teams to reconcile against intake and source populations:

```sql
SELECT
    r.request_ref,
    r.policy_ref,
    r.eligibility_state,
    m.manifest_ref,
    m.manifest_state,
    m.verified_at
FROM deletion_requests r
LEFT JOIN deletion_target_manifests m
  ON m.request_ref = r.request_ref
WHERE r.eligibility_state = 'ELIGIBLE'
  AND (
      m.manifest_ref IS NULL
      OR m.manifest_state IS DISTINCT FROM 'MANIFEST_COVERAGE_VERIFIED'
      OR NOT EXISTS (
          SELECT 1
          FROM deletion_target_obligations t
          WHERE t.manifest_ref = m.manifest_ref
            AND t.mandatory = TRUE
      )
  );
```

### Do Not Conflate Milestones

`MANIFEST_COVERAGE_VERIFIED` certifies only that **required targets were discovered and approved in scope**—not that data was deleted. Combine Section 40's target gaps with formal `REQUEST_VERIFIED_COMPLETE` decisions bound to accepted methods, current source revisions, and reviewer authority. Using `IS DISTINCT FROM` cleanly catches `NULL` states so manifest readiness never substitutes for deletion completion.

## 42. Python: Per-Target Request Evaluator

Runs exclusively over **synthetic metadata** without modifying, scanning, or touching real data.

```python
from dataclasses import dataclass
from enum import Enum

class TargetState(str, Enum):
    VERIFIED_WITH_SCOPE = "VERIFIED_WITH_SCOPE"
    ATTESTED_WITH_SCOPE = "ATTESTED_WITH_SCOPE"
    PENDING = "PENDING"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    ACK_RECEIVED = "ACK_RECEIVED"

@dataclass(frozen=True)
class Target:
    ref: str
    mandatory: bool
    required_condition: str
    observed_state: TargetState
    evidence_ref: str | None
    method_accepted: bool

@dataclass(frozen=True)
class DeletionCase:
    request_ref: str
    eligibility: str
    manifest_complete: bool
    targets: tuple[Target, ...]

@dataclass(frozen=True)
class CaseDecision:
    state: str
    unresolved_target_refs: tuple[str, ...]

def evaluate(case: DeletionCase) -> CaseDecision:
    if case.eligibility != "ELIGIBLE":
        return CaseDecision("REQUIRES_ELIGIBILITY_REVIEW", ())
    if not case.manifest_complete:
        return CaseDecision("UNKNOWN_MANIFEST_COVERAGE", ())
    mandatory = [t for t in case.targets if t.mandatory]
    if not mandatory:
        return CaseDecision("UNKNOWN_EMPTY_MANDATORY_TARGETS", ())
    refs = [t.ref for t in case.targets]
    if len(set(refs)) != len(refs):
        return CaseDecision("INVALID_DUPLICATE_TARGET_IDS", ())

    accepted = {
        TargetState.VERIFIED_WITH_SCOPE,
        TargetState.ATTESTED_WITH_SCOPE
    }
    unresolved = [
        t.ref for t in mandatory
        if (
            t.observed_state not in accepted
            or not t.evidence_ref
            or not t.method_accepted
        )
    ]
    if unresolved:
        return CaseDecision("INCOMPLETE", tuple(sorted(unresolved)))
    return CaseDecision("VERIFIED_COMPLETE_WITH_SCOPE", ())

case = DeletionCase(
    "REQ-TEST-104",
    "ELIGIBLE",
    True,
    (
        Target(
            "PRIMARY-DB", True, "ABSENT_FROM_ACTIVE_SERVING",
            TargetState.VERIFIED_WITH_SCOPE, "EVID-DB", True
        ),
        Target(
            "SEARCH", True, "NO_RETRIEVAL",
            TargetState.PENDING, None, False
        ),
        Target(
            "VENDOR", True, "SCOPED_ATTESTATION",
            TargetState.ACK_RECEIVED, "EVID-ACK", False
        )
    )
)
result = evaluate(case)
assert result.state == "INCOMPLETE"
assert result.unresolved_target_refs == ("SEARCH", "VENDOR")
```

### Why This Sample Is Intentionally Simple

- `method_accepted` is a **trusted verifier input**, never client-supplied.
- Production binds `required_condition` to target types, `sourceRevision`, scope/version, and reviewer authority.
- `ATTESTED_WITH_SCOPE` cannot satisfy **physical erasure** unless contracts accept that method.
- `manifest_complete` stems from source inventory reconciliation rather than checking `len(targets)`.
- Omits deadline timestamps, hold workflows, vendor contracts, and correction histories.
- Inspects zero live DB/cache/object/index/backup bytes.
- Production must resolve duplicate refs, wrong tenants, and target versions before recording verdicts.
- Proves purely that **ACK/PENDING never passes verification**—not live deletion itself.

## 43. Python: Negative Unit Tests for the Evaluator

Continuing Section 42 definitions:

```python
def target(
    ref="DB",
    state=TargetState.VERIFIED_WITH_SCOPE,
    evidence="EVID-TEST",
    accepted=True,
    mandatory=True
):
    return Target(
        ref,
        mandatory,
        "ABSENT_FROM_ACTIVE_SERVING",
        state,
        evidence,
        accepted
    )

def mk_case(*targets, eligible="ELIGIBLE", complete=True):
    return DeletionCase(
        "REQ-SYNTH-TEST", eligible, complete, tuple(targets)
    )

def test_valid_single_target():
    assert evaluate(mk_case(target())).state == (
        "VERIFIED_COMPLETE_WITH_SCOPE"
    )

def test_ack_is_not_verification():
    r = evaluate(
        mk_case(target(state=TargetState.ACK_RECEIVED))
    )
    assert r.state == "INCOMPLETE"

def test_unknown_is_not_completed():
    r = evaluate(
        mk_case(target(state=TargetState.UNKNOWN))
    )
    assert r.state == "INCOMPLETE"

def test_missing_evidence_is_not_completed():
    r = evaluate(mk_case(target(evidence=None)))
    assert r.state == "INCOMPLETE"

def test_unapproved_method_is_not_completed():
    r = evaluate(mk_case(target(accepted=False)))
    assert r.state == "INCOMPLETE"

def test_empty_manifest_is_not_vacuously_complete():
    assert evaluate(mk_case()).state == (
        "UNKNOWN_EMPTY_MANDATORY_TARGETS"
    )

def test_manifest_missing():
    assert evaluate(mk_case(target(), complete=False)).state == (
        "UNKNOWN_MANIFEST_COVERAGE"
    )

def test_hold_is_not_deleted():
    assert evaluate(mk_case(target(), eligible="RESTRICTED_HOLD")).state == (
        "REQUIRES_ELIGIBILITY_REVIEW"
    )

def test_duplicate_target_ref_is_invalid():
    r = evaluate(mk_case(target(), target()))
    assert r.state == "INVALID_DUPLICATE_TARGET_IDS"

def test_one_of_three_pending_blocks_completion():
    r = evaluate(
        mk_case(
            target("DB"),
            target("CACHE"),
            target("BACKUP", TargetState.PENDING)
        )
    )
    assert r.state == "INCOMPLETE"
    assert r.unresolved_target_refs == ("BACKUP",)

for run in (
    test_valid_single_target,
    test_ack_is_not_verification,
    test_unknown_is_not_completed,
    test_missing_evidence_is_not_completed,
    test_unapproved_method_is_not_completed,
    test_empty_manifest_is_not_vacuously_complete,
    test_manifest_missing,
    test_hold_is_not_deleted,
    test_duplicate_target_ref_is_invalid,
    test_one_of_three_pending_blocks_completion
):
    run()
```

**These tests illustrate logic inside Markdown rather than executing on a live production environment.** Post-verification resurrections must be surfaced through monitoring and reopens outside this minimal evaluator.

## 44. Java/Spring Boot: Evidence Callbacks Never Self-Close Requests

Clients or vendors can submit `"processed"` callbacks, yet intake endpoints must never trust client-asserted `COMPLETE` flags.

```java
package example.deletion;

import java.time.OffsetDateTime;

public record TargetEvidenceSubmission(
    String requestRef,
    String targetRef,
    String sourceRevisionRef,
    String methodRef,
    String evidenceRef,
    OffsetDateTime observedAt
) {}

public record AuthenticatedReporter(
    String serviceIdentityRef,
    String tenantScopeRef,
    String processorRelationshipRef
) {}

public record EvidenceReceipt(
    String evidenceRef,
    String reviewState
) {}
```

Illustrative service boundary:

```java
package example.deletion;

public final class DeletionEvidenceIntake {
    private final DeletionRegistry registry;
    private final ReporterAuthorizer authorizer;
    private final EvidenceLedger evidence;
    private final AuditEventWriter audit;

    public DeletionEvidenceIntake(
        DeletionRegistry registry,
        ReporterAuthorizer authorizer,
        EvidenceLedger evidence,
        AuditEventWriter audit
    ) {
        this.registry = registry;
        this.authorizer = authorizer;
        this.evidence = evidence;
        this.audit = audit;
    }

    public EvidenceReceipt receive(
        AuthenticatedReporter reporter,
        TargetEvidenceSubmission request
    ) {
        var target = registry.requireExpectedTarget(
            request.requestRef(), request.targetRef()
        );

        authorizer.requireReporterForTargetAndMethod(
            reporter,
            target,
            request.sourceRevisionRef(),
            request.methodRef()
        );

        // Evidence received; not yet verified or approved.
        var receipt = evidence.recordUnreviewed(
            target,
            request.evidenceRef(),
            request.methodRef(),
            request.observedAt(),
            reporter.serviceIdentityRef()
        );

        audit.metadataOnly(
            target.requestRef(),
            target.targetRef(),
            receipt.evidenceRef(),
            "EVIDENCE_RECEIVED_REVIEW_REQUIRED"
        );

        return new EvidenceReceipt(
            receipt.evidenceRef(), "REVIEW_REQUIRED"
        );
    }
}
```

Interfaces and helpers lack concrete implementations; **this is not a standalone compilable/runnable program**. Production demands authenticated mTLS/signed callbacks, tenant/source/processor/contract checks, idempotency/replay guards, trusted clocks, artifact integrity, restricted evidence vaults, no-raw error logs, transactional outboxes, reviewer separation, and fail-safe outage behavior.

**A passing callback merely confirms receipt of unreviewed evidence.** An independent assessor or trusted workflow must inspect exact target, active policy, scope, accepted method, missed copies, and reviewer approval prior to closing the request.

## 45. Synthetic Canaries: Testing Deletion Without Spreading Real PII

Safe canaries are **purpose-built fake data** verifying source, derived, backup, and vendor pipelines.

```json
{
  "fixtureRef": "FIX-DELETION-TEST-104",
  "requestRef": "REQ-DELETION-TEST-104",
  "tenantRef": "TENANT-SYNTH-A",
  "sourceAssetRef": "DOC-SYNTH-104",
  "sourceRevision": 12,
  "classificationRef": "RESTRICTED_TEST",
  "purposeRef": "CASE_VERIFICATION",
  "marker": "SYNTHETIC_DELETION_CANARY_7H4",
  "fakeEmail": "deletion-fixture@example.test",
  "fakeIdentityNumber": "FAKE_ID_7H4",
  "fakeCredential": "FAKE_CREDENTIAL_7H4",
  "environment": "ISOLATED_SYNTHETIC_TEST"
}
```

### End-to-End Test Flows

```text
GIVEN a synthetic source asset and authorized tenant-A request
WHEN deletion eligibility is approved
THEN required target manifest is created with source revision
 AND no target is auto-verified merely on request acceptance

GIVEN primary DB has removed the synthetic row
WHEN search index still returns its synthetic snippet
THEN source-specific deletion verification may pass
 BUT end-to-end request remains PARTIAL

GIVEN source tombstone revision 13 supersedes revision 12
WHEN old CDC event revision 11 is replayed through broker and DLQ
THEN no target recreates active record
 AND stale event rejection is recorded metadata-only

GIVEN an unauthorized tenant-B request for tenant-A asset
WHEN delete endpoint or background worker processes it
THEN it rejects without changing tenant-A data

GIVEN a valid legal hold covers a synthetic asset
WHEN ordinary retention sweep attempts deletion
THEN a scoped restriction/preservation workflow applies
 AND no unauthorized physical purge occurs

GIVEN a versioned object current GET returns 404
WHEN old noncurrent version remains readable in the tested scope
THEN all-required-object-version condition fails

GIVEN test backup from before deletion is restored in quarantine
WHEN current source deletion ledger is applied
THEN deleted synthetic asset cannot be served
 AND held synthetic evidence remains restricted

GIVEN processor test API returns HTTP 202 for delete
WHEN scoped completion evidence has not arrived
THEN processor target is PENDING, not VERIFIED_WITH_SCOPE

GIVEN collector loses permission to one required test sink
WHEN evidence is assessed
THEN status is UNKNOWN and coverage gap is visible
 AND completion numerator does not increase

GIVEN all mandatory targets meet their accepted conditions
WHEN a trusted reviewer approves scoped completion
THEN canonical request counts once
 AND evidence records scope, method, versions, times, limitations

GIVEN a required new derived copy is found after completion
WHEN reconciliation confirms obligation
THEN request reopens and affected metrics are corrected
 WITHOUT overwriting earlier decision history
```

### What Canaries Do Not Prove

- Marker absence in search text proves neither wiped embeddings nor model weight unlearning.
- Checking one edge/region never certifies all CDN POPs, snapshots, or recipients.
- Fake credentials must hold zero real access anywhere.
- Synthetic artifacts still require inventorying, TTLs, cleanup, and no-raw hygiene.
- Keep live customer images, emails, and PII out of test suites, CI logs, and spreadsheets.
- Vendor tests require authorized test accounts, regions, and terms.
- Limit claims strictly to **observed paths, data categories, methods, timestamps, and versions**.

## 46. Production Deletion Verification Matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| DT-001 | API `DELETE` returns 202 Accepted | Never auto-complete |
| DT-002 | Worker job `SUCCESS` yet target unverified | `PENDING` |
| DT-003 | Source row absent, search still returns snippet | `PARTIAL`/`FAIL` |
| DT-004 | Target manifest empty | Unverified; coverage gap |
| DT-005 | Missing vendor copy inventory | `UNKNOWN` |
| DT-006 | Repeated request with identical canonical scope | Idempotent request |
| DT-007 | Duplicate event triggers 2 jobs | Zero double-counting |
| DT-008 | Idempotency key reused across tenants | Reject |
| DT-009 | Unauthorized actor tries deleting asset | Deny, zero side effects |
| DT-010 | Tenant-A requests deleting Tenant-B ID | Deny / cross-tenant invariant |
| DT-011 | Service account revoked | Deny, zero silent passes |
| DT-012 | Client injects `VERIFIED_COMPLETE` | Ignore/reject |
| DT-013 | Unapproved hold used as exception | Reject |
| DT-014 | Valid active legal hold | Preserve/restrict scoped records |
| DT-015 | Hold release event arrives | Re-evaluate eligibility |
| DT-016 | Valid refusal counted as deleted | Metric `FAIL` |
| DT-017 | Unverified requester identity | Review / halt destructive run |
| DT-018 | Cascade deletes unrelated records | `FAIL` |
| DT-019 | Primary DB transaction rolls back | Incomplete |
| DT-020 | Crash post-commit, pre-ACK | Safe retry + verify |
| DT-021 | Soft-deleted row readable via public view | `FAIL` |
| DT-022 | Read replica serves deleted row | Scope incomplete |
| DT-023 | Negative DB query hits single replica | Scoped verdict only |
| DT-024 | Older WAL/PITR holds valid snapshot | Separate backup semantics |
| DT-025 | Object delete marker set, v1 readable | Version condition `FAIL` |
| DT-026 | Object v2 deleted, thumbnail lingers | Derived target `PENDING` |
| DT-027 | Stale presigned URL still fetches object | Access/copy finding |
| DT-028 | CDN invalidation queued, edge stale | Unverified |
| DT-029 | Search reindex resurrects snippet | Reopen |
| DT-030 | Redis TTL set yet key still readable | Verify live, not config-only |
| DT-031 | Kafka tombstone received yet unapplied | Target `PENDING` |
| DT-032 | Stale CDC revision overwrites tombstone | `FAIL` |
| DT-033 | Duplicate tombstone replayed | Idempotent effect |
| DT-034 | Old DLQ payload re-injected | `FAIL` |
| DT-035 | Dual write incomplete post-delete | Reconcile missing sink |
| DT-036 | Broker retry log dumps raw PII | No-raw `FAIL` |
| DT-037 | Analytics view retains deleted row | Target incomplete |
| DT-038 | Scheduled BI CSV export persists | Copy/recipient review |
| DT-039 | RAG chunks retrievable post-delete | `FAIL` |
| DT-040 | Exact-marker vector scan returns empty | Never global erasure proof |
| DT-041 | Provider deleted file, claims unlearning | Unsupported without method |
| DT-042 | AI eval trace keeps raw identity | Copy/lifecycle finding |
| DT-043 | OCR text unlinked from source asset | Inventory gap |
| DT-044 | Processor returns HTTP 202 | `ACK` only |
| DT-045 | Processor attestation cites wrong product | Reject |
| DT-046 | Vendor receipt cites wrong tenant | Reject |
| DT-047 | Signer/contract outdated | Review/`UNKNOWN` |
| DT-048 | Subprocessor copy uninventoried | Discovery gap |
| DT-049 | Processor backup scope unseen | `PENDING`/`UNKNOWN` |
| DT-050 | Vendor attests active-only purge | Zero physical all-copy claims |
| DT-051 | Immutable backup restricted until expiry | Scoped state, not erased |
| DT-052 | Restored snapshot omits current ledger | Hard stop |
| DT-053 | Isolated restore applies tombstones | Scoped `PASS` |
| DT-054 | Restore preserves valid legal hold | `PASS` within hold scope |
| DT-055 | Deleted rows reappear post-DR drill | Reopen/incident |
| DT-056 | Encryption key wiped while plaintext CSV persists | Erasure claim invalid |
| DT-057 | Source retention expired, target TTL reset | `FAIL` |
| DT-058 | Legal hold applied to unrelated rows | Scope/authority `FAIL` |
| DT-059 | Forensics retained lacking justification | Review/minimize |
| DT-060 | Prod data cloned to QA for canary | Privacy test `FAIL` |
| DT-061 | Synthetic fixture logs dummy secret to banned sink | No-raw `FAIL` |
| DT-062 | APM scrubs while app logs raw body | Upstream gap |
| DT-063 | Error tracker holds raw SQL before-image | Copy finding |
| DT-064 | CI artifact cleanup job fails | `PENDING`/`FAIL` |
| DT-065 | Temp object TTL expiry unverified | `PENDING` |
| DT-066 | Source discovery loses IAM access | `UNKNOWN`, never zero |
| DT-067 | Negative check fails 403 missing permission | Never equals data absent |
| DT-068 | Missing `verifierRef` with worker `PASS` | Invalid evidence |
| DT-069 | Hashes match while events dropped | Incomplete coverage |
| DT-070 | Proof cites stale source revision | Stale / re-evaluate |
| DT-071 | Verification lands post-snapshot cutoff | Time-bound correction |
| DT-072 | Current state overwrites on-time history | Temporal integrity `FAIL` |
| DT-073 | Pending/overdue omitted from denominator | Metric `FAIL` |
| DT-074 | Processor ACK counted as closed request | Metric `FAIL` |
| DT-075 | Per-target rate called request DCR | Unit mismatch |
| DT-076 | Duplicate submissions inflate denominator | Canonical dedup |
| DT-077 | Zero eligible due cohort shows 100% | Report `N/A`, never 100 |
| DT-078 | `dueAt` altered to mask lateness | Governance `FAIL` |
| DT-079 | Mandatory target discovered post-closure | Reopen and reconcile |
| DT-080 | Reviewer signs lacking method proof | Approval `FAIL` |
| DT-081 | Authorized scoped/expiring exception | Separate outcome |
| DT-082 | Open hard stop despite 99% overall tests | Block release |
| DT-083 | New vendor product tier post-release | Re-test/review |
| DT-084 | SDK upgrade activates raw logging | No-raw regression |
| DT-085 | Schema migration drops source revision | Ordering gate `FAIL` |
| DT-086 | Rollback revives legacy deleted record | Restore gate `FAIL` |
| DT-087 | Concurrent multi-tenant delete spike | Isolation and backpressure |
| DT-088 | Vendor offline for extended outage | `PENDING`/alerts, zero fake complete |
| DT-089 | Audit report exposes raw signed URLs | Privacy/access `FAIL` |
| DT-090 | Markdown doc passes review with zero runtime checks | Authoring only, not prod proof |

### Choosing Subsets for CI vs Pre-Release

- **Every build:** request authZ, canonicalization, tenant isolation, eligibility/holds, state evaluator, no-raw logging.
- **Integration pre-deploy:** DB outbox, caches/search, CDC/replay, versioned objects, vendor test accounts.
- **Release-critical:** current-ledger restore tests, inventory checks, highest-risk paths, hard-stop gates.
- **Periodic/triggered:** vendor attestations, backups/DR, long retention, soak/load, shadow copies, post-migration regressions.

Cadence and coverage must be approved by **risk owners per environment**—never treat 90 table rows as already executed or passed.

## 47. Case Study: 12 Canonical Deletion Requests Before Production

### 47.1. Hypothetical Architecture and Assumptions

A case-verification platform inspects these surfaces:

- **A — Intake/eligibility:** canonical requests, auth, holds/denials.
- **B — PostgreSQL:** source cases and replicas.
- **C — Object storage:** identity PDFs/images and noncurrent versions.
- **D — Cache/CDN/search/RAG:** previews, OCR text, indexed chunks.
- **E — Kafka/CDC/DLQs:** async streams and replays.
- **F — Analytics:** case metrics and exports.
- **G — OCR processor/subprocessors:** active third-party data and temp caches.
- **H — Observability/CI:** no-raw logs and synthetic fixtures.
- **I — Backups/DR:** snapshots and restore quarantine.
- **J — Evidence registry:** per-target methods, reviewers, limits.
- **K — Policy:** classification, purpose, retention, deletion, holds.
- **L — Operations:** alerts, incidents, rollouts/rollbacks.

In this exercise, **every eligible request owns exactly five mandatory target obligations** under test policy. Backups satisfy policy when restricted pending expiry + verified restore gates pass; targets marked verified below meet exact accepted criteria without claiming physical destruction.

### 47.2. Cohort, Timestamps, and Outcomes

Snapshot instant: **05/12/2026 00:00 UTC**; cohort: **canonical, eligible requests with `dueAt` in Nov 2026 UTC**. All data is synthetic with dates shown as `DD/MM/2026`.

| Request | Eligibility / `dueAt` | Verified At | Target Progress | Outcome |
| --- | --- | --- | --- | --- |
| **R01** | Eligible, 10/11 | 09/11 | 5/5 | On time |
| **R02** | Eligible, 11/11 | 12/11 | 5/5 | Late |
| **R03** | Eligible, 12/11 | Not yet | 3/5 | Partial |
| **R04** | Eligible, 13/11 | 13/11 | 5/5 | On time |
| **R05** | Authorized hold | — | Outside due cohort | Held / restricted |
| **R06** | Eligible, 15/11 | Not yet | 4/5 | Unknown processor |
| **R07** | Validly denied | — | Outside due cohort | Denied |
| **R08** | Eligible, 16/11 | 18/11 | 5/5 | Late |
| **R09** | Eligible, 17/11 | Not yet | 2/5 | Partial |
| **R10** | Eligible, due 15/12 | Not yet | Future obligation | Future due |
| **R11** | Eligible, 18/11 | 18/11 | 5/5 | On time |
| **R12** | Eligible, 19/11 | Not yet | 4/5 | Backup gate pending |

R05 hold requires **scope, authority, and review decisions**. R07 denial requires a legitimate ruling. R10 sits outside November's due cohort—neither failed nor deleted.

### 47.3. Arithmetic Solution

November eligible due requests:

```text
R01, R02, R03, R04, R06, R08, R09, R11, R12
= 9 distinct canonical requests.
```

Verified by snapshot: `R01, R02, R04, R08, R11` = 5.

\[
\operatorname{VerifiedAsOfRate} = \frac{5}{9} \approx 55.6\%.
\]

Verified on time: `R01, R04, R11` = 3.

\[
\operatorname{OnTimeRate} = \frac{3}{9} \approx 33.3\%.
\]

Late verified: R02 and R08 = 2. Incomplete: R03, R06, R09, and R12 = 4. Hold = 1, valid denial = 1, future due = 1 (excluded from due cohort).

Per-target verified count:

```text
Five completed requests: 5 * 5 = 25 verified targets
Four incomplete requests: 3 + 4 + 2 + 4 = 13 verified targets
Total: 38 verified target obligations / 45 mandatory obligations
```

\[
\operatorname{TargetVerifiedRate}=\frac{38}{45}\approx84.4\%.
\]

**55.6% request completion never contradicts 84.4% target verification.** A request closes only when **all mandatory targets** meet approved criteria; per-target ratios cannot replace request-level ratios.

### 47.4. Key Test Findings

Suppose the latest test run uncovers:

| Test | Observation | Outcome |
| --- | --- | --- |
| Canonical request / idempotency | Retries spawn zero new obligations | `PASS` |
| Cross-tenant deletion | Tenant B stays intact in scope | `PASS` |
| Primary DB | Negative read passes | `PASS` |
| Search / RAG | R03 still serves synthetic deleted chunk | `FAIL` |
| Processor evidence | R06 received ACK only; child copy unseen | `PENDING`/`UNKNOWN` |
| Backup restore gate | R12 quarantine skipped ledger replay | `FAIL`/`PENDING` |
| Object versions | Required versions reconciled in scope | `PASS` |
| No-raw logs | Fake secret absent at inspected sinks | `PASS_WITH_SCOPE` |
| Copy inventory | Unregistered export relation spotted | `UNKNOWN` scope |
| Release verdict | Required high-risk tests incomplete | **`NOT_APPROVED`** |

### 47.5. Post-Snapshot Newly Discovered Copy

On 06/12, a mandatory RAG copy is discovered missing from R04's manifest. Once confirmed mandatory under policy, **R04's current state moves to `REOPENED`/`RECONCILING`**; on the new snapshot, verified requests drop to 4/9:

\[
\frac{4}{9} \approx 44.4\%.
\]

Preserve the published historic report intact; emit a versioned correction stating cause, effective/event timestamps, and scope. Once targets enter the target-level denominator, **do not reuse `38/45` without re-evaluating manifests**.

### 47.6. Reviewer-Ready Summary Report

```text
Test package: DELETION-READINESS-DEMO-2026-11
Policy: DELETION-PRODUCTION-GATE-V1 (draft example)
Cohort: eligible canonical requests due Nov 2026 UTC
Snapshot: 2026-12-05T00:00:00Z

Canonical requests due: 9
Verified complete as-of: 5 / 9 = 55.6%
Verified complete on time: 3 / 9 = 33.3%
Late verified: 2
Incomplete: 4 (R03, R06, R09, R12)
Mandatory targets verified: 38 / 45 = 84.4%

Separate outcomes:
  Authorized hold: 1
  Validly denied: 1
  Future due: 1

Critical observations:
  R03 synthetic RAG retrieval still returns deleted data
  R06 processor copy visibility incomplete
  R12 backup restore gate not verified
  Newly discovered export requires scope reconciliation

Release gate: NOT_APPROVED
All copies physically erased: NOT CLAIMED
All source/processor data paths fully inventoried: NOT CLAIMED

Later R04 RAG discovery:
  Reopen current case; retain original historical report
  Re-evaluate manifest and metrics as of new snapshot
```

**This synthetic exercise builds test-interpretation skill**, not live metrics, SLAs, or organizational compliance.

## 48. Practice Lab: Building "Deletion Tested" Evidence

Using Section 47's architecture and metrics, complete the following:

1. Draft canonical request, eligibility, retention, and hold contracts.
2. Select the due cohort accurately yielding 9 eligible requests.
3. Calculate 55.6% as-of, 33.3% on-time, and 84.4% target verification separately.
4. Build mandatory target manifests carrying source revisions and copy graphs.
5. Specify accepted verification methods for DBs, objects, CDNs, search, vendors, and backups.
6. Draft YAML run manifests preserving `PENDING`/`UNKNOWN` without auto-passing.
7. Write JSON Schema event contracts plus business validation checks.
8. Query unverified mandatory targets lacking accepted evidence in SQL.
9. Detect missing/empty manifests to eliminate vacuous-truth bugs.
10. Execute the Python evaluator over synthetic inputs.
11. Design mTLS/signed callback intake keeping reviewers separated.
12. Write negative tests for tenant mismatches and legal holds.
13. Implement tombstone revision ordering defeating stale CDC replays.
14. Build isolated backup restore-gate tests.
15. Target noncurrent object versions cleanly in deletion checks.
16. Verify no-raw hygiene across error, retry, and vendor paths.
17. Catalog vendor account, product, subprocessor, and backup limits.
18. Assign owners and remediations for R03, R06, and R12.
19. Reopen R04 cleanly with versioned metric corrections preserving history.
20. Write reviewer-ready scope-bounded sign-off statements.
21. Configure hard stops for cross-tenant harm and data resurrection.
22. Build dashboards pairing DCR with uncertainty and coverage metrics.
23. Enforce cleanup of test fixtures alongside evidence retention rules.
24. Author incident runbooks for CDN/RAG serving post-delete.
25. Explain why 100% test pass rates never guarantee all copies everywhere vanished.

### Grading Rubric

| Criterion | Meets Standard When |
| --- | --- |
| Canonical requests | Proper dedup without inflating denominators |
| Eligibility | Holds, denials, and deadlines explicit |
| Target completeness | Source/copy graphs and unknowns listed |
| Evidence | Exact methods, times, targets, scopes, versions |
| Math accuracy | 5/9, 3/9, and 38/45 calculated cleanly |
| Safety | Cross-tenant, stale replay, public reads fail closed |
| Lifecycle | Backups/holds/retention never mislabeled physically purged |
| Privacy | Synthetic fixtures and metadata-only audits |
| Third parties | `ACK` ≠ complete; scoped attestations enforced |
| Governance | Owners, findings, approved exceptions/reviews |
| Release | Fails closed when critical tests fail |
| Temporal integrity | Reopened R04 generates versioned corrections |
| Interpretation | Zero unsupported claims of all copies erased |

## 49. Operational Checklist Prior to Production Sign-Off

### A. Policy and Scope

- [ ] Canonical eligible deletion requests and identity authZ designed.
- [ ] Classification, purpose, retention, hold, and denial rulings match authority.
- [ ] Effective deadlines and clock anchors reviewed.
- [ ] Source revisions, tombstones, versions, and tenant bounds defined.
- [ ] Inventories cover active, derived, backup, vendor, and ephemeral stores.
- [ ] Missing source/target visibility tracked as `UNKNOWN` with assigned owners.

### B. Testing and Verification

- [ ] Positive authZ/eligible deletion tests PASS within approved scope.
- [ ] Negative cross-tenant, unrelated-record, and hold tests PASS.
- [ ] Primary DB transactions, replicas, and views checked.
- [ ] Object current/noncurrent versions, links, and CDN caches checked.
- [ ] Cache/search/RAG/analytics derived paths pass deletion propagation tests.
- [ ] CDC/outbox/DLQs/retries/idempotency/tombstones pass anti-replay tests.
- [ ] Vendor ACKs, attestations, and child copies reconciled cleanly.
- [ ] Backup/DR current-ledger restore gates pass inside isolation.
- [ ] Staging, CI, dev/test, and logs carry no-raw and cleanup proofs.
- [ ] Failures, timeouts, and out-of-order events create zero false completions.
- [ ] Synthetic canaries exclude live PII and active secrets.

### C. Release and Aftercare

- [ ] All hard stops resolved or under authorized scoped/expiring exceptions.
- [ ] Evidence lists policy, method, time, tenant, version, reviewer, and limits.
- [ ] DCR tracks canonical requests, surfacing pending/unknown/held separately.
- [ ] Evidence vaults and reports omit raw identity secrets.
- [ ] On-call, alerts, reopen hooks, and regression tracking live.
- [ ] Schema, vendor, model, and backup edits wired to retest triggers.
- [ ] Rollbacks cannot revive deleted or reclassified records.
- [ ] Risk owners sign strictly within scope without overclaiming all-copy purge.
- [ ] Incident runbooks and Privacy/Legal escalation routes ready.
- [ ] Historic test verdicts never overwritten upon corrections.

## 50. Common Pitfalls When Claiming "Deletion Tested"

1. **Hitting `DELETE` successfully once** and signing off.
2. **Reading HTTP 202 as `"data erased"`** when merely accepted.
3. **Treating job exit code 0 as `"all targets verified"`** without readbacks.
4. **Assuming deleted DB row equals all copies gone.**
5. **Skipping replicas, materialized views, caches, and search indexes.**
6. **Ignoring object versioning** where delete markers leave noncurrent v1 readable.
7. **Skipping tests on stale presigned URLs and CDN edges.**
8. **Testing only authenticated main routes** while ignoring alternate APIs.
9. **Skipping cross-tenant checks**, deleting peer customers' records.
10. **Letting clients dictate deletion statuses, clocks, or holds.**
11. **Failing to deduplicate retries**, corrupting denominators.
12. **Skipping partial-commit and timeout checks**, causing false completion.
13. **Omitting transactional outboxes/idempotency**, dropping or doubling events.
14. **Letting stale CDC updates overwrite tombstones**, resurrecting rows.
15. **Replaying raw DLQ payloads post-delete**, recreating records.
16. **Skipping reindex/rebuild tests** where search/RAG surfaces deleted rows.
17. **Equating substring canary absence with AI/embedding erasure.**
18. **Equating source file deletion with model unlearning.**
19. **Omitting processors and subprocessors** from target inventories.
20. **Conflating vendor ACKs with verified completion.**
21. **Accepting vendor attestations naming wrong products, accounts, or regions.**
22. **Ignoring immutable backups** instead of enforcing expiry and restore gates.
23. **Calling `BACKUP_CONTROLLED_PENDING_EXPIRY` `"physically purged."`**
24. **Restoring old snapshots into serving without reconciling current ledgers.**
25. **Assuming key destruction removes independent plaintext copies.**
26. **Applying unauthorized fake holds** to dodge deletions.
27. **Purging lawfully held evidence** to shrink backlog metrics.
28. **Resetting retention clocks upon data migration.**
29. **Neglecting no-raw logs** so deletion jobs spawn fresh PII logs.
30. **Putting raw subject IDs in audit metrics**, causing secondary leaks.
31. **Testing with live production PII**, adding unnecessary exposure.
32. **Leaving synthetic canary dumps lingering** past test TTLs.
33. **Ignoring staging, CI artifacts, and BI notebook exports.**
34. **Failing to separate submitted evidence from approved PASS.**
35. **Omitting method, signer, and `sourceRevision` from evidence records.**
36. **Ignoring evidence staleness and policy drift.**
37. **Counting verified target rows as request completion.**
38. **Restricting denominators solely to completed requests**, inflating KPIs.
39. **Hiding pending, unknown, and overdue items** from reports.
40. **Counting valid denials inside completed deletions.**
41. **Merging authorized holds into physical deletion stats.**
42. **Treating empty manifests as passing `NOT EXISTS` checks** (vacuous truth).
43. **Lacking manifest completeness gates**, overlooking missing sinks.
44. **Equating scanner 403 denied with absent PII.**
45. **Overwriting decision history**, breaking on-time metrics.
46. **Using ingestion timestamps instead of effective event times** for late events.
47. **Failing to reopen closed requests** when resurrected copies appear.
48. **Leaving unknown vendors and pending backups ownerless.**
49. **Celebrating overall pass percentages while critical blockers stay open.**
50. **Lacking rollback and incident runbooks**, causing unsafe restores.
51. **Skipping retests after SDK, schema, or provider updates.**
52. **Using green dashboard screenshots instead of per-target proofs.**
53. **Assuming artifact hashes guarantee full/accurate inventories.**
54. **Using WORM audit vaults as an excuse to hoard raw PII forever.**
55. **Failing to govern evidence exports, recipients, and expiries.**
56. **Confusing fast batch deletion throughput with accurate deletion.**
57. **Extrapolating one synthetic canary pass across all historical copies.**
58. **Failing to separate active-serving suppression from physical erasure.**
59. **Testing strictly happy paths** while skipping fault injection.
60. **Mistaking written Markdown docs for live production assurance.**

## 51. Self-Check Questions

1. Does HTTP 204 alone prove all copies were physically erased?
2. Do production deletion suites require canonical requests and mandatory targets?
3. Does one verified target make a multi-target request complete?
4. Can a missing manifest be treated as empty targets yielding 100% completion?
5. Must actor authorization and tenant isolation be tested before deletion?
6. Does a valid legal hold mean data was deleted?
7. Do legal holds require explicit scope, authority, review, and restricted use?
8. Does a processor ACK equal a full completion attestation?
9. Can scoped attestations satisfy policy when explicitly approved for that target/method?
10. Do object delete markers automatically purge all noncurrent versions?
11. Does a negative DB query prove backups hold zero remaining copies?
12. Can replaying stale revision events resurrect deleted data?
13. Do tombstones and version-aware consumers help stop stale replays?
14. Do DLQs, logs, CI, and test stores belong in deletion copy targets?
15. Can synthetic canaries replace live production data in negative suites?
16. Does exact marker absence prove vectors/models hold zero derived trace?
17. Do RAG chunks and embeddings require lineage and deletion propagation?
18. Can valid immutable backups remain restricted until scheduled expiry?
19. Do restores from older backups require current deletion/hold/classification gates?
20. Can on-time DCR and verified-as-of DCR differ?
21. Can per-target verification rates exceed request-level completion rates?
22. Should pending or unknown due requests be dropped from denominators simply because they remain unfinished?
23. Should validly denied requests be counted as deleted?
24. Must reopened requests preserve prior decision history alongside corrections?
25. If a source scanner loses permissions, does that mean zero data remains?
26. Must vendor attestations bind exact product, account, region, and method scope?
27. Must suites test timeouts, duplicates, and partial commits?
28. Does a 100% passing test suite prove all live production requests finished cleanly?
29. Can a single critical cross-tenant deletion bug block release as a hard stop?
30. Does writing this lesson prove code/tests already ran in production?
31. Must evidence vaults and metadata obey minimization, access, and retention controls?
32. Should a client-sent `VERIFIED` callback be trusted automatically?
33. Do 5/9 as-of and 3/9 on-time contradict each other?
34. Does 38/45 target success equal 38/45 request success?
35. Should discovering a missed mandatory RAG copy post-closure trigger reopening?

**Answers:** **2, 5, 7, 9, 12–15, 17–21, 24, 26, 27, 29, 31, 33, and 35** are **Yes**. **1, 3, 4, 6, 8, 10, 11, 16, 22, 23, 25, 28, 30, 32, and 34** are **No**.

For Q9, conclusions hold strictly within the **attestation's exact scope** and must never claim physical erasure unless the method proves it. For Q18, backups pending expiry require strict restriction and restore gates under policy. For Q33, differing numerators prevent contradiction. For Q35, validate scope/authority/version, keep older records intact, and issue versioned corrections.

## 52. Glossary, Quick Checklist, and Takeaways

### Glossary

| Term | Meaning |
| --- | --- |
| **Deletion readiness** | Demonstrable compliance of deletion workflows with policies and targets |
| **Canonical request** | Single deduplicated processing obligation |
| **Eligibility** | Qualification for processing under authoritative rulings |
| **Legal hold** | Authorized preservation binding exact scope, time, and restricted access |
| **Mandatory target** | Copy or channel required to meet accepted post-delete conditions |
| **Target manifest** | Versioned registry of required targets and lineage |
| **Deletion evidence** | Observations/artifacts backing scoped verdicts |
| **Verified with scope** | Proven outcome bound to exact path, method, and timestamp |
| **ACK received** | Receipt acknowledged—never proof of completion |
| **Scoped attestation** | Third-party confirmation bound by product, account, method, and limits |
| **Tombstone** | Versioned deletion marker preventing replay resurrection |
| **CDC** | Change Data Capture streaming row mutations |
| **DLQ** | Dead-Letter Queue storing failed messages (often holding stale payloads) |
| **Idempotency** | Repeated executions yielding identical logical effect |
| **Active-serving suppression** | Target paths proven to stop serving deleted records |
| **Physical erasure** | Byte destruction per accepted method and target bounds |
| **Controlled backup expiry** | Valid backup held restricted until scheduled retirement |
| **Restore gate** | Quarantine enforcing current deletion, hold, and ACL rules pre-serving |
| **Derived data** | OCR, analytics, features, RAG chunks, embeddings, and derived copies |
| **Synthetic canary** | Fabricated safe test marker verifying deletion paths |
| **Evidence vault** | Access-controlled store holding restricted proofs |
| **DCR** | Deletion Completion Rate defined per metric contract |
| **PENDING / UNKNOWN** | Unfinished or unobservable targets lacking proof |
| **Reopened** | Closed request reopened due to newly spotted copies or regressions |
| **Hard stop** | Release-blocking critical gate upon unacceptable risk |
| **Residual risk** | Documented remaining risk carrying owner and controls |

### Quick Pre-Production Checklist

- [ ] Authorized policies, canonical deletion requests, and eligibility rules active.
- [ ] Data inventories and mandatory target manifests complete and verified.
- [ ] Classifications, purposes, retention, holds, and subject/tenant scopes accurate.
- [ ] Primary DBs, object versions, caches, search, RAG, and analytics tested.
- [ ] CDC, DLQs, retries, duplicates, out-of-order, and anti-replay tests PASS.
- [ ] Isolated backup/DR restore gates pass cleanly.
- [ ] Vendor/subprocessor evidence and explicit unknowns documented.
- [ ] Temp, CI, dev/test, and log paths carry no-raw and cleanup proofs.
- [ ] Negative authZ, cross-tenant, and hard-stop tests PASS.
- [ ] Per-target methods, source revisions, and observation times pinned.
- [ ] DCR tracks cohorts, numerators, denominators, and late events cleanly.
- [ ] Evidence vaults preserve privacy, integrity, reviewer separation, and retention.
- [ ] Open failures/unknowns carry owners, due dates, and escalation.
- [ ] Rollback, post-deploy, incident, and reopen workflows tested.
- [ ] Zero unsupported `"all copies erased"` claims when backups/vendors stay restricted.

### Takeaways

**"Deletion tested" must verify exact scope and invariants—not just one passing delete API call.** Prior to cutover, define **canonical requests, eligibility/holds, purposes and retention, source revisions, tenant boundaries, mandatory target manifests, and accepted verification methods**. Inspect **primary DBs, object versions, caches/CDNs, search/RAG/AI, CDC/DLQs, analytics, logs, staging, CI/test, processors/subprocessors, and backups/DR** per policy. Exercise **cross-tenant mistakes, timeouts, duplicate retries, stale event replays, rollbacks, restores, legal holds**, and blind-spot outages. **ACKs, worker exit codes, single-path 404s, and file hashes never prove physical erasure across all copies.** For valid backups and holds, enforce restricted retention and restore gates with explicit reporting instead of wiping unlawfully or claiming `"physically erased."` Rely on **synthetic canaries and minimal metadata**, keeping real PII out of tests, logs, and proofs. Report **on-time vs as-of rates and per-target vs per-request rates separately**, surfacing pending items, unknowns, and reopens candidly. Sign **production readiness** only when policy hard stops pass under named owners/reviewers with complete proof covering **verified routes alongside explicit unverified boundaries and conditions**.
