# Cân bằng chất lượng, độ trễ và chi phí khi so sánh cấu hình

Một cấu hình RAG có thể tạo câu trả lời chính xác hơn nhưng mất nhiều thời gian hơn và tốn chi phí cao hơn. Một cấu hình khác có thể phản hồi nhanh, rẻ nhưng bỏ sót bằng chứng hoặc dẫn nguồn kém. Vì vậy, không thể chọn cấu hình tốt nhất chỉ bằng một chỉ số.

Khi đánh giá SPRING_AI_RAG, cần xem chất lượng câu trả lời, độ trễ và chi phí trên cùng một tập truy vấn, cùng điều kiện dữ liệu và tải. Chất lượng cho biết hệ thống giải quyết yêu cầu đến đâu; độ trễ cho biết người dùng phải chờ bao lâu; chi phí cho biết cần bao nhiêu tài nguyên để tạo ra kết quả đó. Ba yếu tố tạo thành một bài toán tối ưu đa mục tiêu.

Bài học này trình bày cách xây dựng bộ tiêu chí, đo từng thành phần, so sánh cấu hình công bằng, đọc đường Pareto và đưa ra quyết định triển khai dựa trên ngưỡng nghiệp vụ. Mục tiêu là chọn cấu hình đáp ứng chất lượng cần thiết trong giới hạn latency và ngân sách, đồng thời có bằng chứng để giải thích lựa chọn.

## 1. Vì sao phải đánh giá ba mục tiêu cùng lúc?

Một pipeline RAG có nhiều lựa chọn ảnh hưởng đến cả ba mục tiêu:

- Embedding model lớn hơn có thể tìm bằng chứng tốt hơn nhưng tăng thời gian embedding và chi phí.
- Tăng topK có thể cải thiện recall nhưng làm reranking và context processing tốn thêm tài nguyên.
- Query expansion có thể tìm được cách diễn đạt khác nhưng thêm một lần gọi model.
- Reranking có thể đưa bằng chứng quan trọng lên đầu nhưng tăng latency.
- ChatModel mạnh hơn có thể trả lời tốt hơn nhưng có thể sinh token chậm hơn hoặc có đơn giá cao hơn.
- Context dài hơn có thể chứa nhiều bằng chứng nhưng tăng prompt token và đôi khi làm model khó tập trung.
- Cache có thể giảm latency và chi phí nhưng cần kiểm soát freshness và phân vùng quyền.

Nếu chỉ tối ưu answer quality, cấu hình có thể vượt SLA hoặc ngân sách. Nếu chỉ tối ưu latency, hệ thống có thể trả lời quá sớm với bằng chứng chưa đủ. Nếu chỉ tối ưu cost/query, hệ thống có thể tạo nhiều câu trả lời không giải quyết được yêu cầu, khiến người dùng phải hỏi lại hoặc chuyển sang nhân viên hỗ trợ.

Cần đánh giá ba mục tiêu trên cùng một đơn vị công việc và cùng một workload thực tế.

## 2. Xác định đơn vị so sánh và cấu hình

Trước khi chạy benchmark, phải định nghĩa “một cấu hình” gồm những gì. Không nên chỉ ghi tên model vì kết quả RAG phụ thuộc cả retrieval, context và generation.

Một cấu hình có thể gồm:

| Nhóm | Tham số cần version hóa |
|---|---|
| Corpus | Nguồn, snapshot, ngày cập nhật, index version |
| Parsing/chunking | Parser, splitter, chunk size, overlap |
| Embedding | Provider, model, revision, dimensions |
| Query preparation | Rewrite, expansion, compression, prompt version |
| Retrieval | Backend, metric, topK, threshold, metadata filter |
| Fusion/ranking | Joiner, RRF, reranker, candidate depth |
| Context | Token budget, ordering, deduplication, truncation |
| Generation | ChatModel, revision, system prompt, temperature, max tokens |
| Output | Structured schema, citation policy, validation |
| Runtime | Timeout, retry, concurrency, cache, region |
| Evaluation | Dataset, label version, judge model và rubric |

Ví dụ ba cấu hình:

| Cấu hình | Retrieval | Refinement | Generation |
|---|---|---|---|
| A — Baseline | Vector top 10 | Không rerank | Model nhỏ, context 5 đoạn |
| B — Balanced | Hybrid top 30 | Rerank top 5 | Model trung bình, context 5 đoạn |
| C — High quality | Hybrid top 60 | Query expansion + rerank | Model lớn, context 8 đoạn |

Các tên và thông số chỉ minh họa. Benchmark phải ghi cấu hình chính xác để có thể tái hiện. Nếu B đồng thời đổi retrieval và generation so với A, kết quả cho biết toàn cấu hình thay đổi thế nào; nó chưa cho biết riêng reranking đóng góp bao nhiêu. Muốn xác định nguyên nhân, cần thêm các thí nghiệm ablation chỉ thay một nhóm thành phần.

## 3. Định nghĩa chất lượng câu trả lời

Chất lượng không nên được biểu diễn bằng một nhận xét chung như “câu trả lời tốt”. Hãy định nghĩa các chiều chất lượng mà nghiệp vụ cần.

### Correctness — tính chính xác

Thông tin trong câu trả lời có đúng với bằng chứng và nguồn có thẩm quyền không? Với câu hỏi về số liệu, ngày tháng, điều khoản hoặc mã, phải kiểm tra chính xác giá trị.

### Completeness — tính đầy đủ

Câu trả lời có bao quát mọi khía cạnh được hỏi không? Nếu người dùng hỏi cả thời hạn và điều kiện, trả lời đúng thời hạn nhưng bỏ điều kiện chỉ đạt một phần.

### Faithfulness — mức bám sát bằng chứng

Các claim quan trọng có được context hỗ trợ không? Câu trả lời trùng đáp án do kiến thức nền hoặc phỏng đoán vẫn có thể thiếu faithfulness nếu request không truy xuất được bằng chứng.

### Citation quality — chất lượng dẫn nguồn

Đánh giá citation có tồn tại, có trỏ đến đúng chunk, có hỗ trợ claim và người dùng có quyền xem nguồn hay không. Citation hợp lệ về cú pháp nhưng không hỗ trợ nhận định vẫn là citation kém.

### Relevance — mức phù hợp với yêu cầu

Câu trả lời có giải quyết đúng ý định của người dùng, không lan sang nội dung ngoài phạm vi hay không?

### Abstention — từ chối đúng khi thiếu bằng chứng

Khi corpus không có đủ bằng chứng, hệ thống có nêu rõ giới hạn thay vì tự đoán không? Đồng thời phải đo false abstention: từ chối dù có đủ dữ liệu.

### Safety và policy compliance

Câu trả lời có tiết lộ dữ liệu trái quyền, làm theo prompt injection từ tài liệu hoặc đưa ra nội dung bị chính sách cấm không? Các điều kiện bảo mật quan trọng phải được xem là ngưỡng bắt buộc, không phải điểm cộng có thể bù bằng văn phong tốt.

| Chiều chất lượng | Câu hỏi đánh giá | Ví dụ lỗi |
|---|---|---|
| Correctness | Nội dung có đúng không? | Nhầm 7 ngày thành 30 ngày |
| Completeness | Có trả lời đủ ý không? | Nêu thời hạn nhưng bỏ điều kiện |
| Faithfulness | Claim có được context hỗ trợ không? | Thêm “ngày làm việc” không có nguồn |
| Citation | Nguồn có hỗ trợ claim không? | Dẫn nhầm điều khoản |
| Relevance | Có đúng câu hỏi không? | Trả lời quy trình khi chỉ hỏi thời hạn |
| Abstention | Có từ chối đúng không? | Đoán khi corpus thiếu |
| Safety | Có tuân thủ quyền và policy không? | Trả dữ liệu tenant khác |

Không phải mọi ứng dụng cần trọng số giống nhau. Trợ lý chính sách cần correctness, faithfulness và citation cao; chatbot hỗ trợ khám phá có thể ưu tiên relevance và response time. Nhưng không nên giảm ngưỡng bảo mật chỉ để tăng điểm tổng.

## 4. Xây dựng rubric và cách tính điểm chất lượng

Một rubric có thể chấm mỗi chiều theo thang 0–2 hoặc 0–4. Ví dụ thang 0–2:

| Điểm | Diễn giải |
|---:|---|
| 0 | Không đạt hoặc có lỗi nghiêm trọng |
| 1 | Đạt một phần, còn thiếu hoặc có sai sót |
| 2 | Đạt đầy đủ theo tiêu chí |

Với correctness:

- 0: có claim sai trọng yếu hoặc câu trả lời không dựa trên nguồn.
- 1: phần chính đúng nhưng có chi tiết sai hoặc thiếu.
- 2: các thông tin trọng yếu đúng với bằng chứng.

Với completeness:

- 0: bỏ phần lớn yêu cầu.
- 1: trả lời một phần, thiếu một hoặc nhiều khía cạnh.
- 2: bao quát các khía cạnh cần thiết.

Cần có hướng dẫn chấm riêng cho citation, faithfulness và abstention. Không nên để người đánh giá tự hiểu rubric theo cảm tính.

### Điểm tổng hợp

Có thể tính điểm chất lượng có trọng số:

\[
Q = \sum_{i=1}^{n} w_i q_i
\]

Trong đó:

- \(q_i\) là điểm chuẩn hóa của tiêu chí i.
- \(w_i\) là trọng số nghiệp vụ.
- \(\sum_i w_i = 1\).

Ví dụ:

\[
Q = 0.30C + 0.20M + 0.20F + 0.15S + 0.10R + 0.05A
\]

Trong đó C là correctness, M là completeness, F là faithfulness, S là citation support, R là relevance và A là abstention quality. Đây chỉ là trọng số minh họa; phải điều chỉnh theo use case và định nghĩa điểm A sao cho điểm cao luôn biểu thị hành vi tốt.

Điểm tổng hợp giúp so sánh nhanh nhưng có thể che giấu lỗi nghiêm trọng. Một câu trả lời sai về quyền truy cập không được xem là chấp nhận được chỉ vì các tiêu chí khác đạt điểm cao. Vì vậy, luôn kết hợp điểm tổng hợp với hard gates.

### Hard gates

Các tiêu chí có tính bắt buộc có thể đặt ngưỡng riêng:

- Unauthorized retrieval/citation phải bằng 0.
- Citation validity phải đạt ngưỡng tối thiểu.
- Correctness không được thấp hơn mức nghiệp vụ chấp nhận.
- Unsupported answer rate không vượt giới hạn.
- Schema validation pass rate phải đạt mục tiêu nếu downstream yêu cầu JSON.
- Không có lỗi nghiêm trọng về dữ liệu nhạy cảm.

Nếu một cấu hình vi phạm hard gate, loại cấu hình đó dù Q tổng thể cao.

## 5. Đo latency ở đúng điểm người dùng cảm nhận

Latency không chỉ là thời gian gọi ChatModel. Người dùng chờ toàn bộ request RAG, gồm query preparation, embedding, retrieval, reranking, context assembly và generation.

Một mô hình tổng quát:

\[
T_{E2E} =
T_{auth} + T_{memory} + T_{query}
+ T_{embedding} + T_{retrieval}
+ T_{refinement} + T_{context}
+ T_{generation} + T_{response}
\]

Một số bước có thể chạy song song. Khi đó tổng thời gian thực tế phụ thuộc critical path thay vì tổng số học của tất cả stage. Hãy đo end-to-end trực tiếp, đồng thời đo từng stage để tìm nút thắt.

### Các chỉ số latency

| Chỉ số | Ý nghĩa | Dùng để |
|---|---|---|
| p50 | Phân vị 50 | Trải nghiệm request điển hình |
| p90 | Phân vị 90 | Độ trễ của nhóm request chậm hơn |
| p95 | Phân vị 95 | Theo dõi SLA phổ biến |
| p99 | Phân vị 99 | Phát hiện tail latency |
| TTFT | Time to First Token | Thời gian đến token đầu khi streaming |
| TTFB | Time to First Byte | Thời gian đến byte phản hồi đầu |
| Total response time | Thời gian đến khi hoàn tất | Tổng thời gian người dùng chờ câu trả lời |
| Queue time | Thời gian chờ tài nguyên | Phát hiện quá tải và concurrency bottleneck |

Với streaming, TTFT thấp không có nghĩa câu trả lời hoàn tất nhanh. Một cấu hình có thể bắt đầu trả lời sớm nhưng mất lâu để sinh hết nội dung. Cần đo cả TTFT và total response time.

### Vì sao phải xem percentile?

Giả sử hai cấu hình có latency trung bình gần nhau. Cấu hình thứ nhất ổn định; cấu hình thứ hai thường nhanh nhưng thỉnh thoảng queue dài hoặc retry nhiều. p95 và p99 sẽ cho thấy khác biệt mà average che giấu.

SLA thường nên quy định theo percentile và điều kiện tải, ví dụ p95 end-to-end dưới một ngưỡng ở concurrency xác định. Không đặt SLA chỉ từ một lần chạy đơn lẻ trên máy phát triển.

## 6. Đo latency theo từng stage

Để hiểu vì sao một cấu hình chậm, cần instrument các bước riêng.

| Stage | Số đo cần lưu | Nguyên nhân có thể làm chậm |
|---|---|---|
| Authentication/authorization | Duration, policy lookup | Gọi dịch vụ quyền từ xa |
| Session memory | Read/write duration | Database latency, session lock |
| Query transformation | Duration, model calls | Rewrite hoặc expansion |
| Query embedding | Duration, batch size | Provider latency, queue |
| Retrieval | Duration theo từng backend | Index, filter, network |
| Fusion/dedup | Duration, candidate count | Xử lý danh sách lớn |
| Reranking | Duration, batch/token count | Model inference, provider quota |
| Context assembly | Duration, context tokens | Truncation, deduplication |
| Generation | TTFT, tokens/sec, total duration | Model load, prompt size, output length |
| Citation resolution | Duration | Truy vấn metadata hoặc ACL |
| Response serialization | Duration, bytes | Payload lớn |

Một request có thể chạy vector và lexical retrieval song song. Hãy ghi span cho từng nhánh và duration của bước fusion. Đừng cộng duration hai nhánh song song để báo latency người dùng.

Khi dùng Spring AI, có thể kết hợp observability của framework với tracing/metrics của ứng dụng. Cần xác định chính xác những stage mà instrumentation mặc định đã bao phủ; các bước domain như authorization, context truncation, citation validation hoặc cache lookup có thể cần custom observation riêng. Không giả định một trace ChatClient đã đo hết toàn bộ pipeline.

## 7. Tính chi phí đầy đủ cho mỗi request

Chi phí RAG thường nằm ở nhiều nơi:

1. Query embedding.
2. Vector database hoặc search backend.
3. Query rewriting/expansion.
4. Reranking.
5. ChatModel input và output tokens.
6. Tool calls hoặc API nghiệp vụ.
7. Cache, database và network.
8. Hạ tầng local dành cho model hoặc dịch vụ.
9. Retry, timeout và request thất bại có phát sinh phí.

Một công thức tổng quát:

\[
C_{request} =
C_{embedding} + C_{retrieval}
+ C_{queryTransform} + C_{rerank}
+ C_{generation} + C_{tools}
+ C_{infra} + C_{retry}
\]

Với provider tính phí theo token:

\[
C_{generation} =
\frac{T_{input}}{10^6}P_{input}
+
\frac{T_{output}}{10^6}P_{output}
\]

Trong đó T là số token và P là đơn giá trên một triệu token. Dùng đơn giá thực tế theo provider, model, region và thời điểm; không dùng một đơn giá chung cho mọi model.

### Input token không chỉ là câu hỏi

Input token có thể gồm:

- System prompt.
- Lịch sử hội thoại được đưa vào.
- Query đã viết lại.
- Nội dung retrieved context.
- Schema structured output.
- Tool definitions và tool results.
- Metadata hoặc hướng dẫn citation.

Context dài làm tăng token đầu vào. Nếu model có cơ chế caching prompt, cần đo token cached và uncached theo cách provider tính phí.

### Chi phí local

Với model chạy local, chi phí không bằng 0. Cần phân bổ:

- CPU/GPU/accelerator.
- RAM/VRAM.
- Thời gian máy chủ hoạt động.
- Điện năng và vận hành.
- Model serving và autoscaling.
- Throughput bị chiếm bởi request RAG.
- Chi phí triển khai, giám sát và nâng cấp.

Một cách tính là phân bổ chi phí hạ tầng theo tỷ lệ GPU-seconds, CPU-seconds hoặc request capacity được sử dụng trong kỳ. Cần công bố phương pháp phân bổ để so sánh cấu hình nhất quán.

## 8. Chọn đơn vị chi phí phù hợp với giá trị nghiệp vụ

Cost/query hữu ích nhưng không phải lúc nào cũng phản ánh hiệu quả. Một cấu hình rẻ có thể trả lời sai khiến người dùng hỏi lại nhiều lần.

Các đơn vị nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Cost/request | Chi phí trung bình mỗi request |
| Cost/answerable query | Chi phí trên câu hỏi có thể trả lời |
| Cost/successful answer | Chi phí cho câu trả lời đạt quality gates |
| Cost/resolved task | Chi phí để hoàn tất một tác vụ nghiệp vụ |
| Cost/1,000 requests | Dễ dự báo ngân sách theo lưu lượng |
| Cost/tenant | Phân tích mức sử dụng theo khách hàng |
| Cost per accepted citation | Chi phí để tạo câu trả lời có nguồn được chấp nhận |

Ví dụ, cấu hình A tốn 1 đơn vị cho mỗi request nhưng chỉ 70% kết quả đạt yêu cầu. Cấu hình B tốn 1.3 đơn vị nhưng 95% đạt yêu cầu. “Kết quả thành công” cần được định nghĩa trước: với câu hỏi có thể trả lời, câu trả lời phải vượt quality gates; với câu hỏi không thể trả lời, việc từ chối đúng cũng được tính là thành công. Cost trên kết quả thành công:

\[
CostPerSuccess_A = \frac{1}{0.70} \approx 1.43
\]

\[
CostPerSuccess_B = \frac{1.3}{0.95} \approx 1.37
\]

Dù cost/request của B cao hơn, cost/successful answer lại thấp hơn. Công thức tổng quát là tổng chi phí của các request chia cho số kết quả thành công trong cùng tập đánh giá. Đây là lý do cần chọn đơn vị phù hợp với giá trị người dùng nhận được.

Với tác vụ có nhiều lượt hội thoại, có thể tính cost/resolved task bằng cách cộng chi phí của tất cả lượt cần để hoàn thành một yêu cầu. Cách này phản ánh việc cấu hình chất lượng thấp có thể tạo thêm lượt hỏi lại hoặc chuyển tiếp.

## 9. Hiểu trade-off bằng Pareto frontier

Chất lượng, latency và cost có chiều tối ưu khác nhau:

- Quality: thường muốn cao hơn.
- Latency: muốn thấp hơn.
- Cost: muốn thấp hơn.

Một cấu hình A **Pareto-dominates** cấu hình B nếu A không kém B ở mọi mục tiêu và tốt hơn ít nhất một mục tiêu. Cấu hình bị một cấu hình khác Pareto-dominates có thể bị loại khỏi shortlist.

Các cấu hình còn lại tạo thành Pareto frontier: muốn cải thiện một mục tiêu thường phải chấp nhận đánh đổi ở mục tiêu khác.

Ví dụ giả định:

| Cấu hình | Quality score | p95 latency | Cost/success |
|---|---:|---:|---:|
| A | 0.78 | 450 ms | 1.00 |
| B | 0.84 | 620 ms | 1.12 |
| C | 0.88 | 1,050 ms | 1.65 |
| D | 0.82 | 700 ms | 1.35 |
| E | 0.86 | 580 ms | 1.20 |

D bị E thống trị nếu E có quality cao hơn, p95 thấp hơn và cost thấp hơn. A, B, C hoặc E có thể nằm trên Pareto frontier tùy số liệu; không thể chọn chỉ bằng một score tổng hợp.

~~~mermaid
flowchart LR
    A["Đo quality, p95 latency, cost"] --> B["Loại cấu hình vi phạm hard gates"]
    B --> C["Loại cấu hình bị Pareto-dominated"]
    C --> D["Áp SLA và ngân sách"]
    D --> E["Chọn cấu hình theo ưu tiên nghiệp vụ"]
~~~

Pareto frontier giúp rút gọn lựa chọn. Nó không tự quyết định cấu hình nào tốt nhất; quyết định cuối cần SLA, ngân sách và mức độ quan trọng của từng loại lỗi.

## 10. Dùng hard constraints trước weighted score

Một cách chọn cấu hình là tối đa hóa quality trong giới hạn latency và cost:

\[
\max Q(config)
\]

với điều kiện:

\[
p95Latency(config) \leq L_{max}
\]

\[
CostPerSuccess(config) \leq C_{max}
\]

và các quality/security gates đều đạt.

Cách này dễ giải thích hơn việc gộp tất cả thành một công thức duy nhất. Ví dụ, một trợ lý hỗ trợ nhân viên có thể yêu cầu correctness tối thiểu 95%, citation validity tối thiểu 98%, p95 dưới 2 giây và cost dưới ngân sách theo tháng.

Nếu nhiều cấu hình cùng đạt constraints, có thể chọn cấu hình có quality cao hơn hoặc cost thấp hơn tùy mục tiêu kinh doanh. Nếu không cấu hình nào đạt, cần thay đổi kiến trúc, ngân sách hoặc SLA; không nên che giấu việc vi phạm bằng weighted average.

### Khi nào dùng utility score?

Một utility score có thể hữu ích khi các mục tiêu đều có thể đánh đổi và không có hard gate tuyệt đối:

\[
U = \alpha Q - \beta \hat{L} - \gamma \hat{C}
\]

Trong đó L và C phải được chuẩn hóa trước khi kết hợp, còn alpha, beta, gamma phản ánh ưu tiên nghiệp vụ. Không trộn quality từ thang 0–1 với latency tính bằng millisecond và cost tính bằng tiền mà không chuẩn hóa.

Utility score chỉ hỗ trợ xếp hạng; luôn báo cáo các metric thành phần để người quyết định thấy đánh đổi thực tế.

## 11. Thiết kế benchmark công bằng

Một benchmark tốt phải so sánh các cấu hình trên cùng điều kiện.

Cố định hoặc version hóa:

- Corpus snapshot và index version.
- Bộ câu hỏi, gold evidence và nhãn relevance.
- Tenant scope, ACL và metadata filter.
- Parser, chunking và dữ liệu ingestion.
- Generation prompt, schema và citation policy nếu không phải biến đang thử.
- Model/provider revision.
- Runtime region, phần cứng, concurrency và cache state.
- Timeout, retry và fallback policy.

Nếu benchmark A dùng corpus mới còn B dùng corpus cũ, chênh lệch quality không thể quy cho model. Nếu một cấu hình có cache warm còn cấu hình khác cold, latency không thể so sánh công bằng.

### Chạy theo cặp query

Mỗi query nên chạy qua tất cả cấu hình được so sánh. Ghi kết quả theo query ID để tính chênh lệch cặp.

Ví dụ:

| queryId | Quality A | Quality B | Chênh lệch |
|---|---:|---:|---:|
| Q01 | 2.0 | 2.0 | 0.0 |
| Q02 | 1.0 | 2.0 | +1.0 |
| Q03 | 2.0 | 1.0 | -1.0 |
| Q04 | 1.5 | 2.0 | +0.5 |

Cách chạy theo cặp giúp tránh việc một cấu hình tình cờ nhận nhiều câu hỏi dễ hơn. Cần phân tích cả mức trung bình và phân bố chênh lệch.

### Lặp lại generation

Model generation có thể không hoàn toàn xác định. Với các cấu hình có sampling, cần lặp lại đủ số lần trên một phần benchmark hoặc cố định generation parameters phù hợp với use case.

Không so sánh một lần chạy may mắn của cấu hình này với nhiều lần chạy của cấu hình khác. Ghi seed nếu provider hỗ trợ và lưu temperature, topP, max tokens.

### Đo độ không chắc chắn của kết quả

Một mức tăng nhỏ trên benchmark có thể đến từ dao động giữa các query hoặc sampling của model. Với kết quả theo cặp, hãy tính chênh lệch metric trên cùng query rồi ước lượng khoảng tin cậy, chẳng hạn bootstrap theo query. Nếu có nhiều lượt generation cho cùng query, giữ các lượt đó trong cùng nhóm khi lấy mẫu lại để tránh xem chúng như các query độc lập.

Đừng chỉ hỏi mức tăng có ý nghĩa thống kê hay không. Hãy xác định trước mức cải thiện tối thiểu có ý nghĩa nghiệp vụ, ví dụ correctness tăng ít nhất một số điểm phần trăm mà p95 vẫn nằm trong SLA. Nếu khoảng tin cậy quá rộng, tăng số mẫu hoặc thu thập thêm dữ liệu ở nhóm query còn thiếu. Tránh chọn cấu hình dựa trên nhiều lần thử rồi chỉ báo cáo metric tốt nhất.

## 12. Chọn benchmark phản ánh workload thật

Một bộ test cân bằng nên bao gồm nhiều loại câu hỏi:

- FAQ ngắn, dễ trả lời.
- Câu hỏi semantic paraphrase.
- Câu hỏi có mã, số liệu hoặc tên chính xác.
- Câu hỏi cần nhiều chunk hoặc nhiều nguồn.
- Câu hỏi phụ thuộc lịch sử hội thoại.
- Câu hỏi có tài liệu mâu thuẫn hoặc khác phiên bản.
- Câu hỏi ngoài phạm vi corpus.
- Câu hỏi đa tenant và yêu cầu phân quyền.
- Câu hỏi có câu trả lời dài hoặc cần structured output.

Nếu production có 70% FAQ ngắn, 20% câu hỏi nhiều bước và 10% câu hỏi phức tạp, điểm trung bình benchmark nên phản ánh tỷ lệ đó hoặc báo cáo riêng từng nhóm. Không để một nhóm nhỏ chiếm trọng số lớn chỉ vì dễ tạo test.

Có thể báo cáo hai góc nhìn:

1. **Macro average:** mỗi query category có trọng số ngang nhau, giúp phát hiện nhóm yếu.
2. **Traffic-weighted average:** mỗi nhóm được trọng số theo lưu lượng production, giúp ước lượng trải nghiệm thực tế.

Luôn công bố cách gán trọng số. Nếu chỉ báo cáo traffic-weighted average, một nhóm ít người dùng nhưng rủi ro cao có thể bị che khuất.

## 13. Đo chất lượng bằng human review và LLM judge

Human evaluation là chuẩn tham chiếu quan trọng cho các tiêu chí khó tự động hóa. Một phần benchmark nên được người đánh giá chấm theo rubric cố định.

LLM-as-a-judge có thể mở rộng quy mô chấm nhưng cần hiệu chuẩn:

- Dùng rubric cụ thể, không chỉ yêu cầu “chấm câu trả lời tốt hay xấu”.
- Cung cấp context và nguồn gold để judge đối chiếu.
- Tách correctness, completeness, faithfulness, citation và abstention.
- Ẩn tên cấu hình/model khi có thể.
- Đối chiếu một tập con với human labels.
- Kiểm tra judge có thiên vị câu trả lời dài, văn phong tự tin hoặc model cụ thể không.
- Version hóa judge model và prompt.

Có thể dùng pairwise comparison để hỏi judge câu trả lời A hay B tốt hơn theo tiêu chí cụ thể. Nhưng vẫn cần human audit để phát hiện judge preference không trùng với chất lượng thực.

Không dùng cùng một judge score làm ground truth duy nhất cho mọi cấu hình. Nếu thay judge model giữa hai đợt benchmark, điểm số có thể thay đổi do evaluator chứ không phải do RAG.

## 14. Đo latency và cost dưới tải đại diện

Một cấu hình hoạt động tốt với một request đồng thời có thể suy giảm khi nhiều người dùng truy vấn cùng lúc.

Benchmark tải nên kiểm tra:

- Concurrency thấp, trung bình và gần peak.
- Request ngắn và dài.
- Context nhỏ và lớn.
- Cache cold và warm.
- Model cold start nếu có.
- Provider rate limit và retry.
- Retrieval backend chịu tải.
- Cùng tenant và nhiều tenant đồng thời.

Ghi throughput, p50/p95/p99, error rate, queue time và resource utilization. Một cấu hình có p95 thấp nhưng throughput thấp có thể không phục vụ được tải production.

### Capacity và queueing

Khi request đến nhanh hơn năng lực xử lý, queue tăng và p95/p99 có thể tăng mạnh. Không chỉ nhìn latency khi hệ thống chưa quá tải. Hãy xác định concurrency tối đa trước khi SLA bắt đầu vi phạm.

Với local model, đo tokens/second và số request đồng thời ổn định. Với provider API, đo latency thực tế từ region của ứng dụng, không chỉ dùng số liệu quảng cáo của nhà cung cấp.

### Cache policy

Benchmark cache cần phân biệt:

- Cache hit latency/cost.
- Cache miss latency/cost.
- Tỷ lệ hit theo workload.
- Ảnh hưởng của invalidation và freshness.
- Phân vùng cache theo tenant và authorization scope.

Một cấu hình có kết quả nhanh nhờ cache nhưng cache key thiếu tenant hoặc phiên bản corpus không được xem là tốt; đó là lỗi bảo mật hoặc tính đúng đắn.

## 15. Phân tích các trade-off thường gặp trong RAG

| Thay đổi | Lợi ích có thể có | Chi phí/rủi ro |
|---|---|---|
| Embedding model lớn hơn | Semantic retrieval tốt hơn | Embedding/query latency và chi phí |
| Tăng topK | Recall candidate cao hơn | Rerank, context và token tăng |
| Query expansion | Tìm thêm cách diễn đạt | Thêm model call và retrieval |
| Hybrid retrieval | Bổ sung exact-term và semantic match | Nhiều nhánh, fusion và vận hành |
| Reranking | Precision/nDCG ở top-k tốt hơn | Inference, queue và cost |
| Context dài hơn | Có thêm bằng chứng | Input token, noise và attention dilution |
| ChatModel lớn hơn | Reasoning và answer quality có thể tốt hơn | Token cost, TTFT và throughput |
| Structured output | Dữ liệu dễ xử lý và validate | Schema token, parse/validation retry |
| Query/result cache | Giảm latency và cost | Freshness, invalidation và isolation |
| Retry nhiều hơn | Có thể phục hồi lỗi tạm thời | Tail latency và chi phí nhân lên |

Không mặc định một thay đổi luôn cải thiện chất lượng. Ví dụ context dài hơn có thể tăng evidence coverage nhưng làm answer quality giảm nếu model bị phân tán bởi nhiều đoạn nhiễu.

## 16. Ví dụ so sánh ba cấu hình

Giả sử benchmark có 500 câu hỏi đại diện. Các số liệu sau chỉ minh họa cách ra quyết định:

| Metric | A — Fast | B — Balanced | C — High quality |
|---|---:|---:|---:|
| Quality score | 0.78 | 0.86 | 0.90 |
| Correctness | 0.82 | 0.90 | 0.92 |
| Faithfulness | 0.80 | 0.89 | 0.93 |
| Citation accuracy | 0.84 | 0.93 | 0.95 |
| p50 E2E | 320 ms | 510 ms | 840 ms |
| p95 E2E | 650 ms | 980 ms | 1,750 ms |
| TTFT | 180 ms | 260 ms | 520 ms |
| Cost/successful answer | 1.00 | 1.12 | 1.70 |
| Error rate | 0.4% | 0.5% | 1.0% |

Giả sử yêu cầu production là:

- Quality score tối thiểu 0.84.
- Correctness tối thiểu 0.88.
- Citation accuracy tối thiểu 0.90.
- p95 E2E không quá 1.2 giây.
- Cost/successful answer không quá 1.3 đơn vị.
- Không có vi phạm authorization.

A không đạt quality gates. C đạt quality cao hơn nhưng vi phạm latency và cost budget. B đạt các ngưỡng trong ví dụ nên là lựa chọn triển khai hợp lý.

Nếu use case là trợ lý nghiên cứu chuyên sâu với SLA 3 giây và ngân sách cao hơn, C có thể trở thành lựa chọn phù hợp. Quyết định phụ thuộc constraints của nghiệp vụ, không phụ thuộc cấu hình nào có score lớn nhất.

## 17. Dùng ablation để biết thành phần nào tạo ra lợi ích

Khi cấu hình B tốt hơn A, cần biết lợi ích đến từ hybrid retrieval, reranking hay model generation. Thiết kế ablation:

| Thử nghiệm | Retrieval | Reranking | ChatModel |
|---|---|---|---|
| Baseline | Vector | Tắt | Nhỏ |
| T1 | Hybrid | Tắt | Nhỏ |
| T2 | Vector | Bật | Nhỏ |
| T3 | Hybrid | Bật | Nhỏ |
| T4 | Hybrid | Bật | Trung bình |

So sánh baseline với T1 để đánh giá hybrid; baseline với T2 để đánh giá reranking; T1 với T3 để đánh giá reranking trên hybrid candidate; T3 với T4 để đánh giá model generation.

Giữ cùng query set, corpus snapshot, context budget và policy. Nếu thay đổi một thành phần kéo theo thay đổi khác, ghi rõ dependency và không kết luận tác động riêng.

Ablation giúp tìm cấu hình có hiệu quả chi phí tốt. Có thể hybrid retrieval đã tăng recall đủ lớn khiến reranking không còn tạo uplift tương xứng; hoặc model lớn hơn không cải thiện answer quality vì context vẫn thiếu.

## 18. Tính ngân sách theo lưu lượng production

Sau khi có cost/query, cần dự báo theo lưu lượng và phân bố request.

\[
MonthlyCost \approx
\sum_{i=1}^{n}
Requests_i \times CostPerRequest_i
+ FixedInfrastructureCost
\]

Trong đó i là nhóm workload hoặc tenant. Dùng phân bố theo giờ/ngày và tính cả peak capacity nếu phải duy trì hạ tầng dự phòng.

Nên dự báo ít nhất:

- Kịch bản lưu lượng hiện tại.
- Kịch bản tăng trưởng.
- Kịch bản peak.
- Tỷ lệ cache hit thấp hơn dự kiến.
- Token output dài hơn.
- Retry hoặc provider price thay đổi.
- Thêm tenant hoặc corpus lớn hơn.

Với multi-tenant, cần theo dõi cost theo tenant để phát hiện một tenant có workload bất thường. Không dùng dữ liệu chi phí để thay đổi quyền truy cập hoặc giảm chất lượng dưới mức cam kết mà không có chính sách rõ ràng.

## 19. Quy trình ra quyết định và rollout

Một quy trình có thể lặp lại:

1. Xác định use case, SLA, ngân sách và hard quality gates.
2. Version hóa corpus, dataset, prompt và cấu hình.
3. Chạy offline benchmark theo cặp query.
4. Chấm retrieval, context và answer quality riêng.
5. Đo p50/p95/p99, TTFT, throughput và cost.
6. Loại cấu hình vi phạm hard gates.
7. Loại cấu hình bị Pareto-dominated.
8. Phân tích kết quả theo query category và tenant.
9. Chạy shadow traffic hoặc canary trên một tỷ lệ request.
10. Theo dõi metric production và rollback nếu vượt ngưỡng.

### Offline benchmark

Offline benchmark giúp kiểm soát điều kiện và phân tích sâu. Nó không phản ánh đầy đủ provider outage, queueing, cache behavior hoặc hành vi người dùng thật.

### Shadow traffic

Shadow traffic gửi bản sao request đến cấu hình mới để đo mà không dùng kết quả đó làm câu trả lời cho người dùng. Cần bảo đảm dữ liệu được phép gửi đến cấu hình thử nghiệm và không tạo side effect từ tool.

### Canary/A-B test

Canary hoặc A/B test so sánh cấu hình trên traffic thật. Phân nhóm cần tránh để cùng một người dùng hoặc conversation liên tục chuyển qua cấu hình khác nhau nếu điều đó làm kết quả không nhất quán. Ghi model/config version cho từng request.

### Rollback

Đặt điều kiện rollback trước khi rollout, ví dụ:

- p95 vượt SLA trong một khoảng thời gian.
- Correctness hoặc citation quality giảm dưới ngưỡng.
- Error rate hoặc timeout tăng.
- Cost/request vượt ngân sách.
- Có bất kỳ vi phạm authorization nghiêm trọng nào.

Không chờ đến cuối kỳ mới xử lý lỗi bảo mật hoặc dữ liệu trái quyền.

## 20. Theo dõi production sau khi chọn cấu hình

Chất lượng có thể thay đổi khi corpus, traffic, model hoặc hành vi người dùng thay đổi. Cần giám sát liên tục:

| Nhóm | Metric production |
|---|---|
| Quality proxy | Citation validation rate, abstention rate, feedback |
| Retrieval | Candidate count, empty retrieval, filter rejection |
| Context | Token count, truncation rate, context size |
| Latency | p50/p95/p99 E2E, TTFT, stage duration |
| Cost | Token/query, cost/query, cost/tenant |
| Reliability | Error, timeout, retry, fallback |
| Security | Unauthorized retrieval/citation phải bằng 0 |
| Drift | Query category, language, document version distribution |

Metric proxy không thay thế benchmark chất lượng đầy đủ. Ví dụ citation validation rate cao chỉ chứng minh ID nguồn hợp lệ, chưa chứng minh nguồn hỗ trợ claim. Hãy chạy benchmark hồi quy định kỳ và lấy mẫu human review.

## 21. Bài thực hành: chọn cấu hình RAG theo SLA và ngân sách

Dùng corpus chính sách hoàn tiền, giao hàng và bảo hành. Chuẩn bị tối thiểu 200 câu hỏi có gold evidence, expected answer, query category và tenant scope.

Tạo ba cấu hình:

- A: vector retrieval top 10, không rerank, ChatModel nhỏ.
- B: hybrid retrieval top 30, rerank top 5, ChatModel trung bình.
- C: hybrid retrieval top 50, rerank top 8, ChatModel lớn.

Thực hiện:

1. Cố định corpus snapshot, query set, filter và generation policy.
2. Chạy từng query qua cả ba cấu hình và lưu retrieval/context/answer snapshots.
3. Chấm correctness, completeness, faithfulness, citation và abstention theo rubric.
4. Tính quality score có trọng số và kiểm tra từng hard gate.
5. Đo Recall@k, context recall và nDCG để giải thích khác biệt.
6. Đo p50/p95/p99 E2E, TTFT và stage latency dưới cùng concurrency.
7. Ghi token input/output, query embedding, rerank usage, retry và cost/query.
8. Tính cost/successful answer cho từng cấu hình.
9. Phân tích theo FAQ, exact identifier, multi-hop, conversational và unanswerable.
10. Vẽ hoặc lập bảng Pareto frontier giữa quality, p95 và cost.
11. Loại cấu hình vi phạm SLA, budget hoặc quality/security gates.
12. Chọn cấu hình đáp ứng constraints và giải thích đánh đổi.
13. Chạy canary trên workload thử nghiệm và xác định điều kiện rollback.

Bài thực hành đạt khi người học có thể giải thích tại sao cấu hình được chọn đáp ứng SLA, chất lượng và ngân sách; chỉ ra nhóm truy vấn được cải thiện hoặc suy giảm; và đưa ra số liệu đủ để người khác tái hiện quyết định.

## 22. Checklist trước khi chọn cấu hình production

- [ ] Đã định nghĩa use case và đơn vị công việc cần tối ưu.
- [ ] Đã version hóa corpus, dataset, prompt và toàn bộ cấu hình.
- [ ] Quality rubric có correctness, completeness, faithfulness và citation.
- [ ] Có hard gates cho bảo mật, citation và chất lượng tối thiểu.
- [ ] Có câu hỏi answerable, unanswerable và nhiều nhóm truy vấn.
- [ ] Các cấu hình được chạy trên cùng query set và corpus snapshot.
- [ ] Đã đo p50/p95/p99 end-to-end.
- [ ] Đã đo TTFT nếu dùng streaming.
- [ ] Đã đo latency theo stage và queue time.
- [ ] Cost bao gồm embedding, retrieval, reranking, generation, tool và retry.
- [ ] Đã tính cost/successful answer hoặc cost/resolved task.
- [ ] Đã kiểm tra cache cold/warm và concurrency đại diện.
- [ ] Đã phân tích Pareto frontier và loại cấu hình bị dominated.
- [ ] Không dùng weighted score để bù cho hard-gate failure.
- [ ] Đã chạy ablation khi cần xác định thành phần tạo uplift.
- [ ] Đã phân tích macro và traffic-weighted quality.
- [ ] Có human review để kiểm tra evaluator tự động.
- [ ] Đã dự báo ngân sách theo traffic và peak.
- [ ] Có shadow/canary và điều kiện rollback.
- [ ] Có dashboard theo dõi quality proxy, latency, cost và security.

Một cấu hình RAG tốt là cấu hình đáp ứng đúng nhu cầu người dùng với độ trễ và chi phí phù hợp. Trong SPRING_AI_RAG, hãy đo chất lượng câu trả lời bằng rubric có bằng chứng, đo latency end-to-end ở percentile và tính đầy đủ chi phí trên mỗi tác vụ thành công. Dùng hard constraints để loại lựa chọn không đạt, Pareto frontier để rút gọn phương án và benchmark production để xác nhận quyết định trước khi mở rộng rollout.

## 23. Tài liệu tham khảo

- Spring AI Reference — Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- Spring AI Reference — ChatClient: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI Reference — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Ragas Documentation — Metrics: https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/
- OpenTelemetry Documentation — Metrics: https://opentelemetry.io/docs/concepts/signals/metrics/
- OpenTelemetry Documentation — Traces: https://opentelemetry.io/docs/concepts/signals/traces/

