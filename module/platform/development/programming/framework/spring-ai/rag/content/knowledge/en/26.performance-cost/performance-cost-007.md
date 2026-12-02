# Giới hạn thời gian toàn luồng cùng retry cho lỗi tạm thời

Trong ứng dụng **SPRING_AI_RAG**, một request thường đi qua nhiều bước: xác thực, viết lại câu hỏi, embedding query, truy xuất vector, lọc metadata, rerank, ghép context, gọi chat model, xử lý tool call nếu có và trả response. Mỗi thành phần có thể đặt timeout riêng, nhưng tổng thời gian vẫn có thể vượt giới hạn mà người dùng hoặc API gateway chấp nhận. Nếu mỗi tầng tự retry độc lập, một lỗi tạm thời còn có thể nhân số request, tăng chi phí model và làm hệ thống quá tải đúng lúc nhà cung cấp đang gặp sự cố.

Giải pháp cần phối hợp hai cơ chế. **Deadline toàn luồng** giới hạn thời gian còn lại cho tất cả bước của một request. **Retry có điều kiện** chỉ thử lại thao tác có khả năng thành công khi lỗi tạm thời, còn đủ thời gian và không gây side effect trùng lặp. Deadline là giới hạn cuối; timeout từng bước và retry phải nằm bên trong giới hạn đó.

## 1. Vì sao timeout từng bước vẫn chưa đủ?

Giả sử mỗi thành phần có timeout 10 giây. Một request RAG có thể trải qua embedding 8 giây, vector search 8 giây, rerank 8 giây và chat completion 8 giây. Không bước nào vượt timeout riêng, nhưng người dùng phải chờ hơn 30 giây.

Tình huống khác xảy ra khi một bước lỗi và tự retry. Nếu chat model có 3 lần retry, vector store có 3 lần retry và tầng API cũng retry toàn bộ request 2 lần, một request ban đầu có thể tạo nhiều lần gọi xuống các dịch vụ. Một timeout ở gateway không tự bảo đảm các tác vụ phía sau đã dừng; nếu thread hoặc HTTP call vẫn chạy, tài nguyên và chi phí vẫn tiếp tục tiêu thụ.

Các giới hạn cần phân biệt:

| Giới hạn | Phạm vi | Ví dụ |
| --- | --- | --- |
| Connect timeout | Thiết lập kết nối tới dịch vụ | Thời gian mở TCP/TLS connection |
| Response/read timeout | Chờ dữ liệu phản hồi từ dịch vụ | Thời gian chờ provider trả response |
| Per-attempt timeout | Một lần gọi cụ thể | Một lần embedding hoặc chat completion tối đa 4 giây |
| Stage timeout | Toàn bộ một công đoạn, có thể gồm nhiều thao tác | Retrieval stage tối đa 1,5 giây |
| Idle timeout | Khoảng thời gian không nhận dữ liệu mới | Streaming không phát token trong 5 giây |
| End-to-end deadline | Từ lúc nhận request đến lúc hoàn tất response | Toàn bộ RAG tối đa 12 giây |
| Queue deadline | Thời gian chờ trước khi worker bắt đầu xử lý | Ingestion job không chờ trong hàng đợi quá 2 phút |

Timeout ở tầng thấp giúp giải phóng kết nối bị treo. Deadline toàn luồng ngăn các timeout riêng cộng dồn vượt ngân sách request. Cần cấu hình cả hai.

## 2. Xác định deadline và chia ngân sách thời gian

Deadline nên được tạo tại biên nhận request, sau xác thực cơ bản và trước khi bắt đầu pipeline tốn tài nguyên. Mỗi bước lấy thời gian còn lại từ deadline thay vì bắt đầu một bộ đếm mới độc lập.

Ví dụ ngân sách 12 giây cho câu hỏi RAG:

| Công đoạn | Ngân sách tham khảo |
| --- | ---: |
| Xác thực, kiểm tra scope và chuẩn bị request | 300 ms |
| Query rewrite (nếu bật) | 800 ms |
| Query embedding | 1.200 ms |
| Vector retrieval và metadata filtering | 1.000 ms |
| Reranking và chọn context | 1.500 ms |
| Chat completion | 6.000 ms |
| Ghép citation, serialize và trả response | 500 ms |
| Dự phòng cho retry hoặc dao động | 700 ms |
| **Tổng** | **12.000 ms** |

Đây là ví dụ để bắt đầu đo, không phải cấu hình mặc định. Ngân sách thực tế phải dựa trên p95/p99 latency, SLA, loại model, độ dài context và khả năng của vector store. Nếu chat model thường chiếm phần lớn thời gian, cần dành ngân sách đủ cho generation và giới hạn các bước trước đó.

Một số nguyên tắc phân bổ:

- Không cấp cho một stage thời gian lớn hơn phần deadline còn lại.
- Giữ một khoảng dự phòng cho response mapping, logging quan trọng và network egress.
- Nếu request đã tiêu hết ngân sách trước generation, trả lỗi có kiểm soát hoặc dùng fallback đã định nghĩa; không bắt đầu một model call chắc chắn không kịp hoàn thành.
- Các stage tùy chọn như query expansion, reranking thứ hai hoặc tool call bổ sung phải bị bỏ qua khi không còn đủ ngân sách.
- Với tác vụ ingestion dài, dùng job bất đồng bộ và deadline của job; không giữ HTTP request mở trong nhiều phút.

```mermaid
flowchart TD
    A[Nhận request] --> B[Tạo end-to-end deadline]
    B --> C[Xác thực và chuẩn bị]
    C --> D[Query rewrite / embedding]
    D --> E[Vector retrieval]
    E --> F[Rerank và context assembly]
    F --> G{Còn đủ ngân sách?}
    G -->|Không| X[Fallback hoặc timeout có kiểm soát]
    G -->|Có| H[Chat model]
    H --> I{Tool call?}
    I -->|Có, còn ngân sách| J[Tool timeout + quyền thực thi]
    J --> H
    I -->|Không| K[Validate, citation, serialize]
    K --> L[Response trước deadline]
```

## 3. Dùng monotonic clock để tính thời gian còn lại

Không nên dùng `LocalDateTime.now()` hoặc `Instant.now()` để đo thời lượng trong cùng process vì đồng hồ hệ thống có thể được đồng bộ hoặc điều chỉnh. `System.nanoTime()` phù hợp để đo khoảng thời gian đơn điệu trong một JVM.

Một lớp deadline nhỏ có thể giữ thời điểm hết hạn theo monotonic clock:

```java
import java.time.Duration;

public final class RequestDeadline {

    private final long deadlineNanos;

    private RequestDeadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    public static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return new RequestDeadline(System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = this.deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new RequestDeadlineExceededException();
        }
        return Duration.ofNanos(nanos);
    }

    public Duration cap(Duration stageLimit) {
        Duration left = remaining();
        return left.compareTo(stageLimit) < 0 ? left : stageLimit;
    }

    public boolean canWait(Duration backoff, Duration minimumNextAttempt) {
        Duration required = backoff.plus(minimumNextAttempt);
        return remaining().compareTo(required) > 0;
    }
}
```

`RequestDeadlineExceededException` là exception nghiệp vụ của ứng dụng để biểu diễn deadline đã hết. `cap()` giới hạn timeout của một stage bằng giá trị nhỏ hơn giữa stage limit và thời gian request còn lại. `canWait()` giúp retry quyết định liệu sau backoff còn đủ thời gian cho một lần thử mới hay không.

Không truyền trực tiếp giá trị `System.nanoTime()` sang process khác. Khi gọi service qua HTTP hoặc message broker, truyền deadline tuyệt đối theo giao thức đã thống nhất hoặc truyền remaining budget dạng milliseconds; service nhận phải trừ thời gian đã trôi qua, áp dụng giới hạn tối đa của chính nó và từ chối request đã hết hạn. Không tin deadline tùy ý do client cung cấp để cho phép request chạy lâu hơn policy server.

## 4. Deadline phải đi qua toàn bộ RAG pipeline

Mỗi stage nhận cùng `RequestDeadline` hoặc một abstraction tương đương. Stage không được tự tạo lại deadline mới vì như vậy sẽ làm mất thời gian đã tiêu thụ ở các bước trước.

Ví dụ service điều phối:

```java
import java.time.Duration;

public class RagOrchestrator {

    private final QueryEmbedder queryEmbedder;
    private final EvidenceRetriever evidenceRetriever;
    private final ContextReranker contextReranker;
    private final AnswerGenerator answerGenerator;

    public RagOrchestrator(
            QueryEmbedder queryEmbedder,
            EvidenceRetriever evidenceRetriever,
            ContextReranker contextReranker,
            AnswerGenerator answerGenerator) {
        this.queryEmbedder = queryEmbedder;
        this.evidenceRetriever = evidenceRetriever;
        this.contextReranker = contextReranker;
        this.answerGenerator = answerGenerator;
    }

    public String answer(String question) {
        RequestDeadline deadline = RequestDeadline.after(Duration.ofSeconds(12));

        var queryVector = this.queryEmbedder.embed(
                question, deadline.cap(Duration.ofSeconds(2)));

        var documents = this.evidenceRetriever.retrieve(
                queryVector, deadline.cap(Duration.ofSeconds(2)));

        var context = this.contextReranker.rerank(
                question, documents, deadline.cap(Duration.ofSeconds(2)));

        Duration generationBudget = deadline.cap(Duration.ofSeconds(7));
        return this.answerGenerator.generate(question, context, generationBudget);
    }
}
```

Các interface `QueryEmbedder`, `EvidenceRetriever`, `ContextReranker` và `AnswerGenerator` đại diện cho adapter của ứng dụng. Mỗi implementation phải thực sự áp dụng timeout được truyền xuống HTTP client, vector database hoặc model provider. Chỉ truyền một `Duration` qua các method mà không cấu hình timeout ở tầng I/O thì chưa tạo ra giới hạn thực tế.

Trước mỗi bước tùy chọn, kiểm tra `deadline.remaining()`. Ví dụ, nếu query rewrite mất 1,5 giây và deadline còn 500 ms, hãy bỏ qua rewrite nếu policy cho phép và dùng query gốc; không cố chạy một bước có timeout lớn hơn thời gian còn lại.

## 5. Timeout ở model provider và Spring AI

Spring AI cung cấp API chung cho chat và embedding, nhưng cách cấu hình timeout/retry phụ thuộc model integration và SDK bên dưới. Không nên giả định một property dùng được giống nhau với mọi provider.

Ví dụ với OpenAI integration trong Spring AI 2.1.0, tài liệu liệt kê:

| Property | Ý nghĩa | Default được tài liệu hóa |
| --- | --- | ---: |
| `spring.ai.openai.timeout` | Request timeout của OpenAI client | 60 giây |
| `spring.ai.openai.max-retries` | Số lần retry của OpenAI SDK | 3 |

Một API RAG có deadline 12 giây không nên để request tới provider chờ 60 giây. Có thể cấu hình timeout thấp hơn phù hợp SLA:

```yaml
spring:
  ai:
    openai:
      timeout: 5s
      max-retries: 1
```

Giá trị 5 giây và 1 retry chỉ là ví dụ. `timeout` ở đây giới hạn một request tới OpenAI client; nó không tự giới hạn toàn bộ RAG request hoặc tổng thời gian của nhiều retry. Cần đo latency thực tế và để thời gian cho embedding, retrieval, context assembly và response. Cấu hình provider SDK có thể có thêm override theo model, vì vậy hãy kiểm tra property của đúng model starter đang sử dụng.

Spring AI cũng có nhóm property `spring.ai.retry` cho những integration dùng retry support của Spring AI. Tài liệu retry phân biệt các integration dùng `RetryTemplate` với những integration dùng retry của SDK riêng, ví dụ OpenAI Java SDK, Anthropic SDK hoặc AWS SDK. Các property `spring.ai.retry.*` không tự động điều khiển mọi provider. Với Google SDK, cách chuyển exception cũng có thể khiến retry template không nhận diện được lỗi. Hãy xem trang cấu hình của provider và version đang triển khai trước khi bật retry. [Spring AI OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html) · [Spring AI Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html)

## 6. Timeout ở HTTP client và vector store

Timeout của model provider không giới hạn thời gian của vector database hoặc dịch vụ nội bộ. Mỗi adapter cần có timeout riêng ở tầng transport:

- **Connect timeout**: tránh giữ request khi endpoint không thể kết nối.
- **Response/read timeout**: giới hạn thời gian chờ response hoặc dữ liệu tiếp theo.
- **Connection-pool acquisition timeout**: giới hạn thời gian chờ lấy connection từ pool.
- **Database statement/query timeout**: giới hạn truy vấn vector hoặc metadata.
- **Request timeout**: giới hạn tổng thời gian của một HTTP call theo khả năng client.

Spring Framework hỗ trợ `RestClient` cho lời gọi đồng bộ và `WebClient` cho luồng reactive/non-blocking. Timeout thực tế được quyết định bởi HTTP client/request factory bên dưới; với `WebClient`, cần cấu hình connector và response timeout. `blockTimeout` của adapter chỉ giới hạn thời gian chờ khi block, không thay thế timeout ở tầng network. [Spring Framework REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)

Không chỉ đặt timeout ở controller hoặc API gateway. Khi gateway trả 504 nhưng lời gọi embedding/chat vẫn chạy, hệ thống vẫn có thể tiêu thụ connection, thread và token. Cần kiểm tra cancellation propagation và timeout của client ở từng dependency.

## 7. Phân loại lỗi trước khi retry

Retry chỉ hữu ích khi lỗi có khả năng tự hết sau một khoảng chờ. Nếu retry lỗi do request sai, quyền bị từ chối hoặc cấu hình không hợp lệ, hệ thống chỉ lặp lại cùng một lỗi và tăng latency.

| Nhóm lỗi | Ví dụ | Hành vi đề xuất |
| --- | --- | --- |
| Lỗi mạng tạm thời | Connection reset, connection refused thoáng qua, DNS/network interruption | Retry giới hạn nếu operation an toàn và còn deadline |
| Timeout tạm thời | Read timeout, provider không phản hồi | Có thể retry một lần nếu còn ngân sách; kiểm tra khả năng request đã được xử lý |
| Rate limit | HTTP 429 hoặc quota throttling | Tôn trọng `Retry-After`; retry khi còn ngân sách và quota policy cho phép |
| Provider/service unavailable | HTTP 500, 502, 503, 504 | Retry có backoff và giới hạn |
| Lỗi client/request | HTTP 400, schema sai, input vượt giới hạn | Không retry; sửa request |
| Authentication/authorization | HTTP 401, 403, credential hết hạn hoặc thiếu quyền | Không retry mù; xử lý credential/policy |
| Resource không tồn tại | HTTP 404 hoặc ID sai | Thông thường không retry |
| Lỗi nghiệp vụ | Tenant không có quyền, tài liệu bị xóa, trạng thái không hợp lệ | Không retry |
| Hết deadline | Request budget đã hết | Dừng; không bắt đầu attempt mới |
| Người dùng hủy | Client disconnect hoặc cancellation signal | Hủy công việc có thể hủy; không retry |

Phân loại status code phải dựa vào contract của provider. Một số provider dùng 4xx cho rate limit hoặc quota; không bật retry cho toàn bộ 4xx. Spring AI retry support có khái niệm `TransientAiException` và `NonTransientAiException` ở các integration sử dụng `ResponseErrorHandler`; `ResourceAccessException` cũng có thể đại diện lỗi I/O như connection hoặc read timeout. Provider SDK riêng có exception type và retry policy riêng.

## 8. Exponential backoff, jitter và Retry-After

Không nên retry liên tục ngay sau khi thất bại. Nếu nhiều instance cùng gặp 503 rồi retry đúng một thời điểm, chúng có thể tạo một đợt tải mới lên hệ thống đang hồi phục. Exponential backoff tăng thời gian chờ theo số lần thử; jitter thêm độ lệch ngẫu nhiên để phân tán request.

Một công thức minh họa:

\[
delay_n = min(maxDelay, baseDelay \times 2^{n-1}) + jitter
\]

Trong đó `n` là số lần retry sau attempt đầu. Jitter nên nằm trong một khoảng có giới hạn, ví dụ từ 0 đến một phần của backoff đã tính. Không để delay vượt `maxDelay` hoặc thời gian còn lại của request.

Với HTTP 429 hoặc 503, nếu server gửi `Retry-After`, hãy ưu tiên thời điểm server yêu cầu trong giới hạn policy của ứng dụng. Header có thể biểu diễn số giây hoặc HTTP date. Nếu thời gian chờ lớn hơn deadline còn lại, trả lỗi/fallback thay vì bỏ qua chỉ dẫn và retry sớm.

Ví dụ lịch retry với base 200 ms, multiplier 2 và max 1.600 ms, chưa tính jitter:

| Attempt | Thời gian chờ sau lỗi |
| ---: | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |

Backoff không phải lý do để tăng số lần thử vô hạn. Tổng thời gian gồm thời gian xử lý mỗi attempt cộng tất cả khoảng chờ phải nằm trong deadline.

## 9. Cấu hình retry của Spring AI và giới hạn theo provider

Với integration sử dụng retry support của Spring AI, nhóm property `spring.ai.retry` có thể điều khiển số lần thử và backoff:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 200ms
        multiplier: 2
        max-interval: 1s
      on-client-errors: false
```

Đoạn cấu hình chỉ áp dụng cho integration thực sự dùng Spring AI `RetryTemplate`; không coi nó là cấu hình chung cho mọi SDK. Tên `max-attempts` cũng cần đọc theo contract của implementation: một số retry API tính cả lần gọi đầu, trong khi tài liệu Spring AI mô tả `max-attempts` là số lần retry sau lần đầu ở retry template tương ứng. Hãy xác nhận số call tối đa thực tế bằng integration test hoặc log.

Với OpenAI integration, cấu hình provider SDK bằng `spring.ai.openai.timeout` và `spring.ai.openai.max-retries` như phần trên. Không cộng thêm một lớp retry ở orchestrator mà không tính đến retry bên trong SDK; nếu SDK đã thử lại ba lần, outer retry thêm hai lần có thể làm số call tăng đáng kể.

## 10. Retry chỉ một stage, không retry lại toàn bộ RAG

Giả sử query embedding và retrieval đã hoàn thành, nhưng chat model gặp 503. Nếu retry toàn bộ method `answer()` từ đầu, ứng dụng sẽ tính lại embedding, truy vấn vector store và rerank dù các kết quả đó vẫn hợp lệ. Điều này làm tăng latency và chi phí.

Hãy đặt retry quanh đúng lời gọi thất bại:

| Stage | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Query embedding | Có | Lỗi mạng/429/5xx tạm thời; cùng query và model config |
| Vector similarity search | Có | Truy vấn đọc, cùng filter và index snapshot |
| Metadata lookup | Có | Read-only và nhất quán với revision cần dùng |
| Reranker inference | Có | Model call an toàn, còn deadline |
| Chat completion | Có giới hạn | Chưa phát response stream; tính cả chi phí request có thể đã tới provider |
| Tool call chỉ đọc | Có giới hạn | Tool idempotent, quyền vẫn còn hiệu lực |
| Tool call ghi/xóa/gửi | Không retry mù | Cần idempotency key, trạng thái operation và kiểm tra kết quả trước khi thử lại |
| Promote revision hoặc publish | Không retry mù | Dùng state machine, compare-and-set và idempotency |

Không retry `RequestDeadlineExceededException`, lỗi validation, authorization hoặc cancellation. Nếu một stage đã trả kết quả và stage tiếp theo thất bại, giữ kết quả hợp lệ trong phạm vi request nếu an toàn; không bắt đầu lại các stage trước.

## 11. Một retry executor có nhận deadline

Ví dụ sau minh họa một lớp retry đồng bộ ở cấp ứng dụng. `FailureClassifier` và `BackoffPolicy` là abstraction do ứng dụng định nghĩa để map exception của provider sang transient/permanent và tính delay. Việc tách chúng giúp không phụ thuộc một exception type duy nhất của mọi model SDK.

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public class DeadlineAwareRetryExecutor {

    private final int maxAttempts; // includes the initial attempt
    private final Duration maxAttemptTimeout;
    private final Duration minimumAttemptBudget;
    private final FailureClassifier failureClassifier;
    private final BackoffPolicy backoffPolicy;

    public DeadlineAwareRetryExecutor(
            int maxAttempts,
            Duration maxAttemptTimeout,
            Duration minimumAttemptBudget,
            FailureClassifier failureClassifier,
            BackoffPolicy backoffPolicy) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must include at least the initial attempt");
        }
        this.maxAttempts = maxAttempts;
        this.maxAttemptTimeout = maxAttemptTimeout;
        this.minimumAttemptBudget = minimumAttemptBudget;
        this.failureClassifier = failureClassifier;
        this.backoffPolicy = backoffPolicy;
    }

    public <T> T execute(
            RequestDeadline deadline,
            TimedOperation<T> operation) {

        for (int attempt = 1; attempt <= this.maxAttempts; attempt++) {
            Duration attemptTimeout = deadline.cap(this.maxAttemptTimeout);
            try {
                T result = operation.call(attemptTimeout);
                deadline.remaining(); // reject a late result if the operation ignored its timeout
                return result;
            }
            catch (Exception failure) {
                if (failure instanceof InterruptedException) {
                    Thread.currentThread().interrupt();
                    throw new StageCallFailedException("Attempt interrupted", failure);
                }
                if (failure instanceof RequestDeadlineExceededException
                        || attempt == this.maxAttempts
                        || !this.failureClassifier.isTransient(failure)) {
                    throw new StageCallFailedException("Stage call failed", failure);
                }

                Duration delay = this.backoffPolicy.delayAfter(attempt, failure);
                if (!deadline.canWait(delay, this.minimumAttemptBudget)) {
                    throw new StageCallFailedException(
                            "Insufficient deadline budget for another attempt", failure);
                }

                try {
                    TimeUnit.NANOSECONDS.sleep(delay.toNanos());
                }
                catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new StageCallFailedException(
                            "Retry interrupted", interrupted);
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }
}
```

Các contract ứng dụng có thể khai báo:

```java
import java.time.Duration;

@FunctionalInterface
interface TimedOperation<T> {
    T call(Duration timeout) throws Exception;
}

interface FailureClassifier {
    boolean isTransient(Throwable failure);
}

interface BackoffPolicy {
    Duration delayAfter(int failedAttempt, Throwable failure);
}
```

`maxAttempts = 3` trong executor này có nghĩa tối đa ba lần gọi, bao gồm lần đầu. Mỗi `TimedOperation` phải áp dụng `timeout` ở HTTP client, database driver hoặc model client; executor không thể tự dừng một I/O call nếu implementation bỏ qua tham số. Với reactive pipeline, dùng timeout/cancellation ở publisher và transport tương ứng thay cho `Thread.sleep`.

`RequestDeadlineExceededException` và `StageCallFailedException` trong ví dụ là exception riêng của ứng dụng; có thể khai báo tối thiểu như sau:

```java
final class RequestDeadlineExceededException extends RuntimeException {
    RequestDeadlineExceededException() {
        super("The request deadline has expired");
    }
}

final class StageCallFailedException extends RuntimeException {
    StageCallFailedException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

## 12. Tránh retry amplification giữa nhiều tầng

Retry lồng nhau làm số lần gọi tăng theo tích số attempt của các tầng. Nếu API gateway retry 2 lần, orchestrator retry 3 lần và provider SDK retry 3 lần, một thao tác có thể tạo tới 18 lần gọi provider trong trường hợp xấu nhất (tùy cách đếm attempt của từng tầng).

```mermaid
flowchart TD
    A[API request] --> B[Orchestrator: 2 attempts]
    B --> C[Spring AI / provider SDK: 3 attempts]
    C --> D[Model provider]
    D -->|429 / 503| C
    C -->|vẫn lỗi| B
    B -->|vẫn lỗi| A
```

Để tránh khuếch đại:

- Chọn một tầng làm chủ retry cho mỗi dependency.
- Nếu SDK đã có retry, outer layer chỉ xử lý lỗi sau khi SDK đã hết attempt; thường không cần thêm retry nhiều lần.
- Đặt retry budget theo request hoặc dependency, ví dụ tối đa 2 retry cho model và 1 retry cho vector store.
- Không retry ở gateway toàn bộ request RAG nếu service bên trong đã retry các dependency.
- Dùng circuit breaker để ngăn request mới liên tục gọi dependency đang lỗi.
- Dùng bulkhead và concurrency limit để giới hạn số request đang chờ provider.
- Không retry khi deadline còn quá ngắn để attempt mới có cơ hội hoàn tất.

## 13. Circuit breaker, bulkhead và rate limit phối hợp với retry

Retry phù hợp với lỗi ngắn hạn; circuit breaker phù hợp khi dependency liên tục thất bại; bulkhead giới hạn lượng công việc đồng thời; rate limiter kiểm soát tốc độ gọi theo quota. Chúng giải quyết các vấn đề khác nhau.

| Cơ chế | Mục tiêu | Khi kích hoạt |
| --- | --- | --- |
| Timeout/deadline | Không chờ vô hạn | Một attempt hoặc toàn request vượt thời gian |
| Retry | Vượt qua lỗi tạm thời | Lỗi được phân loại retryable và còn budget |
| Circuit breaker | Ngừng gọi dependency đang lỗi | Tỷ lệ lỗi/thời gian chậm vượt ngưỡng |
| Bulkhead | Cô lập tài nguyên | Đạt giới hạn concurrent call hoặc thread/connection pool |
| Rate limiter | Tôn trọng quota | Số request vượt tốc độ cho phép |
| Fallback | Trả kết quả suy giảm có kiểm soát | Dependency không thể phục hồi trong deadline |

Fallback cho RAG có thể là trả kết quả retrieval không rerank, dùng câu trả lời đã cache còn hiệu lực hoặc thông báo tạm thời chưa thể tạo câu trả lời. Không được dùng cache quá hạn hoặc bỏ qua ACL chỉ để có response. Nếu không có fallback an toàn, trả lỗi rõ ràng.

## 14. Xử lý retry cho từng thành phần RAG

### Query embedding

Embedding query thường là thao tác đọc/tính toán không tạo side effect nghiệp vụ. Có thể retry lỗi mạng hoặc 429/5xx với số lần nhỏ. Giữ nguyên query, embedding model, task type và dimension trong mọi attempt. Nếu provider timeout sau khi đã xử lý request, lần retry có thể bị tính phí thêm; theo dõi request ID và usage nếu provider cung cấp.

### Vector retrieval

Similarity search là thao tác đọc nên thường an toàn để retry. Giữ nguyên `topK`, filter tenant/ACL, index generation và revision snapshot. Không nới filter hoặc tăng `topK` vô hạn khi retry. Nếu vector store đang quá tải, circuit breaker và bulkhead có thể hữu ích hơn retry liên tục.

### Reranking

Reranker inference có thể retry theo policy của model provider. Tuy nhiên, nếu hết deadline, có thể bỏ reranking và dùng thứ tự retrieval ban đầu khi chất lượng cho phép. Fallback phải được đánh dấu để telemetry phân biệt kết quả có rerank và không rerank.

### Chat completion

Chat request có thể timeout sau khi provider đã nhận và xử lý prompt. Retry có thể tạo thêm lượt inference và chi phí. Chỉ retry lỗi được xác định là tạm thời, giới hạn attempt, và cân nhắc request ID/idempotency support của provider. Không tự động retry nếu đã gửi một phần nội dung stream cho client.

### Tool calling loop

Mỗi tool call có timeout riêng, nhưng tổng thời gian của toàn bộ vòng lặp vẫn dùng cùng deadline. Đặt giới hạn số vòng model-tool, timeout cho mỗi callback và giới hạn kích thước tool result. Không retry toàn bộ `ChatClient` loop khi một tool side effect đã chạy; xử lý lỗi ở callback và dùng idempotency key cho thao tác có thể lặp.

### Ingestion và indexing

Ingestion nên chạy bất đồng bộ theo job/batch. Retry theo từng document hoặc batch, lưu checkpoint và idempotency key. Với vector store, xác minh semantics `add`/`upsert` của adapter trước khi retry; không giả định `add` lặp ID sẽ thay thế. Ghi nhận batch thành công một phần và reconciliation để tránh duplicate hoặc thiếu chunk.

## 15. Streaming: first-token timeout, idle timeout và total deadline

Với streaming, một request có nhiều mốc thời gian:

- **Time to first token (TTFT)**: thời gian từ khi gửi prompt đến token đầu tiên.
- **Inter-token idle timeout**: khoảng tối đa không có token mới.
- **Total stream deadline**: giới hạn tổng thời gian từ đầu request đến khi stream kết thúc.

Một stream có thể phát token đầu tiên nhanh nhưng sau đó bị treo; hoặc phát token đều nhưng kéo dài quá SLA. Cần theo dõi cả ba giới hạn. Timeout của từng HTTP response không nhất thiết tương đương với total stream deadline.

Khi chưa gửi dữ liệu nào cho client, có thể cân nhắc retry một lỗi tạm thời. Khi đã gửi token đầu tiên, retry trong suốt sẽ làm response lặp hoặc thay đổi nội dung đã hiển thị. Lúc đó nên kết thúc stream bằng lỗi có cấu trúc, hoặc yêu cầu client khởi tạo request mới với correlation ID mới. Không ghép nội dung từ hai lần generation độc lập vào cùng một stream.

Nếu client ngắt kết nối, hủy các stage còn có thể hủy, đóng stream và không retry. Cần kiểm tra SDK/HTTP connector có truyền cancellation xuống provider hay không; việc đóng subscription không phải lúc nào cũng hủy được một lời gọi blocking đã bắt đầu.

## 16. Timeout và retry cho tool có side effect

Một tool có thể timeout sau khi hệ thống đích đã thực hiện hành động nhưng response bị mất. Ví dụ, tool `createTicket` gửi POST thành công, nhưng client nhận read timeout. Nếu retry ngay, có thể tạo ticket thứ hai.

Với thao tác ghi, gửi, publish hoặc cấp quyền:

1. Tạo operation ID hoặc idempotency key từ request nghiệp vụ.
2. Gửi key đó tới hệ thống đích nếu API hỗ trợ.
3. Lưu trạng thái `PENDING`, `SUCCEEDED`, `FAILED` hoặc `UNKNOWN`.
4. Nếu timeout trong trạng thái không rõ, kiểm tra trạng thái theo operation ID trước khi retry.
5. Chỉ chạy lại khi hệ thống đích xác nhận thao tác chưa xảy ra hoặc endpoint có semantics idempotent.
6. Ghi audit để phát hiện thao tác trùng và hỗ trợ reconciliation.

Không coi HTTP POST luôn không idempotent hoặc luôn idempotent; phải đọc contract endpoint. Với tool chỉ đọc, retry thường đơn giản hơn. Với tool side effect, idempotency và trạng thái operation quan trọng hơn việc tăng số lần thử.

## 17. Deadline cho service-to-service và hàng đợi

Trong kiến trúc nhiều service, deadline phải được truyền qua các ranh giới:

```text
API Gateway
  -> RAG API
      -> Embedding Service
      -> Vector Database
      -> Reranker Service
      -> Chat Provider
      -> Tool Service
```

Mỗi service nhận remaining budget, áp dụng giới hạn nội bộ nhỏ hơn hoặc bằng budget đó và truyền phần còn lại cho dependency tiếp theo. Nếu service nhận request với 300 ms còn lại nhưng policy nội bộ yêu cầu tối thiểu 500 ms để xử lý, service có thể từ chối sớm thay vì xếp một công việc chắc chắn quá hạn.

Đối với message queue:

- Queue wait time cần metric và giới hạn riêng.
- Job deadline bắt đầu từ lúc enqueue hoặc từ lúc worker nhận job theo SLA đã công bố; chọn một quy ước nhất quán.
- Retry message phải có attempt count, next-attempt time và backoff.
- Sau số lần retry tối đa, chuyển Dead Letter Queue (DLQ) để điều tra.
- Dùng idempotency key theo job/document/revision để redelivery không nhân đôi dữ liệu.
- Job đã hết hạn không nên tiếp tục gọi model hoặc ghi index; đánh dấu expired và xử lý theo policy.

Không dùng HTTP request timeout làm deadline cho một ingestion job dài. Trả job ID cho client và cung cấp trạng thái tiến trình là mô hình phù hợp hơn.

## 18. Quan sát deadline và retry

Không chỉ ghi một metric tổng như `rag_request_duration`. Cần đo thời gian từng stage và retry để biết latency bị tiêu ở đâu.

Metric gợi ý:

| Metric | Ý nghĩa |
| --- | --- |
| `rag.request.duration` | Tổng thời gian từ nhận đến hoàn tất request |
| `rag.request.deadline.remaining` | Ngân sách còn lại tại mỗi stage |
| `rag.stage.duration` | Thời gian embedding/retrieval/rerank/generation/tool |
| `rag.stage.timeout` | Số lần stage timeout theo dependency |
| `rag.retry.attempts` | Số attempt theo dependency và operation |
| `rag.retry.delay` | Thời gian backoff thực tế |
| `rag.retry.exhausted` | Số operation hết retry budget |
| `rag.request.deadline.exceeded` | Request hết deadline toàn luồng |
| `rag.request.cancelled` | Request bị client hoặc upstream hủy |
| `rag.provider.rate_limited` | Số lần nhận rate limit |
| `rag.provider.circuit_open` | Số lần circuit breaker từ chối call |
| `rag.stream.ttft` | Time to first token |
| `rag.stream.idle_timeout` | Số stream bị idle timeout |

Trong trace, tạo span cho từng stage và từng attempt, gắn `attempt`, `dependency`, `timeout_ms`, `remaining_budget_ms`, `retry_reason` và `outcome`. Không đưa prompt, tài liệu đầy đủ, API key hoặc dữ liệu cá nhân vào metric label. Với metric, tránh label cardinality cao như raw query, document ID hoặc request ID; giữ chúng trong trace/log có kiểm soát.

Spring AI phát observation cho các thao tác model và vector store theo instrumentation tương ứng; kết hợp với Micrometer/Observation của ứng dụng để theo dõi stage orchestration, timeout và retry. Không giả định một metric Spring AI duy nhất phản ánh toàn bộ deadline RAG.

## 19. Kiểm thử deadline và retry

Test cần xác nhận cả kết quả lẫn số lần gọi và thời gian thực tế. Có thể dùng mock provider, WireMock hoặc Testcontainers với dependency giả lập để tạo 429, 503, timeout và response chậm.

| Ca kiểm thử | Fault injection | Kết quả mong đợi |
| --- | --- | --- |
| Request thành công nhanh | Mọi stage trả trong budget | Response hoàn tất, không retry |
| Embedding 503 một lần | Lần đầu lỗi, lần hai thành công | Retry đúng số lần, không chạy lại stage trước |
| Embedding 400 | Request không hợp lệ | Không retry |
| Provider trả 429 + Retry-After | Server yêu cầu chờ | Tôn trọng delay nếu còn deadline; nếu không thì fail/fallback |
| Chat read timeout | Provider không trả kịp | Retry theo policy và budget; không vượt deadline |
| Vector search chậm | Stage vượt giới hạn | Hủy/timeout search, không tiếp tục rerank |
| Nhiều stage đều chậm | Mỗi stage dưới local timeout nhưng tổng vượt | End-to-end deadline vẫn dừng request |
| Backoff vượt remaining budget | Retry delay cộng attempt tối thiểu lớn hơn thời gian còn lại | Không ngủ và không bắt đầu attempt mới |
| Retry amplification | SDK và orchestrator đều cấu hình retry | Test xác minh số provider call tối đa theo policy |
| Circuit open | Dependency liên tục lỗi | Từ chối nhanh hoặc fallback, không tiếp tục retry |
| Client cancellation | Client disconnect | Không retry; hủy công việc còn có thể hủy |
| Streaming lỗi sau token đầu | Provider stream bị ngắt giữa chừng | Không tự nối một generation mới vào stream cũ |
| Tool POST timeout sau commit | Hệ thống đích đã ghi nhưng response mất | Query operation state/idempotency key; không tạo bản ghi thứ hai |
| Ingestion batch lỗi một phần | Worker chết sau một batch | Retry/reconcile theo checkpoint, không duplicate chunk |
| Queue job hết hạn | Worker nhận job sau deadline | Không gọi model hoặc ghi index; đánh dấu expired/DLQ |

### Kiểm thử tổng thời gian

Ví dụ request có deadline 2 giây, embedding mất 700 ms, retrieval mất 700 ms và chat model dự kiến mất 1 giây. Từng stage có thể chưa chạm timeout riêng, nhưng tổng đã vượt 2 giây. Test phải assert deadline toàn luồng chặn generation hoặc hủy request trước khi vượt budget, thay vì chỉ assert từng stage không quá timeout.

### Kiểm thử số lần gọi

Đếm số lần provider bị gọi ở mock server. Khi cấu hình `maxAttempts = 3` ở một lớp, xác nhận số lần tối đa bao gồm lần đầu là 3. Nếu SDK có retry riêng, test end-to-end cần đếm số HTTP request thực tế để phát hiện lớp retry lồng nhau.

## 20. Failure mode và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| API trả 504 nhưng model vẫn chạy | Gateway timeout không hủy provider call | Cấu hình timeout SDK/transport và truyền cancellation/deadline |
| Tổng request vượt SLA dù từng stage không timeout | Timeout độc lập cộng dồn | Dùng chung end-to-end deadline và stage budget |
| Retry liên tục khi request sai | Retry tất cả exception hoặc toàn bộ 4xx | Phân loại transient/permanent và chỉ retry lỗi được phép |
| 429 tiếp tục tăng | Retry ngay, bỏ qua Retry-After | Tôn trọng header, backoff+jitter và rate limiter |
| Chi phí model tăng khi provider chậm | Retry ở nhiều tầng | Chọn một retry owner, đặt retry budget và đo số HTTP call |
| Chat model bị gọi lại dù retrieval đã thành công | Retry toàn bộ orchestrator | Retry riêng stage thất bại |
| Tool ghi dữ liệu bị chạy hai lần | Timeout sau khi side effect đã commit | Idempotency key và kiểm tra operation state |
| Stream trả nội dung lặp | Retry sau khi token đã gửi | Chỉ retry trước token đầu; sau đó kết thúc stream có kiểm soát |
| Thread pool bị cạn | Blocking call không timeout hoặc không giải phóng | Transport timeout, bulkhead và bounded executor |
| Job ingestion treo trong queue | Không có queue deadline hoặc max retry | Job expiry, attempt budget và DLQ |
| Retry hết hạn nhưng vẫn bắt đầu attempt | Backoff không kiểm tra remaining budget | Kiểm tra `canWait` trước khi sleep và tính timeout attempt theo deadline |

## 21. Quy trình triển khai đề xuất

1. Đo latency p50/p95/p99 của từng stage trên dữ liệu và tải thực tế.
2. Xác định end-to-end SLA cho API hỏi đáp và deadline riêng cho ingestion job.
3. Tạo deadline tại ingress bằng monotonic clock và truyền remaining budget giữa các stage.
4. Cấu hình connect/read/request timeout ở HTTP client, database driver và model SDK.
5. Phân loại lỗi transient/permanent theo provider contract; không retry validation, authorization hoặc cancellation.
6. Chọn một retry owner cho mỗi dependency; đặt max attempts, exponential backoff, jitter, Retry-After và retry budget.
7. Trước mỗi retry, kiểm tra remaining deadline và ngân sách tối thiểu cho attempt kế tiếp.
8. Retry riêng stage lỗi; không chạy lại toàn bộ RAG pipeline nếu không cần.
9. Dùng idempotency cho tool side effect và ingestion mutation; không retry mù thao tác ghi.
10. Phối hợp circuit breaker, bulkhead, rate limiter và fallback an toàn.
11. Với streaming, đo TTFT, idle timeout và total deadline; không retry sau khi đã phát nội dung.
12. Ghi trace/metric theo stage và attempt; kiểm thử fault injection, số lần gọi và deadline tổng.

Giới hạn thời gian toàn luồng cùng retry có điều kiện giúp RAG duy trì khả năng phản hồi khi một dependency chậm hoặc gặp lỗi tạm thời. Deadline ngăn thời gian các stage cộng dồn vô hạn; retry có backoff giúp vượt qua lỗi thoáng qua mà không khuếch đại tải; idempotency bảo vệ các thao tác có side effect. Khi ba yếu tố này được thiết kế cùng nhau, hệ thống có thể dừng đúng lúc, thử lại đúng trường hợp và giữ chi phí trong giới hạn dự kiến.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): `spring.ai.openai.timeout`, `spring.ai.openai.max-retries` và các cấu hình provider.
- [Spring AI — Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html): khác biệt giữa Spring AI `RetryTemplate` và retry của provider SDK; exception transient/non-transient và backoff.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `WebClient`, HTTP client adapter và timeout của underlying client.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): max attempts, exception/result predicates, ignored exceptions và interval/backoff policy.
- [Resilience4j — TimeLimiter](https://resilience4j.readme.io/docs/timeout): giới hạn thời gian thực thi cho `Future`/`CompletionStage`; cần kết hợp với timeout ở transport để hủy I/O thực sự.
