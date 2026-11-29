# Thiết kế bảng nội dung, metadata, định danh và cột vector

Khi dùng PGvector với Spring AI, một dòng trong bảng vector store đại diện cho một `Document` hoặc một chunk đã được lập chỉ mục. Bảng cần lưu đủ thông tin để hệ thống có thể trả lại nội dung sau khi tìm kiếm, lọc theo metadata, định danh đúng chunk và tính khoảng cách giữa embedding của truy vấn với embedding đã lưu.

Spring AI `PgVectorStore` sử dụng một schema mặc định gồm bốn cột chính: `id`, `content`, `metadata` và `embedding`. Mỗi cột đảm nhiệm một vai trò riêng. `id` định danh bản ghi; `content` giữ văn bản của document; `metadata` giữ các thuộc tính có cấu trúc; `embedding` lưu vector số do `EmbeddingModel` tạo ra. Thiết kế đúng các cột này, đặc biệt là kiểu ID và số chiều vector, giúp việc nạp dữ liệu, cập nhật và truy xuất hoạt động nhất quán.

## 1. Ánh xạ Document sang một dòng PostgreSQL

Spring AI dùng `Document` làm đơn vị dữ liệu trao đổi trong pipeline. Khi `VectorStore.add(documents)` ghi dữ liệu vào PGvector, integration phối hợp với `EmbeddingModel` để tạo embedding rồi lưu document và vector vào bảng.

| Thành phần trong `Document` | Cột PGvector mặc định | Vai trò |
|---|---|---|
| `Document.id` | `id` | Định danh bản ghi/chunk trong vector store |
| `Document.text` | `content` | Nội dung được trả về trong kết quả tìm kiếm |
| `Document.metadata` | `metadata` | Nguồn, loại tài liệu, tenant, trang, heading và thuộc tính lọc |
| Vector từ `EmbeddingModel` | `embedding` | Biểu diễn số dùng để tìm nearest neighbors |

Ví dụ, một chunk hướng dẫn có thể được biểu diễn như sau:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = Document.builder()
    .id("f3a9f7b8-2e91-3a6a-8b45-62c1d4e901ab")
    .text("PgVectorStore lưu embedding trong cột vector của PostgreSQL.")
    .metadata("sourceId", "pgvector-guide")
    .metadata("sourceRevision", "v3")
    .metadata("page", 12)
    .metadata("headingPath", "Spring AI > VectorStore > PGvector")
    .metadata("tenantId", "acme")
    .build();

vectorStore.add(java.util.List.of(chunk));
```

Ứng dụng cung cấp ID, text và metadata. `EmbeddingModel` tạo vector từ nội dung theo cấu hình đã chọn; `PgVectorStore` lưu vector cùng document. Với luồng `add` thông thường, không cần tự ghi chuỗi số embedding vào SQL.

## 2. Bốn cột trong schema mặc định

Tài liệu Spring AI 2.1.0 minh họa bảng `vector_store` như sau:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);
```

Đây là schema mặc định của tích hợp, trong đó `1536` chỉ là ví dụ số chiều. Khi tự quản lý schema, có thể bổ sung `NOT NULL`, default hoặc constraint phù hợp với quy tắc dữ liệu của ứng dụng, miễn là cấu trúc vẫn tương thích với phiên bản `PgVectorStore` đang sử dụng.

### `id`: định danh của document/chunk

`id` là khóa chính của dòng trong vector store. Theo mặc định, PGvector dùng kiểu `uuid` và có thể tự sinh UUID bằng `uuid_generate_v4()` khi không cung cấp ID. Trong Spring AI, `Document.id` là chuỗi; nếu cấu hình ID type là UUID, chuỗi ứng dụng cung cấp phải là UUID hợp lệ.

ID nên ổn định qua các lần chạy ingestion nếu ứng dụng muốn ghi lại cùng một chunk mà không tạo bản ghi mới. Có thể tạo UUID xác định từ khóa nghiệp vụ gồm nguồn, revision và vị trí chunk:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

String stableKey = sourceId + ":" + sourceRevision + ":" + chunkIndex;
String documentId = UUID.nameUUIDFromBytes(
    stableKey.getBytes(StandardCharsets.UTF_8)
).toString();
```

Không nên dùng một UUID ngẫu nhiên mới cho mỗi lần retry nếu mục tiêu là nhận diện cùng một chunk. Với ID ổn định, ứng dụng có thể quản lý thay thế, xóa và đối soát dữ liệu dễ hơn. Hành vi ghi trùng ID cần được xác nhận theo API (`add` hay `upsert`) và phiên bản backend đang dùng.

`PgVectorStore` cũng có `PgIdType` với các lựa chọn `UUID`, `TEXT`, `INTEGER`, `SERIAL` và `BIGSERIAL`. Mặc định là `UUID`. Nếu hệ thống cần lưu trực tiếp ID dạng chuỗi như `policy-2026-chunk-007`, có thể cấu hình `idType(PgVectorStore.PgIdType.TEXT)` khi tự tạo builder và tạo bảng có `id text PRIMARY KEY`. Tùy chọn builder này cần được kiểm tra theo phiên bản Spring AI; không giả định mọi phiên bản hoặc mọi property auto-configuration đều cung cấp cùng cách cấu hình.

Ví dụ cấu hình builder dùng ID kiểu text:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;

@Bean
VectorStore vectorStore(JdbcTemplate jdbcTemplate, EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .schemaName("knowledge")
        .vectorTableName("document_vectors")
        .idType(PgVectorStore.PgIdType.TEXT)
        .dimensions(1536)
        .initializeSchema(false)
        .build();
}
```

Nếu chọn `TEXT`, schema do migration quản lý phải khai báo `id text PRIMARY KEY`; không được giữ cột `uuid` rồi truyền ID tùy ý. Cột `id` là cột định danh mà `PgVectorStore` yêu cầu; tên cột này không nằm trong nhóm tên cột có thể tùy chỉnh qua các property `content-field-name`, `metadata-field-name` và `embedding-field-name`.

### `content`: nội dung gốc được truy xuất

`content` thường có kiểu `text` để lưu nội dung của chunk. Đây là phần văn bản được trả về khi tìm kiếm, dùng để hiển thị hoặc làm context cho bước RAG tiếp theo.

Nên lưu nội dung đã được chuẩn hóa và chia chunk ở đúng mức mà ứng dụng muốn truy xuất. Nếu lưu toàn bộ tài liệu vào một dòng, kết quả tìm kiếm khó chỉ ra đoạn cụ thể. Nếu lưu chunk quá ngắn mà không kèm heading hoặc ngữ cảnh cần thiết, nội dung trả về có thể khó hiểu khi đứng riêng.

Không nên dùng cột `content` để thay thế metadata nguồn. Tên file, trang, revision, heading và tenant nên nằm trong metadata để có thể lọc và truy vết mà không phải phân tích lại text.

### `metadata`: thuộc tính có cấu trúc

Schema mặc định của Spring AI tạo cột `metadata` kiểu `json`. Cột này lưu map metadata của `Document` dưới dạng JSON, ví dụ:

```json
{
  "sourceId": "pgvector-guide",
  "sourceRevision": "v3",
  "page": 12,
  "headingPath": "Spring AI > VectorStore > PGvector",
  "tenantId": "acme",
  "documentType": "guide",
  "status": "PUBLISHED"
}
```

Metadata có thể phục vụ nhiều mục tiêu:

- **Truy vết nguồn:** `sourceId`, `sourceRevision`, `sourceUri`, `page`, `headingPath`, `chunkId`.
- **Lọc nghiệp vụ:** `tenantId`, `department`, `documentType`, `status`, `visibility`.
- **Quản lý ingestion:** `chunkerVersion`, `embeddingProfile`, `ingestedAt`.

Chỉ đưa vào metadata những trường cần để lọc, truy vết hoặc trình bày. Không lưu API key, mật khẩu, token, nội dung bí mật hoặc dữ liệu cá nhân không cần thiết. Metadata được trả về cùng kết quả tìm kiếm và có thể xuất hiện trong log, vì vậy cần quản lý quyền đọc tương tự các dữ liệu khác.

Giữ kiểu dữ liệu ổn định giữa các document. Ví dụ, `page` nên luôn là số nguyên; `tenantId` nên luôn là chuỗi; `published` nên luôn là boolean. Nếu cùng một field lúc lưu số, lúc lưu chuỗi số, điều kiện filter và so sánh có thể cho kết quả không nhất quán.

Spring AI chuyển các biểu thức metadata filter sang biểu thức JSON path của PostgreSQL. Khả năng lọc và hiệu năng vẫn cần được xác minh theo kiểu dữ liệu, phiên bản PostgreSQL và kế hoạch truy vấn thực tế.

### `embedding`: vector có số chiều cố định

`embedding` dùng kiểu `vector(n)` của extension pgvector, trong đó `n` là số chiều của embedding model. Ví dụ `vector(1536)` lưu một vector có đúng 1536 phần tử.

Số chiều phải khớp với đầu ra thực tế của `EmbeddingModel`. Nếu model trả về 1024 chiều nhưng cột được tạo là `vector(1536)`, thao tác ghi hoặc truy vấn sẽ không tương thích. Không thể khắc phục bằng cách thêm số 0 hoặc cắt vector tùy tiện; hai cấu hình phải dùng cùng không gian embedding.

Spring AI có thể lấy dimensions từ `EmbeddingModel` nếu không cấu hình rõ. Khi bảng được tạo, số chiều được cố định trong kiểu cột. Nếu thay model hoặc dimensions, cần tạo schema/index tương thích và nạp lại embedding; không chỉ sửa property trong `application.yml` rồi tiếp tục dùng cột cũ.

## 3. Kiểu dữ liệu và ràng buộc nên thiết kế

Một schema dùng cho ứng dụng có thể bổ sung các ràng buộc để phát hiện dữ liệu không hợp lệ sớm hơn:

```sql
CREATE SCHEMA IF NOT EXISTS knowledge;

CREATE TABLE IF NOT EXISTS knowledge.document_vectors (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text NOT NULL,
    metadata json NOT NULL DEFAULT '{}'::json,
    embedding vector(1536) NOT NULL
);
```

Schema trên minh họa kiểu ID UUID, metadata JSON và vector 1536 chiều. `NOT NULL` yêu cầu mọi dòng phải có nội dung, metadata và vector; `DEFAULT '{}'::json` cho phép document không có metadata vẫn lưu được một object rỗng. Nếu ứng dụng có chính sách khác, hãy điều chỉnh constraint theo dữ liệu thực tế và kiểm tra schema validator của phiên bản Spring AI.

Spring AI mặc định minh họa `metadata json`. PostgreSQL còn có `jsonb`, phù hợp khi cần các thao tác JSONB và chỉ mục GIN. Tuy nhiên, nếu tự đổi kiểu cột từ `json` sang `jsonb`, hãy kiểm tra khả năng mapping, filter và schema validation của đúng phiên bản `PgVectorStore` trước khi triển khai. Không nên thay kiểu chỉ vì tên `jsonb` nghe tối ưu hơn.

## 4. Chọn vector dimensions và distance metric

Hai cấu hình quan trọng phải được thiết kế cùng nhau:

1. **Dimensions:** số phần tử trong vector, phải trùng với model embedding.
2. **Distance type:** phép đo dùng để xếp hạng vector gần nhau, phải tương thích với index operator class.

Ví dụ cấu hình Spring Boot:

```yaml
spring:
  datasource:
    url: ${VECTOR_DB_URL:jdbc:postgresql://localhost:5432/knowledge}
    username: ${VECTOR_DB_USERNAME:knowledge_app}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: false
        schema-name: knowledge
        table-name: document_vectors
        schema-validation: true
        max-document-batch-size: 1000
```

Các giá trị là ví dụ và phải khớp model, schema và phiên bản Spring AI đang dùng. `initialize-schema` mặc định là `false` trong các phiên bản hiện hành; muốn Spring AI tự tạo extension, bảng và index phải bật rõ ràng. Với production, nên quản lý DDL bằng Flyway hoặc Liquibase và giữ schema initialization tắt để thay đổi cấu trúc có kiểm soát.

Các phép đo thường gặp:

| Distance type trong Spring AI | Operator class của pgvector | Ý nghĩa |
|---|---|---|
| `COSINE_DISTANCE` | `vector_cosine_ops` | Khoảng cách cosine; thường dùng cho embedding văn bản |
| `EUCLIDEAN_DISTANCE` | `vector_l2_ops` | Khoảng cách Euclidean/L2 |
| `NEGATIVE_INNER_PRODUCT` | `vector_ip_ops` | Negative inner product; phù hợp khi pipeline/model sử dụng inner product theo quy ước tương ứng |

Không nên tạo HNSW index bằng operator class cosine rồi cấu hình truy vấn dùng L2 hoặc inner product mà không kiểm tra. pgvector cần index phù hợp với toán tử khoảng cách của truy vấn.

## 5. Thiết kế index cho cột embedding

Nếu dùng cosine distance, index HNSW có thể được tạo như sau:

```sql
CREATE INDEX IF NOT EXISTS document_vectors_embedding_hnsw
ON knowledge.document_vectors
USING hnsw (embedding vector_cosine_ops);
```

Với L2 distance, dùng `vector_l2_ops`; với inner product, dùng `vector_ip_ops`:

```sql
CREATE INDEX IF NOT EXISTS document_vectors_embedding_l2_hnsw
ON knowledge.document_vectors
USING hnsw (embedding vector_l2_ops);
```

Không tạo nhiều index chỉ để thử nghiệm nếu chưa cần; mỗi index tăng dung lượng lưu trữ và chi phí ghi. Hãy tạo index phù hợp với metric truy vấn chính, sau đó đo latency và recall.

PGvector hỗ trợ exact nearest-neighbor search khi không dùng approximate index. HNSW và IVFFlat tăng tốc tìm kiếm gần đúng nhưng đánh đổi một phần recall để lấy tốc độ:

| Lựa chọn | Đặc điểm | Khi cân nhắc |
|---|---|---|
| `NONE` | Exact search, recall đầy đủ theo phép đo; có thể tốn thời gian khi dữ liệu lớn | Dữ liệu nhỏ, kiểm thử baseline hoặc cần đối chiếu kết quả chính xác |
| `HNSW` | Graph nhiều tầng, thường có speed/recall tốt; build chậm hơn và dùng nhiều bộ nhớ hơn IVFFlat; không cần training trước | Lựa chọn phổ biến khi cần truy vấn nhanh và index thay đổi thường xuyên |
| `IVFFlat` | Chia vector thành các list và chỉ dò một phần; build nhanh hơn, ít bộ nhớ hơn HNSW nhưng trade-off speed/recall thấp hơn | Dữ liệu đủ lớn và ổn định để huấn luyện phân cụm, cần kiểm soát bộ nhớ |

Tài liệu PGvector của Spring AI ghi nhận HNSW index trên kiểu `vector` hỗ trợ tối đa 2000 dimensions. Nếu model tạo vector nhiều chiều hơn, cần xem xét kiểu vector/index khác và xác minh hỗ trợ của extension cùng integration trước khi thiết kế schema. Không mặc định chỉ cần tăng `dimensions` là mọi index đều hỗ trợ.

## 6. Lập chỉ mục metadata và truy vấn lọc

Metadata thường chứa những trường như `tenantId`, `status`, `documentType` hoặc `sourceId`. Nếu dữ liệu lớn, filter metadata có thể trở thành phần tốn chi phí trong truy vấn. PGvector store chuyển filter expression portable của Spring AI thành biểu thức JSON path cho PostgreSQL.

Có thể cân nhắc expression index cho một field scalar được truy vấn thường xuyên:

```sql
CREATE INDEX IF NOT EXISTS document_vectors_tenant_idx
ON knowledge.document_vectors ((metadata ->> 'tenantId'));

CREATE INDEX IF NOT EXISTS document_vectors_status_idx
ON knowledge.document_vectors ((metadata ->> 'status'));
```

Đây là ví dụ index theo biểu thức JSON; không bảo đảm mọi filter do Spring AI sinh ra đều sử dụng các index này. Cần chạy `EXPLAIN (ANALYZE, BUFFERS)` với truy vấn thực tế để xem planner chọn index nào. Nếu cần nhiều truy vấn JSONB hoặc containment, hãy đánh giá chuyển metadata sang `jsonb` và GIN index trong một schema tùy chỉnh, đồng thời kiểm tra tương thích `PgVectorStore` trước khi áp dụng.

Metadata phục vụ filter phải được ghi từ nguồn đáng tin cậy. Ví dụ, `tenantId` cần lấy từ hệ thống định danh phía server; không dùng giá trị client tự gửi làm bằng chứng quyền truy cập. Filter giúp thu hẹp dữ liệu nhưng không thay thế xác thực và authorization.

## 7. Tên schema, bảng và cột tùy chỉnh

Spring AI cho phép cấu hình schema name và table name. Trong Spring AI 2.1.0, có thể đổi tên các cột nội dung, metadata và embedding để dùng bảng có sẵn; tên cột `id` không thể đổi. Tên cột không được quote, vì vậy PostgreSQL coi identifier là chữ thường; các cột được tạo với tên mixed-case có dấu nháy không được hỗ trợ.

Ví dụ cấu hình tên bảng/cột:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        schema-name: knowledge
        table-name: document_vectors
        content-field-name: body
        metadata-field-name: attributes
        embedding-field-name: vector_data
        schema-validation: true
```

Với cấu hình trên, bảng cần có các cột tương ứng `id`, `body`, `attributes`, `vector_data` và kiểu dữ liệu phù hợp. Nếu dùng auto-configuration, hãy xác nhận property names trong đúng starter/version. Nếu tạo `PgVectorStore` bằng builder, các phương thức tương ứng là `schemaName`, `vectorTableName`, `contentFieldName`, `metadataFieldName` và `embeddingFieldName`.

`schema-validation=true` giúp kiểm tra schema/table name và giảm nguy cơ cấu hình tên đối tượng không hợp lệ. Nó không thay thế migration hoặc kiểm tra đầy đủ kiểu dữ liệu, dimensions và index operator class.

## 8. Schema initialization và migration

Spring AI có thể tạo extension, bảng và index khi `initialize-schema` được bật. Từ các phiên bản hiện hành, việc khởi tạo schema là opt-in; mặc định là `false`. Điều này giúp ứng dụng chủ động quản lý thay đổi cấu trúc.

Trong môi trường phát triển, có thể bật:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
```

Trong production, nên tạo DDL bằng Flyway/Liquibase hoặc quy trình migration của tổ chức. Không bật `remove-existing-vector-store-table` trong môi trường chứa dữ liệu cần giữ, vì thuộc tính này có thể xóa bảng vector store khi ứng dụng khởi động. Trước khi thay dimensions, ID type, tên cột hoặc metadata schema, hãy lập kế hoạch migration và backup.

Một quy trình đổi dimensions an toàn thường gồm:

1. Chọn model và dimensions mới; xác nhận giới hạn của pgvector index.
2. Tạo bảng hoặc schema mới với `embedding vector(n)` đúng kích thước.
3. Tạo index với operator class tương ứng metric.
4. Re-embed dữ liệu nguồn bằng cùng một embedding profile mới.
5. So sánh số dòng, metadata, dimensions và kết quả truy xuất.
6. Chuyển ứng dụng sang index mới sau khi xác minh, rồi mới lên lịch xóa index cũ.

Không thể thay `vector(1536)` thành `vector(1024)` chỉ bằng `ALTER COLUMN TYPE` trong khi vẫn giữ nguyên các vector cũ. Vector phải được tạo lại theo model/dimensions mới.

## 9. Kiểm tra schema sau khi triển khai

Có thể dùng các truy vấn PostgreSQL sau để kiểm tra cấu trúc và dữ liệu:

```sql
-- Kiểm tra các cột và kiểu dữ liệu.
SELECT column_name, data_type, udt_name, is_nullable
FROM information_schema.columns
WHERE table_schema = 'knowledge'
  AND table_name = 'document_vectors'
ORDER BY ordinal_position;

-- Kiểm tra extension đã được cài.
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp');

-- Kiểm tra số bản ghi và metadata.
SELECT COUNT(*) AS total_rows,
       COUNT(*) FILTER (WHERE content IS NULL) AS missing_content,
       COUNT(*) FILTER (WHERE metadata IS NULL) AS missing_metadata,
       COUNT(*) FILTER (WHERE embedding IS NULL) AS missing_embedding
FROM knowledge.document_vectors;

-- Kiểm tra dimensions của vector.
SELECT vector_dims(embedding) AS dimensions, COUNT(*)
FROM knowledge.document_vectors
GROUP BY vector_dims(embedding);
```

Các câu lệnh dùng tên cột mặc định `content`, `metadata`, `embedding`. Nếu đã cấu hình tên cột khác, hãy thay lại cho đúng schema thực tế. Với bảng do Spring AI tạo theo schema mặc định, cột vector có số chiều cố định nên kết quả `vector_dims` phải đồng nhất.

Ngoài kiểm tra DDL, hãy nạp một vài `Document` có ID và metadata xác định, sau đó tìm bằng câu hỏi gần nghĩa. Xác nhận kết quả trả về đúng text, ID và metadata. Việc truy vấn SQL thấy dòng tồn tại chưa chứng minh embedding được tạo từ đúng model hoặc đúng phiên bản dữ liệu.

## 10. Checklist thiết kế bảng

Trước khi đưa PGvector vào vận hành, hãy xác nhận:

- [ ] `id` có kiểu phù hợp với ID mà ứng dụng cung cấp; nếu dùng UUID, mọi ID tùy chỉnh đều là UUID hợp lệ.
- [ ] `content` lưu đúng text của chunk và đủ ngữ cảnh để sử dụng độc lập.
- [ ] `metadata` lưu nguồn, revision, vị trí và field filter cần thiết; kiểu dữ liệu nhất quán.
- [ ] `embedding vector(n)` khớp chính xác số chiều của `EmbeddingModel`.
- [ ] `distance-type` và operator class của index dùng cùng metric.
- [ ] HNSW/IVFFlat/NONE được chọn theo quy mô, tốc độ ghi, bộ nhớ và chất lượng truy xuất.
- [ ] Tên schema/table/cột khớp giữa DDL và cấu hình Spring AI.
- [ ] Schema initialization và migration được quản lý rõ; không vô tình bật xóa bảng hiện có.
- [ ] Có kiểm tra tenant/filter và quyền truy cập ở tầng ứng dụng.
- [ ] Có backup, quy trình re-embedding và chuyển index khi thay model hoặc dimensions.

## 11. Kết luận

Schema PGvector của Spring AI ánh xạ một `Document` thành bốn phần: `id` để định danh, `content` để giữ nội dung, `metadata` để lưu thuộc tính có cấu trúc và `embedding vector(n)` để tìm kiếm tương đồng. Thiết kế cần thống nhất ID type, metadata schema, dimensions, distance metric và operator class của index. Với Spring AI 2.1.0, bảng mặc định dùng ID UUID, content text, metadata JSON và embedding vector; có thể tùy chỉnh tên một số cột nhưng cột `id` giữ nguyên tên. Quản lý schema bằng migration, xác minh mapping và lên kế hoạch re-embedding khi thay model giúp dữ liệu vector có thể truy vết, cập nhật và tìm kiếm ổn định.

## Tài liệu tham khảo chính thức

- [Spring AI PGvector VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI PgVectorStore Builder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/pgvector/PgVectorStore.PgVectorStoreBuilder.html)
- [Spring AI PgVectorStore.PgIdType API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/pgvector/PgVectorStore.PgIdType.html)
- [pgvector README — Vector types, operators and indexes](https://github.com/pgvector/pgvector/blob/master/README.md)
