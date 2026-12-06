# Designing Rollback Capability for Verified Result Versions

In a **DATA_PROCESSING** pipeline, data is normalized, filtered, transformed, grouped, joined, and aggregated via Java Collections, the Stream API, or a distributed batch/streaming engine. Results are typically **published** to dashboards, APIs, reports, or downstream systems. However, a newly released version can turn out wrong after going live: a join duplicated facts, a reference table had bad entries, filtering rules changed wrongly, a partition was incomplete, or time windows were misassigned.

When that happens, operations teams need to **revert to an earlier tested and verified result version** instead of leaving users reading suspect data during investigation. To roll back safely, that capability must be designed **right when designing output publication**, rather than improvised during an incident.

This lesson in the **Output Publication** chapter covers creating **versioned immutable results**, storing **verification evidence**, managing the **active serving pointer**, rolling back via **conditional activation**, and controlling **reader consistency, checkpoints, caching, corrections, late data, external side effects, and storage lifecycles**. Everything is framed within batch, micro-batch, streaming, distributed execution, and result verification in **DATA_PROCESSING**.

**Principle:** you rarely need to mutate files/tables of the new version to look like the old one. A far more verifiable architecture **keeps each finalized result in an immutable version**, then **switches a publication reference** from the suspect version back to an **earlier verified, intact, still-eligible version** via an atomic or conditional operation supported by storage.

## 1. Scenario: Revenue Version R2 Breaks After Publication

A pipeline computes regional revenue:

~~~text
Input snapshot S-71
  -> validate/dedup
  -> temporal join price table P-42
  -> group by region / sum
  -> output snapshot R1
  -> validate / seal
  -> published pointer sales/current = R1
~~~

A subsequent release changes rules and publishes R2:

| Version | VN | SG | Status at Publication |
|---|---:|---:|---|
| R1 | 200.00 | 120.00 | VERIFIED |
| R2 | 200.00 | 240.00 | VERIFIED under configured checks |

A day later, it turns out R2 doubled SG orders because two price rows were simultaneously effective. Goals:

1. Stop serving R2 across the affected scope.
2. Select R1 **if R1 still fits current reporting semantics** and supplemental checks.
3. Switch alias `sales/current` back to R1.
4. **Preserve R2** and its provenance for root-cause analysis and identifying who read it.
5. Do not re-send payments/emails or rewind source offsets merely from flipping the alias.
6. Once fixed R3 is computed, build and publish a **new R3**, never overwriting R1.

**"Previously verified" does not mean valid forever.** R2 passed earlier checks yet still harbored an unchecked bug. Similarly, R1 might no longer satisfy current staleness limits or schemas. Rollbacks must **re-evaluate the target**, not blindly pick the previous version.

## 2. Distinguishing Publication Rollback, Recovery, and Recomputation

| Activity | What Changes | What It Does Not Automatically Do |
|---|---|---|
| **Publication rollback** | Active serving pointer/alias | Undo sources or external side effects |
| **Checkpoint recovery** | Job processing state and source positions | Necessarily change the published result |
| **Replay/recompute** | Re-evaluates inputs under chosen rules | Publish atomically by itself |
| **Correction/retraction** | Result contributions or revisions | Always revert the whole dataset to an old version |
| **Deployment rollback** | Running code version | Fix already-written wrong outputs |
| **Schema rollback** | API/format or migrations | Guarantee data remains compatible |
| **Compensation** | Action offsetting a prior side effect | Erase business history that already happened |

**Publication rollback** happens at the **serving/read** boundary. Switching `sales/current` back to R1 leaves source logs, stream checkpoints, and R2 artifacts intact unless a separate approved **plan** specifies otherwise.

If a system keeps only **one result table updated in place** with no snapshots/history, reverting requires **recomputing, restoring backups, or compensating**. Never promise instant rollback unless prior versions are deliberately retained.

## 3. Three Components of a Rollback-Capable Architecture

~~~mermaid
flowchart TD
    S[Source snapshot / source offsets] --> P[Processing pipeline]
    R[Rule + reference versions] --> P
    P --> T[Stage output R2]
    T --> V[Validate / reconcile]
    V -->|PASS| Z[Seal immutable result R2]
    V -->|FAIL| E[Reject / investigate]
    Z --> C[Conditional activation]
    O[Previously verified R1] --> C
    C --> A[Published pointer sales/current]
    A --> Q[API / dashboard readers]
    A --> H[Audit + activation history]
~~~

1. **Immutable result artifact:** rows/files and manifest of one version, e.g., `sales/R1/part-0000.jsonl`, with checksums and schema.
2. **Verification receipt:** proof the version processed completely and passed `validationPolicy=v5`, plus support for revoking serving eligibility later.
3. **Published pointer/alias:** small record `logicalDataset -> snapshotId` with `generation`, updated conditionally and audited.

Illustration:

~~~text
Before rollback:
  current = {snapshotId: R2, generation: 12}
  R1 [immutable, retained]
  R2 [immutable, retained]

After rollback:
  current = {snapshotId: R1, generation: 13}
  R1 [immutable, retained]
  R2 [immutable, retained for investigation]
~~~

**Generation increments** even when `snapshotId` reverts to R1. This lets the system distinguish **R1's first activation** from **R1 reactivated after rollback**.

## 4. Five Foundational Invariants

### A. Pointers Reference Only Complete, Eligible Artifacts

~~~text
published.snapshotId
   ∈ immutableRetainedAndCurrentlyEligibleSnapshots
~~~

Never flip the pointer to a prefix with only 7/10 files written or a result revoked for business errors.

### B. Sealed Snapshots Never Mutate

~~~text
snapshotId -> contentDigest + schemaVersion + sourceManifest + ruleSet
~~~

Never reuse the same `snapshotId` for two different contents. To fix a report, create a new version/revision and preserve lineage.

### C. Every Activation Is Conditional on Generation

~~~text
activate(target=R1, expectedGeneration=12)
  succeeds only if currentGeneration == 12
  newGeneration = 13
~~~

If another job concurrently tries publishing R3, only one operation wins. The loser must **re-read state and re-evaluate**, never blindly retry.

### D. Each Request Uses One Consistent Snapshot

An API request must never pull headers from R2 and totals from R1 because the pointer switched between two queries. Readers must pin the version once or use equivalent snapshot isolation.

### E. Audits Must Explain Every Publication

Retain before/after versions, before/after generations, reason, incident/approval, timestamp, scope, verification receipt, conditional-update result, and post-verification status.

If pointer and audit live in separate systems, a pointer update succeeding **does not guarantee audit succeeded**. Use transactional outboxes, reconciliation, or matching protocols.

## 5. What Makes a Version "Verified"?

| Verification Layer | Question | Evidence |
|---|---|---|
| Input completeness | Read full snapshot/ranges? | File manifests, source offsets, input counts |
| Task/partition completion | All required chunks committed? | Chunk IDs and partial receipts |
| Validation/schema | Matches schema contract? | Schema version, nullability, contract tests |
| Dedup | Each logical event contributes properly? | Event keys, duplicate/conflict counts |
| Business reconciliation | Counts/sums/filters accurate? | Group totals, reference implementation |
| Join/reference | Duplicate temporal keys? | Reference snapshot, valid-time checks |
| Numeric/time | Precision, timezone, windows accurate? | Rule/config digest |
| Output integrity | All objects/files present? | Content hashes, row counts |
| Required side outputs | Quarantine/corrections committed? | Side-output receipts |
| Reader compatibility | APIs and dashboards still parse old version? | Compatibility matrix |
| Security/scope | Authorized to serve this version? | Tenant/ACL policy |
| Rollback suitability | Meets freshness and current constraints? | Staleness, legal validity, approval |

An artifact marked `VERIFIED` in the past can be flagged `REVOKED_FOR_SERVING` once a bug surfaces. **Never delete or edit historical check logs**; append a new decision stating when and why eligibility was revoked.

### Illustrative Verification Receipt

~~~yaml
verificationId: "verify-sales-R1-v5"
snapshotId: "sales/R1"
contentDigest: "<sha256-of-sealed-output>"
sourceManifestId: "orders-S71"
ruleSetId: "sales-rule-v1"
referenceSnapshotId: "price-P42"
validationPolicyVersion: "sales-validation-v5"
inputCompleteness: PASS
aggregateReconciliation: PASS
outputIntegrity: PASS
consumerCompatibility: PASS
overall: PASS
verifiedAt: "2026-11-15T23:10:00Z"
~~~

Checksums here are placeholders; real systems compute actual checksums, protect receipts, and verify they come from a trusted verifier.

## 6. Manifest of a Result Version

~~~yaml
manifestVersion: "1"
snapshotId: "sales/R1"
logicalDataset: "sales-by-region"
status: SEALED
sourceManifestId: "orders-S71"
ruleDigest: "<canonical-rule-digest>"
referenceSnapshotId: "price-P42"
schemaVersion: "sales-region-v2"
numericPolicy: "BigDecimal-scale2-HALF_EVEN"
timezone: "UTC"
files:
  - path: "sales/R1/part-0000.jsonl"
    objectVersion: "immutable-revision-6"
    sha256: "<computed-digest-0>"
    expectedRows: 8
  - path: "sales/R1/part-0001.jsonl"
    objectVersion: "immutable-revision-3"
    sha256: "<computed-digest-1>"
    expectedRows: 6
expectedTotalRows: 14
validationReceiptId: "verify-sales-R1-v5"
publicationHistoryRef: "sales-publication-journal"
~~~

The **output manifest** describes the finalized version's contents; the **input/run manifest** explains which sources, rules, schemas, and references produced it. Link both so you can both roll back and audit results.

Before reactivating an old version, verify:

- Object versions/chunks and checksums still exist and are readable.
- Current reader schemas and APIs still support it.
- Tenant scope and permissions remain valid.
- Bound rules/reference snapshots have not been declared invalid for serving.
- Verification receipt remains accessible and meets current policies.
- Retention/grace periods prevent long-running reads from losing files.

## 7. Two State Axes: Artifact Readiness and Serving Selection

A typical lifecycle:

~~~text
PLANNED -> PROCESSING -> STAGED -> VALIDATING
                                   |
                       FAIL ------+------ PASS
                         |                 |
                      REJECTED          VERIFIED -> SEALED
                                           |
                                        INACTIVE
                                           |
                                        ACTIVE
                                           |
                                        INACTIVE
                                           |
                                      ACTIVE AGAIN
~~~

Separate:

1. **Artifact readiness:** `STAGED / VERIFIED / SEALED / REVOKED / DELETED`.
2. **Serving selection:** `ACTIVE / INACTIVE`, paired with activation generation.

This lets R1 sit **SEALED, INACTIVE**, then return to **ACTIVE** without rewriting bytes. R2 can be SEALED and previously ACTIVE, then marked **REVOKED_FOR_SERVING** and retained for investigation.

Never use a single `status=COMPLETED` field to simultaneously represent data written, checks passed, and active serving status.

## 8. Initial Publication Workflow Designed to Support Future Rollbacks

1. Create an immutable `snapshotId` and source/run metadata.
2. Write output to **isolated staging** with attempt ID; leave published files untouched.
3. Wait for all partitions/chunks and required side outputs.
4. Reconcile inputs, dedup, join cardinality, group totals, window finality, and schemas.
5. Seal manifest, checksums, and content objects; confirm readability.
6. Write verification receipt tied to an explicit validation policy.
7. Check schemas, permissions, reader compatibility, caches, and retention.
8. Read current pointer and generation.
9. Conditionally activate target only if current generation matches.
10. Persist audit/activation event durably.
11. Post-switch, verify readers fetch a complete single snapshot.
12. Retain the prior version under rollback retention rather than GCing right upon supersession.

**Never switch the pointer before sealing output.** Writing a manifest file does not mean all result files exist unless verified.

## 9. Controlled Rollback Runbook

1. **Scope:** identify affected dataset, tenant, report date, API namespace, or window.
2. **Block faulty publisher:** stop jobs from auto-promoting R2 again post-rollback.
3. **Read current pointer:** note active `snapshotId` and `generation`.
4. **Select target:** verified, complete, compatible, and still-eligible version.
5. **Preflight target:** object checksums, source manifest, verification receipt, staleness policy.
6. **Assess consumers:** API contracts, caches/CDNs, exports, downstream mirrors, external effects.
7. **Conditional switch:** `R2/g12` back to `R1/g13` via CAS/transaction.
8. **On conflict:** re-read current; never overwrite another concurrent publication decision.
9. **Verify live traffic:** response versions, figures, caches, and alerts post-switch.
10. **Record audit and incident:** before/after, approval, reason, scope, receipts.
11. **Remediate consumers of R2:** notify, amend, or restate per protocol.
12. **Fix-forward:** build R3 with fixed rules, verify, and publish later—never mutate R1.

Rolling back the pointer **does not delete downloaded R2 CSVs**, refund transactions, or rewind consumer offsets.

## 10. Atomic Conditional Pointer Switch and Preventing Lost Updates

~~~text
CURRENT = {version: R2, generation: 12}

Request A: rollback to R1, expectedGeneration=12
Request B: promote R3, expectedGeneration=12

Only one succeeds:
  if A wins -> CURRENT={R1,13}
  B must re-read and decide whether promoting R3 still applies
~~~

Why increment generation even when reverting to R1? Because of the **ABA** problem:

~~~text
R1/g7 -> R2/g8 -> R1/g9

Current version ID is R1 again,
yet it is not the same state observed at generation=7.
~~~

Checking only `versionId` without generation lets a stale request mistakenly overwrite a newer state.

### Pseudo SQL Using One Transaction

~~~sql
BEGIN TRANSACTION;

UPDATE published_dataset
SET snapshot_id = :target_id,
    generation = generation + 1
WHERE dataset_id = :dataset_id
  AND generation = :expected_generation
  AND snapshot_id = :expected_snapshot_id;

-- If updated rows != 1: ROLLBACK, return CONFLICT.
-- Before/during, verify target eligibility per
-- database transaction isolation / constraints.

INSERT INTO publication_audit(
  dataset_id, from_id, to_id, from_generation,
  to_generation, approval_id, reason
) VALUES (
  :dataset_id, :expected_snapshot_id, :target_id,
  :expected_generation, :expected_generation + 1,
  :approval_id, :reason
);

COMMIT;
~~~

This is **pseudo SQL**, not verbatim executable SQL across all engines. Affected-row checks, validation locks, foreign keys, MVCC, and isolation vary by DBMS. If `UPDATE` changes zero rows yet code commits a fake "rolled back" audit entry, history is corrupted.

**A transaction in DB A is atomic only inside DB A.** If audit notifications go to another service, use transactional outboxes, idempotent consumers, or durable reconcilers.

## 11. Implementation by Storage and Serving Layer

| Publication Target | How Rollback Works | Conditions to Verify |
|---|---|---|
| Object store + manifest | Current pointer/manifest targets immutable prefix | Conditional updates, ETag/versions, caching, retention |
| Relational DB | Active revision table + transactional audit | MVCC, isolation, row locks or optimistic concurrency |
| Lakehouse / table snapshots | Engine view/alias/snapshot references | Time-travel retention and schema evolution |
| Search index | Flip index alias v2 back to v1 | True atomic alias ops, index lifecycle |
| HTTP/API | Readers use published revision ID | ETags, cache keys, request consistency |
| Dashboard / materialized view | Select dataset version/commit ID | Reader refresh, historical exports |
| Append-only event sink | Emit revision/retraction/compensation | Pointers do not unsend emitted events |
| Multi-region serving | Conditional switches and propagation protocol | Replication lag, split-brain, consistency |

### Object Store: Never Assume Directory Rename Is Atomic

Some object stores do not support atomic directory renames. A viable pattern is **writing all objects under immutable versioned prefixes**, finalizing the manifest, and updating a **small pointer object** using `If-Match`/ETag or equivalent **when truly supported by the provider**.

Before relying on it:

- Verify pointer conditional updates block concurrent overwrites.
- Verify readers get consistent pointer/manifest reads.
- Never assume all regions, replicas, and CDNs see updates simultaneously.
- Configure pointer caching and immutable artifact caching separately.
- Keep R1/R2 objects long enough for pinning requests.
- Manage object versioning/GC without relying on ambiguous directory listings.

### Database: Transactions Cover Only State Inside That DB

In an MVCC transactional DB, keep `published_dataset` holding `active_snapshot_id` and `generation` alongside audit rows in **one transaction**. However, if data files sit in object storage, the DB transaction **cannot roll back file uploads**. Seal outputs first, verify read-after-publish, and keep artifacts immutable.

### Multi-Region: Rollback May Not Appear Simultaneously Everywhere

If region A switched the pointer to R1 while region B's replica/cache still holds R2, two users see different versions. Specify the guarantee:

- **Eventual consistency:** accept a bounded transition lag; include version in responses.
- **Strong/linearizable publication:** serve via a single consistent decision point or protocol.
- **Fail-closed:** for severe-risk rollbacks, halt unverified regions temporarily.
- **Regional pinning:** requests in a region read only artifacts verified available in that region.

Never claim *instant global rollback* if regions update pointers asynchronously.

## 12. Readers Must Pin One Version Throughout a Request

A request making two reads:

~~~text
Request Q:
  Query #1: header from sales/current -> R2
  Operator rolls back current R2 -> R1
  Query #2: totals from sales/current -> R1

Response Q = R2 header + R1 totals
~~~

This is a **mixed-version read**. Readers should:

1. Read `current` **once** at request start, getting `snapshotId` and `generation`.
2. Pin `snapshotId` across all queries/files or use equivalent snapshot isolation.
3. Return version/generation in response metadata for post-incident tracing.
4. Include version in cache keys so R2 headers never cache alongside R1 totals.
5. Never delete artifacts while older requests still read them; use retention/grace periods or reader leases.
6. If callers demand strict freshness or monotonic reads, add session tokens/semantic contracts.

Example response:

~~~text
GET /reports/sales/current

200 OK
X-Dataset-Version: sales/R1
X-Publication-Generation: 13
ETag: "representation-specific-validator"

{
  "version": "sales/R1",
  "generation": 13,
  "totals": {"VN": "200.00", "SG": "120.00"}
}
~~~

`ETag` must match the actual HTTP representation; never blindly copy internal file digests if the API formats or augments metadata.

**A reader** already pinning R2 may finish reading R2 right after rollback while new requests read R1. If R2 must stop immediately for security/compliance, add an explicit revoke/deny gate on the read path; flipping the pointer alone does not abort in-flight requests.

## 13. Java 17: Simulating Publication Pointers and Controlled Rollback

Standalone example illustrating:

- Two **immutable logical snapshots** computed from grouped results.
- Each snapshot carries a **SHA-256 content digest** over fixed fields and key-sorted totals.
- `VerificationReceipt` models verification evidence; the registry rejects unverified targets.
- An `AtomicReference` holds **pointer, generation, and activation history** together in one immutable state object.
- Publishing R1 -> R2 then rolling back R2 -> R1 preserves both R1 and R2.
- A stale request with expected generation=2 is rejected once current reaches generation=3.

**Scope limitation:** this is a **single-JVM** simulation lacking durable storage, receipt cryptographic signatures, cross-process transactions, brokers, or multi-node fencing. `AtomicReference` does not provide distributed atomic publication.

Save as `VerifiedPublicationRollbackDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicReference;

public final class VerifiedPublicationRollbackDemo {

    record Snapshot(
            String id,
            String sourceManifestId,
            String ruleVersion,
            Map<String, BigDecimal> totals,
            String sha256) {
        Snapshot {
            Objects.requireNonNull(id);
            Objects.requireNonNull(sourceManifestId);
            Objects.requireNonNull(ruleVersion);
            Objects.requireNonNull(totals);
            Objects.requireNonNull(sha256);
            if (id.isBlank() || sourceManifestId.isBlank()
                    || ruleVersion.isBlank()) {
                throw new IllegalArgumentException("Missing metadata");
            }
            totals = Map.copyOf(totals);
        }
    }

    // Simulates a receipt produced by a trusted verifier.
    record Receipt(
            String snapshotId,
            String expectedDigest,
            boolean inputComplete,
            boolean reconciled,
            boolean eligibleForServing) {}

    record Activation(
            long generation,
            String fromSnapshotId,
            String toSnapshotId,
            String reason) {}

    record State(
            String activeSnapshotId,
            long generation,
            List<Activation> history) {
        State {
            history = List.copyOf(history);
        }
    }

    static void appendText(MessageDigest md, String text) {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        md.update(ByteBuffer.allocate(4)
                .putInt(bytes.length).array());
        md.update(bytes);
    }

    static String digest(
            String id, String source, String rule,
            Map<String, BigDecimal> totals) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            appendText(md, "SNAPSHOT-V1");
            appendText(md, id);
            appendText(md, source);
            appendText(md, rule);
            new TreeMap<>(totals).forEach((region, amount) -> {
                appendText(md, region);
                appendText(md, amount.toPlainString());
            });
            return HexFormat.of().formatHex(md.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    static Snapshot create(
            String id, String source, String rule,
            Map<String, BigDecimal> amounts) {
        Map<String, BigDecimal> normalized = new TreeMap<>();
        amounts.forEach((region, amount) -> {
            if (region == null || region.isBlank()
                    || amount == null || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid total");
            }
            normalized.put(region,
                    amount.setScale(2, RoundingMode.UNNECESSARY));
        });
        return new Snapshot(
                id, source, rule, normalized,
                digest(id, source, rule, normalized));
    }

    static final class PublicationRegistry {
        private final Map<String, Snapshot> snapshots;
        private final Map<String, Receipt> receipts;
        private final AtomicReference<State> state =
                new AtomicReference<>(new State("NONE", 0L, List.of()));

        PublicationRegistry(
                List<Snapshot> snapshotList,
                List<Receipt> receiptList) {
            Map<String, Snapshot> byId = new HashMap<>();
            for (Snapshot s : snapshotList) {
                if (byId.putIfAbsent(s.id(), s) != null) {
                    throw new IllegalArgumentException("Duplicate ID");
                }
            }
            Map<String, Receipt> byReceiptId = new HashMap<>();
            for (Receipt r : receiptList) {
                if (byReceiptId.putIfAbsent(r.snapshotId(), r) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate receipt");
                }
            }
            this.snapshots = Map.copyOf(byId);
            this.receipts = Map.copyOf(byReceiptId);
        }

        State readState() {
            return state.get();
        }

        Snapshot readPinnedSnapshot(State observed) {
            return snapshots.get(observed.activeSnapshotId());
        }

        boolean stillRetains(String id) {
            return snapshots.containsKey(id);
        }

        State activate(
                String targetId, long expectedGeneration,
                String reason) {
            if (reason == null || reason.isBlank()) {
                throw new IllegalArgumentException("Missing reason");
            }

            Snapshot target = snapshots.get(targetId);
            Receipt receipt = receipts.get(targetId);
            if (target == null || receipt == null
                    || !receipt.inputComplete()
                    || !receipt.reconciled()
                    || !receipt.eligibleForServing()
                    || !Objects.equals(
                            receipt.expectedDigest(), target.sha256())
                    || !Objects.equals(
                            target.sha256(),
                            digest(target.id(),
                                   target.sourceManifestId(),
                                   target.ruleVersion(),
                                   target.totals()))) {
                throw new IllegalStateException(
                        "Target has no valid verification: " + targetId);
            }

            for (;;) {
                State before = state.get();
                if (before.generation() != expectedGeneration) {
                    throw new ConcurrentModificationException(
                            "Stale publication generation");
                }

                List<Activation> audit =
                        new ArrayList<>(before.history());
                audit.add(new Activation(
                        before.generation() + 1,
                        before.activeSnapshotId(),
                        targetId, reason));
                State after = new State(
                        targetId,
                        before.generation() + 1,
                        audit);

                if (state.compareAndSet(before, after)) {
                    return after;
                }
                // Concurrent update occurred: re-read;
                // proceed only if expected generation still matches.
            }
        }
    }

    public static void main(String[] args) {
        Snapshot r1 = create(
                "R1", "orders-S71", "sales-rule-v1",
                Map.of(
                        "VN", new BigDecimal("200.00"),
                        "SG", new BigDecimal("120.00")));
        Snapshot r2 = create(
                "R2", "orders-S72", "sales-rule-v2",
                Map.of(
                        "VN", new BigDecimal("200.00"),
                        "SG", new BigDecimal("240.00")));

        Receipt check1 =
                new Receipt("R1", r1.sha256(), true, true, true);
        Receipt check2 =
                new Receipt("R2", r2.sha256(), true, true, true);

        PublicationRegistry registry =
                new PublicationRegistry(
                        List.of(r1, r2), List.of(check1, check2));

        State first = registry.activate("R1", 0L, "initial");
        State second = registry.activate(
                "R2", first.generation(), "release-v2");
        State rollback = registry.activate(
                "R1", second.generation(), "incident-rollback");

        State readerPinned = registry.readState();
        Snapshot serving = registry.readPinnedSnapshot(readerPinned);

        boolean staleRejected = false;
        try {
            registry.activate("R2", 2L, "stale-request");
        } catch (ConcurrentModificationException expected) {
            staleRejected = true;
        }

        System.out.println(
                "GENERATIONS=" + first.generation()
                + "," + second.generation()
                + "," + rollback.generation());
        System.out.println(
                "ACTIVE=" + readerPinned.activeSnapshotId()
                + " totals=" + new TreeMap<>(serving.totals()));
        System.out.println(
                "HISTORY_SIZE=" + readerPinned.history().size());
        System.out.println("STALE_REJECTED=" + staleRejected);
        System.out.println(
                "R2_RETAINED=" + registry.stillRetains("R2"));
    }
}
~~~

Output:

~~~text
GENERATIONS=1,2,3
ACTIVE=R1 totals={SG=120.00, VN=200.00}
HISTORY_SIZE=3
STALE_REJECTED=true
R2_RETAINED=true
~~~

### Key Points of the Design

1. `create` normalizes money to scale 2 and hashes in **sorted region order**, never relying on `HashMap` iteration order.
2. `Snapshot` stores an immutable map copy. `Map.copyOf` does not guarantee iteration order, so display/printing sorts with `TreeMap`.
3. `Receipt` simulates verification from a verifier. Real systems **must not trust `true` passed by callers**: verify source, policy, and receipt signatures/authority.
4. `AtomicReference<State>` bundles **pointer + history in one immutable state**, making pointer switch and audit append one CAS in the demo.
5. `expectedGeneration` detects stale requests. A request losing CAS **never** overwrites a newer decision.
6. Readers fetch `State` once and resolve the fixed snapshot ID without re-querying current mid-read.
7. R2 stays retained for analysis. Rollback **never deletes R2** or recalls past reads of R2.
8. To block R2 post-incident, add a **dynamic eligibility/revocation registry** checked before activation. The sample only uses static initial receipts.
9. All state vanishes on JVM exit. Production needs durable transactional pointers, object/table history, audits, and authorization.
10. Code omits external side effects, streaming state, source checkpoints, and multi-region consistency; those are companion problems designed alongside publication.

## 14. Batch: Rolling Back a Multi-Partition Aggregate Result

Suppose a batch job has 4 input chunks and 2 output partitions:

~~~text
Immutable source manifest M-71:
  C0, C1, C2, C3

Task results:
  C0 -> partial P0
  C1 -> partial P1
  C2 -> partial P2
  C3 -> partial P3

Merge / global validation
  -> result snapshot R2: out-0000, out-0001
  -> validate + seal
  -> activate pointer
~~~

If C2 failed yet the coordinator published R2 from C0/C1/C3, R2 **lacks full input**. Rolling back to R1 quickly restores the dashboard, though root cause must still be fixed before emitting R3.

### Safe Batch Publication Process

1. Source manifest pins the snapshot's chunk/range set.
2. Task outputs write under `runId/chunkId/attemptId` namespaces.
3. Before merging, each chunk must have strictly **one committed logical partial**; retries never double-sum old and new attempts.
4. Global aggregation follows contract—e.g., `BigDecimal` sums; merge `sum + count` for averages rather than averaging local averages.
5. Verify groups, counts, duplicate identities, input/output digests, and quarantine branches.
6. Write the final output version separately and **seal the manifest** only once all files exist.
7. Only then allow `current` to switch to the new version.
8. Keep prior versions under rollback retention.

### Can You Roll Back Just One Output Partition?

Usually **you cannot** revert only `out-0001` to R1's file if R2's schema/rules or other parts are incompatible. When an output version represents **one logical dataset**, rolling the whole pointer back to **one consistent snapshot** is far easier to prove right.

Per-partition or per-tenant rollback is valid only when the contract explicitly decomposes the dataset into independently publishable units using a **manifest version-vector** or scoped targets. If joins/grouping are global, reverting a single slice mixes old and new rules in one report.

## 15. Streaming: Rolling Back Published Results vs. Restoring Processing Checkpoints

In streaming, progress typically comprises:

~~~text
Source:
  P0 nextOffset = 1700
  P1 nextOffset = 1400

Processing state:
  keyed state snapshot K-58
  window state checkpoint W-58
  watermark/timers checkpoint T-58

Serving:
  published result revision R2, generation=12
~~~

When R2 turns out wrong and the pointer reverts to R1/g13:

- **Source offsets do not automatically rewind** to an older checkpoint.
- The stream processor may still hold buggy rules or bad reference data.
- The running job might **automatically publish R3** and overwrite the rollback unless publisher coordination stops it.
- A window may have already emitted corrections from R2 while post-rollback readers see only R1.
- Downstream consumers that consumed R2's changelog do not automatically know the pointer switched.

### Three Recovery Strategies to Separate

| Goal | Strategy | Conditions |
|---|---|---|
| Instant **serving** recovery | Switch current pointer back to R1 | R1 valid; versioned snapshot API |
| Restore **processing state** | Restore checkpoint/savepoint with matching source offsets | Checkpoint retained; idempotent sink/output replays |
| Fix **historical results** | Replay/backfill and publish R3/correction revision | Immutable inputs, rule/ref versions, reconciliation |

Never follow "output rollback" by arbitrarily **resetting consumer offsets** to recompute: non-idempotent sinks double-count, expired log retention breaks replay, and mismatched state/offsets corrupt results.

### Pausing the Publisher During an Incident

Workflows can enforce a **publication gate** per dataset/epoch, letting compute continue without **promoting** new versions. Specify who can reopen the gate, which versions remain eligible, and how to handle results computed during the pause.

## 16. Windowed Aggregates: Reverting to an Old Snapshot Can Regress Valid Late Data

Window `[10:00,10:05)` published:

~~~text
W1 rev1: 100 (provisional)
W1 rev2: 120 (valid late event)
W1 rev3: 150 (valid correction)
~~~

If rev3 is wrong due to a bad join, reverting straight to rev1 drops **rev2's valid late event**. When the goal is the *correct final result*, rollback must pick a verified revision **while** checking completeness under event-time/window policies.

### Window State to Preserve

- Group key and window ID with `[start,end)` bounds.
- Event time and business timezone, not rollback wall-clock time.
- Source offset vector, watermarks/allowed lateness, and finality state.
- Dedup state, current contributions, and revisions.
- Reference as-of/history snapshot; which groups corrections affected.
- Whether provisional/final or adjusted revisions published.
- Read rules: do consumers want historical as-of or current versions?

If the older version acts solely as a **safety fallback**, serve it tagged `STALE_FALLBACK` noting it may lack valid updates—never disguise it as a fresh final version.

### Append-Only Changelogs Cannot Roll Back with a Pointer Alone

If downstream already received:

~~~text
+100 for W1
+20 for W1
+30 for W1
~~~

it likely holds total 150. Switching a website pointer back to W1 rev2=120 does not send `-30` downstream. You must emit a versioned **retraction/upsert correction** or force downstream to resync from a designated snapshot.

## 17. Incremental Processing: Rollback Limits of a Materialized View

An incrementally updated materialized view can be written:

~~~text
R1 = aggregate(E1..E100)
R2 = R1 + delta(E101..E110)
R3 = R2 + delta(E111..E120)
~~~

If E105's delta was miscomputed, both R2 and R3 are tainted. Reverting the pointer to R1 serves an older snapshot yet **does not cure the state underlying R3**.

Options:

- **Freeze serving at R1:** short-term, explicitly flagging staleness.
- **Replay from a safe checkpoint:** restore state/offsets and reprocess deltas under proper versions.
- **Rebuild snapshot:** recompute from immutable inputs + fixed rules.
- **Apply inverse/retraction:** if a current-contribution ledger exists and the operator supports inversion, retract the bad contribution and add the right one.

### Not Every Aggregate Has an Inverse

- Sum/count can adjust via deltas with event identities and idempotency.
- Average needs `sum + count`, never subtracting a naive "old average".
- Min/max on extreme-value retraction requires finding the next extremum.
- Exact distinct needs value/refcount state, not just a scalar distinct count.
- Median/top-K/session merges usually require state structures or recomputation.
- 1–N joins require cardinality control; one correction can impact multiple output rows.

**Choose rollback granularity based on the output unit and state rebuildability.** Having a version pointer does not make every incremental mutation invertible.

## 18. Concurrency: Preventing Stale Publishers from Re-Activating Unsafe Versions

A classic incident loop:

~~~text
09:00 Job A starts building R2
09:05 Operator spots R2 bug, rolls back R2 -> R1
09:06 Job A finishes/calls back late and promotes R2 again
~~~

Generation CAS alone **is insufficient if a publisher can simply re-read the new generation and re-promote R2**. Enforce incident-driven **publication eligibility / quarantine / gates**:

1. Mark R2 `REVOKED_FOR_SERVING` or block the buggy rule/code version.
2. Close the relevant auto-publisher gate, or bump the fencing epoch.
3. Every publisher checks eligibility at the **same commit boundary** before activation.
4. Approvals carry expirations and narrow scopes; forbid stale tokens post-incident.
5. Once R3 is verified, reopen the gate with an audited action.

### ABA and Fencing

Version ID can return to R1 while generation keeps climbing. A worker holding `expectedGeneration=12` must be rejected at g13, even if current points to the exact target ID that worker saw earlier. When workers hold **publication epochs/leases**, commits must also check the epoch to fence stale publishers.

### Rollback Racing Against Publication

If rollback A and R3 publish B run concurrently, relying on "latest wall-clock wins" is unsafe. Define:

- Conflict detection via CAS.
- Priority authority while an incident is open.
- Gate/quarantine state and approval authority.
- Retrying after a conflict is a **new business decision**, not a blind write-until-you-win loop.

## 19. Rollback Scope: Whole Dataset, Tenant, Date, or Window?

Rolling the entire `sales` table back to last month hides valid recent data for unaffected tenants. Size your **publication unit** carefully:

| Rollback Scope | Typical Use | Risk |
|---|---|---|
| Whole dataset | Overall snapshot report | Valid recent data hidden alongside bad slice |
| By report date | Per-day revenue reports | Cross-day joins/corrections may have dependencies |
| By tenant | Multi-tenant reporting | Scope identity/ACLs, cross-tenant aggregates |
| By region | Materialized regional totals | Company-wide total may mix versions |
| By window | Streaming window outputs | Late-event state and watermarks |
| By partition/chunk | Independent batch partitions | One logical result may span partitions |
| By result key | Document/group upserts | Needs contribution ledger and conditional revisions |

A **version vector** can represent:

~~~text
sales/current:
  tenant=T1, date=D -> snapshot R1
  tenant=T2, date=D -> snapshot R2
  tenant=T1, date=D+1 -> snapshot R4
~~~

Yet when an API query **aggregates across tenants/dates/regions**, define a consistent snapshot for the whole query instead of summing arbitrary independent versions. Use a higher-level **release manifest** pinning the vector and a single pointer to that manifest.

### Decomposing Scope by Business Invariants

If discount pricing depends on **company-wide total revenue**, tenant T1's numbers depend on T2; rolling back only T1 violates the invariant. When tenants are strictly isolated, per-tenant rollback shrinks blast radius. **Prove the dependency graph** rather than picking granularity by directory layout.

## 20. What If Downstream Consumers Already Saw the Wrong Version?

Suppose:

~~~text
R2 was already:
  - displayed on dashboards for 5 minutes
  - downloaded as CSV by API clients
  - ingested into a data warehouse driving secondary reports
  - used by a system sending customer notices

Operator rolls back current -> R1
~~~

Flipping the pointer **does not recall** already-propagated data. Give downstream a protocol to recognize revoked versions:

- **Versioned APIs/events:** pass `datasetId, snapshotId, publicationGeneration`.
- **Publication/revocation events:** emit `R2 revoked` and `R1 reactivated` in reliable order.
- **Idempotent consumers:** stable snapshot/version keys preventing double-counting on re-ingest.
- **Resync endpoints:** downstream can re-pull the target snapshot and reconcile counts/checksums.
- **Acknowledgments/observability:** know which consumers ingested the correction and which have not.
- **Audit exports:** previously issued CSVs/PDFs may need corrected-report notices—never claim they disappeared automatically.

### At-Least-Once Notifications

Publication events can duplicate or arrive out of order. Use `generation`/`eventId` so consumers drop duplicates and detect stale events. When strict ordering is needed, use an event log/transactional outbox and guard rules so stale notices never regress current state.

### Do Not Confuse API Rollback with Business Corrections

A payment system that already settled amounts based on R2 cannot "flip a pointer" to refund money. Execute separate policy-driven compensations or adjustment transactions. External effects may be irreversible or reversible only via new business events.

## 21. Caches, CDNs, and Pinned Data

A storage alias can roll back in milliseconds while caches still return R2:

~~~text
Backend pointer -> R1/g13
CDN /reports/current cache -> R2/g12 (10-minute TTL)
Client local cache -> R2 (unrefreshed)
~~~

Separate in your design:

- **Mutable current pointer:** short TTL, conditional refresh, or reliable invalidation.
- **Immutable version content:** cache aggressively by `snapshotId/digest` since it never mutates.
- **Reader/session pins:** in-flight requests on R2 finish cleanly without mixing R1.
- **Emergency revocation:** for hazardous/leaked versions, enforce a deny/gate on the read path rather than waiting on TTLs.
- **Offline browser/mobile:** cannot force offline clients to instantly purge R2; provide version metadata and refresh/notice policies.

### Post-Switch Verification

Probe multiple layers: pointer store, API response headers, CDN edges, regional replicas, sampled client versions, dashboard refreshes, and downstream ACKs. A probe hitting the DB directly and seeing R1 **is not enough** to declare all users see the rollback.

## 22. Limits: Rollbacks Cannot Undo Already-Emitted Side Effects

A batch report run might simultaneously trigger:

~~~text
Report published R2
  -> send invoices
  -> compute loyalty points
  -> notify partner API
  -> trigger an external transfer
~~~

If R2 is wrong, flipping the report pointer to R1 **does not** undo those actions. Separate:

| Action | Behavior on Rollback |
|---|---|
| Read-only dashboard/query | Switch readers to verified snapshot |
| Idempotent upsert view | Upsert/revision or rebuild by version |
| Append-only event | Emit versioned correction/retraction |
| Sent email/webhook | Send correction notice if needed; received bytes cannot be unsent |
| Financial/invoice action | Reconcile and compensate per business rules |
| External API with idempotency key | Check scope, retention, and receipts before recalling |

### Separate Two Publication Paths

An architecture can separate:

1. **Publish analytical snapshots** reversible via pointers.
2. **Execute business side effects** gated by approvals, outboxes, idempotency keys, and compensation workflows.

When side effects depend on reports, log `triggeredBySnapshotId` so post-incident recovery identifies impacted effects needing correction. Never rerun a report job with all external integrations enabled solely to regenerate a clean CSV.

## 23. Schema Evolution and Serving an Older Result Version

Rolling back R2 -> R1 can **revert data to an older schema**:

~~~text
R1 schema:
  region: string
  revenue: decimal(18,2)

R2 schema:
  region: string
  revenue: decimal(18,2)
  currency: string   (new required field for API v2)
~~~

If the live API now requires `currency` in every response, R1 lacks that field. Readers may fail parsing or silently inject wrong defaults.

### Design Approaches

| Approach | Requirement |
|---|---|
| **Backward-compatible schemas** | Newer readers parse R1 through a verified adapter |
| **Canonical serving schema** | Each snapshot transforms into a stable schema via versioned converters |
| **Multi-version readers** | API supports both v1 and v2, returning version in responses |
| **Bundle rollback of API + snapshot** | Release bundle with coordinated atomic/controlled cutover |
| **No direct rollback** | Recompute a compatible snapshot or enter safe-mode if R1 cannot satisfy current contracts |

Never assume v2 schemas automatically read v1 data. Test nullability/defaults, renamed fields, decimal units, enums, timezones, arithmetic, and composite keys.

### Compatibility Matrix

~~~text
                   Consumer C1  Consumer C2  Consumer C3
Snapshot R1            PASS         PASS         FAIL
Snapshot R2            PASS         PASS         PASS
Snapshot R3            PASS         PASS         PASS

Rollback R2 -> R1 is viable only if:
  - C3 rolls back or gets a compatible adapter, or
  - C3 is outside serving scope, or
  - another valid target exists.
~~~

**Verified against its original publication-day schema** does not prove **still compatible with current consumers**. Test rollback compatibility inside deployment/contract pipelines rather than discovering breaks during an incident.

## 24. Retention, Access Control, and Long-Term Immutability

Deleting R1 immediately when R2 publishes leaves nothing to roll back to during an incident. Conversely, keeping every snapshot forever is rarely legal or cost-effective.

Design retention around:

- **Rollback window:** how many days/versions must remain revertible?
- **Audit/reporting obligations:** must we explain what served at historical timestamps?
- **Storage quotas:** bytes per snapshot, deduplication/compression?
- **Active readers:** in-flight requests/sessions/downstream jobs pinning older versions?
- **Legal retention/deletion:** personal data subject to mandatory erasure or restricted serving?
- **Encryption and key availability:** keeping ciphertext after deleting decryption keys still prevents rollback.
- **Schema/code adapters:** do converters for old formats still exist?
- **Reference/input manifests:** keeping outputs while deleting provenance breaks audits/recomputes.

### GC and Rollback Eligibility

A lifecycle flow:

~~~text
R1 SEALED, ACTIVE
   -> R2 ACTIVE / R1 ROLLBACK_CANDIDATE
   -> after rollback window: R1 RETENTION_ELIGIBLE
   -> no reader leases, no audit hold, no legal hold
   -> artifact deletion approved
   -> R1 unavailable for future rollback
~~~

Never delete R1 solely because `current != R1`. Before purging, verify **zero active pointers/versioned clients** reference R1 and no holds remain.

### Once Legally Deleted, Never Claim Rollback Is Available

If an old snapshot was deleted for privacy/security compliance, never keep unauthorized shadow copies to "preserve a fallback". Return `ROLLBACK_TARGET_UNAVAILABLE` with clear cause, and fall back to recomputing over permitted data or an approved safe mode.

### Signing and Protecting Provenance

Digests detect content tampering while originals exist; they do not prove who created or approved a version. Where tamper-resistance is required, protect verification receipts and publication journals with strict write ACLs, append-only logs, or digital signatures per policy.

**Never place secrets, tokens, or raw PII in public manifests or API headers.** Metadata can be sensitive too; classify and restrict access.

## 25. Crash Matrix: What Can Fail at Publication Boundaries?

| Failure Point | Consequence If Poorly Designed | Control |
|---|---|---|
| R2 uploaded only 7/10 files | Readers read incomplete output | Stage -> seal -> verify -> activate |
| Manifest exists yet content overwritten | Rollback serves altered bytes | Immutable object versions + digests |
| Verification fails yet pointer switches | Serves untrusted data | Mandatory activation gate and receipts |
| Two competing publishers | Lost updates | CAS expected generation, conflict responses |
| Rollback and auto-publisher race | R2 re-emerges | Quarantine/gate/fencing |
| Pointer updates, audit drops | Unexplainable history | Transactions/outboxes/reconciliation |
| Audit writes, pointer fails | Phantom rollback in audit | Shared transaction or `REQUESTED`/`COMMITTED` states |
| Switch R2 -> R1 yet caches hold R2 | Some clients still see bad data | Invalidation / versioned responses / fail-closed |
| Replica lacks R1 | Region errors post-rollback | Preflight replication/availability checks |
| Reader reads pointer twice | Response mixes R1 and R2 | Pin snapshot per request |
| Delete R1 mid-read | 404 / partial reads | Grace periods / reader leases |
| R1 schema incompatible | Reader crashes or misparses | Contract tests / adapters / version bundles |
| R1 too stale | Valid numbers violate freshness SLA | Staleness policy and warnings |
| Rollback data while buggy stream runs | Job emits bad versions again | Pause publisher / restore state / fix-forward |
| Source checkpoints reset recklessly | Duplicate replays or lost events | Decouple publication rollback from source replay |
| R2 already emitted downstream events | Downstream retains bad state | Revocation/correction events, resync |
| External side effects fired | Payments/emails cannot revert via pointer | Compensation/idempotency workflows |
| Storage retention expired | Target missing | Archive / rollback budgets or report unavailable |
| Operator reuses stale approval | Rollback targets wrong state | Generation + approval TTL + RBAC |
| Manifest/current pointer edited manually | Broken audit and provenance | Immutable ACLs, conditional writes, alerts |

### Proper State Tracking on Failure

Rollback states can follow:

~~~text
REQUESTED
  -> PREFLIGHT_PASSED
  -> SWITCH_COMMITTED
  -> READERS_VERIFIED
  -> DOWNSTREAM_NOTIFIED
  -> CLOSED

or:
  -> BLOCKED_TARGET_INVALID
  -> CONFLICT_REEVALUATE
  -> SWITCH_FAILED
  -> PARTIALLY_PROPAGATED
  -> VERIFICATION_FAILED
~~~

Never mark rollback `SUCCESS` just because a command returned HTTP 200 if the pointer did not change or readers still serve R2. Define **completion** explicitly, separating switch-committed from propagation-verified.

## 26. Operational Observability and Rollback SLOs

Per-dataset/scope metrics with bounded cardinality:

| Metric | Question |
|---|---|
| `published_generation` | Which generation is currently serving? |
| `published_snapshot_age_seconds` | How old is the served result? |
| `published_snapshot_validation_age_seconds` | How long since last verification? |
| `publication_activation_total{outcome}` | Activations succeeded, conflicted, or invalid? |
| `publication_rollback_total{outcome}` | Rollback frequency and outcomes? |
| `publication_candidate_valid_total` | How many targets remain eligible? |
| `publication_pointer_conflicts_total` | Races/lost updates detected? |
| `publication_manifest_integrity_failures_total` | Missing or checksum-corrupted snapshots? |
| `publication_audit_reconciliation_failures_total` | Pointer and audit out of sync? |
| `publication_reader_version_mismatch_total` | Requests reading mixed versions? |
| `publication_reader_snapshot_missing_total` | Readers hitting 404/unreadable targets? |
| `publication_cache_stale_reads_total` | Caches still serving revoked versions? |
| `publication_replica_lag_seconds` | Which regions lag updates? |
| `publication_rollback_preflight_seconds` | Time spent verifying rollback target? |
| `publication_rollback_switch_seconds` | Pointer swap duration? |
| `publication_rollback_propagation_seconds` | Time until readers switch to safe target? |
| `publication_downstream_ack_backlog` | Downstream awaiting corrections? |
| `publication_retained_verified_versions` | How many rollback candidates remain? |
| `publication_retention_deadline_seconds` | Is a needed rollback candidate nearing expiry? |
| `publication_schema_compatibility_failures_total` | Rollback target unusable by readers? |
| `publication_business_reconciliation_mismatches_total` | Post-rollback totals/groups/counts off? |

Never attach unbounded `eventId`, `customerId`, or `snapshotId` values as metric labels. Keep snapshot IDs in access-controlled audits/events/logs while aggregating metrics by logical dataset, class, and stage.

### Sample SLOs to Tailor per System

- **Serving rollback RTO:** from decision effective time until a defined share of readers serve the safe target.
- **Integrity:** zero requests mixing data from two snapshots inside one consistency-bound representation.
- **Availability:** zero missing object/chunk errors for readers post-activation.
- **Auditability:** 100% of activations logged with generation, actor, reason, and receipt.
- **Reversibility horizon:** at least one verified, compatible fallback target retained across the committed window.
- **Downstream propagation:** mandatory consumers receive revisions/corrections within defined bounds.

**Never declare concrete SLO numbers as production commitments before measuring**; start with target baselines and refine from load, caches, multi-region behavior, and business needs.

## 27. Publication Rollback Test Matrix

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Initial R1 publish | Verified target, current NONE/g0 | R1/g1 ACTIVE |
| Promote R2 | R2 complete and verified | R2/g2 ACTIVE |
| Roll back to R1 | Current R2/g2, R1 eligible | R1/g3 ACTIVE, R2 retained |
| Stale request | Expected generation g2 after g3 | Conflict, no overwrite |
| Nonexistent target | Snapshot R9 | Rejected |
| Unsealed target | R3 missing one chunk | Not activated |
| Fake/failed receipt | R4 has untrusted verified flag | Gate rejects |
| Checksum mismatch | One R1 file mutated | Refuses rollback to R1 |
| Revoked snapshot | Bug found in R1 | Rejected even though once verified |
| Purged by retention | R1 objects deleted | Rollback unavailable |
| Schema mismatch | R1 lacks reader-required field | Preflight fails or verified adapter used |
| Freshness violation | R1 too stale for SLA | Reject or warn safe-fallback per policy |
| Concurrent publishers | A and B both pass expected g2 | Only one activation wins |
| ABA | R1/g1 -> R2/g2 -> R1/g3 | Request expecting g1 rejected |
| Crash before CAS | R2 staged yet unswitched | Current stays R1 |
| Crash after CAS | Pointer switched, process died | Durable journal stays consistent |
| Audit failure | Pointer committed yet notify failed | Outbox/reconciliation resolves |
| Read during switch | Q starts reading pre-rollback | Q finishes on pinned snapshot, no mixing |
| Stale CDN cache | Edge still holds R2 post-rollback | Purge/revocation policy and metrics catch |
| Multi-region lag | Region B lacks R1 yet | Preflight/propagation wait or fail-closed |
| Reader pinning R2 | GC scheduled to delete R2 | Grace/leases preserve until safe |
| Hot correction race | Stream tries re-promoting R2 post-revoke | Gate/fencing blocks |
| Checkpoint untouched | Only report serving rolled back | Source offsets unchanged |
| Checkpoint restore needed | Recompute R3 after state bug | Idempotent replay with clean state |
| Valid late event | R2 held window update | R1 fallback flagged stale with correction plan |
| Grouped aggregate | Source chunks missing partition | Validation rejects incomplete R2 |
| Join row duplication | Overlapping reference valid times | Reconciliation detects / rolls back to R1 |
| Cross-tenant isolation | Tenant A's R1, tenant B reader | Unauthorized scope blocked |
| Partial rollback | Revert only SG to R1 | Never mix global results if contract forbids |
| Report export | R2 CSV already downloaded | Never claim recalled; run correction notice |
| Downstream changelog | Consumer applied R2's +30 | Emit retraction/upsert or resync |
| External payment | R2 triggered payout | Never undo/re-fire via pointer alone |
| Concurrent sessions | Readers observe g2 or g3 | Each request consistent and version-tagged |
| Valid empty snapshot | R1 is a verified empty report | Never confuse empty with missing data |
| Zero valid candidates | R1 also revoked | Never fake successful rollback |
| Valid target restored | R1/g3 serving | Totals and schemas match receipt |
| Java demo | R1 -> R2 -> R1 | Generations 1,2,3; stale rejected |

### Property / Invariant Tests

~~~text
For every committed activation A:
    A.generation = previous.generation + 1
    A.targetSnapshot is immutable and eligible
    A.targetSnapshot verification receipt is valid
    pointer and audit have the same committed decision

For every API response Q:
    all rows/chunks in Q belong to Q.snapshotId
    Q.snapshotId was retained for the duration of Q

For every logical report:
    count/aggregate of selected snapshot
        = validated snapshot result under pinned contract
~~~

Test under concurrent writers, random process crashes, delayed cache refreshes, object deletions, and dependency failures. Testing a single pointer swap in an empty test harness **never proves** safe production rollbacks.

## 28. Incident Rollback Runbook

### Phase A — Detection and Containment

1. Confirm alerts/reconciliations showing the current version is faulty; capture evidence.
2. Identify **logical dataset, scope, current snapshot, and generation**.
3. Halt auto-publishers/pipelines that could re-publish the bad version; set incident/publish gate.
4. Preserve suspect artifacts and audits; never delete them to "patch fast".
5. Inventory consumers, exports, caches, and side effects that may have consumed bad data.

### Phase B — Select a Verified Target

6. List eligible rollback candidates.
7. Pick target by verification receipt, source completeness, checksums, schema, permissions, freshness, and retention.
8. Verify target on a staging/read-only endpoint, reconciling group totals and schema contracts.
9. Confirm artifacts exist across all required serving regions.
10. Obtain approval/incident ID per policy; note expected generation.

### Phase C — Execute Switch

11. Conditionally switch pointer/alias inside an audited atomic protocol.
12. On conflict, **stop and re-evaluate**—never blind retry.
13. Verify updated pointer/generation and audit commit.
14. Probe APIs/dashboards/caches/replicas with version metadata; confirm zero mixed-version reads.
15. Where needed, purge caches or fail-closed lagging endpoints.
16. Monitor read errors, staleness, propagation, and downstream ACKs.

### Phase D — Reconcile and Fix Forward

17. Communicate rollback scope and **which data window may be stale**.
18. Notify/send corrections to downstream consumers of the revoked version.
19. Handle compensation for external side effects separately from pointer rollback.
20. Fix the root cause in logic, reference data, checkpoints/state, or source feeds.
21. Build new version R3 in staging with pinned source/rule/ref versions and full validation.
22. Reopen the publish gate under control and promote R3 against expected generation.
23. Archive incident timeline, before/after manifests, approvals, hashes, and reconciliations.
24. Close incident only once serving, correctness, and consumer acceptance criteria pass.

An honest status might be **POINTER_SWITCHED_BUT_PROPAGATION_PENDING** or **BLOCKED_NO_ELIGIBLE_TARGET**. Accurate status beats a bogus "rollback success" while users still see wrong figures.

## 29. Common Mistakes

1. **Overwriting old results with new ones:** leaves no stable version to revert to.
2. **Flipping the pointer before sealing all files:** readers see incomplete outputs.
3. **Treating `VERIFIED` as permanent immunity:** earlier test suites can miss bugs.
4. **Picking an old version without checking staleness/schemas:** trades one bug for another.
5. **Equating deployment rollback with data rollback:** older code does not erase already-written bad data.
6. **Resetting source offsets when only report rollback is needed:** triggers duplicate replays and state drift.
7. **Not storing source/rule/reference versions:** cannot explain why R1 differs from R2.
8. **Switching version ID without generation:** vulnerable to ABA/lost updates.
9. **Blindly retrying on CAS conflicts:** can overwrite another incident response decision.
10. **Leaving auto-publishers enabled to re-promote bad versions:** undoes the rollback.
11. **Writing audits after pointer updates without recovery:** crashes lose audit history.
12. **Letting readers resolve the current pointer multiple times:** produces mixed-version responses.
13. **Not retaining artifacts for pinned readers:** in-flight requests fail mid-read.
14. **Relying on unguaranteed atomic directory renames:** cutover loses atomicity.
15. **Updating a DB alias and assuming every CDN/region updated instantly:** stale data lingers.
16. **Retaining R1 while deleting decryption keys/adapters:** unservable fallback.
17. **Deleting snapshots the moment they turn INACTIVE:** destroys the rollback window.
18. **Keeping all data forever for rollback:** risks privacy/retention violations.
19. **Partially rolling back SG inside a globally constrained aggregate:** mixes rule versions.
20. **Ignoring temporal joins/windows when picking an old version:** drops valid late events.
21. **Thinking pointer rollback undoes emitted changelogs:** downstream never retracts automatically.
22. **Failing to notify exports/consumers:** external teams keep acting on R2.
23. **Reverting snapshots while stream state remains buggy:** new versions keep breaking.
24. **Skipping idempotency when recomputing R3:** double-counts events.
25. **Assuming all side effects are reversible:** sent emails and settled transfers do not vanish.
26. **Measuring only pointer CAS duration:** ignores cache/reader propagation and real RTO.
27. **Having no fallback when every candidate is revoked:** false promise of rollback.
28. **Skipping post-rollback count/sum reconciliation:** right pointer might point to damaged data.
29. **Confusing `versionId` with freshest business data timestamp:** old versions can reference different source snapshots.
30. **Declaring completion upon pointer switch alone:** caches, consumers, and audits remain unverified.

## 30. Checklist for Designing Rollback-Capable Verified Results

- [ ] Clearly defined **logical dataset, scope, and publication contract**.
- [ ] Outputs written under **immutable snapshot/version IDs**, never overwriting sealed versions.
- [ ] Output manifests capture files/chunks, checksums, schemas, and source/rule/reference versions.
- [ ] Trustworthy verification receipts document validation policy and reconciliation results.
- [ ] Explicit **eligible for serving** criteria and ability to revoke previously verified versions.
- [ ] `current` pointer/alias separated from artifacts, paired with monotonic generation.
- [ ] Pointer activation/rollback uses true CAS, conditional writes, or transactions.
- [ ] Every activation records durable audits with approval/incident/scope and before/after metadata.
- [ ] Publish gates/fencing block stale publishers from re-promoting broken versions post-rollback.
- [ ] Preflight verifies target integrity, readability, permissions, and freshness.
- [ ] Schema/consumer compatibility tests cover **rollback candidates**, not solely forward releases.
- [ ] Readers pin one snapshot per request/transaction without mixing versions.
- [ ] Caches/CDNs/replicas enforce invalidation, version metadata, and propagation checks.
- [ ] Retention holds targets across reader leases and audit holds before GC.
- [ ] Batch seals only once all required chunks/partials/side outputs commit.
- [ ] Streaming decouples publication pointers from source checkpoints and keyed/window state.
- [ ] Windows define late-event, provisional/final/revision, and staleness-fallback policies.
- [ ] Incremental aggregates maintain contribution state/retractions or recompute paths.
- [ ] Rollback scopes respect dependency graphs across tenants, regions, windows, and reports.
- [ ] Downstream receives generation-tagged publication/revocation events and resync endpoints.
- [ ] Never equate pointer swaps with undoing external emails, payments, or append-only changelogs.
- [ ] Dedicated compensation/correction workflows exist for already-fired side effects.
- [ ] Tested concurrent writers, ABA, crashes, missing files, stale caches, and schema mismatches.
- [ ] Instrumented metrics for rollback outcomes, reader versions, audit consistency, retained candidates, and propagation.
- [ ] Runbooks exist to pick targets, switch, verify, notify downstream, and fix-forward new versions.
- [ ] Never report rollback complete while targets are invalid, pointers conflict, or consumers lag past SLA.

**Key Takeaways:** The ability to **roll back to a verified result version** must be designed at the **publication boundary** using **immutable snapshots with provenance and verification**, **generation-guarded serving pointers updated atomically/conditionally**, plus **reader pinning, retention, auditing, access controls, and downstream correction plans**. In **DATA_PROCESSING**, fast rollback restores only serving availability; to truly restore trust, verify **sources, rules, state, windows, aggregates, checkpoints, propagated data, and business side effects** before closing the incident.
