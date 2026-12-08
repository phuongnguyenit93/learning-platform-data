# Combining JSON with Search Indexes When Supported in Redis

## 1. The Problem: Knowing a Key vs. Finding Documents

Redis can store profiles, products, and configurations as JSON. When an application **already knows the key name**, reading a document is straightforward: `JSON.GET product:p101 $`. However, an e-commerce system also needs to answer other questions:

- Find **keyboards** priced between 500,000 and 2,000,000 VND.
- Filter products by **brand**, in-stock status, and technical specs.
- Search text in **names/descriptions**, sorted by price or relevance score.
- Count how many products belong to each brand to populate UI filter facets.

If JSON is stored solely under individual keys, Redis does not automatically know **which keys contain `category = "keyboard"`**. Reading every key and parsing JSON in Java burns many round trips, memory, and CPU; running `SCAN` across all keys on the request path is not a scalable search strategy.

When a Redis distribution **supports both JSON processing and a compatible Search/Query Engine**, you can create a **secondary index** over selected JSON paths. Redis Search accepts field-based queries and returns matching keys/documents without forcing the application to scan the entire store.

This lesson belongs to the **JSON** chapter of the Redis module: combining data storage, key design, Java clients, performance, Redis Cluster, TTL, and security. The content applies only to environments **that actually support JSON and search**; never assume every core Redis instance has `JSON.*` or `FT.*`.

After this lesson, you will be able to:

1. Distinguish **RedisJSON**, **Redis Search/Query Engine**, and JSON text stored inside Strings.
2. Verify the actual command set, distribution, version, and ACLs before designing an index.
3. Create an index from JSONPaths using `FT.CREATE ... ON JSON ... SCHEMA`.
4. Use `FT.SEARCH` to query by TEXT, TAG, and NUMERIC; sort, paginate, and project returned fields.
5. Understand when indexes are built/updated and how key lookup differs from search.
6. Plan schemas, TTL, prefixes, tenants, sensitive data, memory budgets, and rollback strategies.
7. Write version-appropriate Java/Jedis integrations and plan fallbacks when Search is absent.

## 2. Three Data and Query Layers to Keep Separate

A system may have three independent capabilities:

| Layer | Example commands | Role | What it does **not** automatically provide |
|---|---|---|---|
| **String containing JSON text** | `SET`, `GET` | Stores bytes of a JSON document | Server does not understand JSONPath or auto-index by field |
| **RedisJSON** | `JSON.SET`, `JSON.GET` | Stores and updates documents by JSONPath | Does not auto-index to find all keys matching price/status |
| **Redis Search / Query Engine** | `FT.CREATE`, `FT.SEARCH`, `FT.AGGREGATE` | Creates indexes, searches/filters/sorts/aggregates documents | Does not replace primary JSON data, business transactions, or authorization |

Example:

~~~redis
SET app:lab:products:text:p101 '{"name":"Ban phim","price":1490000}'
TYPE app:lab:products:text:p101
~~~

This is a **Redis String**; even though the payload is valid JSON syntax, `FT.CREATE ... ON JSON` does not automatically index that String key. For Redis Strings/Hashes, Search has its own appropriate indexing mechanisms where supported; however, **`ON JSON` is designed to index RedisJSON documents**, not arbitrary JSON-formatted Strings.

Whereas:

~~~redis
JSON.SET app:lab:products:p101 $ '{"name":"Ban phim","price":1490000}'
JSON.GET app:lab:products:p101 $.price
~~~

This is a **RedisJSON document**. JSON commands access a single key by path, yet finding **all products with price in a range** still requires creating a field index when Search is supported.

### 2.1. An Index Is Not a Copy of Business Source-of-Truth Data

~~~mermaid
flowchart LR
    A["Application: JSON.SET / JSON.GET"] --> B[("RedisJSON keys")]
    B -->|"Selected paths"| C[("Search index")]
    D["Application: FT.SEARCH"] --> C
    C -->|"Matching keys/documents"| D
    D -->|"Read full details by key if needed"| B
~~~

JSON data holds the document contents. The index stores **query-serving structures** (terms, tags, numerics, metadata, etc.) based on configured fields. When documents update, the index is maintained per the engine's mechanism.

This accelerates search at the expense of extra RAM, write-time CPU, index build time, and operational complexity. **Do not index every field simply because you can.**

## 3. Prerequisite: Both JSON and Search Must Be Present

### 3.1. Do Not Infer From Version Numbers Alone

| Environment | What to verify |
|---|---|
| Redis core 6.x/7.x without modules | Typically lacks RedisJSON and RediSearch with core commands alone |
| Redis 6.x/7.x with compatible RedisJSON + Search modules | Are both `JSON.*` and `FT.*` loaded, permitted, and compatible? |
| Redis Stack | Distribution usually bundles JSON and Search; still verify endpoint runs the right image/package |
| Redis 8 or modern Redis bundles integrating these capabilities | Verify **actual commands**; never assume every build/provider/endpoint shares the same feature set |
| Redis Cloud/Enterprise, managed Redis, Redis-compatible servers | Depends on service tier, config, version, ACLs, topology, and provider-supported commands |

One host may run a core Redis container and a Redis Stack container on different ports. Seeing `redis-server --version` locally does not prove the application connects to the Search-enabled server.

Similarly, a Jedis version exposing `ftSearch()` cannot add Search to the server. **Capabilities live on the Redis endpoint**, not in the dependency name.

### 3.2. Minimal Capability Check Procedure

After authenticating to the exact endpoint with the corresponding account, inspect via `redis-cli`:

~~~redis
PING
INFO server
COMMAND INFO JSON.SET
COMMAND INFO JSON.GET
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
COMMAND INFO FT.AGGREGATE
~~~

If `COMMAND INFO` returns metadata for a command, that indicates the command is registered per server introspection; **it still does not prove the current account is permitted to execute it**. Returning nil/null for `FT.SEARCH` suggests the server has not registered the command or the endpoint/proxy does not provide that feature.

If module listing is permitted:

~~~redis
MODULE LIST
~~~

In traditional deployments, RedisJSON and Search appear as modules. In some newer distributions, integration differs from traditional module loading, so **do not rely solely on `MODULE LIST`** to conclude features exist or are absent.

When `INFO` or `MODULE LIST` returns `NOPERM`, that indicates missing introspection permission, **not** definitive proof that Search is missing. Distinguish `NOPERM` from `unknown command`.

**Test `FT.CREATE` or `JSON.SET` only on a write-authorized namespace**—never create test indexes on production prefixes of a live system.

### 3.3. Verify the Exact Features You Actually Need

If the application only queries by TAG and NUMERIC, verify `FT.CREATE`, `FT.SEARCH`, `FT.INFO`, and the corresponding JSONPaths. If aggregations, vector search, geospatial, or specialized text analyzers are needed, verify those features and version/deployment limits **separately**.

Having RedisJSON does not mean Search is present. Having Search does not mean `ON JSON`, every query syntax, or every field type required by your problem is supported. Search features vary across Redis Search/Query Engine versions.

## 4. Sample Data: Product Catalog

Suppose we use RedisJSON to cache product documents. We need to search by category, brand, price, stock, and nested attributes.

Sample document:

~~~json
{
  "id": "p101",
  "name": "Bàn phím cơ K87",
  "description": "Bàn phím cơ cho lập trình",
  "category": "keyboard",
  "brand": "Aster",
  "price": 1490000,
  "stock": 12,
  "specs": {
    "layout": "TKL",
    "switch": "brown"
  },
  "tags": ["mechanical", "compact"]
}
~~~

Contract:

| Field | JSON type | Role | Indexing choice to consider |
|---|---|---|---|
| `id` | String | Stable ID matching key | Not strictly needed in index if already looked up by key |
| `name` | String | Keyword search | `TEXT` |
| `description` | String | Full-text search | `TEXT`, can consume significant index RAM |
| `category` | String | Filter by category value | `TAG` |
| `brand` | String | Brand filter | `TAG` |
| `price` | Number | Price range filter, sort by price | `NUMERIC SORTABLE` |
| `stock` | Number | In-stock filter | `NUMERIC` |
| `specs.layout` | String | Filter by layout | `TAG` |
| `tags` | Array of String | Feature labels | Can be indexed via appropriate JSONPath when engine supports multi-value |

**Price unit is whole VND**, avoiding binary floating-point issues when representing money as floats. For financial operations or audited price changes, still maintain an authoritative transaction source and update rules.

### 4.1. Key Naming Pattern

~~~text
app:lab:products:p101
app:lab:products:p102
app:lab:products:p103
app:lab:products:p104
app:lab:products:p105

Search index:
idx:lab:products:v1
~~~

Use a dedicated prefix so the index covers **only** documents in the intended namespace. Key prefixes do not enforce tenant security on their own; for isolation, use ACLs, namespace design, and business-layer authorization checks.

## 5. Creating JSON Data in the Lab Environment

**Prerequisites:** Redis server with RedisJSON, account with `JSON.SET` permission on lab keys. The commands below are for **interactive `redis-cli` mode**, where JSON strings are wrapped in single quotes to avoid multi-layer shell escaping.

~~~redis
JSON.SET app:lab:products:p101 $ '{"id":"p101","name":"Bàn phím cơ K87","description":"Bàn phím cơ cho lập trình","category":"keyboard","brand":"Aster","price":1490000,"stock":12,"specs":{"layout":"TKL","switch":"brown"},"tags":["mechanical","compact"]}'
JSON.SET app:lab:products:p102 $ '{"id":"p102","name":"Bàn phím văn phòng B12","description":"Bàn phím có dây","category":"keyboard","brand":"Nova","price":990000,"stock":0,"specs":{"layout":"Full","switch":"membrane"},"tags":["office"]}'
JSON.SET app:lab:products:p103 $ '{"id":"p103","name":"Chuột không dây M2","description":"Chuột nhỏ gọn","category":"mouse","brand":"Aster","price":490000,"stock":30,"specs":{"layout":"NA"},"tags":["wireless"]}'
JSON.SET app:lab:products:p104 $ '{"id":"p104","name":"Bàn phím cơ Pro75","description":"Bàn phím chơi game","category":"keyboard","brand":"Aster","price":2190000,"stock":5,"specs":{"layout":"75%","switch":"red"},"tags":["mechanical","rgb"]}'
JSON.SET app:lab:products:p105 $ '{"id":"p105","name":"Màn hình 24 inch","description":"Màn hình văn phòng","category":"monitor","brand":"Nova","price":2790000,"stock":7,"specs":{"layout":"NA"},"tags":["office"]}'
~~~

Test reading a field and full document:

~~~redis
JSON.GET app:lab:products:p101 $
JSON.GET app:lab:products:p101 $.price
JSON.GET app:lab:products:p104 $.specs.layout
~~~

With `$`-prefixed JSONPath, `JSON.GET` replies can be **match arrays**, even for a single value. The client must parse the version-appropriate format.

**Important:** at this point, the JSON keys **do not yet have a search index**. Working `JSON.GET` does not mean `FT.SEARCH` can already find products.

## 6. Creating an Index with FT.CREATE ON JSON

### 6.1. General Syntax

Common Redis Search pattern when JSON is supported:

~~~redis
FT.CREATE index-name ON JSON PREFIX count prefix [prefix ...] SCHEMA path AS alias TYPE [options] ...
~~~

Components:

- `index-name`: index name, ideally namespaced and versioned.
- `ON JSON`: indexes RedisJSON documents.
- `PREFIX`: restricts the key prefixes included in the index.
- `SCHEMA`: declares the JSONPaths to index, aliases used in queries, and index types.
- `TEXT`: keyword/language search.
- `TAG`: exact label/category filtering.
- `NUMERIC`: numeric range filtering.
- `SORTABLE`: enables efficient sorting on the declared field; incurs its own memory overhead.

Exact options may vary across Search/Query Engine versions. Do not pick index types solely from JSON types: `price` is numeric so it uses `NUMERIC`; `brand` is a categorical label so it usually uses `TAG` instead of `TEXT`.

### 6.2. Index for the Product Example

~~~redis
FT.CREATE idx:lab:products:v1 ON JSON PREFIX 1 app:lab:products: SCHEMA $.name AS name TEXT $.description AS description TEXT $.category AS category TAG $.brand AS brand TAG $.price AS price NUMERIC SORTABLE $.stock AS stock NUMERIC $.specs.layout AS layout TAG
~~~

This index has the following properties:

| Declaration | Query usage |
|---|---|
| `$.name AS name TEXT` | Use `@name:...` to search words in name |
| `$.description AS description TEXT` | Use `@description:...` for full-text search |
| `$.category AS category TAG` | Use `@category:{keyboard}` for category filtering |
| `$.brand AS brand TAG` | Use `@brand:{Aster}` for brand filtering |
| `$.price AS price NUMERIC SORTABLE` | Use numeric range `@price:[min max]` and `SORTBY price` |
| `$.stock AS stock NUMERIC` | Use `@stock:[1 +inf]` for in-stock filtering |
| `$.specs.layout AS layout TAG` | Indexes a nested JSON field and queries via alias `layout` |

**Aliases** like `price` and `category` are field names in Search query syntax, distinct from JSONPaths `$.price` and `$.category`. If JSONPaths change in a new schema, version the index and client queries accordingly.

Creating the index defines the **logical index and schema config**. If matching documents already exist, the engine may perform an initial scan/backfill; for large datasets, monitor progress and do not assume all documents appear instantaneously in Search. Creating the index before loading data makes observing live updates easier in experiments.

### 6.3. Inspecting the Index After Creation

~~~redis
FT.INFO idx:lab:products:v1
FT.SEARCH idx:lab:products:v1 "*" LIMIT 0 0 DIALECT 2
~~~

`FT.INFO` provides version-dependent metadata/statistics such as indexed document count, schema fields, index size, and initial indexing progress if reported by the engine.

`FT.SEARCH ... "*" LIMIT 0 0` requests **only the total matching document count** without returning records (per supported engine syntax). The count reflects the index scope and query moment; it does not prove source documents are identical during concurrent writes/deletes.

If a command returns `Unknown Index name`, check the index name, endpoint, ACLs, and whether index creation succeeded. **Do not recreate the index repeatedly just because early search counts look low**; check indexing progress and errors first.

## 7. FT.SEARCH by TAG, NUMERIC, and TEXT

### 7.1. Filtering by TAG

To find documents in category `keyboard`:

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard}" LIMIT 0 10 DIALECT 2
~~~

Given the sample data and once indexing finishes, the logical matching IDs are **p101, p102, p104**. Result order **must not be assumed to be a stable business ordering** unless sorting is specified.

`TAG` fits category codes, brands, statuses, and normalized labels. `@field:{value}` expresses tag filtering, distinct from `TEXT` tokenization. Special characters inside tags require escaping per the query language; never concatenate unvalidated user input directly into the query string.

Brand filter example:

~~~redis
FT.SEARCH idx:lab:products:v1 "@brand:{Aster}" LIMIT 0 10 DIALECT 2
~~~

Expected products are p101, p103, p104.

### 7.2. Combining TAG with NUMERIC Ranges

Find keyboards priced from 0 to 2,000,000 VND, inclusive:

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[0 2000000]" LIMIT 0 10 DIALECT 2
~~~

Logical results are **p101** and **p102**, since p104 costs 2,190,000 VND.

Return only in-stock products using stock >= 1:

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[0 2000000] @stock:[1 +inf]" LIMIT 0 10 DIALECT 2
~~~

In the sample data, only **p101** matches; p102 has stock 0.

Search's `[min max]` syntax filters numeric fields. Do not confuse it with Sorted Set's `ZCOUNT`: both share range syntax, but Search counts/queries **documents with indexed numeric fields**, whereas `ZCOUNT` operates on scores of a single ZSet.

### 7.3. Inclusive and Exclusive Bounds for Numeric Filters

Common Search range syntax:

| Condition | Query example |
|---|---|
| Price from 1M to 2M, inclusive | `@price:[1000000 2000000]` |
| Price greater than 1M | `@price:[(1000000 +inf]` |
| Price less than 2M | `@price:[-inf (2000000]` |
| Non-negative price | `@price:[0 +inf]` |

Here, `(` **immediately precedes the bound** to denote an exclusive boundary. Never use locale-formatted thousands commas in queries; store prices consistently as **numeric units**.

For instance:

~~~redis
FT.SEARCH idx:lab:products:v1 "@price:[(1000000 2000000]" LIMIT 0 10 DIALECT 2
~~~

Matching the sample data yields p101 (1,490,000 VND). When business rules require exact currency precision, use whole integer dong rather than fractional floats and define scaling rules if needed.

### 7.4. TEXT Search

Search by product name:

~~~redis
FT.SEARCH idx:lab:products:v1 "@name:phím" LIMIT 0 10 DIALECT 2
~~~

`TEXT` undergoes Search tokenization rules (tokenization, case folding, stemming/stopwords, language settings, Unicode diacritics, etc.) depending on configuration and version. Do not assume an unaccented query `"phim"` will always match accented `"phím"`, or that every Vietnamese compound word tokenizes as the application expects.

For Vietnamese and multilingual text, build a realistic keyword test suite: accented/unaccented, compound words, spaces, short tokens, uppercase, and SKU codes. When the requirement is exact **product code** lookup, a `TAG` field or direct key lookup is usually more suitable than `TEXT`.

### 7.5. How Does TAG Differ From TEXT?

| Requirement | Appropriate field type | Example |
|---|---|---|
| Exact filter by category | TAG | `@category:{keyboard}` |
| Filter normalized brand | TAG | `@brand:{Aster}` |
| Word search in descriptions | TEXT | `@description:lap` (depends on tokenization and language) |
| Price range filter | NUMERIC | `@price:[0 2000000]` |
| Sort by price | NUMERIC + SORTABLE | `SORTBY price ASC` |

Never turn a TAG field into TEXT just to avoid escaping special characters; the two types produce **different search semantics**. Also avoid indexing a field as both TEXT and TAG unless both query modes are actually required, as indexes cost memory and write overhead.

## 8. Sorting, Limiting Results, and Selecting Returned Fields

### 8.1. Sorting by a SORTABLE Field

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard}" RETURN 3 $.name AS name $.price AS price $.brand AS brand SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

Expected order by ascending price (when data is complete and no concurrent edits occur):

1. p102 – 990,000 VND.
2. p101 – 1,490,000 VND.
3. p104 – 2,190,000 VND.

`RETURN` selects fields to return; `3` is the count of requested field expressions. `AS` sets the alias in the response. `SORTBY price ASC` uses the `price` alias declared `SORTABLE` at index creation.

If two products share the same price, tie ordering may not satisfy API stability requirements. For deterministic pagination, add tie-breakers or a sort strategy supported by your engine/version instead of relying on implicit ordering.

### 8.2. LIMIT Is Pagination, Not a Snapshot Guarantee

~~~redis
FT.SEARCH idx:lab:products:v1 "*" LIMIT 0 10 DIALECT 2
FT.SEARCH idx:lab:products:v1 "*" LIMIT 10 10 DIALECT 2
~~~

`LIMIT offset count` returns a window of results. For large stores, deep offsets can be expensive and unstable if data changes between two queries. If prices or stock change while paging, documents can shift positions, causing duplicates or skipped entries.

Cap maximum page size in the API, sort deterministically when needed, and evaluate cursor/keyset or snapshot strategies per engine capabilities and business needs.

**Never run unbounded `FT.SEARCH idx "*"`** to pull millions of documents into Java and filter locally. The entire point of an index is narrowing queries and bounding returned data.

### 8.3. Returning Fewer Fields Reduces Network Traffic

If a listing view only needs name, price, and brand, do not return full JSON containing long descriptions, specs, and internal metadata. Use `RETURN` with only needed paths/fields, or `NOCONTENT` when only keys are needed.

In practice, you can fetch matching IDs/keys first and `JSON.GET` details as needed. This two-step pattern adds a round trip and can observe mutations between search and read; decide according to API consistency requirements.

## 9. FT.AGGREGATE for Attribute Statistics

Where supported by the engine, `FT.AGGREGATE` groups and aggregates indexed documents server-side instead of pulling records into Java to group them.

Example counting keyboard products by brand:

~~~redis
FT.AGGREGATE idx:lab:products:v1 "@category:{keyboard}" GROUPBY 1 @brand REDUCE COUNT 0 AS total DIALECT 2
~~~

On the sample data, **Aster** has 2 products (p101, p104) and **Nova** has 1 (p102). Group order in the reply is not fixed without sorting.

Keep in mind:

- `FT.AGGREGATE` uses fields and pipeline/aggregation capabilities supported by the engine.
- Aggregations **do not freeze source data** while concurrent writers mutate documents.
- Computing over huge document sets still carries CPU/memory cost; consider benchmarking, limits, caching, and materialized results.
- Metrics requiring strict accuracy for billing or hard quotas should rely on authoritative transactional stores, not solely search index results.

If `FT.AGGREGATE` is unavailable in an environment, never assume `FT.SEARCH` working means aggregation works; verify separately.

## 10. Nested JSONPaths and Multi-Value Arrays

### 10.1. Indexing Nested Fields

The path:

~~~text
$.specs.layout
~~~

was declared as:

~~~text
$.specs.layout AS layout TAG
~~~

So layout can be filtered directly:

~~~redis
FT.SEARCH idx:lab:products:v1 "@layout:{TKL}" LIMIT 0 10 DIALECT 2
~~~

Expected match is p101. If a document lacks `specs.layout`, whether it is skipped or indexed depends on the engine's indexing rules. Do not assume missing fields or null values automatically behave like an empty tag.

### 10.2. JSON Arrays

Example:

~~~json
{
  "tags": ["mechanical", "rgb", "compact"]
}
~~~

When your Search version supports indexing multiple values from JSONPath, you can consider a schema field like:

~~~text
$.tags[*] AS tags TAG
~~~

and query:

~~~text
@tags:{mechanical}
~~~

However, **array indexing, multi-value field types, and return shapes depend on Search version and DIALECT**. Test against your actual endpoint and check version documentation before deploying multi-value schemas to production.

Never mutate an active index's schema casually just to add `tags[*]`. Create a new index version during migration, benchmark memory cost, monitor existing document backfilling, and verify queries.

### 10.3. NULL, Missing, and Mismatched Types

JSON may contain:

~~~json
{"price": null, "category": "keyboard"}
~~~

or omit `price` altogether. A `NUMERIC` field cannot turn `null`, formatted strings like `"1.000.000"`, or objects into valid numbers. The index may skip the field or record an indexing error per engine mechanics.

Enforce rules at the business layer:

- `price` must be a JSON Number in VND, not a string with thousands separators.
- `category` must be a normalized tag.
- `stock` must be a non-negative integer if representing inventory count.
- Missing fields and nulls must carry clear semantics; APIs should not default them to `0` if misleading to business logic.

## 11. JSON Updates and Index Lifecycle

### 11.1. Updating an Indexed Field

Update p101's price in the lab:

~~~redis
JSON.SET app:lab:products:p101 $.price 1750000
JSON.GET app:lab:products:p101 $.price
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[1700000 1800000]" LIMIT 0 10 DIALECT 2
~~~

Once the engine applies the update per its implementation, p101 matches the new price range. Note that updating the price does not create a new product; the same key continues representing the same entity.

If a document is deleted:

~~~redis
DEL app:lab:products:p103
~~~

The index must also reflect that the source key no longer exists per the engine's index maintenance mechanism. Verify when Search results reflect changes under load, index initialization, restarts, or failovers; never promise stronger read-after-write guarantees than the actual engine and architecture deliver.

### 11.2. Initial Indexing Can Take Time

When creating an index over a prefix that already holds many documents, the engine may need to **scan/backfill existing keys** in the background. Before declaring rollout complete, inspect `FT.INFO` or progress/indexing-error metrics (per version).

Never compare index count solely against `DBSIZE` to claim data is missing: a Redis database holds many key types, while an index covers only matching prefixes and schema-valid documents. Conversely, an index count lower than expected may stem from wrong key types, prefixes, paths, or indexing errors—not just lag.

### 11.3. Changing the Index Schema

Suppose a new version needs `$.rating AS rating NUMERIC`. Options to consider:

- Use schema-alter commands if supported by your Search version, with verified reindexing behavior for existing records.
- Or **create a new index** `idx:lab:products:v2` with the complete schema so v1 keeps serving queries while v2 builds.
- Compare document counts, sample queries, latency, RAM, and error counts before switching traffic to v2.
- Switch via feature flag/config while preserving a rollback path.
- Drop the old index after the rollback window closes and no clients depend on it.

Do not assume `FT.ALTER` in every Search version automatically backfills every new field identically. For critical migrations, test against your actual distribution; rebuilding a versioned index under control is often more predictable.

### 11.4. Dropping an Index Differs From Deleting Documents

To remove a test index:

~~~redis
FT.DROPINDEX idx:lab:products:v1
~~~

In Search versions supporting this syntax, **`FT.DROPINDEX` without `DD`** deletes the index without intentionally deleting source documents. Verify exact behavior in your environment.

**Avoid `FT.DROPINDEX index DD` if you only want to drop the index**: depending on command/version, `DD` instructs Redis to delete the documents associated with the index, risking real data loss. Use it only under an approved data-deletion plan after reviewing the key scope.

Likewise, never use `FLUSHDB`, `FLUSHALL`, or `KEYS *` to clean up a test index on a shared system.

## 12. TTL and Accuracy of Search Results

JSON documents can have **key-level** TTL:

~~~redis
EXPIRE app:lab:products:p101 3600
TTL app:lab:products:p101
JSON.GET app:lab:products:p101 $.price
~~~

Once the key expires, the document is no longer present for querying. The index updates alongside key lifecycle; however, a document appearing in Search right before TTL expiry does not guarantee it still exists when the application runs `JSON.GET` moments later.

API design should handle:

1. Search returns a document/key.
2. The key expires or changes before the application fetches details.
3. `JSON.GET` returns nil or a newer value than Search saw.
4. The application treats it as stale/missing per contract rather than immediately reporting “Redis Search is broken”.

If a catalog is a cache rebuildable from a database, short TTLs are fine. If RedisJSON is a **critical primary store**, address durability, backups, AOF/RDB, replication, and failover—not just indexing.

**Never use a Search index as the source of truth for inventory during concurrent checkout.** Querying `@stock:[1 +inf]` is only for discovery; actual ordering must check and decrement inventory in an authoritative business transaction.

## 13. Redis Cluster, Distribution, and Multi-Tenancy

### 13.1. JSON Keys and Search Indexes Do Not Share Transaction Semantics

`JSON.GET`/`JSON.SET` typically operate on one key. A Search index queries across many documents and keys and, in Search distributions supporting clustering, uses its distributed search mechanism.

**Never assume a Redis Cluster supporting `JSON.GET` automatically supports distributed Search indexes.** Verify the distribution, topology, and Search/Query Engine deployment in your actual environment.

Considerations:

- The engine must be deployed compatibly with the shard/cluster topology.
- Indexes are managed by the distribution's Search subsystem, not as simple Redis keys you can `GET`.
- Search load can either fan out or create hotspots depending on data, indexes, queries, and shards.
- During failover/resharding, verify index recovery, availability time, and result completeness.
- Test using the exact cluster client/endpoint the application will use; never test on standalone and extrapolate to a cluster.

### 13.2. Prefixes and Tenant Isolation

Example key organization:

~~~text
app:tenant:t42:products:p101
app:tenant:t42:products:p102
app:tenant:t77:products:p201
~~~

Creating an index with prefix `app:tenant:` includes documents from **multiple tenants**. Filtering by a `tenantId` field in queries may be insufficient as a security boundary if the application ever omits the filter, especially when users influence complex queries.

For strict isolation, consider per-tenant namespaces/indexes, command/key permissions, application-gateway authorization, and database/network isolation as required. **Never rely on a single query TAG condition as the sole security boundary** for sensitive data.

### 13.3. Never Use Query Strings as ACLs

API inputs may contain Search query language special characters. For example, an unvalidated `category` string can alter query logic if concatenated directly:

~~~text
query = "@category:{" + userInput + "}"
~~~

Instead:

- Apply allowlists for category/brand enums whenever possible.
- Validate numeric min/max bounds against business limits.
- Escape or parameterize inputs using APIs/query dialects supported by your engine/client.
- Enforce tenant and document permissions **outside** the query text.
- Bound query length, filter count, page size, and execution timeouts.

Even properly escaped queries can impose heavy load if broad wildcards or deep pagination are allowed. Control resource consumption, not just syntax.

## 14. Java/Jedis: Controlled Search Integration

### 14.1. Java Clients Require Both API Support and Server Capability

In Java, you can use Jedis or a compatible Redis library offering Search APIs. Exact signatures change across versions; the example below uses a **familiar Jedis Search API pattern**:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.search.Query;
import redis.clients.jedis.search.SearchResult;

public class ProductSearchExample {
    private static final String INDEX = "idx:lab:products:v1";

    public static void main(String[] args) {
        // Run only when Redis server supports FT.SEARCH and INDEX exists.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String expression =
                "@category:{keyboard} @price:[0 2000000] @stock:[1 +inf]";

            Query query = new Query(expression).limit(0, 10);
            SearchResult result = jedis.ftSearch(INDEX, query);

            System.out.println("Matched: " + result.getTotalResults());
            // Iterate documents using your Jedis version's API,
            // extract only fields needed for DTO, never assume all fields always exist.
        }
    }
}
~~~

**Version note:** packages, overloads, `Query` methods, result types, and Jedis APIs vary across library generations. This snippet shows the query flow, not a compilation guarantee across every version. Check your actual dependency and run integration tests against a Search-enabled Redis instance.

If the server lacks Search, adding a dependency with `ftSearch` **will not fix** `unknown command 'FT.SEARCH'`.

### 14.2. Never Concatenate Raw User Data Into Queries

Suppose the application receives `category` and `maxPriceVnd`:

~~~java
String category = requestCategory; // API input: must be validated.
long maxPriceVnd = requestMaxPrice;

// Use enum/allowlist to prevent query injection.
if (!java.util.Set.of("keyboard", "mouse", "monitor")
        .contains(category)) {
    throw new IllegalArgumentException("Invalid category");
}

if (maxPriceVnd < 0 || maxPriceVnd > 100_000_000L) {
    throw new IllegalArgumentException("Invalid price range");
}

String expression = "@category:{" + category
    + "} @price:[0 " + maxPriceVnd + "]";
~~~

Allowlisting keeps this example simple; for free-form `TEXT` searches or `TAG` values with special characters, use engine/client-supported escaping or parameter binding instead of ad-hoc custom escaping rules.

Cap query complexity, timeouts, page sizes, and result counts, and keep sensitive data out of logs. Filter Search results through authorization checks before returning them to users.

### 14.3. DTOs and Data Access Layer

A clean Java architecture:

~~~text
ProductSearchService
    |
    +-- checkSupportedCapabilities()
    |
    +-- validateFilters()
    |
    +-- SearchRepository.ftSearch(index, query)
    |
    +-- mapHitsToProductSummary()
    |
    +-- verifyAuthorizationAndHydrateIfNeeded()
    |
    +-- returnPaginatedResponse()
~~~

If the application only needs a product summary list, construct a minimal DTO such as `id`, `name`, and `price`. Do not serialize internal fields into the API solely because the index contains them.

For product details, you can call `JSON.GET` by key. Handle keys that expired or changed between search and lookup.

## 15. When JSON or Search Is Unavailable: Alternatives

Search is not always necessary. Options depend on server capabilities and access patterns:

| Actual capability | Viable option | Trade-offs |
|---|---|---|
| Core Redis Strings only | Store JSON text via `SET`/`GET`; look up by ID or app-managed indexes | No server-side field full-text search |
| Redis Hash available | Store flat fields; build manual Set/Sorted Set indexes by category/price only if truly needed | Must keep data and secondary index keys consistent |
| RedisJSON without Search | Use `JSON.SET`/`JSON.GET` by key; retrieve ID lists from primary store | No `FT.SEARCH` over documents |
| Search without `ON JSON` | Index Hashes if supported by distribution, or adjust schema | Cannot index JSONPaths directly as shown |
| Both JSON and Search | Use `FT.CREATE ON JSON` with bounded schemas | Costs index RAM, CPU, and operational effort |
| Complex query/transaction needs | Use an appropriate database/search engine as primary store | Requires cache/search sync and data governance |

**Manual indexes on Redis Sets**, such as a Set `category:keyboard:product-ids`, can return keyboard IDs accurately, but price filtering requires an extra Sorted Set or another query mechanism. Every update to category/price must update both data and index keys via transactions or reconciliation; Redis does not keep manual index keys synchronized automatically.

If the application requires complex multi-filter queries, facets, relevance ranking, rich multilingual analysis, or complex analytics, evaluate a dedicated search engine or database instead of emulating everything via `SCAN`/Sets.

**Never fall back silently to `SCAN` across all keys on every request.** At scale, this produces high p99 latency and inconsistent results while keys mutate.

## 16. Index Cost, Monitoring, and Benchmarking

### 16.1. Why Does Search Consume Extra RAM?

A single small JSON document can generate many index entries:

- `TEXT`: terms/tokens, posting lists, and related structures.
- `TAG`: tag → document set mappings.
- `NUMERIC`: structures supporting range queries and sorting.
- `SORTABLE`: extra metadata/storage needed for sorting.
- Index, document, and path metadata.

Thus total system memory is never just JSON bytes. Adding many indexed fields can increase total RAM substantially compared to storing String JSON alone. There is no universal rule like “an index only adds 10% of JSON size” across all workloads.

Useful measurements:

~~~redis
FT.INFO idx:lab:products:v1
INFO memory
INFO commandstats
INFO clients
SLOWLOG GET 10
~~~

`FT.INFO` reports engine index statistics; `INFO memory` reports Redis instance memory; `SLOWLOG` records server commands exceeding the execution-time threshold, **excluding** Java connection-pool wait and network time.

### 16.2. Benchmarking Against Realistic Workloads

| Metric group | Example checks |
|---|---|
| Document count | 10,000, 100,000, 1,000,000 JSON docs with representative size distribution |
| Index size | RAM and metadata after creating minimal schema, then adding fields one by one |
| Build time | Time until index ready, progress, and errors scanning existing data |
| Query latency | p50/p95/p99 for TAG, NUMERIC, TEXT, sort, and aggregate |
| Write cost | `JSON.SET` throughput/latency with vs. without the index |
| Network | Bytes returned with narrow `RETURN` vs. full documents |
| TTL/lifecycle | Behavior when keys expire/delete, or writes happen during index build |
| Cluster | Query and data distribution across shards, failover/resharding |
| Resource limits | Memory pressure, eviction, timeouts, slow queries |
| Accuracy | Cross-check Search vs. primary data source, missing/error handling |

Benchmark with the same dataset and queries in a representative environment. If adding an index speeds up search from seconds to tens of milliseconds yet severely slows hot write paths, evaluate **the entire workload**, not one flattering latency number.

### 16.3. Criteria for Considering an Index “Ready”

A rollout plan may require:

1. Server and ACLs fully support all required commands.
2. Index v2 is created, with no substantial backfill remaining and no unresolved indexing errors.
3. Document counts and sample queries reconcile against JSON/database sources.
4. p95/p99, RAM, read/write throughput, and replication stay within thresholds.
5. Critical queries (TAG/NUMERIC/TEXT, sort, JSONPath) pass integration tests.
6. A feature flag can switch queries back to the old index or interim fallback if capabilities are missing.
7. The rollback plan does not require deleting source data.

Never equate “`FT.CREATE` returned OK” with “the index is fully built and ready for production traffic”.

## 17. Common Errors and Diagnostics

| Symptom | Possible cause | Check |
|---|---|---|
| `unknown command 'FT.CREATE'` | Server lacks Search or wrong endpoint/proxy | `COMMAND INFO FT.CREATE`, check distribution |
| `unknown command 'JSON.SET'` | Server lacks JSON support | Check JSON capability independently of Search |
| `NOPERM` | ACL disallows command/index/key | Check permission policy; do not assume missing module |
| `Unknown Index name` | Wrong index name, not created, or connected to wrong Redis | `FT.INFO`, endpoint, and app config |
| Query returns 0 despite `JSON.GET` finding data | Wrong prefix/index/schema/path, document not indexed yet, wrong filter | `FT.INFO`, check document and field types |
| Search returns fewer documents right after `FT.CREATE` | Backfill incomplete or indexing errors occurred | Monitor indexing progress and errors |
| `@price:[...]` fails to match | Field not indexed NUMERIC, stored as String/null, wrong unit | Inspect JSON schema and index definition |
| `@category:{...}` fails to match | Missing/non-normalized TAG, unescaped special characters | Check alias, document, and tag value |
| Accented Vietnamese search behaves unexpectedly | Tokenization/normalization/analyzer mismatch | Test real Vietnamese terms and Search config |
| Pagination duplicates/skips items | Unstable sort or documents mutated between pages | Design stable sort/pagination and consistency SLA |
| Key from Search expired by the time `JSON.GET` runs | Race between search and detail lookup | Handle nil/missing and refresh |
| Index consumes excessive RAM | Too many fields, long TEXT, SORTABLE, overlapping indexes | `FT.INFO`, benchmark minimal schema |
| `FT.DROPINDEX ... DD` wipes documents | Used drop variant that deletes documents | Never pass `DD` when only removing the index |
| Works in staging, fails in production | Different image, feature plan, ACLs, or topology | Run capability checks per environment |
| Results leak another tenant's data | Overbroad index/prefix, missing authorization | Review tenant boundaries and app-layer permissions |

## 18. Hands-On Exercises

Run only on a **dedicated practice Redis** and the `app:lab:` prefix. Exercises using `FT.CREATE`/`FT.DROPINDEX` require a server with both JSON and Search; never install modules or toggle features in production.

### Exercise 1 — Capability Check

~~~redis
PING
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
COMMAND INFO FT.AGGREGATE
MODULE LIST
~~~

**Task:** record which commands work for the current account and distinguish `unknown command`, `NOPERM`, missing server feature, and missing introspection permission. Explain why having `JSON.GET` alone does not prove Search is supported.

### Exercise 2 — Store JSON and Create Index

Use the five products from Section 5, then create index `idx:lab:products:v1` with `FT.CREATE ... ON JSON` from Section 6.

**Task:** inspect `FT.INFO` and verify the index registers all documents once build settles. Explain the roles of `PREFIX`, `SCHEMA`, JSONPath, alias, and `SORTABLE`.

### Exercise 3 — Filter by Category and Price

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard}" LIMIT 0 10 DIALECT 2
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[0 2000000]" LIMIT 0 10 DIALECT 2
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @stock:[1 +inf]" LIMIT 0 10 DIALECT 2
~~~

**Task:** identify the returned IDs on the sample data. Explain why filtering by TAG/Numeric avoids downloading all JSONs to Java; contrast with key-based `JSON.GET`.

### Exercise 4 — Sorting and Limiting Responses

Run the keyboard category query with `SORTBY price ASC`, `LIMIT 0 2`, and `RETURN` for only name/price/brand.

**Task:** compare the reply with default `FT.SEARCH` and note the pagination hazard when a product changes price mid-query.

### Exercise 5 — Updating JSON After Indexing

~~~redis
JSON.SET app:lab:products:p101 $.price 1750000
FT.SEARCH idx:lab:products:v1 "@price:[1700000 1800000]" LIMIT 0 10 DIALECT 2
JSON.GET app:lab:products:p101 $.price
~~~

**Task:** explain why JSON field updates must be reflected in the index, and how to handle an index still backfilling or races between query and lookup.

### Exercise 6 — Designing an Index for Nested JSON

Given document:

~~~json
{
  "id": "course-42",
  "title": "Redis cho Java",
  "level": "intermediate",
  "priceVnd": 1200000,
  "metrics": {"learners": 350},
  "tags": ["redis", "java"]
}
~~~

Choose appropriate TEXT/TAG/NUMERIC fields, aliases, and JSONPaths to support searching by title, filtering by level, price range, and minimum learners. If indexing the `tags` array, state the version's multi-value support requirements and how to verify them.

### Exercise 7 — Handling Missing Search Support

A project's managed Redis supports `JSON.GET` yet returns `unknown command 'FT.SEARCH'`. Propose solutions using a primary database/search engine or manual Redis Set/Sorted Set indexes for narrow-scope queries.

**Task:** describe how to keep data and secondary indexes consistent, avoid full-keyspace `SCAN` per request, and avoid attempting to enable features unsupported by the provider.

### Exercise 8 — Schema v2 Rollout and Rollback

You need to add `rating`, index tags inside `tags[*]`, and change Vietnamese text rules. Outline the roadmap to create index v2, benchmark/backfill, run canary traffic, verify tenant authorization, flip feature flags, and drop v1 using `FT.DROPINDEX` without `DD`.

## 19. Self-Check Questions

1. Why is `JSON.GET key $.price` insufficient to find all keys priced under 2 million?
2. Are RedisJSON and Redis Search the same capability? When do you need both?
3. How does `FT.CREATE ... ON JSON` differ from storing JSON text via `SET`?
4. What are the roles of `PREFIX`, `SCHEMA`, `AS`, and `SORTABLE`?
5. When should you pick TAG, TEXT, or NUMERIC fields?
6. Does `FT.SEARCH` guarantee all documents currently being backfilled already appear in results?
7. What query syntax filters `category = keyboard` and `price` between 0 and 2 million?
8. Why should VND prices be stored as integers with explicit units?
9. Does `FT.SEARCH ... LIMIT` guarantee stable pagination when price/stock changes?
10. Why don't Search indexes automatically enforce tenant boundaries and business access permissions?
11. What declaration is required to index a nested field like `specs.layout`?
12. Before indexing a multi-value JSON array, what must you verify?
13. What can happen if a key's TTL expires after Search but before `JSON.GET`?
14. Is having JSON in core Redis Cluster enough to claim distributed Search is supported?
15. How does `FT.DROPINDEX idx` differ from the variant with `DD`?
16. Why don't `redis_version` or Jedis having Search APIs prove the server supports Search?
17. When should you use a dedicated database/search engine instead of Redis Search?
18. Which metrics must be measured when adding a new secondary index?

**Key takeaway:** RedisJSON lets you manipulate documents **when you know the key**; Search/Query Engine lets you find **keys/documents matching criteria** via secondary indexes. Use `FT.CREATE ... ON JSON` only after **server, distribution, ACLs, and syntax are verified**. Design indexes around real queries, pick TEXT/TAG/NUMERIC appropriately, restrict prefixes/tenants and responses, budget RAM/write overhead, and manage index lifecycles. Search indexes do not replace transactions, authoritative data stores, or authorization checks; migrations require backfills, reconciliation, feature flags, and rollbacks that never delete source documents.
