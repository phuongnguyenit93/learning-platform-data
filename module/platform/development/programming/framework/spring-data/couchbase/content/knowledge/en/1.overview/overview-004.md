# Distinguishing Key-Value Access, SQL++ Queries, and Full-Text Search in Spring Data Couchbase

## 1. Objectives and Context

In an application using **Spring Data Couchbase**, three requests might all sound like "get products" yet require three very different access mechanisms:

1. "Get the product with key `product::p-1001`" — the **document ID** is already known.
2. "Filter products in category `headphones`, priced under 2 million, sorted by ascending price" — requires querying on **structured fields**.
3. "Find products related to the phrase 'tai nghe chống ồn' even if the description does not match verbatim" — requires **searching text content** and relevance ranking.

Couchbase provides corresponding mechanisms: **Key-Value (KV)**, **SQL++**, and **Full-Text Search (FTS, Search Service)**. Spring Data Couchbase supports JSON document-to-Java object mapping, Repositories, `CouchbaseTemplate`, and reactive APIs; for full-text search cases, the application can additionally integrate the **Couchbase Java SDK Search API**.

By the end of this lesson, you will be able to:

- Choose the right access path for each business question and understand why each path has different performance characteristics.
- Distinguish document keys, secondary indexes for SQL++, and Search indexes for FTS.
- Write Java/Spring Data examples for KV and SQL++, and recognize how to invoke the Search API.
- Explain differences in result shapes, sorting, pagination, data freshness, and operational cost.
- Design a Search → KV/SQL++ flow while still accounting for access control, CAS, TTL, and consistency.

## 2. One Data Store, Three Access Paths

Suppose the `catalog` bucket contains a document with ID `product::p-1001` in the `_default` collection of the `_default` scope. Illustrative JSON body:

~~~json
{
  "name": "Tai nghe Nova Quiet X",
  "category": "headphones",
  "brand": "Nova",
  "priceVnd": 1590000,
  "inStock": true,
  "description": "Tai nghe không dây chống ồn chủ động, pin 40 giờ.",
  "tags": ["bluetooth", "noise cancelling", "wireless"]
}
~~~

**The ID is not inside the JSON body of the example.** The ID is Couchbase metadata; Spring Data typically maps the property annotated with `@Id` to the metadata key. If an application manually adds an `id` field into JSON, that field does not automatically become the metadata ID.

~~~mermaid
flowchart TD
    A["Spring Application"] --> B{"Known document ID?"}
    B -->|Yes| C["KV: Data Service"]
    B -->|"No; filter/sort fields"| D["SQL++: Query Service"]
    B -->|"No; natural-language content"| E["FTS: Search Service"]
    C --> F[("JSON documents in Couchbase")]
    D --> I["Matching secondary index"]
    I --> F
    E --> S["Search index + analyzer"]
    S --> F
~~~

The diagram is a logical view of access paths, not a mandatory node deployment layout. Services may run on separate nodes; SQL++ can access indexes and data according to its execution plan, while the Search Service uses its own search indexes.

### 2.1. Quick Comparison Table

| Criterion | KV | SQL++ | FTS |
| --- | --- | --- | --- |
| Question | "What is the document with **this ID**?" | "Which documents **satisfy these conditions**?" | "Which content is **relevant** to these terms/phrases?" |
| Primary input | Collection and exact key | Statement with `WHERE`, `ORDER BY`, `JOIN`, `GROUP BY`… | Text query and search options |
| Primary service | Data Service | Query Service, usually with Index Service | Search Service |
| Index required | No secondary index needed for ID lookup | Usually needs a matching secondary index | Requires a Search index |
| Typical result | One document or not found | Set of rows matching conditions | Hits with ID, relevance score, optional highlights/facets |
| Result ordering | Not applicable for a single key | Determined by `ORDER BY` | Usually ranked by **relevance score**; custom sorting configurable |
| Strength | Low-overhead direct access when key is known | Filtering, joining, aggregating structured data | Text analysis, search-as-you-type, relevance ranking |
| Key limitation | Cannot scan/filter by fields or keywords | `LIKE` does not replace a dedicated text search engine | Not an authoritative source for verifying balances or exact inventory |
| Common Java APIs | `Repository.findById`, Template, SDK KV | Derived queries, `@Query`, Template, or SDK query | SDK Search API; can be combined with Spring Data |

**Key takeaway:** All three mechanisms can read data from the same Couchbase cluster, but **they answer three different kinds of questions**. Choosing the access path upfront in API design prevents redundant indexes or forcing every request through one query mechanism.

## 3. Key-Value: Know the Key, Fetch the Document Directly

### 3.1. How Does KV Work?

To read product `product::p-1001`, the application supplies the **target bucket/scope/collection** and the **exact ID**. Couchbase locates the value via KV; the operation does not scan all documents or look up a secondary index on `name`.

Conceptually:

~~~text
Collection: catalog._default._default
Document ID: product::p-1001

GET (collection, "product::p-1001")
    -> JSON body + metadata, if document exists
    -> error/not found, if it does not exist
~~~

KV is typically well suited for:

- Opening product details, customer profiles, or orders with known IDs.
- Reading or updating a shopping cart by user ID.
- Fetching a session by session ID.
- Checking or deleting a document by exact key.

An ID such as `cart::user-42` can be **derived** from the user ID when business rules guarantee one active cart per user. The `cart::` prefix is simply an application naming convention. KV access requires the **complete key**; knowing "keys starting with `cart::`" is not enough to perform a `get` for the whole group.

### 3.2. Key-Based CRUD and Conditional Operations

At the Couchbase KV/SDK level, distinguish:

| Operation | Meaning | Business Example |
| --- | --- | --- |
| `get` | Read by key | View product details |
| `insert` | Create document only if key does not exist; duplicate key fails with conflict | Register a unique cart by ID |
| `upsert` | Create or replace value at key | Sync state where application explicitly accepts overwrites |
| `replace` | Replace an existing document; can include CAS | Edit profile based on the version just read |
| `remove` | Delete by key | Delete an expired token on request |
| Sub-document operations | Read/modify only part of the JSON structure at the SDK level | Update a specific field path |

In Spring Data, `repository.save(entity)` operates on a **mapped entity**; do not assume it always carries identical semantics to every SDK `upsert` call. New-entity detection, `@Version`, and mapping configuration can affect insert/update behavior.

### 3.3. KV Is Fast, Not "Search"

Suppose a request asks: "List Nova products under 2 million." Knowing only `brand` and `priceVnd`, the application cannot call `get` without knowing the keys. Two options are using SQL++/indexes to locate matching documents, or maintaining a secondary ID-list document updated by business logic; the latter demands careful synchronization, consistency, and list-size management.

**Do not abuse KV by loading all documents and filtering in Java.** That increases network transfer, memory usage, and latency, and does not scale.

## 4. SQL++: Structured Predicates, Sorting, and Aggregations

### 4.1. SQL++ Searches by Attributes Without Knowing IDs Upfront

SQL++ (formerly commonly called N1QL) is Couchbase's document query language. It supports filtering fields, accessing nested fields, sorting, pagination, joins, and aggregations.

Example in collection `catalog._default._default`:

~~~sql
SELECT META(p).id AS documentId, p.name, p.category, p.priceVnd
FROM `catalog`.`_default`.`_default` AS p
WHERE p.category = $category
  AND p.priceVnd <= $maxPriceVnd
ORDER BY p.priceVnd ASC
LIMIT 20;
~~~

In an application, `$category` and `$maxPriceVnd` should be passed as **query parameters**; never concatenate user input into SQL++ strings. Example values: `category = "headphones"` and `maxPriceVnd = 2000000`.

This is an illustrative SQL++ query, not a claim that Spring Data generates these exact characters. When multiple entity types share one collection, Spring Data may add discriminator/type predicates.

### 4.2. What Is a SQL++ Index?

Because SQL++ must locate documents with matching `category` and `priceVnd` fields, a **secondary index** helps the Query Service avoid full scans in appropriate execution plans.

~~~sql
CREATE INDEX ix_product_category_price
ON `catalog`.`_default`.`_default`(category, priceVnd);
~~~

The index above is a **starting example** for filtering by category and price. Field order, selectivity, `ORDER BY`, projections, discriminator predicates, and data volume determine whether an index actually performs well.

To verify:

~~~sql
EXPLAIN
SELECT META(p).id AS documentId, p.name, p.priceVnd
FROM `catalog`.`_default`.`_default` AS p
WHERE p.category = "headphones"
  AND p.priceVnd <= 2000000
ORDER BY p.priceVnd ASC
LIMIT 20;
~~~

Check the actual plan to see whether the expected index is chosen and whether expensive fetches or sorts occur. An index built for SQL++ queries **does not automatically become a Search index for FTS**. Conversely, a Search index does not automatically replace secondary indexes for `WHERE`/`ORDER BY`.

### 4.3. Which Problems Is SQL++ Strong At?

| Requirement | Example SQL++ Predicate | Why It Fits |
| --- | --- | --- |
| Status filtering | `WHERE status = "PAID"` | Exact value comparison |
| Price range filtering | `priceVnd BETWEEN 500000 AND 2000000` | Ordered range comparison |
| Time range filtering | `createdAt >= $from AND createdAt < $to` | Range filtering |
| Sorting | `ORDER BY priceVnd ASC` | Structured ordering |
| Aggregation | `GROUP BY category`, `COUNT(*)` | Simple reporting or group counts |
| Combined predicates | `category = $c AND inStock = true` | Multi-attribute filtering |

SQL++ also supports `LIKE` for character pattern matching, but substring searches such as `LIKE "%chong on%"` typically lack tokenizers, analyzers, stemming, synonyms, or relevance ranking needed for natural-text search experiences. SQL++ still plays a role in advanced search; simply understand when structured predicates suffice and when the Search Service is better.

### 4.4. Indexes and Pagination Have Costs

- Every secondary index consumes storage, CPU, and update resources whenever matching documents change.
- `ORDER BY`, large `OFFSET` values, low-selectivity filters, or mismatched indexes can increase latency.
- With changing datasets, `OFFSET`-based pagination can return duplicates or skip items across pages; choose a pagination strategy suited to consistency needs.
- Primary indexes can be useful in certain development/exploration contexts, but broad scans should not be treated as a default production query plan.

## 5. Full-Text Search: Language, Relevance, and User Experience

### 5.1. FTS Solves Problems Exact Matching Handles Poorly

A user types "tai nghe khử ồn", while the document says:

> "Tai nghe không dây chống ồn chủ động, pin 40 giờ."

User keywords may differ from exact phrasing stored in JSON. A text search engine needs **text analysis** and **relevance ranking** steps. Couchbase provides the **Search Service** (Full-Text Search/FTS) with **Search indexes** configured on searchable fields.

Depending on index/analyzer configuration, FTS can support:

- **Tokenization:** splitting text into searchable tokens.
- **Normalization:** handling letter casing and character normalization appropriately.
- **Stemming/language analysis:** handling word variants, depending on language and available analyzers.
- **Phrase/boolean/fuzzy/prefix queries:** flexible word/phrase or approximate matching, depending on query and configuration.
- **Relevance score:** ordering results by relevance rather than a fixed field like price.
- **Highlights and facets:** highlighting matched snippets or summarizing counts by category in search UIs.

These capabilities **do not appear automatically in full just by enabling FTS**. You must configure field types, analyzers, and queries, and test against real language data. For Vietnamese, test multi-syllable tokenization, diacritics, typos, and diacritic-free user input; do not assume the default analyzer understands semantic relationships like "khử ồn" and "chống ồn".

### 5.2. Search Indexes Differ from Secondary Indexes

| Difference | Secondary Index (SQL++) | Search Index (FTS) |
| --- | --- | --- |
| Designed for | Value conditions, ranges, ordering, structured queries | Text fields, tokens, and search queries |
| Example | Index on `(category, priceVnd)` | Text index on `name`, `description`, `tags` |
| Access path | Query/Index Service | Search Service |
| Creation/management | SQL++ `CREATE INDEX` statement or equivalent admin mechanism | Search index definition in Search Service via UI/API/tooling |
| Output | Rows matching query projection | Search hits with ID, score, search metadata |
| Performance check questions | Is the index selected? Are there wide scans/fetches/sorts? | Is the analyzer appropriate? Is the index scoped to needed fields? Do score and latency meet targets? |

You cannot use the `CREATE INDEX` statement from the SQL++ section to create a dedicated FTS index. Search indexes have their own lifecycle: definition, building, status monitoring, and resource management.

### 5.3. A Search Index Is a Search-Oriented View

Search indexes update asynchronously from mutations in the source data. After a successful KV write, a document may **not immediately** appear in FTS results. Similarly, a newly deleted document may briefly remain in search hits until the index catches up.

Therefore, a search hit is typically a **pointer locating a candidate document**, not final proof that the product is in stock or that the user has permission to view it. For sensitive or rapidly changing data, verify against the source data and enforce authorization in the application/service.

## 6. A Spring Data Couchbase Example for KV and SQL++

Assume the `catalog` bucket and default collection from the example. A Spring Boot application declares the Spring Data Couchbase starter compatible with its framework version:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
~~~

Common configuration (syntax depends on Spring Boot version; always check documentation for your stack):

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: catalog
~~~

The cluster and bucket must exist, and the account needs appropriate permissions. Never commit real passwords into configuration files. For custom scopes/collections, mapping and permissions must match the actual keyspace.

### 6.1. Defining the Entity

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Product {

    @Id
    private String id;

    @Field
    private String name;

    @Field
    private String category;

    @Field
    private long priceVnd;

    @Field
    private String description;

    @Version
    private Long version;

    public Product() {}

    public Product(String id, String name, String category,
                   long priceVnd, String description) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.priceVnd = priceVnd;
        this.description = description;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public String getCategory() { return category; }
    public void setCategory(String category) {
        this.category = category;
    }

    public long getPriceVnd() { return priceVnd; }
    public void setPriceVnd(long priceVnd) {
        this.priceVnd = priceVnd;
    }

    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }
}
~~~

- `@Id` denotes the metadata ID; it does not appear in the JSON body by default.
- `@Field` maps Java properties to JSON fields.
- `@Version` supports CAS-based optimistic locking when modifying the same document.
- Spring Data may store extra entity-type metadata (typically a discriminator) in JSON depending on mapper configuration.

### 6.2. Repository: Two Methods, Two Access Paths

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    List<Product> findByCategoryAndPriceVndLessThanEqual(
            String category, long maxPriceVnd);
}
~~~

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<Product> getDetail(String productId) {
        return repository.findById("product::" + productId);
    }

    public List<Product> listAffordable(String category, long maxPriceVnd) {
        return repository.findByCategoryAndPriceVndLessThanEqual(
                category, maxPriceVnd);
    }
}
~~~

Two key calls:

1. `findById(...)`: lookup by **document ID**, usually taking the KV path; no secondary index is needed for the key itself.
2. `findByCategoryAndPriceVndLessThanEqual(...)`: a **derived query** from the method name; Spring Data generates an attribute-based query, typically via SQL++, requiring a suitable index.

A derived query does not mean an optimal index is created automatically. Inspect the actual SQL++ query, add type discrimination if multiple entities share a collection, run `EXPLAIN`, and measure against realistic data volumes. Depending on needs, you can write explicit queries with `@Query` or `CouchbaseTemplate`.

## 7. Integrating the Search Service from a Spring Application

Spring Data Couchbase handles entities and many query patterns; when dedicated FTS features are needed, the application can call the **Couchbase Java SDK Search API** on the configured cluster. Exact APIs, cluster- vs. scope-level Search indexes, and permissions must match your SDK/Server version.

### 7.1. Example Calling the Search API

Suppose an administrator created and built a Search index named `idx_products_text` on `name`, `description`, and `tags` of the product collection with an appropriate analyzer. Illustrative Java SDK 3.x example:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.search.SearchOptions;
import com.couchbase.client.java.search.SearchQuery;
import com.couchbase.client.java.search.result.SearchResult;
import com.couchbase.client.java.search.result.SearchRow;

public class ProductSearchGateway {
    private final Cluster cluster;

    public ProductSearchGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public void searchByText(String text) {
        SearchResult result = cluster.searchQuery(
                "idx_products_text",
                SearchQuery.match(text),
                SearchOptions.searchOptions().limit(10)
        );

        for (SearchRow row : result.rows()) {
            String documentId = row.id();
            double score = row.score();
            System.out.println(documentId + " -> " + score);
        }
    }
}
~~~

This snippet shows **text query → Search index → list of hits containing ID and score** without needing product IDs upfront. In a real application, replace `System.out.println` with DTOs returned to the service, adding input validation, pagination, timeouts, error handling, result limits, and access checks.

Note: some SDK/Server versions support **scope-level** search APIs rather than cluster-level index calls; the example assumes the index and API match your setup. Do not infer that the SQL++ index name from Section 4 is this Search index name.

### 7.2. Combining FTS with Authoritative Document Reads

Search typically returns hits/metadata, while the UI needs full product details. One integration pattern:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Spring API
    participant S as Search Service
    participant K as KV / Repository
    U->>A: Search "tai nghe chống ồn"
    A->>S: Query search index by text
    S-->>A: Hits (ID, score, optional highlights)
    A->>K: Read documents by matching IDs
    K-->>A: Current products
    A-->>U: Permitted results for display
~~~

In practice, keep in mind:

- Calling `findById` sequentially for each hit can trigger **N reads** and increase latency. Consider batching, capping hit counts, projections, or an appropriate fetching strategy.
- Preserve the ranking order of Search hits when merging data; do not assume `findAllById` preserves input order.
- A document might be deleted or change status between search and KV lookup; handle missing results and re-verify current state.
- Apply **authorization/tenant checks** before returning data. Search indexes and search filters are part of the solution, not a replacement for authorization.
- Some designs also combine SQL++ and search via Search index/`SEARCH()` integration where supported by version and conditions. This is an advanced option requiring query plan testing; never assume every SQL++ query automatically uses a Search index.

### 7.3. When Should You Not Use FTS?

If the question is simply "this document ID", FTS adds extra steps and unnecessary index requirements. If you need "current stock = 3" or "price below 500,000 VND", those are structured data predicates; SQL++ or conditional KV is clearer.

FTS should handle **text queries and relevance ranking**, not serve as the final authority for financial transactions, inventory levels, or sensitive access control.

## 8. Consistency: Why Doesn't a New Write Appear Immediately in Results?

Suppose an admin creates product `product::p-1002` and immediately runs three operations:

~~~text
T0  Document written successfully via KV
T1  GET by key product::p-1002
T2  SQL++: WHERE category = "headphones"
T3  FTS: search "tai nghe chống ồn"
~~~

- **KV by ID** does not depend on secondary/Search indexes to locate the document.
- **SQL++** typically uses secondary indexes. Index state may lag behind the mutation; a query with default consistency might miss the newly written document.
- **FTS** relies on a Search index with its own update pipeline; Search results may also temporarily omit the new record.

This reflects differences in **query result freshness**, not proof that the write failed.

| Consistency Requirement | Approach | Trade-off |
| --- | --- | --- |
| Must display the exact document right after saving | Read directly by ID | Requires knowing the key and having access |
| SQL++ must observe recent mutations | Consider scan consistency such as `request_plus` or mutation-token consistency where supported by API | May have to wait for index catch-up, increasing latency |
| Search must reflect prior mutations | Check Search SDK/Server consistency options if available, or design UX accepting update delay | Waiting overhead or capability limits in your version/system |
| Stock or balance must be accurate at checkout | Verify via authoritative KV access and concurrency/transaction rules | Requires extra business logic and write controls |

**Do not apply one consistency setting across all three access paths without checking each API's semantics.** SDK types and options vary by version. Measure latency, timeouts, and retry behavior whenever "read-your-writes" is strictly mandatory.

CAS detects **concurrent updates on the same document**. It is distinct from waiting for secondary or Search indexes to update. Multi-document transactions likewise do not mean every search index updates synchronously at commit time. TTL lets documents expire automatically; when an expired document disappears from index/Search results also depends on their update pipelines.

## 9. Choosing an Access Path by API and Workload

| Application Feature | Typical Choice | Rationale and Notes |
| --- | --- | --- |
| `GET /products/{id}` | KV via `findById` | Key is known; avoid unnecessary searching |
| `GET /cart` once user ID is known | KV with `cart::userId` convention | Single-cart lookup; watch CAS on updates |
| `GET /products?category=...&maxPrice=...` | SQL++ + secondary index | Filtering/sorting structured values |
| `GET /orders?customerId=...&from=...` | SQL++ + index aligned to query pattern | Combined predicates, pagination |
| `GET /search?q=tai+nghe+chong+on` | FTS Search index | Word/phrase matching, ranking, analyzers |
| Search bar with typeahead suggestions | FTS with tuned prefix/autocomplete design | Control latency, analyzers, and query length |
| Placing an order after product search | KV/transaction at business write layer | Final check on price, stock, and concurrency |
| Dashboard counting orders by status | SQL++ aggregate or separate summary model | Consider data volume and real-time freshness needs |

### 9.1. Decision Tree for Services

~~~mermaid
flowchart TD
    A{"What does the request need to find?"}
    A -->|"Single document with known ID"| B["KV: get / repository.findById"]
    A -->|"Records matching attribute predicates"| C["SQL++ + index"]
    A -->|"Natural-language terms, relevance"| D["FTS + Search index"]
    D --> E{"Need fresh body / permissions / stock?"}
    E -->|Yes| F["Fetch document by ID and re-check"]
    E -->|No| G["Use appropriate metadata/search result"]
    C --> H["Inspect EXPLAIN and measure query latency"]
    B --> I["Handle not-found / CAS on write"]
~~~

When a screen combines text search with price/status filters, you can run FTS with appropriate filters and then verify current fields, or evaluate SQL++/Search integration if supported by your version. Test with representative data to avoid stacking expensive filter layers that destabilize pagination or ranking.

## 10. Operational and Performance Considerations

| Symptom | Possibilities to Check | Action |
| --- | --- | --- |
| `findById` is unusually slow | Network, hot key, timeouts, Data Service resources, document size | Measure KV latency, traffic, key distribution, and body size |
| Simple SQL++ filter is slow | Missing index, wrong index selected, large scan/fetch/sort | Run `EXPLAIN`, design matching index, add projections and limits |
| Search misses expected phrases | Analyzer, field mapping, synonyms, Vietnamese diacritics/no-diacritics | Inspect Search index config and evaluate against real query sets |
| FTS results miss new products | Index has not caught up or consistency policy | Monitor index freshness; adjust UX or consistency mechanism |
| FTS returns hits, but API order is wrong | Document hydration lost Search hit ordering | Merge by ID while preserving Search ranking |
| Write/index overhead spikes | Too many secondary/Search indexes, frequent document updates | Audit unneeded indexes, capacity, and write rates |
| Search returns discontinued products | Search result is not the latest authoritative state | Re-filter against authoritative source before deciding |
| User sees cross-tenant results | Inconsistent authorization/tenant filtering | Enforce tenant access control in both queries and response assembly |

In production, track at least: percentile KV latency, SQL++ latency and query plans, Search latency/hit counts, index update lag, timeouts/retries, mutation rates, and Data/Query/Index/Search Service resources. Set latency and result-count budgets for each API.

**Reactive APIs:** `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` can reduce thread blocking under high concurrent I/O in Spring WebFlux applications. Reactive **does not replace indexes**, fix an unindexed SQL++ query, or improve an FTS analyzer. Avoid `block()` in reactive pipelines and control backpressure/concurrency when combining search with multiple KV reads.

## 11. Practice Exercise

A store has 100,000 products in Couchbase. Each document has ID, name, brand, category, price, description, and stock. Choose the access path for each requirement:

1. User clicks product `product::p-203`.
2. User filters "in stock, price from 1 to 3 million, brand Nova".
3. User types "tai nghe chống ồn đeo êm" and wants results ordered by relevance.
4. After finding a product, user clicks "Buy"; the system must check current stock.
5. An admin updates a product description; search does not show the new description immediately.

**Suggested answers:**

| Requirement | Access Path | Explanation |
| --- | --- | --- |
| 1 | KV | Exact document key is known |
| 2 | SQL++ | Structured value filtering; consider indexes for brand, status, and price range |
| 3 | FTS | Requires text analysis and relevance |
| 4 | KV/write logic with CAS control or transaction | Search results do not represent authoritative stock |
| 5 | Monitor Search index updates and consistency/UX | Search indexes can lag behind mutations |

**Self-check questions:**

- Does `repository.findById` need a SQL++ secondary index? **No**, when accessing by exact key.
- Can `LIKE` in SQL++ search strings? **Yes**, but string pattern matching does not automatically provide ranking/analyzers like FTS.
- Is a Search index the same as an index on `(category, priceVnd)`? **No**; they serve different purposes and have different management models.
- Can FTS return IDs without returning full JSON bodies? **Yes**; the application can fetch documents or use fields stored in search hits per configuration.
- After a write, do KV, SQL++, and FTS share the same default data freshness? **Do not assume so**.
- Does adding `@Version` to an entity make Search indexes update instantaneously? **No**; `@Version` addresses CAS/optimistic locking on writes.

## 12. Conclusion

Choose **KV** when the document ID is known; choose **SQL++** when filtering, sorting, or aggregating structured fields; choose **FTS** when you need text analysis, term/phrase matching, and relevance ranking. These are three complementary access paths in Couchbase.

In the Spring Data Couchbase access layer, `CouchbaseRepository` and `CouchbaseTemplate` fit entity mapping, KV, and many SQL++ queries; the **Couchbase Java SDK Search API** adds full-text search. For performance and correctness, align buckets/scopes/collections, IDs, and each index type with real workloads; control result freshness, TTL, CAS, transactions, authorization, and authoritative re-verification before critical decisions.
