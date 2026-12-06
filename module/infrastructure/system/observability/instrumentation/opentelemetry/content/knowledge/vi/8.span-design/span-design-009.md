# Thử lại: phân biệt thao tác logic với từng lần thử

Khi một ứng dụng gọi dịch vụ bên ngoài, một thao tác có thể được thực hiện nhiều lần do timeout, lỗi mạng hoặc phản hồi tạm thời. Trong trace, cần phân biệt **thao tác logic** mà người dùng hoặc nghiệp vụ yêu cầu với **từng lần thử** thực sự gửi đi.

Một thao tác logic thường được biểu diễn bằng một span bao trùm toàn bộ quá trình retry. Mỗi lần gọi ra ngoài có thể có một span riêng, thường do HTTP client instrumentation tự động tạo. Các lần thử là những thao tác con của cùng span logic. Cách thiết kế này cho biết tổng thời gian của nghiệp vụ, số lần thử, thời gian chờ giữa các lần thử và lần nào thành công hoặc thất bại.

## 1. Vì sao cần phân biệt thao tác logic và lần thử?

Giả sử dịch vụ `order-service` cần gọi `payment-service` để xác nhận thanh toán. Lần gọi đầu tiên timeout, lần thứ hai nhận phản hồi tạm thời, lần thứ ba thành công.

Từ góc nhìn nghiệp vụ, hệ thống chỉ thực hiện **một thao tác thanh toán**. Từ góc nhìn kỹ thuật, ứng dụng đã thực hiện **ba lần gọi**.

Nếu chỉ tạo một span cho toàn bộ thao tác, người vận hành biết tổng thời gian nhưng khó xác định lần thử nào gây lỗi. Nếu chỉ tạo một span cho mỗi lần gọi mà không có span logic bao quanh, người vận hành khó nhận ra các lần thử thuộc cùng một yêu cầu nghiệp vụ.

Mô hình nên dùng:

- Span logic: `payment.authorize`, bao trùm toàn bộ retry và backoff.
- Span attempt: một span cho mỗi lần thực sự gọi dịch vụ, thường là HTTP client span do agent tạo.
- Event retry: ghi nhận quyết định thử lại và thời gian chờ trên span logic nếu cần.

```mermaid
flowchart TD
    A[order.submit] --> B[payment.authorize - logical operation]
    B --> C[Attempt 1 - HTTP client span]
    B --> D[Attempt 2 - HTTP client span]
    B --> E[Attempt 3 - HTTP client span]
    B --> F[retry scheduled events and backoff]
```

Span logic trả lời “thao tác thanh toán mất tổng cộng bao lâu?”. Span từng lần thử trả lời “lần gọi nào timeout hoặc trả lỗi?”. Event retry giải thích vì sao ứng dụng tiếp tục thử và chờ bao lâu.

## 2. Cấu trúc cha-con trong trace

Một span logic thường có kind `INTERNAL` vì nó mô tả quy trình bên trong ứng dụng. Các lần gọi HTTP thực tế thường được biểu diễn bằng span kind `CLIENT` do instrumentation của HTTP client tạo.

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[INTERNAL: payment.authorize]
    B --> C[CLIENT: POST payment - attempt 1]
    B --> D[CLIENT: POST payment - attempt 2]
    B --> E[CLIENT: POST payment - attempt 3]
```

Các span attempt là anh em (siblings) cùng có span logic làm parent. Không nên xếp attempt 2 làm con của attempt 1 vì lần thử thứ hai không phải công việc được thực hiện bên trong lần gọi thứ nhất. Chúng là những lần thực thi riêng của cùng một thao tác logic.

Nếu agent đã tự động tạo HTTP client span cho từng lần gọi, các span đó chính là biểu diễn của từng attempt. Không cần tạo thêm một span thủ công khác quanh cùng lời gọi chỉ để lặp lại thời gian.

## 3. Span logic bao trùm toàn bộ retry

Span logic bắt đầu trước lần thử đầu tiên và chỉ kết thúc khi:

- Một lần thử thành công.
- Chính sách retry hết số lần cho phép.
- Deadline hoặc timeout tổng thể hết hạn.
- Tác vụ bị hủy hoặc lỗi không thể retry.

Thời gian của span logic bao gồm thời gian xử lý các lần thử và thời gian backoff giữa chúng. Đây là thời gian người gọi thực sự phải chờ kết quả nghiệp vụ.

Có thể gắn các thuộc tính tổng hợp trên span logic:

| Attribute minh họa | Ý nghĩa |
| --- | --- |
| `app.retry.max_attempts` | Số lần thử tối đa theo chính sách |
| `app.retry.attempt_count` | Số lần thực tế đã thực hiện |
| `app.retry.outcome` | Kết quả cuối cùng, ví dụ `success` hoặc `exhausted` |
| `app.retry.policy` | Tên chính sách retry nếu cần phân tích |
| `app.retry.reason` | Nhóm nguyên nhân dẫn đến retry cuối cùng hoặc kết quả thất bại |

Đây là các thuộc tính tùy chỉnh của ứng dụng, không phải tên semantic convention chung cho mọi hệ thống. Hãy dùng namespace riêng và giữ kiểu dữ liệu ổn định.

Không đặt số lần thử vào tên span. Tên span cần ổn định để có thể nhóm dữ liệu; số thứ tự attempt nên nằm trong attributes hoặc event.

## 4. Span cho từng attempt

Mỗi lần gọi thực tế nên có một span riêng nếu cần quan sát chi tiết thời gian và kết quả của lần gọi đó.

Với HTTP client đã được OpenTelemetry Java agent instrument, mỗi lần gọi phương thức client thường tạo một client span. Vòng lặp retry gọi client nhiều lần nên sẽ tạo nhiều client span dưới cùng span logic hiện hành.

Một attempt span có thể cung cấp:

- Thời gian bắt đầu và kết thúc của lần gọi.
- Đích gọi và phương thức HTTP.
- Mã trạng thái phản hồi nếu nhận được.
- Lỗi kết nối hoặc timeout nếu lần gọi thất bại.
- Số lần gửi lại nếu instrumentation hỗ trợ thuộc tính semantic convention tương ứng.

Với HTTP, semantic conventions có thuộc tính `http.request.resend_count` để mô tả số lần request được gửi lại khi instrumentation hỗ trợ. Hãy kiểm tra phiên bản instrumentation và schema đang dùng. Nếu cần đánh số attempt ở cấp nghiệp vụ, có thể bổ sung thuộc tính tùy chỉnh như `app.retry.attempt`; tránh ghi đè thuộc tính chuẩn bằng một ngữ nghĩa khác.

## 5. Ghi nhận khoảng backoff

Backoff là khoảng chờ giữa hai lần thử. Khoảng chờ này nằm trong thời lượng của span logic nhưng không thuộc thời gian thực thi của HTTP client span.

Thông thường, không cần tạo một span riêng cho mỗi lần sleep ngắn. Có thể ghi event trên span logic khi quyết định thử lại:

```java
span.addEvent(
    "retry.scheduled",
    Attributes.of(
        AttributeKey.longKey("app.retry.next_attempt"), 2L,
        AttributeKey.longKey("app.retry.delay_ms"), 250L,
        AttributeKey.stringKey("app.retry.reason"), "timeout"
    )
);
```

Event cho biết lần thử tiếp theo là lần thứ hai, hệ thống dự kiến chờ 250 ms và nguyên nhân là timeout. Event không phải span mới và không có thời lượng riêng.

Chỉ tạo span cho backoff nếu thời gian chờ là một hoạt động cần đo riêng, có logic đáng kể hoặc có thể bị trì hoãn bởi scheduler/queue. Nếu mỗi lần retry chỉ chờ vài chục mili giây, event thường đủ để giải thích timeline.

## 6. Lỗi ở attempt và kết quả của thao tác logic

Một lần thử thất bại không đồng nghĩa thao tác logic cuối cùng thất bại. Ví dụ, attempt đầu timeout nhưng attempt thứ ba thành công.

| Thành phần | Kết quả trong ví dụ |
| --- | --- |
| Attempt 1 | Thất bại do timeout |
| Attempt 2 | Thất bại do lỗi tạm thời |
| Attempt 3 | Thành công |
| Span logic | Thành công sau 3 lần thử |

Span attempt thất bại nên thể hiện lỗi của chính lần gọi đó. Nếu HTTP instrumentation quản lý span, instrumentation thường ghi nhận trạng thái và exception theo quy tắc của nó.

Span logic chỉ nên được đánh dấu `ERROR` khi toàn bộ thao tác logic thất bại, bị hủy hoặc hết deadline. Nếu retry thành công, không đặt span logic thành lỗi chỉ vì một attempt trước đó thất bại. Có thể ghi các event retry để giữ lại lịch sử thất bại trung gian.

Khi hết số lần thử, span logic có thể ghi exception cuối cùng và đặt status `ERROR`. Không cần ghi cùng một exception nhiều lần trên span logic nếu attempt span đã có đầy đủ chi tiết.

## 7. Ví dụ Java: một thao tác logic gọi HTTP nhiều lần

Ví dụ sau tạo span logic `payment.authorize`. Mỗi lần gọi `paymentClient.authorize(...)` đi qua HTTP client được agent instrument, do đó client instrumentation tạo attempt span. Mã ứng dụng không tạo thêm span thủ công cho từng HTTP call.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import java.time.Duration;

public class PaymentService {
    private final Tracer tracer;
    private final PaymentClient paymentClient;
    private final int maxAttempts;

    public PaymentService(
            Tracer tracer,
            PaymentClient paymentClient,
            int maxAttempts) {
        this.tracer = tracer;
        this.paymentClient = paymentClient;
        this.maxAttempts = maxAttempts;
    }

    public PaymentResult authorize(PaymentCommand command) {
        Span operation = tracer.spanBuilder("payment.authorize")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        int attempts = 0;

        try (Scope scope = operation.makeCurrent()) {
            operation.setAttribute("app.retry.max_attempts", maxAttempts);

            while (attempts < maxAttempts) {
                attempts++;

                try {
                    // HTTP client instrumentation tạo span cho lần gọi thực tế.
                    PaymentResult result = paymentClient.authorize(command);

                    operation.setAttribute("app.retry.attempt_count", attempts);
                    operation.setAttribute("app.retry.outcome", "success");
                    return result;
                } catch (TransientPaymentException error) {
                    if (attempts >= maxAttempts) {
                        operation.setAttribute("app.retry.attempt_count", attempts);
                        operation.setAttribute("app.retry.outcome", "exhausted");
                        operation.recordException(error);
                        operation.setStatus(StatusCode.ERROR);
                        throw error;
                    }

                    Duration delay = backoffFor(attempts);

                    operation.addEvent(
                        "retry.scheduled",
                        Attributes.of(
                            AttributeKey.longKey("app.retry.next_attempt"),
                            (long) attempts + 1,
                            AttributeKey.longKey("app.retry.delay_ms"),
                            delay.toMillis(),
                            AttributeKey.stringKey("app.retry.reason"),
                            "transient_failure"
                        )
                    );

                    try {
                        Thread.sleep(delay.toMillis());
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        operation.setAttribute("app.retry.attempt_count", attempts);
                        operation.setAttribute("app.retry.outcome", "interrupted");
                        operation.recordException(interrupted);
                        operation.setStatus(StatusCode.ERROR);
                        throw new IllegalStateException(
                            "Payment retry interrupted",
                            interrupted
                        );
                    }
                } catch (RuntimeException error) {
                    operation.setAttribute("app.retry.attempt_count", attempts);
                    operation.setAttribute("app.retry.outcome", "failed");
                    operation.recordException(error);
                    operation.setStatus(StatusCode.ERROR);
                    throw error;
                }
            }

            throw new IllegalStateException("No payment attempt was executed");
        } finally {
            operation.end();
        }
    }

    private Duration backoffFor(int attempt) {
        // Ví dụ minh họa; production nên giới hạn thời gian và thêm jitter.
        return Duration.ofMillis(100L * attempt);
    }
}
```

Ví dụ tập trung vào cách đặt span logic và event retry. Trong ứng dụng thực tế:

- `maxAttempts` phải lớn hơn hoặc bằng 1.
- `TransientPaymentException` là loại exception nghiệp vụ (ví dụ kế thừa `RuntimeException`) chỉ đại diện cho lỗi được phép retry.
- `backoffFor` nên dùng exponential backoff có giới hạn và jitter.
- Cần áp dụng deadline tổng thể để tổng thời gian retry không vượt quá thời gian người gọi chấp nhận.
- Nếu executor hoặc client bất đồng bộ được dùng, phải bảo đảm Context được truyền đúng và span logic chỉ kết thúc khi thao tác hoàn tất.

Span logic được kích hoạt trong suốt vòng lặp. Mỗi lần HTTP client thực hiện request sẽ tạo một client span con. Khi HTTP call kết thúc, client span đóng; Context của span logic được khôi phục trước khi xử lý backoff hoặc attempt kế tiếp.

## 8. Khi nào cần tự tạo attempt span?

Nếu thao tác bên trong mỗi lần thử không được agent hoặc thư viện instrument, ứng dụng có thể tạo span riêng cho attempt. Ví dụ, một client nội bộ gọi transport tùy chỉnh không có OpenTelemetry instrumentation.

```java
Span attemptSpan = tracer.spanBuilder("payment.authorize")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();

try (Scope attemptScope = attemptSpan.makeCurrent()) {
    attemptSpan.setAttribute("app.retry.attempt", attemptNumber);
    return customTransport.send(command);
} catch (RuntimeException error) {
    attemptSpan.recordException(error);
    attemptSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    attemptSpan.end();
}
```

Span này biểu diễn một lần gọi ra hệ thống bên ngoài, vì vậy dùng `CLIENT` nếu ngữ nghĩa thực sự là client operation. Nếu attempt chỉ là bước tính toán nội bộ, dùng `INTERNAL`.

Không tạo attempt span thủ công nếu cùng thao tác đã có span client tự động. Nếu muốn thêm số thứ tự attempt cho span tự động, hãy kiểm tra khả năng enrichment của instrumentation hoặc thêm event/attribute vào span logic thay vì tạo một span trùng.

## 9. Tên span và attributes ổn định

Tên span nên mô tả thao tác, không mô tả số lần thực hiện:

| Nên dùng | Tránh dùng |
| --- | --- |
| `payment.authorize` | `payment.authorize.attempt-1` |
| `POST payment-service` | `POST payment-service retry-3` |
| `inventory.reserve` | `inventory.reserve.order-12345` |

Số thứ tự attempt thuộc attributes hoặc event. Tên span có số thứ tự hoặc ID động làm tăng số lượng tên khác nhau và khiến truy vấn, dashboard khó nhóm.

Một số thuộc tính có thể cân nhắc:

| Attribute | Gắn ở đâu | Lưu ý |
| --- | --- | --- |
| `app.retry.attempt` | Attempt span tự tạo | Số thứ tự của attempt |
| `app.retry.attempt_count` | Span logic | Tổng số lần đã thực hiện |
| `app.retry.max_attempts` | Span logic | Giới hạn chính sách |
| `app.retry.outcome` | Span logic | Kết quả cuối cùng |
| `app.retry.delay_ms` | Retry event | Khoảng backoff dự kiến |
| `http.request.resend_count` | HTTP client span | Dùng khi instrumentation hỗ trợ semantic convention này |

Các thuộc tính `app.retry.*` là ví dụ tùy chỉnh. Chỉ thêm những gì có giá trị chẩn đoán; tránh đưa payload, token, thông tin thanh toán hoặc định danh người dùng vào telemetry.

## 10. Retry và sampling

Sampling có thể khiến một số trace không được ghi hoặc xuất. Với parent-based sampling, các span con thường tuân theo quyết định sampling của span logic cha. Điều này giúp giữ cấu trúc trace nhất quán.

Nếu cần phân tích retry, nên đặt sampling ở cấp trace sao cho khi trace được chọn, span logic và các attempt có thể được xem cùng nhau. Không nên chỉ giữ các attempt span rời rạc mà bỏ span logic vì khi đó khó xác định chúng thuộc cùng một thao tác nghiệp vụ.

Với tải lớn, có thể dùng tail sampling ở Collector để giữ các trace có lỗi cuối cùng hoặc thời lượng cao. Tuy nhiên, Collector phải nhận đủ các span của cùng trace để đưa ra quyết định; kiến trúc phân phối cần định tuyến trace nhất quán.

Sampling không thay thế việc giới hạn số lần retry. Một retry storm vẫn có thể gây tải cho dịch vụ đích dù chỉ một phần trace được lưu.

## 11. Các nguyên tắc vận hành của retry

Thiết kế span tốt cần phản ánh đúng chính sách retry. Một số nguyên tắc vận hành ảnh hưởng trực tiếp đến dữ liệu quan sát:

- Chỉ retry lỗi có khả năng tạm thời; lỗi xác thực hoặc dữ liệu không hợp lệ thường không nên retry.
- Giới hạn số lần thử và tổng deadline.
- Dùng exponential backoff có jitter để tránh nhiều instance retry đồng thời.
- Với thao tác không idempotent, dùng idempotency key hoặc cơ chế bảo đảm không tạo tác dụng phụ lặp.
- Ghi nhận số lần thử thực tế và kết quả cuối cùng.
- Phân biệt timeout của một attempt với deadline của toàn thao tác.
- Tránh log cùng một lỗi ở mọi lớp nếu span attempt đã cung cấp chi tiết cần thiết.

Khi retry được cấu hình ở nhiều tầng (ví dụ HTTP client, service và gateway), tổng số lần gọi có thể tăng theo cấp số nhân. Trace cần giúp nhận ra retry lồng nhau bằng cách quan sát nhiều lớp span và attributes. Nên xác định một tầng chịu trách nhiệm retry chính cho mỗi thao tác khi có thể.

## 12. Những lỗi thiết kế span thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ có span cho từng attempt, không có span logic | Khó biết các lần thử thuộc cùng nghiệp vụ | Tạo span logic bao quanh retry loop |
| Một span duy nhất cho toàn bộ retry | Không xác định được lần gọi nào thất bại | Dùng client span tự động hoặc attempt span riêng |
| Attempt 2 là con của attempt 1 | Quan hệ trace sai với luồng retry tuần tự | Đặt các attempt làm span con cùng cấp của span logic |
| Tạo span thủ công trùng HTTP client span | Trace có hai span mô tả cùng một request | Dùng span do agent tạo |
| Đánh dấu span logic ERROR sau lỗi trung gian dù retry thành công | Trace thể hiện sai kết quả nghiệp vụ | Chỉ đặt ERROR khi thao tác cuối cùng thất bại |
| Ghi mọi lỗi vào span logic nhiều lần | Dữ liệu lỗi lặp và khó đọc | Ghi chi tiết ở attempt; ghi kết quả cuối ở logical span |
| Tạo tên span chứa attempt number hoặc request ID | Tên cardinality cao, khó tổng hợp | Dùng tên ổn định, đặt số lần thử vào attributes |
| Không ghi backoff | Khó giải thích vì sao logical span dài hơn tổng thời gian HTTP calls | Ghi retry event và delay |
| Retry vô hạn hoặc không có deadline | Span logic kéo dài và tạo tải dây chuyền | Giới hạn attempts, backoff và deadline |

## 13. Kiểm tra trace sau khi triển khai

Dùng một request thử tạo ra ít nhất một lần retry có kiểm soát. Trace mong đợi có:

1. Một span server cho request đến dịch vụ.
2. Một span logic cho thao tác cần retry.
3. Nhiều span client cùng cấp dưới span logic nếu HTTP client được instrument.
4. Event retry trên span logic giữa các lần thử.
5. Kết quả cuối cùng phản ánh đúng thành công hoặc thất bại.
6. Thời lượng span logic bao gồm cả thời gian backoff.

Kiểm tra thêm:

- Attempt span có thời gian và status riêng.
- Parent-child relationship đúng.
- Span logic không bị đánh dấu lỗi nếu retry cuối cùng thành công.
- Số lần thử thực tế không vượt giới hạn.
- Không có span trùng cho cùng HTTP request.
- Attributes không chứa dữ liệu nhạy cảm hoặc giá trị cardinality không kiểm soát.

## 14. Checklist thiết kế retry spans

- [ ] Tạo một span logic bao trùm toàn bộ thao tác retry.
- [ ] Đặt các lần thử thực tế làm span con cùng cấp.
- [ ] Tận dụng HTTP client instrumentation để tạo attempt span khi đã có.
- [ ] Chỉ tự tạo attempt span cho thao tác chưa được instrument.
- [ ] Ghi retry decision và backoff bằng event khi cần.
- [ ] Giữ tên span ổn định, không chứa attempt number.
- [ ] Dùng attributes để ghi số lần thử và kết quả tổng hợp.
- [ ] Phân biệt lỗi của attempt với lỗi cuối cùng của thao tác logic.
- [ ] Chỉ đặt status ERROR cho logical span khi thao tác cuối cùng thất bại.
- [ ] Giới hạn attempts, backoff và deadline.
- [ ] Bảo đảm idempotency cho thao tác có tác dụng phụ.
- [ ] Kiểm tra trace không có span trùng hoặc quan hệ cha-con sai.

Khi phân biệt thao tác logic với từng lần thử, trace cho thấy được cả trải nghiệm tổng thể của request lẫn nguyên nhân kỹ thuật ở mỗi lần gọi. Một span logic bao trùm retry, các span client mô tả từng request thực tế và retry events giải thích khoảng chờ. Mô hình này giúp nhóm Java/Spring Boot xác định chính xác lỗi tạm thời, retry thành công, retry hết giới hạn và thời gian bị tiêu tốn ở từng giai đoạn.
