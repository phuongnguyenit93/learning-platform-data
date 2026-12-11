# Chuyển HttpURLConnection sang JDK HttpClient

`HttpURLConnection` là API HTTP lâu đời trong JDK: mỗi lời gọi thường bắt đầu từ `URL.openConnection()`, cấu hình method/header/timeout, tự ghi request body, rồi lấy response code và đọc stream. Từ Java 11, `java.net.http.HttpClient` cung cấp mô hình rõ hơn: **`HttpClient` dùng lại được**, **`HttpRequest` mô tả request bất biến**, và **`HttpResponse<T>` chứa status, headers, body** được xử lý bằng `BodyHandler`. API mới còn có `sendAsync`, HTTP/2 và cách quản lý TLS/proxy/authentication theo builder.

Chuyển đổi thành công **không đơn giản là thay `openConnection()` bằng `send()`**. Một thay đổi tưởng nhỏ có thể làm mất timeout đọc body, đổi hành vi redirect, retry nhầm POST, truyền sai charset, không xử lý 404 như trước, hoặc tạo nhiều HTTP clients làm mất connection reuse. Bài này xây quy trình chuyển từng endpoint có kiểm thử tương đương hành vi, với lộ trình triển khai an toàn khi ứng dụng đang gọi API đối tác thật.

Bài thuộc chương **Chuyển đổi client** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client Java đáng tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức, phản hồi đến xác thực, timeout, retry, kết nối, quan sát và lỗi mạng bất thường. Các ví dụ lấy **Java 17** làm baseline (các API `java.net.http` nền tảng xuất hiện từ Java 11), lưu ý riêng những thay đổi có từ JDK 21. `SPECIAL_NOTE` của bài được giao rỗng, nên không có yêu cầu bổ sung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện hành vi ngầm của `HttpURLConnection` cần kiểm kê trước khi đổi.
2. Thiết kế một `HttpClient` dùng chung và `HttpRequest` riêng cho từng lời gọi.
3. Viết lại GET, POST, PUT, DELETE và method tùy chỉnh mà vẫn giữ request contract.
4. Chuyển đúng cách xử lý `getInputStream()`/`getErrorStream()` sang kiểm tra `HttpResponse.statusCode()`.
5. Đối chiếu `setConnectTimeout`/`setReadTimeout` với `HttpClient.connectTimeout`/`HttpRequest.timeout`.
6. Quản lý streaming download/upload, charset, body framing và tài nguyên.
7. Chuyển proxy, TLS, authentication, cookies và redirects mà không giảm bảo mật.
8. Phân loại transport failure, HTTP status error, decode error, interruption và cancellation.
9. Triển khai `sendAsync` có kiểm soát thay cho việc tự tạo thread per request.
10. Thiết kế regression tests, canary rollout, quan sát metrics và rollback khi chuyển đổi.

## 2. Khi nào nên chuyển và khi nào chưa cần?

### Động lực phổ biến

- Có nhu cầu HTTP/2 và nhiều request đồng thời tới cùng origin.
- Muốn tách cấu hình transport dùng chung khỏi metadata của từng request.
- Cần asynchronous API chuẩn `CompletableFuture` mà không tự bọc `HttpURLConnection` trong một thread pool.
- Muốn viết adapter dễ kiểm thử, dùng request/response model rõ ràng.
- Cần chuẩn hóa error mapping, timeout/deadline, security và observation giữa nhiều dependency.
- Đang nâng JDK và muốn tránh duy trì code thủ công xử lý streams/redirects qua nhiều nơi.

### Không nên đổi vì “API mới chắc chắn nhanh hơn”

Không phải workload nào cũng được lợi từ HTTP/2 hoặc sendAsync. Nếu service chỉ gọi vài GET ngắn mỗi phút, lợi ích hiệu năng có thể nhỏ hơn chi phí migration. Việc quyết định nên dựa vào **khả năng bảo trì, tính đúng đắn, security, concurrency và test evidence**, không phải benchmark không cùng điều kiện.

### Ranh giới phiên bản

| Nền tảng | Điều cần lưu ý |
| --- | --- |
| Java 8 | Không có `java.net.http.HttpClient` chuẩn; phải nâng JDK hoặc dùng thư viện ngoài |
| Java 9–10 | HTTP client mới từng ở giai đoạn incubator; không dùng ví dụ Java 11 trực tiếp |
| Java 11/17 | `HttpClient`, `HttpRequest`, `HttpResponse`, `send`, `sendAsync` khả dụng |
| Java 21+ | `HttpClient` có API `close`, `shutdown`, `shutdownNow`, `awaitTermination` và `isTerminated` |
| Spring Framework 6+ | Có `JdkClientHttpRequestFactory` để RestClient/RestTemplate dùng JDK transport |
| Spring Boot | Nên dùng builder do Boot auto-configure để giữ observation/codec/customizers khi tích hợp Spring |

Không gọi `client.close()` trong ví dụ yêu cầu build trên Java 17. Nếu target runtime là Java 21+, có thể đưa lifecycle shutdown API vào thiết kế và test rõ ràng.

## 3. Hai mô hình API và quyền sở hữu tài nguyên

~~~text
HttpURLConnection (legacy)

Caller
  |
  +--> URL.openConnection()
          |
          +--> setRequestMethod()
          +--> setConnectTimeout()/setReadTimeout()
          +--> setRequestProperty()
          +--> setDoOutput(true) / OutputStream
          |
          +--> getResponseCode()
          +--> getInputStream() hoặc getErrorStream()
          +--> close body streams / disconnect()
                  |
                  v
             Domain result
~~~

~~~text
JDK HttpClient (modern)

Spring singleton / service owner
  |
  +--> HttpClient (build một lần, reuse transport)
            |
Caller -----+--> HttpRequest.Builder (theo mỗi exchange)
                 |
                 +--> URI + headers + timeout + BodyPublisher
                 +--> build(): HttpRequest
                 |
                 +--> client.send()/sendAsync()
                        |
                        +--> BodyHandler quyết định xử lý body
                        +--> HttpResponse<T> status/headers/body
                        |
                        +--> Map HTTP error/IO exception
                               |
                               v
                           Domain result
~~~

`HttpClient` được thiết kế để chia sẻ cho nhiều lời gọi đồng thời. `HttpRequest` là immutable sau `build()`; mỗi request vẫn nên dùng request builder riêng để tránh lẫn dữ liệu giữa những callers. `HttpResponse` đại diện cho một exchange và có thể mang stream cần tiêu thụ/đóng tùy BodyHandler.

### Bảng ánh xạ API

| `HttpURLConnection` | `java.net.http` | Vấn đề phải xác minh |
| --- | --- | --- |
| `URL.openConnection()` | `HttpClient.newBuilder().build()` | Client sống lâu và tái sử dụng, không phải một instance per URL |
| `connection.setRequestMethod("GET")` | `HttpRequest.newBuilder(uri).GET()` | Body/method semantics |
| `setRequestMethod("POST")` + `getOutputStream()` | `POST(BodyPublisher)` | Đúng bytes/charset/Content-Type |
| `setRequestProperty(k,v)` | `header(k,v)`/`headers(...)` | Header defaults, restrictions, duplicates |
| `setConnectTimeout(ms)` | `HttpClient.Builder.connectTimeout(Duration)` | Chỉ giai đoạn mở connection mới |
| `setReadTimeout(ms)` | Không có mapping 1:1 | Request timeout và streaming deadline là khái niệm khác |
| `setInstanceFollowRedirects(...)` | `followRedirects(Redirect)` | Default và bảo mật credentials thay đổi |
| `getResponseCode()` | `HttpResponse.statusCode()` | Có status 4xx/5xx mà send không tự throw |
| `getHeaderFields()` | `HttpResponse.headers().map()` | Header name/case và multi-values |
| `getInputStream()` | `BodyHandlers.ofString()/ofInputStream()/ofFile()` | Thời điểm body hoàn tất |
| `getErrorStream()` | Chính response body handler được chọn | Không còn một error stream riêng theo status |
| `getOutputStream()` | `BodyPublishers.ofString()/ofByteArray()/ofFile()/ofInputStream()` | Repeatability và memory |
| `disconnect()` | Reuse client; close body stream khi cần | JDK 11/17 không có HttpClient.close() |
| `HttpsURLConnection.setSSLSocketFactory(...)` | `HttpClient.Builder.sslContext(...)` | CA, mTLS, hostname verification |
| `setRequestProperty("Authorization",...)` | `HttpRequest.Builder.header(...)` | Không chia sẻ credential sai scope |
| Blocking request call | `send()` | `InterruptedException` và IO |
| Manual thread pool cho mỗi call | `sendAsync()` | Callback, cancellation, executor ownership |
| HTTP/1.1 mặc định | HTTP/1.1 hoặc HTTP/2 preference | Phải đo negotiated protocol |

## 4. Kiểm kê hành vi hiện tại trước khi sửa code

Trước khi thay adapter, chụp **behavioral contract** của từng upstream integration:

| Nhóm | Câu hỏi cần trả lời |
| --- | --- |
| Method | GET/POST/PUT/PATCH/DELETE nào đang dùng? Có request body không? |
| URI | Encoding path/query ra sao? Có dynamic host, redirect hoặc proxy? |
| Headers | Accept, Content-Type, User-Agent, Idempotency-Key, auth, custom tracing? |
| Body | Charset, JSON library, body size, streaming hay buffer toàn bộ? |
| Status | 2xx/3xx/4xx/5xx có mapping domain gì? Response error body ra sao? |
| Timeouts | Connect, read, overall, pool acquire và retry budget? |
| Retry | Ai retry, theo status/exception, bao nhiêu attempts? |
| Transport | HTTP/1.1, proxy, keep-alive, TLS settings, certificate chain? |
| Credentials | Basic, Bearer, mTLS, proxy auth, cookie scope? |
| Redirect | Có follow không? Có đổi method hoặc forward auth cross-host không? |
| Streaming | Download có expected length/hash? Upload có repeatable body? |
| Cancellation | Caller dừng sớm thì connection/body resource được xử lý thế nào? |
| Observability | URI template, operation, status, exception class, trace ID? |
| Runtime | Java 11/17/21, TLS provider, OS, container, Spring version? |

**Không suy ra contract chỉ từ code của client.** Có thể ứng dụng phụ thuộc vào hành vi upstream, proxy, gateway hoặc server mà code chưa ghi rõ. Chạy contract tests với local mock server rồi đối chiếu logs của môi trường được phép thử.

### Nguyên tắc migration

1. Giữ ổn định behavior trước: cùng URI, method, headers, body bytes và domain result.
2. Chuyển **một dependency/operation** mỗi lần, không vừa đổi HTTP transport vừa đổi JSON schema/retry/TLS.
3. Duy trì old/new adapter sau một interface chung để so kết quả bằng tests.
4. Tách những thay đổi **cố ý** như chuyển từ auto-redirect sang manual redirect và ghi lại decision.
5. Đo metrics trước/sau, có rollback nhanh nếu error/timeout/data integrity xấu đi.

## 5. Ví dụ cũ: GET dùng HttpURLConnection

Mã dưới mô tả một GET lấy JSON nhỏ, với error stream và resource cleanup:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

public final class LegacyCatalogClient {

    public String getProduct(String absoluteUrl) throws IOException {
        HttpURLConnection connection =
                (HttpURLConnection) new URL(absoluteUrl).openConnection();

        connection.setRequestMethod("GET");
        connection.setConnectTimeout(1000);
        connection.setReadTimeout(2000);
        connection.setRequestProperty("Accept", "application/json");
        connection.setInstanceFollowRedirects(false);

        try {
            int status = connection.getResponseCode();
            InputStream source = status >= 400
                    ? connection.getErrorStream()
                    : connection.getInputStream();

            byte[] bytes;
            if (source == null) {
                bytes = new byte[0];
            } else {
                try (InputStream body = source) {
                    bytes = body.readAllBytes(); // Java 9+, chỉ payload nhỏ
                }
            }

            String text = new String(bytes, StandardCharsets.UTF_8);

            if (status < 200 || status >= 300) {
                throw new IOException("Partner status=" + status);
            }
            return text;
        } finally {
            connection.disconnect();
        }
    }
}
~~~

### Hạn chế của ví dụ legacy

- `absoluteUrl` truyền từ caller cần được validate, không được là URL do người dùng tự ý nhập; nếu không có thể gây SSRF.
- Dù có `readTimeout`, `readAllBytes()` của body lớn có thể tốn heap; read timeout thường giới hạn từng lần chờ đọc, **không** tổng thời gian download.
- Mã bỏ error body nếu ném exception (ở đây mới đọc nhưng không đưa vào exception); cần domain error mapping phù hợp.
- `disconnect()` thể hiện kết thúc/không dự định reuse connection nữa, nhưng không đồng nghĩa toàn bộ JVM HTTP keep-alive cache được dispose.
- Với nhiều endpoint, lặp đi lặp lại khối cấu hình dễ tạo khác biệt khó kiểm soát.
- URLConnection dùng các global/system properties có thể ảnh hưởng proxy/caching; cần kiểm kê trước khi di chuyển.

**Không biến legacy code thành chuẩn production.** Nó là baseline để thấy những hành vi cần chuyển, không phải hướng dẫn dùng `readAllBytes()` cho file lớn.

## 6. Ví dụ mới: GET bằng JDK HttpClient

Tạo một `HttpClient` dùng chung, đặt timeout kết nối và redirect policy ở cấp client. Mỗi request tạo `HttpRequest` mới:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class ModernCatalogClient {

    private final HttpClient client;
    private final URI baseUri;

    public ModernCatalogClient(HttpClient client, URI baseUri) {
        this.client = client;
        this.baseUri = baseUri;
    }

    public String getProduct(String safeProductId)
            throws IOException, InterruptedException {

        // Demo: ID được validate là một path segment an toàn ở tầng gọi.
        URI uri = baseUri.resolve("/v1/products/" + safeProductId);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException(
                    "Catalog HTTP " + response.statusCode());
        }

        return response.body();
    }
}
~~~

Khởi tạo một lần:

~~~java
HttpClient sharedClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1) // Chốt legacy behavior trước
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

ModernCatalogClient catalog = new ModernCatalogClient(
        sharedClient, URI.create("https://catalog.partner.example"));
~~~

### Vì sao tạm thời đặt HTTP/1.1?

`HttpURLConnection` chủ yếu dùng HTTP/1.1; `HttpClient` mới có thể ưu tiên HTTP/2. Nếu vừa đổi API vừa đổi protocol, khi xảy ra lỗi proxy/H2/flow control sẽ khó tìm nguyên nhân. Một lộ trình thận trọng là giữ HTTP/1.1 khi xác minh behavior, rồi mở một phép đo HTTP/2 riêng sau khi đã có baseline.

### Cảnh báo path segment và base URI

Trong ví dụ, `safeProductId` là **ID đã được ràng buộc là một segment an toàn**. Không nối trực tiếp một chuỗi có ký tự `/`, `?`, `#` hoặc `..` vào URI. Nếu ID là input tùy ý, dùng URI builder có cơ chế encode **path segment**, hoặc thư viện chuẩn hóa URI đã được review; không lấy `URLEncoder` chuyên cho form query rồi mặc định áp dụng đúng cho mọi path.

`URI.resolve("/...")` bắt đầu bằng slash sẽ thay phần path của baseUri, không nối vào subpath hiện có. Nếu base URI chứa prefix như `/api`, phải thiết kế path join rõ ràng và test.

## 7. Chuyển POST body: đảm bảo bytes và Content-Type không đổi

Legacy code thường ghi body vào `OutputStream`:

~~~java
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

byte[] payload = "{\"sku\":\"A-104\",\"qty\":2}"
        .getBytes(StandardCharsets.UTF_8);

HttpURLConnection connection = (HttpURLConnection)
        new URL("https://inventory.partner.example/v1/reservations")
                .openConnection();

connection.setRequestMethod("POST");
connection.setDoOutput(true);
connection.setConnectTimeout(1000);
connection.setReadTimeout(2000);
connection.setRequestProperty(
        "Content-Type", "application/json; charset=utf-8");

// Không copy đoạn này thành code production nếu thiếu response cleanup.
try (OutputStream output = connection.getOutputStream()) {
    output.write(payload);
}

int status = connection.getResponseCode();
// Đọc thành công/error body và close, rồi disconnect đúng lifecycle.
~~~

Ở JDK HttpClient:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

byte[] payload = "{\"sku\":\"A-104\",\"qty\":2}"
        .getBytes(StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.partner.example/v1/reservations"))
        .timeout(Duration.ofSeconds(3))
        .header("Content-Type", "application/json; charset=utf-8")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
        .build();

// HttpResponse<String> response = sharedClient.send(
//     request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

`BodyPublishers.ofByteArray(payload)` gửi đúng bytes của payload; nhờ `Content-Type` upstream có thể giải mã JSON/UTF-8 đúng như trước. Nếu dùng `BodyPublishers.ofString(json, StandardCharsets.UTF_8)`, cần xác nhận encoding và `Content-Type` phù hợp.

### POST không đồng nghĩa có thể tự retry

Nếu request đã gửi nhưng kết nối mất trước khi nhận response, **không thể biết server đã commit side effect hay chưa**. Khi migration, không bật retry POST chỉ vì dùng HttpClient mới. Nếu API hỗ trợ `Idempotency-Key`, cần dùng key ổn định cho cùng một operation và kiểm tra server thật sự deduplicate; nếu không, chọn reconciliation/status lookup.

### Bảng chuyển phương thức

| Phương thức | HttpRequest builder | Lưu ý |
| --- | --- | --- |
| GET | `.GET()` | Không gắn body tùy tiện |
| POST | `.POST(publisher)` | Content-Type, idempotency, repeatability |
| PUT | `.PUT(publisher)` | Đúng full/partial update contract |
| DELETE | `.DELETE()` | API này không gắn body |
| PATCH | `.method("PATCH", publisher)` | Không có convenience `PATCH()` ở API phổ biến |
| HEAD | `.method("HEAD", BodyPublishers.noBody())` | Body response không được phép theo HTTP semantics |
| OPTIONS | `.method("OPTIONS", BodyPublishers.noBody())` | Kiểm tra gateway/CORS behavior |
| Custom | `.method(name, publisher)` | Cần upstream contract và method validation |

Không cố set các wire-level headers như `Content-Length`, `Host` hoặc `Connection` bằng tay nếu HttpClient đang tự quản lý framing/protocol. JDK có các **restricted headers** có thể bị từ chối; những cấu hình ép internal headers là chi tiết implementation không nên dựa vào cho production.

## 8. URI encoding: khác biệt nhỏ có thể phá contract

Ví dụ sản phẩm có mã `A/B+C?D`. Nếu nối thẳng:

~~~java
URI uri = URI.create(base + "/v1/products/" + productId); // Không an toàn
~~~

`/` biến thành separator, `?` bắt đầu query, `#` có thể thành fragment; URI gửi đi không còn là một path segment chứa nguyên mã sản phẩm. API mới **không tự sửa** chuỗi nối sai.

### Quy tắc

- Chọn URI template tĩnh, đường dẫn có placeholder và cơ chế encode path segment đúng RFC 3986.
- Query values dùng query builder/encoding đúng contract, không nối raw user input.
- `URLEncoder` mặc định phục vụ **application/x-www-form-urlencoded**: space thường thành `+`; không mặc định phù hợp mọi path component.
- Không log expanded URL chứa ID/query secret; metrics nên dùng template `/v1/products/{productId}`.
- Cần kiểm tra URI với Unicode, `%`, `/`, `+`, `?`, `#`, empty value và ID dài.
- Không cho caller đưa arbitrary scheme/host để tránh SSRF; allowlist upstream authority và proxy/redirect targets.

### Tách URI với query

Một API search có thể dùng query map:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String encoded = URLEncoder.encode(
        "nguyên liệu A+B", StandardCharsets.UTF_8);

URI uri = URI.create(
        "https://catalog.partner.example/v1/search?q=" + encoded);
~~~

Ví dụ này minh họa **form-encoded query parameter** (`+` đại diện space theo quy ước form). Nếu upstream yêu cầu RFC 3986 percent-encoding với space `%20` hoặc giữ dấu `+` theo nghĩa riêng, phải dùng đúng URI builder/encoder của contract và test bytes/URI thật. Không dùng nó để encode path segment.

## 9. Chuyển HTTP status/error stream sang HttpResponse

Legacy `getInputStream()` thường ném `IOException` với response 4xx/5xx; ứng dụng phải gọi `getErrorStream()` để đọc body lỗi. Với JDK HttpClient, `send` **không tự ném IOException chỉ vì server trả 404/429/500**.

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

int status = response.statusCode();
String responseBody = response.body();

if (status >= 200 && status < 300) {
    return responseBody;
}

throw new PartnerHttpException(status, safeErrorCategory(status));
~~~

Một domain exception mẫu:

~~~java
public final class PartnerHttpException extends RuntimeException {
    private final int status;
    private final String category;

    public PartnerHttpException(int status, String category) {
        super("Partner HTTP " + status + " (" + category + ")");
        this.status = status;
        this.category = category;
    }

    public int status() { return status; }
    public String category() { return category; }
}
~~~

`safeErrorCategory(status)` là phép mapping theo contract, ví dụ `429 -> RATE_LIMITED`, `503 -> UPSTREAM_UNAVAILABLE`; không lấy nguyên error response body, URL hoặc Exception.message làm metric labels.

### Status có body và status không body

- 200 có thể trả JSON, plain text hoặc binary theo Content-Type.
- 201 thường có Location/body tùy API; không giả định body luôn có.
- 202 nghĩa là accepted, **không phải công việc đã hoàn tất**.
- 204 và 304 không có message body theo semantics; không decode JSON rỗng.
- 301/302/307/308 có redirect semantics riêng; có thể để client follow hoặc xử lý status như response.
- 400/401/403/404/409/412/422 cần map theo contract.
- 429 có thể có `Retry-After`; 503 cũng có thể có header này.
- 500/502/503/504 cần phân biệt gateway vs origin nếu có evidence.

**Lưu ý bộ nhớ:** `BodyHandlers.ofString()` đọc toàn body thành String. Nếu upstream có thể trả error body rất lớn, đặt size/response limit hoặc dùng bounded subscriber/streaming handler để tránh OOM. Không log raw error body có thể chứa PII/token.

## 10. Timeout: chuyển giá trị không đồng nghĩa giữ semantics

Đây là điểm có khả năng gây regression cao nhất.

| Legacy `HttpURLConnection` | JDK HttpClient | Khác biệt |
| --- | --- | --- |
| `setConnectTimeout(1_000)` | `connectTimeout(Duration.ofSeconds(1))` | Áp dụng khi mở connection mới; connection reuse không cần connect |
| `setReadTimeout(2_000)` | Không có `setReadTimeout` tương đương trên `HttpRequest` | Legacy thường giới hạn blocking socket read; new request timeout có semantics khác |
| Không có total deadline rõ ràng | `HttpRequest.Builder.timeout(Duration)` | Giới hạn request theo JDK API, không tự bảo vệ mọi downstream processing |
| Tự dùng executor/future timeout | `sendAsync` + application deadline | Cancellation/transport cleanup là vấn đề riêng |
| File stream đọc lâu | `BodyHandlers.ofInputStream()` + deadline riêng cho đọc body | `send()` có thể trả trước khi body hoàn tất |
| Retry mỗi attempt timeout | Deadline tổng và remaining budget | Không reset tổng deadline sau mỗi retry |

Ví dụ:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
~~~

**Không diễn giải là “connect 1 giây + read 3 giây”.** Request timeout của JDK không phải một bản sao của `setReadTimeout(3000)` được reset mỗi khi có byte mới. Khi có streaming response hoặc callback xử lý dữ liệu, cần thêm overall deadline rõ ràng bên ngoài.

### Khi HttpClient tái sử dụng connection

`connectTimeout` có thể không được áp dụng vì không mở TCP connection mới. Một request tới connection stale có thể thất bại ở write/receive. Do đó cần test connection reuse, idle eviction, gateway idle timeout và retries phù hợp, không chỉ test cold TCP connect.

### Ví dụ deadline tổng có retry

~~~text
Overall operation budget: 4 s
  attempt 1 connect+response: 1.5 s -> timeout
  backoff:                     0.4 s
  remaining:                   2.1 s
  attempt 2 must finish within remaining budget
~~~

Nếu `Retry-After` từ server yêu cầu 30 giây nhưng remaining budget chỉ 2.1 giây, dừng operation hoặc trả failure theo policy; không ngủ 30 giây rồi vượt deadline.

## 11. Transport exception khác HTTP status exception

Một bảng phân loại khi migration:

| Lỗi | JDK HttpClient thường gặp | Xử lý |
| --- | --- | --- |
| DNS không resolve | `UnknownHostException` hoặc IOException cause | Chẩn đoán resolver/host |
| TCP refused | `ConnectException` hoặc wrapper IOException | Không coi là HTTP status |
| Connect timeout | `HttpConnectTimeoutException` | Phân biệt với response timeout |
| Request/response timeout | `HttpTimeoutException` | Kiểm tra request vs overall deadline |
| TLS cert/handshake | `SSLHandshakeException` hoặc IOException wrapper | Fail closed; kiểm tra trust/SAN/mTLS |
| Socket reset/EOF | `IOException`/cause cụ thể | Xác minh phase và partial response |
| HTTP 429/503 | `HttpResponse` với status 429/503 | Map status; `send` không tự throw |
| JSON parse lỗi | Codec exception riêng ngoài `send` | Schema/contract failure |
| Caller interrupt | `InterruptedException` từ `send` | Truyền ra hoặc restore interrupt khi wrap |
| Async failure | `CompletionException`/`ExecutionException` | Unwrap cause đúng; giữ interruption/cancel |

`HttpConnectTimeoutException` kế thừa `HttpTimeoutException`. Nếu catch riêng cả hai, **catch subclass trước**.

### Xử lý interruption đúng

~~~java
public String fetchAndWrap(
        HttpClient client, HttpRequest request) {

    try {
        return client.send(
                request, HttpResponse.BodyHandlers.ofString()).body();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Caller interrupted HTTP request", interrupted);
    } catch (IOException failure) {
        throw new IllegalStateException(
                "HTTP transport failed", failure);
    }
}
~~~

Nếu method của bạn có thể `throws InterruptedException`, truyền thẳng cho caller thường rõ hơn. Khi chuyển từ blocking code cũ, đừng `catch (Exception)` rồi biến interrupt thành success/fallback; nó phá cancellation và graceful shutdown.

## 12. Redirect: default mới có thể khác hành vi cũ

`HttpURLConnection` có cơ chế follow redirect tùy cấu hình, method và protocol. `HttpClient` mặc định dùng `HttpClient.Redirect.NEVER` nếu không thiết lập policy khác. Đây là **khác biệt hành vi cần kiểm thử**, nhất là khi legacy dựa vào `setInstanceFollowRedirects(true)`.

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

| Redirect policy | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `NEVER` | Trả response 3xx cho application xử lý | Cần xử lý Location nếu contract yêu cầu |
| `NORMAL` | Theo redirect nhưng không downgrade HTTPS → HTTP | Có thể đổi method/body hoặc destination |
| `ALWAYS` | Có thể follow cả HTTPS → HTTP | Có thể lộ nội dung/credential nếu dùng sai |

Test riêng các nhóm 301/302/303/307/308, đặc biệt **POST/PUT với body**. 303 có semantics chuyển sang GET; 307/308 yêu cầu giữ method. Không mặc định mọi client xử lý 301/302 giống hệt nhau. Với redirect khác host, kiểm tra authorization/cookies không bị forward tới destination ngoài allowlist; không bật `ALWAYS` chỉ để sửa lỗi 3xx.

## 13. Authentication: phân biệt Bearer, Basic, proxy và cookies

Bearer token thường nên được gắn **theo request**:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Authorization", "Bearer " + accessToken)
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

`accessToken` do token provider cung cấp cho đúng caller/partner/scope. Không lưu token theo user vào mutable field của singleton client, không ghi Authorization vào log hay metric labels.

### Basic/Digest challenge và Authenticator

`HttpClient.Builder.authenticator(...)` phục vụ authentication challenge theo Java HTTP client API. Một ví dụ **proxy authentication**:

~~~java
import java.net.Authenticator;
import java.net.PasswordAuthentication;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;

Authenticator proxyAuth = new Authenticator() {
    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() != RequestorType.PROXY
                || !"proxy.internal.example".equalsIgnoreCase(
                        getRequestingHost())) {
            return null;
        }
        // Demo: production dùng secret provider/rotation có kiểm soát.
        String user = System.getenv("HTTP_PROXY_USER");
        String pass = System.getenv("HTTP_PROXY_PASSWORD");
        if (user == null || pass == null) return null;
        return new PasswordAuthentication(user, pass.toCharArray());
    }
};

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .authenticator(proxyAuth)
        .build();
~~~

Không dùng `Authenticator` để thay thế OAuth2 bearer flow. Không dùng cùng credential rộng cho mọi host; giới hạn partner/proxy, method và trust boundary. Credential nên đến từ secret store được quản lý, không hard-code vào code hoặc file tests.

## 14. Proxy và DNS: so đúng network path

Legacy có thể dùng `openConnection(Proxy)`, proxy system properties hoặc `ProxySelector.getDefault()`. HttpClient mới có thể dùng `.proxy(...)` với `ProxySelector`. **Không mặc định cấu hình và bypass list sẽ được giữ nguyên** khi đổi API.

~~~java
HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

`ProxySelector.of` dùng proxy được chỉ định; muốn NO_PROXY/bypass theo host phải viết hoặc cấu hình selector phù hợp, rồi kiểm thử. Các kịch bản cần cover: HTTP proxy vs HTTPS CONNECT, 407 proxy auth, DNS ở proxy hay client, `http.nonProxyHosts`, IPv4/IPv6, split-horizon DNS, service mesh, cross-host redirect.

Curl trên laptop không chứng minh client trong Pod cùng DNS/proxy/TLS path. Đối chiếu từ cùng Pod/VM/namespace khi có quyền, với synthetic endpoint và không in proxy password.

## 15. TLS và mTLS: giữ nguyên mức xác minh

`HttpsURLConnection` cũ có thể dùng một SSLSocketFactory/truststore riêng. JDK HttpClient dùng `SSLContext` ở cấp builder:

~~~java
import java.net.http.HttpClient;
import javax.net.ssl.SSLContext;

SSLContext approvedTls = secureTlsProvider.sslContext();
HttpClient client = HttpClient.newBuilder()
        .sslContext(approvedTls)
        .build();
~~~

`secureTlsProvider` là thành phần ứng dụng lấy trust material/client certificate từ cấu hình được phê duyệt; ví dụ này cố tình không tự tạo TrustManager nguy hiểm. Nếu cần mTLS, SSLContext chứa key managers cho client certificate và trust managers xác minh server certificate, đúng partner.

- Giữ hostname verification, CA trust, SNI, client certificate và TLS policy.
- Không dùng trust-all manager, không disable hostname verification và không chấp nhận `--insecure` làm mitigation production.
- Nếu ứng dụng từng kết nối qua proxy TLS inspection, so truststore JVM với CA chain thực.
- Khi certificate rotation, **connection cũ có thể còn TLS session cũ**; đổi file keystore không tự cập nhật socket đang mở.
- Nếu phải tạo SSLContext/client mới, chuyển traffic có kiểm soát, drain requests cũ và release resources ở đúng owner.

### Kiểm tra HTTP version sau TLS/ALPN

~~~java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
System.out.println("Negotiated protocol: " + response.version());
~~~

`HttpClient` có thể ưu tiên HTTP/2, nhưng server/proxy có thể chọn HTTP/1.1. Không suy protocol chỉ từ builder. Khi chuyển đổi lần đầu, cân nhắc chốt HTTP/1.1 để cô lập behavior change, sau đó đo HTTP/2 riêng.

## 16. Cookies và HTTP cache không được suy diễn là tự động tương đương

Nếu legacy phụ thuộc `CookieHandler`, `CookieManager` hoặc `ResponseCache`, phải kiểm kê và kiểm thử. Không mặc định HttpClient mới sẽ chia sẻ cùng cookies hoặc tự lưu HTTP cache như browser.

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;

CookieManager cookies =
        new CookieManager(null, CookiePolicy.ACCEPT_NONE);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .build();
~~~

Ví dụ này **không nhận cookies**. Nếu service thật dùng session cookies, cân nhắc `CookiePolicy.ACCEPT_ORIGINAL_SERVER` với cookie manager đúng scope và retention; không dùng chung session cookies giữa tenants hoặc partners. Với caching, chuyển logic ETag/If-None-Match/Cache-Control theo contract, tránh coi `setUseCaches` của legacy và JDK HttpClient là một mapping tự động.

## 17. Header/charset: chỉ giữ application headers, không ép transport framing

| Header | Cần làm gì khi migration? |
| --- | --- |
| `Accept` | Giữ media type đúng contract |
| `Content-Type` | Giữ charset và payload type |
| `Authorization` | Đúng per-request scope, không log |
| `User-Agent` | Nếu upstream yêu cầu cụ thể, đặt explicit |
| `Idempotency-Key` | Dùng một key ổn định cho cùng operation |
| `Accept-Encoding` | Chỉ quảng bá encoding thực sự xử lý |
| `Cookie` | Dùng cookie manager đúng trust boundary |
| `X-Correlation-ID` | Propagate theo policy, không metric tag |
| `Host` | Để client quản lý authority, tránh override |
| `Content-Length` | Để BodyPublisher/transport tự quyết định |
| `Transfer-Encoding` | Không ép chunked từ H1 sang H2 |
| `Connection` | Không copy keep-alive/close H1 sang H2 |

HTTP header names không phân biệt chữ hoa/thường theo semantics; một key có thể có nhiều values.

~~~java
response.headers().firstValue("Content-Type")
        .ifPresent(value -> {
            // Validate media type/charset trước khi parse.
        });
~~~

Đừng mặc định upstream dùng UTF-8 nếu hợp đồng có legacy charset. Với JSON UTF-8 phổ biến, `BodyHandlers.ofString(StandardCharsets.UTF_8)` phù hợp, nhưng binary response phải dùng byte/stream handler.

## 18. Download streaming: khác với đọc String

`BodyHandlers.ofInputStream()` có thể trả response sau headers, **trước khi body đọc xong**:

~~~java
import java.io.InputStream;
import java.io.OutputStream;

public static void streamDownload(
        HttpClient client,
        HttpRequest request,
        OutputStream destination)
        throws IOException, InterruptedException {

    HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Download HTTP " + response.statusCode());
        }
        body.transferTo(destination);
    }
}
~~~

Mã minh họa **chưa** có body size limit, overall read deadline, checksum, temp file hoặc output cleanup. Với file/artifact production:

~~~text
HTTP response
    |
    v
Stream -> temporary file + running SHA-256/byte counter
    |
    v
Read full body / EOF and close InputStream
    |
    v
Compare actual length + trusted digest
    |
   +----------------+
   |                |
  match             mismatch/error/cancel
   |                |
   v                v
Atomic publish     Delete temp, log safe error
~~~

Không publish file chỉ vì đã nhận HTTP 200 headers. Connection reset có thể xảy ra khi đã ghi 90% body. Với HTTP response không có declared length, cần expected size/checksum/record count riêng của application để biết dữ liệu hoàn chỉnh.

### BodyHandlers.ofFile()

~~~java
HttpResponse<java.nio.file.Path> response = client.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));
~~~

JDK có thể ghi file tạm trước khi `send` hoàn tất; khi I/O fail, file tạm có thể còn dữ liệu một phần. Không ghi thẳng ra đường dẫn public, và verify status/length/digest trước khi chuyển sang final location.

### Timeout đọc stream

`HttpRequest.timeout` không nên được coi là bảo đảm deadline cho toàn bộ thời gian ứng dụng đọc InputStream **sau** `send()`. Cần application-level deadline và cancellation/close đúng; một slow-drip server có thể gửi từng byte trước khi idle timeout kích hoạt mà vẫn kéo dài nhiều phút.

## 19. Upload streaming và BodyPublisher repeatability

Chọn BodyPublisher theo đặc điểm payload:

| Publisher | Tình huống | Lưu ý |
| --- | --- | --- |
| `noBody()` | GET/HEAD không body | Không tự tạo body |
| `ofString(text, charset)` | Text/JSON nhỏ | Encoding và Content-Type |
| `ofByteArray(bytes)` | Binary/JSON nhỏ | Dùng bộ nhớ theo payload |
| `ofFile(path)` | File trên disk | File phải không đổi khi gửi |
| `ofInputStream(supplier)` | Stream do supplier cấp | Supplier phải tạo stream hợp lệ; replay có điều kiện |
| `fromPublisher(...)` | Backpressure/stream tùy chỉnh | Publisher lifecycle/cancellation cần test |

~~~java
import java.nio.file.Path;

Path file = Path.of("/safe/staging/upload.bin");

HttpRequest upload = HttpRequest.newBuilder(
        URI.create("https://files.partner.example/v1/upload"))
        .timeout(Duration.ofSeconds(20))
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(file))
        .build();
~~~

Không đọc nguyên file nhiều GB thành byte[] chỉ để đơn giản hóa migration. Nhưng tránh cho caller cung cấp arbitrary file path; giới hạn size, quyền truy cập, checksum, snapshot và upload protocol.

**Không dùng `BodyPublishers.ofInputStream(() -> sameInputStream)` cho retry**: InputStream đã đọc/đóng không thể phát lại. Retry/redirect yêu cầu body repeatable và idempotency; nhiều POST mutation phải reconciliation thay vì replay.

## 20. sendAsync: không chỉ là send() chạy trên thread khác

Legacy blocking code đôi khi được bọc bằng `CompletableFuture.supplyAsync`. HttpClient có async API thực:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public CompletableFuture<String> fetchAsync(
        HttpClient client, HttpRequest request) {

    return client.sendAsync(request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
            .thenApply(response -> {
                if (response.statusCode() / 100 != 2) {
                    throw new CompletionException(
                            new PartnerHttpException(
                                    response.statusCode(),
                                    "UPSTREAM_HTTP_ERROR"));
                }
                return response.body();
            });
}
~~~

`sendAsync` tạo HTTP operation không blocking caller thread như `send()`, nhưng callback `thenApply` có thể chạy trên thread hoàn tất stage. Không thực hiện blocking JDBC/file I/O, CPU-intensive JSON parsing hoặc vô hạn retries trên callback thread; dùng `thenApplyAsync(..., boundedExecutor)` nếu cần tách xử lý và có bounded queue.

~~~java
CompletableFuture<String> mapped =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString())
              .thenApplyAsync(response -> response.body(),
                      boundedExecutor);
~~~

`boundedExecutor` do application quản lý, phải shutdown. Không tạo executor per request.

### Cancellation và timeout của future

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());

future.cancel(true); // Best effort; không đảm bảo server chưa xử lý.
~~~

`orTimeout` có thể hoàn thành future theo timeout nhưng không tự chứng minh socket/stream đã được hủy. **Cancel future sinh từ `thenApply` cũng không bảo đảm tự lan ngược để cancel root future**; nếu cần điều đó, thiết kế explicit propagation và test. Với mutation, hủy client-side không có nghĩa transaction server rollback.

## 21. Retry: chỉ có một chủ sở hữu và một deadline tổng

JDK HttpClient có thể có recovery ở một số transport conditions tùy JDK/runtime, nhưng application **không nên mặc định nó tự retry HTTP 429/503 đúng business policy**.

~~~text
Caller
  |
  +--> Overall deadline 4s
           |
           +--> Attempt 1 (JDK HttpClient)
           |
           +--> Backoff nếu transient + operation safe
           |
           +--> Attempt 2 nếu remaining budget đủ
           |
           +--> Domain result hoặc error
~~~

| Case | Chính sách tham khảo |
| --- | --- |
| GET 503/502 | Có thể retry bounded, jitter |
| GET 429 | Tôn trọng Retry-After và remaining deadline |
| GET connect timeout | Có thể retry nếu an toàn và còn budget |
| POST payment mất response | Không replay mù; idempotency/reconciliation |
| Upload stream reset | Chỉ retry nếu body/offset/checksum repeatable |
| TLS validation error | Không retry dày; sửa trust/cert |
| Invalid JSON/schema | Không retry vô hạn |
| Caller cancellation | Không tạo attempts tiếp theo |

Chọn một retry owner ở adapter/app boundary; tránh thêm retry ở gateway, HTTP client, Spring và business loop cùng lúc gây amplification. Metrics phân biệt số attempts với overall operation, không gắn request IDs/URL động thành tags.

## 22. Lifecycle: singleton HttpClient, request riêng, body có chủ sở hữu

Một anti-pattern khi migration:

~~~java
// Sai: tạo HttpClient mới trong mọi request.
public String call(URI uri) throws Exception {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest req = HttpRequest.newBuilder(uri).GET().build();
    return client.send(
            req, HttpResponse.BodyHandlers.ofString()).body();
}
~~~

Nên tạo client trong application startup và chia sẻ:

~~~java
public static HttpClient catalogTransport() {
    return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
}
~~~

Quyền sở hữu:

- `HttpClient`: ứng dụng/dependency client manager.
- `HttpRequest.Builder`: cục bộ mỗi request; không chia sẻ mutable builder.
- `HttpResponse<InputStream>`: caller đọc/đóng stream.
- `ExecutorService` tùy chỉnh: application owner shutdown.
- `SSLContext`, proxy, authenticator, CookieManager: quản lý theo trust boundary.
- Temp files: operation owner xóa khi fail/cancel.
- Retry/bulkhead: application owner và deadline end-to-end.

**Java 11/17 vs 21+:** Java 17 `HttpClient` chưa có public `close()/shutdown()` như JDK 21. Với Java 21+, có `close`, `shutdown`, `shutdownNow`, `awaitTermination`; test shutdown với in-flight/body streams trước khi thêm destroy callback. Không copy lifecycle Java 21 vào module build Java 17 và không đóng shared client trong từng request.

## 23. Spring RestClient có thể dùng lại JDK transport

Nếu ứng dụng dùng Spring Framework 6+ (Java 17+), bạn không nhất thiết phải tự viết `HttpRequest` mọi nơi. Có thể di chuyển legacy `HttpURLConnection` sang `JdkClientHttpRequestFactory` và giữ facade `RestClient` với codec, observation, interceptor của Spring:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class CatalogClientConfiguration {

    @Bean
    HttpClient catalogJdkHttpClient() {
        return HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    RestClient catalogRestClient(
            RestClient.Builder builder, HttpClient catalogJdkHttpClient) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .requestFactory(
                        new JdkClientHttpRequestFactory(catalogJdkHttpClient))
                .build();
    }
}
~~~

Ở đây `RestClient.Builder` giả định được Spring Boot cung cấp và auto-configure. Tạo named client bean riêng cho mỗi partner nếu base URL, TLS, auth, timeout, quota hoặc isolation khác nhau. Không tái sử dụng một builder mutable trong nhiều request/threads; client sau build được dùng lại.

### Điều cần xác minh

- Spring Boot customizers/ObservationRegistry có được áp dụng không?
- Thời gian HTTP exchange và body decode có ý nghĩa như trước không?
- `RestClient.retrieve()` mặc định chuyển nhiều 4xx/5xx thành exceptions; behavior **khác** JDK `HttpClient.send()` thuần, vốn trả `HttpResponse` trên status lỗi.
- Nếu ứng dụng vốn dùng RestTemplate, vẫn có thể dùng `JdkClientHttpRequestFactory` cho RestTemplate thay vì đổi đồng thời tầng facade và transport.
- `JdkClientHttpRequestFactory` không có cùng cấu hình pooling/response timeout như Apache HttpComponents factory; đọc docs và test với connector thực.
- Spring WebClient reactive dùng `ClientHttpConnector` phù hợp (thường Reactor Netty), không gắn trực tiếp một blocking `ClientHttpRequestFactory` vào WebClient.

**Tách hai loại migration:** (A) từ HttpURLConnection trực tiếp sang java.net.http thuần; (B) từ legacy Spring request factory sang JDK transport trong Spring. Hai loại có API và error mapping khác nhau; đừng trộn lại khi xây test baseline.

## 24. Đặt interface chung để đổi transport mà không đổi business code

Thay vì gọi network trực tiếp trong controller/business service, định nghĩa một interface ổn định:

~~~java
public interface CatalogGateway {
    ProductDetails getProduct(String productId)
            throws CatalogAccessException;
}

public record ProductDetails(String id, String name, long priceInCents) {}

public class CatalogAccessException extends RuntimeException {
    public CatalogAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Hai adapter:

~~~text
Business Service
       |
       v
CatalogGateway
  +----+----+
  |         |
Legacy      Modern
URLConnection  JDK HttpClient
  |         |
  +----+----+
       |
   Same partner
~~~

Trong thời gian rollout, một switcher có thể chọn implementation:

~~~java
import java.util.function.BooleanSupplier;

public final class SwitchingCatalogGateway implements CatalogGateway {

    private final CatalogGateway legacy;
    private final CatalogGateway modern;
    private final BooleanSupplier useModern;

    public SwitchingCatalogGateway(
            CatalogGateway legacy,
            CatalogGateway modern,
            BooleanSupplier useModern) {
        this.legacy = legacy;
        this.modern = modern;
        this.useModern = useModern;
    }

    @Override
    public ProductDetails getProduct(String productId) {
        return useModern.getAsBoolean()
                ? modern.getProduct(productId)
                : legacy.getProduct(productId);
    }
}
~~~

Một feature flag nên có owner, audit, rollback mechanism và ổn định theo request/operation. Không thay đổi runtime SSLContext, global proxy hoặc pooled client theo từng request để “bật/tắt migration”.

### Shadow traffic cần giới hạn

Có thể so sánh kết quả old/new adapter trên endpoint GET **read-only, được phép** bằng synthetic data và giới hạn tải. Không shadow POST payment, creation, order mutation hoặc API tính phí mỗi lần gọi. Không tạo hai request tới partner khi production đang chịu 429/503, và không lưu raw PII khi diff responses. Với các dữ liệu thay đổi nhanh, cần chú ý response divergence tự nhiên chứ không phải lỗi migration.

## 25. JUnit contract test với JDK HttpServer cục bộ

`com.sun.net.httpserver.HttpServer` là test server HTTP/1.1 có sẵn trong JDK module `jdk.httpserver`. Nó phù hợp để kiểm tra request method, headers, response status/body với cổng loopback động; **không dùng để chứng minh HTTP/2 hoặc TLS/ALPN**.

Ví dụ JUnit Jupiter 5, Java 17:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class JdkClientContractTest {

    @Test
    void http404StillHasStatusAndErrorBody() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items", exchange -> {
            byte[] bytes = "{\"code\":\"NOT_FOUND\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            try {
                exchange.sendResponseHeaders(404, bytes.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(bytes);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort()
                    + "/v1/items");

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(1))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            assertEquals(404, response.statusCode());
            assertTrue(response.body().contains("NOT_FOUND"));
            assertEquals(HttpClient.Version.HTTP_1_1, response.version());
        } finally {
            server.stop(0);
        }
    }
}
~~~

Điểm kiểm tra chính:

- Client nhận **HTTP 404 response bình thường**; không tự throw như legacy `getInputStream()`.
- Response error body vẫn đọc được bằng BodyHandler đã chọn.
- Cổng động tránh xung đột CI; server được stop dù assertion fail.
- HTTP/1.1 được chốt ở cả client và fixture.
- Không gọi Internet, không cần token/test secret thật.

### Khi dùng Java module path

Nếu dự án có `module-info.java` hoặc test runner giới hạn module graph, module `jdk.httpserver` phải được resolve theo cấu hình build/test phù hợp. Không dùng test fixture này làm HTTP server production.

### Test POST tương đương method/body/header

Ngoài test status, một test POST nên ghi nhận ở server:

~~~java
// Trong handler của HttpServer test fixture:
String method = exchange.getRequestMethod();
String contentType =
        exchange.getRequestHeaders().getFirst("Content-Type");
byte[] body = exchange.getRequestBody().readAllBytes();

// Assertion từ test thread dùng AtomicReference/BlockingQueue
// để nhận snapshot của method, Content-Type, body bytes.
~~~

So sánh **bytes** thay vì chỉ so đối tượng Java đã deserialize: khác biệt dấu xuống dòng, charset, number formatting hay escaping có thể phá chữ ký request hoặc contract downstream. Test cũng cần kiểm tra request body chỉ được gửi một lần khi retry/redirect disabled.

## 26. Test lỗi mạng trước khi bật traffic thật

Dùng WireMock/MockWebServer hoặc local raw TCP fixture trong test suite. Một test chỉ mock `send()` trả HTTP 500 không kiểm tra network.

| Kịch bản | Fixture | Kỳ vọng ở adapter mới |
| --- | --- | --- |
| GET 200 | Local HTTP server | Result giống legacy |
| GET 204 | No-body response | Không parse JSON rỗng |
| GET 404 có body | Local HTTP server | Map domain not found, giữ status |
| GET 429 Retry-After | Stub headers | Tôn trọng budget, không retry quá deadline |
| GET 503 | Stub responses | Retry bounded nếu policy cho |
| POST 201 | Capture method/body | Đúng bytes, headers, một effect |
| POST mất response sau commit | Reset after request | Không duplicate mutation |
| 301/302/303 | Redirect test server | Method/Location policy giống mục tiêu |
| 307/308 | Redirect test server | Replay body chỉ khi an toàn |
| Connection refused | Unused loopback port | Transport error, không coi HTTP 500 |
| Connect timeout | Controlled network blackhole | Connect deadline, không dùng IP tùy ý |
| Slow response headers | Server accept rồi delay | Request deadline |
| Slow-drip body | Chunks nhỏ đều đặn | Overall deadline và cancellation |
| Body cắt theo Content-Length | Raw TCP | Integrity failure, không publish |
| Gzip/charset | Stub response | Decode đúng hoặc fail rõ |
| TLS CA invalid | Local TLS test cert | Fail closed |
| mTLS cert rotated | Test certificates | New context/connection policy |
| Proxy 407 | Local proxy fixture | Không nhầm origin 401 |
| HTTP/2 fallback | TLS ALPN test server | `HttpResponse.version()` đúng |
| 100 concurrent calls | Load fixture | Shared client không lẫn headers/tokens |
| Cancel download | Streaming fixture | Stream đóng, no new attempts |
| Shutdown | Context/test teardown | Không còn unmanaged executors/file handles |

**Không cố tạo connect timeout** bằng địa chỉ “không có host” trên Internet; VPN/firewall có thể trả refused/unreachable rất nhanh. Dùng network harness có controlled drop hoặc chỉ test connect timeout configuration riêng.

### Assertions có giá trị hơn exception message

Test nên assert: domain error category, có HTTP status hay không, attempts count, elapsed deadline, body completeness, resource release, authorization không leak. Exception string “Connection reset by peer” thay đổi theo JDK/OS/connector nên không bền. Nếu test cần một specific JDK exception, pin runtime/version và ghi rõ phạm vi.

## 27. So sánh hành vi old/new theo từng dimension

Trước khi canary, hoàn thành bảng đối chiếu:

| Dimension | Legacy expected | Modern expected | Đã kiểm thử? |
| --- | --- | --- | --- |
| GET path/query encoding | URI request thật | Cùng URI request thật | ☐ |
| POST method/body bytes | Fixed-length/chunked | BodyPublisher tương đương | ☐ |
| Accept/Content-Type | Giá trị đúng | Giá trị đúng | ☐ |
| Bearer/Basic/proxy auth | Đúng scope | Đúng scope | ☐ |
| Cookie behavior | Có/không như contract | Giữ có/không đúng | ☐ |
| Redirect | Theo policy đã biết | Chốt explicit | ☐ |
| Status 2xx | Domain success | Cùng business result | ☐ |
| Status 3xx | Follow hoặc return | Cùng decision | ☐ |
| Status 4xx/5xx | Error stream mapping | HttpResponse mapping | ☐ |
| Timeout | Connect/read semantics | Deadline policy rõ | ☐ |
| DNS/Proxy | Cùng egress path | Cùng egress path | ☐ |
| TLS/mTLS | Truststore/cert đúng | SSLContext đúng | ☐ |
| Response body | Decode/stream | BodyHandler đúng | ☐ |
| Retry | Attempts/budget | Không nhân attempts | ☐ |
| Cancellation | Close streams | Cancel/close response |
| Connection reuse | Keep-alive nếu có | Shared client |
| HTTP protocol | H1 baseline | H1 trước, H2 tùy phase |
| Logging/metrics | Safe operation tags | Không raw URL/token |
| Error contract | Exception types | Domain mapping ổn định |
| Resource cleanup | Streams/connection | Streams/future/executor |

Bảng là **mẫu kiểm tra**, không tự động có “same semantics” giữa hai thư viện. Những chỗ khác biệt được chấp nhận phải có lý do, test và owner phê duyệt.

## 28. Triển khai có kiểm soát: baseline, canary, rollback

Lộ trình tham khảo:

~~~text
1. Inventory tất cả outbound calls
             |
             v
2. Record legacy behavior + tests
             |
             v
3. Implement ModernGateway behind interface
             |
             v
4. Local contract + network fault tests
             |
             v
5. Staging với đúng proxy/TLS/upstream contract
             |
             v
6. Canary 1% traffic, idempotent/safe operations trước
             |
             v
7. Compare errors, p95/p99, bytes, business outcomes
             |
             v
8. Gradually raise traffic OR rollback
             |
             v
9. Remove legacy code sau ổn định + ownership review
~~~

Phần trăm canary chỉ minh họa; hãy điều chỉnh theo traffic volume, SLO, release policy và mức nguy hiểm của operation. Với payment/side effect, ưu tiên test đầy đủ và canary có kiểm soát riêng.

### Metrics cần so trước/sau

- Total operation success/error rate theo dependency và operation.
- HTTP status 2xx/3xx/4xx/5xx và transport error categories riêng.
- p50/p95/p99 latency end-to-end, phân biệt time-to-headers và body completion.
- Connect/response/overall timeouts, cancellation và retry attempts.
- Active connections/pool pending (nếu connector expose), số in-flight calls.
- Bytes sent/received, file checksum/length mismatches.
- TLS/hostname/auth failures và proxy 407.
- Negotiated protocol H1/H2, fallback percentage.
- JVM heap/direct memory, CPU, threads, GC và open sockets.

JDK HttpClient không expose cùng bộ public pool metrics như Reactor Netty; phối hợp app counters, JFR, OS sockets và upstream logs. **Không kết luận không có pool chỉ vì không thấy meter**.

### Đặt rollback triggers

Ví dụ: migration được rollback nếu trong cùng workload/region, tỷ lệ lỗi tăng vượt error budget, p99 vi phạm SLO, xuất hiện xác thực chéo tenant, mất file integrity hoặc duplicate side effects. Rollback phải đưa traffic về legacy **mà không tạo thêm request đồng thời** và không phá những operations đang in flight. Giữ config/secret compatibility trong thời gian canary.

### Sự cố dữ liệu ưu tiên hơn throughput

Nếu new client nhanh hơn 10% nhưng đôi khi ghi file cắt cụt hoặc replay POST, rollback và điều tra integrity trước. Performance không bù được sai lệch nghiệp vụ.

## 29. Observability tối thiểu sau migration

Một event an toàn:

~~~json
{
  "event": "partner_http_attempt",
  "dependency": "catalog",
  "operation": "product.lookup",
  "uriTemplate": "/v1/products/{productId}",
  "method": "GET",
  "attempt": 1,
  "httpStatus": 503,
  "errorCategory": "UPSTREAM_UNAVAILABLE",
  "elapsedMs": 219,
  "protocol": "HTTP_1_1",
  "clientVariant": "jdk",
  "traceId": "synthetic-trace-id"
}
~~~

`clientVariant` có tập hữu hạn `legacy|jdk` trong giai đoạn rollout; không gắn user ID, product ID, URL thực, error message hoặc trace ID vào metric tags. `traceId` chỉ dùng trong log/trace được phân quyền. Không in `Authorization`, signed query, raw error response hoặc token tới log chung.

### Instrumentation thủ công

`java.net.http.HttpClient` không tự bảo đảm cùng metrics/trace spans của Spring WebClient/RestClient. Với JDK thuần, bọc adapter bằng Micrometer Observation/OpenTelemetry instrumentation được chọn, giữ route template/operation catalog hữu hạn.

Các mốc quan trọng:

~~~text
T0 start overall operation
  |
  +--- T1 begin HTTP attempt
  |       |
  |       +--- T2 response headers available
  |       |
  |       +--- T3 response body complete
  |       |
  |       +--- T4 decode/validate complete
  |
  +--- retry backoff if necessary
  |
T_end domain result
~~~

Đừng đo latency chỉ quanh `send()` khi dùng `BodyHandlers.ofInputStream()`: body có thể đang tải sau khi `send` trả response. Nếu đã có Spring Observation, tránh tự tạo timer trùng mà không phân biệt semantic boundary.

## 30. Những anti-pattern khi chuyển đổi

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tạo `HttpClient.newHttpClient()` mỗi request | Mất reuse, dư tài nguyên | Singleton/shared client |
| Tưởng `send()` throw khi HTTP 404/500 | Map business error sai | Kiểm tra statusCode |
| Sao chép `setReadTimeout` thành `request.timeout` và coi như tương đương | Truncated stream/slow drip vượt deadline | Test read phase và overall |
| Không đóng `ofInputStream` body | Giữ connection/pool | try-with-resources |
| Đọc file lớn bằng `ofString`/`ofByteArray` | OOM | Streaming, max bytes, temp file |
| Copy `Content-Length/Transfer-Encoding` bằng tay | Framing/protocol lỗi | Để BodyPublisher xử lý |
| Nối path ID vào URI raw | Sai encoding/SSRF | Segment encoding và allowlist host |
| Tin redirect defaults giống nhau | 3xx regression hoặc credential leak | Explicit Redirect policy |
| Bật `Redirect.ALWAYS` cho mọi partner | HTTPS downgrade/cross-host risk | NEVER/NORMAL với policy |
| Dùng trust-all SSLContext | MITM risk | Truststore/SAN/mTLS chuẩn |
| Gắn user token vào global client state | Cross-user credential leak | Per-request header |
| Dùng một CookieManager cho mọi tenant | Session leak | Scope/isolation |
| Dùng body InputStream một lần cho retry | Không replay được | Repeatable body/contract |
| Retry POST sau response unknown | Double side effect | Idempotency/reconciliation |
| Dùng `sendAsync` rồi `join()` ngay | Vẫn block caller, thêm phức tạp | Giữ async pipeline hoặc dùng send |
| Callback async làm blocking I/O | Thread starvation | Bounded executor/async API |
| Cancel derived future và tưởng root tự cancel | Transport có thể còn chạy | Explicit cancellation propagation |
| Gọi `client.close()` trong Java 17 | Không compile | Version-specific lifecycle |
| Đóng shared client mỗi response | Hỏng các callers khác | Owner quản lý client |
| Thay H1 sang H2 cùng lúc với library | Khó phân biệt root cause | Chốt H1 trước, đo H2 riêng |
| Dùng mock method chỉ trả 200 | Bỏ sót timeout/TLS/body truncation | Local HTTP + TLS/raw socket tests |
| Shadow POST mutation trong production | Double side effect | Chỉ mirror GET an toàn |
| Log full URL/headers | Rò credentials/PII | URI template + safe categories |

## 31. Checklist sẵn sàng chuyển đổi

- [ ] Module chạy JDK 11+; source/target release phù hợp runtime và Spring version.
- [ ] Có danh sách operations, URL templates, methods, headers và body contracts.
- [ ] Có baseline behavior của legacy: status, redirects, timeouts, TLS, proxy, cookies.
- [ ] `HttpClient` được tạo một lần theo trust boundary, không per request.
- [ ] `HttpRequest.Builder` không bị chia sẻ mutable state giữa callers.
- [ ] Path segments và query values được encode/validate đúng contract.
- [ ] `HttpResponse.statusCode()` được map sang cùng domain outcome.
- [ ] Không đọc error/response body lớn không giới hạn vào RAM.
- [ ] Có connect timeout và request/overall deadline phù hợp streaming/retry.
- [ ] Interrupt/cancellation được giữ, không bị nuốt.
- [ ] HTTP/2 được bật có chủ đích và negotiated version được xác minh.
- [ ] Redirect có policy explicit, không downgrade/cross-host credential leak.
- [ ] Authorization, proxy auth, mTLS và cookies giữ đúng scope.
- [ ] Request body repeatability/idempotency được kiểm tra trước retry.
- [ ] Download dùng temp file, expected size/checksum và cleanup.
- [ ] Executor/SSLContext/client/response stream có resource owner.
- [ ] Có contract tests và fault tests cho HTTP status/network/partial body.
- [ ] Có canary/feature flag và rollback triggers định lượng.
- [ ] Metrics/log/traces dùng URI template, không chứa secrets/PII.
- [ ] Không vừa thay transport vừa thay domain JSON schema nếu tránh được.
- [ ] Quy trình remove legacy code chỉ thực hiện sau khi rollout ổn định.

## 32. Bài tập thực hành

**Tình huống:** Một ứng dụng Java 17 dùng `HttpURLConnection` để gọi ba đối tác:

- **Catalog**: GET `/v1/products/{productId}`, có 404 khi sản phẩm không tồn tại.
- **Inventory**: POST `/v1/reservations`, body JSON, từng request có `Idempotency-Key`.
- **Artifacts**: GET `/v1/files/{fileId}`, file lớn có expected SHA-256 từ manifest.

Code legacy hiện có `setConnectTimeout(1000)`, `setReadTimeout(2000)`, tự follow redirect cho GET, đôi khi dùng proxy. Developer đề xuất thay toàn bộ thành `HttpClient.newHttpClient().send(...)` trong mỗi service method và đổi mọi response thành `BodyHandlers.ofString()`.

**Yêu cầu:**

1. Phân tích ít nhất sáu điểm nguy hiểm của đề xuất.
2. Thiết kế một hoặc nhiều shared `HttpClient` với trust boundary rõ ràng.
3. Viết GET Catalog với status 404 được map đúng domain.
4. Viết POST Inventory với đúng Content-Type/UTF-8/Idempotency-Key.
5. Thiết kế download Artifacts dùng InputStream, file tạm, checksum và cleanup.
6. Quyết định redirect policy và kiểm thử 302/307.
7. Giải thích vì sao connect/request timeout mới không tương đương hoàn toàn legacy read timeout.
8. Viết test cho 200, 404, 503, connect refused, slow response và truncated body.
9. Đề xuất cách bật H2 sau khi migration H1 đã ổn định.
10. Thiết kế canary, metrics, rollback và chính sách xử lý POST outcome unknown.

**Hướng giải:** shared clients, per-request immutable requests; `send` trả response cả với HTTP error, nên map status rõ. Giữ method/headers/body bytes; không tự động retry mutation dù request timeout. Artifact phải stream và validate; không publish sau khi chỉ nhận headers 200. Timeout có overall operation budget và body read deadline. TLS/proxy/redirect giữ security policy; kiểm thử với local HTTP/TLS server, không phải partner thật. Canary từng dependency, ưu tiên Catalog GET trước, rồi Inventory với idempotency, Artifacts với integrity metrics; tách H2 enablement thành phase riêng.

## 33. Câu hỏi tự kiểm tra

1. `HttpClient` và `HttpRequest` khác vai trò như thế nào?
2. Vì sao không tạo HttpClient mới cho mỗi request?
3. Java version tối thiểu có `java.net.http` stable là gì?
4. Vì sao `HttpURLConnection.getInputStream()` và `HttpClient.send()` xử lý 404 khác nhau?
5. `BodyHandlers.ofString` có phù hợp file 2 GB không?
6. `BodyHandlers.ofInputStream()` bảo đảm body hoàn chỉnh khi `send` trả chưa?
7. Vì sao `connectTimeout` không áp dụng với connection đã reuse?
8. `setReadTimeout` có mapping một-một sang `HttpRequest.timeout` không?
9. Nếu body cứ gửi một byte mỗi giây, cần loại deadline nào?
10. Default redirect policy của HttpClient mới là gì?
11. Khi nào không nên follow HTTPS → HTTP redirect?
12. `Authenticator` có thay Bearer token provider không?
13. Vì sao không nên dùng một CookieManager cho nhiều tenants?
14. Có nên copy `Transfer-Encoding: chunked` từ H1 sang H2 không?
15. Dùng URLEncoder cho path segment có luôn đúng không?
16. `sendAsync` có bảo đảm mọi callback không blocking không?
17. `future.cancel(true)` có bảo đảm upstream không commit POST chưa?
18. Có thể gọi `HttpClient.close()` trên Java 17 không?
19. Làm thế nào xác minh JDK HttpClient thực sự dùng HTTP/2?
20. Một response 200 nhưng thiếu 80% file có được coi success không?
21. Vì sao nên chốt HTTP/1.1 khi đầu tiên thay API?
22. Có thể shadow POST payment để so client mới/cũ không?
23. Khi nào dùng Spring `JdkClientHttpRequestFactory`?
24. Một migration được coi thành công nếu throughput tăng nhưng duplicate side effects xuất hiện không?

**Đáp án gợi ý:** (1) Client là transport reusable; Request là mô tả immutable của một call. (2) Mất pooling/handshake reuse và lãng phí tài nguyên. (3) Java 11. (4) Legacy input stream thường throw trên 4xx; new send trả response. (5) Không; sẽ buffer vào RAM. (6) Chưa, caller phải đọc/đóng stream. (7) Không mở connection mới. (8) Không. (9) Overall deadline cho toàn body. (10) NEVER. (11) Với credential/TLS downgrade risk. (12) Không. (13) Rò cookies/session. (14) Không, để transport quyết định framing. (15) Không; URL form encoding khác URI path encoding. (16) Không. (17) Không. (18) Không. (19) `HttpResponse.version()` và server/ALPN metrics. (20) Không, phải verify bytes/checksum. (21) Tách protocol change khỏi API change. (22) Không, có nguy cơ side effect nhân đôi. (23) Khi dùng Spring 6+/Java 17+ và muốn JDK transport dưới Spring facade. (24) Không; correctness và data integrity ưu tiên.

## Tài liệu tham khảo

- [Oracle JDK 17 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): builder, send/sendAsync, redirects, proxy, SSLContext và HTTP/2 preference.
- [Oracle JDK 17 — HttpRequest](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.html): request builder, URI, headers, methods và timeout.
- [Oracle JDK 17 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): ofString, ofByteArray, ofFile, ofInputStream.
- [Oracle JDK 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofString, ofFile, ofInputStream và body lifecycle.
- [Oracle JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): close, shutdown và các method termination của JDK mới hơn.
- [Oracle JDK 17 — HttpURLConnection](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/HttpURLConnection.html): method, redirect, error stream và legacy API.
- [Oracle JDK 17 — URLConnection](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLConnection.html): connect/read timeout và stream behavior.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, request factories, observability, error handling.
- [Spring Framework — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): integration giữa Spring và JDK HttpClient.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status, idempotency, redirects và Retry-After.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, connection reuse và Content-Length.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexed streams, framing và flow control.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): egress/URL allowlist và rủi ro SSRF.

**Ghi nhớ:** Chuyển `HttpURLConnection` sang `JDK HttpClient` là đổi **mô hình request/response, quản lý tài nguyên và hành vi transport**, không chỉ đổi syntax. Hãy giữ contract HTTP, bảo mật TLS/proxy/credentials, xử lý rõ status và error stream, thiết kế timeout/stream/retry đúng, tái sử dụng client, rồi kiểm thử/canary theo operation trước khi bỏ legacy.





