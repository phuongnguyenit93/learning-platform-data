# Kiểm tra tính năng và thay đổi API trước khi nâng phiên bản

Một HTTP client đang hoạt động ổn định vẫn có thể gặp lỗi khi nâng phiên bản thư viện: mã nguồn không còn biên dịch, phương thức cũ bị xóa, exception thay đổi, timeout mặc định khác trước hoặc bản cập nhật kéo theo một HTTP transport không tương thích. Với hệ thống tích hợp dịch vụ, các lỗi này nguy hiểm vì nhiều vấn đề chỉ lộ ra lúc gặp mạng chậm, gateway trả `429`, server đóng kết nối hoặc token hết hạn.

Bài thuộc chương **Lựa chọn thư viện** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi là **thiết kế HTTP client tin cậy**: URI, header, phương thức và response; xác thực, timeout, retry, kết nối; xử lý lỗi, quan sát và kiểm thử tình huống mạng bất thường. Các ví dụ dùng bối cảnh **JDK `HttpClient`, Spring `RestClient`/`WebClient`** và SDK gọi dịch vụ ngoài. Mục tiêu là xây dựng một quy trình nâng cấp có bằng chứng: biết chính xác phiên bản nào sẽ thay đổi, thay đổi nào ảnh hưởng đến ứng dụng, và phải kiểm thử điều gì trước khi triển khai.

## 1. “Nâng phiên bản” thực sự thay đổi những gì?

Nâng thư viện không chỉ là sửa một số trong `pom.xml` hoặc `build.gradle`. Có ít nhất bốn lớp tương thích phải đánh giá:

| Lớp | Câu hỏi kiểm tra | Dấu hiệu lỗi điển hình |
| --- | --- | --- |
| **API nguồn (source compatibility)** | Mã Java/Kotlin hiện tại có còn biên dịch với API mới? | Method bị xóa/đổi tên, thay đổi kiểu tham số, kiểu trả về, builder |
| **Tương thích nhị phân (binary compatibility)** | Các class đã biên dịch và thư viện phụ thuộc có liên kết đúng lúc chạy? | `NoSuchMethodError`, `NoClassDefFoundError`, `LinkageError` |
| **Hành vi (behavioral compatibility)** | Cùng một request, client có tạo URI, header, body và xử lý response như trước? | Encode URI khác, exception cho `4xx/5xx` khác, retry/redirect bất ngờ |
| **Vận hành (runtime/operational compatibility)** | Thư viện còn tương thích JDK, framework, transport, TLS, pool và môi trường triển khai? | Kết nối thất bại, lỗi TLS, tăng latency, cạn pool, bộ nhớ tăng |

Các số **major/minor/patch** chỉ là chỉ báo ban đầu. Với thư viện thực hiện Semantic Versioning, major thường dành cho thay đổi phá vỡ tương thích, minor thêm tính năng tương thích ngược và patch sửa lỗi. Tuy nhiên, mỗi dự án có chính sách riêng; đổi minor vẫn có thể thay đổi default, dependency bắc cầu hoặc hành vi lỗi. **Không được kết luận “an toàn” chỉ từ số phiên bản.**

Ba loại cập nhật cũng cần tách bạch:

- **Nâng thư viện trực tiếp:** ví dụ thay phiên bản thư viện HTTP transport hoặc SDK mà ứng dụng khai báo.
- **Nâng hệ sinh thái qua BOM/framework:** nâng Spring Boot hoặc dependency management có thể đồng thời đổi phiên bản Spring Framework, Reactor, Netty, Jackson và các phụ thuộc liên quan.
- **Nâng runtime:** đổi JDK, nền tảng TLS hoặc môi trường container có thể ảnh hưởng đến `java.net.http.HttpClient` ngay cả khi mã ứng dụng không đổi.

Một lần nâng cấp có thể thuộc nhiều loại. Cần ghi lại phiên bản **thực tế được phân giải** ở build và runtime, không chỉ phiên bản mong muốn trong file cấu hình.

## 2. Lập danh mục thư viện và đường đi của request

Trước khi đọc changelog, xác định *thành phần nào đang thực sự thực hiện HTTP request*:

```mermaid
flowchart LR
    A["Service/Adapter<br/>nghiệp vụ"] --> B["SDK đối tác (nếu có)"]
    A -. "Có thể gọi trực tiếp" .-> C["RestClient / WebClient / JDK HttpClient"]
    B --> C
    C --> D["HTTP transport<br/>TLS, pool, proxy, timeout"]
    D --> E["Gateway hoặc API bên ngoài"]
```

Ví dụ, dự án gọi `RestClient` nhưng bộ quản lý request nền dưới có thể là JDK HTTP API hoặc Apache HttpClient, tùy cấu hình và thư viện hiện diện. `WebClient` cũng có thể dùng transport do cấu hình connector quyết định. Một SDK có thể đóng gói HTTP engine riêng; khi nâng SDK, phiên bản engine này có thể thay đổi theo mà ứng dụng không khai báo trực tiếp.

Trước khi nâng, ghi vào một bảng ngắn:

| Cần thu thập | Nội dung |
| --- | --- |
| Thư viện đang dùng và phiên bản thực | HTTP/REST client, SDK, HTTP transport, codec JSON, reactive runtime, HTTP observability |
| Cách quản lý phiên bản | BOM, dependency management, version catalog, lockfile, phụ thuộc trực tiếp/bắc cầu |
| Runtime tối thiểu | JDK, Spring Boot/Framework, nền tảng triển khai, môi trường TLS/proxy |
| Cách gửi request | Đồng bộ/bất đồng bộ, streaming, upload/download, HTTP/1.1 hoặc HTTP/2 |
| Chính sách đang hoạt động | Kết nối/pool, timeout, retry, redirect, auth, compression, DNS, proxy |
| Hợp đồng phải giữ | Status được chấp nhận, cấu trúc body, exception, giới hạn latency, số lần gửi request |

Có thể dùng các lệnh sau **trong dự án tương ứng** để điều tra dependency; đây là lệnh minh họa, không giả định một công cụ build cụ thể đang được sử dụng:

```bash
# Maven: cây dependency đã phân giải
mvn dependency:tree

# Maven: POM sau khi áp dụng inheritance và dependency management
mvn help:effective-pom

# Gradle: đồ thị runtime và lý do chọn một phiên bản
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency reactor-netty --configuration runtimeClasspath
```

Với Gradle, tên configuration có thể khác tùy plugin hoặc module; chọn đúng classpath thực sự đóng gói ứng dụng. Với hệ thống nhiều module, kiểm tra module chạy thật. Việc khai báo `A:1.2` không chứng minh runtime dùng `A:1.2` nếu BOM, quy tắc resolve hoặc dependency khác đã điều chỉnh phiên bản.

**Đầu ra tối thiểu:** một bản chụp dependency tree của phiên bản hiện tại và một bản tương ứng của phiên bản dự kiến. So sánh cả thành phần bắc cầu, nhất là HTTP engine, JSON codec, TLS/security, Micrometer/OpenTelemetry và thư viện reactive.

## 3. Đọc tài liệu thay đổi theo thứ tự ưu tiên

Nguồn đáng tin cậy nhất là tài liệu của chính dự án hoặc nhà cung cấp, cho **đúng phiên bản hiện tại và phiên bản đích**. Khi nâng qua nhiều phiên bản, đọc toàn bộ các mốc trung gian cần thiết.

1. **Release notes và migration/upgrade guide:** tìm mục breaking changes, changed defaults, removed APIs, yêu cầu JDK/framework và cách thay thế.
2. **Tài liệu API/Javadoc chính thức:** đối chiếu method, overload, exception, generic type, nullability và trạng thái deprecated.
3. **Dependency/BOM compatibility matrix:** kiểm tra các bản Spring, Reactor Netty, Jackson, JDK và plugin build nào được hỗ trợ chung.
4. **Security advisories và issue tracker của nhà cung cấp:** tìm lỗi liên quan TLS, proxy, HTTP parsing, redirect, header và các bản sửa quan trọng.
5. **Source diff và kiểm tra binary API (nếu cần):** dùng `japicmp`, `Revapi` hoặc công cụ tương đương để so sánh API Java; luôn đối chiếu thay đổi thực tế với đường gọi của ứng dụng.

Không phải mọi API `@Deprecated` đều bị xóa ngay ở phiên bản kế tiếp; thông báo deprecated là tín hiệu lập kế hoạch, còn thời điểm xóa phải xem tài liệu phiên bản. Ngược lại, dù method còn tồn tại, ý nghĩa của tham số hoặc default cũng có thể đổi. Việc tìm changelog chỉ theo từ khóa “breaking” dễ bỏ sót **thay đổi hành vi không được phân loại là breaking**.

### Phiếu rà soát cho từng thay đổi

| Thông tin | Câu cần trả lời |
| --- | --- |
| Thay đổi được ghi ở đâu? | Release note/Javadoc/PR hoặc tài liệu migration nào, thuộc phiên bản nào? |
| Ứng dụng có dùng đường gọi này? | File hoặc adapter nào gọi API, có dependency bắc cầu liên quan không? |
| Tác động ra sao? | Source, binary, request wire format, error mapping, hiệu năng hay bảo mật? |
| Hành động cần thực hiện? | Đổi code, đổi cấu hình, mở rộng test, cập nhật tài liệu vận hành? |
| Cách chứng minh đã tương thích? | Compile, regression test, packet/request assertion, metric, thử nghiệm môi trường tương tự production? |

Phiếu này giúp tránh hai cực đoan: sửa toàn bộ mã theo tên API mới khi chưa cần, hoặc bỏ qua thay đổi quan trọng vì build vẫn xanh.

## 4. Những thay đổi API và tính năng cần đối chiếu ở HTTP client

### 4.1. API mã nguồn và đường gọi thực tế

Với JDK `HttpClient`, kiểm tra cách tạo `HttpClient.Builder`, `HttpRequest.Builder`, `BodyPublisher`/`BodyHandler`, `send`/`sendAsync`, xử lý `HttpResponse`, timeout, proxy, redirect và version negotiation. Nếu đồng thời đổi JDK, phải đọc tài liệu JDK đích thay vì mặc định mọi hành vi giao thức được giữ nguyên.

Với Spring `RestClient`, rà soát builder, URI template, request headers/body, `retrieve()`, `onStatus(...)`, chuyển đổi DTO, interceptors và `ClientHttpRequestFactory`. Với `WebClient`, rà soát `WebClient.Builder`, `retrieve()`/`exchangeToMono(...)`, `bodyToMono(...)`, codec, filters, reactive cancellation, timeout và connector. API đồng bộ và API reactive khác nhau về kiểu trả về cũng như thời điểm lỗi được phát ra; không nên chuyển một cách cơ học giữa hai loại client.

Với SDK, kiểm tra thêm tên thao tác nghiệp vụ, kiểu request/response, kiểu pagination, callback, phương thức tạo client, cách cấp credential và **mô hình exception của chính SDK**. Lỗi của SDK có thể không xuất hiện như HTTP status thuần.

Ví dụ dưới đây biểu diễn một thay đổi **giả định** của SDK, không phải API thật của một nhà cung cấp:

```java
// Phiên bản cũ (minh họa):
PaymentResponse result = sdk.createPayment(request);

// Phiên bản mới (minh họa):
PaymentResponse result = sdk.payments().create(request, options);
```

Những câu hỏi phải làm rõ: `options` có trường bắt buộc nào? Method mới dùng connection pool khác? Có thay exception, đơn vị timeout, idempotency key hoặc cách retry không? Biên dịch thành công sau khi đổi tên method chỉ mới giải quyết lớp source compatibility.

### 4.2. Hành vi “trên dây” (HTTP wire behavior)

Hai phiên bản cùng gọi `GET /orders/123` nhưng request thực gửi đi có thể khác:

| Thành phần HTTP | Cần so sánh trước/sau |
| --- | --- |
| **URI và query** | Encode khoảng trắng, dấu `+`, Unicode, ký tự `/`, chuỗi query có giá trị lặp và URI template |
| **Method và body** | Body rỗng so với không có body, `Content-Length`/chunked encoding, điều kiện tự gửi body |
| **Headers** | `Accept`, `Content-Type`, `Authorization`, `User-Agent`, compression, truyền trace context |
| **Redirect** | Có tự theo `3xx` không, tối đa bao nhiêu lần, khi đổi origin có giữ header nhạy cảm không |
| **HTTP version** | Thương lượng HTTP/1.1/HTTP/2, multiplexing, connection reuse và fallback |
| **Serialization** | Tên field JSON, ngày/giờ, null, enum, số thập phân, byte encoding, giới hạn kích thước response |
| **Status và error body** | Xử lý `204`, `304`, `4xx`, `5xx`, body trống/sai định dạng, charset |

Ví dụ lỗi encode query có thể khó thấy: một mã tra cứu chứa `A+B/C` cần được encode đúng theo vị trí **query parameter**. Nếu thư viện hoặc cách ghép URI thay đổi, phía server có thể nhận một giá trị khác. Không tạo URI bằng nối chuỗi tùy tiện; hãy dùng API encode URI của thư viện và **assert URI thực tế** trong kiểm thử.

### 4.3. Timeout, retry và quản lý kết nối

Đây là nhóm dễ gây sự cố khi library update kéo theo HTTP engine khác:

- **Connect timeout** giới hạn thời gian thiết lập kết nối; **request/response timeout** và **deadline nghiệp vụ** có phạm vi khác nhau tùy thư viện. Xác định đúng đơn vị `ms`/`s` và điều gì xảy ra khi timeout hết.
- **Read/response timeout** không nhất thiết có cùng semantics giữa buffered response và streaming; cần kiểm thử body đến chậm và body bị ngắt giữa chừng.
- **Connection pool** có thể thay đổi số kết nối, số request chờ lấy kết nối, thời gian idle, keep-alive, eviction và cách shutdown. Kiểm tra client có còn được tái sử dụng theo vòng đời service hay không.
- **Retry** có thể được thêm vào SDK, HTTP engine, gateway hoặc application wrapper. Phải đếm **tổng số lần request thực gửi**, không chỉ số lần gọi phương thức Java. Tránh retry chồng tầng.
- **Idempotency** quyết định retry có chấp nhận được hay không. `GET` thường thích hợp để thử lại khi lỗi tạm thời; `POST` tạo đơn/thanh toán phải tuân thủ hợp đồng idempotency của nhà cung cấp. Không suy ra “timeout nghĩa là server chưa xử lý”.
- **TLS, proxy, DNS và redirect** có thể thay đổi cách chọn endpoint hoặc xác thực chứng chỉ. Dùng kiểm thử trong môi trường có cấu hình mạng giống thực tế để phát hiện thay đổi.

Nếu thay thư viện nhưng để nguyên con số timeout, hành vi có thể vẫn đổi do ý nghĩa cấu hình khác nhau. Lập bảng mapping từ **cấu hình cũ → cấu hình mới → tác dụng thực đo**.

### 4.4. Xử lý lỗi, quan sát và bảo mật

Phân biệt ít nhất hai nhóm lỗi:

1. **Có HTTP response:** `400`, `401`, `404`, `409`, `429`, `500`, `503`; client có status, header và có thể có body. Cần kiểm tra default của `retrieve()` hoặc SDK sẽ phát exception gì.
2. **Không có HTTP response hợp lệ:** lỗi DNS, connect refused, TLS handshake, timeout, kết nối reset khi đang tải body. Các trường hợp này thường phát exception I/O hoặc reactive error, không có HTTP status để đọc.

Một phiên bản mới có thể chuyển một số lỗi sang class exception khác. Nếu code đang `catch` đúng một class cụ thể, việc đổi class có thể dẫn đến retry sai, trả `500` thay vì `503` hoặc bỏ lọt metric. Hãy kiểm thử **ngữ nghĩa xử lý lỗi ở tầng adapter**, đồng thời chỉ dựa vào exception cụ thể của thư viện tại điểm biên tích hợp.

Kiểm tra tiếp:

- **Authentication:** Bearer token, API key, chữ ký request, token refresh, mTLS; đặc biệt các tình huống `401`/`403`, redirect và proxy.
- **Telemetry:** tên/nhãn metric, trace propagation, correlation ID, log của request/response, số lần retry. Đổi instrumentation có thể làm dashboard/alert mất chuỗi dữ liệu.
- **An toàn dữ liệu:** tránh lộ `Authorization`, cookie, query có thông tin nhạy cảm và body người dùng trong log khi bật debug hoặc wiretap.
- **Lỗi bảo mật đã biết:** kiểm tra advisory và bản sửa của phiên bản đích, nhưng cũng xác nhận cấu hình TLS, truststore và chứng chỉ máy chủ còn phù hợp.

## 5. Quy trình nâng phiên bản có kiểm soát

```mermaid
flowchart TD
    A["Chốt baseline hiện tại<br/>dependency + test + metrics"] --> B["Chọn phiên bản đích<br/>release notes + compatibility"]
    B --> C["Phân loại API/default/dependency<br/>và lập bảng tác động"]
    C --> D["Đổi phiên bản trong nhánh riêng<br/>chỉnh mã và cấu hình"]
    D --> E{"Build và test hợp đồng<br/>có đạt?"}
    E -- "Không" --> F["Xác định nguyên nhân<br/>sửa hoặc đổi phiên bản đích"]
    F --> C
    E -- "Có" --> G["Kiểm thử mạng bất thường<br/>và quan sát môi trường thử"]
    G --> H{"Tiêu chí chấp nhận<br/>đạt?"}
    H -- "Không" --> F
    H -- "Có" --> I["Canary/triển khai có theo dõi<br/>và kế hoạch rollback"]
```

### Bước 1 — Chốt baseline

Ghi phiên bản đã phân giải, phiên bản JDK/framework, các cấu hình thực chạy, hành vi hợp đồng HTTP và trạng thái kiểm thử. Thu thập tỷ lệ lỗi, latency các phân vị (ví dụ p95/p99), số kết nối hoạt động/chờ, số retry và số timeout nếu hệ thống đã có telemetry.

Một baseline hữu ích không chỉ có ảnh chụp test xanh mà còn có **đường đi request quan trọng**: gọi API thanh toán, tra cứu trạng thái, upload tệp, nhận response lớn hoặc xử lý streaming.

### Bước 2 — Xác định phạm vi thay đổi

Chọn phiên bản cụ thể theo chính sách tương thích và hỗ trợ của nhà cung cấp. Tạo bảng đối chiếu release notes và dependency graph. Với mỗi thay đổi, gắn mức rủi ro theo **mức sử dụng trong ứng dụng**: API không được gọi có thể ít ảnh hưởng, nhưng một thay đổi timeout mặc định của tất cả request cần ưu tiên cao.

### Bước 3 — Nâng ở nhánh riêng, compile và kiểm tra liên kết

Cập nhật phiên bản bằng cơ chế quản lý dependency hiện có, tránh ghi đè BOM bằng nhiều phiên bản rời rạc thiếu tương thích. Sửa các API bị thay thế theo migration guide. Chạy compiler, test, packaging và khởi động ứng dụng với runtime dự kiến để phát hiện lỗi liên kết.

```bash
# Maven: ví dụ pipeline sau khi cập nhật pom.xml
mvn clean verify

# Gradle: ví dụ pipeline sau khi cập nhật dependencies
./gradlew clean build
```

Đây là **ví dụ lệnh cần chạy trong quy trình kiểm chứng của dự án**, không phải một lời khẳng định build của hệ thống cụ thể sẽ dùng Maven và Gradle cùng lúc. Build thành công mới chứng minh phần lớn tính tương thích mã nguồn và liên kết trong phạm vi được thực thi; nó chưa chứng minh việc xử lý HTTP giữ nguyên.

### Bước 4 — Chạy lại bộ kiểm thử hợp đồng HTTP

Kiểm thử đối với stub server có khả năng kiểm soát chính xác status, header, body, latency và lỗi kết nối. Một test contract nên khẳng định **request thực gửi** và **kết quả adapter trả về**, không chỉ assert một service method được gọi.

| Nhóm test | Tình huống cần giữ ổn định |
| --- | --- |
| **Request chuẩn** | `GET`/`POST`, URI có tham số đặc biệt, header, JSON, charset, body rỗng |
| **Response chuẩn** | `200`, `201`, `204`; JSON hợp lệ, JSON thiếu field, body lớn, stream |
| **Client error** | `400`, `401`, `403`, `404`, `409`; không retry lỗi không tạm thời |
| **Quá tải/tạm lỗi** | `429` với `Retry-After`, `500`, `502`, `503`, `504`; backoff và budget |
| **Sự cố mạng** | DNS lỗi, connect refused, TLS lỗi, connect chậm, response chậm, reset giữa body |
| **Kiểm soát tài nguyên** | Nhiều request đồng thời, kết nối tái sử dụng, pool saturation, hủy reactive request |
| **Bảo mật/observability** | Không lộ token trong log, trace/correlation ID được truyền, metric và exception mapping đúng |

Để tránh test phụ thuộc mạng bên ngoài, ưu tiên HTTP stub chạy tại loopback trong test. Ví dụ JUnit 5 dưới đây kiểm chứng **một đặc tính cụ thể của JDK `HttpClient`**: response HTTP `503` vẫn là một response quan sát được, và một lần gọi không tự tạo nhiều HTTP request do chính mã test. Chạy lại test khi thay JDK hoặc cấu hình HTTP layer.

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class HttpClientContractTest {
    @Test
    void observes503WithoutImplicitApplicationRetry() throws Exception {
        AtomicInteger requestCount = new AtomicInteger();
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/status", exchange -> {
            requestCount.incrementAndGet();
            byte[] body = "{\"error\":\"unavailable\"}"
                .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                .set("Content-Type", "application/json");
            exchange.sendResponseHeaders(503, body.length);
            try (var stream = exchange.getResponseBody()) {
                stream.write(body);
            }
        });

        server.start();
        try {
            URI endpoint = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort()
                    + "/status");
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(503, response.statusCode());
            assertEquals(1, requestCount.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Trong dự án thực, cần có JUnit 5 và module JDK `jdk.httpserver` nếu môi trường build/runtime yêu cầu khai báo module. Đoạn test này chỉ minh họa **baseline với `HttpClient` thuần**; nếu ứng dụng có retry ở SDK/adapter, hãy đặt stub ở phía sau toàn bộ lớp đó để đếm tổng request thực phát sinh. Với Spring `RestClient`/`WebClient`, xây dựng test cùng ý tưởng nhưng đưa **client/adapter thật** vào test thay vì chỉ kiểm tra client trong một ví dụ tách rời.

### Bước 5 — Kiểm thử timeout, retry và tính không trùng lặp

Ví dụ hệ thống tạo thanh toán bằng `POST /payments` và request timeout sau khi server xử lý. Nếu library mới tự retry khi mất response trong khi application cũng retry, có nguy cơ tạo thanh toán trùng. Bài test cần dựng tình huống server nhận yêu cầu, ghi nhận giao dịch rồi chủ động làm rớt kết nối trước khi trả response.

Tiêu chí đúng phụ thuộc hợp đồng đối tác:

- Nếu API hỗ trợ **idempotency key**, cùng một ý định thanh toán phải dùng cùng key qua mọi lần thử; kiểm tra server trả kết quả nhất quán và không tạo bản ghi thứ hai.
- Nếu API không hỗ trợ idempotency, adapter có thể cần dùng trạng thái **chưa xác định** và gọi API tra cứu/đối soát thay vì retry `POST` tự động.
- Đo số request đến stub/gateway, số lần gọi ứng dụng, tổng thời gian, backoff và hành vi khi hết deadline; đặt giới hạn hữu hạn.

**Mỗi tầng retry có thể nhân số lần thử của tầng kia.** Nếu SDK thực hiện tối đa ba lần HTTP request cho một lời gọi SDK, và application gọi lại SDK tối đa ba lần, tổng số request có thể lên tới **chín**. Không diễn đạt “ba lần retry” khi chưa rõ số này bao gồm lần thử đầu tiên hay chỉ các lần thử thêm.

### Bước 6 — Kiểm thử tích hợp trong môi trường tương tự production

Stub rất tốt để xác nhận contract nhưng không mô phỏng đầy đủ gateway, mTLS, CA nội bộ, DNS, proxy, HTTP/2 hay load balancer. Chạy thêm một vòng tích hợp với môi trường được phép của đối tác hoặc môi trường staging. Theo dõi latency, tỷ lệ lỗi, retry, `429`, pool và heap/thread; so sánh cùng baseline khi tải tương đương.

Khi triển khai, dùng quy trình canary hoặc tăng lưu lượng từng bước nếu hạ tầng hỗ trợ. Chuẩn bị bản build trước đó, điều kiện rollback cụ thể và phương án dữ liệu nếu có thay đổi format hoặc side effect. Giám sát **lỗi nghiệp vụ** (ví dụ tạo thanh toán trùng), không chỉ HTTP `5xx`.

## 6. Ví dụ ra quyết định: nâng SDK của đối tác giao vận

**Tình huống giả định:** `ShippingService` đang gọi `PartnerSdk 2.x` qua một adapter. Nhà cung cấp công bố `PartnerSdk 3.x` có API truy vấn tracking mới và nâng cấp HTTP engine đi kèm. Chưa có bằng chứng nó thực sự làm thay đổi timeout hay retry: đó là điều cần kiểm tra.

| Phát hiện sau khi nghiên cứu | Hành động trước khi chấp nhận |
| --- | --- |
| Constructor client cũ deprecated/removed | Đối chiếu migration guide, chuyển sang builder/factory mới, compile lại |
| SDK dùng HTTP engine phiên bản mới | So sánh dependency tree, thử cấu hình proxy, TLS, pool và timeout |
| Đổi kiểu trả về của `getTracking` | Cập nhật adapter, xác nhận mapping trạng thái “chưa có dữ liệu” và `404` |
| Tài liệu nói retry policy có thể cấu hình | Kiểm tra default của bản cũ/mới, xác định nơi duy nhất quản lý retry |
| Thay cách gắn token hoặc telemetry | Kiểm thử `401`/token refresh, trace propagation và redaction |
| Build xanh nhưng test `429` phát ra quá nhiều request | Chặn nâng cấp, điều chỉnh retry budget và kiểm chứng lại bằng stub |

Ví dụ một bản ghi quyết định kỹ thuật:

```text
Phạm vi: PartnerSdk 2.x -> 3.x (ví dụ giả định)
Chủ sở hữu: ShippingPartnerAdapter
Đầu vào:
  - Release notes/migration guide của 3.x
  - Dependency tree trước và sau
  - Danh sách endpoint thực gọi
Tiêu chí chấp nhận:
  - Compile, test, đóng gói và khởi động thành công
  - URI, auth, response/error mapping đúng theo hợp đồng
  - Retry/timeout không vượt ngân sách nghiệp vụ
  - Tỷ lệ lỗi và latency không vượt ngưỡng đã thống nhất
  - Không phát sinh giao dịch trùng hay rò rỉ credential
Đường lui: trở về build phiên bản cũ và cấu hình tương ứng
Quyết định: Chưa duyệt cho đến khi có đủ bằng chứng
```

Các giá trị `2.x`, `3.x` trong ví dụ **không đại diện cho phiên bản thật** của SDK cụ thể. Trong công việc thực, bảng phải điền bằng dữ liệu từ release notes và kết quả đo đã xác minh.

## 7. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách tránh |
| --- | --- | --- |
| Chỉ chạy compiler rồi kết luận tương thích | Default, error mapping và network failure có thể đổi | Kiểm thử contract và tình huống lỗi |
| Chỉ đọc changelog của thư viện chính | Thay đổi nằm trong HTTP engine/codec bắc cầu | Diff cả dependency tree và BOM |
| Tin rằng đổi patch/minor luôn vô hại | Có thể có sửa lỗi làm đổi hành vi hoặc cấu hình mặc định | Đọc release notes của từng phiên bản liên quan |
| Tăng timeout toàn cục để test hết đỏ | Che giấu chậm mạng, tăng thời gian chờ và cạn tài nguyên | Tách connect/request/deadline; đo đúng nguyên nhân |
| Thêm retry tại nhiều tầng | Số request tăng, có thể nhân bản side effect | Xác định một chính sách retry xuyên suốt |
| So sánh response body nhưng không assert request | URI/header/auth có thể gửi sai và stub vẫn trả `200` | Kiểm tra method, path, query, header và payload |
| Rollback chỉ đổi lại một dependency trực tiếp | BOM, lockfile và dependency bắc cầu có thể chưa trở về như cũ | Rollback nguyên build artifact và cấu hình đã kiểm thử |

## 8. Checklist trước khi phê duyệt nâng phiên bản

### Tương thích và phạm vi

- [ ] Đã ghi rõ phiên bản hiện tại/đích và runtime JDK/framework.
- [ ] Đã so sánh cây dependency thực tế và các thư viện bắc cầu quan trọng.
- [ ] Đã đọc migration guide, release notes, API docs và advisory liên quan.
- [ ] Đã lập danh sách API ứng dụng đang sử dụng, phần deprecated/removed và phần đổi default.
- [ ] Đã xác minh các điều kiện hỗ trợ của framework, transport và thư viện JSON/telemetry.

### Hành vi request/response

- [ ] Đã kiểm chứng URI encoding, query, header, body, serialization và status handling.
- [ ] Đã kiểm chứng auth, proxy, redirect, TLS và bảo vệ dữ liệu nhạy cảm.
- [ ] Đã so sánh timeout, retry, idempotency và connection pool bằng cấu hình **thực có hiệu lực**.
- [ ] Đã kiểm thử các response `2xx`, `4xx`, `5xx` cùng lỗi DNS/TLS/timeout/reset.
- [ ] Đã xác minh mapping exception và việc thu thập metric/log/trace.

### Triển khai

- [ ] Build, test contract, kiểm thử tích hợp và theo dõi hiệu năng đạt tiêu chí đã định.
- [ ] Có bằng chứng số lượng HTTP request thực gửi trong các tình huống retry.
- [ ] Có kế hoạch canary/rollout và rollback theo bản build, cấu hình đi kèm.
- [ ] Có người chịu trách nhiệm quyết định nâng cấp, giám sát và xử lý sự cố.

## 9. Câu hỏi tự kiểm tra

1. **Tại sao `mvn clean verify` hoặc `gradlew build` thành công vẫn chưa đủ để chấp nhận nâng phiên bản HTTP client?** Vì việc tạo request, default runtime, lỗi mạng, timeout và retry có thể thay đổi dù mã vẫn biên dịch và test thông thường vẫn qua.
2. **Tại sao phải so sánh dependency tree nếu chỉ nâng một SDK?** Vì SDK có thể kéo theo HTTP engine, codec hoặc telemetry khác, làm thay đổi hành vi gián tiếp.
3. **Một method còn tồn tại trong API mới thì có chắc hành vi tương thích không?** Không; default, kiểu exception, cách encode hay chính sách retry vẫn có thể khác.
4. **Khi client timeout sau `POST`, có được retry vô điều kiện không?** Không; server có thể đã xử lý request. Cần hợp đồng idempotency hoặc cơ chế truy vấn/đối soát.
5. **Khi SDK dùng retry và gateway cũng retry, nên kiểm thử chỉ số nào?** Tổng số request đến downstream, tổng thời gian, backoff, side effect và các metric lỗi thực tế.

**Ghi nhớ:** Nâng phiên bản HTTP client là một thay đổi **hợp đồng giao tiếp và hành vi vận hành**, không đơn thuần là sửa dependency. Một quyết định nâng cấp tin cậy luôn dựa trên ba loại bằng chứng: **tài liệu thay đổi chính thức**, **so sánh dependency/cấu hình thực tế** và **kiểm thử request–response dưới cả điều kiện bình thường lẫn mạng bất thường**.
