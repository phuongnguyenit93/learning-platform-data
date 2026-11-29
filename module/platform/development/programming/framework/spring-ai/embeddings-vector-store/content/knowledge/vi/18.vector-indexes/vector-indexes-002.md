# Cơ chế tìm kiếm toàn bộ tập vector và vai trò của đường chuẩn chính xác

Khi một ứng dụng Spring AI tìm kiếm trong vector store, hệ thống có thể tính khoảng cách với toàn bộ vector đủ điều kiện hoặc dùng chỉ mục gần đúng để nhanh chóng chọn một tập ứng viên. Cách thứ nhất thường được gọi là tìm kiếm láng giềng gần nhất chính xác (exact nearest-neighbor search); cách thứ hai là tìm kiếm láng giềng gần nhất xấp xỉ (approximate nearest-neighbor search, ANN).

Tìm kiếm chính xác có vai trò quan trọng vì nó cung cấp đường chuẩn (baseline) để đánh giá chất lượng của HNSW, IVFFlat hoặc các chỉ mục ANN khác. Khi biết top K chính xác theo cùng embedding, metric và filter, đội phát triển có thể đo được ANN đã tìm lại bao nhiêu kết quả đúng, đổi lại bao nhiêu độ trễ và tài nguyên. Baseline chính xác cũng giúp phân biệt lỗi do embedding/corpus với lỗi do chỉ mục tìm kiếm.

## 1. Tìm kiếm toàn bộ tập vector là gì?

Tìm kiếm toàn bộ tập vector (exhaustive search) tính khoảng cách từ vector truy vấn tới mọi vector trong tập dữ liệu đủ điều kiện, sau đó sắp xếp theo metric và chọn K kết quả gần nhất.

Giả sử:

- \(D\) là tập document có vector đã được lưu.
- \(F(d)\) là điều kiện lọc; nếu không có filter thì mọi document đều đủ điều kiện.
- \(q\) là vector truy vấn.
- \(dist(q,d)\) là khoảng cách giữa query vector và vector của document.
- \(K\) là số kết quả cần lấy.

Tập kết quả chính xác là:

\[
R_{exact} = TopK_{d \in D,\ F(d)=true}\big(dist(q,d)\big)
\]

Với distance, giá trị nhỏ hơn thường biểu thị gần hơn. Với inner product, cách biểu diễn score có thể là negative inner product để vẫn sắp xếp tăng dần. Điều quan trọng là phải dùng cùng metric và cùng quy ước sắp xếp khi so sánh hai phương pháp.

Exhaustive search không bỏ qua vector nào trong tập đủ điều kiện. Vì vậy, với dữ liệu, vector và metric cố định, nó tạo ra tập láng giềng gần nhất chính xác theo định nghĩa toán học của metric đó.

### 1.1. Exact search không có nghĩa là câu trả lời ngữ nghĩa luôn đúng

Exact chỉ mô tả cách tìm láng giềng trong không gian vector. Nó không khẳng định:

- Embedding model đã biểu diễn đúng ý nghĩa của tài liệu.
- Chunking đã giữ đủ ngữ cảnh.
- Tài liệu trong corpus còn hiệu lực hoặc chính xác.
- Metric được chọn phù hợp với model.
- Metadata filter phản ánh đúng quyền và phạm vi dữ liệu.
- Top K chứa đủ bằng chứng để trả lời câu hỏi.

Nếu embedding model xếp một tài liệu không liên quan ở vị trí gần nhất, exact search vẫn trả nó về đúng theo vector và metric. Do đó, baseline exact giúp cô lập chất lượng tìm kiếm trong không gian vector; đánh giá semantic relevance vẫn cần tập truy vấn có nhãn và kiểm tra nội dung.

## 2. Exact search và ANN khác nhau thế nào?

| Tiêu chí | Exact / exhaustive search | Approximate nearest-neighbor search |
|---|---|---|
| Tập vector được xét | Toàn bộ vector đủ điều kiện | Một phần không gian vector được index khám phá |
| Kết quả | Top K chính xác theo metric và tập lọc | Top K xấp xỉ; có thể bỏ sót láng giềng thực sự |
| Recall so với ground truth | 100% theo cùng định nghĩa, trừ vấn đề dữ liệu/tie | Thường thấp hơn hoặc bằng 100% |
| Độ trễ khi corpus lớn | Thường tăng theo số vector | Thường thấp hơn khi index được cấu hình phù hợp |
| Tài nguyên | Tính khoảng cách trên nhiều vector; có thể tận dụng parallel scan | Tốn bộ nhớ và chi phí xây dựng/bảo trì index |
| Vai trò | Baseline, corpus nhỏ, truy vấn có filter rất chọn lọc | Truy xuất quy mô lớn cần cân bằng tốc độ và recall |

ANN đánh đổi một phần recall để giảm số vector cần xem xét. Đây là một lựa chọn hiệu năng, không phải thay đổi embedding model. Với cùng một query vector và cùng metric, exact search cho biết kết quả chuẩn mà ANN cần cố gắng tái tạo.

~~~mermaid
flowchart TD
    A[Query embedding] --> B{Chiến lược tìm kiếm}
    B -->|Exact| C[Quét toàn bộ vector đủ điều kiện]
    C --> D[Tính distance cho từng vector]
    D --> E[Chọn top K chính xác]
    B -->|ANN| F[Đi qua cấu trúc index]
    F --> G[Khám phá tập candidate]
    G --> H[Đánh giá candidate và chọn top K]
    E --> I[Ground truth]
    H --> J[ANN results]
    I --> K[So sánh Recall@K / latency]
    J --> K
~~~

## 3. Vì sao cần đường chuẩn chính xác?

Một hệ thống vector search thường có nhiều tham số: embedding model, dimension, metric, chunk size, filter, HNSW search breadth hoặc IVFFlat probes. Nếu chỉ quan sát một vài kết quả bằng mắt, rất khó biết thay đổi index có làm mất các láng giềng quan trọng hay không.

Exact baseline giải quyết vấn đề đó bằng cách tạo ground truth cho cùng truy vấn và cùng tập document đủ điều kiện.

### 3.1. Đo recall của ANN

Gọi:

- \(G_K\) là tập K kết quả exact.
- \(A_K\) là tập kết quả ANN.

Nếu có ít nhất K document đủ điều kiện, Recall@K có thể tính:

\[
Recall@K = \frac{|A_K \cap G_K|}{|G_K|}
\]

Nếu số document đủ điều kiện nhỏ hơn K, mẫu số là số kết quả exact thực tế, tức \(\min(K, |D_F|)\). Khi so sánh, cần dùng cùng query, corpus snapshot, filter, vector và metric.

Ví dụ:

| Exact top 5 | ANN top 5 | Kết quả chung | Recall@5 |
|---|---|---:|---:|
| A, B, C, D, E | A, B, C, D, E | 5 | 100% |
| A, B, C, D, E | A, B, C, X, Y | 3 | 60% |
| A, B, C, D, E | B, D, X, Y, Z | 2 | 40% |

Recall@K đo mức ANN tìm lại các phần tử trong exact top K. Nó không đo trực tiếp việc nội dung có trả lời đúng câu hỏi hay không. Cần đánh giá thêm relevance, precision, MRR, nDCG hoặc chất lượng câu trả lời RAG.

### 3.2. Phân biệt lỗi embedding với lỗi index

Nếu exact search trả về kết quả không liên quan, nguyên nhân có thể nằm ở:

- Query embedding không đại diện tốt cho ý định.
- Document embedding bị ảnh hưởng bởi chunking hoặc text extraction.
- Embedding model/version của query và document không đồng nhất.
- Metric hoặc normalization không phù hợp.
- Corpus thiếu tài liệu hoặc metadata filter sai.

Nếu exact search trả về kết quả tốt nhưng ANN bỏ sót nhiều kết quả trong exact top K, cần xem lại index và tham số ANN như HNSW ef_search hoặc IVFFlat probes. Cách phân tách này tránh việc điều chỉnh chunking hoặc model để sửa một vấn đề thực chất nằm ở index.

### 3.3. Đặt mục tiêu hiệu năng có căn cứ

Baseline cho phép so sánh các cấu hình trên cùng điều kiện:

- Recall@K có đạt ngưỡng nghiệp vụ không?
- p50, p95 và p99 latency giảm bao nhiêu so với exact?
- Index chiếm bao nhiêu bộ nhớ và dung lượng lưu trữ?
- Thời gian tạo và cập nhật index là bao lâu?
- Khi filter, số kết quả có thường ít hơn K không?
- Khi tải đồng thời tăng, throughput và độ trễ thay đổi ra sao?

Một index nhanh hơn nhiều nhưng recall giảm quá mức có thể không phù hợp với nghiệp vụ. Ngược lại, exact search có thể là lựa chọn hợp lý cho corpus nhỏ hoặc tập dữ liệu sau filter rất nhỏ.

## 4. Exact nearest-neighbor search trong pgvector

pgvector thực hiện exact nearest-neighbor search mặc định khi truy vấn không dùng ANN index. Khi tạo HNSW hoặc IVFFlat index và planner sử dụng index đó, truy vấn chuyển sang ANN và có thể trả về kết quả khác với exact search.

### 4.1. Các distance operator thường dùng

| Operator | Ý nghĩa | Thứ tự sắp xếp |
|---|---|---|
| <-> | L2 / Euclidean distance | Tăng dần |
| <=> | Cosine distance | Tăng dần |
| <#> | Negative inner product | Tăng dần để inner product lớn được ưu tiên |
| <+> | L1 / taxicab distance | Tăng dần |

Operator phải phù hợp với metric đã dùng khi đánh giá embedding. Không so sánh exact L2 với ANN cosine rồi kết luận ANN mất recall; hai phép đo có thể tạo thứ tự láng giềng khác nhau.

### 4.2. Truy vấn exact bằng SQL

Ví dụ bảng vector:

~~~sql
CREATE TABLE knowledge_vectors (
    id bigint PRIMARY KEY,
    content text NOT NULL,
    tenant_id text NOT NULL,
    embedding vector(3) NOT NULL
);
~~~

Truy vấn 5 láng giềng gần nhất theo cosine distance:

~~~sql
SELECT
    id,
    content,
    embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM knowledge_vectors
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
~~~

Nếu không có ANN index được sử dụng cho biểu thức distance, PostgreSQL tính khoảng cách trên toàn bộ các row thỏa điều kiện WHERE rồi chọn các kết quả gần nhất. B-tree index trên tenant_id vẫn có thể giúp tìm tập row đủ điều kiện; exact ở đây có nghĩa là mọi vector trong tập row đó đều được xét, không nhất thiết phải quét mọi tenant trong bảng.

Vector literal trong ví dụ chỉ có ba chiều để dễ đọc. Trong ứng dụng thực tế, vector phải có đúng dimension của EmbeddingModel.

### 4.3. Exact search không đồng nghĩa luôn quét toàn bộ table

Nếu query có filter như tenant_id, status hoặc category, PostgreSQL có thể dùng index metadata để lấy tập row phù hợp trước, sau đó tính distance trên tất cả row trong tập đó. Đây vẫn là exact search trong tập đủ điều kiện.

Ví dụ index metadata:

~~~sql
CREATE INDEX IF NOT EXISTS knowledge_vectors_tenant_idx
ON knowledge_vectors (tenant_id);
~~~

Index B-tree trên tenant_id không phải ANN index. Nó giúp PostgreSQL tìm nhanh tập row theo filter, còn phép tính khoảng cách vẫn được thực hiện cho mọi vector thỏa điều kiện.

### 4.4. Xem query plan để xác nhận

Dùng EXPLAIN ANALYZE và BUFFERS:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM knowledge_vectors
ORDER BY embedding <=> '[0.12,0.34,0.56]'::vector
LIMIT 5;
~~~

Khi exact scan, plan thường có Seq Scan hoặc scan theo index filter, tiếp theo là bước sort/top-N để chọn kết quả. Khi ANN index được sử dụng, plan có thể hiển thị Index Scan trên HNSW hoặc IVFFlat index.

Query plan phụ thuộc kích thước bảng, thống kê, filter và cấu hình planner. Không kết luận chỉ từ câu SQL; hãy kiểm tra plan trên database và dữ liệu đại diện.

## 5. Tạo exact baseline khi bảng đã có ANN index

Nếu bảng benchmark đã có HNSW hoặc IVFFlat index, planner có thể chọn ANN index. Để có baseline đáng tin cậy, cần chủ động kiểm soát kế hoạch truy vấn.

Các cách thường dùng:

1. Tạo một bản sao benchmark không có ANN index, giữ cùng vector và metadata.
2. Dùng transaction benchmark với index scan bị vô hiệu hóa cục bộ, sau đó xác minh bằng EXPLAIN.
3. Chạy exact SQL trên tập dữ liệu đã lọc bằng kế hoạch scan chính xác.

Ví dụ buộc benchmark tránh index scan trong một transaction:

~~~sql
BEGIN;

SET LOCAL enable_indexscan = off;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM knowledge_vectors
ORDER BY embedding <=> '[0.12,0.34,0.56]'::vector
LIMIT 5;

COMMIT;
~~~

Đây là kỹ thuật benchmark, không phải cấu hình nên áp dụng toàn cục cho production. Việc tắt index scan có thể ảnh hưởng cả index metadata và các truy vấn khác trong transaction; hãy kiểm tra plan để chắc chắn cách truy cập vẫn đáp ứng yêu cầu benchmark.

Phương án dễ kiểm soát nhất là một bảng hoặc database benchmark được nạp cùng snapshot dữ liệu nhưng không có HNSW/IVFFlat index. Không xóa ANN index của production chỉ để chạy baseline.

## 6. Độ phức tạp và chi phí của exhaustive search

Giả sử:

- \(N\) là số vector đủ điều kiện.
- \(d\) là số chiều vector.
- \(K\) là số kết quả cần lấy.

Exact search phải tính distance cho N vector. Chi phí tính toán khoảng cách tăng gần tuyến tính theo \(N \times d\). Sau đó hệ thống chọn top K, có thể dùng thuật toán top-N hoặc sort tùy execution plan.

Mô hình trực giác:

\[
T_{exact} \approx T_{scan}(N,d) + T_{select}(N,K)
\]

Vì vậy, khi N hoặc d tăng, thời gian tính toán và đọc dữ liệu thường tăng. Cache, parallel workers, filter index, kích thước row, storage và tải đồng thời cũng ảnh hưởng đáng kể đến kết quả thực tế.

### 6.1. Khi exact search phù hợp

- Corpus nhỏ hoặc vừa, độ trễ vẫn nằm trong ngân sách.
- Tập dữ liệu sau filter nhỏ, chẳng hạn một tenant hoặc một nhóm tài liệu.
- Cần ground truth để benchmark ANN.
- Cần kiểm tra một thay đổi về model, metric hoặc index.
- Truy vấn có yêu cầu recall rất cao và chi phí exact chấp nhận được.
- Tác vụ offline, đánh giá hoặc đối soát không cần phản hồi tương tác ngay lập tức.

### 6.2. Khi nên cân nhắc ANN

- Corpus lớn khiến exact scan vượt ngân sách latency.
- Có nhiều truy vấn đồng thời và chi phí tính distance trở thành bottleneck.
- HNSW/IVFFlat đáp ứng mục tiêu recall đã được đo.
- Hệ thống có đủ bộ nhớ/dung lượng và quy trình xây dựng, cập nhật index.
- Đã có exact baseline và tập truy vấn đại diện để theo dõi chất lượng.

Không nên chọn ANN chỉ vì corpus có nhiều vector. Hãy đo exact trên tập dữ liệu và workload thật; một filter chọn lọc tốt có thể khiến exact search nhanh hơn dự kiến.

## 7. Vai trò của metric và normalization trong baseline

Exact baseline chỉ có ý nghĩa khi metric giống với metric của hệ thống đang đánh giá.

### 7.1. Cosine distance

Cosine distance thường được biểu diễn:

\[
d_{cos}(a,b)=1-\frac{a\cdot b}{\|a\|\|b\|}
\]

Metric này so sánh hướng của vector và ít phụ thuộc độ lớn vector. Trong pgvector, operator <=> trả về cosine distance; cosine similarity có thể tính bằng 1 trừ cosine distance.

### 7.2. L2 distance

Euclidean distance:

\[
d_{L2}(a,b)=\sqrt{\sum_{i=1}^{d}(a_i-b_i)^2}
\]

Metric này tính khoảng cách hình học trực tiếp giữa hai điểm trong không gian vector.

### 7.3. Inner product

Inner product:

\[
a\cdot b=\sum_{i=1}^{d}a_i b_i
\]

pgvector dùng <#> để trả negative inner product nhằm hỗ trợ ORDER BY tăng dần. Nếu vector đã được chuẩn hóa về độ dài 1, inner product và cosine similarity có quan hệ trực tiếp; nếu không chuẩn hóa, độ lớn vector cũng ảnh hưởng thứ tự.

### 7.4. Những điều phải giữ cố định

- Cùng embedding model và model version.
- Cùng chiều vector.
- Cùng preprocessing và normalization.
- Cùng distance metric.
- Cùng tập dữ liệu và trạng thái metadata.
- Cùng điều kiện filter.
- Cùng cách xử lý vector null hoặc document bị loại.

Nếu thay một trong các yếu tố này, ground truth cũ không còn là baseline tương đương.

## 8. Exact baseline trong Spring AI

Spring AI cung cấp abstraction VectorStore để ứng dụng tìm kiếm mà không cần tự viết SQL cho từng backend. Với PgVectorStore, ứng dụng tạo SearchRequest và gọi similaritySearch.

~~~java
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
                .topK(10)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Đoạn mã minh họa luồng tìm kiếm thông qua abstraction. Nó không tự bảo đảm exact search: execution plan phụ thuộc PostgreSQL, pgvector index, filter và planner. Để tạo baseline exact bằng PgVectorStore, cần dùng bảng benchmark không có ANN index hoặc xác minh plan của truy vấn được adapter phát ra.

### 8.1. Dùng cùng query embedding cho exact và ANN

Khi so sánh hai phương pháp, query embedding phải giống nhau. Nếu hai lần gọi search tạo embedding từ hai model/version hoặc cấu hình khác nhau, phép so sánh recall sẽ không còn cô lập được tác động của index.

Một benchmark harness có thể:

1. Tạo query embedding một lần bằng EmbeddingModel đã chọn.
2. Ghi nhận model/version, dimension và metric.
3. Dùng cùng vector đó cho exact SQL và ANN SQL.
4. Dùng cùng filter và corpus snapshot.
5. Lưu ID và distance của kết quả để tính Recall@K.

Nếu API VectorStore chỉ nhận query text, có thể tạo exact baseline bằng JDBC/SQL trong bộ benchmark riêng. Không cần thay đổi API production chỉ để phục vụ đo lường.

### 8.2. Ví dụ JDBC exact query

Đoạn code sau nhận vector query đã tạo sẵn, chuyển thành literal của pgvector và thực hiện exact SQL. Bảng benchmark trong ví dụ không có ANN index; nếu có ANN index, cần kiểm tra EXPLAIN để chắc chắn query đang dùng exact plan.

~~~java
import java.util.StringJoiner;

import org.springframework.jdbc.core.JdbcTemplate;

public class ExactVectorBaseline {

    private final JdbcTemplate jdbcTemplate;

    public ExactVectorBaseline(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public String toVectorLiteral(float[] vector) {
        if (vector == null || vector.length == 0) {
            throw new IllegalArgumentException("Query vector is required");
        }

        StringJoiner values = new StringJoiner(",", "[", "]");
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Vector values must be finite");
            }
            values.add(Float.toString(value));
        }
        return values.toString();
    }

    public java.util.List<Long> searchExact(float[] queryVector, int topK) {
        if (topK < 1 || topK > 100) {
            throw new IllegalArgumentException("topK is outside the allowed range");
        }

        String vector = toVectorLiteral(queryVector);
        String sql = """
                SELECT id
                FROM knowledge_vectors
                ORDER BY embedding <=> CAST(? AS vector)
                LIMIT ?
                """;

        return jdbcTemplate.query(
                sql,
                (rs, rowNum) -> rs.getLong("id"),
                vector,
                topK
        );
    }
}
~~~

Ví dụ này chỉ trả về ID để dễ tạo ground truth. Cần xác nhận số chiều của vector đầu vào khớp cột embedding. Trong hệ thống thật, filter phải được đưa vào SQL bằng parameter binding và phạm vi tenant/ACL phải được áp dụng trước khi kết quả rời khỏi database. Không nối query text hoặc filter động trực tiếp vào SQL.

## 9. Benchmark exact và ANN công bằng

Benchmark chỉ có giá trị khi exact và ANN được chạy trên cùng điều kiện.

### 9.1. Chuẩn bị corpus snapshot

Tạo một snapshot ổn định gồm:

- Cùng tập document/chunk.
- Cùng embedding vector và model version.
- Cùng metadata và trạng thái hiệu lực.
- Cùng filter.
- Cùng dimension và distance metric.

Không ingest thêm hoặc xóa document giữa hai lượt đo. Nếu dữ liệu thay đổi, cần tạo lại ground truth hoặc ghi rõ snapshot/version đang đánh giá.

### 9.2. Chuẩn bị query set có nhãn

Tập query nên đại diện cho cách người dùng tìm kiếm:

- Câu hỏi tổng quát và câu hỏi chi tiết.
- Query có tên sản phẩm, mã lỗi hoặc định danh.
- Query tiếng Việt có từ đồng nghĩa và cách diễn đạt khác nhau.
- Query có filter tenant, loại tài liệu hoặc trạng thái.
- Query không có kết quả phù hợp.
- Query có nhiều tài liệu gần nhau về nghĩa.

Với mỗi query, lưu query vector, filter, K và kết quả exact. Nếu đánh giá relevance nghiệp vụ, cần có nhãn độc lập về tài liệu nào thực sự liên quan.

### 9.3. Đo thời gian đúng cách

- Warm up connection pool và cache trước khi lấy số đo chính.
- Chạy nhiều lần và ghi p50, p95, p99 thay vì chỉ lấy một lần.
- Tách thời gian embedding query khỏi thời gian vector search.
- Đo cả latency đơn truy vấn và throughput dưới concurrency.
- Ghi cấu hình máy, PostgreSQL, pgvector, index và memory settings.
- Dùng EXPLAIN (ANALYZE, BUFFERS) để hiểu query plan.
- Đo cả dung lượng index và thời gian build/rebuild.

Nếu mục tiêu là so sánh index, hãy đo riêng retrieval latency sau khi query embedding đã có. Nếu đo end-to-end, cần báo rõ embedding provider latency cũng được tính vào.

### 9.4. Bảng kết quả mẫu

| Phương pháp | Recall@10 | p50 | p95 | Index size | Ghi chú |
|---|---:|---:|---:|---:|---|
| Exact scan | 100% | Đo thực tế | Đo thực tế | Không có ANN index | Ground truth |
| HNSW cấu hình A | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Cấu hình search breadth thấp |
| HNSW cấu hình B | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Tăng search breadth |
| IVFFlat cấu hình A | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Số probes thấp |
| IVFFlat cấu hình B | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Tăng số probes |

Không điền số liệu minh họa thành kết quả thật. Cần chạy benchmark trên workload và hạ tầng của dự án.

## 10. Ảnh hưởng của filter tới exact và ANN

Khi có WHERE clause, exact search tính distance trên mọi row thỏa filter. Một index B-tree trên metadata có thể giúp PostgreSQL tìm nhanh tập row đủ điều kiện trước khi tính vector distance.

~~~sql
CREATE INDEX IF NOT EXISTS knowledge_vectors_tenant_idx
ON knowledge_vectors (tenant_id);

SELECT id
FROM knowledge_vectors
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12,0.34,0.56]'::vector
LIMIT 10;
~~~

Với ANN index, pgvector có thể áp dụng filter sau khi quét một phần index. Nếu tỷ lệ row thỏa filter thấp, số kết quả trả về có thể nhỏ hơn K. pgvector hỗ trợ iterative index scans để tiếp tục khám phá index khi cần, nhưng kết quả vẫn là ANN và bị giới hạn bởi cấu hình scan.

Ví dụ với HNSW:

~~~sql
SET hnsw.iterative_scan = strict_order;
~~~

Thiết lập này yêu cầu iterative scan theo thứ tự khoảng cách nghiêm ngặt. Nó có thể tăng số candidate được xem xét và cải thiện recall/fill rate, đổi lại thêm chi phí. Nó không biến HNSW thành exhaustive exact search.

Để so sánh công bằng, exact baseline phải dùng cùng filter và cùng tập row đủ điều kiện với ANN. Không lấy exact top 10 toàn corpus rồi so với ANN top 10 của một tenant.

## 11. Đọc kết quả khi ANN khác exact

Khi ANN bỏ sót một số ID trong exact top K, cần kiểm tra theo thứ tự:

1. **Query vector:** hai phép đo có dùng cùng vector truy vấn không?
2. **Corpus snapshot:** vector và metadata có giống nhau không?
3. **Metric:** exact và ANN có cùng operator và operator class không?
4. **Filter:** hai truy vấn có cùng điều kiện và cùng kiểu metadata không?
5. **Candidate budget:** HNSW ef_search hoặc IVFFlat probes có đủ lớn không?
6. **Filter scan:** có cần iterative scan hoặc partition/partial index không?
7. **Query plan:** planner có dùng đúng index mà benchmark dự kiến không?
8. **Ties:** có nhiều vector cùng distance ở ranh giới K không?

Nếu có tie tại vị trí K, nhiều tập kết quả có thể đều đúng về mặt khoảng cách. Khi đánh giá, cần định nghĩa quy tắc tie hoặc so sánh distance trong tolerance, không quy mọi khác biệt ID thành lỗi ANN.

## 12. Những lỗi thường gặp khi tạo baseline

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng khác embedding model giữa hai lần đo | Recall không còn đo riêng tác động của index | Tái sử dụng cùng query vector và document vectors |
| So sánh khác metric | Thứ tự láng giềng thay đổi | Dùng cùng operator, metric và operator class |
| Quên filter | Ground truth thuộc tập dữ liệu khác | Áp dụng cùng filter trong exact và ANN |
| Nghĩ có HNSW nhưng query chắc chắn dùng HNSW | Benchmark có thể thực tế là exact scan | Kiểm tra EXPLAIN ANALYZE |
| Nghĩ không thấy index trong SQL nghĩa là exact | Planner và cấu hình có thể làm thay đổi plan | Xem plan và cấu hình index thực tế |
| Chỉ đo một truy vấn | Kết quả dễ bị nhiễu bởi cache và tải | Dùng query set, warm-up và nhiều lần chạy |
| Gộp embedding latency với search latency | Không biết bottleneck nằm ở provider hay database | Đo riêng từng pha và end-to-end |
| So sánh trên corpus đang thay đổi | Ground truth không ổn định | Dùng snapshot hoặc version cố định |
| Dùng recall làm thước đo semantic relevance | ANN có thể tái tạo exact tốt nhưng exact vẫn không liên quan | Bổ sung relevance labels và đánh giá câu trả lời |
| Coi iterative scan là exact | Đánh giá sai mức đảm bảo | Ghi nhận đây vẫn là ANN với giới hạn scan |
| Xóa index production để benchmark | Ảnh hưởng truy vấn thật và gây gián đoạn | Dùng bản sao benchmark hoặc plan kiểm soát trong transaction |

## 13. Quy trình thiết lập exact baseline

1. **Chốt embedding model:** ghi lại provider, model/version, dimension và normalization.
2. **Chốt metric:** chọn cosine, L2 hoặc inner product theo cấu hình embedding.
3. **Chốt corpus:** tạo snapshot gồm vector, metadata và trạng thái tài liệu.
4. **Chốt query set:** lấy truy vấn đại diện và xác định filter/K cho từng query.
5. **Tạo exact path:** dùng bảng không có ANN index hoặc SQL đã xác minh exact bằng query plan.
6. **Sinh ground truth:** lưu top K ID và distance của mỗi query.
7. **Tạo ANN index:** thử HNSW hoặc IVFFlat trên cùng corpus snapshot.
8. **Chạy lại query set:** dùng cùng query vector, metric, filter và K.
9. **Tính chất lượng:** Recall@K, precision, rank overlap và relevance metrics.
10. **Đo hiệu năng:** latency percentiles, throughput, buffers, index size và build time.
11. **Điều chỉnh index:** tăng search breadth/probes hoặc thay index strategy dựa trên số liệu.
12. **Lưu baseline:** version hóa query set, ground truth, cấu hình và kết quả để so sánh lần sau.

## 14. Checklist trước khi dùng exact search làm đường chuẩn

- [ ] Query và document vectors đến từ cùng model/version và dimension.
- [ ] Metric và normalization giống cấu hình hệ thống cần đánh giá.
- [ ] Corpus snapshot cố định trong toàn bộ benchmark.
- [ ] Filter và quyền truy cập giống nhau giữa exact và ANN.
- [ ] Exact query thực sự xét mọi vector đủ điều kiện.
- [ ] EXPLAIN (ANALYZE, BUFFERS) đã xác nhận query plan.
- [ ] Kết quả exact, ID và distance được lưu làm ground truth.
- [ ] Quy tắc tie tại vị trí K được xác định.
- [ ] ANN chạy trên cùng query vector, filter và K.
- [ ] Recall@K và relevance metrics được phân biệt rõ.
- [ ] Độ trễ p50/p95/p99 và throughput được đo nhiều lần.
- [ ] Index size, build time và chi phí vận hành được ghi nhận.
- [ ] Benchmark không làm thay đổi hoặc xóa index production.

## 15. Ghi nhớ

- Exact search tính khoảng cách với toàn bộ vector trong tập đủ điều kiện rồi chọn top K.
- pgvector mặc định thực hiện exact nearest-neighbor search; HNSW và IVFFlat cung cấp ANN khi planner sử dụng index.
- Exact baseline tạo ground truth để đo Recall@K của ANN và phân biệt lỗi index với lỗi embedding/corpus.
- Exact search chỉ chính xác theo vector và metric; nó không chứng minh tài liệu có liên quan về mặt nghiệp vụ.
- Cần giữ cố định model, dimension, normalization, metric, corpus snapshot, filter và query vector khi benchmark.
- EXPLAIN (ANALYZE, BUFFERS) giúp xác nhận PostgreSQL đang dùng exact scan hay ANN index.
- Với filter, exact search xét toàn bộ row thỏa điều kiện; ANN có thể thiếu kết quả do candidate scan và cần iterative scan hoặc chiến lược index phù hợp.
- Đo recall cùng latency, throughput, index size và relevance để chọn điểm cân bằng.

Exact search là đường chuẩn để hiểu chất lượng của hệ thống vector retrieval. Khi có ground truth ổn định, nhóm phát triển có thể định lượng phần recall bị đánh đổi để lấy tốc độ, chọn cấu hình HNSW/IVFFlat phù hợp và phát hiện thay đổi chất lượng sau mỗi lần cập nhật model, dữ liệu hoặc index.

## Tài liệu tham khảo

- pgvector README – Querying, Indexing, Exact Search và Approximate Search: https://github.com/pgvector/pgvector
- Spring AI Reference – PGvector VectorStore: https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html
- PostgreSQL – EXPLAIN: https://www.postgresql.org/docs/current/sql-explain.html
- PostgreSQL – Query Planning Configuration: https://www.postgresql.org/docs/current/runtime-config-query.html
