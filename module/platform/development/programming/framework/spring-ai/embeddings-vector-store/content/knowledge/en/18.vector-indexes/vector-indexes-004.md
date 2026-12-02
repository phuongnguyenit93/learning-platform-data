# Nguyên lý IVFFlat và điều kiện dữ liệu để tạo chỉ mục phù hợp

IVFFlat là một chỉ mục tìm kiếm láng giềng gần đúng (Approximate Nearest Neighbor - ANN) của pgvector. Nó chia các vector hiện có thành nhiều cụm (*lists*) bằng thuật toán k-means. Khi truy vấn, PostgreSQL xác định những cụm gần vector hỏi nhất rồi chỉ quét một phần các cụm đó thay vì so sánh với toàn bộ vector trong bảng.

IVFFlat có thời gian tạo chỉ mục nhanh và thường dùng ít bộ nhớ hơn HNSW, nhưng chất lượng truy xuất phụ thuộc nhiều vào dữ liệu dùng để huấn luyện các cụm, số lượng `lists` và số cụm được dò ở mỗi truy vấn (`probes`). Vì vậy, điều kiện dữ liệu và thời điểm tạo chỉ mục có ảnh hưởng trực tiếp đến recall. Tạo IVFFlat quá sớm trên bảng rỗng hoặc chỉ có vài vector thường dẫn đến các cụm kém đại diện và kết quả tìm kiếm thiếu ổn định.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, bài học này giúp bạn hiểu cấu trúc IVFFlat, chuẩn bị corpus đủ đại diện, chọn `lists`/`probes` làm điểm bắt đầu, tạo chỉ mục theo metric đúng và đánh giá nó bằng exact search cùng `EXPLAIN`.

## 1. IVFFlat giải quyết vấn đề gì?

Nếu không có chỉ mục ANN, pgvector mặc định thực hiện exact nearest neighbor search. PostgreSQL tính khoảng cách từ query vector đến các vector trong tập dữ liệu phù hợp, sắp xếp và trả về Top K. Cách này có recall đầy đủ theo metric, nhưng chi phí tăng khi số lượng vector lớn.

IVFFlat giảm lượng vector phải xét. Thay vì quét toàn bộ bảng, nó chia vector thành các nhóm và chỉ tìm trong một số nhóm gần query vector. Đây là cách đánh đổi một phần recall để giảm công việc truy vấn.

| Đặc điểm | Exact search | IVFFlat |
|---|---|---|
| Phạm vi so sánh | Toàn bộ vector thỏa điều kiện truy vấn. | Các list được chọn ở bước probe. |
| Recall | Đầy đủ theo metric và tập dữ liệu truy vấn. | Có thể bỏ sót láng giềng thật. |
| Chi phí query | Tăng theo số vector cần tính khoảng cách. | Có thể thấp hơn khi chỉ quét một phần dữ liệu. |
| Cần dữ liệu huấn luyện | Không. | Có; k-means cần vector hiện có để tạo list/centroid. |
| Tham số chính | Parallelism, filter, query plan. | `lists` lúc tạo index và `probes` lúc query. |
| Khi phù hợp | Corpus nhỏ, filter chọn lọc mạnh, cần ground truth. | Corpus lớn, chấp nhận ANN và đã đo được trade-off recall/latency. |

IVFFlat không tự động tốt hơn exact search. Với bảng nhỏ hoặc filter chỉ chọn một tập con rất nhỏ, exact search có thể nhanh hơn và cho kết quả đầy đủ. Hãy đo trước khi thêm ANN index.

## 2. IVFFlat hoạt động như thế nào?

IVFFlat là viết tắt của *Inverted File with Flat vectors*. Quá trình tạo index dùng k-means để tìm các tâm cụm (centroid). Mỗi vector được gán vào list có centroid gần nhất. Khi truy vấn, pgvector tìm các centroid gần query vector rồi dò vector nằm trong những list được chọn.

```mermaid
flowchart TD
    A["Corpus vector đã nạp"] --> B["K-means clustering"]
    B --> C["Tạo các centroid"]
    C --> D["Gán từng vector vào list gần nhất"]
    D --> E["IVFFlat index"]
    Q["Query embedding"] --> R["Tìm centroid gần query"]
    E --> R
    R --> P["Chọn số list theo probes"]
    P --> S["Quét vector trong các list đã chọn"]
    S --> T["Tính distance và lấy Top K"]
```

Ví dụ, nếu `lists = 100`, index có 100 nhóm vector. Khi `ivfflat.probes = 5`, một truy vấn sẽ tìm trong 5 list gần query nhất. Nếu các vector liên quan nằm trong những list khác, chúng không được xét và có thể bị bỏ sót.

IVFFlat vẫn lưu vector đầy đủ trong các list; chữ “Flat” nhấn mạnh việc tìm kiếm bên trong các list được chọn vẫn tính khoảng cách trên các vector đó, không thay thế chúng bằng centroid. Chất lượng phụ thuộc vào việc phân cụm có gom những vector gần nhau vào các list phù hợp hay không.

## 3. Vì sao phải có dữ liệu trước khi tạo IVFFlat?

K-means cần quan sát phân bố vector để xác định centroid. Nếu tạo index khi bảng chưa có dữ liệu, hoặc chỉ có một mẫu nhỏ không đại diện, các centroid không mô tả được corpus thực tế. Khi dữ liệu lớn được nạp sau đó, vector mới được gán vào các centroid đã có; index không tự huấn luyện lại toàn bộ cụm sau mỗi lần insert.

pgvector khuyến nghị tạo IVFFlat sau khi bảng đã có dữ liệu. Nếu tạo index với quá ít dữ liệu so với số list, index có thể có recall thấp hoặc planner không chọn nó. Khi gặp tình trạng này, cần nạp thêm dữ liệu rồi tạo lại index với số list phù hợp.

### 3.1. Điều kiện dữ liệu nên chuẩn bị

Trước khi tạo index, kiểm tra các điều kiện sau:

- **Có corpus ban đầu đủ lớn:** số vector hiện có phải đủ để tạo các cụm có ý nghĩa. Không tạo nhiều list hơn mức dữ liệu có thể hỗ trợ.
- **Dữ liệu đại diện:** vector dùng để tạo index cần phản ánh chủ đề, ngôn ngữ, loại tài liệu, tenant và phân bố nội dung của workload sẽ truy vấn.
- **Cùng embedding space:** vector phải được tạo từ model/version và preprocessing tương thích; không trộn vector từ các model khác nhau chỉ vì cùng dimension.
- **Dimension nhất quán:** tất cả vector trong cột phải có số chiều khớp kiểu `vector(n)` và embedding model.
- **Metric đã xác định:** operator class khi tạo index phải khớp với toán tử distance mà truy vấn sử dụng.
- **Không có vector không hợp lệ:** xử lý `NULL`, dữ liệu hỏng và vector không hữu hạn trước khi lập chỉ mục.
- **Lưu ý cosine với vector zero:** pgvector không lập chỉ mục vector zero cho cosine distance; các dòng này không thể xuất hiện trong kết quả ANN theo cosine.
- **Có metadata cần thiết:** nếu query dùng filter theo tenant/category/status, hãy giữ metadata đầy đủ để đánh giá recall trên các tập con thực tế.

### 3.2. Corpus nhỏ không phải lúc nào cũng cần IVFFlat

Nếu chỉ có vài trăm hoặc vài nghìn chunk, exact search có thể đủ nhanh. IVFFlat tạo thêm chi phí quản lý và có nguy cơ phân cụm kém nếu dữ liệu quá ít so với `lists`.

Hãy giữ exact search làm baseline. Chỉ chuyển sang IVFFlat khi đo được rằng thời gian exact search không đáp ứng yêu cầu và workload đủ lớn để ANN mang lại lợi ích. Không cần tạo index chỉ vì ứng dụng đã dùng vector database.

## 4. Kiểm tra chất lượng vector trước khi tạo index

Một corpus có thể nhiều dòng nhưng vẫn không phù hợp để huấn luyện IVFFlat nếu vector rỗng, lỗi hoặc phân bố quá lệch.

Ví dụ bảng kiểm tra dữ liệu với cột vector:

```sql
-- Tổng số dòng và số embedding có giá trị
SELECT
    COUNT(*) AS total_rows,
    COUNT(embedding) AS non_null_embeddings
FROM vector_store;

-- Kiểm tra các dòng chưa có embedding
SELECT COUNT(*) AS missing_embeddings
FROM vector_store
WHERE embedding IS NULL;

-- Đếm vector zero (ví dụ cosine; thay 1536 bằng dimension thực tế)
SELECT COUNT(*) AS zero_vectors
FROM vector_store
WHERE embedding = array_fill(0::real, ARRAY[1536])::vector;
```

Biểu thức kiểm tra vector zero trên chỉ là ví dụ cho kiểu `vector` và dimension cụ thể; hãy kiểm tra kiểu dữ liệu, cast và dimension thực tế của schema. Nếu dùng `halfvec` hoặc biểu diễn khác, điều chỉnh phép kiểm tra tương ứng.

Ngoài SQL, nên lấy mẫu vector và xác minh:

1. Dimension trả về từ `EmbeddingModel`.
2. Model/version và cấu hình tạo embedding.
3. Tỷ lệ bản ghi thiếu nội dung hoặc embedding.
4. Các giá trị không hữu hạn nếu pipeline cho phép ghi vector trực tiếp.
5. Phân bố theo tenant, category, ngôn ngữ và nguồn tài liệu.

Không cần ép vector zero hoặc dữ liệu lỗi thành vector giả để đủ số lượng. Sửa pipeline nguồn hoặc loại các dòng không hợp lệ khỏi corpus tìm kiếm.

## 5. Chọn số lượng lists

`lists` là số cụm mà IVFFlat tạo trong quá trình k-means. Nhiều list hơn làm mỗi list nhỏ hơn, nhưng query phải chọn đủ list để có recall tốt. Số list quá lớn khi corpus còn ít làm mỗi cụm có quá ít vector và centroid kém ổn định.

pgvector đưa ra heuristic khởi đầu:

- Với tối đa 1 triệu dòng: `lists` xấp xỉ `rows / 1000`.
- Với hơn 1 triệu dòng: `lists` xấp xỉ `sqrt(rows)`.

Đây là điểm bắt đầu để benchmark, không phải công thức tối ưu cho mọi phân bố vector.

| Số vector hiện có | Heuristic `lists` ban đầu |
|---:|---:|
| 10.000 | 10 |
| 50.000 | 50 |
| 100.000 | 100 |
| 500.000 | 500 |
| 1.000.000 | 1.000 |
| 4.000.000 | 2.000 |
| 10.000.000 | khoảng 3.162 |

Ví dụ tạo index với 100 lists:

```sql
CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

Hãy chọn `lists` dựa trên số vector có embedding hợp lệ, không chỉ dựa trên tổng số row nếu nhiều row chưa có vector hoặc vector bị loại khỏi index. Khi corpus tăng mạnh, đo lại recall và phân bố vector trong các list; cân nhắc rebuild index khi số lượng hoặc phân bố đã khác đáng kể so với thời điểm tạo.

## 6. Chọn operator class theo metric

Operator class của IVFFlat phải khớp với distance operator trong truy vấn.

| Metric | Toán tử query pgvector | Operator class IVFFlat |
|---|---|---|
| L2 / Euclidean | `<->` | `vector_l2_ops` |
| Inner product | `<#>` | `vector_ip_ops` |
| Cosine distance | `<=>` | `vector_cosine_ops` |
| L1 / Manhattan | `<+>` | `vector_l1_ops` |

Ví dụ cho cosine:

```sql
CREATE INDEX vector_store_embedding_ivfflat_cos_idx
ON vector_store
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

SELECT id, content
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

Vector ví dụ có ba chiều chỉ để minh họa. Trong hệ thống thật, thay bằng vector có đúng dimension của cột. Câu truy vấn cần giữ dạng `ORDER BY embedding <distance operator> query_vector ASC LIMIT K` để planner nhận diện đường truy vấn nearest-neighbor phù hợp.

Nếu cần hỗ trợ nhiều metric, thường phải tạo index riêng cho từng operator class mà workload sử dụng. Không dùng index cosine rồi kỳ vọng nó phục vụ truy vấn L2 hoặc inner product như nhau.

## 7. Chọn số probes khi truy vấn

`ivfflat.probes` là số list gần query nhất được tìm kiếm. Mặc định là `1`. Tăng probes làm truy vấn xét nhiều list hơn, thường cải thiện recall nhưng tăng latency và số vector phải tính khoảng cách.

Một điểm bắt đầu theo tài liệu pgvector là:

\[
probes \approx \sqrt{lists}
\]

Ví dụ, nếu `lists = 100`, có thể bắt đầu thử `probes = 10`:

```sql
BEGIN;

SET LOCAL ivfflat.probes = 10;

SELECT id, content
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

COMMIT;
```

`SET LOCAL` giới hạn thay đổi trong transaction hiện tại, phù hợp khi connection được quản lý bởi pool. Nếu dùng `SET` ở cấp session, giá trị có thể còn hiệu lực khi connection được tái sử dụng và ảnh hưởng request khác.

### 7.1. Trade-off giữa recall và latency

| probes | Hành vi | Hệ quả thường gặp |
|---|---|---|
| 1 | Chỉ dò một list gần nhất. | Nhanh nhưng có thể bỏ sót nhiều láng giềng. |
| `sqrt(lists)` | Dò một phần cụm. | Điểm khởi đầu cân bằng để benchmark. |
| Giá trị cao hơn | Dò thêm list. | Recall thường tăng, latency và công việc tăng. |
| Bằng `lists` | Dò tất cả list. | Tương đương tìm kiếm exact theo mục tiêu; planner sẽ không dùng IVFFlat index. |

Khi `probes` bằng số `lists`, PostgreSQL không dùng IVFFlat index vì đã yêu cầu tìm trên tất cả các list. Điều này hữu ích làm mốc kiểm chứng nhưng không còn lợi ích ANN.

## 8. Tạo index sau bulk load và quy trình nạp dữ liệu

Với dữ liệu ban đầu, nên nạp corpus trước rồi mới tạo IVFFlat. Quy trình tổng quát:

1. Tạo extension và bảng có vector dimension đúng.
2. Ingest tài liệu, tạo chunk và embedding.
3. Nạp lượng dữ liệu ban đầu đủ đại diện.
4. Kiểm tra số row có embedding hợp lệ, phân bố metadata và vector zero.
5. Chọn `lists` khởi đầu và operator class phù hợp.
6. Tạo IVFFlat index.
7. Chạy `ANALYZE` để PostgreSQL cập nhật thống kê.
8. Benchmark query và điều chỉnh `probes`.

Ví dụ DDL:

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS vector_store (
    id uuid PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

-- Ingest dữ liệu ban đầu trước khi tạo IVFFlat.

CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

ANALYZE vector_store;
```

`1536` và `lists=100` là ví dụ. Dùng dimension của model và số lượng vector thực tế để chọn cấu hình. Trong môi trường đang có traffic ghi, cân nhắc `CREATE INDEX CONCURRENTLY` để giảm thời gian chặn thao tác ghi; lệnh này không được chạy bên trong transaction block. Cần xem hướng dẫn migration tool vì một số migration runner mặc định bao mỗi migration trong transaction.

## 9. Tránh tạo IVFFlat trên bảng rỗng bằng auto-initialization

Spring AI `PgVectorStore` hỗ trợ cấu hình `index-type: IVFFlat`. Tuy nhiên, schema initialization có thể tạo bảng và index khi ứng dụng khởi động. Nếu index được tạo khi bảng còn rỗng, bước k-means không có corpus đại diện để huấn luyện.

Trong Spring AI 2.1, schema initialization là opt-in và mặc định `false`. Với quy trình cần nạp dữ liệu trước, có thể:

1. Tạo extension và bảng qua migration.
2. Cấu hình store không tự khởi tạo schema.
3. Ingest dữ liệu ban đầu bằng `VectorStore.add`.
4. Tạo IVFFlat bằng migration/SQL sau khi dữ liệu sẵn sàng.
5. Chạy `ANALYZE` và benchmark.

Ví dụ cấu hình kết nối:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: IVFFlat
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
```

Khi `initialize-schema: false`, ứng dụng cần bảo đảm bảng và extension đã tồn tại. Property `index-type` mô tả loại index cho cấu hình store/schema; việc tạo index thực tế trong quy trình này được thực hiện bởi DDL sau bulk load. Sau khi tạo index trong database, PostgreSQL planner có thể sử dụng index đó cho truy vấn tương thích.

Nếu chọn `initialize-schema: true` để Spring AI tạo index, cần bảo đảm bảng đã có dữ liệu trước thời điểm tạo index; nếu không kiểm soát được thứ tự đó, hãy dùng migration thủ công và tạo lại IVFFlat sau khi nạp dữ liệu. Tránh bật `remove-existing-vector-store-table` trên dữ liệu cần giữ.

## 10. Thay đổi dữ liệu sau khi index được tạo

Sau khi tạo IVFFlat, các vector mới được gán vào các list đã có. Centroid được hình thành ở thời điểm tạo/rebuild index; chúng không tự được huấn luyện lại đầy đủ theo mọi đợt dữ liệu mới.

Điều này dẫn đến một số tình huống:

- Corpus tăng dần nhưng vẫn giữ cùng phân bố: index có thể tiếp tục hoạt động tốt, cần đo định kỳ.
- Nguồn dữ liệu mới có chủ đề/ngôn ngữ khác đáng kể: centroid cũ có thể không còn đại diện.
- Model embedding thay đổi: vector mới có thể thuộc embedding space khác; cần tạo lại vector đồng nhất và rebuild index.
- Chunking thay đổi mạnh: phân bố và số lượng vector thay đổi; cần đánh giá lại `lists` và recall.
- Xóa hoặc cập nhật nhiều bản ghi: phân bố dữ liệu và số vector hợp lệ có thể thay đổi; cần đo và cân nhắc reindex.

Khi cần huấn luyện lại cụm theo corpus mới, có thể rebuild index:

```sql
REINDEX INDEX vector_store_embedding_ivfflat_idx;
ANALYZE vector_store;
```

`REINDEX` xây dựng lại index từ các vector hiện có trong bảng. Hãy kiểm tra khóa/mức chặn và phương án triển khai trên môi trường thực tế; với yêu cầu giảm ảnh hưởng đến traffic, đánh giá `REINDEX INDEX CONCURRENTLY` theo phiên bản PostgreSQL đang dùng.

## 11. Kết hợp IVFFlat với metadata filter

Query có thể vừa tìm theo vector vừa lọc metadata:

```sql
SELECT id, content
FROM vector_store
WHERE metadata::jsonb ->> 'tenantId' = 'tenant-a'
  AND metadata::jsonb ->> 'status' = 'PUBLISHED'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

Với approximate index, filter được áp dụng sau khi index scan tạo ứng viên. Nếu filter chọn lọc mạnh, một phần lớn vector được dò có thể bị loại và số kết quả cuối cùng ít hơn Top K. Từ pgvector 0.8.0, iterative index scans có thể tiếp tục dò thêm list cho đến khi đủ kết quả hoặc đạt giới hạn `ivfflat.max_probes`.

Ví dụ:

```sql
BEGIN;

SET LOCAL ivfflat.probes = 10;
SET LOCAL ivfflat.iterative_scan = strict_order;
SET LOCAL ivfflat.max_probes = 100;

SELECT id, content
FROM vector_store
WHERE metadata::jsonb ->> 'tenantId' = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Iterative scan chỉ có từ pgvector 0.8.0 trở lên. Nếu phiên bản thấp hơn, cần điều chỉnh probes, metadata index, phân vùng hoặc chiến lược truy vấn khác. Metadata filter cũng không thay thế authorization của ứng dụng; tenant phải được lấy từ danh tính đã xác thực và quyền cần được kiểm tra trên nguồn chuẩn.

## 12. Theo dõi quá trình tạo IVFFlat

PostgreSQL cung cấp `pg_stat_progress_create_index` để quan sát tiến độ `CREATE INDEX`. Với IVFFlat, các phase chính là:

1. `initializing`
2. `performing k-means`
3. `assigning tuples`
4. `loading tuples`

Truy vấn tiến độ:

```sql
SELECT
    phase,
    round(100.0 * tuples_done / NULLIF(tuples_total, 0), 1) AS percent_done
FROM pg_stat_progress_create_index;
```

Phần trăm chỉ được điền trong phase `loading tuples`; trong các phase khác, `percent_done` có thể là `NULL`. Không diễn giải `NULL` là index bị treo. Theo dõi thêm log PostgreSQL, thời gian phase và tài nguyên CPU/I/O.

## 13. Đánh giá IVFFlat bằng exact search làm ground truth

Vì IVFFlat là ANN, cần so sánh kết quả với exact search trên cùng corpus và cùng query để đo recall. pgvector cho phép tắt index scan trong transaction thử nghiệm:

```sql
BEGIN;

SET LOCAL enable_indexscan = off;

SELECT id
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Chạy lại cùng query với index scan bật và `ivfflat.probes` đã chọn. So sánh tập ID Top K:

\[
Recall@K = \frac{|ANN\_TopK \cap Exact\_TopK|}{K}
\]

Ví dụ, nếu exact search trả 10 ID và IVFFlat tìm được 8 ID trùng, Recall@10 là 0,8. Đây là phép đo trên query/corpus cụ thể; cần nhiều query có nhãn và các nhóm tenant/category khác nhau để đánh giá đáng tin cậy.

Ghi lại ít nhất:

- Recall@K hoặc nDCG@K trên tập query đại diện.
- Latency p50/p95/p99.
- Số kết quả thực trả về sau filter.
- `lists`, `probes`, dimension và metric.
- Thời gian tạo index và dung lượng index.
- CPU, I/O và tài nguyên database trong truy vấn.

## 14. Dùng EXPLAIN để xác nhận index được sử dụng

Sau khi tạo index, kiểm tra query plan:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

Khi planner dùng IVFFlat, plan thường có `Index Scan` trên tên index IVFFlat và `Order By` theo distance operator tương ứng. Nếu thấy `Seq Scan` và `Sort`, planner có thể đánh giá exact scan rẻ hơn, bảng còn nhỏ, query không khớp operator class hoặc index không đủ điều kiện sử dụng.

Không ép planner dùng index trước khi hiểu nguyên nhân. Với corpus nhỏ, sequential scan có thể thực sự nhanh hơn. Sau bulk load hoặc thay đổi dữ liệu lớn, chạy `ANALYZE vector_store` để cập nhật thống kê.

## 15. Khi nào nên chọn IVFFlat?

IVFFlat phù hợp khi:

- Corpus đã có lượng vector đủ lớn và tương đối ổn định để tạo cụm.
- Có quy trình bulk load hoặc lịch tái lập chỉ mục rõ ràng.
- Muốn thời gian tạo index và bộ nhớ thấp hơn HNSW trong workload phù hợp.
- Chấp nhận điều chỉnh `lists` và `probes` để cân bằng recall/latency.
- Có bộ truy vấn đánh giá để theo dõi chất lượng ANN.

HNSW có thể phù hợp hơn khi cần speed-recall trade-off tốt hơn và chấp nhận chi phí build/bộ nhớ cao hơn; HNSW không cần bước huấn luyện centroid nên có thể tạo trước khi nạp dữ liệu. Exact search phù hợp với corpus nhỏ, filter chọn lọc hoặc khi cần kết quả chuẩn để đối chiếu.

Không chọn IVFFlat chỉ dựa trên số lượng row. Tính chất phân bố vector, số tenant, filter, tỷ lệ cập nhật, kích thước dimension, tài nguyên máy và SLO truy vấn đều ảnh hưởng quyết định.

## 16. Các lỗi thường gặp

- **Tạo IVFFlat khi bảng rỗng:** k-means không có corpus đại diện. Nạp dữ liệu trước hoặc tạo lại index sau bulk load.
- **Tạo quá nhiều lists so với số vector:** mỗi cụm có quá ít điểm và recall kém. Dùng heuristic làm điểm đầu rồi benchmark.
- **Dùng tổng row thay cho số vector hợp lệ:** `NULL` và vector zero với cosine không được index. Đếm vector thực sự được lập chỉ mục.
- **Corpus huấn luyện không đại diện:** dữ liệu mới có phân bố khác centroid ban đầu. Rebuild index khi corpus thay đổi đáng kể.
- **Nhầm lists với probes:** `lists` là số cụm lúc tạo index; `probes` là số cụm dò lúc query. Điều chỉnh hai tham số riêng.
- **Để probes mặc định quá thấp:** query chỉ dò ít cụm và bỏ sót kết quả. Benchmark tăng probes theo mục tiêu recall.
- **Đặt probes bằng lists rồi chờ ANN tăng tốc:** planner không dùng IVFFlat khi dò tất cả lists. Dùng giá trị nhỏ hơn nếu mục tiêu là ANN.
- **Dùng sai operator class:** metric trong index không khớp toán tử query. Đối chiếu distance operator với opclass.
- **Dùng auto-initialization tạo index trước khi ingest:** schema được tạo trên bảng rỗng. Quản lý DDL theo thứ tự ingest rồi index.
- **Không chạy ANALYZE:** planner có thể ước lượng sai sau bulk load. Cập nhật statistics.
- **Không kiểm tra recall:** latency giảm nhưng chất lượng có thể giảm mạnh. So sánh với exact ground truth.
- **Quên filter làm thiếu Top K:** ANN tạo ứng viên trước rồi filter loại bớt. Dùng iterative scan từ pgvector 0.8.0 hoặc điều chỉnh probes/partition.
- **Benchmark bằng một query:** không phản ánh các nhóm dữ liệu và filter khác nhau. Dùng bộ query đại diện.

## 17. Checklist trước và sau khi tạo index

- [ ] Đã xác định model embedding, version, dimension và metric.
- [ ] Đã nạp lượng vector ban đầu đủ đại diện trước khi tạo IVFFlat.
- [ ] Đã kiểm tra số vector `NOT NULL`, vector zero (đặc biệt với cosine) và dữ liệu lỗi.
- [ ] Đã xác nhận vector trong cùng embedding space.
- [ ] Đã chọn operator class đúng với distance operator của query.
- [ ] Đã chọn `lists` bằng heuristic khởi đầu và có kế hoạch benchmark.
- [ ] Đã tạo index sau bulk load, không huấn luyện trên bảng rỗng.
- [ ] Đã chạy `ANALYZE` sau khi tạo index/nạp dữ liệu lớn.
- [ ] Đã chọn `probes` theo recall và latency, không giữ mặc định mà không đo.
- [ ] Đã dùng `SET LOCAL` trong transaction khi thay đổi probes theo request.
- [ ] Đã kiểm tra ảnh hưởng của metadata filter và iterative scans nếu dùng pgvector 0.8.0+.
- [ ] Đã xác minh query plan bằng `EXPLAIN (ANALYZE, BUFFERS)`.
- [ ] Đã so sánh ANN với exact search trên bộ query đại diện.
- [ ] Đã có kế hoạch rebuild khi model, chunking hoặc phân bố corpus thay đổi đáng kể.

IVFFlat hoạt động tốt khi các centroid được học từ một corpus đủ lớn và đại diện cho dữ liệu sẽ truy vấn. Hãy chuẩn bị vector hợp lệ, tạo index sau khi nạp dữ liệu, chọn `lists` và `probes` bằng benchmark, rồi so sánh với exact search. Thứ tự này giúp bạn kiểm soát được recall và latency thay vì chỉ tạo được một index về mặt kỹ thuật.

## Tài liệu tham khảo

- [pgvector README: IVFFlat indexing, lists and probes](https://github.com/pgvector/pgvector#ivfflat)
- [pgvector README: Indexing progress and performance](https://github.com/pgvector/pgvector#ivfflat)
- [Spring AI Reference: PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI API: PgVectorStore.PgIndexType](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/pgvector/PgVectorStore.PgIndexType.html)
