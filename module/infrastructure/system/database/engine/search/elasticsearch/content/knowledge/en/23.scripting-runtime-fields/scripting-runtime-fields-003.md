# Reading Doc Values, Handling Missing Values, and Data Types in Scripts

In Painless, how a field is read directly impacts both the correctness and cost of a script. For fields with doc values, a script can read per-document data via the `doc` variable. However, a document may lack a value for that field, the field may contain multiple values, or the returned data types may differ across keywords, numbers, and dates. Directly reading `doc['field'].value` without checking these cases easily causes runtime errors or produces wrong results.

This lesson belongs to the **Scripting and Computed Fields** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It explains how doc values store and expose data to scripts, distinguishes doc values from `_source` and `fielddata`, covers checking field mappings and missing values, handling multi-valued fields, casting numeric/date types, handling `null`, and applies these to runtime fields, script fields, queries, sorting, and aggregations. Examples use Painless, the REST API, Java API Client, and Spring Data Elasticsearch.

Core principle: **check whether the field is mapped, check whether the current document has a value, and only then read the value**. Never assume every document has the field, every field has only one value, or every value shares the same type.

## 1. What Are Doc Values?

Doc values are a column-oriented data structure built by Elasticsearch/Lucene when indexing fields that support doc values. This structure is optimized for reading a field's values across many documents, especially in aggregations, sorting, and scripts.

Example product document:

~~~json
{
  "product_id": "p-1001",
  "name": "Bàn phím cơ",
  "category": "keyboard",
  "price": 1250000,
  "discount_rate": 0.1,
  "active": true,
  "created_at": "2026-10-12T09:30:00Z"
}
~~~

When `category` is mapped as `keyword`, `price` as `long`, `discount_rate` as `double`, `active` as `boolean`, and `created_at` as `date`, Elasticsearch generally builds doc values for these fields. Painless can read:

~~~painless
String category = doc['category'].value;
long price = doc['price'].value;
double discountRate = doc['discount_rate'].value;
boolean active = doc['active'].value;
ZonedDateTime createdAt = doc['created_at'].value;
~~~

This is how fields are accessed for the current document in script contexts that provide the `doc` variable. Not every context provides the same variables; always check the script context of the API being used.

### 1.1. Doc values organize data by field

Imagine data arranged in rows:

| Document | category | price | active |
| --- | --- | ---: | --- |
| P1 | keyboard | 1.250.000 | true |
| P2 | mouse | 450.000 | true |
| P3 | monitor | 3.900.000 | false |

Doc values enable fast access to the `price` or `category` column across documents selected by a query. This is why they fit:

- Aggregations on `keyword` or numeric fields.
- Sorting by price, date, or other values.
- Scripts reading and computing on fields.
- Runtime fields needing to read indexed fields.

Doc values are stored on disk alongside segments and are optimized for columnar access. They are not a full JSON copy of the document.

### 1.2. Fields that typically have doc values

Many field types have doc values enabled by default:

| Field Type | Doc Values Usually Default | Notes |
| --- | --- | --- |
| `keyword` | Yes | Suitable for reading strings, terms aggregations, and sorting |
| `long`, `integer`, `short`, `byte` | Yes | Integer values |
| `float`, `half_float`, `scaled_float`, `double` | Yes | Floating-point values |
| `date`, `date_nanos` | Yes | Painless typically receives date values as `ZonedDateTime` |
| `boolean` | Yes | `true`/`false` values |
| `ip` | Yes | IP address type |
| `geo_point` | Yes | Has geo-specific APIs in some script contexts |
| `text` | No | Uses inverted index; `fielddata` is disabled by default |

This table is a guide for common fields; check the mapping and documentation for specific field types. Some fields can disable doc values via the `doc_values: false` mapping parameter; some special types have their own storage/access mechanisms.

### 1.3. Why doesn't text have doc values by default?

A `text` field is analyzed into tokens and optimized for full-text search. It does not have doc values by default to avoid memory/disk overhead for columnar operations that most text queries do not need.

Example mapping:

~~~json
{
  "properties": {
    "title": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

When you need to read or aggregate the exact title string, use `title.keyword`:

~~~painless
if (doc.containsKey('title.keyword') && doc['title.keyword'].size() != 0) {
    emit(doc['title.keyword'].value);
}
~~~

Do not try to access `doc['title']` as if a `text` field always had doc values. `fielddata` can be enabled on `text` in some cases, but fielddata is loaded into the JVM heap and can consume significant memory. For string sorting/aggregations, a `keyword` multi-field is usually the better choice.

## 2. How Do Doc Values, _source, and Fielddata Differ?

These three mechanisms have different purposes and costs:

| Mechanism | Contents | Best Suited For |
| --- | --- | --- |
| `doc_values` | Column-oriented indexed field values | Scripts, sorting, aggregations |
| `_source` | Original JSON document stored for retrieval or reprocessing | Document display, reindex, ingest, and some script contexts |
| `fielddata` | Heap-resident structure built from a text field's inverted index | Certain aggregations/sorting on `text` only when truly required |

### 2.1. Reading via doc values

~~~painless
if (doc['price'].size() != 0) {
    emit(doc['price'].value);
}
~~~

Advantages:

- Suitable for accessing indexed fields.
- Columnar reads, efficient for aggregations and sorting.
- Does not require decoding the entire JSON document for each field.

Limitations:

- Can only access mapped fields with appropriate doc values.
- Does not preserve the original order of values in an array.
- Some field types or contexts do not support this access pattern.
- Values are returned in the indexed data type, not necessarily preserving the source JSON representation.

### 2.2. Reading from _source

`_source` preserves the original JSON document content (unless source filtering, synthetic source, or another source mode is configured). It is useful when nested structures or fields without doc values are needed.

However, accessing source inside a script may require loading/decoding the document and is usually more expensive than doc values. How source is accessed and whether it is available depend on the script context, API, and index configuration; do not assume identical syntax or availability across all contexts.

If you only need `price`, read `doc['price']`. If you need an original JSON structure without doc values, consider processing in the application or using source in supporting contexts after measuring cost.

### 2.3. Fielddata for text

Fielddata enables certain term-based operations on `text` fields, but the data is loaded into the heap. On high-cardinality fields or large indices, fielddata can cause heap pressure and trigger circuit breakers.

Before enabling fielddata:

1. Check if a `keyword` multi-field exists.
2. Check whether you can add a multi-field mapping and reindex.
3. Evaluate cardinality and heap capacity.
4. Enable fielddata only if there is a clear use case and it has been benchmarked.

## 3. Safely Reading Doc Values

In Painless, the expression:

~~~painless
doc['price'].value
~~~

reads a value of the `price` field on the current document. If the document has no value for that field, accessing `.value` can throw an error. Always check the value count first.

### 3.1. Checking if a field is mapped

`doc.containsKey('field')` checks whether the field exists in the current index's mapping:

~~~painless
if (doc.containsKey('discount_rate')) {
    // Field exists in mapping; still need to check the current document.
}
~~~

This check is helpful when searching across an alias/data stream pointing to multiple indices where older indices do not yet have the new field.

### 3.2. Checking if the document has a value

`doc['field'].size()` returns the number of doc values for the field in the current document:

~~~painless
if (doc.containsKey('price') && doc['price'].size() > 0) {
    double price = doc['price'].value;
    emit(price);
}
~~~

The two checks have different meanings:

- `doc.containsKey`: the field is declared in the mapping.
- `doc['field'].size() > 0`: this document has at least one indexed value for the field.

If the field is absent from the mapping, `doc['field']` can fail. If the field is mapped but missing from the document, `.size()` is typically `0`.

### 3.3. Combining both checks

Safe pattern when running across multiple indices:

~~~painless
if (!doc.containsKey('discount_rate')) {
    return;
}

if (doc['discount_rate'].size() == 0) {
    return;
}

double rate = doc['discount_rate'].value;
emit(rate);
~~~

If all indices in an alias share a uniform mapping, checking `containsKey` may not be necessary. However, checking for values on each document remains important.

### 3.4. Using in a runtime field

A runtime field can skip documents missing data by not calling `emit`:

~~~http
POST /products/_search
Content-Type: application/json

{
  "size": 10,
  "runtime_mappings": {
    "price_with_tax": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; emit(doc['price'].value * params.tax);",
        "params": {
          "tax": 1.08
        }
      }
    }
  },
  "fields": [
    "price_with_tax"
  ]
}
~~~

In this example, documents missing `price` do not get a `price_with_tax` runtime value. Not calling `emit` means the field has no value on that document; it does not automatically produce `0`.

## 4. Missing Fields, Null, Empty Strings, and null_value

Do not lump all "no data" cases into a single concept.

| Value in JSON | Value Indexed? | Typical `doc['field'].size()` |
| --- | --- | ---: |
| Field omitted | No | 0 |
| `"field": null` | No, unless `null_value` is configured | 0 |
| `"field": []` | No elements | 0 |
| `"field": [null, null]` | No actual values | 0 |
| `"field": ""` on keyword | Empty string value indexed | 1 |
| `"field": "   "` on keyword | Whitespace string indexed | 1 |
| `"field": 0` | Numeric value 0 indexed | 1 |
| `"field": false` | Boolean false indexed | 1 |

In particular, do not use `value == null` as a substitute for missing checks when accessing doc values. The safe approach is checking `.size()` before reading `.value`.

### 4.1. null_value in mappings

A mapping can replace explicit `null` values with a configured value for field types supporting `null_value`:

~~~http
PUT /products-null-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "discount_rate": {
        "type": "double",
        "null_value": -1
      },
      "category": {
        "type": "keyword",
        "null_value": "__NULL_CATEGORY__"
      }
    }
  }
}
~~~

Index a document:

~~~http
POST /products-null-lab/_doc/1
Content-Type: application/json

{
  "discount_rate": null,
  "category": null
}
~~~

When reading doc values, a field with `null_value` will contain the indexed replacement value. The original value in `_source` remains `null`; `null_value` does not rewrite the source JSON.

### 4.2. Choosing sentinels carefully

If `-1` is used to represent missing values, but business logic permits `-1`, scripts cannot distinguish missing from real values. Similarly, `"__NULL_CATEGORY__"` could accidentally appear as valid data.

Rules:

- Pick a sentinel outside the domain of valid business values.
- Document the sentinel for every consumer.
- Do not mix sentinels with business defaults like `0` if `0` is a valid value.
- If clear distinction is needed, add a status field or preserve missingness separately instead of replacing it with a sentinel.

### 4.3. exists query and doc values

The `exists` query checks whether a field has an indexed value. It does not merely check if the JSON contains the key:

- `null` and empty arrays usually do not match `exists`.
- Empty strings may still match `exists`.
- `null_value` is indexed as a value and therefore can match `exists`.
- Fields excluded from indexing or lacking searchable values have mapping-dependent semantics.

To handle this in Painless, use `doc['field'].size()` in contexts with doc values; to filter documents before a script runs, consider an `exists` query.

## 5. Multi-Valued Fields and Value Ordering

Elasticsearch allows a field to contain multiple values of the same type:

~~~json
{
  "product_id": "p-2001",
  "tags": ["wireless", "audio", "sale"],
  "prices": [100, 120, 90]
}
~~~

Mapping:

~~~json
{
  "properties": {
    "tags": {
      "type": "keyword"
    },
    "prices": {
      "type": "long"
    }
  }
}
~~~

Reading a single value via `.value` does not mean it is the first element in the source JSON.

### 5.1. Doc values do not preserve original array order

Doc values are optimized per field and do not retain the original element order of a JSON array:

- Numeric doc values are sorted in numerical order.
- Keyword doc values are sorted in term order.
- For keywords using sorted-set doc values, duplicate values may be deduplicated.

Therefore, do not use `doc['prices'].value` to get "the first price the user entered," nor `doc['tags'].value` to get "the first tag in the JSON." If order carries business meaning, store an explicit `position` or data structure representing order.

### 5.2. Counting values

~~~painless
if (doc.containsKey('tags')) {
    int tagCount = doc['tags'].size();
    emit(tagCount);
}
~~~

This script emits the number of values only when the field is in the mapping. If the field is mapped but the document has no tags, `size()` is `0` and the script can still emit `0`. This differs from not emitting at all.

### 5.3. Iterating over all values

Example emitting a runtime value for each tag (multi-valued runtime field):

~~~painless
if (!doc.containsKey('tags')) return;

for (def tag : doc['tags']) {
    emit(tag);
}
~~~

A single document can emit multiple values. When querying the runtime field, these values behave as a multi-valued field.

### 5.4. Summing numeric values

~~~painless
if (!doc.containsKey('prices')) return;

double total = 0.0;
for (def price : doc['prices']) {
    total += ((Number) price).doubleValue();
}
emit(total);
~~~

Casting to `Number` and calling `doubleValue()` handles different numeric wrappers in a general example. If the mapping is fixed as `long`, you can use `long` to preserve exact integers within the `long` range.

### 5.5. Finding the maximum value

~~~painless
if (!doc.containsKey('prices') || doc['prices'].size() == 0) return;

long maximum = Long.MIN_VALUE;
for (def value : doc['prices']) {
    long current = ((Number) value).longValue();
    if (current > maximum) {
        maximum = current;
    }
}
emit(maximum);
~~~

Do not assume a field is single-valued just because most current documents have one value. Mappings do not restrict fields to scalars; new documents could supply arrays for the same field.

## 6. Painless Data Types Commonly Read from Doc Values

Doc values return data according to the mapped field type. Maintain proper types when reading, computing, and emitting.

| Mapping Type | Common Usage in Painless | Notes |
| --- | --- | --- |
| `keyword` | `String` | Indexed string value |
| `long`, `integer`, `short`, `byte` | Integer types | Choose an appropriate representation range |
| `float`, `half_float`, `scaled_float`, `double` | Floating-point types | Beware of floating-point precision loss |
| `boolean` | `boolean` | `false` is still a value |
| `date`, `date_nanos` | `ZonedDateTime` in Painless | Can be converted to epoch milliseconds |
| `ip`, `geo_point` | Specialized types | Use type-specific APIs in appropriate contexts |

### 6.1. Keyword

~~~painless
if (!doc.containsKey('category') || doc['category'].size() == 0) {
    return;
}

String category = doc['category'].value;
emit(category.toLowerCase());
~~~

This snippet fits a `keyword` runtime field. Lowercasing inside a script does not replace an analyzer when full-text search is needed.

### 6.2. Numeric

~~~painless
if (!doc.containsKey('price') || doc['price'].size() == 0) return;

long price = doc['price'].value;
emit(price);
~~~

When the mapping is `long`, keep the result as `long` if integer precision is needed. For monetary values, watch units and avoid converting to `double` if exact reconciliation is required.

### 6.3. Boolean

~~~painless
if (!doc.containsKey('active') || doc['active'].size() == 0) return;

boolean isActive = doc['active'].value;
emit(isActive);
~~~

Boolean `false` is still a valid value. Do not confuse `false` with missing: a field with value `false` still has `size()` equal to `1`.

### 6.4. Date

Date doc values are provided to Painless as a date-time object, typically `ZonedDateTime`:

~~~painless
if (!doc.containsKey('created_at') || doc['created_at'].size() == 0) return;

long createdAtMillis = doc['created_at'].value.toInstant().toEpochMilli();
emit(createdAtMillis);
~~~

If the runtime field is declared as `long`, epoch milliseconds is a suitable result. If the runtime field is declared as `date`, emit the timestamp in a format supported by runtime date fields.

### 6.5. IP and geo values

Some fields have specialized Java/Painless types. For instance, IPs may be represented as network addresses; `geo_point` has geo-specific APIs in appropriate script contexts. Do not cast every field type to `String` and assume the result works for range, sort, or metric aggregations.

For special types:

1. Check the actual mapping.
2. Read the Painless documentation for the exact field type and script context.
3. Prefer type-specific APIs rather than re-parsing strings.
4. Test boundary, missing, and multi-valued cases.

## 7. Numeric Casting and Arithmetic Handling

Scripts frequently combine fields of different types. Determine the result type before computing.

### 7.1. Casting to Number when input types vary

~~~painless
if (!doc.containsKey('quantity') || doc['quantity'].size() == 0) return;

Number rawQuantity = doc['quantity'].value;
long quantity = rawQuantity.longValue();
emit(quantity);
~~~

`Number` has methods such as `intValue()`, `longValue()`, `floatValue()`, and `doubleValue()`. Conversions may truncate decimals or overflow if the target type is too narrow.

### 7.2. Avoiding unintended integer division

If both operands are integers, division may yield an integer result. For example, 5 divided by 2 using integer arithmetic yields 2. For a floating-point ratio, cast one operand to `double`:

~~~painless
if (doc['sold'].size() == 0 || doc['stock'].size() == 0) return;

long sold = doc['sold'].value;
long stock = doc['stock'].value;

if (stock == 0) return;

double sellThrough = ((double) sold) / stock;
emit(sellThrough);
~~~

Documents with `stock` equal to 0 do not emit a ratio. If business logic wants to return 0 or a sentinel, define that explicitly instead of letting division cause an error.

### 7.3. Avoiding overflow

`long` integers have limits. Adding or multiplying large numbers can overflow. For calculations requiring a larger range or decimal precision, choose an appropriate storage strategy at ingest or compute in the application.

~~~painless
if (doc['unit_price'].size() == 0 || doc['quantity'].size() == 0) return;

long unitPrice = doc['unit_price'].value;
long quantity = doc['quantity'].value;

// Check business bounds before multiplying in real systems.
long lineTotal = unitPrice * quantity;
emit(lineTotal);
~~~

### 7.4. Calculating discounted price

~~~painless
if (doc['price'].size() == 0) return;

double price = doc['price'].value;
double discount = 0.0;

if (doc.containsKey('discount_rate') && doc['discount_rate'].size() > 0) {
    discount = doc['discount_rate'].value;
}

double finalPrice = price * (1.0 - discount);
emit(finalPrice);
~~~

This example uses a default discount of 0 when missing. If the field has a value outside the valid range—such as less than 0 or greater than 1—validate or apply explicit business rules.

### 7.5. Rounding

~~~painless
if (doc['price'].size() == 0) return;

double price = doc['price'].value;
long roundedPrice = Math.round(price);
emit(roundedPrice);
~~~

Currency rounding rules vary across systems. If decimal precision or specific accounting rules are required, consider computing in the application using a decimal type instead of relying on binary floating point.

## 8. Handling Dates in Scripts

Date fields can be read, compared, and converted to epoch time. Always check for missing values before reading.

### 8.1. Calculating milliseconds since a timestamp

~~~painless
if (doc['created_at'].size() == 0) return;

long created = doc['created_at'].value.toInstant().toEpochMilli();
long now = params.now_millis;

long ageMillis = now - created;
emit(ageMillis);
~~~

The request passes the reference timestamp via `params`:

~~~json
{
  "runtime_mappings": {
    "age_millis": {
      "type": "long",
      "script": {
        "source": "if (doc['created_at'].size() == 0) return; long created = doc['created_at'].value.toInstant().toEpochMilli(); emit(params.now_millis - created);",
        "params": {
          "now_millis": 1791800000000
        }
      }
    }
  },
  "fields": ["age_millis"]
}
~~~

Passing the current timestamp from the application makes the request deterministic and avoids scripts reading the system clock for every document. In production, standardize on UTC and consistent millisecond units.

### 8.2. Extracting year or month

~~~painless
if (doc['created_at'].size() == 0) return;

ZonedDateTime createdAt = doc['created_at'].value;
emit(createdAt.getYear());
~~~

If the runtime field is declared as `long`, the year value is an integer. For month, `getMonthValue()` returns 1 to 12. Consider timezones: the same instant can fall on a different day/month/year when viewed in another timezone.

### 8.3. Comparing dates

~~~painless
if (doc['expires_at'].size() == 0) return;

ZonedDateTime expiresAt = doc['expires_at'].value;
ZonedDateTime cutoff = ZonedDateTime.parse(params.cutoff);

emit(expiresAt.isAfter(cutoff));
~~~

This is a `boolean` runtime field. Pass `cutoff` in ISO-8601 format with an explicit timezone, such as `2026-12-31T23:59:59Z`.

## 9. Runtime Fields and Emitting the Right Type

A runtime field is computed at query time instead of pre-indexing calculated values. Runtime field scripts typically use `emit(value)` to output values for the current document.

### 9.1. Emit rules

- `keyword` runtime fields emit `String`.
- `long` runtime fields emit compatible integers.
- `double` runtime fields emit floating-point numbers.
- `boolean` runtime fields emit `true`/`false`.
- `date` runtime fields emit date values in a supported form, typically epoch milliseconds or a suitable date-time representation.
- A document can call `emit` multiple times to produce a multi-valued field.
- Never emit `null`; when data is missing, `return` without calling `emit`.

If a script emits a type incompatible with the runtime field mapping, the query can fail at execution time.

### 9.2. Runtime keyword from two fields

~~~http
POST /customers/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "full_name": {
      "type": "keyword",
      "script": {
        "source": "if (doc['first_name'].size() == 0 || doc['last_name'].size() == 0) return; emit(doc['first_name'].value + ' ' + doc['last_name'].value);"
      }
    }
  },
  "fields": ["full_name"]
}
~~~

In environments with multiple indices having inconsistent mappings, add `doc.containsKey` for both fields before accessing them.

### 9.3. Runtime field with an intentional default

If business rules define a missing discount as zero discount:

~~~json
{
  "runtime_mappings": {
    "final_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
      }
    }
  }
}
~~~

This example assumes `discount_rate` exists in the mapping. If the query runs across an alias containing an index without that field, check the mapping with `doc.containsKey` before reading.

### 9.4. Emitting multiple values

~~~painless
if (!doc.containsKey('tags')) return;

for (def tag : doc['tags']) {
    if (tag != null) {
        emit(tag);
    }
}
~~~

In doc values, `null` does not normally appear as an iterable element; the `tag != null` check is defensive for general scripts and does not replace understanding mapping semantics.

## 10. Script Fields, Script Query, Script Sort, and Runtime Fields

Different scripting mechanisms may read the same doc values, yet differ in purpose and how results are returned:

| Mechanism | Purpose | Can filter/sort/aggregate like a field? |
| --- | --- | --- |
| `script_fields` | Add computed values to each returned hit | Not a queryable field reusable in the same search like a runtime field |
| Runtime field | Define a computed field in a request or mapping | Can query, sort, aggregate, and return via `fields` |
| Script query | Check a condition via script | Only decides whether a document matches |
| Script sort | Compute a sort key for each document | Only used as a sort key |
| `script_score` | Compute or adjust relevance score | Used to rank results |

### 10.1. Script fields

~~~http
POST /products/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "script_fields": {
    "final_price": {
      "script": {
        "source": "if (doc['price'].size() == 0) return null; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; return doc['price'].value * (1.0 - discount);"
      }
    }
  }
}
~~~

Script fields are computed for returned hits. In this script context, the script returns its result with `return`; do not use `emit` like in a runtime field. Source access and available variables depend on the context, so never copy scripts verbatim across contexts without checking.

### 10.2. Script query

~~~json
{
  "query": {
    "script": {
      "script": {
        "source": "doc['price'].size() > 0 && doc['price'].value >= params.minimum",
        "params": {
          "minimum": 1000000
        }
      }
    }
  }
}
~~~

A script query returns a `true`/`false` condition. It can be more expensive than index-optimized `term`/`range` queries; if a condition can be expressed using standard Query DSL, prefer that query.

### 10.3. Script sort

~~~json
{
  "sort": [
    {
      "_script": {
        "type": "number",
        "order": "asc",
        "script": {
          "source": "if (doc['price'].size() == 0) return Double.MAX_VALUE; return doc['price'].value;",
          "params": {}
        }
      }
    }
  ]
}
~~~

Here, documents missing a price are placed last using a very large sort key. Choose a sort sentinel suited to the data domain and sort direction; for `desc`, handling differs.

### 10.4. Choosing the right mechanism

- Only need to display a computed value in hits: consider `script_fields`.
- Need to filter, sort, aggregate, or query a computed field: use a runtime field.
- Need a special condition difficult to express in DSL: consider a script query after measuring.
- Need to compute relevance scores: use `script_score` and keep the script concise.
- Computed value is used frequently on large data: consider materializing at ingest to avoid repeated calculations.

## 11. Using Runtime Fields in Queries and Aggregations

Runtime fields are not just for returning values in the response. Once declared, the field can be used in Query DSL, sorting, and aggregations like a computed field.

### 11.1. Computing price with tax and aggregating

~~~http
POST /products/_search
Content-Type: application/json

{
  "size": 0,
  "runtime_mappings": {
    "price_with_tax": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; emit(doc['price'].value * params.tax_rate);",
        "params": {
          "tax_rate": 1.08
        }
      }
    }
  },
  "aggs": {
    "average_price_with_tax": {
      "avg": {
        "field": "price_with_tax"
      }
    }
  }
}
~~~

The aggregation calculates only over documents with an emitted runtime value. Documents missing `price` are not automatically treated as having price `0`.

### 11.2. Filtering with a runtime field

~~~http
POST /products/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "price_with_tax": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; emit(doc['price'].value * params.tax_rate);",
        "params": {
          "tax_rate": 1.08
        }
      }
    }
  },
  "query": {
    "range": {
      "price_with_tax": {
        "gte": 1000000
      }
    }
  },
  "fields": ["price_with_tax"]
}
~~~

A range query on a runtime field can be more costly than a range query on an indexed numeric field because the script must compute values during search. If this condition is used frequently on a large dataset, consider storing the post-tax price at ingest.

### 11.3. Declaring a runtime field in the mapping

A runtime field can be declared in the index mapping instead of repeating it in every search request:

~~~http
PUT /products-runtime-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "price": {
        "type": "long"
      },
      "discount_rate": {
        "type": "double"
      }
    },
    "runtime": {
      "final_price": {
        "type": "double",
        "script": {
          "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
        }
      }
    }
  }
}
~~~

A runtime field in the mapping can be reused across search requests on that index. Modifying the runtime field script does not require reindexing original data, though every query using the field still pays script execution cost.

### 11.4. Parameterizing scripts

Prefer passing variables via `params`:

~~~json
{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 1.08
    }
  }
}
~~~

Do not concatenate strings to build a new source for each request. Keeping the source stable and passing varying data via `params` leverages the script compilation cache while reducing the risk of unintended script sources from user input.

## 12. doc_values Configuration and Mapping Constraints

Many fields have doc values by default, though mappings can disable them:

~~~json
{
  "mappings": {
    "properties": {
      "event_code": {
        "type": "keyword",
        "doc_values": false
      },
      "price": {
        "type": "long",
        "doc_values": true
      }
    }
  }
}
~~~

When `doc_values` is disabled:

- The field remains searchable through its type-appropriate index structure.
- You cannot assume `doc['event_code']` can be used in scripts like a `keyword` field with doc values.
- Sorting and aggregations on that field may not be supported normally.
- Doc values cannot be re-enabled on an existing field with a simple mapping change; creating a new index and reindexing is typically required.

Therefore, disable doc values only when you thoroughly understand the workload. For fields used in scripts, sorting, or aggregations, keeping doc values is the standard choice.

### 12.1. Inspecting mappings

~~~http
GET /products/_mapping
~~~

Read types, multi-fields, `doc_values`, `fielddata`, and `runtime` fields. Do not infer mappings solely from data types in the source JSON.

### 12.2. Aliases pointing to multiple indices

An alias can point to indices created at different times. For example, an older index lacks `discount_rate`, while a newer index has it. When running the same script across the alias:

~~~painless
if (!doc.containsKey('discount_rate')) {
    return;
}
if (doc['discount_rate'].size() == 0) {
    return;
}
emit(doc['discount_rate'].value);
~~~

This protects against the field not yet existing in an index's mapping. However, if the field exists with different types across indices (for instance, `keyword` in the old index and `double` in the new index), checking `containsKey` alone will not resolve the type conflict. Standardize mappings or split aliases/queries by compatible index groups.

## 13. Hands-On: Handling Missing and Multi-Valued Fields in a Catalog

This lab creates a product index with prices, discounts, tags, and creation dates. The goal is creating a `final_price` runtime field, handling documents with missing data, and comparing reading a single value versus iterating over multiple values.

### Step 1. Create index and mapping

~~~http
PUT /products-script-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "long" },
      "discount_rate": { "type": "double" },
      "active": { "type": "boolean" },
      "tags": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

### Step 2. Index data with present and missing fields

~~~http
POST /products-script-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"product_id":"p-1","name":"Mechanical Keyboard","price":1250000,"discount_rate":0.1,"active":true,"tags":["keyboard","wireless","sale"],"created_at":"2026-10-12T09:30:00Z"}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","name":"Office Mouse","price":450000,"active":true,"tags":["mouse","wireless"],"created_at":"2026-10-15T10:00:00Z"}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","name":"Studio Monitor","price":3900000,"discount_rate":0.05,"active":false,"tags":[],"created_at":"2026-09-20T08:00:00Z"}
{"index":{"_id":"p-4"}}
{"product_id":"p-4","name":"USB Hub","discount_rate":null,"active":true,"tags":["usb","accessory"],"created_at":"2026-11-01T12:00:00Z"}
~~~

P2 lacks `discount_rate`; P3 has an empty `tags` array; P4 lacks `price` and has `discount_rate: null`. These cases test missing semantics.

### Step 3. Inspect mapping and check existence

~~~http
GET /products-script-lab/_mapping
~~~

Then:

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "query": {
    "exists": {
      "field": "discount_rate"
    }
  },
  "fields": [
    "discount_rate"
  ],
  "_source": false
}
~~~

Compare the hits against the source data. P2 and P4 have no indexed `discount_rate` value; P4 explicitly sent `null`, but `null` does not generate a doc value by itself.

### Step 4. Create the final_price runtime field

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "final_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
      }
    }
  },
  "query": {
    "match_all": {}
  },
  "fields": ["final_price"],
  "_source": ["product_id", "name", "price", "discount_rate"]
}
~~~

Expected results:

- P1: `1,125,000`.
- P2: `450,000` because a missing discount defaults to `0` by convention.
- P3: `3,705,000`.
- P4: no `final_price` because `price` is missing.

This is a lab convention; other systems may skip missing discounts instead of defaulting to `0`.

### Step 5. Count tags and create a tag count runtime field

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "tag_count": {
      "type": "long",
      "script": {
        "source": "if (!doc.containsKey('tags')) return; emit(doc['tags'].size());"
      }
    }
  },
  "query": {
    "match_all": {}
  },
  "fields": ["tag_count"]
}
~~~

Results:

- P1 has 3 tags.
- P2 has 2 tags.
- P3 has 0 tags.
- P4 has 2 tags.

P3 illustrates the difference between a mapped field with an empty array and a completely unmapped field: both have `size()` equal to `0`, yet the script can still emit `0`.

### Step 6. Emit each tag

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "tag_value": {
      "type": "keyword",
      "script": {
        "source": "if (!doc.containsKey('tags')) return; for (def tag : doc['tags']) { emit(tag); }"
      }
    }
  },
  "query": {
    "term": {
      "product_id": "p-1"
    }
  },
  "fields": ["tag_value"]
}
~~~

P1 returns multiple `tag_value` entries. The order of values read from doc values does not necessarily match the array order in `_source`.

### Step 7. Calculate average using a runtime field

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "size": 0,
  "runtime_mappings": {
    "final_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
      }
    }
  },
  "aggs": {
    "average_final_price": {
      "avg": {
        "field": "final_price"
      }
    }
  }
}
~~~

Only the three documents with `price` participate in the metric. Calculate manually to verify the result and explain why P4 is excluded.

### Step 8. Test null_value sentinel on a separate index

Create a new index with mapping `discount_rate.null_value = -1`, index a document with `discount: null`, and read `doc['discount_rate']`. Verify the script sees the indexed sentinel while `_source` retains `null`. Do not alter the current lab index mapping; `null_value` must be decided before indexing data.

## 14. Java API Client and Spring Data Elasticsearch Integration

The Java API Client represents Painless scripts via `Script` and `InlineScript`. Runtime fields are configured in search requests using the runtime mapping API of the client version.

Example creating a parameterized script for a script query:

~~~java
import co.elastic.clients.elasticsearch._types.Script;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.json.JsonData;

Script script = Script.of(s -> s.inline(i -> i
    .source("doc['price'].size() > 0 && doc['price'].value >= params.minimum")
    .params("minimum", JsonData.of(1_000_000))
));

Query expensiveProducts = Query.of(q -> q.script(sc -> sc
    .script(script)
));
~~~

This is an example for a script query. For runtime fields, create a `RuntimeField` with `type` and `Script`, then attach it to `SearchRequest.runtimeMappings(...)`; enum names, packages, and overloads may vary by Java API Client version. Keep the Painless source tested via REST unchanged to avoid semantic differences when translating to builders.

Spring Data Elasticsearch provides `NativeQuery` and `ElasticsearchOperations` for running complex Query DSL. Runtime fields and script aggregations should be expressed using the API of your Spring Data version; when the abstraction does not fully cover a construct, you can invoke the Java API Client inside a repository adapter.

Illustrative example with `NativeQuery` for a script query:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.script(sc -> sc.script(s -> s
        .inline(i -> i
            .source("doc['price'].size() > 0 && doc['price'].value >= params.minimum")
            .params("minimum", JsonData.of(1_000_000))
        )
    )))
    .withMaxResults(20)
    .build();

SearchHits<Product> hits =
    operations.search(query, Product.class);
~~~

This is an illustrative skeleton; imports, builders, and overloads depend on versions. Verify compilation against project dependencies. For runtime fields, declare the runtime mapping alongside the search request, and do not confuse it with `script_fields`.

## 15. Performance, Caching, and Script Safety

Scripts can execute on many documents in every search. Even a short expression can become expensive if a query matches millions of documents or the script is used in sorting/aggregations.

### 15.1. Prefer Query DSL whenever possible

If the condition is `price >= 1000000`, use a `range` query instead of a script query. Query DSL leverages index structures and specialized optimizations.

Use scripts only when logic cannot be cleanly expressed with standard queries or when a runtime field is genuinely necessary.

### 15.2. Use doc values and narrow the document set

- Add `term`/`range`/`filter` queries to reduce documents before scripts execute.
- Read the exact fields needed via doc values.
- Avoid scanning `_source` if only a few scalar fields are required.
- Avoid looping over very large arrays in every document.
- Limit hit count when using `script_fields`.
- Avoid creating multiple complex runtime fields in the same request unless necessary.

### 15.3. Use params to reuse compiled scripts

Stable script sources can be cached after compilation. Pass varying values through `params` instead of concatenating a new source for each request.

If script sources change constantly, the script compilation cache can churn and cause compilation pressure. Monitor script compilation rates and cache evictions in cluster metrics.

### 15.4. Runtime fields vs. index-time fields

| Criterion | Runtime Field | Index-Time Field |
| --- | --- | --- |
| Logic changes | Can change script without reindexing original data | Often requires updating pipeline/application and reindexing old data |
| Write cost | Lower for computed values | Additional processing and storage at index time |
| Read cost | Computed at query time | Reads pre-indexed values |
| Query/sort/aggregation | Usable, but costs more CPU | Usually faster |
| Best suited for | Rarely used, exploratory, or frequently changing logic | Stable, frequently used logic on large datasets |

### 15.5. Restricting and securing scripts

- Allow only application-controlled script sources.
- Never concatenate user input directly into Painless source.
- Pass inputs via `params` and validate types/ranges.
- Bound document set sizes and loop counts.
- Respect cluster script contexts and sandbox/allowlists.
- Monitor timeouts, circuit breakers, CPU, and search latency.
- Do not grant cluster admin permissions just for an application to run search scripts.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading `.value` without checking missing | Script can fail on documents lacking the field | Check `.size()` first |
| Checking only `containsKey` | Field is mapped, but document has no value | Combine `containsKey` and `.size()` |
| Using `doc` on a `text` field like a `keyword` | `text` fields usually lack doc values | Use a `keyword` multi-field |
| Enabling `fielddata` on `text` without measuring | Increases heap usage and circuit breaker risk | Prefer a `keyword` field |
| Confusing `null` with empty string | Incorrect missing condition | Understand index semantics and check `size` |
| Confusing `false` or `0` with missing | Drops valid values | Use `.size()` instead of truthy checks |
| Assuming `.value` is the first JSON array element | Reads wrong data due to doc values sorting | Iterate values or store position |
| Assuming a field is always single-valued | Misses values or computes wrong result | Check `.size()` and iterate when needed |
| Dividing two integers for a ratio | Truncates fractional part | Cast one operand to `double` |
| Casting `long` to `int` or `double` carelessly | Overflow or precision loss | Choose target type matching data range |
| Emitting wrong runtime field type | Query fails at execution time | Match emitted type to runtime mapping |
| Using `return` instead of `emit` in runtime field | Produces no runtime value | Use `emit` or `return` when skipping document |
| Using `emit` in `script_fields` | Wrong script context | Script fields return via `return` |
| Assuming `_source` is always available | Script fails or runs slow | Check context and prefer doc values |
| Using script query instead of `range`/`term` | Costs more CPU than index-optimized queries | Prefer Query DSL |
| Changing source string on every request | Poor compilation cache efficiency | Use `params` |
| Disabling `doc_values` then reading via `doc` | Cannot access as expected | Design mapping properly or reindex |
| Alias with differing mappings across indices | Script fails from missing field or type conflict | Standardize mappings, check `containsKey` |

## 17. Safe Script Authoring Checklist

Before deploying a script:

- [ ] Verified actual field mappings and data types.
- [ ] Confirmed fields have doc values in the target context.
- [ ] Checked field mapping with `doc.containsKey` when aliases span differing mappings.
- [ ] Checked missing values with `doc['field'].size()`.
- [ ] Distinguished missing, `null`, empty string, `0`, and `false`.
- [ ] Decided whether to skip the document or apply a default/sentinel.
- [ ] Checked for multi-valued fields and avoided relying on `_source` ordering.
- [ ] Used appropriate numeric types and checked for division by zero / overflow.
- [ ] Handled timezones and date units consistently.
- [ ] Runtime field emits the right type and never emits `null`.
- [ ] Selected the right script context: runtime, `script_fields`, query, or sort.
- [ ] Used `params` instead of dynamic source concatenation.
- [ ] Preferred Query DSL when conditions can be expressed with standard queries.
- [ ] Benchmarked on document counts and cardinalities close to production.
- [ ] Considered materializing the field if the logic is used frequently.

## 18. Self-Check Exercises

1. What kind of structure are doc values, and why are they suitable for aggregations, sorting, and scripts?
2. Distinguish between doc values, `_source`, and `fielddata`.
3. Why don't `text` fields have doc values by default?
4. What different things do `doc.containsKey('field')` and `doc['field'].size()` check?
5. Distinguish between an omitted field, `null`, an empty array, an empty string, the number `0`, and boolean `false`.
6. How does `null_value` change indexed data, and does it alter `_source`?
7. Why is `.value` not guaranteed to return the first element of a JSON array?
8. How do you iterate over all values of a multi-valued field?
9. Why might 5 divided by 2 not give a ratio of 2.5 in a script?
10. In what form are date doc values read, and how are they converted to epoch milliseconds?
11. What is the difference between `emit` in runtime fields and `return` in `script_fields`?
12. When should you use a runtime field, script query, script sort, or `script_fields`?
13. Why should parameters be passed via `params`?
14. When should a field be computed at ingest rather than at runtime?
15. Design a script to produce `final_price` handling missing `price` and missing `discount`, then aggregate the average price.

## 19. Summary

Doc values provide columnar field access suited for Painless, sorting, and aggregations. `_source` holds the original JSON document; `fielddata` is a heap structure for certain operations on `text` and can consume substantial memory. Prefer doc values for indexed fields and avoid enabling `fielddata` when a `keyword` multi-field satisfies the requirement.

Before reading a value, distinguish between **a field existing in the mapping** and **the current document having a value**: use `doc.containsKey` when mappings vary across indices and `doc['field'].size()` for missing values on documents. `null` and empty arrays typically do not produce doc values; empty strings, `0`, and `false` are valid values. `null_value` can replace explicit `null` with an indexed sentinel without modifying `_source`.

For multi-valued fields, doc values do not preserve original array ordering; iterate over all values or store `position` if order matters. Maintain proper numeric and date types, guard against division by zero/overflow, emit matching types in runtime fields, and use `return` in script contexts that return results directly. Finally, use `params`, narrow document sets, and prefer Query DSL or index-time fields whenever possible to keep scripts safe and efficient.

### References

- [Elasticsearch – Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Elasticsearch – Painless scripting language](https://www.elastic.co/docs/reference/scripting-languages/painless/painless)
- [Elasticsearch – Accessing document fields and doc values](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-field-context)
- [Elasticsearch – Runtime fields](https://www.elastic.co/docs/manage-data/data-store/mapping/runtime-fields)
- [Elasticsearch – Script fields](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields)
- [Elasticsearch – Fielddata](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/fielddata)
- [Elasticsearch – Null value mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/null-value)
- [Elasticsearch Java API Client – Scripts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/queries)
- [Spring Data Elasticsearch – NativeQuery](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
