# Chạy đánh giá hồi quy truy xuất với bộ dữ liệu và cấu hình đã cố định

Sau khi thay đổi embedding model, cách chia chunk, metadata filter, tham số tìm kiếm hoặc vector database, hệ thống có thể vẫn chạy thành công nhưng chất lượng tài liệu được truy xuất đã giảm. Một thay đổi nhỏ có thể làm tài liệu quan trọng rơi khỏi topK, khiến kết quả nhiễu tăng lên hoặc làm truy vấn chậm hơn. Đánh giá hồi quy truy xuất giúp phát hiện những thay đổi đó trước khi phát hành.

Một benchmark có thể so sánh được phải giữ cố định **corpus, query set, relevance judgments và cấu hình chạy**. Khi chỉ thay một yếu tố, chẳng hạn topK hoặc thuật toán index, chênh lệch metric có thể được quy về thay đổi đó. Khi thay embedding model, phải tạo vector mới cho toàn bộ corpus bằng model mới và ghi lại phiên bản model; không trộn vector từ hai không gian embedding trong cùng một phép so sánh.

Với Spring AI, VectorStore và SearchRequest cung cấp ranh giới thực hiện retrieval. Bộ đánh giá nằm bên ngoài có nhiệm vụ chạy cùng truy vấn, thu danh sách Document theo thứ hạng, đối chiếu qrels và tính metric như Precision@K, Recall@K, MRR, nDCG. Kết quả được so với baseline đã lưu để quyết định thay đổi có vượt qua các ngưỡng chất lượng, độ trễ và độ ổn định hay không.

## 1. Hồi quy truy xuất là gì?

Hồi quy truy xuất xảy ra khi một thay đổi trong hệ thống làm chất lượng hoặc đặc tính vận hành của retrieval xấu đi so với một phiên bản tham chiếu. Thay đổi có thể đến từ:

- Embedding provider, model hoặc model version.
- Parser, chuẩn hóa nội dung, chunk size, overlap hoặc chunker version.
- Metadata schema, filter expression hoặc chính sách tenant.
- VectorStore backend, index schema hoặc distance metric.
- Thuật toán ANN, tham số HNSW/IVF hoặc cấu hình tìm kiếm.
- topK, threshold, query preprocessing hoặc reranking.
- Phiên bản thư viện Spring AI, driver hoặc backend.

Không phải mọi thay đổi đều là hồi quy. Một bản phát hành có thể giảm Recall@K một ít nhưng cải thiện độ trễ hoặc chi phí đáng kể. Quyết định chấp nhận cần dựa trên mục tiêu sản phẩm và guardrail đã thống nhất, không dựa trên một metric đơn lẻ.

Đánh giá hồi quy khác với kiểm thử chức năng đơn giản. Một test có thể chứng minh VectorStore trả về Document và không ném exception, nhưng không chứng minh danh sách trả về còn tốt như baseline.

## 2. Bốn thành phần cần đóng băng

Một lần chạy benchmark cần nhận diện rõ bốn thành phần:

| Thành phần | Nội dung cần cố định | Vì sao quan trọng |
|---|---|---|
| Corpus | Nguồn, snapshot, parser, chunker, chunk IDs và nội dung | Xác định tập dữ liệu được tìm kiếm |
| Query set | Query text, query ID, filter và nhóm truy vấn | Bảo đảm cùng câu hỏi được đánh giá |
| Qrels | Document/passage liên quan và relevance grade | Cung cấp chuẩn đối chiếu |
| Run configuration | Embedding, VectorStore, index, SearchRequest và evaluator | Xác định cách tạo vector và xếp hạng |

Nếu một trong bốn thành phần thay đổi, phải ghi nhận phiên bản mới. Ví dụ, giữ query set nhưng cập nhật qrels là một lần hiệu chỉnh chuẩn đánh giá; kết quả mới không nên được so sánh như thể chỉ thay đổi thuật toán retrieval.

Ngoài bốn thành phần này, nên lưu môi trường thực thi: phiên bản JDK, Spring Boot, Spring AI, driver, backend image, phần cứng hoặc giới hạn tài nguyên và ngày chạy. Những yếu tố này có thể ảnh hưởng độ trễ, thứ hạng ANN và tính tái lập.

## 3. Đóng băng corpus và pipeline tạo chunk

Corpus benchmark phải có snapshot xác định. Không lấy tài liệu trực tiếp từ nguồn đang thay đổi trong lúc chạy benchmark vì cùng một commit có thể nhận các nội dung khác nhau ở hai lần chạy.

Một corpus manifest nên lưu:

- corpusVersion hoặc snapshot ID.
- Danh sách sourceId và sourceRevision.
- Hash nội dung nguồn.
- Parser name/version và quy tắc chuẩn hóa.
- Chunker name/version, kích thước và overlap.
- Danh sách chunkId, sourceId và chunkHash.
- Metadata có ảnh hưởng tới filter.
- Thời điểm snapshot và số lượng nguồn/chunk.

Ví dụ manifest rút gọn:

~~~yaml
corpusVersion: knowledge-2026-11-01
parser:
  name: markdown-parser
  version: 2.3.0
chunker:
  name: token-window
  version: 1.4.0
  chunkSize: 500
  overlap: 80
documents:
  - sourceId: refund-policy
    revision: rev-18
    contentHash: sha256:8f3a...
    chunkCount: 6
  - sourceId: payment-guide
    revision: rev-07
    contentHash: sha256:29bc...
    chunkCount: 4
~~~

Không chỉ lưu số lượng chunk. Hai corpus có cùng số chunk vẫn có thể chứa nội dung khác nhau. Hash nguồn và hash chunk giúp phát hiện nội dung thay đổi mà số lượng không đổi.

Khi đánh giá riêng tham số retrieval, giữ nguyên chunk text và vector đã tạo. Khi đánh giá parser hoặc chunker mới, đó là thay đổi corpus representation; phải tái tạo chunk, embedding và index theo pipeline mới, sau đó so sánh hai generation có manifest riêng.

## 4. Đóng băng query set

Query set cần đại diện cho nhu cầu thực tế nhưng phải ổn định qua các lần chạy. Mỗi query nên có:

| Trường | Ý nghĩa |
|---|---|
| queryId | Định danh ổn định |
| queryText | Văn bản truy vấn nguyên gốc |
| queryGroup | Nhóm nghiệp vụ hoặc loại câu hỏi |
| expectedTenant | Tenant trong ngữ cảnh test nếu có |
| filterExpression | Điều kiện metadata được áp dụng |
| language | Ngôn ngữ truy vấn |
| expectedBehavior | Có đáp án, không có đáp án hoặc cần nhiều nguồn |

Ví dụ:

~~~yaml
querySetVersion: retrieval-queries-3
queries:
  - queryId: q-refund-window
    queryText: Tôi có thể yêu cầu hoàn tiền trong bao lâu?
    queryGroup: policy-time-limit
    language: vi
    filterExpression: tenantId == 'tenant-a' && status == 'active'
    expectedBehavior: answerable
  - queryId: q-payment-method
    queryText: Những phương thức thanh toán nào được hỗ trợ?
    queryGroup: product-capability
    language: vi
    expectedBehavior: answerable
~~~

Giữ nguyên dấu, chữ hoa/thường và khoảng trắng trong queryText nếu đó là input thật mà hệ thống nhận. Nếu ứng dụng có bước chuẩn hóa query, lưu cả raw query và normalized query hoặc ghi phiên bản preprocessing. Không tự chuẩn hóa dữ liệu benchmark khác với luồng production.

Không thay query set để làm metric tăng sau một thay đổi. Khi cần bổ sung câu hỏi mới, phát hành querySetVersion mới và chạy lại baseline trên tập mới nếu muốn so sánh đầy đủ.

## 5. Đóng băng qrels và rubric relevance

Qrels là tập đánh giá tài liệu liên quan cho từng query. Một qrel thường có queryId, documentId và relevance grade:

~~~text
queryId             documentId                  grade
q-refund-window     refund-policy-eligibility    3
q-refund-window     refund-process               2
q-refund-window     refund-faq                   2
q-refund-window     payment-overview             1
q-payment-method    payment-guide                3
q-payment-method    supported-cards              2
~~~

Có thể dùng rubric:

| Grade | Diễn giải |
|---:|---|
| 3 | Trực tiếp trả lời câu hỏi và có đủ thông tin chính |
| 2 | Hỗ trợ trả lời rõ ràng nhưng thiếu một phần |
| 1 | Có liên quan hoặc cung cấp ngữ cảnh phụ |
| 0 | Không hỗ trợ trả lời |

Qrels cần được đánh giá bởi người hiểu nghiệp vụ. Nếu candidate pool chỉ chứa tài liệu từ hệ thống cũ, qrels có thể thiên lệch về thứ hạng cũ. Nên tạo candidate từ nhiều phương pháp, đánh giá các tài liệu mới phát hiện và ghi phiên bản rubric.

Tài liệu chưa được đánh giá không mặc nhiên là không liên quan. Chọn chính sách rõ ràng cho unjudged documents; ghi số lượng tài liệu chưa được đánh giá và mở rộng candidate pool khi cần. Nếu một query không có tài liệu liên quan, xử lý riêng theo nhóm no-answer thay vì chia Recall cho 0.

## 6. Cố định granularity và quy tắc deduplication

Spring AI VectorStore thường trả Document theo đơn vị chunk. Trong khi đó, qrels có thể gán nhãn ở cấp tài liệu nguồn. Cần chọn cùng một granularity trước khi so sánh:

- **Chunk-level:** mỗi chunk là một kết quả; phù hợp khi LLM nhận chunk trực tiếp.
- **Document-level:** gom chunk theo sourceId/documentId; phù hợp khi sản phẩm hiển thị nguồn.
- **Passage-level:** đánh giá đoạn bằng chứng cụ thể, không nhất thiết trùng ranh giới chunk.

Nếu qrels ở cấp document, hãy gom kết quả theo documentId trước khi tính metric. Nếu không, năm chunk từ cùng một tài liệu có thể bị tính thành năm hit dù người dùng chỉ nhận một nguồn.

Quy tắc deduplication phải giống nhau giữa baseline và candidate. Ví dụ, giữ chunk có điểm cao nhất của mỗi document rồi tiếp tục danh sách cho tới khi đủ K document. Ghi rõ cách xử lý vì nó làm thay đổi Precision@K, Recall@K, MRR và nDCG.

## 7. Đóng băng cấu hình EmbeddingModel

Embedding model quyết định không gian vector. Cần lưu:

- Provider và endpoint logic.
- Model name và version/deployment.
- Số chiều vector.
- Các tùy chọn ảnh hưởng đầu ra như input type hoặc dimensions.
- Phiên bản adapter/Spring AI.
- Cách xử lý batch, retry và normalization nếu có.

Ví dụ:

~~~yaml
embedding:
  provider: provider-a
  model: embedding-model-v3
  modelVersion: 2026-10
  dimensions: 1536
  normalization: provider-default
~~~

Nếu chỉ so sánh topK, filter hoặc ANN parameters, dùng cùng vector artifacts đã tạo để cô lập thay đổi retrieval. Nếu thay model hoặc model version, phải embedding lại toàn bộ corpus và query bằng cùng model mới. Không so sánh query vector từ model B với document vector từ model A trong cùng một index.

Một số provider không cho pin model implementation ở mức byte-for-byte. Khi đó, ghi thời điểm, deployment, model alias và vector artifact hash; dùng ngưỡng metric hoặc khoảng tin cậy thay vì yêu cầu mọi điểm số giống hệt tuyệt đối.

## 8. Đóng băng VectorStore và index configuration

Lưu các thông tin:

| Thành phần | Ví dụ |
|---|---|
| Backend | PostgreSQL/PGvector hoặc Redis Search |
| Backend version | PostgreSQL 16 + pgvector version cụ thể |
| Index name | knowledge-index |
| Dimensions | 1536 |
| Distance metric | COSINE |
| Index algorithm | HNSW hoặc FLAT |
| Algorithm parameters | m, efConstruction, efSearch nếu backend hỗ trợ |
| Metadata schema | Field name, kiểu và filter semantics |
| Data generation | ID của generation corpus đã nạp |

Index ANN có thể có tính gần đúng. Cùng dữ liệu và query nhưng kết quả có thể dao động do thuật toán, concurrency, build order hoặc cấu hình backend. Với benchmark cần đo chất lượng thuật toán, lưu index parameters và thực hiện nhiều lần chạy khi có biến động đáng kể.

Nếu backend hỗ trợ exact search hoặc FLAT, dùng nó làm tham chiếu để phân biệt lỗi dữ liệu/embedding với lỗi recall của ANN. Exact search tốn tài nguyên hơn nhưng hữu ích trên corpus nhỏ hoặc sample kiểm chứng.

## 9. Đóng băng SearchRequest và pipeline reranking

SearchRequest phải được ghi cùng benchmark:

- Query text và query preprocessing version.
- topK.
- Similarity threshold nếu dùng.
- Filter expression và metadata context.
- Các tham số riêng của backend nếu có.
- Reranker model/version và số candidate đầu vào.
- Số kết quả cuối được đưa vào context.

Ví dụ cấu hình:

~~~yaml
retrieval:
  topK: 20
  similarityThreshold: null
  filterPolicyVersion: tenant-filter-2
  reranker:
    enabled: true
    model: reranker-v2
    modelVersion: 2026-09
    candidateK: 20
    outputK: 5
~~~

Khi so sánh candidate retrieval, đo metric trước reranker. Khi so sánh reranker, giữ nguyên candidate list đầu vào nếu có thể. Điều này giúp biết cải thiện đến từ bước lấy candidate hay bước sắp xếp lại.

Nếu filterExpression thay đổi, đó là thay đổi phạm vi dữ liệu được phép tìm. Cần kiểm tra cả chất lượng và tính đúng đắn của access scope; không xem việc trả nhiều kết quả hơn bằng cách bỏ filter tenant là cải thiện retrieval.

## 10. Tạo baseline có thể tái sử dụng

Baseline là kết quả tham chiếu của một cấu hình được chấp nhận. Một baseline record nên lưu:

- Run ID và timestamp.
- Git commit hoặc release version.
- Corpus, query set và qrels version.
- Embedding model và vector artifact version.
- Backend/index/SearchRequest configuration.
- Evaluator version và metric definitions.
- Kết quả tổng thể và theo query group.
- Latency, throughput, error rate và resource observations.

Ví dụ:

~~~yaml
baselineId: retrieval-baseline-2026-11
corpusVersion: knowledge-2026-11-01
querySetVersion: retrieval-queries-3
qrelsVersion: qrels-5
embeddingVersion: embedding-model-v3-2026-10
indexVersion: pgvector-hnsw-4
evaluatorVersion: retrieval-evaluator-2
metrics:
  precisionAt5: 0.82
  recallAt10: 0.91
  mrrAt10: 0.88
  ndcgAt10: 0.86
latencyMs:
  p50: 42
  p95: 115
~~~

Các giá trị metric ở trên chỉ minh họa cấu trúc baseline, không phải ngưỡng chuẩn cho mọi sản phẩm. Baseline chính thức phải được tạo từ lần chạy đã xác minh trên dữ liệu và cấu hình thực tế của dự án.

Không ghi đè baseline đã được chấp nhận. Khi candidate được duyệt, tạo baseline version mới và giữ lại lịch sử để có thể so sánh qua nhiều release.

## 11. Chạy cùng bộ query trên baseline và candidate

Một lượt regression cần:

1. Khôi phục hoặc tạo đúng corpus snapshot.
2. Dùng vector artifacts đúng model version.
3. Tạo index theo cấu hình candidate.
4. Chạy cùng query set, filter và topK.
5. Lưu ranked IDs, scores, metadata cần thiết và thời gian từng query.
6. Tính metric bằng cùng evaluator version.
7. Đối chiếu với baseline theo query và theo nhóm.

Nếu baseline và candidate dùng hai index riêng, bảo đảm cả hai được nạp cùng một corpus generation. Nếu dùng chung backend, tách index/namespace để không ghi đè dữ liệu của nhau.

Lưu kết quả raw theo query, không chỉ lưu số trung bình. Raw ranking giúp điều tra query nào mất tài liệu, tài liệu nào bị tụt hạng và filter nào làm thay đổi tập kết quả.

## 12. Đo Precision@K, Recall@K, MRR và nDCG

Các metric nên được tính theo cùng định nghĩa trong mọi lần chạy:

\[
P@K = \frac{\text{relevant results in top K}}{K}
\]

\[
R@K = \frac{\text{relevant results in top K}}{\text{all judged relevant documents}}
\]

\[
RR(q) = \frac{1}{rank_{\text{first relevant}}}
\]

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR(q)
\]

Với relevance grade nhiều mức:

\[
DCG@K = \sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@K = \frac{DCG@K}{IDCG@K}
\]

Precision đo độ sạch của topK; Recall đo độ bao phủ; MRR chú trọng kết quả liên quan đầu tiên; nDCG đo chất lượng thứ hạng với nhiều mức liên quan. Chọn metric chính theo mục tiêu retrieval và dùng các metric còn lại làm guardrail.

Khi báo cáo, ghi rõ cutoff, ngưỡng relevance, granularity, quy tắc deduplication, chính sách unjudged và cách xử lý query không có đáp án. Nếu các quy ước này thay đổi, số liệu không còn so sánh trực tiếp với baseline cũ.

## 13. So sánh theo từng query thay vì chỉ nhìn trung bình

Một điểm trung bình có thể che giấu hồi quy nghiêm trọng ở một nhóm câu hỏi. Với mỗi queryId, lưu:

- Baseline ranking và candidate ranking.
- Baseline metric và candidate metric.
- Delta metric.
- Tài liệu liên quan bị mất hoặc tụt hạng.
- Tài liệu nhiễu mới xuất hiện.
- Latency và trạng thái lỗi.

Ví dụ bảng so sánh:

| Query | Baseline nDCG@10 | Candidate nDCG@10 | Delta | Nhận xét |
|---|---:|---:|---:|---|
| q-refund-window | 0.92 | 0.90 | -0.02 | Gần như ổn định |
| q-payment-method | 0.88 | 0.61 | -0.27 | Mất tài liệu hướng dẫn chính |
| q-account-access | 0.79 | 0.83 | +0.04 | Cải thiện |

Các giá trị trên chỉ là ví dụ minh họa. Khi delta âm lớn, xem lại query, filter, corpus, vector và thứ hạng thay đổi trước khi kết luận nguyên nhân. Một query bị lỗi do timeout phải được báo là lỗi thực thi, không tính như truy vấn thành công có zero result.

## 14. Thiết lập ngưỡng phát hiện hồi quy

Ngưỡng cần phản ánh mức giảm có ý nghĩa với sản phẩm. Có thể dùng:

- **Absolute threshold:** metric không được thấp hơn một giá trị tối thiểu.
- **Relative threshold:** metric không được giảm quá một tỷ lệ so với baseline.
- **Per-query guardrail:** không cho phép một nhóm query quan trọng giảm quá mức.
- **Operational threshold:** p95 latency, timeout rate hoặc error rate không vượt ngưỡng.

Ví dụ chính sách minh họa:

~~~yaml
regressionPolicy:
  primaryMetric: ndcgAt10
  minimumPrimaryMetric: 0.82
  maxRelativeDrop:
    recallAt10: 0.03
    precisionAt5: 0.05
  latency:
    maxP95IncreasePercent: 15
  criticalQueryGroups:
    policy-and-compliance:
      maxNdcgDrop: 0.02
~~~

Không sao chép ngưỡng ví dụ vào production mà không đo baseline và thống nhất với chủ sản phẩm. Với một query set nhỏ, metric có thể dao động mạnh; cần kết hợp ngưỡng với số lượng mẫu và độ không chắc chắn.

Có thể bootstrap theo query để ước lượng khoảng tin cậy cho delta giữa candidate và baseline. Dùng paired comparison: mỗi query được chạy ở cả hai cấu hình, sau đó tính chênh lệch trên cùng query. Cách này giảm nhiễu do hai cấu hình nhận các câu hỏi khác nhau.

Không chỉ nhìn việc trung bình vượt ngưỡng. Một nhóm query quan trọng có thể giảm mạnh dù macro-average toàn bộ vẫn đạt.

## 15. Phân biệt hồi quy chất lượng và biến động hạ tầng

Kết quả benchmark có thể xấu đi do dữ liệu hoặc thuật toán, nhưng cũng có thể do backend quá tải, container chưa sẵn sàng hoặc mạng chậm.

Phân biệt các trạng thái:

| Trạng thái | Biểu hiện | Cách xử lý |
|---|---|---|
| Quality regression | Query chạy thành công nhưng ranking/metric giảm | Phân tích corpus, embedding, index, filter và reranker |
| Infrastructure regression | Latency, timeout hoặc error rate tăng | Kiểm tra tài nguyên, mạng, pool và backend |
| Data mismatch | Corpus, qrels hoặc vector artifact khác baseline | Hủy so sánh và dựng lại đúng snapshot |
| Evaluator mismatch | Metric definition hoặc deduplication đổi | Chạy lại bằng evaluator version cố định |
| Incomplete run | Có query lỗi hoặc thiếu kết quả | Đánh dấu run không hợp lệ, không gán lỗi thành no-result |

Chỉ so sánh quality metric trên các query chạy thành công theo cùng điều kiện. Đồng thời báo cáo tỷ lệ query thành công; nếu candidate timeout nhiều hơn, không được loại các query lỗi rồi tuyên bố chất lượng tăng mà bỏ qua failure rate.

## 16. Lưu kết quả raw và khả năng tái hiện

Một kết quả raw cho mỗi query có thể chứa:

~~~json
{
  "runId": "candidate-2026-11-29-01",
  "queryId": "q-refund-window",
  "corpusVersion": "knowledge-2026-11-01",
  "querySetVersion": "retrieval-queries-3",
  "configVersion": "pgvector-hnsw-candidate-5",
  "status": "SUCCESS",
  "latencyMs": 48,
  "rankedResults": [
    {
      "documentId": "refund-policy-eligibility",
      "rank": 1,
      "score": 0.91
    },
    {
      "documentId": "refund-process",
      "rank": 2,
      "score": 0.86
    }
  ]
}
~~~

Không cần lưu toàn bộ văn bản nhạy cảm trong report. Có thể lưu ID, score, hash và metadata đã được phép; nội dung đầy đủ nằm trong corpus test có kiểm soát.

Để tái hiện, cần có:

- Manifest corpus và query set.
- Qrels version.
- Vector artifacts hoặc khả năng tái tạo chúng.
- Index configuration và backend version.
- SearchRequest configuration.
- Evaluator version.
- Raw result theo query.
- Log/trace của query lỗi.

Nếu provider không bảo đảm embedding giống hệt qua thời gian, lưu vector artifact đã tạo để benchmark retrieval-only. Khi cần đánh giá lại provider, tạo một benchmark riêng có model/time metadata và so sánh chất lượng trên một corpus được tái embedding đồng bộ.

## 17. Tích hợp với Spring AI VectorStore

Spring AI cung cấp VectorStore và SearchRequest để chạy cùng một query qua cấu hình được chọn:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class BenchmarkRetriever {

    private final VectorStore vectorStore;

    public BenchmarkRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String query,
            int topK,
            String filterExpression) {

        SearchRequest.Builder builder = SearchRequest.builder()
            .query(query)
            .topK(topK);

        if (filterExpression != null && !filterExpression.isBlank()) {
            builder.filterExpression(filterExpression);
        }

        return vectorStore.similaritySearch(builder.build());
    }
}
~~~

Evaluator nhận danh sách Document theo đúng thứ tự backend trả về, chuyển thành ranked IDs ở granularity đã chọn rồi tính metric. Ghi lại SearchRequest thực tế để tránh benchmark hiển thị một cấu hình nhưng service lại áp dụng filter hoặc topK khác.

Nếu ứng dụng có nhiều VectorStore bean, inject đúng bean bằng qualifier hoặc một adapter benchmark riêng. Không để benchmark vô tình chạy trên backend local do auto-configuration chọn thay vì backend candidate đang cần đánh giá.

## 18. Cấu trúc bộ chạy benchmark

Có thể tách benchmark thành các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| Dataset loader | Đọc corpus manifest, query set và qrels |
| Environment verifier | Kiểm tra backend, index và phiên bản |
| Retrieval runner | Chạy query qua VectorStore |
| Result normalizer | Chuẩn hóa thứ hạng và deduplicate |
| Metric evaluator | Tính Precision, Recall, MRR và nDCG |
| Regression comparator | So sánh candidate với baseline |
| Report writer | Lưu summary, raw results và failure details |

Pseudo flow:

~~~text
load baseline manifest
load candidate manifest
assert same corpus/query/qrels/evaluator versions
verify candidate backend and index

for each query in fixed query set:
    execute candidate SearchRequest
    record status, ranked IDs, scores and latency
    if execution succeeded:
        normalize ranking
        calculate query metrics
    else:
        record execution failure

aggregate metrics by query and query group
compare candidate metrics with baseline
apply quality and operational guardrails
write immutable benchmark report
return PASS, REGRESSION or INVALID_RUN
~~~

Khi so sánh embedding model mới, manifest có thể khác embeddingVersion nhưng corpus source snapshot, query set và qrels vẫn phải tương đương. Vector artifacts và index phải được tạo lại đồng bộ bằng model candidate. Comparator cần biết đây là model comparison để không yêu cầu vector artifacts giống baseline.

## 19. Chạy hồi quy trong CI/CD

Một pipeline CI có thể tổ chức:

1. **Validate manifests:** kiểm tra corpus, query, qrels và evaluator version.
2. **Prepare backend:** khởi chạy Testcontainers hoặc môi trường vector test cô lập.
3. **Load snapshot:** nạp corpus/vector artifacts theo manifest.
4. **Verify index:** kiểm tra dimensions, metadata schema, index type và backend version.
5. **Run benchmark:** chạy toàn bộ query set với cấu hình candidate.
6. **Evaluate:** tính metric và latency.
7. **Compare:** so với baseline và áp dụng regression policy.
8. **Publish report:** lưu report, raw ranking và thông tin cấu hình.
9. **Gate release:** chặn hoặc yêu cầu xem xét nếu vượt ngưỡng.

Có thể chia hai mức:

- **Pull request smoke benchmark:** tập query nhỏ, nhanh, tập trung vào các trường hợp quan trọng và lỗi rõ ràng.
- **Scheduled/full benchmark:** toàn bộ query set, phân tích theo nhóm, nhiều lần chạy nếu ANN có biến động và đo latency sâu hơn.

Không cập nhật baseline tự động ngay khi candidate chạy xong. Baseline mới chỉ được tạo sau khi kết quả được xem xét và chấp nhận. Nếu không, một hồi quy có thể trở thành chuẩn mới mà không ai nhận ra.

## 20. Xử lý ANN và tính không xác định

Approximate nearest neighbor có thể không trả cùng thứ hạng tuyệt đối ở mọi lần chạy, nhất là khi index được xây dựng khác thứ tự hoặc backend thay đổi tài nguyên. Để kiểm soát:

- Pin phiên bản backend và tham số index.
- Dùng cùng corpus và vector artifacts.
- Tránh chạy benchmark khi index đang rebuild hoặc backend quá tải.
- Dùng exact search làm tham chiếu khi có thể.
- Chạy lặp nhiều lần với ANN nếu biến động đáng kể.
- Báo cáo trung bình và độ lệch của metric/latency.
- Đặt ngưỡng dựa trên biến động nền đã đo, không chọn tùy ý.

Nếu một thay đổi chỉ cải thiện một lần chạy nhưng kết quả các lần khác dao động lớn, chưa đủ bằng chứng để kết luận cải thiện bền vững. Ghi số lần chạy và điều kiện môi trường trong report.

## 21. Phân tích nguyên nhân khi phát hiện hồi quy

Khi metric giảm, phân tích theo thứ tự:

1. **Kiểm tra run validity:** corpus, query set, qrels, filter và evaluator có đúng version không?
2. **Kiểm tra dữ liệu:** số source/chunk, hash và generation có khớp không?
3. **Kiểm tra embedding:** model, dimensions và vector artifacts có tương thích không?
4. **Kiểm tra index:** schema, distance metric, ANN parameters và trạng thái index.
5. **Kiểm tra query:** preprocessing, topK, threshold và filter.
6. **Kiểm tra reranker:** candidate input, model version và outputK.
7. **Kiểm tra hạ tầng:** latency, timeout, pool, CPU, RAM và backend logs.
8. **Phân tích query-level:** tài liệu liên quan nào bị mất hoặc tụt hạng?

Thay đổi từng yếu tố trong một thử nghiệm có kiểm soát để xác định nguyên nhân. Nếu đồng thời đổi chunker, embedding model, index và threshold, không thể biết yếu tố nào làm metric tăng hoặc giảm.

## 22. Quyết định PASS, REGRESSION hoặc INVALID_RUN

Không nên chỉ có trạng thái pass/fail chung. Ba kết quả giúp phân biệt:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| PASS | Run hợp lệ và tất cả guardrail đạt | Cho phép bước review/release tiếp theo |
| REGRESSION | Run hợp lệ nhưng metric hoặc operational threshold vi phạm | Điều tra, điều chỉnh hoặc rollback |
| INVALID_RUN | Dataset/config mismatch, backend lỗi hoặc thiếu query result | Sửa môi trường và chạy lại; không dùng làm bằng chứng chất lượng |

Nếu một query timeout, không được gán metric bằng 0 rồi gọi đó là quality regression mà không phân biệt execution failure. Báo cả failure rate và chất lượng trên các query thành công; release gate có thể chặn vì reliability dù chất lượng ranking của phần thành công không đổi.

Một report nên có summary:

~~~yaml
runId: candidate-2026-11-29-01
status: REGRESSION
baselineId: retrieval-baseline-2026-11
candidateConfig: pgvector-hnsw-candidate-5
validQueries: 198
failedQueries: 2
metrics:
  ndcgAt10:
    baseline: 0.86
    candidate: 0.81
    delta: -0.05
  recallAt10:
    baseline: 0.91
    candidate: 0.88
    delta: -0.03
latency:
  p95BaselineMs: 115
  p95CandidateMs: 128
violations:
  - ndcgAt10 below minimum threshold
~~~

Đây là report minh họa cấu trúc. Kết luận thực tế phải dựa trên kết quả được tính từ benchmark của dự án.

## 23. Bảo vệ dữ liệu và tính toàn vẹn của benchmark

Query và corpus có thể chứa thông tin nội bộ hoặc dữ liệu người dùng. Khi lưu benchmark artifacts:

- Chỉ dùng snapshot đã được phép cho môi trường test.
- Ẩn hoặc giả danh thông tin cá nhân nếu không cần cho đánh giá.
- Không lưu API key, token hoặc credentials trong manifest.
- Giới hạn quyền đọc corpus và raw results.
- Không gửi nội dung nhạy cảm tới provider bên ngoài nếu chưa được phép.
- Lưu hash hoặc ID thay cho nội dung đầy đủ khi có thể.
- Giữ lịch sử thay đổi qrels và người phê duyệt.

Qrels là tài sản đánh giá quan trọng. Thay đổi nhãn có thể làm metric thay đổi mà không có thay đổi phần mềm; vì vậy cần version hóa và review như dữ liệu chuẩn.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Corpus thay đổi giữa hai lần chạy | Delta không chỉ do cấu hình retrieval | Pin snapshot và hash |
| Query set thay đổi âm thầm | Metric không còn so sánh được | Version hóa query set |
| Qrels chỉ phản ánh kết quả baseline | Thiên lệch đánh giá | Tạo candidate pool đa dạng và review nhãn |
| Dùng vector từ hai model trong cùng phép so sánh | Vector không cùng không gian | Re-embed toàn bộ corpus/query đồng bộ |
| Chỉ lưu metric trung bình | Không tìm được query gây hồi quy | Lưu ranked IDs và metric từng query |
| Không ghi filter expression | Có thể so sánh phạm vi dữ liệu khác nhau | Version hóa SearchRequest và filter |
| Đếm chunk thay cho document | Nhiều chunk của một nguồn làm phồng hit | Chọn granularity và deduplicate |
| Xem timeout như no-result | Che giấu lỗi hạ tầng | Tách SUCCESS_NO_RESULTS và SEARCH_FAILURE |
| Chấp nhận baseline tự động | Hồi quy bị ghi nhận thành chuẩn | Duyệt trước khi promote baseline |
| Chạy ANN khi index đang rebuild | Metric và latency thiếu ổn định | Chờ readiness và ghi trạng thái index |
| Chỉ đo chất lượng, bỏ qua latency | Cải thiện ranking nhưng làm hệ thống quá chậm | Dùng quality và operational guardrails |

## 25. Quy trình đánh giá hồi quy truy xuất

~~~mermaid
flowchart TD
    A["Chọn baseline đã được duyệt"] --> B["Nạp corpus, query set và qrels đã version hóa"]
    B --> C["Xác minh embedding và index configuration"]
    C --> D["Chạy cùng SearchRequest trên candidate"]
    D --> E["Lưu ranked IDs, scores, latency và errors"]
    E --> F["Tính Precision@K, Recall@K, MRR và nDCG"]
    F --> G["So sánh theo query và query group"]
    G --> H["Áp dụng quality và latency guardrails"]
    H --> I{"Run hợp lệ và đạt ngưỡng?"}
    I -->|Có| J["PASS và gửi review"]
    I -->|Không, run hợp lệ| K["REGRESSION: điều tra hoặc rollback"]
    I -->|Thiếu dữ liệu/cấu hình sai| L["INVALID_RUN: sửa môi trường và chạy lại"]
    J --> M["Duyệt và tạo baseline version mới"]
~~~

Trình tự vận hành:

1. Chọn baseline đã được chấp nhận.
2. Khôi phục corpus, query set và qrels đúng phiên bản.
3. Xác minh embedding artifacts, backend và index.
4. Chạy candidate với cùng query, filter và cutoff.
5. Lưu raw ranking, score, latency và lỗi.
6. Tính metric và so sánh từng query.
7. Kiểm tra nhóm truy vấn quan trọng và guardrail vận hành.
8. Kết luận PASS, REGRESSION hoặc INVALID_RUN.
9. Chỉ promote candidate thành baseline sau review.

## 26. Checklist trước khi chấp nhận một thay đổi retrieval

- Corpus snapshot và content hashes được cố định.
- Parser/chunker version và chunk IDs được ghi nhận.
- Query set và qrels có version riêng.
- Rubric relevance và chính sách unjudged được công bố.
- Granularity chunk/document/passage và deduplication nhất quán.
- Embedding provider, model, version và dimensions được ghi lại.
- VectorStore backend, index, metric và ANN parameters được ghi lại.
- SearchRequest, topK, threshold và filter expression được cố định.
- Evaluator version và công thức metric không thay đổi giữa hai run.
- Có baseline immutable và raw ranking theo từng query.
- Có Precision@K, Recall@K, MRR, nDCG và latency.
- Có phân tích theo query group và query quan trọng.
- Query lỗi được tách khỏi no-result.
- Ngưỡng regression và operational guardrails được thống nhất.
- Baseline mới chỉ được tạo sau review.

## 27. Nguyên tắc áp dụng

Khi chạy đánh giá hồi quy truy xuất với bộ dữ liệu và cấu hình đã cố định:

1. Đóng băng corpus, query set, qrels và evaluator version.
2. Ghi manifest của parser, chunker, embedding model và vector index.
3. Giữ vector artifacts cố định khi chỉ so sánh tham số retrieval.
4. Re-embed toàn bộ corpus và query khi so sánh embedding model mới.
5. Chạy cùng query, filter, cutoff và quy tắc deduplication.
6. Lưu raw ranking và metric theo từng query, không chỉ số trung bình.
7. Theo dõi Precision@K, Recall@K, MRR, nDCG cùng latency và error rate.
8. Dùng paired comparison và khoảng tin cậy khi tập query đủ lớn.
9. Phân biệt quality regression, infrastructure regression và invalid run.
10. Chỉ promote baseline sau khi kết quả được review.

Đánh giá hồi quy biến thay đổi retrieval thành một phép so sánh có thể tái hiện. Khi corpus, query, nhãn relevance và cấu hình được version hóa, đội phát triển có thể biết một thay đổi đã làm kết quả tốt hơn hay xấu đi, query nào bị ảnh hưởng và nguyên nhân nằm ở embedding, chunking, index, filter hay reranking. Điều này giúp phát hành hệ thống Spring AI với bằng chứng rõ ràng về chất lượng truy xuất qua từng phiên bản.
