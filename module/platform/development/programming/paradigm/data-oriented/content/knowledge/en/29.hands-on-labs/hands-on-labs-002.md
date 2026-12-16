# Building a Normalization, Validation, and Aggregation Pipeline for Input Data

You receive a file of transaction event data from a partner. Customer names have extra whitespace, status codes have mixed casing, monetary amounts are formatted as strings, some lines are duplicated due to sender retries, some dates do not exist, and different records declare the same event ID. If you immediately call `reduce` to sum amounts, you may produce a report that **double-counts, assigns wrong dates, mixes tenants, or loses arithmetic precision**.

This lab asks you to build **a data pipeline with an explicit contract**:

~~~text
Input NDJSON
    │
    ▼
Resource limits + parse
    │
    ▼
Base type checks + normalize
    │
    ▼
Business contract validation
    │
    ▼
Duplicate and key-conflict detection
    │
    ▼
Aggregate by tenant / customer / UTC day
    │
    ▼
Deterministically ordered report + error metrics
~~~

This lesson belongs to the **Hands-on Labs** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The goal is not merely writing a file reader. You will apply the mindset of **data contracts first, pure stage-by-stage processing, limiting mutation, and separating processing from representation**. Only after the pipeline is correct do we consider batching, columnar storage, locality, ECS, and SIMD; **never sacrifice validation or alter result semantics for performance**.

## 1. Deliverables and Completion Criteria

By the end of the lab, you should have:

1. A Node.js program **with zero external dependencies** that reads an NDJSON string and produces a grouped report.
2. Input and output contracts explicitly specifying **types, domains, normalization rules, ID uniqueness scopes, and UTC timestamps**.
3. A cleanly separated pipeline across **parse → normalize → validate → deduplicate → aggregate → serialize**.
4. A policy that **skips exact duplicates**, **rejects conflicting records sharing a key**, and continues processing valid rows.
5. Representing money as **`bigint` cents** so binary floating-point numbers are not added in financial reports.
6. A test suite covering happy path, bad inputs, leap day, monetary amounts, duplicates, conflicts, two tenants, empty input, and determinism.
7. A report containing **accepted, duplicate, rejected, group count, and per-line error list**, without leaking sensitive raw input.
8. A trade-off evaluation: when to use streaming, when to group by key, how much intermediate memory is used, and why SoA/SIMD is not the starting point.

**Passing condition:** all automated assertions in the example PASS; the report has accurate monetary amounts, and every line is transparently **accepted, skipped as a valid duplicate, or rejected**.

## 2. Context: Ingesting Sales Events

Suppose the system receives confirmed events from a source. Each event has:

| Field | Input | Meaning / Contract |
| --- | --- | --- |
| `eventId` | String | Event ID **unique within a tenant**, not globally unique. |
| `tenantId` | String | Data owner; must be included in both dedup key and group key. |
| `customerId` | String | Customer belonging to the tenant. |
| `kind` | String | `sale` or `refund`. |
| `amount` | Decimal string | **Positive** amount, at most 2 digits after the decimal point; no currency symbol. |
| `occurredAt` | UTC string | Exact timestamp in `YYYY-MM-DDTHH:mm:ssZ` format. |

We choose a **concrete schema** so the exercise has a verifiable solution. In a real system, contracts must be based on business requirements and data versions rather than silently applying this lab's rules to every service.

### ID Rules

- After **trimming leading/trailing whitespace** and **ASCII lowercasing**, IDs must match `^[a-z][a-z0-9_-]{0,31}$`.
- IDs are 1 to 32 characters long; the first character is an ASCII letter.
- We **intentionally accept** `" ACME "` and `"acme"` as the same tenant.
- Do not convert `"01"` to `"1"`, and do not apply Unicode normalization to merge two IDs unless the contract permits it.
- `eventId` is only unique **within a tenant**, so two tenants may both use `ord-1`.

### Amount Rules

- `amount` must be a **string**; do not silently coerce a JSON `number` into a string.
- Accept `"1"`, `"1.2"`, `"1.20"` after trimming edge whitespace.
- Reject `"1e3"`, `"-1.00"`, `"1,000.00"`, `"01.20"`, `"1.234"`, empty strings, and zero.
- In this lab, the integer part has at most 10 digits; `bigint` represents cents exactly.
- `sale` increases gross sales; `refund` increases **positive** refunds and **decreases net revenue**.

### Date Rules

- Accept only UTC timestamps shaped like `2026-12-01T08:30:00Z`.
- Reject `2026-02-30T00:00:00Z`, hour 25, minute 70, and nonexistent dates.
- Do not implicitly assume the local machine's timezone.
- This exercise does not accept `+07:00` offsets, milliseconds, or leap seconds; this is a **schema decision**, not an inherent limitation of time standards in general.
- Group by **UTC day** derived from an already-validated timestamp.

## 3. Input Data: JSON Lines / NDJSON

Each non-empty line is **an independent JSON object**:

~~~json
{"eventId":" ORD-1 ","tenantId":" Acme ","customerId":" C-01 ","kind":" SALE ","amount":"12.50","occurredAt":"2026-12-01T10:00:00Z"}
{"eventId":"ord-2","tenantId":"acme","customerId":"c-01","kind":"refund","amount":"2.25","occurredAt":"2026-12-01T11:00:00Z"}
{"eventId":"ord-3","tenantId":"acme","customerId":"c-02","kind":"sale","amount":"5.00","occurredAt":"2026-12-01T12:00:00Z"}
~~~

Advantages of NDJSON:

- A syntactically invalid line **does not necessarily break all other lines**.
- Can be read line by line with streams/batches instead of loading the entire file.
- Easy to attach line numbers to error messages and test fixtures.
- Compatible with many log/event export formats.

**Not every JSON object is valid data.** A JSON parser checks only JSON syntax; it does not validate IDs, timestamps, amounts, duplicates, or access rights.

### Parser Limitations in the Lab

The sample code uses `JSON.parse`. It does not check **duplicate JSON property names** per strict schema policies: input like `{"amount":"1.00","amount":"2.00"}` can parse with the last value. If the data source is untrusted and the contract requires rejecting duplicate property names, use a **strict JSON parser that enforces that rule**, rather than assuming `JSON.parse` catches it.

For very large datasets or malicious payloads, parsing an **entire string in RAM** is not safe enough; we will contrast the lab version with a streaming version later.

## 4. Required Output: Grouping by Three Keys

After normalization, only events that are **valid and not yet counted** enter a group:

\[
G=(\text{tenantId},\ \text{customerId},\ \text{UTC day}).
\]

Each group contains:

| Output Field | Calculation |
| --- | --- |
| `tenantId`, `customerId`, `day` | Normalized keys. |
| `eventCount` | Count of unique accepted events in the group. |
| `grossSalesCents` | Sum of cents for `sale` events. |
| `refundsCents` | Sum of cents for `refund` events, **always summed positively**. |
| `netCents` | `grossSalesCents − refundsCents`, may be negative. |

Example:

~~~text
sale:     12.50
refund:    2.25
----------------
gross:    12.50
refunds:   2.25
net:      10.25
events:       2
~~~

**Do not use `toFixed(2)` to patch a floating-point sum that already suffered rounding error.** Here we parse money into `bigint` cents before adding. Only when rendering for users do we format into a decimal string.

## 5. Six Stages and Each Stage's Responsibility

~~~mermaid
flowchart LR
    A["NDJSON line"] --> B["Parse JSON"]
    B --> C["Normalize"]
    C --> D["Validate"]
    D --> E["Deduplicate"]
    E --> F["Aggregate"]
    F --> G["Report"]
    B --> H["Reject log"]
    C --> H
    D --> H
    E --> H
~~~

| Stage | Input → Output | What Not to Do |
| --- | --- | --- |
| **Parse** | String → `unknown`. | Treat syntactically valid JSON as a valid event. |
| **Normalize** | Raw object → canonical strings. | Silently "fix" an invalid value into something plausible if the contract forbids it. |
| **Validate** | Canonical fields → checked domain event. | Use implicit coercion or parse dates with ambiguous timezones. |
| **Dedup** | Domain event → new/duplicate/conflict. | Use `eventId` alone as a global key; silently swallow conflicts. |
| **Aggregate** | Unique event → group state. | Add refunds with wrong signs or count duplicate events. |
| **Report** | Groups → ordered list and string amounts. | `JSON.stringify` a `bigint` directly or depend on input order. |

**Separating boundaries** makes it easier to write isolated tests, change internal representations without breaking contracts, and reduce mutable state that must be retained.

## 6. Normalize vs. Validate

**Normalize** converts different representations **permitted by the contract** into one canonical form:

~~~text
" ACME "      -> "acme"
" SALE "      -> "sale"
" 12.50 "     -> "12.50"
"2026-12-01T10:00:00Z" -> keep as-is
~~~

**Validate** decides whether to accept the post-normalization value:

~~~text
"acme"       -> valid ID
"bad tenant" -> invalid ID
"1e3"        -> invalid amount
"2026-02-30T..." -> nonexistent date
~~~

**Critical boundary:** before trimming, a field must be confirmed to be a `string`. Do not call `String(raw.amount)` on arbitrary input: `null` becomes `"null"`, floats become rounded decimal strings, or objects become `"[object Object]"`. That is **implicit coercion** capable of masking schema errors.

### Normalization Is Not Unfounded Error Repair

Decisions must be stated explicitly:

- Strip Vietnamese diacritics from customer names? **No** in this lab; IDs are ASCII-restricted and governed by an explicit policy.
- Fold all Unicode lookalikes to a single character? **No**, as that can cause key collisions and security issues.
- Treat `"1,20"` as 1.20 or 120? **No**, because commas are locale-dependent; reject and require consistent formatting.
- Treat `"2026-12-01 10:00"` as UTC? **No**, because timezone is missing.
- Automatically turn `refund -2.25` into `refund 2.25`? **No**, because the contract requires positive amounts and `kind` determines sign.

## 7. Why Define Duplicate and Conflict Separately?

Suppose the source uses **at-least-once delivery**: an event may be re-sent if an ACK is lost. A copy with the same tenant, `eventId`, and **same canonical content** is a valid duplicate:

~~~text
{tenant: acme, eventId: ord-1, customer: c-01,
 kind: sale, amount: 12.50, time: T}

{tenant: ACME, eventId: ORD-1, customer: C-01,
 kind: SALE, amount: 12.50, time: T}

-> Same canonical event: aggregate only once.
~~~

However, if tenant/eventId match while amount differs:

~~~text
{tenant: acme, eventId: ord-1, amount: 12.50, ...}
{tenant: acme, eventId: ord-1, amount: 13.00, ...}

-> CONFLICTING_DUPLICATE_ID.
~~~

**Lab policy:** the **first valid line** with a given `(tenantId, eventId)` key is accepted. Identical lines are counted as duplicates; conflicting lines are rejected with an error logged. To amend an event, the system must use a **separate correction/version workflow**, never silently changing data under the same `eventId`.

This ensures:

- No double-counting after retries.
- No cross-tenant data mixing.
- Distinguishing data-entry errors from redelivery mechanisms.
- Avoiding undocumented "last write wins" when money is involved.

**Warning:** first-valid-event-wins can produce different results if **conflicting** events arrive in a different order. Therefore, never claim the pipeline is permutation-invariant across all inputs; it is permutation-invariant only when **there are no conflicts** and the aggregation has matching semantics.

## 8. Per-Line Error Policy

We choose **best-effort ingestion** for this lab:

1. Blank lines are skipped and not counted as accepted/rejected.
2. Lines with syntax/schema/domain errors: add an error record with `line` and `code`; do not aggregate.
3. Exact duplicates: increment `duplicate`, do not re-aggregate.
4. Same-key conflicts: increment `rejected` and record `CONFLICTING_DUPLICATE_ID`.
5. Remaining lines continue processing.
6. Exceeding the total line cap is a **job-wide failure**, never silently truncating the tail.

**A production financial pipeline** may require a different policy: fail the whole batch, quarantine in durable storage, source transactions, or checkpointed replay. This best-effort version does not provide multi-line atomic commits and **does not replace a production ingest service**.

### Classifying Errors Without Leaking Raw Input

Example:

~~~json
{"line":5,"code":"INVALID_AMOUNT"}
{"line":6,"code":"CONFLICTING_DUPLICATE_ID"}
{"line":9,"code":"INVALID_TIMESTAMP"}
~~~

In operational logs, avoid printing full raw events as they may contain personal data or secrets. For debugging, use correlation IDs/line numbers, error codes, and policy-compliant secure quarantine storage.

## 9. Exact Money Handling: Why Use `bigint`?

Standard JavaScript numbers are **binary64**:

~~~javascript
console.log(0.1 + 0.2 === 0.3); // false
~~~

For two-decimal-place currency, parse the string into **integer cents**:

\[
\operatorname{cents}("12.50")
=12\times100+50=1250.
\]

Totals:

\[
\operatorname{netCents}
=\sum_{\text{sale}}\operatorname{cents}
-\sum_{\text{refund}}\operatorname{cents}.
\]

Use `bigint` to avoid exceeding the safe integer range when aggregating large volumes. `bigint` is not serialized by `JSON.stringify` by default, so at output we **convert to strings**; do not cast back to `number` without bounds checks.

**Limitation:** `bigint` solves integer precision; it does not solve FX rate policies, taxes, rounding, transaction cancellations/adjustments, or refund eligibility. Those rules belong to separate business contracts.

## 10. UTC Days and Day Grouping Rules

Two events:

~~~text
2026-12-01T23:59:59Z -> day = 2026-12-01
2026-12-02T00:00:00Z -> day = 2026-12-02
~~~

If input allowed timezone offsets, e.g. `2026-12-02T01:00:00+07:00`, its UTC date would actually be `2026-12-01`. Because the lab **accepts only `Z`**, there is no error-prone timezone conversion step.

**Do not use `new Date(text).toLocaleDateString()`** as a grouping key because output depends on the runtime environment's locale/timezone. After validating canonical UTC timestamp format, taking the first 10 characters yields the UTC day.

In production, if "store local business day" is required, that is a different contract: you must store the store's IANA timezone and handle daylight-saving transitions. Never substitute the server machine's timezone for business timezone.

## 11. Group Keys Should Not Be Arbitrarily Concatenated Strings

Common mistake:

~~~javascript
const key = tenantId + "|" + customerId + "|" + day;
~~~

If `tenantId` or `customerId` were allowed to contain `|`, **key collisions** could occur between distinct triples. The lab restricts IDs to ASCII excluding `|`, so that concatenation happens to be safe **under the current contract**, yet a more self-contained approach is:

~~~javascript
const groupKey = JSON.stringify([
  tenantId, customerId, day
]);
~~~

A JSON array preserves each element's boundary within the key structure. Key-string allocation and map-lookup costs still exist; for very large workloads one can use **nested Maps, integer dictionary IDs, or columnar grouping**, while preserving namespace uniqueness and comparison rules.

## 12. Environment Setup and How to Run

Use a modern Node.js supporting **ES modules, `BigInt`, and `node:assert/strict`**. No external npm packages are needed.

Create a file `ingest-lab.mjs` on your machine. **Assemble the JavaScript blocks from sections 13–18 verbatim in order** into that file. This is a learner exercise; this Markdown lesson does not create files on your machine automatically.

Run:

~~~bash
node ingest-lab.mjs
~~~

The program contains:

- `InputError`, string extraction helpers, and schema checks.
- `normalizeRaw`.
- `parseAmountCents`, `parseUtcTimestamp`, and `validateNormalized`.
- `aggregateEvent`, `serializeGroups`.
- `ingestNDJSON` and the test suite.

**Do not paste anti-pattern examples, SQL snippets, pseudocode, or exercise snippets from outside sections 13–18 into the main runnable file.** Those sections are solely for analysis or extensions.

## 13. Source Code Part 1 — Schema and Normalization

The first block is the **unknown → normalized strings** boundary. All input is treated as untrusted until validated; do not use type assertions to bypass runtime checks.

~~~javascript
// 1/6 — ingest-lab.mjs
import assert from "node:assert/strict";

const FIELDS = [
  "eventId",
  "tenantId",
  "customerId",
  "kind",
  "amount",
  "occurredAt"
];

const MAX_LINES = 100_000;
const MAX_LINE_CHARS = 8_192;
const ID_PATTERN = /^[a-z][a-z0-9_-]{0,31}$/;

class InputError extends Error {
  constructor(code) {
    super(code);
    this.name = "InputError";
    this.code = code;
  }
}

function fail(code) {
  throw new InputError(code);
}

function requireString(obj, field) {
  if (!Object.hasOwn(obj, field) ||
      typeof obj[field] !== "string") {
    fail("MISSING_OR_WRONG_TYPE");
  }
  return obj[field].trim();
}

function normalizeRaw(raw) {
  if (raw === null ||
      typeof raw !== "object" ||
      Array.isArray(raw)) {
    fail("NOT_AN_OBJECT");
  }

  // Lab uses strict allow-list: do not silently keep unknown fields.
  const known = new Set(FIELDS);
  for (const key of Object.keys(raw)) {
    if (!known.has(key)) fail("UNKNOWN_FIELD");
  }

  return {
    eventId: requireString(raw, "eventId").toLowerCase(),
    tenantId: requireString(raw, "tenantId").toLowerCase(),
    customerId: requireString(raw, "customerId").toLowerCase(),
    kind: requireString(raw, "kind").toLowerCase(),
    amount: requireString(raw, "amount"),
    occurredAt: requireString(raw, "occurredAt")
  };
}
~~~

### Explaining Each Decision

- `FIELDS` is an allow-list. A producer accidentally sending `"amountCent"` instead of `"amount"` must not produce a "plausible-looking" result.
- `Object.hasOwn` prevents confusing prototype properties with actual fields.
- `requireString` **checks type before trimming**: it does not turn `null`, booleans, or numbers into strings.
- `toLowerCase()` is applied to IDs/`kind` but **not** to timestamp/amount; IDs are restricted to ASCII in the validation step.
- Never overwrite raw input: `normalizeRaw` returns a **new object**. The normalization stage is a pure function over valid JSON inputs.
- Line and character caps guard against oversized inputs within lab scope; production also needs **byte caps, depth limits, streaming, and total resource controls**.

**Check question:** if input contains a new field `currency`, what happens? Under this strict schema, it is rejected with `UNKNOWN_FIELD`. If the next version needs `currency`, upgrade the contract and update adapters rather than ignoring the field with an arbitrary default.

## 14. Source Code Part 2 — Validating ID, Money, and Date

In this stage, data is promoted from normalized strings into a **domain event**:

~~~javascript
// 2/6 — immediately following part 1
function validateId(value) {
  if (!ID_PATTERN.test(value)) fail("INVALID_ID");
  return value;
}

function parseAmountCents(text) {
  // At most 10 integer digits and at most two decimal digits.
  // Reject minus/plus signs, exponents, commas, or leading zeros.
  const pattern = /^(?:0|[1-9][0-9]{0,9})(?:\.[0-9]{1,2})?$/;
  if (!pattern.test(text)) fail("INVALID_AMOUNT");

  const [whole, fraction = ""] = text.split(".");
  const fractional = fraction.padEnd(2, "0");
  const cents = BigInt(whole) * 100n +
    BigInt(fractional.length > 0 ? fractional : "0");

  if (cents <= 0n) fail("INVALID_AMOUNT");
  return cents;
}

function parseUtcTimestamp(text) {
  const pattern =
    /^\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z$/;

  if (!pattern.test(text)) fail("INVALID_TIMESTAMP");

  const date = new Date(text);
  if (Number.isNaN(date.getTime()) ||
      date.toISOString().slice(0, 19) + "Z" !== text) {
    // Catch rollover dates such as 2026-02-30.
    fail("INVALID_TIMESTAMP");
  }
  return text;
}

function validateNormalized(n) {
  const eventId = validateId(n.eventId);
  const tenantId = validateId(n.tenantId);
  const customerId = validateId(n.customerId);

  if (n.kind !== "sale" && n.kind !== "refund") {
    fail("INVALID_KIND");
  }

  const amountCents = parseAmountCents(n.amount);
  const occurredAt = parseUtcTimestamp(n.occurredAt);

  return Object.freeze({
    eventId,
    tenantId,
    customerId,
    kind: n.kind,
    amountCents,
    occurredAt,
    day: occurredAt.slice(0, 10)
  });
}
~~~

### Why Check the Timestamp Twice?

The regex checks only **shape** and rough valid ranges for month, day, hour, minute, and second. It does not know how many days February has. Parsing and comparing against the **canonical UTC format** catches inputs with nonexistent dates that `Date` silently rolls over.

Do not check only `Number.isNaN(date.getTime())` and accept every date: a runtime can parse a day past month-end by rolling over, shifting the **grouping day**.

### Why Keep `amountCents` as `bigint` in the Domain?

The aggregation stage sees only **validated integer cents**. It does not re-run money regex checks, avoiding both wasted work and policy drift across modules. This exemplifies **clarifying each function's input contract**:

~~~text
parseAmountCents(schema-valid string) -> bigint > 0
aggregateEvent(domain event) -> increment bigint totals
~~~

For currencies with other than two decimal places, business-negative numbers, or multiple currencies, **different schemas and policies** are needed; do not guess.

## 15. Source Code Part 3 — Pure Aggregation and Group State

Only the aggregation stage owns and mutates the groups `Map`. Validated input events are treated as immutable.

~~~javascript
// 3/6 — immediately following part 2
function groupKey(event) {
  return JSON.stringify([
    event.tenantId,
    event.customerId,
    event.day
  ]);
}

function aggregateEvent(groups, event) {
  const key = groupKey(event);
  let aggregate = groups.get(key);

  if (aggregate === undefined) {
    aggregate = {
      tenantId: event.tenantId,
      customerId: event.customerId,
      day: event.day,
      eventCount: 0,
      grossSalesCents: 0n,
      refundsCents: 0n,
      netCents: 0n
    };
    groups.set(key, aggregate);
  }

  if (event.kind === "sale") {
    aggregate.grossSalesCents += event.amountCents;
    aggregate.netCents += event.amountCents;
  } else {
    aggregate.refundsCents += event.amountCents;
    aggregate.netCents -= event.amountCents;
  }

  aggregate.eventCount++;
}

function compareText(a, b) {
  // Simple and locale-independent when keys are ASCII-only.
  return a < b ? -1 : a > b ? 1 : 0;
}

function serializeGroups(groups) {
  const rows = [...groups.values()];
  rows.sort((a, b) =>
    compareText(a.tenantId, b.tenantId) ||
    compareText(a.customerId, b.customerId) ||
    compareText(a.day, b.day)
  );

  return rows.map(row => {
    if (row.grossSalesCents - row.refundsCents !==
        row.netCents) {
      throw new Error("Internal aggregate invariant failed");
    }
    return {
      tenantId: row.tenantId,
      customerId: row.customerId,
      day: row.day,
      eventCount: row.eventCount,
      grossSalesCents: row.grossSalesCents.toString(),
      refundsCents: row.refundsCents.toString(),
      netCents: row.netCents.toString()
    };
  });
}

function displayCents(cents) {
  const negative = cents < 0n;
  const magnitude = negative ? -cents : cents;
  const whole = magnitude / 100n;
  const fraction = (magnitude % 100n)
    .toString().padStart(2, "0");
  return (negative ? "-" : "") +
    whole.toString() + "." + fraction;
}
~~~

### Three Data Shapes, Three Responsibilities

1. **Raw input:** strings and objects without a verified contract.
2. **Canonical event:** normalized IDs, valid UTC time, integer cents.
3. **Aggregate:** internal `bigint` sums, **serialized to strings** only at output.

There is no need to convert every aggregate to `string` between stages. Doing so wastes conversions and loses type safety. Conversely, do not pass `bigint` directly into JSON because `JSON.stringify` throws on `bigint` by default.

### Separating Summation from Presentation Formatting

`displayCents(1250n)` returns `"12.50"` and `displayCents(-25n)` returns `"-0.25"`; it should be used only for UI/formatting. The aggregation layer must keep `bigint` to avoid text-based arithmetic.

**In multi-currency systems, never add amounts from two currencies into the same group without a conversion contract.** The lab intentionally assumes a single common currency because the input lacks `currency`; in real extensions, add currency to the schema, group key, and validation.

## 16. Source Code Part 4 — NDJSON Orchestration and Deduplication

The orchestration stage **connects the small functions** without reimplementing business logic. It maintains two tables with separate mutation ownership:

- `seen`: accepted canonical events, keyed by tenant and eventId.
- `groups`: aggregates accumulated from **new events**.

~~~javascript
// 4/6 — immediately following part 3
function eventKey(event) {
  return JSON.stringify([
    event.tenantId, event.eventId
  ]);
}

function eventFingerprint(event) {
  return JSON.stringify([
    event.customerId,
    event.kind,
    event.amountCents.toString(),
    event.occurredAt
  ]);
}

function ingestNDJSON(text) {
  if (typeof text !== "string") {
    throw new TypeError("Expected NDJSON text");
  }

  // Accept UTF-8 BOM when content is already decoded as a string.
  const lines = text.replace(/^\uFEFF/, "")
    .split(/\r?\n/);

  if (lines.length > MAX_LINES) {
    fail("TOO_MANY_LINES");
  }

  const seen = new Map();
  const groups = new Map();
  const errors = [];

  let accepted = 0;
  let duplicate = 0;
  let rejected = 0;

  function reject(lineNumber, code) {
    rejected++;
    errors.push({ line: lineNumber, code });
  }

  for (let i = 0; i < lines.length; i++) {
    const lineNumber = i + 1;
    const line = lines[i];
    if (line.trim().length === 0) continue;

    if (line.length > MAX_LINE_CHARS) {
      reject(lineNumber, "LINE_TOO_LONG");
      continue;
    }

    try {
      const parsed = JSON.parse(line);
      const normalized = normalizeRaw(parsed);
      const event = validateNormalized(normalized);

      const key = eventKey(event);
      const fingerprint = eventFingerprint(event);
      const earlier = seen.get(key);

      if (earlier !== undefined) {
        if (earlier === fingerprint) {
          duplicate++;
        } else {
          reject(lineNumber, "CONFLICTING_DUPLICATE_ID");
        }
        continue;
      }

      // Update state only after parse/normalize/validate
      // and confirming no mismatch with an already-accepted event.
      aggregateEvent(groups, event);
      seen.set(key, fingerprint);
      accepted++;
    } catch (error) {
      if (error instanceof InputError) {
        reject(lineNumber, error.code);
      } else if (error instanceof SyntaxError) {
        reject(lineNumber, "JSON_SYNTAX");
      } else {
        // Programming/resource errors must not be masked as data errors.
        throw error;
      }
    }
  }

  return {
    accepted,
    duplicate,
    rejected,
    groupCount: groups.size,
    groups: serializeGroups(groups),
    errors
  };
}
~~~

### Why Check Duplicates **After Validation**?

Suppose a line has the same `eventId` as a known event, yet is missing `occurredAt`. If skipped immediately by ID without validation, the system **silently hides an invalid input**. Under lab policy, every non-blank line must pass schema/domain validation before being classified as a duplicate or conflict.

This increases validation count, yet keeps the policy easy to verify. In a large ingest service, deduplication may be optimized earlier only if **proven** to preserve error accounting, security, and idempotency semantics.

### Event Uniqueness in the Example

`eventKey` uses `JSON.stringify([tenantId,eventId])`, avoiding collisions from delimiterless string concatenation. `eventFingerprint` is based on **validated canonical content**. Because `"12.5"` and `"12.50"` both equal 1,250 cents, they are considered **the same monetary content**; this is a documented choice.

If other metadata also affects event meaning, it must be **included in the fingerprint** or modeled with event versions/corrections. Never hash only a subset of fields and ignore material differences.

### Memory Contract

`seen` holds one entry per unique accepted event, while `groups` holds one entry per `(tenant, customer, day)` tuple. With `N` events and `G` groups, memory tends to grow as **O(N + G)**, excluding the input string, object allocations, and error list. For huge files, `seen` can consume substantial RAM even when group count is small.

**Merely splitting input into small batches does not solve file-wide deduplication.** If each batch has its own `seen`, duplicates across two batches will still be counted twice. The streaming section discusses durable deduplication state.

## 17. Source Code Part 5 — Happy Path Fixture and Assertions

This fixture has seven lines:

1. A valid sale transaction.
2. A valid refund for the same tenant/customer/day.
3. A copy of the first line **written differently yet representing the same canonical event**.
4. A valid sale for another customer.
5. An `amount` written in scientific notation, invalid.
6. An event with a different amount sharing the same tenant/`eventId` already accepted, causing a conflict.
7. Another tenant reusing the same `eventId`, still valid.

~~~javascript
// 5/6 — immediately following part 4
const first = {
  eventId: " ORD-1 ",
  tenantId: " ACME ",
  customerId: " C-01 ",
  kind: " SALE ",
  amount: "12.50",
  occurredAt: "2026-12-01T10:00:00Z"
};

const events = [
  first,
  {
    eventId: "ord-2",
    tenantId: "acme",
    customerId: "c-01",
    kind: "refund",
    amount: "2.25",
    occurredAt: "2026-12-01T11:00:00Z"
  },
  {
    ...first,
    eventId: "ord-1",
    tenantId: "acme",
    customerId: "c-01",
    kind: "sale",
    amount: "12.5"
  },
  {
    eventId: "ord-3",
    tenantId: "acme",
    customerId: "c-02",
    kind: "sale",
    amount: "5.00",
    occurredAt: "2026-12-01T12:00:00Z"
  },
  {
    eventId: "ord-4",
    tenantId: "acme",
    customerId: "c-02",
    kind: "sale",
    amount: "2e3",
    occurredAt: "2026-12-01T12:00:00Z"
  },
  { ...first, amount: "13.00" },
  {
    eventId: "ord-1",
    tenantId: "beta",
    customerId: "c-01",
    kind: "sale",
    amount: "1.00",
    occurredAt: "2026-12-02T01:00:00Z"
  }
];

const rawText = events.map(value =>
  JSON.stringify(value)
).join("\n");

const report = ingestNDJSON(rawText);

assert.equal(report.accepted, 4);
assert.equal(report.duplicate, 1);
assert.equal(report.rejected, 2);
assert.equal(report.groupCount, 3);

assert.deepEqual(report.errors, [
  { line: 5, code: "INVALID_AMOUNT" },
  { line: 6, code: "CONFLICTING_DUPLICATE_ID" }
]);

assert.deepEqual(report.groups, [
  {
    tenantId: "acme",
    customerId: "c-01",
    day: "2026-12-01",
    eventCount: 2,
    grossSalesCents: "1250",
    refundsCents: "225",
    netCents: "1025"
  },
  {
    tenantId: "acme",
    customerId: "c-02",
    day: "2026-12-01",
    eventCount: 1,
    grossSalesCents: "500",
    refundsCents: "0",
    netCents: "500"
  },
  {
    tenantId: "beta",
    customerId: "c-01",
    day: "2026-12-02",
    eventCount: 1,
    grossSalesCents: "100",
    refundsCents: "0",
    netCents: "100"
  }
]);

assert.equal(displayCents(1250n), "12.50");
assert.equal(displayCents(-25n), "-0.25");

console.log("HAPPY PATH PASS");
console.log(JSON.stringify(report, null, 2));
~~~

### Expected Result

~~~text
accepted   = 4
duplicate  = 1
rejected   = 2
groupCount = 3

acme/c-01/2026-12-01:
  gross=12.50; refunds=2.25; net=10.25; count=2

acme/c-02/2026-12-01:
  gross=5.00; refunds=0.00; net=5.00; count=1

beta/c-01/2026-12-02:
  gross=1.00; refunds=0.00; net=1.00; count=1
~~~

A key point to understand: `tenantId` is part of **both the dedup key and the group key**. Event `ord-1` from `beta` does not collide with `ord-1` from `acme`.

## 18. Source Code Part 6 — Edge-Case Tests

The final block tests rejection and normalization. **Append after block 5** to complete the program.

~~~javascript
// 6/6 — immediately following part 5
function expectRejected(value, code) {
  const output = ingestNDJSON(JSON.stringify(value));
  assert.equal(output.accepted, 0);
  assert.equal(output.duplicate, 0);
  assert.equal(output.rejected, 1);
  assert.deepEqual(output.errors, [{ line: 1, code }]);
}

expectRejected(
  { ...first, amount: "0" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: "-1.00" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: "01.20" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: "1.234" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: 12.5 },
  "MISSING_OR_WRONG_TYPE"
);
expectRejected(
  { ...first, occurredAt: "2026-02-30T10:00:00Z" },
  "INVALID_TIMESTAMP"
);
expectRejected(
  { ...first, occurredAt: "2026-12-01T10:00:00+07:00" },
  "INVALID_TIMESTAMP"
);
expectRejected(
  { ...first, kind: "chargeback" },
  "INVALID_KIND"
);
expectRejected(
  { ...first, tenantId: "ＡＣＭＥ" },
  "INVALID_ID"
);
expectRejected(
  { ...first, currency: "USD" },
  "UNKNOWN_FIELD"
);
expectRejected([], "NOT_AN_OBJECT");
expectRejected({ ...first, eventId: null },
               "MISSING_OR_WRONG_TYPE");

const leapDay = {
  ...first,
  occurredAt: "2024-02-29T10:00:00Z"
};
assert.equal(
  ingestNDJSON(JSON.stringify(leapDay)).accepted,
  1
);

const empty = ingestNDJSON("\n \r\n");
assert.deepEqual(empty.groups, []);
assert.equal(empty.accepted, 0);
assert.equal(empty.rejected, 0);

const bomInput = "\uFEFF" + JSON.stringify(first);
assert.equal(ingestNDJSON(bomInput).accepted, 1);

const syntax = ingestNDJSON("{not-json}");
assert.deepEqual(syntax.errors, [
  { line: 1, code: "JSON_SYNTAX" }
]);

// Permuting conflict-free inputs still yields the same group list.
const independent = [events[0], events[1], events[3], events[6]];
const forward = ingestNDJSON(
  independent.map(value => JSON.stringify(value)).join("\n")
);
const backward = ingestNDJSON(
  [...independent].reverse()
    .map(value => JSON.stringify(value)).join("\n")
);
assert.deepEqual(forward.groups, backward.groups);

// Adding a valid duplicate only changes duplicate count,
// not aggregates.
const repeated = ingestNDJSON(
  [...independent, independent[0]]
    .map(value => JSON.stringify(value)).join("\n")
);
assert.deepEqual(repeated.groups, forward.groups);
assert.equal(repeated.duplicate, 1);

console.log("EDGE CASES PASS");
console.log("LAB PASS");
~~~

### What the Tests Have Verified

- **Monetary precision:** two decimal places, no exponents or negative amounts, sums matching known cent strings.
- **Time rules:** nonexistent dates rejected; valid leap day accepted; offsets rejected per schema.
- **ID normalization:** uppercase ASCII becomes lowercase; Unicode lookalike characters are not merged.
- **Strict schema:** unknown fields and wrong types do not slip through silently.
- **Single-run idempotency:** duplicates matching canonical event do not alter aggregates.
- **Conflicts:** differing payloads with the same tenant/`eventId` are rejected.
- **Deterministic report:** **conflict-free** events can be reordered while groups remain canonically sorted.
- **Input boundaries:** empty input and leading BOM are handled per policy.

**Do not claim the whole system is correct solely because these tests pass.** Tests for authorization, durability, checkpoint/replay, concurrency, byte/line limits, event corrections, production schemas, and real data must be added before transactional use.

## 19. Walking Through One Event Step by Step

Example:

~~~json
{"eventId":" A-7 ","tenantId":" ACME ","customerId":" C-09 ","kind":" Refund ","amount":"1.2","occurredAt":"2026-12-02T08:00:00Z"}
~~~

Through the pipeline:

| Step | Observed Value | Explanation |
| --- | --- | --- |
| Parse | An object with six string fields. | Only syntactically valid JSON so far. |
| Normalize | `eventId=a-7`, `tenantId=acme`, `customerId=c-09`, `kind=refund`, `amount=1.2`. | Trimmed and lowercased per contract. |
| Validate | `amountCents=120n`, `day=2026-12-02`. | No floats for money; valid UTC timestamp. |
| Dedup | Key `["acme","a-7"]`. | Checks whether the same event has been seen. |
| Aggregate | `refundsCents+=120n`, `netCents-=120n`. | Refund event reduces net. |
| Output | `"refundsCents":"120"` and `"netCents":"-120"`. | JSON-serializable strings without losing precision. |

### Why Not Aggregate Before Deduplicating?

Because an event sent three times would inflate gross/refunds threefold. Checking duplicates only **after** mutating aggregates forces rolling back additions or rebuilding from source. Placing deduplication **before aggregation** keeps the invariant easy to uphold:

\[
\text{each valid canonical event ID}
\rightarrow
\text{applied to aggregates at most once}.
\]

**This is not an end-to-end exactly-once guarantee** across process crashes. In the lab, `seen` lives only for a single `ingestNDJSON` call; restarts or ingesting another file lose history. Production must persist idempotency state/checkpoints inside an appropriate transactional boundary.

## 20. Correctness: Four Distinct Verification Layers

| Layer | Example | Bugs Caught |
| --- | --- | --- |
| **Schema/domain** | `amount` must be decimal string, canonical UTC timestamp. | Coercion, extra/missing fields, nonexistent dates. |
| **Invariants** | `net=gross−refunds`, `accepted+duplicate+rejected=processed nonblank lines`. | Wrong addition or wrong counting. |
| **Metamorphic properties** | Adding an identical copy does not change `groups`. | Double-counting after retry. |
| **Reference model** | Recompute sums from a normalized list using a simple approach. | Both pipeline and output could be wrong in a way a single invariant misses. |

### A Line-Count Invariant

For an input with `P` non-blank lines not exceeding job limits:

\[
P=\text{accepted}+\text{duplicate}+\text{rejected}.
\]

In the code, identical duplicates are **classified separately**, not counted under `accepted`. Thus reporting "processed" as if it equaled `accepted` would hide rejected lines.

### Do Not Rely on Weak Invariants

Checking only `net = gross−refunds` will miss a bug that **drops a sale**, because both `gross` and `net` decrease by the same amount. Also add:

- Golden fixtures with independent expected values.
- Counts of new IDs, group counts, and per-tenant totals.
- Key-by-key map checks (`tenant/customer/day`), not just system-wide sums.
- Mutation testing: deliberately omit one addition and verify tests FAIL.

## 21. Property-Based Testing Exercise with Generated Data

You can generate sets of events with unique IDs, valid amounts, and fixed timestamps. Suggested properties:

1. **Permutation invariance without conflicts:** reordering events does not alter the canonicalized group list.
2. **Single-job idempotence:** appending an already-existing event increments `duplicate` by 1 and leaves `groups` unchanged.
3. **Partition by tenant:** adding a new tenant reusing an old tenant's `eventId` does not change the old tenant's totals.
4. **Conservation:** the sum of `netCents` across all groups equals the signed sum of cents across unique accepted events.
5. **Round-trip money:** for any integer cents within the lab range, re-parsing `displayCents(cents)` returns the exact positive cents if positive; for negative values, define a separate parser since input `amount` forbids negatives.
6. **Boundaries:** Feb 29 is valid only in leap years; 32-character IDs pass if characters are valid, 33-character IDs fail.

### Generator Pseudocode

~~~text
for seed in seeds:
    events = generateValidUniqueEvents(seed)
    report1 = ingest(events)
    report2 = ingest(shuffle(events, seed))
    assert report1.groups == report2.groups

    pick = chooseOne(events)
    report3 = ingest(events + [pick])
    assert report3.groups == report1.groups
    assert report3.duplicate == report1.duplicate + 1
~~~

To make tests valuable, the generator must produce **varied amounts, boundary dates, multiple tenants, and multiple groups**, not just a sequence of `1.00` amounts. Record the seed and minimal counterexample when tests fail; if using a dedicated PBT framework, design shrinkers that preserve ID and timestamp validity.

**Mandatory precondition:** for inputs containing **conflicting duplicates**, the first-valid-event-wins policy is order-dependent; do not apply permutation invariance unconditionally.

## 22. Designing Intermediate State with a DOP Mindset

A common anti-pattern is an object holding raw strings, normalized strings, validation errors, aggregates, and UI state all together:

~~~javascript
// Anti-pattern: mixing multiple lifecycles and contract layers.
const row = {
  rawAmount: "12.50",
  amount: 12.5,
  cents: 1250n,
  error: null,
  selected: true,
  totalSoFar: 1250n
};
~~~

Drawbacks:

- Three representations of the same amount, easily drifting after edits.
- Hard to tell which fields may mutate at which stage.
- Forces holding raw payloads far too long when only canonical events are needed.
- The aggregation loop carries unused error/selection metadata.

Our design separates:

~~~text
Raw line (string)
  ↓ parse
Unknown JSON (short-lived)
  ↓ normalize
Normalized strings (short-lived)
  ↓ validate
Canonical event {ids, kind, cents: bigint, occurredAt}
  ↓ dedup
Aggregate map {groupKey -> totals}
  ↓ serialize
Report JSON-safe strings
~~~

Each stage carries only the data needed for the next stage. This is **separating processing from representation and bounding mutable state**; the primary benefit is clarity and correctness, while memory/performance gains must be measured.

## 23. Why Not All Intermediates Are "Wasteful Duplication"

In the lab code:

- `raw text` exists for parsing and locating error line numbers.
- `normalized` is a temporary value before validation.
- `canonical event` lives for a single iteration and is used for computation.
- `seen` stores fingerprints required for job-wide idempotency.
- `groups` stores aggregates to be output.

They exist **for distinct responsibilities**. However, if a system keeps all raw events, normalized events, canonical events, object rows, and SoA columns alive **until job completion**, memory amplification can grow enormously without adding value.

### Ownership and Lifetime

| Data | Owner | Intended Lifetime in Lab |
| --- | --- | --- |
| Input string | `ingest` function / caller | Duration of call; replaceable with streaming. |
| Raw JSON object | Single iteration | Eligible for GC right after validation. |
| Normalized object | Single iteration | Need not be kept after creating domain event. |
| Canonical event | Single iteration | Serves dedup/aggregate only; fingerprint is kept. |
| Seen Map | Ingest job | Duration of job to dedup across all lines. |
| Group Map | Ingest job | Duration of job; sized by group count. |
| Errors | Ingest job | Sized by error count; production may cap diagnostics. |
| Report | Caller | Per API/retention requirements. |

**Short-scoped objects do not guarantee zero allocation.** The runtime may still allocate temporary objects or optimize them away; use a profiler to measure allocation rate and GC rather than guessing from object literal syntax.

## 24. First Bottleneck When Files Grow to Millions of Lines

The demo calls:

~~~javascript
const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/);
~~~

This implies:

- **The entire text** is already in memory before parsing.
- `split` creates an array of lines with string/reference overhead.
- `seen` still keeps an entry/fingerprint per unique event.
- `groups` keeps an entry per group.
- `errors` can grow as large as the number of invalid lines.

Never describe the program as **O(1) memory** just because it processes lines one by one in a `for` loop.

Let:

- `N`: number of events.
- `G`: number of groups.
- `E`: number of error lines.

Actual memory roughly comprises:

\[
M \sim M_{\text{text}}
+M_{\text{line list}}
+O(N)\_{\text{dedup}}
+O(G)\_{\text{aggregates}}
+O(E)\_{\text{diagnostics}}.
\]

Big-O notation describes **relative growth rate**, not exact bytes of `Map` or JS heap. Use benchmarks/profilers for real figures.

## 25. Streaming NDJSON: Reducing Input Memory Without Losing Deduplication

When moving to streaming, source reading can follow:

~~~mermaid
flowchart TD
    A["File/network stream"] --> B["Incremental UTF-8 decode"]
    B --> C["Split lines with byte limit"]
    C --> D["Parse + normalize + validate"]
    D --> E["Job-wide shared dedup state"]
    E --> F["Job-wide shared aggregate state"]
    F --> G["Flush/checkpoint + output"]
~~~

In Node.js, `readline` paired with `fs.createReadStream` can emit lines one by one:

~~~javascript
// Standalone streaming I/O technique example; do not paste into
// ingest-lab.mjs from sections 13–18.
import { createReadStream } from "node:fs";
import { createInterface } from "node:readline";

async function visitLines(filePath, handleLine) {
  const source = createReadStream(filePath, {
    encoding: "utf8",
    highWaterMark: 64 * 1024
  });
  const lines = createInterface({
    input: source,
    crlfDelay: Infinity
  });

  let lineNumber = 0;
  try {
    for await (const line of lines) {
      lineNumber++;
      await handleLine(line, lineNumber);
    }
  } finally {
    lines.close();
    source.destroy();
  }
}
~~~

**Note:** this is only an adapter to **read line by line**; you must refactor `ingestNDJSON`'s logic into an `acceptLine(sharedState, line, lineNumber)` called via `handleLine`, rather than calling `ingestNDJSON(line)` per line. Creating `new Map()` on every call would **break cross-line deduplication**.

### Important Limitations of the Streaming Example

- `readline` can buffer a huge single line in memory; `highWaterMark` **is not a line-length limit**.
- `line.length` counts **UTF-16 code units**, not necessarily UTF-8 bytes. Production needs **input/line byte limits** in an appropriate line splitter.
- Policies must define handling of trailing lines without newlines, BOM, CRLF, and truncated/invalid UTF-8 sequences.
- For network sources, timeouts, abort/cancellation, backpressure, and resume policies are needed.
- If `handleLine` performs I/O, `await` inside the loop provides **sequential processing with backpressure**. Replacing it with unbounded `Promise.all` can break ordering, spike memory, and cause conflict races.

**Streaming does not by itself solve log/checkpoint correctness after crashes.** It only changes how bytes are fed to the parser.

## 26. Batching: Is Merging Local Sums Correct?

For large data, 10,000 events can be split into batches of 1,000 events to reduce overhead, bound buffers, and improve locality. For **events already normalized, validated, and job-wide deduplicated**, summation:

\[
S=\sum_{i=1}^{N}s_i
=\sum_{b=1}^{B}\left(\sum_{i\in b}s_i\right)
\]

holds in `bigint` integer arithmetic. Because integer addition is associative and commutative, partial group maps can be merged by key **if data is properly partitioned/deduplicated**.

### Bug When Batching Before Deduplicating

~~~text
Batch 1: event ord-1, amount 12.50
Batch 2: event ord-1, amount 12.50

Local dedup in batch 1: accept 1
Local dedup in batch 2: accept 1

Merged sum: 25.00  ← WRONG, must be 12.50.
~~~

Therefore, there must be a **job-wide deduplication mechanism** before local sums are treated as independent, or a partitioning protocol ensuring **all events with the same tenant/eventId route to the same owner**.

### Viable Strategies

1. **Global dedup first, then partition:** simple semantics, though potentially a bottleneck.
2. **Partition by `(tenant,eventId)`:** all copies of an event go to the same worker, then aggregate by `(tenant,customer,day)` via merge; requires a shuffle/merge step.
3. **Persistent idempotency store:** accept events via a single transactional operation before emitting to aggregators.
4. **Source guarantees unique event IDs:** rely on this only with a **contract and evidence**, never by assumption.

### Reducing Round-Trips

Batch apply can reduce Map/DB lookups, network round-trips, and serialization. However, overly large batches increase **peak RAM, wait latency, and rollback scope**. Choose batch size based on throughput, p95/p99, queue length, GC, and memory limits—not solely events/sec.

## 27. Merging Partial Aggregates with an Explicit Rule

Once events are validly partitioned, a group aggregate:

~~~text
{key, eventCount, grossSalesCents, refundsCents, netCents}
~~~

has the merge operation:

\[
(n_1,g_1,r_1,t_1)\oplus(n_2,g_2,r_2,t_2)
=(n_1+n_2,\ g_1+g_2,\ r_1+r_2,\ t_1+t_2).
\]

Identity element:

\[
e=(0,0,0,0).
\]

With `bigint` totals, merging is associative; if data is deduplicated with no omissions, the result **does not depend on merge order**. Business invariants must still hold:

\[
t=g-r.
\]

### Merge Pseudocode

~~~text
for each partialMap:
    for (key, partial) in partialMap:
        result[key].eventCount += partial.eventCount
        result[key].gross += partial.gross
        result[key].refunds += partial.refunds
        result[key].net += partial.net

assert for every key: net == gross - refunds
~~~

**Never merge two partial aggregates containing the same event counted twice** and expect associativity to save the result. Algebraic properties of addition **do not replace an exactly-once effect policy**.

### How BigInt Differs from Floating-Point Here

If aggregates used floating-point `number` across multiple workers, merging in different orders could produce different results due to rounding:

~~~javascript
console.log((1e16 + -1e16) + 1); // 1
console.log((1e16 + 1) + -1e16); // 0
~~~

Thus `bigint` not only protects cent precision, it also makes parallel total merging easier to verify.

## 28. Checkpointing and Cross-Run Idempotency

Suppose the process aggregates events through line 500, then crashes before acknowledging completion. On restart, it may re-read part or all of the data:

~~~text
Run 1:
  source read 1..500
  aggregate up to 500
  crash before ACK

Run 2:
  source replay 480..1000
  without knowing 480..500 were applied: totals double-count.
~~~

A checkpoint storing only `lastLine=500` **is insufficient** if:

- The source file is edited/reordered, so line 500 is no longer the same event.
- Aggregate state and checkpoint are not committed together.
- Readers skip error lines while checkpoints assume all lines were applied.
- A multi-event batch is partially written during a crash.

### Durable Design Considerations

- **Source identity:** meaningful file version/hash, stream partition/offset, or transaction sequence.
- **Atomicity:** persist aggregate/idempotency state and checkpoint in one transaction, or use a compensation/recovery protocol.
- **Idempotency:** one event ID produces one effect despite replay.
- **Schema version:** which event format was parsed; how to migrate when schemas evolve.
- **Replay:** ability to replay from a durable source to rebuild outputs and verify.
- **Failure policy:** when to reject, quarantine, retry, or fail the whole job.

A common approach is **transactional insert of event ID with a unique constraint**, updating aggregates in the same transaction. Another is storing an authoritative event log and recomputing read models as needed. Each has different write/read/retention costs.

**Never describe an in-memory `Set` as an exactly-once system**: state vanishes on restart and is not atomic with external databases/message brokers.

## 29. Input Data May Arrive Out of Chronological Order

An event with `occurredAt=2026-12-01` may arrive after one with `occurredAt=2026-12-02` due to networking, retries, or delayed batches. For **daily event aggregation**, the current pipeline does not require chronological input order. Output is sorted by `tenant/customer/day` for determinism.

If business logic needs **point-in-time balances** or a rule like "refund allowed only after sale exists," ordering/causal relationships matter. Then:

~~~text
sale(id=10) -> refund(originalId=10)
~~~

requires **original transaction references, lifecycle state, sequences/versions**, and out-of-order handling policies. A generic group-by **cannot prove a refund is valid** if the schema omits that information.

### Event Time vs. Processing Time

- **Event time:** `occurredAt` in the event, declared by the source per schema.
- **Processing time:** when the pipeline receives/processes the event.
- **Ingestion time:** when the event is stored by the ingest system.

Grouping by processing time instead of event time can shift late data into another day. For monthly/quarterly reports, define **time windows, late arrivals, watermarks, and restatement policies**.

**The lab groups by UTC event time** and does not invent watermark policies.

## 30. Normalization from a Security and Identity Perspective

`trim + toLowerCase` looks harmless, yet for IDs:

~~~text
"ACME" and "acme" -> "acme"
~~~

they should be merged only when the source system and contract **recognize them as equivalent**. Some real identifiers are case-sensitive. Lowercasing a cryptographic token or case-significant path can cause **collisions or authorization bugs**.

### Principles

1. Define **canonical IDs** at the authoritative boundary.
2. Enforce tenant/authorization checks **before** routing data to unauthorized zones.
3. Do not trust a customer ID inside a payload as proof that the user has access to that tenant.
4. Do not use Unicode NFKC or accent stripping on security-sensitive identifiers.
5. Do not use normalization to alter amount, timezone, or currency semantics.
6. Consider storing **controlled raw input** for audit when permitted, without retaining/logging unnecessary PII.

**In the lab example**, canonicalization applies only to ASCII IDs of input data, not as proof that the sender is authorized to use `tenantId`. Production requires independent source authentication/authorization.

## 31. Skip Bad Lines or Reject the Whole Batch?

Two options:

| Approach | Benefits | Risks / Costs |
| --- | --- | --- |
| **Best-effort per line** (lab) | Continues processing good events; easy to build detailed error reports. | Report may be incomplete; must notify consumers of dropped data. |
| **Fail-fast/atomic batch** | Never publishes partial results when a row is invalid. | Valid data is held back; requires fix-and-resubmit workflow. |
| **Quarantine invalid records** | Enables isolated inspection and remediation. | Adds storage, retention, security, and replay policies. |
| **Dead-letter + retry** | Manages transient system errors. | Must not infinitely retry permanently malformed input. |

**No single policy fits all systems.** An exploratory analytics dashboard may accept `rejected>0` and report completeness. A financial ledger may require strict transactions, source reconciliation, and refusing to publish reports with missing lines without marking an incomplete status.

### Two Error Categories to Distinguish

- **Data errors:** missing fields, wrong types, invalid amounts, invalid dates, conflicting IDs.
- **System errors:** out-of-memory, unavailable storage, internal logic bugs, I/O timeouts.

The lab rejects data errors per line while **rethrowing system errors**. Catching all exceptions and recording them as `INVALID_INPUT` lets a programming bug silently drop data undetected.

## 32. Measure Data Quality, Not Just Speed

Before optimizing, know:

- How many lines were accepted and rejected?
- What is the most frequent error?
- Did duplicate rate rise due to retries or a broken producer?
- Are same-ID conflicts increasing with a new source version?
- How many output groups exist, and does one tenant/customer have an extreme event spike?
- Are timestamps too old or too far in the future per policy?
- How many records needed replay/quarantine?

A report boasting `200,000 rows/s` throughput while **5% of amounts were rejected** does not prove pipeline quality.

### Suggested Metrics

| Metric | Interpretation |
| --- | --- |
| `acceptedCount` | Unique events aggregated. |
| `duplicateCount` | Canonical duplicates skipped. |
| `rejectedCountByCode` | Error count per error code. |
| `conflictRate` | Conflicts per evaluated events per definition. |
| `lineParseLatency` | Time spent parsing/validating. |
| `aggregateLatency` | Time spent updating groups. |
| `groupCardinality` | Count of `(tenant,customer,day)` keys. |
| `inputBytes` | Source bytes received; not equal to heap allocations. |
| `peakRSS` and `GC time` | Runtime resource cost. |
| `checkpointLag` | Delay by offset/version if applicable. |

**Never put raw events into metric labels**: tenant ID may be used as a label with cardinality bounds and privacy policies, whereas event ID/customer ID typically cause cardinality explosions or expose sensitive data.

## 33. Properly Scoped Benchmarks: Do Not Compare Unequal Workloads

For this pipeline, there are at least three measurement scopes:

1. **End-to-end in-memory:** NDJSON string → JSON-safe report, including parse, normalize, validate, dedup, and aggregate.
2. **Kernel aggregation:** validated canonical events → group Map, excluding parse/dedup.
3. **File streaming:** file bytes → decode, read lines, parse, report, and optional checkpoint.

If optimizing the aggregator makes it 3× faster yet parsing takes 90% of total time, end-to-end changes very little. By Amdahl's model, if 10% of total time is sped up 3×:

\[
S=\frac{1}{0.9+0.1/3}\approx 1.071.
\]

The full pipeline speeds up by only ~**1.071×** in this simple model, not 3×.

### Controlling Dead-Code Elimination / Constant Folding

In CPU benchmarks:

- Use realistic runtime inputs with varied distributions, not 100,000 identical lines.
- **Consume results** and assert expected outputs after timing.
- Never place `console.log` inside per-event loops.
- Warm up runtime/JIT, collect multiple samples, and report variance.
- Never pick the single fastest sample to make decisions.
- Never compare two versions that process different counts of valid/invalid/duplicate lines.

**Never claim a benchmark was run if you did not actually execute and record the measurements.** The snippet below is a practice tool; this lesson does not fabricate performance figures as if run on real hardware.

## 34. How to Measure Parse/Normalize/Aggregate Separately

A planned breakdown:

| Stage | Input/Output | Unit | What Must Stay Constant |
| --- | --- | --- | --- |
| Parse | NDJSON line → object | µs/line | Same JSON and sizes. |
| Normalize | Raw object → canonical strings | µs/event | Same trim/ID rules. |
| Validate | Canonical → domain event | µs/event | Same domains, error counts, and error types. |
| Dedup | Domain event → accept/duplicate/conflict | µs/event | Same duplicate key distribution and policy. |
| Aggregate | Unique valid event → group update | µs/event | Same cardinality, amounts, and outputs. |
| Full pipeline | NDJSON → report | ms/job | Same data, outputs, and error policy. |

Stages do not necessarily sum linearly in a real runtime: they may be fused/batched, JIT-optimized across calls, and exhibit different CPU cache reuse. Per-event instrumentation adds overhead; combine **end-to-end measurements**, stage measurements over sizable chunks, and profiling.

### When Running Multiple Benchmarks

1. Use the **same dataset** for baseline and candidate.
2. Verify JSON-safe reports and error counters match before timing.
3. Record Node version, OS, CPU, N, duplicate/error rates, and group cardinality.
4. Run warm-up and multiple iterations/processes.
5. Report median and spread; do not claim a speedup under high variance.
6. Measure allocated bytes and peak RSS when changing layout/materialization.

## 35. From Event Objects to Columnar Data: Should You Do It Immediately?

In the lab, a canonical event is an object:

~~~javascript
{
  tenantId: "acme",
  customerId: "c-01",
  eventId: "ord-1",
  kind: "sale",
  amountCents: 1250n,
  occurredAt: "2026-12-01T10:00:00Z",
  day: "2026-12-01"
}
~~~

If a kernel must process **many valid events together**, it can use a columnar layout:

~~~text
tenantCode[]    : int dictionary ID
customerCode[]  : int dictionary ID
dayCode[]       : int dictionary ID
kindCode[]      : uint8 (sale/refund)
amountCents[]   : bigint values
~~~

Potential benefits:

- Read only columns needed for a calculation, reducing cold fields.
- Batch grouping/scanning can reduce object reference overhead.
- Dictionary-encode repeated IDs to reduce string payload.
- When data uses suitable primitive types, kernels can exploit cache locality and SIMD.

**Yet the lab does not mandate SoA** because the main work is **JSON parsing, string/regex validation, key lookup, and grouping with bigint**. These operations generally do not auto-vectorize into a simple SIMD loop. Moving to columns also adds **dictionary encoding, buffer sizing, ID mapping, and conversion costs**.

### Watch Out for `BigInt64Array`

`BigInt64Array` holds **64-bit signed integers**, not arbitrary-precision `bigint` values. Values exceeding 64-bit range wrap per 64-bit typed-array semantics, causing silent precision loss if unconstrained. Use it only when:

1. Amount/total contracts guarantee staying within range.
2. Additions are overflow-checked or use unbounded `bigint` accumulators.
3. Boundary values and conversion paths are tested.

For domain events with `bigint` amounts and high group counts, a **JS `bigint[]` array** is not guaranteed to beat object layout on memory; measure first.

## 36. Materialize Less Before Changing Layout

In many pipelines, a simpler change already helps:

~~~text
Baseline:
  parse all lines -> rawObjects[]
  normalize all -> normalizedObjects[]
  validate all -> canonicalEvents[]
  dedup all -> uniqueEvents[]
  group all -> groups

Fused single-pass:
  for each line:
      parse -> normalize -> validate -> dedup -> aggregate
  keep only seenMap + groupMap + diagnostics
~~~

The lab already uses **fused single-pass**: it avoids retaining four job-wide intermediate arrays. Even though temporary per-line objects are created, lifetimes are shorter and peak memory tends to be lower.

### Correctness Under Fusion

Do not alter business-meaningful boundaries:

- Validate before deduplicating per lab policy.
- Deduplicate before mutating aggregates.
- Keep tenant inside namespace keys.
- Preserve per-line errors with accurate offsets/line numbers.
- Do not skip date/amount checks just because they are "not yet needed for grouping."
- Sort results canonically before outputting the report.

**Fusion does not mean dumping all code into one giant function.** Keep small pure functions and invoke them in one read loop; the JIT can inline where appropriate. Testability remains more important than unmeasured micro-optimizations.

## 37. Parallelization: A Partitioning Decision Chart

Suppose you want worker threads/processes to increase throughput. The problem has two keys:

1. **Dedup key**: `(tenantId,eventId)`.
2. **Group key**: `(tenantId,customerId,day)`.

They are **not identical**. One viable strategy:

~~~mermaid
flowchart TD
    A["Input bytes + line offsets"] --> B["Parse / normalize / validate"]
    B --> C["Partition by hash(tenant,eventId)"]
    C --> D["Worker 0: dedup"]
    C --> E["Worker 1: dedup"]
    C --> F["Worker K: dedup"]
    D --> G["Accepted unique events"]
    E --> G
    F --> G
    G --> H["Partial groups by tenant/customer/day"]
    H --> I["Merge bigint totals + canonical sort"]
~~~

Each `(tenant,eventId)` pair **must route to the same owner** within an epoch so every duplicate/conflict is observed together. Once unique accepted events are obtained, they can be shuffled by group key or merged across partial group maps.

### Invariants to Preserve Under Parallelism

- **Output completeness:** each line is classified exactly once.
- **Duplicate ownership:** all copies of the same key reach the same partition.
- **Conflict policy:** "first valid wins" requires a **defined** input order; if workers finish out of order, do not replace source line order with "arrives first at worker" when the contract specifies first source line.
- **Line diagnostics:** errors still carry source line numbers, not worker queue positions.
- **Bounded queues:** queued events/bytes must be capped.
- **Snapshot/commit:** do not publish group totals before the entire batch/window reaches a consistency boundary.
- **Merging:** `bigint` totals are associative, whereas dedup state cannot simply be added like numbers.

### When Conflicts Are Permitted to Occur

A simple protocol is **selecting the valid event with the smallest line number** for a dedup key and recording conflicts for valid events with differing payloads. Workers need source line numbers/offsets, and selection must not depend on network arrival order. Defining this ensures results remain **deterministic with respect to the source** when parallelized.

**Do not use `Promise.all` around a synchronous computation loop and claim CPU parallelism.** Promise coordination can overlap I/O, while worker threads/processes are among the mechanisms for CPU parallelism in Node.js.

## 38. SIMD, ECS, and Locality: Learning Where to Optimize

Within the DOP module, SIMD/ECS are important tools, yet **not every stage of a text ingestion pipeline fits them**.

| Stage | Access Characteristics | Optimization Potential |
| --- | --- | --- |
| UTF-8 decode / JSON parse | Strings, escapes, variable-length structures. | Use an optimized parser; specialized vectorized parsers exist, do not hand-roll SIMD prematurely. |
| Trim/lowercase/ID regex | Strings and characters, validation. | Cache rules, avoid redundant normalization, batch validation if beneficial. |
| Amount parse | String → `bigint`. | Reduce repeated conversions; keep canonical representation long-term. |
| UTC timestamp validation | Exact date strings. | Explicit-contract parser/validator, avoid `Date` allocation if proven equivalent. |
| Dedup Map | Hash/key lookup, random memory access. | Dictionary/interning, partition by key, reduce contention. |
| Group Map | Hash aggregation and `bigint`. | Partition/batch aggregation; memory scales with key cardinality. |
| Scan numeric canonical columns | Contiguous primitive data. | SoA/cache/SIMD if types and operations allow. |
| ECS world query | Entities/components by archetype/chunk. | Iterate only required components, batch traversal. |

### Why Isn't ECS a Natural Layout for a Transaction Log?

ECS shines when **many entities have component sets changing over time** and systems frequently process entities sharing components. A transaction log is **a stream of events**; forcing ECS just to store `eventId`/`customerId` can introduce unnecessary entity lifecycles, indices, and structural mutations.

However, the same mindset of selecting **used columns, batch processing, avoiding duplicate objects, and maintaining persistent identity** applies well to ingestion/analytics.

### Measure Before Refactoring

If a profiler shows 60% of time in `JSON.parse` and only 5% in aggregation, converting only the group Map to SoA is unlikely to yield a large system-wide speedup. If the bottleneck is **high group cardinality**, dictionary key design/caching/partitioning may matter more than vectorizing addition.

## 39. A Reproducible Benchmark Harness

Do not paste this into the main program in sections 13–18; this is a suggestion for a **separate benchmark** after all tests pass.

~~~javascript
import { performance } from "node:perf_hooks";

function median(samples) {
  const ordered = [...samples].sort((a, b) => a - b);
  return ordered[Math.floor(ordered.length / 2)];
}

function benchmarkIngest(ingest, input, rounds = 9) {
  const baseline = ingest(input);
  const signature = JSON.stringify({
    accepted: baseline.accepted,
    duplicate: baseline.duplicate,
    rejected: baseline.rejected,
    groups: baseline.groups,
    errors: baseline.errors
  });

  for (let warm = 0; warm < 5; warm++) {
    const value = ingest(input);
    if (JSON.stringify(value) !== JSON.stringify(baseline)) {
      throw new Error("Warm-up semantic mismatch");
    }
  }

  const samplesMs = [];
  let consumed = 0;
  for (let i = 0; i < rounds; i++) {
    const begin = performance.now();
    const value = ingest(input);
    const elapsed = performance.now() - begin;

    if (JSON.stringify(value) !== JSON.stringify(baseline)) {
      throw new Error("Output mismatch during benchmark");
    }
    consumed += value.accepted + value.groupCount;
    samplesMs.push(elapsed);
  }
  if (!signature) throw new Error("Missing report");
  return {
    medianMsPerJob: median(samplesMs),
    samplesMs,
    consumed
  };
}
~~~

### Benchmark Scope

Each `ingest(input)` call runs the **full in-memory pipeline**, not measuring SSD file reads. It also runs `JSON.stringify` outside the timed section to **verify output**; verification overhead is excluded from `elapsed`. These figures are for **practicing methodology** only and do not substitute for a calibrated production benchmark suite.

**If two compared versions have different error policies**, timing comparisons are meaningless for "same work." Verify identical JSON-safe outputs, error codes, accepted/rejected counts, and idempotency behavior first.

### Sources of Measurement Noise

- V8 warm-up/tiered optimization, garbage collection, and JIT deoptimization.
- CPU frequency, thermals, OS scheduling, and background processes.
- Input cached across repeated trials.
- Varying `Map`/`string` allocations between iterations.
- Differences in event counts, duplicate ratios, and group cardinality.

Run multiple processes/seeds, test inputs larger than cache, report median/variance, and check peak RSS when making engineering decisions.

## 40. Observing Write/Read Amplification When Persisting Output

Suppose a real system writes:

1. Raw events to a durable log.
2. Canonical events to a DB.
3. Seen keys to an idempotency store.
4. Aggregates to a group table.
5. Search/read cache for a dashboard.

One event can trigger **several distinct writes**. Do not label them "useless duplicate data" before knowing which copies serve audit, recovery, idempotency, or queries. Yet do not let every team add an unconsumed copy either.

### Inventory Exercise

| Data Copy | Role | Retention Period | Authoritative Source? |
| --- | --- | --- | --- |
| Raw immutable log | Replay/audit if policy requires. | Per retention policy. | Can serve as an authoritative durable source. |
| Canonical event table | Validated event state. | Per policy. | Can serve as authoritative source for query layer. |
| Seen ID index | Deduplication. | At least the idempotency window. | Derived/index or transactional authority. |
| Aggregate view | Read model. | Rebuildable from accepted events. | Typically derived. |
| UI cache | Reduce read latency. | TTL/version bounded. | Not an authoritative source. |

If aggregates can be rebuilt from canonical accepted events, define **rebuild procedure, log offsets, and versions**, rather than opening ad-hoc write paths that create two conflicting sources of truth for group state.

## 41. Debugging via Per-Stage Traces

When a report is wrong, do not immediately tweak `aggregateEvent` without locating where the bug happened. Trace one concrete event:

~~~text
Input line 87
  |
  +-- parse: success?
  |
  +-- normalize: what did ID/kind become?
  |
  +-- validate: what are amountCents and day?
  |
  +-- dedup: which key? did it match an earlier ID?
  |
  +-- aggregate: which group key? correct sale/refund sign?
  |
  +-- report: was the group filtered or misordered?
~~~

An investigation guide:

| Symptom | Likely Cause | Test to Add |
| --- | --- | --- |
| Fewer accepted than valid inputs | Validator too strict or wrong dedup policy. | Schema-valid fixtures on every boundary. |
| Same event counted twice | Dedup state reset across batches or key missing tenant. | Duplicates across batches/orders. |
| Two tenants merged | Group key missing tenant. | Two tenants sharing customerId/day. |
| Group day off by one day | Using local time or wrong timezone conversion. | Data near 00:00 UTC. |
| Net increases after refund | Wrong sign applied to refund. | Standalone refund yielding negative net. |
| Totals off by a few cents | Using binary64 and rounding at the end. | 0.10, 0.20, many transactions, large values. |
| JSON output fails | Unserialized `bigint`. | Assert `JSON.stringify(report)`. |
| Output changes on permuted input | First-wins conflict, float reduction, ordering differences. | Separate no-conflict and conflict tests. |
| OOM despite few groups | `seen`/input/errors retaining too much data. | Large file, measure heap/retained data. |
| Unexpected duplicate count | ID normalization or fingerprint missing a field. | Canonical and conflict variants. |

### Safe Trace Collection

In test environments, per-stage diagnostics can be generated freely. In production:

- Use `line/offset`, error codes, schema versions, and scoped correlation IDs.
- Avoid logging `amount`, `customerId`, or raw events without authorization/need.
- Keep metrics aggregated to avoid unbounded cardinality.
- Enforce retention and access control on error/quarantine files.

**Never turn a generic `INVALID_DATA` error code into 10 lines of raw logs containing sensitive data** merely for debugging convenience.

## 42. Extending to Transactional Ingestion

When ingesting into a DB, two writes are coupled:

1. Recording the event ID + canonical payload as accepted.
2. Updating the group or an outbox event for the read model.

They require an explicit **consistency boundary**. Conceptually:

~~~text
BEGIN TRANSACTION

  Validate canonical event.
  Attempt to insert (tenantId,eventId) into accepted_events.

  if ID absent:
      Insert event + apply aggregate delta (or write outbox).
  else if payload fingerprint identical:
      Record idempotent duplicate, do not aggregate.
  else:
      Reject as conflict, do not aggregate.

  Advance compatible source checkpoint if appropriate.

COMMIT TRANSACTION
~~~

**Writing two consecutive SQL statements is not atomic** unless executed in the same transaction with proper isolation. And **`ON CONFLICT DO NOTHING` alone can mask a conflicting payload**, because it only knows the unique key exists without verifying payload equivalence.

### When the Read Model Lives in Another System

If the aggregate/search index resides in a separate DB/service, a source DB transaction typically cannot update both atomically without distributed transaction protocols. A common design:

- Write the accepted event and an **outbox record in the same source transaction**.
- A publisher relays the event to the messaging system.
- Consumers apply updates with idempotency, checkpoints, and proper ordering.
- Periodic reconciliation between source and read model.

**Transactional outbox does not automatically guarantee exactly-once delivery.** Consumers must still tolerate redelivery, crashes after apply before ACK, and log/index lag.

## 43. Business Extensions That Cannot Be Inferred from Initial Data

If the lab evolves into a real product, the schema may need:

| New Requirement | What Must Be Added? | What Must Not Be Done? |
| --- | --- | --- |
| Multiple currencies | `currency`, fraction digits/rules, group or conversion policy. | Directly add USD, VND, and JPY. |
| Refunds tied to original transaction | `originalEventId`, verify sale exists and remaining refundable amount. | Treat every standalone refund as valid. |
| Transaction amendments | Event version/correction ID and state transitions. | Re-send same `eventId` with new amount and last-write-wins. |
| Store-timezone business day | IANA timezone, DST rules, event-time conversion. | Use the server's timezone. |
| Late-arriving events | Watermark/window/restatement policy. | Silently drop old events without a contract. |
| Anti-fraud / authorization | Auth source, tenant permissions, audit. | Trust `tenantId` inside payload as proof of access. |
| Strict duplicate JSON keys | Parser detecting duplicate keys. | Assume `JSON.parse` rejects them automatically. |
| Confidential data | Encryption, retention, logging redaction. | Dump full raw input into standard logs. |
| FX / taxes | Precision, rounding stage, versioned rates. | Multiply binary64 and round arbitrarily at the end. |
| Real-time SLAs | Backpressure, queues, retries, lag metrics, recovery. | Hold an unbounded array of events in RAM. |

**Contract extensions must come with migrations and tests.** Do not just add fields to the report. Know which raw schema version was parsed, which canonical events remain compatible, and how to rebuild old aggregates when policies change.

## 44. Practice Exercises

Each exercise should include a short description, expected test, and explanation of why the result holds. Work on a personal copy of `ingest-lab.mjs`.

### Exercise 1 — ID Normalization

Input has `tenantId=" Foo_Bar "` and `tenantId="foo_bar"`. Determine the canonical result and write an assertion.

**Answer:** Both normalize to `foo_bar` per ASCII trim/lowercase rules; if within the same namespace, they group under the same tenant.

### Exercise 2 — First-Character Check

Is `customerId="9abc"` accepted? Write a test using `expectRejected`.

**Answer:** No. The regex requires starting with `[a-z]`. If business rules allow digit-starting IDs, update the **contract and tests**, do not simply drop validation.

### Exercise 3 — ID Length

Generate a 32-character ID and a 33-character ID, both starting with an ASCII letter. Result?

**Answer:** 32 characters can be valid; 33 is rejected with `INVALID_ID`. `{0,31}` counts **the remaining characters after the first letter**.

### Exercise 4 — String vs. Number Amount

Why is `"amount":12.50` rejected while `"amount":"12.50"` is accepted?

**Answer:** The schema mandates a decimal string so regex validation applies accurately, rejecting coercion from binary64 JSON numbers.

### Exercise 5 — Leading Zeros

Input `"amount":"01.00"` is rejected. Explain why leading zeros are not automatically stripped.

**Guidance:** The contract defines an explicit canonical string; if producers send leading zeros, add a tested normalization rule rather than masking producer bugs.

### Exercise 6 — Refund Making Net Negative

Given a group with only one refund `"0.50"` and no sales, what is `netCents`?

**Answer:** `"-50"`, `refundsCents="50"`, `grossSalesCents="0"`. This is the lab's summation behavior; production business logic may reject refunds without an original sale.

### Exercise 7 — Precision on Large Numbers

Two sales, each `"9999999999.99"`, in the same group with different `eventId`s. Total gross?

**Answer:** `"1999999999998"` cents. `bigint` preserves the value without converting to `number` before serialization.

### Exercise 8 — Nonexistent Date

Compare `2024-02-29T12:00:00Z` with `2026-02-29T12:00:00Z`.

**Answer:** 2024 is a leap year so it is valid; 2026 is not a leap year so it is invalid.

### Exercise 9 — Day Boundary

Two events at `23:59:59Z` and the following `00:00:00Z`, same tenant/customer. How many groups?

**Answer:** Two groups if they fall on two different UTC dates and both events are valid and unique.

### Exercise 10 — Differently Formatted Duplicate

An event has `"amount":"1.2"` and is resent with `"amount":"1.20"`, with all other fields equivalent after normalization. Is this treated as a conflict?

**Answer:** No. Both parse to `120n`, yielding identical canonical fingerprints; `duplicate` increments without adding to totals.

### Exercise 11 — Conflict

Two events share tenant/`eventId` with amounts `"1.20"` and `"1.30"`. When processed in this order, what happens?

**Answer:** The first line is accepted; the second is rejected with `CONFLICTING_DUPLICATE_ID`. Reversing order changes which record wins under **first-valid-event-wins**, so the pipeline is not permutation-invariant when conflicts exist.

### Exercise 12 — Tenant Scope

Both tenants `acme` and `beta` have `eventId="ord-1"`. How many events are accepted if both are valid?

**Answer:** Two, because the dedup key is `(tenantId,eventId)`, not `eventId` alone.

### Exercise 13 — Malformed JSON Line

NDJSON has three lines: valid, malformed JSON, valid. What counters does best-effort produce?

**Answer:** `accepted=2`, `rejected=1`, `duplicate=0` if the two valid events have distinct keys; syntax error carries the exact line number.

### Exercise 14 — Empty Source

Input contains only blank lines. What are `groups`, `accepted`, and `rejected`?

**Answer:** `[]`, `0`, `0`. Blank lines are not rejected events under lab policy.

### Exercise 15 — Unknown Field

A producer adds `"currency":"USD"`. Under the lab's strict schema, how must it be handled?

**Answer:** `UNKNOWN_FIELD`. To support multi-currency, update schema/parser/group policies and tests rather than silently ignoring `currency`.

### Exercise 16 — Cross-Batch Idempotency

Event X appears in batch 1 and again in batch 2. Both batches call `ingestNDJSON` separately. What goes wrong?

**Answer:** Each call creates a fresh `seen` map so X is accepted twice. Use shared/persistent dedup state or a partitioning/uniqueness protocol.

### Exercise 17 — Reordering Input

For a valid, unique, conflict-free event set, does reversing line order change `groups`?

**Answer:** No, because totals use `bigint` and output is sorted by keys. `errors`/line numbers can change if errors exist, so properties must compare under appropriate preconditions.

### Exercise 18 — Source Time and UTC

A producer sends `2026-12-02T01:00:00+07:00`, while the lab schema only allows `Z`. Which day should the system accept and group into?

**Answer:** Under the current contract it must **reject**. If offset support is added, parse the exact instant and explicitly define whether grouping uses **UTC day or business day**.

### Exercise 19 — Why O(N) Memory?

One million unique events land in a single group. Why can the heap still grow large even though the group map is tiny?

**Guidance:** `seen` retains roughly one million keys/fingerprints, plus the materialized input string and line array; a small `groups` map does not dominate total memory.

### Exercise 20 — Counting Bytes vs. Rows Only

Two files both have 10,000 lines; file A has 100 bytes/line, file B has 10,000 bytes/line. Can they be compared solely via "rows/s"?

**Answer:** No. Track bytes processed/s, line length distributions, parse cost, and peak memory; `MAX_LINE_CHARS` will also reject file B if lines exceed the threshold.

### Exercise 21 — Safe Parallelization

Recommend a dedup partition key: `tenantId`, `eventId`, or `(tenantId,eventId)`?

**Guidance:** Hashing the **`(tenant,eventId)` pair** routes all duplicates to the same owner. Partitioning by tenant alone also preserves correctness, yet risks severe skew if one tenant dominates traffic.

### Exercise 22 — Checkpoint

A process commits aggregates and crashes before ACK, then the source replays 100 events. What prevents double-counting?

**Guidance:** Durable dedup/idempotency state **atomic with effect commits**, or an event log and read model with an idempotent replay protocol. An in-RAM Map is insufficient.

### Exercise 23 — System Errors vs. Data Errors

If `aggregateEvent` accidentally throws `TypeError` due to a code bug, should that line be logged as `INVALID_AMOUNT` and processing continue?

**Answer:** No. That is a programming/system error requiring failure and investigation; never disguise it as a data rejection that silently drops lines.

### Exercise 24 — Refactoring to SoA

Sketch a columnar layout for canonical events using dictionary codes for tenant/customer/day, kind mask, and amounts. What new costs must be measured?

**Guidance:** Dictionary maps, encoding, capacity growth, conversion, typed-array bounds/overflow, index updates, cache locality, GC, and peak memory. Keep it only if end-to-end workloads improve and all outputs match.

### Exercise 25 — Mutation Testing for Bugs

Intentionally edit `aggregateEvent` so the `refund` branch adds to `net` instead of subtracting. Which test fails immediately?

**Answer:** The happy-path fixture with sale 12.50 and refund 2.25 expecting `netCents="1025"`; the `net=gross−refunds` invariant fails as well.

### Exercise 26 — Architecture Decision

A system receives 500,000 events/day (98% valid, 1% duplicate, 1% invalid), 100,000 group keys, with a 5-second dashboard freshness SLA. Plan the transition from in-memory file processing to a streaming service.

**Guidance:** Streaming UTF-8 with byte limits, persistent validation/dedup, checkpoints, batch apply, bounded queues, p95 latency tracking, group state store, quarantine/retry, schema versions, lag metrics, reconciliation, and replay/crash tests. Choose trade-offs from real measurements and budgets rather than adding `readline` and calling it done.

## 45. Lab Grading Rubric (100 Points)

Points are awarded solely on **verifiable results**, not line counts or claims of "already optimized."

| Category | Points | Required Evidence |
| --- | ---: | --- |
| **Data contract** | 15 | Explicit schema, ID namespaces, UTC timestamps, decimal amounts, and error codes. |
| **Normalize** | 10 | Performs only contract-permitted transforms; no silent coercion; tested. |
| **Validation** | 15 | Checks types, IDs, amounts, timestamps, missing/unknown fields, and boundaries. |
| **Dedup + conflict** | 15 | Tenant namespace, canonical fingerprint, duplicates not recounted, conflicts explicit. |
| **Accurate aggregation** | 15 | `bigint` cents, refund signs, grouped keys, sorted report, invariants. |
| **Automated testing** | 15 | Happy path, bad inputs, duplicate, conflict, 2 tenants, leap day, empty. |
| **DOP data flow** | 10 | Stage separation, explicit ownership/lifetime, no wasteful intermediate arrays. |
| **Operations/performance analysis** | 5 | Notes in-memory limits, streaming/dedup, memory, and fair benchmarks. |
| **Total** | **100** | |

### Critical Failures

These issues fail their corresponding section even if the program throws no exceptions:

- Summing with `number` and rounding only at output without checking monetary error.
- Re-counting valid duplicates.
- Merging events from different tenants.
- Accepting nonexistent dates due to parser rollover.
- Treating normalized IDs as proof of authorization.
- Dropping malformed lines without letting users know the report lost rows.
- Claiming **"exactly once end-to-end"** based solely on an in-RAM `Map`.
- Resolving conflicting event payloads into one "valid" version based on unspecified thread timing.

### Completion Levels

- **Basic:** program runs on the 7 sample lines, produces 3 groups, and reports accurate counters/errors.
- **Proficient:** adds boundary tests, conflict-free permutations, cross-batch duplicate awareness, and golden amount cases.
- **Advanced:** byte-bounded streaming, persistent dedup/checkpoints, multi-distribution benchmarks, and replay/recovery capabilities.

Learners are not required to implement their own database or message broker to satisfy the core goals of this lab.

## 46. Pre-Conclusion Pipeline Verification Checklist

### Contract and Normalization

- [ ] Every field has an explicit **type, domain, and identifier scope**.
- [ ] ID/`kind` normalization applies only **contract-approved transforms**.
- [ ] No `String(x)` or `Number(x)` coercion on arbitrary raw input.
- [ ] Canonical UTC timestamps, nonexistent dates, and unsupported offsets are handled properly.
- [ ] Amount strings parse **exactly** into integer cents.
- [ ] Strict schema explicitly governs missing and unknown fields.

### Deduplication and Aggregation

- [ ] Tenant is included in both dedup and group keys.
- [ ] Canonical duplicates do not add to totals again.
- [ ] Same-key conflicts with differing content emit an error code.
- [ ] Refunds increase `refundsCents` and decrease `netCents`.
- [ ] Every group satisfies `net = gross−refunds`.
- [ ] `bigint` outputs are serialized to strings without precision loss.
- [ ] Group ordering is deterministic, independent of Map insertion order.
- [ ] Error rows report line number and code without over-logging raw input.

### Testing and Safety

- [ ] Golden fixtures have **independent expected outputs** and automated tests.
- [ ] Tests cover empty input, single line, multiple tenants, date boundaries, and amount boundaries.
- [ ] Tests cover canonical duplicates and payload conflicts.
- [ ] Permutation properties are applied under **conflict-free preconditions**.
- [ ] System errors are not masked as data errors.
- [ ] In-memory limits, input bytes, and resource caps are identified.
- [ ] Policies exist for failed/incomplete events before publishing reports.

### DOP Design, Operations, and Performance

- [ ] Raw, normalized, canonical, dedup state, and aggregates have explicit **lifetimes/owners**.
- [ ] No unconsumed AoS/SoA copies or raw event arrays are retained.
- [ ] Batching/parallelism **does not break dedup** across scopes.
- [ ] Streaming includes backpressure/timeouts/cancellation and appropriate line limits.
- [ ] Restarts/replays have durable idempotency/checkpoints if promised by the system.
- [ ] Benchmarks compare only **identical data, semantics, and operation counts**.
- [ ] Reports include data-quality metrics (errors/duplicates) alongside time/memory.
- [ ] Does not assume switching to SoA or SIMD automatically speeds up JSON parsing.
- [ ] Recovery, reconciliation, and schema versioning are planned before production rollout.

## 47. Summary

In this lab, you built a pipeline with well-defined semantics:

\[
\text{NDJSON}
\xrightarrow{\text{parse}}
\text{unknown}
\xrightarrow{\text{normalize}}
\text{canonical strings}
\xrightarrow{\text{validate}}
\text{domain events}
\xrightarrow{\text{dedup}}
\text{unique events}
\xrightarrow{\text{aggregate}}
\text{report}.
\]

Key takeaways:

1. **Normalization is a contract-defined transformation, not "patching things through."** Only trim/lowercase specified fields and scopes; never arbitrarily alter amounts, timezones, or security IDs.
2. **Validation is the trust boundary.** A parsed JSON object is not yet a domain event; timestamps, amounts, namespaces, and types must be verified.
3. **Money requires exact representation.** `bigint` cents allow addition/subtraction and total merges without binary64 rounding, though serialization and currency separation remain required.
4. **Idempotency is scoped.** `seen` inside one job handles duplicates within that job, not crashes, replays, or multiple workers.
5. **Deduplicate before aggregating.** That boundary ensures each canonical event is counted at most once; conflicts must be recorded rather than silently picking one version.
6. **Aggregates require explicit grouping keys.** A valid report needs tenant, customer, and UTC day—not a single system-wide number that hides mapping bugs.
7. **Every intermediate state needs a reason to exist.** Small pure parse/normalize/validate functions and short-lived temporaries limit hard-to-track mutation; SoA/batching can be added when profiling shows benefit.
8. **Streaming and batching carry trade-offs.** They reduce input buffers or overhead, yet do not automatically solve job-wide dedup, persistence, ordering, backpressure, or transactions.
9. **Correctness precedes performance.** Golden tests, invariants, metamorphic properties, boundary errors, and replay tests must hold when refactoring layouts or parallelizing.
10. **Production requires additional limits and protocols.** Byte caps, authorization, schema versions, transactional acceptance, checkpoints, reconciliation, and lag monitoring go beyond an in-memory runner.

**Final check:** When receiving one million lines from multiple sources, can you explain and prove **the rules turning raw input into domain events, how invalid inputs are rejected, how double-counting is prevented, how totals are computed accurately, how failures are reproduced, and how intermediate data is reduced without changing results**?
