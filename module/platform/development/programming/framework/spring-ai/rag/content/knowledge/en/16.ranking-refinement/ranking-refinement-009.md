# Đánh giá lợi ích xếp hạng lại so với chi phí và độ trễ

Trong RAG, vector search hoặc hybrid retrieval thường được dùng để tìm một tập tài liệu ứng viên. Tuy nhiên, thứ hạng của bước retrieval đầu tiên chưa chắc phản ánh chính xác đoạn nào trả lời câu hỏi tốt nhất. Một đoạn có thể gần về chủ đề nhưng không chứa thông tin cần thiết; một đoạn khác có thể ít giống câu hỏi về mặt từ ngữ nhưng lại nêu đúng điều kiện, con số hoặc ngoại lệ.

Reranking (xếp hạng lại) đánh giá mức liên quan giữa câu hỏi và từng tài liệu ứng viên, sau đó sắp xếp lại danh sách trước khi đưa context vào mô hình ngôn ngữ. Reranking có thể tăng độ chính xác của các kết quả đầu, giảm context nhiễu và cải thiện citation. Đổi lại, nó tiêu tốn thời gian xử lý, tài nguyên tính toán hoặc chi phí gọi dịch vụ mô hình.

Vì vậy, câu hỏi cần trả lời khi đưa reranking vào SPRING_AI_RAG là: chất lượng tăng bao nhiêu, ở nhóm truy vấn nào, với candidate pool bao lớn, và mức tăng đó có đáng với latency cùng chi phí phát sinh hay không? Bài học này trình bày cách thiết kế thí nghiệm, chọn metric, đo chi phí toàn pipeline và tích hợp reranking qua Spring AI.

## 1. Reranking giải quyết vấn đề gì?

Một retriever giai đoạn đầu thường ưu tiên tốc độ và khả năng tìm được nhiều ứng viên. Vector search xếp hạng theo độ tương đồng embedding; lexical search xếp hạng theo mức khớp từ và trường dữ liệu; hybrid retrieval kết hợp nhiều danh sách bằng một chiến lược fusion.

Các cách xếp hạng này giúp tìm candidate tốt, nhưng có thể chưa đánh giá đúng khả năng trả lời câu hỏi của từng đoạn.

Ví dụ, người dùng hỏi:

~~~text
Khách hàng có bao nhiêu ngày để yêu cầu hoàn tiền sau khi nhận hàng?
~~~

Retriever có thể trả về:

| Hạng ban đầu | Đoạn tài liệu | Nhận xét |
|---:|---|---|
| 1 | Chính sách hoàn tiền áp dụng cho sản phẩm còn nguyên tem và bao bì | Cùng chủ đề nhưng không trả lời thời hạn |
| 2 | Khách hàng được gửi yêu cầu hoàn tiền trong vòng 7 ngày kể từ ngày nhận hàng | Có câu trả lời trực tiếp |
| 3 | Quy trình kiểm tra hàng hóa sau khi tiếp nhận yêu cầu | Liên quan đến quy trình nhưng không trả lời số ngày |

Reranker đánh giá từng cặp câu hỏi–đoạn tài liệu và có thể đưa đoạn thứ hai lên vị trí đầu. LLM ở bước generation khi đó nhận được bằng chứng trực tiếp hơn.

~~~mermaid
flowchart TD
    A["Câu hỏi"] --> B["Retriever"]
    B --> C["Candidate pool: 30 đoạn"]
    C --> D["Reranker: query + từng đoạn"]
    D --> E["Danh sách được xếp hạng lại"]
    E --> F["Chọn 5 đoạn đầu"]
    F --> G["Context builder"]
    G --> H["ChatModel"]
    H --> I["Câu trả lời và citation"]
~~~

Reranking có thể giúp:

- Đưa đoạn trả lời trực tiếp lên đầu.
- Phân biệt đoạn cùng chủ đề với đoạn có bằng chứng cụ thể.
- Kết hợp tín hiệu ngữ nghĩa, từ khóa và nội dung câu hỏi.
- Giảm số đoạn nhiễu đưa vào context.
- Cải thiện thứ hạng nguồn dùng cho citation.
- Giảm token generation nếu context cuối cùng ngắn và chính xác hơn.

Reranking không thay thế bước retrieval, không bổ sung tài liệu còn thiếu trong candidate pool và không chứng minh nội dung tài liệu là đúng hoặc còn hiệu lực.

## 2. Phân biệt retrieval và reranking

Hai bước có mục tiêu khác nhau nên cần được đo riêng.

| Đặc điểm | Retrieval giai đoạn đầu | Reranking |
|---|---|---|
| Mục tiêu | Tìm được candidate có khả năng liên quan | Sắp xếp candidate theo mức phù hợp với câu hỏi |
| Đầu vào | Query và index | Query cùng danh sách Document |
| Phạm vi xử lý | Có thể tìm trong hàng nghìn hoặc hàng triệu chunk | Thường xử lý một tập candidate giới hạn |
| Tín hiệu | BM25, vector distance, hybrid fusion, metadata filter | Mức phù hợp của cặp query–passage |
| Ưu tiên | Recall, tốc độ và khả năng mở rộng | Chất lượng thứ hạng ở top-k |
| Chi phí chính | Search, embedding query và truy cập index | Inference, token, network hoặc tài nguyên local |

Một pipeline thường lấy nhiều candidate hơn số đoạn cuối cùng cần đưa vào context. Ví dụ, retrieval lấy 30 đoạn; reranker sắp xếp lại và giữ 5 đoạn. Số 30 và 5 chỉ là giá trị minh họa, cần được chọn từ dữ liệu đánh giá.

### Candidate recall đặt giới hạn cho reranking

Giả sử corpus có đoạn chính xác trả lời câu hỏi nhưng retriever chỉ đưa về 10 candidate và đoạn đó đứng ngoài top 10. Reranker chỉ nhìn thấy 10 candidate nên không thể chọn đoạn bị thiếu.

Điều này dẫn đến hai phép đo riêng:

- **Candidate Recall@N:** tỷ lệ bằng chứng liên quan xuất hiện trong N candidate trước reranking.
- **Final Recall@k hoặc nDCG@k:** chất lượng của k kết quả sau khi reranking.

Nếu Candidate Recall@N thấp, cần cải thiện query, index, filter, embedding, hybrid retrieval hoặc tăng candidate depth. Thêm một reranker mạnh hơn không giải quyết được nguyên nhân này.

## 3. Các loại reranker và ảnh hưởng đến chi phí

Các mô hình reranking có thể dùng những cách xử lý khác nhau.

### Cross-encoder

Cross-encoder nhận câu hỏi và một đoạn tài liệu trong cùng đầu vào, sau đó tính điểm liên quan. Mô hình có thể chú ý trực tiếp đến sự tương tác giữa các token của query và passage.

Ưu điểm:

- Đánh giá được quan hệ chi tiết giữa câu hỏi và đoạn.
- Thường cải thiện thứ hạng so với chỉ dùng embedding similarity.
- Phù hợp với candidate pool có kích thước vừa phải.

Hạn chế:

- Cần inference cho từng cặp query–passage hoặc từng cặp trong batch.
- Chi phí tăng theo số candidate và độ dài văn bản.
- Mô hình lớn có thể cần GPU hoặc tài nguyên tính toán đáng kể.

### Late-interaction reranker

Các mô hình như ColBERT giữ biểu diễn token ở hai phía rồi tính tương tác ở giai đoạn so khớp. Cách này có thể cân bằng giữa chất lượng và khả năng tái sử dụng biểu diễn tài liệu, tùy kiến trúc và cách triển khai.

Cần đo chi phí lưu trữ biểu diễn, truy xuất và tính toán tương tác. Không nên so sánh chỉ số score trực tiếp giữa late-interaction và cross-encoder.

### LLM làm bộ đánh giá

Một LLM có thể nhận câu hỏi và đoạn tài liệu rồi đánh giá đoạn đó có trả lời được câu hỏi không. Cách này linh hoạt với quy tắc nghiệp vụ hoặc tiêu chí chuyên biệt.

Hạn chế:

- Có thể phải gọi model nhiều lần, đặc biệt nếu xử lý từng đoạn riêng.
- Prompt dài làm tăng token và chi phí.
- Kết quả có thể không ổn định nếu model hoặc prompt thay đổi.
- Model có thể thiên lệch hoặc đánh giá sai khi passage dài, mơ hồ hay chứa thông tin mâu thuẫn.

Không nên mặc định LLM judge là ground truth. Cần so sánh kết quả với nhãn relevance do người đánh giá xác lập.

### Reranker chạy local

Reranker local chạy trong JVM hoặc inference service nội bộ. Nó có thể giảm phụ thuộc mạng và chi phí API theo request, nhưng vẫn tiêu tốn CPU/GPU, RAM, thời gian khởi tạo model và năng lực phục vụ đồng thời.

Chi phí local cần tính cả phần cứng, vận hành, nâng cấp model, điện năng, giám sát và giới hạn throughput. “Không có phí API” không đồng nghĩa “không có chi phí”.

## 4. Thiết kế tập dữ liệu đánh giá

Không thể quyết định có nên rerank chỉ bằng một vài câu hỏi demo. Cần một tập query đại diện cho cách người dùng thực sự tìm kiếm trong SPRING_AI_RAG.

Mỗi mẫu nên có:

| Trường | Nội dung |
|---|---|
| queryId | Định danh câu hỏi |
| query | Câu hỏi gốc |
| queryCategory | Nhóm câu hỏi |
| expectedEvidence | Các chunk hoặc tài liệu có bằng chứng |
| relevanceLabel | Mức liên quan của từng candidate |
| tenant/scope | Phạm vi truy xuất được phép |
| expectedAnswer | Đáp án tham chiếu nếu có |
| expectedCitations | Nguồn phải được dẫn nếu có |

### Chọn nhóm truy vấn đại diện

Tập kiểm thử nên bao gồm:

- Câu hỏi có câu trả lời trực tiếp trong một đoạn.
- Câu hỏi cần tổng hợp nhiều đoạn.
- Câu hỏi chứa mã, số điều khoản hoặc tên sản phẩm chính xác.
- Câu hỏi diễn đạt khác ngôn ngữ trong tài liệu.
- Câu hỏi có nhiều đoạn cùng chủ đề nhưng chỉ một đoạn trả lời.
- Câu hỏi có bằng chứng mâu thuẫn hoặc khác phiên bản.
- Câu hỏi không có đáp án trong corpus.
- Câu hỏi yêu cầu tài liệu thuộc tenant hoặc nhóm quyền cụ thể.

Cần có cả câu hỏi mà retrieval baseline đã hoạt động tốt. Nếu tập test chỉ gồm các trường hợp khó, kết quả có thể phóng đại lợi ích của reranking khi triển khai thực tế.

### Gán nhãn relevance

Có thể dùng nhãn nhiều mức:

| Nhãn | Ý nghĩa |
|---:|---|
| 3 | Trả lời trực tiếp và đầy đủ câu hỏi |
| 2 | Có bằng chứng quan trọng nhưng cần kết hợp thêm đoạn khác |
| 1 | Cùng chủ đề, chỉ cung cấp bối cảnh phụ |
| 0 | Không liên quan hoặc không hỗ trợ câu trả lời |

Với câu hỏi cần nhiều đoạn, nên gán nhãn theo từng query–document pair. Một đoạn riêng lẻ có thể chỉ là bằng chứng bổ sung, nhưng kết hợp với đoạn khác lại tạo thành câu trả lời đầy đủ.

Nhãn cần được hướng dẫn rõ và có kiểm tra nhất quán giữa người đánh giá. Với câu hỏi quan trọng, nên có người thứ hai rà soát những trường hợp bất đồng.

### Chia validation và test

- Validation dùng để chọn candidate depth, reranker, prompt, threshold và cấu hình concurrency.
- Test chỉ dùng để đánh giá cuối sau khi đã chốt cấu hình.
- Không dùng test set lặp đi lặp lại để điều chỉnh cho đến khi kết quả đẹp.
- Nếu corpus thay đổi lớn, cần cập nhật benchmark và lưu version của corpus cùng nhãn.

## 5. Các metric cần đo

Một chỉ số đơn lẻ không đủ để đánh giá lợi ích reranking. Nên đo cả chất lượng retrieval, chất lượng câu trả lời và chi phí vận hành.

### Precision@k

Precision@k đo tỷ lệ kết quả trong k vị trí đầu được gán nhãn liên quan.

\[
Precision@k =
\frac{\text{số kết quả liên quan trong top-k}}{k}
\]

Chỉ số này phù hợp khi muốn biết context đầu vào có ít đoạn nhiễu hơn hay không. Với relevance nhiều mức, cần xác định trước nhãn nào được coi là liên quan.

### Recall@k

Recall@k đo tỷ lệ bằng chứng liên quan được tìm thấy trong top-k so với tổng số bằng chứng liên quan đã gán nhãn.

\[
Recall@k =
\frac{\text{số bằng chứng liên quan trong top-k}}
{\text{tổng số bằng chứng liên quan}}
\]

Cần đo Candidate Recall@N trước reranking và Recall@k sau reranking. Reranker có thể làm top-k chính xác hơn nhưng nếu lọc quá mạnh, nó cũng có thể làm mất bằng chứng cần thiết.

### Mean Reciprocal Rank (MRR)

MRR đánh giá vị trí của kết quả liên quan đầu tiên:

\[
MRR = \frac{1}{|Q|}
\sum_{q \in Q}\frac{1}{rank_q}
\]

Nếu kết quả liên quan đầu tiên đứng ở vị trí 1, reciprocal rank bằng 1. Nếu đứng vị trí 4, giá trị bằng 1/4. MRR hữu ích khi người dùng cần thấy bằng chứng trả lời đầu tiên ở vị trí cao.

### nDCG@k

nDCG@k đánh giá thứ hạng với nhiều mức độ liên quan. Tài liệu trả lời trực tiếp được ưu tiên hơn tài liệu chỉ có thông tin phụ.

\[
DCG@k = \sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

Trong đó rel_i là nhãn relevance của kết quả ở vị trí i và IDCG là điểm DCG lý tưởng. nDCG phù hợp để đo lợi ích reranking khi có nhãn 0–3.

### Metric của câu trả lời cuối

Reranking chỉ có ý nghĩa với RAG nếu thứ hạng tốt hơn dẫn đến câu trả lời tốt hơn. Nên đánh giá:

- Answer correctness: câu trả lời đúng theo bằng chứng.
- Completeness: có bao quát các điều kiện cần thiết không?
- Groundedness: các nhận định có được context hỗ trợ không?
- Citation precision: citation có dẫn đến đúng bằng chứng không?
- Citation coverage: các claim quan trọng có được dẫn nguồn không?
- Abstention quality: hệ thống có từ chối phù hợp khi thiếu bằng chứng không?

Không suy ra answer correctness chỉ từ nDCG. Model generation có thể diễn giải sai dù context đã được xếp hạng tốt.

## 6. Thiết kế thí nghiệm so sánh công bằng

Để xác định phần cải thiện đến từ reranking, cần so sánh hai pipeline trên cùng tập candidate.

**Baseline:** Retriever trả N candidate, chọn k đoạn đầu theo thứ hạng ban đầu.

**Reranked:** Cùng retriever trả đúng N candidate đó, reranker sắp xếp lại rồi chọn k đoạn đầu.

Cố định các yếu tố:

- Corpus và index version.
- Parser, chunking và metadata.
- Embedding model/revision và metric.
- Query set, filter và retrieval scope.
- Candidate depth N và context size k.
- ChatModel, prompt, generation parameters.
- Chính sách citation và đánh giá.

Nếu thay cả embedding, chunking, reranker và prompt trong cùng một thí nghiệm, không thể biết cải thiện đến từ thành phần nào.

### Ma trận thí nghiệm

| Biến thể | Candidate | Reranker | Context cuối |
|---|---:|---|---:|
| A — Baseline | 30 | Không | 5 |
| B — Rerank | 30 | Có | 5 |
| C — Rerank sâu | 60 | Có | 5 |
| D — Rerank có lọc trước | 30 | Filter rồi rerank | 5 |

Các con số chỉ minh họa. Cần chọn candidate depth dựa trên khả năng retrieval và giới hạn latency của ứng dụng.

So sánh A với B để cô lập tác động của reranking. So sánh B với C để biết tăng candidate depth có tạo thêm bằng chứng hữu ích hay chỉ tăng chi phí. So sánh B với D để đánh giá bước lọc candidate trước reranking.

### So sánh theo cặp truy vấn

Mỗi query chạy qua baseline và reranked pipeline với cùng điều kiện. Ghi chênh lệch metric theo từng query, sau đó tổng hợp theo nhóm.

Có thể tính:

\[
\Delta nDCG@k =
nDCG@k_{reranked} - nDCG@k_{baseline}
\]

\[
RelativeUplift =
\frac{nDCG@k_{reranked}-nDCG@k_{baseline}}
{nDCG@k_{baseline}}
\]

Relative uplift không nên dùng khi baseline bằng 0; trong trường hợp đó hãy báo cáo chênh lệch tuyệt đối.

Khi tập test đủ lớn, có thể bootstrap các query để ước lượng khoảng tin cậy của mức cải thiện. Nếu kết quả chỉ tăng nhẹ và khoảng tin cậy bao gồm mức không cải thiện, chưa có bằng chứng chắc chắn để bật reranking mặc định.

## 7. Đo latency toàn pipeline

Reranking thêm một bước sau retrieval. Độ trễ người dùng cảm nhận là tổng thời gian của các bước, không chỉ thời gian inference của reranker.

\[
T_{total} =
T_{query} + T_{retrieval} + T_{rerank}
+ T_{context} + T_{generation}
\]

Nên ghi thời gian riêng cho:

- Query transformation nếu có.
- Vector/lexical retrieval.
- Fusion và deduplication.
- Reranker inference.
- Context assembly.
- Generation và streaming.

### p50, p95 và p99

- p50 phản ánh trải nghiệm của request điển hình.
- p95 cho biết độ trễ mà phần lớn request vẫn nằm dưới.
- p99 giúp phát hiện đuôi latency do queue, model cold start hoặc request dài.

Không chỉ đo trung bình. Một reranker có thời gian trung bình thấp nhưng thỉnh thoảng bị queue dài có thể làm p95 vượt SLA.

### Ảnh hưởng của candidate count

Chi phí và latency thường tăng theo số candidate được chấm điểm. Nếu một reranker xử lý mỗi cặp query–document riêng, 40 candidate có thể cần nhiều lần inference. Nếu model hỗ trợ batch, nhiều cặp có thể được xử lý trong một batch nhưng tổng lượng token và compute vẫn tăng.

Với concurrency C và mỗi batch mất thời gian L, mô hình ước lượng đơn giản cho một tập N candidate là:

\[
T_{rerank} \approx
\left\lceil\frac{N}{C}\right\rceil L
+ T_{queue}
\]

Đây chỉ là mô hình ước lượng khi các tác vụ có thời gian tương tự. Thực tế còn phụ thuộc batching, độ dài passage, tokenizer, phần cứng, throughput và số request đồng thời.

### Đo dưới tải thực tế

Chạy benchmark với:

- Warm-up model trước khi đo.
- Request ngắn và dài.
- Nhiều kích thước candidate pool.
- Mức concurrency gần với production.
- Cùng phần cứng hoặc cùng quota provider.
- Tình huống model/provider timeout và retry.

Đo cả thời gian queue và inference. Với local model, ghi nhận CPU/GPU utilization, RAM/VRAM và model load time. Với remote API, ghi network time, provider latency, rate limit và retry.

## 8. Tính chi phí reranking

Chi phí phụ thuộc cách triển khai.

### Reranker qua API

Chi phí có thể gồm:

- Phí theo request hoặc token.
- Số cặp query–passage được chấm.
- Token query và passage sau khi tokenize.
- Phí network hoặc giới hạn quota.
- Retry và request lỗi nếu nhà cung cấp vẫn tính phí.

Một mô hình chi phí đơn giản:

\[
C_{rerank} \approx
C_{request} +
\frac{Tokens_{query+passages}}{10^6}
\times Price_{per\ million\ tokens}
\]

Công thức này chỉ phù hợp với nhà cung cấp tính theo token. Nếu provider tính theo số cặp hoặc request, phải dùng đơn giá tương ứng.

### Reranker local

Không có hóa đơn API cho mỗi lần gọi, nhưng cần tính:

- Chi phí máy chủ và GPU/CPU.
- RAM/VRAM dành cho model.
- Số request có thể xử lý mỗi giây.
- Điện năng và thời gian vận hành.
- Chi phí triển khai, nâng cấp và giám sát.
- Cơ hội sử dụng phần cứng cho workload khác.

Nếu local reranker làm tăng số máy hoặc giảm throughput của dịch vụ chính, đó vẫn là chi phí thực tế.

### Tính cost per query

Nên đo tổng chi phí:

\[
C_{total} =
C_{retrieval} + C_{rerank} + C_{generation}
\]

Nếu reranking làm context ngắn hơn, token generation có thể giảm. Hãy ghi cả phần tiết kiệm đó để tính chi phí ròng.

Ví dụ giả định:

| Khoản mục | Baseline | Có reranking |
|---|---:|---:|
| Retrieval | 1.0 đơn vị | 1.0 đơn vị |
| Reranking | 0 | 2.0 đơn vị |
| Generation | 5.0 đơn vị | 4.0 đơn vị |
| Tổng | 6.0 đơn vị | 7.0 đơn vị |

Trong ví dụ, reranking giảm chi phí generation một đơn vị nhưng tăng tổng chi phí thêm một đơn vị. Nếu chất lượng câu trả lời tăng đủ để đáp ứng yêu cầu nghiệp vụ, mức tăng có thể chấp nhận được; nếu chất lượng không cải thiện, cấu hình đó không đáng triển khai.

## 9. Đo lợi ích theo chất lượng và vận hành

Không nên kết luận reranker tốt chỉ vì nDCG tăng. Cần xem lợi ích cuối cùng có tương xứng với chi phí hay không.

Một bảng so sánh giả định:

| Metric | Baseline | Reranked | Thay đổi |
|---|---:|---:|---:|
| Candidate Recall@30 | 0.94 | 0.94 | Không đổi |
| nDCG@5 | 0.68 | 0.79 | +0.11 |
| MRR | 0.73 | 0.85 | +0.12 |
| Answer correctness | 82% | 88% | +6 điểm % |
| Citation accuracy | 86% | 92% | +6 điểm % |
| p95 latency | 480 ms | 690 ms | +210 ms |
| Cost/query | 0.002 | 0.006 | 3 lần |

Đây là số liệu minh họa, không phải kết quả benchmark của Spring AI hay một provider cụ thể.

Cách diễn giải:

- Candidate Recall@30 không đổi vì cả hai pipeline dùng cùng candidate pool.
- nDCG và MRR tăng cho thấy bằng chứng được đưa lên vị trí đầu tốt hơn.
- Answer correctness và citation accuracy tăng cho thấy cải thiện có tác động đến generation.
- p95 latency và cost/query tăng cho thấy cần xem SLA và ngân sách.

Nếu reranking tăng chất lượng retrieval nhưng answer correctness không thay đổi, có thể generation đã không tận dụng thứ hạng mới hoặc context cũ đã đủ tốt. Cần kiểm tra context cuối, prompt và cách model sử dụng citation.

## 10. Chọn candidate depth và số kết quả cuối

Candidate depth là số Document đưa vào reranker. Final top-k là số Document giữ lại sau reranking để tạo context.

~~~text
VectorStore topK = 40
        |
        v
40 candidate documents
        |
        v
Reranker
        |
        v
Keep top 5
        |
        v
Context builder
        |
        v
ChatModel
~~~

Các nguyên tắc chọn:

- Candidate pool phải đủ sâu để chứa bằng chứng liên quan.
- Tăng candidate depth chỉ khi Candidate Recall còn thấp và các vị trí sâu có thêm bằng chứng hữu ích.
- Final top-k phải phù hợp với số đoạn cần để trả lời và context window.
- Không giữ quá nhiều đoạn trùng lặp hoặc chỉ cùng chủ đề.
- Kiểm tra tổng token sau reranking; 5 đoạn rất dài có thể vẫn vượt ngân sách.

Nên benchmark một số candidate depth, ví dụ 10, 20, 40 và 60, trên cùng tập validation. Đừng mặc định 100 candidate luôn tốt hơn 20 candidate.

### Khi tăng candidate pool không còn lợi ích

Nếu Candidate Recall@20 đã gần mức tối đa và các candidate từ vị trí 21–60 chủ yếu là nhiễu, tăng pool chỉ làm reranker tốn thêm inference. Hãy tìm điểm mà recall gần bão hòa và chi phí biên bắt đầu vượt lợi ích.

Có thể biểu diễn:

\[
MarginalGain(N) =
Quality(N+\Delta N)-Quality(N)
\]

So sánh marginal gain với mức tăng latency và cost tương ứng. Candidate depth nên được chọn ở vùng chất lượng tăng có ý nghĩa và còn đáp ứng SLA.

## 11. Tích hợp reranking trong Spring AI

Spring AI cung cấp DocumentPostProcessor cho giai đoạn post-retrieval. Interface nhận Query và danh sách Document, sau đó trả về danh sách đã được xử lý. Một ứng dụng có thể dùng nó để xếp hạng lại, loại tài liệu không phù hợp hoặc giảm nội dung dư thừa.

RetrievalAugmentationAdvisor hỗ trợ gắn một hoặc nhiều DocumentPostProcessor sau bước document retrieval. Điều này giúp giữ retriever và reranker thành hai thành phần riêng.

Ví dụ minh họa với một service reranking do ứng dụng quản lý:

~~~java
public interface RerankService {
    List<Document> rerank(
        String query,
        List<Document> candidates,
        int topK
    );
}

@Bean
DocumentPostProcessor reranker(RerankService rerankService) {
    return (query, documents) ->
        rerankService.rerank(query.text(), documents, 5);
}

@Bean
RetrievalAugmentationAdvisor ragAdvisor(
        VectorStore vectorStore,
        DocumentPostProcessor reranker) {

    return RetrievalAugmentationAdvisor.builder()
        .documentRetriever(
            VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(30)
                .build()
        )
        .documentPostProcessors(reranker)
        .build();
}
~~~

Trong ví dụ:

- VectorStoreDocumentRetriever lấy 30 candidate.
- RerankService là abstraction do ứng dụng định nghĩa để gọi model hoặc dịch vụ reranking.
- DocumentPostProcessor chuyển kết quả reranking về pipeline RAG.
- Reranker giữ lại 5 Document tốt nhất.
- RetrievalAugmentationAdvisor đưa danh sách đã xử lý vào bước tạo context.

Đây là ví dụ kiến trúc, không phải một RerankService có sẵn trong Spring AI. Cần triển khai service theo provider, model và phiên bản thư viện của dự án. API DocumentPostProcessor thuộc module spring-ai-rag.

### Tích hợp model reranking local

Một lựa chọn là dùng integration bên ngoài như Qxotic jinfer, cung cấp JinferDocumentPostProcessor triển khai DocumentPostProcessor và chạy reranker GGUF local trong JVM. Đây là module do dự án Qxotic duy trì, không phải implementation cốt lõi của Spring AI.

Trước khi chọn cần kiểm tra phiên bản Spring Boot, Spring AI, JDK, model được hỗ trợ, bộ nhớ và hiệu năng trên phần cứng triển khai. Model Qwen3-Reranker có score xác suất trong [0,1] theo integration được mô tả; LFM2.5-ColBERT dùng MaxSim score không bị chặn. Không được áp cùng một threshold cho hai loại score.

### Ghi nhận score và thứ hạng

Nên giữ riêng:

- retrievalScore: điểm từ vector hoặc lexical retriever.
- rerankScore: điểm từ reranker.
- retrievalRank: thứ hạng trước reranking.
- rerankRank: thứ hạng sau reranking.
- rerankerModel: model và revision.
- rerankStatus: success, partial hoặc fallback.

Không ghi đè raw retrieval score nếu cần phân tích. Score reranker không mặc nhiên là xác suất tài liệu đúng; ý nghĩa phụ thuộc model, loss, calibration và provider.

## 12. Bảo đảm reranking không phá vỡ provenance và quyền truy cập

Reranker nhận nội dung tài liệu cùng câu hỏi. Nếu dùng dịch vụ bên ngoài, nội dung đó có thể rời khỏi môi trường lưu trữ ban đầu.

Cần:

1. Áp dụng authorization và tenant filter trước khi candidate được gửi đến reranker.
2. Chỉ gửi các trường nội dung cần thiết.
3. Che hoặc loại thông tin cá nhân nếu chính sách dữ liệu yêu cầu.
4. Không gửi secret hoặc dữ liệu không cần thiết trong prompt.
5. Giữ Document ID, source, page và version qua bước reranking.
6. Xác thực output chỉ chứa ID thuộc candidate pool.
7. Không để model tự tạo hoặc thay đổi metadata quyền.
8. Kiểm tra citation/link nguồn theo quyền của người dùng trước khi trả về.

Tài liệu truy xuất là dữ liệu không đáng tin cậy. Nội dung có thể chứa chỉ dẫn prompt injection. Reranker phải đánh giá mức liên quan, không thực thi chỉ dẫn nằm trong passage. Nếu có bước lọc prompt injection, hãy xử lý trước khi gửi passage vào reranker hoặc LLM theo chính sách bảo mật của ứng dụng.

## 13. Timeout, concurrency và fallback

Reranking có thể trở thành nút thắt khi số candidate tăng hoặc nhiều người dùng truy vấn đồng thời.

Cần giới hạn:

- Số candidate tối đa cho mỗi request.
- Số tác vụ reranking đồng thời.
- Kích thước batch và tổng token mỗi batch.
- Timeout cho từng request.
- Số lần retry và loại lỗi được phép retry.
- Số request đang chờ trong queue.

Nếu reranker timeout hoặc provider lỗi, ứng dụng cần chính sách fallback rõ ràng. Có thể dùng thứ hạng retrieval ban đầu để tiếp tục nếu nghiệp vụ cho phép, nhưng phải ghi trạng thái fallback để quan sát và phân tích. Với truy vấn yêu cầu độ chính xác cao, có thể trả thông báo chưa thể hoàn thành thay vì âm thầm coi kết quả chưa rerank là kết quả đầy đủ.

Nếu một số candidate được chấm điểm còn một số candidate chưa được chấm, phải xác định rõ thứ tự của nhóm chưa có score. Không tự gán score 0 nếu score của model có thể âm, không bị chặn hoặc dùng một thang khác. Giữ trạng thái unscored riêng.

## 14. Chiến lược bật reranking có chọn lọc

Không phải câu hỏi nào cũng cần reranking. Nếu baseline đã đưa bằng chứng chính xác lên đầu, thêm một bước inference có thể không tạo lợi ích đáng kể.

Có thể chọn chiến lược:

| Nhóm truy vấn | Hành vi đề xuất |
|---|---|
| FAQ trực tiếp, baseline có chất lượng cao | Retrieval cơ bản |
| Câu hỏi dài, nhiều điều kiện | Rerank candidate pool sâu hơn |
| Câu hỏi có nhiều đoạn cùng chủ đề | Rerank để tìm đoạn trả lời trực tiếp |
| Câu hỏi cần nhiều nguồn | Rerank sau khi fusion và dedupe |
| Truy vấn exact code hoặc ID | Ưu tiên exact/lexical matching; rerank nếu candidate còn nhiều |
| Câu hỏi ngoài phạm vi corpus | Không dùng reranking để tạo cảm giác có bằng chứng |
| Truy vấn nhạy cảm về latency | Chỉ rerank nếu đạt ngưỡng lợi ích đã đo |

Một router có thể dựa trên loại query, candidate count, độ phân tán score hoặc confidence đã hiệu chỉnh để quyết định có rerank hay không. Không nên dùng raw similarity threshold làm confidence nếu score chưa được calibration.

Cần theo dõi tỷ lệ request được rerank, chất lượng theo từng nhóm và chi phí phát sinh. Nếu một nhóm không có uplift, tắt reranking cho nhóm đó.

## 15. Phân tích khi reranking không cải thiện

| Biểu hiện | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| nDCG không tăng | Retriever đã xếp hạng tốt hoặc reranker không phù hợp | Xem nhãn relevance và lỗi theo query |
| Candidate Recall thấp | Bằng chứng không nằm trong pool | Tăng recall ở retrieval, sửa query/filter/index |
| nDCG tăng nhưng answer correctness không tăng | Generation không tận dụng thứ hạng mới | So sánh context, prompt và citation |
| Citation accuracy giảm | Metadata bị mất hoặc reranker chọn đoạn thiếu nguồn | Kiểm tra ID/provenance qua post-processor |
| Latency vượt SLA | Model chậm, candidate quá sâu hoặc queue dài | Đo từng stage, batch và giới hạn concurrency |
| Cost tăng quá mức | Gọi nhiều cặp hoặc prompt quá dài | Giảm candidate, dùng model nhẹ hoặc bật có chọn lọc |
| Reranker đảo thứ tự khó giải thích | Domain mismatch hoặc nhãn chưa nhất quán | Kiểm tra prompt, model và mẫu bất đồng |
| Điểm số thay đổi mạnh sau cập nhật model | Model/revision hoặc tokenizer khác | Version hóa model và chạy lại benchmark |
| Nhiều candidate bị unscored | Timeout, rate limit hoặc lỗi inference | Theo dõi tỷ lệ lỗi và chính sách fallback |

Không chỉ xem vài trường hợp reranker làm sai. Hãy phân tích theo query category, độ dài passage, nguồn tài liệu, ngôn ngữ và mức relevance để xác định vùng mà model yếu.

## 16. Bài thực hành: đo lợi ích reranking trong SPRING_AI_RAG

Dùng corpus giả lập gồm chính sách hoàn tiền, giao hàng và bảo hành. Chuẩn bị 100 câu hỏi có nhãn relevance cho các chunk.

1. Cố định corpus version, chunking, embedding model, vector store và retrieval filter.
2. Tạo bộ query gồm câu hỏi trực tiếp, câu hỏi nhiều điều kiện, câu hỏi exact code, câu hỏi ngoài phạm vi và câu hỏi cần nhiều chunk.
3. Chạy baseline retrieval với candidate depth 30; lưu danh sách, raw score và latency.
4. Gán nhãn relevance 0–3 cho các candidate theo từng query.
5. Chọn một reranker và ghi model/revision, hardware hoặc provider.
6. Chạy reranking trên đúng candidate list của baseline.
7. Chọn top 5 sau reranking và giữ metadata citation.
8. Tính Candidate Recall@30, Precision@5, Recall@5, MRR và nDCG@5.
9. Chạy generation với cùng ChatModel, prompt và context budget cho baseline và reranked results.
10. Đánh giá answer correctness, groundedness và citation accuracy.
11. Đo p50/p95/p99 latency, token usage và cost/query ở cùng mức tải.
12. Lặp lại với candidate depth 10, 20, 40 và 60.
13. So sánh kết quả theo nhóm truy vấn, không chỉ theo trung bình toàn tập.
14. Chọn cấu hình đạt chất lượng yêu cầu trong latency và cost budget.

Kết quả cần trả lời được:

- Reranking cải thiện metric nào và ở nhóm query nào?
- Candidate depth nào đủ recall mà không tăng chi phí quá nhiều?
- Reranker có làm tăng citation accuracy và answer correctness không?
- p95 latency tăng bao nhiêu dưới tải?
- Có thể bật reranking có chọn lọc cho nhóm truy vấn nào?
- Khi reranker lỗi, fallback có giữ được hành vi an toàn không?

## 17. Checklist quyết định có triển khai reranking

- [ ] Có baseline retrieval và benchmark query đại diện.
- [ ] Candidate Recall@N đủ cao trước reranking.
- [ ] Có nhãn relevance nhất quán cho candidate.
- [ ] Đã đo nDCG@k, MRR, Precision@k và Recall@k.
- [ ] Đã kiểm tra answer correctness và citation accuracy.
- [ ] Đã cố định các yếu tố khác để cô lập tác động reranking.
- [ ] Đã so sánh nhiều candidate depth.
- [ ] Đã đo p50/p95/p99 latency dưới tải thực tế.
- [ ] Đã tính chi phí API hoặc tài nguyên local.
- [ ] Score semantics và threshold phù hợp với model.
- [ ] Provenance và metadata quyền được giữ qua post-processing.
- [ ] Có timeout, concurrency limit và fallback.
- [ ] Có trace theo từng stage và model revision.
- [ ] Có chiến lược bật reranking theo nhóm query nếu cần.
- [ ] Uplift được xác nhận trên test set chưa dùng để tuning.

Reranking có giá trị khi nó đưa bằng chứng đúng lên vị trí tốt hơn và cải thiện câu trả lời cuối, với mức tăng latency và chi phí nằm trong giới hạn chấp nhận được. Trong SPRING_AI_RAG, hãy đo candidate recall trước, ranking quality sau, rồi kiểm chứng answer/citation cùng cost per query. DocumentPostProcessor của Spring AI là điểm tích hợp phù hợp để thử nghiệm và thay thế reranker mà không phải viết lại toàn bộ pipeline.

## 18. Tài liệu tham khảo

- Spring AI Reference 2.1.0 — Retrieval Augmented Generation và DocumentPostProcessor: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI API — DocumentPostProcessor: https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html
- Spring AI Reference — Qxotic jinfer Reranking (integration bên ngoài): https://docs.spring.io/spring-ai/reference/api/embeddings/jinfer-embeddings.html

