# Khả năng tìm kiếm vector của Redis và điều kiện môi trường cần có

Redis có thể hoạt động như một kho vector khi được triển khai cùng Redis Search and Query (Redis Query Engine). Thành phần tìm kiếm này cho phép lập chỉ mục trường vector, truy vấn K-nearest neighbors (KNN), tìm kiếm theo bán kính, lọc metadata và kết hợp tìm kiếm vector với văn bản. Trong Spring AI, **RedisVectorStore** kết nối **EmbeddingModel** với Redis để lưu nội dung, vector và metadata rồi thực hiện tìm kiếm tương đồng.

Để sử dụng được, ứng dụng cần một Redis server có các tính năng Search và JSON mà integration yêu cầu, một embedding model tạo vector, dependency Spring AI phù hợp và cấu hình kết nối đúng. Redis server chỉ có các cấu trúc dữ liệu cơ bản mà thiếu Search/JSON sẽ không đáp ứng đầy đủ yêu cầu của **RedisVectorStore**.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, Redis là một lựa chọn vector store bên cạnh PGvector và SimpleVectorStore. Việc chọn Redis cần dựa trên khả năng tìm kiếm, yêu cầu độ bền dữ liệu, mô hình triển khai, giới hạn bộ nhớ và cách tổ chức vận hành.

## 1. Redis cung cấp những khả năng tìm kiếm vector nào?

Redis Search mở rộng Redis để lập chỉ mục và truy vấn dữ liệu có cấu trúc, văn bản và vector. Với vector search, ứng dụng lưu embedding dưới dạng trường vector của một document; khi truy vấn, ứng dụng tạo embedding cho câu hỏi rồi gửi vector đó tới Redis để tìm các vector gần nhất.

Các khả năng chính:

- **KNN search:** tìm k vector gần câu truy vấn nhất.
- **Range search:** tìm các vector nằm trong một bán kính hoặc ngưỡng khoảng cách.
- **Metadata filtering:** giới hạn kết quả theo trường như tenant, loại tài liệu, ngôn ngữ hoặc trạng thái.
- **Full-text search:** tìm theo từ khóa trên các trường văn bản được lập chỉ mục.
- **Hybrid search:** kết hợp điều kiện văn bản và vector để hỗ trợ cả ý nghĩa lẫn từ khóa.
- **Nhiều phép đo khoảng cách:** hỗ trợ các lựa chọn như COSINE, L2 và IP tùy cấu hình.
- **Nhiều thuật toán lập chỉ mục:** có FLAT và HNSW, với đặc tính chính xác và hiệu năng khác nhau.

Redis có thể lưu vector cùng nội dung và metadata trong Redis JSON document hoặc Redis hash, tùy cách tích hợp và cấu hình. **RedisVectorStore** của Spring AI hiện sử dụng RedisJSON cùng Redis Query Engine để lưu Document và tạo chỉ mục vector.

## 2. Redis Search và RedisJSON là điều kiện quan trọng

Để **RedisVectorStore** hoạt động, môi trường Redis cần đáp ứng các thành phần:

| Thành phần | Vai trò |
|---|---|
| Redis server | Lưu dữ liệu và cung cấp kết nối |
| Redis Search / Query Engine | Tạo index, tìm kiếm văn bản, lọc metadata và truy vấn vector |
| RedisJSON | Lưu document JSON chứa nội dung, metadata và vector theo cách integration sử dụng |
| Redis client | Cho phép ứng dụng Java/Spring kết nối tới Redis |
| EmbeddingModel | Chuyển nội dung tài liệu và câu truy vấn thành vector |

Với Redis 8 trở lên, Search và JSON đã được tích hợp trong Redis. Với các phiên bản Redis cũ hơn, cần dùng Redis Stack hoặc một bản phân phối có cài và bật đầy đủ module Search và JSON tương thích. Không giả định mọi image hoặc gói cài đặt Redis tối giản đều có các lệnh cần thiết.

Spring AI reference mô tả Redis Stack là một lựa chọn triển khai. Có thể dùng Redis Cloud hoặc image Docker **redis/redis-stack** cho môi trường phát triển. Khi chọn Redis Cloud hoặc dịch vụ được quản lý, xác nhận gói dịch vụ và phiên bản có hỗ trợ Search, JSON và vector search trước khi cấu hình ứng dụng.

## 3. Chuẩn bị Redis bằng Docker

Để thử nghiệm cục bộ, có thể chạy Redis Stack:

~~~bash
docker run -d \
  --name redis-vector \
  -p 6379:6379 \
  -p 8001:8001 \
  -v redis-vector-data:/data \
  redis/redis-stack:latest
~~~

Trong ví dụ:

- Cổng **6379** phục vụ kết nối Redis từ ứng dụng.
- Cổng **8001** mở giao diện RedisInsight đi kèm image Redis Stack để quan sát dữ liệu và index.
- Volume **redis-vector-data** giữ dữ liệu trong thư mục dữ liệu của container qua vòng đời container, theo cấu hình persistence của Redis.

Volume không tự xác định chính sách durability. Với môi trường cần giữ dữ liệu, cần cấu hình và kiểm thử RDB hoặc AOF, backup, restore và cách phục hồi index theo phiên bản Redis đang triển khai. Với môi trường production, dùng phiên bản image được ghim rõ ràng thay vì phụ thuộc tag **latest**.

Nếu môi trường đã có Redis 8 trở lên, có thể dùng dịch vụ đó thay Redis Stack sau khi xác minh Search và JSON hoạt động. Không cần chạy thêm Redis Stack chỉ vì tên integration có chữ Stack.

## 4. Kiểm tra server trước khi kết nối Spring

Trước khi cấu hình ứng dụng, xác nhận Redis có thể nhận kết nối và cung cấp lệnh Search/JSON.

Kiểm tra kết nối:

~~~bash
redis-cli -h localhost -p 6379 PING
~~~

Kết quả mong đợi là **PONG**. Nếu Redis yêu cầu xác thực, dùng tài khoản và cơ chế đăng nhập đã được cấp; không đưa mật khẩu thật vào lệnh được lưu trong lịch sử shell hoặc tài liệu chia sẻ.

Có thể kiểm tra sự hiện diện của các lệnh cần thiết:

~~~bash
redis-cli -h localhost -p 6379 COMMAND INFO FT.SEARCH
redis-cli -h localhost -p 6379 COMMAND INFO JSON.SET
~~~

Nếu server trả thông tin command, đây là dấu hiệu các tính năng tương ứng sẵn sàng. Tài khoản kiểm tra cần được phép gọi lệnh. Với Redis Stack dựa trên module, **MODULE LIST** có thể giúp xem module đã nạp; với Redis 8 có tính năng tích hợp, không nên dùng riêng **MODULE LIST** làm tiêu chí duy nhất vì Search và JSON có thể không được trình bày như module ngoài.

Sau khi Spring AI tạo index, có thể dùng lệnh Search để liệt kê index:

~~~bash
redis-cli -h localhost -p 6379 FT._LIST
~~~

Tên lệnh và khả năng quan sát có thể phụ thuộc phiên bản Redis Search. Không dùng việc Redis trả **PONG** làm bằng chứng rằng vector search đã sẵn sàng; PING chỉ xác nhận kết nối cơ bản.

## 5. Chuẩn bị EmbeddingModel

Redis lưu và tìm vector, nhưng không tự quyết định cách chuyển văn bản thành embedding. Spring AI cần một bean **EmbeddingModel** để:

1. Tạo vector cho từng Document trước khi lưu.
2. Tạo vector cho câu hỏi khi thực hiện similarity search.
3. Bảo đảm vector tài liệu và vector truy vấn thuộc cùng một không gian embedding.

Có thể sử dụng model từ nhà cung cấp API hoặc model chạy cục bộ. Nếu dùng dịch vụ API, cấu hình khóa truy cập và giới hạn sử dụng theo hướng dẫn của provider. Với tài liệu tiếng Việt, nên kiểm tra chất lượng embedding trên bộ câu hỏi thực tế, bao gồm từ đồng nghĩa, thuật ngữ chuyên ngành, tên sản phẩm và cách viết có dấu.

### 5.1. Số chiều vector phải tương thích

Index Redis được tạo với số chiều vector xác định. Vector được ghi và vector truy vấn phải có đúng số chiều đó. Ví dụ, một model có thể tạo vector 1.536 chiều theo cấu hình mặc định, nhưng không nên lấy con số này áp dụng cho mọi model.

Khi đổi model hoặc thay tùy chọn số chiều:

- Xác nhận chiều vector thực tế do model trả về.
- Tạo lại index với số chiều tương ứng nếu schema cũ không tương thích.
- Tạo lại embedding cho dữ liệu cần tìm kiếm bằng model mới.
- Không trộn vector của các model khác nhau trong cùng một không gian chỉ vì chúng có cùng số chiều.

Một số implementation có thể lưu document nhưng không lập chỉ mục được vector sai chiều. Vì vậy, thao tác ghi thành công không đủ để xác nhận dữ liệu có thể được tìm kiếm; cần kiểm tra chỉ số lỗi lập chỉ mục và chạy truy vấn thử.

## 6. Khai báo dependency cho Spring AI

Với dòng Spring AI hiện hành, có thể dùng starter Redis Vector Store và starter Redis Data của Spring Boot. Thêm starter cho embedding provider mà dự án chọn; ví dụ dưới đây dùng OpenAI để minh họa:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Thay **SPRING_AI_VERSION** bằng phiên bản Spring AI tương thích với Spring Boot trong dự án. Artifact name của starter đã thay đổi qua các dòng Spring AI; không trộn starter và module thủ công từ những phiên bản khác nhau. Nếu dùng Ollama hoặc provider khác, thay starter model bằng tích hợp tương ứng.

Redis integration hiện dùng Jedis. Với Spring Boot có cả Jedis và Lettuce trên classpath, cần chọn client type phù hợp để auto-configuration tạo **JedisConnectionFactory**. Nếu không, ứng dụng có thể khởi động với client mặc định khác và thiếu bean mà Redis vector store yêu cầu.

## 7. Cấu hình kết nối Redis và RedisVectorStore

Ví dụ cấu hình trong **application.yml** cho Redis chạy cục bộ:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      username: default
      password: ${REDIS_PASSWORD:}
      client-type: jedis
      timeout: 2s

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small

    vectorstore:
      redis:
        initialize-schema: true
        index-name: spring-ai-index
        prefix: embedding:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
~~~

Các thuộc tính chính:

| Thuộc tính | Mục đích |
|---|---|
| **spring.data.redis.host** | Host Redis |
| **spring.data.redis.port** | Cổng Redis |
| **spring.data.redis.username** | Tài khoản ACL nếu server yêu cầu |
| **spring.data.redis.password** | Mật khẩu, nên lấy từ biến môi trường hoặc secret manager |
| **spring.data.redis.client-type** | Chọn Jedis cho integration yêu cầu Jedis |
| **spring.ai.vectorstore.redis.initialize-schema** | Cho phép Spring AI tạo index cần thiết |
| **spring.ai.vectorstore.redis.index-name** | Tên Search index |
| **spring.ai.vectorstore.redis.prefix** | Prefix của các key do vector store quản lý |
| **spring.ai.vectorstore.redis.dimensions** | Số chiều vector của index |
| **spring.ai.vectorstore.redis.distance-metric** | Phép đo khoảng cách |
| **spring.ai.vectorstore.redis.vector-algorithm** | Thuật toán lập chỉ mục vector |

**initialize-schema** mặc định là **false** trong cấu hình được tài liệu hóa. Bật **true** thuận tiện trong local hoặc môi trường thử nghiệm để Spring AI khởi tạo index. Trong production, nên quản lý schema/index theo quy trình triển khai và quyền vận hành; chỉ bật tự khởi tạo khi chính sách của hệ thống cho phép.

Khóa API và mật khẩu trong ví dụ là biến môi trường. Không commit giá trị bí mật vào Git hoặc ghi chúng vào log. Với Redis Cloud hoặc môi trường production, cấu hình TLS, ACL, mạng riêng và timeout theo yêu cầu dịch vụ.

## 8. Tạo index và lưu Document

Khi schema đã sẵn sàng và Spring Boot tạo được **EmbeddingModel** cùng **VectorStore**, có thể thêm tài liệu:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Document document = new Document(
    "Redis hỗ trợ tìm kiếm vector bằng KNN và lọc metadata.",
    Map.of(
        "source", "redis-vector-guide",
        "language", "vi",
        "documentType", "technical-guide"
    )
);

vectorStore.add(List.of(document));
~~~

Trong luồng này, Spring AI dùng **EmbeddingModel** được cấu hình để tạo vector cho nội dung rồi lưu Document cùng metadata vào Redis. Nếu ứng dụng dùng một **VectorStore** khác cùng lúc, hãy định danh bean phù hợp hoặc cấu hình rõ implementation được inject.

Index cần biết tên trường vector, số chiều và các trường metadata cần lập chỉ mục. Nếu index đã được tạo, việc thay đổi schema metadata hoặc vector thường cần quy trình tạo lại index; không giả định cập nhật thuộc tính cấu hình sẽ tự thay đổi index hiện có.

## 9. FLAT và HNSW: chọn thuật toán lập chỉ mục

Redis hỗ trợ các thuật toán vector phổ biến:

| Thuật toán | Đặc điểm | Khi cân nhắc |
|---|---|---|
| FLAT | So sánh chính xác với các vector trong tập được tìm; công việc tăng theo kích thước tập | Corpus nhỏ, cần kết quả exact hoặc làm mốc đánh giá |
| HNSW | Tìm kiếm gần đúng qua đồ thị nhiều lớp; thường cải thiện tốc độ khi dữ liệu lớn nhưng có đánh đổi về recall và bộ nhớ | Corpus lớn hơn, cần giảm độ trễ và có thể chấp nhận ANN |

HNSW có các tham số ảnh hưởng tới việc xây dựng và tìm kiếm:

- **hnsw-m:** số kết nối tối đa của mỗi node trong đồ thị.
- **hnsw-ef-construction:** lượng ứng viên được xem xét khi xây dựng index; giá trị cao hơn có thể tăng chất lượng index nhưng làm tăng chi phí xây dựng.
- **hnsw-ef-runtime:** lượng ứng viên xem xét khi tìm kiếm; giá trị cao hơn thường tăng recall và chi phí truy vấn.

Các thuộc tính và giá trị mặc định phụ thuộc phiên bản Spring AI/Redis. Bắt đầu với mặc định được tài liệu hóa, sau đó benchmark trên corpus và truy vấn thực tế. Không chọn HNSW chỉ dựa vào tốc độ của một demo nhỏ; cần đo cả recall, độ trễ, RAM và thời gian xây dựng index.

## 10. Chọn phép đo khoảng cách

Redis hỗ trợ nhiều phép đo vector, trong đó thường gặp:

- **COSINE:** so sánh hướng của hai vector; thường dùng cho embedding văn bản.
- **L2:** khoảng cách Euclidean giữa hai vector.
- **IP:** inner product, phụ thuộc cách mô hình và vector được chuẩn hóa.

Phép đo phải phù hợp với cách embedding model tạo vector và cấu hình index. Không thay distance metric tùy tiện sau khi đã lưu dữ liệu mà không đánh giá lại. Khi tạo index mới hoặc chuyển metric, chạy lại bộ truy vấn đánh giá để so sánh thứ hạng và chất lượng kết quả.

Điểm khoảng cách và điểm tương đồng có thể có chiều diễn giải khác nhau. Với cosine distance, giá trị khoảng cách nhỏ biểu thị vector gần nhau hơn; không nên diễn giải trực tiếp mọi điểm trả về thành xác suất đúng.

## 11. Metadata fields và lọc kết quả

Metadata cho phép lọc tài liệu theo tenant, loại tài liệu, ngôn ngữ hoặc trạng thái. Redis Search cần biết kiểu trường được lập chỉ mục, ví dụ TAG, NUMERIC hoặc TEXT. **RedisVectorStore** hỗ trợ khai báo metadata fields để tạo schema và cho phép filter expression.

Ví dụ khai báo các trường metadata có kiểu:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;

@Configuration
class RedisVectorMetadataConfiguration {

    @Bean
    List<RedisVectorStore.MetadataField> redisMetadataFields() {
        return List.of(
            RedisVectorStore.MetadataField.tag("language"),
            RedisVectorStore.MetadataField.tag("documentType"),
            RedisVectorStore.MetadataField.numeric("year")
        );
    }
}
~~~

Ví dụ tìm kiếm có filter:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class RedisSearchService {

    private final VectorStore vectorStore;

    RedisSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression(
                "language == 'vi' && documentType == 'technical-guide'"
            )
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Tên trường trong filter phải được khai báo và hỗ trợ bởi schema của Redis vector store. Kiểu TAG phù hợp cho giá trị phân loại hoặc nhãn; NUMERIC phù hợp cho số có thể so sánh; TEXT dùng cho trường văn bản cần tìm kiếm theo từ.

Trong các phiên bản được tài liệu hóa, Redis lưu metadata được ghi cùng Document nhưng kết quả tìm kiếm chỉ trả các trường được khai báo trong **metadataFields**. Vì vậy, hãy khai báo cả trường cần filter và trường cần đọc lại trong kết quả. Xác minh hành vi này theo phiên bản integration đang dùng.

Không dùng metadata filter từ client làm cơ chế phân quyền. Tạo điều kiện tenant và access scope từ danh tính đã xác thực ở phía máy chủ, đồng thời kiểm tra quyền trước khi trả nội dung.

## 12. Kiểm tra lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tìm thấy JedisConnectionFactory | Spring Boot chọn Lettuce hoặc thiếu cấu hình Jedis | Kiểm tra client dependency và spring.data.redis.client-type=jedis |
| SEARCH_INDEX_NOT_FOUND | Index chưa được tạo hoặc sai index name | Kiểm tra initialize-schema, tên index và trạng thái tạo schema |
| Lệnh FT.SEARCH không tồn tại | Redis không có Search/Query Engine tương thích | Kiểm tra phiên bản Redis, Redis Stack hoặc gói dịch vụ |
| Lệnh JSON.SET không tồn tại | Redis thiếu RedisJSON hoặc phiên bản không hỗ trợ | Kiểm tra Search/JSON capabilities của server |
| Lỗi vector dimension | Số chiều model khác số chiều index | So sánh dimensions với vector thực tế |
| Document đã ghi nhưng không xuất hiện khi tìm | Vector có thể không được index, filter sai hoặc index chưa cập nhật | Kiểm tra FT.INFO, lỗi indexing, metadata fields và truy vấn thử |
| Filter báo identifier không được phép | Trường filter chưa khai báo trong metadata schema | Khai báo metadata field đúng kiểu rồi tạo lại index nếu cần |
| Ứng dụng timeout | Mạng, TLS, tải Redis hoặc truy vấn quá tốn tài nguyên | Kiểm tra latency, kết nối, kích thước batch và tham số index |
| Mất dữ liệu sau restart | Persistence chưa được cấu hình hoặc snapshot không mới | Kiểm tra RDB/AOF, volume, backup và quy trình restore |

Một trường hợp cần chú ý: Redis có thể nhận document nhưng vector không được lập chỉ mục nếu độ rộng vector không khớp index. Trong một số phiên bản, lỗi này được phản ánh qua bộ đếm **hash_indexing_failures** trong **FT.INFO**. Do đó, cần xác minh cả số bản ghi lẫn khả năng tìm kiếm của vector sau ingest.

## 13. Yêu cầu vận hành và bảo mật

Redis thường lưu dữ liệu và index trong bộ nhớ, nên cần dự trù RAM cho:

- Vector theo số lượng document và số chiều.
- Nội dung văn bản và metadata.
- Cấu trúc index FLAT hoặc HNSW.
- Dữ liệu phụ trợ, key và overhead của Redis.
- Batch ingest và truy vấn đồng thời.

HNSW có thêm chi phí bộ nhớ cho đồ thị index. Dung lượng thực tế không chỉ bằng số chiều nhân số byte của một phần tử vector. Hãy benchmark bằng corpus gần production và theo dõi memory usage, độ trễ, số key, index health và tỷ lệ lỗi.

Redis hỗ trợ các cơ chế persistence như RDB và AOF tùy phiên bản/cấu hình, nhưng ứng dụng vẫn cần quyết định RPO/RTO, lịch backup, nơi lưu backup, cách restore và cách kiểm tra index sau phục hồi. Với Redis Cluster hoặc dịch vụ quản lý, xác minh giới hạn module, phân mảnh, replication và hành vi truy vấn vector trên từng shard.

Về bảo mật:

- Bật xác thực ACL và chỉ cấp quyền cần thiết cho tài khoản ứng dụng.
- Dùng TLS khi kết nối qua mạng không tin cậy hoặc theo chính sách hạ tầng.
- Giới hạn Redis trong mạng riêng; không mở cổng database trực tiếp ra Internet.
- Không ghi password, token hoặc dữ liệu nhạy cảm vào metadata.
- Phân tách namespace/index/prefix theo ứng dụng hoặc tenant khi cần.
- Đặt timeout, giới hạn batch và theo dõi truy vấn để tránh chiếm dụng tài nguyên.

## 14. Khi nào Redis phù hợp làm vector store?

Redis là lựa chọn đáng cân nhắc khi:

- Hệ thống đã vận hành Redis và muốn dùng cùng nền tảng cho cache, dữ liệu và tìm kiếm.
- Cần kết hợp vector search với metadata filter hoặc full-text search.
- Cần KNN, range search hoặc hybrid search trong một hệ thống Redis Search.
- Ứng dụng cần độ trễ thấp và có ngân sách RAM phù hợp.
- Đội ngũ đã có kỹ năng vận hành Redis, index và persistence.

Nên đánh giá PGvector hoặc vector database khác khi workload cần transaction quan hệ sâu, quy mô vector lớn hơn khả năng RAM, chính sách durability đặc thù, hoặc khả năng phân phối/tìm kiếm mà Redis deployment hiện tại không đáp ứng. So sánh bằng cùng dữ liệu, embedding model, filter, topK và tập truy vấn có nhãn.

## 15. Checklist môi trường trước khi tích hợp

Trước khi kết nối Spring AI với Redis, xác nhận:

1. Redis server có phiên bản và gói triển khai hỗ trợ Redis Search/Query Engine và RedisJSON.
2. Tài khoản ứng dụng kết nối được tới host/port và có quyền cần thiết.
3. Các lệnh Search và JSON cần thiết có sẵn.
4. Mạng, TLS, ACL và timeout được cấu hình đúng.
5. Spring AI BOM tương thích với Spring Boot.
6. Redis vector store starter và Redis data client đã được khai báo.
7. Jedis được chọn nếu phiên bản integration yêu cầu JedisConnectionFactory.
8. EmbeddingModel hoạt động và trả vector có số chiều xác định.
9. Index name, prefix, distance metric, algorithm và dimensions được chọn rõ ràng.
10. Metadata fields cần filter và cần trả về đã được khai báo.
11. Persistence, backup, restore và giám sát được thiết kế theo yêu cầu dữ liệu.
12. Có bài kiểm tra ingest một Document, tìm lại bằng câu hỏi và xác minh metadata.

## 16. Luồng tích hợp RedisVectorStore

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["EmbeddingModel"]
    A --> C["RedisVectorStore"]
    C --> D["Redis client / Jedis"]
    D --> E["Redis server"]
    E --> F["RedisJSON documents"]
    E --> G["Redis Search index"]
    B --> H["Embedding vector"]
    H --> C
    C --> I["KNN / range / metadata filter"]
    I --> J["Document results"]
~~~

Khi ingest, **EmbeddingModel** tạo vector cho nội dung; **RedisVectorStore** ghi Document, metadata và vector vào Redis, đồng thời sử dụng Search index để truy vấn. Khi tìm kiếm, cùng embedding model tạo vector cho câu hỏi, Redis thực hiện KNN hoặc truy vấn phù hợp rồi trả các Document tương ứng.

## 17. Tài liệu tham khảo

- [Spring AI Redis Vector Store Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Redis with Spring AI](https://redis.io/docs/latest/integrate/spring-ai/)
- [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/query/vector-search/)
- [Redis Search and Query](https://redis.io/docs/latest/interact/search-and-query/)

Tên artifact, thuộc tính cấu hình và API có thể thay đổi giữa các phiên bản Spring AI. Khi triển khai, hãy dùng tài liệu đúng phiên bản BOM và đối chiếu phiên bản Redis/Redis Stack đang chạy.
