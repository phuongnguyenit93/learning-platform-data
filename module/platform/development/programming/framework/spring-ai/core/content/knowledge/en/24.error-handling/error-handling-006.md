# Tránh thử lại chồng chéo giữa thư viện và ứng dụng

Khi một lời gọi Spring AI thất bại, request có thể được thử lại ở nhiều tầng: provider SDK, HTTP client, adapter của Spring AI, Reactor operator hoặc lớp resilience của ứng dụng. Nếu mỗi tầng tự đặt chính sách retry mà không biết tầng khác cũng đang retry, một thao tác người dùng có thể tạo ra nhiều request tới provider hơn dự kiến. Hệ quả là chi phí tăng, latency kéo dài, rate limit bị kích hoạt và hệ thống càng quá tải khi provider đang gặp sự cố.

Để tránh tình trạng này, ứng dụng cần xác định rõ tầng nào sở hữu retry cho từng loại lời gọi. Các tầng thấp có thể thực hiện một số phục hồi transport rất hẹp nếu được hiểu rõ, nhưng retry request ở cấp nghiệp vụ nên có một policy có chủ đích: phân loại lỗi, giới hạn số lần, backoff, deadline, idempotency và quan sát được từng attempt.

Bài học này phân tích retry chồng chéo trong Spring AI, cách phối hợp provider SDK/HTTP client/Reactor/application, các lỗi nên và không nên retry, cùng cách xử lý streaming, tool calling, timeout và kiểm thử.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các tầng có thể tự retry trong một lời gọi Spring AI.
- Giải thích vì sao retry lồng nhau làm số request nhân bội.
- Chọn một tầng sở hữu retry request-level và cấu hình các tầng còn lại phù hợp.
- Phân loại lỗi tạm thời, lỗi cấu hình và lỗi không thể khắc phục bằng retry.
- Thiết kế exponential backoff, jitter, giới hạn attempt và xử lý `Retry-After`.
- Phân biệt timeout từng attempt với deadline toàn request.
- Bảo vệ các thao tác không idempotent khỏi thực thi lặp.
- Tránh phát trùng chunk khi retry streaming và tránh lặp side effect của tool.
- Kết hợp retry với circuit breaker, bulkhead và fallback.
- Kiểm thử số lần gọi thực tế, thời gian chờ và chi phí phát sinh.

## 1. Retry có thể xuất hiện ở nhiều tầng

Một request qua Spring AI có thể đi qua nhiều lớp:

```mermaid
flowchart TD
    A[Use case / Application service] --> B[Resilience policy]
    B --> C[Spring AI ChatClient / ChatModel]
    C --> D[Provider adapter / SDK]
    D --> E[HTTP client / transport]
    E --> F[Provider API]
    F --> G[Model execution]
```

Tùy provider starter và cách cấu hình, một hoặc nhiều tầng có thể có retry:

- **Ứng dụng**: `Retry` của Reactor, Resilience4j Retry, Spring Retry hoặc code tự viết.
- **Spring AI/provider adapter**: adapter có thể sử dụng SDK hoặc cơ chế phục hồi riêng; hành vi cụ thể phụ thuộc phiên bản và provider.
- **Provider SDK**: một số SDK có retry cho lỗi mạng, rate limit hoặc server error.
- **HTTP client**: transport/proxy có thể retry một số request hoặc thao tác kết nối.
- **Gateway/service mesh**: hạ tầng có thể áp dụng retry ở ngoài tiến trình ứng dụng.

Không giả định Spring AI luôn retry hoặc luôn không retry. Hãy kiểm tra cấu hình thực tế của starter, SDK, HTTP client và hạ tầng đang chạy. Tên một lớp `ChatClient` không cho biết toàn bộ số attempt cuối cùng.

### Vì sao retry lồng nhau nguy hiểm?

Giả sử application cho phép tối đa 3 attempt và SDK cũng cho phép tối đa 3 attempt cho mỗi lần gọi SDK. Khi mọi attempt đều thất bại, một thao tác logic từ ứng dụng có thể tạo tối đa 9 request tới provider. Nếu HTTP layer lại có retry, tổng số request có thể tiếp tục nhân lên.

Khi các tầng có số attempt lần lượt là `a_1`, `a_2`, ..., `a_n`, số request tối đa trong trường hợp xấu có thể tiến gần:

\[
N_{requests} = \prod_{i=1}^{n} a_i
\]

Đây là mô hình worst-case khi mỗi tầng thực sự retry lại toàn bộ thao tác của tầng bên dưới. Hành vi thực tế phụ thuộc loại lỗi, cách SDK/transport phân loại request và việc attempt có được gửi tới provider hay chưa.

Ví dụ hai tầng, mỗi tầng cho phép 3 attempt tổng cộng:

| Tầng | Attempt tối đa |
|---|---:|
| Application | 3 |
| SDK cho mỗi application attempt | 3 |
| Tổng request tới SDK/provider trong worst case | 9 |

Nếu cấu hình dùng “3 retries” thay vì “3 attempts”, cần nhớ một lần gọi ban đầu cộng thêm ba lần thử lại có thể thành 4 attempt. Đọc rõ ý nghĩa tham số trong thư viện đang dùng.

## 2. Chọn tầng sở hữu retry

Với retry ở cấp request nghiệp vụ, application service thường có đủ ngữ cảnh để quyết định:

- Tác vụ có thể thực hiện lại không?
- Lỗi hiện tại có khả năng tạm thời không?
- Còn bao nhiêu thời gian trong deadline?
- Còn ngân sách và quota không?
- Có cần giữ nguyên provider/model hay được phép fallback?
- Request trước đã có thể tạo side effect hay chưa?

Vì vậy, một cách thiết kế dễ kiểm soát là chọn một tầng sở hữu retry request-level, thường là application resilience policy hoặc một lớp gateway dùng chung. Tắt hoặc thu hẹp retry request-level ở các tầng khác nếu cấu hình cho phép và nếu không cần thiết.

### Trách nhiệm nên được phân định

| Tầng | Trách nhiệm phù hợp | Cần tránh |
|---|---|---|
| Application policy | Quyết định retry theo task, deadline, budget và idempotency | Retry không giới hạn hoặc retry mọi exception |
| Spring AI/provider adapter | Chuyển đổi request/response và xử lý giao thức theo adapter | Không rõ hành vi retry ẩn khi application cũng retry |
| Provider SDK | Phục hồi lỗi transport hẹp nếu được cấu hình rõ | SDK retry cộng dồn với application retry ngoài kiểm soát |
| HTTP client | Kết nối, pool, timeout và lỗi transport | Retry POST đã gửi mà không hiểu semantics/idempotency |
| Gateway/service mesh | Chính sách hạ tầng được quản trị tập trung | Retry cùng request thêm một lần nữa mà app không biết |

Không nhất thiết phải tắt mọi retry ở tầng thấp. Ví dụ, một HTTP client có thể tự phục hồi lỗi kết nối trước khi request được gửi. Nhưng cần phân biệt loại phục hồi đó với việc gửi lại một request đã có thể được provider xử lý.

### Lập bản đồ retry trước khi bật policy

Trước khi thêm `retryWhen`, `@Retryable` hoặc Resilience4j Retry, hãy ghi lại:

1. Tầng nào hiện đang retry?
2. Retry cho những exception/status nào?
3. Tham số là số attempt tổng hay số retry bổ sung?
4. Backoff, jitter và thời gian chờ tối đa là bao nhiêu?
5. Có tôn trọng `Retry-After` không?
6. Retry có thể gửi lại request đã tới provider không?
7. Tổng deadline và số request tối đa của một thao tác là bao nhiêu?

Nếu chưa trả lời được những câu hỏi này, không nên thêm một lớp retry khác vào production.

## 3. Phân loại lỗi trước khi retry

Retry chỉ có ích khi lỗi có khả năng tự hết và request có thể được gửi lại an toàn. Không nên dùng một quy tắc chung như “bất kỳ exception nào cũng retry”.

### Lỗi thường có thể retry có điều kiện

- Một số lỗi kết nối hoặc reset mạng tạm thời.
- Một số timeout khi chưa nhận được response hoàn chỉnh.
- HTTP 429 khi provider yêu cầu giảm tốc độ và có thể cho biết thời gian chờ.
- Một số HTTP 5xx như 500, 502, 503 hoặc 504 tùy hợp đồng provider.
- Provider tạm thời unavailable hoặc quá tải.

Ngay cả các lỗi này cũng cần kiểm tra deadline, quota, idempotency và số lần đã thử. Timeout không chứng minh provider chưa xử lý request; có thể model đã chạy xong nhưng response bị mất trên đường về.

### Lỗi thường không nên retry nguyên request

| Lỗi | Vì sao không nên retry nguyên trạng |
|---|---|
| HTTP 400 / invalid request | Input hoặc options sai; gửi lại giống hệt vẫn lỗi |
| HTTP 401 / 403 | Credential hoặc quyền sai; retry không sửa được |
| Model/deployment không tồn tại | Cần sửa cấu hình hoặc model ID |
| Input vượt context/token limit | Cần rút gọn input hoặc đổi model có context phù hợp |
| Structured output parse/validation lỗi | Cần sửa prompt, xử lý output hoặc dùng policy repair riêng |
| Moderation/policy refusal | Không phải lỗi hạ tầng để retry nhằm né quyết định policy |
| Lỗi nghiệp vụ hoặc dữ liệu không hợp lệ | Cần sửa dữ liệu/quy trình |

Một số provider có status code riêng hoặc dùng cùng status cho nhiều tình huống. Hãy phân loại theo error code và tài liệu provider, không chỉ dựa vào status code tổng quát.

### Tạo bộ phân loại lỗi

Có thể gom lỗi provider thành các nhóm ổn định của ứng dụng:

```java
public enum ProviderFailureKind {
    TRANSIENT_NETWORK,
    RATE_LIMITED,
    TEMPORARY_SERVER_ERROR,
    TIMEOUT,
    INVALID_REQUEST,
    AUTHENTICATION,
    PERMISSION,
    MODEL_CONFIGURATION,
    CONTEXT_LIMIT,
    CONTENT_REFUSAL,
    UNKNOWN
}
```

Adapter của ứng dụng ánh xạ exception/provider response vào nhóm này. Policy retry chỉ xử lý những nhóm được cho phép. Không để mọi service tự phân tích chuỗi message của exception vì message có thể thay đổi và không phải hợp đồng ổn định.

## 4. Exponential backoff và jitter

Retry liên tục ngay lập tức có thể làm provider đang quá tải càng quá tải. Exponential backoff tăng dần thời gian chờ giữa các attempt:

\[
d_n = \min(d_{max}, d_0 \times 2^n)
\]

Trong đó:

- `d_0`: thời gian chờ ban đầu.
- `n`: số lần retry đã thực hiện, bắt đầu từ 0.
- `d_max`: thời gian chờ tối đa.

### Jitter

Nếu nhiều instance cùng retry sau một lỗi diện rộng, chúng có thể đồng loạt gọi lại provider tại cùng thời điểm. Jitter thêm độ ngẫu nhiên vào thời gian chờ để phân tán các request.

Một dạng full jitter phổ biến:

\[
d_{actual} \sim U(0, d_n)
\]

Trong đó `U` là phân phối đều. Có nhiều biến thể jitter; chọn cách phù hợp với thư viện và policy hiện tại.

### Giới hạn bắt buộc

Retry policy cần có:

- Số attempt tối đa.
- Backoff ban đầu và mức trần.
- Jitter.
- Tổng thời gian tối đa dành cho retry.
- Deadline toàn request.
- Bộ lọc loại lỗi được retry.
- Điều kiện dừng khi request bị cancel.

Không dùng backoff để che giấu lỗi cấu hình hoặc provider outage kéo dài. Khi lỗi liên tục, circuit breaker và cảnh báo vận hành phù hợp hơn.

## 5. Tôn trọng `Retry-After` và rate limit

Khi provider trả HTTP 429 hoặc một response rate limit khác, header `Retry-After` có thể cho biết thời điểm sớm nhất nên gửi lại. Giá trị có thể là số giây hoặc một HTTP date theo giao thức HTTP.

Policy nên:

1. Đọc `Retry-After` nếu SDK/adapter expose được.
2. Chuyển giá trị thành duration hợp lệ.
3. Kiểm tra duration không vượt quá deadline còn lại.
4. Nếu không có header, dùng backoff+jitter của ứng dụng.
5. Không retry nhanh hơn thời gian provider yêu cầu.

Nếu `Retry-After` dài hơn thời gian còn lại của request, nên trả lỗi rate limit hoặc đưa tác vụ vào queue/job thay vì giữ HTTP request mở vô thời hạn.

Không phải SDK nào cũng expose header trực tiếp qua exception. Nếu cần sử dụng header, hãy xác định cách adapter cung cấp response metadata; tránh parse message text không ổn định.

## 6. Ví dụ retry ở application với Reactor

Khi dùng API đồng bộ `ChatClient.call()` trong reactive pipeline, bọc lời gọi bằng `Mono.fromCallable` và chuyển sang scheduler phù hợp. Đặt `Mono.defer` để mỗi lần resubscribe thực sự tạo một lần gọi mới:

```java
private Mono<Answer> callProvider(String question) {
    return Mono.fromCallable(() -> chatClient.prompt()
            .user(question)
            .call()
            .entity(Answer.class))
        .subscribeOn(Schedulers.boundedElastic());
}

public Mono<Answer> answer(String question) {
    Retry retryPolicy = Retry.backoff(2, Duration.ofMillis(300))
        .maxBackoff(Duration.ofSeconds(3))
        .jitter(0.5)
        .filter(this::isRetryableFailure)
        .doBeforeRetry(signal -> log.warn(
            "Retrying AI request, retryIndex={}, failureType={}",
            signal.totalRetries() + 1,
            classifyFailure(signal.failure())
        ));

    return Mono.defer(() -> callProvider(question))
        .timeout(Duration.ofSeconds(15))
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(35));
}
```

Trong ví dụ:

- `Retry.backoff(2, ...)` cho phép tối đa hai lần retry bổ sung sau lần gọi đầu, tức tối đa ba attempt ở tầng này.
- `.timeout(15s)` giới hạn một attempt.
- `.timeout(35s)` giới hạn tổng thời gian ở phía caller, bao gồm các lần retry và khoảng backoff.
- `isRetryableFailure(...)` phải dựa trên loại lỗi đã phân loại, không trả `true` cho mọi exception.
- `callProvider(...)` phải được cấu hình để không cộng thêm một retry request-level không kiểm soát ở SDK/HTTP layer.

Đoạn code là ví dụ Reactor; import và API overload cụ thể cần khớp phiên bản Reactor trong dự án. Timeout ở Reactor có thể hủy subscription, nhưng không bảo đảm provider đã dừng generation nếu transport không hỗ trợ cancellation.

### Thứ tự operator có ý nghĩa

Trong ví dụ, timeout thứ nhất nằm trước `retryWhen`, nên mỗi attempt có giới hạn riêng. Timeout thứ hai nằm sau `retryWhen`, nên giới hạn tổng pipeline. Nếu chỉ đặt timeout từng attempt mà không có deadline ngoài, nhiều lần retry có thể kéo dài request lâu hơn SLA.

Nếu dùng `retryWhen` trên publisher đã phát dữ liệu, resubscribe có thể phát lại dữ liệu. Với `Mono` chỉ phát một kết quả sau khi hoàn tất, nguy cơ trùng output xuống caller thường dễ kiểm soát hơn; với `Flux` streaming cần policy riêng.

## 7. Retry và lời gọi đồng bộ

Với code imperative không dùng Reactor, có thể đặt retry ở một lớp application service hoặc resilience decorator. Điều quan trọng là số attempt, backoff và bộ lọc lỗi phải được cấu hình tại một nơi có thể quan sát.

Ví dụ pseudocode:

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return invokeChatClient();
    } catch (RuntimeException error) {
        if (!isRetryableFailure(error) || attempt == maxAttempts) {
            throw error;
        }

        sleep(backoffWithJitter(attempt));
    }
}
```

Đây chỉ là minh họa thuật toán, không nên tự viết vòng lặp `sleep` trong request thread production nếu có thư viện resilience phù hợp. Với Spring MVC/servlet, việc chờ backoff chiếm thread xử lý request; cân nhắc async execution hoặc job queue cho tác vụ dài.

Nếu dùng Resilience4j Retry, Spring Retry hoặc annotation như `@Retryable`, kiểm tra proxy boundary và thứ tự áp dụng với circuit breaker/time limiter. Tránh bọc cùng một method bằng cả annotation retry và `retryWhen` nếu không có chủ đích rõ ràng.

## 8. Timeout, retry và deadline tổng

Ba khái niệm cần tách biệt:

- **Connection timeout**: thời gian tối đa để thiết lập kết nối.
- **Per-attempt timeout**: thời gian tối đa cho một lần gọi provider.
- **Overall deadline**: tổng thời gian tối đa cho cả thao tác, bao gồm queue wait, retry và backoff.

Ví dụ nếu có ba attempt, mỗi attempt 15 giây và hai khoảng backoff tổng 3 giây, thời gian có thể vượt 48 giây chưa tính queue wait. Nếu SLA chỉ 30 giây, policy phải dừng sớm hơn hoặc giảm số attempt.

Trước mỗi lần retry, cần kiểm tra:

1. Request còn thời gian trong deadline không?
2. Có đủ ngân sách cho thêm một lần gọi không?
3. Lỗi có thực sự retryable không?
4. Request có thể được gửi lại an toàn không?
5. Client còn chờ kết quả hay đã cancel?

Không giữ request đồng bộ chờ backoff dài nếu có thể chuyển tác vụ sang job queue và trả trạng thái xử lý.

## 9. Idempotency và nguy cơ request bị thực thi hai lần

Retry có thể gửi lại request dù provider đã nhận và xử lý request đầu tiên nhưng response bị mất. Với model generation, lần gọi thứ hai có thể tạo output khác và phát sinh chi phí thêm. Không giả định generation là deterministic hoặc provider tự loại bỏ request trùng.

### Idempotency key

Nếu provider hỗ trợ idempotency key cho endpoint tương ứng, dùng cùng key cho các attempt của cùng một logical operation theo đúng hợp đồng provider. Không tự thêm header tùy ý và cho rằng provider sẽ hiểu.

Nếu provider không hỗ trợ idempotency:

- Tạo operation ID ở ứng dụng.
- Lưu trạng thái request và attempt.
- Tránh chạy song song nhiều attempt của cùng operation.
- Chỉ commit kết quả một lần sau khi xác định attempt được chọn.
- Cho phép người dùng kiểm tra trạng thái nếu timeout khiến kết quả không rõ.

### Retry model generation không giống retry đọc dữ liệu

Một GET đọc tài nguyên thường có semantics khác với POST tạo generation. Khi retry generation:

- Có thể phát sinh thêm chi phí.
- Có thể tạo nội dung khác.
- Có thể tiêu thụ quota mới.
- Có thể lặp tool call hoặc side effect nếu workflow không tách bạch.

Hãy coi mỗi attempt là một lần gọi có thể tính phí cho tới khi provider chứng minh được semantics idempotent.

## 10. Retry trong tool calling và workflow nhiều bước

Tool calling có thể gồm nhiều vòng:

1. Gọi model để yêu cầu tool.
2. Backend xác thực tool name và arguments.
3. Backend thực thi tool.
4. Gửi kết quả tool lại model.
5. Model tạo câu trả lời cuối.

Không retry toàn bộ workflow chỉ vì một bước cuối thất bại nếu làm vậy sẽ thực thi lại tool side effect. Ví dụ, tool tạo đơn hàng đã thành công nhưng response bị mất; retry cả workflow có thể tạo đơn hàng thứ hai.

Thiết kế phù hợp:

- Tách model call và tool execution thành các bước có trạng thái.
- Dùng idempotency key cho tool có side effect.
- Lưu tool call ID/operation ID và kết quả thực thi.
- Retry riêng bước có thể retry, không chạy lại các bước đã commit.
- Xác thực quyền ở backend ở mọi lần thực thi.
- Có compensation hoặc quy trình xử lý thủ công nếu không thể khôi phục.

Tương tự, trong workflow nhiều model, không nên retry cả chuỗi nếu chỉ một nhánh độc lập gặp lỗi. Có thể retry nhánh đó nếu input và side effect cho phép, rồi tổng hợp lại theo trạng thái workflow.

## 11. Retry trong streaming

Retry `Flux` có rủi ro đặc biệt. Nếu stream đã phát một số chunk rồi lỗi, `retryWhen` có thể subscribe lại nguồn và bắt đầu generation mới. Client có thể nhận các chunk đầu tiên hai lần hoặc trộn nội dung từ hai generation khác nhau.

Ví dụ tình huống:

```text
Attempt 1: "Spring AI" -> " cung cấp" -> ERROR
Attempt 2: "Spring AI" -> " hỗ trợ ..." -> COMPLETE

Nếu retry trong suốt, client có thể thấy:
"Spring AI cung cấpSpring AI hỗ trợ ..."
```

Các lựa chọn:

1. **Chỉ retry trước chunk đầu tiên**: nếu chưa phát dữ liệu ra downstream, có thể thử lại theo policy. Cần theo dõi cờ đã phát chunk và chỉ retry khi chưa phát.
2. **Không retry sau khi stream bắt đầu**: phát trạng thái lỗi rõ ràng và để client quyết định khởi tạo request mới.
3. **Thiết kế protocol resume**: dùng generation ID, sequence number và cursor nếu backend/provider hỗ trợ tiếp tục cùng một generation. Không giả định API chat streaming hỗ trợ resume.
4. **Buffer toàn bộ rồi mới trả**: cho phép retry trước khi phát, nhưng mất lợi ích streaming và tăng bộ nhớ/latency.

Với stream SSE, nên có event báo lỗi/kết thúc theo hợp đồng ứng dụng. Không nối hai generation thành một câu trả lời mà không đánh dấu ranh giới.

## 12. Retry, circuit breaker và bulkhead

Ba cơ chế có mục đích khác nhau:

| Cơ chế | Mục đích | Khi kích hoạt |
|---|---|---|
| Retry | Thử lại lỗi tạm thời | Một attempt thất bại nhưng có thể phục hồi |
| Circuit breaker | Ngừng gọi tuyến đang lỗi liên tục | Tỷ lệ lỗi/thời gian vượt ngưỡng trong cửa sổ đo |
| Bulkhead | Giới hạn tài nguyên dành cho một tuyến | Số request đồng thời đạt giới hạn |

Circuit breaker không thay thế retry. Khi breaker open, request thường bị từ chối nhanh thay vì tiếp tục retry provider. Bulkhead ngăn một provider chậm chiếm hết thread/connection của hệ thống.

### Thứ tự áp dụng

Thứ tự decorator ảnh hưởng cách đo lỗi và số attempt mà circuit breaker nhìn thấy. Nếu circuit breaker bọc ngoài retry, nó có thể xem toàn bộ logical operation là một lần gọi; nếu retry bọc ngoài breaker, mỗi attempt có thể được breaker ghi nhận riêng. Chọn thứ tự theo mục tiêu đo lường và kiểm tra tài liệu thư viện resilience đang dùng.

Không để retry tiếp tục gọi một provider khi circuit breaker đã open. Cũng không fallback vô hạn qua nhiều provider; fallback phải có danh sách hữu hạn, capability tương đương và data policy cho phép.

## 13. Retry và fallback không phải một việc

Retry thử lại cùng một tuyến/model sau lỗi tạm thời. Fallback chuyển sang tuyến/model khác khi policy cho phép. Hai thao tác có chi phí và rủi ro khác nhau.

Trước khi fallback, xác minh:

- Model dự phòng có capability cần thiết.
- Output contract có thể được xử lý giống nhau.
- Context limit đủ.
- Provider/region được phép nhận dữ liệu.
- Ngân sách còn đủ cho attempt mới.
- Không lặp side effect từ attempt trước.

Không fallback từ moderation refusal hoặc lỗi policy sang provider khác chỉ để tìm kết quả được chấp nhận. Không fallback từ lỗi input không hợp lệ mà không sửa input.

## 14. Quan sát retry và chi phí

Nên phân biệt logical request với provider attempt. Một logical request có thể có nhiều attempt và nhiều provider.

Theo dõi:

- Logical operation ID và attempt number.
- Provider, model và adapter version.
- Failure kind và HTTP status/error code đã chuẩn hóa.
- Thời gian mỗi attempt và tổng thời gian.
- Backoff duration và số lần retry.
- Retry-After được áp dụng hay không.
- Token usage/chi phí của từng attempt nếu provider báo.
- Fallback, circuit breaker state và bulkhead rejection.
- Kết quả cuối: success, exhausted, cancelled hoặc deadline exceeded.

Không ghi API key, Authorization header, raw prompt hoặc signed URL vào log. Tránh dùng operation ID, user ID hoặc prompt làm metric label có cardinality cao; giữ chúng trong log/trace có kiểm soát.

### Tính đúng chi phí

Nếu attempt đầu đã được provider xử lý nhưng response timeout, lần retry có thể tạo thêm usage. Chỉ tính chi phí từ response cuối cùng sẽ đánh giá thiếu. Khi provider expose usage theo attempt, ghi nhận từng attempt. Nếu usage không có, đánh dấu unavailable và dùng dữ liệu hóa đơn/provider dashboard để đối soát; không tự suy ra usage thực tế từ số ký tự.

## 15. Kiểm thử để phát hiện retry chồng chéo

### Kiểm thử số lần gọi

Mock provider client hoặc stub HTTP server để đếm request thực tế. Với một lỗi retryable, xác nhận số request đúng với policy đã chọn. Với lỗi non-retryable, xác nhận chỉ có một attempt ở application layer.

Quan trọng là kiểm tra request count tại ranh giới provider/HTTP client, không chỉ đếm số lần method service được gọi. SDK có thể tự retry bên trong một lần gọi method.

### Kiểm thử backoff và deadline

- Xác nhận thời gian chờ tăng theo policy và có jitter trong phạm vi.
- Xác nhận `Retry-After` được ưu tiên khi provider trả header.
- Xác nhận không bắt đầu attempt mới nếu deadline không còn đủ.
- Xác nhận tổng thời gian không vượt deadline theo tolerance của scheduler/test.
- Dùng virtual time của Reactor khi kiểm thử `retryWhen` để tránh chờ thật.

### Kiểm thử phân loại lỗi

Tạo test cho timeout, network error, 429, 5xx, 400, 401/403, model not found, context limit và content refusal. Xác nhận chỉ nhóm được cho phép mới retry.

### Kiểm thử idempotency và side effect

- Cùng operation ID không tạo hai bản ghi hoặc đơn hàng.
- Tool call đã thành công không bị thực thi lại khi bước model sau đó lỗi.
- Retry generation không ghi đè kết quả attempt đã được chọn.
- Cancellation không kích hoạt retry mới.

### Kiểm thử streaming

Giả lập stream phát chunk rồi lỗi. Xác nhận ứng dụng không âm thầm phát lại chunk từ đầu hoặc có protocol đánh dấu generation mới. Kiểm tra retry trước chunk đầu tiên riêng với lỗi sau khi đã phát dữ liệu.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Application và SDK cùng retry mà không kiểm kê | Request nhân bội, tăng chi phí | Chọn một owner request-level và kiểm soát retry tầng thấp |
| Nhầm retries với attempts | Số lần gọi vượt dự tính | Xác định lần gọi đầu có được tính vào tham số không |
| Retry mọi exception | Lặp lỗi cấu hình và input | Phân loại lỗi theo provider code và semantics |
| Retry 429 ngay lập tức | Làm provider quá tải hơn | Tôn trọng `Retry-After`, backoff và jitter |
| Chỉ có per-attempt timeout | Tổng request kéo dài quá SLA | Đặt overall deadline |
| Retry POST generation mà không xem idempotency | Sinh trùng, tính phí nhiều lần | Theo dõi operation và dùng idempotency nếu provider hỗ trợ |
| Retry toàn workflow có tool side effect | Thực hiện hành động hai lần | Retry riêng bước và idempotency cho tool |
| Retry Flux sau khi đã phát chunk | Client nhận nội dung trùng/lẫn generation | Chỉ retry trước emission hoặc thiết kế resume rõ ràng |
| Fallback sang provider chưa được duyệt | Vi phạm data policy | Kiểm tra provider allowlist và data residency |
| Không đo attempt riêng | Không thấy chi phí và lỗi ẩn | Ghi logical request cùng từng attempt |

## 17. Quy trình thiết kế retry cho Spring AI

Khi triển khai retry cho một tính năng Spring AI, có thể làm theo thứ tự:

1. Vẽ đường đi request từ application tới provider và liệt kê mọi tầng có retry.
2. Xác định tầng sở hữu retry request-level.
3. Tắt hoặc giới hạn retry trùng lặp ở SDK/HTTP/gateway nếu có thể cấu hình.
4. Chuẩn hóa lỗi provider thành nhóm retryable/non-retryable.
5. Đặt số attempt tối đa, backoff, jitter và xử lý `Retry-After`.
6. Đặt timeout từng attempt và deadline tổng.
7. Xác định idempotency semantics của generation và từng tool/side effect.
8. Thiết kế riêng retry cho `Mono`/request-response và `Flux`/streaming.
9. Phối hợp retry với circuit breaker, bulkhead và fallback có giới hạn.
10. Theo dõi từng attempt, usage, latency, backoff và kết quả cuối.
11. Kiểm thử số request ở ranh giới provider, non-retryable errors, deadline, idempotency và stream partial output.

## Kết luận

Retry chồng chéo xảy ra khi nhiều tầng cùng tự gửi lại một request mà không chia sẻ giới hạn hoặc trách nhiệm. Trong Spring AI, cần kiểm kê hành vi của application, provider adapter, SDK, HTTP client và hạ tầng trước khi thêm retry policy. Chọn một tầng sở hữu retry request-level, phân loại lỗi, giới hạn attempt và thời gian, dùng backoff+jitter, tôn trọng `Retry-After` và đặt deadline tổng.

Đặc biệt, model generation có thể tốn phí và tạo output khác nhau ở mỗi attempt; tool calling có thể lặp side effect; streaming có thể phát trùng chunk khi resubscribe. Vì vậy, retry phải đi cùng idempotency, trạng thái operation, circuit breaker, observability và kiểm thử số request thực tế. Mục tiêu là phục hồi lỗi tạm thời trong giới hạn có thể dự đoán, không làm một sự cố nhỏ trở thành cơn bão request.
