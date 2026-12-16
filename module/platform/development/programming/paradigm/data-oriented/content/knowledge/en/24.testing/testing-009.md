# Testing Format Compatibility and Schema Migrations

## Purpose and Context

An application stores orders in JSON version 1 (v1). Years later, version 2 (v2) adds shipping fees, moves several fields into clearer structures, and changes how notes are represented. Updating a TypeScript `interface` and letting the parser accept extra fields **does not prove** the system still reads legacy data accurately. Conversely, a *migration* command succeeding on 10 sample records does not prove it is safe across millions of records when old clients are still sending data and workers may redeliver messages.

The topic **"Testing Format Compatibility and Schema Migrations"** belongs to the **Testing** chapter of **Data Oriented Programming (DOP)**. The target is not just "parses without throwing", but that **after reading and transforming, data preserves exact meaning, contracts, versions, ownership, and business invariants**.

We will use a running example: orders stored as JSON, potentially sent through a message broker, migrated to schema v2, and projected into columnar views for batch processing. Similar techniques apply when working with Protobuf, Avro, binary files, relational databases, SoA, ECS, and batch pipelines.

After this lesson, you can:

1. Distinguish **wire-format compatibility**, **schema compatibility**, **semantic compatibility**, and **migration correctness**.
2. Build a **reader/writer matrix** before releasing a new version, specifying backward and forward directions.
3. Design independent **golden fixtures** and **round-trip, differential, negative, property-based, and metamorphic** tests.
4. Preserve distinctions among **missing fields**, `null`, empty values, `false`, `0`, and defaults.
5. Write TypeScript parsers validating v1/v2, migrating to a unified domain model, and re-encoding in the new version.
6. Test defenses against **truncated bytes, oversized payloads, unknown enums, out-of-range integers, duplicate keys, and wrong-version messages**.
7. Build migration tests that are **repeatable, checkpointed, version-guarded, and crash-recoverable** without losing concurrent updates.
8. Reconcile **total-money, row-count, and ordering invariants** before and after conversion; explain limits of round-trip checks.
9. Plan a multi-version release workflow: expand readers → release writers → backfill → reconcile → contract.
10. Evaluate validation, decoding, migration, columnar conversion, GC, and locality costs without trading off accuracy.

> **Scope:** TypeScript examples operate on pure data logic with no framework dependencies. `bigint` is used for integer VND currency, then converted to **decimal integer strings** in JSON to prevent precision loss. SQL snippets illustrate transactions/CAS and must be adapted to your real DB and architecture. This lesson focuses on building a testing strategy; module-wide academic QA is a separate step.

## 1. A Schema Change Creates at Least Four Risk Categories

Suppose a legacy payload:

~~~json
{
  "schemaVersion": 1,
  "orderId": "O-101",
  "revision": 7,
  "confirmed": true,
  "items": [
    { "sku": "P-01", "quantity": 2, "unitPriceVnd": "120000" },
    { "sku": "P-02", "quantity": 1, "unitPriceVnd": "80000" }
  ]
}
~~~

The new version wants to represent:

~~~json
{
  "schemaVersion": 2,
  "id": "O-101",
  "revision": 7,
  "status": "confirmed",
  "currency": "VND",
  "shippingFeeVnd": "0",
  "note": { "kind": "unprovided" },
  "lines": [
    { "lineNo": 1, "sku": "P-01", "quantity": 2, "unitPriceVnd": "120000" },
    { "lineNo": 2, "sku": "P-02", "quantity": 1, "unitPriceVnd": "80000" }
  ]
}
~~~

Changes that must be tested:

| Layer | Question to Answer | Subtle Failure |
| --- | --- | --- |
| **Encoding / wire** | Do bytes decode as valid UTF-8, obey message boundaries, types, and limits? | Large money string converted to `number`, losing digits |
| **Schema** | Are field names, types, requiredness, enums, and versions handled? | Reader v1 does not recognize `lines` instead of `items` |
| **Semantics** | Do prices, units, statuses, and defaults keep the same meaning? | Missing shipping fee in v1 inferred as pending payment fee |
| **Migration / storage** | Does backfill skip records, overwrite new updates, duplicate, or lose data on retry? | Stale job writes back v1 and erases updated v2 data |

**"Deserialization succeeded" checks only a small part.** If a reader interprets 120,000 VND as 120,000 units of another currency, both parser and schema validator can still report zero errors.

### Where Should Test Oracles Live?

A *test oracle* is an independent criterion deciding right from wrong. For data conversions, combine multiple oracles:

- Domain fields and states must match approved expected outputs.
- **Invariants** (total amount, line counts, keys, historical prices, versions) must stay preserved or change per explicit rules.
- Unsupported payloads must be **explicitly rejected**, never silently auto-repaired.
- State after retries, restarts, and out-of-order delivery must **never double-write or regress to an older version**.
- Query results must match the consistency level declared by the API.

Never let a single migration function generate **both actual outputs and expected values** in a test; if the function is buggy, both sides can be identically wrong.

## 2. Defining Compatibility via a Reader × Writer Matrix

With two versions, consider these actors:

- `W1`: writer emitting v1 payloads.
- `W2`: writer emitting v2 payloads.
- `R1`: legacy reader understanding only v1.
- `R2`: new reader understanding both v1 and v2, normalizing to v2 domain types.

| Writer → Reader | R1: v1 only | R2: v1 and v2 |
| --- | --- | --- |
| **W1 sends v1** | **PASS** under old contract | **PASS** if v1→v2 migration is right |
| **W2 sends v2** | **FAIL** under current contract | **PASS** if v2 parser is right |

This shows that enabling `W2` while `R1` still exists is **unsafe**, unless a translation layer converts back to v1 and proves it drops no information old clients require.

Standard definitions:

- **Backward compatibility:** **newer** readers can read data produced by **older** writers.
- **Forward compatibility:** **older** readers can read data produced by **newer** writers.
- **Full compatibility:** both directions are supported under a published contract.

Compatibility labels are meaningful only within specific **versions, features, and policies**. A v1 parser ignoring unknown keys does not mean it understands v2 shipping fees. If it skips the fee and still reports a payment total, the result can be **syntactically valid yet business-wrong**.

### Can We "Downgrade" v2 to v1?

Only when v2 data falls within the **representable subset** of v1. For example, v1 lacks `cancelled` status, shipping fees, and arbitrary `lineNo`s. A v2 order with `shippingFeeVnd = 25000` **cannot** convert back to v1 while preserving total money if v1 has nowhere to hold fees.

Hence downgrade tests need both **accepted cases** and **semantic-loss rejection cases**, not merely checking field names.

## 3. Test Matrices Must Cover Less Obvious Changes Too

Schema evolution can add, drop, rename, retype, or alter field meanings.

| Change | Oracle to Verify |
| --- | --- |
| Add optional field | New reader handles v1 missing field per historical rule; old reader handles unknown field per policy |
| Add required field | Is historical data migrated or properly rejected? |
| Rename `orderId → id` | Are all records mapped without retaining conflicting duplicates? |
| `boolean confirmed → status enum` | Do `true/false` map right; can new statuses downgrade? |
| Replace `number` with decimal string | Are huge values past `MAX_SAFE_INTEGER` preserved intact? |
| Replace `null` with tagged union | Are **missing** and **cleared** distinguished after migration? |
| Change currency or temperature units | Explicit conversion and rounding rules, not just renaming |
| Reorder array elements | Does API require order; which row matches which ID? |
| Delete field | Do old readers still depend on it; must historical data stay archived? |
| Change binary enum/tag | Unknown tags, reserved tags, wire types, and default/presence |
| Change total formula | `calculationVersion` or explicit migration; never apply new formula to old snapshots arbitrarily |
| Change index or projection | Reconcile query outputs, not just SQL migration exit status |

**Academic rule:** type compatibility does not imply **semantic compatibility**. A `priceVnd` field changed in unit to "thousand VND" remains a valid decimal string while carrying a value off by 1,000x.

## 4. Designing the Sample Schema and Target Domain

We choose these illustrative rules:

**v1 data** contains `orderId`, `revision`, `confirmed`, `items`; `note` is optional. Omitting `note` means **unprovided**; `note: null` means **cleared**; a non-empty string means a text note. Under the v1 product contract, **shipping fees did not exist**, so v2 may set `shippingFeeVnd = 0` for v1; if historical truth differed, this migration **must not be used**.

**v2 data** has `id`, `revision`, `status` (`draft/confirmed/cancelled`), `currency = "VND"`, shipping fee, union `note`, and `lines` with explicit `lineNo`.

**Invariants for the lesson:**

- `id/sku` are non-empty strings; `revision/quantity/lineNo` are positive safe integers.
- `unitPriceVnd` and `shippingFeeVnd` on the wire are **non-negative decimal integer strings** of up to 18 digits; represented as `bigint` in the domain.
- An order has at most 10,000 lines; each `lineNo` appears at most once per order.
- Lines have deterministic ordering; migrating v1 to v2 sets `lineNo = index + 1`.
- `totalVnd = Σ(quantity × unitPriceVnd) + shippingFeeVnd`.
- `revision` tracks the **business** version of the order; storage-only migrations need separate storage version / CAS mechanisms if needed.

~~~ts
type OrderStatus = "draft" | "confirmed" | "cancelled";

type Note =
  | Readonly<{ kind: "unprovided" }>
  | Readonly<{ kind: "cleared" }>
  | Readonly<{ kind: "text"; value: string }>;

type LineV2 = Readonly<{
  lineNo: number;
  sku: string;
  quantity: number;
  unitPriceVnd: bigint;
}>;

type OrderV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  revision: number;
  status: OrderStatus;
  currency: "VND";
  shippingFeeVnd: bigint;
  note: Note;
  lines: readonly LineV2[];
}>;

const MAX_LINES = 10_000;
const MAX_MESSAGE_BYTES = 2 * 1024 * 1024;
const MAX_DECIMAL_DIGITS = 18;
~~~

TypeScript `Readonly` documents the contract yet **does not validate JSON** and does not freeze arbitrary mutable aliases. Parsers will **construct fresh objects** and return plain value data that can be tested independently.

## 5. Runtime Parsers: Never Use Type Casts Instead of Validation

At network or file boundaries, `JSON.parse(...) as OrderV2` is not validation. Accept `unknown` and validate every field.

~~~ts
function asRecord(value: unknown, name: string): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error(name + " must be an object");
  }
  return value as Record<string, unknown>;
}

function hasOwn(value: Record<string, unknown>, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

function requiredText(value: unknown, name: string): string {
  if (typeof value !== "string" ||
      value.length === 0 || value.trim().length === 0) {
    throw new Error(name + " must be a non-empty string");
  }
  return value;
}

function positiveInt(value: unknown, name: string): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value <= 0) {
    throw new Error(name + " must be a positive safe integer");
  }
  return value;
}

function moneyVnd(value: unknown, name: string): bigint {
  if (typeof value !== "string" ||
      value.length > MAX_DECIMAL_DIGITS ||
      !/^(0|[1-9][0-9]*)$/.test(value)) {
    throw new Error(name + " must be a non-negative decimal string");
  }
  return BigInt(value);
}

function noteV1(raw: Record<string, unknown>): Note {
  if (!hasOwn(raw, "note")) {
    return Object.freeze({ kind: "unprovided" });
  }
  if (raw.note === null) {
    return Object.freeze({ kind: "cleared" });
  }
  return Object.freeze({
    kind: "text",
    value: requiredText(raw.note, "note"),
  });
}

function noteV2(value: unknown): Note {
  const raw = asRecord(value, "note");

  if (raw.kind === "unprovided" || raw.kind === "cleared") {
    if (Object.keys(raw).length !== 1) {
      throw new Error("note has extra fields");
    }
    return raw.kind === "unprovided"
      ? Object.freeze({ kind: "unprovided" })
      : Object.freeze({ kind: "cleared" });
  }

  if (raw.kind === "text") {
    if (Object.keys(raw).length !== 2) {
      throw new Error("note text must have only kind and value");
    }
    return Object.freeze({
      kind: "text",
      value: requiredText(raw.value, "note.value"),
    });
  }

  throw new Error("Unsupported note.kind");
}
~~~

### Why Distinguish `null` from Absence?

~~~ts
const x: unknown = {};
const y: unknown = { note: null };
const z: unknown = { note: "" };

// noteV1(asRecord(x, "x")) -> { kind: "unprovided" }
// noteV1(asRecord(y, "y")) -> { kind: "cleared" }
// noteV1(asRecord(z, "z")) -> throws error
~~~

If you normalize with `raw.note ?? ""`, **both missing and `null`** collapse into an empty string; tests checking only "parse succeeded" miss the information loss. Moreover, `JSON.stringify` drops properties with value `undefined`, while `null` stays on the wire; encoding tests must account for this behavior.

## 6. One Parser per Version, One Unified Domain Type

First, transform line-item arrays into validated fresh objects:

~~~ts
function parseLines(
  input: unknown,
  version: 1 | 2
): readonly LineV2[] {
  if (!Array.isArray(input) || input.length > MAX_LINES) {
    throw new Error("Invalid line items list");
  }

  const lineNos = new Set<number>();
  const result: LineV2[] = [];

  for (let i = 0; i < input.length; i++) {
    const raw = asRecord(input[i], "line[" + i + "]");
    const lineNo = version === 1
      ? i + 1
      : positiveInt(raw.lineNo, "lineNo");

    if (lineNos.has(lineNo)) {
      throw new Error("Duplicate lineNo");
    }
    lineNos.add(lineNo);

    result.push(Object.freeze({
      lineNo,
      sku: requiredText(raw.sku, "sku"),
      quantity: positiveInt(raw.quantity, "quantity"),
      unitPriceVnd: moneyVnd(raw.unitPriceVnd, "unitPriceVnd"),
    }));
  }

  return Object.freeze(result);
}
~~~

**Migration v1 → v2 domain type:**

~~~ts
function migrateV1(rawInput: unknown): OrderV2 {
  const raw = asRecord(rawInput, "order v1");
  if (raw.schemaVersion !== 1) {
    throw new Error("Not a v1 order");
  }
  if (typeof raw.confirmed !== "boolean") {
    throw new Error("confirmed must be boolean");
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requiredText(raw.orderId, "orderId"),
    revision: positiveInt(raw.revision, "revision"),
    status: raw.confirmed ? "confirmed" : "draft",
    currency: "VND",
    // Valid only because historical v1 contract confirmed zero fee.
    shippingFeeVnd: 0n,
    note: noteV1(raw),
    lines: parseLines(raw.items, 1),
  });
}
~~~

**Parser for v2 written per schema:**

~~~ts
function parseV2(rawInput: unknown): OrderV2 {
  const raw = asRecord(rawInput, "order v2");
  if (raw.schemaVersion !== 2) {
    throw new Error("Not a v2 order");
  }
  if (raw.status !== "draft" &&
      raw.status !== "confirmed" &&
      raw.status !== "cancelled") {
    throw new Error("Invalid status");
  }
  if (raw.currency !== "VND") {
    throw new Error("Unsupported currency");
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requiredText(raw.id, "id"),
    revision: positiveInt(raw.revision, "revision"),
    status: raw.status,
    currency: "VND",
    shippingFeeVnd: moneyVnd(raw.shippingFeeVnd, "shippingFeeVnd"),
    note: noteV2(raw.note),
    lines: parseLines(raw.lines, 2),
  });
}

function parseStoredOrder(value: unknown): OrderV2 {
  const raw = asRecord(value, "order");
  if (raw.schemaVersion === 1) return migrateV1(raw);
  if (raw.schemaVersion === 2) return parseV2(raw);
  throw new Error("Unsupported schema version");
}
~~~

**Two key rules to test:**

1. Missing `shippingFeeVnd` in **v1** is expected and migrates to `0` based on v1 history. Missing that field in **v2** is a **schema error**—never auto-fill a default to hide writer bugs.
2. Reading v1 data always goes through `migrateV1`. Reading v2 data goes through `parseV2`. Never use a single "fill all missing fields" helper for both because per-version policies differ.

These parsers **ignore unrecognized fields** at the order/line level to illustrate keeping only known fields; they **never** let unknown fields influence domain objects. In privilege-sensitive APIs, use a whitelist/reject-unknown policy where needed. `noteV2` checks more strictly because union states disallow hidden fields.

## 7. Golden Fixtures: Freezing Historical Data as Evidence

A *golden fixture* is input data and expectations **independently reviewed**, kept constant across code changes. When codecs change, old fixtures expose compatibility regressions.

Example fixed v1 historical JSON string; never generate fixtures by running `migrateV1` during tests:

~~~ts
const goldenV1Json =
  '{"schemaVersion":1,"orderId":"O-101","revision":7,' +
  '"confirmed":true,"items":[' +
  '{"sku":"P-01","quantity":2,"unitPriceVnd":"120000"},' +
  '{"sku":"P-02","quantity":1,"unitPriceVnd":"80000"}]}';

const goldenV1WithNullJson =
  '{"schemaVersion":1,"orderId":"O-102","revision":3,' +
  '"confirmed":false,"note":null,"items":[]}';

const goldenV2Json =
  '{"schemaVersion":2,"id":"O-201","revision":9,' +
  '"status":"confirmed","currency":"VND",' +
  '"shippingFeeVnd":"10000","note":' +
  '{"kind":"text","value":"Morning delivery"},' +
  '"lines":[{"lineNo":1,"sku":"P-02","quantity":2,' +
  '"unitPriceVnd":"80000"}]}';
~~~

A complete golden suite typically keeps **raw original bytes** from production/environments (authorized and stripped of PII), matching schema/descriptor files, expected domain outputs, and business rationale. For binary protocols, fixtures must store fixed bytes, not pre-encoding objects.

**Never overwrite goldens just to make tests "green" after changing a codec.** When the contract genuinely changes, review diffs, add new fixtures, and keep old fixtures for still-supported readers.

### An Independent Oracle for the Example

~~~ts
function totalVnd(order: OrderV2): bigint {
  let sum = order.shippingFeeVnd;
  for (const line of order.lines) {
    sum += BigInt(line.quantity) * line.unitPriceVnd;
  }
  return sum;
}

function check(condition: boolean, message: string): void {
  if (!condition) throw new Error("TEST FAILED: " + message);
}

const historical = parseStoredOrder(JSON.parse(goldenV1Json));
check(historical.schemaVersion === 2, "migrate to v2 domain");
check(historical.id === "O-101", "preserve ID");
check(historical.status === "confirmed", "preserve confirmed");
check(historical.note.kind === "unprovided", "preserve absent note");
check(historical.shippingFeeVnd === 0n, "v1 fee equals 0");
check(historical.lines[0]?.lineNo === 1, "stable lineNo");
check(historical.lines[1]?.lineNo === 2, "stable line order");
check(totalVnd(historical) === 320_000n, "total 320000 VND");

const cleared = parseStoredOrder(JSON.parse(goldenV1WithNullJson));
check(cleared.note.kind === "cleared", "explicit null differs from absent");
check(totalVnd(cleared) === 0n, "empty order has total 0");

const v2 = parseStoredOrder(JSON.parse(goldenV2Json));
check(totalVnd(v2) === 170_000n, "2*80000+10000");
~~~

The totals are **hand-computable** oracles from the fixtures: v1 `2×120000 + 1×80000 = 320000`, v2 `2×80000 + 10000 = 170000`. This tests semantics independently of JSON key ordering.

## 8. Encoder v2: Testing Round-Trip from Wire to Domain and Back to Wire

At the JSON boundary, `bigint` must serialize as a **decimal string**. `JSON.stringify` does not encode `bigint` directly by default. We must also specify field names and union variants clearly.

~~~ts
function toWireV2(order: OrderV2): Record<string, unknown> {
  return {
    schemaVersion: 2,
    id: order.id,
    revision: order.revision,
    status: order.status,
    currency: order.currency,
    shippingFeeVnd: order.shippingFeeVnd.toString(),
    note: order.note.kind === "text"
      ? { kind: "text", value: order.note.value }
      : { kind: order.note.kind },
    lines: order.lines.map((line) => ({
      lineNo: line.lineNo,
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd.toString(),
    })),
  };
}

function encodeV2Json(order: OrderV2): Uint8Array {
  const wire = toWireV2(order);
  // Self-check generated wire structure at encode boundary.
  parseV2(wire);
  const bytes = new TextEncoder().encode(JSON.stringify(wire));
  if (bytes.byteLength > MAX_MESSAGE_BYTES) {
    throw new Error("Message exceeds byte limit");
  }
  return bytes;
}

function decodeOrderJson(bytes: Uint8Array): OrderV2 {
  if (bytes.byteLength === 0 ||
      bytes.byteLength > MAX_MESSAGE_BYTES) {
    throw new Error("Invalid payload size");
  }
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  const untrusted: unknown = JSON.parse(text);
  return parseStoredOrder(untrusted);
}
~~~

**Semantic round-trip:**

~~~ts
function normalizedFingerprint(order: OrderV2): string {
  // Used as test oracle, NOT a security hash.
  const w = toWireV2(order);
  return JSON.stringify(w);
}

const fromV1Bytes = decodeOrderJson(
  new TextEncoder().encode(goldenV1Json)
);

const roundTripped = decodeOrderJson(
  encodeV2Json(fromV1Bytes)
);

check(
  normalizedFingerprint(roundTripped) ===
  normalizedFingerprint(fromV1Bytes),
  "round-trip preserves domain contract"
);
check(roundTripped.note.kind === "unprovided", "preserve presence");
check(totalVnd(roundTripped) === 320_000n, "total unchanged");
~~~

**Never require v1 bytes to equal v2 bytes.** We **migrated** across two schemas with different field names; the goal is accurate domain values, not reproducing original bytes. If a system uses digital signatures, canonicalization, or byte-for-byte snapshots, that is a separate contract requiring dedicated tests.

**Limitation of round-trips:** if encoder and decoder share a bug (e.g., both silently multiply every price by 100), encode→decode can still PASS. Therefore **combine golden fixtures, hand-computed oracles, and cross-checks between independent implementations**.

### Never Call `JSON.stringify(order)` Directly

`OrderV2` contains `bigint`, so direct serialization throws. Furthermore, if domain objects contain `undefined` or mutable aliases, JSON can drop fields or alter meaning. **Wire DTOs must be separated from in-RAM domain models** with explicit conversion functions.

## 9. Conditional Downgrade: Rejecting Semantic Loss

A v1 reader understands only `confirmed: boolean`, knowing nothing of `cancelled` status, shipping fees, or arbitrary `lineNo`s. If legacy clients must still be supported, reverse conversion can be **restricted**.

~~~ts
function encodeV1WhenRepresentable(order: OrderV2): Uint8Array {
  if (order.status === "cancelled") {
    throw new Error("V1 cannot represent cancelled");
  }
  if (order.currency !== "VND" || order.shippingFeeVnd !== 0n) {
    throw new Error("V1 cannot represent this fee/currency");
  }
  if (order.lines.some((line, i) => line.lineNo !== i + 1)) {
    throw new Error("V1 cannot preserve arbitrary lineNo");
  }

  const wire: Record<string, unknown> = {
    schemaVersion: 1,
    orderId: order.id,
    revision: order.revision,
    confirmed: order.status === "confirmed",
    items: order.lines.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd.toString(),
    })),
  };

  // Omit note key if historically unprovided.
  if (order.note.kind === "cleared") wire.note = null;
  if (order.note.kind === "text") wire.note = order.note.value;

  const bytes = new TextEncoder().encode(JSON.stringify(wire));
  if (bytes.byteLength > MAX_MESSAGE_BYTES) {
    throw new Error("v1 payload too large");
  }
  return bytes;
}
~~~

Test cases:

~~~ts
const legacyBytes = encodeV1WhenRepresentable(historical);
const restoredLegacy = decodeOrderJson(legacyBytes);

check(
  normalizedFingerprint(restoredLegacy) ===
  normalizedFingerprint(historical),
  "downgrade within supported subset"
);

function mustReject(action: () => unknown): void {
  let rejected = false;
  try { action(); } catch { rejected = true; }
  if (!rejected) throw new Error("Data should have been rejected");
}

mustReject(() => encodeV1WhenRepresentable(v2));
// v2 has shippingFeeVnd = 10000, cannot backport without losing meaning.

const cancelled = parseV2({
  ...toWireV2(historical),
  status: "cancelled",
});
mustReject(() => encodeV1WhenRepresentable(cancelled));
~~~

**Do not "make it pass" by dropping `shippingFeeVnd` while still calling the function a downgrade.** That is a lossy transformation; if a legacy report needs payment totals, it will undercount. If a partial-information compatibility API is required, name and contract it explicitly as **unable** to substitute for a full v2 order.

## 10. Negative Tests: Bad Data Must Be Blocked at the Right Boundary

A test suite with only valid data misses most production failures. Cover at least these categories:

| Category | Concrete Test | Expectation |
| --- | --- | --- |
| **Version** | Missing version, number 3, or string `"2"` | Reject or route to supported decoder |
| **Encoding** | Invalid UTF-8, truncated JSON, concatenated objects with bad framing | Reject, create no domain object |
| **Byte limits** | Empty bytes, payload over 2 MiB | Reject before parsing |
| **Data types** | `quantity = "2"`, `confirmed = 1` | No implicit coercion |
| **Money** | `"12.5"`, `"-1"`, `"01"`, overly long string, JSON number instead of string | Reject to prevent precision loss |
| **IDs and lines** | Empty SKU, duplicate `lineNo`, over 10,000 lines | Reject |
| **Presence** | v1 note missing, null, string; v2 note wrong tag | Preserve meaning or reject |
| **Status** | New status unrecognized by reader | Never default to `draft` |
| **Currency** | `currency = "USD"` | Reject under current v2 contract |
| **Data corruption** | v2 missing `shippingFee` | Reject, never use v1 default |
| **Concurrency** | Two updates on the same row version | At most one valid commit |
| **Security** | Deeply nested payloads, huge sizes, malicious unknown fields | Bound resources, never merge into privileged objects |

Example negative tests:

~~~ts
mustReject(() => decodeOrderJson(new Uint8Array(0)));

mustReject(() => decodeOrderJson(
  new Uint8Array([0xff, 0xfe]) // Not valid UTF-8.
));

mustReject(() => parseStoredOrder({
  schemaVersion: 1,
  orderId: "O-101",
  revision: 7,
  confirmed: "true",
  items: [],
}));

mustReject(() => parseV2({
  ...toWireV2(historical),
  shippingFeeVnd: undefined,
}));

mustReject(() => parseV2({
  ...toWireV2(historical),
  lines: [
    { lineNo: 1, sku: "P-01", quantity: 1, unitPriceVnd: "5" },
    { lineNo: 1, sku: "P-02", quantity: 1, unitPriceVnd: "6" },
  ],
}));

mustReject(() => parseV2({
  ...toWireV2(historical),
  lines: [{ lineNo: 1, sku: "P-01",
    quantity: 1, unitPriceVnd: "9007199254740993.0" }],
}));

mustReject(() => parseStoredOrder({
  ...JSON.parse(goldenV2Json),
  schemaVersion: 3,
}));
~~~

**For JSON with duplicate keys**, standard `JSON.parse` accepts the syntax and keeps the last value for repeated keys, so downstream object parsers **cannot tell** the original text contained two `shippingFeeVnd` keys. If security contracts require rejecting duplicate keys, use a **parser/tokenizer checking during text parsing** or a canonical codec, rather than inspecting `Object.keys` after parsing.

The 2 MiB limit in this example also **does not automatically defend** against all denial-of-service vectors: bound nesting depth, in-flight message counts, CPU, timeouts, element counts, and transformation costs.

## 11. Property-Based and Metamorphic Testing for Migrations

A fixed set of fixtures struggles to cover every combination. *Property-based testing* generates many valid inputs and checks **laws that must always hold**. *Metamorphic testing* creates transformations with known output relationships without hand-computing every output.

### A Seeded Data Generator for Reproducible Tests

Library-free example, intentionally compact for readability:

~~~ts
function pseudoRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state;
  };
}

const random = pseudoRandom(20261213);

function generatedOrder(index: number): OrderV2 {
  const lineCount = random() % 8;
  const lines = Array.from({ length: lineCount }, (_, i) => ({
    lineNo: i + 1,
    sku: "SKU-" + String(random() % 500),
    quantity: 1 + (random() % 100),
    unitPriceVnd: String(random() % 1_000_000),
  }));

  return parseV2({
    schemaVersion: 2,
    id: "TEST-" + index,
    revision: 1,
    status: random() % 2 === 0 ? "draft" : "confirmed",
    currency: "VND",
    shippingFeeVnd: String(random() % 50_000),
    note: { kind: "unprovided" },
    lines,
  });
}
~~~

Properties:

~~~ts
for (let i = 0; i < 200; i++) {
  const order = generatedOrder(i);
  const again = decodeOrderJson(encodeV2Json(order));

  check(
    normalizedFingerprint(order) === normalizedFingerprint(again),
    "v2 round-trip iteration " + i
  );
  check(totalVnd(order) === totalVnd(again),
    "total preserved iteration " + i);

  // Metamorphic: reversing line order leaves total unchanged,
  // yet changing order alters API semantics so check total only.
  const wire = toWireV2(order);
  if (!Array.isArray(wire.lines)) {
    throw new Error("Wire lines is not an array");
  }
  const reordered = parseV2({
    ...wire,
    lines: [...wire.lines].reverse(),
  });
  check(totalVnd(reordered) === totalVnd(order),
    "total independent of line order");
}
~~~

**One transformation preserves only certain properties.** Reversing lines preserves totals, yet **does not preserve order** if the API promises ordering by `lineNo` or position; do not treat the two orders as wholly equal. Tests must separate *invariants* that hold from fields allowed to vary under the transformation.

Other useful properties:

- For any valid v1 order, `migrateV1` yields v2 with `shippingFeeVnd = 0n` and unchanged line sum.
- For any downgrade-eligible v2 order, `decode(encodeV1WhenRepresentable(v2))` preserves representable fields' meanings.
- For orders with non-zero shipping fees or `cancelled` status, downgrade must reject.
- Totals are non-negative when inputs are non-negative; line count matches array length.
- Two lines sharing `lineNo` are rejected even when prices are valid.
- Parsers never mutate input data; parsing the same input repeatedly yields identical semantics.

In real projects, use a property-based library with **shrinking** to find the smallest failing input and store seeds/reproducers. A custom generator does not prove every payload class is covered; it supplements, rather than replaces, independent fixtures and integration tests.

## 12. Differential Tests: Comparing Two Independent Processing Paths

During migration, a valuable bug-hunting technique is running **two independent calculation paths** on the same source data and comparing.

~~~mermaid
flowchart LR
    A["v1 source / golden bytes"] --> B["v1 reader + historical math"]
    A --> C["v1→v2 migration + new reader"]
    B --> D["Oracle and reconciliation"]
    C --> D
    D --> E["Pass / diff with explanation"]
~~~

Example writing a v1 calculation **independent of `migrateV1`**:

~~~ts
function legacyTotalFromV1(input: unknown): bigint {
  const raw = asRecord(input, "v1");
  if (raw.schemaVersion !== 1 || !Array.isArray(raw.items) ||
      raw.items.length > MAX_LINES) {
    throw new Error("Invalid v1 data");
  }

  let sum = 0n;
  for (const item of raw.items) {
    const line = asRecord(item, "v1 item");
    const quantity = positiveInt(line.quantity, "quantity");
    const unit = moneyVnd(line.unitPriceVnd, "unitPriceVnd");
    sum += BigInt(quantity) * unit;
  }
  return sum;
}

const oldData: unknown = JSON.parse(goldenV1Json);
const originalTotal = legacyTotalFromV1(oldData);
const migratedTotal = totalVnd(migrateV1(oldData));

check(originalTotal === 320_000n, "hand-checked v1 oracle");
check(migratedTotal === originalTotal, "migration preserves total");
~~~

In production, the legacy oracle path should come from a known-good verified implementation or an independent business formula. In this snippet, both still share `moneyVnd` for parsing and thus **could share a bug in that helper**; hand-checked golden totals and money-domain tests provide an added layer of defense.

**Do not compare every field byte-for-byte** when migration intentionally changes representations. Proper reconciliation can check:

| Data | Expectation |
| --- | --- |
| Order ID, revision | Unchanged |
| v1 `confirmed` | Mapped to v2 `status` |
| Line count and SKU/quantity/price | Preserved in order |
| v1 `note` absent/null/text | Three distinct states preserved |
| v1 shipping fee | Equals 0 per confirmed historical contract |
| Total VND | Equals pre-migration total |
| JSON bytes and key names | **Permitted to differ** |
| Object identity / RAM addresses | **Not** part of the contract |

## 13. Testing Idempotency and Versioning in Storage

A function reading v1 into domain v2 can be pure; however, a **database backfill** has side effects. If the process crashes mid-run, the job must resume safely without losing newer updates.

Distinguish:

- `schemaVersion`: data shape version on storage/wire.
- Order `revision`: **business** version of the aggregate.
- Storage `rowVersion`: compare-and-swap (*CAS*) counter if storage edits need separate concurrency control.
- `migrationJobId`/checkpoint: identifies the backfill run and processed position.
- `eventId`: delivery identifier; distinct from revision.

### Safe Change Pattern

~~~text
1. Read (id, schemaVersion=1, rowVersion=v, payload).
2. Validate payload; migrate v1→v2 in memory.
3. Compare against fixtures/oracle or verify invariants.
4. Conditional UPDATE:
   WHERE id = id AND schema_version = 1 AND row_version = v
5. If 1 row updated: success, row_version increments.
6. If 0 rows updated: record changed concurrently; re-read/skip/retry
   per policy, never blindly overwrite.
7. Write checkpoint after effects are durable or within an appropriate
   transaction so progress is never marked complete too early.
~~~

Illustrative SQL (in a DB supporting transactions per design):

~~~sql
UPDATE order_documents
SET
    schema_version = 2,
    payload_json = :validated_v2_json,
    row_version = row_version + 1
WHERE id = :order_id
  AND schema_version = 1
  AND row_version = :observed_row_version;
-- Verify affected rows = 1.
-- If = 0, DO NOT overwrite new data with stale version.
~~~

On a second run, the record already has `schema_version = 2` so the update matches nothing. This is part of an **idempotent backfill**. If v2 data was written wrongly or partially outside a transaction earlier, merely "seeing version 2 and skipping" is insufficient; validate and checksum/track progress per contract.

If the domain updates concurrently during backfill, `rowVersion` ensures a migration worker reading stale data never overwrites a fresh snapshot. Transactions/DB constraints must enforce `UPDATE` atomicity; checking `rowVersion` in application code without a conditional `UPDATE` **does not prevent races**.

### Fault Injection Tests

| Injected Fault | Expectation |
| --- | --- |
| Crash before UPDATE | No partial v2 record; rerun succeeds cleanly |
| Crash after UPDATE, before checkpoint | Rerun does not overwrite; recognizes v2 already written |
| Two workers migrate same order | At most one CAS succeeds at old `rowVersion` |
| Client updates order while job computes | Stale CAS fails; client write is never lost |
| Retry of published event | Consumer deduplicates or UPSERTs by version |
| Unparseable v1 data | Quarantine with reason; never arbitrarily "fill defaults" |
| Rollback to old writer | Never overwrite v2 data without valid conversion to v1 |
| Timeout | Pending work retries in bounded fashion without unbounded in-flight growth |

**Checkpoint caveat:** if checkpoints and UPDATEs live in two separate systems, there is no automatic single transaction across both. Design idempotent backfills with CAS, conservative checkpoints, and replayable jobs. Never promise "exactly once" based only on an in-RAM processed flag.

## 14. Asynchronous Data and Compatibility Tests for Late Events

To evolve schemas on event streams, tests must account for **events arriving out of deployment order**:

~~~mermaid
sequenceDiagram
    participant W1 as Writer v1
    participant W2 as Writer v2
    participant Q as Queue
    participant R2 as Reader v2
    W1->>Q: v1 event before upgrade
    W2->>Q: v2 event after upgrade
    Q-->>R2: v2 event
    Q-->>R2: Late-arriving v1 event
    Note over R2: Decode per message schema and check aggregate revision
~~~

A new reader must **read both v1 and v2 wire formats** during transition. With a **transactional outbox**, writers commit state changes and outbox rows in one transaction, yet publishers can redeliver events; consumers still need idempotency and version guards. Being **able to decode** does not mean being allowed to **apply** both events to projections in arrival order:

- If a v1 event carries order revision 8 while a v2 event already applied revision 9, the consumer must not let v1 regress state to revision 8.
- If v1 and v2 events share a revision yet differ in summary, that is a conflict requiring handling.
- If events are deltas rather than full snapshots, enforce log offsets, version-gap handling, and replay rules.
- If a v2 payload holds a status v1 cannot understand, never route it to a v1 reader hoping it "ignores unknown fields".

### Pipeline Version Matrix Tests

Simulate at least:

1. R1 receives v1 (succeeds).
2. R2 receives v1 (migrates accurately).
3. R2 receives v2 (succeeds).
4. R1 receives v2 (explicitly rejects or routes through conditional downgrade).
5. R2 receives v2 then stale v1 (revision never regresses).
6. R2 receives duplicate message with same `eventId` (never double-applies).
7. R2 receives two messages with same version and differing payloads (reports conflict).
8. R2 restarts and replays queue (restores checkpoint / processed markers).
9. Event uses a schema ID absent from registry (quarantine/fetch/retry per policy).
10. Oversized, truncated, or malformed-encoding event (never crashes whole consumer).

**Remember:** there is no universal rule to "ignore all bad events". For critical data, record error traces, distinguish retryable from permanent errors, prevent infinite retries, and manage dead-letter queues responsibly.

## 15. Testing Binary Formats and Schema Registries

JSON carries field names inside payloads; binary protocols typically rely on schemas, tags, or descriptors distributed separately or embedded in containers. Compatibility suites must add format-specific checks.

### Protocol Buffers

Key test cases:

- Old reader meets new field number: does unknown-field handling follow runtime rules?
- **Never reuse field numbers** for incompatible semantics.
- Changing field/wire types: does an old reader misinterpret or lose data?
- Do `optional`, `oneof`, and implicit-presence scalars preserve **unset** vs. **explicit default** as intended?
- New enum values: how do old readers behave—do they accidentally map to another safe-looking state?
- Data encoded/decoded across languages and runtime versions preserves all fields?

For example, `quantity = 0` can differ from an omitted field. With proto3 implicit-presence scalars, reading `0` cannot distinguish whether the writer sent the field. When contracts need presence, use explicit presence (`optional`/wrappers) and write golden tests for both cases.

### Avro

Specifically test combinations:

- Writer schema v1 + reader schema v1.
- Writer schema v1 + reader schema v2 with valid defaults.
- Writer schema v2 + reader schema v1 under resolution rules.
- Unions with `null` and missing fields; are reader defaults applied **at the right time**?
- Renamed/retyped fields; are aliases or resolution rules valid?

**Never treat a reader default as "the writer stored that default".** It is a read-time rule when the writer schema omitted the field; test whether re-encoding/backfilling preserves intended semantics.

### Fixed Binary Layouts, Arrow/Parquet

For custom byte layouts, test **magic numbers, versions, byte order, offsets, length prefixes, record counts, alignment**, and error handling on short reads/trailing bytes. When reading a `Uint8Array.subarray` via `DataView`, always use the view's `byteOffset`/`byteLength` instead of assuming buffers start at byte 0.

For Arrow IPC/Parquet or columnar files with schema metadata, test **missing columns, nullable bitmaps, vector lengths, numeric types, compression, schema evolution, and row-group/batch boundaries**. A file can decompress cleanly yet misalign `quantity[i]` and `unitPrice[i]`; domain tests must catch this.

### Schema Registries and Checksums

If messages carry `schemaId`, test uncached IDs, transient registry outages, unknown schema IDs, and rollbacks. `schemaId`/checksums **are not authentication signatures**; for untrusted sources, enforce authentication/authorization and integrity checks. Never fetch arbitrary schemas from URLs embedded in payloads without a trust mechanism.

## 16. Migrations to SoA, Batches, and SIMD Must Preserve Invariants

A pipeline may decode `OrderV2[]` and build numeric columns for summing. Bugs often arise not in the JSON parser, but in **layout conversion**: sorting one column while forgetting another, mixing versions, or substituting `0` for missing values.

Example using validated lines with **non-negative prices** and safe `quantity`. To preserve exact large money, `bigint[]` is used rather than narrowing to `Float64Array`:

~~~ts
type LineColumns = Readonly<{
  quantities: Int32Array;
  pricesVnd: readonly bigint[];
}>;

function toLineColumns(order: OrderV2): LineColumns {
  const quantities = new Int32Array(order.lines.length);
  const pricesVnd: bigint[] = new Array(order.lines.length);

  for (let i = 0; i < order.lines.length; i++) {
    const line = order.lines[i]!;
    // Int32Array holds quantities only within signed 32-bit range.
    if (line.quantity > 0x7fff_ffff) {
      throw new Error("quantity cannot fit in Int32");
    }
    quantities[i] = line.quantity;
    pricesVnd[i] = line.unitPriceVnd;
  }

  return {
    quantities,
    pricesVnd: Object.freeze(pricesVnd),
  };
}

function lineTotalFromColumns(columns: LineColumns): bigint {
  if (columns.quantities.length !== columns.pricesVnd.length) {
    throw new Error("Column row counts mismatch");
  }
  let sum = 0n;
  for (let i = 0; i < columns.quantities.length; i++) {
    const qty = columns.quantities[i]!;
    if (qty <= 0) throw new Error("Invalid quantity");
    sum += BigInt(qty) * columns.pricesVnd[i]!;
  }
  return sum;
}

const cols = toLineColumns(historical);
check(
  lineTotalFromColumns(cols) + historical.shippingFeeVnd
    === totalVnd(historical),
  "SoA does not alter total money"
);
~~~

**Caveat:** `Readonly<LineColumns>` does not freeze elements of `Int32Array`. If another worker mutates `quantities` during calculation, results can change. Full correctness tests must verify **buffer ownership, snapshots, and publication boundaries** when concurrency or buffer pooling is involved.

### DOP-Aligned Checks

- **AoS ↔ SoA differential:** the same source snapshot must produce identical results after columnar projection.
- **Partition/batch invariance:** different batch splits must keep the same total under the arithmetic contract (overflow-free `bigint` in our domain).
- **Cross-chunk identity:** never drop or double-count `orderId` or `lineNo` when merging.
- **Field presence:** if a field can be missing, columnar storage needs a validity bitmap/state; `0` must not silently mean "absent".
- **ECS:** component versions and slot/ID alignment stay intact after migration and compaction.
- **SIMD:** vector math must match the reference implementation, including partial vector tails, negatives, overflows, and invalid inputs per contract.

Keep goals distinct: semantic migration correctness, layout data alignment, and performance optimization are **three separate checks**.

## 17. System Testing During Multi-Version Deployments

A common rollout path:

~~~mermaid
flowchart LR
    A["1. Lock schema and oracle"] --> B["2. R2 reads v1/v2"]
    B --> C["3. Conditional W2 rollout"]
    C --> D["4. Backfill + dual-read/replay"]
    D --> E["5. Reconcile and monitor"]
    E --> F["6. Retire v1 when safe"]
~~~

Before each step, enforce **promotion gates**:

| Stage | Passing Gate Before Proceeding |
| --- | --- |
| Lock contract | Reader/writer matrix, migration policy, and error fixtures reviewed |
| Deploy new reader | v1/v2 goldens, negative tests, and parser error dashboards PASS |
| Enable v2 writer | No mandatory v1-only readers remain, or lossless downgrade gateway active |
| Run backfill | CAS/idempotency/fault-injection PASS, backups/rollbacks ready |
| Reconcile | Counts, IDs, totals, versions, error/quarantine rates meet thresholds |
| Retire v1 support | No historical data, retries, queues, or clients require v1 within retention |

A **code rollback** does not automatically roll back schemas or delete already-written v2 records. Reverting to v1 writers/readers while storage already holds v2 can lose data or fail reads. Rollback plans must separate **halting new emission**, **keeping dual-version readers**, and **data recovery**.

### Canary, Shadow, and Dual-Write

- **Canary:** enable v2 writer for a small authorized subset of producers/tenants, monitoring outputs and errors.
- **Shadow read:** new reader processes copied traffic and compares against the old path, **emitting zero shadow side effects** to production.
- **Dual-write:** write both v1 and v2 under a controlled protocol; prone to divergence if one write succeeds and the other fails.
- **Replay:** replay historical messages into an isolated test environment to verify new parsers/consumers.

Shadowing and replay must **anonymize sensitive data**, isolate payments/emails/notifications, bound load, and retain traces for reconciliation.

## 18. Measuring Performance Without Compromising Correctness

Format and schema changes alter data paths:

\[
T_{\text{pipeline}} \approx
T_{\text{decode}}+
T_{\text{validate}}+
T_{\text{migrate}}+
T_{\text{project}}+
T_{\text{query}}+
T_{\text{encode}}.
\]

This is a per-stage cost model, **not an exact wall-clock formula** when stages overlap across workers or async I/O.

Metrics to measure:

| Metric | Purpose |
| --- | --- |
| Parse time v1/v2, p50/p95/p99 | Spot versions consuming excessive CPU or tail latency |
| Validation and migration time | Measure overhead beyond raw decoding |
| Wire bytes, compressed and uncompressed | Network/storage cost |
| Allocations, live heap/RSS, GC | Impact of intermediate objects/arrays |
| Backfill rate (records/s) | Operational job duration |
| CAS conflict/retry rate | Contention against real write workloads |
| Projection/consumer lag | Whether read models keep pace with source |
| Invalid payloads by reason | Detect broken writers or attacks |
| Count/total/version diffs | Monitor data correctness |
| Rollback/rebuild time and cost | Recovery readiness if migration fails |

### Fair Benchmarking

1. Compare **identical data snapshots and identical domain outputs**.
2. Test batches of 1, 100, 10,000, and near limits; include empty, null, multi-line, and huge-money cases.
3. Measure codecs alone and **end-to-end decode→validate→migrate→query→encode**.
4. Warm up runtimes, run multiple iterations, verify outputs after every pass, and log machine/runtime specs.
5. Measure with old clients, backfill jobs, and consumers running concurrently.
6. Record CPU, allocations, GC, memory, throughput, p95/p99, and error rates.
7. Include costs of updating projections, checkpoints, version checks, AoS/SoA conversions, and retries.
8. When optimizing with batches/SIMD, always compare against an independent reference implementation.

**Never compare JSON decoding into objects against binary decoding that extracts one number and declare the second format universally faster.** The two sides did **different amounts of work**. Present separate benchmarks for **identical DTO outputs** versus **direct aggregation** if product requirements call for both.

## 19. QA Checklist Before Marking a Migration Successful

A concise checklist for test plans:

| Question | Required Evidence |
| --- | --- |
| Is there a reader/writer matrix? | PASS/FAIL across every supported combination |
| Are there golden bytes from old data? | Independent fixtures, schema versions, domain expectations |
| Are absent/null/0/false/empty tested? | Clear outcomes and policies per version |
| Are there round-trip and independent tests? | Domain equality + hand-computed/differential oracles |
| Are malformed inputs rejected? | Version, length, UTF-8, money, enums, duplicate IDs |
| Is binary compatibility verified? | Field tags/unknown/presence/`schemaId`/endianness where applicable |
| Are retries/crashes/concurrent updates tested? | Fault injection, CAS, checkpoints, replay |
| Is there a rebuild/rollback plan? | Runbook and recovery test on sample data |
| Is there versioned reconciliation? | Counts, totals, IDs, snapshots, lag |
| Is projected output verified? | AoS/SoA, equal column lengths, ownership, ID/slot |
| Are full-pipeline costs measured? | CPU, memory, latency, throughput, backfill rate |
| Has an owner signed off? | Documented invariants and acceptance thresholds |

### Common Mistakes

- Only checking `JSON.parse` does not throw, skipping validation.
- Generating expected fixtures from the encoder under test.
- Over-trusting round-trips when encoder and decoder share a bug.
- Applying v1 defaults to corrupted v2 records.
- Erasing presence signals by merging `null` and missing fields.
- Coercing large money strings into `number`, losing precision.
- Rolling out new writers before all required readers support them.
- Using message versions instead of aggregate revisions.
- Backfilling with unguarded `UPDATE`s, losing concurrent updates.
- Assuming brokers deliver exactly once so consumers skip idempotency.
- Comparing outputs byte-for-byte across intentional schema changes, or comparing only totals while missing IDs/states/order.
- Treating schema registries/checksums as authentication and authorization.
- Concluding speed from microbenchmarks that exclude migration/validation costs.
- Optimizing layout to SoA and letting columns misalign or mutate via aliases.
- Deleting v1 parsers while historical events/files or legacy clients still require replay.

## 20. Practice Exercises

**Ex 1 — Version Matrix.** Draw the W1/W2 and R1/R2 matrix from the lesson, then add R3 reading only v3. When would releasing W2 break an R1 client? Propose a safe deployment sequence.

**Ex 2 — Goldens and Independent Oracles.** For order O-101, compute `2×120000+1×80000=320000` by hand. Write the v1 fixture and v2 domain expectations; explain why `encodeV2Json(migrateV1(...))` must not serve as an independent input "golden".

**Ex 3 — Absent, Null, Empty.** Create three v1 payloads: missing `note`, `note:null`, and `note:""`. Explain parser outputs. Why does collapsing all three to `null` during migration lose information?

**Ex 4 — Exact Money Validation.** Test `unitPriceVnd` with `"0"`, `"01"`, `"-10"`, `"12.5"`, `"9007199254740993"`, and a JSON number. Which pass `moneyVnd`? Why must large money strings not go through `Number`?

**Ex 5 — Round-Trip.** Build a v2 order with three lines, `shippingFeeVnd="25000"`, and `note.kind="text"`. Verify `parseV2 → encodeV2Json → decodeOrderJson` preserves all fields' meanings, not just the total.

**Ex 6 — Downgrade.** Test `encodeV1WhenRepresentable` on draft/confirmed orders with 0 shipping and `lineNo` 1,2; then on `cancelled`, non-zero fee, and `lineNo` 10,20. Why is "just dropping new fields" not a compatible downgrade?

**Ex 7 — Wire Error Tests.** Test bad UTF-8 bytes, JSON cut mid-string, 2 MiB+1 byte, unknown version, and malformed lists. Which layer should reject earliest to save CPU/RAM? Why can't post-parse object inspection detect duplicate JSON text keys?

**Ex 8 — Property-Based.** Use `pseudoRandom` to generate 1,000 valid orders with a fixed seed. Write three properties: round-trip, post-decode total, and total invariance under line permutation. Then inject a failure and describe how to save the seed/shrunk fixture.

**Ex 9 — Differential.** Write a function summing directly from v1 independently of `migrateV1`, and compare against `totalVnd(migrateV1(v1))`. Explain why two functions sharing a helper can still share a bug and require hand-computed goldens.

**Ex 10 — CAS During Backfill.** Two workers both read `rowVersion=5`. Worker A updates to v2 successfully; worker B runs next. What must B do? If the application updates the order to `rowVersion=6` while migration is computing, why does an unconditional `UPDATE` lose data?

**Ex 11 — Restart and Retry.** A job migrated 90,000/100,000 records then crashed before saving its new checkpoint. Design safe rerun with `schemaVersion`, `rowVersion`, and idempotent updates. If one record fails to parse, describe quarantine and continuing without falsely marking the whole job complete.

**Ex 12 — Late Events.** A consumer receives order revision 9 before revision 8, then receives a duplicate revision 9. Propose application rules when events are full snapshots, then explain why the same rules cannot apply blindly when events are deltas.

**Ex 13 — Protobuf/Avro Presence.** For integer `retryLimit=0`, distinguish omitted vs. explicit `0` under proto3 implicit presence; propose explicit presence mechanisms. For Avro, explain when reader defaults apply and why they do not fabricate historical events.

**Ex 14 — SoA and Correctness.** After migration, build `Int32Array quantities` and `bigint[] pricesVnd`. Compare total against an AoS reference, permute one column alone, and check whether tests catch it. Why doesn't `Readonly<LineColumns>` protect buffers from aliases?

**Ex 15 — Release Plan.** Write a checklist covering canary/shadow, checkpointed migration, diff measurement, rollback, and criteria to retire v1 readers. Name at least five required metrics before making v2 writers the default.

## Summary

**Compatibility testing does not stop at a decoder reading bytes.** Verify **schemas, semantics, calculations, versions, field presence, recoverability, and multi-version coexistence**. Combine **independent golden fixtures**, **reader/writer matrices**, **negative tests**, **round-trips**, **property/metamorphic tests**, **business oracles**, and **fault injection** so you never rely on a single kind of proof.

In Data Oriented Programming, migrations should be **explicitly contracted data transformations**, separated from write commands and storage engines; side-effecting backfills need **CAS/idempotency/checkpoints**. When moving to SoA, ECS, batching, or SIMD, keep comparing against reference representations and guard memory ownership. **A new schema is truly compatible only when legacy data is understood accurately and new data never breaks still-supported readers.**
