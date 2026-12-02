# Đánh giá truy hồi cho RAG và phân quyền tài liệu trước khi trả kết quả

## 1. Vì sao RAG cần đánh giá truy hồi và kiểm tra quyền?

Một hệ thống Retrieval-Augmented Generation (RAG) thường thực hiện các bước:

1. Nhận câu hỏi từ người dùng.
2. Tạo embedding cho câu hỏi.
3. Tìm các đoạn tài liệu có liên quan trong Elasticsearch.
4. Chọn và sắp xếp lại các đoạn phù hợp.
5. Đưa ngữ cảnh vào prompt của mô hình sinh.
6. Trả lời cùng nguồn tham chiếu.

Chất lượng câu trả lời phụ thuộc trực tiếp vào hai điều kiện trước khi sinh:

- **Truy hồi đúng:** các đoạn liên quan phải xuất hiện trong tập kết quả, đủ chính xác và có thứ hạng phù hợp.
- **Truy hồi được phép:** mọi đoạn được dùng làm ngữ cảnh phải thuộc phạm vi người dùng có quyền đọc.

Một câu trả lời nghe hợp lý vẫn có thể sai nếu hệ thống bỏ sót đoạn chứa dữ kiện quan trọng. Ngược lại, một đoạn rất liên quan vẫn không được phép đưa vào prompt nếu người dùng không có quyền truy cập. Vì vậy, đánh giá relevance và kiểm tra authorization là hai phần riêng biệt của cùng một pipeline.

Bài thuộc chương **Vector và ngữ nghĩa** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế bộ dữ liệu đánh giá retrieval cho RAG với query, qrels và phạm vi quyền truy cập.
2. Tính Recall@k, Precision@k, MRR, nDCG và Hit Rate.
3. Phân biệt metric truy hồi với metric chất lượng câu trả lời.
4. Đánh giá lexical, vector và hybrid retrieval theo cùng một bộ query.
5. Dùng Rank Evaluation API cho các search request được phiên bản Elasticsearch hỗ trợ.
6. Thiết kế metadata ACL cho document/chunk.
7. Áp dụng tenant, principal, classification và trạng thái tài liệu làm filter trước khi trả kết quả.
8. Bảo đảm filter quyền được áp dụng đồng nhất cho lexical và kNN retrieval.
9. Kiểm tra lại quyền ở nguồn chính sách trước khi đưa nội dung vào prompt.
10. Xây dựng kiểm thử âm tính để phát hiện rò rỉ tài liệu.

## 2. Phân biệt chất lượng retrieval và chất lượng generation

RAG có nhiều tầng chất lượng. Không nên gộp tất cả thành một điểm số duy nhất.

| Tầng | Câu hỏi cần trả lời | Ví dụ chỉ số |
|---|---|---|
| Candidate retrieval | Đoạn liên quan có được tìm thấy không? | Recall@k, Hit Rate@k |
| Ranking | Đoạn tốt có nằm ở vị trí cao không? | MRR, nDCG@k, Precision@k |
| Context assembly | Ngữ cảnh cuối có đủ, ít trùng lặp và đúng giới hạn token không? | Context precision, context recall, duplicate rate |
| Generation | Câu trả lời có bám vào bằng chứng không? | Faithfulness/groundedness, answer relevance |
| Authorization | Có tài liệu nào ngoài phạm vi quyền được trả về hoặc đưa vào prompt không? | Unauthorized result rate, policy violation count |
| Vận hành | Hệ thống có đáp ứng thời gian và chi phí không? | p50/p95 latency, token cost, error rate |

Một retrieval tốt không bảo đảm generation tốt. Mô hình vẫn có thể diễn giải sai hoặc bỏ qua bằng chứng. Tương tự, câu trả lời tình cờ đúng không chứng minh retrieval đúng; mô hình có thể đã dùng kiến thức sẵn có thay vì nguồn được truy hồi.

Đối với tài liệu riêng tư, authorization là điều kiện bắt buộc. Không dùng một điểm relevance cao để bù cho một vi phạm quyền truy cập.

## 3. Pipeline RAG có kiểm tra quyền

```text
Người dùng + câu hỏi
        |
        v
Xác thực danh tính và lấy principal
        |
        v
Tạo query embedding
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
   Candidate chunks có ACL filter
             |
             v
Kiểm tra lại quyền tại policy source
             |
             v
   Deduplicate và pack context
             |
             v
      Gọi mô hình sinh
             |
             v
Kiểm tra nguồn/citation và trả lời
```

Quyền truy cập phải được áp dụng ngay trong từng nhánh truy hồi để Elasticsearch chỉ chọn candidate được phép. Kiểm tra lại ở policy source là lớp bảo vệ bổ sung khi metadata ACL trong index có thể chưa đồng bộ hoặc chính sách thay đổi trong lúc request đang chạy.

Không đưa nội dung chưa được xác minh quyền vào prompt rồi mới lọc câu trả lời. Khi nội dung đã được gửi đến mô hình, dữ liệu đã rời khỏi ranh giới truy hồi của ứng dụng.

## 4. Mô hình dữ liệu RAG: document và chunk

RAG thường chia một tài liệu thành nhiều chunk. Mỗi chunk là một document Elasticsearch để tìm kiếm độc lập.

Các field nên có:

| Field | Mapping gợi ý | Mục đích |
|---|---|---|
| `chunk_id` | `keyword` | ID duy nhất của chunk |
| `document_id` | `keyword` | Liên kết chunk về tài liệu gốc |
| `tenant_id` | `keyword` | Phạm vi tenant |
| `allowed_principals` | `keyword` | User/group/service được phép đọc |
| `denied_principals` | `keyword` | Principal bị từ chối rõ ràng nếu chính sách có deny |
| `visibility` | `keyword` | Ví dụ `public` hoặc `restricted` trong tenant |
| `classification_level` | `integer` | Cấp phân loại có thứ tự |
| `published`, `is_deleted` | `boolean` | Trạng thái xuất bản và xóa |
| `acl_version` | `keyword` | Phiên bản chính sách đã đồng bộ |
| `document_version` | `keyword` | Phiên bản nội dung |
| `chunk_index` | `integer` | Vị trí chunk trong tài liệu |
| `title` | `text` | Tiêu đề để lexical search |
| `content` | `text` | Nội dung chunk |
| `content_vector` | `dense_vector` | Embedding của chunk |
| `source_uri` | `keyword` | Nguồn tham chiếu |
| `embedding_model` | `keyword` | Phiên bản/model tạo vector |
| `updated_at` | `date` | Thời điểm cập nhật |

### 4.1. Chunk phải kế thừa quyền của tài liệu gốc

Nếu người dùng có quyền đọc tài liệu A, các chunk của A có thể được đưa vào tập truy hồi. Nếu quyền của A bị thu hồi, tất cả chunk thuộc A phải ngừng xuất hiện trong retrieval.

Khi index chunk, cần sao chép metadata quyền từ document gốc hoặc lưu một tham chiếu policy có thể kiểm tra. Không để chunk kế thừa quyền theo người tạo chunk hay theo người tải tài liệu lên một cách mặc định.

### 4.2. Chunking ảnh hưởng đến evaluation

Chunk quá ngắn có thể thiếu ngữ cảnh; chunk quá dài có thể chứa nhiều chủ đề và vượt ngân sách token. Chunk overlap có thể giúp giữ ngữ cảnh ở ranh giới, nhưng cũng làm nhiều chunk gần giống nhau cùng xuất hiện trong top-k.

Khi đánh giá, phải nói rõ relevance được gán ở cấp chunk hay cấp document. Nếu câu trả lời cần toàn bộ lập luận trong một tài liệu, chỉ đo chunk hit có thể đánh giá quá lạc quan hoặc quá thấp. Nên theo dõi cả chunk-level và document-level metrics.

## 5. Tạo index lab cho RAG

Ví dụ dùng vector bốn chiều để dễ đọc dữ liệu mẫu. Trong hệ thống thực tế, `dims` phải bằng số chiều embedding do model đang dùng tạo ra.

### Bước 1 — Tạo mapping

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

`number_of_replicas: 0` chỉ phục vụ lab một node. Production cần cấu hình replica theo yêu cầu sẵn sàng. `similarity: cosine` phù hợp khi embedding model và quy trình tạo vector được thiết kế cho cosine similarity; phải dùng cùng model/chuẩn hóa cho document và query.

### Bước 2 — Nạp các chunk mẫu

Principal trong ví dụ là mã định danh nội bộ: `user:u-42`, `group:g-sales` và `group:g-engineering`. Người dùng `u-42` thuộc nhóm sales.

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

Bulk body là NDJSON, không phải JSON array. Mỗi action và source là một dòng riêng; request thực tế cần newline cuối. Kiểm tra `errors` và từng `items`.

Các vector bốn chiều ở đây chỉ minh họa cấu trúc request. Không dùng vector giả lập để kết luận chất lượng semantic search.

## 6. Vector kNN retrieval

Embedding model chuyển nội dung thành vector. Khi có câu hỏi, ứng dụng dùng cùng embedding model để tạo query vector rồi tìm các vector gần nhất.

Ví dụ request:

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

Các tham số chính:

- `field`: dense vector field được index.
- `query_vector`: embedding của câu hỏi.
- `k`: số nearest neighbors cần lấy.
- `num_candidates`: số candidate được xem xét trên mỗi shard trước khi chọn kết quả toàn cục.
- `filter`: điều kiện lọc candidate, sẽ được dùng cho authorization ở các phần sau.

Elasticsearch thường dùng approximate kNN dựa trên HNSW khi vector được index. Tăng `num_candidates` thường cải thiện recall của bước tìm kiếm gần đúng nhưng tăng CPU, latency và bộ nhớ làm việc. Phải đo trên dữ liệu thật.

## 7. Lexical retrieval, vector retrieval và hybrid retrieval

Vector search tìm theo độ gần ngữ nghĩa. BM25/lexical search hữu ích khi người dùng cần mã, tên riêng, thuật ngữ hoặc từ khóa chính xác. Hai cách có thể bổ sung cho nhau.

| Phương pháp | Điểm mạnh | Hạn chế |
|---|---|---|
| Lexical/BM25 | Khớp từ khóa, mã, tên riêng và thuật ngữ rõ ràng | Khó bắt ý đồng nghĩa nếu từ ngữ khác nhau |
| Vector kNN | Tìm nội dung gần nghĩa dù cách diễn đạt khác | Có thể bỏ sót mã/từ hiếm và phụ thuộc embedding model |
| Hybrid | Kết hợp tín hiệu từ vựng và ngữ nghĩa | Cần thiết kế fusion, filter nhất quán và evaluation riêng |

### 7.1. Reciprocal Rank Fusion

Reciprocal Rank Fusion (RRF) kết hợp thứ hạng từ nhiều retriever mà không cần cộng trực tiếp BM25 score với cosine score. Hai loại score có thang đo khác nhau; cộng thô có thể khiến một nhánh lấn át nhánh còn lại.

RRF cộng đóng góp theo thứ hạng:

```text
RRF(d) = sum over retrievers r of 1 / (c + rank_r(d))
```

Trong đó `c` là rank constant và `rank_r(d)` là vị trí document trong kết quả của retriever `r`. Document xuất hiện cao trong nhiều danh sách thường được ưu tiên.

### 7.2. Hybrid query bằng RRF retriever

Ví dụ sau dùng retriever API. Cú pháp retriever phụ thuộc phiên bản Elasticsearch; kiểm tra server version trước khi triển khai.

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

Ví dụ trên chỉ minh họa fusion và các filter trạng thái/tenant. Khi triển khai thật, phải bổ sung đầy đủ ACL filter vào cả `standard.query` lẫn `knn.filter` như phần tiếp theo. Không được bảo vệ nhánh lexical nhưng để nhánh vector truy hồi không có filter, hoặc ngược lại.

`rank_window_size` xác định số kết quả đầu vào được xét từ mỗi retriever cho bước fusion. Nó phải đủ lớn so với số kết quả cuối và nhu cầu recall. `rank_constant` điều chỉnh mức ảnh hưởng của vị trí đầu bảng. Tune cả hai bằng evaluation set.

## 8. Xây dựng authorization filter từ principal đã xác thực

Không lấy tenant hoặc danh sách group từ query parameter rồi tin trực tiếp. Backend phải:

1. Xác thực người dùng.
2. Lấy tenant và user identity từ security context.
3. Lấy group/principal membership từ nguồn danh tính đáng tin cậy.
4. Lấy clearance/attribute cần thiết theo policy.
5. Tạo filter server-side từ các dữ liệu đó.

Ví dụ user `u-42` thuộc tenant A và group sales:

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

Ý nghĩa:

- `filter` buộc document thuộc đúng tenant, đã publish, chưa xóa và không vượt clearance.
- `must_not` áp dụng deny override: nếu principal bị deny rõ ràng thì không cho truy cập dù cũng có grant từ group.
- `should` cho phép document public trong tenant hoặc document có grant cho ít nhất một principal của người dùng.
- `minimum_should_match: 1` là bắt buộc vì bool query đã có filter; nếu không, các should clause có thể chỉ đóng vai trò tăng điểm thay vì điều kiện cho phép.

Đây là mô hình ACL minh họa. Policy thực tế có thể cần kế thừa folder, deny theo nhóm, thời hạn hiệu lực, vùng dữ liệu hoặc quan hệ ownership. Khi policy phức tạp, hãy chuẩn hóa quyết định authorization ở một policy service đáng tin cậy và biên dịch thành filter có semantics rõ ràng.

### 8.1. Vì sao dùng principal thay vì chỉ user ID?

Một tài liệu thường được cấp quyền cho user, group hoặc vai trò. Có thể lưu các principal opaque như `user:u-42`, `group:g-sales` và `role:knowledge-reader`. Backend mở rộng membership của người dùng thành tập principal hiện tại rồi đưa vào filter. Dùng ID nội bộ không chứa thông tin cá nhân trực tiếp; không ghi email hoặc dữ liệu nhạy cảm vào ACL field nếu không cần thiết.

### 8.2. Deny phải có semantics rõ ràng

Nếu hệ thống không hỗ trợ deny override, có thể bỏ `denied_principals`. Nếu có deny, cần thống nhất precedence giữa allow và deny trên mọi service. Không để một nhánh truy hồi diễn giải deny khác nhánh còn lại.

### 8.3. Public vẫn cần tenant boundary

Trong ví dụ, `visibility: public` có nghĩa public trong tenant A vì `tenant_id` vẫn là filter bắt buộc. Nếu có tài liệu công khai toàn hệ thống, mô hình tenant/global visibility phải được định nghĩa tường minh, không bỏ tenant filter một cách tùy tiện.

## 9. Đặt ACL filter ngay trong kNN pre-filter

Đây là điểm quan trọng khi dùng approximate kNN. Đặt filter trong phần `knn.filter` để Elasticsearch lọc candidate theo điều kiện trước khi chọn nearest neighbors đủ số lượng.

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

Trong request này, candidate kNN chỉ được lấy từ tập document thỏa ACL filter. Đây là **pre-filter** của kNN.

Không lấy top 5 vector gần nhất toàn index rồi mới loại document trái quyền ở tầng ứng dụng. Cách hậu lọc đó có các vấn đề:

- Có thể trả ít hơn k kết quả dù vẫn còn nhiều document hợp lệ.
- Document trái quyền đã ảnh hưởng việc chọn candidate và thứ hạng.
- Có nguy cơ làm lộ ID, title, score hoặc metadata nếu bất kỳ tầng nào quên lọc.
- Không thể khôi phục các document hợp lệ bị đẩy khỏi top-k bởi candidate trái quyền.

Lọc quyền sau retrieval chỉ nên là lớp revalidation bổ sung, không phải cơ chế authorization chính.

## 10. Áp dụng cùng policy cho hybrid retrieval

Hybrid search có nhiều nhánh truy hồi. Cùng một user request có thể chạy BM25 và kNN rồi hợp nhất bằng RRF. Mỗi nhánh phải nhận cùng một authorization policy:

- Standard/lexical retriever: ACL nằm trong `query.bool.filter` và `must_not`.
- kNN retriever: ACL nằm trong `knn.filter` để lọc candidate trước.
- Nếu thêm reranker hoặc retriever thứ ba: đầu vào của nó chỉ được lấy từ tập candidate đã được authorization.

Ví dụ RRF với ACL:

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

Để tránh drift, không nên viết hai policy filter độc lập bằng tay trong nhiều controller. Tạo một hàm/server component sinh cùng một policy predicate cho standard query, kNN filter và mọi nhánh khác. Có thể serialize policy thành Query object rồi gắn vào từng nhánh theo API của phiên bản client.

Retriever API và RRF có yêu cầu phiên bản cụ thể. Nếu server chưa hỗ trợ cú pháp này, dùng phương án hybrid tương thích với phiên bản đang chạy, nhưng vẫn giữ nguyên nguyên tắc filter ACL trên từng tập candidate trước khi fusion.

## 11. Kiểm tra lại quyền trước khi đưa chunk vào prompt

ACL metadata trong Elasticsearch là bản sao phục vụ truy hồi nhanh. Nguồn chính sách gốc có thể nằm trong IAM, document service hoặc policy engine khác. Nếu metadata chưa kịp đồng bộ, filter index có thể dựa trên quyền cũ.

Một quy trình an toàn:

1. Retrieval dùng ACL pre-filter trong Elasticsearch.
2. Lấy danh sách `document_id`, `chunk_id`, `document_version`, `acl_version`.
3. Gọi policy source để xác nhận người dùng hiện vẫn được đọc các document đó.
4. Loại candidate không được xác nhận hoặc có version policy không còn hiệu lực.
5. Chỉ sau đó mới deduplicate, pack context và gửi nội dung đến mô hình.
6. Gắn citation với document/version đã được xác minh.
7. Nếu policy có thể thay đổi trong lúc generation, áp dụng snapshot/epoch hoặc kiểm tra lại trước khi trả nguồn và câu trả lời.

Nếu policy service không sẵn sàng, với tài liệu restricted nên fail closed: không đưa nội dung chưa xác minh vào prompt. Có thể trả lỗi tạm thời hoặc chỉ tiếp tục với dữ liệu public được xác định rõ.

### 11.1. Cập nhật ACL khi quyền thay đổi

Khi tài liệu đổi quyền:

- Cập nhật policy ở nguồn chính.
- Đồng bộ ACL metadata đến mọi chunk của document.
- Ghi `acl_version` hoặc policy epoch.
- Không coi việc cập nhật một chunk là hoàn tất nếu các chunk khác vẫn mang ACL cũ.
- Theo dõi độ trễ đồng bộ và có cơ chế thu hồi khẩn cấp.

Nếu dùng update-by-query hoặc pipeline bất đồng bộ, cần quản lý trạng thái đồng bộ. Trong khoảng chuyển tiếp, policy source phải được dùng để revalidate; nếu không thể bảo đảm, chặn truy cập document đang chờ đồng bộ.

### 11.2. Document version và chunk version

Citation nên tham chiếu document/version ổn định. Nếu tài liệu được cập nhật, chunk cũ có thể không còn đúng với nội dung đang hiển thị. Lưu `document_version` và tránh trộn chunk từ nhiều phiên bản trong một context nếu điều đó làm sai nghĩa.

## 12. Bộ dữ liệu đánh giá retrieval

Đánh giá cần một tập query đại diện và nhãn relevance được con người hoặc quy trình có kiểm soát xác nhận.

Một record đánh giá nên có:

| Thuộc tính | Nội dung |
|---|---|
| `query_id` | ID câu hỏi |
| `query` | Câu hỏi tự nhiên |
| `tenant_id` | Tenant của người hỏi |
| `principals` | Tập principal đã xác thực trong lần đánh giá |
| `expected_chunks` | Chunk liên quan và mức relevance |
| `expected_documents` | Document liên quan ở cấp tài liệu |
| `forbidden_documents` | Tài liệu không được xuất hiện với principal này |
| `policy_version` | Phiên bản policy dùng khi gán nhãn |
| `notes` | Ý định, điều kiện hoặc giải thích nhãn |

Ví dụ dữ liệu qrels dạng JSON Lines:

```json
{"query_id":"q-001","query":"thủ tục yêu cầu hoàn tiền","tenant_id":"tenant-a","principals":["user:u-42","group:g-sales"],"expected_chunks":[{"chunk_id":"c-001","relevance":3},{"chunk_id":"c-002","relevance":2}],"forbidden_documents":["d-200","d-400","d-500"],"policy_version":"acl-7"}
{"query_id":"q-002","query":"cấu hình node tìm kiếm","tenant_id":"tenant-a","principals":["user:u-42","group:g-sales"],"expected_chunks":[],"forbidden_documents":["d-200"],"policy_version":"acl-7"}
```

Đây là ví dụ schema. Trong qrels dùng để tính relevance, chỉ chấm các document mà principal được phép truy cập tại policy version đã chọn. Tài liệu trái quyền phải được theo dõi bằng bộ kiểm thử authorization riêng; không gắn relevance thấp rồi coi việc trả ra là chấp nhận được.

### 12.1. Tạo query set đại diện

Nên bao gồm:

- Câu hỏi phổ biến và câu hỏi ít gặp.
- Cách diễn đạt khác nhau cho cùng một ý.
- Tên riêng, mã, thuật ngữ và từ khóa chính xác.
- Câu hỏi dài, ngắn, mơ hồ và có lỗi chính tả.
- Query có đáp án nằm trong một chunk và query cần nhiều chunk.
- Query có nhiều tài liệu liên quan nhưng mức quan trọng khác nhau.
- Query ở các tenant, group và clearance khác nhau.
- Query không có tài liệu phù hợp hoặc người hỏi không có quyền đọc tài liệu phù hợp.

Không chỉ tạo câu hỏi bằng cách rút ngẫu nhiên câu từ chính tài liệu rồi dùng chúng làm benchmark. Tập đánh giá nên phản ánh cách người dùng thật đặt câu hỏi.

### 12.2. Gán nhãn relevance theo thang điểm

Ví dụ thang 0–3:

| Rating | Ý nghĩa |
|---|---|
| 0 | Không liên quan hoặc không hỗ trợ trả lời |
| 1 | Có liên quan nhẹ, chỉ cung cấp bối cảnh |
| 2 | Hỗ trợ một phần đáng kể cho câu trả lời |
| 3 | Trực tiếp chứa bằng chứng cần thiết |

Viết hướng dẫn gán nhãn cụ thể và dùng ít nhất hai người đánh giá cho một phần dữ liệu để phát hiện bất đồng. Khi bất đồng lớn, thống nhất lại rubric trước khi dùng qrels để so sánh model.

## 13. Các metric retrieval quan trọng

Giả sử với một query, tập relevant documents đã được gán nhãn và hệ thống trả về danh sách xếp hạng.

### 13.1. Recall@k

Đo tỷ lệ tài liệu liên quan xuất hiện trong top-k:

```text
Recall@k = số relevant document trong top-k / tổng relevant document đã biết
```

Recall cao có nghĩa hệ thống ít bỏ sót tài liệu liên quan trong top-k. Với RAG, recall quan trọng vì thiếu đoạn chứa dữ kiện thì mô hình không thể trích dẫn đoạn đó.

### 13.2. Precision@k

Đo tỷ lệ kết quả top-k thực sự liên quan:

```text
Precision@k = số relevant document trong top-k / k
```

Theo quy ước này, nếu trả ít hơn k kết quả thì mẫu số vẫn là k. Một số hệ thống dùng số kết quả thực trả; hãy ghi rõ convention và dùng nhất quán khi so sánh.

Precision cao giúp context ít nhiễu, giảm chi phí token và giảm khả năng mô hình bị phân tán.

### 13.3. Mean Reciprocal Rank

MRR đo vị trí của kết quả relevant đầu tiên:

```text
MRR = average(1 / rank of the first relevant result for each query)
```

Nếu kết quả relevant đầu tiên ở vị trí 1, reciprocal rank bằng 1; ở vị trí 4, bằng 0,25. MRR phù hợp khi người dùng cần một kết quả đầu tiên tốt, nhưng không mô tả đầy đủ chất lượng của toàn bộ top-k.

### 13.4. nDCG@k

nDCG hỗ trợ relevance theo nhiều mức, ví dụ 0–3. DCG tính gain giảm dần theo vị trí:

```text
DCG@k = sum((2^relevance_at_rank_i - 1) / log2(i + 1))
nDCG@k = DCG@k / IDCG@k
```

`IDCG` là DCG lý tưởng khi các kết quả được sắp theo relevance giảm dần. nDCG hữu ích khi tài liệu hỗ trợ trực tiếp câu trả lời cần được xếp cao hơn tài liệu chỉ có liên quan nhẹ.

### 13.5. Hit Rate@k

Hit Rate đo tỷ lệ query có ít nhất một kết quả relevant trong top-k:

```text
HitRate@k = số query có ít nhất một hit relevant / tổng query
```

Metric này dễ diễn giải cho trường hợp một câu hỏi chỉ cần tìm được một nguồn phù hợp.

### 13.6. Không chỉ báo cáo một metric

| Mục tiêu | Metric nên xem |
|---|---|
| Không bỏ sót bằng chứng | Recall@k |
| Giảm context nhiễu | Precision@k |
| Kết quả đầu tiên tốt | MRR |
| Ưu tiên đúng thứ hạng với relevance nhiều mức | nDCG@k |
| Có ít nhất một nguồn dùng được | Hit Rate@k |
| Không rò rỉ dữ liệu | Unauthorized result rate phải bằng 0 |

Chọn k theo số chunk thực tế sẽ đưa vào context, không chọn k chỉ vì đó là giá trị mặc định của ví dụ.

## 14. Đánh giá nhiều tầng trong RAG

Một query có thể retrieve đúng chunk ở top 20 nhưng chunk đó bị loại khi rerank hoặc context packing. Vì vậy, đo ở từng điểm:

1. Candidate set sau lexical retrieval.
2. Candidate set sau vector retrieval.
3. Danh sách sau hybrid fusion.
4. Danh sách sau reranking.
5. Context cuối cùng thực sự được gửi vào prompt.

### 14.1. Chunk-level và document-level metrics

Nếu cùng một tài liệu có 5 chunk liên tiếp trong top 10, chunk-level recall có thể cao nhưng context bị lặp. Cần thêm:

- Document Recall@k sau khi deduplicate theo `document_id`.
- Số document distinct trong context.
- Tỷ lệ chunk trùng lặp hoặc overlap quá lớn.
- Mức bao phủ các phần bằng chứng cần thiết.

### 14.2. Context precision và context recall

- Context precision: phần context được đưa vào có thực sự liên quan đến câu hỏi không?
- Context recall: context có bao phủ các bằng chứng cần thiết để trả lời không?

Hai chỉ số này đánh giá context cuối, sau reranking và packing. Chúng khác Precision@k/Recall@k nếu hệ thống có bước chọn, gộp hoặc cắt chunk sau retrieval.

### 14.3. Faithfulness và answer relevance

- Faithfulness/groundedness: các khẳng định trong câu trả lời có được hỗ trợ bởi context đã cấp không?
- Answer relevance: câu trả lời có giải quyết đúng câu hỏi không?
- Citation correctness: nguồn trích dẫn có thực sự chứa bằng chứng cho khẳng định được gắn với nó không?

Đánh giá generation bằng người chấm hoặc evaluator phù hợp, đồng thời giữ lại bằng chứng nguồn để có thể kiểm tra. Không dùng LLM judge làm nguồn chân lý duy nhất.

## 15. Rank Evaluation API của Elasticsearch

Elasticsearch có Rank Evaluation API để đánh giá chất lượng xếp hạng dựa trên query request và relevance ratings. API phù hợp cho các search request mà phiên bản cluster hỗ trợ.

Ví dụ đánh giá lexical query với MRR:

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

Ví dụ trên minh họa lexical request và qrels. Với query set thực tế, mỗi request phải được gắn policy scope đúng với principal đang đánh giá. Chỉ đưa vào ratings những document mà principal có quyền đọc tại policy version đã chọn.

### 15.1. Dùng nhiều metric

Có thể chạy Rank Evaluation với các metric được phiên bản Elasticsearch hỗ trợ như precision, recall, MRR hoặc DCG. Để tính nDCG, kiểm tra tùy chọn normalize và relevance rating của API version đang triển khai. Không mặc định mọi version có cùng schema metric.

### 15.2. Vector và retriever API

Rank Evaluation API nhận các search request; khả năng đánh giá kNN query hoặc retriever API phụ thuộc phiên bản và dạng request được hỗ trợ. Trước khi dùng trong CI, kiểm tra tài liệu đúng version. Nếu không hỗ trợ dạng retrieval đang dùng, chạy từng query bằng Search API rồi tính metrics từ danh sách kết quả và qrels trong evaluator riêng.

## 16. So sánh lexical, vector và hybrid retrieval

Để biết hybrid có thực sự tốt hơn, chạy các chiến lược trên cùng một evaluation set:

| Run | Candidate method | Cần giữ cố định |
|---|---|---|
| A | BM25/lexical | Query set, ACL, top-k |
| B | Vector kNN | Embedding model, ACL, k và num_candidates |
| C | RRF hybrid | Hai retriever đầu vào, rank window, rank constant |
| D | Hybrid + reranker | Candidate pool, reranker model và context k |

Không thay đồng thời embedding model, chunk size, ACL logic và RRF parameters trong một thí nghiệm. Nếu thay nhiều yếu tố, không biết yếu tố nào tạo ra thay đổi.

### 16.1. Theo dõi theo nhóm query

Chia metric theo loại câu hỏi:

- Exact keyword, SKU hoặc tên riêng.
- Câu hỏi diễn đạt lại bằng từ đồng nghĩa.
- Câu hỏi nhiều ý cần nhiều chunk.
- Câu hỏi ngắn hoặc mơ hồ.
- Query không có câu trả lời trong corpus.
- Query có tài liệu relevant nhưng người hỏi không có quyền.

Một model có thể tăng overall Recall@10 nhưng giảm mạnh recall cho mã sản phẩm. Phân tích theo segment giúp tránh cải thiện trung bình nhưng làm hỏng nhóm nghiệp vụ quan trọng.

### 16.2. Thay đổi embedding model

Vector của document và query phải được tạo bởi cùng model và cùng cách tiền xử lý tương thích. Khi đổi model hoặc dimension:

- Tạo field/index mới hoặc quy trình reindex phù hợp.
- Lưu `embedding_model` và version.
- Không so cosine score giữa các model như thể chúng cùng thang đo.
- Chạy lại evaluation set trước khi chuyển traffic.

## 17. Kiểm thử authorization riêng với relevance

Một retrieval run có thể có Recall@k cao nhưng vẫn không an toàn. Vì vậy, security evaluation phải có bộ test độc lập.

Các trường hợp tối thiểu:

| Trường hợp | Kỳ vọng |
|---|---|
| User được grant trực tiếp | Trả document được grant nếu phù hợp |
| User thuộc group được grant | Trả document của group |
| User không thuộc group | Không trả document restricted của group đó |
| Document public trong tenant | Có thể trả cho user thuộc tenant |
| Document ở tenant khác | Không xuất hiện |
| User bị deny nhưng group có allow | Deny override, không xuất hiện |
| Document đã xóa hoặc chưa publish | Không xuất hiện |
| Clearance thấp hơn classification | Không xuất hiện |
| ACL vừa bị thu hồi | Không đưa vào prompt sau khi policy source xác nhận thu hồi |
| ACL metadata bị stale | Revalidation phải chặn document |
| Query không có tài liệu được phép | Trả empty result hoặc trạng thái không có nguồn được phép |

### 17.1. Security metrics

Theo dõi ít nhất:

- Unauthorized result count: số chunk không được phép xuất hiện trong kết quả.
- Unauthorized result rate: tỷ lệ chunk trái quyền trên tổng chunk trả về.
- Unauthorized prompt count: số lần nội dung trái quyền lọt vào context gửi mô hình.
- Cross-tenant exposure count.
- ACL sync lag: độ trễ đồng bộ policy vào index.
- Revalidation rejection count: số candidate bị policy source từ chối.

Mục tiêu của unauthorized result rate và unauthorized prompt count là **0**. Đây là tiêu chí pass/fail, không phải metric có thể đánh đổi lấy recall cao hơn.

### 17.2. Kiểm tra mọi đường ra

Không chỉ kiểm tra Search API response. Cần kiểm tra:

- Snippet và highlight.
- Citation/source title.
- Cache kết quả theo user.
- Log, trace và exception payload.
- Reranker request.
- Prompt gửi đến model.
- Tool/function output và câu trả lời cuối.

Cache key phải bao gồm authorization scope hoặc được thiết kế để không dùng chung kết quả giữa người dùng có quyền khác nhau. Không cache một kết quả restricted rồi trả cho user khác chỉ vì query string giống nhau.

## 18. Phân quyền ở Elasticsearch và ở ứng dụng

Có hai lớp cần phân biệt:

**Application-level filtering:** backend tạo Query DSL/knn filter dựa trên danh tính và policy đã xác thực. Cách này phù hợp khi ứng dụng quản lý ACL theo document/chunk.

**Document-level security (DLS):** Elasticsearch có cơ chế giới hạn document mà role được phép đọc trong một số gói/tính năng bảo mật. Cần kiểm tra license, phiên bản và cách cấp API key/role của deployment trước khi dựa vào DLS.

Nếu dùng DLS:

- Role/API key phải được cấp đúng phạm vi document.
- Không dùng credential có quyền rộng hơn user hiện tại cho request người dùng.
- Kiểm tra mọi API/search path mà ứng dụng sử dụng.
- Vẫn cần test negative cases và kiểm tra prompt context.

Dù dùng DLS hay application filter, không được xem `post_filter` sau top-k là cơ chế bảo mật. Authorization phải giới hạn tập document mà retrieval có thể chọn.

## 19. Tích hợp Java API Client

Ví dụ tạo policy predicate bằng Java API Client. Danh sách principal phải được backend lấy từ security context, không lấy trực tiếp từ request body.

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

Gắn cùng policy Query vào các nhánh retrieval theo builder của phiên bản Java API Client đang dùng:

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

Đây là ví dụ typed client; package, builder và kiểu numeric range có thể thay đổi theo phiên bản client. Trong hybrid retrieval, policy tương tự phải được gắn vào query của standard retriever và filter của kNN retriever. Sau Search API vẫn cần revalidate ở policy source trước khi tạo prompt.

## 20. Tích hợp Spring service

Tách trách nhiệm thành các thành phần:

- `PrincipalResolver`: lấy user, tenant, groups và clearance đã xác thực.
- `AccessPolicyService`: tạo policy predicate và revalidate document IDs.
- `EmbeddingService`: tạo query embedding bằng model đang được cấu hình.
- `RagRetriever`: chạy lexical/vector/hybrid retrieval.
- `RetrievalEvaluator`: chạy evaluation set và tính metric.
- `ContextAssembler`: deduplicate, kiểm tra version và pack context.

Ví dụ service orchestration:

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

Đây là skeleton mô tả thứ tự trách nhiệm. `ragRetriever.search` phải áp dụng ACL pre-filter trong mọi nhánh; `revalidate` là lớp kiểm tra bổ sung. Chỉ truyền `RagContext` đã được xác minh sang thành phần gọi LLM.

## 21. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Recall@10 thấp dù vector query chạy được | Chunking, embedding model hoặc query embedding không phù hợp | Kiểm tra model/version, chunk boundaries và qrels. |
| BM25 tốt nhưng vector kém với mã/tên riêng | Embedding không giữ đủ tín hiệu exact term | Giữ lexical retriever và đánh giá hybrid. |
| Hybrid không cải thiện | Fusion window/constant hoặc candidate set chưa phù hợp | So sánh từng run, tune RRF bằng cùng evaluation set. |
| MRR cao nhưng recall thấp | Kết quả đầu tốt nhưng nhiều tài liệu liên quan bị bỏ sót | Báo cáo đồng thời MRR và Recall@k. |
| Chunk liên quan xuất hiện nhiều lần | Chunk overlap hoặc nhiều chunk cùng document | Deduplicate/diversify theo document_id và đo document-level recall. |
| Vector top-k có ít kết quả sau lọc | ACL chỉ được hậu lọc sau kNN | Chuyển ACL vào `knn.filter` pre-filter. |
| Lexical an toàn nhưng vector rò rỉ | Chỉ áp dụng ACL cho standard query | Áp dụng cùng policy cho từng retriever. |
| User thấy tài liệu tenant khác | Thiếu tenant filter bắt buộc hoặc cache key không có scope | Lấy tenant từ identity và phân vùng cache theo authorization. |
| User bị deny vẫn thấy tài liệu | Không có deny precedence hoặc policy filter không nhất quán | Định nghĩa deny override và kiểm thử mọi nhánh. |
| ACL đã thu hồi nhưng chunk vẫn xuất hiện | Metadata trong index chưa đồng bộ | Revalidate ở policy source, track acl_version và fail closed. |
| Tài liệu bị xóa vẫn vào prompt | Filter chỉ kiểm tra ACL mà bỏ trạng thái document | Filter is_deleted, published và kiểm tra version. |
| Rank Eval không chạy với retriever mới | API/version chưa hỗ trợ dạng request | Xác minh version; dùng evaluator riêng gọi Search API. |
| Điểm cosine thay đổi sau khi đổi model | Embedding space hoặc dimension khác | Version hóa model và reindex đồng bộ document/query. |
| Câu trả lời có citation sai | Context/citation mapping không giữ document version | Lưu chunk ID, source URI và version trong context metadata. |
| Prompt chứa nội dung trái quyền | Authorization chỉ chạy sau khi gọi LLM | Revalidate trước context assembly và trước khi gửi prompt. |

## 22. Checklist trước khi đưa RAG vào production

**Retrieval quality**

- Có evaluation set đại diện và qrels được kiểm tra?
- Có đo Recall@k, Precision@k, MRR và nDCG?
- Có tách chunk-level và document-level metrics?
- Đã so sánh lexical, vector và hybrid trên cùng query set?
- Đã đánh giá candidate, rerank và context cuối?
- Có theo dõi theo loại query và nhóm người dùng?

**Embedding và index**

- Query/document dùng embedding model tương thích?
- Dimension và similarity đúng với mapping?
- Có lưu embedding model/version?
- Chunk lưu document ID, version, chunk index và source?
- Đã đo k, num_candidates, latency và recall?

**Authorization**

- Tenant/principals/clearance lấy từ security context?
- ACL filter nằm trong lexical query?
- ACL nằm trong knn.filter pre-filter?
- Mọi retriever/reranker nhận candidate đã được giới hạn quyền?
- Deny override và public scope được định nghĩa rõ?
- Document đã xóa/chưa publish bị loại?
- ACL được đồng bộ đến mọi chunk và có version?
- Có revalidate ở policy source trước khi đưa nội dung vào prompt?
- Khi policy service lỗi, hệ thống có fail closed cho restricted docs?

**RAG response**

- Context chỉ chứa chunk đã xác minh quyền?
- Citation gắn đúng document/version?
- Có deduplicate và giới hạn token?
- Có xử lý request khi quyền bị thu hồi giữa các bước?
- Không lộ snippet/metadata trong log hoặc cache ngoài scope?

**Vận hành**

- Có đo p50/p95 latency và token cost?
- Có theo dõi ACL sync lag và unauthorized result count?
- Có kiểm thử negative cases trong CI?
- Có quy trình rollback model/index và policy?

## 23. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Tạo qrels và tính metric

1. Tạo 10 câu hỏi đại diện cho knowledge base.
2. Gán relevance 0–3 cho các chunk liên quan.
3. Chạy lexical retrieval và ghi top 10.
4. Tính Recall@10, Precision@10, MRR và nDCG@10.
5. Giải thích query nào có recall cao nhưng ranking kém.

### Bài tập 2 — So sánh lexical, vector và hybrid

Chạy ba retrieval run trên cùng qrels. Giữ nguyên chunking và ACL. So sánh kết quả theo nhóm exact keyword, paraphrase và multi-hop question. Tune RRF `rank_window_size` và `rank_constant`.

### Bài tập 3 — ACL pre-filter

Với user `u-42` thuộc tenant A và group sales:

1. Truy vấn kNN với ACL filter.
2. Xác nhận chunk `c-001`/`c-002` có thể được trả về nếu phù hợp.
3. Xác nhận chunk engineering `c-003` không xuất hiện.
4. Xác nhận chunk tenant B `c-005` không xuất hiện.
5. Xác nhận chunk `c-006` bị deny trực tiếp không xuất hiện dù group sales được allow.

### Bài tập 4 — ACL trong hybrid

Tạo RRF gồm standard và kNN retriever. Áp dụng cùng policy filter cho cả hai nhánh. Cố ý bỏ filter ở một nhánh trong môi trường lab để viết test phát hiện lỗi, sau đó sửa.

### Bài tập 5 — Thu hồi quyền

Thu hồi grant của group sales trên document `d-100`. Kiểm tra:

1. Policy source từ chối user.
2. Revalidation loại cả hai chunk của document.
3. Không chunk nào được đưa vào prompt.
4. Cache và citation cũ không còn trả nội dung restricted.
5. `acl_version` được cập nhật nhất quán.

### Bài tập 6 — Đánh giá context cuối

So sánh top 20 candidate với context sau rerank/deduplicate/token packing. Tính context precision và context recall. Kiểm tra câu trả lời và citation trên cùng bộ câu hỏi.

### Câu hỏi

1. Vì sao retrieval quality và answer quality cần được đo riêng?
2. Recall@k và Precision@k khác nhau thế nào?
3. MRR phù hợp với loại trải nghiệm nào?
4. Khi nào nên dùng nDCG thay cho MRR?
5. Vì sao cần qrels theo authorization scope?
6. Chunk-level metrics có thể gây hiểu nhầm thế nào?
7. RRF khác cộng trực tiếp BM25 score và cosine score ra sao?
8. `num_candidates` ảnh hưởng thế nào đến recall và latency?
9. Vì sao ACL phải nằm trong `knn.filter`?
10. Vì sao filter chỉ ở lexical retriever là chưa đủ?
11. Deny override cần được xử lý thế nào?
12. Vì sao phải revalidate trước khi gửi context đến LLM?
13. Khi policy service lỗi, restricted content nên được xử lý ra sao?
14. Những test nào chứng minh không rò rỉ cross-tenant?

## 24. Tài liệu tham khảo chính thức

- [Dense vector field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): mapping vector và similarity.
- [kNN search](https://www.elastic.co/docs/solutions/search/vector/knn): approximate nearest-neighbor search.
- [Filter kNN search](https://www.elastic.co/docs/solutions/search/vector/knn#knn-search-filter): pre-filter candidate bằng điều kiện.
- [Reciprocal Rank Fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion): kết hợp thứ hạng từ nhiều retriever.
- [Rank Evaluation API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval): đánh giá chất lượng xếp hạng.
- [Document-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level): giới hạn document theo role.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): tích hợp Search API từ Java.

**Ghi nhớ:** RAG cần đo riêng khả năng tìm đúng bằng chứng và khả năng trả lời dựa trên bằng chứng đó. Dùng qrels theo phạm vi quyền, theo dõi Recall@k, Precision@k, MRR và nDCG, rồi đánh giá lại sau reranking và context packing. ACL phải được tạo từ danh tính đã xác thực và đặt trong mọi nhánh retrieval, đặc biệt là knn.filter để lọc candidate trước. Revalidate ở policy source trước khi đưa chunk vào prompt; tài liệu trái quyền không được xem là kết quả có thể đánh đổi bằng relevance. Mục tiêu security là không có unauthorized result và không có unauthorized prompt context.
