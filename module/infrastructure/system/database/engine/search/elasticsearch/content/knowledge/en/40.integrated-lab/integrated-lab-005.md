# Xây tìm kiếm lai từ khóa-vector và đánh giá bộ truy vấn có nhãn

Bài học thuộc chương **Bài thực hành tổng hợp** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Trong bài lab này, bạn xây dựng một search endpoint kết hợp BM25 và approximate kNN, hợp nhất hai danh sách kết quả bằng Reciprocal Rank Fusion (RRF), rồi đánh giá chất lượng xếp hạng trên một bộ truy vấn có nhãn (query set + relevance judgments). Bài thực hành dùng catalog sản phẩm để thể hiện cả truy vấn cần khớp chính xác như mã/tên sản phẩm lẫn truy vấn diễn đạt ý định bằng ngôn ngữ tự nhiên.

Mục tiêu không chỉ là làm cho hybrid query trả về kết quả. Bạn sẽ tạo một bộ dữ liệu đánh giá cố định, so sánh lexical-only, vector-only và hybrid, đọc các metric ở top K, điều chỉnh tham số dựa trên bằng chứng và lưu lại cấu hình đủ để tái lập.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò và giới hạn của lexical search, dense vector search và hybrid search.
- Thiết kế mapping có text, keyword, filter fields và dense_vector.
- Tạo document embeddings và query embeddings bằng cùng một model.
- Chạy BM25, approximate kNN và RRF retriever.
- Áp dụng cùng bộ lọc tenant/category/status cho cả nhánh lexical và vector.
- Thiết kế query set đại diện và qrels có nhãn liên quan theo từng query.
- Phân biệt binary relevance với graded relevance.
- Đánh giá Precision@K, Recall@K, MRR và NDCG@K.
- Dùng Elasticsearch Rank Evaluation API cho các truy vấn Query DSL được hỗ trợ.
- Đánh giá kết quả RRF bằng cùng qrels trong test harness.
- Tuning rank_window_size, rank_constant, k, num_candidates và query fields.
- Tránh leakage giữa tập tuning và tập kiểm thử cuối.
- Đưa hybrid search vào ứng dụng với logging, versioning, bảo mật và giám sát.

## 1. Bài toán và kiến trúc

### 1.1. Khi nào cần hybrid search?

Lexical search dựa trên token, analyzer, term frequency và BM25. Nó phù hợp khi người dùng nhập tên, mã, model, SKU, thương hiệu hoặc thuật ngữ cần khớp rõ ràng. Ví dụ tìm đúng “MX Keys Mini” cần giữ được tín hiệu từ tên sản phẩm.

Vector search so sánh embedding của query với embedding document. Nó có thể tìm tài liệu cùng ý nghĩa dù cách diễn đạt khác nhau. Ví dụ “tai nghe dùng trên máy bay để giảm tiếng ồn” có thể tìm được sản phẩm mô tả “active noise cancellation for flights” dù query không lặp nguyên văn.

Mỗi cách có điểm yếu:

| Cách tìm kiếm | Điểm mạnh | Rủi ro |
|---|---|---|
| Lexical/BM25 | Khớp tên, mã, từ khóa và cụm từ cụ thể | Khó tìm khi query dùng từ đồng nghĩa hoặc diễn đạt khác |
| Dense vector/kNN | Bắt được ý nghĩa gần nhau | Có thể bỏ sót mã chính xác, số model hoặc từ khóa hiếm |
| Hybrid | Kết hợp exact lexical signal và semantic similarity | Cần đánh giá, kiểm soát filter và chi phí của hai nhánh |

Hybrid search chạy nhiều retriever rồi hợp nhất kết quả thành một ranking. Trong lab này, RRF kết hợp thứ hạng từ BM25 và kNN. RRF phù hợp vì hai nhánh có thang điểm khác nhau: BM25 score không cùng đơn vị với vector similarity score.

### 1.2. Luồng xử lý

```mermaid
flowchart LR
    A["Query của người dùng"] --> B["Chuẩn hóa query và filter"]
    B --> C["Embedding model"]
    B --> D["BM25 / standard retriever"]
    C --> E["kNN retriever"]
    D --> F["RRF fusion"]
    E --> F
    F --> G["Top K kết quả"]
    G --> H["Search UI / API"]
    I["Query set + qrels"] --> J["Evaluation harness"]
    G --> J
    J --> K["P@K / MRR / NDCG@K"]
    K --> L["Tuning và regression test"]
```

Hai nhánh retrieval cần dùng cùng index, cùng phạm vi tenant và cùng điều kiện nghiệp vụ. Nếu lexical chỉ tìm trong tenant hiện tại nhưng vector search tìm trên toàn bộ catalog, kết quả hợp nhất có thể làm lộ dữ liệu hoặc tạo ranking không nhất quán.

### 1.3. Phiên bản Elasticsearch

RRF retriever được đưa lên trạng thái generally available trong Elasticsearch 8.16. Bài lab dùng cú pháp retriever tree và dense_vector có approximate kNN. Nếu cluster đang chạy bản cũ hơn, kiểm tra feature/version compatibility; có thể chạy hai truy vấn riêng rồi hợp nhất thứ hạng ở application layer, hoặc nâng cấp cluster theo quy trình của hệ thống.

Các ví dụ mapping và REST API bên dưới dùng cú pháp phổ biến của Elasticsearch 8.16+ và tương thích với các phiên bản mới hơn có hỗ trợ retrievers. Một số chi tiết vector indexing/quantization thay đổi theo phiên bản; luôn đối chiếu đúng version đang triển khai.

## 2. Chuẩn bị corpus và embedding

### 2.1. Thiết kế document

Catalog demo dùng các field:

| Field | Mapping | Mục đích |
|---|---|---|
| productId | keyword | Mã sản phẩm và định danh |
| title | text + keyword subfield | BM25 và exact sorting/filter nếu cần |
| description | text | Nội dung full-text |
| category | keyword | Filter nghiệp vụ |
| brand | keyword | Filter/facet |
| status | keyword | Chỉ tìm sản phẩm active |
| price | scaled_float | Filter/range |
| embedding | dense_vector | Approximate kNN |

Dense vector là một mảng số có số chiều cố định. Giá trị dims phải khớp chính xác với model embedding. Không thể tạo document vector bằng model A rồi tạo query vector bằng model B, dù hai model có cùng số chiều; không gian vector của chúng không được bảo đảm tương thích.

### 2.2. Tạo index

Để bài lab dễ chạy trên cluster đơn node, ví dụ dùng một primary shard và không có replica. Cấu hình này chỉ dành cho môi trường thực hành; production cần shard/replica theo dung lượng, HA và workload.

```http
PUT /products-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "1s"
  },
  "mappings": {
    "properties": {
      "productId": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "status": { "type": "keyword" },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Lab cố ý dùng vector ba chiều để minh họa request nhỏ gọn. Các vector bên dưới là vector giả lập để kiểm tra wiring và hành vi truy vấn, không phải embedding ngôn ngữ có ý nghĩa. Khi dùng thật, thay chúng bằng embedding do một model duy nhất sinh ra; đặt dims theo output của model và dùng đúng cùng model/version cho document lẫn query.

Với dữ liệu thật, cân nhắc field dense_vector với dimension thực tế (ví dụ 384, 768 hoặc 1.024 tùy model), similarity phù hợp và index options theo phiên bản. Approximate kNN cần cấu trúc vector index, làm tăng chi phí ingest và bộ nhớ/disk. Dense vector không dùng để sort hoặc aggregation như numeric field thông thường.

### 2.3. Nạp dữ liệu demo

Dữ liệu minh họa có tám sản phẩm thuộc ba nhóm ngữ nghĩa: audio, charging và computing. Vector giả lập được thiết kế để nhóm audio gần nhau, nhóm charging gần nhau và nhóm keyboard gần nhau.

```http
POST /products-lab/_bulk?refresh=true
{"index":{"_id":"P-001"}}
{"productId":"P-001","title":"QuietFlight ANC Headphones","description":"Over-ear Bluetooth headphones with active noise cancellation and long battery life for flights and travel.","category":"audio","brand":"AcmeAudio","status":"active","price":3290000,"embedding":[0.96,0.10,0.02]}
{"index":{"_id":"P-002"}}
{"productId":"P-002","title":"AirBuds Pro Wireless Earbuds","description":"Compact wireless earbuds with noise isolation for commuting and calls.","category":"audio","brand":"AcmeAudio","status":"active","price":1890000,"embedding":[0.90,0.15,0.04]}
{"index":{"_id":"P-003"}}
{"productId":"P-003","title":"Studio Reference Headphones","description":"Wired over-ear studio monitor headphones with neutral sound for audio production.","category":"audio","brand":"StudioWorks","status":"active","price":2790000,"embedding":[0.78,0.25,0.02]}
{"index":{"_id":"P-004"}}
{"productId":"P-004","title":"Portable Bluetooth Speaker","description":"Compact outdoor speaker for travel, music and small gatherings.","category":"audio","brand":"SoundTrail","status":"active","price":1490000,"embedding":[0.72,0.18,0.22]}
{"index":{"_id":"P-005"}}
{"productId":"P-005","title":"Braided USB-C Fast Charge Cable","description":"USB Type-C cable supporting fast charging and data transfer for phones and tablets.","category":"charging","brand":"VoltLab","status":"active","price":290000,"embedding":[0.02,0.96,0.04]}
{"index":{"_id":"P-006"}}
{"productId":"P-006","title":"65W GaN USB-C Charger","description":"Compact fast charger with USB-C Power Delivery for laptops and mobile devices.","category":"charging","brand":"VoltLab","status":"active","price":990000,"embedding":[0.05,0.90,0.10]}
{"index":{"_id":"P-007"}}
{"productId":"P-007","title":"Mechanical Keyboard for Coding","description":"Compact mechanical keyboard with tactile switches for programming and office work.","category":"computing","brand":"KeyForge","status":"active","price":2190000,"embedding":[0.01,0.05,0.98]}
{"index":{"_id":"P-008"}}
{"productId":"P-008","title":"Wireless Ergonomic Keyboard","description":"Low-profile wireless keyboard designed for comfortable typing at a workstation.","category":"computing","brand":"KeyForge","status":"active","price":1790000,"embedding":[0.02,0.10,0.94]}
```

Bulk response phải có errors=false. Nếu một item lỗi mapping, sửa mapping hoặc payload rồi nạp lại trước khi đánh giá. Kiểm tra số document và một số document mẫu:

```http
GET /products-lab/_count
```

```http
GET /products-lab/_search
{
  "size": 8,
  "_source": [
    "productId",
    "title",
    "category",
    "embedding"
  ],
  "query": {
    "match_all": {}
  }
}
```

### 2.4. Quy trình embedding thực tế

Trong hệ thống thực, không tự điền vector thủ công:

1. Chọn model embedding phù hợp ngôn ngữ và domain.
2. Xác định văn bản đầu vào: title, description, category hoặc tổ hợp có quy tắc.
3. Chuẩn hóa text giống nhau ở bước ingest và query.
4. Sinh vector cho document bằng model đã chọn.
5. Ghi vector vào field dense_vector.
6. Khi người dùng tìm kiếm, sinh query vector bằng đúng model/version.
7. Gửi query vector đến kNN retriever.
8. Theo dõi model version và embedding version trong metadata của pipeline.

Nếu đổi model, dimensions hoặc preprocessing, cần tạo lại embedding và thường phải reindex vào index mới. Không trộn vector từ hai model trong cùng một field nếu chưa có một phép chuyển đổi không gian vector được kiểm chứng.

## 3. Chạy từng nhánh retrieval riêng

Trước khi hợp nhất, đo lexical và vector riêng để biết mỗi nhánh đóng góp gì. Nếu một nhánh chưa trả được ứng viên liên quan, RRF không thể tự tạo ra tài liệu bị bỏ sót.

### 3.1. Lexical search với BM25

Ví dụ query người dùng: “headphones for quiet flights”. Truy vấn tìm title và description, ưu tiên title bằng boost, đồng thời lọc category và status:

```http
POST /products-lab/_search
{
  "size": 5,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "headphones for quiet flights",
            "fields": [
              "title^3",
              "description"
            ],
            "type": "best_fields"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

BM25 dựa vào token được analyzer tạo ra. Boost title^3 làm match ở title có ảnh hưởng lớn hơn description. Filter không cộng relevance score và giúp loại kết quả sai phạm vi.

### 3.2. Approximate kNN search

Query vector giả lập tương ứng với ý định tìm tai nghe cho chuyến bay. kNN lấy các document gần vector truy vấn nhất:

```http
POST /products-lab/_search
{
  "size": 5,
  "knn": {
    "field": "embedding",
    "query_vector": [0.95, 0.12, 0.03],
    "k": 5,
    "num_candidates": 20,
    "filter": {
      "bool": {
        "filter": [
          { "term": { "category": "audio" } },
          { "term": { "status": "active" } }
        ]
      }
    }
  }
}
```

Ý nghĩa tham số:

- field: field dense_vector cần tìm.
- query_vector: embedding của query.
- k: số kết quả vector cần trả về.
- num_candidates: số ứng viên được xem xét trên mỗi shard trước khi chọn kết quả; giá trị lớn hơn có thể cải thiện recall nhưng tăng chi phí.
- filter: điều kiện lọc áp dụng trong quá trình kNN retrieval.

Query vector phải có đúng ba chiều trong lab này và cùng similarity/model space với vector đã index. Trong production, số chiều thường lớn hơn và cần benchmark num_candidates theo recall, latency, shard count và tài nguyên.

### 3.3. Vì sao phải lọc cả hai nhánh?

Filter category/status phải có trong lexical query và trong kNN filter. Nếu chỉ filter sau khi hợp nhất, các document ngoài phạm vi có thể chiếm chỗ trong candidate window, làm giảm số kết quả hợp lệ. Với multi-tenant, tenant filter là điều kiện bảo mật và phải được gắn ở server-side vào mọi nhánh retrieval.

## 4. Hợp nhất BM25 và vector bằng RRF

### 4.1. Vì sao không cộng trực tiếp score?

BM25 và vector similarity có phân bố score khác nhau. Cộng hai score thô với một hệ số tùy ý dễ làm một nhánh lấn át nhánh kia chỉ vì thang điểm lớn hơn.

RRF chỉ dùng vị trí của document trong từng danh sách. Công thức:

```text
RRF_score(document) =
  Σ 1 / (rank_constant + rank_in_retriever)
```

Nếu document không xuất hiện trong một danh sách thì nhánh đó đóng góp 0. Document xuất hiện ở vị trí cao trong nhiều nhánh sẽ nhận tổng điểm lớn hơn.

### 4.2. Hybrid query với RRF retriever

Request dưới đây chạy standard retriever cho BM25 và kNN retriever cho vector search, sau đó hợp nhất hai danh sách:

```http
POST /products-lab/_search
{
  "size": 5,
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "bool": {
                "must": [
                  {
                    "multi_match": {
                      "query": "headphones for quiet flights",
                      "fields": [
                        "title^3",
                        "description"
                      ]
                    }
                  }
                ],
                "filter": [
                  { "term": { "category": "audio" } },
                  { "term": { "status": "active" } }
                ]
              }
            }
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.95, 0.12, 0.03],
            "k": 8,
            "num_candidates": 20,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "category": "audio" } },
                  { "term": { "status": "active" } }
                ]
              }
            }
          }
        }
      ],
      "rank_window_size": 8,
      "rank_constant": 20
    }
  }
}
```

RRF cần ít nhất hai child retrievers. rank_window_size là số ứng viên lấy từ mỗi nhánh để hợp nhất và phải lớn hơn hoặc bằng size cuối. rank_constant ảnh hưởng mức đóng góp của các vị trí thấp hơn: giá trị lớn làm giảm khoảng cách điểm giữa các rank và cho kết quả ở vị trí thấp hơn ảnh hưởng tương đối nhiều hơn.

Với catalog lớn, rank_window_size lớn hơn có thể tăng khả năng tìm được tài liệu liên quan từ một nhánh, nhưng làm tăng chi phí search và merge. Không mặc định chọn 100 hoặc 1.000; hãy đo với query set.

### 4.3. Filter, sort và giới hạn của RRF

Đặt filter trong từng retriever để hai candidate sets cùng tuân theo phạm vi nghiệp vụ. RRF hiện hỗ trợ các tính năng như aggregation, highlighting, collapse và profiling; một số tùy chọn như top-level sort, scroll và rescore không được hỗ trợ trong RRF retriever. Nếu cần business ordering, hãy xác định rõ nó có phải yêu cầu relevance hay chỉ là sắp xếp sau retrieval.

RRF tạo một danh sách kết quả hợp nhất, không phải phép bảo đảm mọi document tốt đều được tìm thấy. Nếu candidate generation của cả hai nhánh đều bỏ sót tài liệu đúng, cần cải thiện query, embedding, filter hoặc candidate window trước khi tuning rank_constant.

## 5. Xây bộ truy vấn có nhãn (query set và qrels)

### 5.1. Bộ đánh giá cần có gì?

Một evaluation set gồm ba phần:

1. **Corpus cố định:** index và phiên bản dữ liệu được dùng để chạy thử.
2. **Query set:** các truy vấn đại diện cho nhu cầu tìm kiếm thực tế.
3. **Qrels:** relevance judgments, tức nhãn mức độ liên quan của document đối với từng query.

Một document có thể rất liên quan với query A nhưng không liên quan với query B. Vì vậy, nhãn phải gắn với cặp (query_id, document_id), không phải nhãn cố định trên document.

### 5.2. Thang nhãn graded relevance

Lab dùng thang 0–3:

| Rating | Ý nghĩa |
|---:|---|
| 0 | Không liên quan |
| 1 | Có liên quan một phần hoặc là lựa chọn thay thế |
| 2 | Phù hợp tốt với nhu cầu |
| 3 | Rất phù hợp, đáp ứng trực tiếp |

Cần viết guideline rõ cho người gán nhãn. Ví dụ với query “headphones for quiet flights”, tai nghe chống ồn chủ động có thể được gán 3; tai nghe nhét tai có chống ồn có thể 2; tai nghe studio có dây có thể 1 hoặc 2 tùy tiêu chí; loa Bluetooth là 0.

Không gán nhãn dựa trên thứ hạng hiện tại của search engine. Người đánh giá nên xem query và nội dung document trong điều kiện không biết document đang được BM25 hay vector trả về ở vị trí nào.

### 5.3. Query set demo

Dùng các query sau để kiểm tra ba nhóm ý định:

| Query ID | Query text | Intent | Filter |
|---|---|---|---|
| q01 | headphones for quiet flights | Tìm tai nghe chống ồn khi đi máy bay | category=audio |
| q02 | USB-C cable for fast charging | Tìm cáp sạc nhanh USB-C | category=charging |
| q03 | keyboard for programming | Tìm bàn phím cho lập trình | category=computing |

Bộ ba query này chỉ đủ cho lab cơ bản. Một evaluation set thực tế nên có hàng chục đến hàng trăm query, bao gồm exact SKU, tên thương hiệu, synonym, query ngắn/dài, typo, ngôn ngữ khác nhau, query mơ hồ, filter combinations, query không có kết quả và nhu cầu của các nhóm người dùng khác nhau.

### 5.4. Qrels demo

Bảng dưới đây gán rating cho các document. Trong lab, ta gán nhãn cả document không liên quan để minh họa rõ rating 0. Với tập lớn, có thể chỉ lưu các judgment đã được đánh giá; cần quyết định cách xử lý document chưa được gán nhãn trong metric.

| Query | P-001 | P-002 | P-003 | P-004 | P-005 | P-006 | P-007 | P-008 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| q01 | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| q02 | 0 | 0 | 0 | 0 | 3 | 2 | 0 | 0 |
| q03 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | 2 |

Ví dụ q02 đánh giá cáp USB-C fast charge là 3, bộ sạc USB-C là 2 vì có liên quan đến fast charging nhưng không phải cáp; các sản phẩm audio và keyboard không liên quan đến intent này nên nhận 0. Với q01, tai nghe studio có dây chỉ nhận 1 vì đúng loại sản phẩm nhưng không có tín hiệu chống ồn/du lịch như nhu cầu chính.

### 5.5. Chất lượng và phạm vi của qrels

- Dùng cùng guideline cho toàn bộ query.
- Với query quan trọng, nên có ít nhất hai người gán nhãn độc lập và quy trình adjudication khi bất đồng.
- Đo agreement giữa người đánh giá; điều tra các query có bất đồng cao.
- Bảo đảm qrels có coverage ở top K của nhiều nhánh retrieval, không chỉ top kết quả hiện tại.
- Đưa hard negatives vào tập đánh giá để kiểm tra hệ thống phân biệt các sản phẩm gần giống.
- Version hóa query set, qrels, corpus và guideline.
- Không thay nhãn sau khi xem kết quả của một cấu hình chỉ để làm cấu hình đó tốt hơn.
- Giữ một test set riêng, không dùng để tune tham số.

## 6. Đánh giá chất lượng retrieval

### 6.1. Các metric quan trọng

Không có một metric duy nhất mô tả đầy đủ chất lượng tìm kiếm. Chọn metric theo mục tiêu của sản phẩm:

| Metric | Đo điều gì? | Khi hữu ích |
|---|---|---|
| Precision@K | Tỷ lệ kết quả liên quan trong top K | Người dùng muốn ít kết quả sai |
| Recall@K | Tỷ lệ tài liệu liên quan được tìm thấy trong top K | Không muốn bỏ sót ứng viên tốt |
| MRR@K | Vị trí của kết quả liên quan đầu tiên | Query có một đáp án chính hoặc người dùng thường chọn kết quả đầu |
| NDCG@K | Chất lượng thứ hạng có xét mức độ liên quan | Có graded labels 0–3 và ưu tiên tài liệu rất liên quan ở đầu |
| ERR@K | Mô hình người dùng xem lần lượt rồi dừng khi thỏa nhu cầu | Tìm một đáp án tốt, ví dụ hỏi đáp hoặc điều hướng |

Precision@K:

```text
P@K = relevant_documents_in_top_K / K
```

Recall@K:

```text
R@K = relevant_documents_in_top_K / all_relevant_documents_in_qrels
```

Reciprocal rank của một query là nghịch đảo vị trí kết quả liên quan đầu tiên. MRR là trung bình reciprocal rank của toàn bộ query:

```text
RR(q) = 1 / rank_of_first_relevant_result
MRR = average(RR(q)) over all queries
```

Với graded relevance, DCG tính cả rating và vị trí:

```text
DCG@K = sum((2^rating_i - 1) / log2(i + 1))
NDCG@K = DCG@K / IDCG@K
```

IDCG là DCG lý tưởng nếu các document được sắp theo rating giảm dần. NDCG nằm trong khoảng 0–1 khi có ideal score khác 0. Một document rating 3 ở vị trí đầu đóng góp nhiều hơn rating 1; cùng document đó ở vị trí thấp sẽ bị giảm đóng góp.

### 6.2. Chọn metric theo hành vi người dùng

- Với query tìm đúng mã sản phẩm, ưu tiên MRR và Precision@1/3.
- Với tìm kiếm khám phá danh mục, theo dõi Recall@10 và NDCG@10.
- Với sản phẩm có mức độ phù hợp khác nhau, dùng NDCG thay cho chỉ đếm relevant/irrelevant.
- Với query có nhiều kết quả tốt, không chỉ nhìn MRR vì metric này chỉ quan tâm kết quả liên quan đầu tiên.
- Luôn xem metric theo từng intent, category, ngôn ngữ và nhóm tenant; điểm trung bình có thể che giấu một nhóm query bị giảm chất lượng.

### 6.3. Macro average và traffic-weighted average

Macro average cho mỗi query trọng số bằng nhau. Cách này giúp query hiếm nhưng quan trọng không bị chìm trong query phổ biến.

Traffic-weighted average dùng tỷ trọng truy vấn thực tế. Cách này phản ánh ảnh hưởng tổng thể đến người dùng nhưng có thể bỏ qua nhóm nhỏ có nhu cầu quan trọng.

Báo cáo nên có cả điểm tổng hợp và breakdown theo nhóm query. Không đổi cách tính trung bình giữa baseline và candidate.

## 7. Dùng Elasticsearch Rank Evaluation API

### 7.1. API cần query set và ratings

Rank Evaluation API nhận một danh sách search request, mỗi request có ID, query và danh sách document ratings. API có thể tính Precision, Recall, Mean Reciprocal Rank, DCG/NDCG và Expected Reciprocal Rank.

Ví dụ đánh giá BM25 cho query q01 bằng NDCG@5:

```http
POST /products-lab/_rank_eval
{
  "requests": [
    {
      "id": "q01",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "multi_match": {
                  "query": "headphones for quiet flights",
                  "fields": ["title^3", "description"]
                }
              }
            ],
            "filter": [
              { "term": { "category": "audio" } },
              { "term": { "status": "active" } }
            ]
          }
        },
        "size": 5
      },
      "ratings": [
        { "_index": "products-lab", "_id": "P-001", "rating": 3 },
        { "_index": "products-lab", "_id": "P-002", "rating": 2 },
        { "_index": "products-lab", "_id": "P-003", "rating": 1 },
        { "_index": "products-lab", "_id": "P-004", "rating": 0 },
        { "_index": "products-lab", "_id": "P-005", "rating": 0 },
        { "_index": "products-lab", "_id": "P-006", "rating": 0 },
        { "_index": "products-lab", "_id": "P-007", "rating": 0 },
        { "_index": "products-lab", "_id": "P-008", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 5,
      "normalize": true
    }
  }
}
```

Trong qrels thực tế, thêm một request cho mỗi query và ratings tương ứng. Có thể gọi API riêng cho Precision, Recall, MRR hoặc DCG normalized; giữ nguyên query set, ratings và K khi so sánh.

### 7.2. Đánh giá vector-only bằng Query DSL

Nếu cần đo nhánh vector riêng, có thể dùng kNN query trong Query DSL nếu phiên bản đang triển khai hỗ trợ dạng query này. Ví dụ:

```http
POST /products-lab/_rank_eval
{
  "requests": [
    {
      "id": "q01-vector",
      "request": {
        "query": {
          "knn": {
            "field": "embedding",
            "query_vector": [0.95, 0.12, 0.03],
            "k": 5,
            "num_candidates": 20,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "category": "audio" } },
                  { "term": { "status": "active" } }
                ]
              }
            }
          }
        },
        "size": 5
      },
      "ratings": [
        { "_index": "products-lab", "_id": "P-001", "rating": 3 },
        { "_index": "products-lab", "_id": "P-002", "rating": 2 },
        { "_index": "products-lab", "_id": "P-003", "rating": 2 },
        { "_index": "products-lab", "_id": "P-004", "rating": 0 },
        { "_index": "products-lab", "_id": "P-005", "rating": 0 },
        { "_index": "products-lab", "_id": "P-006", "rating": 0 },
        { "_index": "products-lab", "_id": "P-007", "rating": 0 },
        { "_index": "products-lab", "_id": "P-008", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 5,
      "normalize": true
    }
  }
}
```

Nếu phiên bản cụ thể không chấp nhận knn query trong request của Rank Evaluation API, chạy truy vấn vector qua _search rồi tính metric ở test harness. Luôn xác minh API với đúng Elasticsearch version trước khi đưa vào CI.

### 7.3. Giới hạn khi đánh giá RRF

Rank Evaluation API hiện mô tả phần request bằng Query DSL query và size; schema request không cung cấp retriever tree để truyền trực tiếp RRF retriever. Vì vậy, không đặt nguyên object retriever.rrf vào request của _rank_eval rồi giả định API sẽ đánh giá nó.

Để đánh giá hybrid ranking, dùng cùng qrels nhưng:

1. Gửi từng query đến _search với RRF retriever.
2. Lấy danh sách document ID theo thứ tự trả về.
3. Ghép document ID với rating theo query ID.
4. Tính P@K, Recall@K, MRR@K và NDCG@K trong test harness.
5. Tổng hợp macro/traffic-weighted và breakdown theo intent.
6. Lưu response ID, query version, qrels version, index version và tham số RRF.

Cách này đánh giá đúng thứ hạng RRF cuối cùng, thay vì chỉ đánh giá một nhánh con.

### 7.4. Đọc response của Rank Evaluation

Response gồm metric_score tổng, details theo từng query, thời gian thực thi, hits kèm rating, unrated_docs và failures.

- metric_score: điểm tổng của metric đang chạy.
- details: breakdown theo request ID.
- hits: document đã trả về và rating tương ứng.
- unrated_docs: document xuất hiện trong kết quả nhưng chưa có judgment.
- failures: lỗi khi chạy một request cụ thể.

Nếu unrated_docs nhiều, qrels chưa bao phủ đủ candidate pool. Đừng vội kết luận hệ thống trả kết quả không liên quan; hãy bổ sung đánh giá cho các document chưa có nhãn.

Mặc định ignore_unlabeled=false khiến document chưa được gán nhãn được tính như không liên quan trong metric Precision. Nếu đặt true, document chưa có judgment sẽ bị bỏ qua khỏi phép tính. Chọn một policy và ghi vào report; không đổi policy giữa các lần chạy.

## 8. Test harness cho kết quả RRF

### 8.1. Cấu trúc dữ liệu đánh giá

Có thể lưu query set dạng JSON:

```json
{
  "datasetVersion": "catalog-qrels-v1",
  "index": "products-lab",
  "queries": [
    {
      "id": "q01",
      "text": "headphones for quiet flights",
      "filter": { "category": "audio", "status": "active" },
      "queryVector": [0.95, 0.12, 0.03],
      "ratings": {
        "P-001": 3,
        "P-002": 2,
        "P-003": 1,
        "P-004": 0,
        "P-005": 0,
        "P-006": 0,
        "P-007": 0,
        "P-008": 0
      }
    },
    {
      "id": "q02",
      "text": "USB-C cable for fast charging",
      "filter": { "category": "charging", "status": "active" },
      "queryVector": [0.02, 0.96, 0.06],
      "ratings": {
        "P-001": 0,
        "P-002": 0,
        "P-003": 0,
        "P-004": 0,
        "P-005": 3,
        "P-006": 2,
        "P-007": 0,
        "P-008": 0
      }
    },
    {
      "id": "q03",
      "text": "keyboard for programming",
      "filter": { "category": "computing", "status": "active" },
      "queryVector": [0.01, 0.08, 0.96],
      "ratings": {
        "P-001": 0,
        "P-002": 0,
        "P-003": 0,
        "P-004": 0,
        "P-005": 0,
        "P-006": 0,
        "P-007": 3,
        "P-008": 2
      }
    }
  ]
}
```

Không đưa queryVector vào file public nếu vector được tạo bởi inference endpoint có chi phí hoặc dữ liệu nhạy cảm; có thể lưu text query và tạo vector trong bước chạy test. Dù lưu cách nào, phải version hóa model và preprocessing.

### 8.2. Tính metric từ ranking

Test harness nhận rankedIds là danh sách document ID theo thứ tự từ hybrid _search và ratings là map document ID sang grade. Ví dụ JavaScript:

```javascript
function precisionAtK(rankedIds, ratings, k) {
  const relevant = rankedIds.slice(0, k)
    .filter(id => (ratings[id] ?? 0) >= 1).length;
  return relevant / k;
}

function recallAtK(rankedIds, ratings, k) {
  const totalRelevant = Object.values(ratings)
    .filter(rating => rating >= 1).length;
  if (totalRelevant === 0) return 0;

  const retrievedRelevant = rankedIds.slice(0, k)
    .filter(id => (ratings[id] ?? 0) >= 1).length;

  return retrievedRelevant / totalRelevant;
}

function mrrAtK(rankedIds, ratings, k) {
  const rank = rankedIds.slice(0, k)
    .findIndex(id => (ratings[id] ?? 0) >= 1);
  return rank < 0 ? 0 : 1 / (rank + 1);
}

function ndcgAtK(rankedIds, ratings, k) {
  const dcg = rankedIds.slice(0, k).reduce((sum, id, index) => {
    const grade = ratings[id] ?? 0;
    return sum + (Math.pow(2, grade) - 1) / Math.log2(index + 2);
  }, 0);

  const idealGrades = Object.values(ratings)
    .sort((a, b) => b - a)
    .slice(0, k);

  const idcg = idealGrades.reduce((sum, grade, index) => {
    return sum + (Math.pow(2, grade) - 1) / Math.log2(index + 2);
  }, 0);

  return idcg === 0 ? 0 : dcg / idcg;
}
```

Đoạn code giả định qrels đã gán nhãn đầy đủ cho corpus được xét; rating vắng mặt được coi là 0. Nếu qrels không đầy đủ, hãy dùng một policy unjudged rõ ràng hoặc bổ sung labels trước khi so sánh.

### 8.3. Chạy cùng một query set cho ba phương án

Với từng query, chạy:

- Lexical-only: standard retriever hoặc BM25 query.
- Vector-only: kNN retriever.
- Hybrid: RRF gồm standard + kNN.

Giữ nguyên filters, query text, query vector, candidate size và index snapshot. Lưu top 10 ID và score của mỗi phương án. Sau đó tính cùng metric cho cả ba.

Bảng report mẫu:

| Query | Method | P@5 | Recall@5 | MRR@5 | NDCG@5 |
|---|---|---:|---:|---:|---:|
| q01 | BM25 | 0.60 | 1.00 | 1.00 | 0.91 |
| q01 | kNN | 0.60 | 1.00 | 1.00 | 0.91 |
| q01 | RRF | 0.60 | 1.00 | 1.00 | 0.95 |
| q02 | BM25 | 0.40 | 0.67 | 1.00 | 0.78 |
| q02 | kNN | 0.60 | 1.00 | 1.00 | 0.90 |
| q02 | RRF | 0.60 | 1.00 | 1.00 | 0.94 |

Các số trên chỉ minh họa cách trình bày, không phải kết quả chạy trên cluster. Kết quả thật phụ thuộc corpus, model embedding, analyzer, query và qrels.

## 9. Tuning hybrid search có kiểm soát

### 9.1. Kiểm tra candidate recall trước

RRF chỉ hợp nhất các document được ít nhất một nhánh đưa vào candidate list. Nếu tài liệu liên quan không xuất hiện trong top candidates của BM25 lẫn kNN, thay rank_constant sẽ không giúp.

Trước khi tuning RRF:

1. Đo Recall@K của BM25.
2. Đo Recall@K của kNN.
3. Kiểm tra filter và tenant scope.
4. Tăng num_candidates theo từng mức và đo recall/latency.
5. Kiểm tra model embedding và text preprocessing.
6. Chỉ sau đó mới tune RRF.

### 9.2. Tham số cần thử

| Tham số | Tác động | Cách thử |
|---|---|---|
| BM25 fields/boost | Thay đổi lexical candidate/ranking | title^2, title^3, description, synonyms |
| k | Số kết quả vector mục tiêu | 5, 10, 20 |
| num_candidates | Candidate exploration trên mỗi shard | 20, 50, 100 |
| rank_window_size | Số ứng viên mỗi nhánh đưa vào fusion | 10, 20, 50 |
| rank_constant | Mức ảnh hưởng của vị trí thấp hơn | 20, 40, 60 |
| embedding model | Không gian semantic | So sánh trên dev set có cùng qrels |
| filter | Tập document được phép tìm | Xác minh cùng điều kiện ở cả hai nhánh |

Không thay nhiều tham số cùng lúc. Chạy một ma trận thử nghiệm có kiểm soát, lưu config và so sánh với baseline.

### 9.3. Quy trình train/dev/test

Chia query set theo mục đích:

- Dev/tuning set: dùng điều chỉnh field boost, k, num_candidates, rank_window_size và rank_constant.
- Test set: chỉ chạy sau khi đã chốt cấu hình; không dùng để tune.
- Regression set: tập query ổn định chạy mỗi lần thay đổi mapping, analyzer, model hoặc query template.

Nếu cùng một user intent hoặc các query paraphrase gần như nhau xuất hiện ở cả dev và test, kết quả test có thể lạc quan. Chia theo intent/session/topic khi cần để giảm leakage.

### 9.4. Chấp nhận thay đổi dựa trên trade-off

Không chỉ chọn cấu hình có NDCG cao nhất. Xem thêm:

- p50/p95/p99 latency.
- CPU, heap, vector memory và disk.
- Query throughput.
- Candidate recall.
- Error rate và timeout.
- Chất lượng theo nhóm query.
- Ảnh hưởng đến tenant lớn/nhỏ và query hiếm.

Một cấu hình tăng NDCG@10 rất nhỏ nhưng tăng gấp đôi p99 có thể không phù hợp SLA. Đặt ngưỡng chấp nhận trước khi chạy.

## 10. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| kNN trả lỗi dimension mismatch | Query vector khác dims mapping | Kiểm tra model output và mapping dims |
| Vector branch trả kết quả khó hiểu | Model/preprocessing không nhất quán | Dùng cùng model/version cho document và query |
| BM25 tốt nhưng hybrid giảm | Candidate window hoặc RRF parameter chưa phù hợp | Xem top candidates từng nhánh, tune window/constant |
| Hybrid không tìm được tài liệu đúng | Cả hai nhánh đều bỏ sót candidate | Cải thiện lexical fields, model hoặc num_candidates |
| Query có kết quả ngoài tenant | Filter chỉ áp dụng một nhánh | Gắn tenant filter server-side ở mọi retriever |
| RRF query bị từ chối sort/scroll | Tùy chọn không được RRF hỗ trợ | Bỏ sort/scroll hoặc thiết kế bước xử lý khác |
| NDCG thay đổi mạnh giữa lần chạy | Corpus/qrels/model/index thay đổi | Version hóa dữ liệu và đóng băng test snapshot |
| Rank eval có unrated_docs nhiều | Qrels coverage thấp | Bổ sung judgment và mở rộng pool candidate |
| Precision cao nhưng Recall thấp | Candidate set quá hẹp hoặc query quá chặt | Tăng candidate window, kiểm tra filter |
| Latency vector tăng | num_candidates/k lớn hoặc vector index tốn tài nguyên | Đo trade-off và xem xét index options |

## 11. Bảo mật và vận hành

- Sinh tenant filter từ identity đã xác thực ở server; không tin tenant ID tùy ý từ request.
- Không cho client gửi trực tiếp retriever tree hoặc raw Query DSL không giới hạn.
- Allowlist field được search, filter và boost.
- Giới hạn k, num_candidates, rank_window_size, size và timeout.
- Bảo vệ embedding endpoint bằng credential riêng và quota.
- Không log query hoặc embedding có thể chứa dữ liệu nhạy cảm nếu chưa có chính sách.
- Ghi model ID, model version, index version, query template version và qrels version.
- Có fallback lexical khi embedding service tạm thời không khả dụng.
- Theo dõi latency theo từng nhánh, số candidate, empty result, timeout và lỗi inference.
- Khi đổi model hoặc dimensions, tạo index mới và reindex; không trộn vector version trong cùng field.
- Có regression suite để ngăn thay đổi analyzer hoặc mapping làm giảm search relevance.

## 12. Bài lab end-to-end

Thực hiện theo trình tự:

1. Tạo index products-lab với text, keyword, filter fields và dense_vector.
2. Nạp tám document demo, xác nhận Bulk response không có item error.
3. Chạy lexical-only cho q01, q02 và q03; lưu top 5 IDs.
4. Chạy vector-only với query vector tương ứng; lưu top 5 IDs.
5. Chạy RRF với hai retriever và cùng filter; lưu top 5 IDs.
6. Tạo query set và qrels theo bảng ở mục 5.
7. Chạy Rank Evaluation API cho lexical baseline bằng NDCG@5.
8. Chạy Rank Evaluation API cho vector Query DSL nếu version hỗ trợ; nếu không, tính metric trong harness.
9. Tính P@5, Recall@5, MRR@5 và NDCG@5 cho kết quả RRF.
10. So sánh từng query và macro average của ba phương án.
11. Thay rank_window_size và rank_constant theo ma trận thử nghiệm.
12. Tăng num_candidates và đo candidate recall cùng latency.
13. Chọn cấu hình trên dev set, sau đó đánh giá một lần trên test set.
14. Lưu query set, qrels, model version, mapping, config và report.
15. Viết kết luận nêu metric tăng/giảm, chi phí latency và các nhóm query bị ảnh hưởng.

### Kết quả mong đợi

Một bài lab hoàn tất cần có:

- Index mapping và dữ liệu có embedding.
- Ba truy vấn có nhãn và qrels versioned.
- Kết quả lexical-only, vector-only và hybrid cho cùng query set.
- Report metric P@5, Recall@5, MRR@5, NDCG@5.
- Cấu hình RRF đã chọn cùng lý do.
- Danh sách query bị giảm relevance và hướng xử lý.
- Mô tả giới hạn của vector demo và kế hoạch thay bằng embedding model thực tế.

## 13. Checklist production

- [ ] Lexical fields, analyzer và boosts đã phản ánh ngôn ngữ/nghiệp vụ.
- [ ] Document và query embedding dùng cùng model/version/preprocessing.
- [ ] Dense vector dimensions và similarity được xác minh.
- [ ] Vector index options được chọn theo version và workload.
- [ ] Filter tenant/status/category được áp dụng cho mọi retriever.
- [ ] BM25 và kNN đã được benchmark riêng.
- [ ] RRF rank_window_size, rank_constant và size có căn cứ đo.
- [ ] Query set đại diện và qrels có guideline rõ.
- [ ] Có graded labels cho query cần đánh giá mức độ phù hợp.
- [ ] Qrels coverage được theo dõi; unrated_docs không bị hiểu nhầm.
- [ ] Dev/test split tránh leakage.
- [ ] P@K, Recall@K, MRR và NDCG được chọn theo user intent.
- [ ] Regression test chạy khi thay mapping, analyzer, model hoặc query template.
- [ ] Có giới hạn request, timeout, fallback và authorization.
- [ ] Có dashboard theo dõi latency từng nhánh, errors, candidate size và quality drift.

## 14. Câu hỏi ôn tập

1. Lexical search và dense vector search khác nhau ở cách biểu diễn relevance nào?
2. Vì sao BM25 score không nên cộng trực tiếp với cosine similarity score?
3. RRF dùng rank position để hợp nhất kết quả ra sao?
4. rank_window_size ảnh hưởng recall và latency thế nào?
5. num_candidates khác k ở điểm nào?
6. Vì sao query/document embedding phải cùng model và preprocessing?
7. Qrels khác query set như thế nào?
8. Khi nào dùng graded relevance thay cho binary relevance?
9. Precision@K và Recall@K trả lời hai câu hỏi nào?
10. MRR có hạn chế gì khi query có nhiều kết quả liên quan?
11. NDCG tính vị trí và grade của document ra sao?
12. Vì sao không đánh giá hybrid RRF chỉ bằng Rank Evaluation API query đơn?
13. Unrated document được tính thế nào khi ignore_unlabeled=false?
14. Vì sao cần tách dev set và test set theo intent/session?
15. Khi nào nên fallback sang lexical-only?

## 15. Tài liệu tham khảo

- [Elastic — Hybrid search](https://www.elastic.co/docs/solutions/search/hybrid-search)
- [Elastic — Reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)
- [Elastic — RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever)
- [Elastic — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Elastic — kNN search](https://www.elastic.co/docs/solutions/search/vector/knn)
- [Elastic — kNN query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query)
- [Elastic — Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic — Rank evaluation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval)
- [Elastic — Retrievers](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers)

Hybrid search tạo một ranking tốt hơn khi lexical và semantic retrieval bổ sung cho nhau. Query set có nhãn cho biết sự cải thiện đó có thực sự phục vụ nhu cầu người dùng hay chỉ làm đẹp một vài ví dụ. Khi giữ cố định corpus, qrels, model version và query profile, rồi so sánh BM25, kNN và RRF bằng metric top-K, nhóm phát triển có thể tune có căn cứ và phát hiện regression trước khi đưa thay đổi vào production.


