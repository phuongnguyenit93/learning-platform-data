# Cấu hình QdrantVectorStore và kết nối đến dịch vụ Qdrant

Qdrant là một vector database chuyên dụng để lưu vector, payload và thực hiện tìm kiếm láng giềng gần nhất. Trong Spring AI, `QdrantVectorStore` triển khai interface `VectorStore`, giúp ứng dụng thêm `Document`, tạo embedding thông qua `EmbeddingModel` và truy xuất tài liệu tương đồng mà không phải tự viết các lời gọi Qdrant API cho từng nghiệp vụ.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, luồng cơ bản gồm ba thành phần: `EmbeddingModel` chuyển nội dung thành vector, dịch vụ Qdrant lưu vector cùng payload, còn `QdrantVectorStore` kết nối hai thành phần đó với API Spring AI. Bài này tập trung vào tích hợp Qdrant; Milvus là một backend khác và có starter, client cùng cấu hình riêng.

## 1. Kiến trúc tích hợp

Qdrant tổ chức dữ liệu thành **collection** và **point**:

- Collection là vùng chứa các point có cấu hình vector tương thích, gồm kích thước vector và distance metric.
- Point có ID, một hoặc nhiều vector và payload JSON.
- Payload lưu nội dung document cùng metadata để ứng dụng truy xuất và lọc.
- Vector được dùng để xếp hạng các point gần với vector truy vấn.

Spring AI ánh xạ `Document` vào point của Qdrant. Nội dung document được lưu trong payload field cấu hình bởi `content-field-name` (mặc định `doc_content`); các metadata khác cũng được đưa vào payload. Vector được tạo từ `EmbeddingModel` và lưu trong collection.

```mermaid
flowchart LR
    A["Spring Boot application"] --> B["QdrantVectorStore"]
    E["EmbeddingModel"] --> B
    B -->|"gRPC"| C["Qdrant service"]
    C --> D[("Collection")]
    D --> P["Points: ID + vector + payload"]
    B -->|"Document results"| A
```

`QdrantVectorStore` sử dụng Qdrant Java client qua gRPC. Qdrant cũng cung cấp REST API để quản trị và kiểm tra dịch vụ; hai giao thức có cổng mặc định khác nhau. Cấu hình Spring AI `port` là cổng gRPC, mặc định `6334`, không phải cổng REST `6333`.

## 2. Khởi chạy Qdrant

Để học và thử nghiệm, có thể chạy một Qdrant node bằng Docker:

```bash
docker run --name qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```

Hai cổng quan trọng:

| Cổng | Giao thức | Mục đích |
|---:|---|---|
| `6333` | HTTP/REST | API quản trị, dashboard và health/metrics endpoint |
| `6334` | gRPC | Kết nối client gRPC, trong đó có tích hợp `QdrantVectorStore` của Spring AI |
| `6335` | Nội bộ cluster | Giao tiếp giữa các node trong distributed deployment |

Có thể kiểm tra REST endpoint trên máy host:

```bash
curl http://localhost:6333/
```

Nếu ứng dụng Spring Boot chạy trực tiếp trên máy host, host thường là `localhost`. Nếu ứng dụng chạy trong container cùng Docker network, dùng tên service/container, ví dụ `qdrant`, thay vì `localhost` vì `localhost` khi đó trỏ vào chính container ứng dụng.

Volume `qdrant_storage` giữ dữ liệu Qdrant ngoài vòng đời container. Nếu bỏ volume, dữ liệu trong filesystem của container có thể mất khi container bị xóa. Trong production, cần chọn loại volume và filesystem phù hợp với yêu cầu lưu trữ của Qdrant; không dùng một volume tạm thời cho dữ liệu cần giữ.

Qdrant local mặc định có thể chạy mà không cần API key. Cấu hình này phù hợp với môi trường phát triển được cô lập. Không mở các cổng Qdrant ra Internet khi chưa bật xác thực, TLS và chính sách mạng phù hợp.

Với Qdrant Cloud hoặc endpoint tự host có bật bảo mật, cấu hình API key và TLS, ví dụ:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: ${QDRANT_HOST}
        port: 6334
        api-key: ${QDRANT_API_KEY}
        use-tls: true
```

Không dùng `use-tls: false` cho endpoint cloud yêu cầu TLS. Nếu tổ chức dùng chứng thư CA riêng, cần cấu hình trust chain cho gRPC client theo hướng dẫn của Qdrant Java client và môi trường triển khai.

## 3. Thêm dependency Spring AI

Spring AI 2.1.0 cung cấp starter cho Qdrant:

```xml
<properties>
    <spring-ai.version>2.1.0</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Qdrant starter cung cấp auto-configuration cho `QdrantVectorStore`. OpenAI starter trong ví dụ cung cấp `EmbeddingModel`; có thể thay bằng provider embedding khác được Spring AI hỗ trợ. Import BOM để các module Spring AI sử dụng phiên bản đồng bộ.

Với Gradle:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.ai:spring-ai-starter-vector-store-qdrant"
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
```

## 4. Cấu hình kết nối bằng application.yml

Khi đã có Qdrant service và các starter, cấu hình endpoint, collection và embedding model trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
        dimensions: 1536
    vectorstore:
      qdrant:
        host: ${QDRANT_HOST:localhost}
        port: ${QDRANT_GRPC_PORT:6334}
        # Bỏ qua khi Qdrant local không bật xác thực.
        # api-key: ${QDRANT_API_KEY}
        collection-name: knowledge
        content-field-name: doc_content
        use-tls: false
        dimensions: 1536
        initialize-schema: true
```

Các thuộc tính kết nối chính:

| Property | Ý nghĩa | Mặc định |
|---|---|---|
| `spring.ai.vectorstore.qdrant.host` | Hostname hoặc địa chỉ Qdrant | `localhost` |
| `spring.ai.vectorstore.qdrant.port` | Cổng gRPC của Qdrant | `6334` |
| `spring.ai.vectorstore.qdrant.api-key` | API key nếu Qdrant yêu cầu xác thực | Không có |
| `spring.ai.vectorstore.qdrant.collection-name` | Tên collection được sử dụng | `vector_store` |
| `spring.ai.vectorstore.qdrant.content-field-name` | Payload field chứa nội dung document | `doc_content` |
| `spring.ai.vectorstore.qdrant.use-tls` | Bật TLS khi kết nối | `false` |
| `spring.ai.vectorstore.qdrant.dimensions` | Kích thước vector của collection | Lấy từ collection có sẵn hoặc `EmbeddingModel` nếu không đặt |
| `spring.ai.vectorstore.qdrant.initialize-schema` | Cho phép tạo collection nếu chưa có | `false` |

Trong ví dụ, `text-embedding-3-small` được cấu hình tạo vector 1.536 chiều. `dimensions` của Qdrant phải khớp với số chiều thực tế của embedding model. Nếu model tạo vector 3.072 chiều nhưng collection được tạo với 1.536 chiều, Qdrant sẽ từ chối thao tác ghi vector không tương thích.

Spring AI 2.1.0 mặc định `initialize-schema` là `false`. Khi đặt `true`, `QdrantVectorStore` có thể tạo collection nếu collection chưa tồn tại; cấu hình mặc định của collection dùng cosine distance. Trong production, nên tạo và quản lý collection có chủ đích, sau đó để `initialize-schema: false`.

## 5. Tạo collection và chọn vector dimensions

Qdrant collection cần xác định vector size và distance metric. Ví dụ tạo collection qua REST API:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge" \
  -H "Content-Type: application/json" \
  -d '{
    "vectors": {
      "size": 1536,
      "distance": "Cosine"
    }
  }'
```

Trong ví dụ này:

- `size` là số chiều của embedding model.
- `distance` xác định phép đo dùng để so sánh vector; `Cosine` là lựa chọn phổ biến cho embedding văn bản.

Một số distance metric Qdrant hỗ trợ gồm `Cosine`, `Dot` và `Euclid`. Hãy chọn metric phù hợp với model và cách đánh giá truy xuất. Không nên đổi metric chỉ bằng cách sửa property của Spring AI sau khi collection đã được tạo; cấu hình thực tế thuộc về collection trong Qdrant.

Khi collection đã tồn tại, kiểm tra cấu hình collection qua REST API hoặc dashboard trước khi kết nối. Spring AI không thể tự chuyển đổi vector cũ sang số chiều mới. Nếu thay model hoặc dimensions, cần tạo collection mới và tái lập chỉ mục.

## 6. Auto-configuration và sử dụng VectorStore

Khi starter được thêm và cấu hình hợp lệ, Spring Boot tự tạo `QdrantVectorStore` cùng bean `VectorStore`. Ứng dụng có thể inject interface `VectorStore`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeService {

    private final VectorStore vectorStore;

    public KnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexPolicies() {
        List<Document> documents = List.of(
            new Document(
                "Quyền truy cập phải được phê duyệt theo vai trò công việc.",
                Map.of("category", "access-control", "source", "policy-001")
            ),
            new Document(
                "Tài khoản cần được vô hiệu hóa khi nhân viên nghỉ việc.",
                Map.of("category", "identity-lifecycle", "source", "policy-002")
            )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Khi gọi `add()`, `QdrantVectorStore` dùng `EmbeddingModel` đã cấu hình để tạo vector cho nội dung document, rồi ghi point vào collection. Khi tìm kiếm với query text, store tạo query embedding và yêu cầu Qdrant tìm các point gần nhất. Kết quả được chuyển lại thành `Document`.

`topK(5)` là số kết quả tối đa muốn nhận. `similarityThreshold(0.70)` giới hạn mức tương đồng theo semantics của Spring AI và implementation. Cần thử nghiệm ngưỡng trên tập truy vấn thực tế; không xem 0.70 là giá trị đúng cho mọi model và metric.

## 7. Lọc metadata bằng Filter DSL

Qdrant lưu metadata trong payload của point và hỗ trợ filter theo các trường payload. Spring AI chuyển biểu thức filter portable thành filter native của Qdrant.

Ví dụ lọc theo danh mục và nguồn:

```java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình phê duyệt quyền truy cập")
    .topK(5)
    .filterExpression(
        "category == 'access-control' && source == 'policy-001'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Có thể dùng DSL Java:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("category", "access-control"),
    b.in("source", "policy-001", "policy-002")
).build();

SearchRequest request = SearchRequest.builder()
    .query("Ai được quyền truy cập hệ thống?")
    .topK(10)
    .filterExpression(filter)
    .build();
```

Tên metadata key và kiểu giá trị phải nhất quán giữa lúc ingest và truy vấn. Với collection lớn, có thể tạo payload index cho các trường thường xuyên lọc để cải thiện hiệu năng; cấu hình index payload là tính năng Qdrant native và cần được quản lý theo schema collection.

Metadata filter không thay thế authorization. Nếu dữ liệu phân vùng theo tenant, tenant ID phải lấy từ danh tính đã xác thực ở phía server và được đưa vào filter bắt buộc. Không tin tenant ID do client tự truyền.

## 8. Kết nối collection có sẵn

Khi tích hợp với collection đã được tạo bởi ứng dụng khác, cần kiểm tra:

- Collection name đúng với cấu hình `collection-name`.
- Vector size tương thích với `EmbeddingModel`.
- Distance metric phù hợp với model và cấu hình truy vấn.
- Payload chứa nội dung ở đúng field mà Spring AI mong đợi.
- Metadata được lưu dưới dạng mà filter expression có thể truy cập.

Spring AI mặc định dùng payload field `doc_content` cho nội dung document. Nếu collection hiện tại lưu nội dung ở `page_content`, `text` hoặc `content`, cấu hình lại:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: ${QDRANT_HOST}
        port: 6334
        collection-name: existing_knowledge
        content-field-name: page_content
        initialize-schema: false
```

`initialize-schema: false` phù hợp khi collection đã được quản lý bên ngoài. Nếu tên content field không khớp payload thực tế, Spring AI có thể không khôi phục được nội dung document dù vector search vẫn tìm được point.

Không nên kết nối một collection chỉ có vector mà không có payload nội dung/metadata tương thích rồi kỳ vọng `VectorStore` tự tái tạo nội dung nguồn. Hãy xác định rõ mapping dữ liệu trước khi tích hợp.

## 9. Cấu hình thủ công bằng QdrantClient

Nếu không dùng Spring Boot auto-configuration, có thể tạo `QdrantClient` và `QdrantVectorStore` bằng builder. Khi đó dùng module `spring-ai-qdrant-store`:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-qdrant-store</artifactId>
</dependency>
```

Ví dụ cấu hình bean:

```java
import io.qdrant.client.QdrantClient;
import io.qdrant.client.QdrantGrpcClient;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.qdrant.QdrantVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QdrantConfiguration {

    @Bean
    QdrantClient qdrantClient() {
        QdrantGrpcClient.Builder builder = QdrantGrpcClient.newBuilder(
            System.getenv().getOrDefault("QDRANT_HOST", "localhost"),
            Integer.parseInt(System.getenv().getOrDefault(
                "QDRANT_GRPC_PORT", "6334")),
            Boolean.parseBoolean(System.getenv().getOrDefault(
                "QDRANT_USE_TLS", "false"))
        );

        String apiKey = System.getenv("QDRANT_API_KEY");
        if (apiKey != null && !apiKey.isBlank()) {
            builder.withApiKey(apiKey);
        }

        return new QdrantClient(builder.build());
    }

    @Bean
    VectorStore vectorStore(
            QdrantClient qdrantClient,
            EmbeddingModel embeddingModel) {
        return QdrantVectorStore.builder(qdrantClient, embeddingModel)
            .collectionName("knowledge")
            .contentFieldName("doc_content")
            .initializeSchema(false)
            .build();
    }
}
```

Ví dụ này giả định collection `knowledge` đã được tạo trước. Nếu muốn builder khởi tạo collection, có thể bật `.initializeSchema(true)`; hãy bảo đảm dimensions từ model phù hợp với collection cần tạo. Cấu hình API key và TLS theo môi trường, không đặt secret trực tiếp trong mã nguồn.

Không nên đồng thời bật auto-configuration và tự khai báo một bean `VectorStore` cùng vai trò nếu chưa kiểm soát điều kiện tạo bean. Khi chuyển sang cấu hình thủ công, hãy dùng module library thay vì starter auto-configuration để tránh đăng ký trùng.

## 10. Upsert và xử lý tài liệu cập nhật

Qdrant hỗ trợ upsert point theo ID. `QdrantVectorStore` có triển khai upsert với `EmbeddedDocument`, cho phép ghi document cùng embedding đã được tạo ở một bước khác. Khi ghi lại cùng ID, point tương ứng được thay thế, giúp một lần chạy ingest lặp lại không tạo bản ghi trùng nếu ID được giữ ổn định.

Điều này hữu ích khi đồng bộ dữ liệu:

1. Tạo ID ổn định từ ID tài liệu nguồn và định danh chunk.
2. Tạo embedding cho nội dung mới.
3. Upsert point với cùng ID để thay payload/vector cũ.
4. Xóa các point không còn xuất hiện trong nguồn bằng danh sách ID đã đối soát.

Nếu mỗi lần ingest đều tạo ID ngẫu nhiên, Qdrant có thể giữ nhiều point đại diện cho cùng một tài liệu. Hãy xác định chính sách ID, version và xóa dữ liệu cũ trong pipeline ingest.

## 11. Kiểm tra kết nối và xử lý lỗi

Sau khi cấu hình, nên kiểm tra theo từng lớp:

1. Qdrant service đang chạy và cổng gRPC đã được expose.
2. Ứng dụng phân giải đúng hostname từ môi trường chạy thực tế.
3. API key và TLS phù hợp với chế độ bảo mật của Qdrant.
4. Collection tồn tại hoặc `initialize-schema` được bật có chủ đích.
5. Vector dimensions của collection khớp với `EmbeddingModel`.
6. Ứng dụng có thể ghi một document thử và tìm kiếm lại document đó.

Các lỗi thường gặp:

| Hiện tượng | Nguyên nhân có thể gặp | Cách kiểm tra |
|---|---|---|
| Connection refused | Qdrant chưa chạy hoặc cổng gRPC chưa expose | Kiểm tra container, network và port `6334` |
| Timeout hoặc UnknownHost | Sai hostname hoặc ứng dụng/container khác network | Kiểm tra DNS và Docker network; không dùng `localhost` giữa hai container |
| Unauthorized | API key thiếu hoặc sai | Kiểm tra secret và cấu hình auth phía Qdrant |
| TLS handshake failed | `use-tls` không khớp endpoint | Kiểm tra endpoint cloud/self-hosted và chứng thư TLS |
| Collection not found | Collection chưa tạo và `initialize-schema=false` | Tạo collection trước hoặc bật initialization trong môi trường phù hợp |
| Vector dimension mismatch | Model và collection có số chiều khác nhau | Đối chiếu model, dimensions và collection configuration |
| Nội dung Document rỗng khi đọc lại | `content-field-name` không khớp payload | Kiểm tra payload field của collection và cấu hình Spring AI |
| Filter không trả kết quả | Metadata key/kiểu dữ liệu không khớp | Kiểm tra payload và biểu thức filter |
| Lỗi ghi batch | Batch lớn hoặc giới hạn dịch vụ/tài nguyên | Điều chỉnh batching strategy, kích thước lô và retry |

Spring AI sử dụng `TokenCountBatchingStrategy` mặc định để chia batch embedding theo giới hạn token. Khi ingest lượng tài liệu lớn, hãy điều chỉnh batching theo giới hạn của embedding provider và Qdrant, theo dõi latency, retry và số point được ghi thành công.

## 12. Vận hành an toàn và production

Một số nguyên tắc khi đưa Qdrant vào môi trường dùng chung:

- Bật API key và TLS cho endpoint không nằm trong mạng tin cậy; không công khai cổng quản trị hoặc gRPC không xác thực.
- Lưu API key trong secret manager hoặc biến môi trường được quản lý; không commit vào Git hoặc ghi log.
- Dùng volume bền vững và thiết lập backup/snapshot phù hợp với RPO/RTO.
- Đặt tên collection theo môi trường hoặc miền dữ liệu; tránh dùng chung collection giữa các ứng dụng không cùng schema.
- Đồng bộ dimensions, distance metric, model ID và phiên bản embedding với collection.
- Tạo payload index cho các metadata filter thường xuyên dùng, sau khi đo hiệu năng và xác nhận kiểu dữ liệu.
- Theo dõi số point, kích thước payload, RAM, disk, latency, lỗi gRPC và chất lượng truy xuất.
- Khi thay embedding model hoặc dimensions, tạo collection mới, tái embedding và chuyển traffic có kiểm soát; không trộn vector từ hai không gian embedding trong cùng collection.
- Đặt giới hạn batch, concurrency và retry để tránh làm quá tải embedding provider hoặc Qdrant.

Qdrant hỗ trợ REST API và gRPC. Spring AI dùng gRPC client trong tích hợp này; REST có thể dùng cho thao tác quản trị, health check hoặc kiểm tra collection. Khi cần tính năng Qdrant native chưa được expose qua interface `VectorStore`, có thể truy cập `QdrantClient` thông qua API native của `QdrantVectorStore`, nhưng nên giữ phần phụ thuộc vendor trong adapter riêng để dễ thay thế backend.

## 13. Quy trình tích hợp đề xuất

1. Chọn embedding model và xác định số chiều vector.
2. Khởi chạy Qdrant, expose cổng gRPC `6334` và bảo đảm ứng dụng truy cập được hostname.
3. Thêm `spring-ai-starter-vector-store-qdrant` cùng starter của `EmbeddingModel` và import Spring AI BOM.
4. Cấu hình `host`, `port`, API key, TLS, collection name, content field và dimensions.
5. Tạo collection trước hoặc bật `initialize-schema` có chủ đích; kiểm tra distance metric và vector size.
6. Inject `VectorStore`, thêm một vài `Document`, sau đó tìm kiếm bằng `SearchRequest`.
7. Kiểm tra metadata filter, payload mapping, upsert và xử lý cập nhật/xóa tài liệu.
8. Thiết lập volume, secret, backup, monitoring và batch limits trước khi đưa vào môi trường production.

Khi kết nối đúng, `QdrantVectorStore` cho phép ứng dụng Spring AI dùng cùng abstraction `VectorStore` để ingest và truy xuất tài liệu. Việc quản lý Qdrant collection, vector dimensions, payload field và kết nối gRPC rõ ràng giúp tránh phần lớn lỗi tích hợp ban đầu và tạo nền tảng để tối ưu tìm kiếm khi dữ liệu tăng.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI 2.1.x API – QdrantVectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/qdrant/QdrantVectorStore.html)
- [Spring AI 2.1.x API – QdrantVectorStore.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/qdrant/QdrantVectorStore.Builder.html)
- [Qdrant – API and gRPC interfaces](https://qdrant.tech/documentation/interfaces/)
- [Qdrant – Collections](https://qdrant.tech/documentation/manage-data/collections/)
- [Qdrant – Create collection API](https://api.qdrant.tech/api-reference/collections/create-collection)
