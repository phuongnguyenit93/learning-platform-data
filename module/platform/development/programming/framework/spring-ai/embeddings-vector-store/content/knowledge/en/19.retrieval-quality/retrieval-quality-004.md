# So sánh kết quả ANN với tìm kiếm chính xác trên cùng dữ liệu

Tìm kiếm vector chính xác (exact nearest-neighbor search) xét toàn bộ vector thuộc phạm vi truy vấn để tìm ra các láng giềng gần nhất theo metric đã chọn. Tìm kiếm gần đúng (approximate nearest-neighbor search, ANN) dùng cấu trúc index như HNSW hoặc IVFFlat để giảm lượng ứng viên cần xét, đổi lại có thể bỏ sót một số kết quả nằm trong top K chính xác.

Muốn biết ANN có đang cải thiện tốc độ với mức suy giảm chất lượng chấp nhận được hay không, cần so sánh nó với một đường chuẩn exact trên **cùng dữ liệu**. Phép so sánh phải giữ nguyên vector, model, metric, bộ lọc, query và K; chỉ thay đổi cách tìm kiếm. Nếu đồng thời đổi model, chunking, filter hoặc dữ liệu, không thể kết luận chênh lệch đến từ thuật toán ANN.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, **EmbeddingModel** tạo vector cho tài liệu và câu hỏi, còn **VectorStore** cung cấp API truy xuất chung. Exact search và ANN thường được cấu hình ở backend hoặc adapter cụ thể. Vì vậy, bài đánh giá cần lưu lại cấu hình thực tế của index, cách tạo đường chuẩn và kế hoạch kiểm tra query plan để bảo đảm hai nhánh thực sự được chạy theo đúng thuật toán dự kiến.

## 1. Exact search và ANN khác nhau ở đâu?

### 1.1. Exact nearest-neighbor search

Với mỗi truy vấn, exact search tính khoảng cách giữa vector truy vấn và mọi vector nằm trong tập dữ liệu đã lọc, sau đó sắp xếp theo metric và lấy K kết quả đầu tiên.

Nếu tập ứng viên có N vector và mỗi vector có D chiều, chi phí tính khoảng cách thường tăng theo N × D, chưa tính chi phí đọc dữ liệu, lọc, sắp xếp và truyền kết quả. Khi N lớn, quét toàn bộ có thể tốn CPU và I/O. Đổi lại, exact search cung cấp top K chính xác theo metric, snapshot dữ liệu và điều kiện truy vấn.

Exact search là đường chuẩn để trả lời câu hỏi: *nếu không bỏ sót ứng viên vì thuật toán ANN, top K theo metric này sẽ gồm những Document ID nào?*

### 1.2. Approximate nearest-neighbor search

ANN dùng index chuyên biệt để tập trung tìm kiếm trong những vùng có khả năng chứa vector gần truy vấn. Một số thuật toán phổ biến:

- **HNSW:** duyệt đồ thị nhiều tầng để tìm các láng giềng gần.
- **IVFFlat:** phân cụm vector thành các inverted lists và chỉ dò một phần danh sách theo số probes.
- **Các biến thể nén vector:** giảm bộ nhớ bằng biểu diễn có độ chính xác thấp hơn, có thể cần rerank bằng vector gốc.

ANN thường giảm thời gian truy vấn khi dữ liệu lớn. Tuy nhiên, nó có thể không trả lại đầy đủ top K exact. Các tham số như ef_search, ef_runtime, probes hoặc số lượng danh sách được dò điều khiển trade-off giữa recall, latency và tài nguyên.

### 1.3. Không đồng nhất recall với độ liên quan ngữ nghĩa

Có hai câu hỏi khác nhau:

1. ANN có tìm lại được những vector mà exact search xác định là gần nhất không?
2. Những Document gần nhất đó có thực sự liên quan và trả lời được câu hỏi của người dùng không?

**Recall@K so với exact** trả lời câu hỏi thứ nhất. Nó đo độ trung thực của ANN so với đường chuẩn thuật toán. Nó không chứng minh exact top K là tập tài liệu có liên quan nhất về mặt nghiệp vụ. Nếu embedding model hoặc chunking kém, cả exact và ANN đều có thể trả về tài liệu không hữu ích.

Để đánh giá chất lượng retrieval đầu-cuối, cần thêm nhãn liên quan do con người hoặc quy trình đánh giá tạo ra, rồi tính Precision@K, Recall@K, MRR hoặc nDCG theo các nhãn đó.

## 2. Xây dựng đường chuẩn exact

Đường chuẩn phải tìm được top K theo đúng metric trên toàn bộ tập vector thuộc phạm vi truy vấn. Có thể triển khai bằng:

- Exact scan của backend, chẳng hạn FLAT trong Redis.
- Truy vấn SQL quét tuần tự trong PostgreSQL với pgvector.
- Một evaluator riêng đọc cùng snapshot vector và tính khoảng cách trực tiếp.
- Một index exact được quản lý riêng để đối chiếu với index ANN.

Nếu vector store được quản lý như dịch vụ và không cung cấp chế độ exact, có thể xuất cùng snapshot vector sang evaluator offline. Điều quan trọng là evaluator dùng đúng vector, metric, filter và tập ID như nhánh ANN.

### 2.1. Đóng băng snapshot dữ liệu

Trước khi chạy benchmark, xác định một snapshot có thể tái tạo:

- Danh sách Document ID và source/version tương ứng.
- Vector đã tạo cho từng Document.
- Metadata và trạng thái bản ghi.
- Embedding model, phiên bản và tùy chọn tạo vector.
- Chunker version và cấu hình tiền xử lý.
- Metric và kiểu dữ liệu vector.

Trong thời gian đo, tránh để ingestion, update hoặc deletion làm hai nhánh nhìn thấy hai tập dữ liệu khác nhau. Có thể dùng bản sao dữ liệu chỉ đọc hoặc một generation cố định. Nếu dữ liệu thay đổi giữa các lần chạy, phải tạo lại cả đường chuẩn và nhánh ANN từ cùng snapshot.

### 2.2. Cố định query vector

Tạo vector cho mỗi câu hỏi một lần bằng cùng EmbeddingModel, rồi dùng chính vector đó cho cả exact và ANN. Không gọi hai model hoặc hai phiên bản model khác nhau cho hai nhánh.

Với cùng một truy vấn, giữ nguyên:

- Nội dung câu hỏi đã chuẩn hóa.
- Query embedding và số chiều.
- Metric và quy tắc chuẩn hóa vector.
- topK.
- Metadata filter và tenant scope.
- Điều kiện loại bỏ bản ghi, trạng thái hoặc phiên bản.

Nếu thay model hoặc preprocessing, đó là một thí nghiệm khác. Không trộn kết quả của hai thí nghiệm trong cùng một phép tính Recall@K.

### 2.3. Cố định metric và thứ tự

Exact và ANN phải dùng cùng metric, ví dụ cosine distance hoặc L2 distance. Trong các metric dạng distance, giá trị nhỏ hơn thường biểu thị vector gần hơn. Với inner product, cần dùng đúng quy ước dấu của backend.

Nếu nhiều vector có khoảng cách bằng nhau tại ranh giới K, thứ tự giữa chúng có thể không ổn định. Nên ghi nhận quy tắc tie-break (chẳng hạn Document ID) trong evaluator và lưu ý rằng ANN có thể trả về một vector đồng hạng khác. Với benchmark nghiêm ngặt, có thể tính cả tập kết quả đồng hạng tại ngưỡng K hoặc quy định cách xử lý tie nhất quán.

## 3. Recall@K của ANN so với exact

Gọi:

- E_K(q): tập Document ID trong top K exact của truy vấn q.
- A_K(q): tập Document ID trong top K ANN của cùng truy vấn.

Recall@K so với exact:

\[
\operatorname{Recall@K}(q)=
\frac{|A_K(q)\cap E_K(q)|}{|E_K(q)|}
\]

Nếu exact trả về đủ K kết quả thì mẫu số bằng K. Nếu exact trả về ít hơn K do phạm vi filter nhỏ hoặc dữ liệu thiếu, dùng kích thước thực tế của E_K(q). Nếu tập exact rỗng, không tính Recall@K cho truy vấn đó; ghi riêng đây là trường hợp không có ứng viên.

Ví dụ, exact trả về:

~~~text
E_K = [doc-01, doc-02, doc-03, doc-04, doc-05]
~~~

ANN trả về:

~~~text
A_K = [doc-01, doc-03, doc-04, doc-08, doc-09]
~~~

Có ba ID trùng nhau, vì vậy:

\[
\operatorname{Recall@5}=\frac{3}{5}=0.6
\]

ANN tìm lại được 60% kết quả trong exact top 5. Hai kết quả còn lại có thể là láng giềng gần nhưng không thuộc top 5 exact.

### 3.1. Recall@K trung bình trên tập truy vấn

Với Q truy vấn có exact result:

\[
\operatorname{MeanRecall@K}=
\frac{1}{Q}\sum_{q=1}^{Q}\operatorname{Recall@K}(q)
\]

Nên báo cáo thêm phân phối theo truy vấn, không chỉ một giá trị trung bình. Một số truy vấn có thể có recall rất thấp dù trung bình toàn tập vẫn cao.

### 3.2. Overlap và precision so với exact

Có thể tính thêm:

\[
\operatorname{Overlap@K}=
\frac{|A_K\cap E_K|}{K}
\]

Khi cả hai nhánh đều trả đúng K phần tử duy nhất, Overlap@K và Recall@K có cùng mẫu số. Nếu ANN trả ít hơn K, nên báo cả số lượng kết quả thực tế và dùng công thức recall với mẫu số là số exact result.

Không dùng tên Precision@K nếu chưa nói rõ precision đang so với exact ID hay nhãn liên quan. Có thể gọi là *overlap với exact* để tránh nhầm với Precision@K theo relevance judgments.

## 4. Chạy exact và ANN trên cùng dữ liệu với pgvector

pgvector thực hiện exact nearest-neighbor search theo mặc định khi không dùng ANN index. Tạo HNSW hoặc IVFFlat index sẽ chuyển truy vấn phù hợp sang tìm kiếm gần đúng và có thể làm thay đổi tập kết quả.

Ví dụ bảng benchmark dùng cosine distance:

~~~sql
CREATE TABLE retrieval_benchmark (
    id          text PRIMARY KEY,
    tenant_id   text NOT NULL,
    content     text NOT NULL,
    embedding   vector(1536) NOT NULL
);

CREATE INDEX retrieval_benchmark_hnsw_cosine
ON retrieval_benchmark
USING hnsw (embedding vector_cosine_ops);
~~~

vector(1536) chỉ là ví dụ. Dimension phải khớp với EmbeddingModel thực tế. Cả exact và ANN đọc cùng bảng và cùng vector snapshot.

### 4.1. Exact baseline bằng sequential scan

Khi bảng có HNSW index, có thể tắt index scan trong transaction benchmark để buộc PostgreSQL không dùng ANN index cho truy vấn đó:

~~~sql
BEGIN;

SET LOCAL enable_indexscan = off;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id,
       embedding <=> CAST(:query_vector AS vector) AS distance
FROM retrieval_benchmark
WHERE tenant_id = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;

COMMIT;
~~~

Đọc query plan để xác nhận đường exact thực sự được chạy. Plan có thể dùng sequential scan hoặc index metadata để thu hẹp các hàng thỏa filter rồi sort; điều cần xác nhận là nó không dùng HNSW/IVFFlat để lấy gần đúng và đã xét toàn bộ hàng hợp lệ trong phạm vi truy vấn. Nếu plan vẫn dùng ANN index hoặc không xét đủ tập ứng viên, kết quả không phải exact baseline đáng tin cậy.

Một lựa chọn khác là dùng bảng/snapshot benchmark không tạo ANN index. Cách này giúp tránh phụ thuộc vào thiết lập planner, nhưng phải bảo đảm bảng vẫn có đúng vector và metadata như nhánh ANN.

### 4.2. ANN query với HNSW

Trên cùng bảng và cùng query vector:

~~~sql
BEGIN;

SET LOCAL hnsw.ef_search = 100;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id,
       embedding <=> CAST(:query_vector AS vector) AS distance
FROM retrieval_benchmark
WHERE tenant_id = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;

COMMIT;
~~~

Để nhánh ANN sử dụng HNSW, kiểm tra plan có Index Scan sử dụng index retrieval_benchmark_hnsw_cosine. Giá trị hnsw.ef_search = 100 chỉ là cấu hình thử nghiệm; cần đo nhiều mức phù hợp với tải và yêu cầu recall.

### 4.3. So sánh khi có metadata filter

Điều kiện tenant_id phải giống hệt trong cả hai nhánh. Với ANN index, pgvector có thể áp dụng filter sau khi quét một phần index, nên số kết quả trả về có thể ít hơn topK. Từ pgvector 0.8.0, iterative index scans có thể tiếp tục quét khi filter loại bỏ nhiều ứng viên:

~~~sql
BEGIN;

SET LOCAL hnsw.ef_search = 100;
SET LOCAL hnsw.iterative_scan = strict_order;

SELECT id,
       embedding <=> CAST(:query_vector AS vector) AS distance
FROM retrieval_benchmark
WHERE tenant_id = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;

COMMIT;
~~~

Hãy đo riêng các nhóm filter có độ chọn lọc khác nhau. Nếu bỏ filter ở một nhánh hoặc lọc ở application sau khi truy vấn ở nhánh còn lại, phép so sánh không còn công bằng và có thể vi phạm ranh giới dữ liệu tenant.

## 5. So sánh exact và ANN với Redis

Redis hỗ trợ hai thuật toán quan trọng cho phép đối chiếu trực tiếp:

- **FLAT:** tìm kiếm brute-force exact.
- **HNSW:** tìm kiếm ANN dựa trên đồ thị nhiều tầng.

Có thể tạo hai index riêng trên hai bản sao có cùng vector, ID và metadata:

~~~text
Dataset snapshot S
    ├── Redis index FLAT  -> exact top K
    └── Redis index HNSW  -> approximate top K
~~~

Hai index cần có cùng:

- Số lượng bản ghi và tập Document ID.
- Vector và dimension.
- Distance metric.
- Metadata filter và phạm vi truy vấn.
- Query vector, topK và quy tắc tie.

Chỉ thay thuật toán FLAT/HNSW và tham số HNSW giữa hai nhánh. Không nạp dữ liệu mới vào một index trong khi index còn lại đang dùng snapshot cũ.

FLAT có thể chậm hơn khi dữ liệu lớn vì phải so sánh query với toàn bộ vector. HNSW thường nhanh hơn nhưng có thể bỏ sót một phần top K exact. So sánh ID trả về để tính Recall@K, đồng thời đo latency và bộ nhớ.

## 6. Khi vector store không cung cấp exact mode

Một số dịch vụ managed chỉ cung cấp ANN hoặc che giấu thuật toán tìm kiếm bên trong. Trong trường hợp đó, không nên giả định có thể bật exact bằng một tham số của Spring AI.

Có thể xây dựng exact evaluator độc lập:

1. Xuất snapshot gồm Document ID, vector và metadata từ cùng generation.
2. Lưu query vector đã tạo bởi cùng EmbeddingModel.
3. Áp dụng cùng filter và tenant scope.
4. Tính distance cho toàn bộ vector hợp lệ.
5. Sắp xếp theo cùng metric và lấy top K.
6. Đối chiếu ID với kết quả từ managed vector store.

Evaluator có thể chạy offline bằng một chương trình benchmark hoặc một hệ thống lưu vector hỗ trợ exact scan. Nếu sử dụng backend khác, cần xác nhận metric, vector precision, normalization và cách xử lý tie tương đương. Chênh lệch do số học hoặc kiểu vector cần được tách khỏi chênh lệch do ANN.

Không dùng một tập vector được tái tạo bằng model khác làm ground truth cho index đang đánh giá. Nếu không thể xuất vector gốc vì giới hạn dịch vụ, hãy ghi rõ giới hạn và chỉ so sánh trên tập dữ liệu có thể xác nhận cùng vector.

## 7. Thiết kế benchmark công bằng

Một benchmark có thể lặp lại cần kiểm soát dữ liệu, truy vấn, môi trường và tải.

### 7.1. Chuẩn bị corpus

Ghi lại:

- Tổng số Document/chunk.
- Tổng số vector hợp lệ và số vector bị loại.
- Embedding model, phiên bản, dimensions và normalization.
- Chunker version, source version và thời điểm snapshot.
- Metadata filter, tenant scope và tỷ lệ bản ghi thỏa filter.
- Backend, index type, metric và cấu hình ANN.

Nếu index có vector NULL, vector zero bị metric loại bỏ hoặc bản ghi lỗi indexing, cần xác định rõ chúng có thuộc tập benchmark hay không. Cùng một quy tắc phải áp dụng cho cả hai nhánh.

### 7.2. Chuẩn bị query set

Tập truy vấn nên đại diện cho cách người dùng thật sử dụng hệ thống:

- Câu hỏi khái niệm.
- Truy vấn dùng thuật ngữ khác với tài liệu.
- Truy vấn có tên API, mã lỗi hoặc định danh chính xác.
- Câu hỏi tiếng Việt và các ngôn ngữ được hỗ trợ.
- Truy vấn ngắn, truy vấn dài và truy vấn có ngữ cảnh.
- Truy vấn theo tenant, knowledge base hoặc metadata filter.
- Truy vấn không có tài liệu phù hợp.

Lưu query text đã chuẩn hóa, query vector, filter và topK. Nếu query vector được tạo lại giữa hai nhánh, có thể vô tình đưa sai số embedding vào phép so sánh ANN.

### 7.3. Làm nóng và lặp lại

Trước khi đo, chạy một giai đoạn warm-up để giảm ảnh hưởng của khởi động kết nối, cache lạnh hoặc quá trình nạp dữ liệu. Sau đó:

1. Chạy cùng tập truy vấn trên exact và ANN.
2. Hoán đổi thứ tự chạy giữa các vòng để giảm thiên lệch do tải hoặc cache.
3. Lặp lại đủ nhiều lần để có phân phối latency ổn định.
4. Chạy cả chế độ tuần tự và mức đồng thời gần production.
5. Ghi nhận lỗi, timeout và số kết quả thực tế.
6. Giữ nguyên cấu hình tài nguyên trong mỗi phép so sánh.

Không so sánh exact ở máy mạnh với ANN ở máy yếu, hoặc đo một nhánh khi hệ thống rảnh và nhánh kia khi đang chịu tải ingestion.

### 7.4. Các chỉ số nên ghi nhận

| Nhóm | Chỉ số | Mục đích |
|---|---|---|
| Độ trung thực ANN | Recall@K, Overlap@K | Đo mức ANN tìm lại top K exact |
| Độ liên quan nghiệp vụ | Precision@K, Recall@K theo nhãn, nDCG@K | Đánh giá tài liệu có hữu ích với câu hỏi không |
| Thứ hạng | MRR, rank của kết quả liên quan đầu tiên | Kiểm tra vị trí tài liệu tốt |
| Hiệu năng | p50, p95, p99 latency | Đo thời gian phản hồi và tail latency |
| Thông lượng | QPS, concurrency | Đo năng lực xử lý tải |
| Tài nguyên | CPU, RAM, I/O, index size | Đánh giá chi phí vận hành |
| Độ ổn định | Timeout, error rate, empty result rate | Phát hiện lỗi hoặc thiếu kết quả |

Với ANN, cần báo cáo Recall@K cùng latency trên cùng một cấu hình. Một cấu hình có recall cao nhưng latency vượt SLA chưa chắc phù hợp; cấu hình rất nhanh nhưng recall quá thấp cũng không đáp ứng chất lượng.

## 8. Ví dụ Java tính Recall@K

Giả sử hai adapter đã trả về danh sách ID được xếp hạng cho cùng một query vector. Có thể tính recall và overlap bằng một hàm độc lập:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class AnnEvaluation {

    private AnnEvaluation() {
    }

    public static double recallAtK(
            List<String> exactIds,
            List<String> annIds
    ) {
        Set<String> exact = new HashSet<>(exactIds);
        if (exact.isEmpty()) {
            return Double.NaN;
        }

        Set<String> ann = new HashSet<>(annIds);
        ann.retainAll(exact);

        return (double) ann.size() / exact.size();
    }

    public static double overlapAtK(
            List<String> exactIds,
            List<String> annIds,
            int k
    ) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        Set<String> exact = new HashSet<>(exactIds);
        Set<String> ann = new HashSet<>(annIds);
        exact.retainAll(ann);

        return (double) exact.size() / k;
    }
}
~~~

Ví dụ:

~~~java
List<String> exact = List.of(
        "doc-01", "doc-02", "doc-03", "doc-04", "doc-05"
);

List<String> ann = List.of(
        "doc-01", "doc-03", "doc-04", "doc-08", "doc-09"
);

double recall = AnnEvaluation.recallAtK(exact, ann); // 0.6
double overlap = AnnEvaluation.overlapAtK(exact, ann, 5); // 0.6
~~~

Hàm trên đo tập ID, không xét thứ tự xếp hạng. Nếu cần đánh giá thứ hạng, hãy dùng MRR hoặc nDCG với relevance judgments. Nếu có duplicate ID trong kết quả, cần xử lý theo hợp đồng của backend; vector store thường kỳ vọng ID duy nhất trong phạm vi index/namespace.

Trong benchmark nhiều truy vấn, tính recall cho từng query rồi báo cáo mean, median, p10/p90 hoặc các nhóm phân vị phù hợp. Không chỉ cộng tất cả ID trùng nhau trên toàn bộ tập, vì cách đó có thể để truy vấn nhiều kết quả lấn át truy vấn ít kết quả.

## 9. Dùng Spring AI trong quy trình đánh giá

Spring AI cung cấp abstraction **VectorStore** và **SearchRequest** để chạy truy vấn trên adapter đang dùng:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalRunner {

    private final VectorStore annVectorStore;

    public RetrievalRunner(VectorStore annVectorStore) {
        this.annVectorStore = annVectorStore;
    }

    public List<Document> searchAnn(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .build();

        return annVectorStore.similaritySearch(request);
    }
}
~~~

Ví dụ này minh họa nhánh ANN thông qua adapter đã cấu hình. Exact baseline có thể cần một JDBC repository, Redis FLAT index hoặc evaluator riêng vì API chung của VectorStore không đảm bảo có cờ portable để tắt ANN ở mọi backend.

Nên định nghĩa một interface benchmark riêng để hai nhánh có thể được gọi theo cùng một hợp đồng:

~~~java
import java.util.List;

public interface RankedRetriever {
    List<String> retrieveIds(
            float[] queryVector,
            String filterProfile,
            int topK
    );
}
~~~

Một implementation gọi exact evaluator, implementation còn lại gọi ANN adapter. Cả hai nhận cùng query vector, filter profile và topK. Khi chạy benchmark, log lại tên backend, index version, metric, tham số ANN và snapshot ID cùng kết quả.

Nếu VectorStore API nhận query text và tự tạo embedding, cần bảo đảm hai instance dùng cùng EmbeddingModel/configuration. Để kiểm soát chặt hơn, có thể dùng native API hoặc repository chuyên biệt nhận query vector đã tạo sẵn.

## 10. Phân tích kết quả và điều chỉnh ANN

Sau khi có đường chuẩn exact, điều chỉnh từng tham số ANN để tìm điểm cân bằng:

### HNSW

- Tăng ef_search hoặc EF_RUNTIME thường xem xét nhiều ứng viên hơn, có thể tăng recall và latency.
- Tăng ef_construction cải thiện chất lượng đồ thị khi build, đổi lại thời gian và tài nguyên xây dựng index.
- Tăng M làm đồ thị dày hơn, có thể tăng recall nhưng cũng tăng bộ nhớ.

### IVFFlat

- Tăng probes làm truy vấn dò nhiều inverted lists hơn, thường tăng recall và latency.
- Chất lượng phụ thuộc dữ liệu huấn luyện/cụm và thời điểm xây dựng index.
- Khi dữ liệu thay đổi mạnh, cần đánh giá lại cấu hình và chất lượng phân cụm.

### Filtering

Với filter chọn lọc cao, ANN có thể trả ít kết quả hơn vì filter loại các ứng viên sau khi index đã tìm. Hãy đo recall theo từng filter profile và kiểm tra cơ chế iterative scan hoặc chiến lược partition/partial index phù hợp với backend.

Không thay nhiều tham số cùng lúc. Thực hiện một ma trận thử nghiệm có kiểm soát, giữ nguyên snapshot và query set. Chọn cấu hình đạt ngưỡng recall tối thiểu, đồng thời đáp ứng p95 latency, throughput và ngân sách bộ nhớ.

## 11. Đọc kết quả benchmark đúng cách

Một báo cáo hữu ích nên trình bày cả chất lượng lẫn hiệu năng:

| Cấu hình | Recall@10 so với exact | p95 latency | RAM/index size | Ghi chú |
|---|---:|---:|---:|---|
| Exact | 1.00 | Đường chuẩn | Theo backend | Quét toàn bộ |
| HNSW cấu hình A | 0.91 | Thấp hơn exact | Trung bình | Cần cân nhắc recall |
| HNSW cấu hình B | 0.97 | Cao hơn A | Cao hơn A | Recall tốt hơn |
| IVFFlat cấu hình C | 0.88 | Thấp | Thấp hơn HNSW | Cần thử thêm probes |

Các con số trong bảng chỉ minh họa cách trình bày, không phải kết quả đo của một hệ thống thực tế.

Diễn giải:

- Recall@K thấp: ANN đang bỏ sót nhiều ID trong exact top K.
- Recall cao nhưng relevance thấp: embedding model, dữ liệu, chunking hoặc exact top K có thể chưa đáp ứng nhu cầu nghiệp vụ.
- Latency thấp nhưng error rate cao: cần kiểm tra timeout, giới hạn tải và lỗi backend.
- Recall giảm mạnh khi bật filter: kiểm tra selectivity, iterative scans và cách phân vùng dữ liệu.
- Kết quả dao động lớn giữa các vòng: xem xét dữ liệu thay đổi, tải nền, cache, replica hoặc cấu hình không ổn định.

Không nên chỉ công bố một con số recall trung bình. Cần lưu query set, snapshot, cấu hình index và phiên bản phần mềm để người khác có thể lặp lại phép đo.

## 12. Những sai lệch thường gặp khi so sánh

| Sai lệch | Hệ quả | Cách khắc phục |
|---|---|---|
| Hai nhánh dùng snapshot khác nhau | ID trùng/khác không phản ánh thuật toán | Đóng băng cùng snapshot |
| Dùng model hoặc query embedding khác nhau | Sai số embedding bị tính nhầm thành lỗi ANN | Tái sử dụng cùng query vector |
| Metric khác nhau | Hai top K tối ưu hai thứ tự khác nhau | Cố định metric và normalization |
| Filter khác nhau | Tập ứng viên không giống nhau | Dùng cùng tenant/filter ở hai nhánh |
| topK khác nhau | Recall không thể so sánh trực tiếp | Cố định K theo workload |
| Exact query vô tình dùng ANN index | Ground truth không còn exact | Kiểm tra EXPLAIN/query plan hoặc dùng FLAT |
| ANN chỉ chạy một lần, exact chạy nhiều lần | Latency bị thiên lệch bởi cache và tải | Warm-up, hoán đổi thứ tự và lặp lại |
| Chỉ đo thời gian trung bình | Che khuất tail latency | Báo p50/p95/p99 |
| Gọi overlap là relevance precision | Hiểu nhầm ANN fidelity thành chất lượng ngữ nghĩa | Tách metric overlap và relevance labels |
| Bỏ qua truy vấn không có kết quả | Làm sai thống kê recall hoặc no-result | Ghi riêng truy vấn exact-empty |

## 13. Checklist thực hiện

- Xác định snapshot và lưu danh sách Document ID.
- Dùng cùng vector tài liệu, query vector, model và preprocessing.
- Cố định metric, normalization, filter, tenant scope và topK.
- Tạo exact baseline bằng FLAT, sequential scan hoặc evaluator brute-force.
- Xác nhận query plan thực sự là exact hoặc ANN như dự kiến.
- Chạy cùng query set trên cả hai nhánh.
- Tính Recall@K/Overlap@K theo từng query.
- Đánh giá relevance riêng bằng Precision@K, Recall@K, MRR hoặc nDCG.
- Đo p50/p95/p99 latency, QPS, CPU, RAM và index size.
- Phân tích riêng các filter profile và nhóm truy vấn.
- Tinh chỉnh một nhóm tham số ANN mỗi lần.
- Lưu snapshot ID, model, metric, index version và tham số để tái lập.

## 14. Kết luận

So sánh ANN với exact search là cách đo trực tiếp mức độ đánh đổi giữa tốc độ và khả năng tìm lại top K chính xác. Exact search tạo đường chuẩn bằng cách xét toàn bộ vector trong phạm vi truy vấn; ANN dùng index để giảm lượng ứng viên cần xét và có thể bỏ sót một phần kết quả.

Phép so sánh chỉ có ý nghĩa khi hai nhánh dùng cùng snapshot, vector, query, metric, filter và topK. **Recall@K so với exact** đo độ trung thực của thuật toán ANN; các chỉ số dựa trên relevance labels mới phản ánh tài liệu có hữu ích với người dùng hay không. Cần đo thêm latency, throughput và tài nguyên để đánh giá chi phí của từng cấu hình.

Trong Spring AI, **VectorStore** giúp chạy nhánh retrieval qua adapter, còn cách tạo exact baseline phụ thuộc backend. Với pgvector có thể dùng exact scan và kiểm tra query plan; với Redis có thể đối chiếu FLAT và HNSW; với dịch vụ managed chỉ cung cấp ANN, có thể dùng evaluator độc lập trên cùng snapshot vector. Khi quy trình benchmark có thể lặp lại, nhóm phát triển sẽ chọn được cấu hình ANN đáp ứng đồng thời yêu cầu recall, độ trễ và chi phí.

## Tài liệu tham khảo

- [pgvector – Exact and approximate nearest-neighbor search](https://github.com/pgvector/pgvector#indexing)
- [pgvector – Monitoring recall](https://github.com/pgvector/pgvector#monitoring)
- [Redis – Vector search concepts](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Spring AI – Vector databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
