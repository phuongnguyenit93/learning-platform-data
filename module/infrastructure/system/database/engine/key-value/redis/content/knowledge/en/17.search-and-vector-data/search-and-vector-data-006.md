# FT.AGGREGATE and Data Aggregation in Redis

In an online learning platform, finding a course by name is a **search** problem; however, questions such as "how many paid orders are in each category?", "what is the revenue per category?", or "which student spent the most?" are **aggregation** problems. Redis provides `FT.AGGREGATE` inside **Redis Search / Redis Query Engine** to filter indexed documents and process them through a *pipeline* of loading attributes, computing expressions, grouping, reducing, sorting, and limiting results.

`FT.AGGREGATE` is useful for live analytics directly over Redis Hash or RedisJSON data—such as learning dashboards, orders, product reports, operational metrics, and metadata analysis alongside searched documents. However, it **does not create indexes automatically, replace transactional databases, arbitrarily join keys, or turn Redis into an unbounded analytical data warehouse**.

This lesson belongs to the **Search and Vector** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. We focus on `FT.AGGREGATE`, from syntax and test fixtures to `GROUPBY`/`REDUCE`, `LOAD`/`APPLY`/`FILTER`, `SORTBY`/`LIMIT`, cursors, Java clients, operational cost, and its relationship with search/vectors. The goal is to be able to **write, explain, predict, and verify** the output of an aggregation query rather than merely copying commands.

## 1. Prerequisites: FT.AGGREGATE Is Not in Every Redis

`FT.AGGREGATE` belongs to **Search/Query Engine capabilities**. Across different Redis versions/distributions, this capability may come from Redis Stack/RediSearch or be integrated in newer Redis releases. A Redis server providing only core commands `GET`, `HGETALL`, and `SCAN` does not inherently recognize `FT.AGGREGATE`.

Verify on the **exact Redis server** your application connects to:

```redis
PING
INFO server
COMMAND INFO FT.CREATE
COMMAND INFO FT.AGGREGATE
COMMAND INFO FT.CURSOR
```

| Check | What to Verify |
| --- | --- |
| `INFO server` | **Server** version, not just `redis-cli` version |
| `COMMAND INFO FT.AGGREGATE` | Whether the command is exposed by the server |
| `FT.CREATE` | Whether indexes can be created before aggregating |
| Redis ACL | Whether the account has permissions to create indexes, search, and read data |
| Java client | Whether Jedis/Lettuce/Spring Data Redis exposes matching APIs or generic command execution |

If encountering `ERR unknown command 'FT.AGGREGATE'`, first check Search capabilities on the running Redis instance rather than only upgrading Java code. If the command exists but is permission-denied, resolve ACLs through proper operational channels; **never grant admin privileges in production casually**.

For consistent hands-on practice, this lesson uses a standalone **Redis Stack Server** container with Search capabilities and full lab permissions. Never create test indexes or delete test data on a shared Redis instance.

## 2. How Does FT.SEARCH Differ from FT.AGGREGATE?

Suppose eight orders are stored as Redis Hashes. `FT.SEARCH` primarily returns matching documents, whereas `FT.AGGREGATE` transforms matching documents into **aggregated summary rows**.

| Need | Suitable Option | Typical Output |
| --- | --- | --- |
| Find individual paid orders | `FT.SEARCH` | Document IDs and attributes |
| Count orders per category | `FT.AGGREGATE ... GROUPBY ... COUNT` | One row per category |
| Sum order amounts per category | `FT.AGGREGATE ... SUM` | Summed amount per group |
| Compute order value from two fields | `FT.AGGREGATE ... APPLY` | Derived attribute |
| Filter groups exceeding a total threshold | `FT.AGGREGATE ... FILTER` **after GROUPBY** | Groups passing condition |
| Find documents semantically via vectors | Query on appropriate VECTOR index | Matches and similarity/distance |

An `FT.AGGREGATE` query begins by **matching documents via a Search query**, then executes aggregation stages. It **cannot perform GROUP BY across arbitrary Redis keys** without a suitable Search index.

```mermaid
flowchart LR
    H["Redis Hash / JSON documents"] --> I["FT.CREATE index"]
    I --> Q["Base query: tenant, status, category..."]
    Q --> L["LOAD / APPLY / FILTER"]
    L --> G["GROUPBY + REDUCE"]
    G --> S["SORTBY / LIMIT or WITHCURSOR"]
    S --> R["Aggregated results for Java API"]
```

**Terminology:** a *document* is an indexed Hash/JSON key; a *row* is a record flowing through the pipeline; a *group* is a set of rows sharing grouping attribute values; a *reducer* is an aggregation function such as count, sum, or average.

## 3. Syntax and Pipeline Stages

Common structure:

```text
FT.AGGREGATE index query
  [LOAD n @field ...]
  [APPLY "expression" AS alias]
  [FILTER "predicate"]
  [GROUPBY n @property ...
      REDUCE function nargs [@argument ...] AS alias
      [REDUCE ...]]
  [SORTBY n @property [ASC|DESC] ... [MAX number]]
  [LIMIT offset count]
  [WITHCURSOR COUNT read_size MAXIDLE milliseconds]
  [PARAMS nargs name value ...]
  [DIALECT version]
```

This is a **readable reference format**, not a multiline command for `redis-cli`. Hands-on sections place **each command on a single line** for easy copying into the CLI.

| Component | Meaning | Common Pitfall |
| --- | --- | --- |
| `index` | Created Search index name | Not a Hash/JSON key name |
| `query` | Initial document filter in Search syntax | `*` selects all documents in index, easily too broad |
| `LOAD` | Loads document attributes into pipeline | Too many fields/rows increase load |
| `APPLY` | Computes a new attribute per row | Must specify alias and valid expression/types |
| `FILTER` | Keeps rows satisfying expression at that pipeline stage | Not an indexed filter like the base query |
| `GROUPBY` | Groups by one or more attributes | `GROUPBY 0` merges everything into one group |
| `REDUCE` | Computes COUNT, SUM, AVG, MIN, MAX... | Wrong `nargs` or missing alias causes syntax error |
| `SORTBY` | Sorts resulting rows/groups | Sorting large result sets consumes memory |
| `LIMIT` | Returns a slice of output | Does not reduce preceding GROUPBY work to O(1) |
| `WITHCURSOR` | Reads results in batches via server-side cursor | Must iterate to completion or release cursor |
| `DIALECT` | Selects query syntax/features per version | Do not assume all servers share the same default dialect |

**Important:** the pipeline is an ordered sequence. `APPLY` can compute `@line_total` for downstream `GROUPBY`/`REDUCE`; `FILTER` before GROUPBY differs from `FILTER` after GROUPBY. `LOAD` brings source attributes in before stages that reference them—do not arbitrarily place `LOAD` after grouping/reduction. `DIALECT` typically appears at the end of the command.

## 4. Creating an Index and Lab Dataset with Hand-Verified Totals

To verify an aggregation query, use a small dataset with precomputed totals. We will use **8 orders** across two tenants, including one unpaid order to test filtering.

| Order | Tenant | Category | Status | Student | Unit Price (`amount`) | Quantity (`quantity`) | Rating |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| 1 | acme | redis | paid | s7 | 100 | 2 | 5 |
| 2 | acme | redis | paid | s8 | 150 | 1 | 4 |
| 3 | acme | java | paid | s7 | 80 | 1 | 5 |
| 4 | acme | java | pending | s9 | 120 | 1 | 3 |
| 5 | acme | redis | paid | s9 | 120 | 3 | 4 |
| 6 | acme | java | paid | s10 | 200 | 2 | 4 |
| 7 | beta | redis | paid | s11 | 999 | 1 | 1 |
| 8 | acme | java | paid | s8 | 60 | 2 | 5 |

From this data:

- Tenant `acme` has **7** orders: **6 paid** and **1 pending**.
- The six `acme + paid` orders split evenly: **3 redis, 3 java**.
- Sum of `amount` column by category: `redis = 370`, `java = 340`.
- When each order computes `line_total = amount × quantity`: `redis = 710`, `java = 600`, total **1,310**.
- Each category has 3 distinct students; all 6 paid orders span **4 distinct students** (`s7, s8, s9, s10`).

### 4.1. Creating the Search Index over Hashes

Run the command below in a Search-capable Redis CLI:

```redis
FT.CREATE idx:lab:orders ON HASH PREFIX 1 lab:aggr:order: SCHEMA tenant TAG SORTABLE status TAG SORTABLE category TAG SORTABLE student TAG SORTABLE amount NUMERIC SORTABLE quantity NUMERIC SORTABLE rating NUMERIC SORTABLE
```

Explanation:

- `idx:lab:orders` is the **index name**, not a Redis Hash of the same name.
- `ON HASH` indexes Hash documents. Search can also index JSON via `ON JSON` and JSONPath schemas.
- `PREFIX 1 lab:aggr:order:` matches only keys starting with this lab prefix.
- `TAG` serves exact-match identity/status fields like `@tenant:{acme}`; `NUMERIC` serves numbers.
- `SORTABLE` keeps attributes readily available in the pipeline for sorting/grouping/reducing with lower read cost, at the trade-off of **higher index memory**.

Production indexes do not need `SORTABLE` on every field in every application: enable it only for real query needs. The lab enables `SORTABLE` broadly so aggregation steps remain easy to observe without missing-property errors.

### 4.2. Loading the Eight Hashes

```redis
HSET lab:aggr:order:1 tenant acme status paid category redis student s7 amount 100 quantity 2 rating 5
HSET lab:aggr:order:2 tenant acme status paid category redis student s8 amount 150 quantity 1 rating 4
HSET lab:aggr:order:3 tenant acme status paid category java student s7 amount 80 quantity 1 rating 5
HSET lab:aggr:order:4 tenant acme status pending category java student s9 amount 120 quantity 1 rating 3
HSET lab:aggr:order:5 tenant acme status paid category redis student s9 amount 120 quantity 3 rating 4
HSET lab:aggr:order:6 tenant acme status paid category java student s10 amount 200 quantity 2 rating 4
HSET lab:aggr:order:7 tenant beta status paid category redis student s11 amount 999 quantity 1 rating 1
HSET lab:aggr:order:8 tenant acme status paid category java student s8 amount 60 quantity 2 rating 5
```

Once data is indexed, verify:

```redis
FT.INFO idx:lab:orders
FT.SEARCH idx:lab:orders '@tenant:{acme} @status:{paid}' LIMIT 0 10 DIALECT 2
```

The Search query matches **6 documents** for tenant `acme` and status `paid`. It **excludes** order 4 (`pending`) and order 7 (tenant `beta`). `FT.INFO` shows index stats; right after ingestion, distinguish environment-specific indexing lag from data errors.

**Safety note:** all create/delete commands here are for a private lab Redis instance. In production, use only reviewed index names and prefixes, never accidentally indexing the entire keyspace.

## 5. GROUPBY and REDUCE COUNT: Counting by Group

Start with the simplest question: how many paid orders exist per category?

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @orders DESC LIMIT 0 10 DIALECT 2
```

How to read the command:

1. `idx:lab:orders`: selects the created index.
2. `'@tenant:{acme} @status:{paid}'`: selects the exact **6** matching documents.
3. `GROUPBY 1 @category`: groups by **one** attribute, `category`.
4. `REDUCE COUNT 0 AS orders`: counts rows per group; `COUNT` **takes no field argument**, hence `nargs = 0`.
5. `SORTBY 2 @orders DESC`: sorts descending by column `orders`. The **2** counts the sort specification tokens (`@orders` and `DESC`), not the number of groups.
6. `LIMIT 0 10`: returns up to 10 rows starting at offset 0.

Business result:

| category | orders |
| --- | ---: |
| redis | 3 |
| java | 3 |

Because both counts tie, **order between the two groups is not guaranteed** when sorting solely by `orders`. If UI stability is required, add a tie-break criterion:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 4 @orders DESC @category ASC LIMIT 0 10 DIALECT 2
```

With tied counts, ascending category order places `java` before `redis`. Never rely on default GROUPBY ordering for stable pagination.

### An Aggregation Result Has a Different Shape from FT.SEARCH

`FT.AGGREGATE` typically returns a **result row count** at the start of the reply followed by attribute-value rows. After GROUPBY, each row represents **one group**, no longer an individual order.

Conceptual illustration:

```text
2 rows:
  {category: "java",  orders: "3"}
  {category: "redis", orders: "3"}
```

Numeric values may be surfaced by client libraries as strings inside rows. Parse and check data types rather than assuming every reducer returns a Java `long` directly.

## 6. SUM, AVG, MIN, MAX, and COUNT_DISTINCT

With one GROUPBY, you can chain **multiple REDUCE** clauses to compute multiple metrics:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS sum_amount REDUCE AVG 1 @rating AS avg_rating REDUCE MIN 1 @amount AS min_amount REDUCE MAX 1 @amount AS max_amount SORTBY 2 @sum_amount DESC LIMIT 0 10 DIALECT 2
```

| category | orders | sum_amount | avg_rating | min_amount | max_amount |
| --- | ---: | ---: | ---: | ---: | ---: |
| redis | 3 | 370 | ≈ 4.3333 | 100 | 150 |
| java | 3 | 340 | ≈ 4.6667 | 60 | 200 |

Distinctions:

- `COUNT` counts **rows in the group**.
- `SUM` sums numeric values of a field.
- `AVG` averages present and valid numeric values.
- `MIN`/`MAX` retrieves the minimum/maximum value of a field.
- `COUNT_DISTINCT` counts **distinct** values of an attribute, differing from row count.

Example counting distinct students per category:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders REDUCE COUNT_DISTINCT 1 @student AS unique_students SORTBY 2 @category ASC DIALECT 2
```

Result: both `java` and `redis` have **3 orders** and **3 distinct students**. Yet the total distinct students across **all** 6 orders is not 6, because a student can appear in multiple categories.

### GROUPBY 0: Computing Statistics Across the Entire Match Set

`GROUPBY 0` collapses all rows into **a single group**:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 0 REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS total_amount REDUCE COUNT_DISTINCT 1 @student AS unique_students DIALECT 2
```

Result: `orders = 6`, `total_amount = 710`, and `unique_students = 4`. Here `total_amount` is merely the **sum of column amount**, **not yet multiplied by quantity**. To compute line-item revenue, the next section uses `APPLY`.

**Dirty data skews metrics:** if `amount` is missing, mistyped, or unindexed, reducers can yield unexpected figures or errors. In production, validate schemas, establish null/missing field policies, and reconcile source data against index outputs.

## 7. LOAD and APPLY: Computing Derived Fields Before GROUPBY

Suppose `amount` is **unit price** and `quantity` is **item count**. Revenue for each order line is:

\[
\text{line\_total} = \text{amount} \times \text{quantity}
\]

Use `APPLY` to calculate derived attributes per row:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total SORTBY 2 @line_total DESC LIMIT 0 10 DIALECT 2
```

Meaning:

- `LOAD 3 @category @amount @quantity` loads three document attributes into the pipeline.
- `APPLY '@amount * @quantity' AS line_total` creates column `line_total`.
- `SORTBY 2 @line_total DESC` sorts by the newly computed column.

For `acme + paid`, the six `line_total` values are **200, 150, 80, 360, 400, 120**. The largest is **400** (order 6), followed by **360** (order 5). Distinguish `line_total` as each row's value from `revenue` below as the sum across rows in a group.

### Total Revenue by Category

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue REDUCE COUNT 0 AS orders SORTBY 2 @revenue DESC LIMIT 0 10 DIALECT 2
```

| category | orders | revenue |
| --- | ---: | ---: |
| redis | 3 | 710 |
| java | 3 | 600 |

Hand calculation check:

```text
redis = 100×2 + 150×1 + 120×3 = 200 + 150 + 360 = 710
java  =  80×1 + 200×2 +  60×2 =  80 + 400 + 120 = 600
total = 710 + 600 = 1310
```

### Is LOAD Always Mandatory?

No. Attributes declared `SORTABLE` can already be available in the pipeline for GROUPBY, SORTBY, and reductions without re-loading the document. `LOAD` is useful when needing non-sortable source fields or deliberately bringing fields into transformations. However, **LOADing all fields across millions of documents can be expensive**, because Redis must read raw document content for every row.

In this lab, `LOAD` is used deliberately to clarify `APPLY` inputs. In production, benchmark both approaches and enable `SORTABLE`/`LOAD` only for genuinely needed attributes.

## 8. FILTER: Filtering Before vs. After Aggregation Gives Different Results

`FILTER` evaluates an expression over **rows currently in the pipeline at that stage**. It differs from the **base query** executed against the search index at the beginning of the command.

### 8.1. FILTER Before GROUPBY: Excludes Individual Orders

Example counting only paid `acme` orders with `amount >= 100`:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 1 @amount FILTER '@amount >= 100' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @category ASC DIALECT 2
```

Among acme's six paid orders, qualifying ones are **1, 2, 5, 6**. Group counts: `redis = 3`, `java = 1`. The two paid orders with amount 80 and 60 were excluded **before counting**.

This condition can also be written in the base query using an **indexed numeric range**:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid} @amount:[100 +inf]' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @category ASC DIALECT 2
```

Both commands yield identical **business results** on this fixture, yet execute differently: a numeric range in the base query leverages the index to shrink candidate rows early, whereas `FILTER` runs **post-query**. On large datasets, **pushing indexed predicates into the base query** is generally more efficient.

### 8.2. FILTER After GROUPBY: Excludes Groups by Aggregated Metrics

If the goal is "show only categories with **revenue at least 650**", filtering must happen **after revenue is computed**:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue FILTER '@revenue >= 650' SORTBY 2 @revenue DESC DIALECT 2
```

Only the `redis` group remains with revenue **710**; the `java` group has revenue 600 and is excluded.

**Logic trap:** placing `@line_total >= 650` before GROUPBY filters out all six orders since each is under 650, leaving zero rows to aggregate. A **row-level** condition differs from a **group-sum** condition.

This distinction can be summarized as:

```text
Base query / FILTER before GROUPBY -> condition on individual orders
GROUPBY + REDUCE                   -> compute metrics per category
FILTER after GROUPBY               -> condition on category metrics
```

## 9. Multiple GROUPBY Attributes and Global Grouping

When reports break down revenue by **category and status**, group by multiple attributes:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme}' GROUPBY 2 @category @status REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS total_amount SORTBY 4 @category ASC @status ASC DIALECT 2
```

Result:

| category | status | orders | total_amount |
| --- | --- | ---: | ---: |
| java | paid | 3 | 340 |
| java | pending | 1 | 120 |
| redis | paid | 3 | 370 |

`GROUPBY 2 @category @status` specifies **two grouping attributes**. Redis does not automatically add SQL `ROLLUP`-style `ALL` summary rows for each category; for global totals, run `GROUPBY 0` or chain subsequent aggregation stages.

### Pipelines Can Chain Multiple GROUPBY Stages

Example computing revenue by category first, then summing all category revenues:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue GROUPBY 0 REDUCE SUM 1 @revenue AS total_revenue DIALECT 2
```

Output has **one row** with `total_revenue = 1310`. The final `SUM` operates on **the two grouped rows** (710 and 600), not directly on the eight initial Hashes.

Chaining multiple `GROUPBY`/`APPLY` stages is powerful, yet longer pipelines require clear documentation of row granularity at each stage. Choose business-meaningful aliases (`line_total`, `revenue`, `total_revenue`), avoiding hard-to-verify names like `sum1` or `tmp2`.

## 10. SORTBY, LIMIT, and Paginating Aggregated Results

### SORTBY Counts Tokens, Not Fields

`SORTBY`'s `nargs` counts **the tokens describing the sort criteria**, including `ASC`/`DESC`:

| Example | Meaning |
| --- | --- |
| `SORTBY 1 @revenue` | Sort ascending by revenue (default) |
| `SORTBY 2 @revenue DESC` | Sort descending by revenue |
| `SORTBY 4 @orders DESC @category ASC` | Sort by count, then group name |

Writing `SORTBY 1 @revenue DESC` supplies the wrong token count, causing a syntax error or misparsed remaining tokens.

### LIMIT Slices Output, Not All Intermediate Work

`LIMIT 0 10` returns at most 10 rows; `LIMIT 10 10` skips the first 10 rows. Even if only two groups exist, `LIMIT 0 1` returns one group, yet `GROUPBY` may still process all matching documents to compute accurate metrics.

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount SORTBY 2 @total_amount DESC LIMIT 0 1 DIALECT 2
```

Result is the `redis` group (370). Returning a single row **does not mean** Redis only read one order.

### SORTBY MAX Optimizes Top-N Queries

For queries needing only the top N groups, use `MAX`:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount SORTBY 2 @total_amount DESC MAX 2 LIMIT 0 2 DIALECT 2
```

`MAX 2` allows optimizing top-N retention during sorting; it does not cap how many documents are scanned before GROUPBY. On large datasets, set `MAX` to the actual Top-N count required, measure RAM/CPU, and avoid huge offsets.

**Pagination stability:** if source data mutates between runs, group order and revenues can shift. Issuing `LIMIT 0 10` then `LIMIT 10 10` across two requests does not create a snapshot; if point-in-time consistency is required, use snapshots/versioning or bounded cursors.

## 11. WITHCURSOR and FT.CURSOR: Reading Results in Batches

When aggregation yields many groups, use `WITHCURSOR` to fetch chunks rather than returning everything in one response:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme}' GROUPBY 2 @category @status REDUCE COUNT 0 AS orders SORTBY 4 @category ASC @status ASC WITHCURSOR COUNT 2 MAXIDLE 30000 DIALECT 2
```

The reply contains **the first batch of rows** and a server-issued **cursor ID**. Copy the actual returned cursor ID (not a guessed number from an example) to read subsequent batches:

```text
FT.CURSOR READ idx:lab:orders <real-cursor-id> COUNT 2
FT.CURSOR READ idx:lab:orders <next-returned-cursor-id> COUNT 2
```

Lines in the block above are **templates requiring placeholder substitution**, not runnable verbatim. Repeat `FT.CURSOR READ` until the returned cursor ID equals **0** (all rows read). If stopping early, delete the cursor:

```text
FT.CURSOR DEL idx:lab:orders <real-cursor-id>
```

| Option | Meaning |
| --- | --- |
| `WITHCURSOR` | Requests cursor-based result streaming |
| `COUNT 2` | Batch read size hint, not total group count |
| `MAXIDLE 30000` | Allowed cursor idle timeout in milliseconds, subject to version limits |
| `FT.CURSOR READ` | Reads next batch of rows |
| `FT.CURSOR DEL` | Frees resources of an active cursor |

Cursors hold state on the server and consume resources; they expire and **should not be kept open long**. When keys/indexes change, rebalance, or receive updates, do not assume cursors provide a completely immutable transactional snapshot in every deployment model. Use `LIMIT` for small/Top-N results and cursors only when sequentially consuming many rows.

## 12. Tenant-Scoped Analytics, Authorization, and Data Freshness

In a multi-tenant index, **`*` is dangerous** if the API fails to restrict access scope:

```redis
FT.AGGREGATE idx:lab:orders '*' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount DIALECT 2
```

This illustrative command sums across both `acme` and `beta`. Because `beta`'s order 7 has amount **999**, figures are no longer `acme`-specific. If an endpoint for acme runs this query, it causes **cross-tenant aggregate data leakage**.

Instead, enforce tenant conditions in the **base query** derived from authenticated identity:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount DIALECT 2
```

**Index names, PREFIX, and Redis ACLs do not automatically replace application-level tenant authorization.** If tenants demand strict isolation, consider separating namespaces/indexes and data-layer permissions. Never let HTTP clients pass arbitrary index names or Search expressions with broad Redis permissions.

Reliability considerations for aggregated metrics:

- **Update timing:** source Hash/JSON changes propagate to the index per Search's mechanism; verify update lag and read paths in your real environment, especially across replicas/failovers.
- **TTL/eviction:** expired or memory-evicted source keys drop out of the document set, causing totals to shrink even though no order was canceled.
- **Durability:** Redis persistence/replication does not guarantee legally auditable accounting accuracy. A transactional database, event log, or analytical warehouse may serve as the authoritative source.
- **Cross-system transactions:** `FT.AGGREGATE` does not form an atomic transaction with PostgreSQL/MySQL during concurrent writes.
- **Schema:** missing, mistyped, or unindexed fields can omit figures or cause reducers to miscalculate.

For revenue, clearly define "paid", refunds, multi-line orders, currency, taxes, and revenue recognition timing. This fixture computes `amount × quantity` solely to illustrate **aggregation syntax**, not a production accounting model.

## 13. JSON Data, Vectors, and the Role of FT.AGGREGATE

### Indexing JSON Data

Redis Query Engine can also index RedisJSON fields if supported by the server:

```text
FT.CREATE idx:course:json ON JSON PREFIX 1 course:json:
  SCHEMA $.category AS category TAG SORTABLE
         $.price AS price NUMERIC SORTABLE
         $.status AS status TAG
```

The snippet above is a **multiline illustration**; in interactive `redis-cli`, put the full command on one line and verify JSON support on the server. After index creation, you can run `FT.AGGREGATE idx:course:json ... GROUPBY 1 @category REDUCE AVG 1 @price AS avg_price` similarly to Hashes.

The main difference lies in **index schema and field sources**: for JSON, `FT.CREATE` uses JSONPaths and `AS` aliases; if `LOAD`ing values from JSON, path/alias expressions must obey the running Search version's rules. Do not assume arbitrary complex JSONPaths can enter GROUPBY directly without schema normalization.

### Combining with Vector Search

In the **Search and Vector** chapter, vector indexes solve semantic nearest-neighbor retrieval (KNN). `FT.AGGREGATE`, on the other hand, **transforms and summarizes rows** over a query's match set using indexed/`LOAD`ed attributes. They address different aspects:

| Question | Primary Tool |
| --- | --- |
| Find courses close to a query embedding | Search with VECTOR field / KNN |
| Find all courses in category `redis` | TAG/TEXT query on index |
| Count courses by category inside match set | `FT.AGGREGATE GROUPBY ... COUNT` |
| Compute average metadata score of matched groups | `FT.AGGREGATE ... AVG` |
| Directly sum thousands of vectors into an exact centroid | Do not assume standard numeric reducers work on binary vector data |

Combining a vector query with an aggregation pipeline depends on **KNN syntax, DIALECT, VECTOR fields, and Query Engine capabilities** in use. With vector search, note candidate count K, metadata filters, and that statistics apply only to the **match set**; never treat aggregates over Top-K vectors as representative of the entire dataset.

## 14. Java Integration and Result Verification

In Java, you can use Jedis, Lettuce, or Spring Data Redis; API names for `FT.AGGREGATE` vary by version. Rather than depending on an unverified signature, the snippet below is **pseudocode** illustrating the integration flow:

```java
// Pseudocode: not directly compilable verbatim.
String index = "idx:lab:orders";
String tenant = authenticatedPrincipal.tenantId(); // never blindly read from HTTP body
String status = "paid";

// Validate/escape TAG values or use parameterized queries when client supports.
String query = searchQueryBuilder.andTag("tenant", tenant)
                                 .andTag("status", status);

var rows = searchClient.aggregate(
    index,
    query,
    groupBy("category")
        .count("orders")
        .sum("amount", "total_amount")
        .sortDesc("total_amount")
        .limit(0, 20)
);

for (var row : rows) {
    String category = row.string("category");
    long orders = row.longValue("orders");
    double total = row.doubleValue("total_amount");
    metrics.recordAggregateRow(category, orders, total);
}
```

In a real implementation:

1. **Verify server:** check exact index, Search capability, dialect version, and ACLs.
2. **Verify client:** confirm aggregator API supports reducers, aliases, filters, and cursors; otherwise check the SDK's generic command execution interface.
3. **Validate inputs:** tenant, status, category, group limits, page bounds; never interpolate untrusted input into Search expressions without escaping/parameterizing.
4. **Parse outputs:** inspect attribute-value rows, numeric types, missing fields; distinguish group row count from input document count.
5. **Resource limits:** timeouts, batches, cursor lifetimes, max groups, payload caps, controlled retries, and metrics.
6. **Reconcile data:** use hand-calculated fixtures and an authoritative source to check financial sums, especially under concurrent updates.

### Why Avoid DOUBLE for Production Currency?

Redis aggregations may evaluate numeric fields as floating-point numbers. Yet currency requires proper **rounding rules, smallest currency units, taxes, and exact precision**. Academic examples use integer `amount` to avoid noise. In production applications, store currency in minor units (e.g. VND or cents depending on currency) within safe bounds and compute/reconcile with exact decimal types at the authoritative layer.

## 15. Performance Optimization and Operational Observability

Aggregate commands may evaluate many documents, load fields, and maintain group state. A small `LIMIT` **does not** guarantee low CPU/RAM, because aggregation occurs before output truncation.

| Symptom | Common Cause | Investigation / Mitigation |
| --- | --- | --- |
| Query slow despite returning 10 groups | Base query matches too many docs; GROUPBY processes many rows | Narrow indexed filters; benchmark match counts |
| RAM spikes during GROUPBY | Too many distinct groups or memory-heavy reducers | Bound cardinality, avoid grouping by arbitrary IDs |
| `LOAD *` slows queries | Loading all fields from every Hash/JSON | LOAD only needed fields, consider SORTABLE |
| Sorting slow across thousands of groups | Sorting all rows before LIMIT | Use `SORTBY ... MAX N` when only Top N is needed |
| Cursors linger too long | Client stops reading early without DEL | Monitor cursor timeouts, explicitly delete unused cursors |
| Unexpected totals | Wrong tenant, status, data type, TTL, or index state | Check against fixtures, inspect query and `FT.INFO` |
| Dashboard diverges from database | Cache/index lag or evicted keys | Define freshness SLAs, rebuild workflow, and source of truth |
| Peak-hour queries hurt p99 | Long-running aggregates monopolize server | Rate limit, timeouts, isolate workloads/partitions |

Diagnostic commands in the lab:

```redis
FT.INFO idx:lab:orders
INFO memory
INFO stats
MEMORY USAGE lab:aggr:order:1
```

`FT.INFO` shows index status, size, and properties; `MEMORY USAGE` estimates memory for **a single Hash**, excluding full Search index overhead. Measure index RAM, API p95/p99 latency, timeouts, match/group counts, and result correctness together.

### Production Design Rules

- **Filter as early as possible:** indexed predicates in the base query, post-computation predicates in `FILTER` at the right stage.
- **Evaluate SORTABLE:** costs RAM yet saves loading fields repeatedly for grouping/sorting.
- **Use clear aliases:** `orders`, `revenue`, `avg_rating`; never rely on default reducer names.
- **Control group cardinality:** grouping by near-unique IDs creates massive group tables; group only on meaningful dimensions.
- **Bound responses:** `LIMIT` or cursors, timeouts, and appropriate batch sizes.
- **Do not use an aggregate cache as the sole accounting record:** build reconciliation, snapshots, or official exports where needed.
- **Respect Redis Cluster:** indexes, sharding, clients, and Query Engine execution must be tested on the real product/deployment, not extrapolated from a single local node.

## 16. End-to-End Lab

Run on a **private test Redis instance**, never production. With Docker, one way to launch a Search-capable server:

```bash
docker pull redis/redis-stack-server:latest
docker run --name redis-aggregate-lab --rm -d redis/redis-stack-server:latest
docker exec redis-aggregate-lab redis-cli PING
docker exec -it redis-aggregate-lab redis-cli
```

This example container does not publish the Redis port to the host. The `latest` tag is only appropriate for labs; for reproducible tests or deployments, **pin version/image digest** and verify supported commands. After `docker exec -it ... redis-cli`, enter the `redis` commands below inside the interactive CLI session.

### Step A — Create Index and Load Fixture

Run the exact `FT.CREATE` and eight `HSET` commands from Section 4. If the index already exists from an earlier run, `FT.CREATE` reports it exists; do not blindly drop indexes whose ownership is unclear. In a fresh lab container, the index does not yet exist.

```redis
FT.SEARCH idx:lab:orders '@tenant:{acme} @status:{paid}' LIMIT 0 10 DIALECT 2
```

This step confirms the input set has **6** documents. If the count differs, check `FT.INFO`, key prefix, status/tenant values, and whether indexing completed before testing sums.

### Step B — Count and Sum Amount by Category

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS sum_amount SORTBY 2 @sum_amount DESC DIALECT 2
```

Expect **redis: 3 orders, sum_amount 370**; **java: 3 orders, sum_amount 340**.

### Step C — Compute Per-Line Revenue Then Aggregate

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue SORTBY 2 @revenue DESC DIALECT 2
```

Expect **redis = 710, java = 600**. If results differ, inspect the fixture table to check whether unpaid order 4 or beta's order 7 slipped in.

### Step D — Compare FILTER Before and After GROUPBY

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 1 @amount FILTER '@amount >= 100' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @category ASC DIALECT 2
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue FILTER '@revenue >= 650' SORTBY 2 @revenue DESC DIALECT 2
```

The first query retains **4 orders** (redis 3, java 1). The second retains only **1 group** (redis 710). The two differ because of **FILTER position** in the pipeline.

### Step E — Global Totals and Distinct Students

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 0 REDUCE COUNT 0 AS orders REDUCE COUNT_DISTINCT 1 @student AS unique_students REDUCE SUM 1 @amount AS total_amount DIALECT 2
```

Expect: **orders 6**, **unique_students 4**, **total_amount 710**. Note `total_amount 710` **coincidentally matches** redis-category-only revenue (710) in this fixture; the two numbers have completely different origins. Never equate `SUM(amount)` with `SUM(amount × quantity)`.

### Step F — Clean Up Only Lab Index and Keys

In your own test container, drop the index **without `DD`** and remove exactly the eight Hashes:

```redis
FT.DROPINDEX idx:lab:orders
UNLINK lab:aggr:order:1 lab:aggr:order:2 lab:aggr:order:3 lab:aggr:order:4 lab:aggr:order:5 lab:aggr:order:6 lab:aggr:order:7 lab:aggr:order:8
```

`FT.DROPINDEX` without `DD` removes only the **index**, keeping source Hashes intact by default; `UNLINK` removes the specified keys. Never run `FT.DROPINDEX` on indexes serving others, and never run `FLUSHALL`/`FLUSHDB` on shared Redis instances.

Exit `redis-cli` with `exit`, then stop the lab container (if created by you) on the host terminal:

```bash
docker stop redis-aggregate-lab
```

## 17. Common Errors and Applied Questions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `ERR unknown command 'FT.AGGREGATE'` | Server lacks Search/Query Engine | Check Redis type and `COMMAND INFO` |
| `Unknown Index name` | Missing `FT.CREATE`, wrong index, or dropped | `FT.INFO idx:lab:orders`, verify name and ACLs |
| No results despite existing Hashes | Wrong PREFIX/schema, filter mismatch, index not ready | Verify with `FT.SEARCH` before aggregating |
| `GROUPBY` or `REDUCE` missing attribute | Field unavailable in pipeline, wrong alias | Check `SORTABLE`, `LOAD`, and stage order |
| `SORTBY` error | Wrong `nargs` count (forgot ASC/DESC) | `SORTBY 2 @revenue DESC` or `SORTBY 4 ...` |
| Total revenue is 710 instead of 1310 | Only `SUM(amount)`, forgot quantity multiplication | `APPLY '@amount * @quantity' AS line_total` then SUM |
| Group counts right but order differs | Unsorted or tied sort keys | Add secondary sort key for stability |
| FILTER did not speed up query | FILTER executes after base query | Move indexed predicates into base query if possible |
| `COUNT` differs from `COUNT_DISTINCT` | One student placed multiple orders | Distinguish row count from distinct value count |
| Query returns 2 rows despite 6 orders | Post-GROUPBY rows are **groups**, not documents | Inspect pipeline and base `FT.SEARCH` results |
| Results leak another tenant's data | Forgot tenant restriction in base query | Enforce tenant filter from authenticated identity |
| Cursor stops working | Exhausted, idle timeout expired, or deleted | Manage cursor lifecycle and bounded retries |
| RAM/latency spikes on LOAD or GROUPBY | Too many rows/groups, reading too many fields | Narrow query, fields, batches, resource limits |

Self-test:

1. What does `FT.AGGREGATE` require before running on Redis? Why does `HSET` data alone not mean a Search index exists?
2. How do `FT.SEARCH` and `FT.AGGREGATE` differ in purpose and response shape?
3. In `GROUPBY 1 @category REDUCE COUNT 0 AS orders`, what do `1` and `0` signify?
4. Why does `SORTBY 2 @revenue DESC` have `nargs = 2`, whereas sorting two criteria each with a direction needs `SORTBY 4`?
5. In the fixture, what is `SUM(amount)` for acme's six paid orders? When multiplying by quantity, what is total revenue?
6. Why does `FILTER '@amount >= 100'` before GROUPBY differ from `FILTER '@revenue >= 650'` after GROUPBY?
7. What is `GROUPBY 0` used for? When does `COUNT_DISTINCT` differ from `COUNT`?
8. How do `LOAD` and `SORTABLE` relate to a pipeline's CPU/RAM?
9. Does `LIMIT 0 1` guarantee Redis only processes one document? What does `SORTBY ... MAX N` do?
10. When should `WITHCURSOR` be used? Why must clients read until cursor ID 0 or delete the cursor if aborting early?
11. If an index contains both acme and beta tenants, why can query `*` cause wrong figures or data leaks?
12. When aggregating metadata over vector-searched documents, why don't Top-K statistics automatically represent the whole corpus?

**Takeaway:** `FT.AGGREGATE` runs a **Search index query** followed by an aggregation pipeline. `LOAD` brings in source fields, `APPLY` computes derived fields, `FILTER` filters rows at the current position, `GROUPBY` groups rows, `REDUCE` computes COUNT/SUM/AVG and other functions, `SORTBY` sorts, and `LIMIT` or `WITHCURSOR` slices/streams output. Proper pipeline ordering, clear field semantics, strict tenant scoping, and sound indexing strategies are the foundation for fast, reliable Redis analytics.

### Official References

- [FT.AGGREGATE — syntax, reducers, and examples](https://redis.io/docs/latest/commands/ft.aggregate/).
- [FT.CREATE — creating indexes and HASH/JSON schemas](https://redis.io/docs/latest/commands/ft.create/).
- [Aggregations — pipelines, FILTER, and cursors](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/aggregations/).
- [FT.AGGREGATE order of operations — stage ordering and syntax rules](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/aggregations-syntax/).
