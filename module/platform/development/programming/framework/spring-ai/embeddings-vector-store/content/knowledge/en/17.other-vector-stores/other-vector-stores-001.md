# Tiêu chí chọn kho vector theo quy mô, dữ liệu, vận hành và khả năng lọc

Khi xây dựng ứng dụng Spring AI, VectorStore là thành phần lưu embedding và cung cấp khả năng tìm kiếm các Document gần với câu truy vấn. Lựa chọn kho vector ảnh hưởng trực tiếp đến chất lượng retrieval, độ trễ, khả năng lọc metadata, chi phí vận hành và cách hệ thống mở rộng khi dữ liệu tăng.

Không có một kho vector phù hợp cho mọi hệ thống. Một ứng dụng nội bộ có vài nghìn đoạn tài liệu và đã vận hành PostgreSQL có thể chọn PGvector để tận dụng SQL, transaction và hạ tầng hiện có. Một hệ thống cần tìm kiếm hàng trăm triệu vector, ghi liên tục và mở rộng độc lập có thể cần vector database chuyên dụng. Nếu dữ liệu cần tìm kiếm kết hợp văn bản, bộ lọc và vector, search engine hỗ trợ hybrid search có thể phù hợp hơn. Dịch vụ managed giảm gánh nặng quản trị nhưng cần đánh giá chi phí, giới hạn dịch vụ và khả năng phụ thuộc nhà cung cấp.

Bài viết đưa ra một khung lựa chọn dựa trên quy mô, loại dữ liệu, workload, filter, vận hành, bảo mật và chi phí; giới thiệu các nhóm giải pháp phổ biến; và trình bày cách đánh giá chúng trong ứng dụng Spring AI thông qua abstraction VectorStore.

## 1. Vai trò của VectorStore trong kiến trúc Spring AI

Trong pipeline RAG, ứng dụng thường trích xuất tài liệu thành Document, chia thành chunk, tạo embedding rồi lưu vào VectorStore. Khi người dùng gửi câu hỏi, hệ thống tạo query embedding và tìm các Document có vector gần với vector truy vấn.

~~~text
                    Ingestion
Nguồn tài liệu -> Reader -> Chunking -> EmbeddingModel
                                           |
                                           v
                                        VectorStore
                                           |
                                           v
                                       Vector Index

                     Retrieval
Người dùng -> Query -> EmbeddingModel -> VectorStore Search
                                           |
                                    Metadata Filter
                                           |
                                      Top-k Results
                                           |
                                      Reranking
                                           |
                                     Context / RAG
~~~

VectorStore không chỉ là nơi chứa vector. Một lựa chọn thực tế cần xem xét:

- Cách lưu vector, nội dung Document và metadata.
- Metric khoảng cách và loại vector được hỗ trợ.
- Index tìm kiếm exact hoặc approximate nearest neighbor (ANN).
- Filter metadata và cách kết hợp filter với vector search.
- Hybrid search giữa vector và từ khóa.
- Throughput khi ingest và khi truy vấn.
- Độ trễ p50, p95, p99 dưới tải đồng thời.
- Tính sẵn sàng, backup, restore, replication và scaling.
- Bảo mật, tenant isolation và quyền truy cập.
- Chi phí lưu trữ, compute, network và vận hành.

Trong Spring AI, interface VectorStore giúp tầng nghiệp vụ sử dụng các thao tác chung như add, similarity search và delete. Mỗi provider có module tích hợp và khả năng riêng. Abstraction giúp giảm phụ thuộc trực tiếp vào API backend, nhưng không làm mọi backend có cùng semantics hoặc cùng tính năng.

## 2. Bắt đầu từ workload, không bắt đầu từ tên sản phẩm

Trước khi so sánh nhà cung cấp, cần mô tả hệ thống sẽ làm gì. Một bảng workload ngắn giúp loại bỏ những lựa chọn không phù hợp.

### 2.1. Quy mô dữ liệu

Ước lượng các chỉ số:

- Số tài liệu nguồn.
- Số chunk/vector hiện tại.
- Số vector dự kiến sau 6, 12 và 24 tháng.
- Số chiều embedding.
- Kích thước nội dung và metadata trung bình.
- Tốc độ tăng dữ liệu mỗi ngày.
- Tỷ lệ cập nhật và xóa.
- Số tenant, collection hoặc namespace.

Không nên chỉ dùng số tài liệu nguồn. Một tài liệu PDF có thể tạo hàng trăm chunk; một bản ghi FAQ có thể chỉ tạo một vector. Dung lượng và chi phí phụ thuộc nhiều vào số vector, dimension, metadata, index và bản sao dữ liệu.

Có thể ước lượng dung lượng vector thô:

\[
M_{\text{raw}} \approx N \times D \times B
\]

Trong đó:

- \(N\): số vector.
- \(D\): số chiều mỗi vector.
- \(B\): số byte cho mỗi phần tử, ví dụ 4 byte với float32.

Đây chỉ là dung lượng phần giá trị vector. Tổng dung lượng còn có nội dung, metadata, ID, index, WAL, replication và overhead của backend.

### 2.2. Workload ghi và đọc

Phân loại hệ thống theo hoạt động chính:

| Workload | Đặc điểm cần quan tâm |
|---|---|
| Batch ingestion ban đầu | Ghi nhiều vector trong thời gian ngắn, index build và WAL |
| Incremental ingestion | Ghi liên tục khi tài liệu mới hoặc thay đổi xuất hiện |
| Query-heavy | QPS cao, cần p95/p99 thấp |
| Mixed read/write | Search phải ổn định trong khi ingest |
| Update/delete-heavy | Cần xóa revision cũ, cập nhật metadata và duy trì index |
| Multi-tenant | Nhiều phạm vi dữ liệu, filter và yêu cầu cô lập |

Một kho tối ưu cho batch ingestion có thể không phải lựa chọn tốt nhất cho query latency. Tương tự, một backend có tốc độ truy vấn cao ở tải thấp có thể suy giảm mạnh khi nhiều writer cập nhật index cùng lúc.

### 2.3. Đặc điểm truy vấn

Ghi lại loại câu hỏi thực tế:

- Tìm đoạn có ý nghĩa gần với câu hỏi.
- Tìm theo mã, tên class, ID, số hiệu hoặc từ khóa chính xác.
- Tìm theo tenant, quyền truy cập, loại tài liệu hoặc phiên bản.
- Kết hợp điều kiện ngày tháng, trạng thái và phạm vi hiệu lực.
- Tìm kiếm kết hợp vector và full-text.
- Tìm trong nhiều collection hoặc namespace.
- Lấy nhiều đoạn có liên quan nhưng tránh trùng lặp.
- Truy vấn đa phương thức như văn bản, ảnh hoặc dữ liệu có cấu trúc nếu ứng dụng cần.

Nếu người dùng thường tìm tên API, mã lỗi, số hợp đồng hoặc mã sản phẩm, vector similarity đơn thuần có thể không đủ. Cần kiểm tra khả năng kết hợp lexical search, exact match và vector search.

## 3. Các nhóm kho vector phổ biến

Có thể chia các lựa chọn thành bốn nhóm kiến trúc chính. Các sản phẩm nêu dưới đây là ví dụ đại diện; tính năng, phiên bản và module tích hợp Spring AI cần được kiểm tra theo release cụ thể.

### 3.1. Vector extension trong relational database

Ví dụ: PostgreSQL với PGvector.

Đặc điểm:

- Vector nằm cùng hệ quản trị quan hệ với dữ liệu nghiệp vụ.
- Có thể kết hợp SQL, transaction, join và filter metadata.
- Dễ tận dụng backup, replication, monitoring và kỹ năng DBA sẵn có.
- Phù hợp khi hệ thống đã dùng PostgreSQL và quy mô vector còn nằm trong khả năng vận hành của database.
- Có thể dùng exact search hoặc ANN index tùy cấu hình và extension.

Điểm cần cân nhắc:

- Vector workload cạnh tranh CPU, memory, I/O và connection với workload SQL khác.
- Cần quản lý index, vacuum, WAL và dung lượng bảng.
- Việc scale vector search độc lập với relational workload có thể khó hơn một dịch vụ chuyên dụng.
- Filter phức tạp cần query plan và index phù hợp.
- Batch ingestion lớn có thể ảnh hưởng latency của giao dịch nghiệp vụ.

PGvector thường là lựa chọn hợp lý khi muốn giảm số hệ thống phải vận hành, cần tính nhất quán với dữ liệu quan hệ và đã có PostgreSQL trong kiến trúc.

### 3.2. Search engine có hỗ trợ vector

Ví dụ: Elasticsearch và OpenSearch.

Đặc điểm:

- Có nền tảng tìm kiếm văn bản, inverted index và vector search.
- Có thể kết hợp lexical relevance với vector similarity.
- Hỗ trợ filter trên nhiều trường dữ liệu và các kiểu truy vấn tìm kiếm.
- Phù hợp với hệ thống cần full-text, facets, ranking và vector trong cùng một search experience.

Điểm cần cân nhắc:

- Phải hiểu mapping, shard, replica, refresh và lifecycle index.
- Cấu hình vector index và filter có thể ảnh hưởng đến recall, latency và bộ nhớ.
- Chi phí cluster và quản trị shard có thể tăng khi dữ liệu lớn.
- Search engine có semantics scoring và filter riêng; không nên giả định threshold hoặc score có thể chuyển nguyên vẹn từ backend khác.

Nhóm này đáng xem xét khi ứng dụng cần cả tìm kiếm từ khóa và semantic search, đặc biệt khi người dùng cần tìm mã, tên riêng và cụm từ chính xác cùng với nội dung gần nghĩa.

### 3.3. Vector database chuyên dụng

Ví dụ: Qdrant, Milvus và Weaviate.

Đặc điểm thường gặp:

- Tập trung vào lưu trữ vector và nearest-neighbor search.
- Có các cấu trúc index và cơ chế tối ưu cho vector workload.
- Có thể hỗ trợ payload/metadata filtering, collection, partition hoặc multi-tenancy.
- Có các tùy chọn triển khai phân tán và mở rộng theo kiến trúc sản phẩm.

Điểm cần cân nhắc:

- Cần vận hành thêm một hệ thống ngoài database nghiệp vụ.
- Mỗi sản phẩm có semantics filter, consistency, replication và scaling riêng.
- Cần hiểu giới hạn dimension, loại vector, index và cách cập nhật dữ liệu.
- Cần lập kế hoạch backup, restore, upgrade, monitoring và capacity.
- Chất lượng filter kết hợp ANN cần được benchmark với dữ liệu thật.

Nhóm này phù hợp khi vector search là một workload trọng yếu, cần kiểm soát sâu về index, scale và hiệu năng, hoặc muốn tách tài nguyên vector khỏi database giao dịch.

### 3.4. Dịch vụ vector managed

Ví dụ: Pinecone và các dịch vụ vector/search được cung cấp bởi cloud provider.

Đặc điểm:

- Nhà cung cấp quản lý một phần hoặc phần lớn hạ tầng.
- Có thể giảm công việc cài đặt, nâng cấp, backup và vận hành cluster.
- Có thể cung cấp scaling, availability và monitoring theo gói dịch vụ.
- Thường có API, quota, pricing model và giới hạn riêng.

Điểm cần cân nhắc:

- Chi phí theo dung lượng, compute, request, throughput hoặc tier.
- Data egress, network region và độ trễ tới ứng dụng.
- Giới hạn số vector, dimension, payload, namespace hoặc query.
- Khả năng export dữ liệu và chuyển sang nhà cung cấp khác.
- Phụ thuộc API, tính năng và chính sách của vendor.
- Yêu cầu về data residency, compliance và hợp đồng dịch vụ.

Managed service phù hợp khi đội ngũ muốn giảm gánh nặng vận hành database và chấp nhận mô hình chi phí, giới hạn cùng mức phụ thuộc nhà cung cấp.

### 3.5. Redis và các hệ thống có khả năng lưu vector

Redis có thể cung cấp vector search trong hệ sinh thái Redis Stack hoặc dịch vụ tương ứng. Nhóm này đáng cân nhắc khi ứng dụng đã dùng Redis cho cache, dữ liệu realtime hoặc search nhẹ.

Cần đánh giá:

- Bộ nhớ là thành phần chi phí lớn hay không.
- Dataset có vừa ngân sách memory và replication không.
- Persistence và durability có đáp ứng yêu cầu không.
- Filter, index và query syntax có phù hợp không.
- Vector workload có cạnh tranh với cache hoặc session workload không.

Không nên chọn một hệ thống chỉ vì nó đã tồn tại trong kiến trúc. Việc thêm vector vào Redis có thể ảnh hưởng đến workload cache nếu không tách tài nguyên hoặc đặt giới hạn phù hợp.

## 4. Ma trận so sánh theo tiêu chí

Bảng sau mô tả xu hướng kiến trúc, không phải bảng xếp hạng sản phẩm. Kết quả thực tế phụ thuộc phiên bản, cấu hình, dữ liệu và workload.

| Tiêu chí | Relational + vector extension | Search engine | Vector DB chuyên dụng | Managed vector service |
|---|---|---|---|---|
| Tích hợp SQL/transaction | Mạnh | Hạn chế theo mô hình search | Tùy sản phẩm | Tùy dịch vụ |
| Full-text search | Có full-text search của PostgreSQL; có thể kết hợp SQL/tsvector | Thường là thế mạnh | Có thể có, tùy sản phẩm | Tùy dịch vụ |
| Vector index | Extension cung cấp | Có | Là trọng tâm | Là trọng tâm |
| Metadata filter | SQL/JSON và index | Query/filter search | Payload filter | API filter riêng |
| Scale vector độc lập | Có giới hạn theo database | Qua shard/cluster | Thường là mục tiêu chính | Theo tier/service |
| Vận hành | Tận dụng DBA hiện có | Cần vận hành search cluster | Cần vận hành vector cluster | Vendor quản lý nhiều phần |
| Backup/restore | Theo database | Theo snapshot/index lifecycle | Theo sản phẩm | Theo gói dịch vụ |
| Chi phí | Hạ tầng DB và index | Cluster, shard, storage | Node, memory, storage | Pricing theo dịch vụ |
| Phù hợp | SQL + vector, quy mô vừa | Hybrid lexical/vector | Vector search trọng yếu | Muốn giảm vận hành |

Không có cột nào luôn tốt nhất. Chọn theo các yêu cầu bắt buộc trước, sau đó benchmark những ứng viên còn lại.

## 5. Đánh giá theo quy mô và khả năng mở rộng

### 5.1. Quy mô nhỏ

Đặc điểm:

- Ít Document và số vector có giới hạn.
- QPS thấp hoặc vừa.
- Ít writer đồng thời.
- Chưa cần cluster vector độc lập.
- Đội ngũ nhỏ, muốn đơn giản hóa vận hành.

Lựa chọn có thể xem xét:

- SimpleVectorStore cho demo, test hoặc dữ liệu tạm trong một tiến trình.
- PGvector nếu ứng dụng đã có PostgreSQL và cần dữ liệu bền vững.
- Một dịch vụ managed nhỏ nếu không muốn vận hành database.

SimpleVectorStore là store trong bộ nhớ, không nên coi là database production cho dữ liệu cần tồn tại qua restart hoặc chia sẻ giữa nhiều instance.

### 5.2. Quy mô trung bình

Đặc điểm:

- Số vector tăng đều.
- Có query đồng thời và ingestion định kỳ.
- Cần filter metadata đáng tin cậy.
- Có yêu cầu backup/restore và monitoring.
- Cần kiểm soát chi phí.

PGvector, search engine hoặc vector DB chuyên dụng đều có thể phù hợp. Quyết định nên dựa trên query pattern, filter, index, tải đọc/ghi và năng lực vận hành.

Nếu dữ liệu nghiệp vụ đã nằm trong PostgreSQL, việc giữ vector trong cùng database có thể giảm độ phức tạp tích hợp. Nếu ứng dụng cần hybrid search nhiều và ranking văn bản phức tạp, search engine có thể có lợi thế.

### 5.3. Quy mô lớn hoặc tăng trưởng nhanh

Đặc điểm:

- Số vector lớn và tăng nhanh.
- QPS cao, p95/p99 là yêu cầu quan trọng.
- Nhiều ingestion worker.
- Cần scale ngang hoặc tách workload.
- Có yêu cầu HA, disaster recovery và multi-region.
- Cần kiểm soát index build, compaction và data lifecycle.

Lúc này cần benchmark vector DB hoặc managed service chuyên dụng, đồng thời so sánh với khả năng mở rộng của search engine và PostgreSQL đã được tối ưu.

Không nên đặt một ngưỡng số vector cố định để kết luận phải chuyển backend. Một triệu vector nhỏ, dimension thấp và query ít khác hoàn toàn một triệu vector lớn, metadata nặng và QPS cao. Cần xét cả dimension, index, filter selectivity, concurrency, update rate và phần cứng.

### 5.4. Ước lượng tăng trưởng

Một mô hình đơn giản:

\[
N_{\text{future}} =
N_{\text{current}} +
G_{\text{daily}} \times T
\]

Trong đó:

- \(N_{\text{current}}\): số vector hiện tại.
- \(G_{\text{daily}}\): số vector tăng trung bình mỗi ngày.
- \(T\): số ngày dự báo.

Nếu có xóa hoặc thay revision, cần trừ số vector được loại bỏ và tính phần dữ liệu cũ còn giữ theo retention policy.

Dự báo nên có ít nhất ba kịch bản: thấp, cơ sở và cao. Đừng chỉ dùng số trung bình nếu ingestion có các đợt tăng đột biến.

## 6. Đánh giá theo loại dữ liệu

### 6.1. Văn bản thuần và tài liệu kỹ thuật

Cần xem:

- Nội dung có nhiều heading, bảng, code và cấu trúc không?
- Câu hỏi thường theo ngữ nghĩa hay exact keyword?
- Có cần tìm tên class, method, package, error code?
- Có cần highlight đoạn văn và citation về trang/section?
- Có nhiều ngôn ngữ hay không?

Với tài liệu kỹ thuật, hybrid search thường đáng thử vì tên API, version và mã lỗi có ý nghĩa chính xác. Vector search giúp tìm câu diễn đạt khác; lexical search giúp bắt chuỗi định danh.

### 6.2. Metadata nhiều và filter phức tạp

Ví dụ Document có:

~~~text
tenantId
department
documentType
language
version
effectiveDate
status
classification
sourceSystem
projectId
~~~

Cần kiểm tra backend hỗ trợ:

- Equality và range filter.
- AND/OR/NOT và biểu thức lồng.
- Filter trên chuỗi, số, boolean, timestamp.
- Array, nested object hoặc JSON.
- Filter kết hợp với ANN search.
- Index riêng cho metadata thường dùng.
- Số lượng giá trị khác nhau (cardinality) lớn.
- Filter trên nhiều tenant và phạm vi quyền.

Nếu filter là yêu cầu bắt buộc, không chỉ kiểm tra cú pháp. Cần đo recall và latency khi filter có độ chọn lọc thấp, trung bình và cao.

### 6.3. Code, log và dữ liệu định danh

Code và log thường có nhiều chuỗi cần khớp chính xác như:

- Tên class và method.
- Stack trace.
- Error code.
- Request ID và trace ID.
- Version, timestamp và số liệu.

Vector similarity có thể giúp tìm lỗi có cách diễn đạt tương tự, nhưng exact search và filter có thể cần thiết hơn để định vị một ID hoặc mã lỗi cụ thể. Hãy kiểm tra khả năng hybrid search hoặc truy vấn nhiều bước.

### 6.4. Dữ liệu đa phương thức

Nếu ứng dụng cần ảnh, audio, video hoặc vector nhiều modality, phải kiểm tra:

- Loại vector được lưu và cách phân biệt modality.
- Dimension và model tương ứng.
- Có hỗ trợ nhiều vector trên một bản ghi không.
- Có filter theo modality hoặc source type không.
- Có thể truy vấn chéo modality không.
- Payload và kích thước metadata có giới hạn không.

Không nên chọn backend chỉ dựa trên hỗ trợ dense text embedding nếu roadmap cần multi-vector hoặc multimodal retrieval.

## 7. Khả năng filter metadata là tiêu chí kiến trúc

### 7.1. Filter trước và sau vector search

Filter có thể được áp dụng trước, trong hoặc sau bước tìm kiếm vector tùy backend và index.

- **Pre-filter:** giới hạn tập dữ liệu theo metadata trước hoặc trong quá trình tìm kiếm. Có thể giữ kết quả trong phạm vi cần thiết, nhưng hiệu năng phụ thuộc cách index kết hợp filter.
- **Post-filter:** lấy candidate theo vector trước rồi lọc metadata. Có thể cần lấy nhiều candidate hơn vì một phần kết quả sẽ bị loại.
- **Integrated filter:** index/search engine tối ưu việc kết hợp vector với điều kiện metadata theo cơ chế riêng.

Không phải backend nào cũng có cùng semantics. Với ANN, filter có thể ảnh hưởng đến recall vì thuật toán tìm kiếm gần đúng trong không gian vector và cách áp dụng filter có thể làm thay đổi tập candidate.

### 7.2. Selectivity của filter

Selectivity là tỷ lệ bản ghi còn lại sau khi áp dụng điều kiện.

Ví dụ:

- Filter language=vi có thể giữ 70% corpus.
- Filter tenantId=tenant-01 có thể giữ 5%.
- Filter status=active và version=latest có thể giữ 1%.

Một backend chạy tốt với filter rộng có thể chậm hoặc trả thiếu kết quả khi filter rất hẹp. Benchmark cần có cả filter phổ biến và trường hợp hiếm.

### 7.3. Filter và bảo mật

Nếu dữ liệu được phân quyền, filter phải được tạo từ danh tính đã xác thực và chính sách server-side.

Ví dụ một request nội bộ có thể cần:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(userQuery)
    .topK(10)
    .filterExpression(
        "tenantId == 'tenant-01' && status == 'active'"
    )
    .build();
~~~

Đây là ví dụ biểu thức minh họa. tenantId và quyền truy cập thực tế phải được lấy từ security context hoặc policy engine, không tin trực tiếp giá trị client gửi lên.

Metadata filter không tự thay thế authorization. Cần bảo đảm:

- Filter được áp dụng cho mọi đường truy vấn.
- Không có API phụ bỏ qua filter.
- Citation và source lookup cũng kiểm tra quyền.
- Không trả metadata của tenant khác.
- Cache retrieval có key bao gồm phạm vi quyền phù hợp.

### 7.4. Kiểm tra filter khi dữ liệu lớn

Tạo tập test với các mức selectivity khác nhau và đo:

- p50/p95/p99 latency.
- Recall@k sau filter.
- Số candidate được xét.
- Số kết quả cuối.
- CPU và memory.
- Ảnh hưởng của filter lên ANN index.
- Hành vi khi metadata có giá trị thiếu hoặc sai kiểu.

Nếu filter là chức năng cốt lõi, hãy đưa nó vào tiêu chí bắt buộc trước khi chọn sản phẩm.

## 8. Metric, dimension và index

### 8.1. Metric similarity

Các metric thường gặp:

| Metric | Cách hiểu | Khi cần kiểm tra |
|---|---|---|
| Cosine similarity/distance | So sánh hướng của vector | Model hoặc pipeline thường dùng cosine |
| Dot product / inner product | Tích vô hướng | Model được huấn luyện hoặc cấu hình cho inner product |
| Euclidean/L2 distance | Khoảng cách hình học | Model và yêu cầu ranking dùng L2 |

Score cao hay thấp phụ thuộc metric và cách backend biểu diễn distance. Không chuyển một similarity threshold từ backend này sang backend khác mà không hiệu chỉnh.

### 8.2. Dimension và kiểu vector

Kiểm tra:

- Dimension tối đa mà backend hỗ trợ.
- Kiểu số float32, float16, binary hoặc quantized nếu có.
- Có hỗ trợ sparse vector không.
- Có hỗ trợ nhiều vector field trên cùng một record không.
- Giới hạn payload và kích thước metadata.
- Có cần chuẩn hóa vector trước khi lưu không.

Dimension phải tương thích với EmbeddingModel. Khi đổi model hoặc dimension, thường cần tạo index mới hoặc re-embed dữ liệu.

### 8.3. ANN index và trade-off

Các backend có thể cung cấp HNSW, IVF hoặc thuật toán ANN khác. Cần xem:

- Recall so với exact search.
- Build time.
- Insert/update/delete cost.
- Memory overhead.
- Index size.
- Query latency dưới tải.
- Khả năng filter kết hợp index.
- Thời gian rebuild và phục hồi index.

ANN giúp giảm lượng so sánh khi dữ liệu lớn, nhưng thường có trade-off giữa recall, latency và tài nguyên. Cần đo trên corpus và query đại diện thay vì chọn index theo benchmark của nhà cung cấp.

## 9. Hybrid search và reranking

Nếu query có cả từ khóa chính xác và ý nghĩa ngữ nghĩa, hybrid search có thể cải thiện retrieval.

Ví dụ người dùng hỏi:

~~~text
Tại sao lỗi PGVEC-042 xuất hiện khi dimension là 1536?
~~~

Vector search có thể tìm tài liệu giải thích lỗi dimension. Lexical search giúp tìm đúng mã PGVEC-042. Kết hợp hai nguồn candidate có thể giúp kết quả tốt hơn.

Một luồng tham khảo:

~~~text
                  User Query
                      |
              +-------+-------+
              |               |
              v               v
        Dense Vector       Lexical Search
           Search            Search
              |               |
              +-------+-------+
                      |
                Candidate Merge
                      |
                 Deduplication
                      |
                   Reranker
                      |
                 Final Top-k
                      |
                   RAG Context
~~~

Khi so sánh backend, cần kiểm tra:

- Có hỗ trợ hybrid search native không?
- Có thể kết hợp BM25/lexical với dense vector không?
- Có hỗ trợ sparse vector hoặc learned sparse retrieval không?
- Có score fusion hoặc reranking không?
- Có thể áp dụng metadata filter xuyên suốt các nhánh không?

Nếu backend không hỗ trợ hybrid native, ứng dụng vẫn có thể chạy hai truy vấn riêng rồi hợp nhất candidate, nhưng phải tự xử lý score normalization, dedup và ranking.

## 10. Độ trễ, throughput và tính sẵn sàng

### 10.1. Độ trễ truy vấn

Đo p50, p95 và p99. Giá trị trung bình không thể hiện tốt các đợt query chậm.

Phân biệt:

- Query embedding latency.
- Network latency.
- Vector search latency.
- Metadata filter latency.
- Reranking latency.
- Context assembly latency.

Nếu chỉ đo tổng request, khó biết backend hay embedding provider là bottleneck.

### 10.2. Throughput

Đo riêng:

- Vector insert/second.
- Query/second.
- Update/delete throughput.
- Số batch ingest hoàn thành mỗi phút.
- Token hoặc Document xử lý mỗi giây.

Chạy tải hỗn hợp nếu production vừa ingest vừa phục vụ search. Một backend có write throughput cao khi không có query có thể ảnh hưởng mạnh đến latency khi có người dùng thật.

### 10.3. Availability và recovery

Đánh giá:

- Multi-node hoặc replication.
- Failover time.
- Snapshot/backup frequency.
- Restore time và điểm phục hồi dữ liệu (RPO).
- Thời gian khôi phục dịch vụ (RTO).
- Khả năng phục hồi index.
- Behavior khi một node hoặc zone mất kết nối.
- Data durability sau xác nhận ghi.

Đừng chỉ hỏi vendor có backup hay không. Hãy thử restore một bản backup và đo thời gian phục hồi trong môi trường tương tự production.

## 11. Vận hành và bảo mật

### 11.1. Self-hosted hay managed

| Yếu tố | Self-hosted | Managed |
|---|---|---|
| Cài đặt và nâng cấp | Đội ngũ tự chịu trách nhiệm | Vendor quản lý một phần |
| Tùy chỉnh cấu hình | Kiểm soát sâu hơn | Theo giới hạn dịch vụ |
| Backup/restore | Tự thiết kế và kiểm thử | Theo tính năng/gói dịch vụ |
| Capacity planning | Đội ngũ tự theo dõi | Có thể có autoscaling hoặc tier |
| Chi phí | Hạ tầng và nhân lực vận hành | Pricing theo dịch vụ và usage |
| Vendor dependency | Phụ thuộc dự án và hệ sinh thái | Có thể phụ thuộc API, format và contract |

Self-hosted phù hợp khi cần kiểm soát hạ tầng, dữ liệu và cấu hình; managed phù hợp khi giảm gánh nặng vận hành có giá trị hơn chi phí dịch vụ và mức phụ thuộc vendor.

### 11.2. Security và data governance

Cần đánh giá:

- Authentication và authorization.
- TLS in transit và encryption at rest.
- Secret rotation.
- Network isolation và private connectivity.
- Audit log.
- Tenant isolation.
- Data residency và retention.
- Xóa dữ liệu theo yêu cầu.
- Backup encryption và quyền truy cập backup.
- Compliance theo ngành và hợp đồng.

Vector embedding vẫn có thể tiết lộ thông tin về nội dung nguồn trong một số tình huống. Không nên coi việc chuyển văn bản thành vector là biện pháp ẩn danh dữ liệu.

### 11.3. Monitoring và alerting

Cần có dashboard cho:

- Query count và latency percentile.
- Insert/update/delete throughput.
- Error rate và timeout.
- Active connections hoặc client sessions.
- CPU, memory, disk và network.
- Index size và build status.
- Replication lag.
- Queue depth và ingestion backlog.
- Filter selectivity và số kết quả trả về.

Một backend khó quan sát sẽ làm việc điều tra lỗi và capacity planning trở nên tốn kém.

## 12. Chi phí tổng thể (Total Cost of Ownership)

Không so sánh chỉ theo giá mỗi GB hoặc mỗi triệu vector. Tổng chi phí có thể gồm:

\[
TCO =
C_{\text{compute}} +
C_{\text{storage}} +
C_{\text{network}} +
C_{\text{backup}} +
C_{\text{operations}} +
C_{\text{support}}
\]

Ngoài chi phí trực tiếp, cần tính:

- Thời gian DBA/SRE để vận hành.
- Thời gian nâng cấp và xử lý incident.
- Chi phí reindex khi đổi model hoặc metric.
- Chi phí backup và restore.
- Data egress khi chuyển dữ liệu.
- Chi phí tăng trưởng theo số vector và QPS.
- Chi phí do query latency hoặc downtime không đạt SLA.

Một managed service có đơn giá cao hơn có thể có TCO thấp hơn nếu giảm đáng kể nhân lực vận hành. Ngược lại, nếu workload nhỏ và đội ngũ đã có PostgreSQL, thêm một vector service có thể làm tăng cả chi phí và độ phức tạp.

## 13. Tích hợp với Spring AI

Spring AI cung cấp abstraction VectorStore để làm việc với nhiều backend. Mỗi tích hợp thường được cung cấp qua dependency hoặc starter tương ứng, cấu hình kết nối và các tùy chọn riêng.

Một service có thể phụ thuộc vào interface:

~~~java
@Service
public class SemanticSearchService {

    private final VectorStore vectorStore;

    public SemanticSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Tầng nghiệp vụ có thể dùng chung cách gọi cơ bản khi thay backend. Tuy nhiên, cần kiểm tra các điểm khác nhau:

- FilterExpression có hỗ trợ cùng cú pháp và toán tử không?
- Similarity score có cùng ý nghĩa không?
- Có hỗ trợ threshold không?
- Delete theo ID có cùng semantics không?
- Add có upsert hay insert behavior?
- Batch size và embedding batching được cấu hình ở đâu?
- Có native hybrid search hoặc reranking không?
- Metadata type và nested field được lưu ra sao?
- Có hỗ trợ collection/namespace và tenant isolation không?

Không nên giả định thay dependency là hoàn tất migration. Các tính năng backend-specific có thể cần adapter hoặc logic riêng.

### 13.1. Giữ cấu hình backend bên ngoài business logic

Ví dụ cấu hình theo môi trường:

~~~yaml
app:
  search:
    backend: pgvector
    top-k: 8
    default-language: vi
~~~

Ứng dụng có thể chọn cấu hình VectorStore bean theo profile hoặc điều kiện cấu hình. Nên tránh rải tên backend, endpoint hoặc filter syntax riêng trong nhiều service nghiệp vụ.

### 13.2. Tách capability khỏi abstraction chung

Có thể tạo interface ứng dụng cho tính năng nâng cao:

~~~java
public interface HybridSearchService {
    List<Document> search(String query, SearchContext context);
}
~~~

Nếu một backend có hybrid search native còn backend khác cần hợp nhất hai truy vấn, phần khác biệt có thể nằm trong adapter. Business service gọi capability của ứng dụng thay vì phụ thuộc trực tiếp vào API vendor.

Không nên cố ép mọi backend vào một abstraction quá nhỏ nếu điều đó làm mất các khả năng quan trọng. Hãy xác định tập capability tối thiểu cần có và kiểm tra từng provider.

### 13.3. Quản lý embedding model và dimension

Mỗi collection/index cần có thông tin:

- Embedding model ID và version.
- Dimension.
- Metric.
- Chunking pipeline version.
- Metadata schema version.
- Ngày tạo index.

Khi thay model hoặc dimension, không nên ghi vector mới vào cùng index nếu chúng không tương thích. Có thể tạo collection/index mới, re-embed dữ liệu, benchmark rồi chuyển traffic.

## 14. Ma trận quyết định mẫu

Bảng dưới đây là ví dụ cách chấm điểm cho một ứng dụng RAG tài liệu kỹ thuật. Trọng số phải được điều chỉnh theo yêu cầu thật.

| Tiêu chí | Trọng số mẫu | Câu hỏi đánh giá |
|---|---:|---|
| Retrieval quality | 25% | Recall@k, nDCG, hybrid và reranking |
| Filter/authorization | 20% | Filter phức tạp, tenant và ACL |
| Latency/throughput | 15% | p95/p99 và tải hỗn hợp |
| Operations/availability | 15% | Backup, restore, HA, monitoring |
| Cost/TCO | 15% | Hạ tầng, managed fee và nhân lực |
| Integration/migration | 10% | Spring AI support, API và export |

Ví dụ bảng đánh giá sau benchmark:

| Ứng viên | Retrieval | Filter | Latency | Ops | TCO | Integration |
|---|---:|---:|---:|---:|---:|---:|
| PGvector | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo |
| Search engine | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo |
| Vector DB | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo |
| Managed service | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo |

Có thể tính điểm có trọng số:

\[
Score_{\text{total}} =
\sum_{i=1}^{m} w_i \times score_i
\]

Trong đó tổng trọng số \(w_i\) bằng 1. Điểm số phải dựa trên kết quả thử nghiệm và tiêu chí được định nghĩa trước, không dựa trên cảm nhận hoặc quảng cáo.

Một số yêu cầu nên được coi là điều kiện bắt buộc thay vì cộng điểm, ví dụ data residency, tenant isolation, backup/restore hoặc filter ACL. Nếu ứng viên không đáp ứng một yêu cầu bắt buộc, không nên bù bằng điểm latency cao.

## 15. Quy trình benchmark trước khi quyết định

### Bước 1: Tạo corpus đại diện

Corpus nên gồm:

- Tài liệu ngắn và dài.
- Markdown, PDF, HTML, code và dữ liệu có cấu trúc.
- Nội dung tiếng Việt và tiếng Anh.
- Metadata nhiều kiểu dữ liệu.
- Bản cập nhật, bản trùng và tài liệu có version.
- Các trường hợp filter selectivity cao và thấp.

Giữ cố định extraction, chunking và embedding model khi so sánh backend.

### Bước 2: Chuẩn bị query và relevance labels

Tạo query theo nhóm:

- Câu hỏi ngữ nghĩa.
- Exact keyword, API name và error code.
- Query có filter.
- Query cần nhiều bằng chứng.
- Query đa ngôn ngữ.
- Query không có kết quả phù hợp.

Gán nhãn tài liệu hoặc vùng nội dung liên quan. Tập query nên tách khỏi dữ liệu dùng để tinh chỉnh cấu hình nếu có thể.

### Bước 3: Đo chất lượng retrieval

Các chỉ số thường dùng:

- Recall@k.
- Precision@k.
- MRR.
- nDCG@k.
- Context precision/recall.
- Duplicate rate trong top-k.
- Tỷ lệ query trả về rỗng.
- Tỷ lệ kết quả vi phạm filter hoặc ACL.

Nếu ứng dụng dùng hybrid search hoặc reranker, cần benchmark cả pipeline cuối cùng chứ không chỉ vector search thô.

### Bước 4: Đo hiệu năng

Chạy ở các mức tải khác nhau:

- Query concurrency thấp, trung bình và cao.
- Batch ingestion nhỏ và lớn.
- Mixed read/write.
- Filter rộng và filter hẹp.
- Cold cache và warm cache nếu có thể đo.

Ghi p50/p95/p99, QPS, write throughput, error rate, CPU, memory, disk, network và index size.

### Bước 5: Kiểm tra vận hành

Thử:

- Restart node hoặc instance.
- Mất kết nối tạm thời.
- Backup và restore.
- Reindex.
- Xóa và cập nhật một tập Document lớn.
- Tăng số vector.
- Thay model hoặc metadata schema.
- Chuyển traffic sang index mới.

Chỉ benchmark tốc độ mà không thử phục hồi sẽ bỏ qua một phần quan trọng của chi phí production.

### Bước 6: Tính TCO và chọn

Tính chi phí theo workload dự kiến trong 12 tháng hoặc 24 tháng, gồm growth, backup, compute, support và nhân lực vận hành. Chọn ứng viên đáp ứng yêu cầu bắt buộc và có kết quả retrieval/operations tốt trong ngân sách.

## 16. Kế hoạch chuyển đổi giữa các VectorStore

Nếu cần thay backend, nên thực hiện theo các bước có thể kiểm soát:

1. Lưu schema metadata, model version, dimension, metric và chunking version hiện tại.
2. Export nguồn dữ liệu và mapping source-to-chunk từ hệ thống quản lý.
3. Tạo collection/index mới ở backend đích.
4. Re-embed nếu model hoặc dimension thay đổi; nếu giữ nguyên embedding, xác minh định dạng vector có thể chuyển.
5. Nạp theo batch và kiểm tra số lượng, ID, metadata.
6. Chạy cùng bộ query benchmark trên backend cũ và mới.
7. So sánh ranking, filter, latency, cost và citation.
8. Shadow query hoặc canary traffic nếu kiến trúc cho phép.
9. Chuyển traffic khi đạt tiêu chí.
10. Giữ backend cũ trong thời gian rollback.
11. Chỉ xóa dữ liệu cũ sau khi xác nhận retention và backup.

Không nên chuyển đổi bằng cách chỉ copy vector nếu metadata, ID, metric hoặc semantics filter khác nhau. Cần bảo đảm mỗi kết quả mới vẫn truy vết được về nguồn và đúng quyền truy cập.

## 17. Những sai lầm thường gặp khi chọn kho vector

### 17.1. Chọn theo benchmark công bố của vendor

Benchmark công bố có thể dùng dataset, dimension, query distribution, index và phần cứng khác hệ thống của bạn. Hãy chạy workload đại diện.

### 17.2. Chỉ nhìn số vector tối đa

Capacity tối đa không nói lên latency, recall, filter performance hoặc chi phí ở mức tải thực tế.

### 17.3. Bỏ qua metadata filter

Một backend có vector search nhanh nhưng filter ACL không đáp ứng yêu cầu sẽ không phù hợp với ứng dụng đa tenant.

### 17.4. Bỏ qua hybrid search

Với tài liệu kỹ thuật, code và mã định danh, semantic search có thể bỏ sót chuỗi chính xác. Hãy thử lexical/vector hybrid nếu query có cả hai dạng.

### 17.5. Chọn managed chỉ vì không phải quản trị

Managed service vẫn cần capacity planning, security, cost monitoring, backup policy và kiểm tra khả năng export/restore.

### 17.6. Chọn database hiện có mà không đo tải chung

PGvector trong PostgreSQL có thể chia sẻ tài nguyên với transaction nghiệp vụ. Nếu vector workload ảnh hưởng database chính, cần xem xét tách workload hoặc backend riêng.

### 17.7. Không kiểm tra khả năng chuyển đổi

Dữ liệu vector có thể gắn chặt với API, filter expression và metadata schema của vendor. Hãy kiểm tra export, ID và migration trước khi dữ liệu trở thành tài sản lớn.

## 18. Checklist lựa chọn VectorStore

- [ ] Đã ước lượng số vector hiện tại và tăng trưởng 12–24 tháng.
- [ ] Đã đo dimension, kích thước metadata và dung lượng index.
- [ ] Đã phân loại batch ingestion, incremental write, query-heavy và mixed workload.
- [ ] Đã xác định QPS, concurrency và p95/p99 mục tiêu.
- [ ] Đã xác định metric similarity và loại vector cần hỗ trợ.
- [ ] Đã kiểm tra filter equality, range, boolean, nested và array nếu cần.
- [ ] Đã benchmark filter selectivity thấp, vừa và cao.
- [ ] Đã xác minh filter/ACL được áp dụng server-side cho mọi query.
- [ ] Đã xác định có cần lexical/hybrid search, sparse hoặc reranking không.
- [ ] Đã kiểm tra update/delete, upsert và semantics khi retry.
- [ ] Đã đánh giá backup, restore, HA, failover và disaster recovery.
- [ ] Đã kiểm tra monitoring, alerting, upgrade và capacity planning.
- [ ] Đã đánh giá self-hosted so với managed.
- [ ] Đã tính TCO gồm compute, storage, network, backup và nhân lực.
- [ ] Đã kiểm tra module tích hợp Spring AI và feature parity theo version.
- [ ] Đã kiểm tra export, migration và khả năng rollback.
- [ ] Đã chạy benchmark trên corpus và query đại diện.
- [ ] Đã kiểm tra workload đọc/ghi đồng thời và tình huống lỗi.

## 19. Ghi nhớ

- Chọn VectorStore dựa trên workload, dữ liệu, filter, vận hành và TCO; không có backend tốt nhất cho mọi hệ thống.
- PGvector phù hợp khi cần kết hợp SQL/transaction và vector trong PostgreSQL; search engine phù hợp khi full-text và hybrid search quan trọng; vector database chuyên dụng tập trung vào vector workload; managed service giảm gánh nặng hạ tầng nhưng có pricing và vendor dependency riêng.
- Quy mô cần tính số vector, dimension, metadata, index, QPS, tốc độ tăng và update/delete rate.
- Khả năng filter cần được đánh giá theo semantics, selectivity, latency và cách kết hợp với ANN.
- Filter metadata không thay thế authorization; tenant và ACL phải được áp dụng từ server-side policy.
- Metric, dimension, vector type và index phải tương thích với EmbeddingModel và query workload.
- Hybrid search hữu ích khi câu hỏi chứa cả ý nghĩa ngữ nghĩa và từ khóa chính xác như API, mã lỗi hoặc ID.
- Đánh giá p50/p95/p99, throughput, recall, filter quality và mixed read/write trên dữ liệu đại diện.
- Tính TCO gồm compute, storage, network, backup, support và nhân lực vận hành.
- Spring AI VectorStore giúp chuẩn hóa thao tác cơ bản, nhưng filter syntax, score, upsert, batch, hybrid search và lifecycle vẫn khác nhau giữa provider.
- Trước khi đổi backend, cần kiểm tra metadata, ID, dimension, model version, migration, rollback và khả năng truy vết nguồn.

## Tài liệu tham khảo

- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [pgvector](https://github.com/pgvector/pgvector)
- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [Milvus Documentation](https://milvus.io/docs)
- [Weaviate Documentation](https://docs.weaviate.io/)
- [Elasticsearch Vector Search](https://www.elastic.co/guide/en/elasticsearch/reference/current/knn-search.html)
- [OpenSearch Vector Search](https://docs.opensearch.org/latest/vector-search/)
- [Pinecone Documentation](https://docs.pinecone.io/)
- [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)

Tính năng, giới hạn và mức độ hỗ trợ trong Spring AI thay đổi theo phiên bản provider. Trước khi chốt lựa chọn, hãy đối chiếu tài liệu của đúng phiên bản đang dùng và chạy benchmark trên dữ liệu của ứng dụng.

