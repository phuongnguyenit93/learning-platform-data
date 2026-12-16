# Validating Element Types and Heterogeneous Structures in Arrays

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **array container type**, **per-element type**, **object shape**, **nested field types**, and **business semantics** in hierarchical JSON data.
2. Explain why an array containing two different structural shapes **is not automatically invalid** if the contract defines an explicit discriminator such as `kind=product|fee`, and why an array that "looks like all objects" can still be invalid.
3. Validate **missing arrays, JSON `null`, SQL `NULL`, empty arrays, `null` elements, scalars, and nested arrays** under distinct policies, without coercing to `[]`.
4. Design **discriminated unions (tagged unions)**, required/optional fields, allowed field lists, type domains, lengths, regexes, exact integers, and variant-specific rules.
5. Distinguish **intentionally heterogeneous elements** from **schema drift, mixed-type corruption, semantic errors, and missing records**.
6. Record error reasons at the **exact element path** (for example `$.items[2].qty`), retaining raw payloads, rule versions, source identities, and all-rule-results for quarantine and source remediation.
7. Understand limitations of `jsonb_typeof`, `jsonb_array_elements`, JSON/JSONB comparison, preserving **integers/decimals**, distinguishing missing fields from explicit JSON `null`, and guarding queries against "cannot extract elements from a scalar".
8. Practice **PostgreSQL** with a 20-order simulated dataset: 5 orders pass all conditions, 15 orders require HOLD; accepted orders contain **6 valid elements** totaling **965 VND**.
9. Build an equivalent validator in **Java 17 + Jackson**, deeply validating product/fee branches, `tags` arrays, duplicate SKUs, unexpected fields, total reconciliation, and avoiding floating point for money.
10. Design profiling, metrics/SLOs, quarantine/replay controls, versioning, auditing, exercises, golden tests, and checklists across the six **DATA_QUALITY** dimensions: completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. Context: A JSON Array Is Not Just a List of Values

In the **Hierarchical Data** chapter of the **DATA_QUALITY** module, order information is often transmitted as JSON:

~~~json
{
  "order_id": "O002",
  "declared_total_vnd": 350,
  "items": [
    {
      "kind": "product",
      "sku": "SKU-002",
      "qty": 1,
      "unit_price_vnd": 300
    },
    {
      "kind": "fee",
      "fee_code": "SHIPPING",
      "amount_vnd": 50
    }
  ]
}
~~~

The `items` array contains two objects with **different shapes**. This is not necessarily corrupted data: the business may allow both **products** and **fees** in one list, as long as each type has an explicit structure and calculation method.

However, the following arrays must be classified differently:

~~~json
["SKU-001", {"kind": "product", "sku": "SKU-002", "qty": 1, "unit_price_vnd": 50}]
~~~

~~~json
[null, {"kind": "fee", "fee_code": "SHIPPING", "amount_vnd": 50}]
~~~

~~~json
[[{"kind": "product", "sku": "SKU-001", "qty": 1, "unit_price_vnd": 50}]]
~~~

The first input has a scalar `string` element, the second has a `null` element, and the third has an **undeclared nested array**. All three parse as valid JSON, yet **fail the lesson's object-element array contract**.

**Core message:** JSON validity only proves syntax; DATA_QUALITY evaluation must also verify **structure, nested types, semantics, uniqueness, completeness, and accuracy**.

### 1.1. Six Quality Dimensions Related to Arrays

| Dimension | Error Example | Control |
|---|---|---|
| **Completeness** | `items` field absent; missing element compared to source manifest | Presence/expected length/coverage with independent evidence |
| **Validity** | `items` is a string; `qty` is a string; `null` item; `tags` has a number | Exact type, per-variant schema, grammar, and domain |
| **Accuracy** | Declared total 200 yet sum of items is only 160 | Arithmetic reconciliation and independent source |
| **Consistency** | Product missing `kind`, fee uses product fields, source A/B schema drift | Contract version, discriminator, standardized field names |
| **Uniqueness** | Same SKU appears twice when contract requires one line per SKU | Duplicate keys at the proper grain |
| **Timeliness** | Faulty records HELD too long; late corrections invalidate old reports | Quarantine SLA, correction/versioned restatement |

A record where every element has the right type **can still be incomplete** if the source omitted a valid element. Therefore, do not infer "validated array ⇒ 100% business completeness."

## 2. Vocabulary: Element Type Differs from Element Shape

| Term | Meaning | Example |
|---|---|---|
| **JSON type** | Primitive kind: object, array, string, number, boolean, null | `jsonb_typeof('[]'::jsonb) = 'array'` |
| **Array container type** | Type of the value at the field expected to hold a list | `"items":[]` is an array |
| **Element type** | JSON type of each individual element in an array | Object, string, null, array |
| **Object shape** | Field names + required/optional + per-field types | Product has `sku/qty/unit_price_vnd` |
| **Tagged union** | Multiple valid shapes selected by a discriminator | `kind="product"` or `kind="fee"` |
| **Homogeneous array** | Elements follow the same schema per contract | `tags:["sale","new"]` |
| **Heterogeneous array** | Elements have different schemas or JSON types | Product and fee objects |
| **Ragged array** | Nested arrays where inner arrays have varying lengths | `[[1,2],[3]]` |
| **Structural drift** | Source changes schema/shape relative to the locked contract | `qty` changes from number to string |
| **Sparse/optional field** | Field may be absent per contract | Product may omit `tags` |
| **Explicit JSON null** | Key exists with JSON `null` value | `"tags":null` |
| **Missing field** | Object lacks the key | Product missing `qty` |
| **SQL NULL** | Absence of value at the relational SQL layer | `payload IS NULL`, distinct from JSON `null` |
| **Path-qualified error** | Rule failure with exact position | `$.items[1].amount_vnd` |

### 2.1. Heterogeneity Is Not Necessarily an Error

Suppose an array declares the contract:

~~~text
items: Array<Product | Fee>

Product:
  kind="product"
  sku: string
  qty: integer
  unit_price_vnd: integer
  tags?: Array<string>

Fee:
  kind="fee"
  fee_code: enum
  amount_vnd: integer
  description?: string
~~~

Then `product` and `fee` elements **differ in shape** yet can both be valid. What matters is not "whether every object has the exact same fields," but **whether each object matches at least one allowed branch with a clear discriminator**.

Conversely, an object with `kind="product"` that lacks `qty`, or uses `amount_vnd` instead of `unit_price_vnd`, is invalid even though it is still a JSON object.

### 2.2. Same JSON Type Does Not Mean Same Business Domain

The following values all share JSON type `number`:

~~~json
[2, 2.5, -1, 0, 1000000000000]
~~~

If `qty` must be an integer from 1 to 1,000, only `2` is valid. Checking `jsonb_typeof(qty) = 'number'` **is insufficient**. Domain bounds, precision, and overflow policies are needed.

Similarly, `"SKU-001"` and `""` are both strings; only strings matching the pattern are accepted.

## 3. Sample Contract: Order Array with Two Variants

We use a **v1 contract** defined by the example, without inferring from external directories or metadata outside this lesson.

### 3.1. Root Order

~~~yaml
root_type: object
required:
  order_id: string matching "^O[0-9]{3}$"
  declared_total_vnd: positive integral JSON number, up to 1000000000000
  items: non-empty array
unknown_root_fields: reject
null_policy: explicit JSON null is NOT missing/optional
amount_currency: VND
~~~

`declared_total_vnd` is the **producer-declared total**; we verify it against the sum of valid elements. In production, proving true business accuracy also requires an **independent reference**, not just two values sent by the same producer.

### 3.2. The `product` Branch

~~~json
{
  "kind": "product",
  "sku": "SKU-001",
  "qty": 2,
  "unit_price_vnd": 100,
  "tags": ["sale", "new"]
}
~~~

| Field | Required? | Type | Domain / Rule |
|---|---|---|---|
| `kind` | Yes | string | Exact `"product"` |
| `sku` | Yes | string | `^SKU-[0-9]{3}$` |
| `qty` | Yes | integral number by value | 1–1,000 |
| `unit_price_vnd` | Yes | integral number by value | 1–1,000,000,000 |
| `tags` | No | array | If present must be an array (not null) |
| `tags[i]` | If `tags` has elements | string | Lowercase: `^[a-z][a-z0-9_-]{0,19}$`; unique within one item |

The `product` branch **forbids** unexpected fields under contract v1. Absent `tags` is valid, `tags:[]` is also valid (no tags), whereas `tags:null` or `tags:["sale",42]` is **not** valid.

Total contribution of a product:

\[
amount_{\mathrm{product}}=qty\times unit\_price\_vnd.
\]

### 3.3. The `fee` Branch

~~~json
{
  "kind": "fee",
  "fee_code": "SHIPPING",
  "amount_vnd": 50,
  "description": "Standard delivery"
}
~~~

| Field | Required? | Type | Domain / Rule |
|---|---|---|---|
| `kind` | Yes | string | Exact `"fee"` |
| `fee_code` | Yes | string | `SHIPPING` or `HANDLING` |
| `amount_vnd` | Yes | integral number by value | 1–1,000,000,000 |
| `description` | No | string | If present must be non-empty / not whitespace-only |

`amount_vnd` is the direct contribution of a fee. The `fee` branch must not contain `qty/sku/unit_price_vnd` unless the contract is explicitly upgraded to a new version. Similarly, `product` must not use `fee_code`.

### 3.4. Array-Level and Root-Level Rules

1. `items` is **required**, of type `array`, and must have at least one element.
2. Every element must be a **JSON object**; reject string, number, boolean, JSON `null`, or nested array elements.
3. Every object must have string `kind` in `product|fee`.
4. A product `sku` may appear **only once per order** per *this lesson's specific assumption*.
5. Tags within **the same product** must not repeat.
6. Unexpected fields are flagged `UNEXPECTED_FIELD` in **strict mode** of contract v1.
7. All monetary amounts and quantities use **exact integers**, without coercing from strings or rounding decimals.
8. The computed sum of items must equal `declared_total_vnd`; if there is **any structural error**, do not publish the sum as a verified result.
9. Validation **never mutates raw JSON**; it only produces candidates, rule results, dispositions, and evidence.
10. An independent source manifest / expected record count and independent reference are required before claiming source-wide completeness/accuracy.

**Limitation:** many legitimate systems allow the same SKU to appear on multiple lines (promotions, separate fulfillments, batch splits). In that case, **the lesson's unique-SKU rule must be changed** to the actual line key rather than applied blindly.

## 4. Missing, Null, Empty, and Wrong-Type Arrays: Four Distinct Situations

### 4.1. Missing Field

~~~json
{"order_id":"O021","declared_total_vnd":10}
~~~

No `items` key. This is `MISSING_ITEMS` — a completeness violation on a required field.

### 4.2. Field with JSON `null`

~~~json
{"order_id":"O007","declared_total_vnd":10,"items":null}
~~~

Key exists, yet value is **JSON `null`**. Under the lesson contract, this fails with `ITEMS_NULL`. It must **not** be turned into an empty array just to avoid a parser error.

### 4.3. Empty Array

~~~json
{"order_id":"O006","declared_total_vnd":10,"items":[]}
~~~

The container type is correctly `array`, yet **length is 0** and the contract requires at least one line: `ITEMS_EMPTY`.

If a legitimate source has orders with zero products/fees (such as drafts), design a **policy by order status** rather than treating every empty array everywhere as an error.

### 4.4. Field Exists but Is Not an Array

~~~json
{"order_id":"O008","declared_total_vnd":10,"items":"SKU-008"}
~~~

This is `ITEMS_NOT_ARRAY`. Do not auto-wrap it as `["SKU-008"]`, which still violates the element contract and hides source schema errors.

### 4.5. When Data Lives in PostgreSQL JSONB

| Expression | Meaning |
|---|---|
| `payload ? 'items'` | Does object have key `items`? |
| `jsonb_typeof(payload->'items')` | JSON type of the value at the key |
| `payload->'items' IS NULL` | SQL NULL, typically when key is missing |
| `jsonb_typeof(payload->'items') = 'null'` | Key has JSON `null` value |
| `jsonb_array_length(payload->'items')` | Safe only if value is truly a JSON array |
| `jsonb_array_elements(payload->'items')` | Safe only after guarding array type |

**Do not** write `COALESCE(payload->'items','[]'::jsonb)` and claim missing/null fields became valid arrays; that erases critical distinctions in validation results.

## 5. Validating Element Types with Exact Paths

### 5.1. Why Checking Only the Container Is Insufficient

The array below has an array container:

~~~json
[
  {"kind":"product","sku":"SKU-009","qty":1,"unit_price_vnd":10},
  "SKU-010",
  null,
  [{"kind":"fee","fee_code":"SHIPPING","amount_vnd":10}]
]
~~~

Yet each position has a different structure. With **0-based** indexing, we need these errors:

~~~text
$.items[1] -> ELEMENT_NOT_OBJECT
$.items[2] -> NULL_ITEM
$.items[3] -> NESTED_ARRAY_ITEM
~~~

Element 0 passes the `product` branch; **the entire root must still be HELD** because the remaining elements fail. Avoid "filtering out bad elements and summing the good ones" if consumers do not realize the order is missing money/lines.

### 5.2. Validating in the Right Order

A safe pipeline:

1. Validate root object and required root fields.
2. Validate `items` exists and is an array.
3. Check array length against domain bounds.
4. Expand `WITH ORDINALITY` and record **0-based index**.
5. Validate each element's JSON type.
6. Validate discriminator `kind` and select the schema branch.
7. Validate required/optional fields, unknown keys, and typed domains.
8. Validate nested arrays such as `tags`, each tag's type, and uniqueness.
9. Check order-level uniqueness (SKU/line identity per contract).
10. Only when all required constraints PASS, reconcile totals and decide publication.

### 5.3. Collect All Errors or Fail-Fast?

**Fail-fast** helps when the container type is wrong and prevents deeper traversal. However, inside a valid array of objects, collect **multiple errors by path** whenever safe and cost-effective. Example:

~~~json
{
  "kind":"product",
  "sku":"bad",
  "qty":"2",
  "unit_price_vnd":-10,
  "tags":["promo",null]
}
~~~

This can produce multiple failures:

~~~text
$.items[0].sku -> SKU_INVALID
$.items[0].qty -> QTY_INVALID
$.items[0].unit_price_vnd -> PRICE_INVALID
$.items[0].tags[1] -> TAG_ELEMENT_INVALID
~~~

Do not store only a generic `INVALID_ITEM` label; lacking path and reason codes leaves the owner unable to see which field needs fixing.

Even so, when an element is a string/null/nested array, the validator must stop checking fields inside **that element**, rather than accessing `item.sku` and emitting meaningless errors.

### 5.4. Paths Must Accompany Source Identity

Path `$.items[2].qty` only has meaning when paired with **source/delivery ID, order ID, payload version, and raw pointer**. When a source reorders elements, indices can shift; in production, also store a **stable line ID** if the contract provides one.

Do not use JSONPath or raw payloads as high-cardinality metric labels; group by reason/schema/source on dashboards and keep detailed paths in an access-controlled exception ledger.

## 6. Intentional Heterogeneity vs. Schema Drift

### 6.1. Valid Tagged Union

~~~json
[
  {"kind":"product","sku":"SKU-001","qty":2,"unit_price_vnd":100},
  {"kind":"fee","fee_code":"SHIPPING","amount_vnd":50}
]
~~~

This is an array **heterogeneous in shape** yet **contract-compliant**, because `kind` selects the rules applied to each element.

There is no global rule stating "arrays must contain identical objects." The **published schema for each path** decides.

### 6.2. Mixing Scalars and Objects Is Usually an Error Under an Object-Union Contract

~~~json
[
  {"kind":"product","sku":"SKU-001","qty":1,"unit_price_vnd":10},
  "SKU-002"
]
~~~

If a producer intends to allow a shorthand string (carrying only an SKU), it must publish a v2 schema with **lossless conversion rules**, default `qty`, and approved references. Do not treat a string as a valid product just because it matches a regex.

### 6.3. Schema Change Without Version Bump

Suppose a source suddenly sends:

~~~json
{"kind":"product","sku":"SKU-001","quantity":"2","unitPrice":100}
~~~

In v1, `qty` and `unit_price_vnd` are missing, while `quantity`/`unitPrice` are unexpected fields. This is **structural drift**. Do not silently rename on a "best effort" basis without a source mapping, effective date, and accuracy evidence.

Monitor:
- Error rates by `source × contract_version × field_path × reason`.
- New key frequency, missing key rate, element type distribution.
- Ratio of each union branch (`product`/`fee`).
- Sudden shifts in array length, nested depth, and null rate.
- Number of concurrent producer versions and cutover timestamps.

### 6.4. Unions Without an Explicit Discriminator

Trying to guess the branch by checking whether `sku` or `fee_code` is present makes an object containing both **ambiguous**. Prefer a required `kind` field. With `oneOf`-style schemas, ensure exactly one branch matches rather than silently accepting an object matching multiple schemas across versions.

## 7. Optional Elements Do Not Mean Arbitrary Types

### 7.1. Optional Fields: May Be Absent, Not Necessarily Null

A product may omit `tags`:

~~~json
{"kind":"product","sku":"SKU-003","qty":3,"unit_price_vnd":100}
~~~

Or have empty tags:

~~~json
{"kind":"product","sku":"SKU-005","qty":1,"unit_price_vnd":40,"tags":[]}
~~~

Both are valid. However, `"tags":null` is **TAGS_NOT_ARRAY** under v1, not treated as absent.

### 7.2. The `tags` Array Also Requires Element Validation

Example:

~~~json
{"kind":"product","sku":"SKU-018","qty":1,"unit_price_vnd":10,"tags":["promo",42]}
~~~

`tags` is an array, yet `tags[1]` is a number rather than a string: `TAG_ELEMENT_INVALID`.

Another example:

~~~json
{"kind":"product","sku":"SKU-019","qty":1,"unit_price_vnd":30,"tags":["promo","promo"]}
~~~

Each tag is type-valid, yet the array has a **duplicate**: `TAG_DUPLICATE`. This uniqueness rule is independent of whether `sku` is duplicated across `items`.

### 7.3. Nested Arrays Are Not Inherently Wrong Under Every Contract

If a schema defines `matrix: Array<Array<number>>`, nested arrays are valid at **that exact path**. However, the lesson's `items` is `Array<Product|Fee>`, so a nested array directly at `items[i]` must be rejected.

For matrices/ragged arrays, you may separately need:
- Row/column count rules or ragged-array allowance.
- Second-level element types.
- Maximum size/depth.
- Dimensionality, units, and shape compatibility.
- Index constraints and missingness thresholds.

Do not apply one blanket "no nested arrays" rule across every JSON column.

## 8. Integers, Decimals, and Parser Discrepancies

### 8.1. JSON `number` Is Not Automatically a Valid Integer

Examples:

~~~json
{"qty": 2}
~~~

~~~json
{"qty": 2.0}
~~~

~~~json
{"qty": 2.5}
~~~

Under the **sample contract**, values are checked for being **mathematically integral**: both `2` and `2.0` represent the integer 2; `2.5` does not. If a source requires **an integer token by exact lexical representation** (rejecting `2.0`, `2e0`), establish a **lexical-number contract**, preserve raw tokens, and use a parser supporting token inspection.

PostgreSQL `jsonb` may normalize parts of JSON number representation. Jackson can distinguish integer/floating nodes based on tokens/options. Both systems must share the same **semantic policy**, rather than one checking `isIntegralNumber` and the other checking `numeric=trunc(numeric)` while claiming identical decisions on all payloads.

### 8.2. Do Not Coerce from Strings

The value `"2"` is a JSON **string**, not a number, even though it can be parsed as a number. When v1 requires a number, it is `QTY_INVALID`. Allow conversion only when approved by a contract/version with a separate candidate stored.

### 8.3. Avoid `double` for Money

Use PostgreSQL `NUMERIC` and Java `BigDecimal` for exact arithmetic. Never use `double` to multiply quantity by price and compare for exact equality. The lesson uses integer VND, so large numbers require explicit bounds and integer overflow protection.

Even a structurally valid `declared_total_vnd` must be verified:

\[
\mathrm{calculatedTotal} =
\sum_{\mathrm{product}} qty\times unit\_price\_vnd
+\sum_{\mathrm{fee}} amount\_vnd.
\]

If structure has errors, **do not compute and publish from the remaining valid parts as a complete total**.

### 8.4. Prevent Memory/CPU Exhaustion from Abnormal Arrays

Before expanding arrays, enforce:
- Limits on payload size (bytes), maximum elements, and nesting depth.
- Limit on maximum errors emitted per payload.
- Streaming parser for large documents; avoid materializing everything unnecessarily.
- Cap recursive depth to prevent DoS from malformed data.
- Quarantining an invalid element must never discard the intact source event.

A safe principle is **validate container/length first, then expand**, with explicit resource budgets and circuit breakers.

## 9. Source Control, Snapshots, and Reproducibility

A rigorous evaluation needs metadata:

~~~yaml
data_product: order-lines
contract_version: v1
root_path: "$"
items_path: "$.items"
element_union: ["product","fee"]
discriminator: "kind"
strict_unknown_fields: true
null_policy: explicit_null_invalid_for_required_and_optional_fields
snapshot_id: demo-orders-v1
reference_snapshot_id: authoritative-ledger-v1
rule_set_version: dq-hier-v1
evaluation_cutoff_utc: "2026-12-09T12:00:00Z"
identity_grain: one_source_order_event
currency: VND
~~~

In the example, we verify **syntax/structure/field domains/declared total** on a simulated dataset. To claim true business revenue accuracy, the reference must be independent and `as_of`-aligned, rather than treating `declared_total` and `elements` from the same producer as "independent reconciliation."

### 9.1. Separating Immutable Raw, Candidates, and Publication

~~~mermaid
flowchart TD
    A["Raw JSON source + manifest"] --> B["Immutable raw + source identity"]
    B --> C{"Root/items container valid?"}
    C -->|No| H["HOLD + path + reason + owner"]
    C -->|Yes| D["Expand items WITH ORDINALITY"]
    D --> E["Validate JSON type and tagged union fields"]
    E --> F{"Elements and duplicate rules PASS?"}
    F -->|No| H
    F -->|Yes| G["Compute total NUMERIC/BigDecimal"]
    G --> I{"Declared total / reference gates PASS?"}
    I -->|No| H
    I -->|Yes| J["ACCEPT candidate + lineage"]
    H --> K["Quarantine, remediation, versioned replay"]
    J --> L["Idempotent publish + SLI/SLO"]
    K --> M["Correction -> revalidate -> restate"]
~~~

### 9.2. Row Accounting Is More Than Expanded Element Count

A root with `items=null` **produces zero item rows when expanded with a guard**. That does not mean the root vanished from the population. Use **`LEFT JOIN`/exception ledger** so all root deliveries are classified.

Using only:

~~~sql
FROM raw
CROSS JOIN LATERAL jsonb_array_elements(raw.payload->'items')
~~~

on abnormal data can error on non-arrays, or drop all roots with `items=[]` from the output, producing artificially clean KPIs. This lesson uses array guards and isolates root-level issues.

## 10. Practice Dataset: 20 Orders, One Contract, Many Error Shapes

### 10.1. Scope and Assumptions

- There are **20 physical order deliveries** named D01–D20; each delivery is a distinct order O001–O020.
- All JSON is syntactically valid; a subset is **structurally non-compliant**. This example has no container-level JSON parse syntax errors; parse failures are covered in separate exercises.
- Two valid branches: `product` and `fee`. An array may mix them by `kind`.
- Element-computed totals are published only when **all required structural/semantic checks PASS**.
- Comparing `declared_total_vnd` against computed sum is **internal reconciliation**; accounting verification still requires an independent authoritative source.
- For `product`, `qty`/`unit_price_vnd` and fee `amount_vnd` are positive integral numbers, rejecting string/boolean/null.
- Array semantics in this lesson follow **strict contract v1**. Another policy might accept empty arrays, optional `null`, or duplicate SKUs, but must declare/version it explicitly.

### 10.2. Two Accepted Examples

Order with both valid `product` and `fee` variants:

~~~json
{
  "order_id":"O002",
  "declared_total_vnd":350,
  "items":[
    {"kind":"product","sku":"SKU-002","qty":1,"unit_price_vnd":300},
    {"kind":"fee","fee_code":"SHIPPING","amount_vnd":50}
  ]
}
~~~

Order with only a valid `fee`:

~~~json
{
  "order_id":"O004",
  "declared_total_vnd":75,
  "items":[
    {"kind":"fee","fee_code":"HANDLING","amount_vnd":75,"description":"Packing"}
  ]
}
~~~

Both **ACCEPT** even though not every order has the same components; the variation stays **within the union contract**, not schema drift.

### 10.3. Golden Matrix of the 20 Deliveries

| Delivery | Order | Characteristic | Primary Result |
|---|---|---|---|
| D01 | O001 | Product qty2 × unit100, total200 | ACCEPT |
| D02 | O002 | Product300 + fee SHIPPING50 | ACCEPT |
| D03 | O003 | Product qty3 × 100, tags sale/new | ACCEPT |
| D04 | O004 | Fee-only HANDLING75 | ACCEPT |
| D05 | O005 | Product qty1 × 40, `tags:[]` | ACCEPT |
| D06 | O006 | `items:[]` | ITEMS_EMPTY |
| D07 | O007 | `items:null` | ITEMS_NULL |
| D08 | O008 | `items:"not an array"` | ITEMS_NOT_ARRAY |
| D09 | O009 | `items:["SKU-009"]` | ELEMENT_NOT_OBJECT |
| D10 | O010 | `items:[null]` | NULL_ITEM |
| D11 | O011 | `items:[[{"kind":"product",...}]]` | NESTED_ARRAY_ITEM |
| D12 | O012 | Product missing `qty` | MISSING_QTY |
| D13 | O013 | Product `qty:"2"` | QTY_INVALID |
| D14 | O014 | Product `qty:1.5` | QTY_INVALID |
| D15 | O015 | Undeclared `kind:"coupon"` | UNKNOWN_KIND |
| D16 | O016 | Fee missing `amount_vnd` | MISSING_AMOUNT |
| D17 | O017 | Two products with duplicate SKU | DUPLICATE_SKU |
| D18 | O018 | `tags:["promo",42]` | TAG_ELEMENT_INVALID |
| D19 | O019 | `tags:["promo","promo"]` | TAG_DUPLICATE |
| D20 | O020 | Product 2×80=160 yet declared200 | TOTAL_MISMATCH |

Expected summary:

\[
N_{\mathrm{raw}}=20=5\ \mathrm{ACCEPT}+15\ \mathrm{HOLD}.
\]

The five accepted orders have **1, 2, 1, 1, 1 line items** respectively, totaling **6 valid and publishable line items**. Total:

\[
200+350+300+75+40=\mathbf{965\ VND}.
\]

Counting **every element** across source fields that are actually arrays (including invalid-type elements) yields **19** elements. That number does **not** imply 19 valid lines, because many orders contain errors and are not published.

### 10.4. Boundaries of the Example

- Do not call ACCEPT a certificate of absolute business accuracy: there is no independent settlement ledger yet.
- Do not drop the 15 HOLD orders from source-quality metric denominators.
- Do not auto-fix `"2"` to number 2, `qty:1.5` to 1 or 2, or merge duplicate SKUs.
- Do not replace `items:null` with `[]` or treat a standalone object as a single-element array.
- Do not treat `D17 DUPLICATE_SKU` as an error in every application; it is required **by the lesson's one-line-per-SKU contract**.

## 11. PostgreSQL: Creating Raw JSONB, Checking Containers and Array Elements

The hands-on section uses PostgreSQL with `JSONB` and common core functions. **Run the blocks within the same session**, because the examples use `TEMP TABLE` and functions in `pg_temp`. Do not alter other tables.

### 11.1. Table of 20 Raw Documents

~~~sql
CREATE TEMP TABLE dq_hier_raw (
    delivery_id TEXT PRIMARY KEY,
    payload JSONB NOT NULL
);

INSERT INTO dq_hier_raw (delivery_id,payload) VALUES
('D01',
 '{"order_id":"O001","declared_total_vnd":200,
   "items":[{"kind":"product","sku":"SKU-001",
             "qty":2,"unit_price_vnd":100}]}'::jsonb),
('D02',
 '{"order_id":"O002","declared_total_vnd":350,
   "items":[{"kind":"product","sku":"SKU-002",
             "qty":1,"unit_price_vnd":300},
            {"kind":"fee","fee_code":"SHIPPING",
             "amount_vnd":50}]}'::jsonb),
('D03',
 '{"order_id":"O003","declared_total_vnd":300,
   "items":[{"kind":"product","sku":"SKU-003",
             "qty":3,"unit_price_vnd":100,
             "tags":["sale","new"]}]}'::jsonb),
('D04',
 '{"order_id":"O004","declared_total_vnd":75,
   "items":[{"kind":"fee","fee_code":"HANDLING",
             "amount_vnd":75,"description":"Packing"}]}'::jsonb),
('D05',
 '{"order_id":"O005","declared_total_vnd":40,
   "items":[{"kind":"product","sku":"SKU-005",
             "qty":1,"unit_price_vnd":40,"tags":[]}]}'::jsonb),
('D06',
 '{"order_id":"O006","declared_total_vnd":10,
   "items":[]}'::jsonb),
('D07',
 '{"order_id":"O007","declared_total_vnd":10,
   "items":null}'::jsonb),
('D08',
 '{"order_id":"O008","declared_total_vnd":10,
   "items":"not an array"}'::jsonb),
('D09',
 '{"order_id":"O009","declared_total_vnd":10,
   "items":["SKU-009"]}'::jsonb),
('D10',
 '{"order_id":"O010","declared_total_vnd":10,
   "items":[null]}'::jsonb),
('D11',
 '{"order_id":"O011","declared_total_vnd":10,
   "items":[[{"kind":"product","sku":"SKU-011",
              "qty":1,"unit_price_vnd":10}]]}'::jsonb),
('D12',
 '{"order_id":"O012","declared_total_vnd":10,
   "items":[{"kind":"product","sku":"SKU-012",
             "unit_price_vnd":10}]}'::jsonb),
('D13',
 '{"order_id":"O013","declared_total_vnd":20,
   "items":[{"kind":"product","sku":"SKU-013",
             "qty":"2","unit_price_vnd":10}]}'::jsonb),
('D14',
 '{"order_id":"O014","declared_total_vnd":15,
   "items":[{"kind":"product","sku":"SKU-014",
             "qty":1.5,"unit_price_vnd":10}]}'::jsonb),
('D15',
 '{"order_id":"O015","declared_total_vnd":10,
   "items":[{"kind":"coupon","amount_vnd":10}]}'::jsonb),
('D16',
 '{"order_id":"O016","declared_total_vnd":10,
   "items":[{"kind":"fee","fee_code":"SHIPPING"}]}'::jsonb),
('D17',
 '{"order_id":"O017","declared_total_vnd":30,
   "items":[{"kind":"product","sku":"SKU-017",
             "qty":1,"unit_price_vnd":10},
            {"kind":"product","sku":"SKU-017",
             "qty":1,"unit_price_vnd":20}]}'::jsonb),
('D18',
 '{"order_id":"O018","declared_total_vnd":10,
   "items":[{"kind":"product","sku":"SKU-018",
             "qty":1,"unit_price_vnd":10,
             "tags":["promo",42]}]}'::jsonb),
('D19',
 '{"order_id":"O019","declared_total_vnd":30,
   "items":[{"kind":"product","sku":"SKU-019",
             "qty":1,"unit_price_vnd":30,
             "tags":["promo","promo"]}]}'::jsonb),
('D20',
 '{"order_id":"O020","declared_total_vnd":200,
   "items":[{"kind":"product","sku":"SKU-020",
             "qty":2,"unit_price_vnd":80}]}'::jsonb);
~~~

No statement mutates payloads after insertion. Every source correction should be a **separate delivery/version with lineage**, never altering raw to beautify metrics.

### 11.2. Profiling Container, Missing/Null/Empty

~~~sql
SELECT
    r.delivery_id,
    r.payload ? 'items' AS key_exists,
    jsonb_typeof(r.payload->'items') AS items_type,
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN jsonb_array_length(r.payload->'items')
    END AS array_length
FROM dq_hier_raw AS r
ORDER BY r.delivery_id;
~~~

Notable rows:

~~~text
D05 key_exists=true,  items_type=array,  array_length=1
D06 key_exists=true,  items_type=array,  array_length=0
D07 key_exists=true,  items_type=null,   array_length=NULL
D08 key_exists=true,  items_type=string, array_length=NULL
~~~

On row D07, `items_type=null` is the **type-name string for JSON null returned by `jsonb_typeof`**, not SQL NULL. If a root omits the `items` key, `items_type` is SQL NULL.

### 11.3. Safely Expanding Arrays While Retaining Problematic Roots

~~~sql
SELECT
    r.delivery_id,
    t.ordinality - 1 AS element_index_zero_based,
    jsonb_typeof(t.elem) AS element_type,
    t.elem
FROM dq_hier_raw AS r
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS t(elem,ordinality) ON TRUE
ORDER BY r.delivery_id,t.ordinality;
~~~

D06, D07, and D08 **still have a root-representative row** due to `LEFT JOIN LATERAL`, with `elem` and `ordinality` as SQL NULL. **Do not** infer a `NULL_ELEMENT` from these placeholder rows; they are simply rows with no elements to join.

By contrast, D10's array genuinely contains JSON `null`: `jsonb_typeof(t.elem)='null'`, ordinal=1, completely distinct from the left-join placeholder.

**The `CASE` guard here only protects expansion from runtime failure; it does not make an invalidly typed field valid.** Separate root-level issues are required for D06/D07/D08.

### 11.4. Type Distribution of Actual Elements

~~~sql
WITH expanded AS (
    SELECT
      r.delivery_id,
      t.elem, t.ordinality
    FROM dq_hier_raw AS r
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
          WHEN jsonb_typeof(r.payload->'items')='array'
            THEN r.payload->'items'
          ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS t(elem,ordinality)
)
SELECT
    jsonb_typeof(elem) AS element_type,
    COUNT(*) AS element_count
FROM expanded
GROUP BY jsonb_typeof(elem)
ORDER BY element_type;
~~~

Count over actual elements, not `LEFT JOIN` placeholders. Expected total **19** elements, spanning objects, string, JSON `null`, and nested array.

A chart saying "99% objects," even if accurate in frequency, **does not verify** that those objects have the right fields and correct totals.

### 11.5. Detecting the `kind` Field and Missing Branches

~~~sql
SELECT
    r.delivery_id,
    t.ordinality - 1 AS item_index,
    jsonb_typeof(t.elem) AS element_type,
    CASE
      WHEN jsonb_typeof(t.elem)='object'
        THEN t.elem->>'kind'
    END AS kind_text
FROM dq_hier_raw AS r
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS t(elem,ordinality)
ORDER BY r.delivery_id,t.ordinality;
~~~

`kind_text` may be SQL NULL if the object omits `kind`, or if the element is not an object. To distinguish them, combine **`element_type`** with **key existence** at the proper scope.

## 12. PostgreSQL: Helper for Checking Exact Integral Numbers

### 12.1. Type Guard Before Casting

The function below accepts JSON numbers whose value is **mathematically integral** within a bounded range. It does not coerce JSON strings to numeric.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_integral_range(
    v JSONB,
    lower_bound NUMERIC,
    upper_bound NUMERIC
)
RETURNS BOOLEAN
LANGUAGE SQL
IMMUTABLE
AS $dq_numeric$
    SELECT CASE
      WHEN jsonb_typeof(v)='number' THEN
        (v #>> '{}')::numeric
          BETWEEN lower_bound AND upper_bound
        AND
        (v #>> '{}')::numeric =
          trunc((v #>> '{}')::numeric)
      ELSE FALSE
    END;
$dq_numeric$;
~~~

Usage:

~~~sql
SELECT
    pg_temp.dq_integral_range('2'::jsonb,1,1000)
        AS two_ok,
    pg_temp.dq_integral_range('2.0'::jsonb,1,1000)
        AS two_point_zero_ok,
    pg_temp.dq_integral_range('2.5'::jsonb,1,1000)
        AS fractional_fail,
    pg_temp.dq_integral_range('"2"'::jsonb,1,1000)
        AS string_fail,
    pg_temp.dq_integral_range('true'::jsonb,1,1000)
        AS boolean_fail,
    pg_temp.dq_integral_range('null'::jsonb,1,1000)
        AS json_null_fail;
~~~

Expected respectively: **true, true, false, false, false, false**.

**Note:** PostgreSQL JSONB stores numbers using numeric representation, not always preserving the input lexeme verbatim. For contracts requiring distinguishing `2` from `2.0` or `2e0`, validate at the **raw parser/token level** before converting to JSONB. This function checks integrality by value.

### 12.2. Why Not Use `(v #>> '{}')::int` Directly?

If `v` is string `"oops"` or a number exceeding integer range, casting can raise an exception; a handful of faulty records can abort an entire batch. The helper casts only when JSON type is `number`; it uses `NUMERIC` for exact arithmetic and range checks before downstream operations.

For extremely large or malicious payloads, beyond helpers you also need **limits on bytes, nesting, evaluation time, and error count**. PostgreSQL JSONB itself limits parseable numerics, yet that does not replace pipeline resource budgets.

## 13. PostgreSQL: Root and Per-Element Validator by Tagged Union

### 13.1. Function Emitting **Multiple** Errors with JSONPath

Function `pg_temp.dq_validate_order` returns **0 rows when all conditions pass**, or one row `(reason_code,json_path)` per rule failure. It only reads input without modifying the payload. In production, also include `rule_id`, `severity`, `schema_version`, and `evaluation_status`.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_validate_order(
    p JSONB
)
RETURNS TABLE (
    reason_code TEXT,
    json_path TEXT
)
LANGUAGE plpgsql
AS $dq_validate$
DECLARE
    r RECORD;
    tag_rec RECORD;
    key_name TEXT;
    v_items JSONB;
    v_item JSONB;
    v_index INTEGER;
    v_kind TEXT;
    v_sku TEXT;
    v_qty NUMERIC;
    v_price NUMERIC;
    v_fee NUMERIC;
    v_declared NUMERIC;
    v_calculated NUMERIC := 0;
    v_issue_count INTEGER := 0;
    v_seen_skus TEXT[] := ARRAY[]::TEXT[];
    v_seen_tags TEXT[];
    v_tag TEXT;
BEGIN
    -- Root must be a JSON object.
    IF jsonb_typeof(p) IS DISTINCT FROM 'object' THEN
        reason_code := 'ROOT_NOT_OBJECT';
        json_path := '$';
        RETURN NEXT;
        RETURN;
    END IF;

    -- Root key and declared amount validations.
    IF NOT (p ? 'order_id') THEN
        reason_code := 'MISSING_ORDER_ID';
        json_path := '$.order_id';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    ELSIF jsonb_typeof(p->'order_id') <> 'string'
       OR (p->>'order_id') !~ '^O[0-9]{3}$' THEN
        reason_code := 'ORDER_ID_INVALID';
        json_path := '$.order_id';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    END IF;

    IF NOT (p ? 'declared_total_vnd') THEN
        reason_code := 'MISSING_DECLARED_TOTAL';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    ELSIF NOT pg_temp.dq_integral_range(
        p->'declared_total_vnd', 1, 1000000000000
    ) THEN
        reason_code := 'DECLARED_TOTAL_INVALID';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    ELSE
        v_declared :=
            (p->>'declared_total_vnd')::NUMERIC;
    END IF;

    -- Strict root schema: extra root keys are invalid.
    FOR key_name IN SELECT jsonb_object_keys(p)
    LOOP
        IF key_name NOT IN (
            'order_id','declared_total_vnd','items'
        ) THEN
            reason_code := 'UNEXPECTED_ROOT_FIELD';
            json_path := '$.' || key_name;
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
        END IF;
    END LOOP;

    -- Container check: distinguish missing, JSON null, wrong type.
    IF NOT (p ? 'items') THEN
        reason_code := 'MISSING_ITEMS';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    ELSIF jsonb_typeof(p->'items')='null' THEN
        reason_code := 'ITEMS_NULL';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    ELSIF jsonb_typeof(p->'items') <> 'array' THEN
        reason_code := 'ITEMS_NOT_ARRAY';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    END IF;

    v_items := p->'items';

    IF jsonb_array_length(v_items)=0 THEN
        reason_code := 'ITEMS_EMPTY';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    END IF;

    -- With array type established, it is safe to expand.
    FOR r IN
        SELECT
            x.elem,
            x.ord - 1 AS idx
        FROM jsonb_array_elements(v_items)
             WITH ORDINALITY AS x(elem,ord)
        ORDER BY x.ord
    LOOP
        v_item := r.elem;
        v_index := r.idx;
        v_qty := NULL;
        v_price := NULL;
        v_fee := NULL;

        IF jsonb_typeof(v_item)='null' THEN
            reason_code := 'NULL_ITEM';
            json_path := format(
                '$.items[%s]',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        ELSIF jsonb_typeof(v_item)='array' THEN
            reason_code := 'NESTED_ARRAY_ITEM';
            json_path := format(
                '$.items[%s]',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        ELSIF jsonb_typeof(v_item) <> 'object' THEN
            reason_code := 'ELEMENT_NOT_OBJECT';
            json_path := format(
                '$.items[%s]',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        END IF;

        IF NOT (v_item ? 'kind') THEN
            reason_code := 'MISSING_KIND';
            json_path := format(
                '$.items[%s].kind',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        ELSIF jsonb_typeof(v_item->'kind') <> 'string' THEN
            reason_code := 'KIND_INVALID';
            json_path := format(
                '$.items[%s].kind',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        END IF;

        v_kind := v_item->>'kind';
        IF v_kind NOT IN ('product','fee') THEN
            reason_code := 'UNKNOWN_KIND';
            json_path := format(
                '$.items[%s].kind',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        END IF;

        IF v_kind='product' THEN
            -- No uncontracted keys in product v1.
            FOR key_name IN
                SELECT jsonb_object_keys(v_item)
            LOOP
                IF key_name NOT IN (
                    'kind','sku','qty',
                    'unit_price_vnd','tags'
                ) THEN
                    reason_code := 'UNEXPECTED_FIELD';
                    json_path := format(
                        '$.items[%s].%s',
                        v_index,key_name);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                END IF;
            END LOOP;

            IF NOT (v_item ? 'sku') THEN
                reason_code := 'MISSING_SKU';
                json_path := format(
                    '$.items[%s].sku',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF jsonb_typeof(v_item->'sku') <> 'string'
               OR (v_item->>'sku') !~ '^SKU-[0-9]{3}$' THEN
                reason_code := 'SKU_INVALID';
                json_path := format(
                    '$.items[%s].sku',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_sku := v_item->>'sku';

                IF v_sku = ANY(v_seen_skus) THEN
                    reason_code := 'DUPLICATE_SKU';
                    json_path := format(
                        '$.items[%s].sku',v_index);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                ELSE
                    v_seen_skus :=
                        array_append(v_seen_skus,v_sku);
                END IF;
            END IF;

            IF NOT (v_item ? 'qty') THEN
                reason_code := 'MISSING_QTY';
                json_path := format(
                    '$.items[%s].qty',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF NOT pg_temp.dq_integral_range(
                v_item->'qty',1,1000
            ) THEN
                reason_code := 'QTY_INVALID';
                json_path := format(
                    '$.items[%s].qty',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_qty := (v_item->>'qty')::NUMERIC;
            END IF;

            IF NOT (v_item ? 'unit_price_vnd') THEN
                reason_code := 'MISSING_PRICE';
                json_path := format(
                    '$.items[%s].unit_price_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF NOT pg_temp.dq_integral_range(
                v_item->'unit_price_vnd',1,1000000000
            ) THEN
                reason_code := 'PRICE_INVALID';
                json_path := format(
                    '$.items[%s].unit_price_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_price :=
                    (v_item->>'unit_price_vnd')::NUMERIC;
            END IF;

            IF v_item ? 'tags' THEN
                IF jsonb_typeof(v_item->'tags') <> 'array' THEN
                    reason_code := 'TAGS_NOT_ARRAY';
                    json_path := format(
                        '$.items[%s].tags',v_index);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                ELSE
                    v_seen_tags := ARRAY[]::TEXT[];
                    FOR tag_rec IN
                        SELECT
                            t.tag_value,
                            t.ord - 1 AS idx
                        FROM jsonb_array_elements(
                            v_item->'tags'
                        ) WITH ORDINALITY
                          AS t(tag_value,ord)
                        ORDER BY t.ord
                    LOOP
                        IF jsonb_typeof(
                            tag_rec.tag_value
                        ) <> 'string' THEN
                            reason_code := 'TAG_ELEMENT_INVALID';
                            json_path := format(
                                '$.items[%s].tags[%s]',
                                v_index,tag_rec.idx);
                            RETURN NEXT;
                            v_issue_count := v_issue_count+1;
                        ELSIF (tag_rec.tag_value #>> '{}')
                            !~ '^[a-z][a-z0-9_-]{0,19}$' THEN
                            reason_code := 'TAG_ELEMENT_INVALID';
                            json_path := format(
                                '$.items[%s].tags[%s]',
                                v_index,tag_rec.idx);
                            RETURN NEXT;
                            v_issue_count := v_issue_count+1;
                        ELSE
                            v_tag := (
                                tag_rec.tag_value #>> '{}'
                            );
                            IF v_tag = ANY(v_seen_tags) THEN
                                reason_code := 'TAG_DUPLICATE';
                                json_path := format(
                                    '$.items[%s].tags[%s]',
                                    v_index,tag_rec.idx);
                                RETURN NEXT;
                                v_issue_count := v_issue_count+1;
                            ELSE
                                v_seen_tags :=
                                    array_append(v_seen_tags,v_tag);
                            END IF;
                        END IF;
                    END LOOP;
                END IF;
            END IF;

            IF v_qty IS NOT NULL AND v_price IS NOT NULL
            THEN
                v_calculated :=
                    v_calculated + v_qty*v_price;
            END IF;

        ELSIF v_kind='fee' THEN
            FOR key_name IN
                SELECT jsonb_object_keys(v_item)
            LOOP
                IF key_name NOT IN (
                    'kind','fee_code',
                    'amount_vnd','description'
                ) THEN
                    reason_code := 'UNEXPECTED_FIELD';
                    json_path := format(
                        '$.items[%s].%s',
                        v_index,key_name);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                END IF;
            END LOOP;

            IF NOT (v_item ? 'fee_code') THEN
                reason_code := 'MISSING_FEE_CODE';
                json_path := format(
                    '$.items[%s].fee_code',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF jsonb_typeof(
                v_item->'fee_code'
            ) <> 'string'
               OR v_item->>'fee_code' NOT IN (
                   'SHIPPING','HANDLING'
               ) THEN
                reason_code := 'FEE_CODE_INVALID';
                json_path := format(
                    '$.items[%s].fee_code',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            END IF;

            IF NOT (v_item ? 'amount_vnd') THEN
                reason_code := 'MISSING_AMOUNT';
                json_path := format(
                    '$.items[%s].amount_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF NOT pg_temp.dq_integral_range(
                v_item->'amount_vnd',1,1000000000
            ) THEN
                reason_code := 'AMOUNT_INVALID';
                json_path := format(
                    '$.items[%s].amount_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_fee :=
                    (v_item->>'amount_vnd')::NUMERIC;
            END IF;

            IF v_item ? 'description' THEN
                IF jsonb_typeof(
                    v_item->'description'
                ) <> 'string'
                   OR btrim(
                       v_item->>'description'
                   ) = '' THEN
                    reason_code := 'DESCRIPTION_INVALID';
                    json_path := format(
                        '$.items[%s].description',v_index);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                END IF;
            END IF;

            IF v_fee IS NOT NULL THEN
                v_calculated := v_calculated + v_fee;
            END IF;
        END IF;
    END LOOP;

    -- Compare totals only when structure and all domains passed.
    IF v_issue_count=0
       AND v_declared IS NOT NULL
       AND v_calculated <> v_declared THEN
        reason_code := 'TOTAL_MISMATCH';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
    END IF;
END;
$dq_validate$;
~~~

### 13.2. Key Validation Design Decisions

- **Missing vs. `null`:** uses `?` to verify key existence, then `jsonb_typeof` to verify type.
- **Fail-safe container:** if `items` is not an array, the function never calls `jsonb_array_elements` and therefore avoids runtime scalar errors.
- **0-based path:** PostgreSQL `WITH ORDINALITY` starts at 1, subtracting 1 before formatting `$.items[i]`.
- **Tagged union:** `kind` selects the `product` or `fee` branch; unknown `kind` is HELD.
- **Optional `tags`:** absent is valid; present JSON `null` is invalid. `tags` containing numbers or duplicates still emit errors by index.
- **Duplicate SKU:** `v_seen_skus` is scoped to one root; identical SKUs across two distinct orders are not flagged as source-wide duplicates.
- **All failures:** an object violating multiple fields can emit multiple error rows; a non-object element avoids accessing child fields.
- **Exact numbers:** `NUMERIC` computes `qty × price` and sums fees, checking total only after required rules PASS.
- **Raw immutability:** the validator only returns errors. It does not turn a string `qty` into a number or filter out bad elements to publish the rest.
- **Strict unknown fields:** unexpected root/product/fee fields are HELD in v1. A forward-compatible environment needs an extension/field namespace policy and a different contract version.

The illustrative function does not cap array length or error count. Production must enforce **max payload bytes, max array length, max nested depth, error cap, and execution timeout** at the ingress/validator layer, especially for externally controlled payloads.

### 13.3. Additional Function Tests Without Altering Raw Data

~~~sql
-- D11: nested array element; expected NESTED_ARRAY_ITEM.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O011","declared_total_vnd":10,
    "items":[[{"kind":"product","sku":"SKU-011",
               "qty":1,"unit_price_vnd":10}]]}'::jsonb
);

-- Missing vs JSON null are distinct:
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10}'::jsonb
);

SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":null}'::jsonb
);

-- Optional tags JSON null is NOT optional absence.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"kind":"product","sku":"SKU-021",
              "qty":1,"unit_price_vnd":10,
              "tags":null}]}'::jsonb
);

-- Missing discriminator, unknown field, boolean amount.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"sku":"SKU-021",
              "qty":1,"unit_price_vnd":10}]}'::jsonb
);

SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"kind":"product","sku":"SKU-021",
              "qty":1,"unit_price_vnd":10,
              "debug":true}]}'::jsonb
);

SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"kind":"fee","fee_code":"SHIPPING",
              "amount_vnd":true}]}'::jsonb
);
~~~

Expected respectively: `NESTED_ARRAY_ITEM`, `MISSING_ITEMS`, `ITEMS_NULL`, `TAGS_NOT_ARRAY`, `MISSING_KIND`, `UNEXPECTED_FIELD`, `AMOUNT_INVALID`. The examples in this section are **standalone test queries** and do not increase the main dataset's delivery count of 20.

## 14. PostgreSQL: Per-Rule Results and Order-Grain Decisions

### 14.1. Issues and Paths View

~~~sql
CREATE TEMP VIEW dq_hier_issues AS
SELECT
    r.delivery_id,
    e.reason_code,
    e.json_path
FROM dq_hier_raw AS r
CROSS JOIN LATERAL pg_temp.dq_validate_order(
    r.payload
) AS e;
~~~

The validator function **returns 0 rows for valid orders**, and multiple rows if an order violates multiple rules. The raw table supplies the denominator; never treat the error list as the complete set of received orders.

~~~sql
CREATE TEMP VIEW dq_hier_decisions AS
SELECT
    r.delivery_id,
    r.payload->>'order_id' AS order_id,
    (
        SELECT COUNT(*)
        FROM dq_hier_issues AS i
        WHERE i.delivery_id=r.delivery_id
    ) AS issue_count,
    CASE WHEN EXISTS (
        SELECT 1
        FROM dq_hier_issues AS i
        WHERE i.delivery_id=r.delivery_id
    ) THEN 'HOLD' ELSE 'ACCEPT' END
        AS disposition
FROM dq_hier_raw AS r;
~~~

Querying from `dq_hier_raw` retains **all roots D01–D20**, including `items:[]` or `items:null`; a direct `CROSS JOIN jsonb_array_elements` would drop those roots.

### 14.2. Golden Issues by Path

~~~sql
SELECT
    delivery_id,
    reason_code,
    json_path
FROM dq_hier_issues
ORDER BY delivery_id,json_path,reason_code;
~~~

| Delivery | Reason code | JSONPath |
|---|---|---|
| D06 | ITEMS_EMPTY | `$.items` |
| D07 | ITEMS_NULL | `$.items` |
| D08 | ITEMS_NOT_ARRAY | `$.items` |
| D09 | ELEMENT_NOT_OBJECT | `$.items[0]` |
| D10 | NULL_ITEM | `$.items[0]` |
| D11 | NESTED_ARRAY_ITEM | `$.items[0]` |
| D12 | MISSING_QTY | `$.items[0].qty` |
| D13 | QTY_INVALID | `$.items[0].qty` |
| D14 | QTY_INVALID | `$.items[0].qty` |
| D15 | UNKNOWN_KIND | `$.items[0].kind` |
| D16 | MISSING_AMOUNT | `$.items[0].amount_vnd` |
| D17 | DUPLICATE_SKU | `$.items[1].sku` |
| D18 | TAG_ELEMENT_INVALID | `$.items[0].tags[1]` |
| D19 | TAG_DUPLICATE | `$.items[0].tags[1]` |
| D20 | TOTAL_MISMATCH | `$.declared_total_vnd` |

D01–D05 have **zero** errors. If an element has 4 errors, `dq_hier_issues` logs 4 rows, yet that is still **one HELD order**. Use `COUNT(DISTINCT delivery_id)` for affected roots.

### 14.3. Row Accounting and Profiling

~~~sql
SELECT
    COUNT(*) AS raw_orders,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPT'
    ) AS accepted_orders,
    COUNT(*) FILTER (
      WHERE disposition='HOLD'
    ) AS held_orders,
    SUM(issue_count) AS issue_rows
FROM dq_hier_decisions;

SELECT
    reason_code,
    COUNT(*) AS issues,
    COUNT(DISTINCT delivery_id) AS affected_orders
FROM dq_hier_issues
GROUP BY reason_code
ORDER BY issues DESC,reason_code;
~~~

Expected:

~~~text
raw_orders=20
accepted_orders=5
held_orders=15
issue_rows=15
QTY_INVALID=2 issues; all other reason codes=1
~~~

General formula:

\[
N_{\mathrm{raw}}=N_{\mathrm{ACCEPT}}+N_{\mathrm{HOLD}}.
\]

`issue_rows` does not always equal `held_orders`, because a real order can fail at multiple locations.

### 14.4. Do Not "Fix" by Deleting Errors

If an order has 3 items and one item fails, filtering out the bad item and summing the remaining two **does not prove the order is complete**. For the financial example, the entire order is **HOLD** until the source is fixed or an approved correction arrives.

A lower-risk analytics product might publish partial data, but must tag `PARTIAL/PROVISIONAL`, excluded element count, sample size, and affected list rather than silently pretending completeness.

## 15. PostgreSQL: Summing Only Lines of Valid Orders

### 15.1. Materialize Accepted Subset Then Expand

~~~sql
CREATE TEMP VIEW dq_hier_accepted_lines AS
WITH accepted AS MATERIALIZED (
    SELECT
        r.delivery_id,
        r.payload
    FROM dq_hier_raw AS r
    JOIN dq_hier_decisions AS d
      ON d.delivery_id=r.delivery_id
    WHERE d.disposition='ACCEPT'
)
SELECT
    a.delivery_id,
    a.payload->>'order_id' AS order_id,
    x.ord - 1 AS element_index,
    x.item->>'kind' AS kind,
    CASE
      WHEN x.item->>'kind'='product' THEN
        (x.item->>'qty')::NUMERIC
        * (x.item->>'unit_price_vnd')::NUMERIC
      WHEN x.item->>'kind'='fee' THEN
        (x.item->>'amount_vnd')::NUMERIC
    END AS contribution_vnd
FROM accepted AS a
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(a.payload->'items')='array'
        THEN a.payload->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS x(item,ord);
~~~

Filtering first then expanding ensures: **numeric CASTs apply only to orders that passed the validator**. `MATERIALIZED` enforces a clear CTE boundary in supporting PostgreSQL versions, while `CASE` shields `jsonb_array_elements` against accidental container refactoring.

For production durability/performance, persist candidates and rule results in a **durable evaluation table** with `source_event_id,rule_version,reference_version`; an illustrative view is not an operational transaction.

### 15.2. Totals by Branch and Across All Accepted Orders

~~~sql
SELECT
    kind,
    COUNT(*) AS line_count,
    SUM(contribution_vnd) AS amount_vnd
FROM dq_hier_accepted_lines
GROUP BY kind
ORDER BY kind;

SELECT
    COUNT(*) AS accepted_line_count,
    COUNT(DISTINCT delivery_id) AS accepted_orders,
    SUM(contribution_vnd) AS accepted_amount_vnd
FROM dq_hier_accepted_lines;
~~~

Result:

~~~text
fee:     2 lines, 125 VND
product: 4 lines, 840 VND

accepted_line_count=6
accepted_orders=5
accepted_amount_vnd=965
~~~

### 15.3. Internal Reconciliation per Order

~~~sql
SELECT
    r.delivery_id,
    r.payload->>'order_id' AS order_id,
    (r.payload->>'declared_total_vnd')::NUMERIC
        AS declared_vnd,
    SUM(l.contribution_vnd) AS calculated_vnd,
    (r.payload->>'declared_total_vnd')::NUMERIC
        = SUM(l.contribution_vnd) AS reconciled
FROM dq_hier_raw AS r
JOIN dq_hier_accepted_lines AS l
  ON l.delivery_id=r.delivery_id
GROUP BY r.delivery_id,r.payload
ORDER BY r.delivery_id;
~~~

Result:

~~~text
D01: declared200, calculated200, true
D02: declared350, calculated350, true
D03: declared300, calculated300, true
D04: declared75,  calculated75,  true
D05: declared40,  calculated40,  true
~~~

D20 has declared 200 while product 2×80=160, hence **TOTAL_MISMATCH**, and never appears in `accepted_lines`.

### 15.4. Distinguishing Expanded Elements from Accepted Lines

~~~sql
WITH elements AS (
  SELECT r.delivery_id, x.item
  FROM dq_hier_raw AS r
  CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
  ) AS x(item)
)
SELECT
  COUNT(*) AS all_array_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='object'
  ) AS object_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='array'
  ) AS nested_array_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='string'
  ) AS string_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='null'
  ) AS json_null_elements
FROM elements;
~~~

Expected:

~~~text
all_array_elements=19
object_elements=16
nested_array_elements=1
string_elements=1
json_null_elements=1
~~~

**19 actual expanded elements** differs from **6 valid lines of the five accepted orders**. Mixing the two quantities creates wrong-grain metrics; dashboards should explicitly distinguish `physical roots / physical array elements / accepted roots / accepted lines`.

## 16. Independent Reference and Publication Gate

### 16.1. Mock Reference for the Accepted Subset

Assume an **independent** ledger has confirmed totals of the five structurally valid orders:

~~~sql
CREATE TEMP TABLE dq_hier_reference (
  order_id TEXT PRIMARY KEY,
  ledger_total_vnd NUMERIC(20,0) NOT NULL
    CHECK (ledger_total_vnd > 0)
);

INSERT INTO dq_hier_reference VALUES
  ('O001',200),('O002',350),('O003',300),
  ('O004',75),('O005',40);
~~~

**Critical assumption:** this demo table stands in for an external evidence source; production must verify `snapshot_id, completeness, as_of, owner, currency`. Do not extract `declared_total_vnd` from raw as the ledger and call that comparison independent accuracy.

### 16.2. Reference Reconciliation

~~~sql
WITH accepted_totals AS (
  SELECT
    order_id,
    SUM(contribution_vnd) AS calculated_vnd
  FROM dq_hier_accepted_lines
  GROUP BY order_id
)
SELECT
  a.order_id,
  a.calculated_vnd,
  l.ledger_total_vnd,
  CASE
    WHEN l.order_id IS NULL
      THEN 'HOLD_REFERENCE_MISSING'
    WHEN a.calculated_vnd=l.ledger_total_vnd
      THEN 'READY_FOR_OTHER_GATES'
    ELSE 'HOLD_ACCURACY_MISMATCH'
  END AS reference_check
FROM accepted_totals AS a
LEFT JOIN dq_hier_reference AS l
  ON l.order_id=a.order_id
ORDER BY a.order_id;
~~~

Five orders return `READY_FOR_OTHER_GATES`. **This does not automatically equal PUBLISHED**: source completeness, cross-source uniqueness, timeliness, authorization, and CDE hard gates still must pass.

### 16.3. Avoid Conflating System Errors with Data Errors

- Reference returns successfully yet key is absent in final snapshot: `REFERENCE_NOT_FOUND`.
- Reference API timeout, auth failure, or HTTP 503: `ERROR_EVALUATING/REFERENCE_UNAVAILABLE`.
- Reference snapshot has not reached cut-off: `UNKNOWN_PENDING_REFERENCE`.
- Reference is complete yet money differs: `ACCURACY_MISMATCH`.
- Approved business correction: create a new version and revalidate without altering historical raw.

**An evaluator system failure** must never become `PASS`, nor be blamed on the producer without evidence.

## 17. Java 17 + Jackson: Tagged-Union Array Validator

### 17.1. Setup

Java SE 17 has no built-in standard JSON parser, so this section uses **Jackson Databind 2.x**. If using Maven, example dependency:

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.3</version>
</dependency>
~~~

The version above only illustrates Java 17 compatibility; production must use an organization-approved, security-patched version/BOM. Save the class below as `EventTypeArrayValidator.java` in a project with the dependency.

**Numeric checking semantics:** Jackson `JsonNode.isNumber()` ensures JSON type is `number`; `decimalValue()` and `stripTrailingZeros()` verify integrality **by value**, matching the PostgreSQL helper. Both `qty:2` and `qty:2.0` pass if within range; `qty:"2"` or `qty:2.5` are rejected. Parser configuration enables `BigDecimal`/`BigInteger` so money and counts never rely on `double`.

### 17.2. Complete Java 17 Program

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class EventTypeArrayValidator {

    private static final Set<String> ROOT_FIELDS =
        Set.of("order_id","declared_total_vnd","items");

    private static final Set<String> PRODUCT_FIELDS =
        Set.of(
            "kind","sku","qty","unit_price_vnd","tags"
        );

    private static final Set<String> FEE_FIELDS =
        Set.of(
            "kind","fee_code","amount_vnd","description"
        );

    private static final Set<String> FEE_CODES =
        Set.of("SHIPPING","HANDLING");

    private static final BigDecimal ZERO =
        BigDecimal.ZERO;
    private static final BigDecimal MAX_DECLARED =
        new BigDecimal("1000000000000");
    private static final BigDecimal MAX_QTY =
        new BigDecimal("1000");
    private static final BigDecimal MAX_PRICE =
        new BigDecimal("1000000000");

    record Case(String deliveryId, String json) {}
    record Issue(String reasonCode, String jsonPath) {}

    record Validation(
        List<Issue> issues,
        BigDecimal acceptedTotalVnd
    ) {
        boolean accepted() {
            return issues.isEmpty();
        }
    }

    static void fail(
        List<Issue> issues, String reason, String path
    ) {
        issues.add(new Issue(reason,path));
    }

    static boolean integralInRange(
        JsonNode node,
        BigDecimal min,
        BigDecimal max
    ) {
        if (node == null || !node.isNumber()) {
            return false;
        }

        BigDecimal n = node.decimalValue();
        return n.compareTo(min) >= 0
            && n.compareTo(max) <= 0
            && n.stripTrailingZeros().scale() <= 0;
    }

    static boolean correctText(
        JsonNode node, String regex
    ) {
        return node != null
            && node.isTextual()
            && node.asText().matches(regex);
    }

    static void unknownFields(
        JsonNode objectNode,
        Set<String> allowed,
        String basePath,
        String errorCode,
        List<Issue> issues
    ) {
        Iterator<String> names = objectNode.fieldNames();
        while (names.hasNext()) {
            String name = names.next();
            if (!allowed.contains(name)) {
                fail(issues,errorCode,
                    basePath+"."+name);
            }
        }
    }

    static Validation validate(JsonNode root) {
        List<Issue> issues = new ArrayList<>();
        BigDecimal total = ZERO;

        if (root == null || !root.isObject()) {
            fail(issues,"ROOT_NOT_OBJECT","$");
            return new Validation(List.copyOf(issues),null);
        }

        // Validate all root metadata before entering items.
        JsonNode order = root.get("order_id");
        if (order == null) {
            fail(issues,"MISSING_ORDER_ID",
                "$.order_id");
        } else if (!correctText(
            order,"O[0-9]{3}"
        )) {
            fail(issues,"ORDER_ID_INVALID",
                "$.order_id");
        }

        JsonNode declared =
            root.get("declared_total_vnd");
        if (declared == null) {
            fail(issues,"MISSING_DECLARED_TOTAL",
                "$.declared_total_vnd");
        } else if (!integralInRange(
            declared,BigDecimal.ONE,MAX_DECLARED
        )) {
            fail(issues,"DECLARED_TOTAL_INVALID",
                "$.declared_total_vnd");
        }

        unknownFields(
            root,ROOT_FIELDS,"$",
            "UNEXPECTED_ROOT_FIELD",issues
        );

        JsonNode items = root.get("items");
        if (items == null) {
            fail(issues,"MISSING_ITEMS","$.items");
            return new Validation(List.copyOf(issues),null);
        }
        if (items.isNull()) {
            fail(issues,"ITEMS_NULL","$.items");
            return new Validation(List.copyOf(issues),null);
        }
        if (!items.isArray()) {
            fail(issues,"ITEMS_NOT_ARRAY","$.items");
            return new Validation(List.copyOf(issues),null);
        }
        if (items.isEmpty()) {
            fail(issues,"ITEMS_EMPTY","$.items");
            return new Validation(List.copyOf(issues),null);
        }

        Set<String> seenSkus = new HashSet<>();
        for (int i=0; i<items.size(); i++) {
            JsonNode item = items.get(i);
            String path = "$.items["+i+"]";

            if (item.isNull()) {
                fail(issues,"NULL_ITEM",path);
                continue;
            }
            if (item.isArray()) {
                fail(issues,"NESTED_ARRAY_ITEM",path);
                continue;
            }
            if (!item.isObject()) {
                fail(issues,"ELEMENT_NOT_OBJECT",path);
                continue;
            }

            JsonNode kindNode = item.get("kind");
            if (kindNode == null) {
                fail(issues,"MISSING_KIND",path+".kind");
                continue;
            }
            if (!kindNode.isTextual()) {
                fail(issues,"KIND_INVALID",path+".kind");
                continue;
            }

            String kind = kindNode.asText();
            if (!kind.equals("product")
                && !kind.equals("fee")) {
                fail(issues,"UNKNOWN_KIND",path+".kind");
                continue;
            }

            if (kind.equals("product")) {
                unknownFields(
                    item,PRODUCT_FIELDS,path,
                    "UNEXPECTED_FIELD",issues
                );

                JsonNode sku = item.get("sku");
                if (sku == null) {
                    fail(issues,"MISSING_SKU",
                        path+".sku");
                } else if (!correctText(
                    sku,"SKU-[0-9]{3}"
                )) {
                    fail(issues,"SKU_INVALID",
                        path+".sku");
                } else {
                    if (!seenSkus.add(sku.asText())) {
                        fail(issues,"DUPLICATE_SKU",
                            path+".sku");
                    }
                }

                BigDecimal qty = null;
                JsonNode qtyNode = item.get("qty");
                if (qtyNode == null) {
                    fail(issues,"MISSING_QTY",
                        path+".qty");
                } else if (!integralInRange(
                    qtyNode,BigDecimal.ONE,MAX_QTY
                )) {
                    fail(issues,"QTY_INVALID",
                        path+".qty");
                } else {
                    qty = qtyNode.decimalValue();
                }

                BigDecimal price = null;
                JsonNode priceNode =
                    item.get("unit_price_vnd");
                if (priceNode == null) {
                    fail(issues,"MISSING_PRICE",
                        path+".unit_price_vnd");
                } else if (!integralInRange(
                    priceNode,BigDecimal.ONE,MAX_PRICE
                )) {
                    fail(issues,"PRICE_INVALID",
                        path+".unit_price_vnd");
                } else {
                    price = priceNode.decimalValue();
                }

                JsonNode tags = item.get("tags");
                if (tags != null) {
                    if (!tags.isArray()) {
                        fail(issues,"TAGS_NOT_ARRAY",
                            path+".tags");
                    } else {
                        Set<String> seenTags =
                            new HashSet<>();
                        for (int t=0; t<tags.size(); t++) {
                            JsonNode tag = tags.get(t);
                            String tagPath =
                                path+".tags["+t+"]";
                            if (!correctText(
                                tag,
                                "[a-z][a-z0-9_-]{0,19}"
                            )) {
                                fail(issues,
                                    "TAG_ELEMENT_INVALID",
                                    tagPath);
                            } else if (!seenTags.add(
                                tag.asText()
                            )) {
                                fail(issues,
                                    "TAG_DUPLICATE",
                                    tagPath);
                            }
                        }
                    }
                }

                if (qty != null && price != null) {
                    total = total.add(
                        qty.multiply(price));
                }

            } else {
                unknownFields(
                    item,FEE_FIELDS,path,
                    "UNEXPECTED_FIELD",issues
                );

                JsonNode feeCode =
                    item.get("fee_code");
                if (feeCode == null) {
                    fail(issues,"MISSING_FEE_CODE",
                        path+".fee_code");
                } else if (!feeCode.isTextual()
                    || !FEE_CODES.contains(
                        feeCode.asText())) {
                    fail(issues,"FEE_CODE_INVALID",
                        path+".fee_code");
                }

                JsonNode amount =
                    item.get("amount_vnd");
                if (amount == null) {
                    fail(issues,"MISSING_AMOUNT",
                        path+".amount_vnd");
                } else if (!integralInRange(
                    amount,BigDecimal.ONE,MAX_PRICE
                )) {
                    fail(issues,"AMOUNT_INVALID",
                        path+".amount_vnd");
                } else {
                    total = total.add(
                        amount.decimalValue());
                }

                JsonNode description =
                    item.get("description");
                if (description != null) {
                    if (!description.isTextual()
                        || description.asText()
                            .isBlank()) {
                        fail(issues,"DESCRIPTION_INVALID",
                            path+".description");
                    }
                }
            }
        }

        if (issues.isEmpty()
            && declared != null
            && total.compareTo(
                declared.decimalValue()) != 0) {
            fail(issues,"TOTAL_MISMATCH",
                "$.declared_total_vnd");
        }

        // Do not expose partial amounts for an invalid order.
        return new Validation(
            List.copyOf(issues),
            issues.isEmpty() ? total : null
        );
    }

    static List<Case> sample() {
        return List.of(
            new Case("D01", """
                {"order_id":"O001","declared_total_vnd":200,
                 "items":[{"kind":"product","sku":"SKU-001",
                           "qty":2,"unit_price_vnd":100}]}
                """),
            new Case("D02", """
                {"order_id":"O002","declared_total_vnd":350,
                 "items":[{"kind":"product","sku":"SKU-002",
                           "qty":1,"unit_price_vnd":300},
                          {"kind":"fee","fee_code":"SHIPPING",
                           "amount_vnd":50}]}
                """),
            new Case("D03", """
                {"order_id":"O003","declared_total_vnd":300,
                 "items":[{"kind":"product","sku":"SKU-003",
                           "qty":3,"unit_price_vnd":100,
                           "tags":["sale","new"]}]}
                """),
            new Case("D04", """
                {"order_id":"O004","declared_total_vnd":75,
                 "items":[{"kind":"fee","fee_code":"HANDLING",
                           "amount_vnd":75,
                           "description":"Packing"}]}
                """),
            new Case("D05", """
                {"order_id":"O005","declared_total_vnd":40,
                 "items":[{"kind":"product","sku":"SKU-005",
                           "qty":1,"unit_price_vnd":40,
                           "tags":[]}]}
                """),
            new Case("D06", """
                {"order_id":"O006","declared_total_vnd":10,
                 "items":[]}
                """),
            new Case("D07", """
                {"order_id":"O007","declared_total_vnd":10,
                 "items":null}
                """),
            new Case("D08", """
                {"order_id":"O008","declared_total_vnd":10,
                 "items":"not an array"}
                """),
            new Case("D09", """
                {"order_id":"O009","declared_total_vnd":10,
                 "items":["SKU-009"]}
                """),
            new Case("D10", """
                {"order_id":"O010","declared_total_vnd":10,
                 "items":[null]}
                """),
            new Case("D11", """
                {"order_id":"O011","declared_total_vnd":10,
                 "items":[[{"kind":"product","sku":"SKU-011",
                            "qty":1,"unit_price_vnd":10}]]}
                """),
            new Case("D12", """
                {"order_id":"O012","declared_total_vnd":10,
                 "items":[{"kind":"product","sku":"SKU-012",
                           "unit_price_vnd":10}]}
                """),
            new Case("D13", """
                {"order_id":"O013","declared_total_vnd":20,
                 "items":[{"kind":"product","sku":"SKU-013",
                           "qty":"2","unit_price_vnd":10}]}
                """),
            new Case("D14", """
                {"order_id":"O014","declared_total_vnd":15,
                 "items":[{"kind":"product","sku":"SKU-014",
                           "qty":1.5,"unit_price_vnd":10}]}
                """),
            new Case("D15", """
                {"order_id":"O015","declared_total_vnd":10,
                 "items":[{"kind":"coupon","amount_vnd":10}]}
                """),
            new Case("D16", """
                {"order_id":"O016","declared_total_vnd":10,
                 "items":[{"kind":"fee","fee_code":"SHIPPING"}]}
                """),
            new Case("D17", """
                {"order_id":"O017","declared_total_vnd":30,
                 "items":[{"kind":"product","sku":"SKU-017",
                           "qty":1,"unit_price_vnd":10},
                          {"kind":"product","sku":"SKU-017",
                           "qty":1,"unit_price_vnd":20}]}
                """),
            new Case("D18", """
                {"order_id":"O018","declared_total_vnd":10,
                 "items":[{"kind":"product","sku":"SKU-018",
                           "qty":1,"unit_price_vnd":10,
                           "tags":["promo",42]}]}
                """),
            new Case("D19", """
                {"order_id":"O019","declared_total_vnd":30,
                 "items":[{"kind":"product","sku":"SKU-019",
                           "qty":1,"unit_price_vnd":30,
                           "tags":["promo","promo"]}]}
                """),
            new Case("D20", """
                {"order_id":"O020","declared_total_vnd":200,
                 "items":[{"kind":"product","sku":"SKU-020",
                           "qty":2,"unit_price_vnd":80}]}
                """)
        );
    }

    static Map<String,String> expectedErrors() {
        return Map.ofEntries(
            Map.entry("D06","ITEMS_EMPTY"),
            Map.entry("D07","ITEMS_NULL"),
            Map.entry("D08","ITEMS_NOT_ARRAY"),
            Map.entry("D09","ELEMENT_NOT_OBJECT"),
            Map.entry("D10","NULL_ITEM"),
            Map.entry("D11","NESTED_ARRAY_ITEM"),
            Map.entry("D12","MISSING_QTY"),
            Map.entry("D13","QTY_INVALID"),
            Map.entry("D14","QTY_INVALID"),
            Map.entry("D15","UNKNOWN_KIND"),
            Map.entry("D16","MISSING_AMOUNT"),
            Map.entry("D17","DUPLICATE_SKU"),
            Map.entry("D18","TAG_ELEMENT_INVALID"),
            Map.entry("D19","TAG_DUPLICATE"),
            Map.entry("D20","TOTAL_MISMATCH")
        );
    }

    public static void main(String[] args)
        throws Exception {

        ObjectMapper mapper = new ObjectMapper();
        mapper.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
        mapper.enable(
            DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);

        int acceptedOrders = 0;
        int heldOrders = 0;
        int acceptedLines = 0;
        BigDecimal acceptedAmount = ZERO;
        Map<String,String> expected = expectedErrors();
        Map<String,Integer> reasonCounts = new HashMap<>();

        for (Case c : sample()) {
            JsonNode root = mapper.readTree(c.json());
            Validation v = validate(root);

            if (v.accepted()) {
                acceptedOrders++;
                acceptedLines += root.get("items").size();
                acceptedAmount = acceptedAmount.add(
                    v.acceptedTotalVnd());
                if (expected.containsKey(c.deliveryId())) {
                    throw new IllegalStateException(
                        "Unexpected ACCEPT: " + c.deliveryId());
                }
                System.out.printf(
                    Locale.ROOT,"%s ACCEPT total=%s%n",
                    c.deliveryId(),v.acceptedTotalVnd());
            } else {
                heldOrders++;
                if (!expected.containsKey(c.deliveryId())
                    || v.issues().size()!=1
                    || !v.issues().get(0).reasonCode()
                        .equals(expected.get(c.deliveryId()))) {
                    throw new IllegalStateException(
                        "Golden reason mismatch for "
                        + c.deliveryId() + ": " + v.issues());
                }
                for (Issue issue : v.issues()) {
                    reasonCounts.merge(
                        issue.reasonCode(),1,Integer::sum);
                    System.out.printf(
                        Locale.ROOT,
                        "%s HOLD %s %s%n",
                        c.deliveryId(),
                        issue.reasonCode(),
                        issue.jsonPath());
                }
            }
        }

        if (acceptedOrders!=5
            || heldOrders!=15
            || acceptedLines!=6
            || acceptedAmount.compareTo(
                new BigDecimal("965"))!=0
            || reasonCounts.values().stream()
                .mapToInt(Integer::intValue).sum()!=15
            || reasonCounts.getOrDefault(
                "QTY_INVALID",0)!=2) {
            throw new IllegalStateException(
                "Golden totals failed");
        }

        System.out.printf(
            Locale.ROOT,
            "FINAL raw=20 accepted=%d hold=%d"
              + " accepted_lines=%d accepted_vnd=%s%n",
            acceptedOrders,heldOrders,
            acceptedLines,acceptedAmount);
        System.out.println("Golden tests PASS");
    }
}
~~~

### 17.3. Expected Java Output

~~~text
D01 ACCEPT total=200
D02 ACCEPT total=350
D03 ACCEPT total=300
D04 ACCEPT total=75
D05 ACCEPT total=40
D06 HOLD ITEMS_EMPTY $.items
D07 HOLD ITEMS_NULL $.items
D08 HOLD ITEMS_NOT_ARRAY $.items
D09 HOLD ELEMENT_NOT_OBJECT $.items[0]
D10 HOLD NULL_ITEM $.items[0]
D11 HOLD NESTED_ARRAY_ITEM $.items[0]
D12 HOLD MISSING_QTY $.items[0].qty
D13 HOLD QTY_INVALID $.items[0].qty
D14 HOLD QTY_INVALID $.items[0].qty
D15 HOLD UNKNOWN_KIND $.items[0].kind
D16 HOLD MISSING_AMOUNT $.items[0].amount_vnd
D17 HOLD DUPLICATE_SKU $.items[1].sku
D18 HOLD TAG_ELEMENT_INVALID $.items[0].tags[1]
D19 HOLD TAG_DUPLICATE $.items[0].tags[1]
D20 HOLD TOTAL_MISMATCH $.declared_total_vnd
FINAL raw=20 accepted=5 hold=15 accepted_lines=6 accepted_vnd=965
Golden tests PASS
~~~

### 17.4. Java and PostgreSQL Share the Same Contract Semantics

- Root is a JSON object with `order_id`, `declared_total_vnd`, and `items`, with no unexpected fields.
- `items` is a required, non-null, non-empty array; no null/scalar/nested-array elements.
- `kind` is a tagged union `product/fee`; `product` and `fee` have distinct required/optional fields.
- `tags`, if present, must be an array; verify each element is a valid string with no duplicates.
- SKU is unique **within one order** per the lesson's specific business assumption.
- Numbers are checked for **integrality by value** using `BigDecimal` or `NUMERIC`, without coercing strings.
- Declared and computed totals are compared only when all required rules PASS.
- When any issue exists, the candidate total in Java returns `null` so consumers never mistake it for a verified figure; SQL sums only over the accepted subset.
- Errors include reason/path, raw remains unaltered, and source corrections create new versions.

### 17.5. System Differences to Handle When Scaling Up

Jackson's parser may preserve or normalize numeric token details depending on configuration; PostgreSQL JSONB also canonicalizes. If a contract demands **lexical integers** (rejecting `2.0`), inspect the raw tokenizer under source policy, **not** solely `decimalValue().stripTrailingZeros()`.

Jackson `readTree` must be protected with max payload bytes, depth constraints, and parser error handling; `JsonNode` materializes the full tree. For large streams, consider a streaming parser and cap elements/error records. If `readTree` throws on invalid JSON syntax, record `INVALID_JSON_SYNTAX` into raw/quarantine rather than letting the batch drop the source event.

## 18. More Complex Hierarchical Data Cases

### 18.1. Array of Objects with Varying Optional Fields

~~~json
[
  {"kind":"product","sku":"SKU-031",
   "qty":1,"unit_price_vnd":50},
  {"kind":"product","sku":"SKU-032",
   "qty":1,"unit_price_vnd":60,
   "tags":["sale"]}
]
~~~

Both objects have **different key sets** yet match the same valid `product` branch. Do not force every element to have the exact same number of keys when `tags` is optional.

If measuring missing required keys, check **per variant and path** rather than using one shared field list for the whole union.

### 18.2. Does a New Element Kind Require an Update?

If the source is about to send:

~~~json
{"kind":"discount","discount_code":"WELCOME","amount_vnd":20}
~~~

it is not yet part of contract v1. Do not assume `amount_vnd` should be subtracted, because there may be:
- Negative discount numbers or different representations.
- Rules forbidding negative totals.
- Line-level discounts applied to individual products rather than order-wide.
- Effective periods, tax classes, or related promotions.
- Distinctions across refunds/coupons/accounting categories.

Both source and consumer must approve **contract v2** with schema, add/subtract operators, reason codes, versions, and regression tests. Until sufficient evidence exists, keep `UNKNOWN_KIND` and HOLD so money is never miscalculated.

### 18.3. Array-of-Arrays and Ragged Data

Sensor data example:

~~~json
{"measurements":[[1.0,2.0],[3.0]]}
~~~

If the schema is `Array<Array<number>>` with ragged arrays allowed, this is valid. If the schema requires a 2×2 rectangular matrix, the second row is missing an element.

Every rule is **path-specific**; the lesson's `NESTED_ARRAY_ITEM` applies only to `$.items[i]` in the order list, not to every array in the system.

### 18.4. Item Records Without a Stable Identifying Key

Suppose a producer reorders elements across deliveries. Path `$.items[1]` can point to a different product in the new revision; hence path is an **error location in a specific payload**, not a durable identity.

If item-level mutation/correction is needed, add a source-managed `line_id` (do not treat ordinal as a business key), paired with source event/version and uniqueness policy. Item corrections can then trace back to the right line when array ordering changes.

### 18.5. JSON Duplicate Object Keys Before Parsing

Raw text:

~~~json
{"kind":"product","qty":2,"qty":"2"}
~~~

Some parsers accept and keep the last value, while others can be configured to reject duplicate keys. **JSONB does not preserve both occurrences of the same key** after parsing; a JSON tree can lose the evidence too.

If the contract forbids duplicate object keys, validate via a **raw JSON parser with strict duplicate detection** before converting to JSONB/tree, storing `DUPLICATE_JSON_KEY` and raw bytes. Never claim a validator running **after** structural canonicalization can recover every original token defect.

### 18.6. How to Test Schema Evolution

A safe migration should:

1. Publish schema v2 with explicit effective time and source cohort.
2. Compare current test cases under v1 vs. v2, counting how many flip ACCEPT/HOLD.
3. Classify new fields as optional, required, deprecated, or replacements.
4. Ensure no defaults alter business meaning.
5. Run in shadow mode on real payloads and measure false acceptance / CDE risk.
6. Provide rollback, backfill/re-evaluation by version.
7. Retain raw payloads and old as-evaluated decisions for auditing.
8. Never overwrite historical outputs without a revision/restatement.

**Common rule:** adding an optional field may be backward-compatible for some consumers, yet the lesson's strict unknown-field policy **still HOLDs** until the policy is updated. "Compatibility" is a property of **contracts and consumers**, not an inherent property of JSON.

## 19. Quarantine, Remediation, Replay, and Publication

### 19.1. What Should an Error Record Contain?

~~~json
{
  "source_event_id": "source-order-event-012",
  "delivery_id": "D12",
  "order_id": "O012",
  "status": "HOLD",
  "reason_code": "MISSING_QTY",
  "json_path": "$.items[0].qty",
  "raw_pointer": "immutable-source-reference",
  "contract_version": "v1",
  "rule_version": "dq-hier-v1",
  "reference_snapshot_id": "authoritative-ledger-v1",
  "first_seen_at": "2026-12-09T12:00:00Z",
  "owner": "order-source-owner",
  "correction_status": "OPEN"
}
~~~

The values above are **illustrative**, not extracted from a live system. `raw_pointer` needs access control, retention, and checksum/lineage; real data may contain sensitive information.

**Path alone is insufficient:** attach source identity, delivery version, and payload snapshot. An error indicator `$.items[0].qty` is useful only if you know which order and which source version it belongs to.

### 19.2. Four Distinct Action Categories

| Classification | When | Action |
|---|---|---|
| **AUTO_SAFE_CANDIDATE** | Contract-approved representation transform without semantic loss | Create candidate + revalidate, never edit raw |
| **HOLD_BUSINESS_REVIEW** | Missing `qty`, unknown `kind`, duplicate SKU per contract, total mismatch | Source/business owner verifies |
| **ERROR_EVALUATING / RETRY_TECHNICAL** | Reference outage, parser service/storage failure | Retry on same version/snapshot, do not blame producer |
| **REPLAY_IDENTICAL / SOURCE_CONFLICT** | Same source event ID resent or conflicting payload | Idempotent skip if identical; HOLD if conflict |

In the 20-order set, all 15 structurally/semantically failing orders are **HOLD**; do not auto-fix string `qty`, `null` items, or unknown discounts just to pass the gate.

### 19.3. At Which Grain Must Duplicate Deliveries Be Handled?

There are at least three distinct kinds of "duplicates":

- **Duplicate source event:** an event ID is resent; requires hash/payload equality and an event ledger to avoid re-applying.
- **Duplicate business entity:** the same order ID in the same snapshot may be a duplicate record or valid revisions; requires a version/lifecycle contract.
- **Duplicate array line:** two products with the same SKU in one order; **forbidden only under this lesson's contract**, while many other businesses permit it.

Never use a single `SELECT DISTINCT` to handle all three; that can erase legitimate data and mask conflicts.

### 19.4. When a HOLD Is Corrected

For example, D12 is missing `qty`; the source emits a correction with `qty=1` and a new source event ID/version. Flow:

1. Keep D12 raw immutable.
2. Receive the valid correction from the source owner, linked to D12.
3. Verify revision/ordering/effective time.
4. Re-run the full v1 contract on the corrected payload.
5. Reconcile `declared_total_vnd`, references, and hard gates.
6. If PASS, idempotently publish the new versioned candidate.
7. Update D12's exception lifecycle to RESOLVED without deleting history.
8. If old reports were published, issue restatements with affected consumers.

Never manufacture a correction by filling `qty=1` merely because the total appears to "match."

### 19.5. Decision States Must Be Explicit

~~~text
RECEIVED
  -> PARSED / INVALID_JSON
  -> VALIDATED / HOLD_STRUCTURE / HOLD_EVIDENCE / ERROR
  -> ACCEPTED_CANDIDATE / QUARANTINED
  -> APPROVED_FOR_PUBLICATION / BLOCKED
  -> PUBLISHED
  -> CORRECTED / RESTATED (versioned)
~~~

A record durably persisted in quarantine can allow the ingestion checkpoint to advance per error-handling policy, yet **must not** publish financial data missing line items.

## 20. Profiling and Monitoring Array Structures at Scale

### 20.1. Essential Histograms

By `source,contract_version,batch/window,field_path`:

- Rates of root missing / JSON `null` / wrong container / empty.
- `array_length` distribution: min, p50, p95, max, outliers.
- Rates of JSON element types: object/array/string/number/boolean/null.
- Product/fee mix and unknown-kind rate; mix shifts over time.
- Missing required key and explicit `null` per field.
- Unknown key frequency by source version.
- Numeric domain/type violations, overflow, and precision risks.
- Nested depth and payload byte distributions.
- Duplicate SKU rate and duplicate tag rate.
- Internal total mismatch and independent reference mismatch.
- HOLD age, correction counts, retry/failed evaluator rates.

**Do not use raw order IDs or dynamic JSONPaths containing identifier values as metric labels** in high-cardinality time-series systems. Keep only reason/category/path patterns in metrics, storing details in an access-controlled exception store.

### 20.2. Distinguishing Two Denominator Levels

Example:

\[
\mathrm{rootHoldRate}
= \frac{\#\mathrm{HOLD\ roots}}{\#\mathrm{physical\ roots}}.
\]

On the sample dataset:

\[
15/20=\mathbf{75\%}.
\]

This is the **error rate of a training dataset intentionally seeded with defects**, not representative of production error rates.

Similarly:

\[
\mathrm{acceptedLineFraction}
= \frac{6}{19}\approx31.58\%.
\]

However, **6/19 is not itself an element validity rate**! Six lines are published after the **root-level gate**; HELD orders still contain multiple individually type-valid elements that are not published because the order contains another defect. If an element validity rate is needed, define numerator/denominator for **rule-level element assessment**, rather than substituting accepted line counts.

### 20.3. Types of Drift to Detect

| Signal | Hypothesis | Check |
|---|---|---|
| `MISSING_QTY` spikes after deploy | Producer renamed or dropped a required field | Schema/version change |
| `QTY_INVALID` spikes with JSON string | Producer serializes numbers as strings | Contract mapping, source logs |
| `UNKNOWN_KIND` spikes | New business variant appeared | Tagged union v2 proposal |
| `ITEMS_NOT_ARRAY` spikes | Producer emits object/string instead of array | Serializer/contract regression |
| `TAG_ELEMENT_INVALID` spikes | Tags pulled from mixed-type source | Nested validation |
| Nested depth surges | Producer altered shape or malicious payload | Depth/resource policy |
| `TOTAL_MISMATCH` spikes | Money logic, refund/coupon bug | Business calculation/reconciliation |
| High HOLD age | Correction workflow lacks owner | SLA/escalation |

Drift does not imply all new data is wrong; it is a signal **to verify contracts, source versions, and business meaning** before changing rules.

## 21. SLIs/SLOs and Decision Thresholds

### 21.1. Suggested Indicators

| SLI | Grain and Formula | Interpretation |
|---|---|---|
| `root_contract_pass_rate` | Accepted roots / raw roots | Structural validity at root |
| `item_type_violation_rate` | Invalid-type items / all real expanded items | Element-level validity |
| `required_field_missing_rate` | Objects missing required keys / applicable variant objects | Field completeness |
| `explicit_null_rate` | JSON `null` values / inspected applicable values | Null profile |
| `unknown_kind_rate` | Unknown-kind object items / typed object items | Union contract drift |
| `unexpected_field_rate` | Extra-field violations / applicable items | Strict schema changes |
| `duplicate_sku_order_rate` | Orders with duplicate SKU / orders with product lines | Contract uniqueness |
| `tag_duplicate_rate` | Product items with duplicate tags / product items with tags | Nested array uniqueness |
| `internal_total_mismatch_rate` | Orders computed ≠ declared / valid-structure orders | Arithmetic consistency |
| `independent_reference_match_rate` | Verified match / eligible reference-checked orders | Accuracy against external source |
| `quarantine_resolution_p95` | HOLD age to final resolution | Remediation timeliness |
| `schema_drift_alert_count` | Policy-breaching changes by source/version | Change monitoring |
| `error_evaluator_rate` | ERROR evaluations / attempts | Evaluator reliability |
| `accepted_to_publish_lag_p95` | Publication time − received time | Timeliness |
| `source_manifest_coverage` | Source events with disposition / expected events | Source completeness |

When the denominator is 0 (no product variants in the window), **do not report 0% or 100%**; record `N/A/INSUFFICIENT_SAMPLE` per policy. Metrics need numerators/denominators, snapshot cutoffs, and rule versions for period-over-period comparison.

### 21.2. Illustrative SLOs, Not Mandatory Standards

You can set:

- **100% of accepted roots** have `items` as a non-empty array and every item matches a union branch.
- **0 records with `QTY_INVALID`** are published as valid financial lines.
- **100% of root HOLDs** carry reason, JSONPath, owner, and traceable raw pointer.
- **0 auto-fixes** to money/currency/qty without source approval.
- **100% of critical mismatches** block publication until verified.
- **99% of quarantine** resolved within source-owner SLA.
- **100% of schema policy changes** have versions, regression tests, and audit trails.

Thresholds must match severity and product SLA. Raising ACCEPT rates by loosening rules without evidence reduces measured errors yet **increases false acceptance**, especially on CDEs.

### 21.3. Performance and Resource Budgets Matter Too

Arrays with hundreds of thousands of elements and millions of errors can overload evaluators. Monitor:
- Payload size p95/p99 and max.
- Array length/depth per source.
- Validator CPU time/memory, error-limit hits.
- Quarantine write success/latency.
- Source offset checkpoint delay.
- Number of rejected oversize/deep payloads.
- Error distribution sampling alongside full raw retention.

Never let a validator crash drop a record from source accounting. When hitting system limits, emit `EVALUATION_RESOURCE_LIMIT` or equivalent with raw retained and a retry/remediation policy, rather than pretending the payload PASSED.

## 22. Runbook: When a Pipeline Receives Heterogeneous Array Elements

### 22.1. Evidence-Based Incident Analysis

1. **Identify source/contract:** source system, producer version, schema version, data product, business grain, and owner.
2. **Fetch immutable raw:** delivery/event ID, source offset, payload checksum, received time, and snapshot; never alter raw during investigation.
3. **Inspect JSON parser stage:** JSON syntax, duplicate keys, encoding, payload bytes, depth/size limits, parser exceptions.
4. **Inspect root type:** object or scalar/array/null? Are required root fields present?
5. **Distinguish missing, JSON `null`, SQL `NULL`:** do not `COALESCE` to an empty array before recording rule status.
6. **Inspect container path:** is `items` truly an array with sufficient elements per contract?
7. **Expand with guard:** record 0-based element index and JSON type per element; never let structurally invalid roots vanish.
8. **Check union discriminator:** does `kind` exist, is it a string, which branch schema applies?
9. **Check branch-specific required/optional/unknown fields:** do not share one object schema across product/fee.
10. **Check nested arrays:** is `tags` properly typed, every `tags[i]` a string, no duplicates? Any stray nested arrays?
11. **Check domain:** `qty`/price/fee amount integral by value, positive, in range; SKU/fee code matches grammar.
12. **Check uniqueness at grain:** duplicate SKU within one order differs from duplicate source events or lifecycle events.
13. **Arithmetic reconciliation:** compare declared vs. computed only after structural PASS; then check independent reference.
14. **Classify evaluator errors:** API outage differs from missing reference; memory/time budget differs from invalid payload.
15. **Check publication gate:** did any HELD record leak into targets/dashboards/settlements?
16. **Assess schema drift:** producer rollout, field rename, new optional field, or mixed versions?
17. **Decide action:** technical retry, source correction, business review, contract v2, or restatement.
18. **Revalidate without editing raw:** corrections get a new source/version, rule version, owner, and evidence.
19. **Reconcile post-fix:** `raw = accepted + held + other dispositions`, target counts/amounts, downstream totals.
20. **Close incident:** root cause, owners, scope, timeline, rollback, golden tests, and consumer notification.

### 22.2. Incident A — SQL Error When Array Field Is a String

A job runs directly:

~~~sql
SELECT jsonb_array_elements(payload->'items')
FROM dq_hier_raw;
~~~

D08 has `items:"not an array"`, causing the set-returning function to hit a scalar and error out. The fix is **not** deleting D08 from raw:

~~~sql
SELECT
    r.delivery_id,
    x.elem
FROM dq_hier_raw AS r
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
) AS x(elem) ON TRUE;
~~~

Then log `ITEMS_NOT_ARRAY` separately for D08. The guard **only lets the query run safely**; it does not make D08 compliant with the contract.

### 22.3. Incident B — `product` and `fee` Flagged Because Shapes Differ

A validator requires every object to contain `sku,qty,unit_price_vnd`. It flags D02 because `fee` lacks those fields.

Source v1 declared `items:Array<Product|Fee>`, so the validator must **dispatch by `kind`**. D02 is valid when both `product` and `fee` satisfy their own fields. An overly rigid "all objects must match" rule creates **false rejections**, harming completeness/timeliness without improving accuracy.

### 22.4. Incident C — `qty` Coerced to `int`, Losing Meaning

Producer changes `qty` to string `"2"` in D13; an automatic parser calls `Integer.parseInt` and accepts it. D14 `qty:1.5` gets rounded/truncated to 1.

This **silently alters semantics**, causing false acceptance and wrong money. Fix via source-specific contracts, checking JSON number type and integrality before conversion; if migration is needed, version explicitly, revalidate golden vectors, and monitor the source.

### 22.5. Incident D — Report Under-Counts Money Despite Validator "PASS"

A system filters out bad items and sums the rest in the same order. For instance, D17 has two lines with the same SKU, the one-line-per-SKU rule requires HOLD, yet SQL `SUM` sums both to 30 VND and claims validity.

**A matching total does not prove valid structure.** All required gates must pass before publication. If policy permits partial output, label it `INCOMPLETE/PROVISIONAL` and inform consumers what was excluded/HELD.

### 22.6. Incident E — JSONB Loses Duplicate-Key Evidence

Raw input contains two `"qty"` keys in one object; the application parses into JSONB leaving only the last key, failing to detect duplication.

Inspect **raw JSON text at the parser layer** with strict duplicate-key detection, storing raw pointers and reasons. A validator operating on an already canonicalized JSON tree cannot reliably reconstruct discarded tokens.

## 23. Common Mistakes and Right Choices

| Mistake | Harm | Right Approach |
|---|---|---|
| Checking only that `items` is an array | Misses string/null/nested items | Validate each element's type |
| Requiring all objects to share the same key set | Rejects valid tagged unions | Discriminator + per-branch schema |
| Accepting any object having `sku` or `fee_code` | Ambiguous branch | Required `kind` / exact single schema match |
| Auto-converting `items:null` to `[]` | Masks missing/null | Record reason and policy |
| Auto-wrapping a single object into an array | Alters cardinality without authority | Source contract/correction |
| Unguarded `CROSS JOIN jsonb_array_elements` | Runtime exceptions or drops empty roots | Guard + root-level issues |
| Counting left-join placeholders as null elements | False errors | Separate SQL NULL placeholder from JSON `null` |
| Using only `jsonb_typeof(qty)='number'` | Fractional/negative/overflow slip through | Integrality/range/domain checks |
| Coercing string `"2"` to number 2 | Masks schema drift | Strict type or versioned migration |
| Using `double` for money | Precision/reconciliation bugs | `NUMERIC`/`BigDecimal` |
| Conflating missing and JSON `null` | Wrong completeness/validity | Key existence + node type |
| Ignoring unknown fields under strict contract | Silent schema drift | Rules/versions and owner |
| Treating every nested array as invalid | False rejection at other valid paths | Path-specific schema |
| Treating every ragged array as valid | Misses matrix shape bugs | Use-case-specific contract |
| Deduplicating arrays by index | Reordering breaks identity | Source-provided stable line ID |
| Merging duplicate-SKU lines without permission | Loses promo/batch semantics | Business key policy |
| Using `COUNT(issues)` as `COUNT(failed orders)` | Multi-error order counted multiple times | `COUNT DISTINCT` root ID |
| Using accepted subset alone as denominator | Artificially clean quality dashboard | Report raw/expected/accepted separately |
| Filtering bad items then reporting complete order total | False accuracy/completeness | Hold root or partial label |
| Auto-adding new `kind` when producer changes | Wrong amount/sign accounting | Tagged union v2 and evidence |
| Computing reference from raw itself | Circular reconciliation | Independent source of truth |
| Treating reference timeout as missing | Wrong root cause and SLA | `ERROR_EVALUATING/RETRY_TECHNICAL` |
| Not storing path/lineage | Cannot pinpoint defect location | JSONPath + source ID/version |
| Using raw IDs as metric labels | Cardinality explosion | Group by reason/source/version |
| Unbounded array length/depth | Evaluator overload | Resource budget + quarantine |
| Skipping raw JSON storage before JSONB | Loses duplicate keys / token evidence | Strict parse / immutable raw |
| Unversioned schemas/rules | Non-reproducible results | Contract, rule, reference snapshots |
| Measuring only auto-fix rate | Encourages false acceptance | Precision, critical error gates |
| Non-idempotent correction replay | Duplicate rows/totals | Event ledger and revision-aware publish |
| Tracking validity only, ignoring timeliness | Overdue HOLDs without alerts | Owner/SLA and hold-age SLO |

## 24. Exercises with Solutions

### Exercise A — Valid Container, Invalid Element

Input:

~~~json
{"order_id":"O031","declared_total_vnd":10,"items":["SKU-031"]}
~~~

**Prompt:** Is `items` an array? Does the data satisfy the contract?

**Solution:** The container is an array, yet `items[0]` is a JSON string rather than an object. HOLD with `ELEMENT_NOT_OBJECT` at `$.items[0]`. Checking container type alone is insufficient.

### Exercise B — One Array with Two Different Shapes

An array has a valid `product` of amount 300 and a `SHIPPING` `fee` of amount 50, declared 350.

**Solution:** **ACCEPT** under union v1, because each element selects the proper branch via `kind`. Do not reject merely because field sets differ. Total 350 VND.

### Exercise C — Missing/Null/Empty

Compare absent `items` key, `items:null`, and `items:[]`.

**Solution:** Respectively `MISSING_ITEMS`, `ITEMS_NULL`, `ITEMS_EMPTY`. Three distinct cases: missing field, JSON `null`, and zero-element array. All three HOLD under non-empty contract v1.

### Exercise D — JSON `null` Element

Array `[null]`.

**Solution:** `NULL_ITEM` at `$.items[0]`. This is a genuine element of type JSON `null`, distinct from a SQL NULL placeholder from a `LEFT JOIN` on an empty array.

### Exercise E — Stray Nested Array

Input `items:[[{...product...}]]`, outer array valid.

**Solution:** Element `items[0]` is an array instead of a product/fee object, hence `NESTED_ARRAY_ITEM`. If a path is declared `Array<Array<...>>` in another schema, nesting can be valid; do not apply a global rule.

### Exercise F — Number and String Types

Compare `qty:2`, `qty:"2"`, `qty:2.0`, `qty:1.5`.

**Solution:** Under the lesson's **integral-by-value** contract, `2` and `2.0` are valid within range; string `"2"` is not a JSON number, and `1.5` is non-integral. If the source requires lexical integer tokens, `2.0` must be rejected via a separate parser policy.

### Exercise G — Product Missing Required Field

D12 has `sku` and `unit_price_vnd`, yet omits `qty`.

**Solution:** `MISSING_QTY` at `$.items[0].qty`. Do not infer `qty=1` just to make the declared total "match."

### Exercise H — `tags` Containing a Number Element

D18 has `tags:["promo",42]`.

**Solution:** `TAG_ELEMENT_INVALID` at `$.items[0].tags[1]`. Confirming `tags` exists and is an array is not enough; each element's type must match.

### Exercise I — Duplicate Tags

D19 has `tags:["promo","promo"]`.

**Solution:** `TAG_DUPLICATE` at the second occurrence `$.items[0].tags[1]`. Both strings are individually valid yet violate uniqueness of the nested list.

### Exercise J — Duplicate SKU

D17 has two products sharing `SKU-017`, declared 30 matching 10+20.

**Solution:** `DUPLICATE_SKU` at `$.items[1].sku`. Matching arithmetic does not override the uniqueness rule. If the business allows multiple lines per SKU, change the contract/line identity rather than quietly relaxing it here.

### Exercise K — Unknown Tagged Union Branch

D15 has `kind:"coupon"`.

**Solution:** `UNKNOWN_KIND`; do not guess whether amount 10 should be added or subtracted. A new variant with explicit calculation semantics must be added to schema v2 and approved by the business.

### Exercise L — Fee Missing Amount

D16 has `{"kind":"fee","fee_code":"SHIPPING"}`.

**Solution:** `MISSING_AMOUNT` at `$.items[0].amount_vnd`. Do not impute shipping fee using median or 0.

### Exercise M — Optional `tags`: Absent, Empty, Null

Three products have: no `tags`; `tags:[]`; `tags:null`.

**Solution:** The first two are valid; the third is `TAGS_NOT_ARRAY`. "Optional" in v1 means **the key may be absent**, not that any arbitrary value is permitted when present.

### Exercise N — Unknown Field

A valid product includes an extra `debug:true`.

**Solution:** `UNEXPECTED_FIELD` at `$.items[i].debug` under strict v1. If extensible fields are needed, publish an extension policy/schema version instead of silently accepting them.

### Exercise O — Summing the Five Accepted Orders

D01 amount 200, D02 amount 350, D03 amount 300, D04 amount 75, D05 amount 40.

**Solution:** \(200+350+300+75+40=\mathbf{965}\) VND. Accepted orders=**5**, accepted element contributions=**6**, consisting of **4 products and 2 fees**.

### Exercise P — Counting Roots and Elements

There are 20 raw orders, 5 ACCEPT, 15 HOLD; total expanded elements from roots with an `items` array is 19.

**Solution:** Root hold rate=**15/20=75%**, an intentionally high training error rate. `6/19` is the ratio of accepted lines over all expanded elements, **not** the element validity rate, because root-level HOLDs can contain individually valid objects.

### Exercise Q — Wrong Declared Total

D20 has a product `qty` 2, `price` 80, yet `declared` 200.

**Solution:** Calculated = **160 VND**, difference `declared−calculated` = **40 VND**, reason `TOTAL_MISMATCH`. Do not edit declared or price without source evidence/approval.

### Exercise R — Non-Array Field When SQL Must Still Run

D08 has `items:"not an array"`. Why is direct `jsonb_array_elements(payload->'items')` dangerous?

**Solution:** This PostgreSQL function requires a JSON array; a scalar raises an exception. Guard with a `CASE` returning `[]` **for expansion only**, while emitting `ITEMS_NOT_ARRAY` for the root. Never treat the guard as an auto-fix.

### Exercise S — Non-Independent Reference

A team builds a reference by `SELECT declared_total_vnd FROM raw`, then compares it against `declared_total` itself.

**Solution:** That is circular reconciliation and does not prove accuracy. A separate ledger/source-of-truth with snapshot/as-of/currency/owner and coverage is required. Internal sum-of-items checks remain useful, yet serve a different invariant.

### Exercise T — SQL NULL vs. JSON `null`

One order has `payload ? 'items'=false`, and another has `payload ? 'items'=true`, `jsonb_typeof(payload->'items')='null'`.

**Solution:** The first is a **missing key** (lookup yields SQL NULL), while the second has an **explicit JSON `null`**; reasons differ, and neither should be `COALESCE`d into an empty array.

### Exercise U — Numeric Overflow and Precision

A product has `qty=1000000000` (valid JSON number), yet the contract caps `qty` at 1,000.

**Solution:** `QTY_INVALID` because it is out of range. For large monetary values, use `NUMERIC`/`BigDecimal` with bounds; never cast to `int` before checking or use `double` and round.

### Exercise V — JSON Duplicate Keys

Raw text has `{"qty":2,"qty":"2"}`. Why might validating after `::jsonb` miss it?

**Solution:** JSONB canonicalizes object keys and does not store both occurrences; a parser with **strict duplicate detection on raw bytes** is required. Keep event/raw pointers for auditing.

### Exercise W — Schema Evolution

A producer renames `qty` to `quantity` and `unit_price_vnd` to `unitPrice` starting on rollout day.

**Solution:** This is contract drift. Use source version/effective date, approved mappings, shadow tests, and versioned re-evaluation. Do not automatically remap similarly named fields before verifying meaning/units.

### Exercise X — Late-Arriving Fix

D12 is HELD for missing `qty`; the correction arrives after order reports have already been generated.

**Solution:** Keep D12 raw intact, ingest the correction with source event/version and authorization, revalidate the whole root, reconcile against independent references, publish idempotently, and restate affected reports. Track resolution latency without mutating historical raw.

## 25. Golden Tests, Acceptance Criteria, and Implementation Checklist

### 25.1. Contract Verification Test Suite

| Test ID | Input / Condition | Expected |
|---|---|---|
| T01 | Valid product-only root | ACCEPT |
| T02 | Product+fee together in one array | ACCEPT, do not treat different shapes as error |
| T03 | Fee-only with description | ACCEPT |
| T04 | Optional `tags` absent | ACCEPT if other rules PASS |
| T05 | Optional `tags` empty array | ACCEPT |
| T06 | Root missing `items` | MISSING_ITEMS |
| T07 | Root `items:null` | ITEMS_NULL |
| T08 | Root `items:[]` under non-empty contract | ITEMS_EMPTY |
| T09 | Root `items` is a scalar string | ITEMS_NOT_ARRAY |
| T10 | Array has scalar string | ELEMENT_NOT_OBJECT and path index |
| T11 | Array has JSON `null` element | NULL_ITEM |
| T12 | Array has direct nested array | NESTED_ARRAY_ITEM |
| T13 | Product missing `kind` | MISSING_KIND |
| T14 | Product `kind` is number/null | KIND_INVALID |
| T15 | Unknown `kind:"coupon"` | UNKNOWN_KIND |
| T16 | Product missing `sku` | MISSING_SKU |
| T17 | SKU invalid regex/type | SKU_INVALID |
| T18 | Product missing `qty` | MISSING_QTY |
| T19 | `qty` JSON string `"2"` | QTY_INVALID |
| T20 | Fractional `qty` `1.5` | QTY_INVALID |
| T21 | `qty` `2.0` under numeric-value contract | Valid if in range |
| T22 | `qty` `0/-1/1001` | QTY_INVALID |
| T23 | Price missing or <=0 | MISSING_PRICE/PRICE_INVALID |
| T24 | Fee missing `fee_code` | MISSING_FEE_CODE |
| T25 | Fee code outside enum | FEE_CODE_INVALID |
| T26 | Fee missing `amount_vnd` | MISSING_AMOUNT |
| T27 | Fee amount boolean/string/null | AMOUNT_INVALID |
| T28 | Product has `tags:null` | TAGS_NOT_ARRAY |
| T29 | `tags` array has number/boolean/null | TAG_ELEMENT_INVALID |
| T30 | `tags` has 2 identical strings | TAG_DUPLICATE on 2nd |
| T31 | Two products share SKU in one order | DUPLICATE_SKU on 2nd |
| T32 | Product has unexpected field `debug` | UNEXPECTED_FIELD |
| T33 | Root has unexpected field | UNEXPECTED_ROOT_FIELD |
| T34 | `description` is whitespace-only | DESCRIPTION_INVALID |
| T35 | Computed amount ≠ declared | TOTAL_MISMATCH if structure PASSES |
| T36 | Payload fails multiple fields | Multiple issues yet one root HOLD |
| T37 | Invalid container records not dropped | Raw count preserved |
| T38 | Row from `LEFT JOIN` with no element | Do not call it a JSON `null` element |
| T39 | Raw JSON with duplicate object key | Strict parser fails before JSONB |
| T40 | Huge out-of-range JSON number | Domain failure, no numeric overflow |
| T41 | Reference timeout/503 | ERROR_EVALUATING, not NOT_FOUND |
| T42 | Final reference snapshot missing key | HOLD_REFERENCE_MISSING |
| T43 | Same source event ID identical replay | Skip side effects, preserve audit |
| T44 | Same event ID conflicting payload | HOLD source conflict, pick no winner |
| T45 | Array exceeds size/depth budget | Quarantine / evaluation resource policy |
| T46 | Source schema version change | Shadow compare, no silent accept |
| T47 | Correction arrives after publication | Versioned revalidation + restatement |
| T48 | Rerun on same snapshot/rule/reference | Identical decisions and counts |
| T49 | Publication error | Never let HOLD reach official output |
| T50 | Golden fixture D01–D20 | 5 ACCEPT, 15 HOLD, 15 issues |
| T51 | Accepted lines | 4 products + 2 fees = 6 |
| T52 | Accepted financial total | 840 product + 125 fee = 965 VND |
| T53 | Expanded physical array elements | 19 (16 object, 1 string, 1 null, 1 array) |
| T54 | Corrected source record | Old raw intact, correction versioned |

### 25.2. Sample Dataset Acceptance Criteria

After running Sections 11–16 and Java 17, the quantitative outputs must simultaneously satisfy:

\[
20=5\ \mathrm{ACCEPT}+15\ \mathrm{HOLD}.
\]

\[
6\ \mathrm{accepted\ lines}
=4\ \mathrm{products}+2\ \mathrm{fees}.
\]

\[
965=840\ \mathrm{product\ VND}
+125\ \mathrm{fee\ VND}.
\]

\[
19\ \mathrm{physical\ expanded\ elements}
=16\ \mathrm{objects}+1\ \mathrm{string}
+1\ \mathrm{JSON\ null}+1\ \mathrm{nested\ array}.
\]

Issue codes on D06–D20 must match the matrix in Section 14.2. **Never** alter expected tests to fit code output if a mismatch appears: verify the dataset, contract, parser number semantics, and implementation.

### 25.3. Production Checklist

- [ ] Data product, source, business grain, contract/version, and owner are defined.
- [ ] Raw JSON/text is retained immutably with source ID, event ID, checksum, offset, and lineage.
- [ ] Parser enforces encoding/JSON syntax validation and strict duplicate-key policy.
- [ ] Limits on payload size, array length, nested depth, and error count are enforced.
- [ ] Root/array/paths have explicit required/optional/null policies.
- [ ] Missing fields, explicit JSON `null`, and SQL `NULL` are distinguished.
- [ ] `jsonb_array_elements` runs only after type guards, without dropping invalid roots from denominators.
- [ ] Element indices are recorded consistently 0-based; stable line IDs exist if corrections are needed.
- [ ] Array contract specifies homogeneous, tagged union, or nested/matrix with ragged policy.
- [ ] Discriminator `kind` is required, with a distinct schema for each branch.
- [ ] All product/fee fields are validated for type, grammar, enum, and domain.
- [ ] Optional fields when present still obey type rules; explicit `null` is not treated as absent.
- [ ] Nested `tags`/arrays are checked **element-by-element** with uniqueness at the right grain.
- [ ] `items` rules are not blindly reused on nested arrays with different schemas.
- [ ] Number integrality and precision are aligned between PostgreSQL and Java.
- [ ] JSON strings are never coerced to numbers, and prices/quantities are never auto-rounded.
- [ ] All unknown keys/variants are handled by contract version, never silently accepted.
- [ ] Verified whether SKU/fee uniqueness fits real business needs or is demo-only.
- [ ] All-rule-results plus primary reason, JSONPath, source/version/owner are recorded.
- [ ] Invalid roots/elements are HELD or marked partial per policy; never filtered to publish sums.
- [ ] Internal declared/computed totals are reconciled with `NUMERIC`/`BigDecimal`.
- [ ] Source-wide accuracy and completeness are verified with an **independent** reference/manifest.
- [ ] Technical evaluator errors are separated from invalid payloads and missing references.
- [ ] Event ID replay and payload conflicts have idempotency/correction policies.
- [ ] Checkpoints advance past errors only after durable quarantine/ledger persistence is confirmed.
- [ ] Approvals, source corrections, rule versions, and as-was-known/restated outputs exist.
- [ ] Dashboards do not exclude the 15 HOLDs from raw quality denominators.
- [ ] SLIs report root/event/element/issue grain and numerators/denominators explicitly.
- [ ] Schema drift alerts cover new keys, new kinds, null rates, and numeric type shifts.
- [ ] Quarantine has owner/SLA, raw pointer, audit, and resolution workflow.
- [ ] Golden tests cover 20 orders, integer-vs-string, missing/null, nested arrays, duplicates, and total mismatch.
- [ ] CPU/RAM budgets guard against abnormal arrays; bad sources never drop records.
- [ ] Financial/CDE publication has hard gates independent of ingestion status.
- [ ] Controls cover all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, timeliness**.

## Key Takeaways

- **An array being `array`-typed is not enough for data quality.** You must also check each element's type, schema branch, required/optional fields, domain bounds, and nested arrays.
- **Heterogeneity does not equal error:** `product` and `fee` differ in shape yet are valid when governed by an explicit tagged union `kind` in the contract; stray scalars/nulls/nested arrays must be HELD.
- **Missing, JSON `null`, empty arrays, and wrong container types are distinct states.** Never auto-`COALESCE` to `[]` or use unguarded `CROSS JOIN`s that lose invalid roots.
- **Record errors by JSONPath and source identity**, separating issue row counts from root HOLD counts; raw must be immutable, and source corrections/versions need evidence.
- **Compute sums and publish only after hard gates pass:** in the 20-order set, 5 ACCEPT orders have 6 lines (4 products, 2 fees) totaling **965 VND**; the 15 HOLD orders remain in the raw denominator.
- **`NUMERIC`/`BigDecimal`, type guards before casting, parser duplicate-key checks, strict schema versioning, quarantine, idempotency, and independent source references** are core pillars of DATA_QUALITY on hierarchical data.
