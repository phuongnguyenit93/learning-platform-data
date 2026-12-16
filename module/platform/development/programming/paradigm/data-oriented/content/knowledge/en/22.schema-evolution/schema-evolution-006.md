# Transforming Data Through Testable Migration Steps

> **Chapter:** Schema Evolution  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Designing versioned data migration steps with explicit inputs/outputs and invariants; validating each step, deploying safely over live data, detecting drift, and recovering when a conversion run is incomplete.

An application stores orders under schema V1. The new release needs schema V3: clearer field names, monetary amounts with explicit units, and normalized timestamps for computation. It is tempting to write a quick script that reads old records, tweaks a few fields, and overwrites everything. Yet what if part of the historical data is invalid, old application instances are still writing the legacy schema, or the script stops at 37%? How do you prove totals and payment statuses did not change meaning? Is a rerun safe? Can results be verified **before deleting source data**?

The core idea of this lesson is treating **data migration** as a chain of **contracted transformations** rather than a one-off script:

```text
Legacy data
  |
  v
[validate V1]
  |
  v
[MIGRATE 1 → 2] -- verify V2 schema and invariants
  |
  v
[MIGRATE 2 → 3] -- verify V3 schema and invariants
  |
  v
[reconcile business values]
  |
  v
V3 data published per rollout plan
```

Every transformation step should answer: **which schema it reads, which schema it produces, which invariants it preserves, how it handles missing data, whether reruns are safe, and where proof of success comes from**.

This approach connects directly to **Data-Oriented Programming (DOP)**: explicit representation contracts, testable transformations, minimal uncontrolled mutable state, and clear boundaries between domain data, storage/wire schemas, and optimized layouts such as SoA, ECS, or batches.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **schema change**, **data migration**, **application rollout**, **backfill**, and **format conversion**.
2. Specify a migration step with input/output versions, preconditions, invariants, postconditions, and an error policy.
3. Design a **V1 → V2 → V3** transformation pipeline instead of an opaque bundle of mutations.
4. Write TypeScript validators and migration functions over `unknown` data, controlling precision and semantics.
5. Distinguish **determinism**, **idempotency**, **retry safety**, **atomicity**, and **reversibility**.
6. Design batched/chunked backfills with checkpoints, stable identifiers, metrics, and error handling.
7. Handle **live application writes during backfill** without letting stale backfill writes overwrite newer updates.
8. Explain the **expand → migrate → contract** strategy, multi-version application coexistence, and cutover gates.
9. Build a verification plan covering schema validation, reconciliation, referential integrity, canarying, and compatibility testing.
10. Choose rollback, roll-forward, restore, or compensation based on data properties and release scope.
11. Evaluate SQL, JSON/event-log, SoA/ECS, and binary format migrations without equating internal layouts with durable schemas.
12. Measure backfill performance without trading off correctness, operability, or data security.

## 2. "Schema Evolution" Encompasses Distinct Tasks

Here, a **schema** is a contract for a dataset: which fields exist, their types and units, which values are valid, which relationships must hold, and how versions are read.

A change can touch many places:

| Change type | Example | Requires migrating legacy data? |
| --- | --- | --- |
| **Code-only refactor** | Switch from `Map` to SoA for fast scans | Likely not, if wire/storage schemas stay intact |
| **Schema extension** | Add nullable `salesChannel` | Rollout alone may suffice; backfill if new contract requires it |
| **Field rename** | `id` → `orderId` | Needs mapping or a compatibility layer |
| **Semantic change** | `price` from major units to minor units | Needs verified conversion; may lose precision/info |
| **Type/encoding change** | ISO timestamp → epoch milliseconds | Needs defined precision, timezone, and value range |
| **Storage migration** | Split tables, add new indexes | Needs DDL changes and possibly backfill/reconciliation |
| **Format upgrade** | JSON V1 → binary V2 | Needs encoders/decoders and historical storage strategy |
| **Event schema evolution** | `OrderPaid` adds payment source | Needs policies for reading/replaying old events |

Not every column edit is a data migration, nor does every migration alter a public schema. Moving between AoS and SoA layouts in RAM can be purely an **internal representation change**. Conversely, changing currency units in a field while keeping its name is a **severe semantic change**.

### 2.1. Three Artifacts That Must Be Versioned Appropriately

1. **Stored data:** which schema a row/file/event actually uses.
2. **Readers and writers:** which schemas a running application version understands/emits.
3. **Business rules:** which historical policy governs meaning changes, unit scales, or formulas.

Using one label "v3" for all three breeds ambiguity. A new application release can **read both V1 and V3** while **writing only V3**; that differs from every record in the store already being V3.

## 3. Defining a Testable Migration Step

We can model step \(M_{a\to b}\) as:

\[
M_{a\to b}: D_a^{valid}\longrightarrow D_b^{valid}.
\]

Where:

- \(D_a^{valid}\): data **conforming to the contract** of the source schema.
- \(D_b^{valid}\): data **conforming to the contract** of the target schema.
- \(M_{a\to b}\): a transformation with explicitly documented logic and failure conditions.

A well-defined step specifies:

1. **Source schema:** version, record type, byte encoding if applicable.
2. **Preconditions:** accepted numbers/strings/enums; whether external lookups are needed.
3. **Transformation:** per-field mapping; authoritative sources.
4. **Preserved invariants:** IDs, units, monetary totals, referential relationships, event ordering.
5. **Postconditions:** resulting record conforms to target schema and domain constraints.
6. **Error policy:** reject, quarantine, reviewed repair, or retry?
7. **Operational metadata:** migration ID, run ID, source revision, batch ID, metrics.
8. **Rollback/forward plan:** are originals retained, is it reversible, where to restore?

### 3.1. Migration Is a Transformation, Not a Type Cast

```typescript
// Not a migration:
const updated = oldValue as NewSchema;

// Only changes TypeScript's view; does not change runtime data.
```

Likewise, renaming a column in SQL without checking semantics, nullability, old consumers, and bad records does not prove a migration succeeded.

### 3.2. Validate Every Step or Only at the End?

If you validate only V3, a bug in V1→V2 can be masked by V2→V3. Validating after each step pinpoints **which step corrupted data**:

```mermaid
flowchart TD
    A["Input V1"] --> B["Validate V1"]
    B -->|Invalid| X["Quarantine + report error path"]
    B -->|Valid| C["Migrate V1 → V2"]
    C --> D["Validate V2 + V1/V2 invariants"]
    D -->|Invalid| Y["Stop before commit"]
    D -->|Valid| E["Migrate V2 → V3"]
    E --> F["Validate V3 + V1/V3 invariants"]
    F -->|Invalid| Z["Stop before commit"]
    F -->|Valid| G["Commit V3 version"]
```

For migrations over millions of records, validate strictly **before writing** and reconcile afterward. Never bump `schemaVersion` before contents truly satisfy the new standard.

## 4. Choosing Which Invariants to Preserve

An **invariant** is a property that must hold before and after a transformation; it does not necessarily mean identical bytes or field names.

Example for an order:

| Invariant | Verification method |
| --- | --- |
| Identity | `orderId` unchanged when renamed from `id` |
| Money | Decimal minor units retain the **exact same integer value** |
| Currency | V1 had VND-only contract → V2 explicitly records `"VND"` |
| Timestamp | ISO UTC milliseconds and epoch milliseconds denote the exact same instant |
| Payment state | `"new"` → `"PENDING"`, `"paid"` → `"PAID"` |
| Cardinality | One source record produces exactly one target record |
| Referential integrity | Foreign keys still point to valid entities |
| Revision | Never overwrite newer changes with an older snapshot |

Never compare only record counts or JSON lengths. Two million rows can all exist while every amount was accidentally multiplied by 100.

### 4.1. Invariants Must Reflect Real History

If V1 **never stored currency** and there is no evidence that all amounts were VND, do not blindly attach `currency:"VND"` to every record. That is **fabricating data semantics**.

The walkthrough below explicitly assumes: *the historical V1 contract stored only VND in defined minor units*. Only under that assumption is step V1→V2 justified in making VND explicit.

If actual historical data mixed multiple currencies without recording them, perform authoritative lookups, manual repair, or mark unknown—never guess arbitrarily.

## 5. Running Example: Three Order Schema Versions

We design a relatively compact example to focus on testability.

### 5.1. Schema V1 — Historical Data

```json
{
  "schemaVersion": 1,
  "id": "ORD-ABC123",
  "amountVndMinor": "120000",
  "createdAt": "2026-02-14T10:30:00.000Z",
  "status": "new"
}
```

**V1 Contract**:

- `id` is a business ID matching `ORD-...`.
- `amountVndMinor` is a **canonical non-negative integer decimal string**; VND is the sole unit.
- `createdAt` is UTC ISO 8601 at millisecond precision in canonical form.
- `status` is strictly `"new"` or `"paid"`.

### 5.2. Schema V2 — Clearer Field Names and Grouping

```json
{
  "schemaVersion": 2,
  "orderId": "ORD-ABC123",
  "total": {
    "currency": "VND",
    "minorUnits": "120000"
  },
  "createdAt": "2026-02-14T10:30:00.000Z",
  "paymentStatus": "PENDING"
}
```

Step V1→V2 restructures field names and makes the unit from the V1 contract explicit. **Amount and instant remain unchanged**.

### 5.3. Schema V3 — Processing-Friendly Timestamp

```json
{
  "schemaVersion": 3,
  "orderId": "ORD-ABC123",
  "total": {
    "currency": "VND",
    "minorUnits": "120000"
  },
  "createdAtEpochMs": 1771065000000,
  "paymentStatus": "PENDING"
}
```

Step V2→V3 changes timestamp representation from canonical UTC ISO string to integer epoch milliseconds, while **keeping the instant unchanged**.

**Note:** Timestamps in examples must be computed from the real ISO string rather than entered arbitrarily if exact instant equality is required; the migration code below computes it directly. Some JSON snippets shown here illustrate structure, while runtime tests verify exactness via parser and `Date`.

### 5.4. Why Two Steps Instead of One Combined Step?

- V1→V2 handles only field mapping and currency/status semantics.
- V2→V3 handles only timestamp representation.
- Validator V2 catches bugs immediately after the first transformation.
- A V2 consumer can operate during transition if needed.
- When bad data surfaces, it is clear which step needs fixing, avoiding overly large commits.

Not every single-field tweak requires its own version. Step granularity should be **small enough to verify** while keeping target schemas coherent.

## 6. TypeScript Data Types for Each Version

Examples in Sections 6 through 12 are designed to compose into a single TypeScript module.

```typescript
type PaymentV1 = "new" | "paid";
type PaymentV2 = "PENDING" | "PAID";

type OrderV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  amountVndMinor: string;
  createdAt: string;
  status: PaymentV1;
}>;

type MoneyV2 = Readonly<{
  currency: "VND";
  minorUnits: string;
}>;

type OrderV2 = Readonly<{
  schemaVersion: 2;
  orderId: string;
  total: MoneyV2;
  createdAt: string;
  paymentStatus: PaymentV2;
}>;

type OrderV3 = Readonly<{
  schemaVersion: 3;
  orderId: string;
  total: MoneyV2;
  createdAtEpochMs: number;
  paymentStatus: PaymentV2;
}>;

type VersionedOrder = OrderV1 | OrderV2 | OrderV3;
```

`schemaVersion` is the **discriminant** of the union. TypeScript helps the compiler prevent accessing V1 fields in code accepting only V3, yet that applies only at **compile time**. JSON inputs from files/databases/networks remain `unknown` until validated at runtime.

### 6.1. Separating Storage Schemas From Domain Types

In a real application, `OrderV3` is the **stored/wire data contract**. Internal domain models may use `bigint`, `Date`/epoch, hash indexes, or SoA. Do not force the application to use `minorUnits` strings for every calculation simply because storage uses strings.

Migration functions can produce normalized wire/storage values, while application load paths map further into service-owned domain objects.

## 7. Trust Boundary: Validators Accept `unknown`

`JSON.parse` checks syntax only. A record claiming `schemaVersion:3` can still miss `total`, contain bad amounts, or hold out-of-range timestamps.

We use runnable validators that report errors with field paths.

### 7.1. Primitive Guards

```typescript
function invalid(path: string, reason: string): never {
  throw new Error(path + ": " + reason);
}

function objectAt(
  value: unknown,
  path: string
): Record<string, unknown> {
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value)
  ) {
    invalid(path, "must be an object");
  }

  return value as Record<string, unknown>;
}

function exactKeys(
  value: Record<string, unknown>,
  required: readonly string[],
  path: string
): void {
  const expected = new Set(required);
  for (const key of Object.keys(value)) {
    if (!expected.has(key)) {
      invalid(path + "." + key, "unsupported field");
    }
  }
  for (const key of required) {
    if (!Object.prototype.hasOwnProperty.call(value, key)) {
      invalid(path + "." + key, "missing required field");
    }
  }
}

function stringAt(value: unknown, path: string): string {
  if (typeof value !== "string") {
    invalid(path, "must be a string");
  }
  return value;
}

const ORDER_ID_RE = /^ORD-[A-Z0-9]{6,20}$/;
const MINOR_RE = /^(0|[1-9][0-9]*)$/;
const UTC_MILLI_RE =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/;

function orderIdAt(value: unknown, path: string): string {
  const s = stringAt(value, path);
  if (!ORDER_ID_RE.test(s)) {
    invalid(path, "order ID violates contract");
  }
  return s;
}

function minorAt(value: unknown, path: string): string {
  const s = stringAt(value, path);
  if (s.length > 18 || !MINOR_RE.test(s)) {
    invalid(path, "minor units must be a canonical non-negative integer");
  }
  // Max is 999999999999999999 minor units.
  return s;
}

function epochFromIso(value: unknown, path: string): number {
  const text = stringAt(value, path);

  if (!UTC_MILLI_RE.test(text)) {
    invalid(path, "requires ISO UTC format YYYY-MM-DDTHH:mm:ss.sssZ");
  }

  const epoch = Date.parse(text);
  if (
    !Number.isFinite(epoch) ||
    new Date(epoch).toISOString() !== text
  ) {
    invalid(path, "invalid/non-canonical timestamp");
  }

  return epoch;
}

function isoFromEpoch(value: unknown, path: string): string {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value)
  ) {
    invalid(path, "epoch milliseconds must be a safe integer");
  }

  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) {
    invalid(path, "epoch milliseconds outside Date range");
  }

  const iso = date.toISOString();
  if (!UTC_MILLI_RE.test(iso)) {
    invalid(path, "cannot be represented with 4-digit ISO year");
  }

  return iso;
}
```

A production tool may collect multiple errors instead of failing fast, but should **cap the number of logged/stored errors** and keep sensitive raw data out of error messages.

### 7.2. Scope of Guards

`exactKeys` chooses a **strict schema**: unknown fields are rejected to catch schema mismatches. Systems needing forward compatibility may allow unknown fields per policy. Never silently switch from strict to tolerant without testing compatibility.

`objectAt` works well when inputs come from `JSON.parse` or plain objects. If accepting untrusted runtime objects with custom getters/proxies, property access itself can trigger side effects; system boundaries should accept only properly decoded inputs and bound payloads prior to parsing.

### 7.3. Length and Large Integers

Amounts are stored as **canonical decimal strings** so JSON never rounds large numbers. The validator caps strings at 18 digits before any bigint conversion and forbids `+`, `-`, or leading zeros.

Domain bounds for monetary amounts cannot be inferred from TypeScript's `number`. If the business allows negative numbers for refunds, define a **separate schema or explicit rule** rather than slipping minus signs into the order amount schema.

## 8. Validating V1, V2, and V3 Independently

A major benefit of step-by-step migration is that every version can be checked **before or after** a transformation.

```typescript
function readV1(input: unknown): OrderV1 {
  const o = objectAt(input, "$");
  exactKeys(
    o,
    ["schemaVersion", "id", "amountVndMinor",
     "createdAt", "status"],
    "$"
  );

  if (o.schemaVersion !== 1) {
    invalid("$.schemaVersion", "expected V1");
  }
  const id = orderIdAt(o.id, "$.id");
  const amountVndMinor = minorAt(
    o.amountVndMinor,
    "$.amountVndMinor"
  );
  const createdAt = stringAt(o.createdAt, "$.createdAt");
  epochFromIso(createdAt, "$.createdAt");

  if (o.status !== "new" && o.status !== "paid") {
    invalid("$.status", "invalid V1 status");
  }

  return Object.freeze({
    schemaVersion: 1,
    id,
    amountVndMinor,
    createdAt,
    status: o.status,
  });
}

function readMoneyV2(value: unknown, path: string): MoneyV2 {
  const o = objectAt(value, path);
  exactKeys(o, ["currency", "minorUnits"], path);

  if (o.currency !== "VND") {
    invalid(path + ".currency", "example supports VND only");
  }

  return Object.freeze({
    currency: "VND",
    minorUnits: minorAt(o.minorUnits, path + ".minorUnits"),
  });
}

function paymentAt(value: unknown, path: string): PaymentV2 {
  if (value !== "PENDING" && value !== "PAID") {
    invalid(path, "invalid paymentStatus");
  }
  return value;
}

function readV2(input: unknown): OrderV2 {
  const o = objectAt(input, "$");
  exactKeys(
    o,
    ["schemaVersion", "orderId", "total",
     "createdAt", "paymentStatus"],
    "$"
  );
  if (o.schemaVersion !== 2) {
    invalid("$.schemaVersion", "expected V2");
  }

  const createdAt = stringAt(o.createdAt, "$.createdAt");
  epochFromIso(createdAt, "$.createdAt");

  return Object.freeze({
    schemaVersion: 2,
    orderId: orderIdAt(o.orderId, "$.orderId"),
    total: readMoneyV2(o.total, "$.total"),
    createdAt,
    paymentStatus: paymentAt(
      o.paymentStatus, "$.paymentStatus"
    ),
  });
}

function readV3(input: unknown): OrderV3 {
  const o = objectAt(input, "$");
  exactKeys(
    o,
    ["schemaVersion", "orderId", "total",
     "createdAtEpochMs", "paymentStatus"],
    "$"
  );
  if (o.schemaVersion !== 3) {
    invalid("$.schemaVersion", "expected V3");
  }

  const epochText = isoFromEpoch(
    o.createdAtEpochMs,
    "$.createdAtEpochMs"
  );

  return Object.freeze({
    schemaVersion: 3,
    orderId: orderIdAt(o.orderId, "$.orderId"),
    total: readMoneyV2(o.total, "$.total"),
    createdAtEpochMs: epochFromIso(
      epochText,
      "$.createdAtEpochMs"
    ),
    paymentStatus: paymentAt(
      o.paymentStatus, "$.paymentStatus"
    ),
  });
}
```

### 8.1. Why Validate Each Schema Instead of One "Super-Object"?

Using a single type where every field is optional:

```typescript
type Everything = {
  schemaVersion?: number;
  id?: string;
  orderId?: string;
  amountVndMinor?: string;
  total?: unknown;
  createdAt?: string;
  createdAtEpochMs?: number;
};
```

easily admits states **belonging to no valid version**, such as `schemaVersion=3` containing only V1's `createdAt`.

A tagged union with per-version validators distinguishes **intentionally legacy** data from **corrupted/hybrid** data.

### 8.2. Do Not Let `schemaVersion` Bypass Validation

`schemaVersion:3` does not prove the remaining fields conform to V3. Consumers must still validate V3 (or have equivalent verified trust within controlled storage). Network payloads or historical stores can contain half-written records or records produced by buggy older code.

## 9. Step One: V1 → V2, Lossless Mapping

```typescript
function migrate1To2(source: OrderV1): OrderV2 {
  // Precondition: source has been validated by readV1.
  return Object.freeze({
    schemaVersion: 2,
    orderId: source.id,
    total: Object.freeze({
      currency: "VND" as const,
      minorUnits: source.amountVndMinor,
    }),
    createdAt: source.createdAt,
    paymentStatus:
      source.status === "new" ? "PENDING" : "PAID",
  });
}
```

We do not recompute money using `Number`, alter timestamps, or guess currencies. `"VND"` comes from the **verified V1 contract**.

### 9.1. Check Invariants Immediately After Step 1

```typescript
function assert1To2(before: OrderV1, after: OrderV2): void {
  if (
    before.id !== after.orderId ||
    before.amountVndMinor !== after.total.minorUnits ||
    after.total.currency !== "VND" ||
    before.createdAt !== after.createdAt ||
    (before.status === "new" ? "PENDING" : "PAID") !==
      after.paymentStatus
  ) {
    throw new Error("M1→2 violated business invariants");
  }
}

function migrateAndCheck1To2(source: OrderV1): OrderV2 {
  const output = readV2(migrate1To2(source));
  assert1To2(source, output);
  return output;
}
```

Key distinction: **V2 validation** checks that the output has the right shape; **invariant assertion** checks that the output **preserves the source's meaning**. A V2 record with a syntactically valid amount can still be wrong if migration multiplied the money by 100.

## 10. Step Two: V2 → V3, Changing Timestamp Representation

```typescript
function migrate2To3(source: OrderV2): OrderV3 {
  const epochMs = epochFromIso(
    source.createdAt,
    "$.createdAt"
  );

  return Object.freeze({
    schemaVersion: 3,
    orderId: source.orderId,
    total: Object.freeze({
      currency: source.total.currency,
      minorUnits: source.total.minorUnits,
    }),
    createdAtEpochMs: epochMs,
    paymentStatus: source.paymentStatus,
  });
}

function assert2To3(before: OrderV2, after: OrderV3): void {
  if (
    before.orderId !== after.orderId ||
    before.total.currency !== after.total.currency ||
    before.total.minorUnits !== after.total.minorUnits ||
    before.paymentStatus !== after.paymentStatus ||
    before.createdAt !==
      isoFromEpoch(after.createdAtEpochMs, "$.createdAtEpochMs")
  ) {
    throw new Error("M2→3 violated business invariants");
  }
}

function migrateAndCheck2To3(source: OrderV2): OrderV3 {
  const output = readV3(migrate2To3(source));
  assert2To3(source, output);
  return output;
}
```

Never take a local timestamp lacking a timezone and assume UTC. The example is valid because **V2 defined `createdAt` as canonical UTC ISO milliseconds**.

### 10.1. What If V2 Had Microseconds?

JavaScript `Date` operates at millisecond precision. If V2 contained timestamps with 6 fractional digits, converting directly to `number epochMs` would **lose precision**.

Options then include:

- Use epoch microseconds as `bigint` in RAM, serialized as an integer string or binary integer.
- Split into seconds + nanoseconds under an explicit schema.
- Accept rounding under an approved business contract.
- Reject automatic migration if precision loss is not permitted.

**There is no "correct" migration when the source holds information the target cannot preserve and the domain has not authorized data loss.**

## 11. Pipeline Upgrading V1, V2, or V3 to V3

The goal is one function accepting untrusted input, detecting version, running needed steps, and returning a validated V3 record.

```typescript
type UpgradeResult = Readonly<{
  value: OrderV3;
  appliedSteps: readonly string[];
}>;

function upgradeOrder(input: unknown): UpgradeResult {
  const header = objectAt(input, "$");
  const version = header.schemaVersion;

  if (version === 1) {
    const v1 = readV1(input);
    const v2 = migrateAndCheck1To2(v1);
    const v3 = migrateAndCheck2To3(v2);

    if (
      v1.id !== v3.orderId ||
      v1.amountVndMinor !== v3.total.minorUnits ||
      v1.createdAt !==
        isoFromEpoch(v3.createdAtEpochMs, "$.createdAtEpochMs")
    ) {
      throw new Error("V1→V3 violated cross-step invariants");
    }

    return {
      value: v3,
      appliedSteps: ["1->2", "2->3"],
    };
  }

  if (version === 2) {
    const v2 = readV2(input);
    return {
      value: migrateAndCheck2To3(v2),
      appliedSteps: ["2->3"],
    };
  }

  if (version === 3) {
    return {
      value: readV3(input),
      appliedSteps: [],
    };
  }

  invalid("$.schemaVersion", "unsupported version");
}
```

### 11.1. Guarantees the Example Actually Provides

- Steps execute sequentially from source version to V3.
- Schema-invalid inputs are rejected before producing output.
- Every step validates the target schema and corresponding value invariants.
- V3 inputs pass through the validator without re-running migrations on already-V3 records.
- The function **performs no database writes, emits no messages, and does not mutate input** for normal JSON/POJO objects.

### 11.2. Guarantees the Example Does **Not** Provide

- Does not authorize the caller for the given order ID.
- Does not validate byte size/nesting depth prior to parsing.
- Does not wrap writes in a storage transaction.
- Does not handle unknown historical versions outside V1/V2/V3.
- Does not provide checkpoints/backfills for restarting across millions of records.
- Does not resolve concurrently modified business records.
- Does not guard against arbitrary runtime objects with getter/proxy side effects.
- Does not cover time semantics outside UTC ISO milliseconds.

Those are responsibilities of **system boundaries and operational pipelines**, not things to hide inside a single `upgradeOrder` function.

## 12. Unit Testing and Pipeline Component Checks

```typescript
import { strict as assert } from "node:assert";

const oldRecord: unknown = {
  schemaVersion: 1,
  id: "ORD-ABC123",
  amountVndMinor: "120000",
  createdAt: "2026-02-14T10:30:00.000Z",
  status: "new",
};

const result = upgradeOrder(oldRecord);

assert.deepEqual(result.appliedSteps, ["1->2", "2->3"]);
assert.equal(result.value.schemaVersion, 3);
assert.equal(result.value.orderId, "ORD-ABC123");
assert.equal(result.value.total.currency, "VND");
assert.equal(result.value.total.minorUnits, "120000");
assert.equal(result.value.paymentStatus, "PENDING");
assert.equal(
  new Date(result.value.createdAtEpochMs).toISOString(),
  "2026-02-14T10:30:00.000Z"
);

// Reading valid V3 must not re-run migrations.
const again = upgradeOrder(result.value);
assert.deepEqual(again.appliedSteps, []);
assert.deepEqual(again.value, result.value);

// V2 also follows its own upgrade path.
const v2 = migrateAndCheck1To2(readV1(oldRecord));
const fromV2 = upgradeOrder(v2);
assert.deepEqual(fromV2.appliedSteps, ["2->3"]);
assert.deepEqual(fromV2.value, result.value);

// Invalid input must be rejected, not silently fixed.
assert.throws(() => upgradeOrder({
  ...oldRecord,
  amountVndMinor: "00120000",
}), /amountVndMinor/);

assert.throws(() => upgradeOrder({
  ...oldRecord,
  status: "reversed",
}), /status/);

assert.throws(() => upgradeOrder({
  ...oldRecord,
  createdAt: "2026-02-30T10:30:00.000Z",
}), /createdAt/);

assert.throws(() => upgradeOrder({
  ...oldRecord,
  schemaVersion: 99,
}), /schemaVersion/);
```

A thorough test checks more than `schemaVersion===3`. It compares business values, including instants and money, and verifies invalid data is properly rejected.

### 12.1. Never "Coerce" Errors Into a Default Record

For example:

```typescript
// Wrong when money data is undetermined:
const amount = BigInt(rawAmount || "0");
```

If `rawAmount` is missing or unreadable, defaulting to `0` turns a broken record into a fake valid one. **Quarantine** the record, log its ID and error path per policy, or use an evidence-backed, approved repair workflow.

## 13. Determinism, Idempotency, Retry Safety, and Reversibility

These four properties are related yet distinct.

| Property | Meaning | Example |
| --- | --- | --- |
| **Deterministic** | Same input and rules yield same output | V1 amount `"120000"` always yields V2 with exact same amount |
| **Idempotent** | Repeated application changes nothing after the first run | Reading V3 and upgrading yields the exact same V3 |
| **Retry-safe** | Rerunning after failure corrupts no data and duplicates no side effects | Storage update guarded by version/transaction |
| **Reversible** | Enough information/logic exists to restore source values | Lossless field rename can invert within compatible domain |

### 13.1. A Pure Function Does Not Make the Whole Backfill Idempotent

`migrate1To2` is a pure transformation, yet a pipeline might do:

```text
read V1
write V2
send email
update analytics counter
```

Rerunning that pipeline can send emails twice or double-increment counters, even though the V2 value stays identical.

Distinguish **idempotency of value transformations** from **idempotency of side effects and transactions**.

### 13.2. Not Every Migration Is Reversible

If you convert:

```text
2026-02-14T10:30:00.123456Z
             ↓ truncate to ms
2026-02-14T10:30:00.123Z
```

microseconds are gone and cannot be recovered from V3. Similarly:

- Deleting a field without storing it elsewhere.
- Merging multiple legacy states into one new state.
- Rounding currencies.
- Normalizing IDs in a way that erases case sensitivity.
- Aggregating events and discarding historical ordering.

Lossy migrations require **approval, backups, and recovery/reconciliation plans**; never promise a reverse function when data is insufficient.

## 14. Historical Preconditions and Dirty Data

The lesson's model assumes well-formed V1 records. Long-lived production datasets can be inconsistent:

```text
Row A: status = "new"
Row B: status = "paid"
Row C: status = "Paid"   (historical quirk)
Row D: createdAt = "2026-02-30..."
Row E: amountVndMinor = "120000.00"
Row F: currency omitted, yet business once allowed USD
```

Each anomaly requires an **explicit policy**:

| Defect type | Auto-fixable? | Requirement |
| --- | --- | --- |
| Inconsistent casing | Only if historical contract proves identical meaning | Explicit mapping and tests |
| Nonexistent calendar date | Not via "lenient `Date.parse`" | Quarantine/lookup historical source |
| Ambiguous decimal scale | No | Verify unit and rounding rules |
| Missing foreign key | Never fabricate dummy entities | Referential integrity repair |
| Duplicate IDs | Never blindly pick last row | Evidence-based deduplication rules |
| Unknown enum | Never assign random default | Manual review or updated schema |
| Comma-formatted numbers | Only per known historical locale | Specific parser/version |

### 14.1. Quarantine Is a Useful Outcome

A migration batch might report:

```text
totalRead=100000
validTransformed=99971
quarantined=29
failedToWrite=0
committed=99971
```

This is **not yet a complete migration of the full set**, yet it is an honest result. Decide whether quarantined records may remain past cutover or must be repaired first, and assign clear ownership.

Never silently drop 29 records so the committed count matches an unannounced lowered expectation.

## 15. Relationship Between Schema Version and Store State

When operating a migration, track at least three things:

- **Per-record schema version** (if data allows mixed versions).
- **Storage schema version** (which tables/columns/indexes exist).
- **Application read/write capability** (which versions running binaries read/write).

A timeline might look like:

```text
Day 1:
  DB has V1 columns; app A reads/writes V1.

Day 2:
  DB adds V2 columns/tables; app B reads V1+V2.

Day 3:
  New writers emit V2; older rows gradually backfilled to V2.

Day 4:
  Verify all eligible data.

Day 5:
  Switch readers to V2.

Day 6:
  After rollback window, drop V1 path.
```

Having valid V2 rows does **not mean legacy apps are safe when V1 columns are dropped**. Compatibility must include every consumer: batch jobs, downstream services, scheduled tasks, analytics, event replayers, exports, and older running instances.

## 16. The Expand → Migrate → Contract Strategy

This rollout pattern keeps live systems operational while schemas evolve.

### 16.1. Expand: Extend Without Breaking Old Consumers

- Add new columns/tables/schemas **without removing old structures**.
- Deploy readers understanding both forms or appropriate projections.
- Add validation and metrics, test via canary.
- Never alter the semantics of a column currently used by old consumers.
- Account for indexes, nullability constraints, and DB locking when running DDL.

### 16.2. Migrate: Convert Data in Batches and Reconcile

- Migrate source records with verified versions/revisions.
- Use bounded batches, checkpoints, and rate limiting.
- Keep writer behavior consistent with the transition phase.
- Verify results against invariants, not just row counts.
- Enforce quarantine and retry rules for failures.

### 16.3. Contract: Remove Old Paths Only When Proven Safe

- Confirm all consumers run supported versions.
- Stop writing legacy schemas under an observable plan.
- Reconcile all eligible migrated records.
- Wait out the rollback window or keep backups/undo paths per policy.
- Only then drop old columns, compatibility code, or legacy decoders if no longer needed.

```mermaid
flowchart LR
    A["V1 storage + V1 apps"] --> B["Expand: V2 columns/readers"]
    B --> C["Migrate/backfill batches"]
    C --> D["Verify + cutover reads/writes"]
    D --> E["Contract after rollback window"]
    E --> F["V2-only state"]
```

**No single rollout sequence fits every database.** Some allow schema-on-read; others have table-locking DDL; others use append-only event streams that cannot be updated in place. Adapt expand/migrate/contract to actual system semantics.

## 17. Three Ways to Migrate While Services Keep Writing

### 17.1. Stop Writes in a Maintenance Window

- Block writes at relevant sources.
- Take a backup/consistent snapshot.
- Run migration and verification.
- Cut over applications and reopen writes.

**Pros:** simple consistency reasoning. **Trade-off:** downtime, backlogs, time pressure. Suited to small datasets or systems allowing maintenance windows.

### 17.2. Snapshot Plus Delta Replay

- Capture a **versioned snapshot** or consistent log offset.
- Backfill snapshot records.
- Track post-snapshot changes (CDC/event log).
- Replay deltas in proper order.
- At cutover, ensure zero lost or double-applied changes.

If the snapshot and log offset **do not share a consistent boundary**, updates can be lost or applied twice. Use proper DB/log mechanisms; never treat application wall-clock timestamps as exact cutover boundaries.

### 17.3. Controlled Dual-Write

The application writes both V1 and V2 during a transition phase:

```text
Domain command
   |
   +--> V1 storage
   |
   +--> V2 storage
```

**Risks:** one branch succeeds while the other fails; retries duplicate records; consumers observe diverged versions.

If both live in the **same storage transaction** with suitable guarantees, coordination is stronger. Across two independent services or databases, you need a transactional outbox, CDC, idempotent consumers, reconciliation, or an explicitly designed coordination protocol.

**Never claim "dual-write is atomic" simply because code calls two APIs back to back.**

## 18. Batched Backfill: Every Row Needs a Source Version

A migration on a concurrently written store should track at least:

```text
recordId
sourceSchemaVersion
sourceRevision (or appropriate sequence/LSN)
destinationSchemaVersion
migrationStep
conversionResult
commitStatus
```

Suppose record `ORD-ABC123` is read at revision 17. While the script computes V3, the application updates the record to revision 18.

```text
T0: Backfill reads Order rev=17
T1: App writes Order rev=18
T2: Backfill attempts to write result converted from rev=17
```

If T2 overwrites unconditionally, it can erase the latest update. **A migration valid for revision 17 is not automatically valid for revision 18.**

### 18.1. Conditional Write / Optimistic Concurrency

One technique is a conditional update on the source revision. Illustrative SQL pseudocode for **one table holding both source data and target columns**:

```sql
-- Table/column names are illustrative, not complete migration DDL.
UPDATE orders
SET
    schema_v3_json = :validated_v3_json,
    migrated_from_revision = :source_revision
WHERE
    order_id = :order_id
    AND revision = :source_revision
    AND (
        migrated_from_revision IS NULL
        OR migrated_from_revision < :source_revision
    );
```

After running this:

- **1 row updated:** conversion committed while the row remained at the read revision.
- **0 rows updated:** the revision may have changed, data may already be migrated, or another condition failed; **re-read** and classify rather than assuming success.
- If the operation committed yet the connection dropped before receiving the response, retries must inspect **target state** before rewriting.

This example assumes source `revision` increments on every payload-affecting change. If new writers edit the V3 column directly without maintaining the version protocol, the conditional update above **cannot protect data on its own**. One authoritative versioning mechanism must govern the entire write path.

### 18.2. One Transaction Cannot Cover an Entire Large Migration

A per-row/batch transaction keeps individual DB changes consistent. It does not make millions of rows one global transaction unless you intentionally design and accept the cost of such a transaction.

Do not hold transactions open for hours just to claim "atomicity": it increases lock contention, stalls vacuum/version cleanup, or exhausts DB resources.

## 19. Distinguishing Resume Checkpoints From Committed State

A checkpoint usually says only: "during this scan, records up to key `K` were **processed or had recoverable outcomes recorded**."

It does not automatically guarantee:

- Every record with ID `< K` is now on the new schema.
- Failed records have been repaired.
- Updates occurring after the scan have been migrated.
- External side effects have committed.
- Source data contains no newly inserted records with keys `< K`.

### 19.1. Why Offset Pagination Is Error-Prone

```text
SELECT ... ORDER BY id LIMIT 1000 OFFSET 200000
```

If rows are inserted/deleted or the result set shifts, offsets can skip or duplicate rows across batches. Even on static data, huge offsets can be expensive depending on the engine.

A more controllable alternative is **keyset pagination** over a stable key:

```sql
SELECT id, revision, schema_version, payload
FROM orders
WHERE id > :last_seen_id
  AND id <= :high_water_id
ORDER BY id
LIMIT :batch_size;
```

Still, it carries assumptions:

- Keys have a strict total order and never mutate during the scan.
- `high_water_id` is pinned by the snapshot/plan.
- New rows inserted with IDs `< lastSeen` **will not be visited automatically**; you need write-path guards, CDC, or catch-up passes.
- Scanning across deletions or moved keys still requires reconciliation.

### 19.2. Correct Order: Commit Data → Save Checkpoint

```text
Start batch #42
  read rows
  migrate + validate
  commit migrated records
  commit quarantine records if any
  persist checkpoint (lastSeenId)
End batch #42
```

If the script crashes **after data commits but before checkpointing**, it will re-read the batch. Therefore writes must be **retry-safe/idempotent**.

If the checkpoint is saved **before data commits**, a crash can leave records **unprocessed**. That ordering is dangerous.

In systems supporting transactions spanning both data and checkpoints, commit them atomically together; otherwise use **safe replay** and idempotency checks.

## 20. A Batched Migration Runner With Clear Contracts

The TypeScript code below is an **implementation skeleton for a storage adapter** and does not connect to a real DB. It reuses `upgradeOrder` from earlier.

### 20.1. Defining Storage Responsibilities

```typescript
type SourceRow = Readonly<{
  id: string;
  revision: number;
  payload: unknown;
}>;

type CommitResult =
  | "saved"
  | "already-current"
  | "source-changed";

type QuarantineRecord = Readonly<{
  runId: string;
  id: string;
  sourceRevision: number;
  reason: string;
}>;

interface MigrationStore {
  scanAfter(
    afterId: string | null,
    highWaterId: string,
    limit: number
  ): Promise<readonly SourceRow[]>;

  // Must be a conditional write in storage, never overwriting newer
  // revisions. "already-current" holds only if existing V3 matches
  // expected output.
  commitIfUnchanged(
    id: string,
    sourceRevision: number,
    next: OrderV3
  ): Promise<CommitResult>;

  // Upsert keyed by (runId, id, sourceRevision) for retry safety.
  quarantine(error: QuarantineRecord): Promise<void>;

  // Checkpoint persisted durably after batch results commit.
  saveCheckpoint(
    runId: string,
    lastSeenId: string
  ): Promise<void>;
}
```

These interfaces are **contracts**. A real adapter must implement transactional conditions, canonical comparison, checkpoint durability, and backend error handling. TypeScript interfaces alone do not guarantee those behaviors.

### 20.2. Bounded Batch Loop

```typescript
type BackfillStats = {
  scanned: number;
  saved: number;
  alreadyCurrent: number;
  quarantined: number;
};

async function backfillToV3(
  store: MigrationStore,
  runId: string,
  highWaterId: string,
  startingAfterId: string | null,
  batchSize = 500
): Promise<BackfillStats> {
  if (
    !Number.isSafeInteger(batchSize) ||
    batchSize < 1 ||
    batchSize > 5000
  ) {
    throw new RangeError("Invalid batchSize");
  }

  const stats: BackfillStats = {
    scanned: 0,
    saved: 0,
    alreadyCurrent: 0,
    quarantined: 0,
  };
  let cursor = startingAfterId;

  while (true) {
    const rows = await store.scanAfter(
      cursor,
      highWaterId,
      batchSize
    );

    if (rows.length === 0) return stats;
    if (rows.length > batchSize) {
      throw new Error("Storage returned more than batchSize");
    }

    for (const row of rows) {
      // Enforce cursor and ID ordering at application boundary.
      if (
        (cursor !== null && row.id <= cursor) ||
        row.id > highWaterId
      ) {
        throw new Error("Storage violated keyset range");
      }

      let result: UpgradeResult;

      try {
        result = upgradeOrder(row.payload);
      } catch (cause) {
        const reason = cause instanceof Error
          ? cause.message
          : "Unknown conversion error";

        await store.quarantine({
          runId,
          id: row.id,
          sourceRevision: row.revision,
          reason,
        });
        stats.quarantined++;
        stats.scanned++;
        cursor = row.id;
        continue;
      }

      if (result.value.orderId !== row.id) {
        throw new Error(
          "Payload orderId does not match storage key"
        );
      }

      const commit = await store.commitIfUnchanged(
        row.id,
        row.revision,
        result.value
      );

      if (commit === "source-changed") {
        // Never skip a modified row.
        // Abort before batch checkpoint; resume from prior checkpoint.
        throw new Error("Concurrent update: " + row.id);
      }
      if (commit === "saved") stats.saved++;
      else stats.alreadyCurrent++;

      stats.scanned++;
      cursor = row.id;
    }

    // If checkpoint fails, the batch can replay.
    // commitIfUnchanged and quarantine must be retry-safe.
    await store.saveCheckpoint(runId, cursor!);
  }
}
```

### 20.3. What Must Be Verified in Real Implementations?

This skeleton assumes:

- `scanAfter` returns rows **strictly increasing by ID** (verified by the adapter). If duplicate IDs appear while cursor advances, the loop guard catches many cases.
- `highWaterId` comes from a consistent run plan rather than being derived ad hoc from the last key of each batch.
- `commitIfUnchanged` guarantees race-free conditional writes and proper semantics when V3 already exists.
- `quarantine` persists durably and idempotently rather than merely logging to console.
- On mid-batch failure, the checkpoint does not advance, allowing safe batch replay without duplicating effects.
- `runId`, checkpoints, and source records have clear lifetimes.
- `row.revision` is reliable and properly ordered.
- Rows belong to a consistent source snapshot or have a catch-up mechanism for post-read changes.

**Production improvement:** classify errors into data errors (quarantine) vs. programming/transient errors (retry/fail-fast). The illustrative skeleton catches every exception from `upgradeOrder` into quarantine; in production, a programming bug or runtime failure must never be labeled "bad data" and skipped millions of times. Define a distinct `MigrationValidationError` type to separate them.

### 20.4. Watch Out for Cursor and Checkpoint Edge Cases

If a row updates after being scanned and `commitIfUnchanged` returns `source-changed`, the code throws without advancing the checkpoint. On retry from the prior checkpoint, that row is re-read with its new revision.

However, if the backend **filters out rows of certain statuses** from `scanAfter` or inserts keys behind the cursor, keyset scanning alone will miss them. Use reconciliation/CDC or write-path migration to ensure all eligible records are covered.

## 21. Dry Run: Run the Same Validators Without Committing

A good dry run does more than count rows. It should:

1. Read the exact same source scope and snapshot/consistency level as the planned run.
2. Parse/validate source schemas.
3. Execute full migration functions.
4. Validate schemas at every step and assert invariants.
5. Aggregate failure reasons by field and version.
6. Estimate output size, batch count, throughput, and resource cost.
7. Write nothing to primary columns/tables and emit no business side effects.
8. Output summary counts plus **redacted** sample IDs.

```text
Migration: order_v1_v3_2026_12
Mode: DRY_RUN
Source snapshot: ...
Total scanned:      1,245,801
Valid for V3:       1,245,770
Quarantined:               31
Unsupported versions:       0
Mismatched IDs:             0
Amount differences:         0
Timestamp losses:           0
Projected bytes:       ...
Status: NOT_READY (31 unresolved records)
```

This report structure is **illustrative**, not real measurements. If completion criteria demand 100%, failing rows must be fixed or policy-approved before declaring migration complete.

### 21.1. Dry Run Does Not Replace Post-Commit Verification

Even after a clean dry run, data can change between the test and the real run. JIT/cache behavior, storage quotas, network errors, and concurrent updates can still break the write phase. Always run separate **post-commit verification**.

## 22. Separate Preparation, Data Conversion, and Publication

A testable pipeline should have clear boundaries:

```mermaid
flowchart TD
    A["Inventory + backup + dry run"] --> B["Prepare schema/readers"]
    B --> C["Freeze scope/high-water mark"]
    C --> D["Read batch + validate source"]
    D --> E["Migrate step-by-step + assert invariants"]
    E --> F["Conditional commit + checkpoint"]
    F --> G["Catch up concurrent writes / CDC"]
    G --> H["Verify data + app compatibility"]
    H --> I{"Exit criteria met?"}
    I -->|No| J["Fix/retry/quarantine; keep V1"]
    J --> H
    I -->|Yes| K["Cutover readers/writers per plan"]
    K --> L["Observe + rollback window"]
    L --> M["Contract old schema"]
```

**Committing target data** and **promoting the target schema as source of truth** are two separate decisions. You may migrate 100% of rows to V3 yet still keep V1 until old consumers are gone.

### 22.1. Distinguish Validated Data From Released Features

A `MIGRATION_VALIDATED` event can be recorded once data invariants pass. A `READ_FROM_V3` feature flag turns on only once new application binaries are deployed and rollback plans are ready.

Separating these states prevents a finished script from triggering an unintended public API change.

## 23. Database Migrations: Plan DDL and Data Separately

A migration usually involves two kinds of work:

- **DDL/schema:** creating tables/columns/indexes/constraints, changing types, or dropping columns.
- **DML/data:** backfilling data, converting values, repairing relationships, reconciling.

Example creating a new column:

```sql
-- Assumes DBMS supports corresponding syntax.
ALTER TABLE orders
ADD COLUMN total_minor_v2 TEXT NULL;

-- Backfill is a separate step with validation and batch limits.
-- Consider NOT NULL only after verification passes.
```

Do not immediately run:

```sql
ALTER TABLE orders
DROP COLUMN amount_v1;
```

while old applications or rollback paths still depend on that column.

### 23.1. Add Constraints in Stages

Constraints such as:

- `NOT NULL`.
- `UNIQUE(order_id)`.
- Foreign keys.
- Domain/currency/amount checks.
- Indexes required for new queries.

can cause backfill or new write paths to fail if legacy data violates them. Some databases offer online/less-locking index creation or deferred constraint validation; exact capabilities and semantics **depend on the database/version**. Never apply generic production DDL across engines without checking locking, I/O, and rollback.

### 23.2. Altering Column Types Can Be Very Expensive

`ALTER COLUMN TYPE` can force rewriting large amounts of data, holding locks, or swelling logs/WAL depending on the engine and type change. Adding a new column + backfilling + switching readers is often safer than altering in place.

### 23.3. A "Modified" Schema Can Still Hold Old Data

Adding `total_minor_v2` does not mean every row already has a value. DDL success and backfill success are **two independent verifications**.

## 24. Migrating Event Logs Differs From Updating State Tables

An event log typically stores **immutable historical events**. There are at least two ways to read old versions:

### 24.1. Upcast on Read

```text
Persistent event V1
     |
  decode V1
     |
  upcast V1 → V2 → V3
     |
  event handler V3
```

Pros: leaves historical log bytes intact; allows fast deployment of new consumers. Cons: must retain old decoders/upcasters, replay incurs extra CPU, and versions require management.

### 24.2. Rewrite Historical Data

Converting an entire V1 log into V3 storage format reduces legacy reader burden, yet is sensitive to:

- Event identity.
- Global ordering and per-aggregate ordering.
- Content hashes/signatures/integrity.
- Log offsets/cursors and active consumers.
- Audit requirements.
- Replay determinism.
- Backups and long-term source verifiability.

Never replace `eventId` or `sequence` with fresh IDs just because a new V3 object was created.

### 24.3. Do Not "Upgrade Historical Facts" Using Current Data

A V1 `OrderPaid` event might lack payment method. V3 needs `paymentMethod`. An upcaster must not grab the customer's **current `paymentMethod`** and attach it to the historical event unless there is proof that event actually used it.

If unknown, the new schema must allow unknown/missing for historical events, or rely on verified historical enrichment.

### 24.4. Replay and Side Effects

Replaying events into a projection must never automatically re-send emails, trigger payments, or fire webhooks. Separate **pure state projection** from **side-effect handling** and define an explicit replay mode. An event can be reprocessed safely into projections via idempotent revision checks, whereas emails are not naturally idempotent.

## 25. When Migration Cannot Infer Target Values

When designing a conversion step, classify target fields:

| Target field kind | Example | Strategy |
| --- | --- | --- |
| **Direct rename** | `id → orderId` | Copy, validate ID |
| **Lossless normalization** | `createdAt ISO ms → epochMs` | Parse and reverse-compare instant |
| **Deterministic derivation** | Total from complete line items | Compute and cross-check |
| **Grounded default** | Currency VND per historical V1 contract | Document assumption/version |
| **External lookup** | Region from versioned snapshot table | Record source version and lookup errors |
| **Uninferable unknown** | Unrecorded payment method | Keep unknown or quarantine |
| **Lossy conversion** | Microseconds → milliseconds | Only when authorized by business policy |
| **Sensitive new field** | New identifier derived from PII | Needs authorization/privacy policy |

This classification prevents **plugging in defaults just to silence errors** and claiming success.

### 25.1. External Enrichment Makes Migration Impure

```text
V1 record
    |
lookup customer country from live API
    |
add country to V2 record
```

If the API returns different data tomorrow, the exact same V1 record can produce a different V2 record. You must:

- Record the exact **source snapshot/version** used for enrichment.
- Cache/resume idempotently against the pinned source.
- Handle timeouts/rate limits and missing results.
- Store sufficient evidence for reconciliation.
- Enforce authorization and PII checks.

Without a pinned snapshot, migration is no longer deterministic over V1 inputs alone.

## 26. Multi-Tier Reconciliation: Beyond Row Counts

Reconciliation should check structure, values, and behavior.

### 26.1. Tier 1 — Coverage and State

- How many source records are in scope?
- How many converted, retried, or quarantined?
- Any duplicate IDs or missed keys?
- Are the source snapshot and high-water mark still valid?
- How many records remain on V1/V2/V3?
- Are any writers still creating V1 after cutover?

### 26.2. Tier 2 — Values and Invariants

- Does every ID exist at the destination?
- Do amounts have the exact **integer value in the right unit**?
- Is enum mapping total?
- Do timestamps denote the exact same instant?
- Do totals by group/currency/status match?
- Are references, uniqueness, and relationships preserved?

**Aggregation alone is insufficient:** two records can swap amounts without changing the total. Use sampling, per-ID checks, or independent comparisons depending on assurance needs.

### 26.3. Tier 3 — Functional and Operational

- Do new applications read V3 records cleanly?
- Do new queries/indexes return accurate results?
- Do retry, rollback, and canary paths work?
- Are p95/p99 latency, DB load, GC, memory, and replication lag acceptable?
- Are logs and metrics capturing both permanent and transient errors?
- Can historical jobs/reports read migrated data?

### 26.4. Independent Verification When High Confidence Is Needed

If both the migrator and verifier call the same buggy function, both can agree on the wrong answer. For critical data, use:

- An independent verifier implementation or SQL assertions.
- Approved golden cases.
- Sums/balances by unit against authoritative sources.
- Record-by-record checks comparing source snapshots against actual outputs.
- Reverse conversions on truly lossless steps.

In particular, **schema validation** verifies only output validity, not that values were mapped faithfully from source.

## 27. Property-Based and Metamorphic Testing

Beyond concrete examples, test properties over automatically generated datasets.

### 27.1. Key Properties

1. For every valid V1, `upgradeOrder(v1)` produces a valid V3.
2. `orderId` equals legacy `id`.
3. `minorUnits` equals V1's normalized amount string identically.
4. Status mapping strictly obeys the two-value rule.
5. V3's timestamp converted back to ISO matches V1's timestamp.
6. Stepwise V1→V2→V3 equals the combined upgrade result.
7. Upgrading an already-valid V3 applies zero migration steps.
8. Pure transformations never mutate input objects.
9. Unsupported versions are rejected.
10. Invalid inputs raise controlled errors without creating "fake valid" records.

### 27.2. Simple Generated-Value Test Loop

```typescript
function makeOldOrder(
  index: number,
  paid: boolean
): OrderV1 {
  const suffix = String(index).padStart(6, "0");
  return {
    schemaVersion: 1,
    id: "ORD-" + suffix,
    amountVndMinor: String(index * 17),
    createdAt: "2026-02-14T10:30:00.000Z",
    status: paid ? "paid" : "new",
  };
}

for (let i = 0; i < 10_000; i++) {
  const original = readV1(makeOldOrder(i, i % 3 === 0));
  const upgraded = upgradeOrder(original).value;

  if (upgraded.orderId !== original.id) {
    throw new Error("Identity not preserved");
  }
  if (upgraded.total.minorUnits !== original.amountVndMinor) {
    throw new Error("Money not preserved");
  }
  if (
    isoFromEpoch(
      upgraded.createdAtEpochMs,
      "$.createdAtEpochMs"
    ) !== original.createdAt
  ) {
    throw new Error("Instant not preserved");
  }
  if (
    upgraded.paymentStatus !==
    (original.status === "new" ? "PENDING" : "PAID")
  ) {
    throw new Error("Wrong status mapping");
  }
}
```

This is a **deterministic test loop**, not a full property-based framework. You can add seeded random generators with shrinking to find minimal counterexamples, or use a dedicated testing library.

### 27.3. Metamorphic Testing

A useful metamorphic property: permuting **batch order** must not alter **per-ID V3 values**, provided records are independent and no order-dependent external lookup exists.

Note that this **does not hold by default** for ordered event sourcing or migrations updating shared aggregates. Apply the property only when the contract permits.

## 28. Testing Determinism With Cross-Language Fixtures

When data is written by Java and read by TypeScript (or vice versa), maintain **golden vectors**:

```text
Approved V1 JSON
    |
 Java V1→V3
    |
 V3 expected semantic fields
    |
 TypeScript V1→V3
    |
Compare identical value/unit/time
```

Watch out for:

- Java `BigInteger`/`BigDecimal` vs. JS `bigint`/`Number` representation rules.
- Java `Instant` retaining nanoseconds vs. JS `Date` storing only milliseconds.
- Unknown enums/fields handled per schema rather than arbitrary switch defaults.
- JSON object key order not necessarily carrying semantics; byte-level equality requires explicit canonicalization.
- Unicode normalization, locale, and timezone specifications.

A migration reading V1 cleanly in one runtime does not automatically read every JSON/binary variant produced by another language.

## 29. Optimizing Backfill: Batching, Locality, SoA, and ECS

Most migration work is **I/O, validation, and structural conversion**, yet for massive datasets memory layout can still matter.

### 29.1. Small Batches, Bounded Memory

```text
Read 500 records
     |
Validate + migrate in owned workspace
     |
Write conditional batch
     |
Checkpoint
     |
Next 500
```

Loading 50 million records into one `Array<object>` can exhaust RAM/GC. Bounded batches help:

- Keep peak memory predictable.
- Amortize database/network I/O in chunks.
- Retry small units of work.
- Isolate source vs. destination errors.
- Throttle pace to backend capacity.

### 29.2. When to Move Batches to SoA?

Suppose a migration must recompute a formula over millions of numbers and verify multiple checks. Hot columns can be placed into:

```text
ids[]
amountMinor[]
quantity[]
timestamps[]
validityBitmap[]
```

Then run chunked transformations exploiting spatial locality, SIMD if supported by compiler/runtime, and exclusive worker ownership.

However:

- Source data must be **validated before entering SoA**.
- 64-bit/128-bit money and decimals must never be rounded by forcing into `Float64Array`.
- ID mappings must stay aligned through sorting/compaction.
- Same-index entries across columns must belong to the same record.
- Projecting back to wire/storage schemas still needs validation.
- There is no reason to build SoA just to rename two fields on a few hundred rows.

### 29.3. ECS Entity Migration Differs From Schema Migration, Same Invariants

In ECS, adding/removing components moves entities across archetypes/chunks; component schemas and storage layouts can change in new releases.

When upgrading a component V1→V2 in a world snapshot:

- Preserve entity IDs/handles and generations.
- Convert component payloads under explicit versions.
- Validate aligned columns per row.
- Publish only after structural barriers complete.
- Never serialize a world while another worker compacts it.
- Plan for reading old snapshots via verified converters.

Never equate dense row indices with durable identity; an entity count that "migrates cleanly" can still scramble `Position`/`Velocity` mappings.

## 30. Parallel Execution: Which Partitions Are Truly Independent?

Records can be split across partitions, yet "each worker reads an ID range" is safe only when:

1. Every record converts **independently**.
2. Workers do not write overlapping destination keys.
3. Referential constraints have a validation/commit plan.
4. Timestamps, counters, sequences, or numbering do not depend on processing order.
5. Checkpoints and quarantine are partitioned or coordinated properly.
6. Cutover waits until every partition meets exit criteria.
7. Source writes are coordinated via revisions, CDC, or barriers.

### 30.1. Cross-References Need at Least One Reconciliation Phase

If `customers` and `orders` migrate in parallel, an order may point to a customer not yet created at the destination. Options:

- Migrate entity tables first, then link tables.
- Load staging tables and validate foreign keys at the end of the phase.
- Organize migrations as a dependency DAG.
- Publish only once all required relationships exist.

A valid **migration DAG** is usually safer than pretending every table is independent.

### 30.2. Parallelism Does Not Eliminate Logic Races

Two workers updating a shared aggregate total or creating records with the same business ID can collide. Use key partitioning, conditional writes, or coordinators rather than relying on CPU scheduling luck.

## 31. Checksums, Row Hashes, and Limits of Hash Reconciliation

Hashes help quickly detect differences between source and destination after **normalizing to identical semantics**.

For example:

```text
Canonical(orderId, currency, amountMinor, instant, status)
         |
       Hash
         |
  compare source-normalized vs V3
```

Keep in mind:

- Differing JSON bytes can mean the same thing; canonicalize first.
- Precision-losing conversions will not hash identically without explicit rounding rules.
- Hash collision cannot be proven impossible for every scheme; value checks may still be needed for critical data.
- Whole-table hashes can collide under swapped-row bugs if aggregation drops identity.
- Hashes for **corruption detection** differ from digital signatures/HMACs for source authentication.
- Canonicalization must be identical across producer and consumer.

### 31.1. Choosing the Reconciliation Key

Reconcile by business ID and source revision:

```text
(orderId, sourceRevision) → normalized invariant fields
```

rather than row position. A valid concurrent update can advance the destination past the source snapshot; compare by revision rather than falsely flagging fresh changes as errors.

## 32. Rollback, Roll-Forward, Backups, and Post-Cutover Writes

A rollback plan must answer: **roll what back to which point in time?**

### 32.1. Code Rollback Is Not Data Rollback

If V3 has written fields V1 does not understand, redeploying V1 binaries can:

- Fail to parse new records.
- Strip fields when overwriting.
- Misinterpret units or timestamps.
- Emit events V1 consumers cannot understand.

Code rollback is therefore safe only when the **compatibility contract** permits it.

### 32.2. Reverse Migration Works Only When Lossless

V3→V2 can invert `epochMs→ISO` if all instants fall within the canonical range, and V2→V1 can invert status/amount under the example's one-to-one mapping. Yet if V3 writers begin emitting USD or status `REFUNDED`, V1 cannot represent them.

Having a reverse function over **the V1→V3 subset** does not mean every newly created V3 record can downgrade.

### 32.3. Restoring Backups Can Lose New Writes

Suppose a backup ran at 10:00, cutover occurred at 10:30, and orders kept arriving until 11:00. Restoring the 10:00 backup **loses all orders created since then** without transaction replay/recovery.

Define RPO/RTO, restore points, write freezes, log replay, and acceptance criteria. "We have backups" is only part of a recovery plan.

### 32.4. Roll-Forward Is Sometimes Safer

If new writers have already emitted V3 records with semantics that cannot be downgraded, fixing the migration and continuing forward on V3 can carry less risk than forcing everything back to V1. Maintain read compatibility or support hooks per release plan.

## 33. Observability and Completion Criteria

A production migration job needs metrics tagged by **runId, source version, destination version, batch, partition**—without exposing unnecessary sensitive data.

### 33.1. Recommended Metrics

| Metric | Meaning |
| --- | --- |
| `records_scanned` | Source records scanned |
| `records_validated` | Inputs passing source schema |
| `records_migrated` | Successful conditional writes |
| `records_already_current` | Existing/equivalent V3 records |
| `records_quarantined` | Records needing repair/investigation |
| `records_conflicted` | Revision conflicts from concurrent writes |
| `batch_latency_ms` | Time to read/validate/write one batch |
| `checkpoint_age` | Is the job stalled? |
| `migration_lag` | Lag behind source updates |
| `read_error_rate` | Are new readers handling destination data cleanly? |
| `invariant_mismatch_count` | Violated invariants |
| `storage_pressure` | DB CPU, I/O, WAL/replication, memory |

**Never use record count as the sole criterion.** One record with wrong money can be worse than thousands of uncopied rows not yet published.

### 33.2. Example Exit Criteria

Before switching all readers to V3, a system may require:

1. 100% of in-scope records **migrated or under approved exceptions**.
2. Zero missing/duplicate IDs and zero mismatches in money, status, or timestamps.
3. New write paths emit no V1 records past the switch point per policy.
4. CDC backlog/catch-up within acceptable bounds.
5. Critical consumers tested against V3.
6. Performance/SLOs within limits.
7. Backup/restore/rollback or roll-forward plans tested.
8. Quarantine/retry queues have owners and closure workflows.
9. Audit trails sufficient to prove migration execution.
10. Contract phase does not start while V1-dependent consumers remain.

Thresholds vary by system; what matters is **defining them upfront**, not lowering the bar after errors appear.

## 34. Security, Access Control, and Sensitive Data

Migrations often read massive datasets and hold write privileges across schemas, creating broader blast radius than normal requests.

### 34.1. Least Privilege and Separation of Duties

- Migration accounts have read/write access only to required tables/fields.
- Never use broader production admin credentials than necessary.
- Keep secrets in proper secret managers, never hardcoded in scripts or logs.
- Require peer review/approvals for destructive steps.
- Bound blast radius if jobs fail or are misused.

### 34.2. Redaction in Error Reports

`QuarantineRecord.reason` must not embed entire objects containing PII/secrets. Store record ID, source revision, error code, and field path; keep detailed payloads in a protected store with retention policies.

### 34.3. Never Turn Production PII Into Public Fixtures

Golden vectors can use purposefully crafted synthetic data. If real data is needed for diagnosis, follow internal policies on anonymization/redaction and access control.

### 34.4. Auditing Data Changes

A migration touching critical data should record:

```text
runId, migrationId, code/build version, operator/approver,
source snapshot/offset, step versions,
start/end time, counts, error summary,
verification evidence, cutover decision
```

This is audit metadata, not an excuse to dump sensitive payloads into logs.

## 35. Common Misconceptions

**"We renamed the column, so the data is migrated."** False. Rows may still lack values or hold wrong meanings, and old apps may still query the old name.

**"Changing `schemaVersion` to 3 is enough."** False. Every field must match V3 and preserve invariants from the source version.

**"TypeScript casting to V3 is a conversion."** False. Type assertions neither transform nor validate runtime values.

**"Valid JSON means valid domain contract."** False. Types, units, IDs, timestamps, references, and bounds must all be checked.

**"A pure deterministic function makes the entire job idempotent."** False. Writes, checkpoints, messages, and retries have separate semantics.

**"Rerunning the migration is safe because SQL UPDATE writes the same fields."** False. It can overwrite concurrent writes or repeat side effects.

**"Past checkpoint K, all keys < K are guaranteed to be V3."** False if quarantine records, concurrent inserts, or out-of-protocol writes exist.

**"Using OFFSET is a stable resume strategy on changing tables."** False. Offsets shift when rows are added or removed.

**"Dual-write is atomic because code calls two functions sequentially."** False. Two stores require shared transactions, coordination, or reconciliation.

**"With CDC, you don't need a consistent snapshot."** False. Snapshot boundaries and log offsets must align to avoid drops or duplicates.

**"Checking the table-wide sum of amounts suffices."** False. Swapping amounts between two IDs leaves the aggregate sum unchanged.

**"Validating V3 proves the migration preserved information."** False. A valid output can still diverge from its source; assert invariants explicitly.

**"You can default missing historical fields to 0/false."** Only when a business contract proves it accurate. Otherwise mark unknown or repair with evidence.

**"Old event logs should always be rewritten to the new schema."** False. Upcast-on-read can be better depending on audits, replay, and compatibility.

**"Deploying a rollback equals rolling back data."** False. New data may not downgrade, and restoring old backups can lose post-cutover writes.

**"More parallel backfill workers are always better."** False. Database I/O, lock contention, replication lag, and memory quickly bottleneck.

**"Moving to SoA speeds up every migration."** False. When parsing, validation, and I/O dominate, packing overhead can outweigh gains.

**"A migration succeeded if it finished without throwing."** False. Coverage, invariants, verification, cutover, and exception ownership are all required.

## 36. Testable Migration Implementation Checklist

| Stage | What to confirm |
| --- | --- |
| **Scoping** | Source versions, datasets, key ranges, consumer count? |
| **Contract** | Schemas, units, nullability, enums, temporal precision? |
| **Preconditions** | Does historical data satisfy every step's assumptions? |
| **Invariants** | How are IDs, money, states, instants, order, and references preserved? |
| **Step design** | Independent `Vn→Vn+1` functions, each validating output? |
| **Uninferable data** | Policies for unknown, defaults, enrichment, quarantine? |
| **Testing** | Golden, property-based, cross-version, and lossless round-trips? |
| **Preflight** | Dependency inventory, backup/snapshot, dry run, permissions? |
| **Expand** | New schemas/readers ready without breaking old consumers? |
| **Concurrency** | Revision guards, CDC, write paths, and transactions correct? |
| **Batching** | Stable keysets, bounds, source of truth, and high-water marks? |
| **Retries** | Idempotent commits, checkpoint-after-data, durable quarantine? |
| **Verification** | Coverage, per-ID values, aggregates, and app behavior? |
| **Cutover** | Metrics, canary, rollback window, and exit criteria met? |
| **Contract** | Old consumers gone, backup/restore policy clear? |
| **Audit** | Run ID, code version, source version, evidence, and exceptions? |
| **Performance** | Memory, DB load, log growth, lag, p95/p99 within budget? |
| **Security** | Least privilege, PII redaction, retention, and approvals? |

A **testable migration** is one whose outcome can be **refuted or confirmed by explicit criteria**, not a heavily commented or fast-running script.

## 37. Practice Exercises

### Exercise 1: Writing a Three-Version Contract

Given V1 with `id`, `amountVndMinor`, `createdAt`, `status`. V2 groups currency/amount and updates the status enum. V3 converts timestamps to epoch milliseconds.

**Task:** Write schemas for each version, list preconditions to prove from historical data, and list V1→V3 invariants.

**Hint:** VND may be populated only if the V1 contract was genuinely VND-only; amount and instant must stay invariant.

### Exercise 2: Catching a Broken Conversion

A developer writes:

```typescript
const total = Number(old.amountVndMinor) / 100;
```

and saves `total` as a JSON number.

**Task:** Identify two risks involving units and precision; propose a bit-exact migration.

**Hint:** Use decimal/integer strings or `bigint` per contract. Never silently switch minor units to major units without policy.

### Exercise 3: Verifying Timestamps

V2 contains `"2026-02-14T10:30:00.000Z"`.

**Task:** Prove conversion to epoch milliseconds preserves the exact instant via reverse check. What happens if input contains microseconds?

**Hint:** `new Date(epoch).toISOString()` must match. V3 epoch milliseconds cannot preserve full microseconds.

### Exercise 4: Dirty Historical Data

Out of 10,000 rows, 12 have status `"Paid"`, 4 have invalid timestamps, and 2 have amounts formatted as `"120.000"`.

**Task:** Design repair/quarantine policies; which cases can be auto-repaired with evidence? Why not default to `0`?

**Hint:** Require historical specifications for each defect type. Do not guess from field names alone that `.` is a thousands separator.

### Exercise 5: V3 Validation Alone Is Insufficient

A V3 record has valid total `"500000"`, whereas its V1 source had `"50000"`.

**Task:** Write an amount-preservation assertion and explain why `readV3` cannot catch this bug.

**Hint:** Output can be schema-valid yet semantically wrong. Compare per-ID and by source revision.

### Exercise 6: Two-Level Idempotency

`migrate1To2` called twice on the same V1 yields identical V2. The job also emits `OrderMigrated` after writing.

**Task:** Why can the job still emit duplicate events? Design an idempotency key or transactional outbox.

**Hint:** A pure transformation does not control network side effects.

### Exercise 7: Concurrent Writes

Backfill reads revision 17, then a writer updates to revision 18 before the job commits.

**Task:** Write the SQL condition preventing overwriting revision 18, and explain how to handle `0` affected rows.

**Hint:** Conditional update on source revision; re-read and requeue rather than marking done.

### Exercise 8: Checkpoint After Commit

A batch has 500 rows; 400 are written before the process crashes prior to saving the checkpoint.

**Task:** Explain how to resume without duplicating data. Why is checkpointing before data commit more dangerous?

**Hint:** Replay the batch with idempotent commits and skip rows already on V3.

### Exercise 9: High-Water Mark and New Inserts

Keyset scan has passed ID `ORD-500000`. A new writer inserts a record with ID `ORD-400000`.

**Task:** Why will subsequent scans miss this record? Propose snapshot+CDC or write-path guarantees.

**Hint:** Keyset cursors only advance monotonically; they miss writes whose keys sort behind the cursor.

### Exercise 10: Mid-Way Dual-Write Failure

An app writes V1 successfully and then fails to write V2.

**Task:** Analyze what old/new readers observe and propose solutions when two stores do not share a transaction.

**Hint:** Outbox/CDC, idempotent writes, reconciliation; never promise atomicity from two sequential calls.

### Exercise 11: Per-ID Reconciliation

Three orders exist: A=100, B=200, C=300. Output records A=200, B=100, C=300.

**Task:** Why does a total of 600 fail to prove the migration correct? Design an appropriate key–value check.

**Hint:** The sum stays unchanged while identity mappings are scrambled.

### Exercise 12: Adding an Uninferable Historical Field

V3 requires `paymentMethod`, which V1 never stored.

**Task:** List valid schema/policy options and explain why the customer's current payment method must not be used as historical fact.

**Hint:** Unknown/nullable, historical lookup with provenance, or quarantine/manual review.

### Exercise 13: Event Log Upcasting

V1 events have `eventId` and `occurredAt`; V3 adds an optional field.

**Task:** Compare upcast-on-read with rewriting the log; state invariants for event identity, ordering, and replay side effects.

**Hint:** Never re-send emails/webhooks when replaying projections.

### Exercise 14: Rollback Strategy

A V3 writer created new records in USD, whereas V1 understands only VND.

**Task:** Is reverse V3→V1 total? Propose roll-forward or compatibility policies to prevent data loss.

**Hint:** V1 cannot express USD without changing its contract; restoring old backups loses new writes.

### Exercise 15: Choosing Worker Count

A 100-million-row backfill achieves 10,000 rows/s with 4 workers, yet adding more workers spikes DB CPU, replication lag, and p99 latency.

**Task:** Why stop adding workers? Propose metrics and batch/rate throttling strategies.

**Hint:** The bottleneck shifts to storage I/O, not transformation CPU.

### Exercise 16: Property-Based Test

**Task:** Generate 10,000 valid V1 records verifying V1→V2→V3 preserves ID, money, instant, and status mapping; add invalid-input cases.

**Hint:** Use a reproducible random seed and report minimal counterexamples on failure.

### Exercise 17: ECS Snapshot Migration

An ECS world has multiple chunks; entity IDs are stable, while dense rows shift during compaction.

**Task:** Propose how to migrate a component schema V1→V2 without mixing up `Position`/`Velocity` or serializing mid-compaction.

**Hint:** Maintain ID–chunk–row mappings, dedicated ownership, structural barriers, and column validation.

### Exercise 18: Setting Exit Criteria

A source set has 1 million rows; 999,999 become V3 and 1 is quarantined for an unclear amount. All totals match if the bad row is excluded.

**Task:** Can the migration be declared complete? Write exception criteria, resolution ownership, and cutover policy.

**Hint:** Only if the business owner approves the exception or the row is repaired per contract; totals matching after excluding rows do not prove completeness.

## 38. Key Takeaways

A **testable data migration** is a sequence of transformations with **versions, preconditions, invariants, postconditions, and verification evidence**. Its real value is not script brevity, but accurately answering: *which data converted, which did not, were meanings preserved, and how do we rerun or recover on failure?*

Core principles:

- **Separate versions:** define source/target schemas independently, validating each step `Vn→Vn+1`.
- **Preserve semantics:** identity, money, units, timestamps, states, and relationships require explicit assertions.
- **Never fabricate missing facts:** apply defaults only when proven by domain/historical contracts; otherwise quarantine or enrich with provenance.
- **Pure transforms are not enough:** retries, checkpoints, write conflicts, side effects, and transactions need dedicated protocols.
- **Phased rollout:** expand readers/storage, migrate/backfill/catch-up, verify/cutover, and only then contract legacy schemas.
- **Never overwrite newer data:** use source revisions, CAS, CDC, or proper synchronization to protect concurrent writes.
- **Independent verification:** output validation, per-ID checks, aggregations, business invariants, and production behavior all require checking.
- **Conditional rollback:** inversion is lossless only within supported domains; restoring backups must not silently discard post-cutover writes.
- **DOP provides clarity:** schema contracts are distinct from object layouts. You can use SoA, ECS chunks, batching, SIMD, and immutable snapshots in compute phases while still upholding exchanged/stored data contracts.

For **DATA_ORIENTED_PROGRAMMING**, this mindset extends "data as a contract" across **time and software versions**: every transformation is explicit, state ownership is clear, behavior is testable in code and operations, and new states are published only when they satisfy every invariant the system committed to preserve.
