# Vẽ sơ đồ yêu cầu–phản hồi từ trình duyệt hoặc ứng dụng Java đến máy chủ

Một lần bấm nút trên trình duyệt hoặc gọi `HttpClient.send(...)` trong Java có thể dẫn đến nhiều sự kiện: phân giải tên miền, thiết lập kết nối, gửi HTTP request, server xử lý và trả HTTP response, trình duyệt/ứng dụng đọc body, rồi có thể gửi thêm request do redirect, cache revalidation hoặc tải tài nguyên phụ.

Trong bài thực hành này, bạn sẽ **thu thập chứng cứ từ một giao dịch thật**, sau đó **vẽ sơ đồ request–response** thay vì chỉ học thuộc cú pháp `GET` và `200 OK`. Sơ đồ phải thể hiện đúng các bên tham gia, thứ tự thông điệp, URL/method, status code, các header quan trọng, body, phiên bản HTTP và vai trò của kết nối. Bạn có thể làm theo nhánh **trình duyệt (DevTools)**, nhánh **Java HttpClient**, hoặc thực hiện cả hai để so sánh.

Đây là bài **thực hành tổng hợp** trong phạm vi HTTP request–response fundamentals: từ URL, method, status, header, body, HTTP/1.1–HTTP/3 và kết nối cho tới cache, redirect, content negotiation và lỗi truyền tải. Ví dụ sử dụng một **máy chủ local tự tạo**, để có thể thực hiện trong môi trường kiểm thử mà không phải sửa dữ liệu của website thật.

## 1. Mục tiêu, sản phẩm cần nộp và tiêu chí đạt

Sau khi làm xong, bạn cần tạo được:

1. **Một bảng trace** ghi ít nhất một cặp HTTP request–response thật: thời điểm hoặc thứ tự, method, URL/path, status, headers, body và HTTP version khi quan sát được.
2. **Một sơ đồ tuần tự (sequence diagram)** từ trình duyệt hoặc Java client đến máy chủ, phân biệt **giai đoạn kết nối** với **giai đoạn HTTP**.
3. **Một sơ đồ mở rộng** cho ít nhất một tình huống: cache/`304`, redirect/`302`, hoặc HTTP error/`503`.
4. **Một đoạn giải thích ngắn** xác nhận điểm bắt đầu–kết thúc của request, bên nào quyết định status, dữ liệu nào nằm trong body và điểm nào chỉ là giả định.
5. **Một danh sách kiểm tra** đảm bảo sơ đồ khớp bằng chứng quan sát được; không tự thêm server/CDN/DNS nếu trace không chứng minh chúng có mặt.

| Mức độ | Kết quả cần đạt |
| --- | --- |
| Cơ bản | Vẽ đúng `Client → Server: GET` và `Server → Client: 200 + body` |
| Khá | Phân biệt request line/status line, header/body; có URL và method đúng |
| Tốt | Có kết nối, cache/redirect, HTTP version và phân biệt lỗi HTTP với lỗi transport |
| Nâng cao | Có nhiều request trên cùng kết nối/stream, proxy nếu quan sát được, và giải thích các nhánh có điều kiện |

**Lưu ý an toàn:** Chỉ thao tác với máy chủ thử nghiệm hoặc website/API mà bạn có quyền truy cập. Không tải lên bài nộp các giá trị `Authorization`, cookie phiên đăng nhập, API token, URL có tham số bí mật hoặc thông tin cá nhân.

## 2. Phân biệt các lớp trước khi bắt đầu vẽ

Một sơ đồ dễ sai khi gộp hết mọi thứ thành “HTTP request”. Trên thực tế, những bước sau thuộc **các lớp khác nhau**.

| Bước | Thành phần tham gia | Thuộc lớp nào? | Điều cần thể hiện |
| --- | --- | --- | --- |
| Phân tích URL | Browser/Java client | Ứng dụng | Scheme, host, port, path, query |
| Phân giải tên miền | Client, DNS resolver (nếu cần) | DNS | Hostname → địa chỉ IP; có thể đã cache |
| Thiết lập kết nối TCP | Client, server | Transport | Có thể tái sử dụng kết nối có sẵn |
| Thiết lập TLS khi dùng HTTPS/TCP | Client, server | Bảo mật | Mã hóa và xác thực máy chủ |
| Thiết lập QUIC/TLS khi dùng HTTP/3 | Client, server | Transport/bảo mật | Không vẽ như một TCP handshake |
| Gửi HTTP request | Client → server | HTTP | Method, target, fields, content nếu có |
| Xử lý request | Server/ứng dụng phía sau | Ứng dụng phía server | Tìm tài nguyên, kiểm tra quyền, chọn representation |
| Trả HTTP response | Server → client | HTTP | Status, fields, body nếu có |
| Dùng dữ liệu | Browser/Java client | Ứng dụng | Render JSON/HTML, cập nhật UI, xử lý lỗi |
| Redirect/cache/tài nguyên phụ | Một hoặc nhiều thành phần | HTTP và ứng dụng | Có thể phát sinh request khác |

**Quy tắc vẽ:** Mũi tên `GET /...` là một thông điệp HTTP; mũi tên “TCP handshake”, “TLS handshake”, “DNS lookup” **không** phải HTTP request. Với `http://127.0.0.1:8080` trong lab, **không có TLS**, và client **không cần truy vấn DNS cho hostname** vì URL đã chứa địa chỉ IP.

### 2.1. URL cụ thể mang những gì?

Ví dụ với URL:

```text
https://shop.example.test:443/api/items/42?lang=vi
|-----|   |---------------| |-| |-----------| |-----|
 scheme           host       port    path       query
```

- **Scheme `https`** cho biết giao tiếp qua HTTPS, không phải HTTP plaintext.
- **Host** là tên cần định tuyến và có thể cần DNS; **port** được chỉ rõ hoặc suy từ scheme nếu bỏ qua.
- **Path `/api/items/42`** xác định target path; **query `lang=vi`** là thành phần của target URI.
- **Method** như `GET` **không nằm trong URL**; nó là thuộc tính của request.
- Fragment như `#details` thuộc phía client và **không được gửi trong HTTP request target**.

Nếu URL là `http://127.0.0.1:8080/api/items/42` thì scheme là `http`, host là IP loopback, port là `8080`, không có query, và không thiết lập TLS.

## 3. Đọc hình dạng một cặp HTTP/1.1 trước khi vẽ

Ví dụ **request** đến một API:

```http
GET /api/items/42 HTTP/1.1
Host: 127.0.0.1:8080
Accept: application/json

```

Ví dụ **response**:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
ETag: "item-42-v1"
Cache-Control: private, no-cache
Content-Length: 23

{"id":42,"name":"Book"}
```

Đây là **ví dụ đã rút gọn**, không có nghĩa trace thực tế chỉ có đúng các field này hoặc đúng thứ tự đó. Body JSON chứa **23 byte ASCII**. Server HTTP có thể tự thêm `Date` hoặc các field khác; hãy lấy giá trị thực của môi trường bạn chạy khi nộp bài.

| Vị trí | Request | Response |
| --- | --- | --- |
| Dòng đầu (HTTP/1.1) | `GET /api/items/42 HTTP/1.1` | `HTTP/1.1 200 OK` |
| Header/field section | `Host`, `Accept` | `Content-Type`, `ETag`, `Cache-Control`, `Content-Length` |
| Dòng trống | Phân tách header và body | Phân tách header và body |
| Content/body | Request `GET` này không có body | 23 byte JSON |
| Semantics | Client yêu cầu representation | Server chọn và cung cấp representation |

Trong HTTP/1.1 trên wire, mỗi dòng header kết thúc bằng **CRLF** (hai byte `\r\n`). Dòng trống sau header kết thúc phần đầu; phần body được xác định bằng quy tắc message framing. **Không** đếm số ký tự Java `String.length()` thay cho byte UTF-8 nếu có tiếng Việt hoặc ký tự nhiều byte.

### 3.1. Một request có thể không có body

`GET` trong ví dụ **không mang request content**, nhưng vẫn có một HTTP response mang JSON. Đừng vẽ một mũi tên gửi JSON từ client nếu thực tế client chỉ gửi `GET`. Nếu chuyển sang `POST`/`PUT` thì request có thể mang body và cần thể hiện mũi tên tương ứng.

### 3.2. Một status có thể không có body

`304 Not Modified` và `204 No Content` **không có response content**. Không vẽ “JSON rỗng” đi cùng hai status đó. Ngược lại, `404` hoặc `503` **có thể** có response body mô tả lỗi, tùy server.

## 4. Chuẩn bị môi trường thực hành

Bạn chỉ cần:

- **JDK 11 hoặc mới hơn** nếu làm lab có máy chủ Java và nhánh Java HttpClient.
- **Một trình duyệt có DevTools/Network** nếu chọn nhánh trình duyệt.
- **Terminal** để chạy chương trình Java và tùy chọn `curl`.
- Một cổng local chưa bị chiếm, ví dụ `8080`.

| Thành phần | Trong lab này |
| --- | --- |
| Server | Java `HttpServer` có sẵn trong module JDK `jdk.httpserver` |
| URL tài nguyên | `http://127.0.0.1:8080/api/items/42` |
| URL redirect | `http://127.0.0.1:8080/redirect` |
| URL lỗi HTTP | `http://127.0.0.1:8080/error` |
| Response JSON | `{"id":42,"name":"Book"}` |
| Validator | `ETag: "item-42-v1"` |
| HTTP version | Server lab phục vụ HTTP/1.1; không có TLS/HTTP/2/HTTP/3 |

Bạn có thể **bỏ qua việc tự chạy server** và dùng một endpoint kiểm thử đã được cấp quyền, nhưng khi đó status và headers có thể khác các ví dụ. Hãy ghi **trace thực tế**, không sửa số liệu để “giống bài mẫu”.

## 5. Tạo một máy chủ HTTP tối giản để quan sát

Tạo file `TraceServer.java` trong **thư mục lab riêng của bạn** và nhập mã sau. Đây là mã người học tự chạy nếu thực hành, không cần framework hay dependency bên ngoài.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class TraceServer {
    private static final String ETAG = "\"item-42-v1\"";
    private static final byte[] BOOK =
            "{\"id\":42,\"name\":\"Book\"}"
                    .getBytes(StandardCharsets.UTF_8);

    static void sendJson(HttpExchange exchange, int status, String json)
            throws IOException {
        sendJson(exchange, status, json.getBytes(StandardCharsets.UTF_8));
    }

    static void sendJson(HttpExchange exchange, int status, byte[] bytes)
            throws IOException {
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    static void handle(HttpExchange exchange) throws IOException {
        String method = exchange.getRequestMethod();
        String path = exchange.getRequestURI().getPath();
        String validator = exchange.getRequestHeaders()
                .getFirst("If-None-Match");

        System.out.printf("%s %s, If-None-Match=%s%n",
                method, path, validator);

        try {
            if (!"GET".equals(method)) {
                exchange.getResponseHeaders().set("Allow", "GET");
                sendJson(exchange, 405,
                        "{\"error\":\"method_not_allowed\"}");
                return;
            }

            if ("/api/items/42".equals(path)) {
                exchange.getResponseHeaders().set(
                        "Cache-Control", "private, no-cache");
                exchange.getResponseHeaders().set("ETag", ETAG);

                // Chi minh hoa so khop chinh xac mot ETag.
                if (ETAG.equals(validator)) {
                    exchange.sendResponseHeaders(304, -1);
                    return;
                }

                sendJson(exchange, 200, BOOK);
                return;
            }

            if ("/redirect".equals(path)) {
                exchange.getResponseHeaders().set(
                        "Location", "/api/items/42");
                exchange.sendResponseHeaders(302, -1);
                return;
            }

            if ("/error".equals(path)) {
                exchange.getResponseHeaders().set("Retry-After", "5");
                sendJson(exchange, 503,
                        "{\"error\":\"demo_unavailable\"}");
                return;
            }

            sendJson(exchange, 404, "{\"error\":\"not_found\"}");
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/", TraceServer::handle);
        server.start();
        System.out.println("Open http://127.0.0.1:8080/api/items/42");
    }
}
```

**Giới hạn chủ ý của server học tập:** Nhánh `If-None-Match` chỉ so khớp **một chuỗi ETag chính xác**, không triển khai đầy đủ weak comparison, danh sách validator, dấu sao, authorization, cache storage hay content negotiation theo RFC 9110. Đừng dùng đoạn code này làm HTTP server production.

### 5.1. Biên dịch và khởi chạy

Trong thư mục chứa file:

```bash
javac --add-modules jdk.httpserver TraceServer.java
java --add-modules jdk.httpserver TraceServer
```

Để cửa sổ terminal server tiếp tục chạy trong lúc làm thử nghiệm. Nếu cổng `8080` đã được ứng dụng khác sử dụng, đổi số cổng **đồng nhất trong code và URL** rồi chạy lại. Nếu không thể dùng JDK, bạn vẫn có thể làm nhánh trình duyệt với API kiểm thử đã cấp quyền.

### 5.2. Kiểm tra nhanh bằng curl (tùy chọn)

```bash
curl -i -v http://127.0.0.1:8080/api/items/42
```

Kỳ vọng về **ngữ nghĩa**, không phải toàn bộ byte response: status `200`, body `{"id":42,"name":"Book"}`, ETag `"item-42-v1"` và `Content-Type` JSON. Trình tự và cách viết các headers khác có thể do thư viện HTTP server quyết định.

## 6. Nhánh A: ghi trace trực tiếp trong trình duyệt

### 6.1. Mở Network trước khi điều hướng

1. Mở trình duyệt và mở Developer Tools (ví dụ `F12` hoặc menu dành cho nhà phát triển).
2. Chọn tab **Network** để xem các request.
3. Bật **Preserve log** nếu muốn quan sát nhiều bước, đặc biệt là redirect.
4. Với bài cache, **để “Disable cache” ở trạng thái tắt**; nếu tắt cache hoàn toàn, bạn có thể không quan sát được quá trình revalidation bằng `304`.
5. Nhập URL `http://127.0.0.1:8080/api/items/42` và tải trang.

Trình duyệt có thể phát sinh **request phụ** như favicon, tiện ích trình duyệt hoặc các tài nguyên khác. **Chỉ chọn request mục tiêu** (path `/api/items/42`) khi lập bảng và vẽ sơ đồ cơ bản.

### 6.2. Những vị trí cần xem trong Network

| Vị trí hiển thị | Thông tin cần ghi | Câu hỏi để vẽ |
| --- | --- | --- |
| General / Headers | Request URL, method, status | Client đã gọi URI nào, server trả status gì? |
| Request Headers | `Accept`, `Host`/authority, `If-None-Match` nếu có | Client yêu cầu representation nào, có điều kiện không? |
| Response Headers | `Content-Type`, `ETag`, `Cache-Control`, `Location` nếu có | Server mô tả content hoặc yêu cầu redirect thế nào? |
| Response / Preview | JSON hoặc HTML hiện tại | Có response content thật hay không? |
| Timing | Các giai đoạn queueing, DNS, connect, SSL, waiting, download **nếu công cụ hiển thị** | Có dấu hiệu kết nối mới hoặc đã tái sử dụng? |
| Protocol / Version | HTTP/1.1, h2 hoặc h3 **nếu công cụ cung cấp** | Cách biểu diễn trên wire là gì? |
| Remote address | Địa chỉ peer kết nối **nếu thấy** | Có phải kết nối qua proxy/CDN hay không? |
| Initiator | Navigation, script, stylesheet... | Điều gì làm request phát sinh? |

**Không có mục nào hiển thị** thì ghi “không quan sát được”, đừng tự suy một thời lượng DNS/TLS hay giả định protocol là HTTP/2. Các ứng dụng có thể kết nối qua proxy, service worker hoặc cache mà bạn không nhìn thấy từ một dòng đơn lẻ.

### 6.3. Tạo bảng trace ban đầu

Điền bảng bằng kết quả trên máy bạn:

| Thứ tự | Bên gửi → bên nhận | HTTP message / sự kiện | Dấu hiệu quan sát được |
| --- | --- | --- | --- |
| 1 | Browser → local server | `GET /api/items/42` | Network: method, Request URL |
| 2 | Local server → browser | `200 OK` | Network: status |
| 3 | Local server → browser | `ETag`, `Content-Type`, body JSON | Response Headers và Response |
| 4 | Browser | Render/hiển thị JSON | Nội dung trên trang hoặc Preview |

Các bước kết nối như DNS/TCP/TLS **chỉ thêm vào bảng nếu áp dụng và có cơ sở**. Với URL loopback `http://127.0.0.1:8080`, không có TLS. Nếu Network hiển thị thời gian “DNS” 0 hoặc không có dữ liệu, điều đó không phải bằng chứng có một DNS query thực sự đi qua mạng.

### 6.4. Vẽ sơ đồ đầu tiên

Sao chép mẫu Mermaid và thay nhãn bằng dữ liệu trace:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant S as Local HTTP server
    U->>B: Điều hướng đến /api/items/42
    Note over B,S: HTTP plaintext trên TCP loopback; không có TLS
    B->>S: GET /api/items/42
    Note right of B: Accept / request headers
    S-->>B: 200 OK + Content-Type + ETag
    Note over S,B: Body: {"id":42,"name":"Book"} (23 byte)
    B-->>U: Hiển thị representation
```

**Đọc sơ đồ:** Mũi tên liền hướng sang server là **request**; mũi tên đứt quay về là **response**. Response gồm cả status, metadata và body. Không vẽ ba response riêng chỉ vì status/header/body xuất hiện ở các tab khác nhau.

## 7. Nhánh B: Java HttpClient gửi và ghi lại HTTP request–response

Nếu chọn nhánh Java, tạo file `TraceClient.java` trong thư mục lab. Ví dụ dùng **Java 11+ HttpClient**, không cần dependency ngoài JDK. Client gửi GET bình thường, sau đó GET có `If-None-Match`, và thử redirect.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class TraceClient {
    static void log(String label, HttpResponse<byte[]> response) {
        System.out.println("=== " + label + " ===");
        System.out.println("Request URL: " + response.uri());
        System.out.println("Protocol: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(none)"));
        System.out.println("ETag: " + response.headers()
                .firstValue("ETag").orElse("(none)"));
        System.out.println("Location: " + response.headers()
                .firstValue("Location").orElse("(none)"));
        System.out.println("Body bytes: " + response.body().length);
        System.out.println("Body text: " + new String(
                response.body(), StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        URI item = URI.create("http://127.0.0.1:8080/api/items/42");
        URI redirect = URI.create("http://127.0.0.1:8080/redirect");

        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest first = HttpRequest.newBuilder(item)
                .header("Accept", "application/json")
                .GET()
                .build();
        System.out.println("SEND GET " + item);
        HttpResponse<byte[]> firstResponse = client.send(
                first, HttpResponse.BodyHandlers.ofByteArray());
        log("First GET", firstResponse);

        String etag = firstResponse.headers()
                .firstValue("ETag").orElse(null);
        if (etag != null && firstResponse.statusCode() == 200) {
            HttpRequest conditional = HttpRequest.newBuilder(item)
                    .header("Accept", "application/json")
                    .header("If-None-Match", etag)
                    .GET()
                    .build();
            System.out.println("SEND GET " + item
                    + " with If-None-Match=" + etag);
            HttpResponse<byte[]> checked = client.send(
                    conditional, HttpResponse.BodyHandlers.ofByteArray());
            log("Conditional GET", checked);
            if (checked.statusCode() == 304) {
                System.out.println("Reuse prior body: "
                        + new String(firstResponse.body(),
                                StandardCharsets.UTF_8));
            }
        }

        HttpRequest redirectRequest = HttpRequest.newBuilder(redirect)
                .GET()
                .build();
        System.out.println("SEND GET " + redirect);
        HttpResponse<byte[]> redirectResponse = client.send(
                redirectRequest, HttpResponse.BodyHandlers.ofByteArray());
        log("Redirect with NEVER policy", redirectResponse);

        // Mot client khac duoc phep tu dong theo redirect.
        HttpClient following = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();
        HttpResponse<byte[]> finalResponse = following.send(
                redirectRequest, HttpResponse.BodyHandlers.ofByteArray());
        log("Final response after redirect", finalResponse);
    }
}
```

Biên dịch và chạy khi server còn hoạt động:

```bash
javac TraceClient.java
java TraceClient
```

### 7.1. Kết quả dự kiến của nhánh Java

| Request | Status thường gặp trong lab | Điều quan sát |
| --- | --- | --- |
| GET lần đầu | `200` | JSON body **23 byte**, ETag do server cấp |
| GET có `If-None-Match` lấy từ lần đầu | `304` | **0 byte response body**, giữ JSON cũ trong ứng dụng |
| GET `/redirect` với `Redirect.NEVER` | `302` | `Location: /api/items/42`, không tự theo redirect |
| GET `/redirect` với `Redirect.NORMAL` | Final response thường `200` | Client tự gửi thêm request theo `Location` |

Chương trình in **status, protocol, một số response fields và byte body**, không hiển thị trực tiếp mọi byte header trên wire hay DNS/TCP handshake. Với server local, protocol thường là HTTP/1.1; nếu làm với server thật hỗ trợ HTTP/2/HTTP/3, khả năng chọn phiên bản phụ thuộc client và kết nối, không suy chỉ từ tên API.

### 7.2. Sơ đồ Java client

```mermaid
sequenceDiagram
    autonumber
    participant J as Java HttpClient
    participant S as Local HTTP server
    J->>S: GET /api/items/42
    S-->>J: 200 + ETag "item-42-v1" + 23 byte JSON
    Note over J: Lưu body và ETag
    J->>S: GET /api/items/42 + If-None-Match
    S-->>J: 304 Not Modified, không có body
    Note over J: Dùng lại body đã giữ
    J->>S: GET /redirect
    S-->>J: 302 + Location: /api/items/42
    Note over J: Redirect.NEVER: dừng tại 302
```

Nếu bật `Redirect.NORMAL`, bổ sung **một request GET mới** sau response `302`. Đừng vẽ `Location` như thể server tự gửi body của URI mới mà client không tạo request thứ hai.

## 8. Sơ đồ đầy đủ cho một request HTTPS trên Internet

Lab local dùng HTTP plaintext, nhưng mô hình trên Internet có thể có DNS, TCP/TLS, proxy hoặc CDN. Khi mô tả một request HTTPS **qua TCP** (HTTP/1.1 hoặc HTTP/2) có kết nối mới, có thể dùng mẫu khái niệm:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser / Java client
    participant D as DNS resolver
    participant S as HTTPS origin
    U->>B: Mở https://shop.example.test/api/items/42
    opt Cần phân giải hostname
        B->>D: DNS query shop.example.test
        D-->>B: Địa chỉ IP
    end
    opt Chưa có kết nối phù hợp
        B->>S: Thiết lập TCP (không phải HTTP)
        B->>S: TLS handshake (không phải HTTP)
    end
    B->>S: GET /api/items/42 + HTTP request fields
    S-->>B: 200 OK + response fields + content
    B-->>U: Hiển thị / xử lý representation
    Note over B,S: Có thể tái sử dụng kết nối cho request sau
```

Đây là sơ đồ **khái niệm**, không phải bản ghi DNS packet hoặc TLS packet. Trên thực tế:

- DNS có thể được **cache ở ứng dụng/hệ điều hành/resolver**, nên không phải mỗi HTTP request đều có DNS query.
- TCP/TLS có thể được **tái sử dụng**; request thứ hai không nhất thiết tạo một kết nối mới.
- Có thể tồn tại **proxy, CDN, service worker, connection pool** hoặc nhiều backend. Chỉ thêm một thành phần khi kiến trúc đã biết hoặc trace quan sát được.
- Trình duyệt có thể tải **HTML và nhiều subresources** qua những request/streams riêng biệt. Vẽ tất cả nếu phạm vi bài yêu cầu toàn bộ trang; nếu chỉ phân tích API chính, nêu rõ phạm vi.
- HTTP/3 sử dụng **QUIC kết hợp TLS**, không dùng một TCP handshake riêng như sơ đồ này; cách phân biệt được trình bày ở phần sau.

### 8.1. Nếu có reverse proxy hoặc CDN

```mermaid
sequenceDiagram
    participant C as Browser / Java client
    participant P as Proxy / CDN (nếu thực sự có)
    participant O as Origin
    C->>P: GET /api/items/42
    alt Cache hit hợp lệ
        P-->>C: 200 + content đã lưu
    else Cache cần hỏi origin
        P->>O: GET hoặc conditional GET
        O-->>P: 200 + body mới hoặc 304 + metadata
        P-->>C: Response phù hợp với request client
    end
```

**Chú ý:** Origin có thể trả `304` cho proxy, nhưng proxy vẫn có thể trả **`200` kèm body đã lưu** cho client nếu client không yêu cầu điều kiện và cache được phép dùng bản đã xác thực. Hai chặng HTTP **không bắt buộc có cùng status**.

## 9. Tình huống mở rộng 1: cache và 304 Not Modified

Server lab trả:

```http
ETag: "item-42-v1"
Cache-Control: private, no-cache
```

`private` quy định phạm vi cache được phép lưu; `no-cache` **không phải `no-store`**. Theo ngữ nghĩa cache, một response được lưu theo quy tắc có thể cần **revalidate trước khi tái sử dụng**.

Client Java trong phần 7 gửi rõ:

```http
GET /api/items/42 HTTP/1.1
Host: 127.0.0.1:8080
If-None-Match: "item-42-v1"

```

Server lab trả:

```http
HTTP/1.1 304 Not Modified
ETag: "item-42-v1"
Cache-Control: private, no-cache

```

Không có body sau dòng trống. Server không chuyển lại 23 byte JSON. Client dùng **representation đã có sẵn**; trong một HTTP cache đúng chuẩn, stored response còn được cập nhật metadata theo RFC 9111 khi thích hợp.

### 9.1. Vẽ hai lượt request thay vì chỉ lượt thứ hai

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin
    C->>O: GET /api/items/42
    O-->>C: 200 + ETag v1 + JSON 23 byte
    Note over C: Lưu representation và validator
    C->>O: GET + If-None-Match "item-42-v1"
    O-->>C: 304 Not Modified + metadata, không body
    Note over C: Tái sử dụng đúng stored representation
```

**Không** vẽ `304` như một response chứa `{}` hay `null`. Với browser, cache có thể phản ánh kết quả qua DevTools theo những cách khác nhau; không khẳng định mọi lần reload sẽ gửi request điều kiện nếu chế độ cache, policy hoặc trình duyệt khác nhau.

### 9.2. Nếu ETag không khớp

Để quan sát response thông thường, có thể thử:

```bash
curl -i \
  -H 'If-None-Match: "some-other-version"' \
  http://127.0.0.1:8080/api/items/42
```

Server lab sẽ trả `200` cùng body hiện tại, vì giá trị mẫu không khớp validator. **Không suy rằng tài nguyên đã đổi** chỉ vì cố tình gửi ETag không đúng; bạn đang thay điều kiện của request, không thay dữ liệu nguồn.

## 10. Tình huống mở rộng 2: redirect tạo thêm một cặp request–response

Mở trong trình duyệt:

```text
http://127.0.0.1:8080/redirect
```

Server trả `302 Found` với `Location: /api/items/42`. Trình duyệt thường theo redirect đối với điều hướng GET và tạo một request mới đến URL đích.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: GET /redirect
    S-->>B: 302 Found + Location: /api/items/42
    Note over B: Tạo URL đích từ Location
    B->>S: GET /api/items/42
    S-->>B: 200 OK + JSON 23 byte
```

Nếu DevTools chỉ hiển thị request cuối, bật **Preserve log** rồi lặp lại thử nghiệm. Trong Java, mặc định chính sách redirect của `HttpClient` là `NEVER`; bài code cho thấy cả cách dừng ở `302` và cách theo bằng `Redirect.NORMAL`.

**Không chuyển tùy tiện ngữ nghĩa status:** `301`, `302`, `303`, `307` và `308` đều thuộc nhóm redirect nhưng có các quy tắc method/semantics khác nhau. Với nhánh `GET` trong lab, việc theo `302` dẫn tới một `GET` khác; không suy điều đó áp dụng nguyên dạng cho mọi `POST`/`PUT`.

## 11. Tình huống mở rộng 3: HTTP error khác lỗi kết nối

Mở `http://127.0.0.1:8080/error` khi server chạy. Server cố ý trả **`503 Service Unavailable`** với JSON lỗi và `Retry-After`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Lab server
    C->>S: GET /error
    S-->>C: 503 Service Unavailable + Retry-After: 5
    Note over C: Có HTTP response hợp lệ và body lỗi
```

Phân biệt:

| Quan sát | Có HTTP response hoàn chỉnh? | Vẽ thế nào? |
| --- | --- | --- |
| `404 Not Found` | Có, nếu server đã trả status | Mũi tên response `404` |
| `503 Service Unavailable` | Có, nếu server đã trả status | Mũi tên response `503` và body nếu có |
| Connection refused khi server chưa chạy | **Không** có HTTP response từ server | Mũi tên kết nối thất bại; **không bịa `503`** |
| DNS lookup thất bại với hostname sai | **Không** có HTTP response từ origin | Ghi lỗi phân giải tên, không vẽ `404` |
| TLS certificate error | **Không nhất thiết** có request HTTP tới origin | Ghi lỗi TLS, không vẽ thành HTTP status |
| Timeout/stream reset | Có thể không có HTTP response hoàn chỉnh | Đánh dấu nơi dừng, trạng thái chưa chắc đã xử lý |

`Retry-After: 5` trong ví dụ **gợi ý độ trễ tính bằng giây** trước khi thử lại trong tình huống phù hợp; client không nên retry vô hạn hoặc tạo tải cao. Với một request ghi gặp timeout, cần đối soát liệu thao tác đã được thực hiện chưa trước khi tự động gửi lại.

## 12. Content negotiation và Vary trong sơ đồ

Một URL có thể trả nhiều representation dựa trên request fields. Ví dụ lý thuyết:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

Response có thể có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Content-Length: 16

{"title":"HTTP"}
```

Nếu client đổi `Accept: text/html`, server có thể chọn HTML. Nếu đổi `Accept-Language: en`, server có thể chọn tiếng Anh. `Vary` giúp cache biết các field nào tham gia **lựa chọn stored response**. Validator như `ETag` được hiểu trong phạm vi **selected representation** và không tự chứng minh mọi biến thể giống nhau.

**Lưu ý:** Server local ở phần 5 **không triển khai negotiation**; nó trả cùng JSON bất kể `Accept`. Chỉ vẽ hai nhánh JSON/HTML khi bạn thực sự dùng một server/API có cơ chế đó hoặc ghi rõ **“kịch bản giả định”**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server có negotiation (minh họa)
    C->>S: GET /manual + Accept: application/json
    S-->>C: 200 + Content-Type: application/json
    C->>S: GET /manual + Accept: text/html
    S-->>C: 200 + Content-Type: text/html
    Note over C,S: Hai selected representations có thể khác nhau
```

## 13. Cùng semantics nhưng khác cách truyền ở HTTP/1.1, HTTP/2 và HTTP/3

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method và target | Request line, `Host` | Pseudo-header `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự |
| Header fields | Dòng văn bản kết thúc CRLF | HEADERS frames, HPACK | HEADERS frames, QPACK |
| Response status | `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| Content data | Body theo framing HTTP/1.1 | DATA frames trên HTTP/2 streams | DATA frames trên QUIC streams |
| Kết nối nền | TCP | TCP | **QUIC**, không dùng TCP |
| Bảo mật điển hình | HTTP plaintext hoặc HTTPS/TLS | Thường TLS khi dùng trong browser | QUIC tích hợp TLS |
| Tái sử dụng/giao tiếp đồng thời | Kết nối có thể tái sử dụng; mỗi kết nối không multiplex như h2/h3 | Multiplex các streams | Multiplex các streams trên QUIC |
| Semantics GET/200/304/302 | Theo RFC 9110 | **Không đổi** | **Không đổi** |

Nếu browser nói protocol là `h2` hoặc `h3`, DevTools có thể vẫn trình bày **“request headers” và “response headers”** dưới dạng dễ đọc. **Không** suy những dòng đó xuất hiện nguyên dạng trên wire như HTTP/1.1.

### 13.1. Sơ đồ logic HTTP/2 hoặc HTTP/3

```text
REQUEST HEADERS:
  :method: GET
  :scheme: https
  :authority: shop.example.test
  :path: /api/items/42
  accept: application/json

RESPONSE HEADERS:
  :status: 200
  content-type: application/json
RESPONSE DATA:
  {"id":42,"name":"Book"}
```

Đây là **cách mô tả logic**, không phải byte packet chụp được. HTTP/2 và HTTP/3 dùng framing khác; các pseudo-header không có trong HTTP/1.1 request line.

### 13.2. Cách vẽ HTTP/3

```mermaid
sequenceDiagram
    participant C as HTTP/3 client
    participant S as HTTP/3 server
    opt Cần kết nối mới
        C->>S: QUIC + TLS handshake
    end
    C->>S: HEADERS: :method GET, :path /api/items/42
    S-->>C: HEADERS: :status 200
    S-->>C: DATA: representation content
    Note over C,S: HEADERS/DATA trên stream, không có TCP
```

Với cùng HTTP semantics, `GET` vẫn là GET, `200` vẫn là thành công, `304` vẫn không có response content. **Đừng vẽ hai TCP handshakes hoặc tạo kết nối mới cho mỗi stream** nếu protocol thực tế là HTTP/3.

## 14. Biểu mẫu thu thập trace để không bỏ sót thành phần

Hãy tự điền:

| Trường cần ghi | Kết quả của bạn | Nguồn bằng chứng |
| --- | --- | --- |
| Client | Trình duyệt / Java HttpClient | Tên công cụ/chương trình |
| Scheme, host, port | … | Request URL |
| Path, query | … | URL hoặc request target |
| Method | … | Request Headers / Java request |
| Protocol | HTTP/1.1 / h2 / h3 / chưa thấy | DevTools / `response.version()` |
| Có DNS lookup thực tế? | Có / không / chưa xác minh | Timing hoặc log phù hợp |
| Có kết nối mới? | Có / tái sử dụng / chưa rõ | Timing / connection info |
| TLS/QUIC | Có / không / chưa rõ | Scheme và protocol thực tế |
| Request headers nổi bật | … | Trace |
| Request body | Không có / loại và số byte | Trace |
| Response status | … | Response |
| Response headers nổi bật | … | Trace |
| Response body | … byte / không có | Response / Java byte array |
| Redirect/cache/error? | … | Status, `Location`, `ETag`, timing |
| Phát sinh request thứ hai? | Có / không, vì sao | Network log / Java program |

**Nguyên tắc:** “chưa xác minh” là một câu trả lời hợp lệ hơn việc **điền số đo giả**. Timing và giao thức có thể thay đổi theo trình duyệt, hệ điều hành, proxy và thiết lập.

## 15. Các lỗi thường gặp khi vẽ sơ đồ và cách sửa

| Lỗi trong sơ đồ | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Vẽ DNS query cho mọi request | DNS có thể cache, URL IP không cần phân giải hostname | Để bước DNS trong nhánh “nếu cần” |
| Vẽ TLS cho `http://127.0.0.1` | HTTP plaintext không có TLS | Chỉ vẽ TLS khi kết nối thực sự dùng bảo mật thích hợp |
| Vẽ HTTP/3 chạy trên TCP | HTTP/3 dùng QUIC | Thể hiện QUIC/TLS, không TCP |
| Mỗi request đều có TCP handshake | Connection pooling/keep-alive có thể tái sử dụng | Thêm nhánh “kết nối mới nếu cần” |
| Request GET mang JSON mà code không gửi body | Nhầm request body với response body | JSON 23 byte thuộc response `200` |
| `304` gửi JSON mới | `304` không có response content | Giữ body từ stored response phù hợp |
| `302` chỉ có một request rồi thấy trang đích | Redirect cần client tạo request mới khi theo | Vẽ hai request và hai response |
| `503` bị gọi là TCP timeout | Server đã trả HTTP status | Phân biệt HTTP error với transport error |
| Dùng cùng status cho origin–proxy và proxy–browser | Hai chặng có thể khác response | Vẽ rõ từng chặng |
| Dùng `Content-Length` bằng số ký tự Java | UTF-8 có ký tự nhiều byte | Đếm bytes theo encoding thực |
| DevTools hiển thị h2 nhưng sơ đồ ghi raw HTTP/1.1 | H2 dùng HEADERS/DATA và pseudo-header | Dùng mô tả logic nếu không có packet trace |
| Ghi thời gian DNS/TLS tưởng tượng | Không có bằng chứng từ trace | Đánh dấu không quan sát được |
| Bỏ query khỏi target URI | Query có thể ảnh hưởng response | Ghi đầy đủ URL/path/query |
| Coi `Vary` là response body | Vary là response field dùng cho cache selection | Đặt vào metadata |
| Ghi ETag mới bằng cách tự tăng phiên bản | ETag là opaque validator do origin cấp | Dùng giá trị thật của server |

## 16. Bài tập thực hành theo mức độ

### Bài 1 — Sơ đồ một lượt GET cơ bản

**Đề:** Dùng browser hoặc Java gọi `/api/items/42`. Ghi một cặp request/response rồi vẽ sơ đồ.

**Bắt buộc có:** Client, server, method, path, status, `Content-Type` và body (23 byte trong lab). Phân biệt request không có body với response có body.

**Tự đánh giá:** Đếm số mũi tên HTTP giữa client và server. Với một GET thông thường, phải có **ít nhất một request và một response**; bước “hiển thị” thuộc phía client chứ không phải request thứ ba.

### Bài 2 — Sơ đồ có request điều kiện và 304

**Đề:** Dùng Java client hoặc `curl`:

```bash
curl -i \
  -H 'If-None-Match: "item-42-v1"' \
  http://127.0.0.1:8080/api/items/42
```

**Bắt buộc có:** GET đầu để lấy ETag, GET lần sau có `If-None-Match`, response `304`, và thao tác dùng lại body cũ **nếu có stored response phù hợp**.

**Đáp án định hướng:** Sơ đồ ở phần 9 là mẫu. Không vẽ 304 chứa 23 byte JSON.

### Bài 3 — Sơ đồ redirect

**Đề:** Gọi `/redirect` và quan sát chuỗi request khi client **được phép theo redirect**.

**Bắt buộc có:** `GET /redirect → 302 Location → GET /api/items/42 → 200`.

**Đáp án định hướng:** Đó là **hai cặp HTTP request–response**. Nếu Java client được cấu hình `Redirect.NEVER`, chỉ có cặp đầu; ghi rõ cấu hình trong sơ đồ.

### Bài 4 — Phân biệt lỗi HTTP và lỗi transport

**Đề:** So sánh khi gọi `/error` với khi server đã dừng nhưng client vẫn gọi `127.0.0.1:8080`.

**Bắt buộc có:** Trường hợp thứ nhất có response status `503`; trường hợp thứ hai thường **không có HTTP response** từ server local, có thể là connection refused.

**Đáp án định hướng:** Không vẽ `503` cho trường hợp kết nối bị từ chối. Status phải có trong response HTTP thực sự.

### Bài 5 — Mô hình HTTPS hoặc HTTP/3 có điều kiện

**Đề:** Lấy một HTTPS trace mà bạn được phép quan sát. Vẽ vị trí DNS/TLS/TCP hoặc QUIC **theo protocol thật**. Nếu DevTools không cung cấp bằng chứng của một bước, ghi “có thể/không quan sát được”.

**Bắt buộc có:** Một cặp HTTP request–response, method, path, protocol và phần kết nối **không được khẳng định quá mức**.

**Đáp án định hướng:** Sơ đồ phần 8 phù hợp với HTTPS trên TCP khi tạo kết nối mới; sơ đồ phần 13 phù hợp với HTTP/3, nhưng cả hai chỉ là **mẫu khái niệm** cần đối chiếu bằng chứng.

### Bài 6 — Content negotiation và cache

**Đề:** Với một server khác có hỗ trợ negotiation, gửi hai request cùng URI nhưng khác `Accept` hoặc `Accept-Language`; ghi `Content-Type`, `Vary` và ETag thực tế.

**Bắt buộc có:** Hai request tách biệt, selected representation nếu khác, và chú thích vì sao cache không được tự dùng sai biến thể.

**Đáp án định hướng:** Mẫu phần 12 cho thấy JSON và HTML có thể là hai representation khác nhau; **không khẳng định server local hỗ trợ negotiation**.

## 17. Rubric tự chấm sơ đồ (100 điểm)

| Thành phần | Điểm | Tiêu chí |
| --- | ---: | --- |
| Đúng client, server và thứ tự mũi tên | 20 | Không đảo hướng request/response, không bỏ request sau redirect |
| URL, method, status | 20 | Phân tích đúng scheme/host/path/query, method và status thực |
| Headers và body | 20 | Xác định đúng `ETag`/`Location`/`Content-Type` và body có/không |
| Lớp DNS/TCP/TLS/QUIC và protocol | 15 | Phân biệt kết nối với HTTP; không bịa bước không có trong trace |
| Nhánh cache/redirect/error | 15 | Có ít nhất một tình huống mở rộng đúng ngữ nghĩa |
| Chứng cứ và giải thích | 10 | Bảng trace rõ, giả định được đánh dấu, không lộ dữ liệu nhạy cảm |
| **Tổng** | **100** | Đạt yêu cầu khi các thông tin cốt lõi khớp trace |

**Khuyến khích:** Nếu kết quả thực tế khác bài mẫu, ghi lại sự khác biệt và lý do có thể kiểm chứng. Ví dụ trình duyệt trả từ disk cache không hề phát sinh HTTP request mới, hoặc Java `HttpClient` không tự theo redirect. Sơ đồ đúng là sơ đồ **phản ánh hành vi thực**, không phải sơ đồ cố bắt mọi trường hợp thành 200.

## 18. Câu hỏi kiểm tra nhanh và đáp án

**Câu 1.** DNS lookup và TLS handshake có phải hai HTTP request không?

**Đáp án:** Không. Chúng thuộc phân giải tên và thiết lập bảo mật/kết nối; HTTP request chỉ bắt đầu khi client gửi thông điệp HTTP.

**Câu 2.** URL là `http://127.0.0.1:8080/api/items/42`. Có cần vẽ TLS handshake không?

**Đáp án:** Không. Đây là HTTP plaintext. URL đã dùng địa chỉ IP loopback, nên không cần vẽ một truy vấn DNS hostname qua mạng.

**Câu 3.** Browser nhận `200` với body JSON. Mũi tên JSON đi theo chiều nào?

**Đáp án:** **Server → browser** trong response. Request GET ví dụ không gửi JSON body.

**Câu 4.** Response `304` có body `{"id":42,"name":"Book"}` không?

**Đáp án:** Không. `304` không có response content; client/cache dùng đúng representation đã lưu trước đó nếu có.

**Câu 5.** Khi nhận `302 Location`, có cần một request mới để lấy nội dung URL đích không?

**Đáp án:** Có, nếu client quyết định theo redirect. Cần vẽ cặp request–response mới; bản thân `Location` không phải nội dung trang đích.

**Câu 6.** `503` và connection refused khác nhau thế nào?

**Đáp án:** `503` là một **HTTP response** từ server; connection refused xảy ra khi không thiết lập được kết nối thích hợp, **không có HTTP response 503**.

**Câu 7.** HTTP/2 có raw request line `GET /... HTTP/1.1` trên wire không?

**Đáp án:** Không. HTTP/2 dùng pseudo-header, HEADERS/DATA frames và streams; DevTools có thể hiển thị cách diễn giải thân thiện cho người đọc.

**Câu 8.** HTTP/3 có dùng TCP handshake như HTTP/1.1 không?

**Đáp án:** Không. HTTP/3 chạy trên **QUIC**, tích hợp TLS, không dùng TCP.

**Câu 9.** Response có `Content-Length: 23` nhưng Java nhận chuỗi 23 ký tự, có chắc byte cũng bằng 23?

**Đáp án:** Chỉ chắc với những ký tự một byte của encoding tương ứng như JSON ASCII trong ví dụ. Với tiếng Việt UTF-8, số byte có thể **lớn hơn** `String.length()`.

**Câu 10.** Có phải mọi lần click nút đều mở một kết nối TCP mới?

**Đáp án:** Không. Client có thể tái sử dụng kết nối hoặc stream. Phải xét protocol, connection pool và trace.

**Câu 11.** Nếu một URI có JSON và HTML, có thể dùng body JSON đã cache cho request `Accept: text/html` không?

**Đáp án:** Không mặc nhiên. Cache phải xét metadata như `Vary` và các điều kiện chọn stored response.

**Câu 12.** Khi browser tự tải favicon, có đưa vào sơ đồ request API chính không?

**Đáp án:** Không cần nếu phạm vi chỉ là request API chính. Nếu vẽ **toàn bộ hành trình tải trang**, phải vẽ favicon như một request riêng và ghi rõ phạm vi.

## 19. Checklist trước khi nộp

- [ ] Tên bài, bối cảnh và URL thực hành được ghi rõ.
- [ ] Sơ đồ có đúng **client** và **server**; mũi tên request/response không bị đảo.
- [ ] Method, path/query, status lấy từ trace, không tự đoán.
- [ ] Có các headers quan trọng và chỉ rõ body **có**, **không có** hay **0 byte**.
- [ ] Phân biệt DNS/kết nối/TLS/QUIC với HTTP message.
- [ ] Có ghi protocol khi quan sát được; không mô tả HTTP/2/3 như raw HTTP/1.1 trên wire.
- [ ] Redirect có request tiếp theo nếu client theo `Location`.
- [ ] `304` không có response body và có nguồn representation đã lưu phù hợp nếu vẽ tái sử dụng.
- [ ] `503` khác timeout/connection refused.
- [ ] Bất kỳ proxy, CDN, DNS query hoặc timing nào chưa quan sát được đều đánh dấu giả định.
- [ ] Không đưa vào bài nộp cookie, token hoặc dữ liệu nhạy cảm.
- [ ] Có bảng trace, ít nhất hai sơ đồ (cơ bản và mở rộng), phần giải thích và tự chấm.

## Ghi nhớ

- Một **cặp HTTP request–response** gồm method/target/fields/content (nếu có) theo chiều client → server và status/fields/content (nếu có) theo chiều ngược lại.
- **DNS, TCP, TLS và QUIC không phải HTTP request**. Chỉ vẽ những bước phù hợp với URL, phiên bản giao thức và bằng chứng quan sát được.
- **Cache hit, conditional GET/`304`, redirect và tài nguyên phụ** có thể khiến hành trình khác mô hình “mỗi hành động = một GET + một 200”.
- **`304` và `204` không có response content**; `302` chỉ hướng client tới một URI khác, client phải gửi request mới nếu theo; `503` là status HTTP, khác lỗi kết nối.
- **HTTP/1.1, HTTP/2, HTTP/3 giữ ngữ nghĩa method/status/field**, nhưng khác request line/pseudo-header, message framing và TCP/QUIC.
- Sơ đồ có giá trị khi **khớp trace thật**. Những bước không quan sát được phải ghi là giả định hoặc tùy chọn.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): URL/target resource, methods, status codes, representation metadata, conditional requests và content negotiation.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored responses, freshness, cache validation, ETag và `Vary`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, status line, CRLF, headers, body/framing và persistent connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HEADERS/DATA frames, pseudo-headers, streams và HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics trên QUIC, streams và QPACK.
- [Java 11 HttpClient — Java SE API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): gửi request, nhận status/headers/body và chính sách redirect.
- [Java HttpServer — JDK API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): máy chủ HTTP tối giản để thực hành local.
