# Giữ tập kiểm chứng riêng và tránh điều chỉnh chỉ để khớp bộ mẫu

Một hệ thống Spring AI RAG có thể được cải thiện liên tục bằng cách thay embedding model, chunking strategy, query transformation, metadata filter, `topK`, similarity threshold, hybrid weights hoặc reranker. Mỗi thay đổi đều có thể làm thứ hạng retrieval tốt hơn trên một bộ câu hỏi đã biết. Nhưng nếu nhóm liên tục điều chỉnh dựa trên cùng một tập câu hỏi và nhãn relevance, hệ thống có thể dần ghi nhớ đặc điểm của bộ mẫu đó mà không cải thiện khả năng xử lý câu hỏi mới.

Để đo khả năng tổng quát hóa, cần giữ riêng một tập kiểm chứng chưa được dùng để điều chỉnh. Tập phát triển (*development/validation set*) được phép dùng nhiều lần để phân tích và chọn cấu hình. Tập kiểm tra cuối (*holdout test set*) được giữ kín hoặc chỉ công bố kết quả tổng hợp ở những thời điểm đã định. Khi một thay đổi được chọn dựa trên kết quả test, test set đã trở thành một phần của vòng phát triển và không còn là phép đo độc lập cho quyết định tiếp theo.

## 1. Vì sao cần giữ tập kiểm chứng riêng?

Một benchmark không chỉ là danh sách câu hỏi. Nó gồm query, corpus snapshot, relevance judgments, quy tắc đánh giá và các quyết định về cách tính metric. Khi nhóm xem kết quả của từng query rồi chỉnh prompt, filter hoặc trọng số để cải thiện đúng những trường hợp đó, thông tin của benchmark đã ảnh hưởng đến hệ thống.

Ví dụ, một retriever có nDCG@10 thấp ở các câu hỏi về mã lỗi. Nhóm đọc các query test, thêm từ khóa đặc biệt vào query rewrite prompt, điều chỉnh threshold cho các mã lỗi rồi chạy lại. Điểm test tăng, nhưng kết quả đó không còn đo khả năng tổng quát hóa trên câu hỏi mã lỗi chưa từng thấy. Nhóm đã dùng test như validation.

Giữ holdout riêng giúp trả lời câu hỏi quan trọng: cấu hình đã chọn có còn hoạt động tốt trên những truy vấn chưa được dùng để ra quyết định không? Điều này đặc biệt cần thiết khi RAG có nhiều tham số tương tác và số lượng câu hỏi đánh giá còn hạn chế.

## 2. Phân biệt train, development/validation và holdout test

Không phải mọi hệ thống retrieval đều huấn luyện mô hình riêng, nhưng vẫn cần phân chia dữ liệu theo vai trò đánh giá.

| Tập | Mục đích | Có được xem kết quả chi tiết để điều chỉnh không? |
|---|---|---|
| Train | Huấn luyện reranker, classifier, query rewrite model hoặc tham số học được nếu có | Có, trong phạm vi huấn luyện |
| Development/validation | So sánh cấu hình, chọn prompt, threshold, topK, weights và chiến lược retrieval | Có; đây là tập dùng cho quyết định phát triển |
| Holdout test | Đo cuối cùng trên dữ liệu chưa tham gia lựa chọn cấu hình | Hạn chế; chỉ chạy theo quy trình đã định và ưu tiên báo cáo tổng hợp |
| Challenge set | Kiểm tra nhóm tình huống hiếm, khó hoặc rủi ro cao | Dùng để phát hiện điểm yếu; nếu sửa dựa trên kết quả thì phải tạo vòng kiểm tra mới |

Trong nhiều dự án RAG, không có bước train trực tiếp trên query set. Khi đó, có thể chỉ có development/validation và holdout test. Nếu huấn luyện reranker hoặc mô hình query transformation, phải có thêm train set và tránh để dữ liệu test lọt vào quá trình huấn luyện.

Tên gọi “validation” đôi khi được dùng cho mọi tập đánh giá. Trong bài này, `validation` là tập được phép dùng để chọn cấu hình; `test` là tập giữ riêng để ước lượng kết quả sau cùng. Nhóm cần ghi rõ vai trò của từng tập trong manifest, không chỉ đặt tên folder.

## 3. Phân chia dữ liệu phù hợp với bài toán retrieval

Với RAG, việc chia dữ liệu không đơn giản là xáo trộn các chunk rồi chia ngẫu nhiên. Các query, phiên bản tài liệu, chunk và hội thoại có quan hệ với nhau. Nếu các bản gần trùng nhau xuất hiện ở cả validation và test, kết quả có thể cao giả tạo.

Trước khi chia, hãy xác định mục tiêu tổng quát hóa:

| Mục tiêu đánh giá | Đơn vị nên nhóm khi chia | Ví dụ |
|---|---|---|
| Câu hỏi mới trên cùng kho tri thức | Nhóm theo ý định/query gốc, conversation hoặc người dùng | Các cách diễn đạt của cùng một câu hỏi nằm chung một split |
| Người dùng mới | User/account hoặc tenant group | Không để query của cùng người dùng xuất hiện ở cả dev và test |
| Tài liệu/nguồn mới | `source_id`, source family hoặc nhóm tài liệu liên quan | Các phiên bản và chunk của cùng tài liệu nằm cùng nhóm |
| Nội dung mới theo thời gian | Mốc thời gian và corpus snapshot | Query sau ngày cutoff được đánh giá trên tài liệu có sẵn tại thời điểm tương ứng |
| Tenant mới | Tenant hoặc nhóm tenant | Không để dữ liệu của cùng tenant rò qua các split khi mục tiêu là đánh giá khả năng tổng quát hóa tenant |

Không có một chiến lược chia duy nhất phù hợp cho mọi câu hỏi. Với sản phẩm thực tế, người dùng thường hỏi trên cùng một kho tri thức đang hoạt động; holdout query theo thời gian hoặc theo conversation có thể phản ánh mục tiêu này tốt hơn việc loại toàn bộ tài liệu khỏi corpus. Nếu mục tiêu là kiểm tra khả năng xử lý nguồn tài liệu mới, cần một phép đánh giá riêng theo source group.

## 4. Không chia ngẫu nhiên các biến thể của cùng một query

Một câu hỏi có thể được viết thành nhiều cách:

- “Điều kiện nào cần đạt trước khi triển khai?”
- “Trước khi release, cần kiểm tra điều kiện gì?”
- “Khi nào dịch vụ được phép nhận traffic?”

Nếu một biến thể nằm trong validation và biến thể khác nằm trong test, hai tập không độc lập về ý định. Nhóm có thể điều chỉnh query rewrite prompt dựa trên một câu rồi vô tình tối ưu cho câu còn lại.

Hãy tạo `intent_group_id` hoặc một khóa nhóm tương đương. Tất cả paraphrase, follow-up cùng một ngữ cảnh, câu hỏi được sinh từ cùng template và bản dịch tương đương nên được gán vào cùng split.

Ví dụ cấu trúc query dataset:

```json
{
  "query_id": "q-1042-v2",
  "intent_group_id": "intent-readiness-before-release-17",
  "conversation_group_id": "conv-group-81",
  "split": "validation",
  "query": "Khi nào dịch vụ được phép nhận traffic?",
  "language": "vi"
}
```

`intent_group_id` là khóa nhóm do bộ dữ liệu quản lý, không phải thứ mà retriever tự suy ra ở runtime. Khi chia split, group ID phải được giữ nguyên để mọi biến thể của cùng ý định đi cùng nhau.

## 5. Tránh rò rỉ giữa các chunk và phiên bản tài liệu

Chunking tạo nhiều đoạn từ một tài liệu. Nếu chunk đầu nằm trong train/dev và chunk thứ hai của cùng section nằm trong test, nội dung trùng lặp hoặc ngữ cảnh lân cận có thể làm kết quả đánh giá lạc quan.

Các nguyên tắc nên áp dụng:

- Nếu đánh giá tổng quát hóa sang tài liệu mới, chia theo `source_id` hoặc source family trước khi chia chunk.
- Các chunk cùng section, các bản copy và các phiên bản gần trùng nên được gom vào cùng group khi mục tiêu là kiểm tra khả năng tổng quát hóa nguồn.
- Nếu đánh giá query mới trên một corpus chung, giữ corpus snapshot giống nhau cho các split; chỉ tách query set, không tùy tiện bỏ tài liệu cần truy xuất khỏi test.
- Nếu đánh giá theo thời gian, dùng corpus snapshot phù hợp với thời điểm query; không cho phép tài liệu phát hành sau cutoff xuất hiện như thể người dùng đã có thể truy cập trước đó.
- Nếu cùng tài liệu có `v3` và `v4`, ghi rõ version policy. Không để qrels tham chiếu một version nhưng run sử dụng version khác.

**Hai phép đánh giá cần được phân biệt:**

1. *Query holdout trên cùng corpus*: các query test chưa được dùng để tuning, nhưng retriever tìm trên corpus production-like giống môi trường thật.
2. *Source holdout*: một nhóm nguồn hoặc source family không tham gia phát triển; dùng để kiểm tra khả năng xử lý tài liệu mới hoặc cấu trúc nguồn mới.

Không gọi một phép đánh giá là source holdout nếu các chunk hoặc bản sao của cùng nguồn vẫn xuất hiện trong dữ liệu phát triển.

## 6. Tạo validation và test set từ query có nhãn

Một query evaluation thường có query text, split, corpus snapshot và qrels. Qrels ghi mức độ liên quan của tài liệu hoặc evidence đối với query.

Ví dụ một bản ghi query:

```json
{
  "query_id": "q-test-001",
  "split": "test",
  "query": "Điều kiện nào phải đạt trước khi ứng dụng nhận traffic?",
  "corpus_snapshot": "kb-2026-10-15",
  "qrels": {
    "deployment-guide@v4#readiness": 3,
    "platform-runbook@v2#health-check": 2,
    "security-policy@v7#approval": 0
  }
}
```

Grade `0` nghĩa là tài liệu đã được đánh giá và không liên quan. Tài liệu chưa được đánh giá phải được biểu diễn là `unjudged` hoặc không có judgment theo schema đã định nghĩa; không tự động coi thiếu nhãn là `0`.

Nếu test set bị lộ qrels, người phát triển có thể vô tình tối ưu theo tài liệu đáp án. Vì vậy, có thể tách quyền truy cập: nhóm đánh giá giữ qrels đầy đủ; nhóm phát triển chỉ nhận aggregate score và các lỗi đã được làm mờ hoặc gom nhóm.

## 7. Xây qrels độc lập và giảm pooling bias

Qrels không nên được tạo chỉ từ kết quả của retriever đang được tối ưu. Nếu lấy top-k từ một hệ thống duy nhất rồi gán nhãn, các tài liệu mà hệ thống đó không tìm được sẽ không có cơ hội được đánh giá.

Một quy trình tốt hơn:

1. Tạo candidate pool từ nhiều hệ thống: vector search, keyword search, hybrid retrieval, reranker và truy vấn tham chiếu.
2. Bổ sung nguồn do chuyên gia tìm thủ công hoặc tài liệu đã biết là chứa bằng chứng.
3. Gộp trùng theo đơn vị đánh giá trước khi gửi gán nhãn.
4. Ẩn tên retriever, điểm số và thứ hạng khỏi người gán nhãn khi có thể.
5. Dùng rubric cố định cho relevance grade và ghi lại evidence span hỗ trợ nhãn cao.
6. Có người đánh giá thứ hai hoặc adjudication cho trường hợp mơ hồ và nhóm rủi ro cao.
7. Đánh dấu tài liệu chưa được đánh giá là `unjudged`, không gán 0 chỉ vì nó không nằm trong pool ban đầu.
8. Phiên bản hóa qrels và lưu lại nguồn candidate đã dùng để tạo pool.

Khi thêm retriever mới, có thể cần mở rộng pool và gán nhãn các kết quả mới. Việc mở rộng qrels phải được ghi thành một version mới; không âm thầm thay đổi qrels trong khi vẫn báo cáo cùng một benchmark version.

## 8. Chỉ dùng validation để chọn cấu hình retrieval

Các quyết định kỹ thuật cần được lựa chọn trên development/validation set. Ví dụ:

| Thành phần | Tham số có thể điều chỉnh | Cần ghi nhận |
|---|---|---|
| Embedding | Model ID, dimensions, preprocessing | Phiên bản model và cấu hình embedding |
| Chunking | Chunk size, overlap, parser, semantic boundary | Phiên bản chunker và corpus/index snapshot |
| Query transformation | Prompt version, rewrite/compression/translation policy | Template ID/version và điều kiện kích hoạt |
| Vector retrieval | `topK`, similarity threshold, metric | Search request và provider configuration |
| Keyword retrieval | Analyzer, fields, BM25 parameters | Index schema và analyzer version |
| Hybrid fusion | Candidate depth, RRF `k`, source weights | Thuật toán và tham số fusion |
| Reranker | Model ID, candidate count, cutoff | Model version và inference settings |
| Context selection | Token budget, deduplication, source diversity | Quy tắc chọn tài liệu cuối |

Nếu thử nhiều cấu hình, lưu toàn bộ experiment chứ không chỉ giữ cấu hình thắng. Điều này giúp phát hiện trường hợp nhóm đã thử hàng trăm biến thể nhưng chỉ báo cáo biến thể có điểm cao nhất. Chọn tham số theo metric chính đã định nghĩa, đồng thời xem các slice và guardrail như latency, cost, ACL correctness và citation coverage.

## 9. Không biến validation thành test thứ hai

Validation được phép dùng nhiều lần, nhưng vẫn có thể bị overfit khi nhóm liên tục xem từng query và chỉnh hệ thống theo lỗi cụ thể. Để giảm rủi ro:

- Giữ query validation đủ đa dạng, không chỉ gồm các ví dụ dễ hoặc lỗi đã biết.
- Không thêm mọi lỗi vừa gặp vào validation rồi tối ưu trực tiếp mà không phân loại nguyên nhân.
- Tách validation chính khỏi challenge set cho các trường hợp hiếm.
- Dùng cross-validation hoặc nhiều fold khi dữ liệu nhỏ và quyết định có nhiều tham số.
- Giới hạn số lần thử hoặc ghi rõ toàn bộ số experiment đã chạy.
- Dành một holdout test cuối không được xem kết quả từng query trong quá trình tuning.
- Khi validation bị dùng quá nhiều, tạo một development set mới từ dữ liệu mới và giữ test cũ kín nếu nó chưa bị truy cập.

Cross-validation có thể giúp tận dụng dữ liệu nhỏ bằng cách luân phiên fold phát triển/đánh giá. Tuy nhiên, nó không thay thế một test set độc lập nếu toàn bộ kết quả của các fold đã được dùng để lựa chọn cấu hình cuối.

## 10. Khóa holdout test và quy định quyền truy cập

Holdout test cần có quy trình quản trị, không chỉ là một folder tên `test`.

Một cách tổ chức:

| Vai trò | Quyền nên có |
|---|---|
| Developer | Đọc development data và qrels validation; không đọc qrels test |
| Evaluation owner | Quản lý test query, qrels, corpus snapshot và chạy harness |
| Reviewer | Xem manifest, aggregate report và quyết định phát hành |
| CI/evaluation service | Chạy cấu hình đã khai báo trên test set theo quyền được cấp |

Có thể giữ test qrels trong kho riêng hoặc mã hóa, chỉ evaluation service được đọc. Nếu nhóm cần phản hồi nhanh, service có thể trả aggregate metrics, khoảng tin cậy và các cảnh báo theo nhóm, nhưng không xuất toàn bộ query, qrels hoặc từng cặp lỗi cho developer.

Không để test data lọt vào:

- Prompt engineering notebook hoặc tài liệu ví dụ của developer.
- Few-shot examples dùng trong query rewrite hoặc reranker.
- Fine-tuning dataset, synthetic query generator hoặc prompt optimizer.
- Cache dùng chung giữa các split.
- Dashboard hiển thị nội dung test chi tiết cho người đang tuning.

## 11. Chạy test theo một protocol cố định

Trước khi chạy holdout, cần chốt protocol để các lần so sánh có thể tái hiện.

Protocol nên định nghĩa:

1. Dataset version và split name.
2. Query IDs được đưa vào phép đánh giá.
3. Corpus/index snapshot, document version policy và metadata filter.
4. Embedding, retriever, query transformer, fusion và reranker version.
5. `topK`, threshold, candidate depth, context budget và deduplication rule.
6. Metric, cutoff, gain function và cách xử lý unjudged/unanswerable query.
7. Random seed hoặc cấu hình sampling nếu có thành phần ngẫu nhiên.
8. Số lần chạy và cách tổng hợp kết quả.
9. Quyền truy cập và cách xuất báo cáo.

Không so sánh hai retriever nếu một hệ thống dùng corpus snapshot mới hơn, qrels khác version hoặc cutoff khác mà không ghi rõ. Những khác biệt đó có thể tạo ra điểm số cao hơn mà không phải do thuật toán tốt hơn.

## 12. Manifest cho một lần đánh giá

Mỗi experiment nên có manifest máy đọc được. Ví dụ:

```yaml
experiment_id: rag-retrieval-2026-11-28-017
dataset:
  query_set: rag-ranking-v3
  split: validation
  qrels: rag-qrels-v3
  corpus_snapshot: kb-2026-10-15
retrieval:
  embedding_model: embedding-model-a@2026-10
  chunker_version: chunker-v5
  query_transformer: rewrite-prompt-v4
  retriever: hybrid-v2
  vector_top_k: 30
  keyword_top_k: 30
  fusion: rrf
  fusion_k: 60
  final_top_k: 10
evaluation:
  metrics:
    - mrr@5
    - ndcg@10
    - recall@10
  unit: source_version
  unjudged_policy: exclude_and_report
  random_seed: 1729
```

Manifest trên là ví dụ. Trước lần chạy cuối, `split` phải là `test` và experiment phải dùng cấu hình đã được chọn từ validation. Không chỉnh các tham số retrieval sau khi đã xem kết quả test rồi tiếp tục gọi lần chạy đó là một phép xác nhận độc lập.

Nên lưu manifest cùng output ranking, aggregate report, thời điểm chạy và mã commit/configuration. Nếu dữ liệu test cần giữ kín, report công khai chỉ nên chứa thông tin được phép; raw run và qrels được lưu trong kho đánh giá có phân quyền.

## 13. Ví dụ quy trình chọn cấu hình và chạy holdout

Giả sử nhóm đang chọn `topK`, threshold và RRF parameter cho một RAG nội bộ.

**Giai đoạn phát triển:**

- Dùng validation set có query về định nghĩa, troubleshooting, mã lỗi, câu hỏi đa nguồn và follow-up.
- Chạy các cấu hình `topK` khác nhau, chẳng hạn 5, 10, 20.
- So sánh vector-only, keyword-only và hybrid retrieval.
- Chọn tham số dựa trên nDCG@10, Recall@10, latency và cost.
- Ghi lại các experiment đã thử, bao gồm cấu hình không tốt.

**Giai đoạn khóa cấu hình:**

- Chốt embedding model, chunker, query transformer, filter, fusion và reranker.
- Ghi manifest và commit/config version.
- Không tiếp tục sửa prompt hoặc threshold dựa trên từng query validation sau khi đã bắt đầu phép chạy test.

**Giai đoạn kiểm tra cuối:**

- Evaluation owner chạy đúng manifest trên holdout test.
- Báo cáo MRR/nDCG/Recall theo cutoff đã định, cùng khoảng tin cậy và slice.
- Kiểm tra guardrail như tenant leakage, version correctness, latency, cost và citation coverage.
- Reviewer quyết định phát hành hoặc yêu cầu quay lại development.

Nếu kết quả test không đạt, nhóm có thể phân tích nguyên nhân ở mức tổng hợp hoặc chuyển các ví dụ cần sửa thành một development set mới. Sau khi thay đổi hệ thống dựa trên test, cần một holdout mới hoặc một đợt dữ liệu mới để xác nhận độc lập.

## 14. Kiểm soát overfitting khi có nhiều lần thử

Khi thử nhiều cấu hình, xác suất tìm được một cấu hình có điểm cao do ngẫu nhiên tăng lên. Nếu chỉ báo cáo cấu hình tốt nhất trong hàng trăm thử nghiệm, điểm validation có thể lạc quan hơn chất lượng thực.

Các biện pháp giảm rủi ro:

- Xác định metric chính và guardrail trước khi chạy experiment.
- Đặt giả thuyết cho từng thay đổi, ví dụ “hybrid retrieval cải thiện mã lỗi chính xác nhưng không làm giảm query ngữ nghĩa”.
- Thay đổi từng nhóm tham số khi muốn xác định nguyên nhân; nếu thay nhiều thành phần cùng lúc, ghi rõ đây là so sánh toàn pipeline.
- Dùng paired comparison trên cùng query IDs để giảm nhiễu giữa hai cấu hình.
- Ước lượng khoảng tin cậy bằng bootstrap theo query hoặc group độc lập.
- Xem kết quả theo slice và không chọn cấu hình chỉ dựa trên một aggregate score.
- Ghi số lần thử và tránh liên tục tối ưu theo nhiễu nhỏ hơn độ bất định của metric.

Nếu có nhiều tham số và dữ liệu nhỏ, có thể dùng nested cross-validation: vòng trong để chọn tham số, vòng ngoài để ước lượng hiệu năng của quy trình lựa chọn. Với một hệ thống RAG đã triển khai, holdout theo thời gian hoặc test set kín vẫn hữu ích để xác nhận trên dữ liệu mới.

## 15. Tránh leakage từ LLM và công cụ đánh giá

Không chỉ query và qrels mới có thể rò rỉ. Các mô hình hoặc công cụ phụ trợ cũng có thể làm benchmark mất tính độc lập.

- Không đưa test query hoặc qrels vào few-shot prompt của query transformer.
- Không dùng test examples để tạo synthetic training data hoặc fine-tune reranker.
- Nếu dùng LLM-as-a-judge, không đưa đáp án chuẩn hoặc relevance grade vào prompt chấm điểm trừ khi giao thức đánh giá yêu cầu rõ ràng.
- Giữ model judge version và rubric cố định giữa các lần so sánh.
- Không dùng output của judge để chỉnh prompt rồi lại báo cáo cùng test set như kết quả độc lập.
- Nếu benchmark công khai có thể đã nằm trong dữ liệu huấn luyện của model, xem nó là nguồn tham khảo bổ sung và kiểm tra bằng holdout nội bộ.
- Không để cache response hoặc embedding của test query được tái sử dụng trong train/dev theo cách làm lộ nhãn hoặc output.

LLM judge có thể hữu ích để mở rộng đánh giá groundedness hoặc relevance, nhưng không thay thế hoàn toàn qrels do con người xác minh. Với các quyết định quan trọng, cần kiểm tra mẫu thủ công và đo mức đồng thuận giữa judge với người đánh giá.

## 16. Chọn cách chia theo mục tiêu sản phẩm

| Mục tiêu | Split phù hợp | Cần kiểm tra thêm |
|---|---|---|
| Tối ưu retrieval cho câu hỏi mới trên cùng knowledge base | Query holdout theo intent/conversation; cùng corpus snapshot | Paraphrase leakage và qrels completeness |
| Đánh giá trên tài liệu mới | Source-group holdout | Chunk/version overlap và metadata schema drift |
| Đánh giá hệ thống theo thời gian | Temporal holdout với corpus snapshot theo thời điểm | Tài liệu tương lai, version rollout và thay đổi policy |
| Đánh giá đa tenant | Tenant-group holdout hoặc tenant-isolation test | ACL và cross-tenant leakage |
| Đánh giá câu hỏi hội thoại | Conversation-group split | Các turn trong cùng conversation phải cùng split |
| Đánh giá query đa ngôn ngữ | Group các bản dịch/paraphrase của cùng intent | Không để bản dịch tương đương rơi vào split khác |

Một sản phẩm có thể cần nhiều benchmark song song. Query holdout phản ánh chất lượng trên câu hỏi mới; source holdout phản ánh khả năng tổng quát hóa sang tài liệu mới; temporal holdout phản ánh môi trường dữ liệu thay đổi. Không gộp mọi mục tiêu vào một điểm duy nhất rồi mất khả năng giải thích.

## 17. Theo dõi chất lượng sau khi triển khai

Holdout test là phép đo offline. Sau khi triển khai, truy vấn thực tế có thể thay đổi theo sản phẩm, người dùng, tài liệu và thời gian. Cần kết hợp offline evaluation với theo dõi production.

Các hoạt động hữu ích:

- Theo dõi phân bố query, ngôn ngữ, độ dài và loại ý định so với validation/test.
- Lấy mẫu có kiểm soát các request production để chuyên gia gán nhãn bổ sung.
- Theo dõi drift của corpus, embedding, document version và query distribution.
- Chạy shadow hoặc canary trước khi chuyển toàn bộ traffic sang retriever mới.
- So sánh latency, token usage, cost, empty-result rate và citation validity.
- Tạo một benchmark version mới từ dữ liệu mới đã được làm sạch và gán nhãn.
- Giữ test cũ để theo dõi hồi quy trên các tình huống ổn định, nhưng không dùng nó làm nguồn duy nhất để tuning liên tục.

Nếu một test set cũ đã được dùng nhiều lần để ra quyết định, hãy coi nó là regression/development set. Tạo một holdout mới từ giai đoạn dữ liệu sau đó để đo hiệu năng độc lập.

## 18. Checklist trước khi công bố kết quả retrieval

- Vai trò train, validation, test và challenge set được ghi rõ.
- Query paraphrase, follow-up và cùng intent được gom vào cùng split.
- Cách chia theo source, tenant hoặc thời gian phù hợp mục tiêu tổng quát hóa.
- Chunk và phiên bản tài liệu không rò giữa các split khi đang đánh giá source generalization.
- Corpus snapshot của mỗi phép chạy được cố định và có version.
- Qrels được tạo độc lập, có rubric và phân biệt grade 0 với unjudged.
- Candidate pool gồm nhiều nguồn và có kiểm soát pooling bias.
- Mọi lựa chọn prompt, embedding, chunking, topK, threshold, fusion và reranker chỉ dùng development/validation.
- Holdout qrels và kết quả chi tiết được giới hạn quyền truy cập.
- Protocol, metric, cutoff, seed và manifest được lưu cùng experiment.
- Báo cáo có aggregate score, slice, khoảng tin cậy và số query hợp lệ.
- LLM judge, few-shot examples và synthetic data không sử dụng test labels.
- Khi test result đã ảnh hưởng đến tuning, benchmark được chuyển vai trò và có holdout mới cho xác nhận độc lập.
- Production monitoring và quy trình tạo benchmark version mới được xác định.

## Tài liệu tham khảo

- [Introduction to Information Retrieval — Evaluation in Information Retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [NIST — Text REtrieval Conference (TREC)](https://trec.nist.gov/)
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663)
- [Google Machine Learning — Data Leakage](https://developers.google.com/machine-learning/crash-course/overfitting/data-leakage)
- [scikit-learn — Cross-validation: evaluating estimator performance](https://scikit-learn.org/stable/modules/cross_validation.html)
