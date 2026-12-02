# Cấu hình PgVectorStore bằng starter hoặc builder

Spring AI có thể dùng PostgreSQL cùng extension PGvector để lưu embedding, nội dung document và metadata trong một hệ quản trị cơ sở dữ liệu quen thuộc. `PgVectorStore` kết nối `EmbeddingModel` với bảng vector: khi ingest, nó tạo embedding cho document rồi ghi vào PostgreSQL; khi tìm kiếm, nó tạo embedding cho câu hỏi và thực hiện truy vấn tương đồng trên cột vector.

Có hai cách cấu hình thường dùng. **Starter và auto-configuration** phù hợp khi ứng dụng dùng một cấu hình PGvector tiêu chuẩn và muốn khai báo phần lớn thiết lập bằng `application.yml`. **Builder** phù hợp khi cần tạo bean tường minh, đặt tên schema/bảng, cấu hình riêng cho nhiều vector store hoặc kiểm soát các tùy chọn ngay trong Java. Cả hai cách đều cần một `DataSource` PostgreSQL và một `EmbeddingModel` tương thích với số chiều của cột vector.

## 1. PGvector nằm ở đâu trong kiến trúc Spring AI?

PGvector là extension của PostgreSQL bổ sung kiểu dữ liệu vector, toán tử khoảng cách và các loại index phục vụ nearest-neighbor search. Spring AI cung cấp `PgVectorStore` để ứng dụng làm việc với PGvector thông qua abstraction `VectorStore`.

```mermaid
flowchart TD
    A["Ingestion service"] --> B["Document + metadata"]
    B --> C["PgVectorStore"]
    C --> D["EmbeddingModel"]
    D --> C
    C --> E[("PostgreSQL + PGvector")]
    F["Search service"] --> G["SearchRequest"]
    G --> C
    C --> D
    E --> C
    C --> H["Các Document gần nhất"]
```

Ứng dụng thường chỉ cần inject `VectorStore`. `PgVectorStore` chịu trách nhiệm gọi `EmbeddingModel` đã được cấu hình, chuyển thao tác sang PostgreSQL và ánh xạ kết quả thành `Document`. Nhờ vậy, service nghiệp vụ không cần tự viết SQL vector cho các thao tác ingest và similarity search thông thường.

## 2. Chuẩn bị PostgreSQL và extension PGvector

Trước khi cấu hình Spring AI, cần một PostgreSQL instance có cài PGvector. Phiên bản extension phải tương thích với PostgreSQL và các tính năng mà ứng dụng định sử dụng.

Có thể chạy môi trường phát triển bằng image PostgreSQL đã tích hợp PGvector:

```bash
docker run --name pgvector-dev \
  -e POSTGRES_DB=knowledge \
  -e POSTGRES_USER=app \
  -e POSTGRES_PASSWORD=change-me \
  -p 5432:5432 \
  -d pgvector/pgvector:pg16
```

Tên image tag cần chọn theo phiên bản PostgreSQL và pgvector đã được kiểm thử trong dự án. Không dùng mật khẩu minh họa trong môi trường dùng chung hoặc production.

Kết nối vào database và kiểm tra extension:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp');
```

Các extension cần thiết có thể thay đổi theo phiên bản Spring AI và schema được chọn. Tài liệu PGvector của Spring AI hiện hướng dẫn chuẩn bị `vector`, `hstore` và `uuid-ossp`; hãy đối chiếu đúng release của dự án. Tài khoản database cần quyền tạo extension khi dùng schema initialization tự động. Với môi trường production, DBA hoặc migration account có thể cài extension trước và cấp cho ứng dụng quyền tối thiểu cần thiết.

## 3. Chọn EmbeddingModel và xác định số chiều

`PgVectorStore` cần một `EmbeddingModel` để tạo vector. Số chiều đầu ra của model phải khớp với số chiều khai báo trong cột vector. Ví dụ, nếu model trả về vector 1.536 chiều, bảng cần cột `vector(1536)`.

Khi chọn model, cần ghi nhận:

- Provider và model ID, ví dụ một model embedding của OpenAI hoặc Ollama.
- Revision hoặc model tag cụ thể nếu provider hỗ trợ versioning.
- Số chiều thực tế của vector đầu ra.
- Cách chuẩn hóa và tiền xử lý văn bản.
- Ngôn ngữ và loại nội dung đã dùng để đánh giá model.

Không suy ra số chiều chỉ từ tên model. Một số provider cho phép yêu cầu số chiều tùy chỉnh; cấu hình đó phải được áp dụng nhất quán khi ingest và query. Hai model có cùng số chiều cũng chưa chắc tạo vector trong cùng không gian biểu diễn.

Ví dụ, khi dùng OpenAI embedding starter, có thể khai báo model trong cấu hình provider:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
```

Đây là ví dụ cấu hình provider; model ID và số chiều cần được xác minh theo lựa chọn thực tế. Nếu dùng Ollama hoặc provider khác, thêm starter tương ứng và cấu hình `EmbeddingModel` theo tài liệu của provider đó.

## 4. Cách thứ nhất: cấu hình bằng Spring Boot starter

Starter giúp Spring Boot tự cấu hình `PgVectorStore` từ `DataSource`, `JdbcTemplate`, `EmbeddingModel` và các property. Đây thường là cách đơn giản nhất khi ứng dụng chỉ cần một vector store theo cấu hình chung.

### 4.1. Khai báo dependency

Với Maven, thêm PGvector starter và một embedding model starter. Ví dụ dùng OpenAI:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Quản lý phiên bản Spring AI bằng BOM tương ứng với release Spring Boot của dự án. Không tự gán các phiên bản khác nhau cho từng starter vì các module Spring AI cần được đồng bộ. Nếu dùng Ollama, thay embedding starter bằng starter Ollama phù hợp.

### 4.2. Cấu hình datasource và PgVectorStore

Khai báo kết nối PostgreSQL cùng các tùy chọn vector store trong `application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: ${POSTGRES_USER:app}
    password: ${POSTGRES_PASSWORD}

  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        schema-name: public
        table-name: knowledge_vectors
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        max-document-batch-size: 500
```

Các giá trị trên là ví dụ cho môi trường phát triển với embedding model có đầu ra 1.536 chiều. `initialize-schema: true` yêu cầu Spring AI khởi tạo schema cần thiết nếu chưa có. Với release hiện tại, schema initialization là tùy chọn phải bật rõ ràng; mặc định là `false`. Các release cũ có thể có hành vi mặc định khác, vì vậy cần kiểm tra upgrade notes khi nâng cấp.

Một số property quan trọng:

| Property | Mục đích |
|---|---|
| `initialize-schema` | Cho phép `PgVectorStore` tạo extension/schema/bảng cần thiết theo implementation |
| `schema-name` | Schema PostgreSQL chứa bảng vector |
| `table-name` | Tên bảng lưu document, metadata và embedding |
| `dimensions` | Số chiều của embedding column |
| `distance-type` | Metric dùng khi tìm kiếm, ví dụ `COSINE_DISTANCE` |
| `index-type` | Kiểu index nearest-neighbor: `HNSW`, `IVFFlat` hoặc `NONE` |
| `max-document-batch-size` | Số document tối đa xử lý trong một batch |
| `remove-existing-vector-store-table` | Tùy chọn xóa bảng hiện tại khi khởi động; cần đặc biệt thận trọng |

Tên property và giá trị mặc định có thể thay đổi theo release. Đọc danh sách configuration properties của đúng phiên bản Spring AI thay vì sao chép cấu hình từ một ví dụ cũ.

### 4.3. Inject VectorStore và sử dụng

Khi auto-configuration thành công, có thể inject `VectorStore` vào service:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeService {

    private final VectorStore vectorStore;

    KnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void index() {
        Document document = new Document(
                "Spring AI có thể lưu document embedding trong PostgreSQL bằng PGvector.",
                Map.of("source", "spring-ai-guide", "language", "vi"));

        vectorStore.add(List.of(document));
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Khi gọi `add`, vector store tạo embedding cho nội dung document rồi lưu vào PGvector. Khi gọi `similaritySearch`, vector store tạo embedding cho query bằng cùng model đã được cấu hình và tìm các document gần nhất. Các thao tác này cần database và embedding provider hoạt động.

## 5. Cách thứ hai: cấu hình tường minh bằng PgVectorStore builder

Builder phù hợp khi cần kiểm soát cách tạo `PgVectorStore` trong Java, chẳng hạn chọn schema/bảng riêng, đặt batch size, dùng nhiều vector store hoặc muốn cấu hình rõ ràng thay vì dựa hoàn toàn vào auto-configuration.

### 5.1. Dependency cho manual configuration

Khi không dùng PGvector starter, cần khai báo các thành phần phục vụ JDBC và implementation PGvector:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-pgvector-store</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Ứng dụng vẫn cần một embedding model bean, được cung cấp bởi starter provider hoặc cấu hình thủ công. BOM phải quản lý đồng bộ Spring AI modules.

### 5.2. Tạo bean bằng builder

Ví dụ cấu hình một vector store:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class PgVectorConfiguration {

    @Bean
    VectorStore knowledgeVectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .dimensions(1536)
                .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
                .indexType(PgVectorStore.PgIndexType.HNSW)
                .initializeSchema(true)
                .schemaName("public")
                .vectorTableName("knowledge_vectors")
                .maxDocumentBatchSize(500)
                .build();
    }
}
```

Builder nhận `JdbcTemplate` và `EmbeddingModel`. Các tùy chọn thường dùng:

- `dimensions(...)`: khai báo số chiều của cột vector.
- `distanceType(...)`: chọn phép đo khoảng cách.
- `indexType(...)`: chọn index nearest-neighbor.
- `initializeSchema(...)`: bật/tắt việc tự khởi tạo schema.
- `schemaName(...)`, `vectorTableName(...)`: xác định schema và bảng.
- `maxDocumentBatchSize(...)`: giới hạn batch khi thêm document.

Một số release còn cung cấp tùy chọn đổi tên các field/cột hoặc bật schema validation. Hãy xem Javadoc của builder đúng phiên bản trước khi sử dụng các method này. Các enum trong ví dụ là `PgVectorStore.PgDistanceType` và `PgVectorStore.PgIndexType` của các release hiện hành; package cũ có thể khác.

### 5.3. Khi có nhiều vector store

Nếu ứng dụng có nhiều miền dữ liệu, có thể tạo các bean riêng với bảng và embedding model tương ứng:

Đặt các phương thức `@Bean` sau trong một lớp được đánh dấu `@Configuration`:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class MultiVectorStoreConfiguration {

@Bean("supportVectorStore")
VectorStore supportVectorStore(
        JdbcTemplate jdbcTemplate,
        @Qualifier("supportEmbeddingModel") EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .vectorTableName("support_vectors")
            .dimensions(768)
            .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
            .indexType(PgVectorStore.PgIndexType.HNSW)
            .initializeSchema(false)
            .build();
}

@Bean("catalogVectorStore")
VectorStore catalogVectorStore(
        JdbcTemplate jdbcTemplate,
        @Qualifier("catalogEmbeddingModel") EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .vectorTableName("catalog_vectors")
            .dimensions(1536)
            .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
            .indexType(PgVectorStore.PgIndexType.HNSW)
            .initializeSchema(false)
            .build();
}
}
```

Ví dụ minh họa hai bảng có số chiều khác nhau; số chiều phải được thay bằng kết quả thực tế của từng model. Khi inject các bean vào service, dùng `@Qualifier` để bảo đảm đúng nghiệp vụ. Nếu mỗi store dùng datasource khác nhau, hãy đặt tên và inject đúng `JdbcTemplate` tương ứng.

Không cấu hình starter auto-configured store và một manual store cùng tên/kiểu mà không có chủ đích. Việc khai báo đồng thời có thể tạo nhiều bean `VectorStore` và khiến injection trở nên mơ hồ. Chọn một cách quản lý bean rõ ràng cho từng store.

## 6. So sánh starter và builder

| Tiêu chí | Starter / auto-configuration | Manual builder |
|---|---|---|
| Khai báo | Dependency và `application.yml` | Java `@Configuration` và `@Bean` |
| Số lượng store | Thuận tiện với một store tiêu chuẩn | Linh hoạt khi có nhiều store |
| Tùy chỉnh | Các property mà auto-configuration công bố | Các tùy chọn builder được release hỗ trợ |
| Tích hợp Spring Boot | Tận dụng auto-config và `DataSource` | Vẫn tận dụng DI nhưng tự tạo store |
| Kiểm soát bean | Theo điều kiện auto-configuration | Chủ động tên bean và cách wiring |
| Phù hợp | Ứng dụng đơn giản, cấu hình theo môi trường | Nhiều schema/bảng, nhiều model hoặc cấu hình đặc thù |

Có thể bắt đầu với starter để giảm cấu hình. Khi cần nhiều store hoặc yêu cầu cấu hình riêng, builder cho phép thể hiện mối quan hệ giữa `EmbeddingModel`, `JdbcTemplate` và từng bảng rõ ràng hơn.

## 7. Schema initialization và quản lý migration

`PgVectorStore` có thể tạo extension và bảng cần thiết khi bật schema initialization. Đây là lựa chọn tiện cho local development, demo hoặc integration test. Trong production, schema thường nên được quản lý qua Flyway, Liquibase hoặc quy trình DBA để thay đổi có thể review, version hóa và triển khai có kiểm soát.

Ví dụ schema đơn giản cho một bảng vector:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS knowledge_vectors (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

CREATE INDEX IF NOT EXISTS knowledge_vectors_embedding_hnsw_idx
    ON knowledge_vectors
    USING hnsw (embedding vector_cosine_ops);
```

Đây là schema minh họa. Tên cột, kiểu metadata, ID generation và các index phải khớp với schema mà phiên bản `PgVectorStore` đang dùng mong đợi. Nếu tự quản lý migration, hãy đối chiếu DDL của đúng release thay vì giả định mọi phiên bản có cùng schema.

Khi dùng migration, cấu hình `initialize-schema: false` hoặc `.initializeSchema(false)` để ứng dụng không tự thay đổi schema khi khởi động. Không bật tùy chọn xóa bảng hiện có trong môi trường chứa dữ liệu cần giữ. `remove-existing-vector-store-table` chỉ nên được dùng trong tình huống test có thể tái tạo dữ liệu và đã hiểu rõ hậu quả.

### Thay đổi số chiều

Số chiều của cột vector được cố định khi tạo bảng, ví dụ `vector(1536)`. Nếu chuyển sang model có số chiều khác, chỉ sửa property trong `application.yml` không đủ để thay đổi cột hiện hữu. Cần tạo schema/bảng hoặc index generation mới, tạo lại embedding cho toàn bộ tài liệu, kiểm thử retrieval và chuyển ứng dụng sang bảng mới sau khi xác nhận.

Không trộn vector từ hai model khác embedding space trong cùng index chỉ vì chúng có cùng số chiều. Nên lưu model ID/revision và phiên bản pipeline trong metadata hoặc thông tin quản trị để truy vết nguồn gốc vector.

## 8. Chọn distance type phù hợp

Distance type xác định cách đo khoảng cách giữa query vector và document vector. Spring AI PGvector thường cung cấp các lựa chọn:

| Distance type | Ý nghĩa | Khi cân nhắc |
|---|---|---|
| `COSINE_DISTANCE` | Khoảng cách cosine, dựa trên góc giữa hai vector | Lựa chọn phổ biến cho embedding văn bản |
| `EUCLIDEAN_DISTANCE` | Khoảng cách L2 giữa hai điểm vector | Khi model hoặc quy trình đánh giá được thiết kế cho L2 |
| `NEGATIVE_INNER_PRODUCT` | Khoảng cách dựa trên âm của inner product | Khi dùng inner product và vector có quy tắc chuẩn hóa phù hợp |

Không nên chọn metric chỉ vì một metric nghe có vẻ phổ biến. Hãy dùng metric phù hợp với model, cách chuẩn hóa vector và cách đánh giá retrieval. Khi đổi metric, cần bảo đảm index operator class tương ứng và đo lại chất lượng truy xuất.

Với PGvector, các toán tử và operator class thường tương ứng như sau:

| Phép đo | Toán tử PostgreSQL | Operator class |
|---|---|---|
| L2 / Euclidean | `<->` | `vector_l2_ops` |
| Cosine distance | `<=>` | `vector_cosine_ops` |
| Negative inner product | `<#>` | `vector_ip_ops` |

Nếu tạo index thủ công, operator class phải khớp với phép đo mà truy vấn sử dụng. Index không khớp metric có thể không được planner sử dụng như mong muốn.

## 9. Chọn index type: NONE, HNSW hay IVFFlat

PGvector hỗ trợ exact nearest-neighbor search khi không dùng approximate index, cùng các index xấp xỉ HNSW và IVFFlat.

| Index type | Cách hoạt động | Ưu điểm | Đánh đổi |
|---|---|---|---|
| `NONE` | Quét và tính khoảng cách trên các vector phù hợp | Kết quả exact, recall đầy đủ | Có thể chậm khi số vector lớn |
| `HNSW` | Tổ chức vector thành đồ thị nhiều tầng để tìm láng giềng | Thường có tradeoff speed/recall tốt, không cần bước train index | Tốn RAM, thời gian build và chi phí cập nhật cao hơn |
| `IVFFlat` | Chia vector thành các cụm và chỉ tìm trong một số cụm gần query | Build nhanh hơn và dùng ít bộ nhớ hơn HNSW | Cần dữ liệu để huấn luyện cụm; recall phụ thuộc lists/probes |

### Khi bắt đầu với NONE

Với dữ liệu nhỏ hoặc khi cần kết quả exact làm baseline, có thể bắt đầu không tạo approximate index. Quét chính xác giúp đánh giá chất lượng retrieval mà không bị ảnh hưởng bởi việc bỏ sót do index xấp xỉ. Chỉ thêm index khi đo được độ trễ thực tế cần cải thiện.

### Khi chọn HNSW

HNSW phù hợp khi cần truy vấn nhanh và recall tốt, đặc biệt khi dữ liệu thường xuyên được truy vấn và ngân sách bộ nhớ cho phép. HNSW không cần bước huấn luyện theo cụm, nên có thể tạo index khi bảng chưa có dữ liệu.

Các tham số HNSW quan trọng ở phía PostgreSQL gồm:

- `m`: số kết nối tối đa của mỗi node ở một tầng; tăng `m` có thể cải thiện khả năng tìm kiếm nhưng làm index lớn hơn.
- `ef_construction`: số ứng viên được xét trong lúc xây graph; tăng giá trị có thể cải thiện recall nhưng làm index build chậm hơn.
- `hnsw.ef_search`: số ứng viên động được xét khi truy vấn; tăng giá trị thường cải thiện recall nhưng tăng latency.

Ví dụ tạo HNSW index cho cosine distance:

```sql
CREATE INDEX knowledge_vectors_embedding_hnsw_idx
    ON knowledge_vectors
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
```

Các giá trị trong ví dụ là mức mặc định phổ biến của pgvector, không phải cấu hình tối ưu cho mọi workload.

### Khi chọn IVFFlat

IVFFlat phù hợp khi muốn giảm chi phí bộ nhớ hoặc thời gian build index và có thể chấp nhận tradeoff recall. Index này phân chia vector thành các list; truy vấn chỉ tìm trong một số list gần query.

Khác HNSW, IVFFlat cần dữ liệu đại diện để xây dựng các cụm. Nên nạp một lượng dữ liệu đủ lớn trước khi tạo index. Chất lượng truy xuất phụ thuộc số `lists` khi tạo index và số `probes` khi truy vấn.

Ví dụ:

```sql
CREATE INDEX knowledge_vectors_embedding_ivfflat_idx
    ON knowledge_vectors
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
```

Giá trị `lists` cần dựa trên số lượng và phân bố vector. Sau khi tạo index, có thể điều chỉnh `ivfflat.probes` để thay đổi tradeoff giữa tốc độ và recall.

## 10. Tối ưu truy vấn và kiểm tra index có được sử dụng

Không nên mặc định rằng tạo index đồng nghĩa mọi truy vấn sẽ dùng index. PostgreSQL planner quyết định kế hoạch dựa trên thống kê, kích thước bảng, điều kiện lọc, toán tử và cấu hình. Dùng `EXPLAIN (ANALYZE, BUFFERS)` với truy vấn tương tự workload thật để kiểm tra kế hoạch.

Ví dụ truy vấn cosine distance trực tiếp:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content
FROM knowledge_vectors
ORDER BY embedding <=> '[0.01, 0.02, 0.03]'::vector
LIMIT 5;
```

Vector minh họa trên có ba chiều; truy vấn thật phải dùng đúng số chiều của index. Khi có index, toán tử trong `ORDER BY` phải tương thích với operator class. Việc bọc khoảng cách trong biểu thức khác hoặc sắp xếp theo score đã biến đổi có thể khiến planner không sử dụng index.

Với HNSW, có thể tăng `hnsw.ef_search` để cải thiện recall. Với IVFFlat, có thể tăng `ivfflat.probes`. Các tham số này có thể được đặt theo session hoặc transaction; dùng `SET LOCAL` trong transaction giúp giới hạn ảnh hưởng cho một lần truy vấn:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM knowledge_vectors
ORDER BY embedding <=> '[...]'::vector
LIMIT 5;

COMMIT;
```

Giá trị lớn hơn có thể tăng độ bao phủ nhưng cũng tăng thời gian tìm kiếm. Hãy đo latency và recall trên tập truy vấn đánh giá trước khi áp dụng rộng rãi.

## 11. Metadata filtering và approximate index

`PgVectorStore` có thể lưu metadata cùng document và chuyển filter expression sang điều kiện truy vấn PostgreSQL theo khả năng của release. Ví dụ, ứng dụng chỉ muốn tìm tài liệu của một tenant hoặc một loại nội dung.

```java
SearchRequest request = SearchRequest.builder()
        .query("Cách xử lý lỗi kết nối database")
        .topK(5)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Với approximate index, một điểm quan trọng là filter có thể được áp dụng sau khi index đã chọn các ứng viên gần nhất. Nếu filter chỉ giữ lại một tỷ lệ nhỏ bản ghi, số kết quả cuối cùng có thể ít hơn `topK`, dù trong toàn bảng vẫn có nhiều document phù hợp. Điều này thường thấy ở truy vấn có điều kiện tenant, category hoặc status.

Các hướng xử lý cần đánh giá:

- Tạo index PostgreSQL cho các metadata field thường dùng để lọc, nếu kiểu dữ liệu và câu SQL sinh ra phù hợp.
- Tăng `hnsw.ef_search` hoặc `ivfflat.probes` để xét nhiều ứng viên hơn.
- Với pgvector có hỗ trợ, cân nhắc iterative index scans để tiếp tục quét khi filter làm số kết quả chưa đủ.
- Dùng partial index cho một nhóm giá trị cố định có workload riêng.
- Partition bảng theo tenant hoặc phạm vi dữ liệu khi quy mô và yêu cầu cách ly phù hợp.
- Đo recall và latency với filter thực tế, không chỉ đo truy vấn không có filter.

Không nên bỏ filter tenant hoặc quyền truy cập để tăng số kết quả. Tối ưu index phải giữ nguyên điều kiện bảo mật và phạm vi nghiệp vụ.

## 12. Batch insert và vận hành ingest

`max-document-batch-size` hoặc `.maxDocumentBatchSize(...)` giới hạn số document mà vector store xử lý trong một batch theo cấu hình. Giá trị lớn có thể tăng throughput nhưng cũng làm tăng bộ nhớ, kích thước request embedding và thời gian một batch hoàn tất. Giá trị nhỏ hơn giúp giới hạn tài nguyên và phạm vi retry nhưng có thể tăng overhead.

Khi chọn batch size, cần cân nhắc:

- Giới hạn input/batch của embedding provider.
- Độ dài trung bình của chunk và tổng token trong batch.
- RAM của ứng dụng và database.
- Thời gian timeout của provider và JDBC.
- Khả năng retry, checkpoint và idempotency của ingestion pipeline.

Nên theo dõi số document được gửi, số vector ghi thành công, thời gian embedding, thời gian database insert và tỷ lệ lỗi. Khi ingest khối lượng lớn, chia nguồn thành batch có checkpoint để có thể tiếp tục sau lỗi mà không phải đọc và tạo embedding lại toàn bộ dữ liệu.

## 13. Nhiều model hoặc nhiều bảng vector

Một ứng dụng có thể lưu các miền dữ liệu khác nhau trong nhiều bảng PGvector. Mỗi bảng cần cấu hình dimension, metric và embedding model tương ứng. Khi dùng manual builder, có thể tạo nhiều bean `VectorStore` và inject theo qualifier.

Ví dụ, bảng hỗ trợ có thể dùng model 768 chiều, còn bảng catalog dùng model 1.536 chiều. Hai store cần bảng riêng vì schema vector có số chiều khác nhau. Nếu cùng số chiều nhưng model khác embedding space, vẫn nên tách index hoặc quản lý model-space riêng.

Lưu ý thêm về giới hạn index: với kiểu `vector` tiêu chuẩn, pgvector hiện giới hạn số chiều có thể lập chỉ mục HNSW/IVFFlat ở mức 2.000. Nếu model tạo vector nhiều chiều hơn, cần kiểm tra khả năng của phiên bản pgvector và Spring AI đang dùng, cân nhắc giảm số chiều theo khả năng model hoặc chọn kiểu lưu trữ khác được cả backend lẫn adapter hỗ trợ. Việc cột có thể lưu một vector không đồng nghĩa mọi loại index đều có thể lập chỉ mục vector đó.

Ghi lại model ID/revision và phiên bản tiền xử lý giúp xác định vector nào được tạo từ cấu hình nào. Khi đổi model, tạo lại embedding và chuyển sang bảng/index mới sau khi đánh giá; không trộn vector cũ và mới chỉ vì cột có cùng dimension.

## 14. Kiểm tra cấu hình sau khi khởi động

Sau khi cấu hình starter hoặc builder, cần kiểm tra kết nối và luồng dữ liệu thực tế.

### Kiểm tra bảng và index

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'knowledge_vectors';

SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'knowledge_vectors';
```

Xác nhận bảng ở đúng schema, cột embedding có số chiều đúng và index sử dụng đúng operator class.

### Kiểm tra dimension

```sql
SELECT vector_dims(embedding) AS dimensions, count(*)
FROM knowledge_vectors
GROUP BY vector_dims(embedding);
```

Truy vấn này giúp phát hiện dữ liệu có số chiều khác nhau nếu schema cho phép lưu vector không cố định chiều. Với cột `vector(n)`, database thường đã ràng buộc số chiều ở schema.

### Kiểm tra ingest và search từ Spring AI

```java
Document sample = new Document(
        "PGvector lưu embedding và hỗ trợ tìm kiếm vector trong PostgreSQL.");

vectorStore.add(List.of(sample));

List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Cơ sở dữ liệu nào hỗ trợ lưu vector bằng extension?")
                .topK(3)
                .build());
```

Kiểm tra document đã được lưu và có thể truy xuất bằng câu hỏi gần nghĩa. Trong test tự động, dùng database/schema riêng và dọn dữ liệu sau test để tránh kết quả từ lần chạy trước ảnh hưởng.

## 15. Những lỗi cấu hình thường gặp

- **Thiếu extension `vector`:** PostgreSQL không nhận kiểu vector hoặc toán tử PGvector.
- **Thiếu quyền tạo extension/schema:** `initialize-schema: true` thất bại khi tài khoản không có quyền phù hợp.
- **Không bật schema initialization:** ứng dụng dùng bảng chưa được tạo; cần chạy migration hoặc bật initialization trong môi trường phù hợp.
- **Sai số chiều:** model trả vector khác với `dimensions` hoặc cột `vector(n)`.
- **Sai distance type và operator class:** index không phục vụ đúng truy vấn hoặc planner không sử dụng index.
- **IVFFlat được tạo khi chưa có dữ liệu:** các cụm không đại diện cho phân bố vector thực tế.
- **HNSW thiếu tài nguyên:** build index hoặc truy vấn tốn RAM và thời gian hơn dự kiến.
- **Filter làm thiếu kết quả:** approximate scan lấy ít ứng viên trước khi metadata filter được áp dụng.
- **Trộn embedding model:** vector tài liệu và query thuộc không gian khác nhau, khiến thứ hạng không có ý nghĩa.
- **Vô tình xóa bảng:** bật `remove-existing-vector-store-table` trong môi trường có dữ liệu cần giữ.
- **Dùng đồng thời starter và builder không rõ ràng:** tạo nhiều bean `VectorStore` hoặc injection mơ hồ.
- **Không đo query plan:** index tồn tại nhưng PostgreSQL vẫn chọn sequential scan do thống kê hoặc truy vấn không khớp operator class.

## 16. Checklist triển khai

1. Chọn PostgreSQL và phiên bản PGvector phù hợp với môi trường.
2. Cài extension cần thiết và xác nhận quyền database.
3. Chọn embedding model, ghi nhận model ID và dimension.
4. Thêm PGvector starter nếu dùng auto-configuration, hoặc module `spring-ai-pgvector-store` nếu dùng builder.
5. Cấu hình datasource và `EmbeddingModel`.
6. Chọn schema initialization hoặc quản lý schema bằng migration.
7. Chọn dimension, distance type, index type và batch size.
8. Tạo bean `VectorStore` và xác nhận wiring đúng model.
9. Ingest dữ liệu mẫu, kiểm tra bảng, dimension, index và metadata.
10. Đánh giá retrieval với query thực tế, filter thực tế và `EXPLAIN ANALYZE`.
11. Theo dõi latency, recall, dung lượng index, batch throughput và lỗi vận hành.
12. Khi đổi model hoặc dimension, tạo lại index có kiểm soát và chuyển đổi sau khi kiểm thử.

## Tài liệu tham khảo

- [Spring AI – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.0 – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/2.0/api/vectordbs/pgvector.html)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [pgvector – Indexing, operators và query options](https://github.com/pgvector/pgvector#indexing)
