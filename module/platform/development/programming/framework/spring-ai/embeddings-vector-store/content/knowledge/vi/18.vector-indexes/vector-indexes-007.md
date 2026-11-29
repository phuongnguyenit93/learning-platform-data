# Ảnh hưởng của bộ lọc metadata và phân vùng đến chất lượng ANN

Trong hệ thống vector search, ANN index như HNSW hoặc IVFFlat giúp tìm các vector gần truy vấn mà không phải tính khoảng cách với toàn bộ corpus. Tuy nhiên, ứng dụng thường cần giới hạn kết quả theo tenant, trạng thái, loại tài liệu, thời gian hiệu lực hoặc quyền truy cập. Khi kết hợp metadata filter với ANN, số lượng candidate được khám phá và thứ tự áp dụng filter có thể làm thay đổi recall, số kết quả thực tế và độ trễ.

Phân vùng dữ liệu (partitioning) là một cách tổ chức corpus thành các tập nhỏ hơn theo khóa có ý nghĩa, chẳng hạn tenant bucket, khu vực hoặc loại dữ liệu. Nếu truy vấn chứa partition key, database có thể loại bỏ các partition không liên quan trước khi tìm kiếm vector. Cách này có thể giảm phạm vi tìm kiếm và tạo một dạng pre-filter ở mức lưu trữ. Tuy vậy, partition quá nhỏ, quá nhiều hoặc phân bố lệch có thể làm tăng chi phí quản trị, tạo index thiếu dữ liệu và làm giảm hiệu quả truy xuất.

Bài học này giải thích mối quan hệ giữa metadata filter, candidate set, ANN recall và partition pruning; cách áp dụng trong Spring AI/pgvector; cùng phương pháp benchmark để chọn thiết kế phù hợp.

## 1. Các khái niệm cần phân biệt

### 1.1. Metadata filter

Metadata filter là điều kiện giới hạn những document được phép tham gia hoặc được giữ lại trong kết quả tìm kiếm. Ví dụ:

- Chỉ tìm tài liệu thuộc tenant hiện tại.
- Chỉ lấy tài liệu có trạng thái ACTIVE.
- Chỉ lấy runbook thuộc nhóm platform.
- Chỉ lấy tài liệu có hiệu lực tại thời điểm truy vấn.
- Chỉ lấy tài liệu người dùng có quyền xem.

Filter có thể được thực thi trong database/vector store hoặc ở tầng ứng dụng sau khi nhận candidate. Thời điểm và cách thực thi phụ thuộc adapter, backend và query plan.

### 1.2. Filter selectivity

Trong bài này, filter selectivity được mô tả bằng **tỷ lệ bản ghi được giữ lại** sau filter:

\[
p = \frac{\text{Số vector thỏa filter}}{\text{Tổng số vector}}
\]

Ví dụ corpus có 1.000.000 vector, trong đó 100.000 vector thuộc tenant đang truy vấn, thì tỷ lệ giữ lại p = 0,1 (10%). Tỷ lệ càng nhỏ, filter càng thu hẹp tập dữ liệu.

Một số tài liệu dùng từ selectivity theo nghĩa tỷ lệ bị loại thay vì tỷ lệ được giữ. Khi benchmark, nên ghi rõ công thức và số liệu thay vì chỉ ghi “selectivity cao/thấp”.

### 1.3. Candidate set và top K

- **Candidate set** là tập vector mà ANN hoặc tầng tìm kiếm đã khám phá để xếp hạng.
- **topK** là số kết quả tối đa mà ứng dụng yêu cầu.
- **Filtered result** là candidate còn lại sau khi áp dụng điều kiện metadata.

Nếu filter chạy sau khi candidate set đã bị giới hạn, kết quả cuối có thể ít hơn topK. Nếu filter được áp dụng trước hoặc được tích hợp vào quá trình khám phá index, hệ thống có thể tìm topK trong tập đủ điều kiện, nhưng hiệu năng và recall vẫn phụ thuộc backend.

### 1.4. Partitioning

Partitioning chia một bảng hoặc corpus thành các partition dựa trên partition key. Truy vấn có điều kiện trên key có thể được database pruning để chỉ truy cập các partition liên quan. Mỗi partition có thể có index riêng hoặc index con tương ứng.

Partitioning là cách tổ chức dữ liệu ở tầng lưu trữ. Metadata filter là điều kiện truy vấn. Một metadata field chỉ giúp pruning nếu nó được ánh xạ vào partition key mà query plan có thể sử dụng.

## 2. Filter ảnh hưởng đến ANN như thế nào?

ANN index khám phá một phần không gian vector để tìm các candidate gần query. Khi filter được áp dụng sau bước khám phá hoặc sau khi lấy một số lượng candidate cố định, các candidate không thỏa điều kiện bị loại. Nếu phần lớn candidate bị loại, kết quả cuối có thể thiếu dù corpus vẫn có nhiều document phù hợp ở xa hơn trong thứ hạng toàn cục.

~~~mermaid
flowchart TD
    A[Query embedding] --> B[ANN index khám phá candidate]
    B --> C[Giới hạn candidate set]
    C --> D[Áp dụng metadata filter]
    D --> E{Đủ số kết quả?}
    E -->|Có| F[Trả topK phù hợp]
    E -->|Không| G[Underfill: ít hơn topK]
    G --> H[Over-fetch / iterative scan / partition pruning]
~~~

Giả sử truy vấn yêu cầu 10 kết quả. ANN tìm được 20 candidate gần nhất, nhưng chỉ 4 candidate thuộc tenant và trạng thái được phép. Nếu hệ thống chỉ lọc trên 20 candidate đó, kết quả cuối chỉ có 4 document. Một document hợp lệ xếp hạng thứ 21 toàn cục có thể không được khám phá.

Vì vậy, cần phân biệt hai câu hỏi:

1. **Độ liên quan trong tập đủ điều kiện:** các document được trả về có phù hợp với query không?
2. **Độ bao phủ của ANN trong tập đủ điều kiện:** ANN có tìm lại được các láng giềng chính xác tốt nhất trong phạm vi filter không?

Một hệ thống có thể có precision cao nhưng recall thấp: các kết quả trả về đều tốt, nhưng bỏ sót nhiều kết quả tốt khác.

## 3. Pre-filter, post-filter và filter tích hợp trong ANN

### 3.1. Pre-filter

Pre-filter giới hạn tập document đủ điều kiện trước khi xếp hạng hoặc trước khi tìm candidate vector. Mục tiêu là tìm topK trong tập đã lọc:

\[
R_{pre}=TopK_{d \in D,\ F(d)=true}(sim(q,d))
\]

Ưu điểm:

- TopK được chọn trong phạm vi document thỏa điều kiện.
- Tránh candidate ngoài phạm vi chiếm chỗ trong danh sách kết quả.
- Phù hợp với tenant, ACL, classification và trạng thái hiệu lực khi backend thực thi filter an toàn.

Hạn chế:

- Filter rất chọn lọc có thể làm ANN khó tìm đủ candidate nếu index không hỗ trợ filter tốt.
- Backend có thể phải quét nhiều vùng index hoặc chuyển sang scan khác.
- Filter không có index metadata phù hợp có thể tăng chi phí.

### 3.2. Post-filter

Post-filter lấy candidate theo vector trước, sau đó mới loại document không thỏa điều kiện:

\[
R_{post}=\{d \in TopM(sim(q,d)) \mid F(d)=true\}
\]

M là số candidate lấy trước filter. Nếu M bằng K, số kết quả cuối thường nhỏ hơn K. Nếu M lớn hơn K (over-fetch), có thể bù một phần candidate bị loại.

Post-filter có thể dùng cho quy tắc hiển thị không nhạy cảm, nhưng không nên dùng ở tầng ứng dụng làm ranh giới bảo mật tenant/ACL. Document ngoài quyền đã được chuyển vào tiến trình ứng dụng và có thể lọt vào log, trace, cache hoặc nhánh xử lý khác.

### 3.3. Filter-aware hoặc iterative ANN

Một số vector database và phiên bản pgvector hỗ trợ cơ chế kết hợp filter với quá trình khám phá candidate, tiếp tục quét index khi số kết quả sau filter chưa đủ. Cơ chế cụ thể khác nhau giữa backend:

- Backend có thể đẩy metadata filter xuống storage engine.
- ANN có thể tiếp tục khám phá thêm candidate thay vì dừng ở một giới hạn cố định.
- Có thể có chế độ strict ordering hoặc relaxed ordering.
- Một số backend dùng filter-aware graph hoặc cấu trúc index kết hợp metadata.

Không nên suy ra hành vi vật lý chỉ từ API filter ở tầng Spring AI. Cần kiểm tra tài liệu adapter/backend, query plan và kết quả thực tế.

## 4. Vì sao số kết quả có thể ít hơn topK?

Giả sử:

- K là số kết quả ứng dụng mong muốn.
- M là số candidate ANN khám phá trước khi post-filter.
- p là tỷ lệ candidate trong vùng lân cận truy vấn thỏa filter.

Số kết quả kỳ vọng có thể ước lượng:

\[
E[\text{results}] \approx M \times p
\]

Để kỳ vọng có K kết quả:

\[
M \approx \frac{K}{p}
\]

Ví dụ K = 10 và tỷ lệ candidate thỏa filter quan sát được là 20%:

\[
M \approx \frac{10}{0.2}=50
\]

Ứng dụng có thể bắt đầu thử 50 candidate rồi lọc xuống 10. Đây chỉ là ước lượng. Tỷ lệ phù hợp trong vùng lân cận query có thể khác tỷ lệ metadata của toàn corpus và thay đổi theo từng query.

### 4.1. Fill rate

Một metric đơn giản để theo dõi underfill:

\[
FillRate = \frac{\text{Số kết quả thực tế}}{K}
\]

Nếu yêu cầu 10 nhưng chỉ nhận 6, fill rate là 60%. Cần theo dõi theo loại filter, tenant size, query category và backend.

Không tự động bỏ filter hoặc hạ ngưỡng similarity chỉ để fill rate đạt 100%. Nếu filter là điều kiện quyền truy cập hoặc nghiệp vụ bắt buộc, ít kết quả vẫn có thể là hành vi đúng.

### 4.2. Over-fetch có giới hạn

Over-fetch tăng M để bù candidate bị loại:

~~~java
int requestedK = 10;
int candidateK = 50; // Giá trị minh họa; cần benchmark theo filter selectivity.

SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(candidateK)
        .filterExpression(trustedFilter)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);
~~~

Đoạn mã minh họa ý tưởng lấy candidate rộng hơn. Nếu filterExpression được backend thực thi trước khi chọn topK, over-fetch có thể không cần thiết. Nếu adapter/backend thực thi theo semantics khác, hành vi cũng khác. Không được giả định rằng tăng topK luôn giải quyết underfill.

Đặt giới hạn trên cho candidateK để tránh tăng payload, latency và bộ nhớ không kiểm soát. Đo tỷ lệ candidate phù hợp trong vùng lân cận query thay vì lấy một hệ số cố định cho mọi filter.

## 5. Filter selectivity và recall ANN

Khi filter giữ lại tỷ lệ rất nhỏ corpus, ANN có thể phải khám phá nhiều candidate hơn để tìm đủ vector phù hợp. Nếu số candidate hoặc search breadth bị giới hạn, recall trong tập đã lọc có thể giảm.

Các yếu tố tác động:

- Tỷ lệ vector thỏa filter.
- Filter có tương quan với vị trí vector trong không gian hay không.
- Candidate budget của ANN.
- HNSW search breadth hoặc IVFFlat probes.
- Cơ chế iterative scan/filter-aware search của backend.
- Metadata index và query plan.
- Kích thước partition và độ lệch dữ liệu giữa các partition.

Ví dụ hai filter cùng giữ 10% corpus nhưng có hành vi khác:

- Filter A giữ các tài liệu của một nhóm chủ đề gần nhau trong embedding space.
- Filter B giữ các tài liệu rải đều trên toàn embedding space.

Tỷ lệ giữ giống nhau nhưng khả năng ANN tìm đủ candidate có thể khác. Vì vậy, chỉ biết p toàn cục chưa đủ để dự đoán recall; cần đo trên query set đại diện.

## 6. Partitioning giúp giảm phạm vi tìm kiếm

### 6.1. Partition pruning

Nếu bảng được partition theo một cột như tenant_bucket hoặc region, truy vấn có điều kiện trên cột đó có thể cho PostgreSQL loại bỏ các partition không liên quan trước khi truy cập dữ liệu. Đây là partition pruning.

~~~mermaid
flowchart TD
    A[Query có partition key] --> B[PostgreSQL partition pruning]
    B --> C[Chỉ chọn partition phù hợp]
    C --> D[ANN index cục bộ trong partition]
    D --> E[Candidate trong phạm vi nhỏ hơn]
    E --> F[TopK / merge kết quả]
~~~

Ví dụ, corpus được chia theo tenant_bucket. Query của bucket A chỉ cần truy cập partition A nếu điều kiện partition key được đưa vào SQL và planner có thể chứng minh điều kiện đó.

Partition pruning giảm số vector cần xét hoặc vùng index cần truy cập. Tuy nhiên, nếu truy vấn không có partition key, database có thể phải fan-out qua nhiều partition rồi merge kết quả.

### 6.2. Partition key phải xuất hiện trong truy vấn

Metadata filter trong JSON không tự động đảm bảo PostgreSQL prune partition. Nếu partition key là một cột riêng, query phải có điều kiện tương ứng trên cột đó.

Ví dụ bảng:

~~~sql
CREATE TABLE knowledge_vectors (
    id uuid NOT NULL,
    tenant_bucket text NOT NULL,
    tenant_id text NOT NULL,
    content text NOT NULL,
    metadata jsonb NOT NULL,
    embedding vector(1536) NOT NULL
) PARTITION BY LIST (tenant_bucket);

CREATE TABLE knowledge_vectors_a
PARTITION OF knowledge_vectors
FOR VALUES IN ('bucket-a');

CREATE TABLE knowledge_vectors_b
PARTITION OF knowledge_vectors
FOR VALUES IN ('bucket-b');
~~~

Tạo HNSW index trên từng partition:

~~~sql
CREATE INDEX knowledge_vectors_a_hnsw
ON knowledge_vectors_a
USING hnsw (embedding vector_cosine_ops);

CREATE INDEX knowledge_vectors_b_hnsw
ON knowledge_vectors_b
USING hnsw (embedding vector_cosine_ops);
~~~

Query có partition key:

~~~sql
SELECT id, content
FROM knowledge_vectors
WHERE tenant_bucket = 'bucket-a'
  AND tenant_id = 'tenant-17'
ORDER BY embedding <=> :query_embedding
LIMIT 10;
~~~

PostgreSQL có thể prune partition B và chỉ tìm trong partition A. Cần xác nhận bằng EXPLAIN (ANALYZE, BUFFERS), vì khả năng pruning phụ thuộc biểu thức query, parameterization, partition scheme và phiên bản PostgreSQL.

### 6.3. Mapping từ Spring AI

Spring AI cung cấp SearchRequest.filterExpression để biểu diễn metadata filter ở mức abstraction:

~~~java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .filterExpression(
                "tenantId == 'tenant-17' && status == 'ACTIVE'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Biểu thức trên không tự chứng minh cột tenant_bucket đã được thêm vào SQL. Với schema PGvector mặc định, metadata thường được lưu trong một cột metadata; nếu muốn partition theo một thuộc tính riêng, cần thiết kế schema và adapter/custom query để truyền partition key thành điều kiện cột thực sự. Có thể lưu tenantBucket trong metadata để truy vết, nhưng vẫn phải bảo đảm query có điều kiện trên cột partition key.

Không nối tenant hoặc filter do client gửi trực tiếp vào SQL. Lấy tenant identity từ security context phía server, validate giá trị và dùng parameter binding trong truy vấn custom.

## 7. Chọn partition key và kích thước partition

Partitioning có thể cải thiện locality và giảm phạm vi ANN, nhưng partition key sai sẽ tạo ra nhiều chi phí hơn lợi ích.

### 7.1. Tiêu chí chọn partition key

- Truy vấn thường xuyên có điều kiện trên key đó.
- Giá trị key có số lượng vừa phải và ổn định.
- Phân bố dữ liệu không quá lệch hoặc có cách xử lý partition lớn riêng.
- Có ý nghĩa nghiệp vụ và phù hợp với ranh giới truy cập.
- Có thể đưa key vào query một cách đáng tin cậy.
- Có kế hoạch tạo index, vacuum, backup và migration cho các partition.

### 7.2. Không partition theo mọi tenant một cách máy móc

Tạo một partition cho mỗi tenant có thể gây ra hàng nghìn hoặc hàng chục nghìn partition. Điều này làm tăng:

- Số lượng relation và index cần quản lý.
- Chi phí planning và catalog lookup.
- Công việc migration, vacuum, analyze và backup.
- Rủi ro partition nhỏ có quá ít vector để ANN index hoạt động hiệu quả.
- Độ phức tạp khi thêm/xóa tenant.

Với số tenant lớn, có thể dùng hash partition theo tenant ID hoặc một số bucket cố định. Nếu tenant lớn có workload đặc biệt, có thể tách riêng tenant lớn và gom tenant nhỏ vào bucket chung.

### 7.3. Partition skew

Nếu một partition chứa 70% corpus và các partition khác chỉ chứa phần nhỏ, partitioning không giải quyết được bottleneck của partition lớn. Cần theo dõi:

- Số vector trên mỗi partition.
- Tỷ lệ tăng trưởng.
- Kích thước ANN index.
- Recall@K và latency riêng từng partition.
- Tỷ lệ query phân bố tới partition đó.

Không đánh giá partitioning chỉ bằng số lượng partition. Cần xem phân bố dữ liệu và workload thực tế.

## 8. Ảnh hưởng đến HNSW và IVFFlat

### 8.1. HNSW

HNSW xây dựng graph nhiều tầng để tìm kiếm các vector lân cận. Các tham số thường gặp:

- m: số liên kết tối đa được duy trì trong graph ở các tầng.
- ef_construction: số candidate được xem xét khi xây graph.
- ef_search: độ rộng tìm kiếm khi query.

Khi filter loại nhiều candidate sau khi ANN khám phá, có thể cần tăng search breadth hoặc dùng iterative scan nếu backend hỗ trợ. Tăng ef_search có thể cải thiện recall nhưng làm tăng latency và CPU.

Với partitioning, mỗi partition có graph riêng. Partition nhỏ có thể làm truy vấn nhẹ hơn, nhưng nếu quá nhỏ hoặc dữ liệu ít đa dạng, chi phí index/maintenance có thể không đáng kể so với exact scan. Partition lớn hoặc lệch vẫn cần tuning riêng.

### 8.2. IVFFlat

IVFFlat phân vector vào các inverted lists dựa trên centroid. Query chỉ dò một số list theo tham số probes. Filter có thể khiến nhiều candidate trong list bị loại; tăng probes có thể tìm thêm vector phù hợp nhưng tăng chi phí.

Partitioning làm mỗi partition có tập vector và centroid riêng. Cần đủ dữ liệu để huấn luyện list có ý nghĩa. Partition quá nhỏ có thể làm clustering kém ổn định hoặc số list quá nhiều so với số vector. Sau khi dữ liệu thay đổi đáng kể, cần đánh giá lại index và quy trình rebuild.

### 8.3. Không có một cấu hình chung

| Điều kiện | HNSW | IVFFlat |
|---|---|---|
| Filter giữ tỷ lệ nhỏ | Cần search breadth/iterative scan phù hợp | Có thể tăng probes và kiểm tra số list được dò |
| Partition nhỏ | Cân nhắc exact scan nếu graph không mang lại lợi ích | Tránh tạo quá nhiều list so với dữ liệu |
| Partition lớn | Tuning ef_search và index memory | Tuning list count/probes theo phân bố vector |
| Dữ liệu cập nhật thường xuyên | Theo dõi graph/index maintenance | Theo dõi drift và nhu cầu rebuild |
| Yêu cầu recall cao | Tăng search effort và benchmark | Tăng probes hoặc so sánh exact baseline |

Các tham số cụ thể và khả năng filter/iterative scan phụ thuộc phiên bản pgvector hoặc backend. Không sao chép cấu hình từ một workload khác mà không đo lại.

## 9. Metadata index và vector index giải quyết hai vấn đề khác nhau

Vector index giúp tìm vector gần query. Metadata index giúp tìm document theo điều kiện thuộc tính. Hai loại index có thể bổ trợ nhau.

### 9.1. B-tree cho cột filter phổ biến

Nếu tenant_id là cột riêng:

~~~sql
CREATE INDEX knowledge_vectors_tenant_idx
ON knowledge_vectors (tenant_id);
~~~

B-tree phù hợp với phép so sánh bằng và range trên các kiểu dữ liệu được hỗ trợ. Nếu query có partition key, partition pruning có thể loại partition trước; B-tree trong partition có thể tiếp tục thu hẹp row.

### 9.2. Index cho JSONB metadata

Nếu schema dùng JSONB:

~~~sql
CREATE INDEX knowledge_vectors_metadata_gin
ON knowledge_vectors
USING gin (metadata jsonb_path_ops);
~~~

GIN với jsonb_path_ops phù hợp một số truy vấn containment như @>. Không phải mọi toán tử JSON hoặc biểu thức do adapter phát ra đều dùng được index này. Với một field thường xuyên lọc bằng phép so sánh, expression index có thể phù hợp:

~~~sql
CREATE INDEX knowledge_vectors_status_idx
ON knowledge_vectors ((metadata ->> 'status'));
~~~

Nếu metadata column của adapter là JSON thay vì JSONB, không thể áp dụng nguyên trạng GIN jsonb_path_ops. Cần xác minh DDL và loại cột thật trước khi tạo index hoặc thiết kế custom schema.

### 9.3. Tránh index tràn lan

Mỗi index làm tăng dung lượng và chi phí ghi/update/delete. Chỉ tạo index cho filter có tần suất và lợi ích rõ ràng. Dùng EXPLAIN (ANALYZE, BUFFERS) để kiểm tra index có được sử dụng hay không.

## 10. Partition fan-out và hợp nhất kết quả

Nếu một query không chỉ rõ một partition key mà phải tìm trên nhiều partition, hệ thống có thể chạy truy vấn trên nhiều partition rồi hợp nhất kết quả.

Ví dụ query tìm trên ba vùng:

~~~text
Query
  -> Search partition A: lấy candidate
  -> Search partition B: lấy candidate
  -> Search partition C: lấy candidate
  -> Merge theo distance/score
  -> Chọn global topK
~~~

Các vấn đề cần tính đến:

- Latency có thể phụ thuộc partition chậm nhất nếu fan-out song song.
- Cần lấy đủ candidate từ từng partition để global topK không bị thiếu.
- Mỗi partition có thể có phân bố vector và ANN quality khác nhau.
- Score/distance phải cùng metric và cùng quy ước để merge.
- Filter và quyền phải được áp dụng nhất quán ở mọi partition.

Nếu mỗi partition chỉ trả về một số candidate quá nhỏ, global merge có thể không nhận được document nằm gần nhất trong một partition nhưng bị ANN bỏ sót cục bộ. Cần benchmark cả recall toàn cục sau merge, không chỉ recall từng partition.

## 11. Bảo mật tenant và ACL khi filter hoặc partition

Partitioning có thể hỗ trợ cách ly dữ liệu, nhưng tự nó không phải authorization policy. Nếu ứng dụng truy vấn parent table mà không có điều kiện tenant, PostgreSQL có thể truy cập nhiều partition.

Nguyên tắc:

1. Tenant ID và ACL phải lấy từ identity đã xác thực ở server.
2. Query phải có điều kiện partition key và filter quyền cần thiết.
3. Không tin tenant ID hoặc filter expression tùy ý từ request body.
4. RLS (Row-Level Security), schema/role riêng hoặc partition riêng có thể là lớp bảo vệ bổ sung tùy kiến trúc.
5. Mọi thao tác lấy chunk lân cận, parent document hoặc nội dung nguồn phải áp dụng cùng quyền.
6. Không post-filter dữ liệu ngoài tenant ở Java sau khi đã đọc khỏi database.

Nếu dùng Row-Level Security, cần kiểm tra role mà connection pool sử dụng, cách set tenant context và nguy cơ context bị giữ lại giữa các connection được tái sử dụng. RLS phải được kiểm thử như một ranh giới bảo mật độc lập.

## 12. Đo chất lượng ANN trong tập đã lọc

Exact baseline phải dùng cùng tập document đủ điều kiện, cùng query vector và cùng metric. Không so sánh ANN có tenant filter với exact topK trên toàn corpus.

Gọi:

- \(G_K^F\): topK exact trong tập thỏa filter F.
- \(A_K^F\): kết quả ANN trong cùng tập filter F.

Filtered Recall@K:

\[
Recall@K_F = \frac{|A_K^F \cap G_K^F|}{|G_K^F|}
\]

Nếu tập đủ điều kiện có ít hơn K document, mẫu số là số kết quả exact thực tế. Khi đó cần báo thêm result_count và fill rate để không nhầm thiếu dữ liệu với ANN underfill.

### 12.1. Metric nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| Filtered Recall@K | ANN tìm lại bao nhiêu kết quả exact trong tập đủ điều kiện |
| Precision@K | Tỷ lệ kết quả đầu thực sự liên quan và hợp lệ |
| Fill rate | Số kết quả thực tế chia cho K |
| Candidate rejection ratio | Tỷ lệ candidate bị filter loại |
| p50/p95/p99 latency | Độ trễ truy xuất |
| Candidate count | Số vector/document được khám phá hoặc xử lý |
| Partition fan-out | Số partition tham gia một query |
| Index size | Dung lượng vector index và metadata index |
| Build/maintenance time | Thời gian tạo, cập nhật và bảo trì index |

Filtered Recall@K đánh giá ANN so với exact. Precision và relevance labels đánh giá chất lượng nội dung. Hai loại đánh giá không thay thế nhau.

### 12.2. Ma trận benchmark

Tối thiểu nên có các trường hợp:

| Trường hợp | Tỷ lệ giữ lại | Mục tiêu |
|---|---:|---|
| Không filter | 100% | Baseline toàn corpus |
| Filter phổ biến | Cao | Đo overhead filter nhẹ |
| Filter trung bình | Khoảng 10–50% | Đo tác động lên candidate |
| Filter rất chọn lọc | Dưới 1–5% | Đo underfill và recall khi candidate bị loại nhiều |
| Tenant nhỏ | Rất thấp | So sánh partition pruning với ANN toàn cục |
| Partition lệch | Không đồng đều | Phát hiện partition lớn gây bottleneck |
| Query không có kết quả | 0% eligible | Xác nhận hệ thống trả rỗng an toàn |

Các tỷ lệ chỉ là nhóm thử nghiệm minh họa. Chọn mức filter theo phân bố thực tế của corpus.

### 12.3. Benchmark công bằng

Giữ cố định:

- Cùng embedding model/version và query vector.
- Cùng corpus snapshot và vector dimension.
- Cùng metric và normalization.
- Cùng filter, tenant context và tập ground truth.
- Cùng K.
- Cùng hạ tầng hoặc ghi rõ khác biệt phần cứng.

So sánh ít nhất ba cấu hình:

1. Exact search trong tập đủ điều kiện.
2. ANN có filter nhưng không partition.
3. ANN với partition pruning hoặc partition-local index.

Đo cả latency và recall sau khi merge partition. Nếu dùng over-fetch hoặc iterative scan, ghi rõ candidate budget và tham số.

## 13. Quy trình thiết kế filter và partitioning

1. **Phân loại filter:** tách điều kiện bảo mật bắt buộc khỏi điều kiện hiển thị.
2. **Đo phân bố metadata:** tỷ lệ giữ lại, cardinality, skew và tần suất truy vấn.
3. **Chọn filter execution:** pre-filter, filter-aware ANN hoặc post-filter có giới hạn tùy backend.
4. **Xác định partition key:** chọn thuộc tính thường xuất hiện trong query và có cardinality vận hành được.
5. **Thiết kế partition size:** tránh partition quá nhỏ, quá lớn hoặc lệch nghiêm trọng.
6. **Tạo index phù hợp:** vector index cho ANN, B-tree/GIN/expression index cho metadata khi có lợi.
7. **Đảm bảo query có partition key:** xác nhận planner thực hiện partition pruning.
8. **Tạo exact ground truth:** dùng cùng filter và corpus snapshot.
9. **Benchmark ANN:** đo filtered recall, fill rate, latency, candidate count và partition fan-out.
10. **Tuning:** điều chỉnh ef_search, probes, iterative scan, over-fetch hoặc partition layout.
11. **Kiểm thử bảo mật:** xác minh tenant/ACL không thể truy cập chéo.
12. **Theo dõi vận hành:** giám sát skew, index growth, vacuum/analyze, query plan và recall drift.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ filterExpression luôn là pre-filter vật lý | Đánh giá sai recall và hiệu năng | Kiểm tra adapter, query plan và benchmark |
| Lấy topK rồi post-filter | Kết quả cuối có thể thiếu | Dùng pre-filter hoặc candidate expansion có giới hạn |
| Tăng over-fetch vô hạn | Tăng latency, payload và bộ nhớ | Đặt candidate cap, đo tỷ lệ phù hợp |
| Partition theo mọi tenant | Quá nhiều partition/index nhỏ | Dùng bucket hoặc tách tenant lớn có chọn lọc |
| Partition key không có trong query | Không pruning được partition | Đưa key vào query và kiểm tra EXPLAIN |
| Lưu partition key chỉ trong JSON metadata | Query không ánh xạ sang cột partition key | Dùng cột riêng hoặc custom adapter/query |
| Partition bị lệch dữ liệu | Một partition vẫn là bottleneck | Theo dõi vector count và phân bố query |
| IVFFlat partition quá nhỏ | Centroid/list không ổn định | Điều chỉnh list count hoặc dùng exact/HNSW phù hợp |
| Chỉ đo recall toàn corpus | Che giấu underfill trong tenant nhỏ | Đo filtered Recall@K theo từng nhóm filter |
| Merge partition theo score khác metric | Xếp hạng global sai | Chuẩn hóa metric và quy ước distance |
| Post-filter tenant trong Java | Dữ liệu ngoài quyền đã vào ứng dụng | Enforce filter ở database/partition/RLS |
| Chỉ nhìn latency trung bình | Bỏ qua tail latency | Đo p50/p95/p99 và concurrency |

## 15. Checklist production

- [ ] Đã phân loại filter bảo mật và filter hiển thị.
- [ ] Đã xác minh semantics pre-filter/post-filter của adapter/backend.
- [ ] Đã đo tỷ lệ giữ lại của từng metadata filter quan trọng.
- [ ] Có exact ground truth trong cùng tập filter.
- [ ] Đã đo filtered Recall@K, Precision@K và fill rate.
- [ ] Có candidate cap nếu dùng over-fetch.
- [ ] Partition key xuất hiện trong query và đã xác minh partition pruning.
- [ ] Partition size và skew được theo dõi.
- [ ] Mỗi partition có vector index phù hợp hoặc được chọn exact scan khi hợp lý.
- [ ] Metadata index được tạo theo kiểu cột và toán tử thực tế.
- [ ] Partition fan-out và global merge được benchmark.
- [ ] Tenant/ACL được enforce ở ranh giới dữ liệu, không chỉ post-filter ở ứng dụng.
- [ ] Query plan được kiểm tra bằng EXPLAIN (ANALYZE, BUFFERS).
- [ ] Đo p50/p95/p99, candidate count, index size và maintenance time.
- [ ] Có kiểm thử tenant nhỏ, filter rất chọn lọc, partition lệch và truy vấn không kết quả.

## 16. Ghi nhớ

- Metadata filter có thể làm ANN thiếu candidate nếu filter được áp dụng sau khi tập candidate đã bị giới hạn.
- Filter selectivity cần được mô tả rõ bằng tỷ lệ vector được giữ lại; tỷ lệ toàn corpus không luôn phản ánh tỷ lệ trong vùng lân cận query.
- Pre-filter giúp tìm topK trong tập đủ điều kiện; post-filter có thể underfill và cần over-fetch có giới hạn nếu phù hợp.
- Partition pruning giảm phạm vi dữ liệu khi query chứa partition key; metadata nằm trong JSON không tự động bảo đảm pruning.
- Partition quá nhiều, quá nhỏ hoặc lệch dữ liệu có thể làm tăng chi phí quản trị và giảm hiệu quả ANN.
- HNSW search breadth, IVFFlat probes và iterative scan ảnh hưởng candidate exploration; cần tuning theo filter và partition.
- Vector index và metadata index giải quyết hai phần khác nhau của truy vấn.
- Exact ground truth phải dùng cùng query vector, metric, corpus snapshot và filter để tính filtered Recall@K.
- Tenant và ACL phải được enforce tại ranh giới dữ liệu đáng tin cậy.

Metadata filter và partitioning cần được thiết kế cùng chiến lược ANN. Khi đo đúng tập đủ điều kiện, xác nhận partition pruning và benchmark recall sau filter, nhóm phát triển có thể chọn cách tổ chức dữ liệu giúp truy xuất đủ kết quả, giữ độ trễ trong ngân sách và bảo vệ đúng phạm vi truy cập.

## Tài liệu tham khảo

- pgvector – Filtering và iterative index scans: https://github.com/pgvector/pgvector
- PostgreSQL – Table Partitioning: https://www.postgresql.org/docs/current/ddl-partitioning.html
- PostgreSQL – EXPLAIN: https://www.postgresql.org/docs/current/sql-explain.html
- Spring AI – Vector Store API: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
