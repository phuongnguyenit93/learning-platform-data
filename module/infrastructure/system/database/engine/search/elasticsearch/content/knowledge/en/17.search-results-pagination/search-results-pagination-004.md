# Highlighting and limits when highlighting search results

## Lesson objectives

In the **Search Results and Pagination** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, the Search API does not just return matching documents—it can also return text snippets highlighting the query-matching portions. This feature is called **highlighting**. It helps the UI show users why a result appeared and where the keywords appear in the content.

Highlighting carries its own processing costs and limits. If you request too many fields, too many fragments, or highlight very long text, Search responses can become large and consume more CPU/memory than expected. If snippets are rendered unsafely, HTML content from documents can also introduce security vulnerabilities in the UI.

After this lesson, you can:

1. Enable highlighting via the `highlight` section of the Search API and read the fragment array in the response.
2. Distinguish three common highlighters: `unified`, `plain`, and `fvh`.
3. Configure `fragment_size`, `number_of_fragments`, `no_match_size`, and fragment ordering.
4. Customize `pre_tags`, `post_tags`, `encoder`, and boundary scanners.
5. Understand `require_field_match`, `highlight_query`, and `matched_fields`.
6. Choose appropriate mappings for highlighters, especially when using the Fast Vector Highlighter.
7. Limit hits, fields, fragments, and analyzed character counts to protect latency and response size.
8. Handle snippets safely in Java/Spring Data Elasticsearch applications.

This lesson uses the REST API in Kibana Dev Tools. Highlighter defaults and supported details can vary by Elasticsearch version; verify on your target cluster before deploying.

## 1. What is highlighting?

### 1.1. From query to highlighted text snippets

Suppose a user searches for:

```text
Elasticsearch highlighting
```

A document has the content:

```text
Elasticsearch provides highlighting so a search interface can show
where matching terms occur in the original document.
```

The Search API can return a text snippet with tags wrapping the portions recognized as matches:

```html
<em>Elasticsearch</em> provides <em>highlighting</em> so a search
interface can show where matching terms occur in the original document.
```

The UI can use the tags to color or bold matching phrases. Highlighting is presentation metadata attached to a hit; it does not modify the original document and does not decide whether the document is returned.

### 1.2. Highlight is not a separate query

A Search request can contain:

- `query`: decides which documents are returned.
- `sort`: decides hit order.
- `from`/`size` or `search_after`: decides the result page.
- `highlight`: requests generating fragments from each hit's fields.

Example:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {}
    }
  }
}
```

The `query` section finds documents; the `highlight` section requests snippets for the `body` field. If you omit `highlight`, the same hits are returned, just without highlight fragments in the response.

### 1.3. Where does the highlight response appear?

The response may contain:

```json
{
  "hits": {
    "hits": [
      {
        "_id": "a01",
        "_source": {
          "title": "Elasticsearch highlighting",
          "body": "Elasticsearch provides highlighting for search results."
        },
        "highlight": {
          "body": [
            "<em>Elasticsearch</em> provides <em>highlighting</em> for search results."
          ]
        }
      }
    ]
  }
}
```

Note:

- `highlight` sits on each hit, at the same level as `_source` and `_score`.
- Each highlighted field usually returns an array of fragments.
- A fragment is a tagged text snippet; it is not an update to `_source`.
- If a field has no matching passages or lacks sufficient data to highlight, that field may be omitted from the `highlight` object.
- Do not assume every hit has the same number of fragments.

### 1.4. Highlighting does not replace application snippet logic

Highlighting is suited to showing users where matching terms occur. If the product needs an editorial summary, an AI-generated preview, or a business-structured excerpt, that is separate logic.

Do not use highlight fragments as a content summary. A highlighter prioritizes areas with term/query matches and does not understand the full topic or meaning of a document.

## 2. Highlighter types

Elasticsearch provides three common highlighter types: `unified`, `plain`, and `fvh` (Fast Vector Highlighter).

| Type | Characteristics | Stored mapping/data required | When to consider |
|---|---|---|---|
| `unified` | Default highlighter; combines suitable term/offset information to build fragments and supports many query types | Can use postings offsets, term vectors, or fallback depending on field/mapping | First choice for most use cases |
| `plain` | Builds a small in-memory index per document/field and re-runs the query to locate positions | Usually needs source text; does not require term vectors | Small fields, few hits/fields, compatibility control |
| `fvh` | Fast Vector Highlighter, leverages term vectors with positions and offsets | Field must have `term_vector: with_positions_offsets` | Suitable corpus/fields where term vector storage cost is accepted |

### 2.1. Unified Highlighter

`unified` is the default choice if `type` is not specified. It is designed to support modern query types, score fragments by relevance, and leverage information already stored in the index whenever possible.

Example:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "unified"
      }
    }
  }
}
```

Unified can use postings offsets when the field is indexed with offsets, term vectors if present, or re-analyze content appropriately. Therefore, you do not need to enable term vectors on every field by default just to use highlighting.

**Recommendation:** start with `unified`, measure latency, and inspect fragments on real data before switching to another highlighter.

### 2.2. Plain Highlighter

`plain` uses a small in-memory index per document/field to locate matching regions. Because it must re-run the query during highlighting, it can consume more CPU when there are many hits, many fields, or large documents.

Example:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "plain",
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

Plain can be useful in small scenarios or when its specific behavior is required, but do not pick it merely because the name "plain" sounds simple. Benchmark with realistic hit counts and text lengths.

Some options like `fragmenter` apply specifically to the plain highlighter. Do not copy every plain option into `unified`/`fvh` assuming they have the exact same effect.

### 2.3. Fast Vector Highlighter (FVH)

FVH uses term vectors to locate positions and offsets. The field must store at least:

```json
{
  "body_fvh": {
    "type": "text",
    "term_vector": "with_positions_offsets"
  }
}
```

Example query:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body_fvh": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body_fvh": {
        "type": "fvh",
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

The advantage is that the highlighter can use term vectors to locate positions quickly, especially in long fields or scenarios designed for FVH. In exchange, term vectors increase index size and ingest cost.

Do not enable `term_vector` on all text fields without a clear need. Enable it only on fields requiring FVH or term-vector-dependent features, and measure index size.

### 2.4. Choosing a highlighter by need

| Scenario | Starting point |
|---|---|
| Standard search needing default snippets | `unified` |
| Small fields, few hits, testing plain behavior | `plain` |
| Long fields with pre-designed term vectors | `fvh` |
| Queries with phrases, synonyms, or complex structures | Try `unified` first, verify results |
| Need to save index storage | Avoid enabling term vectors just for highlighting; try `unified` |
| Need to control cost on large responses | Limit hits/fields/fragments before switching highlighters |

No highlighter automatically makes the search query faster. Highlighters process hit presentation and carry their own overhead.

## 3. Basic Highlight API configuration

### 3.1. Specifying fields to highlight

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "title": {},
      "body": {}
    }
  }
}
```

`fields` is an object mapping field names to highlight. Each field can have its own configuration. Specify only the fields the UI actually displays rather than using broad wildcards across all text fields.

### 3.2. Fragment size

`fragment_size` sets the target size of each fragment in characters:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 90
      }
    }
  }
}
```

Actual sizes can vary because the highlighter selects word/sentence boundaries or needs to enclose the match region. Do not treat `fragment_size` as a hard byte limit on the response.

### 3.3. Number of fragments

`number_of_fragments` specifies the maximum number of fragments desired for the field:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 100,
        "number_of_fragments": 3
      }
    }
  }
}
```

This limit directly impacts response size. If only one snippet is needed, set `1`. If you want multiple snippets so users can see several relevant spots, pick a small number suited to the UI.

When `number_of_fragments` is `0`, the highlighter returns the entire field instead of splitting it into fragments. In that case `fragment_size` no longer acts as a fragment limit.

### 3.4. Fragment order

You can sort fragments by score:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 100,
        "number_of_fragments": 3,
        "order": "score"
      }
    }
  }
}
```

`order: "score"` requests higher-scoring fragments first. If score ordering is unnecessary, leave the default document position order. Choose based on UX: one best snippet usually fits result cards; multiple fragments in document order can help with longer reading views.

### 3.5. No match size

`no_match_size` requests returning a snippet from the beginning of the field when the field has no matching fragments:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false,
        "no_match_size": 80
      }
    }
  }
}
```

In this example, the query matches `title`; the highlighter is allowed to inspect `body` even though the query did not target `body` directly. If `body` contains no matching terms, `no_match_size` can return the start of `body` with the target length.

A no-match fragment is not query-matched content. The UI should distinguish highlighted fragments from fallback previews if the product experience requires it.

## 4. Customizing tags and HTML encoding

### 4.1. Pre tags and post tags

By default, Elasticsearch typically wraps matched regions in `<em>` and `</em>`. You can substitute other tags:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "pre_tags": ["<strong class=\"hit\">"],
    "post_tags": ["</strong>"],
    "fields": {
      "body": {}
    }
  }
}
```

Tags are added around match regions inside fragments. If multiple tags are specified, the highlighter may choose tags by corresponding priority/order; do not rely on tag ordering to convey fixed business semantics.

### 4.2. HTML encoder

Document content may contain HTML characters like `<`, `>`, `&`, or even user-supplied markup. If the application inserts snippets directly into HTML without encoding, there is an XSS risk.

You can instruct the highlighter to encode text content:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "encoder": "html",
    "pre_tags": ["<mark>"],
    "post_tags": ["</mark>"],
    "fields": {
      "body": {}
    }
  }
}
```

With `encoder: "html"`, source content is HTML-encoded before returning fragments, while the configured tags are used as highlight wrappers.

**Do not disable frontend escaping just because Elasticsearch added tags.** Clearly agree on which responses may contain trusted HTML and use safe rendering/sanitization mechanisms. If the frontend uses a framework that auto-escapes HTML, handle wrappers under an explicit policy that preserves highlights without executing markup from documents.

### 4.3. Use only application-controlled tags

Do not take `pre_tags` or `post_tags` directly from untrusted input. Do not let users supply arbitrary HTML snippets to be spliced into highlights. Use a fixed set of tags like `<mark>` or `<em>` and keep source content encoded.

### 4.4. Example of HTML characters in a document

Suppose the original content is:

```text
Elasticsearch uses <em> as an example tag & stores text.
```

When the HTML encoder is enabled, characters in the source are encoded to display as plain text; the application-configured highlight wrappers still mark matching words. This prevents confusing tags present in the content with tags inserted by the highlighter.

## 5. Controlling fragment boundaries

### 5.1. Boundary scanner

Highlighters can select fragment boundaries based on characters, words, or sentences:

| Value | Boundary selection |
|---|---|
| `chars` | By character boundary / suitable cut length |
| `word` | Attempts to avoid cutting mid-word |
| `sentence` | Prefers sentence boundaries |

Example:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 140,
        "number_of_fragments": 2,
        "boundary_scanner": "sentence",
        "boundary_scanner_locale": "en-US"
      }
    }
  }
}
```

`boundary_scanner_locale` is the locale used when choosing word/sentence boundaries. For Vietnamese, test results on real content because sentence splitting, punctuation, and compound words can differ across languages and tokenizers.

Not all highlighters support every boundary option identically. Check documentation for your exact version and validate/search on fixtures before deploying to production.

### 5.2. Fragment size is not word count

`fragment_size` is measured in characters, not tokens or word count. A 100-character fragment can contain few words if there are long words, URLs, or technical codes; conversely, it can contain many short words.

If the UI needs a word-count limit, the application may need additional presentation handling, while keeping tags intact and ensuring it never splits inside a tag pair.

### 5.3. Fragment offset and full-field mode

In some cases, you may need the entire field or control over where fragments start. `number_of_fragments: 0` requests returning the full field. This is convenient for short fields like `title`, but dangerous for long `body` fields because responses can become huge.

Do not use full-field highlighting for long content merely to avoid snippet design. Limiting fragments is usually better suited to search result pages.

## 6. Controlling which fields get highlighted

### 6.1. Require Field Match

`require_field_match` typically defaults to `true`. When true, the highlighter only highlights a field if the query has a condition targeting that field.

Example where the query targets `title` while highlighting `body`:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": true
      }
    }
  }
}
```

With `require_field_match: true`, `body` may not be highlighted because the query only targeted `title`.

If set to `false`:

```json
{
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false
      }
    }
  }
}
```

The highlighter can evaluate the query's terms against `body`, even when the original query targeted a different field. Use this only when cross-field highlighting fits the user experience and will not confuse users about why the document was returned.

### 6.2. Highlight Query

`highlight_query` lets you specify a separate query for generating highlights. This is useful when search logic and highlight logic need to differ, such as when the main query uses rescoring or an extra condition only meant for highlighting.

Example where the main query matches one term:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "highlight_query": {
          "match_phrase": {
            "body": "Elasticsearch highlighting"
          }
        }
      }
    }
  }
}
```

Hits are still determined by the main query `match body: Elasticsearch`. Highlighting uses only `highlight_query` to choose text regions to mark; it does not alter the hit set.

If the highlight query omits relevant parts of the main query, a hit can be returned without highlight fragments. When adding a separate highlight query, consider combining the conditions you want highlighted rather than accidentally dropping main terms.

### 6.3. Matched Fields

When content is indexed across multiple multi-fields (e.g., an original field and a stemmed field), you may need to highlight one field using matches from multiple related fields.

Conceptual mapping example:

```json
{
  "properties": {
    "body": {
      "type": "text",
      "fields": {
        "stemmed": {
          "type": "text",
          "analyzer": "english"
        }
      }
    }
  }
}
```

A highlight configuration can use `matched_fields` to combine matches from the base field and subfield:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body.stemmed": "running"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "matched_fields": ["body", "body.stemmed"],
        "type": "unified"
      }
    }
  }
}
```

`matched_fields` is especially useful for multi-fields sharing the same content with different analyzers. Verify support for your highlighter and specific mapping; the target source field must be able to supply suitable text/offsets to generate fragments. Do not group fields with different contents into `matched_fields` just to inflate matches.

## 7. Highlighting with nested fields and multi-fields

### 7.1. Nested fields

If documents contain nested objects, highlighting child fields requires the proper path and a `nested` query to select parent documents by nested conditions.

Example query:

```http
GET /products/_search
{
  "query": {
    "nested": {
      "path": "reviews",
      "query": {
        "match": {
          "reviews.comment": "Elasticsearch"
        }
      },
      "inner_hits": {
        "highlight": {
          "fields": {
            "reviews.comment": {}
          }
        }
      }
    }
  }
}
```

With nested data, `inner_hits` can carry highlight information for matching nested documents. This differs from highlighting parent-level fields; response structure and paths must be handled accordingly in the application.

### 7.2. Multi-fields

A `text` field `title` and a `keyword` field `title.keyword` serve two purposes:

- `title`: full-text queries and term highlighting.
- `title.keyword`: exact match, sorting, and aggregations.

Typically you highlight text on `title`. Do not expect a `keyword` subfield to provide token-level highlighting like an analyzed `text` field.

### 7.3. Highlighting multiple fields

You can request multiple fields:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "Elasticsearch highlighting",
      "fields": ["title", "summary", "body"]
    }
  },
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 100,
        "number_of_fragments": 1
      },
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

Each field can have its own limits. Avoid highlighting multiple long fields if the UI only renders one snippet. Returned data grows with hit count, field count, and fragment count.

## 8. Limits and performance impact

### 8.1. Highlighting runs only for returned hits

Highlights are generated for the hits in the Search response, not for every document matching the query. `size` limits the hits on the page; therefore, limiting hit count is also a way to control highlight cost.

Example:

```http
GET /articles/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 1
      }
    }
  }
}
```

With 10 hits and one fragment per hit, the response has at most roughly 10 fragments for that field (each hit may have fewer or none). Raising `size` to 100 and highlighting 5 fields can produce hundreds of fragments.

### 8.2. Limiting the number of fields

Highlight only fields that need to be displayed:

- `title` if result cards only show titles.
- `summary` if a short description snippet is needed.
- `body` if the detail/search view needs content snippets.

Do not use wildcards across all text fields in an index without a reason. Documents can contain many large fields, nested objects, or externally ingested content.

### 8.3. Limiting fragment count and size

Combine `fragment_size` and `number_of_fragments` to bound the response. Example:

```json
{
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

This limit is a fragment target, not a hard total byte cap. Tags, Unicode characters, source text, and boundary scanners can cause actual sizes to vary from expectations.

### 8.4. Limiting analyzed characters

Highlighters may need to re-analyze field text. For very long fields, the cost can be high. Elasticsearch has the setting:

```json
{
  "index.highlight.max_analyzed_offset": 1000000
}
```

The `index.highlight.max_analyzed_offset` setting limits the character offset a highlighter analyzes in cases requiring re-analysis. The default is commonly 1,000,000 characters; check your cluster version and configuration before relying on the default.

You can check the setting on an index:

```http
GET /articles/_settings?filter_path=*.settings.index.highlight.max_analyzed_offset
```

When a field exceeds the limit, the highlighter may stop processing at the configured offset or produce behavior/errors depending on highlighter type and version. Do not assume it will always highlight an entire very long field.

**Do not raise the limit indefinitely to mask a design problem.** If the UI only needs snippets, limit fragments; if fields store multi-megabyte documents, consider splitting content, storing previews, or creating an appropriate summary field.

### 8.5. Storage and ingest costs

- FVH requires term vectors with positions/offsets, increasing index size.
- Unified can leverage postings offsets or term vectors if present; adding offsets/term vectors carries storage and ingest cost.
- Plain may have to build temporary in-memory structures during highlighting.
- Large data and high hit counts increase snippet processing cost.

Enable additional index information only when the use case and benchmarks prove a benefit. Measure index size, ingest throughput, and search latency.

### 8.6. Highlights do not always match how humans read

Highlighters rely on queries, analyzers, and term structures. With stemming, synonyms, wildcards, phrases, or complex bool queries, fragments might not resemble a literal substring search.

If an exact business phrase is needed, consider `highlight_query` or a dedicated field. Test with real queries and diverse data; do not write frontend code assuming tags only wrap the raw input string.

## 9. Hands-on: building an index and testing Highlight options

This lab uses the Kibana Dev Tools Console and a separate index `es-lab-highlight-004`. Check before creating:

```http
HEAD /es-lab-highlight-004
```

If the index already exists, pick a different name and substitute it consistently across all requests. Do not delete or overwrite non-lab data.

### 9.1. Create mapping

```http
PUT /es-lab-highlight-004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "summary": {
        "type": "text"
      },
      "body": {
        "type": "text"
      },
      "body_fvh": {
        "type": "text",
        "term_vector": "with_positions_offsets"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

`body` is used for unified/plain highlighters. `body_fvh` is configured with term vectors to practice FVH. Both fields are loaded with identical content to compare behavior on the same text.

Inspect mapping:

```http
GET /es-lab-highlight-004/_mapping
```

### 9.2. Index six documents

```http
POST /es-lab-highlight-004/_bulk
{"index":{"_id":"h01"}}
{"title":"Elasticsearch highlighting guide","summary":"Learn how highlighting marks matching terms in search results.","body":"Elasticsearch highlighting marks matching terms in search results. The unified highlighter can create useful fragments around the matching words. A good snippet helps readers understand why this article was returned.","body_fvh":"Elasticsearch highlighting marks matching terms in search results. The unified highlighter can create useful fragments around the matching words. A good snippet helps readers understand why this article was returned.","category":"search","status":"published"}
{"index":{"_id":"h02"}}
{"title":"Elasticsearch and BM25","summary":"A guide to relevance scoring and ranking.","body":"BM25 is a relevance scoring function. It ranks documents using term statistics and field length. Ranking and snippet presentation are separate parts of a search response.","body_fvh":"BM25 is a relevance scoring function. It ranks documents using term statistics and field length. Ranking and snippet presentation are separate parts of a search response.","category":"search","status":"published"}
{"index":{"_id":"h03"}}
{"title":"Elasticsearch analyzers","summary":"Understand tokenization and normalization.","body":"Elasticsearch analyzers convert text into tokens. Token filters can normalize words before they are stored in the index. Search analyzers process query text.","body_fvh":"Elasticsearch analyzers convert text into tokens. Token filters can normalize words before they are stored in the index. Search analyzers process query text.","category":"analysis","status":"published"}
{"index":{"_id":"h04"}}
{"title":"Search result pagination","summary":"Use from, size and search_after carefully.","body":"Search results can be paginated with a stable sort. Deep pagination can consume resources, so choose a suitable page strategy.","body_fvh":"Search results can be paginated with a stable sort. Deep pagination can consume resources, so choose a suitable page strategy.","category":"search","status":"published"}
{"index":{"_id":"h05"}}
{"title":"Safe highlighted snippets","summary":"Render snippets without executing document markup.","body":"Search interfaces should encode untrusted text before rendering HTML. Highlight tags must come from application-controlled configuration. Never trust markup embedded in source documents.","body_fvh":"Search interfaces should encode untrusted text before rendering HTML. Highlight tags must come from application-controlled configuration. Never trust markup embedded in source documents.","category":"security","status":"published"}
{"index":{"_id":"h06"}}
{"title":"Elasticsearch highlighting snippets","summary":"Create fragments for long documents.","body":"Elasticsearch highlighting returns fragments around query matches. Fragment size and fragment count should be limited to keep search responses manageable.","body_fvh":"Elasticsearch highlighting returns fragments around query matches. Fragment size and fragment count should be limited to keep search responses manageable.","category":"search","status":"published"}
```

`_bulk` expects NDJSON: each action line followed by a document line, with the payload ending in a newline. Check `errors: false` and each `items[].index`; HTTP 200 does not guarantee every operation succeeded.

Refresh and check document count:

```http
POST /es-lab-highlight-004/_refresh
GET /es-lab-highlight-004/_count
```

Expect `count: 6`. If fewer than six documents were indexed, resolve ingest errors before running the tests.

### 9.3. T01 — Default Unified highlighter

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {}
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h03`, `h06`**. Since `type` is not specified, the default highlighter is used. Observe `hits.hits[].highlight.body` and the tags wrapping matched terms.

### 9.4. T02 — Selecting Plain Highlighter

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "plain",
        "fragment_size": 110,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs remain **`h01`, `h03`, `h06`** because the highlighter does not change the query. Compare fragments with T01; boundaries or excerpts may differ. Measure latency if comparing cost, though six documents do not represent a production benchmark.

### 9.5. T03 — Fast Vector Highlighter

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body_fvh"],
  "query": {
    "match": {
      "body_fvh": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body_fvh": {
        "type": "fvh",
        "fragment_size": 110,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h03`, `h06`**. The `body_fvh` field has `term_vector: with_positions_offsets`, satisfying FVH requirements.

If you switch the highlight field to a text field lacking appropriate term vectors, FVH may error or fail to work as expected. Check the mapping instead of swapping highlighters arbitrarily.

### 9.6. T04 — Limiting fragment count and size

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": {
        "query": "Elasticsearch highlighting fragments",
        "operator": "and"
      }
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "unified",
        "fragment_size": 65,
        "number_of_fragments": 2,
        "order": "score"
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01` and `h06`**. Observe each hit has at most two fragments and higher-relevance fragments are prioritized. Actual fragment lengths can fluctuate around 65 characters due to boundaries.

### 9.7. T05 — Not requiring query to target the highlighted field

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false,
        "fragment_size": 100,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h02`, `h03`, `h06`** because the titles of all four documents contain "Elasticsearch". With `require_field_match: false`, `body` can be highlighted based on query terms even though the main query targeted `title`.

`h02` is a special case: its `body` does not contain "Elasticsearch", so it has no match fragment. It helps illustrate the difference between "hit returned" and "field has highlight fragments".

### 9.8. T06 — No Match Size for fields without matching terms

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false,
        "no_match_size": 75,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h02`, `h03`, `h06`**. For `h02`, the highlighter finds no "Elasticsearch" term in `body` and can return an initial snippet targeting 75 characters thanks to `no_match_size`.

A no-match fragment does not mean `body` matched; the application should not display it as a passage containing highlighted keywords.

### 9.9. T07 — Highlight Query marking only a phrase

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "highlight_query": {
          "match_phrase": {
            "body": "Elasticsearch highlighting"
          }
        }
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected hit IDs: **`h01`, `h03`, `h06`** because all three bodies contain "Elasticsearch". The highlight query is a phrase, so fragments for `h01` and `h06` can highlight the full phrase; `h03` lacks the contiguous phrase and may return no fragments.

This clearly shows that `highlight_query` only controls highlighting, without altering hit matching of the main query.

### 9.10. T08 — Returning the entire field instead of splitting fragments

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "number_of_fragments": 0,
        "pre_tags": ["<mark>"],
        "post_tags": ["</mark>"]
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h03`, `h06`**. For each hit, the highlighter returns the whole field rather than a subset of fragments. Use this only for short fields; if `body` is long, response sizes can spike dramatically.

### 9.11. T09 — HTML encoder and custom tags

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "HTML encode"
    }
  },
  "highlight": {
    "encoder": "html",
    "pre_tags": ["<mark class=\"search-hit\">"],
    "post_tags": ["</mark>"],
    "fields": {
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 1
      }
    }
  }
}
```

Expected ID: **`h05`**. Verify source content is encoded and highlight wrappers are added properly. In production, keep tags application-controlled and ensure the frontend renders snippets under a safe policy.

### 9.12. T10 — Sorting hits does not alter highlight content

```http
POST /es-lab-highlight-004/_search
{
  "size": 2,
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ],
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 90,
        "number_of_fragments": 1
      }
    }
  }
}
```

Expected IDs on the first page sorted by ascending `title.keyword`: **`h03` and `h01`**. Highlights are computed for the two returned hits, not all remaining documents matching the query. Increasing `size` increases the number of hits requiring highlighting.

## 10. Lab results summary table

| Test | Purpose | Expected IDs / behavior |
|---|---|---|
| T01 | Default Unified | `h01, h03, h06`; highlight `body` |
| T02 | Plain highlighter | Same hit set; fragments may differ |
| T03 | FVH | `h01, h03, h06`; `body_fvh` has term vectors |
| T04 | Fragment limits | `h01, h06`; up to two fragments per hit |
| T05 | `require_field_match=false` | `h01, h02, h03, h06`; `h02` body has no match |
| T06 | `no_match_size` | `h02` can receive a non-matching leading body preview |
| T07 | `highlight_query` phrase | Hits `h01, h03, h06`; only matching phrase highlighted |
| T08 | `number_of_fragments=0` | Entire `body` field for `h01, h03, h06` |
| T09 | HTML encoder and tags | `h05`; source text is encoded |
| T10 | `size=2` and sort by `title.keyword` | First page `h03, h01`; only two hits highlighted |

Fragment outputs depend on the highlighter, analyzer, and version; expected IDs define the hit set, while fragment contents should be observed in actual responses.

## 11. Limits and common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Hit present without highlight | Query did not target field; `require_field_match`; field lacks matching terms | Check field/query, intentionally try `false`, or use `highlight_query` |
| `body` field not highlighted when query targets `title` | `require_field_match` usually defaults to `true` | Set `false` if cross-field semantics are desired |
| No-match fragment does not appear | `no_match_size` is 0, field empty, or highlighter cannot fetch text | Check source/stored fields and configuration |
| FVH reports missing term vectors | Mapping lacks positions/offsets | Create a new index with `term_vector: with_positions_offsets` and reindex |
| Unified and plain return different fragments | Different boundary algorithms and query handling | Pick highlighter per desired output and test |
| Fragments cut mid-sentence | Unsuitable boundary scanner/fragment size | Try `boundary_scanner` `word`/`sentence` |
| Highlight fails to match desired phrase | Query and analyzer produce unexpected tokens/positions | Use `_analyze` and `highlight_query` |
| Highlight returns too much data | Many hits, fields, fragments, or full-field mode | Reduce `size`, fields, fragments; avoid `fragments=0` for long bodies |
| Search slows down after enabling highlighting | Highlighter processes many fields or long text | Profile/benchmark, reduce hit/field counts, limit offsets |
| Snippets show unwanted HTML | Source content unencoded | Use HTML encoder and safe render/sanitization |
| XSS via document content | Frontend trusts untrusted snippets or tags | Use fixed wrapper tags only, encode content, apply safe rendering policy |
| Highlight misses end of large field | Exceeded analyzed offset limit | Check `index.highlight.max_analyzed_offset` and snippet design |
| Field without `_source` cannot highlight | Highlighter cannot retrieve source/stored text | Enable `_source` or store fields needed for highlighting per design |
| Multi-field highlight misses terms | Incompatible `matched_fields` or analyzer | Check mapping, `matched_fields`, and highlighter type |

### Pre-production Highlight checklist

```text
[ ] Highlight only fields the UI actually displays?
[ ] Selected a highlighter matching the mapping?
[ ] FVH fields have term_vector: with_positions_offsets?
[ ] Limited Search page size?
[ ] Limited fragment_size and number_of_fragments?
[ ] Avoided number_of_fragments: 0 for long bodies?
[ ] require_field_match matches intended semantics?
[ ] highlight_query preserves terms needing highlighting?
[ ] Configured HTML encoder and trusted tags?
[ ] Tested large fields and max_analyzed_offset?
[ ] Measured response size and latency under representative load?
[ ] Frontend does not unsafely render HTML from documents?
```

## 12. Java / Spring Data Elasticsearch integration

In Java applications, Search requests can be built using the Elasticsearch Java API Client or Spring Data Elasticsearch. Highlighting remains part of the Search request and response; server-side mappings and highlighters determine fragments.

Principles:

- Request highlights only for fields the UI needs to render.
- Configure `fragment_size` and `number_of_fragments` to fit the result page.
- Use `unified` as the starting point; pick `plain`/`fvh` only with technical justification and benchmark results.
- If using FVH, declare term vectors before ingesting data; changing this mapping typically requires creating a new index and reindexing.
- Distinguish the main query from `highlight_query`; the highlight query does not alter hit selection.
- Handle the `highlight` object separately in response DTOs; never write fragments back into the source document.
- Encode/sanitize content per frontend policy; do not assume an HTML snippet is safe just because Elasticsearch returned it.
- Write integration tests for field match, no-match, phrase highlighting, nested highlighting, and long text.

When using Spring Data Elasticsearch, how highlight options are represented and highlight fields are read depends on the library version. Check your dependency's API; if the abstraction cannot express a needed option, use a native Search request compatible with your client/server.

## 13. Self-check questions

1. Does highlighting change the set of documents returned by a query?
2. Where do highlight fragments appear in the Search response?
3. How do `unified`, `plain`, and `fvh` differ?
4. Why does FVH require `term_vector: with_positions_offsets`?
5. Is `fragment_size` measured in characters or tokens?
6. What does `number_of_fragments: 0` mean?
7. How does `order: score` affect fragment ordering?
8. When is `no_match_size` used?
9. Does `require_field_match` usually default to `true` or `false`?
10. When might you set `require_field_match: false`?
11. Does `highlight_query` change the hit set?
12. When is `matched_fields` useful?
13. Why is `encoder: html` important for documents containing user-entered HTML?
14. Why should `pre_tags`/`post_tags` never be taken from user input?
15. What options does `boundary_scanner` support?
16. What does `index.highlight.max_analyzed_offset` limit?
17. Why should you avoid highlighting entire long `body` fields?
18. If a query targets `title` but needs to highlight `body`, which options should you check?
19. Why can increasing hits, fields, and fragments make responses slower or larger?
20. When integrating Java/Spring Data Elasticsearch, which cases should be tested?

**Suggested answers:**

1. No; it only adds fragments for the hits selected by the query.
2. Inside the `highlight` object of each hit.
3. Unified is the general-purpose default; plain builds a small in-memory index to find matches; FVH uses term vectors.
4. FVH needs positions and offsets to locate term positions quickly.
5. Characters.
6. Return the entire field instead of splitting into fragments.
7. Prioritizes fragments with higher scores.
8. When a field has no matching fragments and needs a preview snippet from the beginning of the field.
9. True.
10. When you intentionally want to test query terms against another field.
11. No; it only controls how highlighting runs.
12. When multiple multi-fields sharing the same content with different analyzers need to contribute matches to one highlighted field.
13. To encode HTML characters in source text before rendering.
14. Because untrusted markup could be injected into the response.
15. `chars`, `word`, `sentence`.
16. Maximum character offset the highlighter analyzes when re-analysis is needed.
17. Because response size and processing cost can rise sharply.
18. `require_field_match`, `highlight_query`, `body` content, and `no_match_size`.
19. Because the highlighter processes text per hit/field and returns more fragments.
20. Field match, no-match, phrase, FVH mapping, nested, HTML safety, and long fields.

## 14. Key takeaways

**Highlighting helps users see relevant text regions inside each hit; it does not decide which hits are found.** Unified is the right starting point for most use cases, plain carries its own cost from re-processing text, and FVH requires term vectors with positions and offsets. Options like `fragment_size`, `number_of_fragments`, `no_match_size`, `require_field_match`, and `highlight_query` govern how fragments are built and bound returned data volume.

In production, highlight only fields that need to be displayed, limit hit counts and fragments, control analyzed offsets for long text, and encode content before rendering HTML. For Java/Spring Data Elasticsearch applications, keep mapping/highlight configs tested alongside queries and response DTOs so snippets stay helpful, safe, and keep Search responses from bloating excessively.
