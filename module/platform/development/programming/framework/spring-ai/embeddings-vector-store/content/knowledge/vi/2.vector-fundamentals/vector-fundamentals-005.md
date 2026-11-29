# Tìm láng giềng gần nhất chính xác và gần đúng: k-NN và ANN

Khi ứng dụng cần tìm những đoạn nội dung gần với câu hỏi, vector store phải so sánh vector truy vấn với các vector đã lưu và chọn ra một số kết quả gần nhất. Công việc đó thường được gọi là tìm láng giềng gần nhất (*nearest neighbor search*). Với yêu cầu lấy `k` kết quả, ta gọi là truy vấn *k-nearest neighbors* (k-NN).

Có hai cách thực hiện chính. Tìm kiếm chính xác (*exact nearest neighbor search*) xét đầy đủ các vector phù hợp để bảo đảm kết quả đứng đầu thực sự là `k` láng giềng gần nhất theo metric đã chọn. Tìm kiếm láng giềng gần đúng (*Approximate Nearest Neighbor - ANN*) dùng cấu trúc chỉ mục và chiến lược thăm dò để tìm nhanh một tập ứng viên nhỏ hơn; đổi lại, kết quả có thể bỏ sót một vài láng giềng gần nhất thực sự.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, việc hiểu hai cách tìm kiếm này giúp bạn chọn cấu hình PGvector phù hợp với quy mô dữ liệu, độ trễ, yêu cầu chất lượng và chi phí vận hành. `EmbeddingModel` tạo vector biểu diễn nội dung và câu hỏi; `VectorStore` cung cấp thao tác lưu và tìm kiếm; PGvector thực hiện truy vấn trên PostgreSQL bằng phép toán vector và các chỉ mục tương ứng.

## 1. k-NN là bài toán, exact và ANN là cách giải

Giả sử kho dữ liệu có các vector `x₁, x₂, ..., xₙ`, và câu hỏi đã được chuyển thành vector truy vấn `q`. Hệ thống chọn `k` vector có khoảng cách nhỏ nhất đến `q`, theo một metric đã xác định.

```text
                    vector truy vấn q
                           *
                         / | \
                        /  |  \
             x7 *      * x2   * x9
                  \   /          \
                   * x4            * x5

        k-NN trả về k vector có khoảng cách nhỏ nhất đến q.
```

Ví dụ, một hệ thống có một triệu chunk tài liệu. Khi người dùng hỏi “cách cấu hình kết nối PostgreSQL”, ứng dụng tạo embedding cho câu hỏi. Truy vấn k-NN tìm `k = 5` chunk gần nhất theo metric được cấu hình, rồi trả nội dung và metadata để ứng dụng xử lý tiếp.

**k-NN mô tả kết quả cần tìm:** `k` láng giềng gần nhất. Bản thân thuật ngữ này không khẳng định hệ thống đang dùng tìm kiếm chính xác hay gần đúng. Exact k-NN và ANN đều phục vụ truy vấn láng giềng gần nhất, nhưng có cam kết khác nhau về độ chính xác.

### 1.1. Tìm kiếm chính xác

Với cách đơn giản nhất, hệ thống tính khoảng cách từ `q` đến từng vector trong tập dữ liệu, sau đó chọn `k` kết quả có khoảng cách nhỏ nhất. Đây thường được gọi là tìm kiếm vét cạn (*brute-force search*) hoặc tìm kiếm chính xác bằng quét tuần tự (*exact flat search*).

Quy trình khái quát:

1. Lấy các bản ghi thỏa điều kiện lọc.
2. Tính `d(q, xᵢ)` cho từng vector trong tập đó.
3. Sắp xếp hoặc duy trì một cấu trúc chọn ra `k` khoảng cách nhỏ nhất.
4. Trả về các bản ghi tương ứng.

Nếu có `N` vector, mỗi vector có `d` chiều, phần tính khoảng cách có chi phí xấp xỉ `O(N × d)`. Chi phí chọn và sắp xếp kết quả cũng phụ thuộc vào cách triển khai. Khi dữ liệu tăng lớn, việc tính khoảng cách với mọi vector cho mỗi truy vấn có thể tốn CPU, băng thông bộ nhớ và thời gian.

Ưu điểm của exact search là kết quả có thể dùng làm chuẩn đối chiếu: với cùng dữ liệu, vector truy vấn, metric và bộ lọc, hệ thống có thể xác định chính xác những láng giềng gần nhất. Nó đặc biệt hữu ích khi dữ liệu còn nhỏ, khi cần độ chính xác cao, hoặc khi xây dựng bộ kết quả chuẩn để đo ANN.

### 1.2. Tìm kiếm gần đúng (ANN)

ANN xây dựng một cấu trúc chỉ mục để tránh phải so sánh truy vấn với toàn bộ vector. Tùy thuật toán, hệ thống có thể đi qua một đồ thị các vector lân cận, hoặc chọn một số cụm có khả năng chứa kết quả rồi chỉ tìm trong các cụm đó.

ANN thường giảm số vector cần kiểm tra và cải thiện thời gian truy vấn khi dữ liệu lớn. Tuy nhiên, thuật toán có thể không thăm đến vùng chứa một láng giềng gần nhất thực sự. Vì thế, tập kết quả trả về có thể khác tập exact k-NN.

ANN là một phép đánh đổi có thể điều chỉnh. Tăng số ứng viên được thăm dò thường cải thiện khả năng tìm đúng, nhưng làm tăng độ trễ và tài nguyên. Giảm lượng thăm dò thường nhanh hơn, nhưng có thể bỏ sót nhiều kết quả hơn. Không có một cấu hình tối ưu cho mọi dữ liệu và mọi loại truy vấn.

## 2. So sánh exact k-NN và ANN

| Tiêu chí | Exact k-NN | ANN |
|---|---|---|
| Kết quả | Tìm đúng `k` láng giềng gần nhất trong tập dữ liệu thỏa điều kiện. | Tìm các láng giềng gần đúng; có thể bỏ sót một số kết quả exact. |
| Cách tìm | Thường tính khoảng cách trên toàn bộ vector ứng viên. | Dùng chỉ mục và chiến lược thăm dò để giảm số vector cần xét. |
| Độ trễ | Có thể tăng mạnh theo số lượng vector và số chiều. | Thường thấp hơn ở quy mô lớn nếu chỉ mục và tham số được cấu hình phù hợp. |
| Tài nguyên | Tốn công tính khoảng cách và đọc dữ liệu cho mỗi truy vấn; không cần chỉ mục ANN. | Tốn dung lượng chỉ mục, chi phí xây dựng/cập nhật và tài nguyên thăm dò. |
| Độ đầy đủ kết quả | Có thể làm chuẩn đối chiếu cho cùng metric và filter. | Được đánh giá bằng mức độ gần với tập kết quả exact. |
| Trường hợp phù hợp | Dữ liệu nhỏ, yêu cầu chính xác cao, kiểm thử và tạo ground truth. | Dữ liệu lớn, lưu lượng truy vấn cao, cần cân bằng recall và độ trễ. |

Không nên quyết định chỉ dựa trên số lượng bản ghi. Số chiều embedding, tốc độ cập nhật, độ chọn lọc của filter, phần cứng, số truy vấn đồng thời và mức độ chấp nhận bỏ sót đều ảnh hưởng đến lựa chọn. Một tập dữ liệu vài chục nghìn vector có thể vẫn cần ANN nếu độ trễ rất chặt; một tập lớn hơn có thể dùng exact search nếu truy vấn ít và yêu cầu chất lượng cao.

## 3. Hai cấu trúc ANN thường gặp trong PGvector

PGvector hỗ trợ tìm kiếm chính xác theo mặc định và cung cấp các chỉ mục ANN như HNSW và IVFFlat. Việc tạo chỉ mục ANN cho phép PostgreSQL dùng chiến lược tìm kiếm gần đúng khi truy vấn có dạng phù hợp và query planner chọn chỉ mục đó.

### 3.1. HNSW: tìm kiếm trên đồ thị nhiều tầng

HNSW (*Hierarchical Navigable Small World*) tổ chức vector thành một đồ thị có liên kết giữa các điểm lân cận. Đồ thị có nhiều tầng: tầng trên thưa hơn để di chuyển nhanh qua các vùng lớn; các tầng dưới dày hơn để tinh chỉnh việc tìm kiếm quanh khu vực có khả năng chứa kết quả.

Khi truy vấn, thuật toán bắt đầu từ một điểm vào ở tầng cao, di chuyển đến các điểm có khoảng cách tốt hơn, rồi đi xuống các tầng thấp hơn để tìm các ứng viên gần truy vấn. Cấu trúc đồ thị giúp giảm lượng vector cần kiểm tra so với quét toàn bộ.

Các tham số thường gặp:

- `m`: số liên kết tối đa được duy trì cho một nút ở các tầng của đồ thị. Giá trị lớn hơn có thể cải thiện khả năng kết nối và recall, nhưng tăng dung lượng chỉ mục và chi phí xây dựng.
- `ef_construction`: độ rộng tập ứng viên được xem xét khi xây dựng chỉ mục. Giá trị lớn hơn thường tạo đồ thị chất lượng hơn nhưng làm quá trình tạo chỉ mục chậm hơn.
- `ef_search`: độ rộng tập ứng viên được xem xét khi truy vấn. Tăng giá trị này thường cải thiện recall và làm truy vấn tốn thời gian hơn.

Ví dụ tạo chỉ mục HNSW cho cosine distance:

```sql
CREATE INDEX documents_embedding_hnsw
ON documents
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

Điều chỉnh độ rộng tìm kiếm cho một transaction:

```sql
BEGIN;

SET LOCAL hnsw.ef_search = 100;

SELECT id, content,
       1 - (embedding <=> '[0.12, 0.34, 0.56]'::vector) AS cosine_similarity
FROM documents
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

COMMIT;
```

Các con số trong ví dụ chỉ là điểm bắt đầu để thử nghiệm. Chọn `m`, `ef_construction` và `ef_search` dựa trên recall, độ trễ, kích thước chỉ mục và thời gian nạp dữ liệu của hệ thống thực tế.

HNSW thường cho chất lượng truy xuất tốt và độ trễ thấp khi được điều chỉnh phù hợp, nhưng quá trình xây dựng có thể tốn thời gian và bộ nhớ. Chỉ mục cũng cần được lưu trữ, sao lưu và tính đến trong kế hoạch triển khai database.

### 3.2. IVFFlat: phân cụm rồi tìm trong các cụm được chọn

IVFFlat (*Inverted File with Flat vectors*) chia tập vector thành các cụm dựa trên tâm cụm. Khi truy vấn, hệ thống tìm những tâm cụm gần vector truy vấn nhất, sau đó tính khoảng cách với vector trong một số cụm được chọn.

Các tham số thường gặp:

- `lists`: số cụm được tạo khi xây dựng chỉ mục. Quá ít cụm khiến mỗi cụm chứa nhiều vector và giảm lợi ích của việc giới hạn vùng tìm kiếm; quá nhiều cụm có thể khiến việc chọn cụm khó hiệu quả hoặc bỏ sót kết quả.
- `probes`: số cụm được thăm dò khi truy vấn. Tăng số cụm thăm dò thường cải thiện recall nhưng làm tăng số vector phải kiểm tra.

Ví dụ tạo chỉ mục IVFFlat cho cosine distance:

```sql
CREATE INDEX documents_embedding_ivfflat
ON documents
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

Điều chỉnh số cụm được thăm dò:

```sql
BEGIN;

SET LOCAL ivfflat.probes = 10;

SELECT id, content
FROM documents
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

COMMIT;
```

IVFFlat cần dữ liệu đại diện để hình thành các cụm có ý nghĩa. Vì vậy, nên nạp một lượng dữ liệu phù hợp trước khi tạo chỉ mục và kiểm tra lại chất lượng khi phân bố dữ liệu thay đổi đáng kể. Nếu dữ liệu quá ít hoặc không đại diện, cấu trúc cụm có thể không giúp ích cho truy vấn.

IVFFlat thường có chi phí bộ nhớ và xây dựng thấp hơn HNSW trong nhiều tình huống, nhưng chất lượng và tốc độ phụ thuộc đáng kể vào số cụm, số cụm thăm dò và phân bố dữ liệu. Cần đo trên workload thật trước khi chọn.

### 3.3. HNSW và IVFFlat khác nhau thế nào?

| Tiêu chí | HNSW | IVFFlat |
|---|---|---|
| Cấu trúc | Đồ thị lân cận nhiều tầng. | Các cụm vector và danh sách vector trong từng cụm. |
| Cách truy vấn | Duyệt đồ thị để mở rộng tập ứng viên gần truy vấn. | Chọn một số cụm gần tâm truy vấn rồi tìm trong các cụm đó. |
| Tham số truy vấn chính | `ef_search`. | `probes`. |
| Tham số xây dựng chính | `m`, `ef_construction`. | `lists`. |
| Dữ liệu khi tạo chỉ mục | Không cần bước huấn luyện cụm trước. | Cần dữ liệu phù hợp để tạo các cụm. |
| Đánh đổi thường gặp | Tốn bộ nhớ và thời gian xây dựng hơn; có thể đạt recall cao với cấu hình phù hợp. | Có thể nhẹ hơn khi xây dựng; recall phụ thuộc mạnh vào phân cụm và số cụm thăm dò. |

Đây là xu hướng thường gặp, không phải bảo đảm cho mọi workload. Benchmark trên cùng dữ liệu, cùng metric và cùng tập truy vấn mới cho thấy cấu trúc nào phù hợp.

## 4. Metric và toán tử khoảng cách phải nhất quán

Chỉ mục ANN cần dùng operator class phù hợp với metric truy vấn. Với kiểu `vector` của PGvector, các toán tử thường dùng là:

| Toán tử | Phép đo | Operator class tương ứng |
|---|---|---|
| `<->` | Khoảng cách Euclidean (L2). | `vector_l2_ops` |
| `<#>` | Negative inner product. | `vector_ip_ops` |
| `<=>` | Cosine distance. | `vector_cosine_ops` |
| `<+>` | Khoảng cách Manhattan (L1). | `vector_l1_ops` |

Toán tử `<#>` trả về giá trị âm của inner product để có thể sắp xếp tăng dần theo thứ tự tốt nhất. Vì thế, hãy đọc đúng ý nghĩa toán tử khi diễn giải score.

Ví dụ tạo chỉ mục HNSW theo L2:

```sql
CREATE INDEX documents_embedding_l2_hnsw
ON documents
USING hnsw (embedding vector_l2_ops);
```

Ví dụ truy vấn theo L2:

```sql
SELECT id, content
FROM documents
ORDER BY embedding <-> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

Nếu embedding model và hệ thống được thiết kế để dùng cosine distance, chỉ mục và truy vấn phải cùng dùng cosine. Khi đổi metric, cần đánh giá lại chất lượng và cấu hình index tương ứng. Không so sánh trực tiếp score giữa các metric hoặc giữa các model khác nhau như thể chúng có cùng thang đo.

## 5. Exact search và ANN trong PGvector

Ví dụ bảng lưu embedding ba chiều để minh họa SQL. Trong ứng dụng thật, thay `vector(3)` bằng số chiều do embedding model đang dùng trả về.

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE documents (
    id bigserial PRIMARY KEY,
    content text NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(3) NOT NULL
);

INSERT INTO documents (content, metadata, embedding)
VALUES
    ('Cấu hình PostgreSQL cho ứng dụng', '{"tenantId":"tenant-a"}', '[0.10, 0.20, 0.30]'),
    ('Tìm kiếm vector bằng PGvector', '{"tenantId":"tenant-a"}', '[0.12, 0.25, 0.35]'),
    ('Thiết kế giao diện người dùng', '{"tenantId":"tenant-b"}', '[0.80, 0.70, 0.60]');
```

### 5.1. Truy vấn exact làm đường chuẩn

Khi chưa có chỉ mục ANN phù hợp, PostgreSQL có thể tính khoảng cách trên toàn bộ các vector thỏa điều kiện. Để có một đường chuẩn rõ ràng khi benchmark, có thể dùng một bản dữ liệu tham chiếu không có chỉ mục ANN. Nếu đang thử trên bảng đã có chỉ mục, có thể tắt index scan trong transaction và kiểm tra kế hoạch thực thi để xác nhận truy vấn dùng quét tuần tự.

```sql
BEGIN;

SET LOCAL enable_indexscan = off;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content,
       embedding <=> '[0.11, 0.21, 0.31]'::vector AS distance
FROM documents
WHERE metadata @> '{"tenantId":"tenant-a"}'::jsonb
ORDER BY embedding <=> '[0.11, 0.21, 0.31]'::vector
LIMIT 5;

COMMIT;
```

`EXPLAIN (ANALYZE, BUFFERS)` giúp kiểm tra PostgreSQL đã thực hiện kế hoạch nào và đọc bao nhiêu buffer. Cần xem kết quả `EXPLAIN`; đừng mặc định rằng chỉ vì đã chạy câu SQL nên chắc chắn đang đo exact search. Cách tắt index scan là kỹ thuật benchmark, không phải cấu hình mặc định để vận hành ứng dụng.

### 5.2. Tạo chỉ mục ANN và giữ dạng truy vấn phù hợp

Ví dụ tạo chỉ mục HNSW theo cosine:

```sql
CREATE INDEX IF NOT EXISTS documents_embedding_hnsw
ON documents
USING hnsw (embedding vector_cosine_ops);
```

Truy vấn nên sắp xếp trực tiếp theo toán tử khoảng cách và giới hạn số kết quả:

```sql
SELECT id, content,
       1 - (embedding <=> '[0.11, 0.21, 0.31]'::vector) AS cosine_similarity
FROM documents
ORDER BY embedding <=> '[0.11, 0.21, 0.31]'::vector
LIMIT 5;
```

Phần `ORDER BY` dùng biểu thức khoảng cách tăng dần để phù hợp với chỉ mục. Nếu viết lại thành `ORDER BY 1 - (embedding <=> query_vector) DESC`, query planner có thể không nhận diện được mẫu truy vấn mà chỉ mục vector hỗ trợ. Hãy kiểm tra kế hoạch thực thi sau khi tạo index.

Sự tồn tại của chỉ mục ANN không có nghĩa mọi truy vấn đều tự động dùng chỉ mục. PostgreSQL có thể chọn kế hoạch khác tùy kích thước bảng, filter, thống kê và chi phí ước lượng. Dạng biểu thức, operator class và metric cũng phải tương thích với chỉ mục.

## 6. ANN kết hợp metadata filter

Trong ứng dụng thực tế, truy vấn thường chỉ được phép tìm trong một phạm vi dữ liệu, ví dụ tenant, loại tài liệu, ngôn ngữ hoặc phiên bản. Filter làm thay đổi tập vector hợp lệ và ảnh hưởng đến cả chất lượng lẫn tốc độ tìm kiếm.

Ví dụ:

```sql
SELECT id, content
FROM documents
WHERE metadata @> '{"tenantId":"tenant-a"}'::jsonb
ORDER BY embedding <=> '[0.11, 0.21, 0.31]'::vector
LIMIT 5;
```

Với một số kế hoạch ANN, hệ thống tìm một tập ứng viên gần truy vấn trước rồi mới áp dụng điều kiện lọc. Nếu chỉ một phần nhỏ ứng viên thuộc tenant được yêu cầu, kết quả cuối có thể ít hơn `LIMIT` hoặc bỏ sót một số láng giềng tốt nhất trong phạm vi tenant đó. Hiện tượng này đặc biệt đáng chú ý khi filter có độ chọn lọc cao.

Các hướng xử lý cần cân nhắc:

- Đo recall và số lượng kết quả sau filter bằng các truy vấn đại diện.
- Tăng lượng thăm dò của ANN hoặc over-fetch ứng viên, rồi áp dụng filter và chọn lại kết quả; cách này có thể tăng chi phí và không tự bảo đảm tìm đủ.
- Với tập dữ liệu được phân tách ổn định, cân nhắc partition hoặc partial index để giới hạn vùng tìm kiếm ngay từ đầu.
- Kiểm tra các tính năng iterative index scan của phiên bản PGvector đang triển khai; khả năng và cấu hình phụ thuộc phiên bản.
- Với điều kiện rất chọn lọc hoặc tập dữ liệu nhỏ sau filter, so sánh với exact scan trên tập đã lọc.

Điều kiện tenant và quyền truy cập phải được tạo từ danh tính đã xác thực ở phía server. Không cho phép client tự quyết định tenant filter để truy xuất dữ liệu của người khác. Chất lượng ANN không thay thế kiểm soát phân quyền.

## 7. Đo chất lượng ANN bằng Recall@K

Để biết ANN có bỏ sót kết quả đáng kể hay không, cần so sánh với exact k-NN trên cùng dữ liệu và cùng truy vấn. Tập exact kết quả đóng vai trò ground truth cho phép đo độ gần của ANN.

Gọi:

- `E_K`: tập `K` kết quả từ exact search.
- `A_K`: tập `K` kết quả từ ANN.

Recall@K của ANN so với exact search được tính:

\[
\operatorname{Recall@K} = \frac{|A_K \cap E_K|}{K}
\]

Ví dụ, exact search trả về 10 ID: `{A, B, C, D, E, F, G, H, I, J}`. ANN trả về `{A, B, C, E, F, H, K, L, M, N}`. Có 6 ID trùng nhau, nên Recall@10 bằng `6/10 = 0.6`, tức 60% theo cách đo tập hợp này.

Recall@K trong phép so sánh này đo mức ANN tái hiện kết quả exact; nó khác với việc đánh giá các đoạn có thực sự hữu ích cho người dùng hay không. Một hệ thống có thể đạt recall cao so với exact nhưng cả hai cùng trả về nội dung không liên quan nếu embedding, chunking hoặc dữ liệu nguồn kém chất lượng.

### 7.1. Quy trình benchmark có thể lặp lại

1. Chuẩn bị một tập dữ liệu cố định, đã nạp embedding và metadata.
2. Tạo tập truy vấn đại diện, lưu nguyên vector truy vấn hoặc bảo đảm dùng cùng một `EmbeddingModel` và phiên bản cho mọi lần chạy.
3. Chạy exact search với cùng metric, filter và K để tạo ground truth.
4. Chạy ANN với các cấu hình index và tham số khác nhau.
5. Tính Recall@K, đồng thời đo latency trung vị và p95, throughput, bộ nhớ chỉ mục và thời gian xây dựng.
6. Lặp lại với các mức filter khác nhau, bao gồm cả filter chọn lọc cao.
7. Ghi lại phiên bản PostgreSQL/PGvector, model embedding, dimension, metric, dữ liệu, cấu hình index và tham số truy vấn.

Khi so sánh, cần giữ cố định các điều kiện khác. Nếu thay model embedding giữa hai lần chạy, kết quả có thể khác do vector thay đổi chứ không phải do thuật toán ANN. Nếu filter hoặc tập dữ liệu thay đổi, ground truth cũ cũng không còn phù hợp.

### 7.2. Những chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Recall@K so với exact | Tỷ lệ kết quả ANN trùng với exact top K. | Đo mức bỏ sót do ANN. |
| Latency p50 / p95 | Thời gian phản hồi ở trung vị và nhóm truy vấn chậm. | Kiểm tra trải nghiệm thực tế và các đuôi độ trễ. |
| Throughput | Số truy vấn xử lý trong một đơn vị thời gian. | Đánh giá khả năng phục vụ tải đồng thời. |
| Index size | Dung lượng chỉ mục. | Ước lượng bộ nhớ và chi phí lưu trữ. |
| Build time | Thời gian tạo hoặc tái tạo chỉ mục. | Đánh giá chi phí triển khai và cập nhật dữ liệu. |
| Ingestion/update cost | Chi phí thêm, xóa hoặc thay đổi vector. | Đánh giá mức phù hợp với dữ liệu cập nhật thường xuyên. |
| Filtered recall | Recall trên các truy vấn có filter. | Phát hiện việc ANN bỏ sót kết quả trong phạm vi dữ liệu được phép. |

Nên so sánh nhiều điểm cấu hình thay vì chọn một điểm duy nhất. Ví dụ, vẽ hoặc lập bảng Recall@K theo latency p95 để nhìn thấy đường đánh đổi. Chọn điểm đáp ứng yêu cầu chất lượng và ngân sách độ trễ của sản phẩm.

## 8. Kết nối khái niệm với Spring AI VectorStore

Trong Spring AI, ứng dụng thường gửi câu hỏi và các tham số tìm kiếm qua abstraction `VectorStore`. Backend được cấu hình sẽ thực hiện embedding truy vấn (theo cách tích hợp của nó) và truy vấn kho vector.

Ví dụ:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Đoạn mã thể hiện yêu cầu tìm tối đa năm tài liệu tương tự qua abstraction. Nó không trực tiếp chọn exact hay ANN. Với PGvector, cách tìm thực tế còn phụ thuộc vào index đã tạo, operator class, dạng truy vấn SQL do phiên bản tích hợp sinh ra và kế hoạch mà PostgreSQL chọn. Muốn xác nhận ANN đang được dùng, hãy kiểm tra truy vấn và `EXPLAIN (ANALYZE, BUFFERS)` ở database.

Điều này giúp giữ trách nhiệm rõ ràng: Spring AI cung cấp giao diện tích hợp cho ứng dụng; PGvector và PostgreSQL quyết định cách thực thi tìm kiếm ở tầng lưu trữ. Khi cần benchmark hoặc điều chỉnh HNSW/IVFFlat, bạn cần hiểu cấu hình database bên dưới abstraction.

## 9. Chọn exact hay ANN cho một hệ thống?

Hãy bắt đầu bằng yêu cầu sản phẩm và dữ liệu thực tế:

| Tình huống | Hướng bắt đầu | Lý do |
|---|---|---|
| Dữ liệu nhỏ, truy vấn ít | Exact search | Đơn giản, có kết quả chính xác và chưa cần chi phí xây dựng ANN index. |
| Cần bộ kết quả chuẩn để đánh giá | Exact search | Dùng làm ground truth khi đo Recall@K của ANN. |
| Dữ liệu lớn, cần độ trễ thấp | Benchmark ANN, thử HNSW và IVFFlat | Giảm lượng vector cần xét trong mỗi truy vấn. |
| Dữ liệu cập nhật liên tục | Benchmark cả chi phí ghi/cập nhật và tìm kiếm | Index có chi phí xây dựng, duy trì và cập nhật khác nhau. |
| Filter rất chọn lọc | So sánh exact sau filter với ANN có filter | ANN có thể thiếu kết quả sau khi lọc ứng viên. |
| Yêu cầu không được bỏ sót kết quả trong phạm vi truy vấn | Exact search hoặc thiết kế bảo đảm phù hợp | ANN thông thường không bảo đảm trả đủ exact top K. |

Một quy trình thực tế có thể bắt đầu bằng exact search để xác nhận embedding, dữ liệu và metric hoạt động đúng. Khi độ trễ hoặc tải trở thành vấn đề, hãy thêm ANN index, benchmark các tham số và xác định mức Recall@K tối thiểu có thể chấp nhận. Sau đó tiếp tục theo dõi recall, p95, kích thước index và chi phí cập nhật khi dữ liệu tăng.

## 10. Các lỗi thường gặp

- **Nghĩ rằng k-NN luôn là exact:** k-NN là bài toán lấy `k` láng giềng; thuật toán thực hiện có thể chính xác hoặc gần đúng. Hãy xác định cam kết của backend và index.
- **So sánh hai cấu hình trên hai bộ dữ liệu khác nhau:** ground truth không còn tương ứng. Cố định snapshot dữ liệu và vector truy vấn khi benchmark.
- **Dùng sai operator class:** index được tạo cho cosine nhưng truy vấn dùng L2. Chọn operator class khớp toán tử khoảng cách.
- **Viết biểu thức ORDER BY không phù hợp:** planner không nhận ra mẫu truy vấn hỗ trợ ANN. Sắp xếp trực tiếp theo toán tử khoảng cách tăng dần và kiểm tra kế hoạch thực thi.
- **Chọn `ef_search` hoặc `probes` quá thấp:** truy vấn nhanh nhưng recall thấp. Đo nhiều mức tham số thay vì chỉ quan sát latency.
- **Tạo IVFFlat khi dữ liệu chưa đại diện:** các cụm được hình thành không phản ánh phân bố dữ liệu. Tạo index sau khi có dữ liệu phù hợp và đánh giá lại khi phân bố thay đổi.
- **Bỏ qua filter:** kết quả ANN có thể thiếu sau khi áp dụng metadata filter. Đo riêng recall và số kết quả trong các trường hợp filter chọn lọc cao.
- **Đánh đồng Recall@K với chất lượng ngữ nghĩa:** recall so với exact chỉ đo độ giống của hai thuật toán. Cần thêm bộ truy vấn có nhãn để đánh giá mức liên quan với nhu cầu người dùng.
- **Không kiểm tra query plan:** có index không đồng nghĩa PostgreSQL đã dùng index. Kiểm tra `EXPLAIN (ANALYZE, BUFFERS)` với truy vấn thực tế.

## 11. Checklist tự đánh giá

- [ ] Giải thích được k-NN là bài toán lấy `k` láng giềng gần nhất.
- [ ] Phân biệt được exact search và ANN về cách tìm, cam kết kết quả và chi phí.
- [ ] Giải thích được vì sao exact search phù hợp để tạo ground truth.
- [ ] Mô tả được cách HNSW dùng đồ thị nhiều tầng và vai trò của `m`, `ef_construction`, `ef_search`.
- [ ] Mô tả được cách IVFFlat dùng cụm và vai trò của `lists`, `probes`.
- [ ] Chọn đúng operator class cho L2, inner product hoặc cosine distance trong PGvector.
- [ ] Biết kiểm tra PostgreSQL có dùng chỉ mục ANN bằng `EXPLAIN (ANALYZE, BUFFERS)`.
- [ ] Tính được Recall@K khi so sánh kết quả ANN với exact top K.
- [ ] Đánh giá được ảnh hưởng của metadata filter lên số lượng và chất lượng kết quả ANN.
- [ ] Biết chọn cấu hình dựa trên recall, latency p95, throughput, dung lượng index và chi phí cập nhật.

Khi nắm được các nội dung này, bạn có thể đọc và điều chỉnh cấu hình tìm kiếm vector trong PGvector, giải thích sự khác biệt giữa kết quả exact và ANN, và đưa ra quyết định dựa trên số liệu khi tích hợp `VectorStore` trong ứng dụng Spring AI.
