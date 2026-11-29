# Đo ảnh hưởng của rewrite, multi-query, hybrid search và reranker

## Vì sao phải đánh giá từng kỹ thuật truy xuất?

Một pipeline Retrieval-Augmented Generation (RAG) có thể kết hợp nhiều kỹ thuật để cải thiện khả năng tìm bằng chứng: viết lại câu hỏi (query rewriting), tạo nhiều truy vấn (multi-query), kết hợp tìm kiếm ngữ nghĩa với từ khóa (hybrid search) và xếp hạng lại kết quả (reranking). Mỗi kỹ thuật xử lý một điểm yếu khác nhau, nhưng cũng có thể làm tăng độ trễ, chi phí hoặc đưa thêm kết quả nhiễu vào context.

Không thể kết luận pipeline tốt hơn chỉ vì nó trả về nhiều Document hơn hoặc câu trả lời trông thuyết phục hơn trên vài ví dụ. Cần đo riêng tác động của từng kỹ thuật trên cùng một tập câu hỏi, corpus, quyền truy cập và cấu hình nền. Sau đó mới đánh giá tác động kết hợp và chi phí vận hành.

Ví dụ, một câu hỏi tiếp nối như “Còn trường hợp khóa cũ bị lộ thì sao?” có thể hưởng lợi từ rewrite theo lịch sử hội thoại. Multi-query có thể tìm thêm tài liệu bằng các cách diễn đạt khác nhau. Hybrid search giúp tìm chính xác tên API hoặc mã lỗi mà embedding có thể bỏ sót. Reranker có thể đưa đoạn thực sự trả lời câu hỏi lên đầu. Tuy nhiên, nếu rewrite làm mất điều kiện quan trọng, multi-query sinh truy vấn trùng lặp, hybrid fusion không cân bằng hoặc reranker đánh giá sai, chất lượng có thể giảm.

Trong module **SPRING_AI_RAG**, đánh giá truy xuất cần trả lời được bốn câu hỏi: bằng chứng có được tìm thấy không, kết quả có được xếp đúng thứ tự không, kỹ thuật nào tạo ra thay đổi và mức cải thiện có xứng đáng với chi phí không?

## Phân biệt các giai đoạn và vai trò của chúng

Bốn kỹ thuật hoạt động ở các vị trí khác nhau trong pipeline:

- **Query rewriting:** chuyển câu hỏi thành dạng rõ nghĩa hoặc độc lập hơn trước khi tìm kiếm, thường dùng lịch sử hội thoại để bổ sung chủ thể và thuật ngữ.
- **Multi-query:** tạo nhiều truy vấn thể hiện các góc nhìn hoặc cách diễn đạt khác nhau, sau đó kết hợp các tập kết quả.
- **Hybrid search:** kết hợp tín hiệu tìm kiếm ngữ nghĩa (vector) và tìm kiếm từ khóa (lexical/BM25) để tận dụng ưu điểm của cả hai.
- **Reranking:** nhận tập ứng viên đã truy xuất và sắp xếp lại theo mức độ phù hợp với câu hỏi cụ thể.

~~~mermaid
flowchart TD
    Q[Câu hỏi gốc] --> R[Query rewriting]
    R --> M[Tạo nhiều truy vấn]
    M --> V[Vector search]
    M --> L[Keyword search]
    V --> F[Hợp nhất ứng viên]
    L --> F
    F --> D[Deduplicate]
    D --> RR[Reranker]
    RR --> K[Top K cuối]
    K --> C[Context và citation]
    C --> A[ChatModel]
~~~

Không nhất thiết mọi ứng dụng đều chạy cả bốn kỹ thuật. Có thể chỉ dùng hybrid search, hoặc chỉ rewrite câu hỏi phụ thuộc lịch sử. Mỗi kỹ thuật cần được bật có điều kiện và đánh giá trên nhóm truy vấn mà nó được thiết kế để cải thiện.

Cần phân biệt chất lượng retrieval với chất lượng generation. Nếu bằng chứng đúng không xuất hiện trong tập ứng viên, ChatModel không thể dựa vào nó. Nếu bằng chứng đã có nhưng câu trả lời sai, nguyên nhân có thể nằm ở prompt, model sinh, cách định dạng context hoặc việc tổng hợp nhiều nguồn.

## Xây dựng bộ dữ liệu đánh giá có nhãn

Đánh giá có ý nghĩa cần một tập câu hỏi đại diện và nhãn bằng chứng chuẩn (qrels). Mỗi mẫu nên ghi câu hỏi, ngữ cảnh hội thoại nếu có, phạm vi người dùng, các Document hoặc chunk liên quan và mức độ liên quan của từng kết quả.

Một bản ghi đánh giá có thể gồm:

| Trường | Nội dung |
|---|---|
| `query_id` | Định danh ổn định của câu hỏi |
| `question` | Câu hỏi gốc |
| `conversation_history` | Các lượt lịch sử cần thiết, nếu thử rewrite |
| `tenant_scope` | Phạm vi dữ liệu đã được phép dùng trong test |
| `relevant_document_ids` | ID các Document có thể hỗ trợ câu trả lời |
| `relevance_grade` | Mức liên quan, ví dụ 0–3 |
| `expected_facts` | Các dữ kiện cần có để trả lời đúng |
| `query_category` | Nhóm câu hỏi như hội thoại, identifier, đa ý hoặc đa ngôn ngữ |

Ví dụ:

~~~json
{
  "query_id": "q-014",
  "question": "Nếu khóa cũ bị lộ thì cần làm gì?",
  "conversation_history": [
    "Tôi đang tìm hiểu quy trình xoay vòng API key của dịch vụ thanh toán."
  ],
  "relevant_document_ids": [
    "api-key-policy-v3-chunk-12",
    "incident-runbook-v2-chunk-08"
  ],
  "relevance_grade": {
    "api-key-policy-v3-chunk-12": 3,
    "incident-runbook-v2-chunk-08": 2
  },
  "query_category": "contextual_follow_up"
}
~~~

Nhãn 0–3 là một quy ước ví dụ: 0 không liên quan, 1 có liên quan nhẹ, 2 hữu ích, 3 trực tiếp hỗ trợ trả lời. Nhóm đánh giá cần thống nhất hướng dẫn gán nhãn và có thể dùng hai người đánh giá độc lập cho câu hỏi quan trọng. Bất đồng cần được rà soát thay vì tự động coi nhãn do một người tạo là chân lý.

Tập đánh giá nên có cả truy vấn dễ và khó:

- Câu hỏi độc lập, câu hỏi tiếp nối và câu hỏi có đại từ mơ hồ.
- Tên class, method, endpoint, mã lỗi và chuỗi cấu hình cần khớp chính xác.
- Câu hỏi cần tổng hợp nhiều tài liệu hoặc nhiều phần bằng chứng.
- Câu hỏi tiếng Việt tìm trong tài liệu tiếng Anh và ngược lại nếu hệ thống hỗ trợ.
- Câu hỏi ngoài phạm vi corpus, câu hỏi thiếu thông tin và câu hỏi có giả định sai.
- Tài liệu mới/cũ, phiên bản khác nhau và các trường hợp filter metadata.

Không chỉ tạo câu hỏi bằng cách sao chép tiêu đề tài liệu. Bộ test cần phản ánh cách người dùng thực sự đặt câu hỏi, bao gồm cách diễn đạt lại, từ viết tắt, lỗi gõ và truy vấn không có đáp án trong kho.

## Thiết lập baseline và giữ điều kiện so sánh

Trước khi thử kỹ thuật mới, cần có một baseline đơn giản và có thể tái lập. Ví dụ: dùng câu hỏi gốc, vector search, một cấu hình topN cố định, không rewrite, không multi-query, không hybrid và không reranker.

Sau đó tạo các biến thể chỉ thay đổi một yếu tố:

| Biến thể | Rewrite | Multi-query | Retrieval | Reranker |
|---|---|---|---|---|
| B0 – Baseline | Tắt | Tắt | Vector | Tắt |
| B1 – Rewrite | Bật | Tắt | Vector | Tắt |
| B2 – Multi-query | Tắt | Bật | Vector | Tắt |
| B3 – Hybrid | Tắt | Tắt | Vector + keyword | Tắt |
| B4 – Rerank | Tắt | Tắt | Vector | Bật |
| B5 – Kết hợp | Theo policy | Bật | Hybrid | Bật |

Bảng này là ma trận thử nghiệm minh họa. Cần xác định rõ B5 bật những thành phần nào và không dùng nó thay cho các thử nghiệm đơn lẻ. Nếu B5 tốt hơn baseline, chưa thể biết kỹ thuật nào tạo ra cải thiện hoặc có tương tác giữa chúng hay không.

Giữ cố định các điều kiện sau trong từng so sánh:

- Cùng snapshot corpus, Document ID, metadata và phiên bản tài liệu.
- Cùng embedding model và cấu hình chunking, trừ khi đó là biến đang thử.
- Cùng tenant/filter và chính sách quyền truy cập.
- Cùng số ứng viên hoặc cùng ngân sách tài nguyên khi mục tiêu là so sánh công bằng.
- Cùng bộ câu hỏi, nhãn relevance và quy tắc loại dữ liệu.
- Cùng model generation, prompt và context budget khi đo end-to-end.
- Ghi lại model ID, tham số, phiên bản adapter và cấu hình index.

Nếu thay topK, chunk size, embedding model và reranker cùng lúc, kết quả không thể quy cho một kỹ thuật cụ thể. Mỗi run cần lưu cấu hình để tái lập và đối chiếu.

## Các metric đánh giá retrieval

### Hit Rate và Recall@K

**Hit Rate@K** đo tỷ lệ câu hỏi có ít nhất một tài liệu liên quan xuất hiện trong K kết quả đầu. Chỉ số này trả lời câu hỏi “có tìm thấy ít nhất một bằng chứng không?”.

**Recall@K** đo tỷ lệ bằng chứng liên quan được tìm thấy trong K kết quả đầu so với tổng số bằng chứng liên quan đã gán nhãn:

`Recall@K = số tài liệu liên quan trong top K / tổng số tài liệu liên quan`

Nếu một câu hỏi có bốn Document liên quan và top 10 chứa ba Document trong số đó, Recall@10 là 0,75. Recall quan trọng khi câu trả lời cần nhiều nguồn hoặc nhiều phần bằng chứng.

### Precision@K

Precision@K đo tỷ lệ kết quả trong top K thực sự liên quan:

`Precision@K = số tài liệu liên quan trong top K / K`

Nếu hệ thống trả ít hơn K kết quả, cần thống nhất cách tính: có thể dùng số kết quả thực tế làm mẫu số và báo thêm result count. Không trộn các quy ước giữa các run.

Precision cao nghĩa là tập kết quả ít nhiễu hơn; Recall cao nghĩa là tìm được nhiều bằng chứng liên quan hơn. Hai mục tiêu có thể đánh đổi. Reranker thường được kỳ vọng cải thiện Precision ở top nhỏ; candidate retrieval cần giữ Recall ở tập rộng.

### MRR

Mean Reciprocal Rank (MRR) đo vị trí của kết quả liên quan đầu tiên:

`RR(q) = 1 / rank của kết quả liên quan đầu tiên`

`MRR = trung bình RR(q) trên các câu hỏi`

Nếu bằng chứng đầu tiên xuất hiện ở vị trí 1, reciprocal rank là 1; ở vị trí 4 là 0,25. MRR hữu ích khi người dùng hoặc pipeline cần thấy ít nhất một bằng chứng tốt ở vị trí cao.

### nDCG@K

Normalized Discounted Cumulative Gain (nDCG@K) đánh giá thứ hạng khi các tài liệu có nhiều mức độ liên quan khác nhau. Kết quả rất liên quan ở đầu danh sách có giá trị hơn kết quả tương tự ở cuối.

Có thể tính DCG với gain dựa trên relevance grade, thường dùng công thức gain giảm dần theo thứ hạng và chuẩn hóa theo thứ hạng lý tưởng (IDCG). nDCG nằm trong khoảng 0–1 theo quy ước phổ biến; càng gần 1, thứ tự càng gần lý tưởng.

### Metric bổ sung

| Metric | Dùng để trả lời |
|---|---|
| MAP@K | Toàn bộ các kết quả liên quan được xếp tốt đến mức nào qua nhiều truy vấn? |
| Candidate coverage | Có bao nhiêu câu hỏi có ít nhất một bằng chứng trong tập ứng viên trước reranking? |
| Unique document ratio | Multi-query/hybrid tạo ra bao nhiêu kết quả duy nhất sau deduplication? |
| Duplicate rate | Bao nhiêu kết quả lặp lại giữa các truy vấn hoặc nguồn? |
| No-result rate | Bao nhiêu truy vấn hoàn tất nhưng không tìm thấy kết quả? |
| Citation support rate | Citation có trỏ đến tài liệu thực sự hỗ trợ phát biểu không? |

Không chỉ báo cáo một metric. Ví dụ, Recall@20 tăng nhưng Precision@5 giảm có thể cho thấy candidate set rộng hơn nhưng thứ hạng đầu nhiễu hơn. Cần xem nhiều K và kết hợp với chi phí.

## Đo tác động của query rewriting

Rewrite nhằm làm rõ câu hỏi trước retrieval. Đánh giá nên tập trung vào nhóm truy vấn phụ thuộc ngữ cảnh, nhưng vẫn kiểm tra các câu hỏi đã độc lập để phát hiện tác dụng phụ.

Thiết kế thử nghiệm:

1. Chạy baseline bằng câu hỏi gốc.
2. Chạy cùng câu hỏi với rewrite dựa trên lịch sử đã được xác thực.
3. Dùng cùng retriever, filter, topK và corpus.
4. Lưu cả câu hỏi gốc và rewritten query trong trace được bảo vệ.
5. Đo Recall@K, MRR, nDCG và tỷ lệ truy vấn bị viết lại sai.
6. Đánh giá thêm thời gian và token của model rewrite.

Ngoài metric retrieval, cần đánh giá **rewrite preservation**: truy vấn mới có giữ đúng chủ thể, ý định, phiên bản, thời gian và điều kiện trong câu hỏi gốc không? Một truy vấn dài hơn không đồng nghĩa tốt hơn. Có thể chấm các thuộc tính như:

- Chủ thể được bổ sung có thực sự xuất hiện trong lịch sử không?
- Điều kiện mới nhất có được giữ nguyên không?
- Identifier chính xác như tên method hoặc mã lỗi có bị sửa không?
- Rewrite có thêm giả định hoặc dữ kiện không có căn cứ không?
- Câu hỏi vốn đã độc lập có bị biến đổi không cần thiết không?

Nên báo cáo riêng kết quả trên contextual follow-up và standalone query. Nếu rewrite chỉ cải thiện nhóm hội thoại mà làm giảm nhóm identifier, có thể chỉ bật rewrite khi phát hiện câu hỏi phụ thuộc ngữ cảnh. Khi đầu ra không hợp lệ hoặc model rewrite timeout, dùng câu hỏi gốc theo chính sách fallback đã định nghĩa.

## Đo tác động của multi-query

Multi-query tạo nhiều truy vấn từ một câu hỏi, thường để bao phủ các cách diễn đạt hoặc khía cạnh khác nhau. Các tập kết quả được hợp nhất và khử trùng lặp trước khi reranking hoặc chọn context.

Ví dụ câu hỏi “Làm sao xử lý API key bị lộ?” có thể tạo truy vấn con:

- Quy trình thu hồi API key bị lộ.
- Cách cấp và phân phối credential thay thế.
- Cách cập nhật dịch vụ đang sử dụng key cũ.
- Cách kiểm tra và giám sát sau khi rotate key.

Cần đánh giá:

- **Recall của hợp tập:** union các kết quả có tìm thêm bằng chứng liên quan không?
- **Marginal recall gain:** mỗi truy vấn bổ sung tìm thêm bao nhiêu bằng chứng mới?
- **Duplicate rate:** các truy vấn có trả lại cùng chunk quá nhiều không?
- **Query diversity:** các truy vấn có thực sự bao phủ các khía cạnh khác nhau không?
- **Question drift:** truy vấn con có rời khỏi ý định ban đầu không?
- **Cost per query:** số lần search và token tạo truy vấn tăng bao nhiêu?

Có thể đo recall sau khi hợp nhất các danh sách trước rerank. Nếu multi-query chỉ tăng số Document nhưng không tăng số bằng chứng liên quan duy nhất, lợi ích có thể thấp. Nếu truy vấn con tìm các tài liệu khác nhau nhưng đều hữu ích cho câu hỏi nhiều phần, recall và coverage có thể tăng rõ.

Khi tạo nhiều truy vấn, cần giới hạn số lượng, loại bỏ truy vấn trùng hoặc gần trùng và giữ nguyên các identifier quan trọng. Không cho model tự tạo điều kiện tenant hoặc filter quyền. Mọi truy vấn con phải dùng cùng retrieval scope đã được xác thực.

## Đo tác động của hybrid search

Hybrid search kết hợp vector retrieval và lexical retrieval. Vector search phù hợp với diễn đạt tương đương về ngữ nghĩa; keyword search hữu ích với tên API, mã lỗi, từ viết tắt và cụm từ chính xác.

Có thể so sánh ba nhánh:

1. Vector-only.
2. Keyword-only.
3. Hybrid vector + keyword.

Không nên chỉ cộng trực tiếp score vector và BM25 nếu chúng có thang đo khác nhau. Một phương pháp phổ biến là Reciprocal Rank Fusion (RRF), kết hợp thứ hạng của từng danh sách:

`RRF(d) = Σ 1 / (k + rank_i(d))`

Trong đó rank_i(d) là thứ hạng Document d trong danh sách của nguồn i; k là hằng số làm giảm ảnh hưởng của các vị trí đầu. RRF dùng thứ hạng thay vì giả định score của các nguồn cùng thang đo.

Đánh giá hybrid cần đo:

- Recall@N của vector-only, keyword-only và hybrid.
- Precision@K và nDCG@K sau fusion.
- Tỷ lệ truy vấn identifier được cải thiện.
- Số Document duy nhất sau deduplication.
- Tác động của trọng số hoặc tham số fusion nếu có.
- Độ trễ của từng nhánh và tổng độ trễ.

Phân nhóm truy vấn rất quan trọng. Hybrid có thể cải thiện mạnh câu hỏi chứa mã lỗi, method hoặc tên cấu hình, nhưng ít thay đổi với câu hỏi khái niệm chung. Kết quả trung bình toàn tập có thể che khuất khác biệt này.

## Đo tác động của reranker

Reranker nhận tập ứng viên topN và sắp xếp lại theo mức phù hợp với query. Cần đánh giá cả candidate set trước rerank và thứ hạng sau rerank.

Thử nghiệm cơ bản:

1. Chạy retriever để tạo cùng một tập ứng viên cho hai nhánh.
2. Nhánh A giữ thứ tự retrieval ban đầu.
3. Nhánh B chạy reranker trên đúng tập ứng viên đó.
4. So sánh MRR, nDCG@K, Precision@K và answer evidence rate ở K cuối.
5. Đo thời gian rerank, số lượt gọi, token hoặc chi phí model.

Giữ nguyên candidate set là điều kiện quan trọng. Nếu nhánh rerank cũng dùng retriever khác hoặc topN khác, không thể biết cải thiện đến từ tập ứng viên hay thuật toán xếp hạng.

Reranker không thể phục hồi tài liệu không có trong topN. Vì vậy, luôn đo Recall@N trước rerank. Nếu Recall@N thấp, cần cải thiện query, filter, chunking, embedding, hybrid hoặc tăng N có kiểm soát trước khi kết luận reranker kém.

Cũng cần đo trường hợp reranker làm giảm chất lượng: bằng chứng đúng bị đẩy xuống dưới topK, tài liệu có thẩm quyền bị đánh giá thấp hoặc passage chứa identifier chính xác bị coi là ít liên quan vì câu chữ ngắn. Hãy phân tích lỗi theo loại query và nguồn.

## Đo tương tác giữa các kỹ thuật

Các kỹ thuật có thể bổ trợ hoặc triệt tiêu nhau. Rewrite có thể giúp vector search nhưng làm mất identifier cần cho keyword search. Multi-query có thể tăng recall cho hybrid nhưng cũng nhân bản nhiều kết quả. Reranker có thể sắp xếp tập hợp nhất tốt hơn, nhưng chi phí tăng theo số ứng viên.

Không chỉ thử từng kỹ thuật riêng lẻ; sau khi có kết quả đơn lẻ, hãy thử các tổ hợp có lý do:

| Tổ hợp | Giả thuyết cần kiểm chứng |
|---|---|
| Rewrite + vector | Câu hỏi tiếp nối rõ hơn giúp embedding truy xuất tốt hơn |
| Multi-query + vector | Nhiều cách diễn đạt tăng candidate recall |
| Vector + keyword | Bù điểm yếu ngữ nghĩa và exact match |
| Hybrid + reranker | Tập ứng viên đa dạng được xếp hạng theo query |
| Rewrite + hybrid | Query rõ hơn cải thiện cả semantic và lexical retrieval |
| Multi-query + hybrid + reranker | Bao phủ rộng rồi chọn bằng chứng tốt nhất, nhưng có thể tăng mạnh chi phí |

Nếu nguồn lực cho phép, dùng thiết kế factorial để đo hiệu ứng chính và tương tác. Ví dụ, bật/tắt bốn thành phần tạo thành nhiều cấu hình. Không nhất thiết chạy mọi tổ hợp nếu chi phí cao; có thể chọn ablation theo giả thuyết và nhóm truy vấn quan trọng. Ghi rõ tổ hợp nào đã được thử để tránh suy diễn từ một cấu hình sang cấu hình khác.

## Ví dụ khung chạy đánh giá bằng Java

Có thể xây một harness độc lập với service production. Harness chạy cùng bộ query qua nhiều chiến lược, ghi kết quả retrieval và tính metric offline. Các interface dưới đây do ứng dụng định nghĩa để cô lập implementation Spring AI và provider cụ thể.

~~~java
import java.util.List;
import java.util.Map;

public record EvaluationQuery(
        String id,
        String question,
        List<String> history,
        Map<String, Integer> relevanceGrades) {
}

public record RetrievedItem(
        String documentId,
        double score,
        int rank) {
}

public record RetrievalRun(
        String strategy,
        String queryId,
        List<RetrievedItem> results,
        long latencyMillis,
        long estimatedCostMicros) {
}

public interface RetrievalStrategy {
    String name();

    RetrievalRun retrieve(EvaluationQuery query);
}
~~~

Một runner chạy mọi chiến lược trên cùng query set:

~~~java
import java.util.ArrayList;
import java.util.List;

public class RetrievalEvaluationRunner {

    public List<RetrievalRun> evaluate(
            List<EvaluationQuery> queries,
            List<RetrievalStrategy> strategies) {

        List<RetrievalRun> runs = new ArrayList<>();

        for (EvaluationQuery query : queries) {
            for (RetrievalStrategy strategy : strategies) {
                runs.add(strategy.retrieve(query));
            }
        }

        return List.copyOf(runs);
    }
}
~~~

Harness có thể được tích hợp với Spring AI theo từng strategy:

- Vector-only strategy gọi `VectorStore.similaritySearch(SearchRequest)`.
- Rewrite strategy gọi query rewriter rồi chuyển truy vấn mới đến retriever.
- Multi-query strategy tạo danh sách query, gọi retriever cho từng query và hợp nhất ID.
- Hybrid strategy gọi vector và keyword adapters rồi dùng fusion.
- Rerank strategy nhận candidate set đã cố định và sắp xếp lại trước khi ghi run.

Không cần đưa các thành phần đánh giá vào request production. Tách harness giúp chạy lặp trên snapshot dữ liệu, không ảnh hưởng người dùng và có thể so sánh nhiều cấu hình.

## Tính metric từ kết quả đã gán nhãn

Ví dụ hàm tính Recall@K cho một query:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RetrievalMetrics {

    public static double recallAtK(
            List<RetrievedItem> results,
            Set<String> relevantIds,
            int k) {

        if (relevantIds.isEmpty()) {
            return 0.0;
        }

        Set<String> found = new HashSet<>();

        results.stream()
                .limit(k)
                .map(RetrievedItem::documentId)
                .filter(relevantIds::contains)
                .forEach(found::add);

        return (double) found.size() / relevantIds.size();
    }

    public static double reciprocalRank(
            List<RetrievedItem> results,
            Set<String> relevantIds) {

        for (int i = 0; i < results.size(); i++) {
            if (relevantIds.contains(results.get(i).documentId())) {
                return 1.0 / (i + 1);
            }
        }

        return 0.0;
    }
}
~~~

Đây là ví dụ metric nhị phân, phù hợp khi chỉ biết Document có liên quan hay không. Nếu dùng relevance grade 0–3, hãy triển khai nDCG với gain theo grade và IDCG. Cần xử lý rõ query không có tài liệu liên quan: báo riêng nhóm no-answer hoặc dùng quy ước metric đã thống nhất, tránh để mẫu số bằng 0 làm sai trung bình.

Khi tổng hợp kết quả, tính metric theo từng query rồi lấy trung bình macro để mỗi câu hỏi có trọng số như nhau. Nếu muốn đo theo tổng số tài liệu, báo riêng micro metric. Không gộp tất cả kết quả vào một danh sách duy nhất rồi tính tỷ lệ vì query có nhiều kết quả sẽ chi phối kết quả chung.

## Đo chất lượng câu trả lời sau retrieval

Metric retrieval chưa đủ để chứng minh RAG đầu cuối tốt hơn. Sau khi cố định context budget và model sinh, cần đánh giá:

- **Correctness:** câu trả lời có đúng với sự thật và yêu cầu không?
- **Groundedness:** các phát biểu có được context hỗ trợ không?
- **Citation validity:** mã citation có thuộc tập nguồn của request không?
- **Citation support:** nguồn được gắn có thực sự hỗ trợ claim không?
- **Completeness:** các phần quan trọng của câu hỏi có được trả lời không?
- **Abstention quality:** hệ thống có nói rõ khi corpus không có bằng chứng không?

Có thể dùng đánh giá tự động bằng model judge, nhưng cần kiểm tra bằng người trên một mẫu đại diện, đặc biệt với câu hỏi nghiệp vụ hoặc rủi ro cao. Judge model cũng có thể thiên lệch hoặc bỏ sót lỗi. Không dùng một điểm tổng hợp duy nhất để che việc citation sai hoặc câu trả lời thiếu căn cứ.

Giữ cùng model sinh và prompt giữa các cấu hình retrieval khi so sánh. Nếu thay cả ChatModel, prompt và retrieval strategy, không thể xác định nguyên nhân thay đổi chất lượng.

## Đo độ trễ và chi phí

Mỗi kỹ thuật thêm công việc vào pipeline:

| Kỹ thuật | Chi phí bổ sung thường gặp |
|---|---|
| Rewrite | Một lần gọi model hoặc một bước xử lý bổ sung |
| Multi-query | Nhiều lần truy xuất và bước merge/deduplicate |
| Hybrid search | Hai nhánh search hoặc nhiều backend |
| Reranker | Chấm điểm từng candidate hoặc theo batch |
| Tổ hợp nhiều kỹ thuật | Nhiều bước nối tiếp, nhiều tài nguyên và context có thể lớn hơn |

Theo dõi ít nhất:

- p50, p95 và p99 latency cho từng stage và toàn request.
- Số lần gọi model và search backend.
- Input/output tokens của rewrite, rerank và generation.
- Số ứng viên trước/sau deduplication và reranking.
- Chi phí ước tính theo provider pricing/configuration.
- Timeout, retry, lỗi provider và tỷ lệ fallback.
- Chất lượng trên mỗi đơn vị chi phí, ví dụ số câu hỏi đạt tiêu chí groundedness trên 1.000 request hoặc trên một đơn vị ngân sách.

Không chỉ đo latency trung bình; p95/p99 cho thấy tác động với request chậm. Với multi-query hoặc parallel search, tổng thời gian phụ thuộc cả concurrency, giới hạn backend và bước chờ kết quả cuối. Cần ghi nhận thời gian từng nhánh để phát hiện nguồn gây chậm.

Chi phí nên được tính theo toàn pipeline, không chỉ số lần gọi. Một chiến lược có thể giảm số token generation nhờ context gọn hơn nhưng tăng chi phí rerank; quyết định cuối cần dựa trên chi phí tổng và chất lượng.

## Phân tích thống kê và độ tin cậy của kết quả

Hai cấu hình cần được so sánh trên cùng query set để có phép so sánh theo cặp (paired comparison). Với mỗi query, tính chênh lệch metric giữa cấu hình mới và baseline. Điều này giúp giảm nhiễu do độ khó câu hỏi khác nhau.

Có thể dùng bootstrap theo query để ước lượng khoảng tin cậy cho chênh lệch Recall@K, MRR hoặc nDCG@K. Nếu số mẫu nhỏ, một vài query khó có thể làm thay đổi mạnh trung bình; cần báo số lượng mẫu và khoảng tin cậy thay vì chỉ đưa một con số.

Nên kiểm tra:

- Số lượng query trong toàn tập và từng nhóm.
- Chênh lệch trung bình hoặc trung vị theo cặp.
- Khoảng tin cậy và độ ổn định giữa các lần chạy.
- Tác động trên nhóm query quan trọng, không chỉ trung bình chung.
- Tỷ lệ trường hợp cải thiện, không đổi và suy giảm.
- Sai khác do model rewrite/reranker không deterministic.

Nếu một kỹ thuật cải thiện 0,01 nDCG nhưng tăng p95 latency gấp đôi, cần xem lợi ích đó có đáng với trải nghiệm và ngân sách không. Nếu cải thiện lớn chỉ xuất hiện ở một nhóm truy vấn nhỏ, có thể bật kỹ thuật theo route thay vì bật toàn cục.

## Kiểm soát rò rỉ dữ liệu và tính công bằng của đánh giá

Tập đánh giá cần dùng cùng chính sách quyền như production. Không để query của tenant A tìm thấy Document tenant B chỉ vì bộ đánh giá chạy bằng service account có quyền rộng. Mỗi query test cần có scope tương ứng và qrels chỉ tham chiếu tài liệu mà người dùng giả lập được phép truy cập.

Tránh rò rỉ dữ liệu đánh giá:

- Không dùng cùng câu hỏi hoặc đáp án gán nhãn để tối ưu prompt rồi đánh giá trên chính tập đó mà không có holdout.
- Tách tập phát triển, validation và test theo tài liệu hoặc thời gian khi phù hợp.
- Tránh để các chunk gần như trùng nhau xuất hiện ở cả train/dev và test.
- Ghi phiên bản corpus và qrels để kết quả không thay đổi âm thầm.
- Không gửi nội dung nhạy cảm đến model judge hoặc dịch vụ ngoài chính sách.
- Ẩn hoặc mã hóa định danh tenant và người dùng trong báo cáo.

Với dữ liệu thay đổi thường xuyên, có thể có tập đánh giá theo snapshot và tập truy vấn gần đây. Snapshot giúp tái lập; tập gần đây phản ánh drift của corpus và cách người dùng hỏi.

## Quy trình đánh giá và quyết định đưa vào production

Một quy trình thực tế:

1. Xác định vấn đề cần cải thiện, ví dụ câu hỏi tiếp nối thiếu ngữ cảnh hoặc truy vấn chứa identifier.
2. Chọn nhóm query và xây qrels có nhãn.
3. Đo baseline với cấu hình đã khóa.
4. Bật từng kỹ thuật riêng và đo metric retrieval, answer quality, latency và cost.
5. Phân tích lỗi và nhóm query được cải thiện hoặc suy giảm.
6. Thử tổ hợp các kỹ thuật có giả thuyết bổ trợ.
7. Chọn cấu hình theo mục tiêu chất lượng và ngân sách.
8. Chạy shadow hoặc canary trên traffic phù hợp, giữ khả năng quay lại baseline.
9. Theo dõi drift, no-result rate, citation và chi phí sau triển khai.

Không triển khai chỉ vì offline metric tăng. Traffic thật có thể khác tập đánh giá, corpus có thể thay đổi và provider có thể cập nhật model. Giai đoạn shadow/canary giúp kiểm tra độ trễ, lỗi và hành vi thực tế trước khi mở rộng.

## Những lỗi thường gặp

**Chỉ so sánh câu trả lời cuối bằng cảm nhận.** Không biết retrieval có tốt hơn hay model chỉ diễn đạt khác. Đo metric retrieval và generation riêng.

**Thay nhiều thành phần cùng lúc.** Không thể quy kết cải thiện cho rewrite, multi-query, hybrid hay reranker. Dùng baseline và ablation có kiểm soát.

**Chỉ đo Precision@K.** Kết quả đầu có thể tốt nhưng bỏ sót nhiều bằng chứng. Theo dõi cả Recall@N và thứ hạng.

**Đánh giá reranker mà không cố định candidate set.** Không tách được tác động retrieval và reranking. Dùng cùng tập ứng viên khi so sánh.

**Đếm số Document thay cho recall.** Nhiều kết quả hơn có thể chỉ là trùng lặp hoặc nhiễu. Đo số ID liên quan duy nhất và qrels.

**Cộng trực tiếp score vector với BM25.** Hai score có thể khác thang đo. Dùng rank fusion hoặc phương pháp chuẩn hóa đã được đánh giá.

**Bỏ qua query drift của rewrite/multi-query.** Truy vấn mới có thể thay đổi ý định hoặc mất identifier. Đo preservation và kiểm tra theo nhóm.

**Không đo latency p95 và chi phí.** Một kỹ thuật có thể cải thiện chất lượng nhưng làm hệ thống quá chậm hoặc đắt. Theo dõi từng stage và tổng pipeline.

**Dùng tập test để liên tục điều chỉnh.** Kết quả trở nên lạc quan do overfitting. Giữ một holdout chưa dùng cho quyết định cuối.

**Không giữ snapshot corpus và cấu hình.** Không thể tái lập kết quả. Ghi version của index, model, prompt, qrels và tham số.

## Ghi nhớ

Đánh giá rewrite, multi-query, hybrid search và reranker cần baseline có thể tái lập, bộ câu hỏi có nhãn và thử nghiệm tách biệt trước khi đánh giá tổ hợp. Dùng Recall@N và candidate coverage để đo khả năng tìm thấy bằng chứng; Precision@K, MRR và nDCG@K để đo chất lượng thứ hạng; sau đó đánh giá groundedness, citation, độ trễ và chi phí đầu cuối. Rewrite cần giữ ý định, multi-query cần tăng bằng chứng duy nhất, hybrid cần kết hợp đúng tín hiệu và reranker chỉ có thể sắp xếp những ứng viên đã tìm được. Chọn kỹ thuật theo nhóm truy vấn mà nó cải thiện, xác minh bằng so sánh theo cặp và triển khai có quan sát thay vì tối ưu một metric đơn lẻ.
