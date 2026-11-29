# Xử lý giới hạn tốc độ, hết hạn mức và dịch vụ tạm gián đoạn

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot thường gọi mô hình thông qua `ChatModel` hoặc `ChatClient`. Các lời gọi này phụ thuộc vào quota, rate limit, năng lực xử lý và tình trạng mạng của provider. Ngay cả khi prompt và cấu hình đúng, request vẫn có thể bị từ chối vì gửi quá nhanh, dùng hết ngân sách, provider đang quá tải hoặc dịch vụ tạm thời không khả dụng.

Ứng dụng cần phân biệt các tình huống đó để chọn cách xử lý phù hợp. Rate limit thường có thể thử lại sau một khoảng chờ; quota/billing exhaustion thường cần thay đổi ngân sách hoặc cấu hình; lỗi dịch vụ tạm thời có thể cần retry có giới hạn hoặc circuit breaker. Nếu coi mọi lỗi là một loại và retry ngay, hệ thống có thể làm tình trạng quá tải nặng hơn, tăng chi phí và giữ request người dùng chờ quá lâu.

Sau bài học, người học có thể:

- Phân biệt rate limit, quota exhaustion, billing limit và provider outage.
- Nhận diện các mã lỗi thường gặp như `429`, `503`, `502`, `504` và mã riêng của provider.
- Đọc `Retry-After` và áp dụng backoff có jitter.
- Thiết kế retry có giới hạn theo deadline và loại request.
- Dùng rate limiter, concurrency limit, bulkhead và circuit breaker để bảo vệ ứng dụng.
- Xây dựng fallback hoặc chuyển provider có kiểm soát.
- Phân loại lỗi trong service Spring AI, quan sát và kiểm thử các kịch bản giới hạn.

## 1. Phân biệt rate limit, quota và gián đoạn dịch vụ

Các thuật ngữ thường xuất hiện cùng nhau nhưng không có cùng cách khắc phục:

| Tình huống | Ý nghĩa | Hành động thường phù hợp |
|---|---|---|
| Request rate limit | Gửi quá nhiều request trong một khoảng thời gian. | Chờ theo hướng dẫn của provider, giảm tốc độ hoặc phân phối tải. |
| Token rate limit | Lượng token đầu vào/đầu ra vượt ngân sách trong một cửa sổ thời gian. | Giảm token/request, giới hạn concurrency hoặc chờ cửa sổ quota làm mới. |
| Concurrency limit | Có quá nhiều request đang chạy đồng thời. | Giảm số request song song, xếp hàng có giới hạn hoặc thử lại sau. |
| Project/organization quota | Dự án hoặc tổ chức đã dùng hết hạn mức được cấp trong kỳ. | Kiểm tra quota, cấu hình project và yêu cầu tăng hạn mức nếu cần. |
| Billing exhaustion | Tài khoản hết số dư, ngân sách hoặc bị giới hạn thanh toán. | Kiểm tra billing và cấu hình tài khoản; retry ngay không giải quyết được. |
| Provider overload/outage | Dịch vụ provider đang quá tải hoặc không khả dụng. | Backoff, circuit breaker, fallback đã phê duyệt hoặc thông báo tạm gián đoạn. |
| Network/gateway failure | Kết nối, DNS, TLS, proxy hoặc gateway gặp lỗi. | Phân loại lỗi, kiểm tra hạ tầng và retry có giới hạn nếu lỗi tạm thời. |

Một số provider trả `429 Too Many Requests` cho cả rate limit lẫn quota/billing limit. Do đó, chỉ nhìn HTTP status `429` chưa đủ để quyết định retry. Cần đọc mã lỗi, error type hoặc thông điệp máy đọc được theo hợp đồng API của provider. Không phân tích chuỗi thông báo tự do như cách duy nhất để quyết định.

## 2. Nhận diện các mã lỗi thường gặp

Mã HTTP là tín hiệu đầu tiên; chi tiết cuối cùng phụ thuộc provider và endpoint:

| Mã/trạng thái | Ý nghĩa phổ biến | Cách diễn giải trong ứng dụng |
|---|---|---|
| `429` | Rate limit hoặc quota-related rejection. | Xác định đây là giới hạn tạm thời hay quota/billing đã hết. |
| `503` | Service unavailable hoặc provider overload. | Có thể thử lại sau nếu request an toàn và còn deadline. |
| `502` | Gateway nhận phản hồi không hợp lệ từ upstream. | Có thể là sự cố tạm thời ở provider/proxy; ghi nhận nguồn lỗi. |
| `504` | Gateway/provider timeout. | Request đã vượt thời gian chờ; retry cần cân nhắc chi phí và khả năng provider vẫn xử lý. |
| `500` | Lỗi nội bộ phía server. | Không mặc định mọi `500` đều retry; phân loại theo mã lỗi và tần suất. |
| `400` | Payload, tham số hoặc model không hợp lệ. | Sửa request/configuration; không retry nguyên request. |
| `401` / `403` | Credential, quyền hoặc project không hợp lệ. | Kiểm tra secret, quyền và cấu hình; không retry cùng thông tin. |
| `529` hoặc mã riêng | Một số provider dùng mã riêng để báo overload. | Ánh xạ theo tài liệu provider; không coi đây là mã chuẩn chung. |

HTTP status có thể bị proxy hoặc gateway thay đổi. Khi có thể, lưu cả status, provider error code, endpoint/model và response ID; loại bỏ credential hoặc payload nhạy cảm khỏi log.

## 3. Phân loại lỗi ở ranh giới provider

Các exception Spring AI/provider integration có thể khác nhau theo phiên bản và starter. Không nên để toàn bộ domain service phụ thuộc vào một tập exception riêng của từng provider. Hãy chuyển lỗi tại lớp adapter thành nhóm lỗi nội bộ ổn định:

```java
import java.time.Duration;

public enum AiFailureKind {
    RATE_LIMITED,
    QUOTA_EXHAUSTED,
    BILLING_LIMIT,
    PROVIDER_OVERLOADED,
    PROVIDER_UNAVAILABLE,
    PROVIDER_TIMEOUT,
    INVALID_REQUEST,
    AUTHENTICATION,
    PERMISSION,
    UNKNOWN
}

public record AiProviderFailure(
    AiFailureKind kind,
    Integer httpStatus,
    String providerCode,
    Duration retryAfter,
    boolean retryable
) {}
```

`AiProviderFailure` là kiểu do ứng dụng định nghĩa. Adapter nhận exception từ `ChatClient` hoặc HTTP client, đọc status/header/error code nếu có, rồi ánh xạ sang `AiFailureKind`. Không giả định mọi exception Spring AI đều cung cấp trực tiếp header `Retry-After`; có thể cần đọc metadata từ cause/provider response hoặc lớp HTTP client bên dưới.

Một quy tắc phân loại tham khảo:

```java
AiProviderFailure classify(ProviderException exception) {
    // Pseudocode: dùng status và error code theo API provider cụ thể.
    if (exception.isQuotaExhausted()) {
        return failure(AiFailureKind.QUOTA_EXHAUSTED, false);
    }
    if (exception.isBillingLimit()) {
        return failure(AiFailureKind.BILLING_LIMIT, false);
    }
    if (exception.isRateLimited()) {
        return failure(AiFailureKind.RATE_LIMITED, true);
    }
    if (exception.isProviderOverloaded()) {
        return failure(AiFailureKind.PROVIDER_OVERLOADED, true);
    }
    return failure(AiFailureKind.UNKNOWN, false);
}
```

Đây là pseudocode mô tả cách phân loại, không phải API exception có sẵn của Spring AI. Các phương thức `isQuotaExhausted()` và `failure(...)` cần được thay bằng logic của adapter thực tế. Nếu không xác định được loại lỗi, xử lý thận trọng: không retry liên tục và ghi nhận `UNKNOWN` để điều tra.

## 4. Đọc Retry-After

Một số response rate limit hoặc overload cung cấp header `Retry-After`. Header này có thể biểu diễn số giây cần chờ hoặc một thời điểm HTTP-date. Nếu provider gửi hướng dẫn này, ứng dụng nên ưu tiên tôn trọng nó thay vì retry ngay.

Ví dụ parse giá trị header:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

public Duration parseRetryAfter(String value, Instant now) {
    if (value == null || value.isBlank()) {
        return null;
    }

    try {
        long seconds = Long.parseLong(value.trim());
        return Duration.ofSeconds(Math.max(0, seconds));
    }
    catch (NumberFormatException ignored) {
        try {
            Instant retryAt = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            Duration delay = Duration.between(now, retryAt);
            return delay.isNegative() ? Duration.ZERO : delay;
        }
        catch (DateTimeParseException invalidDate) {
            return null;
        }
    }
}
```

Nếu header thiếu hoặc không hợp lệ, ứng dụng có thể dùng backoff nội bộ. Nếu `Retry-After` vượt deadline hoặc thời gian tối đa người dùng có thể chờ, không giữ request mở vô hạn; trả lỗi tạm thời hoặc chuyển sang xử lý nền. Không rút ngắn một thời gian chờ bắt buộc của provider chỉ để thử lại nhanh hơn.

## 5. Backoff và jitter để tránh retry đồng loạt

Retry ngay sau `429` hoặc `503` có thể khiến nhiều instance cùng gửi lại request tại một thời điểm, tạo đợt tải mới. Exponential backoff tăng dần thời gian chờ giữa các lần thử:

\[
delay_n = \min(maxDelay, baseDelay \times 2^n)
\]

Jitter thêm một độ ngẫu nhiên để phân tán thời điểm retry. Một cách thường dùng là full jitter:

\[
actualDelay_n \sim Uniform(0, delay_n)
\]

Ví dụ, với `baseDelay = 500 ms`, các cửa sổ backoff trước khi áp dụng giới hạn có thể là 500 ms, 1 giây, 2 giây, 4 giây. Full jitter chọn một thời gian ngẫu nhiên trong từng cửa sổ. Giá trị cụ thể phải dựa trên SLA, provider guidance và deadline của ứng dụng.

Quy tắc thực tế:

- Giới hạn số lần retry, thường chỉ một vài lần cho request đồng bộ.
- Áp dụng jitter để các instance không retry cùng nhịp.
- Tôn trọng `Retry-After` nếu có.
- Không retry sau khi deadline đã hết.
- Không retry lỗi request, authentication, permission hoặc quota/billing cố định.
- Ghi nhận attempt riêng để tính đúng chi phí và chẩn đoán.

## 6. Chỉ retry khi request phù hợp

Một lỗi tạm thời không tự động có nghĩa request có thể gửi lại an toàn. Cần xem xét tác động của lần gọi trước:

| Request/tình huống | Chính sách retry |
|---|---|
| Lời gọi chat chỉ sinh câu trả lời, lỗi trước khi nhận response | Có thể retry có giới hạn nếu còn deadline. Lần sinh lại có thể tạo nội dung khác và phát sinh chi phí mới. |
| Timeout sau khi provider có thể đã xử lý | Không biết chắc provider đã hoàn tất hay chưa; cân nhắc request ID/idempotency nếu API hỗ trợ. |
| Tool chỉ đọc dữ liệu | Có thể retry nếu thao tác đọc an toàn, giới hạn tải và deadline. |
| Tool ghi dữ liệu hoặc thực hiện giao dịch | Chỉ retry khi backend có idempotency và kiểm tra trạng thái giao dịch. |
| Quota/billing exhausted | Không retry tự động; cần thay đổi quota, billing hoặc cấu hình. |
| Authentication/permission error | Không retry cùng credential hoặc quyền. |
| Model trả nội dung không phù hợp policy | Không retry để tìm một câu trả lời khác nhằm né chính sách. |

Nếu `ChatClient` được cấu hình tool calling, một lần gọi model có thể dẫn đến side effect ở tool callback. Retry toàn bộ request có nguy cơ gọi tool lần nữa. Tool ghi dữ liệu cần idempotency key, transaction và kiểm tra trạng thái ở backend; không dựa vào việc model có nhớ lần trước hay không.

## 7. Minh họa retry có giới hạn ở tầng ứng dụng

Không nên đặt một vòng retry rộng bao quanh mọi exception của `ChatClient`. Tầng điều phối cần dựa trên kết quả phân loại:

```java
import java.time.Duration;

public String answer(String question) {
    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return chatClient.prompt()
                .user(question)
                .call()
                .content();
        }
        catch (RuntimeException exception) {
            AiProviderFailure failure = failureClassifier.classify(exception);

            if (!failure.retryable() || attempt == maxAttempts) {
                throw mapToApplicationException(failure, exception);
            }

            Duration delay = retryPolicy.nextDelay(attempt, failure.retryAfter());
            if (!deadline.canWait(delay)) {
                throw new AiTemporarilyUnavailableException();
            }

            retrySleeper.sleep(delay);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

Đây là cấu trúc minh họa; `failureClassifier`, `retryPolicy`, `deadline`, `retrySleeper` và các exception là thành phần do ứng dụng định nghĩa. Trong service đồng bộ, `retrySleeper.sleep(...)` giữ thread trong lúc chờ. Với tải cao, nên dùng thư viện resilience đã cấu hình hoặc chuyển sang xử lý reactive/job nền thay vì tự xây dựng vòng chờ không giới hạn.

`maxAttempts = 3` nghĩa là tối đa ba lần gọi tổng cộng trong ví dụ, không phải ba lần retry cộng thêm lần đầu. Hãy thống nhất cách đếm attempts trong metric và tài liệu vận hành.

## 8. Rate limiter và concurrency limiter

Retry xử lý sau khi provider đã từ chối request. Rate limiter giúp ứng dụng chủ động kiểm soát tốc độ trước khi gửi request ra ngoài.

Hai cơ chế khác nhau:

- **Rate limiter:** giới hạn số request hoặc lượng token được phép gửi trong một cửa sổ thời gian.
- **Concurrency limiter/bulkhead:** giới hạn số request đang chạy đồng thời.

Ví dụ, provider cho phép một mức request mỗi phút và một mức token mỗi phút. Nếu chỉ giới hạn request count, một prompt rất dài vẫn có thể vượt token quota. Ứng dụng nên ước lượng token đầu vào, đặt output budget và theo dõi usage thực tế để điều chỉnh.

Các cấp kiểm soát nên cân nhắc:

1. Theo người dùng hoặc tenant để một người không chiếm hết quota chung.
2. Theo tính năng để tác vụ tốn kém có ngân sách riêng.
3. Theo provider/model/project vì mỗi endpoint có quota khác nhau.
4. Toàn hệ thống để bảo vệ kết nối, thread, bộ nhớ và ngân sách tổng.

Nếu chạy nhiều instance, limiter chỉ nằm trong bộ nhớ từng instance không thể bảo đảm quota toàn tổ chức. Cần bộ điều phối phân tán hoặc phân bổ ngân sách giữa các instance. Khi không có hệ thống phân tán, có thể chia quota bảo thủ cho từng instance và chấp nhận mức sử dụng thấp hơn.

## 9. Circuit breaker khi provider gián đoạn

Circuit breaker tạm ngừng gửi request đến một dependency khi tỷ lệ lỗi vượt ngưỡng, giúp tránh tiếp tục tạo tải lên provider đang lỗi và tránh chiếm tài nguyên ứng dụng.

Các trạng thái phổ biến:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Tỷ lệ lỗi vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ
    HalfOpen --> Closed: Probe thành công
    HalfOpen --> Open: Probe tiếp tục thất bại
```

| Trạng thái | Hành vi |
|---|---|
| Closed | Request được phép đi qua; circuit breaker ghi nhận kết quả. |
| Open | Request bị từ chối nhanh, không gọi provider. |
| Half-open | Cho phép một số request thăm dò để kiểm tra provider đã phục hồi chưa. |

Circuit breaker không thay thế retry hoặc rate limiter. Retry xử lý một attempt; rate limiter kiểm soát tốc độ; circuit breaker ngăn gọi dependency liên tục khi lỗi kéo dài. Cấu hình cửa sổ đo, số call tối thiểu, tỷ lệ lỗi và thời gian open theo traffic thực tế. Nếu đặt quá nhạy, breaker có thể mở chỉ vì một vài lỗi lẻ tẻ.

Khi circuit đang open, ứng dụng có thể trả `503 Service Unavailable`, dùng fallback an toàn hoặc chuyển provider theo policy. Không giả lập một câu trả lời thành công nếu không có dữ liệu đủ tin cậy.

## 10. Fallback và chuyển provider có kiểm soát

Fallback có thể là:

- Trả thông báo tạm thời và yêu cầu người dùng thử lại sau.
- Trả nội dung cache còn hiệu lực nếu tác vụ cho phép dữ liệu cũ.
- Chuyển sang model/provider dự phòng đã được cấu hình và đánh giá trước.
- Chuyển tác vụ sang hàng đợi để xử lý sau.
- Hạ cấp chức năng, ví dụ chỉ trả kết quả truy xuất xác định thay vì yêu cầu model tổng hợp.

Chuyển provider không phải lúc nào cũng an toàn. Trước khi failover, kiểm tra:

- Provider dự phòng có hỗ trợ cùng modality, tool calling, structured output và options cần thiết không?
- Prompt và output schema có tương thích không?
- Dữ liệu có được phép gửi sang provider/khu vực dự phòng không?
- Quota dự phòng còn đủ và có nguy cơ tạo một đợt quá tải mới không?
- Có thể ghi nhận provider/model thực tế đã xử lý request không?

Không tự động chuyển dữ liệu nhạy cảm sang provider khác nếu chính sách dữ liệu chưa cho phép. Không chuyển sang model yếu hơn rồi âm thầm trả kết quả không đáp ứng hợp đồng nghiệp vụ. Nếu fallback không đủ năng lực, hãy trả trạng thái không khả dụng rõ ràng.

## 11. Xử lý quota và billing exhaustion

Quota hết khác với rate limit tạm thời. Một project có thể đã dùng hết ngân sách theo ngày/tháng, hết hạn mức được cấp hoặc chưa bật billing. Những trường hợp này thường không thể giải quyết bằng cách đợi vài giây rồi retry.

Ứng dụng nên:

- Phân biệt quota exhaustion với request rate limit bằng provider error code.
- Gắn provider, project, model và environment vào cảnh báo vận hành.
- Theo dõi usage và chi phí gần thời gian thực nếu provider cung cấp.
- Đặt ngân sách nội bộ theo tenant/tính năng và cảnh báo trước ngưỡng.
- Có quy trình thay đổi quota/billing qua người có quyền quản trị.
- Không để client liên tục retry lỗi quota cố định.

Không đưa thông tin billing nội bộ, project ID nhạy cảm hoặc chi tiết tài khoản provider vào response API công khai. Client chỉ cần mã lỗi như `AI_QUOTA_EXHAUSTED` và thông báo phù hợp; thông tin vận hành đầy đủ thuộc log/alert có kiểm soát.

## 12. Ánh xạ lỗi thành response HTTP

Tầng API nên cung cấp lỗi ổn định, không phụ thuộc trực tiếp mã lỗi của từng provider:

| Lỗi nội bộ | HTTP status gợi ý | Mã lỗi API gợi ý |
|---|---:|---|
| Rate limit của provider, chưa thể thử lại ngay | `503` hoặc `429` theo hợp đồng API | `AI_RATE_LIMITED` |
| Quota/billing exhausted | `503` hoặc mã lỗi domain phù hợp | `AI_QUOTA_EXHAUSTED` |
| Provider overload/unavailable | `503` | `AI_PROVIDER_UNAVAILABLE` |
| Provider timeout | `504` | `AI_PROVIDER_TIMEOUT` |
| Request/model option không hợp lệ | `400` hoặc `422` | `AI_INVALID_REQUEST` |
| Credential/permission của server sai | `502`/`503` ở API phụ thuộc | `AI_PROVIDER_CONFIGURATION_ERROR` |
| Circuit breaker open | `503` | `AI_TEMPORARILY_UNAVAILABLE` |

Việc chọn `429` hay `503` cho rate limit phụ thuộc ý nghĩa API công khai: `429` thường dùng khi chính client vượt quota của chính ứng dụng; `503` có thể phù hợp khi dependency phía server đang giới hạn ứng dụng. Nếu trả `Retry-After` cho client, chỉ gửi thời gian mà ứng dụng thực sự có thể chấp nhận.

Không trả nguyên response body của provider, header xác thực, stack trace hoặc thông tin billing. Dùng `ProblemDetail` hoặc response error DTO có `code`, `message`, `requestId` và `retryable` nếu phù hợp.

## 13. Quan sát và cảnh báo

Để phát hiện vấn đề trước khi người dùng báo lỗi, theo dõi các chỉ số:

- Số request theo provider/model và endpoint.
- Tỷ lệ `429`, quota exhaustion, `5xx`, timeout và lỗi mạng.
- Tỷ lệ retry, attempts trung bình và số request bị circuit breaker từ chối.
- Thời gian chờ `Retry-After`, backoff và thời gian tổng request.
- Token input/output, usage thực tế và chi phí ước tính.
- Số request bị rate limiter nội bộ từ chối.
- Concurrency, queue depth, thread pool và số kết nối đang dùng.
- Tỷ lệ thành công của provider dự phòng và fallback.

Log/trace nên chứa correlation ID, provider/model, loại lỗi, status, error code, attempt number và response ID nếu có. Không ghi API key, Authorization header, toàn bộ prompt hoặc nội dung nhạy cảm. Metric tag cần cardinality thấp; tránh user ID, request ID và văn bản prompt làm label.

Thiết lập cảnh báo theo xu hướng và mức độ ảnh hưởng, ví dụ tỷ lệ `429` tăng nhanh, circuit breaker mở kéo dài, quota còn ít hoặc chi phí vượt ngân sách. Một vài lỗi đơn lẻ không nhất thiết cần cảnh báo khẩn cấp; cần kết hợp tỷ lệ, số lượng request và thời gian kéo dài.

## 14. Kiểm thử các kịch bản giới hạn và gián đoạn

Nên kiểm thử ở cả tầng adapter, policy và service:

| Kịch bản | Điều cần xác minh |
|---|---|
| `429` rate limit có `Retry-After` | Ứng dụng chờ đúng khoảng, không retry sớm hơn hướng dẫn. |
| `429` do quota/billing | Không retry tự động; trả mã lỗi và phát cảnh báo vận hành. |
| `503` overload | Backoff có jitter và số lần thử bị giới hạn. |
| `502`/`504` | Phân loại lỗi gateway/timeout; không tạo vòng retry vô hạn. |
| `401`/`403` | Không retry cùng credential; không tiết lộ secret. |
| Circuit breaker open | Request bị từ chối nhanh, fallback/response đúng policy. |
| Provider dự phòng không tương thích | Không chuyển dữ liệu hoặc trả kết quả sai hợp đồng. |
| Timeout sau tool side effect | Idempotency ngăn thực hiện thao tác hai lần. |
| Nhiều instance cùng retry | Jitter và limiter tránh tạo đợt tải đồng loạt. |

Unit test dùng exception giả lập và clock/random được kiểm soát để xác minh retry policy. Integration test có thể dùng HTTP server giả lập để trả status/header theo kịch bản. Chỉ cần gọi provider thật trong test chuyên biệt, với credential riêng, quota giới hạn và dữ liệu không nhạy cảm.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Request bị `429` liên tục dù đã retry | Đây là quota/billing limit hoặc retry quá sớm. | Đọc error code và `Retry-After`; phân biệt rate limit với quota exhaustion. |
| Nhiều instance retry cùng lúc | Dùng fixed delay hoặc không có jitter. | Dùng exponential backoff với jitter và limiter phân tán. |
| Chi phí tăng sau outage | Retry nhiều lần hoặc fallback gọi thêm model. | Giới hạn attempts, deadline và theo dõi từng provider call. |
| Circuit breaker mở liên tục | Ngưỡng quá nhạy hoặc provider có lỗi kéo dài. | Đánh giá cửa sổ, số call tối thiểu và trạng thái half-open. |
| Quota hết nhưng API vẫn báo “try again” | Không phân biệt quota cố định với rate limit tạm thời. | Ánh xạ error code riêng và chuyển quy trình quản trị quota. |
| Fallback trả kết quả không đúng | Model dự phòng khác capability hoặc schema. | Kiểm tra tương thích và validate output như provider chính. |
| Retry gây tool action lặp | Không có idempotency hoặc không kiểm tra trạng thái giao dịch. | Thiết kế idempotency ở backend cho tool có side effect. |
| Log không đủ để điều tra | Không lưu status, error code, attempt và provider/model. | Bổ sung metadata chẩn đoán nhưng không ghi secret/nội dung nhạy cảm. |

## 16. Checklist vận hành rate limit và provider outage

- [ ] Adapter phân biệt request rate limit, token limit, concurrency, quota và billing exhaustion.
- [ ] Status, provider error code và response metadata được giữ đủ để chẩn đoán.
- [ ] `Retry-After` được đọc khi có và không bị rút ngắn tùy tiện.
- [ ] Retry dùng backoff, jitter, max attempts và overall deadline.
- [ ] Không retry lỗi request, authentication, permission hoặc quota cố định.
- [ ] Request có tool side effect được bảo vệ bằng idempotency và kiểm tra trạng thái.
- [ ] Rate limiter và concurrency limiter được áp dụng ở các cấp phù hợp.
- [ ] Multi-instance quota được điều phối hoặc phân bổ có kiểm soát.
- [ ] Circuit breaker có ngưỡng, thời gian open và half-open phù hợp.
- [ ] Fallback/provider failover tương thích capability, schema và chính sách dữ liệu.
- [ ] Quota/billing có cảnh báo và quy trình xử lý riêng.
- [ ] HTTP error response ổn định, không tiết lộ chi tiết provider nhạy cảm.
- [ ] Metrics/logs theo dõi status, attempts, usage, latency và breaker state.
- [ ] Có test cho `429`, `503`, `Retry-After`, quota exhaustion, timeout và outage.

Rate limit, quota exhaustion và provider outage cần các chiến lược khác nhau. Khi adapter phân loại lỗi đúng, ứng dụng tôn trọng `Retry-After`, retry có giới hạn, điều tiết concurrency và dùng circuit breaker/fallback có kiểm soát, hệ thống Spring AI sẽ phục hồi tốt hơn mà không tạo thêm tải hoặc chi phí ngoài dự kiến.
