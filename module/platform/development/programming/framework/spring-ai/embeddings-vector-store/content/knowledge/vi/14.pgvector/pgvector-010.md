# Quản lý thay đổi schema và tách bước chuyển đổi khỏi khởi động ứng dụng

PGvector lưu embedding trong PostgreSQL, vì vậy ứng dụng Spring AI phụ thuộc vào schema, extension, kiểu cột vector và index đã được tạo đúng cách. Trong môi trường phát triển, có thể để `PgVectorStore` tự khởi tạo schema khi ứng dụng chạy. Với môi trường dùng chung hoặc production, thay đổi cấu trúc database nên được quản lý như một quy trình migration có phiên bản, được review và triển khai có kiểm soát.

Spring AI yêu cầu bật rõ ràng tính năng khởi tạo schema của PGvector; mặc định `initialize-schema` là `false`. Điều này cho phép nhóm phát triển quản lý DDL bằng Flyway, Liquibase hoặc công cụ migration của tổ chức, rồi để ứng dụng chỉ kết nối và sử dụng bảng đã có. Tách migration khỏi startup giúp quyền DDL không cần nằm trong tài khoản runtime và tránh nhiều instance cùng cố thay đổi schema khi khởi động.

## 1. Những thành phần schema PGvector cần quản lý

Một cấu hình PGvector tiêu chuẩn của Spring AI cần PostgreSQL có các extension:

- `vector`: cung cấp kiểu dữ liệu vector và các phép toán khoảng cách.
- `hstore`: extension được Spring AI PGvector yêu cầu trong cấu hình schema tiêu chuẩn.
- `uuid-ossp`: cung cấp hàm tạo UUID mặc định cho khóa document trong schema mẫu.

Bảng vector mặc định thường có các cột:

| Cột | Kiểu | Vai trò |
|---|---|---|
| `id` | `uuid` | Định danh document, khóa chính |
| `content` | `text` | Nội dung của `Document` |
| `metadata` | `json` | Metadata dùng cho filter và truy vết |
| `embedding` | `vector(n)` | Vector embedding với số chiều `n` |

Ngoài bảng, cần quản lý index cho truy vấn láng giềng gần nhất. HNSW và IVFFlat là hai lựa chọn thường dùng; lựa chọn index phụ thuộc quy mô dữ liệu, yêu cầu độ trễ, recall và tài nguyên database.

Ví dụ schema mẫu dùng 1.536 chiều và cosine distance:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE SCHEMA IF NOT EXISTS ai;

CREATE TABLE ai.vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

CREATE INDEX vector_store_embedding_hnsw_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops);
```

`1536` phải khớp với số chiều embedding model đang dùng. Ví dụ này là DDL minh họa cho một bảng mới; nếu database đã có bảng do Spring AI tạo, cần kiểm tra schema thực tế và đưa database vào quy trình migration bằng baseline hoặc migration chuyển đổi phù hợp, không chạy lại DDL khởi tạo một cách mù quáng.

## 2. Vì sao nên tách schema migration khỏi ứng dụng runtime?

Trong Spring AI, `initialize-schema` cho phép `PgVectorStore` tạo extension, bảng và index cần thiết. Đây là cách tiện lợi cho local development hoặc một môi trường thử nghiệm dùng riêng. Trong production, để mọi instance ứng dụng tự khởi tạo schema có thể gây ra một số vấn đề:

- Tài khoản ứng dụng phải có quyền DDL hoặc quyền cài extension, vượt quá quyền cần thiết để đọc/ghi document.
- Nhiều instance có thể cùng khởi động và cùng kiểm tra hoặc thực hiện thay đổi cấu trúc database.
- Việc thay đổi bảng hoặc index gắn với vòng đời deploy ứng dụng, khó review, phê duyệt và rollback độc lập.
- Một thay đổi dimensions hoặc index có thể tốn thời gian, khóa tài nguyên hoặc cần backfill dữ liệu; không phù hợp để chạy bất ngờ trong startup.
- Nếu schema chưa sẵn sàng, các instance có thể khởi động không đồng nhất hoặc thất bại theo thời điểm.

Tách migration thành một bước triển khai riêng cho phép phân chia trách nhiệm:

| Thành phần | Trách nhiệm | Quyền database điển hình |
|---|---|---|
| DBA hoặc migration job | Cài extension, tạo schema/table/index và nâng cấp cấu trúc | Quyền DDL cần thiết; quyền cài extension nếu được phép |
| Ứng dụng Spring AI | Thêm, tìm kiếm và xóa document theo nghiệp vụ | Quyền DML trên bảng vector; không cần quyền tạo extension/schema |
| Pipeline kiểm thử | Kiểm tra migration trên database thử nghiệm | Quyền tương đương migration job trên môi trường test |

Migration phải hoàn tất trước khi phiên bản ứng dụng cần schema mới nhận traffic. Nếu dùng nhiều instance, migration nên được điều phối một lần ở pipeline hoặc một migration job riêng, không chạy cạnh tranh trong từng instance.

## 3. Tắt schema initialization trong Spring AI

Với Spring Boot auto-configuration, đặt rõ `initialize-schema: false` trong `application.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        schema-name: ai
        table-name: vector_store
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: false
        remove-existing-vector-store-table: false
        schema-validation: true
```

Các thuộc tính quan trọng:

- `schema-name` và `table-name` phải trỏ đúng schema/table do migration quản lý.
- `dimensions` phải tương thích với embedding model và kiểu vector trong bảng.
- `distance-type` phải phù hợp với phép toán/index đã tạo, ví dụ cosine distance với `vector_cosine_ops`.
- `index-type` phải khớp chiến lược index mà ứng dụng mong đợi.
- `initialize-schema: false` ngăn PgVectorStore tự thực hiện khởi tạo schema khi startup.
- `remove-existing-vector-store-table: false` giữ an toàn cho bảng hiện có; không bật thuộc tính xóa bảng trong cấu hình production.
- `schema-validation: true` yêu cầu Spring AI xác thực tên schema/table và sự tồn tại của các đối tượng được cấu hình.

Trong cấu hình Java thủ công, cũng cần giữ `initializeSchema(false)`:

```java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .schemaName("ai")
        .vectorTableName("vector_store")
        .dimensions(1536)
        .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
        .indexType(PgVectorStore.PgIndexType.HNSW)
        .initializeSchema(false)
        .build();
}
```

Tên enum và builder API cần khớp phiên bản Spring AI đang sử dụng. Nếu dùng auto-configuration, không cần khai báo bean này lần nữa.

`initialize-schema` mặc định là `false` trong các dòng Spring AI hiện hành. Dù vậy, nên khai báo tường minh trong cấu hình production để người vận hành dễ nhận ra ứng dụng không sở hữu bước DDL.

## 4. Quản lý migration bằng Flyway

Flyway lưu lịch sử các migration đã áp dụng trong bảng `flyway_schema_history`. Mỗi migration versioned có tên phiên bản và mô tả, ví dụ `V1__create_pgvector_schema.sql`. Flyway chỉ áp dụng migration chưa được ghi nhận trong lịch sử, theo thứ tự phiên bản.

Một cấu trúc thư mục thường dùng:

```text
src/main/resources/
└── db/
    └── migration/
        ├── V1__install_pgvector_extensions.sql
        ├── V2__create_vector_store_table.sql
        └── V3__create_vector_store_hnsw_index.sql
```

Tách migration theo trách nhiệm giúp xác định rõ bước nào cần quyền cài extension, bước nào tạo bảng và bước nào tạo index. Trong tổ chức có DBA quản lý extension, migration cài extension có thể được thực hiện trước bởi tài khoản được cấp quyền; các migration tạo schema/table vẫn được quản lý theo quy trình release.

Ví dụ migration `V1__install_pgvector_extensions.sql`:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

Ví dụ migration `V2__create_vector_store_table.sql`:

```sql
CREATE SCHEMA IF NOT EXISTS ai;

CREATE TABLE ai.vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);
```

Ví dụ migration `V3__create_vector_store_hnsw_index.sql`:

```sql
CREATE INDEX vector_store_embedding_hnsw_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops);
```

Tên và cấu trúc bảng phải tương thích với các property của `PgVectorStore`. Nếu dùng schema khác `public`, cần bảo đảm migration tạo bảng trong schema đó và ứng dụng cấu hình cùng tên.

### Dependency Flyway

Nếu pipeline chạy Flyway qua Maven hoặc Spring Boot, dependency cần tương thích với phiên bản Spring Boot và Flyway được dự án quản lý. Với Flyway 10 trở lên, PostgreSQL database support được tách thành module riêng:

```xml
<dependencies>
    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-database-postgresql</artifactId>
    </dependency>
</dependencies>
```

Nếu chỉ chạy migration bằng Flyway CLI hoặc một job độc lập, ứng dụng runtime không nhất thiết phải đóng gói Flyway dependency. Hãy để pipeline migration và ứng dụng dùng cùng bộ migration artifact hoặc cùng thư mục migration đã được version control.

## 5. Chạy migration thành bước riêng trong pipeline triển khai

Có thể tổ chức pipeline theo thứ tự:

```mermaid
flowchart TD
    A["Build artifact ứng dụng"] --> B["Kiểm tra migration trên database test"]
    B --> C["Review và phê duyệt thay đổi schema"]
    C --> D["Migration job chạy Flyway migrate"]
    D --> E["Kiểm tra schema, table và index"]
    E --> F["Deploy ứng dụng với initialize-schema=false"]
    F --> G["Health check và smoke test truy xuất"]
```

Migration job dùng credentials có quyền DDL phù hợp. Ứng dụng runtime dùng credentials riêng chỉ có quyền thao tác dữ liệu. Nếu migration thất bại, pipeline dừng trước khi deploy phiên bản ứng dụng phụ thuộc vào schema mới.

Có hai cách triển khai thường gặp:

1. **Migration job riêng:** dùng Flyway CLI, container migration hoặc một job trong hệ thống CI/CD. Đây là cách tách biệt rõ nhất giữa DDL và startup của service.
2. **Flyway chạy khi ứng dụng khởi động:** phù hợp với hệ thống nhỏ hoặc môi trường kiểm soát được, nhưng migration vẫn nằm trong vòng đời startup. Nếu yêu cầu bắt buộc tách riêng, hãy chạy migration từ pipeline/job và không để mỗi instance tự chạy Flyway.

Nếu ứng dụng có Flyway dependency nhưng pipeline ngoài đã chịu trách nhiệm migration, có thể tắt auto-migrate trong runtime profile:

```yaml
spring:
  flyway:
    enabled: false
```

Thuộc tính này chỉ cần khi Flyway auto-configuration có mặt trong ứng dụng. Với migration job độc lập, job phải kiểm tra exit code, lịch sử migration và trạng thái database trước khi cho phép deploy tiếp.

## 6. Phân tách quyền migration và quyền runtime

Tài khoản migration có thể cần quyền tạo schema, bảng, index và cài extension. Tài khoản runtime thường chỉ cần kết nối database, dùng schema và đọc/ghi bảng vector.

Ví dụ cấp quyền DML cho role ứng dụng:

```sql
GRANT CONNECT ON DATABASE knowledge TO rag_app;
GRANT USAGE ON SCHEMA ai TO rag_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE ai.vector_store TO rag_app;
```

Role `rag_app` không nên là owner của schema/table, không được cấp quyền `CREATE` trên schema hoặc quyền quản trị extension. Tạo role và cấu hình credentials theo chính sách quản lý danh tính của PostgreSQL; không đặt password trực tiếp trong migration đã commit.

Nếu migration tạo thêm bảng hoặc sequence trong tương lai, cần cấp quyền tương ứng qua migration hoặc default privileges được quản trị viên cấu hình. Không nên cấp `ALL PRIVILEGES` trên toàn database chỉ để ứng dụng có thể ghi vector.

Các extension PostgreSQL có thể yêu cầu quyền cao hơn quyền của migration user thông thường. `CREATE EXTENSION` chỉ nên chạy bằng role được DBA cho phép; nếu không thể cấp quyền này cho pipeline, DBA cài extension trước và migration còn lại chỉ quản lý schema/table/index.

## 7. Kiểm tra schema sau migration

Sau khi migration hoàn tất, cần xác nhận extension, schema, cột vector và index đã đúng với cấu hình ứng dụng.

Kiểm tra extension:

```sql
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY extname;
```

Kiểm tra cột của bảng:

```sql
SELECT column_name, data_type, udt_name
FROM information_schema.columns
WHERE table_schema = 'ai'
  AND table_name = 'vector_store'
ORDER BY ordinal_position;
```

Kiểm tra index:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'ai'
  AND tablename = 'vector_store';
```

Kiểm tra số chiều của vector đã lưu:

```sql
SELECT vector_dims(embedding) AS dimensions, count(*) AS rows
FROM ai.vector_store
GROUP BY vector_dims(embedding);
```

Lệnh kiểm tra cuối chỉ chạy khi bảng có dữ liệu và các vector có kiểu tương thích. Nếu có vector rỗng/null hoặc dữ liệu chưa được backfill, cần bổ sung điều kiện lọc phù hợp.

Sau kiểm tra DDL, chạy smoke test từ ứng dụng bằng tài khoản runtime: tạo một document thử nghiệm, thêm vào vector store, truy vấn và xóa đúng document thử. Điều này xác nhận quyền DML, embedding model và cấu hình schema/table cùng hoạt động.

## 8. Thay đổi schema theo nguyên tắc versioned migration

Khi schema đã được triển khai, không sửa lại migration versioned đã chạy ở môi trường dùng chung. Thay đổi mới cần có migration version tiếp theo, ví dụ:

```text
V1__create_vector_store_table.sql
V2__create_vector_store_hnsw_index.sql
V3__add_source_version_metadata.sql
V4__prepare_new_embedding_table.sql
```

Flyway ghi checksum của migration. Nếu sửa nội dung migration đã áp dụng, checksum có thể không khớp và pipeline sẽ báo lỗi validation. Cách xử lý thông thường là tạo migration mới để chuyển schema từ trạng thái cũ sang trạng thái mới; không sửa lịch sử đã chạy chỉ để làm mất lỗi checksum.

Mỗi migration nên có phạm vi nhỏ, tên rõ ràng và được kiểm tra trên database có dữ liệu đại diện. Các thay đổi có thể ảnh hưởng nhiều dữ liệu cần có bước kiểm tra trước/sau và phương án phục hồi.

## 9. Thay đổi dimensions hoặc embedding model

Số chiều embedding được gắn với kiểu cột `vector(n)` khi tạo bảng. Spring AI có thể suy ra dimensions từ `EmbeddingModel` nếu không cấu hình tường minh; nhưng khi đổi dimensions, bảng vector hiện tại cần được tạo lại hoặc chuyển sang cấu trúc mới tương thích.

Không thể chỉ đổi property `spring.ai.vectorstore.pgvector.dimensions` rồi tiếp tục dùng vector cũ như thể chúng cùng không gian embedding. Khi model hoặc dimensions thay đổi:

1. Xác định model mới, dimensions và phép đo khoảng cách.
2. Tạo bảng mới hoặc collection/schema mới có cột vector đúng kích thước.
3. Giữ nguyên nguồn tài liệu gốc và metadata cần thiết để tái tạo embedding.
4. Chạy batch job tạo embedding mới và ghi vào bảng mới.
5. Đánh giá recall, ranking, filter và latency trên dữ liệu đã backfill.
6. Chuyển ứng dụng đọc sang bảng mới sau khi xác nhận kết quả.
7. Giữ bảng cũ trong khoảng thời gian rollback; chỉ xóa sau khi hoàn tất đối soát và hết thời hạn giữ.

Không trộn vector từ hai model khác nhau trong cùng một chỉ mục chỉ vì chúng có cùng số chiều. Không gian embedding có thể khác nhau ngay cả khi dimensions giống nhau.

Ví dụ migration chuẩn bị bảng mới:

```sql
CREATE TABLE ai.vector_store_v2 (
    id uuid PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(3072)
);
```

Ứng dụng có thể cấu hình một `PgVectorStore` mới với `table-name: vector_store_v2` trong giai đoạn backfill. Chỉ chuyển traffic sau khi dữ liệu và index mới đã sẵn sàng. Bảng cũ vẫn phục vụ phiên bản ứng dụng trước trong giai đoạn chuyển đổi.

## 10. Thay đổi index mà không gây gián đoạn không cần thiết

HNSW và IVFFlat có đặc tính khác nhau. Việc đổi loại index hoặc tham số có thể cần tạo index mới, tốn CPU, bộ nhớ và I/O. Với bảng lớn, cần lập kế hoạch thời gian, tài nguyên và ảnh hưởng đến truy vấn.

PostgreSQL hỗ trợ `CREATE INDEX CONCURRENTLY` để giảm chặn thao tác ghi trong quá trình tạo index. Lệnh này không chạy trong transaction block; nếu dùng Flyway, cần cấu hình migration tương ứng không chạy trong transaction theo cách mà phiên bản Flyway đang dùng hỗ trợ. Không đặt lệnh này trong một migration transaction thông thường rồi giả định PostgreSQL sẽ chấp nhận.

Ví dụ tạo index HNSW mới với tên riêng:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_hnsw_v2_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops);
```

Sau khi index mới được xác nhận hợp lệ và query plan sử dụng đúng index, mới xóa index cũ bằng migration riêng. Kiểm tra `pg_index.indisvalid` hoặc `pg_indexes` sau khi chạy; một lần tạo index concurrent thất bại có thể để lại index invalid cần được xử lý trước lần thử tiếp theo.

Nếu bảng còn nhỏ hoặc môi trường có thể dừng ghi trong maintenance window, tạo index theo cách thông thường có thể đơn giản hơn. Lựa chọn phải dựa trên kích thước dữ liệu và SLA thực tế.

## 11. Expand-contract để deploy an toàn

Với thay đổi không tương thích, nên dùng chiến lược expand-contract để phiên bản ứng dụng cũ và mới có thể cùng hoạt động trong giai đoạn chuyển tiếp.

**Expand:** thêm bảng/cột/index mới mà không xóa cấu trúc cũ. Deploy ứng dụng có thể ghi dữ liệu theo cách tương thích hoặc dual-write trong giai đoạn backfill.

**Migrate:** chuyển dữ liệu và embedding theo batch, đối soát số lượng bản ghi, lỗi và chất lượng truy xuất. Giữ log tiến độ để có thể tiếp tục sau lỗi.

**Switch:** chuyển đọc sang cấu trúc mới bằng cấu hình hoặc feature flag. Theo dõi lỗi, latency, recall và chênh lệch kết quả.

**Contract:** sau khi hết thời gian rollback và xác nhận không còn phiên bản cũ sử dụng bảng cũ, xóa cấu trúc cũ bằng một migration riêng.

```mermaid
flowchart LR
    A["Schema cũ đang phục vụ"] --> B["Expand: tạo schema/index mới"]
    B --> C["Backfill và đối soát"]
    C --> D["Switch: đọc từ cấu trúc mới"]
    D --> E["Theo dõi và giữ rollback window"]
    E --> F["Contract: xóa cấu trúc cũ"]
```

Không gộp tạo bảng mới, chuyển toàn bộ dữ liệu và xóa bảng cũ vào một lần deploy duy nhất. Khi migration dữ liệu lớn thất bại, cần có khả năng tiếp tục hoặc rollback mà không làm mất nguồn tài liệu.

## 12. Rollback và phục hồi

Không phải mọi DDL đều có thể rollback an toàn sau khi ứng dụng đã ghi dữ liệu vào schema mới. Flyway hỗ trợ versioned migrations và có thể tổ chức script undo ở một số edition/cách triển khai, nhưng quy trình production thường nên ưu tiên migration tiến về phía trước (roll-forward) với một migration sửa lỗi mới.

Trước thay đổi lớn:

- Chụp backup database hoặc snapshot phù hợp với RPO/RTO.
- Thử restore backup trên môi trường riêng, không chỉ xác nhận file backup tồn tại.
- Lưu lại phiên bản schema, extension và embedding model hiện hành.
- Giữ bảng/index cũ trong giai đoạn chuyển đổi khi dung lượng cho phép.
- Xác định rõ điều kiện dừng, cách chuyển traffic về phiên bản cũ và cách đối soát dữ liệu mới.

Nếu migration thất bại giữa chừng, kiểm tra `flyway_schema_history`, trạng thái transaction và đối tượng database thực tế trước khi repair. Không xóa lịch sử migration hoặc chạy `repair` một cách tự động để che giấu schema chưa đúng.

## 13. Kiểm thử migration trong CI/CD

Migration cần được kiểm tra trên PostgreSQL có cài đúng phiên bản pgvector gần với production. Có thể dùng Testcontainers với image pgvector để:

1. Khởi tạo database rỗng.
2. Chạy toàn bộ migration từ V1 đến phiên bản hiện tại.
3. Xác nhận extension, schema, table, columns và index.
4. Khởi tạo `PgVectorStore` với `initialize-schema=false`.
5. Ghi document và tìm kiếm thử qua `VectorStore`.
6. Tạo database từ một phiên bản cũ có dữ liệu, sau đó chạy migration nâng cấp.
7. Kiểm tra quyền của migration user và runtime user riêng biệt.

Không chỉ test đường đi từ database rỗng. Nhiều lỗi chỉ xuất hiện khi nâng cấp một schema đã có dữ liệu, ví dụ cột cũ sai dimensions, index tên khác, extension được cài ở schema khác hoặc bảng đã có metadata kiểu khác.

Một số kiểm tra có thể tự động hóa:

| Kiểm tra | Điều cần xác nhận |
|---|---|
| Migration sạch | Database rỗng có thể nâng lên schema mới nhất |
| Migration nâng cấp | Database phiên bản cũ giữ được dữ liệu cần thiết |
| Schema validation | `schema-name`, `table-name` và các cột cấu hình khớp |
| Vector dimensions | Cột vector và model có cùng số chiều |
| Index validity | Index tồn tại, hợp lệ và đúng operator class |
| Runtime privileges | App đọc/ghi được nhưng không thể tạo hoặc xóa schema/table |
| Rollback/restore | Có thể phục hồi theo quy trình đã định nghĩa |

## 14. Lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Ứng dụng startup nhưng không tìm thấy bảng | Migration chưa chạy hoặc cấu hình schema/table sai | Kiểm tra pipeline migration và `schema-name`/`table-name` |
| `CREATE EXTENSION` bị permission denied | Migration user không có quyền cài extension | Nhờ DBA cài extension hoặc cấp quyền đúng quy định |
| `initialize-schema=false` nhưng ứng dụng vẫn cố tạo bảng | Một bean/configuration khác bật schema init | Kiểm tra cấu hình profile và builder của PgVectorStore |
| Lỗi dimension mismatch khi insert/search | Model, property dimensions và cột vector không khớp | Đối chiếu model và schema; backfill sang bảng đúng dimensions |
| Flyway báo checksum mismatch | Migration đã áp dụng bị chỉnh sửa | Khôi phục nội dung migration cũ và tạo version migration mới |
| Index tạo lâu hoặc ảnh hưởng truy vấn | Bảng lớn, index build tốn tài nguyên hoặc khóa ghi | Đánh giá maintenance window hoặc tạo index concurrently |
| App không ghi được sau khi tách role | Runtime role thiếu quyền DML hoặc USAGE schema | Cấp quyền tối thiểu trên đúng schema/table |
| Schema validation thất bại | Tên schema/table sai hoặc đối tượng chưa tồn tại | Chạy migration trước, kiểm tra tên và bật schema validation |

## 15. Quy trình triển khai đề xuất

1. Chốt schema/table, dimensions, metadata column và index type theo embedding model và yêu cầu truy vấn.
2. Viết migration có phiên bản cho extension, schema, table và index; review DDL trước khi triển khai.
3. Chạy migration bằng job riêng với credentials DDL; xử lý extension cần quyền DBA theo quy trình quản trị.
4. Xác minh schema, cột vector, index và quyền sau migration.
5. Cấu hình Spring AI `initialize-schema=false`, `remove-existing-vector-store-table=false` và `schema-validation=true` trong runtime.
6. Cấp cho ứng dụng runtime chỉ quyền cần thiết để đọc/ghi bảng vector.
7. Deploy ứng dụng sau khi migration thành công, rồi chạy health check và smoke test truy xuất.
8. Khi đổi dimensions hoặc embedding model, tạo cấu trúc mới, backfill và chuyển traffic theo expand-contract.
9. Chỉ xóa cấu trúc cũ sau khi hoàn tất đối soát và hết thời gian rollback.

Quản lý schema PGvector bằng migration có phiên bản giúp thay đổi database có thể review, kiểm thử và triển khai độc lập với vòng đời ứng dụng. Khi kết hợp `initialize-schema=false`, quyền runtime tối thiểu và quy trình expand-contract, Spring AI service có thể khởi động trên schema đã được chuẩn bị sẵn, còn các thay đổi DDL được thực hiện có kiểm soát.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1.0 – Vector Store Schema Initialization](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Flyway – Versioned Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations)
- [Flyway – PostgreSQL Database Support](https://documentation.red-gate.com/flyway/reference/database-driver-reference/postgresql-database)
- [PostgreSQL – CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html)
- [pgvector – Indexing and Querying](https://github.com/pgvector/pgvector)
