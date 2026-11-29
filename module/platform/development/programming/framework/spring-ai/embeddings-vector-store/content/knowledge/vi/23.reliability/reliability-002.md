# Thử lại có giới hạn, giãn cách và tôn trọng hạn mức nhà cung cấp

Trong pipeline tạo embedding, lỗi mạng, timeout, quá tải tạm thời hoặc HTTP `429` có thể làm một batch ingestion thất bại dù dữ liệu đầu vào hợp lệ. Gửi lại ngay lập tức thường làm tình hình xấu hơn: nhiều worker cùng retry tạo thành đợt tải mới, tiếp tục chạm rate limit và làm tăng chi phí. Ngược lại, không retry khiến một lỗi thoáng qua làm gián đoạn toàn bộ quá trình nạp tài liệu.

Với **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, retry cần có giới hạn rõ ràng, khoảng chờ tăng dần, jitter để phân tán các lần gọi lại và cơ chế tôn trọng tín hiệu từ nhà cung cấp. Ứng dụng còn phải kiểm soát số request, số token, số request đồng thời và tổng thời gian xử lý. Retry đúng giúp phục hồi lỗi tạm thời; retry không chọn lọc có thể nhân số lần gọi, nhân chi phí và làm quá tải cả embedding provider lẫn vector database.

## 1. Retry giải quyết vấn đề gì?

`EmbeddingModel` gọi model hoặc dịch vụ embedding để chuyển text thành vector. `VectorStore` tiếp nhận document, tạo hoặc nhận embedding rồi ghi vector cùng metadata vào backend. Hai bước này phụ thuộc các hệ thống từ xa và có thể gặp lỗi khác nhau:

- Provider embedding tạm thời quá tải hoặc giới hạn tốc độ.
- Kết nối bị reset, DNS lỗi hoặc timeout khi chờ phản hồi.
- Vector database tạm thời không nhận ghi hoặc đang failover.
- Một batch có quá nhiều token, vượt giới hạn của model.
- Request sai cấu trúc, thiếu quyền hoặc hết quota.

Retry phù hợp với lỗi có khả năng tự hết sau một khoảng thời gian. Nó không sửa được lỗi dữ liệu, cấu hình, xác thực hoặc quota đã cạn. Vì vậy, trước khi cấu hình retry, cần phân loại lỗi và xác định thao tác có an toàn để thực hiện lại hay không.

## 2. Phân loại lỗi trước khi retry

Không nên retry mọi exception. Một quy tắc thực tế là retry lỗi tạm thời và trả lỗi ngay khi cần thay đổi request hoặc cấu hình.

| Lỗi | Retry? | Hành động |
|---|---|---|
| HTTP `429` do rate limit tạm thời | Có, có giới hạn | Tôn trọng `Retry-After`, giảm tốc độ và thêm jitter |
| HTTP `500`, `502`, `503`, `504` | Thường có | Exponential backoff; dừng khi hết retry budget |
| Lỗi kết nối, connection reset, DNS tạm thời | Có chọn lọc | Retry với giới hạn và timeout tổng |
| Timeout khi gọi provider | Có thể | Xác định request có thể đã được xử lý; bảo vệ tính idempotent và chi phí |
| HTTP `400` do input sai hoặc vượt giới hạn request | Không | Sửa dữ liệu, giảm batch hoặc điều chỉnh tham số |
| HTTP `401`, `403` | Không | Sửa API key, quyền hoặc cấu hình tài khoản |
| HTTP `404` do sai endpoint/model | Không | Sửa URL hoặc tên model |
| `insufficient_quota`, lỗi billing hoặc hard limit | Không | Xử lý quota/billing hoặc chuyển sang luồng vận hành phù hợp |
| Filter expression sai, dimensions không khớp | Không | Sửa schema hoặc cấu hình vector store |

Một HTTP `429` không phải lúc nào cũng có nghĩa giống nhau. Có thể đó là giới hạn tốc độ tạm thời, nhưng cũng có thể là quota hoặc billing đã cạn. Cần đọc error code/body và header thay vì chỉ kiểm tra status code. Tài liệu OpenAI phân biệt `slow_down` do tăng tốc request quá nhanh với lỗi quota cần xử lý riêng; các lỗi quota không được giải quyết bằng retry. [OpenAI: Rate limits](https://developers.openai.com/api/docs/guides/rate-limits) và [Error codes](https://developers.openai.com/api/docs/guides/error-codes).

Spring AI phân biệt `TransientAiException` — lỗi có thể thành công khi thử lại — và `NonTransientAiException` — lỗi không thể khắc phục bằng cách gửi lại cùng request. Các integration và provider có thể có cách ánh xạ HTTP exception khác nhau; hãy xem tài liệu của model starter đang dùng và không giả định mọi provider đều có cùng retry policy.

## 3. Exponential backoff

Exponential backoff tăng khoảng chờ sau mỗi lần thất bại. Thay vì gửi lại liên tục, ứng dụng đợi ngắn ở lần đầu rồi tăng dần thời gian chờ.

Một công thức cơ bản:

\[
delay_n = \min(delay_{max}, delay_0 \times multiplier^{n-1})
\]

Ví dụ với `delay0 = 500 ms`, `multiplier = 2` và `delayMax = 8 s`:

| Lần chờ | Khoảng chờ cơ sở |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5 trở đi | 8 s (đã chạm giới hạn) |

`maxAttempts` phải bao gồm lần gọi đầu tiên. Ví dụ `maxAttempts = 4` nghĩa là tối đa một lần gọi ban đầu và ba lần retry. Khi hết số lần thử, trả lỗi cho caller hoặc đưa job vào hàng đợi xử lý lại sau; không tiếp tục retry vô hạn.

Backoff cần có giới hạn tối đa để một lỗi kéo dài không tạo ra thời gian chờ không kiểm soát. Đồng thời cần giới hạn tổng thời gian của operation, vì một lần gọi có timeout 60 giây cộng nhiều lần retry có thể khiến request nghiệp vụ tồn tại quá lâu.

## 4. Jitter để tránh retry đồng loạt

Nếu nhiều worker cùng gặp lỗi tại một thời điểm, exponential backoff cố định có thể khiến tất cả retry đúng cùng một mốc. Hiện tượng này gọi là *thundering herd*: tải tăng đột ngột sau mỗi khoảng chờ và provider tiếp tục bị quá tải.

Jitter thêm một độ ngẫu nhiên vào khoảng chờ. Một cách phổ biến là *full jitter*:

\[
delay_n = random(0, \min(delay_{max}, delay_0 \times 2^{n-1}))
\]

Một cách khác là jitter quanh khoảng chờ cơ sở, chẳng hạn ngẫu nhiên trong khoảng 50% đến 100% của giá trị backoff. Cả hai đều phân tán thời điểm retry; chọn một cách nhất quán và đo hiệu quả theo tải thực tế.

Jitter không thay thế giới hạn số lần thử hoặc rate limiter. Nó chỉ giảm khả năng nhiều worker cùng gửi lại một lúc.

## 5. Tôn trọng `Retry-After`

Khi provider trả `Retry-After`, header này cho biết thời điểm tối thiểu nên chờ trước khi gửi request tiếp theo. Giá trị có thể biểu diễn số giây hoặc một HTTP date. Ứng dụng cần parse đúng định dạng mà provider hỗ trợ.

Quy tắc xử lý:

1. Nếu header hợp lệ, chờ ít nhất thời gian provider yêu cầu.
2. Có thể thêm một lượng jitter nhỏ sau mốc đó để các client không cùng thức dậy.
3. Nếu header không có hoặc không hợp lệ, dùng exponential backoff có jitter.
4. Nếu thời gian server yêu cầu vượt quá retry budget hoặc deadline của request, dừng operation hiện tại và đưa job vào hàng đợi trì hoãn; không retry sớm hơn chỉ vì ứng dụng đặt một `maxDelay` nhỏ hơn.
5. Không retry các lỗi quota/billing hoặc lỗi cần sửa request.

Ví dụ: backoff nội bộ tính ra 4 giây nhưng `Retry-After` là 12 giây, ứng dụng phải chờ ít nhất 12 giây. Nếu deadline còn 5 giây, hãy trả trạng thái có thể retry sau hoặc để worker xử lý lại; không gửi request sau 4 giây.

Tài liệu OpenAI yêu cầu coi `Retry-After` là thời gian chờ tối thiểu và thêm random delay nhỏ; khi không có header thì dùng exponential backoff cùng jitter. [OpenAI: Rate limits](https://developers.openai.com/api/docs/guides/rate-limits).

## 6. Retry budget và deadline tổng

Giới hạn retry nên có cả số lần thử lẫn thời gian tối đa:

- **Max attempts:** số lần gọi tối đa, gồm lần đầu.
- **Per-attempt timeout:** giới hạn thời gian cho mỗi lần gọi tới provider.
- **Operation deadline:** thời gian tối đa cho toàn bộ operation, bao gồm chờ backoff, rate limiter và mọi lần gọi.
- **Retry delay cap:** khoảng chờ backoff tối đa do ứng dụng tính; không được dùng để rút ngắn `Retry-After`.

Ví dụ một operation ingestion đồng bộ có deadline 20 giây, tối đa 4 lần gọi, mỗi lần timeout 5 giây. Nếu đã chờ backoff 8 giây và deadline chỉ còn 2 giây, không nên bắt đầu một lần gọi mới có thể kéo dài 5 giây.

Đối với ingestion lớn, không giữ HTTP request của người dùng mở trong nhiều phút để chờ provider phục hồi. Ghi job vào durable queue, trả job ID và để worker tiếp tục theo retry policy riêng. Hàng đợi phải có giới hạn dung lượng, tuổi tối đa của job và chính sách dead-letter khi hết retry budget.

## 7. Retry với Spring AI EmbeddingModel

Spring AI cung cấp `EmbeddingModel` với các cách gọi một văn bản hoặc một batch:

```java
float[] oneVector = embeddingModel.embed("Spring AI VectorStore");

List<float[]> vectors = embeddingModel.embed(List.of(
    "Tài liệu về bảo mật",
    "Tài liệu về lưu trữ vector",
    "Tài liệu về tìm kiếm ngữ nghĩa"
));
```

Batch embedding giúp giảm số request, nhưng tổng số token và kích thước batch vẫn phải nằm trong giới hạn của model/provider. Nếu batch vượt giới hạn, cần chia nhỏ; retry cùng batch quá lớn sẽ tiếp tục thất bại.

### Cấu hình retry của provider

Không có một property retry chung áp dụng giống nhau cho mọi `EmbeddingModel`. Ví dụ với Spring AI OpenAI 2.1.0, tài liệu mô tả OpenAI Java SDK tự retry request thất bại và cấu hình số retry bằng `spring.ai.openai.max-retries` (mặc định 3). Trong các integration dùng Spring AI `RetryTemplate`, prefix `spring.ai.retry` có các thuộc tính `max-attempts`, `backoff.initial-interval`, `backoff.multiplier`, `backoff.max-interval`, `on-client-errors`, `exclude-on-http-codes` và `on-http-codes`.

Đây là hai lớp cấu hình khác nhau. Không áp dụng `spring.ai.retry` cho OpenAI nếu phiên bản integration đang dùng đã chuyển sang SDK retry. Hãy kiểm tra đúng trang tài liệu provider và phiên bản BOM của dự án. [Spring AI: OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html).

Ví dụ cấu hình cho OpenAI SDK retry:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      max-retries: 3
      timeout: 20s
```

Ví dụ property cho các provider integration có sử dụng Spring AI retry mechanism:

```yaml
spring:
  ai:
    retry:
      max-attempts: 4
      backoff:
        initial-interval: 500ms
        multiplier: 2
        max-interval: 8s
      on-client-errors: false
```

Không chép cả hai cấu hình vào dự án mà chưa xác định integration nào thực sự sử dụng. Đặc biệt, không đặt retry ở SDK, Spring AI và service layer cùng lúc mà không tính tổng số HTTP attempt có thể phát sinh.

## 8. Dùng Resilience4j cho retry có chọn lọc

Khi cần chính sách retry ở tầng ứng dụng, Resilience4j cho phép cấu hình max attempts, interval function, exception predicate và danh sách exception bị bỏ qua. `maxAttempts` bao gồm lần gọi đầu tiên. [Resilience4j: Retry](https://resilience4j.readme.io/docs/retry).

Với Maven, thêm đúng các module cần dùng và quản lý version tập trung bằng BOM Resilience4j tương thích với Java/Spring Boot của dự án:

```xml
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-retry</artifactId>
</dependency>
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-ratelimiter</artifactId>
</dependency>
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-bulkhead</artifactId>
</dependency>
```

Nếu dùng Spring Boot annotations và auto-configuration, chọn starter `resilience4j-spring-boot3` hoặc module tương ứng với phiên bản Spring Boot; kiểm tra compatibility matrix trước khi thêm. Các ví dụ Java dưới đây dùng API decorator trực tiếp để thể hiện rõ từng boundary.

Ví dụ dưới đây minh họa retry một batch embedding khi Spring AI báo lỗi transient hoặc lỗi I/O. Khoảng chờ là exponential backoff có full jitter và được chặn ở 8 giây:

```java
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Supplier;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.web.client.ResourceAccessException;

import io.github.resilience4j.core.IntervalFunction;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

public class RetryingEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final Retry retry;

    public RetryingEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;

        IntervalFunction backoffWithFullJitter = attempt -> {
            long capMillis = Math.min(
                8_000L,
                500L * (1L << Math.min(attempt - 1, 4))
            );
            return ThreadLocalRandom.current().nextLong(capMillis + 1);
        };

        RetryConfig config = RetryConfig.custom()
            .maxAttempts(4) // Bao gồm lần gọi đầu tiên
            .intervalFunction(backoffWithFullJitter)
            .retryOnException(error ->
                error instanceof TransientAiException
                    || error instanceof ResourceAccessException
            )
            .ignoreExceptions(NonTransientAiException.class)
            .build();

        this.retry = Retry.of("embedding-provider", config);
    }

    public List<float[]> embed(List<String> texts) {
        Supplier<List<float[]>> operation =
            () -> embeddingModel.embed(texts);

        return Retry.decorateSupplier(retry, operation).get();
    }
}
```

Đây là ví dụ cho integration phát ra `TransientAiException` hoặc `ResourceAccessException`. Một số provider dùng SDK exception riêng hoặc tự retry ở transport layer; cần viết classifier theo exception thực tế của provider. Ví dụ này cũng chưa đọc `Retry-After`; nếu provider cung cấp header, hãy dùng retry handler có thể đọc response metadata để bảo đảm thời gian chờ tối thiểu. Không bọc thêm lớp retry bên ngoài nếu chưa vô hiệu hóa hoặc tính đến retry bên trong SDK.

## 9. Tránh nhân số lần gọi do retry lồng nhau

Giả sử một request đi qua ba lớp:

- SDK cho phép 3 lần retry ngoài lần gọi đầu tiên: tối đa 4 HTTP attempts.
- Service wrapper cho phép 4 attempts.
- Worker queue tự retry job 5 lần.

Nếu mỗi lớp retry độc lập, một job có thể phát sinh tối đa:

\[
4 \times 4 \times 5 = 80\ HTTP\ attempts
\]

Đây là lý do phải có một chủ sở hữu retry rõ ràng cho mỗi boundary. Có thể dùng retry nội bộ của SDK cho lỗi transport/provider, còn worker queue chỉ retry lại job sau khi service đã trả lỗi cuối cùng và hết retry budget. Hoặc tắt SDK retry để service layer quản lý toàn bộ; lựa chọn phụ thuộc khả năng đọc `Retry-After`, telemetry và semantics của SDK.

Ghi lại tổng số HTTP attempt thực tế, không chỉ số lần service method được gọi. Nếu SDK retry ngầm, metric ở service layer có thể chỉ thấy một lần gọi dù provider đã nhận nhiều request.

## 10. Tôn trọng rate limit theo request và token

Nhà cung cấp embedding có thể áp dụng nhiều hạn mức độc lập:

- **RPM:** số request trong một phút.
- **TPM:** số token được xử lý trong một phút.
- **Concurrent requests:** số request đang chạy đồng thời.
- **Daily/monthly quota:** hạn mức theo ngày hoặc kỳ thanh toán.
- **Per-model/project/organization limits:** phạm vi quota tùy nhà cung cấp.

Chạm bất kỳ hạn mức nào cũng có thể làm request bị từ chối. Ví dụ RPM còn dư nhưng một batch chứa quá nhiều token có thể vượt TPM; ngược lại, nhiều batch rất nhỏ có thể vượt RPM dù tổng token thấp.

Rate limiter ở ứng dụng nên kiểm soát ít nhất hai chiều:

1. Số request được gửi trong một khoảng thời gian.
2. Tổng token ước lượng được phép gửi trong cùng khoảng thời gian.

Đếm token trước khi gửi để chia batch hợp lý. Dùng giới hạn thấp hơn quota công bố một khoảng an toàn cho các workload khác cùng dùng project/account. Khi nhận rate-limit response, giảm tốc độ phát request thay vì chỉ tăng số lần retry.

OpenAI công bố rate limit theo RPM, TPM và các scope model/project/organization; giới hạn nào chạm trước sẽ quyết định request bị throttle. [OpenAI: Rate limits](https://developers.openai.com/api/docs/guides/rate-limits).

## 11. RateLimiter và bulkhead trong ứng dụng

Retry giải quyết lỗi sau khi một lần gọi thất bại. `RateLimiter` điều tiết tốc độ trước khi gọi; `Bulkhead` giới hạn số request đồng thời để tránh chiếm hết thread, connection hoặc tài nguyên của service.

Ví dụ cấu hình Resilience4j RateLimiter:

```java
import java.time.Duration;
import java.util.List;
import java.util.function.Supplier;

import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

RateLimiterConfig rateConfig = RateLimiterConfig.custom()
    .limitForPeriod(20)
    .limitRefreshPeriod(Duration.ofSeconds(1))
    .timeoutDuration(Duration.ofSeconds(2))
    .build();

RateLimiter limiter = RateLimiter.of("embedding-rpm-guard", rateConfig);

Supplier<List<float[]>> limitedCall = RateLimiter.decorateSupplier(
    limiter,
    () -> embeddingModel.embed(texts)
);

List<float[]> vectors = limitedCall.get();
```

Ví dụ trên giới hạn 20 lần cấp quyền trong mỗi chu kỳ một giây cho một instance RateLimiter. Đây không phải bộ đếm token và cũng không phải rate limiter phân tán. Nếu ứng dụng chạy nhiều pod, mỗi pod có limiter riêng thì tổng tốc độ có thể vượt quota chung. Khi đó cần chia quota cho từng pod hoặc dùng một token bucket/distributed limiter ở Redis hay gateway chung.

Bulkhead giới hạn concurrency:

```java
import java.time.Duration;
import java.util.concurrent.Callable;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
    .maxConcurrentCalls(8)
    .maxWaitDuration(Duration.ofMillis(200))
    .build();

Bulkhead bulkhead = Bulkhead.of("embedding-concurrency", bulkheadConfig);

Callable<List<float[]>> protectedCall = Bulkhead.decorateCallable(
    bulkhead,
    () -> embeddingModel.embed(texts)
);

List<float[]> result = protectedCall.call();
```

Giới hạn concurrency cần phù hợp với connection pool, latency, batch size và quota provider. Nếu bulkhead đầy, có thể từ chối nhanh hoặc đưa job vào queue bounded; không tạo queue vô hạn trong bộ nhớ.

Resilience4j cung cấp RateLimiter và hai loại Bulkhead (semaphore và fixed thread pool). Chúng là các cơ chế khác nhau và có thể kết hợp có chủ đích. [RateLimiter](https://resilience4j.readme.io/docs/ratelimiter), [Bulkhead](https://resilience4j.readme.io/docs/bulkhead).

## 12. Thiết kế queue để trì hoãn thay vì retry trên request thread

Với ingestion hàng nghìn hoặc hàng triệu chunk, không nên giữ worker chiếm thread trong thời gian chờ `Retry-After` dài. Một kiến trúc bền vững có thể dùng queue:

```mermaid
flowchart TD
    A[Discover documents] --> B[Bounded ingestion queue]
    B --> C[Token-aware batch planner]
    C --> D[Rate limiter + bulkhead]
    D --> E[Embedding provider]
    E -->|Success| F[Persist vectors]
    E -->|429 / transient| G[Calculate Retry-After / backoff]
    G --> H{Retry budget còn?}
    H -->|Có| I[Schedule job với nextAttemptAt]
    I --> B
    H -->|Không| J[Dead-letter / operator review]
    E -->|Permanent error| J
    F --> K[Mark batch complete]
```

Queue cần lưu tối thiểu job ID, source ID, batch ID, attempt count, next attempt time, input fingerprint và trạng thái. `nextAttemptAt` cho phép scheduler chỉ lấy job đã tới hạn thay vì worker ngủ giữ thread.

Một queue tốt cần có:

- Dung lượng tối đa và backpressure khi đầy.
- Số worker/concurrency giới hạn.
- Retry schedule và deadline riêng cho job.
- Dead-letter queue hoặc trạng thái `FAILED_FINAL`.
- Idempotency key để retry không tạo bản ghi trùng.
- Cơ chế ưu tiên/fairness để một tenant không chiếm hết quota.
- Cảnh báo khi backlog hoặc tuổi job vượt ngưỡng.

## 13. Idempotency và timeout không rõ kết quả

Timeout không luôn có nghĩa provider chưa xử lý request. Có thể provider đã nhận, tính embedding và tính phí nhưng response bị mất trên đường về. Nếu ứng dụng gửi lại, có thể phát sinh một lần tính toán và chi phí thứ hai.

Để giảm rủi ro:

- Tạo `batchId` ổn định từ source ID, revision, chunk IDs và embedding profile.
- Lưu trạng thái từng batch trước khi gọi provider.
- Lưu fingerprint input và kết quả embedding khi nhận thành công để không gọi lại nếu chỉ bước ghi database thất bại.
- Dùng idempotency key nếu API provider hỗ trợ rõ ràng; không tự gửi header tùy ý và giả định server sẽ deduplicate.
- Dùng ID chunk ổn định và `upsert` ở backend vector store nếu implementation hỗ trợ semantics đó.
- Không giả định `VectorStore.add()` luôn là upsert; hành vi ID trùng phụ thuộc backend.

Nên tách hai giai đoạn: tạo embedding và ghi vector. Nếu provider thành công nhưng vector database tạm lỗi, retry phần ghi vector bằng embedding đã lưu, không gọi lại provider. Nếu dùng `VectorStore.add(documents)` để thực hiện cả hai trong một lệnh, retry toàn bộ lệnh có thể tạo lại embedding; cần cân nhắc adapter hoặc pipeline riêng nếu muốn kiểm soát chính xác từng boundary.

## 14. Batch size và retry

Batch quá lớn có thể vượt token limit, payload limit hoặc timeout. Batch quá nhỏ có thể làm tăng RPM và overhead. Hãy chọn batch theo số token ước lượng, số document, kích thước request và thời gian xử lý.

Khi batch bị lỗi do input quá lớn (`400` hoặc lỗi token limit), không retry nguyên batch. Chia batch thành các phần nhỏ hơn, hoặc tách riêng document vượt giới hạn để xử lý theo chính sách dữ liệu. Khi provider trả `429`, giữ nguyên input và chờ theo rate-limit policy; việc chia batch có thể hữu ích để giảm TPM mỗi request nhưng không tự động giải quyết RPM.

Spring AI có `BatchingStrategy` để chia danh sách document thành các batch dựa trên token count nhằm phù hợp giới hạn model. Batching giúp sử dụng API rate limit hiệu quả hơn và giảm lỗi do context/token limit. [Spring AI: Batching and Schema Initialization](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/batching.html).

## 15. Kết hợp retry, circuit breaker, timeout và bulkhead

Các pattern phục hồi xử lý các tình huống khác nhau:

| Cơ chế | Mục tiêu | Khi kích hoạt |
|---|---|---|
| Retry | Thử lại lỗi transient | Một lần gọi thất bại nhưng có khả năng phục hồi |
| Exponential backoff + jitter | Giảm áp lực và phân tán lần gọi lại | Giữa các lần retry |
| Rate limiter | Tuân thủ quota | Trước khi phát request |
| Bulkhead | Giới hạn concurrency | Khi nhiều request cùng chạy |
| Circuit breaker | Ngừng gọi dependency đang lỗi liên tục | Tỷ lệ lỗi vượt ngưỡng |
| Timeout/deadline | Giới hạn thời gian chờ | Mỗi attempt và toàn operation |
| Queue/backpressure | Hấp thụ tải vượt khả năng xử lý | Khi ingestion tăng đột biến hoặc provider tạm giảm capacity |

Không phải request nào cũng cần tất cả pattern. Với tác vụ đồng bộ ngắn, retry nhỏ và timeout có thể đủ. Với ingestion nền, queue, rate limiter, retry budget và dead-letter thường quan trọng hơn.

Thứ tự decorator cũng ảnh hưởng cách thống kê lỗi. Nếu circuit breaker bọc ngoài retry, nó thường quan sát kết quả cuối của một operation logic; nếu nằm trong retry, nó có thể ghi nhận từng attempt. Chọn thứ tự dựa trên ý nghĩa metric mong muốn và kiểm tra bằng test, không xếp decorator theo cảm tính.

## 16. Theo dõi retry và rate limit

Không chỉ ghi log “retrying”. Cần đo các metric giúp biết retry đang phục hồi lỗi hay đang khuếch đại tải:

| Metric | Ý nghĩa |
|---|---|
| `embedding_requests_total` | Số request embedding đã gửi |
| `embedding_retries_total` | Số lần retry theo provider, status và exception class |
| `embedding_retry_exhausted_total` | Số operation hết retry budget |
| `embedding_rate_limited_total` | Số phản hồi `429`/throttle |
| `embedding_retry_delay_seconds` | Thời gian chờ thực tế giữa các attempt |
| `embedding_tokens_requested_total` | Token ước lượng hoặc token usage từ provider |
| `embedding_batch_size` | Số document/token mỗi batch |
| `embedding_in_flight` | Số request đang chạy đồng thời |
| `ingestion_queue_depth` | Số job đang chờ |
| `ingestion_oldest_job_age_seconds` | Tuổi job cũ nhất trong queue |
| `embedding_cost_estimate` | Chi phí ước lượng theo model/provider |

Log cần có provider, model, batch ID, attempt, HTTP status/error code, delay được chọn và thời gian còn lại của deadline. Không ghi API key, nội dung nhạy cảm hoặc toàn bộ document text vào log.

Phân biệt số lần gọi ở service layer với số HTTP attempt thật của SDK. Nếu SDK có retry nội bộ, chỉ đếm method invocation sẽ đánh giá thấp tải và chi phí thực.

## 17. Kiểm thử retry policy

Retry policy cần được kiểm thử bằng fake provider hoặc mock transport để không phụ thuộc vào quota thật và không phát sinh chi phí API.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Thành công ngay lần đầu | Một request, không có delay |
| Một lần `503`, sau đó thành công | Retry theo backoff, operation hoàn tất |
| `429` có `Retry-After` | Không retry trước thời gian server yêu cầu |
| `429` quota/billing error | Không retry; trả lỗi cuối hoặc chuyển operator workflow |
| `400` input/token limit | Không retry nguyên request; sửa hoặc chia batch |
| `401`/`403` | Không retry |
| Lỗi transient liên tục | Dừng sau `maxAttempts` hoặc deadline |
| Retry-After dài hơn deadline | Defer job hoặc trả lỗi; không gửi sớm |
| Nhiều worker cùng lỗi | Jitter làm phân tán thời điểm retry |
| Timeout sau khi provider có thể đã xử lý | Dedupe theo batch/input fingerprint; không tạo vector duplicate |
| Provider thành công, vector DB lỗi | Retry ghi vector bằng embedding đã lưu, không gọi provider lại |
| Queue đầy | Backpressure hoặc từ chối có kiểm soát, không tăng queue vô hạn |
| Nhiều pod dùng chung quota | Rate limiter phân tán giữ tổng tốc độ trong giới hạn |

Test cần xác nhận số lần HTTP attempt thực tế, tổng thời gian operation, delay và trạng thái batch/manifest. Với `Retry-After`, dùng clock giả hoặc scheduler kiểm thử để không phải chờ thời gian thật.

## 18. Checklist triển khai

Trước khi bật retry trong production, xác nhận:

- [ ] Đã phân loại lỗi transient và permanent theo provider.
- [ ] `maxAttempts` bao gồm lần đầu và có giới hạn.
- [ ] Backoff có multiplier, max delay và jitter.
- [ ] `Retry-After` được tôn trọng như thời gian chờ tối thiểu.
- [ ] Có deadline tổng ngoài timeout của từng attempt.
- [ ] Không có nhiều tầng retry nhân số HTTP request ngoài dự kiến.
- [ ] RPM, TPM, concurrency và quota được kiểm soát.
- [ ] Batch size tuân thủ token/context limit của model.
- [ ] Queue có giới hạn, backpressure và dead-letter.
- [ ] Batch/chunk ID ổn định; thao tác ghi có semantics idempotent phù hợp.
- [ ] Embedding result được giữ lại khi bước ghi vector thất bại.
- [ ] Metric và log phân biệt provider, model, error code, attempt và delay.
- [ ] Đã test `429`, `Retry-After`, timeout, `5xx`, lỗi quota và retry exhaustion.

## 19. Kết luận

Retry đáng tin cậy bắt đầu từ việc phân loại lỗi. Chỉ retry lỗi transient, giới hạn số lần và tổng thời gian, dùng exponential backoff có jitter, đồng thời tôn trọng `Retry-After` của provider. Rate limiter phải xét cả request và token; bulkhead và queue bounded giúp giới hạn tải đồng thời. Với Spring AI, kiểm tra retry policy của đúng model starter: OpenAI 2.1.0 sử dụng retry của SDK với `spring.ai.openai.max-retries`, trong khi một số integration khác dùng `spring.ai.retry`. Tránh retry lồng nhau, bảo vệ idempotency và tách bước embedding khỏi bước ghi vector để không tính lại embedding khi chỉ database gặp lỗi. Khi các giới hạn này được đo và kiểm thử, pipeline có thể phục hồi lỗi tạm thời mà vẫn tôn trọng hạn mức và chi phí nhà cung cấp.

## Tài liệu tham khảo chính thức

- [Spring AI OpenAI Embeddings — Retry and connection properties](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI EmbeddingModel API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)
- [Spring AI Batching Strategy](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/batching.html)
- [Spring AI TransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/TransientAiException.html)
- [Spring AI NonTransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/NonTransientAiException.html)
- [Resilience4j Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j RateLimiter](https://resilience4j.readme.io/docs/ratelimiter)
- [Resilience4j Bulkhead](https://resilience4j.readme.io/docs/bulkhead)
- [OpenAI Rate Limits](https://developers.openai.com/api/docs/guides/rate-limits)
- [OpenAI Error Codes](https://developers.openai.com/api/docs/guides/error-codes)
