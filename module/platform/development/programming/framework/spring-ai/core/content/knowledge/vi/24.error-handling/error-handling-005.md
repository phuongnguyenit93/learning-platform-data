# Retry, giãn cách tăng dần và giới hạn số lần thử

Khi ứng dụng Spring AI gọi model hoặc provider, một số lỗi chỉ tồn tại trong thời gian ngắn: giới hạn tốc độ, gateway quá tải, kết nối bị reset hoặc request timeout. Retry cho phép ứng dụng thử lại những thao tác có khả năng thành công sau một khoảng chờ. Tuy nhiên, thử lại mọi lỗi hoặc thử liên tục có thể làm tăng chi phí model, khuếch đại sự cố và tạo side effect trùng lặp.

Một chính sách retry tốt cần trả lời bốn câu hỏi: lỗi nào được phép thử lại, chờ bao lâu trước lần tiếp theo, tối đa thử bao nhiêu lần và khi nào phải dừng vì hết thời gian hoặc người gọi đã hủy request. Với tích hợp Spring AI, cần xem xét thêm việc gọi model có thể tính phí, đầu ra không tất định và streaming có thể đã phát một phần nội dung trước khi lỗi xảy ra.

## 1. Vì sao cần retry có kiểm soát?

Một request đến provider có thể thất bại vì nhiều nguyên nhân:

- Mạng tạm thời mất kết nối hoặc kết nối bị đóng giữa chừng.
- Provider trả HTTP 429 do vượt rate limit.
- Provider hoặc gateway trả HTTP 5xx trong lúc quá tải.
- Request timeout vì model mất nhiều thời gian xử lý.
- DNS, TLS hoặc connection pool gặp lỗi tạm thời.
- Dịch vụ phụ trợ như vector store hoặc tool backend tạm thời không khả dụng.

Retry hữu ích khi lỗi có thể tự hết sau một khoảng thời gian. Nếu lỗi do API key sai, model không tồn tại, request vượt giới hạn context hoặc tham số không hợp lệ, gửi lại cùng request thường vẫn thất bại. Những lỗi này cần sửa cấu hình hoặc dữ liệu đầu vào.

Retry cũng không miễn phí. Một lần gọi model có thể tiêu thụ token và tạo chi phí ngay cả khi ứng dụng không nhận được kết quả cuối. Nếu nhiều instance cùng retry tức thời, chúng có thể tạo thêm tải đúng lúc provider đang quá tải.

## 2. Phân loại lỗi trước khi thử lại

Không nên đặt retry cho mọi Exception. Hãy chuẩn hóa lỗi từ Spring AI/provider thành các nhóm mà ứng dụng hiểu:

| Nhóm lỗi | Ví dụ | Có nên retry? |
|---|---|---|
| Lỗi mạng tạm thời | Connection reset, connect timeout, DNS lỗi tạm thời | Thường có, nếu request còn trong deadline |
| Rate limit | HTTP 429, quota ngắn hạn | Có, tuân theo Retry-After hoặc backoff |
| Provider quá tải | HTTP 500, 502, 503, 504 | Thường có, với số lần giới hạn |
| Request timeout | Provider xử lý quá thời gian cho phép | Có thể, nếu thao tác an toàn và còn ngân sách thời gian |
| Xác thực/phân quyền | HTTP 401, 403, API key sai | Không; sửa credential hoặc quyền |
| Request không hợp lệ | HTTP 400, model không hỗ trợ option | Không; sửa request |
| Vượt context/output limit | Prompt quá dài hoặc giới hạn model | Không retry nguyên trạng; cần rút gọn hoặc đổi cấu hình |
| Nội dung bị từ chối | Provider/model trả refusal | Không retry để tìm cách vượt chính sách |
| Lỗi nghiệp vụ | Không tìm thấy đơn hàng, người dùng không có quyền | Không |
| Client cancel | Người dùng đóng kết nối hoặc hủy request | Không tiếp tục công việc đã bị hủy |

Các mã HTTP trên là gợi ý phổ biến. Provider có thể dùng mã hoặc exception riêng; ví dụ 5xx không phải lúc nào cũng retry an toàn, còn một số lỗi 4xx có thể biểu diễn rate limit hoặc trạng thái tạm thời. Hãy ưu tiên error code và tài liệu của provider thay vì chỉ nhìn status code.

Trong Spring AI, các integration có thể ném exception theo abstraction chung hoặc exception riêng của provider. Một lớp adapter ở biên ứng dụng nên phân loại chúng thành lỗi retryable/non-retryable để chính sách không phụ thuộc vào từng loại exception rải rác trong service.

Ví dụ hai exception nghiệp vụ:

~~~java
public class RetryableAiProviderException extends RuntimeException {
    public RetryableAiProviderException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class NonRetryableAiException extends RuntimeException {
    public NonRetryableAiException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Lớp adapter provider có thể bắt exception gốc, đọc status/error code và ánh xạ sang hai nhóm trên. Không nên bọc mọi lỗi thành RetryableAiProviderException, vì như vậy retry policy sẽ lặp cả lỗi credential hoặc request sai.

## 3. Exponential backoff là gì?

Exponential backoff tăng khoảng chờ sau mỗi lần thất bại. Thay vì thử lại ngay lập tức, ứng dụng chờ lâu dần để provider có thời gian phục hồi và giảm số request đồng thời.

Một công thức thường dùng:

\[
d_n = \min(d_{\max}, d_0 \times m^{n-1})
\]

Trong đó:

- \(d_n\): thời gian chờ trước lần retry thứ \(n\).
- \(d_0\): khoảng chờ ban đầu.
- \(m\): hệ số nhân, thường lớn hơn 1.
- \(d_{\max}\): thời gian chờ tối đa.

Ví dụ với khoảng chờ ban đầu 200 ms, multiplier 2 và max delay 2 giây:

| Lần retry | Khoảng chờ danh nghĩa |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 2.000 ms (đã chạm mức tối đa) |

Backoff giúp giảm nhịp request khi provider gặp sự cố. Nhưng nếu mọi instance đều dùng cùng lịch chờ, chúng có thể thức dậy và gửi request cùng lúc. Đây là lý do cần thêm jitter.

## 4. Jitter giúp tránh retry đồng loạt

Jitter thêm một lượng ngẫu nhiên vào khoảng chờ để các client không retry cùng thời điểm. Một cách phổ biến là full jitter:

\[
d_n^{actual} \sim U(0, d_n)
\]

Nghĩa là chọn ngẫu nhiên một khoảng từ 0 đến giới hạn backoff của lần đó. Một biến thể khác là equal jitter, giữ một phần cố định và ngẫu nhiên phần còn lại. Thư viện có thể cung cấp cách tính jitter riêng; cần ghi rõ thuật toán để kết quả benchmark có thể so sánh.

Ví dụ, nếu backoff danh nghĩa là 800 ms và dùng full jitter, thời gian chờ thực tế có thể nằm trong khoảng 0–800 ms. Jitter không làm tăng số lần thử; nó chỉ phân tán thời điểm retry.

Nếu provider gửi header Retry-After, hãy ưu tiên tuân theo thời gian provider yêu cầu trong phạm vi deadline của ứng dụng. Giá trị có thể biểu diễn số giây hoặc một HTTP-date tùy giao thức. Không nên retry sớm hơn chỉ vì backoff cục bộ ngắn hơn.

## 5. Phân biệt số lần thử và số lần retry

Hai cách gọi dễ bị nhầm:

- **Attempt:** một lần thực thi, bao gồm cả lần gọi ban đầu.
- **Retry:** một lần gọi lại sau lần đầu thất bại.

Nếu cấu hình tối đa 3 attempts, tổng cộng có 3 lần gọi: 1 lần đầu và tối đa 2 lần retry. Một số API thư viện đặt tên maxAttempts theo tổng số lần gọi; một số API reactive dùng maxRetries cho số lần gọi lại sau lần đầu.

Luôn kiểm tra ngữ nghĩa của thư viện đang dùng. Khi viết tài liệu cấu hình hoặc dashboard, nên ghi rõ “3 attempts (1 initial + 2 retries)” để tránh sai lệch.

## 6. Đặt giới hạn số lần thử và deadline

Retry cần có giới hạn ở nhiều cấp:

1. **Max attempts:** số lần thực thi tối đa cho một thao tác.
2. **Per-attempt timeout:** thời gian tối đa cho mỗi lần gọi provider.
3. **Overall deadline:** tổng thời gian mà request nghiệp vụ được phép tiêu thụ, bao gồm cả các khoảng backoff.
4. **Concurrency limit:** số request đồng thời được phép gửi tới provider.
5. **Retry budget:** giới hạn tỷ lệ hoặc số lượng retry trong một khoảng thời gian để không khuếch đại tải.

Không nên chỉ cấu hình max attempts mà bỏ qua deadline. Ví dụ 4 attempts, mỗi lần timeout 20 giây và các khoảng chờ tăng dần có thể khiến một HTTP request chờ quá lâu. Nếu client chỉ chờ 10 giây, retry policy cần dừng trước khi deadline của client hết.

Một request chỉ nên retry khi còn đủ thời gian cho ít nhất một lần thử tiếp theo. Khi deadline đã hết, trả lỗi timeout đã chuẩn hóa và ghi nhận nguyên nhân cuối cùng.

## 7. Cấu hình RetryTemplate cho lời gọi đồng bộ

Với luồng đồng bộ dùng ChatClient.call(), có thể bao quanh thao tác bằng Spring Retry RetryTemplate. Ví dụ sau dùng ba attempts tổng cộng, exponential backoff và chỉ retry exception đã được phân loại:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class AiRetryConfiguration {

    @Bean
    RetryTemplate aiRetryTemplate() {
        return RetryTemplate.builder()
            .maxAttempts(3)
            .exponentialBackoff(200, 2.0, 2_000)
            .retryOn(RetryableAiProviderException.class)
            .build();
    }
}
~~~

maxAttempts(3) ở Spring Retry bao gồm lần gọi đầu tiên. Với cấu hình này, ứng dụng có tối đa 1 lần gọi ban đầu và 2 lần retry. exponentialBackoff đặt khoảng chờ ban đầu 200 ms, multiplier 2 và max interval 2.000 ms.

Ví dụ service:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

@Service
public class RetryingAiService {

    private final ChatClient chatClient;
    private final RetryTemplate aiRetryTemplate;

    public RetryingAiService(
            ChatClient.Builder builder,
            RetryTemplate aiRetryTemplate) {
        this.chatClient = builder.build();
        this.aiRetryTemplate = aiRetryTemplate;
    }

    public String answer(String question) {
        return aiRetryTemplate.execute(context ->
            chatClient.prompt()
                .user(question)
                .call()
                .content()
        );
    }
}
~~~

Ví dụ chỉ retry khi exception thoát khỏi callback là RetryableAiProviderException. Vì vậy, cần có adapter hoặc error translator ánh xạ exception thực tế của provider trước khi nó đến RetryTemplate. Nếu ChatClient ném exception gốc chưa được ánh xạ, chính sách này sẽ không retry exception đó.

RetryTemplate ở ví dụ không minh họa jitter, Retry-After hoặc deadline tổng thể. Với production, hãy bổ sung policy/backoff phù hợp và đảm bảo timeout của HTTP client/provider nhỏ hơn thời gian còn lại của request. API builder và dependency Spring Retry cần khớp phiên bản dự án.

## 8. Retry trong Reactor với retryWhen

Với API reactive hoặc streaming, có thể dùng Reactor retryWhen. Ví dụ sau cho phép tối đa 2 lần retry sau lần subscribe đầu tiên, dùng exponential backoff, jitter và chỉ retry trước khi nội dung đầu tiên được phát:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.util.retry.Retry;

@Service
public class RetryingStreamService {

    private final ChatClient chatClient;

    public RetryingStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return Flux.defer(() -> {
            AtomicBoolean contentSent = new AtomicBoolean(false);

            return Flux.defer(() -> chatClient.prompt()
                    .user(question)
                    .stream()
                    .content())
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isEmpty()) {
                        contentSent.set(true);
                    }
                })
                .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                    .maxBackoff(Duration.ofSeconds(2))
                    .jitter(0.5)
                    .filter(error ->
                        !contentSent.get() && isRetryable(error)));
        });
    }

    private boolean isRetryable(Throwable error) {
        return error instanceof RetryableAiProviderException;
    }
}
~~~

Retry.backoff(2, ...) dùng 2 lần retry sau lần subscribe đầu tiên. contentSent được tạo trong Flux.defer bên ngoài retry, nên giữ trạng thái của một subscriber xuyên suốt các lần resubscribe nhưng không bị chia sẻ giữa các request khác nhau.

Khi chunk đầu tiên đã được phát xuống client, code ngừng retry. Nếu retry toàn bộ nguồn sau khi đã gửi một phần nội dung, lần gọi mới có thể tạo câu trả lời khác và client sẽ nhận phần đầu bị lặp hoặc ghép hai câu trả lời không nhất quán. Nếu cần tiếp tục sau khi đã phát nội dung, phải có giao thức resume và lưu output/cursor; gọi lại model không phải resume.

Không retry khi subscriber đã cancel. Cũng cần kiểm tra timeout và cancellation của adapter provider vì việc resubscribe có thể tạo một request tính phí mới.

## 9. Dùng retry tích hợp của provider và tránh retry chồng lớp

Một số Spring AI provider starter có cấu hình retry riêng cho request HTTP đến provider. Tên property, mặc định và nhóm exception được retry phụ thuộc vào phiên bản Spring AI và integration đang dùng. Hãy kiểm tra tài liệu của starter hiện tại trước khi bật.

Có thể chọn một trong hai ranh giới chính:

- Retry ở adapter/provider khi cần xử lý các lỗi HTTP và kết nối trước khi kết quả đi vào tầng nghiệp vụ.
- Retry ở service/use case khi cần chính sách theo tác vụ, deadline, idempotency hoặc kết hợp nhiều dịch vụ.

Tránh vô tình bật nhiều lớp retry. Ví dụ provider adapter có 3 attempts, RetryTemplate bên ngoài có 3 attempts và gateway cũng retry 2 lần có thể tạo ra nhiều lần gọi hơn dự kiến. Nếu mỗi lớp retry độc lập, số request tối đa có thể nhân lên.

Hãy xác định một nơi chịu trách nhiệm retry chính, ghi rõ lớp nào có thể retry và tính tổng số lần gọi tối đa trên toàn pipeline. Những lớp khác nên truyền lỗi đã chuẩn hóa lên để chính sách trung tâm quyết định.

## 10. Retry an toàn với side effect

Gọi model để sinh văn bản thường không cập nhật trực tiếp database nghiệp vụ, nhưng vẫn có thể tiêu thụ quota và chi phí. Tool calling làm vấn đề phức tạp hơn: một lần model request có thể gọi tool tạo đơn hàng, gửi email, thanh toán hoặc thay đổi trạng thái.

Nếu request bị timeout sau khi tool đã thực hiện thành công nhưng trước khi ứng dụng nhận kết quả, retry toàn bộ hội thoại có thể gọi tool lần nữa. Đây là tình huống “không biết kết quả” (ambiguous outcome), không thể xử lý chỉ bằng backoff.

Với tool có side effect:

1. Dùng idempotency key ổn định cho một hành động nghiệp vụ.
2. Lưu trạng thái thực thi và kết quả theo key.
3. Khi retry, kiểm tra hành động đã hoàn tất hay chưa trước khi thực thi lại.
4. Tách bước chuẩn bị/preview khỏi bước commit nếu cần người dùng xác nhận.
5. Không retry lỗi quyền, lỗi validation hoặc lỗi nghiệp vụ.

Ví dụ, công cụ tạo thanh toán nên nhận một idempotency key do backend quản lý. Nếu provider thanh toán đã xử lý giao dịch nhưng phản hồi bị mất, lần gọi lại cùng key phải trả kết quả giao dịch cũ thay vì tạo giao dịch thứ hai.

## 11. Xử lý HTTP 429 và Retry-After

HTTP 429 thường báo rằng client gửi quá nhiều request trong một khoảng thời gian. Nếu response có Retry-After, ứng dụng nên đợi ít nhất khoảng thời gian được chỉ định trước khi gửi lại, trong giới hạn deadline của request.

Các bước xử lý:

1. Đọc status/error code và header Retry-After nếu provider trả về.
2. Chuyển giá trị thành thời gian chờ hợp lệ; xử lý cả dạng số giây và HTTP-date nếu cần.
3. Áp dụng max delay và overall deadline.
4. Thêm jitter nếu phù hợp với hợp đồng provider, nhưng không retry sớm hơn thời điểm provider cho phép.
5. Giới hạn số lần thử và ghi nhận rate limit metric.

Rate limit không chỉ giải quyết bằng retry. Cần giảm concurrency, điều tiết tốc độ gọi, áp dụng queue hoặc token bucket và phân bổ quota theo tenant/use case. Nếu hệ thống liên tục chạm 429, tăng max attempts chỉ làm request chờ lâu và tốn tài nguyên hơn.

## 12. Kết hợp timeout, circuit breaker và concurrency limit

Retry xử lý lỗi ngắn hạn; circuit breaker giúp ngừng gọi một dependency đang lỗi liên tục. Concurrency limit ngăn quá nhiều request cùng lúc chiếm tài nguyên hoặc vượt quota.

Một luồng bảo vệ thường có:

- Timeout cho mỗi lần gọi provider.
- Deadline tổng thể cho use case.
- Retry có backoff/jitter và max attempts.
- Circuit breaker mở khi tỷ lệ lỗi vượt ngưỡng.
- Bulkhead hoặc concurrency limit để giới hạn số request đồng thời.
- Rate limiter để điều tiết theo quota.

Thứ tự các decorator có thể ảnh hưởng hành vi. Ví dụ circuit breaker đặt bên ngoài retry có thể đếm một request nghiệp vụ là một lần lỗi sau khi hết retry; đặt bên trong có thể đếm từng attempt. Hãy chọn thứ tự theo metric và mục tiêu bảo vệ, sau đó kiểm thử bằng tình huống lỗi mô phỏng.

Không dùng retry thay cho circuit breaker khi provider đang lỗi kéo dài. Khi circuit breaker mở, trả lỗi nhanh hoặc chuyển sang fallback đã được thiết kế rõ ràng.

## 13. Retry và streaming: không phát lại nội dung đã gửi

Với ChatClient.stream(), lỗi có thể xuất hiện trước chunk đầu tiên hoặc sau khi một số chunk đã được gửi. Hai trường hợp cần chính sách khác nhau:

| Thời điểm lỗi | Hành vi đề xuất |
|---|---|
| Trước nội dung đầu tiên | Có thể retry nếu lỗi retryable và còn deadline |
| Sau khi đã phát delta | Không tự retry toàn bộ stream |
| Client cancel | Dừng upstream, không retry |
| Provider gửi terminal error | Phân loại lỗi và trả trạng thái phù hợp |

Nếu API dùng SSE, sau khi đã phát start hoặc delta, response HTTP đã commit. Nếu lỗi xảy ra, gửi event lỗi theo hợp đồng rồi đóng stream. Không khởi động lại model và nối output mới vào phần cũ.

Một giải pháp nâng cao là lưu delta cùng sequence vào event store. Khi client mất kết nối, server có thể phát lại những event đã lưu từ cursor. Đây là replay output cũ, không phải retry model generation.

## 14. Cấu hình ví dụ theo môi trường

Nên đưa các giá trị retry vào cấu hình để có thể điều chỉnh theo môi trường:

~~~yaml
app:
  ai:
    retry:
      max-attempts: 3
      initial-backoff: 200ms
      max-backoff: 2s
      multiplier: 2.0
      jitter: 0.5
      attempt-timeout: 8s
      overall-deadline: 15s
~~~

Đây là cấu trúc cấu hình riêng của ứng dụng minh họa, không phải property chuẩn mặc định của Spring AI. Có thể bind vào ConfigurationProperties rồi xây dựng RetryTemplate, Reactor Retry hoặc policy của thư viện resilience đang dùng.

Không đặt các giới hạn quá cao chỉ để giảm số lỗi hiển thị. Giá trị phù hợp phụ thuộc SLA, timeout của client, giới hạn provider, độ dài prompt/output và chi phí. Production và test nên dùng cấu hình riêng để benchmark không tạo tải ngoài dự kiến.

## 15. Quan sát và ghi nhận retry

Mỗi request nên có telemetry đủ để biết retry có giúp phục hồi hay đang khuếch đại sự cố:

- Provider, model và use case.
- Số attempt và số retry thực tế.
- Nhóm lỗi, HTTP status/error code đã chuẩn hóa.
- Backoff được chọn và có áp dụng Retry-After hay không.
- Thời gian từng attempt và tổng thời gian request.
- Kết quả cuối cùng: success, exhausted, timeout, cancel hoặc circuit open.
- Token usage/chi phí nếu provider trả về và dữ liệu đó có thể ghi nhận an toàn.

Nên theo dõi tỷ lệ request thành công sau retry, retry exhaustion rate, số 429, số 5xx, tổng retry theo provider và latency p95/p99. Tránh dùng prompt, user ID hoặc request ID làm metric label có cardinality cao. Dùng correlation ID trong trace/log và che nội dung nhạy cảm.

Nếu số retry tăng nhanh, đó có thể là dấu hiệu provider quá tải hoặc cấu hình concurrency không phù hợp. Cần điều tra nguyên nhân gốc thay vì chỉ tăng giới hạn thử lại.

## 16. Kiểm thử retry policy

Không nên kiểm thử retry bằng cách gọi model thật nhiều lần trong unit test. Hãy dùng mock/fake để kiểm tra số lần gọi, thời gian chờ và phân loại lỗi:

1. Lỗi retryable rồi thành công: xác minh lần gọi lại và kết quả cuối.
2. Lỗi non-retryable: xác minh chỉ gọi một lần.
3. Luôn lỗi retryable: xác minh dừng đúng max attempts.
4. Timeout: xác minh deadline không bị vượt quá.
5. 429 có Retry-After: xác minh không retry trước thời điểm cho phép.
6. Client cancel: xác minh không phát sinh lần retry mới.
7. Stream lỗi sau delta: xác minh không resubscribe và không lặp nội dung.
8. Tool side effect: xác minh idempotency ngăn thao tác trùng.

Với backoff có jitter, không nên assert một thời gian ngẫu nhiên chính xác. Hãy inject clock/random hoặc kiểm tra khoảng hợp lệ. Dùng virtual time cho Reactor khi kiểm thử retry reactive để không phải chờ thật.

Ví dụ unit test cho RetryTemplate với lỗi tạm thời:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.retry.support.RetryTemplate;

class AiRetryPolicyTest {

    @Test
    void shouldSucceedAfterTransientFailures() {
        RetryTemplate retryTemplate = RetryTemplate.builder()
            .maxAttempts(3)
            .fixedBackoff(1)
            .retryOn(RetryableAiProviderException.class)
            .build();

        AtomicInteger attempts = new AtomicInteger();

        String result = retryTemplate.execute(context -> {
            if (attempts.incrementAndGet() < 3) {
                throw new RetryableAiProviderException(
                    "Temporary provider failure", null);
            }
            return "ok";
        });

        assertThat(result).isEqualTo("ok");
        assertThat(attempts).hasValue(3);
    }
}
~~~

Test này dùng backoff cố định rất ngắn để chạy nhanh và kiểm tra ngữ nghĩa maxAttempts của Spring Retry. Cấu hình production có thể dùng exponential backoff, jitter, timeout và classifier riêng.

## 17. Các lỗi thiết kế retry thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Retry mọi exception | Lặp lỗi cấu hình, auth và validation | Chỉ retry nhóm lỗi tạm thời đã phân loại |
| Retry tức thời | Tăng tải đúng lúc provider quá tải | Exponential backoff và jitter |
| Không có max attempts | Request kéo dài hoặc lặp vô hạn | Đặt attempt limit và deadline |
| Nhầm attempts với retries | Gọi nhiều hơn dự kiến | Ghi rõ lần đầu + số lần retry |
| Bật retry ở nhiều tầng | Số request nhân lên | Chọn một lớp điều phối chính và tính tổng số lần gọi |
| Retry stream sau khi đã phát delta | Nội dung bị lặp hoặc ghép hai câu trả lời khác nhau | Chỉ retry trước first content hoặc dùng replay đã lưu |
| Retry tool có side effect không idempotent | Thanh toán, email hoặc cập nhật bị thực hiện trùng | Idempotency key và xác nhận |
| Bỏ qua Retry-After | Vi phạm rate limit tiếp tục | Tuân thủ thời gian provider yêu cầu |
| Không ghi telemetry | Khó biết retry có cải thiện hay làm nặng sự cố | Theo dõi attempt, lỗi, backoff và kết quả cuối |

## 18. Quy trình xây dựng chính sách retry

1. Xác định ranh giới thao tác cần retry: provider call, tool call hay toàn bộ use case.
2. Phân loại lỗi thành retryable và non-retryable.
3. Chọn số attempts tối đa, khoảng chờ ban đầu, multiplier và max delay.
4. Bổ sung jitter và tôn trọng Retry-After nếu provider trả về.
5. Đặt timeout mỗi attempt và overall deadline.
6. Kiểm tra idempotency trước khi retry thao tác có side effect.
7. Với streaming, chỉ retry trước khi phát nội dung hoặc dùng replay output đã lưu.
8. Tránh retry chồng lớp giữa provider, service và gateway.
9. Ghi metrics/traces cho từng attempt và kết quả cuối.
10. Kiểm thử lỗi tạm thời, lỗi vĩnh viễn, timeout, cancel và tình huống provider quá tải.

Retry, exponential backoff và attempt limit giúp ứng dụng Spring AI phục hồi trước lỗi tạm thời mà vẫn kiểm soát thời gian, chi phí và tải. Chỉ thử lại lỗi có khả năng phục hồi, chờ tăng dần có jitter, tôn trọng deadline và bảo đảm idempotency cho thao tác có tác động. Với streaming, cần dừng retry khi nội dung đã được gửi để tránh tạo câu trả lời trùng hoặc không nhất quán. Một chính sách được phân loại và quan sát rõ ràng sẽ giúp hệ thống bền vững hơn khi provider hoặc mạng gặp sự cố.
