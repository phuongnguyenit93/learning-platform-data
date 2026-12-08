# Text, TAG, NUMERIC, and GEO Fields in Redis Search

Redis is not limited to **key-based** access. When **Redis Search / Redis Query Engine** is available, applications can define an **index** over Hash or JSON attributes and search by keywords, category filters, numeric ranges, and geographic distances. Four core field types in a search schema are **`TEXT`, `TAG`, `NUMERIC`, and `GEO`**. They differ in data analysis, query semantics, and operational cost.

Within the **Search and Vector** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, this lesson explains how to select the right field type and combine them with `FT.CREATE`, `FT.SEARCH`, and `FT.INFO` in Redis. The concepts are placed in the context of key design, memory, TTL, Redis Cluster, Java clients, caching, and performance. **`VECTOR` fields** for embeddings/nearest-neighbor search are a related topic but **do not replace** the four field types covered here.

**Learning objectives:** after this lesson, you will be able to:

1. Create an index and distinguish native Hash/JSON data types from **search schema** field types.
2. Choose `TEXT` for word/phrase search, `TAG` for label matching, `NUMERIC` for range filtering, and `GEO` for radius filtering.
3. Write and verify `FT.SEARCH` queries combining multiple conditions, result limits, and sorting.
4. Understand tokenization, syntax escaping, value units, coordinate order, missing data, and access permissions.
5. Recognize indexing overhead, data updates, low-selectivity queries, and production limitations of Redis Search.
6. Integrate search commands safely into Java and test them against an isolated Redis instance.

## 1. Distinguishing Core Redis, Source Data, and Search Indexes

A Hash key may hold fields `title`, `category`, `price`, and `location`. Using core Redis alone, we read fields with `HGET`/`HMGET`; Redis **does not automatically know** how to find all products with `price` between 500,000 and 1,000,000.

When Search is enabled, the application can define a schema:

```text
Redis Hash key: lab:search:product:1001
  title      = "Ban phim co"
  category   = "keyboard,gaming"
  price      = "1250000"
  location   = "106.7009,10.7769"

Search index: idx:lab:products
  title      -> TEXT
  category   -> TAG
  price      -> NUMERIC
  location   -> GEO
```

`FT.SEARCH` uses the index to locate matching documents without the application manually scanning every Redis key.

### 1.1. Is Search Available on Every Redis Server?

Not all older Redis installations support `FT.CREATE`/`FT.SEARCH`. Historically these commands came from **RediSearch** (often distributed via Redis Stack or corresponding modules); on newer Redis branches with integrated Redis Query Engine, specific capabilities still depend on distribution and configuration.

Before practicing, verify on a server **with Search enabled**:

```redis
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
```

If the server reports `unknown command` for `FT.CREATE`, **it cannot be fixed by calling `HSET` differently**; you need a Redis environment with Search capabilities. Syntax and certain options may vary across versions, so examples should be verified against the deployed version.

### 1.2. Field Type Does Not Equal Redis Key Type

| Component | Example | Meaning |
| --- | --- | --- |
| Redis key | `lab:search:product:1001` | Identifies a document |
| Source data type | `HASH` or `JSON` | Where original attributes live |
| Index | `idx:lab:products` | Structure serving queries over rule-matching documents |
| `TEXT` field | `title` | Analyzed into words/tokens for search |
| `TAG` field | `category` | Categories or labels for filtering |
| `NUMERIC` field | `price` | Numbers for range filtering |
| `GEO` field | `location` | Point coordinates for proximity filtering |

`TYPE lab:search:product:1001` still returns `hash`, not `text`/`tag`/`numeric`/`geo`. The four names above are **field types declared in the Search schema**.

## 2. Preparing a Consistent Test Dataset

Examples throughout use a fictional product catalog. Values are solely for learning queries and do not represent real business prices or locations.

| ID | Title | Category (TAG) | Price (VND) | Stock | Location |
| --- | --- | --- | ---: | ---: | --- |
| 1001 | Ban phim co | keyboard, gaming | 1,250,000 | 15 | 106.7009,10.7769 |
| 1002 | Ban phim van phong | keyboard, office | 650,000 | 20 | 106.7050,10.7800 |
| 1003 | Chuot gaming | mouse, gaming | 890,000 | 30 | 106.6900,10.7700 |
| 1004 | Tai nghe Bluetooth | audio, wireless | 1,490,000 | 8 | 106.7200,10.7950 |

In the examples, currency is stored as **integer VND** without thousands separators. Coordinates are always in **longitude,latitude** order.

### 2.1. Creating the Hash Index

Run the commands below in a `redis-cli` session connected to a Search-enabled Redis instance. Create the index **before** adding the dataset so newly written documents are visibly indexed. If a colliding index name exists, choose another lab index name or clean up only the lab resources you created.

```redis
FT.CREATE idx:lab:products ON HASH PREFIX 1 "lab:search:product:" SCHEMA title TEXT WEIGHT 2.0 SORTABLE description TEXT category TAG SEPARATOR "," brand TAG SEPARATOR "," price NUMERIC SORTABLE stock NUMERIC location GEO
```

Meaning of parts:

- `idx:lab:products`: the **index** name, not a product Hash name.
- `ON HASH`: the index reads data from Redis Hash keys.
- `PREFIX 1 "lab:search:product:"`: evaluates keys matching this prefix.
- `SCHEMA`: describes which fields to index and how each field is processed.
- `title TEXT WEIGHT 2.0`: uses `title` for full-text search with higher weight than default in relevance scoring.
- `category TAG SEPARATOR ","`: splits labels from a comma-separated string on the Hash.
- `price NUMERIC SORTABLE`: filters price ranges and allows using this field in `SORTBY`.
- `location GEO`: interprets coordinate strings in longitude-latitude format.

**Note:** Redis does not automatically index Hashes outside the prefix. Keys outside `lab:search:product:` may still exist yet **cannot be found by this index**.

### 2.2. Adding Four Source Documents

```redis
HSET lab:search:product:1001 title "Ban phim co" description "Ban phim gaming co hoc" category "keyboard,gaming" brand "Nexa" price 1250000 stock 15 location "106.7009,10.7769"
HSET lab:search:product:1002 title "Ban phim van phong" description "Ban phim lam viec em" category "keyboard,office" brand "Nexa" price 650000 stock 20 location "106.7050,10.7800"
HSET lab:search:product:1003 title "Chuot gaming" description "Chuot cho game thu" category "mouse,gaming" brand "Lumo" price 890000 stock 30 location "106.6900,10.7700"
HSET lab:search:product:1004 title "Tai nghe Bluetooth" description "Tai nghe khong day" category "audio,wireless" brand "Lumo" price 1490000 stock 8 location "106.7200,10.7950"
```

Read raw data with:

```redis
HGETALL lab:search:product:1001
TYPE lab:search:product:1001
FT.INFO idx:lab:products
FT.SEARCH idx:lab:products "*" LIMIT 0 10
```

`FT.SEARCH ... "*"` queries **all documents recognized by the index**, handy on a small lab set but potentially heavy on a large index. If an index was just created over pre-existing data, initial index construction may take time; inspect index info and recheck rather than immediately concluding data is lost.

## 3. TEXT: Full-Text Search Fields

`TEXT` suits titles, descriptions, and content searched by **keywords, multiple words, phrases, or full-text queries**. The search engine typically breaks text into tokens and may apply normalization, stemming, or stopwords depending on language, configuration, and version.

Schema declaration example:

```text
title TEXT WEIGHT 2.0 SORTABLE
description TEXT
```

### 3.1. Searching by Token and Specific Field

```redis
FT.SEARCH idx:lab:products "gaming"
FT.SEARCH idx:lab:products "@title:phim"
FT.SEARCH idx:lab:products "@description:game"
```

Purpose:

- `"gaming"`: searches across indexed `TEXT` fields without naming a specific field.
- `@title:phim`: searches for the token only in the `title` field.
- `@description:game`: searches only in `description`.

Actual results can be affected by tokenizers, stemming, and language. In particular, Vietnamese separates syllables with spaces; **do not assume a Search configuration tuned for English correctly segments Vietnamese words**. Test a sample dataset with accents, without accents, compound words, and abbreviations to select appropriate analyzers and input normalization.

### 3.2. Multiple Words, Phrases, and Relevance

```redis
FT.SEARCH idx:lab:products "ban phim"
FT.SEARCH idx:lab:products "@title:(ban phim)"
FT.SEARCH idx:lab:products '@title:"ban phim"'
```

These expressions have different meanings:

- `ban phim`: searches for both terms under default full-text query semantics.
- `@title:(ban phim)`: constrains the group of keywords to the `title` field.
- `@title:"ban phim"`: searches for an exact **phrase** in `title`, sensitive to token positional adjacency.

Do not rely on default return order to assume the first product always has the lowest price. Relevance ranking uses Search's scoring mechanism; if the business requires sorting by price, use `SORTBY price` on a field marked `SORTABLE`.

### 3.3. Stemming, Stopwords, and NOSTEM

When creating a schema, you can declare:

```text
title TEXT NOSTEM
```

`NOSTEM` disables stemming for the field, useful for technical codes or proper names whose word forms should not be expanded. However, it **does not turn TEXT into exact equality**. Matching SKUs, statuses, or exact labels is generally better served by `TAG`.

Some languages have dedicated stemming/stopword handling; actual support and behavior must be checked against your Redis Search version. For Vietnamese data, test directly before committing to multilingual search quality.

### 3.4. TEXT Does Not Fit Every Condition

For instance, a `status` field taking only `active`/`inactive`, or a `sku` that must match `KB-1001` exactly. With TEXT, the tokenizer may split on hyphens, producing results inconsistent with **whole-string equality**. When filtering discrete values, use TAG or direct key lookups.

## 4. TAG: Labels, Categories, and Discrete Values

`TAG` is designed for filtering values such as:

- Product categories (`keyboard`, `mouse`, `audio`).
- Feature labels (`gaming`, `wireless`).
- Statuses (`published`, `draft`).
- Country codes, region codes, tenants, or SKUs needing value matching.

Unlike `TEXT`, TAG does not apply natural-language stemming. TAG values are typically normalized for **label-based** filtering rather than treating each word in a description as a keyword.

### 4.1. Declaring TAG and Separators on Hash

In the lab schema:

```text
category TAG SEPARATOR ","
brand TAG SEPARATOR ","
```

Source example:

```text
category = "keyboard,gaming"
```

Redis Search interprets this as two tags `keyboard` and `gaming` per the declared separator. For Hashes, TAG fields commonly use **commas** to hold multiple tags; explicitly specifying `SEPARATOR ","` makes the schema readable.

**Do not assume JSON TAG splitting rules match Hash.** With JSON data, you can declare a JSONPath targeting array elements and map each element as a tag; check JSONPath indexing behavior and supported versions.

### 4.2. Querying TAG with Curly Braces

```redis
FT.SEARCH idx:lab:products "@category:{keyboard}"
FT.SEARCH idx:lab:products "@category:{gaming}"
FT.SEARCH idx:lab:products "@category:{keyboard|mouse}"
FT.SEARCH idx:lab:products "@brand:{Nexa}"
```

In the dataset:

- `@category:{keyboard}` matches products 1001 and 1002.
- `@category:{gaming}` matches 1001 and 1003.
- `@category:{keyboard|mouse}` matches documents containing **either label**.
- `@brand:{Nexa}` matches 1001 and 1002.

Normally TAG is **case-insensitive** under default settings; schemas may support `CASESENSITIVE` when needed. Do not assume Unicode normalization, Vietnamese diacritics, or whitespace handling behave identically across all versions.

### 4.3. Escaping Special Characters and Multi-Word Tags

Characters such as spaces, `-`, `|`, `{`, `}`, or slashes can carry syntactic meaning in queries. When a tag contains multiple words, such as `smart home`, the query must escape properly per dialect and parser:

```text
@category:{smart\ home}
```

In the example above, the `\` before the space is **part of the query string sent to Redis**, not a character used to split key names.

Practical principles:

1. Normalize tags at write time (e.g., codes like `smart_home` or enum-backed categories).
2. Use tested client query-escaping helpers; never concatenate raw user data directly into `@field:{...}`.
3. Allow only field names in an **allowlist**; do not accept arbitrary external query fragments unless intentionally exposing advanced search.
4. Check the active Search dialect because multi-word tags and special-character escaping rules can differ.

### 4.4. TAG Is Not a Redis Set

In the example, `category` is **a Hash field** indexed as TAG. It does **not** turn `lab:search:product:1001` into a Redis Set:

```redis
TYPE lab:search:product:1001
HGET lab:search:product:1001 category
```

`TYPE` remains `hash`. To add or remove tags in a Hash, the application updates the corresponding field via `HSET`, and Search updates the index according to the running version's mechanism. This differs from `SADD`/`SREM` on a standalone Redis Set key.

## 5. NUMERIC: Numeric Values and Range Queries

`NUMERIC` suits prices, scores, stock levels, quantities, ages (where data processing complies with regulations), or numerically represented timestamps. Search indexes values as **numbers**, not string lexicographical order.

In the lab schema:

```text
price NUMERIC SORTABLE
stock NUMERIC
```

In the Hash, source data may be written as character string `"1250000"`, while the `NUMERIC` schema dictates how Search indexes it.

### 5.1. Inclusive Range Filtering

Common syntax:

```text
@field:[min max]
```

```redis
FT.SEARCH idx:lab:products "@price:[500000 1000000]"
FT.SEARCH idx:lab:products "@stock:[10 30]"
FT.SEARCH idx:lab:products "@price:[1000000 +inf]"
FT.SEARCH idx:lab:products "@price:[-inf 700000]"
```

With the lab dataset:

- Price 500,000–1,000,000 VND: products 1002 (650,000) and 1003 (890,000).
- Stock 10–30: products 1001, 1002, 1003.
- Price 1,000,000 and above: products 1001 and 1004.
- Price at most 700,000: product 1002.

Default numeric range bounds are **inclusive**. `-inf` and `+inf` are infinity bounds in query syntax, **not actual prices stored inside Hashes**.

### 5.2. Strict Greater-Than / Less-Than Conditions

Redis Search supports open bounds by placing a parenthesis before the bound value, for example:

```text
@price:[(1000000 +inf]
```

Meaning: `price > 1000000`. Unlike `@price:[1000000 +inf]`, an exact price of 1,000,000 is excluded. When building queries from Java, handle equal bounds, inverted bounds, and non-numeric values.

### 5.3. Sorting Numerically

Because `price` is declared `SORTABLE`, you can run:

```redis
FT.SEARCH idx:lab:products "*" SORTBY price ASC LIMIT 0 4
FT.SEARCH idx:lab:products "@category:{keyboard}" SORTBY price DESC LIMIT 0 10
```

The first command sorts by ascending price: 1002, 1003, 1001, 1004. The second considers only keyboard products and sorts by descending price: 1001 then 1002.

**Distinction:** `NUMERIC` enables **numeric filtering**, while `SORTABLE` enables sorting by the field. If you design a field for sorting, declare it appropriately from the start and account for the extra sorting storage overhead.

### 5.4. Units, Precision, and Malformed Data

Redis Search uses floating-point representation for numeric indexes. Therefore:

- For currency, establish **one consistent unit** (e.g., whole VND or cents) and bound valid ranges.
- Do not pass prices formatted like `"1.250.000"` if the schema expects numeric syntax; thousands separators can prevent proper parsing.
- Do not treat a floating-point numeric index as a substitute for arbitrary-precision decimal accounting. Very large integers exceeding double precision may be rounded.
- Timestamps should use a consistent unit (seconds or milliseconds) and reject invalid values before writing.
- When a field is missing or fails to index as NUMERIC, do not assume the document will satisfy numeric predicates.

For accounting or auditable figures, the source system with appropriate decimal/transaction types remains the authority for correctness.

## 6. GEO: Geographic Coordinates and Radius Search

`GEO` in a Search schema stores a **geographic point** in a field and filters documents within a radius around a center coordinate.

The value format for a `GEO` field in the Hash example is:

```text
longitude,latitude
106.7009,10.7769
```

This is **longitude first, latitude second**, differing from the "latitude, longitude" habit in some mapping APIs. Sample coordinates are chosen purely to illustrate distance calculations and do not represent real business locations.

### 6.1. Declaration and Radius Queries

Schema:

```text
location GEO
```

Search expression:

```text
@field:[longitude latitude radius unit]
```

Examples:

```redis
FT.SEARCH idx:lab:products "@location:[106.7009 10.7769 2 km]"
FT.SEARCH idx:lab:products "@location:[106.7009 10.7769 5 km]"
FT.SEARCH idx:lab:products "@category:{keyboard} @location:[106.7009 10.7769 5 km]"
```

The last query filters documents that **both carry the keyboard TAG and have a geographic point within 5 km** of the specified center.

Common distance units:

| Unit | Notation | Meaning |
| --- | --- | --- |
| Meters | `m` | Meter |
| Kilometers | `km` | Kilometer |
| Miles | `mi` | Mile |
| Feet | `ft` | Foot |

### 6.2. GEO Does Not Automatically Sort Nearest-First

A `@location:[... 5 km]` clause is a **region filter**, not a request to "return in ascending distance order." To rank results from nearest to farthest, you need a version-appropriate distance computation/sort mechanism, or compute distances from coordinates in the application after limiting the result set.

Do not confuse:

- **Redis Search GEO field**: `FT.SEARCH idx "@location:[lon lat radius km]"` finds documents via the index.
- **Redis geospatial commands on Sorted Sets**: `GEOADD`, `GEOSEARCH`, and related commands operate on a standalone geospatial key.

Both mechanisms solve related problems but **do not share the same index**. A Hash `location` field indexed as GEO does not automatically populate a key for `GEOSEARCH`.

### 6.3. Valid Coordinates and Missing Data

On writes, the application must verify:

1. Longitude and latitude lie within the range allowed by the engine.
2. Proper delimiter and order: `"106.7009,10.7769"`, not `"10.7769,106.7009"`.
3. Reject NaN, malformed strings, or unnormalized coordinates.
4. Do not conclude "outside radius" if a document actually **lacks coordinates**.
5. Clearly distinguish coordinate sources (storefront, delivery point, device location...) to avoid mixing mismatched semantics.

GEO filters **straight-line geographic distance**; it does not calculate actual road routes, travel time, traffic, administrative boundaries, or delivery eligibility. Finding "stores within 5 km" as the crow flies differs from finding "stores within a 15-minute drive."

## 7. Selection Table for TEXT, TAG, NUMERIC, GEO

| Business Question | Field Type | FT.SEARCH Example |
| --- | --- | --- |
| Does title contain keyword "gaming"? | `TEXT` | `"@title:gaming"` |
| Does product belong to category "keyboard"? | `TAG` | `"@category:{keyboard}"` |
| Is product price between 500k and 1M? | `NUMERIC` | `"@price:[500000 1000000]"` |
| Is store within 5 km radius? | `GEO` | `"@location:[106.7009 10.7769 5 km]"` |
| Does SKU match an exact value? | `TAG` (or lookup key by ID) | `"@sku:{KB1001}"` if field exists |
| Sort by ascending price? | `NUMERIC SORTABLE` | `SORTBY price ASC` |
| Search multiple words/phrases in description? | `TEXT` | `@description:(ban phim)` |

**Do not pick a type simply because "the data is stored as a String."** A Hash `price` field holds the string `"1250000"`, yet should still be `NUMERIC` when numeric comparisons are needed. Similarly `category` holds letters yet fits `TAG` because the business filters by labels rather than searching prose words.

## 8. Combining Multiple Field Types in One Query

This is a primary benefit of Redis Search: conditions can be combined directly at the index instead of fetching batches of Hashes into Java to filter.

### 8.1. Combining TAG and NUMERIC

```redis
FT.SEARCH idx:lab:products "@category:{keyboard} @price:[500000 1300000]" LIMIT 0 10
```

Meaning: products with tag `keyboard` **and** price from 500,000 to 1,300,000 VND. In the lab set, both keyboard products satisfy this.

### 8.2. Combining TEXT, TAG, NUMERIC, and GEO

```redis
FT.SEARCH idx:lab:products "@title:(ban phim) @category:{keyboard} @price:[500000 1500000] @location:[106.7009 10.7769 5 km]" RETURN 4 title category price location SORTBY price ASC LIMIT 0 10 DIALECT 2
```

The expression simultaneously enforces:

1. `TEXT`: `title` field contains relevant tokens `ban` and `phim`.
2. `TAG`: document carries label `keyboard`.
3. `NUMERIC`: price within the defined range.
4. `GEO`: location falls within a 5 km radius.
5. `RETURN 4 ...`: returns only the four listed fields.
6. `SORTBY price ASC`: sorts by ascending price.
7. `LIMIT 0 10`: retrieves at most the first 10 results.
8. `DIALECT 2`: requests a supported query dialect; other environments may select an appropriate dialect version.

Adjacent expressions in a query string typically form an **AND** per parser semantics; use explicit parentheses or operators when combining OR to avoid precedence surprises.

### 8.3. OR Inside TAG vs. OR Across Condition Groups

```redis
FT.SEARCH idx:lab:products "(@category:{keyboard|mouse}) @price:[500000 1300000]" LIMIT 0 20 DIALECT 2
```

The expression above filters **(keyboard or mouse) and price in range**. Do not write a long expression with `|` without parentheses assuming the price filter applies uniformly across every OR branch; group conditions and verify with your active dialect's query parser.

### 8.4. RETURN, NOCONTENT, and LIMIT

Useful options:

```redis
FT.SEARCH idx:lab:products "@category:{gaming}" RETURN 2 title price LIMIT 0 10
FT.SEARCH idx:lab:products "@category:{gaming}" NOCONTENT LIMIT 0 10
FT.SEARCH idx:lab:products "*" LIMIT 0 0
```

- `RETURN` restricts returned fields, avoiding unnecessary data transfer.
- `NOCONTENT` returns only document IDs without stored fields, useful when only a key list is needed.
- `LIMIT 0 0` is commonly used to check total matching document count without receiving document payloads.

**Caution:** total hit counts, LIMIT behavior, sort order, and index optimizations can be affected by version/dialect and query limits. Under heavy workloads, do not treat full hit counts from unbounded queries as frequent statistics when dedicated metrics can be designed.

## 9. SORTABLE Fields and Differences Between Filtering, Scoring, and Sorting

Three distinct concepts:

- **Filtering:** excludes non-matching documents, e.g. `@price:[500000 1000000]`.
- **Relevance scoring:** Search evaluates match quality for TEXT keywords; not necessarily ordered by price or time.
- **Sorting:** explicitly requests `SORTBY price ASC` or `SORTBY title ASC` when supported by the schema.

Schema:

```text
title TEXT WEIGHT 2.0 SORTABLE
price NUMERIC SORTABLE
```

`WEIGHT 2.0` affects how TEXT contributes to relevance; it **does not** double the price. `SORTABLE` adds sorting storage overhead, so enable it only on fields that truly require sorting.

When multiple documents share the same `price`, relative order among them should not be assumed stable unless the application applies a suitable tie-breaker. For pagination, data updates between requests can also cause duplicated or skipped results under offset paging.

## 10. HASH and JSON: Two Data Sources, Two Schema Mappings

The lab uses `ON HASH`. Redis Search can also index JSON when the environment supports JSON:

```text
FT.CREATE idx:lab:products-json ON JSON
  PREFIX 1 "lab:search:json:"
  SCHEMA
    $.title AS title TEXT
    $.category[*] AS category TAG
    $.price AS price NUMERIC SORTABLE
    $.location AS location GEO
```

This example is wrapped across lines for readability; in practice send it as a single valid `FT.CREATE` command per your Redis client. With JSON, `$.title`/`$.category[*]` are **JSONPaths**, while `AS title`/`AS category` are the indexed field names.

**Notes:**

- JSON documents can hold arrays, objects, and nested fields; Hashes are only flat field-value maps.
- Array mapping `category[*]` fits when indexing each tag inside a JSON array; do not treat a comma-separated string as an array if the schema does not process it that way.
- `price` must be a Search-accepted numeric value; `location` must follow a GEO format supported by the engine.
- `FT.SEARCH` operates via the **defined schema**, not by automatically querying arbitrary JSON fields.
- Redis Search and RedisJSON have different version/packaging histories; verify `ON JSON`, JSONPath, and client support before using these examples.

### 10.1. Choosing HASH or JSON for Source Data?

| Criterion | Hash | JSON |
| --- | --- | --- |
| Flat data, few fields | Simple, usually suitable | Also usable |
| Nested data | Must manually encode or split structures | JSONPath is convenient |
| Multi-value TAG | Delimited strings and schema separator | Arrays mappable via JSONPath |
| Field updates | `HSET`/`HDEL` | `JSON.*` commands by path |
| Search field types | TEXT/TAG/NUMERIC/GEO via schema | TEXT/TAG/NUMERIC/GEO via JSONPath/schema |
| Memory and serializer cost | Depends on field count/encoding | Depends on JSON structure/implementation |

Neither "JSON is always better than Hash" nor the reverse holds universally. Benchmark with realistic payloads, field counts, update rates, and queries.

## 11. Document Updates, TTL, and Index Consistency

When a Hash covered by a Search index is updated via `HSET`/`HDEL`, Search maintains the index to reflect source data per the engine's mechanism. If a key is deleted or expires via TTL, the document should no longer be treated as a valid live record in queries.

Example:

```redis
HSET lab:search:product:1001 price 990000
FT.SEARCH idx:lab:products "@price:[900000 1000000]" RETURN 2 title price

EXPIRE lab:search:product:1004 120
TTL lab:search:product:1004
```

After updating 1001's `price` to 990,000, the corresponding price query can find it once the index reflects the change. Keep in mind:

1. **Data source:** Hash/JSON stores actual values.
2. **Index:** query-serving structure with RAM/CPU cost and indexing state.
3. **TTL:** usually attached to the **document key**, not independently to individual TEXT/TAG/NUMERIC/GEO fields.
4. **Read-after-write:** during ingestion/backfill, updates, and clustering, verify consistency behavior for your version/product; never assume index visibility is instantaneous across every architecture.

When a document expires, "no longer appearing" in Search does not automatically perform business tasks like sending notifications, deleting copies in external systems, or rolling back transactions.

### 11.1. Do Not Run FT.DROPINDEX Uncontrolled

`FT.DROPINDEX` drops the **index**, and the `DD` option can delete the associated source documents too. When cleaning up the lab, **do not** pass `DD` if the goal is only deleting the index, especially in shared environments.

Never drop a production index just to fix a bad query. Diagnose using `FT.INFO`, source data, schema syntax, and access permissions first.

## 12. Availability, Redis Cluster, and Data Sharding

Redis Search extends Redis beyond simple key lookups. When deploying on Redis Cluster or managed services, evaluate:

- Is indexing supported on the active cluster configuration?
- Are queries distributed/coordinated across shards per the product's implementation?
- Are limits and field types consistent across nodes/versions?
- During topology changes, what are index update lag, latency, and Search availability characteristics?

**Do not infer that every `FT.SEARCH` behaves like core multi-key commands.** Distributed search and cluster routing depend on the Redis Search/Query Engine distribution. Conversely, do not automatically assume Search only runs on standalone; many setups support search on cluster deployments via dedicated mechanisms.

For tenant-scoped keys:

```text
lab:search:tenant42:product:1001
lab:search:tenant43:product:1002
```

Indexes use `PREFIX` to scope datasets by namespace; account for index counts if splitting per tenant, or add a tenant field as a **TAG filter** in a shared index. This choice affects performance, operations, and **authorization**:

- A tenant TAG in queries is an **application condition**, not a sufficient ACL data isolation mechanism if users can submit arbitrary queries.
- For multi-tenant data, verify identity and enforce tenant conditions server-side, configure proper Redis permissions, and prevent clients from directly querying Search indexes outside their scope.
- Per-tenant index designs must also balance index count against metadata overhead.

## 13. Performance of Each Field Type

Indexes accelerate certain query classes, yet they are **not free**. Storing Search schemas and index structures adds overhead beyond source Hashes/JSONs.

| Field Type | Prominent Cost/Characteristics | Common Optimizations |
| --- | --- | --- |
| `TEXT` | Tokenization, inverted index, scoring; common terms have large posting lists | Choose fields carefully, bound content length, evaluate tokenizers |
| `TAG` | Stores labels to locate matching docs; overly common labels have low selectivity | Normalize values, filter with selective tags, limit tag counts |
| `NUMERIC` | Range index; frequent price/stock updates incur update costs | Index only queried fields, manage update rates |
| `GEO` | Stores spatial structures for radius filtering | Limit radius, add category/tenant filters |
| `SORTABLE` | Stores extra sorting data | Enable only on fields actually sorted |

For example, `@category:{all}` might match nearly the entire catalog; a TAG filter works no magic if the result set is huge. Likewise, a GEO query with a massive radius can approach scanning a large portion of the dataset.

### 13.1. What to Measure When Benchmarking

1. **Index creation time** and RAM delta before/after.
2. **Ingestion/update throughput** via `HSET`/`JSON.SET` while the index is active.
3. `FT.SEARCH` p50/p95/p99 latency for common and worst-case queries.
4. Result counts and **returned bytes**; `RETURN`/`NOCONTENT`/`LIMIT` reduce bandwidth.
5. Differences among multi-token TEXT queries, selective TAG queries, and large-radius GEO queries.
6. JVM/GC pressure when Java clients deserialize thousands of Hashes.
7. Index rebuild/recovery latency on restarts, upgrades, or schema changes.

Diagnostic commands:

```redis
FT.INFO idx:lab:products
FT.SEARCH idx:lab:products "@category:{keyboard}" NOCONTENT LIMIT 0 10
FT.SEARCH idx:lab:products "@price:[500000 1000000]" RETURN 2 title price LIMIT 0 10
```

`FT.INFO` reports index metadata and version-specific statistics. Some environments offer Search profile/explain commands; use them only after verifying support and planning production load limits.

### 13.2. Sorting, Pagination, and Stability

`LIMIT offset count` is **offset pagination**. When products are updated, deleted, or added between two requests, results can shift positions. To build stable paginated APIs, define consistent sorting, tie-breakers, and handling for concurrent changes.

Do not assume `LIMIT 100000 10` costs the same as `LIMIT 0 10`; deep pagination can incur heavy work. If batch-scanning many documents is required, evaluate version-supported cursor/search APIs and application-side backpressure.

## 14. Java: Building Safe Queries and Calling Search via Redis Clients

In Java, libraries like Jedis, Lettuce, or Spring Data Redis can issue Redis Search commands, yet **specific Search APIs depend on library version**. Do not assume `opsForHash().get(...)` supports `FT.SEARCH`: that method only reads a Hash by key.

The example below uses `StringRedisTemplate` to send a **raw command** via `RedisCallback`, illustrating query constraints and never accepting arbitrary Search strings from HTTP requests:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductSearchGateway {
    private static final String INDEX = "idx:lab:products";
    private final StringRedisTemplate redis;

    public ProductSearchGateway(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    // Demo: filters fixed category and application-validated price only.
    // Returns Object because raw reply shape depends on Redis client/RESP.
    public Object searchKeyboards(long minPrice, long maxPrice) {
        if (minPrice < 0 || maxPrice < minPrice || maxPrice > 50_000_000L) {
            throw new IllegalArgumentException("Invalid price range");
        }

        String query = "@category:{keyboard} @price:[" +
            minPrice + " " + maxPrice + "]";

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "FT.SEARCH",
                utf8(INDEX),
                utf8(query),
                utf8("RETURN"), utf8("2"), utf8("title"), utf8("price"),
                utf8("LIMIT"), utf8("0"), utf8("20"),
                utf8("DIALECT"), utf8("2")
            )
        );
    }
}
```

This snippet demonstrates:

- Fixed TAG predicate `keyboard`, avoiding unescaped user search expressions.
- Numeric bounds are validated `long` values, not arbitrary strings concatenated into the query.
- `RETURN 2` and `LIMIT 0 20` reduce payload size and protect resources.
- Calling raw `execute("FT.SEARCH", ...)` requires server Search support and client permission to execute the command.
- The `Object` result is **not yet parsed** into a domain model; depending on RESP2/RESP3 or library, the response structure may be byte-array lists or custom objects. Production code should use a typed Search API from an appropriate client or write a version-tested decoder.

**Never return raw gateway results directly on public APIs.** Validate data types, normalize output, paginate, enforce tenant permissions, apply timeouts, and handle Search-unavailable cases.

### 14.1. Filtering TAG from User Input

If an API allows varying `category`, prefer mapping to whitelisted values:

```java
public static String categoryPredicate(String category) {
    return switch (category) {
        case "keyboard" -> "@category:{keyboard}";
        case "mouse" -> "@category:{mouse}";
        case "audio" -> "@category:{audio}";
        default -> throw new IllegalArgumentException("Unsupported category");
    };
}
```

The `switch` expression example requires a Java version supporting that syntax. If the product allows free-form labels, use a **tested** escape/tag-query builder rather than manually replacing `" "` with `"\ "`; other special characters can still alter query semantics.

### 14.2. GEO and Java Validation

```java
public static String geoPredicate(
        double longitude, double latitude, double radiusKm) {

    if (!Double.isFinite(longitude) || !Double.isFinite(latitude) ||
        !Double.isFinite(radiusKm) ||
        longitude < -180 || longitude > 180 ||
        latitude < -85 || latitude > 85 ||
        radiusKm <= 0 || radiusKm > 50) {
        throw new IllegalArgumentException("Invalid geo filter");
    }

    return String.format(
        java.util.Locale.ROOT,
        "@location:[%.6f %.6f %.2f km]",
        longitude, latitude, radiusKm
    );
}
```

`Locale.ROOT` ensures numeric strings use decimal dots regardless of JVM locale. The latitude bounds in this example reflect **conservative application policy**; exact engine-supported bounds must be checked in documentation for your deployed version. The radius is capped to prevent queries from inadvertently scanning overly wide areas.

## 15. Security, Access Control, and Personal Data

Redis Search can return information from many keys in a single query. Therefore access control must be evaluated differently from simple `GET key` APIs:

- **Prevent query injection:** escape user input, whitelist fields, restrict advanced syntax, or expose only backend-constructed structured filters.
- **Tenant isolation:** never trust a client-supplied `tenantId`; derive tenant from authenticated identity and enforce it across namespace/index/query.
- **Data minimization:** use `RETURN` to expose only necessary API attributes, never returning tokens, secrets, or precise location details when unauthorized.
- **Location privacy:** GEO points can represent human, device, or sensitive facility locations; enforce clear purpose, retention, and access controls.
- **ACL/network:** grant appropriate Redis Search permissions to the service and restrict direct Redis access.
- **Resource abuse:** cap `LIMIT`, OR clause count, keyword length, GEO radius, and query frequency to prevent resource exhaustion.

For high-security applications, a Redis Search index is a **search tool**, not a replacement for authorization and auditing in the primary data store.

## 16. Common Errors and Diagnostic Workflow

| Symptom | Possible Cause | How to Check or Fix |
| --- | --- | --- |
| `ERR unknown command FT.CREATE` | Redis lacks Search capability | Check distribution/version and supported commands |
| `FT.SEARCH` reports index does not exist | Wrong index name, not created, or deleted | `FT.INFO` with exact name; check index bootstrap |
| Hash has data but Search finds nothing | Key misses `PREFIX`; field missing from schema; indexing incomplete | `TYPE`, `HGETALL`, `FT.INFO`, check fields |
| `@category:keyboard` fails to behave as expected | Using TEXT syntax for TAG | Use `@category:{keyboard}` |
| Searching SKU via TEXT gives odd results | Tokenizer/normalization | Use TAG for label matching, check escaping |
| Price filter behaves wrongly | String with thousands dots or wrong unit | Store valid numbers, standardize VND/unit |
| `SORTBY price` errors or sorts wrongly | Schema lacks `SORTABLE` or invalid field data | Re-check schema/index and prices |
| GEO misses nearby points | Swapped latitude/longitude; wrong unit; missing coords | Verify `"lon,lat"` and radius syntax |
| TAG with spaces fails to match | Unescaped or dialect mismatch | Normalize tags, use proper query builder/escaping |
| Multi-condition query is slow | Overly broad conditions, large results, large index, deep sort/paging | Bound queries, profile/benchmark, reduce payload |
| Search returns stale data | Backfill/indexing incomplete, stale cache, update lag | Inspect index status, source data, cache, and version |
| Using GEO filter expecting distance sort | GEO in queries only filters radius | Compute/sort distances via an additional mechanism |
| `FT.DROPINDEX ... DD` causes data loss | Used option that deletes source documents | Run destructive operations only on authorized resources |

### 16.1. Troubleshooting a Query Returning Zero Results

1. Confirm the server **has** `FT.CREATE`/`FT.SEARCH`.
2. Check `FT.INFO idx:lab:products` to see if the index exists with the right schema.
3. Read a source Hash via `TYPE`/`HGETALL`; verify exact field names and values.
4. Test a single simple predicate like `@category:{keyboard}`, then add `NUMERIC` and `GEO` step by step.
5. Verify data falls under `PREFIX` and the index is not skipping the target key.
6. Check `DIALECT`, escaping, Vietnamese diacritics, coordinates, and price units.
7. If results differ from expectations after an update, check/wait on indexing state or cache effects before blaming engine bugs.

## 17. Step-by-Step Runnable Lab

Run on a **Search-enabled test Redis** using namespace `lab:search:product:` and index `idx:lab:products`. Never run cleanup commands on production.

### Exercise A — Creating Index and Documents

Repeat Sections 2.1 and 2.2 in a clean lab environment, then run:

```redis
FT.INFO idx:lab:products
FT.SEARCH idx:lab:products "*" LIMIT 0 10
```

Verify four documents and properly indexed fields. If any are missing, inspect `PREFIX` and initial index construction.

### Exercise B — Comparing TEXT and TAG

```redis
FT.SEARCH idx:lab:products "@title:phim" NOCONTENT
FT.SEARCH idx:lab:products "@category:{keyboard}" NOCONTENT
FT.SEARCH idx:lab:products "@category:{gaming}" NOCONTENT
```

Explain why `@title:phim` uses TEXT tokens whereas `@category:{gaming}` uses TAG membership; compare returned key sets without relying on display order.

### Exercise C — NUMERIC Filtering and Sorting

```redis
FT.SEARCH idx:lab:products "@price:[500000 1000000]" RETURN 2 title price SORTBY price ASC LIMIT 0 10
FT.SEARCH idx:lab:products "@stock:[10 30]" NOCONTENT LIMIT 0 10
```

Predict that the first query returns 1002 then 1003; the second matches 1001, 1002, 1003 (order may vary without `SORTBY`).

### Exercise D — GEO Radius Search

```redis
FT.SEARCH idx:lab:products "@location:[106.7009 10.7769 5 km]" RETURN 2 title location LIMIT 0 10
FT.SEARCH idx:lab:products "@category:{keyboard} @location:[106.7009 10.7769 5 km]" RETURN 2 title location LIMIT 0 10
```

Compare "any product near the location" versus "keyboard products near the location." Explain why GEO results are not automatically sorted by distance.

### Exercise E — Combining All Four Types

```redis
FT.SEARCH idx:lab:products "@title:(ban phim) @category:{keyboard} @price:[500000 1500000] @location:[106.7009 10.7769 5 km]" SORTBY price ASC LIMIT 0 10 DIALECT 2
```

Predict the count of matching documents from the sample data. Try narrowing the price range to `[1000000 1500000]`; which document remains and why?

### Exercise F — Updating and Observing the Index

```redis
HSET lab:search:product:1001 category "keyboard,office" price 990000
FT.SEARCH idx:lab:products "@category:{gaming}" NOCONTENT LIMIT 0 10
FT.SEARCH idx:lab:products "@price:[900000 1000000]" RETURN 2 title price
```

At this point 1001 no longer has the `gaming` tag and has price 990,000; if results do not reflect this, check source data, schema, and index update state.

### Exercise G — Safe Lab Resource Cleanup

When finishing the lab, delete **only the lab's dedicated index** via `FT.DROPINDEX idx:lab:products` on an authorized environment. **Do not use `DD`** unless deleting source documents is intended. Delete only the lab-prefixed Hashes you created and own; avoid broad delete patterns on shared instances.

## 18. Self-Check Questions and Design Scenarios

1. Why can a Redis Hash hold `price="1250000"` while the Search schema declares `price NUMERIC`?
2. How do `TEXT` and `TAG` differ when searching product names versus filtering categories?
3. If `category="keyboard,gaming"` with a comma separator, does `@category:{gaming}` match? Why?
4. Why must a word containing hyphens or spaces be handled carefully in TAG syntax?
5. Which bounds are included in `@price:[500000 1000000]`? How do you write an expression accepting only prices **strictly greater than** 500,000?
6. One application stores prices in VND while another producer uses thousands of VND. How do NUMERIC query results break, and where should normalization happen?
7. What order does the pair `106.7009,10.7769` in a GEO field follow? What is the risk of swapping it to `10.7769,106.7009`?
8. Does a GEO radius filter automatically return the nearest product first? What extra data/mechanisms are needed to estimate real delivery time?
9. How does `SORTABLE` differ from `WEIGHT`? Why shouldn't SORTABLE be added to every field?
10. A query combines TEXT, TAG, NUMERIC, and GEO. Write an `FT.SEARCH` query finding keyboards with title "ban phim", price 500,000–1,500,000 within 5 km around a coordinate.
11. Why is `FT.SEARCH idx "*"` convenient for lab debugging yet unsuitable for production APIs?
12. In Redis Cluster, what factors govern Search index design and query routing? Why shouldn't all `FT.*` commands be assumed to follow the same rules as core multi-key Redis commands?
13. If using JSON instead of Hash, how would you map `$.tags[*]` to `TAG` and why must comma-separated strings be distinguished from JSON arrays?
14. A `title` field contains accented Vietnamese text. What tokenizer, stemming, and normalization checks are needed before running full-text search in production?
15. When a user changes a product's category yet the Search page still shows old results, which layers do you inspect in order?
16. Design a multi-tenant Search API: index/prefix, tenant field, allowlists, query limits, access permissions, and permitted returned attributes.
17. If results span hundreds of thousands of documents, how would you limit payloads and handle pagination/streaming without loading everything into Java?
18. A product has empty coordinates, a malformed price, and a valid category. Which conditions can still match and which should not be expected to match?

**Takeaway:** `TEXT` is for **word/phrase search** and can be affected by tokenizers/stemming; `TAG` is for **category/label filtering**; `NUMERIC` is for **numeric comparisons and ranges**; `GEO` is for **location and radius filtering**. All four are **field types inside a Redis Search schema**, not native Redis key types. Create indexes deliberately on HASH/JSON, standardize units and coordinates, escape queries, bound results, and monitor indexing costs. In production Java applications, keep search logic, authoritative business data, tenant permissions, and Redis Search limits cleanly separated rather than treating `FT.SEARCH` like a key-based `GET`.
