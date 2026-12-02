# Chọn số chiều, phép đo và thuật toán FLAT hoặc HNSW

Khi dùng Redis làm vector store, ứng dụng cần xác định ba thành phần cốt lõi của vector index: số chiều của embeddings, phép đo khoảng cách và thuật toán tìm kiếm lân cận. Ba lựa chọn này ảnh hưởng trực tiếp đến khả năng tương thích với **EmbeddingModel**, chất lượng xếp hạng, dung lượng bộ nhớ, thời gian xây dựng index và độ trễ truy vấn.

Trong Spring AI, **RedisVectorStore** kết nối **EmbeddingModel** với Redis Search and Query để lưu **Document** cùng vector và thực hiện similarity search. Redis hỗ trợ các metric **COSINE**, **L2**, **IP** và hai thuật toán index **FLAT**, **HNSW** trong tích hợp RedisVectorStore. Số chiều phải khớp chính xác với vector do model tạo ra; metric phải phù hợp với cách model được huấn luyện; còn FLAT hay HNSW được chọn theo quy mô dữ liệu và yêu cầu về độ chính xác, tốc độ.

Không có cấu hình tốt nhất cho mọi ứng dụng. Cần chọn cấu hình ban đầu có cơ sở, sau đó đo bằng cùng một tập tài liệu và truy vấn đại diện.

## 1. RedisVectorStore lưu và tìm kiếm vector như thế nào?

Redis Search and Query có thể lập chỉ mục vector cùng nội dung và metadata được lưu trong Redis Hash hoặc Redis JSON. Một vector field trong index được khai báo với kiểu dữ liệu, số chiều, metric và thuật toán tìm kiếm. Khi ứng dụng thêm **Document**, RedisVectorStore phối hợp với **EmbeddingModel** để tạo vector rồi lưu nội dung, vector và metadata theo cấu hình.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Document và metadata"] --> B["EmbeddingModel"]
    B --> C["Vector có DIM cố định"]
    A --> D["RedisVectorStore"]
    C --> D
    D --> E["Redis Hash/JSON"]
    E --> F["Redis Search vector index"]
    Q["Câu hỏi truy vấn"] --> M["EmbeddingModel"]
    M --> S["Vector query"]
    S --> F
    F --> R["Kết quả KNN được xếp hạng"]
~~~

Vector index cần biết trước số chiều để có thể kiểm tra và so sánh vector. Khi truy vấn, vector của câu hỏi cũng phải có cùng số chiều với field được lập chỉ mục. Metric xác định cách đo độ gần nhau, còn thuật toán index quyết định cách Redis tìm các vector ứng viên.

## 2. Chọn số chiều vector (dimensions)

### 2.1. Dimensions là gì?

Số chiều là số phần tử số thực trong một vector embedding. Ví dụ:

~~~text
[0.12, -0.08, 0.31, 0.44]
~~~

Vector minh họa có bốn chiều. Nếu model tạo vector có 1.536 phần tử, field tương ứng trong Redis phải khai báo DIM 1536.

Số chiều không phải số token của văn bản, số từ trong tài liệu hay số chunk. Một văn bản ngắn và một văn bản dài có thể cùng được biểu diễn bằng vector có số chiều cố định của model.

### 2.2. Lấy số chiều từ EmbeddingModel

Ứng dụng cần xác định số chiều thực tế mà model đang tạo ra. Có thể kiểm tra từ một embedding mẫu:

~~~java
float[] vector = embeddingModel.embed("Nội dung thử nghiệm");
int dimensions = vector.length;
~~~

Nếu provider hoặc model hỗ trợ cấu hình kích thước đầu ra, cần dùng đúng tùy chọn đó khi tạo embeddings cho cả tài liệu và truy vấn. Không tự cắt bớt hoặc đệm thêm phần tử vào vector để ép khớp với schema Redis. Những thao tác này làm thay đổi biểu diễn mà model đã tạo và có thể phá vỡ ý nghĩa của không gian vector.

Không nên mặc định model nào cũng tạo vector 1.536 chiều. Kích thước phụ thuộc model, phiên bản và tùy chọn của provider. Ví dụ 1.536 trong bài chỉ dùng để minh họa cấu hình.

### 2.3. DIM trong Redis phải khớp chính xác

Trong Redis vector index, thuộc tính DIM là độ rộng của vector field. Vector dùng để ghi hoặc truy vấn phải có đúng số chiều này. Nếu index khai báo 1.536 nhưng model trả về 3.072 phần tử, vector không tương thích với schema.

Với RedisVectorStore, tài liệu Spring AI hiện hành lưu ý một tình huống cần đặc biệt kiểm tra: bản ghi có vector sai kích thước có thể vẫn được ghi vào Redis nhưng không được lập chỉ mục, nên bản ghi tồn tại mà tìm kiếm không trả về. Chỉ số hash_indexing_failures trong FT.INFO có thể giúp phát hiện lỗi lập chỉ mục này. Vì vậy, cần kiểm tra dimensions trước khi nạp dữ liệu và theo dõi trạng thái index sau ingestion.

### 2.4. Chọn dimensions ảnh hưởng đến điều gì?

Số chiều lớn hơn không tự động làm kết quả tốt hơn. Cần dùng kích thước mà model được thiết kế hoặc cấu hình để hỗ trợ. Khi model cho phép chọn nhiều kích thước đầu ra, hãy so sánh chúng trên tập truy vấn có gán nhãn.

| Yếu tố | Khi tăng số chiều có thể xảy ra |
|---|---|
| Dung lượng vector | Tăng vì mỗi vector chứa nhiều phần tử hơn |
| Dung lượng index | Tăng thêm do cấu trúc index và metadata |
| Thời gian tính khoảng cách | Có thể tăng do phải xử lý nhiều tọa độ hơn |
| Chất lượng retrieval | Có thể cải thiện hoặc không đổi; phải đo trên dữ liệu thực tế |
| Chi phí lưu trữ và truyền dữ liệu | Có thể tăng theo kích thước vector |

Nếu Redis lưu vector kiểu FLOAT32, riêng dữ liệu vector thô cần xấp xỉ dimensions × 4 byte cho mỗi vector. Ví dụ 1.536 chiều tương đương khoảng 6 KiB cho vector thô. Đây chưa phải dung lượng đầy đủ của một bản ghi: còn có key, nội dung, metadata, cấu trúc Redis và phần phụ trội của index; HNSW còn cần bộ nhớ cho đồ thị liên kết.

### 2.5. Khi nào cần tạo lại index?

Số chiều là một phần của schema vector field. Nếu đổi model hoặc tùy chọn đầu ra làm số chiều thay đổi, không thể chỉ sửa dimensions trong cấu hình ứng dụng rồi tiếp tục dùng index cũ.

Một kế hoạch chuyển đổi an toàn thường gồm:

1. Tạo index mới với DIM phù hợp.
2. Tạo lại embeddings cho tài liệu bằng model và cấu hình mới.
3. Nạp dữ liệu vào index mới.
4. Chạy kiểm thử chất lượng và xác nhận truy vấn hoạt động.
5. Chuyển ứng dụng sang index mới sau khi backfill hoàn tất.
6. Dọn index cũ theo chính sách lưu giữ.

Nếu chỉ thay DIM mà vẫn giữ vector cũ, ứng dụng có thể trộn dữ liệu thuộc những không gian biểu diễn khác nhau hoặc làm mất khả năng truy xuất.

## 3. Chọn distance metric

Metric xác định cách đo khoảng cách hoặc mức độ tương đồng giữa vector truy vấn và vector tài liệu. Redis hỗ trợ ba lựa chọn chính trong RedisVectorStore: **COSINE**, **L2** và **IP**.

### 3.1. COSINE

Cosine đo cosine của góc giữa hai vector:

\[
\operatorname{cosine}(u,v)=
\frac{u\cdot v}{\|u\|\|v\|}
\]

Metric này tập trung vào hướng của vector, ít phụ thuộc vào độ lớn vector. COSINE thường là lựa chọn khởi đầu phù hợp cho embeddings ngữ nghĩa khi model hoặc tài liệu model khuyến nghị cosine similarity.

Nên chọn COSINE khi:

- Model được đánh giá hoặc hướng dẫn sử dụng với cosine similarity.
- Độ lớn vector không mang thông tin xếp hạng mà ứng dụng muốn khai thác.
- Muốn dùng cấu hình phổ biến, dễ diễn giải cho semantic retrieval.

Không nên coi COSINE là lựa chọn mặc định đúng cho mọi model. Hãy kiểm tra hướng dẫn của model và đánh giá trên dữ liệu thật.

### 3.2. L2 (Euclidean distance)

L2 đo khoảng cách Euclidean giữa hai vector:

\[
d_{L2}(u,v)=
\sqrt{\sum_{i=1}^{n}(u_i-v_i)^2}
\]

L2 xem xét cả hướng và độ lớn của vector. Hai vector cùng hướng nhưng khác độ lớn có thể có khoảng cách L2 đáng kể.

Nên cân nhắc L2 khi model hoặc quy trình huấn luyện được thiết kế để so sánh bằng Euclidean distance, hoặc khi kết quả thử nghiệm cho thấy L2 phù hợp hơn với tập dữ liệu. Cần bảo đảm quá trình chuẩn hóa vector, nếu có, được áp dụng nhất quán giữa tài liệu và truy vấn.

### 3.3. IP (Inner Product)

Inner Product dựa trên tích vô hướng:

\[
u\cdot v=\sum_{i=1}^{n}u_i v_i
\]

Trong định nghĩa khoảng cách IP của Redis, giá trị được biểu diễn theo dạng 1 - u·v; khoảng cách nhỏ hơn thể hiện vector gần hơn theo metric đó. Inner product phụ thuộc vào cả hướng và độ lớn của vector. Nếu model được huấn luyện để xếp hạng bằng dot product, IP có thể là lựa chọn thích hợp.

Nếu vector được chuẩn hóa về độ dài 1, dot product và cosine có quan hệ tương đương về thứ tự xếp hạng. Nhưng không nên tự chuẩn hóa vector nếu model hoặc hướng dẫn của provider không yêu cầu; thay đổi norm có thể làm thay đổi ý nghĩa của IP.

### 3.4. So sánh ba metric

| Metric | Đo lường | Đặc điểm | Khi nên thử |
|---|---|---|---|
| COSINE | Góc giữa hai vector | Ít phụ thuộc độ lớn vector | Embeddings semantic được khuyến nghị cosine |
| L2 | Khoảng cách đường thẳng | Nhạy với độ lớn và vị trí vector | Model/tác vụ được thiết kế cho Euclidean distance |
| IP | Tích vô hướng (Redis dùng dạng distance 1 - dot) | Phụ thuộc cả hướng và norm | Model được huấn luyện hoặc đánh giá bằng dot product |

Redis tính distance theo metric đã khai báo; distance nhỏ hơn thể hiện vector gần hơn. Tài liệu RedisVectorStore của Spring AI mô tả điểm tương đồng trả về ở tầng tích hợp được chuẩn hóa về thang 0–1, trong đó 1 là tương đồng cao nhất. Cần phân biệt điểm được adapter trả về với giá trị distance thô khi kiểm tra lệnh hoặc dashboard Redis.

### 3.5. Metric phải nhất quán với model và index

Không nên dùng COSINE khi tạo index nhưng diễn giải kết quả theo L2, hoặc so sánh điểm số từ hai index có metric khác nhau như thể chúng cùng thang đo.

Khi thay metric:

- Kiểm tra model và hướng dẫn của provider.
- Tạo index mới với metric phù hợp nếu schema hiện tại không thể thay đổi theo cách được hỗ trợ.
- Đảm bảo vector tài liệu và truy vấn dùng cùng model, phiên bản và quy tắc tiền xử lý.
- Chạy lại bộ đánh giá để hiệu chuẩn threshold và thứ tự kết quả.

## 4. FLAT và HNSW khác nhau thế nào?

Redis hỗ trợ FLAT và HNSW cho vector indexing trong tích hợp RedisVectorStore. Hai thuật toán có cách tìm lân cận khác nhau và phục vụ các yêu cầu khác nhau.

### 4.1. FLAT: tìm kiếm chính xác

FLAT thực hiện tìm kiếm kiểu brute force: so sánh vector truy vấn với các vector trong tập dữ liệu được xét rồi chọn những kết quả gần nhất. Vì xét toàn bộ ứng viên trong phạm vi tìm kiếm, FLAT có thể cung cấp kết quả nearest-neighbor chính xác theo metric đã chọn.

Ưu điểm:

- Kết quả exact theo phép đo đã cấu hình.
- Cấu hình đơn giản, không cần điều chỉnh tham số đồ thị.
- Hữu ích làm baseline để đo Recall@K của thuật toán approximate.
- Phù hợp với tập dữ liệu nhỏ hoặc khi độ chính xác exact là yêu cầu quan trọng.

Hạn chế:

- Công việc tìm kiếm tăng gần tuyến tính theo số vector cần xét.
- Độ trễ có thể tăng nhanh khi số vector lớn hoặc truy vấn đồng thời cao.
- Vẫn phải lưu vector và index metadata; FLAT không loại bỏ chi phí lưu trữ.

### 4.2. HNSW: tìm kiếm lân cận gần đúng

HNSW (Hierarchical Navigable Small World) xây dựng đồ thị nhiều tầng. Các tầng trên chứa một tập con điểm dữ liệu; khi truy vấn, thuật toán đi qua các tầng để tìm vùng lân cận có khả năng chứa các vector phù hợp.

HNSW là approximate nearest neighbor (ANN). Nó thường giảm lượng dữ liệu cần xét so với quét toàn bộ, nhờ đó cải thiện độ trễ và khả năng mở rộng ở tập dữ liệu lớn. Đổi lại, kết quả không được bảo đảm luôn trùng với top K exact của FLAT; chất lượng phụ thuộc vào tham số xây dựng và truy vấn.

Ưu điểm:

- Tìm kiếm nhanh hơn trên nhiều tập dữ liệu lớn.
- Có thể điều chỉnh cân bằng giữa recall, độ trễ và bộ nhớ.
- Phù hợp với hệ thống cần throughput cao và phản hồi nhanh.

Hạn chế:

- Tốn thêm bộ nhớ cho cấu trúc đồ thị.
- Xây dựng index có thể tốn thời gian và tài nguyên hơn.
- Cần đo recall vì kết quả là gần đúng.
- Tham số HNSW có thể làm thay đổi đáng kể độ trễ và chất lượng.

### 4.3. So sánh FLAT và HNSW

| Tiêu chí | FLAT | HNSW |
|---|---|---|
| Cách tìm | Quét và so sánh các vector trong phạm vi | Duyệt đồ thị nhiều tầng |
| Loại kết quả | Exact nearest neighbors theo metric | Approximate nearest neighbors |
| Độ trễ khi dữ liệu tăng | Tăng theo số vector cần xét | Thường mở rộng tốt hơn |
| Bộ nhớ | Vector và cấu trúc index | Vector cùng đồ thị liên kết |
| Thời gian xây dựng | Tương đối đơn giản | Có chi phí xây dựng đồ thị |
| Tham số tinh chỉnh | Ít | M, EF_CONSTRUCTION, EF_RUNTIME |
| Vai trò thường gặp | Dataset nhỏ, exact baseline | Dataset lớn, yêu cầu tốc độ |

Không nên dùng một ngưỡng số lượng vector cứng để quyết định thuật toán. Redis documentation đưa ra các mốc quy mô tham khảo, nhưng điểm chuyển đổi thực tế phụ thuộc chiều vector, phần cứng, số truy vấn đồng thời, bộ lọc metadata, yêu cầu recall và ngân sách bộ nhớ.

## 5. Tinh chỉnh HNSW

Spring AI RedisVectorStore cung cấp các tham số phổ biến để điều chỉnh HNSW. Giá trị mặc định trong tài liệu Spring AI hiện hành là M = 16, EF_CONSTRUCTION = 200 và EF_RUNTIME = 10. Đây là điểm khởi đầu, không phải cấu hình tối ưu cho mọi hệ thống.

### 5.1. M

M là số kết nối tối đa mà một node có với các node khác trong một tầng của đồ thị. M lớn hơn thường tạo đồ thị kết nối dày hơn:

- Có thể cải thiện recall.
- Tăng bộ nhớ dùng cho các liên kết.
- Làm quá trình xây dựng index tốn tài nguyên hơn.

Nên thử nhiều giá trị M trên tập dữ liệu đại diện, theo dõi recall và bộ nhớ cùng lúc.

### 5.2. EF_CONSTRUCTION

EF_CONSTRUCTION điều khiển số lượng ứng viên được xem xét trong quá trình xây dựng đồ thị:

- Giá trị cao hơn có thể tạo đồ thị chất lượng tốt hơn và cải thiện recall.
- Thời gian và tài nguyên xây dựng index tăng.
- Ảnh hưởng chủ yếu đến chất lượng cấu trúc index được tạo.

Nếu ingestion chạy theo đợt lớn, EF_CONSTRUCTION cao có thể kéo dài thời gian nạp và tái xây dựng index. Cần tính cả chi phí này trong quy trình cập nhật dữ liệu.

### 5.3. EF_RUNTIME

EF_RUNTIME điều khiển số lượng ứng viên được xem xét trong quá trình tìm kiếm:

- Giá trị cao hơn thường tăng khả năng tìm đúng lân cận.
- Độ trễ truy vấn và lượng công việc CPU có thể tăng.
- Có thể tinh chỉnh theo SLA và tải truy vấn.

EF_RUNTIME là tham số phù hợp để thử nghiệm trade-off trong giai đoạn vận hành. Nên đo p50, p95, p99 latency cùng Recall@K thay vì chỉ quan sát thời gian trung bình.

### 5.4. Bảng tham số và hướng điều chỉnh

| Tham số | Giá trị mặc định tham khảo của Spring AI | Tăng tham số có thể | Cần theo dõi |
|---|---:|---|---|
| M | 16 | Tăng kết nối, có thể tăng recall và bộ nhớ | RAM, index build time, Recall@K |
| EF_CONSTRUCTION | 200 | Cải thiện chất lượng đồ thị, tăng thời gian xây dựng | Thời gian ingestion/rebuild, Recall@K |
| EF_RUNTIME | 10 | Xem xét nhiều ứng viên hơn, có thể tăng recall và latency | p95 latency, CPU, Recall@K |

Không nên tăng cả ba tham số cùng lúc rồi kết luận tham số nào tạo ra cải thiện. Hãy thay từng nhóm có kiểm soát và giữ nguyên tập truy vấn, model, metric, topK và filter trong phép so sánh.

## 6. Cấu hình RedisVectorStore trong Spring AI

### 6.1. Dependency và điều kiện Redis

Với Spring Boot auto-configuration, starter hiện hành là:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-redis</artifactId>
</dependency>
~~~

Ứng dụng cũng cần cấu hình **EmbeddingModel**. Redis phải cung cấp Redis Search and Query cùng các khả năng lưu trữ mà adapter sử dụng; tài liệu Spring AI yêu cầu một Redis Stack instance hoặc dịch vụ tương thích.

### 6.2. Cấu hình application.yml

Ví dụ sau minh họa index 1.536 chiều, COSINE và HNSW:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
  ai:
    vectorstore:
      redis:
        initialize-schema: true
        index-name: knowledge-index
        prefix: "knowledge:"
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
        hnsw-m: 16
        hnsw-ef-construction: 200
        hnsw-ef-runtime: 10
~~~

Các giá trị dimensions, index name và tham số HNSW trong ví dụ phải được thay bằng cấu hình đã xác nhận của ứng dụng. Đặc biệt, dimensions = 1536 chỉ đúng nếu EmbeddingModel thực sự trả vector 1.536 chiều.

Một số mặc định quan trọng của RedisVectorStore trong tài liệu Spring AI hiện hành:

| Property | Mặc định tham khảo |
|---|---|
| initialize-schema | false |
| index-name | spring-ai-index |
| prefix | embedding: |
| distance-metric | COSINE |
| vector-algorithm | HNSW |
| hnsw-m | 16 |
| hnsw-ef-construction | 200 |
| hnsw-ef-runtime | 10 |

Schema initialization được opt-in. Trong môi trường phát triển có thể bật để thử nghiệm. Với production, nên quản lý việc tạo và thay đổi index như một migration có kiểm soát, tránh để nhiều instance ứng dụng cùng tự ý thay đổi schema.

### 6.3. Cấu hình bằng Builder

Nếu không dùng auto-configuration, có thể tạo RedisVectorStore bằng builder:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.Algorithm;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.DistanceMetric;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import redis.clients.jedis.RedisClient;

@Configuration
public class RedisVectorStoreConfiguration {

    @Bean
    RedisClient redisClient() {
        return RedisClient.builder()
                .hostAndPort("localhost", 6379)
                .build();
    }

    @Bean
    VectorStore vectorStore(
            RedisClient redisClient,
            EmbeddingModel embeddingModel
    ) {
        return RedisVectorStore.builder(redisClient, embeddingModel)
                .indexName("knowledge-index")
                .prefix("knowledge:")
                .dimensions(1536)
                .distanceMetric(DistanceMetric.COSINE)
                .vectorAlgorithm(Algorithm.HNSW)
                .hnswM(16)
                .hnswEfConstruction(200)
                .hnswEfRuntime(10)
                .initializeSchema(true)
                .build();
    }
}
~~~

Đây là cấu hình minh họa; cần dùng đúng phiên bản Spring AI và Jedis tương ứng với BOM của dự án. Thông tin xác thực Redis trong production nên lấy từ secret/configuration management, không ghi mật khẩu trực tiếp trong source code.

### 6.4. Thêm và tìm kiếm Document

Sau khi cấu hình, service nghiệp vụ có thể làm việc qua abstraction **VectorStore**:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RedisKnowledgeService {

    private final VectorStore vectorStore;

    public RedisKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        List<Document> documents = List.of(
                new Document(
                        "Redis hỗ trợ lưu vector và tìm kiếm lân cận gần nhất.",
                        Map.of("category", "database")
                ),
                new Document(
                        "HNSW dùng đồ thị nhiều tầng để tìm kiếm vector gần đúng.",
                        Map.of("category", "vector-search")
                )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Với RedisVectorStore, thao tác add(...) phối hợp EmbeddingModel để tạo embeddings rồi lưu Document vào Redis. Khi tìm kiếm, vector truy vấn được tạo từ câu hỏi và được so sánh với vector đã lập chỉ mục theo metric cùng thuật toán đã cấu hình.

## 7. Chọn FLAT hay HNSW theo bài toán

Có thể dùng các gợi ý sau để chọn cấu hình ban đầu:

| Bối cảnh | Lựa chọn nên thử trước | Lý do |
|---|---|---|
| Tập dữ liệu nhỏ, yêu cầu exact top K | FLAT | Kết quả exact, cấu hình đơn giản |
| Cần baseline đánh giá recall | FLAT | Làm chuẩn so sánh với ANN |
| Dữ liệu tăng nhanh, cần độ trễ thấp | HNSW | Tìm kiếm approximate có khả năng mở rộng |
| Tải truy vấn cao, cần điều chỉnh recall/latency | HNSW | Có các tham số runtime để tinh chỉnh |
| Chưa rõ quy mô và yêu cầu SLA | Thử cả hai | Đo trên dữ liệu và tải đại diện |

Một quy trình thực nghiệm:

1. Tạo cùng một tập embeddings và cùng metadata.
2. Xây dựng index FLAT và chạy tập truy vấn đánh giá để lấy kết quả exact.
3. Xây dựng index HNSW với cấu hình mặc định.
4. So sánh Recall@K của HNSW với kết quả FLAT.
5. Tinh chỉnh M, EF_CONSTRUCTION và EF_RUNTIME từng bước.
6. Đo p50/p95 latency, throughput, bộ nhớ và thời gian ingestion.
7. Chọn cấu hình đáp ứng đồng thời yêu cầu chất lượng và vận hành.

Không dùng kết quả của hai index có model, dimensions hoặc metric khác nhau để kết luận thuật toán nào tốt hơn. Phép so sánh cần giữ nguyên dữ liệu và các điều kiện khác.

## 8. Đánh giá chất lượng và hiệu năng

### 8.1. Recall@K

Với HNSW, Recall@K có thể được tính bằng cách so sánh tập K kết quả với tập K kết quả exact từ FLAT trên cùng truy vấn:

\[
\operatorname{Recall@K}=
\frac{|R_{HNSW}\cap R_{FLAT}|}{K}
\]

Trong đó R_HNSW là tập ID HNSW trả về và R_FLAT là tập ID exact từ FLAT. Nếu số kết quả thực tế ít hơn K, cần định nghĩa cách tính nhất quán cho toàn bộ phép đánh giá.

Recall@K đo mức độ HNSW tìm lại được các ứng viên exact. Nó không trực tiếp đo tài liệu có trả lời đúng câu hỏi nghiệp vụ hay không; vì vậy vẫn cần tập dữ liệu có gán nhãn để đánh giá chất lượng retrieval thực tế.

### 8.2. Độ trễ và thông lượng

Theo dõi ít nhất:

- p50, p95 và p99 latency.
- Số truy vấn mỗi giây (QPS).
- CPU và memory của Redis.
- Thời gian xây dựng hoặc cập nhật index.
- Tỷ lệ lỗi và timeout.

Đo trong điều kiện gần với production: số client đồng thời, kích thước dữ liệu, filter metadata và topK tương ứng. Một cấu hình có latency thấp khi chỉ chạy một truy vấn có thể không giữ được kết quả khi tải đồng thời tăng.

### 8.3. Dung lượng bộ nhớ

Ước tính riêng dung lượng vector thô bằng số chiều và kiểu dữ liệu. Sau đó đo bộ nhớ Redis thực tế vì HNSW cần thêm liên kết đồ thị, còn nội dung và metadata cũng chiếm bộ nhớ.

Nếu bộ nhớ là giới hạn chính, có thể xem xét giảm số chiều khi model hỗ trợ, chọn kiểu vector phù hợp với phiên bản Redis và đánh giá các tùy chọn nén mà Redis hỗ trợ. Những thay đổi về kiểu dữ liệu hoặc nén cần được kiểm tra khả năng tương thích của Redis và Spring AI adapter trước khi áp dụng.

## 9. Thay đổi cấu hình và quản lý vòng đời index

Các thuộc tính DIM, metric và thuật toán thuộc định nghĩa vector field. Thay đổi một trong các thuộc tính này có thể yêu cầu tạo index mới và nạp lại dữ liệu. Không nên giả định một lần restart Spring Boot sẽ tự chuyển đổi index hiện có.

Nên quản lý index theo phiên bản:

- knowledge-v1: model, dimensions, metric và thuật toán ban đầu.
- knowledge-v2: index mới với cấu hình đã đánh giá.

Quy trình chuyển đổi:

1. Ghi nhận model, phiên bản, dimensions, metric và thuật toán của index hiện hành.
2. Tạo index mới với tên và prefix riêng.
3. Backfill toàn bộ tài liệu và embeddings vào index mới.
4. Kiểm tra số lượng bản ghi, lỗi indexing và chất lượng retrieval.
5. Chạy thử truy vấn production-like trên cả hai index.
6. Chuyển ứng dụng sang index mới.
7. Giữ index cũ trong thời gian rollback theo chính sách rồi mới dọn.

Với Spring AI, initialize-schema mặc định là false trong tài liệu hiện hành. Việc bật tự tạo schema cần được cân nhắc theo môi trường. Production nên có quy trình migration và xác minh index rõ ràng.

## 10. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Document được ghi nhưng không xuất hiện khi search | Vector width không khớp DIM nên không được index | Kiểm tra vector thực tế, schema và hash_indexing_failures trong FT.INFO |
| Lỗi khi thêm vector | Model hoặc options trả về số chiều khác index | Đồng bộ model dimensions và tạo index phù hợp |
| Kết quả xếp hạng không hợp lý | Chọn metric không phù hợp với model | Đánh giá COSINE, L2, IP trên cùng tập truy vấn |
| HNSW trả kết quả khác FLAT | HNSW là ANN, không bảo đảm exact top K | Đo Recall@K và tinh chỉnh tham số |
| HNSW tốn nhiều RAM | M cao hoặc đồ thị lớn | Đo memory; thử giảm M nếu recall vẫn đạt yêu cầu |
| Index build chậm | EF_CONSTRUCTION cao hoặc batch/ingestion lớn | Đánh giá trade-off giữa build time và recall |
| Query latency cao | EF_RUNTIME cao, tải đồng thời hoặc filter tốn kém | Đo p95, tinh chỉnh runtime và kiểm tra filter |
| Đổi dimensions nhưng dữ liệu cũ không tìm thấy | Index/schema và embeddings không cùng kích thước | Tạo index mới và re-embedding |
| Schema không được tạo | Chưa bật initialize-schema hoặc thiếu quyền | Kiểm tra cấu hình và quyền Redis |
| Không thấy metadata trong kết quả | Metadata field cần trả về chưa được khai báo trong RedisVectorStore | Khai báo metadata fields cần thiết và kiểm tra schema |

## 11. Checklist lựa chọn cấu hình

- Xác nhận model và số chiều thực tế của embeddings.
- Khai báo DIM đúng với vector đầu ra.
- Không tự cắt, đệm hoặc trộn vector từ không gian không tương thích.
- Chọn COSINE, L2 hoặc IP theo hướng dẫn model và dữ liệu đánh giá.
- Hiểu rằng Redis dùng distance nhỏ hơn là gần hơn; kiểm tra cách Spring AI adapter chuẩn hóa similarity score.
- Dùng FLAT làm exact baseline khi cần đo ANN recall.
- Chọn HNSW khi cần mở rộng tìm kiếm và chấp nhận trade-off approximate.
- Tinh chỉnh M, EF_CONSTRUCTION và EF_RUNTIME bằng phép thử có kiểm soát.
- Đo Recall@K, Precision@K, p95 latency, QPS, RAM và index build time.
- Kiểm tra FT.INFO và chỉ số lỗi indexing sau ingestion.
- Quản lý thay đổi DIM, metric và algorithm như migration index.
- Kiểm thử lại toàn bộ retrieval trước khi chuyển traffic sang index mới.

## 12. Kết luận

Ba lựa chọn quan trọng khi cấu hình Redis vector index là dimensions, distance metric và thuật toán tìm kiếm. Dimensions phải khớp chính xác với vector do **EmbeddingModel** tạo ra. Metric COSINE, L2 hoặc IP cần phù hợp với cách model biểu diễn và xếp hạng vector. FLAT cung cấp tìm kiếm exact, còn HNSW dùng đồ thị để tìm lân cận gần đúng với khả năng điều chỉnh giữa recall, độ trễ và bộ nhớ.

Trong Spring AI, **RedisVectorStore** cho phép cấu hình các thuộc tính này qua application properties hoặc builder. Cần kiểm tra schema initialization, dimensions và trạng thái indexing; khi thay đổi cấu hình nền tảng, nên tạo index mới, nạp lại embeddings và đánh giá trước khi chuyển ứng dụng.

Lựa chọn cuối cùng phải dựa trên cùng tập dữ liệu và truy vấn đại diện. Khi đo được recall, độ trễ, thông lượng, bộ nhớ và chi phí xây dựng index, nhóm phát triển có thể chọn cấu hình Redis phù hợp với yêu cầu tìm kiếm ngữ nghĩa của ứng dụng.

## Tài liệu tham khảo

- [Spring AI – Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Redis – Vector search concepts](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Redis – Search and indexing concepts](https://redis.io/docs/latest/develop/ai/redisvl/concepts/search-and-indexing/)
