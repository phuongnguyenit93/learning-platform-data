# Thực hiện thêm, tìm kiếm, lọc và xóa qua Spring AI

Redis có thể đóng vai trò vector database khi được triển khai cùng Redis Search and Query (RediSearch). Spring AI cung cấp RedisVectorStore để ứng dụng lưu Document cùng embedding, tìm kiếm theo độ tương đồng, áp dụng metadata filter và xóa dữ liệu qua API VectorStore.

Trong module SPRING_AI_EMBEDDINGS_VECTOR_STORE, Redis là lựa chọn phù hợp khi ứng dụng đã sử dụng Redis hoặc cần kết hợp vector search với các khả năng tìm kiếm của Redis. Bài này thực hiện trọn luồng add → similaritySearch → filter → delete.

## 1. Chuẩn bị Redis Stack

Redis core cung cấp các cấu trúc dữ liệu như string, hash, list và set. Để lập chỉ mục vector và chạy KNN search, Redis cần module Search and Query. Redis Stack cung cấp các thành phần này cùng RedisInsight.

Redis Vector Store hỗ trợ lưu vector và metadata, KNN search, range search, full-text search trên trường TEXT, các distance metric COSINE/L2/IP và thuật toán HNSW/FLAT.

Ví dụ docker-compose.yml cho môi trường thực hành:

~~~yaml
services:
  redis:
    image: redis/redis-stack:latest
    container_name: redis-vector-store
    ports:
      - "6379:6379"
      - "8001:8001"
    volumes:
      - redis-vector-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  redis-vector-data:
~~~

Khởi chạy và kiểm tra:

~~~bash
docker compose up -d
docker exec -it redis-vector-store redis-cli ping
~~~

Kết quả mong đợi là PONG. RedisInsight có thể truy cập tại http://localhost:8001.

Cấu hình trên dành cho local development. Khi triển khai thật, hãy pin phiên bản image, bật xác thực, giới hạn mạng truy cập và cấu hình persistence/backup. Không công khai Redis port ra Internet.

## 2. Thêm dependency và cấu hình kết nối

Dùng Spring AI BOM để quản lý phiên bản dependency. Với Maven, thêm starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-redis</artifactId>
</dependency>
~~~

Ứng dụng cũng cần một EmbeddingModel bean từ provider đã chọn. Starter Redis cung cấp auto-configuration cho RedisVectorStore; Spring AI dùng EmbeddingModel để tạo vector cho document và query.

Ở Spring AI 2.1.x, starter Redis sử dụng JedisConnectionFactory. Khi cả Jedis và Lettuce cùng có trên classpath, Spring Boot có thể chọn Lettuce mặc định; đặt client type thành jedis để RedisVectorStore dùng đúng connection factory:

~~~yaml
spring:
  data:
    redis:
      client-type: jedis
      host: localhost
      port: 6379
      username: default
      password: ""
~~~

Đây là cấu hình local không bật mật khẩu. Môi trường chia sẻ/production cần cấu hình credential qua secret manager hoặc biến môi trường. Kiểm tra yêu cầu client type theo đúng phiên bản Spring AI/Spring Boot của dự án.

## 3. Cấu hình RedisVectorStore và index

Ví dụ application.yml:

~~~yaml
spring:
  data:
    redis:
      client-type: jedis
      host: localhost
      port: 6379
      username: default
      password: ""

  ai:
    vectorstore:
      redis:
        initialize-schema: true
        index-name: spring-ai-index
        prefix: "spring-ai:embedding:"
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
~~~

| Thuộc tính | Ý nghĩa |
|---|---|
| initialize-schema | Cho phép Spring AI tạo Redis Search index khi khởi tạo |
| index-name | Tên index dùng để tìm kiếm |
| prefix | Prefix của Redis key được index |
| dimensions | Số chiều embedding mà index mong đợi |
| distance-metric | COSINE, L2 hoặc IP |
| vector-algorithm | HNSW hoặc FLAT |

initialize-schema mặc định là false; cần bật rõ ràng nếu muốn Spring AI tạo index trong môi trường thực hành. Dimension phải khớp output thật của EmbeddingModel. Thay giá trị 1536 bằng dimension model đang dùng.

Khi schema/index được quản lý bằng migration hoặc công cụ vận hành riêng, đặt initialize-schema: false và bảo đảm index đã tồn tại đúng tên, prefix, dimension và metadata fields trước khi ứng dụng chạy.

## 4. Khai báo metadata fields

Redis Search cần biết kiểu của metadata field được index. Spring AI hỗ trợ ba loại chính:

| Loại | Dùng cho | Ví dụ |
|---|---|---|
| TAG | Phân loại, ID, giá trị so khớp chính xác | tenantId, category, sourceId |
| NUMERIC | So sánh số và khoảng giá trị | revision, year, score |
| TEXT | Full-text search trên nội dung trường | title, description |

Với auto-configuration, khai báo bean List<RedisVectorStore.MetadataField>:

~~~java
import java.util.List;

import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RedisVectorMetadataConfig {

    @Bean
    List<RedisVectorStore.MetadataField> redisMetadataFields() {
        return List.of(
            RedisVectorStore.MetadataField.tag("tenantId"),
            RedisVectorStore.MetadataField.tag("category"),
            RedisVectorStore.MetadataField.tag("sourceId"),
            RedisVectorStore.MetadataField.numeric("revision"),
            RedisVectorStore.MetadataField.text("sourceTitle")
        );
    }
}
~~~

Các field dùng trong filter phải được khai báo đúng loại. revision dùng phép so sánh >= thì khai báo NUMERIC; tenantId và category thường dùng TAG.

Redis lưu các metadata key được gửi cùng document, nhưng kết quả tìm kiếm chỉ trả về các field được khai báo trong metadataFields. Hãy khai báo cả field cần đọc lại như sourceId và sourceTitle, không chỉ field được dùng để lọc.

Nếu thêm metadata field sau khi index đã được tạo, cần tái tạo index để schema mới có hiệu lực. Thêm bean metadata không tự cập nhật index đang chạy. Với dữ liệu thật, cần kế hoạch tạo lại schema và xác minh dữ liệu.

## 5. Thêm Document bằng VectorStore.add

Sau khi Redis và EmbeddingModel sẵn sàng, inject abstraction VectorStore. Spring AI tạo embedding rồi lưu document, vector và metadata vào Redis.

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RedisKnowledgeService {

    private final VectorStore vectorStore;

    public RedisKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<String> addDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Redis Search hỗ trợ tìm kiếm vector và full-text trên index.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "guide",
                    "sourceId", "redis-search-guide",
                    "revision", 1,
                    "sourceTitle", "Redis Search Guide"
                )
            ),
            new Document(
                "Spring AI cung cấp RedisVectorStore để lưu và truy xuất embedding.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "spring-ai",
                    "sourceId", "spring-ai-redis",
                    "revision", 2,
                    "sourceTitle", "Spring AI Redis Integration"
                )
            ),
            new Document(
                "Tài liệu của tenant khác được lưu trong cùng Redis index.",
                Map.of(
                    "tenantId", "tenant-b",
                    "category", "guide",
                    "sourceId", "tenant-b-guide",
                    "revision", 1,
                    "sourceTitle", "Tenant B Guide"
                )
            )
        );

        vectorStore.add(documents);
        return documents.stream().map(Document::getId).toList();
    }
}
~~~

Constructor Document(text, metadata) để Spring AI tạo ID nếu ứng dụng không truyền ID. Khi cần định danh ổn định cho từng chunk, hãy tạo Document với ID do ingestion pipeline quản lý. Lưu ID sau khi thêm để có thể xóa chính xác về sau.

vectorStore.add(documents) là thao tác đồng bộ trong API thông dụng. Với tập tài liệu lớn, chia batch phù hợp với giới hạn token của embedding provider và cấu hình batching của adapter; không gửi toàn bộ kho tài liệu trong một request.

## 6. Tìm kiếm semantic bằng similaritySearch

similaritySearch nhận câu hỏi dạng văn bản. Redis Vector Store dùng EmbeddingModel tạo query vector, sau đó Redis Search thực hiện KNN search trên index.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

public List<Document> search(String query) {
    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

- query: câu hỏi hoặc nội dung cần tìm.
- topK: số kết quả tối đa muốn nhận.
- similarityThreshold: ngưỡng tương đồng để loại kết quả không đạt yêu cầu.

Redis Vector Store hỗ trợ COSINE, L2 và IP; COSINE thường là mặc định. Adapter Redis chuẩn hóa similarity score theo thang 0 đến 1. Ngưỡng 0.70 chỉ là giá trị minh họa; hãy đánh giá trên tập truy vấn đại diện để chọn ngưỡng phù hợp.

Ví dụ, với câu hỏi “Redis lưu và tìm các vector embedding như thế nào?”, kết quả có thể gồm document về Redis Search và Spring AI Redis integration dù câu hỏi không dùng chính xác các từ trong tài liệu.

## 7. Lọc metadata khi tìm kiếm

Metadata filter giới hạn kết quả vào tenant, category hoặc phiên bản tài liệu cụ thể. Redis adapter chuyển portable filter expression của Spring AI thành Redis Search query.

Có thể dùng chuỗi expression:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("cách tìm kiếm embedding trong Redis")
    .topK(10)
    .filterExpression(
        "tenantId == 'tenant-a' && category == 'guide' && revision >= 1"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Hoặc xây dựng expression bằng DSL:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenantId", "tenant-a"),
    b.eq("category", "guide"),
    b.gte("revision", 1)
).build();

SearchRequest request = SearchRequest.builder()
    .query("cách tìm kiếm embedding trong Redis")
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Ví dụ dùng TAG cho tenantId và category, NUMERIC cho revision. Những field này phải được khai báo trong metadata schema trước khi index được tạo.

Trong ứng dụng nhiều tenant, lấy tenantId từ principal hoặc security context phía server. Không nhận tenant tùy ý từ query parameter rồi dùng trực tiếp trong filter. Filter giúp thu hẹp kết quả, còn quyền đọc tài liệu vẫn phải được xác thực ở tầng nghiệp vụ.

Không tự nối chuỗi filter từ input người dùng. Ưu tiên FilterExpressionBuilder để biểu diễn key, operator và value thành các thành phần riêng; chỉ cho phép field và toán tử đã được ứng dụng định nghĩa.

## 8. Xóa Document theo ID

Khi đã biết ID của document, dùng delete(List<String>). Đây là cách phù hợp khi cần xóa chính xác một hoặc một nhóm chunk.

~~~java
public void deleteByIds(List<String> documentIds) {
    vectorStore.delete(documentIds);
}
~~~

Có thể dùng ID trả về từ addDocuments() hoặc ID được lưu trong ingestion catalog. Nếu ID không tồn tại, adapter có thể bỏ qua bản ghi không khớp; không nên xem method hoàn tất là bằng chứng mọi ID đầu vào đã tồn tại.

Với tài liệu được chia thành nhiều chunk, hãy lưu danh sách chunk ID theo sourceId và sourceVersion để xóa đầy đủ. Mỗi chunk cần ID riêng.

## 9. Xóa theo metadata filter

Khi không có sẵn danh sách ID, có thể xóa theo Filter.Expression. Ví dụ xóa mọi chunk thuộc một source trong một tenant:

~~~java
public void deleteSource(String tenantId, String sourceId) {
    FilterExpressionBuilder b = new FilterExpressionBuilder();

    Filter.Expression filter = b.and(
        b.eq("tenantId", tenantId),
        b.eq("sourceId", sourceId)
    ).build();

    vectorStore.delete(filter);
}
~~~

tenantId và sourceId phải có mặt trong metadata của mọi chunk liên quan và được khai báo trong Redis index.

Xóa theo filter là thao tác có ảnh hưởng dữ liệu. Trước khi thực hiện, nên chạy truy vấn kiểm tra cùng điều kiện để biết phạm vi bản ghi bị tác động. Với tác vụ quản trị, ghi audit gồm actor, tenant, source ID, thời điểm và kết quả. Không nhận filter DSL tùy ý từ client.

Sau khi xóa, xác minh bằng semantic search với cùng filter:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.ai.vectorstore.SearchRequest;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression verifyFilter = b.and(
    b.eq("tenantId", "tenant-a"),
    b.eq("sourceId", "redis-search-guide")
).build();

SearchRequest verifyRequest = SearchRequest.builder()
    .query("Redis Search vector")
    .topK(20)
    .filterExpression(verifyFilter)
    .build();

List<Document> remaining = vectorStore.similaritySearch(verifyRequest);
~~~

Đây là bước smoke check qua semantic search. Với nguồn có nhiều chunk hoặc cần xác nhận xóa đầy đủ, hãy đối chiếu thêm số lượng/ID trong source catalog hoặc dùng truy vấn native theo metadata; topK của semantic search không phải phép liệt kê toàn bộ bản ghi. Nếu vẫn thấy document thuộc source đã xóa, kiểm tra metadata ingestion, index schema và điều kiện filter.

## 10. Cập nhật document và xử lý ID ổn định

Khi nội dung tài liệu thay đổi, embedding cũng phải được tạo lại từ nội dung mới. Không chỉ thay text hoặc metadata mà giữ vector cũ, vì vector không còn biểu diễn đúng nội dung.

VectorStore.add(...) là API chung để thêm document. Không nên giả định mọi vector store có cùng ngữ nghĩa upsert khi ID đã tồn tại. Redis Vector Store có API riêng upsert(List<EmbeddedDocument>) cho trường hợp ứng dụng đã tính embedding bên ngoài và gửi document kèm vector. Theo implementation Redis, ghi lại cùng ID sẽ thay thế row hiện có.

Nếu dùng API upsert chuyên biệt, cần bảo đảm vector được tạo từ đúng model và dimension của Redis index. Với pipeline thông thường, có thể quản lý phiên bản tài liệu bằng cách thêm chunk ID mới cho version mới, xác minh kết quả, sau đó xóa chunk ID hoặc filter của version cũ.

Một quy trình thay phiên bản an toàn:

1. Đọc nguồn và tạo chunk mới.
2. Tạo embedding bằng model hiện hành.
3. Thêm chunk mới vào Redis.
4. Kiểm tra số lượng, metadata và semantic search.
5. Chuyển source catalog sang version mới.
6. Xóa version cũ sau khi xác nhận.

## 11. Kiểm tra index bằng Redis CLI

Có thể kiểm tra schema và thống kê index bằng lệnh Redis Search:

~~~bash
docker exec -it redis-vector-store redis-cli FT.INFO spring-ai-index
~~~

FT.INFO cung cấp thông tin index, các field đã khai báo và thống kê indexing. Nếu document đã được ghi nhưng không xuất hiện trong kết quả tìm kiếm, hãy kiểm tra:

- Index name có khớp cấu hình spring.ai.vectorstore.redis.index-name không.
- Key prefix có khớp cấu hình spring.ai.vectorstore.redis.prefix không.
- Dimension của embedding có khớp vector field trong index không.
- Metadata fields cần filter/return đã được khai báo trước khi tạo index chưa.
- Redis Search có báo hash_indexing_failures hay không.

Theo tài liệu Redis Vector Store của Spring AI, vector có độ rộng không khớp index có thể vẫn được ghi thành Redis hash nhưng không được index để tìm kiếm. Bản ghi có thể tồn tại trong Redis nhưng không xuất hiện trong semantic search; bộ đếm hash_indexing_failures trong FT.INFO giúp điều tra.

Nếu thêm metadata field vào index đã có, cần lập kế hoạch tạo lại index. Với dữ liệu thật, hãy xác định cách giữ lại document hash, tạo index mới, xác minh rồi chuyển ứng dụng; không xóa index hoặc dữ liệu tùy tiện.

## 12. Chọn HNSW hay FLAT và distance metric

Redis Vector Store mặc định dùng HNSW cho approximate nearest neighbor search. Có thể chọn FLAT cho tập dữ liệu nhỏ hoặc khi cần kết quả chính xác bằng cách quét đầy đủ.

| Cấu hình | Đặc điểm | Khi cân nhắc |
|---|---|---|
| HNSW | Tìm kiếm gần đúng nhanh, cần bộ nhớ và thời gian xây index | Tập vector lớn, cần latency thấp |
| FLAT | So sánh tuần tự, kết quả chính xác theo phép đo | Tập nhỏ, baseline hoặc cần đối chiếu ANN |
| COSINE | So sánh góc giữa hai vector | Phổ biến với embedding văn bản |
| L2 | Khoảng cách Euclidean | Khi model và bài toán phù hợp metric này |
| IP | Inner product | Khi embedding model được thiết kế để dùng inner product |

HNSW có các tham số M, EF_CONSTRUCTION và EF_RUNTIME. Tăng các tham số này có thể cải thiện recall nhưng làm tăng bộ nhớ, thời gian xây index hoặc latency truy vấn. Bắt đầu với mặc định, đo trên dữ liệu thật rồi điều chỉnh từng tham số.

## 13. Quy trình thực hành end-to-end

Sau khi Redis Stack và ứng dụng Spring Boot đã chạy:

1. Xác nhận EmbeddingModel hoạt động và dimension đúng với Redis index.
2. Khởi động ứng dụng với initialize-schema: true trong môi trường thực hành.
3. Gọi addDocuments() để thêm ba document mẫu.
4. Ghi lại các ID được trả về.
5. Tìm kiếm semantic không filter để xác nhận có kết quả.
6. Tìm kiếm với tenantId == 'tenant-a' và kiểm tra không có document tenant-b.
7. Tìm kiếm theo category và revision để xác nhận metadata filter hoạt động.
8. Xóa một document theo ID.
9. Xóa toàn bộ source bằng filter có cả tenant ID và source ID.
10. Chạy lại truy vấn kiểm chứng sau khi xóa.

| Thao tác | Kết quả mong đợi |
|---|---|
| Add ba document | Redis nhận ba document và tạo embedding |
| Search semantic | Trả về các document liên quan |
| Filter tenant-a | Không trả về document của tenant-b |
| Filter category/revision | Chỉ trả về document thỏa điều kiện |
| Delete một ID | Document tương ứng không còn trong kết quả |
| Delete theo source ID | Tất cả chunk thuộc source trong tenant được xóa |
| Search sau delete | Không còn kết quả thuộc phạm vi đã xóa |

Kiểm thử tích hợp nên chạy với Redis Stack thật. Mock VectorStore chỉ kiểm tra lời gọi method; nó không xác nhận RediSearch index, kiểu metadata, dimension hay filter query hoạt động đúng.

## 14. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tạo được RedisVectorStore bean | Redis connection factory không đúng client type hoặc Redis chưa chạy | Kiểm tra Redis health và spring.data.redis.client-type theo phiên bản |
| add báo lỗi kết nối | Sai host, port, credential hoặc Redis không sẵn sàng | Kiểm tra cấu hình kết nối và trạng thái container |
| Add thành công nhưng search không có kết quả | Index chưa được tạo, prefix sai hoặc vector không được index | Kiểm tra initialize-schema, FT.INFO và hash_indexing_failures |
| Filter không hoạt động | Metadata field chưa khai báo hoặc sai kiểu TAG/NUMERIC/TEXT | Khai báo đúng schema và tạo lại index khi cần |
| Kết quả không có metadata mong đợi | Field không nằm trong metadataFields | Khai báo field cần trả về trong index schema |
| Dimension mismatch | Model trả vector khác chiều index | Kiểm tra dimension thật và cấu hình dimensions |
| Xóa theo source không xóa hết | Chunk thiếu sourceId hoặc tenantId | Chuẩn hóa metadata trên mọi chunk và xác minh filter trước delete |
| Index không nhận field mới | Index cũ được tạo trước khi khai báo metadata field | Tái tạo index theo kế hoạch migration |
| Tìm kiếm chậm khi dữ liệu tăng | HNSW chưa được tune hoặc cấu hình tài nguyên Redis chưa phù hợp | Đo latency/recall, kiểm tra index và điều chỉnh tham số có kiểm soát |

## 15. Bảo mật và vận hành

Redis có thể chứa toàn bộ nội dung chunk, metadata và vector embedding. Cần bảo vệ Redis như một kho dữ liệu ứng dụng:

- Bật xác thực và mã hóa kết nối khi Redis chạy qua mạng.
- Chỉ cho phép ứng dụng và nhóm vận hành được phép truy cập.
- Không đưa mật khẩu Redis vào Git; dùng secret manager hoặc biến môi trường.
- Tách prefix/index giữa các ứng dụng hoặc môi trường để tránh ghi đè dữ liệu.
- Luôn gắn metadata tenant và áp dụng filter từ security context ở server.
- Ghi audit cho thao tác xóa theo ID hoặc filter.
- Theo dõi memory, số lượng key, index size, latency, lỗi indexing và backup/restore.
- Kiểm tra persistence và chính sách backup của Redis; không mặc định Redis in-memory có nghĩa dữ liệu sẽ tự tồn tại sau mọi sự cố.

Nếu dùng Redis làm cache và vector database chung một cụm, cần phân bổ memory, eviction policy và giới hạn tải cẩn thận. Chính sách eviction có thể làm mất vector/index data nếu cấu hình không phù hợp. Với dữ liệu quan trọng, hãy đánh giá persistence, replication và phương án khôi phục trước khi đưa vào production.

## 16. Ghi nhớ

- Redis Vector Store cần Redis Stack hoặc Redis có Search and Query, không chỉ Redis core.
- Dùng spring-ai-starter-vector-store-redis và một EmbeddingModel đã cấu hình.
- initialize-schema mặc định tắt; chỉ bật khi muốn Spring AI tạo index.
- Khai báo metadata fields đúng loại TAG, TEXT hoặc NUMERIC trước khi tạo index.
- VectorStore.add thêm document; similaritySearch tìm theo vector và hỗ trợ metadata filter.
- Xóa theo ID khi biết chính xác chunk ID; xóa theo filter khi cần thu hồi một nhóm dữ liệu.
- Dimension model phải khớp dimension index; kiểm tra FT.INFO nếu document tồn tại nhưng không được tìm thấy.
- Bảo vệ tenant, credential, Redis memory và quy trình xóa dữ liệu.

Khi nắm được cách thêm, tìm kiếm, lọc và xóa, bạn có thể tích hợp Redis Vector Store vào pipeline Spring AI một cách có kiểm soát, đồng thời tận dụng Redis Search cho semantic search và metadata filtering.

## Tài liệu tham khảo

- [Spring AI – Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Redis Search and Query](https://redis.io/docs/latest/develop/ai/search-and-query/)
- [Redis Stack Docker image](https://hub.docker.com/r/redis/redis-stack)
