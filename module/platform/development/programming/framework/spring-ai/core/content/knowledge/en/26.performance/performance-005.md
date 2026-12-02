# Giới hạn đồng thời và điều tiết lưu lượng

Khi nhiều người dùng cùng gọi model AI, ứng dụng có thể vượt giới hạn request hoặc token của provider, làm tăng thời gian chờ, cạn connection, tăng chi phí và khiến các request mới thất bại. Chỉ giới hạn số request mỗi giây là chưa đủ: một request có thể chạy vài giây, tiêu thụ nhiều token hoặc giữ kết nối trong suốt thời gian streaming.

Một hệ thống Spring Boot tích hợp Spring AI cần phối hợp nhiều cơ chế: giới hạn số lời gọi đang chạy, điều tiết tốc độ gửi request, quản lý ngân sách token, giới hạn hàng đợi, phân bổ công bằng giữa tenant và phản ứng theo quota của provider.

Spring AI cung cấp metadata usage/rate limit và observability để ứng dụng theo dõi hoạt động model. Việc admission control, quota nội bộ, concurrency và fairness vẫn cần được thiết kế ở tầng ứng dụng hoặc gateway. Ví dụ trong bài tham chiếu Spring AI 2.1.x.

## 1. Phân biệt concurrency, rate limit và token budget

Ba giới hạn này kiểm soát các khía cạnh khác nhau:

| Cơ chế | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Concurrency limit | Có bao nhiêu lời gọi được chạy cùng lúc? | Tối đa 12 request đang chờ model phản hồi |
| Request rate limit | Trong một khoảng thời gian có thể bắt đầu bao nhiêu request? | Tối đa 60 request mỗi phút |
| Token budget | Có thể tiêu thụ bao nhiêu token trong một khoảng thời gian? | Tối đa 100.000 token mỗi phút |
| Queue capacity | Có bao nhiêu request được chấp nhận chờ xử lý? | Tối đa 40 job đang chờ |

Một semaphore giới hạn concurrency không bảo đảm RPM. Ví dụ, nếu mỗi request hoàn thành trong 50 ms, 12 permit có thể cho phép hàng trăm request mỗi giây. Ngược lại, rate limiter 60 RPM không ngăn 60 request cùng bắt đầu trong một thời điểm nếu cấu hình cho phép burst.

Token budget cũng khác request rate: một prompt có thể dùng vài trăm token, prompt khác có thể chứa hàng chục nghìn token. Hai request được tính như nhau theo RPM nhưng có chi phí và mức tiêu thụ quota rất khác nhau.

## 2. Ước lượng concurrency ban đầu

Định luật Little cung cấp một cách ước lượng số request đang ở trạng thái xử lý:

\[
L = \lambda \times W
\]

Trong đó:

- `L`: số request trung bình đang xử lý.
- `λ`: tốc độ request hoàn tất hoặc được tiếp nhận, tính theo request/giây ở trạng thái ổn định.
- `W`: thời gian xử lý trung bình, tính bằng giây.

Ví dụ, nếu hệ thống nhận trung bình 5 request/giây và một lời gọi AI mất trung bình 4 giây, số request đang chờ model phản hồi vào khoảng 20. Đây là điểm bắt đầu để thử nghiệm concurrency, không phải giá trị cấu hình production mặc định.

Khi chọn giới hạn, cần đo thêm p95/p99 latency, thời gian chờ trong queue, thời lượng streaming, token/request và giới hạn provider. Một số request rất dài có thể giữ permit lâu hơn nhiều so với trung bình.

## 3. Các tầng điều tiết lưu lượng

Một luồng admission control có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Client request] --> B[Authentication / tenant]
    B --> C[Per-user and per-tenant rate limit]
    C --> D[Validate input and estimate token cost]
    D --> E[Bounded admission queue]
    E --> F[Provider/model concurrency gate]
    F --> G[Request and token budget]
    G --> H[Spring AI ChatClient / ChatModel]
    H --> I[Provider API]
    I --> J[Usage and rate-limit metadata]
    J --> K[Reconcile budget and metrics]
    K --> L[Release permit / complete job]
```

Mỗi tầng giải quyết một vấn đề:

1. **Per-user/tenant limit:** ngăn một người dùng chiếm hết năng lực hệ thống.
2. **Input validation/token estimation:** từ chối prompt quá lớn trước khi gọi provider.
3. **Bounded queue:** giới hạn số request được phép chờ.
4. **Concurrency gate:** giới hạn số request đồng thời tới từng provider/model.
5. **Request/token budget:** giữ tốc độ và mức tiêu thụ trong quota nội bộ.
6. **Reconciliation:** so sánh token dự kiến với usage thực tế và cập nhật bộ đếm.

Không nhất thiết mọi ứng dụng đều cần đủ sáu tầng. Hãy bắt đầu từ giới hạn provider và rủi ro vận hành của use case, sau đó bổ sung tầng kiểm soát cần thiết.

## 4. Giới hạn số lời gọi đang chạy bằng Semaphore

`Semaphore` của Java là cách đơn giản để giới hạn số lời gọi đồng thời trong một JVM. Mỗi request lấy một permit trước khi gọi model và trả permit trong `finally` khi lời gọi kết thúc.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class LimitedChatService {

    private final ChatClient chatClient;
    private final Semaphore permits = new Semaphore(12, true);

    public LimitedChatService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new AiCapacityExceededException(
                    "Hệ thống AI đang bận, hãy thử lại sau");
            }

            return chatClient.prompt()
                .user(question)
                .call()
                .content();
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new AiCapacityExceededException(
                "Yêu cầu bị gián đoạn khi chờ năng lực xử lý", ex);
        }
        finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`AiCapacityExceededException` là exception do ứng dụng định nghĩa. `tryAcquire` có timeout giúp request không chờ vô hạn. Semaphore công bằng (`true`) ưu tiên thread đã chờ lâu hơn khi có permit, nhưng không thay thế cơ chế phân bổ công bằng giữa tenant.

Semaphore này chỉ có hiệu lực trong một instance JVM. Nếu ứng dụng chạy 5 replica và mỗi replica có 12 permit, tổng số request đồng thời có thể lên tới 60. Giới hạn toàn hệ thống cần được đặt ở gateway hoặc dùng bộ đếm phân tán có thao tác atomic.

### 4.1. Streaming phải giữ permit tới khi stream kết thúc

Không được trả permit ngay sau khi tạo `Flux`. Request vẫn đang sử dụng provider trong khi dữ liệu tiếp tục được phát. Dùng `Flux.defer` để lấy permit khi có subscription và `doFinally` để giải phóng khi complete, error hoặc cancel:

```java
import reactor.core.publisher.Flux;

public Flux<String> stream(String question) {
    return Flux.defer(() -> {
        if (!permits.tryAcquire()) {
            return Flux.error(new AiCapacityExceededException(
                "Đã đạt giới hạn stream đang hoạt động"));
        }

        return Flux.defer(() -> chatClient.prompt()
                .user(question)
                .stream()
                .content())
            .doFinally(signal -> permits.release());
    });
}
```

`doFinally` chạy khi stream hoàn tất, phát lỗi hoặc bị subscriber hủy. Đặt acquisition bên trong `Flux.defer` tránh lấy permit khi tạo publisher nhưng không có ai subscribe.

Với streaming, số kết nối đang mở và thời lượng mỗi stream có thể quan trọng hơn số request mới mỗi giây. Cần đặt giới hạn riêng cho stream dài nếu chúng có mức tiêu thụ connection hoặc thread khác request đồng bộ.

## 5. Dùng bounded executor và queue có giới hạn

Nếu đưa lời gọi đồng bộ vào xử lý nền, không tạo thread mới không giới hạn hoặc dùng một queue không giới hạn. Queue lớn chỉ trì hoãn thời điểm hệ thống quá tải và làm tăng latency, bộ nhớ cùng thời gian chờ.

Ví dụ cấu hình `ThreadPoolTaskExecutor` với số worker cố định và queue hữu hạn:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class AiExecutorConfiguration {

    @Bean("aiExecutor")
    public ThreadPoolTaskExecutor aiExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("ai-call-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
```

Cấu hình trên cho phép tối đa 8 tác vụ chạy và 32 tác vụ chờ trong executor. Khi queue đầy, `AbortPolicy` từ chối tác vụ mới để ứng dụng có thể chuyển thành lỗi quá tải rõ ràng. Con số 8 và 32 chỉ là ví dụ; phải hiệu chỉnh bằng tải thực tế và quota provider.

Queue capacity không phải concurrency limit của provider nếu còn nhiều executor hoặc nhiều replica. Đặt giới hạn ở đúng nơi mọi lời gọi tới provider đều đi qua.

### 5.1. Chọn cách phản hồi khi queue đầy

Không nên giữ HTTP connection chờ một queue dài. Tùy use case, ứng dụng có thể:

- Trả `429 Too Many Requests` khi người dùng vượt quota riêng.
- Trả `503 Service Unavailable` khi hệ thống tạm hết năng lực xử lý.
- Trả `202 Accepted` cùng job ID nếu request được nhận vào hàng đợi xử lý nền.
- Trả `Retry-After` nếu có thời điểm thử lại hợp lý.

Phân biệt quá tải nội bộ với rate limit của người dùng. Mã lỗi và thông điệp cần cho client biết nên giảm tốc độ, thử lại sau hay điều chỉnh gói sử dụng.

## 6. Điều tiết tốc độ request bằng token bucket

Token bucket là thuật toán phổ biến để kiểm soát tốc độ. Bucket có dung lượng `B`, được nạp token với tốc độ `r` token/giây. Mỗi request tiêu thụ một token trước khi được phép bắt đầu.

- Nếu bucket còn token, request được phép đi tiếp.
- Nếu bucket hết token, request phải chờ hoặc bị từ chối.
- Dung lượng bucket cho phép một burst ngắn.
- Tốc độ nạp giới hạn mức trung bình dài hạn.

Ví dụ, bucket có dung lượng 10 và nạp 1 token/giây cho phép tối đa 10 request bắt đầu nhanh trong một burst, sau đó trung bình khoảng một request mỗi giây khi bucket cạn.

Request rate limiter cần được cấu hình theo provider, model và credential. Nếu provider có nhiều cửa sổ quota, ví dụ RPM và TPM, ứng dụng cần theo dõi từng giới hạn thay vì chỉ dùng một bucket.

Có thể dùng API gateway, Redis-backed limiter hoặc thư viện như Resilience4j/Bucket4j. Nếu chạy nhiều replica, limiter dùng bộ nhớ cục bộ không thể đảm bảo quota toàn hệ thống.

## 7. Token budget và giới hạn kích thước prompt

Một request tiêu thụ token đầu vào và token đầu ra. Trước khi gọi model, ứng dụng có thể ước lượng:

\[
T_{reserve} = T_{input,estimated} + T_{output,max}
\]

Trong đó `Tinput,estimated` là số token dự kiến của prompt/context và `Toutput,max` là giới hạn đầu ra cấu hình cho request. Đây là số token dự trữ để admission control, không phải usage thực tế.

Quy trình đề xuất:

1. Đếm hoặc ước lượng token đầu vào bằng tokenizer phù hợp với model.
2. Giới hạn `maxOutputTokens` theo use case.
3. Dự trữ token budget trước khi gọi provider.
4. Sau response, đọc usage thực tế và quyết toán phần chênh lệch.
5. Nếu provider không trả usage, đánh dấu số liệu là ước lượng thay vì ghi nhận như số thực.

Không dùng số ký tự làm số token chính xác. Ngôn ngữ, mã nguồn, JSON và nội dung đa phương thức có tỷ lệ token khác nhau.

### 7.1. Giới hạn token theo tenant và người dùng

Có thể áp dụng ngân sách nhiều cấp:

| Cấp | Ví dụ giới hạn | Mục đích |
|---|---|---|
| Toàn ứng dụng | Tổng token/ngày | Bảo vệ chi phí tổng |
| Provider/model | Token/phút và token/ngày | Tuân thủ quota của credential/model |
| Tenant | Token/ngày hoặc tháng | Phân bổ theo gói khách hàng |
| User | Token/ngày hoặc số request/phút | Ngăn một tài khoản chiếm tài nguyên |
| Use case | Max context và max output | Kiểm soát tác vụ dài/ngắn |

Nếu tenant đã hết ngân sách, hãy trả lỗi quota có thể giải thích được hoặc chuyển tác vụ sang hàng đợi theo chính sách. Không âm thầm cắt prompt đến mức thay đổi ý nghĩa nghiệp vụ.

## 8. Đọc usage và rate-limit metadata từ Spring AI

Sau lời gọi đồng bộ, `ChatResponseMetadata` cung cấp thông tin usage và rate limit mà provider trả về, nếu integration có ánh xạ chúng:

```java
import org.springframework.ai.chat.metadata.EmptyRateLimit;
import org.springframework.ai.chat.metadata.RateLimit;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
    .user("Tóm tắt nội dung này trong ba câu.")
    .call()
    .chatResponse();

Usage usage = response.getMetadata().getUsage();
if (usage != null) {
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();
}

RateLimit rateLimit = response.getMetadata().getRateLimit();
if (rateLimit != null && !(rateLimit instanceof EmptyRateLimit)) {
    Long requestsRemaining = rateLimit.getRequestsRemaining();
    Long tokensRemaining = rateLimit.getTokensRemaining();
    var requestReset = rateLimit.getRequestsReset();
    var tokenReset = rateLimit.getTokensReset();
}
```

`RateLimit` có thể cung cấp request limit/remaining/reset và token limit/remaining/reset. `EmptyRateLimit` trả zero cho các accessor khi provider integration không cung cấp thông tin. Vì vậy, không được hiểu `requestsRemaining == 0` trên `EmptyRateLimit` là credential đã hết quota; cần kiểm tra kiểu trước.

Rate-limit metadata là thông tin provider phản hồi sau request, không phải bộ limiter chủ động cho ứng dụng. Dùng nó để quan sát và điều chỉnh limiter, nhưng vẫn cần admission control trước khi gửi request.

### 8.1. Khả năng khác nhau giữa provider và streaming

Mức hỗ trợ phụ thuộc integration. Tài liệu OpenAI Chat của Spring AI 2.1.x ghi nhận rate-limit metadata được điền trên `call(Prompt)`; đường `stream(Prompt)` trả `EmptyRateLimit` vì lấy header theo cách đó cần dùng blocking streaming response. Anthropic có thể cung cấp rate-limit metadata ở cả đường đồng bộ và streaming.

Vì vậy, không xây dựng thuật toán quota dựa trên giả định mọi provider đều trả cùng metadata trên mọi kiểu gọi. Khi cần số liệu streaming, kiểm tra tài liệu integration cụ thể hoặc quan sát HTTP header ở lớp client được hỗ trợ.

### 8.2. Quyết toán theo usage thực tế

Một request có thể tiêu thụ nhiều token hơn ước lượng, đặc biệt khi có conversation history, RAG hoặc tool-calling loop. `Usage` trong response của `ChatClient` có thể là tổng usage của nhiều model call trong cùng tool loop; hãy tránh cộng lại một lần nữa nếu metadata đã là cumulative.

Nếu provider không trả usage, đừng thay giá trị thiếu bằng zero trong báo cáo chi phí. Ghi trạng thái `UNAVAILABLE` hoặc `ESTIMATED` để phân biệt số thực và số ước lượng.

## 9. Backpressure trong luồng Reactor

Với batch hoặc pipeline reactive, backpressure giúp kiểm soát tốc độ consumer yêu cầu dữ liệu. Ví dụ `flatMap` có tham số concurrency giới hạn số inner publisher đang được subscribe cùng lúc:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<AiResult> results = Flux.fromIterable(commands)
    .flatMap(command -> Mono.fromCallable(
            () -> blockingAiService.generate(command))
        .subscribeOn(Schedulers.boundedElastic()),
        6,
        1);
```

Trong ví dụ, tối đa 6 lời gọi blocking được chạy đồng thời trong pipeline và mỗi inner publisher có prefetch 1. Đây là giới hạn concurrency của pipeline đó, không phải RPM limiter và không tự phối hợp với các request đến từ controller hoặc replica khác.

Nếu producer có thể phát nhanh hơn consumer, chọn chính sách rõ ràng:

- Buffer hữu hạn nếu có thể chấp nhận chờ trong giới hạn bộ nhớ.
- Từ chối khi buffer đầy nếu request không thể chờ lâu.
- Drop dữ liệu chỉ với loại event có thể bỏ qua an toàn.
- Pause upstream nếu nguồn dữ liệu hỗ trợ demand/backpressure.

Không dùng queue không giới hạn để “giải quyết” backpressure. Nó chỉ chuyển quá tải thành tăng bộ nhớ và latency.

## 10. Phân bổ công bằng giữa tenant

Một limiter toàn cục có thể bảo vệ provider nhưng vẫn để một tenant chiếm gần hết permit. Để tránh starvation, kết hợp giới hạn toàn cục với giới hạn theo tenant:

- Global concurrency cap cho provider/model.
- Per-tenant concurrent request cap.
- Per-tenant RPM/TPM hoặc monthly token budget.
- Queue riêng hoặc weighted fair queue cho từng tenant.
- Giới hạn riêng cho tác vụ ưu tiên cao và batch nền.

Ví dụ: hệ thống có 20 permit toàn cục, mỗi tenant chỉ được dùng tối đa 5 permit. Khi một tenant gửi 20 request, tối đa 5 request của tenant đó được chạy; các tenant khác vẫn có thể dùng phần năng lực còn lại.

Nếu dùng queue chung, cần chính sách lấy job công bằng. FIFO đơn giản có thể khiến batch lớn đứng trước request tương tác nhỏ. Weighted fair queue hoặc round-robin theo tenant giúp giảm starvation.

Không nên đặt mọi tenant cùng quota nếu gói dịch vụ và SLA khác nhau. Tuy nhiên, ưu tiên cao không có nghĩa bỏ qua quota provider hoặc giới hạn an toàn.

## 11. Điều tiết theo provider và model

Mỗi provider/model có thể có giới hạn khác nhau về request, token, context window, concurrency, thời gian streaming và số request đang chạy. Không dùng một cấu hình limiter duy nhất cho mọi model.

| Nguồn giới hạn | Ví dụ | Cách điều tiết |
|---|---|---|
| Provider credential | RPM/TPM theo API key/project | Limiter theo credential và provider |
| Model | Context window, output token cap, quota riêng | Policy theo model |
| Endpoint/region | Capacity hoặc quota riêng | Limiter theo endpoint/region |
| Use case | Chat ngắn, RAG dài, agent nhiều tool | Budget và concurrency riêng theo tác vụ |
| Streaming | Kết nối dài, giữ permit lâu | Giới hạn stream đang hoạt động và thời lượng |

Khi chuyển provider, phải cập nhật quota và capability. Một model mới có thể có throughput khác dù tên model hoặc API tương tự.

## 12. Retry có thể khuếch đại lưu lượng

Khi provider trả 429 hoặc 5xx, retry làm tăng số request thực tế. Nếu 100 request ban đầu đều retry hai lần, provider có thể nhận tới 300 request thay vì 100.

Các nguyên tắc:

- Retry có giới hạn, exponential backoff và jitter.
- Tôn trọng `Retry-After` khi provider cung cấp.
- Không retry lỗi validation, authentication hoặc policy refusal.
- Mỗi lần thử lại phải tính vào request budget.
- Nếu biết token usage của lần trước, tính vào chi phí/budget đã tiêu thụ.
- Không giữ concurrency permit trong lúc ngủ backoff nếu permit chỉ đại diện cho request đang hoạt động; lần retry phải lấy admission permit mới.
- Dùng circuit breaker khi provider lỗi liên tục.

Một retry policy rộng có thể làm quá tải nặng hơn trong lúc provider đang phục hồi. Theo dõi tỷ lệ thành công sau retry và tổng số lần thử, không chỉ số lỗi cuối cùng.

## 13. Scale ngang mà không nhân quota

Khi tăng số replica, tổng số worker và semaphore local thường tăng theo. Nếu mỗi pod có concurrency 10, 8 pod có thể gửi tới 80 request đồng thời. Điều đó có thể vượt quota provider dù từng pod đều hoạt động đúng.

Các cách phối hợp:

- Đặt rate limit toàn cục tại API gateway hoặc service admission dùng chung.
- Dùng Redis hoặc bộ lưu trữ phân tán với cập nhật atomic cho token bucket/counter.
- Chia quota provider thành ngân sách mỗi pod dựa trên số replica hiện tại và có cơ chế điều chỉnh khi autoscaling.
- Dùng queue chung cho tác vụ nền nếu cần điều phối xuyên replica.
- Giữ thêm local concurrency cap để bảo vệ CPU, memory và connection pool của từng pod.

Nếu limiter phân tán không khả dụng, cần quyết định rõ fail-open hay fail-closed. Với quota chi phí nghiêm ngặt, fail-open có thể làm vượt ngân sách; với tác vụ ít rủi ro, có thể dùng local conservative cap trong thời gian ngắn. Không âm thầm bỏ qua limiter phân tán.

## 14. Observability cho concurrency và throughput

Spring AI phát ra Micrometer observations cho hoạt động model. Kết hợp `spring-boot-starter-actuator` và registry phù hợp để theo dõi thời gian gọi, số hoạt động đang chạy và token usage.

Các chỉ số nên theo dõi:

| Chỉ số | Câu hỏi vận hành |
|---|---|
| Active model operations | Hiện có bao nhiêu lời gọi model đang chạy? |
| Request throughput | Bao nhiêu request được bắt đầu/hoàn tất mỗi giây? |
| Queue depth và queue wait | Có bao nhiêu request đang chờ và chờ bao lâu? |
| Permit utilization | Tỷ lệ thời gian concurrency gate bị sử dụng hết? |
| Rejected requests | Bao nhiêu request bị từ chối do quá tải/quota? |
| Input/output token usage | Token tiêu thụ theo provider/model/use case? |
| 429/5xx và retry count | Provider đang throttle hoặc suy giảm? |
| p50/p95/p99 latency | Người dùng thực tế phải chờ bao lâu? |
| Stream duration/cancellation | Stream dài và bị hủy ảnh hưởng capacity thế nào? |

Spring AI có observation `gen_ai.client.operation` cho lời gọi model và metrics token usage khi provider trả số liệu. Metrics active operation giúp quan sát số call đang chạy; token usage được phân loại input/output/total. Kiểm tra tên metric theo registry và phiên bản Micrometer đang dùng.

Không dùng prompt, user ID, tenant ID hoặc request ID làm nhãn metric vì cardinality cao và có thể chứa dữ liệu nhạy cảm. Có thể dùng nhãn có số lượng hữu hạn như provider, model family, operation và error category; thông tin định danh chi tiết để trong trace/log có kiểm soát.

### 14.1. Đọc provider quota và điều chỉnh limiter

Nếu provider trả `requestsRemaining`, `tokensRemaining` và reset duration, ứng dụng có thể điều chỉnh tốc độ gửi ở mức bảo thủ. Ví dụ, khi remaining thấp và reset còn xa, giảm tốc độ admission; khi quota reset, tăng dần theo chính sách.

Không coi một response header là nguồn quota toàn cục hoàn hảo nếu có nhiều replica hoặc nhiều credential cùng dùng. Cần tính thời điểm, credential, model và cửa sổ quota tương ứng.

## 15. Kiểm thử tải và capacity planning

Load test nên tiến hành trên môi trường có quota riêng hoặc mock provider. Không tạo burst lớn trên tài khoản production để tìm giới hạn.

Một kế hoạch thử nghiệm có thể gồm:

1. **Baseline:** chạy tải thấp để đo latency, token usage và throughput bình thường.
2. **Ramp-up:** tăng dần số người dùng đồng thời để tìm điểm queue bắt đầu tăng.
3. **Burst:** gửi một đợt request ngắn để kiểm tra token bucket và queue capacity.
4. **Sustained load:** duy trì tải đủ lâu để thấy quota theo phút, token budget và memory behavior.
5. **Slow provider:** giả lập thời gian phản hồi tăng để kiểm tra concurrency cap và queue wait.
6. **429/5xx:** giả lập provider throttle và outage để kiểm tra retry, backoff và circuit breaker.
7. **Multi-tenant:** cho một tenant gửi tải lớn trong khi tenant khác gửi request nhỏ để kiểm tra fairness.
8. **Streaming:** giữ nhiều stream mở, hủy client giữa chừng và xác minh permit được giải phóng.
9. **Scale test:** tăng/giảm replica để kiểm tra limiter toàn cục không nhân quota ngoài ý muốn.

Đánh giá kết quả theo throughput, p95/p99 latency, queue wait, rejection rate, token/request, retry amplification, chi phí và fairness. Không chỉ nhìn số request thành công; một hệ thống có thể đạt throughput cao nhưng làm người dùng chờ quá lâu hoặc đẩy chi phí vượt ngân sách.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Provider trả 429 dù semaphore chưa đầy | Semaphore giới hạn concurrency, không giới hạn RPM/TPM | Bổ sung request/token rate limiter |
| Queue tăng liên tục | Nhận request nhanh hơn khả năng xử lý | Giới hạn queue, từ chối sớm hoặc scale theo quota |
| Một tenant chiếm hết năng lực | Chỉ có global concurrency cap | Thêm quota và queue fairness theo tenant |
| Tăng pod làm vượt quota | Mỗi pod có local limiter riêng | Dùng global/distributed limiter hoặc chia quota động |
| Streaming giữ permit quá lâu | Permit được cấp nhưng không giải phóng khi cancel | Dùng `doFinally` và giới hạn stream duration |
| Metrics báo remaining bằng 0 dù provider còn quota | Integration trả `EmptyRateLimit` | Kiểm tra `instanceof EmptyRateLimit` trước khi đọc số liệu |
| Retry làm tăng 429 | Mọi request lỗi được retry ngay | Backoff, jitter, Retry-After và retry budget |
| Chi phí vượt dự toán | Chỉ giới hạn RPM, không kiểm soát token | Dự trữ và quyết toán token budget |
| Queue đầy nhưng HTTP request vẫn chờ lâu | Queue không giới hạn hoặc timeout quá lớn | Bounded queue, timeout và rejection policy |

## 17. Tự kiểm tra kiến thức

1. Phân biệt concurrency limit, request rate limit và token budget.
2. Dùng định luật Little để ước lượng số request đang chạy như thế nào?
3. Vì sao `Semaphore` trong một JVM không bảo đảm quota toàn hệ thống khi chạy nhiều replica?
4. Vì sao queue cần có giới hạn và chính sách từ chối?
5. Token bucket cho phép burst và giới hạn tốc độ trung bình ra sao?
6. `RateLimit` và `Usage` trong `ChatResponseMetadata` cung cấp những dữ liệu gì?
7. Vì sao cần kiểm tra `EmptyRateLimit` trước khi hiểu remaining bằng zero?
8. Vì sao phải giữ concurrency permit đến khi Flux kết thúc hoặc bị cancel?
9. Backpressure và rate limiting khác nhau thế nào?
10. Làm thế nào để một tenant không chiếm hết năng lực của các tenant khác?
11. Retry khuếch đại lưu lượng và chi phí như thế nào?
12. Cần đo những chỉ số nào khi load test tích hợp AI?

## Kết luận

Điều tiết lưu lượng AI cần nhiều giới hạn phối hợp. Concurrency cap bảo vệ số lời gọi đang chạy; request limiter kiểm soát tốc độ; token budget bảo vệ quota và chi phí; bounded queue giới hạn thời gian chờ; per-tenant fairness ngăn một khách hàng chiếm hết năng lực. Spring AI cung cấp usage, rate-limit metadata và observations để theo dõi provider, nhưng ứng dụng vẫn phải triển khai admission control và phối hợp quota giữa các replica. Hãy giữ permit trong toàn bộ vòng đời call/stream, xử lý retry như lưu lượng mới, và dùng load test để hiệu chỉnh các giới hạn theo latency, token usage và quota thực tế.

## Tài liệu tham khảo

- [Spring AI 2.1.x – Chat Response Metadata and Rate Limits](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI 2.1.x – Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI 2.1.x – OpenAI Chat Rate Limit Metadata](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/models/openai/chat.html)
- [Spring AI API – RateLimit](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/RateLimit.html)
- [Spring AI API – EmptyRateLimit](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/EmptyRateLimit.html)
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Project Reactor – Reference Guide](https://projectreactor.io/docs/core/release/reference/)
