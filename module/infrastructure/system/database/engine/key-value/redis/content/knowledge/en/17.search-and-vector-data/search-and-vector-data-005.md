# FT.SEARCH, Filtering, Sorting, and Pagination

## 1. The Problem: Multi-Condition Queries on Redis Data

Redis is a key-value data platform with Strings, Hashes, Sets, Sorted Sets, Streams, TTL, and operational capabilities such as persistence, replication, and clustering. Traditional commands like GET, HGET, SMEMBERS, or ZRANGE are especially efficient when **the key or access structure is already known**. Yet an e-commerce application might need to answer:

> Find products whose name contains "mouse", belong to category electronics, cost between 100 and 800, and are in stock; sort by ascending price and display 20 results per page.

Using plain Hash commands alone, the application might have to maintain numerous manual indexes or scan many keys and filter in Java. **Redis Search** provides secondary search indexing over Redis data and querying via **FT.SEARCH**: combining keywords, field filters, sorting, and pagination right at the search layer.

~~~mermaid
flowchart LR
    A["Product Hash/JSON data"] --> B["Search index: idx:catalog"]
    C["Java application"] --> D["FT.SEARCH: query + filter + sort + limit"]
    D --> B
    B --> E["Record IDs + requested fields"]
    E --> C
~~~

**Important distinction:** FT.SEARCH **is not** a command guaranteed on every legacy Redis server or core-only Redis build. It belongs to **Redis Search/RediSearch** capabilities: provided via Redis Stack, a Search module, or Redis versions/distributions with integrated search features. Command availability, indexing, vector capabilities, and DIALECT versions must be verified on the **actual target server**. Never assume a Redis instance running SET/GET accepts FT.SEARCH.

### Learning Objectives

After this lesson, you will be able to:

1. Create a small index with **FT.CREATE** on Redis Hashes and understand the relationship between source data and indexed fields.
2. Write **FT.SEARCH** queries combining TEXT, TAG, and NUMERIC, understand AND/OR/NOT operators, and handle missing fields.
3. Use **SORTBY**, **RETURN**, **WITHSCORES**, and **LIMIT** to retrieve exactly the data needed for display.
4. Design reasonably stable pagination and recognize the limits of **offset pagination** under concurrent data changes.
5. Restrict unsafe input using **PARAMS/DIALECT** and allowlists for fields/sorting.
6. Inspect query plans, test commands from redis-cli, invoke from Java, and understand extensions into vector search.

## 2. Before FT.SEARCH: You Need a Search Index

### 2.1. FT.SEARCH Queries an Index, Not Every Redis Key Automatically

The logical model has two parts:

- **Source data:** Hashes or JSON documents written by the application using corresponding commands, e.g., **HSET lab:catalog:p1001 ...**.
- **Search index:** defines which keys to index and how to interpret fields as **TEXT**, **TAG**, **NUMERIC**, **GEO**, **VECTOR**, etc. FT.SEARCH queries use this index to locate matching documents.

If Hashes exist without an index covering the target keys or fields, FT.SEARCH does not automatically know where to look. If a field is not declared in the index schema, filtering by that field typically will not work as desired.

Fields serve different roles:

| Declaration | Characteristics | Examples |
| --- | --- | --- |
| **TEXT** | Tokenizes text for keyword search; can apply weights/relevance | title, description |
| **TAG** | Filters categorical/label values, ideal for normalized IDs/categories/brands | category, brand |
| **NUMERIC** | Numeric range queries and comparisons | price, rating, stock |
| **GEO** | Geographic distance filtering | location |
| **VECTOR** | Similarity queries over embeddings | embedding |
| **SORTABLE** | Prepares fields for efficient and properly configured SORTBY | price, created_at |

**SORTABLE does not replace a field type.** For instance, **price NUMERIC SORTABLE** supports both numeric filtering and sorting; **category TAG** only enables TAG filtering, and if sorting by category is needed, check that field's SORTABLE support/configuration.

### 2.2. Consistent Lab Dataset for the Lesson

Run only on a learning Redis Search environment. Key and index names use the **lab:** prefix to avoid colliding with operational data.

~~~bash
redis-cli -p 6379 HSET lab:catalog:p1001 title "Wireless Mouse" description "Compact wireless mouse" category electronics brand alfa price 299 rating 4.6 stock 12 created_at 1764300001
redis-cli -p 6379 HSET lab:catalog:p1002 title "Mechanical Keyboard" description "RGB mechanical keyboard" category electronics brand beta price 899 rating 4.8 stock 5 created_at 1764300002
redis-cli -p 6379 HSET lab:catalog:p1003 title "USB-C Hub" description "Multiport USB-C hub" category electronics brand alfa price 459 rating 4.3 stock 0 created_at 1764300003
redis-cli -p 6379 HSET lab:catalog:p1004 title "Office Chair" description "Ergonomic desk chair" category furniture brand gamma price 1290 rating 4.4 stock 9 created_at 1764300004
redis-cli -p 6379 HSET lab:catalog:p1005 title "Desk Lamp" description "LED adjustable lamp" category home brand gamma price 350 rating 4.2 stock 16 created_at 1764300005
redis-cli -p 6379 HSET lab:catalog:p1006 title "Wireless Headphones" description "Bluetooth wireless audio" category electronics brand beta price 799 rating 4.5 stock 8 created_at 1764300006
redis-cli -p 6379 HSET lab:catalog:p1007 title "Budget Mouse" description "Basic optical mouse" category electronics brand alfa price 149 rating 3.8 stock 25 created_at 1764300007
redis-cli -p 6379 HSET lab:catalog:p1008 title "Portable Monitor" description "Lightweight external display" category electronics brand beta price 2499 rating 4.7 stock 4 created_at 1764300008
~~~

Numeric fields are stored in Hashes as numeric strings yet parsed by Search as **NUMERIC**. In practice, standardize currency units, scores, timestamps, field names, and data types at write time to avoid indexing/query errors.

### 2.3. Creating the Index with FT.CREATE

~~~bash
redis-cli -p 6379 FT.CREATE idx:lab:catalog ON HASH PREFIX 1 "lab:catalog:" SCHEMA title TEXT WEIGHT 2.0 description TEXT category TAG brand TAG price NUMERIC SORTABLE rating NUMERIC SORTABLE stock NUMERIC SORTABLE created_at NUMERIC SORTABLE
~~~

Explanation:

| Component | Meaning |
| --- | --- |
| **idx:lab:catalog** | Logical index name; **not** a product Hash key |
| **ON HASH** | Indexes Redis Hashes |
| **PREFIX 1 "lab:catalog:"** | Monitors only keys matching the specified prefix |
| **SCHEMA title TEXT ...** | Declares fields and how Search indexes them |
| **WEIGHT 2.0** | Increases title weight when computing text relevance |
| **price NUMERIC SORTABLE** | Enables price range queries and SORTBY price |

If an index with the same name already exists, FT.CREATE returns an index-exists error; **never run FT.DROPINDEX casually in production**. In a lab environment, if resetting from scratch, deliberately clean up only lab indexes/keys and understand the impact of dropping an index alone versus dropping documents with it.

### 2.4. Verifying Index Readiness

~~~bash
redis-cli -p 6379 FT.INFO idx:lab:catalog
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" LIMIT 0 10
~~~

FT.INFO shows document counts, schema, and indexing statistics. When creating an index over pre-existing Hashes, initial indexing may take time; **do not conclude data was lost just because fewer results appear immediately after index creation**. Check indexing progress/error fields for your exact server version; also verify prefixes, field names, key types, and schemas.

Once the dataset is fully indexed and no other lab data shares the prefix, the **"*"** query returns **8 documents**. The asterisk here is a match-all query in Search syntax, **not** a Redis SCAN glob or replacement for KEYS.

### 2.5. Hash Data and Redis JSON

The example above chooses **ON HASH** to focus on FT.SEARCH syntax. For Redis JSON documents, an index can use **ON JSON**, declaring JSONPaths and aliases:

~~~text
FT.CREATE idx:json:catalog ON JSON PREFIX 1 "json:catalog:"
  SCHEMA $.title AS title TEXT $.price AS price NUMERIC SORTABLE
~~~

This is a **syntax diagram template**, not a multiline command to paste directly into redis-cli. JSONPaths and field return formats may differ from Hash examples, but TEXT/TAG/NUMERIC/SORTBY/LIMIT concepts still apply analogously. Requires a server supporting Search and JSON.

## 3. FT.SEARCH: Command Structure and Return Format

### 3.1. Abbreviated Syntax

~~~text
FT.SEARCH index query
  [NOCONTENT] [WITHSCORES]
  [INKEYS count key ...] [INFIELDS count field ...]
  [RETURN count field ...]
  [SORTBY field [ASC|DESC]]
  [LIMIT offset num]
  [PARAMS nargs name value ...]
  [DIALECT dialect]
~~~

FT.SEARCH has many more options such as FILTER, GEOFILTER, HIGHLIGHT, SUMMARIZE, VERBATIM, SCORER, and TIMEOUT. This lesson focuses on **filtering, sorting, and pagination**, introducing necessary options before expanding into operations/vectors.

Example:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" RETURN 3 title category price LIMIT 0 10
~~~

On the lab dataset, this finds products whose TEXT fields contain token **mouse** (Wireless Mouse, Budget Mouse). **RETURN 3** requests returning only three fields—title/category/price—rather than every field of each result.

### 3.2. Inspecting Result Structure Instead of Relying on Display Order

Responses depend on **RESP2/RESP3**, client library, and options:

- **Total matching count** in the response header metadata (total hits in common representations).
- List of **document IDs / Redis keys** for results in the requested page.
- Fields/values per RETURN or default payload; if WITHSCORES is given, score information may also be included.

Conceptual illustration:

~~~text
total_matches: 2
results:
  - id: lab:catalog:p1001
    fields: {title: Wireless Mouse, category: electronics, price: 299}
  - id: lab:catalog:p1007
    fields: {title: Budget Mouse, category: electronics, price: 149}
~~~

This is an **illustrative representation**, not mandatory literal Redis JSON output. **Total matches differs from the page result count**: LIMIT 0 1 returns only one document even though total is two. Certain optimizations/versions can alter how totals are counted and their computation cost; if business logic relies on exact counts across all query modes, verify against your actual version and options.

### 3.3. RETURN, NOCONTENT, WITHSCORES

| Option | Meaning | Example |
| --- | --- | --- |
| **RETURN n field...** | Return only needed fields | **RETURN 3 title price category** |
| **NOCONTENT** | Return result IDs, omit field payloads | **FT.SEARCH idx "*" NOCONTENT** |
| **WITHSCORES** | Include search relevance scores | Used when displaying/evaluating text rank |
| **INKEYS n key...** | Restrict query to listed document keys | Useful for querying a bounded key subset |
| **INFIELDS n field...** | Restrict full-text matching to listed fields | Not a TAG/NUMERIC filter |

**NOCONTENT** is useful when you only need keys and plan to fetch data separately, though reading many keys afterward adds round trips and is not an atomic snapshot with the search call. **RETURN** typically cuts payload size in a single call.

### 3.4. Match-All Mode and Empty Queries

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" LIMIT 0 3
~~~

The **"*"** query matches all documents in the index, then applies SORTBY/LIMIT/RETURN if specified. Do not pass an uncontrolled empty string or whitespace to FT.SEARCH assuming it always means match-all like **"*"**. When a user enters no keyword, the application should enforce explicit policy: use **"*"** if catalog browsing is permitted, or reject empty searches per product rules.

## 4. Filtering Text (TEXT), Labels (TAG), and Numeric Ranges (NUMERIC)

Real searches often combine conditions of different types. **Do not apply the same syntax to every field**: TEXT involves tokens and relevance, TAG handles label matching, and NUMERIC handles numeric range filtering.

### 4.1. TEXT: Keyword and Field-Specific Search

~~~bash
# Search token "mouse" across indexed TEXT fields.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" RETURN 2 title price

# Search token "wireless" only in the title field.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "@title:wireless" RETURN 2 title price

# Phrase search inside the title field.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@title:"wireless mouse"' RETURN 2 title price
~~~

**TEXT does not equal exact byte-for-byte string comparison.** Search may tokenize, lowercase, remove stopwords, stem, or apply other options per configuration/language. For product names, text search catches word variations; for exact identifiers (SKUs), normalized TAG fields are generally preferable to TEXT.

The query **@title:wireless** restricts keyword matching to title. Quoted phrase queries enforce positional/phrase semantics; do not assume all TEXT configurations act like substring matching.

### 4.2. TAG: Filtering by Category/Label

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 3 title category price

redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@brand:{alfa}' RETURN 3 title brand price

# Either of two categories.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{furniture|home}' RETURN 3 title category price
~~~

In the lab dataset, **@category:{electronics}** matches six products; **@category:{furniture|home}** matches two products (chair and lamp). The **|** symbol represents OR among TAG values within a field.

**TAG is suited for classification labels**, yet does not handle all messy data automatically:

- TAGs can be split by a configured delimiter. For Hashes, comma is a common default; values containing the delimiter can split into multiple tags unless escaping/SEPARATOR is explicitly designed.
- Spaces, brackets, quotes, and query-syntax characters may need escaping per DIALECT; avoid concatenating raw user strings into **@field:{...}**.
- Case handling in TAG depends on configuration/distribution; normalize values in data and test on the actual Search version rather than assuming TAG always acts like TEXT.
- If storing categories like **home decor** or SKUs with special characters, designing stable slugs/IDs like **home_decor** reduces syntax ambiguity.

A TAG field filters labels; it **does not provide full-text matching**. Querying **@category:{elect}** does not match tags starting with elect unless you deliberately use version-supported prefix query syntax.

### 4.3. NUMERIC: Range Filtering, Closed Bounds, and Open Bounds

~~~bash
# Price from 100 to 800, inclusive on both ends.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@price:[100 800]' RETURN 2 title price

# Price strictly greater than 100 (excluding 100), up to 800 (inclusive).
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@price:[(100 800]' RETURN 2 title price

# At least one item in stock.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@stock:[1 +inf]' RETURN 2 title stock

# No lower bound.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@price:[-inf 800]' RETURN 2 title price
~~~

In NUMERIC expressions:

| Expression | Interpretation |
| --- | --- |
| **@price:[100 800]** | 100 ≤ price ≤ 800 |
| **@price:[(100 800]** | 100 < price ≤ 800 |
| **@price:[100 (800]** | 100 ≤ price < 800 |
| **@price:[-inf +inf]** | NUMERIC field has a valid number, unbounded |
| **@stock:[1 +inf]** | stock ≥ 1; commonly used to filter in-stock items |

**Do not confuse NUMERIC ranges with lexicographical ranges.** If price is declared TEXT/TAG or holds unparseable values, numeric filtering will not behave as intended. Prices should use consistent integer units, e.g. **VND** or **cents** per contract, avoiding floating-point errors in currency comparisons.

### 4.4. Missing Fields, Empty Values, and NULL

Querying **@price:[100 800]** matches only documents indexed with valid numeric price values. A Hash missing the price field is not treated as price=0. Empty TEXT values, empty TAG values, or missing fields can also behave differently depending on schema and version.

Do not use:

~~~text
@stock:[0 0]
~~~

to conclude "the stock field does not exist": that expression finds **stock equal to 0**, which differs from missing. If the application needs to filter documents **missing a field**, establish data policies and check missing/null query capabilities for your exact Redis Search version. Some versions support indexing missing fields or existence/non-existence queries; never assume identical syntax across all servers.

For consistent behavior across versions, writing an explicit status field (e.g., **has_price TAG**) or enforcing required fields in record schemas is often cleaner than inferring from ambiguous defaults.

## 5. Combining Filters with AND, OR, NOT, and Dedicated Options

### 5.1. AND: Multiple Conditions Must All Hold

Example finding **electronics products priced in [100,800] and in stock**:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 4 title category price stock SORTBY price ASC LIMIT 0 10
~~~

Adjacent clauses normally mean **AND** (depending on query dialect); lab results are:

| Key | title | price | stock |
| --- | --- | ---: | ---: |
| **lab:catalog:p1007** | Budget Mouse | 149 | 25 |
| **lab:catalog:p1001** | Wireless Mouse | 299 | 12 |
| **lab:catalog:p1006** | Wireless Headphones | 799 | 8 |

**USB-C Hub** has price 459 yet stock=0 so it is excluded; Mechanical Keyboard (899) and Portable Monitor (2499) exceed the price ceiling.

### 5.2. OR: Accepting Multiple Branches

~~~bash
# Category tag is furniture OR home.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{furniture|home}' RETURN 3 title category price

# Two query branches grouped with parentheses.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '(@category:{home}|@category:{furniture})' RETURN 3 title category price
~~~

When combining OR with other conditions, **use explicit parentheses**:

~~~text
(@category:{electronics}|@category:{home}) @price:[100 800]
~~~

This requires belonging to either category **and** falling in the price range. Never rely on guessing AND/OR precedence when assembling dynamic clauses; use a query builder or generate explicitly parenthesized expressions covered by tests.

### 5.3. NOT: Excluding a Set

~~~bash
# All documents except category furniture.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '* -@category:{furniture}' RETURN 3 title category price
~~~

**Version/dialect note:** negation syntax and how query parsers handle pure-NOT or match-all expressions can vary. Pick a tested DIALECT, group conditions explicitly, and test against datasets containing missing fields. NOT on a TAG field **does not** imply the document must possess the field; records missing category may be treated differently from records with value furniture depending on expression.

### 5.4. FILTER and GEOFILTER: Options Outside the Query String

Besides NUMERIC clauses inside the query, FT.SEARCH offers numeric filtering options:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" FILTER price 100 800 SORTBY price ASC LIMIT 0 10
~~~

**FILTER** filters by **NUMERIC fields**, and is not a general filter for TAG or TEXT. For new code, writing **@price:[100 800]** directly inside the query is often easier to compose with other conditions. If coordinates and a **GEO** schema exist, Search also supports geographic filtering via query expressions or **GEOFILTER** with explicit longitude/latitude/radius/unit.

Do not run **GEOFILTER location ...** on this lesson's lab index because it has no GEO location field; a missing-field/type-mismatch error is expected there.

### 5.5. INKEYS, INFIELDS, and Scope Distinctions

~~~bash
# Restrict evaluation to two known Redis document keys.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" INKEYS 2 lab:catalog:p1001 lab:catalog:p1007 RETURN 2 title price

# Search token mouse only in title, not in description.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" INFIELDS 1 title RETURN 2 title price
~~~

**INKEYS** restricts which document keys are evaluated; **INFIELDS** restricts which fields are searched for TEXT matching. They do not replace ACLs/tenant permission checks and are not pagination mechanisms. In multi-tenant systems, query only data the caller is authorized to see; a client-supplied tenant filter is never a trustworthy authorization boundary.

## 6. Sorting with SORTBY and Search Relevance

### 6.1. SORTBY Uses Fields Designed for Sorting

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' SORTBY price ASC RETURN 2 title price LIMIT 0 10
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' SORTBY price DESC RETURN 2 title price LIMIT 0 10
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" SORTBY created_at DESC RETURN 2 title created_at LIMIT 0 10
~~~

In the lab index, **price** and **created_at** are declared **NUMERIC SORTABLE**. To SORTBY a new field, you generally must alter/recreate the index schema appropriately; you **cannot** simply HSET that field and assume it is automatically SORTABLE.

| Syntax | Order |
| --- | --- |
| **SORTBY price ASC** | Lowest price to highest |
| **SORTBY price DESC** | Highest price to lowest |
| **SORTBY rating DESC** | Highest rating to lowest |
| **SORTBY created_at DESC** | Newest first (when timestamps increase over time) |

Sorting on TEXT/TAG fields also requires checking **SORTABLE** schema support and string collation semantics; if natural Vietnamese alphabetical sorting is needed, do not assume Redis uses SQL-like locale collation. You may need a normalized **sort_key** or sorting in a system with proper collation support.

### 6.2. Without SORTBY, What Order Are Results In?

For TEXT searches, Search can rank by **relevance** based on scores, field weights, and scoring algorithms. Example:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "wireless" WITHSCORES RETURN 2 title price LIMIT 0 10
~~~

**WITHSCORES** lets you inspect relevance scores, which are **not** the product's **rating** field and **not** a **Sorted Set score**. Score values/formulas can change when modifying schemas, WEIGHT, SCORER, data, or engine versions.

For **"*"** queries or pure TAG/NUMERIC filters, never rely on accidental ordering when SORTBY is omitted. If the UI has a "sort by price" option, pass SORTBY explicitly and test ordering against lab data.

### 6.3. SORTBY Overrides Relevance Priority

A query for **mouse** might intend the most relevant results first. Yet:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" SORTBY price ASC RETURN 2 title price LIMIT 0 10
~~~

prioritizes **ascending price**, not default relevance order. Applications should define explicit modes:

- **Best match:** based on TEXT query relevance.
- **Cheapest:** SORTBY price ASC.
- **Newest:** SORTBY created_at DESC.

Do not chain multiple SORTBY clauses assuming multi-column SQL ORDER BY semantics. If tie-breaking on multiple criteria is needed, verify Search version support or design an appropriate **composite sort key** field.

### 6.4. Missing Fields and Tied Scores

Two products with identical **price** may be returned in an internal order when sorting solely by price; do not treat that as stable ID order. Likewise, documents missing price may sort differently depending on configuration. If UI pagination must remain consistent, establish rules:

1. Queried documents must possess the sort field (or filter out missing ones).
2. The sort key should be meaningful and sufficiently distinct across products.
3. For tied values, establish a stable tie-breaker in the data model or via engine-supported query options.
4. Data changes while users flip pages remain a separate issue, not solved by SORTBY alone.

## 7. Pagination with LIMIT: Offset, Page Size, and Total Hits

### 7.1. LIMIT Syntax and Defaults

~~~text
FT.SEARCH index query [SORTBY field ASC|DESC] LIMIT offset num
~~~

- **offset:** number of leading results to skip, 0-indexed.
- **num:** maximum results to return after the offset.
- If LIMIT is omitted, FT.SEARCH normally defaults to **LIMIT 0 10**.
- **LIMIT 0 0** is commonly used to inspect total matching count without returning documents.

Example using the same filter and SORTBY:

~~~bash
# Page 1: 2 results.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' SORTBY price ASC RETURN 2 title price LIMIT 0 2

# Next page: skip first 2 results, fetch up to 2.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' SORTBY price ASC RETURN 2 title price LIMIT 2 2
~~~

With unchanged lab data, **3** documents match: page 1 returns Budget Mouse (149) and Wireless Mouse (299); page 2 returns Wireless Headphones (799). Both responses report total matches as 3 even though page item counts are 2 and 1.

### 7.2. Computing Offset from Page Number

With 1-based page numbers:

\[
\text{offset} = (\text{page} - 1)\times\text{pageSize}
\]

Examples:

| page | pageSize | offset | LIMIT Syntax |
| ---: | ---: | ---: | --- |
| 1 | 10 | 0 | **LIMIT 0 10** |
| 2 | 10 | 10 | **LIMIT 10 10** |
| 3 | 20 | 40 | **LIMIT 40 20** |
| 5 | 25 | 100 | **LIMIT 100 25** |

In Java APIs, enforce **page ≥ 1**, **pageSize > 0**, cap pageSize by policy, and use overflow-safe arithmetic when calculating offset. Never accept pageSize of millions from users and pass it straight to Redis.

### 7.3. Offset Pagination Does Not Create a Snapshot

Suppose page 1 of a SORTBY price ASC list is fetched at T1. Before the user requests page 2 at T2, a cheaper product is added or an existing product's price drops:

~~~text
T1: [A(100), B(200), C(300), D(400)]   -> page 1 LIMIT 0 2 = A,B
T2: [X(50),  A(100), B(200), C(300), D(400)]
    -> page 2 LIMIT 2 2 = B,C
~~~

**B appears on both pages.** Conversely, if a document is deleted before page 2, a document can be **skipped**. This is an inherent property of offset pagination over changing datasets; Redis does not maintain a consistent snapshot across two separate FT.SEARCH calls.

Options depending on requirements:

- For a **catalog UI** tolerating live updates: use LIMIT while acknowledging point-in-time drift.
- To **export the entire result set without duplicates/skips**: design checkpoints/snapshots or a supported scan workflow; consider **FT.AGGREGATE WITHCURSOR** for certain workloads, without assuming cursors create an immutable snapshot.
- For **seek/keyset pagination**: require a monotonic sort field and strict "after last item" filter with a unique tie-breaker, plus query engine support for expressing it. Do not assume deep offsets can be trivially replaced by keyset filters on arbitrary TEXT/relevance queries.

### 7.4. Deep Offsets and Query Cost

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" SORTBY price ASC LIMIT 100000 20
~~~

This requests only 20 records, yet the engine may still have to evaluate and process many candidates to skip the preceding 100,000 results. Cost grows substantially with **large offsets**, especially under broad filters and SORTBY across large datasets.

**Do not** use huge LIMIT offsets as a general export mechanism for millions of documents. Instead evaluate export pipelines, controlled cursors/aggregations, or an appropriate scan-capable data source. Always benchmark on production-like datasets and server configurations.

### 7.5. Result Counts and LIMIT 0 0

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' LIMIT 0 0
~~~

This typically returns total matching counts without document payloads. It helps check total matches to display, though counting has cost and can be impacted by timeouts or version-specific optimizations. When running SORTBY/LIMIT-optimized queries on newer Redis Search versions, check **WITHCOUNT** if exact total counts are required by your DIALECT/server; do not assume counting is free.

An API response might return:

~~~json
{
  "page": 1,
  "pageSize": 2,
  "totalMatches": 3,
  "items": [
    {"id": "lab:catalog:p1007", "title": "Budget Mouse", "price": 149},
    {"id": "lab:catalog:p1001", "title": "Wireless Mouse", "price": 299}
  ]
}
~~~

This is an **illustrative API response**, not raw FT.SEARCH output. Avoid making a second FT.SEARCH LIMIT 0 0 call if the primary search response already provides the total; separate count calls add load and can return differing numbers during concurrent updates.

## 8. DIALECT, PARAMS, and Safe Query Construction

### 8.1. Why Know Your Query DIALECT?

Redis Search supports **DIALECT** to select query parsing rules and certain engine behaviors. Across versions, query parser behavior, vector search, wildcards, matching, and query optimizations can change. Applications should:

- Know the exact deployed Redis/Redis Search version.
- Choose a **DIALECT** suited to used features; explicitly pass **DIALECT 2** or another tested dialect when needed.
- Never assume "latest client and server" share the same default. Many deployments have separate default dialect settings.
- Re-test the same corpus and complex queries when upgrading Redis or Search modules.

Example:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800]' RETURN 2 title price SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

On some newer versions, **DIALECT 4** introduces notable SORTBY/LIMIT optimizations, especially for NUMERIC filters. Still, never switch dialects purely to reduce latency without verifying result correctness, total counts, and timeout compatibility with your API.

### 8.2. PARAMS Separates Values from Query Syntax

Example passing price range bounds via **PARAMS**:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[$min $max]' SORTBY price ASC RETURN 2 title price LIMIT 0 5 PARAMS 4 min 100 max 800 DIALECT 2
~~~

**PARAMS 4** means four arguments—**name value name value**—representing two variable pairs **min=100** and **max=800**. When supported by the engine under this DIALECT, the query references **$min** and **$max** instead of concatenating numbers directly into the search expression.

PARAMS is also essential for vector queries, because embeddings are **binary blobs** that cannot be safely/validly represented as raw user text strings.

**Limitations to remember:** PARAMS does not replace authorization checks, does not automatically fix escaping in all query positions, and does not substitute arbitrary field names or SORTBY targets. Distinguish clearly between **parameterizable values** and **syntax/fields/schemas** that must stay controlled by the application server.

### 8.3. Preventing Query Injection and Filtering Input

Never construct queries like:

~~~text
query = "@category:{" + rawUserInput + "} @price:[100 800]"
~~~

when rawUserInput is externally controlled. A TAG value containing **}**, **|**, parentheses, or operators can break syntax or alter logic; free-text inputs with special characters can likewise be interpreted as operators by the parser.

Safer implementation approach:

1. **Allowlist** filterable field names such as category, brand, price, stock; never let clients pass arbitrary **@arbitraryField:** expressions.
2. Normalize category/brand into validated **IDs or slugs**, e.g. alphanumeric and underscores only. If free-form values are allowed, use an escaping function tested for your exact DIALECT/encoding.
3. Validate min/max bounds as finite numbers with min ≤ max; reject NaN or infinity unless explicitly defined by API.
4. Allowlist sort modes: priceAsc, priceDesc, newest, relevance; map them to fixed SORTABLE fields and directions.
5. Cap LIMIT/page/offset, time budgets, and RETURN fields to prevent overly expensive queries.
6. Enforce tenant/access **authorization** at the application and source data layers; passing a tenant filter is no security boundary if callers can bypass it.

For example, clients send **sort=priceAsc** rather than raw **SORTBY price ASC**. The server maps that enum to verified syntax. Likewise, clients must never pick arbitrary index names to query outside their authorized scope.

### 8.4. Keyword Search Must Not Be Confused with Syntax Control

Users may type:

~~~text
USB-C hub
mouse (wireless)
summer sale: 2026
~~~

Hyphens, parentheses, and colons have syntactic meaning in Search. If intending to pass them as **literal text**, escape/quote them per dialect or use a supporting query builder rather than interpolating them raw as query code.

Even with perfect syntax escaping, tokenization, stemming, and stopwords still affect search behavior. "Exact substring match across all languages" is not equivalent to full-text search; select TEXT/TAG/analyzer configurations based on real data.

## 9. Performance: Indexes, Filters, Sorting, and Result Counts

### 9.1. Broad Queries Filtered in Java Are Usually Inefficient

An inefficient pattern:

~~~text
FT.SEARCH idx "*"
  -> returns thousands of products
  -> Java filters category/price/stock
  -> Java sorts
  -> Java takes first 20 records
~~~

Drawbacks:

- Redis sends unnecessary data over the network.
- Java wastes RAM/CPU processing results despite Search already maintaining indexes.
- If FT.SEARCH defaults to one page (e.g., 10 records), Java even **filters over an incomplete subset**, producing wrong results.
- Accurate total match counts become difficult when filtering/sorting is split between server and client.

Replace with indexed conditions and LIMIT:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' SORTBY price ASC RETURN 3 title price stock LIMIT 0 20
~~~

This pushes **indexable predicates** down to the server. However, not every Java/SQL calculation can be expressed in a Search query; for complex aggregations, JOINs, or transactions, evaluate an appropriate data engine.

### 9.2. Indexes Are Not Free

Creating an index with TEXT/TAG/NUMERIC/SORTABLE fields requires Redis Search to maintain query structures. That consumes memory and adds work when data updates.

| Design | Benefit | Cost/Trade-off |
| --- | --- | --- |
| TEXT on title/description | Keyword search, relevance ranking | Token index, text update overhead |
| TAG on category/brand | Fast label filtering | Normalization/escaping, TAG index |
| NUMERIC on price/stock | Range filtering, statistics | Index memory, valid numeric input required |
| SORTABLE on price/created_at | Proper SORTBY, possible query optimizations | Extra metadata/index; update cost on changes |
| RETURN few fields | Reduces returned payload | Clear API contract for required fields |
| Small LIMIT | Cuts payload / avoids reading excess records | Deep offsets still consume CPU |
| Index covering all Redis Hashes | Easy system-wide queries | RAM risk and accidental indexing of out-of-scope data |

Design **PREFIX** narrowly per document type/tenant instead of indexing every key with an overly broad prefix. Every field added to the schema should serve concrete queries rather than indexing every existing value by default.

### 9.3. FT.INFO, FT.EXPLAIN, and FT.PROFILE

Useful diagnostic commands on Search-enabled servers:

~~~bash
# Check metadata, document count, and indexing errors.
redis-cli -p 6379 FT.INFO idx:lab:catalog

# Inspect how the parser interprets the query expression.
redis-cli -p 6379 FT.EXPLAIN idx:lab:catalog '@category:{electronics} @price:[100 800]' DIALECT 2

# Inspect query execution profile (syntax per Redis Search support).
redis-cli -p 6379 FT.PROFILE idx:lab:catalog SEARCH QUERY '@category:{electronics} @price:[100 800]' SORTBY price ASC LIMIT 0 10
~~~

**FT.EXPLAIN** helps when AND/OR, parentheses, or wildcards produce unexpected results. **FT.PROFILE** reveals execution steps and timings; run in appropriate environments and avoid uncontrolled heavy profiling during peak traffic.

Always check **indexing status**, document counts, and indexing/field errors in your exact FT.INFO version, as metric names/formats vary across releases. A newly created index over many keys may still be building; missing initial results are not necessarily a query bug.

### 9.4. Filter Selectivity and Execution Plans

Compare two filters:

~~~text
@category:{electronics}    -> matches 60% of products
@price:[100 200]           -> matches 2% of products
~~~

**Selectivity** measures how tightly a condition narrows the document set. The Search engine can optimize iterator/filter intersections based on data and index types; developers should not assume query token order dictates physical execution order.

To improve performance:

- Use properly indexed fields and predicates instead of late filtering in Java.
- RETURN only needed fields.
- Enable SORTABLE for critical sort fields.
- Cap pageSize, offset depth, and query breadth.
- Measure on real data: match ratios, price distributions, missing-field rates, and records per tenant.
- For complex queries, profile before blindly adding indexes or altering schemas.

### 9.5. Timeouts and Partial Results

FT.SEARCH has timeout mechanisms and policies depending on version/configuration. A server may return an error when a query exceeds its time budget, or have a policy returning partial results under time limits.

Applications should distinguish:

- **Valid result with 0 matches:** the query genuinely matched no documents.
- **Syntax/field/index error:** fix query or configuration; do not blindly retry.
- **Redis-side or client-side timeout:** the query may not have completed; do not assert exact totals or complete pagination.
- **Partial results (if permitted by config):** never present as an unconditional complete list.

If exact results are required for billing or binding decisions, choose a more suitable data design/query control rather than trusting every search response as a complete snapshot.

## 10. FT.SEARCH Combined with Vector Search: Filter Placement and LIMIT

In product recommendation or semantic search systems, Redis Search can index **VECTOR** fields and use **FT.SEARCH** to combine:

1. **Metadata filters:** category, tenant, price, product status.
2. **Embedding similarity:** querying vectors near the user's question vector.
3. **Sorting by vector distance** or another ranking choice.
4. **LIMIT** to retrieve the candidate count to display.

Diagram:

~~~mermaid
flowchart LR
    A["User question"] --> B["Embedding model"]
    B --> C["Query vector (binary)"]
    D["Category/price/tenant filter"] --> E["FT.SEARCH hybrid KNN"]
    C --> E
    E --> F["Top-K candidates"]
    F --> G["Sort, RETURN, LIMIT"]
    G --> H["Results for Java/UI"]
~~~

### 10.1. Illustrative Syntax, Not a Standalone Runnable Command

A **logical pattern** for KNN queries with metadata filters:

~~~text
FT.SEARCH idx:semantic
  '(@category:{electronics} @price:[100 800])=>[KNN 20 @embedding $query_vec AS vector_distance]'
  PARAMS 2 query_vec <binary-blob>
  SORTBY vector_distance ASC
  LIMIT 0 10
  DIALECT 2
~~~

This template **does not run directly** on this lesson's Hash catalog dataset: the lab index does **not yet** have an embedding VECTOR field, and **binary-blob** represents packed bytes matching the schema's type/dimension/endianness/distance metric. For Search versions supporting vector KNN, an appropriate DIALECT is essential.

**KNN 20** selects the top 20 nearest semantic candidates (within filtered scope per engine rules), while **LIMIT 0 10** caps the current page's returned items. To paginate deeply into KNN results, increasing offset while keeping K=20 will not yield items beyond 20 candidates; account for K, filter selectivity, and query cost.

### 10.2. Filters Change Vector Search Quality and Cost

If a vector query searches near an embedding under a very narrow category filter, available candidates shrink. Depending on engine/index algorithm and selectivity, pre-filter, post-filter, or hybrid iterator strategies can heavily affect latency and recall. Never assume filter syntax carries identical cost to TEXT/NUMERIC searches.

With vector results, smaller distance usually means closer under metrics like L2/COSINE, yet **units and comparison direction** depend on metric settings; do not confuse vector distance with text relevance scores or product ratings.

When adding vector search to an API, test **recall@K, p95/p99 latency, tenant boundaries, filter accuracy, and sort order** together—not merely whether the command succeeds.

## 11. Java Client: Calling FT.SEARCH and Building Paginated APIs

The example below uses **Jedis** with Redis Search APIs, as it provides clear **Query** and **SearchResult** classes for filtering/sorting/paging. This is one Java client choice, not a rejection of Lettuce: with Lettuce, use a version-compatible Search API (if available) or client-supported module command paths, never assuming FT.SEARCH is part of core Redis across every API.

### 11.1. Inputs Should Be Structured, Not Raw Queries

Instead of letting the frontend submit a full FT.SEARCH string, an API can accept:

~~~json
{
  "category": "electronics",
  "minPrice": 100,
  "maxPrice": 800,
  "inStock": true,
  "sort": "priceAsc",
  "page": 1,
  "pageSize": 2
}
~~~

The backend validates types/ranges, verifies permissions, maps sort options to allowed fields, and constructs the **Query**. In multi-tenant systems, extract tenant from the trusted authenticated session/token rather than letting clients supply an arbitrary tenant.

### 11.2. Complete Example with Jedis

Illustrative example using common Jedis APIs (packages/overloads may vary across major versions; pin dependency versions and check JavaDocs):

~~~java
import redis.clients.jedis.JedisPooled;
import redis.clients.jedis.search.Document;
import redis.clients.jedis.search.Query;
import redis.clients.jedis.search.SearchResult;
import java.util.Set;

public final class ProductSearchExample {
    private static final String INDEX = "idx:lab:catalog";
    private static final Set<String> CATEGORIES =
            Set.of("electronics", "furniture", "home");

    private ProductSearchExample() {}

    static Query buildQuery(
            String category, long minPrice, long maxPrice,
            int page, int pageSize) {
        // Allowlist prevents user-supplied category from becoming TAG syntax.
        if (!CATEGORIES.contains(category)) {
            throw new IllegalArgumentException("Unknown category");
        }
        if (minPrice < 0 || maxPrice < minPrice) {
            throw new IllegalArgumentException("Invalid price range");
        }
        if (page < 1 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        long offset = (page - 1L) * pageSize;
        if (offset > 10_000L) {
            throw new IllegalArgumentException("Page too deep");
        }

        String filter = "@category:{" + category + "} "
                      + "@price:[" + minPrice + " " + maxPrice + "] "
                      + "@stock:[1 +inf]";

        return new Query(filter)
                .returnFields("title", "category", "price", "stock")
                .setSortBy("price", true) // true = ascending
                .limit((int) offset, pageSize);
    }

    public static void main(String[] args) {
        Query query = buildQuery("electronics", 100, 800, 1, 2);

        try (JedisPooled jedis = new JedisPooled("127.0.0.1", 6379)) {
            SearchResult result = jedis.ftSearch(INDEX, query);

            System.out.println("Total matches: " + result.getTotalResults());
            for (Document doc : result.getDocuments()) {
                System.out.println("Key: " + doc.getId());
                System.out.println("Fields: " + doc.getProperties());
            }
        }
    }
}
~~~

With the lab dataset fully indexed, **getTotalResults()** reflects three matching products, while **getDocuments()** contains at most two documents for page 1. Do not depend on iteration order of the field Map; map fields by name, check nulls/types, and construct a stable DTO.

The code deliberately restricts category via an allowlist and fixes **priceAsc**. If the API supports multiple sort modes, map an enum/allowlist to:

~~~text
priceAsc   -> SORTBY price ASC
priceDesc  -> SORTBY price DESC
newest     -> SORTBY created_at DESC
relevance  -> no SORTBY when running a TEXT query
~~~

Never allow the frontend to pass arbitrary SORTBY field names or entire Redis query strings. If categories in your domain are not safe slugs, use PARAMS/compatible escaping or normalized identifiers.

### 11.3. Edge Cases Java Must Handle Explicitly

| Case | Signal | Handling |
| --- | --- | --- |
| No matches | Total=0, empty list | Return valid empty page |
| Page beyond total matches | Total >0 while items empty | Not a Redis error; UI handles state |
| Missing price field | Document lacks returned field | Nullable DTO or treat data as schema-invalid |
| Index does not exist | Redis Error reply | Check index creation/deployment config |
| Malformed filter syntax | Redis Error reply | Fix query builder; avoid retrying invalid query |
| Timeout/network | Exception or uncertain outcome | Bounded retry policy, metrics, circuit breaker |
| Index schema changed | Old queries may error/misbehave | Compatibility testing and versioned migration |

In **Redis Cluster** environments, do not use a single-node client lacking cluster routing just because one seed endpoint works. Use a client/config compatible with Redis Search in Cluster along with proper topology handling, MOVED/ASK support, and access controls.

### 11.4. The N+1 Problem When Fetching IDs Only

If FT.SEARCH returns 20 IDs and Java calls HGETALL once per ID, it can trigger **20 round trips** (or a pipeline if properly structured). Reading the authoritative source is sometimes needed to verify latest state, yet you must account for network cost and data drift between search and fetch.

For catalog listings, **RETURNing displayable fields directly** is usually better. For sensitive data/rapidly changing permissions, re-verify against the authoritative source; a Search index does not replace authorization.

## 12. End-to-End Lab: Filtering, Sorting, and Paging Across 8 Products

This lab builds on the 8 Hashes **lab:catalog:p1001...p1008** and index **idx:lab:catalog** initialized in Section 2. Use only a lab Redis Search instance and data you control. If the index does not yet exist, run the HSET/FT.CREATE steps shown earlier, then inspect FT.INFO until documents are fully indexed before comparing counts.

### Step 1 — Check Index Status

~~~bash
redis-cli -p 6379 FT.INFO idx:lab:catalog
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" LIMIT 0 0
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" RETURN 2 title price SORTBY price ASC LIMIT 0 10
~~~

Expected, assuming only the eight lab Hashes exist: total is **8**. Ascending price order:

| Rank | Code | Product | Price |
| ---: | --- | --- | ---: |
| 1 | p1007 | Budget Mouse | 149 |
| 2 | p1001 | Wireless Mouse | 299 |
| 3 | p1005 | Desk Lamp | 350 |
| 4 | p1003 | USB-C Hub | 459 |
| 5 | p1006 | Wireless Headphones | 799 |
| 6 | p1002 | Mechanical Keyboard | 899 |
| 7 | p1004 | Office Chair | 1290 |
| 8 | p1008 | Portable Monitor | 2499 |

If counts differ, verify no other keys share the **lab:catalog:** prefix, whether the index was created before or after writes, and the indexing state.

### Step 2 — Filter by a TAG

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 3 title category price LIMIT 0 10
~~~

Expect **6** electronics documents. They are not guaranteed in price order without SORTBY. Next compare:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{furniture|home}' RETURN 3 title category price LIMIT 0 10
~~~

Expect two documents: **Office Chair** and **Desk Lamp**. The OR operator sits inside the TAG values of the same field.

### Step 3 — Add Price Range and In-Stock Filter

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 4 title category price stock SORTBY price ASC LIMIT 0 10
~~~

Expect **3** documents: p1007 (149), p1001 (299), p1006 (799). Note **USB-C Hub** falls in the price range yet has **stock=0**, so it is excluded.

### Step 4 — Practice Two Pages

~~~bash
# Page 1: offset 0, pageSize 2.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 2 title price SORTBY price ASC LIMIT 0 2

# Page 2: offset 2, pageSize 2.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 2 title price SORTBY price ASC LIMIT 2 2
~~~

Expect page 1 to return **Budget Mouse** and **Wireless Mouse**, and page 2 to return **Wireless Headphones**. Total matches remain 3 in an unchanged lab snapshot.

### Step 5 — Compare TEXT and TAG

~~~bash
# Search token mouse in TEXT fields.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" WITHSCORES RETURN 2 title price LIMIT 0 10

# Filter electronics label via TAG.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title category LIMIT 0 10

# TEXT query restricted to title.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" INFIELDS 1 title RETURN 2 title price LIMIT 0 10
~~~

The mouse query matches the two products containing **mouse** in title/description. TAG electronics matches by category rather than title words. WITHSCORES shows text relevance scores, **not** price or rating.

### Step 6 — Sort Highest Price First and Newest

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title price SORTBY price DESC LIMIT 0 3
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" RETURN 2 title created_at SORTBY created_at DESC LIMIT 0 2
~~~

Expect the priciest electronics to be **Portable Monitor**, **Mechanical Keyboard**, and **Wireless Headphones**. By created_at DESC across the dataset, the two newest records by recorded value are **Portable Monitor** and **Budget Mouse**.

### Step 7 — Mutate Data Between Pages to Observe Instability

To see how offset pagination depends on live data at query time, try:

~~~bash
# Before mutation: fetch page 1.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title price SORTBY price ASC LIMIT 0 2

# Lower one electronics product's price so it moves to the front.
redis-cli -p 6379 HSET lab:catalog:p1008 price 99

# After the index reflects the update, fetch page 2.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title price SORTBY price ASC LIMIT 2 2
~~~

Initially electronics prices were 149, 299, 459, 799, 899, 2499. Once p1008 drops to 99, the order shifts to 99, 149, 299, 459, 799, 899. While old page 1 returned p1007 and p1001, new page 2 can return **p1001** again—demonstrating duplicate results across pages. Restore data so subsequent steps remain deterministic:

~~~bash
redis-cli -p 6379 HSET lab:catalog:p1008 price 2499
~~~

### Step 8 — Inspect Metadata and Explain Query

~~~bash
redis-cli -p 6379 FT.EXPLAIN idx:lab:catalog '@category:{electronics} @price:[100 800]' DIALECT 2
redis-cli -p 6379 FT.INFO idx:lab:catalog
~~~

Compare the parsed query plan against your expected AND/TAG/NUMERIC structure. Do not try to visually read all FT.INFO output on a large cluster; focus on schema, document count, and relevant indexing errors.

### Step 9 — Clean Up Only Lab Scope

**Run only after completing the lesson and confirming ownership of the index/keys.** FT.DROPINDEX drops the index by default, **not the Hash data**, unless paired with the document-deletion option:

~~~bash
redis-cli -p 6379 FT.DROPINDEX idx:lab:catalog
redis-cli -p 6379 DEL lab:catalog:p1001 lab:catalog:p1002 lab:catalog:p1003 lab:catalog:p1004
redis-cli -p 6379 DEL lab:catalog:p1005 lab:catalog:p1006 lab:catalog:p1007 lab:catalog:p1008
~~~

Never run **FT.DROPINDEX ... DD** or **FLUSHDB/FLUSHALL** without intending data deletion; especially never on shared instances.

## 13. Common Errors and Layer-by-Layer Diagnostics

### 13.1. Separating Connection, Index, Query, and Data Errors

A screen showing "no products found" can stem from many distinct causes. Never equate every exception or empty list with "no matching products exist."

| Situation | Common Cause | How to Check |
| --- | --- | --- |
| **Unknown command FT.SEARCH** | Server lacks Redis Search or feature is disabled | Check Redis version/distribution and Search capability on endpoint |
| **Unknown index name / index not found** | FT.CREATE not run, wrong index name, connected to wrong DB/cluster | FT.INFO index, verify index config and endpoint |
| **Index has 0 docs despite existing Hashes** | PREFIX mismatch, indexing incomplete, incompatible field/data type | TYPE/HGETALL a lab key, FT.INFO indexing status |
| **Syntax error** | Mismatched parens, quotes, braces, operators, or wrong DIALECT | FT.EXPLAIN, test minimal expression then add conditions |
| **Cannot filter category** | Field is not TAG, non-canonical TAG values, or wrong escaping | FT.INFO schema, inspect key values and TAG query |
| **Numeric filter misses results** | Field not NUMERIC, unparseable value, wrong unit | Check schema, HGET price, indexing errors |
| **SORTBY errors or fails** | Field lacks SORTABLE, wrong field/alias name, unsupported type | Inspect FT.INFO and FT.CREATE schema |
| **Next page has duplicates/skips** | Offset pagination over mutated data, unstable sort ties | Keep filter/sort identical, use consistent sort key |
| **Page always returns only 10 items** | Forgot LIMIT, using default limit | Pass explicit LIMIT with controlled pageSize |
| **Total differs from item count** | Total is match count, items are bounded by LIMIT | Not a bug; read response structure properly |
| **Slow query on deep pages** | Large OFFSET, many matches, CPU-heavy SORTBY | FT.PROFILE, limit depth and evaluate scan alternatives |
| **Vector query fails** | Missing VECTOR index, wrong blob dim/encoding, unsupported dialect | Check VECTOR schema and client packing |
| **Timeout** | Overly broad query, high load, network/client timeout | Measure latency, profile, cap query and timeouts |
| **NOAUTH / NOPERM** | Missing authentication/ACLs | Fix command and key/index permissions in target env |
| **OOM** | Index/data or workload exceeds memory limit | INFO memory, index/field counts, retention, capacity policy |

### 13.2. Step-by-Step Check When a Filter Returns 0

Suppose users get empty results for:

~~~text
@category:{electronics} @price:[100 800] @stock:[1 +inf]
~~~

Do not rush to change business logic. Check sequentially:

1. Does **FT.INFO** confirm the index exists and contains documents?
2. Does query **"*"** find the dataset?
3. Does **@category:{electronics}** alone return results?
4. Does **@price:[100 800]** alone return results?
5. Does **@stock:[1 +inf]** alone return results?
6. Combine two conditions, then three, comparing document sets.
7. Run **HGETALL** on expected keys to inspect actual price/stock values.
8. Check query DIALECT, escaping, and whether indexing reflects recent writes.

If each condition succeeds individually yet their AND intersection is empty, there may simply be **no single document satisfying all three**; Search is not necessarily broken. Use FT.EXPLAIN to verify the parser interpreted the condition group properly.

### 13.3. Do Not Fix Production Indexes with Reckless Destructive Commands

Adding SORTABLE or switching TEXT to TAG may require creating a new index, altering schema, or rebuilding indexes depending on Search version capabilities. A safe process evaluates:

- Peak memory increase while old and new indexes coexist.
- Initial indexing time, write latency, and traffic impact.
- **Dual-querying/comparing** results between old and new indexes.
- API cutover point to the new index name and rollback plan.
- Behavior when documents update/delete during transition.
- Whether FT.DROPINDEX includes document deletion (**DD**), avoiding accidental loss of source data.

**Do not treat the Search index as an authoritative database independently modifying source data.** Depending on design, Hash/JSON holds source data while the index serves lookups. Transactional correctness, authorization, and business durability must still be anchored in authoritative layers.

## 14. Choosing FT.SEARCH vs. Other Redis Tools

### 14.1. Selection Matrix

| Need | Suitable Tool | Reason |
| --- | --- | --- |
| Exact Redis key known, read one field | **HGET/HMGET/GET** | No search required |
| Pre-built score-ordered list | **Sorted Set + ZRANGE** | Rank/range when set and score formula are fixed |
| Filter TEXT/TAG/NUMERIC across many docs | **FT.SEARCH** | Field indexes and query parser |
| Sort by field and paginate search results | **FT.SEARCH SORTBY LIMIT** | Ordered queries over match sets |
| Group/aggregation stats over Search docs | **FT.AGGREGATE** | Supports group/reduce pipelines |
| Iterate keys for migration/maintenance | **SCAN** | Not a content-based search engine |
| KNN over embeddings plus metadata filters | **Search VECTOR + FT.SEARCH** | Combines similarity search and indexed fields |
| SQL JOINs, multi-table transactions, strict snapshots/reports | **Appropriate analytical/relational DB** | Do not force FT.SEARCH to mimic all SQL features |

**SCAN** cannot replace FT.SEARCH in a product search API with filters/sorting/paging: SCAN iterates keys incrementally without schema-based TEXT/NUMERIC filtering, ordered results, or consistent snapshots across changing keys. Similarly, **FT.AGGREGATE** offers powerful analytical pipelines but is unnecessary when merely listing products.

### 14.2. Decision Table for Designing a Search Endpoint

| Question | Decision to Document |
| --- | --- |
| Which documents are searchable? | Index name, ON HASH/JSON, PREFIX, and permission scope |
| Which data serves keyword search? | TEXT fields, analyzer, LANGUAGE, WEIGHT |
| Which data is categorical labels? | TAG fields, ID normalization/escaping |
| Which data is numeric ranges? | NUMERIC fields, units, and valid ranges |
| What sort options can users choose? | Mode allowlist and SORTABLE fields |
| Is relevance scoring needed? | When omitting SORTBY or using custom ranking |
| How many results per page? | Max pageSize, max offset, and total reporting |
| Data changing between pages? | Accept live list or require snapshot/cursor/seek |
| Tenant/permission filters? | Application authorization, proper index, never trust raw client filters |
| Vectors needed? | VECTOR schema, embedding dimension, KNN K, and metric |
| Which target versions? | Redis Search availability, DIALECT, client compatibility |
| How are heavy queries handled? | Timeouts, profiling, quotas, caching, backpressure |

### 14.3. Error-Prone Assumptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Every Redis has FT.SEARCH." | Requires Redis Search/RediSearch or integrated Search build. |
| "HSET a new field and FT.SEARCH finds it instantly." | Field/key must be covered by index; index might still backfill or hit schema errors. |
| "TEXT and TAG are the same because both are strings." | TEXT is tokenized for full-text; TAG fits labels/categories. |
| "Having field price lets you SORTBY immediately." | Fields usually need SORTABLE declared in schema. |
| "SORTBY price still ranks by text relevance first." | Sorting by price becomes the requested primary order. |
| "Without SORTBY, order is always stable." | Never depend on implicit order for pagination. |
| "LIMIT 20 10 means page 20." | offset=20, num=10 skips the first 20 records. |
| "Returned total equals items on the page." | Total is match metadata; items are bounded by LIMIT. |
| "LIMIT 0 0 means the query does not execute." | Still executes query work to count matches; only skips returning records. |
| "Offset pages never repeat or skip." | Data/sort values can shift between calls. |
| "PARAMS skips all validation/escaping." | Still validate fields, types, permissions, bounds, and syntax. |
| "Vector KNN K=10 allows LIMIT 100 10 for page 11." | Only K candidates exist in top-K; redesign pagination/K. |
| "FT.DROPINDEX always deletes all documents." | Drops index by default; DD deletes documents—use extreme caution. |

## 15. Self-Check Questions and Design Exercises

### 15.1. Questions

1. Why might an existing Redis Hash still fail to appear in **FT.SEARCH** results?
2. In **FT.CREATE**, what is the difference between **price NUMERIC** and **price NUMERIC SORTABLE**?
3. How does **@title:mouse** differ from **@category:{electronics}** in indexing and matching?
4. Does **@price:[100 800]** include both endpoints? Write the syntax excluding exact price 100.
5. In the lab dataset, how many products satisfy **electronics + price [100,800] + stock ≥ 1**?
6. With page 1 **LIMIT 0 2** and page 2 **LIMIT 2 2** over three matches, how many items appear on each page?
7. Why can two consecutive FT.SEARCH calls for page 1 and page 2 return duplicate products despite identical SORTBY?
8. When only title and price are needed, why RETURN two fields instead of full documents?
9. In TEXT search, does **WITHSCORES** return the product's rating?
10. Should clients pass arbitrary SORTBY names, index names, and full Redis queries? Why?
11. Why does FT.SEARCH **"*"** differ from keyspace SCAN?
12. What is **FT.SEARCH LIMIT 0 0** good for and why can it still consume resources?
13. When should **FT.AGGREGATE WITHCURSOR** or a dedicated export mechanism be considered instead of very deep offsets?
14. How does KNN 20 with LIMIT 0 10 differ from KNN 10 with LIMIT 0 10?
15. If a server returns unknown command FT.SEARCH, what should you inspect first?

### 15.2. Suggested Answers

1. Index missing, prefix/schema mismatch, incomplete indexing, or invalid field data types.
2. NUMERIC enables range queries; SORTABLE adds field sorting support per Search design.
3. TEXT is tokenized/scored for relevance; TAG queries discrete labels via tag syntax.
4. Yes; use **@price:[(100 800]** to exclude 100.
5. **3**: p1007, p1001, p1006.
6. Page 1 has 2, page 2 has 1, assuming unchanged data and order.
7. New products, price changes, or sort ties shifted positions between reads.
8. Reduces network payload, decoding cost, and risk of exposing unneeded fields.
9. No; it returns the search engine's relevance score.
10. No; enforce allowlists, validation, escaping, and authorization.
11. FT.SEARCH operates on field/data indexes; SCAN iterates keys via cursor without equivalent content filtering/sorting.
12. Retrieves total match counts without returning documents, while still executing search/counting work.
13. When iterating or exporting very large result sets, avoiding deep offset cost and instability.
14. KNN 20 considers up to the top 20 nearest candidates before LIMIT returns 10; KNN 10 picks only 10, with filter/sort interactions governed by query and engine.
15. Check Redis endpoint, distribution/Search module, permissions/config, and command availability on the server—not just query syntax.

### 15.3. Practical Exercise

Design a **GET /products/search** endpoint supporting filters **q**, **category**, **minPrice**, **maxPrice**, **inStock**, **sort**, **page**, **pageSize**. Define the API contract for blank inputs, zero-result cases, tie-breaking order, deep pagination limits, and concurrent update drift. Then write at least three test suites:

- **Correct filtering:** three in-stock electronics products priced 100–800 return exact keys in exact order.
- **Validation:** category containing query operators or excessive pageSize is rejected before hitting Redis.
- **Consistency:** mutate price between fetching two pages to demonstrate and explain offset duplicates/skips.

**Conclusion:** **FT.SEARCH** queries Redis data indexed by Search using **TEXT/TAG/NUMERIC conditions**, paired with **SORTBY** for ordering and **LIMIT** for pagination. Good design goes beyond assembling a runnable query string: define proper schemas/indexes, normalize data, restrict inputs, distinguish total matches from page items, account for offset drift, and monitor performance. When combining vectors, also evaluate embeddings, KNN, filter selectivity, and DIALECT compatibility. In Java applications, prefer a query builder with explicit validation/authorization and verify behavior against your actual Redis Search version.
