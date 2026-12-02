# Độ trễ cao, lỗi giới hạn tốc độ và chi phí tăng bất thường

Một pipeline Retrieval-Augmented Generation (RAG) có thể chậm hoặc tốn kém dù từng thành phần vẫn báo trạng thái hoạt động. Một request thường đi qua xác thực, chuẩn bị câu hỏi, rewrite/translation, embedding, vector search, hợp nhất kết quả, rerank, dựng context và gọi chat model. Một bước retry quá nhiều có thể nhân số request; topK lớn có thể làm context dài; history không được giới hạn có thể khiến input tokens tăng dần; multi-query có thể tạo nhiều lượt embedding và retrieval; model provider có thể trả HTTP 429 khi vượt giới hạn request, token hoặc concurrency.

Với **SPRING_AI_RAG**, cần chẩn đoán theo đường đi thực tế của request và phân biệt ba vấn đề có liên quan nhưng khác nhau: **latency** là thời gian người dùng phải chờ, **rate limiting** là cơ chế giới hạn tải của provider hoặc hệ thống nội bộ, còn **cost** là tài nguyên tính phí hoặc tài nguyên hạ tầng đã tiêu thụ. Tăng retry có thể làm lỗi rate limit nặng hơn; tăng concurrency có thể giảm latency khi tải thấp nhưng làm queue và 429 tăng khi provider đã bão hòa; tăng context có thể cải thiện recall nhưng đồng thời tăng input tokens và thời gian sinh.

Spring AI cung cấp các abstraction như **ChatClient**, **ChatModel**, **EmbeddingModel**, **VectorStore** và tích hợp observability với Micrometer cho những thành phần được instrument. Ứng dụng cần bổ sung số liệu theo stage, giới hạn concurrency, timeout/retry budget, token budget và quy trình xử lý sự cố. Bài này là runbook để tìm nguyên nhân, giảm tác động, khôi phục dịch vụ và ngăn chi phí hoặc độ trễ tăng trở lại.

## 1. Nhận diện triệu chứng và phân loại sự cố

Các biểu hiện thường gặp:

- Người dùng chờ lâu trước khi thấy token đầu tiên.
- Token đầu tiên xuất hiện nhanh nhưng câu trả lời hoàn tất rất chậm.
- Latency p95/p99 tăng mạnh trong khi p50 gần như không đổi.
- Request trả HTTP 429, 503 hoặc timeout từ model/embedding provider.
- Một số request thành công sau nhiều lần retry nhưng tổng thời gian tăng.
- Vector search hoặc reranker chậm khi số query variant tăng.
- Token usage và chi phí trung bình mỗi câu hỏi tăng mà traffic không đổi.
- Chi phí tăng đột biến sau khi đổi prompt, model, topK, history hoặc multi-query.
- Queue backlog tăng, thread pool cạn hoặc request bị từ chối.
- Provider usage cho thấy input/output tokens hoặc embedding tokens tăng bất thường.

Phân loại ban đầu:

| Nhóm | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Latency | Request chậm nhưng tỷ lệ thành công vẫn cao | Phân rã thời gian theo stage |
| Rate limit | HTTP 429, quota/concurrency rejection | Kiểm tra quota, burst, token rate và retry |
| Provider outage | HTTP 5xx, connection error, timeout hàng loạt | Provider status, circuit breaker, fallback |
| Internal saturation | Queue, CPU, thread pool hoặc connection pool tăng | Concurrency, bulkhead, backpressure |
| Cost anomaly | Token/request, embedding volume hoặc storage tăng | Prompt, history, fan-out, retry và model mix |
| Quality regression | Tối ưu chi phí làm recall/faithfulness giảm | Golden evaluation và rollback cấu hình |

Một sự cố có thể thuộc nhiều nhóm. Ví dụ 429 gây retry, retry làm latency tăng và token usage/chi phí cũng tăng. Cần tìm nguyên nhân ban đầu thay vì chỉ xử lý biểu hiện cuối cùng.

## 2. Phân rã latency theo critical path

Đo tổng thời gian request là chưa đủ. Cần biết người dùng đã chờ ở đâu. Một pipeline điển hình:

~~~mermaid
flowchart TD
    A[API nhận request] --> B[Auth và policy]
    B --> C[History và query preparation]
    C --> D[Rewrite / translation]
    D --> E[Query embedding]
    E --> F[Vector / keyword retrieval]
    F --> G[Merge và rerank]
    G --> H[Context assembly]
    H --> I[Chat model]
    I --> J[Citation validation và response]
~~~

Đo ít nhất:

- Queue wait: thời gian chờ trước khi worker bắt đầu xử lý.
- Pre-processing: xác thực, policy, history load và query normalization.
- Query transformation: rewrite, compression, translation hoặc expansion.
- Embedding: thời gian gọi EmbeddingModel và thời gian chờ provider.
- Retrieval: vector/keyword search theo từng nguồn.
- Merge/rerank: hợp nhất, deduplicate, reranking và post-processing.
- Context assembly: lọc, cắt theo token budget và dựng prompt.
- Model TTFT: thời gian từ lúc gửi request chat tới token đầu tiên.
- Model generation: thời gian sinh các token còn lại.
- Post-processing: parse, citation validation, serialization và network write.

Các stage chạy tuần tự cộng thời gian vào critical path. Các nhánh chạy song song chỉ đóng góp theo nhánh chậm nhất cộng overhead đồng bộ. Vì vậy, không cộng thời gian của mọi span con để suy ra latency người dùng nếu chúng chạy song song.

## 3. Phân biệt TTFT, generation time và end-to-end latency

Với streaming, cần tách:

- **Time to First Token (TTFT):** thời gian người dùng chờ token đầu tiên.
- **Inter-token latency:** khoảng cách giữa các token tiếp theo.
- **Generation duration:** thời gian model tạo toàn bộ output.
- **End-to-end latency:** từ lúc API nhận request tới lúc response hoàn tất.

Streaming có thể làm trải nghiệm tốt hơn vì người dùng thấy nội dung sớm, nhưng không nhất thiết giảm tổng thời gian hoàn thành hoặc chi phí. Nếu model mất lâu trước token đầu tiên, cần kiểm tra prompt input lớn, queue provider, prefill và rate limit. Nếu TTFT tốt nhưng generation kéo dài, kiểm tra output token count, model throughput và max output tokens.

Không so sánh một endpoint streaming bằng thời gian hoàn tất với một endpoint non-streaming bằng TTFT. Dashboard cần dùng định nghĩa nhất quán.

## 4. Dùng percentile thay vì chỉ nhìn trung bình

Latency trung bình có thể che giấu một nhóm request rất chậm. Theo dõi p50, p90, p95 và p99 theo endpoint, model, stage và loại request.

Ví dụ minh họa:

| Chỉ số | Trước sự cố | Trong sự cố |
|---|---:|---:|
| End-to-end p50 | 1,8 s | 2,0 s |
| End-to-end p95 | 4,5 s | 13,2 s |
| End-to-end p99 | 7,0 s | 28,0 s |
| 429 rate | 0,2% | 8,5% |
| Retry attempts/request | 1,02 | 2,7 |

Trong ví dụ, p50 thay đổi ít nhưng p95/p99 tăng rõ. Điều này thường cho thấy một phần traffic gặp queueing, throttling hoặc retry. Các số liệu chỉ minh họa cách đọc; ngưỡng cảnh báo thực tế phải dựa trên SLO và baseline của hệ thống.

Phân nhóm theo model/provider, tenant tier, query complexity và pipeline branch. Không gắn raw query, user ID hoặc document ID vào metric labels vì cardinality cao và nguy cơ lộ dữ liệu.

## 5. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Hành động ban đầu |
|---|---|---|
| TTFT cao, model stage chậm | Input tokens, queue/provider latency, rate limit | Giảm prompt/history dư thừa; kiểm tra quota |
| TTFT tốt, completion chậm | Output tokens, model throughput, max output | Kiểm tra giới hạn output và model capacity |
| Retrieval chậm | Query count, vector DB latency, filter/index health | Giới hạn fan-out, kiểm tra index và connection pool |
| Chỉ multi-query chậm | Số variants, embedding calls, retrieval fan-out | Giảm variants hoặc chạy theo điều kiện |
| 429 tăng | RPM, TPM, concurrency, burst và retry | Bounded concurrency, token-aware admission |
| 5xx/timeout tăng | Provider health, network, timeout và circuit breaker | Fallback có kiểm soát hoặc degrade feature |
| Cost/request tăng | Input/output tokens, retry, model mix, context size | Tìm stage tăng usage và áp budget |
| Queue tăng liên tục | Arrival rate, service rate, worker pool | Backpressure, load shedding và capacity plan |

Trước khi thay đổi cấu hình, lấy một khoảng thời gian baseline và so sánh cùng loại traffic. Không thay topK, model và retry cùng lúc vì sẽ khó xác định biện pháp nào có tác dụng.

## 6. Hiểu các loại giới hạn tốc độ

HTTP 429 thường biểu thị request bị từ chối do giới hạn, nhưng quota cụ thể tùy provider:

- **Requests per minute (RPM):** số request trong một khoảng thời gian.
- **Tokens per minute (TPM):** lượng token input/output được tính vào quota theo chính sách provider.
- **Concurrent requests:** số request đang xử lý đồng thời.
- **Daily/monthly quota:** giới hạn tổng theo ngày hoặc chu kỳ billing.
- **Burst limit:** giới hạn tốc độ tức thời dù tổng phút chưa vượt.
- **Project/model/deployment quota:** quota riêng theo project, model hoặc deployment.

Một request ngắn có thể vượt RPM nhưng chưa vượt TPM; một request có context rất dài có thể vượt TPM dù số request thấp. Một số provider tính token dự kiến hoặc reservation trước khi trả kết quả. Cần đọc response headers, error code và dashboard quota của provider đang dùng.

Không mặc định mọi HTTP 429 đều có cùng nguyên nhân. Ghi provider, model/deployment, quota dimension, Retry-After nếu có và request ID do provider trả về.

## 7. Retry có thể khuếch đại rate limit

Khi provider trả 429, nhiều request đồng thời retry ngay có thể tạo một đợt tải mới đúng lúc provider đang quá tải. Đây là retry amplification.

Ví dụ:

- 100 request gốc bị 429.
- Mỗi request retry 3 lần.
- Provider có thể nhận thêm tới 300 attempt, chưa kể request mới.

Retry không làm tăng logical user requests nhưng có thể làm tăng provider attempts, latency và chi phí nếu provider tính phí cho attempt đã xử lý. Không chỉ đếm lần thành công.

Nguyên tắc:

1. Tôn trọng Retry-After nếu provider cung cấp.
2. Dùng exponential backoff có jitter.
3. Đặt retry budget và số lần thử tối đa.
4. Không retry vô hạn hoặc retry đồng thời trên nhiều tầng.
5. Chỉ retry lỗi tạm thời phù hợp; lỗi validation/authentication thường cần sửa cấu hình.
6. Dùng idempotency key nếu thao tác có side effect và provider hỗ trợ.
7. Ghi riêng logical invocation và provider attempt.

## 8. Exponential backoff và jitter

Một công thức backoff có giới hạn:

\[
delay_n = \min(cap,\ base \times 2^n) + jitter
\]

Trong đó jitter được chọn ngẫu nhiên trong khoảng nhỏ đã định để các client không retry đồng loạt. Nếu provider trả Retry-After, chính sách phải tôn trọng giá trị đó trong giới hạn deadline của request.

Pseudocode:

~~~text
for attempt in 1..maxAttempts:
    response = callProvider()

    if response.success:
        return response

    if response.status is not retryable:
        failFast(response)

    if retryBudgetExhausted or deadlineExceeded:
        stopRetrying()

    wait(retryAfterOrBackoffWithJitter(attempt))

return controlledFallback()
~~~

Không đặt một retry policy giống nhau cho chat, embedding và vector store nếu các dependency có semantics và quota khác nhau. Cũng không để SDK retry ba lần rồi service retry thêm ba lần mà không tính tổng attempts.

## 9. Giới hạn concurrency và dùng backpressure

Nếu tăng số request đồng thời vượt khả năng xử lý của provider, số 429 và queue wait có thể tăng nhanh. Cần giới hạn số request in-flight theo provider/model và theo loại tác vụ.

Các cơ chế:

- **Bulkhead:** tách pool cho chat, embedding và retrieval để một dependency không chiếm toàn bộ tài nguyên.
- **Concurrency limiter:** giới hạn số request đang chạy tới một provider.
- **Rate limiter:** giới hạn tốc độ bắt đầu request.
- **Token-aware limiter:** ước lượng token để tránh vượt TPM.
- **Bounded queue:** giới hạn số request chờ; không để queue tăng vô hạn.
- **Backpressure:** làm chậm producer khi consumer không theo kịp.
- **Load shedding:** từ chối hoặc bỏ qua tính năng phụ khi hệ thống bão hòa.

Giới hạn phải dựa trên quota thực tế, kích thước request và latency. Một limiter chỉ theo RPM không bảo vệ được TPM nếu prompt có độ dài rất khác nhau.

## 10. Token-aware admission control

Trước khi gửi request model, ước lượng input tokens và output budget:

\[
T_{reserved} = T_{input,estimated} + T_{output,budget}
\]

Một token-aware limiter có thể giữ chỗ quota dự kiến trước khi gửi request và điều chỉnh theo usage thực tế sau response. Cách tính cụ thể phải khớp cách provider tính TPM; một số provider chỉ tính input, một số tính cả output hoặc dùng quy tắc reservation riêng.

Không dùng số ký tự làm thay thế chính xác cho token count. Tokenizer khác nhau theo model và ngôn ngữ. Với tiếng Việt, số ký tự và số token không có tỷ lệ cố định.

Nếu không đủ quota dự kiến:

- Chờ trong queue có deadline.
- Dùng cấu hình retrieval ít tốn token hơn nếu chất lượng cho phép.
- Từ chối sớm với thông báo có kiểm soát.
- Chuyển sang model/deployment dự phòng đã được đánh giá.

Không tự giảm context đến mức loại bỏ bằng chứng bắt buộc hoặc điều kiện an toàn chỉ để request vượt quota.

## 11. Tính chi phí theo từng stage

Chi phí RAG không chỉ là chat model. Có thể gồm:

- Chat input tokens và output tokens.
- Query rewrite, translation, multi-query và decomposition.
- Embedding input tokens cho query và tài liệu ingest.
- Reranker hoặc model-based filter.
- Vector database storage, read/write và query units.
- Keyword search, object storage và network egress.
- Logging, tracing và evaluation runs.
- Retry attempts và fallback model.

Với stage model i:

\[
Cost_i =
\frac{InputTokens_i \times InputPrice_i}{10^6}
+
\frac{OutputTokens_i \times OutputPrice_i}{10^6}
\]

Tổng chi phí request:

\[
Cost_{request} =
\sum_i Cost_i + Cost_{embedding} +
Cost_{retrieval} + Cost_{storage} + Cost_{infra}
\]

Giá thực tế phụ thuộc provider, model, region, tier, batch và cached-token pricing. Dùng bảng giá của deployment đang vận hành; không lấy giá minh họa làm cam kết.

## 12. Tìm nguyên nhân cost/request tăng

Theo dõi các chỉ số chuẩn hóa theo user request:

| Metric | Câu hỏi chẩn đoán |
|---|---|
| Chat input tokens/request | Prompt, history hoặc context có dài hơn không? |
| Chat output tokens/request | Model có trả lời dài hơn hoặc thiếu giới hạn không? |
| Rewrite/expansion calls/request | Có thêm transformer hoặc fan-out không? |
| Embedding items/request | Số query variants có tăng không? |
| Retrieval requests/request | Có thêm nguồn hoặc sub-query không? |
| Retry attempts/request | Provider error hoặc timeout có tăng không? |
| Rerank candidates/request | Candidate set có phình to không? |
| Context tokens/request | TopK, parent expansion hoặc duplicate có tăng không? |
| Model mix | Request có chuyển sang model đắt hơn không? |

So sánh theo cùng query cohort và cùng loại request. Nếu chỉ nhìn tổng hóa đơn, tăng traffic có thể bị nhầm với tăng cost/request. Ngược lại, cost/request ổn định nhưng tổng spend tăng có thể do traffic tăng hoặc một job ingest chạy lại.

Phân biệt chi phí online inference với chi phí offline ingestion. Re-embed toàn bộ corpus có thể tạo spike chi phí dù request traffic không đổi.

## 13. Prompt và history quá dài

Input tokens tăng thường do:

- Gửi toàn bộ conversation history thay vì phần liên quan.
- Summary bị nối thêm qua mỗi lượt mà không giới hạn.
- TopK lớn hoặc chunk quá dài.
- Parent-child expansion lấy nhiều parent trùng lặp.
- Multi-query retrieval trả nhiều tài liệu tương tự.
- Prompt template lặp lại hướng dẫn hoặc schema lớn.
- Đưa metadata không cần thiết vào prompt.

Biện pháp:

1. Đặt token budget riêng cho system prompt, history, retrieved context và output.
2. Giới hạn history theo relevance/recency và giữ các tham chiếu cần thiết.
3. Deduplicate theo document/chunk/parent ID.
4. Giảm context dư thừa bằng reranking hoặc compression đã đánh giá.
5. Chỉ đưa metadata cần thiết cho answer generation.
6. Đặt max output tokens theo nhiệm vụ.
7. Theo dõi token count trước khi gửi model.

Không cắt prompt một cách mù quáng ở cuối chuỗi. Cần giữ system instruction, câu hỏi, evidence bắt buộc và nguồn citation.

## 14. Multi-query và query transformation làm tăng fan-out

Một lần gọi multi-query model có thể sinh nhiều query variants. Số variants không bằng số ChatModel calls, nhưng có thể làm tăng embedding items và retrieval requests.

Nếu có V query variants và S nguồn được truy vấn cho mỗi variant:

\[
N_{retrieval} = V \times S
\]

Nếu mỗi variant được embed riêng, embedding requests/items cũng tăng theo cách batching của adapter. Nếu mỗi query được gửi tới ba nguồn, năm variants có thể tạo tới mười lăm lượt search operations.

Khắc phục:

- Chỉ bật rewrite/expansion khi query cần.
- Giới hạn số variants.
- Loại duplicate trước khi embedding và retrieval.
- Dùng batch embedding khi adapter/provider hỗ trợ.
- Dùng bounded concurrency cho fan-out.
- Đo marginal recall so với marginal cost.
- Tắt nhánh phụ khi deadline hoặc quota budget không đủ.

Không loại query gốc hoặc điều kiện quan trọng nếu việc đó làm mất evidence cần thiết. Chọn số variants bằng benchmark trên golden set.

## 15. Vector store và retrieval chậm

Nếu model stage bình thường nhưng retrieval latency tăng, kiểm tra:

- Index size và số vector tăng sau ingest.
- Index build/compaction đang chạy.
- Metadata filter phức tạp hoặc không dùng được index.
- Dimension/metric/index configuration.
- Connection pool và network latency.
- Query fan-out hoặc topK quá lớn.
- Hybrid search gọi nhiều backend tuần tự.
- Reranker nhận quá nhiều candidates.
- Cache miss hoặc cache key thay đổi liên tục.

Đo latency riêng cho từng retriever và từng source. Nếu có nhiều nguồn chạy song song, ghi cả latency từng nguồn và critical path của nhóm.

Không giảm topK trước khi xác định tác động tới Recall@k và answer quality. Có thể giảm candidate count trước reranker nếu benchmark chứng minh chất lượng không giảm đáng kể.

## 16. Reranking và context assembly làm chậm pipeline

Reranker có thể là model riêng hoặc service riêng. Khi candidate count tăng, thời gian rerank và chi phí có thể tăng. Context assembly cũng có thể chậm do deduplicate, parent lookup, ACL recheck, token counting hoặc compression.

Kiểm tra:

- Số candidate đầu vào và số document sau rerank.
- Latency của reranker và provider quota.
- Số parent lookup và duplicate parent.
- Token count trước/sau compression.
- Số lần gọi tokenizer hoặc parse metadata.
- Có thao tác I/O tuần tự nào có thể batch không?

Nếu reranker dùng LLM, tính riêng model invocations và tokens. Không gộp chi phí reranker vào answer generation.

Có thể đặt candidate cap, chạy reranker song song theo batch nếu hỗ trợ và giới hạn context budget. Mọi thay đổi cần chạy lại retrieval và answer evaluation.

## 17. Cấu hình timeout theo từng dependency

Một timeout chung cho toàn pipeline thường khó chẩn đoán. Cần phân biệt:

- Connection timeout.
- Read/response timeout của provider.
- Timeout cho embedding.
- Timeout cho vector/keyword retrieval.
- Timeout cho reranker.
- Overall request deadline.

Deadline tổng phải lớn hơn tổng phần critical path dự kiến nhưng vẫn nằm trong SLO. Các stage phụ cần biết thời gian còn lại; không bắt đầu một lần rewrite mới nếu không còn đủ thời gian cho retrieval và generation.

Timeout quá ngắn làm tăng retry và provider attempts; timeout quá dài giữ connection/thread lâu và làm queue backlog tăng. Theo dõi timeout rate cùng latency percentile.

## 18. Circuit breaker và fallback có kiểm soát

Circuit breaker ngăn tiếp tục gửi request tới dependency đang lỗi. Một mô hình đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold reached
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

Fallback có thể gồm:

- Bỏ query expansion và dùng original query.
- Bỏ reranker nếu retrieval candidate đã đủ và policy cho phép.
- Chuyển sang model dự phòng đã được đánh giá.
- Trả kết quả retrieval có citation kèm thông báo giới hạn nếu sản phẩm hỗ trợ.
- Từ chối có kiểm soát khi không thể bảo đảm chất lượng hoặc quyền.

Không fallback sang model hoặc index khác mà không ghi manifest/version và kiểm tra tương thích. Nếu model dự phòng có context window hoặc policy khác, cần có cấu hình riêng. Circuit breaker không thay thế rate limiter; hai cơ chế giải quyết hai vấn đề khác nhau.

## 19. Quan sát bằng Spring AI và Micrometer

Spring AI có tích hợp observability dựa trên Micrometer cho các thao tác model và vector store được hỗ trợ. Tùy phiên bản và cấu hình, observation có thể cung cấp thời gian, token usage hoặc metadata liên quan. Cần kiểm tra dependency và tài liệu đúng phiên bản của dự án; không giả định tên metric hoặc span giống nhau ở mọi release.

Ứng dụng nên thêm metric nghiệp vụ:

- Request count và end-to-end latency.
- Stage duration: rewrite, embedding, retrieval, rerank, context, answer.
- TTFT và generation duration.
- 429/5xx/timeout theo provider/model/stage.
- Logical model invocations và provider attempts.
- Input/output/embedding tokens.
- Query variants, retrieval fan-out và candidate counts.
- Retry count, queue depth, in-flight requests và limiter rejections.
- Cost estimate theo request/cohort.

Ví dụ instrumentation bằng Micrometer:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

class RagStageMetrics {

    private final MeterRegistry registry;

    RagStageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    <T> T recordStage(
            String stage,
            java.util.function.Supplier<T> operation) {

        return Timer.builder("rag.stage.duration")
            .tag("stage", stage)
            .register(registry)
            .record(operation);
    }

    void recordProviderStatus(String provider, String status) {
        registry.counter(
            "rag.provider.responses",
            "provider", provider,
            "status", status
        ).increment();
    }

    void recordAttempts(String stage) {
        registry.counter(
            "rag.provider.attempts",
            "stage", stage
        ).increment();
    }
}
~~~

Đây là metric do ứng dụng định nghĩa. Gọi recordAttempts tại ranh giới mỗi lần thực sự gửi request provider, không gọi một lần cho logical operation nếu bên trong có retry. Chỉ dùng tag có tập giá trị nhỏ như stage, provider family và status class. Không dùng raw query, user ID, tenant ID, request ID hoặc document ID làm metric tag.

## 20. Theo dõi cost và budget theo request

Có thể tính cost estimate sau khi nhận usage metadata:

~~~java
record TokenUsage(
    long inputTokens,
    long outputTokens,
    long cachedInputTokens
) {}

record ModelPrice(
    double inputPerMillion,
    double outputPerMillion,
    double cachedInputPerMillion
) {}

class CostCalculator {

    double estimate(TokenUsage usage, ModelPrice price) {
        long uncachedInput = Math.max(
            0, usage.inputTokens() - usage.cachedInputTokens());

        return uncachedInput * price.inputPerMillion() / 1_000_000d
            + usage.cachedInputTokens()
                * price.cachedInputPerMillion() / 1_000_000d
            + usage.outputTokens()
                * price.outputPerMillion() / 1_000_000d;
    }
}
~~~

Đây là mô hình tính toán minh họa. Phải điều chỉnh theo cách provider báo usage và bảng giá thực tế; không phải provider nào cũng tách cached input tokens hoặc tính output giống nhau. Ghi model revision/price version để có thể giải thích estimate lịch sử.

Đặt budget theo request hoặc theo tier:

- Token budget tối đa cho input/output.
- Số lần gọi model phụ.
- Số query variants.
- Số retrieval sources.
- Retry budget.
- Thời gian deadline.
- Chi phí ước lượng tối đa nếu sản phẩm có thể kiểm soát.

Nếu budget bị vượt, áp dụng policy đã định trước: bỏ bước phụ, rút gọn context an toàn, chuyển model đã phê duyệt hoặc từ chối có kiểm soát. Không âm thầm bỏ evidence bắt buộc.

## 21. Cache để giảm latency và chi phí

Cache có thể tránh lặp lại công việc, nhưng key phải phản ánh các yếu tố ảnh hưởng kết quả:

| Cache | Key nên bao gồm |
|---|---|
| Query rewrite | Query, relevant history fingerprint, prompt version, model revision, language |
| Query embedding | Canonical query, embedding model revision, preprocessing |
| Retrieval result | Query/embedding fingerprint, tenant/ACL scope, filter policy, index generation, topK |
| Rerank result | Candidate IDs/versions, reranker version và query |
| Final answer | Query/history, evidence fingerprint, prompt/model version, policy và generation parameters |

Cache hit rate cần được theo dõi cùng stale-result rate và invalidation errors. Cache retrieval hoặc answer không được chia sẻ giữa tenant hay scope quyền khác nhau. Khi prompt, model, index hoặc ACL thay đổi, cần namespace mới hoặc invalidation.

Không cache lỗi 429 như một kết quả thành công. Có thể cache negative result trong thời gian ngắn nếu semantics rõ, nhưng cần tránh giữ trạng thái provider tạm thời quá lâu.

## 22. Giảm chi phí embedding và ingestion

Chi phí embedding có thể tăng do:

- Re-ingest toàn bộ corpus dù chỉ một phần tài liệu thay đổi.
- Chunk count tăng do giảm chunk size hoặc tăng overlap.
- Parser tạo duplicate chunks.
- Retry embedding không được kiểm soát.
- Không batch request khi provider hỗ trợ.
- Không lưu embedding version/content hash để phát hiện nội dung không đổi.

Biện pháp:

1. Dùng document version và content hash để phát hiện nội dung đã thay đổi.
2. Chỉ re-embed phần document/chunk cần cập nhật.
3. Batch embedding theo giới hạn provider.
4. Deduplicate trước khi gọi embedding.
5. Giới hạn concurrency và retry budget cho ingestion.
6. Ghi số input items, tokens và provider attempts.
7. Version hóa chunker và embedding model để tránh trộn vector không tương thích.

Khi đổi embedding model hoặc dimension, thường cần index generation tương thích mới và đánh giá retrieval trước khi chuyển traffic. Không ghi vector mới vào index cũ nếu dimension hoặc semantics không tương thích.

## 23. Khi nào dùng model nhỏ hơn hoặc fallback model?

Model nhỏ hơn có thể giảm latency và giá, nhưng có thể làm rewrite, rerank hoặc answer quality giảm. Phân loại stage:

- Query normalization đơn giản có thể dùng rule-based code.
- Rewrite ngắn có thể thử model nhỏ hơn nếu giữ intent.
- Reranking có thể dùng cross-encoder/reranker chuyên dụng thay vì chat model tổng quát.
- Answer generation cần model đáp ứng yêu cầu correctness, reasoning và ngôn ngữ.

Benchmark từng stage trên golden set. Đo latency, tokens, cost và quality theo từng domain. Không thay model chỉ dựa vào giá mỗi token; context window, throughput, tool support, reliability và retry rate cũng ảnh hưởng tổng chi phí.

Nếu dùng fallback model khi provider chính lỗi, trace và response phải ghi model thực sự đã tạo kết quả. Không trộn usage của hai model vào một giá trị không thể truy nguyên.

## 24. Quy trình ứng phó sự cố 429 và provider throttling

Khi 429 tăng:

1. Xác định provider, model/deployment và stage đang bị throttled.
2. Ghi response code, provider error code, Retry-After và request ID.
3. Kiểm tra RPM, TPM, concurrency, burst và quota theo project/deployment.
4. Đo provider attempts/request và retry amplification.
5. Tạm giảm concurrency và tốc độ bắt đầu request.
6. Bật bounded queue hoặc load shedding; không để backlog tăng vô hạn.
7. Tắt tạm các bước phụ có thể bỏ qua an toàn như expansion hoặc reranking theo policy.
8. Giữ answer generation và authorization path cần thiết.
9. Dùng fallback deployment đã được đánh giá nếu có.
10. Theo dõi 429 rate, p95 latency, queue depth và cost sau điều chỉnh.
11. Tăng tải dần khi provider ổn định và quota được xác nhận.
12. Ghi nguyên nhân, quota mới và thay đổi limiter/retry policy.

Không tăng retry count khi chưa xác định quota. Không chuyển toàn bộ traffic sang một deployment dự phòng nếu chưa kiểm tra quota và khả năng của deployment đó.

## 25. Quy trình ứng phó latency cao hoặc queue backlog

1. Xác định p50/p95/p99 và stage có thời gian tăng.
2. Kiểm tra queue wait, in-flight requests, thread pool và connection pool.
3. Phân biệt thời gian nội bộ với thời gian chờ provider.
4. Kiểm tra query fan-out, context tokens và output tokens.
5. Giảm concurrency nếu dependency đang bão hòa.
6. Áp deadline và bounded queue; từ chối sớm request không thể hoàn thành trong SLO.
7. Tắt các stage phụ theo degrade policy đã được đánh giá.
8. Kiểm tra circuit breaker và fallback behavior.
9. Chạy smoke test trên từng dependency.
10. Mở lại tải từng bước và theo dõi percentile.

Nếu queue tăng dù CPU thấp, có thể request đang chờ network/provider hoặc semaphore. Nếu CPU cao, kiểm tra parsing, token counting, serialization, reranking cục bộ và contention. Đừng tăng worker count một cách tự động khi provider quota là nút thắt.

## 26. Quy trình điều tra chi phí tăng bất thường

1. Xác định khoảng thời gian và dịch vụ/model có spend tăng.
2. So sánh total spend với request volume để tính cost/request.
3. Tách online inference và offline ingestion/evaluation.
4. So sánh input/output tokens, embedding tokens và cached tokens.
5. Kiểm tra prompt/history/context size và output length.
6. Kiểm tra query variants, retrieval fan-out, rerank candidates và parent expansion.
7. Kiểm tra retry attempts, timeout và fallback model mix.
8. Đối chiếu model/prompt/index/pipeline version với lần release gần nhất.
9. Xác định nhóm query hoặc tenant tier có cost tăng.
10. Áp budget/limiter tạm thời theo policy và giữ quality gates.
11. Chạy benchmark trước/sau để xác nhận thay đổi.
12. Cập nhật cost dashboard và cảnh báo để phát hiện sớm.

Nếu tổng spend tăng nhưng cost/request ổn định, điều tra traffic hoặc ingestion volume. Nếu cost/request tăng, tìm stage có tokens hoặc attempts tăng. Nếu cost tăng do một job reindex, xác minh đó là hoạt động dự kiến và không phải vòng lặp ingest.

## 27. Những tối ưu an toàn và trade-off cần đo

| Tối ưu | Lợi ích kỳ vọng | Rủi ro cần đo |
|---|---|---|
| Giảm history | Input tokens và prefill giảm | Mất tham chiếu hội thoại |
| Giảm topK | Ít retrieval/context tokens hơn | Recall giảm |
| Giảm query variants | Ít embedding/search hơn | Recall hoặc coverage giảm |
| Batch embedding | Giảm request overhead | Batch lớn tăng latency/timeout |
| Cache | Giảm calls và latency | Stale data hoặc sai scope quyền |
| Model nhỏ hơn | Giá và latency có thể giảm | Correctness/faithfulness giảm |
| Reranker candidate cap | Giảm rerank cost | Bỏ sót evidence |
| Context compression | Giảm input tokens | Mất điều kiện, ngoại lệ hoặc citation |
| Streaming | Cải thiện thời gian thấy token đầu | Không nhất thiết giảm total duration |
| Parallel retrieval | Giảm critical path | Tăng concurrency và backend load |

Mọi tối ưu cần chạy regression evaluation trên cùng dataset/corpus snapshot và theo dõi nhóm câu hỏi rủi ro cao. Không đánh đổi ACL, citation validity hoặc evidence bắt buộc để đạt latency/cost target.

## 28. Các metric và alert nên có

Một dashboard vận hành RAG có thể chia thành bốn nhóm:

**Latency và saturation**

- End-to-end p50/p95/p99.
- Stage duration và TTFT.
- Queue depth, queue wait và in-flight requests.
- CPU/memory, thread pool, connection pool.
- Vector search và reranker latency.

**Reliability và rate limit**

- 429/5xx/timeout rate theo provider/model/stage.
- Retry attempts/request và retry exhaustion.
- Circuit breaker state.
- Limiter rejection và queue timeout.
- Fallback rate.

**Cost và usage**

- Input/output/cached tokens theo model.
- Embedding tokens/items và provider attempts.
- Cost/request và total spend.
- Query variants, retrieval fan-out, candidate count.
- Context tokens và output tokens.
- Ingestion/re-embedding volume.

**Quality guardrails**

- Recall@k, context coverage và faithfulness trên evaluation sample.
- Citation accuracy.
- Abstention rate.
- User feedback và human escalation.
- ACL denial/anomaly events.

Alert nên dùng baseline và cửa sổ thời gian phù hợp, tránh báo động vì một spike ngắn không có tác động. Các lỗi bảo mật hoặc cost budget hard limit có thể cần alert ngay; latency p95 thường cần duy trì qua một số cửa sổ trước khi paging.

## 29. Bảo vệ dữ liệu khi quan sát chi phí và latency

Không cần lưu nội dung người dùng để đo latency. Nên ưu tiên:

- Trace ID, stage name, duration và outcome.
- Model/provider/deployment family và version.
- Token counts và usage metadata.
- Query variant count, retrieval count và context size.
- Opaque request/manifest references.

Không đưa raw query, conversation history, full prompt, document content, access token hoặc API key vào metric/log mặc định. Nếu cần nội dung để điều tra, chỉ lưu theo case cụ thể trong kho có ACL, redaction và retention được phê duyệt.

Không dùng tenant ID hoặc user ID làm metric label. Nếu cần phân tích theo tier, dùng nhóm/tier có cardinality nhỏ và không tiết lộ danh tính.

## 30. Những lỗi khắc phục thường gặp

- **Tăng retry khi gặp 429:** tạo retry amplification và làm quota cạn nhanh hơn.
- **Chỉ nhìn latency trung bình:** bỏ sót tail latency và nhóm request chậm.
- **Chỉ đo thời gian ChatModel:** không thấy queue, embedding, retrieval hoặc reranker là bottleneck.
- **Tăng concurrency không giới hạn:** giảm queue ban đầu nhưng gây provider throttling và saturation.
- **Dùng một timeout chung:** stage phụ có thể tiêu hết deadline của request.
- **Không đếm provider attempts:** đánh giá thấp chi phí và tải thực tế.
- **Giảm topK mà không đánh giá:** latency giảm nhưng evidence bị bỏ sót.
- **Bật cache thiếu tenant/index version:** có thể trả dữ liệu sai scope hoặc stale.
- **Giảm output tokens quá mức:** câu trả lời thiếu điều kiện hoặc citation.
- **Đổi model chỉ theo giá/token:** bỏ qua throughput, retry, chất lượng và context limits.
- **Không tách ingestion cost:** nhầm re-embedding với chi phí request online.
- **Không có budget per request:** một request phức tạp tiêu thụ tài nguyên không giới hạn.

## 31. Quy trình áp dụng trong Spring AI RAG

Khi điều tra và tối ưu độ trễ, rate limit hoặc chi phí:

1. Gắn request/trace ID và runtime manifest cho mỗi request.
2. Instrument stage duration cho query preparation, transformer, embedding, retrieval, rerank, context và answer.
3. Đo TTFT, generation duration và end-to-end latency riêng.
4. Theo dõi p50/p95/p99, queue wait, in-flight requests và provider attempts.
5. Ghi 429/5xx/timeout cùng provider/model/stage và Retry-After nếu có.
6. Kiểm tra RPM, TPM, concurrency, burst và quota thực tế của deployment.
7. Đặt bounded concurrency, token-aware limiter, bounded queue và backpressure.
8. Dùng exponential backoff có jitter, retry budget, deadline và circuit breaker.
9. Tính token/cost theo từng model stage; tách embedding, retrieval, storage và ingestion.
10. Đặt token, fan-out, retry và time budget cho mỗi request.
11. Tối ưu history, query variants, topK, deduplication, batching và cache bằng benchmark.
12. Chỉ bật fallback/model nhỏ hơn sau khi kiểm tra chất lượng và version.
13. Chạy regression evaluation và theo dõi quality guardrails sau rollout.
14. Bảo vệ trace/log và không gắn dữ liệu nhạy cảm vào metric labels.

Trong Spring AI, các observation của ChatModel, EmbeddingModel và VectorStore giúp quan sát một phần hoạt động framework; instrumentation của ứng dụng cần nối chúng với stage nghiệp vụ, quota và cost. Khi đo được critical path, giới hạn tải có kiểm soát và theo dõi token theo từng bước, nhóm vận hành có thể giảm 429, kiểm soát tail latency và giải thích chi phí của **SPRING_AI_RAG** mà vẫn giữ chất lượng retrieval, câu trả lời và citation.

## 32. Tự kiểm tra

1. Vì sao cần phân biệt TTFT, generation duration và end-to-end latency?
2. p95 tăng mạnh trong khi p50 ổn định gợi ý điều gì?
3. RPM, TPM, concurrency và burst limit khác nhau như thế nào?
4. Retry amplification xảy ra ra sao khi provider trả 429?
5. Exponential backoff cần kết hợp những giới hạn nào?
6. Bulkhead, concurrency limiter, rate limiter và backpressure giải quyết vấn đề gì?
7. Vì sao cần token-aware admission control?
8. Những thành phần nào tạo nên cost của một request RAG?
9. Làm thế nào xác định cost/request tăng do prompt, fan-out, retry hay model mix?
10. Vì sao giảm topK hoặc query variants cần regression evaluation?
11. Spring AI observability cần được bổ sung bằng metric nghiệp vụ nào?
12. Những thông tin nào không nên đưa vào metric labels hoặc log mặc định?
