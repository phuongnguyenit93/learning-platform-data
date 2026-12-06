# Preserving Source Inputs and Rule Versions to Reproduce Results

In **DATA_PROCESSING**, an aggregation might run cleanly the first time yet become **impossible to explain or reproduce** weeks later. Suppose November 15's revenue report is computed from orders, price books, exchange rates, and order-filtering rules. The next day some orders get amended, price books update, source logs expire, and new application code deploys. If only the final summary file remains, without knowing **which exact records were read** and **which exact rules ran**, operations cannot verify a disputed figure.

This lesson in the **Result Guarantees** chapter explains how to preserve **traceable source inputs** and **complete processing-rule versions** so normalization, filtering, transformation, joining, grouping, and aggregation outputs can be **recomputed, compared, and audited**. It uses Java Collections and Stream API while applying to **batch, micro-batch, streaming, and distributed processing**, covering checkpoints, event time, late data, CDC, state, backpressure, and replay safety.

**Principle:** results depend on more than source code. Reproducibility requires pinning **inputs, rule versions, reference data, time bounds, execution environments, and publication methods**. Saving a job name or application release number alone is insufficient.

## 1. Running Story: Same Report, Two Revenue Figures

A system calculates regional revenue from three facts:

| Event ID | Region | Event Time | Normalized Value |
|---|---|---|---:|
| E1 | VN | 10:01 UTC | 200.00 |
| E2 | SG | 10:02 UTC | 120.00 |
| E3 | VN | 10:03 UTC | 50.00 |

The first rule set, `sales-min-v1`, accepts only facts with `amount >= 100.00`. On the snapshot above, output is:

~~~text
VERSION sales-min-v1
VN = 200.00
SG = 120.00
acceptedFactCount = 2
~~~

Later, the business raises the threshold to `amount >= 150.00`, creating `sales-min-v2`. Using **the exact same snapshot**, output becomes:

~~~text
VERSION sales-min-v2
VN = 200.00
SG = 0 (SG group omitted in sparse output)
acceptedFactCount = 1
~~~

If you stored only "job=sales-report" and "date=15/11," both runs look like the same report despite running different computations. Conversely, keeping rules at v1 while source fact E2 edits from 120.00 to 180.00 also changes outputs even though **code never changed**.

### Four Questions to Answer When Asked to Recompute

1. **Source:** which exact bytes/rows/events, belonging to which snapshot or offset ranges, counted as valid input?
2. **Rules:** which versions of filters, dedup, null policies, joins, windows, arithmetic, rounding, and corrections applied?
3. **References:** which price books, FX rates, category mappings, or reference snapshots were used, and can they be retroactively edited?
4. **Publication:** are old outputs preserved, superseded, or amended with adjustments? How are duplicate writes avoided on replay?

Missing any answer means a successful rerun does not prove reproducibility.

## 2. Distinguishing Reproducibility and Result Guarantee Levels

| Level | What Must Be Guaranteed | Example | Limitations |
|---|---|---|---|
| **Semantic reproducibility** | Same figures per business contract | Identical regional revenue sums | Row ordering or file bytes may differ |
| **Bit-for-bit reproducibility** | Identical output bytes, order, format, and hash | CSV files with matching hashes | Must pin serialization, sorting, runtime, metadata |
| **As-known-at reproducibility** | Uses versions known to the system at the freeze cutoff | Report closed at 23:59 | Requires system/knowledge history or snapshots |
| **Restatement over corrected history** | Uses the **latest permitted** valid data/rules | Restated report | Rightfully differs from the earlier report |
| **Auditability** | Traces inputs, rules, exceptions, and outputs | Explaining why E3 was filtered | Provenance alone does not guarantee recomputability |
| **Recoverability** | Resumes from checkpoint after a crash | Stream consumer restores state | Checkpoints do not retain full historical inputs for backfills |
| **Idempotent replay** | Rerunning causes no wrong extra business effects | Never adding E1 twice to revenue | Does not imply byte-for-byte identical outputs |

**Identical inputs and rules** are usually necessary, yet insufficient for bitwise reproducibility if traversal order varies, `double` rounding drifts, external APIs return new values, or libraries/runtimes change.

Before designing, pick the guarantee level **fit for purpose**:

- Dashboards may need semantic reproducibility without caring about physical row order.
- Financial reports need snapshots/policies with evidence, corrections, and clear audits.
- Bug investigations may require raw inputs, code artifacts, and input arrival ordering to replay interleaving.
- Digitally signed outputs may require **byte-identical** serialization and metadata preservation.

## 3. Dependency Equation and Provenance Path

A result can be conceptualized as:

\[
R =
F(D,\;V_{\text{rule}},\;V_{\text{schema}},\;V_{\text{reference}},
V_{\text{code}},\;C,\;E,\;P)
\]

Where:

- `D`: input dataset by **exact snapshot/range**.
- `V_rule`: business rule versions and their parameters.
- `V_schema`: schema/decoder/normalization contract.
- `V_reference`: snapshots or effective histories of join/lookup tables.
- `V_code`: code artifacts and implementation libraries.
- `C`: semantically impactful configs, e.g., timezone/window/watermark/null policies.
- `E`: runtime environment, numeric semantics, locales, timezone databases, external services.
- `P`: policies for duplicates, late corrections, errors, and commits.

This is a **conceptual model**, not an API containing all these variables. Parameters proven not to affect outputs need not be frozen, provided you can **demonstrate** they truly do not alter the desired reproducibility level.

~~~mermaid
flowchart TD
    S[Input snapshot / source positions] --> M[Run manifest]
    R[Rule set + config version] --> M
    D[Schema / parser version] --> M
    L[Reference snapshot + policy] --> M
    C[Code artifact + dependencies] --> M
    M --> P[Processing run: filter / join / aggregate]
    P --> O[Output staging + checksums]
    O --> V[Reconciliation / validation]
    V --> A[Atomic publish / versioned result]
    A --> H[Audit lineage + replay recipe]
    M --> H
~~~

A **run manifest** is an identified record of the "execution recipe" and frozen inputs. It is a **recomputation contract**, not merely debug logs.

## 4. Source Inputs Must Be Defined by Exact Scope

Naming source `orders` is insufficient. You need to know **when and how much data**.

| Source Type | Usable Input Identifiers | What Must Be Verified |
|---|---|---|
| File/object store | Object key + **immutable version ID** or content digest | Content isn't overwritten; all snapshot files present |
| Table snapshot | Snapshot/transaction ID, commit version, table/schema | Engine supports version time-travel; retention holds |
| Broker log | Topic + partition + **start/end next-offset** | Log retention, gaps/transaction isolation, schemas and headers |
| CDC stream | Source DB instance + commit log positions/ranges + snapshot handoff | Zero missed updates during bootstrap, transaction order, tombstones |
| HTTP/API | Durably saved response snapshots/versions or raw responses | Live API alone cannot replay history |
| Unbounded event stream | Per-partition checkpoint positions, event-time/late policies | No global EOF defines a "full input" |
| Mutable object listing | Immutable file-list manifest | Point-in-time listing isn't a snapshot if objects still arrive |

**A path is not a version.** `s3://bucket/orders.csv` can point to different bytes tomorrow if objects can be overwritten. A SQL table name or API endpoint likewise does not prove a traceable snapshot.

### Finite File-Based Manifest

Example batch day manifest (digests/IDs here **illustrate format**, not real file hashes):

~~~yaml
runId: report-2026-11-15-v1
input:
  kind: immutable-file-manifest
  snapshotId: orders-2026-11-15-final
  files:
    - path: data/orders/part-0001.jsonl
      objectVersion: revision-0007
      byteLength: 174380
      contentSha256: "<sha256-calculated-from-object-bytes>"
      expectedRecords: 950
    - path: data/orders/part-0002.jsonl
      objectVersion: revision-0004
      byteLength: 162170
      contentSha256: "<sha256-calculated-from-object-bytes>"
      expectedRecords: 870
  expectedTotalRecords: 1820
~~~

Angle-bracket placeholders stand for **real verified values** populated in production. Freeze the file list before running if the business contract demands a *complete snapshot*; never let workers dynamically scan "whatever files exist right now" without a source completion marker.

### Immutability Must Be Enforced

- Write new object names/content versions rather than overwriting committed data.
- Read by immutable version ID/content digest and verify byte sizes when needed.
- Align storage retention, access control, and deletion policies with legal rules.
- When using database time travel, confirm historical versions **remain readable** when replay is needed.
- For stream-only sources, record offset ranges and ensure log retention—or archive needed inputs to durable storage.

A self-assigned snapshot ID is **worthless** if querying that same ID later returns different bytes without controls.

## 5. Streaming: Offset Vectors Instead of One Shared Number

Suppose a consumer processes a three-partition topic. A finite replay range looks like:

~~~json
{
  "topic": "orders",
  "ranges": [
    {"partition": 0, "startOffset": 100, "endNextOffset": 180},
    {"partition": 1, "startOffset": 80, "endNextOffset": 130},
    {"partition": 2, "startOffset": 300, "endNextOffset": 340}
  ],
  "readIsolation": "committed-transactional-records",
  "schemaVersion": "orders-event-v3"
}
~~~

Convention `[startOffset,endNextOffset)`: read from start up to **before** endNextOffset per partition. Offsets on P0 have **no global ordering** relative to P1. Actual record counts **do not necessarily equal `end-start`** due to log gaps, compaction, transactional control records, or connector filtering.

### What Must Be Saved to Reproduce a Stream Window?

Source offset ranges alone are insufficient. For windowed aggregations:

- Keys and event times of individual facts; timezone/window assigners.
- Watermark generation / idle partition handling and allowed lateness.
- Dedup state / replay horizon, triggers, and provisional/final output states.
- Lookup/reference versions at computation time.
- Late/correction events accepted prior to cutoff.
- Source/side-input positions and state snapshots at checkpoints if replaying mid-stream.

To recompute window `[10:00,10:05)`, filtering events by event time from an arbitrary log slice risks **missing late records** that arrived later. Replay bounds must rely on **source positions and finality policies**, not timestamp filters alone.

### Committed Position Differs from Fetched Position

- **Fetched:** broker delivered to consumer.
- **Admitted/processed:** worker received and executed logic.
- **Sink committed:** required outputs durably persisted.
- **Source checkpointed:** position frozen for recovery.

If checkpoint `nextOffset=180` was saved while offset 179 never hit the sink, replaying from 180 drops an event. Replay manifests must never record "processed up to 180" merely because records up to 180 were fetched.

## 6. Simultaneous Snapshots Across Multiple Sources Must Align

Joining orders with price books shows why one input is **not enough**:

~~~text
orders snapshot O-71
price reference snapshot P-42
currency rates snapshot FX-13
rule set R-9
~~~

An order can be enriched against:

- Latest reference at **processing time**.
- Reference effective at **event time**.
- Reference snapshot known at **report cutoff time**.

All three yield different outputs from the exact same order source. Manifests must document the **lookup policy** and matching version/snapshot/history, not just `priceTable=products`.

### Reference Updates Mid-Batch

If a price cache refreshes v42→v43 during a batch run:

~~~text
50% orders use reference v42
50% orders use reference v43
~~~

A batch needing a unified snapshot must **pin** v42 or v43 across the whole run. When current-at-lookup is deliberately used, record **per-fact ref versions** or equivalent snapshots; a single run-level `referenceSnapshotId` lies.

### CDC and Retroactive Edits

A price row has `validFrom=10:02` yet CDC reaches the consumer at 10:08. Reproducing an as-known-at 10:06 report requires knowing **what the source had committed by cutoff**; recomputing adjusted history after 10:08 uses the newer version. Bitemporal systems therefore track:

- **Valid time**: when the price took business effect.
- **Knowledge/system time**: when the version was committed/recorded by the source.
- Rules for transaction ordering and CDC lag.
- Matching cutoffs or reference snapshots.

Never substitute **CDC consumer receipt time** for DB commit time when contracts demand source-accurate history.

## 7. "Rule Version" Must Encompass More Than a Class Name Suffix

A rule set covers:

| Component | Example | What Breaks If Unversioned? |
|---|---|---|
| Filter | Accept only `amount >= 100` | Counts drift when threshold changes |
| Dedup identity | `(tenant,eventId)` | Records get double-counted or dropped |
| Conflict rule | Same ID, differing payload → quarantine | Replays may silently default to "last wins" |
| Mapping | Region code X→VN | Revenue shifts between regions |
| Parse/normalize | Whitespace trimming, Unicode, negatives | Keys/amounts change |
| Join policy | As-of event time vs. latest | Picks different price versions |
| Null/missing policy | Missing price → PENDING vs. 0 | Wrong amounts/statuses |
| Window | 5-min tumbling under which timezone | Events land in different buckets |
| Lateness | Allow corrections for 24 hours | Final outputs differ |
| Numeric | `BigDecimal` scale/rounding/mode | Monetary discrepancies |
| Time/calendar | Timezones, DST calendars, business dates | Reports shift days |
| Aggregation | Gross vs. net of refunds/returns | Totals differ |
| Serialization | Field order, decimal formatting, charset | File hashes differ |
| Error handling | Fail fast vs. quarantine | Valid record counts differ |
| Output updates | Append, upsert, retraction | Replays double-count |

`ruleVersion="v3"` helps only with an **immutable mapping** from that ID to the exact rule contents, parameters, and execution code. If a UI lets users edit "threshold" in place while keeping the name v3, the version cannot reproduce results.

### Rule ID and Rule Digest

- **Rule ID:** human-readable identifier, e.g., `sales-min-v1`.
- **Rule digest:** content fingerprint of canonicalized rules (e.g., SHA-256 over canonical JSON/YAML).
- **Rule artifact:** stored data and executable code/libraries for rebuilding—not the digest alone.

Digests **verify** content hasn't changed; **they are not copies of the content**. If the rule artifact was deleted, keeping a hash cannot recompute anything.

## 8. Code Artifacts and Dependency Versions Are Part of the Computation

Two deployments tagged `release-1.4` can differ if:

- Hotfixes patched code without bumping the version.
- Artifacts rebuilt against different parser libraries.
- Code read the host's default locale/timezone.
- JVM or DB driver options changed parsing or serialization.
- A dynamic feature flag toggled mid-run.
- Aggregations relied on non-deterministic parallel stream ordering.

A production manifest might store:

~~~yaml
processing:
  ruleSetId: sales-min-v1
  ruleDigest: "<sha256-of-canonical-rule-config>"
  codeArtifact: sales-report-image@sha256:<container-image-digest>
  schemaVersion: sales-event-v3
  configDigest: "<sha256-of-effective-semantic-config>"
  javaVersion: "17"
  zoneId: "UTC"
  decimalPolicy: "BigDecimal-scale2-HALF_EVEN"
  dedupPolicyVersion: "tenant-eventId-v2"
  lateEventPolicyVersion: "window-5m-late24h-v1"
  referenceSnapshotId: pricing-snapshot-42
~~~

Digests here are **placeholders**, not verified checksums. `javaVersion=17` helps yet is insufficient for bitwise reproduction; where required, pin runtime images, relevant dependencies, Unicode/CLDR/tzdb versions, timezones, charsets, collations, and architecture.

### Data Versions Differ from Software Versions

Upgrading a library or refactoring code might leave business computation unchanged. Conversely, editing `minimumAmount` while keeping the same code artifact **still changes the rules**. Separate **code** versions from **rule/config** versions, each with independent digests and lifecycles.

## 9. Determinism Requires More Than Identical Inputs

A computation is reproducible when identical inputs and pinned dependency contracts yield identical outputs at the chosen comparison level. Common sources of non-determinism:

| Non-Determinism Source | Bad Example | Mitigation |
|---|---|---|
| Current wall clock | `Instant.now()` inside rule filter | Use pinned manifest asOf/cutoff |
| Randomness | Unseeded `new Random()` | Pin seed/algorithm, or eliminate randomness |
| Map/Set iteration order | Exporting CSV from `HashMap` iteration | Sort outputs using deterministic comparator |
| Concurrency | Reducer mutating shared mutable map | Pure functions/collectors/partition ownership |
| Floating point | Adding `double` in arbitrary order | Use `BigDecimal`/integer minor units where appropriate |
| External lookups | Querying latest API during replay | Pin snapshots/versions or record responses |
| Timezone/locale | `LocalDate.now()` using host zone | Pin `ZoneId`/locale and parsing contracts |
| Null/fallback defaults | Missing price silently coerced to 0 | Version missing-value policies |
| Approximate algorithms | Random-seed sampling/sketches | Pin seed, library, and merge policy; state tolerances |
| Sort ties | Sorting solely by timestamp with duplicates | Add deterministic total tie-breaker |
| Nondeterministic UDFs | UDF reading local files/env vars | Include dependencies in manifest or make pure |
| Stream arrivals | Processing-time watermarks/triggers | Retain replay traces/state or scope to semantic reproducibility |

### Example of `double` Addition Order

~~~text
1e16 + (-1e16) + 1  => 1
1e16 + (1 + -1e16)  => 0 (due to rounding)
~~~

With `double`, real-number associativity does not always hold in hardware. For exact financial figures, use `BigDecimal` or integer minor units with explicit scales, rounding modes, and overflow checks.

### Never Confuse Semantic Equality with Byte Equality

Two outputs:

~~~text
VN,200.0
SG,120.00
~~~

and

~~~text
SG,120.00
VN,200.00
~~~

can hold identical business meaning **if decimal scale and row order aren't contracted**, yet have different bytes. Byte-identical files require canonical record sorting, decimal/string encoding, newlines, headers, schemas, and metadata for stable hashes.

## 10. Manifests as the "Recipe" of a Run

A sample run manifest:

~~~yaml
manifestVersion: "1"
runId: "sales-daily-2026-11-15-r1"
mode: batch
semanticContract: "sales-by-region-v2"
inputSnapshot:
  snapshotId: "orders-2026-11-15-final"
  contentDigest: "<sha256-of-immutable-input>"
  expectedRecords: 1820
  schemaId: "order-event-v3"
reference:
  snapshotId: "price-book-42"
  lookupPolicy: "valid-time-as-of-event-time"
processing:
  ruleSetId: "sales-min-v1"
  ruleDigest: "<sha256-of-canonical-rule>"
  codeArtifactDigest: "<sha256-of-deployed-artifact>"
  effectiveConfigDigest: "<sha256-of-config>"
  eventTimeZone: "UTC"
  numericPolicy: "BigDecimal-scale2-HALF_EVEN"
output:
  target: "sales-region/dt=2026-11-15/run=r1"
  format: "canonical-jsonl-v1"
  expectedRows: 14
  contentDigest: "<sha256-of-committed-output>"
  commitId: "publish-r1"
validation:
  inputCountChecked: true
  outputHashChecked: true
  reconciliationPassed: true
~~~

**Every field is explainable:** if the source version is wrong, hashes mismatch; if rules changed, rule digests mismatch; if outputs differ, determine whether it's a bug, authorized correction, or serialization difference.

### Two Manifest States

- **Planned/attempt manifest:** written pre-run, holding **intended** sources, rules, and attempt ID; output unknown.
- **Committed/run manifest:** emitted only after inputs verify, processing finishes, and outputs/side outputs commit; carries output hashes/counts and status.

Never emit a `COMPLETED` manifest while sources remain unfrozen or sinks uncommitted. If partial results are required, mark `PARTIAL` explicitly with missing partitions and usage constraints.

### Capturing Side Outputs

Pipelines with quarantine/DLQ branches also need versions and branched record counts. Changing fail/quarantine rules shifts the count of "validly processed" records. Run manifests must record **required side outputs**, not just successful outputs.

## 11. Content Digests, Integrity, and Canonical Serialization

To verify identical input bytes:

1. Read source **by pinned version**.
2. Compute SHA-256 over bytes and compare against recorded digests.
3. Verify byte sizes and format/schemas.
4. Confirm **complete file/partition coverage** per manifest.
5. With chunks, verify per-chunk checksums and the corresponding manifest root.

Hashes detect changes when **sources remain intact** under cryptographic assumptions, yet do not prove inputs are business-valid or manifests weren't tampered with. In tamper-sensitive environments, pair with **digital signatures, append-only audits, and access controls** protecting manifests.

### Trade-Offs of Normalizing Before Hashing

- Hashing raw bytes detects harmless newline/whitespace format shifts.
- Hashing normalized records compares semantic inputs, yet requires pinning **normalization rules**.
- Sorting before hashing hides changes in **source ordering**, which matters for ordered deltas.
- Hashing unsorted `Map/Set` iterations produces random checksum changes across runs.

Store both if needed: `rawContentSha256` to preserve exact bytes and `canonicalLogicalDigest` for semantic checks, with explicit ordering/duplicate rules.

### Field Lengths and Delimiters

Never concatenate `tenantId + "|" + eventId` for hashing if fields can contain `|`: `("A|B","C")` and `("A","B|C")` yield identical strings. Use **length-prefixed** encoding, schema-defined binary formats, or properly escaped canonical JSON with a format version.

## 12. Java 17: Re-Running an Immutable Snapshot with Pinned Rule Versions

The standalone **Java 17** example below:

- Holds an immutable list of facts as a sample snapshot.
- Validates data and catches duplicate `(tenantId,eventId)`.
- Pins `ruleSetId` and `minimumAmount` filtering thresholds.
- Sums by `region` using `BigDecimal`.
- Computes an input checksum in **frozen source order** using length-prefixed encoding.
- Computes rule and output checksums using deterministic key sorting.
- Re-runs identical input+rule to compare outputs; switches rules to show **intentional** differences.

**Demo limits:** the source sits in a `List`, not immutable object storage; there is no DB, checkpoint, or durable sink. It illustrates **determinism and provenance contracts** within one JVM, not end-to-end exactly-once.

Save as `ReproducibleBatchDemo.java`:

~~~java
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class ReproducibleBatchDemo {

    record EventKey(String tenantId, String eventId) {}

    record Fact(
            String tenantId,
            String eventId,
            Instant occurredAt,
            String region,
            BigDecimal amount) {

        Fact {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(amount, "amount");
            if (tenantId.isBlank() || eventId.isBlank()
                    || region.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid fact");
            }
        }
    }

    record Snapshot(String id, List<Fact> facts) {
        Snapshot {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(facts, "facts");
            if (id.isBlank()) {
                throw new IllegalArgumentException("Missing snapshot ID");
            }
            facts = List.copyOf(facts);
        }
    }

    record RuleSet(String id, BigDecimal minimumAmount) {
        RuleSet {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(minimumAmount, "minimumAmount");
            if (id.isBlank() || minimumAmount.signum() < 0) {
                throw new IllegalArgumentException("Invalid rule");
            }
        }
    }

    record Report(
            String snapshotId,
            String ruleSetId,
            String inputSha256,
            String ruleSha256,
            int acceptedCount,
            Map<String, BigDecimal> byRegion,
            String outputSha256) {}

    // Avoid ambiguous delimiter-based string concatenation.
    static void hashText(MessageDigest digest, String value) {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(4)
                .putInt(encoded.length)
                .array());
        digest.update(encoded);
    }

    static String sha256Hex(MessageDigest digest) {
        byte[] bytes = digest.digest();
        return java.util.HexFormat.of().formatHex(bytes);
    }

    static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    static String decimal(BigDecimal value) {
        // Internal canonical form for the demo; real domains may
        // require explicit currency scales and rounding policies.
        return value.stripTrailingZeros().toPlainString();
    }

    static String hashInput(Snapshot snapshot) {
        MessageDigest digest = sha256();
        hashText(digest, "FACTS-V1-ORDERED");
        hashText(digest, String.valueOf(snapshot.facts().size()));

        // List order is part of the example's input contract.
        for (Fact fact : snapshot.facts()) {
            hashText(digest, fact.tenantId());
            hashText(digest, fact.eventId());
            hashText(digest, fact.occurredAt().toString());
            hashText(digest, fact.region());
            hashText(digest, decimal(fact.amount()));
        }
        return sha256Hex(digest);
    }

    static String hashRule(RuleSet rule) {
        MessageDigest digest = sha256();
        hashText(digest, "RULES-V1");
        hashText(digest, rule.id());
        hashText(digest, decimal(rule.minimumAmount()));
        return sha256Hex(digest);
    }

    static String hashOutput(
            Map<String, BigDecimal> totals, int acceptedCount) {

        MessageDigest digest = sha256();
        hashText(digest, "OUTPUT-V1-SORTED-BY-REGION");
        hashText(digest, String.valueOf(acceptedCount));

        new TreeMap<>(totals).forEach((region, amount) -> {
            hashText(digest, region);
            hashText(digest, decimal(amount));
        });
        return sha256Hex(digest);
    }

    static Report evaluate(Snapshot snapshot, RuleSet rule) {
        // Validate entire input BEFORE filtering;
        // prevents new filters from hiding duplicates.
        Set<EventKey> seen = new HashSet<>();
        for (Fact fact : snapshot.facts()) {
            if (!seen.add(
                    new EventKey(fact.tenantId(), fact.eventId()))) {
                throw new IllegalStateException(
                        "Duplicate source identity: " + fact.eventId());
            }
        }

        List<Fact> accepted = snapshot.facts().stream()
                .filter(fact -> fact.amount().compareTo(
                        rule.minimumAmount()) >= 0)
                .toList();

        Map<String, BigDecimal> grouped = accepted.stream()
                .collect(Collectors.groupingBy(
                        Fact::region,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Fact::amount,
                                BigDecimal::add)));

        Map<String, BigDecimal> stable = Map.copyOf(grouped);

        return new Report(
                snapshot.id(),
                rule.id(),
                hashInput(snapshot),
                hashRule(rule),
                accepted.size(),
                stable,
                hashOutput(stable, accepted.size()));
    }

    public static void main(String[] args) {
        Snapshot snapshot = new Snapshot(
                "orders-snapshot-001",
                List.of(
                        new Fact("T1", "E1",
                                Instant.parse("2026-11-15T10:01:00Z"),
                                "VN", new BigDecimal("200.00")),
                        new Fact("T1", "E2",
                                Instant.parse("2026-11-15T10:02:00Z"),
                                "SG", new BigDecimal("120.00")),
                        new Fact("T1", "E3",
                                Instant.parse("2026-11-15T10:03:00Z"),
                                "VN", new BigDecimal("50.00"))));

        RuleSet v1 = new RuleSet(
                "sales-min-v1", new BigDecimal("100.00"));
        RuleSet v2 = new RuleSet(
                "sales-min-v2", new BigDecimal("150.00"));

        Report first = evaluate(snapshot, v1);
        Report replay = evaluate(snapshot, v1);
        Report changedRule = evaluate(snapshot, v2);

        System.out.println("REPLAY_MATCH=" + first.equals(replay));
        System.out.println(
                "V1 accepted=" + first.acceptedCount()
                + " totals=" + new TreeMap<>(first.byRegion()));
        System.out.println(
                "V2 accepted=" + changedRule.acceptedCount()
                + " totals=" + new TreeMap<>(changedRule.byRegion()));
        System.out.println(
                "SAME_INPUT=" + first.inputSha256().equals(
                        changedRule.inputSha256()));
        System.out.println(
                "SAME_RULE=" + first.ruleSha256().equals(
                        changedRule.ruleSha256()));
    }
}
~~~

Expected meaningful output:

~~~text
REPLAY_MATCH=true
V1 accepted=2 totals={SG=120.00, VN=200.00}
V2 accepted=1 totals={VN=200.00}
SAME_INPUT=true
SAME_RULE=false
~~~

Holding the same rules and snapshot keeps `inputSha256`, `ruleSha256`, and `outputSha256` identical within the program's canonicalization scope. Switching v1→v2 leaves **input unchanged** while changing **rule digest** and outputs—an **intentional restatement**, not spontaneous non-determinism.

### What This Example Does Not Yet Cover

- Does not independently verify source bytes on a filesystem; `Snapshot.id` is code-supplied.
- Lacks temporal reference lookups; adding joins requires pinning snapshot/historical policies.
- Omits real code artifact digests and effective configs from production environments.
- Omits partitioned inputs, late events, watermarks, and checkpoints.
- Does not guard against source mutation between two loads; relies on one immutable `List` within a single run.
- `BigDecimal` canonicalizes via `stripTrailingZeros`; if scale carries business meaning, switch canonical policies.
- Byte-identical files require adding row sorting, serialization, encoding, newline, and metadata rules.
- Writes no output to a sink, so idempotent commits aren't demonstrated here.
- `Map.copyOf` makes no iteration-order guarantee; output hashing **sorts with `TreeMap`** beforehand.
- Dedup by `(tenantId,eventId)` is one sample contract; other sources use global event IDs or versioned events.

## 13. Re-Running Batch: From Run Manifest to Reconciliation

A reliable recomputation workflow splits into **two separate branches**: computing inside a verification sandbox and publishing results to readers.

~~~mermaid
flowchart TD
    A[Select committed run] --> B[Read immutable run manifest]
    B --> C[Verify input + reference + rule + code availability]
    C --> D[Pin snapshot / artifact / effective config]
    D --> E[Read data and verify hashes/record counts]
    E --> F[Execute processing in isolated staging]
    F --> G[Compare semantic/byte outputs + side outputs]
    G --> H{Matches contract?}
    H -->|Matches| I[Save verification report]
    H -->|Differs| J[Save diff + investigate]
    I --> K{Publication requested?}
    K -->|No| L[Keep existing production output]
    K -->|Yes| M[Approval/policy + atomic publish new version]
~~~

### Step-by-Step Workflow

1. **Locate the exact run:** pick `runId`, `manifestVersion`, and committed status—never grab "latest report" by arbitrary filenames.
2. **Check prerequisites:** verify all input object versions and schema/decoder artifacts remain readable, and reference snapshots/rule artifacts weren't mutated in place.
3. **Verify sources:** read by manifest file list and order, compute checksums, verify sizes/counts, and catch missing/extra files or overlapping source ranges.
4. **Reconstruct compatible environment:** pin image/code digest, effective config, timezone, locale, numeric, and output contracts.
5. **Reprocess in isolation:** never write to live production sinks; write to a separate staging namespace under `replayRunId`.
6. **Reconcile across layers:** input counts, valid/quarantined/duplicate counts, per-group sums, state versions, final outputs, and hashes.
7. **Record verification status:** `REPLAY_MATCHED`, `SEMANTIC_MATCHED_WITH_FORMAT_DIFF`, or `REPLAY_MISMATCH`, along with the replay's own manifest.
8. **If adjustments are needed:** publish a new revision per policy rather than silently overwriting or re-invoking non-idempotent side-effect APIs.

### Also Record "Why a Fact Was Excluded"

An event missing from outputs may have been:

- Absent from the source snapshot;
- Filtered out by `minimumAmount`;
- Deduplicated against an existing ID;
- Invalid during parse/schema checks;
- Missing a reference, landing in PENDING/UNMATCHED;
- Too late past the horizon;
- Routed/quarantined by another rule.

Thus during investigations, checking only the final summary file's checksum is **insufficient**. Track per-stage counts and reasons, policy versions, and lineage tracing any logical fact across branches.

## 14. Streaming Replay: State Snapshots and Source-Range Vectors

In continuous streams, jobs may never "end." Reproducing a finite interval requires defining **start bounds, end bounds, and boundary state**.

A stateful processor's checkpoint might hold:

~~~text
Checkpoint C-42:
  input P0 nextOffset = 700
  input P1 nextOffset = 900
  reference CDC logPosition = LSN-88
  dedup state checkpoint = D-42
  keyed/window state checkpoint = W-42
  watermark/timer state = T-42
  output committed checkpoint = O-42

Replay to C-43:
  input P0 up to nextOffset = 730
  input P1 up to nextOffset = 920
  reference changes up to LSN-95
~~~

When restarting from checkpoint C-42, restore **its exact matching state**, never pairing newer state from C-43 with older offsets without an explicit protocol. Recomputing from **the beginning of history** rebuilds state from full inputs and rule versions, at much higher cost.

### Checkpoints Are Not Permanent Replay Archives

Checkpoints meant for **near-term recovery** may expire or rotate under retention. Source logs can also compact or purge old events. Replaying a year later requires a **replay archive** under long-term retention policies rather than assuming checkpoints or consumer offsets preserve source data forever.

Especially with CDC, a compacted topic reconstructs **latest state** yet discards historical price revisions, making it insufficient to reproduce temporal joins with retroactive edits.

### Choose Replay Semantics Explicitly

- **Recovery replay:** re-runs uncommitted records after crashes, keeping logical output equivalent via sink idempotency.
- **Audit replay:** reproduces frozen results under historical rules, references, and source snapshots.
- **Reprocessing with new rules:** runs the same inputs under a newer version, writing new outputs and diffing against old ones.
- **Historical correction:** incorporates authorized late events/reference edits, emitting retractions/upserts or restatements.
- **Forensic trace replay:** reproduces execution order/side effects to diagnose race conditions; inputs + rules alone often fail without recorded interleaving traces.

Never lump all these modes under "rerun" and expect identical outputs across all of them.

## 15. Java 17: Validating Per-Partition Offset-Range Sets

`OffsetRangeManifestDemo.java` illustrates representing **per-topic/partition** input intervals, validating range bounds, and producing deterministic manifest output.

This is a **metadata example**; it reads no broker directly and does not infer exact record counts from range math on compacted logs.

~~~java
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class OffsetRangeManifestDemo {

    record TopicPartition(String topic, int partition) {
        TopicPartition {
            Objects.requireNonNull(topic, "topic");
            if (topic.isBlank() || partition < 0) {
                throw new IllegalArgumentException(
                        "Invalid topic/partition");
            }
        }
    }

    record OffsetRange(
            TopicPartition owner, long startOffset, long endNextOffset) {
        OffsetRange {
            Objects.requireNonNull(owner, "owner");
            if (startOffset < 0 || endNextOffset < startOffset) {
                throw new IllegalArgumentException("Invalid offset range");
            }
        }

        boolean isEmpty() {
            return startOffset == endNextOffset;
        }
    }

    static List<OffsetRange> canonicalize(List<OffsetRange> ranges) {
        Objects.requireNonNull(ranges, "ranges");

        Set<TopicPartition> seen = new HashSet<>();
        for (OffsetRange range : ranges) {
            Objects.requireNonNull(range, "range");
            if (!seen.add(range.owner())) {
                throw new IllegalArgumentException(
                        "Duplicate range for " + range.owner());
            }
        }

        return ranges.stream()
                .sorted(Comparator
                        .comparing((OffsetRange r) -> r.owner().topic())
                        .thenComparingInt(r -> r.owner().partition()))
                .toList();
    }

    public static void main(String[] args) {
        List<OffsetRange> fixed = canonicalize(List.of(
                new OffsetRange(
                        new TopicPartition("orders", 2), 300, 340),
                new OffsetRange(
                        new TopicPartition("orders", 0), 100, 180),
                new OffsetRange(
                        new TopicPartition("orders", 1), 80, 130)));

        for (OffsetRange range : fixed) {
            System.out.printf("%s/P%d: [%d,%d)%n",
                    range.owner().topic(),
                    range.owner().partition(),
                    range.startOffset(),
                    range.endNextOffset());
        }

        System.out.println(
                "RANGE_COUNT=" + fixed.size());
    }
}
~~~

Deterministic output:

~~~text
orders/P0: [100,180)
orders/P1: [80,130)
orders/P2: [300,340)
RANGE_COUNT=3
~~~

**Never deduce record counts via `endNextOffset - startOffset`** across arbitrary sources: offsets are log positions, not contiguous business-event counters. Also record source cluster/instance, isolation level, consumer-group semantics, topic identity, and schema version. When one partition spans multiple disjoint intervals across stages, enforce explicit merge/overlap rules instead of this simple single-range model.

## 16. Separate Governance for Rule Evolution and Schema Evolution

Suppose schema v1 inputs carry:

~~~json
{"eventId":"E1","amount":"200.00","currency":"USD"}
~~~

Schema v2 changes to:

~~~json
{"id":"E1","amountMinorUnits":20000,"currency":"USD"}
~~~

Replaying with a **v2-only decoder** misreads or drops old events. Filtering `amount >= 100` also mis-scales if a parser reads `20000` as major units.

### Pin Schemas and Decoders/Adapters

- Schema ID or immutable schema definition.
- Encoding, charset, decimal/currency units, nullable fields, and default semantics.
- Version of parser/normalizer/migration functions.
- Dropped/renamed fields and retention of unknown fields.
- Event key schemas and deterministic partitioning serialization.
- Validation policy: when to reject, quarantine, or migrate?

One approach builds versioned **canonical logical events** from raw bytes via versioned parsers. Yet keeping only canonical events can prevent reproducing a historical parser bug. For forensic/audit needs, retain both **raw source snapshots** and **normalized snapshots** per retention policies.

### Old Rules on New Schemas Are Not Always Equivalent

Even if code compiles cleanly, semantics shift when:

- Money fields switch from `double` to `BigDecimal`;
- Timestamps shift from local time to UTC;
- Nulls once meant "absent" yet the new schema supplies defaults;
- Length caps or Unicode normalization rules change;
- Composite keys add a tenant ID;
- New enum variants fall into old rules' default branches.

Across schema/rule updates, run **golden datasets** through old and new versions, recording expected differences rather than checking only for compile errors.

## 17. External APIs and Volatile Reference Data

Direct lookups to `GET /rates/latest` break reproducibility:

~~~text
11:00: API returns USD/VND = 25,200
11:10: API returns USD/VND = 25,250
Next-day replay: API returns 25,300
~~~

Identical facts and identical code produce different totals.

Options:

| Requirement | Solution |
|---|---|
| Reproduce old report identically | Pin stored FX/reference snapshot ID |
| Use history as of event time | Versioned valid-time lookup with retained history |
| As-known-at cutoff | Bitemporal reference / commit-version snapshot |
| API provides no history | Store responses with provenance and permitted usage rights |
| API offers only "latest" | Promise only current-at-processing-time, not historical replay |
| API errors during rerun | Never turn missing/timeouts into 0 or silently fall back to newer values |

When caching, record the actual cache/reference version used if outputs require historical replay. Cache TTLs do not freeze source versions; different workers can observe different snapshots.

### Rules Deployed via Feature Flags

If a feature flag flips mid-batch and the manifest records only "flag enabled at end of run," facts handled while disabled cannot be reproduced. Either:

- **Pin effective configuration for the entire run**; or
- Record **per-fact decision versions/provenance** when contracts permit dynamic online config changes.

Saving a Git commit hash without capturing remote feature-flag evaluations is insufficient.

## 18. Timestamps, Timezones, Windows, and Late Events

An event may carry:

~~~text
occurredAt  = 2026-11-15T23:59:30Z
ingestedAt  = 2026-11-16T00:01:00Z
processedAt = 2026-11-16T00:01:20Z
~~~

Grouped by UTC date, it falls on **Nov 15**; by Vietnam time (UTC+7), **Nov 16**. Both results are accurate under their respective policies.

Persist:

- Business `ZoneId` and calendar/version if applicable.
- Whether event time, ingestion time, or processing time drives date/window assignment.
- Window type (tumbling, sliding, session), duration, offset, and start/end bounds.
- Allowed lateness/horizon and watermark trigger policies.
- Late-arrival handling after publish: audited drop, side output, upsert/retraction, or adjustment report?
- Input snapshot cutoff and **when the system learned references**.

Byte-for-byte streaming replay may also require preserving trigger/timer firing orders when outputs include provisional updates; **final aggregate semantic reproducibility** has fewer constraints.

### "Finalized Window" Does Not Mean Immutable Forever

Watermarks commit only under **observed time and lateness policies**, never proving zero future backfills or reference corrections. If sources allow 30-day corrections, retention and manifests must document how post-publish recomputations are managed.

## 19. Output Versioning and Atomic Publication Protect Live Data During Replay

A severe operational hazard: running a historical replay that **writes directly into live production summary tables**.

~~~text
Production report v1 (finalized)
      |
      +-- Replay job executes DELETE + INSERT directly
                |
                +-- job fails mid-way
                      -> users observe partial or mixed-version data
~~~

Separate **compute** from **publication**:

1. Assign a distinct `replayRunId`; never reuse old job attempt IDs.
2. Read immutable sources and pinned rules/references.
3. Write outputs to an isolated **staging** namespace.
4. Reconcile counts, sums, checksums, side outputs, and manifests.
5. Mark staging ready; publish **atomically per storage capabilities**, e.g., flipping a pointer to the committed snapshot.
6. When replacing reports, retain old versions and create a new revision/commit ID with lineage.
7. Make publish retries idempotent; never spawn endless new report versions due to lost ACKs.

### Different Sink Types

| Sink | Replay Handling |
|---|---|
| File/object store | Write under new prefix/version; commit manifest/pointer once all files complete |
| Database upsert | Key by `(reportId,revision,groupKey)` with transactional/conditional writes |
| Append-only changelog | Correction events with stable IDs, sequences, and retract/add semantics |
| External payment/notification API | Isolate analytical replays from side effects; enforce idempotency keys and permissions |
| Streaming dashboard | Upsert current state while retaining audit revisions per correction |

Per-record transactions **do not** make an entire multi-row report atomic. Define atomicity at **the logical result granularity**.

## 20. Crash Matrix: Right Ordering Still Needs Idempotency

| Failure Timing | Risk | Prevention |
|---|---|---|
| Source read, before staging write | Replay from safe position | Never commit source early |
| Half of staging outputs written | Incomplete publication | Staging manifests + atomic finalization |
| Sink committed, checkpoint uncommitted | Replay writes duplicates | Idempotent output keys/revisions/transactions |
| Checkpoint advanced, sink uncommitted | Dropped outputs | Coordinated checkpoint/commit protocols |
| Quarantine write fails | Bad records dropped unaudited | Contract-mandated side-output commits |
| Rule artifact mutated mid-run | One report mixes two logic sets | Pin effective config/artifacts pre-run |
| Reference CDC lags | Joins diverge on replay | Versioned snapshots/history, correction policies |
| Worker rebalance | Dual workers write concurrently | Fencing/generations and state restoration |
| Source retention expired | Missing bytes to recompute | Archives/backfills or report unavailable |
| Manifest marked `COMPLETED` early | False completion | Finalize only after sink + validation commits |

**"Exactly-once processing" must be scoped:** a broker may guarantee internal broker transactions without making external APIs/DBs atomic. Output reproducibility and idempotent side effects are **two separate problems** to solve together.

## 21. Multi-Layer Reconciliation to Locate Discrepancies

For a finite batch, an illustrative reconciliation table:

~~~text
INPUT PHYSICAL RECORDS:              10,000
  parse_invalid:                        100
  parsed_valid:                       9,900

VALID PARSED RECORDS:
  logical_duplicate:                     40
  unique_valid:                       9,860

UNIQUE VALID:
  accepted_by_rule:                   9,000
  filtered_by_rule:                     800
  pending_or_quarantined_reference:      60

AGGREGATED OUTPUT:
  current_contribution_facts:         9,000
  group_count:                           12
~~~

This table illustrates **mutually exclusive** states at a single checkpoint. If policy lets a `PENDING` fact later become `MATCHED`, never double-count it when reconciling the current snapshot.

### Key Invariants

~~~text
inputPhysicalRecords =
    parseInvalid + parsedValid

parsedValid =
    duplicatesExcluded + uniqueValid

uniqueValid =
    accepted + filtered + pendingOrQuarantined

finalAggregate(group) =
    SUM(currentContribution(uniqueEventId, group))
~~~

Adjust invariants to match **exact business rules**: for example, exploding one order into multiple line items alters grain and output counts; you cannot expect post-`flatMap` row counts to match input order counts.

### Layer-by-Layer Comparison

1. **Source integrity:** bytes/digests, snapshot versions, file/range sets.
2. **Schema:** record counts, parse failures, null/invalid distributions.
3. **Logic:** accepted/filtered/dedup/conflict counts per reason.
4. **References:** matched/unmatched counts, version/as-of consistency.
5. **Aggregates:** totals/min/max/counts, group-key universe.
6. **Outputs:** normalized rows, serialization order, hashes, revision/commit IDs.
7. **Side effects:** validly committed corrections and quarantine entries.

When outputs diverge, walking down from the source layer localizes faults cleanly instead of blindly adding retries or ignoring diffs.

## 22. Retention, Lifecycles, and Access Restrictions

Keeping inputs for reproducibility **does not** permit storing all data forever.

Retention policies must balance:

- **Audit/replay window:** must last month's or last year's reports rebuild?
- **Source purge schedules:** broker logs, DB time travel, object lifecycles.
- **Personal/sensitive data:** access rights, processing purpose, erasure requests, and regulations.
- **Encryption and key management:** storage location, who can decrypt/restore?
- **Cost:** large raw payloads, storage tiering, object dedup, compression.
- **Restore drills:** do periodic checks prove archives actually read and decrypt?
- **Rule/reference dependencies:** retaining inputs while deleting rule artifacts or historical price books still blocks replay.
- **Re-publication authority:** old code or policies may be disallowed under compliance changes.

### Tiered Storage Strategy

| Tier | Example Purpose | Conditions |
|---|---|---|
| Hot processing state | Short-term retries over hours/days | Checkpoints, state TTL, broker lag |
| Replay input archive | Reproducing reports within SLA horizon | Immutable snapshots + hashes, access-controlled |
| Audit metadata | Explaining inputs used without full raw payloads | Manifests, policy versions, counts, digests |
| Controlled deletion | Erasing data per user rights and regulations | Document reduced replay capability; never stash unauthorized copies |

When data must be legally erased, bit-for-bit historical reproduction may **no longer be permitted**. Report `REPLAY_UNAVAILABLE_DUE_TO_RETENTION` or equivalent clearly, keeping only **authorized** metadata rather than secretly copying restricted data to bypass deletion.

### Digests Can Still Be Sensitive

Hashing low-cardinality fields (like narrow status codes or known IDs) can be brute-forced. Never assume digests are anonymous. Enforce access controls, salted HMACs where suitable, log hygiene, and keep sensitive payload fields out of metric labels.

## 23. Evidence and Chain of Custody (*Audit Lineage*)

An aggregated result can carry lineage:

~~~text
Report R1
 ├── source snapshot O-71
 │    ├── file object/version A
 │    ├── file object/version B
 │    └── source schema orders-v3
 ├── reference snapshot P-42
 ├── rule artifact sales-min-v1 + digest
 ├── code artifact digest
 ├── runtime/config snapshot
 ├── excluded records + reason counts
 ├── output commit ID C-218
 └── verifier V-1: semantic MATCHED
~~~

Distinguish **knowing an artifact's path** from **still being able to read that artifact**. An audit log naming a source whose bytes expired can still explain what ran, yet cannot rebuild outputs.

### Protecting Manifests from Unintended Edits

- Allow only authorized roles/principals to create/publish run manifests.
- Store immutable versions or append-only history instead of mutating in place.
- Sign manifest/output digests when tamper evidence is required.
- Record who/what approved restatements and why.
- Separate identities for job, attempt, source snapshot, result revision, and audit verification.
- Never store secrets/API tokens in manifests; reference secret versions safely when needed.

Hashes **do not replace access control**: anyone able to alter both data and expected hashes can fake passing verification unless manifests are protected.

## 24. Case Study: Reproducing Revenue Reports After a Retroactive Price Edit

Suppose Day D's report closed at 23:59 using:

~~~text
Fact input snapshot O-71
Price reference snapshot P-42
RuleSet sales-min-v1
Code artifact A-7
Output report R1
~~~

On Day D+1, the source receives a retroactive price fix effective back into Day D, creating reference snapshot P-43. Two distinct requests arise:

### Request A: Prove R1 Computed Accurately Under Data Known at Close

- Read `O-71`, `P-42`, `sales-min-v1`, and `A-7`.
- Run in staging, reconcile counts/totals and output digests.
- On match, record a verification report linked to `R1`.
- **Do not** alter R1 merely because newer price book P-43 now exists.

### Request B: Publish an Adjusted Report Using the Newer Valid Prices

- Keep fact snapshot `O-71` per policy, select reference `P-43`.
- Explicitly decide whether to keep old rules or upgrade rules.
- Write a **new** manifest and output `R2`, recording per-group diffs and reasons.
- Publish R2 per approval/commit policy; link `supersedes R1` if applicable.
- Readers can view both R1 as-known-at and R2 restated without mixing versions.

If R2 revenue is lower, do not automatically claim R1 was buggy at publish time. R1 was a valid point-in-time snapshot while R2 is a restatement. **Accuracy always attaches to report version and semantics.**

### If E2 Was Legally Purged from Archives

Follow retention and permission policies. Never pull unauthorized copies to "force reproduction"; verify only remaining permitted metadata and explicitly report the replay limitation.

## 25. Reproducibility Metrics and Alerts

| Metric / Check | Meaning |
|---|---|
| `manifest_missing_fields_total` | Runs missing mandatory provenance |
| `input_snapshot_verification_failures_total` | Source version/hash mismatch |
| `input_snapshot_missing_objects_total` | Files/ranges no longer readable |
| `input_manifest_record_count_diff` | Record count violates manifest contract |
| `rule_artifact_resolution_failures_total` | Rule ID no longer resolves to content |
| `rule_digest_mismatches_total` | Rules mutated or canonicalization broken |
| `code_artifact_missing_total` | Image/binary needed for replay vanished |
| `reference_snapshot_missing_total` | Historical reference table unavailable |
| `replay_started_total{mode}` | Replay frequency by mode |
| `replay_finished_total{status}` | MATCHED/MISMATCHED/UNAVAILABLE |
| `replay_output_semantic_diff_total` | Outputs differ under business contract |
| `replay_output_byte_diff_total` | Bytes differ even if semantically equal |
| `replay_duration_seconds` | Recomputation duration |
| `replay_oldest_reproducible_age_days` | Actual remaining readable replay horizon |
| `report_restatement_total{reason}` | Restatements with logged causes |
| `checkpoint_state_restore_failures_total` | Streaming state restore failures |
| `output_publication_failures_total` | Partial publish / transaction errors |
| `result_idempotency_conflicts_total` | Contention on result version/keys |
| `audit_manifest_signature_failures_total` | Tampered or unverified evidence |

**Never use unbounded `eventId`, `customerId`, or `runId` as metric labels**. Per-run details belong in access-controlled audit databases, logs, or traces.

### Priority Alerts

- Source retention drops below promised audit/replay horizons.
- Rule or code artifacts referenced in manifests near garbage collection.
- Input object versions vanish while reports remain inside reproducibility SLA.
- A run marks `COMPLETED` without verifiable output digests/commits.
- Replaying identical snapshots and rules produces semantic diffs.
- A report publishes with two incompatible manifest IDs.
- Sink contains committed corrections incompatible with checkpoint/result revision state.
- Any rule set allows in-place editing without updating its ID/digest.

## 26. Reproducibility Test Matrix

| Test Case | Data / Action | Expectation |
|---|---|---|
| Same input + rule | Replay v1 twice | Identical semantic outputs and digests |
| Rule version change | v1 min100 → v2 min150 | Same input hash, different rule/output |
| Same rule ID, mutated body | Change threshold without changing ID | Digest mismatch; never treat as same rule |
| Overwritten input file | Same path, altered bytes | Input digest/version mismatch |
| Missing object | Manifest lists two files, storage holds one | Fails with reason; never publishes FULL |
| Extra record in file | New object version reusing old snapshot ID | Verification fails or forces new snapshot |
| Altered input file order | Two files with same bytes in new order | Per ordering contract: raw ordered digest differs or semantic compare |
| Overlapping input ranges | Two chunks overlap | Manifest/source positions catch double count |
| Duplicate event ID | Two facts sharing namespace/eventId | Dedup/conflict policy applies cleanly |
| Same ID, differing payload | E1 amount 100 then 200 | Conflict; never arbitrary last-arrival-wins |
| Old schema version | v1 input, v2 decoder | Uses pinned adapter or rejects unsupported |
| Numeric scale shift | 100.0 vs 100.00 | Honors decimal canonical/numeric contract |
| Floating-point parallelism | Reordered parallel `double` sum | Within defined tolerance or uses exact arithmetic |
| HashMap iteration drift | Unsorted group export | Byte check catches; sort canonically |
| Zone-less timestamps | Differing host locales/zones | Fails or applies pinned timezone rule |
| Mutable latest price API | Replay next day | Refuses reproducibility claim without pinned reference |
| Mid-batch cache refresh | Half facts use v42, half use v43 | Detects mixed reference or records per-fact provenance |
| CDC lag / retroactive edit | Old price valid time, newer commit | As-known-at vs. restated behave per contract |
| Tombstones / deletes | Active reference deleted | Historical replay honors retention/validity |
| Late fact | Event time in closed window | Versioned late policy and corrections |
| Watermark shifts | Different trigger timing/interleaving | Separates final semantics from byte trace |
| Consumer restart | Restore state + offset checkpoint | Zero lost or doubled contributions |
| Dual-partition offsets | P0/100, P1/200 | Never treats 200 as global cursor |
| Compaction offset gaps | `end-start` != record count | Never derives counts from offset deltas |
| Crash after sink write | Replay event | Idempotent upsert/correct aggregate |
| Checkpoint before sink | Crash at fault window | Zero lost output under accepted protocol |
| Half-staged outputs | Job fails mid-write | Never publishes half results |
| Quarantine sink failure | Invalid record unaudited | Never marks full success if side output required |
| Worker rebalance | Stale owner keeps writing | Fencing/conditional writes block |
| Dynamic flag change | Config changes mid-run | Pin snapshot or record per-fact decision version |
| Missing code artifact | Image expired from registry | Reports REPLAY_UNAVAILABLE; never fabricates results |
| Revoked storage access | Permissions properly removed | Never bypasses security controls |
| Right-to-delete | Payload purged per policy | Downgrades reproduction level and discloses limits |
| Semantically equal, differing bytes | Reordered rows | Classifies match level accurately |
| Valid restatement | Same facts, ref v42→v43 | Creates R2, preserves lineage to R1 |
| Frozen empty input | Zero records | Empty output per contract, complete manifest |
| Idle non-final source | Temporary pause in messages | Never treats source as ended |

### Invariant Checks

For a finite input snapshot with **mutually exclusive state definitions**:

~~~text
expectedSourcePositions = consumedSourcePositions (per manifest)
verifiedInputDigest = declaredInputDigest

parsedValid + parseInvalid = physicalInputRecords
uniqueValid + duplicatesExcluded = parsedValid
accepted + filtered + pendingOrQuarantined = uniqueValid

aggregate(groups) = SUM(current contributions of unique accepted facts)
committedOutputDigest = declaredOutputDigest
replaySemanticResult = originalSemanticResult
    WHEN all semantic dependencies are identical
~~~

Adapt equations if `flatMap` changes grain, joins multiply rows, or windows emit retractions/corrections. Never validate only at the pipeline tail while missing lost sources or chunks upstream.

## 27. Common Mistakes

1. **Storing only final totals:** impossible to tell which facts produced the numbers.
2. **Storing only source paths without object versions/digests:** files get overwritten.
3. **Storing only "read topic orders"** without exact topic/partition/offset ranges.
4. **Treating consumer offsets as global timestamps:** fails across multiple partitions.
5. **Treating fetched positions as committed positions:** crashes drop events.
6. **Treating checkpoints as long-term archives:** logs/checkpoints have short retention.
7. **Allowing in-place edits under the same rule ID:** IDs stop guaranteeing identical formulas.
8. **Pinning only a Git commit hash:** effective configs, libraries, and remote flags can still change.
9. **Leaving schemas/parsers unversioned:** old inputs fail to decode on replay.
10. **Failing to pin reference lookups:** latest API calls shift outputs on identical facts.
11. **Calling every temporal join a latest lookup:** as-of and as-known-at differ cleanly.
12. **Using `Instant.now()` inside rules without a frozen cutoff:** replays depend on clock time.
13. **Writing files in `HashMap` iteration order:** byte hashes drift randomly.
14. **Using `double` and expecting identical parallel reduce sums:** unguaranteed.
15. **Saving hashes without keeping source bytes:** digests alone cannot recompute data.
16. **Hashing normalized data without versioning normalizers:** identical bytes yield different logical digests.
17. **Using `end-start` offsets as event counts:** breaks under gaps, compaction, and transactions.
18. **Reconciling only grand totals without groups/reasons:** errors cancel out.
19. **Forgetting duplicate/event identities:** replays double-count.
20. **Dropping quarantine/side outputs:** cannot explain why records disappeared.
21. **Running replays straight into production sinks:** corrupts or wipes live outputs.
22. **Marking publication complete before atomic commit:** users observe half-written data.
23. **Assuming broker-internal exactly-once covers external APIs:** no automatic cross-system transaction exists.
24. **Purging code/rule/reference artifacts inside promised retention windows:** breaks replay when needed.
25. **Keeping sensitive payloads indefinitely "for easier auditing":** violates privacy/security rules.
26. **Treating SHA-256 as tamper-proof truth:** unprotected manifests/hashes can both be forged.
27. **Conflating historical verification with restatements:** one verifies past snapshots; the other intentionally updates outputs.
28. **Calling byte differences business errors:** may simply reflect serialization or row ordering.
29. **Calling semantic equality byte-identical:** wrong when signatures or file hashes are verified.
30. **Hiding reduced replay capability after legal data deletion:** misleads users about audit evidence.

## 28. Checklist for Implementing Result Reproducibility

- [ ] Chosen reproducibility tier: semantic, byte-identical, as-known-at, or restatement.
- [ ] Every run carries a `runId` and immutable **input snapshot/source-range manifest**.
- [ ] Input versions remain accessible throughout the committed retention horizon.
- [ ] Content digests, byte sizes, expected record counts, and full object/range coverage are verified.
- [ ] For streams, exact topic/partition/start/endNextOffset and source/log identities are persisted.
- [ ] If stateful, checkpoints align source positions with keyed/window/dedup/reference state.
- [ ] Both `ruleSetId` **and** immutable rule contents/digests are pinned.
- [ ] Schema/decoder, code artifact, dependency, and effective semantic config versions are captured.
- [ ] Reference snapshots/histories and temporal lookup policies are documented.
- [ ] All time-dependent logic specifies ZoneId, calendars, watermarks/lateness, and cutoffs.
- [ ] Numeric precision/rounding/overflow/null/conflict/dedup policies are versioned.
- [ ] If byte-identical outputs are required, canonical row order, encoding, decimal, and metadata policies exist.
- [ ] External APIs/feature flags preserve versions or responses/provenance needed to recompute.
- [ ] Verification classifies MATCHED, SEMANTIC_MATCHED, DIFF, and REPLAY_UNAVAILABLE with reasons.
- [ ] Reconciliation spans inputs, parsing, dedup, filtering, joins, aggregations, and side outputs.
- [ ] Replays execute in isolated staging without triggering unwanted external side effects.
- [ ] Publication uses transactions/versions/atomic pointers and idempotency.
- [ ] Corrections/restatements publish new revisions while preserving lineage to prior reports.
- [ ] Unified retention aligns raw data, normalized data, rules, schemas, code, and references.
- [ ] Access controls, encryption, data deletion handling, and manifest change audits are enforced.
- [ ] Tested restoration/replay across crashes, rebalances, CDC lag, late events, backdated references, and log expiry.
- [ ] Reproducibility horizon is monitored with alerts before required artifacts expire.
- [ ] Golden datasets and independent reference implementations validate contract versions.
- [ ] `COMPLETED` is never emitted while inputs, rules, outputs, or mandatory side outputs lack commits.

**Takeaways:** **Reproducing results** requires far more than "rerunning the program." It demands **well-defined, still-accessible inputs, immutable rule versions, point-in-time references and schemas, compatible compute environments, and manifests proving committed outputs**. In **DATA_PROCESSING**, this discipline explains why a fact was filtered, why a window total changed, separates historical audits from restatements, and lets batch/streaming pipelines replay safely without dropping or double-counting data.
