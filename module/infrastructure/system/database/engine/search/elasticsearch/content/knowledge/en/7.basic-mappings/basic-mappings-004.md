# Numeric Types, `scaled_float`, and Choosing Precision in Elasticsearch

## 1. Objectives and Context

This lesson belongs to the **Basic Mappings** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. When indexing documents for full-text search, using Query DSL, relevance scoring, aggregations, vector search, and Java/Spring Data Elasticsearch integration, we often focus on `text` and `keyword`. However, an unsuitable numeric mapping can introduce silent bugs: unexpected price-filter results, rounded measurements, out-of-range data, or statistics that no longer match business rules.

This lesson dives into **numeric types, `scaled_float`, and how to choose precision**. After studying it, you can:

- Distinguish `byte`, `short`, `integer`, `long`, `unsigned_long`, `half_float`, `float`, `double`, and `scaled_float`.
- Choose data types based on **value range**, **unit of measure**, **resolution step**, and **acceptable error margin**.
- Understand how `scaled_float` multiplies by `scaling_factor`, rounds, and stores an integer value.
- Know when to store **money in the smallest unit as `long`**, rather than using floating-point numbers.
- Create explicit mappings, send documents, run `term`/`range` queries, sort, and execute aggregations.
- Detect precision loss, mistyped data, integer limits, `coerce`/`ignore_malformed` pitfalls, and impacts on Java/Spring Boot.

> **Principle:** Base numeric type decisions on *data semantics* before optimizing storage. Values requiring exact unit-by-unit precision must use representations and calculations guaranteeing appropriate accuracy; `scaled_float` provides **fixed resolution**, not infinite-precision decimals.

## 2. Overview Table of Numeric Types

Elasticsearch offers multiple numeric types across two main groups: **integers** and **floating-point numbers**. The bounds below describe the nature of each data type; JSON mapping, client behavior, and query support can vary by version, so always check the Elasticsearch version in use.

| Mapping Type | Typical Representation / Range | When to Use | Things to Watch |
|---|---|---|---|
| `byte` | Signed 8-bit integer: -128 to 127 | Small level codes, discrete indices with controlled domain | Out-of-range data can fail indexing |
| `short` | Signed 16-bit integer: -32,768 to 32,767 | Small quantities, small numeric statuses | Avoid if values could grow past the range |
| `integer` | Signed 32-bit integer: -2³¹ to 2³¹−1 | Inventory, moderate counts, sequence numbers | Can overflow on large counters or wrong units |
| `long` | Signed 64-bit integer: -2⁶³ to 2⁶³−1 | Large counts, numeric timestamps, money in smallest unit | JavaScript clients have precision limits on large integers |
| `unsigned_long` | Unsigned 64-bit integer: 0 to 2⁶⁴−1 | Non-negative IDs/counters needing full unsigned 64-bit range | Check large-number handling in clients, serialization, and aggregations |
| `half_float` | 16-bit binary floating point | Measurements tolerating low precision | Significant detail loss, small range, easy rounding |
| `float` | 32-bit binary floating point | Scores, approximate values when high precision is unneeded | Cannot represent most common decimals exactly |
| `double` | 64-bit binary floating point | Measurements and calculations needing relatively high precision | Still binary floating point, **not exact decimal** |
| `scaled_float` | Floating value multiplied by a factor then rounded to store as `long` | Scores, ratios, dimensions, measurements with **known resolution step** | Quantizes data by `scaling_factor`; can alter filter/aggregation results |

Elasticsearch also provides specialized range types such as `integer_range`, `long_range`, `float_range`, and `double_range` to model **value intervals**. Those solve a different problem from a single measurement and are not the first choice for price, inventory, or rating fields.

### 2.1. Is the Smallest Type Always the Most Economical?

Do not decide solely on theoretical bit widths. Elasticsearch/Lucene uses compressed index structures and `doc_values`, so disk footprint depends on **value distribution, document count, index/doc_values settings, and encoding**. Changing `integer` to `byte` does not automatically shrink the index by four times.

Prioritize:

1. Current range and reasonable growth bounds.
2. Sign (negative/positive) and unit of measure.
3. Operations needed: `term`, `range`, sorting, histograms, `sum`, `avg`, percentiles.
4. Acceptable error margin and serialization format across clients.
5. Benchmarks on real data, mappings, and queries.

### 2.2. Numeric Types vs. Identifier Strings

Not every all-digit string should be a numeric field. For instance, `product_id = "000123"` is an **identifier**, not a quantity for addition, subtraction, or range comparisons. Converting it to `integer` strips leading zeros and can break ID semantics.

**Rule:** Use `keyword` for item codes, phone numbers, postal codes, account codes, or employee codes if the goal is exact matching, even when every character is a digit.

## 3. Integer Precision

### 3.1. Value Ranges and Overflow

Suppose a system stores `view_count` as `integer`. The maximum value of a signed 32-bit integer is:

```text
2_147_483_647
```

If a value exceeding this limit is sent to an `integer` field, Elasticsearch generally returns a parse/mapping error rather than automatically promoting the declared field to `long`. For metrics that can grow into billions, `long` is the better choice.

Example index creation:

```http
PUT /numeric-ranges-lab
{
  "mappings": {
    "properties": {
      "stock": { "type": "integer" },
      "view_count": { "type": "long" },
      "small_level": { "type": "byte" },
      "external_counter": { "type": "unsigned_long" }
    }
  }
}
```

Valid document:

```http
PUT /numeric-ranges-lab/_doc/1
{
  "stock": 125,
  "view_count": 3500000000,
  "small_level": 5,
  "external_counter": "18446744073709551615"
}
```

The `unsigned_long` value here is sent as a **digit string** to prevent JavaScript clients from silently rounding large integers before sending the request. Elasticsearch accepts valid numeric representations depending on type and config; applications should check client/version requirements instead of assuming every library transmits large numbers accurately.

Out-of-range test payload:

```http
POST /numeric-ranges-lab/_doc
{
  "stock": 3000000000
}
```

With `stock: integer` intact, this request cannot be indexed as a valid `integer`. When errors occur, read `error.type`, `error.reason`, and `caused_by` (if present); do not blindly enable error-ignoring settings to mask invalid stock fields.

### 3.2. Precision at the Client Layer

With `long`, Elasticsearch can store signed 64-bit integers. However, JavaScript `Number` represents **all integers** accurately only up to `2^53 - 1`. For example:

```text
Integer value:             9_007_199_254_740_993
Safe JS Number threshold:  9_007_199_254_740_991
```

When reading and writing large numbers via browsers or Node.js, adopt appropriate solutions such as **numeric strings / BigInt at the application layer**, JSON parsers preserving large integers, or schema-driven API conversions. Do not mix large integers from Elasticsearch with `double` and expect unit-level accuracy.

Java `long` has a signed 64-bit range matching Elasticsearch's `long`. For `unsigned_long` above 2⁶³−1, use unsigned-capable types/libraries or `BigInteger`/strings during transmission.

## 4. Floating-Point Numbers: `half_float`, `float`, and `double`

Binary floating-point types represent values by **sign, significand, and exponent**. Most decimals like 0.1 or 19.99 **have no exact finite binary representation**.

Conceptual illustration:

```text
Mathematical value:         0.1
float/double representation: approximate value close to 0.1
```

Therefore, sequential floating-point arithmetic can produce results slightly different from the decimal values users expect. This is a property of floating point itself, not specific to Elasticsearch.

| Type | Relative Precision | Usage Guidance |
|---|---|---|
| `half_float` | Roughly 3–4 significant decimal digits | Coarse measurements with wide tolerance |
| `float` | Roughly 6–7 significant decimal digits | Signals, temperatures, general metrics |
| `double` | Roughly 15–16 significant decimal digits | Quantities needing small relative error within suitable bounds |

**Significant digits differ from digits after the decimal point.** `float` does not guarantee 6 fractional digits for every value. As measurements grow larger, the step between consecutive representable values also grows larger.

### 4.1. Example Choosing Types for Measurements

Suppose a monitoring document contains:

```json
{
  "temperature_c": 36.75,
  "humidity_percent": 58.4,
  "scientific_measurement": 0.000000123456789
}
```

If temperature is only needed to 0.1°C, `float` may suffice; if measurements require higher relative precision, `double` is usually more suitable. If an application requires exact 0.01°C increments per metrology standards, storing **integers in units of 0.01°C** is also worth considering.

**Do not choose `double` just because you see many digits in JSON.** Sensor accuracy, significant digit count, and business requirements determine the data type. `double` does not magically improve input data that is only accurate to two digits.

### 4.2. Non-Finite Numbers and Mistyped Data

Standard JSON inputs do not validly represent `NaN`, `Infinity`, or `-Infinity` as JSON numbers. For data originating from Java/Python calculations, handle non-finite values, nulls, and missing fields before sending to Elasticsearch.

A numeric field might also encounter strings like `"khong-co-du-lieu"`. Establish a consistent missing-data convention—such as omitting the field, using `null`, or a separate data-quality field; **do not automatically replace invalid values with 0**, since 0 often carries real measurement meaning.

## 5. How Does `scaled_float` Work?

`scaled_float` is an Elasticsearch floating-point type that stores values as a **`long` integer after multiplying by a fixed scaling factor and rounding**. It is a strong option when you have many decimals with a **predetermined resolution** and want to leverage quantized integer storage/reads.

For input value `x` and `scaling_factor = S` (a positive number), the idea is:

```text
Input value               x
Multiply by factor        x × S
Round for storage         n = round(x × S)    (n within long range)
Numeric value for search  ≈ n / S

Resolution step (quantization step) = 1 / S
```

This is an intuitive model for representable data; rounding details, bounds, and binary floating-point edge cases still require care at boundaries.

### 5.1. Example `scaling_factor = 100`

| Input `x` | `x × 100` | Stored Integer (Illustrative) | Quantized Value |
|---:|---:|---:|---:|
| 19.99 | 1,999 | 1,999 | 19.99 |
| 19.994 | 1,999.4 | 1,999 | 19.99 |
| 19.996 | 1,999.6 | 2,000 | 20.00 |
| 0.001 | 0.1 | 0 | 0.00 |
| 1.234 | 123.4 | 123 | 1.23 |

With `S = 100`, the spacing between two representable values via integer codes is **0.01**. Within normal operating ranges and excluding edge cases, quantization error from nearest rounding is roughly **at most 0.005 units**. However, binary floating-point operations during computation and Elasticsearch internals can make half-step ties unpredictable if exact per-digit financial math is expected.

**Important:** Two different inputs can become the **exact same indexed value**. Elasticsearch can still return the original `_source` containing `19.994`, while sorting, range filters, and aggregations use the quantized representation. Do not compare `_source` against sort/aggregation values assuming they must match identically.

### 5.2. Choosing `scaling_factor`

| Need | Suggested `scaling_factor` to Test | Resolution |
|---|---:|---:|
| Rating scores to 1 decimal place | `10` | 0.1 |
| Temperatures to 2 decimal places | `100` | 0.01 |
| Ratios in 0–1 to 4 decimal places | `10000` | 0.0001 |
| Quantities needing 6 decimal places | `1000000` | 0.000001 |

Choose `S` so that **resolution ≤ acceptable rounding error** and **maximum value × S stays within signed `long` range**. Do not pick a huge `S` on impulse: an excessively large factor can shrink or erase compression benefits, raise overflow risk, and create false expectations of precision.

The factor must be positive and specified in the mapping. If resolution must change later, you usually need to **create a new index and reindex**, just like changing a field's type.

### 5.3. Mapping and Document Example

```http
PUT /measurements-scaled-v1
{
  "mappings": {
    "properties": {
      "sensor_id": { "type": "keyword" },
      "temperature_c": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "humidity_ratio": {
        "type": "scaled_float",
        "scaling_factor": 10000
      },
      "quality_score": {
        "type": "scaled_float",
        "scaling_factor": 10
      },
      "captured_at": { "type": "date" }
    }
  }
}
```

```http
PUT /measurements-scaled-v1/_doc/m-001?refresh=wait_for
{
  "sensor_id": "sensor-a",
  "temperature_c": 24.376,
  "humidity_ratio": 0.58427,
  "quality_score": 8.46,
  "captured_at": "2026-11-29T09:00:00Z"
}
```

Under the quantization model:

- `temperature_c` is indexed at ~0.01°C resolution, so `24.376` is near `24.38`.
- `humidity_ratio` has step 0.0001, so `0.58427` is near `0.5843`.
- `quality_score` has step 0.1, so `8.46` is near `8.5`.

Read mapping:

```http
GET /measurements-scaled-v1/_mapping
```

Read `_source`:

```http
GET /measurements-scaled-v1/_doc/m-001
```

**Inspect carefully:** `_source` usually retains the stored input (`24.376`), whereas values read from `doc_values` are quantized. Under different `_source` storage configs, or when fields are reconstructed from doc values, returned values may differ. Thus, to verify scaling effects, inspect **sort values, field values, or aggregations** per mapping, not `_source` alone.

### 5.4. Range Limits and Saturation

Intuitively, for factor `S`:

```text
Approximate positive limit ≈ Long.MAX_VALUE / S
Approximate negative limit ≈ Long.MIN_VALUE / S
```

If `data × scaling_factor` exceeds what a `long` integer can represent, `scaled_float` may **saturate/clamp** to an extreme boundary value per Elasticsearch mechanics rather than preserving the original magnitude. Never treat this mechanism as a safe boundary check.

For instance, huge energy readings with `S=1_000_000_000` can push scaled values beyond storage capacity. To avoid information loss:

1. Determine **min/max inputs** possible in business logic.
2. Multiply that range by `S` and verify it fits inside signed 64-bit bounds with headroom.
3. Test near-boundary values, negative values, and half-step points.
4. For data that cannot tolerate quantization, consider `double`, integer units, or keeping exact values in a dedicated transactional store.

## 6. Money, Taxes, and Values Requiring Unit-Exact Precision

**Money is the easiest case to get wrong.** Do not use `float`, `double`, or `scaled_float` as the **sole authoritative** representation for monetary amounts requiring exact computation during checkout, reconciliation, or auditing.

### 6.1. Storing the Smallest Currency Unit as an Integer

Suppose an application prices items in VND **in whole dong**:

```json
{
  "product_id": "P001",
  "price_vnd": 1590000
}
```

Mapping:

```json
{
  "price_vnd": {
    "type": "long"
  }
}
```

For USD or foreign currencies with a common smallest unit of 0.01, store in cents:

```json
{
  "currency": "USD",
  "price_minor": 1999
}
```

`price_minor = 1999` corresponds to **19.99 USD** under the `minor unit = cents` convention. However, decimal places depend on **currency and business rules**; do not assume every currency has two decimal places. Currency conversion also requires dedicated exchange-rate and rounding rules.

Benefits:

- Allows comparison, range filtering, and **exact storage down to the smallest unit**, provided values stay within integer bounds.
- Avoids binary floating-point approximation of `19.99` in storage and transport.
- Makes integer business constraints easy to express, e.g., `price_minor >= 0`.

Limitations:

- Must document the **field's unit** clearly in schemas and APIs.
- Must prevent overflow during multiplication/unit conversion or summation.
- Business totals should still be computed and verified in an appropriate transactional system, not solely from search engine aggregations.

### 6.2. Why `scaled_float` Does Not Equal Exact Decimal

With `scaled_float` and `scaling_factor = 100`, `19.994` becomes roughly `19.99` and `19.996` becomes roughly `20.00`. This is an **intentional rounding choice** at indexing time. Even though a factor of 100 suggests "two decimal places," multiplication and rounding can occur in binary floating point, offering none of the deterministic decimal rounding policies of `BigDecimal` with `RoundingMode`.

Some applications tolerate error in **displayed scores**, **ratios**, or **statistical metrics**; `scaled_float` makes sense there. For taxes, exchange rates, complex interest, or exact settlement reconciliation:

1. Use `BigDecimal`/decimal in the business layer or a suitable RDBMS.
2. Apply business rounding rules **before sending to the search index**.
3. Store the final result in the smallest unit as `long` when range permits.
4. Use `scaled_float` only for approximate display/analytical fields if needed.

### 6.3. Can `sum` Aggregation Be Used on Integer Prices?

You can run aggregations on `long` to analyze indexed data, but many numeric aggregations in Elasticsearch return **floating-point** results; if counts/magnitudes exceed floating-point exact-integer precision, totals may cease to be exact to the single unit. Moreover, results reflect **refreshed data**, which can lag behind live transactions.

Therefore, **billing and ledgers** must be computed in a transactional system with proper constraints. Elasticsearch excels at filtering, ranking, and dashboards/analytics under accepted error and freshness models.

## 7. Designing a Numeric Mapping for Product Search

Example of a product search index combining price, stock, ratings, and approximate metrics:

```http
PUT /products-numeric-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "stock_quantity": { "type": "integer" },
      "view_count": { "type": "long" },
      "rating": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "discount_ratio": {
        "type": "scaled_float",
        "scaling_factor": 10000
      },
      "weight_kg": { "type": "double" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Decision rationale:

| Field | Type | Reason |
|---|---|---|
| `product_id` | `keyword` | ID, not a measurement; preserves formatting |
| `name` | `text` | Full-text search and relevance |
| `category` | `keyword` | Exact filtering, `terms` aggregation |
| `price_minor` | `long` | Stores money in smallest unit |
| `stock_quantity` | `integer` | Integer count within controlled range |
| `view_count` | `long` | Counter that can exceed signed 32-bit |
| `rating` | `scaled_float, S=100` | Score 0–5, accepts 0.01 step |
| `discount_ratio` | `scaled_float, S=10000` | Ratio 0–1, accepts 0.0001 step |
| `weight_kg` | `double` | Physical measurement needing relatively high precision per sample requirement |
| `updated_at` | `date` | Timestamp; distinct from an arbitrary numeric field |

**`dynamic: "strict"`** causes requests with undeclared fields to be rejected, catching field typos or out-of-schema data. This works well for a stable read model; it also requires controlled mapping updates when expanding the schema.

Ingest a document:

```http
PUT /products-numeric-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth",
  "category": "audio",
  "price_minor": 1590000,
  "stock_quantity": 35,
  "view_count": 3500000000,
  "rating": 4.876,
  "discount_ratio": 0.07535,
  "weight_kg": 0.2386,
  "updated_at": "2026-11-29T09:00:00Z"
}
```

`rating` and `discount_ratio` have higher input precision than stored by `scaled_float`, so operations on **indexed numeric values** will use the quantized data rather than matching `_source` verbatim.

### 7.1. Filtering Price, In-Stock Items, and Sorting by Price

```http
GET /products-numeric-v1/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "range": { "price_minor": { "lte": 2000000 } } },
        { "range": { "stock_quantity": { "gt": 0 } } },
        { "term": { "category": "audio" } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price_minor": "asc" }
  ],
  "size": 10
}
```

Price conditions compare directly in **whole dong** per the example schema. If a client sends thresholds in thousands of dong instead of dong, the query remains syntactically valid yet business-wrong. Manage **units and scale** in API contracts, documentation, and conversion layers.

### 7.2. Aggregations for Price, Rating, and Stock

```http
GET /products-numeric-v1/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "prices": {
      "stats": { "field": "price_minor" }
    },
    "rating_avg": {
      "avg": { "field": "rating" }
    },
    "stock_total": {
      "sum": { "field": "stock_quantity" }
    }
  }
}
```

Notes:

- `stats` computes statistics across all documents matching the query, not just one page of hits.
- `avg` of `rating` reflects values **quantized** by factor 100.
- `sum` and numeric aggregations may return **`double`**; do not use these results to claim exact settlement accounting or exact huge sums.
- Elasticsearch is a near real-time search engine; aggregation data may not yet include unrefreshed documents.
- Distributed aggregations carry accuracy/completeness considerations depending on aggregation type, shard count, data distribution, and shard errors. Inspect `timed_out` and `_shards.failed` in responses.

### 7.3. Inspecting Quantized Values via `sort` and `fields`

To observe indexed numeric values, sort by a `scaled_float` field:

```http
GET /products-numeric-v1/_search
{
  "_source": ["product_id", "rating", "discount_ratio"],
  "fields": ["rating", "discount_ratio"],
  "query": {
    "term": {
      "product_id": "P001"
    }
  },
  "sort": [
    { "rating": "asc" }
  ]
}
```

Inspect `_source`, `fields`, and `sort` in the response and compare. How `fields` formats output can depend on field type, mapping, and config; `sort` on a numeric field relies on indexed/doc values. For example, raw `rating` `4.876` may appear around `4.88` in sort for step `0.01`. This is a better verification than just checking the submitted JSON.

## 8. `coerce`, `ignore_malformed`, and Input Data

Elasticsearch provides mapping parameters controlling how mistyped numeric fields are handled. They are useful, yet if used carelessly they can hide upstream data errors.

### 8.1. `coerce`: Should Type Conversion Be Allowed?

If the system receives:

```json
{
  "stock_quantity": "15"
}
```

A numeric string can be converted to a number if the field supports coercion and settings allow it. For strict JSON APIs, consider `"coerce": false` to detect when clients send wrong types.

Example:

```http
PUT /strict-numeric-lab
{
  "mappings": {
    "properties": {
      "stock_quantity": {
        "type": "integer",
        "coerce": false
      },
      "price_minor": {
        "type": "long",
        "coerce": false
      }
    }
  }
}
```

With `coerce=false`, sending an integer as a string can be rejected. This enforces the data contract by failing early. With `coerce=true`, valid conversions can occur, though you should not assume any arbitrary string or float will convert the way you expect.

### 8.2. `ignore_malformed`: Skipping Mistyped Fields

With `ignore_malformed=true` on supported field types, Elasticsearch can **skip just the invalid field** while still indexing the remaining fields. The document can then appear in search results while **the numeric field is missing from the index**, causing range filters and statistics to misrepresent the source.

Example:

```http
PUT /quality-numeric-lab
{
  "mappings": {
    "properties": {
      "sensor_id": { "type": "keyword" },
      "temperature_c": {
        "type": "float",
        "ignore_malformed": true
      }
    }
  }
}
```

Send data:

```http
PUT /quality-numeric-lab/_doc/m001?refresh=wait_for
{
  "sensor_id": "sensor-a",
  "temperature_c": "not-a-number"
}
```

Applications must still monitor skipped fields—such as `_ignored` metadata in relevant responses/searches—and alert on input data issues. Never enable `ignore_malformed` for product prices or transaction amounts if dropping the field would cause serious business inaccuracies.

### 8.3. `null`, Missing Fields, and Zero

These three cases differ:

```json
{ "stock_quantity": 0 }
```

```json
{ "stock_quantity": null }
```

```json
{ "product_id": "P001" }
```

- **0** is an actual number supplied.
- `null` is normally not indexed as 0.
- An absent field also normally has no indexed value.
- `null_value` can be used on supported field types, but must use a semantically meaningful sentinel; it does not alter `_source`.

When computing statistics, distinguishing "no data" from "value equals zero" is essential for accurate math.

## 9. Dynamic Mapping and Changing Numeric Types

If Elasticsearch is allowed to infer mapping upon first seeing data, it can create numeric mappings from JSON value types and active **dynamic templates**. For example, a field receiving an integer in the first document may get `long`; a field receiving a float gets an inferred type per the environment's mapping rules. Inferred types do not necessarily match the range or error tolerance required by business logic. **Do not rely on automatic type guessing** when precision matters.

To verify in practice, always inspect:

```http
GET /products-numeric-v1/_mapping
```

If the index does not exist yet and you want a clear schema, **create the mapping before ingesting**. For critical fields, explicit mapping is far easier to control than dynamic mapping.

### 9.1. Why Can't `float` Be Arbitrarily Changed to `scaled_float`?

Field types are baked into index structures. Hence, you **cannot directly change an existing field's type** via `PUT /_mapping` if it alters how indexed data is represented. New fields can be added in certain cases, but changing an old field's representation usually requires:

1. Creating `products-numeric-v2` with the new mapping.
2. Reindexing source data into the new index; controlling unit conversion and rounding at the source/pipeline if needed.
3. Syncing updates/deletes occurring during reindexing via CDC/outbox or a catch-up strategy.
4. Testing boundary values, filter queries, sorting, and aggregations on v2.
5. Switching read/write aliases once v2 data is ready; monitor and keep a rollback plan.

Aliases decouple applications from physical index names, but **switching an alias does not copy data**.

### 9.2. Incompatible Types Across Multiple Indices

If a search alias points to two indices:

```text
catalog-read -> products-v1 (price: float)
catalog-read -> products-v2 (price: long)
```

then cross-index sorting, aggregations, or field metadata queries may hit type conflicts or return inconsistent results. Before pointing one alias at multiple indices, verify compatibility via `_field_caps`:

```http
GET /products-v*/_field_caps?fields=price_minor,rating,stock_quantity
```

Prioritize unifying units and field types across indices queried together. When migrating from an old field to a new one, manage schema versions explicitly and schedule cutovers rather than letting clients guess.

## 10. Java / Spring Boot: Computing Accurately Before Indexing

A Java REST API may accept prices in decimal format for display, yet before indexing it should convert to the **smallest unit** under transparent rules.

### 10.1. Using `BigDecimal` to Convert Money to `long`

Example USD price with exactly **2 decimal places** per data contract:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MoneyConverter {
    private MoneyConverter() {}

    public static long usdToCents(String decimalAmount) {
        BigDecimal amount = new BigDecimal(decimalAmount);

        // Reject inputs with more than 2 significant decimal places,
        // avoiding silent rounding of transactional values.
        BigDecimal normalized = amount.setScale(2, RoundingMode.UNNECESSARY);
        return normalized.movePointRight(2).longValueExact();
    }

    public static BigDecimal centsToUsd(long cents) {
        return BigDecimal.valueOf(cents, 2);
    }

    public static void main(String[] args) {
        long cents = usdToCents("19.99");
        System.out.println(cents);            // 1999
        System.out.println(centsToUsd(cents));  // 19.99
    }
}
```

Why is this approach sound?

- `new BigDecimal(String)` reads decimal values from strings, bypassing an already-inaccurate `double`.
- `setScale(2, UNNECESSARY)` rejects inputs requiring rounding so business logic handles them explicitly.
- `movePointRight(2)` shifts the currency unit.
- `longValueExact()` catches unexpected fractional parts or `long` overflow.
- Negative prices, currencies, and tax rules should be validated separately in the domain layer.

If business contracts **allow rounding**, specify the exact `RoundingMode` (e.g., `HALF_UP` or `HALF_EVEN`), document the rule, and apply it consistently at pricing time. Never let `scaled_float` indexing silently decide billing policies.

### 10.2. How Java Models Should Align With Mappings

Example search document:

```java
public record ProductSearchDocument(
    String productId,
    String name,
    long priceMinor,
    int stockQuantity,
    long viewCount,
    double rating,
    double discountRatio
) {}
```

For `rating` and `discountRatio`, Java `double` passes approximate values; **Elasticsearch `scaled_float` further quantizes** them per the mapping. If the Java layer should also express step precision explicitly, apply rounding/validation in the DTO or domain before sending, without confusing `double` with `BigDecimal`.

With **Spring Data Elasticsearch**, you can declare mappings via entity annotations/definitions or proactively create indices using the REST API/Java API Client. Annotation names, mapping attributes, and index initialization behavior vary across Spring Data/Elasticsearch versions, so verify version compatibility in your project. Never recreate mappings per request.

### 10.3. Notes on Syncing From an RDBMS

If PostgreSQL is the authoritative source of truth:

```mermaid
flowchart LR
    API["Spring Boot API"] --> DB[("PostgreSQL: numeric/decimal")]
    DB --> E["Outbox / CDC"]
    E --> T["Indexer: validate, convert unit"]
    T --> ES[("Elasticsearch: long / scaled_float")]
    API -->|Search, range, sort| ES
```

- Transactional prices and amounts needing exact arithmetic should be protected inside database transactions with proper schemas/constraints.
- Indexers convert units, check overflow, and produce documents per schema version.
- Mapping failures must be routed to appropriate retry/investigation flows; deterministic data errors are not solved by infinite retries.
- Elasticsearch is a search read model: filtering and aggregation results can lag behind the RDBMS due to sync and refresh latency.
- Numeric fields tied to authorization or transaction correctness must be re-verified at the authoritative source when performing critical actions.

## 11. Performance and Footprint: Measuring on Real Workloads

Numeric mapping choices impact:

- **Index footprint:** compression efficiency and doc values structures; many numeric fields and documents enlarge the footprint.
- **Range filters and sorting:** appropriate numeric fields are optimized for range queries, though performance depends on data, shard count, and index structure.
- **Aggregations:** `sum`, `avg`, histograms, and percentiles on floats/`scaled_float` have differing error characteristics and costs.
- **Ingest:** type conversion, mapping checks, and index structures; bad fields can trigger rejections that pipelines must handle.
- **Display:** values from `_source`, `fields`, `sort`, and aggregations may differ due to rounding or numeric types.

A practical benchmark should create 3 indices with identical data and identical shard/replica counts:

| Option | Numeric Type | Verification Focus |
|---|---|---|
| A | `float` | Footprint and error for approximate measurements |
| B | `double` | Ability to retain extra significant digits and corresponding cost |
| C | `scaled_float` with suitable `S` | Quantization step, footprint, filter and aggregation speed |

Measure:

1. `pri.store.size`, indexing throughput, merge cost, and memory.
2. P50/P95/P99 latency for `range`, sort, `stats`, and combined text + filter queries.
3. Absolute/relative error on representative, tiny, negative, and boundary-adjacent values.
4. Compatibility across JSON serialization, Java DTOs, and reporting tools.
5. Ability to evolve mappings when data ranges expand or higher resolution is demanded.

Do not conclude "`scaled_float` always compresses better than `double`" or "`double` is always accurate enough for money." Suitability depends on actual values, business needs, and measurements.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing money in `float` for convenience | Binary floating-point rounding, unit inaccuracies in billing | Store smallest unit in `long`, use `BigDecimal` in business logic |
| Assuming `scaled_float` preserves all input digits | Range/sort/aggregation use quantized values | Choose `scaling_factor` from tolerance and verify post-indexing values |
| Choosing `scaling_factor` too small | Distinct values collapse into the same code | Increase resolution thoughtfully and reindex |
| Choosing `scaling_factor` too large | Risk of `long` overflow, loses compression benefit | Compute `max(|x|) × S`, test bounds, lower factor if needed |
| Using `integer` for unbounded counters | Data overflows signed 32-bit | Pick `long` when growth demands it |
| Using numeric types for IDs with leading zeros | Loses ID formatting | Use `keyword` |
| Parsing `long` through JavaScript `Number` | Can silently round large integers | Use large-integer-safe mechanisms in client/API |
| Trusting `_source` to inspect `scaled_float` rounding | Inspects wrong value vs. what sort/filter uses | Compare `_source` against `sort`/`fields`/aggregations |
| Enabling `ignore_malformed` on required fields | Document gets indexed with numeric field missing | Validate at ingestion, alert, and quarantine errors |
| Relying blindly on dynamic mapping | Numeric type does not meet precision needs | Create explicit mapping before ingest |
| Changing numeric mapping in place on populated data | API rejects type change or data becomes incompatible | New index, reindex, catch-up, switch alias |
| Using `sum` aggregation as an accounting ledger | Freshness and floats violate transactional precision | Compute money totals in transactional DB/service |
| Omitting units and schema versions | Clients confuse dong/cents, kg/g, or ratio/percentage | Name fields with units, check contracts and metadata |

## 13. Practice Exercises

### Exercise 1 — Choose Numeric Types

Given the following fields:

- `stock_quantity`: 0–50,000.
- `view_count`: may exceed 5 billion.
- `product_code`: string `"000245"`.
- `rating`: 0–5, displayed to 2 decimal places.
- `temperature_c`: -40 to 125, sensor error ±0.1°C.
- `price_minor`: integer money in smallest unit.

Choose the mapping type for each field, noting range, unit, and rationale. For `rating`, compare `float`, `double`, and `scaled_float` with `S=100`.

### Exercise 2 — Compute Quantization

A `ratio` field is declared as:

```json
{
  "type": "scaled_float",
  "scaling_factor": 1000
}
```

For input values `0.1231`, `0.1239`, `-0.1231`, and `-0.1239`:

1. Compute the value multiplied by `S`.
2. Predict quantized results for values not lying on exact half-step points.
3. Calculate the resolution step and maximum quantization error under nearest rounding.
4. Describe how to verify via Elasticsearch without relying solely on `_source`.

**Hint:** resolution step is `0.001`; in normal ranges, nearest-rounding quantization error is roughly at most `0.0005`.

### Exercise 3 — Distinguish Money Representations

An API receives price `"19.995"` USD. Business rules allow only 2 decimal places and **reject** prices requiring rounding.

1. Why shouldn't `19.995` simply be stored directly into `scaled_float(S=100)`?
2. Write Java `BigDecimal` validation that throws an error for this input.
3. Upon receiving `"19.99"`, which Elasticsearch type and value should be stored?
4. What must be watched if a cart total can exceed 2⁵³?

### Exercise 4 — Test Mapping and Errors

Create index `numeric-lab` with:

- `stock: integer` with `coerce=false`.
- `price_minor: long`.
- `score: scaled_float` with `scaling_factor=100`.

Try sending `stock: "10"`, `stock: 10`, `price_minor: 3000000000`, and `score: 4.876` in turn. Identify which request fails, why, and how to inspect the numeric value used for sorting.

### Exercise 5 — Search and Aggregation

Design a Query DSL search for products whose name relates to "tai nghe", price at most 2 million dong, and in stock; sort by `_score` then `price_minor`. Add an `avg` aggregation on `rating` and `stats` on `price_minor`.

Explain why `avg` on `rating` may differ from the average computed on raw `_source`, and why `sum` results should not be used for financial settlement.

### Exercise 6 — Changing Field Types as Products Expand

Index `products-v1` has `rating: float`. After evaluation, the team wants `scaled_float(S=100)` and to store prices as `price_minor: long` instead of `price: double`.

Describe the steps: v2 index, mapping, price conversion, reindex, data verification, syncing concurrent changes, switching read/write aliases, and rollback. List tests needed for boundary, negative, out-of-range, and null fields.

### Exercise 7 — Systems Thinking

A dashboard handles millions of temperature readings/day and a payment API handles tax amounts. Both systems use decimal numbers.

- Explain why "both have fractional parts" is **insufficient** to choose the same mapping.
- When can sensor data use `scaled_float`?
- When does a payment API require `BigDecimal` + `long` and RDBMS summation?
- Propose metrics to prove the design is both accurate and performant.

## 14. Key Takeaways

- **Integers** (`integer`/`long`/`unsigned_long`...) suit counts, smallest units, and values needing exact unit accuracy, provided they stay within type bounds and clients preserve them in transit.
- **Binary floats** (`half_float`/`float`/`double`) suit approximate quantities; they do not equal exact decimal arithmetic.
- **`scaled_float`** encodes values as `round(x × scaling_factor)`, so **resolution and range limits** must be designed, measured, and verified.
- **Mapping is a data contract**: define types, units, precision, invalid-input handling, and test both indexing and queries/aggregations.
- **Money and transactions** require transparent rounding rules, proper canonical representations, and an authoritative source of truth; Elasticsearch mainly serves retrieval/analytics with corresponding freshness and math characteristics.

When selecting numeric types in Elasticsearch, start with the question: **What does this value measure, what precision is mandatory, and what happens if one smallest unit is lost?** From there, choose `long`, `double`, or `scaled_float`, test against real data, and integrate safely with Java/Spring Data Elasticsearch.
