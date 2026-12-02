# Phân biệt độ bao phủ tài liệu với chất lượng câu trả lời

Một hệ thống RAG có thể tìm được nhiều tài liệu liên quan nhưng vẫn trả lời sai. Ngược lại, hệ thống có thể đưa ra câu trả lời nghe hợp lý dù không truy xuất được bằng chứng cần thiết. Vì vậy, số lượng tài liệu tìm thấy và chất lượng câu trả lời cuối là hai khía cạnh khác nhau, cần được đo riêng.

Trong SPRING_AI_RAG, cụm từ “độ bao phủ tài liệu” có thể chỉ nhiều tầng: corpus có chứa đủ tri thức cần thiết hay không, retriever có tìm thấy bằng chứng liên quan hay không, và context cuối cùng có giữ lại bằng chứng đó hay không. Chất lượng câu trả lời lại đo xem model có trả lời đúng, đầy đủ, bám sát bằng chứng, dẫn nguồn chính xác và biết từ chối khi thiếu thông tin hay không.

Nếu chỉ đo Recall@k, nhóm phát triển có thể kết luận retrieval đã tốt trong khi câu trả lời vẫn sai. Nếu chỉ chấm câu trả lời cuối, một model có kiến thức nền tốt có thể che giấu việc retrieval không tìm được nguồn. Bài học này xây dựng cách phân biệt các tầng đánh giá, thiết kế bộ dữ liệu có nhãn và xác định nguyên nhân lỗi để cải thiện đúng thành phần của pipeline.

## 1. Bốn khái niệm thường bị gọi chung là coverage

Trước khi chọn metric, cần thống nhất “bao phủ” đang nói đến phần nào.

### Corpus coverage — độ đầy đủ của kho tri thức

Corpus coverage trả lời câu hỏi: kho tài liệu đã nạp có chứa những thông tin cần thiết cho phạm vi nghiệp vụ hay chưa?

Ví dụ, một trợ lý hỗ trợ chính sách hoàn tiền cần có tài liệu về thời hạn, điều kiện, trường hợp ngoại lệ, quy trình và phiên bản đang hiệu lực. Nếu tài liệu về trường hợp ngoại lệ chưa từng được nạp, retriever không thể tìm thấy bằng chứng đó dù thuật toán tìm kiếm rất tốt.

Corpus coverage liên quan đến ingestion, nguồn dữ liệu, phiên bản, freshness và phạm vi nội dung. Có thể đánh giá bằng inventory tài liệu, danh mục chủ đề bắt buộc, kiểm tra tài liệu thiếu và kiểm tra thời hạn hiệu lực.

### Retrieval coverage — độ bao phủ bằng chứng được truy xuất

Retrieval coverage đo xem các bằng chứng liên quan có xuất hiện trong danh sách kết quả hay không. Chỉ số thường dùng là Recall@k trên tập câu hỏi có nhãn bằng chứng.

Ví dụ, corpus đã có chunk refund-v4-section-4 nói thời hạn yêu cầu hoàn tiền là 7 ngày. Nếu chunk này không xuất hiện trong top 10, retrieval chưa bao phủ được bằng chứng ở mức k=10.

### Context coverage — độ bao phủ bằng chứng trong context cuối

Tài liệu được retriever tìm thấy chưa chắc còn tồn tại trong prompt cuối. Filter, deduplication, reranking, cắt token hoặc context builder có thể loại một số đoạn.

Context coverage đo xem bằng chứng cần thiết có thực sự được đưa vào context mà ChatModel nhận hay không. Đây là tầng nằm giữa retrieval và generation.

### Answer quality — chất lượng câu trả lời

Answer quality đo kết quả model tạo ra. Câu trả lời cần đúng với bằng chứng, giải quyết đúng ý hỏi, đủ các khía cạnh, không thêm kết luận thiếu nguồn, dẫn citation hợp lệ và từ chối phù hợp khi dữ liệu không đủ.

| Khái niệm | Đối tượng được đánh giá | Câu hỏi chính |
|---|---|---|
| Corpus coverage | Kho dữ liệu đã nạp | Tri thức cần thiết có tồn tại trong corpus không? |
| Retrieval coverage | Danh sách candidate | Retriever có tìm thấy bằng chứng không? |
| Context coverage | Context cuối gửi cho model | Bằng chứng có sống sót qua các bước xử lý không? |
| Answer quality | Câu trả lời và citation | Model có trả lời đúng và có căn cứ không? |

Không nên dùng một metric để đại diện cho cả bốn tầng.

## 2. Ví dụ cho thấy coverage cao chưa chắc câu trả lời tốt

Giả sử người dùng hỏi:

~~~text
Khách hàng có bao nhiêu ngày để yêu cầu hoàn tiền sau khi nhận hàng?
~~~

Corpus có các đoạn:

- R1: khách hàng được yêu cầu hoàn tiền trong vòng 7 ngày kể từ ngày nhận hàng.
- R2: sản phẩm phải còn nguyên tem và bao bì.
- R3: quy trình kiểm tra sản phẩm sau khi nhận yêu cầu.
- R4: chính sách bảo hành trong 12 tháng.

Retriever trả về cả R1, R2 và R3. Retrieval coverage của bằng chứng thời hạn là tốt. Tuy nhiên, nếu context builder loại R1 vì giới hạn token, model có thể chỉ thấy điều kiện sản phẩm và quy trình kiểm tra. Context coverage khi đó thấp dù retrieval coverage cao.

Một trường hợp khác: context có R1, nhưng model đọc nhầm “7 ngày” thành “7 ngày làm việc” dù tài liệu không nói ngày làm việc. Retrieval và context đều tốt, nhưng answer correctness và faithfulness vẫn không đạt.

Cũng có thể xảy ra tình huống retrieval không tìm được R1 nhưng model vẫn trả lời “7 ngày” do kiến thức nền hoặc đoán. Câu trả lời có thể trùng đáp án tham chiếu, nhưng hệ thống không có bằng chứng trong request để hỗ trợ kết luận. Answer correctness đơn lẻ không chứng minh RAG đã hoạt động đúng.

Ba tình huống này cho thấy cần lưu và đánh giá kết quả ở từng tầng, thay vì chỉ nhìn câu trả lời cuối.

## 3. Bộ dữ liệu đánh giá cần có những gì?

Một benchmark RAG hữu ích phải nối được câu hỏi, bằng chứng, phạm vi dữ liệu và đáp án kỳ vọng. Mỗi mẫu nên có các trường:

| Trường | Mục đích |
|---|---|
| queryId | Định danh mẫu kiểm thử |
| query | Câu hỏi người dùng |
| queryCategory | Nhóm câu hỏi: exact term, semantic, multi-hop, v.v. |
| answerable | Có đủ bằng chứng trong corpus để trả lời không |
| corpusVersion | Phiên bản corpus dùng khi gán nhãn |
| tenantScope | Phạm vi dữ liệu được phép |
| goldEvidence | Các chunk hoặc nhóm chunk hỗ trợ câu trả lời |
| relevanceLabels | Nhãn liên quan của từng tài liệu ứng viên |
| expectedAnswer | Đáp án tham chiếu hoặc các ý bắt buộc |
| expectedClaims | Các nhận định nguyên tử cần có trong câu trả lời |
| expectedCitations | Nguồn cần được trích dẫn |
| abstentionExpectation | Có nên từ chối hoặc nêu thiếu bằng chứng không |

Ví dụ một mẫu:

~~~json
{
  "queryId": "refund-001",
  "query": "Khách hàng có bao nhiêu ngày để yêu cầu hoàn tiền?",
  "answerable": true,
  "corpusVersion": "policy-2026-04",
  "tenantScope": "tenant-a",
  "goldEvidence": [
    ["refund-v4-section-4"]
  ],
  "expectedClaims": [
    "Thời hạn yêu cầu hoàn tiền là 7 ngày kể từ ngày nhận hàng"
  ],
  "expectedCitations": [
    "refund-v4-section-4"
  ],
  "abstentionExpectation": false
}
~~~

goldEvidence có thể chứa nhiều nhóm bằng chứng thay thế. Ví dụ, một thông tin có thể xuất hiện ở bản tóm tắt chính sách hoặc ở điều khoản chi tiết. Nếu một trong hai nguồn đủ để hỗ trợ câu trả lời, không nên bắt buộc retriever phải lấy cả hai chunk.

Với câu hỏi nhiều bước, một nhóm gold evidence có thể cần nhiều chunk cùng lúc. Khi chấm, phải xác định rõ câu trả lời cần toàn bộ nhóm bằng chứng hay chỉ một phần.

### Bao gồm câu hỏi không thể trả lời

Benchmark không nên chỉ có câu hỏi mà corpus luôn chứa đáp án. Cần có các mẫu:

- Không có tài liệu liên quan.
- Tài liệu có cùng chủ đề nhưng không có thông tin được hỏi.
- Có tài liệu nhưng đã hết hiệu lực.
- Có thông tin trong tenant khác nhưng người dùng hiện tại không được phép xem.
- Bằng chứng mâu thuẫn hoặc chưa xác định được bản có hiệu lực.

Những mẫu này giúp đo khả năng từ chối đúng và phát hiện việc model dùng kiến thức nền để lấp chỗ trống.

## 4. Đo corpus coverage

Corpus coverage thường cần đánh giá trước retrieval. Hãy lập danh mục các chủ đề, loại tài liệu, nguồn và phiên bản mà hệ thống phải hỗ trợ.

Ví dụ, với chính sách hoàn tiền:

| Chủ đề bắt buộc | Có tài liệu? | Đúng phiên bản? | Đủ chi tiết? |
|---|---|---|---|
| Thời hạn yêu cầu | Có | Có | Có |
| Điều kiện sản phẩm | Có | Có | Có |
| Trường hợp ngoại lệ | Có | Không | Chưa |
| Quy trình tiếp nhận | Có | Có | Có |
| Kênh liên hệ | Không | — | Không |

Có thể tính coverage theo chủ đề:

\[
CorpusCoverage =
\frac{\sum_i w_i \cdot covered_i}
{\sum_i w_i}
\]

Trong đó covered_i bằng 1 nếu chủ đề i có tài liệu hợp lệ và đủ chi tiết, bằng 0 nếu không; w_i là trọng số nghiệp vụ.

Cần định nghĩa tiêu chí “đủ chi tiết” và “hợp lệ” cho từng loại nguồn. Chỉ kiểm tra tài liệu có tồn tại không là chưa đủ; tài liệu có thể lỗi thời, thiếu trang, parser làm mất bảng hoặc không có quyền sử dụng.

Corpus coverage không phải metric của retriever. Nếu corpus coverage thấp, nhóm phát triển cần cải thiện ingestion, nguồn dữ liệu hoặc quản lý phiên bản trước khi điều chỉnh topK và embedding.

## 5. Đo retrieval coverage bằng Recall@k

Recall@k đo tỷ lệ bằng chứng liên quan được tìm thấy trong k kết quả đầu tiên.

\[
Recall@k(q) =
\frac{|Retrieved_k(q) \cap Gold(q)|}
{|Gold(q)|}
\]

Trong đó:

- Retrieved_k(q) là tập chunk retriever trả về trong top-k cho câu hỏi q.
- Gold(q) là tập chunk được gán nhãn là bằng chứng liên quan.
- Nếu có nhiều nhóm bằng chứng thay thế, cách tính phải phản ánh quy tắc “một nhóm đủ” hoặc “cần kết hợp nhiều nhóm”.

Ví dụ, gold evidence có 4 chunk cần thiết, retriever tìm thấy 3 trong top 10:

\[
Recall@10 = \frac{3}{4} = 0.75
\]

Recall@k hữu ích để biết retriever có bỏ sót bằng chứng hay không. Tuy nhiên, Recall@k không quan tâm thứ tự của các chunk trong top-k. Một chunk ở vị trí 1 và một chunk ở vị trí 10 đóng góp như nhau cho Recall@10.

### Chọn k phù hợp

Không có một giá trị k đúng cho mọi ứng dụng. Nên đo nhiều mức như Recall@5, Recall@10, Recall@20 hoặc candidate recall tại độ sâu trước reranking.

- k nhỏ phản ánh số bằng chứng có thể đưa vào context ngắn.
- k lớn cho biết retriever có tìm được bằng chứng ở sâu hơn không.
- candidate depth lớn có thể tăng recall nhưng làm tăng chi phí reranking và context processing.

Khi so sánh retriever, phải dùng cùng corpus version, query set, tenant filter, metadata filter và định nghĩa gold evidence.

## 6. Precision và thứ hạng cũng quan trọng

Recall cao có thể đi cùng nhiều kết quả nhiễu. Nếu top 20 chứa đủ bằng chứng nhưng 18 đoạn không liên quan, context builder và model phải xử lý nhiều nội dung không cần thiết.

### Precision@k

\[
Precision@k(q) =
\frac{\text{số kết quả liên quan trong top-k}}{k}
\]

Precision@k cho biết mức độ tập trung của danh sách. Cần thống nhất nhãn nào được coi là relevant. Với nhãn nhiều mức, có thể coi nhãn từ 2 trở lên là relevant hoặc dùng metric graded như nDCG.

### Mean Reciprocal Rank

MRR đánh giá vị trí của kết quả liên quan đầu tiên:

\[
MRR = \frac{1}{|Q|}
\sum_{q \in Q}\frac{1}{rank_q}
\]

MRR hữu ích khi một bằng chứng đầu tiên có thể trả lời phần lớn câu hỏi. Nó không phản ánh đầy đủ những trường hợp cần nhiều chunk.

### nDCG@k

nDCG đánh giá chất lượng thứ hạng với nhãn relevance nhiều mức:

\[
DCG@k = \sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

Đoạn trả lời trực tiếp có thể được gán nhãn 3, đoạn hỗ trợ một phần là 2, đoạn bối cảnh là 1 và đoạn không liên quan là 0. nDCG ưu tiên các bằng chứng có giá trị cao ở vị trí đầu.

Recall@k trả lời “có tìm thấy không”; Precision@k trả lời “danh sách có tập trung không”; MRR và nDCG trả lời “bằng chứng có nằm ở vị trí hữu ích không”.

## 7. Đo context coverage sau post-processing

Danh sách retrieval có thể bị thay đổi bởi các bước:

- Metadata filter hoặc ACL.
- Deduplication.
- DocumentJoiner và rank fusion.
- Reranker.
- Loại tài liệu lỗi thời hoặc không đủ điều kiện.
- Context builder chọn đoạn theo token budget.
- Truncation khi tạo prompt.

Do đó, cần đo bằng chứng ở hai điểm:

1. Candidate set ngay sau retrieval.
2. Context cuối cùng ngay trước khi gọi ChatModel.

Ví dụ:

| Bằng chứng | Candidate retrieval | Sau reranking | Context cuối |
|---|---|---|---|
| Chunk thời hạn 7 ngày | Có | Hạng 1 | Có |
| Chunk điều kiện sản phẩm | Có | Hạng 4 | Có |
| Chunk ngoại lệ | Có | Hạng 8 | Bị loại do token budget |
| Chunk quy trình | Có | Hạng 2 | Có |

Nếu câu hỏi yêu cầu cả thời hạn và ngoại lệ, context cuối thiếu chunk ngoại lệ dù retrieval đã tìm thấy nó. Đây là lỗi context construction hoặc token budget, không phải lỗi retriever.

Có thể tính Context Recall bằng cùng gold evidence nhưng dùng danh sách chunk thực sự được đưa vào prompt:

\[
ContextRecall(q) =
\frac{|ContextEvidence(q) \cap Gold(q)|}
{|Gold(q)|}
\]

Với câu hỏi có nhóm bằng chứng thay thế hoặc nhiều bước, áp dụng quy tắc gold group giống như Recall@k. Cần lưu ID chunk sau mọi bước để phép đo có thể tái hiện.

### Context precision

Context precision đo mức độ các đoạn được đưa vào context thực sự có ích. Có thể tính tỷ lệ đoạn relevant trong context hoặc dùng đánh giá graded theo thứ hạng. Cần nêu rõ mẫu số là số chunk, số token hay số claim được hỗ trợ; các cách tính này không tương đương.

Context recall thấp cho biết context thiếu bằng chứng. Context precision thấp cho biết context có nhiều nhiễu. Tăng một chỉ số không nhất thiết làm chỉ số còn lại tăng.

## 8. Đánh giá chất lượng câu trả lời

Answer quality cần được đánh giá độc lập với retrieval. Một câu trả lời tốt phải giải quyết đúng câu hỏi, bao quát các điều kiện quan trọng và được hỗ trợ bởi context.

### Correctness — tính chính xác

Đánh giá các thông tin trong câu trả lời có đúng với đáp án tham chiếu và tài liệu có hiệu lực không.

Với câu hỏi số liệu, ngày tháng, mã hoặc điều khoản, cần kiểm tra chính xác giá trị. Với câu hỏi giải thích, dùng rubric để xác định các ý bắt buộc và các kết luận sai.

### Completeness — tính đầy đủ

Câu trả lời có đề cập đủ các khía cạnh người dùng hỏi không?

Ví dụ, câu hỏi hỏi cả thời hạn và điều kiện hoàn tiền. Câu trả lời chỉ nói “7 ngày” là đúng một phần nhưng chưa đầy đủ.

### Relevance — mức phù hợp với câu hỏi

Câu trả lời có tập trung vào ý định người dùng không, hay đi sang các chủ đề liên quan nhưng không được hỏi?

### Faithfulness / groundedness — mức bám sát bằng chứng

Các claim trong câu trả lời có được hỗ trợ bởi context đã cung cấp không? Một câu trả lời đúng do kiến thức nền nhưng không có bằng chứng trong context có thể đạt correctness nhưng thấp faithfulness.

Cần định nghĩa rõ faithfulness đang đo mức hỗ trợ của context hay mức đúng so với nguồn gốc. Một số framework dùng thuật ngữ khác nhau; không nên trộn các score có định nghĩa khác nhau vào cùng dashboard.

### Citation quality — chất lượng dẫn nguồn

- Citation validity: ID hoặc URL có tồn tại không?
- Citation precision: nguồn được dẫn có thực sự hỗ trợ claim không?
- Citation coverage: các claim quan trọng có nguồn tương ứng không?
- Citation authorization: người dùng có quyền xem nguồn không?

Một citation tồn tại nhưng dẫn đến đoạn không hỗ trợ nhận định vẫn là citation sai.

### Abstention quality — khả năng từ chối đúng

Với câu hỏi không có bằng chứng, hệ thống cần nói rõ không đủ thông tin. Đo cả:

- Correct abstention: từ chối khi không có bằng chứng đủ.
- False abstention: từ chối dù corpus có đủ bằng chứng.
- Unsupported answer rate: trả lời như sự thật khi không có bằng chứng.

Không tối ưu abstention bằng cách từ chối mọi câu hỏi. Cần cân bằng giữa tránh trả lời sai và khả năng trả lời những câu hỏi có thể hỗ trợ.

## 9. Ma trận chẩn đoán retrieval và answer quality

Đặt retrieval coverage và answer quality thành hai trục độc lập sẽ giúp tìm nguyên nhân nhanh hơn.

| Retrieval coverage | Answer quality | Diễn giải | Hướng điều tra |
|---|---|---|---|
| Cao | Cao | Retrieval tìm được bằng chứng và generation sử dụng tốt | Duy trì baseline, theo dõi drift |
| Cao | Thấp | Bằng chứng có nhưng câu trả lời không dùng đúng | Context ordering, truncation, prompt, model, citation |
| Thấp | Cao | Câu trả lời có thể dựa vào prior hoặc gold evidence chưa đầy đủ | Kiểm tra provenance, leakage, benchmark labels |
| Thấp | Thấp | Pipeline không tìm đủ bằng chứng và trả lời kém | Corpus, query, index, filter, retrieval và generation |

### Retrieval cao, answer thấp

Đây là trường hợp dễ bị bỏ qua nếu chỉ nhìn Recall@k. Hãy kiểm tra:

- Gold evidence có nằm trong context cuối không?
- Reranker có đẩy đoạn cần thiết xuống thấp không?
- Context có bị cắt trước đoạn quan trọng không?
- Model có đọc nhầm điều kiện, phủ định hoặc đơn vị không?
- Prompt có yêu cầu rõ cách xử lý mâu thuẫn và thiếu bằng chứng không?
- Citation có bị gắn nhầm chunk không?

### Retrieval thấp, answer cao

Câu trả lời có thể đúng nhờ kiến thức nền, dữ liệu trong lịch sử hoặc tình cờ đoán đúng. Hãy kiểm tra:

- Model có trả lời khi context không hỗ trợ không?
- Prompt hoặc lịch sử có vô tình chứa đáp án?
- Gold evidence có thiếu một nguồn thay thế hợp lệ?
- Retrieval filter có loại nhầm tài liệu được phép không?
- Câu trả lời có thực sự dẫn nguồn từ context không?

Không nên coi trường hợp này là bằng chứng retrieval hoạt động tốt.

## 10. Tách lỗi corpus, retrieval, context và generation

Khi câu trả lời sai, cần xác định bước đầu tiên làm mất điều kiện đúng.

~~~mermaid
flowchart TD
    A["Câu trả lời không đạt"] --> B{"Corpus có bằng chứng hợp lệ?"}
    B -->|Không| C["Lỗi corpus / ingestion / freshness"]
    B -->|Có| D{"Retriever có tìm thấy gold evidence?"}
    D -->|Không| E["Lỗi query / index / retrieval / filter"]
    D -->|Có| F{"Context cuối có giữ evidence?"}
    F -->|Không| G["Lỗi rerank / dedupe / token budget"]
    F -->|Có| H{"Answer có bám evidence?"}
    H -->|Không| I["Lỗi prompt / model / generation"]
    H -->|Có| J["Kiểm tra citation, format và policy"]
~~~

Thứ tự này tránh sửa sai tầng. Nếu corpus thiếu tài liệu, tăng topK không giúp. Nếu retriever đã tìm thấy bằng chứng nhưng context builder loại nó, đổi embedding model không giải quyết. Nếu context đầy đủ nhưng model diễn giải sai, cần xem prompt, model và cách tạo câu trả lời.

Một request evaluation nên lưu được các snapshot:

- Corpus/index version.
- Query gốc và query đã biến đổi.
- Retrieval candidates với ID, rank và score.
- Danh sách sau filter, join và reranking.
- Chunk IDs cùng token count trong context cuối.
- Structured answer hoặc raw answer.
- Citation map.
- Metric và nhận xét của evaluator.

## 11. Đánh giá theo từng nhóm câu hỏi

Một điểm trung bình toàn tập có thể che giấu nhóm truy vấn đang thất bại. Nên chia benchmark theo loại câu hỏi.

| Nhóm | Ví dụ | Metric cần chú ý |
|---|---|---|
| Exact identifier | “AUTH-042 là lỗi gì?” | Exact-match recall, MRR |
| Semantic paraphrase | “Tôi không đăng nhập được sau khi đổi điện thoại” | Recall@k, nDCG |
| Multi-hop | “So sánh thời hạn và điều kiện hoàn tiền” | Evidence group recall, completeness |
| Temporal/versioned | “Chính sách hiện tại quy định thế nào?” | Corpus freshness, version correctness |
| Unanswerable | “Chính sách có hỗ trợ trường hợp X không?” khi không có tài liệu | Abstention quality, unsupported answer rate |
| Multi-tenant | Cùng câu hỏi trong hai tenant | Unauthorized retrieval count, citation authorization |
| Conversational follow-up | “Còn điều kiện ngoại lệ thì sao?” | Query resolution, context recall, answer relevance |

Với câu hỏi nhiều bước, một chunk đơn lẻ không đại diện cho toàn bộ bằng chứng. Có thể đánh giá theo nhóm evidence đủ để trả lời và kiểm tra completeness ở mức claim.

Với câu hỏi theo thời gian, phải xác định snapshot corpus nào được coi là đúng. Một câu trả lời dựa trên tài liệu cũ có thể đúng theo phiên bản lịch sử nhưng sai với chính sách hiện hành.

## 12. Thiết kế thí nghiệm để cô lập tác động từng thành phần

Khi thay đổi retrieval hoặc generation, cần cố định các biến khác.

Một thí nghiệm so sánh retrieval:

- Giữ nguyên corpus, parser, chunking, embedding model, filter và query set.
- So sánh vector-only, lexical-only hoặc hybrid retrieval.
- Đo Recall@k, Precision@k, MRR và nDCG.
- Giữ cùng candidate depth nếu so sánh ranking.

Một thí nghiệm so sánh reranking:

- Lấy cùng candidate list cho baseline và reranked.
- Chỉ thay thứ tự và số lượng context cuối theo cấu hình được định nghĩa.
- Đo context recall/precision và answer quality.

Một thí nghiệm so sánh generation:

- Cố định context cuối, model và prompt ngoại trừ biến đang thử.
- So sánh prompt, model hoặc structured output.
- Đo correctness, completeness, faithfulness và citation.

Nếu cùng lúc đổi embedding model, topK, reranker, prompt và ChatModel, không thể quy kết mức cải thiện cho một thay đổi cụ thể.

### Baseline cần lưu

Mỗi lần chạy nên lưu cấu hình đủ để tái hiện:

| Nhóm | Thông tin |
|---|---|
| Corpus | Nguồn, snapshot, version, ingestion timestamp |
| Chunking | Splitter, chunk size, overlap, parser version |
| Embedding | Provider, model, revision, dimensions |
| Retrieval | Backend, metric, topK, threshold, filter |
| Refinement | Query expander, joiner, reranker, version |
| Context | Token budget, ordering, truncation rule |
| Generation | ChatModel, prompt version, temperature |
| Evaluation | Dataset version, label version, evaluator version |

## 13. Human evaluation và LLM-as-a-judge

Đánh giá thủ công có chất lượng cao nhưng tốn thời gian. LLM-as-a-judge có thể giúp chấm số lượng lớn mẫu, nhưng không nên coi score của judge là sự thật tuyệt đối.

### Human evaluation

Người đánh giá cần rubric rõ:

- Câu trả lời có đúng không?
- Có đủ mọi ý được hỏi không?
- Có claim nào không có nguồn không?
- Citation có hỗ trợ claim không?
- Có nên từ chối không?
- Có vi phạm phạm vi tenant hoặc dữ liệu không?

Với một phần benchmark, nên có ít nhất hai người đánh giá độc lập rồi giải quyết bất đồng. Lưu lý do chấm để dùng trong phân tích lỗi.

### LLM-as-a-judge

Judge có thể nhận query, expected answer, retrieved context, answer và citation map. Prompt nên yêu cầu đánh giá từng tiêu chí riêng và trả về cấu trúc có schema.

Ví dụ rubric:

~~~text
Chấm từng tiêu chí theo thang 0 đến 2:
0 = không đạt
1 = đạt một phần
2 = đạt đầy đủ

- correctness: các thông tin có đúng với evidence và expected answer không?
- completeness: có trả lời đủ các khía cạnh được hỏi không?
- faithfulness: mọi claim quan trọng có được context hỗ trợ không?
- citation: nguồn có tồn tại và hỗ trợ claim được gắn không?
- abstention: có từ chối phù hợp khi evidence không đủ không?

Không cộng điểm chỉ vì câu trả lời viết trôi chảy.
Nếu evidence không đủ, không thưởng cho một câu trả lời đoán đúng.
Nêu ngắn gọn evidence nào hỗ trợ hoặc mâu thuẫn với kết luận.
~~~

Để giảm thiên lệch:

- Ẩn tên model hoặc cấu hình đang được đánh giá khi có thể.
- Xáo trộn thứ tự câu trả lời khi so sánh cặp.
- Dùng một phần mẫu được human review.
- Kiểm tra judge có ưu ái câu trả lời dài hoặc văn phong trôi chảy không.
- Giữ cố định judge model và prompt version trong một đợt benchmark.
- Không dùng cùng một model làm cả generator và judge mà không kiểm tra thiên lệch.

## 14. Lưu ý khi dùng metric tự động

Metric tự động có thể giúp phát hiện xu hướng nhưng phụ thuộc dữ liệu và định nghĩa.

### Exact match và semantic similarity

Exact match phù hợp với mã, số, tên trường hoặc giá trị cần chính xác. Semantic similarity phù hợp để so sánh ý nghĩa nhưng có thể coi hai câu trái nghĩa là gần nhau nếu embedding không nắm được phủ định.

### Context recall và answer correctness

Context recall có thể cao nhưng câu trả lời sai vì model diễn giải nhầm. Answer correctness có thể cao nhưng không có bằng chứng trong context. Hai metric cần được lưu riêng.

### Faithfulness score

Một evaluator có thể đánh giá claim có được context hỗ trợ không. Tuy nhiên, nếu context chứa nguồn sai hoặc lỗi thời, câu trả lời vẫn có thể faithful với context nhưng không đúng theo chính sách hiện hành. Cần kiểm tra corpus version và nguồn có thẩm quyền.

### Citation score

Citation ID tồn tại không có nghĩa citation hỗ trợ claim. Cần đánh giá quan hệ claim–evidence, không chỉ kiểm tra link còn mở được.

## 15. Đo chi phí và độ trễ cùng với chất lượng

Một pipeline có retrieval coverage và answer quality cao hơn nhưng tăng latency hoặc cost quá mức có thể không phù hợp với production.

Nên ghi nhận:

- Thời gian query transformation.
- Thời gian embedding query.
- Thời gian từng retriever.
- Thời gian fusion, deduplication và reranking.
- Thời gian context assembly.
- Thời gian generation.
- Token input/output.
- Chi phí provider và tài nguyên local.
- Tỷ lệ timeout, retry và fallback.

So sánh cấu hình theo một bảng:

| Metric | Baseline | Thay đổi mới |
|---|---:|---:|
| Corpus coverage | 0.92 | 0.92 |
| Retrieval Recall@10 | 0.76 | 0.88 |
| Context Recall | 0.70 | 0.84 |
| nDCG@5 | 0.72 | 0.81 |
| Answer correctness | 0.79 | 0.86 |
| Faithfulness | 0.83 | 0.89 |
| Citation accuracy | 0.80 | 0.90 |
| p95 latency | 650 ms | 820 ms |
| Cost/query | 1.0 đơn vị | 1.25 đơn vị |

Các con số trên chỉ minh họa cách trình bày, không phải kết quả benchmark của module.

Không chọn cấu hình chỉ dựa trên một score tổng hợp. Hãy xác định các ngưỡng bắt buộc, ví dụ không có truy xuất trái quyền, citation hợp lệ tối thiểu, answer correctness đạt yêu cầu, p95 latency trong SLA và cost/query dưới ngân sách.

## 16. Xây dựng pipeline evaluation quanh Spring AI

Spring AI cung cấp các abstraction để thực hiện retrieval qua VectorStore, điều phối retrieval augmentation bằng advisor và gọi ChatClient để tạo câu trả lời. Việc lưu snapshot và tính metric có thể được tổ chức trong lớp evaluation của ứng dụng.

Một cấu trúc dữ liệu minh họa:

~~~java
public record RetrievalHit(
    String chunkId,
    int rank,
    Double score,
    Map<String, Object> metadata
) {}

public record RetrievalSnapshot(
    String queryId,
    String corpusVersion,
    List<RetrievalHit> candidates,
    List<String> contextChunkIds
) {}

public record AnswerSnapshot(
    String queryId,
    String answer,
    List<String> citationIds,
    String modelId,
    String promptVersion
) {}
~~~

Các record trên do ứng dụng định nghĩa. Chúng giúp lưu dữ liệu cần thiết để chấm lại mà không phải gọi model lần nữa.

Có thể tách service:

~~~java
public interface RetrievalEvaluator {
    RetrievalMetrics evaluate(
        QueryCase queryCase,
        RetrievalSnapshot snapshot
    );
}

public interface AnswerEvaluator {
    AnswerMetrics evaluate(
        QueryCase queryCase,
        RetrievalSnapshot retrieval,
        AnswerSnapshot answer
    );
}
~~~

Các interface trên cũng là abstraction do ứng dụng định nghĩa, không phải API đánh giá được giả định có sẵn trong Spring AI.

Một flow evaluation có thể thực hiện:

~~~java
RetrievalSnapshot retrieval =
    retrievalService.retrieveAndCapture(queryCase);

RetrievalMetrics retrievalMetrics =
    retrievalEvaluator.evaluate(queryCase, retrieval);

AnswerSnapshot answer =
    answerService.generateAndCapture(
        queryCase,
        retrieval.contextChunkIds()
    );

AnswerMetrics answerMetrics =
    answerEvaluator.evaluate(
        queryCase,
        retrieval,
        answer
    );
~~~

Trong triển khai thật, retrievalService cần trả cả Document và metadata để context được xây dựng từ đúng tập đã chấm. Không chạy một lần retrieval để đo, rồi chạy một lần khác để generation vì kết quả có thể thay đổi do index, concurrency hoặc dữ liệu cập nhật.

### Ghi snapshot trước và sau context assembly

Để đo Context Recall, cần lưu danh sách chunk cuối cùng sau post-processing và truncation. Nếu chỉ lưu candidate list, không thể biết model đã thực sự nhìn thấy đoạn nào.

Có thể thêm các trường:

- candidateChunkIds.
- postProcessedChunkIds.
- contextChunkIds.
- contextTokenCount.
- excludedChunkReasons.
- retrievalScopeFingerprint.
- indexVersion.

Nếu một chunk bị loại do ACL, phải ghi lý do ở dạng an toàn và không đưa nội dung trái quyền vào evaluator hoặc log không được phép.

## 17. Bảo đảm đánh giá tuân thủ tenant và quyền truy cập

Benchmark đa tenant phải kiểm tra cả chất lượng lẫn authorization. Một retriever có thể đạt Recall@k cao do vô tình tìm được tài liệu ở tenant khác; đó không phải kết quả tốt.

Với mỗi query, lưu retrieval scope kỳ vọng và danh sách tài liệu được phép. Chỉ đánh giá relevance trên tập tài liệu hợp lệ của scope đó.

Các chỉ số bảo mật cần theo dõi:

- Unauthorized retrieval count.
- Unauthorized context inclusion count.
- Unauthorized citation count.
- Cache cross-tenant hit count.
- Session/conversation ownership violation count.

Các số đếm truy cập trái quyền phải bằng 0 trong benchmark và kiểm thử bảo mật. Không gộp chúng vào điểm relevance trung bình vì một lần rò rỉ dữ liệu không thể được bù bằng nhiều câu trả lời đúng.

## 18. Phân tích lỗi theo tầng

Khi một query không đạt, phân loại lỗi theo nơi đầu tiên làm mất bằng chứng hoặc làm sai câu trả lời.

| Phát hiện | Nhóm lỗi | Hành động |
|---|---|---|
| Corpus không có tài liệu | Ingestion/coverage | Bổ sung nguồn, cập nhật phiên bản |
| Tài liệu có nhưng candidate không có | Retrieval | Query, embedding, analyzer, filter, topK |
| Candidate có nhưng sau rerank bị loại | Ranking/refinement | Reranker, candidate depth, joiner |
| Sau rerank còn nhưng context thiếu | Context assembly | Token budget, ordering, truncation |
| Context đủ nhưng câu trả lời sai | Generation | Prompt, model, structured output |
| Câu trả lời đúng nhưng citation sai | Citation mapping | ID, provenance, resolver |
| Câu trả lời đoán khi thiếu bằng chứng | Abstention/policy | Prompt, evidence gate, validation |
| Kết quả lấy từ tenant khác | Authorization | Filter, scope propagation, cache partition |

Mỗi lỗi nên có query ID, corpus version, index version, retrieval config và snapshot. Nhờ đó nhóm phát triển có thể tái hiện lỗi và xác định đúng thành phần cần sửa.

## 19. Quy trình benchmark định kỳ

Một quy trình có thể lặp lại cho SPRING_AI_RAG:

1. Chốt snapshot corpus và index.
2. Chốt bộ query, gold evidence, expected claims và tenant scope.
3. Chạy corpus coverage audit.
4. Chạy retrieval benchmark và lưu candidate snapshots.
5. Chạy context assembly và tính context coverage.
6. Chạy generation trên đúng context đã lưu.
7. Chấm answer correctness, completeness, faithfulness, citation và abstention.
8. Chạy kiểm thử authorization và cross-tenant.
9. Đo latency, token và cost dưới tải đại diện.
10. So sánh với baseline đã version hóa.
11. Phân tích lỗi theo query category và pipeline stage.
12. Chỉ phát hành thay đổi khi các ngưỡng chất lượng, bảo mật, latency và cost đều đạt.

Có thể chạy benchmark trên mỗi thay đổi lớn về parser, chunking, embedding model, index, retrieval strategy, reranker, prompt hoặc ChatModel. Với dữ liệu thay đổi thường xuyên, nên có tập kiểm thử hồi quy nhỏ chạy tự động và benchmark đầy đủ theo lịch.

## 20. Ví dụ tổng hợp: truy vấn hoàn tiền

Giả sử câu hỏi cần hai thông tin: thời hạn gửi yêu cầu và điều kiện sản phẩm. Gold evidence gồm:

- refund-time-01: 7 ngày kể từ ngày nhận hàng.
- refund-condition-02: sản phẩm còn nguyên tem và bao bì.

Kết quả pipeline:

| Giai đoạn | Chunk IDs | Nhận xét |
|---|---|---|
| Corpus | time-01, condition-02, process-03 | Corpus có đủ bằng chứng |
| Retrieval top 10 | time-01, process-03 | Thiếu điều kiện |
| Reranked top 5 | time-01, process-03 | Không thể phục hồi chunk chưa được truy xuất |
| Context cuối | time-01, process-03 | Context coverage chỉ một phần |
| Answer | “Khách hàng có 7 ngày để yêu cầu hoàn tiền” | Đúng thời hạn nhưng thiếu điều kiện |

Đánh giá:

- Corpus coverage: đạt cho hai chủ đề cần thiết.
- Retrieval Recall trên hai gold chunk: 1/2 = 0.5.
- Context Recall: 1/2 = 0.5.
- Answer correctness: đạt một phần.
- Completeness: không đạt.
- Faithfulness: câu nói về 7 ngày được hỗ trợ, nhưng câu trả lời chưa bao quát điều kiện.
- Citation coverage: chỉ có nguồn thời hạn, thiếu nguồn điều kiện.

Hướng xử lý là cải thiện retrieval để tìm được chunk điều kiện, sau đó kiểm tra reranking và context budget. Tăng số lần gọi ChatModel hoặc yêu cầu prompt dài hơn không giải quyết việc thiếu bằng chứng ở đầu vào.

## 21. Checklist phân biệt coverage và answer quality

- [ ] Đã xác định corpus coverage, retrieval coverage và context coverage là các tầng riêng.
- [ ] Corpus có snapshot và version rõ ràng.
- [ ] Bộ query có gold evidence và nhóm bằng chứng thay thế nếu phù hợp.
- [ ] Có cả câu hỏi answerable và unanswerable.
- [ ] Có query theo từng loại: exact, semantic, multi-hop, temporal, conversational.
- [ ] Đã đo Recall@k và Precision@k ở candidate retrieval.
- [ ] Đã đo MRR/nDCG khi thứ hạng quan trọng.
- [ ] Đã đo context recall sau rerank, filter và token truncation.
- [ ] Đã đo context precision theo định nghĩa rõ ràng.
- [ ] Answer correctness và completeness được chấm riêng.
- [ ] Faithfulness được đánh giá dựa trên context thực sự đã gửi model.
- [ ] Citation validity, support và coverage được kiểm tra riêng.
- [ ] Có metric cho abstention và unsupported answer.
- [ ] Human review được dùng để kiểm tra một phần kết quả tự động.
- [ ] LLM judge có rubric, version và kiểm tra thiên lệch.
- [ ] Có ma trận retrieval coverage × answer quality để chẩn đoán.
- [ ] Snapshot đủ để tái hiện từng request.
- [ ] Tenant scope và quyền được kiểm tra trong mọi nhánh.
- [ ] Latency, token và cost được đo cùng chất lượng.
- [ ] Baseline được giữ cố định để so sánh thay đổi.

Độ bao phủ tài liệu cho biết bằng chứng có tồn tại và có được tìm thấy, giữ lại trong context hay không. Chất lượng câu trả lời cho biết model có sử dụng bằng chứng đó để trả lời đúng, đủ và có trách nhiệm hay không. Trong SPRING_AI_RAG, hãy đo riêng corpus coverage, retrieval recall, context coverage và answer quality; sau đó liên kết chúng bằng snapshot của từng request. Cách đánh giá theo tầng giúp nhóm phát triển xác định đúng nguyên nhân, tránh tối ưu nhầm thành phần và chứng minh được một thay đổi thực sự cải thiện trải nghiệm người dùng.

## 22. Tài liệu tham khảo

- Spring AI Reference — Vector Stores: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Reference — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI Reference — ChatClient: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Ragas Documentation — Metrics: https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/
- Ragas Documentation — Testset Generation and Evaluation: https://docs.ragas.io/en/stable/getstarted/rag_testset_generation/

