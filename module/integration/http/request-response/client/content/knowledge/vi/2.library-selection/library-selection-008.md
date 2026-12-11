# Chi phí phụ thuộc, cấu hình, kiểm thử và bảo trì của từng lựa chọn

> **Chương: Lựa chọn thư viện**  
> **Phạm vi:** HTTP client cho ứng dụng tích hợp dịch vụ trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`.

## 1. Vì sao lựa chọn HTTP client là quyết định về chi phí vòng đời?

Khi viết một lời gọi HTTP, khác biệt giữa các thư viện có thể chỉ là vài dòng mã. Tuy nhiên, trong hệ thống vận hành nhiều năm, tổng chi phí còn đến từ **dependency**, cách quản lý cấu hình, mức độ dễ kiểm thử, công sức cập nhật phiên bản, khả năng quan sát lỗi mạng và chi phí đổi công nghệ sau này.

Mục tiêu của module này là thiết kế HTTP client tin cậy, từ URI, phương thức, header, phản hồi, xác thực đến timeout, retry, connection pool, quan sát và kiểm thử tình huống mạng bất thường. Vì vậy, chọn thư viện chỉ bằng tiêu chí “API nào viết ngắn hơn” sẽ bỏ sót phần lớn công việc quan trọng.

Một cách nhìn thực tế:

```text
Tổng chi phí sở hữu của lựa chọn HTTP client
  = Chi phí đưa vào dự án
  + Chi phí cấu hình và chuẩn hóa
  + Chi phí viết/chạy/bảo trì kiểm thử
  + Chi phí vận hành và xử lý sự cố
  + Chi phí cập nhật bảo mật và phiên bản
  + Chi phí thay đổi hoặc di chuyển sau này
```

Không cần ép mọi thành phần thành số tiền ngay từ đầu. Có thể đánh giá **công việc phát sinh**, **rủi ro** và **người sẽ chịu trách nhiệm** ở từng giai đoạn. Một lựa chọn hợp lý cho ứng dụng Java thuần có thể không tối ưu cho hệ thống Spring MVC; một lựa chọn tốt cho đường xử lý reactive chưa chắc đáng giá với job chạy mỗi giờ.

**Sau bài học, bạn sẽ có thể:**

- Phân loại dependency trực tiếp, dependency bắc cầu và chi phí tương thích phiên bản của từng HTTP client.
- Liệt kê cấu hình mạng/bảo mật thực sự cần sở hữu khi dùng JDK `HttpClient`, Spring `RestClient` và Spring `WebClient`.
- Thiết kế chiến lược kiểm thử theo tầng, từ unit test đến lỗi mạng có kiểm soát.
- Lập kế hoạch bảo trì, nâng cấp và thay transport mà không làm lan rộng thay đổi trong nghiệp vụ.
- Chọn thư viện theo **ngữ cảnh hệ thống** bằng ma trận quyết định có tiêu chí kiểm chứng được.

## 2. Các phương án thường xuất hiện trong dự án Java

Trong phạm vi bài này, ba lựa chọn chính là **JDK HttpClient**, **Spring RestClient** và **Spring WebClient**. Apache HttpComponents Client hoặc OkHttp được nhắc đến như các lựa chọn transport/chuyên biệt khi hệ thống có yêu cầu cụ thể. Đây không phải bảng xếp hạng tuyệt đối.

| Phương án | Hình thức API | Nhu cầu dependency ban đầu | Ngữ cảnh thường phù hợp | Chi phí đáng chú ý |
| --- | --- | --- | --- | --- |
| **JDK `java.net.http.HttpClient`** | Java chuẩn; đồng bộ `send` hoặc bất đồng bộ `sendAsync` | Có sẵn trong JDK 11+; không cần thêm thư viện HTTP riêng | Java thuần, SDK, CLI, dịch vụ nhỏ, hệ thống muốn giảm dependency | Tự thiết kế adapter, JSON mapping, status mapping, metrics, retry và conventions nếu chưa có framework |
| **Spring `RestClient`** | Fluent API đồng bộ, thuộc Spring Framework 6.1+ | Cần `spring-web` và dependency liên quan; nhiều dự án Spring đã có | Spring MVC, ứng dụng imperative, tích hợp đồng bộ cần conventions Spring | Phụ thuộc Spring và request factory/transport; phải kiểm soát error mapping, timeout và cấu hình tích hợp |
| **Spring `WebClient`** | API reactive dựa trên Reactor (`Mono`/`Flux`) | Cần `spring-webflux`, Reactor và một HTTP connector/transport phù hợp | Luồng reactive, xử lý nhiều I/O đồng thời, streaming, yêu cầu kiểm soát subscription/cancellation | Kiểm thử async, propagation context, quản lý scheduler/backpressure và connector/pool phức tạp hơn |
| **Apache HttpClient / OkHttp** | API HTTP chuyên biệt; đôi khi dùng làm transport dưới Spring | Thêm dependency và các module tương ứng | Có nhu cầu pool/proxy/TLS/HTTP behavior đặc thù hoặc đã chuẩn hóa sẵn trong tổ chức | Quản lý phiên bản và cấu hình transport, cách tích hợp framework, tương thích giữa các major version |

**Điểm phân biệt quan trọng:** `RestClient` và `WebClient` là API ở tầng framework. Hiệu năng kết nối, pool, proxy và một phần timeout phụ thuộc **HTTP transport phía dưới**. Hai ứng dụng cùng dùng `RestClient` có thể có hành vi kết nối khác nhau nếu một ứng dụng dùng JDK request factory, ứng dụng khác dùng Apache HttpComponents.

### Cây lựa chọn khởi đầu

```mermaid
flowchart TD
    A["Ứng dụng cần gọi HTTP"] --> B{"Đã phụ thuộc Spring?"}
    B -- "Không" --> C{"Cần mô hình reactive/streaming?"}
    C -- "Không" --> D["Ưu tiên JDK HttpClient<br/>và adapter nghiệp vụ"]
    C -- "Có" --> E["Đánh giá WebClient hoặc<br/>HTTP async phù hợp kiến trúc"]
    B -- "Có" --> F{"Luồng xử lý đang reactive?"}
    F -- "Có" --> G["Đánh giá WebClient<br/>với connector rõ ràng"]
    F -- "Không" --> H["Đánh giá RestClient<br/>và request factory rõ ràng"]
    D --> I["Kiểm tra yêu cầu thực tế:<br/>TLS, proxy, pooling, test, vận hành"]
    E --> I
    G --> I
    H --> I
```

Sơ đồ chỉ là điểm bắt đầu. Quyết định cuối cùng phải đi qua yêu cầu chức năng, môi trường triển khai và khả năng bảo trì của đội ngũ.

## 3. Chi phí phụ thuộc: nhiều hơn số thư viện trong file build

### 3.1. Dependency trực tiếp và bắc cầu

Giả sử dự án Java thuần dùng JDK `HttpClient` để gọi API trả JSON. Phần **HTTP transport** không cần một thư viện ngoài JDK, nhưng ứng dụng vẫn có thể cần Jackson/Gson hoặc trình xử lý JSON khác. Nếu phải thêm logic retry, tracing hay circuit breaker, các phần này cũng cần được thiết kế hoặc lấy từ thư viện đã có.

Với Spring:

- Nếu ứng dụng **đã dùng Spring Web**, bổ sung `RestClient` có thể gần như không tăng số dependency cấp cao. Chi phí chủ yếu chuyển sang **cấu hình và conventions**.
- Nếu ứng dụng Java thuần chỉ cần gọi một API, thêm Spring chỉ để viết HTTP client có thể kéo theo Spring Core, Web và các thư viện khác không cần cho bài toán.
- Nếu dùng `WebClient`, API nằm trong `spring-webflux` và dùng kiểu dữ liệu Reactor. Một lựa chọn connector phổ biến là Reactor Netty; nếu mang thêm starter hoặc transport, cần xem **các dependency bắc cầu thực tế**, không mặc định mọi cấu hình có cùng tập jar.
- Với Apache HttpClient hay OkHttp, cần xem nhóm dependency, bản tương thích với Java và cách chúng đi cùng Spring request factory/connector. Sự khác nhau giữa các major version có thể ảnh hưởng API tích hợp.

Ví dụ mô tả dependency trong Gradle Kotlin DSL (**chọn đúng phương án cần dùng, không sao chép tất cả vào một dự án**):

```kotlin
dependencies {
    // Phương án JDK HttpClient:
    // Không cần dependency HTTP ngoài JDK 11+.

    // Phương án RestClient:
    // implementation("org.springframework:spring-web")

    // Phương án WebClient:
    // implementation("org.springframework:spring-webflux")
    // Thêm HTTP connector phù hợp nếu hệ thống chưa cung cấp sẵn:
    // implementation("io.projectreactor.netty:reactor-netty-http")
}
```

Trong dự án Spring Boot, starter/BOM thường quản lý các phiên bản tương thích. Trong dự án Spring không dùng Boot, phải khai báo phiên bản hoặc áp dụng cơ chế quản lý phiên bản phù hợp. Đừng lấy số phiên bản của một thư viện rồi tự phối với nhiều phiên bản Spring/Reactor/Netty bất kỳ.

### 3.2. Dependency nào có thể tạo chi phí?

| Câu hỏi | Vì sao cần hỏi? | Cách thu thập bằng chứng |
| --- | --- | --- |
| Thêm bao nhiêu dependency trực tiếp và bắc cầu? | Tăng bề mặt cập nhật, thời gian tải, kích thước artifact và số thành phần phải theo dõi | Xem dependency graph ở cấu hình runtime/test của **chính bản build** |
| Đang dùng BOM/version alignment chưa? | Có thể có xung đột hoặc override sai phiên bản Spring, Reactor, Netty và thư viện TLS/HTTP | Xem dependency resolution thực tế, lockfile và báo cáo xung đột |
| Thư viện hỗ trợ phiên bản JDK và framework hiện tại không? | Có thể phải nâng JDK/framework trước khi dùng API mới | Đối chiếu tài liệu hỗ trợ của các phiên bản được chọn |
| Có lỗ hổng bảo mật hoặc bản vá còn được duy trì không? | Hệ thống cần cập nhật trong suốt vòng đời chạy production | Quét SCA/SBOM, theo dõi advisory, lịch phát hành, chính sách support |
| Có ràng buộc license, FIPS, proxy hoặc TLS trong tổ chức không? | Một thư viện hợp lệ về kỹ thuật có thể không hợp lệ trong môi trường triển khai | Đối chiếu license và yêu cầu an ninh/vận hành nội bộ |
| Có transport hoặc JSON mapper nào đã được tổ chức chuẩn hóa không? | Tái sử dụng cấu hình và công cụ có thể rẻ hơn mang thêm stack | Xem tiêu chuẩn kỹ thuật của dự án và bằng chứng vận hành |

**JDK không đồng nghĩa “không có chi phí bảo mật”:** `HttpClient` là một phần của JDK, nên lịch vá lỗi và hỗ trợ gắn với phiên bản và nhà phân phối JDK. Không thêm jar HTTP riêng giúp giảm một nhóm dependency, nhưng **không miễn kiểm thử nâng cấp JDK**.

### 3.3. Rủi ro khóa chặt vào framework và transport

Nếu tầng nghiệp vụ gọi trực tiếp `RestClient`, `Mono`, `ClientResponse` hay API của Apache HttpClient khắp codebase, chi phí thay lựa chọn sau này sẽ tăng. Với dự án nhỏ, kiểu dùng trực tiếp có thể hợp lý; khi module tích hợp phát triển nhiều endpoints, cân nhắc tách ranh giới:

```mermaid
flowchart LR
    U["Use case / domain service"] --> I["OrderApi<br/>giao diện theo nghiệp vụ"]
    I --> A["OrderHttpAdapter"]
    A --> T["JDK HttpClient / RestClient / WebClient"]
    T --> X["Orders API"]
```

Giao diện `OrderApi` có thể trả `Order` hay `OrderResult` thay vì chi tiết HTTP. Bên trong adapter sẽ xử lý URI, DTO, auth, timeout và mapping status. Đây là khoản đầu tư hợp lý khi có nhiều caller, cần thay implementation hoặc kiểm thử nghiệp vụ tách biệt. Không nhất thiết tạo quá nhiều abstraction cho một ứng dụng nhỏ chỉ có một call site.

## 4. Chi phí cấu hình: những quyết định không biến mất khi đổi thư viện

Một API fluent giúp viết request gọn hơn, nhưng các vấn đề **URI encoding, auth, timeout, TLS, proxy, redirect, pool và xử lý lỗi** vẫn phải có người chịu trách nhiệm.

| Phạm vi cấu hình | JDK HttpClient | Spring RestClient | Spring WebClient |
| --- | --- | --- | --- |
| URI, base URL và query | Thường dùng `URI`/URI builder riêng; tránh nối chuỗi thủ công | Có base URL, URI template và các cơ chế xây URI trong Spring | Có base URL, URI template và các cơ chế xây URI trong Spring |
| Method, header, body | `HttpRequest.Builder`, body publisher/handler | Fluent API và converter của Spring | Fluent API, codec và kiểu Reactor |
| Connect timeout | Cấu hình qua `HttpClient.Builder` | Phụ thuộc request factory/transport được chọn | Phụ thuộc connector/transport được chọn |
| Request/response timeout | `HttpRequest.Builder.timeout` và cơ chế hủy/giới hạn ở lớp gọi | Phụ thuộc factory/transport; cần kiểm tra định nghĩa timeout | Có thể cấu hình transport và operator `timeout`; cần phân biệt chúng |
| Proxy, TLS, redirect | Cấu hình JDK client, SSL context, proxy selector, redirect policy | Phụ thuộc request factory và transport; framework có thể đặt một số defaults | Phụ thuộc connector/transport và cấu hình reactive |
| Pool và reuse kết nối | JDK quản lý connection reuse nội bộ; không nên tạo client mỗi request | Transport bên dưới quyết định giới hạn/tái sử dụng kết nối | Connector bên dưới quyết định pool, idle TTL và giới hạn |
| Retry, backoff, idempotency | Tự thiết kế hoặc thêm cơ chế phù hợp | Cấu hình ở service layer/interceptor/thư viện retry | Có toán tử reactive, nhưng vẫn phải xét HTTP semantics, backoff và deadline |
| Mapping 4xx/5xx | `send` trả `HttpResponse`, tự kiểm tra `statusCode()` | `retrieve()` mặc định báo lỗi với nhiều 4xx/5xx; có thể tùy biến status handling | `retrieve()` thường biến 4xx/5xx thành lỗi reactive; có thể dùng `exchangeToMono()` để xử lý chi tiết |
| Tracing, metrics, log | Tích hợp thủ công hoặc qua lớp instrumentation | Dễ khớp hệ sinh thái quan sát Spring, tùy cấu hình | Dễ khớp hệ sinh thái quan sát Spring/Reactor, cần để ý context propagation |

Một điểm thường bị bỏ qua: **cùng tên “timeout” có thể khác nghĩa giữa các transport**. Connect timeout giới hạn lúc tạo kết nối; read/response timeout có thể giới hạn khoảng chờ giữa các lần đọc, lúc đợi headers hoặc phạm vi khác tùy thư viện. Deadline tổng của một workflow có thể gồm DNS, connect, TLS, nhiều HTTP requests, backoff và xử lý nghiệp vụ. Vì vậy:

1. Ghi rõ **timeout nào**, tính từ thời điểm nào, giới hạn hành vi nào.
2. Cấu hình **deadline tổng** ở tầng ứng dụng khi cần.
3. Kiểm thử bằng server chậm, server treo trước headers và server gửi body nhỏ giọt.
4. Kiểm tra caller đã hủy thì downstream có còn đang chạy không.

Không giả định đổi JDK `HttpClient` sang WebClient sẽ tự giữ nguyên các timeout vốn có.

### 4.1. Ví dụ Java: JDK HttpClient

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkOrderClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String findOrder(long id, String token)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                    "https://orders.example.com/v1/orders/" + id))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

        HttpResponse<String> response =
                http.send(request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 200) {
            return response.body();
        }
        if (response.statusCode() == 404) {
            return null; // Ví dụ ngắn; thực tế dùng kết quả tường minh.
        }
        throw new IOException(
                "Orders API returned HTTP " + response.statusCode());
    }
}
```

**Chi phí khi áp dụng:** ít dependency HTTP, Java API ổn định trong hệ JDK, nhưng đội ngũ phải thống nhất cách map status, parse JSON, truyền token an toàn, log/trace và chính sách retry. Ví dụ dùng `long id` để không phát sinh vấn đề encoding; với path/query lấy từ dữ liệu người dùng cần dùng URI builder và mã hóa đúng.

Đối với gọi đồng bộ `send`, caller bị chặn cho đến khi có kết quả/ngoại lệ. `sendAsync` có thể giảm việc chặn thread gọi trực tiếp, nhưng đó là `CompletableFuture` và không tự biến toàn hệ thống thành reactive pipeline.

### 4.2. Ví dụ Java: Spring RestClient

Ví dụ sau chủ động chọn **JDK request factory**, giúp người đọc biết transport nào đang vận hành. Các phiên bản Spring và transport cụ thể cần được quản lý tương thích trong dự án.

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public final class RestOrderClient {
    private final RestClient rest;

    public RestOrderClient() {
        HttpClient jdk = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        rest = RestClient.builder()
                .baseUrl("https://orders.example.com")
                .requestFactory(new JdkClientHttpRequestFactory(jdk))
                .build();
    }

    public String findOrder(long id, String token) {
        return rest.get()
                .uri("/v1/orders/{id}", id)
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .body(String.class);
    }
}
```

**Chi phí khi áp dụng:** viết URI và đọc response thuận tiện, có thể tái sử dụng hệ sinh thái Spring về converter, cấu hình, test và observability. Nhưng ví dụ trên **chưa đặt timeout dành riêng cho đọc phản hồi hoặc deadline nghiệp vụ**, và `retrieve()` có chính sách báo lỗi HTTP khác JDK `send`; phải bổ sung khi triển khai thực tế. Nếu chuyển sang Apache HttpComponents request factory, cần rà soát lại cả pooling, proxy, TLS và định nghĩa timeout.

Trong ứng dụng Spring, nên tạo/reuse `RestClient` qua cấu hình chung hoặc bean phù hợp thay vì khởi tạo mới sau mỗi request. Spring Boot cung cấp công cụ cấu hình tích hợp tùy phiên bản, nhưng phải kiểm tra cấu hình cuối cùng được áp dụng.

### 4.3. Ví dụ Java: Spring WebClient

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveOrderClient {
    private final WebClient webClient = WebClient.builder()
            .baseUrl("https://orders.example.com")
            .build();

    public Mono<String> findOrder(long id, String token) {
        return webClient.get()
                .uri("/v1/orders/{id}", id)
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .bodyToMono(String.class)
                .timeout(Duration.ofSeconds(5));
    }
}
```

**Chi phí khi áp dụng:** phép gọi trả về `Mono<String>`; chỉ khi được subscribe thì pipeline mới thực thi. Operator `timeout` giới hạn việc hoàn thành publisher theo phạm vi mà nó bao quanh; nó không thay thế cấu hình connect timeout, pool, proxy và transport. Nếu luồng nghiệp vụ phải đổi toàn bộ từ imperative sang reactive, cần tính thêm công thiết kế luồng bất đồng bộ, quản lý context và xử lý cancellation. Không gọi `block()` trên đường xử lý non-blocking chỉ để chuyển `Mono` thành giá trị đồng bộ.

**Ba đoạn mã trên chưa tương đương về hành vi.** Chúng minh họa phí tổn API/cấu hình, không phải bản triển khai sản xuất hoàn chỉnh. Ví dụ RestClient và WebClient dùng `retrieve()` với xử lý 4xx/5xx khác ví dụ JDK; muốn so sánh công bằng phải thống nhất hợp đồng lỗi, timeout, auth và kết quả trả về trước.

### 4.4. Chi phí “cấu hình phân tán”

Giả sử một dịch vụ gọi năm API, mỗi call site tự tạo HTTP client và đặt timeout khác nhau. Việc thêm retry an toàn hoặc thay proxy có thể cần sửa hàng chục vị trí. Thay vào đó, ưu tiên:

- Một cấu hình **theo từng downstream**: base URL, connect timeout, request timeout, deadline, pool, proxy và credentials.
- Một nơi quy định **status mapping**, JSON codec, cách che dữ liệu nhạy cảm và tags của metrics.
- Một chính sách retry rõ ràng theo **method và nghiệp vụ**, không áp dụng mặc định cho mọi request.
- Cơ chế tái sử dụng client/transport và đóng tài nguyên đúng vòng đời ứng dụng.
- Khả năng override endpoint/timeout trong **test environment** mà không phải thay mã nghiệp vụ.

Cấu hình chung tiết kiệm bảo trì, nhưng đừng tạo một singleton với timeout/retry cố định cho tất cả downstream có SLA khác nhau.

## 5. Chi phí kiểm thử: API đẹp không bảo đảm dễ kiểm thử lỗi mạng

Chi phí kiểm thử gồm khả năng giả lập request/response, xác minh cấu hình, mô phỏng mạng không ổn định, chạy lặp lại ổn định trong CI và phân tích khi test thất bại.

### 5.1. Kiểm thử ở các tầng khác nhau

| Tầng | Mục tiêu | Công cụ/cách làm gợi ý | Giới hạn |
| --- | --- | --- | --- |
| **Unit: logic nghiệp vụ** | Caller xử lý thành công, not found, conflict và lỗi tạm thời đúng hợp đồng | Mock/fake giao diện adapter `OrderApi` | Không chứng minh request HTTP thật được tạo đúng |
| **Client contract: HTTP message** | Method, path/query encoding, headers, auth, body, mapping 2xx/4xx/5xx | Mock HTTP server cục bộ như WireMock, MockWebServer hoặc Java `HttpServer` | Có thể chưa phản ánh proxy/TLS/pool thực tế |
| **Framework-level test** | Kiểm tra cách cấu hình filter, status handler, converter/codec | Spring `MockRestServiceServer` cho `RestClient`, stub `ExchangeFunction` cho `WebClient` | Mock layer có thể bỏ qua kết nối, TLS và pooling thật |
| **Integration/network test** | DNS/connect/TLS/read timeout, reset, đóng kết nối sớm, response chậm, proxy lỗi | Test server + proxy fault injection như Toxiproxy, thiết lập TLS test | Tốn chi phí setup và kiểm soát thời gian hơn unit test |
| **Performance/resilience test** | Concurrency, giới hạn pool, bộ nhớ, file descriptor, đuôi latency, retry amplification | Load test trong môi trường kiểm soát với metrics/trace | Đòi hỏi môi trường và tiêu chí đo phù hợp |
| **Staging/contract with real upstream** | Tương thích API, auth, schema và hạ tầng triển khai | Sandbox hoặc staging API có dữ liệu test | Không nên làm đơn vị kiểm chứng duy nhất vì chậm và dễ không ổn định |

Một test có thể pass khi mock `RestClient` hoặc `WebClient` nhưng vẫn thất bại production do handshake TLS, DNS, proxy hay connection pool. Vì thế, ít nhất một nhóm test phải đi qua **transport thực tế** đã chọn.

### 5.2. Khác biệt về công sức test giữa các thư viện

**JDK HttpClient**

- Thích hợp kiểm thử bằng HTTP server cục bộ để quan sát request thực tế. Java có `com.sun.net.httpserver.HttpServer` trong module `jdk.httpserver` ở các môi trường JDK hỗ trợ, hoặc dùng mock server ngoài.
- Nếu code nghiệp vụ tạo `HttpClient` ngay trong từng phương thức, unit test khó cô lập; nên inject adapter hoặc factory theo nhu cầu.
- Các ngoại lệ như `IOException`, `HttpTimeoutException`, `InterruptedException` cần được chuyển thành lỗi miền nghiệp vụ rõ ràng, tránh bắt tất cả rồi trả kết quả giả.
- Đổi phiên bản JDK có thể tác động TLS, connection reuse hoặc xử lý HTTP/2; cần smoke test có kết nối thật.

**Spring RestClient**

- Có thể dùng `MockRestServiceServer` gắn với `RestClient.Builder` để kiểm tra request và response mà không cần mở socket.
- Dễ kiểm tra bean/configuration trong dự án Spring, nhưng test context có thể chậm hơn unit test Java thuần; dùng mức context phù hợp.
- Cần test thêm qua request factory đã chọn; mock Spring không xác nhận cấu hình pool/SSL/transport.
- Khi đổi từ `RestTemplate` hoặc JDK sang `RestClient`, đặc biệt so sánh mặc định xử lý status lỗi, converters và redirect.

**Spring WebClient**

- Có thể stub `ExchangeFunction` để kiểm tra cách build request, mapping response và logic filter.
- Dùng Reactor `StepVerifier` để kiểm tra phát ra giá trị/lỗi, completion/cancellation và hành vi retry/backoff trong pipeline. Dùng virtual time khi phù hợp với các operator lập lịch.
- Phải kiểm tra việc **subscribe**, xử lý lỗi bất đồng bộ, retry lặp tác dụng phụ và giải phóng tài nguyên khi hủy request.
- Test transport thực tế vẫn cần thiết cho connection pool, proxy, TLS và read timeout. Reactive test không tự kiểm chứng các chi tiết này.

### 5.3. Bộ tình huống mạng bất thường cần tự động hóa

| Tình huống gây lỗi | Kỳ vọng cần kiểm tra | Điểm thường sai |
| --- | --- | --- |
| Host không phân giải được | Lỗi có phân loại; không retry vô tận | Nhầm thành HTTP `404` hoặc che mất nguyên nhân |
| Kết nối bị từ chối | Fail nhanh sau timeout/connection policy phù hợp | Không có connect timeout; mở nhiều client mới |
| TLS handshake hoặc chứng chỉ sai | Không bỏ qua xác minh chứng chỉ để “chữa cháy” | Tắt hostname verification/trust-all ngoài test |
| Server nhận request nhưng không gửi headers | Request/response deadline hoạt động | Chỉ có connect timeout |
| Server gửi headers rồi body rất chậm | Thời gian kết thúc thực tế trong ngân sách | Chỉ giới hạn thời gian chờ headers hoặc inactivity |
| Server đóng kết nối khi đang đọc body | Báo lỗi dữ liệu không hoàn chỉnh | Coi response lỗi là thành công |
| Gateway trả `429` kèm `Retry-After` | Backoff đúng, tôn trọng giới hạn | Retry tức thời làm tăng tải |
| Gateway trả `502`/`503`/`504` | Retry theo điều kiện, có deadline và giới hạn | Retry đồng thời ở client lẫn gateway tạo khuếch đại |
| `POST` xử lý xong nhưng mất response | Không tạo giao dịch trùng | Retry mù không dùng idempotency key |
| Pool hết slot hoặc kết nối nhàn rỗi bị đóng | Không treo vô hạn; phục hồi theo chính sách | Rò rỉ response body/connection hoặc thiếu giới hạn |
| Redirect sang host khác | Không rò rỉ token; chính sách redirect rõ ràng | Chuyển tiếp `Authorization` tùy tiện |
| Cancellation hoặc caller bị ngắt | Hủy công việc hợp lý, bảo toàn interruption | Nuốt `InterruptedException` hoặc tiếp tục tạo request |

Các test bất thường nên **xác định được thời điểm gây lỗi**, tránh phụ thuộc sự cố Internet ngẫu nhiên. Ví dụ server test giữ response 300 ms trong khi deadline đặt 100 ms có thể chứng minh timeout, nhưng thời gian thực trên CI dao động; cần thiết kế khoảng cách đủ rõ, giới hạn toàn test và log để chẩn đoán.

### 5.4. Kiểm thử hợp đồng lỗi dùng chung

Trước khi so sánh hoặc đổi client, lập một **bảng kết quả chuẩn hóa**:

| Đầu ra ở tầng HTTP | Kết quả dành cho tầng nghiệp vụ (ví dụ) | Có retry tự động không? |
| --- | --- | --- |
| `200` + body đúng schema | `Success<Order>` | Không |
| `404` | `OrderNotFound` | Không |
| `401` / `403` | `AuthFailure` / `Forbidden` | Không retry y nguyên |
| `409` | `Conflict` | Theo hợp đồng nghiệp vụ, không tự đoán |
| `429` | `RateLimited(retryAfter)` | Có thể, nếu có ngân sách và chính sách |
| `502` / `503` / `504` | `UpstreamUnavailable` | Có điều kiện và giới hạn |
| Timeout hoặc mất response | `OutcomeUnknown` nếu thao tác có side effect | Chỉ khi bảo đảm an toàn về idempotency |
| Body JSON sai schema | `InvalidUpstreamResponse` | Thường không retry vô hạn |

Ba thư viện có ngoại lệ/default khác nhau. Chuẩn hóa cách **biểu diễn kết quả** tại ranh giới adapter giúp kiểm thử và thay implementation mà caller không phải biết đến `HttpResponse`, `RestClientResponseException` hay `WebClientResponseException`.

## 6. Chi phí bảo trì: một HTTP client tồn tại qua nhiều lần nâng cấp

### 6.1. Ai chịu trách nhiệm cập nhật?

| Hạng mục | JDK HttpClient | Spring RestClient | Spring WebClient |
| --- | --- | --- | --- |
| Nâng transport chủ yếu | Theo lịch nâng JDK và cấu hình JDK | Theo request factory/transport được chọn và Spring | Theo connector/transport được chọn, Reactor/Spring |
| Theo dõi CVE | Security advisory của JDK + các thư viện phụ trợ | Spring + transport + dependencies bắc cầu | Spring WebFlux + Reactor + connector + dependencies bắc cầu |
| Đổi API source | Thường ít nếu chỉ dùng API JDK ổn định; vẫn kiểm thử runtime | Chịu thay đổi major version và cách cấu hình Spring | Chịu thay đổi Spring/Reactor/connector, đặc biệt khi tích hợp reactive |
| Nâng TLS/HTTP version | Cần test hành vi của JDK mới và đối tác | Cần test stack thực tế ở factory được chọn | Cần test stack thực tế ở connector được chọn |
| Điều tra sự cố mạng | Đòi hỏi log/metrics đã tự tích hợp | Có thể tận dụng hệ sinh thái Spring, vẫn cần hiểu transport | Có thể tận dụng Spring/Reactor, vẫn cần hiểu context và event loop |

Không kết luận một lựa chọn “an toàn hơn” chỉ từ số dependency. Thư viện được tổ chức cập nhật đều, có tài liệu rõ và có người sở hữu có thể rủi ro thấp hơn một giải pháp tự viết không được kiểm tra.

### 6.2. Những thay đổi dễ gây regression

1. **Nâng JDK:** chứng chỉ/trust store, thuật toán TLS được chấp nhận, hành vi DNS, HTTP/2 và timeout có thể thay đổi.
2. **Nâng Spring/Boot:** cách auto-configure, request factory/connector mặc định, exception mapping hoặc cấu hình observability có thể khác.
3. **Thay transport:** một cấu hình read timeout ở client cũ có thể không map trực tiếp sang transport mới; pooling và proxy cần khai báo lại.
4. **Đổi gateway hoặc đường mạng:** `502/503/504`, limit body, header forwarding, keep-alive, idle timeout có thể đổi dù code ứng dụng giữ nguyên.
5. **Đổi hợp đồng upstream:** schema body, status, rate limit, idempotency và thời gian phản hồi có thể làm policy client sai.
6. **Đổi môi trường chạy:** container, JVM flags, DNS, CA bundle, egress proxy, service mesh và giới hạn file descriptors có thể thay đổi hành vi.

Để giảm rủi ro, nên giữ một bộ test hợp đồng HTTP ổn định qua các lần nâng cấp, kết hợp smoke test kết nối thật và dashboard theo dõi latency/error/retry/pool.

### 6.3. Ràng buộc sở hữu và khả năng quan sát

Một thư viện có thể có API dễ đọc nhưng khó vận hành nếu không ai biết cấu hình pool, thời gian chờ hoặc nơi phát sinh lỗi. Cần làm rõ:

- **Chủ sở hữu:** ai nâng dependency, xử lý CVE, kiểm tra compatibility và hướng dẫn rollback?
- **Sơ đồ phụ thuộc:** ứng dụng → HTTP API → transport → proxy/gateway → upstream; mỗi lớp có thông số timeout/retry gì?
- **Observability:** metrics cho số request, latency, error theo status và exception, retry count, pool utilization/queue time; tracing theo downstream; log đã che credential.
- **Runbook:** khi `504` tăng hoặc pool bị nghẽn, xem dashboard/log nào trước, truy vấn trace theo ID nào và ai liên hệ upstream?
- **Môi trường kiểm thử:** chứng chỉ test, proxy test, server stub và tình huống mất kết nối phải được duy trì như một phần hệ thống.

Chi phí bảo trì thấp thường đến từ **sự nhất quán và năng lực đội ngũ**, không chỉ thư viện ít dòng code nhất.

## 7. Chi phí chuyển đổi và cách giới hạn tác động

Giả sử nhóm bắt đầu bằng JDK `HttpClient` rồi sau này đưa ứng dụng vào Spring và muốn dùng `RestClient`. Nếu toàn bộ controller/service đều nhận `HttpResponse<String>`, nhiều tầng sẽ bị ảnh hưởng. Nếu đã có một `OrderApi` và `OrderHttpAdapter`, thay đổi chủ yếu nằm trong adapter và cấu hình.

Ví dụ giao diện theo nghiệp vụ:

```java
public interface OrderApi {
    OrderResult fetchById(long orderId);
}

public sealed interface OrderResult
        permits OrderFound, OrderMissing, OrderUpstreamFailure {}

public record OrderFound(String json) implements OrderResult {}
public record OrderMissing() implements OrderResult {}
public record OrderUpstreamFailure(
        String reason, boolean retryable) implements OrderResult {}
```

Đây là mô hình minh họa dùng `record` và `sealed interface` của Java hiện đại. Trong hệ thống thực tế, `OrderFound` nên mang DTO `Order` đã validate, còn `reason` nên là mã lỗi có cấu trúc và **không chứa token hay dữ liệu nhạy cảm**.

Một chiến lược chuyển đổi an toàn:

1. Xác định hợp đồng `OrderApi` và những status/error mà nghiệp vụ thật sự dùng.
2. Lập kiểm thử hợp đồng áp dụng cho cả implementation cũ và mới: URI, auth, body, status, timeout, retry.
3. Dùng cùng tập stub response và tình huống mạng để so sánh, trong đó đặc biệt thử `404`, `429` và timeout sau POST.
4. Chạy thử implementation mới với điều kiện triển khai tương tự: proxy, TLS, HTTP version, limits, connection pool và observability.
5. Chuyển từng downstream hoặc theo cờ cấu hình có kế hoạch rollback; quan sát error rate, p95/p99 latency, pool và retry sau chuyển đổi.

Nếu chuyển **đồng bộ → reactive**, chi phí thường lớn hơn thay transport đơn thuần: caller có thể cần đổi chữ ký phương thức, luồng xử lý lỗi, transaction boundary, logging context và cách test. Không nên chọn WebClient chỉ để “làm mới” một chuỗi xử lý đồng bộ nếu lợi ích chưa đủ rõ.

## 8. Ma trận ra quyết định dựa trên công việc thực tế

Không có “thư viện tốt nhất” độc lập với kiến trúc. Hãy liệt kê yêu cầu bắt buộc rồi đánh giá chi phí của các phương án còn lại.

### 8.1. Những tiêu chí nên ghi vào phiếu quyết định

| Nhóm tiêu chí | Câu hỏi phải trả lời | Bằng chứng mong muốn |
| --- | --- | --- |
| **Ràng buộc kiến trúc** | Ứng dụng Java thuần, Spring MVC hay reactive? Có cần streaming? | Kiểu call chain thực tế, mô hình threading, use case |
| **Dependency** | Đã có Spring/transport gì? Việc thêm thư viện ảnh hưởng build, CVE, license ra sao? | Resolved dependency graph, BOM, SCA/SBOM |
| **Cấu hình** | Có proxy, mTLS, certificate rotation, custom DNS, redirect, pool giới hạn? | Proof of concept cấu hình đúng trong môi trường đích |
| **HTTP behavior** | Encoding, multipart, large payload, compression, HTTP/2, streaming, redirects? | Test HTTP message và trường hợp đặc biệt |
| **Timeout/resilience** | Deadline, request timeout, retry và idempotency có kiểm soát được không? | Test slow headers/body, 429, 503 và lỗi sau side effect |
| **Kiểm thử** | Có thể stub chính xác ở unit test và test với kết nối thật không? | Bộ test chạy được trên CI với môi trường kiểm soát |
| **Vận hành** | Có số liệu latency, pool, error, retry và trace theo downstream không? | Dashboard/traces và cảnh báo có thể kiểm chứng |
| **Bảo trì** | Đội ngũ hiểu, cập nhật, xử lý sự cố và chuyển đổi được không? | Owner, tài liệu vận hành, nhịp cập nhật, kế hoạch fallback |

Nên đánh dấu **điều kiện loại trực tiếp** trước: chẳng hạn tổ chức bắt buộc mTLS qua proxy đặc biệt hoặc dịch vụ cần streaming hàng giờ. Một lựa chọn không đáp ứng yêu cầu bắt buộc không thể được cứu bằng điểm đẹp ở tiêu chí “ít dependency”.

### 8.2. Chấm điểm có trọng số, nhưng không giả độ chính xác

Nếu có nhiều lựa chọn đều đáp ứng điều kiện bắt buộc:

```text
Tổng điểm của lựa chọn
  = Σ (trọng số của tiêu chí × điểm có bằng chứng của lựa chọn)
```

Có thể dùng thang 1–5, trong đó **5 = phù hợp/chi phí thấp**, **1 = không phù hợp/chi phí cao**, hoặc cách khác được nhóm thống nhất từ trước. Trọng số là quyết định của **dự án**, không phải thuộc tính cố định của thư viện. Ghi nguồn cho từng điểm, ví dụ “đã xác nhận proxy trong staging”, “test fault injection pass”, “đội ngũ đang vận hành Reactor ở ba dịch vụ”. Không đưa ra kết quả “WebClient nhanh hơn RestClient 30%” nếu chưa benchmark trên workload của chính hệ thống.

### 8.3. Ba bối cảnh mẫu

**Bối cảnh A — Job Java thuần, gọi API đơn giản**

Job chạy mỗi 10 phút, gọi hai endpoint, dữ liệu JSON nhỏ; không có Spring và lưu lượng thấp.

- **Lựa chọn khởi đầu:** JDK `HttpClient`, thêm JSON mapper nếu cần.
- **Lý do:** ít dependency HTTP ngoài JDK, mô hình đơn giản; mức lợi ích từ framework bổ sung có thể thấp.
- **Chi phí vẫn phải tính:** timeout, auth, error mapping, test mock server, nâng JDK và trace/log.

**Bối cảnh B — Ứng dụng Spring MVC, nhiều downstream API**

Ứng dụng đã dùng Spring Web và Micrometer; các controller/service chủ yếu đồng bộ, cần policy HTTP client nhất quán.

- **Lựa chọn khởi đầu:** Spring `RestClient` với cấu hình tập trung và request factory được chọn tường minh.
- **Lý do:** phù hợp call chain đồng bộ và tận dụng cấu hình, converter, test/observability sẵn có.
- **Chi phí vẫn phải tính:** tương thích Spring version, timeout của transport, pool, mapping 4xx/5xx, auth và contract tests.

**Bối cảnh C — API gateway reactive, nhiều I/O đồng thời**

Dịch vụ đang dùng Reactor, có streaming và cần cancellation xuyên pipeline.

- **Lựa chọn khởi đầu:** Spring `WebClient` với connector và pool được cấu hình tường minh.
- **Lý do:** tương thích mô hình non-blocking đang dùng; `Mono`/`Flux` đi xuyên các tầng.
- **Chi phí vẫn phải tính:** operator semantics, quản lý context, backpressure, retry trong reactive flow, test subscription/cancellation và vận hành event loop.

Các ví dụ này là **gợi ý có điều kiện**, không thay thế đo đạc. Một Spring MVC có thể dùng `WebClient` hợp lý cho một use case bất đồng bộ riêng; một hệ thống không dùng Spring cũng có thể chọn HTTP transport ngoài JDK nếu các yêu cầu thực tế chứng minh lợi ích.

## 9. Bài tập thực hành: đánh giá trước khi chọn

Bạn có một dịch vụ tích hợp tên `InventorySync`, chạy trên JDK 21 và Spring Boot. Dịch vụ cần đọc hàng tồn kho từ ba nhà cung cấp:

- **Nhà cung cấp A:** GET JSON, 50 request/giây, lỗi `429` khi vượt quota.
- **Nhà cung cấp B:** HTTPS qua forward proxy công ty, đôi khi chậm gửi response.
- **Nhà cung cấp C:** POST cập nhật trạng thái, có `Idempotency-Key` nhưng thỉnh thoảng kết nối bị cắt sau khi server xử lý.

Nhóm đang cân nhắc: (1) dùng JDK `HttpClient` trực tiếp trong mỗi service, (2) dùng `RestClient` với một client cấu hình cho mỗi downstream, (3) dùng `WebClient` trên mọi call site.

**Yêu cầu thực hiện:**

1. Liệt kê dependency **đã có** trong dự án và dependency **thực sự phải thêm** cho từng phương án; không suy ra chỉ từ tên Spring Boot.
2. Vẽ cấu hình client theo từng downstream: base URL, auth, proxy, connect timeout, request/response timeout, deadline, retry policy và số kết nối.
3. Viết bộ tình huống test tối thiểu cho A (`429` + `Retry-After`), B (proxy/TLS + response chậm) và C (POST đã xử lý nhưng caller mất response).
4. Nêu ai chịu trách nhiệm cập nhật JDK, Spring, Reactor/Netty hoặc HTTP transport, kiểm tra CVE và sở hữu dashboard.
5. Chọn một phương án, mô tả hai lý do dựa trên bằng chứng và một rủi ro lớn nhất cần kiểm chứng trước production.

**Gợi ý đánh giá:** Nếu ứng dụng thực sự là Spring MVC với các call site đồng bộ, `RestClient` thường là điểm khởi đầu đáng thử vì có thể tái sử dụng ecosystem. Tuy nhiên, cấu hình proxy cho B, idempotency của C và khả năng theo dõi `429` của A phải được kiểm chứng qua transport thực tế. Việc dùng `WebClient` không tự sửa được thiết kế retry sai cho C.

## 10. Checklist bàn giao lựa chọn thư viện

Trước khi chốt thư viện hoặc hoàn thành một HTTP client adapter, tự trả lời:

- [ ] Đã xác định **mô hình xử lý** thực tế: đồng bộ, `CompletableFuture` hay Reactor.
- [ ] Đã kiểm tra dependency trực tiếp/bắc cầu, BOM, Java/framework compatibility, license và lịch vá bảo mật.
- [ ] Đã xác định HTTP transport/factory/connector thực sự đang chạy.
- [ ] Đã cấu hình URL/URI, auth, TLS, proxy, redirect và giới hạn body phù hợp hợp đồng.
- [ ] Đã phân biệt connect timeout, read/response timeout và deadline tổng; có test chậm headers/body.
- [ ] Đã quyết định rõ retry/backoff/jitter/idempotency và không để nhiều tầng thử lại ngoài kiểm soát.
- [ ] Đã có test unit của nghiệp vụ, test HTTP contract, test transport thật và ít nhất một số lỗi mạng có kiểm soát.
- [ ] Đã có logging an toàn, tracing/metrics đủ điều tra lỗi, pool/connection observability nếu transport hỗ trợ.
- [ ] Đã có owner, chính sách nâng version, bộ regression test và kế hoạch thay transport khi cần.
- [ ] Đã ghi quyết định bằng tiêu chí có thể kiểm chứng và giới hạn của lựa chọn hiện tại.

**Kết luận:** Chi phí của JDK `HttpClient`, Spring `RestClient` và Spring `WebClient` nằm ở những vị trí khác nhau. JDK thường giảm dependency HTTP ban đầu; RestClient có thể giảm công tích hợp trong ứng dụng Spring đồng bộ; WebClient phù hợp khi hệ thống cần và đã làm chủ mô hình reactive. Lựa chọn tốt là lựa chọn khiến **cấu hình, kiểm thử, vận hành và nâng cấp** dễ kiểm soát nhất trong bối cảnh cụ thể, với hành vi HTTP được xác minh bằng test thay vì suy đoán từ tên thư viện.
