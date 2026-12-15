# Record reconciliation in migration: reconciling records, preserving policy, and data lifecycle

## 1. What is record reconciliation and what must it solve?

**Record reconciliation** is the methodical process of comparing records and related states across **the data source, transformation pipeline, target system, and downstream copies** during or after migration to determine **what migrated accurately, what is missing/extra/wrong, why discrepancies occurred, and how they must be handled**. The goal is not merely comparing two row totals. A migration can match row counts yet **assign wrong tenants, drop Restricted labels, resurrect deleted data, widen shared fields, or apply incorrect retention**.

In the **Migration** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, reconciliation must tie into building **data classification and minimization policies** spanning inventory, sensitivity labeling, processing purpose, and sharing scope, all the way through **masking, collection limitation, retention, data deletion, and protecting logs/backups/test datasets** across the entire lifecycle. When migrating to a data warehouse, SaaS, newer database version, or multi-region architecture, it is critical **never to trade away data protection just to achieve a high copy success rate**.

For example: source holds 10,000 customer records; target also holds 10,000 records. However, 100 records from tenant A mistakenly received tenant B, 50 records past retention were re-migrated, and 200 fields skipped masking. **Row count parity = 100%** still does not mean reconciliation passed.

### Learning outcomes

After this lesson, learners can:

1. Define **reconciliation units, source of truth, migration contracts, and cutover points**.
2. Distinguish **count parity, identity parity, content/semantic parity, classification/policy parity, and lifecycle parity**.
3. Choose **safe matching keys, tenant namespaces, versions, and CDC watermarks**.
4. Detect **missing, extra, duplicate, mismatched, stale, wrong-tenant, incorrectly deleted, and resurrected records**.
5. Reconcile **field-level minimization, masking, label inheritance, purpose-to-field mappings, recipient restrictions, and retention**.
6. Build a **snapshot + backfill + CDC + freeze/cutover + differential validation + repair** workflow.
7. Design **failure states, reconciliation ledgers, repair plans, risk-based triage, and rollback/restore guards**.
8. Author **PostgreSQL SQL, Java/Spring Boot, YAML, JSON, Mermaid, and Gherkin** examples.
9. Evaluate **cloud/SaaS/log/test/AI/search-index copies** and evidence limitations.
10. Practice with a multi-tenant scenario, test matrix, exercises, and operational checklists.

## 2. Concepts that must not be confused

| Concept | Meaning | Boundary |
| --- | --- | --- |
| **Migration** | Moving data/processes from an old system to a new one. | May include schema transformation, re-keying, or changing storage/processors. |
| **Reconciliation** | Proving/identifying variances against contract and scope. | Does not automatically repair every discrepancy. |
| **Validation** | Checking invariants, rules, quality, and controls. | Part of reconciliation; can run pre- or post-cutover. |
| **Matching/record linkage** | Determining whether two records represent the same logical entity. | A fuzzy match is not authorization to merge data. |
| **Deduplication** | Resolving duplicate records/events per rules. | May reduce valid row counts; must preserve lineage. |
| **Transformation** | Changing schema/format/fields; may mask/tokenize/drop. | Expected differences require a contract, not a default error. |
| **CDC (change data capture)** | Tracking source inserts/updates/deletes after snapshot. | Requires ordering, watermarks, schema versions, and deletion semantics. |
| **Backfill** | Transferring historical data in batches. | Does not replace CDC or deletion ledgers. |
| **Cutover** | Switching read/write authority to target. | Only after gates and a sufficiently safe rollback plan. |
| **Rollback** | Returning to the legacy system/previous version per plan. | Must not automatically resurrect expired or deleted data. |
| **Retention reconciliation** | Verifying retention/deletion/hold schedules post-migration. | Distinct from count reconciliation. |
| **Copy inventory** | Catalog of sources, replicas, caches, exports, logs, backups, downstreams. | A single target database does not cover every data copy. |

### Reconciliation checks *contract equivalence*, not necessarily byte-for-byte equality

If migration intentionally **removes date_of_birth because it is no longer necessary**, source having DOB while target omits it is **expected minimization**, not a missing-data error. If source stores plaintext emails while target stores only **tokenized contact routes**, raw string comparison is flawed by design; you must verify **the intended transformation and fitness for the approved purpose**, never restoring raw emails into target just to pass a checksum.

### Never infer correctness from a single signal

A record having the **same ID** is not guaranteed to carry the right tenant/version; having the **same hash** does not guarantee right sharing permissions; **all CDC offsets applied** does not prove no DDL or vendor copies were missed. Multiple evidence layers must corroborate one another.

## 3. Threat model: what risks arise when reconciliation fails?

Common failure scenarios:

| Failure mode | Example | Impact |
| --- | --- | --- |
| **Missing record** | A user order disappears due to a batch timeout. | Loss of integrity; broken business/subject rights. |
| **Extra record** | An expired batch is backfilled again. | Over-retention and data resurrection. |
| **Wrong tenant mapping** | Legacy IDs collide between tenants A and B. | Cross-tenant access and confidentiality breach. |
| **Duplicate entity** | Retries create two customer profiles. | Broken consent/retention, repeated notifications, identity confusion. |
| **Field corruption** | Unicode normalization, timezone, decimal precision errors. | Lost meaning; corrupted business operations/identifiers. |
| **Classification downgrade** | Restricted -> Internal from a default label. | Weaker DLP/masking/encryption/access controls. |
| **Purpose/recipient drift** | Target data lake shares fields with new analytics. | Exceeds permitted processing purpose. |
| **Masking failure** | CSV export loses redaction while retaining a test tag. | Raw sensitive data exposed on a new channel. |
| **Delete/hold conflict** | Tombstone arrives late; target keeps a deleted record. | Over-retention and unauthorized restoration. |
| **CDC ordering bug** | DELETE at offset 200 overwritten later by stale INSERT at offset 180. | Resurrected record. |
| **Audit gap** | Log collector went offline during cutover. | Inability to verify actions/violations. |
| **Backup/derived copies** | Primary target deleted while vector index/backup retains data. | Data persists outside target. |
| **Reconciliation data leak** | Tool dumps raw PII into diff reports. | Creates new uncontrolled copies. |
| **False parity** | Row counts match despite flawed 1:n mapping. | Skew masked by aggregate figures. |

### Business integrity and data protection move together

Reconciling financial amounts, booking times, or email delivery routes impacts business integrity. Yet in this service, **security is not an optional post-check**: a target with accurate amounts but wrong tenant, label, retention, or public export policy must be treated as a **security/privacy blocker** prior to cutover.

### Under-observed channels

A migration may copy data through **temporary staging buckets, CDC streams, dead-letter queues, CI artifacts, developer laptops, vendor diagnostic logs, search indexes, AI embeddings, or backup snapshots**. Missing telemetry in one channel is a **coverage gap**, never proof that channel holds no data.

## 4. Defining objects, scope, and source of truth

Before writing queries, agree on **what is being reconciled**:

| Question | Example decision |
| --- | --- |
| Logical entity? | Customer, order, support ticket, document, deletion request. |
| Source of truth at what point? | Source snapshot S + CDC through committed offset W. |
| Identifying key? | Composite (tenant_ref, source_system_ref, source_record_ref). |
| Target representation? | Re-keyed to immutable target UUID, split contact fields, no DOB. |
| Data in scope? | Active records with permitted purpose and retention eligibility. |
| Expected exclusions? | Deleted/expired/unapproved fields; valid holds handled separately. |
| Transform rules? | Canonicalized phone, tokenized contact, filtered note, tier propagation. |
| Policy versions? | Classification v6, purpose-field contract v3, retention v4. |
| Time zone/watermark? | UTC, snapshot cutoff, and CDC confirmed commit sequence. |
| Copy scope? | Primary target + search/replica/cache/export/backup schedules. |

### Source of truth can differ per dimension

The source relational DB may be the **source of truth for customer status**, while the **consent service** is authoritative for permitted purpose and the **retention/deletion ledger** is authoritative for retain/delete authority. Never allow an old source DB snapshot to override the **latest deletion decision** or **latest access restriction** simply because it once contained the record.

### Snapshots need identity and versions

A reconciliation run requires **source_snapshot_ref, target_snapshot_ref, schema/policy versions, extraction time range, watermark, source instance identity, and evidence refs**. If a live source mutates continuously without a repeatable snapshot/CDC contract, the question "do both sides match?" is ill-defined.

### Data in scope does not mean all data in source

Records that are **past retention, lack a current business purpose, belong to excluded tenants, or await deletion** may have to be **absent** from target. Reconcile parity strictly across the **expected eligible subset**, while also reconciling exclusions to detect **unexpected extra/over-retained target records**.

## 5. Invariants: conditions that must hold post-migration

An invariant is a property that must be preserved or achieved after transformation, beyond row-count equality.

| Invariant class | Example statement | Evidence |
| --- | --- | --- |
| **Population** | Every eligible logical entity has exactly one expected target representation. | Source manifest, target keys, join cardinality. |
| **Identity** | Zero cross-tenant merges; source-to-target ID mapping stays stable. | Versioned ID maps, uniqueness constraints. |
| **Content/semantic** | Required non-sensitive fields retain meaning; transformed fields match spec. | Typed normalization, approved comparison methods. |
| **Classification** | No unauthorized sensitivity downgrade; labels/categories assigned accurately. | Source-target label policy tests and content canaries. |
| **Purpose/field minimization** | Target holds zero fields outside the allowlist for the new purpose. | Schema/field inventories, projection contract tests. |
| **Authorization** | Tenant/record/field access is no wider than current policy. | PEP negative tests, RBAC/ABAC mapping. |
| **Retention** | TTL/hold/expiry versions preserved or recalculated accurately. | Retention ledger/target scheduled expiry. |
| **Deletion** | Deleted/tombstoned source entities are neither accessible nor active in target. | Deletion watermark, anti-resurrection tests. |
| **Copy lifecycle** | New replicas/caches/search/backups have owners, statuses, retention. | Copy registry and sampled proofs. |
| **Audit/evidence** | Source/target transfers and repair actions emit safe traceable evidence. | Protected audit chains/metrics. |
| **Availability/performance** | Cutover causes no throughput failures or unsafe bypasses. | Load, retry, queue/backpressure tests. |

### Never "repair" by breaking a higher-priority invariant

If a target customer is absent because the source record was deleted under a new decision, **re-copying it to hit row count parity** is wrong. If target lacks DOB because the field was deliberately dropped, **restoring DOB to match a content checksum** is wrong. Repairs must follow the **expected-state contract**, not "make both sides identical at any cost".

### Gate classification

**Hard gates:** cross-tenant mapping, unauthorized Restricted disclosure, active deletion resurrection, purpose/recipient breach, raw sensitive logging, invalid current authorization. **Risk-accepted/tolerated differences** require proper authority—for instance, a low-risk display-formatting mismatch awaiting repair within a short window with a documented owner. All decisions remain subject to **legal/contractual constraints** and cannot be waived via percentage thresholds.

## 6. Logical record identity and safe matching keys

In migrations, source and target may use different IDs. Matching rules must define **identity, namespace, version, and multiplicity**.

### Composite identity

~~~text
logical_record_key =
  verified_source_system
  + verified_tenant_scope
  + stable_entity_type
  + source_record_identifier

target_key =
  allocated_immutable_target_identifier

mapping_evidence =
  run_ref
  + source_snapshot
  + mapping_rule_version
  + decision_evidence_ref
~~~

If customer_id=42 appears in both tenant A and tenant B, joining solely on 42 causes **cross-tenant contamination**. If source uses mutable emails as primary keys, an email change can make migration treat one person as two entities or merge two household members sharing an address.

### Matching approaches

| Matching approach | When to use | Pitfalls |
| --- | --- | --- |
| **Exact immutable key** | Source record has a stable ID in a clear namespace. | Overlapping tenant/source namespaces. |
| **Versioned source->target map** | Re-keying, split tables, vendor-generated IDs. | Unaudited post-cutover mapping edits. |
| **Composite business key** | Source lacks immutable IDs, but business uniqueness is proven. | Business keys can change or get reused. |
| **Deterministic normalization** | Case-folding/phone formatting/date normalization when appropriate. | Loss of meaningful distinctions, locale/Unicode quirks. |
| **HMAC or scoped token match** | Restrict raw identifier exposure inside reconciliation workspaces. | Key scope/collisions/rotation and low-entropy nuances. |
| **Probabilistic/fuzzy linkage** | Legacy records lacking reliable identifiers. | False merges; cross-person/cross-tenant privacy risks. |

### HMAC is not anonymization by itself

HMAC with a **secret key** and domain-separated scope can generate tokens for matching, yet it remains **linkable** and constitutes sensitive metadata. Never run plain SHA-256 over email/phone and treat it as anonymized: low-entropy values fall to dictionary attacks. Never embed mapping keys inside logs or SQL code; govern **KMS/rotation, access control, retention, and collision handling**.

### Fuzzy matching is a decision requiring verification

Two records sharing a name and birth date are not automatically the same person. Use **candidate generation + match confidence + independent adjudication** for ambiguous merges, especially on sensitive records. **Never auto-merge** across different tenants, under deletion/consent conflicts, or on weak similarity; record **AMBIGUOUS_MATCH** for authorized human review.

## 7. Cardinality: one-to-one, one-to-many, and many-to-one

Migrations rarely map one source row to one target row. For instance, **customer profiles split into customer, contact_route, and consent_ref**, or multiple source contact rows consolidate into one entity. Reconciliation must use **logical entities + expected transformation graphs**.

| Source->target | Example | Reconciliation condition |
| --- | --- | --- |
| **1:1** | order row -> order row, re-keyed. | One eligible source matches exactly one active target. |
| **1:n** | ticket -> ticket + redacted note + attachment ref. | Exact expected set of child objects per contract; no orphans/duplicates. |
| **n:1** | Legacy duplicate contacts -> canonical customer. | Adjudicated merge, provenance for each source, consent/retention limits. |
| **n:m** | Events -> normalized event and purpose mappings. | Explicit relation table and cardinality/field policies. |
| **1:0 intentional** | Expired/deleted record or dropped field. | Exclusion reason and deletion evidence, never flagged missing. |
| **0:1 intentional** | Newly generated target operational metadata. | Classified allowed target-only field with owner/retention. |

### Splits/merges must preserve lineage

When two source accounts merge, store **source identity references, dedup rule version, reviewer evidence, conflicts, and effective policy**. If either record has **revoked consent, stricter classification, or a hold**, never blindly pick the newest record and drop restrictions. Never merge two tenants just to reduce record counts.

### Count parity must use the right unit

For example, 1,000 source tickets split into **1,000 target ticket records + 1,000 redacted note objects + 300 attachment references**. Target count = 2,300 is **expected**, not duplication. Report **logical ticket parity = 1,000/1,000** plus child-object coverage per contract. Reconcile join/cardinality maps before computing variance.

## 8. Data boundaries: snapshots, watermarks, and consistency

In a live system, source mutates continuously. Comparing queries run at 09:00 and 09:03 creates false missing/extra discrepancies. You need **snapshot consistency and CDC high-watermarks**.

### General migration algorithm

1. **T0:** capture a source snapshot or repeatable extraction boundary, recording schema/policy/version.
2. **B0:** backfill eligible records from the snapshot and execute transformations.
3. **W0+:** emit/capture source changes post-boundary via ordered logs/CDC.
4. **Apply:** apply changes idempotently using source commit sequence, honoring tombstones and current policy.
5. **Catch-up:** target catches up to a **stable agreed watermark W**.
6. **Validate:** reconcile expected source state at W against applied target state at W, including lifecycle.
7. **Freeze/cutover:** coordinate write routing, maintenance window, or proven consistency strategy.
8. **Post-cutover:** continue reconciliation, monitor access/copies, and repair gaps.

### Event time, commit time, and received time

A business event has **occurred_at**, the source transaction has a **commit sequence/LSN**, the collector has **received_at**, and target has **applied_at**. When ordering updates/deletes, you usually need **per-key source commit ordering**, not wall clocks or HTTP arrival times. NTP synchronization does not guarantee causal order when clocks skew or queues reorder.

### Cutoff W needs evidence

If source has reached offset 500 while target has applied 490, count checks may report 10 missing rows even though the pipeline is simply catching up. A sound manifest records:

~~~text
source_snapshot_ref = snap_2026w48_demo
source_cdc_low_watermark = LSN_1000
agreed_cdc_high_watermark = LSN_1800
target_applied_watermark = LSN_1800
policy_version = label_and_retention_v6
source_schema_version = customer_v4
target_schema_version = customer_target_v5
reconciliation_state = READY_FOR_COMPARISON
~~~

Compare records only over the contractually consistent window. Streams with **multi-shard offsets** must track a **vector of watermarks/shard boundaries** instead of assuming a single global LSN when no global total order exists.

## 9. Eligible migration data and intentional exclusions

Not every source record belongs in the copy. Before extraction, define an **eligibility predicate** based on business purpose, retention, tenant scope, consent/authorization where applicable, legal holds, and object lifecycle.

| Case | Expected target state | Proof required |
| --- | --- | --- |
| **Active eligible** | Present in approved target scope. | Snapshot eligibility and identity mapping. |
| **Expired/no purpose** | Absent or properly deleted/restricted per policy. | Retention schedule and decision version. |
| **Deletion requested/fulfilled** | No active resurrection; propagation/copies managed. | Deletion ledger and anti-replay guard. |
| **Valid scoped hold** | Preserve specified evidence only under restricted purpose. | Hold authority/scope/review/release. |
| **Tenant excluded from migration** | Zero corresponding active target records. | Tenant boundary manifest. |
| **Field no longer necessary** | Field absent or transformed per contract. | Source->target field mapping tests. |
| **Unsupported format** | Quarantined/reviewed or documented exclusion, never silently clean. | Inspection status/owner and risk treatment. |
| **Ambiguous matching** | Pending human review/isolated; never auto-merged. | Candidate evidence and refusal to cross tenants. |

### Deletion decisions take precedence over old snapshots

Suppose Day 1's snapshot holds customer C; on Day 2 the system receives and processes a deletion decision; on Day 3 the slow snapshot batch reaches target. If the pipeline **INSERTs C** from the snapshot without checking the deletion ledger/CDC, C is resurrected. Enforce **current deletion authority/version**, tombstone ordering, and **blocking older writes**.

### "Not migrated" does not mean "deleted at source"

Excluding a record from target reduces only target copies. Source, backups, and staging may retain data under separate schedules; a **migration decommission/retention plan** is needed to handle source post-cutover. Never claim data subject deletion is complete based solely on target absence.

## 10. Per-field reconciliation against the migration contract

A **field mapping contract** defines expected transformation, purpose, and classification rather than column names alone:

| Source field | Target representation | Rule and rationale |
| --- | --- | --- |
| tenant_id | verified_tenant_ref | Preserve trusted namespace; no client override. |
| customer_id | target_customer_ref + ID map | Stable identity; protected mapping. |
| customer_email | contact_route_token | Remove plaintext for delivery purpose where approved. |
| phone | omitted from analytics target | Not needed for approved reporting. |
| order_amount | exact decimal + currency | Preserve financial meaning; zero rounding drift. |
| created_at | UTC timestamp with documented precision | Avoid timezone ambiguity. |
| free_text_note | redacted_issue_summary | Minimized output with residual-sensitive content review. |
| sensitivity_label | effective classification and provenance ref | No unauthorized downgrade. |
| retention_until | target retention rule/version | Respect current applicable schedule. |
| deletion_state | deletion/tombstone ledger ref | Prevent resurrection and replay. |

### Distinguishing three kinds of discrepancies

1. **Expected transform:** canonical email lowercasing for routing when permitted by spec, dropping DOB, tokenization, splitting tables.
2. **Unexpected data mismatch:** wrong amount, mislinked customer entity, redaction leaking raw notes, missing required label.
3. **Not comparable / unknown:** raw source inaccessible, target vendor provides no mapping, unsupported format, missing policy version.

Mark **EXPECTED** only with an **approved rule version** and test; never use a broad "known difference" catch-all to mask real mismatches.

### Careful data normalization

Common pitfalls include: leading zeros in account numbers, Unicode combining marks, locale-specific case folding, E.164 phone numbers with extensions, addresses not normalizable via simple trimming, timestamp DST transitions, decimal vs floating point, NULL vs empty string, JSON field/array ordering, enum renames, and invalid byte encodings. **Normalize only what the contract defines**, without stripping away meaningful differences.

## 11. Row hashes, checksums, and when they mislead

Checksums detect changes quickly, yet **matching hashes or checksum sums** do not prove policies are right or source-target semantics align for business operations.

### Comparison model

~~~text
canonical_compare_payload(record, contract_version) =
    approved_fields_only
  + normalized_types_and_nulls
  + stable_key_and_schema_version
  + explicit redacted_or_tokenized_placeholders

content_fingerprint =
    collision-resistant digest of canonical payload

not included in generic report:
    raw PII, secret, free-text sensitive body, full source dumps
~~~

### Distinguishing hash vs HMAC

Hashes of **phone/email/small categorical domains** can be guessed; use HMAC with a protected key when **comparison tokens** must cross a data boundary, keeping in mind HMAC **does not make identifiers anonymous** and still permits linkability. If two systems use different keys, tokens cannot be compared directly; use a **trusted comparison service** rather than pushing plaintext out to analytics.

### Limitations

| Issue | Example | Mitigation |
| --- | --- | --- |
| **Order dependence** | Reordered CSV/JSON keys alter the hash. | Versioned canonicalization. |
| **Numeric precision** | 1.0 vs 1.00; float rounding. | Typed decimal comparison. |
| **Semantic transform** | Source plaintext vs target token. | Transform-specific expected-value tests. |
| **Null ambiguity** | NULL vs empty string. | Explicit contract semantics. |
| **Hash collision** | Digest equality is not absolute mathematical proof. | Strong digest plus independent checks/risk assumptions. |
| **Low entropy** | Email hashes reversed via dictionaries. | Protected HMAC/keys and access controls. |
| **Data leakage** | Logs print canonical payloads for debugging. | Safe hashes/counters/evidence refs only. |
| **Wrong tenant** | Identical content under wrong owner mapping. | Include verified tenant/identity in invariants. |
| **Lost label** | Identical data bytes while target is Public. | Compare policy metadata separately. |

### Aggregated hashes are insufficient for triage

A per-partition Merkle tree/checksum isolates discrepancies fast, yet failures require authorized **key-level differential reconciliation**, not dumping whole buckets. If checksums match while record count/label/ACL/retention checks fail, migration still fails.

## 12. Reconciliation states and discrepancy classification

A run should distinguish **technical job status, per-record state, and risk evaluation outcome**. Never collapse everything into SUCCESS/FAILURE.

### Record states

| State | Meaning | Action |
| --- | --- | --- |
| **MATCHED_EXPECTED** | Source eligible and target conforms to contract. | Mark verified with reference/version. |
| **MISSING_TARGET** | Expected active target record absent. | Check CDC lag; repair if genuinely required. |
| **UNEXPECTED_TARGET** | Target record lacks an expected eligible source. | Quarantine/review deletion/tenant. |
| **DUPLICATE_TARGET** | Multiple active targets for one logical source. | Investigate retries/re-keying; fix references. |
| **AMBIGUOUS_MATCH** | Candidate mapping lacks sufficient evidence. | Human review; no unsafe auto-merge. |
| **CONTENT_MISMATCH** | Required semantic content differs from contract. | Diff typed fields; verify transform. |
| **POLICY_MISMATCH** | Wrong label, purpose, tenant rights, masking, or recipient. | Security/privacy blocker; contain access. |
| **RETENTION_MISMATCH** | Wrong TTL/hold/schedule. | Correct via current lifecycle authority. |
| **DELETE_NOT_PROPAGATED** | Source deletion/tombstone not yet applied. | Halt active use; repair deletion/copy graph. |
| **RESURRECTED** | Old source/backup event restored a deleted record. | Immediate anti-replay containment. |
| **CDC_PENDING** | Target has not yet reached agreed watermark. | Wait/retry; do not call permanently missing. |
| **EXPECTED_EXCLUSION** | Record deliberately omitted per approved rule. | Proof of exclusion and target absence. |
| **UNSUPPORTED/UNKNOWN** | Missing scan/source/target evidence. | Quarantine/owner; never fabricate match. |

### Run states

~~~text
PLANNED
 -> SNAPSHOT_CAPTURED
 -> BACKFILLING
 -> CDC_CATCHING_UP
 -> READY_FOR_RECONCILIATION
 -> VALIDATING
 -> REVIEW_REQUIRED / REPAIRING / VALIDATED
 -> CUTOVER_ELIGIBLE
 -> CUTOVER_COMPLETED
 -> POST_CUTOVER_MONITORING
 -> CLOSED_WITH_EVIDENCE

Any stage -> SUSPENDED or FAILED
~~~

**VALIDATED** holds only for a specific run/scope/watermark; migration may still require ongoing **post-cutover/late-data monitoring**. If any security invariant fails, never mark CUTOVER_ELIGIBLE regardless of low total mismatch counts. Where evidence hits visibility boundaries, mark **PARTIAL/UNKNOWN**.

## 13. Security-aware migration and reconciliation architecture

~~~mermaid
flowchart TD
    SRC[("Source data and versions")] --> SNAP["Consistent snapshot / eligibility filter"]
    SRC --> CDC["Authenticated change log / CDC"]
    POLICY[("Classification / purpose / retention / deletion authority")] --> SNAP
    POLICY --> NORMAL["Trusted transform / policy mapping"]
    SNAP --> NORMAL
    NORMAL --> TARGET[("Target primary store")]
    CDC --> ORDER["Deduplicate + order by commit sequence"]
    ORDER --> FILTER["Check deletion, hold, label, purpose at apply time"]
    FILTER --> TARGET
    TARGET --> COPY[("Search / cache / vendor / replica / backup targets")]
    SNAP --> MAN[("Versioned expected-state manifest")]
    ORDER --> MAN
    POLICY --> MAN
    MAN --> RECON["Reconcile identity / semantic / policy / lifecycle"]
    TARGET --> RECON
    COPY --> LIFECYCLE["Per-copy and recipient disposition"]
    LIFECYCLE --> RECON
    RECON --> TRIAGE["Variance findings with evidence and severity"]
    TRIAGE --> FIX["Scoped correction / delete / reclassify / replay"]
    FIX --> TARGET
    TRIAGE --> GATE{"All hard gates pass at agreed watermark?"}
    GATE -- "No" --> HOLD["Block cutover; contain or remediate"]
    GATE -- "Yes" --> CUT["Controlled cutover and continued monitoring"]
~~~

### Trust boundaries

**Source** does not necessarily retain current decision authority for **deletion, consent, legal holds, or recipients**. The **transform stage** must read **trusted policy metadata**, never trusting client-declared target field labels. The **reconciliation tool** should ingest only **minimal safe digests/metadata**; raw sensitive fields are compared solely via a restricted service when necessary and permitted. **Copy graphs** contain destinations without full verification support, so report **KNOWN/PARTIAL/UNKNOWN**.

### Separating control plane and data plane

Control plane: migration plans, approved contract versions, run manifests, decisions, owners, and evidence. Data plane: snapshot reads, CDC, transforms, writes, egress/copy creation. A control-plane change **does not automatically fix target data**; verify actual policy enforcement and target access.

## 14. Snapshot + CDC: preventing lost updates and late deletions

A common pattern combines a **consistent snapshot** with **CDC** to avoid hours-long downtime. Yet the seam between snapshot and CDC is precisely where duplicates, lost updates, or resurrections occur.

### Ordering invariants

1. **Every logical key** has a monotonic source event sequence or equivalent source transaction ordering.
2. Backfill carries a **snapshot version/LSN boundary**; CDC events older than the current applied target version do not overwrite.
3. DELETE/TOMBSTONE carries a **version** and current deletion policy, not an ignorable null update.
4. Replay/duplicate events must be **idempotent**, creating no extra copies/notifications.
5. Schema evolution is handled per **version**; unknown sensitive fields never self-expose.
6. **Current access/retention decisions** are re-evaluated at apply time instead of blindly retaining expired source policies.
7. If offsets arrive out of order or unknown, **pause/quarantine/repair** instead of assuming last-arrived equals latest state.

### Example of a broken sequence

~~~text
T0: snapshot says customer C active, version=10
T1: source C receives deletion, version=11
T2: CDC deletion version=11 reaches target
T3: delayed snapshot writer inserts C version=10

Incorrect outcome: target C active again
Correct outcome: version 10 cannot supersede delete version 11
~~~

### CDC does not guarantee eventual correctness

CDC connectors can skip **truncate/drop table, nonlogged fields, schema additions, retention job deletes, vendor-side changes**, or a shard dropping logs. Require **source discovery, heartbeat/gap counts, checkpoints, DLQ reconciliation, schema contract tests, and independent sampling**. Advancing offsets does not prove data correctness.

### When source and target write concurrently

Dual writes invite **split-brain**: new customer in source, stale customer in target, or conflicting updates on both. Define **one authoritative writer per field/time phase**, resolving conflicts via **version/causal metadata** rather than auto-applying wall-clock last-write-wins for PII/consent/deletion. If authoritative state cannot be determined, mark **CONFLICT_REVIEW_REQUIRED**.

## 15. Cutover gates and go/no-go decisions

Cutover requires an **evidence-backed gate suite**, not just a promise of "99.99% migrated".

| Gate | Check | Action on failure |
| --- | --- | --- |
| **Snapshot+CDC completeness** | All relevant sources/shards at agreed watermarks; gaps known. | Delay cutover/reconcile. |
| **Logical entity coverage** | Expected eligible records mapped; splits/merges approved. | Investigate missing/duplicates. |
| **High-impact identity** | Zero wrong-tenant or unreviewed ambiguous sensitive merges. | Hard stop and containment. |
| **Critical fields** | Required purpose fields semantically accurate. | Repair/retest before use. |
| **Minimization** | Zero unapproved fields copied; prohibited source data excluded. | Hard stop/delete unintended copies. |
| **Classification** | Zero unapproved downgrades/unknown sensitive metadata. | Fix labels/PEP and rescan. |
| **Authorization** | Current tenant/object/field/purpose rights enforced. | Hard stop; negative tests. |
| **Retention/deletion** | Zero resurrections; hold/expiry/deletion states reconciled. | Hard stop and lifecycle repair. |
| **Downstream copies** | Owners/recipients/retention set for new replicas/exports/logs. | Restrict egress; track pending evidence. |
| **Audit** | Safe migration/reconciliation/repair logs healthy. | Fail-safe strategy/incident. |
| **Operational reliability** | Replays/retries/backpressure/rollback safe. | Canary/rehearsal before switch. |

### Zero-tolerance vs tolerated variances must stay distinct

Never set "PASS if under 0.1% wrong tenants" or "acceptable if under 5% resurrected deletes". **Certain security/privacy violations are hard blockers** per threat model/policy. For low-risk discrepancies such as harmless display formatting, organizations may accept a **documented bounded remediation window** with an **owner, deadline, compensating controls, and evidence**.

### Never switch read traffic automatically from a single dashboard

Go/no-go requires **authorized sign-offs** from data owner, platform, security/privacy, and business operator based on risk. Aggregate scores cannot override hard gates. If watermarks or policy snapshots are no longer current at cutover time, re-evaluate.

## 16. Rollback, restore, and migration decommission

Rollback can reintroduce **source schemas, older labels, old IAM roles, or deleted data**, so it is never a "clean undo" from a data protection standpoint.

### Minimum rollback plan

1. Define the **cutover owner and triggers**: error rate, data variance, access violations, change lag.
2. Define **write authority** during rollback: post-cutover target writes must reconcile back to source or queue/replay with versions.
3. Preserve **current independent deletion/retention/hold/consent decisions** when returning to source.
4. Prohibit restoring old **authorization policies, active tokens, expired sharing links, or stale classifications**.
5. Audit target **downstream copies** created post-cutover; code rollback does not remove them.
6. Audit **rollback actions, affected objects/tenants, and delivery/notification side effects**.
7. Reconcile again at a **new agreed watermark** and verify current PEP controls.

### Source decommission

Post-cutover, the old source can linger as a **shadow database**. Decommission plans require an **owner, access restrictions, legal/operational retention, backup expiry, restore procedure, and database snapshot deletion evidence**, not just stopping the service. A source archive under valid hold requires restricted access; it does not automatically become an analytics data lake.

### Restore tests must never resurrect deleted data

A proper restore test loads the backup into an **isolated environment**, applies **current deletion tombstones and revocation controls before opening access**, verifies zero forbidden egress, and records only **safe evidence**. Production plaintext never needs copying onto a dev laptop to prove restore capability.

## 17. Data classification and label reconciliation

Migration alters **data location, format, derived representations, default roles, and schema names**. Labels can get dropped or misapplied when CSV/JSON/Parquet/SaaS lack native metadata support.

| Case | Common failure | Invariant |
| --- | --- | --- |
| **Column rename** | Source confidential_note -> target note defaults to Internal. | Preserve/re-evaluate effective classification. |
| **Schema split** | One Restricted field split across multiple columns. | Every derived field carries classification/lineage. |
| **Merge** | Public and Restricted records combined into a Public shared object. | Apply protective tier and enforce per-field access. |
| **File export** | Confidential label lost in CSV. | Egress policy and recipient classification independent of file metadata. |
| **Free-text transform** | PII redacted while residual identifiers remain. | Validate actual output, not just transform job success. |
| **AI summary** | Generated inference is more sensitive than masked input. | Classify output independently. |
| **Search/vector index** | Source label fails to propagate to index. | Restrict retrieval using current source/derived policy. |
| **Test backup** | Production data labeled Synthetic. | Provenance/content review and isolation. |

### "Same label text" is not enough

A label named **Confidential** in source taxonomy v2 may map to different rules in target taxonomy v5. Require **canonical classification refs, taxonomy versions, policy mapping reviews, scopes, and effective timestamps**. If source carried category SECRET while target only keeps Confidential, downstream secret controls may vanish; compare both **tiers and multi-label categories**.

### Never downgrade labels automatically after masking

A dataset with masked/tokenized fields may still be re-identified via **joins, quasi-identifiers, small cohorts, or key access**. Any declassification requires an **approved transformation + residual risk/recipient review**, never defaulting pseudonymized data to Public.

### Metrics

Track **label coverage, label accuracy on conclusive samples, critical underclassification, unknown labels, propagation across derived copies, and current policy control conformance**. Never infer policy PASS solely from source and target label equality.

## 18. Purpose-to-field reconciliation and data minimization

Migration target should hold only the data needed for the **approved purpose**. If source has 120 fields while target analytics requires 8, the right goal is **8 expected fields**, not 120-field parity.

### Example purpose-to-field map

~~~text
purpose = MONTHLY_DELIVERY_OPERATIONS_SUMMARY
target = restricted_reporting_dataset
allowed_fields:
  - scoped_tenant_ref
  - month_bucket
  - delivery_count
  - failed_delivery_count
  - average_delivery_latency
  - region_band
prohibited_source_fields:
  - full_name
  - raw_phone
  - raw_address
  - date_of_birth
  - internal_support_note
  - active_auth_token
~~~

### Inspect both schema and content

Omitting a phone column from the target schema is insufficient if phone numbers still appear inside **free-text notes, JSON blobs, unstructured PDFs, vendor diagnostic logs, or AI outputs**. Combine **schema allowlists, data discovery/content detection, targeted sampling, DLP/egress tests, and source-side DTO projections**.

### Never SELECT * and drop fields on the client

If a migration job reads full entities and writes raw rows into general logs or staging before dropping fields at target, extra copies have already been created. **Project at the source boundary** using **minimally scoped extraction credentials, secure transforms, encryption, and logging allowlists**. Intermediate copies require **owners/TTLs/cleanup**.

### Dropping a field is an expected transformation, not data loss

Reconciliation reports must list **dropped_by_policy fields** separately from **unexpected_missing_required fields**. If target carries a forbidden DOB column, that is an over-collection error; you cannot mark "all required fields present" and PASS.

## 19. Retention, deletion, DSAR, and legal hold reconciliation

**Deleted data** and **data retained under valid holds** are two distinct states that must appear in the expected-state manifest. Never rely on a single deleted boolean everywhere: states may include **soft delete, logical tombstone, access restriction, purge pending, backup expiry, holds, and subject requests**.

### Determining the effective decision

~~~text
effective_lifecycle_decision(record, time) =
    verified_identity_and_tenant
  + current_applicable_retention_rule
  + legitimate_processing_purpose
  + current_deletion_or_erasure_decision
  + valid_scoped_hold_if_any
  + target_copy_location_and_capabilities
~~~

This is a conceptual expression, not SQL. Decisions must distinguish **processing prohibition, access restriction, logical deletion, physical erasure, hold deferral, and periodic backup expiry**. Never assume legal holds always take absolute priority or that every DSAR demands immediate deletion; follow legal/contractual obligations and specific authority data.

### Tombstone ordering

If DELETE occurs at version=15 after UPDATE at version=14, target must never accept UPDATE=14 later. When a record must be lawfully restored under a new decision, issue a reviewed **new authorized lifecycle event/version** rather than reusing a stale INSERT.

### Lifecycle comparison table

| Source/policy fact | Target active state | Expected result |
| --- | --- | --- |
| Active eligible and not expired | Present with permitted fields. | MATCHED_EXPECTED. |
| Deletion committed at W | Still queryable as active after W. | DELETE_NOT_PROPAGATED; block cutover. |
| Expired without hold | Restored via late batch. | RESURRECTED; contain and purge/restrict. |
| Scoped valid hold on evidence | Evidence missing from preserved restricted store. | Hold reconciliation mismatch. |
| Hold released, retention expired | Target still preserved without new basis. | Over-retention requiring lifecycle review. |
| Delete request accepted by vendor | Vendor backup status unknown. | PARTIAL/UNKNOWN; do not assert full erasure. |

### Subject identity mapping

Deletion reconciliation requires **the exact person/record/tenant**. Since emails can change or span multiple contacts, never rely on email-only matching to verify a DSAR applied across every logical subject. Use **trusted subject/entity linkage** while limiting identity exposure in dashboards.

### Preventing data resurrection post-migration

Backup/restore and reindex jobs must read the **current deletion/hold ledger or revocation watermark** before serving data. A reconciliation run passing on Day 1 does not prove a snapshot restored on Day 10 remains compliant; run **restore-specific anti-resurrection tests**.

## 20. Source->target permission and recipient reconciliation

A migration may move data onto a platform with **wider default ACLs** or drop tenant predicates in queries. That constitutes a policy mismatch even when record content is flawless.

| Transition | Risk | Test |
| --- | --- | --- |
| DB row-level security -> object store prefixes | Tenant A lists Tenant B objects. | Negative list/read tests with trusted identities. |
| Internal API -> SaaS workspace | Guest permissions or default public sharing. | Effective sharing ACL/recipient review. |
| Filesystem -> cloud storage | Object ACL inherits public bucket policy. | Deny external/unmanaged access and inspect bucket policies. |
| Database -> analytics view | New derived table exposes unrestricted personal fields. | Field/row allowlist + masking tests. |
| Source crypto/key policy -> new KMS | Overbroad decrypt grants for new ETL roles. | KMS principals, audits, and cryptographic separation checks. |
| Source label -> search index | Search autocomplete leaks Restricted text. | Tenant/purpose query restrictions and sensitive phrase canaries. |
| Data -> AI vendor | Different prompt/output retention/training defaults. | Recipient/data-use/region/access and copy contract review. |

### Evaluate effective privileges, not configured role names

A role named **ReadOnly** might carry full export rights. Role mapping must audit **actual available actions** (read, list, search, download, share, update, decrypt, train, restore) and **indirect paths** like service tokens, integrations, and inherited groups.

### Never let migration tools bypass business authorization permanently

Migration workloads may require special read access within an approved window. Issue **short-lived least-privilege workload identities, exact source table/tenant filters, zero general logs, fixed destinations, and egress monitoring**, and revoke them upon completion. Never leave ETL superuser tokens in CI secrets or old machine images.

### No unauthorized duplication

If target transfers data to an unapproved region/vendor account, it is not just metadata drift: an **external copy** may have been created requiring containment, deletion/vendor review, and an evidence-backed incident assessment. Retention that was valid at source may be unlawful at the new processor.

## 21. Protecting the reconciliation tool's own data

Reconciliation compares both sides, making it prone to becoming a **shadow raw-data repository**. Design **near-source/target comparison** or a trusted service operating on **safe metadata and digests** rather than exporting full source and target records into spreadsheets.

### Data permitted in the general reconciliation ledger

~~~text
run_ref
source_system_ref
target_system_ref
verified_tenant_scope_ref
opaque_source_record_ref
opaque_target_record_ref
source_commit_version
target_applied_version
comparison_contract_version
data_classification_ref
diff_category
affected_field_category_ref
expected_or_observed_state
evidence_ref
owner_ref
repair_due_at
raw_customer_value = NOT_STORED
~~~

### Do not record

Keep **full addresses, national IDs, raw emails/phones, active credentials, customer notes, source/target JSON bodies, decrypted documents, user-supplied SQL, AI prompts, and attachments** out of general logs and alert tickets. If viewing a raw value is truly required to diagnose a mismatch, open **case-scoped restricted evidence** with reviewer authority, TTL, audit-of-audit, and access justification.

### Safe matching

For sensitive fields, use a **targeted comparison service** inside an approved trust boundary returning **MATCH/MISMATCH/UNKNOWN + field category/approved evidence ref**. If HMAC tokens are needed, govern key scope and rotation; identical tokens across datasets can still leak linkability.

### Avoid real data in tests when unnecessary

Verify migration transforms with **synthetic fixtures**, including fake sensitive-pattern canaries, hostile strings, Unicode, nulls, and deletion version races. Production reconciliation must run at the real boundary under **minimum necessary access**, never copied onto personal notebooks.

## 22. Source/target scan coverage and evidence gaps

You cannot mark every source MATCHED if the comparator cannot inspect critical formats or locations. **Coverage** is an integral part of reconciliation results.

| Coverage type | Question | Without evidence |
| --- | --- | --- |
| **Inventory coverage** | Were all in-scope source assets/tenants/partitions discovered? | UNKNOWN_SOURCE_SCOPE. |
| **Extraction coverage** | Were all eligible rows in snapshot extracted? | PARTIAL_BACKFILL. |
| **CDC coverage** | Were all shards/events/deletes through W applied? | CDC_GAP/BEHIND. |
| **Field coverage** | Was nested/hidden/derived content inspected? | UNSUPPORTED_CONTENT. |
| **Permission coverage** | Were all effective IAM/DLP/recipient paths tested? | CONTROL_NOT_TESTED. |
| **Copy coverage** | Were search/replicas/caches/vendors/backups inventoried? | COPY_STATE_UNKNOWN. |
| **Deletion coverage** | Were tombstones/current ledgers reconciled across all targets? | DELETION_UNVERIFIED. |
| **Audit coverage** | Do all comparisons and repairs emit safe evidence? | OBSERVABILITY_GAP. |

### Never report zero mismatches over zero inspected

If a job scans 0 rows due to bad credentials or a missing table, **mismatch_count=0** is not PASS. Compute **compared_records, expected_records, eligible_sources, missing_shards, failed_partitions, and watermark coverage**; when the denominator is missing, report **NO_DATA**.

### Partial state is a useful output

In large systems, a SaaS may lack an API proving backup erasure; the ledger can conclude **primary object observed deleted, secondary copy DECLARED retained until expiry, offline copy UNKNOWN**. That is a bounded conclusion—never emit FULLY_RECONCILED=true.

## 23. Differential reconciliation: controlled mismatch detection

Instead of rescanning everything each time, reconcile **keys changed since the last validated watermark**, paired with **periodic full or stratified independent validation** to catch skipped CDC events.

### Layered strategy

1. **Partition aggregates:** expected source/target record counts per tenant, entity, policy version, day.
2. **Key membership:** missing/extra/duplicate/cross-tenant mappings.
3. **Field-level semantics:** compare expected approved fields and derived representations.
4. **Classification/ACL:** labels, sensitivity categories, policy enforcement, and tenant rights.
5. **Lifecycle:** deletion/retention/hold states, upcoming expiries, copy inventory.
6. **Independent sampling:** source and target reads via restricted comparator covering edge cases.
7. **Reconciliation ledger:** findings with owner, impact, proof, repair, and closure states.

### Both full scans and incremental scans carry risks

Full scans can **generate heavy reads/logs, hurt performance, and breach minimization if exporting raw values**. Incremental scans can miss **skipped CDC events, unlogged changes, schema updates, and old backup restores**. Combine both and check **source health/replication checkpoints**.

### Defining done

A run can be **RECONCILED_WITHIN_SCOPE_AND_WATERMARK** when expected records/actions/policy tests PASS and coverage satisfies the contract. That does not mean **zero unknown copies exist outside declared scope**. Dashboards must surface **scope and known unknowns**.

## 24. Error classification, triage, and repair

Every mismatch needs **risk, owner, evidence, and a repair plan**. Never tweak values randomly until counts match.

~~~mermaid
flowchart TD
    FIND["Discovered source-target variance"] --> VALID["Verify snapshot, watermark, normalization, identity"]
    VALID --> EXPECT{"Approved intentional transform or exclusion?"}
    EXPECT -- "Yes" --> DONE["Record expected result with proof"]
    EXPECT -- "No" --> SEC{"Tenant, restricted data, delete/hold or purpose breach?"}
    SEC -- "Yes" --> CONTAIN["Contain/deny cutover, incident/privacy review"]
    SEC -- "No" --> TRIAGE["Classify missing / extra / duplicate / content / lag"]
    CONTAIN --> ROOT["Find root cause and affected copies"]
    TRIAGE --> ROOT
    ROOT --> PLAN["Versioned targeted repair with approval"]
    PLAN --> EXEC["Idempotent repair respecting latest policy"]
    EXEC --> VERIFY["Independent re-reconciliation and negative tests"]
    VERIFY --> PASS{"All applicable gates pass?"}
    PASS -- "No" --> ROOT
    PASS -- "Yes" --> CLOSED["Close finding with evidence and unresolved gaps"]
~~~

### Triage criteria

| Criterion | Priority |
| --- | --- |
| Wrong-tenant mapping, unexpected public exposure, active secret. | Critical; contain promptly. |
| Deleted record resurrected, unlawful retention, wrong hold. | High/critical by impact; halt unsafe use. |
| Lost required financial data or payment status. | High integrity/business impact. |
| Missing allowed analytics aggregate due to CDC lag. | Investigate watermark; lower impact if bounded and safe. |
| Expected field dropped by minimization. | Not an error; document contract. |
| Unsupported format with unknown sensitive content. | Never auto-pass; route to review/quarantine. |

### Repairs require authority

An operator seeing customer B lacks an email must never **copy an email from customer A with the same name**. Repairs require **trusted source keys, tenant, business-purpose scope, current deletion state, approved field contract, and audit**. If target over-collected PII, repair may mean **delete/restrict**, not writing more data.

### Post-repair reconciliation

Mark **REPAIRED_VERIFIED** only with **new source/target snapshots, a versioned fix, an independent comparator, zero unintended copies, PEP tests, and lifecycle outcomes**. Never close a finding simply because SQL UPDATE returned affected_rows=1; that is merely an action receipt.

## 25. Metric dictionary: coverage, parity, mismatch, and risk

Every metric needs a **counting unit, numerator/denominator, source of truth, data snapshot, watermark, policy version, time window, and confidence/evidence state**. A pretty success rate on the inspected subset does not mean 100% of the inventory is protected.

| Metric | Formula or unit | What must be disclosed |
| --- | --- | --- |
| **Discovery coverage** | Discovered in-scope assets / independently expected assets. | Asset inventory authority and unknown sources. |
| **Extraction coverage** | Successfully extracted eligible keys / expected eligible keys at S. | Snapshot W and failed partitions. |
| **CDC catch-up** | Applied source partitions to W / required source partitions. | Per-shard watermarks, gaps, DLQ. |
| **Logical identity parity** | Matched expected logical entities / eligible entities. | Exact key namespace and 1:n mapping rules. |
| **Unexpected missing rate** | Missing target logical entities / expected target entities. | Exclude approved intentional omissions. |
| **Unexpected extra rate** | Target entities outside eligible expected state / target in-scope entities. | Deletion/hold/tenant exceptions. |
| **Duplicate rate** | Duplicate logical keys / eligible expected keys. | Definition of duplicate and retry. |
| **Field semantic parity** | Verified required field comparisons / comparable required fields. | Transform contract and unknown/unscannable. |
| **Critical classification mismatch** | Count of unapproved sensitive label downgrades. | Hard blockers even when rare. |
| **Purpose-field contract violation** | Messages/target schemas containing prohibited fields. | Control scope and inspection coverage. |
| **Tenant isolation violation** | Verified wrong-tenant records/access attempts. | Observed vs potential exposure. |
| **Delete propagation completeness** | Tombstones applied at target / required tombstones through W. | Records may hold legal holds/backup states. |
| **Resurrection count** | Previously deleted entities active after stale replay. | Hard stop if confirmed under policy. |
| **Retention conformance** | Targets with accurate current schedule/hold / inspected targets. | Evaluation method and authority. |
| **Copy inventory coverage** | Known required copy destinations / independently discovered destinations. | Unknown vendor/backup locations. |
| **Repair verification rate** | Independently verified fixes / fixes due for review. | Never infer success from UPDATE count alone. |
| **Cutover blockers** | Count of unresolved hard security/privacy/integrity failures. | Severity, owner, and next action. |

### Never mix metric semantics

**100% extraction coverage** does not prove **100% semantic parity**, **zero mismatches** on a sample does not prove every record is right, and **100% matched source IDs** does not guarantee **non-eligible records are absent from target**. Reconcile along both **positive expectations** and **negative exclusions**.

### Synthetic example

~~~text
source_eligible_logical_entities = 10000
source_intentionally_excluded = 2000
target_matched_expected = 9950
target_missing_expected = 50
target_extra_unapproved = 8
target_duplicate_logical_keys = 3

identity_match_rate = 9950 / 10000 = 99.5%
missing_rate = 50 / 10000 = 0.5%
cutover_decision = BLOCKED
reason = 8 unexpected target records include deleted identities
~~~

This is a **synthetic example**. A "99.5%" figure may look healthy for progress while still blocked due to **deleted data resurrection, wrong-tenant mapping, or active secret exposure**. Never use overall percentages to waive hard conditions.

## 26. YAML: reconciliation contract for data-protection migration

The template below describes **expected state and safety gates**. It is **illustrative policy-as-data**, not a configuration file already wired to PostgreSQL, SaaS, CDC, IAM, KMS, or Spring Boot. Taking effect requires implementing and testing adapters/PEPs.

~~~yaml
contract_ref: customer_migration_reconciliation_demo
contract_version: 6
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
topic: Record reconciliation
owners:
  business_data_owner_ref: customer_data_owner
  platform_owner_ref: migration_platform_owner
  security_owner_ref: data_security_owner
  privacy_owner_ref: data_protection_governance
  lifecycle_owner_ref: data_retention_owner
scope:
  source_system_ref: verified_customer_source
  target_system_ref: approved_customer_target
  tenant_scope_ref: approved_migration_tenant_cohort
  environment: controlled_production
  logical_entity: customer
  eligibility_ref: current_migration_eligibility_rule_v6
  purpose_ref: approved_customer_service_continuity
  exclude_unapproved_tenants: true
  reject_unknown_source_identity: true
identity:
  source_key_components:
    - verified_source_system
    - verified_tenant_ref
    - immutable_customer_ref
  target_key_ref: versioned_source_to_target_mapping
  ambiguous_fuzzy_matches: require_independent_review
  prohibit_cross_tenant_merge: true
  require_identity_map_uniqueness: true
consistency:
  source_snapshot_ref: approved_repeatable_snapshot
  source_schema_version: customer_schema_v4
  target_schema_version: customer_schema_v6
  require_cdc_commit_sequence: true
  capture_delete_and_tombstone_events: true
  target_watermark_must_cover_all_required_partitions: true
  do_not_compare_inconsistent_windows: true
  reject_out_of_order_stale_updates: true
  validate_current_deletion_authority_at_apply_time: true
transformation:
  field_contract_ref: customer_target_minimized_projection_v3
  required_semantic_fields:
    - tenant_ref
    - customer_ref
    - approved_contact_route
    - service_status
  expected_omissions:
    - raw_date_of_birth
    - unused_legacy_profile_notes
  prohibit_unexpected_new_fields: true
  no_source_full_entity_logging: true
  compare_tokenized_values_in_restricted_boundary: true
  normalization_contract_ref: typed_normalization_v3
classification:
  taxonomy_ref: approved_sensitivity_taxonomy_v6
  prohibit_unreviewed_restricted_downgrade: true
  require_field_category_propagation: true
  review_derived_ai_and_search_outputs: true
  unknown_content_state: BLOCK_OR_REVIEW
permissions:
  require_tenant_object_field_authorization: true
  deny_unapproved_recipients_and_public_links: true
  test_current_effective_roles_and_egress: true
  restrict_migration_workload_identity: true
lifecycle:
  retention_policy_ref: current_retention_schedule
  deletion_authority_ref: current_subject_and_record_deletion_ledger
  hold_authority_ref: scoped_authorized_hold_registry
  never_resurrect_from_stale_snapshot_or_backup: true
  distinguish_access_restriction_from_physical_erasure: true
  reconcile_copy_targets:
    - primary_target
    - replica
    - cache
    - search_index
    - cdc_queue
    - temporary_stage
    - logs_and_ci_artifacts
    - backup
    - approved_vendor_processor
reconciliation:
  unit_of_count: logical_entity_in_verified_tenant
  metric_definition_version: 6
  compare:
    - inventory_and_extraction_coverage
    - identity_and_cardinality
    - source_to_target_field_semantics
    - data_category_and_sensitivity_label
    - purpose_and_recipient_controls
    - retention_hold_and_deletion
    - downstream_copy_lifecycle
  expected_exclusions_are_not_missing_records: true
  support_states:
    - MATCHED_EXPECTED
    - MISSING_TARGET
    - UNEXPECTED_TARGET
    - DUPLICATE_TARGET
    - AMBIGUOUS_MATCH
    - CONTENT_MISMATCH
    - POLICY_MISMATCH
    - RETENTION_MISMATCH
    - DELETE_NOT_PROPAGATED
    - RESURRECTED
    - CDC_PENDING
    - EXPECTED_EXCLUSION
    - UNSUPPORTED
    - UNKNOWN
cutover:
  all_high_impact_tenant_and_deletion_gates_must_pass: true
  do_not_allow_unknown_sensitive_data_egress: true
  require_security_privacy_platform_data_owner_signoff: true
  require_rerun_at_agreed_final_watermark: true
  support_isolated_rollback_and_restore_guard: true
remediation:
  require_named_owner_and_due_date: true
  forbid_repairs_using_stale_deleted_snapshots: true
  independent_revalidation_after_fix: true
  preserve_immutable_versions_and_safe_evidence: true
privacy:
  general_ledger_excludes_raw_pii_and_secrets: true
  use_protected_comparison_service_for_sensitive_fields: true
  protect_pseudonymous_mapping_ids: true
  restrict_case_evidence_by_purpose_and_ttl: true
  audit_access_to_reconciliation_evidence: true
  enforce_small_cohort_dashboard_suppression: true
change_triggers:
  - new_field_or_nested_document_format
  - policy_or_classification_mapping_change
  - new_tenant_or_storage_region
  - vendor_or_subprocessor_change
  - cdc_schema_or_connector_change
  - deletion_hold_or_consent_version_change
  - restored_backup_or_replayed_queue
  - failed_cutover_or_independent_reconciliation
~~~

### Policy state DECLARED differs from ENFORCED

If YAML declares **prohibit_cross_tenant_merge=true** while migration SQL joins only on customer_id, the control is not enforced. Each gate needs an **implementation ref, tests, evidence, and current health**. If the target vendor lacks per-object deletion support, do not report **all copies verified deleted**; design an exception/retention route per authority and disclose limitations.

## 27. JSON: migration run manifest and finding

### Manifest carrying policy, identity, and watermark

~~~json
{
  "schema": "RecordReconciliationRun:v4",
  "run_ref": "recon-run-demo-2026w48",
  "source_ref": "customer-source-demo",
  "target_ref": "customer-target-demo",
  "logical_entity": "CUSTOMER",
  "tenant_scope_ref": "approved-tenant-cohort-demo",
  "source_snapshot_ref": "snapshot-demo-v4",
  "target_snapshot_ref": "target-snapshot-demo-v5",
  "source_schema_version": "v4",
  "target_schema_version": "v6",
  "contract_ref": "customer_migration_reconciliation_demo",
  "contract_version": 6,
  "classification_policy_version": "v6",
  "purpose_field_policy_version": "v3",
  "retention_policy_version": "v4",
  "source_cdc_watermark": "source-seq-demo-1800",
  "target_applied_watermark": "source-seq-demo-1800",
  "watermark_state": "ALIGNED_FOR_APPROVED_SCOPE",
  "sampling_method": "FULL_IDENTITY_AND_RISK_STRATIFIED_CONTENT",
  "expected_eligible_entities": 10000,
  "matched_expected_entities": 9950,
  "missing_expected_entities": 50,
  "unexpected_target_entities": 8,
  "duplicate_target_keys": 3,
  "critical_tenant_mismatches": 0,
  "confirmed_resurrected_records": 8,
  "unknown_copy_targets": 2,
  "cutover_state": "BLOCKED",
  "metric_definition_version": 6,
  "source_data_content_included": false,
  "owner_ref": "migration-data-owner",
  "evidence_refs": ["protected-snapshot-demo", "protected-diff-demo"],
  "limitations": [
    "two_vendor_backup_destinations_pending_confirmation",
    "content_fields_evaluated_on_risk_stratified_sample"
  ]
}
~~~

This is **synthetic data**, not live system state. With 8 resurrected records, cutover is blocked despite high identity matching. The field **critical_tenant_mismatches=0** holds only across the reconciled scope and executed methods; unknown sources/backups cannot be assumed safe from a zero.

### Safe variance finding

~~~json
{
  "schema": "RecordReconciliationFinding:v3",
  "finding_ref": "recon-finding-demo-008",
  "run_ref": "recon-run-demo-2026w48",
  "source_record_ref": "opaque-source-customer-demo-008",
  "target_record_ref": "opaque-target-customer-demo-008",
  "tenant_scope_ref": "tenant-demo-A",
  "finding_type": "RESURRECTED",
  "observed_target_state": "ACTIVE",
  "expected_lifecycle_state": "DELETED_OR_RESTRICTED",
  "source_commit_version": 14,
  "deletion_authority_version": 15,
  "classification_ref": "Confidential",
  "severity": "HIGH",
  "security_impact_state": "POTENTIAL_UNAUTHORIZED_RETENTION",
  "business_impact_state": "NOT_YET_ASSESSED",
  "copy_disposition_state": "PARTIAL",
  "evidence_ref": "protected-deletion-comparison-demo-008",
  "safe_diff_category": "LIFECYCLE_VERSION_CONFLICT",
  "raw_customer_value_included": false,
  "root_cause_ref": "stale-backfill-after-tombstone",
  "repair_owner_ref": "migration-platform-owner",
  "repair_state": "CONTAINMENT_PENDING",
  "recheck_required": true
}
~~~

### Closeout and evidence semantics

A finding may fix the primary target while still needing checks across **replicas/caches/search/backups/vendors**. Outcomes should distinguish **OBSERVED_ACTIVE, OBSERVED_DELETED, ACCESS_BLOCKED, DELETE_REQUEST_ACCEPTED, BACKUP_EXPIRY_PENDING, EXTERNAL_COPY_UNKNOWN, VALID_HOLD_DEFERRED**. A **RESTORED_TESTED_SAFE** result does not mean physical erasure across every environment.

### JSON does not prove truth by itself

Client-submitted REFs must be validated against the **trusted system inventory/tenant authority**. Never use a client-declared deletion_authority_version to delete or resurrect a record. Evidence refs must resolve to **protected audits/receipts**, never arbitrary strings typed by an operator.

## 28. PostgreSQL: safe reconciliation data model

The SQL example below uses **PostgreSQL** and stores **safe metadata only**, zero real PII/secrets. The tables model **runs, source->target identity maps, expected-state snapshots, observed target states, lifecycle authority, findings, and copy destinations**. This is not a standalone production migration: you still need population extraction/normalization adapters, database permissions, immutable audits, retention, partitioning, indexing, and validation implemented.

~~~sql
CREATE SCHEMA IF NOT EXISTS migration_recon;

CREATE TABLE migration_recon.runs (
    run_ref VARCHAR(140) PRIMARY KEY,
    source_system_ref VARCHAR(120) NOT NULL,
    target_system_ref VARCHAR(120) NOT NULL,
    logical_entity_ref VARCHAR(80) NOT NULL,
    tenant_cohort_ref VARCHAR(120) NOT NULL,
    source_snapshot_ref VARCHAR(160) NOT NULL,
    target_snapshot_ref VARCHAR(160) NOT NULL,
    contract_version INTEGER NOT NULL,
    classification_policy_version VARCHAR(80) NOT NULL,
    retention_policy_version VARCHAR(80) NOT NULL,
    source_watermark_ref VARCHAR(160) NOT NULL,
    target_applied_watermark_ref VARCHAR(160) NOT NULL,
    comparison_status VARCHAR(40) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (comparison_status IN (
      'PLANNED', 'EXTRACTING', 'WAITING_FOR_CDC',
      'READY', 'VALIDATING', 'REVIEW_REQUIRED',
      'VALIDATED', 'CUTOVER_BLOCKED', 'CLOSED'
    ))
);

CREATE TABLE migration_recon.identity_map (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120) NOT NULL,
    source_system_ref VARCHAR(120) NOT NULL,
    source_record_ref VARCHAR(160) NOT NULL,
    target_record_ref VARCHAR(160) NOT NULL,
    mapping_rule_version VARCHAR(80) NOT NULL,
    mapping_state VARCHAR(40) NOT NULL,
    mapping_evidence_ref VARCHAR(160),
    PRIMARY KEY (
      run_ref, verified_tenant_ref,
      source_system_ref, source_record_ref
    ),
    CHECK (mapping_state IN (
      'CONFIRMED', 'AMBIGUOUS', 'REJECTED', 'REVIEW_PENDING'
    ))
);

-- Add a uniqueness invariant for 1:1 migrations only.
-- A genuine n:1 merge requires separate approved lineage semantics.
CREATE UNIQUE INDEX identity_map_one_to_one_target
  ON migration_recon.identity_map(
    run_ref, verified_tenant_ref, target_record_ref
  )
  WHERE mapping_state = 'CONFIRMED';

CREATE TABLE migration_recon.expected_entities (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120) NOT NULL,
    source_record_ref VARCHAR(160) NOT NULL,
    expected_target_record_ref VARCHAR(160),
    expected_state VARCHAR(40) NOT NULL,
    expected_tier VARCHAR(40),
    expected_purpose_ref VARCHAR(120),
    expected_retention_rule_ref VARCHAR(120),
    expected_deletion_version BIGINT,
    expected_transform_fingerprint VARCHAR(160),
    evidence_ref VARCHAR(160),
    PRIMARY KEY (run_ref, verified_tenant_ref, source_record_ref),
    CHECK (expected_state IN (
      'ACTIVE_ELIGIBLE', 'INTENTIONAL_EXCLUSION',
      'DELETED', 'HELD_RESTRICTED',
      'AMBIGUOUS', 'UNKNOWN'
    ))
);

CREATE TABLE migration_recon.observed_targets (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120) NOT NULL,
    target_record_ref VARCHAR(160) NOT NULL,
    observed_state VARCHAR(40) NOT NULL,
    observed_tier VARCHAR(40),
    observed_purpose_ref VARCHAR(120),
    observed_retention_rule_ref VARCHAR(120),
    applied_source_version BIGINT,
    observed_transform_fingerprint VARCHAR(160),
    evidence_ref VARCHAR(160),
    PRIMARY KEY (run_ref, verified_tenant_ref, target_record_ref),
    CHECK (observed_state IN (
      'ACTIVE', 'ACCESS_RESTRICTED', 'DELETED',
      'QUARANTINED', 'UNKNOWN'
    ))
);

CREATE TABLE migration_recon.deletion_authority (
    verified_tenant_ref VARCHAR(120) NOT NULL,
    source_record_ref VARCHAR(160) NOT NULL,
    deletion_version BIGINT NOT NULL,
    effective_decision VARCHAR(40) NOT NULL,
    legal_hold_ref VARCHAR(160),
    authority_evidence_ref VARCHAR(160) NOT NULL,
    PRIMARY KEY (verified_tenant_ref, source_record_ref),
    CHECK (effective_decision IN (
      'ACTIVE_ELIGIBLE', 'DELETE_REQUIRED',
      'RESTRICTED_HOLD', 'REVIEW_REQUIRED'
    ))
);

CREATE TABLE migration_recon.findings (
    finding_ref VARCHAR(160) PRIMARY KEY,
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120),
    source_record_ref VARCHAR(160),
    target_record_ref VARCHAR(160),
    finding_type VARCHAR(60) NOT NULL,
    severity VARCHAR(40) NOT NULL,
    finding_state VARCHAR(40) NOT NULL,
    evidence_ref VARCHAR(160),
    root_cause_ref VARCHAR(160),
    remediation_owner_ref VARCHAR(120) NOT NULL,
    review_due_at TIMESTAMPTZ,
    CHECK (finding_state IN (
      'OPEN', 'CONTAINED', 'REPAIRING',
      'PENDING_REVALIDATION', 'VERIFIED_CLOSED',
      'UNKNOWN'
    ))
);

CREATE TABLE migration_recon.copy_dispositions (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    copy_target_ref VARCHAR(160) NOT NULL,
    target_kind VARCHAR(60) NOT NULL,
    ownership_ref VARCHAR(120) NOT NULL,
    disposition VARCHAR(60) NOT NULL,
    evidence_method VARCHAR(40) NOT NULL,
    retention_schedule_ref VARCHAR(160),
    review_due_at TIMESTAMPTZ,
    PRIMARY KEY (run_ref, copy_target_ref),
    CHECK (evidence_method IN (
      'OBSERVED', 'TESTED', 'DECLARED', 'PARTIAL', 'UNKNOWN'
    ))
);
~~~

### Schema suits 1:1 only when enforcing unique target keys

**identity_map_one_to_one_target** must not be applied mechanically to **n:1 contact merges**. For approved n:1 merges, capture **mapping groups/merge evidence, group cardinality, and source lineage**, while resolving **consent/retention/tenant conflicts**. Do not drop indexes just to let arbitrary mappings slide through; fit the schema to each transformation class.

### SQL constraints alone cannot prove logic

**expected_entities** is populated by an expected-state builder authorized to combine snapshots + current lifecycle policies; if that builder is buggy, queries can "pass" across two equally flawed tables. **Observed target state** must originate from trusted extractors/PEP evidence, never client assertions. RLS/source identity, update ordering, row hash semantics, retention/holds, and source-of-truth validation live outside table DDL.

### Never omit unknowns

If a target record lacks an identity map, record **UNEXPECTED_TARGET/UNKNOWN_IDENTITY** rather than letting an inner join silently drop it. If an expected record lacks an approved mapping, mark it **AMBIGUOUS/UNMAPPED**, never counting it MATCHED.

## 29. PostgreSQL: counting expected population, missing/extra, and duplicates

### 29.1. Expected/observed counts per tenant and state

~~~sql
SELECT
    e.run_ref, e.verified_tenant_ref,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'ACTIVE_ELIGIBLE'
    ) AS expected_active,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'INTENTIONAL_EXCLUSION'
    ) AS intentionally_excluded,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'DELETED'
    ) AS expected_deleted,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'UNKNOWN'
    ) AS unknown_eligibility
FROM migration_recon.expected_entities AS e
WHERE e.run_ref = :approved_run_ref
GROUP BY e.run_ref, e.verified_tenant_ref
ORDER BY e.verified_tenant_ref;
~~~

A separate target count query:

~~~sql
SELECT
    o.run_ref, o.verified_tenant_ref,
    COUNT(*) FILTER (
      WHERE o.observed_state = 'ACTIVE'
    ) AS active_target,
    COUNT(*) FILTER (
      WHERE o.observed_state = 'ACCESS_RESTRICTED'
    ) AS restricted_target,
    COUNT(*) FILTER (
      WHERE o.observed_state = 'UNKNOWN'
    ) AS unknown_target
FROM migration_recon.observed_targets AS o
WHERE o.run_ref = :approved_run_ref
GROUP BY o.run_ref, o.verified_tenant_ref
ORDER BY o.verified_tenant_ref;
~~~

**Two equal counts of 1,000 do not prove 1,000 identical entities.** Follow counts with key-level matching/field/lifecycle/permission checks. For target records partitioned by tenant, check **tenant namespace from verified source**, never trusting a tenant_ref submitted in a client payload.

### 29.2. Finding duplicate keys in raw staging (illustrative)

If an extractor job deduplicates before writing the expected table's PRIMARY KEY, duplicates may be masked. Inspect duplicates at the **source feed/raw safe key staging** layer (hypothetical sample table name):

~~~sql
SELECT
    verified_tenant_ref,
    source_system_ref,
    source_record_ref,
    COUNT(*) AS duplicate_feed_rows
FROM migration_recon.raw_feed_key_events
WHERE run_ref = :approved_run_ref
GROUP BY verified_tenant_ref, source_system_ref, source_record_ref
HAVING COUNT(*) > 1;
~~~

**raw_feed_key_events** is an **illustrative supplementary table not created in the Section 28 schema**. Production needs a separate safe ingest ledger distinguishing **legitimate CDC updates/retries** from duplicate logical entities. One ID appearing 10 times across 10 versions is not 10 duplicate customers.

### 29.3. Checking colliding target ID mappings across sources under a 1:1 contract

~~~sql
SELECT
    run_ref,
    verified_tenant_ref,
    target_record_ref,
    COUNT(*) AS linked_source_keys
FROM migration_recon.identity_map
WHERE run_ref = :approved_run_ref
  AND mapping_state = 'CONFIRMED'
GROUP BY run_ref, verified_tenant_ref, target_record_ref
HAVING COUNT(*) > 1;
~~~

When the 1:1 unique index from Section 28 is enforced, this query returns no duplicates because the DB rejects invalid inserts; that is a **preventive constraint**, not proof that zero unmatched source events occurred. Route every rejection into a safe DLQ/findings ledger; **never count rejections as matched**.

### 29.4. Unmapped expected eligible records

~~~sql
SELECT
    e.verified_tenant_ref,
    e.source_record_ref,
    e.expected_state
FROM migration_recon.expected_entities AS e
LEFT JOIN migration_recon.identity_map AS m
  ON m.run_ref = e.run_ref
 AND m.verified_tenant_ref = e.verified_tenant_ref
 AND m.source_record_ref = e.source_record_ref
 AND m.mapping_state = 'CONFIRMED'
WHERE e.run_ref = :approved_run_ref
  AND e.expected_state = 'ACTIVE_ELIGIBLE'
  AND m.source_record_ref IS NULL;
~~~

This could indicate a **missing mapping**, not necessarily missing target data. Avoid auto-repairing by inserting a new target record if an unlinked target instance already exists, which would introduce a duplicate. Triage matching before inserting.

## 30. SQL: FULL OUTER JOIN reconciling keys and active states

Across **expected_entities** verified by the builder and **observed_targets** extracted at the right snapshot, a full outer join locates **missing, extra, and state mismatches**. Specify **tenant + target ID** in join conditions; never join on customer ID alone.

~~~sql
WITH expected AS (
    SELECT
        e.run_ref,
        e.verified_tenant_ref,
        e.source_record_ref,
        e.expected_target_record_ref AS target_record_ref,
        e.expected_state,
        e.expected_tier
    FROM migration_recon.expected_entities AS e
    WHERE e.run_ref = :approved_run_ref
      AND e.expected_target_record_ref IS NOT NULL
),
observed AS (
    SELECT
        o.run_ref,
        o.verified_tenant_ref,
        o.target_record_ref,
        o.observed_state,
        o.observed_tier
    FROM migration_recon.observed_targets AS o
    WHERE o.run_ref = :approved_run_ref
),
paired AS (
    SELECT
        COALESCE(e.run_ref, o.run_ref) AS run_ref,
        COALESCE(
          e.verified_tenant_ref, o.verified_tenant_ref
        ) AS tenant_ref,
        COALESCE(
          e.target_record_ref, o.target_record_ref
        ) AS target_record_ref,
        e.source_record_ref,
        e.expected_state,
        e.expected_tier,
        o.observed_state,
        o.observed_tier,
        CASE
          WHEN e.target_record_ref IS NULL
            THEN 'UNEXPECTED_TARGET'
          WHEN o.target_record_ref IS NULL
               AND e.expected_state = 'ACTIVE_ELIGIBLE'
            THEN 'MISSING_TARGET'
          WHEN e.expected_state IN (
            'DELETED', 'INTENTIONAL_EXCLUSION'
          ) AND o.observed_state = 'ACTIVE'
            THEN 'RESURRECTED_OR_EXCLUDED_STILL_ACTIVE'
          WHEN e.expected_state = 'ACTIVE_ELIGIBLE'
               AND o.observed_state <> 'ACTIVE'
            THEN 'STATE_MISMATCH'
          WHEN e.expected_state = 'ACTIVE_ELIGIBLE'
               AND (
                   e.expected_tier IS DISTINCT FROM o.observed_tier
               )
            THEN 'CLASSIFICATION_MISMATCH'
          WHEN e.expected_state = 'ACTIVE_ELIGIBLE'
               AND o.observed_state = 'ACTIVE'
            THEN 'MATCHED_EXPECTED_AT_THIS_LAYER'
          ELSE 'REVIEW_EXPECTED_LIFECYCLE'
        END AS comparison_result
    FROM expected AS e
    FULL OUTER JOIN observed AS o
      ON o.run_ref = e.run_ref
     AND o.verified_tenant_ref = e.verified_tenant_ref
     AND o.target_record_ref = e.target_record_ref
)
SELECT *
FROM paired
ORDER BY tenant_ref, target_record_ref;
~~~

### What the query does not catch on its own

- **Unmapped expected rows:** null `expected_target_record_ref` rows were excluded from the CTE; use the unmapped query in Section 29.
- **Wrong-tenant source->target identity:** a target row could hold tenant B's payload while labeled tenant A in metadata; verify trusted identity lineage and run source/target authorization tests.
- **Semantic corruption:** matching tiers do not ensure accurate content; compare typed expected transforms.
- **Purpose/retention/deletion:** requires separate queries against the authoritative ledger.
- **Copies/backups:** primary observed_targets does not cover derived artifacts.

**FULL OUTER JOIN is not an audit certificate.** If snapshot/identity-map inputs are wrong or source extraction missed shards, the query can report MATCHED over the wrong set. Record coverage before allowing conclusions.

### Non-nil findings require an owner

Do not filter **REVIEW_EXPECTED_LIFECYCLE** off dashboards; it demands explicit resolution for **held restricted, deleted yet intentionally absent, quarantined, and unsupported** items. A source-only deleted record may be an **expected absence** rather than missing, backed by evidence.

## 31. SQL: anti-resurrection, version comparisons, and policy fields

### 31.1. Records required deleted yet still ACTIVE

~~~sql
SELECT
    e.run_ref,
    e.verified_tenant_ref,
    e.source_record_ref,
    e.expected_target_record_ref,
    d.deletion_version,
    d.effective_decision,
    o.applied_source_version,
    o.observed_state
FROM migration_recon.expected_entities AS e
JOIN migration_recon.deletion_authority AS d
  ON d.verified_tenant_ref = e.verified_tenant_ref
 AND d.source_record_ref = e.source_record_ref
JOIN migration_recon.observed_targets AS o
  ON o.run_ref = e.run_ref
 AND o.verified_tenant_ref = e.verified_tenant_ref
 AND o.target_record_ref = e.expected_target_record_ref
WHERE e.run_ref = :approved_run_ref
  AND d.effective_decision = 'DELETE_REQUIRED'
  AND o.observed_state = 'ACTIVE';
~~~

The result is a **policy lifecycle mismatch**, regardless of whether applied_source_version is higher or lower; versions help diagnose **stale replay** without overriding current deletion authority. Under **RESTRICTED_HOLD**, verify **restricted evidence storage and zero unrelated use**, rather than treating it as DELETE_REQUIRED.

### 31.2. Target version behind authoritative deletion

~~~sql
SELECT
    e.verified_tenant_ref,
    e.source_record_ref,
    d.deletion_version,
    o.applied_source_version,
    o.observed_state
FROM migration_recon.expected_entities AS e
JOIN migration_recon.deletion_authority AS d
  ON d.verified_tenant_ref = e.verified_tenant_ref
 AND d.source_record_ref = e.source_record_ref
LEFT JOIN migration_recon.observed_targets AS o
  ON o.run_ref = e.run_ref
 AND o.verified_tenant_ref = e.verified_tenant_ref
 AND o.target_record_ref = e.expected_target_record_ref
WHERE e.run_ref = :approved_run_ref
  AND d.effective_decision = 'DELETE_REQUIRED'
  AND (
      o.applied_source_version IS NULL
      OR o.applied_source_version < d.deletion_version
  );
~~~

**Version comparison is valid only when source update sequence and deletion version share the same ordering domain or have an approved mapping.** If the deletion service uses its own monotonically increasing sequence distinct from CDC LSN, comparing numbers directly is invalid; evaluate **causal relations/acknowledged tombstone ledgers** with source-specific logic.

### 31.3. Label mismatch is necessary but not sufficient

~~~sql
SELECT
    e.verified_tenant_ref,
    e.source_record_ref,
    e.expected_tier,
    o.observed_tier
FROM migration_recon.expected_entities AS e
JOIN migration_recon.observed_targets AS o
  ON o.run_ref = e.run_ref
 AND o.verified_tenant_ref = e.verified_tenant_ref
 AND o.target_record_ref = e.expected_target_record_ref
WHERE e.run_ref = :approved_run_ref
  AND e.expected_state = 'ACTIVE_ELIGIBLE'
  AND e.expected_tier IS DISTINCT FROM o.observed_tier;
~~~

Detecting **underclassification** requires a **versioned tier rank mapping**, not lexical string ordering; category labels and recipient controls must also be evaluated separately. A target labeled Confidential like source but behind a public ACL remains a **policy violation**.

### 31.4. Schema field allowlist on approved targets

~~~sql
WITH allowed(column_name) AS (
    VALUES
      ('scoped_tenant_ref'),
      ('month_bucket'),
      ('delivery_count'),
      ('failed_delivery_count'),
      ('average_delivery_latency'),
      ('region_band')
)
SELECT c.column_name AS unapproved_schema_column
FROM information_schema.columns AS c
LEFT JOIN allowed AS a
  ON a.column_name = c.column_name
WHERE c.table_schema = 'reporting'
  AND c.table_name = 'monthly_delivery_summary'
  AND a.column_name IS NULL;
~~~

This query **checks only the example schema's column names**; it does not verify business semantics, nested JSON fields, free text, view expansions, permissions, logs, or downstream recipients. System columns used for operational control may require explicit allowlisting per contract. Data minimization requires testing **actual payloads and purpose-to-field mappings**.

## 32. Java/Spring Boot: leak-free reconciliation orchestration

A reconciliation service can take a **verified run context**, read **safe comparable identity/field metadata**, emit findings, and route them to gate/repair owners. **Never** accept arbitrary source system URLs, tenant_refs, or raw SQL from clients and grant full-database query access.

### Illustrative data types

~~~java
package com.example.reconciliation;

public enum ReconciliationCategory {
    MATCHED_EXPECTED,
    MISSING_TARGET,
    UNEXPECTED_TARGET,
    DUPLICATE_TARGET,
    AMBIGUOUS_MATCH,
    CONTENT_MISMATCH,
    POLICY_MISMATCH,
    RETENTION_MISMATCH,
    DELETE_NOT_PROPAGATED,
    RESURRECTED,
    CDC_PENDING,
    EXPECTED_EXCLUSION,
    UNSUPPORTED,
    UNKNOWN
}

public record SafeComparableEntity(
    String verifiedTenantRef,
    String sourceRecordRef,
    String targetRecordRef,
    String sourceSnapshotRef,
    String targetSnapshotRef,
    String expectedState,
    String observedState,
    String expectedClassificationRef,
    String observedClassificationRef,
    String comparisonContractRef,
    String safeFieldFingerprintRef,
    String sourceCommitVersionRef,
    String targetAppliedVersionRef
) {}

public record SafeReconciliationFinding(
    String runRef,
    String verifiedTenantRef,
    String sourceRecordRef,
    String targetRecordRef,
    ReconciliationCategory category,
    String evidenceRef,
    boolean hardSecurityGateFailed
) {}
~~~

### Illustrative service

~~~java
package com.example.reconciliation;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class RecordReconciliationService {

    private final TrustedMigrationRunRegistry runs;
    private final ReconciliationSnapshotReader snapshots;
    private final CurrentDataPolicyAuthority policies;
    private final BoundedSafeComparisonEngine comparisons;
    private final ReconciliationFindingsLedger findings;
    private final MigrationCutoverGate cutoverGate;

    public RecordReconciliationService(
        TrustedMigrationRunRegistry runs,
        ReconciliationSnapshotReader snapshots,
        CurrentDataPolicyAuthority policies,
        BoundedSafeComparisonEngine comparisons,
        ReconciliationFindingsLedger findings,
        MigrationCutoverGate cutoverGate
    ) {
        this.runs = runs;
        this.snapshots = snapshots;
        this.policies = policies;
        this.comparisons = comparisons;
        this.findings = findings;
        this.cutoverGate = cutoverGate;
    }

    public void reconcile(
        TrustedMigrationOperator operator,
        String approvedRunRef
    ) {
        VerifiedMigrationRun run =
            runs.requireAuthorizedRun(operator, approvedRunRef);

        runs.requireConsistentSnapshotsAndWatermarks(run);
        policies.requireCurrentAuthoritiesAndContract(run);

        List<SafeComparableEntity> items =
            snapshots.readSafeComparableItems(run);

        for (SafeComparableEntity item : items) {
            policies.requireTenantAndIdentityScope(run, item);
            ReconciliationDecision decision =
                comparisons.compareContractAndCurrentPolicy(
                    run, item
                );

            if (!decision.matchesExpectedState()) {
                findings.upsertIdempotentSafeFinding(
                    run, item, decision
                );
            }
        }

        // Missing sources, uninspected formats and copies must be included
        // in coverage results independently of individual item comparisons.
        cutoverGate.evaluateRecordedCoverageAndAllHardGates(run);
    }
}
~~~

### Code does not yet implement a live reconciliation system

**TrustedMigrationRunRegistry, ReconciliationSnapshotReader, CurrentDataPolicyAuthority, BoundedSafeComparisonEngine, ReconciliationFindingsLedger, MigrationCutoverGate, TrustedMigrationOperator, VerifiedMigrationRun, and ReconciliationDecision** are abstractions. Production requires implementing **authenticated service identities, source/target extraction, durable watermarks, bounded paging, idempotency, protected comparisons, approvals/SoD, access policies, monitoring, failure semantics, metrics, and performance**.

### Never load all records into a List in production

The example uses `List` for readability, whereas 100 million rows require **per-partition streaming/paged scans, checkpointed progress, bounded memory, backpressure, and per-tenant quotas** while keeping full sensitive objects out of memory and debug logs. Never let generic exceptions print raw mismatch payloads upon failure.

### Full coverage cannot be inferred from read item counts

If `snapshots.readSafeComparableItems` returns only 10/20 shards, the loop still completes cleanly. The gate requires **independent expected inventory/partition counts, source and target watermarks, unsupported formats, missing data authorities, and copy coverage**. Therefore `evaluateRecordedCoverageAndAllHardGates` must never depend solely on finding counts.

## 33. Java/Spring Boot: safely applying CDC events with deletion guards

Post-migration reconciliation relies on the data plane preserving **source ordering and current lifecycle authority**. Below is an illustrative abstraction for event apply; real implementations need concrete transactions/event stores and adapters.

### CDC event metadata keeps raw values out of general logs

~~~java
package com.example.reconciliation;

public record VerifiedCdcEnvelope(
    String verifiedSourceRef,
    String verifiedTenantRef,
    String sourceRecordRef,
    String sourceCommitOrderRef,
    String sourceSchemaVersion,
    String eventType,
    String protectedPayloadRef,
    String sourceEventRef,
    String targetContractVersion
) {}
~~~

### Apply gate

~~~java
package com.example.reconciliation;

import org.springframework.stereotype.Service;

@Service
public class SafeMigrationCdcApplyService {

    private final VerifiedCdcSourceRegistry sources;
    private final CurrentDeletionAndHoldAuthority lifecycle;
    private final SourceOrderedApplyLedger applied;
    private final PurposeBoundFieldProjector projector;
    private final RestrictedTargetWriter target;
    private final SafeMigrationAuditWriter audit;

    public SafeMigrationCdcApplyService(
        VerifiedCdcSourceRegistry sources,
        CurrentDeletionAndHoldAuthority lifecycle,
        SourceOrderedApplyLedger applied,
        PurposeBoundFieldProjector projector,
        RestrictedTargetWriter target,
        SafeMigrationAuditWriter audit
    ) {
        this.sources = sources;
        this.lifecycle = lifecycle;
        this.applied = applied;
        this.projector = projector;
        this.target = target;
        this.audit = audit;
    }

    public void apply(TrustedConnectorContext context,
                      VerifiedCdcEnvelope envelope) {
        VerifiedCdcSource source =
            sources.requireAuthenticatedSource(context, envelope);

        VerifiedApplyContext scope =
            lifecycle.requireCurrentAuthorizedState(
                source, envelope.verifiedTenantRef(),
                envelope.sourceRecordRef()
            );

        // Source-specific causal ordering, not raw string comparison.
        VersionClaim claim = applied.requireNextOrIdempotentClaim(
            source, envelope.sourceEventRef(),
            envelope.sourceCommitOrderRef(), scope
        );

        if (claim.isAlreadyApplied()) {
            audit.recordSafeIdempotentReplay(scope, claim);
            return;
        }

        if (scope.requiresDeletionOrRestriction()) {
            target.enforceCurrentLifecycleDisposition(scope, claim);
        } else {
            ProtectedMinimizedPayload payload =
                projector.projectApprovedFields(source, envelope, scope);
            target.upsertAuthorizedVersionedPayload(
                scope, claim, payload
            );
        }

        applied.markAppliedWithTransactionalOrOutboxEvidence(claim);
        audit.recordSafeApplicationOutcome(scope, claim);
    }
}
~~~

### Critical limitations

In real deployments, **lifecycle.authority and applied ledger** may live outside target's database transaction. End-to-end atomicity cannot be promised by method names alone; design **transactional outbox, idempotent consumers, replay-safe tombstone precedence, monotonic authority versions, quarantine on unknown, crash recovery, and compare-after-apply**. If a source DELETE or policy restriction arrives after payload delivery to a recipient, perform **copy lifecycle/incident handling**, not only updating the primary target.

### Never treat eventType alone as deletion authority

A DELETE event from an unauthenticated client is insufficient. Connectors must verify **signed/authenticated source identity, tenant record mapping, delete/hold authority, and event ordering**. Never delete another tenant's record just because a payload contains a colliding target key. Whenever unverifiable, route to **REVIEW_REQUIRED/QUARANTINED** and log safe metadata.

## 34. Reconciliation dashboard, operations, and runbook

Dashboards must answer **which records are verified, in what scope, at which watermark, what risks remain, and who owns them**. Never use a single global green traffic light.

### Audience-specific views

| Viewer | What they need to see | What to avoid displaying |
| --- | --- | --- |
| **Migration lead/SRE** | Throughput, shards, offsets, retries, DLQs, lag, cutover blockers. | Raw PII, secrets, full customer bodies. |
| **Data owner** | Eligible/missing/extra identities, semantic field issues, impacted business flows. | Out-of-scope tenants. |
| **Security/privacy** | Wrong tenants, Restricted underclassification, unauthorized sharing, deletion resurrections. | Broad unrestricted sample exports. |
| **Lifecycle owner** | Expired/held/deleted targets, copy disposition, and restore guards. | Unnecessary content details. |
| **Audit/risk** | Contract versions, evidence, sign-offs, open limitations. | Direct unauthorized mutations of data/PEP. |
| **Executive decision maker** | Cutover readiness, major gaps, residual risk/owner. | Individual-level customer listings. |

### Dashboard contents

1. **Run header:** run_ref, source/target snapshots, entity/tenant scope, contract/policy versions.
2. **Completeness:** expected vs extracted records, inspected partitions, unsupported assets, per-shard CDC watermarks.
3. **Identity:** matched logical entities, missing/unexpected/duplicate/ambiguous mappings.
4. **Semantics:** fields compared, expected transforms, content mismatches, schema drift.
5. **Security:** classification errors, tenant ACL tests, purpose-field violations, sensitive unknowns.
6. **Lifecycle:** deletion/hold/retention mismatches, resurrected records, pending copies/backup states.
7. **Operational:** lag, DLQ failures, replayed events, repair backlog, verification SLAs.
8. **Decision:** hard blockers, tolerated discrepancies with authority, next owners/actions, cutover gate.

### Runbook when discrepancies appear

~~~text
RECONCILIATION_ALERT
 -> Verify metric definition, expected population and source watermarks
 -> Recheck source/target snapshot and tenant namespace
 -> Identify intended transform vs unexpected mismatch
 -> Assess sensitivity, purpose, deletion/hold and recipient impact
 -> Contain high-risk target access or pause cutover if needed
 -> Assign owner and versioned repair with current authority
 -> Repair using minimal scoped data; record safe evidence
 -> Independent re-reconcile, including downstream copies/PEP
 -> Decide cutover or keep blocked with known gaps
~~~

### When to escalate into an incident

If you observe **unauthorized cross-tenant reads, public access to Restricted files, active secrets in logs, resurrected deletions accessible to recipients, or unapproved vendor transfers**, trigger incident/security/privacy review per procedure. Mismatches are signals; **actual exposure** requires access/delivery/copy evidence. Never turn every row-count variance into a confirmed breach—nor dismiss one severe mismatched record simply because the overall rate is small.

## 35. Testing strategy: from unit transforms to system cutover

| Layer | Goal | Examples |
| --- | --- | --- |
| **Unit** | Normalization, eligibility, field mapping, tier ordering. | Unicode, NULLs, decimals, field drops. |
| **Property/invariant** | Unique tenant mapping; stale events never overwrite. | Generated keys/sequence races. |
| **Integration** | Source extractor->target writer, CDC, transactions/retries. | Duplicate events, crashes, DLQs. |
| **Policy/authorization** | Tenant/record/field/purpose/recipient enforcement. | Tenant A actor denied tenant B. |
| **Lifecycle** | Tombstones, retention, holds, copy expiry/restore. | Delete before delayed backfill. |
| **Security/negative** | No sensitive logs/unapproved egress/side effects. | Malicious payloads, unknown fields, public ACLs. |
| **Performance/resilience** | Backpressure, pagination, rate limits, large partitions. | 100M-row synthetic scale benchmark. |
| **Rehearsal** | Staged cutover/rollback with evidence and signoffs. | Shadow reads and rollback restores. |
| **Independent audit** | Verify comparator coverage and completeness. | Missing shard/collector outage simulations. |

### Synthetic vs production evidence

Most transform/matching/replay tests can use **synthetic data**. Production reconciliation requires accessing protected source/target within approved scope to prove reality; emit only **safe metrics/fingerprints/evidence refs**, avoiding creating a third PII dump. For high-impact data, use a **restricted comparator service** with authorized human escalation.

### No single test covers everything

A FULL OUTER JOIN query does not verify authorization; an E2E happy path does not prove hard-failure handling; tombstone tests do not prove vendor backup erasure. Build a **risk-based test coverage matrix** and report **NOT_TESTED/UNSUPPORTED** wherever execution is infeasible.

## 36. Record reconciliation test matrix

Every test must specify **source/target snapshots, policy versions, expected state, known coverage, repair owner, and protected evidence**. Never use live production credentials, real customer data, or external PII transfers to build fixtures. When testing DENY, verify **absence of unauthorized data reads/exports/queues/side effects**, not merely an HTTP error.

| Group | Scenario | Expected result |
| --- | --- | --- |
| **Legitimately empty source** | Tenant closed; zero eligible records. | NOT_APPLICABLE/zero expected with verified inventory, not NO_DATA. |
| **Empty source due failure** | Extractor cannot connect; reads 0 rows. | COVERAGE_GAP, never 100% parity. |
| **Equal counts, wrong IDs** | Source and target have 1,000 rows, yet 20 target keys differ. | Key-level mismatch; cutover fails. |
| **Missing target** | Eligible source key absent at target post-aligned W. | MISSING_TARGET with owner/repair. |
| **Extra target** | Target holds a record outside eligible manifest. | UNEXPECTED_TARGET; lifecycle/tenant review. |
| **Expected omission** | DOB deliberately dropped per approved contract. | EXPECTED_EXCLUSION; no false missing-field alarm. |
| **Unapproved DOB** | Target analytics holds DOB column. | Minimization violation; cannot PASS. |
| **1:n split** | Ticket produces ticket/note/attachment child objects. | Accurate expected cardinality and parent links. |
| **n:1 approved merge** | Two same-tenant approved duplicate contacts merge. | Versioned lineage; consent/retention stay accurate. |
| **n:1 cross-tenant** | Same name/ID across A/B proposed for merge. | Reject; zero cross-tenant identity linkage. |
| **Duplicate CDC delivery** | Same event redelivered after timeout. | Idempotent apply; no duplicate entities or egress. |
| **Duplicate key feed** | Two distinct source entities map to same target UUID. | Mapping uniqueness/ambiguity flagged. |
| **Reused email** | Two distinct people share or reuse an email over time. | Never auto-merge solely on email. |
| **High-confidence fuzzy** | Similar name/DOB without stable identity. | Human review; no broad auto-merge. |
| **Missing identity map** | Source record lacks an approved target ID. | UNMAPPED/AMBIGUOUS; not silently counted matched. |
| **Overlapping object IDs** | Tenant A and B both use customer_id=42. | Composite namespace blocks cross-tenant join. |
| **Wrong target tenant metadata** | Target row sits in tenant A while content came from tenant B. | Independent lineage and authorization tests flag breach. |
| **Source snapshot changes** | Source mutates during long extraction. | Consistent snapshot/CDC boundary; no raw parity errors. |
| **CDC lag** | Target at W=100 while source at W=120. | CDC_PENDING; no premature permanent missing status. |
| **CDC shard gap** | One partition disconnected. | WATERMARK_GAP; block cutover. |
| **Out-of-order UPDATE** | Version 12 arrives after version 15. | Stale event cannot overwrite current state. |
| **DELETE then stale INSERT** | Tombstone v11 followed by snapshot v10. | Zero resurrection; negative query passes. |
| **Delete lost in CDC** | Source delete missed by CDC. | Independent lifecycle ledger flags active target. |
| **Hold before deletion** | Valid hold on restricted evidence subset. | Controlled preservation and limited purpose. |
| **Hold released** | Hold ends and retention expired. | Recomputed deletion/cleanup state. |
| **Different version domains** | CDC LSN compared directly against deletion ledger ordinal. | Block invalid numeric comparison; require mapping/review. |
| **Restore old backup** | Snapshot holds deleted customer or old public ACL. | Apply current deletion/authorization before serving. |
| **NULL vs blank** | Source NULL vs target empty string. | Contract-defined match/mismatch. |
| **Decimal precision** | Source 100.01 vs target float 100.009999. | Typed decimal consistency; no silent rounding. |
| **Timezone DST** | Local timestamps cross DST transitions. | Accurate UTC/offset semantics and event order. |
| **Leading zero IDs** | Account ref 00123 converted to 123. | Preserve identity/meaningful string digits. |
| **Unicode equivalence** | Composed/decomposed names and mixed scripts. | Normalize approved semantics only; preserve accuracy. |
| **JSON key ordering** | Identical object keys in different order. | Canonical comparison; no false mismatch. |
| **JSON new nested field** | Source adds unapproved sensitive property. | Schema drift and unknown-field denial. |
| **Array ordering** | Semantically ordered vs unordered nested lists. | Contract-specific normalization. |
| **Redacted output** | Target must strip original sensitive string. | Check residual content; zero raw source spill. |
| **Black-box masking** | Visual black box over PDF while text layer still leaks PII. | Content inspection flags unresolved sensitive text. |
| **Document label lost** | CSV drops Confidential marker. | Egress/policy propagation test fails. |
| **Label downgrade** | Restricted source maps to Internal target. | Critical classification mismatch gate. |
| **Same label, different policy** | Both say Confidential, yet tenant ACL is public. | Effective policy/recipient check fails. |
| **Unknown label** | Scanner cannot inspect encrypted archive. | UNSUPPORTED/REVIEW_REQUIRED, never Public. |
| **Broad source read access** | Migration account holds superuser role. | Least-privilege workload review and revocation. |
| **Target public ACL** | Object bucket accessible anonymously by default. | Hard deny/contain; no cutover. |
| **Wrong recipient** | Output delivered to unapproved SaaS region. | Policy mismatch; copy/incident review. |
| **Allowed schema with raw logs** | Transform logs full source JSON. | Privacy guard rejects raw telemetry. |
| **Temp staging lingers** | Migration bucket kept past approved TTL. | Over-retention finding and cleanup. |
| **CI artifact leak** | Debug fixture contains real customer values. | Candidate nonprod data classification/lifecycle incident. |
| **AI derived index** | Embedding/search index retrieves sensitive notes. | Independent derived content/permission/copy review. |
| **Vendor delete accepted** | HTTP 202 while backup retention stays unknown. | PARTIAL, not physically erased. |
| **Copy inventory gap** | Known export sink omitted from manifest. | Coverage gap; owner escalation. |
| **Sampled-only comparison** | 100 sample items match out of millions. | Report sample scope only, not full parity. |
| **Wrong comparison key** | Joining source and target solely on raw phone. | Privacy/identity error; cross-tenant risk. |
| **HMAC reused across datasets** | Same token tracks individuals across purposes. | Linkability risk; scoped key/corpus review. |
| **HMAC key mismatch** | Source and target use different key versions. | Controlled comparison unavailable, not automatic DATA_MISMATCH. |
| **Hash collision/format drift** | Digests match or differ from canonicalization bug. | Independent typed checks and contract versioning. |
| **Metric denominator zero** | Zero shards scanned and zero mismatches. | NO_DATA/COVERAGE_GAP rather than green. |
| **Repair with stale state** | Operator copies expired raw row to fix missing record. | Deny stale repair; current authority wins. |
| **Repair transaction crash** | Record updated without committing audit/outbox. | Idempotent recovery and reconciliation. |
| **Partial bulk failure** | Some partitions apply while others retry. | Per-partition status; no global success. |
| **Cutover with critical error** | 99.99% parity alongside one public Restricted object. | Block/contain regardless of aggregate score. |
| **Rollback post-deletion** | Failing back to source restores deleted records. | Independent deletion ledger prevents resurrection. |
| **Source decommission** | Legacy DB stays accessible post-cutover. | Restrict/decommission per retention and holds. |
| **Audit-of-audit** | Reconciliation analyst bulk-exports sensitive evidence. | Role/case-restricted access and audit trace. |
| **Controller spoofed source ref** | Client submits tenant/source in comparison request. | Trusted identity verification, never trust client. |
| **Confirmed bug, zero exposure** | Wrong label with egress blocked prior to delivery. | Policy finding; do not invent confirmed leakage. |
| **Incident visibility gap** | Vendor lacks recipient download logs. | Potential/unknown outcome with named owner. |
| **Late correction** | Independent reviewer updates identity map post-cutover. | Versioned finding/re-reconciliation and impact check. |

### Source-target tests and security tests complement one another

A **row count test** never replaces a **wrong-tenant test**; **hash equality** never replaces **retention/deletion tests**. Specifically test discrepancies that **must not be repaired by INSERT**, such as deleted records, intentionally omitted fields, or unsupported encrypted files.

### Never use KPI pass rates to disable detection

If a team boosts parity percentages by **dropping UNKNOWN records, turning off security label checks, or excluding hard cases**, the test suite must fail **coverage integrity**. Audit **expected source partitions, sample selection, policy versions, and audit completeness**.

## 37. Gherkin: acceptance criteria for Record reconciliation

~~~gherkin
Feature: Security-aware source-to-target record reconciliation

  Scenario: Equal counts do not prove identity correctness
    Given a verified source snapshot has one thousand eligible customers
    And the target has one thousand active customers
    But twenty source-to-target identities are incorrectly mapped
    When record reconciliation runs
    Then the identity mismatch count is nonzero
    And cutover is not approved by count parity alone

  Scenario: Intentionally omitted fields are not treated as missing
    Given the approved target purpose does not need date of birth
    And the migration contract explicitly drops date of birth
    When the field transformation is verified
    Then the omission is recorded as expected minimization
    And no raw date of birth is copied merely to satisfy parity

  Scenario: An unexpected sensitive field blocks cutover
    Given an approved reporting contract only includes aggregate fields
    And the target dataset contains a new raw phone column
    When schema and payload policy controls are evaluated
    Then a purpose-to-field violation is reported
    And the sensitive field is restricted or removed before cutover

  Scenario: Matching always includes tenant namespace
    Given tenants A and B both contain source customer identifier forty two
    When source identities are mapped to target records
    Then the tenant namespace is included in the matching key
    And no cross-tenant customer merge occurs

  Scenario: Ambiguous fuzzy identities do not merge automatically
    Given two people have similar names and matching birth dates
    But no trusted unique identity evidence confirms they are the same
    When the migration matching engine evaluates the candidates
    Then the result is marked ambiguous
    And no automatic sensitive data merge is performed

  Scenario: Source snapshot and CDC are reconciled at the same watermark
    Given the source has committed changes through watermark one hundred twenty
    And the target has only applied through watermark one hundred
    When a reconciliation run is requested
    Then the comparison is marked pending or partial
    And the target is not called finally consistent at that watermark

  Scenario: A delayed snapshot cannot resurrect a deleted customer
    Given a customer snapshot contains version ten of a record
    And a validated deletion decision exists at version eleven
    When the delayed snapshot version ten reaches the target
    Then the stale write does not reactivate the customer
    And the deletion authority remains effective

  Scenario: A late CDC update cannot override a newer deletion
    Given a record has a current authorized tombstone
    When an older update event arrives after the deletion
    Then version and lifecycle checks reject the stale update
    And the target remains inaccessible under current policy

  Scenario: Different version namespaces are not compared blindly
    Given source CDC and deletion authority have independent version sequences
    When the evaluator attempts to order deletion and update decisions
    Then it uses an approved causal mapping or marks ordering uncertain
    And it does not compare unrelated ordinal values as if equivalent

  Scenario: Missing eligible record is reported after CDC catch-up
    Given all relevant source partitions have reached the agreed watermark
    And an eligible source record has no target mapping or record
    When identity reconciliation runs
    Then the record is reported as missing or unmapped as appropriate
    And repair requires current lifecycle and identity verification

  Scenario: Deleted records are expected to be absent
    Given a record was legitimately deleted before the approved target cutoff
    When the target has no active copy of that record
    Then the expected absence is not counted as lost business data
    And deletion propagation evidence is recorded

  Scenario: A valid hold does not grant unrelated target processing
    Given an approved hold preserves selected incident evidence
    When a general analytics workflow requests the held record
    Then the hold does not authorize analytics usage
    And preservation and access restrictions remain scoped

  Scenario: A source label cannot be silently downgraded
    Given a source document is classified Restricted under current taxonomy
    When the migrated copy is classified Internal without approved review
    Then a classification policy mismatch is reported
    And any weaker recipient access is contained

  Scenario: A correct label does not authorize cross-tenant access
    Given a migrated document retains the right Confidential label
    But its target ACL allows another tenant to read it
    When current target permissions are tested
    Then the migration security gate fails
    And label equality is not reported as full control parity

  Scenario: A redacted output is checked for residual sensitive content
    Given a free text support note is transformed to a redacted summary
    When a synthetic sensitive pattern remains in the output
    Then the minimization and redaction test fails
    And no unapproved output is transferred to the recipient

  Scenario: A file label is preserved across a lossy export format
    Given a source spreadsheet contains Confidential content
    And the target export is CSV without embedded label metadata
    When the export is prepared
    Then an external classification and egress policy is enforced
    And the CSV is not treated as Public by default

  Scenario: Unsupported content cannot be reported clean
    Given a source encrypted archive cannot be inspected
    When source and target label quality is evaluated
    Then the content is reported as unsupported or unknown
    And current policy determines quarantine or limited handling

  Scenario: Replay does not double-create downstream copies
    Given the source sends an idempotent event twice after a timeout
    When the target consumer retries that event
    Then the logical target entity is updated at most once per version
    And no duplicate external notification or export occurs

  Scenario: A target with correct data still fails if a public ACL exists
    Given source and target fingerprints match
    But the target object is accessible by an anonymous principal
    When the access policy gate runs
    Then cutover is blocked and exposure is assessed
    And the data checksum is not treated as authorization evidence

  Scenario: Reconciliation logs do not expose sensitive mismatches
    Given a protected comparator detects a synthetic private identifier mismatch
    When it writes a variance finding
    Then only safe field categories and protected evidence references are logged
    And the raw identifier does not enter general metrics or tickets

  Scenario: Repair does not insert a legitimately deleted record
    Given the target has no record for a source key
    And current deletion authority says the source entity must remain deleted
    When a repair candidate is generated
    Then the repair does not copy the old row to the target
    And the expected exclusion is recorded with evidence

  Scenario: A single critical mismatch overrides a high aggregate score
    Given the overall identity parity exceeds ninety nine percent
    But one confirmed Restricted record is exposed to another tenant
    When the cutover decision is evaluated
    Then cutover remains blocked
    And a security incident or risk review is initiated as appropriate

  Scenario: Unknown source partitions do not produce perfect parity
    Given a migration discovery job cannot enumerate one required partition
    And all inspected partitions show zero mismatches
    When overall reconciliation status is computed
    Then the status includes a coverage gap
    And no perfect full-population correctness claim is issued

  Scenario: Current deletion policy protects restored backups
    Given a backup contains an older active version of a deleted record
    When restoration starts in an isolated environment
    Then current tombstone and authorization decisions apply before serving
    And the old record is not restored as publicly accessible

  Scenario: External deletion acknowledgment is not physical purge evidence
    Given an approved vendor accepts a delete request
    But its backup retention cannot be independently verified
    When reconciliation closes the primary target task
    Then the vendor backup remains declared or unknown as appropriate
    And the system does not claim complete physical erasure

  Scenario: Cutover is reviewed against current policy versions
    Given source and target were reconciled under policy version four
    But purpose restrictions changed before cutover
    When the final go no go check executes
    Then current policy implications are re-evaluated
    And an older successful run alone does not approve cutover

  Scenario: A post-fix verification checks independent invariants
    Given a missing target record was repaired using approved source state
    When independent reconciliation runs
    Then identity, semantic, classification and lifecycle checks are evaluated
    And the finding closes only with supported evidence and no critical gaps
~~~

**Gherkin scenarios are sample acceptance criteria, not executed tests.** Each scenario requires **synthetic fixtures, trusted source identities, tenant boundaries, snapshot/CDC policy versions, expected safe outcomes, side-effect checks, and protected evidence**. Sources lacking measurement capability must report **NOT_TESTED/UNKNOWN** instead of PASS.

## 38. End-to-end scenario: multi-tenant CRM migration with a resurrected record

### 38.1. System before migration

An e-commerce platform operates:

- **Customer Registry** storing customer_ref, tenant_ref, contact details, delivery addresses, and marketing preferences.
- **Order Service** storing order amounts/status/fulfillment metadata.
- **Support Ticket Service** storing free text and attachments potentially containing PII.
- **Data Catalog** recording tier/category/owner/retention.
- **Deletion/Subject Rights Service** recording tombstones and retention/hold decisions.
- **DLP, API Gateway, IAM, and KMS** protecting access and sharing actions.
- **CRM SaaS Processor A** and analytics reporting warehouse receiving purpose-scoped subsets.
- **Search Index B, Cache C, Backup D, and Diagnostic Log E** as copies needing verification.

The migration aims to move from the **legacy customer table** to the **new customer service**, while **omitting DOB, stripping unneeded notes, tokenizing contact routes, preserving tenant isolation, and propagating deletions**.

### 38.2. Migration contract

~~~text
logical_unit:
  source_system + tenant_ref + source_customer_ref

required_target:
  stable_target_customer_ref
  verified_tenant_ref
  minimized_contact_route
  current_service_status
  sensitivity_label
  purpose_and_retention_refs

prohibited_target:
  raw_date_of_birth
  unneeded_legacy_notes
  active_access_token

current_lifecycle:
  deletion_tombstone_wins_over_stale_snapshot
  valid_hold_preserves_only_scoped_evidence

cutover_gates:
  no_cross_tenant_mapping
  no_resurrected_active_customers
  no_unapproved_fields_or_public_acl
  all_shards_caught_up_to_agreed_watermark
~~~

A cutover requires reconciling **logical customers**, rather than comparing source rows against all child objects in target. Source snapshot S sits at commit boundary 1,000, and the CDC stream must apply through 1,800.

### 38.3. Initial synthetic numbers

| Item | Count | Meaning |
| --- | ---: | --- |
| Discovered source logical records | 12,000 | Inventoried at scope/snapshot, including records slated for exclusion. |
| Intentionally excluded per policy | 2,000 | Expired, deleted, unapproved purpose/tenant. |
| Expected active eligible | 10,000 | Population that must have target representation. |
| Matched expected logical entities | 9,950 | Identity/expected status matched per comparator. |
| Missing expected | 50 | Needs triage: CDC lag vs truly missing. |
| Unexpected active target | 8 | 8 records should not be active; review confirms resurrected. |
| Duplicate target logical identities | 3 | Unresolved retry/mapping errors. |
| Observed cross-tenant mappings confirmed | 0 | Does not prove unknown areas are safe. |
| Unverified vendor backup destinations | 2 | Open copy verification gaps. |

~~~text
eligible_source = 12000 - 2000 = 10000
identity_matched_rate = 9950 / 10000 * 100 = 99.50%
missing_eligible_rate = 50 / 10000 * 100 = 0.50%
cutover = BLOCKED
blocking_reason = 8 confirmed resurrected + 3 duplicates under review
~~~

**Figures are illustrative only**, not benchmarks or live status. You must verify whether the 50 missing items represent **CDC catching up to W** or genuine errors, and whether the 3 duplicates impacted recipients/copies.

### 38.4. Typical failure timeline

~~~text
T0  Snapshot S captures customer C as ACTIVE at source version 10
T1  Customer C receives verified deletion decision at version 11
T2  CDC stream carries DELETE and target marks C DELETED
T3  Old backfill batch retries INSERT C from snapshot version 10
T4  Target row appears ACTIVE again
T5  Primary reconciliation sees target C not eligible at current policy
T6  Security gate blocks cutover, quarantines source-to-target path
T7  Repair applies current tombstone, checks search/cache/vendor copies
T8  Independent re-reconciliation must verify no ACTIVE resurrection
~~~

The flaw cannot be caught by **"comparing source snapshot and target at T0 and seeing equality"** because T0 does not reflect **the T1 deletion decision**.

### 38.5. Authorized investigation flow

~~~mermaid
sequenceDiagram
    participant SRC as Source and CDC
    participant DEL as Current deletion authority
    participant ETL as Snapshot backfill worker
    participant TGT as Target service
    participant REC as Reconciliation validator
    participant CP as Copy/incident ledger
    SRC->>ETL: Snapshot customer version 10
    DEL->>TGT: Delete decision version 11
    ETL->>TGT: Delayed insert version 10
    TGT-->>REC: Active record observed unexpectedly
    REC->>DEL: Verify current deletion and hold authority
    DEL-->>REC: Must remain deleted/restricted
    REC->>TGT: Contain access and repair tombstone
    REC->>CP: Check search, cache, exports and vendor copies
    CP-->>REC: Observed/declared/pending copy states
    REC->>REC: Independent recheck and cutover gate
~~~

### 38.6. Concurrent classification mismatch

In target, a column legacy_internal_note was renamed to notes. The migration rule assigned **Internal** by field name, yet conclusive sampling uncovered **SECRET categories** in some values and source policy mandated Restricted. If the target copy was already sent to Helpdesk A, pursue two tracks:

1. **Classification/control finding:** fix labels, field projections, DLP, PEPs, and regression tests.
2. **Observed/potential copy impact:** trace transfer logs, recipients, indexing, access, and retention/deletion per evidence; never assert every note leaked when only a labeling flaw is confirmed.

The long-term goal is **dropping free-text notes from targets without an approved purpose**, not merely labeling unneeded fields Restricted.

### 38.7. Targeted repair, never blanket re-import

1. **Pause unsafe backfills** and inspect version comparison logic.
2. **Contain the eight resurrected records** and restrict ACLs/target reads.
3. Reconcile against current **deletion/hold authority**, avoiding deleting valid out-of-scope held evidence.
4. **Idempotently replay tombstones** with current source ordering/version guards.
5. Review the 3 duplicate mappings; **never auto-merge** when identity evidence is lacking.
6. Reconcile the 50 missing items by partition watermark; repair only genuinely missing eligible items.
7. Remove unapproved target fields and fix **source-side extraction projections** to prevent new copies.
8. Fix classification/recipient controls and validate **search/caches/vendors/backups**.
9. Re-run **key/content/policy/lifecycle tests** at the aligned watermark.
10. Record **owner, evidence refs, unknown backups, risk treatment, and signoffs** prior to go/no-go.

### 38.8. Executive summary statement

A trustworthy report:

> "Within the scope of 10,000 eligible logical customers, 9,950 matched at the evaluated checkpoint. We confirmed 8 customer records marked for deletion were resurrected by an old snapshot, alongside 3 duplicate identities needing review. Cutover is blocked; the team isolated target, fixed replay guards, and is reconciling search/cache/vendor copies. Two backup destinations lack sufficient evidence and are recorded separately as UNKNOWN. Overall migration safety cannot be concluded from the 99.5% parity rate."

Do not place raw customer details inside executive reports. Even after a successful re-run, **post-cutover monitoring, source decommission, and retention/copy lifecycle** remain mandatory.

## 39. Hands-on exercise: reconciling HR and transactional records

### 39.1. Problem statement

An organization migrates from a monolith to an **employee service, payroll SaaS, customer-order service, customer support SaaS, and data warehouse**. Source contains:

~~~text
employees:
  tenant_ref, employee_ref, legal_name,
  personal_email, salary, bank_reference,
  contract_file_ref, retention_rule_ref

customers:
  tenant_ref, customer_ref, email, phone,
  address, marketing_consent_ref,
  deletion_version

orders:
  tenant_ref, order_ref, customer_ref,
  currency, amount_decimal, status, created_at

support:
  ticket_ref, tenant_ref, customer_ref,
  free_text_note, attachment_ref, ai_summary_ref

audit:
  safe_event_ref, actor_ref, resource_ref,
  action_ref, event_time, protected_evidence_ref
~~~

Source data also appears in **CDC queues, search indexes, object storage, log platforms, backups, legacy CI test snapshots, and vendor SaaS diagnostics**. Classification levels: **Public, Internal, Confidential, Restricted**; data categories **CONTACT, FINANCIAL, AUTH_SECRET, SENSITIVE_FREE_TEXT, HR_PERSONNEL**. Migration must **shrink field footprints while preserving business referential integrity, tenant isolation, retention, and deletion rights**.

### 39.2. Provided figures

| Scope | Expected eligible | Matched verified | Missing | Unexpected extra | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| Customers | 24,000 | 23,920 | 80 | 6 | Two extras are deleted tombstone replays. |
| Orders | 80,000 | 79,700 | 300 | 0 | One CDC shard not yet aligned at W. |
| Employees | 4,000 | 3,996 | 4 | 0 | Two mismatches involve payroll classification. |
| Support tickets | 16,000 | 15,850 | 150 | 25 | Includes 2 duplicate target identities. |

**Simulated metrics:** Missing = expected eligible − matched per group; still separate mismatches with mixed identity states/CDC pending before final conclusions. Never sum across **customers, orders, employees, and ticket entities** into "one record parity rate" without specifying units.

### 39.3. Preliminary calculations

~~~text
customers_identity_match_rate =
  23920 / 24000 * 100 = 99.6667%

orders_identity_match_rate =
  79700 / 80000 * 100 = 99.625%

employees_identity_match_rate =
  3996 / 4000 * 100 = 99.9%

support_identity_match_rate =
  15850 / 16000 * 100 = 99.0625%

customer_unexpected_extra_count = 6
confirmed_deleted_resurrection_count >= 2 (given)
current_cutover = BLOCKED until critical gates pass
~~~

If an orders CDC shard is still lagging, the **300 missing** may include **CDC_PENDING** and cannot automatically be labeled "lost records". If employees have classification mismatches, overall semantic parity cannot pass solely on matched identity counts.

### 39.4. Implementation tasks

1. Build a **data inventory/source-of-truth map** for identities, consent, purposes, classification, and deletion.
2. Define **logical entity keys** for employees/customers/orders/tickets; explain why email/name alone are insufficient.
3. Design **source->target mappings** covering 1:1, split fields, audit references, and possible n:1 duplicates.
4. Write a **migration eligibility predicate**, listing intentionally excluded expired/deleted fields.
5. Define **snapshot consistency and per-shard CDC watermarks**; state cutover W.
6. Design a **field mapping contract** for payment decimals/timezones, contact routing, and sensitive note redaction.
7. Assign **Public/Internal/Confidential/Restricted**, highlighting risky underclassification paths.
8. Define **purpose-to-field allowlists** for payroll, support SaaS, and analytics warehouse.
9. Explain why **full source-target row checksums** do not fit targets with tokenized/dropped fields.
10. Propose **HMAC/scoped comparison** where needed, analyzing dictionary/linkability risks.
11. Design an **expected-state manifest and safe observed-state collection**.
12. Write the **SQL schema** for runs, identity mapping, expected/observed states, deletion, findings, and copies.
13. Write a **FULL OUTER JOIN** detecting missing/extra rows using proper tenant+target refs.
14. Write queries for **duplicate identities and missing mappings**, distinguishing legitimate CDC repeats.
15. Write **deletion/tombstone reconciliation** blocking backfill resurrection.
16. Build **label/purpose/field contract tests**, showing how schema allowlists differ from content scans.
17. Design **negative IAM/ABAC tests** for employee/customer cross-tenant reads.
18. Implement **Spring Boot orchestration** with trusted run registries, bounded paging, and safe ledgers.
19. Design **CDC idempotent apply** and call out transaction/outbox limitations.
20. Propose a **rollback/restore anti-resurrection strategy** after partial cutover.
21. Build a **copy inventory** across search/caches/CI/logs/vendors/backups with owners/expiries.
22. Compute identity match rates, documenting **expected populations, unknown coverage, and limitations**.
23. Separate **blocking vs tolerated variances** by risk/authority, not count thresholds alone.
24. Produce a **YAML contract and JSON run manifest/finding** free of raw PII/secrets.
25. Build a **matrix of >=25 security/data test cases** with synthetic fixtures and expected negative side effects.
26. Write at least **10 Gherkin scenarios** covering wrong tenants, stale deletes, unknown fields, restores, and DLP labels.
27. Design a **cutover review process/RACI** across data owner, platform, security/privacy, and business.
28. Describe a **repair plan for 2 resurrected customers** and 2 duplicate tickets without creating extra copies.
29. Define a **source decommission plan** incorporating retention/deletion/holds.
30. Write a **known unknowns report**: CDC lag, vendor backup visibility, derived AI contents, unsupported formats.

### 39.5. Grading criteria

| Criterion | Passing bar |
| --- | --- |
| **Entity/accountability correctness** | Accurate source-of-truth, tenant namespaces, key mappings, and versions. |
| **Data minimization** | Target contains zero unapproved fields; transforms have tests. |
| **Lifecycle protection** | Tombstones/holds/expiries and copy restores cause zero resurrections. |
| **Reconciliation semantics** | Accurate numerators/denominators, expected exclusions, and CDC states. |
| **Security assurance** | Access/label/DLP/recipient tests and hard gates enforced. |
| **Operational quality** | Idempotency, repair evidence, rollback, and SRE/cutover readiness. |
| **QA privacy** | Safe metadata, controlled comparators, zero raw customer dumps. |
| **Honest conclusions** | PARTIAL/UNKNOWN where evidence is lacking; never infer full erasure. |

Deliverables include **scope/contract + mapping/lineage diagram + metric dictionary + SQL queries + YAML/JSON + Java pseudocode + tests/Gherkin + cutover/rollback checklist + incident and copy disposition report**. Submissions fail if they average **99.x% parity** to approve go-live while **confirmed resurrected customers** or widened tenant permissions remain.

## 40. Anti-patterns in record reconciliation and migration

| Anti-pattern | Why it causes bugs/risk | How to fix |
| --- | --- | --- |
| **Equal row counts mean migration succeeded.** | Identity, tenant, content, and policy may still be wrong. | Key/semantic/policy/lifecycle reconciliation. |
| **COUNT(*) after joining multiple child tables.** | Multiplies rows in 1:n relations. | Logical entity units and expected cardinality. |
| **One source row must always equal one target row.** | Splits/merges/field reductions are intentional. | Versioned transformation contracts. |
| **Every missing field is data loss.** | Fields dropped intentionally for minimization. | Expected omissions vs unexpected missing. |
| **Every target extra is an identical bug.** | Could be valid target-only metadata or dangerous resurrected data. | Target eligibility/policy classification. |
| **Backfilling all source records.** | Copies expired, deleted, and out-of-purpose data. | Eligibility checks prior to extraction. |
| **Deleted source records still require parity.** | Resurrects data slated for erasure. | Tombstones/current deletion authority. |
| **Always repairing missing rows via INSERT.** | Fails when records were deleted or mappings are ambiguous. | Verify current authority and identity. |
| **Joining solely on customer ID.** | IDs collide across tenants/sources. | Verified composite identity namespaces. |
| **Using email/name as sole identifier.** | Mutable, reused, or colliding across people. | Stable keys plus reviewed linkage. |
| **A fuzzy match suffices for merging.** | Merges the wrong individuals/tenants. | Human review, evidence, and zero unsafe merges. |
| **Same row hash means the same person.** | Content duplication is not identity. | Identity mapping and owner/tenant evidence. |
| **SHA-256 of email means anonymous.** | Low entropy vulnerable to dictionary/re-identification. | Protected HMAC/tokens with restricted access and risk review. |
| **Reusing one HMAC token across all purposes.** | Cross-context linkability. | Scope/domain separation and key governance. |
| **Comparing raw JSON strings only.** | Key ordering/formatting differs despite semantic equivalence. | Typed versioned canonicalization. |
| **Normalizing every string via trim/lower.** | Can destroy meaningful data. | Field-specific normalization contracts. |
| **Converting decimals to floats.** | Breaks financial precision. | Exact decimal and currency semantics. |
| **Dropping leading zeros because ID is numeric.** | Corrupts bank/account/customer identifiers. | Treat business identifiers as strings. |
| **Reading source and target at different times to compare.** | False missing/extra from concurrent writes. | Consistent snapshots + CDC watermarks. |
| **Commit order = event timestamp.** | Clock skew and out-of-order retries break ordering. | Source causal/version ordering. |
| **Advancing CDC offsets guarantee zero data loss.** | Missed partitions/schema events and silent failures. | Independent coverage/reconciliation checks. |
| **Assuming one global LSN across all sources.** | Multi-shard setups lack total order. | Partition/vector watermarks. |
| **DELETE without durable tombstones.** | Delayed INSERTs resurrect data. | Versioned deletion authority/replay guards. |
| **Comparing CDC LSN against another system's deletion ordinal.** | Two version namespaces are incomparable. | Approved causal mappings and current authority. |
| **Last-arrived event is always newest.** | Reordered updates overwrite newer state. | Per-key commit sequences and idempotency. |
| **Dual-writes always resolved with last-write-wins.** | Corrupts consent/deletion/retention conflicts. | Defined authority and conflict review. |
| **Retries re-trigger exports/vendor notifications.** | Spawns unintended duplicate copies. | Idempotent action refs and side-effect reconciliation. |
| **Bulk scans holding all rows in RAM.** | Memory pressure and leaks through crash dumps. | Bounded paging/streaming and safe comparisons. |
| **Reconciliation tools printing raw source/target diffs.** | Creates a shadow warehouse of PII/secrets. | Safe metadata/evidence refs and protected comparisons. |
| **Logging full JSON on exceptions for debugging.** | Leaks secrets/PII into general logs. | Redacted errors; zero raw payloads. |
| **Matching Confidential text label across two systems suffices.** | Taxonomy versions/ACLs differ. | Classification plus effective permission tests. |
| **Label lost in CSV while data bytes match.** | Egress lacks sensitivity context. | Sidecar labels/recipient policies on export. |
| **Pseudonymized equals Public.** | Residual re-identification/linkability risks. | Transformation and recipient risk reviews. |
| **Dropping columns after copying full entities to staging.** | Over-collection in intermediate storage. | Source-side projections and staging lifecycles. |
| **Schema allowlist proves all JSON is safe.** | Misses nested/free-text/hidden payloads. | Content/format and derived output tests. |
| **An ACL role named ReadOnly suffices.** | Read may include export/download rights. | Effective actions and tenant negative tests. |
| **Keeping migration ETL superusers alive post-cutover.** | Persistent over-privileged access. | JIT workload identities and revocation. |
| **A customer in another tenant is fine since IDs match.** | Cross-tenant disclosure. | Strict identity namespaces and hard gates. |
| **99.99% pass allows one Restricted breach.** | Critical risk hidden behind averages. | Zero-tolerance hard security conditions. |
| **Monitoring only the target primary DB.** | Search/caches/queues/vendors/backups stay unmonitored. | Copy inventory and target-specific reconciliation. |
| **Vendor DELETE accepted means all erased.** | Backups/offline copies remain unverified. | Per-copy evidence semantics and schedules. |
| **Rollback means reverting data back as before.** | Resurrects deleted records and old permissions. | Current policy and deletion restore guards. |
| **Decommissioning source means turning off APIs.** | DBs/backups stay searchable. | Lifecycle closure with owners/retention. |
| **Legal hold authorizes using data for everything.** | Hold purpose never allows analytics/sharing. | Restricted preservation and strict scope. |
| **Hold on one record freezes the entire dataset.** | Causes over-retention. | Record/group-scoped holds and reviews. |
| **Target tombstone suffices to delete vendor copies.** | External recipients retain their own copies. | Recipient-specific lifecycles and follow-ups. |
| **Zero mismatches over 0 inspected.** | Collector/discovery outage. | Coverage/denominator health gates. |
| **Sampling only detector-positive items.** | Missed sensitive content goes unseen. | Independent negative/stratified reviews. |
| **Ignoring unsupported formats.** | Blind spots masquerade as zero errors. | Explicit UNKNOWN/UNSUPPORTED and quarantine. |
| **Treating label mismatch as a confirmed breach.** | Label errors do not prove data left boundaries. | Separate misclassification from exposure assessment. |
| **Skipping incidents after sharing wrong-tenant copies.** | Ignores actual confidentiality harm. | Containment and incident/recipient/copy reviews. |
| **Repair succeeded because SQL UPDATE returned 1.** | Does not prove target/side effects are accurate. | Independent re-reconciliation and evidence. |
| **Updating mapping tables without audits.** | Destroys root-cause/rollback traceability. | Versioned immutable maps/revisions. |
| **Green dashboards over one biased sample.** | Unknown population and selection bias. | Disclose sample scope, coverage, and confidence. |
| **Hiding UNKNOWN to inflate parity KPIs.** | Incentivizes skipping difficult records. | Explicit unknown counts and cutover governance. |
| **Matching hashes eliminate need for authorization tests.** | Bytes match while permissions stay public. | PEP/ABAC and recipient negative tests. |
| **Lag hit zero so checks never need re-running.** | Late repairs/policy updates remain unverified. | Reconcile at aligned final watermarks and post-cutover. |
| **Cutover gates unilaterally waiving legal/contract rules.** | Lacks proper authority. | Independent hard gates and reviewer signoffs. |

## 41. Record reconciliation implementation and acceptance checklist

### A. Inventory, scope, and expected contract

1. **Have logical entities, source/target, tenant boundaries, and purpose been defined?**
2. **Are current authorities established for classification, consent/purpose, retention, deletion, and holds?**
3. **Do source inventories, expected partitions, owners, data categories, and copy graphs exist?**
4. **Is there a versioned migration contract with approved field transformations/omissions?**
5. **Do eligibility rules exclude deleted/expired/out-of-scope records prior to copying?**
6. **Is target-only metadata separately approved rather than labeling all extras as bugs?**
7. **Does identity mapping enforce verified source+tenant+entity+stable keys?**
8. **Are policies defined for 1:1, 1:n, n:1, and ambiguous merges?**
9. **Are schema/label/retention/purpose policy versions and effective dates tracked?**
10. **Are approved recipient/region/account scopes defined for external flows?**

### B. Consistency, keys, and comparisons

11. **Are repeatable snapshots or trustworthy extraction boundaries established?**
12. **Are per-shard source CDC offsets/commit orders and target applied watermarks tracked?**
13. **Have snapshot/CDC overlaps, duplicate deliveries, and out-of-order updates been tested?**
14. **Are comparison windows consistent, with source/target run IDs and evidence?**
15. **Are missing/extra/duplicate/unmapped items audited rather than relying on count parity alone?**
16. **Are key mapping uniqueness and human reviews for fuzzy matches enforced?**
17. **Is typed semantic normalization (decimals, UTC, NULLs, Unicode, JSON) in place?**
18. **Are tokenized/redacted fields verified under bespoke contracts instead of raw byte comparisons?**
19. **Are hash/HMAC key governance, versioning, and low-entropy/linkability risks reviewed?**
20. **Are dropped fields and expired/deleted records marked EXPECTED_EXCLUSION?**
21. **Have negative tests run for colliding IDs across tenants and wrong target owners?**

### C. Data protection and lifecycle

22. **Is sensitivity classified properly under the taxonomy across source/target and derived copies?**
23. **Are gates blocking unauthorized downgrades of Restricted/active secret labels?**
24. **Are source-side field projections enforced instead of SELECT * followed by client drops?**
25. **Do purpose-to-field contract tests inspect target schemas/payloads/nested structures?**
26. **Are target IAM/ABAC/RLS, decryption, sharing, and DLP/egress controls verified?**
27. **Do verified deletion authorities and tombstone ordering prevent resurrection?**
28. **Have hold/release flows, retention schedules, and access restrictions been tested?**
29. **Do anti-restore gates apply current deletions/permissions prior to serving?**
30. **Does the copy inventory span staging, queues, caches, indexes, logs, CI artifacts, backups, and vendors?**
31. **Does each copy carry retention/expiry/deletion outcomes with an owner and evidence?**
32. **Are unverified vendor/offline physical copies marked UNKNOWN?**

### D. Observability, repair, and incidents

33. **Does the safe comparison ledger exclude raw PII/secrets/full source dumps?**
34. **Is an audited restricted comparator used when raw inspection is genuinely required for purpose?**
35. **Do coverage metrics track inventory, extraction, CDC, formats, ACLs, and copies?**
36. **Is zero mismatches over zero inspected prevented from passing?**
37. **Does every finding carry severity/owner/remediation due date and state?**
38. **Are intentional vs unexpected variances and CDC pending vs truly missing triaged properly?**
39. **Are containment/incident triggers configured for cross-tenant/secret/unauthorized copies?**
40. **Do idempotent repairs read from current source-of-truth rather than stale snapshots?**
41. **Do repairs undergo independent rechecks and negative side-effect tests?**
42. **Is audit-of-audit enabled for reconciliation evidence viewers and exports?**

### E. Cutover, rollback, decommission, and assurance

43. **Are go/no-go hard gates enforced for tenants, labels, purpose, retention, deletion, and audits?**
44. **Do all required source shards reach the agreed high watermark prior to final PASS?**
45. **Do authorized data owner/platform/security/privacy signers approve?**
46. **Does the rollback plan specify write authority, conflict resolution, and current deletion guards?**
47. **Have rehearsals tested synthetic stale events, crashes/retries, backup restores, and wrong ACLs?**
48. **Are change triggers defined for schemas, vendors/regions, models/labels, consent/deletion, and new copies?**
49. **Is post-cutover monitoring active for lag/late writes/duplication and control drift?**
50. **Does the source decommission plan cover access disablement, required holds, and backup expiries?**
51. **Are reconciliation runs/cutover evidence, safe snapshots, and metric definitions versioned?**
52. **Are sampled vs full coverages disclosed clearly without inferring full parity from biased samples?**
53. **Are KPIs blocked from artificial inflation by dropping UNKNOWN/unsupported sources?**
54. **Are repairs re-evaluated whenever source/target policies change?**
55. **Are side effects of denied exports (queues, vendor objects, raw logs) checked?**
56. **Are actor/service migration credentials reviewed and revoked upon completion?**
57. **Are remaining gaps and pending vendor/backup evidence disclosed at signoff?**
58. **Are "source deleted", "target absent", and "copy physically erased" clearly distinguished?**
59. **Do all PARTIAL/UNKNOWN items record known limitations, reviewers, owners, and next recheck dates?**
60. **Have you proven migration did not widen the data footprint beyond required purposes?**

## 42. Summary

**Record reconciliation** in migration validates **logical identities, content under transformation contracts, policy metadata, access permissions, retention/deletion/holds, and copy states** at an **anchored snapshot/watermark**. It is never merely comparing row totals, running checksums, or copying every field from source.

An accurate migration may intentionally **shrink transferred data**: dropping fields lacking purpose, enforcing field projections, masking/tokenizing contacts, omitting deleted/expired records, and bounding recipients. Hence **expected omissions** must be separated from **unexpected missing records**, while target extras/duplicates/wrong tenants demand authorized investigation. Matching must anchor on **verified source + tenant namespace + stable identity**, avoiding fuzzy email/name heuristics or unsafe merges across sensitive subjects.

**Snapshot + CDC** pipelines must enforce ordering, watermarks, idempotency, and replay safety. Crucially, **tombstones/current deletion authority** must stop delayed INSERTs or old backups from resurrecting deleted records. When source and target schemas differ, validate **semantic equivalence under approved contracts**; hashes, HMACs, and exact matches are supporting evidence that never replace verifying **classification, purpose, ACL/DLP, retention, and downstream copies**.

Under **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, migration success also means **never creating secondary data stores in staging, logs, CI, search, SaaS/AI, or backups outside approved purposes**. Reconciliation metadata stays minimal with **protected evidence refs, audit-of-audit, versioned findings, owners, and per-copy dispositions**. Operate target only after **hard security/privacy gates and cutover signoffs**, followed by continuous monitoring of late data, restores, and source decommission.

A sound conclusion does not stop at "99.5% parity". It states **expected logical entities, matched/missing/extra/duplicate counts, intentional exclusions, CDC checkpoints, classification/tenant/deletion failures, verified repairs, and unobservable sources/copies**. When evidence is lacking, publish **NO_DATA/PARTIAL/UNKNOWN with owners and next steps**. Never stretch cutover success into a promise that all PII is erased, all recipients are safe, or zero drift exists outside the evaluated scope.
