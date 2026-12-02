# Truy vấn kết hợp vector với metadata và kiểm tra kế hoạch thực thi

Trong ứng dụng tìm kiếm ngữ nghĩa, câu truy vấn thường cần thỏa mãn đồng thời hai nhóm điều kiện: vector phải gần với câu hỏi và bản ghi phải thuộc đúng phạm vi metadata như tenant, trạng thái, loại tài liệu hoặc thời gian hiệu lực. Với PGvector, PostgreSQL xử lý các điều kiện `WHERE`, phép đo khoảng cách vector, `ORDER BY` và `LIMIT` trong cùng một câu SQL. Kế hoạch thực thi quyết định database lọc metadata trước, quét chỉ mục vector rồi lọc ứng viên, hay quét tập dữ liệu phù hợp và tính khoảng cách chính xác.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, hiểu cách kết hợp hai loại điều kiện giúp bạn tránh tình trạng truy vấn trả thiếu kết quả, dùng sai chỉ mục hoặc có latency cao khi metadata filter chọn lọc mạnh. Spring AI cung cấp `SearchRequest` và metadata filter portable; PGvector chuyển các điều kiện đó thành truy vấn PostgreSQL. Khi cần tối ưu, phải xem kế hoạch thực thi trên schema, dữ liệu, phiên bản PostgreSQL và pgvector thực tế.

## 1. Một truy vấn vector có metadata filter gồm những gì?

Giả sử kho dữ liệu có các chunk tài liệu. Mỗi chunk lưu nội dung, embedding và metadata như `tenantId`, `status`, `category`, `sourceId` hoặc `updatedAt`.

Một truy vấn thường có bốn phần:

1. **Vector query:** embedding của câu hỏi.
2. **Metadata filter:** điều kiện xác định tập dữ liệu người dùng được phép hoặc muốn tìm.
3. **Distance ordering:** sắp xếp theo khoảng cách vector tăng dần.
4. **Top K:** giới hạn số chunk gần nhất cần trả về.

Ví dụ SQL minh họa với cosine distance:

```sql
SELECT
    id,
    content,
    metadata,
    embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM vector_store
WHERE metadata::jsonb @> '{"tenantId":"tenant-a", "status":"PUBLISHED"}'::jsonb
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

Vector trong ví dụ chỉ có ba chiều để minh họa cú pháp. Trong ứng dụng, vector phải có số chiều đúng với cột embedding và model đang sử dụng. Điều kiện `metadata::jsonb @>` là ví dụ SQL native để tìm các metadata có các cặp key/value tương ứng; câu SQL được Spring AI sinh ra từ `Filter.Expression` có thể dùng biểu thức JSON path và tham số bind khác.

Điểm quan trọng là `WHERE` và `ORDER BY` cùng tham gia vào một truy vấn. PostgreSQL planner chọn cách kết hợp các chỉ mục và phép tính dựa trên thống kê, độ chọn lọc của filter, số lượng bản ghi, chi phí đọc dữ liệu và cấu hình runtime.

## 2. Phân biệt exact search và approximate search khi có filter

PGvector hỗ trợ tìm kiếm láng giềng gần nhất chính xác và gần đúng.

| Cách tìm kiếm | Cách thực hiện | Kết quả | Khi phù hợp |
|---|---|---|---|
| Exact nearest neighbor | Lọc các bản ghi thỏa `WHERE`, tính khoảng cách với các vector trong tập đó, sắp xếp và lấy Top K. | Đúng Top K trong tập bản ghi thỏa filter theo metric đã chọn. | Tập dữ liệu nhỏ hoặc filter chọn được rất ít bản ghi; khi cần ground truth. |
| Approximate nearest neighbor (ANN) | Dùng HNSW hoặc IVFFlat để lấy một tập ứng viên gần, sau đó áp dụng điều kiện filter và giới hạn kết quả. | Nhanh hơn trên tập lớn nhưng có thể bỏ sót láng giềng thật hoặc trả ít hơn Top K. | Corpus lớn, cần cân bằng latency và recall. |

Exact search có thể dùng sequential scan hoặc một chỉ mục metadata để tìm tập con rồi sort theo khoảng cách. Việc không dùng HNSW không nhất thiết là lỗi: nếu filter chỉ còn vài trăm dòng, tính khoảng cách chính xác trên tập nhỏ có thể nhanh hơn việc đi qua ANN index.

Với ANN, cần nhớ một khác biệt quan trọng: trong pgvector, điều kiện filter được áp dụng sau khi chỉ mục approximate đã quét và tạo ứng viên. Vì thế, index có thể tìm được nhiều vector gần câu hỏi nhưng phần lớn bị loại bởi `tenantId` hoặc `status`; số kết quả cuối cùng có thể nhỏ hơn `LIMIT`. Đây là nguyên nhân thường gặp khi truy vấn không trả đủ Top K dù bảng có nhiều bản ghi phù hợp.

## 3. Chọn metric và vector index tương ứng

Toán tử khoảng cách trong câu SQL phải tương thích với operator class của vector index.

| Toán tử | Đại lượng | Operator class HNSW thường dùng |
|---|---|---|
| `<->` | Euclidean/L2 distance | `vector_l2_ops` |
| `<=>` | Cosine distance | `vector_cosine_ops` |
| `<#>` | Negative inner product | `vector_ip_ops` |
| `<+>` | L1/Manhattan distance | `vector_l1_ops` |

Ví dụ tạo HNSW cho cosine distance:

```sql
CREATE INDEX IF NOT EXISTS vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops);
```

Nếu truy vấn dùng cosine distance, câu SQL nên giữ dạng toán tử trực tiếp trong `ORDER BY`:

```sql
SELECT id, content
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

Không nên viết lại thành `ORDER BY 1 - (embedding <=> query_vector) DESC` khi mục tiêu là dùng ANN index. Biểu thức đã thay đổi khỏi dạng distance operator tăng dần mà pgvector nhận diện để lập kế hoạch index scan. Có thể tính cosine similarity ở phần `SELECT` để hiển thị, nhưng giữ `ORDER BY embedding <=> query_vector ASC LIMIT K` cho đường tìm kiếm.

Metric, embedding model, số chiều và cách chuẩn hóa vector phải thống nhất giữa lúc indexing và query. Một index có operator class sai metric có thể không được dùng cho truy vấn mong muốn.

## 4. Metadata filter trong Spring AI

Spring AI cho phép truyền filter dạng chuỗi SQL-like hoặc tạo filter bằng `FilterExpressionBuilder`. Với `PgVectorStore`, các biểu thức filter portable được chuyển thành PostgreSQL JSON path expressions để lọc metadata.

Ví dụ dùng Filter DSL:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> searchTenantDocuments(
        VectorStore vectorStore,
        String question,
        String authenticatedTenantId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    var filter = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.eq("status", "PUBLISHED"),
        b.eq("category", "engineering")
    ).build();

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .similarityThreshold(0.70)
        .filterExpression(filter)
        .build();

    return vectorStore.similaritySearch(request);
}
```

`authenticatedTenantId` phải được lấy từ principal hoặc security context phía server. Không lấy tenant ID, role hoặc nguyên filter expression từ request client rồi dùng trực tiếp. Filter giới hạn tập ứng viên, còn ứng dụng vẫn phải xác minh quyền đọc trên nguồn chuẩn trước khi trả nội dung hoặc gửi chunk vào LLM.

Có thể viết filter dạng chuỗi:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(
        "tenantId == 'tenant-a' && status == 'PUBLISHED' && category == 'engineering'")
    .build();
```

Chuỗi literal phù hợp cho ví dụ cố định. Với dữ liệu động, ưu tiên Filter DSL và kiểm tra cách implementation serialize giá trị. Không nối trực tiếp chuỗi không tin cậy vào biểu thức filter.

## 5. Thiết kế metadata để lọc hiệu quả

Metadata cần được thiết kế từ lúc ingestion. Hãy lưu các thuộc tính thường dùng để giới hạn truy vấn dưới dạng nhất quán về tên và kiểu dữ liệu.

| Field | Ví dụ | Mục đích |
|---|---|---|
| `tenantId` | `tenant-a` | Phân vùng dữ liệu theo khách hàng. |
| `status` | `PUBLISHED` | Loại tài liệu chưa được công bố hoặc đã thu hồi. |
| `category` | `engineering` | Giới hạn theo nhóm nội dung. |
| `sourceId` | `guide-42` | Truy ngược tài liệu nguồn. |
| `sourceRevision` | `8` | Xác định phiên bản dữ liệu được lập chỉ mục. |
| `visibility` | `INTERNAL` | Phạm vi chia sẻ hoặc truy cập. |
| `createdAt` | timestamp | Lọc theo thời gian nếu use case cần. |

Không đưa mọi thuộc tính nghiệp vụ vào metadata chỉ vì có thể làm được. Chọn những field có ích cho filter, truy vết và hiển thị; giữ kiểu dữ liệu ổn định. Ví dụ, `tenantId` nên luôn là chuỗi; `revision` nên luôn là số; timestamp cần một định dạng thống nhất.

Nếu một field được dùng trong phần lớn truy vấn và có tính chọn lọc cao, hãy cân nhắc index riêng cho field đó. Nếu cần phân tích, join, constraint hoặc cập nhật thường xuyên trên metadata, một cột quan hệ riêng có thể phù hợp hơn việc nhét toàn bộ thuộc tính vào JSON.

## 6. Index cho metadata: B-tree, GIN, partial index và partitioning

Không có một index metadata tối ưu cho mọi kiểu filter. Chọn index theo toán tử thực tế xuất hiện trong câu SQL và phân bố dữ liệu.

### 6.1. B-tree cho field scalar thường lọc bằng equality/range

Nếu ứng dụng dùng SQL native với biểu thức `metadata::jsonb ->> 'tenantId'`, có thể tạo expression index tương ứng:

```sql
CREATE INDEX IF NOT EXISTS vector_store_tenant_idx
ON vector_store ((metadata::jsonb ->> 'tenantId'));

CREATE INDEX IF NOT EXISTS vector_store_status_idx
ON vector_store ((metadata::jsonb ->> 'status'));
```

Index này hữu ích cho câu SQL có biểu thức khớp với expression index, ví dụ:

```sql
SELECT id, content
FROM vector_store
WHERE metadata::jsonb ->> 'tenantId' = 'tenant-a'
  AND metadata::jsonb ->> 'status' = 'PUBLISHED'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

Nếu Spring AI tạo điều kiện JSON path bằng `@@`, expression index B-tree trên `->>` có thể không được dùng vì biểu thức truy vấn khác nhau. Hãy kiểm tra SQL thực tế và kế hoạch thực thi trước khi giữ index. Không tạo index chỉ dựa trên cú pháp filter ở tầng Java.

### 6.2. GIN cho JSONB containment hoặc JSONPath

Với cột `jsonb`, GIN có thể hỗ trợ các phép toán như containment và một số toán tử JSONPath. Nếu metadata của bảng hiện có kiểu `json`, có thể cân nhắc expression index trên phép cast sang `jsonb`, nhưng index expression phải khớp với biểu thức mà query thực tế sử dụng.

```sql
CREATE INDEX IF NOT EXISTS vector_store_metadata_gin_idx
ON vector_store
USING gin ((metadata::jsonb) jsonb_path_ops);
```

Ví dụ SQL native dùng containment:

```sql
SELECT id, content
FROM vector_store
WHERE metadata::jsonb @> '{"tenantId":"tenant-a", "status":"PUBLISHED"}'::jsonb
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

GIN phù hợp với các phép toán JSONB được operator class hỗ trợ. Không giả định mọi biểu thức JSONPath hoặc mọi toán tử do Spring AI sinh ra đều dùng được index này; hãy kiểm tra `Index Cond`, `Recheck Cond` và kế hoạch thực thi thực tế. `jsonb_path_ops` và `jsonb_ops` có phạm vi operator và đặc tính kích thước khác nhau.

### 6.3. Partial HNSW index khi filter có ít giá trị cố định

Nếu một truy vấn thường xuyên chỉ tìm trong một nhóm cố định, có thể tạo HNSW index có predicate:

```sql
CREATE INDEX IF NOT EXISTS vector_store_published_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WHERE (metadata::jsonb ->> 'status') = 'PUBLISHED';
```

Partial index có thể giảm phạm vi index và tăng hiệu quả cho workload ổn định. Điều kiện của query phải chứng minh được predicate của index để planner sử dụng. Không nên tạo một partial index riêng cho hàng nghìn tenant hoặc giá trị thay đổi liên tục.

Nếu query đi qua Spring AI và filter được chuyển thành JSON path, đừng mặc định planner sẽ chứng minh được predicate viết bằng `metadata::jsonb ->> 'status'`. Partial index chỉ có ích khi điều kiện thực tế của câu SQL khớp hoặc planner chứng minh được điều kiện tương đương; hãy kiểm tra `EXPLAIN`.

### 6.4. Partitioning khi có nhiều tenant hoặc nhóm dữ liệu lớn

Khi dữ liệu nhiều tenant và yêu cầu cô lập cao, partition theo tenant hoặc theo một thuộc tính có chiến lược quản lý rõ ràng có thể giảm phạm vi tìm kiếm. pgvector lưu ý rằng dùng chung một approximate index giữa nhiều tenant có thể khiến vector của tenant khác ảnh hưởng đến recall và tốc độ tìm kiếm. Có thể cân nhắc list partitioning hoặc bảng riêng tùy số lượng tenant, phân bố dữ liệu và chi phí vận hành.

Partitioning không tự động bảo đảm authorization. Query vẫn phải chứa tenant filter và ứng dụng phải kiểm tra quyền. Cần đánh giá số partition, chi phí planning, thao tác migration và index trên từng partition.

## 7. Hiểu ảnh hưởng của filter đến HNSW

Với HNSW, `hnsw.ef_search` điều khiển kích thước danh sách ứng viên động khi tìm kiếm. Giá trị mặc định hiện hành của pgvector là 40. Nếu filter chỉ giữ lại một phần nhỏ trong số ứng viên, số kết quả cuối cùng có thể thấp hơn Top K.

Ví dụ minh họa: nếu filter chỉ khớp 10% dữ liệu ứng viên và HNSW xem khoảng 40 ứng viên, số dòng qua filter kỳ vọng trung bình chỉ khoảng 4. Đây là ước lượng để hiểu cơ chế, không phải cam kết kết quả của mọi truy vấn.

Có thể tăng `ef_search` trong transaction:

```sql
BEGIN;

SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM vector_store
WHERE metadata::jsonb @> '{"tenantId":"tenant-a"}'::jsonb
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Giá trị lớn hơn thường tăng số ứng viên và có thể cải thiện recall, nhưng cũng tăng công việc truy vấn. `SET LOCAL` chỉ có hiệu lực trong transaction hiện tại; cách đặt cấu hình theo session/transaction cần phù hợp connection pool của ứng dụng.

## 8. Iterative index scans để tìm thêm ứng viên sau filter

Từ pgvector 0.8.0, iterative index scans cho phép ANN tiếp tục quét thêm index khi filter làm thiếu kết quả, cho đến khi đạt đủ số lượng cần thiết hoặc chạm giới hạn scan.

Với HNSW:

```sql
BEGIN;

SET LOCAL hnsw.iterative_scan = strict_order;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM vector_store
WHERE metadata::jsonb @> '{"tenantId":"tenant-a", "status":"PUBLISHED"}'::jsonb
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Hai chế độ chính:

| Chế độ | Hành vi | Đánh đổi |
|---|---|---|
| `strict_order` | Kết quả được giữ đúng thứ tự khoảng cách. | Có thể tốn thêm công việc để duy trì thứ tự. |
| `relaxed_order` | Cho phép một số kết quả hơi lệch thứ tự khoảng cách. | Có thể cải thiện recall/throughput trong một số workload; cần sort lại nếu ứng dụng yêu cầu thứ tự nghiêm ngặt. |

Ví dụ với `relaxed_order` và sắp xếp lại ở outer query:

```sql
BEGIN;

SET LOCAL hnsw.iterative_scan = relaxed_order;

WITH candidates AS MATERIALIZED (
    SELECT
        id,
        content,
        embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
    FROM vector_store
    WHERE metadata::jsonb @> '{"tenantId":"tenant-a"}'::jsonb
    ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
    LIMIT 20
)
SELECT id, content, distance
FROM candidates
ORDER BY distance + 0
LIMIT 10;

COMMIT;
```

Trong ví dụ, truy vấn lấy 20 ứng viên rồi sắp xếp lại để trả 10 kết quả. Với PostgreSQL 17 trở lên, tài liệu pgvector dùng `distance + 0` để buộc sort ở outer query trong ví dụ relaxed ordering. Hãy đối chiếu phiên bản PostgreSQL và pgvector đang triển khai trước khi áp dụng.

Iterative scan có giới hạn. Với HNSW, các tham số như `hnsw.max_scan_tuples` và `hnsw.scan_mem_multiplier` kiểm soát mức scan bổ sung và bộ nhớ. Tăng các giá trị này có thể tăng recall nhưng cũng tăng latency và tài nguyên.

## 9. IVFFlat và filter

IVFFlat chia vector thành các inverted lists và chỉ dò một phần list gần query. `ivfflat.probes` quyết định số list được dò. Khi kết hợp filter, ứng viên sau ANN vẫn có thể bị loại, làm kết quả ít hơn Top K.

Có thể tăng số probes hoặc dùng iterative scan nếu phiên bản pgvector hỗ trợ:

```sql
BEGIN;

SET LOCAL ivfflat.probes = 10;
SET LOCAL ivfflat.iterative_scan = relaxed_order;

SELECT id, content
FROM vector_store
WHERE metadata::jsonb @> '{"category":"engineering"}'::jsonb
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Tăng `probes` thường cải thiện recall nhưng làm tăng số list cần đọc. `ivfflat.max_probes` giới hạn mức dò của iterative scan. Cần benchmark trên dữ liệu đã được huấn luyện/chia list phù hợp; IVFFlat tạo với quá ít dữ liệu hoặc cấu hình `lists` không phù hợp có thể cho kết quả kém.

## 10. Dùng EXPLAIN để xem PostgreSQL thực thi truy vấn thế nào

Không thể kết luận một index có hiệu quả chỉ vì đã tạo nó. Dùng `EXPLAIN` để xem planner chọn đường truy vấn nào. `EXPLAIN` hiển thị kế hoạch ước lượng; `EXPLAIN ANALYZE` thực thi câu lệnh và bổ sung số liệu thực tế.

Với truy vấn tìm kiếm, bắt đầu bằng:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    id,
    content,
    embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM vector_store
WHERE metadata::jsonb @> '{"tenantId":"tenant-a", "status":"PUBLISHED"}'::jsonb
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

`EXPLAIN ANALYZE` thực sự chạy câu `SELECT`, nên dùng dữ liệu và môi trường phù hợp; không chạy tùy tiện trên workload production nặng trong giờ cao điểm. Với SQL có bind parameter từ JDBC, cần lấy câu SQL và giá trị tham số thực tế từ logging/tracing hoặc công cụ quan sát database, rồi kiểm tra bằng một bộ giá trị đại diện. Không nối input client vào SQL để thử nghiệm.

### 10.1. Các phần quan trọng trong plan

| Thành phần | Cách đọc |
|---|---|
| `Seq Scan` | PostgreSQL quét tuần tự bảng hoặc tập dữ liệu. Có thể là lựa chọn tốt nếu bảng nhỏ hoặc filter rất chọn lọc. |
| `Index Scan` | Đọc bản ghi qua một index. Xem tên index, `Index Cond`, `Order By` và `Filter`. |
| `Bitmap Index Scan` | Tạo bitmap các row phù hợp với index, thường dùng cho filter metadata. |
| `Bitmap Heap Scan` | Đọc các row từ heap theo bitmap; có thể xuất hiện trước bước sort theo vector distance. |
| `Sort` | Sắp xếp ứng viên theo khoảng cách. Exact search thường có thể cần bước này. |
| `Limit` | Dừng khi lấy đủ số dòng theo yêu cầu, nếu đường thực thi hỗ trợ. |
| `Rows Removed by Filter` | Số ứng viên bị loại bởi điều kiện filter tại node đó. Con số lớn có thể cho thấy ANN tạo nhiều ứng viên không thuộc phạm vi metadata. |
| `actual rows` | Số dòng thực tế được node trả về. So sánh với số dòng ước lượng và Top K. |
| `Buffers: shared hit/read` | Số block lấy từ cache hoặc phải đọc từ storage. |
| `Planning Time` / `Execution Time` | Thời gian lập kế hoạch và thực thi trong lần đo. |

Plan có thể có nhiều node lồng nhau. Đọc từ node scan/filter ở dưới lên đến `Limit` ở trên để hiểu dữ liệu được tạo, lọc, sắp xếp và giới hạn như thế nào.

### 10.2. Nhận diện ANN index scan

Một plan HNSW thường có hình dạng khái quát:

```text
Limit
  -> Index Scan using vector_store_embedding_hnsw on vector_store
       Order By: (embedding <=> '[...]'::vector)
       Filter: ((metadata::jsonb @> '{...}'::jsonb))
       Rows Removed by Filter: ...
```

`Index Scan` dùng HNSW và có `Order By` theo distance là dấu hiệu ANN index đang phục vụ xếp hạng. Nếu filter nằm ở node `Filter`, các ứng viên ANN bị loại sau khi được index scan trả về. Nếu `Rows Removed by Filter` lớn và `actual rows` thấp hơn Top K, cần xem xét tăng `ef_search`, bật iterative scan, thay đổi chiến lược index metadata hoặc partitioning.

### 10.3. Nhận diện exact search với metadata index

Một plan exact có thể có dạng:

```text
Limit
  -> Sort
       Sort Key: (embedding <=> '[...]'::vector)
       -> Bitmap Heap Scan on vector_store
            Recheck Cond: ((metadata::jsonb @> '{...}'::jsonb))
            -> Bitmap Index Scan on vector_store_metadata_gin_idx
```

Ở đây, PostgreSQL dùng GIN để tìm các row có metadata phù hợp, đọc các row đó rồi tính khoảng cách và sort. Với filter rất chọn lọc, exact search có thể nhanh và có recall đầy đủ hơn ANN. Plan này không phải lỗi chỉ vì không dùng HNSW.

### 10.4. So sánh ước lượng và số liệu thực tế

Nếu `rows` ước lượng chênh lệch nhiều so với `actual rows`, planner có thể chọn đường thực thi chưa tốt. Sau khi nạp dữ liệu lớn hoặc thay đổi phân bố metadata, chạy:

```sql
ANALYZE vector_store;
```

Kiểm tra statistics, tần suất giá trị tenant/category và tỷ lệ filter khớp. Với field có phân bố lệch mạnh, thống kê mặc định có thể chưa đủ để ước lượng chính xác. Có thể cần tăng statistics target cho cột hoặc expression phù hợp, nhưng hãy đo trước và sau khi thay đổi.

## 11. Đọc những dấu hiệu hiệu năng thường gặp

| Dấu hiệu trong plan/metric | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Không thấy HNSW/IVFFlat index | Query không đúng dạng `ORDER BY distance_operator ASC LIMIT`, metric/opclass không khớp, bảng nhỏ hoặc planner chọn scan rẻ hơn. | Kiểm tra SQL, opclass, kích thước bảng và `EXPLAIN`. |
| ANN scan có nhiều `Rows Removed by Filter` | Filter chọn lọc mạnh; nhiều ứng viên không thuộc tenant/category cần tìm. | Tăng `ef_search`, bật iterative scan, cân nhắc partial index hoặc partitioning. |
| Trả ít hơn Top K | ANN candidate list không đủ sau filter, dead tuples hoặc giới hạn scan. | Đo recall, điều chỉnh scan settings và kiểm tra dữ liệu vector NULL/zero. |
| Bitmap filter nhanh nhưng Sort chậm | Tập row sau filter còn lớn, phải tính distance và sort nhiều row. | Xem xét ANN, giảm phạm vi filter hoặc tối ưu index metadata. |
| Seq Scan dù đã có GIN/B-tree | Filter không khớp expression index, selectivity thấp, bảng nhỏ hoặc planner đánh giá scan rẻ hơn. | Xem `Index Cond`, thống kê và biểu thức query chính xác. |
| `shared read` lớn | Working set không nằm trong cache hoặc truy vấn đọc nhiều page. | Kiểm tra kích thước index, cache, locality và concurrency. |
| Execution time tăng sau import | Statistics cũ, index lớn, bloat, cache lạnh hoặc thay đổi phân bố dữ liệu. | `ANALYZE`, đo buffers, kiểm tra index và vacuum/reindex theo nhu cầu. |
| Kết quả thiếu ổn định theo tenant | Filter selectivity khác nhau giữa tenant hoặc ANN index dùng chung. | Đánh giá theo tenant, partition hoặc index riêng cho workload phù hợp. |

Đừng tối ưu chỉ dựa trên một plan hoặc một câu hỏi. Hãy dùng một tập truy vấn đại diện, bao gồm tenant lớn/nhỏ, category phổ biến/hiếm, filter đơn/nhiều điều kiện và các kích thước Top K khác nhau.

## 12. Kết hợp metadata filter với Spring AI PgVectorStore

Spring AI `PgVectorStore` cung cấp `SearchRequest` để truyền query, Top K, threshold và filter. Ví dụ:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> search(
        VectorStore vectorStore,
        String query,
        String tenantId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    var filter = b.and(
        b.eq("tenantId", tenantId),
        b.eq("status", "PUBLISHED"),
        b.in("category", "engineering", "platform")
    ).build();

    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(12)
        .similarityThreshold(0.68)
        .filterExpression(filter)
        .build();

    return vectorStore.similaritySearch(request);
}
```

Ví dụ này thể hiện cách xây filter ở tầng Spring AI. Nó không bảo đảm backend luôn dùng đúng một loại index. `PgVectorStore` chuyển filter sang biểu thức PostgreSQL JSON path; planner vẫn quyết định dùng GIN, B-tree, HNSW, exact scan hoặc kết hợp các node khác. Hãy quan sát câu SQL và plan của đúng phiên bản Spring AI đang chạy.

Trong cấu hình `PgVectorStore`, có thể dùng `schema-validation=true` khi khai báo schema/table tùy chỉnh để kiểm tra tên schema và bảng. Không tùy tiện thay đổi kiểu cột metadata, embedding dimension hoặc index trên bảng đang có dữ liệu nếu chưa kiểm tra tương thích với implementation và migration.

## 13. Đưa EXPLAIN vào quy trình tối ưu có kiểm soát

Một quy trình thực tế nên tiến hành theo thứ tự:

1. **Chọn baseline:** cố định model, vector dimension, metric, corpus, filter và Top K.
2. **Đo query hiện tại:** ghi latency p50/p95, số kết quả, recall trên bộ truy vấn có nhãn và `EXPLAIN (ANALYZE, BUFFERS)`.
3. **Kiểm tra index vector:** xác nhận operator class khớp toán tử distance và câu SQL có dạng indexable.
4. **Kiểm tra filter:** xem field nào xuất hiện thường xuyên, selectivity và biểu thức thực tế trong SQL.
5. **Thử index metadata:** B-tree expression, GIN hoặc partial index chỉ khi biểu thức query có thể sử dụng chúng.
6. **Thử ANN settings:** điều chỉnh `ef_search`/`probes` và iterative scan trong phạm vi transaction phù hợp.
7. **Thử partitioning khi cần:** đánh giá chi phí vận hành cùng hiệu quả recall/latency theo tenant.
8. **So sánh exact ground truth:** chạy exact search trên tập phù hợp để đo Recall@K của ANN.
9. **Đo lại workload:** dùng cùng tập query và dữ liệu sau mỗi thay đổi; ghi lại plan, latency, buffers, số kết quả và recall.
10. **Triển khai có kiểm soát:** theo dõi sau khi tạo index hoặc thay đổi settings; có phương án rollback nếu latency hoặc chất lượng xấu đi.

Không nên ép `enable_seqscan = off` trong production để buộc planner dùng index. Có thể dùng `SET LOCAL enable_seqscan = off` trong một phiên thử nghiệm để chẩn đoán khả năng sử dụng index, nhưng đó không phải cách sửa mặc định. Nếu scan tuần tự nhanh hơn, hãy hiểu vì sao planner chọn nó trước khi thay đổi cấu hình.

## 14. Bảo mật khi kết hợp filter và truy vấn vector

Metadata filter thường chứa `tenantId`, trạng thái, visibility hoặc phạm vi truy cập. Các field này phải được gắn từ dữ liệu nguồn tin cậy khi ingestion và lấy từ security context khi truy vấn.

- Không cho client tự gửi `tenantId` tùy ý hoặc biểu thức filter nguyên vẹn.
- Không nối giá trị không tin cậy vào SQL native; dùng bind parameter và Filter DSL.
- Không xem filter metadata là cơ chế authorization duy nhất; xác minh quyền trên nguồn chuẩn.
- Cẩn thận khi tạo index hoặc log chứa metadata nhạy cảm; log plan không cần in toàn bộ nội dung tài liệu.
- Nếu dùng schema/table tùy chỉnh trong `PgVectorStore`, bật schema validation theo cấu hình phù hợp.
- Với yêu cầu cô lập tenant cao, đánh giá partition hoặc bảng riêng, quyền database và Row-Level Security cùng với filter ứng dụng.

## 15. Các lỗi thường gặp

- **Chỉ tạo HNSW mà không index metadata:** filter chọn lọc mạnh khiến nhiều ứng viên ANN bị loại. Tạo index filter phù hợp và xem plan.
- **Cho rằng WHERE luôn được áp dụng trước HNSW:** pgvector áp dụng filter sau approximate index scan. Cân nhắc iterative scan hoặc partitioning.
- **Dùng sai toán tử so với operator class:** index không được dùng hoặc metric không đúng mục tiêu. Đối chiếu `<->`, `<=>`, `<#>` với opclass.
- **Bọc distance trong biểu thức ở ORDER BY:** query có thể không còn khớp dạng indexable. Sắp xếp bằng distance operator trực tiếp theo chiều tăng.
- **Tăng ef_search mà không đo:** recall có thể tăng nhưng latency và tài nguyên cũng tăng. Đo theo từng nhóm filter.
- **Nhầm thiếu Top K là lỗi dữ liệu:** có thể do candidate list, filter, NULL/zero vector hoặc scan limit. Kiểm tra plan và tỷ lệ filter.
- **Tạo GIN/B-tree nhưng planner không dùng:** expression index không khớp SQL, selectivity không đủ hoặc bảng quá nhỏ. Xem `Index Cond` và `EXPLAIN`.
- **Giả định Spring AI filter luôn tạo cùng SQL:** converter và schema có thể thay đổi theo phiên bản. Kiểm tra SQL thực tế của PgVectorStore.
- **Dùng GIN cho mọi metadata:** index có chi phí ghi và lưu trữ. Chỉ index field/filter có giá trị vận hành rõ ràng.
- **Chạy EXPLAIN ANALYZE trên production không kiểm soát:** câu SELECT thực sự được thực thi và có thể gây tải. Chọn workload, thời điểm và giới hạn phù hợp.
- **Bỏ qua thống kê sau bulk load:** planner ước lượng sai số row. Chạy `ANALYZE` và đo lại.
- **Tin tenant filter là đủ cô lập:** ANN index dùng chung có thể ảnh hưởng recall giữa tenant và filter không thay thế authorization. Đánh giá partitioning/bảng riêng khi cần.

## 16. Checklist kiểm tra truy vấn

- [ ] Query có `ORDER BY embedding <distance_operator> query_vector ASC LIMIT K`.
- [ ] Distance operator và HNSW/IVFFlat operator class khớp nhau.
- [ ] Metadata filter được tạo từ server-side identity và field metadata ổn định.
- [ ] Đã xác định filter có tính chọn lọc cao hay thấp trên dữ liệu thật.
- [ ] Có B-tree/GIN/partial index phù hợp với biểu thức SQL thực tế khi cần.
- [ ] Hiểu filter của ANN được áp dụng sau khi index scan tạo ứng viên.
- [ ] Đã thử `ef_search` hoặc `probes` cùng iterative scan nếu kết quả bị thiếu.
- [ ] Đã chạy `EXPLAIN (ANALYZE, BUFFERS)` và đọc node scan, filter, sort, rows và buffers.
- [ ] Đã chạy `ANALYZE` sau bulk load hoặc thay đổi lớn về phân bố dữ liệu.
- [ ] Đã so sánh ANN với exact ground truth bằng Recall@K.
- [ ] Đã đo latency p50/p95 và số kết quả theo các tenant/filter đại diện.
- [ ] Đã kiểm tra authorization trên nguồn chuẩn trước khi trả hoặc sử dụng chunk.

Kết hợp vector search với metadata filter là bài toán lập kế hoạch truy vấn của PostgreSQL, không chỉ là thêm một điều kiện vào `SearchRequest`. Khi hiểu filter selectivity, cơ chế ANN, index phù hợp và các node trong `EXPLAIN`, bạn có thể điều chỉnh PGvector theo dữ liệu thực tế mà vẫn kiểm soát được recall, độ trễ và phạm vi truy cập.

## Tài liệu tham khảo

- [pgvector README: Filtering và Iterative Index Scans](https://github.com/pgvector/pgvector#filtering)
- [pgvector README: Performance và EXPLAIN](https://github.com/pgvector/pgvector#performance)
- [Spring AI Reference: PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI Reference: Vector Database Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
