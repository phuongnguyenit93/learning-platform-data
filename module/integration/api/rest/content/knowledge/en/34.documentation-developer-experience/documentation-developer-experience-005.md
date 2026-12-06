# Documenting Pagination, Time, Numbers, and Null Values

A REST API can be valid HTTP and valid JSON and still cause integration bugs if the documentation fails to specify whether `page=1` is the first or second page, which time zone `2026-11-18T09:30:00` belongs to, whether `9007199254740993` can be read accurately by JavaScript, or whether `address: null` means "clear the address" or "keep it unchanged". These bugs rarely appear in happy-path tests; they surface under large datasets, time-zone shifts, retries, or client upgrades.

Within the **Documentation and Developer Experience** chapter of the `INTEGRATION_API_REST` module, this lesson teaches **writing an executable and testable data contract**. The focus is on four convention groups that must stay consistent across URIs, HTTP, OpenAPI, JSON, Java/Spring, databases, and SDKs: **pagination, time, numbers, and null values**. Examples use an order management API, though the principles apply to any resource.

After this lesson, learners can design documentation that lets clients answer for themselves: which requests are valid; what units data uses; how missing values are represented; what to do on the final page; when a change is a breaking change; and which tests guard those commitments.

## 1. Turn Conventions into a Public Contract

**Never make clients guess from a single JSON sample.** Open the API reference with a shared conventions table, then document exceptions right on each operation.

| Aspect | Illustrative cross-cutting convention | What to document |
| --- | --- | --- |
| Lists | `page` starts at **0**, `size` defaults to **20**, max **100** | Valid range, default sort order, empty pages, metadata |
| Ordering | `createdAt DESC, id DESC` | Tie-breaker so two items with the same timestamp never swap order |
| Page links | `hasNext` and `links.next` | When link is null/absent, how filters are preserved |
| High-volume APIs | Optional **cursor** with `limit`, `after` parameters | Do not mix cursor and page on the same request |
| Instants | RFC 3339 string with offset, **response normalized to UTC** with `Z` | Examples, precision, time type, parsing rules |
| Calendar dates | `YYYY-MM-DD`, **do not auto-attach a time zone** | Birthdates, start/attendance dates—not instants |
| Durations | ISO 8601, e.g. `PT15M`; or numeric with explicit unit in field name | Never use bare numbers without knowing seconds vs. milliseconds |
| Quantities | JSON integer with business bounds | Negative/0/maximum values, overflow |
| Money | `amountMinorUnits` per currency code; or clearly specified **decimal string** | Currency, precision, rounding, range |
| Identifiers | String, even when the database ID is `BIGINT` | Never use JSON numbers for IDs exceeding JavaScript limits |
| Missing / null fields | Distinct semantics for **response**, **POST**, **PUT**, **PATCH** | Never treat missing and null identically everywhere |
| Contract errors | 400/422/409/415 per conventions with `application/problem+json` | Stable error codes and examples |

The numbers above are **design decisions for the example API**, not a REST rule forcing every system to pick 0-based pages or max size 100. A product may choose differently, provided it publishes the choice once, applies it consistently, and tests it.

### List Contract Example

~~~http
GET /v1/orders?page=0&size=2&status=CONFIRMED HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {
      "id": "order-102",
      "createdAt": "2026-11-18T09:15:30.123Z",
      "status": "CONFIRMED",
      "totalMinorUnits": 125000,
      "currency": "VND",
      "note": null
    },
    {
      "id": "order-101",
      "createdAt": "2026-11-18T09:15:29.500Z",
      "status": "CONFIRMED",
      "totalMinorUnits": 98000,
      "currency": "VND",
      "note": "Deliver during business hours"
    }
  ],
  "page": 0,
  "size": 2,
  "hasNext": true,
  "links": {
    "next": "/v1/orders?page=1&size=2&status=CONFIRMED"
  }
}
~~~

The example assumes at least one more order exists after the two listed. `totalMinorUnits` is an integer in the smallest unit of the currency used; for VND in the example contract, that unit is **dong**. `note: null` means **the order has no note**, not that the note was redacted due to missing permissions. There is no `totalCount` because this endpoint does not commit to counting the total.

Never drop a filter when building the next-page link: if the request includes `status=CONFIRMED` and `next` omits `status`, the next page may return an entirely different dataset.

## 2. Offset Pagination: Page, Size, Sort, and Metadata

**Offset pagination** typically has two variants: `page/size` or `offset/limit`. Do not mix interpretations without publishing the formula. This lesson picks:

\[
\mathrm{offset}=\mathrm{page}\times\mathrm{size},\qquad
\mathrm{page}\ge 0,\quad 1\le\mathrm{size}\le100.
\]

`page=0` fetches the first items; `page=1` starts at item `size+1` under the chosen ordering. `size` defaults to 20. Empty, non-numeric, negative, zero, or out-of-bounds values must be handled consistently; never silently clamp `size=10000` to 100 if the contract states an error will be returned.

| URL | Result per example convention |
| --- | --- |
| `/v1/orders` | Page 0, size 20, default sort |
| `/v1/orders?page=0&size=20` | Equivalent to default |
| `/v1/orders?page=1&size=20` | Next set of 20 items in fixed order |
| `/v1/orders?page=9&size=20` when only 30 items exist | `200 OK` with `data: []`, `hasNext: false` |
| `/v1/orders?page=-1` | 422 per chosen validation policy |
| `/v1/orders?size=0` or `size=101` | 422 |
| `/v1/orders?page=abc` | 400 because integer parsing fails |
| `/v1/orders?size=10&size=50` | Must have clear policy: reject duplicate parameter or parse by fixed rule |

**Out-of-range pages are generally not 404**: the collection resource still exists; the requested slice simply has no elements. A system may choose different semantics, but it must document them in the contract and test them. When data is exhausted, return:

~~~json
{
  "data": [],
  "page": 9,
  "size": 20,
  "hasNext": false,
  "links": {"next": null}
}
~~~

### 2.1. Stable Sorting and Data Volatility

`ORDER BY created_at DESC` **is not enough** if multiple records share the same `created_at`. Add a unique key `id DESC` for deterministic ordering; indexes and ID types must support the chosen sort order. When allowing clients to choose sort fields, whitelist permitted fields only, specify `+/-` or `field,asc` clearly, and append the tie-breaker automatically.

Offset pagination does not guarantee an immutable snapshot: when a new order is inserted at the top of the list between two GET calls, an item at the end of the previous page can reappear on the next page; when an item is deleted, an item can be skipped. This is **an inherent property of reading a mutating dataset**, not a JSON bug. If a snapshot is required, design version anchors, point-in-time cutoffs, or an appropriate consistency mechanism—not just `ORDER BY`.

### 2.2. `hasNext`, `totalCount`, and `Link`

There are two common contract styles:

- **With totals:** `totalElements`, `totalPages`, `page`, `size`; usually requires a `COUNT` query or separate statistics. State whether totals are exact or estimated and whether they apply the same permissions/filters.
- **Without totals:** `hasNext` and `next`; the server can fetch `size+1` rows to determine whether another page exists. Suits large list APIs and infinite scroll.

The lesson example only promises **hasNext**, with no `totalCount`. Clients should not fabricate "Page 1/500" from the current item count. If the backend provides an **estimated** total, the field should be named and described clearly (`estimatedTotalCount`), never pretending to be exact.

You may also provide HTTP `Link` with relation `rel="next"`:

~~~http
Link: </v1/orders?page=1&size=2&status=CONFIRMED>; rel="next"
~~~

This is an **optional** mechanism; docs must state whether clients read the link from the body, header, or both. If both body and header exist, they must point to the same page. When there is no next page, omit the `next` link (or return `links.next: null` per the chosen schema). **Never guess the next page by adding 1** if the server uses cursors.

### 2.3. Size Limits Are Part of System Safety

Huge page sizes can spike SQL rows, heap usage, serialization time, bandwidth, and DB connection hold times. If an endpoint includes nested relations or `include=lines`, set a lower dedicated limit. `page × size` can also overflow integers when `page` is huge; validate upfront and use a sufficiently wide type for multiplication, or cap the offset range sensibly.

Security and privacy: `totalCount`/`hasNext` must respect the **exact same permission scope** as the returned data. Never let clients infer another tenant's order count via totals or query timing.

## 3. Cursor/Keyset Pagination: A Different Contract from Offset

For large datasets or continuous scrolling, **cursor pagination** avoids deep `OFFSET` scans and reduces certain duplicates/skips when new records arrive. However, a cursor **is not just a Base64-encoded page number**. A cursor typically encodes the position after the last item on the previous page, plus information binding the dataset.

~~~http
GET /v1/orders?limit=2&status=CONFIRMED HTTP/1.1
Host: api.example.com
~~~

~~~json
{
  "data": [
    {"id":"order-102","createdAt":"2026-11-18T09:15:30.123Z"},
    {"id":"order-101","createdAt":"2026-11-18T09:15:29.500Z"}
  ],
  "hasNext": true,
  "nextCursor": "opaque-signed-cursor",
  "links": {
    "next": "/v1/orders?limit=2&status=CONFIRMED&after=opaque-signed-cursor"
  }
}
~~~

`opaque-signed-cursor` is a documentation placeholder only, not a real usable token. The server builds the cursor from the final sort keys (e.g., `createdAt` + `id`), relevant filters, tenant scope, and version/expiry policy; the client only stores and passes it back, **never editing or decoding it**.

Example PostgreSQL query under `created_at DESC, id DESC`:

~~~sql
SELECT id, created_at, status, total_minor_units
FROM orders
WHERE tenant_id = :trusted_tenant
  AND status = :status
  AND (
    created_at < :cursor_created_at
    OR (created_at = :cursor_created_at AND id < :cursor_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

Apply the same sort/filters on the first page without `after`. `id` must have a suitable ordering comparison in the DB. Cursors must verify a signature/MAC or be stored server-side, bound to tenant, filters, sort, and expiry policy; **Base64 is not security**, and a cursor is not an authorization token.

| Topic | Offset (`page/size`) | Cursor (`after/limit`) |
| --- | --- | --- |
| Jump to page 50 | Easy to express | Usually requires walking from previous cursors or bookmarks |
| Data inserted at top of list | Can duplicate/skip items | More stable if sort keys are immutable |
| Deep pages | `OFFSET` can be expensive | Can leverage indexes along sort/filter |
| Strict snapshot | Not guaranteed automatically | Also **not guaranteed automatically** |
| Client contract | Index, size, sort, total/hasNext | Opaque token, expiry, next link, cursor errors |

Converting an endpoint from offset to cursor is usually a **breaking change** in query parameters and responses, so create a new endpoint or contract version. Docs must forbid passing `page` together with `after`; expired or invalid cursor requests return a structured error (e.g., 400 with `INVALID_CURSOR`), never leaking another tenant's data or token contents.

## 4. Time: Distinguishing Instant, Local Date, Local Time, and Duration

JSON has no native temporal type; all time values are **strings/numbers per application convention**. A string `"2026-11-18T09:00:00"` lacks `Z` or an offset, so it **does not identify a unique global instant**.

| Business data type | JSON example | Java | Interpretation |
| --- | --- | --- | --- |
| Absolute point in time (instant) | `"2026-11-18T09:15:30.123Z"` | `Instant` | A point on the UTC timeline |
| Same instant with offset | `"2026-11-18T16:15:30.123+07:00"` | `OffsetDateTime` → `Instant` | Same instant as the row above |
| Calendar date | `"2026-11-18"` | `LocalDate` | A date, not 00:00 UTC |
| Local wall-clock time | `"09:30:00"` | `LocalTime` | Clock time; needs zone/date to convert to an instant |
| Regional time zone | `"Asia/Ho_Chi_Minh"` | `ZoneId` | Used to compute calendar times and DST rules |
| Time span | `"PT15M"` | `Duration` | 15 minutes per ISO 8601 |
| Numeric timeout | `"timeoutMillis": 2500` | `long` / `Duration.ofMillis` | Unit must be explicit in name/schema |

**Lesson convention:** `createdAt`/`updatedAt` fields are RFC 3339 date-time, responses **normalized to UTC** with `Z`, and **three fractional second digits** (millisecond precision). Clients may send valid offsets if the endpoint accepts input timestamps and the server converts them to instants. If a project chooses microsecond/nanosecond precision, document it explicitly and align code/DB rather than letting each endpoint emit a different format.

~~~json
{
  "createdAt": "2026-11-18T09:15:30.123Z",
  "deliveryDate": "2026-11-20",
  "deliveryTime": "09:30:00",
  "deliveryZone": "Asia/Ho_Chi_Minh",
  "reservationTtl": "PT15M"
}
~~~

`deliveryDate` + `deliveryTime` + `deliveryZone` together define a regional appointment, and you still need a policy for local times that **do not exist or repeat** during daylight saving transitions. Never assume `LocalDateTime` is UTC, and never rely on the host machine's local time zone.

### 4.1. RFC 3339 and Time-Zone-Aware Fields

Include **Z or an offset** on every field representing an instant. Examples:

~~~text
Valid per contract (instant input):
2026-11-18T09:15:30.123Z
2026-11-18T16:15:30.123+07:00

Insufficient to determine an instant:
2026-11-18T09:15:30.123

Calendar date only:
2026-11-18
~~~

When two values have different offsets representing the same instant, compare/identify them by UTC instant, not by character string. `2026-11-18T09:15:30.123Z` and `2026-11-18T16:15:30.123+07:00` denote the same point in time. A system storing "user chose 09:30 tomorrow local time" must preserve zone/calendar semantics rather than storing only a UTC string and hoping to reverse-compute the schedule.

**RFC 3339** is a profile of ISO 8601; in OpenAPI 3.1 you can declare `type: string` + `format: date-time`. Be aware that many JSON Schema validators treat `format` merely as an annotation and do not reject all malformed strings; test runtime parsing separately. In JavaScript, `Date` does not faithfully represent local dates or ZonedDateTime; parse `YYYY-MM-DD` as a calendar date in the UI per its semantics to avoid off-by-one-day bugs caused by implicit UTC conversion.

### 4.2. Choosing and Testing Precision

If the DB stores microseconds while the API only publishes milliseconds, truncating precision can give two distinct events the same `createdAt`. During pagination, **add ID as a tie-breaker**. If using timestamps for versions/ETags, use an independent **monotonic version** instead of relying on timestamp granularity.

In Java:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;

Instant fromUtc = Instant.parse("2026-11-18T09:15:30.123Z");
Instant fromOffset =
    OffsetDateTime.parse("2026-11-18T16:15:30.123+07:00").toInstant();
assert fromUtc.equals(fromOffset);

LocalDate deliveryDate = LocalDate.parse("2026-11-20");
ZoneId customerZone = ZoneId.of("Asia/Ho_Chi_Minh");
Duration ttl = Duration.parse("PT15M");

// When the contract requires EXACTLY 3 fractional second digits:
DateTimeFormatter apiTimestamp = new DateTimeFormatterBuilder()
    .appendInstant(3)
    .toFormatter();
String serialized =
    apiTimestamp.format(fromUtc.truncatedTo(ChronoUnit.MILLIS));
// "2026-11-18T09:15:30.123Z"
~~~

The example shows **explicit** formatting; Jackson does not automatically apply this formatter to every `Instant`. If relying on Jackson's default serializer, inspect actual output and configure/customize the serializer whenever the contract mandates exact three-digit precision. Do not instruct clients to validate with a three-digit regex if the server sometimes outputs `.1Z` or `.123456Z`.

### 4.3. Databases and HTTP Time Headers

In PostgreSQL, `TIMESTAMP WITH TIME ZONE` (`timestamptz`) is suitable for storing instants; it **does not retain the original zone name** like `Asia/Ho_Chi_Minh`. If you need to render appointments in the chosen zone, store `ZoneId` or calendar fields separately. `TIMESTAMP WITHOUT TIME ZONE` represents unzoned time; use it only with clear semantics so it is not accidentally mapped to an instant using the server's time zone.

Distinguish JSON timestamps from HTTP headers:

- JSON `createdAt`: per the API's RFC 3339 contract.
- HTTP `Date` and `Last-Modified`: HTTP-date format per HTTP standards, **not JSON strings**.
- `Retry-After`: may be delta-seconds or HTTP-date; never an ISO `Duration` like `PT15M` when the header expects seconds.
- Timeout durations: express as `timeoutMillis` or `PT2.5S` per contract; never use an ambiguous unitless `timeout: 2500`.

## 5. Numbers in JSON: Types, Precision, Units, and Rounding

JSON has a `number` type without `int64`/`decimal` subtypes preserved identically across languages. Java has `long`, `BigInteger`, `double`, `BigDecimal`; standard JavaScript `Number` uses IEEE-754 binary64. That creates precision loss unless the API defines bounds.

### 5.1. Safe Integer Limits for JavaScript Clients

JavaScript's `Number.MAX_SAFE_INTEGER` is **9,007,199,254,740,991** (`2^53-1`). The integer `9,007,199,254,740,993` cannot be represented accurately by a standard JS `Number`.

~~~json
{
  "legacyOrderId": 9007199254740993,
  "quantity": 2
}
~~~

If a Java server serializes `Long legacyOrderId` as this JSON number, a JavaScript client can read the wrong ID even though the JSON is syntactically valid. **Recommended convention:** IDs are strings, even when the DB column is `BIGINT`; counts/quantities must stay within published bounds. When full `int64` is needed, either use decimal strings (`"9007199254740993"`) with an appropriate parser, or agree that clients use a correspondingly precise type.

~~~json
{
  "id": "9007199254740993",
  "quantity": 2
}
~~~

OpenAPI's `format: int64` is a numeric hint for tooling and codegen; **it does not convert a JSON number into a string or fix JavaScript precision**. If the contract chooses strings for IDs, the schema must say `type: string`. Never conclude from Java's `long` type that every client reads it accurately.

### 5.2. Money and Decimals

Do not use `double` for monetary arithmetic when decimal exactness is required:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal itemPrice = new BigDecimal("19.99");
BigDecimal tax = new BigDecimal("1.60");
BigDecimal total = itemPrice.add(tax); // 21.59, no binary floating-point error.

// Rounding is a BUSINESS RULE, not an arbitrary choice.
BigDecimal rounded = total.setScale(2, RoundingMode.HALF_EVEN);
~~~

Two common representations in REST:

| Approach | Example | When suitable | What must be published |
| --- | --- | --- | --- |
| **Integer minor units** | `{"totalMinorUnits": 2159, "currency": "USD"}` | Payments with fixed minor units and values safe for client integers | Minor unit/exponent per currency, negative signs, overflow limits |
| **Decimal string** | `{"amount": "21.59", "currency": "USD"}` | High precision needed, broad SDK compatibility, preserves trailing zeros | Pattern rules, max digits, scale, rounding |

Never implicitly assume all currencies have **two** decimal places; minor-unit and scale conventions must tie to the currency code and product policy. For example, the orders API uses VND `totalMinorUnits` in dong; a USD decimal example uses two decimal places. Never **mix both representations in the same field**, alternating between number and string.

Never use `new BigDecimal(0.1)` to construct exact money values from a `double` literal; use `new BigDecimal("0.10")` or parse a validated decimal string. VAT, discounts, summation, or cent allocation must specify when rounding occurs, which rounding mode applies, and how negative/refund values are handled.

### 5.3. Conventions for Other Numbers

- **Quantity:** integer, `minimum: 1`, business-defined `maximum`; `0` may mean "delete line" in another API, which must be documented explicitly.
- **Percentage/rate:** choose `0..1` or `0..100`; `discountRate: 0.15` differs from `discountPercent: 15`. Use explicit unit names so clients never guess.
- **Duration/size:** `timeoutMillis`, `sizeBytes`, `ratePerSecond`; avoid ambiguous `time` or `size` fields.
- **Scientific notation:** JSON allows exponents, so if a money API only accepts decimal strings without exponents, publish and validate that rule.
- **NaN/Infinity:** not valid standard JSON numbers; never serialize `Double.NaN`/`Infinity` as JSON numbers. For undefined calculations, choose an error or null per contract.
- **Missing/overflow values:** parse/validate cleanly before persistence; never let a DB exception turn a known input bound violation into a `500`.

## 6. Missing Values, `null`, Empty Values, and Defaults

In a JSON object, **an omitted property**, property set to `null`, property set to `""`, property set to `[]`, and property set to `0` are **five distinct states**. Documentation must clarify what each means per operation.

~~~json
{}
~~~

~~~json
{"note": null}
~~~

~~~json
{"note": ""}
~~~

~~~json
{"tags": []}
~~~

~~~json
{"quantity": 0}
~~~

### 6.1. In Responses: Do Not Use Null to Hide Permissions

Suppose the orders API chooses `note` to **always be present**, possibly null:

| Value | Meaning per illustrative contract |
| --- | --- |
| `"note": "Call before delivery"` | Has a note |
| `"note": ""` | An empty string was saved (if allowed); optionally normalized to null |
| `"note": null` | No note |
| Missing property `note` | **Invalid** for this representation if schema marks it required |

If a field requires extra permissions, you may **omit the field from the representation by role** or return 403 on a dedicated action, but never default to `null` as a signal for "you lack permission" if `null` already means "no data". Never let differences between "does not exist" and "not authorized to know" leak data via payload shape or counts.

**Empty collections:** `"data": []` means a collection with 0 items matching the query, not an error, and should not arbitrarily become `null`. List endpoints should keep a stable JSON response structure with `data: []`, metadata, and links; do not return `204 No Content` when empty and 200 when populated if clients expect a JSON collection in both cases.

### 6.2. In Creation POSTs

Example contract for `POST /v1/customers`:

- `displayName` is **required** and cannot be null/blank; missing property → 422 (or 400 per API convention).
- `note` is optional: omitted → no note; `null` → also no note if API allows; string → note text.
- `tags` is optional: omitted → defaults to empty array; sending `null` → 422; sending `[]` → empty array.

**Defaults are meaningful only when published.** Do not let Jackson collapse missing and null into the same Java `null` and leave the service to guess ambiguously. When a schema declares `default`, note that JSON Schema `default` is typically an annotation and **does not force validators to inject the value** into the body; the server must actively apply defaults and test them.

### 6.3. In Full-Replacement PUTs

PUT typically means replacing **the entire resource state per the defined representation**. When designing full replacement, specify whether omitted fields are cleared, reset to defaults, or rejected; **never treat PUT as PATCH** merely because a DTO happens to contain only a few fields. For server-managed attributes (`createdAt`, owner, server-computed prices), clarify that clients cannot overwrite them.

For concurrent edits, `If-Match` + ETag and `412 Precondition Failed` responses prevent lost updates. Null semantics and concurrency semantics are orthogonal issues that frequently coincide.

### 6.4. In PATCH: Omitted and Null Often Mean Opposites

Distinguish **JSON Merge Patch (RFC 7396)** from **JSON Patch (RFC 6902)**.

With `Content-Type: application/merge-patch+json`:

~~~http
PATCH /v1/customers/cus-42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "customer-v7"

{"note": null}
~~~

Per JSON Merge Patch, a property absent from the patch → **kept unchanged**; a property set to `null` → **deletes the member** from the target object. The API can map that deletion to "no note" in the domain. Merge Patch cannot use `null` to *set a JSON null value as data* distinct from deletion; if you need to distinguish the two, pick a different model.

~~~json
{}
~~~

An empty object patch leaves `note` unchanged. However:

~~~json
{"note": ""}
~~~

This **sets an empty string**, not a deletion, if validation permits. For arrays, JSON Merge Patch replaces **the entire array**, rather than merging element by element.

To express distinct operations explicitly, use JSON Patch:

~~~http
PATCH /v1/customers/cus-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "customer-v7"

[
  {"op": "replace", "path": "/note", "value": null}
]
~~~

JSON Patch `replace` can assign JSON null as a value; `remove` is the operation that deletes the member:

~~~json
[{"op": "remove", "path": "/note"}]
~~~

**Note:** `replace` requires the target path to exist per RFC 6902; if `note` is absent, the server must handle the error properly or use `add` as appropriate. Whitelist only paths the client is allowed to edit; never allow modifying `/tenantId`, `/balance`, or internal metadata just because the JSON Patch syntax is valid.

### 6.5. Java/Spring/Jackson: Where Does Information Get Lost?

Example DTO:

~~~java
public record CustomerPatch(String note) {}
~~~

When Jackson deserializes both `{}` and `{"note":null}` into this plain DTO, the application sees the exact same `note == null`. Thus it **cannot distinguish "do not change" from "clear"**. Solutions:

1. Process patches using `JsonNode` or a library implementing RFC 7396/RFC 6902, with schema validation and a field whitelist.
2. Use a tri-state **undefined / null / value** wrapper (such as a properly configured `JsonNullable<T>`).
3. Use a command DTO with explicit "field present" flags if not using standard RFC patch; document the API-specific semantics clearly.

Example detecting presence with Jackson `JsonNode` (logic sketch, not a full RFC 7396 engine replacement):

~~~java
import com.fasterxml.jackson.databind.JsonNode;

void applyNotePatch(JsonNode patch, Customer customer) {
    if (patch == null || !patch.isObject()) {
        throw new InvalidPatchException("Patch must be a JSON object");
    }

    // Property note absent → keep unchanged.
    if (!patch.has("note")) {
        return;
    }

    JsonNode node = patch.get("note");
    if (node.isNull()) {
        customer.clearNote();  // Remove member per Merge Patch.
    } else if (node.isTextual()) {
        customer.setNote(node.textValue());
    } else {
        throw new InvalidPatchException("note must be a string or null");
    }
}
~~~

In production, verify `If-Match`, resource/field permissions, `note` length, every field present in the patch, and respond with appropriate `application/problem+json`. Never accept `Map<String,Object>` and copy straight onto entities (mass assignment). `InvalidPatchException` is an illustrative domain exception that must map to 400/422 per contract.

**Serialization:** configuring `@JsonInclude(Include.NON_NULL)` or global `spring.jackson.default-property-inclusion` can cause null fields to **vanish from responses**. If OpenAPI declares `note` required and nullable, make sure the serializer still emits `"note":null`; do not enable `NON_NULL` blindly. Similarly, `Optional<T>` in Java DTOs **does not unambiguously define** missing vs. null for JSON on its own.

## 7. OpenAPI 3.1: Turning Conventions into Schemas and Descriptions

Below is **an illustrative OpenAPI document for offset listing** applying the conventions from earlier sections. It omits full authentication/security schemes to focus on data; real APIs must declare `securitySchemes`, 401/403, 429, and relevant infrastructure errors.

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      operationId: listOrders
      summary: List orders by page
      description: |
        page starts at 0. Default size=20, max 100.
        Results are sorted by createdAt DESC, id DESC.
        hasNext/links.next describe the next page; totalCount is not promised.
        createdAt is RFC 3339 UTC with millisecond precision.
        totalMinorUnits is an integer in the smallest unit of currency.
      parameters:
        - name: page
          in: query
          required: false
          description: Zero-based page index.
          schema:
            type: integer
            minimum: 0
            default: 0
        - name: size
          in: query
          required: false
          description: Maximum records per page.
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [PENDING, CONFIRMED, CANCELLED]
      responses:
        '200':
          description: List page, even when empty
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Unparseable query parameter
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '422':
          description: Parameter value out of range
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
components:
  schemas:
    OrderPage:
      type: object
      required: [data, page, size, hasNext, links]
      additionalProperties: false
      properties:
        data:
          type: array
          items:
            $ref: '#/components/schemas/OrderSummary'
        page: {type: integer, minimum: 0}
        size: {type: integer, minimum: 1, maximum: 100}
        hasNext: {type: boolean}
        links:
          type: object
          required: [next]
          additionalProperties: false
          properties:
            next:
              type: [string, 'null']
              description: Next page URL; null when none.
    OrderSummary:
      type: object
      required: [id, createdAt, status, totalMinorUnits, currency, note]
      additionalProperties: false
      properties:
        id:
          type: string
          description: Identifier is always a string.
        createdAt:
          type: string
          format: date-time
          description: |
            RFC 3339, output in UTC Z, exactly 3 fractional
            second digits, e.g. 2026-11-18T09:15:30.123Z.
          examples:
            - '2026-11-18T09:15:30.123Z'
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
        totalMinorUnits:
          type: integer
          minimum: 0
          maximum: 9007199254740991
          description: Safe integer for JS Number.
        currency:
          type: string
          enum: [VND]
          description: VND, minor unit is dong in this API.
        note:
          type: [string, 'null']
          maxLength: 500
          description: null means no note yet.
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
~~~

**Points to read carefully:**

- In **OpenAPI 3.1**, allow null using `type: [string, 'null']`. OpenAPI 3.0 uses `nullable: true`; do not mix syntaxes across versions without checking tooling.
- `required` specifies the property must **be present**, not automatically "non-null". Because `note` is required yet `type` includes null, responses must include `note` and it may be null.
- `default` in JSON Schema acts mainly as an annotation; the server must apply defaults 0/20 itself, and tests must not assume validators populate them.
- `format: date-time` does not guarantee every validator enforces offset, precision, and UTC; test separately at the HTTP/Jackson layer.
- `maximum: 9007199254740991` is an example constraint keeping JSON integers within safe JS Number bounds; if larger values are needed, intentionally change the representation/SDK.
- `additionalProperties: false` enforces a strict contract. If the backend adds a new field to responses while an old SDK rejects unknown fields, the change can break clients. Choose a clear compatibility policy.

Do not turn OpenAPI into a bare list of field names. **Descriptions + examples + bounds + units + errors + security requirements + last-page behavior** are what create developer experience.

## 8. Java/Spring: Implementing the Pagination Contract

The snippet below illustrates Spring MVC + Spring Data JPA with **offset pagination**, fixed sort, and tenant resolved from the authenticated principal. These are standalone lesson-level classes/snippets; domain/repositories and security adapters are omitted, though invariants are stated clearly.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

record OrderSummary(
    String id,
    Instant createdAt,
    String status,
    long totalMinorUnits,
    String currency,
    String note
) {}

record PageLinks(String next) {}
record OrderPage(
    List<OrderSummary> data, int page, int size,
    boolean hasNext, PageLinks links
) {}

interface OrderSummaryReader {
    Slice<OrderSummary> findByTenantAndOptionalStatus(
        UUID trustedTenantId, String status, PageRequest pageable
    );
}

interface TrustedTenantResolver {
    UUID resolve(Authentication authentication);
}

@RestController
class OrdersQueryController {
    private final OrderSummaryReader reader;
    private final TrustedTenantResolver tenants;

    OrdersQueryController(
            OrderSummaryReader reader, TrustedTenantResolver tenants) {
        this.reader = reader;
        this.tenants = tenants;
    }

    @GetMapping("/v1/orders")
    public ResponseEntity<OrderPage> list(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String status,
            Authentication authentication) {

        if (page < 0 || size < 1 || size > 100) {
            throw new InvalidPageParameterException();
        }
        // Whitelist status before querying; never concatenate raw SQL.
        if (status != null
                && !List.of("PENDING","CONFIRMED","CANCELLED")
                        .contains(status)) {
            throw new InvalidPageParameterException();
        }

        UUID tenantId = tenants.resolve(authentication);
        Sort sort = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id")
        );
        PageRequest pageable = PageRequest.of(page, size, sort);
        Slice<OrderSummary> result =
            reader.findByTenantAndOptionalStatus(tenantId, status, pageable);

        String next = null;
        if (result.hasNext()) {
            UriComponentsBuilder link =
                UriComponentsBuilder.fromPath("/v1/orders")
                    .queryParam("page", page + 1)
                    .queryParam("size", size);
            if (status != null) link.queryParam("status", status);
            next = link.build().encode().toUriString();
        }
        OrderPage body = new OrderPage(
            result.getContent(), page, size,
            result.hasNext(), new PageLinks(next)
        );
        return ResponseEntity.ok()
            .header("Cache-Control", "private, no-store")
            .body(body);
    }
}

class InvalidPageParameterException extends RuntimeException {}
~~~

**What must be added for production:**

1. `OrderSummaryReader` must be implemented as a projection query filtering by `tenant_id` obtained from the principal. `TrustedTenantResolver` must check authentication and tenant permissions; never read tenant ID directly from a client-supplied header or query parameter.
2. `Slice` can typically determine `hasNext` by fetching one extra row without computing an exact `totalCount`. `PageRequest.of(page,size)` calculates offset as `page × size`; **do not** manually pass `size+1` into `PageRequest`, as that skews subsequent page offsets.
3. `InvalidPageParameterException` requires a `@RestControllerAdvice` mapping it to HTTP **422** with `application/problem+json` and code `INVALID_PAGINATION`. Queries like `page=abc` fail parsing before reaching the method and typically return 400 in Spring; test that separately.
4. When `page` is huge, `page + 1` or offset multiplication can overflow. Validate page/cursor ranges and check DB capability before querying. If the DB cannot support deep pages, return a contract error or provide a cursor endpoint.
5. DTO `String note` must serialize as JSON null when there is no note; do not enable `NON_NULL` for this representation. `Instant createdAt` must serialize in UTC with millisecond precision per contract rather than relying purely on Jackson's default output.
6. If clients require absolute URLs, build links from a **trusted public base URL**, never blindly using client-supplied `Host`/`Forwarded` headers (to prevent host-header injection). Relative URLs as shown are a valid option when clearly documented.

### 8.1. Separating Parsing Errors and Validation Errors with Problem Details

Example when `size=101`:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-pagination",
  "title": "Invalid pagination parameters",
  "status": 422,
  "detail": "size must be between 1 and 100; page must be greater than or equal to 0.",
  "code": "INVALID_PAGINATION"
}
~~~

When `page=abc`, the body may use `400` and `code: INVALID_PARAMETER_TYPE`. RFC 9457 defines the standard members `type`, `title`, `status`, `detail`, `instance`; `code` is an API extension. Never return raw secret cursors, SQL, or stack traces in `detail`. On authenticated endpoints, 401/403 must be enforced at the security layer; never skip authentication just so a client gets 422.

## 9. Contract Testing: Happy Path Is Not Enough

A client SDK can pass tests with page 0 and small integers yet fail on edge cases. Write **contract tests** directly from the conventions table rather than only checking sample payloads.

| Group | Test cases | Invariants to verify |
| --- | --- | --- |
| Offset | Omitted page/size; page 0, 1; size 1, 100 | Exact defaults and indices |
| Validation | Negative page, size 0/101, non-numeric page, repeated param | HTTP 400/422 + Problem Details per convention |
| Last page | No remaining items; far-out page | `data: []`, `hasNext: false`, `links.next: null` |
| Sort | Multiple orders with identical timestamps; re-run query | Stable order with ID tie-breaker |
| Filter + next | `status=CONFIRMED` and size 2 | `next` link preserves status, size, and required filters |
| Cursor | Expired cursor, tampered cursor, cross-tenant/filter cursor | Safe rejection, no token content leaked |
| Instant | UTC Z and `+07:00` offset representing same point in time | Parser produces the same `Instant` |
| Precision | Milliseconds 000/123/999; nanosecond input | Output matches exact published digits, clear truncate/round policy |
| Date-only | Dates spanning DST transitions in certain regions | Never shifts `YYYY-MM-DD` to another day on timezone conversion |
| Integer | 0, 1, max limit, greater than 2^53-1 | Bounds or string representation enforced |
| Money | 19.99 + 1.60; rounding, currency, negative | Exact decimal/minor units |
| Null | Missing field, `null`, `""`, `[]`, 0 | Proper behavior for POST/PUT/PATCH/response |
| JSON Merge Patch | Absent note, note=null, note="" | Keep unchanged / clear / store empty string |
| JSON Patch | `remove`, `replace` null, missing path | Correct RFC 6902 semantics |
| Security | Tenant filter, sensitive fields, forged cursor | No privilege escalation, no metadata leak |
| Compatibility | Adding optional field; changing enum/default/null | Catch breaking changes against old SDKs/clients |

### 9.1. JUnit: Verifying Time and Numbers

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import org.junit.jupiter.api.Test;

class ApiConventionsTest {
    @Test
    void differentOffsetsRepresentSameInstant() {
        Instant utc = Instant.parse("2026-11-18T09:15:30.123Z");
        Instant plusSeven =
            OffsetDateTime.parse("2026-11-18T16:15:30.123+07:00")
                .toInstant();
        assertEquals(utc, plusSeven);
    }

    @Test
    void decimalMoneyIsExact() {
        BigDecimal total = new BigDecimal("19.99")
            .add(new BigDecimal("1.60"));
        assertEquals(new BigDecimal("21.59"), total);
    }

    @Test
    void javascriptSafeIntegerBoundaryIsExplicit() {
        long maxSafe = 9_007_199_254_740_991L;
        long unsafe = maxSafe + 2L;
        assertTrue(unsafe > maxSafe);
        // Do not send unsafe as a JSON number to JS Number clients.
        assertEquals("9007199254740993", Long.toString(unsafe));
    }
}
~~~

These tests check Java data models; to guarantee **the actual JSON is right**, add Jackson serialization/HTTP response tests. For example, `Instant` output may not always have exactly three fractional digits if a different serializer is active.

### 9.2. MockMvc: Pagination Responses and Errors

The excerpts below assume `MockMvc` is configured, the controller/service is mocked to return appropriate data, and Spring Security Test provides an authorized principal. Checking HTTP:

~~~java
@Test
void invalidPageSizeReturnsProblemDetail() throws Exception {
    mockMvc.perform(get("/v1/orders")
            .with(jwt()) // Requires a valid tenant claim matching the security adapter.
            .param("page", "0")
            .param("size", "101"))
        .andExpect(status().is(422))
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.valueOf("application/problem+json")))
        .andExpect(jsonPath("$.status").value(422))
        .andExpect(jsonPath("$.code").value("INVALID_PAGINATION"));
}

@Test
void pageIsZeroBasedAndEmptyResultHasStableShape() throws Exception {
    // Mock OrderSummaryReader returning Slice.empty() for valid query.
    mockMvc.perform(get("/v1/orders")
            .with(jwt())
            .param("page", "9")
            .param("size", "20"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.page").value(9))
        .andExpect(jsonPath("$.size").value(20))
        .andExpect(jsonPath("$.data").isArray())
        .andExpect(jsonPath("$.data").isEmpty())
        .andExpect(jsonPath("$.hasNext").value(false))
        .andExpect(jsonPath("$.links.next").value(
            org.hamcrest.Matchers.nullValue()));
}
~~~

Required imports depending on test context: `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.*`, `SecurityMockMvcRequestPostProcessors.jwt`, `MediaType`, and JUnit `@Test`. The first test passes only when `@RestControllerAdvice` is actually implemented for `InvalidPageParameterException`; the service/controller snippet above **does not automatically map the exception to 422**. When Spring Security is active, missing tokens/claims can yield 401/403 before validation; configure proper security test fixtures instead of disabling production security.

### 9.3. Testing the Difference Between Missing and Null Over HTTP

For PATCH using JSON Merge Patch, tests should start from the same initial resource:

~~~text
Initial:                 note = "Call before delivery"
PATCH {}                 → note remains "Call before delivery"
PATCH {"note":null}      → note is cleared / no note
PATCH {"note":""}        → note becomes "" if contract permits
PATCH {"note":123}       → 422, resource unchanged
PATCH {"ownerId":"..."}  → reject modifying disallowed field
PATCH wrong If-Match     → 412, do not overwrite another change
~~~

Verify both **persistence state** and response; testing a 200 controller response alone does not prove data persisted accurately. For HTTP 412, verify the server actually enforced the precondition before mutating the resource. For nullable responses, test that Jackson actually emits `"note":null` instead of dropping the key:

~~~json
{"id":"order-102","note":null}
~~~

If the response body omits `note` while the schema marks it `required`, contract tests must fail, even if both forms look similar in certain clients.

## 10. Compatibility and Developer Experience

Seemingly minor convention changes are **breaking changes** if clients already rely on the old behavior:

| Change | Impact |
| --- | --- |
| 0-based page changed to 1-based | Clients land on wrong pages, duplicating/skipping items |
| Default size 20 → 100 | Increases load, alters UX and request latency |
| Unannounced sort change | Cursors/bookmarks and lists change order |
| `totalCount` disappears | Page-count UI/old SDKs may fail |
| Offset switched to cursor | Parameters, metadata, and navigation change |
| Offsetless timestamp switched to UTC | Clients parse differently; calendar data may shift |
| Millisecond precision → nanoseconds | Regexes/client SDKs/parsers may break |
| ID number → string | Requires client type migration and codegen |
| Integer amount → decimal string | Clients must update parsers, units, and formats |
| `note` from nullable required → omitted optional | SDK deserialization and "no data" meaning change |
| JSON Merge Patch `null` clears field → assigns JSON null | Alters data update operation |

For an easy-to-use API, every endpoint should include: **copyable request examples**, success and error examples; parameter tables with default/min/max; required/nullable schemas; timezone/precision policy; unit/rounding rules; sort/page/cursor descriptions; retry and idempotency guidance when relevant; authorization; status code lists; and links to changelog and versioning policies.

**Effective documentation organization:** A single "API conventions" page serves as the reference source, yet each endpoint must still link or summarize critical conventions in place. Never force integrators to read 15 separate pages just to learn max `size` is 100. Generate SDKs and docs from the same reviewed OpenAPI contract, while testing actual server output—a pretty spec does not guarantee a compliant implementation.

### Pre-Release Contract Review Checklist

1. Where does `page` start, what are `size`/default/max, and does sorting have a tie-breaker?
2. What does the final page return, does `next` preserve all filters, and is any count exact or estimated?
3. Is the cursor opaque, bound to tenant/filters/expiry, and safe against tampering?
4. Is each time field an **instant, local date, local time, or duration**? Are offsets, zones, precision, and examples stated?
5. Do numbers specify units, ranges, and representations safe for JavaScript/Java? Does money specify currency, scale, and rounding?
6. Does the schema distinguish **required / nullable / optional**, and does the serializer output valid JSON?
7. Do POST/PUT/PATCH share missing/null/empty semantics, or are per-operation differences explicitly documented?
8. Do OpenAPI and Problem Details match status, content type, error codes, field paths, and permissions?
9. Do contract tests include edge cases, regressions, and cross-client/platform checks?
10. Has every convention change been evaluated for **backward compatibility** and communicated properly?

## 11. Practice Exercises

**Exercise 1 — Fix a pagination contract.** An API serves `GET /v1/orders?page=1&size=20` without stating whether `page` is 0-based or 1-based; the response only has `items` and `total=120`. Rewrite the documentation: page base, default/max, sort and tie-breaker, exact vs. estimated total, empty page, `next` link, error statuses, and filter preservation. Add 5 contract tests.

**Exercise 2 — Choose offset or cursor.** A product has 10 million events ordered by `createdAt DESC`, with continuous writes. Compare `OFFSET 500000` vs. keyset/cursor, propose the URI, opaque token, and security rules. Explain why a cursor still does not automatically guarantee a consistent snapshot if sort keys mutate.

**Exercise 3 — Time conventions.** A client sends `2026-11-18T16:15:30.123+07:00`, the server stores a UTC instant, and the API returns `2026-11-18T09:15:30.123Z`. Prove they represent the same point in time, then explain why `deliveryDate: "2026-11-18"` must not be auto-converted into a UTC timestamp when the domain only cares about calendar dates. Write a JUnit test for parsing/serialization precision.

**Exercise 4 — JSON numbers and money.** A Java API returns `{"invoiceId":9007199254740993,"total":19.99}`. Identify two risks when a JavaScript client reads this payload. Propose a new representation using a string ID and one of the two money approaches: minor-unit integer or decimal string with currency; document limits/rounding and test with `BigDecimal`.

**Exercise 5 — Null and patch semantics.** A customer resource has `note="A"`. Build a result matrix for `PATCH {}`, `PATCH {"note":null}`, `PATCH {"note":""}`, `JSON Patch remove`, `JSON Patch replace null`, and `PUT` omitting `note`. Identify what depends on the application contract versus what is specified by RFC 7396/6902. Write a test proving a plain `String note` DTO cannot preserve missing vs. null.

**Self-check hints:** Exercise 1 must define the contract explicitly rather than using a single JSON example as the entire spec. Exercise 2: cursors rely on stable sort keys, protected tokens, and tenant/filter binding; they do not create snapshots on their own. Exercise 3: two times with different offsets denote the same instant; date-only preserves calendar semantics. Exercise 4: integers beyond `2^53-1` are unsafe for JS `Number`, and `double` must not be used for monetary arithmetic. Exercise 5: in Merge Patch, omitted → unchanged, null → remove member; JSON Patch `remove` differs from `replace` null; PUT omitting fields requires a clear full-replacement policy.
