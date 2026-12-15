# Range limit in Input Validation: controlling value domains at trust boundaries

In applications, untrusted input may represent product quantities, result pages, report time spans, content length, list item counts, or file sizes. If an application checks only type without controlling **value range** (range limit), data can trigger business logic errors, numeric overflows, resource-heavy queries, excessive memory allocation, or cause the system to process unintended combinations.

Within **Application Security – Injection Prevention**, range limits are an **input validation** layer intended to constrain data before it reaches components with authority to interpret or execute. However, range limits **do not independently prevent SQL injection, command injection, XSS, or prompt injection**: a short string can still contain dangerous syntax. Injection defenses at the point of use—such as parameterized queries, non-shell APIs, output encoding, and permission checks—remain mandatory.

This lesson focuses on how to select, enforce, and test range limits accurately, consistently, and defensibly.

## 1. Learning Objectives

After studying this lesson, you will be able to:

- Distinguish checks for **type**, **format**, **range**, **cross-field relationships**, and **business authorization**.
- Define appropriate limits for numbers, strings, arrays, dates/times, request sizes, object depths, and processing steps.
- Spot range check bugs caused by type coercion, negative signs, unsafe integers, rounding, Unicode, normalization, and unit mismatches.
- Design layered limits across APIs, parsers, domain/services, databases, and asynchronous jobs.
- Apply range limits without mistaking them for mechanisms that separate data from syntax in SQL, HTML, shell, or LLMs.
- Write boundary value tests and tests detecting resource exhaustion behaviors.

## 2. What is a range limit?

A **range limit** is a constraint requiring an input to lie within a predefined domain, which may be a continuous interval or a finite set of values.

For item quantities, a rule might be:

\[
1 \leq \text{quantity} \leq 1000
\]

For API page size:

\[
1 \leq \text{pageSize} \leq 100
\]

For report query time span:

\[
0 \leq \text{endTime} - \text{startTime} \leq 90\ \text{days}
\]

These rules are only **examples**. Real thresholds must derive from business requirements, processing capacity, data models, API contracts, and limits of dependent services.

### 2.1. Distinguishing validation layers

| Check type | Question addressed | Example |
| --- | --- | --- |
| Data type | What type is the value? | **quantity** must be an integer |
| Format/syntax | Does the value have the right structure? | Order code matches pattern or date follows ISO 8601 |
| Range limit | Is the value within allowed thresholds? | **quantity** from 1 to 1000 |
| Correlation check | Are fields valid when considered together? | **startAt** before **endAt**, span no more than 90 days |
| Business semantics | Does the value fit system state? | Quantity does not exceed sellable stock |
| Authorization | Is the caller allowed to perform this action? | Account is permitted to view reports for that tenant |
| Sink safety | How is the data used? | Queries use parameters; HTML uses output encoding |

A request may pass all quantity checks yet still lack permission to update an order. Conversely, a request sent by an administrator may contain values that overload the parser or database. Different control layers solve different problems.

### 2.2. Lower, upper, inclusive, and exclusive bounds

Explicitly document whether rules permit boundary values:

| Rule | Notation | Example |
| --- | --- | --- |
| Closed interval | **[min, max]** | Age from 0 to 120, including 0 and 120 |
| Open interval | **(min, max)** | Value must be strictly greater than 0 and less than 1 |
| Half-open interval | **[start, end)** | Start timestamp included, end timestamp excluded |
| Discrete set | **{10, 25, 50, 100}** | API-published pageSize choices |

For time intervals, the **[startAt, endAt)** model is often convenient for time-based pagination and non-overlapping reports, but it must be explicitly published in the contract. Never switch from closed to half-open intervals in one service without updating its callers.

## 3. Why do range limits matter in injection prevention?

Injection occurs when untrusted data is interpreted as **syntax or instructions** by a target component. Range limits narrow the input domain and curb type errors, sizes, and processing costs; however, they do not alter how a sink parses syntax.

Consider two examples:

~~~typescript
// Length limits do not make SQL string concatenation safe.
if (orderId.length <= 40) {
  await db.query(
    "SELECT * FROM orders WHERE external_id = '" + orderId + "'"
  );
}

// Query structure must be fixed, with values bound separately.
await db.query(
  "SELECT * FROM orders WHERE external_id = $1",
  [orderId]
);
~~~

A sufficiently short string can still contain characters that alter query structure. Conversely, when a query is already parameterized, limiting **orderId** length still adds value: it prevents out-of-contract data, overly heavy queries, abnormal storage usage, and unpredictable error responses.

Proper relationship between layers:

~~~mermaid
flowchart TD
    A["Untrusted input<br/>API, form, file, partner, queue"] --> B["Limit bytes, element count,<br/>timeout at ingress/parser"]
    B --> C["Parse and validate type/format"]
    C --> D["Range limits and cross-field relationships"]
    D --> E["Check permissions and business rules"]
    E --> F["Valid domain values"]
    F --> S1["SQL/NoSQL:<br/>parameterization, allowlist"]
    F --> S2["Shell/process:<br/>separate argument APIs"]
    F --> S3["HTML/template:<br/>encoding, fixed templates"]
    F --> S4["LLM/agent:<br/>data separated from instructions, least privilege"]
~~~

Limits should be enforced **at ingress** to avoid wasted work and **at consumption points** so each service does not blindly trust that an upstream layer validated correctly.

## 4. Types of ranges to define

### 4.1. Numeric values

Common numeric values include **quantity**, **price**, **percentage**, **page**, **offset**, **retryCount**, **rating**, and **priority**. A complete numeric rule should answer:

1. Is this an integer, decimal, or arbitrary-precision integer?
2. Are negative numbers, 0, decimals, scientific notation, or leading **+** signs accepted?
3. Are minimum/maximum bounds inclusive?
4. What is the unit: VND, cents, bytes, milliseconds, or seconds?
5. Can values cause numeric overflow in the programming language, database, or downstream APIs?
6. When bounds are exceeded, is the input rejected or is there a published rounding/throttling rule?

For example, **pageSize = -1** may accidentally be interpreted as "unlimited" in some libraries; **pageSize = 1000000000** can generate heavy queries; **quantity = 0** may be valid in a cart edit operation but invalid in an add-item operation. Thresholds cannot be chosen from field names alone without considering context.

### 4.2. String length

The lengths of **username**, **searchTerm**, **filename**, **description**, **filterExpression**, or **prompt** should be evaluated across multiple metrics:

| Measurement | Needed when | Common pitfall |
| --- | --- | --- |
| Bytes after UTF-8 encoding | HTTP bodies, DB byte limits, queues, storage | A single Unicode character can occupy multiple bytes |
| UTF-16 code units | JavaScript **String.length** API | Characters outside the BMP can take two code units |
| Unicode code points | Technical constraints per Unicode character | One visible character may span multiple code points |
| Grapheme clusters | Displayed character limits in UI | Combining marks and ZWJ emojis complicate counting |
| Length after normalization | Comparing IDs or normalized text | Normalization/trimming can change check outcomes |

Example in JavaScript:

~~~javascript
const value = "😀";
console.log(value.length);                  // 2 UTF-16 code units
console.log([...value].length);             // 1 Unicode code point
console.log(Buffer.byteLength(value, "utf8")); // 4 bytes
~~~

If the contract specifies **at most 200 UTF-8 bytes**, checking only **value.length <= 200** is insufficient. If the limit is "200 visible characters," an appropriate grapheme-counting algorithm is needed; do not substitute byte length.

### 4.3. Element counts and depth

For JSON, lists, and nested data, limit:

- Field counts and element counts of objects/arrays.
- Size of each element and total payload size.
- Structural depth; node, link, or edge counts if representing graphs.
- Number of sub-requests spawned after expansion.
- Number of filter conditions, values in an **IN** clause, or batch IDs.
- Number of files, parts, fields, and total multipart bytes.

A list of 100 items where each item holds a 100-item list yields 10,000 actual items. With recursive processing or combinatorial multiplication, capping only the outer array length is insufficient.

### 4.4. Time ranges

Fields like **from**, **to**, **expiresAt**, **createdBefore**, and **retentionDays** must account for:

- Valid ordering of start and end timestamps.
- Maximum query span, such as 90 days.
- Time zones and conversion to UTC.
- Values too far in the past or future.
- Calendar day semantics versus fixed duration: "1 day" in local calendar time may differ from 24 hours across daylight saving transitions.
- Precision in seconds, milliseconds, or microseconds across participating systems.

If business logic requires "90 calendar days," do not silently substitute **90 × 24 hours**. The API must explicitly specify the type of interval measured.

### 4.5. Resource and workload limits

Safe range limits typically work alongside quotas, rate limits, and timeouts:

| Resource | Example limit | Additional protections |
| --- | --- | --- |
| Request body | 64 KiB for search JSON | Edge/server limit before parsing |
| File upload | 5 MiB per file | Total body, part count, streaming, and concurrency |
| Query results | Max 100 records/page | DB query timeout, indexes, pagination |
| Batch IDs | Max 200 IDs/request | Limit total bytes and sub-queries |
| Regex/filter | Expression length and condition count | Safe parser, avoid high-complexity regex |
| Sync job | Max 1,000 records per batch | Queue quota, timeout, backpressure |
| Decompression | Total bytes, entry count, depth | Sandbox and archive path checks |

A fixed limit on the request does not guarantee the work is cheap. A small request can trigger a full table scan or huge expansion; measure **cost at execution time**.

## 5. Standard validation order and key decisions

An appropriate pipeline for untrusted input:

1. **Enforce resource limits early:** body size, timeouts, part counts, and concurrent requests before buffering everything in RAM.
2. **Parse per agreed format:** JSON, form, CSV, multipart, or other protocol; reject malformed syntax.
3. **Validate types and structure:** numbers must be numbers, strings must be strings, objects cannot masquerade as strings.
4. **Normalize intentionally:** e.g., trim search keywords; never automatically trim or alter Unicode on values requiring exact byte preservation.
5. **Validate ranges:** min/max, lengths/bytes, element counts, depth, time windows, and cross-field relationships.
6. **Validate business logic and permissions:** object belongs to caller, state is allowed, quantity does not exceed quota/stock.
7. **Apply sink safety:** bind data into SQL, escape for the exact HTML context, or pass as separate arguments to processes; never concatenate into syntax.
8. **Defend downstream:** DB constraints, service limits, timeouts, and quotas to guard against discrepancies across call paths.

Not every step can wait until the end of the pipeline. Quotas such as **request body**, **multipart part count**, and **decompression budget** must be enforced while reading/decoding because data can exhaust resources before reaching business validation.

### Normalize before or after checking?

Suppose **searchTerm** allows trimming whitespace:

- Before trimming, enforce a **hard byte limit** to avoid ingesting enormous strings.
- After trimming, check **min/max** per the API's published semantics.
- If another transformation can lengthen the string or alter its meaning, re-check affected constraints afterward.

For **identifiers**, normalization must align with the database and protocol signatures. Do not change casing, strip diacritics, URL-decode repeatedly, or trim values used for authentication without a shared specification; differing representations can cause authorization flaws or validation bypasses.

## 6. TypeScript/Express example: limiting page, pageSize, and category

Suppose an API allows querying a list of orders within the same partner under these rules:

| Field | Type | Range | Notes |
| --- | --- | --- | --- |
| **page** | JSON integer | 1 to 100 | 1-indexed pages |
| **pageSize** | JSON integer | 1 to 100 | No "unlimited" mode |
| **category** | Optional string | 1–40 UTF-16 code units after trim; max 80 UTF-8 bytes | Used only as a comparison value |
| **partnerId** | Not read from body | Derived from authenticated caller | Permissions checked on server |

The illustrative snippet uses **Zod** for schema validation, **Express** to ingest JSON, and the **pg** library to run parameterized SQL. The aim is to demonstrate range validation and syntax boundaries; real applications require proper authentication, observability, and error handling.

~~~typescript
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const db = new Pool();

const requestSchema = z.object({
  page: z.number().int().min(1).max(100),
  pageSize: z.number().int().min(1).max(100),
  category: z.string()
    .trim()
    .min(1)
    .max(40)
    .refine((v) => Buffer.byteLength(v, "utf8") <= 80, {
      message: "category exceeds byte limit"
    })
    .optional()
}).strict();

app.post(
  "/api/orders/search",
  express.json({ limit: "16kb", strict: true }),
  async (req, res, next) => {
    const result = requestSchema.safeParse(req.body);
    if (!result.success) {
      return res.status(422).json({ error: "invalid_search_input" });
    }

    // Assumes upstream authn/authz middleware derived
    // partnerId from credentials rather than trusting a body field.
    const partnerId = res.locals.partnerId as string | undefined;
    if (!partnerId) return res.sendStatus(401);

    const { page, pageSize, category } = result.data;
    const offset = (page - 1) * pageSize; // 0..9900 under chosen ranges

    try {
      const rows = await db.query(
        "SELECT id, category, created_at " +
        "FROM orders " +
        "WHERE partner_id = $1 " +
        "AND ($2::text IS NULL OR category = $2) " +
        "ORDER BY created_at DESC, id DESC " +
        "LIMIT $3 OFFSET $4",
        [partnerId, category ?? null, pageSize, offset]
      );

      return res.status(200).json({
        page,
        pageSize,
        items: rows.rows
      });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

**Points to note:**

- **z.number()** rejects numeric strings and other types. The HTTP caller must send a JSON number per contract; never coerce ambiguous strings into numbers automatically.
- **int(), min(), max()** bound page/pageSize. With these small thresholds, numbers remain firmly within JavaScript's safe integer range.
- **.strict()** rejects unknown fields, preventing raw request bodies from flowing into out-of-contract business operations.
- **.trim()** is a business rule specific to category. **max(40)** in JavaScript/Zod measures UTF-16 string length; **Buffer.byteLength** enforces the additional byte limit. Do not call that "40 visible characters."
- The **16kb** parser limit is an early guard; systems still need proxy limits and appropriate quotas/concurrency controls.
- **partnerId** comes from server-side identity. A valid body does not prove permission to view another tenant's data.
- **LIMIT** and **OFFSET** are passed as parameters like ordinary values, not concatenated; category is also parameterized. Bounding page/pageSize prevents queries requesting excessive rows.
- Real queries need appropriate indexes and timeouts. For large datasets, **keyset/cursor pagination** usually avoids deep-offset costs better, though cursors must also be validated for length, structure, permissions, and scope.

**Note:** This is an illustrative example. If using query strings instead of a JSON body, initial values are typically strings; explicit parsing is required, handling repeated query parameters, whitespace, numeric signs, and empty values under a separate contract.

## 7. Beware of type coercion and special numbers

### 7.1. Avoid overly permissive type conversions

JavaScript produces the following results:

~~~javascript
Number("")       // 0
Number("   ")    // 0
Number(true)     // 1
Number("0x10")   // 16
parseInt("12xyz", 10) // 12
~~~

If an API expects a decimal integer from 1 to 100, these conversions can accidentally accept out-of-contract inputs.

For query strings, use a parser with explicit rules:

~~~typescript
function parsePage(input: unknown): number | null {
  if (typeof input !== "string") return null;

  // Accept only ASCII decimal digits, no +/- signs, no whitespace.
  if (!/^[1-9][0-9]{0,2}$/.test(input)) return null;

  const value = Number(input);
  if (!Number.isSafeInteger(value)) return null;
  if (value < 1 || value > 100) return null;

  return value;
}
~~~

This function intentionally rejects **"01"** and **" 1 "**. If the contract wants to accept such forms, state so explicitly and align the parsing flow consistently. After parsing, all downstream consumers should receive the validated domain type rather than re-parsing differently.

### 7.2. NaN, Infinity, and negative numbers

In JavaScript, **NaN**, **Infinity**, and **-Infinity** have type **number** yet are not finite values. Standard JSON does not directly represent these values; however, they can appear from other sources or internal calculations.

~~~typescript
function isAllowedPercentage(value: unknown): value is number {
  return typeof value === "number"
    && Number.isFinite(value)
    && value >= 0
    && value <= 100;
}
~~~

If integers are required, add **Number.isSafeInteger** or an appropriate numeric type. Do not write only **value < min || value > max** and assume everything else is valid: **NaN** fails both comparisons and can slip through faulty checks.

### 7.3. Integers exceeding safe precision

JavaScript Number only represents all integers accurately in the interval:

\[
-(2^{53}-1) \leq n \leq 2^{53}-1
\]

When JSON contains an integer exceeding the safe range, the value may already be rounded during parsing. Calling **Number.isSafeInteger** after JSON.parse rejects unsafe numbers, but cannot recover original digits if the parser already rounded them.

For IDs, smallest monetary units, sequence numbers, or large integers requiring exact preservation, define **decimal digit strings** in the wire format, validate via regex/length, then convert to **BigInt** or an appropriate decimal library and compare at the domain level. Never pass a very large ID through Number and save it back.

### 7.4. Currency and decimals

Using binary floating point for money easily introduces rounding errors; e.g., **0.1 + 0.2** does not equal exact **0.3** in many JavaScript environments. Safe policies may require:

- Accepting money in **minor units** as integers (e.g., VND or cents, depending on currency).
- Or accepting decimal strings with fixed precision/scale, parsed via a decimal library.
- Validating min/max **after converting to the canonical unit**, while checking conversion factors and overflow risk.
- Enforcing additional database constraints, e.g., **NUMERIC(12,2)** and **CHECK** constraints for valid ranges.

Do not automatically round an out-of-contract amount to make it "fit inside the range"; use a published and tested rounding policy.

## 8. Range limits for time and related fields

Suppose a reporting API accepts **from** and **to** as ISO 8601 instants with offsets. Typical rules include:

- Both fields appear together or are both absent per contract.
- Parse into valid instants; reject unrepresentable timestamps.
- **from < to** if a half-open interval requires at least one time unit.
- Span does not exceed 90 days under the agreed definition.
- Timestamps do not fall outside the time window the system is permitted to serve.
- User has permission to view resources/tenants within that range.

Example logic (measuring absolute duration, not calendar days):

~~~typescript
const MAX_WINDOW_MS = 90 * 24 * 60 * 60 * 1000;

function validTimeWindow(from: Date, to: Date): boolean {
  const startMs = from.getTime();
  const endMs = to.getTime();

  return Number.isFinite(startMs)
    && Number.isFinite(endMs)
    && startMs < endMs
    && endMs - startMs <= MAX_WINDOW_MS;
}
~~~

This function does **not yet** verify that input strings follow valid ISO 8601 formatting, restrict permitted date bounds, or check permissions. Those checks belong to other layers. Never mix timestamps in **seconds** with timestamps in **milliseconds**, as a 1,000x discrepancy can invalidate limits or cause wrong expirations.

If the system enforces "at most 90 calendar days" instead of 90 × 24 hours, compare using calendar dates and the time zone specified in the contract.

## 9. Length, Unicode, and avoiding wrong validation order

### 9.1. Count what you actually intend to limit

Consider a comment input policy:

| Policy | Correct measurement |
| --- | --- |
| Max 1 KiB of UTF-8 | **Buffer.byteLength(text, "utf8") <= 1024** |
| Max 100 code points | **[...text].length <= 100**, on valid Unicode input |
| Max 100 displayed graphemes | Use a Unicode grapheme segmenter, e.g., **Intl.Segmenter** when supported |
| Max 100 characters in a **VARCHAR** field | Verify database/driver semantics and specific column type |
| Max 100 UTF-16 units in JavaScript | **text.length <= 100** |

To measure received bytes accurately, consider **raw bytes before decoding** and configure UTF-8 decoders to reject invalid byte sequences. Some string conversions replace malformed byte sequences with replacement characters; checking afterward measures transformed data rather than the original bytes.

### 9.2. Avoid arbitrary truncation

Automatically truncating strings to 100 characters can alter identifier keys, signatures, paths, or authorization conditions. Two distinct names can be truncated to the same name; a query can become something the user did not request. For identifying or security-relevant data, **rejecting with a specific error** is usually easier to control.

For free-form content such as description previews, truncation can be a presentation feature, but it must be a separate step and never replace storage/validation of the original data.

### 9.3. Regex cannot replace all ranges

Regex is useful for restricting character sets and formats, yet complex patterns can perform terribly on long strings. Therefore, cap **bytes and length before running** costly regexes, choose parsers/regexes with safe complexity, and check element counts after parsing.

Do not build regexes from user-submitted strings to run over large data without controls. Limiting **pattern length** alone does not guarantee safety if the pattern structure causes catastrophic backtracking.

## 10. Multi-layer defense and consistency

Validating only on the frontend is insufficient because callers can send requests directly. Validating only at the API gateway is also insufficient if background jobs, internal CLIs, or queue consumers have separate paths.

| Layer | Role of range limits | Example |
| --- | --- | --- |
| Client/UI | Early feedback for users | Allow picking only 1–100 results/page |
| Reverse proxy/ingress | Block oversized/long requests before app | Total body, timeout, rate limit |
| Parser | Control depth/size while decoding | JSON depth, multipart parts, CSV rows |
| API/schema | Reject out-of-contract types and ranges | **pageSize** 1–100 |
| Domain/service | Check correlations and business quotas | Prevent creating batches exceeding quota |
| Database | Maintain data invariants across other write paths | **CHECK (quantity BETWEEN 1 AND 1000)** |
| Worker/downstream | Protect resources at execution point | Query timeout, max messages, max output bytes |
| Syntax-interpreting sink | Context-aware injection defense | SQL parameters, HTML encoding, shell arguments |

Example protecting invariants in PostgreSQL:

~~~sql
CREATE TABLE order_items (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_id bigint NOT NULL,
  quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
  unit_price_cents bigint NOT NULL
    CHECK (unit_price_cents >= 0 AND unit_price_cents <= 100000000)
);
~~~

**CHECK constraints** ensure the database rejects out-of-range values if a write path bypasses the API. However, the DB does not know whether a request caused parsing DoS or whether the user has permission to modify the order; those remain responsibilities of earlier layers.

Quotas must stay aligned across contracts and versions. If an API allows **pageSize <= 100** while a worker processes at most 50, choose a unified threshold or perform controlled batching; never silently drop data or under-process.

## 11. Common mistakes

### 11.1. Limiting only the maximum

Checking **pageSize <= 100** while forgetting **pageSize >= 1** lets 0 or negative numbers enter processing layers. Do not assume the DB or ORM will always reject predictably.

### 11.2. Validating before type conversion

For example, receiving strings, comparing lexicographically, and only then coercing to numbers. Results can differ from numeric comparison; **"100" < "20"** under string ordering in some comparisons. Parse strictly first, then check numbers.

### 11.3. Silent rounding or clamping

Clamping **pageSize = 100000** down to **100** without explicit notice can mask client bugs, yield unexpected responses, and break pagination logic. If an API designs clamping, document it in the contract, align responses, and verify business consequences. For money, quantities, or permissions, out-of-range values should usually be rejected.

### 11.4. Limiting only individual items

An array of 1,000 strings, each 10 KiB, still totals 10 MiB of data plus parsing overhead. Limit **element count, individual element size, total bytes, depth, and processing time**.

### 11.5. Using range as an anti-injection "sanitizer"

A 20-character **searchTerm** can still contain special characters. Length limits, restricting unnecessary characters, and enums narrow inputs, yet cannot replace parameterization/output encoding. Never use range limits as justification for concatenating strings into SQL or commands.

### 11.6. Trusting data validated at a previous hop

A message queue, DB record, or internal file may carry data that traversed multiple services. Consumers must still protect themselves during parsing, resource allocation, and reaching sinks. This is the second-order injection scenario where data stored safely is later concatenated into dangerous syntax.

### 11.7. Forgetting the real cost of a small request

A filter with at most 10 conditions can still trigger a full table scan if indexes are missing. Limiting condition counts must pair with query plans, timeouts, quotas, and backpressure. **Input range** does not equal **execution cost range**.

## 12. Effective Range Limit testing

### 12.1. Boundary value analysis

For the rule **1 <= quantity <= 1000**, the core test values are:

| Test value | Expected result |
| --- | --- |
| **0** | Reject |
| **1** | Accept |
| **2** | Accept |
| **999** | Accept |
| **1000** | Accept |
| **1001** | Reject |
| **-1** | Reject |
| **1.5** | Reject if integers only |
| **"5"** | Reject if contract requires JSON number |
| **null**, object, array | Reject if required field is numeric |

Test precisely at **min - 1**, **min**, **min + 1**, **max - 1**, **max**, and **max + 1**. For open intervals or dates/times, test both endpoints per the chosen inclusive/exclusive semantics.

### 12.2. Parser and system boundary tests

| Category | Test input | Expectation |
| --- | --- | --- |
| Coercion | Empty string, whitespace, hex, scientific notation, plus sign, leading zeros | Accepted/rejected strictly per published format, no loose coercion |
| Special numbers | NaN, Infinity, -Infinity from non-JSON sources | Reject |
| Precision | Very large integers, many-digit decimals | No precision loss, no overflow |
| Unicode | Emojis, combining marks, multi-byte strings | Checked accurately by bytes/code points/graphemes per contract |
| Normalization | Pre/post-trim strings, alternate Unicode forms | No bypasses across layers |
| Resources | Large bodies, deeply nested arrays, oversized batches | Blocked early, no memory exhaustion |
| Time | from > to, equal, exceeding window, differing time zones | Time window rules enforced |
| Permissions | Range-valid request accessing another tenant | Rejected by authorization |
| Injection | Short string with quotes, angle brackets, or odd expressions | Sink does not treat data as syntax |
| Database | Non-API write path attempting out-of-range quantity | Rejected by DB constraint |
| Asynchronous | Ingress-valid input yet worker receives malformed message | Consumer enforces its own limits |

Tests should check side effects: no massive queries, no invalid records, no commands invoked with shell-interpreted strings, no unbounded jobs spawned, and no unauthorized access granted.

### 12.3. Property-based and fuzz testing

For schemas with many fields or nested structures, generate random inputs around thresholds, varying types and nesting to catch bypasses. A worthwhile property to assert: **all accepted inputs satisfy domain invariants**, such as integer pageSize from 1 to 100 and offset not exceeding 9900 under Section 6's design.

Fuzz malformed JSON, multipart payloads, and filters to uncover parser crashes or resource exhaustion. Do not replace targeted business regression tests with fuzzing: both deliberate endpoint-boundary tests and permission-branch tests are needed.

## 13. API review checklist

- [ ] Every input specifies type, value range, and measurement unit.
- [ ] Both lower and upper bounds, inclusivity, and handling of 0, negatives, and decimals are defined.
- [ ] Numeric parsers do not loosely coerce; finite/safe integer or decimal/BigInt types are checked where needed.
- [ ] String limits specify bytes, UTF-16 units, code points, or graphemes.
- [ ] Normalization rules and post-transformation re-checks are consistent.
- [ ] Lists/objects/files cap element counts, depth, total bytes, and processing cost.
- [ ] Time ranges clarify time zones, units, ordering, and endpoint semantics.
- [ ] Domain validation, permissions, and tenant ownership are verified independently.
- [ ] DB constraints, workers, and downstream services uphold key invariants.
- [ ] Inputs reach sinks through dedicated safe mechanisms: parameterized queries, output encoding, non-shell APIs, and least-privilege tools.
- [ ] Boundary tests, Unicode data, overflows, wrong-type payloads, and resource tests exist.

## 14. Self-assessment questions

**Question 1.** An endpoint allows **pageSize** from 1 to 100. If a user sends **"50"** (JSON string) instead of **50** (JSON number), should it be automatically accepted?

**Answer:** It depends on the contract. If the API specifies a JSON number, string types must be rejected; if strings are allowed by contract, a strict decimal parser followed by range checks is needed. Never use loose conversions, as values like empty strings or hex numbers can produce surprises.

**Question 2.** A **comment** field has a limit of 100 characters using **String.length** in JavaScript. A user sends 100 emojis of the same form 😀. Does this match "maximum 100 visible characters"?

**Answer:** For this emoji, each character has a length of 2 UTF-16 units; **String.length** returns 200 even though humans see 100 emojis. If the policy is visible characters, graphemes must be measured; if the policy is UTF-16 code units, 200 exceeds the limit. Clarify the definition.

**Question 3.** An API limits keywords to at most 40 characters. A developer concatenates the keyword into SQL, assuming injection payloads are usually long. Is this approach safe?

**Answer:** Not yet. Payloads that alter syntax can be very short. SQL must use bound parameters, independent of keyword length limits. Range limits protect a different set of properties.

**Question 4.** An API allows up to 100 files per request, up to 5 MiB per file. Should total size also be limited?

**Answer:** Yes. Total data can reach around 500 MiB excluding overhead; body limits, concurrency, memory, disk, processing time, and subsequent decompression/conversion steps must be bounded.

**Question 5.** A request has **from** and **to** in valid ISO 8601 format, 200 days apart. The caller is authenticated and authorized to view reports. Should the query be executed?

**Answer:** If the contract caps spans at 90 days, reject it or require splitting into ranges per published procedures. Authentication and authorization do not replace time range checks or resource limits.

**Question 6.** The server receives **quantity = 1000**, schema-valid, yet available stock is only 20. Can the order be updated to 1000?

**Answer:** Range limits only confirm quantity falls within technical bounds. Business rules for stock, order status, quotas, and caller permissions must also be checked; for concurrent updates, use transactions or appropriate synchronization mechanisms.

## Conclusion

**Range limits define the data domain and cost an application is willing to process.** An effective limit specifies type, unit, min/max, length, element count, time interval, and point of enforcement. Check early to protect parsers/resources, check semantics and permissions in the domain, enforce invariants downstream, and keep separating data from syntax at each sink. In doing so, input validation helps reduce risk in injection-prevention architectures without creating a false sense of security from length or value bounds alone.
