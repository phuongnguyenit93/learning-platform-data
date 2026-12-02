# Chọn phép đo và loại chỉ mục: tìm chính xác, HNSW hoặc IVFFlat

Khi dùng PGvector với Spring AI, hai quyết định ảnh hưởng trực tiếp đến chất lượng và hiệu năng truy xuất là **phép đo khoảng cách** và **loại chỉ mục nearest-neighbor**. Phép đo xác định thế nào là hai embedding gần nhau; chỉ mục xác định PostgreSQL tìm các vector gần nhất bằng cách quét chính xác toàn bộ dữ liệu hay dùng một cấu trúc gần đúng để giảm thời gian tìm kiếm.

PGvector hỗ trợ tìm kiếm chính xác (exact nearest-neighbor search) và tìm kiếm gần đúng (approximate nearest-neighbor search). Exact search cho kết quả đúng theo metric đã chọn nhưng có thể phải so sánh với rất nhiều vector. HNSW và IVFFlat giảm lượng công việc bằng cách chỉ xét một phần không gian vector, đổi lại kết quả có thể bỏ sót một số hàng xóm thực sự gần nhất.

Trong Spring AI 2.1.0, `PgVectorStore` mặc định dùng `COSINE_DISTANCE` và `HNSW`. Đây là mặc định của tích hợp Spring AI. Ở tầng pgvector thuần, nếu không tạo ANN index thì truy vấn nearest-neighbor chạy exact search. Cần phân biệt hai mặc định này khi cấu hình hoặc tự quản lý schema.

## 1. Hai quyết định độc lập: distance metric và index type

Một truy vấn vector cần xác định hai điều:

1. **Metric:** dùng cosine distance, Euclidean distance hay inner product để so sánh query embedding với document embedding.
2. **Index type:** quét chính xác, dùng HNSW hay dùng IVFFlat để tìm ứng viên.

Metric quyết định thứ tự gần/xa về mặt toán học. Index type quyết định cách tìm những ứng viên theo metric đó. HNSW không phải một metric; cosine không phải một loại index.

```mermaid
flowchart TD
    A[Query embedding] --> B[Chọn distance metric]
    C[Document embeddings] --> B
    B --> D{Chiến lược tìm kiếm}
    D --> E[Exact search: quét chính xác]
    D --> F[HNSW: đồ thị nhiều tầng]
    D --> G[IVFFlat: phân cụm thành lists]
    E --> H[Top K theo metric]
    F --> H
    G --> H
```

Không nên chọn index trước rồi mới cố điều chỉnh metric để index đó hoạt động. Hãy xác định metric phù hợp với hợp đồng của embedding model trước, sau đó tạo index có operator class tương ứng.

## 2. Các distance metric thường dùng với embedding

PGvector cung cấp các toán tử để tính khoảng cách hoặc tích vô hướng giữa hai vector. Với embedding dense thông thường, ba lựa chọn chính trong `PgVectorStore` là cosine distance, Euclidean distance và negative inner product.

| Metric | Toán tử pgvector | Operator class | Ý nghĩa |
|---|---|---|---|
| Euclidean / L2 | `<->` | `vector_l2_ops` | Khoảng cách hình học giữa hai điểm vector |
| Inner product | `<#>` | `vector_ip_ops` | Tích vô hướng; pgvector trả về giá trị âm để hỗ trợ sắp xếp tăng dần |
| Cosine distance | `<=>` | `vector_cosine_ops` | Đo mức khác nhau về hướng của hai vector |

Các toán tử trên trả về giá trị có quy ước riêng. Với L2 và cosine distance, giá trị nhỏ hơn biểu thị hai vector gần nhau hơn. `<#>` trả về *negative inner product*, nên giá trị càng nhỏ thường tương ứng inner product càng lớn.

### 2.1. Cosine distance

Cosine similarity so sánh góc giữa hai vector và ít nhạy với độ lớn vector. Cosine distance thường được biểu diễn bằng:

\[
d_{cos}(a,b)=1-\frac{a\cdot b}{\|a\|\,\|b\|}
\]

Nếu hai vector cùng hướng, cosine similarity gần 1 và cosine distance gần 0. Nếu hướng khác nhau nhiều, cosine distance tăng. Với embedding model phổ biến, cosine là lựa chọn khởi đầu thường gặp khi tài liệu model hoặc pipeline đánh giá dùng cosine similarity.

Trong pgvector:

```sql
SELECT id,
       embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

Để tạo index cosine, dùng operator class `vector_cosine_ops`:

```sql
CREATE INDEX items_embedding_cosine_hnsw_idx
ON items USING hnsw (embedding vector_cosine_ops);
```

### 2.2. Euclidean distance (L2)

Euclidean distance đo khoảng cách trực tiếp giữa các tọa độ:

\[
d_{L2}(a,b)=\sqrt{\sum_{i=1}^{n}(a_i-b_i)^2}
\]

Metric này xét cả hướng và độ lớn của vector. Chỉ dùng L2 khi cách huấn luyện hoặc tài liệu của embedding model cho thấy metric này phù hợp, hoặc khi benchmark trên dữ liệu ứng dụng chứng minh nó tốt hơn lựa chọn khác.

```sql
SELECT id,
       embedding <-> '[0.12, 0.34, 0.56]'::vector AS distance
FROM items
ORDER BY embedding <-> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

CREATE INDEX items_embedding_l2_hnsw_idx
ON items USING hnsw (embedding vector_l2_ops);
```

### 2.3. Inner product

Inner product (dot product) là:

\[
a\cdot b=\sum_{i=1}^{n}a_i b_i
\]

Với vector đã được chuẩn hóa về độ dài 1, inner product có quan hệ trực tiếp với cosine similarity. Trong trường hợp này, tìm inner product lớn nhất có thể cho cùng thứ tự với tìm cosine similarity lớn nhất. pgvector dùng toán tử `<#>` trả về negative inner product vì PostgreSQL có thể dùng index scan theo thứ tự tăng dần.

```sql
SELECT id,
       (embedding <#> '[0.12, 0.34, 0.56]'::vector) * -1 AS inner_product
FROM items
ORDER BY embedding <#> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

CREATE INDEX items_embedding_ip_hnsw_idx
ON items USING hnsw (embedding vector_ip_ops);
```

Không tự chọn inner product chỉ vì nó có thể nhanh. Nếu vector chưa được chuẩn hóa, độ lớn vector ảnh hưởng đến tích vô hướng và thứ tự có thể khác cosine. Vector tài liệu và vector truy vấn phải được xử lý nhất quán theo cấu hình của model.

### 2.4. Chọn metric theo hợp đồng của embedding model

| Tình huống | Cách chọn ban đầu |
|---|---|
| Model hoặc bộ đánh giá quy định cosine similarity | `COSINE_DISTANCE` |
| Model được thiết kế và đánh giá với L2 | `EUCLIDEAN_DISTANCE` |
| Vector được chuẩn hóa và model/workload phù hợp với dot product | `NEGATIVE_INNER_PRODUCT` |
| Chưa có bằng chứng metric nào tốt hơn | Bắt đầu với cosine, sau đó benchmark trên tập truy vấn đại diện |

Không có metric nào tốt nhất cho mọi embedding model. Cần dùng cùng một metric ở bước đánh giá offline và truy vấn thực tế. Nếu đổi metric, phải tạo index/operator class tương ứng và đánh giá lại threshold vì khoảng cách có thang giá trị khác nhau.

## 3. Exact nearest-neighbor search

Nếu không có ANN index trên cột vector, pgvector có thể thực hiện exact nearest-neighbor search. PostgreSQL tính khoảng cách theo metric đã chọn và xếp hạng các hàng trong tập dữ liệu thỏa điều kiện truy vấn.

Ưu điểm:

- Trả về top K chính xác theo metric và điều kiện truy vấn.
- Có thể dùng làm ground truth để đo recall của HNSW hoặc IVFFlat.
- Không cần xây dựng hoặc bảo trì cấu trúc ANN riêng.
- Phù hợp với tập dữ liệu nhỏ, yêu cầu recall tuyệt đối hoặc workload có filter rất chọn lọc.

Hạn chế là chi phí tính khoảng cách tăng theo số vector cần xét. Với hàng triệu vector, exact search có thể tốn CPU và độ trễ cao nếu không có điều kiện lọc đủ chọn lọc hoặc tài nguyên phù hợp.

### Cấu hình exact search trong Spring AI

Để `PgVectorStore` không tạo ANN index, đặt `index-type: NONE`:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: NONE
        distance-type: COSINE_DISTANCE
        dimensions: 1536
```

`NONE` có nghĩa là không tạo index nearest-neighbor HNSW/IVFFlat cho vector. PostgreSQL vẫn có thể dùng index thông thường trên cột metadata hoặc các điều kiện lọc khác. Exact search cũng có thể tận dụng parallel query tùy execution plan và cấu hình PostgreSQL.

### SQL exact search để kiểm chứng

```sql
SELECT id,
       embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

Kết quả này có thể dùng làm tập top K tham chiếu khi so sánh với ANN search. Khi benchmark, cần giữ nguyên query, filter, metric và dữ liệu giữa hai lần chạy.

## 4. HNSW: tìm kiếm bằng đồ thị nhiều tầng

HNSW (Hierarchical Navigable Small World) tổ chức vector thành một đồ thị nhiều tầng. Các tầng trên có mật độ nút thấp hơn để di chuyển nhanh qua không gian; tầng dưới chứa mạng lưới chi tiết hơn để tìm các hàng xóm gần truy vấn.

Đặc điểm chính:

- Không cần bước huấn luyện trước trên dữ liệu hiện có; có thể tạo index ngay cả khi bảng chưa có vector.
- Thường cho chất lượng recall và độ trễ truy vấn tốt trong các workload ANN phổ biến.
- Tốn bộ nhớ hơn IVFFlat và thời gian xây dựng index thường lâu hơn.
- Có chi phí cập nhật cấu trúc đồ thị khi thêm dữ liệu.

Tạo HNSW index cho cosine:

```sql
CREATE INDEX items_embedding_hnsw_cosine_idx
ON items USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

### 4.1. Tham số xây dựng HNSW

| Tham số | Mặc định pgvector | Tác động khi tăng |
|---|---:|---|
| `m` | 16 | Tăng số liên kết tối đa mỗi tầng; có thể cải thiện recall nhưng làm index lớn hơn và tốn công xây dựng/cập nhật hơn |
| `ef_construction` | 64 | Tăng số ứng viên được xét khi xây đồ thị; thường cải thiện recall nhưng làm index build chậm hơn và insert tốn hơn |

Nên bắt đầu bằng mặc định. Chỉ tăng `m` hoặc `ef_construction` khi benchmark cho thấy recall chưa đạt mục tiêu và tài nguyên cho phép. Tăng cả hai tham số một cách tùy tiện có thể làm index lớn và chậm xây dựng mà không cải thiện đáng kể chất lượng truy xuất.

### 4.2. Tham số truy vấn HNSW

`hnsw.ef_search` điều khiển kích thước danh sách ứng viên động khi tìm kiếm. Giá trị mặc định của pgvector là 40. Tăng giá trị này thường cải thiện recall vì truy vấn xét nhiều ứng viên hơn, đổi lại độ trễ và CPU tăng.

Có thể đặt giá trị cho một transaction:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

`SET LOCAL` chỉ có hiệu lực trong transaction hiện tại. Khi gọi qua Spring JDBC, cần bảo đảm lệnh cấu hình và truy vấn được thực hiện trên cùng transaction/connection. Không nên đặt một giá trị rất cao cho mọi truy vấn nếu chỉ một số loại truy vấn cần recall cao.

## 5. IVFFlat: tìm kiếm bằng các cụm vector

IVFFlat (Inverted File with Flat quantization) phân chia tập vector thành nhiều cụm (lists). Khi truy vấn, thuật toán xác định những cụm gần query vector rồi chỉ quét một số cụm được chọn, thay vì xét toàn bộ dữ liệu.

Đặc điểm chính:

- Thời gian xây dựng index nhanh hơn và dùng ít bộ nhớ hơn HNSW trong nhiều workload.
- Cần có dữ liệu đại diện trước khi xây dựng để thuật toán phân cụm có thể học các tâm cụm.
- Chất lượng phụ thuộc số lượng `lists`, số cụm được truy vấn (`probes`) và phân bố dữ liệu.
- Nếu dữ liệu tăng hoặc phân bố thay đổi đáng kể, cần đánh giá lại và có thể xây dựng lại index.

Khác với HNSW, không nên tạo IVFFlat index trên bảng trống hoặc quá ít dữ liệu. Hãy nạp đủ dữ liệu đại diện trước rồi mới tạo index.

### 5.1. Tham số xây dựng IVFFlat

`lists` là số cụm được tạo trong index. Hướng dẫn pgvector đưa ra điểm bắt đầu tham khảo:

| Số vector trong bảng | Giá trị `lists` ban đầu để thử |
|---:|---:|
| Tối đa khoảng 1 triệu | `rows / 1000` |
| Trên khoảng 1 triệu | `sqrt(rows)` |

Đây chỉ là heuristic khởi đầu. Phân bố vector, kích thước dữ liệu, metric, filter và workload thực tế có thể khiến giá trị phù hợp khác đi. Cần benchmark trên dữ liệu của ứng dụng.

Ví dụ tạo IVFFlat cosine index với 100 lists:

```sql
CREATE INDEX items_embedding_ivfflat_cosine_idx
ON items USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

### 5.2. Tham số truy vấn IVFFlat

`ivfflat.probes` quy định số cụm được quét khi tìm kiếm. Mặc định là 1. Tăng `probes` giúp tìm được nhiều ứng viên hơn và thường cải thiện recall, nhưng làm truy vấn chậm hơn.

Một điểm bắt đầu được pgvector gợi ý là `sqrt(lists)`. Ví dụ, với 100 lists, có thể thử 10 probes rồi đo lại.

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Nếu đặt `probes` bằng số `lists`, truy vấn có thể xét tất cả cụm và đạt kết quả exact; khi đó PostgreSQL planner sẽ không dùng IVFFlat index. Vì vậy, tăng probes không phải cách miễn phí để có recall tuyệt đối mà vẫn giữ lợi ích của ANN index.

## 6. So sánh NONE, HNSW và IVFFlat

| Tiêu chí | NONE / exact | HNSW | IVFFlat |
|---|---|---|---|
| Cách tìm | Tính khoảng cách chính xác trên tập hàng phù hợp | Duyệt đồ thị nhiều tầng | Chọn một số cụm rồi quét vector trong cụm |
| Recall | Chính xác theo metric | Gần đúng; có thể tăng bằng `ef_search` | Gần đúng; có thể tăng bằng `probes` |
| Tốc độ truy vấn | Có thể chậm khi tập lớn | Thường tốt ở recall mục tiêu cao | Có thể nhanh, nhưng trade-off recall phụ thuộc lists/probes |
| Bộ nhớ index | Không có ANN index | Thường cao hơn | Thường thấp hơn HNSW |
| Thời gian xây dựng | Không cần xây ANN index | Thường lâu hơn IVFFlat | Thường nhanh hơn HNSW |
| Tạo khi bảng trống | Không cần index | Có thể | Không nên; cần dữ liệu để phân cụm |
| Thêm dữ liệu | Không cần bảo trì ANN index | Cập nhật đồ thị | Gán vector vào các cụm đã học |
| Phù hợp | Dataset nhỏ, benchmark ground truth, recall tuyệt đối | Workload truy vấn nhiều, cần recall/latency tốt | Dataset lớn tương đối ổn định, cần giảm chi phí index/build |

Không có ngưỡng số hàng cố định để quyết định chuyển từ exact sang ANN. Một bảng vài trăm nghìn vector có thể vẫn chạy exact tốt nếu filter chọn lọc và phần cứng phù hợp; một workload khác có thể cần ANN sớm hơn vì yêu cầu latency thấp. Hãy quyết định bằng đo đạc.

## 7. Cấu hình metric và index trong Spring AI 2.1.0

Spring AI cho phép cấu hình `PgVectorStore` bằng application properties. Ví dụ dùng cosine và HNSW:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: app_user
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
```

Các giá trị quan trọng:

| Property | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `spring.ai.vectorstore.pgvector.index-type` | `HNSW`, `IVFFLAT`, `NONE` | Chọn chiến lược nearest-neighbor |
| `spring.ai.vectorstore.pgvector.distance-type` | `COSINE_DISTANCE`, `EUCLIDEAN_DISTANCE`, `NEGATIVE_INNER_PRODUCT` | Chọn phép đo |
| `spring.ai.vectorstore.pgvector.dimensions` | `1536` | Số chiều phải khớp embedding model và cột vector |
| `spring.ai.vectorstore.pgvector.initialize-schema` | `false` | Có cho phép adapter tự tạo schema/index khi khởi động hay không |

Trong Spring AI 2.1.0, `initialize-schema` mặc định là `false`. Nếu tự quản lý schema bằng migration, giữ giá trị false và tạo index bằng migration SQL. Nếu bật khởi tạo schema, hãy xác định rõ môi trường và quyền database vì adapter có thể tạo extension, bảng và index cần thiết.

Với kiểu `vector` thông thường, pgvector hỗ trợ tối đa 2.000 dimensions cho HNSW và IVFFlat. Extension cũng có kiểu `halfvec` hỗ trợ tối đa 4.000 dimensions, nhưng đây là kiểu lưu trữ half precision và cần xác minh schema cùng adapter đang dùng có hỗ trợ đúng cách hay không. Không chỉ đổi `dimensions` trong YAML nếu model trả vector vượt giới hạn của kiểu cột/index hiện tại.

Để thử exact search, chỉ cần đổi:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: NONE
        distance-type: COSINE_DISTANCE
```

Để thử IVFFlat, đổi `index-type` thành `IVFFLAT`. Khi chuyển loại index hoặc metric trên một bảng đã tồn tại, cần kiểm tra index cũ và schema thực tế. `index-type: NONE` ngăn cấu hình Spring AI yêu cầu tạo ANN index trong quá trình khởi tạo schema; nó không tự động xóa index đã tồn tại do migration hoặc DBA tạo thủ công. Quản lý việc drop/create index bằng migration có kiểm soát.

## 8. Tạo index thủ công theo metric

PGvector cần operator class phù hợp với metric của câu truy vấn. Ví dụ cho cosine:

```sql
CREATE INDEX items_embedding_hnsw_cosine_idx
ON items USING hnsw (embedding vector_cosine_ops);

-- Hoặc dùng IVFFlat sau khi bảng đã có dữ liệu đại diện
CREATE INDEX items_embedding_ivfflat_cosine_idx
ON items USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

Ví dụ cho L2 và inner product:

```sql
CREATE INDEX items_embedding_hnsw_l2_idx
ON items USING hnsw (embedding vector_l2_ops);

CREATE INDEX items_embedding_hnsw_ip_idx
ON items USING hnsw (embedding vector_ip_ops);
```

PGvector yêu cầu tạo index cho từng distance operator class mà workload cần. Nếu chỉ tạo index cosine nhưng truy vấn dùng toán tử L2, planner không thể dùng index cosine để phục vụ thứ tự L2. Việc tạo nhiều index trên cùng vector column làm tăng dung lượng và chi phí ghi/cập nhật; chỉ tạo index cho metric thực sự được dùng.

Trong môi trường production, cân nhắc `CREATE INDEX CONCURRENTLY` để giảm chặn ghi trong lúc xây index. Lệnh này có quy tắc transaction riêng của PostgreSQL; migration tool có thể cần chạy migration đó ngoài transaction. Sau khi tạo index, xác nhận planner thực sự sử dụng nó bằng `EXPLAIN`.

## 9. Ảnh hưởng của metadata filter đến ANN search

Trong truy vấn có `WHERE`, pgvector có thể áp dụng filter sau khi quét ANN index. Điều này quan trọng với ứng dụng nhiều tenant hoặc nhiều loại tài liệu.

Ví dụ truy vấn:

```sql
SELECT id, content
FROM items
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

Giả sử filter chỉ khớp 10% dữ liệu. Với HNSW mặc định `hnsw.ef_search = 40`, số hàng còn lại sau filter có thể trung bình chỉ khoảng 4. Vì vậy, truy vấn có thể trả ít hơn `LIMIT 10` dù toàn bảng có nhiều hàng thuộc tenant A.

Các hướng xử lý:

- Tạo B-tree index cho cột filter như `tenant_id`, `category_id` hoặc trạng thái để PostgreSQL có thêm lựa chọn execution plan.
- Điều chỉnh `hnsw.ef_search` hoặc `ivfflat.probes` để quét nhiều ứng viên hơn.
- Với pgvector từ 0.8.0, cân nhắc iterative index scans để tiếp tục quét cho đến khi đủ kết quả hoặc chạm giới hạn scan.
- Dùng partial index nếu filter thường xuyên chỉ nhắm đến một vài giá trị cụ thể.
- Dùng partitioning hoặc bảng riêng nếu cần phân vùng theo tenant với cardinality lớn.

Ví dụ bật iterative scan cho HNSW:

```sql
BEGIN;
SET LOCAL hnsw.iterative_scan = strict_order;
SET LOCAL hnsw.ef_search = 100;

SELECT id
FROM items
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

`strict_order` giữ thứ tự kết quả chính xác theo khoảng cách trong tập ứng viên được trả về. `relaxed_order` có thể cải thiện recall nhưng cho phép kết quả hơi lệch thứ tự; nếu cần thứ tự cuối cùng nghiêm ngặt, có thể sắp xếp lại ở một truy vấn ngoài theo hướng dẫn pgvector.

Với workload nhiều tenant, pgvector lưu ý các vector của tenant khác trong shared approximate index có thể ảnh hưởng recall và tốc độ của tenant hiện tại. Nếu mức cô lập và chất lượng truy xuất theo tenant rất quan trọng, hãy đánh giá list partitioning hoặc tách bảng. Metadata filter vẫn cần được áp dụng như điều kiện dữ liệu và phân quyền ở tầng ứng dụng.

## 10. Benchmark để chọn index thay vì đoán

Hãy tạo một tập truy vấn đại diện, mỗi truy vấn có danh sách tài liệu liên quan hoặc tập top K exact làm chuẩn. Giữ nguyên embedding model, dữ liệu, metric, filter và `topK` khi so sánh NONE, HNSW và IVFFlat.

### 10.1. Lấy kết quả exact làm ground truth

Có thể chạy exact search bằng cấu hình `index-type: NONE` trên một bản dữ liệu benchmark. Với bảng đã có ANN index, pgvector README hướng dẫn có thể tắt index scan trong transaction để đo exact result:

```sql
BEGIN;
SET LOCAL enable_indexscan = off;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Đây là cách tạo kết quả tham chiếu khi benchmark; cần xác nhận query plan thực tế là exact scan. Không dùng cách này cho truy vấn production thông thường nếu mục tiêu là tận dụng ANN index.

### 10.2. Đo recall và độ trễ

Với tập kết quả exact `E_K` và tập kết quả ANN `A_K`, có thể tính:

\[
Recall@K=\frac{|A_K\cap E_K|}{|E_K|}
\]

Ví dụ exact search trả 10 ID, HNSW trả 9 ID trùng với exact top 10, thì Recall@10 là 0,9. Đây là phép đo mức độ ANN giữ lại các hàng xóm exact trong top K.

Ngoài recall, cần đo:

- P50 và P95 latency của truy vấn.
- Throughput dưới concurrency đại diện.
- Kích thước index và RAM working set.
- Thời gian tạo index và tài nguyên CPU/RAM khi build.
- Tốc độ insert/upsert và ảnh hưởng đến workload ghi.
- Empty-result rate hoặc số kết quả thiếu khi có metadata filter.
- Chất lượng RAG cuối cùng, chẳng hạn citation correctness và answer groundedness.

### 10.3. Kiểm tra query plan

Sử dụng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

Kiểm tra PostgreSQL có dùng index dự kiến không, số hàng được quét, buffer hit/read và thời gian thực thi. Nếu planner chọn sequential scan, điều đó không nhất thiết là lỗi: với bảng nhỏ hoặc filter chọn lọc, exact scan có thể rẻ hơn ANN index.

## 11. Cách chọn trong các tình huống thực tế

| Tình huống | Lựa chọn nên thử trước | Lý do và điều cần đo |
|---|---|---|
| Prototype, dataset nhỏ, cần kết quả chuẩn | `NONE` | Đơn giản, exact recall; đo xem latency có đáp ứng không |
| Cần ground truth để đánh giá ANN | `NONE` hoặc exact query | Làm tập kết quả tham chiếu cho Recall@K |
| Ứng dụng truy vấn nhiều, cần latency thấp và recall cao | HNSW | Thường có trade-off tốc độ/recall tốt; đo memory và build time |
| Dataset lớn, ít thay đổi, muốn index build nhẹ hơn | IVFFlat | Dùng ít memory/build nhanh hơn trong nhiều trường hợp; cần dữ liệu để train và tuning lists/probes |
| Metadata filter rất chọn lọc hoặc multi-tenant | Exact + B-tree, partitioning hoặc ANN iterative scan | Tránh ANN scan quá ít ứng viên trước khi filter |
| Workload ghi liên tục | Benchmark HNSW và IVFFlat cùng tốc độ insert/update | HNSW có chi phí cập nhật đồ thị; IVFFlat cần theo dõi phân bố cụm |
| Recall là yêu cầu bắt buộc | Exact search hoặc ANN với recall đã được chứng minh bằng benchmark | Không dùng ANN mặc định nếu chưa định lượng mức bỏ sót chấp nhận được |

Đây là điểm bắt đầu, không phải quy tắc chọn index theo số hàng cố định. Cấu hình tốt phụ thuộc kích thước vector, phân bố embedding, phần cứng, concurrency, filter và yêu cầu chất lượng của ứng dụng.

## 12. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chọn metric khác với metric dùng trong đánh giá | Top K và threshold không còn tương ứng với bộ đánh giá | Đồng bộ metric giữa offline evaluation và production |
| Tạo index sai operator class | PostgreSQL không dùng được index cho toán tử truy vấn | Dùng `vector_cosine_ops`, `vector_l2_ops` hoặc `vector_ip_ops` tương ứng |
| Dùng inner product với vector chưa chuẩn hóa mà nghĩ nó tương đương cosine | Thứ hạng có thể thay đổi do magnitude | Xác minh normalization và hợp đồng model |
| Tạo IVFFlat trước khi có dữ liệu | Phân cụm không đại diện cho phân bố vector | Nạp dữ liệu đại diện rồi tạo index |
| Chọn `lists` hoặc `probes` theo công thức mà không benchmark | Recall hoặc latency không đạt yêu cầu | Dùng heuristic làm điểm bắt đầu rồi đo |
| Tăng `ef_search`/`probes` quá cao | Truy vấn chậm và tốn CPU | Chọn theo mức recall mục tiêu và phân vị latency |
| Quên filter làm giảm số kết quả ANN | Truy vấn trả ít hơn `topK` | Điều chỉnh iterative scans, index filter hoặc partitioning |
| Nghĩ Spring AI mặc định exact search | Thực tế `PgVectorStore` mặc định HNSW | Kiểm tra `index-type` và schema index thực tế |
| Đổi dimensions nhưng giữ nguyên cột/index cũ | Lỗi khi ghi hoặc tìm kiếm vector | Tạo lại schema/index và re-embed theo dimensions mới |
| Tạo nhiều index không cần thiết | Tốn dung lượng và tăng chi phí ghi | Chỉ tạo index cho metric và workload thực sự dùng |

## 13. Checklist trước khi triển khai PGvector index

- [ ] Đã xác nhận embedding model và metric phù hợp.
- [ ] Query embedding và document embedding dùng cùng model, dimensions và cách chuẩn hóa.
- [ ] Đã chọn exact, HNSW hoặc IVFFlat theo yêu cầu recall/latency.
- [ ] Operator class của index khớp với distance operator.
- [ ] Nếu dùng IVFFlat, bảng đã có đủ dữ liệu đại diện trước khi tạo index.
- [ ] Đã thử `m`, `ef_construction`, `ef_search` hoặc `lists`, `probes` bằng benchmark.
- [ ] Đã kiểm tra tác động của metadata filter và tenant distribution đến recall.
- [ ] Đã cân nhắc iterative scans, partial indexes hoặc partitioning khi filter chọn lọc.
- [ ] Đã so sánh ANN top K với exact top K trên tập truy vấn tham chiếu.
- [ ] Đã đo P50/P95 latency, throughput, index size, build time và write overhead.
- [ ] Đã dùng `EXPLAIN (ANALYZE, BUFFERS)` để xác nhận query plan.
- [ ] Đã xác định quy trình tạo lại index khi đổi metric, dimensions hoặc embedding model.
- [ ] Đã kiểm soát migration và thời điểm tạo index trong môi trường production.

Chọn phép đo đúng bảo đảm vector được xếp hạng theo quan hệ phù hợp với embedding model. Chọn index đúng giúp cân bằng recall, độ trễ, bộ nhớ và chi phí cập nhật. Với PGvector, nên giữ exact search làm chuẩn đo, bắt đầu HNSW cho workload truy vấn cần recall tốt, cân nhắc IVFFlat khi build time/bộ nhớ là ràng buộc, rồi điều chỉnh bằng dữ liệu benchmark và query plan thực tế.

## 14. Tài liệu tham khảo

- [Spring AI 2.1.0 — PGvector Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): cấu hình `index-type`, `distance-type`, dimensions, auto-configuration và builder của `PgVectorStore`.
- [pgvector — README chính thức](https://github.com/pgvector/pgvector): exact/approximate search, toán tử khoảng cách, HNSW, IVFFlat, filtering, iterative scans và benchmark recall.
- [pgvector — HNSW index options](https://github.com/pgvector/pgvector#hnsw): `m`, `ef_construction`, `ef_search` và trade-off khi tuning.
- [pgvector — IVFFlat index options](https://github.com/pgvector/pgvector#ivfflat): `lists`, `probes`, yêu cầu dữ liệu trước khi tạo index và cách cải thiện recall.
- [pgvector — Filtering và multitenancy](https://github.com/pgvector/pgvector#filtering): tác động của filter sau ANN scan, iterative scans, partial index và partitioning.
