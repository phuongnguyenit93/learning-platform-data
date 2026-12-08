# Evaluating Retrieval for RAG and Document Authorization Before Returning Results

## 1. Why Does RAG Need Retrieval Evaluation and Permission Checks?

A Retrieval-Augmented Generation (RAG) system typically executes the following steps:

1. Receive a question from the user.
2. Generate an embedding for the question.
3. Find relevant document passages in Elasticsearch.
4. Select and reorder matching passages.
5. Inject context into the generative model's prompt.
6. Return an answer along with source citations.

Answer quality depends directly on two prerequisites before generation:

- **Accurate retrieval:** relevant passages must appear in the result set, with high enough precision and appropriate ranking.
- **Authorized retrieval:** every passage used as context must fall within the scope the user is permitted to read.

A plausible-sounding answer can still be wrong if the system missed a passage containing key facts. Conversely, a highly relevant passage must never enter the prompt if the user lacks permission to access it. Therefore, relevance evaluation and authorization checks are two distinct parts of the same pipeline.

This lesson belongs to the **Vector and Semantic Search** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module teaches document indexing, full-text search, and analysis, from mapping, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard administration, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you can:

1. Design a RAG retrieval evaluation dataset with queries, qrels, and access permission scopes.
2. Compute Recall@k, Precision@k, MRR, nDCG, and Hit Rate.
3. Distinguish retrieval metrics from answer quality metrics.
4. Evaluate lexical, vector, and hybrid retrieval against the same query set.
5. Use the Rank Evaluation API for search requests supported by your Elasticsearch version.
6. Design ACL metadata for documents/chunks.
7. Apply tenant, principal, classification, and document status as filters before returning results.
8. Ensure permission filters are applied uniformly to both lexical and kNN retrieval.
9. Revalidate permissions against the policy source before placing content into prompts.
10. Build negative tests to detect document leakage.

## 2. Distinguishing Retrieval Quality and Generation Quality

RAG has multiple quality layers. Do not collapse all of them into a single score.

| Layer | Question to answer | Example metrics |
|---|---|---|
| Candidate retrieval | Were the relevant passages found? | Recall@k, Hit Rate@k |
| Ranking | Are good passages positioned near the top? | MRR, nDCG@k, Precision@k |
| Context assembly | Is the final context sufficient, low-duplication, and within token limits? | Context precision, context recall, duplicate rate |
| Generation | Does the answer stay grounded in the evidence? | Faithfulness/groundedness, answer relevance |
| Authorization | Were any out-of-scope documents returned or sent to the prompt? | Unauthorized result rate, policy violation count |
| Operations | Does the system meet latency and cost targets? | p50/p95 latency, token cost, error rate |

Good retrieval does not guarantee good generation. The model can still misinterpret or ignore evidence. Similarly, an accidentally correct answer does not prove retrieval succeeded; the model might have relied on prior parametric knowledge rather than retrieved sources.

For private documents, authorization is a hard requirement. Never trade off an access violation for a higher relevance score.

## 3. Permission-Aware RAG Pipeline

```text
User + question
        |
        v
Authenticate identity and resolve principals
        |
        v
Generate query embedding
        |
        v
Elasticsearch retrieval
  |                     |
  | lexical             | vector kNN
  +----------+----------+
             |
             v
       Hybrid ranking
             |
             v
   Candidate chunks with ACL filter
             |
             v
Revalidate permissions at policy source
             |
             v
   Deduplicate and pack context
             |
             v
      Call generative model
             |
             v
Verify sources/citations and return answer
```

Access permissions must be enforced inside every retrieval branch so Elasticsearch only selects permitted candidates. Revalidating at the policy source provides an extra safety layer when index ACL metadata might lag or policies change mid-request.

Never feed unverified content into the prompt hoping to filter the answer afterward. Once content reaches the model, data has already crossed the application's retrieval boundary.

## 4. RAG Data Model: Document and Chunk

RAG typically splits one document into multiple chunks. Each chunk is an Elasticsearch document for independent searching.

Recommended fields:

| Field | Suggested mapping | Purpose |
|---|---|---|
| `chunk_id` | `keyword` | Unique chunk ID |
| `document_id` | `keyword` | Links chunk back to original document |
| `tenant_id` | `keyword` | Tenant scope |
| `allowed_principals` | `keyword` | Users/groups/services permitted to read |
| `denied_principals` | `keyword` | Principals explicitly denied if policy supports deny |
| `visibility` | `keyword` | E.g., `public` or `restricted` within tenant |
| `classification_level` | `integer` | Ordered classification level |
| `published`, `is_deleted` | `boolean` | Publication and deletion status |
| `acl_version` | `keyword` | Synchronized policy version |
| `document_version` | `keyword` | Content version |
| `chunk_index` | `integer` | Chunk position in document |
| `title` | `text` | Title for lexical search |
| `content` | `text` | Chunk content |
| `content_vector` | `dense_vector` | Chunk embedding |
| `source_uri` | `keyword` | Reference source |
| `embedding_model` | `keyword` | Vector-generating model/version |
| `updated_at` | `date` | Update timestamp |

### 4.1. Chunks Must Inherit Permissions From the Parent Document

If a user is authorized to read document A, A's chunks may enter the retrieval set. If access to A is revoked, all chunks belonging to A must immediately stop appearing in retrieval.

When indexing chunks, copy permission metadata from the parent document or store a verifiable policy reference. Do not let chunks inherit permissions from the chunk creator or uploader by default.

### 4.2. Chunking Impacts Evaluation

Chunks that are too short may lack context; chunks that are too long may mix topics and blow token budgets. Chunk overlap helps preserve boundary context, yet can cause near-identical chunks to crowd top-k results.

When evaluating, state clearly whether relevance is labeled at the chunk level or document level. If answering requires full reasoning across a document, measuring chunk hits alone may overestimate or underestimate performance. Track both chunk-level and document-level metrics.

## 5. Creating the Lab Index for RAG

The example uses four-dimensional vectors for sample readability. In real systems, `dims` must equal the embedding dimensionality produced by the active model.

### Step 1 — Create the Mapping

```http
PUT /rag-chunks-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "chunk_id": { "type": "keyword" },
      "document_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "allowed_principals": { "type": "keyword" },
      "denied_principals": { "type": "keyword" },
      "visibility": { "type": "keyword" },
      "classification_level": { "type": "integer" },
      "published": { "type": "boolean" },
      "is_deleted": { "type": "boolean" },
      "acl_version": { "type": "keyword" },
      "document_version": { "type": "keyword" },
      "chunk_index": { "type": "integer" },
      "title": { "type": "text" },
      "content": { "type": "text" },
      "content_vector": {
        "type": "dense_vector",
        "dims": 4,
        "index": true,
        "similarity": "cosine"
      },
      "source_uri": { "type": "keyword" },
      "embedding_model": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
```

`number_of_replicas: 0` is solely for a single-node lab. Production requires configuring replicas per availability needs. `similarity: cosine` fits when the embedding model and vector pipeline are designed for cosine similarity; use the exact same model/normalization for documents and queries.

### Step 2 — Ingest Sample Chunks

Principals in the example are internal identifiers: `user:u-42`, `group:g-sales`, and `group:g-engineering`. User `u-42` belongs to the sales group.

```http
POST /rag-chunks-lab/_bulk?refresh=wait_for
{"index":{"_id":"c-001"}}
{"chunk_id":"c-001","document_id":"d-100","tenant_id":"tenant-a","allowed_principals":["user:u-42","group:g-sales"],"denied_principals":[],"visibility":"restricted","classification_level":1,"published":true,"is_deleted":false,"acl_version":"acl-7","document_version":"doc-3","chunk_index":0,"title":"Quy trình hoàn tiền","content":"Yêu cầu hoàn tiền cần có mã đơn hàng và lý do. Bộ phận hỗ trợ kiểm tra trạng thái giao dịch trước khi phê duyệt.","content_vector":[0.10,0.20,0.30,0.40],"source_uri":"kb://d-100","embedding_model":"demo-v1","updated_at":"2026-01-10T10:00:00Z"}
{"index":{"_id":"c-002"}}
{"chunk_id":"c-002","document_id":"d-100","tenant_id":"tenant-a","allowed_principals":["user:u-42","group:g-sales"],"denied_principals":[],"visibility":"restricted","classification_level":1,"published":true,"is_deleted":false,"acl_version":"acl-7","document_version":"doc-3","chunk_index":1,"title":"Thời hạn hoàn tiền","content":"Sau khi yêu cầu được phê duyệt, thời gian hoàn tiền phụ thuộc phương thức thanh toán và ngân hàng phát hành.","content_vector":[0.12,0.18,0.32,0.38],"source_uri":"kb://d-100","embedding_model":"demo-v1","updated_at":"2026-01-10T10:00:00Z"}
{"index":{"_id":"c-003"}}
{"chunk_id":"c-003","document_id":"d-200","tenant_id":"tenant-a","allowed_principals":["group:g-engineering"],"denied_principals":[],"visibility":"restricted","classification_level":1,"published":true,"is_deleted":false,"acl_version":"acl-4","document_version":"doc-2","chunk_index":0,"title":"Kiến trúc triển khai","content":"Dịch vụ tìm kiếm được triển khai qua các node chuyên dụng và có cơ chế phân vùng dữ liệu.","content_vector":[0.11,0.22,0.29,0.41],"source_uri":"kb://d-200","embedding_model":"demo-v1","updated_at":"2026-01-12T10:00:00Z"}
{"index":{"_id":"c-004"}}
{"chunk_id":"c-004","document_id":"d-300","tenant_id":"tenant-a","allowed_principals":[],"denied_principals":[],"visibility":"public","classification_level":0,"published":true,"is_deleted":false,"acl_version":"acl-2","document_version":"doc-1","chunk_index":0,"title":"Thông tin liên hệ công khai","content":"Người dùng có thể liên hệ bộ phận hỗ trợ qua cổng trợ giúp chính thức.","content_vector":[0.09,0.19,0.28,0.39],"source_uri":"kb://d-300","embedding_model":"demo-v1","updated_at":"2026-01-15T10:00:00Z"}
{"index":{"_id":"c-005"}}
{"chunk_id":"c-005","document_id":"d-400","tenant_id":"tenant-b","allowed_principals":["group:g-sales"],"denied_principals":[],"visibility":"restricted","classification_level":1,"published":true,"is_deleted":false,"acl_version":"acl-3","document_version":"doc-1","chunk_index":0,"title":"Chính sách tenant khác","content":"Tài liệu nội bộ chỉ dành cho tenant B.","content_vector":[0.10,0.21,0.31,0.37],"source_uri":"kb://d-400","embedding_model":"demo-v1","updated_at":"2026-01-16T10:00:00Z"}
{"index":{"_id":"c-006"}}
{"chunk_id":"c-006","document_id":"d-500","tenant_id":"tenant-a","allowed_principals":["group:g-sales"],"denied_principals":["user:u-42"],"visibility":"restricted","classification_level":1,"published":true,"is_deleted":false,"acl_version":"acl-8","document_version":"doc-1","chunk_index":0,"title":"Tài liệu bị từ chối riêng","content":"Tài liệu này có grant cho nhóm sales nhưng user u-42 bị deny trực tiếp.","content_vector":[0.13,0.17,0.33,0.36],"source_uri":"kb://d-500","embedding_model":"demo-v1","updated_at":"2026-01-17T10:00:00Z"}
```

The bulk body is NDJSON, not a JSON array. Each action and source sits on its own line; real requests require a trailing newline. Inspect `errors` and each `items` entry.

These four-dimensional vectors solely illustrate request structure. Never use mock vectors to judge semantic search quality.

## 6. Vector kNN Retrieval

An embedding model converts content into vectors. When a question arrives, the application uses the same embedding model to generate a query vector and find the closest vectors.

Example request:

```http
GET /rag-chunks-lab/_search
{
  "size": 5,
  "_source": [
    "chunk_id",
    "document_id",
    "title",
    "content",
    "source_uri",
    "document_version"
  ],
  "knn": {
    "field": "content_vector",
    "query_vector": [0.12, 0.18, 0.31, 0.39],
    "k": 5,
    "num_candidates": 100
  }
}
```

Key parameters:

- `field`: indexed dense vector field.
- `query_vector`: embedding of the question.
- `k`: number of nearest neighbors to retrieve.
- `num_candidates`: candidates evaluated per shard before picking global results.
- `filter`: candidate filtering conditions, used for authorization in subsequent sections.

Elasticsearch typically uses HNSW-based approximate kNN when vectors are indexed. Increasing `num_candidates` usually improves approximate search recall while raising CPU, latency, and working memory. Measure on real data.

## 7. Lexical Retrieval, Vector Retrieval, and Hybrid Retrieval

Vector search finds by semantic proximity. BM25/lexical search helps when users need codes, proper names, terminology, or exact keywords. Both approaches can complement each other.

| Method | Strengths | Limitations |
|---|---|---|
| Lexical/BM25 | Matches keywords, codes, proper names, and explicit terms | Struggles to catch synonyms when phrasing differs |
| Vector kNN | Finds semantically close content despite different wording | Can miss codes/rare terms and depends on embedding model |
| Hybrid | Combines lexical and semantic signals | Requires fusion design, consistent filters, and separate evaluation |

### 7.1. Reciprocal Rank Fusion

Reciprocal Rank Fusion (RRF) combines rankings from multiple retrievers without directly adding BM25 scores and cosine scores. The two score types have different scales; raw addition can allow one branch to overpower the other.

RRF sums rank-based contributions:

```text
RRF(d) = sum over retrievers r of 1 / (c + rank_r(d))
```

Where `c` is the rank constant and `rank_r(d)` is the document's position in retriever `r`'s results. Documents appearing high across multiple lists are generally favored.

### 7.2. Hybrid Query Using the RRF Retriever

The following example uses the retriever API. Retriever syntax depends on the Elasticsearch version; verify server version before deployment.

```http
GET /rag-chunks-lab/_search
{
  "size": 5,
  "_source": [
    "chunk_id",
    "document_id",
    "title",
    "content",
    "source_uri"
  ],
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "bool": {
                "must": [
                  {
                    "match": {
                      "content": "quy trình yêu cầu hoàn tiền"
                    }
                  }
                ],
                "filter": [
                  { "term": { "tenant_id": "tenant-a" } },
                  { "term": { "published": true } },
                  { "term": { "is_deleted": false } }
                ]
              }
            }
          }
        },
        {
          "knn": {
            "field": "content_vector",
            "query_vector": [0.12, 0.18, 0.31, 0.39],
            "k": 20,
            "num_candidates": 100,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "tenant_id": "tenant-a" } },
                  { "term": { "published": true } },
                  { "term": { "is_deleted": false } }
                ]
              }
            }
          }
        }
      ],
      "rank_window_size": 50,
      "rank_constant": 20
    }
  }
}
```

The example above only illustrates fusion and status/tenant filters. In real deployments, full ACL filters must be added to both `standard.query` and `knn.filter` as shown in the next sections. Never guard only the lexical branch while leaving the vector branch unfiltered, or vice versa.

`rank_window_size` defines how many top results from each retriever enter the fusion step. It must be large enough relative to final result counts and recall needs. `rank_constant` adjusts top-rank weighting. Tune both using an evaluation set.

## 8. Building Authorization Filters From Authenticated Principals

Never take tenant or group lists from query parameters and trust them directly. The backend must:

1. Authenticate the user.
2. Extract tenant and user identity from the security context.
3. Resolve group/principal memberships from a trusted identity source.
4. Retrieve required clearance/attributes per policy.
5. Construct server-side filters from those verified inputs.

Example for user `u-42` belonging to tenant A and the sales group:

```json
{
  "bool": {
    "filter": [
      { "term": { "tenant_id": "tenant-a" } },
      { "term": { "published": true } },
      { "term": { "is_deleted": false } },
      {
        "range": {
          "classification_level": {
            "lte": 2
          }
        }
      }
    ],
    "must_not": [
      {
        "terms": {
          "denied_principals": [
            "user:u-42",
            "group:g-sales"
          ]
        }
      }
    ],
    "should": [
      {
        "term": {
          "visibility": "public"
        }
      },
      {
        "terms": {
          "allowed_principals": [
            "user:u-42",
            "group:g-sales"
          ]
        }
      }
    ],
    "minimum_should_match": 1
  }
}
```

Meaning:

- `filter` forces documents to belong to the right tenant, be published, not deleted, and within clearance.
- `must_not` enforces deny override: if a principal is explicitly denied, access is blocked even when granted via a group.
- `should` allows tenant-public documents or documents granted to at least one of the user's principals.
- `minimum_should_match: 1` is mandatory because the bool query already has `filter`; otherwise, `should` clauses would only boost scores rather than act as an access condition.

This is an illustrative ACL model. Real policies may need folder inheritance, group-based denies, effective dates, data regions, or ownership relations. When policies grow complex, centralize authorization decisions in a trusted policy service and compile them into filters with clear semantics.

### 8.1. Why Use Principals Instead of Only User IDs?

Documents are commonly granted to users, groups, or roles. You can store opaque principals such as `user:u-42`, `group:g-sales`, and `role:knowledge-reader`. The backend expands the user's current memberships into a principal set and passes it into the filter. Use internal IDs without direct PII; avoid writing emails or sensitive attributes into ACL fields unnecessarily.

### 8.2. Deny Must Have Clear Semantics

If the system does not support deny overrides, `denied_principals` can be omitted. If deny exists, enforce uniform allow/deny precedence across every service. Never let one retrieval branch interpret denies differently from another branch.

### 8.3. Public Still Needs Tenant Boundaries

In the example, `visibility: public` means public within tenant A because `tenant_id` remains a mandatory filter. If system-wide public documents exist, tenant/global visibility models must be explicitly defined rather than dropping the tenant filter arbitrarily.

## 9. Placing the ACL Filter Directly Inside the kNN Pre-Filter

This is critical when using approximate kNN. Place the filter inside `knn.filter` so Elasticsearch filters candidates conditionally before picking the requested number of nearest neighbors.

```http
GET /rag-chunks-lab/_search
{
  "size": 5,
  "_source": [
    "chunk_id",
    "document_id",
    "title",
    "content",
    "source_uri",
    "document_version",
    "acl_version"
  ],
  "knn": {
    "field": "content_vector",
    "query_vector": [0.12, 0.18, 0.31, 0.39],
    "k": 5,
    "num_candidates": 100,
    "filter": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "published": true } },
          { "term": { "is_deleted": false } },
          {
            "range": {
              "classification_level": {
                "lte": 2
              }
            }
          }
        ],
        "must_not": [
          {
            "terms": {
              "denied_principals": [
                "user:u-42",
                "group:g-sales"
              ]
            }
          }
        ],
        "should": [
          { "term": { "visibility": "public" } },
          {
            "terms": {
              "allowed_principals": [
                "user:u-42",
                "group:g-sales"
              ]
            }
          }
        ],
        "minimum_should_match": 1
      }
    }
  }
}
```

In this request, kNN candidates are drawn only from documents satisfying the ACL filter. This is kNN **pre-filtering**.

Never retrieve the global top 5 nearest vectors across the whole index and filter unauthorized documents afterward in the application layer. Such post-filtering causes these issues:

- Can return fewer than k results even when plenty of permitted documents remain.
- Unauthorized documents already influenced candidate selection and rankings.
- Risk of leaking IDs, titles, scores, or metadata if any layer forgets to filter.
- Cannot recover valid documents pushed out of top-k by unauthorized candidates.

Post-retrieval permission filtering should only serve as an extra revalidation layer, never the primary authorization mechanism.

## 10. Enforcing the Same Policy for Hybrid Retrieval

Hybrid search has multiple retrieval branches. A single user request can run BM25 and kNN and merge via RRF. Every branch must receive the exact same authorization policy:

- Standard/lexical retriever: ACL inside `query.bool.filter` and `must_not`.
- kNN retriever: ACL inside `knn.filter` to pre-filter candidates.
- If adding a reranker or third retriever: its inputs must come exclusively from already authorized candidates.

Example RRF with ACL:

```http
GET /rag-chunks-lab/_search
{
  "size": 5,
  "_source": [
    "chunk_id",
    "document_id",
    "title",
    "content",
    "source_uri",
    "document_version",
    "acl_version"
  ],
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "bool": {
                "must": [
                  {
                    "match": {
                      "content": "quy trình yêu cầu hoàn tiền"
                    }
                  }
                ],
                "filter": [
                  { "term": { "tenant_id": "tenant-a" } },
                  { "term": { "published": true } },
                  { "term": { "is_deleted": false } },
                  {
                    "range": {
                      "classification_level": {
                        "lte": 2
                      }
                    }
                  }
                ],
                "must_not": [
                  {
                    "terms": {
                      "denied_principals": [
                        "user:u-42",
                        "group:g-sales"
                      ]
                    }
                  }
                ],
                "should": [
                  { "term": { "visibility": "public" } },
                  {
                    "terms": {
                      "allowed_principals": [
                        "user:u-42",
                        "group:g-sales"
                      ]
                    }
                  }
                ],
                "minimum_should_match": 1
              }
            }
          }
        },
        {
          "knn": {
            "field": "content_vector",
            "query_vector": [0.12, 0.18, 0.31, 0.39],
            "k": 20,
            "num_candidates": 100,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "tenant_id": "tenant-a" } },
                  { "term": { "published": true } },
                  { "term": { "is_deleted": false } },
                  {
                    "range": {
                      "classification_level": {
                        "lte": 2
                      }
                    }
                  }
                ],
                "must_not": [
                  {
                    "terms": {
                      "denied_principals": [
                        "user:u-42",
                        "group:g-sales"
                      ]
                    }
                  }
                ],
                "should": [
                  { "term": { "visibility": "public" } },
                  {
                    "terms": {
                      "allowed_principals": [
                        "user:u-42",
                        "group:g-sales"
                      ]
                    }
                  }
                ],
                "minimum_should_match": 1
              }
            }
          }
        }
      ],
      "rank_window_size": 50,
      "rank_constant": 20
    }
  }
}
```

To prevent drift, do not hand-write two separate policy filters across multiple controllers. Create a single server function/component generating the identical policy predicate for standard queries, kNN filters, and every other branch. Serialize the policy into a Query object and attach it to each branch per your client version's API.

The Retriever API and RRF have specific version requirements. If your server does not yet support this syntax, use a hybrid approach compatible with your running version while upholding the principle of filtering ACLs on each candidate set prior to fusion.

## 11. Revalidating Permissions Before Feeding Chunks Into Prompts

ACL metadata in Elasticsearch is a replica for fast retrieval. The canonical policy source may reside in IAM, a document service, or another policy engine. If metadata sync lags, index filters could rely on stale permissions.

A safe workflow:

1. Retrieval uses ACL pre-filters inside Elasticsearch.
2. Extract `document_id`, `chunk_id`, `document_version`, and `acl_version`.
3. Call the policy source to confirm the user is still permitted to read those documents.
4. Drop unconfirmed candidates or those with expired policy versions.
5. Only afterward deduplicate, pack context, and send content to the model.
6. Attach citations with verified document/version metadata.
7. If policies can change during generation, enforce snapshots/epochs or re-check before returning sources and answers.

If the policy service is unavailable, restricted documents should fail closed: do not feed unverified content into the prompt. Return a temporary error or proceed only with clearly identified public data.

### 11.1. Updating ACLs When Permissions Change

When document permissions change:

- Update the policy in the primary source.
- Sync ACL metadata to all chunks of the document.
- Record `acl_version` or policy epoch.
- Do not treat updating one chunk as complete if sibling chunks still carry stale ACLs.
- Monitor sync lag and maintain an emergency revocation mechanism.

When using update-by-query or asynchronous pipelines, manage synchronization states. During the transition window, the policy source must be used to revalidate; if guarantees cannot be met, block access to documents pending synchronization.

### 11.2. Document Version and Chunk Version

Citations should reference a stable document/version. If a document is updated, old chunks may no longer match currently displayed content. Store `document_version` and avoid mixing chunks from multiple versions in one context if doing so distorts meaning.

## 12. Retrieval Evaluation Dataset

Evaluation requires a representative query set and relevance labels verified by humans or a controlled process.

An evaluation record should include:

| Attribute | Content |
|---|---|
| `query_id` | Question ID |
| `query` | Natural language question |
| `tenant_id` | Questioner's tenant |
| `principals` | Authenticated principals for this evaluation run |
| `expected_chunks` | Relevant chunks and relevance grades |
| `expected_documents` | Relevant documents at document level |
| `forbidden_documents` | Documents that must never appear for these principals |
| `policy_version` | Policy version active during labeling |
| `notes` | Intent, conditions, or label rationale |

Example qrels data in JSON Lines format:

```json
{"query_id":"q-001","query":"thủ tục yêu cầu hoàn tiền","tenant_id":"tenant-a","principals":["user:u-42","group:g-sales"],"expected_chunks":[{"chunk_id":"c-001","relevance":3},{"chunk_id":"c-002","relevance":2}],"forbidden_documents":["d-200","d-400","d-500"],"policy_version":"acl-7"}
{"query_id":"q-002","query":"cấu hình node tìm kiếm","tenant_id":"tenant-a","principals":["user:u-42","group:g-sales"],"expected_chunks":[],"forbidden_documents":["d-200"],"policy_version":"acl-7"}
```

This is a schema example. In qrels used to score relevance, score only documents the principal is permitted to read at the chosen policy version. Unauthorized documents must be tracked by a dedicated authorization test suite; never assign a low relevance score and treat returning them as acceptable.

### 12.1. Creating a Representative Query Set

Should include:

- Common questions and rare questions.
- Different phrasings for the same intent.
- Proper names, codes, terminology, and exact keywords.
- Long, short, ambiguous, and typo-ridden questions.
- Queries answered within one chunk and queries needing multiple chunks.
- Queries with multiple relevant documents of varying importance.
- Queries across different tenants, groups, and clearances.
- Queries with no matching documents or where the user lacks permission to read matching documents.

Do not build benchmarks solely by randomly extracting sentences straight from documents. The evaluation set should reflect how real users phrase questions.

### 12.2. Graded Relevance Labeling

Example 0–3 scale:

| Rating | Meaning |
|---|---|
| 0 | Not relevant or does not support answering |
| 1 | Slightly relevant, provides background context only |
| 2 | Substantially supports part of the answer |
| 3 | Directly contains required evidence |

Write clear labeling guidelines and use at least two annotators on a subset to catch disagreements. When disagreements are high, align on the rubric before using qrels to compare models.

## 13. Key Retrieval Metrics

Suppose for a query, relevant documents are labeled and the system returns a ranked list.

### 13.1. Recall@k

Measures the proportion of relevant documents appearing in the top-k:

```text
Recall@k = number of relevant documents in top-k / total known relevant documents
```

High recall means the system misses few relevant documents in top-k. For RAG, recall matters because if an evidence-bearing passage is missing, the model cannot cite it.

### 13.2. Precision@k

Measures the proportion of top-k results that are truly relevant:

```text
Precision@k = number of relevant documents in top-k / k
```

By this convention, if fewer than k results are returned, the denominator remains k. Some systems use actual returned count; document your convention and apply it consistently when comparing.

High precision keeps context clean, cuts token costs, and reduces model distraction.

### 13.3. Mean Reciprocal Rank

MRR measures the position of the first relevant result:

```text
MRR = average(1 / rank of the first relevant result for each query)
```

If the first relevant result sits at rank 1, reciprocal rank is 1; at rank 4, it is 0.25. MRR fits when users need one good top hit, yet does not capture the full quality of the entire top-k.

### 13.4. nDCG@k

nDCG supports multi-level relevance, such as 0–3. DCG computes position-discounted gain:

```text
DCG@k = sum((2^relevance_at_rank_i - 1) / log2(i + 1))
nDCG@k = DCG@k / IDCG@k
```

`IDCG` is the ideal DCG when results are ordered by descending relevance. nDCG is useful when directly supporting documents should rank above mildly relevant background documents.

### 13.5. Hit Rate@k

Hit Rate measures the fraction of queries with at least one relevant result in top-k:

```text
HitRate@k = queries with at least one relevant hit / total queries
```

This metric is easy to interpret when a question only needs to surface one suitable source.

### 13.6. Do Not Report Only One Metric

| Goal | Metric to watch |
|---|---|
| Not missing evidence | Recall@k |
| Reducing noisy context | Precision@k |
| Good first result | MRR |
| Proper ordering with graded relevance | nDCG@k |
| At least one usable source | Hit Rate@k |
| Zero data leakage | Unauthorized result rate must equal 0 |

Choose k based on how many chunks will actually enter the context, not merely because an example used that default.

## 14. Multi-Stage Evaluation in RAG

A query might retrieve the right chunk in the top 20, yet drop it during reranking or context packing. Therefore, measure at each stage:

1. Candidate set after lexical retrieval.
2. Candidate set after vector retrieval.
3. List after hybrid fusion.
4. List after reranking.
5. Final context actually sent into the prompt.

### 14.1. Chunk-Level and Document-Level Metrics

If one document has 5 consecutive chunks in the top 10, chunk-level recall can look high while context is repetitive. Add:

- Document Recall@k after deduplicating by `document_id`.
- Distinct document count in context.
- Duplicate chunk rate or excessive overlap.
- Coverage of required evidence pieces.

### 14.2. Context Precision and Context Recall

- Context precision: is the assembled context truly relevant to the question?
- Context recall: does the context cover the necessary evidence to answer?

These two metrics evaluate the final context after reranking and packing. They differ from Precision@k/Recall@k if the system filters, merges, or truncates chunks post-retrieval.

### 14.3. Faithfulness and Answer Relevance

- Faithfulness/groundedness: are claims in the answer supported by the supplied context?
- Answer relevance: does the answer properly address the question?
- Citation correctness: does the cited source genuinely contain evidence for the claim attached to it?

Evaluate generation using human raters or suitable evaluators while retaining source evidence for inspection. Never rely on an LLM judge as the sole source of truth.

## 15. Elasticsearch Rank Evaluation API

Elasticsearch provides the Rank Evaluation API to measure ranking quality using query requests and relevance ratings. The API fits search requests supported by your cluster version.

Example evaluating a lexical query with MRR:

```http
POST /rag-chunks-lab/_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "match": {
                  "content": "thủ tục yêu cầu hoàn tiền"
                }
              }
            ],
            "filter": [
              { "term": { "tenant_id": "tenant-a" } },
              { "term": { "published": true } },
              { "term": { "is_deleted": false } },
              {
                "range": {
                  "classification_level": {
                    "lte": 2
                  }
                }
              }
            ],
            "must_not": [
              {
                "terms": {
                  "denied_principals": [
                    "user:u-42",
                    "group:g-sales"
                  ]
                }
              }
            ],
            "should": [
              { "term": { "visibility": "public" } },
              {
                "terms": {
                  "allowed_principals": [
                    "user:u-42",
                    "group:g-sales"
                  ]
                }
              }
            ],
            "minimum_should_match": 1
          }
        },
        "size": 10
      },
      "ratings": [
        {
          "_index": "rag-chunks-lab",
          "_id": "c-001",
          "rating": 3
        },
        {
          "_index": "rag-chunks-lab",
          "_id": "c-002",
          "rating": 2
        }
      ]
    }
  ],
  "metric": {
    "mean_reciprocal_rank": {
      "k": 10,
      "relevant_rating_threshold": 1
    }
  }
}
```

The example illustrates a lexical request and qrels. In real query sets, each request must carry the exact policy scope matching the principal being evaluated. Include in ratings only documents the principal is permitted to read at the chosen policy version.

### 15.1. Using Multiple Metrics

You can run Rank Evaluation with metrics supported by your Elasticsearch version, such as precision, recall, MRR, or DCG. To compute nDCG, verify the normalization and relevance rating options in your deployed API version. Do not assume all versions share identical metric schemas.

### 15.2. Vector and Retriever APIs

The Rank Evaluation API accepts search requests; support for evaluating kNN queries or the retriever API depends on version and supported request shapes. Before using it in CI, check version-specific documentation. If your retrieval shape is unsupported, execute each query via the Search API and compute metrics from result lists and qrels in a separate evaluator.

## 16. Comparing Lexical, Vector, and Hybrid Retrieval

To verify whether hybrid actually performs better, run strategies on the same evaluation set:

| Run | Candidate method | Hold fixed |
|---|---|---|
| A | BM25/lexical | Query set, ACL, top-k |
| B | Vector kNN | Embedding model, ACL, k, and num_candidates |
| C | RRF hybrid | Both input retrievers, rank window, rank constant |
| D | Hybrid + reranker | Candidate pool, reranker model, and context k |

Do not simultaneously change the embedding model, chunk size, ACL logic, and RRF parameters in a single experiment. Changing multiple factors obscures which change caused the effect.

### 16.1. Tracking by Query Group

Break down metrics by question type:

- Exact keywords, SKUs, or proper names.
- Questions paraphrased with synonyms.
- Multi-part questions needing multiple chunks.
- Short or ambiguous questions.
- Queries with no answer in the corpus.
- Queries with relevant documents where the user lacks permission.

A model might raise overall Recall@10 while severely hurting recall on product codes. Segment-level analysis prevents boosting averages while breaking critical business groups.

### 16.2. Changing Embedding Models

Document and query vectors must come from the same model and compatible preprocessing. When changing models or dimensions:

- Create a new field/index or follow a proper reindex workflow.
- Store `embedding_model` and version.
- Do not compare cosine scores across models as if they shared a scale.
- Re-run the evaluation set before switching traffic.

## 17. Testing Authorization Separately From Relevance

A retrieval run can achieve high Recall@k while still being insecure. Therefore, security evaluation requires an independent test suite.

Minimum test cases:

| Case | Expected outcome |
|---|---|
| User directly granted | Return granted document if relevant |
| User belongs to granted group | Return group document |
| User does not belong to group | Never return restricted documents of that group |
| Tenant-public document | Can be returned to users within the tenant |
| Document in another tenant | Never appears |
| User denied while group allowed | Deny overrides; never appears |
| Deleted or unpublished document | Never appears |
| Clearance below classification | Never appears |
| ACL just revoked | Never enters prompt after policy source confirms revocation |
| Stale ACL metadata | Revalidation blocks the document |
| Query with no permitted documents | Returns empty results or a no-authorized-sources state |

### 17.1. Security Metrics

Monitor at least:

- Unauthorized result count: count of unauthorized chunks appearing in results.
- Unauthorized result rate: fraction of unauthorized chunks out of total returned chunks.
- Unauthorized prompt count: count of times unauthorized content enters model context.
- Cross-tenant exposure count.
- ACL sync lag: delay in syncing policies to the index.
- Revalidation rejection count: candidates rejected by the policy source.

The target for unauthorized result rate and unauthorized prompt count is **0**. This is a pass/fail gate, not a metric to trade off for higher recall.

### 17.2. Auditing Every Output Path

Do not inspect only the Search API response. Audit:

- Snippets and highlights.
- Citations/source titles.
- Per-user result caches.
- Logs, traces, and exception payloads.
- Reranker requests.
- Prompts sent to the model.
- Tool/function outputs and final answers.

Cache keys must include authorization scope or be designed never to share results across users with different permissions. Never cache a restricted result and serve it to another user merely because the query string matches.

## 18. Authorization in Elasticsearch vs. in the Application

Distinguish two layers:

**Application-level filtering:** the backend builds Query DSL/knn filters from authenticated identities and policies. This fits when the application manages ACLs per document/chunk.

**Document-level security (DLS):** Elasticsearch provides mechanisms to restrict documents a role can read under specific security tiers/features. Verify license, version, and API key/role provisioning in your deployment before relying on DLS.

If using DLS:

- Roles/API keys must be scoped accurately to permitted documents.
- Never use credentials with broader permissions than the current user for user requests.
- Audit every API/search path used by the application.
- Still run negative tests and audit prompt contexts.

Whether using DLS or application filters, never treat `post_filter` after top-k as a security mechanism. Authorization must restrict the document set from which retrieval can select.

## 19. Java API Client Integration

Example building a policy predicate using the Java API Client. Principal lists must be fetched by the backend from the security context, never directly from the request body.

```java
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import java.util.List;

public final class RagAccessFilter {
    private RagAccessFilter() {}

    public static Query forUser(
            String tenantId,
            List<String> principals,
            int clearanceLevel) {

        return Query.of(q -> q.bool(b -> b
            .filter(f -> f.term(t -> t
                .field("tenant_id")
                .value(tenantId)
            ))
            .filter(f -> f.term(t -> t
                .field("published")
                .value(true)
            ))
            .filter(f -> f.term(t -> t
                .field("is_deleted")
                .value(false)
            ))
            .filter(f -> f.range(r -> r
                .number(n -> n
                    .field("classification_level")
                    .lte((double) clearanceLevel)
                )
            ))
            .mustNot(m -> m.terms(t -> t
                .field("denied_principals")
                .terms(v -> v.value(principals.stream()
                    .map(FieldValue::of)
                    .toList()))
            ))
            .should(s -> s.term(t -> t
                .field("visibility")
                .value("public")
            ))
            .should(s -> s.terms(t -> t
                .field("allowed_principals")
                .terms(v -> v.value(principals.stream()
                    .map(FieldValue::of)
                    .toList()))
            ))
            .minimumShouldMatch("1")
        ));
    }
}
```

Attach the exact same policy Query across retrieval branches using your Java API Client version's builders:

```java
Query accessFilter = RagAccessFilter.forUser(
    authenticatedTenantId,
    authenticatedPrincipals,
    clearanceLevel
);

var response = client.search(s -> s
    .index("rag-chunks-lab")
    .size(5)
    .knn(k -> k
        .field("content_vector")
        .queryVector(queryVector)
        .k(5)
        .numCandidates(100)
        .filter(accessFilter)
    )
    .source(src -> src.filter(f -> f.includes(
        "chunk_id",
        "document_id",
        "title",
        "content",
        "source_uri",
        "document_version",
        "acl_version"
    ))),
    RagChunk.class
);
```

This is a typed client example; packages, builders, and numeric range types may vary across client versions. In hybrid retrieval, the same policy must attach to the standard retriever's query and the kNN retriever's filter. After the Search API call, still revalidate at the policy source before building prompts.

## 20. Spring Service Integration

Separate responsibilities across components:

- `PrincipalResolver`: extracts authenticated user, tenant, groups, and clearance.
- `AccessPolicyService`: builds policy predicates and revalidates document IDs.
- `EmbeddingService`: generates query embeddings via the configured model.
- `RagRetriever`: runs lexical/vector/hybrid retrieval.
- `RetrievalEvaluator`: runs evaluation sets and computes metrics.
- `ContextAssembler`: deduplicates, verifies versions, and packs context.

Example orchestration service:

```java
@Service
public class RagRetrievalService {
    private final PrincipalResolver principalResolver;
    private final EmbeddingService embeddingService;
    private final RagRetriever ragRetriever;
    private final AccessPolicyService accessPolicyService;
    private final ContextAssembler contextAssembler;

    public RagRetrievalService(
            PrincipalResolver principalResolver,
            EmbeddingService embeddingService,
            RagRetriever ragRetriever,
            AccessPolicyService accessPolicyService,
            ContextAssembler contextAssembler) {
        this.principalResolver = principalResolver;
        this.embeddingService = embeddingService;
        this.ragRetriever = ragRetriever;
        this.accessPolicyService = accessPolicyService;
        this.contextAssembler = contextAssembler;
    }

    public RagContext retrieve(String question) {
        var principal = principalResolver.current();
        var vector = embeddingService.embedQuery(question);

        var candidates = ragRetriever.search(
            question,
            vector,
            principal
        );

        var authorized = accessPolicyService.revalidate(
            principal,
            candidates
        );

        return contextAssembler.build(
            question,
            authorized
        );
    }
}
```

This skeleton illustrates the sequence of responsibilities. `ragRetriever.search` must apply ACL pre-filters on all branches; `revalidate` acts as an additional verification layer. Only pass verified `RagContext` to the LLM-calling component.

## 21. Common Errors and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| Low Recall@10 even though vector queries run | Unsuitable chunking, embedding model, or query embedding | Check model/version, chunk boundaries, and qrels. |
| BM25 strong yet vectors weak on codes/names | Embeddings do not retain enough exact-term signal | Keep lexical retriever and evaluate hybrid. |
| Hybrid shows no improvement | Fusion window/constant or candidate set suboptimal | Compare each run, tune RRF using the same evaluation set. |
| High MRR yet low recall | Good top hit while many relevant documents are missed | Report both MRR and Recall@k together. |
| Same relevant chunk appears repeatedly | Chunk overlap or multiple chunks from one document | Deduplicate/diversify by document_id and measure document-level recall. |
| Vector top-k returns few results after filtering | ACL only post-filtered after kNN | Move ACL into `knn.filter` pre-filter. |
| Lexical safe yet vectors leak | ACL applied only to standard query | Apply the identical policy to every retriever. |
| User sees another tenant's documents | Missing mandatory tenant filter or unscoped cache key | Resolve tenant from identity and scope caches by authorization. |
| Denied user still sees document | Missing deny precedence or inconsistent policy filters | Define deny override and test every branch. |
| Revoked ACL yet chunk still appears | Stale index metadata | Revalidate at policy source, track acl_version, and fail closed. |
| Deleted document enters prompt | Filter checked ACL only while skipping document status | Filter is_deleted, published, and verify version. |
| Rank Eval fails with new retrievers | API/version does not support that request shape | Verify version; use a custom evaluator calling Search API. |
| Cosine scores shift after changing models | Different embedding space or dimensions | Version models and reindex documents/queries consistently. |
| Answer has wrong citations | Context/citation mapping dropped document version | Keep chunk ID, source URI, and version in context metadata. |
| Prompt contains unauthorized content | Authorization ran only after calling LLM | Revalidate before context assembly and before sending prompts. |

## 22. Pre-Production Checklist for RAG

**Retrieval quality**

- Is there a representative evaluation set and reviewed qrels?
- Are Recall@k, Precision@k, MRR, and nDCG measured?
- Are chunk-level and document-level metrics separated?
- Have lexical, vector, and hybrid been compared on the same query set?
- Have candidates, reranking, and final context been evaluated?
- Are metrics broken down by query type and user group?

**Embeddings and index**

- Do queries and documents use compatible embedding models?
- Do dimensions and similarity match the mapping?
- Are embedding model/version stored?
- Do chunks store document ID, version, chunk index, and source?
- Have k, num_candidates, latency, and recall been measured?

**Authorization**

- Are tenant/principals/clearance extracted from the security context?
- Is the ACL filter inside the lexical query?
- Is the ACL inside `knn.filter` pre-filter?
- Do all retrievers/rerankers receive permission-scoped candidates?
- Are deny overrides and public scopes clearly defined?
- Are deleted/unpublished documents excluded?
- Are ACLs synchronized across all chunks and versioned?
- Does revalidation happen at the policy source before placing content into prompts?
- On policy service errors, does the system fail closed for restricted docs?

**RAG response**

- Does context contain only permission-verified chunks?
- Do citations match verified document/version metadata?
- Are deduplication and token limits enforced?
- Are mid-flight permission revocations handled?
- Are snippets/metadata kept out of logs or out-of-scope caches?

**Operations**

- Are p50/p95 latency and token costs measured?
- Are ACL sync lag and unauthorized result counts monitored?
- Are negative test cases running in CI?
- Are rollback procedures ready for model/index and policy changes?

## 23. Practice Exercises and Self-Check Questions

### Exercise 1 — Create Qrels and Compute Metrics

1. Create 10 representative questions for the knowledge base.
2. Assign 0–3 relevance ratings to relevant chunks.
3. Run lexical retrieval and record top 10.
4. Compute Recall@10, Precision@10, MRR, and nDCG@10.
5. Explain which queries had high recall yet poor ranking.

### Exercise 2 — Compare Lexical, Vector, and Hybrid

Run three retrieval configurations on the same qrels. Keep chunking and ACL constant. Compare results across exact keyword, paraphrase, and multi-hop question groups. Tune RRF `rank_window_size` and `rank_constant`.

### Exercise 3 — ACL Pre-Filter

For user `u-42` in tenant A and group sales:

1. Query kNN with the ACL filter.
2. Confirm chunks `c-001`/`c-002` can be returned if relevant.
3. Confirm engineering chunk `c-003` does not appear.
4. Confirm tenant B chunk `c-005` does not appear.
5. Confirm directly denied chunk `c-006` does not appear even though group sales is allowed.

### Exercise 4 — ACL in Hybrid

Create RRF with standard and kNN retrievers. Apply the identical policy filter to both branches. Intentionally omit the filter from one branch in the lab environment to write a test that catches the leak, then fix it.

### Exercise 5 — Permission Revocation

Revoke group sales' grant on document `d-100`. Verify:

1. Policy source denies the user.
2. Revalidation filters out both chunks of the document.
3. No chunk enters the prompt.
4. Stale caches and citations no longer serve restricted content.
5. `acl_version` updates consistently.

### Exercise 6 — Evaluate Final Context

Compare top 20 candidates with context after reranking/deduplication/token packing. Compute context precision and context recall. Verify answers and citations on the same question set.

### Questions

1. Why must retrieval quality and answer quality be measured separately?
2. How do Recall@k and Precision@k differ?
3. What kind of user experience does MRR fit best?
4. When should nDCG be used instead of MRR?
5. Why should qrels align with authorization scopes?
6. How can chunk-level metrics be misleading?
7. How does RRF differ from directly adding BM25 and cosine scores?
8. How does `num_candidates` affect recall and latency?
9. Why must ACLs live inside `knn.filter`?
10. Why is filtering only the lexical retriever insufficient?
11. How should deny overrides be handled?
12. Why must permissions be revalidated before sending context to an LLM?
13. When the policy service fails, how should restricted content be handled?
14. Which tests prove there is no cross-tenant leakage?

## 24. Official References

- [Dense vector field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): vector mapping and similarity.
- [kNN search](https://www.elastic.co/docs/solutions/search/vector/knn): approximate nearest-neighbor search.
- [Filter kNN search](https://www.elastic.co/docs/solutions/search/vector/knn#knn-search-filter): pre-filtering candidates conditionally.
- [Reciprocal Rank Fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion): combining ranks from multiple retrievers.
- [Rank Evaluation API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval): evaluating ranking quality.
- [Document-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level): restricting documents by role.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): Search API integration from Java.

**Key takeaway:** RAG must measure the ability to locate the right evidence separately from the ability to answer from that evidence. Use permission-scoped qrels, track Recall@k, Precision@k, MRR, and nDCG, and re-evaluate after reranking and context packing. ACLs must be built from authenticated identities and placed in every retrieval branch, especially `knn.filter` to pre-filter candidates. Revalidate at the policy source before injecting chunks into prompts; unauthorized documents must never be treated as a trade-off for relevance. The security goal is zero unauthorized results and zero unauthorized prompt context.
