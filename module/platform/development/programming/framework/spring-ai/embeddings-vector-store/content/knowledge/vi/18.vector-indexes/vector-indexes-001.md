# Vì sao chỉ mục vector quyết định chi phí và tốc độ tìm kiếm

Khi số lượng embedding tăng, việc so sánh query vector với mọi vector đã lưu có thể trở thành phần tốn thời gian nhất của retrieval. Vector index tạo thêm cấu trúc dữ liệu để tìm các ứng viên gần query vector mà không phải quét toàn bộ tập vector trong mọi truy vấn. Đổi lại, index cần thời gian xây dựng, RAM, dung lượng lưu trữ và công sức cập nhật; các thuật toán gần đúng còn có thể bỏ sót một số kết quả đúng.

Vì vậy, chọn index là quyết định về chi phí vận hành và chất lượng truy xuất, không chỉ là bật một tùy chọn để search nhanh hơn. Index phù hợp phải cân bằng latency, throughput, Recall@K, bộ nhớ, dung lượng đĩa, tốc độ ingestion và mức độ chọn lọc của metadata filter.

Trong Spring AI, ứng dụng gọi VectorStore để thêm Document và tìm kiếm. VectorStore integration chuyển thao tác sang backend; loại index, cách xây index và tham số tìm kiếm chủ yếu do PostgreSQL/pgvector, Qdrant hoặc Milvus quản lý. Spring AI cung cấp API truy xuất chung, nhưng không có một bộ tham số vector index thống nhất cho mọi backend.

Sau bài học, bạn có thể:

- Giải thích vì sao tìm kiếm exact trở nên đắt khi số vector tăng.
- Phân biệt exact search, approximate nearest-neighbor search và vai trò của index.
- Đánh giá đánh đổi giữa latency, recall, RAM, disk, build time và write throughput.
- So sánh HNSW, IVF, FLAT, DiskANN và quantization ở mức phù hợp.
- Phân biệt vector index với metadata/payload/scalar index.
- Hiểu cách pgvector, Qdrant và Milvus tổ chức index.
- Điều chỉnh tham số index và search theo workload.
- Thiết kế benchmark để chọn index bằng dữ liệu thực tế.

## 1. Chi phí tìm kiếm khi chưa có vector index

Giả sử collection có N vector, mỗi vector có D chiều. Với một query vector, exact search tính khoảng cách giữa query và từng vector trong tập dữ liệu đủ điều kiện, sau đó sắp xếp hoặc chọn topK.

Số phép tính khoảng cách tăng theo số vector và số chiều. Có thể hình dung chi phí tính toán chính tỷ lệ với N nhân D; ngoài ra còn có chi phí đọc dữ liệu, lọc metadata, chọn topK và trả nội dung.

~~~mermaid
flowchart TD
    A[Query vector] --> B[Đọc tập vector ứng viên]
    B --> C[Tính khoảng cách với từng vector]
    C --> D[Áp dụng điều kiện filter]
    D --> E[Chọn topK]
    E --> F[Trả Document]
    G[Toàn bộ N vector] --> B
~~~

Với tập dữ liệu nhỏ, quét toàn bộ có thể đủ nhanh và đơn giản. Khi N tăng lên hàng triệu hoặc hàng chục triệu, exact search có thể tiêu tốn CPU, memory bandwidth và I/O đáng kể. Nếu có nhiều truy vấn đồng thời, tổng chi phí tăng theo throughput của hệ thống.

Exact search vẫn có giá trị:

- Trả về nearest neighbors chính xác theo metric và điều kiện lọc.
- Không cần thời gian xây một cấu trúc ANN.
- Dùng làm baseline để đo recall của index gần đúng.
- Có thể hiệu quả khi filter làm tập ứng viên còn rất nhỏ.

Không phải mọi workload đều cần ANN. Hãy đo exact search trên quy mô và phần cứng mục tiêu trước khi thêm index.

## 2. Vector index làm gì?

Vector index là cấu trúc dữ liệu được xây từ các vector nhằm giảm số ứng viên phải xem xét khi tìm kiếm. Thay vì tính khoảng cách với toàn bộ collection, thuật toán đi qua một đồ thị, chọn một số cụm hoặc dùng cấu trúc tìm kiếm khác để thu hẹp tập ứng viên.

~~~mermaid
flowchart TD
    A[Query vector] --> B[Vector index]
    C[Collection vectors] --> B
    B --> D[Candidate vectors]
    D --> E[Exact distance / rerank candidates]
    E --> F[TopK results]
~~~

Index thường cải thiện thời gian truy vấn bằng cách giảm công việc phải làm cho mỗi query. Tuy nhiên, nó tạo ra chi phí trước và trong suốt vòng đời dữ liệu:

| Nhóm chi phí | Tác động của index |
|---|---|
| Query latency | Thường giảm khi index tìm được tập ứng viên nhỏ |
| Throughput | Có thể tăng số truy vấn xử lý mỗi giây |
| Recall | ANN có thể bỏ sót hàng xóm thật |
| RAM | Đồ thị và cấu trúc index cần bộ nhớ |
| Disk | Index và dữ liệu nén chiếm dung lượng |
| Build time | Cần CPU, RAM và I/O để tạo index |
| Ingestion | Insert/upsert có thể phải cập nhật hoặc xây lại index |
| Maintenance | Có thể cần compaction, rebuild hoặc optimize |

Không có thuật toán nào luôn nhanh nhất, rẻ nhất và chính xác nhất. Mỗi index chọn một điểm cân bằng khác nhau.

## 3. Exact search và approximate search

### 3.1. Exact nearest-neighbor search

Exact search tính khoảng cách với mọi vector thuộc tập ứng viên sau khi áp dụng điều kiện truy vấn. Kết quả topK là chính xác theo metric và semantics của filter.

Ưu điểm:

- Recall đầy đủ so với định nghĩa tìm kiếm.
- Kết quả ổn định và dễ dùng làm baseline.
- Không có chi phí xây ANN graph hoặc huấn luyện cụm.
- Phù hợp với collection nhỏ hoặc filter rất chọn lọc.

Hạn chế:

- Công việc tăng theo kích thước tập vector.
- Tốn CPU và memory bandwidth khi số chiều lớn.
- Dễ tăng latency khi nhiều request chạy đồng thời.

Trong pgvector, tìm kiếm exact là hành vi mặc định khi không dùng ANN index phù hợp. Trong Milvus, FLAT là lựa chọn brute-force exact. Qdrant có thể dùng full scan cho segment nhỏ hoặc khi optimizer chưa xây vector index.

### 3.2. Approximate nearest-neighbor search

ANN search dùng index để tìm một tập ứng viên gần query vector rồi xếp hạng các ứng viên đó. Nó thường nhanh hơn exact search trên tập lớn, nhưng có thể không tìm thấy toàn bộ nearest neighbors chính xác.

Chất lượng ANN thường được đo bằng Recall@K so với exact baseline:

    Recall@K = số kết quả đúng xuất hiện trong topK ANN
               -------------------------------------
               số kết quả topK của exact search

Ví dụ exact search trả về 10 ID chuẩn, ANN tìm được 9 ID trong số đó thì Recall@10 là 0,9. Đây là cách đo đơn giản; bộ đánh giá thực tế có thể cần relevance labels, Precision@K, MRR hoặc nDCG.

ANN không có một độ phức tạp thời gian cố định áp dụng cho mọi thuật toán, dữ liệu và filter. Latency phụ thuộc cấu trúc vector, số ứng viên phải thăm, tham số search, cache, RAM, disk và tải hệ thống.

## 4. Các họ thuật toán vector index

### 4.1. FLAT hoặc brute-force

FLAT lưu vector theo cách cho phép so sánh tuần tự với query. Nó không xây đồ thị hoặc cụm để bỏ qua phần dữ liệu.

- Recall chính xác.
- Không cần huấn luyện hay xây ANN graph.
- Tốn thời gian khi số vector lớn.
- Là baseline tốt để đánh giá HNSW, IVF hoặc DiskANN.

FLAT phù hợp với collection nhỏ, tập ứng viên sau filter rất ít hoặc yêu cầu chính xác tuyệt đối. Một số hệ thống vẫn cần tạo index object theo schema, nhưng thuật toán tìm kiếm vẫn thực hiện brute-force.

### 4.2. HNSW

HNSW (Hierarchical Navigable Small World) xây một đồ thị nhiều tầng. Các tầng trên có ít node hơn để di chuyển nhanh qua không gian; các tầng dưới dày hơn để tinh chỉnh vị trí gần query.

Quá trình tìm kiếm thường bắt đầu từ một entry point ở tầng cao, đi tới node gần hơn rồi chuyển dần xuống tầng thấp. Thuật toán khám phá các láng giềng trong đồ thị thay vì so sánh mọi vector.

Các tham số thường gặp:

| Tham số | Giai đoạn | Ảnh hưởng |
|---|---|---|
| M hoặc m | Build | Số liên kết tối đa của node; tăng có thể cải thiện recall nhưng tốn RAM và build time |
| efConstruction hoặc ef_construct | Build | Kích thước tập ứng viên khi xây đồ thị; tăng thường tạo graph chất lượng hơn nhưng build chậm |
| ef hoặc ef_search | Search | Kích thước tập ứng viên khi truy vấn; tăng thường cải thiện recall nhưng tăng latency |

HNSW thường có speed-recall tradeoff tốt và phù hợp với truy vấn topK nhỏ, yêu cầu recall cao. Đổi lại, đồ thị cần RAM, build có thể lâu và insert/update phải duy trì cấu trúc index.

### 4.3. IVF

IVF (Inverted File) chia vector thành các cụm. Khi xây index, thuật toán học hoặc xác định centroid cho các cụm rồi gán vector vào list tương ứng.

Khi truy vấn, hệ thống tìm các centroid gần query vector và chỉ quét một số list được chọn thay vì toàn bộ dữ liệu.

Các tham số thường gặp:

| Tham số | Giai đoạn | Ảnh hưởng |
|---|---|---|
| nlist | Build | Số cụm; nhiều cụm hơn tạo list nhỏ hơn nhưng build và clustering tốn công hơn |
| nprobe | Search | Số cụm được quét; tăng thường cải thiện recall nhưng tăng latency |

IVF phù hợp khi muốn kiểm soát số vector được quét và có thể chấp nhận quá trình build dựa trên phân bố dữ liệu. Nếu dữ liệu thay đổi mạnh, cần đánh giá lại centroid và index. Tạo IVF khi bảng chưa có dữ liệu đại diện có thể làm chất lượng phân cụm kém.

### 4.4. DiskANN

DiskANN dùng cấu trúc đồ thị và chiến lược lưu trữ trên SSD để phục vụ tập dữ liệu lớn hơn dung lượng RAM. Nó giảm yêu cầu giữ toàn bộ vector index trong bộ nhớ, nhưng truy vấn có thể cần đọc dữ liệu từ disk.

DiskANN hữu ích khi dung lượng dữ liệu vượt RAM và hệ thống có SSD phù hợp. Hiệu năng phụ thuộc mạnh vào IOPS, cache, kích thước tập ứng viên và cấu hình backend. Không nên mặc định DiskANN luôn rẻ hơn HNSW; cần so sánh tổng chi phí RAM, SSD và latency.

### 4.5. Quantization

Quantization nén vector hoặc thành phần của index để giảm bộ nhớ và dung lượng. Thay vì lưu mỗi thành phần float32, hệ thống có thể dùng scalar quantization, product quantization hoặc binary quantization tùy backend.

Lợi ích:

- Giảm kích thước vector/index.
- Có thể tăng số vector vừa RAM.
- Giảm I/O và chi phí lưu trữ.

Đánh đổi:

- Giá trị vector bị xấp xỉ.
- Recall có thể giảm.
- Cần chọn mức nén và có thể dùng refinement/rescoring bằng vector gốc.

Quantization thường là một lựa chọn bổ sung cho index, không phải một thuật toán tìm kiếm độc lập trong mọi backend. Cần xác định backend có lưu vector gốc để refinement hay không.

## 5. So sánh index theo chi phí và workload

| Index | Tốc độ truy vấn | Recall | RAM | Build time | Phù hợp |
|---|---|---|---|---|---|
| FLAT | Chậm khi tập lớn | Chính xác | Chủ yếu dữ liệu vector | Thấp, không cần ANN build | Dataset nhỏ, exact baseline |
| HNSW | Thường nhanh với topK nhỏ | Cao khi tune phù hợp | Cao | Có thể lâu | Cần latency thấp và recall cao |
| IVF_FLAT | Điều chỉnh theo nprobe | Phụ thuộc số list được quét | Trung bình | Có bước clustering | Dataset lớn, muốn kiểm soát scan |
| IVF_PQ / quantized IVF | Có thể nhanh và tiết kiệm RAM | Giảm tùy mức nén | Thấp hơn IVF_FLAT | Có bước train/encode | Dataset lớn, giới hạn bộ nhớ |
| DiskANN | Phụ thuộc SSD và cache | Có thể cao sau tuning | Thấp hơn index in-memory | Cần build graph/disk layout | Dataset vượt RAM |

Bảng mô tả xu hướng chung. Kết quả thực tế phụ thuộc implementation, metric, dimensions, số lượng vector, filter và tham số. Không dùng bảng này để thay benchmark.

## 6. Vector index không thay thế metadata index

Một truy vấn RAG thường cần cả hai điều kiện:

1. Tìm vector gần query vector.
2. Chỉ tìm trong tài liệu thuộc tenant, loại, trạng thái hoặc thời gian hợp lệ.

Vector index tăng tốc nearest-neighbor search. Metadata index tăng tốc filter trên các field có cấu trúc. Nếu chỉ có vector index, filter vẫn có thể phải kiểm tra nhiều bản ghi. Nếu chỉ có metadata index, tìm nearest neighbors trong tập lớn vẫn tốn chi phí vector.

| Backend | Vector index | Metadata/scalar index |
|---|---|---|
| pgvector | HNSW, IVFFlat | PostgreSQL B-tree, GIN, expression index hoặc index phù hợp với metadata |
| Qdrant | HNSW cho dense vector; sparse index riêng | Payload index theo field và kiểu dữ liệu |
| Milvus | FLAT, IVF, HNSW, DiskANN và loại khác tùy phiên bản | Scalar index cho VARCHAR, số, boolean, JSON hoặc field hỗ trợ |

### 6.1. Qdrant: payload index và filterable HNSW

Qdrant kết hợp vector index và payload index. Payload index được tạo cho field dùng trong filter, giúp lọc point nhanh hơn và ước lượng cardinality của điều kiện. Qdrant có thể dùng thông tin đó để chọn chiến lược truy vấn phù hợp.

Với filter search, payload index còn có thể bổ sung các cạnh cho HNSW để tìm kiếm có điều kiện hiệu quả hơn. Vì vậy, các payload index quan trọng nên được tạo sớm, trước khi ingestion lớn để optimizer xây graph theo các field đó. Nếu thêm payload index sau, graph cũ có thể cần được optimizer rebuild mới tận dụng được các cạnh bổ sung.

Không tạo payload index cho mọi field. Index làm tăng RAM, disk và chi phí ghi. Ưu tiên field thường dùng trong filter và có khả năng thu hẹp tập kết quả đáng kể, chẳng hạn tenant_id hoặc document_type.

### 6.2. Milvus: vector index và scalar index

Milvus tạo index riêng cho vector field và scalar field. Vector index phục vụ nearest-neighbor search; scalar index tăng tốc điều kiện filter như tenant_id, status hoặc created_at.

Việc dùng scalar index cần dựa trên cardinality, kiểu dữ liệu và mẫu filter. Milvus cung cấp nhiều loại scalar index như INVERTED hoặc BITMAP tùy kiểu field và phiên bản. Không index mọi field một cách mặc định vì index chiếm bộ nhớ và dung lượng, đồng thời làm tăng chi phí ingestion.

### 6.3. pgvector: vector index kết hợp PostgreSQL index

pgvector tạo HNSW hoặc IVFFlat trên cột vector. Các điều kiện metadata có thể dùng index PostgreSQL thông thường. Query planner phải cân nhắc vector index, filter và thứ tự thực thi.

Với ANN search có filter, pgvector có thể lấy ứng viên từ vector index rồi áp dụng WHERE, khiến số kết quả sau lọc ít hơn topK. Từ pgvector 0.8.0, iterative index scans có thể tiếp tục quét thêm ứng viên cho tới khi đủ kết quả hoặc đạt giới hạn. Cần benchmark với filter thực tế và cấu hình scan phù hợp.

## 7. pgvector: index quyết định speed-recall tradeoff

pgvector mặc định thực hiện exact nearest-neighbor search. Khi tạo ANN index, kết quả có thể thay đổi vì thuật toán không duyệt toàn bộ vector.

### 7.1. HNSW trong pgvector

Tạo HNSW index cho cosine distance:

~~~sql
CREATE INDEX vector_store_embedding_hnsw_idx
ON vector_store
USING HNSW (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
~~~

Các tham số mặc định thường là điểm bắt đầu tốt. Tăng m hoặc ef_construction có thể cải thiện chất lượng graph nhưng tăng bộ nhớ, thời gian build và chi phí insert. Ở query time, tăng hnsw.ef_search thường cải thiện recall nhưng làm tăng thời gian tìm kiếm.

~~~sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM vector_store
ORDER BY embedding <=> :query_vector
LIMIT 10;

COMMIT;
~~~

SET LOCAL giới hạn cấu hình trong transaction hiện tại. Cách này hữu ích khi một số loại truy vấn cần recall cao hơn mà không thay đổi cấu hình cho mọi request.

### 7.2. IVFFlat trong pgvector

Tạo IVFFlat index cho cosine distance:

~~~sql
CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING IVFFlat (embedding vector_cosine_ops)
WITH (lists = 100);
~~~

IVFFlat chia vector thành các list. Tham số ivfflat.probes quyết định số list được quét trong lúc tìm kiếm. Tăng probes thường tăng recall và latency.

Nên tạo IVFFlat sau khi bảng có lượng dữ liệu đủ đại diện. Số lists cần chọn theo quy mô và phân bố dữ liệu; số probes được tune theo recall mục tiêu. Nếu dữ liệu thay đổi đáng kể, cần đánh giá lại chất lượng index.

### 7.3. Theo dõi build progress

PostgreSQL cung cấp view theo dõi tiến độ tạo index:

~~~sql
SELECT
    phase,
    round(100.0 * blocks_done / NULLIF(blocks_total, 0), 1) AS progress_percent
FROM pg_stat_progress_create_index;
~~~

Tạo HNSW trên tập dữ liệu lớn có thể tốn nhiều RAM. pgvector xây index nhanh hơn khi graph vừa trong maintenance_work_mem; tuy nhiên không tăng giá trị này đến mức làm cạn bộ nhớ máy chủ.

## 8. Qdrant: HNSW, payload index và optimizer

Qdrant hiện dùng HNSW làm dense vector index. HNSW có các tham số chính:

- m: số cạnh tối đa của node trong graph.
- ef_construct: độ rộng tập ứng viên khi xây graph.
- ef: độ rộng tìm kiếm khi truy vấn.

Tăng tham số có thể tăng recall nhưng thường làm tăng RAM, build time hoặc query latency. Nên thay đổi từng tham số và đo kết quả.

Qdrant lưu dữ liệu theo segment. Segment nhỏ có thể dùng full scan vì xây HNSW sẽ tốn hơn phần tiết kiệm được. Khi segment vượt indexing threshold, optimizer xây vector index trong nền và chuyển dữ liệu sang segment được index. Do đó, không phải mọi point đều lập chỉ mục ngay lập tức.

~~~json
{
  "hnsw_config": {
    "m": 16,
    "ef_construct": 100,
    "full_scan_threshold": 10000
  }
}
~~~

Đây là ví dụ cấu hình minh họa; full_scan_threshold của HNSW được tính bằng KB trong cấu hình Qdrant. Không sao chép giá trị mà không đối chiếu tài liệu của phiên bản đang triển khai.

Với dữ liệu lớn, Qdrant còn hỗ trợ on-disk vector storage, on-disk HNSW, quantization và các memory tier cho payload index. Đưa cấu trúc ra disk có thể giảm RAM nhưng thêm I/O và ảnh hưởng latency. Chỉ nên chọn sau khi đo working set, cache hit và tốc độ SSD.

## 9. Milvus: chọn index theo RAM, recall và kích thước dữ liệu

Milvus hỗ trợ nhiều loại vector index. Các nhóm phổ biến:

| Index | Cách hoạt động | Khi cân nhắc |
|---|---|---|
| FLAT | So sánh toàn bộ vector | Cần exact search hoặc dataset nhỏ |
| IVF_FLAT | Chia cụm, quét một số list | Muốn cân bằng tốc độ và recall |
| IVF_SQ8 | IVF kết hợp scalar quantization | Muốn giảm dung lượng so với vector float gốc |
| IVF_PQ | IVF kết hợp product quantization | Giới hạn RAM nghiêm ngặt, chấp nhận tradeoff recall |
| HNSW | Graph nhiều tầng | Cần recall cao và dữ liệu phù hợp RAM |
| DiskANN | Tìm kiếm dựa trên index lưu trên disk | Dataset vượt dung lượng RAM |
| AUTOINDEX | Milvus tự chọn index theo phiên bản/cấu hình | Muốn bắt đầu nhanh, vẫn cần benchmark kết quả |

Milvus thay đổi danh sách index và tham số theo phiên bản, loại vector và deployment. Hãy dùng tài liệu đúng phiên bản thay vì giả định mọi loại index có sẵn trong mọi bản phát hành.

### 9.1. HNSW

HNSW trong Milvus dùng M và efConstruction khi build, ef khi search. M lớn hơn có thể tăng số liên kết và chất lượng graph nhưng tốn bộ nhớ. efConstruction lớn hơn có thể cải thiện chất lượng graph nhưng build lâu hơn. ef lớn hơn khi search thường tăng recall và latency.

### 9.2. IVF_FLAT

IVF_FLAT dùng nlist để chia dữ liệu thành cụm và nprobe để quyết định số cụm được quét. nprobe càng cao thì càng có nhiều vector được xét, thường tăng recall và thời gian truy vấn.

~~~json
{
  "index_type": "IVF_FLAT",
  "metric_type": "COSINE",
  "params": {
    "nlist": 1024
  }
}
~~~

Khi search, tham số nprobe nằm trong search params. Giá trị nlist và nprobe là ví dụ, cần tune theo số vector và mục tiêu recall.

### 9.3. Quantization và DiskANN

Milvus có các biến thể quantized như IVF_SQ8, IVF_PQ, HNSW_SQ và HNSW_PQ tùy phiên bản. Quantization giảm bộ nhớ index bằng cách nén vector hoặc biểu diễn trung gian. DiskANN phù hợp với tập dữ liệu lớn hơn RAM, dùng SSD cùng bộ nhớ để tìm kiếm.

Khi chọn index, cần đo tổng dung lượng index sau khi load, tốc độ build, latency p95 và Recall@K. Chỉ số giảm RAM không đủ để kết luận tổng chi phí thấp hơn nếu SSD I/O hoặc query latency tăng quá mức.

## 10. Index ảnh hưởng đến chi phí ở đâu?

Chi phí của một vector store không chỉ là thời gian một câu truy vấn:

| Giai đoạn | Thành phần chi phí | Index ảnh hưởng thế nào |
|---|---|---|
| Ingestion | Embedding API, CPU, network | Không làm giảm số token embedding; index có thể làm tăng chi phí ghi |
| Build | CPU, RAM, I/O, thời gian | Tạo graph, clustering hoặc quantization cần tài nguyên |
| Storage | Vector gốc, graph, posting/list, payload index | Index làm tăng disk; quantization có thể giảm dung lượng |
| Search | CPU, RAM, cache, SSD I/O | ANN giảm số ứng viên; on-disk index có thể tăng I/O |
| Update/delete | Ghi dữ liệu, tombstone, compaction | Một số cấu trúc cần cập nhật hoặc rebuild nền |
| Operations | Reindex, backup, restore, monitoring | Index lớn làm tăng thời gian bảo trì và phục hồi |

Một điểm cần phân biệt: vector index không trực tiếp giảm chi phí gọi EmbeddingModel để biến câu hỏi thành vector, cũng không tự giảm token của ChatModel. Index chủ yếu thay đổi chi phí tìm kiếm trong vector database. Nếu retrieval nhanh hơn cho phép giảm context hoặc giảm reranking, tổng chi phí RAG có thể thay đổi gián tiếp.

### 10.1. Ước lượng dung lượng vector thô

Với N vector, D chiều và mỗi phần tử chiếm B byte:

    Raw vector bytes = N × D × B

Ví dụ một triệu vector, mỗi vector 1.536 chiều, float32 bốn byte:

    1.000.000 × 1.536 × 4 = 6.144.000.000 bytes
    xấp xỉ 6,14 GB thập phân hoặc 5,72 GiB

Đây chỉ là dung lượng giá trị vector thô. Chưa tính nội dung, metadata, ID, graph HNSW, IVF structures, payload/scalar index, WAL, replica, segment overhead và không gian phục vụ compaction.

Với float16/half precision, phần vector thô có thể giảm khoảng một nửa, nhưng cần xác nhận backend và embedding model hỗ trợ kiểu đó, đồng thời đo ảnh hưởng đến recall.

### 10.2. Chi phí build và update

HNSW phải xây graph và duy trì liên kết khi có dữ liệu mới. IVF cần bước phân cụm và gán vector vào list. Quantization cần encode vector. DiskANN cần xây cấu trúc phù hợp cho truy cập disk.

Nếu workload ghi liên tục, tốc độ index update và optimizer có thể trở thành nút thắt. Hãy đo ingestion throughput khi index đã bật, không chỉ đo tốc độ insert vào một collection rỗng.

## 11. Filter selectivity làm thay đổi hiệu quả index

Filter selectivity là tỷ lệ dữ liệu còn lại sau khi áp dụng metadata condition. Ví dụ collection có một triệu point nhưng filter tenant chỉ giữ lại 5.000 point, tập ứng viên hiệu quả nhỏ hơn nhiều so với toàn collection.

Filter có thể được thực hiện trước, trong hoặc sau bước vector search tùy backend:

- Pre-filter: giới hạn tập dữ liệu trước khi tìm nearest neighbors.
- Filter-aware search: thuật toán index sử dụng thông tin filter trong quá trình duyệt.
- Post-filter: lấy vector candidates trước rồi loại những record không đạt điều kiện.

Post-filter có thể trả ít hơn topK nếu tập ứng viên ban đầu không đủ rộng. Pre-filter có thể phù hợp hơn với filter chọn lọc mạnh, nhưng cần index metadata và query plan phù hợp.

Với Qdrant, payload index hỗ trợ filter và có thể bổ sung các cạnh cho filterable HNSW. Với Milvus, scalar index và filter expression ảnh hưởng số entity được xét. Với pgvector, metadata index và iterative scan có thể cải thiện kết quả ANN có filter.

Không bỏ filter phân quyền để làm truy vấn nhanh hơn. Hãy tối ưu index metadata, partition, tenant key và chiến lược scan trong khi vẫn giữ điều kiện authorization.

## 12. Spring AI tham gia vào việc quản lý index như thế nào?

Spring AI cung cấp abstraction VectorStore cho các thao tác thêm, xóa và tìm kiếm Document. Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Cách tối ưu truy xuất tài liệu theo ngữ nghĩa")
    .topK(10)
    .similarityThreshold(0.72)
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

Đoạn code không chọn HNSW hay IVF. VectorStore integration gửi truy vấn tới backend, còn backend sử dụng index đã được tạo và cấu hình ở tầng database.

Vai trò của các lớp:

| Lớp | Trách nhiệm |
|---|---|
| EmbeddingModel | Tạo vector cho Document và query |
| VectorStore | API chung cho add, delete và similarity search |
| SearchRequest | Query, topK, threshold và filter |
| Backend integration | Ánh xạ Document và SearchRequest sang API/SQL của database |
| Vector database | Tạo, cập nhật và sử dụng vector index cùng metadata index |
| Operations/migration | Quản lý index type, tham số, rebuild và rollout |

Các tham số như hnsw.ef_search, nprobe, HNSW M hoặc quantization không có một tên property chung trong mọi VectorStore. Có thể cần dùng cấu hình riêng của starter, SQL migration, API quản trị hoặc native client. Kiểm tra tài liệu integration theo phiên bản Spring AI và backend.

### 12.1. Quản lý index ngoài vòng đời ứng dụng

Trong production, nên tạo và thay đổi index bằng migration hoặc quy trình triển khai có kiểm soát. Không để mọi instance Spring Boot tự ý rebuild index khi khởi động.

Một quy trình thường dùng:

1. Tạo collection/table và schema.
2. Nạp dữ liệu ban đầu.
3. Tạo vector index và metadata/scalar index.
4. Chờ index build hoặc optimizer hoàn thành.
5. Chạy benchmark và kiểm tra recall.
6. Chuyển traffic sang index mới.
7. Theo dõi latency, recall và resource usage.
8. Giữ phương án rollback nếu kết quả không đạt.

Với backend có optimizer nền như Qdrant, index có thể xuất hiện theo segment khi dữ liệu vượt threshold. Cần quan sát trạng thái index thay vì giả định mọi point đã được index ngay sau upsert.

## 13. Quy trình chọn index

Hãy chọn index từ yêu cầu workload:

### Bước 1: Xác định quy mô và dimensions

Ghi nhận số vector hiện tại và dự kiến, số chiều, kiểu dữ liệu, tốc độ tăng trưởng và kích thước payload. Ước lượng dung lượng vector thô trước khi tính thêm index overhead.

### Bước 2: Đặt mục tiêu truy xuất

Xác định:

- Recall@K tối thiểu.
- Latency p95/p99.
- Throughput cần đạt.
- topK thường dùng.
- Tỷ lệ query có filter.
- Tỷ lệ đọc/ghi và yêu cầu read-after-write.

### Bước 3: Đánh giá giới hạn phần cứng

Xác định working set có vừa RAM không, SSD có IOPS phù hợp không, CPU có đủ cho build và search không, và dung lượng disk dành cho index/replica là bao nhiêu.

### Bước 4: Chọn ứng viên index

| Điều kiện | Ứng viên ban đầu |
|---|---|
| Dữ liệu nhỏ, cần exact result | FLAT hoặc exact scan |
| Dữ liệu lớn, cần recall cao và đủ RAM | HNSW |
| Muốn điều khiển số cụm được quét | IVF |
| Dataset vượt RAM, có SSD tốt | DiskANN hoặc on-disk strategy |
| Giới hạn RAM/disk nghiêm ngặt | Quantized index |
| Query có metadata filter thường xuyên | Vector index kết hợp payload/scalar index |

Đây là shortlist để benchmark, không phải quy tắc tuyệt đối.

### Bước 5: Tune từng tham số

Với HNSW, bắt đầu từ tham số build hợp lý rồi tăng search breadth để tìm điểm cân bằng. Với IVF, thay đổi nlist và nprobe có kiểm soát. Với quantization, đo recall sau nén và khả năng refinement. Tránh thay đồng thời nhiều tham số vì sẽ khó xác định nguyên nhân cải thiện hoặc suy giảm.

### Bước 6: Đánh giá với filter thật

Chạy benchmark có và không có tenant filter, status filter, time range và filter kết hợp. Một index nhanh khi không filter có thể không giữ được recall khi điều kiện metadata chọn lọc mạnh.

### Bước 7: Kiểm tra ingestion và vận hành

Đo tốc độ add/upsert/delete khi index đang hoạt động, thời gian rebuild, dung lượng backup và thời gian restore. Chọn index phù hợp với toàn bộ vòng đời dữ liệu.

## 14. Benchmark index có ý nghĩa

Một benchmark tốt dùng cùng dữ liệu và cùng query để so sánh:

- Exact search làm baseline.
- Các index candidate.
- Nhiều cấu hình search breadth.
- Query có filter và không filter.
- Cold cache và warm cache nếu phù hợp.
- Workload đọc đơn lẻ và nhiều request đồng thời.

### Chỉ số cần thu thập

| Chỉ số | Ý nghĩa |
|---|---|
| Recall@K | Tỷ lệ nearest neighbors đúng được ANN tìm thấy |
| Precision@K | Tỷ lệ kết quả topK thực sự liên quan |
| p50/p95/p99 latency | Thời gian phản hồi điển hình và tail latency |
| QPS | Số query xử lý mỗi giây |
| Index build time | Thời gian tạo index |
| Index size | Dung lượng vector index và metadata index |
| Peak RAM | Bộ nhớ tối đa trong build/load/search |
| Ingestion throughput | Tốc độ add/upsert khi index bật |
| Update/delete latency | Tác động của thay đổi dữ liệu |
| Cost per query | Chi phí hạ tầng và xử lý quy đổi theo workload |

Không chỉ chọn cấu hình có latency trung bình thấp nhất. Nếu p99 cao hoặc recall giảm mạnh, trải nghiệm thực tế có thể xấu dù benchmark đơn giản trông tốt.

### Ví dụ ma trận benchmark

| Cấu hình | Recall@10 | p95 latency | Index size | Ingest rate |
|---|---:|---:|---:|---:|
| Exact baseline | 1.00 | Đo thực tế | Không có ANN index | Đo thực tế |
| HNSW cấu hình A | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| HNSW cấu hình B | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| IVF cấu hình A | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Quantized index | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |

Các ô đo thực tế cần được điền từ benchmark của chính hệ thống. Không lấy số liệu từ một dataset hoặc máy chủ khác làm cam kết hiệu năng.

## 15. Ví dụ tình huống chọn index

### Tình huống A: Kho tài liệu nội bộ vài chục nghìn chunk

Bắt đầu bằng exact search hoặc FLAT để giữ recall và giảm công vận hành. Đo latency dưới tải đồng thời. Chỉ chuyển sang HNSW nếu exact search không đáp ứng SLA.

### Tình huống B: Kho tri thức hàng triệu chunk, cần topK nhỏ và recall cao

Thử HNSW với search breadth khác nhau. Đo RAM graph, index build time và p95. Nếu graph vượt RAM, đánh giá quantization hoặc index lưu trữ trên disk.

### Tình huống C: Dữ liệu lớn, RAM giới hạn và filter theo tenant

So sánh IVF hoặc quantized index trong Milvus, DiskANN nếu backend hỗ trợ, và chiến lược filter/index metadata. Kiểm tra Recall@K theo từng tenant vì filter có thể làm thay đổi tập ứng viên.

### Tình huống D: Qdrant nhận dữ liệu liên tục

Quan sát segment count, indexing threshold và optimizer. Tạo payload index trước cho tenant_id, document_type và các field filter chính. Theo dõi quá trình HNSW build nền và ingestion throughput.

### Tình huống E: PostgreSQL đang lưu dữ liệu nghiệp vụ

Dùng pgvector để tận dụng SQL và transaction. Bắt đầu với exact search để làm baseline; khi cần, so sánh HNSW và IVFFlat. Kiểm tra query plan và iterative scans nếu filter làm số kết quả sau ANN không đủ.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ index luôn làm query nhanh hơn | Dataset nhỏ có thể nhanh hơn khi full scan | Benchmark exact scan và index |
| Chỉ đo latency | Không phát hiện ANN bỏ sót tài liệu | Đo Recall@K so với exact baseline |
| Tăng mọi tham số HNSW | RAM và build time tăng mạnh | Tune M, efConstruction và ef riêng |
| Tăng nprobe quá cao | IVF gần như quét nhiều dữ liệu, latency tăng | Tìm điểm cân bằng recall/latency |
| Tạo IVF khi dữ liệu chưa đại diện | Cụm không phù hợp phân bố vector | Nạp dữ liệu trước và đánh giá lại |
| Chỉ tạo vector index | Filter metadata vẫn chậm | Tạo payload/scalar index cho field quan trọng |
| Index mọi metadata field | Tốn RAM, disk và chi phí cập nhật | Chọn field theo query pattern |
| Bỏ qua filter selectivity | Recall và returned count giảm khi filter | Benchmark filter thực tế và dùng filter-aware index |
| Đưa toàn bộ index lên RAM dù không đủ | OOM, swap hoặc tail latency tăng | Dùng quantization/on-disk/DiskANN phù hợp |
| Rebuild index trong giờ cao điểm | CPU, RAM và I/O ảnh hưởng query production | Lập lịch và rollout có kiểm soát |
| Cho rằng Spring AI tự chọn index tối ưu | Backend chạy cấu hình mặc định không phù hợp | Quản lý index ở tầng backend và benchmark |
| Nghĩ index làm giảm chi phí embedding API | Tính sai tổng chi phí RAG | Tách chi phí embedding, vector search, reranking và LLM |

## Ghi nhớ

- Exact search so sánh với toàn bộ tập ứng viên và là baseline chính xác; ANN dùng index để giảm công việc nhưng có thể giảm recall.
- Vector index tác động đồng thời đến latency, throughput, RAM, disk, build time, ingestion và maintenance.
- HNSW thường phù hợp khi cần recall cao và đủ bộ nhớ; IVF cho phép điều khiển số cụm được quét; DiskANN và quantization giải quyết giới hạn bộ nhớ theo cách khác nhau.
- Metadata/payload/scalar index tăng tốc filter và cần được đánh giá cùng vector index.
- Qdrant dùng HNSW cho dense vector và payload index; Milvus có nhiều vector/scalar index; pgvector hỗ trợ HNSW và IVFFlat bên cạnh exact search.
- Spring AI cung cấp VectorStore và SearchRequest; loại index cùng tham số phần lớn do backend quản lý.
- Index không trực tiếp giảm chi phí tạo query embedding hoặc sinh câu trả lời bằng LLM.
- Chọn index bằng benchmark có exact baseline, Recall@K, p95/p99, QPS, RAM, disk, build time và ingestion throughput.

## Tài liệu tham khảo

- [pgvector – Indexing](https://github.com/pgvector/pgvector#ivfflat): exact search, HNSW, IVFFlat và tham số build/query.
- [Qdrant – Indexing](https://qdrant.tech/documentation/manage-data/indexing/): vector HNSW, payload index, filterable HNSW và sparse index.
- [Qdrant – Optimizer](https://qdrant.tech/documentation/ops-optimization/optimizer/): segment, indexing threshold và optimizer background.
- [Milvus – Index Explained](https://milvus.io/docs/index-explained.md): vai trò index, chi phí build, bộ nhớ và recall.
- [Milvus – In-memory Index](https://milvus.io/docs/index.md): FLAT, IVF, HNSW và quantization.
- [Milvus – IVF_FLAT](https://milvus.io/docs/ivf-flat.md): nlist và nprobe.
- [Milvus – HNSW](https://milvus.io/docs/hnsw.md): M, efConstruction và ef.
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, SearchRequest và truy xuất Document.
