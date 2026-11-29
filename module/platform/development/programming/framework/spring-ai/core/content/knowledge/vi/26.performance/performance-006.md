# Tái sử dụng tài nguyên kết nối và tránh tạo client trong từng yêu cầu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vòng đời của `ChatClient`, `ChatModel` và HTTP connection pool.
- Đăng ký và tái sử dụng `ChatClient` trong Spring container thay vì tạo mới ở mỗi request.
- Hiểu cách HTTP client giữ kết nối, tái sử dụng connection và quản lý pool.
- Cấu hình giới hạn kết nối, hàng đợi chờ, thời gian chờ và vòng đời connection.
- Quản lý tải đồng thời, đặc biệt khi có request streaming kéo dài.
- Theo dõi pool và kiểm thử hiệu năng để tìm điểm nghẽn.

## 1. Vì sao cần tái sử dụng client và kết nối?

Ứng dụng Spring AI thường gọi model nhiều lần trong một phiên hoạt động. Nếu mỗi request đều tạo lại các đối tượng client hoặc HTTP transport, ứng dụng có thể lặp lại công việc khởi tạo, cấp phát bộ nhớ, thiết lập cấu hình và tạo kết nối mạng mới.

Việc thiết lập kết nối có thể bao gồm DNS lookup, TCP handshake, TLS handshake và thương lượng giao thức. Với HTTPS, các bước này làm tăng độ trễ trước khi request đến provider. Nếu connection được giữ trong pool và tái sử dụng, request tiếp theo có thể dùng lại kết nối đã thiết lập, giảm chi phí và số lượng socket phải quản lý.

Trong Spring AI cần phân biệt ba lớp:

| Thành phần | Vai trò | Vòng đời phù hợp |
| --- | --- | --- |
| `ChatClient` | API fluent để tạo prompt, chọn options/advisors và gọi model. | Thường tạo một lần lúc khởi động và tái sử dụng. |
| `ChatModel` / provider API | Thực hiện request tới model qua integration của provider. | Thường do Spring quản lý và tái sử dụng như bean. |
| HTTP client và connection pool | Quản lý kết nối mạng, keep-alive, timeout và socket. | Tái sử dụng trong suốt vòng đời ứng dụng; đóng khi ứng dụng shutdown. |

Tạo một `ChatClient` mới không nhất thiết mở một TCP connection mới. Connection do HTTP transport bên dưới quản lý. Tuy nhiên, tạo client và transport liên tục có thể làm tăng chi phí khởi tạo, khiến cấu hình phân tán và làm mất cơ hội dùng chung pool. Mục tiêu là giữ các đối tượng hạ tầng dùng chung ổn định, còn prompt và dữ liệu request được tạo riêng cho từng lần gọi.

## 2. Tạo ChatClient một lần bằng Spring bean

Khi dùng Spring AI Boot starter, ứng dụng thường có thể inject `ChatClient.Builder` đã được cấu hình với `ChatModel` mặc định. Hãy build `ChatClient` trong một `@Bean` và inject bean đó vào service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("Bạn là trợ lý hỗ trợ khách hàng.")
                .build();
    }
}
```

Service tái sử dụng client đã tạo:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(ChatClient assistantChatClient) {
        this.chatClient = assistantChatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

Mặc định bean do `@Bean` khai báo là singleton trong Spring ApplicationContext. Nhiều request có thể cùng sử dụng `ChatClient` này; mỗi lần gọi `prompt()` tạo request specification riêng.

Spring AI Boot starter cung cấp builder đã được cấu hình theo `ChatModel` và các thành phần auto-configuration của phiên bản đang dùng. Builder có thể có scope riêng để hỗ trợ tạo các client với defaults khác nhau; dù vậy, ứng dụng chỉ nên gọi `build()` ở giai đoạn cấu hình và giữ client đã tạo trong bean. Không giữ builder rồi build client trong mỗi lần gọi service.

Tránh viết code kiểu sau trong controller hoặc service:

```java
// Không nên: tạo và cấu hình client lại cho mỗi request.
public String answer(String question, ChatClient.Builder builder) {
    ChatClient client = builder.build();
    return client.prompt().user(question).call().content();
}
```

Nếu mỗi client cần default system message, advisor hoặc options khác nhau, hãy tạo các bean riêng lúc khởi động và đặt tên rõ ràng. Không tạo một client mới cho từng người dùng chỉ để gắn conversation ID hoặc dữ liệu request; truyền thông tin đó ở cấp prompt/advisor request.

## 3. Tách cấu hình dùng chung khỏi dữ liệu từng request

Các giá trị ổn định như model mặc định, system instruction chung, advisor dùng chung hoặc HTTP transport nên được cấu hình ở tầng bean. Dữ liệu thay đổi theo request như câu hỏi, conversation ID, tenant context và options riêng nên được truyền khi tạo prompt.

Ví dụ:

```java
public String answer(String question, String conversationId) {
    return chatClient.prompt()
            .user(question)
            .advisors(advisor -> advisor.param("conversationId", conversationId))
            .call()
            .content();
}
```

API advisor cụ thể phụ thuộc advisor được dùng và phiên bản Spring AI. Điểm cần giữ là dữ liệu của request phải đi qua tham số cục bộ của lần gọi; không lưu `conversationId`, user ID hoặc prompt hiện tại vào field mutable của singleton service hay singleton client.

Không thay đổi một builder hoặc cấu hình dùng chung trong lúc nhiều request đang chạy. Nếu cần tạo client có defaults khác nhau, cấu hình chúng trước khi publish bean và sau đó tái sử dụng client đã build.

## 4. ChatClient không phải connection pool

`ChatClient` là abstraction ở tầng ứng dụng. Nó sử dụng `ChatModel` hoặc API provider để gửi request. HTTP connection pool nằm sâu hơn, thường thuộc HTTP client mà provider integration sử dụng.

Một luồng tổng quát:

```mermaid
flowchart TD
    A[Controller / Service] --> B[Singleton ChatClient]
    B --> C[ChatModel / Provider API]
    C --> D[HTTP client dùng chung]
    D --> E[Connection pool]
    E --> F[Provider endpoint]
    E --> G[Connection được tái sử dụng]
```

Do đó, chỉ tạo `ChatClient` singleton chưa đủ để chứng minh connection được tái sử dụng. Cần kiểm tra HTTP transport mà integration đang dùng, cách cấu hình pool và cách vòng đời transport được quản lý.

Các provider integration của Spring AI có thể dùng `RestClient`, `WebClient`, SDK riêng hoặc transport khác tùy provider và phiên bản. Không áp dụng cấu hình của Reactor Netty cho một integration đang dùng Apache HttpClient hoặc SDK riêng nếu adapter không hỗ trợ điểm cấu hình đó.

## 5. Connection pooling và keep-alive

Connection pool giữ một tập kết nối đã thiết lập để nhiều request có thể dùng lại. Khi một request hoàn tất, connection có thể trở lại trạng thái rảnh và được dùng cho request kế tiếp, tùy giao thức và transport.

Các khái niệm quan trọng:

- **Maximum connections:** số kết nối tối đa pool được phép mở.
- **Per-route limit:** giới hạn kết nối đến một host/route cụ thể.
- **Pending acquire:** số request đang chờ lấy connection từ pool.
- **Acquire timeout:** thời gian tối đa chờ một connection rảnh.
- **Max idle time:** thời gian connection được phép nằm rảnh trước khi bị loại bỏ.
- **Max lifetime:** tuổi tối đa của một connection, kể cả khi vẫn hoạt động.
- **Keep-alive:** cho phép connection tiếp tục được sử dụng sau khi một response hoàn tất.

Pooling giúp giảm số lần handshake và socket churn. Tuy nhiên, pool quá nhỏ làm request xếp hàng và tăng latency; pool quá lớn có thể gây áp lực lên provider, file descriptor, bộ nhớ và giới hạn kết nối của hệ điều hành.

HTTP/2 có thể multiplex nhiều request trên cùng một kết nối, nên số connection không nhất thiết bằng số request đồng thời. Cần căn cứ vào giao thức, giới hạn stream của server và đặc điểm transport khi chọn thông số.

## 6. Cấu hình pool cho WebClient với Reactor Netty

Một số integration hoặc custom adapter cho phép cấu hình `WebClient`. Với trường hợp đó, có thể tạo `ConnectionProvider` dùng chung và gắn nó vào `HttpClient`:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class AiWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider aiConnectionProvider() {
        return ConnectionProvider.builder("ai-provider-pool")
                .maxConnections(80)
                .pendingAcquireMaxCount(160)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .build();
    }

    @Bean
    WebClient aiWebClient(ConnectionProvider aiConnectionProvider) {
        HttpClient httpClient = HttpClient.create(aiConnectionProvider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .responseTimeout(Duration.ofSeconds(45));

        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

Đây là ví dụ cấu hình transport cho Reactor Netty, không phải property cấu hình chung của mọi Spring AI provider. Chỉ dùng khi integration cho phép inject hoặc tùy biến `WebClient`/`WebClient.Builder`. Nếu provider starter đang tạo transport riêng, cần dùng customization point mà starter công bố thay vì tạo một `WebClient` không được sử dụng.

Các con số `80`, `160`, `2 giây`, `30 giây`, `5 phút` và `45 giây` chỉ là giá trị minh họa. Hãy hiệu chỉnh bằng tải thực tế, quota provider, giới hạn HTTP server và tài nguyên của ứng dụng. `responseTimeout` ở transport không nhất thiết là deadline tổng của toàn bộ tác vụ AI; cần đặt thêm timeout nghiệp vụ phù hợp.

Bean `ConnectionProvider` được dispose khi Spring context shutdown nhờ `destroyMethod`. Nếu tự tạo pool ngoài Spring, phải quản lý việc đóng pool rõ ràng để tránh rò rỉ thread và socket.

## 7. Cấu hình HTTP client đồng bộ

Một số integration sử dụng `RestClient` và request factory đồng bộ. Khi dùng Apache HttpClient 5 làm transport, có thể cấu hình connection manager dùng chung:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class AiRestClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient aiApacheHttpClient() {
        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(30)
                        .setDefaultConnectionConfig(ConnectionConfig.custom()
                                .setConnectTimeout(Timeout.ofSeconds(3))
                                .setSocketTimeout(Timeout.ofSeconds(45))
                                .build())
                        .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }

    @Bean
    RestClient aiRestClient(CloseableHttpClient aiApacheHttpClient) {
        var requestFactory = new HttpComponentsClientHttpRequestFactory(
                aiApacheHttpClient);
        return RestClient.builder()
                .requestFactory(requestFactory)
                .build();
    }
}
```

Đoạn mã minh họa cách tạo pool cho `RestClient` trong Spring Framework 6 với Apache HttpClient 5. Cần khai báo dependency tương ứng và kiểm tra API theo phiên bản Spring Framework/HttpClient đang dùng. Một số provider integration của Spring AI không nhận `RestClient` tùy chỉnh trực tiếp; khi đó phải cấu hình builder hoặc request factory tại điểm mở rộng của provider, nếu được hỗ trợ.

Không tạo `CloseableHttpClient`, connection manager hoặc request factory mới trong mỗi method service. Các đối tượng này cần được dùng chung và được đóng khi ứng dụng shutdown.

## 8. Chọn pool size theo tải thực tế

Không có một giá trị `maxConnections` phù hợp với mọi ứng dụng. Có thể bắt đầu bằng cách đo:

- Số request AI đồng thời ở giờ cao điểm.
- Thời gian trung bình và p95/p99 của một lần gọi.
- Tỷ lệ request streaming và thời lượng stream.
- Giới hạn kết nối, request và token của provider.
- Số instance ứng dụng cùng chia sẻ quota.
- CPU, bộ nhớ, file descriptor và giới hạn socket trên mỗi instance.

Nếu có nhiều request cùng chờ connection, hãy kiểm tra pool active/pending và acquire timeout. Nếu pool thường xuyên rảnh nhưng request vẫn chậm, điểm nghẽn có thể nằm ở provider, model generation, DNS, TLS, gateway hoặc xử lý ứng dụng.

Một ước lượng ban đầu có thể dùng Little’s Law: số request đồng thời trung bình xấp xỉ throughput nhân với thời gian lưu lại trong hệ thống. Đây chỉ là cách ước lượng tải, không thay thế benchmark và không trực tiếp xác định số connection cần mở, đặc biệt khi có HTTP/2 multiplexing hoặc streaming.

Tăng pool size không làm model sinh token nhanh hơn. Nó chỉ giúp giảm chờ lấy connection khi pool là nút thắt. Nếu provider đã đạt quota hoặc giới hạn concurrency, tăng pool có thể làm tỷ lệ lỗi tăng lên.

## 9. Quản lý streaming và request đồng bộ

Một request `ChatClient.stream()` có thể giữ connection trong suốt thời gian model đang sinh nội dung. Nếu mọi request đều dùng chung pool nhỏ, các stream dài có thể chiếm connection và làm request ngắn phải chờ.

Các cách kiểm soát:

- Đặt giới hạn số stream đồng thời theo user, tenant và provider.
- Dùng bulkhead hoặc semaphore để giới hạn tác vụ dài.
- Cân nhắc pool riêng cho streaming và request đồng bộ nếu transport/provider hỗ trợ cấu hình tách biệt.
- Đặt timeout idle, deadline tổng và chính sách hủy khi client disconnect.
- Không buffer toàn bộ stream trong bộ nhớ nếu giao diện cần nhận chunk trực tiếp.
- Đo thời gian đến chunk đầu tiên và thời lượng stream, không chỉ tổng latency.

Tách pool không phải lúc nào cũng cần. Nếu provider có giới hạn connection thấp hoặc dùng HTTP/2 hiệu quả, một pool có quota và concurrency policy phù hợp có thể đủ. Quyết định dựa trên số liệu đo.

## 10. Tái sử dụng client nhưng giữ request độc lập

Các client dùng chung cần giữ cấu hình ổn định và không chứa state riêng của người dùng. Ví dụ, không lưu lịch sử hội thoại vào field của singleton service rồi thay đổi mỗi lần request.

Hãy truyền dữ liệu request qua tham số:

```java
public String answer(String question, String locale) {
    return chatClient.prompt()
            .system("Trả lời bằng ngôn ngữ: " + locale)
            .user(question)
            .call()
            .content();
}
```

Trong ví dụ, `locale` được gắn vào system message của riêng request. Nếu cần conversation memory, hãy truyền `conversationId` qua API tham số của advisor memory đang dùng; cú pháp cụ thể phụ thuộc advisor. Nếu advisor giữ state, phải xác nhận nó an toàn khi dùng đồng thời hoặc tạo state riêng cho request. Tái sử dụng `ChatClient` không có nghĩa mọi object phụ thuộc đều tự động thread-safe.

Với multi-tenant, không giữ tenant context trong một mutable field dùng chung. Lấy context từ security principal của request và truyền theo cơ chế context propagation phù hợp với MVC hoặc Reactor.

## 11. Lifecycle và đóng tài nguyên

Spring quản lý vòng đời bean singleton. Khi ứng dụng shutdown, các bean có callback destroy có thể đóng HTTP client, connection provider và scheduler liên quan.

Nguyên tắc:

- Ưu tiên để Spring Boot/provider starter quản lý transport đã auto-configure.
- Nếu tự tạo connection pool, đăng ký thành bean và khai báo destroy method phù hợp.
- Không dispose pool sau từng request.
- Không tạo thread pool hoặc scheduler mới mỗi lần gọi model.
- Khi reload cấu hình, thay pool theo quy trình có kiểm soát và đóng pool cũ sau khi request đang chạy kết thúc.
- Không giữ response body hoặc stream mở sau khi caller đã hoàn tất/hủy.

Nếu dùng client SDK riêng, đọc hướng dẫn lifecycle của SDK: một số client cần `close()`, một số dùng transport dùng chung và một số quản lý tài nguyên qua Spring bean. Không gọi `close()` trên một client dùng chung sau mỗi request.

## 12. Quan sát connection pool và hiệu năng

Nên theo dõi các chỉ số theo provider/route:

| Chỉ số | Dấu hiệu cần chú ý |
| --- | --- |
| Active connections | Pool thường xuyên chạm max có thể gây queueing. |
| Idle connections | Quá ít idle trong giờ cao điểm có thể khiến phải mở kết nối mới thường xuyên. |
| Pending acquire | Tăng kéo dài cho thấy request đang chờ connection. |
| Acquire timeout count | Request không lấy được connection trong thời hạn. |
| Connection creation/close rate | Tăng cao có thể cho thấy pool không được tái sử dụng hoặc upstream đóng connection. |
| Connect/TLS latency | Cao bất thường cho thấy vấn đề mạng hoặc handshake. |
| Response latency | Tách thời gian chờ provider với thời gian lấy connection. |
| First-token latency | Quan trọng với streaming UX. |
| Stream duration | Stream dài có thể giữ tài nguyên lâu. |

Gắn correlation ID và route/model vào trace hoặc log có cấu trúc. Tránh dùng prompt, user ID hoặc conversation ID làm label metric có cardinality cao. Không ghi API key, authorization header hoặc nội dung nhạy cảm.

Reactor Netty và Apache HttpClient có cách expose metrics riêng; bật instrumentation theo transport đang dùng. Không giả định mọi integration Spring AI đều tự xuất cùng bộ metric.

## 13. Kiểm thử tái sử dụng và tải đồng thời

Có thể kiểm tra thiết kế ở nhiều mức:

| Kiểm thử | Nội dung |
| --- | --- |
| Bean lifecycle test | Xác nhận service nhận cùng bean `ChatClient` do Spring quản lý, không tự tạo client trong method request. |
| HTTP transport integration test | Xác nhận nhiều request có thể dùng lại connection theo keep-alive của server test. |
| Concurrency test | Gửi nhiều request đồng thời và xác nhận request context không bị trộn. |
| Pool saturation test | Tạo tải vượt giới hạn pool để quan sát pending acquire và timeout. |
| Streaming test | Mô phỏng stream dài, client cancel và kiểm tra tài nguyên được giải phóng. |
| Load test | Đo throughput, p95/p99, first-token latency, connection count và provider errors. |

Khi test connection reuse, dùng một mock HTTP server hỗ trợ keep-alive và quan sát số connection được tạo. Không chỉ đếm số object `ChatClient`, vì client object không đại diện cho socket.

Khi test concurrency, mỗi request nên có dữ liệu khác nhau như conversation ID và tenant ID; xác minh response hoặc trace không lẫn context giữa các request. Nếu test dùng model thật, giới hạn số request, quản lý chi phí và dùng dữ liệu không nhạy cảm.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| `ChatClient.builder()` hoặc `builder.build()` trong mỗi request | Tạo object và cấu hình lặp lại, khó quản lý defaults. | Build client thành bean và tái sử dụng. |
| Tạo HTTP client/pool trong method service | Connection không được chia sẻ hiệu quả, tăng socket và handshake. | Tạo transport một lần, quản lý bằng Spring. |
| Dùng chung mutable builder giữa nhiều request | Cấu hình request có thể ảnh hưởng lẫn nhau. | Cấu hình builder lúc khởi động; dữ liệu request truyền riêng. |
| Pool quá nhỏ | Pending acquire và timeout tăng. | Đo concurrency, thời gian giữ connection và điều chỉnh pool. |
| Pool quá lớn | Tăng tài nguyên và có thể vượt giới hạn provider. | Giới hạn theo quota và tải thực tế. |
| Không giới hạn streaming | Stream dài chiếm connection và tài nguyên. | Bulkhead, timeout và concurrency limit. |
| Dispose client sau mỗi request | Request khác mất transport hoặc phải tạo lại kết nối. | Đóng tài nguyên khi application context shutdown. |
| Chỉ đo tổng latency | Không biết chậm do pool hay model. | Đo acquire, connect, first token, response và stream duration. |

## 15. Checklist triển khai

- Tạo `ChatClient` thành Spring bean và inject vào service.
- Tái sử dụng `ChatModel` và provider API do starter quản lý.
- Xác minh HTTP transport thực tế của từng provider integration.
- Dùng connection pool dùng chung và cấu hình lifecycle rõ ràng.
- Đặt max connections, pending queue, acquire timeout và idle/lifetime theo tải.
- Đặt connect timeout, response/read timeout và deadline nghiệp vụ.
- Giới hạn streaming concurrency và xử lý cancellation.
- Không lưu request-specific state trong singleton client/service.
- Theo dõi active/idle/pending connection và latency theo giai đoạn.
- Kiểm thử connection reuse, concurrency, pool saturation và shutdown.

## Ghi nhớ

`ChatClient` là API gọi model ở tầng ứng dụng; HTTP connection pool nằm ở transport bên dưới. Hãy tạo `ChatClient` và `ChatModel` trong Spring container, tái sử dụng chúng qua nhiều request và truyền dữ liệu thay đổi ở cấp prompt. Connection reuse phụ thuộc HTTP client và provider integration, nên cần xác minh transport thật và cấu hình pool tại đúng điểm mở rộng.

Pool cần có giới hạn kết nối, hàng đợi, timeout và lifecycle rõ ràng. Streaming giữ tài nguyên lâu hơn request đồng bộ, vì vậy cần kiểm soát concurrency và cancellation. Đo pool metrics cùng latency từng giai đoạn để điều chỉnh dựa trên tải thực tế; tăng số connection không làm model sinh nhanh hơn nếu nút thắt nằm ở provider.

## Câu hỏi tự kiểm tra

1. `ChatClient`, `ChatModel` và HTTP connection pool khác nhau ở trách nhiệm nào?
2. Vì sao không nên build `ChatClient` trong từng request?
3. Tại sao tạo singleton `ChatClient` chưa đủ để chứng minh connection được tái sử dụng?
4. `maxConnections`, pending acquire và acquire timeout ảnh hưởng đến request như thế nào?
5. Vì sao streaming có thể làm request đồng bộ phải chờ khi dùng chung pool nhỏ?
6. Những metrics nào giúp phân biệt pool saturation với model/provider latency?
