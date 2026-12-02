# K, num_candidates, bộ lọc và đánh đổi recall với độ trễ

**Chương:** Vector và ngữ nghĩa  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Hiểu vai trò của k và num_candidates trong approximate k-nearest neighbors (ANN); điều chỉnh độ rộng tìm kiếm HNSW; dùng pre-filter và post-filter đúng semantics; đo recall so với exact nearest neighbors; đánh đổi chất lượng, latency, CPU, memory và số shard; thực hành REST API và tích hợp Java/Spring Data Elasticsearch.

## 1. Bài toán: tìm vector gần nhất trong tập dữ liệu lớn

Một nền tảng tri thức tạo embedding cho mỗi tài liệu. Khi người dùng đặt câu hỏi, ứng dụng tạo query embedding rồi tìm những tài liệu có vector gần nhất. Với vài nghìn tài liệu, tìm kiếm tuần tự có thể chấp nhận được. Với hàng triệu hoặc hàng trăm triệu vector, tính khoảng cách với mọi document cho mỗi request có thể quá tốn kém.

Elasticsearch hỗ trợ approximate k-nearest neighbors (ANN) trên dense_vector được index. Cách tiếp cận ANN thường dùng đồ thị HNSW để khám phá một phần không gian vector thay vì tính chính xác mọi khoảng cách trong toàn bộ tập dữ liệu.

Hai tham số cần hiểu rõ:

- **k:** số láng giềng gần nhất mà truy vấn muốn nhận về.
- **num_candidates:** số candidate mà mỗi shard xem xét trong quá trình tìm kiếm gần đúng trước khi kết quả được hợp nhất.

Hai tham số có liên quan nhưng không cùng ý nghĩa. k định nghĩa kích thước danh sách kết quả mong muốn; num_candidates điều chỉnh độ rộng tìm kiếm trên từng shard và ảnh hưởng trực tiếp đến khả năng tìm được các láng giềng thực sự gần nhất.

Một hệ thống tìm kiếm thực tế còn phải lọc theo tenant, trạng thái, ngôn ngữ, quyền truy cập hoặc loại tài liệu. Nếu đặt filter sai vị trí, kết quả có thể ít hơn k dù trong index vẫn có đủ tài liệu thỏa điều kiện. Nếu tăng num_candidates quá cao, recall có thể tăng nhưng latency và chi phí tài nguyên cũng tăng.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt k, size và num_candidates.
- Giải thích cách ANN/HNSW tìm candidate trên từng shard.
- Chọn num_candidates ban đầu và tuning theo dữ liệu thực tế.
- Phân biệt pre-filter và post-filter trong kNN search.
- Giải thích vì sao post-filter có thể trả ít hơn k kết quả.
- Thiết kế vector filter theo tenant, status và metadata.
- Đo Recall@k của ANN so với exact nearest neighbors.
- Đo p50/p95/p99 latency, throughput và tài nguyên.
- Nhận biết tác động của shard count, filter selectivity và embedding model.
- Tích hợp kNN request và kết quả vào Java/Spring Data Elasticsearch.

## 2. k, size và num_candidates giải quyết ba việc khác nhau

### 2.1. k: số láng giềng muốn lấy

k xác định số nearest neighbors mà phần tìm kiếm vector cần tìm. Ví dụ k = 10 nghĩa là hệ thống cần danh sách tối đa 10 document gần query vector nhất trong tập document đủ điều kiện.

Nếu có ít hơn k document thỏa filter, kết quả thực tế có thể ít hơn k.

### 2.2. size: số search hits trả trong response

size là giới hạn số hit của Search API response. Với một truy vấn vector độc lập, nên đặt size bằng k hoặc nhỏ hơn k để response phù hợp nhu cầu giao diện.

Nếu size nhỏ hơn k, ứng dụng chỉ nhận số hit theo size. Nếu size lớn hơn k, điều đó không tự làm kNN tìm thêm láng giềng vector ngoài số lượng k đã yêu cầu. Trong truy vấn hybrid có cả lexical query và kNN, cách hợp nhất kết quả có thể khiến quan hệ giữa size và k phức tạp hơn; cần kiểm thử đúng cấu trúc request.

### 2.3. num_candidates: độ rộng tìm kiếm ANN trên mỗi shard

num_candidates là số candidate nearest-neighbor mà mỗi shard xem xét trong quá trình ANN. Elasticsearch sau đó hợp nhất các candidate từ các shard và chọn kết quả cuối theo k.

Ví dụ với 4 shard:

- k = 10: ứng dụng muốn tối đa 10 kết quả cuối.
- num_candidates = 100: mỗi shard tìm tối đa khoảng 100 candidate để tham gia bước hợp nhất.
- Coordinator nhận candidate từ các shard và chọn danh sách gần nhất theo yêu cầu.

num_candidates là tham số **per shard**, không phải tổng số candidate toàn cluster. Vì vậy tăng số shard có thể làm tăng tổng lượng candidate được xem xét và chi phí merge, dù num_candidates không đổi.

Giá trị num_candidates phải đủ lớn so với k; cấu hình thông dụng là num_candidates lớn hơn k. Elasticsearch giới hạn num_candidates tối đa 10.000 cho mỗi shard. Hãy kiểm tra giới hạn và mặc định của phiên bản cluster đang chạy.

### 2.4. Ví dụ minh họa

~~~text
Query vector
    |
    v
+----------------------+  +----------------------+  +----------------------+
| Shard 1               |  | Shard 2               |  | Shard 3               |
| ANN search            |  | ANN search            |  | ANN search            |
| num_candidates = 100  |  | num_candidates = 100  |  | num_candidates = 100  |
|       |               |  |       |               |  |       |               |
| 100 candidates        |  | 100 candidates        |  | 100 candidates        |
+----------+-----------+  +----------+-----------+  +----------+-----------+
           \                       |                          /
            \                      |                         /
             +---------------------v------------------------+
             | Coordinator merges shard candidates          |
             | Select top k = 10                            |
             +---------------------+------------------------+
                                   |
                                   v
                         Up to 10 final hits
~~~

Sơ đồ cho thấy num_candidates điều khiển lượng candidate được xem xét ở mỗi shard; k điều khiển số kết quả vector cuối cùng được chọn.

### 2.5. Bảng phân biệt

| Tham số | Phạm vi | Ý nghĩa | Tác động chính |
|---|---|---|---|
| k | Kết quả vector cuối | Số láng giềng cần lấy | Kích thước danh sách và công việc chọn kết quả |
| size | Search response | Số hit tối đa trả về | Payload và số hit ứng dụng nhận |
| num_candidates | Mỗi shard | Độ rộng ANN candidate search | Recall, latency và CPU |
| from | Search response | Offset của hits | Không phải cách phân trang sâu phù hợp cho ANN |
| search_after | Search response | Tiếp tục từ sort values | Cần sort/pagination semantics phù hợp; không thay num_candidates |

## 3. ANN và HNSW: vì sao num_candidates ảnh hưởng recall?

### 3.1. Exact nearest neighbors

Exact search tính similarity/distance giữa query vector và tất cả vector trong tập document đủ điều kiện, sau đó sắp xếp chính xác để lấy top k.

Nếu có N vector và mỗi vector có D chiều, chi phí tính toán cơ bản tăng theo N × D cho mỗi query, chưa kể chi phí truy cập dữ liệu và sort. Exact search có thể phù hợp với tập dữ liệu nhỏ hoặc tập candidate đã được lọc rất hẹp, nhưng khó mở rộng khi N lớn.

### 3.2. Approximate nearest neighbors

ANN tìm một tập candidate có khả năng gần query vector mà không phải so sánh chính xác mọi vector. Kết quả thường nhanh hơn trên dữ liệu lớn nhưng có thể bỏ sót một số láng giềng thật sự gần nhất.

Vì vậy ANN có hai khía cạnh cần đo:

- **Recall:** trong số top k láng giềng đúng theo exact search, ANN tìm lại được bao nhiêu?
- **Latency:** mất bao lâu để tạo kết quả ANN?

### 3.3. HNSW ở mức khái niệm

HNSW (Hierarchical Navigable Small World) tổ chức vector thành một đồ thị nhiều tầng. Tìm kiếm bắt đầu ở tầng thưa, đi qua các node có vẻ gần query vector rồi tiếp tục khám phá vùng lân cận ở tầng thấp hơn.

~~~mermaid
flowchart TD
    Q["Query vector"] --> H["Tầng đồ thị cao: tìm vùng gần"]
    H --> M["Tầng trung gian: mở rộng lân cận"]
    M --> L["Tầng thấp: đánh giá candidate"]
    L --> R["Chọn top k kết quả"]
~~~

num_candidates kiểm soát độ rộng tìm kiếm candidate trong quá trình này. Khi tăng num_candidates, thuật toán có cơ hội khám phá thêm các vùng của đồ thị và tìm lại nhiều nearest neighbors đúng hơn. Đổi lại, nó phải làm thêm công việc.

### 3.4. num_candidates không phải tham số tạo embedding

Embedding model quyết định vector biểu diễn nội dung. num_candidates chỉ ảnh hưởng cách Elasticsearch tìm kiếm trong những vector đã index.

Không thể sửa embedding chất lượng thấp bằng cách tăng num_candidates vô hạn. Nếu hai tài liệu không liên quan có vector quá gần nhau do model hoặc preprocessing, ANN có thể tìm chính xác các vector gần nhất nhưng kết quả vẫn không hữu ích về mặt ngữ nghĩa.

Cần tách hai loại chất lượng:

- **ANN recall:** ANN có tìm gần đúng những láng giềng vector gần nhất so với exact vector search không?
- **Semantic relevance:** những tài liệu được tìm thấy có thực sự đáp ứng nhu cầu người dùng không?

ANN recall cao không tự động chứng minh semantic relevance cao.

## 4. Mapping và dữ liệu vector

Để dùng kNN ANN, field dense_vector cần được cấu hình index phù hợp.

### 4.1. Mapping dense_vector

Ví dụ lab dùng vector 3 chiều để dễ đọc:

~~~http
PUT /knowledge-vector-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "doc_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "language": {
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
~~~

Giải thích:

- dims phải khớp số chiều của embedding model.
- index true cho phép dùng approximate kNN search trên vector field.
- similarity xác định cách so sánh vector.
- tenant_id, status và language là metadata để filter.

Trong production, dims thường lớn hơn nhiều, ví dụ hàng trăm hoặc hàng nghìn chiều tùy model. Không copy dims 3 của lab vào index thật.

### 4.2. Vector query phải cùng không gian embedding

Query vector phải được tạo từ cùng embedding model/version và cùng quy trình preprocessing với document vectors trong index.

Không trộn:
- Vector từ hai model có số chiều khác nhau.
- Vector cùng số chiều nhưng được huấn luyện trong không gian embedding khác nhau.
- Vector đã normalize với vector chưa normalize khi similarity yêu cầu chuẩn hóa.
- Vector sinh từ các phiên bản model khác nhau mà không có chiến lược migration.

Nếu nâng cấp embedding model, hãy lưu model version và thiết kế re-embedding/reindex. Cùng số chiều không có nghĩa hai vector có thể so sánh ngữ nghĩa trực tiếp.

### 4.3. Chọn similarity

Các lựa chọn similarity thường gặp cho dense_vector gồm cosine, dot_product, l2_norm và max_inner_product; hỗ trợ cụ thể phụ thuộc kiểu vector và phiên bản Elasticsearch.

| Similarity | Ý nghĩa tổng quát | Lưu ý |
|---|---|---|
| cosine | Góc giữa hai vector | Không phụ thuộc trực tiếp độ lớn vector; vector zero không hợp lệ |
| dot_product | Tích vô hướng | Có yêu cầu về normalization tùy element type |
| l2_norm | Khoảng cách Euclidean | Vector gần hơn có khoảng cách nhỏ hơn |
| max_inner_product | Tối đa hóa inner product | Cách chuyển similarity thành score phụ thuộc dấu và độ lớn |

Chọn similarity tương ứng với embedding model và cách model được huấn luyện. Không đổi similarity ở query tùy ý so với mapping; chúng phải tương thích.

## 5. Ví dụ kNN search cơ bản

Dữ liệu lab có các vector giả lập theo ba nhóm hướng. Các con số chỉ dùng minh họa kỹ thuật, không đại diện embedding model thật.

### 5.1. Nạp dữ liệu

~~~http
POST /knowledge-vector-lab/_bulk
{"index":{"_id":"doc-101"}}
{"doc_id":"doc-101","title":"Elasticsearch vector search basics","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.90,0.10,0.10]}
{"index":{"_id":"doc-102"}}
{"doc_id":"doc-102","title":"Approximate nearest neighbor search","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.82,0.18,0.12]}
{"index":{"_id":"doc-103"}}
{"doc_id":"doc-103","title":"Database indexing and storage","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.10,0.90,0.10]}
{"index":{"_id":"doc-104"}}
{"doc_id":"doc-104","title":"SQL query optimization","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.12,0.82,0.16]}
{"index":{"_id":"doc-105"}}
{"doc_id":"doc-105","title":"Neural network image embeddings","tenant_id":"tenant-b","status":"published","language":"en","embedding":[0.20,0.12,0.90]}
{"index":{"_id":"doc-106"}}
{"doc_id":"doc-106","title":"Draft vector search notes","tenant_id":"tenant-a","status":"draft","language":"en","embedding":[0.88,0.12,0.12]}
{"index":{"_id":"doc-107"}}
{"doc_id":"doc-107","title":"Tìm kiếm vector trong Elasticsearch","tenant_id":"tenant-a","status":"published","language":"vi","embedding":[0.86,0.14,0.11]}
{"index":{"_id":"doc-108"}}
{"doc_id":"doc-108","title":"Hybrid retrieval and ranking","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.78,0.20,0.15]}
~~~

Kiểm tra Bulk response rồi refresh:

~~~http
POST /knowledge-vector-lab/_refresh
GET /knowledge-vector-lab/_count
~~~

Kỳ vọng tám document nếu mọi item Bulk thành công.

### 5.2. Chạy kNN với k và num_candidates

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status",
    "language"
  ]
}
~~~

Đây là top-level kNN search trong Search API:

- query_vector là embedding của câu hỏi.
- k yêu cầu tối đa ba nearest neighbors.
- num_candidates đặt độ rộng candidate search trên mỗi shard.
- size giới hạn số hit được trả về.
- _source chỉ trả metadata cần cho ứng dụng.

Tập lab rất nhỏ, vì vậy request chủ yếu dùng để kiểm tra cú pháp và kết quả. Không dùng latency hoặc recall trên tám document để chọn tham số production.

### 5.3. Thử thay đổi k

Giữ nguyên query vector và num_candidates, thử:

- k = 1, size = 1.
- k = 3, size = 3.
- k = 5, size = 5.

Quan sát số hit, payload và các document được trả về. Khi tăng k, ứng dụng nhận nhiều kết quả hơn; nếu num_candidates không tăng tương ứng, candidate pool có thể không đủ rộng để giữ recall tốt.

### 5.4. Thử thay đổi num_candidates

Giữ k = 3 và thử num_candidates = 3, 5, 10, 20 nếu dataset đủ lớn. Với yêu cầu kNN, num_candidates phải ít nhất bằng k.

Trên dữ liệu lớn, hãy đo:
- Candidate có thay đổi không?
- Recall@3 so với exact top 3 có tăng không?
- p50/p95/p99 latency tăng bao nhiêu?
- CPU và heap thay đổi thế nào?

Không có một num_candidates tối ưu cho mọi index. Kết quả phụ thuộc số vector, phân bố vector, số shard, filter selectivity, hardware và query workload.

## 6. Pre-filter và post-filter: vị trí filter làm thay đổi kết quả

Filter là một trong những yếu tố quan trọng nhất khi triển khai vector search. Ví dụ hệ thống chỉ được trả tài liệu của tenant-a, hoặc chỉ trả tài liệu published.

### 6.1. Pre-filter bên trong kNN

Filter khai báo trong knn được áp dụng trong quá trình tìm kiếm vector:

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10,
    "filter": {
      "bool": {
        "filter": [
          {
            "term": {
              "tenant_id": "tenant-a"
            }
          },
          {
            "term": {
              "status": "published"
            }
          }
        ]
      }
    }
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status"
  ]
}
~~~

Đây là pre-filter:

- Điều kiện tenant và status được áp dụng như một phần của vector search.
- ANN tìm nearest neighbors trong tập document hợp lệ.
- Nếu có đủ document thỏa filter, mục tiêu là trả về k kết quả.
- Nếu số document hợp lệ ít hơn k, response có thể có ít hơn k hit.

Pre-filter phù hợp cho các ràng buộc bắt buộc như tenant isolation, quyền truy cập, trạng thái publish hoặc loại nội dung.

### 6.2. Post-filter sau khi chọn nearest neighbors

Post-filter được áp dụng sau bước tìm nearest neighbors:

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  },
  "post_filter": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status"
  ]
}
~~~

Nếu ba nearest neighbors toàn cục gồm hai document tenant-a và một document tenant-b, post_filter loại document tenant-b sau khi vector search đã chọn top 3. Kết quả chỉ còn hai hit dù trong index có nhiều document tenant-a khác có thể phù hợp.

Post-filter phù hợp khi sản phẩm cố ý muốn lọc danh sách nearest neighbors đã chọn và chấp nhận số hit giảm. Nó không phù hợp khi filter là điều kiện bắt buộc và hệ thống cần tìm đủ k document hợp lệ.

### 6.3. So sánh

| Tiêu chí | Pre-filter: knn.filter | Post-filter: post_filter |
|---|---|---|
| Thời điểm áp dụng | Trong vector search | Sau khi chọn nearest neighbors |
| Tập tìm kiếm | Document thỏa filter | ANN tìm trước trên tập rộng hơn |
| Có thể trả ít hơn k? | Có, nếu không đủ document hợp lệ | Có, do filter loại kết quả sau khi chọn |
| Dùng cho tenant/ACL bắt buộc | Phù hợp | Không nên dùng để thay thế pre-filter |
| Dùng cho UI filter tùy chọn | Tùy semantics | Có thể phù hợp nếu chấp nhận ít kết quả |
| Tác động latency | Filter selectivity có thể làm ANN tốn công hơn | Có thể giảm công việc ANN nhưng có nguy cơ thiếu hit sau lọc |

### 6.4. Vì sao pre-filter có thể tốn thời gian hơn?

Filter giới hạn tập document hợp lệ. Khi filter rất chọn lọc, ANN phải khám phá đồ thị và kiểm tra điều kiện để thu thập đủ candidate hợp lệ. Công việc có thể tăng tùy phân bố vector và mức selectivity.

Không nên kết luận pre-filter luôn nhanh hơn post-filter. Nó đảm bảo semantics phù hợp hơn cho điều kiện bắt buộc, nhưng latency phụ thuộc workload. Hãy đo trên các mức selectivity thực tế.

### 6.5. Filter nhiều điều kiện

Pre-filter có thể kết hợp bool filter:

~~~json
{
  "bool": {
    "filter": [
      {
        "term": {
          "tenant_id": "tenant-a"
        }
      },
      {
        "term": {
          "status": "published"
        }
      },
      {
        "term": {
          "language": "vi"
        }
      },
      {
        "range": {
          "published_at": {
            "gte": "2026-01-01"
          }
        }
      }
    ]
  }
}
~~~

Chỉ dùng các điều kiện có mapping và semantics rõ ràng. Với ACL phức tạp, phải đảm bảo mọi đường truy vấn vector đều áp dụng cùng chính sách bảo mật ở server.

## 7. Query DSL kNN và Search API top-level kNN

Elasticsearch cung cấp cách khai báo kNN trong top-level Search API và dạng knn query trong Query DSL. Cần chọn một cấu trúc rõ ràng và kiểm tra đúng phiên bản cluster.

### 7.1. Top-level knn

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10,
    "filter": {
      "term": {
        "status": "published"
      }
    }
  }
}
~~~

Cách này dễ đọc cho một request vector search độc lập.

### 7.2. knn query trong Query DSL

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "query": {
    "knn": {
      "field": "embedding",
      "query_vector": [0.85, 0.15, 0.10],
      "k": 3,
      "num_candidates": 10,
      "filter": {
        "term": {
          "status": "published"
        }
      }
    }
  }
}
~~~

Cấu trúc này hữu ích khi cần kết hợp kNN query trong Query DSL. Kiểm tra API version và khả năng kết hợp query clauses của cluster trước khi dùng.

### 7.3. Kết hợp lexical và vector retrieval

Một ứng dụng có thể kết hợp:
- Lexical query cho exact terms, tên API, mã sản phẩm.
- Vector search cho ngữ nghĩa và cách diễn đạt khác nhau.
- Filter cho tenant, status và quyền truy cập.

Search API hỗ trợ request có cả query và top-level knn; cách hợp nhất score/hits cần được thiết kế và đánh giá riêng. Không cộng raw BM25 score với vector similarity theo cách tùy ý vì chúng không nhất thiết cùng thang đo.

Có thể dùng reciprocal rank fusion hoặc chiến lược hybrid ranking phù hợp phiên bản Elasticsearch để kết hợp thứ hạng. Khi đánh giá, giữ cố định query set, filters, k, num_candidates và cấu hình fusion để xác định thay đổi đến từ đâu.

## 8. Đo Recall@k: ANN tìm lại được bao nhiêu nearest neighbors đúng?

Không thể tuning num_candidates chỉ bằng cảm giác hoặc chỉ nhìn số hit. Cần một baseline exact để đo recall.

### 8.1. Định nghĩa Recall@k cho ANN

Với mỗi query:

- ExactTopK: tập k document gần nhất theo exact vector scoring trên cùng tập eligible documents.
- AnnTopK: tập document do ANN trả về.

\[
Recall@k = \frac{|ExactTopK \cap AnnTopK|}{|ExactTopK|}
\]

Nếu có đủ k document eligible, mẫu số là k. Nếu filter chỉ còn ít hơn k document, mẫu số là số eligible document thực tế.

Ví dụ:
- Exact top 5: A, B, C, D, E.
- ANN top 5: A, B, D, F, G.
- Giao nhau: A, B, D.
- Recall@5 = 3/5 = 0.6.

Recall@k đo độ gần của ANN so với exact vector ranking. Nó không đo trực tiếp tài liệu có hữu ích cho người dùng hay không.

### 8.2. Exact baseline bằng script_score

Đối với tập dữ liệu nhỏ hoặc tập đã lọc hẹp, có thể tính exact similarity bằng script_score. Ví dụ với cosine similarity:

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "tenant_id": "tenant-a"
              }
            },
            {
              "term": {
                "status": "published"
              }
            }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.85, 0.15, 0.10]
        }
      }
    }
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status"
  ]
}
~~~

Script score tính similarity trên các document thuộc query filter rồi sắp xếp chính xác theo score. Đây là baseline có thể tốn kém vì phải đánh giá vector trên mọi document phù hợp. Không dùng nó bừa bãi trên toàn bộ corpus production lớn.

Đảm bảo exact và ANN sử dụng:
- Cùng query vector.
- Cùng embedding field/model.
- Cùng similarity metric.
- Cùng tenant/status/language filters.
- Cùng tập document và cùng quy tắc xử lý vector thiếu.

Nếu exact dùng tập filter khác ANN, phép so sánh recall không hợp lệ.

### 8.3. Bộ test query có nhãn

Nên tạo query set đại diện:
- Query phổ biến và long-tail.
- Query ngắn và câu hỏi dài.
- Các nhóm ngôn ngữ.
- Nhiều tenant hoặc phân khúc dữ liệu.
- Filter selectivity thấp, trung bình và cao.
- Query vector gần ranh giới giữa các cụm.
- Query có ít hơn k document hợp lệ.

Lưu query vector/model version, filters, exact top-k và ANN top-k để tái lập phép đo.

### 8.4. ANN recall khác semantic relevance

Có hai lớp đánh giá riêng:

| Lớp đánh giá | Câu hỏi | Phương pháp |
|---|---|---|
| ANN recall | ANN có tìm đúng các vector gần nhất so với exact không? | Recall@k đối chiếu exact top-k |
| Semantic relevance | Tài liệu tìm được có đáp ứng câu hỏi người dùng không? | Qrels/human judgments, NDCG, MRR, task success |

Tăng num_candidates thường cải thiện lớp ANN recall, nhưng không chắc cải thiện semantic relevance nếu embedding model hoặc dữ liệu không phù hợp.

## 9. Đánh đổi num_candidates với latency và tài nguyên

### 9.1. Xu hướng chung

Khi tăng num_candidates:
- ANN có thêm cơ hội tìm lại nearest neighbors đúng.
- Recall@k thường tăng hoặc giữ nguyên, nhưng mức tăng có thể giảm dần.
- CPU và thời gian xử lý thường tăng.
- Candidate merge và memory pressure có thể tăng.
- Tail latency có thể tăng rõ hơn khi nhiều query chạy đồng thời.

Đây là xu hướng tổng quát, không phải bảo đảm mọi lần tăng num_candidates đều làm recall tăng. HNSW và phân bố dữ liệu có thể khiến kết quả thay đổi không tuyến tính.

### 9.2. Ví dụ bảng benchmark minh họa

Bảng sau chỉ là dữ liệu giả lập để minh họa cách đọc kết quả, không phải benchmark của Elasticsearch:

| k | num_candidates | Recall@10 | p95 latency |
|---:|---:|---:|---:|
| 10 | 50 | 0.91 | 18 ms |
| 10 | 100 | 0.95 | 23 ms |
| 10 | 200 | 0.97 | 31 ms |
| 10 | 400 | 0.98 | 49 ms |
| 10 | 800 | 0.985 | 78 ms |

Ở ví dụ này, tăng từ 50 lên 100 cải thiện recall 0.04 với chi phí p95 tăng 5 ms. Tăng từ 400 lên 800 chỉ cải thiện 0.005 nhưng p95 tăng 29 ms. Nhóm kỹ thuật có thể chọn điểm cân bằng theo SLO và giá trị nghiệp vụ.

### 9.3. Không chọn chỉ theo latency trung bình

Latency trung bình có thể che giấu tail latency. Hãy đo:
- p50: trải nghiệm request điển hình.
- p95: 5% request chậm nhất.
- p99: tail latency.
- Throughput ở concurrency mục tiêu.
- CPU, heap, GC và memory.
- Queueing và lỗi timeout.

Một cấu hình đạt p50 tốt nhưng p99 vượt SLO khi traffic tăng không phải cấu hình production tốt.

### 9.4. Chọn num_candidates theo SLO

Quy trình thực tế:
1. Chọn k theo số kết quả UI hoặc downstream cần.
2. Đặt num_candidates ban đầu lớn hơn k, ví dụ 5–10 lần k như điểm xuất phát để benchmark, không coi là quy tắc cố định.
3. Chạy query set đại diện và đo recall/latency.
4. Tăng num_candidates theo từng nấc.
5. Dừng khi recall đạt ngưỡng nghiệp vụ hoặc chi phí tăng vượt lợi ích.
6. Lặp lại theo filter selectivity, shard count và concurrency.
7. Kiểm tra regression sau thay đổi mapping, embedding model hoặc shard topology.

## 10. Filter selectivity và cách nó thay đổi bài toán

Selectivity thể hiện tỷ lệ document còn lại sau filter.

Ví dụ index có 10 triệu document:
- Filter tenant-a còn 5 triệu: selectivity 50%.
- Filter language=vi còn 1 triệu: selectivity 10%.
- Filter tenant-a + status=published + category hiếm còn 20.000: selectivity 0.2%.

Filter càng chọn lọc, số vector hợp lệ càng ít. Tuy nhiên ANN phải tìm được các vector gần nhất trong chính tập hợp hợp lệ đó.

### 10.1. Thử nghiệm theo ba mức selectivity

| Nhóm | Filter | Số document hợp lệ | Điều cần đo |
|---|---|---:|---|
| Broad | status=published | 8.000.000 | Recall và latency trên tập rộng |
| Medium | tenant_id=tenant-a | 1.000.000 | Chi phí filter và ANN |
| Selective | tenant + language + category | 15.000 | Khả năng thu đủ k kết quả |

Số liệu chỉ minh họa. Cần lấy phân bố thật từ dữ liệu sản phẩm.

### 10.2. Pre-filter có thể thay đổi chi phí

Với pre-filter, ANN phải đáp ứng điều kiện filter trong quá trình tìm kiếm. Một filter chọn lọc có thể khiến thuật toán phải khám phá thêm để tìm đủ candidate hợp lệ. Tùy mức chọn lọc và cấu trúc index, chi phí có thể khác biệt đáng kể.

Với post-filter, vector search tìm trên tập rộng rồi mới loại kết quả. Cách này có thể nhanh hơn trong một số trường hợp nhưng có nguy cơ trả ít hơn k và không đáp ứng điều kiện nếu filter là ACL/tenant bắt buộc.

### 10.3. Khi tập filter rất nhỏ, cân nhắc exact search

Nếu filter chỉ còn vài trăm hoặc vài nghìn document, exact script_score trên tập đã lọc có thể:
- Đơn giản hơn về semantics.
- Trả chính xác nearest neighbors trong tập đó.
- Có thể nhanh hơn ANN phải đi qua graph lớn rồi áp dụng filter.

Đây không phải quy tắc tuyệt đối. Benchmark exact và ANN trên cùng tập dữ liệu, cùng filter, cùng vector và cùng SLO trước khi chọn.

## 11. Shard count ảnh hưởng đến kNN như thế nào?

num_candidates áp dụng theo từng shard. Khi index có nhiều shard:
- Mỗi shard thực hiện ANN search riêng.
- Mỗi shard tạo candidate list theo num_candidates.
- Coordinator hợp nhất candidate từ các shard và chọn kết quả cuối.
- Tổng candidate cần xử lý và merge có thể tăng theo shard count.

Ví dụ:
- 2 shard × 100 candidates: tối đa khoảng 200 candidate trước bước merge.
- 8 shard × 100 candidates: tối đa khoảng 800 candidate trước bước merge.

Đây là phép tính khái niệm; số candidate thực tế còn phụ thuộc filter, dữ liệu và cơ chế search.

Không tăng shard count chỉ để “tăng recall”. Shard topology còn ảnh hưởng indexing, memory, recovery, merge, routing và nhiều loại query khác.

### 11.1. Benchmark cùng num_candidates trên nhiều shard

Để so sánh công bằng:
- Dùng cùng corpus snapshot.
- Giữ k, num_candidates, query vector và filters giống nhau.
- Thay đổi shard count có kiểm soát.
- Đo recall, p95/p99 latency, CPU, heap và throughput.
- Xem xét phân bố vector giữa các shard.

Nếu reindex sang số shard khác, bảo đảm document và vector không bị thiếu hoặc khác phiên bản.

### 11.2. Data skew

Nếu dữ liệu phân bố không đều giữa shard hoặc tenant tập trung vào một số shard, latency có thể bị chi phối bởi shard chậm nhất. Theo dõi shard-level behavior khi có công cụ profiling phù hợp; không chỉ nhìn tổng latency.

## 12. k và num_candidates trong các tình huống sản phẩm

### 12.1. Semantic search hiển thị 10 tài liệu

- k = 10.
- size = 10.
- num_candidates bắt đầu ở mức lớn hơn k, sau đó benchmark.
- Pre-filter tenant/status trong knn.filter.
- Đo Recall@10 và p95 latency.

### 12.2. RAG lấy 50 chunks làm context

- k = 50 nếu downstream cần tối đa 50 chunks.
- num_candidates phải đủ lớn để ANN không bỏ sót nhiều neighbor hữu ích.
- Có thể cần rerank sau retrieval.
- Không mặc định đưa toàn bộ 50 chunks vào prompt; áp dụng deduplication, context budget và relevance threshold.
- Đo recall ở retrieval stage và answer quality ở end-to-end stage.

### 12.3. Search theo tenant với filter rất chọn lọc

- Bắt buộc pre-filter tenant và ACL.
- Benchmark theo từng dải selectivity.
- So sánh ANN với exact search nếu tập tenant nhỏ.
- Không dùng post_filter để thay thế quyền truy cập.

### 12.4. Hybrid search

- Chọn k và num_candidates cho nhánh vector.
- Đặt lexical query và filter đúng semantics.
- Kết hợp ranking bằng phương pháp có kiểm soát.
- Đánh giá lexical-only, vector-only và hybrid trên cùng qrels.
- Đo cả relevance, recall và latency tổng.

## 13. Exact search và ANN: khi nào dùng từng loại?

| Tiêu chí | Exact vector search | ANN kNN |
|---|---|---|
| Độ chính xác neighbor | Chính xác theo metric đã chọn trên tập xét | Gần đúng |
| Chi phí | Tăng theo số vector cần so sánh | Thường mở rộng tốt hơn trên corpus lớn |
| Latency | Có thể cao khi tập lớn | Thường thấp hơn khi tuning tốt |
| Filter rất chọn lọc | Có thể phù hợp | Cần benchmark pre-filter |
| Ground truth recall | Dùng làm baseline | So sánh với exact |
| Cấu hình chính | Script/metric và tập filter | k, num_candidates, mapping/index options |

Exact script_score hữu ích cho:
- Tập dữ liệu nhỏ.
- Candidate set đã được filter hẹp.
- Offline evaluation và tạo ground truth.
- Debug một số query.

ANN phù hợp cho:
- Corpus lớn.
- Search tương tác cần latency thấp.
- Workload có thể chấp nhận approximation trong ngưỡng recall đã đo.

Không dùng exact script_score trên toàn bộ corpus lớn ở mọi request chỉ vì nó dễ hiểu; chi phí có thể không đáp ứng production SLO.

## 14. Lab: đo ảnh hưởng của k, num_candidates và filter

**Môi trường:** Elasticsearch development/staging có hỗ trợ dense_vector ANN. Lab dùng index nhỏ để kiểm tra request/response. Để đo recall và latency có ý nghĩa, hãy lặp lại trên corpus đủ lớn và workload đại diện.

### Bước 1 — Tạo mapping

Chạy mapping ở mục 4.1 cho index knowledge-vector-lab.

### Bước 2 — Nạp dữ liệu

Chạy bulk ở mục 5.1. Kiểm tra Bulk response không có item lỗi, refresh index và xác nhận document count.

### Bước 3 — Chạy ANN baseline

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  }
}
~~~

Lưu danh sách doc_id, score, latency và request parameters.

### Bước 4 — Chạy ANN với num_candidates lớn hơn

Thử 20, 50 hoặc mức phù hợp với giới hạn API và số lượng dữ liệu. Giữ nguyên k và query vector. So sánh tập kết quả và latency.

### Bước 5 — Thêm pre-filter

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10,
    "filter": {
      "bool": {
        "filter": [
          {
            "term": {
              "tenant_id": "tenant-a"
            }
          },
          {
            "term": {
              "status": "published"
            }
          }
        ]
      }
    }
  }
}
~~~

Xác minh mọi hit thuộc tenant-a và published. Nếu không đủ ba document phù hợp, kết quả có thể ít hơn ba.

### Bước 6 — So sánh post-filter

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  },
  "post_filter": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
~~~

So sánh số hit với pre-filter. Post-filter có thể loại một số nearest neighbors toàn cục sau khi ANN đã chọn top k. Đây là bài thực hành để quan sát semantics, không phải cách áp dụng filter bảo mật trong production.

### Bước 7 — Tạo exact baseline

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "tenant_id": "tenant-a"
              }
            },
            {
              "term": {
                "status": "published"
              }
            }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.85, 0.15, 0.10]
        }
      }
    }
  }
}
~~~

Lưu exact top 3. So sánh với ANN pre-filter dùng đúng hai điều kiện filter và cùng query vector. Tính Recall@3 theo tập document ID.

### Bước 8 — Tính Recall@k

Với mỗi query:
1. Lấy exact top k ID.
2. Lấy ANN top k ID.
3. Đếm số ID xuất hiện ở cả hai tập.
4. Chia cho số exact neighbor được yêu cầu.
5. Tổng hợp theo query và theo nhóm filter.

Không so sánh score tuyệt đối giữa exact script_score và ANN nếu cách score được trả về có offset/transform khác nhau. Đối chiếu document IDs và thứ tự neighbor theo cùng metric.

### Bước 9 — Tạo bảng benchmark

Ghi kết quả cho từng cấu hình:

| Query group | k | num_candidates | Recall@k | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|
| Broad filter | 10 | 100 | ... | ... | ... | ... |
| Broad filter | 10 | 200 | ... | ... | ... | ... |
| Tenant filter | 10 | 100 | ... | ... | ... | ... |
| Selective filter | 10 | 200 | ... | ... | ... | ... |

Các ô dấu ba chấm được điền bằng số đo thực tế. Không sao chép số benchmark minh họa trong bài làm kết quả của cluster.

### Bước 10 — Dọn index lab

~~~http
DELETE /knowledge-vector-lab
~~~

Chỉ xóa index thử nghiệm do bạn tạo trong môi trường phát triển sau khi xác nhận không còn dữ liệu cần giữ.

## 15. Tuning có hệ thống cho production

### 15.1. Xác định SLO trước

Ví dụ nhóm sản phẩm đặt:
- Recall@10 tối thiểu theo nhóm query.
- p95 latency không vượt search SLO.
- p99 latency có giới hạn rõ.
- CPU/heap không gây ảnh hưởng indexing và các workload khác.
- Filter tenant/ACL phải luôn được thực thi.

Các ngưỡng cụ thể phụ thuộc sản phẩm, không dùng một ngưỡng chung cho mọi hệ thống.

### 15.2. Ma trận thử nghiệm

Thay đổi từng yếu tố có kiểm soát:

| Thử nghiệm | Thay đổi | Giữ cố định |
|---|---|---|
| A | num_candidates | k, query set, filters, shards |
| B | k | num_candidates, query set, filters, shards |
| C | filter selectivity | k, num_candidates, query vectors |
| D | shard count | corpus, k, num_candidates, filters |
| E | concurrency | query mix, index, configuration |
| F | embedding version | Query set và protocol đánh giá; tạo baseline mới phù hợp |

Đối với embedding version, exact neighbor ground truth cũng thay đổi theo vector space mới. Không so sánh ANN recall của model mới với exact baseline từ model cũ.

### 15.3. Tăng num_candidates theo nấc

Có thể bắt đầu với các nấc như:
- 50
- 100
- 200
- 400
- 800

Đây chỉ là dải thử nghiệm ví dụ. Chọn nấc phù hợp với k, corpus, số shard và giới hạn cluster. Đừng vượt quá giới hạn API hoặc đặt num_candidates quá cao nếu chưa đo chi phí.

### 15.4. Chọn điểm cân bằng

Vẽ hoặc lập bảng Recall@k theo p95 latency. Chọn cấu hình nằm trên Pareto frontier:
- Không có cấu hình khác vừa recall cao hơn vừa latency thấp hơn.
- Đạt ngưỡng recall của sản phẩm.
- Đạt p95/p99 SLO.
- Không vượt ngân sách CPU/heap khi concurrency đạt mục tiêu.

Nếu tăng num_candidates chỉ cải thiện recall rất ít nhưng làm p95 tăng mạnh, cân nhắc giữ cấu hình thấp hơn hoặc cải thiện embedding/index/filter trước.

### 15.5. Kiểm tra workload đồng thời

Benchmark một query đơn lẻ không phản ánh production. Chạy workload:
- Nhiều query vector khác nhau.
- Nhiều filter selectivity.
- Concurrency gần peak.
- Có indexing/refresh song song nếu production cũng có.
- Có các nhóm tenant và ngôn ngữ.
- Thời gian chạy đủ dài để quan sát tail latency và resource pressure.

## 16. Những yếu tố khác tác động đến recall và latency

### 16.1. Chất lượng embedding

Nếu model không biểu diễn đúng quan hệ ngữ nghĩa, nearest neighbors chính xác vẫn có thể không liên quan. Đánh giá model bằng qrels/task metrics, không chỉ ANN recall.

### 16.2. Vector dimensions

Vector nhiều chiều thường tốn nhiều memory và compute hơn. Thay đổi model hoặc dimensions có thể ảnh hưởng latency, index size và recall. So sánh các model cần cùng query set, cùng protocol và exact baseline tương ứng.

### 16.3. HNSW index options

Một số cấu hình index-time của HNSW như m và ef_construction ảnh hưởng graph được xây dựng:
- m liên quan số liên kết của node trong graph.
- ef_construction ảnh hưởng phạm vi tìm kiếm trong lúc xây graph.

Đây là các quyết định index-time, khác num_candidates là search-time. Tuning index options thường cần reindex/rebuild graph và benchmark riêng. Không điều chỉnh cùng lúc m, ef_construction và num_candidates nếu mục tiêu là xác định nguyên nhân thay đổi recall.

### 16.4. Quantization

Các kiểu lưu trữ/quantization vector có thể giảm memory và cải thiện throughput nhưng có thể ảnh hưởng chất lượng xấp xỉ. Khi dùng quantized vector, cần đánh giá recall theo cấu hình thực tế và xem có cần oversampling/reranking theo tính năng phiên bản hay không.

### 16.5. Refresh và cập nhật index

HNSW graph được cập nhật theo hoạt động indexing/segment lifecycle. Workload ingest cao, refresh/merge và segment count có thể ảnh hưởng hiệu năng. Benchmark trên index có trạng thái gần production, không chỉ index vừa bulk một lần.

### 16.6. Shard skew và routing

Phân bố document không đều có thể làm một shard trở thành bottleneck. Routing theo tenant có thể giảm phạm vi tìm kiếm ở một số thiết kế nhưng cũng gây shard skew nếu một tenant quá lớn. Đánh giá cả recall và tải phân bố.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| ANN bỏ sót neighbor gần nhất | num_candidates quá thấp | Tăng theo nấc và đo Recall@k |
| Tăng num_candidates nhưng recall gần như không đổi | Embedding/model, graph hoặc query set là nút thắt | Kiểm tra exact ranking, model và index options |
| Latency tăng mạnh khi num_candidates lớn | Mỗi shard xử lý nhiều candidate hơn | Chọn điểm cân bằng theo recall/SLO |
| Kết quả có ít hơn k hit sau filter | Dùng post_filter hoặc không đủ document hợp lệ | Dùng pre-filter khi cần k kết quả thỏa điều kiện |
| Kết quả chứa document tenant khác | Filter bảo mật đặt sau vector retrieval hoặc thiếu filter | Đặt ACL/tenant trong knn.filter ở server |
| num_candidates nhỏ hơn k | Candidate budget không đủ | Đặt num_candidates ít nhất bằng k |
| Tăng shard làm latency tăng | Mỗi shard tạo candidate và coordinator phải merge | Đánh giá shard topology và routing |
| Recall đo không ổn định | Exact/ANN khác vector, metric, filter hoặc corpus | Cố định evaluation protocol |
| ANN recall cao nhưng người dùng không hài lòng | Nearest vector không đồng nghĩa relevant | Đánh giá semantic relevance và embedding model |
| Script score quá chậm | Exact scoring trên tập document lớn | Chỉ dùng cho tập nhỏ/offline hoặc baseline |
| Query vector dimension mismatch | Query/document model không đồng nhất | Kiểm tra dims và model version |
| Cosine query lỗi hoặc dữ liệu bất thường | Vector zero hoặc dữ liệu vector không hợp lệ | Validate vector ở ingest và query |
| Filter selectivity cao làm query chậm | ANN phải tìm candidate hợp lệ trong tập hẹp | Benchmark pre-filter, exact search và index design |
| p50 tốt nhưng p99 xấu | Concurrency, shard skew hoặc resource contention | Đo tail latency và tải đồng thời |
| So sánh score exact với ANN bị lệch | Score transform/offset khác nhau | So sánh document IDs/rank và cùng metric |

## 18. Checklist trước khi đưa vào production

- [ ] Mapping dense_vector có dims/index/similarity đúng.
- [ ] Document và query vector dùng cùng model/version.
- [ ] Query vector có đúng số chiều và giá trị hợp lệ.
- [ ] k phản ánh số kết quả downstream cần.
- [ ] size được đặt phù hợp response.
- [ ] num_candidates lớn hơn hoặc bằng k và nằm trong giới hạn.
- [ ] num_candidates đã được tuning trên corpus/workload thực.
- [ ] Filter tenant/ACL/status bắt buộc được đặt trong pre-filter.
- [ ] Post-filter chỉ dùng khi chấp nhận kết quả ít hơn k.
- [ ] Có exact baseline cho tập đánh giá.
- [ ] Recall@k được đo theo nhiều query groups và filter selectivity.
- [ ] p50/p95/p99 latency được đo ở concurrency mục tiêu.
- [ ] Đã theo dõi CPU, heap, memory và shard distribution.
- [ ] Shard count và routing không gây skew nghiêm trọng.
- [ ] Embedding model upgrade có kế hoạch re-embedding.
- [ ] Đã đánh giá semantic relevance riêng với ANN recall.
- [ ] Có regression benchmark sau thay đổi index hoặc model.

## 19. Câu hỏi tự kiểm tra

1. k và num_candidates khác nhau ở mục đích nào?
2. num_candidates được áp dụng trên mỗi shard hay toàn cluster?
3. Vì sao num_candidates phải đủ lớn so với k?
4. size khác k như thế nào?
5. HNSW giải quyết bài toán tìm nearest neighbors bằng cách nào ở mức khái niệm?
6. Tăng num_candidates thường tác động recall và latency ra sao?
7. Vì sao tăng num_candidates không sửa được embedding model kém?
8. Pre-filter trong knn.filter được áp dụng ở thời điểm nào?
9. post_filter có thể khiến response ít hơn k như thế nào?
10. Vì sao không dùng post_filter thay cho tenant/ACL filter?
11. Filter selectivity ảnh hưởng ANN search như thế nào?
12. Khi nào exact script_score có thể hợp lý hơn ANN?
13. Recall@k của ANN được tính bằng tập nào?
14. Vì sao ANN recall khác semantic relevance?
15. Tại sao exact baseline và ANN phải dùng cùng vector, metric và filter?
16. Vì sao số shard có thể làm tăng candidate merge work?
17. m và ef_construction khác num_candidates như thế nào?
18. Vì sao cần đo p95/p99 và concurrency thay vì chỉ p50?
19. Khi đổi embedding model, vì sao phải tạo exact baseline mới?
20. Làm sao chọn điểm cân bằng giữa recall, latency và resource cost?

### Bài tập tình huống

Một hệ thống RAG có 30 triệu chunks, 12 shard, nhiều tenant và hai ngôn ngữ. API cần lấy 20 chunks cho mỗi câu hỏi. Nhóm kỹ thuật đang cân nhắc num_candidates 100, 200, 400 và 800. Có tenant chiếm 40% dữ liệu, nhiều tenant chỉ chiếm dưới 0.1%. SLO p95 là 100 ms.

Hãy lập kế hoạch:
1. Chọn k và size cho retrieval stage.
2. Thiết kế pre-filter theo tenant, status và language.
3. Tạo query set đại diện theo tenant size, locale và intent.
4. Tạo exact top-k baseline cho từng query/filter.
5. Đo Recall@20 ở các mức num_candidates.
6. Đo p50/p95/p99 và throughput ở concurrency mục tiêu.
7. Phân tích ảnh hưởng 12 shard và phân bố dữ liệu.
8. So sánh ANN với exact search cho tenant rất nhỏ.
9. Chọn cấu hình đáp ứng recall threshold và p95 SLO.
10. Thiết kế regression benchmark khi đổi embedding model hoặc HNSW index options.

Giải thích vì sao một num_candidates duy nhất có thể không tối ưu cho mọi filter selectivity, và vì sao không được bỏ tenant filter để cải thiện latency.

## 20. Tài liệu tham khảo

- [kNN search](https://www.elastic.co/docs/solutions/search/vector/knn) — tìm kiếm vector approximate nearest neighbors và các tham số kNN.
- [kNN query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query) — Query DSL cho kNN, k, num_candidates và filter.
- [Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector) — mapping dense_vector, dimensions, similarity và indexing options.
- [Filtered kNN search](https://www.elastic.co/docs/solutions/search/vector/knn#_filtering_approximate_k_nearest_neighbor_search) — pre-filter trong vector search.
- [Script score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-score-query) — exact vector scoring và các hàm similarity.
- [Hybrid search](https://www.elastic.co/docs/solutions/search/hybrid-search) — kết hợp lexical và semantic retrieval.

**Tiêu chí hoàn thành:** Người học phân biệt đúng k, size và num_candidates; giải thích được ANN/HNSW và ảnh hưởng per-shard của num_candidates; đặt pre-filter cho điều kiện bắt buộc và nhận biết rủi ro post-filter; tạo exact baseline và tính Recall@k; benchmark recall cùng p50/p95/p99 latency trên nhiều filter selectivity/shard topology; đồng thời lựa chọn cấu hình phù hợp SLO và tích hợp được kNN request vào Java/Spring Data Elasticsearch.

