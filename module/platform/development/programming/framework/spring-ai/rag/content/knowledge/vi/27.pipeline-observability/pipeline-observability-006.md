# Đo token, độ trễ từng công đoạn và lỗi nhà cung cấp

Trong ứng dụng **SPRING_AI_RAG**, một request có thể đi qua nhiều dịch vụ trước khi trả lời: xác thực, query rewriting, embedding truy vấn, vector search, keyword search, reranking, context assembly và gọi chat model. Nếu chỉ đo thời gian toàn request hoặc chỉ ghi lỗi cuối cùng, nhóm vận hành khó xác định stage nào chậm, model nào tiêu thụ token, provider nào đang lỗi và chi phí phát sinh ở đâu.

Observability cần nối được ba góc nhìn: **trace** cho biết request đi qua những stage nào và mất bao lâu; **metrics** cho biết xu hướng token, latency, lỗi và chi phí trên toàn hệ thống; **logs/events** cung cấp chi tiết có kiểm soát để điều tra một request cụ thể. Các tín hiệu phải dùng chung correlation ID và tên stage để có thể đối chiếu.

Bài học này hướng dẫn thiết kế đo lường pipeline RAG bằng Spring AI, Micrometer Observation, metrics và tracing. Nội dung tập trung vào token usage theo từng lần gọi model, latency theo stage, provider error taxonomy, retry và circuit breaker, ước lượng chi phí, dashboard, alert và bảo vệ dữ liệu trong telemetry. Mục tiêu là tìm được bottleneck và nguyên nhân lỗi bằng dữ liệu, đồng thời kiểm soát chi phí mà không ghi lộ prompt hoặc tài liệu.

## 1. Observability cần trả lời những câu hỏi nào?

Một hệ thống RAG có thể trả lời chậm vì nhiều lý do: query embedding bị rate limit, vector store chậm, reranker nhận quá nhiều candidate, context assembler phải xử lý nhiều token hoặc chat model có thời gian tạo token đầu tiên cao. Cùng một triệu chứng ở phía người dùng có thể bắt nguồn từ các stage khác nhau.

Observability nên giúp trả lời:

- Request nào chậm và chậm ở stage nào?
- p50, p95 và p99 latency của từng stage đang thay đổi ra sao?
- Bao nhiêu token được gửi và nhận ở mỗi lần gọi model?
- Token đến từ query rewrite, embedding, reranking hay answer generation?
- Chi phí ước tính theo request, model, provider và loại truy vấn là bao nhiêu?
- Provider đang trả lỗi 429, timeout, 5xx, quota hay lỗi cấu hình?
- Retry có giúp phục hồi hay đang làm tăng latency và chi phí?
- Tỷ lệ retrieval rỗng, context thiếu evidence hoặc answer bị từ chối có tăng không?
- Một request có gọi fallback provider hoặc model nhiều lần không?
- Có tenant, model hoặc loại tài liệu nào tạo ra mức tiêu thụ bất thường không?

Metrics phù hợp để theo dõi xu hướng và cảnh báo; trace phù hợp để thấy thứ tự stage và quan hệ cha-con; logs phù hợp để xem reason code, provider request ID và thông tin điều tra đã được lọc nhạy cảm.

## 2. Vẽ ranh giới các stage cần đo

Trước khi thêm instrumentation, thống nhất tên stage và điểm bắt đầu/kết thúc. Một trace RAG điển hình có thể gồm:

1. HTTP/API request và xác thực principal.
2. Query normalization hoặc conversation resolution.
3. Query rewriting và query expansion.
4. Query embedding.
5. Vector retrieval.
6. Keyword hoặc hybrid retrieval.
7. Merge, deduplication và metadata validation.
8. Reranking.
9. Context selection, compression và token counting.
10. Chat model call.
11. Citation validation và response assembly.
12. Ghi cache, audit và trả response.

Mỗi stage nên có span riêng nếu nó có thời gian xử lý đáng kể, có thể thất bại độc lập hoặc cần chẩn đoán. Không cần tạo span cho từng hàm nhỏ vì trace quá chi tiết làm tăng overhead và khó đọc.

| Stage | Thời điểm bắt đầu/kết thúc | Dữ liệu đo chính |
|---|---|---|
| Query rewrite | Trước và sau khi gọi rewriter | Latency, model, token usage, error |
| Query embedding | Bao quanh embedding call | Latency, input count/token nếu có, error |
| Retrieval | Từ lúc gửi search tới khi nhận kết quả | Latency, topK, result count |
| Hybrid merge | Bắt đầu merge đến khi có candidate list | Latency, số candidate, duplicate count |
| Reranking | Bao quanh reranker | Latency, input candidate count, output count |
| Context assembly | Từ candidate đến evidence cuối | Latency, estimated tokens, selected count |
| Answer generation | Bao quanh chat model | Time to first token, total latency, input/output tokens |
| Citation validation | Bao quanh kiểm tra nguồn | Latency, valid/invalid citation count |
| End-to-end | Nhận request đến khi trả response | Total latency, outcome, cost estimate |

Ghi rõ thời gian đo là wall-clock duration, CPU time hay thời gian chờ provider. Với request bất đồng bộ, tổng latency của request có thể bao gồm queue wait, network wait và thời gian xử lý. Không cộng thời gian của các span chạy song song như thể chúng diễn ra tuần tự.

## 3. Dùng trace để nối toàn bộ request

Trace cho phép theo dõi một request qua nhiều service và provider. Mỗi request gốc có trace ID; mỗi stage tạo span riêng với parent-child relationship. Khi gọi service ngoài, propagation header cần mang trace context nếu provider hoặc gateway hỗ trợ.

Một trace minh họa:

```text
rag.request
  ├─ security.authorize
  ├─ query.rewrite
  │    └─ chat.model
  ├─ query.embedding
  ├─ retrieval.vector
  ├─ retrieval.keyword
  ├─ retrieval.merge
  ├─ retrieval.rerank
  ├─ context.assemble
  ├─ answer.generate
  │    └─ chat.model
  ├─ citation.validate
  └─ response.serialize
```

Trace nên cho thấy stage bắt đầu/kết thúc, parent span, service/provider đích, model hoặc vector store adapter, outcome, retry attempt, token usage và exception type hoặc normalized error code.

### 3.1. Correlation ID và trace ID

Trace ID là định danh cho một distributed trace. Correlation ID có thể là request ID do ứng dụng tạo hoặc nhận từ gateway để nối log, event và hệ thống nghiệp vụ. Không nhầm trace ID với user ID, tenant ID hoặc document ID.

Nếu request tạo background job ingestion, job có thể có trace riêng và lưu link tới trace gốc hoặc event ID. Không nên giữ một trace mở hàng giờ chỉ để nối hai workflow bất đồng bộ; dùng trace link hoặc correlation metadata.

### 3.2. Propagation qua async và reactive flow

Với Spring MVC, WebFlux, executor hoặc message consumer, context propagation cần được cấu hình phù hợp. Không giả định ThreadLocal luôn đi qua scheduler, thread pool hoặc message boundary.

Kiểm tra trace có bị đứt tại CompletableFuture/executor riêng, Reactor publishOn/subscribeOn, queue/message broker, scheduled ingestion job, callback từ provider SDK và retry chạy trên scheduler khác.

Nếu trace context không được truyền, log vẫn cần có correlation ID và event ID để nối các phần liên quan.

## 4. Instrumentation với Spring AI và Micrometer

Spring AI tích hợp observability thông qua cơ chế Observation của Micrometer cho các hoạt động như ChatClient, ChatModel, EmbeddingModel và VectorStore tùy phiên bản và adapter. Ứng dụng có thể dùng ObservationRegistry và các registry/exporter của Micrometer để ghi metrics và tracing.

Cách triển khai tổng quát:

1. Thêm các dependency observability phù hợp với Spring Boot/Spring AI version.
2. Cấu hình ObservationRegistry và meter/tracing bridge.
3. Bật instrumentation cho các abstraction Spring AI đang dùng.
4. Thêm custom observation quanh stage nghiệp vụ riêng như query rewrite, merge, context assembly và citation validation.
5. Export metrics tới hệ thống metrics và trace tới backend tracing.
6. Xác minh span thực tế có xuất hiện và không chứa dữ liệu nhạy cảm.

Tên property, dependency và mức độ instrumentation có thể thay đổi theo phiên bản Spring AI. Cần kiểm tra reference của phiên bản trong ứng dụng. Không giả định mọi vector store adapter hoặc provider SDK đều phát cùng tập observation.

### 4.1. Observation cho stage nghiệp vụ

Một số stage do ứng dụng tự viết không được tự động đo. Có thể bọc bằng Micrometer Observation hoặc Timer. Ví dụ khái niệm:

```java
Observation observation = Observation
        .createNotStarted("rag.context.assemble", observationRegistry)
        .lowCardinalityKeyValue("stage", "context");

return observation.observe(() -> {
    return contextAssembler.assemble(candidates, tokenBudget);
});
```

Đây là ví dụ minh họa. Cách tạo Observation, gắn convention và lấy ObservationRegistry cần đối chiếu với Micrometer version đang dùng. Không đặt raw query, prompt hoặc document text vào key-value của observation.

### 4.2. Đặt tên metric và span nhất quán

Dùng một bộ tên ổn định, ví dụ:

- rag.request.duration
- rag.stage.duration
- rag.model.tokens
- rag.model.calls
- rag.provider.errors
- rag.provider.retries
- rag.retrieval.results
- rag.context.tokens
- rag.cache.events
- rag.cost.estimated

Tên metric cần phù hợp naming convention của backend. Dùng tag có cardinality thấp như stage, provider, model family, operation và outcome. Tránh tag theo request ID, user ID, document ID, prompt text hoặc raw exception message.

## 5. Đo token theo từng lần gọi model

Một request RAG có thể gọi nhiều model: query rewrite, query expansion, reranker dạng LLM, answer generation và đôi khi citation verification. Nếu chỉ ghi tổng token của request, nhóm vận hành không biết stage nào tiêu thụ nhiều nhất.

Với mỗi model call, nên ghi provider và model ID, operation/stage, input/prompt tokens, output/completion tokens, total tokens nếu provider trả về, cached input tokens nếu provider hỗ trợ, reasoning tokens nếu provider công bố riêng, nguồn usage (provider xác nhận hay ước lượng), request attempt, retry count, latency, outcome và provider request ID.

Không phải provider nào cũng trả đầy đủ mọi trường. Khi thiếu usage, ghi trạng thái **unavailable** hoặc **estimated**; không điền 0 vì sẽ khiến báo cáo hiểu nhầm rằng call không tiêu thụ token.

### 5.1. Token input và output

Input tokens thường gồm system/developer instruction, lịch sử hội thoại, user question, retrieved evidence, tool output và schema/format instruction. Output tokens là phần model sinh ra, có thể gồm câu trả lời, structured JSON hoặc tool call tùy cách provider báo usage.

Để phân tích RAG, nên phân rã input theo thành phần nếu ứng dụng có thể ước lượng:

| Thành phần | Cách đo |
|---|---|
| System/developer prompt | Tokenizer hoặc provider usage detail nếu có |
| Conversation history | Tokenizer trên phần history thực gửi |
| User question | Tokenizer trên câu hỏi đã gửi |
| Retrieved context | Tokenizer trên evidence sau assembly |
| Tool/schema overhead | Ước lượng theo rendered request hoặc usage breakdown |
| Output | Provider usage sau khi hoàn tất |

Tổng input thực tế từ provider là nguồn chính để tính billable usage nếu provider công bố. Phân rã theo thành phần là phép đo nội bộ để hiểu phần nào làm prompt lớn; tổng các phần ước lượng có thể khác usage provider do tokenizer, template và serialization.

### 5.2. Đọc usage từ Spring AI ChatResponse

Trong Spring AI, kết quả chat có metadata và usage tùy phiên bản/provider. Khi provider hỗ trợ, lấy usage từ ChatResponse metadata thay vì chỉ ước lượng từ chuỗi prompt.

Ví dụ khái niệm:

```java
ChatResponse response = chatModel.call(prompt);

Usage usage = response.getMetadata().getUsage();

if (usage != null) {
    recordTokenUsage(
            "answer",
            usage.getPromptTokens(),
            usage.getCompletionTokens(),
            usage.getTotalTokens());
}
```

Đây là ví dụ định hướng API. Package, kiểu Usage, tên accessor và khả năng cung cấp token details phụ thuộc phiên bản Spring AI và model provider. Cần kiểm tra API thực tế. Một số provider chỉ trả total/input/output ở response cuối; streaming có thể chỉ gửi usage trong chunk cuối hoặc yêu cầu bật tùy chọn usage.

### 5.3. Streaming và usage cuối cùng

Với streaming, không nên ghi output token là 0 chỉ vì chưa có response hoàn chỉnh. Theo dõi thời điểm bắt đầu request, thời điểm nhận token/chunk đầu tiên, số chunk nhận được, thời điểm nhận chunk cuối, usage cuối nếu provider gửi và trạng thái kết thúc: complete, cancelled, timeout hoặc disconnected.

Nếu client ngắt kết nối, provider có thể vẫn tiếp tục xử lý hoặc tính phí tùy API. Ghi rõ request bị hủy ở phía client và trạng thái provider nếu biết; không tự suy ra usage bằng 0.

### 5.4. Token ước lượng và token xác nhận

Có thể dùng tokenizer để ước lượng trước khi gọi model nhằm giới hạn context. Sau response, dùng provider usage để đối soát.

Nên lưu hai trường riêng:

- estimated_input_tokens: ước lượng trước request.
- provider_input_tokens: usage provider trả về.

Đo sai lệch theo model/provider để hiệu chỉnh token estimator. Không trộn số ước lượng với số billable trong cùng một series mà không có tag phân biệt.

## 6. Đo latency từng công đoạn

Độ trễ end-to-end là tổng thời gian người dùng cảm nhận, nhưng cần phân rã để biết nguyên nhân. Với các stage chạy tuần tự, có thể xem tổng gần bằng tổng duration cộng overhead. Với các stage chạy song song, end-to-end thường bị chi phối bởi nhánh chậm nhất cộng thời gian merge.

Các chỉ số cần có:

- Request duration.
- Queue wait duration.
- Stage duration theo operation.
- Provider round-trip duration.
- Connection/acquisition wait nếu client cung cấp.
- Time to first token (TTFT).
- Time between tokens hoặc inter-token latency.
- Model generation duration.
- End-to-end response duration.
- Cancellation/timeout duration.

### 6.1. Time to first token và generation duration

Với streaming, TTFT là khoảng từ lúc bắt đầu gọi model đến khi nhận token/chunk đầu tiên. Generation duration là thời gian từ token đầu đến token cuối. Hai chỉ số này giúp phân biệt provider khởi động chậm với tốc độ streaming thấp.

Nếu API không stream, có thể chỉ đo total model call latency. Không đặt TTFT bằng total latency; đánh dấu metric này không áp dụng.

### 6.2. Đo song song retrieval

Nếu vector search và keyword search chạy song song, mỗi nhánh cần span riêng. Ghi thêm merge wait và tổng retrieval stage duration.

Ví dụ:

```text
retrieval.hybrid
  ├─ vector.search       82 ms
  ├─ keyword.search     145 ms
  └─ merge               12 ms

retrieval.hybrid total  158 ms
```

Tổng hybrid duration không phải 82 + 145 + 12 nếu hai search chạy đồng thời. Nhánh keyword mất 145 ms, sau đó merge 12 ms nên tổng xấp xỉ 157 ms, tùy scheduling và overhead.

### 6.3. Percentile thay vì chỉ trung bình

Theo dõi p50, p90, p95 và p99 theo stage. Mean có thể che giấu một nhóm request rất chậm. p95 đặc biệt hữu ích cho SLO vì phản ánh trải nghiệm của phần lớn request chậm hơn bình thường.

Phân đoạn theo query type, model, provider, tenant tier hoặc region khi cardinality và privacy policy cho phép. Không gắn mọi dimension vào một metric nếu tạo ra hàng triệu time series.

## 7. Đo retrieval và context assembly

Token và latency của model không đủ để giải thích chất lượng RAG. Cần đo số lượng và chất lượng evidence đi qua retrieval.

Các metric hữu ích:

- retrieval candidate count.
- vector result count.
- keyword result count.
- duplicate count.
- result count sau metadata/ACL validation.
- reranker input/output count.
- selected evidence count.
- estimated context tokens.
- final prompt input tokens.
- facet coverage nếu benchmark có nhãn.
- empty retrieval rate.
- citation validation failure count.

Không ghi document text để đo các chỉ số này. Có thể ghi ID nội bộ đã bảo vệ, số lượng, rank và reason code.

### 7.1. Phân biệt retrieval empty với context empty

- **Retrieval empty:** vector/keyword retriever không trả candidate.
- **Authorized empty:** candidate có nhưng không có kết quả nào được phép.
- **Reranker empty:** candidate bị loại ở bước reranking.
- **Context empty:** context assembler không giữ đoạn nào.
- **Answer abstention:** model nhận request nhưng quyết định không đủ bằng chứng.

Các trường hợp này có nguyên nhân và cách xử lý khác nhau. Một dashboard chỉ ghi no_context sẽ không phân biệt được filter ACL với topK, reranker hoặc token budget.

### 7.2. Đo context utilization

Theo dõi evidence tokens được chọn so với budget:

context_utilization = selected_evidence_tokens / evidence_token_budget

Tỷ lệ quá thấp có thể cho thấy retrieval thiếu kết quả hoặc filter quá chặt. Tỷ lệ luôn gần 100% có thể cho thấy budget bị lấp bởi nội dung dư thừa. Đây là tín hiệu điều tra, không phải mục tiêu cần tối đa hóa.

## 8. Phân loại lỗi provider

Không phải lỗi nào cũng nên retry. Cần chuẩn hóa lỗi từ provider SDK thành nhóm nội bộ, giữ lại status code và provider request ID khi được phép.

| Nhóm lỗi | Ví dụ | Hành vi thường phù hợp |
|---|---|---|
| Authentication | API key sai, token hết hạn | Không retry mù; sửa credential |
| Authorization | Project/model không được cấp quyền | Không retry; kiểm tra quyền |
| Invalid request | Payload sai, model không hỗ trợ tham số | Không retry nguyên request |
| Context/token limit | Prompt quá dài, output limit không hợp lệ | Giảm input hoặc điều chỉnh cấu hình |
| Rate limit | HTTP 429, concurrency quota | Backoff, tôn trọng Retry-After |
| Quota/billing | Hạn mức hết hoặc billing bị khóa | Dừng retry; cảnh báo vận hành |
| Timeout | Provider không phản hồi đúng hạn | Retry có giới hạn nếu operation an toàn |
| Network/transient | Connection reset, DNS tạm thời | Retry có backoff và jitter |
| Provider 5xx | Lỗi server hoặc gateway | Retry có giới hạn; cân nhắc circuit breaker |
| Model unavailable | Model/deployment không sẵn sàng | Fallback nếu tương thích và được phép |
| Content/policy refusal | Provider từ chối nội dung | Không retry để né policy |
| Response invalid | JSON sai schema, thiếu usage hoặc stream bị cắt | Repair có giới hạn hoặc đánh dấu lỗi |

### 8.1. Giữ cả lỗi gốc và lỗi chuẩn hóa

Log nên chứa provider, model/deployment, operation, normalized_error_code, HTTP status hoặc SDK error category, retryable flag, attempt number, provider request ID và timeout phase nếu xác định được.

Không chỉ ghi exception message vì nội dung có thể chứa URL, request body hoặc dữ liệu nhạy cảm. Error message cũng có thể thay đổi giữa các phiên bản SDK.

### 8.2. Phân biệt provider error và application error

Ví dụ:

- Lỗi serialize request trước khi gửi là application/client error.
- HTTP 400 từ provider là provider rejection của payload.
- Timeout khi chờ connection pool là client resource exhaustion.
- Timeout sau khi gửi request là provider/network uncertainty.
- JSON parse failure sau response 200 là output contract failure.

Phân loại đúng giúp tránh retry những lỗi không thể tự phục hồi.

## 9. Retry có kiểm soát

Retry có thể tăng khả năng phục hồi với lỗi tạm thời, nhưng cũng làm tăng latency, token usage và chi phí. Mỗi operation cần retry policy riêng.

Nguyên tắc:

- Chỉ retry lỗi có khả năng tạm thời.
- Dùng exponential backoff với jitter.
- Tôn trọng Retry-After nếu provider gửi.
- Giới hạn số attempt và tổng retry time.
- Có timeout cho từng attempt và deadline cho toàn request.
- Không retry vô hạn.
- Ghi attempt, delay và kết quả từng lần.
- Tránh retry ở nhiều tầng cùng lúc gây retry amplification.

### 9.1. Ví dụ backoff

Một policy minh họa:

```text
delay(attempt) =
  min(max_delay, base_delay * 2^(attempt - 1))
  + random_jitter
```

Giá trị base, max và số attempt phải dựa trên SLO, provider guidance và deadline của request. Với 429, ưu tiên Retry-After nếu hợp lệ. Nếu deadline request đã gần hết, retry có thể không còn giá trị.

### 9.2. Idempotency và retry

Query embedding thường có thể retry an toàn về mặt nghiệp vụ, nhưng vẫn tiêu thụ tài nguyên. Ingestion upsert cần ID ổn định để retry không tạo vector trùng. Với thao tác provider có side effect hoặc tính phí theo job, dùng idempotency key nếu API hỗ trợ.

Chat generation retry có thể tạo câu trả lời khác và phát sinh thêm token. Không tự động retry khi response đã hoàn chỉnh nhưng client bị ngắt trước khi nhận; cần biết provider request đã được xử lý tới đâu.

### 9.3. Tránh retry amplification

Nếu gateway, service, SDK và message consumer đều retry ba lần, một lỗi có thể tạo nhiều request hơn dự kiến. Chọn một tầng chịu trách nhiệm retry chính cho mỗi dependency, truyền deadline và ghi tổng attempts xuyên suốt.

## 10. Circuit breaker, timeout và fallback

Circuit breaker ngăn ứng dụng tiếp tục gọi dependency đang lỗi liên tục. Khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, circuit mở trong một khoảng thời gian; sau đó chuyển half-open để thử phục hồi.

Cần xác định riêng cho từng dependency: Chat model provider, embedding provider, reranker, vector store, keyword search và policy/metadata service. Không dùng chung một circuit cho mọi provider nếu lỗi chỉ xảy ra ở một dependency.

### 10.1. Timeout theo stage

Đặt timeout cho connection, response và toàn request. Deadline tổng cần đủ chỗ cho các stage còn lại. Ví dụ, nếu request còn phải rerank và generate sau retrieval, không để retrieval tiêu thụ toàn bộ deadline.

Timeout cần dựa trên percentile latency và SLO, không chọn tùy tiện. Ghi timeout stage và elapsed time để phân biệt lỗi provider với timeout do application deadline.

### 10.2. Fallback model/provider

Fallback có thể giúp duy trì dịch vụ khi provider chính lỗi, nhưng cần kiểm tra model fallback có hỗ trợ ngôn ngữ và structured output, context window có đủ, giá và latency có khác, policy dữ liệu có cho phép gửi nội dung sang provider đó, và citation/grounding behavior có được đánh giá không.

Không dùng embedding model khác để tạo query vector rồi tìm trong index được tạo bởi model cũ. Nếu chuyển embedding provider, cần index tương thích hoặc một pipeline migration riêng.

Ghi fallback provider/model và lý do. Dashboard cần phân biệt request thành công bằng provider chính với request thành công qua fallback.

## 11. Ước lượng chi phí từ token usage

Chi phí model thường phụ thuộc input tokens, output tokens, model, provider, cached tokens, region hoặc tier. Các dịch vụ retrieval/reranking/storage có thể có cách tính riêng.

Công thức khái quát:

```text
estimated_model_cost =
    billable_input_tokens * input_price_per_token
  + billable_output_tokens * output_price_per_token
  + other_billable_usage
```

Đơn giá cần được quản lý theo provider/model/version và thời điểm có hiệu lực. Không hardcode một mức giá duy nhất trong code nếu giá có thể thay đổi.

### 11.1. Tách chi phí online và ingestion

**Ingestion cost** gồm parse/OCR nếu tính phí, embedding toàn bộ chunk, storage và index operations.

**Online request cost** gồm query embedding, query rewrite, reranker, context compression, answer generation và các lần retry/fallback.

Không gán toàn bộ chi phí embedding corpus cho một request. Có thể phân bổ chi phí ingestion theo document, tenant, số request sử dụng hoặc chu kỳ cập nhật corpus, nhưng cần công bố phương pháp phân bổ.

### 11.2. Cost per request và cost per successful answer

Theo dõi cost/request, cost theo provider/model/operation, cost per successful answer, cost theo query type hoặc tenant tier và retry/fallback cost.

Cost per successful answer giúp thấy cấu hình rẻ nhưng fail nhiều có thể tốn hơn sau retry hoặc human escalation. Luôn báo cùng pass rate để tránh hiểu nhầm khi mẫu số successful answers rất nhỏ.

### 11.3. Đối soát với hóa đơn provider

Usage metadata trong response có thể không phản ánh mọi thành phần tính phí. Đối soát định kỳ với usage/billing export của provider. Ghi rõ estimated cost và invoiced cost là hai nguồn khác nhau, có thể lệch do cached token, rounding, minimum charge, batch discount hoặc currency conversion.

## 12. Metrics cần có cho pipeline RAG

Một bộ metric tối thiểu có thể chia thành các nhóm:

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Request | rag_request_total | Tổng request theo outcome |
| Request | rag_request_duration | End-to-end latency |
| Stage | rag_stage_duration | Duration từng stage |
| Model | rag_model_calls_total | Số model calls |
| Model | rag_model_tokens_total | Token input/output |
| Model | rag_model_time_to_first_token | TTFT khi streaming |
| Provider | rag_provider_errors_total | Lỗi theo provider/error class |
| Provider | rag_provider_retries_total | Retry attempts |
| Provider | rag_provider_fallback_total | Lần dùng fallback |
| Retrieval | rag_retrieval_results | Số candidate trả về |
| Retrieval | rag_retrieval_empty_total | Retrieval rỗng |
| Context | rag_context_tokens | Token evidence đã chọn |
| Context | rag_context_utilization | Mức sử dụng evidence budget |
| Cost | rag_cost_estimated | Chi phí ước tính |
| Cache | rag_cache_hits_total | Cache hit/miss |
| Quality | rag_answer_outcomes_total | Pass/fail/abstain nếu có evaluator |

Metric names là ví dụ; cần tuân theo naming convention của hệ thống đang dùng. Với counter, ghi đơn điệu tăng; với duration và token distribution, dùng histogram để tính percentile hoặc phân vị phù hợp.

### 12.1. Low-cardinality tags

Các tag thường phù hợp: stage, provider, model family hoặc model ID đã giới hạn, operation, outcome, error class, streaming true/false, cache status và query type nếu tập giá trị nhỏ.

Không dùng làm tag: prompt text, raw query, user ID, document ID, conversation ID, request/trace ID, exception message tự do hoặc arbitrary tenant ID nếu số lượng lớn.

Các ID cần cho điều tra nên nằm trong trace/log có kiểm soát, không nằm trong metric labels.

## 13. Logging có cấu trúc và bảo vệ dữ liệu

Log nên là JSON hoặc structured event với các trường thống nhất. Ví dụ:

```json
{
  "event": "rag.stage.completed",
  "trace_id": "trace-id",
  "request_id": "request-id",
  "stage": "answer.generate",
  "provider": "provider-a",
  "model": "model-family-x",
  "duration_ms": 842,
  "input_tokens": 2100,
  "output_tokens": 320,
  "attempt": 1,
  "outcome": "success"
}
```

Đây là schema minh họa, không phải payload production cố định. Cần xác định trường nào được phép lưu, thời hạn lưu và quyền truy cập.

Không log API key, bearer token hoặc secret; raw prompt và retrieved document text theo mặc định; nội dung cá nhân hoặc dữ liệu tenant nhạy cảm; raw provider request body nếu có thể chứa dữ liệu; full exception dump không được redaction.

Nếu cần debug nội dung, dùng sampling có phê duyệt, masking/redaction, kho lưu riêng, encryption, access audit và retention ngắn. Log event không nên trở thành bản sao không kiểm soát của corpus.

### 13.1. Provider request ID

Provider request ID hữu ích khi cần liên hệ hỗ trợ hoặc tra cứu dashboard provider. Lưu nó cùng trace ID và timestamp. Không dùng provider request ID làm metric tag vì cardinality cao.

## 14. Dashboard cho vận hành

Dashboard nên giúp người trực ca đi từ sức khỏe tổng quan đến stage cụ thể.

### 14.1. Overview

Hiển thị request rate, success/error/timeout rate, p50/p95/p99 end-to-end latency, input/output tokens per minute, estimated cost per hour/day, provider error rate, retry và fallback rate, empty retrieval và abstention rate.

### 14.2. Stage latency

Biểu đồ latency theo query rewrite, embedding, vector/keyword retrieval, merge/rerank, context assembly, answer generation và citation validation. Có thể hiển thị p50/p95 và volume. Một stage ít request nhưng p95 cao không nhất thiết ảnh hưởng lớn toàn hệ thống; cần xem contribution theo request volume và critical path.

### 14.3. Token và cost

Tách theo operation/model/provider: input tokens, output tokens, cached input tokens nếu có, estimated cost, cost/request, cost/successful answer và retry/fallback share.

Một spike input token thường liên quan context hoặc history; output token spike có thể do prompt yêu cầu trả lời dài hoặc giới hạn output thay đổi.

### 14.4. Provider health

Hiển thị error rate theo error class, 429, 5xx, timeout, quota, retry success, circuit state và fallback usage. Không gộp mọi lỗi vào một con số duy nhất.

## 15. Alert theo SLO và hành vi thực tế

Alert cần có ngưỡng, cửa sổ thời gian, điều kiện volume và hướng xử lý. Tránh cảnh báo chỉ vì một request lỗi đơn lẻ.

| Alert | Điều kiện minh họa | Hành động đầu tiên |
|---|---|---|
| End-to-end latency | p95 vượt SLO liên tục | Mở trace mẫu và tìm stage chậm |
| Provider 429 | Tỷ lệ 429 tăng trên volume đủ lớn | Kiểm tra quota/concurrency và Retry-After |
| Provider 5xx | Error rate tăng theo cửa sổ | Kiểm tra status provider, circuit và fallback |
| Token spike | Input/output token tăng đột biến | So sánh context/history và model usage |
| Cost spike | Cost rate vượt baseline | Phân tích operation/model/retry |
| Empty retrieval | Tỷ lệ tăng bất thường | Kiểm tra index freshness, filter và embedding |
| Retry amplification | Attempts/request vượt ngưỡng | Kiểm tra retry ở các tầng |
| Fallback active | Fallback kéo dài | Xác minh provider chính và chất lượng fallback |
| Context overflow | Tỷ lệ lỗi context limit tăng | Kiểm tra token estimator và budget |
| Observability gap | Trace/span hoặc usage missing tăng | Kiểm tra instrumentation/exporter |

Ngưỡng phải được đặt theo baseline, SLO, volume và mức độ ảnh hưởng. Không sao chép số minh họa thành production threshold mà chưa đo.

### 15.1. Burn rate

Với SLO dựa trên error budget, có thể dùng burn-rate alert để phát hiện khi ngân sách lỗi đang bị tiêu thụ nhanh. Kết hợp cửa sổ ngắn và dài để tránh alert do spike thoáng qua hoặc bỏ lỡ sự cố kéo dài.

## 16. Điều tra một request chậm hoặc đắt

Một quy trình điều tra hữu ích:

1. Lấy request ID/trace ID từ log hoặc phản ánh người dùng.
2. Mở distributed trace và xác định critical path.
3. Tìm span có duration cao hoặc retry.
4. Đối chiếu stage với model/provider và error class.
5. Kiểm tra input/output token usage từng model call.
6. Kiểm tra retrieval candidate count và reranker input.
7. Kiểm tra evidence tokens, history tokens và prompt version.
8. Tính cost estimate theo price table có hiệu lực.
9. So sánh với request cùng query type và model.
10. Xác định nguyên nhân và tạo regression/alert nếu cần.

### 16.1. Ví dụ: request chậm do reranker

Trace cho thấy vector retrieval 90 ms, keyword retrieval 130 ms, merge 10 ms, reranker 1,8 s và generation 900 ms. Critical path cho thấy reranker là bottleneck. Kiểm tra candidate count, model endpoint, batch size và timeout trước khi thay topK hoặc chat model.

### 16.2. Ví dụ: chi phí tăng do context

Input token của answer generation tăng từ mức nền 3.000 lên 11.000 trong khi query count không đổi. Kiểm tra context assembler, chunk size, topK, history inclusion và duplicate rate. Nếu evidence tokens tăng nhưng answer quality không cải thiện, có thể đang đưa nhiều đoạn trùng hoặc ít liên quan.

### 16.3. Ví dụ: provider 429 và retry

Trace cho thấy một call model có ba attempts, mỗi lần nhận 429 và backoff. Tổng latency tăng dù không có generation thành công. Kiểm tra quota, concurrency, token-per-minute limit và Retry-After; điều chỉnh admission control thay vì tăng số retry.

## 17. Kiểm soát chi phí và độ trễ bằng dữ liệu

Observability chỉ có ích khi dẫn đến quyết định tối ưu có kiểm chứng.

| Quan sát | Hướng tối ưu có thể thử | Điều cần giữ nguyên/đo lại |
|---|---|---|
| Query rewrite dùng nhiều token | Dùng rewrite có điều kiện hoặc model nhỏ hơn | Retrieval recall và query quality |
| Embedding latency cao | Batch hoặc cache query embedding phù hợp | Freshness và cache scope |
| Retrieval chậm | Index/filter/query tuning | Recall@k và ACL correctness |
| Reranker chậm | Giảm candidate sau prefilter hoặc chọn reranker khác | nDCG và answer quality |
| Context token cao | Dedup, facet-aware selection, history trimming | Groundedness và completeness |
| Generation output dài | Giới hạn output hoặc điều chỉnh format | Độ đầy đủ câu trả lời |
| 429 tăng | Rate limit/admission control | Throughput và deadline |
| Retry tốn kém | Sửa retry policy, circuit breaker | Recovery rate và failure rate |

Mỗi thay đổi nên có benchmark hoặc canary. Không tối ưu chỉ theo latency nếu chất lượng câu trả lời giảm; cũng không giảm token bằng cách bỏ evidence bắt buộc.

## 18. Kiểm thử instrumentation

Trước khi phát hành observability, cần xác minh tín hiệu được tạo đúng.

Checklist test:

- Một request thành công tạo trace có root span và các stage dự kiến.
- Correlation/trace context được truyền qua async/reactive boundary.
- Mỗi model call ghi đúng provider, model và operation.
- Usage provider được phân biệt với token estimate.
- Streaming ghi TTFT và completion outcome.
- Timeout/retry ghi attempt và error class.
- Fallback được ghi rõ provider/model đã chọn.
- Retrieval candidate count và context token count được ghi.
- Không có raw prompt, token secret hoặc document text trong metric/log mặc định.
- Metric labels có cardinality được kiểm soát.
- Exporter outage không làm hỏng request nghiệp vụ.
- Sampling không làm mất các lỗi nghiêm trọng cần điều tra.

### 18.1. Kiểm tra exporter và backend observability

Metrics/tracing backend có thể chậm hoặc không sẵn sàng. Export thường nên chạy bất đồng bộ và có buffer/queue giới hạn. Khi exporter lỗi, ứng dụng cần tiếp tục phục vụ theo policy đã chọn, ghi internal diagnostic và tránh tăng memory vô hạn.

Không để telemetry failure biến thành request failure trừ khi có một yêu cầu kiểm soát riêng được thiết kế rõ ràng.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đo end-to-end latency | Không tìm được stage gây chậm | Tạo span theo stage và critical path |
| Chỉ ghi total token của request | Không biết call nào tiêu thụ token | Ghi usage theo từng model call |
| Ghi token estimate như provider usage | Sai lệch cost report | Phân biệt estimated và reported |
| Không đo streaming TTFT | Không thấy model khởi động chậm | Ghi first chunk và last chunk |
| Retry mọi lỗi | Tăng chi phí và latency | Phân loại retryable/non-retryable |
| Retry ở nhiều tầng | Retry amplification | Chọn một tầng retry chính |
| Không ghi fallback | Không biết model nào thực sự trả lời | Ghi provider/model và fallback reason |
| Tag metric bằng request/user ID | Cardinality tăng mạnh | Đưa ID vào trace/log |
| Log raw prompt/chunk | Rò rỉ dữ liệu | Redaction và metadata tối thiểu |
| Coi exporter luôn sẵn sàng | Telemetry outage ảnh hưởng app | Buffer giới hạn và fail-safe |
| Alert theo một lỗi đơn lẻ | Nhiều cảnh báo nhiễu | Dùng rate, volume và time window |
| Tối ưu token mà không đo quality | Câu trả lời thiếu bằng chứng | Kết hợp answer evaluation |

## 20. Quy trình triển khai observability

1. Vẽ pipeline và thống nhất stage names.
2. Chọn trace, metric và log fields cho từng stage.
3. Bật Spring AI/Micrometer observations phù hợp phiên bản.
4. Thêm custom Observation cho stage ứng dụng tự triển khai.
5. Lấy token usage từ response metadata khi provider hỗ trợ.
6. Ghi token estimate riêng với provider-reported usage.
7. Đo duration, TTFT và retry theo từng dependency.
8. Chuẩn hóa provider error taxonomy.
9. Thiết lập retry, timeout, circuit breaker và fallback có giới hạn.
10. Tạo metrics cho request, stage, token, retrieval, context và cost.
11. Tạo dashboard overview, stage latency, token/cost và provider health.
12. Đặt alert theo SLO và baseline.
13. Kiểm thử propagation, privacy, cardinality và exporter failure.
14. Dùng trace thực tế để tối ưu một bottleneck tại một thời điểm.

## 21. Checklist trước khi đưa telemetry vào production

- [ ] Có root trace cho mỗi request RAG.
- [ ] Các stage quan trọng có span và tên thống nhất.
- [ ] Trace context được truyền qua async/reactive và message boundary.
- [ ] Token usage được ghi theo từng model call và operation.
- [ ] Provider-reported usage tách biệt token estimate.
- [ ] Streaming có TTFT, completion time và cancellation status.
- [ ] Retrieval, reranking và context assembly có duration/count.
- [ ] Provider errors được chuẩn hóa theo error class.
- [ ] Retry có backoff, jitter, deadline và attempt limit.
- [ ] Circuit breaker và fallback có metrics riêng.
- [ ] Cost estimate dùng price table có version/effective date.
- [ ] Dashboard có end-to-end, stage latency, tokens, cost và provider health.
- [ ] Alert dùng SLO, volume và time window.
- [ ] Metric labels có cardinality thấp.
- [ ] Raw prompt, document text, credential và PII không bị log mặc định.
- [ ] Exporter/backend outage không làm hỏng request và queue có giới hạn.
- [ ] Có test cho success, timeout, 429, 5xx, retry, fallback và streaming.
- [ ] Có quy trình điều tra request bằng trace ID và provider request ID.

Đo token, độ trễ từng công đoạn và lỗi nhà cung cấp giúp nhóm vận hành nhìn thấy chi phí và sức khỏe của toàn pipeline RAG. Trace chỉ ra stage gây chậm; usage theo từng model call cho biết token được tiêu thụ ở đâu; error taxonomy, retry và circuit breaker giải thích cách hệ thống phản ứng khi provider gặp sự cố. Khi metrics, traces và logs được nối bằng correlation ID, có kiểm soát cardinality và bảo vệ nội dung nhạy cảm, ứng dụng Spring AI có thể phát hiện bottleneck, xử lý lỗi có căn cứ và tối ưu chi phí mà vẫn giữ chất lượng câu trả lời.
