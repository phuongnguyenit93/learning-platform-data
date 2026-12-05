# Full-Text Search: Search Indexes and Querying via the SDK

In **Spring Data Couchbase**, Repository and `CouchbaseTemplate` are convenient for document CRUD, conditional queries, and entity mapping. However, when a product needs **natural-language text search**—searching by words/phrases, relevance ranking, highlights, facets, autocomplete, or searching across multiple fields simultaneously—a SQL++ `WHERE field LIKE ...` query is not necessarily the right solution.

Couchbase provides the **Search Service**, commonly known as **Full-Text Search (FTS)**, with dedicated **Search indexes** and search APIs. The Couchbase Java SDK lets you call `Cluster.searchQuery(...)` / `Scope.searchQuery(...)` or the `search(...)` API accepting `SearchRequest`. The results are **search hits** with IDs, scores, highlights, and metadata—**not automatically complete Spring Data entities**.

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer with document mapping, Repository, `CouchbaseTemplate`, and SQL++; and understanding bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs under performance, consistency, and operational requirements.

**Key Thesis:** The Search Service is a **dedicated indexed read path**. Search matches can lag behind source documents; relevance scores are not immutable ordering; highlight fragments are not authoritative data for updates or authorization. Design **search queries, mapping, security, hydration, and freshness** as an explicit contract.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `KV get`, SQL++/GSI, and Search Service/FTS by use case.
2. Design a Search index with mappings for scope, collection, text, keyword, numeric, and datetime fields.
3. Understand analyzers/tokenization, field mappings, stored fields, and doc values for full-text search, highlighting, facets, and sorting.
4. Use Couchbase Java SDK `SearchQuery.match`, `matchPhrase`, `prefix`, `conjuncts`, and `queryString` with proper semantics.
5. Distinguish **global Search indexes** from **scoped Search indexes**, calling the right `Cluster` or `Scope` API.
6. Read `SearchResult`, `SearchRow`, IDs, scores, fragments, fields, and search metadata without forcing them into entities.
7. Limit results, build facets, highlights, and paginate with awareness of ranking stability and changing data.
8. Explain default Search index consistency and use `MutationState`/`consistentWith(...)` for read-your-own-writes where applicable.
9. Use Search to retrieve IDs, then hydrate DTOs or entities via KV/Repository when needed, handling mismatches and authorization.
10. Build sync/reactive SDK adapters and test ranking, Vietnamese Unicode handling, tenant isolation, lag, and performance.

## 2. When to Use FTS Instead of KV or SQL++?

An e-commerce system has the collection `shop.catalog.products`, where each document looks like:

~~~json
{
  "tenantId": "tenant-01",
  "type": "product",
  "name": "Cà phê rang mộc Đà Lạt",
  "description": "Hạt Arabica rang vừa, hương trái cây nhẹ",
  "category": "COFFEE",
  "active": true,
  "priceCents": 145000,
  "createdAt": "2026-11-20T08:15:00.000Z"
}
~~~

The document key may be `product::sku-1001`. Product requirements:

- Users enter `"cà phê rang"` and see matching results whether the words appear in `name` or `description`.
- Results are ordered by **relevance score**, optionally boosting name over description.
- Matched text snippets are highlighted.
- Filtering by tenant, active status, and category, plus returning category facets.
- Returning at most a bounded number of hits, with next-page or load-more support.

Comparing the three access paths:

| Path | Typical Query | Strengths | Limitations to Remember |
| --- | --- | --- | --- |
| **KV** | `collection.get("product::sku-1001")` | Reading a document by known key; CAS/TTL/expiry | Cannot run arbitrary multi-key full-text search |
| **SQL++ with GSI** | `SELECT ... WHERE category = ... ORDER BY price` | Structured predicates, joins, aggregations, paging | No built-in linguistic analyzers, relevance ranking, or highlights like Search |
| **Search Service/FTS** | `SearchQuery.match("cà phê").field("name")` | Token matching, scoring, facets, highlighting | Search index is derived data with lag and its own mapping |

FTS **does not replace all SQL++**. If the problem is "fetch an exact ID," KV is usually simpler. If it is "accurately count PAID orders" or business joins, SQL++/aggregation fits better. For natural text and relevance ranking, Search is the candidate to evaluate.

## 3. Data Flow Diagram

~~~text
                           Couchbase Data Service
                             Bucket shop
                             Scope catalog
                             Collection products
                                    |
                          document mutation stream
                                    |
                                    v
                           Couchbase Search Service
                         Search index: products-text
                         token / inverted index / metadata
                                    ^
                                    | search request
Application service ── SDK Search API ───> SearchResult
                                    |
                             hits: ID + score
                                    |
                  optional hydrate via KV / Repository
                                    |
                          ProductSearchResponse
~~~

Key takeaways:

1. Source documents still live inside the **Couchbase collection**.
2. The Search index must be **created and configured** explicitly; SDK queries do not auto-create indexes.
3. The Search Service ingests source data to build the index per mapping/analyzer rules.
4. The index may **lag behind** recent mutations.
5. Search hits typically carry ID, score, optional stored fields/highlights, and metadata—not necessarily the full document body.
6. If fresher bodies are required, follow up with KV reads by ID after searching, while handling documents modified or deleted in between.
7. The Search Service and GSI Index Service are **two distinct indexing paths** with different optimization capabilities and consistency models.

## 4. Full-Text Search Is Not Keyword `LIKE`

Example SQL++:

~~~sql
SELECT META(p).id AS id,
       p.name,
       p.description
FROM `shop`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND LOWER(p.name) LIKE "%ca phe%"
LIMIT 20;
~~~

This query depends on string matching, Unicode handling, normalization, and SQL++ index/query plans. It does not produce an FTS relevance score, nor does it provide stemming, tokenization, phrase matching, or highlights out of the box.

A Search query can be written as:

~~~java
SearchQuery.match("cà phê")
        .field("name");
~~~

However, actual results depend on the **analyzer configured on `name`**. If the analyzer does not handle Vietnamese diacritics, whitespace, and casing as needed, a user typing `"ca phe"` may not match `"cà phê"`. Full-text search is a **linguistic analysis and indexing model**, not "faster `LIKE`."

## 5. Preparing the Search Service and Index

Before calling the SDK, the environment requires:

1. A Couchbase deployment running the **Search Service** with appropriate topology and access permissions.
2. Existing bucket `shop`, scope `catalog`, and collection `products`.
3. Sample data and a consistent field schema.
4. A Search index created at the **bucket/cluster level** or **scope level**, depending on version and requirements.
5. Type/collection mapping selecting `catalog.products` accurately.
6. Field mappings/analyzers matching query needs.
7. An active index state that has ingested enough data for testing.
8. A user/role authorized to search the target index/keyspace.

In the Couchbase Web Console, you can navigate to Search, create a Search index, name it, select the bucket or scope, and configure mappings. For production governance, put **index definitions into deployment pipelines and version control** via proper operational tooling instead of ad hoc UI edits.

### Why Simply Creating a Named Index Is Not Enough

An index named `products-text` without the right collection or field mappings can:

- Omit the target documents altogether.
- Accidentally index the entire bucket.
- Include unrelated document types.
- Fail to store fields requested via `SearchRow.fieldsAs(...)`.
- Lack doc values needed for facets or sorting.
- Use the wrong analyzer, causing erratic query matches.

A Search query succeeding with 0 hits does not prove no matching product exists.

## 6. Global Search Indexes vs. Scoped Search Indexes

Couchbase has supported **scoped Search indexes** since **Server 7.6** alongside traditional global indexes.

| Index Type | Identity Scope | Typical Query API |
| --- | --- | --- |
| Global Search index | Bucket/cluster-level index with a globally managed index name | `cluster.searchQuery(indexName, query)` or `cluster.search(indexName, request)` |
| Scoped Search index | Index belonging to a specific scope | `scope.searchQuery(indexName, query)` or `scope.search(indexName, request)` |

Example using a scoped index in `shop.catalog`:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Scope;
import com.couchbase.client.java.search.SearchRequest;
import com.couchbase.client.java.search.SearchResult;
import com.couchbase.client.java.search.SearchQuery;

Scope scope = cluster.bucket("shop").scope("catalog");

SearchResult result = scope.search(
        "products-text",
        SearchRequest.create(SearchQuery.match("cà phê")
                .field("name")));
~~~

**Version cross-check:** `SearchRequest` and `search(...)` belong to the newer Search API designed for both text and vector/hybrid queries; `searchQuery(...)` remains the traditional text-query path. Exact signatures and scoped-index support depend on SDK/Server versions. Never call `Cluster.searchQuery(...)` for a scoped index expecting it to locate the index automatically.

### Do Not Confuse Index Scope with Indexed Collections

A scoped index under `shop.catalog` can define mappings for one or more supported collections. Placing the index "in catalog" **does not mean** every collection is indexed or every field is searchable.

Keyspace addressing and Search index coverage must be configured and tested independently.

## 7. Mapping Should Start from Search Requirements

Suggested design for `products`:

| JSON Field | Type in Search Index | Purpose |
| --- | --- | --- |
| `name` | text, analyzer chosen for the data | Match/search, scoring, highlights |
| `description` | text | Secondary full-text search |
| `category` | keyword / unsplit text as appropriate | Category filtering and term facets |
| `tenantId` | keyword / exact-match appropriate | Mandatory tenant filtering |
| `active` | boolean | Show active products only |
| `priceCents` | number | Numeric ranges, facets/sorting with doc values |
| `createdAt` | datetime in standard format | Date ranges, sorting |

This is a **target mapping specification**, not a complete Search index configuration JSON payload. In a real index, `type`, analyzer, `index`, `store`, `docvalues`, and source type mappings must follow your Server version's Couchbase schema.

### Static vs. Dynamic Mappings

**Dynamic mapping** quickly indexes many fields, but easily bloats index size and accidentally indexes fields never meant to be searched. **Static mapping** requires declaring fields explicitly, yields fewer surprises, and helps control cost and security.

When products contain sensitive fields such as `internalNotes`, `costPrice`, or PII, **index only the fields required for search** and minimize stored fields. Application-level authorization remains mandatory; "not storing" a field does not turn an index into an authorization control.

## 8. Analyzers and Vietnamese Text Data

The Search Service uses analyzers to turn strings into **tokens**. An analyzer can include a tokenizer, lowercase filter, char filters, and token filters.

Example text:

~~~text
Cà phê rang mộc Đà Lạt
~~~

Users may type:

~~~text
cà phê
ca phe
cafe
rang moc
Đà Lạt
da lat
~~~

**Never assume** these strings match each other automatically. During design, verify:

- Unicode normalization and UTF-8 storage format.
- Case sensitivity.
- Vietnamese diacritics and accented vs. unaccented search requirements.
- Multi-syllable Vietnamese word segmentation.
- Tokenization around special characters, hyphens, and SKUs.
- Stop words, stemming, or custom analyzers where genuinely appropriate.
- Whether query-time analysis aligns with index-time analysis.
- Whether a dedicated **search-normalized field** such as `nameSearch`, produced by a reliable data pipeline, is needed.

### Minimal Analyzer Test Matrix

| Document Name | Query | Expected Business Result |
| --- | --- | --- |
| Cà phê rang mộc | cà phê | Match |
| Cà phê rang mộc | ca phe | Match if accent-folding is supported |
| Điện thoại thông minh | điện thoại | Match |
| Áo sơ mi nam | áo sơ mi | Phrase match |
| SKU-AB-123 | AB-123 | Exact SKU match if field mapping is designed for it |

Tests must run against a real Search index, not just unit-testing the Java query builder. An English analyzer is not a suitable default for all Vietnamese text.

## 9. `index`, `store`, and `docvalues` Are Not Synonyms

In field mappings:

- **`index`**: allows the field to be searched according to its configured type.
- **`store`**: allows the Search Service to return the field value directly inside hits when requested.
- **`docvalues`**: auxiliary data structures enabling operations such as facets and sorting.
- **`analyzer`**: controls how text is tokenized and normalized.
- **`type`**: text, number, datetime, boolean, geopoint, etc., as supported.

For instance, `SearchOptions.fields("name")` **will not return the name value** if that field is not stored in the Search index. To avoid storing large data inside the index, you can fetch IDs only and hydrate via KV.

Choices around `index`, `store`, and `docvalues` impact storage footprint, indexing cost, latency, and privacy. Do not enable every option on every field unless the workload requires it.

## 10. Writing a Simple Text Query with the SDK

Example with a global index named `idx-products-text`:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.search.SearchQuery;
import com.couchbase.client.java.search.SearchResult;
import com.couchbase.client.java.search.SearchRow;

SearchResult result = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê")
                .field("name"));

for (SearchRow row : result.rows()) {
    System.out.println("Document ID: " + row.id());
    System.out.println("Score: " + row.score());
}
~~~

`Cluster.searchQuery` takes a **global Search index** name and a `SearchQuery`. If the index is scoped, switch to the corresponding `Scope`.

Do not confuse with SQL++:

~~~java
// SQL++ runs on the Query Service:
cluster.query("SELECT ...");

// Search Service:
cluster.searchQuery("idx-products-text",
        SearchQuery.match("cà phê"));
~~~

The two paths differ in query language, indexes, result shapes, and consistency.

## 11. Common `SearchQuery` Types

| Query Builder | Meaning | Example Use Case |
| --- | --- | --- |
| `SearchQuery.match(text)` | Analyzes input and matches tokens | Name / description |
| `SearchQuery.matchPhrase(text)` | Matches analyzed phrase in sequence | Phrase match on product names |
| `SearchQuery.term(term)` | Term-level match per indexed representation | Exact codes / tags / tenant per exact policy |
| `SearchQuery.prefix(prefix)` | Matches terms with prefix | Prefix suggestions on suitable fields |
| `SearchQuery.wildcard(pattern)` | Pattern over indexed terms | Controlled wildcard searches |
| `SearchQuery.regexp(regex)` | Regular expression over indexed terms | Special cases with cost bounds |
| `SearchQuery.numericRange()` | Numeric interval | Price, rating |
| `SearchQuery.dateRange()` | Date interval | New arrivals |
| `SearchQuery.conjuncts(...)` | Logical AND of subqueries | Text + tenant + active |
| `SearchQuery.disjuncts(...)` | Logical OR of subqueries | Match name or description |
| `SearchQuery.queryString(text)` | Dedicated query-string syntax | Only when that parser is genuinely needed |

Phrase search example:

~~~java
SearchQuery query = SearchQuery
        .matchPhrase("cà phê rang")
        .field("name");
~~~

Prefix search on a text field:

~~~java
SearchQuery query = SearchQuery
        .prefix("ara")
        .field("name");
~~~

**Warning:** prefix, wildcard, and regexp operate on **indexed terms**, not automatically on the raw unanalyzed string. Matching SKUs, barcodes, or fixed codes typically requires keyword mapping and a dedicated exact-match policy.

Never allow clients to supply unbounded regular expressions or overly broad wildcards; they can make queries expensive or create unpredictable load.

## 12. Combining Text, Tenant, and Status in One Search Query

Example business rule: search only active products of `tenant-01` matching keywords in the name.

~~~java
SearchQuery query = SearchQuery.conjuncts(
        SearchQuery.match("cà phê").field("name"),
        SearchQuery.term("tenant-01").field("tenantId"),
        SearchQuery.booleanField(true).field("active")
);
~~~

Index configuration must ensure:

- `tenantId` is indexed with **exact-match** semantics so analyzers do not split tenant tokens.
- `active` has an appropriate boolean field mapping.
- `name` uses the required text analyzer.
- Default mapping does not accidentally index all tenant data without permission checks.
- Any `OR` branches over text stay **nested inside** the `AND tenant/active` condition.

Logical structure:

~~~text
tenantId = authenticatedTenant
AND active = true
AND (
    name matches text
    OR description matches text
)
~~~

When OR-ing two fields, place `SearchQuery.disjuncts(...)` **inside** `SearchQuery.conjuncts(...)`; never place the tenant filter in a top-level OR branch.

**Security rule:** obtain the tenant from the authentication/authorization context—never trust a client-selected parameter. If an index spans multiple collections or document types, add appropriate scope filters and re-verify every hit ID before hydrating or returning content.

## 13. `queryString(...)` Has Its Own Syntax and Input Risks

~~~java
SearchQuery query = SearchQuery.queryString(
        "name:cafe AND category:COFFEE");
~~~

`queryString(...)` interprets operators, field prefixes, and syntax rules of the Search parser rather than treating the input as a literal match string.

Therefore, for end-user free-text search boxes, prefer:

~~~java
SearchQuery query = SearchQuery
        .match(userText)
        .field("name");
~~~

combined with a query tree enforcing **server-side field allowlists and filters**.

If the product requires "advanced search syntax," bound input length, token complexity, allowed fields, input escaping/validation, and query quotas. Never treat `queryString` as equivalent to safe SQL++ parameter binding by default.

## 14. Reading `SearchResult` and `SearchRow`

Example:

~~~java
SearchResult result = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê"),
        searchOptions().limit(10));

for (SearchRow hit : result.rows()) {
    String id = hit.id();
    double score = hit.score();
    String index = hit.index();

    System.out.printf(
            "id=%s score=%f index=%s%n",
            id, score, index);
}

long reportedTotal = result.metaData()
        .metrics()
        .totalRows();
~~~

Useful `SearchRow` members:

- `id()`: document ID of the hit.
- `index()`: Search index that produced the hit.
- `score()`: relevance score calculated by the Search Service.
- `fieldsAs(...)`: decodes requested stored fields.
- `fragments()`: highlighted snippets if requested.
- `locations()`: match positions as provided by the Search Service.
- `explanation()`: score explanation details when explain is enabled.

`SearchResult.metaData()` exposes metrics and **can contain errors or partial failures** even when some hits were returned. If an API requires **complete** results rather than best-effort, inspect metadata errors per the SDK contract instead of only catching exceptions.

**Reported total** is a Search statistic at the query/index state—it does not prove all source documents have been indexed or guarantee an invariant count across requests.

## 15. A Search Hit Is Not a Spring Data Couchbase Entity

Illustrative hit:

~~~json
{
  "id": "product::sku-1001",
  "score": 2.87,
  "fields": {
    "name": "Cà phê rang mộc Đà Lạt"
  }
}
~~~

This is a conceptual illustration, **not the complete standard JSON response** across all SDK versions. Returned fields depend on `store` and `SearchOptions.fields(...)`.

A Spring Data entity might look like:

~~~java
@Document
@Scope("catalog")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Version
    private Long version;

    private String name;
    private String description;
    private String tenantId;
    private boolean active;
    private long priceCents;
}
~~~

An `id+score` hit lacks the full body, `@Version` metadata, and source document CAS. Never construct a partial `Product` from a Search hit and pass it to `repository.save(...)`—that can drop fields or overwrite versions.

Use an explicit read model instead:

~~~java
public record ProductHit(
        String documentId,
        double score,
        String displayName) {}
~~~

If you need the full entity or current values, **hydrate** via KV or Repository by ID and handle discrepancies between the index and source data.

## 16. Example SDK Adapter for Searching by Name

Below is a custom read adapter for a **global Search index** where `name` is configured as searchable and stored:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.search.SearchQuery;
import com.couchbase.client.java.search.SearchResult;
import com.couchbase.client.java.search.SearchRow;
import com.couchbase.client.java.search.SearchOptions;
import com.couchbase.client.java.json.JsonObject;

import java.util.List;

import static com.couchbase.client.java.search.SearchOptions.searchOptions;

public record ProductHit(
        String documentId,
        double score,
        String displayName) {}

public List<ProductHit> searchByName(
        Cluster cluster,
        String input,
        int limit) {

    if (input == null || input.isBlank()
            || input.length() > 120) {
        throw new IllegalArgumentException("Invalid search text");
    }
    if (limit < 1 || limit > 50) {
        throw new IllegalArgumentException("Invalid limit");
    }

    SearchQuery query = SearchQuery
            .match(input.trim())
            .field("name");

    SearchResult result = cluster.searchQuery(
            "idx-products-text",
            query,
            searchOptions()
                    .limit(limit)
                    .fields("name"));

    return result.rows().stream()
            .map(hit -> {
                JsonObject fields = hit.fieldsAs(JsonObject.class);
                return new ProductHit(
                        hit.id(),
                        hit.score(),
                        fields.getString("name"));
            })
            .toList();
}
~~~

In practice, the adapter needs tenant/authorization filters, observability, timeouts, and error mapping. This example **intentionally focuses on shape** and assumes `name` is stored in the Search index. If not stored, `fieldsAs(...)` may miss `name`; define a fallback/hydration policy instead of blindly propagating null as the product name.

A multi-tenant-safe adapter **must not use** this unfiltered snippet as-is; apply tenant/active predicates and verify permissions before returning content.

### Why Keep an Adapter Instead of SDK Calls in Controllers?

- Controllers remain decoupled from Search index names and low-level APIs.
- Index aliases/names can change without breaking domain APIs.
- Normalization, tenant filters, and error policies live in one place.
- Unit tests mock the port; integration tests verify real Search behavior.
- Easy to swap or combine with SQL++ when business conditions evolve.

## 17. Highlights and Safe Rendering

The Search Service can return **highlight fragments** for requested fields:

~~~java
import com.couchbase.client.java.search.HighlightStyle;

SearchResult result = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê").field("description"),
        searchOptions()
                .limit(10)
                .highlight(HighlightStyle.HTML, "description"));

for (SearchRow row : result.rows()) {
    System.out.println(row.fragments());
}
~~~

**Keep these distinctions clear:**

1. Highlight fragments exist only for presenting **matches**, not as the full body.
2. Do not assume they are always present if field/mapping/query settings differ.
3. When returning HTML fragments to a UI, enforce encoding/sanitization and safe rendering. Indexed content may include user-supplied strings.
4. Never inject highlight HTML into `innerHTML` unchecked due to XSS risk. Choose suitable highlight styles/formats and escape text properly.
5. Highlighting does not make data fresher; fragments still reflect the index version.
6. Never save highlights back as source documents or use them as the basis for entity edits.

## 18. Facets: Not SQL++ `GROUP BY` and Not Free

An online store UI filters results by `category`. The Search Service supports term facets:

~~~java
import com.couchbase.client.java.search.SearchFacet;
import java.util.Map;

Map<String, SearchFacet> facets = Map.of(
        "categories", SearchFacet.term("category", 10));

SearchResult result = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê"),
        searchOptions()
                .limit(20)
                .facets(facets));
~~~

Facets let the UI display bucketed counts computed in **the context of the Search query**, rather than a SQL++ query counting the whole collection under arbitrary predicates.

Prerequisites:

- `category` must be indexed with facet-compatible mapping.
- `docvalues` may be required depending on Search index configuration.
- Facet bucket limits, results, and accuracy depend on query/index state and Server capabilities.
- If Search encounters partial errors or index lag, facet counts may not reflect all source documents.
- Never treat facet counts as transactional/accounting figures requiring a snapshot.

If the UI needs periodic exact counts over source state, use SQL++ `GROUP BY` or an aggregation pipeline with its own consistency contract.

## 19. Ranking, Scores, and Ordering

By default, Search orders hits by **descending relevance score**. `row.score()` is a ranking score, not price, creation time, CAS, or a global sequence number.

Sorting can be customized:

~~~java
import com.couchbase.client.java.search.SearchSort;

SearchResult result = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê"),
        searchOptions().sort(
                SearchSort.byScore(),
                SearchSort.byField("name")));
~~~

Verify sort behavior against the API and mapping: sorted fields need compatible index/docvalues structures, and ASC/DESC rules must be configured properly. Do not assume `byField("name")` works on any analyzed text field without dedicated mapping.

### Score Is Not an Immutable Pagination Cursor

When new documents are indexed, analyzers/indexes change, or keywords vary, scores can shift. Two hits with identical scores can swap places without a deterministic tie-breaker.

Therefore:

- Default relevance sorting suits interactive search, but can **duplicate or skip** items across pages on changing datasets.
- When sorting by field, configure a field with deterministic ordering plus a unique hit-level tie-breaker.
- Never use CAS as a temporal tie-breaker.
- If the product requires snapshot exports, design dedicated snapshots or result materialization.

## 20. Limit, Skip, and Deep Pagination Cost

In the Java SDK:

~~~java
SearchResult page = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê"),
        searchOptions()
                .skip(20)
                .limit(10));
~~~

- `limit(10)` caps the response at 10 hits.
- `skip(20)` skips the first 20 hits in Search order.
- By default, the Search Service returns only the top hits (per SDK documentation, typically **10** from offset 0).
- Deep `skip` forces the server to process many hits before discarding them; do not assume O(1).
- Search rankings and indexes can change between requests, so paging does not create a snapshot.

### Should You Display `totalPages`?

Search metadata includes a reported hit total, however:

- The total reflects the index/query state, not necessarily real-time source state.
- Search queries may suffer errors or partial results.
- Totals and scores can shift while the user navigates pages.
- Never deduce "page 4 will always have 10 results" from an earlier total.

For products that only need "Load more," you can request `pageSize + 1` hits to determine `hasNext` for the current query, though this still does not create a snapshot or eliminate relevance-order drift.

### Deep Pagination

When hit counts are large, enforce a maximum skip/page cap, encourage narrower filters, and evaluate **search-after** or pagination features supported by your Server/SDK versions. Never build DIY keyset pagination on `score` as though it were immutable.

## 21. Search Consistency: Viewing Current Index State by Default

A new document may be acknowledged by KV `collection.upsert(...)` before the Search index ingests the mutation.

~~~text
T0   Product does not exist yet
T1   KV upsert(Product) succeeds
T2   Immediate Search query
T3   Search index has not caught up yet -> no hits
T4   Index catches up -> hit appears
~~~

This is observable **indexing lag**, not automatically an SDK or Repository bug.

Per Couchbase Java SDK Search documentation:

- Default Search semantics resemble `NOT_BOUNDED`, reading the current index state.
- `SearchScanConsistency.NOT_BOUNDED` does not force the index to wait for all mutations.
- To support **read-your-own-writes (RYOW)**, supply a `MutationState` built from known mutation tokens and call `SearchOptions.consistentWith(...)`.
- Waiting for consistency can increase latency and risk timeouts under load.
- Never set **SQL++** `QueryScanConsistency.REQUEST_PLUS` thinking it configures Search queries the same way.

## 22. Example: `consistentWith(MutationState)`

SDK KV writes return a `MutationResult` that can carry a mutation token:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.kv.MutationState;
import com.couchbase.client.java.search.SearchQuery;
import com.couchbase.client.java.search.SearchResult;

import static com.couchbase.client.java.search.SearchOptions.searchOptions;

MutationResult mutation = products.upsert(
        "product::sku-1001",
        JsonObject.create()
                .put("name", "Cà phê rang mộc Đà Lạt")
                .put("tenantId", "tenant-01")
                .put("active", true));

MutationState state = MutationState.from(
        mutation.mutationToken()
                .orElseThrow(() -> new IllegalStateException(
                        "Mutation token unavailable")));

SearchResult result = cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê").field("name"),
        searchOptions().consistentWith(state));
~~~

Points to understand:

1. `MutationState` is built from the token of an **actually executed mutation**.
2. `consistentWith(state)` instructs the Search query to satisfy that consistency before returning results, within Server/SDK capabilities.
3. If the token is unavailable, **never** fabricate a dummy token; pick another policy.
4. Requests may wait longer or time out if the Search Service is slow.
5. This does **not** guarantee subsequent requests see the same snapshot, nor does it lock the document against later edits/deletes.
6. For a UI that just created a product and wants to search for it right away, this is a principled alternative to fixed `Thread.sleep(...)`.

**Do not enable RYOW indiscriminately on every Search request**: general search users tolerate minor index lag, whereas a "just created" screen may warrant the stronger contract.

## 23. SQL++ Scan Consistency Differs from Search Consistency

SQL++ example:

~~~java
cluster.query(
        "SELECT ... FROM `shop`.`catalog`.`products`",
        queryOptions().scanConsistency(
                QueryScanConsistency.REQUEST_PLUS));
~~~

Search example:

~~~java
cluster.searchQuery(
        "idx-products-text",
        SearchQuery.match("cà phê"),
        searchOptions().consistentWith(mutationState));
~~~

They interact with **different services and indexes**.

| Aspect | SQL++ | Search |
| --- | --- | --- |
| Typical index | GSI / Index Service | Search index / Search Service |
| Query builder | SQL++ text + `QueryOptions` | `SearchQuery`/`SearchRequest` + `SearchOptions` |
| Common consistency | `NOT_BOUNDED`, `REQUEST_PLUS`, and SDK mutation-state options | Search `NOT_BOUNDED` and `consistentWith(MutationState)` |
| Sorting | `ORDER BY` on values | Score/relevance or `SearchSort` |
| Result | SQL++ JSON rows | Search hits + scores/metadata |
| Index lag | Can occur | Can occur via its own pipeline |
| Multi-request snapshot | Not automatic | Not automatic |

A Search hit missing the latest mutation may stem from **Search indexing lag**; raising SQL++ scan consistency **does not fix** Search index lag.

## 24. Hydration: Search Finds IDs, KV Reads the Current Body

Search hits primarily give document IDs and metadata. When an endpoint needs the latest `priceCents` or fields not stored in the Search index, you can:

1. Search to obtain a scored list of IDs.
2. Use KV `get(id)` or Repository `findById(...)` in the matching collection.
3. Map the entity/read model and preserve Search hit ordering if the UI sorts by relevance.
4. Re-check authorization, `active`, and any conditions that must not be stale.
5. Handle missing documents, expired TTLs, or deletes occurring between the two steps.

~~~text
Search index:
  [product::1001(score=3.2), product::1010(score=2.8)]
                  |
                  +-- KV get("product::1001") -> fresh body
                  +-- KV get("product::1010") -> NotFound
                  |
                  v
API response: one hit displayed, without pretending both exist
~~~

### Why Re-Check Conditions After Hydration?

A Search result may match `active=true` at T0, yet the product switches to `active=false` at T1 before KV get runs. If disabled items must stay hidden from the UI, the hydration step should enforce **current state** per application contract.

Especially in multi-tenant setups:

- The Search query must enforce the right tenant filter.
- KV gets by ID must also be **authorized**—never blindly trust IDs returned by the Search index.
- Never use raw Search stored fields as the authority for access control.
- When a Search index covers multiple collections, track each hit's collection for hydration; **a document ID alone does not distinguish keyspaces**.
- Keep indexes single-collection for simpler flows, or design explicit hit metadata/routing.

### N+1 Reads and Performance

Hydrating 20 hits can trigger up to 20 KV gets. Use async/reactive SDK calls with bounded concurrency while preserving display order; avoid firing thousands of unbounded concurrent gets.

If most UI views only need names and snippets, storing a minimal set of fields can reduce KV reads—just weigh privacy, freshness, and index size tradeoffs.

## 25. Reactive Search Does Not Mean Cheaper Results

The Java SDK offers a reactive Search API:

~~~java
import com.couchbase.client.java.ReactiveCluster;
import com.couchbase.client.java.search.SearchQuery;
import com.couchbase.client.java.search.ReactiveSearchResult;
import com.couchbase.client.java.search.SearchRow;
import reactor.core.publisher.Flux;

public Flux<ProductHit> searchReactive(
        ReactiveCluster cluster,
        String text) {

    return cluster.searchQuery(
            "idx-products-text",
            SearchQuery.match(text).field("name"),
            searchOptions().limit(20))
        .flatMapMany(ReactiveSearchResult::rows)
        .map(row -> new ProductHit(
                row.id(),
                row.score(),
                row.fieldsAs(JsonObject.class).getString("name")));
}
~~~

Here `ReactiveCluster` comes from `cluster.reactive()` on the **Spring-managed `Cluster`**, without creating a new connection per request.

Reactive gives composable publishers, subscription cancellation, and backpressure management. However:

- It does not turn a Search query into a KV get.
- It does not limit the server to 20 hits unless `SearchOptions.limit(...)` is set.
- Downstream `Flux.take(20)` is not equivalent to an optimized Search execution plan.
- It does not add snapshots or RYOW unless consistency is explicitly configured.
- Never call `block()` on the WebFlux event loop.
- Never call `subscribe()` inside a service and return another publisher unless intentionally managing an isolated lifecycle.

### Should You Use `collectList()`?

If an API returns an object with `items` and `hasNext`, collecting up to `pageSize + 1` hits into `Mono<SearchWindow>` is fine—as long as **server-side `limit` is enforced in the Search Service** first rather than collecting an unbounded stream and slicing in Java.

## 26. Divergence Between Score Ordering and Async Hydration

If the Search Service returns:

~~~text
1. product::A, score 4.0
2. product::B, score 3.0
3. product::C, score 2.0
~~~

and you write:

~~~java
hits.flatMap(hit -> loadProductById(hit.id()))
~~~

hydration results can complete in a different order:

~~~text
B -> C -> A
~~~

At that point the UI accidentally **loses relevance ordering**.

When ordering must be preserved, use `concatMap(...)` or `flatMapSequential(...)` with bounded concurrency/buffering:

~~~java
Flux<ProductCard> cards = hits.concatMap(hit ->
        loadProductCardReactive(hit.id())
                .map(card -> card.withScore(hit.score())));
~~~

`loadProductCardReactive(...)` and `withScore(...)` are **illustrative application functions**, not built-in Spring Data/Couchbase SDK APIs.

When an ID no longer exists, decide whether to skip, log a warning, or return an error. Never turn an authorization failure into "skip item" merely to hide unauthorized records if the security contract requires rejecting the entire request.

## 27. Search Indexes Do Not Enforce Authorization Automatically

Suppose a Search index holds data for multiple tenants. Querying:

~~~java
SearchQuery.match("cà phê").field("name");
~~~

without a tenant filter can return IDs from any tenant readable by the service's SDK credentials.

The system must:

1. Obtain the tenant from the authenticated token/principal—never trust a self-asserted query parameter.
2. Apply a **tenant filter** in the Search query and verify exact-match mapping on the tenant field.
3. Filter by type discriminator/collection/active status when required by the contract.
4. Re-verify tenant/permissions during KV hydration.
5. Prevent clients from choosing arbitrary Search indexes or passing raw `SearchQuery.queryString` without an allowlist.
6. Never expose stored fields, highlights, facets, or total counts from another tenant.
7. Restrict Search Service and Data Service RBAC under the principle of least privilege.
8. Avoid logging raw queries containing PII, sensitive data, or private keywords.

**Search hits and facet counts can leak information even without returning document bodies.** Security must be enforced before reading metadata, not only before KV get.

## 28. TTL, CAS, and Transactions in Search Flows

A document with TTL can expire and later disappear from the Search index. Depending on lag, a brief window may occur where Search still returns a hit while KV get returns not found.

CAS:

- `SearchRow` is not an entity carrying a ready-to-use mutation CAS.
- To update a `Product`, read the current body and CAS from KV or use Repository `@Version` appropriately.
- Never use `score`, `index`, or Search highlights as a CAS/version token.
- Never rewrite the entire document from Search index stored fields.

Transactions:

- A Search query **does not turn** its hits and subsequent KV gets into a multi-document transaction or snapshot.
- Data can change between the Search query and individual hydration reads.
- If the business needs an "as of T0" report, build a dedicated snapshot/versioned export or materialized result.
- Never hold a transaction open across multiple paginated Search HTTP requests.

## 29. Operating Search Indexes: Data, Replicas, and Cost

A Search index has an independent operational lifecycle from GSI:

- Index mappings and analyzers need versioning.
- Search nodes, partitions, and index replicas consume real infrastructure resources.
- Stored fields and docvalues increase index size.
- Dynamic mapping can bloat indexes with unnecessary fields.
- Indexing lag can grow under high mutation throughput.
- Rebalances and failovers can affect query latency and availability.
- Changing analyzers or mappings may require rebuilding/reindexing and convergence time.
- Index aliases (where supported) help manage index versioning and planned cutovers.
- RBAC and network connectivity to the Search Service must be verified.

### Diagnosing 0 Hits

Check these questions in order:

1. Are the index name and `Cluster`/`Scope` level correct?
2. Does the index mapping include `catalog.products`?
3. Does the document exist in the collection?
4. Has the index ingested the document yet?
5. Is `name` indexed with the right type and analyzer?
6. Does the `match` query analyze text as expected?
7. Are tenant/active filters excluding all hits?
8. Are there Search Service errors or partial results in metadata?
9. Do SDK credentials have permission to query the index?
10. Did a schema migration rename JSON fields?

Never "fix" 0 hits by turning off tenant filters or enabling bucket-wide dynamic mapping in production.

## 30. Monitoring and Benchmarking

Metrics to track:

| Metric | Question Answered |
| --- | --- |
| Search p50/p95/p99 latency | Are text, facet, and highlight queries fast enough? |
| Search index lag | How soon after a write do hits become visible? |
| Search total rows and partial errors | Are results complete as required? |
| Zero-hit rate | Are queries, mappings, or analyzers misconfigured? |
| Search Service CPU/memory/disk | Is the index oversized or are queries too expensive? |
| Indexing throughput/queue | Is the mutation stream falling behind? |
| Facet/highlight overhead | How much cost do presentation features add? |
| Deep skip latency | Do deep pages blow the latency budget? |
| Hydration KV get count/latency | Is N+1 hydration overhead significant? |
| Tenant filter violations | Is any hit metadata crossing boundaries? |
| Unicode accent match rate | Does Vietnamese search UX meet expectations? |

Benchmark on a representative corpus: fields with Vietnamese diacritics, similar product names, long names, overlapping keywords, and continuous document updates.

**Do not benchmark latency alone**; also validate ranking quality, exclusion of sensitive fields, tenant isolation, and post-update data accuracy.

## 31. Integration Testing Checklist

### A. Index/Mapping

- [ ] Search Service is running and index name/level matches.
- [ ] Index targets the exact bucket/scope/collection, not accidentally the whole bucket.
- [ ] `name`/`description` use text mapping with the chosen analyzer.
- [ ] `tenantId` uses exact-match, `active` uses boolean, and category facets use compatible types.
- [ ] Any field requested via `fields(...)` is configured as stored.
- [ ] Fields used for sorting/facets have doc values where needed.
- [ ] Index definitions are environment- and version-controlled.
- [ ] Index behavior is re-tested after mapping/analyzer changes and reindexed if needed.

### B. Search Queries

- [ ] `match`, `matchPhrase`, and `prefix` return expected results under the analyzer.
- [ ] Queries enforce `AND tenant/active` that cannot be bypassed by `OR` branches.
- [ ] User-supplied query input enforces length limits and field allowlists.
- [ ] `limit`/`skip` are bounded so responses never return excessive hits.
- [ ] Score sorting and tie-breakers (if any) behave as expected.
- [ ] Highlights cannot introduce XSS when rendered on the frontend.
- [ ] Facets reflect active query filters without leaking other tenants.
- [ ] Metadata errors are handled per completeness vs. best-effort requirements.

### C. Freshness and Hydration

- [ ] Right after a KV write, Search may not yet show the hit without consistency options.
- [ ] `consistentWith(MutationState)` works when a mutation token is available.
- [ ] TTL/deletes between Search and KV get are handled gracefully.
- [ ] Inactive or cross-tenant products never slip past hydration.
- [ ] Partial entities built from Search hits are never saved via Repository.
- [ ] Edit CAS is read from the current entity/KV record, never from score.
- [ ] Async hydration preserves relevance order.
- [ ] Search and SQL++ enforce distinct consistency semantics properly.

### D. Reactive and Operations

- [ ] WebFlux never calls `block()` on the event loop.
- [ ] Search enforces a server-side `limit` before `collectList()`.
- [ ] Policies cover query timeouts, cancellations, and partial errors.
- [ ] Search latency, indexing lag, CPU/disk, and KV hydration overhead are measured.
- [ ] Multi-tenancy and RBAC are tested against a real cluster.
- [ ] Unicode/Vietnamese diacritics are tested on a production-like corpus.
- [ ] Global vs. scoped Search indexes are tested against the pinned SDK/Server versions.

## 32. Hands-On Exercise

Build the API:

~~~http
GET /products/search?q=ca%20phe&category=COFFEE&page=0&size=20
~~~

**Part A — Index**

1. Create collection `shop.catalog.products` and seed documents with accented Vietnamese product names.
2. Create a scoped Search index `products-text` in `shop.catalog` (or a global index depending on version).
3. Configure mappings for `name`, `description`, `tenantId`, `active`, `category`, and `priceCents`.
4. Test the default analyzer with `"ca phe"` / `"cà phê"` and tune as required.
5. Decide which fields need `store` and `docvalues` and document the tradeoffs.

**Part B — SDK Query**

1. Call `Scope.search(...)`/`Scope.searchQuery(...)` for a scoped index, or `Cluster.searchQuery(...)` for a global index.
2. Combine the text query with exact-mapped tenant and active filters.
3. Return `ProductHit(id, score, displayName)`; do not map straight to a full entity.
4. Enforce `limit(size)` and `skip(page * size)` with strict upper bounds.
5. Add highlights on `description` and render them safely.
6. Add a term facet on `category` and inspect metadata.
7. Test oversized keywords/regexes and verify validation rejects them.

**Part C — Consistency & Hydration**

1. Create a new `Product` via KV and search immediately; observe indexing lag.
2. Capture `MutationState` from the mutation token and test `consistentWith(...)`.
3. Flip `active=false` after a hit appears; hydrate via KV and confirm the inactive item is filtered out.
4. Delete or expire a product via TTL between Search and KV get; ensure the app handles not-found cleanly.
5. Verify another tenant cannot see hits, facets, highlights, or totals.
6. Use a current KV get to obtain CAS when the next step edits the product.

**Part D — Reactive & Performance**

1. Implement reactive Search using `cluster.reactive().searchQuery(...)`.
2. Bound results at the Search Service rather than relying solely on `Flux.take(20)`.
3. When hydrating multiple IDs asynchronously, preserve score ordering.
4. Measure p95 latency with and without facets, highlights, and hydration.
5. Inspect Search Service resource usage and partial errors.
6. Write an ADR justifying Search over SQL++ `LIKE` using ranking/analyzer requirements and benchmark evidence.

### Self-Check Questions

1. How does an FTS index differ from a SQL++ GSI index?
2. Why cannot `WHERE name LIKE "%abc%"` automatically replace the Search Service?
3. At what SDK level should global vs. scoped Search indexes be queried?
4. How do analyzers affect accented vs. unaccented Vietnamese search?
5. Do `index`, `store`, and `docvalues` mean the same thing?
6. How do `SearchQuery.match`, `term`, and `queryString` differ?
7. Why must the tenant filter wrap all multi-branch `OR` queries?
8. Are `SearchRow.id()` and `score()` enough to build a complete `Product` entity?
9. Should you use Search score as CAS for conditional writes?
10. Why might `fields("name")` fail to return the name?
11. Is `getAllReplicas` directly related to the Search Service?
12. Is `SearchResult.metaData().metrics().totalRows()` an absolute, immutable count?
13. Why might a newly written document not appear in Search immediately?
14. What does `consistentWith(MutationState)` solve, and what does it not guarantee?
15. Does SQL++ `REQUEST_PLUS` automatically apply to `searchQuery`?
16. Why can hydration return fewer items than the initial Search hits?
17. Why can `flatMap` hydration break relevance order?
18. When is a materialized snapshot needed instead of Search pagination?

## 33. Official Documentation and Version Notes

- [Couchbase Java SDK — Search](https://docs.couchbase.com/java-sdk/current/howtos/full-text-searching-with-sdk.html): `SearchQuery`, `SearchResult`, `SearchRow`, scoped/global indexes, facets, highlights, consistency, and reactive APIs.
- [Couchbase Server — Search Index JSON Properties](https://docs.couchbase.com/server/current/search/search-index-params.html): index definitions, type mappings, analyzers, stored fields, docvalues, and replicas.
- [Couchbase Server — Customize a Search Index](https://docs.couchbase.com/server/current/search/customize-index.html): creating index configs, type mappings, and analyzers.
- [Couchbase Server — Document/Field Mappings](https://docs.couchbase.com/server/current/search/about-mappings.html): scope/collection type mappings and schema boundaries.
- [Couchbase Server — Search Request JSON Properties](https://docs.couchbase.com/server/current/search/search-request-params.html): request syntax, pagination, sorting, and Search results.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): reading current documents/CAS, mutation tokens, and expiry.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): Query Service differences, scan consistency, and SQL++ options.
- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): entity mapping, Repository queries, and domain access.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): lower-level control than Repository, mapping, and SDK options.
- [Couchbase Java SDK — Reactive/Async APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): reactive APIs, backpressure, and non-blocking execution.

**Version notes:** Couchbase Server added scoped Search indexes and vector/hybrid capabilities across 7.6+ releases. Exact `SearchRequest`, `Scope.search(...)`, field mappings, Search index options, and pagination features depend on your pinned **Couchbase Server/Java SDK/Spring Data Couchbase** versions. Examples illustrate a Spring-managed `Cluster` and Couchbase Java SDK 3.x; during implementation, verify package names, API signatures, Search index config, indexing results, and integration tests. This Markdown authoring step does not replace technical Content QA.

> **Key Takeaway:** Full-Text Search is **Search Service + Search index + analyzer + query/hit model**, not an auto-optimized `LIKE`. Query the right global or scoped index, choose minimal mappings, enforce tenant/permission filters safely, account for Search index lag, and use `consistentWith` when read-your-own-writes is required. Search hits are only search results; to operate on entities, hydrate from source data, inspect current state and CAS, and handle divergence between index and documents.
