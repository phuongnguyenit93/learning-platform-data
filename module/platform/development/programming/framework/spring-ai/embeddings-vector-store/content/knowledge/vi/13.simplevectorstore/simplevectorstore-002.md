# Khởi tạo kho vector trong bộ nhớ bằng EmbeddingModel

`SimpleVectorStore` là implementation đơn giản của interface `VectorStore` trong Spring AI. Nó lưu vector, nội dung document và metadata ngay trong bộ nhớ của tiến trình Java, nhờ đó có thể thử nghiệm luồng embedding và similarity search mà không cần cài đặt một vector database riêng.

Để khởi tạo `SimpleVectorStore`, ứng dụng cung cấp một bean `EmbeddingModel`. Store dùng model này để tạo vector khi thêm tài liệu và khi tìm kiếm bằng câu hỏi dạng text. Sau đó, ứng dụng có thể sử dụng interface `VectorStore` thống nhất để thêm document, tìm kiếm theo độ tương đồng và lọc metadata.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, `SimpleVectorStore` phù hợp để học cách phối hợp `EmbeddingModel`, `Document` và `VectorStore` trước khi chuyển sang PGvector hoặc một backend lưu trữ lâu dài.

## 1. SimpleVectorStore hoạt động như thế nào?

`SimpleVectorStore` triển khai interface `VectorStore` và lưu các bản ghi trong một `ConcurrentHashMap`. Mỗi mục được định danh bằng document ID và chứa nội dung, metadata cùng embedding vector.

Luồng nạp dữ liệu:

1. Ứng dụng tạo một hoặc nhiều `Document` có nội dung và metadata.
2. Ứng dụng gọi `vectorStore.add(documents)`.
3. `SimpleVectorStore` dùng `EmbeddingModel` đã được truyền vào builder để tạo vector cho từng document.
4. Store lưu vector cùng nội dung và metadata trong bộ nhớ.

Luồng tìm kiếm:

1. Ứng dụng gửi câu hỏi qua `SearchRequest`.
2. Store dùng cùng `EmbeddingModel` để chuyển câu hỏi thành query vector.
3. `SimpleVectorStore` tính cosine similarity giữa query vector và các vector đã lưu.
4. Store trả về tối đa `topK` document phù hợp, có thể áp dụng ngưỡng tương đồng và metadata filter.

```mermaid
flowchart TD
    A["Document + metadata"] --> B["VectorStore.add()"]
    E["EmbeddingModel"] --> B
    B --> C["Embedding vector"]
    C --> D[("SimpleVectorStore trong RAM")]
    Q["Câu hỏi"] --> F["SearchRequest"]
    E --> F
    F --> G["Tạo query embedding"]
    D --> H["Cosine similarity + metadata filter"]
    G --> H
    H --> I["Top-k Documents"]
```

Điểm quan trọng là `VectorStore.add()` tự gọi embedding model. Khi dùng API tìm kiếm với query text, vector store cũng tự tạo embedding cho câu hỏi. Ứng dụng không cần tự gọi `embeddingModel.embed()` rồi truyền vector vào `add()` trong luồng thông thường.

## 2. Chuẩn bị dependency

`SimpleVectorStore` nằm trong module vector store chung của Spring AI. Ứng dụng cần dependency `spring-ai-vector-store` và một implementation `EmbeddingModel`, ví dụ OpenAI.

Ví dụ Maven với Spring AI 2.1.0 BOM:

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
        <artifactId>spring-ai-vector-store</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Nếu ứng dụng đã dùng một provider embedding khác, thay OpenAI starter bằng starter tương ứng. Import BOM để các module Spring AI dùng cùng một phiên bản. Spring AI 2.1.x yêu cầu Java 17 trở lên và Spring Boot 4.2.x; với dòng Spring Boot cũ hơn, cần chọn dòng Spring AI tương thích.

Cấu hình ví dụ trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
```

API key nên được lấy từ biến môi trường hoặc secret manager, không ghi trực tiếp vào repository. Nếu dùng provider chạy local, cấu hình endpoint và model theo starter tương ứng.

## 3. Khởi tạo SimpleVectorStore bằng EmbeddingModel

`SimpleVectorStore` có static builder nhận một `EmbeddingModel`. Có thể khai báo bean trong lớp cấu hình Spring:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class VectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

Spring Boot tự cấu hình bean `EmbeddingModel` từ starter của provider. Khi tạo `ApplicationContext`, Spring truyền bean đó vào phương thức `vectorStore(...)`, rồi đăng ký `SimpleVectorStore` dưới kiểu interface `VectorStore`.

Khai báo bean dưới kiểu `VectorStore` giúp service phụ thuộc vào abstraction chung. Khi chuyển sang PGvector hoặc backend khác, service có thể tiếp tục dùng cùng API; phần thay đổi chủ yếu nằm ở cấu hình bean và dependency.

Nếu cần gọi các phương thức riêng như `save()` hoặc `load()` của `SimpleVectorStore`, có thể khai báo kiểu bean cụ thể:

```java
@Bean
SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
    return SimpleVectorStore.builder(embeddingModel).build();
}
```

Trong trường hợp này, bean `SimpleVectorStore` vẫn có thể được inject vào tham số kiểu `VectorStore` vì class triển khai interface đó. Chỉ nên đăng ký một bean vector store cho cùng mục đích để tránh xung đột injection.

## 4. Thêm Document và tạo embedding

Sau khi có bean `VectorStore`, ứng dụng có thể tạo document rồi thêm vào store:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexer {

    private final VectorStore vectorStore;

    public KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexSampleDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Nhân viên cần được cấp quyền theo vai trò đã phê duyệt.",
                Map.of("category", "access-control", "source", "policy-001")
            ),
            new Document(
                "Khi nhân viên nghỉ việc, tài khoản phải được vô hiệu hóa.",
                Map.of("category", "identity-lifecycle", "source", "policy-002")
            )
        );

        vectorStore.add(documents);
    }
}
```

`add()` nhận danh sách document, tạo embedding cho nội dung và lưu vector cùng metadata. Metadata không tự động thay thế nội dung cần embedding; nó được lưu để truy vết hoặc lọc khi tìm kiếm.

Nếu cần định danh ổn định cho tài liệu, có thể truyền ID rõ ràng khi tạo `Document`:

```java
Document document = new Document(
    "policy-003",
    "Quy trình phê duyệt quyền truy cập.",
    Map.of("source", "access-policy")
);
```

Trong pipeline ingest thực tế, nên quản lý ID nguồn nhất quán để nhận biết document, cập nhật hoặc xóa đúng bản ghi. Với `SimpleVectorStore`, dữ liệu nằm trong map theo ID document; không nên dựa vào ID tự sinh nếu ứng dụng cần nhận diện cùng một tài liệu qua nhiều lần nạp.

## 5. Tìm kiếm tương đồng

Sau khi thêm tài liệu, có thể tìm kiếm bằng `similaritySearch`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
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

`topK(5)` yêu cầu tối đa năm kết quả. `similarityThreshold(0.70)` đặt ngưỡng tương đồng cho kết quả được trả về. Giá trị ngưỡng phù hợp cần được đánh giá trên dữ liệu và câu hỏi thực tế; không nên xem một giá trị cố định là chuẩn chung cho mọi embedding model.

`SimpleVectorStore` dùng cosine similarity để xếp hạng. Vì implementation đối chiếu với các vector đang lưu trong bộ nhớ, thời gian tìm kiếm tăng theo số lượng vector. Đây là một đặc điểm quan trọng khi đánh giá khả năng mở rộng.

## 6. Kết hợp metadata filter

`SimpleVectorStore` cũng hỗ trợ filter expression trên metadata. Ví dụ chỉ tìm tài liệu thuộc nhóm `access-control`:

```java
SearchRequest request = SearchRequest.builder()
    .query("Ai được phép truy cập hệ thống?")
    .topK(5)
    .filterExpression("category == 'access-control'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Có thể kết hợp nhiều điều kiện:

```java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình cấp quyền")
    .topK(5)
    .filterExpression("category == 'access-control' && source == 'policy-001'")
    .build();
```

Filter giúp giới hạn tài liệu theo metadata trước khi sử dụng kết quả. Khi chuyển sang một vector store khác, cần kiểm tra tập toán tử filter mà backend hỗ trợ.

## 7. Lưu và nạp lại dữ liệu bằng JSON

Mặc định, `SimpleVectorStore` giữ dữ liệu trong bộ nhớ của tiến trình. Khi ứng dụng dừng, nội dung trong map không còn tồn tại. Để giữ lại một snapshot giữa các lần chạy, class cung cấp `save(File)` và `load(File)`; cũng có overload `load(Resource)`.

Ví dụ lưu snapshot:

```java
import java.io.File;

simpleVectorStore.save(new File("data/knowledge-vectors.json"));
```

Nạp snapshot khi ứng dụng khởi động:

```java
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;

Path snapshot = Path.of("data/knowledge-vectors.json");

if (Files.exists(snapshot)) {
    simpleVectorStore.load(snapshot.toFile());
}
```

`save()` tuần tự hóa nội dung store ra JSON; `load()` đọc dữ liệu JSON và khôi phục vào bộ nhớ. Đây là cơ chế snapshot đơn giản, không phải database có transaction, backup, replication hoặc đồng bộ nhiều instance. Ứng dụng cần chủ động xác định thời điểm lưu, vị trí file, quyền truy cập và quy trình khôi phục.

File snapshot có thể chứa nội dung tài liệu, metadata và embedding vector. Hãy bảo vệ file như dữ liệu nguồn, giới hạn quyền đọc/ghi và không lưu trong thư mục public. Nếu cần độ bền dữ liệu hoặc nhiều instance cùng truy cập, nên dùng vector database phù hợp.

## 8. Đảm bảo EmbeddingModel nhất quán

`SimpleVectorStore` nhận một `EmbeddingModel` ngay khi khởi tạo. Model đó được sử dụng để tạo vector cho tài liệu và query text. Các vector cần nằm trong cùng không gian embedding để phép đo tương đồng có ý nghĩa.

Những điều cần giữ nhất quán:

- Dùng cùng provider và model version cho quá trình nạp tài liệu và tìm kiếm.
- Không thay embedding model rồi tiếp tục tìm trên vector cũ mà chưa tạo lại embedding.
- Bảo đảm số chiều của vector phù hợp với model đã chọn.
- Giữ nguyên quy tắc tiền xử lý văn bản và cách tạo chunk giữa ingest và truy vấn.
- Khi thay model hoặc cấu hình embedding, tạo lại snapshot/index từ tài liệu nguồn.

Nếu ứng dụng dùng embedding model từ xa, mỗi lần thêm tài liệu hoặc tìm kiếm bằng query text có thể phát sinh request tới provider. Nạp dữ liệu theo batch, tránh embedding lặp lại và theo dõi chi phí/quota của provider.

## 9. Kiểm thử nhanh với Spring Boot

Có thể viết một integration test nhỏ để xác nhận bean được khởi tạo và luồng ghi/tìm kiếm hoạt động:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SimpleVectorStoreIntegrationTest {

    @Autowired
    VectorStore vectorStore;

    @Test
    void shouldIndexAndRetrieveDocument() {
        vectorStore.add(List.of(
            new Document("Quyền truy cập phải được phê duyệt theo vai trò.")
        ));

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("Ai phê duyệt quyền truy cập?")
                .topK(1)
                .build()
        );

        assertThat(results).isNotEmpty();
    }
}
```

Test trên gọi embedding model thật, do đó cần cấu hình provider, credentials và kết nối mạng nếu dùng dịch vụ từ xa. Trong CI, nên dùng tài khoản kiểm thử hoặc một embedding model giả lập để tránh phụ thuộc quota và chi phí bên ngoài.

## 10. Giới hạn của SimpleVectorStore

`SimpleVectorStore` được thiết kế cho mục đích thử nghiệm và minh họa, không dành cho production. Một số giới hạn quan trọng:

- Dữ liệu nằm trong heap của một tiến trình; bộ nhớ tăng theo số lượng và kích thước vector cùng nội dung/metadata.
- Tìm kiếm cosine similarity đối chiếu các vector đã lưu, không sử dụng một vector index chuyên dụng như HNSW hoặc IVF.
- Không có transaction, replication, sharding hoặc cơ chế đồng bộ giữa nhiều instance.
- Dữ liệu mất khi tiến trình dừng nếu ứng dụng không chủ động lưu và nạp snapshot JSON.
- Snapshot JSON không thay thế chiến lược backup, migration và phục hồi dữ liệu của một database.
- Các request embedding vẫn phụ thuộc vào `EmbeddingModel`; in-memory store không loại bỏ chi phí hoặc độ trễ của provider.

Vì vậy, nên dùng `SimpleVectorStore` để học API, viết demo, tạo test hoặc kiểm chứng một pipeline nhỏ. Khi dữ liệu cần tồn tại lâu dài, truy cập đồng thời từ nhiều instance, có yêu cầu vận hành hoặc cần truy vấn nhanh ở quy mô lớn, hãy chuyển sang một vector store chuyên dụng như PGvector.

## 11. Quy trình áp dụng

1. Chọn một provider và cấu hình bean `EmbeddingModel`.
2. Thêm module `spring-ai-vector-store` và tạo bean `SimpleVectorStore.builder(embeddingModel).build()`.
3. Chuẩn bị `Document` có nội dung phù hợp và metadata cần truy vết/lọc.
4. Gọi `VectorStore.add()` để store tạo embedding và lưu document trong bộ nhớ.
5. Tìm kiếm bằng `SearchRequest`, điều chỉnh `topK`, threshold và filter theo tập truy vấn thử nghiệm.
6. Nếu cần giữ dữ liệu qua lần chạy, chủ động gọi `save()` và `load()` với file snapshot được bảo vệ.
7. Đánh giá số lượng vector, mức dùng heap, latency và chi phí embedding.
8. Chuyển sang vector database chuyên dụng khi ứng dụng vượt khỏi phạm vi demo hoặc kiểm thử.

`SimpleVectorStore` giúp minh họa đầy đủ cách `EmbeddingModel` và `VectorStore` phối hợp: model tạo vector, store giữ vector cùng document, rồi tìm kiếm theo cosine similarity. Khi nắm được luồng này, ứng dụng có thể chuyển sang backend lưu trữ khác mà vẫn giữ phần lớn logic làm việc với `Document` và `VectorStore`.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Vector Databases và SimpleVectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.x API – SimpleVectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SimpleVectorStore.html)
- [Spring AI 2.1.x API – EmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)
- [Spring AI 2.1.0 – Project Setup](https://docs.spring.io/spring-ai/reference/getting-started.html)
