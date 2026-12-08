# Distinguishing Missing Fields, `null`, Empty Arrays, and Empty Strings

**Chapter:** Basic Mappings  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Representing and querying missing or empty data in Elasticsearch; distinguishing original JSON contents from actually indexed values; using `exists`, `null_value`, `term`, and normalizing data prior to ingest. This knowledge underpins mappings, Query DSL, aggregations, and Java/Spring Data Elasticsearch integration.

## 1. Why Do Four Similar-Looking Cases Matter?

In an article search system, data may arrive from web forms, Java APIs, SQL databases, or sync pipelines. Suppose the `tags` field stores topic tags:

~~~json
{ "id": "A", "title": "Elasticsearch", "tags": ["search", "database"] }
~~~

The following documents carry different meanings:

~~~json
{ "id": "B", "title": "Chưa gửi trường tags" }
{ "id": "C", "title": "Đã gửi null", "tags": null }
{ "id": "D", "title": "Danh sách có 0 phần tử", "tags": [] }
{ "id": "E", "title": "Một chuỗi có 0 ký tự", "tags": "" }
~~~

At the application layer, B may mean "the client did not send the field"; C means "sent, yet unknown"; D means "user explicitly selected no tags"; E means "user entered an empty string." Yet when indexed with a standard `keyword` mapping, Elasticsearch **creates no searchable value for B, C, and D**, whereas **E receives an indexed value equal to the empty string**.

Confusing these states easily leads to bugs like these:

- A "has tags" filter returns documents with `tags: ""` while the UI renders a blank box.
- A "missing tags" query lumps together unsent fields, `null`, and empty arrays.
- Aggregating on `tags` produces a bucket keyed `""`, while documents without indexed values are skipped by default.
- A batch import converts `null` into the string `"null"`, skewing calculations and search quality.
- Java/Jackson strips `null` fields from JSON during serialization, making "not sent" and "sent null" indistinguishable at the search data layer.

This lesson aims to clarify **three distinct layers**: *source JSON document*, *mapping configuration*, and *values Elasticsearch indexes for querying*.

## 2. Core Distinction Table

Assume `tags` is declared as `keyword` with default indexing/doc values enabled, and **without** `null_value`, `ignore_above`, or custom ingest processing:

| Submitted JSON | Meaning in Standard `_source` | Has Indexed Value? | `exists` on `tags` | Notes |
|---|---|---|---|---|
| No `tags` key | Key absent | No | Does not match | `exists` cannot tell "forgot to send" from "intentionally omitted" |
| `"tags": null` | Key present, JSON null value | No | Does not match | `null` is not the term `"null"` |
| `"tags": []` | Key present, empty array | No | Does not match | No elements to index |
| `"tags": [null]` | Key present, only null | No | Does not match | Without `null_value`, null elements are skipped |
| `"tags": ""` | Key present, zero-length string | **Yes** | **Matches** | Empty string is a valid keyword value |
| `"tags": " "` | Key present, single space | **Yes** | **Matches** | Distinct from `""` unless custom normalizer changes it |
| `"tags": [""]` | Key present, array with empty string | **Yes** | **Matches** | Non-empty array; contains one `""` element |
| `"tags": [null, "java"]` | Key present, one null and one string | **Yes** | **Matches** | Null is skipped; `"java"` is still indexed |
| `"tags": "java"` | Key present, one string | **Yes** | **Matches** | Standard single keyword value |

**Rule to remember:** The `exists` query asks *"does the field have at least one indexed value?"*, not *"does this key exist in `_source` JSON?"*. Therefore, `must_not exists` normally matches absent fields, `null`, `[]`, and `[null]` when no null replacement is configured.

~~~mermaid
flowchart TD
    A["Receive JSON document"] --> B{"Does _source have key tags?"}
    B -- No --> C["No indexed value for tags"]
    B -- Yes --> D{"What is tags value?"}
    D -- "null / [] / [null]" --> C
    D -- "Empty string, space, or array with string" --> E["Has keyword value"]
    D -- "At least one non-null string" --> E
    C --> F["exists(tags) = false"]
    E --> G["exists(tags) = true"]
~~~

This diagram applies to a basic `keyword` mapping without `null_value` or values skipped by mapping limits. Changing the mapping can alter the outcome.

## 3. `_source` Differs From Searchable Data

Elasticsearch normally stores the original JSON document in `_source` to return on `GET /{index}/_doc/{id}` or in search hits. At the same time, Elasticsearch builds index structures and `doc_values` per mapping to serve search, sorting, and aggregations.

Example:

~~~json
{
  "_id": "C",
  "_source": {
    "title": "Đã gửi null",
    "tags": null
  }
}
~~~

This document exists and can be fetched by ID, yet `exists` on `tags` does not match because there is no indexed value. Conversely:

~~~json
{
  "_id": "E",
  "_source": {
    "title": "Một chuỗi rỗng",
    "tags": ""
  }
}
~~~

In a normal `keyword` mapping, `exists(tags)` matches E, even though the UI might treat `""` as "not entered."

Distinguish:

1. **Field present in JSON:** determined by source key/value, e.g., a Java map or `_source`.
2. **Field declared in mapping:** defines structures Elasticsearch can use for the field; having a mapping does not mean every document has a value.
3. **Document has an indexed value for the field:** determined by `exists` over indexed structures, affected by nulls, mapping rules, and ignore limits.

**Notable exception:** If an index enables *synthetic `_source`*, source data can be reconstructed from storage structures and may not preserve array shapes, order, or certain values identically to the original JSON. When distinguishing `null`/`[]`/`""` accurately is a business requirement, verify the `_source` storage mode on your Elasticsearch version.

## 4. Lab 1 — Creating an Index With Explicit Mapping

In this example, use a dedicated index `mapping-empty-lab`; commands follow Kibana Dev Tools syntax. Execute in a development environment with permissions to create/delete indices. One shard and zero replicas are configured solely for single-node lab execution.

~~~http
PUT /mapping-empty-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "title": { "type": "text" },
      "tags": { "type": "keyword" },
      "status_optional": {
        "type": "keyword",
        "null_value": "__NULL__"
      }
    }
  }
}
~~~

We intentionally use two fields with different handling:

- `tags` is `keyword` **without `null_value`** to distinguish the four basic states.
- `status_optional` is also `keyword`, but with `null_value: "__NULL__"` to observe replacing an explicitly sent JSON `null`.

`dynamic: "strict"` catches typos in field names during the lab. This mapping creates no documents; it only defines how documents will be processed at ingest time.

### 4.1. Ingest Test Data

The documents intentionally represent different states. Use `_bulk` in NDJSON format: each action line is followed by exactly one data line, and the actual payload must end with a newline character.

~~~http
POST /mapping-empty-lab/_bulk
{"index":{"_id":"A"}}
{"title":"Thiếu key tags"}
{"index":{"_id":"B"}}
{"title":"Giá trị null","tags":null,"status_optional":null}
{"index":{"_id":"C"}}
{"title":"Mảng rỗng","tags":[],"status_optional":[]}
{"index":{"_id":"D"}}
{"title":"Chuỗi rỗng","tags":"","status_optional":""}
{"index":{"_id":"E"}}
{"title":"Mảng chỉ có null","tags":[null]}
{"index":{"_id":"F"}}
{"title":"Mảng có null và java","tags":[null,"java"],"status_optional":"active"}
{"index":{"_id":"G"}}
{"title":"Chuỗi thông thường","tags":"java"}
{"index":{"_id":"H"}}
{"title":"Chỉ có dấu cách","tags":" "}
{"index":{"_id":"I"}}
{"title":"Mảng chứa chuỗi rỗng","tags":[""]}
~~~

Check the Bulk API response: an HTTP success status is not enough—inspect `errors` and `items` to confirm all nine documents were written. In HTTP clients outside Dev Tools, the bulk payload Content-Type must be `application/x-ndjson`.

So searches see the newly ingested records:

~~~http
POST /mapping-empty-lab/_refresh
GET /mapping-empty-lab/_count
GET /mapping-empty-lab/_mapping
~~~

Expect `_count` to equal **9** if all items succeeded. Manual refresh is solely for lab reproducibility; in production, avoid refreshing on every write because it degrades throughput.

### 4.2. Inspect Stored JSON

~~~http
GET /mapping-empty-lab/_doc/A
GET /mapping-empty-lab/_doc/B
GET /mapping-empty-lab/_doc/C
GET /mapping-empty-lab/_doc/D
~~~

Observe `_source`:

| ID | Key `_source` Fragment | What to Verify |
|---|---|---|
| A | No `tags` key | Key absent |
| B | `"tags": null` | Key present with JSON null |
| C | `"tags": []` | Key present with empty array |
| D | `"tags": ""` | Key present with empty string |

Under standard `_source` storage, indexing `null` or `[]` does not turn source JSON into `""`, and `null_value` does not modify the original `_source` directly.

## 5. Lab 2 — Which Documents Does `exists` Return?

### 5.1. Query Fields With Indexed Values

~~~http
GET /mapping-empty-lab/_search
{
  "size": 20,
  "_source": ["title", "tags"],
  "query": {
    "exists": {
      "field": "tags"
    }
  }
}
~~~

**Expected `_id` set:** D, F, G, H, I. The query specifies no `sort`, so compare the **set of `_id`s** rather than relying on hit order.

| ID | `tags` in `_source` | `exists(tags)` | Explanation |
|---|---|---|---|
| A | Absent | False | No value |
| B | `null` | False | Null produces no indexed value |
| C | `[]` | False | Array has no elements |
| D | `""` | **True** | Empty string is still a valid keyword |
| E | `[null]` | False | No non-null elements |
| F | `[null, "java"]` | **True** | Has at least one `"java"` value |
| G | `"java"` | **True** | Has a normal value |
| H | `" "` | **True** | Space is not identical to empty string |
| I | `[""]` | **True** | Array containing one empty string |

Why does `exists` on an empty string differ from many application libraries? Because Elasticsearch does not automatically treat `""` as SQL NULL or a missing value. Input normalization rules must be decided at the data or ingest layer if business logic treats `""` as missing.

### 5.2. Find Documents **Without Indexed Values**

~~~http
GET /mapping-empty-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "tags"
          }
        }
      ]
    }
  }
}
~~~

Expected: **A, B, C, E**. This answers "lacks an indexed `tags` value," **not** accurately "the `tags` key is absent from JSON." If you need to separate A, B, C, and E for metrics or decisions, `must_not exists` alone is insufficient.

### 5.3. Find Empty Strings Specifically in a `keyword` Field

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "term": {
      "tags": {
        "value": ""
      }
    }
  }
}
~~~

Expected: **D, I**. `term` on `keyword` matches exact full-string values without trimming whitespace, so H (`" "`) does not match `""`. For `text`, a `term` query is not the right way to search empty strings or full-text; consider the analyzer and query intent.

### 5.4. Distinguishing `[null, "java"]` From `[null]`

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "term": {
      "tags": {
        "value": "java"
      }
    }
  }
}
~~~

Expected: **F, G**. Elasticsearch has no separate `array` type for standard fields; the same `keyword` mapping accepts single or multiple values. Nulls inside an array do not drop other valid elements.

## 6. `null_value`: Substituting Null at Index Time

### 6.1. What Problem Does `null_value` Solve?

By default, `null` creates no searchable value. On field types supporting `null_value`, Elasticsearch can index a **replacement value** when a document sends an explicit `null`.

In the lab index:

~~~json
{
  "status_optional": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

Examine three documents:

~~~json
{ "status_optional": null }
{ "status_optional": [] }
{ "status_optional": "" }
~~~

| Input | Indexed Value of `status_optional` | `exists` | `term "__NULL__"` |
|---|---|---|---|
| `null` | `"__NULL__"` | True | Matches |
| `[]` | None | False | Does not match |
| `""` | `""` | True | Does not match |
| Field omitted | None | False | Does not match |

`null_value` **does not replace empty arrays**: `[]` contains no concrete null value to substitute. For arrays containing null elements, Elasticsearch follows current field and `null_value` rules; test that scenario when designing multi-value data. This table deliberately examines only the concrete inputs shown.

### 6.2. Querying the Sentinel

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "term": {
      "status_optional": {
        "value": "__NULL__"
      }
    }
  }
}
~~~

Expected: **B**, since B sent `"status_optional": null`. C sent `[]` so it does not match; D has `""`; F has `"active"`.

~~~http
GET /mapping-empty-lab/_search
{
  "query": {
    "exists": {
      "field": "status_optional"
    }
  }
}
~~~

Expected: **B, D, F**. On this field, B is considered "having an indexed value" via the `__NULL__` substitute, even though `_source.status_optional` remains JSON null under standard `_source` mode.

### 6.3. Limitations and Risks of `null_value`

- **Supported field types only:** `keyword`, some numeric types, dates, or booleans support `null_value`; do not assume `text`, `object`, `nested`, or `dense_vector` support it.
- **Substitute value must match type:** a `long` field cannot use the string `"__NULL__"` as a numeric value.
- **Collision risk with real values:** if users can input `"__NULL__"`, sentinel queries can no longer distinguish "replaced null" from "real string." Reserve the sentinel and validate source data.
- **Does not alter original `_source`:** searches/aggregations see the sentinel, while applications reading standard `_source` still see `null`.
- **Cannot preserve every absence distinction:** `null_value` does not turn absent keys and `[]` into distinct sentinels automatically.
- **Indexing changes require reprocessing:** adding `null_value` after older documents exist does not backfill them; evaluate mapping updates and versioned reindexing.

Use `null_value` only when you want to **search or analyze explicit nulls as a designated value**. If you need to separate all JSON states finely, a dedicated classification field may fit better.

## 7. When Does `exists` Differ Even Though `_source` Has Data?

The tables above assume a basic `keyword` mapping. In practice, `exists` inspects **indexed values**, so these cases can also keep a field from matching:

| Cause | Example | Impact |
|---|---|---|
| Field unindexed and has no doc values | Mapping has both `"index": false` and `"doc_values": false` on supported type | `_source` holds data yet `exists` does not match |
| Value too long, skipped | `keyword` field with small `ignore_above`; value exceeds limit | Value can stay in `_source` yet is unindexed |
| Malformed value skipped | Numeric/date field with matching `ignore_malformed` config | Document writes successfully while field is skipped |
| Mapping/ingest transformation | Pipeline converts `""` to `null`, drops field, or swaps sentinel | Must inspect data **after** ingest and effective mapping |
| Field absent from queried index/mapping | Querying wrong index or alias | `exists` returns empty even if another index has the field |

### Example `ignore_above`

Create a secondary test index to observe (without changing the previous lab index):

~~~http
PUT /mapping-ignore-lab
{
  "mappings": {
    "properties": {
      "code": {
        "type": "keyword",
        "ignore_above": 4
      }
    }
  }
}

PUT /mapping-ignore-lab/_doc/1?refresh=true
{
  "code": "ABCDE"
}

GET /mapping-ignore-lab/_doc/1

GET /mapping-ignore-lab/_search
{
  "query": {
    "exists": {
      "field": "code"
    }
  }
}
~~~

`code` is five characters long, exceeding `ignore_above: 4`, so in this illustrative mapping it is skipped during indexing even though `_source.code` remains `"ABCDE"`. Hence presence in `_source` does not guarantee `exists` will match.

In some cases, skipped values are recorded in metadata such as `_ignored`; check responses and your Elasticsearch version before building logic around that metadata.

## 8. Empty Strings in `keyword` vs. `text` Have Different Query Semantics

Both field types can accept JSON `""`, yet mapping determines query behavior:

| Characteristic | `keyword` | `text` |
|---|---|---|
| Typical purpose | Exact matching, filtering, sorting, aggregation | Full-text search via analyzer |
| `""` in input | An empty keyword value can be indexed | Analyzer may emit zero search tokens |
| `term` with `""` | Can match literal empty keyword | Not a full-text lookup method; do not expect similar results |
| `exists` | Empty string counts as having an indexed value under standard rules | Follows field's indexed-value semantics and mapping options |
| Search usefulness | Useful when literal empty must be retained | No meaningful keywords to match if analyzer emits 0 tokens |

For example, an analyzer may strip punctuation, stop words, or whitespace-only strings. Then `match` finds no matching tokens, **which does not mean the field was dropped from JSON**. `exists` and `match` answer different questions.

If you need both full-text search and explicit empty-state tracking, consider a **multi-field** or a separate `keyword`/status flag rather than forcing `text` to express every state.

Example multi-field mapping:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
~~~

With this mapping, `match` queries typically target `title`, while literal comparisons use `title.raw` provided values do not exceed `ignore_above`. Vietnamese analyzer configs must be tested with `_analyze` on real data; do not assume converting `""` to `null` improves relevance scoring.

## 9. Aggregations and Empty Data

On the lab's `keyword` field `tags`, we can aggregate:

~~~http
GET /mapping-empty-lab/_search
{
  "size": 0,
  "aggs": {
    "by_tag": {
      "terms": {
        "field": "tags",
        "size": 20
      }
    }
  }
}
~~~

On the dataset above, buckets may include:

| Bucket Key | Contributing Documents |
|---|---|
| `""` | D, I |
| `" "` | H |
| `"java"` | F, G |

Documents A, B, C, and E have no indexed value for `tags`, so they contribute to no bucket on this field. In a `terms` aggregation, multi-value fields can contribute to multiple buckets; this counts documents per term, **not** array element counts across `_source`.

### Using `missing` in Aggregations

~~~http
GET /mapping-empty-lab/_search
{
  "size": 0,
  "aggs": {
    "by_tag": {
      "terms": {
        "field": "tags",
        "size": 20,
        "missing": "__MISSING__"
      }
    }
  }
}
~~~

With `missing`, documents lacking a value for the field are grouped as if they had the specified value **during that aggregation**. On the sample data, the missing bucket includes A, B, C, and E. Aggregation `missing` **does not rewrite the index**, is not mapping `null_value`, and does not prove all four documents are missing for the same reason.

If you need exact counts of *absent key / null / [] / ""*, use a normalized status field populated at ingest or analyze `_source` externally instead of assigning a single generic "missing" label.

## 10. Designing Data Contracts for Java/Spring Data Elasticsearch Integration

The API layer should decide early whether these four states carry **different business meanings**:

| State | Potential Business Meaning | Strategy |
|---|---|---|
| Key not sent | Client omitted/did not update field | Keep distinct from null in partial-update DTOs |
| `null` | Explicitly clear value or "unknown" | Define clear semantics for create and patch |
| `[]` | List explicitly sent and confirmed empty | Keep `[]` in source; add `tag_count=0` if filtering needed |
| `""` | Empty string from form or accepted value | Per business logic: trim & normalize to null/omit, or preserve |

Especially with HTTP PATCH/partial updates: an **absent field** often means "unchanged," whereas **`null`** means "clear value." Do not let serialization silently merge these two states if the API contract distinguishes them.

### 10.1. Distinguishing in Java With Jackson

Conceptual Java snippet using Jackson `JsonNode`, suited for classifying JSON inputs before sending to Elasticsearch:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

enum TagState {
    ABSENT, EXPLICIT_NULL, EMPTY_ARRAY, EMPTY_STRING, PRESENT
}

static TagState classifyTags(JsonNode root) {
    // has() returns false if key is absent; true when key exists with JSON null value.
    if (!root.has("tags")) {
        return TagState.ABSENT;
    }

    JsonNode value = root.get("tags");
    if (value.isNull()) {
        return TagState.EXPLICIT_NULL;
    }
    if (value.isArray() && value.isEmpty()) {
        return TagState.EMPTY_ARRAY;
    }
    if (value.isTextual() && value.textValue().isEmpty()) {
        return TagState.EMPTY_STRING;
    }
    return TagState.PRESENT;
}
~~~

This code intentionally classifies `[null]` as `PRESENT` in the sense of **"JSON array has elements."** If the goal is "has an element producing an indexed value," perform a deeper check or sanitize null elements before saving. Conflating those two definitions of "present" causes many bugs.

Note that `JsonNode.hasNonNull("tags")` **cannot** replace `has("tags")` when detecting explicit `null`, because `hasNonNull` returns false for both absent keys and null-valued keys.

### 10.2. Do Not Let Serializers Drop States Unintentionally

In Spring Boot/Jackson applications:

- Annotations like `@JsonInclude(Include.NON_NULL)` strip null fields from outgoing JSON.
- `Include.NON_EMPTY` can also strip empty strings, arrays, or collections.
- `Map.get("tags") == null` cannot distinguish a missing key from a key mapped to null; use `containsKey` when needed.
- Create DTOs and Patch DTOs may need separate contracts to avoid conflating "field omitted" with "null sent."
- Spring Data Elasticsearch entity mappings only govern how the app maps documents; indexed-value, `exists`, and `null_value` rules remain governed by Elasticsearch.

If the product needs to analyze all four states with Query DSL/aggregations, populate a dedicated status field at ingest:

~~~json
{
  "title": "Tài liệu chưa được gán thẻ",
  "tags": [],
  "tags_state": "EMPTY_ARRAY",
  "tags_count": 0
}
~~~

Expected mapping: `keyword` for `tags_state`, integer numeric type for `tags_count`. Query:

~~~http
GET /articles-with-state/_search
{
  "query": {
    "term": {
      "tags_state": "EMPTY_ARRAY"
    }
  }
}
~~~

This request runs only after **creating the `articles-with-state` index with a mapping and data containing `tags_state`**; it is an application design example, not an index created in the earlier lab. States such as `ABSENT`, `EXPLICIT_NULL`, `EMPTY_ARRAY`, and `EMPTY_STRING` are defined by the application and must be updated consistently when documents change.

### 10.3. Ingest Pipelines Can Normalize, Yet Require a Contract

If a product treats `""`, `" "`, and `null` identically as "not entered," an ingest pipeline can trim/normalize them to one unified state before indexing. If the product must distinguish "never provided" from "cleared," never merge them unconditionally.

To keep behavior sound, design documentation should specify:

1. Which states the API accepts and which are rejected by validation.
2. During create/update/patch, how each state modifies source data.
3. During Elasticsearch sync, whether `_source` is stored verbatim, normalized beforehand, or enriched with status fields.
4. Which queries use `exists`, which use `term`, and which require a dedicated `tags_state` field.
5. Whether future mapping/normalization changes require reindexing and regression tests.

## 11. Common Misconceptions

| Misconception | Reality | Proper Practice |
|---|---|---|
| “`exists` checks keys in `_source`” | `exists` checks indexed values | Inspect both mapping and input; add status fields if needed |
| “`null` is like the string `"null"`” | One is JSON null, the other is a real string | Never automatically convert null into text `"null"` |
| “`[]` is like `[""]`” | One has zero elements; the other has an empty string | Check both array structure and element values |
| “`""` will not match `exists`” | On `keyword` it usually matches `exists` | Normalize at ingest if business treats it as missing |
| “With `null_value`, missing keys and `[]` get replaced too” | `null_value` only handles null values per field rules | Establish source conventions or dedicated status fields |
| “Updating the mapping reindexes old data automatically” | Old data is not automatically reindexed | Plan new index/reindexing when needed |
| “If `_source` has a value, search is guaranteed to find it” | Can be skipped by `ignore_above`, `index:false`, or ingest/mapping | Inspect `_mapping`, `_ignored`, and actual queries |
| “`match` on `text` and `term` on `keyword` behave the same on empty strings” | Analyzers and indexing differ | Design fields according to query type |
| “Aggregation `missing` accurately identifies all missing-data kinds” | Groups all documents without indexed values under one computed key | Define business-level status fields |
| “Jackson always preserves nulls and empty arrays during serialization” | Depends on `JsonInclude` config | Test the exact JSON actually sent to Elasticsearch |

## 12. Self-Check Exercises

1. With default `keyword` mapping, which documents in set A–I does `exists(tags)` match? Why does it not match B and C?
2. What is the difference between "field present in `_source`" and "field has an indexed value"?
3. How do `tags: [null, "java"]` and `tags: [null]` differ when `null_value` is not configured?
4. With `status_optional` having `null_value: "__NULL__"`, why does B match `exists` even though `_source` holds `null`?
5. Why isn't `tags: []` automatically replaced with the sentinel by `null_value`?
6. How does a `term` query with `tags: ""` differ from `must_not exists(tags)`?
7. Based on the lab, which documents produce the `""` bucket in the `terms` aggregation?
8. When an API receives a PATCH omitting the `tags` key, how does that differ from JSON `{"tags": null}`?
9. If a field has value `"ABCDE"` in `_source` yet `ignore_above: 4`, why can `exists` return false?
10. Why are `Map.get` or `JsonNode.hasNonNull` insufficient to distinguish "missing key" from "explicit null"?
11. Design `tags_state` and `tags_count` for document `{"tags": []}`. If the document updates to `{"tags": ["java"]}`, which fields must change?
12. A Vietnamese search system has `title` as `text`. Why is `match` returning no results insufficient to conclude `title` is absent?

### Scenario Exercise

A recruitment application has a `skills` field fed from three sources: a Java API, CSV imports, and web forms. CSVs often send `""`, web forms send `[]` when no skills are selected, and the Java API may omit the field entirely. The analytics team wants separate counts for profiles **not yet provided skills**, **confirmed no skills**, and **having skills**.

Propose a data contract, normalization rules, mapping, and at least three Query DSL queries to report each group accurately. Explain why `exists(skills)` alone is insufficient, and outline test cases covering missing keys, null, empty arrays, empty strings, single strings, and multi-value arrays.

### Lab Resource Cleanup

~~~http
DELETE /mapping-empty-lab
DELETE /mapping-ignore-lab
~~~

Delete only test indices created in a development environment. Verify index names and confirm no retained data exists before executing.

## 13. Official References

- [Elastic: Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query) — indexed value semantics, null/[]/empty-string cases, and `must_not exists`.
- [Elastic: Null value](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/null-value) — `null_value`, data type restrictions, and differences from `_source`.
- [Elastic: Arrays](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/array) — no separate array type, handling nulls and empty arrays.
- [Elastic: Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword) — `keyword`, `ignore_above`, `null_value`, and mapping parameters.

**Completion Criteria:** Learners can explain the four JSON states, accurately predict `exists`/`term`/`terms` aggregation outputs in the lab, point out the effects of `null_value` and `ignore_above`, and design ingestion pipelines from Java/Spring Data Elasticsearch that preserve semantics. Lab exercises should be verified on your specific Elasticsearch version before production use.
