# Chuẩn bị PostgreSQL và các phần mở rộng theo yêu cầu tích hợp

Để dùng PGvector làm nơi lưu embedding trong Spring AI, PostgreSQL cần có extension pgvector được cài trên máy chủ và được bật trong đúng database mà ứng dụng kết nối. Ngoài extension vector, hướng dẫn tích hợp PGvector của Spring AI yêu cầu các extension hstore và uuid-ossp. Sau khi chuẩn bị extension, ứng dụng cần có schema phù hợp, quyền truy cập, kích thước vector khớp với EmbeddingModel và cấu hình kết nối JDBC.

Quá trình chuẩn bị có hai lớp khác nhau: cài các file extension vào PostgreSQL server, sau đó chạy CREATE EXTENSION trong từng database cần sử dụng. Chỉ cài package hoặc chạy Docker image có pgvector chưa tự động bật extension trong database. Phân biệt hai lớp này giúp tránh lỗi “extension is not available” hoặc “type vector does not exist” khi ứng dụng khởi động.

## 1. PGvector hoạt động ở đâu trong kiến trúc?

PGvector là extension của PostgreSQL, bổ sung kiểu dữ liệu vector, các phép đo khoảng cách và các index hỗ trợ tìm kiếm vector. Spring AI cung cấp PgVectorStore để phối hợp EmbeddingModel với PostgreSQL, lưu nội dung, metadata và vector, sau đó thực hiện similarity search.

~~~mermaid
flowchart TD
    A[Ứng dụng Spring AI] --> B[PgVectorStore]
    B --> C[EmbeddingModel]
    C --> D[Vector embedding]
    B --> E[JDBC / PostgreSQL]
    E --> F[Database đã bật extensions]
    F --> G[pgvector: vector type và operators]
    F --> H[hstore và uuid-ossp]
    F --> I[Schema và vector_store table]
    I --> J[Vector column và index]
~~~

Các thành phần có vai trò riêng:

| Thành phần | Vai trò |
|---|---|
| PostgreSQL server | Cung cấp database engine, kết nối, transaction, quyền và lưu trữ |
| pgvector | Bổ sung kiểu vector, distance operators và vector indexes |
| hstore | Bổ sung kiểu dữ liệu key-value của PostgreSQL; nằm trong bộ extension Spring AI yêu cầu cho PGvector |
| uuid-ossp | Cung cấp hàm tạo UUID, ví dụ uuid_generate_v4() |
| PgVectorStore | Adapter Spring AI thao tác với bảng vector và EmbeddingModel |
| EmbeddingModel | Chuyển nội dung thành vector có số chiều xác định |

PGvector không phải một máy chủ database độc lập. Nó chạy bên trong PostgreSQL và dùng cơ chế quản trị, backup, transaction, phân quyền và kết nối của PostgreSQL.

## 2. Hai bước bắt buộc để sử dụng extension

### 2.1. Cài extension vào PostgreSQL server

PostgreSQL cần có các file control, SQL và thư viện nhị phân của extension trong thư mục cài đặt tương ứng với phiên bản server. Bước này thường được thực hiện bằng package hệ điều hành, Docker image đã tích hợp extension hoặc quy trình build/install từ mã nguồn.

Việc cài package không tự bật extension cho tất cả database. Nó chỉ làm cho PostgreSQL server có khả năng tạo extension trong database.

### 2.2. Bật extension trong database đích

Kết nối tới đúng database mà ứng dụng sẽ sử dụng, sau đó chạy:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Các extension được bật theo từng database. Nếu một PostgreSQL server có nhiều database, việc tạo extension trong database A không tự làm cho database B có các kiểu và hàm tương ứng.

Ví dụ, nếu ứng dụng kết nối tới database knowledge, cần chạy các lệnh trên trong knowledge. Không nên chỉ kiểm tra database postgres mặc định rồi kết luận database ứng dụng đã sẵn sàng.

## 3. Kiểm tra PostgreSQL và extension trước khi tích hợp

### 3.1. Kiểm tra phiên bản và database đang kết nối

Sau khi kết nối bằng psql hoặc công cụ quản trị SQL, chạy:

~~~sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    version() AS server_version;
~~~

Lệnh này giúp xác nhận ứng dụng hoặc DBA đang thao tác trên đúng database và user. Cần đối chiếu phiên bản PostgreSQL với phiên bản pgvector/package được nhà cung cấp hỗ trợ.

### 3.2. Kiểm tra extension có sẵn trên server

~~~sql
SELECT
    name,
    default_version,
    installed_version
FROM pg_available_extensions
WHERE name IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY name;
~~~

pg_available_extensions cho biết extension có thể được cài trong database hiện tại hay không và phiên bản mặc định mà server cung cấp. Nếu không có dòng vector, thường là package pgvector chưa được cài đúng cho PostgreSQL instance đang chạy, hoặc image/server đang dùng không chứa extension.

### 3.3. Kiểm tra extension đã được bật trong database hiện tại

~~~sql
SELECT
    extname,
    extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY extname;
~~~

Kết quả cần có đủ ba extension theo yêu cầu tích hợp. Nếu extension xuất hiện trong pg_available_extensions nhưng không có trong pg_extension, extension đã có sẵn trên server nhưng chưa được tạo trong database hiện tại.

### 3.4. Kiểm tra kiểu dữ liệu và hàm cơ bản

Sau khi bật extension, có thể kiểm tra nhanh:

~~~sql
SELECT '[1,2,3]'::vector AS sample_vector;
SELECT 'department => platform'::hstore AS sample_metadata;
SELECT uuid_generate_v4() AS generated_id;
~~~

Nếu các truy vấn chạy thành công, PostgreSQL đã nhận biết kiểu vector, hstore và hàm UUID trong database hiện tại. Đây là kiểm tra cơ bản; vẫn cần kiểm tra schema, quyền và cấu hình kết nối của ứng dụng.

## 4. Chọn cách cung cấp PostgreSQL có pgvector

Có ba hướng phổ biến:

1. Dùng Docker image đã tích hợp PostgreSQL và pgvector cho môi trường local, CI hoặc development.
2. Cài package pgvector tương ứng với phiên bản PostgreSQL trên máy chủ tự quản lý.
3. Dùng dịch vụ PostgreSQL managed có hỗ trợ pgvector và cho phép bật extension.

### 4.1. Chạy local bằng Docker Compose

Ví dụ sau dùng image đã đóng gói PostgreSQL 18 và pgvector 0.8.7. Hãy chọn tag phù hợp với phiên bản PostgreSQL và hệ điều hành nền của môi trường thực tế; tránh dùng tag latest không cố định.

~~~yaml
services:
  postgres:
    image: pgvector/pgvector:0.8.7-pg18-bookworm
    container_name: spring-ai-pgvector
    environment:
      POSTGRES_DB: knowledge
      POSTGRES_USER: app_admin
      POSTGRES_PASSWORD: change-me-local
    ports:
      - "5432:5432"
    volumes:
      - pgvector_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_admin -d knowledge"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  pgvector_data:
~~~

Khởi chạy:

~~~bash
docker compose up -d
~~~

Kết nối vào database knowledge:

~~~bash
docker exec -it spring-ai-pgvector psql -U app_admin -d knowledge
~~~

Sau đó bật extension trong database:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Volume pgvector_data giữ dữ liệu PostgreSQL qua các lần container được tạo lại. Nếu xóa volume, dữ liệu database trong volume đó cũng bị xóa; không dùng thao tác xóa volume như một cách restart thông thường.

Image trên phục vụ minh họa local. Production cần pin phiên bản image, quản lý secret ngoài file compose, cấu hình backup, storage, TLS, network policy và giám sát PostgreSQL.

### 4.2. Cài trên Linux

Với Debian/Ubuntu sử dụng PostgreSQL repository tương ứng, pgvector có thể được cài bằng package được build cho major version của PostgreSQL. Ví dụ với PostgreSQL 18:

~~~bash
sudo apt install postgresql-18-pgvector
~~~

Tên package phải khớp major version của PostgreSQL server. Không cài package dành cho PostgreSQL 17 rồi kỳ vọng PostgreSQL 18 tự nạp được thư viện đó. Nếu package không có trong repository hiện tại, cần cấu hình repository phù hợp theo hướng dẫn của nhà phân phối hoặc build extension từ mã nguồn.

Với cách build từ mã nguồn trên Linux/macOS, cần cài công cụ build và PostgreSQL development headers tương ứng:

~~~bash
git clone --branch v0.8.7 https://github.com/pgvector/pgvector.git
cd pgvector
make
make install
~~~

Lệnh make install có thể cần quyền quản trị vì ghi vào thư mục extension của PostgreSQL. Nếu máy có nhiều PostgreSQL instance, cần chỉ rõ pg_config của đúng phiên bản trước khi build để tránh cài extension vào một server khác.

Sau khi cài package hoặc build xong, restart PostgreSQL nếu quy trình cài đặt yêu cầu, kết nối vào database đích và chạy CREATE EXTENSION.

### 4.3. Dùng PostgreSQL managed

Với dịch vụ managed, người dùng thường không được truy cập filesystem hoặc cài thư viện server. Cần kiểm tra tài liệu nhà cung cấp:

- Dịch vụ có hỗ trợ extension vector/pgvector không?
- Phiên bản extension nào được cung cấp?
- Có cần thêm vector vào danh sách extension được phép không?
- Database role nào có quyền CREATE EXTENSION?
- Có giới hạn về HNSW, IVFFlat, dimension hoặc kích thước index không?
- Có hỗ trợ hstore và uuid-ossp không?
- Backup/restore và replication có giữ extension metadata đúng cách không?

Nếu nhà cung cấp yêu cầu thao tác qua portal hoặc admin role, hãy hoàn thành bước bật extension trước khi cấu hình Spring AI. Không thể cài pgvector chỉ bằng cách thêm dependency Maven nếu database server không cung cấp extension.

## 5. Quyền cần có khi tạo extension và schema

Tạo extension, tạo bảng và tạo index là các thao tác DDL. Database user của ứng dụng không nhất thiết có quyền thực hiện tất cả các thao tác này.

Quyền cần xem xét:

| Thao tác | Quyền/phạm vi cần kiểm tra |
|---|---|
| Kết nối database | CONNECT trên database |
| CREATE EXTENSION | Quyền database phù hợp và chính sách của extension/provider; một số extension cần superuser hoặc admin role |
| Tạo schema | CREATE trên database |
| Tạo bảng trong schema | CREATE trên schema |
| Đọc/ghi bảng vector | SELECT, INSERT, UPDATE, DELETE theo nhu cầu |
| Tạo index | Quyền sở hữu bảng hoặc quyền DDL phù hợp |
| Chạy migration | Role migration có quyền DDL cần thiết |

Không nên cấp superuser cho runtime application chỉ để ứng dụng tự tạo extension. Một cách triển khai an toàn hơn:

1. DBA hoặc migration role có quyền cao hơn cài package và tạo extension.
2. Migration role tạo schema, bảng, index và grant quyền cần thiết.
3. Runtime role chỉ nhận quyền kết nối và thao tác dữ liệu cần cho ứng dụng.
4. Ứng dụng chạy với runtime role trong hoạt động bình thường.

Ví dụ grant quyền dữ liệu sau khi DBA đã tạo schema và bảng:

~~~sql
GRANT CONNECT ON DATABASE knowledge TO spring_ai_app;
GRANT USAGE ON SCHEMA public TO spring_ai_app;
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.vector_store
TO spring_ai_app;
~~~

Nếu bảng dùng sequence hoặc object khác, cần grant thêm quyền tương ứng. Các quyền cụ thể phụ thuộc schema và cách tạo ID. Ví dụ trên không cấp quyền CREATE EXTENSION hoặc quyền DDL cho runtime role.

## 6. Chuẩn bị schema và vector dimension

### 6.1. Kiểu vector cần đúng số chiều

pgvector cung cấp kiểu vector có thể khai báo số chiều:

~~~sql
CREATE TABLE vector_items (
    id bigserial PRIMARY KEY,
    embedding vector(3)
);
~~~

Trong ví dụ, vector có đúng ba phần tử. Với ứng dụng Spring AI, số chiều thực tế phải khớp với output của EmbeddingModel và cấu hình PgVectorStore. Không được chọn 1536 chỉ vì đó là ví dụ phổ biến trong tài liệu.

Trước khi tạo bảng, xác định:

- Model embedding và phiên bản model.
- Số chiều vector mà model trả về.
- Có dùng tùy chọn dimensions để giảm hoặc thay đổi chiều không.
- Bảng hiện tại đã được tạo với vector(n) nào.
- Index được tạo cho kiểu vector và metric nào.

Nếu đổi embedding model hoặc dimensions, các vector cũ và mới có thể không cùng không gian biểu diễn. Cần thiết kế tái embedding và migration phù hợp; không chỉ sửa property rồi tiếp tục ghi vào cột có dimension cũ.

### 6.2. Bảng mặc định minh họa của Spring AI

Tài liệu Spring AI mô tả cấu trúc bảng vector_store mặc định với các trường định danh, nội dung, metadata và embedding. Ví dụ rút gọn:

~~~sql
CREATE TABLE IF NOT EXISTS vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);
~~~

1536 chỉ là số chiều minh họa. Phải thay bằng số chiều thực của embedding model đang dùng. Khi tự quản lý schema, cần đối chiếu DDL với phiên bản Spring AI và cấu hình tên schema, bảng, cột của PgVectorStore. Không tự ý đổi kiểu cột hoặc tên cột mà không cấu hình adapter tương ứng.

### 6.3. Tạo vector index

Ví dụ tạo HNSW index cho cosine distance:

~~~sql
CREATE INDEX IF NOT EXISTS vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops);
~~~

Operator class phải khớp với distance type mà ứng dụng dùng. Nếu cấu hình Euclidean hoặc inner product, operator class sẽ khác. HNSW và IVFFlat là các lựa chọn approximate nearest neighbor; nếu chưa tạo index, PostgreSQL vẫn có thể thực hiện exact search nhưng chi phí có thể tăng khi số vector lớn.

Không cần quyết định index tối ưu ngay trong bước cài extension. Trước tiên cần xác nhận extension, schema và dimension hoạt động đúng; sau đó benchmark index theo dữ liệu và workload thực tế.

## 7. Cấu hình Spring AI PgVectorStore

### 7.1. Thêm dependency

Với Spring AI 2.1.x sử dụng Spring Boot starter, dependency vector store là:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
~~~

Ứng dụng cũng cần một starter cung cấp EmbeddingModel, ví dụ:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

Các dependency Spring AI cần được quản lý bằng BOM cùng phiên bản tương thích. Không trộn starter của các release khác nhau. Nếu cấu hình thủ công thay vì dùng Spring Boot starter, cần các dependency JDBC, PostgreSQL driver và artifact PgVectorStore phù hợp với release đó.

### 7.2. Cấu hình datasource và PgVectorStore

Ví dụ application.yml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: spring_ai_app
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        max-document-batch-size: 1000
~~~

Giải thích:

| Thuộc tính | Mục đích |
|---|---|
| datasource.url | JDBC URL tới database đã bật extension |
| datasource.username/password | Tài khoản kết nối; password nên lấy từ secret manager hoặc environment |
| initialize-schema | Cho phép PgVectorStore tự khởi tạo extension/schema khi được bật |
| dimensions | Số chiều embedding; phải khớp model và vector column |
| index-type | Loại index vector, ví dụ HNSW hoặc IVFFlat |
| distance-type | Metric dùng để tìm kiếm, ví dụ COSINE_DISTANCE |
| max-document-batch-size | Giới hạn số document xử lý trong một batch của adapter |

Các giá trị trên là cấu hình minh họa cho Spring AI 2.1.x. Hãy kiểm tra configuration properties của đúng release đang dùng trước khi triển khai. Nếu model không có 1536 chiều, phải đổi dimensions hoặc để adapter xác định theo cơ chế được release hỗ trợ.

### 7.3. Schema initialization là opt-in

Trong Spring AI hiện hành, schema initialization của vector store mặc định không tự bật. Với PGvector, có thể bật qua property initialize-schema hoặc builder option initializeSchema(true). Khi bật, PgVectorStore có thể cố gắng tạo các extension cần thiết, bảng vector_store và index nếu chưa có.

Ví dụ cấu hình local:

~~~yaml
spring:
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
~~~

Chỉ bật khi database role có đủ quyền và môi trường cho phép ứng dụng thực hiện DDL. Trong production, thường nên quản lý extension và schema bằng migration có kiểm soát, sau đó giữ initialize-schema false cho runtime application. Điều này tránh cấp quyền DDL rộng cho tài khoản ứng dụng và giúp thay đổi schema được review, version hóa.

Không bật remove-existing-vector-store-table trong môi trường có dữ liệu thật nếu chưa hiểu rõ tác động; thuộc tính này có thể xóa bảng vector hiện có khi ứng dụng khởi động.

## 8. Kiểm tra kết nối từ ứng dụng

Sau khi cấu hình datasource, extension, schema và embedding model, có thể inject VectorStore và thêm một document thử nghiệm:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class PgVectorSmokeTest {

    private final VectorStore vectorStore;

    public PgVectorSmokeTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> verify() {
        Document document = new Document(
                "PGvector đã sẵn sàng cho semantic search.",
                Map.of("source", "smoke-test", "status", "ACTIVE")
        );

        vectorStore.add(List.of(document));

        return vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query("Kiểm tra tìm kiếm vector")
                        .topK(3)
                        .build()
        );
    }
}
~~~

Smoke test này kiểm tra đường đi từ Spring bean, datasource, EmbeddingModel đến thao tác ghi và tìm kiếm. Chạy trong database test hoặc môi trường local; không để dữ liệu kiểm thử lẫn trong corpus production. Nếu chạy nhiều lần, nên dùng ID kiểm thử ổn định và có bước dọn dữ liệu sau test.

## 9. Migration và quản lý vòng đời extension

### 9.1. Đưa extension vào migration

Nếu dùng Flyway hoặc Liquibase, có thể tạo migration bật extension trước migration tạo bảng:

~~~sql
-- V001__enable_pgvector_extensions.sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Migration tạo bảng và index nên chạy sau khi extension đã tồn tại. Trong nhiều tổ chức, DBA chạy migration extension bằng role có quyền cao hơn; migration ứng dụng sau đó chạy bằng role có quyền tạo bảng/index trong schema.

Thứ tự migration cần được kiểm soát:

1. Kiểm tra server có package extension tương thích.
2. Bật extension trong database đích.
3. Tạo schema và bảng với dimension đúng.
4. Tạo index theo metric được chọn.
5. Cấp quyền cho runtime role.
6. Khởi động ứng dụng và chạy smoke test.

### 9.2. Kiểm tra và nâng cấp phiên bản extension

Kiểm tra phiên bản đang được cài trong database:

~~~sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'vector';
~~~

Sau khi cài phiên bản pgvector mới trên server, có thể cần cập nhật extension trong từng database:

~~~sql
ALTER EXTENSION vector UPDATE;
~~~

Chỉ chạy lệnh nâng cấp sau khi đã kiểm tra release notes, tương thích PostgreSQL, backup và kế hoạch bảo trì. Nâng package trên server và nâng extension trong database là hai bước riêng biệt. Không phải cứ cập nhật Docker image là mọi database hiện có tự động được ALTER EXTENSION.

## 10. Lỗi thường gặp khi chuẩn bị PostgreSQL và PGvector

| Lỗi | Nguyên nhân thường gặp | Cách kiểm tra hoặc xử lý |
|---|---|---|
| extension vector is not available | Server chưa cài package pgvector hoặc cài sai PostgreSQL major version | Kiểm tra pg_available_extensions và package trên server |
| type vector does not exist | Chưa chạy CREATE EXTENSION vector trong database hiện tại | Kiểm tra pg_extension và bật extension trong đúng database |
| permission denied to create extension | Role không có quyền hoặc provider yêu cầu admin thao tác | Nhờ DBA/provider bật extension bằng role phù hợp |
| function uuid_generate_v4 does not exist | uuid-ossp chưa được bật trong database | CREATE EXTENSION "uuid-ossp" |
| type hstore does not exist | hstore chưa được bật | CREATE EXTENSION hstore |
| vector dimensions do not match | EmbeddingModel output khác vector(n) trong bảng | Kiểm tra model dimensions, cấu hình PgVectorStore và schema |
| relation vector_store does not exist | Chưa tạo schema/table hoặc app trỏ sai schema/database | Kiểm tra current_database(), search_path và migration |
| index operator class không phù hợp | Distance type và operator class không khớp | Tạo lại index với operator class đúng metric |
| application không kết nối được | Sai JDBC URL, credential, TLS hoặc network policy | Kiểm tra datasource và kết nối psql từ cùng network |
| schema initialization thất bại | initialize-schema bật nhưng runtime role thiếu quyền DDL | Tạo schema bằng migration hoặc cấp quyền tối thiểu phù hợp |
| Docker restart làm mất dữ liệu | Không gắn persistent volume hoặc volume bị xóa | Dùng volume và quy trình backup/restore |

Khi gặp lỗi, nên kiểm tra theo thứ tự: kết nối tới đúng database, extension có sẵn trên server, extension đã bật trong database, quyền DDL/DML, schema/table, vector dimension và cấu hình adapter.

## 11. Checklist trước khi kết nối Spring AI

- [ ] PostgreSQL server đang chạy và phiên bản được hỗ trợ.
- [ ] pgvector được cài đúng với major version PostgreSQL.
- [ ] Database đích đã bật vector, hstore và uuid-ossp.
- [ ] Đã kiểm tra extversion trong pg_extension.
- [ ] Runtime role có CONNECT và quyền DML cần thiết.
- [ ] Migration role/DBA có quyền tạo extension, schema, bảng và index khi cần.
- [ ] Vector column dùng dimension khớp EmbeddingModel.
- [ ] Distance type và index operator class được chọn nhất quán.
- [ ] JDBC URL trỏ đúng database và schema.
- [ ] initialize-schema được đặt có chủ đích; mặc định nên giữ false trong production nếu schema do migration quản lý.
- [ ] Secret không được hard-code trong application.yml hoặc source control.
- [ ] Docker dùng tag image cố định và persistent volume.
- [ ] Có backup, migration và quy trình nâng cấp extension.
- [ ] Đã chạy smoke test add và similaritySearch trong môi trường test.

## 12. Ghi nhớ

- PGvector là extension chạy bên trong PostgreSQL, không phải database server riêng.
- Cần cài extension vào PostgreSQL server trước, sau đó CREATE EXTENSION trong từng database sử dụng.
- Tích hợp Spring AI PGvector yêu cầu các extension vector, hstore và uuid-ossp.
- Kiểm tra pg_available_extensions để biết server có extension và pg_extension để biết database hiện tại đã bật extension hay chưa.
- Quyền tạo extension có thể cần DBA hoặc admin role; không nên cấp superuser cho runtime application.
- Vector column phải có số chiều khớp với embedding model và cấu hình PgVectorStore.
- Spring AI schema initialization là opt-in; initialize-schema mặc định false trong các release hiện hành.
- Production nên quản lý extension, schema, index và quyền bằng migration/DBA có kiểm soát.
- Pin phiên bản PostgreSQL/pgvector, backup dữ liệu và kiểm thử nâng cấp trước khi triển khai.

Khi PostgreSQL server đã có pgvector, database đích đã bật đủ extension và schema khớp với embedding model, Spring AI PgVectorStore mới có nền tảng phù hợp để lưu và tìm kiếm vector. Chuẩn bị đúng từ đầu giúp tránh lỗi khởi động, sai dimension và rủi ro quyền truy cập khi đưa semantic search vào vận hành.

## Tài liệu tham khảo

- Spring AI Reference – PGvector: https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html
- Spring AI Reference – Schema initialization: https://docs.spring.io/spring-ai/reference/rag/vector-store/batching.html
- pgvector README và hướng dẫn cài đặt: https://github.com/pgvector/pgvector
- pgvector changelog: https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md
