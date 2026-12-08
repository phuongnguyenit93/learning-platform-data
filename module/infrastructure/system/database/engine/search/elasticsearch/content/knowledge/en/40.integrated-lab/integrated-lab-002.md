# Building Article Search with Highlighting, Suggestions, and Stable Pagination

In this hands-on lab, you will build an article search flow featuring three common capabilities: keyword-based content search, highlighting matched text snippets, and title autocomplete suggestions as users type. Results are sorted consistently and paginated using Point in Time (PIT) combined with search_after, allowing users to page through the same data snapshot even as articles continue to be updated.

The lab uses an article index with clear mapping, sample data, Query DSL, completion suggester, highlighting, and pagination APIs. You will verify both expected results and common error-prone cases such as non-unique sorting, expired PITs, duplicate suggestions, and highlighted content with missing fragments.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document data analysis, from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search; it also practices shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. In the **Integrated Labs** chapter, this lab combines mapping, analyzers, Query DSL, completion suggester, highlighting, and stable pagination into a complete article search workflow.

## 1. Desired Outcomes and Architecture

Upon completion, the search API must:

- Search articles by title, summary, and content.
- Prioritize title matches over body content.
- Filter by publication status and category.
- Return highlights for matched fields.
- Suggest titles as users type a prefix.
- Sort by publication date descending, then by a stable ID.
- Perform deep pagination with PIT and search_after.
- Preserve the same result set throughout a pagination session.
- Close the PIT when the user finishes or when the session expires.

Simple architecture:

~~~mermaid
flowchart LR
    UI[Search UI] --> API[Application Search API]
    API -->|query + filters| ES[(Elasticsearch)]
    API -->|completion prefix| ES
    ES -->|hits + highlight + sort| API
    ES -->|suggest options| API
    API --> UI
    API -->|PIT lifecycle| ES
~~~

The application is responsible for authenticating users, validating allowed filters, normalizing input, managing the PIT, and transforming the Elasticsearch response into a stable response for the UI. Elasticsearch executes search, scoring, highlighting, completion, and maintains the data snapshot while the PIT remains valid.

## 2. Document Design and Mapping

Each article has the following fields:

| Field | Elasticsearch Type | Purpose |
|---|---|---|
| post_id | keyword | Unique business ID, used as a tie-breaker when sorting |
| title | text | Full-text search on title |
| summary | text | Search and highlight summary |
| content | text | Search and highlight body content |
| status | keyword | Filter PUBLISHED status |
| category | keyword | Filter category |
| tags | keyword | Filter or categorize by tag |
| author | keyword | Filter or display author |
| published_at | date | Sort by publication timestamp |
| suggest | completion | Suggest titles and phrases |

post_id must be unique across the searched indices. If using an alias pointing to multiple indices, ensure IDs do not collide across indices or choose a globally unique key field across the entire alias.

Create the index:

~~~json
PUT posts-lab
{
  "settings": {
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "post_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "summary": {
        "type": "text",
        "analyzer": "article_text"
      },
      "content": {
        "type": "text",
        "analyzer": "article_text"
      },
      "status": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "author": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      },
      "suggest": {
        "type": "completion",
        "analyzer": "simple",
        "search_analyzer": "simple",
        "preserve_separators": true,
        "max_input_length": 100,
        "contexts": [
          {
            "name": "status",
            "type": "category"
          }
        ]
      }
    }
  }
}
~~~

The sample analyzer uses the standard tokenizer and lowercase to preserve language diacritics. For Vietnamese data, do not automatically add asciifolding to every field because stripping accents can merge words with different meanings. If the product requires accent-insensitive search, design a separate subfield and check false positives against a real corpus.

The title.raw field supports exact match or sorting by title if needed. The lab uses published_at and post_id for result ordering and thus avoids sorting directly on a text field.

### Why Use a Separate Completion Field?

The completion suggester uses a data structure optimized for prefix suggestions. It does not replace full-text search:

- Search queries find documents based on indexed content.
- Completion suggester returns suggestion options based on an input prefix.
- Suggestions can use weights to prioritize important titles.
- Contexts can be used to restrict suggestions by category or tenant when needed.

Do not place private data or titles not permitted to be displayed into the completion field. In a multi-tenant system, design appropriate context filtering or separate indices so data from another tenant is never suggested.

## 3. Loading Sample Data

Use the Bulk API to create four articles. Each JSON line in a bulk request is either an action or a document; do not wrap the entire payload in a JSON array.

~~~json
POST posts-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-101"}}
{"post_id":"p-101","title":"Elasticsearch Query DSL căn bản","summary":"Làm quen với query, filter và relevance score.","content":"Query DSL cho phép kết hợp match query, bool query, filter và nhiều loại truy vấn khác để tìm bài viết.","status":"PUBLISHED","category":"engineering","tags":["elasticsearch","query-dsl"],"author":"minh","published_at":"2026-11-29T08:00:00Z","suggest":{"input":["Elasticsearch","Elasticsearch Query DSL","Query DSL căn bản"],"weight":10,"contexts":{"status":["PUBLISHED"]}}}
{"index":{"_id":"p-102"}}
{"post_id":"p-102","title":"Tối ưu tìm kiếm toàn văn","summary":"Cải thiện analyzer, ranking và tốc độ truy vấn.","content":"Elasticsearch search sử dụng analyzer để chuyển văn bản thành token. Có thể kết hợp filter, highlight và pagination để xây dựng trải nghiệm tìm kiếm.","status":"PUBLISHED","category":"engineering","tags":["search","analyzer"],"author":"lan","published_at":"2026-11-28T09:30:00Z","suggest":{"input":["Tìm kiếm toàn văn","Full text search","Tối ưu search"],"weight":8,"contexts":{"status":["PUBLISHED"]}}}
{"index":{"_id":"p-103"}}
{"post_id":"p-103","title":"Hướng dẫn Kibana cho người mới","summary":"Khám phá dashboard, Discover và visualization.","content":"Kibana giúp quan sát dữ liệu trong Elasticsearch thông qua dashboard, Discover, alerting và các công cụ phân tích.","status":"PUBLISHED","category":"operations","tags":["kibana","dashboard"],"author":"an","published_at":"2026-11-27T10:00:00Z","suggest":{"input":["Kibana","Kibana cho người mới","Dashboard Kibana"],"weight":7,"contexts":{"status":["PUBLISHED"]}}}
{"index":{"_id":"p-104"}}
{"post_id":"p-104","title":"Bản nháp về Elasticsearch","summary":"Nội dung chưa xuất bản.","content":"Bài viết này chỉ dùng để kiểm tra filter trạng thái.","status":"DRAFT","category":"engineering","tags":["draft"],"author":"minh","published_at":"2026-11-26T07:00:00Z","suggest":{"input":["Bản nháp Elasticsearch"],"weight":2,"contexts":{"status":["DRAFT"]}}}
~~~

refresh=wait_for allows tests to find documents after the bulk request completes and waits for the next refresh. This is convenient for the lab; do not enable per-document refresh in high-throughput indexing pipelines.

Check mapping and data:

~~~http
GET posts-lab/_mapping
~~~

~~~http
GET posts-lab/_count
~~~

The expected count is 4 documents. When running the lab multiple times, you can delete the test index and recreate it so the count does not grow unexpectedly.

## 4. Building Search Queries and Highlighting

The user types Elasticsearch search. The system searches across three fields:

- title^3: title has the highest weight.
- summary^2: summary has medium weight.
- content: body content has the base weight.

Use bool to separate relevance-scoring clauses from filter clauses:

- must contains multi_match to calculate scores.
- filter restricts to published articles and the selected category.
- highlight returns text snippets containing the matched parts.

Request:

~~~json
POST posts-lab/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch search",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ],
            "type": "best_fields"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        },
        {
          "term": {
            "category": "engineering"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "published_at": {
        "order": "desc"
      }
    },
    {
      "post_id": {
        "order": "asc"
      }
    }
  ],
  "highlight": {
    "pre_tags": [
      "<mark>"
    ],
    "post_tags": [
      "</mark>"
    ],
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      },
      "content": {
        "fragment_size": 180,
        "number_of_fragments": 3
      }
    }
  }
}
~~~

With the sample data, articles p-101 and p-102 can match on content/title; exact results depend on the analyzer and how multi_match combines fields. The filters ensure DRAFT articles and articles outside the engineering category do not appear.

### Reading Highlights in the Response

Each response hit has the following parts:

- _source: the original document.
- _score: the relevance score.
- highlight.title: title with highlight tags inserted if the field had a matching fragment.
- highlight.summary: fragments from the summary.
- highlight.content: fragments from the body content.

Do not assume every field will always have highlights. If a field has no matching tokens or the highlighter cannot generate a fragment, its key may be absent.

number_of_fragments: 0 returns the entire field instead of slicing fragments. This works well for short titles; do not use it for long body content because the response could become very large.

The `<mark>` tags are only markers in the response. When rendering on the web, escape the original content and allow only markers controlled by the application; never insert arbitrary HTML from documents or user queries into the DOM without sanitization.

### Why Does Sorting Need a Tie-Breaker?

Sorting only by published_at leaves the order indeterminate among articles sharing the same timestamp. If two documents have the same sort value, they can swap positions between requests or shards.

The lab adds post_id as a unique keyword field to guarantee deterministic ordering:

1. published_at desc
2. post_id asc

When using PIT, Elasticsearch also automatically adds _shard_doc as an internal tie-breaker for pagination. Even so, sorting by a unique business ID makes ordering easier to reason about and more stable across runs outside PIT.

## 5. Adding Completion Suggester for Titles

The completion suggester fits autocomplete boxes as users type. It returns options whose prefix matches the input.

~~~json
POST posts-lab/_search
{
  "size": 0,
  "suggest": {
    "title-suggest": {
      "prefix": "elastic",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "contexts": {
          "status": ["PUBLISHED"]
        }
      }
    }
  }
}
~~~

Suggestion results appear in suggest.title-suggest. Each option may contain:

- text: the suggested string.
- _index, _id: the source document.
- _score: the suggestion score.
- _source if the request/configuration allows returning source.

skip_duplicates: true removes options with duplicate text from the suggestion list. If fuzzy suggestions are needed for typo tolerance, you can enable fuzzy:

~~~json
POST posts-lab/_search
{
  "size": 0,
  "suggest": {
    "title-suggest": {
      "prefix": "elastc",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "fuzzy": {
          "fuzziness": "AUTO"
        },
        "contexts": {
          "status": ["PUBLISHED"]
        }
      }
    }
  }
}
~~~

Fuzzy suggestions consume more resources than regular prefix matching. Enable them only when the experience requires typo correction; limit prefix length, option count, and UI call frequency.

### Combining Suggest and Search in One Request

The Elasticsearch Search API can return both hits and suggestions in the same response. This lets the UI retrieve both search results and autocomplete options in a single round trip:

~~~json
POST posts-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "elastic",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        }
      ]
    }
  },
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      }
    }
  },
  "suggest": {
    "title-suggest": {
      "prefix": "elastic",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "contexts": {
          "status": ["PUBLISHED"]
        }
      }
    }
  }
}
~~~

In the application, you can debounce input for a few hundred milliseconds and cancel stale requests as the user keeps typing. Do not send a suggest request immediately on every keystroke if user traffic is high.

## 6. Why Is from/size Pagination Unstable at High Depth?

from and size work well for the first page and a few shallow pages. Elasticsearch must hold and sort results preceding the offset, so cost grows as from increases. Each shard must return more hits than the final number of results the client receives.

Beyond cost, data can change between requests:

- Page one is fetched at 10:00.
- A new article is published at 10:01 with the newest publication timestamp.
- The user fetches the next page at 10:02.
- Article positions have shifted; duplicates or skipped items can appear with offset-based pagination.

search_after uses the sort values of the last hit from the previous page as the starting point for the next page. PIT maintains a consistent snapshot of the data during pagination.

## 7. Opening a Point in Time (PIT)

Open a PIT on an index or alias:

~~~http
POST posts-lab/_pit?keep_alive=1m
~~~

The response returns a PIT ID. The PIT preserves the search state of the shards at the moment it was opened. Subsequent changes do not alter the set of documents visible to the PIT.

keep_alive is how long the PIT should remain open for the next request. Each search request can extend it by sending a new keep_alive. Choose a short duration sufficient for the user operation; do not keep PITs open for hours unnecessarily.

In a real application, open a PIT when a user begins a search session requiring stable pagination. Store the PIT ID in a server-side session or protected cursor bound to the user, query, and filters so users cannot tamper with the cursor to access a different data scope.

## 8. Fetching the First Page with PIT and search_after

After opening the PIT, send the Search API request without specifying an index in the path; the request uses the PIT ID:

~~~json
POST /_search
{
  "size": 2,
  "track_total_hits": true,
  "pit": {
    "id": "PIT_ID_FROM_OPEN_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "published_at": {
        "order": "desc"
      }
    },
    {
      "post_id": {
        "order": "asc"
      }
    }
  ],
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      }
    }
  }
}
~~~

With size: 2, the response returns at most two hits. Each hit includes sort containing that hit's sort values. When PIT is used, Elasticsearch appends _shard_doc as a tie-breaker to the sort values; this value also appears in each hit's sort array.

The application needs to store:

- The latest PIT ID from the response if the server returned a new PIT ID.
- The full sort array of the last hit.
- The query and filters used.
- The sort definition and page size.
- The cursor expiration timestamp.

Do not reconstruct search_after manually from published_at and post_id if the response also contains _shard_doc. Copy the entire sort array from the last hit of the previous page.

## 9. Fetching the Next Page

Suppose the last hit of the previous page returned an illustrative sort array of three values: publication timestamp, post ID, and _shard_doc. The next request sends that exact array in search_after:

~~~json
POST /_search
{
  "size": 2,
  "pit": {
    "id": "LATEST_PIT_ID_FROM_PREVIOUS_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch",
            "fields": [
              "title^3",
              "summary^2",
              "content"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "PUBLISHED"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "published_at": {
        "order": "desc"
      }
    },
    {
      "post_id": {
        "order": "asc"
      }
    }
  ],
  "search_after": [
    "COPY_FIRST_SORT_VALUE_FROM_LAST_HIT",
    "COPY_SECOND_SORT_VALUE_FROM_LAST_HIT",
    "COPY_SHARD_DOC_VALUE_FROM_LAST_HIT"
  ],
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 160,
        "number_of_fragments": 2
      }
    }
  }
}
~~~

The COPY_... strings are merely placeholders illustrating positions. When actually running, replace the entire array with the verbatim values from hits.hits[last].sort, preserving the exact JSON type of each element (numbers remain numbers, strings remain strings).

Subsequent page requests must keep identical:

- Query and filters.
- Sort fields, order, and sort direction.
- PIT snapshot.
- Parameters affecting result order or result set.

You may change size if the application allows changing page size, though keeping it fixed is usually best for predictable behavior.

If the response returns a new PIT ID, use the newest ID on the next request. Do not keep reusing the old PIT ID out of habit.

### What Makes Pagination Stable?

PIT ensures pages read the same view of data. search_after continues from the sort values of the last hit. The sort must be deterministic; the lab uses unique post_id as the business tie-breaker and PIT adds _shard_doc for internal ordering.

If you only use search_after without a PIT, subsequent searches may see new or modified data between pages. Even when sorting with a unique tie-breaker, results can still shift due to inserts/updates/deletes.

## 10. Closing the PIT Properly in Its Lifecycle

When the user finishes searching, there are no more pages, or the application cancels the session, close the PIT:

~~~json
DELETE /_pit
{
  "id": "LATEST_PIT_ID"
}
~~~

A PIT also expires automatically after keep_alive, but applications should proactively close it upon completion to release resources early.

Lifecycle management:

1. Open a PIT when starting a pagination session.
2. Store the PIT ID and sort cursor server-side.
3. Renew keep_alive on each subsequent request.
4. Update the PIT ID if the response returns a new ID.
5. Close the PIT when pages are exhausted or the user leaves the session.
6. Use a TTL to clean up abandoned sessions.

PITs retain references to old segments. Keeping too many PITs open for long periods can increase disk usage and resource consumption. Limit PIT sessions per user, lifetime, and under system load.

### Expired or Lost PIT

If a PIT expires, requests may fail because the ID is no longer valid. You cannot open a new PIT and continue using the old search_after as if it were the same snapshot; the new snapshot may contain different data.

How to handle it:

- Inform the client that the search session has expired.
- Open a new PIT and restart from the first page, or apply another defined product policy.
- Do not automatically mix pages from two different PITs.
- Record metrics for PIT expirations and abandoned sessions.

## 11. Integrating with the Java API Client

The Java API Client lets you build requests with builders and read typed documents, highlights, and sort values.

Example search with highlighting:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

SearchResponse<PostDocument> response = client.search(s -> s
        .index("posts-lab")
        .size(10)
        .query(q -> q
            .bool(b -> b
                .must(m -> m
                    .multiMatch(mm -> mm
                        .query("Elasticsearch search")
                        .fields(
                            "title^3",
                            "summary^2",
                            "content"
                        )
                    )
                )
                .filter(f -> f
                    .term(t -> t
                        .field("status")
                        .value(FieldValue.of("PUBLISHED"))
                    )
                )
            )
        )
        .sort(sort -> sort
            .field(f -> f
                .field("published_at")
                .order(SortOrder.Desc)
            )
        )
        .sort(sort -> sort
            .field(f -> f
                .field("post_id")
                .order(SortOrder.Asc)
            )
        )
        .highlight(h -> h
            .preTags("<mark>")
            .postTags("</mark>")
            .fields("title", f -> f.numberOfFragments(0))
            .fields("summary", f -> f
                .fragmentSize(160)
                .numberOfFragments(2)
            )
        ),
    PostDocument.class
);

for (Hit<PostDocument> hit : response.hits().hits()) {
    PostDocument post = hit.source();
    if (post != null) {
        System.out.println(post.title);
    }

    System.out.println(hit.highlight());
    System.out.println(hit.sort());
}
~~~

hit.highlight() returns a map of fragments by field. hit.sort() returns the sort values for use with search_after. With PIT, keep all values returned by the server, including _shard_doc if present.

Completion suggester can be added to the same SearchRequest or invoked via a separate suggest request. When using the Java API Client, read the completion suggestion options to retrieve text, score, and document metadata.

### Designing Cursors at the Application Layer

Do not return an unchecked raw cursor to the client. You can create a cursor token containing or referencing:

- PIT ID.
- Search-after values.
- Hash of query/filter/sort.
- User or tenant ID.
- Expiration time.
- Cursor format version.

Sign or encrypt the token, or store state on the server and return a random ID. Upon receiving a cursor, authenticate the user and ensure the query/filters have not been altered outside permitted bounds. Do not allow users to modify the PIT ID or sort values to access other data.

## 12. Designing the API for the Search UI

You can build the following application endpoints:

| Endpoint | Purpose |
|---|---|
| POST /api/posts/search | Open a PIT and return the first page |
| POST /api/posts/search/next | Accept a cursor and return the next page |
| GET /api/posts/suggest?q=... | Return completion suggestions |
| DELETE /api/posts/search/{sessionId} | Close the PIT and end the session |

The first-page response should contain:

~~~json
{
  "items": [
    {
      "postId": "p-101",
      "title": "Elasticsearch Query DSL căn bản",
      "titleHighlights": [
        "<mark>Elasticsearch</mark> Query DSL căn bản"
      ],
      "summaryHighlights": [
        "Làm quen với query, filter và relevance score."
      ],
      "publishedAt": "2026-11-29T08:00:00Z"
    }
  ],
  "suggestions": [
    {
      "text": "Elasticsearch",
      "score": 10
    }
  ],
  "nextCursor": "SIGNED_OR_SERVER_SIDE_CURSOR",
  "hasMore": true
}
~~~

This is an application response DTO, not the raw Elasticsearch response. The application should return only the fields needed by the UI and avoid exposing internal information such as the PIT ID, raw query, or unnecessary metadata.

When no more hits remain, set hasMore to false and close the PIT. If the UI allows users to change the query or filters, open a new PIT for the new search and close the old session.

## 13. Testing the Integrated Results

Test each feature individually as well as the end-to-end flow.

### Search and Filter Tests

- Querying Elasticsearch returns articles with relevant content.
- Empty queries are handled per API policy (do not send unintended empty match queries).
- status=PUBLISHED excludes draft articles.
- Category filter returns only articles belonging to the selected category.
- Title has a higher boost than summary/content as designed.
- Queries with no matches return an empty list with a valid response.

### Highlight Tests

- Matching fields return proper fragments.
- Short titles return the full field when number_of_fragments: 0 is used.
- Long summary/content return no more fragments than the configured limit.
- Non-matching fields may omit the highlight key.
- Markers are properly escaped/sanitized on the frontend.
- Arbitrary HTML from documents is not rendered.

### Completion Suggestion Tests

- Prefix elastic returns Elasticsearch suggestions.
- Prefix kib returns Kibana suggestions.
- skip_duplicates removes duplicate options.
- Fuzzy suggestions are enabled only when permitted by the endpoint.
- Number of options and prefix length are limited.
- Draft documents or another tenant's data are not suggested when business rules require restriction.

Note: The completion suggester does not automatically apply the status=PUBLISHED filter from the hits query. The lab declares a category context named status on the completion field and attaches the corresponding context to each document; suggest requests must pass status=PUBLISHED to exclude suggestions from draft articles. If you need to restrict by tenant or category, add appropriate contexts and always populate contexts from server-verified data. Do not assume filters in the hits query automatically filter completion options.

### Stable Pagination Tests

1. Open a PIT.
2. Fetch the first page with a small size.
3. Save the last hit's sort array and the latest PIT ID.
4. Insert or update a new document outside the snapshot.
5. Fetch the next page using the same PIT and search_after.
6. Verify there are no duplicate IDs and no skipped hits belonging to the snapshot.
7. Close the PIT.
8. Open a new PIT and confirm the new snapshot can see the new data.

Also test documents sharing the same published_at to prove the post_id tie-breaker produces deterministic ordering.

## 14. Common Errors and Troubleshooting

| Error | Cause | Resolution |
|---|---|---|
| Missing highlights | Field did not match or highlighter could not build a fragment | Check query, field, and analyzer |
| Wrong highlighted snippet | Mismatched offsets/tokenization or mapping | Inspect analyzer with Analyze API |
| Suggestions do not appear | Field is not completion or prefix does not match | Check mapping and completion input |
| Duplicate suggestions | Multiple documents share the same input | Enable skip_duplicates or deduplicate in the app |
| Drafts appear in suggest | Completion is not filtered by the hits query | Use contexts or a dedicated suggestion index |
| Duplicate results across pages | Non-unique sort or not preserving the same PIT | Use PIT, deterministic sort, and search_after |
| Missing results | Changed query/sort or mixed PITs | Keep query/sort and snapshot identical |
| search_after type error | Values not copied verbatim from hit.sort | Copy the full sort array with exact JSON types |
| PIT expired | keep_alive too short or session abandoned | Open a new PIT and start a new session |
| PIT increases resource usage | PIT held too long or too many sessions | Enforce TTL, limit sessions, and close proactively |
| Slow first page | Exact track_total_hits or overly broad query | Re-measure, bound total hits, and optimize filters/query |
| Incorrect sort | Sorting on a text field or wrong mapping | Use date/keyword with doc values |

## 15. Optimization and Operations

Several decisions help the search flow stay stable under increasing load:

- Limit search size and completion option counts.
- Debounce suggest requests on the frontend.
- Do not invoke per-document refresh in production.
- Only use track_total_hits: true when the UI truly needs an exact total; use a threshold or false to reduce cost.
- Use filters for status, tenant, and category conditions.
- Choose fields with doc values for sorting.
- Keep PIT keep_alive short and limit sessions per user.
- Close PITs when searches finish or are canceled.
- Monitor p50/p95/p99 latency, timeouts, open PIT count, PIT expirations, and returned hit/fragment counts.
- Measure response sizes because highlight fragments and suggestions can inflate responses.
- If using a multi-index alias, synchronize mappings and analyzers across indices.
- If data is multi-tenant, enforce tenant filters in server-side queries and restrict suggestions to the same scope.

Do not log raw PIT IDs, personal data, or full document bodies. Logging correlation ID, query duration, filter class, page size, hit count, and cursor state suffices for most diagnostics.

## 16. Lab Completion Checklist

- [ ] Created index with mappings for title, summary, content, and completion field.
- [ ] Loaded sample data using the Bulk API.
- [ ] Search query uses multi_match and field boosts.
- [ ] Filters return only published articles in the right category.
- [ ] Highlights return fragments for title, summary, or content.
- [ ] Completion suggester returns expected prefix suggestions.
- [ ] Tested duplicate suggestion and fuzzy cases.
- [ ] Understand that completion suggester needs its own mechanism to restrict status/tenant.
- [ ] Sort includes a unique business tie-breaker.
- [ ] Opened a PIT and fetched the first page.
- [ ] Used the verbatim hit.sort array as search_after.
- [ ] Kept query, filters, sort, and PIT identical across all pages.
- [ ] Used the latest PIT ID if the response updated the ID.
- [ ] Closed the PIT when finished.
- [ ] Tested data mutations occurring during active pagination.
- [ ] Handled expired PITs by starting a new snapshot session.
- [ ] Never exposed raw PIT IDs or unprotected cursors to users.
- [ ] Set up metrics and resource limits for suggest, highlight, and PIT.

This lab combines full-text search, highlighting, completion suggester, and stable pagination into an application-ready flow. Highlighting helps users see why a document matched; completion suggester assists query entry; PIT and search_after keep pages consistent over the same snapshot. When filters, tie-breakers, cursors, and PIT lifecycles are managed properly, the search experience remains predictable while data continues to change.
