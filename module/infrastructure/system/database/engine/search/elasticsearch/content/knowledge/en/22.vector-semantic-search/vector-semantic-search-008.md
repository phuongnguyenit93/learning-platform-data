# Kết hợp tìm kiếm từ khóa với vector bằng truy vấn lai trong Elasticsearch

Một người dùng tìm “tai nghe chống ồn bluetooth” có thể muốn thấy sản phẩm chứa chính xác các từ khóa đó, nhưng cũng có thể quan tâm tới “headphones with active noise cancellation” dù tiêu đề không dùng cùng ngôn ngữ. Tìm kiếm từ khóa giỏi ở việc khớp thuật ngữ, mã sản phẩm và tên riêng; tìm kiếm vector giỏi ở việc tìm nội dung gần nhau về ngữ nghĩa. **Hybrid search** kết hợp hai cách truy xuất để tận dụng điểm mạnh của cả hai.

Trong Elasticsearch, một luồng hybrid phổ biến gồm:

1. Truy xuất lexical bằng Query DSL, thường dùng BM25.
2. Truy xuất semantic bằng k-nearest neighbors (kNN) trên field dense_vector.
3. Kết hợp thứ hạng của hai danh sách kết quả, chẳng hạn bằng Reciprocal Rank Fusion (RRF).

Bài học thuộc chương **Vector và ngữ nghĩa** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào thiết kế truy vấn lai, cách phối hợp keyword với embedding và điều chỉnh chất lượng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa lexical search và vector search.
2. Xác định trường hợp cần kết hợp hai phương thức truy xuất.
3. Khai báo dense_vector và kiểm tra chiều vector.
4. Viết truy vấn BM25 và kNN độc lập.
5. Kết hợp lexical retriever và kNN retriever bằng RRF.
6. Giải thích rank_window_size, rank_constant, k và num_candidates.
7. Phân biệt hợp nhất thứ hạng với cộng trực tiếp điểm số.
8. Áp dụng filter nhất quán cho cả hai nhánh truy xuất.
9. Kiểm tra tính tương thích của embedding model và dữ liệu index.
10. Đánh giá hybrid search bằng bộ truy vấn, relevance metrics và latency.

## 2. Lexical search và vector search giải quyết hai vấn đề khác nhau

### 2.1. Lexical search

Lexical search so khớp từ hoặc token trong truy vấn với nội dung đã được phân tích và index. Với text field, Elasticsearch thường dùng BM25 để xếp hạng document dựa trên các yếu tố như tần suất thuật ngữ, độ hiếm của thuật ngữ và độ dài field.

Lexical search phù hợp khi người dùng cần:

- Khớp chính xác mã SKU, mã đơn hàng, tên thương hiệu hoặc model.
- Tìm cụm từ, tên riêng và thuật ngữ chuyên ngành.
- Tận dụng analyzer, synonym, phrase query và các điều kiện Boolean.
- Giải thích vì sao một document khớp từ khóa cụ thể.

Ví dụ, truy vấn “WH-1000XM5” cần khớp đúng mã model. Embedding có thể hiểu sản phẩm thuộc nhóm tai nghe, nhưng không nhất thiết bảo đảm mã model chính xác xuất hiện ở đầu kết quả.

### 2.2. Vector search

Vector search biểu diễn nội dung thành một dãy số gọi là embedding. Một mô hình embedding chuyển văn bản thành vector sao cho các nội dung gần nhau về ngữ nghĩa có xu hướng nằm gần nhau trong không gian vector.

Vector search phù hợp khi người dùng:

- Diễn đạt cùng ý bằng từ ngữ khác.
- Dùng câu hỏi tự nhiên thay cho từ khóa ngắn.
- Tìm nội dung tương tự về chủ đề hoặc ý định.
- Tìm sản phẩm theo mô tả, công dụng hoặc ngữ cảnh.

Ví dụ, “tai nghe khử tiếng ồn khi đi máy bay” có thể tìm được nội dung tiếng Anh “noise cancelling headphones for travel”, dù hai câu không chia sẻ nhiều token.

### 2.3. Vì sao cần hybrid search?

| Tình huống | Lexical search | Vector search |
|---|---|---|
| Mã sản phẩm chính xác | Rất phù hợp | Có thể không bảo đảm khớp chính xác |
| Từ đồng nghĩa và diễn đạt khác | Phụ thuộc analyzer/synonym | Thường xử lý tốt hơn |
| Cụm từ có tên riêng | Thường mạnh | Có thể làm mờ chi tiết |
| Ý định tìm kiếm tự nhiên | Có thể bỏ sót | Thường phù hợp |
| Thuật ngữ hiếm hoặc chuỗi ký tự | Có lợi thế | Embedding có thể không giữ chính xác |
| Nội dung gần nghĩa nhưng khác từ | Có thể bỏ sót | Có lợi thế |

Hybrid search cho phép kết quả khớp từ khóa và kết quả gần nghĩa cùng tham gia xếp hạng. Cách kết hợp phải được đánh giá theo dữ liệu và hành vi tìm kiếm thực tế; thêm vector search không tự động làm mọi truy vấn tốt hơn.

## 3. Kiến trúc truy vấn lai

Một truy vấn lai thường có ba bước:

```mermaid
flowchart TD
    A["Người dùng nhập truy vấn"] --> B["Ứng dụng tạo query embedding"]
    A --> C["Lexical query"]
    B --> D["kNN vector retriever"]
    C --> E["BM25 / standard retriever"]
    D --> F["Danh sách semantic candidates"]
    E --> G["Danh sách lexical candidates"]
    F --> H["RRF / rank fusion"]
    G --> H
    H --> I["Top kết quả hợp nhất"]
    I --> J["API / giao diện"]
```

Embedding của truy vấn phải được tạo bằng mô hình tương thích với embedding đã index trong document. Elasticsearch thực hiện truy xuất vector; ứng dụng thường chịu trách nhiệm gọi embedding model hoặc dùng một pipeline inference đã cấu hình.

## 4. Chuẩn bị index và dense_vector

Ta tạo index sản phẩm có cả text field và vector field. Ví dụ dùng vector bốn chiều để minh họa cú pháp; đây là vector giả lập, không phải embedding ngữ nghĩa thực tế. Trong ứng dụng thật, thay bằng vector do cùng một embedding model tạo ra cho cả document và query.

### 4.1. Mapping

```http
PUT /hybrid_products
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "popularity": {
        "type": "integer"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 4,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Các field quan trọng:

- **title**, **description**: phục vụ lexical search.
- **embedding**: lưu vector của nội dung.
- **dims**: số chiều vector; mọi vector được index và query phải có đúng số chiều này.
- **index: true**: cho phép Elasticsearch xây cấu trúc phục vụ approximate kNN search.
- **similarity**: chọn hàm đo độ tương đồng, ở đây là cosine.

Các loại similarity khác và khả năng cấu hình phụ thuộc kiểu vector, phiên bản Elasticsearch và yêu cầu mô hình. Không đổi similarity tùy tiện sau khi đã xây embedding và index.

### 4.2. Index dữ liệu thực hành

```http
PUT /hybrid_products/_doc/p-001
{
  "product_id": "p-001",
  "tenant_id": "tenant-a",
  "title": "Wireless Noise Cancelling Headphones",
  "description": "Over-ear headphones with active noise cancellation and Bluetooth.",
  "category": "headphones",
  "status": "active",
  "popularity": 950,
  "embedding": [0.92, 0.10, 0.20, 0.05]
}

PUT /hybrid_products/_doc/p-002
{
  "product_id": "p-002",
  "tenant_id": "tenant-a",
  "title": "Wireless Earbuds",
  "description": "Compact Bluetooth earbuds for everyday listening.",
  "category": "earbuds",
  "status": "active",
  "popularity": 880,
  "embedding": [0.88, 0.15, 0.18, 0.08]
}

PUT /hybrid_products/_doc/p-003
{
  "product_id": "p-003",
  "tenant_id": "tenant-a",
  "title": "Bluetooth Portable Speaker",
  "description": "Portable speaker for outdoor music and travel.",
  "category": "speakers",
  "status": "active",
  "popularity": 690,
  "embedding": [0.05, 0.90, 0.20, 0.10]
}

PUT /hybrid_products/_doc/p-004
{
  "product_id": "p-004",
  "tenant_id": "tenant-a",
  "title": "Wired Studio Headphones",
  "description": "Studio monitoring headphones with detailed sound.",
  "category": "headphones",
  "status": "active",
  "popularity": 720,
  "embedding": [0.80, 0.12, 0.30, 0.02]
}

PUT /hybrid_products/_doc/p-005
{
  "product_id": "p-005",
  "tenant_id": "tenant-a",
  "title": "Gaming Headset",
  "description": "Wireless gaming headset with microphone.",
  "category": "gaming",
  "status": "active",
  "popularity": 610,
  "embedding": [0.75, 0.25, 0.30, 0.10]
}

PUT /hybrid_products/_doc/p-006
{
  "product_id": "p-006",
  "tenant_id": "tenant-b",
  "title": "Noise Cancelling Headphones",
  "description": "Headphones with adaptive noise reduction.",
  "category": "headphones",
  "status": "active",
  "popularity": 990,
  "embedding": [0.94, 0.08, 0.18, 0.04]
}

PUT /hybrid_products/_doc/p-007
{
  "product_id": "p-007",
  "tenant_id": "tenant-a",
  "title": "Legacy Bluetooth Headset",
  "description": "Older wireless headset model.",
  "category": "headphones",
  "status": "inactive",
  "popularity": 300,
  "embedding": [0.86, 0.14, 0.20, 0.04]
}

POST /hybrid_products/_refresh
```

Vector bốn chiều trong ví dụ chỉ để kiểm tra API và luồng truy vấn. Các con số không thể hiện embedding có ý nghĩa ngôn ngữ; không dùng chúng để đánh giá chất lượng semantic search.

### 4.3. Nguyên tắc tạo embedding

Trong hệ thống thật:

1. Chọn embedding model phù hợp với ngôn ngữ và miền dữ liệu.
2. Tạo embedding cho nội dung document theo một quy trình nhất quán.
3. Lưu vector vào dense_vector có đúng số chiều.
4. Tạo embedding truy vấn bằng cùng model và cùng cách tiền xử lý.
5. Lưu thông tin phiên bản model và quy trình tạo vector để quản lý reindex.

Không so sánh trực tiếp vector được tạo bởi hai model khác nhau, kể cả khi chúng có cùng số chiều. Hai model có thể học hai không gian vector khác nhau.

## 5. Lexical search độc lập

Trước khi kết hợp, cần kiểm tra từng nhánh riêng. Lexical query dùng match hoặc multi_match trên title và description:

```http
GET /hybrid_products/_search
{
  "size": 5,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "multi_match": {
            "query": "wireless noise cancelling headphones",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      ]
    }
  }
}
```

Ý nghĩa:

- multi_match tìm các thuật ngữ trên nhiều field.
- title^3 tăng trọng số field title so với description.
- filter giới hạn tenant và trạng thái, không cộng điểm relevance.
- BM25 xếp hạng các document khớp truy vấn.

Khi cần khớp chính xác mã sản phẩm hoặc tên thương hiệu, có thể bổ sung term query trên keyword field với boost phù hợp. Không nên chỉ dựa vào vector để bảo đảm những trường hợp exact match.

## 6. Vector kNN search độc lập

Vector query nhận embedding của câu truy vấn và tìm các vector gần nhất trong field embedding.

### 6.1. kNN retriever

```http
GET /hybrid_products/_search
{
  "size": 5,
  "knn": {
    "field": "embedding",
    "query_vector": [0.90, 0.12, 0.18, 0.06],
    "k": 5,
    "num_candidates": 50,
    "filter": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "active" } }
        ]
      }
    }
  }
}
```

Trong ví dụ:

- field là dense_vector được tìm kiếm.
- query_vector là embedding của truy vấn.
- k là số nearest neighbors mục tiêu cần lấy.
- num_candidates điều khiển số vector ứng viên được xem xét trên mỗi shard trước khi chọn kết quả tốt nhất.
- filter giới hạn phạm vi document được xét trong tìm kiếm kNN.

num_candidates càng lớn thường tăng khả năng tìm neighbor tốt hơn nhưng tốn thêm tài nguyên và độ trễ. Hãy benchmark thay vì mặc định tăng lên mức lớn nhất.

### 6.2. Vì sao kNN là approximate search?

Khi vector index dùng cấu trúc approximate nearest neighbor như HNSW, Elasticsearch có thể tìm ứng viên nhanh mà không phải so sánh tuần tự mọi vector. Đổi lại, kết quả có thể không chứa chính xác toàn bộ nearest neighbors theo phép tính brute force.

Các yếu tố cần điều chỉnh:

- k: số kết quả vector muốn lấy.
- num_candidates: số ứng viên được xét trên mỗi shard.
- số shard và số vector trong index.
- filter selectivity và phân bố vector.
- độ trễ mục tiêu của ứng dụng.

Nếu cần đối chiếu recall, có thể tạo tập dữ liệu nhỏ và so sánh ANN với phép tính exact trên toàn bộ vector trong môi trường kiểm thử.

### 6.3. Vector score không giống BM25 score

Điểm vector phụ thuộc similarity function và cách Elasticsearch chuyển similarity thành _score. BM25 score lại phụ thuộc độ khớp token và thống kê term. Hai thang điểm không nhất thiết tương đương.

Vì vậy, nếu cộng trực tiếp điểm BM25 và vector, một nhánh có thể lấn át nhánh còn lại. Đây là lý do thường dùng rank fusion như RRF khi chưa có mô hình hiệu chỉnh score đáng tin cậy.

## 7. Hybrid search bằng Reciprocal Rank Fusion

**Reciprocal Rank Fusion (RRF)** kết hợp thứ hạng của nhiều danh sách kết quả. Thay vì cộng điểm BM25 với điểm vector, RRF xem document đứng thứ mấy trong từng danh sách.

Với document d, điểm RRF có dạng:

\[
RRF(d) = \sum_{r \in R(d)} \frac{1}{k_0 + rank_r(d)}
\]

Trong đó:

- R(d) là các retriever có trả về document d.
- rank_r(d) là thứ hạng của document trong danh sách từ retriever r, bắt đầu từ 1.
- k_0 là rank_constant, một hằng số làm dịu chênh lệch giữa các thứ hạng.

Document không xuất hiện trong danh sách của một retriever không nhận đóng góp từ danh sách đó. Document được xếp cao trong cả lexical và vector thường nhận tổng điểm RRF cao.

### 7.1. Truy vấn RRF kết hợp lexical và kNN

```http
GET /hybrid_products/_search
{
  "size": 5,
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "bool": {
                "filter": [
                  { "term": { "tenant_id": "tenant-a" } },
                  { "term": { "status": "active" } }
                ],
                "must": [
                  {
                    "multi_match": {
                      "query": "wireless noise cancelling headphones",
                      "fields": [
                        "title^3",
                        "description"
                      ]
                    }
                  }
                ]
              }
            }
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.90, 0.12, 0.18, 0.06],
            "k": 50,
            "num_candidates": 100,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "tenant_id": "tenant-a" } },
                  { "term": { "status": "active" } }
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

Đây là cú pháp RRF retriever trên các phiên bản Elasticsearch có hỗ trợ retriever API tương ứng. Cần kiểm tra version và trạng thái hỗ trợ của cluster trước khi dùng trong production; các phiên bản cũ có thể không nhận cú pháp này.

Request gồm:

- standard retriever chạy lexical query.
- knn retriever chạy vector search.
- rank_window_size xác định số kết quả đầu từ mỗi retriever được đưa vào quá trình hợp nhất.
- rank_constant điều chỉnh mức ảnh hưởng của vị trí trong danh sách.
- size là số kết quả cuối cùng trả về cho client.

Hai nhánh áp dụng cùng filter tenant và status. Đây là yêu cầu quan trọng: nếu chỉ lọc một nhánh, document ngoài phạm vi có thể đi vào kết quả hợp nhất từ nhánh còn lại.

### 7.2. Vì sao RRF hữu ích?

Giả sử:

| Document | Lexical rank | Vector rank |
|---|---:|---:|
| p-001 | 1 | 2 |
| p-002 | 4 | 1 |
| p-004 | 2 | 3 |
| p-005 | 3 | 5 |
| p-003 | 6 | 4 |

RRF cộng đóng góp theo thứ hạng của mỗi nhánh. p-001 và p-004 được cả hai nhánh xếp cao; p-002 có thể được vector kéo lên dù lexical xếp thấp hơn. Kết quả cuối là sự kết hợp tín hiệu thay vì phụ thuộc hoàn toàn vào một phương thức.

Thứ hạng minh họa ở bảng không phải output cố định của vector giả lập trong lab. Hãy chạy trên cluster và dữ liệu thật để quan sát thứ tự.

### 7.3. rank_window_size

rank_window_size là số document đầu của mỗi retriever được xét khi hợp nhất.

- Nếu quá nhỏ, document tốt nằm ngoài cửa sổ của một nhánh không có cơ hội đóng góp vào RRF.
- Nếu lớn hơn, có thêm ứng viên từ mỗi nhánh nhưng tăng công việc hợp nhất và bộ nhớ.
- Nên đặt ít nhất bằng số kết quả cuối cần trả và điều chỉnh theo recall/latency.
- Với kNN retriever, k cần đủ lớn để cung cấp cửa sổ ứng viên vector mong muốn.

Không nhầm rank_window_size với số document toàn index hoặc số vector trong index.

### 7.4. rank_constant

rank_constant làm dịu ảnh hưởng của vị trí:

- Giá trị nhỏ nhấn mạnh hơn các kết quả ở đầu danh sách.
- Giá trị lớn làm chênh lệch đóng góp giữa các vị trí bớt mạnh, để kết quả sâu hơn trong cửa sổ vẫn có đóng góp đáng kể.

Không có một giá trị tối ưu cho mọi dataset. Thử nhiều giá trị trên bộ đánh giá relevance và quan sát nDCG@K, MRR hoặc Recall@K.

## 8. Một cách kết hợp khác: cộng điểm qua bool query

Có thể đặt lexical query và kNN query trong các nhánh should của bool query:

```http
GET /hybrid_products/_search
{
  "size": 5,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ],
      "should": [
        {
          "multi_match": {
            "query": "wireless noise cancelling headphones",
            "fields": [
              "title^3",
              "description"
            ],
            "boost": 1.0
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.90, 0.12, 0.18, 0.06],
            "k": 50,
            "num_candidates": 100,
            "boost": 0.5,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "tenant_id": "tenant-a" } },
                  { "term": { "status": "active" } }
                ]
              }
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Trong bool query, các nhánh should có thể đóng góp điểm vào _score của document. Boost cho phép điều chỉnh trọng số tương đối, nhưng không tự chuẩn hóa hai thang điểm.

Filter ở cấp bool giới hạn kết quả cuối. Filter bên trong knn query là pre-filter để giới hạn tập ứng viên vector trước khi chọn nearest neighbors; khi cần kiểm soát candidate recall trong phạm vi tenant/category, hãy khai báo điều kiện ở cả hai vị trí như ví dụ.

### 8.1. Khi nào dùng score combination?

Kết hợp score trực tiếp có thể phù hợp khi:

- Đã đo phân bố score của từng nhánh.
- Có chiến lược hiệu chỉnh hoặc chuẩn hóa score.
- Có bộ đánh giá relevance đủ tốt để tuning boost.
- Cần ranking có thể diễn giải theo điểm số được hiệu chỉnh.

Rủi ro là BM25 score có thể lớn hơn đáng kể so với vector score hoặc thay đổi theo truy vấn. Một boost cố định có thể phù hợp với truy vấn này nhưng lệch với truy vấn khác.

### 8.2. Không nhầm RRF với cộng điểm

| Cách kết hợp | Tín hiệu dùng | Rủi ro chính |
|---|---|---|
| RRF | Vị trí document trong từng danh sách | Cần chọn cửa sổ và tham số rank fusion |
| bool.should | Điểm _score của từng nhánh | Thang điểm không tương đương, cần tuning/hiệu chỉnh |

Nếu chưa có dữ liệu để hiệu chỉnh điểm, RRF là điểm bắt đầu dễ kiểm soát hơn vì không yêu cầu BM25 và vector score cùng thang đo.

## 9. Bộ lọc và phạm vi dữ liệu

Trong hệ thống nhiều tenant, filter phải được áp dụng cho cả lexical retriever lẫn vector retriever. Điều kiện status, category, language hoặc quyền truy cập cũng cần được thống nhất giữa hai nhánh.

### 9.1. Filter trong kNN là pre-filter

Filter được khai báo bên trong kNN retriever/query giới hạn tập document tham gia tìm kiếm vector. Điều này khác với việc lấy top k toàn cục trước rồi mới loại document không hợp lệ, vì post-filter có thể làm số kết quả còn lại ít hơn mong muốn.

Khi cần kết quả thuộc tenant-a và status active:

- standard retriever đặt các điều kiện trong bool.filter.
- knn retriever đặt cùng điều kiện trong filter của kNN.

### 9.2. Không dựa vào filter ở một nhánh

Nếu chỉ lexical branch có tenant filter, vector branch vẫn có thể đưa document tenant khác vào RRF. Ngược lại, nếu chỉ vector branch được lọc, lexical branch có thể trả document không thuộc tenant.

Với dữ liệu nhạy cảm, dùng thêm Elasticsearch security và document-level security khi phù hợp. Query filter do ứng dụng dựng không thay thế cơ chế phân quyền cấp cluster nếu người dùng có thể gửi request trực tiếp.

### 9.3. Filter làm thay đổi recall

Filter rất chọn lọc có thể làm số vector ứng viên ít đi. Hãy kiểm thử:

- Tenant có ít document và tenant có nhiều document.
- Category hiếm.
- Trạng thái chỉ còn một tỷ lệ nhỏ document.
- Nhiều filter đồng thời.

Không loại bỏ filter bảo mật để cải thiện recall. Hãy điều chỉnh candidate count, shard layout hoặc thiết kế index theo phân vùng phù hợp.

## 10. Embedding model, dimensions và vòng đời dữ liệu

### 10.1. Cùng model cho document và query

Document embedding và query embedding phải ở cùng không gian vector. Các điều kiện cần đồng nhất:

- Cùng model hoặc model tương thích theo tài liệu nhà cung cấp.
- Cùng số chiều.
- Cùng cách normalize hoặc pooling.
- Cùng quy trình tiền xử lý.
- Cùng cách xử lý ngôn ngữ, dấu câu và nội dung dài.

Nếu đổi model, không nên chỉ thay vector truy vấn rồi dùng với vector document cũ. Hãy tạo field/index mới hoặc reindex embedding theo quy trình migration có kiểm thử.

### 10.2. Dimensions phải khớp mapping

Nếu mapping khai báo dims là 4, mỗi vector phải có đúng bốn phần tử. Vector query cũng phải có đúng bốn phần tử. Sai số chiều thường khiến request bị từ chối.

Không cắt hoặc đệm vector bằng số 0 để chữa lỗi chiều. Điều đó làm thay đổi không gian embedding và có thể phá hỏng kết quả tìm kiếm.

### 10.3. Xử lý document thiếu embedding

Document không có embedding sẽ không tham gia nhánh kNN. Document đó vẫn có thể được tìm bằng lexical retriever và được RRF hợp nhất từ nhánh lexical.

Nếu tỷ lệ document thiếu vector lớn, kết quả hybrid có thể thiên lệch. Theo dõi coverage embedding và có quy trình retry/reindex cho document lỗi.

### 10.4. Model version và reindex

Nên lưu metadata như embedding_model, embedding_version hoặc pipeline_version để biết vector được tạo bằng cấu hình nào. Khi nâng model:

1. Tạo index mới với mapping tương ứng.
2. Recompute embedding cho document.
3. Chạy benchmark và so sánh relevance.
4. Chuyển alias hoặc luồng đọc sang index mới sau khi xác minh.
5. Có kế hoạch rollback nếu chất lượng giảm.

## 11. Tuning kNN và RRF

Các tham số ảnh hưởng chất lượng và hiệu năng:

| Tham số | Vai trò | Tác động khi tăng |
|---|---|---|
| k | Số nearest neighbors cần lấy | Có thêm ứng viên vector, có thể tăng chi phí |
| num_candidates | Số ứng viên vector xem xét trên mỗi shard | Thường tăng recall, đồng thời tăng CPU/latency |
| rank_window_size | Số kết quả đầu mỗi retriever đưa vào RRF | Có thêm ứng viên cho fusion, tăng công việc |
| rank_constant | Hằng số trong công thức RRF | Làm đóng góp giữa các vị trí bớt chênh lệch |
| size | Số hit cuối trả cho client | Tăng payload và công việc trả kết quả |

### 11.1. k và num_candidates

k xác định số neighbor mong muốn. num_candidates điều khiển số ứng viên được xem xét trên mỗi shard trong quá trình tìm kiếm gần đúng.

Một quy trình tuning:

1. Bắt đầu với k đủ lớn hơn hoặc bằng số kết quả cuối cần trả.
2. Đặt num_candidates cao hơn k để ANN có thêm ứng viên lựa chọn.
3. Tăng num_candidates theo từng bước và đo Recall@K cùng latency.
4. Chọn điểm cân bằng đáp ứng SLO.

Giá trị phù hợp phụ thuộc số vector, số shard, filter và cấu hình HNSW. Không suy ra hiệu năng chỉ từ kích thước vector.

### 11.2. rank_window_size và size

size là số hit cuối cùng trả về. rank_window_size là cửa sổ ứng viên của mỗi retriever cho quá trình hợp nhất. Nếu size lớn hơn cửa sổ, kết quả cuối không thể có đủ ứng viên từ các vị trí ngoài cửa sổ.

Đặt rank_window_size đủ lớn để có thể trả số kết quả mong muốn, nhưng tránh tăng quá mức khi UI chỉ hiển thị top 10.

### 11.3. rank_constant

Thử một số giá trị rank_constant trên cùng bộ truy vấn đánh giá. Khi thay đổi, kiểm tra cả truy vấn exact-match lẫn truy vấn diễn đạt ngữ nghĩa. Nếu kết quả vector thường được xếp rất cao nhưng không phù hợp ý định, RRF không tự giải quyết lỗi embedding hoặc lỗi candidate retrieval.

## 12. Đánh giá chất lượng hybrid search

Không đánh giá hybrid search chỉ bằng một vài truy vấn tự chọn. Hãy xây tập query có nhãn relevance từ hành vi người dùng hoặc đánh giá chuyên gia.

### 12.1. Bộ query nên có nhiều kiểu

- Exact SKU hoặc model number.
- Tên sản phẩm đầy đủ.
- Prefix hoặc một vài từ khóa.
- Câu mô tả nhu cầu tự nhiên.
- Cụm đồng nghĩa hoặc paraphrase.
- Truy vấn tiếng Việt có dấu và không dấu.
- Truy vấn trộn tiếng Việt/tiếng Anh.
- Truy vấn có từ phủ định hoặc ràng buộc cụ thể.

### 12.2. Metric đánh giá

| Metric | Ý nghĩa |
|---|---|
| Recall@K | Tỷ lệ tài liệu liên quan được tìm thấy trong top K |
| Precision@K | Tỷ lệ kết quả trong top K thực sự liên quan |
| MRR | Đánh giá vị trí của kết quả liên quan đầu tiên |
| nDCG@K | Đánh giá chất lượng thứ hạng khi relevance có nhiều mức |
| P50/P95/P99 latency | Độ trễ truy vấn ở các percentile |

Đo riêng lexical, vector và hybrid trên cùng bộ test. Nếu hybrid không cải thiện metric mục tiêu, cần kiểm tra embedding, query, filter, cửa sổ candidate và chiến lược fusion.

### 12.3. Ma trận thử nghiệm

| Thử nghiệm | Lexical | Vector | Fusion | Metric cần ghi |
|---|---|---|---|---|
| A | Có | Không | Không | Baseline BM25 |
| B | Không | Có | Không | Baseline kNN |
| C | Có | Có | RRF | Chất lượng hybrid |
| D | Có | Có | bool score | So sánh score fusion |
| E | Có | Có | RRF, thay rank_window_size | Ảnh hưởng candidate window |
| F | Có | Có | RRF, thay rank_constant | Ảnh hưởng rank fusion |

Không điền số liệu giả vào bảng. Chạy trên tập query và dữ liệu đại diện, giữ nguyên điều kiện filter để so sánh công bằng.

## 13. Tối ưu hiệu năng và vận hành

### 13.1. Chọn số shard hợp lý

Vector index phân phối theo shard. Số shard ảnh hưởng lượng công việc kNN, cách tổng hợp kết quả và khả năng tận dụng tài nguyên. Tránh tạo quá nhiều shard nhỏ; cũng không dồn toàn bộ dữ liệu vào một shard quá lớn nếu workload cần phân phối.

### 13.2. Giới hạn ứng viên

Không cần lấy hàng nghìn vector ứng viên nếu UI chỉ cần top 10 và chất lượng đã đạt yêu cầu. Điều chỉnh k, num_candidates và rank_window_size bằng benchmark.

### 13.3. Filter sớm và đúng

Đưa filter nghiệp vụ vào đúng nhánh retriever. Với kNN, dùng pre-filter để giới hạn tập tìm kiếm. Với lexical, dùng bool.filter. Kiểm tra cả tenant, trạng thái và quyền truy cập.

### 13.4. Giảm chi phí embedding

Embedding thường được tạo ở bước ingest và query time. Có thể:

- Batch embedding khi ingest nhiều document.
- Cache query embedding cho truy vấn lặp lại nếu chính sách dữ liệu cho phép.
- Chọn model có kích thước/độ trễ phù hợp.
- Theo dõi lỗi và độ phủ embedding.
- Không gọi embedding model nhiều lần cho cùng query trong một request.

### 13.5. Theo dõi hệ thống

Theo dõi:

- Search latency và timeout.
- CPU, heap, memory pressure và circuit breaker.
- Số lượng vector và index size.
- Tỷ lệ document có embedding.
- Candidate count và filter selectivity.
- Recall/relevance sau mỗi lần thay model hoặc mapping.

## 14. Lỗi thường gặp

**Lỗi 1 — Dùng vector có số chiều sai.** dims của mapping, document vector và query vector phải khớp.

**Lỗi 2 — Dùng embedding từ hai model khác nhau.** Cùng số chiều không có nghĩa cùng không gian vector.

**Lỗi 3 — Chỉ chạy kNN mà bỏ qua lexical exact match.** Mã SKU, tên riêng và thuật ngữ hiếm có thể cần lexical retrieval.

**Lỗi 4 — Cộng trực tiếp BM25 score và vector score.** Hai thang điểm có thể không tương đương; cần hiệu chỉnh hoặc dùng RRF.

**Lỗi 5 — Nghĩ RRF cộng raw score.** RRF kết hợp thứ hạng, không cộng điểm BM25 và cosine.

**Lỗi 6 — rank_window_size quá nhỏ.** Document liên quan nằm ngoài cửa sổ sẽ không đóng góp vào danh sách hợp nhất.

**Lỗi 7 — num_candidates quá thấp.** ANN có thể bỏ lỡ neighbor tốt; tăng có kiểm soát và đo recall.

**Lỗi 8 — Filter chỉ nằm ở một retriever.** Nhánh còn lại có thể đưa document ngoài phạm vi vào kết quả.

**Lỗi 9 — Dùng post-filter thay pre-filter cho kNN.** Có thể làm số kết quả hợp lệ còn lại ít hơn k mong muốn.

**Lỗi 10 — Không theo dõi document thiếu embedding.** Các document đó chỉ có cơ hội xuất hiện qua lexical branch.

**Lỗi 11 — Reindex vector bằng model mới nhưng không đổi quy trình query.** Document và query embedding có thể không còn tương thích.

**Lỗi 12 — Chọn tham số theo một query duy nhất.** Relevance và latency phải được đánh giá trên tập query đại diện.

## 15. Tích hợp Java API Client và Spring Data Elasticsearch

Trong ứng dụng Java, hybrid search thường gồm hai bước ở tầng application:

1. Gọi embedding service để tạo query vector từ câu người dùng.
2. Gửi Search request có lexical retriever và kNN retriever, sau đó đọc các hit đã được fusion.

Ví dụ luồng service minh họa:

```java
public SearchResponse<ProductDocument> hybridSearch(String text)
        throws IOException {
    float[] vector = embeddingService.embed(text);

    // Build a Search request with:
    // - a standard retriever containing the BM25 multi_match query
    // - a kNN retriever using vector and the same tenant/status filters
    // - an RRF retriever combining both result lists
    // - rank_window_size, rank_constant and final size
    SearchRequest request = hybridRequestFactory.create(text, vector);

    return elasticsearchClient.search(request, ProductDocument.class);
}
```

Đoạn code mô tả ranh giới trách nhiệm giữa embedding service và search client; SearchRequest được dựng trong factory theo builder của phiên bản Java API Client đang dùng. Cấu trúc RRF JSON ở phần 7 là chuẩn để đối chiếu request được tạo ra.

Với Spring Data Elasticsearch, có thể dùng NativeQuery hoặc API truy vấn native tương ứng phiên bản để gửi retriever request. Một số phiên bản abstraction có thể chưa bọc đầy đủ tính năng retriever mới; khi đó dùng Elasticsearch Java API Client trực tiếp cho search nâng cao và vẫn dùng Spring Data cho mapping/repository nếu phù hợp.

### 15.1. DTO kết quả

Nên ánh xạ hit sang DTO riêng gồm:

- productId.
- title.
- category.
- score hợp nhất.
- các field hiển thị được phép.

Điểm RRF phản ánh vị trí trong các danh sách retriever, không phải xác suất sản phẩm phù hợp. Không hiển thị nó như confidence percentage nếu chưa có hiệu chỉnh riêng.

### 15.2. Kiểm soát query vector

Không nhận vector tùy ý từ client nếu ứng dụng có thể tự tạo vector từ text. Tạo embedding ở server giúp kiểm soát model, chiều vector, chi phí, rate limit và khả năng tương thích. Nếu client gửi vector, cần xác thực kích thước, kiểu số và quyền sử dụng.

## 16. Quy trình debug hybrid query

Khi kết quả lai không đúng, tách vấn đề theo từng nhánh:

1. Chạy lexical query độc lập và lưu top K.
2. Chạy kNN query độc lập với cùng filter và lưu top K.
3. Kiểm tra query vector có đúng số chiều và đúng model không.
4. Kiểm tra document liên quan có embedding hay không.
5. Chạy RRF với rank_window_size đủ lớn.
6. So sánh rank_constant và các cửa sổ candidate.
7. Xác nhận filter giống nhau giữa các nhánh.
8. Kiểm tra tenant/status bằng truy vấn kiểm thử có document ngoài phạm vi.
9. Đo latency từng nhánh và request hợp nhất.
10. So sánh relevance với bộ query có nhãn.

Không debug bằng cách tăng đồng loạt mọi tham số. Thay đổi từng tham số giúp xác định nguyên nhân và tránh tăng chi phí mà không cải thiện chất lượng.

## 17. Bài tập thực hành

### Bài 1 — Lexical baseline

Chạy multi_match trên title và description với truy vấn “wireless noise cancelling headphones”. Ghi lại top 5 và BM25 score.

**Kết quả mong đợi:** hiểu kết quả lexical và vai trò của field boost.

### Bài 2 — Vector baseline

Chạy kNN trên embedding với query vector có đúng bốn chiều. Thử thay đổi k và num_candidates.

**Kết quả mong đợi:** đọc kết quả vector và quan sát tác động candidate count.

### Bài 3 — Hybrid RRF

Kết hợp standard retriever và kNN retriever trong RRF. So sánh top 5 với hai baseline.

**Kết quả mong đợi:** hiểu document được cả hai nhánh xếp cao có thể được ưu tiên.

### Bài 4 — Filter tenant

Bỏ filter tenant khỏi từng nhánh một cách có chủ đích trong môi trường lab, quan sát document tenant-b có thể xuất hiện. Khôi phục filter nhất quán sau thử nghiệm.

**Kết quả mong đợi:** hiểu vì sao mọi nhánh phải áp dụng cùng phạm vi quyền truy cập.

### Bài 5 — Tuning rank_window_size

Thử cửa sổ nhỏ và lớn hơn, ghi lại Recall@10, nDCG@10 và latency.

**Kết quả mong đợi:** chọn cửa sổ đáp ứng chất lượng và SLO.

### Bài 6 — Tuning rank_constant

Chạy RRF với một vài rank_constant khác nhau trên cùng bộ query.

**Kết quả mong đợi:** quan sát mức nhấn mạnh vị trí đầu danh sách so với các vị trí sâu hơn.

### Bài 7 — So sánh RRF và bool score

Chạy RRF và bool.should có boost cho lexical/kNN. Đánh giá trên cùng tập query có nhãn.

**Kết quả mong đợi:** hiểu khác biệt giữa hợp nhất thứ hạng và kết hợp raw score.

### Bài 8 — Kiểm tra model version

Tạo một bộ embedding bằng model khác, xác nhận quy trình phát hiện sai dimensions/model metadata và thiết kế reindex.

**Kết quả mong đợi:** hiểu yêu cầu tương thích embedding trong vòng đời dữ liệu.

### Bài 9 — Tích hợp Java

Viết service gọi embedding model, tạo RRF Search request và ánh xạ kết quả sang DTO.

**Kết quả mong đợi:** tách rõ embedding generation, retrieval và response mapping.

## 18. Câu hỏi tự kiểm tra

1. Lexical search và vector search khác nhau thế nào?
2. Khi nào exact keyword match quan trọng hơn semantic similarity?
3. Embedding biểu diễn nội dung ra sao?
4. dense_vector mapping cần những tham số quan trọng nào?
5. Vì sao query vector và document vector phải dùng model tương thích?
6. kNN search là approximate nearest neighbor trong trường hợp nào?
7. k và num_candidates khác nhau thế nào?
8. Vì sao vector _score không thể mặc định cộng trực tiếp với BM25 score?
9. RRF kết hợp kết quả dựa trên tín hiệu nào?
10. rank_window_size điều khiển điều gì?
11. rank_constant tác động ra sao đến đóng góp của các thứ hạng?
12. Vì sao kNN retriever cần đủ k để cung cấp candidate window?
13. Filter tenant phải được áp dụng ở những nhánh nào?
14. Pre-filter trong kNN khác post-filter thế nào?
15. Document thiếu embedding có thể xuất hiện qua nhánh nào?
16. Những metric nào dùng để đánh giá hybrid search?
17. Vì sao cần đánh giá riêng lexical, vector và hybrid?
18. Khi nào score fusion có thể phù hợp hơn RRF?
19. Cần làm gì khi đổi embedding model?
20. Nên debug hybrid query theo thứ tự nào?

## 19. Ghi nhớ

Hybrid search kết hợp lexical retrieval và vector retrieval để tận dụng cả exact term matching lẫn semantic similarity. Lexical thường dùng BM25 trên text field; vector search dùng kNN trên dense_vector. Vì hai nhánh có thang điểm khác nhau, **RRF** là cách hợp nhất thứ hạng hữu ích khi chưa có mô hình hiệu chỉnh score đáng tin cậy.

Hãy bảo đảm document embedding và query embedding tương thích, filter được áp dụng nhất quán ở mọi retriever, và các tham số k, num_candidates, rank_window_size, rank_constant được tuning bằng bộ query có nhãn. Đo relevance cùng latency trước khi triển khai; hybrid chỉ có giá trị khi cải thiện chất lượng tìm kiếm theo mục tiêu sản phẩm.
