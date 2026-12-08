# Preserving Product Codes, Email Addresses, and Identifier Strings

## 1. Why Must Identifiers Be Searched Differently from Regular Text?

In the **Search Language** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we use Query DSL to retrieve documents, spanning full-text search with analyzers and relevance scoring to exact filtering, sorting, and aggregations. However, not every JSON string is prose meant to be split into words.

Three common application cases:

- **Product codes (SKUs):** `HP-0007/XL`, `AB_0012-BLK`, or `00001829`.
- **Email addresses:** `Lan.Nguyen+vip@example.com`.
- **Identifier strings:** `ORD:VN/2026-000042`, `customer-000001`, partner code `X+P:100/2`.

For such values, users and systems usually require **matching the entire value**, rather than matching partial tokens. Splitting `HP-0007/XL` into loose tokens allows queries for `HP` or `XL` to return unrelated codes. Converting `00001829` into a number strips leading zeros. Silently altering or stripping `+vip` from an email can turn one identifier into another.

Therefore, a sound design pairs **two complementary contracts**:

1. **Data storage contract:** fields must be mapped appropriately, usually as `keyword`, and input must be preserved according to business rules.
2. **Query contract:** use appropriate Query DSL, typically `term`, `terms`, `ids`, and `bool.filter`; avoid carelessly passing identifiers through parser-driven text query languages with special syntax.

This lesson distinguishes **preserving verbatim values**, **exact matching**, and **creating normalized representations for search**. Those three concerns are related, not synonymous.

### Learning Objectives

After this lesson, you will be able to:

1. Choose `keyword` for SKUs, emails, and IDs instead of relying on dynamic mapping or `text`.
2. Preserve hyphens, plus signs, colons, slashes, and leading zeros in identifier strings.
3. Use `term`, `terms`, `ids`, and `bool.filter` to look up exact values without unintentionally broadening results.
4. Distinguish Elasticsearch's `_id` from business IDs stored inside `_source`.
5. Decide when a **normalizer** or **multi-field** is appropriate and when strict verbatim preservation is required.
6. Explain email-specific rules, particularly comparing the local-part before `@` and the domain after `@`.
7. Recognize how `ignore_above`, field types, encoding, ingestion, and migrations impact search results.
8. Verify behavior via REST APIs while avoiding performance pitfalls and PII leaks.

## 2. String Types Can Represent Two Completely Different Meanings

Consider two values:

```text
Product name: "Tai nghe Bluetooth chống ồn"
SKU:          "HP-0007/XL"
```

Product names are searched by words. A user typing “tai nghe” still expects documents matching the full title. An SKU, by contrast, is usually **an atomic key**: `HP-0007/XL` cannot be treated as equivalent to `HP-0007` or `HP-XL`.

Elasticsearch distinguishes two primary indexing models:

| Field type | How values are interpreted | Best suited for | Typical queries |
| --- | --- | --- | --- |
| `text` | Text analyzed into tokens by an analyzer | Product names, descriptions, comments | `match`, `multi_match`, `match_phrase` |
| `keyword` | Entire string indexed as one lookup value | SKUs, emails, customer IDs, statuses | `term`, `terms`, `prefix` when needed, `sort`/aggregations |
| `wildcard` | Specialized field for pattern matching on strings where suitable | Machine-generated logs, long refs requiring pattern lookup | `wildcard`, `regexp` per version/capabilities |
| `long`/`integer` | Numeric quantities | Prices, quantities, counters | `range`, arithmetic aggregations |
| `date` | Temporal values | Order timestamps, event times | `range`, `date_histogram` |

**Selection rule:** if a string is an identifier, contains delimiters or leading zeros, and carries no arithmetic meaning, treat it as a **string**, even if it looks like a number or a date.

### 2.1. Analyzers Can Break Atomic Semantics

On a `text` field configured with a tokenizing analyzer, strings like:

```text
"HP-0007/XL"
"Lan.Nguyen+vip@example.com"
"ORD:VN/2026-000042"
```

can be split or have punctuation stripped according to analyzer rules. Exact tokens vary by analyzer and version, so never guess from string appearance. Use the Analyze API to inspect.

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "HP-0007/XL"
}
```

Compare with the `keyword` analyzer:

```http
POST /_analyze
{
  "analyzer": "keyword",
  "text": "HP-0007/XL"
}
```

The `keyword` analyzer does not split the string into multiple tokens, whereas `standard` applies text-tokenization rules. However, **a `text` field using the `keyword` tokenizer does not automatically behave like a true `keyword` field**: index structures, doc values, sorting/aggregations, and settings still depend on field type. For exact identifiers, declare `type: "keyword"` directly.

### 2.2. Why Not Use `match` Out of Habit?

`match` is a full-text query whose behavior depends on the field's analyzer. On `keyword`, a simple `match` may appear to match the whole value, but its intent is less explicit than `term`. On `text`, `match` can match one or more tokens rather than comparing an entire ID string verbatim.

When business logic requires an exact SKU or email, write a **term-level query**. Never treat a `match` query “appearing to work” on a tiny test set as proof that mapping and semantics are sound.

## 3. Preserving Values Starting at Ingestion

A correct mapping is necessary, but insufficient if the application already mangled the value before sending it to Elasticsearch.

### 3.1. Leading Zeros Are Part of the Code

```json
{
  "customer_id": "0000001234",
  "sku": "00001829",
  "postal_code": "00123"
}
```

Versus:

```json
{
  "customer_id": 1234,
  "sku": 1829,
  "postal_code": 123
}
```

With JSON numbers, leading zeros no longer exist in the payload for Elasticsearch to recover. If the upstream system cast `"0000001234"` to `1234` prior to indexing, a `keyword` mapping cannot guess the original ID length.

When handling IDs in Java, JavaScript, or other layers:

- Store business IDs as **`String`**, never numeric types.
- Never call `parseInt` or cast identifier codes to numbers.
- Avoid integer precision loss on long numeric-looking IDs passing through environments like JavaScript `Number`.
- Enforce length, delimiter, and casing conventions at the **data source**.

### 3.2. Special Characters Can Be Valid Data

Examples:

```text
SKU:           HP-0007/XL
Order ref:     ORD:VN/2026-000042
External ref:  X+P:100/2
Email:         Lan.Nguyen+vip@example.com
```

Inside a JSON string, `-`, `/`, `:`, `+`, and `@` generally require no special escaping. However, when placed inside **URLs**, **Lucene query strings**, or another query syntax, they can carry syntactic meaning.

Therefore, distinguish four contexts:

- **JSON payload:** literal string serialized properly.
- **URL paths:** special characters in path/query parameters must be URL-encoded by the HTTP client.
- **Query DSL JSON:** field values passed as structured JSON data.
- **`query_string`:** parser-interpreted expressions with operators and escaping rules.

Never apply a single “escaping” habit across all four layers.

### 3.3. Whitespace and Unicode Are Also Data

`"AB-001"`, `"AB-001 "`, and `"ab-001"` can represent **three distinct identifiers** when the business contract requires character-exact matching.

Similarly, Unicode can encode visually identical strings with different code point sequences (e.g., precomposed accented characters vs. combining marks). A `keyword` field without a normalizer does not automatically ensure visually identical Unicode strings compare identically.

If business logic wants whitespace, Unicode, casing, or code rules normalized, do so **intentionally** at ingestion or via a secondary search field, and document that policy in the data contract. Avoid silently running `trim` or `lowercase` on every identifier.

## 4. Explicit Mapping for SKUs, Emails, and IDs

Let's create the lab index `identity-search-lab` with an explicit mapping. We keep canonical identifiers as `keyword` without normalizers, while adding a multi-field solely for optional case-insensitive SKU lookup.

```http
PUT /identity-search-lab
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lower_identifier": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword",
        "ignore_above": 256,
        "fields": {
          "ci": {
            "type": "keyword",
            "normalizer": "lower_identifier",
            "ignore_above": 256
          }
        }
      },
      "email": {
        "type": "keyword",
        "ignore_above": 512
      },
      "email_domain": {
        "type": "keyword",
        "normalizer": "lower_identifier"
      },
      "customer_id": {
        "type": "keyword"
      },
      "external_ref": {
        "type": "keyword",
        "ignore_above": 512
      },
      "title": {
        "type": "text",
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

### 4.1. Why This Mapping?

| Field | Type and configuration | Rationale |
| --- | --- | --- |
| `sku` | `keyword`, no normalizer | Preserves exact casing, hyphens, slashes, and leading zeros |
| `sku.ci` | `keyword` multi-field with lowercase normalizer | Case-insensitive SKU search **when policy permits** |
| `email` | `keyword`, no normalizer | Preserves full address including dots, plus signs, casing, and domain |
| `email_domain` | `keyword`, lowercase normalizer | Domain filtering/grouping; parsed and sent by the application |
| `customer_id` | `keyword` | Preserves leading-zero strings without numeric math |
| `external_ref` | `keyword` | Exact matching for partner codes containing special characters |
| `title` | `text` | Word-based search across product names |
| `title.exact` | `keyword` | Exact full-title lookup or sorting when needed |
| `created_at` | `date` | Time filtering, independent of identifiers |

**Do not invent a dedicated `email` field type by writing `"type": "email"`**: Elasticsearch has no built-in `email` field type for indexing email addresses as identifiers. `keyword` is the right choice for full-address exact matching; email syntax validation belongs in the application or ingestion pipeline.

`dynamic: "strict"` catches unmapped fields, but **does not enforce required fields** or validate SKU/email syntax. Business validation is a separate step.

### 4.2. Multi-Fields Do Not Alter `_source`

`sku.ci` is indexed from `sku`'s value; the application **does not send** `sku.ci` as a separate JSON key. Reading `_source` still returns the original `sku`.

```text
_source.sku = "HP-0007/XL"
       |
       +--> sku     = "HP-0007/XL"   (preserved verbatim)
       |
       +--> sku.ci  = "hp-0007/xl"   (lowercased, _source untouched)
```

This lets the application support both lookup modes without mutating the canonical business key.

### 4.3. A Note on `ignore_above`

`ignore_above` caps the string length indexed for that field. Strings exceeding the threshold may **still remain in `_source`, yet not be indexed for that field**. Consequently, the document exists, but a `term` query or aggregation on that field will fail to match the oversized value.

Do not treat `ignore_above` as length-contract validation. Choose limits aligned with real data in the application, setting `ignore_above` generously enough while respecting Lucene term limits and storage cost. Values like `256` and `512` in examples are not mandatory universal standards.

Under dynamic mapping, strings often auto-generate a `.keyword` subfield with a default `ignore_above`; **explicit mappings verified with `_mapping`** are far more reliable when preserving identifiers.

## 5. Indexing Sample Data to Verify Exact Matching

Create three documents with deliberate differences. Emails use example domains, not real user addresses.

```http
PUT /identity-search-lab/_doc/p-1?refresh=wait_for
{
  "sku": "HP-0007/XL",
  "email": "Lan.Nguyen+vip@example.com",
  "email_domain": "example.com",
  "customer_id": "0000001234",
  "external_ref": "PO:VN/2026-0001",
  "title": "Tai nghe Bluetooth chống ồn",
  "created_at": "2026-11-01"
}
```

```http
PUT /identity-search-lab/_doc/p-2?refresh=wait_for
{
  "sku": "hp-0007/xl",
  "email": "lan.nguyen+vip@example.com",
  "email_domain": "example.com",
  "customer_id": "0000001234",
  "external_ref": "PO:VN/2026-0002",
  "title": "Tai nghe Bluetooth màu đen",
  "created_at": "2026-11-02"
}
```

```http
PUT /identity-search-lab/_doc/p-3?refresh=wait_for
{
  "sku": "HP-0008/XL",
  "email": "alerts@SHOP.EXAMPLE",
  "email_domain": "shop.example",
  "customer_id": "0000005678",
  "external_ref": "X+P:100/2",
  "title": "Tai nghe có micro",
  "created_at": "2026-11-03"
}
```

**Why do the first two SKUs differ?** `HP-0007/XL` and `hp-0007/xl` differ only in casing. In the primary `sku` field they remain separate; in `sku.ci`, both share the same lowercase form. If the business **forbids** two codes differing only by case, enforce uniqueness/canonicalization at the source; Elasticsearch mappings do not enforce uniqueness constraints on `sku.ci`.

Verify document count:

```http
GET /identity-search-lab/_count
```

If the index is fresh and all three writes succeeded, the expected count is `3`.

### 5.1. Reading Back Source Data

```http
GET /identity-search-lab/_doc/p-1
GET /identity-search-lab/_doc/p-2
GET /identity-search-lab/_doc/p-3
```

Inspect `_source.sku`, `_source.email`, and `_source.customer_id`. They retain the exact strings written. If an ID already lacks leading zeros in `_source`, the bug occurred in the payload or upstream processing before Elasticsearch received the request.

`refresh=wait_for` supports immediate searchability in the lab. In high-volume Bulk pipelines, design an appropriate refresh strategy rather than forcing refreshes too often.

## 6. `term` Queries: Matching the Exact Value of a Field

To match an exact SKU, use `term` on `sku`:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku": {
        "value": "HP-0007/XL"
      }
    }
  }
}
```

Only **`p-1`** is expected, because `sku` has no normalizer and `p-2` is lowercase.

Searching with lowercase:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku": "hp-0007/xl"
    }
  }
}
```

Only **`p-2`** is expected.

### 6.1. Case-Insensitive Matching via Multi-Field

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku.ci": "HP-0007/XL"
    }
  }
}
```

If the `lower_identifier` normalizer is working, this matches both **`p-1` and `p-2`**. This is an **intentional design choice**, not an exact match under the strict SKU contract.

Define clear boundaries:

- **SKU validation / exact identifier lookup** APIs should query raw `sku` if casing is significant.
- **User-assisted search** APIs can query `sku.ci` when business rules allow folding case.
- Never treat `sku.ci` hits as proof that two SKUs represent the same entity.

### 6.2. Exact Email: Plus Signs Are Part of the Value

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "email": "Lan.Nguyen+vip@example.com"
    }
  }
}
```

Expected: `p-1`. The query below differs in casing before `@`, so it **does not** match `p-1` on the unnormalized field:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "email": "lan.nguyen+vip@example.com"
    }
  }
}
```

Expected: `p-2`. The plus sign inside this JSON string **does not need Query DSL operator escaping** because we are not using the `query_string` parser.

### 6.3. Codes Containing `:` and `/`

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "external_ref": "PO:VN/2026-0001"
    }
  }
}
```

Expected: `p-1`. `external_ref` is `keyword`, so the entire `PO:VN/2026-0001` is indexed as one term. Colons and slashes inside JSON strings do not split the `term` query into separate clauses.

If an application exposes a free-form “query syntax” UI, explicitly specify how the parser handles those characters; **never project `query_string` parser rules onto `term` queries**.

## 7. `terms`, `ids`, and `bool.filter`: Tools for List-Based Lookups

### 7.1. `terms`: A Field Matches Any Value in a List

```http
GET /identity-search-lab/_search
{
  "query": {
    "terms": {
      "sku": [
        "HP-0007/XL",
        "HP-0008/XL"
      ]
    }
  }
}
```

Expected results: `p-1` and `p-3`. `p-2` does not match because the list uses case-sensitive values against the raw field.

`terms` does not search for “words inside an SKU”; it checks whether the field's term belongs to **a specific set**. For very large ID lists, check term-count limits and request overhead on your Elasticsearch version; never push millions of IDs into an unbounded request.

### 7.2. `ids`: Looking Up by Elasticsearch `_id`

Lab documents have `_id` values `p-1`, `p-2`, and `p-3`. When `_id` values are known:

```http
GET /identity-search-lab/_search
{
  "query": {
    "ids": {
      "values": ["p-1", "p-3"]
    }
  }
}
```

Expected results: `p-1` and `p-3`.

**Do not confuse `_id` with `customer_id` or `sku`:**

- `_id` is the document identifier inside an Elasticsearch index, used for Index/Get/Update/Delete operations.
- `sku` is the business product code.
- `customer_id` is a customer identifier stored in `_source` and its own mapping field.

Two documents can easily share the same `customer_id` while having distinct `_id` values. Elasticsearch does not set `_id = sku` unless the application explicitly adopts that convention.

### 7.3. `bool.filter`: Combining Mandatory Conditions

Example: find products belonging to customer `0000001234` with exact SKU `HP-0007/XL`:

```http
GET /identity-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "customer_id": "0000001234"
          }
        },
        {
          "term": {
            "sku": "HP-0007/XL"
          }
        }
      ]
    }
  }
}
```

Expected: only `p-1`. Both filters must match, and neither participates in BM25 relevance scoring.

When also searching product titles by keywords, combine `must` on the `text` field with `filter` on `keyword` fields:

```http
GET /identity-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "customer_id": "0000001234"
          }
        }
      ]
    }
  }
}
```

This keeps **two distinct semantics separate**: relevance-scored full-text search on `title` and exact filtering on IDs. For sensitive data, filtering by customer ID in the query **does not replace access control**; the server must authenticate identity and enforce authorized scope.

## 8. Emails: Do Not Normalize Whole Addresses by One Provider's Rules

An email address typically follows:

```text
local-part@domain
Lan.Nguyen+vip@example.com
^^^^^^^^^^^^^^ ^^^^^^^^^^^
local-part     domain
```

The two parts obey different rules and carry different implications.

### 8.1. Domains Are Generally Case-Insensitive

The domain part follows DNS naming rules and is generally case-insensitive. Thus `EXAMPLE.COM` and `example.com` can be normalized to a shared representation when used as a **domain grouping key**.

In the lab, the application populates a separate `email_domain` field parsed/normalized at ingest:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "email_domain": "EXAMPLE.COM"
    }
  }
}
```

With the `lower_identifier` normalizer, the query is expected to match `p-1` and `p-2`. Normalizers do not extract domains from `email` automatically; `email_domain` must be supplied by the application or an ingest pipeline.

Internationalized domains involve IDNA/Punycode conventions and dedicated validation. A `lowercase` normalizer alone does not address full internationalized domain canonicalization.

### 8.2. Local-Parts Have No Safe Universal Canonical Rule

The part before `@` has several common pitfalls:

- According to email standards, case sensitivity in the local-part can be meaningful, though many mail servers treat it case-insensitively in practice.
- Plus tags like `+vip` act as aliases for some providers, but are **not** universally supported across all mail servers.
- Dots in local-parts are ignored by certain providers, yet you **cannot** strip dots across all email addresses arbitrarily.
- Two addresses differing only in local-part are not guaranteed to belong to the same person or mailbox.

Accordingly, if the goal is **preserving user-provided emails**, store `email` verbatim and use `term` for exact lookups. If case-insensitive login, deduplication, or email verification is needed, establish explicit business rules, verify ownership through proper flows, and never treat a normalizer as identity verification.

### 8.3. Do Not Mix Display Email, Search Email, and Verified Email

An extended model can separate:

```json
{
  "email_original": "Lan.Nguyen+vip@example.com",
  "email_domain": "example.com",
  "email_verified": true
}
```

If an application genuinely needs a canonical account key, derive it via a **governed policy** rather than blindly lowercasing or stripping plus tags and dots. Above all, never treat a string match on an email address as proof that the requester owns that inbox.

### 8.4. Protecting Emails as Personal Data

Email queries can leak into logs, telemetry, and debugging tools. Ensure you:

- Enforce HTTPS, authentication, and strict index read permissions.
- Avoid logging raw email addresses in application logs, slow logs, or error reports.
- Return only `_source` fields needed by the UI; enforce data minimization and retention limits.
- Never use email values as credentials or secret tokens.
- Never place real personal emails into examples, public screenshots, or shared labs.

Excluding email via `_source` filtering only restricts **that response's payload**; it does not replace security/field-level permissions and does not delete stored data.

## 9. Why Avoid `query_string` for Free-Form Identifier Input?

Distinguish two approaches in Elasticsearch:

1. **Structured Query DSL:** e.g., `term` passing the value as a JSON string.
2. **Parser-driven query syntax:** e.g., `query_string` using operators for fields, boolean logic, phrases, wildcards, parentheses, etc.

`query_string` is powerful for advanced search bars, but treats certain characters as syntax. An SKU containing `:`, `/`, `+`, `-`, or parentheses may require parser-specific escaping.

Never build queries from user input via string concatenation:

```text
query = "sku:" + userInput
```

If `userInput = "HP-0007/XL"`, the parser may interpret punctuation unexpectedly; if input contains operators, users can accidentally or maliciously alter query semantics.

Cleaner alternative:

```json
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

The application uses a JSON serializer or client builder to pass the value strictly as a string. This cleanly separates **data** from **query syntax** and prevents string-concatenation bugs. Still validate input length, allowlisted query fields, and access permissions.

### 9.1. When Is `query_string` Appropriate?

When a product **intentionally** provides an advanced search syntax for power users querying multiple fields with operators. In that case, enforce controls over:

- Allowlisted searchable fields.
- Expression length and complexity.
- Escaping and validation per query parser rules.
- Potentially expensive pattern operators.
- Clear syntax error reporting.

Never reach for `query_string` merely to look up **a single intact SKU or email**.

## 10. When Partial Code Lookup Is Needed: Separate It from Exact Match

Sometimes users only recall the prefix `HP-` or the substring `0007` of an SKU. That is a different requirement from exact key lookup.

### 10.1. Prefix Lookup

```http
GET /identity-search-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-"
      }
    }
  }
}
```

On the case-sensitive `sku` field, prefix `HP-` matches `p-1` and `p-3`, not `p-2`. If case-insensitivity is desired, querying `sku.ci` (or using `case_insensitive` where supported by query/version) must be tested explicitly.

`prefix` queries match **the start of the string**, not substrings in the middle.

### 10.2. `wildcard` and `regexp`: Flexible but Expensive

```http
GET /identity-search-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "*0007*"
      }
    }
  }
}
```

A leading `*` wildcard can force Elasticsearch to scan many terms, spiking CPU/latency and potentially being blocked by expensive-query safeguards. Never enable it by default for all requests on large datasets.

For large identifier catalogs requiring **frequent substring/pattern search**, evaluate the `wildcard` field type, n-gram strategies, or secondary index patterns compatible with your version and workload. These carry distinct indexing, storage, and verification costs.

### 10.3. Fuzzy Search Is Not Identifier Verification

If a user mistypes one character in an SKU, a fuzzy query can offer **suggestions**. However, suggesting a close match does not verify it is the exact code the user intended.

Keep four concepts distinct:

- **Exact lookup:** confirms the exact character sequence exists.
- **Autocomplete/prefix:** assists typing when only the beginning is entered.
- **Fuzzy suggestion:** proposes near matches that could belong to a different item.
- **Authorization:** checks whether the user may view that item/order, completely independent of how the code was found.

Especially for order IDs, accounts, or API keys, never silently auto-correct a typo and execute an action on the user's behalf.

## 11. Sorting and Aggregations on Identifiers

Because `keyword` fields typically maintain doc values, they support grouping and lexicographical sorting when needed.

Count documents by email domain:

```http
GET /identity-search-lab/_search
{
  "size": 0,
  "aggs": {
    "by_domain": {
      "terms": {
        "field": "email_domain",
        "size": 20
      }
    }
  }
}
```

On the sample data, `example.com` is expected to have 2 documents and `shop.example` 1 document.

Sort by SKU:

```http
GET /identity-search-lab/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "sku": {
        "order": "asc"
      }
    }
  ]
}
```

**Note:** sorting on `keyword` does not sort “by the numeric portion of the SKU”. For codes like `A-2` and `A-10`, lexicographical order differs from numeric order. If numeric sorting is required, maintain a **dedicated sort-key field** derived from business data while keeping the raw SKU intact as the identifier.

### 11.1. Aggregations Do Not Replace Unique Constraints

If an SKU appears in two documents, a `terms` aggregation can report `doc_count = 2`. Elasticsearch does not reject duplicate `sku` field values automatically unless the application enforces appropriate ID/validation contracts.

To prevent duplicate SKUs at the data layer, enforce an identifier contract and consistent write strategy, potentially mapping business keys to `_id` alongside optimistic/application-level conflict handling. Never treat `keyword` as an RDBMS unique index.

### 11.2. High Cardinality and Resource Cost

Email and external reference fields typically have high cardinality, often approaching the total document count. Running `terms` aggregations over millions of unique emails consumes significant resources, produces useless buckets, and risks exposing sensitive data if uncontrolled.

Aggregate only on identifiers with genuine analytical value; `email_domain` has much lower cardinality and is usually a better target than full email addresses. When aggregating customer identifiers, apply privacy controls and masking/rounding per data policy.

## 12. Pitfalls of Dynamic Mapping and Automatic Detection

Without explicit mappings, Elasticsearch infers types from the first document it sees:

- Strings are typically mapped as `text` with a `.keyword` subfield.
- Date-looking strings may be mapped as `date` if `date_detection` and formats match.
- Numeric-looking strings may be affected if `numeric_detection` is enabled.
- JSON numbers are mapped as numeric types, not identifiers.
- A mapping inferred from the first document may break future query requirements.

Example payload:

```json
{
  "external_ref": "2026-11-29",
  "customer_id": "0000001234",
  "sku": "HP-0007/XL"
}
```

`external_ref` happens to look like a date, yet it may be a **version tag or partner code** that must remain verbatim. If dynamic date detection maps it as `date`, Elasticsearch alters its query semantics even though the input was a JSON string.

To protect your identifier contract:

1. Create indices or index templates with explicit mappings for critical fields **before ingesting**.
2. Declare `keyword` for SKUs, emails, IDs, and external references.
3. Send JSON strings from the source, not numbers.
4. Verify `GET /<index>/_mapping` after index creation.
5. If documents contain dynamic metadata sections, configure `dynamic` policies on sub-objects carefully to prevent mapping explosion.

### 12.1. Do Not Confuse `"2026-11-29"` with Temporal Data

A single document can contain both:

```json
{
  "reference_code": "2026-11-29",
  "created_at": "2026-11-29"
}
```

Both have identical JSON input strings, yet:

- `reference_code` needs `keyword` to preserve the exact code.
- `created_at` needs `date` for range queries and temporal math.

**Field types are dictated by business semantics, not string appearance.**

## 13. Checking the System via API Before Blaming the Query

If a `term` query fails to find a code you “clearly see in the document”, inspect layers in order.

### Step 1 — Verify the Document and `_source`

```http
GET /identity-search-lab/_doc/p-1
```

Inspect exact `sku`, `email`, and `customer_id` values. Check casing, leading zeros, punctuation, whitespace, and JSON type sent.

### Step 2 — Inspect Mappings and Index Settings

```http
GET /identity-search-lab/_mapping
GET /identity-search-lab/_settings
```

Verify field types, multi-fields, normalizers, and `ignore_above`. If `sku` turned out to be `text` instead of `keyword`, check how the index was created.

### Step 3 — Use the Analyze API If Suspecting an Analyzer/Normalizer

```http
POST /identity-search-lab/_analyze
{
  "field": "sku",
  "text": "HP-0007/XL"
}
```

For `keyword` without a normalizer, expect one token holding the exact string. Compare with:

```http
POST /identity-search-lab/_analyze
{
  "field": "sku.ci",
  "text": "HP-0007/XL"
}
```

Expect one lowercased token `hp-0007/xl`. If output differs, inspect live mappings/settings and actual input.

### Step 4 — Test with a Minimal Query

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Do not immediately stack `bool`, `must_not`, ranges, or tenant filters before confirming the base field matches on its own.

### Step 5 — Check Whether the Field Was Not Indexed

`ignore_above`, `index: false`, or unmapped fields under `dynamic: false` can leave a value visible in `_source` yet unsearchable as an indexed term. A field can also be skipped on type error under `ignore_malformed` where enabled; check `_ignored` or related metadata if present.

### Step 6 — Confirm Refresh and Query Scope

Right after an Index API write, a document may not appear in `_search` until a refresh occurs. `GET /index/_doc/id` and `_search` use different read paths; do not assume an immediate miss means a broken mapping.

Also verify you are querying the right index/alias, check for extra document-type/tenant filters, and look for unhealthy shards.

### Step 7 — Check Per-Item Errors in Bulk Writes

When ingesting via `_bulk`, an HTTP 200 response can still report `errors: true` with mapping/field errors inside `items`. Checking only the HTTP status code can trick you into believing documents were indexed when writes actually failed.

## 14. Data Normalization: Preserve Verbatim or Create a Secondary Key?

Three common strategies:

| Strategy | Stored data | Benefits | Risks / trade-offs |
| --- | --- | --- | --- |
| **Strictly preserve verbatim** | `sku`/`email` exactly as sent | Exact traceability, zero information loss | User queries must follow the exact contract |
| **Normalize at source** | Identifier transformed prior to write | Every layer shares one canonical value | Original value cannot be recovered unless stored separately |
| **Preserve original + secondary search field** | Raw `sku` and `sku.ci`, or a separate canonical field | Preserves ID while supporting flexible lookups | More storage/mapping complexity; requires clear semantics for the secondary field |

**Practical recommendation:** for identifying keys, preserve the original value. When case-insensitive search is needed, add a secondary field or dedicated lookup key while preventing callers from falsely assuming two normalized matches represent the same entity.

### 14.1. Do Not Blindly Normalize Full Email Addresses

Lowercasing an entire email address via a normalizer can be convenient for some account systems, but is unsafe as a universal rule. Define policies based on email providers and user verification workflows first.

Extracting `email_domain` into a separate field is usually an independent, cleaner requirement, while keeping raw `email` for contact or auditing within security policy limits.

### 14.2. Never Silently Alter Business Keys in Preprocessing

Operations such as:

```text
stripNonDigits("000-123")  -> "000123"
toLowerCase("AbC-01")      -> "abc-01"
removePlusTag("a+b@x.com") -> "a@x.com"
```

can be useful **when business rules explicitly define them as equivalent**, yet can also introduce key collisions. Never turn them into automatic utilities applied silently to every identifier.

## 15. Existing Indices with Data: Mapping Changes Require a Migration Workflow

If `sku` is currently `text` and the application needs exact lookup, you cannot simply send a request changing `type` from `text` to `keyword` expecting Lucene to rewrite already-indexed data.

A safe approach:

```mermaid
flowchart LR
  A["products-v1: old mapping"] --> B["Design new mapping"]
  B --> C["Create products-v2"]
  C --> D["Controlled reindex + transform"]
  D --> E["Verify counts/IDs/term queries"]
  E --> F["Switch alias, monitor, rollback plan"]
```

Steps:

1. Audit old mappings, raw data, fields that lost leading zeros, and upstream ID rules.
2. Create a new index with appropriate `keyword`/multi-field definitions.
3. Migrate data and fix malformed fields in the application or an ingest pipeline.
4. Verify `_source`, exact codes, document counts, term queries, and uniqueness logic.
5. Sync writes occurring during migration; `_reindex` does not provide full CDC/dual-write mechanics automatically.
6. Cut over read/write aliases per plan while maintaining a rollback path for an appropriate window.

Example `_reindex` call, used only once source and destination are properly prepared:

```http
POST /_reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

If an ID already lost leading zeros at ingestion time, `_reindex` **cannot magically reconstruct the original string**. Recover canonical values from the authoritative source system or verified business rules.

### 15.1. Adding a Multi-Field Does Not Backfill Old Documents

Some mapping updates allow adding a new multi-field, but **do not reindex existing documents' values** into the new subfield. For historical documents to be searchable via the new subfield, run an appropriate reprocess/reindex workflow.

Never apply schema changes directly on production before evaluating resources, duration, and write synchronization.

## 16. Implementation with Java and Spring Data Elasticsearch

Java applications should model business IDs as `String` even when they contain only digits. Example record:

```java
public record ProductSearchDocument(
    String sku,
    String email,
    String emailDomain,
    String customerId,
    String externalRef,
    String title
) {}
```

In Spring Data Elasticsearch, basic fields can be annotated along these lines:

```java
@Document(indexName = "identity-search-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Keyword)
    private String email;

    @Field(type = FieldType.Keyword)
    private String emailDomain;

    @Field(type = FieldType.Keyword)
    private String customerId;

    @Field(type = FieldType.Keyword)
    private String externalRef;

    @Field(type = FieldType.Text)
    private String title;

    // Constructors, getters/setters per application design.
}
```

**Note:** these annotations illustrate field types, **not** the full normalizer settings or `sku.ci` multi-field from Section 4. Depending on your Spring Data Elasticsearch version, provide extra mapping/settings via the appropriate configuration mechanism and verify the live server mapping after initialization.

### 16.1. Explicit Query Builders Over String Concatenation

At the service layer, expose clear contracts:

```text
findByExactSku(sku: String)
    -> term query on field "sku"

findBySkuIgnoringCase(sku: String)
    -> term query on field "sku.ci"

findByExactEmail(email: String)
    -> term query on field "email"

findByCustomerId(customerId: String)
    -> term query on field "customer_id"
```

These methods illustrate the design contract and **are not built-in SDK APIs**. Use your client version's typed builders and serializers to pass strings strictly as data, avoiding manual query-syntax concatenation.

### 16.2. Testing Data Preservation Across All Layers

An integration test suite should verify:

- JSON serialization does not turn `"0000001234"` into a number.
- The HTTP client preserves `+`, `/`, and `:` inside JSON strings.
- `sku` and `email` mappings are `keyword` without normalizers.
- `term` on `sku` distinguishes `HP-0007/XL` from `hp-0007/xl`.
- `term` on `sku.ci` folds case intentionally.
- `email_domain` is parsed/normalized properly rather than inferred from a text field.
- `_source` returns original values; secondary fields are never mistaken for canonical keys.
- Queries never expand a user's access beyond authorized scope.
- Index template/mapping changes are re-tested with Unicode and special characters.

## 17. Hands-On Exercises and Decision Scenarios

### Exercise A — Distinguishing Numeric Data from Identifiers

Given these values:

```text
000042
2026-11-29
0123-456
18
99999999999999999999
```

Decide which should be `keyword` and which could be `integer/long` or `date` **once business semantics are known**. Why is string appearance alone insufficient?

### Exercise B — Exact vs. Case-Insensitive

Using lab documents `p-1` and `p-2`, write and execute:

1. `term` on `sku` with `HP-0007/XL`.
2. `term` on `sku` with `hp-0007/xl`.
3. `term` on `sku.ci` with `HP-0007/XL`.

Compare hit counts and explain why you cannot infer that two SKUs represent the same entity solely from the third query's results.

### Exercise C — Email

An application receives:

```text
Lan.Nguyen+vip@example.com
lan.nguyen+vip@example.com
Lan.Nguyen@example.com
```

Explain:

- Which addresses does `term` on raw `email` distinguish?
- Can `+vip` be stripped automatically to merge accounts? Why or why not?
- Why is filtering by `email_domain=example.com` a separate operation?
- What is required to verify a user genuinely owns an email address?

### Exercise D — Diagnosing a Zero-Hit Search

You see `_source.customer_id = "00000123"`, yet a `term` query for `123` returns zero hits. List the verification steps and explain why this can actually be **correct behavior** when IDs must stay verbatim.

Then consider the reverse: `_source` already contains `"123"` from ingestion. Can a mapping change restore the leading zeros?

### Exercise E — Partial SKU Lookup

A customer support tool needs to look up codes starting with `HP-` and occasionally only remembers `0007`.

Propose:

1. Exact lookup for full codes.
2. Prefix lookup for codes starting with `HP-`.
3. A suitable substring lookup strategy if the catalog is very large.
4. Resource safeguards to keep leading `*` wildcards from degrading the cluster.
5. Safeguards preventing near-match suggestions from being treated as product identity verification.

### Exercise F — Migration

A legacy index used dynamic mapping, creating `sku` as `text` with a `sku.keyword` subfield. The system must migrate to an explicit `keyword` `sku` field plus case-insensitive lookup via `sku.ci`.

Plan creating the new index, reindexing, checking leading zeros, verifying term queries, handling concurrent writes, and cutting over aliases. Note what cannot be recovered if prior payloads were already corrupted.

### Review Questions

1. Why is `keyword` better suited than `text` for exact SKU lookup?
2. How does `term` on `keyword` differ in purpose from `match` on `text`?
3. Can leading zeros lost from a JSON number be restored via mapping alone?
4. Do `+` and `:` inside a JSON string require `query_string` escaping when using `term`?
5. Do `_id` and `customer_id` share the same identifier scope?
6. If a normalizer changes casing, does `_source.sku` change?
7. Do email domains and email local-parts share the same comparison rules?
8. Why can `terms` aggregations on raw emails be risky and unnecessary?
9. Can a string exceeding `ignore_above` remain in `_source` yet be unsearchable?
10. When should you use `prefix`, `wildcard`, `ids`, or `term`?
11. Why do mappings not enforce unique constraints on `sku`?
12. When adding a new multi-field to an existing index with data, what is needed so old documents become searchable on the new field?

**Remember:** SKUs, email addresses, and identifier strings are **identifying values**, not prose to be split into words by default. Keep them as **JSON strings**, map them as **`keyword`**, query them with **`term`/`terms`/`ids`** per intent, and separate auxiliary normalized fields only when genuinely needed. Preserving characters, leading zeros, casing, and email structure is a data contract requirement; search flexibility must never silently mutate business identity.
