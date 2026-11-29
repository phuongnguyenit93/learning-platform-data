# Vai trò của SimpleVectorStore trong học tập và kiểm thử

`SimpleVectorStore` là implementation lưu vector ngay trong bộ nhớ của tiến trình Java. Nó triển khai hợp đồng `VectorStore` của Spring AI, nên bạn có thể thêm `Document`, tìm kiếm theo độ tương đồng và xóa dữ liệu bằng các API quen thuộc mà không cần dựng PostgreSQL, PGvector hay một dịch vụ vector database riêng.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, `SimpleVectorStore` phù hợp để học vòng đời của dữ liệu vector, thử nghiệm `EmbeddingModel`, kiểm tra metadata filter và viết test cho các service đang phụ thuộc `VectorStore`. Đây là công cụ học tập và kiểm thử; tài liệu Spring AI nêu rõ implementation này chỉ dành cho testing hoặc demonstration, không được thiết kế để vận hành production.

## 1. SimpleVectorStore là gì?

`SimpleVectorStore` là một vector store đơn giản, chạy trong cùng JVM với ứng dụng. Implementation hiện hành sử dụng `ConcurrentHashMap` để giữ dữ liệu theo ID của `Document`. Mỗi entry lưu nội dung văn bản, metadata và vector embedding tương ứng.

Khi ứng dụng gọi `add`, store sử dụng `EmbeddingModel` được truyền vào builder để tạo vector cho nội dung tài liệu rồi lưu kết quả vào map. Khi gọi `similaritySearch`, store tạo embedding cho câu hỏi và so sánh với các vector đã lưu. Tìm kiếm dùng cosine similarity trên toàn bộ vector đang có; metadata filter được đánh giá bằng `SimpleVectorStoreFilterExpressionEvaluator`.

Các đặc điểm chính:

| Đặc điểm | Ý nghĩa |
|---|---|
| Lưu trữ in-memory | Dữ liệu nằm trong bộ nhớ của tiến trình Java. |
| Cấu trúc lưu | `ConcurrentHashMap`, khóa là Document ID. |
| Embedding | Dùng `EmbeddingModel` được cung cấp khi tạo store. |
| Tìm kiếm | Cosine similarity trên toàn bộ vector trong store. |
| Metadata filter | Có thể lọc theo metadata của `Document`. |
| Lưu/khôi phục | Có API `save(File)` và `load(File)` hoặc `load(Resource)` dùng JSON. |
| Mục đích | Học tập, demo và kiểm thử. |

Việc dùng `ConcurrentHashMap` giúp cấu trúc map hỗ trợ thao tác đồng thời ở mức collection. Điều đó không biến `SimpleVectorStore` thành database có transaction, replication, backup, durability hoặc khả năng chia sẻ dữ liệu giữa nhiều instance.

## 2. SimpleVectorStore nằm ở đâu trong kiến trúc Spring AI?

Ứng dụng làm việc với interface `VectorStore`, còn `SimpleVectorStore` là một implementation cụ thể. `EmbeddingModel` chịu trách nhiệm biến văn bản thành vector; vector store giữ vector cùng nội dung và metadata, rồi thực hiện tìm kiếm.

```mermaid
flowchart TD
    A["Document / văn bản"] --> B["VectorStore.add()"]
    B --> C["EmbeddingModel"]
    C --> D["Vector embedding"]
    D --> E["SimpleVectorStore"]
    E --> F["ConcurrentHashMap trong JVM"]

    Q["Câu hỏi"] --> R["similaritySearch()"]
    R --> C
    C --> V["Query embedding"]
    V --> S["Cosine similarity trên các vector"]
    F --> S
    S --> H["Top K Document"]
```

Từ góc nhìn của service nghiệp vụ, bạn có thể inject `VectorStore` mà không cần phụ thuộc trực tiếp vào class cụ thể. Cách này giúp chuyển từ store in-memory sang PGvector hoặc backend khác bằng cấu hình bean, trong khi phần lớn logic gọi `add`, `similaritySearch` và `delete` có thể giữ nguyên.

Tuy vậy, các backend không nhất thiết có cùng giới hạn, cách diễn giải score, khả năng filter hoặc hành vi khi ID trùng. Khi thay implementation, cần kiểm thử lại những hành vi mà ứng dụng dựa vào.

## 3. Tạo SimpleVectorStore

Để tạo store, cung cấp một `EmbeddingModel` cho builder:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;

SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel)
    .build();
```

`EmbeddingModel` phải tương thích với model dùng để tạo vector truy vấn và vector dữ liệu. Nếu nạp tài liệu bằng model A nhưng tìm kiếm bằng model B, các vector có thể nằm trong không gian embedding khác nhau và kết quả cosine không còn mang ý nghĩa ngữ nghĩa.

### 3.1. Đăng ký bean theo Spring profile

Trong ứng dụng Spring Boot, có thể chỉ đăng ký `SimpleVectorStore` ở profile `local` hoặc `test`:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile({"local", "test"})
public class LocalVectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

Khi chạy profile tương ứng, Spring inject bean `VectorStore` này vào indexing service và query service. Ở profile production, cấu hình một implementation phù hợp với yêu cầu lưu trữ và vận hành, chẳng hạn `PgVectorStore`.

Đảm bảo mỗi application context chỉ có một bean `VectorStore` mặc định, hoặc cấu hình rõ bean nào được inject. Nếu vô tình đăng ký cả store local và store production cùng lúc, Spring có thể báo lỗi nhiều bean phù hợp hoặc ứng dụng có thể dùng nhầm implementation.

### 3.2. Dependency và phiên bản

`SimpleVectorStore` thuộc package `org.springframework.ai.vectorstore`. Hãy dùng module/starter chứa vector-store API của đúng dòng Spring AI mà dự án đang quản lý bằng BOM. Không trộn các artifact ở những phiên bản Spring AI khác nhau.

Một số helper kiểm thử được bổ sung ở các phiên bản mới hơn. Trước khi dùng class test helper hoặc API mới, hãy xác nhận chúng có trong phiên bản BOM hiện tại của dự án.

## 4. Thêm Document vào store

Một `Document` chứa ID, văn bản và metadata. Ví dụ:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> documents = List.of(
    new Document(
        "guide-pgvector-001",
        "PGvector bổ sung kiểu dữ liệu vector và phép toán khoảng cách cho PostgreSQL.",
        Map.of(
            "category", "database",
            "sourceId", "postgres-guide",
            "section", "pgvector"
        )
    ),
    new Document(
        "guide-embedding-002",
        "EmbeddingModel chuyển văn bản thành vector số để so sánh ngữ nghĩa.",
        Map.of(
            "category", "ai",
            "sourceId", "spring-ai-guide",
            "section", "embedding"
        )
    )
);

vectorStore.add(documents);
```

Khi gọi `add`, `SimpleVectorStore` dùng `EmbeddingModel` đã cấu hình để tạo embedding từ nội dung `Document`, sau đó lưu văn bản, metadata và vector. Vì vậy, đoạn mã không cần gọi `embeddingModel.embed(...)` trước rồi mới gọi `add`; làm cả hai bước có thể tạo embedding hai lần.

ID nên ổn định và duy nhất trong phạm vi store. Metadata nên chứa các trường cần cho truy xuất như `sourceId`, `category`, `tenantId`, `page` hoặc `revision`. Đừng lưu secret hoặc dữ liệu nhạy cảm không cần thiết trong text/metadata, đặc biệt nếu bạn sử dụng tính năng xuất store ra JSON.

## 5. Tìm kiếm tương đồng

Sau khi thêm dữ liệu, dùng `similaritySearch` để tìm các `Document` gần câu hỏi:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("Lưu và tìm kiếm vector trong PostgreSQL như thế nào?")
    .topK(5)
    .similarityThreshold(0.65)
    .build();

List<Document> results = vectorStore.similaritySearch(request);

for (Document result : results) {
    System.out.println(result.getId());
    System.out.println(result.getScore());
    System.out.println(result.getText());
}
```

`topK` giới hạn số kết quả tối đa. `similarityThreshold` lọc các kết quả có mức tương đồng thấp hơn ngưỡng theo semantics của API. Trong `SimpleVectorStore`, việc so sánh dựa trên cosine similarity.

Kết quả trả về thường mang ID, text, metadata và score. Score không phải xác suất câu trả lời đúng. Nó phản ánh mức gần nhau của hai vector theo phép đo đang dùng. Khi đổi embedding model hoặc backend, cần hiệu chỉnh lại threshold thay vì giữ nguyên một con số rồi giả định ý nghĩa không đổi.

## 6. Thử metadata filter

`SimpleVectorStore` hỗ trợ filter expression trên metadata. Ví dụ, chỉ tìm trong nhóm tài liệu database:

```java
SearchRequest request = SearchRequest.builder()
    .query("Cách lưu vector trong PostgreSQL")
    .topK(5)
    .similarityThresholdAll()
    .filterExpression("category == 'database'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Filter giúp bài thực hành kiểm tra việc lưu metadata và giới hạn phạm vi kết quả. Với dữ liệu đa tenant, giá trị filter phải được tạo từ danh tính đã xác thực ở server; không nhận nguyên biểu thức filter do client gửi.

Bộ đánh giá filter của `SimpleVectorStore` hữu ích để học cú pháp và kiểm thử logic cơ bản. Tuy nhiên, không nên coi việc filter chạy đúng ở đây là bằng chứng rằng mọi backend production có cùng cú pháp, kiểu dữ liệu hoặc semantics. Hãy chạy contract/integration test trên vector store thực tế mà ứng dụng triển khai.

## 7. Xóa dữ liệu

Có thể xóa một hoặc nhiều document theo ID:

```java
vectorStore.delete(List.of(
    "guide-pgvector-001",
    "guide-embedding-002"
));
```

Hoặc xóa theo metadata filter nếu implementation hỗ trợ biểu thức tương ứng:

```java
vectorStore.delete("category == 'database'");
```

Trong bài thực hành, hãy thử thêm dữ liệu, tìm kiếm, xóa theo ID và tìm lại để quan sát vòng đời của document. Khi triển khai ứng dụng thật, cần quản lý revision và ID chunk để không xóa nhầm dữ liệu thuộc nguồn hoặc phiên bản khác.

## 8. Lưu và khôi phục bằng JSON

Mặc dù store chủ yếu lưu trong bộ nhớ, `SimpleVectorStore` có API lưu snapshot ra file JSON và nạp lại dữ liệu vào bộ nhớ:

- `save(File)`: serialize nội dung store thành JSON.
- `load(File)`: đọc JSON từ file và nạp lại vào store.
- `load(Resource)`: nạp từ Spring `Resource`.

Ví dụ:

```java
import java.io.File;

import org.springframework.ai.vectorstore.SimpleVectorStore;

// Phần save/load là API riêng của SimpleVectorStore, không thuộc VectorStore interface.
// Giả sử embeddingModel đã được inject hoặc cấu hình trong ứng dụng.
SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel).build();
File snapshot = new File("./data/simple-vector-store.json");

// Lưu các Document, metadata và vector hiện có.
vectorStore.save(snapshot);

// Tạo store mới bằng cùng embedding model.
SimpleVectorStore restoredStore = SimpleVectorStore.builder(embeddingModel)
    .build();

// Khôi phục nội dung snapshot vào bộ nhớ.
restoredStore.load(snapshot);
```

Thư mục `./data` phải tồn tại và tiến trình Java phải có quyền ghi. Khi khởi động lại, ứng dụng cần chủ động gọi `load` nếu muốn nạp snapshot. Khi dữ liệu thay đổi, ứng dụng cũng phải chủ động gọi `save` vào thời điểm phù hợp; không nên giả định mọi thay đổi tự động được ghi xuống file.

JSON snapshot hữu ích cho demo hoặc bài thực hành cần giữ dữ liệu qua lần chạy. Nó không thay thế database có transaction, cơ chế backup/restore, kiểm soát truy cập, đồng bộ nhiều replica hoặc quy trình phục hồi khi tiến trình dừng giữa lúc ghi. Nếu snapshot chứa văn bản và metadata nhạy cảm, phải kiểm soát quyền file, vị trí lưu, backup và thời hạn giữ dữ liệu.

## 9. Dùng SimpleVectorStore để học những gì?

Vì không cần khởi tạo một vector database riêng, bạn có thể tập trung vào các khái niệm cốt lõi của Spring AI.

### 9.1. Hiểu vòng đời Document

Thử lần lượt:

1. Tạo `Document` với ID, text và metadata.
2. Gọi `add` để tạo embedding và lưu.
3. Gọi `similaritySearch` với nhiều câu hỏi khác nhau.
4. Thay đổi `topK`, threshold và metadata filter.
5. Xóa document theo ID và xác minh kết quả.
6. Lưu snapshot, tạo store mới và khôi phục bằng `load`.

Quan sát ID, text, metadata và score trong từng kết quả. Bài tập này giúp hiểu rằng vector store giữ cả nội dung cần trả về và vector dùng để tìm kiếm.

### 9.2. Thử nghiệm chunking

Lấy một tài liệu dài và tạo hai bộ chunk với kích thước khác nhau. Nạp từng bộ vào các store riêng rồi so sánh:

- Số lượng vector được tạo.
- Độ dài và ngữ cảnh của từng chunk.
- Các kết quả trả về với cùng một bộ câu hỏi.
- Ảnh hưởng của overlap và metadata heading.

SimpleVectorStore phù hợp để quan sát tác động của chunking ở quy mô nhỏ. Nó không thay thế benchmark hiệu năng hoặc chất lượng trên corpus lớn.

### 9.3. Thử nghiệm metadata filter

Tạo Document thuộc các nhóm `database`, `ai` và `security`. Chạy cùng câu hỏi với các filter khác nhau để kiểm tra:

- Metadata có được giữ sau khi add không.
- Filter có chọn đúng nhóm không.
- Kết quả có thể ít hơn `topK` khi điều kiện lọc loại phần lớn dữ liệu không.
- Field thiếu hoặc sai kiểu có ảnh hưởng thế nào.

Đây là cách nhanh để hiểu filter trước khi chuyển sang PGvector hoặc backend khác.

## 10. Dùng SimpleVectorStore trong unit test

Một lợi ích quan trọng là test service có thể chạy mà không cần dựng PostgreSQL/PGvector hoặc gọi một vector database bên ngoài. Bạn có thể tạo store ngay trong test, nạp vài Document mẫu rồi kiểm tra kết quả.

Ví dụ với helper `FixedDimensionEmbeddingModel` có trong Spring AI 2.1:

```java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.test.vectorstore.FixedDimensionEmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;

import static org.assertj.core.api.Assertions.assertThat;

class SimpleVectorStoreTest {

    @Test
    void addsFiltersAndDeletesDocuments() {
        var embeddingModel = new FixedDimensionEmbeddingModel(3);
        var store = SimpleVectorStore.builder(embeddingModel).build();

        store.add(List.of(
            new Document(
                "doc-db",
                "PGvector lưu vector trong PostgreSQL.",
                Map.of("category", "database")
            ),
            new Document(
                "doc-ai",
                "EmbeddingModel tạo vector từ văn bản.",
                Map.of("category", "ai")
            )
        ));

        var request = SearchRequest.builder()
            .query("Tìm hiểu vector store")
            .topK(10)
            .similarityThresholdAll()
            .filterExpression("category == 'database'")
            .build();

        var results = store.similaritySearch(request);

        assertThat(results)
            .extracting(Document::getId)
            .containsExactly("doc-db");

        store.delete(List.of("doc-db"));

        var remaining = store.similaritySearch(
            SearchRequest.builder()
                .query("Tìm hiểu vector store")
                .topK(10)
                .similarityThresholdAll()
                .build()
        );

        assertThat(remaining)
            .extracting(Document::getId)
            .containsExactly("doc-ai");
    }
}
```

`FixedDimensionEmbeddingModel` tạo vector hằng với số chiều cố định. Nó hữu ích để kiểm tra luồng gọi API, lưu dữ liệu, filter và xóa mà không cần API key. Vì các vector không biểu diễn khác biệt ngữ nghĩa giữa văn bản, helper này **không phù hợp để kiểm tra ranking hoặc chất lượng similarity search**. Muốn kiểm thử thứ hạng, dùng một embedding model deterministic có vector đầu ra được thiết kế cho dữ liệu test, hoặc dùng model thật trong integration test.

Nếu phiên bản Spring AI đang dùng chưa có `FixedDimensionEmbeddingModel`, có thể tạo test double cho `EmbeddingModel` hoặc mock model theo API của phiên bản đó. Giữ test độc lập với provider và không gọi endpoint bên ngoài trong unit test.

## 11. Kiểm thử lưu và khôi phục

Có thể dùng JUnit `@TempDir` để kiểm tra snapshot JSON mà không ghi file cố định vào repository:

```java
import java.util.List;

import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.ai.document.Document;
import org.springframework.ai.test.vectorstore.FixedDimensionEmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;

import static org.assertj.core.api.Assertions.assertThat;

class SimpleVectorStorePersistenceTest {

    @TempDir
    Path tempDir;

    @Test
    void savesAndRestoresSnapshot() {
        var embeddingModel = new FixedDimensionEmbeddingModel(3);
        var original = SimpleVectorStore.builder(embeddingModel).build();

        original.add(List.of(
            new Document("doc-1", "Tài liệu kiểm thử vector store.")
        ));

        var file = tempDir.resolve("vector-store.json").toFile();
        original.save(file);

        var restored = SimpleVectorStore.builder(embeddingModel).build();
        restored.load(file);

        var results = restored.similaritySearch(
            SearchRequest.builder()
                .query("vector store")
                .topK(5)
                .similarityThresholdAll()
                .build()
        );

        assertThat(results)
            .extracting(Document::getId)
            .containsExactly("doc-1");
    }
}
```

Đoạn test minh họa cách kiểm tra API save/load. Test này kiểm tra khả năng serialize/deserialize của implementation, không kiểm tra độ bền dữ liệu như một database production.

## 12. Khi nào nên dùng store thật trong integration test?

`SimpleVectorStore` kiểm tra được logic chung của ứng dụng, nhưng không thể mô phỏng mọi đặc tính của PGvector, Redis, Qdrant hoặc backend khác. Nên chia test theo phạm vi:

| Loại test | Store phù hợp | Điều cần xác minh |
|---|---|---|
| Unit test service | `SimpleVectorStore` hoặc mock `VectorStoreRetriever` | Mapping Document, xử lý kết quả, metadata và luồng nghiệp vụ. |
| Test filter cơ bản | `SimpleVectorStore` | Cú pháp và logic metadata ở mức chung. |
| Test persistence JSON | `SimpleVectorStore` | Hành vi `save`/`load` của implementation. |
| Test embedding thật | Store local với model đã cấu hình hoặc test model deterministic | Cách model tạo vector và ảnh hưởng đến ranking. |
| Integration test PGvector | PostgreSQL có extension PGvector | Schema, dimension, metric, index, filter, SQL và truy vấn thực tế. |
| Performance/load test | Backend production-like | Latency, throughput, memory, concurrency, recall và chi phí. |

Không dùng thời gian tìm kiếm của `SimpleVectorStore` để dự đoán hiệu năng PGvector hoặc ANN. Simple store quét toàn bộ vector trong bộ nhớ; backend production có thể dùng index, truy vấn database, network và các cơ chế tối ưu khác.

## 13. Giới hạn cần hiểu trước khi chọn SimpleVectorStore

### 13.1. Dữ liệu mất khi tiến trình dừng nếu không tự lưu snapshot

Store giữ dữ liệu trong bộ nhớ. Nếu ứng dụng restart và không gọi `load` từ snapshot đã lưu, dữ liệu trước đó không còn trong instance mới. Việc có `save`/`load` không biến nó thành một kho lưu trữ tự động bền vững.

### 13.2. Tìm kiếm quét toàn bộ vector

Tài liệu API cho biết similarity search dùng cosine similarity trên toàn bộ vector đã lưu. Khi số lượng vector tăng, mỗi truy vấn phải xét nhiều phần tử hơn. Store không phải ví dụ về chỉ mục ANN như HNSW hoặc IVFFlat của PGvector.

### 13.3. Mọi dữ liệu tiêu thụ bộ nhớ JVM

Ngoài vector float, mỗi entry còn giữ text, metadata, ID và object overhead của Java. Corpus lớn có thể làm heap tăng nhanh hoặc gây áp lực garbage collection. Kích thước vector tăng theo số chiều embedding và số document.

### 13.4. Không chia sẻ state giữa nhiều instance

Hai replica của cùng ứng dụng có hai `SimpleVectorStore` độc lập trong hai JVM. Một instance thêm document không tự làm instance khác nhìn thấy dữ liệu đó. Snapshot JSON cũng không tự cung cấp cơ chế đồng bộ nhiều writer.

### 13.5. Không thay thế các năng lực vận hành của database

Không nên kỳ vọng store cung cấp transaction nghiệp vụ, HA, replication, backup policy, access control database, connection pooling hoặc quản trị index như một vector database chuyên dụng.

Vì các giới hạn trên, tài liệu Spring AI khuyến nghị chỉ dùng `SimpleVectorStore` cho testing hoặc demonstration.

## 14. Chuyển từ SimpleVectorStore sang PGvector

Một lợi ích khi học bằng `SimpleVectorStore` là service có thể phụ thuộc interface `VectorStore` thay vì class cụ thể:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexService {

    private final VectorStore vectorStore;

    public KnowledgeIndexService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(List<Document> documents) {
        vectorStore.add(documents);
    }
}
```

Ở profile local/test, Spring có thể inject `SimpleVectorStore`; ở profile production, cấu hình có thể inject `PgVectorStore`. Service vẫn gọi cùng các phương thức chung.

Trước khi chuyển đổi, cần kiểm tra:

- Số chiều vector trong bảng PGvector khớp embedding model.
- Metric và operator class phù hợp với cách đánh giá retrieval.
- Metadata filter được backend hỗ trợ theo kiểu dữ liệu thực tế.
- ID và hành vi khi thêm document trùng ID.
- Cách tạo index ANN và các tham số cần điều chỉnh.
- Quy trình migration/re-embedding nếu model hoặc chunking thay đổi.
- Test tích hợp xác nhận thứ hạng, threshold, filter, xóa và cập nhật.

Không cần dùng snapshot JSON của `SimpleVectorStore` làm cơ chế migration production mặc định. Với corpus thật, nên xây dựng ingestion/reindex từ nguồn dữ liệu chuẩn để có thể tái tạo vector và metadata theo model/version đã chọn.

## 15. Các lỗi thường gặp

- **Dùng SimpleVectorStore cho production:** dữ liệu chỉ nằm trong JVM, tìm kiếm quét toàn bộ vector và thiếu các năng lực vận hành của database. Chọn backend bền vững cho workload production.
- **Quên cung cấp EmbeddingModel:** builder cần model để tạo embedding khi add và query. Cấu hình bean model tương thích.
- **Dùng model khác giữa indexing và query:** vector không còn cùng embedding space. Giữ cùng model/version hoặc tạo lại toàn bộ embedding.
- **Nghĩ save/load tự động:** snapshot chỉ được ghi hoặc nạp khi ứng dụng gọi API tương ứng. Xây dựng lifecycle rõ ràng nếu cần dùng snapshot demo.
- **Dùng FixedDimensionEmbeddingModel để kiểm tra ranking:** helper tạo vector hằng, nên không thể chứng minh thứ tự semantic đúng. Dùng model deterministic có vector phân biệt hoặc model thật.
- **Benchmark hiệu năng bằng dữ liệu nhỏ:** kết quả không phản ánh chi phí quét toàn bộ khi corpus tăng. Dùng backend và quy mô gần production cho performance test.
- **Cho rằng ConcurrentHashMap bảo đảm durability:** cấu trúc map hỗ trợ truy cập đồng thời nhưng không thay thế transaction hoặc lưu trữ bền vững.
- **Để nhiều VectorStore bean cùng tồn tại mà không chọn rõ:** Spring có thể inject nhầm hoặc báo nhiều bean phù hợp. Dùng profile/qualifier và cấu hình bean rõ ràng.
- **Lưu dữ liệu nhạy cảm vào snapshot JSON:** file chứa nội dung, metadata và vector. Kiểm soát quyền truy cập và vòng đời file.
- **Giả định filter giống mọi backend:** implementation production có thể có khác biệt. Kiểm thử filter trên backend thực tế.

## 16. Checklist học tập và kiểm thử

- [ ] Giải thích được `SimpleVectorStore` là implementation in-memory của `VectorStore`.
- [ ] Tạo store bằng `SimpleVectorStore.builder(EmbeddingModel).build()`.
- [ ] Thêm `Document` và hiểu `EmbeddingModel` được gọi để tạo vector.
- [ ] Chạy `similaritySearch` với `topK`, threshold và metadata filter.
- [ ] Đọc ID, text, metadata và score của kết quả.
- [ ] Xóa document theo ID và kiểm tra lại kết quả.
- [ ] Lưu snapshot JSON bằng `save(File)` và khôi phục bằng `load(File)`.
- [ ] Dùng store trong unit test mà không cần vector database bên ngoài.
- [ ] Phân biệt test plumbing/filter với test chất lượng ranking ngữ nghĩa.
- [ ] Hiểu tìm kiếm quét toàn bộ vector và chi phí bộ nhớ JVM.
- [ ] Không dùng `SimpleVectorStore` làm backend production hoặc performance benchmark.
- [ ] Biết chuyển service sang implementation production qua interface `VectorStore` và kiểm thử lại khác biệt backend.

## Tài liệu tham khảo

- [Spring AI API: SimpleVectorStore 2.1](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SimpleVectorStore.html)
- [Spring AI API: VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI API: SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI API: FixedDimensionEmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/FixedDimensionEmbeddingModel.html)
