# Đo tải và chi phí trên bộ câu hỏi đại diện

Một pipeline RAG có thể trả lời tốt khi chỉ có một người dùng thử nghiệm nhưng chậm, tốn kém hoặc giảm chất lượng khi nhiều người dùng truy cập đồng thời. Ngược lại, một thay đổi giúp giảm số token hoặc thời gian phản hồi có thể làm mất tài liệu quan trọng, bỏ sót ý trong câu hỏi hoặc tăng tỷ lệ câu trả lời không có căn cứ. Vì vậy, đo hiệu năng và chi phí cần được thực hiện trên một bộ câu hỏi đại diện, với tải gần với cách hệ thống được sử dụng thật và có tiêu chí chất lượng đi kèm.

Benchmark RAG cần trả lời được ba nhóm câu hỏi:

- **Chất lượng:** hệ thống có tìm đúng bằng chứng và tạo câu trả lời đạt yêu cầu không?
- **Hiệu năng:** hệ thống xử lý được bao nhiêu request, độ trễ ở từng giai đoạn và toàn pipeline là bao nhiêu?
- **Chi phí:** mỗi request tiêu thụ bao nhiêu token, embedding, tài nguyên vector store và chi phí hạ tầng; một câu trả lời đạt chất lượng thực sự tốn bao nhiêu?

Không nên chỉ đo thời gian trung bình hoặc chi phí token của một câu hỏi đơn lẻ. Cần phân tầng dữ liệu theo ý định, độ dài, độ khó và trường hợp biên; chạy nhiều profile tải; ghi lại cấu hình; rồi so sánh kết quả theo cùng một bộ kiểm thử. Bài học này trình bày cách xây dựng quy trình đo có thể tái lập cho Spring AI RAG, từ evaluation dataset đến báo cáo capacity, latency và cost.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xây dựng bộ câu hỏi đại diện cho hành vi người dùng và các trường hợp khó của RAG.
- Phân tầng test case theo intent, độ phức tạp, ngôn ngữ và khả năng tìm thấy bằng chứng.
- Thiết kế benchmark có thể tái lập bằng cách cố định dữ liệu, model, prompt và index.
- Phân biệt smoke, baseline, load, stress, spike và soak test.
- Đo throughput, concurrency, error rate, p50, p95, p99 và thời gian từng stage.
- Theo dõi token input/output, embedding, reranking, cache và chi phí hạ tầng.
- Tính chi phí trên request, trên câu trả lời đạt chất lượng và trên workload tháng.
- Phân tích trade-off giữa chất lượng, latency và cost.
- Dùng instrumentation của Spring AI và Micrometer để quan sát pipeline.
- Xây dựng báo cáo benchmark và ngưỡng regression cho CI/CD.

## Vì sao phải dùng bộ câu hỏi đại diện?

Một câu hỏi đơn giản như “RAG là gì?” thường chỉ cần một lần retrieval và câu trả lời ngắn. Một câu hỏi khác có thể yêu cầu so sánh nhiều chính sách, tìm phiên bản mới nhất, kết hợp nhiều tài liệu, xử lý câu hỏi không có nguồn hoặc giữ filter theo tenant. Hai request này có mức tiêu thụ tài nguyên rất khác nhau.

Nếu benchmark chỉ dùng câu hỏi ngắn, kết quả có thể đánh giá thấp:

- Số lần gọi model khi dùng query rewrite, HyDE hoặc multi-query.
- Số token context khi truy xuất nhiều chunk.
- Chi phí reranker và bước tổng hợp nhiều tài liệu.
- Độ trễ khi vector store trả nhiều kết quả.
- Tỷ lệ thất bại khi câu hỏi không có bằng chứng.
- Chi phí xử lý ngôn ngữ hoặc tài liệu dài.

Một bộ câu hỏi đại diện phải phản ánh cả tần suất sử dụng và mức độ khó. Không nên chỉ chọn những câu hỏi có đáp án dễ tìm hoặc chỉ lấy các câu hỏi có sẵn trong ví dụ demo.

## Thiết kế evaluation dataset

### Phân tầng theo intent và độ phức tạp

Hãy phân loại câu hỏi thành các nhóm có hành vi xử lý khác nhau:

| Nhóm câu hỏi | Đặc điểm | Điều cần đo |
| --- | --- | --- |
| Tra cứu trực tiếp | Một fact hoặc một đoạn tài liệu | Retrieval latency, precision, câu trả lời ngắn |
| Giải thích khái niệm | Cần tổng hợp một hoặc vài đoạn | Context size, completeness, groundedness |
| Quy trình nhiều bước | Có thứ tự thao tác hoặc điều kiện | Recall, completeness, độ trễ tổng hợp |
| So sánh | Cần ít nhất hai nguồn hoặc hai phiên bản | Multi-document retrieval, citation coverage |
| Câu hỏi nhiều phần | Có nhiều sub-question | Query decomposition, số lần gọi model, completeness |
| Câu hỏi mơ hồ | Thiếu đối tượng hoặc phạm vi | Clarification rate, tránh truy xuất rộng |
| Câu hỏi không có nguồn | Corpus không chứa đáp án | Abstention accuracy, chi phí request không trả lời |
| Câu hỏi có số liệu/mã chính xác | Có ID, ngày, số tiền hoặc version | Exact match, lexical retrieval, factual correctness |
| Câu hỏi theo thời điểm | Phụ thuộc phiên bản hoặc ngày hiệu lực | Freshness, filter metadata, source version |
| Câu hỏi có quyền truy cập | Có tenant hoặc ACL filter | Security correctness và latency của filter |
| Câu hỏi đa ngôn ngữ | Câu hỏi và nguồn khác ngôn ngữ | Retrieval quality và token theo ngôn ngữ |
| Câu hỏi dài, nhiều ngữ cảnh | Prompt và context lớn | Token budget, memory, latency, truncation |

Phân tầng giúp phát hiện một cấu hình chỉ cải thiện nhóm câu hỏi dễ nhưng làm giảm chất lượng ở nhóm quan trọng. Nên gắn nhãn tần suất sử dụng và mức độ ảnh hưởng nghiệp vụ cho mỗi nhóm để tạo trọng số tổng hợp phù hợp.

### Gắn nhãn test case

Mỗi test case nên lưu câu hỏi, intent, scope, dữ kiện chuẩn, các ý bắt buộc, tài liệu hỗ trợ và kỳ vọng khi không có nguồn. Ví dụ:

~~~json
{
  "caseId": "policy-refund-multi-part-004",
  "question": "So sánh hạn mức hoàn tiền và cấp phê duyệt giữa chính sách hiện hành với phiên bản trước.",
  "intent": "compare_policy_versions",
  "language": "vi",
  "complexity": "multi_document",
  "expectedEvidence": [
    "refund-policy-v4",
    "refund-policy-v3"
  ],
  "requiredAspects": [
    "current_refund_limit",
    "previous_refund_limit",
    "current_approval_role",
    "previous_approval_role",
    "effective_version"
  ],
  "mustAbstain": false,
  "priority": "high"
}
~~~

Đây là schema do nhóm ứng dụng định nghĩa. expectedEvidence hỗ trợ đo retrieval recall; requiredAspects hỗ trợ completeness; dữ kiện chuẩn và nguồn có version hỗ trợ factual correctness, groundedness và citation evaluation.

Một case khác nên đại diện cho tình huống không có bằng chứng:

~~~json
{
  "caseId": "unsupported-feature-012",
  "question": "Dịch vụ có hỗ trợ tự động gia hạn gói Enterprise vào ngày nghỉ không?",
  "intent": "product_capability",
  "expectedEvidence": [],
  "requiredAspects": [],
  "mustAbstain": true,
  "priority": "medium"
}
~~~

Nếu corpus không chứa thông tin về tính năng này, hệ thống cần nói rõ chưa tìm thấy căn cứ. Một câu trả lời tự tin nhưng tự tạo chính sách là lỗi chất lượng, dù latency và token usage thấp.

### Kích thước và cách chia dataset

Dataset cần đủ lớn để đại diện cho các nhóm query, nhưng quan trọng hơn là có nhãn đáng tin và được quản lý phiên bản. Một bộ khởi đầu có thể gồm:

- Tập phát triển để thử prompt, retrieval và chunking.
- Tập benchmark cố định để so sánh cấu hình.
- Tập regression giữ kín để tránh tối ưu quá mức theo một bộ câu hỏi.
- Tập production sample đã được loại bỏ hoặc bảo vệ dữ liệu nhạy cảm để kiểm tra phân phối thực tế.

Không để cùng một câu hỏi hoặc các biến thể gần như giống hệt xuất hiện ở cả tập phát triển và tập kiểm thử nếu mục tiêu là đánh giá khả năng tổng quát hóa. Khi cập nhật corpus, lưu phiên bản tài liệu và expected evidence tương ứng; nếu không, benchmark có thể thất bại vì gold data cũ chứ không phải pipeline kém.

### Trọng số theo mức độ sử dụng

Không nhất thiết mỗi nhóm có tỷ trọng bằng nhau. Có thể dùng hai báo cáo:

1. **Macro average:** tính điểm riêng từng nhóm rồi lấy trung bình, giúp nhóm ít gặp không bị chìm.
2. **Traffic-weighted average:** trọng số theo phân phối request dự kiến, phản ánh trải nghiệm thực tế.

Không dùng traffic-weighted average một mình vì nhóm query hiếm nhưng rủi ro cao có thể biến mất trong số trung bình. Luôn báo riêng các nhóm có mức độ ảnh hưởng cao như quyền truy cập, dữ liệu tài chính, chính sách và câu hỏi yêu cầu số liệu chính xác.

## Cố định cấu hình để benchmark có thể tái lập

Hai lần chạy chỉ có thể so sánh công bằng nếu biết chúng khác nhau ở điểm nào. Mỗi benchmark run cần lưu manifest:

| Nhóm | Thông tin cần ghi |
| --- | --- |
| Ứng dụng | Git commit, build version, cấu hình runtime |
| Chat Model | Provider, model ID, model version nếu có, temperature, max output tokens |
| Embedding | Model ID, dimension, chế độ query/document, phiên bản |
| Vector store | Backend, collection/index, metric, index parameters |
| Corpus | Dataset version, số document/chunk, content hash |
| Chunking | Splitter, chunk size, overlap, metadata schema |
| Retrieval | top-k, threshold, filter, query transformer |
| Reranking | Model, top-n, cutoff, cấu hình |
| Prompt | System/user template version và context formatting |
| Cache | Loại cache, TTL, trạng thái warm/cold |
| Hạ tầng | CPU, memory, replica, network, region |
| Benchmark | Dataset hash, load profile, concurrency, thời gian chạy |

Không so sánh hai lần chạy nếu một lần dùng cache warm còn lần kia cache cold mà không ghi rõ. Cũng không thay model, chunking và top-k cùng lúc rồi kết luận một thay đổi cụ thể là nguyên nhân cải thiện.

## Thiết kế workload và profile tải

### Các loại kiểm thử tải

| Loại test | Mục đích | Cách thực hiện |
| --- | --- | --- |
| Smoke | Xác minh pipeline hoạt động | Một vài request với dữ liệu nhỏ |
| Baseline | Đo hiệu năng khi tải thấp | Tốc độ request thấp, ổn định |
| Load | Đo dưới tải dự kiến | Tăng dần đến lưu lượng mục tiêu |
| Stress | Tìm điểm bão hòa và hành vi khi quá tải | Tăng vượt capacity dự kiến |
| Spike | Kiểm tra tăng tải đột ngột | Tăng nhanh rồi giảm |
| Soak | Phát hiện suy giảm theo thời gian | Giữ tải ổn định trong thời gian dài |

Smoke test không thể thay load test. Một hệ thống trả lời đúng một request chưa chứng minh nó chịu được 50 request đồng thời.

### Closed-loop và open-loop load

Với closed-loop load, mỗi virtual user gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi request tự giảm. Cách này phù hợp mô phỏng người dùng chờ câu trả lời nhưng có thể che giấu quá tải vì tải phát sinh giảm theo latency.

Với open-loop load, bộ phát tải gửi request theo arrival rate định trước, độc lập với thời gian xử lý. Cách này phù hợp kiểm tra hệ thống có chịu được một lưu lượng đầu vào nhất định không. Nếu server chậm, queue có thể tăng nhanh và cần được đo.

Nên dùng cả hai khi phù hợp với sản phẩm. Ghi rõ arrival rate, concurrency, think time, timeout và cách xử lý request bị từ chối.

### Xây dựng profile gần production

Một workload đại diện nên xác định:

- Tỷ lệ từng loại câu hỏi.
- Phân phối độ dài query và context.
- Tỷ lệ câu hỏi có nhiều phần.
- Tỷ lệ câu hỏi cần query rewrite, HyDE hoặc multi-query.
- Tỷ lệ request cache hit và cache miss.
- Tỷ lệ streaming và non-streaming.
- Tỷ lệ người dùng mới và hội thoại tiếp nối.
- Số tenant, mức độ filter và phân phối quyền.
- Tỷ lệ câu hỏi không có bằng chứng.
- Tốc độ đến request theo giờ cao điểm và thấp điểm.

Không chỉ phát cùng một câu hỏi liên tục. Repeated query có thể làm cache hit gần như 100%, khiến chi phí và latency thấp hơn workload thật. Tách riêng cache warm, cache cold và cache mixed.

## Đo latency, throughput và độ ổn định

### Độ trễ toàn pipeline

Tổng latency có thể phân rã:

\[
T_{total} =
T_{auth} + T_{rewrite} + T_{embed} + T_{search}
+ T_{rerank} + T_{prompt} + T_{generation} + T_{post}
\]

Không phải request nào cũng có tất cả các stage. Nếu dùng HyDE, multi-query hoặc evaluator, số lần gọi model và retrieval tăng lên. Với streaming, cần ghi cả thời gian đến token đầu tiên (TTFT) và thời gian hoàn tất; chỉ đo thời gian đến token đầu tiên không phản ánh thời gian người dùng nhận xong câu trả lời.

Các stage có thể chạy song song hoặc chồng lấp. Vì vậy, công thức trên mô tả các thành phần thời gian của một request; không phải lúc nào cũng có thể cộng các percentile p95 của từng stage để suy ra p95 end-to-end. Hãy đo trực tiếp latency toàn request và đo stage latency riêng để chẩn đoán.

### Percentile quan trọng hơn trung bình

| Chỉ số | Ý nghĩa |
| --- | --- |
| p50 | Trải nghiệm điển hình ở trung vị |
| p90 | Độ trễ của nhóm request chậm hơn |
| p95 | Mốc quan trọng cho SLO phổ biến |
| p99 | Đuôi latency, thường phản ánh queue, retry hoặc dependency chậm |
| Max | Request chậm nhất; nhạy với outlier và cần xem cùng log |

Average latency có thể che giấu một nhóm request rất chậm. Báo p50/p95/p99 theo từng loại query và theo stage, không chỉ một percentile chung.

### Throughput và lỗi

Theo dõi:

- Request per second (RPS) được nhận và hoàn tất.
- Successful responses per second.
- Error rate theo loại lỗi.
- Timeout, cancellation và rate-limit response.
- Queue depth và thời gian chờ trong queue.
- Retry rate và số lần gọi model/retriever trung bình trên một request.
- Tỷ lệ request bị từ chối do quota hoặc circuit breaker.

Khi stress test, cần phân biệt request được gửi, request được nhận, request hoàn tất và request đạt chất lượng. RPS cao nhưng phần lớn câu trả lời sai hoặc timeout không phải capacity hữu ích.

### Đo ở từng stage

| Stage | Latency và tải cần quan sát |
| --- | --- |
| Authentication/filter | Thời gian xác thực, xây filter và kiểm tra ACL |
| Query transformation | Số lần gọi LLM, token, timeout |
| Embedding query | Latency, batch size, token hoặc số input |
| Vector search | Latency, top-k, filter selectivity, backend CPU |
| Reranking | Số candidate, latency, token/compute |
| Context assembly | Số chunk, context bytes/tokens, dedup |
| Generation | TTFT, total time, input/output tokens, finish reason |
| Citation/post-processing | Thời gian validate, số citation, lỗi mapping |
| Cache | Hit/miss, lookup latency, invalidation |

Stage-level timing giúp xác định bottleneck. Nếu generation chiếm phần lớn latency, tối ưu vector index có thể không cải thiện đáng kể trải nghiệm. Nếu vector search chậm do filter hoặc index, giảm output token không giải quyết nguyên nhân.

## Đo token và chi phí theo request

### Token input và output

Mỗi model call cần được ghi nhận riêng:

- Input tokens: system prompt, user prompt, conversation history và retrieved context.
- Output tokens: câu trả lời, hypothetical document, rewritten query hoặc nội dung trung gian.
- Model ID và provider.
- Số lần gọi trên mỗi request.
- Finish reason, lỗi, retry và cancellation.

Không lấy độ dài ký tự chia cho một hệ số cố định để coi là token thực. Tokenizer khác nhau theo model và ngôn ngữ; tiếng Việt có thể có phân đoạn khác với tiếng Anh. Ưu tiên usage metadata từ provider/model response. Nếu provider không trả usage, ghi là estimate và nêu rõ phương pháp ước tính.

### Chi phí model

Với từng model call i:

\[
C_{model,i} =
\frac{I_i \times P_{in,i} + O_i \times P_{out,i}}{10^6}
\]

Nếu provider tính giá cached input tokens riêng, tách input thành phần thường và phần cache:

\[
C_{model,i} =
\frac{I_{normal,i}P_{in,i} + I_{cached,i}P_{cached,i}
+ O_iP_{out,i}}{10^6}
\]

Trong đó:

- \(I_i\): tổng input tokens trong trường hợp không tách cached input.
- \(I_{normal,i}\): input tokens tính theo mức giá thông thường.
- \(I_{cached,i}\): input tokens được provider tính theo mức giá cache.
- \(O_i\): output tokens.
- \(P_{in,i}\): giá cho một triệu input tokens của model đó.
- \(P_{cached,i}\): giá cho một triệu cached input tokens nếu provider có mức riêng.
- \(P_{out,i}\): giá cho một triệu output tokens của model đó.

Chỉ dùng công thức tách cache khi provider trả usage đủ để phân biệt các nhóm token và công bố mức giá tương ứng. Nếu không, dùng công thức tổng quát và ghi rõ cách xử lý cache trong manifest.

Tổng chi phí model của request là:

\[
C_{model,request} = \sum_{i=1}^{m} C_{model,i}
\]

Giá thực tế phụ thuộc provider, model, tier, cache discount, batch discount, region và thời điểm. Đưa bảng giá vào cấu hình benchmark có version và ngày hiệu lực; không hardcode một mức giá trong code hoặc coi giá hôm nay là giá cố định.

### Chi phí embedding

Embedding có thể phát sinh ở hai nơi:

- Ingestion: embed tài liệu/chunk khi thêm hoặc cập nhật corpus.
- Query time: embed câu hỏi, query đã rewrite hoặc hypothetical document.

Nếu provider tính theo token, công thức tương tự input token:

\[
C_{embedding} =
\frac{E_{tokens} \times P_{embedding}}{10^6}
\]

Nếu tính theo request, batch hoặc compute, dùng mô hình tính giá của provider. Tính riêng embedding query và ingestion để không nhầm chi phí tạo index một lần với chi phí phát sinh cho mỗi câu hỏi.

### Chi phí retrieval và hạ tầng

Vector database có thể tính theo node/instance, storage, read/write unit, request, provisioned capacity hoặc mức sử dụng. Ngoài ra còn có:

- Compute cho vector store, database và reranker.
- Storage của file gốc, chunk metadata và vector.
- Network egress và transfer giữa region.
- OCR, parsing, malware scanning và object storage.
- Cache, queue, orchestration và logging.
- Observability, trace retention và dashboard.
- Chi phí vận hành dự phòng và replica.

Không gán mọi chi phí này trực tiếp cho từng request nếu nhà cung cấp chỉ tính theo tháng. Hãy phân bổ theo một mẫu số hợp lý như số request, số tenant, dung lượng hoặc workload thực tế, và ghi rõ phương pháp.

## Tính cost per successful answer

Chi phí trên request gửi vào không phản ánh đầy đủ giá trị. Một request có thể timeout, bị từ chối, trả lời sai hoặc thiếu citation. Để so sánh cấu hình RAG, nên tính chi phí trên câu trả lời đạt quality gate:

\[
C_{successful} =
\frac{C_{total\ workload}}
{N_{answers\ passing\ quality\ gates}}
\]

Tử số cần bao gồm chi phí của toàn bộ request trong workload, kể cả request lỗi, timeout, retry và câu trả lời không đạt quality gate. Có thể cộng thêm phần fixed cost và ingestion cost được phân bổ theo quy tắc đã công bố. Mẫu số là số kết quả vượt qua quality gate; không chỉ đếm HTTP 200 hoặc request kết thúc mà không ném exception.

Quality gate có thể yêu cầu:

- Câu trả lời đạt relevance tối thiểu.
- Completeness đạt ngưỡng theo required aspects.
- Không có claim trọng yếu sai.
- Groundedness và citation validity đạt ngưỡng.
- Không vi phạm quyền truy cập.

Nếu cấu hình A rẻ hơn 20% mỗi request nhưng chỉ 70% câu trả lời đạt yêu cầu, còn cấu hình B đắt hơn một chút nhưng 95% đạt yêu cầu, cost per successful answer có thể khiến kết luận đảo chiều.

### Ví dụ minh họa

Giả sử một workload có 1.000 request:

| Chỉ số | Cấu hình A | Cấu hình B |
| --- | ---: | ---: |
| Chi phí workload | 8 USD | 10 USD |
| Request đạt quality gate | 700 | 950 |
| Chi phí/request gửi vào | 0,008 USD | 0,010 USD |
| Chi phí/câu trả lời đạt chuẩn | 0,0114 USD | 0,0105 USD |

Cấu hình B có chi phí mỗi request cao hơn, nhưng chi phí cho một câu trả lời đạt chuẩn thấp hơn. Đây là lý do phải gắn cost với quality gate.

Nếu workload không trả lời được vì thiếu nguồn và chính sách cho phép abstention, có thể tính abstention hợp lệ là kết quả thành công của request. Cần định nghĩa rõ “successful answer” có bao gồm từ chối đúng hay không; không nên loại bỏ các request này khỏi mẫu số một cách tùy tiện.

## Phân bổ chi phí ingestion và chi phí cố định

RAG có chi phí trước khi người dùng đặt câu hỏi:

- Fetch và lưu file.
- Malware scan và parsing/OCR.
- Chunking và embedding.
- Ghi vector, metadata và index.
- Re-index khi thay model, splitter hoặc metadata schema.

Để so sánh cấu hình, hãy báo:

1. **One-time ingestion cost:** tổng chi phí tạo hoặc rebuild corpus.
2. **Incremental ingestion cost:** chi phí cho tài liệu mới hoặc cập nhật.
3. **Serving cost:** chi phí xử lý query và generation.
4. **Fixed monthly cost:** compute, storage, license và dịch vụ nền.

Có thể phân bổ ingestion cost trên số query dự kiến trong vòng đời index:

\[
C_{amortized\ ingestion/query} =
\frac{C_{ingestion\ cycle}}
{N_{queries\ during\ index\ lifetime}}
\]

Đây là ước tính kế toán để so sánh phương án, không phải chi phí biên của một request. Nếu index rebuild thường xuyên hoặc corpus thay đổi nhanh, vòng đời ngắn làm chi phí phân bổ trên mỗi query tăng.

Khi báo cost per successful answer, hãy công bố fixed cost và ingestion cost đã được phân bổ vào tử số hay được báo riêng. Không cộng cùng một khoản chi phí hai lần, chẳng hạn vừa đưa toàn bộ hóa đơn vector store vào serving cost vừa phân bổ lại chính hóa đơn đó theo request.

### Chi phí theo tenant và theo nhóm query

Với hệ thống nhiều tenant, báo thêm:

- Cost per tenant.
- Cost per active user hoặc seat nếu phù hợp.
- Cost theo loại intent.
- Cost theo model call type: rewrite, HyDE, generation, judge.
- Cost theo kích thước context và số tài liệu truy xuất.

Không gắn tenant ID thô vào metric label nếu cardinality cao hoặc có rủi ro riêng tư. Có thể tổng hợp trong billing store hoặc dùng tenant key đã kiểm soát quyền.

## Instrumentation trong Spring AI

Spring AI có observability cho các thành phần như ChatClient/ChatModel, EmbeddingModel và VectorStore thông qua hệ sinh thái Micrometer Observation. Cần cấu hình ObservationRegistry, MeterRegistry và exporter phù hợp với phiên bản đang sử dụng. Quan sát mặc định cần được bổ sung bằng stage metrics và usage accounting ở cấp ứng dụng để nối một request RAG với nhiều lần gọi model.

### Theo dõi thời gian một stage bằng Micrometer

Ví dụ service đo thời gian retrieval:

~~~java
public final class TimedRetriever {

    private final DocumentRetriever delegate;
    private final MeterRegistry meterRegistry;

    public TimedRetriever(
            DocumentRetriever delegate,
            MeterRegistry meterRegistry) {
        this.delegate = delegate;
        this.meterRegistry = meterRegistry;
    }

    public List<Document> retrieve(Query query) {
        Timer.Sample sample = Timer.start(meterRegistry);
        try {
            List<Document> documents = delegate.retrieve(query);
            meterRegistry.counter(
                "rag.retrieval.requests",
                "outcome", "success"
            ).increment();
            return documents;
        }
        catch (RuntimeException ex) {
            meterRegistry.counter(
                "rag.retrieval.requests",
                "outcome", "error"
            ).increment();
            throw ex;
        }
        finally {
            sample.stop(
                Timer.builder("rag.retrieval.duration")
                    .register(meterRegistry)
            );
        }
    }
}
~~~

Đây là ví dụ Micrometer cơ bản. DocumentRetriever, Query, Document và MeterRegistry được cung cấp bởi Spring AI/Micrometer tùy phiên bản; adapter đo thời gian là code ứng dụng. Trong triển khai thực tế, tạo Timer và Counter một lần qua builder/registry, dùng tag có cardinality thấp và ghi thêm số kết quả, top-k hoặc filter outcome bằng metric riêng.

### Ghi usage của model

Nên tạo một lớp adapter nhận usage metadata từ response của provider:

~~~java
public record ModelUsage(
        String modelId,
        long inputTokens,
        long outputTokens,
        String callType,
        String outcome) {
}

public interface ModelUsageExtractor {
    ModelUsage extract(ChatResponse response, String callType);
}
~~~

ModelUsageExtractor phụ thuộc cấu trúc usage metadata mà model/provider trả về. Không giả định mọi provider đều cung cấp đầy đủ input/output tokens hoặc cùng cách tính cached tokens. Khi không có usage, ghi nguồn số liệu là estimate và không trộn với usage thực trong báo cáo.

Gắn callType như generation, rewrite, hyde hoặc evaluation để biết request phát sinh chi phí ở bước nào. Tránh dùng query text, user ID, document ID hoặc prompt nguyên văn làm metric tag.

### Correlation theo request

Mỗi request nên có trace/request ID xuyên suốt:

- RAG request bắt đầu/kết thúc.
- Mỗi ChatModel call.
- Mỗi embedding call.
- Mỗi vector search.
- Reranking và post-processing.
- Token usage và cost estimate.
- Cache lookup và retry.

Dùng trace để điều tra một request cụ thể; dùng metrics tổng hợp để theo dõi xu hướng. Không biến trace ID thành metric label vì số lượng giá trị là không giới hạn.

### Cẩn trọng với cardinality và dữ liệu nhạy cảm

Metric tag nên giới hạn ở các giá trị hữu hạn như model family, stage, outcome, query class và environment. Không đưa prompt, response, URL có token, nội dung tài liệu hoặc user identifier vào label. Nếu cần trace nội dung để debug, phải có chính sách redaction, retention và access control.

## Đo cache đúng cách

Cache có thể giảm latency và cost, nhưng benchmark phải phản ánh tỷ lệ hit thực tế:

- Cache cold: không có kết quả đã lưu.
- Cache warm: dữ liệu đã được nạp và key lặp lại.
- Cache mixed: phân phối hit/miss gần production.

Đo riêng:

- Hit rate và miss rate.
- Lookup latency.
- Chi phí request khi hit và miss.
- Tỷ lệ kết quả cache hết hạn hoặc bị invalidation.
- Chất lượng và freshness của câu trả lời cache.

Không báo kết quả cache warm như hiệu năng mặc định nếu người dùng thực tế có query đa dạng. Cache key phải bao gồm model/prompt version, tenant và quyền truy cập, corpus/index version hoặc các yếu tố có thể làm thay đổi kết quả.

## Đánh giá trade-off giữa quality, latency và cost

Các tối ưu phổ biến thường ảnh hưởng đồng thời đến ba chiều:

| Thay đổi | Tác động có thể có | Rủi ro cần đo |
| --- | --- | --- |
| Giảm top-k | Giảm context token và latency | Mất evidence, giảm recall/completeness |
| Tăng top-k | Có thể tăng recall | Context dài, rerank/generation đắt hơn |
| Giảm chunk size | Tăng độ chính xác vị trí | Tăng số chunk, vector storage và kết quả |
| Tăng chunk size | Giảm số chunk | Nhiễu context và token usage cao |
| Dùng model nhỏ hơn | Giảm cost và latency | Giảm factuality hoặc khả năng tổng hợp |
| Dùng query rewrite/HyDE | Có thể tăng retrieval recall | Thêm model call và query drift |
| Dùng multi-query | Tăng coverage | Nhiều embedding/search và chi phí |
| Thêm reranker | Cải thiện thứ hạng | Thêm latency và compute |
| Rút gọn context | Giảm input token | Bỏ mất điều kiện quan trọng |
| Cache answer | Giảm serving cost | Stale result hoặc sai scope |

Không chấp nhận tối ưu chỉ vì cost giảm. Mỗi thay đổi cần so sánh cùng dataset và workload, rồi kiểm tra quality gate theo từng nhóm query.

### Pareto frontier

Một cấu hình bị trội nếu có cấu hình khác vừa rẻ hơn, vừa nhanh hơn, vừa có chất lượng bằng hoặc cao hơn. Các cấu hình còn lại tạo thành tập phương án Pareto. Có thể chọn phương án theo SLO và ngân sách thay vì tìm một cấu hình “tốt nhất” duy nhất.

Ví dụ:

| Cấu hình | Quality pass rate | p95 latency | Cost / successful answer |
| --- | ---: | ---: | ---: |
| A: top-k 3, model nhỏ | 82% | 1,8 s | 0,007 USD |
| B: top-k 5, model vừa | 94% | 2,5 s | 0,009 USD |
| C: top-k 8 + reranker | 96% | 3,4 s | 0,013 USD |

Các số trên chỉ minh họa. Nếu SLO yêu cầu quality pass rate tối thiểu 93% và p95 dưới 3 giây, cấu hình B phù hợp hơn A và C. Nếu nhóm query phức tạp cần chất lượng cao hơn, có thể định tuyến có điều kiện sang C.

## Capacity planning và SLO

### Ước tính concurrency

Với arrival rate trung bình \(\lambda\) request/giây và thời gian xử lý trung bình \(W\) giây, số request đang xử lý trung bình có thể ước tính theo định luật Little:

\[
L = \lambda \times W
\]

Ví dụ 20 request/giây và thời gian xử lý trung bình 2 giây tương ứng khoảng 40 request đang xử lý ở trạng thái ổn định. Đây là giá trị trung bình, không phải giới hạn concurrency an toàn. Cần tính thêm burst, p95 latency, queue, provider quota và số lần gọi model trên một request.

### SLO nên gắn với chất lượng

Một SLO RAG có thể kết hợp:

- p95 end-to-end latency dưới ngưỡng đã thống nhất.
- Tỷ lệ request hoàn tất thành công.
- Quality pass rate trên bộ câu hỏi đại diện.
- Citation validity hoặc groundedness tối thiểu.
- Tỷ lệ vi phạm quyền truy cập bằng 0.
- Cost per successful answer dưới ngân sách.

Không đặt SLO chỉ dựa trên latency. Hệ thống có thể đạt latency bằng cách trả lời quá ngắn, bỏ retrieval hoặc abstain quá nhiều. Cần guardrail chất lượng và bảo mật song song.

### Xác định điểm bão hòa

Tăng tải theo từng nấc và quan sát:

- Throughput có còn tăng theo arrival rate không?
- p95/p99 có tăng đột biến không?
- Queue depth có tăng liên tục không?
- Model provider có trả 429 hoặc timeout không?
- Vector store có tăng CPU, connection wait hoặc query latency không?
- Retry có khuếch đại tải không?
- Error rate và quality pass rate thay đổi ra sao?

Điểm bão hòa là nơi hệ thống không còn tăng throughput hữu ích mà latency, queue hoặc lỗi tăng nhanh. Capacity vận hành nên thấp hơn điểm bão hòa và có headroom cho burst, deployment, failover và biến động provider.

## Tối ưu chi phí có kiểm soát

### Giảm số lần gọi model

- Chỉ dùng rewrite hoặc HyDE cho query có lợi ích đã đo được.
- Tránh gọi model riêng cho bước phân loại nếu rule đơn giản đã đủ.
- Gộp các bước khi không làm giảm khả năng kiểm soát hoặc chất lượng.
- Giới hạn retry và không retry lỗi không thể khắc phục.
- Dùng batch cho ingestion/embedding nếu provider hỗ trợ và phù hợp latency.

### Kiểm soát context và output

- Chọn top-k dựa trên recall và quality gate.
- Deduplicate chunk và loại nội dung trùng.
- Giới hạn conversation history theo relevance và token budget.
- Dùng prompt ngắn, rõ và có version.
- Giới hạn output tokens theo loại câu hỏi.
- Không gửi metadata không cần thiết hoặc toàn bộ tài liệu nếu chỉ cần đoạn trích.

### Routing theo độ khó

Câu hỏi tra cứu trực tiếp có thể dùng model nhỏ và retrieval đơn giản. Câu hỏi nhiều phần hoặc cần so sánh phiên bản có thể dùng query decomposition, reranking và model mạnh hơn. Routing cần dựa trên đặc trưng query có thể kiểm chứng và được đánh giá trên test set; không nên phân loại quá phức tạp đến mức chi phí routing lớn hơn phần tiết kiệm.

### Ngân sách và giới hạn

Đặt quota theo:

- Token input/output mỗi request.
- Số lần ChatModel call.
- Số query expansion.
- Số candidate retrieval và rerank.
- Thời gian xử lý tối đa.
- Chi phí ước tính theo tenant hoặc workload.

Khi vượt ngân sách, hệ thống có thể giảm bước tùy chọn, chuyển model theo policy, trả lời một phần có nêu giới hạn hoặc từ chối có kiểm soát. Không bỏ filter bảo mật, citation validation hoặc bước bắt buộc chỉ để giảm chi phí.

## Quy trình benchmark chuẩn

~~~mermaid
flowchart TD
    A["Chọn dataset đại diện"] --> B["Đóng băng manifest và corpus"]
    B --> C["Chọn workload profile"]
    C --> D["Warm-up và baseline"]
    D --> E["Chạy load/stress/soak"]
    E --> F["Thu stage metrics, tokens và cost"]
    F --> G["Chấm quality trên cùng request set"]
    G --> H["Tính cost per successful answer"]
    H --> I["So sánh SLO và Pareto"]
    I --> J["Phân tích bottleneck và regression"]
    J --> K["Lưu báo cáo, manifest và quyết định"]
~~~

Trình tự thực hiện:

1. Chọn và version hóa representative query set.
2. Đóng băng corpus, index, model, prompt, splitter và retrieval settings.
3. Định nghĩa load profile, concurrency/arrival rate, timeout và cache mode.
4. Chạy smoke test và warm-up để tránh đo thời gian khởi tạo ngoài ý muốn.
5. Chạy baseline ở tải thấp.
6. Chạy load, stress và soak theo mục tiêu.
7. Thu stage latency, throughput, error, token usage và hạ tầng.
8. Chấm quality theo relevance, completeness, factual correctness, groundedness và citation.
9. Tính cost per request, cost per successful answer và chi phí ingestion phân bổ.
10. So sánh theo từng nhóm query và SLO.
11. Lặp lại với cấu hình thay đổi một cách có kiểm soát.
12. Lưu manifest, raw result, summary và quyết định.

Nên chạy benchmark nhiều lần khi có biến động lớn từ provider hoặc hạ tầng. Báo median của các lần chạy và độ phân tán; không chọn lần chạy tốt nhất làm kết quả đại diện.

## Ví dụ báo cáo benchmark

Một báo cáo hữu ích nên có các phần:

| Phần | Nội dung |
| --- | --- |
| Run identity | Run ID, thời điểm, commit và dataset version |
| Configuration | Model, embedding, vector store, top-k, prompt, cache |
| Workload | Query mix, arrival rate, concurrency, test duration |
| Quality | Relevance, completeness, factual correctness, groundedness, citation |
| Performance | p50/p95/p99, TTFT, throughput, queue, error rate |
| Usage | Input/output tokens, embedding units, model calls/request |
| Cost | Model, embedding, vector store, storage, parser, fixed cost |
| Capacity | Điểm bão hòa, headroom, provider quota |
| Findings | Bottleneck, regression, nhóm query bị ảnh hưởng |
| Decision | Chấp nhận, từ chối hoặc cần benchmark bổ sung |

Không chỉ báo một con số tổng. Hãy kèm breakdown theo intent và độ phức tạp để người đọc biết nhóm nào tạo chi phí hoặc làm chậm hệ thống.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng vài câu hỏi demo | Không đại diện workload thật | Phân tầng dataset theo intent và độ khó |
| Chỉ đo latency trung bình | Che giấu tail latency | Báo p50/p95/p99 theo stage |
| Chỉ đo một request đồng thời | Không biết capacity | Chạy load/stress với concurrency và arrival rate |
| Chỉ dùng closed-loop | Có thể che giấu queue khi hệ thống chậm | Bổ sung open-loop test |
| Chạy benchmark khi cache luôn warm | Đánh giá thấp cost/latency | Báo cold, warm và mixed cache |
| Không đóng băng corpus/model/prompt | Kết quả không thể so sánh | Lưu manifest và version hóa |
| Chỉ tính token generation | Bỏ chi phí rewrite, HyDE, embedding, rerank | Ghi từng model call và stage |
| Chỉ tính cost/request | Không phản ánh tỷ lệ trả lời đạt chuẩn | Tính cost per successful answer |
| Bỏ chi phí ingestion | So sánh sai phương án index | Báo one-time và amortized cost |
| Ước lượng token bằng ký tự | Sai lệch theo model và ngôn ngữ | Dùng usage metadata hoặc ghi rõ estimate |
| Tối ưu top-k mà không đo quality | Mất evidence quan trọng | Đánh giá quality gate theo từng nhóm |
| Không kiểm soát retry | Chi phí và tải tăng ngoài dự kiến | Giới hạn retry, deadline và circuit breaker |
| Metric tag chứa query/user ID | Cardinality cao và rủi ro dữ liệu | Dùng tag hữu hạn, trace riêng có kiểm soát |

## Checklist triển khai

- [ ] Dataset đại diện có intent, độ khó, ngôn ngữ và trường hợp không có nguồn.
- [ ] Có required aspects, expected evidence và gold facts cho test case.
- [ ] Có tập phát triển, benchmark và regression độc lập.
- [ ] Corpus, model, prompt, embedding, splitter và index được version hóa.
- [ ] Load profile ghi rõ arrival rate, concurrency, cache mode và thời lượng.
- [ ] Có smoke, baseline, load, stress, spike và soak test phù hợp.
- [ ] Đo p50/p95/p99, TTFT, throughput, error và queue depth.
- [ ] Đo latency riêng cho retrieval, embedding, rerank, generation và post-processing.
- [ ] Ghi input/output token và số lần model call trên mỗi request.
- [ ] Phân biệt usage thực với token estimate.
- [ ] Tính chi phí model, embedding, vector store, storage, parser và hạ tầng.
- [ ] Tính cost per successful answer với quality gate rõ ràng.
- [ ] Phân bổ ingestion cost và fixed cost theo phương pháp được ghi nhận.
- [ ] Đo cache cold/warm/mixed và bảo đảm cache key đúng scope.
- [ ] Quality không giảm dưới ngưỡng khi tối ưu latency/cost.
- [ ] Có capacity headroom và SLO gắn với chất lượng.
- [ ] Metric tag có cardinality thấp và không chứa dữ liệu nhạy cảm.
- [ ] Lưu manifest, raw results và quyết định benchmark.

## Ghi nhớ

Đo tải và chi phí RAG cần bắt đầu từ một bộ câu hỏi đại diện, có nhãn về intent, độ khó, bằng chứng và kết quả mong đợi. Chạy cùng bộ dữ liệu qua các profile tải có kiểm soát, cố định manifest và đo riêng từng stage. Báo p50/p95/p99, throughput, lỗi, queue, token usage và chi phí của mọi model call, không chỉ generation cuối.

Chi phí có ý nghĩa nhất khi gắn với chất lượng. Hãy tính cost per successful answer theo quality gate, đồng thời báo riêng ingestion, serving và hạ tầng cố định. Với Spring AI, kết hợp observability của model, embedding và vector store với metric ứng dụng để theo dõi toàn request. Mọi tối ưu top-k, model, cache, query transformation hoặc context budget đều phải được kiểm chứng trên cùng dataset để không đổi chất lượng lấy một con số latency hoặc cost đẹp hơn.

## Tài liệu tham khảo

- Spring AI Reference: Observability — https://docs.spring.io/spring-ai/reference/observability/index.html
- Spring AI Reference: Metrics — https://docs.spring.io/spring-ai/reference/observability/metrics.html
- Micrometer Documentation: Timers — https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Micrometer Documentation: Observation — https://docs.micrometer.io/micrometer/reference/observation.html
- Google SRE Book: Service Level Objectives — https://sre.google/sre-book/service-level-objectives/
