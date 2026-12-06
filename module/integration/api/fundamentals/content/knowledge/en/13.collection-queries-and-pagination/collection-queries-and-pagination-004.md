# Distinguishing Full-Text Search from Attribute Filtering

## 1. Two Seemingly Similar Needs Requiring Two Different Contracts

A commerce app integrates a product catalog API to help staff pick items. There are two questions:

- "Find products related to **tai nghe Bluetooth** (Bluetooth headphones)."
- "Fetch products with `category = AUDIO`, `status = ACTIVE`, and price from 300,000 to 1,500,000 VND."

The first requires **full-text search**: matching a phrase against text fields such as name, description, or keywords, and typically ranking results by **relevance**. The second requires **attribute filtering**: evaluating deterministic predicates over known fields such as category, status, price, and time.

Both can be served via `GET /v1/products`, yet **matching semantics, ordering, pagination, performance, and the guarantees callers can rely on are fundamentally different**. The API should clarify that distinction directly in its contract instead of treating every query parameter as "search."

| Perspective | Full-Text Search | Attribute Filtering |
| --- | --- | --- |
| What does the user want? | Discover content relevant to a word/phrase | Select records satisfying exact conditions |
| Typical input | `q=tai nghe bluetooth` | `category=AUDIO&status=ACTIVE` |
| Processed fields | Name, description, indexable text | Typed fields with published operators |
| Meaning of "match" | Depends on text analyzer and search policy | Depends on deterministic comparisons: equal, in-set, range... |
| Default ranking | Typically by relevance | Typically by a specified stable order |
| Guarantees to document | Tokenization, Vietnamese diacritics, searched fields, match rules, index freshness | Types, units, range bounds, handling of `null`/missing fields |
| Primary risks | Unpredictable results if analysis/ranking is undocumented; index lag | Wrong comparison semantics, wrong timezone/unit, cross-tenant leakage |

**Crucial example:** searching `SKU-1024` in a "product search" box may match unrelated products whose descriptions mention that code. If the system needs to identify **one exact SKU**, it should provide an `sku=SKU-1024` filter or an identifier lookup endpoint per contract—not use full-text search as an exact match.

## 2. Sample Dataset for Reasoning About Results

Suppose the API holds these products, with price unit **VND**:

| ID | Name | `category` | `status` | `priceAmount` |
| --- | --- | --- | --- | ---: |
| `P-100` | Tai nghe Bluetooth chống ồn | `AUDIO` | `ACTIVE` | 950000 |
| `P-101` | Tai nghe có dây | `AUDIO` | `ACTIVE` | 250000 |
| `P-102` | Loa Bluetooth mini | `AUDIO` | `ACTIVE` | 550000 |
| `P-103` | Tai nghe gaming | `GAMING` | `ACTIVE` | 1200000 |
| `P-104` | Tai nghe Bluetooth tiêu chuẩn | `AUDIO` | `INACTIVE` | 800000 |
| `P-105` | Tai nghe thể thao | `AUDIO` | `ACTIVE` | 1800000 |
| `P-106` | Adapter tai nghe | `ACCESSORY` | `ACTIVE` | 110000 |
| `P-107` | Tai nghe chụp tai | `AUDIO` | `ACTIVE` | 1250000 |

In the example contract:

- `priceAmount` is an **integer in VND**, not a floating-point number with an unstated unit; all prices in this query set share `currency = VND`.
- `category` and `status` are controlled enum values, not free-form prose.
- Indexed full-text fields are `name` and `description`; attributes like `sku`, `status`, and `priceAmount` **do not automatically** become full-text searchable content.
- Every resource is returned only if the caller is authorized to view it and it meets the API's publication policy.
- To walk through the examples, assume searching `q=tai nghe` requires **both words** to appear after normalization in the designated fields. This is an **example rule**, not a mandatory default of every full-text engine.

Products whose names contain "tai nghe" are `P-100`, `P-101`, `P-103`, `P-104`, `P-105`, `P-106`, and `P-107`. However, after additionally filtering `category=AUDIO`, `status=ACTIVE`, and price within the closed interval **[300000, 1500000]**, only **`P-100` and `P-107`** remain. Search determines **relevance**, whereas filtering determines **which items are eligible for the result set**.

## 3. What Does Full-Text Search Actually Do?

### 3.1. More Than Just Checking a Substring

A typical full-text search executes several steps:

1. Select the **searchable text fields**, such as name and description.
2. Normalize text per policy: case, punctuation, Unicode normalization, Vietnamese diacritics, or word variants.
3. Split into **tokens** or search terms and build an **inverted index** or suitable search structure.
4. Analyze the user's query string using corresponding rules.
5. Find matching documents, then optionally compute a **relevance score** from term position, frequency, field weights, and other signals.
6. Apply authorization and attribute filters, sort, and paginate.

```mermaid
flowchart LR
    D["Product name, description"] --> N["Text normalization and analysis"]
    N --> I[("Search index")]
    Q["q=tai nghe"] --> P["Query analysis"]
    P --> I
    I --> M["Matching docs and relevance"]
    F["category, status, price, permissions"] --> K["Apply mandatory predicates"]
    M --> K
    K --> R["Sort + paginate"]
    R --> O["Product list"]
```

This diagram is a conceptual model; **not every API must use Elasticsearch, Solr, a specific database, or a separate search engine**. A service may use its database's full-text index, yet public behavior must still be described independently of the underlying engine.

### 3.2. Examples of Tokens and Linguistic Differences

Several queries may express closely related intent:

```text
tai nghe bluetooth
Tai Nghe Bluetooth
tai-nghe bluetooth
tai nghe không dây
```

Whether they **produce equivalent results** depends on the contract. For example, the analyzer may be case-insensitive without automatically equating "không dây" (wireless) with "Bluetooth." Vietnamese text also involves diacritics, spaces, compound words, and word segmentation.

| Analysis Choice | Question to Publish or Test |
| --- | --- |
| Case sensitivity | Does `Tai Nghe` match `tai nghe`? |
| Vietnamese diacritics | Does `dien thoai` match `điện thoại`? If so, in what scope? |
| Vietnamese segmentation | Is "tai nghe" treated as one compound term or two tokens? |
| Hyphens and punctuation | Is `tai-nghe` tokenized identically to `tai nghe`? |
| Stop words | Are common words ignored when scoring? |
| Word forms and synonyms | Is "không dây" expanded to "Bluetooth"? |
| Exact phrase search | Are double quotes supported for phrase search? |
| Typos | Are spelling suggestions or fuzzy matching enabled? What is the edit-distance threshold? |

**Full-text search is not synonymous with embedding-based semantic search.** A system may use lexical search, fuzzy matching, synonyms, semantic search, or a hybrid, yet the API must explicitly state its guarantees; never advertise that all synonyms will match merely because an endpoint accepts `q`.

### 3.3. Results Are Ranked, Not Simply "Equal or Not Equal"

For `q=tai nghe`, a product with the phrase at the start of its name may rank higher than one mentioning it only in the description. Ordering depends on the server's scoring algorithm and weights.

**Clients should not depend on an absolute `relevanceScore` or an immutable default order** unless the contract guarantees it. When data, indexes, or ranking algorithms change, two matching results can swap positions while still fulfilling search semantics.

When a fixed business ordering such as "lowest price first" is needed, the client should request an explicitly supported sort rather than relying on relevance scores.

## 4. Attribute Filtering Is a Different Kind of Contract

### 4.1. Comparisons Must Be Deterministic

Example:

```http
GET /v1/products?category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000 HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

The illustrative contract interprets these predicates as:

```text
category = "AUDIO"
AND status = "ACTIVE"
AND priceAmount >= 300000
AND priceAmount <= 1500000
AND caller is authorized to view the product
```

There is no full-text ranking in this request because **`q` is absent**. If the server receives no `sort`, it must define a deterministic default order rather than returning arbitrary database row order.

| Filter Type | Illustrative Query | Semantics to Document |
| --- | --- | --- |
| Exact equality | `sku=SKU-1024` | ID/SKU matching per contract normalization rules |
| Enum value | `status=ACTIVE` | Accepts only published values; never guess |
| Numeric range | `minPrice=300000&maxPrice=1500000` | VND unit, whether endpoints are inclusive |
| Value list | `category=AUDIO&category=GAMING` | OR or AND within same field? Are repeated keys allowed? |
| Date/time | `createdFrom=...&createdTo=...` | Timezone, bounds, and missing-timestamp rules |
| Boolean | `available=true` | Do `true`, `false`, and omitted have three distinct meanings? |
| Empty or missing value | `brandMissing=true` | Are missing, `null`, and empty string treated alike? |

**Never infer from parameter syntax:** `minPrice` and `maxPrice` are names chosen by this example API, not standard HTTP syntax every server must understand.

### 4.2. Value Domains, Units, and Numeric Bounds

In this example:

- `minPrice` and `maxPrice` are **non-negative integers** in VND.
- Bounds **are inclusive**: prices of exactly 300,000 or 1,500,000 match.
- When both are supplied, `minPrice <= maxPrice` is required.
- Sending only `minPrice` imposes no upper bound; sending only `maxPrice` imposes no lower bound.
- `minPrice=abc` or `minPrice=-1` is meaningless and must trigger a validation error.

In multi-currency APIs, comparing `priceAmount` without specifying units causes confusion. Either require `currency` or publish a clear conversion rule, along with which price is filtered (list price, discounted price, tax-inclusive...). **Having a numeric type is insufficient if the unit's meaning is unclear.**

### 4.3. Multi-Value Filters and AND/OR Logic

Suppose the API allows repeating `category` and defines:

```text
category=AUDIO&category=GAMING&status=ACTIVE
```

to mean:

```text
(category = AUDIO OR category = GAMING)
AND status = ACTIVE
```

This is a choice **of the example contract**, not the default semantics of repeated query keys. Another server might use comma-separated syntax, a dedicated filter expression, or reject duplicate keys. Without explicit documentation, frameworks may pick the first value, pick the last value, or create an array, yielding wrong results.

If filter groups require nested OR logic, design a bounded expression language or dedicated query endpoint rather than letting clients submit arbitrary SQL or code.

### 4.4. Filtering `null`, Missing Fields, and Empty Strings

For example, filtering for products with no brand data:

- `brandMissing=true`: the API may define this as "no published brand."
- `brand=`: might be treated as an empty string, not a missing-value check.
- Omitting `brand`: no filter on brand.

If these states differ in the data model, **explain how each is represented**. Never assume `brand=null` in a query string means JSON `null`; query strings are plain text and type coercion depends on the contract.

## 5. Combining Full-Text Search and Filtering Without Blurring Semantics

In practice, users often enter a search box query while also selecting filters. A contract may specify:

```http
GET /v1/products?q=tai%20nghe&category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000&sort=relevance&limit=1 HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

In the query string, `%20` encodes a space; clients should use a URL/query-parameter builder rather than concatenating strings manually without percent-encoding.

Illustrative rules:

1. `q=tai nghe` identifies documents matching the published **text analysis**.
2. `category=AUDIO`, `status=ACTIVE`, and the price range act as **mandatory predicates**. A high-relevance product is still excluded if it fails any filter.
3. `sort=relevance` orders products **that passed the filters** by relevance; on equal scores, the server can use ID as a stable secondary key.
4. `limit=1` limits the item count of **one page**, not the total matching products system-wide.

From the table in Section 2, the two products matching both text and filters are **`P-100` and `P-107`**. In the illustration below, the server places `P-100` first; **this is a hypothetical ordering**, not a claim that any specific ranking algorithm will always pick it.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private

{
  "data": [
    {
      "id": "P-100",
      "name": "Tai nghe Bluetooth chống ồn",
      "category": "AUDIO",
      "status": "ACTIVE",
      "priceAmount": 950000,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 1,
    "hasMore": true,
    "nextCursor": "opaque-next-page-token"
  },
  "query": {
    "q": "tai nghe",
    "sort": "relevance"
  }
}
```

`nextCursor` is solely a **hypothetical placeholder**, not a token you can decode or reuse against a live service. Clients must send back the exact value returned by the server alongside the **same search/filter/sort conditions** that produced it.

### 5.1. Do Not Overload a Search Box into an Ambiguous String Filter

An API using `search=ACTIVE` to both search text and guess status causes bugs: staff typing a product named "Active" get unexpected results, and the client cannot tell whether it is text or an enum.

Separate cleanly:

```text
q=active          -> search for the term "active" in searchable text fields
status=ACTIVE     -> match only products whose status equals enum ACTIVE
sku=SKU-1024      -> look up exact SKU attribute per identifier rules
```

Never apply regex or fuzzy matching to `sku` when the contract defines exact matching. Conversely, do not force `q` to require **exact equality** with product names when the goal is flexible text discovery.

### 5.2. Absent `q` vs. Empty `q` Can Differ

In this example, the API chooses:

- **No `q`:** apply attribute filters only; default sort is `updatedAt` descending then `id` descending.
- **Non-empty `q`:** apply full-text search and default to `sort=relevance` when `sort` is omitted.
- **`q=` or whitespace-only:** return `400 INVALID_QUERY` instead of silently treating it as "all products."
- After whitespace trimming, `q` length must be **2 to 100 Unicode code points** per the illustrative policy.
- `sort=relevance` **is valid only when `q` is present**; filter-only queries must pick another sort such as `price_asc` or the published default.

These choices are not mandatory HTTP rules. Another service might treat `q=` identically to omitting `q`, provided it documents this so clients know exactly what to expect.

## 6. Sorting: Relevance Differs from Reproducible Ordering

**Full-text search** typically prioritizes the most relevant matches. **Attribute filtering** typically supports list browsing and operational actions where predictable ordering matters.

| Scenario | Suitable Sort | Impact |
| --- | --- | --- |
| User searches `q=tai nghe` | `relevance` | Relevant matches rank higher; order can shift when index/ranking updates |
| Staff view cheapest products first | `price_asc` | Ascending price; needs secondary key on price ties |
| Syncing recently modified products | `updated_desc` or sync-specific order | Needs rules for records updated between pages |
| API list with no sort specified | Published default, e.g., `updatedAt DESC, id DESC` | Independent of physical database row order |
| Search results sorted by creation date | `created_desc` if supported by API | Relevance is no longer primary; document the priority change |

### 6.1. Secondary Keys Resolve Ties

If `P-100` and `P-107` have the same price, `ORDER BY priceAmount ASC` alone does not decide which comes first. A clear design:

```text
sort=price_asc
Effective order: priceAmount ASC, id ASC
```

When products tie in price, `id` establishes a **total, stable secondary order within a data snapshot**, reducing duplicate/skip risks during pagination. For relevance, define an appropriate tie-breaking rule, while noting **order is not guaranteed to remain identical across two searches when the index or data changes**.

### 6.2. Clients Should Not Sort by Arbitrary Field Names

Accepting arbitrary `sort=internalMargin` or `sort=sqlExpression(...)` can expose internal data, trigger expensive queries, or introduce injection risks. Use an **allowlist** such as `relevance`, `price_asc`, `price_desc`, `updated_desc`, each with documented semantics.

## 7. Paginating Search and Filter Results

A collection may hold millions of resources. Even when `q` or filters are selective, the API should not return everything in a single response. Specify page size, continuation mechanics, and **result-set consistency**.

### 7.1. Offset vs. Cursor Pagination

| Criterion | `offset`/`limit` | Cursor |
| --- | --- | --- |
| Example | `?offset=20&limit=20` | `?cursor=opaque&limit=20` |
| Jumping to page numbers | Generally easier | Usually sequential next-page traversal |
| Inserts/deletes near top of list | Prone to duplicates/skips without snapshots | Can reduce issues with appropriate keys and constraints |
| Very deep offsets | Can incur heavy scan/skip costs | Often more efficient with proper keys and indexes |
| Relevance shifts on re-indexing | Order can still change | Cursors **do not guarantee snapshots either** |
| Contract requirements | Offset base, limits, and ordering | Opaque cursor, bound scope, TTL, cursor errors |

In this example, the API uses `limit` from **1 to 100** and an opaque cursor. Every condition shaping the results—`q`, filters, sort, permission scope, and key parameters—should be bound to or validated against the cursor so clients cannot reuse one query's token on another query.

Illustrative next-page request:

```http
GET /v1/products?q=tai%20nghe&category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000&sort=relevance&limit=1&cursor=opaque-next-page-token HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Suppose the next page returns `P-107`:

```json
{
  "data": [
    {
      "id": "P-107",
      "name": "Tai nghe chụp tai",
      "category": "AUDIO",
      "status": "ACTIVE",
      "priceAmount": 1250000,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 1,
    "hasMore": false,
    "nextCursor": null
  }
}
```

Never tamper with cursors, decode them to guess DB structure, or increment IDs manually. **A cursor is part of the query protocol**, not a resource ID.

### 7.2. Cursors Do Not Automatically Create Immutable Snapshots

Suppose after page 1, a product is renamed, deleted, changes status, or the search service re-indexes. Search results can shift. Cursors preserve exact ordering and membership across pages **only if the server genuinely supports snapshots, point-in-time search, search sessions, or another published consistency strategy**.

If the API provides only *best-effort pagination* over live data, it must document the risk of skipped or duplicate records during mutations. Clients should design accordingly, such as deduplicating by ID on receipt; however, client-side deduplication **cannot substitute** for completeness guarantees in strict synchronization workflows.

### 7.3. Keyset Example for a Deterministic Filtered Sort

With `sort=price_asc` and secondary key `id ASC`, the server can paginate using:

```sql
-- Illustrative SQL only, not a complete statement for every DB.
SELECT id, name, price_amount
FROM products
WHERE category = :category
  AND status = :status
  AND price_amount >= :min_price
  AND price_amount <= :max_price
  AND (
    price_amount > :last_price
    OR (price_amount = :last_price AND id > :last_id)
  )
ORDER BY price_amount ASC, id ASC
LIMIT :page_limit;
```

In production, add **data-layer authorization**, parameterized queries, snapshot/freshness controls, and nullable handling where applicable. Clients should never supply `last_price`/`last_id` directly; the server hides them inside a protected cursor.

For **relevance** sorting, scores change and may not map cleanly to a single DB key. Search engines usually provide dedicated continuation mechanisms; verify fit rather than mechanically copying the keyset SQL above.

### 7.4. Totals and Facets Are Not Always Free

A response may return only `hasMore` and `nextCursor`. If `totalCount` is provided, the contract must state whether the count is **exact or estimated**, whether it respects permissions and filters, and as of what moment.

**Facets** are aggregations powering filter UIs, such as product counts per category. Facet counts may be computed **after applying `q`, permissions, and all filters**, or intentionally **omitting the filter on that facet itself** to show alternative options. Both are useful yet produce different numbers; document clearly and never let counts reveal sensitive data outside the caller's permissions.

## 8. Defining an Exact Query Parameter Contract

An API should publish parameter names, types, constraints, defaults, valid combinations, and error codes. Example table:

| Parameter | Parsed Type | Semantics and Constraints |
| --- | --- | --- |
| `q` | Optional string | Full-text on `name`, `description`; trimmed; 2–100 code points if present; query tokens ANDed in example |
| `sku` | Optional string | Exact match; if sent with `q`, both conditions apply |
| `category` | Repeatable enum | `AUDIO`, `GAMING`, `ACCESSORY`; multiple values are ORed within the field |
| `status` | Enum | `ACTIVE` or `INACTIVE` per permissions and policy; example defaults to `ACTIVE` only |
| `minPrice` | Non-negative integer | VND, inclusive lower bound |
| `maxPrice` | Non-negative integer | VND, inclusive upper bound; `minPrice <= maxPrice` |
| `sort` | Enum | `relevance`, `price_asc`, `price_desc`, `updated_desc`; `relevance` requires `q` |
| `limit` | Integer | 1 to 100, default 20 |
| `cursor` | Opaque string | Valid only with identical query predicates, sort, and permissions; may expire |

**Default `status=ACTIVE` must be stated explicitly**: if a client omits `status`, the API must not return `INACTIVE` merely because no status parameter was sent. If an authorized caller wants `INACTIVE`, they must pass the parameter per contract.

### 8.1. Composition Convention and Evaluation Order

The result set can be defined conceptually as:

```text
VisibleProducts  = products caller is authorized to view
TextMatches      = documents matching q (if q is present; otherwise all documents)
AttributeMatches = attribute predicates combined with AND

Candidates = VisibleProducts ∩ TextMatches ∩ AttributeMatches
Ordered    = sort(Candidates, published sort, stable secondary key)
Page       = paginate(Ordered, limit, cursor)
```

This is a **semantic model**; it does not force the backend to physically execute intersections in that exact order. An engine can optimize execution, **provided it never returns a record excluded by a filter** merely because it scored highly in text search.

### 8.2. Separate Endpoints When Purposes Diverge

When needs separate cleanly, you can expose:

```text
GET /v1/products?category=AUDIO&status=ACTIVE
GET /v1/products/search?q=tai%20nghe
```

No HTTP rule mandates **combined** vs. **separate** endpoints. The deciding factors are contract clarity, authorization, caching, pagination, and versioning. If a single `GET /products` supports both, `q` and filter parameters must still keep distinct semantics.

## 9. Validation and HTTP Errors for Invalid Queries

A query string is **untrusted input**, just like a JSON body. The server must validate it even when the URL is syntactically valid.

| Query or Scenario | Appropriate Response Under Example Contract | Reason |
| --- | --- | --- |
| `q=` or whitespace-only `q` | `400 INVALID_QUERY` | Full-text query fails minimum length |
| `q` over 100 code points | `400 INVALID_QUERY` | Cost and length limit |
| `minPrice=abc` | `400 INVALID_FILTER` | Cannot parse as integer |
| `minPrice=1500000&maxPrice=300000` | `400 INVALID_FILTER_COMBINATION` | Inverted price range |
| `category=UNKNOWN` | `400 INVALID_FILTER` | Invalid enum value |
| `sort=relevance` without `q` | `400 INVALID_SORT` | No relevance criterion |
| `limit=0` or `limit=1000` | `400 INVALID_PAGINATION` | Outside range 1–100 |
| Invalid/expired/mismatched `cursor` | `400 INVALID_CURSOR` in example | Token cannot be applied to a different query |
| No products match conditions | `200 OK` with `data: []` | Valid query with empty result set |
| Unauthorized to read catalog | `403` or appropriate policy | Authorization error, not keyword error |
| Exceeds API rate limit | `429 Too Many Requests` | Load throttling; may include `Retry-After` |
| Search backend temporarily down | `503 Service Unavailable` | Must not masquerade as empty results |

Example error on **query parameters** (not a JSON body):

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "INVALID_FILTER_COMBINATION",
    "message": "Invalid price range",
    "violations": [
      {
        "location": "query",
        "name": "minPrice",
        "code": "GREATER_THAN_MAX_PRICE"
      },
      {
        "location": "query",
        "name": "maxPrice",
        "code": "LESS_THAN_MIN_PRICE"
      }
    ]
  }
}
```

This error format is an **illustrative API convention**, not a mandatory HTTP structure. When reporting multi-parameter errors, either return a single relational code or two violations as above; stay consistent. Clients should inspect `code` and `location/name`, not parse the `message` prose.

### 9.1. An Empty Query Result Is Not a Missing URI

`GET /v1/products?category=AUDIO&maxPrice=100` may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [],
  "page": {
    "limit": 20,
    "hasMore": false,
    "nextCursor": null
  }
}
```

`404 Not Found` generally fits an **individually identified resource** that does not exist, such as `GET /v1/products/P-999`. Never return `404` merely because a collection has **0 results**, unless the API documents a special model stating otherwise.

Nor is `206 Partial Content` the **default code** for page 1 of 20 in a collection. `206` belongs to HTTP Range semantics; normal `limit`/`cursor` pagination still uses `200 OK`.

## 10. Performance: Full-Text Search and Filters Have Different Costs

### 10.1. Why `LIKE '%...%'` Does Not Equal Full-Text Search

A SQL query such as:

```sql
SELECT *
FROM products
WHERE name LIKE :pattern;
-- pattern safely constructed and escaped from input, e.g., "%tai nghe%"
```

mainly performs substring checks using database collation rules. It **does not automatically** provide tokenization, multi-field phrase matching, ranking, synonyms, or Vietnamese text handling like a full-text system. A small system might use `LIKE` for simple search behavior, yet **the contract must accurately name its capability** rather than promising "full-text" beyond what is built.

For filters, indexes on `category`, `status`, `priceAmount`, or composite keys can optimize queries. For full-text search, an inverted index and analysis/ranking pipeline fit better. When combined, the engine may push filters down into candidate selection or filter post-match; measure on real data.

### 10.2. Server-Side Pipeline Pseudocode

```text
function listProducts(query, caller):
    parsed = validateQuery(query)
    # Never use query.sort directly as a column name or arbitrary expression.
    sortSpec = allowedSorts[parsed.sort]

    authScope = accessPolicy.allowedProducts(caller)
    filters = buildTypedFilters(
        category=parsed.categories,
        status=parsed.status,
        minPrice=parsed.minPrice,
        maxPrice=parsed.maxPrice,
        sku=parsed.sku
    )

    if parsed.q exists:
        textQuery = analyzeAsText(parsed.q, configuredFields=["name", "description"])
        candidates = fullTextIndex.match(textQuery)
    else:
        candidates = allProductCandidates()

    candidates = intersect(candidates, authScope, filters)
    page = orderAndPaginate(candidates, sortSpec, parsed.limit, parsed.cursor)
    return projectPublicFields(page)
```

This is **contract and responsibility pseudocode**, not runnable code. In implementation:

- Filters must use parameterized queries or safe query builders—**never concatenate raw input into SQL**.
- Query parsing must bound complexity; do not grant raw regex or search-engine DSL access unless intentionally supported and bounded.
- Enforce permissions on every candidate, even when a separate search index returns IDs back to the database.
- Filters and public projections must reflect contract semantics, units, and policies.
- Cursors must bind to sort/query/permissions and enforce consistency controls.

### 10.3. Freshness and Divergence Between Index and Source of Truth

A newly created product may already exist in the database yet not appear in the **search index** due to asynchronous indexing. Then:

```text
GET /v1/products/P-108              -> may return the new product
GET /v1/products?q=tai%20nghe      -> may not yet return P-108
```

This is an **index visibility lag** issue, not `GET` itself being unreliable. The API must document data freshness if consumers rely on results for critical decisions. Querying the primary store directly can be more consistent in some cases, whereas a separate engine handles text search better at the cost of lag.

If a product is deleted or access is revoked, **never let a lagging search index continue exposing unauthorized resources**. Re-check permissions and current status at data-retrieval time rather than treating "already indexed" as proof of access.

## 11. Security and Privacy When Designing Search

### 11.1. Filters Must Be Bounded by Identity and Authorization

Suppose a partner may only view products belonging to their tenant. Both `q` and filters must run **within the authorized resource set**. Never let `q=secret-product-name`, `totalCount`, or facets leak another tenant's products, even when the response body omits item details.

A client-supplied filter like `tenantId=OTHER` **never proves authorization**. The server must derive or verify the tenant from trusted identity and enforce resource-level checks. Hard-to-guess IDs are only defense-in-depth, never a substitute for object-level authorization.

### 11.2. Query Input and Injection Risks

Never splice `q` into a SQL string, regex, Lucene query DSL, or shell expression under full client control. Quotes, `*`, slashes, `OR` operators, or special characters can carry unintended meaning when parsed by an engine. Two models exist:

- **Simple text mode:** `q` is a search string; the server escapes/parses under a fixed grammar.
- **Advanced query mode:** the API **publishes a controlled syntax**, and its parser caps operators, depth, wildcards, fuzziness, and cost.

If advanced syntax is unsupported, never enable it accidentally by forwarding raw input to the engine. Allowlist fields, operators, and sorts; cap length and predicate counts; defend against denial-of-service from overly broad or costly queries.

### 11.3. Search Terms Can Be Sensitive Even Over HTTPS

Query strings appear in browser histories, analytics, reverse-proxy logs, and monitoring tools. **HTTPS protects URL paths and queries over the TLS hop**, yet TLS-terminating components can still read them. Never put tokens or sensitive PII into `q` when safer options exist; enforce logging, retention, redaction, and link-sharing policies.

Highlighted snippets can contain user-supplied content. When rendering in HTML, clients must escape/encode for context—**never render untrusted HTML directly** from an index or description field. The API must also guard response bodies and metadata per access rules.

### 11.4. Rate Limiting and Cost Control

Very short text queries or overly broad filters can match huge sets and strain resources. Policies like minimum 2 code points for `q`, `limit <= 100`, category caps, and query complexity limits control load. Return `429` (optionally with `Retry-After`) when rate-limited, and `503` when the search backend is temporarily unavailable.

Never mask `503` as `200 {"data": []}`, which misleads clients into concluding **no products match**—a false outcome that can disrupt business workflows.

## 12. Monitoring and Testing the Search/Filter Contract

### 12.1. Useful Metrics

| Metric / Observation | Why It Matters |
| --- | --- |
| Share of queries with `q`, filter-only, or both | Measures demand and guides optimization |
| Breakdown latency: parse, search, filter, paginate | Pinpoints bottlenecks beyond total latency |
| Zero-result query rate | Detects vocabulary mismatch, overly strict filters, or data issues |
| Index freshness lag | Ensures new/updated products appear within SLA |
| `400` rate by parameter/rule | Reveals SDK/client misunderstandings of the contract |
| `429`, `503`, and retry rates | Monitors overload and protection mechanisms |
| Invalid/expired cursor rate | Detects clients mutating predicates mid-pagination |
| Page size and sort distributions | Measures filter cost and consumer patterns |

Never put **raw `q` values** or URIs with personal data as metric labels, which causes high cardinality and leaks PII. Structured logs should store request IDs, query-pattern categories, processing duration, error codes, and appropriately bounded metadata.

### 12.2. Test Matrix

| Code | Query | Expectation |
| --- | --- | --- |
| Q01 | No `q`, no filters | Returns only caller's authorized default set in default sort |
| Q02 | `q=tai%20nghe` | Matches per published full-text rules; ordered by relevance |
| Q03 | `q=Tai%20Nghe` | Follows published case-sensitivity policy |
| Q04 | `q=dien%20thoai` | Follows published Vietnamese diacritic policy; no unverified assumptions |
| Q05 | `q=` | `400 INVALID_QUERY` per example contract |
| Q06 | Whitespace-only `q` | `400`, never returns entire catalog |
| F01 | `category=AUDIO&status=ACTIVE` | Returns only products satisfying both conditions |
| F02 | `minPrice=300000&maxPrice=1500000` | Prices of 300,000 and 1,500,000 **are included** |
| F03 | `minPrice=1500000&maxPrice=300000` | `400 INVALID_FILTER_COMBINATION` |
| F04 | `minPrice=abc` | `400 INVALID_FILTER` |
| F05 | `category=AUDIO&category=GAMING` | OR within `category` per contract |
| F06 | `sku=SKU-1024` | Exact SKU match; not full-text |
| C01 | `q=tai%20nghe&category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000` | Only `P-100` and `P-107` on sample data assuming all-token matching |
| C02 | `q=tai%20nghe&category=GAMING` | May return `P-103`, never AUDIO products |
| C03 | `q=bluetooth&category=AUDIO` | Enforces both text and filter; never leaks a GAMING item due to high score |
| S01 | `sort=relevance` without `q` | `400 INVALID_SORT` |
| S02 | `sort=price_asc` with tied prices | Secondary order `id ASC`, independent of DB row order |
| P01 | `limit=1` with remaining items | Has `nextCursor`, `hasMore=true` |
| P02 | Last page | `nextCursor=null`, `hasMore=false` |
| P03 | Tampered cursor or used with different filters | `400 INVALID_CURSOR` per contract |
| P04 | Product updated between two pages | Matches committed snapshot/best-effort behavior |
| E01 | Valid query with zero matches | `200` and `data: []` |
| E02 | Search backend unavailable | Structured operational error, never returns "no results" |
| A01 | Caller unauthorized for product | Never leaks record, count, facets, or highlights outside permissions |
| A02 | Query containing engine syntax or injection payload | Not executed as arbitrary expression; validated and safely handled |

### 12.3. Avoid Over-Constraining Relevance Tests

For full-text search, do not write a test asserting "`P-100` **always** ranks #1" unless the contract promises a fixed ranking formula. Instead:

- Assert a set of **required matches appears** per published matching rules.
- Assert **filters are always respected**, regardless of a document's high relevance.
- Assert exact order when the client requests `sort=price_asc`.
- When product commitments cover ranking quality, maintain a separate relevance-evaluation query set with controlled thresholds and corpora.

For sensitive data, also test permissions and consistency before/after products are hidden or change tenants—do not test only public items.

## 13. Practical Scenario: Designing a Shipment Lookup API

A logistics system has `shipments` resources with `trackingCode`, `recipientName`, `status`, `carrierId`, `createdAt`, and `deliveryCity`. Partners need to:

1. Fuzzy-search recipient name: "Nguyen An".
2. Fetch the **exact** parcel with `trackingCode = SHP-9027`.
3. List parcels with `status = IN_TRANSIT` created on 2026-11-27 UTC.
4. Combine recipient-name search with `carrierId` and `deliveryCity`.
5. Page through results without exposing another partner's shipments.

Design the query parameters, matching rules, sorting, and pagination. One illustrative approach:

```text
GET /v1/shipments?q=Nguyen%20An
GET /v1/shipments?trackingCode=SHP-9027
GET /v1/shipments?status=IN_TRANSIT&createdFrom=2026-11-27T00:00:00Z&createdTo=2026-11-28T00:00:00Z
GET /v1/shipments?q=Nguyen%20An&carrierId=CAR-17&deliveryCity=HCM
```

For date filtering, define a **half-open** interval `[createdFrom, createdTo)`, inclusive of start and **exclusive** of end. This avoids the "`23:59:59.999...`" bug when timestamps vary in precision. Notice this exercise's half-open rule **differs from the closed price range** in the product contract—which is exactly why every filter must be explicitly documented.

**Self-check questions:**

1. Why should `trackingCode` use exact matching instead of defaulting to full-text search?
2. If Vietnamese diacritic folding is disabled, must searching `Nguyen An` match `Nguyễn An`?
3. If a parcel has status `DELIVERED`, may it appear in an `IN_TRANSIT` filter because its recipient name is highly relevant?
4. When the search index lags by 30 seconds, what difference might a client observe between `GET /shipments/{id}` and `q` right after creating a shipment?
5. If a partner sends a `carrierId` belonging to another tenant, can that parameter bypass authorization?
6. If page 1 has 20 items and several shipments change status before page 2 is fetched, does a cursor **automatically guarantee** zero skipped items?

Hints: exact identifiers and filters enforce hard predicates; full-text handles prose fields; authorization must be enforced on both results and metadata; cross-page consistency depends on actual snapshot/cursor guarantees, not the `GET` method name.

## 14. Search and Filter Contract Design Checklist

1. **Separate intent:** `q` performs full-text search; attributes like `status`, `category`, and `sku` use typed filters with clear operators.
2. **State text scope:** which fields are searched, how Vietnamese/case/diacritics are normalized, and whether phrase/fuzzy/synonyms apply.
3. **State combination logic:** OR or AND within a field, how distinct fields combine, and what default values apply.
4. **Keep units and bounds explicit:** VND currency, timezones, closed vs. half-open ranges, and null/missing rules.
5. **Contractual sorting:** default sort, allowed sorts, relevance behavior, and tie-breaking secondary keys.
6. **Safe pagination:** max limit, opaque cursors bound to query/permissions, TTL, and consistency guarantees.
7. **Semantic responses:** `data`, page metadata, `200` on empty results; `totalCount`/facets (if included) explain accuracy.
8. **Consistent validation:** empty keywords, invalid enums, inverted ranges, invalid sorts, and invalid cursors.
9. **Protect data:** resource-level authorization, no leaks via counts/facets, no arbitrary search-engine DSL exposure, proper logging/redaction.
10. **Operational considerations:** index freshness, latency, quotas, safe retries, ranking/analyzer changes, and client compatibility.
11. **Combined tests:** full-text alone, filters alone, both together, next pages, mutating data, and unauthorized cases.

## Summary

**Full-text search** answers "which documents are relevant to what I typed?" via text analysis, matching sets, and typically **relevance ranking**. **Attribute filtering** answers "which records satisfy defined predicates over typed fields?" via exact comparisons, value sets, and bounded ranges. They **do not replace each other**: search does not guarantee exact matches, while strict filters do not provide flexible text discovery.

In an integration API, both can be combined as the **intersection of text matches, attribute filters, and authorized access**, followed by contractual sorting and pagination. Good design also specifies **linguistic normalization, query limits, sorting, cursors, data freshness, error codes, security, and compatibility**. When those boundaries are clear, consumers retrieve the right data and traverse collections reliably without coupling to internal search engines or storage schemas.
