# Khởi tạo schema có chủ đích và quản lý quyền tạo đối tượng

Spring AI PgVectorStore cần các đối tượng PostgreSQL để lưu nội dung Document, metadata và embedding vector. Ứng dụng có thể yêu cầu Spring AI tự khởi tạo các đối tượng này khi khởi động, hoặc để DBA và quy trình migration tạo trước schema, bảng, extension và index.

Quyết định này liên quan trực tiếp đến quyền database. Tài khoản có quyền tạo extension, schema, bảng và index thường có phạm vi rộng hơn tài khoản chỉ đọc và ghi dữ liệu. Trong môi trường production, nên xác định rõ ai sở hữu cấu trúc dữ liệu, ai được thay đổi cấu trúc và ứng dụng runtime cần những quyền nào.

## 1. Phân biệt PostgreSQL schema và schema của VectorStore

Trong PostgreSQL, database chứa các schema; schema là namespace chứa bảng, kiểu dữ liệu, function, operator và các đối tượng khác. Ví dụ `ai_vectors.vector_store` chỉ bảng `vector_store` trong schema `ai_vectors`.

PgVectorStore dùng từ “schema initialization” để nói đến việc chuẩn bị cấu trúc lưu trữ cần thiết, bao gồm extension, bảng vector và index. Đây là hai khái niệm liên quan nhưng khác nhau:

- **PostgreSQL schema**: namespace như `public` hoặc `ai_vectors`.
- **PgVectorStore schema initialization**: quá trình chuẩn bị các đối tượng mà adapter cần để lưu và tìm kiếm vector.

Một bảng vector thường chứa các cột:

| Cột | Vai trò |
|---|---|
| `id` | Định danh Document |
| `content` | Nội dung văn bản |
| `metadata` | Metadata của Document |
| `embedding` | Vector do EmbeddingModel tạo |

Luồng khởi tạo và sử dụng:

~~~mermaid
flowchart TD
    A["DBA cài extension trên PostgreSQL"] --> B["Migration tạo schema, bảng và index"]
    B --> C["Cấp quyền cho runtime role"]
    C --> D["Spring Boot khởi tạo PgVectorStore"]
    D --> E["EmbeddingModel tạo vector"]
    E --> F["PgVectorStore đọc/ghi dữ liệu"]
~~~

Spring AI yêu cầu các extension `vector`, `hstore` và `uuid-ossp` được bật trong database. Khi schema initialization được bật, PgVectorStore sẽ thử cài các extension cần thiết và tạo bảng `vector_store` cùng index nếu chưa tồn tại. Xem [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html).

## 2. Hiểu thuộc tính initialize-schema

Với Spring Boot, có thể bật schema initialization bằng:

~~~yaml
spring:
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
~~~

Trong Spring AI 2.1.0, `initialize-schema` mặc định là `false`. Ứng dụng phải bật tường minh nếu muốn PgVectorStore tự khởi tạo cấu trúc. Các phiên bản trước có thể có hành vi mặc định khác, vì vậy cần kiểm tra upgrade notes khi nâng cấp. Xem [PGvector configuration](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html).

Khi bật, PgVectorStore sẽ thử:

1. Cài các extension PostgreSQL mà integration yêu cầu nếu chúng chưa có.
2. Tạo bảng vector nếu bảng chưa tồn tại.
3. Tạo index theo cấu hình index type nếu cần.

Để thao tác này thành công, tài khoản kết nối cần đủ quyền cho từng thao tác. Việc bật một property không cấp thêm quyền cho database role. Nếu PostgreSQL managed service không cho ứng dụng cài extension, startup có thể thất bại dù role có quyền tạo bảng.

### Khi nào nên bật?

| Môi trường | Hướng lựa chọn |
|---|---|
| Local development | Có thể bật để khởi tạo nhanh database dùng riêng cho lập trình |
| Integration test/Testcontainers | Có thể bật trong database tạm thời được tạo riêng cho test |
| Development dùng chung | Chỉ bật khi đã thống nhất owner và quyền tạo đối tượng |
| Staging | Thường tạo cấu trúc qua migration để kiểm thử quy trình gần production |
| Production | Thường để `false`, tạo extension và schema bằng quy trình quản trị/migration có kiểm soát |

Schema initialization tiện lợi cho môi trường dùng một database mới và có quyền phù hợp. Trong production, việc tạo hoặc thay đổi đối tượng nên diễn ra ở một bước triển khai có thể xem xét, kiểm toán và chạy lại có kiểm soát.

## 3. Cấu hình PgVectorStore cho môi trường production

Ví dụ cấu hình khi schema và bảng đã được tạo trước:

~~~yaml
spring:
  datasource:
    url: "${DB_URL}"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"

  ai:
    vectorstore:
      pgvector:
        initialize-schema: false
        schema-name: ai_vectors
        table-name: vector_store
        schema-validation: true
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
~~~

Các thuộc tính liên quan đến việc định vị và kiểm tra cấu trúc:

- `initialize-schema`: có yêu cầu PgVectorStore tự khởi tạo cấu trúc hay không.
- `schema-name`: PostgreSQL schema chứa bảng vector; mặc định là `public`.
- `table-name`: tên bảng vector; mặc định là `vector_store`.
- `schema-validation`: bật kiểm tra tên schema và bảng để bảo đảm chúng hợp lệ và tồn tại.
- `dimensions`: số chiều embedding của cột vector.
- `distance-type` và `index-type`: cấu hình phép đo và kiểu index.

Nếu dùng schema hoặc table name tùy chỉnh, Spring AI khuyến nghị bật `schema-validation`. Các tên cột `content`, `metadata` và `embedding` cũng có thể cấu hình theo bảng hiện hữu; cột `id` không thể đổi tên qua các thuộc tính này. Tên cột không được quote và PostgreSQL xử lý chúng theo quy tắc chữ thường. Xem [Spring AI PGvector configuration properties](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html).

Không bật `remove-existing-vector-store-table` trong môi trường có dữ liệu cần giữ. Thuộc tính này có thể xóa bảng vector hiện có khi khởi động; nó chỉ phù hợp với database dùng một lần và dữ liệu có thể tạo lại.

## 4. Các extension cần có trước khi tạo bảng

Spring AI PGvector hiện yêu cầu các extension:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

- `vector` cung cấp kiểu dữ liệu và toán tử vector của pgvector.
- `hstore` cung cấp kiểu dữ liệu key-value mà integration có thể sử dụng.
- `uuid-ossp` cung cấp hàm tạo UUID, ví dụ `uuid_generate_v4()`.

Các file hỗ trợ extension phải được cài đặt trên PostgreSQL server trước khi chạy `CREATE EXTENSION`. Quyền cài extension phụ thuộc extension và cấu hình máy chủ. Nhiều extension cần quyền superuser; extension được đánh dấu trusted có thể được cài bởi role có quyền `CREATE` trên database. Trong môi trường managed database, thao tác này thường do DBA hoặc nền tảng cung cấp thực hiện. Xem [PostgreSQL — CREATE EXTENSION](https://www.postgresql.org/docs/current/sql-createextension.html).

Không nên cấp superuser cho tài khoản runtime chỉ để tránh lỗi khởi tạo. Nếu tổ chức quản lý extension tập trung, DBA cài extension trước và ứng dụng chỉ sử dụng các đối tượng đã có.

Có thể xác minh extension đã được bật:

~~~sql
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY extname;
~~~

Nếu thiếu một extension, kiểm tra extension có được cài trên server và role thực hiện có quyền cài vào đúng database hay không.

## 5. Tạo schema, bảng và index bằng migration

Khi quản lý cấu trúc ngoài vòng đời khởi động ứng dụng, có thể dùng Flyway, Liquibase hoặc quy trình SQL migration của tổ chức.

Ví dụ tạo schema riêng:

~~~sql
CREATE SCHEMA IF NOT EXISTS ai_vectors;
~~~

Sau khi các extension đã được cài, tạo bảng và index:

~~~sql
CREATE TABLE IF NOT EXISTS ai_vectors.vector_store (
    id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
    content TEXT,
    metadata JSON,
    embedding VECTOR(1536)
);

CREATE INDEX IF NOT EXISTS vector_store_embedding_hnsw_idx
    ON ai_vectors.vector_store
    USING HNSW (embedding vector_cosine_ops);
~~~

Ví dụ này giả định:

- Extension `vector` đã được cài và kiểu `vector` có thể được tìm thấy qua `search_path`.
- Extension `uuid-ossp` đã được bật để hàm `uuid_generate_v4()` tồn tại.
- EmbeddingModel tạo vector 1536 chiều.
- Cấu hình truy xuất dùng cosine distance và index operator class tương ứng.

Nếu extension được cài trong schema khác, cần bảo đảm kiểu dữ liệu, function và operator có thể được phân giải đúng theo `search_path` hoặc được tham chiếu với schema phù hợp. Hãy xác minh trên PostgreSQL thật của môi trường triển khai.

Số chiều trong cột `embedding` phải tương thích với model embedding. Nếu thay số chiều, cần tạo lại cấu trúc cột và tái tạo vector; chỉ đổi property `dimensions` không tự chuyển đổi dữ liệu cũ. Index cũng phải phù hợp với metric. Tài liệu Spring AI PGvector lưu ý giới hạn số chiều của HNSW phụ thuộc pgvector; kiểm tra phiên bản extension và giới hạn đang áp dụng trước khi chọn model có vector chiều lớn. Xem [Spring AI — PGvector schema example](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html).

## 6. Hiểu quyền CREATE, USAGE và quyền trên bảng

PostgreSQL kiểm tra quyền ở nhiều cấp. Một role có thể kết nối database nhưng vẫn không được tạo schema, tạo bảng hoặc truy cập đối tượng trong schema.

| Quyền | Phạm vi | Ý nghĩa |
|---|---|---|
| `CONNECT` | Database | Cho phép kết nối vào database |
| `CREATE` | Database | Cho phép tạo schema và cài extension trusted |
| `USAGE` | Schema | Cho phép tra cứu và sử dụng đối tượng trong schema |
| `CREATE` | Schema | Cho phép tạo đối tượng mới trong schema |
| `SELECT` | Table | Đọc các dòng |
| `INSERT` | Table | Thêm dòng |
| `UPDATE` | Table | Cập nhật dòng |
| `DELETE` | Table | Xóa dòng |

`CREATE` trên database và `CREATE` trên schema là hai quyền khác nhau. Role cần tạo schema mới cần quyền ở database; role cần tạo bảng hoặc index trong schema cần quyền `CREATE` trên schema hoặc phải là owner phù hợp. Role chỉ truy vấn bảng thường cần `USAGE` trên schema và quyền tương ứng trên bảng. Xem [PostgreSQL — Privileges](https://www.postgresql.org/docs/current/ddl-priv.html).

### Vì sao runtime không nên có CREATE?

Ứng dụng runtime chủ yếu cần thêm Document, tìm kiếm, cập nhật hoặc xóa dữ liệu theo nghiệp vụ. Nó không cần tạo schema hoặc thay đổi cấu trúc bảng ở mỗi lần khởi động.

Giữ `CREATE` khỏi runtime role giúp:

- Hạn chế khả năng tạo đối tượng ngoài dự kiến.
- Giảm rủi ro khi ứng dụng hoặc dependency có lỗi.
- Tách quyền thay đổi cấu trúc khỏi quyền xử lý dữ liệu.
- Giúp migration được kiểm tra và kiểm toán riêng.

PostgreSQL cũng cảnh báo rằng schema có quyền `CREATE` nằm trong `search_path` có thể tạo cơ hội cho role không tin cậy thay đổi cách phân giải tên đối tượng. Vì vậy, không cấp quyền tạo đối tượng rộng rãi trên schema mà ứng dụng dùng trong `search_path`. Xem [PostgreSQL — Schemas and Privileges](https://www.postgresql.org/docs/current/ddl-schemas.html).

## 7. Tách database owner, migration role và runtime role

Một cách tổ chức rõ ràng là phân chia ba vai trò:

| Role | Trách nhiệm |
|---|---|
| DBA/extension administrator | Cài hoặc nâng cấp extension, quản lý database |
| Migration/schema owner | Tạo và thay đổi schema, bảng, index qua migration |
| Application runtime | Đọc và ghi dữ liệu vector trong bảng đã tạo |

Ví dụ tạo role và schema (thực hiện bằng tài khoản quản trị phù hợp):

~~~sql
CREATE ROLE vector_owner NOLOGIN;
CREATE ROLE vector_runtime LOGIN PASSWORD 'REPLACE_WITH_SECRET';

CREATE SCHEMA ai_vectors AUTHORIZATION vector_owner;

GRANT CONNECT ON DATABASE knowledge TO vector_runtime;
GRANT USAGE ON SCHEMA ai_vectors TO vector_runtime;
~~~

Migration nên chạy với quyền của `vector_owner` hoặc một role được phép tạo đối tượng trong schema. Runtime role nhận quyền thao tác dữ liệu sau khi bảng được tạo:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE ai_vectors.vector_store
TO vector_runtime;
~~~

Nếu migration tạo thêm bảng trong tương lai và runtime cần truy cập chúng, owner có thể thiết lập default privileges:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE vector_owner
IN SCHEMA ai_vectors
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
TO vector_runtime;
~~~

`ALTER DEFAULT PRIVILEGES` chỉ ảnh hưởng đối tượng được tạo sau đó bởi role được chỉ định; nó không tự cấp quyền trên các bảng đã tồn tại. Với bảng hiện tại, vẫn cần `GRANT` riêng. Quyền `USAGE` trên schema cũng không thay thế quyền `SELECT`, `INSERT`, `UPDATE` hoặc `DELETE` trên bảng.

Ví dụ trên dùng password placeholder. Bí mật thật phải được cấp từ secret manager hoặc cơ chế cấu hình an toàn; không đưa password vào migration được commit.

## 8. Triển khai migration theo thứ tự

Một trình tự triển khai có thể áp dụng:

1. DBA xác nhận phiên bản PostgreSQL và pgvector được hỗ trợ.
2. DBA hoặc quy trình quản trị cài các extension cần thiết.
3. Migration role tạo schema, bảng, cột vector và index.
4. Owner cấp quyền `USAGE` trên schema và quyền DML trên bảng cho runtime role.
5. Ứng dụng được cấu hình `initialize-schema: false`, schema/table name và dimensions tương ứng.
6. Smoke test xác nhận ứng dụng có thể ghi Document và tìm kiếm dữ liệu.
7. Theo dõi lỗi quyền, latency và kế hoạch truy vấn sau triển khai.

Với Flyway, có thể đặt SQL tạo bảng/index trong migration versioned, ví dụ `V1__create_pgvector_store.sql`. Nếu extension cần quyền cao hơn, tách phần cài extension thành bước DBA riêng hoặc một migration chạy bằng principal được phê duyệt. Không mặc định migration role và runtime role phải là cùng một tài khoản.

Khi nâng cấp pgvector hoặc thay đổi index, cần có kế hoạch migration riêng. Không dựa vào việc ứng dụng khởi động lại để tự điều chỉnh cấu trúc dữ liệu production.

## 9. Kiểm tra quyền trước khi khởi động ứng dụng

Có thể kiểm tra role hiện tại và search path:

~~~sql
SELECT current_user;
SHOW search_path;
~~~

Kiểm tra quyền schema:

~~~sql
SELECT
    has_schema_privilege(current_user, 'ai_vectors', 'USAGE') AS can_use_schema,
    has_schema_privilege(current_user, 'ai_vectors', 'CREATE') AS can_create_objects;
~~~

Kiểm tra quyền trên bảng:

~~~sql
SELECT
    has_table_privilege(current_user, 'ai_vectors.vector_store', 'SELECT') AS can_select,
    has_table_privilege(current_user, 'ai_vectors.vector_store', 'INSERT') AS can_insert,
    has_table_privilege(current_user, 'ai_vectors.vector_store', 'UPDATE') AS can_update,
    has_table_privilege(current_user, 'ai_vectors.vector_store', 'DELETE') AS can_delete;
~~~

Trong production, kết quả mong muốn cho runtime role thường là:

- Có `CONNECT` vào database.
- Có `USAGE` trên schema `ai_vectors`.
- Có các quyền DML cần thiết trên bảng vector.
- Không có `CREATE` trên schema nếu ứng dụng không cần tạo đối tượng.
- Không có quyền superuser hoặc quyền cài extension.

Có thể dùng `\dn+` để xem schema và owner, `\dp ai_vectors.vector_store` để xem quyền trên bảng, và `\dx` để xem extension trong psql.

Sau kiểm tra quyền, chạy smoke test qua chính ứng dụng với runtime credentials. Thử thêm một Document, tìm kiếm một câu gần nghĩa, rồi xóa Document thử nghiệm. Smoke test này xác nhận không chỉ quyền PostgreSQL mà cả cấu hình Spring AI, dimensions và metric đều tương thích.

## 10. Xử lý lỗi khởi tạo và quyền truy cập

| Lỗi hoặc triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `permission denied to create extension` | Runtime role không có quyền cài extension hoặc extension cần quyền cao hơn | Nhờ DBA cài extension; không cấp superuser cho ứng dụng |
| `extension ... is not available` | File hỗ trợ extension chưa được cài trên PostgreSQL server | Kiểm tra image, package hoặc dịch vụ PostgreSQL đang dùng |
| `permission denied for schema` | Thiếu `USAGE` hoặc `CREATE` trên schema tùy thao tác | Kiểm tra owner và `GRANT` ở cấp schema |
| `permission denied for table` | Runtime role thiếu quyền DML trên bảng | Kiểm tra `\dp` và cấp quyền cần thiết |
| `relation does not exist` | Sai schema/table name hoặc `search_path` không chứa schema mong muốn | Kiểm tra cấu hình PgVectorStore và tên đối tượng |
| `type "vector" does not exist` | Extension vector chưa bật hoặc kiểu không nằm trong đường phân giải tên | Kiểm tra `pg_extension` và schema của type |
| Lỗi dimension mismatch | Dimensions của cột không khớp embedding model | So sánh model output với kiểu `vector(n)` |
| Startup cố tạo lại bảng hoặc index | `initialize-schema` đang bật hoặc cấu hình khác với môi trường | Kiểm tra effective configuration và profile |
| Không dùng được index | Operator class không phù hợp distance type hoặc index chưa được tạo | Kiểm tra index definition và metric truy vấn |

Không xử lý lỗi quyền bằng cách chuyển ứng dụng sang tài khoản superuser. Hãy xác định câu lệnh thất bại, role thực thi và đối tượng cần quyền, sau đó cấp đúng quyền tối thiểu hoặc chuyển thao tác DDL sang migration.

## 11. Những lựa chọn cần tránh

**Bật initialize-schema trên mọi môi trường.** Điều này khiến startup phụ thuộc vào quyền DDL và có thể làm thay đổi cấu trúc ngoài quy trình release. Chỉ bật khi database được kiểm soát và hành vi tự khởi tạo là chủ đích.

**Dùng tài khoản postgres cho runtime.** Tài khoản quản trị có phạm vi quá rộng so với thao tác đọc/ghi vector. Tạo runtime role riêng và cấp đúng quyền.

**Cấp CREATE cho PUBLIC hoặc cho mọi ứng dụng trên schema dùng chung.** Quyền này cho phép tạo đối tượng trong schema và có thể ảnh hưởng đến việc phân giải tên qua `search_path`. Hạn chế quyền tạo đối tượng ở owner/migration role.

**Để migration và runtime dùng chung credentials.** Khi dùng cùng một principal, ứng dụng có thể vô tình sở hữu hoặc thay đổi cấu trúc mà nó không cần quản lý. Tách secret và quyền theo vai trò.

**Thay dimensions mà không tạo lại cấu trúc và dữ liệu.** Cột vector được tạo với số chiều cụ thể. Đổi model hoặc dimensions cần kế hoạch tạo bảng/index và embedding mới.

**Bật remove-existing-vector-store-table để sửa lỗi schema.** Thuộc tính này có thể xóa bảng hiện có khi khởi động. Hãy dùng migration có kiểm soát và backup trước khi thay đổi cấu trúc dữ liệu.

## 12. Checklist trước khi đưa PGvector vào production

- [ ] PostgreSQL server đã cài extension files tương thích.
- [ ] Các extension `vector`, `hstore`, `uuid-ossp` đã được bật trong đúng database.
- [ ] Schema riêng đã được tạo và owner được xác định.
- [ ] Bảng vector có dimensions khớp EmbeddingModel.
- [ ] Index được tạo với operator class phù hợp distance type.
- [ ] `initialize-schema` được đặt có chủ đích; production thường để `false`.
- [ ] Schema validation được bật khi dùng schema/table name tùy chỉnh.
- [ ] DBA, migration owner và runtime role được tách theo trách nhiệm.
- [ ] Runtime role có `CONNECT`, `USAGE` và quyền DML cần thiết.
- [ ] Runtime role không có `CREATE` hoặc superuser nếu không có yêu cầu rõ ràng.
- [ ] Search path không chứa schema mà role không tin cậy có thể tạo đối tượng.
- [ ] Migration có version, được kiểm thử và có kế hoạch phục hồi.
- [ ] Smoke test chạy bằng runtime credentials thành công.
- [ ] Secret không nằm trong source code, migration hoặc log.

Khởi tạo schema của PgVectorStore là một lựa chọn vận hành, không chỉ là một thuộc tính cấu hình. Dùng tự khởi tạo trong môi trường phát triển có thể giúp thử nghiệm nhanh; dùng migration và quyền tách biệt trong production giúp kiểm soát rõ ai được tạo đối tượng và khi nào cấu trúc dữ liệu thay đổi. Khi quyền được thiết kế đúng, ứng dụng Spring AI chỉ cần quyền đọc/ghi vector để thực hiện nghiệp vụ tìm kiếm.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1.0 — Vector Databases: Schema Initialization](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [PostgreSQL — CREATE EXTENSION](https://www.postgresql.org/docs/current/sql-createextension.html)
- [PostgreSQL — Privileges](https://www.postgresql.org/docs/current/ddl-priv.html)
- [PostgreSQL — Schemas and Privileges](https://www.postgresql.org/docs/current/ddl-schemas.html)
