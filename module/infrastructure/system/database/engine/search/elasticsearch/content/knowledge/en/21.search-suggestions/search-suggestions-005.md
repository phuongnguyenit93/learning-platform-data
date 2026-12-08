# Search-as-you-type Field and `bool_prefix` Queries

## 1. The Search-While-Typing Suggestion Problem

In a store search box, a user may type incrementally: `wire`, `wireless`, `wireless key`, and then `wireless keyb`. On each keystroke, the system needs to find matching products without forcing the user to finish typing the entire phrase.

Good results typically share these traits:

- Words already typed are found in the title or content.
- The last fragment the user is typing is treated as a word prefix.
- Results where words appear adjacent or in order rank higher when appropriate.
- Search can span multiple fields, such as `title` and `description`.
- Response time is low enough for the UI to update smoothly.

Elasticsearch provides the **`search_as_you_type`** field type and the **`bool_prefix`** query type to address this class of needs. The field builds subfields for prefix and adjacent-token matching. The `multi_match` query with `type: bool_prefix` runs prefix-aware logic across those fields and combines scores for ranking.

This lesson belongs to the **Search Suggestions** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module teaches how to index, perform full-text search, and analyze documents—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard management, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how `search_as_you_type` creates the root field and subfields.
2. Distinguish `_2gram`, `_3gram`, and `_index_prefix`.
3. Use `multi_match` with `bool_prefix` for searching while typing.
4. Understand why the last token is treated as a prefix.
5. Tune `operator`, `minimum_should_match`, and field boosts.
6. Distinguish order-independent search from phrase-ordered search.
7. Inspect analyzers, mappings, relevance, and index cost.
8. Choose among `search_as_you_type`, edge n-gram, and the completion suggester.
9. Integrate with the REST API, Java API Client, and Spring services.

## 2. Two Components Working Together

### 2.1. `search_as_you_type` Field

Declare a field:

```json
{
  "title": {
    "type": "search_as_you_type"
  }
}
```

Elasticsearch automatically creates several subfields:

| Field | Role |
|---|---|
| `title` | Root `text` field storing analyzed tokens |
| `title._2gram` | Shingle field containing two-token adjacent sequences |
| `title._3gram` | Shingle field containing three-token adjacent sequences |
| `title._index_prefix` | Internal field storing token prefixes from the largest shingle field |

By default, `max_shingle_size` is 3, producing `_2gram` and `_3gram` subfields. You can configure the maximum shingle size to fit your data; increasing it can enlarge the index.

You do not need to declare each subfield manually in the mapping. They are generated automatically from the `search_as_you_type` field.

### 2.2. `bool_prefix` Query

`match_bool_prefix` analyzes the search string into tokens. Tokens before the last token are used as term queries; the last token is used as a prefix query.

For example, the user types:

```text
wireless key
```

The query semantics roughly correspond to:

```text
wireless AND key*
```

Here `key*` represents a prefix starting with `key`. The actual structure is a Boolean query constructed from the analyzer and parameters such as `operator`.

`multi_match` with `type: bool_prefix` executes this query type across multiple fields. When used with `search_as_you_type`, the field list typically includes the root field and the shingle subfields:

```json
{
  "multi_match": {
    "query": "wireless key",
    "type": "bool_prefix",
    "fields": [
      "title",
      "title._2gram",
      "title._3gram"
    ]
  }
}
```

The root field matches individual terms in the text; shingle subfields add signals for adjacent-word sequences. Results containing the phrase in order can rank higher than results whose terms appear far apart.

### 2.3. Role of `_index_prefix`

`_index_prefix` is a subfield generated automatically from the largest shingle field. It indexes token prefixes to support faster prefix query execution in optimized cases, especially phrase-prefix matching on the root field.

In the standard `multi_match` `bool_prefix` pattern, the `fields` list typically contains the root field, `_2gram`, and `_3gram`. You do not need to manually add `_index_prefix` to the list just because it appears in the mapping.

## 3. Creating an Index and Practical Mapping

We build a catalog index with `title`, `category`, `brand`, and `description`. Users can search by product name while typing.

### Step 1 — Create Mapping

```http
PUT /catalog-suggest-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "title": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price": { "type": "long" },
      "available": { "type": "boolean" }
    }
  }
}
```

`number_of_replicas: 0` is solely for a single-node lab. Production requires replica settings aligned with availability needs.

`title` is the dedicated search-as-you-type field. `description` uses a standard `text` analyzer in this example; if prefix search inside `description` is desired, declare a dedicated field with the same strategy after measuring index cost.

### Step 2 — Inspect the Generated Mapping

```http
GET /catalog-suggest-lab/_mapping
```

Verify the returned mapping contains `title`, `title._2gram`, `title._3gram`, and `title._index_prefix`. These subfields are auto-generated by Elasticsearch. Do not manually create fields colliding with these subfield names.

### Step 3 — Load Sample Data

```http
POST /catalog-suggest-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-001"}}
{"product_id":"p-001","tenant_id":"tenant-a","title":"Logitech wireless keyboard","description":"Compact wireless keyboard for office work","category":"keyboard","brand":"Logitech","price":1290000,"available":true}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","tenant_id":"tenant-a","title":"Keychron mechanical keyboard","description":"Mechanical keyboard with hot swap switches","category":"keyboard","brand":"Keychron","price":2890000,"available":true}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","tenant_id":"tenant-a","title":"Wireless gaming mouse","description":"Wireless mouse with optical sensor","category":"mouse","brand":"Generic","price":890000,"available":true}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","tenant_id":"tenant-a","title":"Dell ultrawide monitor","description":"Wide display for design and productivity","category":"monitor","brand":"Dell","price":7990000,"available":true}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","tenant_id":"tenant-a","title":"Wireless keyboard compact","description":"Portable keyboard for travel","category":"keyboard","brand":"Generic","price":990000,"available":false}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","tenant_id":"tenant-b","title":"Logitech wireless keyboard","description":"Wireless keyboard for another tenant","category":"keyboard","brand":"Logitech","price":1190000,"available":true}
{"index":{"_id":"p-007"}}
{"product_id":"p-007","tenant_id":"tenant-a","title":"Wireless mechanical keyboard","description":"Mechanical keyboard with wireless connectivity","category":"keyboard","brand":"Generic","price":2190000,"available":true}
```

The Bulk body uses NDJSON, not a JSON array. Each action and source sits on its own line; real requests require a trailing newline. Inspect `errors` and each item under `items`. `refresh=wait_for` makes documents searchable right after loading lab data.

## 4. First `bool_prefix` Query

The user types `wireless key`. Run:

```http
GET /catalog-suggest-lab/_search
{
  "size": 10,
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

Elasticsearch finds documents that match the entered terms and the prefix of the last token. With the lab dataset, titles such as `Logitech wireless keyboard` and `Wireless keyboard compact` are strong candidates.

Do not assume a fixed result order in examples. `_score` depends on term statistics, field length, shingle matches, analyzers, and indexed data.

### 4.1. Why Query Multiple Fields?

- Root field `title` preserves matching on analyzed terms.
- `title._2gram` provides signals for two-token adjacent sequences.
- `title._3gram` provides signals for three-token adjacent sequences.

These fields are not three identical copies. Shingle fields supply token-adjacency information so scoring can prioritize results matching the phrase the user is typing.

### 4.2. Prefix Applies to the Last Token

For the query `wireless key`, `wireless` is a term query and `key` is a prefix query. For `wire keyb`, `wire` is a term query and `keyb` is a prefix query.

Hence, `bool_prefix` suits inputs where the final token is still being typed. If every token needs prefix matching, choose another strategy; do not assume `bool_prefix` turns every token into a prefix.

## 5. `match_bool_prefix` and `multi_match` `bool_prefix`

These two queries are related but serve different scopes.

### 5.1. `match_bool_prefix` on a Single Field

When searching within a single field:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "match_bool_prefix": {
      "title": {
        "query": "wireless key"
      }
    }
  }
}
```

This query analyzes the input with the field's search analyzer and constructs a Boolean query with a prefix on the last token.

### 5.2. `multi_match` with `type: bool_prefix`

When combining the root field and shingle subfields:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

This is the standard pattern with `search_as_you_type`. Each field is queried using bool-prefix logic, and scores across fields are combined for ranking.

### 5.3. Choosing the Right Query

| Need | Suitable query |
|---|---|
| Prefix-aware on a single field | `match_bool_prefix` |
| Prefix-aware across root and shingle subfields | `multi_match` with `type: bool_prefix` |
| Ordered phrase with last token as prefix | `match_phrase_prefix` |
| Full-word search without prefix matching | Standard `match` or `multi_match` |
| Suggestions from a prepared phrase list with weights/contexts | Completion suggester |

## 6. `operator` and `minimum_should_match`

`bool_prefix` builds a Boolean query from the analyzed tokens. You must decide whether tokens before the last token are required to co-occur.

### 6.1. Default Operator `OR`

If unspecified, the default operator is `OR`. On multi-token inputs, a document may match only a subset of terms per Boolean semantics. This widens recall, but can produce overly noisy suggestions once the user types several words.

### 6.2. Using Operator `AND`

If all tokens must match, set:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "operator": "and",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

In this case, all terms preceding the last token must match, and the last token's prefix must also match per the query logic.

### 6.3. Using `minimum_should_match`

`minimum_should_match` lets you set a percentage or count of clauses that must match in the Boolean query. Example:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless mechanical key",
      "type": "bool_prefix",
      "operator": "or",
      "minimum_should_match": "2",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

The value `"2"` is illustrative. Choose thresholds based on token count, UX, and real data. When querying multiple fields, verify results to ensure the threshold matches product intent; do not pick a threshold from a single short query.

## 7. Boosting Shingle Fields to Prioritize Adjacent Phrases

A common goal is prioritizing results whose words sit close together in the exact order typed by the user.

You can boost fields selectively:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title^3",
        "title._2gram^2",
        "title._3gram"
      ]
    }
  }
}
```

The root field still contributes to score; `_2gram` can be boosted so adjacent word pairs carry higher weight; `_3gram` adds signal for longer phrases. Factors like 3 and 2 are starting points for experimentation, not universal defaults for every index.

### 7.1. Boosts Do Not Replace Query Semantics

Boosting only alters the scores of documents that already match. It does not turn an `OR` query into `AND`, does not change how the final token is matched, and does not guarantee a specific document always ranks first.

If every token must appear, configure `operator`/`minimum_should_match` first, then tune boosts.

### 7.2. Using Explain to Inspect Contributions

When results look off, invoke the Explain API on a document:

```http
GET /catalog-suggest-lab/_explain/p-001
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title^3",
        "title._2gram^2",
        "title._3gram"
      ]
    }
  }
}
```

Read the explanation branches to see which fields contributed to the score. Score is a relative ranking signal within the query/index context, not a probability of correctness.

## 8. `bool_prefix` Is Not `phrase_prefix`

The two query types have distinct semantics.

### 8.1. `bool_prefix` Allows Out-of-Order Terms

For query `wireless key`, `bool_prefix` can match documents containing the required terms in different positions. Shingle fields boost adjacent phrases, but `bool_prefix` itself does not enforce strict phrase ordering.

| Title | Meaning |
|---|---|
| `Wireless keyboard compact` | Terms in order |
| `Keyboard for wireless setup` | Terms present in different order |
| `Wireless mouse` | Partial term match only |

Actual results depend on `operator`, analyzer, and score.

### 8.2. `phrase_prefix` Enforces Order

If words must appear in exact order, use `match_phrase_prefix`:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "wireless key",
        "max_expansions": 50
      }
    }
  }
}
```

This query matches an ordered phrase while allowing the last token to be a prefix. `max_expansions` caps the number of term expansions for the trailing prefix; raising it increases cost.

### 8.3. Choosing Based on Experience

- Use `bool_prefix` when users may type words in flexible order.
- Use `phrase_prefix` when word order matters, such as proper names or title phrases.
- You can combine both branches in a `bool` query, boosting `phrase_prefix` higher while keeping `bool_prefix` as a broader fallback branch.

## 9. Analyzers and Tokenization

`search_as_you_type` depends on analyzers at both index time and search time. If an analyzer transforms words unfavorably, the trailing prefix may fail to match as expected.

### 9.1. Inspecting Tokens with `_analyze`

Inspect the root field:

```http
POST /catalog-suggest-lab/_analyze
{
  "field": "title",
  "text": "Wireless Mechanical Keyboard"
}
```

Inspect the shingle subfields:

```http
POST /catalog-suggest-lab/_analyze
{
  "field": "title._2gram",
  "text": "Wireless Mechanical Keyboard"
}
```

And:

```http
POST /catalog-suggest-lab/_analyze
{
  "field": "title._3gram",
  "text": "Wireless Mechanical Keyboard"
}
```

Examine the output tokens and token positions. The shingle filter emits joined tokens from consecutive tokens; input tokens are still processed by the field's analyzer.

### 9.2. Search Analyzer

Mappings can configure both `analyzer` and `search_analyzer`. The search analyzer must emit tokens compatible with indexed tokens.

Before adding stemming, synonyms, or stop-word filters:

- Inspect tokens of indexed content.
- Inspect tokens of queries being typed.
- Check whether short words or the trailing token get stripped.
- Check whether synonym graphs alter phrase/prefix structure.

Autocomplete requires careful handling of stop words. If an analyzer drops the last token, the query may lose the prefix the user expects.

### 9.3. Vietnamese Language Considerations

For Vietnamese data, test analyzers suited to Vietnamese word boundaries and diacritics. Do not assume one whitespace-delimited token always equals one word. You can use an appropriate analyzer or a dedicated autocomplete field normalized for search requirements.

Keep a separate `search_as_you_type` field if the analyzer strategy for suggestions differs from the primary full-text field. Test accented and unaccented queries and normalization behavior before choosing `asciifolding` or custom filters.

## 10. `search_as_you_type` vs. Other Autocomplete Strategies

Not every suggestion system should use the same technique.

| Strategy | How it works | Suitable when | Trade-offs |
|---|---|---|---|
| `search_as_you_type` | Root text + shingle fields + prefix subfield | Multi-word search with trailing-token prefix and content relevance | Increases index size and queried fields |
| Edge n-gram | Indexes multiple prefixes of each token via analyzer | Need precise control over prefix length, analyzer, or custom token rules | Increases term count; must design min/max gram and search analyzer |
| Completion suggester | Uses dedicated completion structure to return suggested phrases | Suggesting prepared names/phrases with low latency and weights/contexts | Must manage suggestion inputs; does not replace general full-text search |
| Prefix query on `keyword` | Prefix search on a single `keyword` value | Codes, SKUs, or short names with simple prefix semantics | Poor fit for multi-token text; watch performance |
| Wildcard query | Pattern matching with wildcards | Special pattern matching, specific search needs | Leading `*` wildcards are expensive; not a default autocomplete choice |

### 10.1. When to Choose `search_as_you_type`?

Choose it when data consists of titles/names or short multi-word text, users type keywords incrementally with an incomplete final token, full-text relevance needs to be combined with prefix matching, and you want Elasticsearch to auto-generate the shingle/prefix subfields.

### 10.2. When to Choose Completion Suggester?

The Completion suggester suits curated suggestion lists—such as popular product names, place names, or editorial search phrases. It supports weights and contexts, though suggestion data must be ingested and updated under its own model.

If the goal is finding arbitrary documents in a catalog by content, `search_as_you_type` is usually more natural.

### 10.3. When to Use Edge N-gram?

Use edge n-gram when you need exact control over prefix lengths, tokenization, or custom autocomplete policies. You must design an index analyzer that emits n-grams and a search analyzer that analyzes normal tokens without n-grams; using the same n-gram analyzer on both sides causes unwanted query expansion.

## 11. Designing an API for the Search Box

A suggestion endpoint might accept:

```http
GET /api/catalog/suggest?q=wireless%20key&limit=8
```

The backend performs:

1. Normalize and validate the query.
2. Extract tenant/authorization scope from the security context.
3. Enforce minimum query length and size caps.
4. Execute `multi_match` `bool_prefix`.
5. Apply availability/category filters if required by the product.
6. Return a lean list containing `id`, `title`, `category`, `brand`, and navigation URL.

Example REST request:

```http
GET /catalog-suggest-lab/_search
{
  "size": 8,
  "_source": [
    "product_id",
    "title",
    "category",
    "brand",
    "price"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless key",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "available": true } }
      ]
    }
  }
}
```

Tenant filters must be enforced on the server from the authenticated identity. Never let users pass an arbitrary tenant to access another tenant's data.

### 11.1. Limiting Results

Autocomplete usually needs only a handful of top results:

- Set search `size` small, e.g., 5–10.
- Return only display fields via `_source`.
- Avoid returning full descriptions or large payloads if the dropdown shows only titles.
- You may add a stable tie-breaker like `product_id` when sorting appropriately; be careful because sorting by a field can override relevance order.

### 11.2. Minimum Query Length

Single-character queries can match too many documents and generate heavy load. Applications may enforce a minimum of 2 or 3 characters depending on language, data, and UX. This is a product decision; measure rather than treating one threshold as universal.

## 12. Debounce, Cancellation, and Request Races

If the frontend fires a request on every keystroke, a user typing 10 characters triggers a burst of consecutive requests. This adds load and allows responses to arrive out of order.

A proper flow:

```text
User types character
        |
        v
   Update input
        |
        v
  Short debounce
        |
        v
 Send new request
        |
        v
 Receive response
        |
        v
Is request still latest?
     /       \
   Yes        No
   |           |
   v           v
Render list  Discard stale response
```

The frontend should debounce input briefly per UX, cancel prior in-flight requests if supported by the client/network stack, attach a request sequence ID to discard late stale responses, clear the dropdown when the input is empty, handle loading/empty/error states, and support keyboard navigation with ARIA semantics.

## 13. Optimizing Relevance and Suggestion Quality

`search_as_you_type` produces results, but whether their order satisfies users must be evaluated.

### 13.1. Field Boosts

If `title` matters more than `description`, boost `title`. With `search_as_you_type`, prioritize root and shingle fields according to your goals:

```json
{
  "multi_match": {
    "query": "wireless key",
    "type": "bool_prefix",
    "fields": [
      "title^4",
      "title._2gram^3",
      "title._3gram^2"
    ]
  }
}
```

These values are illustrative. Tune using real query datasets rather than guesswork.

### 13.2. Adding an Exact Phrase Boost

You can add a `phrase_prefix` branch to prioritize results in exact order:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "multi_match": {
            "query": "wireless key",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ]
          }
        },
        {
          "match_phrase_prefix": {
            "title": {
              "query": "wireless key",
              "boost": 3
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

The `bool_prefix` branch broadens matching; `phrase_prefix` boosts ordered phrases. Check scores so phrase boosts do not drown out other valid matches.

### 13.3. Using Explain and Query Sets

When ranking looks wrong:

1. Capture the query input and document IDs.
2. Run Explain with the exact query.
3. Inspect tokens with `_analyze`.
4. Verify the mapping and generated subfields.
5. Adjust `operator`, `minimum_should_match`, or boosts.
6. Evaluate on a query set with expected results.

Measure metrics such as `precision@k`, `recall@k`, `MRR`, or `NDCG` when relevance labels exist. Also monitor p50/p95 latency and empty-result rate to balance quality with responsiveness.

## 14. Index Cost and Operational Limits

`search_as_you_type` generates more subfields and terms than a regular `text` field. Adding it to many fields increases index size and indexing cost.

### 14.1. Limit Fields Enabled for Autocomplete

- Apply it only to `title`/`name` or fields that genuinely need search-while-typing.
- Do not blindly convert every `text` field to `search_as_you_type`.
- Consider a dedicated field for `description` only when requirements clearly justify it.
- Choose `max_shingle_size` based on typical query lengths.

### 14.2. Measure the Workload

Measure at least:

- Indexing throughput and refresh duration.
- Index storage before and after adding `search_as_you_type`.
- Search latency p50/p95.
- CPU, heap, and cache behavior.
- Requests per typing session and zero-hit query rate.

### 14.3. Avoid Indiscriminate Prefix/Wildcard Queries

Prefix queries on `keyword` fields can suit codes or single tokens. Leading `*` wildcards can force scanning many terms and make queries expensive. For multi-token inputs where the last token is still being typed, `search_as_you_type` with `bool_prefix` provides a far better structure.

## 15. Java API Client Integration

Example invoking `multi_match` `bool_prefix` with the Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSuggestService {
    private final ElasticsearchClient client;

    public ProductSuggestService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Product> suggest(
            String text,
            String tenantId) throws IOException {

        return client.search(s -> s
            .index("catalog-suggest-lab")
            .size(8)
            .source(src -> src.filter(f -> f
                .includes(
                    "product_id",
                    "title",
                    "category",
                    "brand",
                    "price"
                )
            ))
            .query(q -> q.bool(b -> b
                .must(m -> m.multiMatch(mm -> mm
                    .query(text)
                    .type(TextQueryType.BoolPrefix)
                    .fields(
                        "title^3",
                        "title._2gram^2",
                        "title._3gram"
                    )
                    .operator(Operator.And)
                ))
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value(tenantId)
                ))
                .filter(f -> f.term(t -> t
                    .field("available")
                    .value(true)
                ))
            )),
            Product.class
        );
    }
}
```

This is a typed client example. Enum packages, builders, and source filtering may differ across Java API Client versions; use dependencies compatible with your server. Validate `text` and obtain `tenantId` from the security context before calling the service.

## 16. Spring Data Elasticsearch

In Spring Boot, you can inject `ElasticsearchClient` into a service as shown above, or build queries with `NativeQuery`/`ElasticsearchOperations` abstractions. For `search_as_you_type`, using the Java API Client directly often expresses `multi_match` options, field boosts, and filters most cleanly.

Example service structure:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.stereotype.Service;

@Service
public class CatalogSuggestionService {
    private final ElasticsearchClient client;

    public CatalogSuggestionService(ElasticsearchClient client) {
        this.client = client;
    }

    // Validate input length and normalize the query.
    // Resolve tenant from the authenticated security context.
    // Execute multi_match with type bool_prefix.
    // Map a small set of hits to a suggestion DTO.
}
```

The controller should accept only necessary inputs such as query string and a capped limit. The service owns building the Query DSL, applying tenant filters, setting timeouts, and mapping responses.

## 17. Common Errors and Troubleshooting

| Symptom | Possible cause | Fix |
|---|---|---|
| `_2gram`/`_3gram` subfields missing | Field not mapped as `search_as_you_type` or different `max_shingle_size` | Inspect mapping and `max_shingle_size`. |
| Query matches only part of the words | Default `OR` operator | Try `operator: and` or tune `minimum_should_match`. |
| Last token fails to match as prefix | Analyzer altered or dropped the last token | Inspect `_analyze` with the search analyzer. |
| Reordered words still match | `bool_prefix` does not enforce phrase order | Use `match_phrase_prefix` or boost a phrase branch. |
| Right results, poor order | Suboptimal shingle/root field boosts | Use Explain and tune on a query set. |
| Short prefixes return too many hits | Missing input length check or `size` limit | Enforce minimum query length, small `size`, and debounce. |
| Title matches, description does not | Only `search_as_you_type` `title` was queried | Include appropriate fields or add a dedicated autocomplete field. |
| Index grows sharply after adding field | Shingle and prefix subfields add extra terms | Apply only where needed and measure `max_shingle_size`. |
| `phrase_prefix` returns too many candidates | Trailing prefix expands too broadly | Adjust `max_expansions`, query length, and field scope. |
| Inconsistent Vietnamese accented/unaccented matching | Analyzer lacks suitable normalization | Inspect tokens and test dedicated analyzer/normalization. |
| Stale response overwrites newer suggestions | Asynchronous requests arrive out of order | Use cancellation or request sequence IDs. |
| Another tenant's products leak | Missing mandatory tenant filter | Enforce tenant filter server-side on every request. |
| Slow queries during continuous typing | Sending requests on every keystroke and overly broad queries | Debounce, limit `size`, reduce queried fields, and measure latency. |

## 18. Pre-Release Checklist

**Mapping**

- Do fields requiring autocomplete use `search_as_you_type`?
- Were all subfields created properly?
- Does `max_shingle_size` fit query lengths?
- Are `analyzer`/`index` and `search_analyzer` compatible?

**Query**

- Does `multi_match` with `type: bool_prefix` target root and shingle fields?
- Is the last token handled as a prefix as expected?
- Has `OR` vs. `AND` been decided?
- Is a `phrase_prefix` boost needed?
- Have field boosts been evaluated on a query set?

**API and UX**

- Are query length and result count capped?
- Are debouncing and request-race handling implemented?
- Does the response include only necessary fields?
- Does the dropdown support keyboard navigation and accessibility?
- Are empty/loading/error states handled clearly?

**Operations and Security**

- Is the tenant filter enforced by the server?
- Have index size and indexing throughput been measured?
- Have p50/p95 search latencies been measured?
- Are short queries and field scopes bounded?
- Are logs/metrics tracking zero-results and errors?

## 19. Practice Exercises and Self-Check Questions

### Exercise 1 — `search_as_you_type` Mapping

In `catalog-suggest-lab`:

1. Create a `title` field of type `search_as_you_type`.
2. Inspect the mapping and confirm generated subfields.
3. Load sample data.
4. Run `_analyze` on root, `_2gram`, and `_3gram`.
5. Record the differences between root tokens and shingle tokens.

### Exercise 2 — `bool_prefix` Query

Test sequentially: `wire`, `wireless`, `wireless key`, `wireless keyb`, and `key wireless`.

Compare hits and scores. Explain why the last token is treated as a prefix and why word order affects scoring.

### Exercise 3 — `OR` and `AND`

Run queries with `operator: or` and `operator: and`. Note which documents disappear under `AND`. Pick the semantics matching your catalog's UX.

### Exercise 4 — Boosting Shingles

Try different field boosts for root, `_2gram`, and `_3gram`. Use Explain to determine which field contributes most to each document's score.

### Exercise 5 — `bool_prefix` and `phrase_prefix`

Compare `multi_match` `bool_prefix` with `match_phrase_prefix` across titles containing the same terms in different orders. Choose a query for a product-name dropdown.

### Exercise 6 — Measuring Cost

Compare an index with only a `text` `title` against one with a `search_as_you_type` `title`. Measure storage size, indexing throughput, and p95 search latency on the same dataset.

### Questions

1. Which subfields does `search_as_you_type` create automatically?
2. What information do `_2gram` and `_3gram` store?
3. What purpose does `_index_prefix` serve?
4. How does `match_bool_prefix` handle the last token?
5. How does `multi_match` `bool_prefix` differ from `match_bool_prefix`?
6. Why should both the root field and shingle fields be queried?
7. How does `operator: and` change semantics?
8. How does `bool_prefix` differ from `phrase_prefix`?
9. When should you choose the completion suggester over `search_as_you_type`?
10. Why must analyzers be tested with Vietnamese text?
11. What factors make the index larger?
12. How do you prevent stale responses from overwriting newer suggestions?

## 20. Official References

- [Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): mapping, shingle subfields, and index prefixes.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): `bool_prefix` and multi-field search.
- [Match bool prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-bool-prefix-query): term analysis and trailing prefix behavior.
- [Match phrase prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase-prefix): phrase matching with a trailing prefix token.
- [Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): phrase suggestions using `completion` fields.
- [Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): verifying analyzers and token outputs.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): calling the Search API from Java.

**Takeaway:** `search_as_you_type` creates a root `text` field alongside shingle and prefix subfields to support search-while-typing suggestions. `multi_match` with `type: bool_prefix` matches entered terms and treats the last token as a prefix; root and shingle fields combine to signal relevance. Choose `OR`/`AND` based on UX, use `phrase_prefix` when word order is mandatory, verify analyzers, tune boosts using real data, and cap queried fields and result counts to keep latency low.
