# Kiểm tra chỉ mục đã sẵn sàng và xử lý thay đổi cấu hình

Một ứng dụng Spring AI có thể kết nối được PostgreSQL hoặc vector database, tạo được bean `VectorStore` và ghi được document nhưng vẫn chưa chắc đã có chỉ mục vector sẵn sàng phục vụ truy vấn. Bảng có thể chưa được tạo, index đang build, index bị invalid sau một lần migration lỗi, dimension không khớp với embedding model hoặc query planner không sử dụng index như dự kiến.

Vì vậy, cần kiểm tra readiness của chỉ mục trước khi đưa luồng tìm kiếm vào phục vụ người dùng và có quy trình rõ ràng khi cấu hình thay đổi. Với Spring AI, `VectorStore` cung cấp abstraction để ghi và tìm kiếm document; trạng thái sẵn sàng của index thường phải được xác minh ở tầng database và orchestration của ứng dụng. Bài này dùng PGvector làm ví dụ cụ thể, đồng thời trình bày các nguyên tắc có thể áp dụng cho vector store khác.

## 1. Phân biệt ứng dụng đã khởi động và index đã sẵn sàng

Có ít nhất ba trạng thái khác nhau:

1. **Ứng dụng sẵn sàng:** Spring context đã khởi tạo, cấu hình và dependency injection thành công.
2. **Vector store sẵn sàng:** ứng dụng kết nối được backend, schema cần thiết tồn tại và các thao tác cơ bản có thể thực hiện.
3. **Vector index sẵn sàng:** index đúng bảng, dimension, metric và cấu hình đã được tạo thành công, có thể phục vụ workload dự kiến.

Ba trạng thái này không đồng nghĩa. Ví dụ, `PgVectorStore` bean có thể được tạo thành công nhưng một index HNSW vẫn đang build hoặc migration tạo index đã thất bại. Tương tự, bảng vector có thể tồn tại nhưng cột `vector(1536)` không tương thích với model hiện tại trả về 768 chiều.

Spring AI không định nghĩa một trạng thái readiness chung áp dụng cho mọi implementation `VectorStore`. Vì vậy, ứng dụng nên xác định các điều kiện readiness dựa trên backend cụ thể và nghiệp vụ của mình. Với PGvector, có thể kiểm tra extension, bảng, cột vector, index catalog, dữ liệu và query plan.

## 2. Xác định tiêu chí readiness

Trước khi viết health check, hãy xác định index được coi là sẵn sàng khi thỏa những điều kiện nào. Một checklist thực tế có thể gồm:

| Nhóm | Điều kiện cần xác minh | Ý nghĩa |
|---|---|---|
| Kết nối | Database có thể truy cập bằng tài khoản ứng dụng | Ứng dụng có thể thực hiện thao tác cần thiết |
| Extension | PGvector đã được cài và có phiên bản được hỗ trợ | Database hiểu kiểu vector và toán tử cần dùng |
| Schema | Schema, bảng và cột vector tồn tại | VectorStore có nơi lưu dữ liệu |
| Dimension | Số chiều cột khớp embedding model | Tránh lỗi ghi và truy vấn vector |
| Metric | Distance operator class khớp metric truy vấn | Index có thể phục vụ phép đo mong muốn |
| Index catalog | Index tồn tại, sẵn sàng và hợp lệ | PostgreSQL có thể sử dụng index |
| Dữ liệu | Dữ liệu ingest đã đạt mức tối thiểu của nghiệp vụ | Truy vấn có nội dung để tìm |
| Statistics | Thống kê planner đã được cập nhật khi cần | Planner có thông tin để chọn kế hoạch phù hợp |
| Smoke search | Truy vấn thử chạy thành công trong đúng scope | Kiểm tra được toàn bộ đường đi ứng dụng-backend |
| Query plan | Workload đại diện có kế hoạch truy vấn phù hợp | Index không chỉ tồn tại mà còn có cơ hội được sử dụng |

Không phải môi trường nào cũng cần mọi điều kiện để chuyển trạng thái readiness. Ví dụ, một môi trường mới tạo có thể cho phép ứng dụng khởi động trước khi ingest dữ liệu; nhưng chức năng semantic search chỉ nên được bật khi index và dữ liệu đã đạt điều kiện nghiệp vụ.

## 3. Quản lý trạng thái index ở tầng ứng dụng

Có thể định nghĩa trạng thái vận hành cho mỗi index trong ứng dụng:

| Trạng thái ứng dụng | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| `ABSENT` | Schema hoặc index chưa tồn tại | Chạy migration/khởi tạo |
| `BUILDING` | Đang tạo hoặc tái tạo index | Theo dõi tiến độ, chưa chuyển traffic |
| `READY` | Đã qua các kiểm tra bắt buộc | Cho phép ingest/search theo chính sách |
| `DEGRADED` | Index dùng được nhưng có cảnh báo về hiệu năng hoặc recall | Tiếp tục phục vụ nếu chính sách cho phép, đồng thời cảnh báo |
| `FAILED` | Migration hoặc kiểm tra readiness thất bại | Dừng chuyển traffic, điều tra và phục hồi |

Đây là state machine do ứng dụng hoặc quy trình triển khai quản lý, không phải enum trạng thái chuẩn của Spring AI hay PostgreSQL. Có thể lưu trạng thái cùng các thông tin như `indexName`, `schemaVersion`, `configFingerprint`, `buildStartedAt`, `readyAt` và `lastError`.

Một cách tổ chức tốt là tách liveness và readiness:

- **Liveness:** tiến trình còn hoạt động và không bị deadlock.
- **Readiness:** ứng dụng có thể phục vụ đúng chức năng mà instance được giao. Với search instance, cần xác nhận index đang active đã sẵn sàng.

Không nên đánh dấu toàn bộ ứng dụng unhealthy chỉ vì một index phụ đang được rebuild nếu traffic có thể tiếp tục dùng index cũ. Trong mô hình blue/green, index cũ có thể giữ trạng thái `READY` trong khi index mới ở `BUILDING`.

## 4. Kiểm tra PostgreSQL và extension PGvector

Trước tiên, xác nhận extension đã được cài trong đúng database:

```sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'vector';
```

Nếu không có dòng kết quả, extension chưa được cài trong database hiện tại hoặc tài khoản không nhìn thấy catalog theo cách truy vấn đang dùng. Có thể cài bằng migration hoặc quyền quản trị phù hợp:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Không nên để mọi instance ứng dụng tự ý cài extension trong production nếu quy trình vận hành yêu cầu DBA quản lý schema. Hãy xác minh extension version đáp ứng các tính năng mà migration và index configuration cần sử dụng.

Kiểm tra bảng vector nằm trong schema dự kiến:

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name = 'knowledge_vectors';
```

Kiểm tra kiểu cột và số chiều:

```sql
SELECT
    column_name,
    data_type,
    udt_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'knowledge_vectors';
```

`information_schema` có thể cho biết kiểu nền là `USER-DEFINED`; để xem đầy đủ định nghĩa cột, có thể dùng `\d+ public.knowledge_vectors` trong `psql` hoặc truy vấn catalog PostgreSQL. Với cột `vector(n)`, `n` phải khớp số chiều embedding model được cấu hình cho index.

## 5. Kiểm tra index tồn tại, ready và valid

PostgreSQL lưu thông tin index trong catalog `pg_class`, `pg_index`, `pg_namespace` và `pg_am`. Với một bảng vector, có thể kiểm tra index như sau:

```sql
SELECT
    ns.nspname AS table_schema,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    am.amname AS access_method,
    pi.indisready,
    pi.indisvalid,
    pi.indislive,
    pg_get_indexdef(idx.oid) AS index_definition
FROM pg_index pi
JOIN pg_class tbl ON tbl.oid = pi.indrelid
JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
JOIN pg_class idx ON idx.oid = pi.indexrelid
JOIN pg_am am ON am.oid = idx.relam
WHERE ns.nspname = 'public'
  AND tbl.relname = 'knowledge_vectors';
```

Các cờ quan trọng:

- `indisready`: index đã sẵn sàng nhận cập nhật từ thao tác ghi.
- `indisvalid`: planner có thể sử dụng index cho truy vấn.
- `indislive`: index chưa bị đánh dấu trong quá trình drop.

Với một index cần phục vụ truy vấn, thông thường phải xác nhận cả `indisready` và `indisvalid` là `true`. Chỉ thấy tên index trong `pg_indexes` chưa đủ để kết luận index hợp lệ.

Có thể xem nhanh định nghĩa index bằng:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'knowledge_vectors';
```

Định nghĩa phải khớp với cấu hình mong muốn: access method `hnsw` hoặc `ivfflat`, cột vector đúng, operator class đúng metric và các tham số build đúng. Nếu có nhiều index trên cùng bảng, readiness check phải xác định đúng index phục vụ workload chứ không chỉ kiểm tra bảng có ít nhất một index bất kỳ.

## 6. Theo dõi quá trình tạo index

Tạo index trên bảng lớn có thể mất thời gian. PostgreSQL cung cấp `pg_stat_progress_create_index` để theo dõi tiến độ một số loại thao tác tạo index:

```sql
SELECT
    pid,
    datname,
    relid::regclass AS table_name,
    index_relid::regclass AS index_name,
    command,
    phase,
    lockers_total,
    lockers_done,
    blocks_total,
    blocks_done,
    tuples_total,
    tuples_done
FROM pg_stat_progress_create_index;
```

Các cột tiến độ có thể có giá trị khác nhau theo giai đoạn build và phiên bản PostgreSQL. Không nên dùng một phần trăm tự tính từ các cột này như cam kết chính xác về thời gian hoàn tất.

Trong thời gian index build, ứng dụng nên giữ trạng thái `BUILDING` cho index mới. Khi lệnh kết thúc, vẫn cần kiểm tra `indisready`, `indisvalid`, định nghĩa index và smoke search trước khi chuyển sang `READY`.

Nếu dùng `CREATE INDEX CONCURRENTLY`, lưu ý lệnh này không được chạy bên trong transaction block. Với Flyway hoặc công cụ migration khác, cần cấu hình migration tương ứng để không bọc lệnh trong transaction nếu công cụ và phiên bản hỗ trợ cách chạy đó. Nếu build concurrent thất bại, PostgreSQL có thể để lại index invalid; phải kiểm tra catalog và xử lý index lỗi trước khi chạy lại.

## 7. Xác minh dimension và tính nhất quán của model

Index vector chỉ có ý nghĩa khi vector tài liệu và vector truy vấn thuộc cùng không gian biểu diễn. Vì vậy, readiness không nên chỉ kiểm tra dimension ở database.

Thông tin cần đối chiếu:

| Thành phần | Giá trị cần khớp |
|---|---|
| Embedding provider | Provider và endpoint dự kiến |
| Embedding model | Model ID và revision/tag |
| Vector output | Số chiều và kiểu dữ liệu |
| Preprocessing | Quy tắc chuẩn hóa, prefix, ngôn ngữ và chunking có ảnh hưởng embedding |
| Database column | Kiểu `vector(n)` và `n` |
| Index operator class | Metric tương ứng với truy vấn |
| Query path | Cùng model/configuration dùng khi tạo query embedding |

Có thể kiểm tra dimension của dữ liệu đã lưu:

```sql
SELECT
    vector_dims(embedding) AS dimensions,
    count(*) AS rows_count
FROM public.knowledge_vectors
GROUP BY vector_dims(embedding);
```

Truy vấn này giả định cột tên `embedding` và dữ liệu có thể gọi `vector_dims`. Với cột `vector(n)`, PostgreSQL/pgvector đã ràng buộc số chiều ở schema. Việc kiểm tra dữ liệu vẫn hữu ích khi schema dùng kiểu vector không cố định chiều hoặc khi cần phát hiện dữ liệu bất thường.

Nên tạo một fingerprint cấu hình, ví dụ hash từ model ID, revision, dimension, metric, preprocessing version, table name và index definition. Khi ứng dụng khởi động, so sánh fingerprint mong đợi với fingerprint đã được dùng để tạo index. Nếu khác nhau ở thuộc tính ảnh hưởng tính tương thích, không nên âm thầm tiếp tục ghi vào index cũ.

## 8. Xác minh metric và operator class

Với PGvector, operator class phải khớp với phép đo khoảng cách:

| Metric | Toán tử | Operator class |
|---|---|---|
| L2 / Euclidean | `<->` | `vector_l2_ops` |
| Cosine distance | `<=>` | `vector_cosine_ops` |
| Negative inner product | `<#>` | `vector_ip_ops` |

Ví dụ tạo HNSW index cho cosine distance:

```sql
CREATE INDEX knowledge_vectors_hnsw_cosine_idx
ON public.knowledge_vectors
USING hnsw (embedding vector_cosine_ops);
```

Nếu ứng dụng chuyển từ cosine sang L2 nhưng vẫn giữ index với `vector_cosine_ops`, planner có thể không dùng index đó cho truy vấn L2. Thay metric là thay đổi cấu trúc index và cần kế hoạch tạo index tương ứng, không chỉ đổi một property trong `application.yml`.

## 9. Xác minh index có được query planner sử dụng

Index tồn tại và hợp lệ chưa đảm bảo PostgreSQL sẽ chọn nó cho mọi truy vấn. Query planner cân nhắc kích thước bảng, thống kê, điều kiện lọc, operator class, giới hạn kết quả và chi phí ước tính.

Dùng `EXPLAIN` để xem kế hoạch:

```sql
EXPLAIN
SELECT id
FROM public.knowledge_vectors
ORDER BY embedding <=> '[0.01, 0.02, 0.03]'::vector
LIMIT 5;
```

Vector trong ví dụ có ba chiều để minh họa cú pháp; truy vấn thật phải dùng đúng số chiều của model và bảng. Để đo thời gian thực thi và buffer:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM public.knowledge_vectors
ORDER BY embedding <=> '[...]'::vector
LIMIT 5;
```

`EXPLAIN ANALYZE` thực sự chạy truy vấn, vì vậy nên dùng trên dữ liệu và môi trường phù hợp. Với bảng nhỏ, sequential scan có thể nhanh hơn và là lựa chọn đúng của planner. Không nên kết luận index hỏng chỉ vì planner không dùng index ở một bảng thử nghiệm nhỏ.

Sau khi nạp lượng lớn dữ liệu hoặc thay đổi phân bố dữ liệu, cập nhật thống kê:

```sql
ANALYZE public.knowledge_vectors;
```

Hãy kiểm tra bằng query đại diện cho workload thật, gồm cả metadata filter. Một index được dùng tốt cho truy vấn không filter chưa chắc đáp ứng tốt truy vấn có filter tenant hoặc category.

## 10. Thay đổi nào có thể áp dụng mà không rebuild index?

Một số tham số ảnh hưởng cách tìm kiếm tại thời điểm query nhưng không thay đổi vector đã lưu hoặc cấu trúc index.

| Thay đổi | Có cần tạo lại vector? | Có cần rebuild index? | Lưu ý |
|---|---|---|---|
| `topK` | Không | Không | Thay số kết quả trả về |
| Similarity threshold | Không | Không | Lọc kết quả theo điểm tương đồng |
| Metadata filter | Không | Thông thường không | Có thể cần index metadata riêng nếu filter chậm |
| HNSW `ef_search` | Không | Không | Điều chỉnh số ứng viên xét khi query |
| IVFFlat `probes` | Không | Không | Điều chỉnh số list được xét khi query |
| Connection pool/timeout | Không | Không | Thay đổi vận hành kết nối |
| Query timeout hoặc retry policy | Không | Không | Thay đổi hành vi ứng dụng |

Ví dụ điều chỉnh HNSW search effort trong một transaction PostgreSQL:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id
FROM public.knowledge_vectors
ORDER BY embedding <=> '[...]'::vector
LIMIT 5;

COMMIT;
```

Với IVFFlat, `ivfflat.probes` điều chỉnh số list được thăm trong lúc query. Các tham số này có thể tăng recall nhưng thường làm tăng latency. Cần đo trên tập truy vấn đánh giá trước khi áp dụng.

## 11. Thay đổi nào yêu cầu rebuild hoặc tái lập chỉ mục?

Những thay đổi ảnh hưởng không gian embedding hoặc cấu trúc index cần quy trình migration riêng.

| Thay đổi | Tạo lại embedding? | Rebuild index? | Vì sao |
|---|---|---|---|
| Đổi embedding model hoặc revision | Có | Có, thường tạo index mới | Vector mới có thể thuộc không gian khác |
| Đổi số chiều | Có | Có | Cột `vector(n)` và index phải phù hợp dimension mới |
| Đổi preprocessing/prefix có ảnh hưởng embedding | Có | Có | Vector cũ và mới có thể không tương thích |
| Đổi distance metric/operator class | Không nhất thiết | Có | Cấu trúc index phải khớp phép đo mới |
| Đổi HNSW `m` hoặc `ef_construction` | Không | Có | Đây là tham số xây dựng graph |
| Đổi IVFFlat `lists` | Không | Có | Thay cấu trúc phân cụm của index |
| Đổi index type HNSW ↔ IVFFlat | Không | Có | Phải tạo index theo access method mới |
| Đổi metadata schema hoặc cách filter | Tùy | Có thể cần index metadata mới | Phụ thuộc kiểu dữ liệu và workload filter |

Đổi model thường yêu cầu tái tạo embedding cho toàn bộ document/chunk liên quan. Đổi index type hoặc build parameter thường không yêu cầu gọi embedding lại nếu vector đã lưu vẫn hợp lệ; chỉ cần xây index mới trên cột vector hiện tại. Cần phân biệt rõ hai công việc để tránh phát sinh chi phí embedding không cần thiết.

## 12. Cập nhật index an toàn bằng blue/green

Với hệ thống đang phục vụ traffic, không nên drop index đang hoạt động rồi mới tạo index mới nếu việc đó làm gián đoạn tìm kiếm. Một quy trình blue/green có thể gồm:

1. Ghi nhận cấu hình hiện tại và xác định thuộc tính thay đổi.
2. Tạo bảng/collection hoặc index generation mới với tên riêng.
3. Nếu đổi model hoặc preprocessing, ingest lại tài liệu và tạo embedding mới vào generation mới.
4. Nếu chỉ đổi index type/build parameters, có thể xây index mới từ vector đã có hoặc tạo một bảng/index thay thế theo kế hoạch migration.
5. Tạo index và theo dõi trạng thái build.
6. Chạy kiểm tra schema, dimension, operator class, catalog flags và query plan.
7. Chạy smoke search và bộ evaluation retrieval trên generation mới.
8. Chuyển cấu hình ứng dụng sang generation mới bằng một thay đổi routing/configuration có kiểm soát.
9. Theo dõi latency, lỗi, recall và số kết quả sau khi chuyển traffic.
10. Giữ generation cũ trong khoảng rollback đã định; chỉ xóa sau khi xác nhận ổn định.

```mermaid
flowchart TD
    A["Index A đang READY"] --> B["Tạo Index B"]
    B --> C["BUILDING: ingest/rebuild"]
    C --> D["Kiểm tra catalog, dimension, metric"]
    D --> E["Smoke search + evaluation"]
    E --> F{"Đạt tiêu chí?"}
    F -- "Không" --> G["Giữ A, sửa hoặc hủy B"]
    F -- "Có" --> H["Chuyển routing sang B"]
    H --> I["Theo dõi và giữ A để rollback"]
    I --> J["Hết thời gian an toàn: dọn A"]
```

Nếu dữ liệu tiếp tục thay đổi trong lúc build, cần có cơ chế đồng bộ delta: dual-write có kiểm soát, change data capture hoặc một lần catch-up trước cutover. Nếu không, index mới có thể thiếu những document được thêm/cập nhật sau thời điểm snapshot.

## 13. Quản lý migration cho PGvector

Schema và index nên được quản lý bằng migration có version, ví dụ Flyway hoặc Liquibase, đặc biệt trong production. Migration cần thể hiện rõ:

- Tạo extension và bảng.
- Tạo hoặc thay đổi cột vector với dimension cụ thể.
- Tạo index với metric/operator class và build parameters.
- Tạo index metadata phục vụ filter nếu có căn cứ từ workload.
- Phương án rollback hoặc forward-fix.

Ví dụ migration tạo HNSW index:

```sql
CREATE INDEX knowledge_vectors_hnsw_cosine_idx
ON public.knowledge_vectors
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

Ví dụ thay đổi index cần tạo lại:

```sql
DROP INDEX IF EXISTS public.knowledge_vectors_hnsw_cosine_idx;

CREATE INDEX knowledge_vectors_hnsw_cosine_idx
ON public.knowledge_vectors
USING hnsw (embedding vector_cosine_ops)
WITH (m = 24, ef_construction = 96);
```

Đoạn drop/create trực tiếp có thể làm mất khả năng dùng index trong thời gian build. Với bảng đang phục vụ production, cân nhắc tạo index mới bằng tên khác, xác minh xong mới chuyển và drop index cũ. `CREATE INDEX CONCURRENTLY` giảm mức khóa ghi trong một số tình huống nhưng có giới hạn vận hành và không chạy trong transaction block; cần thiết kế migration tương ứng.

Không dùng tùy chọn xóa bảng vector tự động khi khởi động ứng dụng để áp dụng thay đổi cấu hình trong môi trường có dữ liệu cần giữ. Thay đổi phá vỡ tương thích phải có kế hoạch backup, rebuild, validation và rollback.

## 14. Đồng bộ cấu hình giữa Spring AI và database

Một nguồn lỗi phổ biến là cấu hình Spring thay đổi nhưng schema/index database chưa được cập nhật. Nên quản lý một manifest cấu hình cho từng vector store.

Ví dụ manifest dạng YAML để quản lý trong hệ thống cấu hình/deployment:

```yaml
vectorStore:
  name: knowledge
  provider: pgvector
  schema: public
  table: knowledge_vectors
  embedding:
    provider: ollama
    model: nomic-embed-text
    revision: pinned-model-tag
    dimensions: 768
    preprocessingVersion: text-v3
  index:
    type: HNSW
    metric: COSINE_DISTANCE
    operatorClass: vector_cosine_ops
    m: 16
    efConstruction: 64
    efSearch: 100
```

Đây là manifest minh họa do ứng dụng/tổ chức quản lý, không phải cấu trúc property chuẩn của Spring AI. Các property runtime thực tế cần ánh xạ theo starter hoặc builder của phiên bản đang dùng.

Khi deploy, so sánh manifest với trạng thái database quan sát được. Nếu `dimensions`, `metric`, `operatorClass`, model revision hoặc table name không khớp, ứng dụng có thể từ chối bật chức năng search hoặc chỉ cho phép instance phục vụ index generation cũ. Tránh tự động thay đổi schema lớn ngay trong startup nếu không có migration được phê duyệt.

## 15. Kiểm tra readiness từ ứng dụng Spring

Có thể triển khai một health check riêng cho vector index. Health check nên thực hiện các kiểm tra nhanh, có timeout và không tạo embedding cho một tập tài liệu lớn.

Một readiness check thực tế có thể gồm:

1. Kiểm tra database connection.
2. Kiểm tra extension version và schema/table tồn tại.
3. Kiểm tra dimension và index definition khớp manifest.
4. Kiểm tra `indisready` và `indisvalid` của index mong đợi.
5. Chạy một truy vấn nhẹ hoặc smoke search định kỳ.
6. Kiểm tra generation được cấu hình cho instance đang active.

Có thể dùng Spring Boot Actuator `HealthIndicator` hoặc cơ chế readiness probe của nền tảng triển khai để công bố trạng thái. API cụ thể của Actuator tùy phiên bản Spring Boot; health check nên gọi một service kiểm tra riêng thay vì nhúng SQL và logic migration vào controller.

Không nên chạy `EXPLAIN ANALYZE` hoặc truy vấn full scan ở mỗi lần health probe. Các kiểm tra tốn kém nên chạy trong deployment validation hoặc tác vụ giám sát định kỳ. Readiness endpoint cần nhanh, ổn định và tránh tạo tải phụ lên database.

## 16. Xử lý các trạng thái lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Bảng có nhưng index không có | Migration chưa chạy hoặc index creation bị bỏ qua | Kiểm tra migration history và tạo index theo manifest |
| `indisvalid = false` | `CREATE INDEX CONCURRENTLY` thất bại hoặc build bị gián đoạn | Xem lỗi, drop index invalid theo kế hoạch rồi tạo lại |
| `indisready = false` | Index chưa hoàn tất trạng thái sẵn sàng | Kiểm tra tiến trình build và log database |
| Lỗi dimension khi insert/search | Model và cột vector không khớp | Xác minh model output, schema và tạo generation tương thích |
| Query planner không dùng index | Bảng nhỏ, statistics cũ, operator class sai hoặc query không khớp | Chạy `ANALYZE`, kiểm tra `EXPLAIN`, operator và metric |
| Search chậm sau khi thêm filter | Filter chọn tập nhỏ hoặc index metadata chưa phù hợp | Đo query plan có filter, tối ưu metadata index hoặc chiến lược ANN |
| Recall giảm sau rebuild | Tham số index hoặc search effort thay đổi | Chạy lại evaluation set, điều chỉnh build/query parameters |
| Ứng dụng báo READY nhưng search lỗi | Health check chỉ kiểm tra kết nối | Bổ sung schema/index validation và smoke search |
| Index mới thiếu dữ liệu | Không đồng bộ delta trong thời gian rebuild | Catch-up dữ liệu trước cutover hoặc giữ dual-write |

Khi index build thất bại, không nên chỉ chạy lại migration một cách mù quáng. Trước tiên kiểm tra catalog để biết index có tồn tại nhưng invalid hay không, xem log PostgreSQL và xác định có cần drop index lỗi. Việc dọn dẹp phải dựa trên đúng schema và index name để không ảnh hưởng index đang phục vụ.

## 17. Kiểm thử thay đổi cấu hình trước khi cutover

Mỗi lần thay đổi dimension, model, metric hoặc index parameters cần có bộ kiểm tra tương ứng:

- **Schema test:** xác nhận bảng, cột, kiểu vector và dimension.
- **Catalog test:** xác nhận access method, operator class và index flags.
- **Ingestion test:** ghi document mẫu và xác nhận vector được lưu.
- **Search smoke test:** truy vấn một nội dung đã biết và xác nhận có kết quả.
- **Filter test:** xác nhận metadata scope và tenant không bị thay đổi.
- **Performance test:** đo latency, throughput và tài nguyên với dữ liệu gần production.
- **Retrieval evaluation:** so sánh Precision@k, Recall@k, MRR hoặc nDCG với baseline.
- **Rollback test:** xác nhận có thể chuyển routing về index generation cũ.

Đừng chỉ so sánh thời gian truy vấn. Một index ANN có thể nhanh hơn nhưng recall thấp hơn. Cần đặt tiêu chí chấp nhận cho cả hiệu năng lẫn chất lượng retrieval.

## 18. Checklist vận hành

- [ ] Đã ghi rõ model ID/revision, dimension và preprocessing version.
- [ ] Extension và phiên bản PGvector phù hợp.
- [ ] Schema, bảng và cột vector tồn tại đúng vị trí.
- [ ] Dimension của database khớp output của embedding model.
- [ ] Metric và operator class tương ứng.
- [ ] Index đúng tên, đúng access method và build parameters.
- [ ] `indisready` và `indisvalid` đều đạt yêu cầu.
- [ ] Dữ liệu đã ingest và thống kê database được cập nhật khi cần.
- [ ] Smoke search hoạt động với query và filter đại diện.
- [ ] Query plan được kiểm tra bằng workload thực tế.
- [ ] Thay đổi cấu hình đã phân loại thành runtime-only hoặc rebuild-required.
- [ ] Migration có checkpoint, log, rollback/forward-fix và owner rõ ràng.
- [ ] Index mới được đánh giá trước khi chuyển traffic.
- [ ] Index cũ được giữ đủ lâu cho phương án rollback.
- [ ] Readiness probe không chạy truy vấn nặng hoặc tạo embedding không cần thiết.

## Tài liệu tham khảo

- [Spring AI – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [PostgreSQL – System Catalog `pg_index`](https://www.postgresql.org/docs/current/catalog-pg-index.html)
- [PostgreSQL – Progress Reporting](https://www.postgresql.org/docs/current/progress-reporting.html)
- [PostgreSQL – `CREATE INDEX`](https://www.postgresql.org/docs/current/sql-createindex.html)
- [pgvector – HNSW, IVFFlat và query options](https://github.com/pgvector/pgvector)
