# Chọn client theo Spring MVC, WebFlux hoặc ứng dụng Java độc lập

## 1. Vì sao kiến trúc ứng dụng quyết định cách chọn HTTP client?

Trong một ứng dụng tích hợp dịch vụ, **HTTP client** là thành phần chủ động tạo yêu cầu, gửi đến API bên ngoài, nhận phản hồi và chuyển dữ liệu hoặc lỗi về cho nghiệp vụ. Có nhiều thư viện cùng làm được việc đó, nhưng chúng khác nhau về mô hình thực thi, cách xử lý dữ liệu, phụ thuộc framework và cách quản lý tài nguyên.

Bài học thuộc chương **Lựa chọn thư viện** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, với mục tiêu thiết kế HTTP client đáng tin cậy: từ URI, header, phương thức, phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử lỗi mạng. Trong bối cảnh ấy, câu hỏi đầu tiên không phải “thư viện nào nhanh nhất?” mà là **“ứng dụng đang chạy theo mô hình nào, và lời gọi HTTP cần hòa vào mô hình ấy ra sao?”**

Ba trường hợp thường gặp:

1. **Spring MVC:** ứng dụng xử lý request theo kiểu servlet, các phương thức nghiệp vụ chủ yếu đồng bộ → thường chọn **Spring `RestClient`** cho lời gọi HTTP đồng bộ.
2. **Spring WebFlux:** ứng dụng xây dựng luồng xử lý reactive, muốn duy trì I/O không chặn trên đường gọi → thường chọn **Spring `WebClient`** và trả về `Mono`/`Flux`.
3. **Java độc lập:** ứng dụng Java không sử dụng Spring hoặc muốn giảm phụ thuộc → thường bắt đầu với **JDK `java.net.http.HttpClient`** (có cả API đồng bộ và bất đồng bộ).

Các lựa chọn này là **mặc định hợp lý**, không phải ranh giới bắt buộc: Spring MVC cũng có thể dùng `WebClient`, và ứng dụng Java độc lập có thể sử dụng những thư viện HTTP khác khi có nhu cầu riêng.

**Kết quả học tập:** sau bài này, bạn có thể phân biệt blocking, asynchronous và reactive; giải thích vì sao `RestClient`, `WebClient` hoặc JDK `HttpClient` phù hợp với từng kiến trúc; đọc được ví dụ Java cơ bản; nhận diện những sai lầm khiến một ứng dụng reactive bị chặn hoặc một ứng dụng servlet tiêu hao nhiều thread; và lập tiêu chí lựa chọn có tính đến reliability.

## 2. Phân biệt các mô hình thực thi trước khi chọn thư viện

### 2.1. Đồng bộ, bất đồng bộ và không chặn không đồng nghĩa với nhau

Giả sử một dịch vụ phải gọi API Tồn kho, API đối tác mất 500 ms mới trả kết quả.

**Lời gọi đồng bộ (synchronous):** mã gọi đợi kết quả trước khi chạy tiếp. Với API `send()` của JDK `HttpClient` hoặc `RestClient.retrieve().body(...)`, thread gọi thường bị chặn trong thời gian chờ I/O.

**Lời gọi bất đồng bộ (asynchronous):** mã gọi nhận một đối tượng biểu diễn kết quả tương lai, ví dụ `CompletableFuture` hoặc `Mono`, rồi đăng ký cách xử lý khi kết quả sẵn sàng. Điều này **không tự chứng minh** quá trình I/O bên dưới là không chặn; phải xem cơ chế vận hành của client.

**I/O không chặn (non-blocking):** thread không phải ngồi chờ socket hoàn tất mỗi tác vụ; runtime có thể phục vụ các tác vụ khác trong lúc mạng đang truyền dữ liệu. `WebClient` với connector reactive thích hợp là cách phổ biến trong Spring WebFlux.

**Reactive:** chương trình mô tả một dòng dữ liệu/sự kiện và cách biến đổi nó, có thể hỗ trợ hủy, xử lý lỗi, phối hợp bất đồng bộ và kiểm soát nhu cầu nhận dữ liệu (*backpressure*) qua Reactive Streams. Trong Spring, `Mono<T>` biểu diễn tối đa một phần tử và `Flux<T>` biểu diễn 0 đến nhiều phần tử.

| Đặc điểm | Lời gọi blocking | API bất đồng bộ | Luồng reactive |
| --- | --- | --- | --- |
| Kiểu kết quả thường thấy | `T` hoặc ngoại lệ | `CompletableFuture<T>` | `Mono<T>` / `Flux<T>` |
| Cách mã gọi tiếp tục | Sau khi request hoàn tất | Qua callback / completion stage | Qua operator / subscription |
| Thread đang gọi | Thường phải chờ I/O | Có thể quay về làm việc khác | Không nên chặn thread event loop |
| Công cụ minh họa | `RestClient`, JDK `send()` | JDK `sendAsync()` | Spring `WebClient` |
| Điều kiện để tận dụng lợi ích | Có đủ thread và quản trị thời gian chờ | Biết kết hợp, xử lý lỗi, hủy tác vụ | Cả chuỗi xử lý tránh blocking và quản lý tài nguyên đúng cách |

**Chú ý:** API reactive không tự biến toàn bộ hệ thống thành không chặn. Ví dụ gọi JDBC blocking bên trong `map(...)` của một pipeline `WebClient` vẫn có thể giữ thread trong lúc chờ cơ sở dữ liệu. Ngược lại, với tải vừa phải, code blocking đơn giản và có timeout thích hợp hoàn toàn có thể đáp ứng yêu cầu.

### 2.2. Tác động của mô hình Spring MVC và WebFlux

- **Spring MVC** thường chạy trên servlet container; một request đồng bộ được xử lý bởi một thread đến khi controller trả kết quả. Nó hỗ trợ những cơ chế bất đồng bộ như `Callable`, `DeferredResult` hoặc `CompletableFuture`, nhưng một controller đồng bộ thông thường vẫn chờ lời gọi HTTP blocking.
- **Spring WebFlux** thường dùng mô hình event loop với runtime mạng hỗ trợ I/O không chặn. Blocking lâu trên thread event loop làm các request khác chậm theo. Controller hoặc handler reactive thường trả `Mono`/`Flux` để framework điều phối thời điểm phát dữ liệu.
- **Ứng dụng Java độc lập** không bị ràng buộc bởi Spring: tiến trình CLI, worker, ứng dụng desktop hoặc dịch vụ nền có thể chọn đồng bộ hay bất đồng bộ theo số lượng tác vụ và cách phối hợp kết quả.

Các mô hình trên cho thấy **lựa chọn client là lựa chọn cách tích hợp với luồng thực thi của hệ thống**, không chỉ là thay tên lớp import.

## 3. Cây quyết định nhanh

```mermaid
flowchart TD
    A["Ứng dụng cần gọi HTTP API"] --> B{"Ứng dụng đang dùng Spring?"}
    B -->|Không| J["JDK HttpClient"]
    B -->|Có| C{"Luồng xử lý hiện tại là reactive / WebFlux?"}
    C -->|Có| W["WebClient + Mono / Flux"]
    C -->|Không, chủ yếu Spring MVC| D{"Có chủ đích phối hợp I/O bất đồng bộ?"}
    D -->|Không| R["RestClient"]
    D -->|Có| H["Cân nhắc WebClient + API async của MVC"]
    J --> P["Thiết lập timeout, lỗi, retry, kết nối, quan sát"]
    W --> P
    R --> P
    H --> P
```

Khi chưa có yêu cầu đặc biệt, hãy chọn **`RestClient` cho code Spring đồng bộ, `WebClient` cho pipeline Spring reactive và JDK `HttpClient` cho Java độc lập**. Sau đó kiểm tra các điều kiện có thể thay đổi quyết định: phiên bản framework, yêu cầu streaming, số lời gọi đồng thời, cách giám sát đang sử dụng, kỹ năng đội ngũ và hệ thống bên ngoài có chịu được số kết nối đó không.

## 4. Spring MVC: ưu tiên `RestClient` khi lời gọi nghiệp vụ đồng bộ

### 4.1. Tại sao phù hợp?

Trong một ứng dụng Spring MVC truyền thống, controller thường gọi service, service gọi API bên ngoài rồi trả DTO cho controller. `RestClient` cung cấp API fluent cho request đồng bộ: định nghĩa URI, header, body, nhận response và chuyển JSON thành Java object qua cơ chế converter của Spring.

`RestClient` được giới thiệu trong **Spring Framework 6.1**. Với Spring Boot có hỗ trợ tự cấu hình `RestClient.Builder` (ví dụ dòng Boot 3.2+), có thể inject builder và khai báo client ở lớp adapter. Nếu ứng dụng đang ở phiên bản Spring cũ hơn, cần kiểm tra khả năng nâng cấp hoặc sử dụng công cụ đồng bộ đã có thay vì giả định `RestClient` luôn sẵn.

Ví dụ một adapter gọi dịch vụ Tồn kho trong ứng dụng Spring Boot tương thích:

```java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class InventoryClient {
    private final RestClient restClient;

    public InventoryClient(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public Stock findStock(String sku) {
        return restClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

Trong ví dụ này, `findStock` trả về `Stock` sau khi HTTP request hoàn tất. `RestClient` dùng `retrieve()` thường mặc định đưa các response 4xx/5xx thành ngoại lệ; ứng dụng cần ánh xạ riêng thành lỗi nghiệp vụ ở ranh giới tích hợp. Code trên tập trung vào **cách chọn thư viện**; cấu hình xác thực, timeout và cách xử lý lỗi thực tế vẫn phải bổ sung.

**Khi nên chọn:** ứng dụng Spring MVC dùng controller và service đồng bộ; số request ra ngoài được kiểm soát; đội ngũ muốn code dễ đọc, dễ debug và tích hợp tốt với message converters, interceptors, logging hoặc observability của Spring.

**Điểm cần lưu ý:** nếu 200 request đến cùng lúc và mỗi request chờ API đối tác khá lâu, nhiều servlet thread có thể bị chiếm trong lúc chờ. Việc mở rộng thread vô hạn không khắc phục được giới hạn kết nối hoặc tốc độ của API đích. Cần timeouts, giới hạn đồng thời và đo đạc thực tế.

### 4.2. Spring MVC có bắt buộc dùng `RestClient`?

Không. Spring MVC có thể sử dụng `WebClient`, nhất là khi cần chạy **nhiều lời gọi HTTP song song** và gom kết quả bất đồng bộ. Khi đó, đầu ra của controller cũng nên dùng cơ chế async mà Spring MVC hỗ trợ, tránh viết `webClient.get()...block()` trong mọi request chỉ để có cú pháp reactive.

`RestTemplate` vẫn tồn tại trong nhiều dự án Spring. Nếu hệ thống hiện có đang dùng ổn định, không cần thay đồng loạt chỉ vì xây tính năng mới; có thể chọn `RestClient` cho code đồng bộ mới sau khi đánh giá tính tương thích, chính sách cấu hình và chi phí migration.

Một khả năng khác là dùng **virtual threads** trên phiên bản Java/Spring hỗ trợ để giảm chi phí thread cho nhiều thao tác blocking. Điều đó không làm API đích nhanh hơn, không thay thế timeout hoặc giới hạn kết nối, và không biến `RestClient` thành một client reactive.

## 5. Spring WebFlux: ưu tiên `WebClient` và giữ pipeline reactive

### 5.1. Vì sao `WebClient` hợp với WebFlux?

Spring `WebClient` là HTTP client hướng reactive, cung cấp API cấu hình request và phản hồi thông qua `Mono`/`Flux`. Với connector không chặn như Reactor Netty, ứng dụng có thể chờ nhiều request I/O mà không cần dành một thread riêng để chặn cho mỗi kết nối.

Ví dụ WebFlux controller gọi Tồn kho rồi trả lại dữ liệu cho người dùng:

```java
import java.time.Duration;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/stocks")
public class StockController {
    private final WebClient inventoryApi;

    public StockController(WebClient.Builder builder) {
        this.inventoryApi = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    @GetMapping("/{sku}")
    public Mono<Stock> find(@PathVariable String sku) {
        return inventoryApi.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class)
                .timeout(Duration.ofSeconds(3));
    }

    public record Stock(String sku, int available) {}
}
```

Controller **trả `Mono<Stock>`**, để WebFlux đăng ký và điều phối lời gọi trong vòng đời xử lý HTTP. Operator `timeout` ở đây giới hạn thời gian chờ kết quả reactive của thao tác này; cấu hình timeout kết nối, response timeout của HTTP connector và ngân sách toàn chuỗi cần được xem xét riêng.

Khi API trả một luồng sự kiện hoặc dữ liệu lớn, `WebClient` có thể nhận và xử lý `Flux<T>` thay vì gom toàn bộ vào bộ nhớ. Nếu cần stream liên tục, vẫn phải kiểm soát tốc độ tiêu thụ, kích thước bộ đệm và hủy subscription khi phía gọi ngắt kết nối.

### 5.2. Tránh biến pipeline reactive thành blocking

Các lỗi thường gặp:

- **Gọi `block()` trên event loop:** thread bị giữ trong lúc chờ; trong một số ngữ cảnh Reactor non-blocking, hành vi này có thể bị từ chối bằng ngoại lệ.
- **Gọi `subscribe()` thủ công trong controller rồi trả kết quả ngay:** tác vụ bị tách khỏi vòng đời response; lỗi và hủy thao tác khó truyền về caller. Thông thường nên **trả `Mono`/`Flux`** để framework subscribe.
- **Dùng thư viện blocking bên trong `map(...)`:** ví dụ JDBC blocking, gọi file hệ thống hay HTTP client đồng bộ ngay trên event loop. Nếu bắt buộc tích hợp mã blocking, cần cô lập trên scheduler thích hợp như `Schedulers.boundedElastic()` và quản lý giới hạn tài nguyên; đó là biện pháp tương thích, không thay cho kiến trúc I/O phù hợp.
- **Giả định `WebClient` tự retry:** mặc định không có chính sách retry nghiệp vụ an toàn cho mọi request. Nếu dùng `retryWhen(...)`, phải xác định chính xác điều kiện retry, giới hạn số lần và tính idempotent.

**Khi nên chọn:** ứng dụng Spring WebFlux thực sự duy trì pipeline reactive; cần phối hợp nhiều lời gọi I/O không chặn hoặc streaming; có hệ thống quan sát, quản lý kết nối và hiểu biết về Reactor.

**Khi cần cân nhắc thêm:** nếu phần lớn xử lý vẫn dùng thư viện blocking, dùng `WebClient` không tự mang lại lợi ích thông lượng kỳ vọng. Hãy kiểm tra toàn bộ đường xử lý trước khi đổi kiến trúc chỉ vì thấy API reactive.

## 6. Java độc lập: bắt đầu với JDK `HttpClient`

### 6.1. Vì sao JDK `HttpClient` là lựa chọn mặc định tốt?

Từ **Java 11**, gói `java.net.http` cung cấp `HttpClient`, `HttpRequest`, `HttpResponse` và các kiểu liên quan mà không yêu cầu Spring. Client hỗ trợ giao tiếp HTTP/1.1 hoặc HTTP/2 tùy khả năng kết nối và cấu hình, cả `send()` đồng bộ lẫn `sendAsync()` trả `CompletableFuture`.

Điều này phù hợp với chương trình command-line, batch job, service nền và ứng dụng Java muốn giữ dependency gọn. Tuy nhiên, JDK `HttpClient` cung cấp phần lõi HTTP: việc chuyển JSON thành DTO, kiểm tra schema, ánh xạ lỗi nghiệp vụ, retry và telemetry thường do ứng dụng hoặc các thư viện hỗ trợ đảm nhiệm.

Ví dụ Java 11+ gửi request **bất đồng bộ** và xử lý status một cách tường minh:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class InventoryGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public CompletableFuture<String> fetchExampleStock() {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        return client.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() == 200) {
                        return response.body(); // JSON thô, chưa kiểm tra schema
                    }
                    throw new IllegalStateException(
                            "Inventory API trả HTTP " + response.statusCode());
                });
    }
}
```

Điểm khác Spring `RestClient`: **JDK `HttpClient` trả về cả response có status 4xx/5xx** và để ứng dụng tự quyết định. Với `sendAsync()`, lỗi I/O thường dẫn đến `CompletableFuture` hoàn tất với ngoại lệ; cần thiết kế cách xử lý bằng `handle(...)`, `exceptionally(...)` hoặc tương đương. Code mẫu trên là ví dụ chọn API; production phải có chính sách bảo mật, giới hạn tài nguyên và phân loại lỗi chi tiết hơn.

JDK client nên được **tạo một lần và tái sử dụng** khi có thể, thay vì tạo lại cho mỗi request. Nếu dùng `send()`, thread gọi bị chặn đến khi có response hoặc ngoại lệ; nếu dùng `sendAsync()`, việc không chặn thread gọi **không đồng nghĩa** ứng dụng có mô hình Reactive Streams hay backpressure.

### 6.2. Trường hợp nào cần xem xét thư viện khác?

Nếu ứng dụng Java độc lập đã có framework networking chuyên biệt, yêu cầu HTTP rất đặc thù hoặc cần tích hợp sâu với một hệ thống telemetry, có thể cân nhắc client bên thứ ba. Tuy nhiên, phải so sánh dựa trên yêu cầu cụ thể (streaming, proxy, TLS, authentication, connection management, bảo trì, giấy phép), thay vì mặc định đưa thêm một dependency vào ứng dụng chỉ để gửi GET/POST.

## 7. Bảng so sánh phục vụ quyết định kiến trúc

| Tiêu chí | Spring `RestClient` | Spring `WebClient` | JDK `HttpClient` |
| --- | --- | --- | --- |
| Môi trường tự nhiên | Spring, đặc biệt Spring MVC đồng bộ | Spring WebFlux/reactive; cũng dùng được ở MVC | Java 11+, không cần Spring |
| Kiểu lập trình chính | Fluent, blocking | Fluent, reactive | `send()` blocking hoặc `sendAsync()` |
| Kết quả thường trả | DTO / `ResponseEntity` / ngoại lệ | `Mono<T>` / `Flux<T>` | `HttpResponse<T>` / `CompletableFuture<HttpResponse<T>>` |
| JSON ↔ Java | Spring message converters | Spring codecs | Tự tích hợp thư viện JSON |
| Xử lý status mặc định phổ biến | `retrieve()` báo lỗi 4xx/5xx | `retrieve()` phát tín hiệu lỗi 4xx/5xx | Nhận status để tự kiểm tra |
| Tích hợp cấu hình Spring | Tốt | Tốt | Cần tự nối vào cấu hình nếu sử dụng trong Spring |
| I/O nhiều request đồng thời | Thường dùng nhiều thread chờ; phụ thuộc runtime/virtual threads | Phù hợp phối hợp bất đồng bộ không chặn khi dùng connector tương ứng | Có `CompletableFuture`, do người viết tự phối hợp |
| Streaming | Có khả năng đọc dạng stream tùy API/converter | Mạnh ở xử lý luồng `Flux` | Có BodyHandler/BodySubscriber phù hợp streaming |
| Retry, timeout, pool | Cần cấu hình request factory và policy phù hợp | Cần cấu hình connector và reactive policy | Cần cấu hình client/request và policy |
| Độ phức tạp tổ chức code | Thấp khi codebase đồng bộ | Hợp lý nếu codebase đã reactive; cao nếu đội chưa quen | Thấp ở HTTP cơ bản; tăng khi tự xây integration layer |

Không nên so sánh thông lượng bằng những con số cố định: kết quả phụ thuộc server đích, latency, TLS, số kết nối, kích thước body, máy chủ ứng dụng, giới hạn thread và đặc biệt cách viết code. **Đo tải thực tế** trước khi thay đổi thư viện vì lý do hiệu năng.

## 8. Bốn tình huống và cách ra quyết định

### Tình huống A: REST API đồng bộ trong Spring MVC

Một API `GET /orders/{id}` nhận request từ trình duyệt, gọi API Khách hàng một lần rồi trả JSON. Dữ liệu vừa phải, có timeout, không cần streaming.

**Chọn `RestClient`** là hướng đi đơn giản: một lớp `CustomerApiClient` chuyên trách, return DTO, ánh xạ 404 và lỗi kết nối vào ngoại lệ nghiệp vụ. Nếu tải tăng, đánh giá số servlet thread đang chờ và các giới hạn của hệ thống trước khi đổi sang kiến trúc khác.

### Tình huống B: Tổng hợp ba API từ một controller Spring WebFlux

API Dashboard cần lấy Tồn kho, Giá và Khuyến mãi. Ba lời gọi độc lập có thể bắt đầu gần như đồng thời.

**Chọn `WebClient`** và phối hợp các `Mono` bằng `Mono.zip(...)`, gắn timeout và quy tắc fallback theo từng API. Trả pipeline cho WebFlux. Phải xác định cách hủy các lời gọi còn lại nếu một API thất bại; không nên xử lý mất dữ liệu bằng cách trả kết quả trống cho mọi lỗi.

### Tình huống C: Batch Java độc lập đồng bộ hóa danh mục

Job chạy theo lịch, gọi API đối tác theo các trang, chuyển JSON thành bản ghi rồi ghi vào kho dữ liệu.

**Chọn JDK `HttpClient`** nếu không cần Spring. Có thể bắt đầu với `send()` cho vòng lặp tuần tự; khi cần tải nhiều trang đồng thời mới chuyển sang `sendAsync()` với giới hạn concurrency. Dù bất đồng bộ, vẫn cần kiểm soát tốc độ gọi để tránh 429 và giới hạn kết nối của đối tác.

### Tình huống D: Spring MVC phải gọi hàng chục API độc lập mỗi request

`RestClient` gọi tuần tự có thể khiến độ trễ tổng xấp xỉ tổng thời gian chờ. Có thể **cân nhắc `WebClient` và controller async của Spring MVC**, hoặc một mô hình đồng thời khác phù hợp, để chạy các lời gọi độc lập cùng lúc. Tuy nhiên, không nên khởi tạo hàng chục nghìn request không giới hạn: giới hạn fan-out, số kết nối, timeout toàn chuỗi, circuit breaker và áp lực lên hệ thống đích vẫn là trách nhiệm của kiến trúc.

## 9. Những yêu cầu độ tin cậy không biến mất khi đổi thư viện

Lựa chọn API chỉ giải quyết cách gửi, nhận và phối hợp request. Để xây dựng HTTP client tin cậy, **cả ba hướng** đều cần những quyết định dưới đây.

### 9.1. URI, header, dữ liệu và hợp đồng API

Dùng URI builder hoặc cơ chế template parameter thay cho ghép chuỗi thô từ đầu vào không tin cậy; đặt `Accept` và `Content-Type` đúng ngữ nghĩa; tách DTO tích hợp khỏi DTO nghiệp vụ khi cần. Kiểm tra body cả khi status thành công: `200` kèm JSON thiếu trường bắt buộc vẫn có thể là lỗi hợp đồng.

### 9.2. Xác thực và bảo vệ dữ liệu

Dùng HTTPS và kiểm tra TLS; chỉ gửi token đúng API đích; tránh ghi `Authorization`, API key và dữ liệu nhạy cảm vào log. Nếu host/path được điều khiển từ bên ngoài, cần hạn chế các đích có thể gọi để tránh SSRF. Tại lớp client, cơ chế gắn token phù hợp có thể là interceptor của `RestClient`, filter của `WebClient` hoặc request builder của JDK.

### 9.3. Timeout theo ngân sách thời gian

Tách các ý niệm: **timeout kết nối**, **thời gian nhận response**, **timeout đọc stream** nếu có và **deadline tổng thể của nghiệp vụ**. Không giả định một lệnh `timeout(...)` bao trùm mọi giai đoạn với mọi connector. Ví dụ nghiệp vụ có deadline 2 giây thì không thể cho phép ba lần retry, mỗi lần chờ 5 giây, rồi mới kết luận.

### 9.4. Retry, idempotency và tình trạng kết quả chưa biết

Không retry mọi lỗi. `429`, `502`, `503` hoặc một số lỗi kết nối có thể tạm thời nhưng cần xét contract, khả năng server đã xử lý request và giới hạn số lần thử. Dùng exponential backoff với jitter và tôn trọng `Retry-After` nếu có. `GET` thường là lựa chọn retry phù hợp hơn `POST` tạo thanh toán, nhưng vẫn phải xét thực tế API.

**Timeout của request ghi dữ liệu không chứng minh server chưa ghi.** Nếu gửi `POST /payments` bị timeout, client nên dựa vào idempotency key được server hỗ trợ hoặc API tra cứu trạng thái giao dịch trước khi gửi lại, bất kể thư viện HTTP là gì.

### 9.5. Kết nối, tài nguyên và giới hạn tải

Tái sử dụng client và cấu hình pool/connector đúng nhu cầu. Giới hạn số request đồng thời; đọc, tiêu thụ hoặc giải phóng body theo API thư viện để tránh giữ kết nối vô ích. Với streaming, cân nhắc cancellation, backpressure và giới hạn bộ nhớ. Không tăng concurrency chỉ vì client cho phép phát sinh nhiều lời gọi.

### 9.6. Quan sát và kiểm thử lỗi mạng

Ghi metric request, latency, status, timeout, retry count; truyền trace/correlation ID khi phù hợp; chuẩn hóa route trong metric để tránh nhãn quá nhiều giá trị; không log token. Kiểm thử bằng fake HTTP server có thể tạo `404`, `429`, `503`, trả JSON sai schema, trì hoãn phản hồi, cắt kết nối, hoặc giữ stream mở. Với `WebClient`, ngoài kết quả còn kiểm tra pipeline hoàn tất/lỗi/hủy như mong đợi.

## 10. Các sai lầm khi lựa chọn và sử dụng client

| Nhận định thiếu chính xác | Điều nên kiểm tra |
| --- | --- |
| “Ứng dụng Spring nào cũng nên dùng WebClient.” | Phần lớn nghiệp vụ đang blocking hay reactive? API đồng bộ bằng `RestClient` thường đơn giản hơn trong MVC. |
| “WebClient + `block()` sẽ làm Spring MVC thành non-blocking.” | `block()` vẫn đợi kết quả; cần controller async và luồng xử lý phù hợp nếu muốn nhận lợi ích bất đồng bộ. |
| “Dùng RestClient trong WebFlux không có vấn đề gì.” | Một lời gọi blocking trên event loop có thể làm chậm những request khác. |
| “`sendAsync()` nghĩa là có backpressure như Reactor.” | `CompletableFuture` không tự cung cấp cơ chế xử lý một luồng Reactive Streams. |
| “Thư viện tự retry mọi lỗi mạng.” | Phải kiểm tra policy cụ thể; retry sai thao tác có thể tạo bản ghi hoặc thanh toán trùng. |
| “HTTP 2xx nghĩa là dữ liệu đúng.” | Cần validate cấu trúc và ý nghĩa response. |
| “Có timeout là đủ an toàn.” | Còn có khả năng server đã thực hiện thao tác, deadline toàn chuỗi và xử lý trạng thái chưa chắc chắn. |
| “Đổi client sẽ tự tăng throughput.” | Thông lượng chịu tác động của kiến trúc thread, kết nối, server đích và kiểu tải thực tế. |

## 11. Checklist quyết định trước khi triển khai

Trước khi chốt một thư viện, trả lời lần lượt:

1. **Kiến trúc hiện tại:** ứng dụng chạy Spring MVC, Spring WebFlux hay Java độc lập? Phiên bản Java/Spring có hỗ trợ client muốn chọn không?
2. **Đường xử lý:** kết quả HTTP được sử dụng đồng bộ hay giữ ở dạng async/reactive? Có bước blocking không thể thay thế nào không?
3. **Đặc điểm request:** bao nhiêu API phải gọi đồng thời, response lớn đến đâu, có streaming, có cần cancel hoặc deadline chung không?
4. **Hợp đồng lỗi:** server biểu thị “không tồn tại”, “quá hạn mức”, “chưa xác thực”, “tạm lỗi” ra sao? Thao tác nào an toàn để retry?
5. **Vận hành:** ai cấu hình timeout, pool, token, certificate, redirect, metric, tracing và test server? Client có thể được tạo và tái sử dụng ở phạm vi phù hợp không?
6. **Chi phí duy trì:** đội ngũ có quen với `Mono`/`Flux` không? Việc thêm framework hoặc chuyển sang reactive có giải quyết yêu cầu đo được không?

Nếu ứng dụng đã sử dụng Spring MVC đồng bộ, câu trả lời thường dẫn tới `RestClient`. Nếu đang dùng WebFlux end-to-end và cần I/O không chặn, `WebClient` thường phù hợp. Với ứng dụng Java độc lập, JDK `HttpClient` là điểm khởi đầu gọn gàng. Các ngoại lệ nên được **ghi rõ lý do và xác minh bằng kiểm thử/đo tải**, vì “phổ biến” hay “hiện đại” không thay thế được yêu cầu thực tế.

## 12. Tổng kết

**Chọn HTTP client theo mô hình thực thi của ứng dụng và cách kết quả được tiêu thụ.** Spring MVC đồng bộ phù hợp với `RestClient`; WebFlux reactive phù hợp với `WebClient`; Java độc lập có thể bắt đầu với JDK `HttpClient`. Spring MVC vẫn có thể sử dụng `WebClient` khi chủ động thiết kế lời gọi bất đồng bộ, còn JDK `HttpClient` cũng hỗ trợ `CompletableFuture`.

Không thư viện nào tự xử lý trọn vẹn mọi rủi ro tích hợp: timeout, xác thực, phân loại lỗi, retry an toàn, giới hạn kết nối, observability và kiểm thử mạng bất thường luôn cần được thiết kế riêng. Khi lựa chọn dựa trên runtime, hợp đồng API và đặc điểm tải, ứng dụng sẽ có mã dễ bảo trì hơn và hành vi khi mạng gặp sự cố cũng dễ dự đoán hơn.
