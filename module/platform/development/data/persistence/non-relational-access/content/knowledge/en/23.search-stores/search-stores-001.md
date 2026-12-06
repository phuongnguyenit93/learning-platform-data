# Elasticsearch or OpenSearch as a Search Index

A Java learning platform stores course information in MongoDB or Cassandra, but the course discovery screen needs to search for **"java bảo mật"** ("java security"), rank the most relevant results, filter by organization, publication status, tags, and date range. If it only reads by ID or filters on a partition key, the application struggles to perform full-text search, term suggestions, and facet aggregations at a reasonable cost. **Elasticsearch** or **OpenSearch** can receive a **search-optimized copy** of the data to serve this type of query.

**A search index is typically a read model built from a primary data source**, not a default database replacing all business transactions. When a course changes its title, the application must save the change in the authoritative source, synchronize it to the search index, and accept that search results may **lag**. When deleting a course or revoking permissions, the system must process deletion events and avoid returning data that is no longer permitted.

This lesson belongs to the **Search Stores** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the learning path exploring how Java applications access NoSQL document, key-value, wide-column, and graph models with MongoDB, Redis, Cassandra, and Neo4j, this lesson adds the role of Elasticsearch/OpenSearch as a **search-serving index**. The focus is on read/write design, drivers/APIs, mapping, analyzers, indexing, consistency, scaling, synchronization failures, and testing.

After this lesson, you will be able to:

- Distinguish **source of truth**, **search document**, **index**, **alias**, **inverted index**, and **search projection**.
- Choose Elasticsearch/OpenSearch for full-text search, filtering, ranking, and faceting, while knowing when to query the primary data source.
- Design a **mapping** with **text**, **keyword**, numeric, date, and sortable/aggregatable fields; understand the limits of dynamic mapping.
- Understand **analyzers**, tokenization, normalization, accented/unaccented Vietnamese search, and **match** versus **term**.
- Write Query DSL with **bool.must/filter**, **multi_match**, **sort**, page limits, and tenant scope.
- Call the search API from Java, passing values as JSON data rather than letting clients write arbitrary queries.
- Design synchronization from MongoDB/Cassandra/DynamoDB/Neo4j via **outbox/CDC**, bulk indexing, retries, idempotency, and deletion handling.
- Organize **reindex/alias swap**, monitor synchronization lag, and test on near-production data.

## 1. Why Do We Need a Separate Search Store?

An operational datastore is typically optimized for a specific access pattern:

| Storage Source | Typical Strengths | Search Queries That Can Be Difficult |
| --- | --- | --- |
| **MongoDB** | Documents, ID-based reads/writes, and pre-designed filters/indexes | Language ranking, suggestions, and complex faceting depending on features/indexes |
| **Redis** | Fast key-based reads, caching, small data structures | Full-text search beyond keys is not built into core Redis |
| **Cassandra** | Scalable reads/writes by partition/clustering key | Arbitrary queries on non-key fields |
| **Neo4j** | Relationships and graph traversal | Full-text ranking combined with faceting requires separate indexes/models |
| **DynamoDB** | GetItem/Query by partition/sort key | Non-key queries often require GSIs/projections; full-text search is not the primary goal |
| **Elasticsearch/OpenSearch** | Full-text queries, relevance scores, filters, aggregations | Does not automatically replace all transactional invariants, joins, or workflows |

Primary databases may have their own search features depending on the version or managed service. This table describes **architectural roles**, not a claim that they are completely incapable of text search.

For example:

~~~text
GET /catalog/search?q=java%20bao%20mat
    &level=INTERMEDIATE
    &language=vi
    &sort=relevance
    &pageSize=20
~~~

The API needs to split the query into tokens and match against **title/description/tags**; prioritize title; show only PUBLISHED courses belonging to an authorized tenant; filter by level/language; and return a page with facets if needed. Elasticsearch/OpenSearch receives a prepared copy to run these queries. Critical operations such as enrollment, charging, revoking access, and payment status transitions still require a **write model** and workflows with clear guarantees.

### 1.1. A Search Index Does Not Need Every Source Field

~~~text
Source of truth: Course aggregate
  courseId, tenantId, title, description, tags, status,
  publishedAt, priceCents, auditLog, draftNotes, teacherEmail,
  paymentRules, visibilityPermissions, revision, ...

Search document: CourseSearchDocument
  tenantId, courseId, title, publicDescription, tags,
  level, language, status, publishedAt, popularity, revision
~~~

Only project the fields needed for search/display to reduce the risk of leaking information through **_source**, logging, or snapshots. However, the search index still contains real data and requires authorization, encryption, retention, and deletion according to policy.

## 2. Architecture: Write Paths and Read Paths Should Be Separate

~~~mermaid
flowchart TD
    A["Java API: create/update/delete course"] --> B["Primary datastore"]
    B --> C["Outbox / CDC / change event"]
    C --> D["Indexer worker"]
    D --> E["Elasticsearch or OpenSearch"]
    F["Search API"] --> G["Validate query + tenant, access permissions"]
    G --> E
    E --> H["Search hits: IDs + public fields"]
    H --> I{"Need current permissions/status?"}
    I -- "Yes" --> J["Check primary source / authorization"]
    I -- "No, per contract" --> K["Return results"]
    J --> K
~~~

A write request should usually **not depend strictly on the search index finishing its update** before returning HTTP success, unless the product explicitly accepts that dependency and handles two-way failures. If the primary source write succeeds but indexing fails, the system must **replay/reconcile**, not pretend the business operation rolled back.

| Role | Responsibility | Example |
| --- | --- | --- |
| **Source of truth** | Protect data, correctness, and business lifecycle | MongoDB `courses` collection |
| **Change capture** | Record changes that can be replayed | Transactional outbox, change stream, CDC |
| **Indexer** | Transform, version, bulk index, retry, delete | Java worker |
| **Search store** | Inverted index, ranking, facets | Elasticsearch/OpenSearch |
| **Search API** | Build allowed queries, enforce resource limits | Java REST service |
| **Reconciler** | Detect missing/stale documents and repair | Background job |

The primary source can be Cassandra, DynamoDB, Neo4j, or another system. When using outbox/CDC, you must verify the **transactional capability, event ordering, retention, and resume semantics** of each engine rather than assuming they behave identically.

**Guarantees that must not be wrongly inferred:**

- A successful primary DB commit does not mean the index already sees the new data.
- An acknowledged index operation does not guarantee the document is immediately **searchable** due to refresh.
- Search returning a hit does not prove the user still has access or the course is still PUBLISHED.
- Search is not a transactionally consistent snapshot with the primary DB.
- Deleting a search document does not automatically delete the primary record, caches, or snapshots/backups.

## 3. Core Components of Elasticsearch and OpenSearch

| Concept | Meaning |
| --- | --- |
| **Cluster** | Nodes providing indexing and search services |
| **Index** | Logical namespace containing documents, mappings, and settings |
| **Document** | JSON record with `_id`, `_source`, and indexed fields |
| **Field mapping** | Field types and how fields are indexed, searched, sorted, and aggregated |
| **Analyzer** | Converts text into tokens |
| **Inverted index** | Token → list of matching documents and positions |
| **Primary shard** | Partition of an index for storage and search |
| **Replica shard** | Copy providing fault tolerance and optional read serving |
| **Refresh** | Makes newly indexed data visible to search |
| **Alias** | Logical name pointing to one or more physical indexes |
| **Bulk API** | Sends multiple index/update/delete operations in one batch |

A search document is usually a **denormalized snapshot** serving queries. The search engine does not automatically join primary-source tables or enforce business relationships.

### 3.1. How Does an Inverted Index Work?

~~~text
doc A: "Java và bảo mật"
doc B: "Cassandra cho Java"
doc C: "Bảo mật hệ thống"

HYPOTHETICAL Tokens:
"java"      -> A, B
"bảo"       -> A, C
"mật"       -> A, C
"cassandra" -> B
"hệ"        -> C
"thống"     -> C
~~~

This is only an illustration, **not actual Vietnamese analyzer output**. Compound phrase segmentation (e.g., "bảo mật"), accent folding, stop words, and punctuation handling depend on the analyzer/plugin. The inverted index supports token lookup; relevance scoring uses signals such as token rarity and field length (for example, BM25 when configured appropriately).

### 3.2. What Does Near-Real-Time Mean?

~~~text
T0  Primary DB commit.
T1  Indexer receives event.
T2  Search engine acknowledges index operation.
T3  Refresh makes document searchable.
T4  Search API returns new hit.
~~~

**T2 does not necessarily equal T3**. A newly published course may not appear in search immediately. Do not fix this by unconditionally calling **full-index refresh after every write**, because refresh/segment/merge operations carry significant cost. When immediate searchability after a write is truly required for a narrow workflow, evaluate **refresh=wait_for** if supported and understand its timeout and cost; for permissions or payments, prefer the primary source.

## 4. Designing the Search Document from UI Questions

| Access Pattern | Field | Appropriate Mapping |
| --- | --- | --- |
| Search title/description | `title`, `description` | **text**, analyzer |
| Filter tenant | `tenantId` | **keyword** |
| Filter status | `status` | **keyword** |
| Filter level/language/tags | `level`, `language`, `tags` | **keyword** |
| Sort by date | `publishedAt` | **date** |
| Sort by popularity | `popularity` | **long/integer** |
| Lookup by business ID | `tenantId + courseId` | **keyword** or deterministic `_id` |

A sample document:

~~~json
{
  "tenantId": "org-42",
  "courseId": "course-100",
  "title": "Lập trình Java và bảo mật ứng dụng",
  "description": "Học kiến trúc bảo mật, xác thực và kiểm thử",
  "status": "PUBLISHED",
  "level": "INTERMEDIATE",
  "language": "vi",
  "tags": ["java", "security"],
  "publishedAt": "2026-11-29T09:00:00Z",
  "popularity": 150,
  "revision": 17
}
~~~

The document ID should be deterministic based on the business key, built from **tenantId and courseId** with unambiguous encoding. If `_id` uses only `courseId` while IDs are unique only per tenant, two organizations could overwrite the same search document. Put ID generation logic in an adapter and test for collisions; avoid raw emails/PII directly inside the ID.

### 4.1. Mapping: text vs. keyword

Example REST request to create an index (verify Elasticsearch/OpenSearch version, plugins, and settings before production):

~~~http
PUT /courses_v1
Content-Type: application/json
~~~

~~~json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "courseId": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 },
          "folded": { "type": "text", "analyzer": "folded_text" }
        }
      },
      "description": { "type": "text" },
      "status": { "type": "keyword" },
      "level": { "type": "keyword" },
      "language": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "publishedAt": { "type": "date" },
      "popularity": { "type": "long" },
      "revision": { "type": "long" }
    }
  }
}
~~~

**This is a single HTTP request with a JSON body**, not two independent commands. The example uses **dynamic=strict** to reject unknown fields. If the pipeline needs flexible metadata, design a dedicated metadata area and cap the number of field names to avoid mapping explosion.

| Field | Reason |
| --- | --- |
| **title: text** | Full-text matching by tokens and relevance |
| **title.raw: keyword** | Sorting and aggregating by exact value |
| **title.folded: text** | Supports case and accent variations at the analyzer level |
| **tenantId/status/level/language/tags: keyword** | Exact term filters and terms aggregations |
| **publishedAt: date** | Time-based range queries and sorting |
| **popularity/revision: long** | Sorting and storing version numbers |

**text is not keyword.** A term query on `text` does not provide natural search semantics like `match`; sorting and terms aggregations typically use `keyword`, `numeric`, or `date` fields with `doc_values`. Do not arbitrarily enable `fielddata` on `text` to fix a sort error, as it can consume large amounts of heap memory.

### 4.2. Dynamic Mapping and Mapping Explosion

If an application accepts arbitrary field names entered by users, thousands of distinct fields can accumulate:

~~~text
customField_user_00001
customField_user_00002
customField_user_00003
...
~~~

The result is bloated metadata/mapping, heap and cluster-state pressure, and unpredictable queries. Never turn arbitrary HTTP field names directly into mapped fields. Consider bounded metadata models, key-value structures, version-appropriate `flattened` types, or separate indexes depending on access patterns.

### 4.3. object and nested Are Not Synonyms

~~~json
{
  "instructors": [
    { "id": "I1", "role": "PRIMARY" },
    { "id": "I2", "role": "ASSISTANT" }
  ]
}
~~~

With a regular **object** mapping, an array of objects is flattened into per-field value sets. Querying `id=I1` and `role=ASSISTANT` together can match across **two different objects**. If you need to ensure both conditions belong to **the same instructor**, consider **nested mapping + nested query**, accepting the corresponding indexing and write overhead. If querying by instructor is frequent, a different projection may be warranted. Avoid overusing `nested` for unbounded arrays.

## 5. Analyzers and Vietnamese Search

~~~text
User types: "lap trinh java"
Document title: "Lập trình Java"
~~~

The **standard analyzer** performs engine-defined tokenization and lowercasing, but accented/unaccented matching, Vietnamese compound-word segmentation, and synonyms must be verified. **asciifolding** can strip some diacritics; it is **not a Vietnamese word segmenter** and does not solve all semantic cases.

~~~mermaid
flowchart LR
    A["Title: Lập trình Java"] --> B["Index analyzer"]
    B --> C["Tokens in inverted index"]
    D["Query: lap trinh java"] --> E["Search analyzer"]
    E --> F["Query tokens"]
    C --> G["Matching + scoring"]
    F --> G
~~~

When you change an index-time analyzer, already indexed data **does not automatically gain new tokens**. Usually you need to reindex into a new index version and swap the alias.

### 5.1. Inspecting Tokens with the _analyze Endpoint

~~~http
POST /courses_v1/_analyze
Content-Type: application/json
~~~

~~~json
{
  "analyzer": "folded_text",
  "text": [
    "Lập trình Java",
    "lap trinh java"
  ]
}
~~~

Observe actual tokens and positions instead of guessing from analyzer names. Your test suite should include **accented/unaccented text, capitalization, Unicode combining characters, proper names, typos, and compound words**. If a specialized tokenizer is needed, evaluate version-compatible plugins and a rollout strategy.

### 5.2. Synonyms, Fuzziness, and Autocomplete

- **Synonyms:** can link "CNTT" with "công nghệ thông tin", but may increase false positives; measure on labeled queries.
- **Fuzziness:** tolerates typos to a degree, but expansion cost can be high, especially on short terms.
- **Stemming/stop words:** do not assume English analyzers fit Vietnamese.
- **Autocomplete:** evaluate edge n-grams, `search_as_you_type`, or completion suggesters depending on version and requirements. Avoid leading wildcards by default on every query.
- **Semantic/vector search:** can be layered in with an embedding model and suitable queries, but does not replace exact tenant/status filters and requires its own index/model/versioning and resource budget.

Evaluate quality using real query sets and metrics such as **precision@k, recall@k, nDCG, or click relevance**, rather than a few cherry-picked examples that happen to match.

## 6. Query DSL: Text in must, Exact Conditions in filter

An API needs to search for **"java bao mat"** among PUBLISHED courses in `org-42`, level `INTERMEDIATE`:

~~~http
POST /courses_read/_search
Content-Type: application/json
~~~

~~~json
{
  "size": 20,
  "track_total_hits": false,
  "_source": [
    "tenantId", "courseId", "title",
    "description", "level", "language", "publishedAt"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } },
        { "term": { "level": "INTERMEDIATE" } }
      ],
      "must": [
        {
          "multi_match": {
            "query": "java bao mat",
            "fields": [
              "title^4", "title.folded^2", "description"
            ],
            "type": "best_fields"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

**The `courses_read` alias must exist and point to an index with the appropriate mapping.** Field names are fixed by contract, not constructed dynamically by clients.

- **bool.filter** holds `tenantId`, `status`, and `level`: exact filtering without contributing to relevance score.
- **bool.must** holds the full-text query; **multi_match** searches across multiple fields, boosting `title` with the `^` syntax.
- **size=20** limits returned hits, not total internal engine work to 20 documents.
- **_source** restricts fields returned by the API; it does not replace index-level or application-level authorization.
- **sort** stabilizes ordering via `courseId`; when there is no search text, `match_all` with date sorting can be used.
- **track_total_hits=false** avoids computing exact total counts when the UI does not need them; check response semantics for your engine version/config.

### 6.1. term, match, terms, range, and exists

| Goal | Typical Query | Why |
| --- | --- | --- |
| Exact tenant ID | **term** on `keyword` | Exact equality |
| One of several statuses | **terms** on `keyword` | Set membership |
| Course name with relevant words | **match** on `text` | Token analysis |
| Multiple full-text fields | **multi_match** | Relevance across title/description |
| Time window | **range** on `date` | Chronological comparison |
| Element in `tags` | **term/terms** on `keyword` array | Each tag is an exact value |
| Field presence | **exists** when needed | Does not replace schema/authorization |

Example November range filter in UTC:

~~~json
{
  "range": {
    "publishedAt": {
      "gte": "2026-11-01T00:00:00Z",
      "lt": "2026-12-01T00:00:00Z"
    }
  }
}
~~~

This is **a clause** added inside `bool.filter` of a full query, not a complete request body. Tenant conditions must be applied across every search path, including suggest, facets, similar-items, exports, and vector queries.

### 6.2. Facets, Aggregations, and Highlighting

The UI often needs course counts by level or tag alongside search hits. **terms aggregation on keyword** supports this:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "aggs": {
    "by_level": {
      "terms": { "field": "level", "size": 10 }
    }
  }
}
~~~

This is **a separate `_search` request body**. Facets must share the same tenant/status/access filters as hits. Limit bucket count and cardinality; aggregating on improperly mapped `text` fields can fail or exhaust memory.

**Highlighting** returns matching text snippets for UI emphasis, but the frontend must still perform HTML escaping/sanitization. Never assume snippets from the search engine are safe HTML to inject directly into the DOM.

### 6.3. Search Does Not Guarantee Business Visibility

A hit with `status=PUBLISHED` in the search index might have already transitioned to `PRIVATE` in the primary source while the update event is still in flight. For **opening paid content or downloading materials**, checking current permissions and status in the business layer is mandatory. If search results expose public titles whose staleness could leak sensitive info, apply fail-closed policies, strict max-lag thresholds, or source visibility re-verification.

## 7. Elasticsearch and OpenSearch: Similarity Is Not Full Compatibility

Both systems share similar concepts: indexes, documents, mappings, analyzers, Query DSL, REST endpoints, shards/replicas, bulk operations, and aliases. However, the products have diverged across versions, SDKs, plugins, security, vector search, and specialized APIs.

| Must Verify | Question |
| --- | --- |
| Server/client version | Does the Java client support the exact running server? |
| REST / Query DSL | Are mapping/query syntaxes for used features compatible? |
| Analyzers/plugins | Are ICU, Vietnamese tokenizer, and synonym plugins installed and compatible? |
| Security | How are TLS, credentials, index/document/field permissions, and auditing handled? |
| Deployment | Does self-managed vs. managed service restrict any endpoints? |
| Reindex/alias | Are alias swaps, templates, and rollback behaviors compatible? |
| PIT/search_after/vector | What are the exact feature syntax and edition/version support? |
| Cost/support | Do licensing, operations, upgrades, and storage fit? |

**Do not conclude "just swap the URL to migrate"** when the application uses a Java SDK or engine-specific features. The domain layer should depend on a business-meaningful search port interface, while Elasticsearch/OpenSearch adapters handle transport/API, client, and mapping differences.

### 7.1. Search Contract in the Java Layer

~~~java
import java.time.Instant;
import java.util.List;

public record CourseSearchRequest(
    String authorizedTenantId,
    String text,
    String level,
    int pageSize,
    String continuationToken
) {}

public record CourseSearchHit(
    String tenantId,
    String courseId,
    String title,
    Instant publishedAt,
    double score
) {}

public record CourseSearchPage(
    List<CourseSearchHit> items,
    String nextToken
) {}

public interface CourseSearchPort {
    CourseSearchPage search(CourseSearchRequest request);
}
~~~

`authorizedTenantId` is a service contract indicating authorization has already occurred, not proof provided by the `String` type itself. In production, integrate an authorization check at the entrypoint, validate `pageSize`, keywords, and `continuationToken`, and handle nulls before querying.

### 7.2. Official Java Clients and JSON REST

For **Elasticsearch**, typically use the **Elasticsearch Java API Client** matching the server version line. For **OpenSearch**, choose the **OpenSearch Java Client** compatible with the specific OpenSearch release. Each has its own builder/query models; namespaces and methods are not interchangeable by default.

HTTP REST APIs serve as a common illustration showing the exact wire format without locking into a single SDK version in a foundational lesson. However, a production HTTP client still needs:

- TLS, authentication, certificate verification, and credentials from a secret manager.
- Endpoint/index alias from approved configuration, never accepting URLs supplied by a request.
- Connection pooling, connection/request timeouts, and an overall deadline.
- Error classification for 400/401/403/404/409/429/5xx and unknown write outcomes.
- Bounded retries, backoff/jitter, rate limiting, and circuit breakers where appropriate.
- Metrics grouped by query shape, without logging raw sensitive content.

### 7.3. Never Let Users Submit Raw Query DSL

An API may accept:

~~~text
q=java
level=INTERMEDIATE
sort=RELEVANCE
pageSize=20
~~~

Never accept arbitrarily:

~~~text
query={...entire user-supplied Query DSL...}
script=...
wildcard=...
indexName=...
~~~

Users could submit extremely expensive queries or access disallowed fields even with valid JSON. Use **DTOs, enum allowlists, bounded values, and query templates**; the Java adapter builds the JSON/DSL via builders or JSON trees. If a dedicated admin DSL exists, enforce strict permissions, quotas, timeouts, field restrictions, and auditing.

## 8. Java: Building Safe JSON Query DSL with Jackson

The example below uses **Jackson ObjectMapper** to build the JSON body rather than concatenating raw user input into a JSON string. This is the standalone query builder; HTTP transport is shown next.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

public final class CourseSearchQueryFactory {
    private final ObjectMapper mapper;

    public CourseSearchQueryFactory(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public ObjectNode build(
            String tenantId, String text,
            String level, int size) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenantId");
        }
        if (text == null || text.isBlank()
                || text.length() > 200) {
            throw new IllegalArgumentException("Invalid search text");
        }
        if (size < 1 || size > 50) {
            throw new IllegalArgumentException("Invalid pageSize");
        }
        if (level != null
                && !level.equals("BEGINNER")
                && !level.equals("INTERMEDIATE")
                && !level.equals("ADVANCED")) {
            throw new IllegalArgumentException("Unsupported level");
        }

        ObjectNode body = mapper.createObjectNode();
        body.put("size", size);
        body.put("track_total_hits", false);

        ArrayNode sourceFields = body.putArray("_source");
        sourceFields.add("tenantId");
        sourceFields.add("courseId");
        sourceFields.add("title");
        sourceFields.add("publishedAt");

        ObjectNode bool =
            body.putObject("query").putObject("bool");
        ArrayNode filters = bool.putArray("filter");
        filters.addObject()
            .putObject("term").put("tenantId", tenantId);
        filters.addObject()
            .putObject("term").put("status", "PUBLISHED");

        if (level != null) {
            filters.addObject()
                .putObject("term").put("level", level);
        }

        ObjectNode multi = bool.putArray("must")
            .addObject().putObject("multi_match");
        multi.put("query", text);
        ArrayNode fields = multi.putArray("fields");
        fields.add("title^4");
        fields.add("title.folded^2");
        fields.add("description");

        ArrayNode sorts = body.putArray("sort");
        sorts.addObject().putObject("_score")
            .put("order", "desc");
        sorts.addObject().putObject("publishedAt")
            .put("order", "desc")
            .put("missing", "_last");
        sorts.addObject().putObject("courseId")
            .put("order", "asc");

        return body;
    }
}
~~~

**Every query field is controlled by code.** `tenantId`, `text`, and `level` are encoded by Jackson as JSON values, so keywords containing quotes or braces cannot inject extra query clauses. This still **does not replace resource validation**: a 200-character keyword with advanced query types can generate heavy load; here only the predefined `multi_match` is allowed.

### 8.1. HTTP POST to a Configured Index Alias

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SearchHttpGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI searchEndpoint;

    public SearchHttpGateway(
            HttpClient http,
            ObjectMapper mapper,
            URI searchEndpoint) {
        this.http = http;
        this.mapper = mapper;
        // Endpoint comes from trusted server config,
        // e.g. https://search.example/<alias>/_search.
        this.searchEndpoint = searchEndpoint;
    }

    public String searchJson(ObjectNode body)
            throws IOException, InterruptedException {

        String json = mapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(searchEndpoint)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(4))
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

        int code = response.statusCode();
        if (code == 429 || code >= 500) {
            throw new IllegalStateException(
                "Search backend temporarily unavailable: " + code);
        }
        if (code < 200 || code >= 300) {
            throw new IllegalArgumentException(
                "Search request rejected: " + code);
        }
        return response.body();
    }
}
~~~

**This illustrates HTTP transport and is not a production client.** `searchEndpoint` must be an absolute URL from configuration containing the exact index alias, e.g., **https://search.example/courses_read/_search**. Never let callers swap hosts or index aliases; otherwise you risk SSRF or unauthorized index access. This code cannot connect to an authenticated cluster until appropriate auth/TLS mechanisms are added. Do not log raw error response bodies verbatim as they may contain sensitive data.

In production code, create **typed exceptions** rather than generic `IllegalStateException`/`IllegalArgumentException`, use an async client or official SDK where suitable, and configure connect timeouts, auth providers, and overall deadlines. If using an AWS-managed endpoint with SigV4, use an environment-appropriate credential/signing adapter; this `HttpClient` example does not sign SigV4 automatically.

### 8.2. Reading SearchResponse and Mapping to DTOs

Standalone example mapping from a JSON response:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class SearchHitMapper {
    private final ObjectMapper mapper;

    public SearchHitMapper(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public List<CourseSearchHit> map(
            String responseJson, String expectedTenantId)
            throws java.io.IOException {

        JsonNode root = mapper.readTree(responseJson);
        JsonNode hits = root.path("hits").path("hits");
        if (!hits.isArray()) {
            throw new IllegalStateException("Malformed search response");
        }

        List<CourseSearchHit> result = new ArrayList<>();
        for (JsonNode hit : hits) {
            JsonNode source = hit.path("_source");
            String tenant = source.path("tenantId").asText();
            if (!expectedTenantId.equals(tenant)) {
                throw new IllegalStateException(
                    "Search hit outside tenant scope");
            }

            JsonNode scoreValue = hit.path("_score");
            double score = scoreValue.isNumber()
                ? scoreValue.asDouble()
                : 0.0;

            result.add(new CourseSearchHit(
                tenant,
                source.path("courseId").asText(),
                source.path("title").asText(),
                Instant.parse(
                    source.path("publishedAt").asText()),
                score
            ));
        }
        return List.copyOf(result);
    }
}
~~~

This mapper demonstrates the Java ↔ JSON boundary: real systems must distinguish missing fields, nulls, invalid dates, disabled `_source`, null scores, and mapping/tenant violations. Never silently treat decode errors as "not found." Checking the tenant in the response catches contract bugs, but **does not replace pre-query authorization and filtering**.

### 8.3. Using the Official SDK for Type Safety and Advanced Features

Conceptual pattern using the Elasticsearch Java API Client (verify APIs for your version):

~~~java
// Sketch for a compatible Elasticsearch Java API Client:
// ElasticsearchClient client = ...;
//
// SearchResponse<CourseSearchDocument> result =
//     client.search(s -> s
//         .index("courses_read")
//         .size(20)
//         .query(q -> q.bool(b -> b
//             .filter(f -> f.term(t -> t
//                 .field("tenantId").value(tenantId)))
//             .filter(f -> f.term(t -> t
//                 .field("status").value("PUBLISHED")))
//             .must(m -> m.match(mm -> mm
//                 .field("title").query(text))))),
//         CourseSearchDocument.class);
~~~

For OpenSearch, use the **OpenSearch Java Client** matching your version and mappings instead of simply renaming classes in this snippet. **The code block above is an API sketch**, not a standalone compilable program; the earlier `HttpClient` section gives a concrete example of building and sending JSON. In actual implementation, compile and integration-test against the pinned project dependencies.

## 9. Pagination, Sorting, and Result Stability

A search API may need pages 1, 2, 3. Two common strategies exist:

| Strategy | How It Works | Limitations |
| --- | --- | --- |
| **from + size** | Skip N initial hits, then return a page | Deep pagination is expensive and subject to configured result-window limits |
| **search_after** | Resume after the sort values of the last hit | Requires deterministic sort, identical query clauses, and valid tokens |
| **PIT + search_after** (when supported) | Search against a point-in-time index view | PIT has a lifecycle, consumes resources, and needs cleanup/expiry |
| **scroll/batch extraction** (where suitable) | Scan large datasets for background jobs | Not the default choice for interactive UIs |

If the UI has two hits with the same `publishedAt`, use **courseId** or a keyword identifier as a tie-breaker. Do not sort directly on unsuitably mapped fields, and do not rely on **_id** as a default sort key when the engine/version does not support it efficiently. Since `courseId` is unique only within a tenant, queries must already be tenant-scoped.

Continuation example:

~~~json
{
  "size": 20,
  "sort": [
    { "publishedAt": "desc" },
    { "courseId": "asc" }
  ],
  "search_after": [
    "2026-11-20T09:00:00.000Z",
    "course-098"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  }
}
~~~

**`search_after` values must be taken directly from the last hit's `sort` array returned by the server**, preserving exact types, units, and order. Never reconstruct timestamp strings by guessing from `_source` if the sort response uses epochs or another format. This example shows two string-formatted sort values. When ranking by `_score`, the token must include `_score` and subsequent sort fields exactly as returned.

### 9.1. Pagination Tokens Must Be Controlled

An HTTP API continuation token should bind to:

- Authorized tenant, status/level/filters, and normalized query text.
- Index alias/version or PIT identifier if PIT is used.
- Sort specification, `pageSize`, and `search_after` values.
- Expiration/signature or server-side stored state.

Never allow clients to tamper with a token to query another tenant, switch indexes, or request an unbounded size. PITs do not live forever and indexes/aliases can change during reindexing; define behavior when an old token expires or becomes invalid. Even with `search_after`, without PIT and with concurrent updates, hits can still duplicate or drop across pages; do not claim exactly-once paging.

## 10. Controlling Search Query Cost

Parameterization and JSON builders prevent syntax injection and limit query shape control, but **a syntactically valid query can still be very expensive**.

Risks include:

- Complex wildcard/regex queries or leading wildcards over large datasets.
- Overly broad **fuzziness**, unbounded token counts, and unbounded field lists.
- Very deep **nested queries** and high-cardinality bucket aggregations.
- **from + size** exceeding result windows, or sorting on fields lacking `doc_values`.
- **Script queries** or runtime fields computed per document.
- Excessive boolean clauses or `terms` lists with hundreds of thousands of values.
- Hot tenants sharing shards/clusters, causing resource contention.

Enforce policies:

~~~text
text length       <= 200 chars
page size         1..50
sort              RELEVANCE | NEWEST | POPULAR
filters           tenantId, status, level, language, tags
terms list        <= product-defined limit
aggregation types approved set only
request deadline  bounded and end-to-end
max concurrency   capped per system/tenant
~~~

These numbers are **application policy examples**, not fixed Elasticsearch/OpenSearch limits. Tune them to your real workload and SLOs. Never let users turn search requests into arbitrary wildcards, regexes, scripts, `query_string` expressions, or procedures; if the product offers advanced search, provide a constrained DSL with field/operator allowlists and permission-based budgets.

## 11. The Right Write Path: Primary Database → Outbox/CDC → Indexer

Suppose a service updates a course:

~~~text
1. UPDATE Course in MongoDB: title changes, revision=18.
2. INSERT/write outbox event if source transactions support it.
3. API returns the business write result.
4. Worker consumes event and builds CourseSearchDocument v18.
5. Worker indexes document into Elasticsearch/OpenSearch.
6. Search API sees new data after refresh.
~~~

The most critical concern is not the index call itself, but **never losing change events** if the worker or search cluster is temporarily unavailable.

### 11.1. Why Not Dual-Write Directly and Treat It as a Transaction?

~~~mermaid
flowchart TD
    A["HTTP update course"] --> B["MongoDB update succeeds"]
    B --> C["Java calls search index"]
    C --> D{"Index operation succeeds?"}
    D -- "Yes" --> E["Appears synchronized"]
    D -- "Timeout / service crash" --> F["Primary changed, search holds stale data"]
    F --> G["Requires retry/repair/replay"]
~~~

Two separate systems **do not share a transaction** simply because Java code calls both inside one method. If a worker crashes after the primary DB commits but before the index write, without a durable change log that can be replayed, the index can stay stale indefinitely.

Common patterns:

| Approach | Pros | Must Control |
| --- | --- | --- |
| **Transactional outbox** | Event written atomically within primary source's transaction capability | Publisher, event retention, checkpointing, duplicates |
| **CDC/change stream** | Avoids manually writing outbox records for every mutation | Resume tokens, retention, delete events, bootstrap, schema |
| **Event-driven projection from business log** | Easy to add new consumers/indexes when events are self-contained | Ordering, replay, versions, permissions, missing data |
| **Periodic scan/reconciliation** | Repairs drift and bootstraps indexes | Very expensive if scanning all items frequently |
| **Synchronous dual-write** | Simple initial setup | No cross-system atomicity; requires repair mechanisms |

No single outbox/CDC pattern applies identically across MongoDB, Cassandra, DynamoDB, and Neo4j. Choose based on the source's actual transactional/change-capture capabilities, latency tolerance, and audit needs.

### 11.2. Event Contracts Need Identity, Revision, and Operation

Example event:

~~~json
{
  "eventId": "evt-9901",
  "aggregateType": "COURSE",
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "revision": 18,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:15:00Z"
}
~~~

A delete or access-revocation event:

~~~json
{
  "eventId": "evt-9902",
  "aggregateType": "COURSE",
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "revision": 19,
  "operation": "REMOVE_FROM_SEARCH",
  "occurredAt": "2026-11-29T09:16:00Z"
}
~~~

`eventId` identifies the event; `aggregateId + tenantId` identifies the document; `revision` is a monotonically increasing version per aggregate; `operation` drives index/update/delete. Never use worker processing time as the revision when multiple workers have unsynchronized clocks and events can arrive out of order.

**Event payloads** should align with security and retention rules. They may carry full sanitized data, or only IDs and revision so the indexer **hydrates from the primary source**. If hydrating from a newer primary state, recognize that the built snapshot may carry a higher revision than the triggering event; the pipeline must record the revision of the actual snapshot written.

### 11.3. Required Indexer Steps

~~~mermaid
flowchart TD
    A["Receive event"] --> B["Validate identity, revision, operation"]
    B --> C{"UPSERT or REMOVE?"}
    C -- "UPSERT" --> D["Read source / sanitized projection"]
    D --> E{"Still public and indexable?"}
    E -- "Yes" --> F["Index document with deterministic ID/version"]
    E -- "No" --> G["Delete/tombstone with version"]
    C -- "REMOVE" --> G
    F --> H["Record success/checkpoint"]
    G --> H
    F -- "Transient error" --> I["Bounded retry"]
    G -- "Transient error" --> I
    I --> J{"Budget exceeded?"}
    J -- "Yes" --> K["DLQ + alert + repair"]
    J -- "No" --> C
~~~

**Checkpoints may advance only after the operation is confirmed per contract**, never immediately upon sending the request or seeing HTTP 200 on a bulk call without checking individual item results. If the connector/broker provides at-least-once delivery, events can arrive multiple times; idempotency is mandatory.

## 12. Out-of-Order Events: Same _id Is Not Enough to Prevent Stale Writes

Suppose:

~~~text
T1: Course v18 title = "Java nâng cao".
T2: Course v19 title = "Java bảo mật".

Worker B processes v19 quickly, writes to search index.
Worker A processes v18 slowly, overwrites later.

Result: Search document reverts to v18 (stale).
~~~

Using the same **_id** alone still lets a later index call overwrite the document based on arrival order rather than business revision. A **version-aware** protocol is required.

### 12.1. Version Control Strategies

- Define a **monotonically increasing integer revision** on the write model per `(tenantId, aggregateId)`.
- When updating the search index, use **external versioning** or compare-and-set compatible with your Elasticsearch/OpenSearch version. Understand API/index version behavior and conflict cases.
- For duplicate events, identify **same eventId/revision** and verify payload/operation consistency; never assign a new revision on retry.
- With strict **external** versioning, operations with a version less than or equal to the current version are rejected by API semantics. If using a mode that allows equal versions such as **external_gte** on compatible releases, guarantee that the same revision always produces an **identical payload**, otherwise duplicates can overwrite unexpectedly.
- If the indexer hydrates current state from the primary source, apply a "write latest snapshot" rule using the snapshot's revision rather than the triggering event's older revision.
- Periodic reconciliation must detect stale or missing documents via revisions and source IDs.

### 12.2. Deletions Must Also Be Protected from Stale Events

A particularly dangerous bug:

~~~text
v18: PUBLISHED
v19: PRIVATE -> delete from search
Worker processes v19 first -> document deleted.
Worker processes v18 later -> document recreated.
~~~

This is both a consistency bug and a potential **data leak**. Define a **tombstone/revision watermark** or versioned deletion mechanism so v18 cannot resurrect the document after v19.

**Do not rely solely on the search engine's internal deletion tombstone as a permanent ledger.** Engine versions retain delete/version metadata for a bounded duration; after cleanup or reindexing, that history disappears. To prevent stale resurrection long-term, store **revisions and deleted state in the source of truth or durable projection state**, or always hydrate from the current source and reject invalid events. Especially for permissions/privacy, authorization paths must always check current state.

### 12.3. Idempotency Is Not Just "Re-index Again"

A duplicate event can be safe with deterministic `_id`, matching revision, and identical payload, yet problems still arise if:

- A retry generates a new **random document ID**.
- A pipeline recomputes popularity or index timestamps per attempt.
- An older event overwrites a newer document.
- A delete is reversed by a delayed upsert.
- A listener sends emails/notifications on every attempt.

Rule: **stable eventId, stable aggregate key, contracted revision, deterministic operation, isolated side effects, error-aware retries, and replayable DLQ**.

## 13. Bulk API: Faster, but Every Operation Must Be Checked

When indexing thousands of courses, single requests incur high round-trip overhead. The Bulk API accepts **NDJSON**: each action metadata object and optional source document sit on separate lines, typically ending with a **trailing newline**.

~~~http
POST /_bulk
Content-Type: application/x-ndjson
~~~

~~~text
{"index":{"_index":"courses_write","_id":"org-42:course-100"}}
{"tenantId":"org-42","courseId":"course-100","title":"Java bảo mật","status":"PUBLISHED","level":"INTERMEDIATE","language":"vi","tags":["java","security"],"publishedAt":"2026-11-29T09:00:00Z","popularity":150,"revision":18}
{"delete":{"_index":"courses_write","_id":"org-42:course-101"}}
~~~

**The example above only illustrates the NDJSON format**, omitting external versions and complete strict-mapping fields. In real traffic, verify a valid write alias, schema compliance, proper ID encoding, appropriate versioning, and a trailing newline.

### 13.1. HTTP 200 Does Not Mean Every Item Succeeded

A bulk response may report:

~~~json
{
  "took": 12,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "org-42:course-100",
        "status": 201
      }
    },
    {
      "delete": {
        "_id": "org-42:course-101",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "example transient rejection"
        }
      }
    }
  ]
}
~~~

This is an **abbreviated illustrative response**, not necessarily containing every engine-returned field. The worker must inspect **errors** and each item's status/error; successful operations are checkpointed, while failed ones are classified and handled individually.

| Item Status | Handling |
| --- | --- |
| Action success | Acknowledge operation; record revision |
| **429** or transient error | Retry failed subset with backoff/jitter, reduce concurrency/batch size |
| **400 mapping_error** | Schema/data error; do not retry same payload indefinitely |
| **409 version conflict** | Likely stale/duplicate event per version contract; verify before skipping |
| **401/403** | Credential/permission error; never treat as a cache miss |
| **404 missing alias/index** | Investigate deployment/alias or accidental index deletion |
| Timeout after bulk | Unknown outcome; replay must be idempotent and version-aware |

### 13.2. Batch Sizing and Backpressure

Do not bundle one million documents into a single bulk request. Monitor:

- Batch **byte size** and item count.
- Latency, 429/error rates, and queue wait times.
- CPU/heap, ingest thread pressure, disk I/O, and merge pressure.
- Parallel worker count and skew across tenants/indexes.
- Lag between source events and the latest successfully indexed revision.

Determine batch size via benchmarking; there is no universal "1000 docs/batch is always optimal." Separate **transient errors** from **poison documents** and maintain a dead-letter queue for items needing intervention, protecting payloads against PII exposure.

### 13.3. Decoupling Bulk Workers from HTTP Requests

When a user publishes a course, the API should confirm the operation at the **source of truth** per contract. Index workers run independently off the queue/outbox. If the product wants to display a newly edited course immediately, return the representation directly from the primary source on the detail screen or show a "syncing search" status—do not force general search requests to refresh every shard.

## 14. Reindexing and Aliases: Changing Schema/Analyzers Without Long Downtime

Suppose index **courses_v1** uses the standard analyzer, and the new version wants to add **title.folded** and change the Vietnamese search strategy. Changing an index-time analyzer on an existing field generally **cannot retroactively re-tokenize existing documents just by updating the mapping**. You must build a new index.

Workflow:

1. Create **courses_v2** with the reviewed mapping and analyzers.
2. Backfill from the **source of truth** or a guaranteed canonical snapshot source. Do not assume the old index is always complete, clean, and up to date.
3. Record the event stream starting point/offset; process changes arriving during the backfill.
4. Use revisions/watermarks so older backfill writes never overwrite newer live events.
5. Reconcile counts, sample IDs, freshness, mapping exceptions, relevance, and query latency.
6. Switch read/write aliases according to plan using appropriate alias update operations and a rollback path.
7. Monitor after cutover, retain the old index for a safety window, then clean up under controlled procedures.

### 14.1. Read Alias and Write Alias

~~~text
courses_read  -> courses_v1
courses_write -> courses_v1 (one defined write target)

Backfill:
courses_v2   -> new physical index

After cutover:
courses_read  -> courses_v2
courses_write -> courses_v2
~~~

Ensure the **write alias has only one valid write index** or properly configured `is_write_index` when pointing to multiple indexes per version/feature. Avoid letting the search API query both v1 and v2 simultaneously and return unwanted duplicates during migration.

Example alias update operation:

~~~http
POST /_aliases
Content-Type: application/json
~~~

~~~json
{
  "actions": [
    {
      "remove": {
        "index": "courses_v1",
        "alias": "courses_read"
      }
    },
    {
      "add": {
        "index": "courses_v2",
        "alias": "courses_read"
      }
    }
  ]
}
~~~

This example **swaps only the read alias**. The write alias must be coordinated with producers/indexers; stopping workers or cutting over at the wrong moment can drop a window of events. Atomicity of alias operations and related checks/exceptions must be verified on your server version. Before switching reads to v2, ensure catch-up of recent events and index readiness checks have passed.

### 14.2. Reindexing Is Not Just Copying Old Documents

For mapping/analyzer changes, the engine's reindex API may be used when appropriate, but **copying from the old index** can also copy stale data, PII, or old projection bugs. Rebuilding from a sanitized source of truth with checkpoints and event replay is often more reliable.

If a course changes status to PRIVATE during backfill, determine which revision wins and protect deletions. **Reindexing without handling concurrent deletes** is a classic way to resurrect revoked documents.

## 15. Search Indexing and Data Lifecycle

For deleted or hidden courses, the standard flow is not just editing text:

~~~text
Primary:
  Course status -> PRIVATE (revision 20)
     or DELETE Course (revision 21)

Change event:
  REMOVE_FROM_SEARCH(tenantId, courseId, revision)

Indexer:
  Remove document from courses_write
  or update visibility if policy permits

Search:
  After refresh, public queries no longer return that hit
~~~

Choosing between **deleting from the index** and keeping a filtered PRIVATE document depends on the permission model, though for sensitive data **never rely solely on a status filter if multiple APIs share the index**. Consider a **public index** holding only public content and a separate internal index with dedicated permissions.

TTL/retention in the primary DB does not automatically delete documents in the search index. Workers/reconcilers must process TTLs and deletions when needed. Elasticsearch/OpenSearch provide index lifecycle/retention features depending on product/version, yet **age-based index deletion does not replace per-course deletion policies** inside active indexes.

### 15.1. Right to Erasure and Snapshots

Deleting a search document is only one step in data erasure. If snapshots/backups, replicas, logs, or downstream systems exist, retention and erasure policies must cover them per legal and business requirements. Never claim "HTTP DELETE returned 200" means every byte has vanished from every copy.

### 15.2. Search Availability Does Not Dictate Business Availability

If the index/search cluster degrades:

- APIs opening a course by ID can continue reading from the source of truth.
- Search APIs can return a dependency error, permitted public cached data, or a degraded UI; never pretend by returning an empty page as if no courses exist.
- Never allow purchases or enrollments based solely on stale search hits while bypassing business validation.
- Indexers need queuing/backoff so recovering millions of backlogged events does not overload the primary DB.

Degraded modes must be explicitly documented to product teams and tracked in metrics rather than masking outages with empty results.

## 16. Java: Illustrating Document Writes with Primary-Source Revisions

An indexing adapter can use the **Elasticsearch Java API Client**, **OpenSearch Java Client**, or REST APIs. To expose the exact **deterministic ID + external revision** mechanics, the example below uses Java `HttpClient` against a REST endpoint; check external versioning syntax compatibility for your deployed engine/version.

### 16.1. Unambiguous Document IDs

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class SearchDocumentIds {
    private static String part(String input) {
        Objects.requireNonNull(input);
        if (input.isBlank()) {
            throw new IllegalArgumentException("Blank ID");
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(input.getBytes(StandardCharsets.UTF_8));
    }

    public static String course(
            String tenantId, String courseId) {
        return part(tenantId) + "." + part(courseId);
    }
}
~~~

URL-safe Base64 never contains the dot separator between parts, making the ID unambiguous. It is **not encryption**: anyone can decode `tenantId`/`courseId`. Therefore never use emails or secret tokens as document IDs. Normalize `tenantId`/`courseId` per business contract before computing the ID.

### 16.2. Writing Documents via HTTP PUT with External Revision

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import com.fasterxml.jackson.databind.ObjectMapper;

public record CourseSearchDocument(
    String tenantId,
    String courseId,
    String title,
    String description,
    String status,
    String level,
    String language,
    java.util.List<String> tags,
    java.time.Instant publishedAt,
    long popularity,
    long revision
) {}

public final class CourseIndexHttpWriter {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI baseUri; // Trusted server configuration.

    public CourseIndexHttpWriter(
            HttpClient http, ObjectMapper mapper,
            URI baseUri) {
        this.http = http;
        this.mapper = mapper;
        this.baseUri = baseUri;
    }

    public void indexPublished(CourseSearchDocument doc)
            throws IOException, InterruptedException {
        if (doc.revision() <= 0
                || !"PUBLISHED".equals(doc.status())) {
            throw new IllegalArgumentException(
                "Must not index this revision/status");
        }

        String id = SearchDocumentIds.course(
            doc.tenantId(), doc.courseId());
        String path = "/courses_write/_doc/" + id
            + "?version=" + doc.revision()
            + "&version_type=external";

        String json = mapper.writeValueAsString(doc);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(baseUri.resolve(path))
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .PUT(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 409) {
            throw new IllegalStateException(
                "Revision conflict: classify stale/duplicate");
        }
        if (response.statusCode() < 200
                || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Index operation failed: HTTP "
                + response.statusCode());
        }
    }
}
~~~

**Intentionally scoped example**: omits auth/TLS providers, retry/backoff, body size checks, `JavaTimeModule` registration, and production exception classification. A real `ObjectMapper` must serialize `Instant` as ISO-8601 compatible with the date mapping. `baseUri` must come from trusted configuration and point to the right host. Managed backends requiring SigV4 or custom auth are not handled automatically by plain `HttpClient`.

**External version** in this pattern means the document version increases with source revisions. An operation with a lower or invalid revision conflicts per engine semantics. **409 is not always an error to retry**: sometimes it signals a stale or duplicate event. Inspect source/index revisions and verify the contract before marking processed.

### 16.3. Revision-Aware Deletion and Tombstone Handling

REST:

~~~http
DELETE /courses_write/_doc/<encoded-id>?version=19&version_type=external
~~~

Here `<encoded-id>` is produced by `SearchDocumentIds`, not raw user input. If deletion fails with a version conflict, do not retry unconditionally. If the document is missing or already deleted, distinguish **not found, duplicate/stale delete, and newer revision** per contract. For a v18 event arriving after a v19 delete, the adapter must ensure data cannot be resurrected.

**Warning:** delete/version metadata retained by the search engine expires based on engine/configuration settings. To prevent old replays long after deletion or across reindexes, maintain **source revision watermarks/tombstones or durable projection state** rather than trusting a `DELETE` 2xx response alone.

### 16.4. Environment-Specific Auth and Driver Configuration

The HTTP example clarifies wire contracts, whereas real systems should:

- Use the **server-version-pinned** Elasticsearch Java Client or OpenSearch Java Client, or a fully maintained HTTP adapter.
- Configure TLS, certificate verification, index/write-alias permissions, secret rotation, and retry policies.
- Never accept `baseUri`, aliases, index names, scripts, or REST paths from user requests.
- Separate read clients (search) from write clients (indexer) under least privilege where appropriate.
- Set connection limits, deadlines, structured metrics, and tracing with query shapes/operation IDs.
- Test API versions, mappings, external versions, bulk outcomes, and aliases against the exact target engine version.

## 17. Scaling and Reliability: Shards, Replicas, Refresh, and Storage

A search engine serves many concurrent queries, but that does not mean a single index scales infinitely without operational design.

### 17.1. Shard Decisions

| Question | Why It Matters |
| --- | --- |
| How many primary shards per index? | Affects data distribution and shard metadata overhead |
| How many replicas? | Fault tolerance, read throughput, and storage/write cost |
| Shard size and segment count? | Affects recovery, merging, heap, and tail latency |
| Are there hot tenants or hot fields? | Causes uneven resource utilization |
| How is refresh interval tuned? | Balances search visibility lag vs. indexing throughput |
| What are storage retention and snapshots? | Index recovery and long-term cost |
| Many small per-tenant indexes or one shared index? | Tradeoff between isolation, shard overhead, and schema management |

There is no single shard count "right for every index." Sizing depends on data size, update frequency, replica count, search traffic, target latency, memory, and benchmarking. Too many tiny shards inflate overhead; too few huge shards limit parallelism and recovery speed. Some shard topology changes require split/shrink/reindex depending on engine version, so plan ahead.

### 17.2. Refresh, Flush, Merge, and Durability Are Distinct Concerns

- **Refresh:** makes newly written/updated documents searchable under NRT semantics.
- **Replicas and write acknowledgment:** impact fault tolerance depending on replication/write-ack settings and cluster state.
- **Flush/translog and segment merges:** manage storage, recovery, and performance internally; they do not equal search visibility.
- **Snapshot/restore:** recovers clusters/indexes, but does not replace the source of truth if the index has drifted.
- **Reindex:** rebuilds the search projection from source data or a new schema, differing from snapshot restore in purpose and freshness.

When business invariants demand strong durability, do not equate "search document is searchable" with a transactionally committed primary record. Likewise, a healthy primary DB does not eliminate the need to back up and monitor the search cluster if long rebuild times would violate SLOs.

### 17.3. Resources and Cost

Monitor:

- Query/search latency p50/p95/p99, request volume, queues/rejections.
- Indexing throughput, bulk latency, 429 counts, and failed operations.
- Heap/GC, CPU, memory/circuit breakers, disk utilization, and I/O.
- Segment counts, shard counts/sizes, replica availability, and cluster health.
- Refresh/merge pressure and concurrent heavy aggregations.
- Event backlog, end-to-end indexing lag, and age of the oldest unindexed event.
- Rates of revision mismatches, missing documents, tenant/status mismatches, and mapping errors.

**Do not share one large index and expect a `tenantId` filter to isolate resources.** If one tenant drives most traffic, evaluate quotas, rate limits, routing, or dedicated isolation; tenant-based routing helps in some cases but can also create hot shards, and all read/write paths must agree on the routing key if used.

## 18. Multi-Tenancy and Data Protection in the Search Index

For a multi-organization cluster:

~~~text
HTTP user -> authentication
          -> authorized for tenant org-42
          -> validated search DTO
          -> bool.filter term tenantId=org-42
          -> Elasticsearch/OpenSearch
          -> DTO with public fields only
          -> for sensitive content: check source-of-truth
~~~

Never let clients supply raw `tenantId` values and query them without checking membership. **A `tenantId` term filter is not user authentication**; if credentials can read the entire index, a single query omitting the filter exposes cross-tenant data.

Controls:

1. **API authorization:** derive permitted tenants from the security context and verify action permissions.
2. **Centralized query builder:** always attach tenant/status/visibility filters across all search, suggest, and aggregation paths.
3. **Field projection:** omit sensitive fields not needed for search; avoid returning raw `_source` to clients.
4. **Cluster credentials:** scope read/write/schema/alias permissions by role; never use admin credentials for HTTP traffic.
5. **Index-level or document-level security** if supported by your edition/service and required; do not assume it is available by default or replaces API checks.
6. **Audit/retention:** log query shapes, latency, and errors; redact PII and protect snapshots and DLQs.
7. **Fail-closed for sensitive actions:** read latest source/authorization before downloads, purchases, publishing, or edits.

### 18.1. A Special Hazard: Stale Access Permissions

Suppose a course switches from PUBLIC to PRIVATE. The primary source commits immediately, but the index receives the event 10 seconds later. If a download API treats a search hit as proof of access, an unauthorized user can fetch the content. Therefore **search results are only candidates/references**, and endpoints serving content or side effects must enforce access checks against authoritative data.

### 18.2. Full-Text Queries Can Still Leak Existence

Even if an API hides field contents, having a confidential document **counted in totals, facets, or autocomplete** reveals its existence. Therefore **facets, suggestions, and total hits** must enforce the same visibility constraints, or sensitive documents should be kept out of public search indexes.

### 18.3. Do Not Trust Highlight HTML or Raw Search Input

Keywords and user-generated text may contain HTML/script-like content. When rendering snippets, the frontend must escape/sanitize for its DOM context. JSON parameterization prevents Query DSL injection, but does not prevent browser XSS. Also cap regex/wildcard usage, term counts, query size, and execution budgets to prevent resource exhaustion.

## 19. Error Handling: Empty Results Are Not Index Failures

| Scenario | Classification | Handling Path |
| --- | --- | --- |
| Valid search returns 0 hits | Business outcome | Return empty list; optionally suggest query refinements |
| Query body mismatches mapping/type | Validation/mapping bug | Fix query/index, emit metrics, do not retry indefinitely |
| Missing alias/index | Deployment/config error | Return dependency error, alert, check alias |
| Insufficient permissions (401/403) | Security/config | Never fall back to admin credentials |
| Search 429 or overload | Transient overload | Backoff/jitter/circuit breaker; prevent retry storms |
| Search timeout/5xx | Dependency failure | Bounded retry if safe; documented degraded mode |
| Search returns stale hit | Indexing/refresh lag | Re-verify from primary source for sensitive actions |
| Bulk returns `errors=true` | Partial failure | Inspect each item; retry transient subset, DLQ mapping errors |
| Index version conflict | Stale/duplicate event or race | Classify by revision; never retry same event endlessly |
| Reindex missed events/deletes | Drift/migration bug | Reconcile, catch up stream, roll back alias if needed |
| Unparseable search hit | Schema contract drift | Emit metrics, repair/reindex; never mask as not found |

### 19.1. Retries Must Bind to Deadlines and Idempotency

An HTTP search READ may be retried boundedly on transient backend failures, though results can shift as the index updates; do not promise a frozen snapshot. An INDEX/DELETE/BULK write after a timeout may have already applied; retries must rely on **deterministic IDs + revisions**, with DLQ/reconcilers resolving indeterminate outcomes.

If SDK, service, gateway, and queue layers all retry independently, request volume can multiply catastrophically. Design end-to-end retry budgets, backoff/jitter, and load-shedding policies so retries do not worsen an outage.

### 19.2. Observing Synchronization Lag

Example targets:

~~~text
Search lag p95 after source commit <= 10 seconds
Stale public visibility incidents = 0
Unresolved bulk failures > 5 minutes = 0
DLQ backlog > 0 -> alert for investigation
~~~

These are **illustrative SLOs** to tailor to real requirements. Measure lag from **valid source commit/event timestamp until that revision becomes searchable**, not merely HTTP indexing duration. Measuring only "worker sent successfully" misses queue and refresh delays.

Also track **oldest unprocessed event age**, sampled revision gaps, and refresh/query impact. Never put raw `tenantId`, `courseId`, or PII into high-cardinality metric labels; use trace IDs, query shapes, and proper authorization auditing.

## 20. Testing: Correct Query Syntax Is Not Enough—Verify Consistency

Unit-testing a Java query builder is necessary, yet **does not prove analyzers, indexes, scorers, or aliases work properly**. Test across multiple layers:

| Test Layer | Example | Goal |
| --- | --- | --- |
| **Unit tests** | Query factory, ID factory, event mapper | Guard Java contracts and allowlists |
| **Contract tests** | Mapping JSON, REST/client versions | Catch API/schema incompatibilities |
| **Integration tests** | Real Elasticsearch/OpenSearch instance | Tokenization, Query DSL, aliases, bulk, refresh |
| **Pipeline tests** | Source → outbox/CDC → indexer | Ordering, replay, duplicates, deletes, checkpoints |
| **Load/relevance tests** | Hundreds of thousands of docs + real queries | p95/p99, shards, scoring, facets, Vietnamese matching |
| **Security tests** | Tenant A/B, PRIVATE → PUBLIC → PRIVATE | Prevent permission leaks in hits/facets/suggestions |
| **Recovery tests** | Index outage, alias swap, reindex, DLQ | Recover without losing events or resurrecting deleted docs |

### 20.1. Unit-Testing the Query Builder Against Raw DSL Injection

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CourseSearchQueryFactoryTest {
    private final CourseSearchQueryFactory factory =
        new CourseSearchQueryFactory(new ObjectMapper());

    @Test
    void tenantAndStatusAlwaysInFilters() {
        JsonNode query = factory.build(
            "org-42", "java", "INTERMEDIATE", 20);
        JsonNode filters =
            query.path("query").path("bool").path("filter");

        assertEquals(
            "org-42",
            filters.get(0).path("term").path("tenantId").asText());
        assertEquals(
            "PUBLISHED",
            filters.get(1).path("term").path("status").asText());
        assertEquals(20, query.path("size").asInt());
    }

    @Test
    void apostrophesRemainQueryData() {
        String rawText = "O'Reilly { } [ ]";
        JsonNode query = factory.build(
            "org-42", rawText, null, 10);

        String boundText = query.path("query")
            .path("bool").path("must").get(0)
            .path("multi_match").path("query").asText();

        assertEquals(rawText, boundText);
        assertTrue(query.path("query").path("bool")
            .path("filter").isArray());
    }

    @Test
    void rejectsUnboundedPagesAndUnknownLevels() {
        assertThrows(
            IllegalArgumentException.class,
            () -> factory.build("org-42", "java", null, 10000));
        assertThrows(
            IllegalArgumentException.class,
            () -> factory.build("org-42", "java", "INTERNAL", 20));
    }
}
~~~

This test sends no requests to a search engine. It verifies only that **Java preserves tenant/status filters and treats query text strictly as JSON data**. Pair it with integration tests against a real server to verify Query DSL and mappings.

### 20.2. Mapping and Analyzer Integration Tests

A solid integration test:

1. Starts an Elasticsearch/OpenSearch test instance matching the deployment's **version and plugins**.
2. Creates a physical index with the section 4 mapping and sets up `courses_read`/`courses_write` aliases.
3. Indexes one PUBLISHED course named **"Lập trình Java"** for `org-A`, one PRIVATE course for `org-A`, and a similar course for `org-B`.
4. Waits for a controlled test refresh rather than long fixed sleeps.
5. Queries **"lap trinh java"** and checks Vietnamese matching per the configured analyzer and expected relevance.
6. Queries `org-A`, asserting zero hits from `org-B` and no PRIVATE hits even in facets.
7. Runs `term` on status/tenant and `match` on title to verify exact vs. analyzed semantics.
8. Calls `_analyze` to inspect accented and unaccented tokens.
9. Inserts two hits with identical `publishedAt` to verify tie-breaker sorting and continuation.
10. Sends an unknown field under `dynamic=strict` and verifies mapping rejection per contract.

### 20.3. Testing Out-of-Order, Duplicates, and Deletions

Mandatory scenario:

~~~text
Source revision 18 = PUBLISHED.
Source revision 19 = PRIVATE.

Indexer receives v19, deletes document.
Indexer receives v18 late.

Final expectations:
  course must not appear in public index;
  v18 must not resurrect data;
  source revision/tombstone suffices for safe replay.
~~~

Additionally:

- **Duplicate v18:** does not create two search documents.
- **Timeout after indexing v18:** retry with same ID/revision does not corrupt data.
- **Mapping error:** event goes to DLQ/repair, not acked as success.
- **Bulk 200/`errors=true`:** only successful items are checkpointed.
- **Backfill v15 after live update v18:** v15 does not overwrite the newer snapshot.
- **Reindex during deletion:** PRIVATE doc does not appear in v2 after alias swap.
- **Indexer stop and restart:** resumes from the proper checkpoint without losing events.

**You cannot claim exactly-once delivery merely because documents share an `_id`.** Meaningful guarantees rest on **correct final state** via idempotent, version-aware processing, checkpoint/replay, and reconciliation.

### 20.4. Resource and Relevance Tests

Seed test data featuring:

- Multiple tenants with skewed data sizes.
- Long titles/descriptions, multi-valued tags, and documents missing optional fields.
- Accented and unaccented Vietnamese keywords, compound words, proper names, typos, and synonyms.
- Many documents sharing sort keys and concurrent updates during pagination.
- Low- and high-cardinality facets, plus nested arrays where applicable.

Measure p50/p95/p99, heap, shards, bulk/indexing latency, QPS, and relevance metrics. A local index with 20 documents does not prove cluster SLO compliance at millions of documents and high concurrent query load.

## 21. Elasticsearch/OpenSearch vs. Indexes in Other NoSQL Stores

| Need | Elasticsearch/OpenSearch Index | Primary Sources in This Module |
| --- | --- | --- |
| Exact ID lookup | Possible via `_id`/`term`, though primary lookup may be needed | MongoDB `_id`, Redis key, Cassandra PK, Neo4j business key |
| Full-text relevancy | Specialized, with analyzers and scoring | Depends on each engine's features/indexes |
| Faceting/aggregations | Strong for catalog search with good mappings | Depends on engine and query pattern |
| Multi-hop relationship queries | Not a general graph traversal engine | Neo4j is usually more suitable |
| High-load partition reads/writes | Does not replace Cassandra/DynamoDB for key-driven access | Cassandra/DynamoDB are purpose-built for key paths |
| Object/session TTL cache | Not its primary role | Redis is typically suited |
| Business transactions | Does not replace primary transactional invariants | Choose an engine with required guarantees and workflows |
| Read-after-write search | Near-real-time + refresh/indexing lag | Primary-key reads have different semantics |
| Analyzer/schema changes | Usually create new index and reindex | Migration follows each source's semantics |
| Current permissions | Must enforce authorization, often verifying source | Permission/business-policy store is the authority |

**The question is not "which NoSQL is best?" but "which access path needs optimization and which engine owns correctness?"** A system may combine Cassandra for key-based events, Neo4j for relationships, Redis for caching, MongoDB for aggregates, and Elasticsearch/OpenSearch for search—bearing in mind that every copy adds synchronization, authorization, and operational complexity.

## 22. Pre-Adoption Search Store Checklist

- Is there a concrete **access pattern table** covering query text, filters, sorting, facets, page sizes, and freshness?
- Is the **source of truth** defined along with who owns writes to the search projection?
- Does the search document contain only **permitted fields**, plus schema version/revision?
- Is **_id** deterministic from `tenantId` + business ID, collision-free, and free of sensitive PII?
- Do **text/keyword/date/number/nested** mappings match real queries?
- Has the Vietnamese analyzer been tested with `_analyze` and labeled queries?
- Does the query builder enforce tenant/status/visibility filters and reject raw DSL?
- Are size, depth, regex, fuzziness, and aggregation budgets bounded?
- Does the source enforce monotonically increasing revisions?
- Does outbox/CDC/replay guarantee no lost events between source commits and indexing?
- Are duplicate and out-of-order events handled using revisions?
- Do DELETE/PRIVATE transitions prevent stale events from resurrecting documents long-term?
- Does the bulk worker check **errors and per-item statuses** before advancing checkpoints?
- Are DLQs, bounded retries, indexing-lag metrics, and reconcilers in place?
- Are read/write aliases, reindex plans, event catch-up, and rollbacks ready?
- Are permissions tested across hits, facets, suggestions, downloads, and pagination tokens?
- Are shards, replicas, refresh, heap, queues, and throttling monitored?
- Are search outages distinguished from empty result sets?
- Have client/server compatibility and deployed Elasticsearch/OpenSearch features been verified?
- Are integration, load, relevance, and security tests run rather than Java mocks alone?

## 23. Common Misconceptions

**"Once indexed successfully, search sees it immediately."** Not necessarily. NRT refresh and pipeline lag govern search visibility.

**"The search index is always an exact mirror of the source."** No. It can lag, miss events, or suffer revision/mapping drift; reconciliation is required.

**"A deterministic `_id` prevents out-of-order event bugs."** False. An older writer can overwrite a newer state without versioning.

**"Deleting from search once prevents old events from resurrecting the document."** False if engine tombstones/versions expire or reindex/replication has bugs.

**"text and keyword are the same string storage type."** False regarding analysis, query, sort, and aggregation semantics.

**"Adding a new analyzer automatically re-indexes old data."** No. Reindexing is usually required.

**"Filtering by tenant in Java after search returns results is enough."** No. It risks leaking counts/facets, wastes resources, and weakens defense; filter inside the query alongside authorization.

**"Query DSL is JSON, so accepting it directly from clients is always safe."** False. Valid JSON can still trigger expensive queries, unauthorized fields, or scripts.

**"An HTTP 200 from `_bulk` means all documents succeeded."** False. You must inspect `errors` and every item.

**"An alias swap fixes missing data in the new index."** No. Aliases only route queries; you still need backfill, catch-up, and verification.

**"LIMIT `size=20` means the query only touches 20 documents."** No. The search engine may evaluate large amounts of internal state.

**"Having 2 replicas means each document has 2 permanent backups."** Replicas are not snapshots/backups; understand replica counts and node failure modes.

**"Any Elasticsearch Java Client works with any OpenSearch version."** No. Verify compatibility and actual supported features.

**"A PUBLISHED hit is enough authorization for downloading."** False. Permissions and status may have already changed in the primary source.

**"All search errors should return an empty list so the UI doesn't break."** False. Distinguish 0 hits from dependency outages or mapping errors.

## 24. Scenario Exercises

**Question 1 — Choosing a Role.** A system stores courses in Cassandra by `tenant+courseId`, but the UI needs to search `"java bảo mật"` across titles and descriptions. What role should the search store play?

**Question 2 — Text vs. Keyword.** A team maps both `title` and `status` as `text`, then runs a `term` query for `status=PUBLISHED` and sorts by `title`. What issues can occur?

**Question 3 — Vietnamese.** The title is `"Lập trình Java"`, a user types `"lap trinh java"` and gets no results. What should be checked before changing the query?

**Question 4 — Tenant.** A search request takes `tenantId` from the URL without permission checks. The query applies a `term` filter matching the user-supplied `tenantId`. Is this safe?

**Question 5 — Near-Real-Time.** A course is published in the primary DB and the index operation succeeds, yet search does not show it immediately. Why, and how should the UI handle it?

**Question 6 — Facet Leak.** The search API returns only tenant A's courses, but facets are computed across the entire index. Why is this an authorization bug?

**Question 7 — Object vs. Nested.** A document's `instructors` holds `(I1, PRIMARY)` and `(I2, ASSISTANT)`, and a query checks for `(I1, ASSISTANT)`. Why can an object array produce a false positive?

**Question 8 — Bulk.** HTTP `_bulk` returns 200, `response.errors=true`, and one item has status 429. May the worker acknowledge the entire batch?

**Question 9 — Revision.** Event v19 is indexed before v18, and the v18 worker runs afterward. What must the final protection rely on?

**Question 10 — Delete.** A course becomes PRIVATE at revision 20, then a reindex from a v18 snapshot brings it back. How do you prevent this?

**Question 11 — Alias.** A team adds `title.folded` for older data by updating the mapping on the live index. Why can unaccented search still fail?

**Question 12 — Pagination.** The UI wants to jump from page 1 to page 3000 using `from+size`. What are the risks and alternatives?

**Question 13 — Snapshot.** A team uses `search_after` without PIT while data is constantly modified. Can they guarantee every hit is returned exactly once?

**Question 14 — Search DSL Injection.** Clients are allowed to submit raw Query DSL with wildcards, regexes, and scripts on any field. Is JSON parameterization enough protection?

**Question 15 — Indexer Outage.** Primary DB writes succeed while the search cluster is down for one hour. What must exist so data becomes searchable once the cluster recovers?

**Question 16 — Search Availability.** The search cluster fails and the adapter returns `[]` instead of a dependency error. What are the operational/UX consequences?

**Question 17 — Client Compatibility.** A team switches from Elasticsearch server to OpenSearch while keeping the old Java client/version. What must be verified?

**Question 18 — Scoring.** A team wants to boost `title` and support unaccented search scoring. How should they design mapping/query/analyzer and test it?

**Question 19 — Shards.** A small index is split into too many shards, causing high heap/metadata overhead. What should be done?

**Question 20 — Security.** A hit still shows `status=PUBLISHED` in search while the source already flipped to `PRIVATE`. A user tries to download a paid video. Which source makes the final access decision?

### Suggested Answers

1. Elasticsearch/OpenSearch serves as a **search read model/projection** fed from Cassandra; Cassandra continues owning primary data and business invariants.
2. `status` should be **keyword** for exact filtering; `title` should be **text** for full-text, with a `keyword` subfield for exact sorting/aggregations.
3. Inspect mapping, index analyzer, search analyzer, actual tokens via `_analyze`, Unicode/diacritics, data version, and folding/word-segmentation requirements.
4. No. Authorization must verify the caller belongs to the tenant; the query filter only restricts results to the authorized value.
5. Event pipelines incur lag and indexes require refresh for searchability. The UI can display a syncing indicator or read course details from the primary source.
6. Facets/counts can reveal the existence or distribution of another tenant's data. Apply identical tenant/visibility filters to aggregations.
7. Object arrays flatten field values, letting conditions match across two different array elements. Use `nested` mapping/queries when conditions must match the same element.
8. No. Check item-level statuses, retry the transient subset, and acknowledge operations per contract.
9. Monotonically increasing source revisions, appropriate external versioning/CAS, deterministic IDs, and duplicate/stale event handling.
10. Use current source state and revision/tombstone watermarks, replay deletes after backfill, and verify before alias cutover so stale snapshots cannot win.
11. Index-time analyzers do not retroactively reprocess existing documents. Create a v2 index, reindex, and swap aliases once events catch up.
12. Deep pagination is expensive and hits window caps; use `search_after` with deterministic sorting, PIT where needed/supported, and bounded tokens.
13. No. Documents can be added, updated, or deleted between pages, causing duplicates or omissions. PIT or a clearly bounded snapshot/checkpoint workflow is needed.
14. No. Even valid JSON can be prohibitively expensive or bypass permissions. Use DTOs/allowlists/query templates and restrict fields, operators, size, and deadlines.
15. Durable outbox/CDC/broker events with sufficient retention, checkpoints, retry/backoff, replayable workers, and reconcilers to fix missing/incorrect records.
16. Hides the distinction between "no matches" and an outage, suppresses alerts, and misleads users into thinking courses do not exist. Return dependency errors or an explicit degraded mode.
17. Check Java client/server versions, REST mappings, analyzers/plugins, security, aliases, vector/PIT features, and run integration tests.
18. Map `text` plus `title.folded` with an appropriate analyzer, boost fields in `multi_match`, test accented/unaccented queries, and measure precision/nDCG on representative query sets.
19. Evaluate shard sizing against workload, consider reindex/split/shrink per server capabilities, and measure heap, segments, latency, and recovery before changing.
20. **The source of truth and authorization system** decide. Search hits are only candidates/hints, never authorization tokens.

## Key Takeaways

**Elasticsearch or OpenSearch should be treated as a search index built from an authoritative data source**, not an automatic replacement for business transactions. Good design starts from access patterns: pick **text, keyword, date, and number** mappings, verify Vietnamese analyzers, and build Query DSL with tenant/visibility filters, relevance tuning, and resource limits. On the write path, use **outbox/CDC, deterministic document IDs, revisions, per-item bulk checks, replay, and reconciliation** to avoid stale indexes or resurrected deletions. For mapping/analyzer changes, create a **new index version, backfill, catch up, and cut over aliases**. Finally, always separate NRT search from current permissions and state, monitor indexing lag/shards/latency, and test both the Java adapter and a real Elasticsearch/OpenSearch cluster.
