# Giữ dữ liệu nhạy cảm ngoài log và bảo đảm ngữ cảnh hữu ích cho chẩn đoán

Log giúp tìm nguyên nhân sự cố, theo dõi luồng xử lý và kiểm toán hành động. Tuy nhiên, log cũng là nơi dữ liệu được lưu lâu, sao chép sang nhiều hệ thống và có thể được nhiều người truy cập. Vì vậy, mỗi log cần vừa đủ ngữ cảnh để chẩn đoán, vừa giới hạn dữ liệu theo mục đích. Trong Clean Architecture, chính sách nghiệp vụ không phụ thuộc logger cụ thể; adapter ở ranh giới chịu trách nhiệm ghi log theo quy ước bảo mật của hệ thống.

## 1. Chọn ngữ cảnh chẩn đoán thay vì ghi toàn bộ dữ liệu

Một log hữu ích thường trả lời được: thao tác nào xảy ra, ở đâu, với đối tượng nào, khi nào và kết quả ra sao. Hãy ưu tiên metadata có cấu trúc:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `event` | Tên sự kiện ổn định | `order_payment_failed` |
| `request_id` | Liên kết log trong một request | `req-7f2a` |
| `trace_id` | Liên kết các span giữa dịch vụ | `4bf92f...` |
| `use_case` | Xác định luồng ứng dụng | `PlaceOrder` |
| `entity_id` | Tìm đối tượng nghiệp vụ | `order-1842` |
| `outcome` | Phân loại kết quả | `rejected`, `failed`, `success` |
| `error_code` | Phân loại lỗi ổn định | `PAYMENT_DECLINED` |

Chỉ đưa vào các trường mà nhóm vận hành thực sự dùng. Tránh ghi request hoặc response nguyên bản, cookie, header xác thực, mật khẩu, token, khóa bí mật, dữ liệu thẻ thanh toán và thông tin cá nhân không cần cho chẩn đoán. Địa chỉ email hoặc số điện thoại vẫn là dữ liệu cá nhân kể cả khi được ghi trong log ứng dụng nội bộ.

## 2. Ghi log theo danh sách cho phép

Định nghĩa một danh sách trường được phép ghi cho từng loại sự kiện. Đừng ghi toàn bộ object rồi cố xóa một vài thuộc tính nhạy cảm: object có thể được bổ sung trường mới mà log vẫn tự động thu thập chúng.

Ví dụ với SLF4J, adapter chỉ ghi mã đơn hàng, mã lỗi và mã tương quan:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class PaymentLoggingAdapter {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentLoggingAdapter.class);

    void paymentFailed(
        String orderId,
        String errorCode,
        String requestId,
        String traceId
    ) {
        log.warn(
            "event=order_payment_failed order_id={} error_code={} request_id={} trace_id={}",
            orderId, errorCode, requestId, traceId
        );
    }
}
```

Không truyền `PaymentRequest`, `Customer`, `Authentication` hoặc toàn bộ exception vào logger. Những object đó có thể chứa dữ liệu bí mật hoặc dữ liệu cá nhân trong các trường lồng nhau. Nếu cần stack trace để điều tra lỗi kỹ thuật, hãy ghi exception ở log bảo mật có kiểm soát truy cập và bảo đảm message không nhúng dữ liệu đầu vào nhạy cảm; với lỗi nghiệp vụ thông thường, mã lỗi ổn định thường hữu ích hơn stack trace.

## 3. Giữ dependency đúng hướng

Use case và domain không nên phụ thuộc SLF4J, Logback hoặc API của nền tảng. Nếu ứng dụng cần phát ra sự kiện vận hành hoặc kiểm toán từ luồng nghiệp vụ, khai báo một port nhỏ với dữ liệu đã được giới hạn:

```java
record PaymentFailureEvent(
    String orderId,
    String errorCode,
    String requestId,
    String traceId
) {}

interface PaymentDiagnostics {
    void paymentFailed(PaymentFailureEvent event);
}
```

Use case phát sự kiện với những giá trị cần thiết. Adapter triển khai `PaymentDiagnostics` dùng logger và định dạng log của hạ tầng. Nếu log chỉ phục vụ quan sát kỹ thuật tại HTTP adapter, có thể ghi trực tiếp ở adapter đó mà không cần thêm port vào domain. Không biến mọi câu lệnh log thành một abstraction nghiệp vụ.

## 4. Truyền ngữ cảnh qua các dịch vụ

Request ID và trace ID giúp ghép nối log của một thao tác đi qua controller, use case, repository và dịch vụ ngoài. Hãy nhận hoặc tạo ID tại biên giao tiếp, truyền nó qua context phù hợp và đưa vào log có cấu trúc. Không dùng email, số điện thoại hoặc token làm correlation ID.

Với MDC của SLF4J, cần xóa context sau request để dữ liệu của luồng trước không rò sang request tiếp theo khi thread được tái sử dụng:

```java
import org.slf4j.MDC;

void handleRequest(String requestId, String traceId, Runnable action) {
    try {
        MDC.put("request_id", requestId);
        MDC.put("trace_id", traceId);
        action.run();
    } finally {
        MDC.remove("request_id");
        MDC.remove("trace_id");
    }
}
```

Trong ứng dụng bất đồng bộ hoặc reactive, MDC dựa trên thread có thể không tự truyền qua executor hoặc scheduler. Dùng cơ chế context propagation của framework hoặc truyền context tường minh; kiểm thử cả việc khôi phục và dọn context. Không lưu thông tin xác thực trong MDC vì các trường MDC thường được tự động đưa vào mọi log trong phạm vi context.

## 5. Kiểm thử để ngăn dữ liệu nhạy cảm xuất hiện trong log

Kiểm thử log bằng cách thu thông điệp thực tế rồi xác nhận các trường cho phép có mặt và bí mật không xuất hiện. Với Logback, có thể dùng `ListAppender`:

```java
import static org.junit.jupiter.api.Assertions.*;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class PaymentLoggingAdapterTest {
    @Test
    void logs_diagnostic_context_without_secrets() {
        Logger logger = (Logger) LoggerFactory.getLogger(PaymentLoggingAdapter.class);
        var appender = new ListAppender<ILoggingEvent>();
        appender.start();
        logger.addAppender(appender);
        try {
            new PaymentLoggingAdapter().paymentFailed(
                "order-1842", "PAYMENT_DECLINED", "req-7f2a", "trace-91bc"
            );

            assertEquals(1, appender.list.size());
            String message = appender.list.get(0).getFormattedMessage();
            assertTrue(message.contains("order-1842"));
            assertTrue(message.contains("PAYMENT_DECLINED"));
            assertTrue(message.contains("req-7f2a"));
            assertFalse(message.contains("Bearer "));
            assertFalse(message.contains("password"));
            assertFalse(message.contains("4111111111111111"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

Ngoài test adapter, có thể thêm test ở tầng HTTP để gửi request chứa token hoặc dữ liệu giả lập nhạy cảm rồi xác nhận chúng không xuất hiện trong log thu được. Dùng giá trị giả, không dùng bí mật thật trong fixture. Kiểm thử cả exception message, object lồng nhau và các nhánh lỗi, vì dữ liệu nhạy cảm thường rò rỉ ở log debug hoặc khi xử lý lỗi.

## 6. Bảo vệ log sau khi ghi

Giới hạn quyền đọc log theo vai trò, mã hóa khi truyền và lưu trữ, đặt thời hạn lưu phù hợp với mục đích vận hành hoặc kiểm toán, và kiểm soát việc xuất log sang công cụ bên ngoài. Redaction là lớp bảo vệ bổ sung, không thay thế việc không thu thập dữ liệu ngay từ đầu. Giá trị băm hoặc mã giả danh cũng có thể liên kết ngược tới cá nhân nếu có dữ liệu đối chiếu; hãy đánh giá chúng như dữ liệu có rủi ro.

## 7. Checklist review

- Mỗi loại sự kiện có danh sách trường cho phép và mục đích chẩn đoán rõ ràng.
- Không ghi request/response đầy đủ, thông tin xác thực, bí mật hoặc dữ liệu cá nhân không cần thiết.
- Log có event name, outcome, error code và correlation context phù hợp.
- Context được truyền qua luồng xử lý và dọn sau request, kể cả khi có lỗi.
- Test xác nhận trường hữu ích có mặt và dữ liệu nhạy cảm không xuất hiện ở cả nhánh thành công lẫn thất bại.
- Quyền truy cập, mã hóa và thời hạn lưu log được cấu hình phù hợp.

Quan sát hệ thống hiệu quả không đòi hỏi lưu mọi dữ liệu mà ứng dụng nhìn thấy. Log theo danh sách cho phép, kết hợp mã tương quan và mã lỗi ổn định, giúp điều tra sự cố trong khi giữ dữ liệu nhạy cảm ngoài hệ thống log và duy trì ranh giới Clean Architecture.
