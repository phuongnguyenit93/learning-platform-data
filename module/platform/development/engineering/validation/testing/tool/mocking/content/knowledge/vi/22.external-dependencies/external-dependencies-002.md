# Phân biệt mock Java client với máy chủ HTTP giả lập

Trong unit test Java, nhu cầu phổ biến là cô lập một hệ thống bên ngoài: ứng dụng gọi API lấy giá sản phẩm, kiểm tra tồn kho, xử lý thanh toán hoặc gửi thông báo. Có ít nhất hai cách khác nhau để “giả lập API”:

1. **Mock Java client bằng Mockito**: thay chính đối tượng Java mà service gọi, chẳng hạn interface `CatalogClient`, bằng một test double. Test không tạo HTTP request thật.
2. **Dùng máy chủ HTTP giả lập (*mock HTTP server*)**: giữ Java client/HTTP adapter thật, nhưng chuyển địa chỉ đích sang một server thử nghiệm (thường chạy trên `127.0.0.1`). Lúc này mã thật vẫn gửi request và nhận response qua giao thức HTTP.

Hai phương pháp không phải hai cách viết tương đương. Chúng kiểm chứng **hai ranh giới khác nhau**. Mock Java client giúp test nghiệp vụ nhanh và cô lập; HTTP mock server giúp kiểm tra chi tiết tích hợp như phương thức HTTP, đường dẫn, header, mã trạng thái, body và cách adapter chuyển lỗi HTTP thành lỗi Java.

Bài thuộc chương **Phụ thuộc bên ngoài** của module thực hành test double và Mockito. Ta sẽ viết một `QuoteService` thật, một adapter dùng `java.net.http.HttpClient`, hai kiểu test bằng **JUnit Jupiter (JUnit 5)**, sau đó xác định khi nào cần WireMock, MockWebServer hoặc integration test với dịch vụ thật. Trọng tâm là mock vừa đủ để test không dễ vỡ khi refactor nhưng vẫn có bằng chứng phù hợp ở ranh giới mạng.

## 1. Đặt đúng câu hỏi trước khi chọn test double

Một service có thể gọi một cổng Java; cổng này mới triển khai HTTP:

~~~mermaid
flowchart LR
    T["JUnit test"] --> S["QuoteService<br/>logic nghiệp vụ"]
    S --> C["CatalogClient<br/>interface Java"]
    C --> A["JdkCatalogClient<br/>HTTP adapter"]
    A --> H["JDK HttpClient"]
    H --> R["Catalog API bên ngoài"]
~~~

Có hai điểm cô lập tự nhiên:

~~~mermaid
flowchart TB
    subgraph U["Test nghiệp vụ"]
        UT["JUnit + Mockito"] --> US["QuoteService thật"]
        US --> UM["CatalogClient mock"]
        UM -. "Không tạo request HTTP" .-> UN["API bên ngoài"]
    end
    subgraph I["Test adapter HTTP"]
        IT["JUnit"] --> IA["JdkCatalogClient thật"]
        IA --> IH["HttpClient thật"]
        IH --> IM["HTTP server giả lập<br/>127.0.0.1:port"]
    end
~~~

**Đề bài test nghiệp vụ:** “Khi đơn gồm 3 sản phẩm giá 1.250 xu, tổng tiền là 3.750 xu; nếu số lượng sai thì không tra giá.” Không cần dựng HTTP để chứng minh công thức và nhánh validation.

**Đề bài test adapter:** “Có gửi `GET /v1/prices/SKU-7` và header `Accept: text/plain` không? Response `404` được ánh xạ thành `CatalogNotFoundException` hay không?” Nếu mock luôn `CatalogClient`, những câu hỏi này chưa được kiểm chứng vì adapter HTTP thật không chạy.

| Tiêu chí | Mock Java client (Mockito) | HTTP mock server |
| --- | --- | --- |
| Đối tượng thật được chạy | Service/SUT; client bị thay bằng mock. | Adapter HTTP và HTTP client thật; remote server bị thay. |
| Tạo request HTTP | Không. | Có, đến server thử nghiệm. |
| Có kiểm tra URI, method, header và body qua mạng? | Không, trừ khi test đang chỉ quan sát object Java mà SUT tạo. | Có, nếu server ghi nhận và test assert chúng. |
| Điều khiển phản hồi | `when(...).thenReturn(...)`, `thenThrow(...)`. | Đặt HTTP status, header, body, delay, kết nối theo khả năng server. |
| Chi phí | Thấp, không cần socket/context. | Cao hơn: mở cổng loopback, chạy client/server, dọn tài nguyên. |
| Lỗi dễ phát hiện | Sai công thức, nhánh nghiệp vụ, gọi sai cộng tác viên. | Sai HTTP method/path/header, parse body, status mapping, encoding. |
| Không chứng minh được | Đường đi HTTP thật. | Dịch vụ production thật đang hoạt động hoặc hợp đồng phía remote sẽ không thay đổi. |

Có thể cần **cả hai kiểu test** ở những lớp khác nhau. Điều không nên làm là khởi động HTTP server chỉ để kiểm tra một phép cộng đơn giản, hoặc chỉ mock Java client rồi khẳng định đã test việc tích hợp HTTP.

## 2. Ba thuật ngữ dễ bị gọi chung là “mock”

### 2.1. Mock một cổng nghiệp vụ

~~~java
interface CatalogClient {
    long loadUnitPriceCents(String sku);
}
~~~

Một Mockito mock của `CatalogClient` thay toàn bộ hành vi của adapter. Nó không dùng `HttpClient`, không mở socket, không parse HTTP status. Đây là test double lý tưởng khi kiểm tra `QuoteService`.

### 2.2. Mock trực tiếp Java HTTP client

Có thể mock `java.net.http.HttpClient` hoặc một wrapper quanh nó, stub `send(...)` và trả một `HttpResponse<String>` giả. Khi ấy ta có thể bắt đối số `HttpRequest` để kiểm tra URI, method hoặc header **do adapter tạo**. Tuy nhiên, **không có quá trình gửi request thật qua TCP**, và những chi tiết phát sinh ở mạng, response decoding, redirect hoặc TLS sẽ không được kiểm chứng.

Loại này hữu ích cho một số unit test hẹp của adapter nhưng không tương đương với HTTP mock server. Với `HttpClient.send(...)` có generic response body handler, việc mock trực tiếp cũng có thể làm test nhiều matcher/captor phức tạp hơn một server thử nghiệm nhỏ.

### 2.3. HTTP mock server

Một HTTP mock server nhận **request HTTP thật** từ client đang kiểm thử và trả **response HTTP do test định nghĩa**. Nó có thể chạy trong cùng JVM nhưng vẫn qua loopback socket, hoặc trong process/container thử nghiệm riêng.

Các công cụ thường gặp:

- **WireMock:** thuận tiện khi cần khai báo stub theo URL, header, JSON/body, trạng thái, độ trễ và xác minh request.
- **OkHttp MockWebServer:** mô phỏng endpoint bằng response xếp hàng, đọc lại request và kiểm tra HTTP client theo trình tự.
- **JDK `HttpServer`:** có sẵn trong JDK, phù hợp để minh họa HTTP exchange đơn giản, nhưng thiếu DSL stub/verify cao cấp.
- **Spring `MockRestServiceServer`:** chặn request của client Spring được cấu hình phù hợp ở trong JVM; rất hữu ích cho `RestTemplate`/`RestClient`, nhưng **không nhất thiết mở TCP socket như WireMock/MockWebServer**. Không đánh đồng mọi công cụ chứa chữ “server”.

Tên gọi “mock server” ở đây chỉ **server test**, không có nghĩa Mockito đã mock đối tượng Java client.

## 3. Ranh giới nghiệp vụ: `QuoteService` thật và cổng `CatalogClient`

Ta xây một kịch bản dễ tính toán. Hệ thống giá trả về **đơn giá theo xu** dưới dạng số nguyên `long`; service kiểm tra input, lấy giá và tính tổng bằng `Math.multiplyExact(...)`.

~~~java
import java.util.Objects;

interface CatalogClient {
    long loadUnitPriceCents(String sku);
}

record QuoteResult(
    String sku,
    int quantity,
    long unitPriceCents,
    long totalCents
) {}

final class QuoteService {
    private final CatalogClient catalog;

    QuoteService(CatalogClient catalog) {
        this.catalog = Objects.requireNonNull(catalog);
    }

    QuoteResult quote(String sku, int quantity) {
        if (sku == null || !sku.matches("[A-Z0-9-]+")
                || quantity <= 0) {
            throw new IllegalArgumentException("SKU hoặc số lượng sai");
        }

        long unitPrice = catalog.loadUnitPriceCents(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException("Đơn giá không hợp lệ");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        return new QuoteResult(sku, quantity, unitPrice, total);
    }
}
~~~

SUT là `QuoteService`, còn `CatalogClient` là **phụ thuộc trực tiếp** có thể được thay bằng mock, stub hoặc fake. Bằng cách tách cổng khỏi giao thức, service không cần biết URI, HTTP header, JSON hay timeout của remote API.

Các hợp đồng cần bảo vệ:

1. Với `SKU-7`, số lượng `3` và đơn giá `1_250` xu, kết quả là `3_750` xu.
2. Input sai phải bị từ chối **trước khi gọi** client.
3. Nếu client trả dữ liệu giá không hợp lệ, service báo lỗi.
4. Chi tiết cách lấy đơn giá qua HTTP nằm ở **bài test riêng của adapter**.

Nếu service trực tiếp sử dụng `HttpClient` và trộn việc dựng URI với quy tắc tính giá, sẽ khó cô lập nguyên nhân test fail: lỗi nghiệp vụ hay lỗi giao thức? Đây là lý do ranh giới interface giúp thiết kế và kiểm thử rõ ràng hơn.

## 4. Test nghiệp vụ với Mockito: không cần server HTTP

JUnit Jupiter kết hợp `MockitoExtension` để tạo mock cho `CatalogClient`. Test gọi **`QuoteService` thật**, không mock chính SUT:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock CatalogClient catalog;
    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog);
    }

    @Test
    void tinhDungTongTienTuDonGiaClientTraVe() {
        // Given: cô lập kết quả từ hệ thống giá bên ngoài.
        when(catalog.loadUnitPriceCents("SKU-7"))
            .thenReturn(1_250L);

        // When: thuật toán nghiệp vụ thật.
        QuoteResult actual = service.quote("SKU-7", 3);

        // Then: kết quả nghiệp vụ.
        assertEquals(
            new QuoteResult("SKU-7", 3, 1_250L, 3_750L),
            actual
        );

        // Hữu ích khi đúng SKU được gửi qua cổng là hợp đồng.
        verify(catalog).loadUnitPriceCents("SKU-7");
    }

    @Test
    void soLuongSaiThiKhongHoiApiGia() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote("SKU-7", 0)
        );

        verifyNoInteractions(catalog);
    }

    @Test
    void donGiaAmThiBaoLoi() {
        when(catalog.loadUnitPriceCents("SKU-7"))
            .thenReturn(-10L);

        assertThrows(
            IllegalStateException.class,
            () -> service.quote("SKU-7", 2)
        );
    }
}
~~~

Ở đây `when(...).thenReturn(...)` không “giả mạng”. Nó chỉ đặt phản hồi cho một **lời gọi Java**. Test không cần internet, server, cổng TCP hoặc thời gian ngủ. Nếu `JdkCatalogClient` bị xóa hay HTTP path trong adapter bị đổi sai, ba bài test nghiệp vụ này **vẫn có thể pass** — hoàn toàn đúng với phạm vi mà chúng đang kiểm tra.

### Cách đọc verification đúng mức

`verify(catalog).loadUnitPriceCents("SKU-7")` có nghĩa mock nhận lời gọi khớp. Không cần verify tất cả tương tác chỉ để có nhiều assertion. `verifyNoInteractions(catalog)` có giá trị ở nhánh validation vì **hợp đồng quy định tuyệt đối không hỏi API giá khi input sai**.

Nếu chỉ dùng `when(catalog...).thenReturn(...)` rồi gọi trực tiếp `catalog.loadUnitPriceCents(...)` để assert rằng nó trả `1_250L`, ta chỉ kiểm tra chính stub do test tạo; không kiểm tra `QuoteService`.

## 5. Adapter HTTP thật: dùng JDK `HttpClient`

Bây giờ ta kiểm tra một lớp **khác**: adapter implement `CatalogClient` bằng HTTP GET. Để ví dụ tự chứa mà không cần thư viện JSON, API minh họa có hợp đồng đơn giản:

- `GET /v1/prices/{sku}`
- Request có header `Accept: text/plain`.
- `200 OK` với body là số nguyên theo xu, ví dụ `1250`.
- `404 Not Found` nghĩa là SKU không tồn tại.
- Các status khác (ví dụ `503`) nghĩa là dịch vụ giá không khả dụng.
- Body của `200` không phải số hoặc có giá âm là **lỗi hợp đồng dữ liệu**.

Hợp đồng này do **ví dụ tự định nghĩa**, không đại diện cho mọi API thực tế. Production thường dùng JSON, authentication hoặc versioned API; cùng phương pháp mock server vẫn áp dụng.

Định nghĩa các exception phân loại lỗi:

~~~java
final class CatalogNotFoundException extends RuntimeException {
    CatalogNotFoundException(String sku) {
        super("Không tìm thấy SKU: " + sku);
    }
}

final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message) {
        super(message);
    }

    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class CatalogProtocolException extends RuntimeException {
    CatalogProtocolException(String message) {
        super(message);
    }

    CatalogProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Implementation dùng `java.net.http.HttpClient` có từ Java 11, chạy tốt trên Java 17:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

final class JdkCatalogClient implements CatalogClient {
    private final HttpClient http;
    private final URI baseUri;

    JdkCatalogClient(HttpClient http, URI baseUri) {
        this.http = Objects.requireNonNull(http);
        this.baseUri = Objects.requireNonNull(baseUri);
    }

    @Override
    public long loadUnitPriceCents(String sku) {
        // Chỉ nhận SKU gồm chữ hoa, chữ số và dấu gạch ngang.
        // Nếu cần ký tự khác, phải thiết kế encoding URI chuẩn.
        if (sku == null || !sku.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }

        URI target = baseUri.resolve("/v1/prices/" + sku);
        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(2))
            .header("Accept", "text/plain")
            .GET()
            .build();

        try {
            HttpResponse<String> response = http.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            if (response.statusCode() == 404) {
                throw new CatalogNotFoundException(sku);
            }
            if (response.statusCode() != 200) {
                throw new CatalogUnavailableException(
                    "Catalog HTTP status " + response.statusCode()
                );
            }

            final long price;
            try {
                price = Long.parseLong(response.body().trim());
            } catch (NumberFormatException parseError) {
                throw new CatalogProtocolException(
                    "Đơn giá không phải số nguyên", parseError
                );
            }
            if (price < 0) {
                throw new CatalogProtocolException(
                    "Đơn giá HTTP không được âm"
                );
            }
            return price;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new CatalogUnavailableException(
                "Lời gọi HTTP bị interrupt", interrupted
            );
        } catch (IOException ioError) {
            throw new CatalogUnavailableException(
                "Không thể gọi Catalog HTTP API", ioError
            );
        }
    }
}
~~~

Chú ý **hai ranh giới**:

- `QuoteService` chỉ biết `CatalogClient`. Mockito mock interface này là đủ cho test công thức.
- `JdkCatalogClient` thật mới biết `HttpRequest`, status code, body và IOException. Muốn kiểm tra những điều đó, phải **chạy adapter**, không mock adapter.

### Điều kiện của ví dụ

`baseUri` được cung cấp ở **gốc server**, chẳng hạn `http://127.0.0.1:12345/`. `URI.resolve("/v1/prices/..." )` dùng đường dẫn tuyệt đối tại host nên không giữ prefix path của base URI. Nếu ứng dụng thực cấu hình API dưới `/catalog/api/`, cần thiết kế cách ghép path cho đúng thay vì lấy ví dụ này dùng nguyên xi.

Chỉ cho phép SKU có ký tự an toàn giúp ví dụ không phải xử lý dấu cách, slash hoặc ký tự Unicode trong path. Trong hệ thống thực, dùng URI builder/encoder phù hợp với **path segment**; đừng nối input tự do vào URI rồi tin rằng mọi ký tự đều được encode chính xác.

Ngoài ra, `HttpRequest.timeout(...)` đặt giới hạn cho từng request, còn `HttpClient.Builder.connectTimeout(...)` giới hạn phần thiết lập kết nối. Hai cấu hình không thay thế hoàn toàn cho nhau và không phải bảo đảm end-to-end cho mọi tầng mạng.

## 6. HTTP server giả lập bằng JDK: chạy adapter với HTTP thật

JDK có `com.sun.net.httpserver.HttpServer` trong module `jdk.httpserver`. Ta có thể mở một HTTP server **chỉ trên loopback** và một **cổng được hệ điều hành cấp phát tự động** (`port = 0`), tránh phụ thuộc dịch vụ mạng bên ngoài hoặc xung đột cổng cố định.

Bộ test sau dùng JUnit Jupiter, **không cần Mockito cho adapter**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JdkCatalogClientHttpTest {
    private HttpServer server;
    private URI baseUri;

    private final AtomicReference<String> seenMethod =
        new AtomicReference<>();
    private final AtomicReference<String> seenPath =
        new AtomicReference<>();
    private final AtomicReference<String> seenAccept =
        new AtomicReference<>();

    @BeforeEach
    void startFakeServer() throws IOException {
        // Chỉ bind loopback; port 0 cho phép OS chọn cổng trống.
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0
        );

        server.createContext("/v1/prices/", exchange -> {
            try {
                String method = exchange.getRequestMethod();
                String path = exchange.getRequestURI().getRawPath();

                seenMethod.set(method);
                seenPath.set(path);
                seenAccept.set(
                    exchange.getRequestHeaders().getFirst("Accept")
                );

                int status;
                String body;
                if (!"GET".equals(method)) {
                    status = 405;
                    body = "method not allowed";
                } else if ("/v1/prices/SKU-7".equals(path)) {
                    status = 200;
                    body = "1250";
                } else if ("/v1/prices/MISSING".equals(path)) {
                    status = 404;
                    body = "not found";
                } else if ("/v1/prices/FAIL".equals(path)) {
                    status = 503;
                    body = "unavailable";
                } else if ("/v1/prices/BAD".equals(path)) {
                    status = 200;
                    body = "not-a-number";
                } else {
                    status = 404;
                    body = "unknown sku";
                }

                byte[] payload =
                    body.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8"
                );
                exchange.sendResponseHeaders(status, payload.length);
                try (OutputStream output =
                         exchange.getResponseBody()) {
                    output.write(payload);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        baseUri = URI.create(
            "http://127.0.0.1:" + server.getAddress().getPort() + "/"
        );
    }

    @AfterEach
    void stopFakeServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    private JdkCatalogClient realAdapter() {
        HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();
        return new JdkCatalogClient(http, baseUri);
    }

    @Test
    void guiGetDungPathVaDocDuocDonGia() {
        long price = realAdapter()
            .loadUnitPriceCents("SKU-7");

        assertEquals(1_250L, price);
        assertEquals("GET", seenMethod.get());
        assertEquals("/v1/prices/SKU-7", seenPath.get());
        assertEquals("text/plain", seenAccept.get());
    }

    @Test
    void http404DuocDoiThanhLoiKhongTimThay() {
        assertThrows(
            CatalogNotFoundException.class,
            () -> realAdapter().loadUnitPriceCents("MISSING")
        );

        assertEquals("/v1/prices/MISSING", seenPath.get());
    }

    @Test
    void http503DuocDoiThanhLoiUnavailable() {
        assertThrows(
            CatalogUnavailableException.class,
            () -> realAdapter().loadUnitPriceCents("FAIL")
        );

        assertEquals("/v1/prices/FAIL", seenPath.get());
    }

    @Test
    void body200KhongDungDinhDangThiBaoLoiProtocol() {
        assertThrows(
            CatalogProtocolException.class,
            () -> realAdapter().loadUnitPriceCents("BAD")
        );
    }
}
~~~

Các loại đã được giới thiệu ở mục 3 và 5 (interface, adapter, exception) được đặt cùng package test trong ví dụ. Trong dự án thật, mỗi public top-level type cần file tương ứng; ở đây chúng đều có thể để package-private cho bài thực hành.

**Bằng chứng mà test này mang lại:**

1. `HttpClient.send(...)` thật phát request qua HTTP tới `127.0.0.1`.
2. Server nhận method, path và header mà adapter tạo ra.
3. Server trả status/body như test định nghĩa; adapter thật đọc và xử lý chúng.
4. Test assert cách adapter phân loại `200`, `404`, `503` và body sai định dạng.
5. `@AfterEach` đóng server sau từng test, tránh rò cổng hoặc làm các bài test ảnh hưởng lẫn nhau.

**Giới hạn:** đây là HTTP server mô phỏng, không phải Catalog API production. Nó không xác nhận server thật triển khai đúng hợp đồng, DNS/HTTPS/proxy production hoạt động đúng hoặc cơ chế authentication của hệ thống được cấu hình chuẩn.

### Nếu dự án dùng Java Platform Module System

`HttpServer` thuộc module JDK `jdk.httpserver`. Khi chạy module có `module-info.java`, cần khai báo `requires jdk.httpserver;` cho phần test phù hợp. `HttpClient` nằm trong `java.net.http`. Với classpath thông thường trên JDK đầy đủ, việc dùng hai package này thường không yêu cầu thêm thư viện HTTP server bên thứ ba.

## 7. Tại sao test HTTP server bắt lỗi mà Mockito mock client bỏ qua?

Giả sử một developer đổi nhầm URL từ:

~~~java
URI target = baseUri.resolve("/v1/prices/" + sku);
~~~

thành:

~~~java
// Bug: path API bị sai.
URI target = baseUri.resolve("/v1/product/" + sku);
~~~

Các test `QuoteServiceTest` với `@Mock CatalogClient` vẫn pass vì không chạy `JdkCatalogClient`. Nhưng test HTTP adapter sẽ fail: server không ghi nhận path `/v1/prices/SKU-7` và nhận response không như kỳ vọng.

Tương tự, test HTTP server có thể phát hiện:

- Sai `GET` thành `POST` hoặc sai request body.
- Thiếu `Accept`, `Authorization` hoặc header idempotency (nếu hợp đồng cần).
- Gắn sai query/path parameter hoặc không encode dữ liệu.
- Nhầm `404` thành trường hợp retry, bỏ sót `503` hoặc xử lý `204` sai.
- Không parse được body, nhầm đơn vị tiền, bỏ qua content type hoặc encoding.
- Không giữ `InterruptedException` đúng cách khi gọi API đồng bộ.
- Bỏ qua HTTP timeout hoặc retry policy khi adapter thật được cấu hình không phù hợp.

Tuy nhiên, HTTP mock server **không tự biết đâu là request đúng**. Nếu test stub server với chính đường dẫn sai mà implementation đang sử dụng, test vẫn có thể pass. Expected method/path/status phải đến từ **hợp đồng API độc lập**, không được sao chép mù quáng từ code cần kiểm thử.

## 8. Nên mock interface client hay mock `HttpClient` trực tiếp?

Có những trường hợp cần một unit test hẹp của adapter nhưng không muốn mở socket. Khi đó có thể inject `HttpClient` để Mockito mock nó. Tuy nhiên, điều này tạo test phụ thuộc vào API của JDK HTTP client và cách adapter dựng `HttpRequest`.

Ví dụ ý tưởng:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.net.http.HttpClient;
import java.net.http.HttpResponse;

// Khung minh họa; với generic BodyHandler cần matcher có kiểu phù hợp.
HttpClient http = mock(HttpClient.class);
@SuppressWarnings("unchecked")
HttpResponse<String> response = mock(HttpResponse.class);

when(response.statusCode()).thenReturn(200);
when(response.body()).thenReturn("1250");

// Còn phải stub http.send(request, BodyHandler) tương thích generic.
// Không có request HTTP nào được gửi trên socket ở kiểu test này.
~~~

Ví dụ này **cố ý là khung khái niệm**, không phải bài test hoàn chỉnh; `HttpClient.send(...)` là method generic và có các tham số cần khớp kiểu, ngoài ra có checked exception trong chữ ký. Khi phải stub trực tiếp client, hãy chỉ định matcher `HttpRequest`/`BodyHandler<String>` phù hợp thay vì dùng raw type tùy tiện.

Điều quan trọng là lựa chọn mức test:

| Muốn kiểm tra | Cách phù hợp |
| --- | --- |
| `QuoteService` nhân giá đúng, chặn quantity sai | Mock `CatalogClient` bằng Mockito. |
| Adapter chọn URI/header đúng nhưng muốn tránh socket | Mock `HttpClient` và capture `HttpRequest`; test hẹp. |
| Client thật gửi HTTP và xử lý status/body | HTTP mock server trên loopback. |
| Hợp đồng JSON request/response lớn, nhiều endpoint | WireMock hoặc MockWebServer thay cho server handler tự viết. |
| SSL/TLS, proxy, DNS và remote service production | Integration/contract/end-to-end test phù hợp; mock server đơn giản chưa đủ. |

**Không mặc định thêm cả ba loại test cho một tình huống chỉ có một rủi ro.** Chọn theo lỗi muốn phát hiện. Mock `HttpClient` thường là mức trung gian: hữu ích khi bắt object request hoặc exception nhưng không thay thế được kiểm thử giao thức qua server.

## 9. WireMock và MockWebServer so với `HttpServer` tự viết

`HttpServer` JDK giúp hiểu bản chất mà không phụ thuộc thư viện, nhưng khi số lượng tình huống nhiều, handler thủ công sẽ dài và kém bảo trì.

| Tiêu chí | JDK `HttpServer` | WireMock | OkHttp MockWebServer |
| --- | --- | --- | --- |
| Thêm dependency riêng cho server | Không nếu JDK có `jdk.httpserver`. | Có. | Có. |
| Trả status/header/body | Handler Java. | DSL stubbing. | `MockResponse`/cấu hình phản hồi theo API phiên bản. |
| Ghi nhận và assert request | Tự lưu trong field, `AtomicReference`, queue. | Có API request verification/journal. | Đọc các request được server ghi nhận. |
| Stub theo URL/header/body | Tự viết `if`/`switch`. | Thuận tiện. | Có thể dùng dispatcher/response queue tùy yêu cầu. |
| Fault/latency mô phỏng | Tự điều khiển, cần thận trọng. | Các tính năng tùy phiên bản/cấu hình. | Các tính năng tùy phiên bản/cấu hình. |
| Độ phức tạp ban đầu | Nhẹ cho bài thử nhỏ. | Thích hợp nhiều hợp đồng HTTP. | Gọn cho HTTP client tests. |

**Nguyên tắc chọn:** nếu mục tiêu là verify nhiều kiểu request/response, hãy chọn thư viện server test có DSL phù hợp. Nếu chỉ cần chứng minh một GET và mapping `404`, server JDK nhỏ có thể đủ. Nếu dự án đã có WireMock/MockWebServer, không nhất thiết thêm một hệ thống thứ hai chỉ vì ví dụ tài liệu này.

Các thư viện mock server có thể đổi package, phiên bản JUnit extension hoặc cách khai báo response giữa các major version. Vì vậy, khi triển khai trong dự án thực, tham khảo tài liệu **đúng phiên bản đã khai báo** và tránh copy import từ bài hướng dẫn cho một phiên bản khác.

### Đừng nhầm Spring `MockRestServiceServer` với TCP server

Trong Spring, `MockRestServiceServer` có thể được gắn vào `RestTemplate`/`RestClient` phù hợp để kiểm tra request và trả response giả mà **không mở một HTTP listener độc lập**. Với `WebClient` và những client HTTP khác, cách gắn mock response có thể khác.

Vì vậy, khi yêu cầu thật sự là “đảm bảo code đi qua socket và HTTP client network stack”, kiểm tra loại công cụ đang dùng. Tên “mock server” không tự khẳng định có TCP exchange.

## 10. Tạo request và kiểm chứng contract một cách có chủ đích

Một test adapter tốt không cần assert mọi byte kỹ thuật, nhưng cần bảo vệ những chi tiết có ý nghĩa của HTTP contract.

Ví dụ với API JSON có xác thực (một giao thức khác với ví dụ `text/plain`):

~~~text
POST /v2/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token-do-test-cung-cap>
Idempotency-Key: order-17

{"orderId":"ORD-17","quantity":2}
~~~

Test HTTP server nên xác minh những phần liên quan:

- **Method và path:** `POST /v2/orders`, không phải endpoint khác.
- **Header bắt buộc:** Content-Type đúng; token đã được gắn vào request theo chính sách xác thực.
- **Body có nghĩa:** mã đơn, số lượng và đơn vị tiền tệ; với JSON, so sánh **cấu trúc JSON** nếu thứ tự key/whitespace không phải hợp đồng.
- **Status mapping:** `201` → kết quả tạo thành công; `400` → lỗi validation; `401` → xác thực; `409` → trùng idempotency key; `429`/`503` → chính sách retry tùy API.
- **Chính sách retry/idempotency:** nếu adapter tự retry, test phải bảo vệ số request hợp lệ và tránh phát lại một thao tác không idempotent nếu hợp đồng cấm.

Trong bài này, `JdkCatalogClient` dùng body văn bản để tránh thư viện JSON; nếu API thật trả JSON, hãy giữ **serializer/deserializer thật** trong adapter test và cho HTTP mock server trả JSON từ hợp đồng. Mock `ObjectMapper` hoặc serializer khi mục tiêu chính là kiểm chứng mapping HTTP/JSON sẽ làm mất phần bằng chứng quan trọng.

### Không đưa dữ liệu bí mật thật vào mock server

Token, password, khóa API hoặc nội dung người dùng nhạy cảm không nên xuất hiện trong log/request journal lưu dài hạn. Dùng credentials giả cho test; nếu framework lưu request, kiểm tra cơ chế che giấu dữ liệu trước khi xuất report hoặc CI artifact.

## 11. Mô phỏng lỗi, timeout và retry: khác nhau ở từng tầng

### Mockito exception không phải status HTTP

Ở test nghiệp vụ, ta có thể viết:

~~~java
when(catalog.loadUnitPriceCents("SKU-7"))
    .thenThrow(new CatalogUnavailableException("Remote unavailable"));
~~~

Điều đó kiểm tra service xử lý một **exception Java** thế nào. Nó không chứng minh adapter chuyển HTTP `503` hoặc socket timeout thành chính exception ấy.

Trong test adapter, để kiểm tra `503`, server trả `503 Service Unavailable` và test gọi `JdkCatalogClient` thật:

~~~java
assertThrows(
    CatalogUnavailableException.class,
    () -> realAdapter().loadUnitPriceCents("FAIL")
);
~~~

Hai test này bảo vệ **hai hợp đồng khác nhau**: hợp đồng giữa service và Java client; hợp đồng giữa HTTP adapter và remote protocol.

### Timeout cũng có nhiều nghĩa

- **Connect timeout:** không thiết lập được kết nối đúng hạn; liên quan client/socket/network.
- **Request/response timeout:** lời gọi HTTP không hoàn tất trong thời gian cấu hình; phụ thuộc API HTTP client.
- **Business deadline:** toàn bộ workflow có thời hạn độc lập với một request riêng lẻ.
- **Retry backoff:** khoảng chờ giữa các lần thử lại; không phải timeout của một request.

Nếu chỉ muốn kiểm tra nhánh nghiệp vụ “đã timeout thì trả `RETRY_REQUIRED`”, mock client ném một exception Java là đủ. Nếu muốn kiểm tra **adapter thực sự áp dụng timeout** khi server không phản hồi, cần mock server có thể giữ request và kiểm soát độ trễ/đóng kết nối.

**Tránh assertion wall-clock quá sát**, chẳng hạn yêu cầu request kết thúc trong đúng khoảng `100–105 ms`. Scheduling, GC, tải CI và thời gian khởi động server có thể làm test không ổn định.

Với retry, đừng chỉ kiểm tra kết quả cuối cùng: nếu retry có ý nghĩa, cần xem số request, mã lỗi nào được phép thử lại và **idempotency**. Nếu thuật toán retry có scheduler/clock inject được, hãy dùng thời gian điều khiển được để test ổn định thay vì `Thread.sleep(...)`.

### Lỗi socket không luôn giống lỗi HTTP status

HTTP `503` là **một response hợp lệ** từ server; còn `IOException` do connection reset/closed socket là một thất bại ở tầng transport. Test cần phân loại đúng nguồn lỗi và xử lý ở adapter. `HttpClient.send` cũng có thể ném `InterruptedException`; implementation mẫu giữ lại interrupt flag bằng `Thread.currentThread().interrupt()` trước khi chuyển exception.

Mockito mock Java client có thể ném ngoại lệ do ta chỉ định, nhưng không tái hiện được đầy đủ behavior của TCP, TLS hoặc HTTP parser.

## 12. Test âm tính: không gọi remote API khi input sai

Với `QuoteService`, kiểm tra quantity trước khi truy cập catalog là một hợp đồng nghiệp vụ quan trọng. Mock Java client là cách rõ ràng nhất để chứng minh **không yêu cầu gọi cổng giá**:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> service.quote("SKU-7", 0)
);
verifyNoInteractions(catalog);
~~~

Nếu cố sử dụng HTTP mock server để chứng minh không có request, ta phải:

1. Cho SUT chạy **đủ mọi bước** trước khi xác minh.
2. Theo dõi request count của server.
3. Bảo đảm không còn tác vụ bất đồng bộ có thể gửi request sau assertion.
4. Tránh phụ thuộc vào việc chờ ngủ để “không thấy request”.

Với workflow đồng bộ đơn giản, test mock interface là đủ để kiểm tra quy tắc dừng sớm; kiểm tra `requestCount == 0` trên HTTP server thường không bổ sung nhiều giá trị. Với workflow bất đồng bộ, **absence of observed request tại một thời điểm** không tự chứng minh rằng request sẽ không đến sau đó.

### `never()` và `verifyNoInteractions(...)`

~~~java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(catalog, never()).loadUnitPriceCents("SKU-7");
~~~

Dòng này chỉ cấm đúng lời gọi với `SKU-7`. Nếu SUT vô tình gọi `loadUnitPriceCents("OTHER")`, verification đó vẫn pass. Khi yêu cầu là **không gọi catalog nào cả**, dùng `verifyNoInteractions(catalog)`; nếu interface có những method khác được phép gọi thì chọn matcher đủ rộng cho method bị cấm.

Hạn chế thêm `verifyNoMoreInteractions(...)` vào mọi test. Nó có thể khóa bài test vào chi tiết nội bộ khi client được bổ sung metric/logging hoặc thao tác phụ hợp lệ.

## 13. Khả năng cô lập, độ tin cậy và tốc độ của suite

Test sử dụng HTTP mock server thường chạy nhanh hơn gọi dịch vụ remote thật, nhưng chậm và dễ bị điều kiện môi trường hơn test Mockito thuần. Cần quản lý fixture cẩn thận:

- **Chỉ bind loopback**: dùng `127.0.0.1` hoặc loopback hostname đã kiểm soát, không mở `0.0.0.0` cho test không cần truy cập ngoài.
- **Dùng cổng động**: `new InetSocketAddress("127.0.0.1", 0)` rồi lấy `server.getAddress().getPort()`. Không hardcode `8080` vì có thể trùng service khác.
- **Inject base URL**: adapter nhận `URI` từ constructor/test property; không hardcode remote endpoint production vào code.
- **Dọn server**: gọi `stop(0)` trong `@AfterEach` hoặc `close()`/lifecycle hook phù hợp thư viện. Nếu setup thất bại, phải thiết kế cleanup an toàn.
- **Giữ fixture độc lập**: mỗi test nên có response/recorded requests riêng, tránh dữ liệu request từ test trước.
- **Cẩn thận khi chạy song song**: server dùng chung và hàng đợi response dùng chung có thể tạo race. Nếu dùng `PER_CLASS` hoặc static server, quản lý concurrency và reset state rõ ràng.
- **Không cần internet**: test loopback không nên phụ thuộc DNS remote, credentials thật hoặc mạng công ty.
- **Tách nhóm test**: unit test nghiệp vụ thường xuyên; test adapter/contract ở nhóm phù hợp với CI, nhưng không bỏ chúng nếu chúng bảo vệ những rủi ro quan trọng.

Trường hợp môi trường CI không cho bind socket loopback, test HTTP server có thể thất bại do giới hạn môi trường thay vì code sai. Khi đó có thể sử dụng cơ chế in-memory interception của framework HTTP client tương ứng; cần ghi rõ giới hạn so với một phép trao đổi HTTP qua socket.

## 14. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Test nghiệp vụ xanh dù URL HTTP production sai | `CatalogClient` đã bị mock; adapter không được chạy. | Thêm test adapter với HTTP mock server, assert request path/method. |
| Mockito `verify(...)` báo không được gọi | SUT dùng client instance khác hoặc không vào nhánh dự kiến. | Inject đúng mock qua constructor, kiểm tra input và stubbing. |
| HTTP adapter test trả `404` bất ngờ | URL/path bị sai hoặc server stub không khớp. | Ghi nhận raw path/query, đối chiếu hợp đồng độc lập. |
| `ConnectException` / connection refused | Fake server chưa start, sai host/port hoặc đã bị stop. | Start trước khi gọi adapter, inject đúng base URI, dọn sau khi test kết thúc. |
| HTTP response đúng nhưng parse lỗi | Body, encoding hoặc content type sai hợp đồng. | Cho server trả dữ liệu hợp lệ theo protocol thật, test lỗi body riêng. |
| Test cho HTTP `503` nhưng mock Java client trả exception trực tiếp | Test đang bỏ qua status mapping. | Dùng adapter thật + server trả `503` để bảo vệ mapping. |
| `InvalidUseOfMatchersException` | Matcher Mockito dùng sai ngữ cảnh/trộn literal với matcher. | Giữ matcher trong stubbing/verification; dùng `eq(...)` khi cần. |
| `UnnecessaryStubbingException` | Stub không được SUT sử dụng trong kịch bản. | Chỉ stub đúng nhánh, tránh cấu hình dư trong `@BeforeEach`. |
| Thỉnh thoảng test timeout trên CI | Delay quá sát, scheduler hoặc chia sẻ server/queue. | Dùng điều khiển đồng bộ rõ ràng, timeout có biên hợp lý, fixture riêng. |
| HTTP mock server pass nhưng remote production lỗi | Test server trả response theo giả định không còn đúng của remote. | Contract test với phía cung cấp API và kiểm tra tương thích schema/version. |
| Mockito test vô tình gọi production | SUT tự tạo client hoặc base URL bị hardcode. | Tách cổng, inject dependency và URL, dùng profile test an toàn. |
| Test chỉ verify mọi request nội bộ và dễ vỡ | Quá ràng buộc vào thứ tự/header không thuộc hợp đồng. | Chỉ assert yếu tố giao thức có ý nghĩa, tránh oververification. |

**Cách chẩn đoán nhanh:** nếu lỗi là “sai công thức/nhánh”, xem test nghiệp vụ; nếu lỗi là “sai URL/status/body”, xem test adapter HTTP; nếu lỗi chỉ xảy ra với dịch vụ thật, xem lại contract, TLS, auth, proxy, môi trường và integration tests thay vì liên tục thêm `lenient()` cho Mockito.

## 15. Bài tập: chọn đúng cấp độ test cho hệ thống vận chuyển

Một `ShippingService` nhận `ShippingRateClient` để tính phí vận chuyển. Implementation `HttpShippingRateClient` gọi:

~~~text
GET /v1/shipping/rates?destination=HCM&weightGrams=750
Accept: application/json
~~~

Server trả:

~~~json
{"currency":"VND","amount":25000}
~~~

Yêu cầu nghiệp vụ là “phí tổng bằng phí vận chuyển cộng phí đóng gói”; các đơn có `weightGrams <= 0` phải bị từ chối trước khi gọi bất cứ dịch vụ tính phí nào.

**Bài tập A — test service bằng Mockito:**

1. Khai báo interface `ShippingRateClient` với method trả một record `ShippingRate`.
2. Stub client trả `ShippingRate("VND", 25_000L)` khi có trọng lượng `750` và điểm đến `HCM`.
3. Gọi `ShippingService` thật, assert tổng tiền gồm phí đóng gói theo yêu cầu đề bài.
4. Với trọng lượng `0`, dùng `assertThrows(...)` và `verifyNoInteractions(shippingClient)`.
5. Giải thích tại sao test này không thể phát hiện bug adapter gửi tham số query `weight=0.75` thay vì `weightGrams=750`.

**Bài tập B — test adapter bằng HTTP mock server:**

1. Dùng `HttpServer` của JDK hoặc WireMock/MockWebServer có sẵn trong dự án.
2. Tạo fake HTTP endpoint trả body JSON ở trên với status `200`.
3. Chạy `HttpShippingRateClient` thật; xác minh `GET`, path, query, header `Accept`, rồi assert dữ liệu được parse đúng.
4. Trả `404`/`429`/`503` và kiểm tra cách adapter ánh xạ lỗi theo hợp đồng thiết kế.
5. Nếu adapter cần token, chỉ dùng token giả và xác minh nó đi vào request đúng chỗ; không lưu secrets thật trong request journal.

**Bài tập C — phân tích lựa chọn:**

| Tình huống | Chọn cách nào? | Lý do |
| --- | --- | --- |
| Sai phép cộng phí đóng gói | Mockito mock `ShippingRateClient` | Lỗi thuộc business logic, không cần HTTP. |
| Sai tên query parameter | HTTP mock server với adapter thật | Cần quan sát URI client thật tạo. |
| JSON schema thay đổi | HTTP adapter test + contract test | Mock server bảo vệ kỳ vọng của client; contract test phát hiện lệch phía provider. |
| TLS certificate của môi trường staging lỗi | Integration test với môi trường tương ứng | Server HTTP loopback không đại diện TLS staging. |
| Cần bảo đảm không gọi rate API khi input sai | Mockito negative verification | Chứng minh SUT dừng trước ranh giới client. |

Một bài test tốt có thể chỉ dùng **một** phương pháp cho **một** câu hỏi cụ thể. Không cần biến toàn bộ bài test nghiệp vụ thành kiểm thử mạng chỉ vì hệ thống có phụ thuộc HTTP.

## 16. Checklist trước khi kết luận đã “mock API bên ngoài”

- **Ranh giới:** Đã xác định cần cô lập đối tượng Java hay cần kiểm tra adapter/giao thức HTTP?
- **SUT thật:** Test có gọi logic thật, thay vì chỉ assert giá trị do mock tự trả?
- **Mockito:** Mock được inject đúng vào service; matcher và stub áp vào đúng method?
- **HTTP adapter:** Nếu mục tiêu là URI/status/body, có giữ implementation và `HttpClient` thật rồi chỉ thay remote server?
- **Request:** Có assert method, path, query/header/body **thuộc hợp đồng**, không verify chi tiết thừa?
- **Response:** Có thử các status và body quan trọng, kể cả lỗi protocol và transport?
- **Runtime:** Test server bind loopback, dùng cổng động và có cleanup?
- **Timeout:** Có phân biệt response chậm, connect timeout, deadline nghiệp vụ và retry?
- **Async:** Nếu muốn kiểm chứng không có request, đã đồng bộ hóa đến trạng thái workflow thực sự hoàn tất?
- **Bảo mật:** Chỉ dùng credentials giả, không phát tán dữ liệu nhạy cảm trong log/request journal?
- **Chính xác phạm vi:** Có thừa nhận mock server không chứng minh remote production đúng hợp đồng?
- **Khả năng bảo trì:** Có ưu tiên unit test nhanh cho thuật toán, test HTTP có chủ đích cho adapter, contract/integration test cho bên ngoài khi cần?

**Ghi nhớ:** **Mock Java client** thay lời gọi Java nên thích hợp để kiểm tra **quy tắc nghiệp vụ** mà không cần HTTP. **HTTP mock server** thay phía server nhưng giữ Java HTTP adapter chạy thật, nên thích hợp để kiểm chứng **request/response và xử lý giao thức**. Cả hai đều là test double ở những ranh giới khác nhau và đều có giới hạn. Chọn ranh giới phù hợp, dùng JUnit assertion cho kết quả và Mockito verification vừa đủ cho hành vi cần bảo vệ, rồi bổ sung contract/integration test cho kết nối thực tế khi cần; như vậy unit test sẽ nhanh, đáng tin và ít vỡ khi refactor.

