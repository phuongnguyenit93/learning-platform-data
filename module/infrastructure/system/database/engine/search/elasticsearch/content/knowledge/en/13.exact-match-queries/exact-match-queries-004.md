# Term, Terms, and Terms Set on Intact Data

**Chapter:** Exact Match Queries  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Using term-level queries `term`, `terms`, and `terms_set` to match indexed values; choosing appropriate mappings; understanding single values, arrays, normalizers, and match thresholds; combining with filters, aggregations, and Java/Spring Data Elasticsearch applications.

## 1. Problem: When Is an Exact Match Needed?

A product search system has these fields:

- `sku`: product code such as `SKU-001`.
- `status`: status `active`, `archived`, or `draft`.
- `category`: product group such as `laptop`, `books`.
- `price_cents`: price in the smallest currency unit.
- `tags`: a document can have multiple tags.
- `required_tag_matches`: minimum number of tags that must overlap with the set of tags provided by the user.

Users have different needs:

1. Find the exact product with code `SKU-001`.
2. Filter products belonging to one of the categories `laptop`, `monitor`, `keyboard`.
3. Find job postings requiring at least two skills from the list `Java`, `Spring`, `Elasticsearch`.

These three requirements do not share the same semantics:

- **One value must match:** use `term`.
- **Match at least one value in a list:** use `terms`.
- **Match at least N values in a list:** use `terms_set`.

These are **term-level queries**. They compare values against indexed terms and do not run the full analyzer the way a `match` query does. Therefore, you must understand the field's mapping before selecting a query.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish `term`, `terms`, and `terms_set` by OR semantics and minimum match thresholds.
- Choose `keyword`, numeric, date, boolean, or IP types for data needing exact matching.
- Explain why `term` on a `text` field often fails to return expected results.
- Understand the effects of normalizers, `ignore_above`, `index: false`, `null`, and arrays.
- Use terms lookup to fetch a list of values from another document.
- Design `minimum_should_match_field` or `minimum_should_match_script` for `terms_set`.
- Combine exact-match queries with bool filters, aggregations, and REST API testing.
- Apply queries in Java/Spring Data Elasticsearch in alignment with mappings and data contracts.

## 2. First Understand the Indexed Data

A term-level query does not mean directly comparing two raw JSON strings. It compares against **terms/values inside the field's index structures**.

~~~mermaid
flowchart TD
    A["Document JSON"] --> B["Field mapping"]
    B --> C{"Data type"}
    C -- "keyword" --> D["Exact value / normalizer"]
    C -- "text" --> E["Analyzer: tokenize and filter"]
    C -- "numeric/date/boolean/IP" --> F["Type-specific representation"]
    D --> G["Indexed terms / values"]
    E --> G
    F --> G
    H["term / terms / terms_set"] --> I["Match query value"]
    G --> I
    I --> J["Document matches or does not match"]
~~~

Examples:

| Mapping | Input data | Searchable values |
|---|---|---|
| `keyword` | `"SKU-001"` | A single keyword value `SKU-001` |
| `text` + `standard` | `"Elasticsearch Search"` | Tokens per analyzer, usually lowercased |
| `long` | `18990000` | Numeric value |
| `date` | `"2026-11-15T10:00:00Z"` | Parsed date/time value |
| `boolean` | `true` | Boolean value |
| `ip` | `"192.0.2.10"` | Parsed IP address |

**Note:** A `text` mapping does not preserve the entire string as a single term by default. If you need to match entire codes, names, statuses, or categories, use a `keyword` field or a declared `.keyword` multi-field.

## 3. Comparing `term`, `terms`, and `terms_set`

| Query | Question answered | Match condition |
|---|---|---|
| `term` | Does the field have value X? | One term/value matches the specified value |
| `terms` | Does the field have at least one value from the list? | OR: matches one or more provided values |
| `terms_set` | Does the field match at least N values from the list? | Number of matching terms reaches the minimum threshold |

Example with document:

~~~json
{
  "sku": "SKU-001",
  "status": "active",
  "tags": ["java", "spring", "elasticsearch"]
}
~~~

- `term(tags, "java")`: matches.
- `terms(tags, ["python", "java"])`: matches because at least one value in the list is present.
- `terms_set(tags, ["python", "java", "spring"], minimum_should_match=2)`: matches because two values, `java` and `spring`, are present.

**Do not use `terms` if business rules require at least two values to match together.** `terms` is an OR operation, not AND and not a count of matching values.

## 4. `term`: Matching a Single Value

### 4.1. Basic Syntax

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "status": {
        "value": "active"
      }
    }
  }
}
~~~

The `status` field is typically mapped as `keyword`. The query finds documents with the value `active` based on the indexed term. Letter case, spaces, and characters in the value can affect results if there is no normalizer.

You can write the shorthand form:

~~~json
{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Both representations serve the same purpose for basic cases. The object form allows declaring additional properties such as `boost` when needed.

### 4.2. Exact Match on `keyword`

Mapping:

~~~http
PUT /catalog-exact-lab
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

Document:

~~~http
PUT /catalog-exact-lab/_doc/1?refresh=wait_for
{
  "sku": "SKU-001",
  "status": "active",
  "category": "laptop"
}
~~~

Query:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "sku": {
        "value": "SKU-001"
      }
    }
  }
}
~~~

The query `SKU-001` matches the corresponding keyword value. `sku` is an identifier, so preserving exact characters and case sensitivity rules is usually more important than splitting into tokens.

### 4.3. `term` on a `text` Field: Why Is It Usually Wrong?

Suppose the mapping is:

~~~http
PUT /article-exact-lab
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}

PUT /article-exact-lab/_doc/1?refresh=wait_for
{
  "title": "Elasticsearch Search Engine"
}
~~~

The analyzer may generate lowercased tokens such as:

~~~text
elasticsearch
search
engine
~~~

Query:

~~~http
GET /article-exact-lab/_search
{
  "query": {
    "term": {
      "title": "Elasticsearch Search Engine"
    }
  }
}
~~~

This usually does not match because the intact query string is not a single term in the `text` field's inverted index. `term` does not analyze the query string into three tokens the way `match` does.

If you need full-text search:

~~~http
GET /article-exact-lab/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch Search Engine"
    }
  }
}
~~~

If you need to match the intact title string, declare a `keyword` multi-field:

~~~http
PUT /article-exact-lab-v2
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
~~~

Then use `term` on `title.raw` once documents have been indexed into this mapping. Multi-fields do not automatically appear on an old index when a new mapping is created on a different index; you must reindex or update data appropriately.

### 4.4. Exact Match on Numbers, Dates, and Booleans

Term-level queries also work with many field types that have deterministic values:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "price_cents": {
        "value": 18990000
      }
    }
  }
}
~~~

Date:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "published_at": {
        "value": "2026-11-15T10:00:00Z"
      }
    }
  }
}
~~~

Boolean:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "is_public": {
        "value": true
      }
    }
  }
}
~~~

For dates, string values are parsed according to the mapping date format; two strings representing the same instant can correspond to the same time value. "Exact" here means matching the parsed date value, not necessarily matching character-for-character with the input JSON string.

For numbers, send the right type and unit convention. Avoid storing money as `float` if business rules require exact matching down to small units; typically use `long` storing cents or an appropriate numeric type.

### 4.5. Value Arrays

Elasticsearch does not have a separate array mapping type for scalar values. A `keyword` field can hold one string or multiple strings:

~~~json
{
  "tags": ["java", "spring", "elasticsearch"]
}
~~~

Query:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "tags": "spring"
    }
  }
}
~~~

The document matches if at least one element of the array has the term `spring`. `term` does not require the entire array to match in element count and order.

## 5. `terms`: Matching One or More Values in a List

### 5.1. OR Semantics

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "category": ["laptop", "monitor", "keyboard"]
    }
  }
}
~~~

The query matches documents whose `category` equals **at least one** of the three values. It is equivalent to OR logic:

~~~text
category = "laptop"
OR category = "monitor"
OR category = "keyboard"
~~~

With a multi-valued field:

~~~json
{
  "tags": ["java", "spring"]
}
~~~

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "tags": ["python", "spring"]
    }
  }
}
~~~

The document matches because it contains `spring`, even though it does not contain `python`.

### 5.2. Difference from `bool` with Multiple `term` Queries

OR:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "should": [
        { "term": { "category": "laptop" } },
        { "term": { "category": "monitor" } },
        { "term": { "category": "keyboard" } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

In simple cases, `terms` is more concise. A bool query is suitable when each branch needs its own boost, separate condition, or combination with complex `must`/`filter`/`must_not` clauses.

AND across multiple conditions:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "laptop" } }
      ]
    }
  }
}
~~~

Both filters above must be true together. Do not replace them with a single `terms` on one field when the intent is AND across two different fields.

### 5.3. Duplicate Values in the Input Array

When building a `terms` list from a UI or database, deduplicate and normalize values according to the mapping before sending. A list like `["java", "java", "spring"]` should not be used to express "must have java twice". A terms query checks set membership, not occurrence counts in the source array.

If you need a condition counting how many distinct values match, see `terms_set` and the field's data conventions.

### 5.4. Limit on Number of Terms in a Query

By default, the `terms` query limits the number of query values to **65,536** terms; this limit is controlled by the index setting `index.max_terms_count`. You should not raise this limit arbitrarily to send hundreds of thousands or millions of IDs in a single request.

For very large lists:

- Check whether the list can be stored in a document and queried with terms lookup.
- Split the request into bounded batches, combined with appropriate pagination/scroll/PIT.
- Evaluate whether querying by a massive ID set is the right data design or if relationships should be modeled as another field/index.
- Control payload size, memory, and parse time on both the client and cluster.

Terms lookup does not eliminate all limits: the fetched values are still subject to the corresponding terms limit.

## 6. Terms Lookup: Fetching the Value List from Another Document

When a list of IDs/terms is already stored in a document, the `terms` query can reference that field instead of sending the entire list from the application.

Example access-list document:

~~~http
PUT /access-lists/_doc/team-42
{
  "allowed_skus": ["SKU-001", "SKU-002", "SKU-008"]
}
~~~

Terms lookup query:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "sku": {
        "index": "access-lists",
        "id": "team-42",
        "path": "allowed_skus"
      }
    }
  }
}
~~~

Elasticsearch fetches the `allowed_skus` array from `_source` of document `team-42` in the `access-lists` index, then uses those values as the term list to match the `sku` field in the target index.

### Requirements and Limitations

- The lookup document must be readable from the specified index; `_source` needs to be enabled to retrieve the field via `path`.
- Terms lookup is designed for document lookups within the **same cluster**; it is not a mechanism for reading lists from a remote Elasticsearch cluster.
- If the document uses custom routing, pass the appropriate `routing` to locate the right shard.
- The `path` field must point to a valid value or array of values; the value type must be compatible with the queried field.
- An empty list or missing field data will not produce a useful term set; verify the data contract.
- Terms lookup is not an authorization mechanism. Do not let clients arbitrarily specify the lookup index/ID if doing so could expose ID sets or data outside permitted boundaries.

Example with routing:

~~~json
{
  "query": {
    "terms": {
      "sku": {
        "index": "access-lists",
        "id": "team-42",
        "path": "allowed_skus",
        "routing": "tenant-42"
      }
    }
  }
}
~~~

The `routing` value is purely illustrative. Only specify it if the lookup document was actually indexed with that corresponding routing.

### When to Use Terms Lookup?

Suitable when:

- A set of IDs/keywords is stored and managed as a document.
- Multiple queries need to reuse the same list and the application does not want to resend the entire array.
- The list has its own update/control workflow.

Not suitable when:

- The list is so large that it creates an expensive query or hits limits.
- Strict real-time consistency is needed between updating the list and executing queries without an appropriate synchronization/consistency mechanism.
- The actual need is a many-to-many relationship, join, or complex authorization requiring a separate data model.

## 7. `terms_set`: Requiring at Least N Matching Terms

### 7.1. Core Difference

Suppose a job requires these skills:

~~~json
{
  "required_skills": ["java", "spring", "elasticsearch"]
}
~~~

A candidate selects:

~~~json
["java", "spring", "python"]
~~~

`terms` only needs one overlapping skill to match. However, business rules may require **at least two** overlapping skills. `terms_set` solves this with a count threshold.

~~~mermaid
flowchart TD
    A["Query terms: java, spring, python"] --> B["Compare against required_skills field"]
    B --> C["Matching term count = 2"]
    C --> D{"minimum_should_match = 2?"}
    D -- Yes --> E["Document matches"]
    D -- No --> F["Document does not match"]
~~~

### 7.2. Using `minimum_should_match_field`

Each document can store its own threshold:

~~~http
PUT /jobs-exact-lab
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "required_skills": { "type": "keyword" },
      "minimum_skill_matches": { "type": "integer" }
    }
  }
}

PUT /jobs-exact-lab/_doc/job-1
{
  "title": "Java Backend Engineer",
  "required_skills": ["java", "spring", "elasticsearch"],
  "minimum_skill_matches": 2
}

PUT /jobs-exact-lab/_doc/job-2
{
  "title": "Platform Engineer",
  "required_skills": ["java", "python"],
  "minimum_skill_matches": 1
}

PUT /jobs-exact-lab/_doc/job-3
{
  "title": "Data Engineer",
  "required_skills": ["python", "spark"],
  "minimum_skill_matches": 2
}
~~~

Query:

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_field": "minimum_skill_matches"
      }
    }
  }
}
~~~

Results:

| Document | `required_skills` values | Matching terms with query | Threshold | Match? |
|---|---|---:|---:|---|
| job-1 | java, spring, elasticsearch | 2 | 2 | Yes |
| job-2 | java, python | 2 | 1 | Yes |
| job-3 | python, spark | 1 | 2 | No |

`minimum_should_match_field` must reference an appropriate numeric field inside **the same document being evaluated**. Threshold values must be sensibly designed; if the field is missing, has the wrong type, or holds a value exceeding the number of provided terms, results may fail to meet business intent.

### 7.3. Using `minimum_should_match_script`

If you want to use a formula to compute the threshold rather than storing a separate threshold field on every document, you can use a script:

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_script": {
          "source": "Math.min(params.num_terms, 2)"
        }
      }
    }
  }
}
~~~

In this example, the script requires at least two terms when the query list has two or more elements; if the query has fewer than two terms, the threshold is capped by the number of query terms. The `params.num_terms` variable is provided by Elasticsearch to the `terms_set` script.

Another script:

~~~json
{
  "minimum_should_match_script": {
    "source": "doc['minimum_skill_matches'].size() == 0 ? 1 : doc['minimum_skill_matches'].value"
  }
}
~~~

This script illustrates using the document's value and falling back to a default threshold of 1 when the field is missing. Only use this when the mapping/field doc values support it and business policy permits it. Scripts execute on candidate documents, so evaluate their cost; avoid writing complex scripts if precomputing and storing a threshold field is feasible.

### 7.4. `terms_set` Is Not the Same as `bool` `minimum_should_match`

Two mechanisms have similar names but operate at two different levels:

| Mechanism | What does it count? | Scenario |
|---|---|---|
| `terms_set.minimum_should_match_field/script` | Number of values in the query term list matching the document field | Matching skills, tags, permissions, or codes |
| `bool.minimum_should_match` | Number of `should` clauses in a bool query that must match | Combining multiple independent query conditions |

Bool example:

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "bool": {
      "should": [
        { "term": { "required_skills": "java" } },
        { "term": { "required_skills": "spring" } },
        { "term": { "required_skills": "python" } }
      ],
      "minimum_should_match": 2
    }
  }
}
~~~

In simple cases, a bool query can also express requiring at least two matching branches. `terms_set` is cleaner when you have a dynamic term list and thresholds can depend on each individual document.

### 7.5. Arrays and Thresholds

`terms_set` is most useful when the document field holds multiple keyword values. If the field only has a single scalar value, the maximum matching term count is normally one; requiring a threshold greater than one will never succeed.

Applications should:

- Deduplicate query lists before computing thresholds.
- Normalize query values consistently with the mapping/normalizer.
- Ensure threshold fields are positive integers or valid values by convention.
- Explicitly decide what happens when the query list is empty: reject the request, return no results, or omit the filter.
- Test cases where the threshold exceeds the number of query terms.

Do not use `terms_set` as a way to count repeated occurrences of the same value in an array. It checks distinct matching terms, not business-level frequency counts.

## 8. Normalizers: Exact Matches May Already Be Normalized

By default, a `keyword` field matches keyword values as stored. If the mapping declares a **normalizer**, values are normalized at index time and when processing corresponding term-level queries.

Example creating a lowercase normalizer:

~~~http
PUT /catalog-normalized-lab
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_normalizer": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "brand": {
        "type": "keyword",
        "normalizer": "lowercase_normalizer"
      },
      "sku": {
        "type": "keyword"
      }
    }
  }
}

PUT /catalog-normalized-lab/_doc/1?refresh=wait_for
{
  "brand": "OpenAI",
  "sku": "SKU-ABC"
}
~~~

Query:

~~~http
GET /catalog-normalized-lab/_search
{
  "query": {
    "term": {
      "brand": "OPENAI"
    }
  }
}
~~~

The lowercase normalizer is applied at both index time and term-level search time, so an uppercase query can match the normalized value. This is still an exact match **on the post-normalization value**, not a byte-for-byte original comparison.

Meanwhile, `sku` has no normalizer; `SKU-ABC` and `sku-abc` are two distinct values under the default mapping.

### Choose Normalizers Carefully

| Need | Consideration |
|---|---|
| Case-insensitive brand | `lowercase` normalizer |
| Emails normalized per application contract | Can use lowercase if business rules permit |
| Case-sensitive product codes | Keep raw keyword |
| Unaccented Vietnamese names | Do not blindly fold all diacritics in a normalizer; consider a separate folded field |
| Values with leading/trailing spaces | Trim at ingest or in the application by convention |

A normalizer is not a full analyzer: it has no tokenizer and must emit a single token. Do not put multi-token filters or graph synonyms into a normalizer.

## 9. Null, Missing Fields, Arrays, and Unindexed Values

Term-level queries can only match indexed values. With a default `keyword` mapping, distinguish:

| JSON input | Typical indexed value | `exists` | `term` |
|---|---|---|---|
| Field absent | None | Does not match | Does not match |
| `"status": null` | None | Does not match | Does not match |
| `"status": []` | None | Does not match | Does not match |
| `"status": ""` | Empty string | Matches | Can match `""` |
| `"status": "active"` | `active` | Matches | Matches `active` |
| `"status": ["active", "draft"]` | Two values | Matches | Matches if term equals at least one element |

If the field has `null_value`, an explicit JSON null can be indexed as the substitute value; absent fields and empty arrays are not automatically converted into the sentinel. Inspect the actual mapping before predicting outcomes.

A value may remain in `_source` without having an indexed term because:

- `index: false` and no suitable doc values for querying.
- `ignore_above` skips overly long keyword strings.
- `ignore_malformed` skips malformed values in certain field types.
- An ingest pipeline deleted or transformed the value.
- The field was not declared or the query targeted the wrong index/alias.

Therefore, `term` returning empty does not necessarily mean the document lacks the string in JSON. Inspect `_mapping`, `_settings`, `_source`, and the ingest pipeline.

## 10. Using Exact-Match Queries in Filter Context

Exact match is often used to filter a set of documents before full-text ranking. For conditions that do not need scoring, place them in `bool.filter`:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "laptop gaming"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "terms": {
            "category": ["laptop", "monitor"]
          }
        },
        {
          "range": {
            "price_cents": {
              "lte": 30000000
            }
          }
        }
      ]
    }
  }
}
~~~

`must` uses full-text `match` to compute relevance; `filter` restricts status, category, and price without contributing to `_score` in the usual query-scoring manner. This is a standard pattern for product search pages.

### Filter Combined with `must_not`

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must_not": [
        { "term": { "category": "refurbished" } }
      ]
    }
  }
}
~~~

The query returns active products while excluding the `refurbished` category. With exact-match filters, clearly establish mappings and normalized values before deployment.

## 11. Aggregations with Exact-Match Data

`keyword` fields are commonly suited for `terms` aggregations:

~~~http
GET /catalog-exact-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
~~~

Here `term` filters the active document set; the aggregation counts documents per category within that filtered set. This is an important pattern for faceted UIs.

### Distinguishing the `terms` Query from the `terms` Aggregation

Similar names, different purposes:

| Component | Role |
|---|---|
| Query DSL `terms` | Filters documents by a provided list of values |
| Aggregation `terms` | Groups documents into buckets by field value |

Do not confuse these two parts when reading request JSON.

## 12. Terms Queries and Operational Limits

### 12.1. Very Large Value Lists

Sending a massive list of IDs in `terms` can:

- Increase HTTP payload size.
- Increase query parsing/rewriting time.
- Increase memory pressure and processing cost across shards.
- Hit `index.max_terms_count`.
- Make queries harder to cache and observe if the list constantly changes.

If the list comes from a stored document set, consider terms lookup. If the list updates continuously, consider another index/relationship model rather than sending a huge array in every request.

### 12.2. Query Values Need Application-Side Normalization

For lists coming from a UI:

1. Validate data types.
2. Remove null/empty elements if the contract disallows them.
3. Normalize casing/Unicode to match the mapping.
4. Deduplicate.
5. Limit element count and payload size.
6. Log the number of terms rather than necessarily logging all sensitive values.

### 12.3. Exact Match Is Not Authorization

A `term(tenant_id, "tenant-42")` query can filter data by tenant, but if the client can choose the tenant ID freely, they can modify the query to read another tenant. Security filters must be enforced on the server based on authenticated identity and access rights; never trust client-supplied tenant values.

With terms lookup lists, restrict allowed lookup indices/IDs and enforce read permissions on the document holding the list. Query DSL is a search mechanism, not a substitute for authorization.

## 13. Hands-On Lab: `term`, `terms`, and `terms_set`

**Environment:** Development/staging Elasticsearch with permissions to create indices. Lab indices have dedicated names to avoid affecting business data. Commands use Kibana Dev Tools syntax.

### Step 1 — Create the Catalog Index

~~~http
PUT /catalog-exact-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "status": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "is_public": { "type": "boolean" },
      "tags": { "type": "keyword" }
    }
  }
}
~~~

### Step 2 — Ingest Documents

~~~http
POST /catalog-exact-lab/_bulk
{"index":{"_id":"1"}}
{"sku":"SKU-001","status":"active","category":"laptop","price_cents":18990000,"is_public":true,"tags":["java","spring"]}
{"index":{"_id":"2"}}
{"sku":"SKU-002","status":"active","category":"monitor","price_cents":5900000,"is_public":true,"tags":["hardware","display"]}
{"index":{"_id":"3"}}
{"sku":"SKU-003","status":"archived","category":"laptop","price_cents":15990000,"is_public":false,"tags":["java","elasticsearch"]}
{"index":{"_id":"4"}}
{"sku":"SKU-004","status":"active","category":"keyboard","price_cents":1200000,"is_public":true,"tags":["hardware"]}
~~~

Check the Bulk response: `errors` and every item must have no errors. Then:

~~~http
POST /catalog-exact-lab/_refresh
GET /catalog-exact-lab/_count
~~~

Expect 4 documents if all items succeeded.

### Step 3 — Try `term`

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

Expect document ID 1.

### Step 4 — Try `terms` (OR)

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "category": ["laptop", "keyboard"]
    }
  }
}
~~~

Expect IDs 1, 3, and 4. ID 3 still matches because this query only filters by category and has not excluded the `archived` status yet.

### Step 5 — Combine Filters

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "category": ["laptop", "keyboard"] } },
        { "term": { "is_public": true } }
      ]
    }
  }
}
~~~

Expect IDs 1 and 4.

### Step 6 — Create the Jobs Index to Try `terms_set`

~~~http
PUT /jobs-exact-lab
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "required_skills": { "type": "keyword" },
      "minimum_skill_matches": { "type": "integer" }
    }
  }
}

POST /jobs-exact-lab/_bulk
{"index":{"_id":"job-1"}}
{"title":"Java Backend Engineer","required_skills":["java","spring","elasticsearch"],"minimum_skill_matches":2}
{"index":{"_id":"job-2"}}
{"title":"Platform Engineer","required_skills":["java","python"],"minimum_skill_matches":1}
{"index":{"_id":"job-3"}}
{"title":"Data Engineer","required_skills":["python","spark"],"minimum_skill_matches":2}

POST /jobs-exact-lab/_refresh
~~~

### Step 7 — Try Document-Based Threshold

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_field": "minimum_skill_matches"
      }
    }
  }
}
~~~

Expect `job-1` and `job-2`; `job-3` does not match because only `python` overlaps while the required threshold is two.

### Step 8 — Try Script-Based Threshold

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_script": {
          "source": "Math.min(params.num_terms, 2)"
        }
      }
    }
  }
}
~~~

Expect `job-1` and `job-2` when the query has three values and the script requires at least two. Results will differ if the term count or script formula changes.

### Step 9 — Try Terms Lookup

~~~http
PUT /access-lists/_doc/team-42
{
  "allowed_skus": ["SKU-001", "SKU-004"]
}
~~~

If the `access-lists` index does not exist yet, create the index and an appropriate mapping before writing the document. Then:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "sku": {
        "index": "access-lists",
        "id": "team-42",
        "path": "allowed_skus"
      }
    }
  }
}
~~~

Expect IDs 1 and 4.

### Step 10 — Clean Up Lab Resources

~~~http
DELETE /catalog-exact-lab
DELETE /article-exact-lab
DELETE /article-exact-lab-v2
DELETE /catalog-normalized-lab
DELETE /jobs-exact-lab
DELETE /access-lists
~~~

Only delete test indices that you created in a development environment. If an index was not created during the lab, the corresponding command may return 404; verify names and data before running.

## 14. Java and Spring Data Elasticsearch Integration

In Java, keep data types in entities/mappings aligned with values passed to query builders.

### 14.1. DTO/Entity and Mapping

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

import java.util.List;

@Document(indexName = "catalog-exact-lab")
public class CatalogDocument {
    @Id
    private String sku;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Long)
    private Long priceCents;

    @Field(type = FieldType.Boolean)
    private Boolean isPublic;

    @Field(type = FieldType.Keyword)
    private List<String> tags;

    // constructors/getters/setters omitted
}
~~~

This is an example mapping via Spring Data Elasticsearch annotations. Specific annotations, packages, and query builders may vary by Spring Data/Elasticsearch version; check your actual dependencies before compiling. Mappings generated from annotations should also be verified on the live index via `GET /{index}/_mapping`.

### 14.2. Repository Methods for Simple Exact Matches

For basic cases, Spring Data Elasticsearch may support derived queries by method name depending on mapping/version:

~~~java
public interface CatalogRepository
        extends org.springframework.data.elasticsearch.repository.ElasticsearchRepository<CatalogDocument, String> {

    List<CatalogDocument> findByStatus(String status);

    List<CatalogDocument> findByCategoryIn(List<String> categories);
}
~~~

The method name `findByCategoryIn` expresses the intent to filter category by a list. Inspect the actual query generated by the framework and the corresponding keyword mapping; do not assume every method name produces the exact same `terms` query across versions.

### 14.3. When `terms_set` or Terms Lookup Is Needed

For specialized queries such as `terms_set`, script thresholds, or terms lookup, you can use the Elasticsearch Java API Client through a dedicated adapter/service rather than forcing derived repository methods.

Pseudocode:

~~~java
// PSEUDOCODE: illustrates query structure, not a fixed builder API.
SearchRequest request = SearchRequest.of(s -> s
    .index("jobs-exact-lab")
    .query(q -> q
        .termsSet(ts -> ts
            .field("required_skills")
            .terms("java", "spring", "python")
            .minimumShouldMatchField("minimum_skill_matches")
        )
    )
);
~~~

Builder/overload names may vary by Java API Client version; the example only shows the structure. In real code, inspect the generated API of your dependency and test the JSON query sent to Elasticsearch.

### 14.4. Normalizing Data Before Querying

For keyword fields, applications should:

- Validate non-null lists per contract.
- Deduplicate values when using `terms`/`terms_set`.
- Apply the same casing/Unicode rules as the mapping normalizer.
- Not trim or lowercase identifiers if business rules require strict preservation.
- Limit the number of terms and request size.
- Ensure clients cannot dictate tenant/security filters.

If queries are built from user input, do not construct JSON strings manually. Use builders/serializers to avoid escaping bugs and injection into scripts or query configurations.

## 15. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `term` on title returns empty | `text` field was analyzed into tokens | Use `match` or an appropriate keyword multi-field |
| `terms` returns more results than expected | `terms` is OR | Use `terms_set` or bool AND if multiple conditions are required |
| `terms_set` returns no documents | Threshold too high, threshold field missing/wrong, or unnormalized terms | Check mapping, doc values, and input |
| `SKU-001` does not match `sku-001` | Keyword is case-sensitive by default | Use a normalizer if business rules are case-insensitive |
| `_source` has the value but term query misses it | Field not indexed, exceeds `ignore_above`, wrong mapping | Check mapping, settings, and ingest |
| Terms lookup fails to find document | Wrong index/ID/path/routing or missing `_source` | Inspect the lookup document and configuration |
| Terms query fails on large list | Exceeds `index.max_terms_count` or payload too large | Batch requests, use terms lookup, or redesign model |
| Aggregation has no buckets | Unsuitable field or missing doc values | Use an appropriate keyword/numeric/date field |
| Exact-match query reads wrong tenant | Trusted client-supplied filter | Enforce authorization filters on the server |

## 16. Self-Check Questions

1. How do `term` and `match` differ in analyzing the query string?
2. Why is `term` on `keyword` suitable for SKUs, while `term` on `text` is usually unsuitable for searching an entire sentence?
3. Is `terms` OR or AND? Explain using a keyword array.
4. If a document has `tags=["java","spring"]`, does `terms(tags, ["python","spring"])` match?
5. How does `terms_set` differ from `terms` in match count conditions?
6. When should you use `minimum_should_match_field` versus `minimum_should_match_script`?
7. What do `terms_set` and `bool.minimum_should_match` count respectively?
8. How does a lowercase normalizer affect indexed data and query values?
9. What requirements does terms lookup have regarding `_source`, index, ID, path, and routing?
10. Why is increasing `index.max_terms_count` not the default solution for lists of millions of IDs?
11. Do `null`, missing fields, and empty arrays produce terms that a `term` query can find?
12. Why cannot an exact-match query replace tenant authorization mechanisms?

### Case Study Exercise

A recruitment platform has 500,000 candidate profiles. Each profile contains a list of skills as keywords. A recruiter selects 4 desired skills; each job posting specifies a different minimum number of overlapping skills required. The system must filter candidates by profile status, location, and skill criteria, then rank by relevance of the description section.

Design:

1. Mappings for `skills`, `minimum_skill_matches`, `status`, `location_code`, and text fields.
2. A `terms_set` query using the threshold from each job posting.
3. A `bool` query combining full-text `match` and exact filters.
4. Deduplication/normalization rules for the skill list.
5. A test suite covering empty fields, nulls, thresholds 1/2/4, query lists shorter than the threshold, and uppercase/lowercase skills.
6. A plan to measure p95, matching document counts, and top-k relevance on labeled data.

Explain when to use terms lookup instead of sending 4 skills from the client, and why a query filter alone does not guarantee recruiters can only read profiles within their authorized scope.

## 17. References

- [Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query) — matching a single term, notes on `text` fields.
- [Terms query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-terms-query) — OR across multiple values, terms lookup, and term count limits.
- [Terms set query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-terms-set-query) — minimum threshold via field or script.
- [Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword) — keyword mapping, normalizers, doc values, and `ignore_above`.
- [Normalizers](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/normalizer) — single-token normalization at index/search time.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — combining must/filter/should/must_not.

**Completion Criteria:** Learners choose `term` for a single value, `terms` for OR, and `terms_set` for multi-value thresholds; explain how mappings/normalizers affect exact matching; independently run REST API labs, terms lookup, and aggregations; and combine exact filters with full-text queries while keeping authorization in the application tier.
