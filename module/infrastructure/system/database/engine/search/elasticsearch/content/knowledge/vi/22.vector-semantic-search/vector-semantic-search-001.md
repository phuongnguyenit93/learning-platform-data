# Phân biệt tìm kiếm từ khóa, tìm kiếm vector và tìm kiếm ngữ nghĩa

## 1. Vì sao cần nhiều cách tìm kiếm?

Một hệ thống tìm kiếm sản phẩm có thể nhận câu hỏi: “máy lọc không khí cho phòng ngủ nhỏ, chạy êm”. Trong catalog, sản phẩm phù hợp có thể được mô tả là “thiết bị lọc bụi mịn dành cho không gian 20 m², độ ồn thấp”. Hai câu dùng từ khác nhau nhưng có ý định gần nhau.

Nếu chỉ tìm theo từ khóa, hệ thống có thể bỏ lỡ sản phẩm vì các cụm “máy lọc không khí” và “thiết bị lọc bụi mịn” không trùng nhau. Tìm kiếm vector có thể phát hiện sự gần nhau về biểu diễn số do mô hình embedding tạo ra. Tìm kiếm ngữ nghĩa dùng biểu diễn và mô hình đó để truy xuất theo ý nghĩa, ngữ cảnh hoặc ý định của câu hỏi.

Mỗi cách có điểm mạnh riêng. Tìm kiếm từ khóa phù hợp với mã sản phẩm, tên riêng, cụm từ chính xác và các thuật ngữ cần kiểm soát. Tìm kiếm vector hữu ích khi cách diễn đạt khác nhau nhưng nội dung tương tự. Tìm kiếm ngữ nghĩa là mục tiêu truy xuất dựa trên ý nghĩa; trong Elasticsearch, nó thường được triển khai bằng vector search với embedding dense hoặc sparse. Nhiều ứng dụng kết hợp cả hai để giữ độ chính xác của từ khóa và mở rộng khả năng tìm thấy nội dung liên quan.

Bài học thuộc chương **Vector và ngữ nghĩa** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Bài này xây nền tảng để chọn đúng cách truy xuất trước khi đi sâu vào triển khai vector và semantic search.

Sau bài học, bạn có thể giải thích sự khác nhau giữa lexical search, vector search và semantic search; nhận diện vai trò của embedding; đọc mapping vector; viết truy vấn kNN cơ bản; và chọn cách kết hợp kết quả trong một ứng dụng thực tế.

## 2. Tìm kiếm từ khóa (lexical search) là gì?

Tìm kiếm từ khóa, hay lexical search, so khớp những đơn vị văn bản được phân tích từ truy vấn với những đơn vị văn bản được lập chỉ mục trong document. Với field kiểu `text`, Elasticsearch chạy analyzer để tách token, chuẩn hóa chữ, loại stop word hoặc áp dụng stemming tùy cấu hình. Khi truy vấn, query analyzer xử lý câu tìm kiếm theo quy tắc tương ứng rồi so khớp với inverted index.

Ví dụ document:

```json
{
  "title": "Máy lọc không khí AirPure 300",
  "description": "Thiết bị lọc bụi mịn cho phòng ngủ, vận hành êm",
  "sku": "AP-300"
}
```

Người dùng tìm `AirPure 300` hoặc `AP-300`. Với tên và mã sản phẩm, lexical search có thể cho kết quả rất chính xác khi field, analyzer và query được thiết kế phù hợp.

Lexical search thường dùng BM25 để chấm điểm mức độ phù hợp. Điểm có thể chịu ảnh hưởng bởi tần suất term trong document, độ hiếm của term trên toàn tập dữ liệu và độ dài document. Vì vậy, kết quả không chỉ là “có chứa từ hay không”; nó còn được xếp hạng theo mức độ khớp văn bản.

Ví dụ Query DSL:

```http
GET /products/_search
{
  "query": {
    "multi_match": {
      "query": "máy lọc không khí phòng ngủ",
      "fields": [
        "title^3",
        "description"
      ]
    }
  }
}
```

Field `title` được boost cao hơn `description`. Kết quả phụ thuộc analyzer, mapping, cấu hình similarity và nội dung đã index.

### 2.1. Điểm mạnh của lexical search

- Phù hợp với mã định danh, số hiệu, tên riêng và từ khóa bắt buộc.
- Có thể giải thích kết quả qua token khớp, analyzer và BM25.
- Dễ kết hợp với `term`, `range`, `bool.filter`, synonym và các quy tắc tìm kiếm.
- Không bắt buộc triển khai mô hình machine learning hoặc dịch vụ embedding.
- Có thể đạt độ chính xác cao khi người dùng biết chính xác từ hoặc mã cần tìm.

### 2.2. Giới hạn của lexical search

Lexical search có thể bỏ lỡ document khi truy vấn và nội dung dùng cách diễn đạt khác nhau. Analyzer, synonym và fuzziness giúp xử lý một phần vấn đề nhưng không tự hiểu toàn bộ ngữ nghĩa.

Ví dụ `nơi lưu trú giá rẻ` và `khách sạn bình dân` có thể không khớp nếu không có synonym hoặc các token chung. Tìm kiếm từ khóa cũng không tự suy luận rằng “điện thoại chụp đêm tốt” có liên quan đến thông số camera, khẩu độ hoặc cảm biến.

Đối với trường mã sản phẩm, không nên thay lexical search bằng vector search. Embedding có thể coi hai mã gần giống là gần nhau trong không gian vector dù chúng đại diện cho hai sản phẩm khác nhau.

## 3. Tìm kiếm vector (vector search) là gì?

Vector search truy xuất document dựa trên độ tương tự giữa vector truy vấn và vector đã lưu trong index. Vector là một dãy số biểu diễn dữ liệu trong không gian nhiều chiều.

Ví dụ minh họa vector ba chiều:

```text
document A = [0.82, 0.15, 0.31]
document B = [0.79, 0.18, 0.28]
document C = [0.05, 0.91, 0.12]
query      = [0.80, 0.16, 0.30]
```

Trong ví dụ này, A và B gần query hơn C theo một metric phù hợp. Nhưng những con số chỉ có ý nghĩa nếu chúng được tạo trong cùng một không gian vector có quy tắc nhất quán.

Trong ứng dụng thực tế, vector thường được tạo bởi mô hình machine learning gọi là **embedding model**. Mô hình nhận văn bản, hình ảnh hoặc dữ liệu khác và chuyển thành một vector số. Mục tiêu huấn luyện của mô hình quyết định nội dung nào sẽ nằm gần nhau.

Elasticsearch lưu vector trong các field như `dense_vector` hoặc `sparse_vector`, rồi tìm các vector gần query bằng k-nearest neighbors (kNN), hoặc dùng truy vấn chính xác trên tập con nhỏ.

### 3.1. Dense vector

Dense vector là mảng có độ dài cố định, mỗi chiều thường có một giá trị. Ví dụ một mô hình có thể tạo vector 384, 768 hoặc 1536 chiều.

```json
{
  "embedding": [0.12, -0.04, 0.88, 0.31]
}
```

Các giá trị trên chỉ là ví dụ rút gọn; số chiều thực tế phải đúng với mô hình được dùng. Dense embedding thường phù hợp để biểu diễn ý nghĩa tổng thể, ngữ cảnh và nội dung đa ngôn ngữ nếu mô hình được huấn luyện cho mục tiêu đó.

### 3.2. Sparse vector

Sparse vector có không gian đặc trưng lớn nhưng chỉ một phần nhỏ chiều có giá trị khác 0. Với mô hình như ELSER, các chiều có thể tương ứng với token hoặc khái niệm được mở rộng, kèm trọng số. Cách này giữ nhiều dấu hiệu liên quan đến từ và khái niệm, thường dễ diễn giải hơn dense embedding.

Elasticsearch có field `sparse_vector` và truy vấn tương ứng để tìm kiếm trên biểu diễn sparse. Dense và sparse đều là vector search, nhưng cách biểu diễn và hành vi truy xuất khác nhau.

## 4. Tìm kiếm ngữ nghĩa (semantic search) là gì?

Semantic search là cách tìm nội dung dựa trên ý nghĩa và ý định, kể cả khi câu hỏi và document không dùng cùng từ. Ví dụ:

- Truy vấn: “làm sao ngủ ngon khi trời nóng”.
- Document: “mẹo làm mát phòng ngủ và cải thiện chất lượng giấc ngủ mùa hè”.

Hai đoạn có thể ít từ trùng nhau nhưng vẫn liên quan về ý nghĩa. Mô hình embedding được huấn luyện phù hợp có thể đưa chúng đến gần nhau trong không gian vector.

Cần phân biệt **vector search là kỹ thuật truy xuất**, còn **semantic search là mục tiêu tìm kiếm theo ý nghĩa**. Vector search có thể dùng cho semantic search, tìm ảnh tương tự, gợi ý sản phẩm hoặc phát hiện bản ghi gần trùng. Ngược lại, semantic search có thể được triển khai bằng dense vector, sparse vector hoặc workflow được Elasticsearch quản lý.

Một vector bất kỳ không tự trở thành biểu diễn ngữ nghĩa. Nếu vector được tạo từ mã ngẫu nhiên, số đo cảm biến hoặc một phép biến đổi không học ý nghĩa ngôn ngữ, tìm kiếm gần nhất vẫn là vector search nhưng không nhất thiết là semantic search.

### 4.1. Vai trò của embedding model

Embedding model quyết định cách dữ liệu được ánh xạ vào vector space. Một mô hình tốt cho câu hỏi và tài liệu cần đưa các cặp có liên quan về gần nhau, đồng thời tách những nội dung không liên quan.

Cùng một câu có thể cho vector khác nhau khi dùng hai model khác nhau. Vì vậy:

- Vector của document và vector của query phải được tạo bởi cùng model hoặc một cặp model được thiết kế tương thích.
- Số chiều phải khớp với mapping.
- Cùng một quy trình tiền xử lý, chuẩn hóa và chunking cần được áp dụng nhất quán.
- Khi đổi model, cần lập kế hoạch tạo lại embedding và reindex dữ liệu.
- Với dữ liệu đa ngôn ngữ, phải kiểm tra model hỗ trợ ngôn ngữ của người dùng và chất lượng trên bộ dữ liệu thật.

## 5. So sánh ba cách tìm kiếm

| Tiêu chí | Từ khóa (lexical) | Vector | Ngữ nghĩa (semantic) |
|---|---|---|---|
| Cơ sở truy xuất | Token và thống kê văn bản | Độ tương tự giữa vector | Ý nghĩa/ý định được mô hình biểu diễn |
| Thành phần cốt lõi | Analyzer, inverted index, BM25 | Embedding, vector field, similarity/kNN | Embedding model hoặc semantic model, vector retrieval |
| Trùng từ bắt buộc | Thường có mức độ, tùy query/analyzer | Không | Không |
| Mã định danh chính xác | Rất phù hợp | Không nên dùng làm tiêu chí duy nhất | Không nên dùng làm tiêu chí duy nhất |
| Cách diễn đạt khác nhau | Hạn chế nếu thiếu synonym | Có thể xử lý nếu embedding phản ánh ý nghĩa | Là mục tiêu chính |
| Chi phí vận hành | Thường thấp hơn, không cần model embedding | Có chi phí tạo/lưu/tìm vector | Có thêm chi phí model, inference và đánh giá |
| Khả năng giải thích | Token, analyzer, BM25 | Metric và vector similarity | Phụ thuộc model và workflow |
| Ví dụ | Tìm SKU `AP-300` | Tìm sản phẩm có vector gần sản phẩm đang xem | “áo khoác đi mưa nhẹ” tìm mô tả “áo chống thấm dùng khi di chuyển” |

Semantic search thường được xây dựng trên vector search nhưng không phải khái niệm đồng nghĩa. Một hệ thống có thể chạy vector search cho recommendation mà không hề nhận truy vấn ngôn ngữ tự nhiên. Một hệ thống semantic search có thể sử dụng sparse vector để mở rộng khái niệm thay vì dense vector.

## 6. Ví dụ thực tế: cùng dữ liệu, ba cách truy xuất

Giả sử catalog có ba sản phẩm:

| ID | Tên | Mô tả |
|---|---|---|
| P-01 | AirPure 300 | Máy lọc không khí cho phòng ngủ, giảm bụi mịn và vận hành êm. |
| P-02 | QuietFan Q2 | Quạt tuần hoàn không khí, độ ồn thấp, dùng trong phòng ngủ. |
| P-03 | AirPure Filter AP-300 | Bộ lọc thay thế dành riêng cho máy AirPure 300. |

Người dùng nhập: “thiết bị làm sạch không khí yên tĩnh cho phòng ngủ”.

- **Lexical search** có thể tìm P-01 và P-02 nếu có token chung như “không khí”, “phòng ngủ”, “yên tĩnh/êm” hoặc synonym phù hợp. P-03 có thể xuất hiện do chứa tên sản phẩm nhưng không nhất thiết đáp ứng ý định mua thiết bị hoàn chỉnh.
- **Vector search** có thể đưa P-01 lên cao vì embedding của truy vấn gần mô tả P-01. P-02 cũng có thể gần vì liên quan đến không khí và độ ồn. Chất lượng phụ thuộc embedding model và cách tạo vector.
- **Semantic search** nhắm đến việc hiểu “thiết bị làm sạch không khí” và “yên tĩnh cho phòng ngủ”, sau đó truy xuất document theo ý nghĩa. Nó vẫn cần metadata và filter để loại sản phẩm thay thế nếu người dùng đang tìm máy mới.

Đây là lý do relevance không chỉ là chọn query type. Cần kết hợp tín hiệu ngữ nghĩa với loại sản phẩm, trạng thái bán hàng, quyền truy cập, giá và các điều kiện nghiệp vụ.

## 7. Metric đo độ tương tự vector

Elasticsearch hỗ trợ nhiều cách đo độ tương tự. Chọn metric theo cách model tạo vector và cấu hình mapping.

### 7.1. Cosine similarity

Cosine similarity đo cosine của góc giữa hai vector:

```text
cosine(q, d) = dot(q, d) / (norm(q) * norm(d))
```

Nó tập trung vào hướng của vector hơn độ lớn. Đây là lựa chọn phổ biến cho embedding văn bản. Khi dùng cosine, vector không được là vector zero.

### 7.2. Dot product

Dot product là tích vô hướng:

```text
dot(q, d) = sum_i(q_i * d_i)
```

Giá trị phụ thuộc cả hướng lẫn độ lớn. Cách dùng an toàn phụ thuộc yêu cầu chuẩn hóa của model và mapping; không tự ý chuẩn hóa hoặc đổi metric mà không kiểm tra quy trình embedding.

### 7.3. L2 norm

L2 norm đo khoảng cách Euclid giữa hai vector:

```text
L2(q, d) = sqrt(sum_i((q_i - d_i)^2))
```

Khoảng cách càng nhỏ thì vector càng gần. Trong API Elasticsearch, tên similarity và cách chuyển thành điểm truy vấn được quy định bởi field mapping.

### 7.4. Chọn metric

| Metric | Trực giác | Khi cân nhắc |
|---|---|---|
| `cosine` | So hướng vector | Embedding văn bản phổ biến, model được đánh giá bằng cosine. |
| `dot_product` | Tích vô hướng | Model được huấn luyện/chuẩn hóa phù hợp với dot product. |
| `l2_norm` | Khoảng cách Euclid | Model hoặc bài toán sử dụng khoảng cách Euclid. |

Không nên chọn metric chỉ vì một metric cho điểm số nhìn lớn hơn. Điểm cosine, dot product và L2 không cùng thang đo; hãy theo hướng dẫn của model và đo trên tập đánh giá.

## 8. Mapping dense_vector trong Elasticsearch

Ví dụ mapping cho catalog dùng embedding ba chiều để minh họa cấu trúc. Vector mẫu trong lab là dữ liệu giả lập, không được tạo bởi mô hình ngữ nghĩa thực tế.

```http
PUT /products-vector-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "status": {
        "type": "keyword"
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

Giải thích:

- `dense_vector` khai báo field lưu vector dense.
- `dims` là số chiều; giá trị khi index và query phải khớp.
- `index: true` cho phép sử dụng cấu trúc vector index để tìm kNN gần đúng.
- `similarity` xác định metric dùng để so sánh vector.

Với model thực tế, thay `dims: 3` bằng đúng số chiều do model tạo ra. Đừng cắt bớt hoặc thêm số 0 để ép vector khớp mapping; việc đó làm thay đổi không gian embedding và có thể khiến kết quả vô nghĩa.

Kiểm tra mapping:

```http
GET /products-vector-lab/_mapping
```

## 9. Index dữ liệu vector mẫu

Dùng ba vector giả lập để quan sát cơ chế kNN:

```http
PUT /products-vector-lab/_doc/1?refresh=wait_for
{
  "product_id": "P-01",
  "title": "AirPure 300",
  "description": "Máy lọc không khí cho phòng ngủ, giảm bụi mịn và vận hành êm.",
  "status": "active",
  "embedding": [0.90, 0.10, 0.05]
}

PUT /products-vector-lab/_doc/2?refresh=wait_for
{
  "product_id": "P-02",
  "title": "QuietFan Q2",
  "description": "Quạt tuần hoàn không khí độ ồn thấp cho phòng ngủ.",
  "status": "active",
  "embedding": [0.82, 0.18, 0.12]
}

PUT /products-vector-lab/_doc/3?refresh=wait_for
{
  "product_id": "P-03",
  "title": "AirPure Filter AP-300",
  "description": "Bộ lọc thay thế cho máy AirPure 300.",
  "status": "active",
  "embedding": [0.05, 0.15, 0.95]
}
```

Kiểm tra document:

```http
GET /products-vector-lab/_search
{
  "query": {
    "match_all": {}
  },
  "_source": [
    "product_id",
    "title",
    "description",
    "embedding"
  ]
}
```

Các vector trong ví dụ được chọn để P-01 và P-02 gần nhau hơn P-03 theo cosine. Đây chỉ là minh họa thuật toán; không thể suy ra ý nghĩa của vector thực bằng cách nhìn từng chiều.

## 10. Tìm kiếm kNN gần đúng

Approximate kNN tìm các vector gần query bằng cấu trúc chỉ mục vector, thường dựa trên HNSW. Thay vì tính similarity với mọi document, thuật toán duyệt một phần không gian ứng viên để giảm độ trễ trên tập dữ liệu lớn.

Ví dụ:

```http
POST /products-vector-lab/_search
{
  "size": 2,
  "_source": ["product_id", "title", "description"],
  "knn": {
    "field": "embedding",
    "query_vector": [0.88, 0.12, 0.08],
    "k": 2,
    "num_candidates": 20
  }
}
```

Các tham số chính:

- `field`: field vector cần tìm.
- `query_vector`: vector truy vấn.
- `k`: số kết quả gần nhất cần trả về từ kNN.
- `num_candidates`: số candidate được xét ở mỗi shard trước khi tổng hợp kết quả.

`num_candidates` thường lớn hơn `k`. Tăng candidate có thể cải thiện recall nhưng tăng chi phí CPU và latency. Giá trị phù hợp cần được đo trên dữ liệu và số shard thực tế.

Với lab này, P-01 và P-02 dự kiến gần query hơn P-03. Vì vector là dữ liệu minh họa, thứ tự điểm chỉ phục vụ kiểm tra cấu trúc query chứ không chứng minh semantic quality.

## 11. Lọc kết quả vector theo điều kiện nghiệp vụ

Vector similarity không thay thế filter. Một ứng dụng thương mại có thể chỉ cho phép tìm sản phẩm đang bán, thuộc đúng tenant và nằm trong danh mục được chọn.

Có thể thêm filter ngay trong kNN query:

```http
POST /products-vector-lab/_search
{
  "size": 5,
  "knn": {
    "field": "embedding",
    "query_vector": [0.88, 0.12, 0.08],
    "k": 5,
    "num_candidates": 50,
    "filter": {
      "bool": {
        "filter": [
          {
            "term": {
              "status": "active"
            }
          }
        ]
      }
    }
  }
}
```

Filter trong kNN được áp dụng như điều kiện lọc cho candidate retrieval theo semantics của kNN query. Đọc tài liệu phiên bản Elasticsearch đang chạy để hiểu khác biệt giữa pre-filter và post-filter ở các kiểu query khác nhau.

Nếu cần bảo đảm người dùng chỉ thấy dữ liệu họ có quyền đọc, điều kiện ACL/tenant phải được thực thi phía server. Không nhận filter bảo mật từ client mà không xác thực.

## 12. Exact vector scoring và approximate kNN

Có hai chiến lược phổ biến:

| Phương pháp | Cách làm | Phù hợp |
|---|---|---|
| Approximate kNN | Tìm trong cấu trúc vector index để lấy candidate gần nhất | Tập dữ liệu lớn, yêu cầu latency thấp. |
| Exact scoring | Tính similarity cho mọi document trong tập được query/filter chọn | Tập nhỏ, candidate đã lọc mạnh hoặc cần kết quả chính xác trên tập đó. |

Ví dụ exact scoring bằng `script_score`:

```http
POST /products-vector-lab/_search
{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "term": {
          "status": "active"
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.88, 0.12, 0.08]
        }
      }
    }
  }
}
```

Script tính cosine similarity cho từng document thỏa query bên trong. Phần cộng `1.0` giúp điểm score không âm trong ví dụ. Cách này có thể tốn kém nếu query phải duyệt hàng triệu document; hãy lọc tập dữ liệu trước và đo chi phí.

Approximate kNN đổi một phần recall để lấy hiệu năng. Exact scoring chính xác trên tập document được xét nhưng có thể không phù hợp khi tập đó quá lớn.

## 13. Semantic search với semantic_text

Elasticsearch cung cấp field `semantic_text` để đơn giản hóa quy trình semantic search. Khi index nội dung vào field này, Elasticsearch gửi văn bản đến inference endpoint đã cấu hình, tạo embedding và lưu biểu diễn vector phục vụ truy vấn.

Ví dụ mapping:

```http
PUT /knowledge-semantic
{
  "mappings": {
    "properties": {
      "doc_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "my-text-embedding-endpoint"
      }
    }
  }
}
```

`my-text-embedding-endpoint` là tên inference endpoint do quản trị viên tạo và cấu hình trong cluster. Endpoint cần dùng model phù hợp với dữ liệu và được phép gọi từ Elasticsearch. Một số deployment có default endpoint; mặc định này thay đổi theo phiên bản và loại deployment. Trong môi trường production, nên chỉ rõ inference endpoint để kiểm soát model.

Index document:

```http
PUT /knowledge-semantic/_doc/1?refresh=wait_for
{
  "doc_id": "KB-001",
  "title": "Hướng dẫn chăm sóc pin laptop",
  "content": "Giảm nhiệt độ khi sạc, tránh để pin cạn kiệt thường xuyên và dùng bộ sạc phù hợp."
}
```

Truy vấn ngữ nghĩa:

```http
POST /knowledge-semantic/_search
{
  "query": {
    "match": {
      "content": {
        "query": "làm thế nào để pin máy tính dùng được lâu hơn"
      }
    }
  }
}
```

Với field `semantic_text`, query `match` được Elasticsearch xử lý theo semantic workflow của field và inference configuration. Không cần tự gửi vector số trong request như khi dùng `dense_vector` thủ công.

Để chạy ví dụ, cần một inference endpoint hoạt động, model có quyền truy cập và deployment hỗ trợ workflow `semantic_text`. Nếu thiếu endpoint, mapping hoặc thao tác index có thể báo lỗi.

## 14. Semantic search bằng sparse vector

Dense vector biểu diễn nội dung thành các tọa độ liên tục. Sparse vector giữ một tập đặc trưng thưa, thường là token hoặc khái niệm có trọng số. ELSER (Elastic Learned Sparse Encoder) là mô hình của Elastic tạo biểu diễn sparse phục vụ semantic retrieval.

Sparse retrieval có thể hữu ích khi cần mở rộng truy vấn sang các thuật ngữ liên quan nhưng vẫn muốn giữ dấu hiệu từ vựng có thể quan sát. Ví dụ truy vấn “xe chạy điện” có thể được mở rộng sang các khái niệm liên quan đến EV, pin hoặc sạc nếu model học được quan hệ đó.

Các field và query thường gặp:

- Field `sparse_vector` lưu biểu diễn sparse.
- Query `sparse_vector` gửi văn bản và inference endpoint để tạo query representation.
- Ingest pipeline hoặc inference workflow tạo biểu diễn cho document.
- Cấu hình endpoint, model và field phải tương thích.

Ví dụ hình dạng query:

```http
POST /articles-elser/_search
{
  "query": {
    "sparse_vector": {
      "field": "content_embedding",
      "inference_id": "my-elser-endpoint",
      "query": "cách giảm tiêu thụ điện của xe điện"
    }
  }
}
```

Đây là ví dụ minh họa API; index phải có field sparse vector được tạo theo workflow ELSER tương ứng và inference endpoint `my-elser-endpoint` phải tồn tại. Không thể chỉ thêm field `sparse_vector` rồi mong Elasticsearch tự sinh embedding nếu chưa cấu hình quy trình inference.

## 15. Tìm kiếm từ khóa và semantic search trong cùng index

Một ứng dụng thường cần lưu văn bản để lexical search và một field semantic để tìm theo ý nghĩa. Có thể dùng `text` cùng `semantic_text`:

```http
PUT /help-center
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "text"
      },
      "content_semantic": {
        "type": "semantic_text",
        "inference_id": "my-text-embedding-endpoint"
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

Index dữ liệu có cả hai dạng:

```http
PUT /help-center/_doc/1?refresh=wait_for
{
  "title": "Chính sách nghỉ phép năm",
  "content": "Nhân viên có số ngày nghỉ phép năm theo thâm niên và chính sách công ty.",
  "content_semantic": "Nhân viên có số ngày nghỉ phép năm theo thâm niên và chính sách công ty.",
  "category": "hr",
  "status": "published"
}
```

Có thể dùng ingest pipeline hoặc `copy_to` để tránh gửi lặp cùng một văn bản ở hai field. Khi dùng `copy_to`, kiểm tra kỹ mapping và semantics của field đích để đảm bảo nội dung được chuyển qua inference như mong muốn.

Lexical query:

```http
POST /help-center/_search
{
  "query": {
    "match": {
      "content": "nghỉ phép năm"
    }
  }
}
```

Semantic query:

```http
POST /help-center/_search
{
  "query": {
    "match": {
      "content_semantic": {
        "query": "tôi được nghỉ có lương bao nhiêu ngày mỗi năm"
      }
    }
  }
}
```

Lưu song song hai dạng giúp ứng dụng chọn chiến lược truy xuất phù hợp hoặc kết hợp chúng trong hybrid search.

## 16. Hybrid search: kết hợp lexical và vector

Hybrid search chạy nhiều chiến lược truy xuất rồi hợp nhất kết quả. Lexical search có thể tìm chính xác tên, mã hoặc từ khóa hiếm. Vector/semantic search có thể tìm document diễn đạt cùng ý theo cách khác.

Không nên cộng trực tiếp điểm BM25 với cosine similarity mà không có hiệu chỉnh, vì hai hệ điểm có phân phối và thang đo khác nhau. Một cách phổ biến là **Reciprocal Rank Fusion (RRF)**, hợp nhất dựa trên vị trí xếp hạng của document trong từng danh sách kết quả.

Công thức khái quát:

```text
RRF(d) = sum over retrievers r of 1 / (k0 + rank_r(d))
```

Trong đó `rank_r(d)` là thứ hạng document `d` trong danh sách của retriever `r`, còn `k0` là hằng số điều chỉnh ảnh hưởng của thứ hạng. Document đứng cao trong nhiều danh sách thường được ưu tiên.

Ví dụ hybrid search với một standard retriever và một kNN retriever:

```http
POST /products-vector-lab/_search
{
  "size": 5,
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "multi_match": {
                "query": "máy lọc không khí phòng ngủ",
                "fields": ["title^2", "description"]
              }
            }
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.88, 0.12, 0.08],
            "k": 10,
            "num_candidates": 50
          }
        }
      ],
      "rank_constant": 60,
      "rank_window_size": 50
    }
  }
}
```

Trong ví dụ, vector vẫn là dữ liệu lab ba chiều. Với ứng dụng thực tế, thay bằng query embedding từ cùng model đã tạo document embedding. `rank_window_size` quyết định số kết quả mỗi retriever đưa vào bước hợp nhất; giá trị lớn hơn có thể tăng chất lượng nhưng tăng chi phí.

RRF giúp hợp nhất hai danh sách mà không cần giả định raw scores của hai hệ truy xuất cùng thang đo. Sau khi đánh giá, có thể dùng weighted RRF hoặc linear retriever nếu muốn điều chỉnh mức ảnh hưởng của từng nhánh.

## 17. Khi nào chọn lexical, vector, semantic hay hybrid?

| Bài toán | Cách phù hợp để bắt đầu | Lý do |
|---|---|---|
| Tìm SKU, mã đơn, số hợp đồng | Exact term/keyword query | Cần khớp chính xác. |
| Tìm bài viết theo tiêu đề hoặc từ khóa đã biết | Lexical search | Người dùng có thuật ngữ cụ thể. |
| Tìm tài liệu bằng cách diễn đạt tự nhiên | Semantic search | Cần hiểu ý nghĩa thay vì chỉ token. |
| Tìm sản phẩm giống sản phẩm đang xem | Vector search | Tìm lân cận trong embedding space. |
| Tìm ảnh có nội dung tương tự | Vector/multimodal search | So sánh embedding hình ảnh hoặc đa phương thức. |
| Tìm tài liệu có cả mã chính xác và ý nghĩa liên quan | Hybrid search | Kết hợp precision và recall. |
| Tìm trong tập nhỏ với filter chặt và cần score chính xác | Exact vector scoring | Có thể duyệt toàn bộ tập đã thu hẹp. |
| Tìm trong hàng triệu vector với latency thấp | Approximate kNN | Cân bằng tốc độ và recall. |

Hãy bắt đầu từ nhu cầu người dùng và kiểu dữ liệu. Không phải ứng dụng nào cũng cần embedding. Nếu dữ liệu chủ yếu là mã, tên riêng và thuộc tính chính xác, lexical search có thể đủ tốt, dễ vận hành và dễ giải thích.

## 18. Chunking tài liệu dài trước khi embedding

Một tài liệu dài có thể nói về nhiều chủ đề. Nếu tạo một embedding duy nhất cho toàn bộ tài liệu, vector có thể làm mờ đoạn nội dung thực sự liên quan đến câu hỏi.

**Chunking** chia tài liệu thành những đoạn nhỏ trước khi tạo embedding. Mỗi chunk trở thành một đơn vị truy xuất, thường lưu thêm metadata để biết nó thuộc tài liệu nào và nằm ở đâu.

Ví dụ cấu trúc:

```json
{
  "document_id": "manual-001",
  "chunk_id": "manual-001-03",
  "title": "Hướng dẫn vận hành",
  "chunk_text": "Để khởi động thiết bị, nhấn giữ nút nguồn trong ba giây...",
  "chunk_index": 3,
  "content_embedding": [0.12, -0.04, 0.88]
}
```

Khi query, hệ thống tìm các chunk liên quan rồi có thể gom về document gốc. Thiết kế chunk cần cân nhắc:

- Độ dài đoạn phù hợp với model và loại tài liệu.
- Giữ tiêu đề, mục cha hoặc ngữ cảnh cần thiết.
- Có thể dùng overlap giữa các chunk để không cắt đứt ý ở ranh giới.
- Lưu document ID, chunk index, nguồn và quyền truy cập.
- Tránh tạo quá nhiều chunk trùng lặp khiến index phình to.

Không có một kích thước chunk tối ưu cho mọi model và corpus. Hãy đánh giá bằng các câu hỏi thật, kiểm tra xem chunk trả về có đủ ngữ cảnh để trả lời hay không.

## 19. Chất lượng truy xuất và cách đánh giá

Vector search có thể trả kết quả “gần” theo embedding nhưng chưa chắc hữu ích cho người dùng. Cần đánh giá bằng bộ truy vấn và nhãn relevance.

Các chỉ số thường dùng:

- **Precision@k**: tỷ lệ kết quả liên quan trong top k.
- **Recall@k**: tỷ lệ document liên quan được tìm thấy trong top k so với toàn bộ document liên quan đã biết.
- **MRR**: đánh giá vị trí của kết quả liên quan đầu tiên.
- **nDCG@k**: đánh giá thứ hạng khi relevance có nhiều mức độ.
- **Latency p50/p95/p99**: thời gian phản hồi ở các phân vị.

Tạo tập đánh giá có truy vấn đại diện: từ khóa ngắn, câu tự nhiên, mã định danh, câu hỏi đa ngôn ngữ, truy vấn có từ phủ định và truy vấn không có kết quả phù hợp. Gắn nhãn relevance cho kết quả rồi so sánh lexical, vector và hybrid.

Đừng chỉ đánh giá bằng một vài truy vấn demo. Một model có thể rất tốt với câu dài nhưng kém với tên riêng, số liệu hoặc tiếng Việt không dấu. Theo dõi cả chất lượng và latency sau khi đổi model, chunking, metric, số candidate hoặc RRF parameters.

## 20. Hiệu năng, lưu trữ và vận hành vector

Vector có thể chiếm dung lượng đáng kể. Với dense vector float 32-bit, phần dữ liệu thô tăng xấp xỉ theo số chiều nhân số document, chưa kể cấu trúc index và overhead.

Các hướng tối ưu:

- **Giảm dữ liệu không cần thiết**: chỉ embedding field thực sự cần tìm kiếm.
- **Chọn model và dimensions hợp lý**: vector lớn hơn thường tăng chi phí lưu trữ và tính toán; không mặc định số chiều cao luôn tốt hơn.
- **Quantization**: giảm độ chính xác lưu trữ để tiết kiệm bộ nhớ và tăng tốc, đổi lại có thể giảm recall hoặc độ chính xác.
- **Điều chỉnh num_candidates**: tăng candidate thường cải thiện recall nhưng tăng latency và CPU.
- **Đo shard và segment**: vector index được xây dựng trên shard; số shard, kích thước segment và merge ảnh hưởng hiệu năng.
- **Dùng filter đúng chỗ**: giới hạn tập ứng viên theo tenant, trạng thái hoặc quyền truy cập.
- **Chunking có kiểm soát**: quá nhiều chunk làm tăng số vector cần lưu và truy xuất.
- **Theo dõi inference**: embedding generation có thể là phần chi phí lớn ở ingest hoặc query time.

Một số phiên bản Elasticsearch hỗ trợ các dạng quantization như int8, int4 hoặc BBQ. Cấu hình, mặc định và hỗ trợ phụ thuộc phiên bản, field mapping và deployment. Hãy đọc tài liệu đúng phiên bản trước khi áp dụng.

Với index chủ yếu phục vụ vector, Elasticsearch có thể cung cấp index mode tối ưu cho workload vector ở những phiên bản/deployment hỗ trợ. Không bật một mode chỉ vì tên gọi; hãy so sánh benchmark, yêu cầu ingest, update, filter và khả năng vận hành.

## 21. Bảo mật và quyền truy cập trong semantic retrieval

Semantic search không làm thay đổi nguyên tắc phân quyền dữ liệu. Nếu người dùng không được đọc một tài liệu, vector retrieval không được phép đưa tài liệu đó vào kết quả.

Các nguyên tắc quan trọng:

- Áp dụng filter ACL/tenant ở phía server cho mọi nhánh lexical và vector.
- Không để client tự quyết định tenant ID hoặc danh sách quyền.
- Bảo đảm cùng filter được áp dụng khi hợp nhất kết quả hybrid.
- Kiểm tra quyền đối với document gốc khi truy xuất theo chunk.
- Không đưa dữ liệu nhạy cảm vào dịch vụ embedding bên ngoài nếu chưa được phép.
- Quản lý API key, inference endpoint và quyền gọi model bằng secret/role phù hợp.
- Cân nhắc dữ liệu được gửi đến model có lưu trữ hoặc xử lý ngoài cluster hay không.

Nếu hệ thống có nhiều nhánh retriever, chỉ cần một nhánh thiếu filter cũng có thể làm lộ kết quả. Hãy kiểm thử các tình huống user không có quyền, tenant không tồn tại, document đổi ACL và chunk cũ còn trong index.

## 22. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| kNN báo vector sai số chiều | Query vector không khớp `dims` của mapping. | Đếm phần tử và kiểm tra model output. |
| Kết quả vector không liên quan | Document và query dùng model khác nhau hoặc model không phù hợp ngôn ngữ. | Xác minh model ID, preprocessing và bộ đánh giá. |
| Vector query không trả kết quả | Field không có vector, sai field name, filter loại hết document hoặc index chưa refresh. | Kiểm tra mapping, document và filter. |
| kNN chậm | `num_candidates` lớn, vector index nặng, shard/segment chưa phù hợp. | Đo latency và thử các candidate size trên dữ liệu đại diện. |
| Approximate kNN bỏ lỡ kết quả tốt | Recall của cấu trúc ANN chưa đủ cho workload. | Tăng candidate, đánh giá recall hoặc thử exact search trên tập nhỏ. |
| Semantic field không index được | Inference endpoint chưa tồn tại, không khả dụng hoặc sai quyền. | Kiểm tra inference endpoint, model và quyền truy cập. |
| Hybrid xếp hạng bất thường | Raw scores không cùng thang đo hoặc một nhánh có tập candidate quá nhỏ. | Dùng RRF, điều chỉnh rank window và kiểm tra kết quả từng nhánh. |
| Semantic search tiếng Việt kém | Model không hỗ trợ tốt tiếng Việt hoặc dữ liệu huấn luyện không phù hợp. | Tạo benchmark tiếng Việt, thử model đa ngôn ngữ và đánh giá. |
| Tài liệu dài không được tìm thấy đúng đoạn | Embedding toàn tài liệu làm mất tín hiệu đoạn nhỏ. | Chunk tài liệu và đánh giá kích thước/overlap. |
| Lộ document qua vector search | Filter ACL/tenant thiếu ở một nhánh truy xuất. | Kiểm tra filter phía server cho tất cả retriever và chunk. |

## 23. Bài tập thực hành

Dùng index `products-vector-lab` trong phần lab.

**Bài 1 — Phân loại.** Người dùng nhập chính xác mã `AP-300`. Nên bắt đầu bằng phương pháp nào?

*Đáp án:* Lexical search trên field keyword hoặc term query, vì mã định danh cần khớp chính xác.

**Bài 2 — Khác cách diễn đạt.** Người dùng tìm “nơi lưu trú giá rẻ”, document ghi “khách sạn bình dân”. Vì sao lexical search có thể bỏ lỡ?

*Đáp án:* Hai cụm có thể không chia sẻ token sau analyzer. Semantic search có thể tìm được nếu embedding model học được quan hệ ý nghĩa đó.

**Bài 3 — Vector.** Vector query có 768 chiều nhưng mapping khai báo `dims: 384`. Cần làm gì?

*Đáp án:* Dùng đúng model và mapping tương ứng; không cắt vector hoặc thêm giá trị để ép khớp.

**Bài 4 — Model consistency.** Document embedding được tạo bởi model A, query embedding được tạo bởi model B có cùng số chiều. Có thể so sánh trực tiếp không?

*Đáp án:* Không nên. Cùng số chiều không bảo đảm hai vector space tương thích. Cần dùng cùng model hoặc cặp model được huấn luyện tương thích.

**Bài 5 — Exact và approximate.** Tập dữ liệu chỉ có vài trăm document và cần tính chính xác similarity trên toàn bộ tập đã lọc. Phương pháp nào đáng cân nhắc?

*Đáp án:* Exact scoring như `script_score` trên tập đã lọc. Với tập lớn, approximate kNN thường phù hợp hơn về latency.

**Bài 6 — Hybrid.** Vì sao không nên cộng trực tiếp BM25 score với cosine score?

*Đáp án:* Hai score có thang đo và phân phối khác nhau. RRF hợp nhất thứ hạng để tránh giả định chúng cùng thang đo.

**Bài 7 — Chunking.** Tài liệu hướng dẫn 100 trang chỉ có một embedding. Vì sao câu hỏi về một bước nhỏ có thể trả kết quả kém?

*Đáp án:* Vector toàn tài liệu trộn nhiều chủ đề. Chia tài liệu thành chunk giúp truy xuất đúng đoạn liên quan hơn.

**Bài 8 — Semantic quality.** Một model hoạt động tốt với tiếng Anh nhưng kém với tiếng Việt. Có thể kết luận vector search không phù hợp không?

*Đáp án:* Chưa. Cần kiểm tra model có hỗ trợ tiếng Việt, tạo bộ đánh giá tiếng Việt và thử model đa ngôn ngữ hoặc model phù hợp hơn.

**Bài 9 — Bảo mật.** Hybrid query có lexical branch đã lọc tenant nhưng kNN branch không lọc tenant. Rủi ro là gì?

*Đáp án:* Nhánh kNN có thể trả document tenant khác vào danh sách hợp nhất. Mọi nhánh phải áp dụng filter bảo mật phía server.

**Bài 10 — Chọn phương pháp.** Ứng dụng cần tìm theo tên chính xác, ý nghĩa câu hỏi và thuộc tính trạng thái. Nên thiết kế thế nào?

*Đáp án:* Kết hợp lexical search cho tên/mã, semantic hoặc vector retrieval cho ý nghĩa, và filter cho trạng thái/ACL. Có thể dùng RRF để hợp nhất hai danh sách kết quả.

## 24. Tài liệu tham khảo

- [Elastic — Search approaches](https://www.elastic.co/docs/solutions/search/search-approaches): tổng quan full-text, semantic, vector, hybrid và reranking.
- [Elastic — Vector search in Elasticsearch](https://www.elastic.co/docs/solutions/search/vector): embedding, dense/sparse vector, semantic search, hybrid retrieval, quantization và chunking.
- [Elastic — kNN search in Elasticsearch](https://www.elastic.co/docs/solutions/search/vector/knn): điều kiện, approximate kNN, exact kNN và query vector builder.
- [Elastic — Semantic search with semantic_text](https://www.elastic.co/docs/solutions/search/semantic-search/semantic-search-semantic-text): inference, mapping, index và truy vấn semantic_text.
- [Elastic — RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever): hợp nhất lexical và vector result sets bằng Reciprocal Rank Fusion.
- [Elastic — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): mapping và tham số dense_vector.

**Ghi nhớ:** Lexical search so khớp token và xếp hạng bằng tín hiệu văn bản; vector search so sánh các biểu diễn số; semantic search dùng mô hình để truy xuất theo ý nghĩa. Embedding model quyết định chất lượng và không gian vector. Với ứng dụng thực tế, hãy chọn theo loại truy vấn, giữ model nhất quán, dùng filter cho điều kiện nghiệp vụ và đánh giá hybrid search trên tập truy vấn có nhãn trước khi triển khai.

