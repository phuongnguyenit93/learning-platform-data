# Provenance Tracking and Migration Result Verification

In the **Schema Evolution** chapter of **Data-Oriented Programming (DOP)**, changing a schema is more than renaming a column or converting JSON from version 1 to version 2. When a live system holds millions of records, migration also raises two vital questions:

1. **Where did the new value come from?** Which source record, schema version, transformation rule, lookup table, and migration run produced it?
2. **How do we prove the new data is right?** Are all records accounted for, free of duplicates or broken relationships, converted to the right units and business meanings, and auditable months later?

If you simply write target records and mark "migration succeeded," you might discover too late that `currency` was guessed wrong, events sharing IDs overwrote each other, or part of a batch was skipped after a worker crash. Without knowing which source produced which target record, fixing and recovering data becomes very costly.

**Provenance tracking** (*provenance* or *data lineage*) provides evidence of data's origin and path. **Migration result verification** (*migration verification/reconciliation*) validates outputs against invariants and independent evidence sources. Together they complement each other: provenance answers "why and from where," while verification answers "accurately and completely converted?"

This lesson belongs to the `DATA_ORIENTED_PROGRAMMING` module: explicit contracts, minimizing uncontrolled mutable state, separating processing from data models, while considering memory layout, locality, ECS, batching, and SIMD where fitting. Primary examples use **TypeScript/Node.js**, paired with illustrative SQL and operational workflows for live systems. Illustrative numbers must not be treated as production benchmarks.

**After this lesson**, you will be able to: design a migration run manifest; preserve lineage at run, batch, row, and field levels; freeze source, code, and reference-data versions; define count, identity, content, and relational invariants; perform reconciliation independent of the conversion algorithm; handle batching, retries, CDC, cutover, and rollback; and manage auditing, security, retention, and performance.

## 1. A Correct Migration Is an Evidence-Backed Transformation

Consider migrating from schema `S1` to `S2`. Expressed simply:

\[
T_{v,r}:S_1\longrightarrow S_2
\]

where `v` is the **transformation rule version** and `r` is the **reference-data snapshot** (mappings, catalogs, exchange rates, timezone rules, or business configs) used for that run.

For a source record `x`, the transform yields:

\[
y = T_{v,r}(x).
\]

To remain auditable, the system must retain enough evidence to determine:

- Which source, snapshot, and schema version `x` belonged to;
- Which exact version/commit/artifact `T` was;
- Which immutable lookup snapshot `r` was used;
- Which target and key `y` was written to;
- Which run (`runId`), timestamp, and verification outcome applied;
- If `x` was skipped, merged, or split, which contract rule governed that decision.

```mermaid
flowchart TD
    S["Source snapshot S1"] --> T["Transform version T"]
    R["Reference-data snapshot R"] --> T
    T --> O["Staging target S2"]
    S --> L["Provenance / lineage"]
    R --> L
    T --> L
    O --> L
    S --> V["Independent reconciliation"]
    O --> V
    L --> V
    V -->|"PASS"| C["Cutover / commit"]
    V -->|"FAIL"| F["Quarantine / repair / rerun"]
```

A **successful migration** means more than zero thrown exceptions. It requires full scope coverage, upheld invariants, verified outputs, and explicit operational sign-off before applications switch to the new schema.

## 2. Distinguishing Provenance, Lineage, Audit Logs, and Verification

Related concepts that are not interchangeable:

| Concept | Question answered | Example |
|---|---|---|
| **Provenance** | Where did this record or field originate? | `price.currency` came from rule `currency-rule-17` |
| **Lineage** | Which transforms and stores did data pass through? | Source V1 → normalize → enrich → target V2 |
| **Migration manifest** | Which run, with which input/code/rule versions? | `run-2026-12-a`, source snapshot, code digest |
| **Audit log** | Who did what, when, with which decision/state? | Operator approved cutover, recorded timestamp |
| **Verification** | Does the output satisfy required invariants? | No missing IDs, monetary sums right per unit |
| **Monitoring** | Did issues arise during the run or post-cutover? | Backfill lag, mismatches, dead-letter counts |

A log saying "worker X ran at 10:00 and succeeded" cannot replace record-level lineage. Conversely, a `sourceId` in the target does not prove the entire dataset migrated. **Both levels of evidence must coexist**.

Provenance does not guarantee source data was valid. If the source had wrong currency units or an approved mapping was wrong, lineage helps trace the root cause, yet outputs remain business-wrong. **Origin evidence and correctness evidence are two distinct layers.**

## 3. Choosing Provenance Granularity

Not every output byte needs its own trace. Choose among these levels:

### Run-Level

A manifest records `runId`, data scope, source snapshot, transform version, reference rules, start/end times, and verification results.

### Batch/Chunk-Level

Records `chunkId`, key range / snapshot cursor, read/written/rejected counts, checksums/fingerprints, retries, and checkpoints. Useful for resuming from failures and isolating mismatches.

### Row-Level

Records `sourceSystem + sourceRecordId → targetSystem + targetRecordId`, schema versions, hashes/fingerprints, and status `MIGRATED`/`REJECTED`. For `1→N` or `N→1` changes, use a many-to-one/many-to-many edge table rather than a single `sourceId` column on the target.

### Field-Level

Tracks high-risk fields: which rule produced `target.currency`, which columns summed into `target.total`, or which timezone rule version governed `target.timestampUtc`. You need not duplicate every value if mappings and versions remain durably resolvable.

| Level | Storage/observability cost | Especially valuable when |
|---|---|---|
| Run | Low | Operations, pipeline reproducibility |
| Batch | Medium | Retries, checkpoints, incremental reconciliation |
| Row | Can be large | Investigating bad records, full traceability |
| Field | Can be very large | Enrichment, multi-source joins, regulatory audits |

**Choose based on risk and traceability requirements.** For a million simple records, storing a manifest plus row-level edges and standardized field mappings can beat storing 30 traces per field. For financial or regulated data, granularity and retention may need to be stricter.

## 4. A Lineage Graph, Not Just One Source ID

For `1→1` transforms, one target record can point to one source record. Yet schema evolution is often richer:

```text
Case 1: 1 → 1 structural change
  LegacyOrder#A  ──convert──> OrderV2#A

Case 2: 1 → N split
  LegacyUser#B   ──split───> Profile#B
                  └────────> Preferences#B

Case 3: N → 1 merge
  Invoice#C ─┐
  Payment#P ─┼──join/aggregate──> Settlement#S
  Refund#R  ─┘
```

Graph thinking:

- **Nodes** represent sources, targets, schema versions, snapshots, transform artifacts, or reference-data snapshots.
- **Edges** represent reads, filters, normalizations, joins, splits, merges, copies, or skip decisions.
- **Edge metadata** holds `runId`, rules, `transformVersion`, scope, and data quality flags.

If one target derives from three sources, storing one `sourceId` drops the other two. If one source splits into two targets, storing only the final `targetId` hides half the transformation.

**Never use physical offsets as durable IDs.** In ECS chunks or SoA arrays, entities move during compaction. Lineage needs persistent IDs and explicit mappings from logical IDs to runtime slots during loads/saves, never treating dense indices as permanent identities.

## 5. Running Example: Attaching Currency to a Price Field

A legacy system stores price records:

```ts
type LegacyPriceV1 = Readonly<{
  schemaVersion: 1;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  amountMinor: number;
  capturedAtMs: number;
}>;
```

`amountMinor` is an **integer in the minor unit of the currency active when the record was created**. However, V1 **did not store the currency code**. V2 wants:

```ts
type Money = Readonly<{
  currency: "VND" | "USD";
  minorUnits: number;
}>;

type PriceV2 = Readonly<{
  schemaVersion: 2;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  capturedAtMs: number;
  price: Money;
  provenance: Readonly<{
    sourceSchemaVersion: 1;
    sourceSnapshotId: string;
    sourceDigest: string;
    migrationRunId: string;
    transformVersion: string;
    ruleSnapshotId: string;
    currencyRuleId: string;
  }>;
}>;
```

**You cannot infer `currency` from `amountMinor` alone.** The number `5000` is ambiguous without knowing whether it means 5,000 VND or 5,000 US cents. If a store switched currencies over time, looking up `tenantId → current currency` is wrong for historical records.

This example requires an **effective-time currency rule snapshot**, validated independently of migration. Without a matching rule, quarantine the record or await enrichment; **never assign a default** just to make reconciliation counts match.

### Field Mapping Table

| Target V2 | Source | Transformation | Evidence |
|---|---|---|---|
| `sourceSystem` | `V1.sourceSystem` | Validated copy | Source key |
| `recordId` | `V1.recordId` | Validated copy | Source key |
| `tenantId` | `V1.tenantId` | Copy | V1 snapshot |
| `capturedAtMs` | `V1.capturedAtMs` | Copy, keep UTC epoch ms | V1 snapshot |
| `price.minorUnits` | `V1.amountMinor` | Copy **without altering value** | V1 fingerprint |
| `price.currency` | Rule matching tenant **and timestamp** | Enrichment, never guessed | Rule ID + rule snapshot |
| `provenance.*` | Run manifest, source, and rules | Attach lineage | Run ID, version, digest |

**Important:** this **attaches a currency code** rather than performing FX conversion. Converting VND to USD would require exchange rates, effective dates, rounding rules, and adjusted reconciliation checks.

## 6. Minimum Evidence for a Single Run

A `migration manifest` should store:

| Field | Meaning |
|---|---|
| `runId` | Unique run identifier |
| `migrationName`, `transformVersion` | Program/rules executed |
| `codeDigest` | Digest of deployed artifact or commit |
| `sourceSchemaVersion`, `targetSchemaVersion` | Both data contracts |
| `sourceSnapshotId`, `sourceWatermark` | Consistent source set processed |
| `referenceSnapshotId`, `referenceDigest` | Immutable mappings/lookups |
| `selectionPredicate` or `range` | Authorized migration scope |
| `startedAt`, `finishedAt` | Execution times (distinct from event time) |
| `sourceCount`, `targetCount`, `rejectedCount` | Reconciliation accounting |
| `verificationReportId`, `status` | PASS/FAIL evidence and approver |
| `operator/actor` | Triggering person or automation, if applicable |

Do not store mutable labels like `"main"` or `"latest-rules"`: labels drift in the future. Store **immutable identifiers** (artifact digests, protected snapshot IDs/versions) with every run.

**Two distinct clocks:** `capturedAtMs` belongs to source business data; `startedAt/finishedAt` record job execution time. Never overwrite event timestamps to "mark as migrated," which corrupts data semantics.

### Suggested Run Lifecycle States

```text
PLANNED
  → SNAPSHOT_READY
  → BACKFILLING
  → VERIFYING
  → VERIFIED
  → CUTOVER
  → COMPLETED

Error at any step → FAILED / QUARANTINED / ROLLED_BACK
```

Transitioning from `BACKFILLING` to `VERIFIED` must be a **gated transition**: all needed chunks committed, zero blocking errors remain, reconciliation reports pass, and reference sources stayed pinned.

## 7. Snapshots and Reproducibility Are Part of Provenance

To rerun and obtain identical outputs, keeping `sourceId` is not enough. You must know **which version of the data existed at run time**.

Suppose `order-7` updates after migration starts. If Worker A reads the old version and Worker B reads the new version, matching `sourceCount` does not prove both saw the same dataset. Proper snapshot/transaction isolation, versioned exports, or ordered checkpoints+CDC establish clear source boundaries.

An ideal transform is a **deterministic function**:

\[
y=T(x,\ \text{ruleSnapshot},\ \text{transformVersion}).
\]

Keep hidden sources of non-determinism out of outputs:

- `Date.now()` used as event time without a contract;
- querying "live latest" exchange-rate APIs inside loops;
- unspecified `Map`/DB iteration order affecting outputs;
- unseeded randomness;
- unrecorded environment-dependent timezone libraries/rules.

If recording `migratedAt`, place it in **run metadata** or a separate audit field—never in place of business timestamps.

### Source Hashes Do Not Create Snapshots

Digests detect changes **relative to the bytes hashed**, yet if a source mutates and the job hashes only after reading the new state, the digest still "matches" the new version. Pair hashes with **snapshot identities, isolation, and manifests**. Also distinguish hashes of raw wire bytes from hashes of **canonicalized** structures; both prove different scopes.

## 8. Multi-Layer Verification, Not Just Row Counting

A trustworthy migration checks multiple layers:

| Layer | Key invariant | Bugs caught |
|---|---|---|
| **Coverage** | Every in-scope source is processed or listed as rejected | Skipped chunks, bad cursors |
| **Uniqueness** | Source keys never duplicate outside contract | Duplicate writes on retry |
| **Cardinality** | `1→1`: exactly one target per valid source | Dropped/extra rows |
| **Structural** | Target satisfies V2 schema, required fields, types | Records missing currency |
| **Semantic** | Values preserve meaning or transform per rule | Wrong currency, unit, timezone |
| **Referential** | Foreign keys and entity links remain valid | Orphans, wrong ID mappings |
| **Aggregates** | Sums in **same unit**, group, and time window | Arithmetic bugs, dropped groups |
| **Provenance** | Every target traces to source, code, and rule snapshot | Unreproducible outputs |
| **Operational** | Checkpoints, CDC, cutover, retries keep integrity | Dual-write divergence |

100 sources yielding 100 targets proves little on its own: one source could be duplicated while another vanished. Matching monetary totals can hide two swapped transactions. **Row counts and aggregates are supporting checks only**.

### Calculate Transformation Cardinality Accurately

For `1→1` in the price example, `targetCount = validSourceCount` holds. When splitting one record into two outputs or merging many sources into one target, **do not assert equal row counts**. Define `expectedEdges` and matching key/relationship invariants instead.

## 9. TypeScript: Source, Rules, and Immutable Context Models

Code in Sections 9 through 12 forms **one Node.js TypeScript module**. It prioritizes verifiability, using `node:crypto` for fingerprints and `node:assert/strict` for tests. Untrusted inputs start as `unknown` at the boundary and become `LegacyPriceV1` only after validation.

```ts
import { createHash } from "node:crypto";
import assert from "node:assert/strict";

type Currency = "VND" | "USD";

type LegacyPriceV1 = Readonly<{
  schemaVersion: 1;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  amountMinor: number;
  capturedAtMs: number;
}>;

type CurrencyRule = Readonly<{
  ruleId: string;
  tenantId: string;
  currency: Currency;
  validFromMs: number; // Inclusive.
  validUntilMs: number | null; // Exclusive; null = unbounded.
}>;

type RuleSnapshot = Readonly<{
  snapshotId: string;
  rules: ReadonlyArray<CurrencyRule>;
}>;

type RunContext = Readonly<{
  runId: string;
  sourceSnapshotId: string;
  ruleSnapshotId: string;
  transformVersion: "price-v1-to-v2@1";
}>;

type PriceV2 = Readonly<{
  schemaVersion: 2;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  capturedAtMs: number;
  price: Readonly<{
    minorUnits: number;
    currency: Currency;
  }>;
  provenance: Readonly<{
    sourceSchemaVersion: 1;
    sourceSnapshotId: string;
    sourceDigest: string;
    migrationRunId: string;
    transformVersion: string;
    ruleSnapshotId: string;
    currencyRuleId: string;
  }>;
}>;

const TOKEN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function requireToken(value: unknown, field: string): string {
  if (typeof value !== "string" || !TOKEN.test(value)) {
    throw new Error(field + ": invalid identifier");
  }
  return value;
}
```

Here, tokens use a restricted ASCII character set to reduce ambiguity in composite IDs and logs. This is **not** a universal rule: if a domain uses Unicode IDs, define explicit normalization and comparison rules. TypeScript's `Readonly` does not enforce runtime immutability over DB/network inputs; snapshots must be guaranteed by infrastructure and process.

## 10. Source Validation and Deterministic Record Fingerprinting

The goal is rejecting structurally invalid sources **before** creating targets. `amountMinor` is a non-negative safe integer; `capturedAtMs` is a safe integer in UTC milliseconds. The code also rejects `-0` on `amountMinor` so zero has one canonical wire form.

```ts
function parseV1(input: unknown): LegacyPriceV1 {
  if (!isRecord(input)) {
    throw new Error("Source must be an object");
  }
  const keys = [
    "schemaVersion", "sourceSystem", "recordId",
    "tenantId", "amountMinor", "capturedAtMs"
  ];
  if (Object.keys(input).length !== keys.length ||
      keys.some((key) =>
        !Object.prototype.hasOwnProperty.call(input, key))) {
    throw new Error("Source fields do not match V1");
  }
  if (input.schemaVersion !== 1) {
    throw new Error("Unsupported source schemaVersion");
  }

  const sourceSystem = requireToken(
    input.sourceSystem, "sourceSystem"
  );
  const recordId = requireToken(input.recordId, "recordId");
  const tenantId = requireToken(input.tenantId, "tenantId");

  if (typeof input.amountMinor !== "number" ||
      !Number.isSafeInteger(input.amountMinor) ||
      input.amountMinor < 0 ||
      Object.is(input.amountMinor, -0)) {
    throw new Error("Invalid source amountMinor");
  }
  if (typeof input.capturedAtMs !== "number" ||
      !Number.isSafeInteger(input.capturedAtMs) ||
      input.capturedAtMs < 0) {
    throw new Error("Invalid capturedAtMs");
  }

  return {
    schemaVersion: 1,
    sourceSystem,
    recordId,
    tenantId,
    amountMinor: input.amountMinor,
    capturedAtMs: Object.is(input.capturedAtMs, -0)
      ? 0 : input.capturedAtMs
  };
}

function sourceKey(row: LegacyPriceV1): string {
  // Use JSON tuple to avoid ambiguity when concatenating ID strings.
  return JSON.stringify([row.sourceSystem, row.recordId]);
}

function sourceDigest(row: LegacyPriceV1): string {
  // Fingerprint of validated V1, NOT hash of raw bytes
  // originally sent by source system.
  const canonical = JSON.stringify([
    "legacy-price-v1",
    row.sourceSystem,
    row.recordId,
    row.tenantId,
    row.amountMinor,
    row.capturedAtMs
  ]);
  return createHash("sha256")
    .update(canonical, "utf8")
    .digest("hex");
}
```

**Digest definitions must be versioned.** One object can serialize into different bytes depending on field order, Unicode normalization, numeric formatting, and library versions. This example fixes **JSON tuple order and types** solely for validated V1 data; across multiple languages, define an independent canonical byte format with golden vectors.

**Digests are not signatures**; they do not prove source authenticity or anonymize data. For small-domain IDs, observers can guess inputs and recompute hashes; evaluate access control, retention, HMACs/signatures, and audit log protection if your threat model requires it.

## 11. Historical Rule Snapshots and Deterministic Migration

A shop may use VND before `t0` and USD from `t0` onward. Rules use half-open intervals `[validFromMs, validUntilMs)`; at the exact boundary, only the new rule applies.

```ts
function ruleAt(
  source: LegacyPriceV1,
  snapshot: RuleSnapshot
): CurrencyRule {
  const matches = snapshot.rules.filter((rule) => {
    if (!Number.isSafeInteger(rule.validFromMs) ||
        rule.validFromMs < 0 ||
        (rule.validUntilMs !== null &&
          (!Number.isSafeInteger(rule.validUntilMs) ||
           rule.validUntilMs <= rule.validFromMs))) {
      throw new Error("Invalid historical currency rule");
    }
    return rule.tenantId === source.tenantId &&
      source.capturedAtMs >= rule.validFromMs &&
      (rule.validUntilMs === null ||
       source.capturedAtMs < rule.validUntilMs);
  });
  if (matches.length !== 1) {
    throw new Error(
      "Expected exactly one currency rule for source record"
    );
  }
  return matches[0];
}

function migrateOne(
  raw: unknown,
  snapshot: RuleSnapshot,
  run: RunContext
): PriceV2 {
  if (snapshot.snapshotId !== run.ruleSnapshotId) {
    throw new Error("Rule snapshot mismatch");
  }
  const source = parseV1(raw);
  const rule = ruleAt(source, snapshot);
  if (rule.currency !== "VND" && rule.currency !== "USD") {
    throw new Error("Unsupported currency");
  }

  return {
    schemaVersion: 2,
    sourceSystem: source.sourceSystem,
    recordId: source.recordId,
    tenantId: source.tenantId,
    capturedAtMs: source.capturedAtMs,
    price: {
      minorUnits: source.amountMinor, // No FX conversion!
      currency: rule.currency
    },
    provenance: {
      sourceSchemaVersion: 1,
      sourceSnapshotId: run.sourceSnapshotId,
      sourceDigest: sourceDigest(source),
      migrationRunId: run.runId,
      transformVersion: run.transformVersion,
      ruleSnapshotId: snapshot.snapshotId,
      currencyRuleId: rule.ruleId
    }
  };
}
```

In production, **validate the entire rule snapshot from an approved source**: valid currency codes, unique rule IDs, valid intervals, zero overlapping intervals per tenant, and full coverage across the source scope. The code above checks intervals during scanning and catches **0 or >1 matching rules per migrated record**, yet does not replace auditing the entire rule table upfront.

If a snapshot gets an arbitrary `snapshotId` while contents mutate in place, reproducibility breaks. Use immutable artifacts, verified digests, or retention-protected storage versions.

## 12. Record Reconciliation: Do Not Just Re-Call the Migration Function

If a verifier simply runs `migrateOne(source)` a second time and compares outputs, **both runs can share the exact same business bug**. Combine:

1. **Independent column invariants:** ID, minor-unit amount, and timestamp stay identical.
2. **Provenance invariants:** matching run, snapshot, digest, and rule ID.
3. **Coverage/uniqueness:** zero missing or duplicate source keys.
4. **Independent oracle:** domain-expert-approved golden cases, SQL/dataset reconciliation, or a separate implementation.

The snippet below verifies field and lineage invariants. Because it reuses `ruleAt`, it is **not yet a fully independent oracle for currency rules**; subsequent sections add golden cases and external reconciliation.

```ts
type CheckReport = Readonly<{
  passed: boolean;
  sourceCount: number;
  targetCount: number;
  verifiedCount: number;
  issues: ReadonlyArray<string>;
}>;

function verifyMigration(
  sourceInputs: ReadonlyArray<unknown>,
  targets: ReadonlyArray<PriceV2>,
  rules: RuleSnapshot,
  run: RunContext
): CheckReport {
  const issues: string[] = [];
  const addIssue = (message: string) => {
    // Production should keep full counters + bounded samples.
    if (issues.length < 100) issues.push(message);
  };

  if (rules.snapshotId !== run.ruleSnapshotId) {
    addIssue("Rule snapshot differs from run manifest");
  }
  const sourceByKey = new Map<string, LegacyPriceV1>();
  for (const raw of sourceInputs) {
    try {
      const source = parseV1(raw);
      const key = sourceKey(source);
      if (sourceByKey.has(key)) {
        addIssue("Duplicate source key");
      } else {
        sourceByKey.set(key, source);
      }
    } catch {
      addIssue("Invalid source row");
    }
  }

  const seenTargets = new Set<string>();
  let verifiedCount = 0;
  for (const target of targets) {
    // At production boundary: validate V2 schema before
    // passing untrusted data into this typed verifier.
    const key = JSON.stringify([
      target.sourceSystem, target.recordId
    ]);
    if (seenTargets.has(key)) {
      addIssue("Duplicate target key");
      continue;
    }
    seenTargets.add(key);

    const source = sourceByKey.get(key);
    if (!source) {
      addIssue("Target without matching source");
      continue;
    }

    try {
      const rule = ruleAt(source, rules);
      const p = target.provenance;
      const correct =
        target.schemaVersion === 2 &&
        target.tenantId === source.tenantId &&
        target.capturedAtMs === source.capturedAtMs &&
        target.price.minorUnits === source.amountMinor &&
        target.price.currency === rule.currency &&
        p.sourceSchemaVersion === 1 &&
        p.sourceSnapshotId === run.sourceSnapshotId &&
        p.sourceDigest === sourceDigest(source) &&
        p.migrationRunId === run.runId &&
        p.transformVersion === run.transformVersion &&
        p.ruleSnapshotId === run.ruleSnapshotId &&
        p.currencyRuleId === rule.ruleId;

      if (!correct) {
        addIssue("Target differs from required invariants");
      } else {
        verifiedCount++;
      }
    } catch {
      addIssue("Cannot verify mapping or target");
    }
  }

  for (const key of sourceByKey.keys()) {
    if (!seenTargets.has(key)) {
      addIssue("Source without corresponding target");
    }
  }
  if (sourceInputs.length !== targets.length) {
    addIssue("Source/target count mismatch");
  }
  return {
    passed: issues.length === 0,
    sourceCount: sourceInputs.length,
    targetCount: targets.length,
    verifiedCount,
    issues
  };
}
```

**Production note:** this demonstrates checks over schema-validated V2 objects in memory. Untrusted target rows might lack `provenance`; decoders/schema validators must reject them **before** calling the verifier, or an outer structural check must catch them. At hundreds of millions of rows, stream by key/chunk instead of loading everything into a `Map`.

## 13. Golden Cases and Deliberate Fault Injection

To test independently of rule selection logic, establish **pre-approved business ground truth**. For instance, `shopA` used VND for `capturedAtMs < t0` and USD from `t0`; `shopB` always used USD within the snapshot.

```ts
const t0 = 1_760_000_000_100;
const rules: RuleSnapshot = {
  snapshotId: "currency-rules-2026q4-v7",
  rules: [
    {
      ruleId: "shopA-before",
      tenantId: "shopA",
      currency: "VND",
      validFromMs: 0,
      validUntilMs: t0
    },
    {
      ruleId: "shopA-after",
      tenantId: "shopA",
      currency: "USD",
      validFromMs: t0,
      validUntilMs: null
    },
    {
      ruleId: "shopB-all",
      tenantId: "shopB",
      currency: "USD",
      validFromMs: 0,
      validUntilMs: null
    }
  ]
};

const run: RunContext = {
  runId: "run-042",
  sourceSnapshotId: "legacy-export-2026-12-13-a",
  ruleSnapshotId: rules.snapshotId,
  transformVersion: "price-v1-to-v2@1"
};

const rawSources: unknown[] = [
  {
    schemaVersion: 1,
    sourceSystem: "billing",
    recordId: "price101",
    tenantId: "shopA",
    amountMinor: 5000,
    capturedAtMs: t0 - 1
  },
  {
    schemaVersion: 1,
    sourceSystem: "billing",
    recordId: "price102",
    tenantId: "shopA",
    amountMinor: 2500,
    capturedAtMs: t0
  },
  {
    schemaVersion: 1,
    sourceSystem: "billing",
    recordId: "price103",
    tenantId: "shopB",
    amountMinor: 1999,
    capturedAtMs: t0 + 100
  }
];

const migrated = rawSources.map(
  (source) => migrateOne(source, rules, run)
);

assert.deepStrictEqual(
  migrated.map((item) => item.price.currency),
  ["VND", "USD", "USD"]
);
assert.deepStrictEqual(
  migrated.map((item) => item.price.minorUnits),
  [5000, 2500, 1999]
);
assert.equal(verifyMigration(
  rawSources, migrated, rules, run
).passed, true);

// Inject fault: alter price while preserving lineage.
const altered = [...migrated];
altered[0] = {
  ...altered[0],
  price: { ...altered[0].price, minorUnits: 9000 }
};
assert.equal(verifyMigration(
  rawSources, altered, rules, run
).passed, false);

// Never guess currency for a tenant lacking a rule.
assert.throws(() => migrateOne({
  schemaVersion: 1,
  sourceSystem: "billing",
  recordId: "unknown1",
  tenantId: "shopMissing",
  amountMinor: 10,
  capturedAtMs: t0
}, rules, run));
```

**Value of golden cases:** exact boundary `t0`, two currencies, and historical intervals are **verified independently** of the algorithm. If code accidentally changes `<` to `<=`, the `capturedAtMs=t0` test catches it. Add cases for missing rules, overlapping rules, invalid timestamps, duplicate sources, post-read source mutation, and mismatched `ruleSnapshotId`.

## 14. Aggregates, Hashes, and Sampling: Know the Limits

Large systems layer multiple reconciliation techniques:

| Technique | Catches | Cannot prove |
|---|---|---|
| Row counts | Missing/extra total volume | Two records swapped |
| Counts by tenant/date/status | Distribution drift | Value swap between two rows in same group |
| Sum of `minorUnits` per currency | Arithmetic drift within one currency | Equal-and-opposite errors canceling out |
| Min/max, null count, distinct count | Some range/domain bugs | Every per-row error |
| Hash of canonical representation | Data differs from same-format baseline | Business meaning, source trustworthiness |
| Hash by chunk/key range | Pinpoints mismatch region | Root cause details automatically |
| Stratified sampling | Bugs in targeted risk cohorts | Whole-population perfection |
| 1→1 ID checks | Drops/duplicates/swaps | Systematic rule error across all rows |

**Never sum money across different currencies** and call it a "financial total." `5000 VND + 2500 USD` has no meaningful sum without exchange rates and timestamps. Group by `currency` to reconcile minor units and counts, backed by field-level checks and golden cases.

### Hashes Require Canonical Byte Specifications

With XOR checksums or summed per-row hashes, multiple edits can cancel out or collide. Cryptographic digests like SHA-256 reduce practical collision risk, yet **cannot replace a semantic oracle or prove sources weren't altered before hashing**. When hashing a dataset:

- pick exact included fields;
- fix schema/version, UTF-8 encoding, nulls, numbers, and Unicode normalization;
- define ordering (sort by stable key or chunked Merkle tree);
- distinguish hashes of canonical objects from hashes of raw wire/file bytes;
- store run/snapshot IDs alongside digests;
- protect manifests from tampering after verification.

For multi-million-row tables, **chunked hashing** narrows down mismatches instead of rehashing everything. Keep chunk boundaries deterministic or content-addressed so consecutive runs remain comparable.

## 15. Independent SQL Reconciliation Outside TypeScript

Suppose staging populates `legacy_price_v1`, `price_v2_staging`, and `currency_rules_snapshot`. The SQL below illustrates **PostgreSQL**, not a ready-to-run DDL script; map table and column names to your actual system before running.

### 15.1. Find Sources Missing Targets

```sql
SELECT s.source_system, s.record_id
FROM legacy_price_v1 AS s
LEFT JOIN price_v2_staging AS t
  ON t.source_system = s.source_system
 AND t.record_id = s.record_id
 AND t.migration_run_id = :run_id
WHERE s.snapshot_id = :source_snapshot_id
  AND t.record_id IS NULL;
```

For a `1→1` migration with **zero accepted rejections**, this query must return 0 rows. If policy permits quarantining some rows, cross-check against the rejected table with reasons and statuses—never treat them as "migrated."

### 15.2. Find Targets Lacking Sources

```sql
SELECT t.source_system, t.record_id
FROM price_v2_staging AS t
LEFT JOIN legacy_price_v1 AS s
  ON s.source_system = t.source_system
 AND s.record_id = t.record_id
 AND s.snapshot_id = :source_snapshot_id
WHERE t.migration_run_id = :run_id
  AND s.record_id IS NULL;
```

Extra target rows indicate stale rows from another run, bad key joins, or snapshot scope mismatch. Preserve evidence before deleting anything; investigate first.

### 15.3. Check Values and Rule Selection

```sql
SELECT
    s.source_system, s.record_id,
    s.amount_minor AS source_amount,
    t.amount_minor AS target_amount
FROM legacy_price_v1 AS s
JOIN price_v2_staging AS t
  ON t.source_system = s.source_system
 AND t.record_id = s.record_id
 AND t.migration_run_id = :run_id
WHERE s.snapshot_id = :source_snapshot_id
  AND (
      s.amount_minor IS DISTINCT FROM t.amount_minor
      OR s.captured_at_ms IS DISTINCT FROM t.captured_at_ms
      OR s.tenant_id IS DISTINCT FROM t.tenant_id
  );
```

A more independent rule check queries the **approved historical rule table** in the DB against `t.currency/rule_id`, verifying each source matches **exactly one** rule:

```sql
SELECT s.source_system, s.record_id, COUNT(r.rule_id) AS matches
FROM legacy_price_v1 AS s
LEFT JOIN currency_rules_snapshot AS r
  ON r.snapshot_id = :rule_snapshot_id
 AND r.tenant_id = s.tenant_id
 AND s.captured_at_ms >= r.valid_from_ms
 AND (
      r.valid_until_ms IS NULL
      OR s.captured_at_ms < r.valid_until_ms
 )
WHERE s.snapshot_id = :source_snapshot_id
GROUP BY s.source_system, s.record_id
HAVING COUNT(r.rule_id) <> 1;
```

**Note:** this SQL assumes non-null `rule_id` and unique source keys in the snapshot. Duplicate source keys can skew `GROUP BY`; **verify uniqueness separately** via constraints or duplicate-count queries. Moreover, SQL and TypeScript rules might both read a **business-wrong** mapping table—always cross-check against golden cases and source approvals, not just two implementations.

### 15.4. Check Sums per Unit

```sql
SELECT
    currency,
    COUNT(*) AS row_count,
    SUM(amount_minor::numeric) AS total_minor_units
FROM price_v2_staging
WHERE migration_run_id = :run_id
GROUP BY currency
ORDER BY currency;
```

Totals per currency compare against source sums **after attaching currency via an independent rule table over the same snapshot**. Using `numeric` in SQL guards against accidental integer aggregate overflow; exact precision and range depend on your DB/schema.

No single query replaces a **complete verification strategy**. Coverage, uniqueness, column comparisons, currency rules, aggregates, approved samples, and post-cutover monitoring must work together.

## 16. Persisting Metadata and Lineage Edges Durably

Metadata must not live solely in worker RAM or ephemeral text logs. At minimum, persist run records and source→target relationships queryable after the job completes.

Illustrative **PostgreSQL** schema:

```sql
CREATE TABLE migration_runs (
    run_id               TEXT PRIMARY KEY,
    migration_name       TEXT NOT NULL,
    source_snapshot_id   TEXT NOT NULL,
    rule_snapshot_id     TEXT NOT NULL,
    transform_version    TEXT NOT NULL,
    code_digest          CHAR(64) NOT NULL,
    status               TEXT NOT NULL
                         CHECK (status IN (
                           'PLANNED', 'SNAPSHOT_READY', 'BACKFILLING',
                           'VERIFYING', 'VERIFIED', 'CUTOVER',
                           'COMPLETED', 'FAILED', 'QUARANTINED',
                           'ROLLED_BACK'
                         )),
    started_at           TIMESTAMPTZ NOT NULL,
    finished_at          TIMESTAMPTZ,
    verification_report  TEXT
);

CREATE TABLE migration_lineage (
    run_id               TEXT NOT NULL
                         REFERENCES migration_runs(run_id),
    source_system        TEXT NOT NULL,
    source_record_id     TEXT NOT NULL,
    target_system        TEXT NOT NULL,
    target_record_id     TEXT NOT NULL,
    transform_kind       TEXT NOT NULL
                         CHECK (transform_kind IN (
                           'ONE_TO_ONE', 'SPLIT', 'MERGE'
                         )),
    source_digest        CHAR(64) NOT NULL,
    target_digest        CHAR(64) NOT NULL,
    rule_id              TEXT,
    PRIMARY KEY (
      run_id, source_system, source_record_id,
      target_system, target_record_id
    )
);

CREATE INDEX migration_lineage_target_lookup
ON migration_lineage (
  run_id, target_system, target_record_id
);
```

`migration_lineage` models **edges**, not "every source has one target." For `1→1` migrations, add constraints/invariants ensuring one source key has one target in a run and no target merges multiple sources unexpectedly. For SPLIT/MERGE, edges allow differing cardinalities.

**This is not a complete production schema**: production also needs query-aligned indexes, partitioning/retention, edit permissions, idempotency keys, unique target business keys, transactions, staging cross-checks, and write throughput tuning. Some systems store run records in the DB while keeping heavy manifests/fingerprints in immutable object storage.

### Provenance and Business Data Are Distinct Objects

Do not let business logic directly edit `sourceDigest`, `ruleSnapshotId`, or `migrationRunId` like ordinary fields. Keep provenance in separate tables linked by target ID so migration metadata does not turn into mutable state inside every domain object.

When querying a value's origin, the system can return:

```text
target: price_v2/billing/price102
field:  price.currency = "USD"
  ├── source: legacy_price_v1/billing/price102
  ├── capturedAtMs: 1760000000100
  ├── transform: price-v1-to-v2@1
  ├── rule: shopA-after
  ├── ruleSnapshot: currency-rules-2026q4-v7
  ├── sourceSnapshot: legacy-export-2026-12-13-a
  └── run: run-042
```

This is a verifiable explanation, not a vague "auto-migrated" comment.

## 17. Handling 1→N, N→1, and Filtered-Out Records

The price example has **1→1** cardinality. Schema evolution can also split, merge, or drop records.

### 17.1. Splitting One Source Into Multiple Targets

Legacy `User` contained profile and settings. V2 splits into `Profile` and `Preferences`. For each valid source:

\[
\operatorname{expectedTargets}(x)
=\{\operatorname{Profile}(x),\operatorname{Preferences}(x)\}.
\]

Verifiers must check **both targets exist**, user ID links, field mappings, and per-schema constraints—not merely that total targets equal twice total sources, which hides duplicating for one user and dropping for another.

### 17.2. Merging Multiple Sources Into One Target

If a `Settlement` aggregates invoice, payment, and refund, lineage must list **all participating sources**. To verify:

- Join rules and keys stay consistent;
- no events are dropped unless specified by published policy;
- signed amounts and units are handled accurately;
- settlement IDs are deterministic or durably mapped;
- retries never double-count an event.

### 17.3. Sources Filtered Out by Business Rules

A record marked deleted before the snapshot might not need to migrate. Yet if policy says "exclude deleted rows," record **why and at which state version**.

```text
source_population = migrated_sources
                  ∪ accepted_skips
                  ∪ rejected_sources

The three sets must be disjoint and partition the input scope.
```

For migrations requiring **100% `1→1` over valid sources**, `accepted_skips` is empty and `rejected_sources` must reach 0 before cutover. For intentionally filtered migrations, expected target counts must apply **the exact expected count function per source category**, never an approximate ratio.

**Quarantine is not success.** Giving a rejected row a reason code helps operations, yet never makes the target snapshot complete if the product forbids losing that row.

## 18. Rollout Flow: Expand → Backfill → Verify → Cutover → Contract

In live systems, schema evolution proceeds in phases:

```mermaid
flowchart TD
    A["Expand: add V2 schema without breaking V1"] --> B["Capture source/rule snapshots"]
    B --> C["Backfill historical data into V2 staging"]
    C --> D["Sync post-snapshot changes (if source still writes)"]
    D --> E["Full reconciliation + semantic checks"]
    E --> F{"All cutover criteria met?"}
    F -->|"No"| X["Quarantine, repair, rerun / hold cutover"]
    F -->|"Yes"| G["Controlled cutover"]
    G --> H["Monitor divergence and rollback window"]
    H --> I["Contract: retire old path when safe"]
```

**Expand:** add columns/tables and V2 adapters while V1 readers/writers keep serving the old contract; avoid immediate breaking deploys.

**Backfill:** convert historical data from the pinned snapshot/scope. Every chunk has checkpoints and lineage.

**Verify:** run count/uniqueness/field/semantic/relationship checks, oracle comparisons, and delta verification.

**Cutover:** switch readers/writers to V2 once criteria pass; execute under traffic-shifting plans, monitoring, and rollback/forward-fix readiness.

**Contract:** delete V1 code/columns once zero clients depend on them and retention/recovery policies are satisfied.

This is a **rollout pattern**, not the sole order for all systems. Offline ETL files may skip dual-read/CDC; high-write zero-downtime services need strict sync and isolation strategies.

## 19. Backfilling While Sources Still Update: Checkpoints and CDC

A snapshot at `W0` misses subsequent changes. If migration runs for hours while sources accept new events, finishing the snapshot backfill **is not enough to cut over**.

One strategy:

1. Take a consistently versioned source snapshot at `W0`.
2. Start reading the change log/CDC from the **matching offset**, using a DB mechanism guaranteeing zero gaps between snapshot and change stream.
3. Backfill from snapshot, writing staging keyed by source key and version.
4. Replay post-`W0` changes in required order into staging.
5. Monitor CDC lag and confirm staging caught up to the cutover watermark.
6. Briefly freeze writes or execute a clean writer-handoff protocol to avoid losing boundary updates.

```text
At W0: source snapshot -------- backfill ------------------+
                                                           |
CDC:             change-101, change-102, ..., change-199 --+
                                                           v
                                             Reconciled V2 staging
                                                           |
                                               Cutover at W1
```

### Do Not Confuse Different Clocks

- **Event time**: when the business event occurred;
- **Source commit order/LSN/offset**: change order published by the DB/change log;
- **Migration processing time**: when the worker handled the event;
- **Cutover watermark**: point through which all source changes are applied.

Never use `capturedAtMs` as **commit order** if events can be corrected late or backdated. CDC needs authoritative source offsets/versions to order updates and reject duplicates/stale events.

### Inserts, Updates, and Deletes

Do not handle inserts only. A CDC event can:

- update an already-backfilled record;
- delete a record, requiring a tombstone or target removal per policy;
- change a tenant or mapping field, invalidating an earlier currency rule;
- arrive twice under at-least-once delivery;
- arrive late in processing time while carrying an older source version.

**Safeguards:** store the latest applied source version/offset per key, apply updates only in valid order, deduplicate, and reconcile target state at the final watermark. Some pipelines need **per-key queues** or transactions to keep multi-row changes atomic.

## 20. Retries, Idempotency, and Checkpoints Must Be Contracted

A worker can crash after writing targets yet **before saving its checkpoint**. On restart, it re-reads that batch. Without idempotent writes, targets duplicate.

For `1→1` migrations, pick a durable key:

\[
K=(\text{migrationRunId},\text{sourceSystem},\text{sourceRecordId}).
\]

Within a run, `K` maps to **one deterministic target**. You can use upserts or insert-if-absent, provided:

- If the target exists with identical source digest, transform version, rule snapshot, and canonical target digest, retry counts as **already processed**.
- If the target exists with a **different** payload/digest, raise a **conflict**. Never overwrite silently and destroy error evidence.
- If the transform or rule snapshot changed, it is **no longer the same expected output**; start a new run/version or an audited repair workflow.

### Chunk Transaction Model

```text
BEGIN TRANSACTION
  1. Upsert chunk targets by stable key.
  2. For existing keys, verify contents match expected.
  3. Write lineage + digests for each target.
  4. Write chunk checkpoint (range, count, version, status).
COMMIT

ACK batch only after COMMIT succeeds.
```

If target data and checkpoints live in two systems **lacking a shared transaction**, do not assume those four steps are atomic. Use transactional outboxes, idempotent sinks, durable logs, or controlled reconciliation/replay.

**Idempotency is not exactly-once delivery.** Messages may deliver multiple times; the goal is committed target state **equivalent to single processing**. That is an end-to-end contract, not an automatic queue feature.

### Chunk IDs Should Not Be Worker Indices Alone

Derive checkpoints from stable key ranges, snapshot cursors, or source log positions. If two runs partition chunks differently, `chunkIndex=7` no longer identifies the same records. Store `sourceSnapshotId`, key bounds and/or source list, counts, and digests to identify each chunk unambiguously.

## 21. Conflicts and Concurrent Mutations During Migration

During online rollouts, V1 and V2 can coexist briefly. If new apps write V2 while old apps write V1, a naive "latest timestamp wins" policy can lose data:

```text
V1 source: version=12, amountMinor=1000
V2 target: version=12, 1000

New client updates V2 to 1200.
V1 CDC worker replays version=12, 1000.

Unconditional worker upsert → overwrites fresher change.
```

Clearer strategies:

- **One source of truth per phase**: only V1 takes writes during backfill; V2 is a projection until cutover.
- **Protocol-backed dual-write:** if writing both schemas, define shared transactions or outboxes and handle retries/failures.
- **Monotonic versions/epochs:** apply updates only when incoming version exceeds stored version for that key; avoid unsynchronized wall clocks.
- **Writer handoff at cutover:** establish a barrier, stop old writers, or route old writers through a compatible adapter.
- **Detect divergence:** shadow-read compare V1 and V2 pre/post-cutover within controlled scopes.

**Conflict provenance** must record both conflicting values/versions and the **resolution rule**, not merely the winning value. Especially for money, permissions, or critical state, blind "last write wins" can violate business rules.

## 22. Check Relational Integrity, Not Only Per-Row Data

A V2 record can pass every single-row check while breaking system relationships. For example, `order.customerId` points to a missing customer after splitting tables, or `payment.invoiceId` gets mismatched during renumbering.

Relational check categories:

| Invariant | Example |
|---|---|
| **Referential integrity** | Every `order.customerId` resolves to an existing customer |
| **Uniqueness** | Business IDs never collide within scope |
| **Cardinality** | Each invoice has the right count of line items |
| **Ordering** | Event sequences stay monotonically ordered per source |
| **Domain invariant** | Sum of line items = invoice amount per rounding rules |
| **Temporal consistency** | Linked records overlap in valid effective time windows |
| **Cross-table aggregates** | Counts by tenant and status match source totals |
| **Snapshot consistency** | Tables reconciled at the exact same watermark/snapshot |

### An Example of Relational Migration in ECS

An old ECS stores components in dense arrays. Compacting or migrating to a new archetype shifts offsets. Verification comparing `Position[]` and `Health[]` by raw array index can compare **wrong entities**. Ensure:

1. Bind every component to a **persistent entity ID** or verified mapping.
2. Confirm each entity holds the exact component set required by the new schema.
3. Verify entity-parent links, ownership, and cross-component references.
4. Never use generational runtime handles from the old world as persistent IDs in the new world.
5. Pin snapshot/chunk versions while reading; enforce barriers around structural changes.

DOP separates logical data from physical layout; verification must operate on **identities and contracts**, not byte offsets.

## 23. Property-Based and Metamorphic Tests for Migrations

Beyond golden cases, test broad invariants across varied inputs. The snippet below continues the TypeScript code from Sections 9–13, varying batch sizes and timestamps around the currency-switch boundary.

```ts
for (let n = 0; n <= 200; n++) {
  const batch: LegacyPriceV1[] = [];
  for (let i = 0; i < n; i++) {
    batch.push({
      schemaVersion: 1,
      sourceSystem: "billing",
      recordId: "case_" + i,
      tenantId: i % 3 === 0 ? "shopB" : "shopA",
      amountMinor: (i * 37) % 10_000,
      capturedAtMs: t0 + (i % 5) - 2
    });
  }

  const targets = batch.map(
    (source) => migrateOne(source, rules, run)
  );
  const report = verifyMigration(batch, targets, rules, run);
  assert.equal(report.passed, true);
  assert.equal(report.sourceCount, n);
  assert.equal(report.targetCount, n);
  assert.equal(report.verifiedCount, n);

  // Drop one target → coverage must FAIL.
  if (n > 0) {
    const dropped = targets.slice(1);
    assert.equal(
      verifyMigration(batch, dropped, rules, run).passed,
      false
    );
    // Duplicate one target → uniqueness must FAIL.
    assert.equal(
      verifyMigration(batch, [...targets, targets[0]],
        rules, run).passed,
      false
    );
  }
}
```

### Valuable Metamorphic Relations

- **Permutation:** permuting independent input order leaves target sets keyed by stable ID unchanged; if outputs are ordered lists, enforce explicit sorting rules.
- **Duplicates:** feeding the same source key twice triggers a duplicate error rather than silently doubling counts.
- **Rule version:** changing `ruleSnapshotId` without updating the manifest fails.
- **Historical boundary:** sources at `t0-1` and `t0` select the two distinct approved rules.
- **Source mutation:** editing `amountMinor` on a key post-snapshot changes fingerprints; never silently overwrite.
- **Retries:** rerunning the same chunk/run yields identical canonical outputs and lineage.
- **Invalid inputs:** negative timestamps, missing fields, `Infinity` amounts, or missing rules are all rejected.
- **Missing/extra targets:** verifier detects them even if group sums happen to match.

Property-based testing does not replace a domain oracle. If both production code and tests call the same historically wrong `ruleAt`, tests still pass. Therefore **golden cases must be independently approved**, and multi-language systems should cross-check against separate decoder/SQL/reference implementations.

### Fuzzing Ingestion Boundaries

For raw JSON/binary inputs, inject malformed/truncated records, unexpected fields, duplicate IDs, huge strings, integers past `Number.MAX_SAFE_INTEGER`, invalid UTF-8, oversized declared counts, and multi-source inputs. Decoders must **either** return validated values **or** fail cleanly—never returning half-valid targets or exceeding memory/time budgets.

## 24. Failed Records and Quarantine Must Never Be Hidden

Records failing migration due to missing currency rules, bad timestamps, or ambiguous mappings need traceable states:

```text
sourceKey: [billing, price104]
runId: run-042
sourceSnapshotId: legacy-export-2026-12-13-a
errorCode: NO_MATCHING_CURRENCY_RULE
severity: BLOCKING
attempts: 2
resolution: NEEDS_REFERENCE_DATA
lastAttemptAt: ...

Never log secret payloads in error logs.
```

Distinguishable error classes:

| Class | Example | Action |
|---|---|---|
| Contract-violating input | `amountMinor` is a string | Quarantine, verify source |
| Missing mapping | No currency rule found | Add/approve rule snapshot, launch new run |
| Ambiguous mapping | Two rules match at one time | Fix effective-date table; never guess |
| Integrity error | Duplicate target key or broken FK | Halt chunk, reconcile |
| Transient infrastructure | DB timeout, network reset | Retry with backoff/idempotency |
| Version conflict | Stale CDC older than current target | Apply version policy, log event |
| Transform bug | Value scaled wrongly | Halt cutover, bump transform version, rerun |

**Never scatter `catch { return null; }`.** If policy allows skipping, record reasons and include rejected/accepted-skip counts in the coverage equation. For mandatory `1→1` migrations, even one rejection is a **FAIL** until resolved properly.

### Error Budget Differs From Correctness Budget

For non-critical analytics, products might tolerate a small approved drop rate. For billing ledgers or audit records, **acceptable data loss may be 0**. A "low" error rate does not prove migration correctness; thresholds must match business, legal, and data-type obligations.

## 25. Cutover Requires Verifiable Gates

Never flip all traffic to V2 merely because a job reports "100% progress." Proposed gate checklist:

| Gate | Example criterion |
|---|---|
| Source scope frozen | Explicit `sourceSnapshotId` and clear bounds |
| Backfill complete | All required chunks committed cleanly |
| CDC caught up | Offsets/watermarks reached target; zero gaps |
| Coverage | Zero missing/extra/duplicate source keys |
| Semantic checks | Golden cases, field invariants, unit totals PASS |
| Referential integrity | Zero orphans or bad links outside approved exceptions |
| Provenance completeness | Targets trace to source, transform, and rule snapshot |
| Error handling | Rejected/ambiguous records have formal resolution |
| Reader compatibility | Active clients and APIs handle V2 accurately |
| Operational metrics | Latency, error rates, memory, CDC lag within bounds |
| Rollback/forward plan | Ready with clear activation triggers |
| Approval | Data owners and accountable leads signed off where needed |

A `VERIFIED` event should record **report ID, watermark, source/target counts, and checks executed**. If data continues changing after verification, the report must state **exactly which snapshot version it verified**. Never apply an hours-old PASS to fresh data without reconciling the delta.

### Shadow Reads and Parallel Comparisons

Before cutover, route a slice of traffic to read both V1 and V2 in shadow mode and compare semantically. When comparing:

- align to identical source version/epoch so skewed timestamps don't cause false diffs;
- normalize permitted formatting differences;
- prevent shadow paths from triggering business side effects;
- group mismatches by tenant/field/transform version;
- redact sensitive data in telemetry.

Shadow reads catch real-world cases absent from fixtures, yet **do not replace full-population reconciliation or migration tests**.

## 26. Rollback, Roll-Forward, and Irreversible Migrations

Not every transform has an inverse:

\[
T^{-1}(T(x))=x.
\]

If V2 merges fields, rounds numbers, drops attributes, erases reference IDs, or combines multiple sources, recovering exact V1 from V2 may be impossible. **Never promise easy rollback via reverse transforms** when information was discarded.

### Three Recovery Levels to Distinguish

1. **Code/traffic rollback:** revert readers/writers to old app versions while V1 data remains intact and compatible.
2. **Staging target rollback:** discard unpublished V2 staging and rerun with fixed transforms, provided source snapshots and lineage remain intact.
3. **Post-cutover data rollback:** hardest; V2-only writes may already exist, requiring contracted reverse sync or **forward-fixing** to corrected V2.

For instance, if historical currency rules were wrong post-cutover, fix affected V2 records using a new reference snapshot. Run a **dedicated repair run**, linking provenance to both prior V2 records and original V1 sources rather than mutating payloads and erasing tracks.

### Minimal Recovery Plan

```text
Before cutover:
  Retain V1 per approved retention window.
  Pin snapshots and verification reports.
  Rehearse traffic shifting/rollback in staging.

During cutover:
  Enforce stop triggers, clear feature flags/routing.
  Monitor deltas and stale writes.

After cutover:
  If stable PASS → contract per policy.
  If severe FAIL → halt writes, isolate,
                   roll back code or forward-fix with lineage.
```

Never extend V1 data retention indefinitely "just in case" if it conflicts with retention/deletion laws. Recovery plans must balance **security, compliance, and engineering needs**.

## 27. Security and Privacy in Provenance

Lineage often contains user IDs, source systems, timestamps, digests, mappings, and links back to records. Valuable for audits, yet risky:

- **Never log full payloads** in audit logs when IDs, digests, and reason codes suffice.
- **Hashes are not absolute anonymization:** low-entropy identifiers (common emails, patterned account numbers) can be brute-forced; consider HMACs or tokenization.
- **Restrict access:** developers checking run status rarely need raw customer data.
- **Separate operational logs from audit evidence:** logs rotate quickly, while migration evidence needs dedicated retention and immutability.
- **Protect manifest integrity:** a digest stored next to a payload editable by the same actor offers weak tamper evidence. Use immutable object storage, signatures, or separated access controls.
- **Right-to-delete and retention:** source records and provenance links may require deletion or pseudonymization under legal mandates. Never keep raw PII copies forever "for audit."
- **Secrets:** never embed tokens/API keys in error messages or source dumps.

### Field-Level Provenance Without Copying Entire Records

Field-level provenance can store:

```text
target.field = price.currency
derivedFrom = historical-currency-rule
ruleId = shopA-after
sourceRecordRef = protected reference
runId = run-042
```

instead of duplicating the entire source record. Still, if historical amounts must remain provable later, ensure **authoritative source snapshots or valid evidence survive within retention**. Balance traceability against data minimization.

## 28. Performance and DOD: Lineage Must Not Break Locality

Row-level provenance can multiply write volume. Migrating 10 million rows while storing several strings per lineage edge can consume gigabytes. Think in terms of **data and access patterns**, avoiding millions of tiny JavaScript objects holding repeated fields and hoping GC keeps up.

Useful techniques:

| Technique | Potential benefit | Trade-off |
|---|---|---|
| **Batching** | Cuts DB round-trips, writes in chunks | Temp RAM and batch latency |
| **Prepared statements / bulk writes** | Reduces per-row overhead | Must manage transactions and partial failures |
| **Run-level lineage manifests** | Avoids repeating `codeVersion`/`ruleSnapshot` per row | Join via run when tracing |
| **Per-chunk digests** | Localizes verification | Requires deterministic key ranges/canonicalization |
| **Dictionary encoding** | Deduplicates repeated `sourceSystem`/`ruleId` in staging | Adds dictionary and versioning overhead |
| **Primitive arrays / SoA** | Contiguous scans of IDs, offsets, amounts | Harder for jagged/variable-length strings |
| **Backpressure** | Bounds in-flight batches | May cap peak throughput |
| **Parallel workers** | Partitions ranges across cores | Write ownership, DB contention, checkpoint merges |

### Which Layout Fits?

For large batches, `recordId, amountMinor, capturedAtMs` columns can be scanned linearly per chunk. Currency rules can be indexed by tenant and effective intervals rather than running `filter` over the whole rule table per record as in **Section 11's pedagogical code**.

Yet lookup optimizations must preserve exact semantics: pick **strictly one valid rule**; indexes must never mask overlapping rules. With `N` sources and `M` rules, naive per-row scanning costs roughly `O(N×M)`. Verified tenant→interval indexing slashes work, while still measuring index build time and RAM.

### Never Load Entire Datasets Into One `Map`

Section 12's illustrative `verifyMigration` loads all sources into a `Map`. At real scale, use:

1. Stable partitioning by key and source snapshot;
2. Streaming sorted merges or indexed SQL joins;
3. Staging tables with database uniqueness constraints;
4. Chunk hashes/summaries to localize diffs before row-level comparisons;
5. Bounded queues and reusable buffers with explicit lifetimes.

For binary/SoA arrays, higher locality speeds up arithmetic checks, yet **SIMD cannot verify provenance on its own**: business rules, reference lookups, ID comparisons, and audits still need exact logic. Compare every optimization against a baseline sharing **the exact same validation and verification contract**.

### Memory Budget Example

Holding 1,000,000 records in RAM, just one 64-bit `amountMinor` column takes roughly **8 MB of raw data**. Creating one million objects with provenance strings and a `Map` can multiply footprint manyfold due to object headers, pointers, strings, and GC metadata. Treat this as a **cost hypothesis to measure**, not a fixed constant across every V8/JVM setup.

## 29. Operational Observability: Knowing How Accurate the Migration Is

A solid migration dashboard separates **progress**, **quality**, and **cutover readiness**:

| Metric | Meaning |
|---|---|
| `source_rows_in_scope` | Total sources in snapshot |
| `processed_rows` | Sources read/processed |
| `migrated_rows` | Sources producing valid targets |
| `rejected_rows` | Quarantined sources with reason codes |
| `duplicate_source_keys` | Input integrity defects |
| `missing_target_keys` | Incomplete `1→1` coverage |
| `unexpected_target_keys` | Targets outside snapshot |
| `field_mismatch_count` | Value/semantic errors |
| `missing_or_overlapping_rules` | Insufficient or conflicting mappings |
| `chunk_retry_count` | Infra instability or idempotency triggers |
| `cdc_lag`, `applied_watermark` | Whether staging caught up to source |
| `lineage_coverage_ratio` | Share of targets with complete provenance |
| `verification_passed` | Snapshot/run report status |
| `memory_peak`, `job_latency` | Resource usage and performance |

**Never interpret `processed_rows / source_rows` as accuracy.** A job can process 100% of sources while assigning wrong currencies to 20% of records. Display verification separately, breaking mismatches down by tenant, date range, `transformVersion`, and `ruleId` for fast triage.

When alerts fire, point to **run ID, snapshot ID, chunk range, and reason code**—never dump raw payloads. Detailed inspection stays restricted to authorized roles.

## 30. Common Misconceptions

**"Having `sourceId` in the target means provenance is complete."** False. You also need source version, transform, reference data, run, and multi-source/multi-target edges.

**"Equal row counts mean the migration is right."** False. Rows can be both dropped and duplicated or swapped without changing totals.

**"Matching hashes mean data is business-correct."** False. Hashes prove identical deterministic byte representations; a buggy mapping hashes consistently wrong data too.

**"Hashing an ID means PII is gone."** False. Predictable IDs can be reversed by dictionary hashing; perform privacy reviews.

**"Migration time equals event time."** False. Both timestamps mean different things and must never be swapped.

**"Assign a default currency so reconciliation row counts match."** False without business grounding. Missing rules are data issues to resolve, not guesses.

**"Rerunning the same code always gives identical outputs."** False if sources, lookup snapshots, timezone DBs, ordering, or side effects drift.

**"Running the transform again in the verifier is an independent check."** Only partially. Both paths can share a bug; use invariants, golden cases, or independent implementations.

**"One backfill suffices for cutover even while sources keep writing."** False. You need CDC, watermarks, or coordinated write freezes/boundaries.

**"At-least-once retries guarantee exactly-once by incrementing a counter."** False. You need idempotent writes, stable keys, and transaction/commit coordination.

**"Quarantined means successfully migrated."** False. Rejections need explicit completeness decisions; never silently count them as PASS.

**"Rolling back post-cutover just means running the transform backward."** False by default. Information may have been lost, and the new schema may hold writes unrepresentable in the old schema.

**"Generational entity IDs suffice to restore all ECS relationships."** False. Persist durable IDs and map them cleanly into the new world's components/offsets.

**"Audit logs should retain every payload forever for debugging."** False. Balance access control, retention limits, deletion rights, and secrets.

**"Adding more workers never affects correctness."** Not guaranteed. Key ranges, snapshots, mapping versions, checkpoints, and write permissions can race in parallel.

**"Benchmarks only need transform time, skipping verification."** Unfair when verification is mandatory for a production-safe pipeline.

## 31. Practice Scenarios and Exercises

### Scenario A — Currency Inferred From Current Config

A tenant switched from VND to USD last year. The migration reads current `tenant.currency` and assigns USD to **every** historical transaction. Row counts, unique keys, and `amountMinor` sums all match. What is wrong?

> **Hint:** `currency` is wrong across effective history. Use approved historical rules, snapshots/versions, boundary tests at the switchover date, and per-currency reconciliation. Provenance must identify which rule applied.

### Scenario B — One Dropped Row, One Duplicated Row

Source has 1,000,000 rows and target has 1,000,000 rows. Yet one source key disappeared and another wrote twice. What else must be checked?

> **Hint:** Reconcile stable keys via full outer join or chunk checks, uniqueness, and coverage. Total count alone fails; assert `1→1` source→target cardinality.

### Scenario C — Transform Changed Under the Same Run

A team fixes a rounding bug in code, deploys, and resumes the exact same `runId` without updating the manifest. Later, nobody knows which target rows used the old or new code.

> **Hint:** Record immutable code digests/`transformVersion`; never mix two semantics inside one indistinguishable run. Start a repair run or tag versions/segments distinctly and reconcile separately.

### Scenario D — Source Changed During Backfill

Worker A reads morning snapshots; Worker B reads rows updated that afternoon. Both write to staging without recording source versions.

> **Hint:** Require consistent snapshot isolation or watermarked CDC with commit ordering. Source IDs alone cannot distinguish versions of a mutating row.

### Scenario E — Worker Crashed Mid-Transaction

A worker wrote 500 target rows and disconnected before saving its checkpoint. On restart, it re-reads those 500 sources. How do you avoid duplicates?

> **Hint:** Stable idempotency keys per run+source key; chunk transactions where possible, or idempotent sinks checking payload/digest equality on retry rather than silently overwriting differing contents.

### Scenario F — Splitting a User Table

V1 had one `User` table; V2 splits `Profile` and `Preferences`. `Profile` targets look right, yet `Preferences` is missing for 3% of users. `Profile` row count still equals source count.

> **Hint:** Check `expectedEdges` per source, not just `Profile` row count. Lineage must account for both targets of every valid source.

### Scenario G — Golden Hashes PASS Yet Data Is Wrong

Two teams share a buggy unit-conversion function, produce identical wrong outputs, and celebrate matching digests. Why weren't hashes enough?

> **Hint:** Hashes compare bytes, not business formulas. Use golden cases and independent oracles for units, scales, timezones, and currencies.

### Scenario H — ECS Storing Dense Indices as IDs

An app saves entity index `42` to a file. After reloading and compacting, index `42` belongs to a different entity, yet the number `42` round-trips cleanly.

> **Hint:** Numeric equality does not mean preserved identity. Persist durable IDs, rebuild runtime handle/component mappings, and verify entity relationships.

### Scenario I — CDC With Deletes and Late Stale Updates

Post-backfill, a delete event applies, and then an update carrying an older source version arrives late and resurrects the record.

> **Hint:** Track monotonic source versions/offsets per key, tombstones, and commit order. Never treat processing time as proof of newer events.

### Scenario J — Audit Logs Containing Raw PII

A pipeline logs entire source records for easy debugging while compliance mandates timed record deletion.

> **Hint:** Minimize lineage data, restrict access, store protected references/digests, and enforce retention/deletion. Hashes alone do not guarantee anonymization.

### Scenario K — Rollback After V2 Received New Writes

V2 became primary and received fields V1 cannot express. The team proposes "running a reverse migration" to roll back.

> **Hint:** Invertibility is not guaranteed. Plan traffic shifting, retention-backed sources, sync of new writes, or audited forward-fixes—prioritizing zero loss of new writes.

### Scenario L — Migration Reports PASS Despite 12 Rejections

The verifier logs `sourceCount=1000, targetCount=988, rejected=12` and marks PASS because "100% processed." The billing dataset requires zero-loss `1→1` conversion.

> **Hint:** Processed does not mean successfully migrated. Under a `1→1` contract with a zero-error budget, any rejection is FAIL—do not cut over. Resolve and rerun with fresh evidence.

## 32. Migration Implementation and Verification Checklist

1. **Define V1/V2 schemas:** structure, types, units, required/optional fields, and versions.
2. **Specify transformations:** copy, rename, normalize, enrich, split, merge, delete/skip.
3. **Document cardinality contracts:** how many targets and relationships each valid source must yield.
4. **Pin stable source/target IDs:** use business/persistent IDs, never physical offsets.
5. **Capture source snapshots:** verifiable isolation, scope, and watermarks.
6. **Capture reference data:** approved rule snapshots/versions/digests, never live "latest."
7. **Version transforms:** code artifact digests, configs, and dependencies affecting semantics.
8. **Design manifests:** `runId`, source/rule snapshots, versions, scope, and state.
9. **Design lineage:** run-level, chunk-level, row-level, and field-level as needed.
10. **Never fabricate defaults:** missing/ambiguous data requires explicit policy, quarantine, and evidence.
11. **Write runtime validation:** reject source type/length/range violations before writing.
12. **Use explicit staging or target versions:** never overwrite sources in place without a plan.
13. **Design stable checkpoints:** key ranges/source offsets, chunk counts, digests, and commits.
14. **Idempotency and retries:** identical key/run yields identical output; never mask conflicts.
15. **If sources keep writing, handle CDC:** inserts/updates/deletes, versions, and watermarks.
16. **Reconcile counts + uniqueness + key coverage:** never row totals alone.
17. **Reconcile fields and relationships:** IDs, timestamps, currencies, FKs, ordering, and constraints.
18. **Reconcile unit-consistent aggregates:** never add across currencies or mismatched scales.
19. **Maintain independent golden cases:** effective-date boundaries, edge values, IDs, and business rules.
20. **Run property/metamorphic/fuzz tests:** duplicates, missing data, bad mappings, oversized/malformed inputs.
21. **Record verification reports:** run/snapshot/watermark, source/target stats, mismatches, and evidence.
22. **Enforce cutover gates:** owner sign-off, shadow reads, CDC caught up, monitoring active.
23. **Prepare rollback/forward-fix:** never assume transforms are invertible.
24. **Secure audits/provenance:** access controls, tamper resistance, retention, and privacy.
25. **Honor resource budgets:** batching, backpressure, bounded RAM, time, and I/O.
26. **Benchmark end-to-end:** include snapshots, transforms, lineage, verification, and cutover checks.
27. **Operate strictly by version:** never apply an old PASS report to data at a newer watermark.
28. **Close the loop post-deploy:** watch divergence, archive run reports, and contract V1 only when safe.

## Conclusion

**Provenance tracking and migration result verification** elevate schema changes from ad-hoc data scripts into **explainable, auditable, and recoverable engineering processes**. Provenance reveals which data, snapshot, code, rules, and run produced every target record. Verification goes far beyond row counts: it covers stable keys, uniqueness, business-meaningful values, relationships, versions, lookup tables, and independent oracle evidence.

In DOP, making data contracts, transforms, provenance, and verification explicit decouples logic from storage locations, reins in hidden mutations, and makes conversion bugs reproducible. In DOD, batching, SoA, ECS, and chunked scans scale large pipelines—provided snapshots, ownership, checkpoints, and ID mappings remain sound. **A migration is ready for cutover only when target data is proven complete and contractually equivalent, every exception is handled transparently, and the system retains trustworthy evidence to explain every outcome later.**
