# Thiết lập hạn mức, thời gian chờ và giới hạn đồng thời

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt request rate limit, token quota, concurrency limit và giới hạn của provider.
- Thiết lập giới hạn đầu vào, số token đầu ra và ngân sách sử dụng cho từng tenant.
- Cấu hình timeout cho việc lấy connection, kết nối, chờ response và toàn bộ request.
- Giới hạn số request AI đang chạy đồng thời bằng bulkhead hoặc semaphore.
- Quản lý quota và concurrency khi ứng dụng chạy nhiều replica.
- Kiểm soát streaming, cancellation, retry và backpressure để tránh tiêu tốn tài nguyên quá mức.
- Theo dõi metrics và kiểm thử tải để điều chỉnh giới hạn theo năng lực thực tế.

## 1. Vì sao cần hạn mức và timeout?

Một request đến `ChatModel` hoặc `ChatClient` có thể tiêu thụ nhiều loại tài nguyên: kết nối HTTP, socket, thread hoặc event loop, bộ nhớ để giữ prompt và response, token đầu vào/đầu ra, quota của provider và thời gian chờ. Một request streaming có thể giữ kết nối trong suốt thời gian model sinh nội dung.

Nếu không có giới hạn, một client có thể gửi quá nhiều request, một prompt quá dài có thể làm tăng chi phí, hoặc nhiều stream kéo dài có thể chiếm hết năng lực xử lý. Nếu không có timeout, request có thể giữ tài nguyên trong lúc provider hoặc mạng bị treo.

Ứng dụng Spring AI nên kiểm soát ít nhất bốn khía cạnh:

1. **Hạn mức sử dụng:** số request và token được phép tiêu thụ theo user, tenant hoặc thời gian.
2. **Giới hạn từng request:** kích thước input, context và output token.
3. **Concurrency:** số request hoặc stream đang được xử lý cùng lúc.
4. **Thời gian:** thời gian chờ connection, provider response, khoảng im lặng của stream và deadline tổng.

Các giới hạn ở tầng ứng dụng bổ sung cho quota của provider, không thay thế quota đó. Provider vẫn có thể trả rate limit hoặc từ chối request khi tài khoản, model hay vùng triển khai đã đạt giới hạn.

## 2. Phân biệt rate limit, token quota và concurrency limit

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Giới hạn điều gì? | Ví dụ |
| --- | --- | --- |
| Rate limit | Số request trong một khoảng thời gian. | Một tenant tối đa 60 request mỗi phút. |
| Token quota | Lượng token được phép sử dụng trong một khoảng thời gian hoặc ngân sách. | Một tenant tối đa 500.000 token mỗi ngày. |
| Concurrency limit | Số request đang chạy đồng thời tại một thời điểm. | Tối đa 20 request AI đang xử lý. |

Rate limit bảo vệ khỏi burst request. Token quota kiểm soát mức tiêu thụ và chi phí. Concurrency limit bảo vệ tài nguyên đang được sử dụng và năng lực xử lý đồng thời.

Một tenant có thể nằm dưới rate limit nhưng vẫn vượt concurrency nếu các request rất dài. Ngược lại, một tenant có thể gửi request tuần tự nhưng tiêu thụ quá nhiều token trong ngày. Vì vậy, một hệ thống production thường cần phối hợp cả ba.

## 3. Thiết lập giới hạn đầu vào và đầu ra

Trước khi gọi model, ứng dụng nên kiểm tra:

- Kích thước request HTTP và số byte của file đính kèm.
- Số ký tự hoặc số phần tử trong message/history.
- Số token ước tính của prompt, system instruction, tool schema và context truy xuất.
- Số token tối đa dành cho output.
- Tổng ngân sách token dự kiến của request.
- Khả năng hỗ trợ context window của model đã chọn.

Không dùng số ký tự làm đại diện chính xác cho số token. Tỷ lệ ký tự/token thay đổi theo ngôn ngữ, mã nguồn, JSON và nội dung đa phương thức. Với tiếng Việt, tiếng Anh, code và hình ảnh, mức tiêu thụ token có thể khác nhau đáng kể.

Nên dùng tokenizer hoặc bộ đếm token phù hợp với model/provider khi có thể. Nếu chỉ có ước lượng, hãy áp dụng biên an toàn và kiểm tra giới hạn thực tế trước khi gửi. Nội dung RAG, lịch sử hội thoại, system prompt và schema tool đều phải được tính vào ngân sách context.

Đặt giới hạn output token bằng options được provider/model hỗ trợ. Tên field và cách cấu hình có thể khác giữa các starter và phiên bản Spring AI; xác minh option cụ thể thay vì giả định mọi model đều hỗ trợ cùng tham số. Không chỉ yêu cầu model “trả lời ngắn” trong prompt rồi xem đó là giới hạn kỹ thuật.

## 4. Cấu hình hạn mức trong Spring Boot

Có thể gom các giới hạn do ứng dụng sở hữu vào `@ConfigurationProperties` để validate và quản lý tập trung:

```java
import java.time.Duration;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.ai.limits")
public record AiLimitsProperties(
        @Positive int maxConcurrentRequests,
        @Positive int requestsPerMinute,
        @Positive int maxEstimatedInputTokens,
        @Positive int maxOutputTokens,
        @Positive long dailyTokenQuota,
        @NotNull Duration requestDeadline,
        @NotNull Duration streamIdleTimeout) {

    public AiLimitsProperties {
        if (requestDeadline == null || requestDeadline.isNegative()
                || requestDeadline.isZero()) {
            throw new IllegalArgumentException("requestDeadline phải lớn hơn 0");
        }
        if (streamIdleTimeout == null || streamIdleTimeout.isNegative()
                || streamIdleTimeout.isZero()) {
            throw new IllegalArgumentException("streamIdleTimeout phải lớn hơn 0");
        }
    }
}
```

Đăng ký properties bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(AiLimitsProperties.class)`. Cần có dependency validation tương ứng để các annotation `@Positive` và `@NotNull` được áp dụng. Các kiểm tra trong constructor minh họa thêm điều kiện duration phải dương.

Ví dụ cấu hình:

```yaml
app:
  ai:
    limits:
      max-concurrent-requests: 24
      requests-per-minute: 120
      max-estimated-input-tokens: 12000
      max-output-tokens: 1500
      daily-token-quota: 500000
      request-deadline: 60s
      stream-idle-timeout: 15s
```

Namespace `app.ai.limits` là cấu hình do ứng dụng tự định nghĩa, không phải property chuẩn áp dụng cho mọi Spring AI provider. Những con số trên chỉ là ví dụ khởi đầu; cần điều chỉnh theo model, quota, chi phí, số replica và tải đã đo.

Không để client gửi các giới hạn này trong request body để tự nâng quota. Có thể có policy khác nhau theo tenant, nhưng server phải lấy policy từ cấu hình hoặc kho dữ liệu được bảo vệ.

## 5. Hạn mức theo user, tenant và model

Giới hạn toàn ứng dụng có thể không đủ nếu nhiều tenant cùng dùng chung dịch vụ. Nên xác định quota theo một hoặc nhiều chiều:

- User: ngăn một tài khoản sử dụng quá mức.
- Tenant/organization: kiểm soát ngân sách của tổ chức.
- Model/provider: tuân thủ quota riêng của từng deployment.
- Tác vụ: tác vụ phân tích dài có thể có ngân sách khác câu trả lời ngắn.
- Thời gian: theo phút, giờ, ngày hoặc chu kỳ billing.

Tenant ID phải lấy từ security context hoặc nguồn server đã xác thực. Không tin tenant ID do prompt hoặc model output cung cấp.

Nếu có quota theo tenant và quota theo provider, request phải thỏa cả hai. Khi tenant còn ngân sách nhưng provider đã đạt giới hạn, request vẫn có thể bị từ chối hoặc xếp hàng. Ngược lại, provider còn quota không có nghĩa tenant được phép sử dụng vượt ngân sách của mình.

## 6. Quản lý token budget bằng reservation

Token quota khó quản lý chính xác trước khi model trả kết quả vì output token chưa biết trước. Một cách tiếp cận là reserve ngân sách trước request, sau đó đối soát usage thực tế:

1. Ước tính input token từ prompt, history, context và tool schema.
2. Reserve input estimate cộng với output token cap cho tenant.
3. Nếu không đủ quota, từ chối trước khi gọi provider.
4. Khi response hoàn tất, lấy usage thực tế từ metadata nếu provider trả.
5. Đối soát reservation với usage thực tế và hoàn lại phần chưa dùng.
6. Nếu request lỗi hoặc bị hủy, áp dụng quy tắc release/charge theo usage provider đã ghi nhận.

Với streaming, usage có thể chỉ xuất hiện ở metadata cuối hoặc không được adapter cung cấp đầy đủ. Khi đó cần giữ reservation cho đến khi biết kết quả, dùng ước lượng bảo thủ hoặc đối soát từ báo cáo usage của provider. Không giả định mọi chunk đều chứa usage.

Reservation phải có ID và trạng thái để tránh trừ quota hai lần khi retry, callback lặp hoặc request bị hủy. Cần timeout và cleanup cho reservation bị bỏ dở.

Ví dụ hợp đồng service quota do ứng dụng định nghĩa:

```java
import java.util.Optional;

import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Mono;

public interface ModelGateway {
    Mono<ChatResponse> call(Prompt prompt, long outputTokenCap);
}

public interface UsageExtractor {
    Optional<Long> totalTokens(ChatResponse response);
}

public interface TokenQuotaService {

    QuotaReservation reserve(
            String tenantId,
            long estimatedInputTokens,
            long reservedOutputTokens);

    void settle(QuotaReservation reservation, long actualTokens);

    void release(QuotaReservation reservation);
}

public record QuotaReservation(
        String reservationId,
        String tenantId,
        long reservedTokens) {
}
```

Đây là interface minh họa cho policy ứng dụng, không phải API của Spring AI. Phần triển khai cần cập nhật quota nguyên tử để hai request đồng thời không cùng đọc một số dư rồi cùng vượt giới hạn.

Luồng gọi đồng bộ có thể dùng reservation như sau. `UsageExtractor` là adapter do ứng dụng định nghĩa để lấy usage từ metadata response theo provider đang dùng:

```java
public Mono<ChatResponse> callWithQuota(
        String tenantId,
        Prompt prompt,
        long estimatedInputTokens,
        long outputTokenCap) {

    QuotaReservation reservation = quotaService.reserve(
            tenantId, estimatedInputTokens, outputTokenCap);

    return modelGateway.call(prompt, outputTokenCap)
            .doOnSuccess(response -> {
                long actualTokens = usageExtractor.totalTokens(response)
                        .orElse(reservation.reservedTokens());
                quotaService.settle(reservation, actualTokens);
            })
            .doOnError(error -> quotaService.release(reservation))
            .doOnCancel(() -> quotaService.release(reservation));
}
```

Đoạn mã giả định `modelGateway.call(...)` trả `Mono<ChatResponse>` và `quotaService`, `usageExtractor`, `modelGateway` được inject. Với API đồng bộ, có thể bọc kết quả vào `Mono` hoặc dùng workflow tương đương. Nếu provider đã tính phí cho một request lỗi, không release toàn bộ reservation một cách mù quáng; cần đối soát theo usage/billing mà provider cung cấp. Với streaming, settlement thường diễn ra ở terminal event hoặc qua usage reporting riêng.

## 7. Rate limit theo request

Rate limiter kiểm soát tốc độ request trong một khoảng thời gian. Các thuật toán thường gặp:

| Thuật toán | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Fixed window | Đếm request trong từng cửa sổ cố định. | Đơn giản, dễ triển khai; có thể tạo burst ở ranh giới hai cửa sổ. |
| Sliding window | Tính request trong cửa sổ trượt. | Giới hạn mượt hơn, cần lưu trạng thái nhiều hơn. |
| Token bucket | Token được nạp theo tốc độ; request tiêu thụ token. | Cho phép burst có giới hạn trong khi giữ tốc độ trung bình. |
| Leaky bucket | Xử lý request theo tốc độ thoát tương đối ổn định. | Làm phẳng burst và điều tiết tải. |

Có thể dùng Spring Cloud Gateway, Redis-backed limiter hoặc thư viện resilience phù hợp. Nếu nhiều instance ứng dụng cùng phục vụ một tenant, limiter trong bộ nhớ của từng instance không tạo ra quota toàn hệ thống.

Phản hồi khi vượt rate limit nên có mã ổn định và thời điểm có thể thử lại nếu xác định được. Với HTTP API, có thể dùng `429 Too Many Requests` và `Retry-After` khi phù hợp. Không trả nội dung lỗi nội bộ hoặc thông tin quota của tenant khác.

## 8. Giới hạn concurrency bằng bulkhead

Concurrency limit kiểm soát số request đang giữ tài nguyên xử lý. Với một service reactive, có thể dùng `Semaphore` để giới hạn số stream đang hoạt động:

```java
import java.util.concurrent.Semaphore;

import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

@Component
public class AiConcurrencyLimiter {

    private final Semaphore permits;
    private final StreamingGateway gateway;

    public AiConcurrencyLimiter(
            AiLimitsProperties limits,
            StreamingGateway gateway) {
        this.permits = new Semaphore(limits.maxConcurrentRequests());
        this.gateway = gateway;
    }

    public Flux<String> stream(String prompt) {
        return Flux.defer(() -> {
            if (!permits.tryAcquire()) {
                return Flux.error(new AiCapacityExceededException());
            }

            return Flux.defer(() -> gateway.stream(prompt))
                    .doFinally(signal -> permits.release());
        });
    }
}
```

Các kiểu `StreamingGateway` và `AiCapacityExceededException` là hợp đồng riêng của ứng dụng; ví dụ có thể khai báo chúng như sau:

```java
public interface StreamingGateway {
    Flux<String> stream(String prompt);
}

public final class AiCapacityExceededException extends RuntimeException {
    public AiCapacityExceededException() {
        super("AI concurrency limit reached");
    }
}
```

`doFinally` chạy khi publisher complete, error hoặc bị cancel, nhờ đó permit được trả lại trong các đường kết thúc thông thường. `Flux.defer` đảm bảo permit chỉ được lấy khi có subscription và publisher upstream được tạo sau khi đã lấy permit. `AiCapacityExceededException` là exception do ứng dụng định nghĩa và cần được ánh xạ thành response phù hợp.

Semaphore trong ví dụ chỉ giới hạn concurrency bên trong một JVM. Nó không phải distributed limiter. Khi ứng dụng chạy nhiều replica, tổng số request có thể lên tới số replica nhân với permit mỗi replica. Dùng giới hạn ở gateway hoặc một cơ chế distributed atomic nếu cần quota toàn cụm.

Không dùng `new Semaphore(...)` trong mỗi request; semaphore phải là thành phần dùng chung có vòng đời rõ ràng. Nếu cần fairness hoặc chờ permit thay vì từ chối ngay, hãy xác định giới hạn hàng đợi và thời gian chờ permit để tránh tạo backlog vô hạn.

## 9. Giới hạn concurrency riêng theo tenant hoặc model

Một limiter toàn cục bảo vệ tổng năng lực nhưng có thể để một tenant chiếm hết slot. Có thể áp dụng nhiều lớp giới hạn:

1. Giới hạn tổng số request của instance.
2. Giới hạn request đồng thời theo tenant.
3. Giới hạn request theo provider/model.
4. Giới hạn riêng cho streaming hoặc tác vụ dài.

Mỗi request phải lấy permit ở tất cả lớp bắt buộc và trả permit trong mọi đường kết thúc. Tránh tạo map semaphore không giới hạn theo tenant ID vì số tenant có thể tăng liên tục; cần cache có eviction hoặc limiter tập trung.

Với model/provider có quota riêng, giới hạn theo route giúp tránh một model bị quá tải trong khi model khác còn năng lực. Tuy nhiên, không tự động chuyển request sang model khác nếu route thay thế không đáp ứng chính sách dữ liệu, capability hoặc ngân sách.

## 10. Cấu hình timeout theo từng lớp

Không có một timeout duy nhất bao phủ mọi giai đoạn. Cần xác định rõ timeout áp dụng ở đâu:

| Timeout | Phạm vi | Khi hết hạn |
| --- | --- | --- |
| Pool acquire timeout | Chờ lấy connection rảnh từ pool. | Từ chối request nếu không lấy được connection đúng hạn. |
| Connect timeout | Thiết lập kết nối TCP/TLS đến provider. | Dừng lần kết nối đang chờ. |
| Response/read timeout | Chờ response hoặc dữ liệu tiếp theo theo semantics của transport. | Hủy hoặc kết thúc lần gọi theo client configuration. |
| Stream idle timeout | Khoảng thời gian không có chunk mới. | Dừng stream im lặng. |
| Request deadline | Tổng thời gian cho toàn bộ request AI. | Hủy workflow khi vượt deadline. |
| Queue/permit wait timeout | Chờ được phép vào xử lý. | Từ chối hoặc báo quá tải. |

Timeout ở HTTP client có thể khác nhau giữa `RestClient`, `WebClient`, Reactor Netty và SDK riêng. Hãy cấu hình ở đúng transport mà provider integration thực sự sử dụng. Đặt timeout quá ngắn có thể hủy các request hợp lệ có prompt dài hoặc model cần thời gian sinh output.

Ví dụ khi provider integration cho phép tùy biến Reactor Netty `WebClient`:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider pool = ConnectionProvider.builder("ai-provider")
        .maxConnections(50)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .build();

HttpClient httpClient = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
        .responseTimeout(Duration.ofSeconds(45));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .build();
```

Đây là cấu hình transport minh họa, không phải cấu hình chung cho mọi provider starter. Chỉ dùng khi provider integration có điểm mở rộng nhận `WebClient` hoặc `WebClient.Builder`; nếu starter dùng transport khác, hãy cấu hình theo cơ chế được integration hỗ trợ. Pool được tạo thủ công phải được dispose khi ứng dụng shutdown. Các giá trị 50 connection, 2 giây acquire, 3 giây connect và 45 giây response chỉ là ví dụ, cần hiệu chỉnh bằng tải thực tế.

## 11. Phân biệt idle timeout và deadline tổng

Với `Flux`, `timeout(Duration)` thường giới hạn khoảng thời gian chờ tín hiệu kế tiếp. Mỗi chunk mới có thể làm mới khoảng chờ. Đây là cách phát hiện stream im lặng, không phải giới hạn tổng thời gian từ đầu đến cuối.

Ví dụ áp dụng idle timeout:

```java
Flux<String> stream = gateway.stream(prompt)
        .timeout(limits.streamIdleTimeout());
```

Nếu model phát một chunk mỗi 10 giây và idle timeout là 15 giây, stream có thể chạy lâu hơn nhiều so với 15 giây. Vì vậy, request cần thêm deadline tổng.

Với một publisher reactive, có thể dùng publisher deadline làm tín hiệu kết thúc lỗi:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<String> withDeadline(
        Flux<String> source,
        Duration idleTimeout,
        Duration totalDeadline) {

    return source
            .timeout(idleTimeout)
            .takeUntilOther(Mono.delay(totalDeadline)
                    .then(Mono.error(new TimeoutException("AI request deadline exceeded"))));
}
```

Ở đây `timeout(idleTimeout)` phát lỗi nếu stream im lặng quá lâu; publisher truyền vào `takeUntilOther` phát lỗi sau deadline tổng. Khi source kết thúc trước, publisher deadline được hủy. Cần kiểm thử cả hai trường hợp: stream im lặng và stream vẫn phát chunk nhưng vượt tổng thời gian.

Với lời gọi đồng bộ trả `Mono` hoặc một response đơn, có thể dùng timeout tổng trên publisher phù hợp. Với HTTP request đồng bộ, cấu hình response timeout ở transport vẫn cần thiết. Deadline nghiệp vụ nên bao gồm cả thời gian chờ quota/permit, retry và provider call, không chỉ thời gian model đang sinh.

## 12. Timeout và cancellation trong streaming

Khi timeout tổng hoặc client hủy stream, subscription cần được cancel để upstream có cơ hội đóng response body và giải phóng connection. Cancellation ở Reactor không bảo đảm mọi provider dừng computation ngay lập tức, nhưng ứng dụng phải truyền cancellation qua adapter và transport.

Nên kiểm tra:

- Client đóng kết nối thì subscription server có bị hủy không?
- Khi subscription bị hủy, HTTP response body hoặc SDK stream có được đóng không?
- Permit concurrency có được trả lại không?
- Token reservation có được đối soát hoặc release không?
- Metrics có phân biệt cancellation của client với timeout và provider failure không?

Với stream SSE, nếu response đã bắt đầu gửi, server thường không thể đổi HTTP status khi timeout xảy ra. Hãy định nghĩa event lỗi có mã an toàn nếu sản phẩm cần thông báo timeout cho client. Không tiếp tục stream vô hạn sau khi client đã rời đi.

## 13. Retry phải nằm trong deadline và quota

Retry có thể cải thiện độ tin cậy trước lỗi tạm thời, nhưng mỗi lần thử có thể tiêu thụ request quota, token và thời gian. Một policy cần xác định:

- Loại lỗi được retry.
- Số lần thử tối đa.
- Backoff, jitter và `Retry-After`.
- Tổng deadline bao gồm mọi lần thử.
- Cách tính quota cho lần thử thất bại.
- Điều kiện dừng khi client cancel.
- Không retry tự động sau khi đã phát partial output nếu không có protocol reset rõ ràng.

Không retry lỗi xác thực, model không tồn tại, option không hỗ trợ hoặc request vượt giới hạn cố định. Không retry cancellation do người dùng. Tránh cấu hình retry ở cả gateway, service và HTTP client mà không tính tổng attempts.

## 14. Phối hợp với quota của provider

Provider thường áp dụng các giới hạn riêng như requests per minute, tokens per minute, concurrent requests, context window hoặc file size. Những giới hạn này có thể khác theo model, project, region và cấp tài khoản.

Khi triển khai:

1. Đọc quota của provider cho model và project thực tế.
2. Đặt limiter nội bộ thấp hơn hoặc bằng mức vận hành an toàn, có tính đến nhiều replica.
3. Theo dõi response rate limit và `Retry-After`.
4. Không để mọi instance tự retry đồng loạt sau một thời điểm cố định.
5. Có backoff kèm jitter và circuit breaker khi provider suy giảm.
6. Tách quota của tenant khỏi quota upstream để tránh một tenant tiêu thụ toàn bộ ngân sách.

Nếu provider trả usage cuối cùng, đối soát với reservation nội bộ. Nếu provider không trả usage cho streaming, sử dụng estimate hoặc dữ liệu billing/usage reporting theo khả năng tích hợp.

## 15. Triển khai nhiều replica

Một semaphore hoặc token bucket trong bộ nhớ chỉ biết trạng thái của một process. Ví dụ, nếu có 4 replica và mỗi replica cho phép 20 request đồng thời, hệ thống có thể gửi tối đa khoảng 80 request cùng lúc đến provider, chưa kể các client khác dùng chung project.

Để áp dụng giới hạn toàn cụm, có thể:

- Đặt rate limiter ở API gateway dùng chung.
- Dùng Redis với thao tác atomic/Lua script cho token bucket hoặc quota counter.
- Dùng distributed semaphore/lease có TTL để quản lý concurrency.
- Phân bổ quota tĩnh cho từng replica và điều chỉnh theo số replica đang chạy.
- Dùng provider gateway nội bộ để gom quota và định tuyến tập trung.

Distributed limiter cần xử lý crash của instance và permit bị giữ. Với concurrency permit, lease nên có TTL, heartbeat hoặc cơ chế release an toàn. TTL quá ngắn có thể làm permit được cấp lại khi request cũ vẫn chạy; TTL quá dài có thể giữ chỗ sau khi instance chết.

Autoscaling làm thay đổi số replica và tổng concurrency. Nếu dùng quota phân bổ theo instance, cần cập nhật allocation khi scale out/in. Với quota toàn tenant, một bộ đếm atomic dùng chung thường dễ giữ tính nhất quán hơn.

## 16. Quan sát hạn mức và timeout

Theo dõi metrics theo tenant class, provider và model, nhưng tránh đưa ID cá nhân hoặc prompt vào label có cardinality cao.

| Metric | Điều cần quan sát |
| --- | --- |
| Request rate | Số request theo thời gian và tỷ lệ bị rate limit. |
| Token usage | Input/output token thực tế, estimate và quota còn lại. |
| Active concurrency | Số request/stream đang chạy so với giới hạn. |
| Rejected by limiter | Số request bị từ chối do hết permit hoặc quota. |
| Queue/permit wait | Thời gian chờ được phép xử lý. |
| Pool acquire latency | Thời gian chờ connection. |
| Connect latency | Thời gian thiết lập kết nối. |
| Provider latency | Thời gian chờ response hoặc chunk đầu. |
| Stream idle timeout | Số stream bị dừng do không có chunk. |
| Request deadline exceeded | Số request vượt tổng deadline. |
| Cancellation | Số stream bị client hủy và thời điểm hủy. |
| Provider 429/5xx | Tình trạng quota và độ sẵn sàng upstream. |

Log nên có correlation ID, route/model, loại giới hạn bị chạm và policy version. Không ghi API key, authorization header hoặc toàn bộ prompt. Nếu cần điều tra quota tenant, dùng ID nội bộ trong log có phân quyền thay vì metric label.

## 17. Kiểm thử hạn mức, timeout và concurrency

Kiểm thử nên bao gồm:

- Input vượt byte limit, context token limit hoặc output token cap.
- Request rate vượt quota trong cửa sổ thời gian.
- Token reservation thành công, thất bại, settle và release.
- Hai request đồng thời tranh chấp quota để xác minh cập nhật atomic.
- Concurrency đạt giới hạn và request kế tiếp bị từ chối hoặc xếp hàng đúng policy.
- Permit được trả khi stream complete, error và cancel.
- Pool acquire, connect và response timeout.
- Stream idle timeout và deadline tổng.
- Client cancellation truyền đến upstream.
- Nhiều replica cùng chia sẻ quota hoặc concurrency limiter.
- Retry không vượt tổng deadline và không làm charge quota hai lần.

Unit test dùng fake clock hoặc virtual time để kiểm tra cửa sổ và timeout mà không cần `Thread.sleep()`. Integration test có thể dùng Redis test instance, mock HTTP server và provider stub. Load test nên mô phỏng cả request ngắn lẫn stream dài; chỉ dùng request ngắn có thể che giấu việc stream chiếm concurrency lâu.

## 18. Điều chỉnh giới hạn qua load test

Không chọn concurrency chỉ dựa trên số CPU. Model inference chạy ở provider bên ngoài; giới hạn phù hợp phụ thuộc quota upstream, thời gian giữ connection, độ dài output, số stream và số replica.

Một quy trình điều chỉnh:

1. Xác định mục tiêu latency p95/p99 và tỷ lệ lỗi cho từng tác vụ.
2. Bắt đầu với concurrency thấp và request/token limit rõ ràng.
3. Tăng tải theo từng bước, đo active requests, pending, provider 429, timeout và chi phí.
4. Tách kết quả request đồng bộ và streaming.
5. Kiểm tra hành vi khi provider chậm hoặc ngừng phản hồi.
6. Chọn giới hạn có headroom cho burst và autoscaling.
7. Lặp lại sau khi đổi model, provider, prompt size hoặc số replica.

Little's Law có thể hỗ trợ ước lượng số request đang hoạt động: concurrency trung bình xấp xỉ throughput nhân thời gian xử lý trung bình. Đây là ước lượng tải, không phải giá trị cấu hình cuối cùng. Dùng p95/p99, burst, provider quota và kết quả load test để chọn ngưỡng vận hành.

## 19. Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ giới hạn request/giây | Một request có thể tiêu thụ quá nhiều token. | Kết hợp input/output token cap và token quota. |
| Chỉ giới hạn token | Nhiều request nhỏ vẫn có thể làm quá tải connection/provider. | Thêm rate limit và concurrency limit. |
| Dùng semaphore trong từng replica như quota toàn cụm | Tổng concurrency tăng theo số replica. | Dùng distributed limiter hoặc phân bổ quota. |
| Chỉ cấu hình response timeout | Request có thể chờ pool hoặc kết nối quá lâu. | Cấu hình acquire, connect, read và deadline tổng. |
| Nhầm stream idle timeout với deadline tổng | Stream có chunk thưa vẫn chạy vô hạn. | Đặt riêng idle timeout và absolute deadline. |
| Không trả permit khi cancel | Permit bị rò và năng lực xử lý giảm dần. | Dùng `doFinally` hoặc cơ chế cleanup tương đương. |
| Retry vô hạn khi provider trả 429 | Tăng tải, chi phí và thời gian chờ. | Backoff, jitter, `Retry-After` và max attempts. |
| Tin usage estimate là chính xác | Quota nội bộ có thể lệch với billing. | Đối soát usage provider và giữ biên an toàn. |
| Không tính stream dài vào concurrency | Nhiều stream chiếm hết tài nguyên. | Đo stream duration và giới hạn riêng. |

## 20. Checklist triển khai

- Xác định rate limit, token quota và concurrency limit riêng biệt.
- Giới hạn byte, context/input token và output token cho từng model.
- Reserve và settle token quota theo tenant bằng cập nhật atomic.
- Giới hạn request đồng thời và stream dài.
- Đặt acquire, connect, response, idle và tổng request deadline.
- Đảm bảo cancellation trả permit và giải phóng upstream resources.
- Tính tổng năng lực qua tất cả replica và các ứng dụng dùng chung provider project.
- Giới hạn retry theo loại lỗi, deadline và quota.
- Theo dõi active concurrency, token usage, timeout, 429 và cancellation.
- Load test với request ngắn, request dài và streaming trước khi chốt cấu hình.

## Ghi nhớ

Rate limit kiểm soát tốc độ request, token quota kiểm soát mức tiêu thụ và concurrency limit kiểm soát số tác vụ đang chạy. Ứng dụng Spring AI cần phối hợp cả ba cùng giới hạn input/output token, timeout theo từng lớp và deadline tổng.

Giới hạn trong JVM chỉ áp dụng cho một replica; hệ thống nhiều instance cần limiter dùng chung hoặc phân bổ quota có kiểm soát. Với streaming, hãy tách idle timeout khỏi deadline tổng, truyền cancellation đến upstream và trả permit khi complete, error hoặc cancel. Theo dõi metrics và load test với workload thực tế để điều chỉnh giới hạn theo năng lực provider và ngân sách.

## Câu hỏi tự kiểm tra

1. Rate limit, token quota và concurrency limit giải quyết những vấn đề nào?
2. Vì sao phải tính system prompt, history, RAG context và tool schema vào input token budget?
3. Vì sao token quota nên dùng reservation rồi đối soát usage thực tế?
4. `doFinally` giúp gì khi giới hạn concurrency cho một `Flux`?
5. Phân biệt pool acquire timeout, connect timeout, stream idle timeout và request deadline.
6. Vì sao semaphore trong một JVM không đủ để áp dụng concurrency limit toàn cụm?
7. Cần đo những gì khi load test request streaming kéo dài?
