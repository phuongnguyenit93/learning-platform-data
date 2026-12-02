# Tách tham số tạo chỉ mục khỏi tham số điều chỉnh lúc truy vấn

Trong pgvector, chỉ mục vector giúp PostgreSQL tìm các láng giềng gần nhất nhanh hơn bằng cách đánh đổi một phần độ chính xác lấy tốc độ. Khi dùng HNSW hoặc IVFFlat, có hai nhóm tham số cần được quản lý riêng: tham số quyết định cấu trúc index khi tạo và tham số quyết định mức tìm kiếm trong từng truy vấn.

Phân biệt hai nhóm này giúp tránh một lỗi cấu hình phổ biến: thay `ef_search` hoặc `probes` rồi kỳ vọng cấu trúc index thay đổi, hoặc tạo lại index chỉ để tăng recall cho một nhóm request cần độ chính xác cao. Trong Spring AI, `PgVectorStore` cung cấp abstraction tìm kiếm chung, còn các tham số chuyên biệt của pgvector được điều khiển ở tầng PostgreSQL.

## 1. Exact search và approximate search

Nếu không có ANN index, pgvector thực hiện exact nearest-neighbor search: PostgreSQL tính khoảng cách trên toàn bộ tập vector phù hợp rồi trả về kết quả gần nhất. Cách này có recall đầy đủ đối với phép đo và dữ liệu đang truy vấn, nhưng chi phí tăng theo số vector.

Khi tạo HNSW hoặc IVFFlat, truy vấn chuyển sang approximate nearest-neighbor (ANN). Index tìm một tập ứng viên gần query vector thay vì so sánh chính xác với toàn bộ vector. ANN thường giảm latency khi dữ liệu lớn, nhưng có thể bỏ sót một số láng giềng thật sự gần nhất.

| Cách tìm kiếm | Cơ chế | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Exact (`NONE`, không dùng ANN index) | So sánh toàn bộ vector đủ điều kiện | Recall chính xác; hữu ích làm ground truth | Tốn thời gian khi số vector lớn |
| HNSW | Duyệt đồ thị nhiều tầng | Recall/latency thường tốt; không cần bước huấn luyện index | Tốn RAM và thời gian build hơn |
| IVFFlat | Chia vector thành các list/cluster, chỉ quét một số list gần query | Build nhanh, ít bộ nhớ hơn HNSW | Cần dữ liệu để huấn luyện phân cụm; recall phụ thuộc `probes` |

pgvector hiện hỗ trợ HNSW và IVFFlat cho ANN. `PgVectorStore` của Spring AI cho phép chọn `NONE`, `HNSW` hoặc `IVFFlat` qua cấu hình `index-type`. <https://github.com/pgvector/pgvector> <https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html>

## 2. Nhóm tham số tạo index và nhóm tham số truy vấn

Các tham số chính của hai loại index:

| Index | Tham số tạo index | Ý nghĩa | Tham số truy vấn | Ý nghĩa |
|---|---|---|---|---|
| HNSW | `m` | Số kết nối tối đa của mỗi node ở mỗi tầng đồ thị | `hnsw.ef_search` | Kích thước danh sách ứng viên động khi tìm kiếm |
| HNSW | `ef_construction` | Kích thước danh sách ứng viên khi xây dựng đồ thị | `hnsw.iterative_scan`, `hnsw.max_scan_tuples`, `hnsw.scan_mem_multiplier` | Điều khiển quét lặp và giới hạn tài nguyên khi truy vấn, trên phiên bản pgvector hỗ trợ |
| IVFFlat | `lists` | Số cụm/list dùng để phân vùng vector | `ivfflat.probes` | Số list được quét cho một truy vấn |
| IVFFlat | `lists` | Cấu trúc phân cụm được tạo trong index | `ivfflat.iterative_scan`, `ivfflat.max_probes` | Điều khiển quét lặp và số list tối đa khi truy vấn, trên phiên bản hỗ trợ |

Tham số tạo index được lưu trong cấu trúc index. Muốn thay đổi `m`, `ef_construction` hoặc `lists`, cần tạo lại index với tùy chọn mới. Tham số truy vấn là PostgreSQL runtime setting (GUC); có thể thay đổi theo session hoặc transaction mà không cần build lại index.

## 3. HNSW: m và ef_construction khi tạo index

HNSW xây dựng đồ thị nhiều tầng. Mỗi vector là một node và các cạnh kết nối node với những láng giềng được chọn trong quá trình xây dựng.

### `m`

`m` xác định số kết nối tối đa của mỗi node ở mỗi tầng. Giá trị mặc định của pgvector là 16.

- Tăng `m` có thể làm đồ thị kết nối dày hơn, hỗ trợ tìm kiếm và recall tốt hơn trong một số workload.
- Đổi lại, index lớn hơn, tốn RAM hơn và có thể mất nhiều thời gian hơn để xây dựng/cập nhật.
- Giảm `m` giúp tiết kiệm bộ nhớ, nhưng có thể làm giảm khả năng tìm được các láng giềng phù hợp.

### `ef_construction`

`ef_construction` là kích thước danh sách ứng viên động trong quá trình xây dựng đồ thị. Giá trị mặc định là 64.

- Tăng giá trị này giúp quá trình build xem xét nhiều ứng viên hơn, thường cải thiện chất lượng đồ thị và recall.
- Build index và insert point có thể chậm hơn.
- Giảm giá trị này giúp index được tạo nhanh hơn, nhưng có thể làm chất lượng đồ thị kém hơn.

Ví dụ tạo HNSW index cho cosine distance:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_hnsw_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 24, ef_construction = 128);
```

`vector_cosine_ops` phải khớp phép toán cosine distance mà truy vấn sử dụng. Với L2 distance dùng `vector_l2_ops`; với inner product dùng `vector_ip_ops`. Nếu đổi `m` hoặc `ef_construction`, cần tạo index mới hoặc drop/recreate index hiện có. Hai giá trị ví dụ trên chỉ là điểm bắt đầu để benchmark, không phải cấu hình tối ưu chung.

HNSW có thể được tạo khi bảng chưa có dữ liệu vì không cần huấn luyện phân cụm. Tuy nhiên, với bảng lớn, thời gian build và lượng RAM cần thiết có thể đáng kể. Theo dõi tiến độ bằng `pg_stat_progress_create_index` và không tăng `maintenance_work_mem` đến mức làm cạn bộ nhớ máy chủ.

## 4. HNSW: ef_search khi truy vấn

`hnsw.ef_search` điều khiển kích thước danh sách ứng viên động được xem xét khi tìm kiếm. Giá trị mặc định của pgvector là 40.

- Tăng `ef_search` thường cải thiện recall vì thuật toán xem xét nhiều ứng viên hơn.
- Đổi lại, truy vấn phải xử lý nhiều ứng viên hơn nên latency và CPU có thể tăng.
- Giảm `ef_search` thường làm truy vấn nhanh hơn nhưng có nguy cơ bỏ sót láng giềng gần nhất.

Ví dụ đặt cho session:

```sql
SET hnsw.ef_search = 100;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;
```

`ef_search` không thay đổi đồ thị HNSW và không yêu cầu build lại index. Nó chỉ thay đổi lượng ứng viên mà truy vấn xem xét. Nếu một request cần recall cao còn request khác ưu tiên latency, có thể dùng các giá trị khác nhau theo transaction.

## 5. IVFFlat: lists khi tạo index

IVFFlat phân chia không gian vector thành nhiều list (cluster). Khi truy vấn, hệ thống xác định các list gần query vector rồi chỉ quét một phần trong số đó.

`lists` là số cluster được tạo trong index. Đây là tham số build-time, không phải số list sẽ quét ở mỗi query.

- Tăng `lists` tạo nhiều cluster nhỏ hơn. Điều này có thể giảm lượng vector cần quét nếu query chỉ chọn một số list, nhưng làm quá trình phân cụm phức tạp hơn.
- Giảm `lists` tạo ít cluster lớn hơn. Mỗi list có nhiều vector hơn và truy vấn có thể phải quét nhiều vector hơn.
- Chọn quá nhiều list so với lượng dữ liệu có thể làm chất lượng phân cụm kém hoặc khiến nhiều list rỗng.

pgvector đưa ra heuristic khởi đầu: với tối đa khoảng 1 triệu row, có thể bắt đầu ở `rows / 1000`; với dữ liệu lớn hơn, có thể thử `sqrt(rows)`. Đây là điểm bắt đầu để benchmark, không phải công thức tối ưu cho mọi phân phối vector.

Ví dụ:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_ivfflat_idx
    ON ai.vector_store
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 200);
```

Khác với HNSW, IVFFlat cần dữ liệu để huấn luyện phân cụm. Nên nạp một lượng dữ liệu đại diện trước khi tạo index. Nếu thay đổi `lists`, phải tạo lại index để phân cụm lại vector theo số list mới.

## 6. IVFFlat: probes khi truy vấn

`ivfflat.probes` điều khiển số list được quét trong một truy vấn. Giá trị mặc định là 1.

- Tăng `probes` giúp truy vấn xem xét nhiều cluster hơn, thường cải thiện recall.
- Đổi lại, nhiều vector phải được đánh giá hơn nên latency và CPU tăng.
- Khi `probes` bằng số `lists`, có thể quét tất cả cluster để đạt exact nearest-neighbor search; ở trường hợp này planner sẽ không sử dụng IVFFlat index.

Ví dụ:

```sql
SET ivfflat.probes = 10;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;
```

`probes` không thay đổi cách phân cụm đã lưu trong index. Có thể tăng hoặc giảm theo truy vấn mà không cần build lại IVFFlat index.

## 7. Bảng so sánh build-time và query-time

| Tham số | Loại | Mặc định pgvector | Khi tăng | Cần tạo lại index? |
|---|---|---:|---|---|
| HNSW `m` | Build-time | 16 | Đồ thị dày hơn, có thể tăng recall; tốn RAM và build time | Có |
| HNSW `ef_construction` | Build-time | 64 | Build xem xét nhiều ứng viên hơn; tốn thời gian build/insert | Có |
| HNSW `ef_search` | Query-time | 40 | Thường tăng recall; tăng latency | Không |
| IVFFlat `lists` | Build-time | Không có một mặc định phù hợp mọi workload; cần chọn khi tạo | Tăng số cluster; ảnh hưởng chất lượng phân cụm và lượng dữ liệu mỗi list | Có |
| IVFFlat `probes` | Query-time | 1 | Quét nhiều cluster hơn, thường tăng recall và latency | Không |

Không so sánh trực tiếp giá trị `ef_search = 100` với `probes = 100`: hai tham số đếm hai loại ứng viên khác nhau. Chúng chỉ có thể được so sánh thông qua kết quả đo recall, latency và tài nguyên trên cùng tập truy vấn.

## 8. Đặt tham số query-time theo transaction

Với hệ thống dùng connection pool, tránh đặt `SET hnsw.ef_search = ...` hoặc `SET ivfflat.probes = ...` ở cấp session rồi để connection được trả lại pool. Cấu hình session có thể còn tồn tại khi connection được cấp cho request tiếp theo.

Ưu tiên `SET LOCAL` bên trong transaction. PostgreSQL tự khôi phục giá trị trước đó khi transaction kết thúc:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;

COMMIT;
```

Đối với IVFFlat, thay bằng:

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;

COMMIT;
```

`SET LOCAL` chỉ có hiệu lực trong transaction hiện tại. Nếu chạy ngoài transaction tường minh, giá trị sẽ không tồn tại cho một truy vấn độc lập tiếp theo. Điều này đặc biệt quan trọng khi dùng Spring `JdbcTemplate` và connection pool.

## 9. Áp dụng query-time setting trong Spring AI

`SearchRequest` của Spring AI cung cấp query text, `topK`, similarity threshold và metadata filter. Nó không có thuộc tính portable để đặt `hnsw.ef_search` hoặc `ivfflat.probes`. Đây là PostgreSQL GUC nên cần cấu hình ở tầng JDBC/transaction.

Ví dụ dùng `TransactionTemplate` và `JdbcTemplate` để tăng `hnsw.ef_search` cho một truy vấn:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class TunedVectorSearchService {

    private final JdbcTemplate jdbcTemplate;
    private final TransactionTemplate transactionTemplate;
    private final VectorStore vectorStore;

    public TunedVectorSearchService(
            JdbcTemplate jdbcTemplate,
            PlatformTransactionManager transactionManager,
            VectorStore vectorStore) {
        this.jdbcTemplate = jdbcTemplate;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.vectorStore = vectorStore;
    }

    public List<Document> searchWithHighRecall(String query, int efSearch) {
        if (efSearch < 1 || efSearch > 500) {
            throw new IllegalArgumentException("efSearch must be between 1 and 500");
        }

        return transactionTemplate.execute(status -> {
            jdbcTemplate.queryForObject(
                "select set_config('hnsw.ef_search', ?, true)",
                String.class,
                Integer.toString(efSearch)
            );

            return vectorStore.similaritySearch(
                SearchRequest.builder()
                    .query(query)
                    .topK(10)
                    .build()
            );
        });
    }
}
```

Tham số thứ ba của `set_config` là `true`, tương đương thiết lập cục bộ trong transaction. `TransactionTemplate` phải dùng cùng transaction manager và `DataSource` với `JdbcTemplate` mà `PgVectorStore` sử dụng; khi đó các thao tác JDBC trong transaction tham gia cùng connection đã được Spring quản lý. Nếu store dùng một `DataSource` khác hoặc truy vấn chạy ở thread/connection khác, setting sẽ không áp dụng cho câu SQL tìm kiếm.

Với IVFFlat, thay tên setting thành `ivfflat.probes`:

```java
jdbcTemplate.queryForObject(
    "select set_config('ivfflat.probes', ?, true)",
    String.class,
    Integer.toString(probes)
);
```

Chỉ cho phép các giá trị nằm trong miền cấu hình ứng dụng đã kiểm soát. Không nhận tên GUC tùy ý từ client. Nếu dùng `@Transactional`, lệnh `set_config(..., true)` và `vectorStore.similaritySearch(...)` phải chạy trong cùng transaction và cùng transaction manager.

## 10. Cấu hình index type trong Spring AI

Spring Boot auto-configuration cho PGvector có các thuộc tính:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
```

`index-type` chọn `NONE`, `IVFFlat` hoặc `HNSW` cho cấu hình vector store. `distance-type` xác định phép đo, ví dụ cosine distance. Các property này không tương đương với tham số chi tiết `m`, `ef_construction`, `ef_search`, `lists` hoặc `probes`.

Trong danh sách property chuẩn của Spring AI PGvector, không có property Spring Boot portable như `spring.ai.vectorstore.pgvector.hnsw.ef-search` hoặc `...ivfflat.probes`. Không nên tự thêm các key này rồi kỳ vọng auto-configuration sẽ áp dụng chúng.

Khi cần kiểm soát build-time parameters, hãy quản lý DDL bằng migration SQL và để `initialize-schema: false`, tránh để auto-initialization tạo một index mặc định trước khi migration tạo index đã tune. Khi cần điều chỉnh query-time parameters, dùng transaction-local PostgreSQL setting như ví dụ JDBC ở trên.

Ví dụ migration tạo HNSW index tùy chỉnh:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_hnsw_idx
    ON public.vector_store
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 24, ef_construction = 128);
```

`CREATE INDEX CONCURRENTLY` không chạy được bên trong transaction block thông thường. Nếu dùng Flyway, cần cấu hình migration này chạy ngoài transaction theo khả năng của phiên bản Flyway; nếu không, dùng maintenance window và lệnh `CREATE INDEX` phù hợp.

## 11. Iterative scan khi metadata filter làm thiếu kết quả

Một truy vấn ANN có thể tìm được ít hơn `topK` document sau khi metadata filter loại các ứng viên không phù hợp. Trên pgvector từ phiên bản 0.8.0, iterative index scan có thể tiếp tục quét thêm ứng viên cho đến khi đủ kết quả hoặc chạm giới hạn.

Ví dụ với HNSW:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;
SET LOCAL hnsw.iterative_scan = strict_order;
SET LOCAL hnsw.max_scan_tuples = 20000;
SET LOCAL hnsw.scan_mem_multiplier = 2;
-- Chạy truy vấn vector có metadata filter tại đây.
COMMIT;
```

Với IVFFlat:

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;
SET LOCAL ivfflat.iterative_scan = relaxed_order;
SET LOCAL ivfflat.max_probes = 100;
-- Chạy truy vấn vector có metadata filter tại đây.
COMMIT;
```

`strict_order` giữ thứ tự khoảng cách nghiêm ngặt. `relaxed_order` có thể cải thiện recall nhưng cho phép kết quả hơi lệch thứ tự; nếu cần thứ tự cuối cùng nghiêm ngặt, cần sắp xếp lại theo distance ở bước ngoài. Các setting iterative scan và giới hạn liên quan chỉ có trên phiên bản pgvector hỗ trợ; hãy kiểm tra extension version trước khi dùng.

## 12. Đánh giá tham số bằng recall và latency

Không nên chọn tham số chỉ dựa trên một truy vấn thử. Hãy tạo tập query đại diện cho workload thực tế, giữ cố định embedding model, dữ liệu, filter, distance metric và `topK`, rồi thay đổi từng nhóm tham số.

Quy trình đánh giá:

1. Tạo tập ground truth bằng exact search trên dữ liệu thử nghiệm hoặc bảng không có ANN index.
2. Tạo HNSW/IVFFlat index với một cấu hình build-time cụ thể.
3. Chạy cùng tập truy vấn với nhiều giá trị `ef_search` hoặc `probes`.
4. Đo Recall@k so với ground truth, latency p50/p95, CPU, số buffer đọc và số kết quả thực tế.
5. Thay build-time parameters trong một index mới và lặp lại benchmark.
6. So sánh thời gian tạo index, kích thước index, tốc độ ingest và chất lượng truy vấn.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Recall@k | Tỷ lệ láng giềng đúng trong top-k ANN so với exact top-k |
| Latency p50/p95 | Thời gian truy vấn điển hình và ở nhóm request chậm |
| Index build time | Thời gian tạo/rebuild index |
| Index size | Dung lượng index trên disk và ảnh hưởng RAM/cache |
| Insert throughput | Tốc độ ingest khi index đã tồn tại |
| CPU/buffers | Tài nguyên PostgreSQL dùng trong truy vấn |

Ví dụ ma trận thử nghiệm cho HNSW:

| Thử nghiệm | m | ef_construction | ef_search |
|---|---:|---:|---:|
| A | 16 | 64 | 40 |
| B | 16 | 128 | 80 |
| C | 24 | 128 | 80 |
| D | 24 | 200 | 120 |

Với IVFFlat, có thể giữ `lists` cố định cho một nhóm benchmark rồi thay `probes`; sau đó tạo index mới với `lists` khác để đo ảnh hưởng của cấu trúc phân cụm. Không đổi nhiều biến cùng lúc nếu muốn biết tham số nào tạo ra khác biệt.

Để xác nhận PostgreSQL thực sự dùng ANN index, kiểm tra execution plan:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM public.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;
```

Planner có thể chọn sequential scan với bảng nhỏ, thống kê chưa cập nhật hoặc truy vấn không khớp operator class. Hãy kiểm tra index, operator, filter và `ANALYZE` trước khi kết luận rằng tham số ANN không có tác dụng.

## 13. Lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể gặp | Cách xử lý |
|---|---|---|
| Tăng `ef_search` nhưng recall không đổi | Planner không dùng HNSW hoặc setting không ở cùng transaction với truy vấn | Kiểm tra `EXPLAIN`, connection và transaction boundary |
| Đổi `m` nhưng index vẫn hoạt động như cũ | `m` là build-time, index hiện tại chưa được tạo lại | Tạo index mới với tham số mới và xác minh index được sử dụng |
| IVFFlat recall thấp dù tăng `probes` | Index được tạo với `lists` không phù hợp hoặc dữ liệu huấn luyện không đại diện | Đánh giá lại `lists`, tạo lại index sau khi có dữ liệu đại diện |
| Truy vấn sau request trước giữ `ef_search` cao | Dùng `SET` cấp session trên connection pool | Dùng `SET LOCAL` trong transaction |
| Spring AI không nhận property `hnsw.ef_search` | `SearchRequest` không expose GUC pgvector | Dùng `JdbcTemplate`/transaction để gọi `set_config` |
| Index không được planner sử dụng | Operator class không khớp distance operator hoặc planner thấy seq scan rẻ hơn | Kiểm tra DDL, operator và `EXPLAIN (ANALYZE, BUFFERS)` |
| Query có filter trả ít hơn topK | ANN chỉ quét một tập ứng viên trước khi filter loại kết quả | Điều chỉnh search effort hoặc dùng iterative scan trên pgvector hỗ trợ |

## 14. Quy trình chọn và vận hành tham số

1. Chọn distance metric và operator class thống nhất giữa embedding model, DDL và truy vấn.
2. Bắt đầu với exact search để có baseline recall trên tập dữ liệu kiểm thử.
3. Chọn HNSW khi ưu tiên chất lượng/độ trễ truy vấn và chấp nhận chi phí bộ nhớ/build; chọn IVFFlat khi cần build nhanh, footprint thấp và có thể quản lý quá trình phân cụm.
4. Chọn `m`, `ef_construction` hoặc `lists` khi tạo index dựa trên quy mô dữ liệu; ghi chúng vào migration có version.
5. Điều chỉnh `ef_search` hoặc `probes` theo workload, ưu tiên `SET LOCAL` cho request cần cấu hình riêng.
6. Đo Recall@k, p50/p95 latency, build time, index size và insert throughput trên tập query cố định.
7. Dùng `EXPLAIN (ANALYZE, BUFFERS)` để xác nhận query plan và theo dõi sau khi dữ liệu tăng.
8. Khi đổi build-time parameters, tạo index mới và chuyển đổi có kiểm soát; không coi việc đổi GUC query-time là thay đổi cấu trúc index.

Tách rõ tham số tạo index khỏi tham số truy vấn giúp nhóm vận hành điều chỉnh recall và latency mà không phải rebuild index cho mọi thay đổi nhỏ. Trong Spring AI, hãy để migration quản lý cấu trúc HNSW/IVFFlat và dùng transaction-local PostgreSQL settings để điều chỉnh mức tìm kiếm theo từng request khi thực sự cần.

## Tài liệu tham khảo

- [pgvector – HNSW index options and query options](https://github.com/pgvector/pgvector#hnsw)
- [pgvector – IVFFlat index options and query options](https://github.com/pgvector/pgvector#ivfflat)
- [pgvector – Iterative index scans](https://github.com/pgvector/pgvector#iterative-index-scans)
- [Spring AI 2.1.0 – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [PostgreSQL – SET](https://www.postgresql.org/docs/current/sql-set.html)
- [PostgreSQL – set_config](https://www.postgresql.org/docs/current/functions-admin.html)
