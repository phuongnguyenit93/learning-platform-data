# Phân loại lỗi cấu hình, xác thực, kết nối, mô hình và chuyển đổi

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân loại lỗi phát sinh trước, trong và sau khi gọi model trong ứng dụng Spring AI.
- Phân biệt lỗi cấu hình, xác thực, kết nối, giới hạn dịch vụ, lỗi model và lỗi chuyển đổi đầu ra.
- Chuẩn hóa lỗi provider thành loại lỗi nội bộ để service không phụ thuộc một nhà cung cấp.
- Chọn hành vi phù hợp: sửa request, từ chối, retry có giới hạn, fallback hoặc chuyển review.
- Ánh xạ lỗi nội bộ thành HTTP response an toàn và có thể chẩn đoán.
- Kiểm thử phân loại lỗi, retryability, logging và tình huống streaming bị ngắt.

## 1. Vì sao cần phân loại lỗi?

Một lời gọi `ChatModel` hoặc `ChatClient` có thể thất bại ở nhiều giai đoạn. API key có thể thiếu, DNS không phân giải được, provider có thể rate limit, model có thể từ chối tham số hoặc response không thể chuyển thành kiểu Java mà ứng dụng mong đợi.

Nếu mọi lỗi đều được xử lý bằng một `catch (Exception)` rồi trả cùng một thông báo, ứng dụng sẽ khó phân biệt lỗi người dùng có thể sửa với lỗi hạ tầng cần đội vận hành xử lý. Việc retry cũng dễ sai: retry một request sai định dạng không giúp ích, trong khi lỗi kết nối tạm thời có thể phục hồi sau một khoảng chờ.

Một chiến lược xử lý lỗi tốt cần trả lời bốn câu hỏi:

1. Lỗi xảy ra ở lớp nào?
2. Nguyên nhân có thể phục hồi không?
3. Có thể retry hoặc fallback mà không lặp side effect hay vi phạm policy không?
4. Thông tin nào cần trả cho caller và thông tin nào chỉ được ghi nội bộ?

Trong Spring AI, exception cụ thể có thể khác giữa provider, HTTP client và phiên bản framework. Vì vậy, nên phân loại theo ý nghĩa của lỗi rồi ánh xạ exception cụ thể ở adapter, thay vì để toàn bộ nghiệp vụ phụ thuộc tên exception của một SDK.

## 2. Bản đồ các lớp lỗi

| Lớp lỗi | Ví dụ | Có thể retry? | Hành động thường phù hợp |
| --- | --- | --- | --- |
| Cấu hình | Thiếu API key, sai base URL, model ID hoặc timeout config. | Thường không. | Fail fast khi khởi động hoặc báo lỗi cấu hình cho vận hành. |
| Xác thực và quyền | API key sai, token hết hạn, tài khoản không có quyền dùng model. | Không nếu chưa đổi credential/quyền. | Kiểm tra secret, scope và quyền truy cập. |
| Kích thước request | Tệp upload, prompt hoặc context vượt giới hạn. | Không. | Giảm dữ liệu hoặc chia tác vụ theo hợp đồng. |
| Kết nối | DNS, TLS, connection reset, socket timeout. | Có thể, nếu lỗi tạm thời và còn deadline. | Retry có giới hạn, kiểm tra mạng và timeout. |
| Giới hạn dịch vụ | Rate limit, quota, concurrency limit. | Có điều kiện. | Tôn trọng `Retry-After`, backoff và quota. |
| Request/model | Model không tồn tại, context quá dài, tham số không hỗ trợ. | Thường không. | Sửa request, capability hoặc cấu hình model. |
| Provider | Dịch vụ 5xx, gateway lỗi hoặc bảo trì. | Có thể, theo policy. | Retry có giới hạn, circuit breaker hoặc fallback an toàn. |
| Chuyển đổi | JSON lỗi, thiếu field, sai kiểu, response rỗng. | Không tự động retry cùng request vô hạn. | Kiểm tra output, sửa hợp đồng hoặc thử repair có giới hạn. |
| Nghiệp vụ/an toàn | Output vi phạm schema, policy hoặc quyền. | Không phải lỗi mạng. | Từ chối, review hoặc xử lý theo policy nghiệp vụ. |

Các mã HTTP trong bảng chỉ là tín hiệu thường gặp. Provider có thể dùng mã hoặc error code riêng; adapter cần dựa trên hợp đồng API và thông tin response thực tế.

## 3. Phân biệt lỗi trước và sau khi gửi request

Lỗi cấu hình hoặc validation có thể được phát hiện trước khi request rời ứng dụng. Những lỗi này thường không cần gọi provider.

Lỗi kết nối hoặc provider xảy ra trong lúc gửi request hoặc chờ response. Lỗi chuyển đổi thường xảy ra sau khi ứng dụng đã nhận nội dung response nhưng không thể ánh xạ nó thành kiểu dữ liệu cần thiết.

```mermaid
flowchart TD
    A[Nhận yêu cầu] --> B[Validate input và policy]
    B --> C{Cấu hình hợp lệ?}
    C -- Không --> X[Lỗi cấu hình]
    C -- Có --> D[Tạo Prompt và options]
    D --> E[Gọi ChatModel / ChatClient]
    E --> F{Request đến provider?}
    F -- Không --> G[Lỗi kết nối hoặc timeout]
    F -- Có --> H{Provider chấp nhận?}
    H -- Không --> I[Lỗi xác thực, quota, model hoặc request]
    H -- Có --> J[Nhận ChatResponse]
    J --> K[Parse hoặc chuyển đổi output]
    K --> L{Output hợp lệ?}
    L -- Không --> M[Lỗi chuyển đổi hoặc validation]
    L -- Có --> N[Trả kết quả]
```

Việc xác định giai đoạn giúp chọn đúng hành động. Ví dụ, lỗi `401` từ provider là lỗi credential giữa server và provider; nó không có nghĩa người dùng cuối cần đăng nhập lại vào ứng dụng của bạn.

## 4. Lỗi cấu hình

Lỗi cấu hình thường xuất hiện khi ứng dụng khởi động hoặc khi tạo request. Ví dụ:

- Thiếu API key hoặc đọc sai tên biến môi trường.
- Base URL không đúng hoặc trỏ đến môi trường không tồn tại.
- Model ID sai chính tả hoặc không có trong tài khoản.
- Cấu hình timeout, retry hoặc connection pool không hợp lệ.
- Cấu hình options chứa giá trị ngoài miền provider cho phép.
- Nhiều bean provider cạnh tranh cùng một loại hoặc qualifier bị sai.

Nên phát hiện lỗi có thể kiểm tra được ngay lúc khởi động. Dùng `@ConfigurationProperties` cùng validation để kiểm tra field bắt buộc và miền giá trị. Không chờ đến request đầu tiên mới phát hiện API key bị thiếu.

Ví dụ cấu hình riêng của ứng dụng:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiClientProperties(
        @NotBlank String model,
        @Positive int connectTimeoutSeconds,
        @Positive int responseTimeoutSeconds) {
}
```

Để validation được thực thi, ứng dụng cần đăng ký configuration properties và dependency validation phù hợp. Secret thường được bind từ secret store hoặc biến môi trường; không đưa giá trị secret vào record `toString()`, log startup hoặc thông báo lỗi.

Ví dụ YAML:

```yaml
app:
  ai:
    model: ${AI_MODEL}
    connect-timeout-seconds: 5
    response-timeout-seconds: 45
```

Nếu thiếu biến `AI_MODEL`, ứng dụng nên báo lỗi khởi động có tên cấu hình bị thiếu nhưng không in credential hoặc toàn bộ environment. Tên property `app.ai` là ví dụ do ứng dụng tự định nghĩa, không phải namespace bắt buộc của Spring AI.

## 5. Lỗi xác thực và quyền truy cập

Provider thường xác thực request bằng API key, OAuth token hoặc cơ chế riêng. Các tình huống phổ biến:

- Credential không tồn tại hoặc sai.
- Token hết hạn hoặc không đúng audience/scope.
- Credential thuộc project hoặc organization khác.
- Tài khoản không có quyền dùng model/deployment.
- Secret đã bị rotate nhưng ứng dụng vẫn giữ giá trị cũ.

Khi gặp lỗi xác thực từ provider, hãy kiểm tra secret source, thời hạn token, scope và quyền model. Không retry liên tục với cùng credential không hợp lệ.

Phân biệt hai ranh giới xác thực:

| Ranh giới | Ví dụ | Cách phản hồi |
| --- | --- | --- |
| Người dùng → ứng dụng | Session hết hạn, JWT không hợp lệ hoặc thiếu quyền gọi endpoint. | Trả `401` hoặc `403` theo cơ chế bảo mật của ứng dụng. |
| Ứng dụng → provider | API key của server sai hoặc thiếu quyền model. | Ghi lỗi upstream đã che thông tin; thường trả lỗi gateway/service cho caller, không yêu cầu người dùng đăng nhập lại. |

Không bao giờ ghi API key, access token, authorization header hoặc URL có chứa secret vào log. Khi cần điều tra, ghi tên credential reference hoặc secret version không nhạy cảm nếu hệ thống quản lý secret hỗ trợ.

## 6. Lỗi kết nối và timeout

Lỗi kết nối có thể xảy ra trước khi request đến provider hoặc trong lúc chờ response:

- DNS lookup thất bại.
- Không kết nối được host hoặc port.
- TLS handshake/certificate validation thất bại.
- Connection reset hoặc socket đóng bất ngờ.
- Read timeout khi model phản hồi chậm.
- Proxy, firewall hoặc gateway đóng kết nối.

Không phải mọi timeout đều giống nhau. Connect timeout giới hạn thời gian thiết lập kết nối; response/read timeout giới hạn thời gian chờ dữ liệu; deadline nghiệp vụ giới hạn tổng thời gian mà ứng dụng dành cho một request.

Hãy cấu hình các giới hạn phù hợp với độ dài prompt và loại tác vụ. Một request phân tích dài có thể cần response timeout lớn hơn một tác vụ phân loại ngắn. Đồng thời đặt giới hạn tổng để request không giữ tài nguyên vô thời hạn.

Khi điều tra, ghi correlation ID, provider, model, giai đoạn timeout và thời gian đã chờ. Không ghi nội dung prompt hoặc header nhạy cảm chỉ để chẩn đoán mạng.

## 7. Rate limit, quota và lỗi provider

Provider có thể từ chối request khi vượt số request/phút, token/phút, quota tài khoản hoặc giới hạn đồng thời. Một số API trả `429` và header `Retry-After`; các API khác dùng mã lỗi riêng.

Các nguyên tắc xử lý:

- Nếu có `Retry-After`, tôn trọng thời gian provider yêu cầu.
- Nếu không có, dùng exponential backoff kèm jitter.
- Giới hạn số lần thử và tổng thời gian retry.
- Giới hạn concurrency ở ứng dụng để không liên tục vượt quota.
- Theo dõi quota theo project, model hoặc tenant nếu provider cung cấp.
- Không retry lỗi quota cố định hoặc hết billing limit như thể đó là lỗi tạm thời.

Lỗi provider `5xx` có thể tạm thời, nhưng không bảo đảm lần gọi tiếp theo thành công. Dùng circuit breaker để ngăn request tiếp tục dồn vào provider đang gặp sự cố. Chỉ fallback nếu model thay thế vẫn được phép xử lý dữ liệu và đáp ứng capability bắt buộc.

## 8. Lỗi request và lỗi mô hình

Một số lỗi không xuất phát từ hạ tầng mà từ request hoặc model được chọn:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Model not found | Model ID hoặc deployment sai, model đã bị gỡ. | Sửa model ID và xác minh quyền truy cập. |
| Context length exceeded | Prompt, history hoặc tài liệu quá dài. | Giảm context, cắt/chia tài liệu hoặc chọn model có giới hạn phù hợp. |
| Unsupported parameter | Model không hỗ trợ temperature, top-p, seed hoặc option đã gửi. | Kiểm tra capability profile và bỏ/đổi option theo policy. |
| Invalid request | Message hoặc content part không đúng schema. | Validate request trước khi gọi provider. |
| Unsupported modality | Model chỉ nhận text nhưng request có ảnh/audio. | Chọn model/endpoint hỗ trợ modality hoặc chuyển đổi tác vụ. |
| Content refusal | Model từ chối một yêu cầu theo chính sách an toàn. | Xử lý như kết quả từ chối hợp lệ, không xem là lỗi kết nối để retry. |
| Output incomplete | Model kết thúc do giới hạn token hoặc finish reason. | Kiểm tra finish reason, giới hạn output và hợp đồng tác vụ. |

Lỗi `4xx` thường cần sửa request hoặc cấu hình, không nên retry mù quáng. Tuy nhiên, cách phân loại chính xác phải dựa vào error code và hợp đồng provider, không chỉ dựa vào status code.

Một lần model từ chối nội dung có thể được biểu diễn như một response hợp lệ chứ không phải exception. Ứng dụng cần nhận diện trạng thái refusal/finish reason nếu provider cung cấp và xử lý theo policy an toàn.

## 9. Lỗi chuyển đổi đầu ra

Lỗi chuyển đổi xuất hiện khi ứng dụng nhận được response nhưng không thể dùng nó theo kiểu dữ liệu mong muốn. Ví dụ:

- JSON không hợp lệ hoặc bị bọc trong Markdown fence.
- Thiếu field bắt buộc trong record.
- Giá trị enum không thuộc miền được khai báo.
- Số được trả về dưới dạng chuỗi không thể parse.
- Response rỗng hoặc bị cắt giữa chừng.
- Structured output có đúng cú pháp nhưng vi phạm quy tắc nghiệp vụ.

Nên phân biệt:

1. **Parse/conversion error:** không thể tạo object từ nội dung response.
2. **Schema validation error:** object tạo được nhưng không thỏa ràng buộc kiểu/field.
3. **Business validation error:** object đúng cấu trúc nhưng giá trị không phù hợp nghiệp vụ hoặc nguồn dữ liệu.

Ví dụ, `ProductSuggestion` có thể parse thành công nhưng giá âm hoặc mã sản phẩm không tồn tại. Converter không thể tự xác minh dữ liệu đó là thật.

Với structured output, dùng schema/format instructions rõ ràng, validate sau khi chuyển đổi và giữ raw response ở vùng log an toàn chỉ khi có lý do. Không trả stack trace hoặc raw provider response cho client.

Nếu dùng cơ chế sửa output, giới hạn số lần thử, chỉ gửi lại lỗi cấu trúc cần thiết và không để model tự quyết định một giao dịch hoặc side effect dựa trên output chưa được xác thực.

## 10. Chuẩn hóa lỗi provider thành loại lỗi nội bộ

Adapter của mỗi provider nên chuyển lỗi riêng thành một loại lỗi nội bộ. Ví dụ mô hình lỗi:

```java
public enum AiFailureKind {
    INVALID_INPUT,
    INPUT_TOO_LARGE,
    CONFIGURATION,
    PROVIDER_AUTHENTICATION,
    CONNECTION,
    TIMEOUT,
    RATE_LIMITED,
    MODEL_NOT_FOUND,
    UNSUPPORTED_CAPABILITY,
    PROVIDER_UNAVAILABLE,
    OUTPUT_CONVERSION,
    EMPTY_RESPONSE,
    UNKNOWN
}
```

Exception nội bộ có thể chứa loại lỗi, khả năng retry và mã lỗi an toàn:

```java
public final class AiServiceException extends RuntimeException {

    private final AiFailureKind kind;
    private final boolean retryable;
    private final String safeCode;

    public AiServiceException(
            AiFailureKind kind,
            boolean retryable,
            String safeCode,
            String message,
            Throwable cause) {
        super(message, cause);
        this.kind = kind;
        this.retryable = retryable;
        this.safeCode = safeCode;
    }

    public AiFailureKind getKind() {
        return kind;
    }

    public boolean isRetryable() {
        return retryable;
    }

    public String getSafeCode() {
        return safeCode;
    }
}
```

`message` trong exception chỉ dùng nội bộ và không nên chứa credential hoặc raw prompt. `safeCode` là mã ổn định để handler và log dùng, ví dụ `AI_PROVIDER_TIMEOUT`.

Provider adapter chịu trách nhiệm nhận diện exception thực tế. Một adapter có thể thấy lỗi HTTP, exception từ SDK hoặc lỗi của HTTP client; adapter khác có thể biểu diễn khác. Việc chuẩn hóa ở ranh giới giúp tầng service không phải biết mọi loại exception bên ngoài.

Ví dụ translator nhận một mô tả lỗi đã được adapter trích xuất từ provider:

```java
public record ProviderFailure(
        Integer statusCode,
        String providerCode,
        boolean connectionFailure,
        boolean timeout,
        boolean quotaExhausted) {
}

public class ProviderFailureTranslator {

    public AiServiceException translate(ProviderFailure failure, Throwable cause) {
        if (failure.timeout()) {
            return new AiServiceException(AiFailureKind.TIMEOUT, true,
                    "AI_PROVIDER_TIMEOUT", "Provider response timed out", cause);
        }

        if (failure.connectionFailure()) {
            return new AiServiceException(AiFailureKind.CONNECTION, true,
                    "AI_PROVIDER_CONNECTION", "Provider connection failed", cause);
        }

        Integer status = failure.statusCode();
        if (status == null) {
            return new AiServiceException(AiFailureKind.UNKNOWN, false,
                    "AI_UNKNOWN_FAILURE", "Unclassified provider failure", cause);
        }

        if (status == 401 || status == 403) {
            return new AiServiceException(AiFailureKind.PROVIDER_AUTHENTICATION, false,
                    "AI_PROVIDER_AUTH", "Provider authentication failed", cause);
        }

        if (status == 429) {
            boolean retryable = !failure.quotaExhausted();
            return new AiServiceException(AiFailureKind.RATE_LIMITED, retryable,
                    "AI_RATE_LIMITED", "Provider rate limit reached", cause);
        }

        if (status >= 500 && status <= 599) {
            return new AiServiceException(AiFailureKind.PROVIDER_UNAVAILABLE, true,
                    "AI_PROVIDER_UNAVAILABLE", "Provider is temporarily unavailable", cause);
        }

        if ("model_not_found".equals(failure.providerCode())) {
            return new AiServiceException(AiFailureKind.MODEL_NOT_FOUND, false,
                    "AI_MODEL_NOT_FOUND", "Configured model is unavailable", cause);
        }

        if ("unsupported_parameter".equals(failure.providerCode())) {
            return new AiServiceException(AiFailureKind.UNSUPPORTED_CAPABILITY, false,
                    "AI_UNSUPPORTED_OPTION", "Provider does not support a requested option", cause);
        }

        if (status == 413) {
            return new AiServiceException(AiFailureKind.INPUT_TOO_LARGE, false,
                    "AI_INPUT_TOO_LARGE", "Provider rejected an oversized request", cause);
        }

        if (status == 404) {
            return new AiServiceException(AiFailureKind.CONFIGURATION, false,
                    "AI_ENDPOINT_NOT_FOUND", "Provider endpoint or deployment was not found", cause);
        }

        if (status == 400 || status == 422) {
            return new AiServiceException(AiFailureKind.INVALID_INPUT, false,
                    "AI_REQUEST_REJECTED", "Provider rejected the request", cause);
        }

        return new AiServiceException(AiFailureKind.UNKNOWN, false,
                "AI_UNKNOWN_FAILURE", "Unclassified provider failure", cause);
    }
}
```

`ProviderFailure` là kiểu trung gian do ứng dụng tự định nghĩa; adapter phải lấy `statusCode`, `providerCode`, `Retry-After` và trạng thái quota từ response thật khi có. Thứ tự phân loại trong ví dụ là minh họa: một số provider dùng status hoặc error code khác, vì vậy cần ưu tiên error code đặc thù đã được xác minh. Lỗi `429` do quota cạn được đánh dấu không retry; rate limit tạm thời có thể retry theo thời điểm provider cho phép.

## 11. Quy tắc phân loại và retryability

Ví dụ bảng ánh xạ tổng quát:

| Tín hiệu upstream | Loại nội bộ | Retry mặc định |
| --- | --- | --- |
| Thiếu/sai cấu hình lúc khởi động | `CONFIGURATION` | Không |
| Provider trả 401/403 | `PROVIDER_AUTHENTICATION` | Không |
| Provider từ chối payload quá lớn | `INPUT_TOO_LARGE` | Không |
| DNS/connect reset tạm thời | `CONNECTION` | Có điều kiện |
| Read/deadline timeout | `TIMEOUT` | Có điều kiện |
| 429 hoặc rate limit | `RATE_LIMITED` | Có điều kiện, theo `Retry-After` |
| Model ID không tồn tại | `MODEL_NOT_FOUND` | Không |
| Tham số hoặc modality không hỗ trợ | `UNSUPPORTED_CAPABILITY` | Không |
| Provider 5xx | `PROVIDER_UNAVAILABLE` | Có điều kiện |
| JSON/record không parse được | `OUTPUT_CONVERSION` | Không tự động retry cùng request vô hạn |
| Response rỗng ngoài hợp đồng | `EMPTY_RESPONSE` | Theo nguyên nhân và policy |

Đây là mặc định để thiết kế policy, không phải quy tắc tuyệt đối cho mọi provider. Adapter phải đọc error code và ngữ cảnh để xác định nguyên nhân. Ví dụ, `429` do burst ngắn có thể retry sau `Retry-After`, trong khi quota tháng đã hết có thể cần dừng và báo vận hành.

Không đánh dấu mọi `RuntimeException` là retryable. Lỗi lập trình, lỗi validation và lỗi cấu hình không tự biến mất khi gọi lại.

## 12. Retry có giới hạn và idempotency

Retry phù hợp với lỗi tạm thời, nhưng có thể làm tăng chi phí hoặc lặp side effect nếu không kiểm soát.

Một policy retry cần xác định:

- Những loại lỗi nào được retry.
- Số lần thử tối đa.
- Exponential backoff và jitter.
- Tổng deadline của toàn bộ request.
- Cách xử lý `Retry-After`.
- Điều kiện dừng khi client hủy request hoặc hết deadline.
- Idempotency của các bước downstream.

Ví dụ pipeline reactive dùng Reactor:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> answer = callModelReactive(prompt)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(300))
                .maxBackoff(Duration.ofSeconds(3))
                .jitter(0.5)
                .filter(error -> error instanceof AiServiceException aiError
                        && aiError.isRetryable()));
```

Ví dụ này chỉ minh họa retry cho publisher reactive và cần có `callModelReactive(...)` trả `Mono<String>`. Với API đồng bộ, dùng retry mechanism phù hợp ở service hoặc resilience layer. Không bật retry ở nhiều tầng cùng lúc mà không tính tổng số lần provider có thể nhận request.

Nếu request có tool call hoặc bước ghi dữ liệu, cần xác định side effect đã xảy ra chưa trước khi retry. Dùng idempotency key hoặc transaction/workflow state khi thích hợp. Việc model sinh text không tự tạo side effect, nhưng tool mà ứng dụng thực thi có thể gửi email, tạo đơn hoặc thay đổi dữ liệu.

## 13. Fallback và circuit breaker

Fallback có thể giúp request tiếp tục khi model/provider chính tạm thời không khả dụng. Tuy nhiên, model dự phòng phải đáp ứng cùng các điều kiện:

- Được phép xử lý cùng phân loại dữ liệu và vùng lưu trữ.
- Hỗ trợ capability bắt buộc như structured output, streaming hoặc vision.
- Có quyền truy cập và quota hợp lệ.
- Đáp ứng hợp đồng đầu ra và policy an toàn.
- Nằm trong ngân sách và deadline của request.

Không fallback từ model nội bộ sang provider công khai nếu dữ liệu không được phép rời môi trường nội bộ. Không fallback sang model text-only khi request bắt buộc xử lý ảnh.

Circuit breaker theo dõi lỗi liên tục của một provider và tạm ngừng gửi request đến đích đó. Khi breaker mở, router có thể chọn candidate dự phòng nếu policy cho phép hoặc trả lỗi service unavailable. Circuit breaker không thay thế retry; hai cơ chế giải quyết các vấn đề khác nhau.

## 14. Ánh xạ lỗi thành HTTP response

Không trả nguyên exception của provider ra API công khai. Dùng một error contract ổn định để client có thể xử lý theo mã lỗi.

Ví dụ dùng `ProblemDetail` trong Spring Framework 6+:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class AiExceptionHandler {

    @ExceptionHandler(AiServiceException.class)
    public ResponseEntity<ProblemDetail> handle(AiServiceException error) {
        HttpStatus status = switch (error.getKind()) {
            case INVALID_INPUT -> HttpStatus.BAD_REQUEST;
            case INPUT_TOO_LARGE -> HttpStatus.PAYLOAD_TOO_LARGE;
            case RATE_LIMITED -> HttpStatus.TOO_MANY_REQUESTS;
            case TIMEOUT -> HttpStatus.GATEWAY_TIMEOUT;
            case CONFIGURATION -> HttpStatus.SERVICE_UNAVAILABLE;
            case PROVIDER_AUTHENTICATION,
                 CONNECTION,
                 MODEL_NOT_FOUND,
                 UNSUPPORTED_CAPABILITY,
                 PROVIDER_UNAVAILABLE,
                 OUTPUT_CONVERSION,
                 EMPTY_RESPONSE -> HttpStatus.BAD_GATEWAY;
            case UNKNOWN -> HttpStatus.INTERNAL_SERVER_ERROR;
        };

        ProblemDetail body = ProblemDetail.forStatusAndDetail(
                status, "Không thể xử lý yêu cầu AI ở thời điểm này.");
        body.setTitle("AI request failed");
        body.setProperty("code", error.getSafeCode());

        return ResponseEntity.status(status).body(body);
    }
}
```

Ánh xạ trên là ví dụ cho API đồng bộ. Ứng dụng có thể chọn `503` cho provider tạm thời không sẵn sàng hoặc một status khác theo hợp đồng API. Lỗi provider authentication là lỗi server gọi upstream, vì vậy không trả `401` cho người dùng cuối như thể credential của họ sai.

Không đưa `error.getMessage()`, stack trace, provider response body, API key hoặc prompt vào `ProblemDetail`. Có thể thêm correlation ID để người dùng cung cấp khi cần hỗ trợ.

Với lỗi input validation, nên trả field và mã lỗi có thể hành động nhưng không tiết lộ dữ liệu nội bộ. Với nội dung bị model từ chối theo safety policy, trả trạng thái nghiệp vụ phù hợp thay vì gộp vào lỗi gateway.

## 15. Xử lý lỗi trong streaming

Với `Flux<String>`, lỗi có thể xảy ra trước chunk đầu tiên hoặc sau khi một phần nội dung đã được gửi. Trước khi response bắt đầu, server có thể trả status lỗi thông thường. Sau khi HTTP response đã commit, server thường không thể đổi status code; client có thể chỉ thấy stream kết thúc bất thường.

Nếu giao diện cần phân biệt kết thúc thành công và lỗi, hãy định nghĩa event contract rõ ràng, chẳng hạn `delta`, `completed` và `error`. Không chèn thông báo lỗi kỹ thuật vào nội dung văn bản như thể đó là câu trả lời của model.

Không retry toàn bộ stream sau khi đã phát một phần nội dung nếu client sẽ nối phần thử lại vào phần cũ. Nếu retry được phép, hãy đánh dấu attempt mới và quy định client reset nội dung hoặc bắt đầu stream mới.

Khi client cancel, dừng công việc downstream và giải phóng tài nguyên khi adapter hỗ trợ. Không ghi lỗi cancellation như một outage của provider nếu nguyên nhân là người dùng đóng kết nối.

## 16. Logging, metrics và tracing

Log cần đủ để điều tra nhưng không được biến thành nơi lưu dữ liệu nhạy cảm.

Thông tin thường hữu ích:

- Correlation ID hoặc trace ID.
- Provider, model và endpoint logic đã chọn.
- Loại lỗi nội bộ và mã lỗi upstream đã được lọc.
- HTTP status upstream nếu có.
- Thời gian kết nối, thời gian chờ response và tổng latency.
- Số lần retry, fallback và circuit breaker state.
- Token usage hoặc request ID nếu provider trả.
- Policy version và loại tác vụ.

Không ghi API key, authorization header, raw prompt, toàn bộ response, audio bytes hoặc dữ liệu cá nhân theo mặc định. Nếu cần lưu mẫu để đánh giá, phải có masking, quyền truy cập, mục đích và thời hạn lưu trữ rõ ràng.

Metrics nên theo dõi tỷ lệ lỗi theo loại, provider và model, latency p50/p95/p99, rate limit, retry count, fallback rate và output conversion failure rate. Tránh dùng user ID hoặc prompt text làm label có cardinality cao.

## 17. Kiểm thử phân loại và xử lý lỗi

Nên kiểm thử riêng từng lớp lỗi thay vì chỉ kiểm tra một exception tổng quát.

| Nhóm test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Configuration | Thiếu model hoặc timeout không hợp lệ. | Ứng dụng fail fast hoặc validation báo rõ property. |
| Authentication | Provider trả 401/403. | Phân loại provider auth, không retry và không trả 401 giả cho caller. |
| Connection | DNS/connect reset hoặc timeout. | Phân loại kết nối/timeout và retry theo policy. |
| Rate limit | Provider trả 429 và `Retry-After`. | Chờ đúng policy, giới hạn attempts. |
| Provider unavailable | Provider trả 5xx. | Circuit breaker và fallback nếu được phép. |
| Model/request | Model ID sai hoặc option không hỗ trợ. | Không retry; báo lỗi cấu hình/request. |
| Conversion | JSON lỗi, thiếu field hoặc enum lạ. | Báo output conversion failure và không dùng object chưa hợp lệ. |
| Empty response | Không có generation hoặc text rỗng. | Xử lý theo hợp đồng, không giả định thành công. |
| Streaming | Lỗi sau một phần chunk hoặc client cancel. | Event/termination đúng contract, cleanup tài nguyên. |
| Security | Exception chứa secret hoặc raw prompt. | Log và HTTP body không làm lộ dữ liệu. |

Unit test có thể mock adapter hoặc gateway để tạo từng loại lỗi. Integration test kiểm tra cách provider adapter ánh xạ response thật. Không cần gọi provider thật cho mọi nhánh lỗi; dùng stub hoặc mock HTTP server cho các status và response đã biết.

## 18. Ví dụ unit test cho policy retry

Có thể kiểm thử việc chỉ retry lỗi được đánh dấu retryable:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class AiServiceExceptionTest {

    @Test
    void distinguishesRetryableAndNonRetryableFailures() {
        AiServiceException timeout = new AiServiceException(
                AiFailureKind.TIMEOUT, true, "AI_TIMEOUT",
                "Provider response timeout", null);

        AiServiceException invalidModel = new AiServiceException(
                AiFailureKind.MODEL_NOT_FOUND, false, "AI_MODEL_NOT_FOUND",
                "Configured model is unavailable", null);

        assertTrue(timeout.isRetryable());
        assertFalse(invalidModel.isRetryable());
    }
}
```

Đây là unit test cho metadata phân loại nội bộ. Cần thêm test cho translator để chứng minh từng exception/status upstream được ánh xạ đúng loại và retryability. Nếu policy thay đổi theo provider hoặc error code, lưu các case đó trong test matrix.

## 19. Quy trình điều tra một lỗi production

Khi một request thất bại, có thể điều tra theo thứ tự:

1. Tìm correlation ID và xác định thời điểm, endpoint nghiệp vụ.
2. Xác định request đã qua validation và routing chưa.
3. Xác định provider/model thực tế và policy version.
4. Xem lỗi xảy ra khi kết nối, chờ provider hay chuyển đổi response.
5. Kiểm tra status/error code upstream đã được lọc và retry history.
6. Kiểm tra circuit breaker, quota và latency của provider.
7. Nếu là conversion error, kiểm tra schema/finish reason và fixture an toàn.
8. Xác định có side effect hoặc output partial đã được phát hành chưa.
9. Chỉ thay đổi cấu hình/policy sau khi tái hiện và kiểm thử nhánh lỗi.

Không yêu cầu người dùng gửi lại dữ liệu nhạy cảm qua kênh hỗ trợ chỉ để điều tra. Dùng request ID, metadata đã che và mẫu tái hiện không chứa dữ liệu thật khi có thể.

## 20. Ghi nhớ

Lỗi trong Spring AI có thể đến từ cấu hình, xác thực, kết nối, rate limit, provider/model, request hoặc chuyển đổi đầu ra. Phân loại lỗi ở adapter thành loại nội bộ giúp service chọn đúng hành động và không phụ thuộc exception của một provider.

Chỉ retry lỗi tạm thời với backoff, jitter, số lần và deadline giới hạn. Không retry lỗi credential, model không tồn tại hoặc request không hợp lệ. Fallback phải giữ nguyên policy dữ liệu và capability. Trả lỗi HTTP an toàn, ghi log có cấu trúc nhưng không làm lộ secret/prompt, và kiểm thử riêng từng nhánh cùng tình huống streaming bị ngắt.

## Câu hỏi tự kiểm tra

1. Vì sao lỗi provider 401 không nên được trả thành 401 cho người dùng cuối?
2. Phân biệt lỗi kết nối, lỗi model/request và lỗi chuyển đổi output.
3. Những lỗi nào thường không nên retry và vì sao?
4. Khi nào fallback sang model khác là không an toàn?
5. Vì sao structured output parse thành công vẫn cần business validation?
6. Điều gì thay đổi khi lỗi streaming xảy ra sau khi server đã gửi chunk đầu tiên?
