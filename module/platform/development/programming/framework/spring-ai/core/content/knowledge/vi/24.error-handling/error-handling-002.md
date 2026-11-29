# Phân biệt lỗi có thể thử lại với lỗi cần sửa yêu cầu

Khi ứng dụng Spring Boot gọi model qua Spring AI, request có thể thất bại vì mạng gián đoạn, provider quá tải, vượt rate limit, API key sai, model không hỗ trợ tham số hoặc prompt vượt giới hạn. Những lỗi này không có cùng cách khắc phục. Retry chỉ hữu ích khi nguyên nhân có khả năng tự hết; nếu request hoặc cấu hình sai, gửi lại nguyên request thường chỉ lặp lại lỗi và làm tăng độ trễ, chi phí.

Spring AI có hai exception tổng quát để biểu diễn tính tạm thời của lỗi truy cập model: `TransientAiException` và `NonTransientAiException`. Tuy nhiên, hành vi retry thực tế còn phụ thuộc integration, SDK của provider, HTTP client và cấu hình ứng dụng. Vì vậy, cần phân loại lỗi ở đúng tầng và kiểm tra tài liệu của provider đang dùng.

Bài này thuộc module SPRING_AI_CORE, tập trung tích hợp `ChatModel`, `ChatClient`, `Prompt` và các provider vào ứng dụng Spring Boot, đồng thời xử lý lỗi, kiểm thử và quan sát đầu ra không tất định. Các ví dụ API tham chiếu Spring AI 2.1.x.

## 1. Hai nhóm lỗi chính

### 1.1. Lỗi có thể thử lại (transient)

Lỗi transient là lỗi mà cùng một thao tác có thể thành công nếu thử lại sau một khoảng thời gian mà không cần thay đổi request. Nguyên nhân thường nằm ở trạng thái tạm thời của mạng hoặc dịch vụ:

- Kết nối bị reset hoặc tạm thời không thiết lập được.
- Read timeout hoặc gateway timeout.
- Provider trả HTTP 500, 502, 503 hoặc 504.
- HTTP 429 do giới hạn tốc độ tạm thời, nếu quota có thể phục hồi sau thời gian chờ.
- Provider đang triển khai, bảo trì hoặc quá tải trong thời gian ngắn.

Transient không có nghĩa chắc chắn retry sẽ thành công. Nó chỉ có nghĩa retry có cơ sở hợp lý sau khi áp dụng backoff và giới hạn số lần.

### 1.2. Lỗi không thể khắc phục bằng cách gửi lại nguyên request (non-transient)

Lỗi non-transient thường tiếp tục xảy ra cho đến khi ứng dụng sửa input, quyền, cấu hình hoặc lựa chọn model:

- Prompt rỗng, sai định dạng hoặc vi phạm giới hạn đầu vào.
- Context vượt giới hạn token của model.
- Tham số không được model hỗ trợ hoặc nằm ngoài phạm vi hợp lệ.
- API key sai, hết hạn hoặc thiếu quyền.
- Tên model không tồn tại hoặc không được tài khoản bật.
- Request dùng modality hoặc response format mà endpoint không hỗ trợ.
- Structured output không thể chuyển đổi vì dữ liệu không hợp lệ.

Một số lỗi cần sửa prompt; một số cần sửa cấu hình hoặc quyền truy cập. Cả hai đều không nên được retry vô hạn với cùng request.

## 2. Phân biệt retry với sửa yêu cầu

Bảng sau giúp chọn hành động ban đầu. Đây là hướng dẫn tổng quát; mã lỗi và error code của provider mới là căn cứ cuối cùng.

| Tình huống | Phân loại thường gặp | Hành động phù hợp |
|---|---|---|
| Connection reset, DNS tạm thời, read timeout | Transient | Retry giới hạn với backoff |
| HTTP 500/502/503/504 | Thường transient | Retry theo retry budget và deadline |
| HTTP 429 do rate limit | Có thể transient | Tôn trọng `Retry-After`, giảm tốc độ và thử lại |
| HTTP 429 do quota đã cạn | Cần chờ quota hoặc thay đổi gói | Không retry liên tục; báo quota/circuit state |
| HTTP 400 do JSON hoặc tham số sai | Non-transient | Sửa request hoặc options |
| Context length exceeded | Non-transient cho request hiện tại | Rút gọn context, chia tài liệu hoặc chọn model phù hợp |
| HTTP 401/403 | Non-transient | Kiểm tra API key, project, scope và quyền |
| HTTP 404 model không tồn tại | Non-transient | Sửa tên model hoặc quyền truy cập model |
| HTTP 413 payload quá lớn | Non-transient | Giảm kích thước file hoặc chia request |
| HTTP 422 validation/policy | Thường non-transient | Sửa nội dung hoặc xử lý refusal theo policy |
| Response parse thất bại | Thường không phải lỗi mạng | Kiểm tra output converter/schema; sửa prompt hoặc format |

Không chỉ dựa vào HTTP status. Một provider có thể dùng 400 cho nhiều loại lỗi khác nhau hoặc dùng 429 cho cả rate limit lẫn quota. Hãy đọc error code và response body có cấu trúc của provider trong adapter, rồi ánh xạ thành loại lỗi ứng dụng.

## 3. Exception hierarchy của Spring AI

Spring AI cung cấp hai exception trong package `org.springframework.ai.retry`:

- `TransientAiException`: lỗi truy cập model được xem là tạm thời; một lần gọi sau có thể thành công mà không cần sửa request.
- `NonTransientAiException`: lỗi truy cập model không tạm thời; retry cùng thao tác thường tiếp tục thất bại cho đến khi nguyên nhân được sửa.

Ví dụ import:

```java
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
```

Trong các integration sử dụng retry support của Spring AI, `ResponseErrorHandler` có thể chuyển lỗi HTTP thành một trong hai loại trên. `RetryTemplate` mặc định retry `TransientAiException` và `ResourceAccessException`; `ResourceAccessException` thường đại diện cho lỗi I/O như connection refused hoặc read timeout. `NonTransientAiException` không được retry bởi chính sách này.

Không phải mọi provider đều đi qua cùng `RetryTemplate`. Một số integration dùng retry riêng của SDK. Ví dụ OpenAI Java SDK có cấu hình `spring.ai.openai.max-retries`; Anthropic và Amazon Bedrock cũng có cơ chế retry từ SDK tương ứng. Luôn xem tài liệu của đúng integration thay vì giả định `spring.ai.retry` điều khiển mọi provider.

## 4. Phân loại lỗi HTTP và provider code

HTTP status là lớp tín hiệu đầu tiên. Error code, message có cấu trúc và ngữ cảnh request giúp xác định nguyên nhân chính xác hơn.

| HTTP status | Ví dụ nguyên nhân | Quyết định gợi ý |
|---:|---|---|
| 400 | Prompt/options sai, JSON không hợp lệ, context quá dài | Sửa request; không retry nguyên trạng |
| 401 | API key không hợp lệ hoặc thiếu | Sửa secret/credential |
| 403 | Không có quyền truy cập model/project | Sửa quyền hoặc model được phép |
| 404 | Model hoặc endpoint không tồn tại | Sửa tên model/URL |
| 408 | Request timeout phía server | Có thể retry nếu deadline còn và thao tác an toàn |
| 409 | Xung đột trạng thái hoặc request | Đọc error code; có thể cần đồng bộ trạng thái |
| 413 | Payload quá lớn | Giảm kích thước hoặc chia nhỏ input |
| 422 | Dữ liệu không thể xử lý hoặc bị policy từ chối | Sửa nội dung hoặc chuyển nhánh policy |
| 429 | Rate limit hoặc quota | Tôn trọng `Retry-After`; xác định quota còn khả năng phục hồi không |
| 500 | Lỗi nội bộ provider | Retry có giới hạn |
| 502/503/504 | Gateway/provider không khả dụng | Retry có backoff và deadline |

Các status trên không phải hợp đồng cố định giữa mọi provider. Ví dụ, policy refusal có thể được trả trong response body hoặc exception với status khác nhau. Adapter cần kiểm tra error code cụ thể, không suy ra refusal chỉ từ 400 hay 422.

### 4.1. Lưu thông tin lỗi có ích

Khi bắt exception, nên giữ:

- Provider và model đã gọi.
- HTTP status và provider error code nếu có.
- Application request ID và provider request ID nếu có.
- Nhóm lỗi chuẩn hóa: transient, invalid request, authentication, quota, policy hoặc unknown.
- Thời điểm, số lần thử và thời gian chờ.

Không log API key, Authorization header, toàn bộ prompt hoặc dữ liệu nhạy cảm. Message của exception có thể chứa một phần request hoặc dữ liệu provider; hãy làm sạch trước khi ghi log.

## 5. Cấu hình retry của Spring AI

Với những integration sử dụng retry support của Spring AI, có thể cấu hình nhóm property `spring.ai.retry`. Ví dụ giới hạn ba lần retry và rút ngắn backoff:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 1s
        multiplier: 2
        max-interval: 8s
      on-client-errors: false
```

Trong cấu hình của Spring AI, `max-attempts` được mô tả là số lần retry sau lần gọi đầu tiên đối với retry mechanism này. Vì vậy, giá trị 3 có thể tạo tối đa bốn lần gọi: một lần ban đầu và ba lần retry. Kiểm tra tài liệu đúng phiên bản để tránh nhầm số lần thử tổng với số lần retry.

Các property thường gặp:

| Property | Ý nghĩa |
|---|---|
| `spring.ai.retry.max-attempts` | Số lần retry tối đa sau lần gọi đầu |
| `spring.ai.retry.backoff.initial-interval` | Khoảng chờ ban đầu |
| `spring.ai.retry.backoff.multiplier` | Hệ số tăng khoảng chờ theo cấp số nhân |
| `spring.ai.retry.backoff.max-interval` | Giới hạn khoảng chờ tối đa |
| `spring.ai.retry.on-client-errors` | Có coi lỗi HTTP 4xx là transient để retry hay không |
| `spring.ai.retry.on-http-codes` | Danh sách HTTP status cần retry |
| `spring.ai.retry.exclude-on-http-codes` | Danh sách HTTP status loại khỏi retry |

`on-client-errors` mặc định là false trong retry configuration được tài liệu Spring AI mô tả. Không bật true một cách tổng quát vì nhiều lỗi 4xx cần sửa request hoặc credential. Nếu cần retry một status đặc biệt, cấu hình allowlist rõ ràng bằng `on-http-codes` và loại trừ lỗi không nên retry bằng `exclude-on-http-codes`, sau khi kiểm tra provider contract.

### 5.1. Retry riêng của provider SDK

Một số integration không sử dụng các property `spring.ai.retry` cho request của chúng:

| Integration | Cơ chế retry |
|---|---|
| OpenAI | OpenAI Java SDK; `spring.ai.openai.max-retries` mặc định là 3 theo tài liệu integration |
| Anthropic | Anthropic Java SDK; cấu hình retry theo property của integration/SDK |
| Amazon Bedrock | AWS SDK retry strategy |
| Các integration khác | Có thể dùng Spring AI `RetryTemplate` hoặc cơ chế riêng |

Khi SDK và ứng dụng cùng có retry, tổng số request có thể lớn hơn dự kiến. Ví dụ, nếu SDK thử lại ba lần và tầng ngoài cũng thử lại ba lần, số lần provider nhận request có thể tăng theo tích số của hai lớp. Chỉ đặt retry ở một tầng nếu có thể; nếu phải dùng nhiều tầng, hãy tính tổng attempt budget.

## 6. Exponential backoff và jitter

Gửi lại request ngay lập tức có thể làm provider đang quá tải nhận thêm nhiều request cùng lúc. Exponential backoff tăng thời gian chờ sau mỗi lần thất bại:

\[
d_n = \min(d_{max}, d_0 \times m^{n-1})
\]

Trong đó:

- `d0`: thời gian chờ ban đầu.
- `m`: hệ số nhân.
- `dmax`: khoảng chờ tối đa.
- `n`: số thứ tự lần retry.

Ví dụ với 1 giây, hệ số 2 và giới hạn 8 giây: thời gian chờ lần lượt là 1, 2, 4, 8 giây.

**Jitter** thêm một độ ngẫu nhiên nhỏ vào khoảng chờ để nhiều instance không retry cùng thời điểm. Một cách đơn giản là chọn ngẫu nhiên trong một khoảng từ 0 đến backoff đã tính. Nếu thư viện retry hiện tại không hỗ trợ jitter, có thể thêm ở tầng resilience của ứng dụng.

Nếu provider trả `Retry-After`, hãy tôn trọng giá trị đó theo hợp đồng HTTP/provider, đồng thời bảo đảm không vượt deadline của request hoặc job.

## 7. Retry budget, timeout và circuit breaker

Retry cần được giới hạn bởi tổng thời gian mà ứng dụng sẵn sàng chờ. Nếu mỗi lần gọi có timeout 30 giây và ứng dụng retry nhiều lần, một request HTTP có thể kéo dài hàng phút.

Thiết kế nên có:

- Timeout cho kết nối và response.
- Số lần retry tối đa.
- Backoff tối đa và jitter.
- Deadline tổng thể cho use case.
- Circuit breaker để tạm ngừng gọi provider đang lỗi liên tục.
- Bulkhead hoặc giới hạn concurrency để tránh chiếm hết thread/connection.
- Fallback hoặc trạng thái pending nếu nghiệp vụ cho phép.

Circuit breaker không phải retry. Retry thử lại một thao tác; circuit breaker ngăn gọi một dịch vụ đang được xác định là không khỏe trong một khoảng thời gian, sau đó cho phép một số request thăm dò.

Nếu có hàng đợi xử lý nền, hãy lưu trạng thái job và thời điểm thử tiếp theo thay vì giữ HTTP connection mở trong suốt quá trình backoff.

## 8. Khi nào cần sửa request?

Lỗi non-transient cần một thay đổi cụ thể trước lần gọi tiếp theo. Một số cách sửa thường gặp:

| Lỗi | Thay đổi cần làm |
|---|---|
| Context quá dài | Rút gọn, chunk tài liệu, tóm tắt trước hoặc chọn context window lớn hơn |
| Model không hỗ trợ option | Bỏ option hoặc chọn model có capability phù hợp |
| Temperature/top-p không hợp lệ | Dùng giá trị nằm trong phạm vi model cho phép |
| JSON schema không hợp lệ | Sửa schema, kiểu dữ liệu hoặc converter |
| Input media không được hỗ trợ | Chuyển sang model/provider hỗ trợ modality hoặc chuyển đổi định dạng |
| API key/permission lỗi | Sửa secret, project, organization hoặc quyền model |
| Model không tồn tại | Chọn tên model đúng với endpoint và tài khoản |
| Prompt bị policy từ chối | Xem lại mục tiêu và nội dung theo policy; không retry để né từ chối |

### 8.1. Không sửa request bằng cách xóa tùy tiện nội dung

Khi prompt bị từ chối, không tự động loại bỏ từ khóa nhạy cảm hoặc viết lại yêu cầu theo cách nhằm né safety filter. Hãy phân biệt nội dung không hợp lệ với nội dung hợp lệ bị nhận diện sai. Nếu người dùng có thể chỉnh sửa, trả thông báo phù hợp và cho họ chủ động điều chỉnh.

Với context quá dài, chỉ rút gọn phần không liên quan và giữ lại các dữ kiện cần thiết. Không cắt ngẫu nhiên đầu hoặc cuối tài liệu nếu điều đó có thể làm mất điều kiện, cảnh báo hoặc ngữ cảnh quan trọng.

## 9. Xử lý exception ở service boundary

Application service hoặc adapter nên ánh xạ exception Spring AI/provider sang lỗi ứng dụng. Ví dụ:

```java
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.stereotype.Component;

@Component
public class AiCallAdapter {

    private final ChatModel chatModel;

    public AiCallAdapter(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse call(Prompt prompt) {
        try {
            return chatModel.call(prompt);
        }
        catch (TransientAiException ex) {
            throw new AiProviderTemporarilyUnavailableException(
                "AI provider tạm thời không khả dụng", ex);
        }
        catch (NonTransientAiException ex) {
            throw new AiRequestRejectedException(
                "AI provider không chấp nhận request", ex);
        }
    }
}
```

`AiProviderTemporarilyUnavailableException` và `AiRequestRejectedException` là exception do ứng dụng định nghĩa. Ví dụ này minh họa cách phân loại tổng quát; implementation thực tế cần xử lý cả exception từ SDK/provider và các lỗi khác như response rỗng, timeout ở HTTP client hoặc lỗi chuyển đổi.

Không bắt mọi `RuntimeException` rồi đổi thành transient. Nếu không biết nguyên nhân, giữ nhóm `UNKNOWN` và ghi nhận cause để điều tra. Retry một lỗi lập trình như `NullPointerException` chỉ làm che giấu bug.

### 9.1. Error contract cho HTTP API

Controller nên trả mã lỗi ổn định của ứng dụng, không trả exception class hoặc message nội bộ của provider:

| Lỗi nội bộ | HTTP status gợi ý | Error code công khai |
|---|---:|---|
| Input DTO sai | 400 | `VALIDATION_FAILED` |
| Context/model option không hợp lệ | 422 | `AI_REQUEST_INVALID` |
| Credential/configuration lỗi | 500 hoặc 503 theo trách nhiệm hệ thống | `AI_CONFIGURATION_ERROR` |
| Provider tạm thời không khả dụng | 503 | `AI_PROVIDER_UNAVAILABLE` |
| Rate limit của ứng dụng | 429 | `REQUEST_RATE_LIMITED` |
| Quota provider hết | 503 hoặc trạng thái domain riêng | `AI_PROVIDER_QUOTA_EXCEEDED` |
| Output rỗng/không thể chuyển đổi | 502 | `AI_INVALID_RESPONSE` |
| Nội dung bị từ chối theo policy | 422 hoặc trạng thái domain phù hợp | `CONTENT_REJECTED` |

Đây là quy ước API gợi ý. Hãy phân biệt quota của người dùng ứng dụng với quota credential/provider. Hai tình huống có thể cần HTTP status và hướng dẫn khắc phục khác nhau.

## 10. Retry và tính idempotent

Một lần gọi model thường tạo kết quả mới và có thể phát sinh chi phí. Nếu client timeout, ứng dụng không biết chắc provider đã xử lý xong hay chưa. Retry có thể tạo thêm một kết quả và thêm một khoản phí.

Đối với use case có side effect, rủi ro lớn hơn:

- Model yêu cầu gửi email hoặc tạo ticket qua tool.
- Agent gọi tool cập nhật dữ liệu rồi request timeout trước khi nhận response.
- Job bị worker xử lý lại sau khi worker cũ đã hoàn tất một phần.

Các biện pháp:

- Tạo application request ID hoặc job ID ổn định.
- Dùng idempotency key cho API nội bộ có side effect nếu hệ thống hỗ trợ.
- Lưu trạng thái từng bước và kết quả tool execution.
- Kiểm tra trạng thái trước khi thực hiện lại hành động.
- Tách bước sinh nội dung khỏi bước thực thi side effect.
- Không retry toàn bộ agent loop khi chưa biết tool đã chạy hay chưa.

Retry một lời gọi model có thể chấp nhận được nếu chỉ tạo text; retry một giao dịch thanh toán hoặc cập nhật hồ sơ mà không có idempotency có thể gây hậu quả nghiêm trọng.

## 11. Streaming có giới hạn retry riêng

Retry streaming phức tạp hơn call đồng bộ. Khi một `Flux` đã phát một phần nội dung rồi lỗi, resubscribe có thể kích hoạt một lần gọi model mới và phát lại từ đầu. Client có thể nhận nội dung trùng hoặc hai câu trả lời khác nhau nối tiếp nhau.

Các nguyên tắc:

- Trước khi phát chunk đầu tiên, retry có thể được xem xét nếu publisher/provider cho phép và chưa có side effect.
- Sau khi đã phát nội dung, không tự động retry rồi nối output mới vào stream cũ.
- Nếu cần thử lại, kết thúc stream hiện tại với error event và tạo request/job mới có ID riêng.
- Không giả định retry policy của provider áp dụng cho streaming; một số integration chỉ áp dụng cho API đồng bộ.
- Khi client hủy stream, phân biệt cancellation với provider failure; cancellation không phải lý do để tự động gửi lại.

Với SSE, event contract nên có `requestId`, `delta`, `complete` và `error`. Không phát `complete` nếu stream kết thúc do lỗi.

## 12. Structured output: lỗi schema không phải lỗi mạng

Nếu model trả JSON sai cú pháp, sai kiểu hoặc thiếu trường, retry mạng không giải quyết được nguyên nhân. Đây là lỗi output/conversion và cần một cơ chế riêng:

1. Kiểm tra JSON Schema và kiểu Java đích.
2. Dùng provider-native structured output khi model hỗ trợ.
3. Dùng `validateSchema()` hoặc validation advisor nếu phù hợp để model sửa output theo lỗi schema.
4. Chạy Bean Validation và business validation sau khi deserialize.
5. Nếu vẫn thất bại, trả lỗi output có kiểm soát hoặc chuyển review.

`validateSchema()` có thể tạo thêm lần gọi model để sửa output, nhưng đây là self-correction retry, khác với retry do lỗi mạng. Cần giới hạn số lần và tính token/cost riêng. Không dùng retry network để che giấu lỗi schema.

## 13. Provider fallback và sửa cấu hình

Fallback sang provider khác có thể hữu ích khi provider chính tạm thời không khả dụng, nhưng không nên dùng để bỏ qua lỗi request hoặc policy refusal.

Trước khi fallback, kiểm tra:

- Provider dự phòng hỗ trợ cùng modality và capability cần thiết.
- Prompt, model options và structured output được ánh xạ tương đương.
- Dữ liệu được phép chuyển sang provider dự phòng theo chính sách bảo mật.
- Quota, latency và chi phí của provider dự phòng.
- Error category của provider chính thực sự là outage/rate limit có thể phục hồi.

Không fallback tự động khi API key sai, model không có quyền, schema sai hoặc nội dung bị từ chối. Những trường hợp đó cần sửa cấu hình/request hoặc xử lý theo policy.

## 14. Kiểm thử chiến lược retry

Dùng mock/fake để kiểm tra số lần gọi và cách ánh xạ lỗi, không cần gọi model thật cho mọi tình huống.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Lần đầu transient, lần hai thành công | Trả kết quả thành công và số lần thử đúng |
| Transient liên tục quá budget | Dừng sau giới hạn, trả lỗi provider tạm thời |
| Non-transient | Không retry nguyên request |
| 401/403 | Không retry; báo lỗi cấu hình/quyền |
| 429 có `Retry-After` | Chờ theo chính sách và không vượt deadline |
| 429 quota cạn | Không retry liên tục; đánh dấu quota exhausted |
| Timeout sau khi provider có thể đã xử lý | Không tạo side effect trùng; kiểm tra idempotency |
| Stream lỗi sau một phần delta | Không nối kết quả retry vào stream cũ |
| JSON/schema không hợp lệ | Đi vào validation/self-correction path, không phải network retry |
| SDK và tầng ngoài đều có retry | Xác minh tổng số lần gọi thực tế không vượt ngân sách |

Ví dụ unit test cho service phân loại exception:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.retry.NonTransientAiException;

class AiCallAdapterTest {

    @Test
    void doesNotConvertInvalidRequestIntoRetryableError() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(org.mockito.ArgumentMatchers.any(Prompt.class)))
            .thenThrow(new NonTransientAiException("Invalid request"));

        AiCallAdapter adapter = new AiCallAdapter(model);

        assertThrows(AiRequestRejectedException.class,
            () -> adapter.call(new Prompt("test")));
    }
}
```

Test trên xác minh mapping ở adapter. Test cho retry template cần kiểm tra số lần gọi và khoảng chờ bằng clock/scheduler giả hoặc policy ngắn dành riêng cho test, tránh dùng delay dài trong unit test.

### 14.1. Kiểm thử với provider thật

Integration test có chọn lọc nên xác minh:

- API key và model có quyền hoạt động.
- Provider trả error code như tài liệu mô tả.
- Timeout và rate limit được ánh xạ đúng.
- Model không hỗ trợ option bị xử lý như lỗi request.
- Provider retry SDK và Spring AI retry không bị nhân lên ngoài dự kiến.

Không tạo tải lớn để thử rate limit trên tài khoản production. Dùng môi trường test, mock server hoặc provider sandbox nếu có.

## 15. Observability và vận hành

Để hiểu retry có đang giúp hay làm hệ thống tệ hơn, theo dõi:

- Số lần gọi ban đầu và số lần retry theo provider/model.
- Tỷ lệ transient/non-transient/unknown.
- HTTP status và provider error code.
- Backoff duration, timeout và tổng latency.
- Số request bị circuit breaker chặn.
- Tỷ lệ thành công sau retry.
- Token usage và chi phí phát sinh từ lần gọi lặp.
- Số lỗi output/schema riêng với lỗi kết nối.

Metrics nên dùng nhãn có cardinality thấp như provider, model family, error category và operation. Không dùng prompt, user ID hoặc request ID làm nhãn metric. Request ID phù hợp hơn trong trace/log có kiểm soát.

Nếu tỷ lệ thành công sau retry thấp, hãy xem lại phân loại lỗi và provider. Nếu phần lớn retry kết thúc bằng 400/401/403, policy retry đang quá rộng hoặc adapter ánh xạ lỗi chưa đúng.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Request sai vẫn được gửi nhiều lần | Coi mọi exception là transient | Chỉ retry exception/status được allowlist |
| 429 liên tục | Không đọc `Retry-After` hoặc quota đã cạn | Chờ theo header, giảm concurrency hoặc xử lý quota |
| 401/403 lặp lại | Credential/quyền sai | Dừng retry và sửa cấu hình |
| Tổng số request cao hơn cấu hình | SDK và tầng ứng dụng cùng retry | Tính attempt budget toàn chuỗi và chỉ giữ một tầng retry khi có thể |
| Request kéo dài quá lâu | Nhiều lần retry cộng timeout và backoff | Đặt deadline tổng thể và giới hạn attempts |
| Client nhận text trùng trong stream | Resubscribe sau khi đã phát delta | Không retry rồi nối stream cũ; tạo request mới |
| Chi phí tăng sau timeout | Provider đã xử lý nhưng client không nhận response | Dùng job ID/idempotency và theo dõi trạng thái |
| JSON sai bị retry mạng | Nhầm lỗi conversion với lỗi transport | Dùng schema validation/self-correction riêng |
| Fallback chạy khi request sai | Không phân biệt outage với lỗi permanent | Chỉ fallback cho lỗi provider tạm thời được xác định |

## 17. Tự kiểm tra kiến thức

1. Phân biệt `TransientAiException` và `NonTransientAiException`.
2. Vì sao HTTP 429 có thể là rate limit tạm thời hoặc quota đã cạn?
3. Tại sao không nên retry mọi lỗi 4xx?
4. Những integration nào có thể dùng retry của Spring AI và integration nào dùng retry từ SDK?
5. `spring.ai.retry.max-attempts` được tính theo số lần retry hay tổng số lần gọi trong retry mechanism được tài liệu mô tả?
6. Exponential backoff và jitter giúp giảm tải provider như thế nào?
7. Vì sao cần retry budget và deadline tổng thể?
8. Phân biệt retry do lỗi mạng với self-correction retry của structured output.
9. Vì sao retry streaming sau khi đã phát delta có thể làm client nhận nội dung trùng?
10. Những điều kiện nào cần kiểm tra trước khi fallback sang provider khác?

## Kết luận

Retry chỉ phù hợp khi lỗi có khả năng tự phục hồi. `TransientAiException` và lỗi I/O là tín hiệu để xem xét retry; `NonTransientAiException` thường yêu cầu sửa request hoặc cấu hình. Tuy nhiên, mỗi integration có thể dùng cơ chế retry riêng, vì vậy hãy phân loại dựa trên exception, HTTP status và provider error code. Dùng backoff, jitter, `Retry-After`, retry budget và deadline để kiểm soát tải; kiểm tra idempotency để tránh side effect hoặc chi phí trùng; tách lỗi structured output và policy refusal khỏi lỗi mạng. Khi request sai, hãy sửa nguyên nhân trước khi gọi lại.

## Tài liệu tham khảo

- [Spring AI 2.1.x – Retry guide](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html)
- [Spring AI API – TransientAiException](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/retry/TransientAiException.html)
- [Spring AI API – NonTransientAiException](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/retry/NonTransientAiException.html)
- [Spring AI API – RetryUtils](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/retry/RetryUtils.html)
- [Spring AI 2.1.x – OpenAI Chat retry properties](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring Framework – REST client error handling](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
