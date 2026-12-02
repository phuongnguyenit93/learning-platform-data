# Xử lý lỗi

## Cấu hình thời gian chờ kết nối, đọc dữ liệu và toàn tác vụ

Một request đến model có thể mất thời gian ở nhiều giai đoạn: chờ một kết nối HTTP khả dụng, phân giải DNS và thiết lập TCP/TLS, gửi prompt, chờ byte phản hồi đầu tiên, đọc dữ liệu tiếp theo hoặc nhận các chunk streaming. Với một use-case gồm nhiều bước như STT → ChatModel → TTS, tổng thời gian còn bao gồm cả các lần gọi model, retry và backoff giữa các bước.

Nếu chỉ cấu hình một timeout chung mà không hiểu nó đo khoảng thời gian nào, ứng dụng có thể ngắt request quá sớm hoặc giữ tài nguyên quá lâu. Spring AI sử dụng nhiều loại HTTP client tùy provider: OpenAI và Anthropic dùng SDK cùng HTTP client riêng; một số tích hợp như Ollama và Mistral dùng `RestClient` cho lời gọi đồng bộ và `WebClient` cho streaming. Vì vậy, cần xác định đúng tầng thực thi trước khi đặt timeout.

```mermaid
flowchart TD
    A[Business request] --> B[Task deadline bắt đầu]
    B --> C[Chờ connection pool]
    C --> D[Connect timeout]
    D --> E[Gửi request]
    E --> F[Chờ byte phản hồi đầu tiên]
    F --> G[Read / response inactivity timeout]
    G --> H[Đọc body hoặc stream chunks]
    H --> I{Hoàn tất?}
    I -->|Chưa| G
    I -->|Có| J[Trả kết quả]
    B -. Giới hạn tổng thời gian .-> K[Task deadline hết hạn]
    K --> L[Hủy tác vụ / trả timeout]
```

### 1. Phân biệt ba loại timeout

| Loại timeout | Đo khoảng thời gian nào? | Lỗi thường gặp khi hết hạn |
| --- | --- | --- |
| Connection timeout | Thời gian thiết lập kết nối đến máy chủ, thường gồm giai đoạn kết nối socket theo transport | DNS/connect failure, connection timeout |
| Read/response timeout | Thời gian chờ dữ liệu phản hồi hoặc khoảng thời gian không nhận được dữ liệu tiếp theo | Read timeout, response timeout, socket timeout |
| Whole-task timeout / deadline | Tổng thời gian cho toàn bộ use-case, từ lúc bắt đầu đến lúc có kết quả cuối | Task deadline exceeded, request deadline exceeded |

Ví dụ, kết nối có thể được thiết lập trong 200 ms, nhưng model mất 35 giây mới tạo xong phản hồi. Khi đó connect timeout 3 giây không có tác dụng giới hạn thời gian sinh; read/request timeout và task deadline mới quyết định request có được chờ tiếp hay không.

Một số HTTP client còn có các giới hạn riêng:

- **Connection-pool acquisition timeout:** thời gian chờ một kết nối rảnh từ pool. Request có thể chưa bắt đầu kết nối mạng nhưng đã tiêu tốn thời gian ở đây.
- **Write timeout:** giới hạn thời gian ghi request body hoặc dữ liệu ra socket.
- **Call/request timeout:** giới hạn tổng thời gian của một HTTP call theo định nghĩa của client/SDK, thường bao gồm nhiều giai đoạn mạng.
- **Idle timeout:** giới hạn thời gian kết nối không có hoạt động. Đây thường là chính sách của proxy, load balancer hoặc server.

Tên gọi và ngữ nghĩa chính xác tùy thư viện. Đừng mặc định `readTimeout`, `responseTimeout` và `callTimeout` là cùng một đại lượng.

### 2. Chọn timeout theo đặc điểm tác vụ

Không nên đặt mọi request cùng một timeout. Một câu hỏi ngắn, tác vụ phân tích dài, xử lý ảnh và stream audio có phân bố thời gian khác nhau.

| Loại tác vụ | Connect timeout gợi ý | Read/response timeout gợi ý | Task deadline gợi ý |
| --- | ---: | ---: | ---: |
| Phân loại hoặc hỏi đáp ngắn | 2–3 giây | 15–30 giây | 20–35 giây |
| Tóm tắt tài liệu vừa | 2–3 giây | 30–60 giây | 45–75 giây |
| Phân tích dài hoặc structured output lớn | 2–3 giây | 60–120 giây | 75–150 giây |
| Voice pipeline STT → LLM → TTS | 2–3 giây mỗi kết nối | Theo từng bước | 60–120 giây cho toàn pipeline |
| Streaming dài | 2–3 giây | Giới hạn khoảng im lặng giữa các chunk | Theo giới hạn thời lượng sản phẩm |

Các con số trên chỉ là điểm bắt đầu để thử nghiệm, không phải giá trị mặc định của Spring AI hay cam kết của provider. Hãy đo p50, p95, p99, thời gian đến byte đầu tiên, thời gian giữa các chunk và thời gian hoàn tất trong môi trường thật rồi điều chỉnh.

### 3. Cấu hình timeout chung cho HTTP client trong Spring Boot 4

Spring Boot 4 cung cấp các thuộc tính `spring.http.clients.connect-timeout` và `spring.http.clients.read-timeout` cho các HTTP client được auto-configure. Đây là cấu hình chung cho các client dùng hạ tầng HTTP của Spring Boot, không tự áp dụng cho mọi SDK riêng của nhà cung cấp AI.

```yaml
spring:
  http:
    clients:
      connect-timeout: 3s
      read-timeout: 25s
```

Với các tích hợp Spring AI sử dụng `RestClient` và `WebClient`, cấu hình này là điểm khởi đầu để kiểm soát thời gian kết nối và đọc. Phạm vi ảnh hưởng có thể gồm cả HTTP client khác trong ứng dụng; nếu một client cần chính sách khác, hãy dùng builder hoặc customizer riêng thay vì áp dụng toàn cục.

Trong Spring AI 2.1.0, tài liệu nêu rõ Ollama và Mistral sử dụng `RestClient` cho lời gọi đồng bộ và `WebClient` cho streaming. Nếu tùy chỉnh HTTP client cho những tích hợp này, hãy cấu hình cả hai đường đi. Những provider dựa trên SDK như OpenAI, Anthropic và Google GenAI sử dụng HTTP client của SDK, không dùng `RestClient`/`WebClient` của Spring cho các request đó.

### 4. Cấu hình timeout riêng cho OpenAI

Spring AI OpenAI dùng SDK `openai-java` với HTTP transport OkHttp. Thuộc tính `spring.ai.openai.timeout` là request timeout của OpenAI client; tài liệu Spring AI 2.1.0 ghi giá trị mặc định là 60 giây. Có thể đặt số lần retry riêng cho SDK bằng `spring.ai.openai.max-retries`.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      timeout: 45s
      max-retries: 1
      chat:
        options:
          model: gpt-4.1-mini
```

`spring.ai.openai.timeout` giới hạn request ở client SDK; nó không phải một bộ ba property độc lập cho connect, read và whole-task. Nếu cần timeout khác nhau cho từng use-case, `OpenAiChatOptions` có `timeout(Duration)` để ghi đè timeout client cho request cụ thể:

```java
import java.time.Duration;

import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions requestOptions = OpenAiChatOptions.builder()
    .timeout(Duration.ofSeconds(35))
    .build();

String answer = chatClient.prompt()
    .options(requestOptions)
    .user(question)
    .call()
    .content();
```

Timeout theo request hữu ích khi cùng một client phục vụ cả câu hỏi nhanh và tác vụ dài. Hãy đảm bảo `ChatClient` đang gắn với OpenAI model; options của provider khác không thể thay thế cấu hình HTTP client của OpenAI.

### 5. Cấu hình timeout riêng cho Anthropic

Anthropic cũng dùng SDK Java và HTTP client riêng. `spring.ai.anthropic.timeout` là timeout mặc định được đưa vào HTTP client dùng chung khi model được khởi tạo; tài liệu Spring AI 2.1.0 ghi mặc định 60 giây. Có thể ghi đè theo từng lời gọi bằng `AnthropicChatOptions.timeout()`.

```yaml
spring:
  ai:
    anthropic:
      api-key: ${ANTHROPIC_API_KEY}
      timeout: 50s
      max-retries: 1
      chat:
        model: claude-sonnet-4-6
        max-tokens: 2048
```

Ví dụ ghi đè timeout cho một request:

```java
import java.time.Duration;

import org.springframework.ai.anthropic.AnthropicChatOptions;

AnthropicChatOptions requestOptions = AnthropicChatOptions.builder()
    .timeout(Duration.ofSeconds(30))
    .build();

String answer = anthropicChatClient.prompt()
    .options(requestOptions)
    .user(question)
    .call()
    .content();
```

Đặt timeout mặc định ở cấu hình model giúp kiểm soát toàn bộ request qua client. Timeout theo request phù hợp khi use-case có SLA khác nhau. Timeout này vẫn là giới hạn ở SDK/client, không thay thế deadline của toàn bộ quy trình ứng dụng.

### 6. Provider dùng RestClient/WebClient cần cấu hình cả hai

Với provider tích hợp qua Spring HTTP client, lời gọi đồng bộ và streaming có thể đi qua hai client khác nhau. Spring AI 2.1.0 mô tả:

| Đường gọi | HTTP client | Timeout cần quan tâm |
| --- | --- | --- |
| `.call()` | `RestClient` | Connect, read và giới hạn request của request factory |
| `.stream()` | `WebClient` | Connect, response/read inactivity và giới hạn thời lượng stream ở tầng ứng dụng |

Nếu chỉ cấu hình `RestClient`, request đồng bộ có thể hoạt động đúng nhưng stream vẫn có thể chờ vô hạn hoặc dùng timeout khác. Ngược lại, chỉ cấu hình `WebClient` không giới hạn các lời gọi đồng bộ.

Với Spring Boot 4, `WebClientCustomizer` có thể cấu hình Reactor Netty connector cho các `WebClient.Builder` được auto-configure:

```java
import java.time.Duration;

import org.springframework.boot.webclient.WebClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.http.client.reactive.ClientHttpConnector;
import reactor.netty.http.client.HttpClient;
import io.netty.channel.ChannelOption;

@Configuration
public class AiWebClientTimeoutConfiguration {

    @Bean
    WebClientCustomizer aiWebClientTimeoutCustomizer() {
        return builder -> {
            HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .responseTimeout(Duration.ofSeconds(20));

            ClientHttpConnector connector =
                new ReactorClientHttpConnector(httpClient);

            builder.clientConnector(connector);
        };
    }
}
```

`CONNECT_TIMEOUT_MILLIS` giới hạn giai đoạn thiết lập kết nối theo Reactor Netty. `responseTimeout` giới hạn khoảng chờ giữa các lần đọc dữ liệu ở tầng mạng; nó không phải deadline cố định cho toàn bộ stream. `WebClientCustomizer` có phạm vi toàn ứng dụng đối với các builder được auto-configure, nên hãy cân nhắc ảnh hưởng tới những HTTP client khác.

Đối với `RestClient`, dùng `RestClientCustomizer` hoặc cấu hình `ClientHttpRequestFactory` với connect/read timeout phù hợp. Spring Boot 4 cũng cung cấp `spring.http.clients.*` để đặt chính sách chung; chỉ tạo request factory riêng khi cần một chính sách khác cho client cụ thể.

Ví dụ tạo request factory với hai giới hạn riêng:

```java
import java.time.Duration;

import org.springframework.boot.http.client.ClientHttpRequestFactoryBuilder;
import org.springframework.boot.http.client.HttpClientSettings;
import org.springframework.boot.restclient.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiRestClientTimeoutConfiguration {

    @Bean
    RestClientCustomizer aiRestClientTimeoutCustomizer() {
        return builder -> {
            HttpClientSettings settings = HttpClientSettings.defaults()
                .withConnectTimeout(Duration.ofSeconds(3))
                .withReadTimeout(Duration.ofSeconds(25));

            builder.requestFactory(
                ClientHttpRequestFactoryBuilder.detect().build(settings));
        };
    }
}
```

`RestClientCustomizer` cũng áp dụng cho các builder được auto-configure trong phạm vi ứng dụng. Nếu chỉ một provider cần timeout riêng, hãy dùng cấu hình theo phạm vi hẹp hơn hoặc builder riêng, tránh thay đổi ngoài ý muốn các HTTP client không liên quan.

### 7. Tùy chỉnh HTTP client của SDK provider

Không phải mọi provider đều dùng HTTP client của Spring Boot. OpenAI và Anthropic tích hợp các hook riêng để tùy chỉnh HTTP client SDK:

| Provider | Hook trong Spring AI 2.1.0 | Hạ tầng |
| --- | --- | --- |
| OpenAI | `OpenAiHttpClientBuilderCustomizer` | SDK `openai-java`, OkHttp |
| Anthropic | `AnthropicHttpClientBuilderCustomizer` | SDK `anthropic-java`, OkHttp |

Các hook này hữu ích khi cần tùy chỉnh connection pool, proxy, SSL, hostname verification, interceptor hoặc dispatcher. Timeout request tổng thể nên ưu tiên property/options mà Spring AI công bố (`spring.ai.openai.timeout`, `OpenAiChatOptions.timeout`, `spring.ai.anthropic.timeout`, `AnthropicChatOptions.timeout`). Nếu cần kiểm soát connect/read timeout riêng ở OkHttp, hãy kiểm tra API của builder và SDK đúng release trước khi cấu hình; không giả định `spring.http.clients.*` sẽ thay đổi OkHttp.

Với các provider SDK khác, tra tài liệu tích hợp của provider để biết cách đặt timeout. Một property timeout của SDK không tự động được ánh xạ thành `RestClient` hoặc `WebClient` timeout.

### 8. Timeout cho từng request và toàn bộ tác vụ

Một request AI có thể chỉ là một bước trong use-case. Ví dụ voice assistant có ba bước: nhận dạng audio, tạo câu trả lời và tổng hợp giọng nói. Nếu mỗi bước được phép mất 45 giây, toàn tác vụ có thể kéo dài hơn hai phút kể cả khi không có bước nào vượt timeout riêng.

**Request timeout** giới hạn một lần gọi provider. **Task deadline** giới hạn toàn bộ use-case và phải tính cả:

- Thời gian xếp hàng trong ứng dụng hoặc connection pool.
- Các bước chuẩn bị dữ liệu và truy xuất tài liệu.
- Mỗi lần gọi model/provider.
- Retry và backoff.
- Chuyển đổi dữ liệu, parse và validation.
- Các bước tiếp theo như TTS hoặc ghi kết quả.

Hãy đặt task deadline ở tầng application service hoặc gateway. Trước mỗi bước, tính thời gian còn lại và không bắt đầu request mới nếu ngân sách đã hết.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeoutException;

Instant deadline = Instant.now().plus(Duration.ofSeconds(90));

Duration remaining = Duration.between(Instant.now(), deadline);
if (remaining.isNegative() || remaining.isZero()) {
    throw new TimeoutException("Đã hết thời gian xử lý tác vụ.");
}

Duration maxProviderWait = Duration.ofSeconds(40);
Duration requestBudget = remaining.compareTo(maxProviderWait) < 0
    ? remaining
    : maxProviderWait;
```

Đoạn mã tính ngân sách còn lại trước khi gọi provider. Truyền `requestBudget` vào options của provider hỗ trợ timeout theo request. Sau khi bước đó hoàn tất, tính lại `remaining`; không tái sử dụng giá trị cũ vì thời gian đã trôi qua.

### 9. Áp dụng deadline cho lời gọi đồng bộ

`ChatClient.call()` là lời gọi đồng bộ. Nếu ứng dụng cần chạy nó trong một luồng reactive, có thể bọc thao tác blocking bằng `Mono.fromCallable()` và chuyển sang scheduler phù hợp:

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> answer = Mono.fromCallable(() -> chatClient.prompt()
        .user(question)
        .call()
        .content())
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(50));
```

`Mono.timeout(...)` tạo giới hạn thời gian chờ ở tầng Reactor cho kết quả của một tác vụ đơn. Đặt timeout của HTTP client/SDK ngắn hơn hoặc bằng ngân sách này để giới hạn request thực tế. Việc hủy subscription không bảo đảm mọi SDK hoặc HTTP client dừng ngay một I/O blocking đang chạy; cần kiểm thử cancellation của transport đang dùng.

Không gọi `.block()` trên event-loop của WebFlux. Nếu ứng dụng dùng MVC và service đồng bộ, có thể gọi `ChatClient.call()` trực tiếp nhưng vẫn phải cấu hình timeout tại SDK/HTTP client và deadline của request nghiệp vụ.

### 10. Timeout cho streaming khác với timeout của một response hoàn chỉnh

Một stream có thể kéo dài nhiều phút nhưng vẫn hợp lệ nếu model tiếp tục gửi chunk. Vì vậy cần phân biệt:

- **First-byte/first-chunk timeout:** giới hạn thời gian chờ chunk đầu tiên.
- **Inter-chunk/read inactivity timeout:** giới hạn khoảng im lặng giữa hai chunk liên tiếp.
- **Maximum stream duration:** giới hạn tổng thời lượng của stream, bất kể có chunk mới hay không.
- **Client disconnect:** người dùng đóng kết nối; ứng dụng cần hủy subscription nếu có thể.

Ví dụ dùng `.timeout(Duration)` trên `Flux`:

```java
Flux<String> chunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(15));
```

Với `Flux`, timeout theo `Duration` được áp dụng cho thời gian chờ tín hiệu tiếp theo; khi có chunk, bộ đếm cho tín hiệu tiếp theo được đặt lại. Do đó đây là giới hạn khoảng im lặng giữa các chunk, không phải tổng thời lượng stream.

Muốn giới hạn tổng thời lượng stream, dùng một deadline tuyệt đối được tính từ lúc bắt đầu. `take(Duration)` có thể cắt stream sau thời lượng quy định và hoàn tất luồng; nếu sản phẩm cần phân biệt rõ “model hoàn tất” với “ứng dụng cắt do deadline”, hãy ghi trạng thái deadline riêng trước khi kết thúc stream. Đừng dùng inter-chunk timeout thay cho maximum duration.

### 11. Kết hợp timeout với retry

Timeout và retry phải được thiết kế cùng nhau. Nếu mỗi attempt có timeout 30 giây, ứng dụng cho phép ba lần thử và backoff 2 giây giữa các lần, tổng thời gian có thể vượt 90 giây. Khi deadline của request chỉ là 60 giây, các attempt cuối không còn ngân sách.

Spring AI không dùng một cơ chế retry thống nhất cho mọi provider:

| Provider/tích hợp | Cơ chế retry | Cấu hình chính |
| --- | --- | --- |
| OpenAI | Retry của OpenAI Java SDK | `spring.ai.openai.max-retries` hoặc cấu hình theo model |
| Anthropic | Retry của Anthropic Java SDK | `spring.ai.anthropic.max-retries` |
| Ollama, Mistral và một số tích hợp dùng Spring HTTP client | `RetryTemplate` và `ResponseErrorHandler` của Spring AI | `spring.ai.retry.*` |
| Google GenAI | Có `RetryTemplate`, nhưng lỗi SDK không được ánh xạ thành các exception mà template retry | Không giả định lỗi SDK sẽ được retry; kiểm tra hành vi của release/provider |
| Amazon Bedrock | Retry strategy của AWS SDK | Cấu hình AWS SDK |

Tài liệu Spring AI 2.1.0 ghi `spring.ai.retry.max-attempts` là số lần retry sau lần gọi đầu; giá trị mặc định 10 có thể dẫn đến tối đa 11 lần gọi. OpenAI và Anthropic dùng retry của SDK riêng, vì vậy không giả định `spring.ai.retry.*` điều khiển chúng.

Google GenAI là một trường hợp cần chú ý: tích hợp dùng Google SDK và có `RetryTemplate`, nhưng lỗi do SDK ném ra không được chuyển thành các exception mà template mặc định nhận diện. Vì vậy, không nên dựa vào `spring.ai.retry.*` để khẳng định một lỗi gọi Google SDK sẽ được thử lại.

Ví dụ giới hạn retry cho những tích hợp dùng Spring AI `RetryTemplate`:

```yaml
spring:
  ai:
    retry:
      max-attempts: 2
      backoff:
        initial-interval: 500ms
        multiplier: 2
        max-interval: 2s
```

Với OpenAI/Anthropic, đặt `max-retries` trong cấu hình provider. Tính tổng thời gian xấu nhất của attempt timeout và backoff để không vượt deadline của use-case. Tránh lồng retry ở gateway, SDK, Spring AI và service mà không có ngân sách chung, vì số lần gọi thực tế có thể nhân lên.

### 12. Chỉ retry lỗi có khả năng phục hồi

Retry phù hợp với lỗi tạm thời như rate limit có thời gian hồi phục, gateway 502/503/504 hoặc lỗi I/O chập chờn. Không nên retry vô hạn với:

- API key sai hoặc thiếu quyền (401/403).
- Model ID/deployment không tồn tại.
- Prompt hoặc schema không hợp lệ (400).
- Request vượt giới hạn kích thước hoặc context window.
- Người dùng không có quyền truy cập dữ liệu.
- Task deadline đã hết.

Một số tích hợp Spring AI dùng `TransientAiException` và `ResourceAccessException` để quyết định retry. `ResourceAccessException` có thể xuất hiện khi kết nối bị từ chối hoặc đọc dữ liệu timeout. Lỗi không thể phục hồi như `NonTransientAiException` sẽ kết thúc ngay trong cơ chế này. Tuy nhiên, các SDK vendor có phân loại lỗi riêng; hãy đọc hành vi retry của provider đang sử dụng.

Đặc biệt với streaming, nếu stream đã phát một phần nội dung rồi lỗi, retry toàn request có thể tạo một câu trả lời khác từ đầu, phát lặp nội dung hoặc tăng chi phí. Chỉ retry khi client có thể xử lý rõ ràng việc stream bị hủy và bắt đầu lại.

### 13. Kết hợp timeout, token limit và giới hạn tài nguyên

Timeout không phải biện pháp duy nhất để giới hạn request. Một model có thể sinh quá lâu vì output token không giới hạn hoặc prompt chứa lượng dữ liệu quá lớn. Hãy kết hợp:

- Giới hạn độ dài prompt và context window.
- Đặt giới hạn output token phù hợp với use-case.
- Giới hạn số candidate hoặc số tool-calling rounds.
- Giới hạn concurrency theo provider và tenant.
- Giới hạn số request đang chờ trong queue.
- Giới hạn kích thước media và thời lượng audio/video.
- Dùng circuit breaker hoặc bulkhead nếu hệ thống cần cách ly sự cố provider.

Timeout quá thấp có thể cắt các tác vụ hợp lệ; timeout quá cao có thể giữ thread, connection và bộ nhớ trong lúc provider chậm. Hãy đặt giới hạn dựa trên phân bố latency quan sát được và SLA sản phẩm.

### 14. Timeout ở tầng controller, proxy và gateway

Timeout của outbound HTTP client không giống timeout của request từ trình duyệt đến Spring Boot. Một request có thể đi qua nhiều tầng:

```text
Browser
  -> CDN / API Gateway
  -> Load Balancer / Ingress
  -> Spring MVC hoặc WebFlux
  -> Spring AI ChatClient
  -> Provider SDK hoặc RestClient/WebClient
  -> AI Provider
```

Mỗi tầng có thể có connection timeout, idle timeout hoặc maximum request duration riêng. Nếu gateway đóng kết nối sau 60 giây nhưng provider client chờ 90 giây, ứng dụng có thể tiếp tục xử lý trong khi client đã rời đi. Ngược lại, nếu HTTP client timeout sau 20 giây nhưng sản phẩm cho phép 60 giây, request bị cắt trước khi hết ngân sách.

Hãy đồng bộ timeout theo thứ tự hợp lý: deadline nghiệp vụ là giới hạn cao nhất; timeout của từng provider call và proxy phải nằm trong phần ngân sách còn lại; idle timeout của hạ tầng phải đủ dài cho khoảng thời gian không có dữ liệu hợp lệ. Với SSE, proxy cần được cấu hình để không buffer chunk và không đóng kết nối chỉ vì stream không phát dữ liệu trong một khoảng quá ngắn.

### 15. Xử lý lỗi timeout trong ứng dụng

Không nên trả nguyên stack trace hoặc thông báo lỗi SDK cho người dùng. Hãy phân loại lỗi theo tầng và ánh xạ sang lỗi ứng dụng:

| Lỗi kỹ thuật | Mã lỗi ứng dụng gợi ý | Hành vi |
| --- | --- | --- |
| Connect timeout | `AI_PROVIDER_UNREACHABLE` | Có thể thử lại có giới hạn nếu lỗi tạm thời |
| Read/response timeout | `AI_PROVIDER_SLOW` | Kết thúc request hoặc chuyển sang luồng xử lý nền |
| Task deadline hết hạn | `AI_TASK_DEADLINE_EXCEEDED` | Không bắt đầu thêm bước hoặc retry |
| Provider rate limit | `AI_PROVIDER_RATE_LIMITED` | Tôn trọng retry-after/backoff nếu có |
| Client hủy stream | `AI_REQUEST_CANCELLED` | Hủy subscription và giải phóng tài nguyên |
| Cấu hình timeout không hợp lệ | `AI_CONFIGURATION_ERROR` | Báo lỗi vận hành, không retry request |

Log nên có correlation ID, provider/model, loại timeout, thời gian đã trôi qua, số attempt và trạng thái cancellation. Không ghi API key, toàn bộ prompt hoặc nội dung nhạy cảm chỉ để chẩn đoán timeout.

### 16. Đo lường timeout và độ trễ

Một metric `request.duration` duy nhất không đủ để biết vấn đề nằm ở kết nối hay thời gian model sinh. Nên theo dõi:

- Connection pool pending/acquire time nếu client cung cấp.
- Connect time và lỗi DNS/TCP/TLS.
- Time to first byte hoặc first token/chunk.
- Thời gian giữa các chunk của streaming.
- Tổng thời gian provider request.
- Tổng thời gian task và từng bước trong pipeline.
- Số lần retry, thời gian backoff và attempt cuối cùng.
- Số stream bị cancel hoặc kết thúc do timeout.
- Token usage và chi phí nếu provider trả metadata.

Spring AI 2.1.0 có quan sát ở tầng model; một số SDK provider còn phát observation ở tầng HTTP. Dùng Actuator và Micrometer tracing để liên kết các span theo correlation/trace ID. Không gộp thời gian retry vào một con số mà không ghi số attempt, vì request 5 giây với ba lần retry khác hẳn một request model 15 giây.

### 17. Kiểm thử timeout một cách có chủ đích

Không cần gọi model thật để kiểm thử mọi tình huống. Dùng mock HTTP server hoặc test server có thể điều khiển độ trễ để tái tạo các lỗi:

| Kịch bản | Cách mô phỏng | Điều cần xác minh |
| --- | --- | --- |
| Không thể kết nối | Đóng port hoặc từ chối kết nối | Connect timeout/connection refused được phân loại đúng |
| Kết nối thành công nhưng không trả header | Server chấp nhận socket rồi chờ | Request/read timeout kết thúc theo cấu hình |
| Trả header rồi dừng body | Server gửi một phần response rồi giữ kết nối | Read inactivity timeout hoạt động |
| Stream phát chunk chậm | Gửi chunk cách nhau lâu hơn giới hạn | Inter-chunk timeout kích hoạt |
| Stream liên tục nhưng quá dài | Gửi chunk đều đặn | Maximum stream duration vẫn được áp dụng |
| Retry nhiều lần | Trả 503 hoặc lỗi I/O theo số lần | Số attempt và backoff không vượt policy |
| Task gồm nhiều bước | Làm chậm từng bước STT/LLM/TTS | Deadline chung dừng các bước tiếp theo |
| Client hủy request | Đóng kết nối hoặc cancel subscription | Upstream cancellation và cleanup được quan sát |

Với unit test service, mock `ChatClient` để kiểm tra deadline và cách ánh xạ lỗi. Với integration test HTTP, dùng mock server để kiểm tra timeout của transport. Với provider thật, chỉ cần một số smoke test có timeout và ngân sách thấp; không dùng API tính phí để mô phỏng mọi lỗi mạng.

### 18. Ví dụ thiết kế timeout cho một use-case

Giả sử endpoint hỏi đáp có SLA 40 giây. Có thể phân bổ ngân sách:

| Thành phần | Ngân sách |
| --- | ---: |
| Validate và tải dữ liệu | 2 giây |
| Chờ kết nối và thiết lập HTTP | 3 giây |
| Model request | 28 giây |
| Parse, validate và tạo response | 3 giây |
| Dự phòng điều phối | 4 giây |
| **Tổng** | **40 giây** |

Phân bổ này là deadline cho use-case, không phải cấu hình mọi tầng cùng 40 giây. Connect timeout phải ngắn để phát hiện endpoint không thể truy cập; model request có ngân sách lớn hơn; service dừng toàn bộ quy trình khi deadline 40 giây đã hết. Nếu dùng retry, phải trừ thời gian attempt và backoff khỏi ngân sách còn lại.

### 19. Checklist trước khi phát hành

- [ ] Đã xác định provider dùng SDK riêng hay `RestClient`/`WebClient`.
- [ ] Đã cấu hình connect timeout và read/response timeout ở đúng HTTP client.
- [ ] Với OpenAI/Anthropic, đã đặt request timeout qua property hoặc provider options.
- [ ] Với provider dùng `RestClient` và `WebClient`, đã cấu hình cả lời gọi đồng bộ lẫn streaming.
- [ ] Đã phân biệt inter-chunk inactivity timeout với maximum stream duration.
- [ ] Có deadline toàn tác vụ ở application service hoặc gateway.
- [ ] Timeout của mỗi bước không vượt thời gian còn lại của task deadline.
- [ ] Retry được giới hạn, chỉ áp dụng cho lỗi có khả năng phục hồi và không nhân tầng vô hạn.
- [ ] Đã tính tổng thời gian attempt cộng backoff trong ngân sách.
- [ ] Có giới hạn token, concurrency, queue và tài nguyên.
- [ ] Proxy/load balancer/server timeout phù hợp với timeout của ứng dụng.
- [ ] Có metric cho connect time, first chunk, read gap, total duration, retries và cancellation.
- [ ] Đã kiểm thử connection refusal, delayed response, slow stream, task deadline và client cancellation.

### Tài liệu tham khảo

- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI 2.1.0 — ChatClient API và Implementation Notes](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Retry](https://docs.spring.io/spring-ai/reference/resilience/retry.html)
- [Spring AI 2.1.0 — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI 2.1.0 — Mistral AI Chat](https://docs.spring.io/spring-ai/reference/api/chat/mistralai-chat.html)
- [Spring Boot 4.0 — Calling REST Services](https://docs.spring.io/spring-boot/4.0/reference/io/rest-client.html)

### Tóm tắt

Connection timeout giới hạn thời gian thiết lập kết nối; read/response timeout giới hạn thời gian chờ dữ liệu hoặc khoảng im lặng giữa các lần đọc; task deadline giới hạn toàn bộ use-case. Trong Spring AI 2.1.0, OpenAI và Anthropic có timeout riêng của SDK, còn các tích hợp dùng `RestClient`/`WebClient` cần cấu hình đúng transport cho cả call và streaming. Retry phải được tính vào ngân sách tổng, còn cancellation ở tầng ứng dụng cần được kiểm tra với HTTP client thực tế. Phân chia timeout theo từng tầng, quan sát latency và kiểm thử các tình huống mạng giúp ứng dụng tránh chờ vô hạn mà vẫn cho phép tác vụ AI hợp lệ hoàn tất.
