# Tổng kết nền tảng và định hướng học sâu HTTP client, REST, SSE hoặc WebSocket

> **Chương:** Thực hành tổng hợp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — Hiểu hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải.

Đến cuối phần nền tảng, mục tiêu không chỉ là gọi được một URL và in ra JSON. Bạn cần giải thích **một request đi qua những bước nào**, **server thực sự đã trả gì**, **client hiểu phản hồi ra sao** và **vì sao hai lần gọi cùng endpoint có thể cho kết quả khác nhau**. Từ nền tảng đó, bạn có thể chọn hướng học tiếp theo: lập trình HTTP client Java chắc chắn hơn, thiết kế REST API, xây luồng sự kiện một chiều với Server-Sent Events (SSE), hoặc giao tiếp hai chiều qua WebSocket.

Bài này gồm bản đồ tư duy tổng kết, một phòng thí nghiệm HTTP chạy tại máy bằng Java và `curl`, sau đó là tiêu chí chọn công nghệ và lộ trình luyện tập. Các ví dụ sử dụng dữ liệu giả, không yêu cầu tài khoản hay API bên ngoài.

## 1. Một request-response gồm những lớp nào?

Khi ứng dụng Java hoặc trình duyệt gọi `https://api.example.test:443/v1/items?page=2`, có thể mô tả hành trình bằng sơ đồ:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant N as DNS / kết nối / TLS
    participant P as Proxy / Gateway (nếu có)
    participant S as HTTP server
    C->>N: Phân giải tên, thiết lập kết nối và TLS nếu dùng HTTPS
    N-->>C: Kết nối sẵn sàng
    C->>P: HTTP request: method, target, header, body
    P->>S: Chuyển tiếp theo định tuyến/chính sách
    S-->>P: HTTP response: status, header, body
    P-->>C: Phản hồi sau xử lý trung gian
    Note over C: Kiểm tra status, header, body, cache, redirect
```

Proxy/gateway có thể không tồn tại hoặc nhiều tầng, và các bước được tối ưu/tái sử dụng tùy phiên bản HTTP. Các lần gọi tiếp theo có thể dùng lại kết nối, lấy phản hồi từ cache hoặc bị redirect sang URL khác. Với HTTPS, DNS/kết nối/TLS có thể lỗi **trước khi có bất kỳ HTTP status code nào**.

### 1.1. Bảy thành phần phải đọc thành thạo

| Thành phần | Câu hỏi phải trả lời được | Bẫy thường gặp |
|---|---|---|
| **URL** | Scheme, host, port, path và query được hiểu thế nào? | Nhầm path/query với origin; đưa credential vào URL |
| **Method** | `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE` hàm ý gì? | Nhầm “idempotent” với “luôn trả cùng status” |
| **Status code** | Server báo thành công, redirect, lỗi client hay lỗi server? | Xem `304` là lỗi; nghĩ `fetch`/Java luôn ném exception khi gặp `4xx` |
| **Header** | Client yêu cầu gì và server hướng dẫn xử lý ra sao? | Nhầm `Accept` với `Content-Type`; bỏ qua `Cache-Control`/`Location` |
| **Body** | Payload thuộc định dạng nào, có hợp đồng schema không? | Đọc JSON khi status `204` không có body; bỏ qua lỗi charset/encoding |
| **Phiên bản HTTP** | HTTP/1.1, HTTP/2, HTTP/3 khác gì ở lớp truyền tải? | Nghĩ HTTP/2 đổi ý nghĩa `200`, `GET` hay `ETag` |
| **Kết nối** | DNS/TCP/TLS/QUIC, timeout và đóng/tái sử dụng kết nối ảnh hưởng thế nào? | Gọi mọi lỗi `Failed to connect` là HTTP `500` |

Ví dụ dạng văn bản của **HTTP/1.1**:

```http
GET /v1/items?page=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
User-Agent: DemoClient/1.0

```

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60
Vary: Accept-Encoding
ETag: "items-page-2-v1"

{"items":[{"id":7,"name":"Notebook"}],"page":2}
```

Trong HTTP/2 và HTTP/3, thông điệp không được truyền dưới dạng các dòng văn bản như trên; giao thức có khung nhị phân và các pseudo-header như `:method`, `:path`, `:scheme`, `:authority`. **Ngữ nghĩa** method/status/header ứng dụng về cơ bản vẫn được giữ. HTTP/2 hỗ trợ multiplex nhiều stream trên một kết nối; HTTP/3 chạy trên QUIC thay vì TCP. Cả hai không biến một HTTP API thành WebSocket.

**Chi tiết URL dễ quên:** Fragment như `#section` dùng ở phía client và **không nằm trong HTTP request target** khi client gọi server; path và query thì có thể được gửi. Với một origin, bộ ba scheme + host + port quyết định khác nguồn gốc hay không; thay đổi path không làm thay đổi origin.

## 2. Những quy tắc HTTP cần mang theo khi học sâu

### 2.1. Chọn method theo ngữ nghĩa

| Method | Ý nghĩa điển hình | Safe? | Idempotent theo ngữ nghĩa HTTP? |
|---|---|---|---|
| `GET` | Đọc trạng thái/biểu diễn tài nguyên | Có | Có |
| `HEAD` | Nhận metadata tương ứng với `GET`, không nhận body phản hồi | Có | Có |
| `POST` | Gửi dữ liệu để xử lý/tạo tài nguyên theo hợp đồng endpoint | Không | Không mặc định |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên ở URI đích | Không | Có |
| `PATCH` | Áp dụng thay đổi một phần | Không | Không mặc định |
| `DELETE` | Yêu cầu xóa ánh xạ/tài nguyên đích | Không | Có |

*Safe* nghĩa là client không yêu cầu tác dụng phụ thay đổi trạng thái hệ thống; *idempotent* nghĩa là lặp lại nhiều lần một request giống nhau có **tác dụng dự kiến** tương đương một lần. Không có nghĩa mọi lần đều trả cùng status/body: một `DELETE` thành công có thể trả `204` lần đầu và `404` lần sau nhưng vẫn mang tính idempotent theo ý nghĩa trạng thái cuối cùng. Với `POST` tạo thanh toán, muốn retry an toàn có thể cần cơ chế **Idempotency-Key do server hỗ trợ**; client tự gửi header không đủ nếu server không thực hiện chống trùng.

### 2.2. Diễn giải status code và body

| Nhóm / mã | Diễn giải thực tế |
|---|---|
| `1xx` | Thông tin trung gian; ví dụ `100 Continue` và `101 Switching Protocols` trong các trường hợp thích hợp |
| `200 OK` | Request được xử lý thành công; body có thể chứa biểu diễn |
| `201 Created` | Đã tạo tài nguyên; thường dùng `Location` chỉ đến tài nguyên mới |
| `204 No Content` | Thành công nhưng **không có response body** |
| `206 Partial Content` | Trả một phần nội dung theo yêu cầu range |
| `301` / `302` | Redirect có lịch sử hành vi đổi method khi client theo redirect; không nên giả định bảo toàn `POST` trong mọi client |
| `307` / `308` | Redirect yêu cầu giữ nguyên method và body khi thực hiện redirect |
| `304 Not Modified` | Phản hồi kiểm tra cache có điều kiện; **không mang body**, không phải một redirect đến địa chỉ mới |
| `400` / `401` / `403` / `404` | Sai request / cần xác thực hợp lệ / từ chối quyền / không tìm thấy tài nguyên |
| `406` / `415` | Không đáp ứng biểu diễn được chấp nhận / media type request không được hỗ trợ |
| `429` | Quá nhiều request; cân nhắc `Retry-After`, giới hạn tốc độ và backoff |
| `500` / `502` / `503` / `504` | Lỗi server / gateway nhận phản hồi không hợp lệ / tạm không sẵn sàng / gateway timeout |

Ứng dụng Java `HttpClient` nhận được `HttpResponse` khi máy chủ trả `404` hay `500`: bạn thường phải **tự kiểm tra `response.statusCode()`**. Một exception như `ConnectException`, `UnknownHostException` hoặc `HttpTimeoutException` thường là vấn đề thiết lập/giao tiếp mạng, **không phải response có status code**. Đối với `fetch` ở trình duyệt, HTTP `4xx`/`5xx` thông thường cũng không tự làm Promise reject, nhưng lỗi mạng/CORS có thể làm reject.

### 2.3. Hiểu header theo nhóm mục đích

- **Content negotiation:** `Accept` mô tả response media type mà client chấp nhận; `Content-Type` mô tả kiểu nội dung đang gửi. Ví dụ: client đặt `Accept: application/json` nhưng gửi request body với `Content-Type: text/plain` là hai thông tin khác nhau. `Accept-Language`, `Accept-Encoding` và `Content-Encoding` tham gia chọn ngôn ngữ/nén.
- **Cache:** `Cache-Control` quyết định khả năng và thời hạn sử dụng lại; `ETag` và `If-None-Match` hỗ trợ kiểm tra phiên bản; `Last-Modified` và `If-Modified-Since` là cơ chế tương tự theo thời gian. `Vary` thông báo chiều của request header ảnh hưởng lựa chọn representation.
- **Redirect:** `Location` có thể chứa URL tương đối hoặc tuyệt đối; cần kiểm tra hop trung gian và khả năng thay method, chuyển host, chuyển HTTPS xuống HTTP. Client không nên tự chuyển tiếp thông tin xác thực cho đích không tin cậy.
- **Xác thực / điều khiển:** `Authorization` và `Cookie` có thể chứa bí mật; `WWW-Authenticate` giúp hiểu `401`. CORS header là cơ chế trình duyệt kiểm soát việc script đọc phản hồi cross-origin, không phải phân quyền thay cho backend.
- **Quan sát:** Request ID, trace ID và thời gian xử lý hỗ trợ chẩn đoán, nhưng cần che token, session, query chứa dữ liệu cá nhân khi xuất log/HAR.

**Quan hệ cache quan trọng:**

```mermaid
flowchart LR
  A[GET tài nguyên] --> B[Server trả 200 + ETag]
  B --> C[Client lưu biểu diễn nếu cache policy cho phép]
  C --> D[GET + If-None-Match]
  D --> E{ETag còn phù hợp?}
  E -->|Có| F[304, không có body mới]
  E -->|Không| G[200 + body/ETag mới]
```

`304` chỉ có ý nghĩa khi client có biểu diễn đã lưu để tái sử dụng theo quy tắc cache. `curl` thông thường **không tự vận hành HTTP cache như trình duyệt**: gửi `If-None-Match` thủ công rồi nhận `304` chỉ để quan sát giao thức; `curl` sẽ không tự ghép body cũ cho bạn.

## 3. Phòng thí nghiệm tổng hợp bằng Java và curl

### 3.1. Mục tiêu và chuẩn bị

Dựng một server HTTP nhỏ chạy tại `127.0.0.1:8085`, không có tài khoản hay dữ liệu thật. Qua một endpoint, bạn sẽ quan sát **GET + ETag + 304**, **content negotiation + 406**, **POST JSON + 201/415**, **method không được hỗ trợ + 405**, và **redirect + 307**. Bài này minh họa HTTP/1.1 tại máy; không cố mô phỏng đầy đủ TLS, HTTP/2, HTTP/3 hoặc production API.

Cần JDK 11 trở lên và `curl`. Trên Windows PowerShell phiên bản cũ, dùng `curl.exe` để chắc chắn gọi chương trình curl thay vì bí danh PowerShell. Các lệnh minh họa bên dưới dùng cú pháp Bash; có thể chạy trong Git Bash hoặc điều chỉnh dấu nháy/đường nối dòng nếu dùng shell khác.

Tạo file thực hành **riêng ở môi trường của người học** với tên `HttpJourneyLab.java`, chứa:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class HttpJourneyLab {
    private static final String ETAG = "\"items-v1\"";

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8085), 0);

        server.createContext("/items", HttpJourneyLab::items);
        server.createContext("/legacy-items", HttpJourneyLab::redirect);

        server.start();
        System.out.println("Listening at http://127.0.0.1:8085");
    }

    private static void items(HttpExchange x) throws IOException {
        if (!"/items".equals(x.getRequestURI().getPath())) {
            send(x, 404, "application/problem+json",
                    "{\"detail\":\"Not found\"}");
            return;
        }

        String method = x.getRequestMethod();
        if ("GET".equals(method)) {
            String accept = x.getRequestHeaders()
                    .getFirst("Accept");
            String normalized = accept == null
                    ? "*/*"
                    : accept.toLowerCase(Locale.ROOT);

            // Chỉ mô phỏng hai biểu thức Accept phổ biến.
            if (!(normalized.contains("application/json")
                    || normalized.contains("*/*"))) {
                send(x, 406, "application/problem+json",
                        "{\"detail\":\"Only JSON is available\"}");
                return;
            }

            x.getResponseHeaders().set("ETag", ETAG);
            x.getResponseHeaders().set(
                    "Cache-Control", "private, max-age=0, must-revalidate");
            x.getResponseHeaders().set("Vary", "Accept");

            if (ETAG.equals(x.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                x.sendResponseHeaders(304, -1);
                x.close();
                return;
            }

            send(x, 200, "application/json",
                    "{\"items\":[{\"id\":1,\"name\":\"Book\"}]}");
            return;
        }

        if ("POST".equals(method)) {
            String type = x.getRequestHeaders()
                    .getFirst("Content-Type");
            String mediaType = type == null ? ""
                    : type.split(";", 2)[0].trim();
            if (!"application/json".equalsIgnoreCase(mediaType)) {
                send(x, 415, "application/problem+json",
                        "{\"detail\":\"Send application/json\"}");
                return;
            }

            // Demo chỉ kiểm tra media type, chưa validate JSON/schema.
            x.getRequestBody().readAllBytes();
            x.getResponseHeaders().set("Location", "/items/2");
            send(x, 201, "application/json", "{\"id\":2}");
            return;
        }

        x.getResponseHeaders().set("Allow", "GET, POST");
        send(x, 405, "application/problem+json",
                "{\"detail\":\"Method not allowed\"}");
    }

    private static void redirect(HttpExchange x) throws IOException {
        x.getResponseHeaders().set("Location", "/items");
        x.sendResponseHeaders(307, -1);
        x.close();
    }

    private static void send(HttpExchange x, int status,
                             String type, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", type + "; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

**Giới hạn có chủ đích:** Đây là server mô phỏng để đọc HTTP. Nó chưa phân tích JSON, chưa có lưu trữ, giới hạn kích thước body, kiểm soát đồng thời, xác thực hay xử lý `Accept`/`If-None-Match` đầy đủ theo đặc tả. Không sao chép nguyên mô hình xử lý này vào môi trường production. `HttpServer` trong JDK phục vụ mục đích thử nghiệm/gỡ lỗi đơn giản.

Biên dịch và chạy ở terminal thứ nhất:

```bash
javac HttpJourneyLab.java
java HttpJourneyLab
```

Nếu JDK/môi trường yêu cầu khai báo module `jdk.httpserver`, dùng `javac --add-modules jdk.httpserver HttpJourneyLab.java` và `java --add-modules jdk.httpserver HttpJourneyLab`.

### 3.2. Thử từng hành vi và giải thích kết quả

**Thí nghiệm 1 — GET và đọc thông điệp:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Accept: application/json'
```

Kỳ vọng: `200 OK`, `Content-Type: application/json; charset=utf-8`, `ETag: "items-v1"`, `Cache-Control`, `Vary: Accept` và JSON. Dấu `-i` cho thấy cả response header lẫn body. Hãy chỉ ra request dùng method nào, server dùng định dạng gì và ETag có tác dụng gì.

**Thí nghiệm 2 — Conditional request và 304:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'If-None-Match: "items-v1"'
```

Kỳ vọng: `304 Not Modified`, có `ETag` nhưng **không có body mới**. Đây là minh họa một lần kiểm tra cache; `curl` không tự giữ body của thí nghiệm 1.

**Thí nghiệm 3 — Content negotiation:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Accept: text/plain'
```

Kỳ vọng: `406 Not Acceptable`. Server lab chỉ cung cấp JSON và từ chối biểu diễn `text/plain`. Nếu server có thêm biểu diễn text, nó có thể chọn biểu diễn phù hợp thay vì trả `406`.

**Thí nghiệm 4 — Sai media type request:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Content-Type: text/plain' --data 'hello'
```

`--data` khiến curl dùng `POST` nếu không chỉ định method khác. Kỳ vọng: `415 Unsupported Media Type` vì endpoint yêu cầu body được khai báo là JSON. Đây là kiểm tra **Content-Type của request**, không phải kiểm tra `Accept`.

**Thí nghiệm 5 — Tạo tài nguyên giả lập:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Content-Type: application/json' --data '{"name":"Pen"}'
```

Kỳ vọng: `201 Created`, `Location: /items/2`, body `{"id":2}`. Trong lab, server chưa thật sự lưu hoặc validate đối tượng; hãy phân biệt việc **quan sát status** với việc chứng minh một thao tác nghiệp vụ đã tồn tại bền vững.

**Thí nghiệm 6 — Method không hỗ trợ:**

```bash
curl -i -X DELETE 'http://127.0.0.1:8085/items'
```

Kỳ vọng: `405 Method Not Allowed` và `Allow: GET, POST`. Đừng nhầm với `404`: resource path tồn tại nhưng method này không được handler hỗ trợ.

**Thí nghiệm 7 — Redirect và bảo toàn method:**

```bash
curl -i 'http://127.0.0.1:8085/legacy-items'
curl -i -L 'http://127.0.0.1:8085/legacy-items'
```

Lệnh đầu cho thấy `307 Temporary Redirect` cùng `Location: /items`. Lệnh thứ hai làm client theo redirect, nên thấy cả phản hồi redirect và phản hồi cuối khi dùng `-i -L`. Với `307`, nếu request ban đầu là `POST`, client tuân thủ phải giữ method và body khi chuyển đích; 301/302 có lịch sử cách xử lý khác nhau tùy client. Khi thử redirect với xác thực thật, phải kiểm soát đích và cách client gửi lại credential.

**Thí nghiệm 8 — Chỉ đo status và thời gian:**

```bash
curl -sS -o /dev/null -w 'status=%{http_code} time=%{time_total}s\n' 'http://127.0.0.1:8085/items'
```

Lệnh này phù hợp trong Bash; trên Windows có thể thay `/dev/null` bằng `NUL`. Nó chỉ in một số metadata; không thay thế trace chi tiết khi cần phân tích DNS/TLS/proxy. Lab chạy HTTP trên loopback, vì vậy **không có phiên TLS** để quan sát ở endpoint này.

### 3.3. Đọc response bằng Java HttpClient

Tạo `HttpJourneyClient.java` để so sánh với `curl`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpJourneyClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:8085/items"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("ETag: " +
                response.headers().firstValue("ETag").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

Chạy:

```bash
javac HttpJourneyClient.java
java HttpJourneyClient
```

Nhận xét cần rút ra: Java trả đối tượng phản hồi với `statusCode()` và `headers()`; code sử dụng `BodyHandlers.ofString()` để đọc body. Nếu muốn xử lý JSON thực, cần parser phù hợp và kiểm tra `Content-Type`, charset, schema. Với payload rất lớn hoặc luồng kéo dài, không nên mặc định đọc tất cả nội dung vào một `String`.

**Bài mở rộng có tiêu chí:** Sửa client thành ba yêu cầu có header `If-None-Match`, `Accept: text/plain` và request đến `/legacy-items`. Ghi lại status/body của mỗi lần. Bật `followRedirects(HttpClient.Redirect.NORMAL)` để quan sát khác biệt, nhưng xác định rõ chính sách redirect của ứng dụng thật trước khi tự động bật.

### 3.4. Từ kết quả lab sang nguyên tắc ứng dụng thật

| Quan sát ở lab | Câu hỏi khi đưa vào dự án |
|---|---|
| `200` với JSON | Schema có ổn định? Client xử lý field thiếu/thừa, lỗi parse và charset thế nào? |
| `201` với `Location` | Resource có thực sự tồn tại? Retry POST có tạo trùng không? |
| `304` | Client có cache để tái sử dụng? `Vary` và quyền riêng tư được xử lý ra sao? |
| `406` và `415` | Có hợp đồng `Accept`/`Content-Type` rõ ràng? Message lỗi có chuẩn không? |
| `307` | Có redirect loop? Có đổi host? Client có bảo toàn method và bảo vệ token không? |
| `405` | Endpoint công bố method nào? Response `Allow` có đúng? |
| Timeout/connection reset | Request đã tới server chưa? Có an toàn khi tự retry không? |
| `ETag`/`Cache-Control` | Cache ở client/proxy có thể lưu dữ liệu nhạy cảm không? |

## 4. Định hướng 1: Chuyên sâu HTTP client trong Java

Hướng này phù hợp khi bạn tích hợp API của hệ thống khác, gọi microservice, xây SDK, viết batch job hoặc cần client chạy ổn định trước lỗi mạng. Từ lab, mở rộng theo một chuỗi câu hỏi kỹ thuật:

1. **Lập request đúng:** URI encoding, method, request header, `BodyPublishers`, JSON serialization, xác thực qua kênh an toàn, không hard-code secret.
2. **Đọc response đúng:** status code, `Content-Type`, `BodyHandlers`, JSON/schema, response có hoặc không có body, các nhánh `4xx`/`5xx`.
3. **Kiểm soát thời gian:** connect timeout khác tổng thời gian request; quy định deadline, cancellation và cách giải phóng tài nguyên.
4. **Redirect và bảo mật:** lựa chọn chính sách theo redirect, host/scheme, chuyển tiếp header nhạy cảm và giới hạn số hop.
5. **Retry thông minh:** phân biệt lỗi kết nối, timeout, `429`/`503` với lỗi cố định; exponential backoff, jitter, `Retry-After`, idempotency. Không tự động retry POST thanh toán nếu server chưa bảo đảm chống trùng.
6. **Tải và tài nguyên:** connection reuse, HTTP/2 khi khả dụng, giới hạn concurrency, bất đồng bộ `sendAsync`, streaming body và backpressure.
7. **Quan sát:** request/correlation ID, thời gian, status, phân loại lỗi; không ghi nguyên `Authorization`, cookie, mã xác thực hay dữ liệu cá nhân trong log.

Một wrapper HTTP client đáng dùng nên có policy rõ ràng về timeout, retry, redirect và cách chuyển lỗi. Ví dụ `sendAsync` trả về `CompletableFuture` giúp xử lý bất đồng bộ, nhưng **bất đồng bộ không có nghĩa tự động nhanh hơn** trong mọi workload, cũng không loại bỏ nhu cầu giới hạn số request đồng thời.

**Dự án luyện tập:** Viết `CatalogApiClient` gọi một API giả lập; đọc JSON, hỗ trợ timeout và hủy request, không retry các thao tác không idempotent, thu metric `method/route/status/duration`. Thử bằng một server trả lần lượt `200`, `429` với `Retry-After`, `500` và ngắt kết nối. Đầu ra đánh giá là bảng quyết định “retry hay không, vì sao”, kèm log đã che dữ liệu nhạy cảm.

## 5. Định hướng 2: Thiết kế REST API

**REST** là một phong cách kiến trúc dùng tài nguyên, biểu diễn và các ràng buộc như giao diện thống nhất, stateless và khả năng cache. HTTP là giao thức có các method và header cụ thể. API JSON gọi qua HTTP **không tự động trở thành REST đầy đủ** chỉ vì URL có danh từ.

Nên học theo các trục:

| Trục | Nội dung cần thực hành |
|---|---|
| **Resource modeling** | `/orders`, `/orders/{orderId}`, danh sách, tài nguyên con, quan hệ; chọn URI ổn định |
| **Method semantics** | `GET` đọc, `POST` tạo/xử lý, `PUT` thay thế, `PATCH` sửa một phần, `DELETE` xóa; xử lý retry |
| **Response contract** | `201 + Location`, `204` khi không có body, `400/401/403/404/409/422` theo ngữ nghĩa; lỗi nhất quán |
| **Representation** | `Content-Type`, `Accept`, schema, versioning, pagination, filter/sort, charset |
| **Caching & concurrency** | `ETag`, `If-None-Match`, `If-Match`, `304` và `412 Precondition Failed` khi dùng precondition |
| **Security & operations** | Authn/authz, rate limiting, idempotency, cache dữ liệu riêng, trace, tài liệu API, kiểm thử hợp đồng |

Ví dụ API quản lý đơn hàng:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"items":[{"sku":"BOOK-1","quantity":1}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":42,"status":"created"}
```

Tiếp đó, `GET /v1/orders/42` có thể trả `200` cùng `ETag: "order-42-v3"`; khi cập nhật có thể sử dụng `If-Match` để tránh ghi đè thay đổi đồng thời, nếu server có triển khai precondition đúng. Đây là bài tập nối **method + status + header + body + cache** thành một hợp đồng có ý nghĩa.

**Dự án luyện tập:** Thiết kế API quản lý task hoặc đơn hàng gồm collection/item, phân trang, bộ lọc, lỗi có cấu trúc, xác thực/ủy quyền, ETag và kiểm thử những trường hợp cạnh tranh cập nhật. Viết tài liệu OpenAPI và test cả trường hợp lỗi/redirect, không chỉ luồng `200`.

## 6. Định hướng 3: SSE cho cập nhật một chiều từ server

**Server-Sent Events (SSE)** dùng **phản hồi HTTP kéo dài** để server gửi liên tiếp các event tới client; hướng dữ liệu chính là **server → client**. Trong trình duyệt, `EventSource` hỗ trợ tiếp nhận event theo format `text/event-stream` và thường tự thử kết nối lại theo quy tắc giao thức. Các yêu cầu từ client lên server như tạo lệnh, bình luận hoặc cập nhật dữ liệu vẫn có thể dùng một HTTP request riêng (`POST`/`PUT`...).

SSE hợp cho tiến độ tác vụ, thông báo, trạng thái xử lý, số liệu cập nhật không cần gửi liên tục theo hai chiều. Ví dụ thông điệp (những dòng trống phân tách event):

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache

id: 41
event: progress
data: {"percent":20}

id: 42
event: progress
data: {"percent":50}

: keep-alive comment

```

`id` là mã sự kiện mà server có thể dùng cho nối lại; dòng `event: progress` đặt tên loại event; một hoặc nhiều dòng `data:` tạo dữ liệu event; dòng bắt đầu bằng dấu hai chấm là comment và không phát sinh event trong JavaScript. Khi kết nối bị ngắt, client hỗ trợ SSE có thể gửi `Last-Event-ID` trong lần thử nối lại; **server phải có logic lưu/đọc lại sự kiện** nếu muốn tránh bỏ sót. Không mặc định xem SSE là cơ chế giao hàng chính xác một lần.

Client trình duyệt:

```javascript
const stream = new EventSource("/events");

stream.addEventListener("progress", (event) => {
  const value = JSON.parse(event.data);
  console.log("Progress:", value.percent);
});

stream.onerror = () => {
  console.log("SSE gặp sự cố; kiểm tra kết nối và chính sách retry");
};

// Khi không còn cần nhận sự kiện:
// stream.close();
```

Các điểm phải học thêm:

- **Streaming thực sự:** Server flush từng event, không đợi gửi hết response; gateway/proxy/CDN có thể đệm dữ liệu và gây cảm giác “không realtime”.
- **Reconnect:** Event ID, chính sách lưu lại event, khoảng cách reconnect, loại bỏ event trùng và thứ tự.
- **Quyền truy cập:** Request SSE vẫn cần xác thực/phân quyền; CORS có thể áp dụng khi `EventSource` gọi khác origin. API `EventSource` thông thường không cho tự đặt mọi request header như `fetch`; cần thiết kế xác thực tương thích.
- **Hiệu năng:** Kết nối lâu, giới hạn kết nối/stream và timeout của proxy; HTTP/2 multiplex có thể hỗ trợ tốt hơn trong một số triển khai.
- **Vận hành:** Server có cơ chế dừng khi client ngắt, heartbeat phù hợp và giới hạn tài nguyên. Không ghi bí mật vào data event/log.

**Dự án luyện tập:** Tạo tác vụ xử lý giả, `POST /jobs` trả `202 Accepted` và ID; `GET /jobs/{id}/events` gửi SSE cập nhật 0–100%. Kiểm tra ngắt mạng/nối lại, event trùng, proxy buffering và cơ chế chấm dứt stream. Dùng `GET /jobs/{id}` làm nguồn lấy trạng thái hiện tại khi cần đối soát.

## 7. Định hướng 4: WebSocket cho giao tiếp hai chiều

**WebSocket** thiết lập một phiên truyền thông có khả năng gửi thông điệp theo **cả hai chiều** trên kết nối tồn tại lâu. Trong hình thức phổ biến qua HTTP/1.1, client gửi **HTTP Upgrade handshake**, server chấp thuận bằng `101 Switching Protocols`; sau đó dữ liệu là **WebSocket frame**, không còn mỗi message là một HTTP request/response với status code riêng.

Ví dụ HTTP/1.1 WebSocket handshake giản lược:

```http
GET /ws HTTP/1.1
Host: api.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.test

```

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

```

Đây là cơ chế upgrade **HTTP/1.1**. WebSocket cũng có cách thiết lập trên HTTP/2 (extended `CONNECT`) và các môi trường giao thức mới có hỗ trợ, nên không kết luận mọi WebSocket luôn dùng status `101` theo cùng cách.

Ví dụ client trình duyệt:

```javascript
const socket = new WebSocket("wss://api.example.test/ws");

socket.addEventListener("open", () => {
  socket.send(JSON.stringify({ type: "subscribe", channel: "orders" }));
});

socket.addEventListener("message", (event) => {
  console.log("Message:", event.data);
});

socket.addEventListener("close", (event) => {
  console.log("Socket closed:", event.code, event.reason);
});
```

WebSocket thích hợp cho chat, cộng tác trực tiếp, trạng thái hiện diện, công cụ tương tác hoặc mô hình cần cả hai phía chủ động gửi dữ liệu. Nó cần nhiều thiết kế ở lớp ứng dụng hơn một HTTP `GET`:

1. **Message contract:** `type`, version, payload, lỗi ứng dụng, định danh message và thứ tự xử lý.
2. **Lifecycle:** handshake, xác thực, ping/pong ở tầng giao thức, đóng phiên, reconnect, resume sau ngắt.
3. **Flow control:** giới hạn số message, kích thước, tốc độ và quản lý client tiêu thụ chậm.
4. **Scale:** quản lý kết nối lâu dài, cân bằng tải, broadcast giữa nhiều node, pub/sub khi cần.
5. **Security:** dùng `wss://` trên mạng không tin cậy; kiểm tra `Origin` cho browser connection, xác thực và phân quyền **trên server**. WebSocket API của browser không tuân CORS theo đúng cơ chế `fetch`; kiểm tra Origin một mình không xác thực được non-browser client. Tránh đặt bearer token trong query URL vì URL có thể bị log.

**Dự án luyện tập:** Xây phòng chat nhỏ với sự kiện `join`, `message`, `leave`; mô phỏng mất kết nối, client gửi quá nhanh, session hết hạn và reconnect. Viết quy tắc tránh xử lý message trùng nếu ứng dụng yêu cầu bảo toàn thao tác. Không dùng WebSocket chỉ vì “realtime” khi nhu cầu thực tế chỉ là đọc trạng thái theo chu kỳ dài.

## 8. Chọn HTTP request-response, REST, SSE hay WebSocket?

Đây **không phải bốn lựa chọn hoàn toàn thay thế nhau**. HTTP client là phía gửi request; REST là phong cách thiết kế API; SSE là mô hình stream sự kiện một chiều trên HTTP; WebSocket là giao thức hai chiều. Một sản phẩm có thể kết hợp nhiều công nghệ.

| Nhu cầu chính | Phương án thường phù hợp | Vì sao |
|---|---|---|
| Tải danh sách, tạo/sửa/xóa bản ghi, gọi API đối tác | HTTP request-response với hợp đồng REST/HTTP phù hợp | Request rõ ràng, status/header/cache quen thuộc, công cụ hỗ trợ rộng |
| Cần làm HTTP client Java ổn định khi mạng lỗi | Học sâu `java.net.http.HttpClient` trước | Timeout, retry, redirect, concurrency, body streaming là nền tảng |
| Client thỉnh thoảng hỏi “có gì mới?” | HTTP polling với khoảng hợp lý | Đơn giản, dễ cache và vận hành khi nhu cầu không cao |
| Server liên tục gửi thông báo/tiến độ tới trình duyệt | SSE | Một chiều, định dạng event rõ, tận dụng HTTP |
| Cả client và server liên tục gửi thông điệp chủ động | WebSocket | Kênh hai chiều có độ trễ thấp sau khi thiết lập |
| Cần đọc tài nguyên hiện tại và nhận cập nhật | REST/HTTP `GET` + SSE hoặc WebSocket | GET lấy snapshot; stream nhận thay đổi; có thể đồng bộ lại sau khi mất kết nối |

Quyết định thường bắt đầu từ **hướng dữ liệu và yêu cầu khôi phục**: ai chủ động gửi, tần suất bao nhiêu, có cần replay hay không, server có phải lưu trạng thái kết nối không, proxy hiện tại hỗ trợ điều gì và đội vận hành có khả năng giám sát kết nối dài hay không.

```mermaid
flowchart TD
    A[Ứng dụng cần trao đổi dữ liệu] --> B{Có cần nhận cập nhật liên tục?}
    B -->|Không| C[HTTP request-response / REST phù hợp]
    B -->|Có| D{Ai cần chủ động gửi?}
    D -->|Chủ yếu server đến client| E[SSE + HTTP cho thao tác]
    D -->|Cả hai chiều thường xuyên| F[WebSocket]
    C --> G[Chọn HTTP client + timeout/cache/retry]
    E --> H[Thiết kế reconnect và replay]
    F --> I[Thiết kế message protocol và flow control]
```

### Những câu hỏi phải trả lời trước khi chọn

- Hệ thống có thật sự cần cập nhật gần thời gian thực, hay polling 10–30 giây là đủ?
- Nếu mất mạng 30 giây, client cần **nhận lại mọi event**, hay chỉ cần snapshot mới nhất?
- Có bao nhiêu kết nối đồng thời? Proxy/CDN/load balancer và giới hạn timeout hiện tại ra sao?
- Dữ liệu có nhạy cảm không? Xác thực/ủy quyền khi kết nối lại được thực hiện ở đâu?
- Client là trình duyệt, mobile hay Java backend? Hỗ trợ HTTP/2, SSE, WebSocket và chính sách mạng khác nhau thế nào?
- Có cần gửi binary, điều khiển từ hai phía hoặc thứ tự message chặt chẽ không?

## 9. Lộ trình thực hành đề xuất sau module

Không nhất thiết học mọi kỹ thuật cùng lúc. Nên đi từ **HTTP chính xác** đến **lớp trừu tượng phù hợp với bài toán**.

| Chặng | Năng lực mục tiêu | Sản phẩm tự kiểm chứng |
|---|---|---|
| **A. Củng cố HTTP** | Tự đọc raw request-response, method/status/header/body, conditional cache, redirect, content negotiation, lỗi kết nối | Bảng kết quả các thí nghiệm 1–8; giải thích từng status mà không đoán |
| **B. HTTP client Java** | Timeout, redirect policy, JSON/schema, retry/idempotency, async, observability | Client có test cho `2xx`, `4xx`, `5xx`, timeout, invalid JSON, redirect |
| **C. Thiết kế REST** | Resource, contract, validation, authentication, pagination, caching, concurrency control | API CRUD có OpenAPI, ETag và test hợp đồng |
| **D. Chọn realtime khi cần** | Hiểu chiều dữ liệu, SSE reconnect/replay, WebSocket lifecycle và xử lý message | Một ứng dụng tiến độ SSE **hoặc** chat WebSocket, có thử ngắt kết nối |

Dấu hiệu đủ vững để chuyển chặng: bạn có thể dự đoán status/header/body mong đợi, dựng một phép thử tái hiện, đọc log không làm lộ thông tin xác thực, và mô tả cách client phản ứng khi network fail hoặc server trả lỗi hợp lệ.

## 10. Bài tập tổng hợp và đáp án gợi ý

**Bài 1 — `204` nhưng client báo lỗi JSON.** Java client gọi `DELETE /items/7`, server trả `204 No Content`. Code đọc body rồi parse JSON và báo EOF. Vấn đề ở đâu?

**Gợi ý:** `204` thành công nhưng không có response body. Client cần xử lý theo status và hợp đồng endpoint trước khi parse JSON.

**Bài 2 — POST bị gửi lặp.** Một client `POST /payments` bị timeout sau khi gửi request. Client tự retry và có hai giao dịch. Vì sao?

**Gợi ý:** Timeout ở client không khẳng định server chưa xử lý. `POST` không idempotent mặc định; cần thiết kế khóa idempotency **có thực thi ở server**, theo dõi request và xử lý kết quả không chắc chắn.

**Bài 3 — `304` nhưng không có JSON.** Bạn tự thêm `If-None-Match` bằng `curl`, server trả `304`. Đây có phải lỗi server?

**Gợi ý:** Không. `304` là phản hồi kiểm tra cache, không có body; cần bản biểu diễn đã lưu để sử dụng lại. `curl` không tự làm việc này trong ví dụ thủ công.

**Bài 4 — Client gửi JSON nhưng server trả `415`.** Request có body JSON hợp lệ, nhưng `Content-Type` là `text/plain`. Sửa gì?

**Gợi ý:** Khai báo đúng `Content-Type: application/json` khi API thực sự nhận kiểu này. `Accept: application/json` không thay thế `Content-Type`.

**Bài 5 — Redirect mất body.** POST đăng nhập đi qua redirect `302`, một client chuyển sang GET và làm mất request body. Bạn sẽ kiểm tra gì?

**Gợi ý:** Kiểm tra status redirect, `Location`, hành vi follow redirect của client, tính tương thích của endpoint. Với redirect yêu cầu giữ method/body, `307`/`308` cung cấp ngữ nghĩa tương ứng; không chuyển tiếp credential tới host lạ.

**Bài 6 — Dashboard cần cập nhật tiến độ 2 giây/lần.** Người dùng chỉ nhận tiến độ, còn thao tác bấm “Start” gửi một lần. Có bắt buộc WebSocket không?

**Gợi ý:** Không. `POST` để bắt đầu tác vụ và SSE hoặc polling để nhận tiến độ có thể đơn giản hơn. Nếu cần hai chiều liên tục hoặc điều khiển tương tác, cân nhắc WebSocket.

**Bài 7 — Kết nối SSE rớt ở event số 40.** Sau reconnect, client bắt đầu nhận event 45. Muốn không bỏ sót event 41–44 cần điều gì?

**Gợi ý:** Event ID và server có cơ chế lưu/khôi phục/replay; client xử lý trùng lặp/đối soát với snapshot. Tự reconnect không bảo đảm sẽ phát lại dữ liệu đã bỏ lỡ.

**Bài 8 — WebSocket đã kết nối nhưng không nhận `HTTP 200` cho mỗi tin nhắn.** Có phải hệ thống lỗi HTTP?

**Gợi ý:** Không. Sau handshake, message được trao đổi dưới dạng WebSocket frame. Ứng dụng tự định nghĩa ack/lỗi/message ID nếu cần; HTTP status chỉ thuộc giai đoạn thiết lập giao thức phù hợp.

## 11. Bản tự đánh giá cuối module

Đánh dấu khi có thể **giải thích và trình diễn bằng ví dụ**, không chỉ thuộc định nghĩa:

- [ ] Tôi tách được DNS/kết nối/TLS lỗi với HTTP response mang status `4xx`/`5xx`.
- [ ] Tôi đọc được URL, method, status, header, body và biết HTTP/2/3 giữ ngữ nghĩa HTTP dù cách truyền khác HTTP/1.1.
- [ ] Tôi phân biệt safe, idempotent và có thể retry an toàn cho một thao tác nghiệp vụ cụ thể.
- [ ] Tôi biết khi nào cần `Accept`, `Content-Type`, `Content-Encoding`, và giải thích `406` khác `415`.
- [ ] Tôi phân biệt `Cache-Control`, `ETag`, `If-None-Match`, `Vary` và ý nghĩa `304`.
- [ ] Tôi kiểm tra được từng hop redirect; hiểu rủi ro thay method và rò rỉ thông tin xác thực.
- [ ] Tôi cấu hình được timeout/redirect trong Java HTTP client và đọc `statusCode()`, `headers()`, `body()`.
- [ ] Tôi có thể quan sát request bằng `curl`/Network/log mà không làm lộ token, cookie hoặc dữ liệu cá nhân.
- [ ] Tôi biết REST liên quan đến thiết kế tài nguyên và ngữ nghĩa HTTP, không chỉ JSON.
- [ ] Tôi chọn được SSE cho luồng server → client, hoặc WebSocket khi cần luồng hai chiều, cùng phương án reconnect/khôi phục thích hợp.
- [ ] Tôi có thể tạo một thí nghiệm tối thiểu để chứng minh nhận định thay vì suy luận từ một dòng log.

**Kết luận học tập:** Nền tảng của tích hợp client-server là một chuỗi quyết định có kiểm chứng: **client tạo request đúng ngữ nghĩa → kết nối truyền được yêu cầu → server tạo response phù hợp → client xử lý status/header/body chính xác → cache, redirect, timeout và retry được kiểm soát**. Khi chuỗi này đã chắc, REST, SSE và WebSocket trở thành các công cụ để giải quyết nhu cầu cụ thể, thay vì những khái niệm phải chọn theo xu hướng.
