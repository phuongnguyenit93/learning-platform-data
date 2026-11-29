# Nguyên lý HNSW và cân bằng bộ nhớ, thời gian tạo chỉ mục, độ bao phủ

Khi số lượng embedding tăng, quét tuần tự toàn bộ vector để tìm nearest neighbors có thể làm truy vấn chậm. PGvector hỗ trợ HNSW (Hierarchical Navigable Small World), một chỉ mục ANN (Approximate Nearest Neighbor) dùng đồ thị nhiều tầng để tìm những vector gần truy vấn mà không cần so sánh với mọi vector trong bảng.

HNSW thường cho trade-off tốc độ và recall tốt hơn IVFFlat, nhưng cần nhiều bộ nhớ hơn và thời gian tạo chỉ mục lâu hơn. Chất lượng và chi phí của nó phụ thuộc vào ba tham số quan trọng: `m`, `ef_construction` và `ef_search`. Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, cần hiểu vai trò của từng tham số, cách PGvector xây dựng và tìm kiếm trên đồ thị, cũng như cách đo recall để lựa chọn cấu hình phù hợp với dữ liệu và tải thực tế.

## 1. Vì sao cần chỉ mục vector?

Một câu truy vấn được `EmbeddingModel` chuyển thành vector. Hệ thống cần tìm những vector đã lưu gần vector truy vấn theo metric như cosine distance, L2 distance hoặc inner product.

Nếu không có chỉ mục ANN, PGvector thực hiện exact nearest-neighbor search: tính khoảng cách với toàn bộ vector phù hợp rồi sắp xếp để lấy top-k. Cách này có recall đầy đủ theo phép đo đã chọn, nhưng chi phí tăng theo số lượng vector và số chiều.

HNSW tạo cấu trúc đồ thị để chỉ thăm một phần các vector trong quá trình tìm kiếm. Nó giảm lượng công việc so với quét toàn bộ, đổi lại có thể bỏ qua một số hàng xóm gần nhất. Vì vậy, kết quả ANN có thể khác kết quả exact search. Đây là đánh đổi giữa tốc độ và recall, không phải lỗi dữ liệu.

| Cách tìm kiếm | Cách hoạt động | Đặc điểm |
|---|---|---|
| Exact search (`index-type: NONE`) | So sánh với toàn bộ vector phù hợp | Recall đầy đủ, thời gian tăng theo kích thước tập dữ liệu |
| HNSW | Đi qua đồ thị nhiều tầng và mở rộng một tập ứng viên giới hạn | Truy vấn nhanh, recall thường tốt, index tốn bộ nhớ và thời gian build |
| IVFFlat | Chia vector thành các list và chỉ tìm trong một số list gần truy vấn | Build nhanh, ít bộ nhớ hơn HNSW, cần huấn luyện từ dữ liệu và điều chỉnh `lists`/`probes` |

HNSW phù hợp khi cần truy vấn độ trễ thấp và chất lượng nearest-neighbor cao trên tập vector lớn. Với dữ liệu nhỏ, exact search có thể đủ nhanh và hữu ích làm baseline để đo recall của HNSW.

## 2. Nguyên lý đồ thị nhiều tầng HNSW

HNSW tổ chức các vector thành một đồ thị phân cấp:

- Tầng thấp nhất chứa toàn bộ điểm dữ liệu và có nhiều kết nối hơn.
- Các tầng phía trên thưa hơn, chứa một tập con điểm được chọn ngẫu nhiên.
- Những kết nối ở tầng cao cho phép di chuyển nhanh qua vùng rộng của không gian vector.
- Những kết nối ở tầng thấp giúp tinh chỉnh đường đi tới các hàng xóm gần truy vấn.

Khi tìm kiếm, thuật toán bắt đầu từ một entry point ở tầng cao nhất. Nó lần lượt đi sang láng giềng có khoảng cách tới truy vấn tốt hơn; khi không còn cải thiện, thuật toán đi xuống tầng tiếp theo và tiếp tục tìm. Ở tầng thấp nhất, nó mở rộng một danh sách ứng viên để chọn ra các kết quả gần nhất.

```mermaid
flowchart TD
    Q[Vector truy vấn] --> L2[Tầng cao: ít node, bước nhảy xa]
    L2 --> L1[Tầng giữa: thu hẹp vùng tìm kiếm]
    L1 --> L0[Tầng 0: nhiều node, tinh chỉnh hàng xóm]
    L0 --> R[Top-k vector gần nhất]
```

Đây là mô hình khái niệm để hiểu quá trình tìm kiếm. Chi tiết cấu trúc nội bộ và cách chọn láng giềng được triển khai trong pgvector; ứng dụng điều khiển chất lượng và chi phí chủ yếu thông qua các tham số HNSW.

## 3. Ba tham số quan trọng

HNSW trong pgvector có ba tham số thường cần điều chỉnh:

| Tham số | Thời điểm áp dụng | Mặc định pgvector | Vai trò chính |
|---|---|---:|---|
| `m` | Khi tạo đồ thị | 16 | Số kết nối tối đa mỗi node ở mỗi tầng |
| `ef_construction` | Khi xây dựng đồ thị | 64 | Độ rộng tập ứng viên dùng để chọn kết nối lúc build |
| `ef_search` | Khi truy vấn | 40 | Độ rộng tập ứng viên được xem xét trong quá trình search |

Các giá trị mặc định là điểm bắt đầu hợp lý. Tăng tham số không phải lúc nào cũng làm hệ thống tốt hơn: index có thể lớn hơn, build lâu hơn, truy vấn tốn thời gian hơn hoặc dùng thêm bộ nhớ. Hãy điều chỉnh từng tham số và đo trên dữ liệu thực tế.

## 4. m: mật độ kết nối của đồ thị

`m` giới hạn số kết nối mà mỗi node có thể giữ ở mỗi tầng. Có thể hình dung `m` như số đường liên kết mà một điểm dữ liệu có thể dùng để đi tới các điểm lân cận.

Khi tăng `m`:

- Đồ thị có nhiều cạnh hơn, tạo thêm đường đi giữa các vùng vector.
- Index thường lớn hơn và cần nhiều bộ nhớ hơn.
- Quá trình tạo index và chèn vector có thể tốn thời gian hơn.
- Recall và tốc độ truy vấn có thể cải thiện vì thuật toán có thêm đường dẫn để khám phá không gian.

Khi giảm `m`, index nhỏ hơn và có thể build nhanh hơn, nhưng đồ thị thưa hơn có thể làm giảm khả năng tìm đúng hàng xóm ở một mức `ef_search` nhất định.

Ví dụ tạo index cosine với `m = 16`:

```sql
CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

Nếu benchmark cho thấy recall chưa đạt mục tiêu dù đã tăng `ef_search`, có thể thử tăng `m` lên 24 hoặc 32, tạo lại index và đo lại. Đây là các giá trị thử nghiệm, không phải cấu hình bắt buộc cho mọi corpus.

## 5. ef_construction: chất lượng đồ thị khi build

`ef_construction` là kích thước danh sách ứng viên động được xem xét khi thêm node và chọn các kết nối cho đồ thị. Giá trị lớn giúp thuật toán có nhiều lựa chọn hơn để tạo các liên kết hữu ích.

Tăng `ef_construction` thường:

- Cải thiện chất lượng đồ thị và recall có thể đạt được khi truy vấn.
- Tăng thời gian tạo index.
- Làm thao tác insert vào index tốn công hơn.
- Có thể làm tăng tài nguyên cần trong giai đoạn xây dựng.

Giá trị mặc định là 64. Nếu recall vẫn thấp sau khi đã thử điều chỉnh `ef_search`, có thể thử `ef_construction` 96, 128 hoặc 200 rồi so sánh. Tăng quá cao có thể kéo dài build đáng kể trong khi lợi ích recall nhỏ dần.

```sql
CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 128);
```

`ef_construction` chỉ ảnh hưởng tới quá trình xây dựng và cập nhật cấu trúc đồ thị; nó không phải tham số đặt số ứng viên cho mỗi truy vấn. Tham số truy vấn là `ef_search`.

## 6. ef_search: recall và latency khi truy vấn

`ef_search` là kích thước tập ứng viên động được dùng khi tìm nearest neighbors. Giá trị mặc định của pgvector là 40.

Tăng `ef_search` khiến thuật toán khám phá nhiều ứng viên hơn:

- Recall thường tăng vì nhiều vùng lân cận được kiểm tra hơn.
- Độ trễ và lượng công việc mỗi truy vấn tăng.
- Bộ nhớ làm việc cho truy vấn có thể tăng.
- Số kết quả đủ điều kiện sau filter có thể tăng, nhưng không bảo đảm nếu giới hạn scan hoặc dữ liệu không phù hợp.

Ví dụ SQL trực tiếp dưới đây dùng bảng minh họa `items` có cột `embedding vector(3)` để vector ngắn dễ đọc. Với bảng `vector_store` của ứng dụng, query vector phải có đủ số chiều mà cột và `EmbeddingModel` yêu cầu (ví dụ 1536):

```sql
CREATE TABLE items (
    id bigserial PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(3)
);
```

Ví dụ đặt `ef_search` là 100 cho phiên làm việc:

```sql
SET hnsw.ef_search = 100;

SELECT id, content
FROM items
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;
```

Với một truy vấn riêng lẻ, nên dùng `SET LOCAL` trong transaction để tránh thay đổi cấu hình cho các request khác dùng cùng connection:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM items
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;

COMMIT;
```

Không nên đặt `ef_search` thật cao cho mọi request nếu chỉ một số luồng yêu cầu recall cao. Có thể dùng giá trị thấp hơn cho tìm kiếm tương tác cần latency thấp và giá trị cao hơn cho tác vụ offline hoặc truy vấn cần độ bao phủ tốt.

## 7. Cân bằng bộ nhớ

HNSW cần bộ nhớ cho cả vector và các cạnh của đồ thị. Dung lượng vector chỉ là một phần của tổng index; số kết nối và cấu trúc đồ thị tạo thêm overhead.

Với kiểu `vector` của pgvector, mỗi vector chiếm xấp xỉ `4 × dimensions + 8` byte cho dữ liệu vector. Ví dụ vector 1536 chiều chiếm khoảng 6.152 byte trước khi tính tuple, metadata và HNSW graph. Với 100.000 vector, riêng phần vector đã vào khoảng 615 MB theo đơn vị thập phân; index HNSW cần thêm bộ nhớ cho các liên kết và cấu trúc nội bộ.

Các cách kiểm soát bộ nhớ:

- Giữ `m` ở mức vừa đủ; chỉ tăng khi benchmark chứng minh recall cần cải thiện.
- Xem xét `halfvec` nếu chấp nhận giảm độ chính xác số học và model/ứng dụng phù hợp; kiểu half-precision có thể giảm kích thước vector và index.
- Theo dõi kích thước index bằng `pg_relation_size`.
- Đảm bảo RAM còn đủ cho PostgreSQL, cache, kết nối và các workload khác.
- Tránh tăng `maintenance_work_mem` tới mức làm cạn bộ nhớ máy khi tạo index.

Kiểm tra dung lượng index:

```sql
SELECT pg_size_pretty(
    pg_relation_size('vector_store_embedding_hnsw')
) AS hnsw_index_size;
```

Kích thước thực tế phụ thuộc số lượng vector, dimensions, `m`, kiểu vector và phiên bản pgvector. Không nên lấy một hệ số cố định để suy ra dung lượng HNSW cho mọi corpus.

## 8. Tối ưu thời gian tạo index

HNSW không có bước training như IVFFlat, nên có thể tạo index ngay cả khi bảng chưa có dữ liệu. Tuy nhiên, với lần nạp corpus lớn ban đầu, việc nạp dữ liệu trước rồi tạo index thường nhanh hơn so với tạo index rỗng rồi duy trì index cho từng insert.

Các yếu tố ảnh hưởng tới build time:

1. Số lượng vector và số chiều.
2. Giá trị `m` và `ef_construction`.
3. `maintenance_work_mem` và lượng RAM thực có.
4. Số parallel maintenance workers được PostgreSQL cho phép và thực sự khởi chạy.
5. Thứ tự nạp dữ liệu và tạo index.

PGvector có thể phát thông báo khi đồ thị không còn vừa trong `maintenance_work_mem`; khi đó build sẽ chậm hơn đáng kể. Có thể tăng bộ nhớ dành cho maintenance trong phiên tạo index nếu máy còn đủ RAM:

```sql
SET maintenance_work_mem = '4GB';
SET max_parallel_maintenance_workers = 4;

CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

Đây chỉ là ví dụ. Chọn `maintenance_work_mem` theo RAM của máy và các workload đồng thời; không sao chép `4GB` lên server có ít bộ nhớ. Tăng số worker cũng không bảo đảm PostgreSQL sẽ dùng hết số worker yêu cầu; hãy quan sát thực tế.

Theo dõi tiến trình tạo index:

```sql
SELECT
    phase,
    round(100.0 * blocks_done / NULLIF(blocks_total, 0), 1) AS percent_done
FROM pg_stat_progress_create_index;
```

Với HNSW, các phase thường thấy là `initializing` và `loading tuples`. Nếu index được tạo trên bảng production đang có ghi, cân nhắc `CREATE INDEX CONCURRENTLY` để giảm chặn ghi; lệnh concurrent có giới hạn riêng và không chạy bên trong transaction block. Hãy kiểm tra cách công cụ migration quản lý transaction trước khi dùng.

## 9. Cấu hình HNSW trong Spring AI PgVectorStore

Spring AI cung cấp property để chọn loại index, distance type và dimensions. Ví dụ:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
        max-document-batch-size: 10000
```

`index-type: HNSW` chọn HNSW thay vì `IVFFlat` hoặc `NONE`. `distance-type` phải khớp operator class của index; `dimensions` phải khớp output của `EmbeddingModel`. Schema initialization mặc định tắt trong các phiên bản Spring AI hiện hành.

Spring AI cấu hình loại index qua property `index-type`; các tham số chuyên biệt của pgvector như `m`, `ef_construction` và `ef_search` là tùy chọn native của extension. Nếu cần tinh chỉnh `m` và `ef_construction`, quản lý DDL bằng migration hoặc SQL riêng và để `initialize-schema: false`, bảo đảm bảng cùng index đã được tạo đúng trước khi ứng dụng chạy. Với `ef_search`, đặt GUC ở cấp session hoặc transaction theo workload.

Ví dụ DDL migration tạo HNSW index với tham số tùy chỉnh:

```sql
CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 24, ef_construction = 128);
```

Không bật schema initialization nếu integration sẽ cố tạo một index mặc định trùng tên với index do migration quản lý. Trước khi triển khai, xác nhận đúng table, column, dimensions và operator class.

## 10. Đặt ef_search riêng cho request trong Spring

Nếu cần thay đổi `ef_search` theo từng truy vấn, có thể đặt `SET LOCAL` trong transaction. Ví dụ dưới đây giả định `JdbcTemplate` và `PgVectorStore` dùng cùng `DataSource` và cùng transaction manager để câu lệnh `SET LOCAL` cùng truy vấn vector chạy trên một transaction/connection:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class KnowledgeSearchService {

    private final JdbcTemplate jdbcTemplate;
    private final VectorStore vectorStore;

    public KnowledgeSearchService(
            JdbcTemplate jdbcTemplate,
            VectorStore vectorStore) {
        this.jdbcTemplate = jdbcTemplate;
        this.vectorStore = vectorStore;
    }

    @Transactional(readOnly = true)
    public List<Document> searchHighRecall(String query) {
        jdbcTemplate.execute("SET LOCAL hnsw.ef_search = 100");

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`SET LOCAL` chỉ có hiệu lực trong transaction hiện tại. Nếu `JdbcTemplate` và `PgVectorStore` dùng hai datasource khác nhau, hoặc truy vấn được thực hiện ngoài transaction đó, tham số sẽ không áp dụng. Không nối giá trị tùy ý từ người dùng vào câu lệnh SQL; dùng các mức cấu hình được server cho phép.

## 11. HNSW kết hợp metadata filter

Trong pgvector, filter của truy vấn ANN có thể được áp dụng sau khi HNSW đã quét một phần đồ thị. Ví dụ nếu điều kiện `tenant_id = 10` chỉ khớp 10% số dòng, `ef_search = 40` có thể chỉ tìm được khoảng bốn dòng thỏa điều kiện trung bình, dù `topK` yêu cầu mười kết quả.

Từ pgvector 0.8.0, iterative index scans có thể tiếp tục quét thêm khi filter khiến số kết quả không đủ:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;
SET LOCAL hnsw.iterative_scan = strict_order;

SELECT id, content
FROM items
WHERE metadata ->> 'tenantId' = 'acme'
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;

COMMIT;
```

`strict_order` giữ thứ tự kết quả theo distance. `relaxed_order` có thể tăng recall nhưng cho phép kết quả hơi lệch thứ tự distance; nếu dùng, có thể sắp xếp lại kết quả cuối theo distance.

Có thể giới hạn lượng quét bổ sung bằng `hnsw.max_scan_tuples` và bộ nhớ scan bằng `hnsw.scan_mem_multiplier`. Nếu filter rất chọn lọc hoặc có nhiều tenant, hãy cân nhắc B-tree index trên metadata, partial HNSW index hoặc partitioning theo tenant. Dùng chung một HNSW index cho nhiều tenant có thể khiến vector của tenant khác ảnh hưởng đến recall và tốc độ của tenant hiện tại.

## 12. Chọn cấu hình theo mục tiêu

Không có một bộ tham số HNSW tối ưu cho mọi dữ liệu. Hãy chọn theo giới hạn vận hành và yêu cầu retrieval:

| Mục tiêu | Hướng điều chỉnh | Đánh đổi cần theo dõi |
|---|---|---|
| Giảm bộ nhớ index | Giữ `m` thấp hơn, cân nhắc `halfvec` | Recall có thể giảm hoặc độ chính xác số học thay đổi |
| Tăng recall mà không rebuild | Tăng `ef_search` | Latency và bộ nhớ query tăng |
| Cải thiện chất lượng đồ thị | Tăng `ef_construction` | Build và insert chậm hơn |
| Tăng khả năng kết nối trong graph | Tăng `m` | Index lớn hơn, build và insert tốn kém hơn |
| Rút ngắn build ban đầu | Nạp dữ liệu trước, đủ `maintenance_work_mem`, parallel workers phù hợp | Cần RAM và thời gian bảo trì trong lúc tạo index |
| Giảm số kết quả thiếu sau filter | Tăng `ef_search`, bật iterative scan, thiết kế filter index/partition | Có thể tăng scan và latency |

Một thứ tự tuning thực tế:

1. Dùng exact search trên tập mẫu để tạo kết quả chuẩn.
2. Tạo HNSW với mặc định `m=16`, `ef_construction=64`.
3. Thử các mức `ef_search` khác nhau và đo recall/latency.
4. Nếu recall vẫn thấp hoặc đường cong recall-latency chưa đạt yêu cầu, thử tăng `ef_construction` hoặc `m`, tạo lại index và đo lại.
5. Đo kích thước index, thời gian build, tốc độ insert và mức sử dụng RAM.
6. Lặp lại benchmark với metadata filter và workload gần production.

Thay đổi một nhóm tham số mỗi lần giúp biết cải thiện đến từ đâu. Lưu lại cấu hình cùng kết quả benchmark để có thể so sánh và quay lại.

## 13. Đo recall so với exact search

Recall của ANN cần được đo bằng cách so sánh kết quả HNSW với exact nearest-neighbor search trên cùng dữ liệu, cùng query vector, cùng metric và cùng filter.

Ví dụ tạo kết quả exact bằng cách tắt index scan trong transaction:

```sql
BEGIN;
SET LOCAL enable_indexscan = off;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;

COMMIT;
```

Sau đó chạy cùng truy vấn với HNSW bình thường và so sánh tập ID:

\[
Recall@k = \frac{|ANN_k \cap Exact_k|}{k}
\]

Ví dụ, nếu exact search trả 10 ID và HNSW tìm được 9 ID trong tập đó, `Recall@10 = 0.9`. Đây là phép đo mức trùng khớp với kết quả exact, không phải đánh giá đầy đủ mức độ liên quan ngữ nghĩa của tài liệu. Nên kết hợp với qrels và các metric đánh giá retrieval như Precision@k, MRR hoặc nDCG.

Đo nhiều query đại diện, bao gồm query ngắn/dài, nhiều chủ đề, các tenant và filter khác nhau. Báo cáo recall trung bình cùng p50/p95 latency thay vì chỉ dùng một truy vấn đẹp.

## 14. Theo dõi và bảo trì HNSW

Sau khi triển khai, theo dõi:

- **Index size:** dung lượng HNSW index và tốc độ tăng theo số lượng chunk.
- **Build time:** thời gian tạo/rebuild và trạng thái tiến trình trong `pg_stat_progress_create_index`.
- **Query latency:** p50, p95, p99 theo `topK`, `ef_search` và filter.
- **Recall:** so sánh với exact search trên tập query chuẩn.
- **Insert/update/delete:** độ trễ ingestion, lượng WAL và thời gian duy trì index.
- **Memory:** RAM của PostgreSQL, cache hit và áp lực bộ nhớ khi truy vấn đồng thời.

Vacuum HNSW có thể mất thời gian. Tài liệu pgvector đề xuất cân nhắc `REINDEX INDEX CONCURRENTLY` trước `VACUUM` khi cần tăng tốc quá trình bảo trì index. Với thay đổi lớn về model, dimensions hoặc cấu hình đồ thị, nên tạo index mới, benchmark và chuyển traffic có kế hoạch thay vì chỉnh trực tiếp trên production mà chưa đo.

## 15. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Index rất lớn | `m` cao, nhiều vector hoặc vector dimensions lớn | Đo index size; thử giảm `m` hoặc dùng half precision nếu phù hợp |
| Tạo index quá lâu | Graph vượt `maintenance_work_mem`, `ef_construction` cao hoặc build từng insert | Bulk load trước, kiểm tra memory và parallel workers |
| Recall thấp | `ef_search` thấp hoặc graph chưa đủ kết nối | Tăng `ef_search`; nếu vẫn thấp, thử `m`/`ef_construction` và rebuild |
| Latency tăng mạnh | `ef_search` quá cao hoặc graph quá lớn | Đo p95; phân loại request và đặt mức ef_search theo workload |
| Filter trả thiếu kết quả | Filter áp dụng sau ANN scan | Tăng ef_search, bật iterative scans hoặc partition/index filter |
| Query không dùng HNSW | Thiếu `ORDER BY` distance operator tăng dần hoặc `LIMIT`, metric/opclass không khớp | Kiểm tra SQL và `EXPLAIN (ANALYZE, BUFFERS)` |
| HNSW build gây áp lực RAM | Đặt `maintenance_work_mem` vượt khả năng máy | Hạ memory, chia lịch build và theo dõi server |

## 16. Kết luận

HNSW là chỉ mục ANN dựa trên đồ thị nhiều tầng. `m` điều khiển độ kết nối và phần lớn trade-off về kích thước graph; `ef_construction` điều khiển độ rộng tìm ứng viên khi build; `ef_search` điều khiển độ rộng tìm kiếm lúc truy vấn. Tăng các giá trị có thể cải thiện recall nhưng cũng làm tăng bộ nhớ, build time hoặc latency. Hãy bắt đầu bằng mặc định, đo recall so với exact search, sau đó điều chỉnh từng tham số theo mục tiêu. Với PGvector và Spring AI, chọn `index-type: HNSW`, quản lý DDL tùy chỉnh khi cần, đặt `ef_search` theo transaction và kiểm tra riêng tác động của metadata filter để cân bằng độ bao phủ với chi phí vận hành.

## Tài liệu tham khảo chính thức

- [Spring AI PGvector VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [pgvector — HNSW Index Options, Query Options and Build Time](https://github.com/pgvector/pgvector#hnsw)
- [pgvector — Filtering and Iterative Index Scans](https://github.com/pgvector/pgvector#iterative-index-scans)
- [pgvector — Monitoring and Recall](https://github.com/pgvector/pgvector#monitoring)
