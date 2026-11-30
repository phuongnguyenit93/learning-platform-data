# Tìm kiếm kNN gần đúng với HNSW và tìm kiếm chính xác

## 1. Từ embedding đến tìm kiếm vector

Một hệ thống tìm kiếm ngữ nghĩa thường chuyển nội dung thành một vector số thực gọi là **embedding**. Mô hình embedding biến văn bản, hình ảnh hoặc dữ liệu khác thành một dãy số sao cho các nội dung có ý nghĩa gần nhau thường có vector gần nhau theo một metric đã chọn.

Ví dụ, hệ thống catalog có thể lưu:

- Nội dung sản phẩm: “Tai nghe không dây chống ồn”.
- Embedding: một vector có hàng trăm hoặc hàng nghìn chiều.
- Metadata: product_id, category, brand, tenant_id, status.
- Phiên bản model và thông tin preprocessing.

Khi người dùng hỏi “tai nghe dùng trên máy bay”, ứng dụng tạo query embedding từ câu hỏi bằng **cùng model và cùng quy trình preprocessing** với dữ liệu đã index. Elasticsearch so sánh query vector với vector của các document để tìm những document gần nhất.

Bài này tập trung vào hai cách thực hiện k-nearest neighbors (kNN):

- **Approximate kNN:** tìm gần đúng bằng cấu trúc chỉ mục HNSW. Hệ thống khám phá một tập candidate nhỏ hơn toàn bộ corpus để giảm latency, đổi lại có thể bỏ lỡ một số neighbor tốt nhất.
- **Exact kNN:** tính similarity với mọi document trong tập ứng viên sau filter. Kết quả chính xác theo metric đã chọn, nhưng chi phí tăng theo số vector cần quét.

Elasticsearch lưu vector bằng field type dense_vector. Khi indexing được bật, Elasticsearch có thể xây HNSW để phục vụ approximate kNN. Khi không cần cấu trúc approximate, có thể lưu vector không index và dùng dense_vector query hoặc script_score để tìm chính xác.

Bài thuộc chương **Vector và ngữ nghĩa** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối embedding, dense_vector mapping, HNSW, similarity metrics, shard/segment, Query DSL, filtering, quantization, recall evaluation và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Giải thích kNN, embedding, similarity và khoảng cách vector.
2. Phân biệt approximate kNN với exact brute-force search.
3. Tạo dense_vector field và giữ dimensions/model contract nhất quán.
4. Mô tả HNSW graph và vai trò của m, ef_construction.
5. Điều chỉnh k và num_candidates để cân bằng recall với latency.
6. Chọn cosine, dot_product, l2_norm hoặc max_inner_product đúng với embedding.
7. Đặt filter bên trong kNN để pre-filter kết quả.
8. Dùng dense_vector query hoặc script_score cho exact search.
9. Đánh giá recall@k bằng exact search làm ground truth.
10. Hiểu quantization, oversampling và rescoring.
11. Đọc tác động của shard, segment, page cache và indexing workload.
12. Tích hợp vector search vào Java/Spring Data Elasticsearch.

**Nguyên tắc cốt lõi:** approximate search tối ưu tốc độ trên corpus lớn; exact search quét toàn bộ tập đã lọc và phù hợp làm baseline đánh giá hoặc tìm kiếm trên tập nhỏ. Chọn metric và model nhất quán, đo recall/latency trên dữ liệu thật, rồi mới tinh chỉnh HNSW.

## 2. kNN và các khái niệm cần nắm

### 2.1. Vector và embedding

Vector là một dãy số biểu diễn một đối tượng trong không gian nhiều chiều:

~~~json
{
  "embedding": [0.91, 0.12, -0.08, 0.44]
}
~~~

Ví dụ trên có 4 chiều để minh họa. Embedding thực tế có thể có hàng trăm hoặc hàng nghìn chiều tùy model.

Embedding model học cách ánh xạ nội dung vào không gian vector. Nếu model được huấn luyện để biểu diễn ngữ nghĩa, các nội dung tương tự có xu hướng nằm gần nhau theo metric tương ứng.

Không nên tự diễn giải từng chiều như một thuộc tính có tên cụ thể. Phần lớn embedding là biểu diễn phân tán; ý nghĩa nằm trong toàn bộ vector và cách model huấn luyện.

### 2.2. k-nearest neighbors

Với query vector q, kNN tìm k document có vector gần q nhất:

~~~text
query vector q
      |
      v
so sánh với vector của các document
      |
      v
xếp theo similarity / distance
      |
      v
trả về k document gần nhất
~~~

k là số neighbor mong muốn. Nếu k = 10, mục tiêu là trả 10 document phù hợp nhất trong tập tìm kiếm theo metric đã chọn.

kNN chỉ đánh giá độ gần của vector. Nó không tự hiểu quyền truy cập, tenant, trạng thái sản phẩm hoặc điều kiện nghiệp vụ. Những điều kiện đó cần được kết hợp bằng filter.

### 2.3. Similarity và distance

Có hai cách diễn đạt cùng một mục tiêu:

- Similarity càng cao thì vector càng giống nhau.
- Distance càng thấp thì vector càng gần nhau.

Elasticsearch chuyển kết quả metric thành _score dương, trong đó score cao hơn có nghĩa document được xếp hạng cao hơn. Không so sánh score số học giữa các metric hoặc giữa các model khác nhau nếu chưa chuẩn hóa semantics.

### 2.4. Approximate không có nghĩa ngẫu nhiên

Approximate kNN sử dụng cấu trúc dữ liệu để tránh quét toàn bộ vector. Thuật toán tìm một tập candidate có khả năng chứa các neighbor tốt nhất, rồi xếp hạng candidate đó.

Kết quả thường rất gần exact result nếu cấu hình tốt, nhưng không có bảo đảm luôn trả đúng tập k neighbor toàn cục. Mức độ tìm đúng các neighbor thực sự được gọi là **recall**.

### 2.5. Exact search

Exact search tính similarity giữa query vector và mọi document có vector trong tập ứng viên. Nếu query có filter category=audio, hệ thống có thể chỉ cần tính trên document audio phù hợp.

Exact search có thể dùng làm:

- Baseline để đo chất lượng approximate kNN.
- Tìm kiếm trên tập nhỏ hoặc tập đã filter mạnh.
- Use case cần kết quả chính xác theo metric.
- Kiểm tra hành vi model, metric và dữ liệu vector.

Với corpus lớn, quét mọi vector cho mỗi request có thể tốn CPU và latency đáng kể.

## 3. dense_vector mapping và hợp đồng embedding

### 3.1. Tạo field dense_vector

Ví dụ mapping:

~~~http
PUT products-vector
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 384,
        "similarity": "cosine"
      }
    }
  }
}
~~~

Các thuộc tính quan trọng:

- type: dense_vector xác định field lưu vector.
- dims: số chiều của vector. Query vector phải có đúng số chiều.
- similarity: metric được dùng khi tìm kiếm vector có indexing.
- index: bật/tắt indexing cho approximate kNN; mặc định hiện hành là true.
- index_options: cấu hình kiểu chỉ mục vector và tham số HNSW/quantization trong các trường hợp được hỗ trợ.
- element_type: kiểu biểu diễn phần tử như float, byte, bit hoặc bfloat16 tùy phiên bản và tính năng.

Đối với bài lab, dùng dimensions nhỏ để dễ đọc. Trong production, dimensions phải khớp với output của model embedding.

### 3.2. Không trộn embedding khác model

Một vector từ model A không thể được coi là tương đương vector cùng số chiều từ model B. Hai model có thể dùng cùng dimensions nhưng học hai không gian biểu diễn khác nhau.

Lưu metadata như:

~~~json
{
  "embedding_model": "text-embedding-model-v3",
  "embedding_version": "2026-11",
  "embedding_dims": 384,
  "embedding_text_hash": "..."
}
~~~

Khi thay model, tokenizer, normalization hoặc prompt tạo embedding, hãy đánh giá lại chất lượng và lên kế hoạch re-embed/reindex. Không trộn vector của hai phiên bản model trong cùng field chỉ vì dimensions giống nhau.

### 3.3. Dùng cùng pipeline cho document và query

Quy trình phải nhất quán:

1. Chọn model embedding.
2. Chuẩn hóa nội dung theo cùng quy tắc.
3. Tạo document embedding khi ingest.
4. Lưu vector cùng metadata.
5. Khi search, tạo query embedding bằng cùng model và preprocessing.
6. Gửi vector đúng dimensions tới Elasticsearch.

Nếu document embedding được tạo từ title + description nhưng query embedding chỉ từ title, chất lượng vẫn có thể tốt nếu model được thiết kế phù hợp, nhưng đó là lựa chọn sản phẩm cần đánh giá. Điều quan trọng là query/document representation phải thuộc không gian vector tương thích.

### 3.4. Dense vector là single-valued

Một dense_vector field lưu một vector cho mỗi document. Không dùng một field dense_vector như mảng các vector độc lập. Nếu một document cần nhiều embedding, thiết kế nhiều field hoặc mô hình nested phù hợp với phiên bản và API đang dùng.

Dense vector không hỗ trợ aggregation hoặc sort thông thường như keyword/numeric fields. Hãy lưu thêm metadata scalar để filter, group hoặc sort nghiệp vụ.

### 3.5. index true và index false

| Mapping | Mục đích | Tìm kiếm |
|---|---|---|
| index: true | Tạo cấu trúc phục vụ approximate kNN | knn option/query |
| index: false | Lưu vector để exact scoring | dense_vector query hoặc script_score |
| index_options.type: flat | Brute-force vector index trong các cấu hình hỗ trợ | Exact/flat retrieval theo tính năng phiên bản |

Nếu chỉ cần exact scoring, tắt indexing có thể giảm chi phí xây HNSW và tăng tốc ingest. Nếu cần approximate kNN ở quy mô lớn, bật indexing để tạo cấu trúc tìm kiếm.

### 3.6. Vector zero và dimensions

Với cosine similarity, vector có độ lớn bằng 0 không hợp lệ vì cosine không xác định. Query vector cũng cần có đúng dimensions và phải tuân thủ điều kiện của metric.

Validate ở tầng ứng dụng:

- Không có NaN hoặc Infinity.
- Số phần tử đúng dimensions.
- Không phải zero vector khi dùng cosine.
- Vector query được tạo bằng đúng model.
- Nếu dùng dot_product với float, document và query vectors phải được chuẩn hóa về unit length.

## 4. Chọn similarity metric

Elasticsearch hỗ trợ các metric chính cho dense_vector: cosine, dot_product, l2_norm và max_inner_product. Metric phải phù hợp với cách embedding model được huấn luyện và chuẩn hóa.

### 4.1. Cosine similarity

Cosine đo góc giữa hai vector, ít phụ thuộc độ lớn vector hơn:

\[
\operatorname{cosine}(q,v)=
\frac{q \cdot v}{\|q\|\|v\|}
\]

Giá trị cosine nằm trong [-1, 1] với vector khác zero. Cosine thường phù hợp với embedding ngữ nghĩa khi hướng vector quan trọng hơn magnitude.

Ví dụ mapping:

~~~json
{
  "embedding": {
    "type": "dense_vector",
    "dims": 384,
    "similarity": "cosine"
  }
}
~~~

Với cosine, Elasticsearch tự chuẩn hóa vector khi index để có thể tính nội bộ hiệu quả hơn. Document _score được chuyển đổi theo công thức:

\[
\_score = \frac{1+\operatorname{cosine}(q,v)}{2}
\]

Score vì thế không phải cosine thô. Thứ tự xếp hạng vẫn tăng theo cosine similarity.

Cosine không chấp nhận vector zero.

### 4.2. Dot product

Dot product là tổng tích các chiều tương ứng:

\[
q \cdot v = \sum_i q_i v_i
\]

Với element_type float, Elasticsearch yêu cầu cả document vectors và query vector có độ dài unit length khi dùng dot_product. Trong trường hợp này, dot product tương đương cosine và được tính hiệu quả.

Mapping:

~~~json
{
  "embedding": {
    "type": "dense_vector",
    "dims": 384,
    "similarity": "dot_product"
  }
}
~~~

Không dùng dot_product cho float vectors chưa được normalize nếu model không đảm bảo unit length. Nếu magnitude mang ý nghĩa và không muốn chuẩn hóa, cân nhắc max_inner_product.

### 4.3. L2 norm

L2 norm là khoảng cách Euclidean:

\[
d(q,v)=\sqrt{\sum_i(q_i-v_i)^2}
\]

Vector càng gần thì distance càng nhỏ. Elasticsearch chuyển distance thành score:

\[
\_score = \frac{1}{1+d(q,v)^2}
\]

Mapping:

~~~json
{
  "embedding": {
    "type": "dense_vector",
    "dims": 384,
    "similarity": "l2_norm"
  }
}
~~~

L2 thường phù hợp khi model và cách huấn luyện embedding được đánh giá bằng Euclidean distance. Không tự đổi cosine sang L2 chỉ vì hai vector đều là mảng float.

### 4.4. Max inner product

Max inner product dùng inner product nhưng không yêu cầu vector float đã normalize. Magnitude của vector có thể ảnh hưởng đáng kể đến ranking.

Elasticsearch chuyển kết quả thành score dương:

- Nếu inner product không âm, score bằng inner product + 1.
- Nếu inner product âm, score được biến đổi để tránh score âm.

Metric này phù hợp khi magnitude là một phần có ý nghĩa của biểu diễn model. Cần theo đúng hướng dẫn của embedding model.

### 4.5. Bảng chọn metric

| Metric | Điều kiện chính | Khi phù hợp |
|---|---|---|
| cosine | Vector không zero; Elasticsearch normalize cho indexed cosine | Semantic embeddings phổ biến |
| dot_product | Float vectors phải unit length | Model tạo normalized embeddings |
| l2_norm | So sánh Euclidean distance | Model được huấn luyện/đánh giá theo L2 |
| max_inner_product | Magnitude ảnh hưởng ranking | Model dùng maximum inner product |

Không có metric tốt nhất cho mọi embedding. Dùng metric theo model card hoặc cách huấn luyện, rồi kiểm chứng trên tập query có nhãn.

## 5. HNSW: cấu trúc tìm kiếm gần đúng

### 5.1. HNSW là gì?

HNSW viết tắt của Hierarchical Navigable Small World. Đây là cấu trúc đồ thị nhiều tầng được dùng để tìm nearest neighbors hiệu quả trong không gian vector.

Ở mức khái niệm:

- Mỗi vector là một node.
- Node được nối với một số neighbor.
- Các tầng trên có ít node hơn và giúp di chuyển nhanh qua không gian.
- Search bắt đầu từ entry point ở tầng cao, đi tới node có vẻ gần query hơn.
- Sau đó tiếp tục ở tầng thấp với phạm vi tìm kiếm chi tiết hơn.
- Thuật toán giữ một tập candidate thay vì so sánh với mọi vector.

~~~mermaid
flowchart TD
    Q["Query vector"] --> E["Entry point ở tầng cao"]
    E --> H["Di chuyển qua các node gần hơn"]
    H --> M["Xuống tầng tiếp theo"]
    M --> L["Khám phá candidate ở tầng thấp"]
    L --> C["Giữ candidate tốt nhất"]
    C --> R["Trả top k"]
~~~

Sơ đồ chỉ mô tả trực giác. HNSW thực tế dùng graph traversal và priority queues với các quy tắc chọn candidate cụ thể.

### 5.2. Vì sao HNSW nhanh hơn brute force?

Brute force tính similarity với tất cả N vectors. Với D dimensions, phần tính toán có quy mô gần O(N × D) cho mỗi query, chưa kể fetch và các bước khác.

HNSW khám phá một phần graph để thu thập candidate. Nó không cần so sánh với mọi vector, vì vậy có thể giảm latency đáng kể trên corpus lớn.

HNSW đổi một phần độ chính xác lấy tốc độ. Nếu search budget quá thấp, một số neighbor thật có thể không được khám phá.

### 5.3. Tham số m

m là số neighbor tối đa mà mỗi node có thể kết nối trong graph theo cấu hình HNSW.

- m lớn hơn thường tạo graph kết nối dày hơn.
- Graph dày hơn có thể giúp recall.
- Memory và chi phí indexing tăng.
- Graph traversal cũng có thể có thêm công việc.

Giá trị mặc định hiện hành trong mapping dense_vector là 16 cho HNSW index types có hỗ trợ. Chỉ thay đổi sau khi benchmark trên dataset thật.

### 5.4. Tham số ef_construction

ef_construction điều khiển số candidate được xem xét khi xây danh sách neighbor cho node mới.

- Giá trị lớn hơn thường tạo graph chất lượng hơn.
- Indexing chậm hơn và tốn thêm công việc build graph.
- Chất lượng graph tốt có thể giúp recall khi query.
- Đây là tham số xây dựng index, không phải ngân sách query.

Giá trị mặc định hiện hành là 100 trong mapping dense_vector cho HNSW index types có hỗ trợ.

### 5.5. num_candidates là tham số query-time quan trọng

Trong Elasticsearch, num_candidates là ngân sách candidate cho approximate HNSW search. Đây là núm điều chỉnh chính giữa latency và recall khi search.

- num_candidates phải lớn hơn hoặc bằng k.
- Giá trị tối đa được hỗ trợ là 10.000.
- Nếu tăng num_candidates, search thường khám phá nhiều candidate hơn và recall có thể tăng.
- Đổi lại, latency và công việc xử lý tăng.

Elasticsearch tìm graph trong từng segment, giữ top k ở shard, rồi phối hợp kết quả shard để tạo top k toàn cục. Vì vậy, nhiều segment có thể làm tăng candidate exploration.

Đừng nhầm num_candidates với tham số ef_search trong các thư viện HNSW khác. Với Search API của Elasticsearch, num_candidates là tham số được dùng để điều khiển candidate set.

### 5.6. Tác động của shard và segment

Vector graph được tổ chức theo segment trên shard. Một search có thể cần khám phá graph ở nhiều segment và nhiều shard.

Các yếu tố ảnh hưởng:

- Số primary shards.
- Số segment trên mỗi shard.
- Kích thước vector index.
- Mức độ phân bố dữ liệu.
- Số candidate mỗi segment.
- Tải concurrent search và indexing.
- Page cache có giữ được dữ liệu vector cần thiết hay không.

HNSW cần vector data/graph có thể được phục vụ hiệu quả từ filesystem page cache. Nếu dữ liệu vector vượt xa page cache, disk I/O có thể làm latency tăng mạnh.

Không tăng số shard chỉ để tăng tốc vector search. Nhiều shard có thể làm tăng fan-out, graph traversal và merge work. Chọn shard count dựa trên kích thước index, node resources và workload tổng thể.

### 5.7. HNSW và indexing cost

Xây graph là công việc tốn CPU và có thể làm ingest chậm hơn so với lưu vector không index.

Khi ingest:

- Dùng bulk indexing với batch hợp lý.
- Theo dõi indexing latency và merge.
- Tránh refresh quá thường xuyên khi ingest hàng loạt.
- Theo dõi segment count.
- Đảm bảo node có RAM/page cache phù hợp.
- Đo thời gian build graph sau khi thay m hoặc ef_construction.

## 6. Approximate kNN bằng Search API

### 6.1. Tạo HNSW mapping

Ví dụ mapping có vector 3 chiều:

~~~http
PUT products-ann
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "similarity": "cosine",
        "index": true,
        "index_options": {
          "type": "hnsw",
          "m": 16,
          "ef_construction": 100
        }
      }
    }
  }
}
~~~

HNSW type được khai báo tường minh để bài lab dễ đọc. Với production, kiểu index mặc định, quantization và các index_options được hỗ trợ phụ thuộc phiên bản Elasticsearch, element_type và dimensions. Kiểm tra mapping thực tế và tài liệu đúng version trước khi dựa vào default.

### 6.2. Index document vectors

~~~http
POST products-ann/_bulk?refresh=true
Content-Type: application/x-ndjson

{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
~~~

Các vector 3 chiều là dữ liệu giả để minh họa metric và API. Chúng không phải embedding thực của ngôn ngữ tự nhiên và không đại diện cho chất lượng model.

### 6.3. Query bằng top-level knn option

~~~http
POST products-ann/_search
Content-Type: application/json

{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [1.0, 0.0, 0.0],
    "k": 3,
    "num_candidates": 6
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

Các tham số:

- field: dense_vector field cần tìm.
- query_vector: embedding của truy vấn.
- k: số nearest neighbors mong muốn.
- num_candidates: số candidate được khám phá để chọn top k.
- size: số hits cuối cùng được trả trong response.

Với query vector [1, 0, 0] và cosine metric, vector p-001, p-002, p-003 được thiết kế gần hướng query nhất trong fixture. Approximate result vẫn là kết quả gần đúng; exact baseline ở phần sau dùng để kiểm chứng thứ tự.

### 6.4. Dùng knn query trong bool

Khi muốn kết hợp vector query với các query/filter khác, có thể dùng knn query:

~~~http
POST products-ann/_search
Content-Type: application/json

{
  "size": 3,
  "query": {
    "knn": {
      "field": "embedding",
      "query_vector": [1.0, 0.0, 0.0],
      "k": 3,
      "num_candidates": 6
    }
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

knn query có thể đặt trong bool query để kết hợp các điều kiện. Cần chú ý phạm vi filter: filter nằm bên trong knn clause có semantics pre-filter; filter là sibling của knn trong bool có thể được áp dụng sau vector retrieval.

### 6.5. Điều khiển candidate budget

Ví dụ lấy 10 kết quả với 100 candidates:

~~~json
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.1, 0.2, 0.3],
    "k": 10,
    "num_candidates": 100
  },
  "size": 10
}
~~~

Khi tuning:

1. Giữ k và corpus cố định.
2. Chạy num_candidates thấp làm baseline latency.
3. Tăng dần num_candidates.
4. So sánh recall@k với exact results.
5. Ghi p50/p95/p99 latency và CPU.
6. Chọn mức đáp ứng SLO và chất lượng tìm kiếm.

Không mặc định num_candidates càng cao càng tốt. Sau một mức, recall có thể tăng ít trong khi latency tăng đáng kể.

## 7. Filter trong approximate kNN: pre-filter và post-filter

### 7.1. Filter nằm trong knn clause

Nếu chỉ muốn tìm sản phẩm audio, đặt filter bên trong knn:

~~~json
{
  "knn": {
    "field": "embedding",
    "query_vector": [1.0, 0.0, 0.0],
    "k": 3,
    "num_candidates": 6,
    "filter": {
      "term": {
        "category": "audio"
      }
    }
  },
  "size": 3
}
~~~

Elasticsearch tìm nearest neighbors trong tập document thỏa filter và cố gắng trả k document phù hợp.

### 7.2. Filter sibling có thể chạy sau kNN

Ví dụ:

~~~json
{
  "query": {
    "bool": {
      "must": {
        "knn": {
          "field": "embedding",
          "query_vector": [1.0, 0.0, 0.0],
          "k": 3,
          "num_candidates": 6
        }
      },
      "filter": {
        "term": {
          "category": "audio"
        }
      }
    }
  },
  "size": 3
}
~~~

Ở dạng này, knn retrieval không biết trước category filter. Elasticsearch lấy nearest candidates trước, sau đó bool filter loại document không phải audio. Response có thể có ít hơn k hits dù index còn các document audio tương tự.

### 7.3. So sánh

| Cách đặt filter | Thời điểm | Hành vi |
|---|---|---|
| knn.filter | Trong quá trình kNN | Pre-filter; tìm k neighbors trong tập đã lọc |
| bool.filter sibling của knn query | Sau candidate retrieval | Có thể trả ít hơn k |
| top-level post_filter | Sau search retrieval | Có thể loại hits, không làm candidate retrieval tìm thêm |
| Exact query bool.filter | Trước exact vector scoring | Chỉ score document trong tập lọc |

Với filter chọn lọc, pre-filter thường là lựa chọn phù hợp để bảo đảm đủ k kết quả trong tập được phép. Tuy nhiên, HNSW filtered search đôi khi phải khám phá graph nhiều hơn để tìm đủ candidate phù hợp, nên latency có thể tăng.

Với filter rất rộng, post-filter có thể là lựa chọn trade-off nếu chấp nhận số hit ít hơn. Đo trên workload thật.

### 7.4. Filter không thay authorization ở backend

Tenant, quyền truy cập, trạng thái và soft-delete cần được áp dụng từ backend đáng tin cậy. Không cho client tự bỏ filter bảo mật hoặc tự thay tenant_id.

Với vector search đa tenant, filter cần nằm ở đúng phạm vi retrieval. Nếu filter tenant chỉ được áp dụng sau khi lấy top candidates, các candidate từ tenant khác có thể chiếm chỗ và làm giảm số kết quả của tenant hiện tại; đồng thời cần kiểm tra kỹ mọi đường truy cập để không trả dữ liệu ngoài quyền.

## 8. Exact kNN bằng dense_vector query

### 8.1. Exact search hoạt động thế nào?

Exact search tính similarity của query vector với mọi document có vector trong tập được chọn. Nếu query filter thu hẹp tập document, chỉ các document phù hợp mới cần được score.

Exact search không dùng HNSW graph để bỏ qua vector. Kết quả là nearest neighbors chính xác theo metric và tập document mà query xác định.

### 8.2. Mapping cho exact-only index

Nếu không cần approximate kNN, có thể tắt indexing vector:

~~~http
PUT products-exact
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": false
      }
    }
  }
}
~~~

index=false giúp tránh xây cấu trúc approximate vector index và có thể cải thiện indexing speed khi exact search là mục tiêu duy nhất.

### 8.3. Index cùng vector fixture

~~~http
POST products-exact/_bulk?refresh=true
Content-Type: application/x-ndjson

{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
~~~

### 8.4. Exact search bằng dense_vector query

~~~http
POST products-exact/_search
Content-Type: application/json

{
  "size": 3,
  "query": {
    "bool": {
      "must": {
        "dense_vector": {
          "field": "embedding",
          "query_vector": [1.0, 0.0, 0.0],
          "similarity_function": "cosine"
        }
      },
      "filter": {
        "term": {
          "category": "audio"
        }
      }
    }
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

dense_vector query chấm điểm tất cả document có vector trong tập query đã lọc. Vì fixture có category=audio, các document sports không cần tham gia vector scoring.

Tên và hỗ trợ của dense_vector query phụ thuộc phiên bản Elasticsearch. Nếu phiên bản đang chạy chưa hỗ trợ query này, dùng script_score với filter như phần tiếp theo.

### 8.5. Exact search bằng script_score

~~~http
POST products-exact/_search
Content-Type: application/json

{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "category": "audio"
              }
            }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.queryVector, 'embedding') + 1.0",
        "params": {
          "queryVector": [1.0, 0.0, 0.0]
        }
      }
    }
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

script_score chạy script cho document được query con chọn. Filter bên trong script_score.query giúp giới hạn số document được tính similarity.

Nếu dùng match_all, script có thể phải chạy trên toàn bộ corpus và làm latency tăng rất nhanh. Không dùng script_score vector trên tập lớn mà không có pre-filter đủ chọn lọc.

### 8.6. dense_vector query và script_score có thể khác numeric score

Hai cách có thể xếp document theo cùng thứ tự nếu dùng cùng metric, nhưng giá trị _score không nhất thiết giống nhau:

- dense_vector query dùng score transformation tích hợp của Elasticsearch.
- script_score trả giá trị do script tính, ví dụ cosineSimilarity + 1.0.

Không so sánh ngưỡng score từ hai API mà không tính tới transformation. Nếu kết hợp score với lexical relevance, phải chuẩn hóa hoặc dùng chiến lược fusion phù hợp.

## 9. Approximate và exact: chọn cách nào?

| Tiêu chí | Approximate kNN với HNSW | Exact kNN |
|---|---|---|
| Cách tìm | Graph traversal và candidate retrieval | Tính similarity trên mọi document trong tập lọc |
| Độ chính xác | Có thể bỏ lỡ neighbor thật | Chính xác theo metric/tập lọc |
| Latency | Thường thấp hơn trên corpus lớn | Tăng theo số vector phải quét |
| Indexing | Xây graph, có thể tốn CPU/memory | Có thể lưu vector không index |
| Query tuning | k, num_candidates và HNSW graph | Filter scope, script/query cost |
| Dùng cho | Production retrieval ở quy mô lớn | Tập nhỏ, filtered subset, ground truth |
| Đánh giá | Cần recall benchmark | Làm baseline cho recall |

### 9.1. Khi nào chọn HNSW?

- Corpus lớn.
- Search request có latency SLO thấp.
- Mỗi query cần top-k neighbor.
- Có thể chấp nhận recall nhỏ hơn 100% để đổi lấy tốc độ.
- Hạ tầng đủ RAM/page cache cho vector graph.

### 9.2. Khi nào chọn exact?

- Corpus nhỏ hoặc filter thu hẹp rất mạnh.
- Cần baseline chuẩn để đánh giá HNSW.
- Cần kết quả chính xác theo metric.
- Batch analysis không yêu cầu latency tương tác.
- Muốn dùng vector scoring tùy chỉnh bằng script_score.

### 9.3. Kết hợp hai cách

Một quy trình đánh giá thường dùng exact search để tạo ground truth trên một tập query mẫu, sau đó chạy HNSW với nhiều num_candidates và so sánh:

- Recall@k.
- Latency p50/p95/p99.
- CPU.
- Memory/page cache.
- Index size.
- Ingest/merge cost.

Trong production, có thể dùng HNSW để retrieval rồi exact-rescore candidate hoặc dùng quantized vector rescoring. Tuy nhiên, exact rescoring chỉ đánh giá lại candidate đã được tìm thấy; nó không khôi phục neighbor đã bị bỏ lỡ hoàn toàn ở bước retrieval.

## 10. Đo recall@k bằng exact baseline

### 10.1. Recall@k là gì?

Giả sử exact search trả tập E gồm k document chuẩn, approximate search trả tập A gồm k document. Recall@k:

\[
\operatorname{Recall@k} = \frac{|A \cap E|}{k}
\]

Nếu k=10 và approximate có 9 document trùng với exact top 10, recall@10 = 0.9.

Recall đo tỷ lệ neighbor chuẩn được tìm thấy. Nó không trực tiếp đo thứ tự ranking giữa các neighbor đã tìm thấy; có thể bổ sung NDCG@k hoặc metric ranking khác khi cần.

### 10.2. Xây ground-truth query set

Tập đánh giá nên có:

- Query vector đại diện cho input thật.
- Filter và tenant scope giống production.
- Exact top-k cho từng query.
- Query thuộc nhiều category, độ dài và loại nội dung.
- Query khó, query phổ biến và query hiếm.
- Phiên bản embedding model được ghi lại.

Exact baseline phải dùng cùng vector model, similarity metric, filter và snapshot dữ liệu với HNSW test.

### 10.3. Không chỉ đo một query

Recall phụ thuộc phân bố query và filter. Một cấu hình num_candidates có thể tốt với query phổ biến nhưng kém với query hiếm hoặc filter chọn lọc.

Báo cáo:

- Mean recall@k.
- Recall phân vị hoặc nhóm query khó.
- Tỷ lệ query đạt recall threshold.
- p50/p95/p99 latency.
- Số hits thực trả.
- CPU và memory.
- Tải khi nhiều query đồng thời.

### 10.4. Ví dụ đánh giá

| num_candidates | Recall@10 minh họa | p95 latency minh họa |
|---:|---:|---:|
| 20 | 0.88 | 18 ms |
| 50 | 0.94 | 25 ms |
| 100 | 0.97 | 39 ms |
| 200 | 0.985 | 62 ms |

Các con số chỉ minh họa trade-off, không phải benchmark của Elasticsearch hoặc cam kết cho cluster cụ thể.

Chọn cấu hình theo SLO. Nếu tăng candidate từ 100 lên 200 chỉ tăng recall rất ít nhưng latency tăng mạnh, cấu hình 100 có thể phù hợp hơn.

## 11. Quantization, memory và rescoring

### 11.1. Vì sao cần quantization?

Vector float32 chiếm nhiều memory. Khi số document và dimensions tăng, vector data cùng HNSW graph có thể gây áp lực lớn lên RAM/page cache.

Quantization giảm độ chính xác biểu diễn để giảm memory:

- int8_hnsw: scalar quantization 8-bit.
- int4_hnsw: scalar quantization 4-bit.
- bbq_hnsw: binary quantization.
- Các kiểu flat/quantized flat có semantics khác HNSW.

Mức nén cao thường tiết kiệm memory hơn nhưng có thể làm recall giảm. Kiểu mặc định được Elasticsearch chọn có thể thay đổi theo phiên bản, dimensions và element_type. Kiểm tra mapping/index_options của cluster thay vì dựa vào giả định mặc định.

### 11.2. Mức giảm memory chỉ là ước lượng

Theo tài liệu Elasticsearch hiện hành, các mức scalar/binary quantization có thể giảm footprint vector xấp xỉ:

| Kiểu | Mức memory so với float gốc | Đánh đổi |
|---|---:|---|
| int8 | Khoảng 4 lần ít hơn | Mất accuracy nhỏ |
| int4 | Khoảng 8 lần ít hơn | Mất accuracy nhiều hơn |
| BBQ | Khoảng 32 lần ít hơn | Mất accuracy lớn hơn, thường cần rescoring |

Đây là ước lượng cho vector representation/index và không phải tổng heap của toàn cluster. Graph, metadata, segment và các cấu trúc khác vẫn cần memory.

### 11.3. Oversampling và rescoring

Với vector quantized, approximate search có thể lấy nhiều candidate hơn k. Sau đó Elasticsearch dùng vector gốc để tính lại score cho một tập candidate lớn hơn và chọn top k cuối.

Luồng:

~~~text
HNSW / quantized retrieval
          |
          v
lấy nhiều candidate hơn k
          |
          v
rescore bằng original vectors
          |
          v
chọn top k sau rescoring
~~~

Ví dụ:

~~~json
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.1, -0.2, 0.3],
    "k": 10,
    "num_candidates": 100,
    "rescore_vector": {
      "oversample": 2.0
    }
  },
  "size": 10
}
~~~

oversample=2.0 yêu cầu rescoring một tập lớn hơn top k bằng original vectors. Giá trị phù hợp tùy model, dimensions, quantization và corpus; hãy đo recall/latency.

rescore_vector chỉ có ý nghĩa với quantized dense_vector. Với vector không quantized, Elasticsearch đã dùng vector gốc để scoring và tùy chọn rescoring này bị bỏ qua.

### 11.4. Rescoring không thể tìm candidate chưa được retrieval

Nếu exact nearest neighbor không xuất hiện trong candidate set do HNSW bỏ qua, bước rescoring không thể tự tạo ra document đó. Rescoring cải thiện thứ tự trong tập candidate đã tìm được, không thay thế recall tuning.

Khi recall thấp, kiểm tra num_candidates và graph quality trước. Nếu quantization gây mất recall, đánh giá oversampling/rescore.

## 12. Hybrid search: kết hợp lexical và vector

Vector search không phải lúc nào cũng thay thế full-text search. Với mã sản phẩm, tên riêng, số hiệu và thuật ngữ chính xác, lexical query có thể quan trọng. Với ý định ngữ nghĩa hoặc diễn đạt khác từ khóa, vector retrieval có thể hữu ích.

Một hệ thống có thể kết hợp:

- Lexical retrieval bằng BM25.
- Vector retrieval bằng kNN.
- Metadata filters.
- Score fusion hoặc reranking.

Top-level knn option có thể được kết hợp với query trong Search API theo semantics của phiên bản, hoặc dùng retriever/score fusion pipeline phù hợp. Không cộng trực tiếp BM25 score với vector score mà chưa kiểm tra scale và ranking behavior.

Một hướng đơn giản là Reciprocal Rank Fusion (RRF): kết hợp thứ hạng từ nhiều retriever thay vì cộng score thô. Khi dùng hybrid search, đánh giá bằng relevance judgments và query set đại diện.

## 13. Vận hành vector index

### 13.1. Page cache và memory

Approximate HNSW search cần truy cập graph/vector data hiệu quả. Elasticsearch khuyến nghị vector data phải vừa trong node page cache để đạt hiệu năng tốt.

Theo dõi:

- RAM khả dụng và page cache.
- JVM heap.
- Disk I/O và page faults.
- Search latency khi cache lạnh/nóng.
- Kích thước vector index.
- Segment count và merge activity.

Không mặc định toàn bộ vector data nằm trong JVM heap. Lucene vector structures và file-backed data có thể dựa nhiều vào filesystem page cache.

### 13.2. Segment merge

HNSW structures gắn với segment. Khi segment được merge, cấu trúc vector có thể được xây lại cho segment mới. Số segment cao có thể làm search phải khám phá nhiều graph hơn.

Vận hành cần cân bằng:

- Refresh interval.
- Ingest throughput.
- Merge throughput.
- Search latency.
- Số segment trên shard.

Không force merge thường xuyên trên index đang ghi. Force merge có thể tốn tài nguyên và không phải biện pháp tuning mặc định cho mọi vector index.

### 13.3. Shard sizing

Mỗi shard giữ một phần corpus và xử lý candidate cục bộ. Quá nhiều shard làm tăng fan-out; shard quá lớn có thể tăng memory/segment pressure.

Chọn shard dựa trên:

- Số vectors.
- Dimensions và vector type.
- Kích thước index.
- Số node và RAM.
- Query concurrency.
- Ingest/merge workload.
- Tenant/routing pattern.

Đo recall và latency trên topology gần production. Kết quả của một shard không thể luôn suy ra kết quả nhiều shard.

### 13.4. Ingest và refresh

HNSW graph construction làm tăng chi phí index vector. Với batch ingest:

- Dùng Bulk API.
- Đặt refresh interval phù hợp với yêu cầu freshness.
- Giới hạn concurrency theo CPU và memory.
- Theo dõi merge backlog.
- Không index cùng embedding nhiều lần nếu không cần.
- Lưu model version và document version để kiểm soát re-embedding.

### 13.5. Reindex khi thay embedding model

Nếu đổi model hoặc dimensions, thường cần tạo field/index mới hoặc index mới với mapping đúng. Một migration có thể gồm:

1. Tạo index version mới.
2. Recompute embeddings bằng model mới.
3. Bulk index vectors và metadata.
4. Đánh giá recall/relevance.
5. So sánh latency/capacity.
6. Chuyển alias khi dữ liệu đã sẵn sàng.
7. Giữ khả năng rollback theo quy trình vận hành.

Không cập nhật một phần document sang embedding model mới trong khi phần còn lại vẫn ở model cũ nếu chúng cùng được so sánh trong một không gian vector.

## 14. REST lab: so sánh HNSW và exact search

Lab dùng một bộ vector giả 3 chiều và hai index riêng. Mục tiêu là hiểu API và cách so sánh, không phải kiểm chứng chất lượng một embedding model ngôn ngữ.

### 14.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export ANN_INDEX="lab_vector_ann_004"
export EXACT_INDEX="lab_vector_exact_004"
~~~

Không commit API key hoặc đưa secret vào URL/log. Nếu index cùng tên đã tồn tại, chọn tên lab khác; không xóa index không rõ quyền sở hữu.

### 14.2. Tạo index HNSW

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$ANN_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "embedding": {
          "type": "dense_vector",
          "dims": 3,
          "similarity": "cosine",
          "index": true,
          "index_options": {
            "type": "hnsw",
            "m": 16,
            "ef_construction": 100
          }
        }
      }
    }
  }'
~~~

### 14.3. Tạo index exact-only

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$EXACT_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "embedding": {
          "type": "dense_vector",
          "dims": 3,
          "index": false
        }
      }
    }
  }'
~~~

Index exact-only không xây HNSW. Similarity mặc định của float dense_vector không index là cosine trong phiên bản hiện hành; nếu phiên bản hỗ trợ dense_vector query với similarity_function, có thể khai báo rõ trong request.

### 14.4. Index cùng corpus vào HNSW index

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$ANN_INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
NDJSON
~~~

### 14.5. Index cùng corpus vào exact-only index

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
NDJSON
~~~

Nếu cả hai bulk responses không có lỗi, mỗi index có 6 document với cùng vector values.

### 14.6. Chạy approximate HNSW

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$ANN_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "knn": {
      "field": "embedding",
      "query_vector": [1.0, 0.0, 0.0],
      "k": 3,
      "num_candidates": 6
    },
    "_source": ["product_id", "title", "category"]
  }'
~~~

Quan sát hits, _score, took và sort order. Với corpus nhỏ, Elasticsearch có thể dùng flat search dưới ngưỡng segment nhất định; điều này không làm thay đổi semantics approximate kNN API nhưng có thể khiến fixture nhỏ trả kết quả trùng exact.

### 14.7. Chạy exact bằng dense_vector query

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "query": {
      "dense_vector": {
        "field": "embedding",
        "query_vector": [1.0, 0.0, 0.0],
        "similarity_function": "cosine"
      }
    },
    "_source": ["product_id", "title", "category"]
  }'
~~~

Nếu Elasticsearch version đang chạy chưa hỗ trợ dense_vector query, dùng script_score trong bước kế tiếp. Exact query dự kiến xếp p-001, p-002 và p-003 đầu tiên theo cosine similarity của fixture.

### 14.8. Exact search có filter

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "query": {
      "bool": {
        "must": {
          "dense_vector": {
            "field": "embedding",
            "query_vector": [1.0, 0.0, 0.0],
            "similarity_function": "cosine"
          }
        },
        "filter": {
          "term": {
            "category": "audio"
          }
        }
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

Chỉ document audio được score. Kỳ vọng p-001, p-002, p-003 nằm đầu; p-005 và p-006 không thuộc phạm vi filter.

### 14.9. Exact search bằng script_score

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "filter": [
              { "term": { "category": "audio" } }
            ]
          }
        },
        "script": {
          "source": "cosineSimilarity(params.queryVector, '\''embedding'\'') + 1.0",
          "params": {
            "queryVector": [1.0, 0.0, 0.0]
          }
        }
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

Script score dùng cosine similarity trên các document audio. Score của script khác transformation tích hợp của dense_vector query; so sánh thứ tự xếp hạng, không yêu cầu numeric score giống nhau.

### 14.10. Approximate với pre-filter

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$ANN_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "knn": {
      "field": "embedding",
      "query_vector": [1.0, 0.0, 0.0],
      "k": 3,
      "num_candidates": 6,
      "filter": {
        "term": {
          "category": "audio"
        }
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

Filter ở trong knn clause. Elasticsearch tìm neighbor trong tập audio, thay vì lấy top candidates từ toàn index rồi mới loại sports.

### 14.11. Thử thay đổi num_candidates

Chạy lại ANN query với các mức num_candidates hợp lệ, ví dụ 3, 4 và 6 trong fixture; với corpus thật, dùng mức lớn hơn theo quy mô và k. Ghi lại:

- IDs trả về.
- Recall@k so với exact.
- took.
- p95/p99 qua nhiều lần chạy.
- CPU và memory nếu có metrics.

Corpus sáu document quá nhỏ để thể hiện lợi thế HNSW. Dùng dữ liệu lớn hơn khi benchmark thực tế.

### 14.12. Dọn index lab

Chỉ xóa khi xác nhận hai index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$ANN_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$EXACT_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Các lệnh này xóa toàn bộ hai index lab. Không chạy trên index nghiệp vụ hoặc index dùng chung.

## 15. Tích hợp Java và Spring Data Elasticsearch

### 15.1. Giữ embedding contract trong ứng dụng

DTO có thể biểu diễn document:

~~~java
public record ProductDocument(
    String productId,
    String title,
    String category,
    List<Float> embedding,
    String embeddingModel,
    String embeddingVersion
) {}
~~~

Query service nên nhận query vector đã được tạo bằng embedding model đúng phiên bản:

~~~java
public record VectorSearchRequest(
    List<Float> queryVector,
    int k,
    int numCandidates,
    String category
) {}
~~~

Cần validate dimensions, metric assumptions và authorization trước khi gửi request.

### 15.2. Approximate kNN bằng Elasticsearch Java API Client

Pseudocode minh họa:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products-vector")
    .size(10)
    .knn(k -> k
        .field("embedding")
        .queryVector(queryVector)
        .k(10)
        .numCandidates(100)
        .filter(f -> f.term(t -> t
            .field("category")
            .value("audio")
        ))
    )
);
~~~

Builder syntax có thể khác theo version Java API Client. Hãy kiểm tra generated client version đang dùng và request JSON thực tế.

### 15.3. Exact search bằng script_score

Pseudocode:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products-exact")
    .size(10)
    .query(q -> q.scriptScore(ss -> ss
        .query(inner -> inner.bool(b -> b
            .filter(f -> f.term(t -> t
                .field("category")
                .value("audio")
            ))
        ))
        .script(script -> script
            .source("cosineSimilarity(params.queryVector, 'embedding') + 1.0")
            .params("queryVector", JsonData.of(queryVector))
        )
    ))
);
~~~

Exact scoring có chi phí theo số document sau filter. Không gọi script_score trên match_all của corpus lớn nếu endpoint cần latency thấp.

### 15.4. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp repository, query abstraction và SearchHits. Vector search hỗ trợ cụ thể phụ thuộc version Spring Data và Elasticsearch client được sử dụng.

Khi abstraction không biểu diễn đầy đủ knn options, filter hoặc vector query, có thể dùng Elasticsearch Java API Client trong repository adapter.

Kiểm tra:

- Mapping dense_vector và dimensions.
- Embedding model/version.
- Similarity metric.
- k và num_candidates.
- Filter nằm trong knn hay ngoài knn.
- Sort/score và source fields.
- Query timeout và shard failures.
- Exact search scope có filter trước scoring hay không.
- Response parsing và metrics.

Không giả định Pageable tự động trở thành vector candidate pagination. kNN top-k retrieval và from/size pagination là hai khái niệm khác nhau.

### 15.5. Xử lý lỗi và validation

Ứng dụng cần xử lý:

- Vector sai dimensions.
- Query vector null hoặc zero khi dùng cosine.
- Mapping mismatch giữa index.
- Vector model/version mismatch.
- Request timeout hoặc shard failure.
- Circuit breaker/resource pressure.
- Candidate count không hợp lệ.
- Không đủ document sau filter.

Không trả danh sách rỗng cho mọi exception. Phân biệt “không có neighbor phù hợp” với “search request thất bại”.

## 16. Hiệu năng, tuning và monitoring

### 16.1. Tuning theo thứ tự

Một quy trình tuning thực tế:

1. Xác nhận embedding model và similarity metric đúng.
2. Kiểm tra dimensions và dữ liệu vector.
3. Chạy exact baseline trên tập đánh giá đủ nhỏ.
4. Chạy HNSW với k và num_candidates ban đầu.
5. Tăng num_candidates để đạt recall mục tiêu.
6. Đánh giá filter selectivity và pre-filter.
7. Đo page cache, shard/segment và concurrency.
8. Chỉ sau đó mới thay m, ef_construction hoặc quantization.
9. Reindex/benchmark nếu thay đổi cấu trúc graph.
10. Kiểm tra lại latency và recall trên workload đại diện.

### 16.2. Metrics cần theo dõi

| Metric | Vì sao cần |
|---|---|
| Recall@k | Tỷ lệ neighbor chuẩn được tìm thấy |
| NDCG@k hoặc ranking metric | Chất lượng thứ tự kết quả |
| Search latency p50/p95/p99 | Trải nghiệm người dùng |
| num_candidates | Candidate exploration budget |
| k và số hits thực trả | Kết quả có đủ số lượng không |
| Filter selectivity | Tỷ lệ document còn lại sau filter |
| CPU usage | Chi phí vector scoring/traversal |
| Page cache hit / disk I/O | HNSW data có được phục vụ từ cache không |
| JVM heap / GC | Áp lực memory trong node |
| Segment count | Số graph cần khám phá |
| Shard fan-out | Số shard tham gia và merge cost |
| Indexing/merge latency | Chi phí xây graph và duy trì segment |
| Vector index size | Capacity planning |

### 16.3. Profile và exact comparison

Profile API có thể giúp phân tích query execution nhưng có overhead. Dùng nó trong chẩn đoán có kiểm soát, không dùng profile latency làm con số benchmark production.

Exact comparison phải dùng cùng:

- Query vector.
- Similarity.
- Filter.
- Index snapshot.
- k.
- Document set.

Nếu khác bất kỳ điều kiện nào, recall calculation không còn là so sánh công bằng.

### 16.4. Tác động filter

Filter rất chọn lọc có thể làm HNSW phải khám phá graph nhiều hơn để thu thập đủ candidate thỏa điều kiện. Elasticsearch có thể chuyển sang brute force trên segment khi số document thỏa filter nhỏ hơn ngân sách candidate hoặc khi graph traversal đã đi qua nhiều node hơn số document phù hợp.

Vì vậy, không suy luận rằng filter càng chặt thì approximate kNN luôn càng nhanh. Đo các mức selectivity khác nhau.

### 16.5. Concurrency và backpressure

Vector search có thể tiêu tốn CPU, page cache và network. Khi nhiều request đồng thời:

- Giới hạn concurrent vector queries.
- Đặt timeout.
- Rate limit theo tenant/user.
- Theo dõi search queue và rejected requests.
- Tách workload interactive khỏi batch evaluation/export.
- Giảm num_candidates khi SLO cho phép.
- Dùng backpressure thay vì retry liên tục.

### 16.6. Không tuning chỉ bằng một query

Tập query benchmark cần phản ánh:

- Prefix hoặc câu hỏi ngắn/dài.
- Query phổ biến/hiếm.
- Category/tenant filter khác nhau.
- Query vectors có phân bố đa dạng.
- Trường hợp corpus thay đổi sau ingest.
- Cold cache và warm cache.
- Concurrent load.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Query vector bị reject | Sai dimensions hoặc vector không hợp lệ | Validate model output và mapping |
| Không tìm thấy vector field | Mapping chưa đúng dense_vector | Kiểm tra mapping và field path |
| Similarity ranking không hợp lý | Metric không khớp model hoặc vector normalization | Xác nhận model contract và metric |
| Dot product score sai | Float vectors không unit length | Normalize cả document và query vectors |
| Cosine query lỗi | Vector zero | Loại/kiểm tra zero vectors |
| HNSW recall thấp | num_candidates quá nhỏ hoặc graph chưa tốt | Tăng candidate và đánh giá m/ef_construction |
| HNSW latency cao | Candidate budget cao, nhiều segment/shard hoặc page cache thiếu | Đo candidate, segment, page cache và fan-out |
| Filter trả ít hơn k | Filter được áp dụng sau kNN | Đưa filter vào knn clause nếu cần pre-filter |
| Filtered HNSW chậm hơn dự kiến | Filter chọn lọc làm graph traversal khó hơn | Benchmark selectivity, kiểm tra fallback |
| Exact search chậm | Quét quá nhiều vector | Giảm tập bằng filter hoặc dùng HNSW |
| script_score làm CPU tăng | Script chạy trên nhiều document | Filter trước scoring, cân nhắc exact dense_vector query |
| Approximate khác exact | HNSW là approximate | Đo recall@k, tăng num_candidates |
| Rescore không khôi phục neighbor bị thiếu | Candidate không được retrieval ở bước đầu | Tăng candidate/recall trước rescoring |
| Indexing vector chậm | Graph construction và merge tốn CPU | Điều chỉnh bulk, refresh và ingest concurrency |
| Heap/page cache pressure | Vector graph/data lớn | Capacity planning, quantization và node sizing |
| Kết quả khác giữa model versions | Trộn embedding spaces | Re-embed/reindex nhất quán |
| Java query gửi sai filter | Builder đặt filter ngoài knn | Kiểm tra JSON request thực tế |
| Benchmark không lặp lại | Snapshot/query/model khác nhau | Cố định corpus và query set |

### 17.1. Trình tự chẩn đoán

1. Đọc mapping dense_vector và dimensions.
2. Xác nhận model/version và vector normalization.
3. Xác nhận similarity metric.
4. Kiểm tra index=true/false và index_options.
5. Chạy exact baseline với filter tương ứng.
6. Chạy HNSW và so recall@k.
7. Tăng num_candidates từng bước.
8. Kiểm tra pre-filter/post-filter placement.
9. Đọc node heap, page cache, disk I/O và segment count.
10. Phân tích shard fan-out và concurrent requests.
11. Chỉ thay HNSW build parameters sau khi có benchmark.
12. Kiểm tra lại toàn bộ query contract trong Java/Spring.

## 18. Bài tập tự kiểm tra

1. Embedding là gì và vì sao query/document vectors phải cùng không gian model?
2. Phân biệt similarity và distance.
3. Exact kNN và approximate kNN khác nhau ở bước nào?
4. HNSW dùng graph nhiều tầng để giảm số vector phải so sánh như thế nào?
5. m và ef_construction ảnh hưởng tới quá trình xây graph ra sao?
6. num_candidates tác động tới recall và latency như thế nào?
7. Vì sao Elasticsearch khám phá graph theo segment rồi hợp nhất kết quả shard?
8. Khi nào nên dùng cosine và khi nào dùng dot_product?
9. Vì sao dot_product với float yêu cầu vector unit length?
10. Vì sao cosine không chấp nhận zero vector?
11. dense_vector index=false phù hợp với use case nào?
12. Khi nào exact search bằng script_score trở nên quá đắt?
13. Filter trong knn clause khác filter sibling trong bool như thế nào?
14. Vì sao filter rất chọn lọc có thể làm HNSW search chậm hơn?
15. Recall@k được tính như thế nào?
16. Vì sao cần exact baseline để tuning approximate search?
17. Quantization tiết kiệm memory và đánh đổi điều gì?
18. Rescore_vector có khôi phục được neighbor không xuất hiện trong candidate set không?
19. Vì sao page cache và segment count quan trọng với HNSW?
20. Thiết kế migration khi đổi embedding model hoặc dimensions.
21. Đề xuất benchmark num_candidates với nhiều query và filter selectivity.
22. Khi nào chọn HNSW, exact dense_vector query hoặc script_score?

## 19. Checklist trước khi đưa vector search vào production

- [ ] Embedding model và version được ghi nhận.
- [ ] Document và query vectors dùng cùng model/preprocessing.
- [ ] Dimensions khớp mapping.
- [ ] Không index NaN, Infinity hoặc zero vector khi dùng cosine.
- [ ] Similarity metric phù hợp model.
- [ ] Dot product float vectors được normalize unit length.
- [ ] dense_vector mapping và index_options phù hợp phiên bản.
- [ ] HNSW m và ef_construction được chọn sau benchmark.
- [ ] k và num_candidates nằm trong giới hạn hợp lệ.
- [ ] Recall@k được đo bằng exact baseline.
- [ ] Latency p50/p95/p99 đạt SLO.
- [ ] Filter được đặt trong knn clause khi cần pre-filter.
- [ ] Tenant/authorization filters do backend kiểm soát.
- [ ] Exact search chỉ chạy trên tập phù hợp và có filter.
- [ ] script_score không quét corpus lớn ngoài dự kiến.
- [ ] Quantization được đánh giá recall và memory.
- [ ] Rescoring chỉ dùng cho quantized vectors khi phù hợp.
- [ ] Page cache, RAM, disk I/O và segment count được theo dõi.
- [ ] Shard count và fan-out được benchmark.
- [ ] Ingest/refresh/merge không làm search SLO suy giảm.
- [ ] Java/Spring request JSON được kiểm tra.
- [ ] Có xử lý timeout, shard failures và resource errors.
- [ ] Có kế hoạch re-embed/reindex khi đổi model.
- [ ] Có regression set cho recall và ranking quality.

## 20. Tài liệu tham khảo chính thức

- [Elasticsearch — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): dense_vector mapping, similarity, index_options, HNSW và quantization.
- [Elasticsearch — Approximate kNN search](https://www.elastic.co/docs/solutions/search/vector/knn/approximate-knn): HNSW, Search API, indexing và approximate retrieval.
- [Elasticsearch — Exact kNN search](https://www.elastic.co/docs/solutions/search/vector/knn/exact-knn): dense_vector query và script_score.
- [Elasticsearch — Optimize approximate kNN performance and accuracy](https://www.elastic.co/docs/solutions/search/vector/knn/optimize-performance-accuracy): num_candidates, recall, quantization, oversampling và rescoring.
- [Elasticsearch — Filter approximate kNN results](https://www.elastic.co/docs/solutions/search/vector/knn/filtered-knn-search): pre-filter, post-filter và filtered HNSW behavior.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): knn option, query, filters và response.
- [Elasticsearch — kNN search API v8](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-knn-search): API cũ và ghi chú thay thế bằng Search API knn option.

**Ghi nhớ:** HNSW tìm gần đúng bằng cách khám phá graph và candidate set; exact search tính similarity trên mọi document trong tập lọc. num_candidates là núm tuning chính cho HNSW query-time, còn m và ef_construction ảnh hưởng graph build. Dùng exact search làm baseline, đo recall@k và latency trên query/filter đại diện, giữ embedding model nhất quán và kiểm soát page cache, shard cùng segment trong production.
