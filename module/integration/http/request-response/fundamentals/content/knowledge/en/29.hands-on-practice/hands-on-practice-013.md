# So sánh gọi trực tiếp với gọi qua reverse proxy hoặc gateway

> **Chương:** Thực hành tổng hợp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — hiểu hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải.

Một client gọi `GET /resource` trực tiếp đến backend và nhận `200 OK` sau 20 ms. Cũng client ấy gọi cùng route qua một gateway, nhận `200 OK` sau 35 ms. Lần khác, gateway trả `504 Gateway Timeout` trong khi gọi thẳng backend vẫn nhận `200`. Các kết quả này không nhất thiết mâu thuẫn: **đường đi HTTP, những bước xử lý trung gian, chính sách timeout và cách đo** đã khác nhau.

Bài học tập trung vào cách so sánh hai đường đi một cách kiểm chứng được. Bạn sẽ dựng một backend và một reverse proxy nhỏ bằng Java trên máy cá nhân, gửi yêu cầu bằng `curl`, đọc status/header/body, thử redirect, conditional request, JSON POST và timeout, rồi lập kết luận có giới hạn. Mọi endpoint trong ví dụ chỉ dùng `127.0.0.1` và dữ liệu giả.

## 1. Mục tiêu và câu hỏi cần trả lời

Sau bài này, bạn cần có thể:

1. Vẽ được hành trình **client → backend** và **client → gateway → backend**, giải thích ai là peer kết nối HTTP của client và ai thực sự xử lý nghiệp vụ.
2. Đối chiếu **method, URL/path/query, header, body, status, redirect, cache validator** giữa hai cách gọi.
3. Nhận biết metadata mà proxy thêm hoặc thay đổi, như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `Via` và request/trace ID.
4. Phân biệt **lỗi do backend trả** với **lỗi do gateway sinh ra**; lý giải tình huống `502 Bad Gateway`, `503 Service Unavailable` và `504 Gateway Timeout`.
5. Đo thời gian một cách công bằng; không nhầm `time_connect` của cuộc gọi qua gateway với thời gian kết nối từ gateway đến backend.
6. Thu thập bằng chứng chẩn đoán an toàn mà không công bố token, cookie, URL chứa dữ liệu cá nhân hoặc body nhạy cảm.

Đừng đặt câu hỏi “đi qua gateway có luôn chậm hơn không?” theo nghĩa tuyệt đối. Gateway tạo thêm bước xử lý nhưng cũng có thể giảm tải backend bằng connection pooling, compression, cache hoặc định tuyến gần client hơn. Phải dựa vào **cấu hình thực tế và điều kiện đo**, không kết luận từ tên thành phần.

## 2. Hai hành trình request-response khác nhau ở đâu?

### 2.1. Gọi trực tiếp

```mermaid
sequenceDiagram
    participant C as Client (curl/Java)
    participant B as Backend :18080
    C->>B: GET /resource + headers
    B-->>C: 200 + headers + JSON
```

Client kết nối trực tiếp đến địa chỉ mà backend lắng nghe. Backend nhìn thấy kết nối của client (hoặc tầng hạ tầng gần nhất). Với lab chạy nội bộ, không có reverse proxy chen giữa. Ở production, “gọi trực tiếp” cũng có thể vẫn đi qua load balancer, service mesh hoặc NAT; phải xác nhận sơ đồ mạng trước khi coi đây là kết nối trực tiếp tuyệt đối.

### 2.2. Gọi qua reverse proxy / API gateway

```mermaid
sequenceDiagram
    participant C as Client (curl/Java)
    participant G as Gateway :18081
    participant B as Backend :18080
    C->>G: GET /resource
    Note over G: Kiểm tra policy / có thể đổi header, path
    G->>B: GET /resource + forwarding headers
    B-->>G: 200 + JSON
    Note over G: Có thể đổi status, header, body hoặc cache
    G-->>C: 200 + JSON + gateway headers
```

Trong mô hình điển hình, gateway là **server đối với client** nhưng lại là **HTTP client đối với backend**. Vì vậy tồn tại hai đoạn truyền tải riêng:

- **Client ↔ gateway:** DNS, kết nối TCP/QUIC, TLS nếu có, timeout và các header được client gửi tới gateway.
- **Gateway ↔ backend:** địa chỉ upstream, kết nối riêng, HTTP version, timeout, số lần retry, chính sách cân bằng tải và xử lý lỗi riêng.

Một request HTTP đến gateway không bắt buộc tạo đúng một request đến backend. Gateway có thể trả ngay từ cache, từ chối bằng policy, retry upstream hoặc chọn backend khác. Ngược lại, khi backend trả response, gateway có thể giữ nguyên status/body hoặc thay đổi chúng theo cấu hình.

### 2.3. Reverse proxy và API gateway không hoàn toàn đồng nghĩa

**Reverse proxy** nhận yêu cầu thay mặt một hoặc nhiều server phía sau và chuyển tiếp/biến đổi theo cấu hình. **API gateway** thường xây trên vai trò proxy này, bổ sung các chính sách đặc thù API như xác thực, kiểm tra quyền, hạn mức, route theo version, request transformation, tracing hoặc caching. Cách phân biệt là theo trách nhiệm thực tế, không dựa vào nhãn sản phẩm: một Nginx/Envoy được cấu hình có thể làm nhiều việc vốn được gắn với API gateway.

| Thành phần / trách nhiệm | Gọi trực tiếp backend | Qua reverse proxy / gateway |
|---|---|---|
| Địa chỉ client gọi | Host/port của backend | Host/port của gateway |
| Peer kết nối trực tiếp của client | Backend hoặc tầng mạng gần backend | Gateway |
| Định tuyến | Backend chọn handler | Gateway chọn upstream, sau đó backend chọn handler |
| TLS | Có thể kết thúc ở backend | Có thể kết thúc ở gateway rồi kết nối tiếp bằng HTTP hoặc HTTPS |
| Xác thực/chính sách | Backend tự thực thi | Gateway có thể kiểm tra thêm; backend vẫn phải bảo vệ tài nguyên |
| Caching/compression | Có thể nằm ở backend/client | Có thể bổ sung ở gateway, CDN hoặc proxy |
| Status trả đến client | Thường do backend tạo | Có thể do backend **hoặc** gateway tạo |
| Log/tracing | Chủ yếu phía backend/client | Cần tương quan client → gateway → backend |

**Lưu ý về origin:** Nếu trình duyệt gọi `https://app.example.test/api` thay vì `https://api.example.test`, cấu hình proxy cùng origin có thể giúp tránh một trường hợp cross-origin cụ thể. CORS vẫn do chính sách trình duyệt và response header quyết định khi request thật sự cross-origin. Reverse proxy **không tự động giải quyết mọi lỗi CORS** và không thay thế xác thực/phân quyền của server.

## 3. Chuẩn bị phòng thí nghiệm local

### 3.1. Yêu cầu và sơ đồ chạy

Cần **JDK 11 trở lên** và `curl`. Trên Windows PowerShell, dùng `curl.exe` nếu lệnh `curl` là bí danh của PowerShell. Các lệnh shell nhiều dòng sau dùng dấu `\` của Bash; trên PowerShell có thể gõ trên một dòng hoặc chuyển sang đúng cú pháp PowerShell.

Lab sẽ chạy hai HTTP server trong **một chương trình Java**, nhưng trên hai địa chỉ nghe riêng:

| Thành phần | Địa chỉ | Vai trò |
|---|---|---|
| Backend | `http://127.0.0.1:18080` | Sinh status, header và JSON |
| Gateway | `http://127.0.0.1:18081` | Nhận request từ client, dùng Java `HttpClient` chuyển sang backend cố định |
| Client | `curl` ở máy của bạn | Gọi từng địa chỉ và đối chiếu kết quả |

Vì chạy cùng một máy, bài này **không đo được chi phí DNS/TLS hoặc độ trễ mạng của một kiến trúc production**. Gateway demo chỉ cho phép một tập header nhỏ và hai method `GET`/`POST`. Nó **không phải reverse proxy đầy đủ** để dùng công khai.

### 3.2. Một file Java chứa backend và gateway

Tạo file `DirectVsGatewayLab.java` trong thư mục thực hành riêng của bạn:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.Executors;

public class DirectVsGatewayLab {
    private static final String ETAG = "\"resource-v1\"";

    // Gateway là một HTTP client đối với backend.
    private static final HttpClient UPSTREAM_CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static void main(String[] args) throws IOException {
        HttpServer backend = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 18080), 0);
        backend.createContext("/", DirectVsGatewayLab::handleBackend);
        backend.setExecutor(Executors.newCachedThreadPool());

        HttpServer gateway = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 18081), 0);
        gateway.createContext("/", DirectVsGatewayLab::handleGateway);
        gateway.setExecutor(Executors.newCachedThreadPool());

        backend.start();
        gateway.start();
        System.out.println("Backend: http://127.0.0.1:18080");
        System.out.println("Gateway: http://127.0.0.1:18081");
    }

    private static void handleBackend(HttpExchange ex) throws IOException {
        String path = ex.getRequestURI().getPath();
        String method = ex.getRequestMethod();
        ex.getResponseHeaders().set("X-Lab-Origin", "backend");

        if ("/inspect".equals(path) && "GET".equals(method)) {
            boolean viaGateway = "true".equals(
                    ex.getRequestHeaders().getFirst("X-Lab-Gateway"));
            boolean hasForwardedHost = ex.getRequestHeaders()
                    .containsKey("X-Forwarded-Host");
            boolean hasForwardedFor = ex.getRequestHeaders()
                    .containsKey("X-Forwarded-For");

            String json = "{\"source\":\"backend\","
                    + "\"viaGateway\":" + viaGateway + ","
                    + "\"forwardedHostPresent\":" + hasForwardedHost + ","
                    + "\"forwardedForPresent\":" + hasForwardedFor + "}";
            sendJson(ex, 200, json);
            return;
        }

        if ("/resource".equals(path) && "GET".equals(method)) {
            String accept = ex.getRequestHeaders().getFirst("Accept");

            // Mô phỏng đơn giản: không phải parser Accept đầy đủ.
            if (accept != null
                    && !accept.contains("*/*")
                    && !accept.contains("application/json")) {
                sendJson(ex, 406,
                        "{\"error\":\"not_acceptable\"}");
                return;
            }

            ex.getResponseHeaders().set("ETag", ETAG);
            ex.getResponseHeaders().set(
                    "Cache-Control", "private, max-age=0, must-revalidate");
            ex.getResponseHeaders().set("Vary", "Accept");

            if (ETAG.equals(ex.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                sendBytes(ex, 304, new byte[0]);
                return;
            }

            sendJson(ex, 200,
                    "{\"id\":7,\"name\":\"Demo resource\"}");
            return;
        }

        if ("/redirect".equals(path) && "GET".equals(method)) {
            ex.getResponseHeaders().set("Location", "/resource");
            sendBytes(ex, 307, new byte[0]);
            return;
        }

        if ("/unavailable".equals(path) && "GET".equals(method)) {
            ex.getResponseHeaders().set("Retry-After", "2");
            sendJson(ex, 503,
                    "{\"error\":\"backend_unavailable\"}");
            return;
        }

        if ("/very-slow".equals(path) && "GET".equals(method)) {
            try {
                Thread.sleep(1400);
            } catch (InterruptedException err) {
                Thread.currentThread().interrupt();
                sendJson(ex, 503, "{\"error\":\"interrupted\"}");
                return;
            }
            sendJson(ex, 200, "{\"result\":\"slow_completed\"}");
            return;
        }

        if ("/echo".equals(path) && "POST".equals(method)) {
            String type = ex.getRequestHeaders()
                    .getFirst("Content-Type");
            boolean jsonType = type != null && type
                    .toLowerCase(Locale.ROOT)
                    .startsWith("application/json");
            if (!jsonType) {
                sendJson(ex, 415,
                        "{\"error\":\"unsupported_media_type\"}");
                return;
            }

            // Chỉ ghi nhận kích thước; không phản chiếu payload.
            int length = ex.getRequestBody().readAllBytes().length;
            sendJson(ex, 200,
                    "{\"receivedBytes\":" + length
                    + ",\"jsonContentType\":true}");
            return;
        }

        if (Set.of("/inspect", "/resource", "/redirect",
                   "/unavailable", "/very-slow", "/echo")
                .contains(path)) {
            ex.getResponseHeaders().set(
                    "Allow", "/echo".equals(path) ? "POST" : "GET");
            sendJson(ex, 405,
                    "{\"error\":\"method_not_allowed\"}");
            return;
        }

        sendJson(ex, 404, "{\"error\":\"not_found\"}");
    }

    private static void handleGateway(HttpExchange ex) throws IOException {
        String method = ex.getRequestMethod();

        if (!("GET".equals(method) || "POST".equals(method))) {
            ex.getResponseHeaders().set("Allow", "GET, POST");
            sendJson(ex, 405,
                    "{\"error\":\"gateway_method_not_allowed\"}");
            return;
        }

        // Đích upstream cố định: client không thể chọn host qua URL.
        String path = ex.getRequestURI().getRawPath();
        String query = ex.getRequestURI().getRawQuery();
        URI upstreamUri = URI.create("http://127.0.0.1:18080"
                + path + (query == null ? "" : "?" + query));

        HttpRequest.Builder req = HttpRequest.newBuilder(upstreamUri)
                .timeout(Duration.ofMillis(850));

        // Chỉ chuyển các header cần cho lab; không copy nguyên
        // Authorization, Cookie, Host, Connection, Content-Length...
        for (String name : List.of(
                "Accept", "Content-Type", "If-None-Match")) {
            String value = ex.getRequestHeaders().getFirst(name);
            if (value != null) {
                req.header(name, value);
            }
        }

        // Metadata mô phỏng do gateway cấp. Trong hệ thống thật,
        // phải quản lý trust boundary và ngăn spoofing từ client.
        req.header("X-Lab-Gateway", "true");
        req.header("X-Forwarded-Proto", "http");
        req.header("X-Forwarded-For",
                ex.getRemoteAddress().getAddress().getHostAddress());
        String originalHost = ex.getRequestHeaders().getFirst("Host");
        if (originalHost != null) {
            req.header("X-Forwarded-Host", originalHost);
        }

        byte[] body = "POST".equals(method)
                ? ex.getRequestBody().readAllBytes() : new byte[0];
        req.method(method, "POST".equals(method)
                ? HttpRequest.BodyPublishers.ofByteArray(body)
                : HttpRequest.BodyPublishers.noBody());

        try {
            HttpResponse<byte[]> upstream = UPSTREAM_CLIENT.send(
                    req.build(), HttpResponse.BodyHandlers.ofByteArray());

            // Danh sách response header cho phép ở lab.
            for (String name : List.of("Content-Type", "Cache-Control",
                    "ETag", "Vary", "Location", "Retry-After",
                    "Allow", "X-Lab-Origin")) {
                upstream.headers().firstValue(name).ifPresent(
                        value -> ex.getResponseHeaders().set(name, value));
            }

            ex.getResponseHeaders().set("Via", "1.1 local-gateway");
            ex.getResponseHeaders().set("X-Lab-Hop", "gateway");
            sendBytes(ex, upstream.statusCode(), upstream.body());

        } catch (HttpTimeoutException timeout) {
            ex.getResponseHeaders().set("X-Lab-Hop", "gateway");
            sendJson(ex, 504,
                    "{\"error\":\"gateway_upstream_timeout\"}");
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            ex.getResponseHeaders().set("X-Lab-Hop", "gateway");
            sendJson(ex, 502,
                    "{\"error\":\"gateway_interrupted\"}");
        } catch (IOException networkError) {
            ex.getResponseHeaders().set("X-Lab-Hop", "gateway");
            sendJson(ex, 502,
                    "{\"error\":\"gateway_upstream_failure\"}");
        }
    }

    private static void sendJson(
            HttpExchange ex, int status, String json)
            throws IOException {
        ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        sendBytes(ex, status,
                json.getBytes(StandardCharsets.UTF_8));
    }

    private static void sendBytes(
            HttpExchange ex, int status, byte[] payload)
            throws IOException {
        // 204/304 không mang body; -1 báo không có response body.
        if (status == 204 || status == 304 || payload.length == 0) {
            ex.sendResponseHeaders(status, -1);
            ex.close();
            return;
        }
        ex.sendResponseHeaders(status, payload.length);
        try (OutputStream output = ex.getResponseBody()) {
            output.write(payload);
        }
    }
}
```

Đây là **mã để học**, không phải reverse proxy production. Những giới hạn cố ý gồm: không xác thực, không lọc độ dài body, không streaming, chưa xử lý đầy đủ hop-by-hop headers/`Connection` token, không cân bằng tải, không tự retry, không có giới hạn concurrency, chưa xác thực giá trị `Host`, không hỗ trợ WebSocket Upgrade, HTTP/2/3 hoặc TLS. Nhờ giới hạn header và upstream cố định, phép thử tập trung vào những khác biệt HTTP dễ quan sát.

### 3.3. Biên dịch và chạy

Mở terminal thứ nhất:

```bash
javac DirectVsGatewayLab.java
java DirectVsGatewayLab
```

Trong một số cấu hình Java, có thể cần khai báo module HTTP server:

```bash
javac --add-modules jdk.httpserver DirectVsGatewayLab.java
java --add-modules jdk.httpserver DirectVsGatewayLab
```

Giữ tiến trình này chạy. Mở terminal thứ hai để gửi các lệnh `curl` dưới đây; dừng server bằng `Ctrl+C` khi kết thúc bài thực hành.

## 4. Thí nghiệm 1 — Cùng một GET: so sánh status, header và body

Gửi request trực tiếp đến backend:

```bash
curl -i 'http://127.0.0.1:18080/inspect'
```

Gửi request đi qua gateway:

```bash
curl -i 'http://127.0.0.1:18081/inspect'
```

Kết quả mong đợi về mặt **nội dung**:

| Quan sát | Trực tiếp `:18080` | Qua gateway `:18081` |
|---|---|---|
| HTTP status | `200 OK` | `200 OK` |
| Body `source` | `"backend"` | `"backend"` |
| Body `viaGateway` | `false` | `true` |
| `forwardedHostPresent` | `false` | `true` |
| `forwardedForPresent` | `false` | `true` |
| Response `X-Lab-Origin` | `backend` | `backend` |
| Response `X-Lab-Hop` | Không có | `gateway` |
| Response `Via` | Không có ở lab | `1.1 local-gateway` |

Các header mặc định như `Date`, `Content-Length` hoặc `Connection` có thể khác giữa các lượt trao đổi vì gateway tạo **một HTTP response mới** sau khi nhận dữ liệu từ backend. Không nên đòi hỏi hai phản hồi giống nhau từng byte; cần phân biệt **ngữ nghĩa cần giữ** và **metadata của mỗi hop**.

Giải thích: server backend luôn sinh ra body, nhưng khi request tới gateway trước, gateway thêm `X-Lab-Gateway` và `X-Forwarded-*` vào request gửi backend. Backend đọc được dấu hiệu đó. Dấu `X-Lab-Gateway` chỉ là cơ chế minh họa, **không phải bằng chứng bảo mật** về danh tính client; bất kỳ client nào gọi thẳng backend nếu endpoint công khai cũng có thể tự giả header này.

## 5. Thí nghiệm 2 — POST: method, Content-Type và request body

Giữ nguyên **method, path, request body** ở cả hai lần gọi:

```bash
curl -i 'http://127.0.0.1:18080/echo' \
  -H 'Content-Type: application/json' \
  --data '{"message":"hello"}'

curl -i 'http://127.0.0.1:18081/echo' \
  -H 'Content-Type: application/json' \
  --data '{"message":"hello"}'
```

Ở cả hai đường đi, lab dự kiến trả `200` với body tương tự:

```json
{"receivedBytes":19,"jsonContentType":true}
```

Con số `19` được tính cho chuỗi JSON UTF-8 `{"message":"hello"}` trong ví dụ; nếu shell làm thay đổi dấu nháy hoặc bạn sửa payload, số byte có thể khác. Khi qua gateway, nó đọc body vào mảng byte rồi gửi tiếp bằng `HttpClient`; đây là mô phỏng forwarding, **không phải streaming**. Với file lớn hoặc upload kéo dài, cách đọc cả body vào RAM có thể nguy hiểm và phải dùng giải pháp streaming/giới hạn phù hợp.

Thử thay `Content-Type` thành `text/plain` trong cả hai lệnh. Backend lab dự kiến trả `415 Unsupported Media Type`; gateway chuyển tiếp status này. Hãy phân biệt `415` với `406 Not Acceptable`: `415` liên quan định dạng **request body**; `406` liên quan biểu diễn **response** mà client chấp nhận.

**Điểm kiểm tra:** Chứng minh status và ý nghĩa response giống nhau **không có nghĩa mọi header đi qua gateway đều được giữ**. Lab chỉ whitelist một số header cần dùng. Trong gateway thực, nếu middleware vô tình xóa `Content-Type`, sai `Content-Encoding`, tính sai `Content-Length` hoặc thay body, request backend có thể khác hẳn request ban đầu.

## 6. Thí nghiệm 3 — Cache validator và content negotiation

### 6.1. GET bình thường với ETag

```bash
curl -i 'http://127.0.0.1:18080/resource'
curl -i 'http://127.0.0.1:18081/resource'
```

Cả hai đường dự kiến trả `200` với JSON, `ETag: "resource-v1"`, `Cache-Control: private, max-age=0, must-revalidate` và `Vary: Accept`. Gateway lab chuyển tiếp các header này vì chúng nằm trong danh sách cho phép. Lab **không triển khai cache** ở gateway.

Giữ nguyên validator `If-None-Match` khi gửi:

```bash
curl -i 'http://127.0.0.1:18080/resource' \
  -H 'If-None-Match: "resource-v1"'

curl -i 'http://127.0.0.1:18081/resource' \
  -H 'If-None-Match: "resource-v1"'
```

Kỳ vọng cả hai trả **`304 Not Modified`, không có response body**. Gateway chỉ chuyển tiếp validator đến backend và chuyển tiếp `304` trở lại client. `curl` không tự ghép body cũ; nếu client có cache được quản lý đúng, nó có thể tái sử dụng biểu diễn đã lưu theo quy tắc HTTP caching.

Trong hệ thống thật, một proxy có cache có thể **không gửi request đến backend** khi nó có bản cache còn fresh, hoặc tự thực hiện kiểm tra revalidation. Vì thế so sánh chỉ `status`/`time_total` không đủ để chứng minh request đã đến backend. Cần log của gateway, cache hit/miss có căn cứ và request ID để xác nhận.

### 6.2. Header Accept

```bash
curl -i 'http://127.0.0.1:18080/resource' \
  -H 'Accept: text/plain'

curl -i 'http://127.0.0.1:18081/resource' \
  -H 'Accept: text/plain'
```

Backend chỉ cung cấp JSON theo logic lab, nên trả `406 Not Acceptable`. Gateway chuyển tiếp `Accept` và giữ status này. Nếu gateway thay `Accept` hay có content negotiation riêng, kết quả hai đường có thể khác; điều đó phải được ghi như **biến đổi có chủ đích hoặc lỗi cấu hình**.

Lưu ý: cách xử lý `Accept` trong mã lab là phép kiểm tra chuỗi đơn giản, không hỗ trợ đầy đủ wildcard chất lượng `q`, media range và mọi trường hợp của đặc tả.

## 7. Thí nghiệm 4 — Redirect: ai phát redirect và ai theo redirect?

Gửi request **không theo redirect**:

```bash
curl -i 'http://127.0.0.1:18080/redirect'
curl -i 'http://127.0.0.1:18081/redirect'
```

Cả hai dự kiến nhận `307 Temporary Redirect` cùng `Location: /resource`. Gateway lab được cấu hình `HttpClient.Redirect.NEVER`, nên không tự theo `Location` mà trả lại response `307` cho client.

Tiếp theo, **yêu cầu curl theo redirect**:

```bash
curl -i -L --max-redirs 5 \
  'http://127.0.0.1:18080/redirect'

curl -i -L --max-redirs 5 \
  'http://127.0.0.1:18081/redirect'
```

Ở lời gọi qua gateway, `Location: /resource` là đường dẫn tương đối. `curl` giải nó theo URL mà **client vừa truy cập**, tức `http://127.0.0.1:18081/resource`; lượt thứ hai vẫn đi qua gateway. Nếu backend trả `Location` tuyệt đối trỏ về địa chỉ nội bộ `http://127.0.0.1:18080/...`, client có thể bị điều hướng **bỏ qua gateway** hoặc không truy cập được địa chỉ nội bộ. Đây là một vấn đề phổ biến sau khi đưa ứng dụng vào sau proxy.

Với ứng dụng thật, cần cân nhắc:

- Server tạo URL tuyệt đối dựa trên host/scheme gốc mà proxy đã **xác minh** hoặc dựa vào public base URL đã cấu hình.
- Gateway có thể rewrite `Location` theo chính sách rõ ràng.
- `301`/`302` có lịch sử hành vi đổi method khi client theo redirect; `307`/`308` yêu cầu giữ method và body khi thực hiện redirect theo quy tắc giao thức.
- Tránh gửi tiếp header `Authorization`/`Cookie` đến đích redirect không tin cậy. Theo redirect tự động phải có chính sách phù hợp với ứng dụng.

**Điểm kiểm tra:** Ghi riêng **status ban đầu**, **status cuối**, **số redirect**, URL đích đã làm sạch và phía nào chịu trách nhiệm thực hiện redirect. Nếu chỉ nhìn `200` cuối cùng có thể bỏ qua một lượt `307` quan trọng.

## 8. Thí nghiệm 5 — Lỗi backend và lỗi do gateway tạo

### 8.1. Backend trả 503: hai đường vẫn có thể giống nhau

```bash
curl -i 'http://127.0.0.1:18080/unavailable'
curl -i 'http://127.0.0.1:18081/unavailable'
```

Backend tạo `503 Service Unavailable`, body `{"error":"backend_unavailable"}` và `Retry-After: 2`. Gateway lab chuyển tiếp status, body và `Retry-After`, đồng thời thêm `X-Lab-Hop` ở đường gateway. Trong ca này, nguồn lỗi là **backend** dù client kết nối qua gateway.

`503` có thể do backend hoặc gateway sinh ra trong các hệ thống khác; không được kết luận nguồn lỗi chỉ từ mã status. Cần quan sát response header, log/trace và log upstream status của gateway nếu có.

### 8.2. Gateway trả 504 do timeout của chính nó

Backend mô phỏng xử lý chậm khoảng **1400 ms** ở `/very-slow`. Gateway lab đặt request timeout đến upstream là **850 ms**.

```bash
curl -i --max-time 5 \
  'http://127.0.0.1:18080/very-slow'

curl -i --max-time 5 \
  'http://127.0.0.1:18081/very-slow'
```

Kết quả kỳ vọng:

| Đường đi | Status client nhìn thấy | Body / ý nghĩa |
|---|---|---|
| Trực tiếp backend | `200` sau khoảng 1,4 giây hoặc hơn | `{"result":"slow_completed"}` |
| Qua gateway | `504 Gateway Timeout` sau khoảng 0,85 giây hoặc hơn | `{"error":"gateway_upstream_timeout"}` |

Số đo thực tế có thể chênh lệch theo máy, JIT, tải và lịch thực thi. Điều cần giải thích là **gateway từ bỏ chờ upstream trước khi backend xử lý xong**. Backend có thể vẫn hoàn thành công việc, nhưng gateway đã trả `504`. Với thao tác **không idempotent** như đặt hàng hoặc thanh toán, timeout của gateway **không chứng minh thao tác phía backend chưa xảy ra**; retry thiếu kiểm soát có thể tạo trùng.

Ở một hệ thống production, gateway có thể trả:

| Mã | Ý nghĩa khái quát | Ví dụ cần kiểm tra |
|---|---|---|
| `502 Bad Gateway` | Proxy/gateway nhận kết quả không hợp lệ hoặc không thể trao đổi upstream theo cách nó cần | Upstream đóng kết nối bất thường, lỗi giao thức, kết nối upstream thất bại tùy triển khai |
| `503 Service Unavailable` | Dịch vụ hiện không sẵn sàng | Gateway không có upstream khả dụng, quá tải, maintenance, hoặc backend trả 503 |
| `504 Gateway Timeout` | Gateway không nhận được phản hồi cần thiết từ upstream kịp thời | Connect/read/request timeout ở đoạn gateway → backend |

Các sản phẩm proxy có thể ánh xạ lỗi khác nhau; một lỗi upstream cũng có thể hiện thành `502` hoặc `503` tùy cấu hình. Trong lab, nhánh timeout được mô phỏng bằng `504`, và lỗi IOException được ánh xạ thành `502`. **Không giả vờ đã kiểm chứng đầy đủ mọi cách phân loại của production gateway** chỉ từ lab này.

### 8.3. Không được coi các timeout là cùng một khái niệm

- **Client timeout:** `curl --max-time` giới hạn tổng thời gian chờ do curl áp dụng; khi vượt ngưỡng có thể không nhận được status.
- **Gateway upstream timeout:** gateway quyết định bao lâu sẽ đợi backend. Khi hết hạn, gateway **có thể còn kết nối với client** và gửi `504`.
- **Backend timeout:** server có thể tự giới hạn truy cập cơ sở dữ liệu hoặc dịch vụ khác, rồi trả status lỗi hoặc hủy xử lý.
- **Connection timeout:** thường liên quan giai đoạn thiết lập kết nối; không tự đồng nghĩa với thời gian chạy nghiệp vụ.

Khi client báo “timeout”, trước hết xác nhận **tầng nào báo**, có HTTP response không, và request đã được backend thực thi đến đâu.

## 9. Đo thời gian trực tiếp và qua gateway cho công bằng

### 9.1. Những gì curl thực sự đo

`curl --write-out` cho các mốc ở góc nhìn **client gọi địa chỉ trong URL**:

| Trường | Giải thích ngắn |
|---|---|
| `time_namelookup` | Mốc hoàn thành name lookup từ khi bắt đầu |
| `time_connect` | Mốc hoàn thành kết nối transport/TCP được curl đo |
| `time_appconnect` | Mốc hoàn thành handshake TLS/SSL khi có |
| `time_pretransfer` | Mốc curl sẵn sàng cho transfer |
| `time_starttransfer` | Thời gian đến byte đầu tiên của response (TTFB) |
| `time_total` | Thời gian đến khi hoàn thành transfer |
| `num_redirects` | Số lượt redirect mà curl đã theo |
| `http_code` | HTTP status cuối (nếu có response HTTP) |

Các giá trị thời gian có đơn vị **giây**, và các mốc `time_*` thường **tích lũy từ lúc bắt đầu**. Khi gọi gateway, `time_connect` là thời gian client kết nối đến **gateway**, không phải trực tiếp đến backend; `time_starttransfer` bao gồm mọi bước ở gateway, kết nối upstream, xử lý backend và đường truyền quay lại. Không thể tính chính xác “gateway mất bao nhiêu ms” chỉ bằng phép trừ hai lần gọi từ hai thời điểm khác nhau.

Lệnh quan sát chỉ metadata, không in body:

```bash
curl -sS -o /dev/null --max-time 5 \
  -w 'target=direct status=%{http_code} redirects=%{num_redirects} connect=%{time_connect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:18080/resource'

curl -sS -o /dev/null --max-time 5 \
  -w 'target=gateway status=%{http_code} redirects=%{num_redirects} connect=%{time_connect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:18081/resource'
```

Trên Windows, có thể dùng `-o NUL` để bỏ body thay cho `-o /dev/null`. Các lệnh trên không chứa secret; với hệ thống thật, việc in URL, verbose headers hoặc response body có thể làm lộ thông tin.

### 9.2. Đo lặp lại và ghi điều kiện so sánh

Để so sánh, giữ **method, path, query, Accept, body, trạng thái cache, redirect policy, timeout và điều kiện tải** tương đương. Ví dụ trong Bash:

```bash
for i in 1 2 3 4 5; do
  curl -sS -o /dev/null \
    -w 'direct status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
    'http://127.0.0.1:18080/resource'
  curl -sS -o /dev/null \
    -w 'gateway status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
    'http://127.0.0.1:18081/resource'
done
```

Năm lượt đủ để học cách thu mẫu và nhận diện dao động, **chưa đủ để công bố p95/p99 ổn định** hoặc khẳng định chênh lệch vài ms là nguyên nhân hệ thống. Mỗi lần gọi `curl` trong vòng lặp khởi tạo một tiến trình mới; Java HTTP client hoặc trình duyệt có thể tái sử dụng kết nối theo cách khác. Cần nói rõ reuse connection, warm-up, concurrency và đặc điểm client khi so kết quả.

Bảng minh họa dưới đây là **số giả định**, không phải số đo từ máy người học:

| Luồng | Status | TTFB giả định | Total giả định | Ghi chú |
|---|---:|---:|---:|---|
| Direct `GET /resource` | 200 | 3 ms | 4 ms | Một hop HTTP đến backend |
| Gateway `GET /resource` | 200 | 7 ms | 8 ms | Hai đoạn HTTP với xử lý chuyển tiếp |
| Direct `GET /very-slow` | 200 | 1404 ms | 1405 ms | Backend ngủ 1400 ms |
| Gateway `GET /very-slow` | 504 | 854 ms | 855 ms | Gateway bỏ chờ sau timeout |

Không kết luận “gateway nhanh hơn backend” từ dòng `504` có `total` thấp hơn dòng `200`: đây là **hai kết quả nghiệp vụ khác nhau**. Nếu so tốc độ, phải xác nhận cùng loại kết quả, cùng payload và cùng chính sách.

### 9.3. Tách phép đo ở nhiều tầng

Trong ứng dụng thực tế, nên dùng correlation ID hoặc distributed tracing để xem:

```text
Client:       request start ───────────────────────── response end
Gateway:           receive ─ upstream request ─ upstream response ─ send
Backend:                           receive ─ process ─ response
```

Gateway thường có metric như downstream duration, upstream duration, upstream status, retry count hoặc cache hit; backend có metric route duration và dependency latency. Cần kiểm tra **định nghĩa của từng metric** trước khi trừ hoặc cộng: có metric gồm thời gian chờ hàng đợi, có metric chỉ đo xử lý handler; các đoạn thời gian có thể chồng lấn và đồng hồ giữa máy có thể lệch nhau.

## 10. Hiểu header và địa chỉ qua trust boundary

### 10.1. Host khác forwarded host

Với request qua gateway, client thường gửi:

```http
GET /inspect HTTP/1.1
Host: 127.0.0.1:18081
Accept: application/json
```

Gateway tạo request **mới** đến backend với `Host` trỏ đến `127.0.0.1:18080`, đồng thời thêm metadata minh họa:

```http
GET /inspect HTTP/1.1
Host: 127.0.0.1:18080
Accept: application/json
X-Lab-Gateway: true
X-Forwarded-For: 127.0.0.1
X-Forwarded-Host: 127.0.0.1:18081
X-Forwarded-Proto: http
```

Đây là sơ đồ văn bản mô tả những header chính; HTTP client có thể thêm các header khác. `Host` trong request upstream phản ánh điểm đến của kết nối proxy → backend. `X-Forwarded-Host` nêu host mà client ban đầu gọi, còn `X-Forwarded-Proto` mô tả scheme phía client theo thông tin proxy có cơ sở xác định.

Trong hệ thống thật:

- `X-Forwarded-For` có thể chứa chuỗi nhiều IP khi qua nhiều proxy. IP có thể là dữ liệu cá nhân; không đưa nguyên vào báo cáo công khai.
- `Forwarded` là header chuẩn hóa có thể biểu diễn `for`, `host` và `proto`. Các header `X-Forwarded-*` được sử dụng rộng rãi nhưng là quy ước triển khai.
- **Không tin vô điều kiện** `X-Forwarded-*` hoặc `Forwarded` từ Internet. Client có thể tự gửi chúng. Proxy ở trust boundary cần loại hoặc chuẩn hóa header không tin cậy, và backend chỉ dùng metadata từ proxy đáng tin.
- Nếu gateway kết thúc HTTPS rồi gọi backend qua HTTP, backend có thể thấy transport scheme `http` ở đoạn nội bộ nhưng public scheme là `https`. Sai forwarded proto/base URL dễ làm server sinh redirect sang `http://` hoặc cookie `Secure` không đúng.
- Nếu có nhiều gateway, xác định rõ phía nào cấp request ID, xử lý/xác thực `traceparent` và quy tắc ghi lại chuỗi forwarding.

### 10.2. Hop-by-hop header và nội dung truyền tải

Một reverse proxy tuân thủ giao thức không thể sao chép mù quáng mọi byte/header giữa hai kết nối. Một số header có ý nghĩa **trên một kết nối cụ thể**, chẳng hạn `Connection` và những tên header được liệt kê trong `Connection`; các hop-by-hop header như `Transfer-Encoding`, `Keep-Alive`, `TE`, `Trailer`, `Upgrade` cần được xử lý theo ngữ cảnh giao thức. `Content-Length` có thể phải tính lại nếu body thay đổi, hoặc cách đóng khung truyền tải khác ở mỗi hop.

Nhóm header thường mang **ngữ nghĩa end-to-end**, nhưng vẫn có thể bị gateway thay đổi theo chính sách, gồm `Accept`, `Content-Type`, `Cache-Control`, `ETag`, `Vary`, `Authorization`, `If-None-Match` và `Location`. Trường hợp gateway nén/giải nén hoặc sửa response body cần kiểm soát `Content-Encoding`, `Content-Length`, validators và cache keys tương ứng; nếu không có thể phát sinh lỗi giải nén, JSON parse, checksum hoặc cache phục vụ sai biến thể.

**Gateway trong lab không chứng minh khả năng proxy trong suốt mọi header.** Nó chỉ chuyển các header được chọn; các bài thử dùng đúng subset ấy. Với API thực, mọi request method, streaming response, body lớn, upload, HTTP/2, WebSocket, SSE và xử lý `Expect: 100-continue` đều cần thiết kế và kiểm thử riêng.

## 11. Các nguyên nhân khiến direct và gateway cho kết quả khác

| Hiện tượng | Nguyên nhân có thể | Dữ liệu/phép thử cần đối chiếu |
|---|---|---|
| Direct `200`, gateway `404` | Gateway route hoặc rewrite path sai; service mapping sai | Request target ở client, route sau rewrite, upstream path |
| Direct `200`, gateway `401`/`403` | Gateway auth/rate policy, token bị bỏ, kiểm tra quyền khác | Gateway decision log, header có mặt/không có mặt, không log giá trị token |
| Direct `200`, gateway `502` | Lỗi kết nối/protocol đến upstream, endpoint sai hoặc upstream reset | Gateway upstream target, loại network error, backend accept/log |
| Direct `200` chậm, gateway `504` sớm | Timeout upstream của gateway ngắn hơn thời gian xử lý backend | Gateway timeout config, backend duration, request ID |
| Direct `200`, gateway `503` | Gateway quá tải, không có upstream khỏe, rate protection; hoặc backend 503 được chuyển tiếp | Xác định bên sinh status qua log/metric |
| Direct `200`, gateway `304` | Conditional request/header/cache policy khác | `ETag`, `If-None-Match`, `Cache-Control`, trạng thái cache |
| Direct `200`, gateway `406`/`415` | Header `Accept`/`Content-Type` hoặc body bị biến đổi | Request header/body metadata ở hai hop |
| Gateway redirect sang host nội bộ | Backend tạo absolute `Location` theo host/scheme upstream | `Location` đã che, `Host`/`X-Forwarded-Host`/`Proto`, base URL |
| Chỉ browser lỗi CORS qua một đường | Origin thay đổi hoặc response CORS header/OPTIONS khác | Origin của trang, preflight, header CORS trên cả nhánh lỗi |
| Body khác, status giống | Cache, response transform, compression, version/backend khác | `Vary`, `Content-Encoding`, `Content-Type`, content length, upstream version |
| Thời gian direct/gateway khác mạnh | Proxy xử lý, TLS, keep-alive, cache, định tuyến, chờ upstream | Client timing + gateway upstream timing + backend spans |

Cũng cần phân biệt **lỗi DNS/TCP/TLS** với HTTP `5xx`. Nếu client không thiết lập được kết nối tới gateway, gateway chưa chắc đã nhận request và **không có HTTP status**. Ngược lại, gateway có thể kết nối với client thành công rồi trả `502` vì nó không kết nối được upstream.

## 12. Thu log an toàn và lập báo cáo so sánh

### 12.1. Chỉ lưu metadata cần thiết

Để so sánh hai đường đi, những trường thường đủ giá trị là:

```json
{
  "scenario": "gateway-resource",
  "method": "GET",
  "route": "/resource",
  "client_target": "gateway",
  "http_status": 200,
  "transport_error": null,
  "redirect_count": 0,
  "duration_ms": 8,
  "request_id": "lab-demo-001",
  "upstream_status": 200,
  "cache_result": "not-measured"
}
```

**Đây là một ví dụ minh họa, không phải output lab đo được.** Request ID trong hệ thống thật phải do thành phần được tin cậy cấp hoặc chuẩn hóa; chỉ ghi `upstream_status` khi gateway thực sự đã có giá trị đó. Nếu upstream không được gọi (do cache/policy), trường này cần bỏ hoặc ghi `null`, không tự gán `200`.

Không đưa vào báo cáo giá trị `Authorization`, `Cookie`, `Set-Cookie`, JWT, API key, mã ủy quyền trên `Location`, email, số điện thoại, path có định danh cá nhân, body JSON của khách hàng hoặc HAR chưa làm sạch. `Copy as cURL` từ trình duyệt có thể kèm toàn bộ header/token; kiểm tra file hoặc đoạn lệnh **sẽ gửi** thay vì chỉ che trên ảnh preview.

### 12.2. Mẫu báo cáo kết quả thực hành

```markdown
# So sánh direct và gateway — [mã ca]

## Câu hỏi chẩn đoán
- Triệu chứng: [...]
- Giả thuyết cần kiểm tra: [...]
- Môi trường: [...] (địa chỉ đã làm sạch)

## Điều kiện thử
- Client/curl/Java và phiên bản: [...]
- Method, route template, Accept, Content-Type: [...]
- Body: [schema/fixture; không ghi dữ liệu thật]
- Cache/redirect policy, timeout, số mẫu: [...]
- TLS/HTTP version, cách dùng lại kết nối: [...]

## Bảng quan sát
| Đường đi | HTTP status | Transport error | TTFB | Total | Redirect |
|----------|-------------|-----------------|------|-------|----------|
| Direct   | ...         | ...             | ...  | ...   | ...      |
| Gateway  | ...         | ...             | ...  | ...   | ...      |

## Khác biệt có bằng chứng
- Request path/header tới backend: [...]
- Response status/header/body schema: [...]
- Gateway policy/timeout/cache: [...]
- Correlation ID và thời điểm UTC: [...]

## Phân tích
- Điều khẳng định được: [...]
- Giả thuyết chưa xác minh: [...]
- Giới hạn phép đo: [...]

## Bước tiếp theo
- Phép thử bổ sung: [...]
- Tiêu chí xác nhận khắc phục: [...]

## Kiểm tra an toàn
- Đã loại token/cookie/PII và URL chứa mã bí mật
- Đã kiểm tra bản xuất cuối trước khi gửi
```

### 12.3. Ví dụ kết luận cho ca 504 trong lab

**Quan sát kỳ vọng:** `GET /very-slow` đi trực tiếp có thể trả `200` sau khoảng 1,4 giây; gọi qua gateway trả `504` sau khoảng 0,85 giây. Trong mã lab, backend cố ý ngủ 1400 ms, còn request timeout của gateway đặt 850 ms.

**Kết luận có căn cứ từ thiết kế lab:** Gateway hết thời gian chờ trước khi nhận được response backend và trả `504`. Mã `504` trong ca này **do gateway tạo**, không phải status do backend cố ý sinh ra.

**Giới hạn:** Các mốc vừa nêu là cấu hình và kỳ vọng, **chưa phải kết quả benchmark của máy người học**. Ở hệ thống thật, còn cần chứng cứ từ gateway log/upstream timing, server span, load và mạng để khẳng định nguyên nhân.

**Hướng xử lý:** Xác định SLA, timeout budget, thời gian xử lý upstream và chính sách hủy/retry. Không mặc nhiên tăng timeout vô hạn; nếu backend làm việc lâu, cân nhắc thiết kế bất đồng bộ hoặc trả `202 Accepted` kết hợp endpoint kiểm tra tiến độ khi phù hợp bài toán.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài A.** Hai request `GET /resource` đều nhận `200` và cùng JSON, nhưng response qua gateway có `Via: 1.1 local-gateway`. Có thể kết luận backend đã thay dữ liệu không?

**Gợi ý:** Không. `Via` là dấu hiệu request/response đi qua một intermediary; gateway có thể thêm header. Cần đối chiếu body và các response header có ngữ nghĩa, không so byte-for-byte mọi header.

**Bài B.** Client gọi `/redirect` trên gateway rồi dùng `curl -L`. Tại sao lượt thứ hai vẫn vào gateway dù backend đặt `Location: /resource`?

**Gợi ý:** Vì `Location` tương đối được giải theo URL công khai mà client vừa gọi. Nếu backend trả absolute URL nội bộ, cần cấu hình public URL hoặc rewrite an toàn.

**Bài C.** Backend trả `304` sau `If-None-Match`. Gateway cũng trả `304`. Đây có phải là 304 do cache gateway tự quyết định?

**Gợi ý:** Trong lab, không. Gateway chuyển tiếp conditional request và kết quả của backend, không có cache riêng. Trong production cần gateway cache logs/metrics để xác định nơi revalidation diễn ra.

**Bài D.** Gọi direct `/very-slow` trả `200`, qua gateway trả `504`. Có thể kết luận backend không thực thi request bị timeout không?

**Gợi ý:** Không. Gateway có thể dừng chờ trong khi backend vẫn tiếp tục xử lý. Với thao tác thay đổi trạng thái, cần thiết kế idempotency và cơ chế xác nhận kết quả trước khi retry.

**Bài E.** Gateway nhận header `X-Forwarded-For: 203.0.113.10` do client tự gửi. Backend có thể tin đây chắc chắn là IP client thật không?

**Gợi ý:** Không. Forwarding header có thể bị spoof. Gateway đáng tin cậy phải chuẩn hóa/ghi đè theo chính sách và backend chỉ tin chuỗi proxy được cấu hình. Trong lab, gateway dùng địa chỉ peer do socket cung cấp thay vì tin giá trị client gửi.

**Bài F.** `curl` trực tiếp có `time_connect=0.003` giây, qua gateway là `0.002` giây. Có thể nói kết nối gateway → backend nhanh hơn 1 ms không?

**Gợi ý:** Không. Cả hai là mốc kết nối **client → địa chỉ được curl gọi**; mốc gateway → backend cần gateway instrumentation/tracing riêng. Số đo đơn lẻ cũng không đủ để khẳng định khác biệt nhỏ.

**Bài G.** Proxy có cache và trả `200` rất nhanh, nhưng không có log request phía backend. Có chắc proxy lỗi route không?

**Gợi ý:** Chưa chắc. Nếu cache hit hợp lệ, proxy có thể trả response mà không gọi backend. Xem cache status, `Cache-Control`, `Vary`, validator và quyền riêng tư của dữ liệu.

**Bài H.** Gateway copy mọi request header, kể cả `Host`, `Connection`, `Content-Length`, sang kết nối upstream. Có ổn không?

**Gợi ý:** Không nên. `Host` của upstream cần tương thích đích, hop-by-hop headers có ý nghĩa trên từng kết nối, `Content-Length` phải phù hợp body được gửi. Gateway cần xử lý giao thức đúng và có chính sách rõ ràng khi chuyển request.

**Bài I.** Chỉ trình duyệt bị lỗi cross-origin khi gọi trực tiếp backend, còn `curl` gọi cùng URL vẫn nhận `200`. Qua gateway cùng origin thì trang hoạt động. Vì sao?

**Gợi ý:** Trình duyệt áp dụng Same-Origin Policy/CORS cho quyền đọc response trong JavaScript, còn `curl` không tự áp dụng kiểm tra đó. Gateway cùng origin có thể làm URL frontend gọi trở thành same-origin; vẫn cần authn/authz backend và không giả định proxy chữa mọi cấu hình CORS sai.

## 14. Checklist hoàn thành bài thực hành

- [ ] Tôi chạy được backend `:18080` và gateway `:18081`, đồng thời giữ được **hai URL khác nhau** trong kết quả so sánh.
- [ ] Tôi chứng minh được backend nhận dấu hiệu qua gateway với `/inspect`, nhưng hiểu dấu hiệu này không phải xác thực danh tính.
- [ ] Tôi so được `GET` và `POST` theo method, content type, body semantics, status và response header.
- [ ] Tôi thử được `ETag`/`If-None-Match` → `304` và giải thích khác biệt giữa **forward validator** với **gateway caching**.
- [ ] Tôi kiểm tra được `307`/`Location` có và không có `curl -L`.
- [ ] Tôi phân biệt backend `503` với gateway `504` trong ca thử chậm; biết `502` là loại lỗi gateway khác.
- [ ] Tôi đo TTFB/total ở client, ghi số mẫu và điều kiện, không suy ra upstream latency trực tiếp từ `curl time_connect`.
- [ ] Tôi giải thích đúng vai trò `Host`, `X-Forwarded-*`, `Via`, trust boundary và hop-by-hop header.
- [ ] Tôi biết vì sao TLS termination, cache, compression, retry, header rewrite hoặc policy có thể làm kết quả khác.
- [ ] Tôi soạn được báo cáo chứa bằng chứng, giới hạn và phép thử tiếp theo; không chia sẻ token/cookie/body nhạy cảm.

**Kết luận thực hành:** So sánh gọi trực tiếp với gọi qua reverse proxy hoặc gateway là bài tập về **toàn bộ hành trình HTTP**: URL nào được gọi, request đi qua bao nhiêu hop, header/body có bị đổi không, đâu là status do backend trả, đâu là status do gateway tạo, có cache/redirect hay timeout ở lớp nào, và client đo được gì. Khi giữ nguyên điều kiện thử và đối chiếu thêm bằng chứng ở từng hop, bạn sẽ chẩn đoán chính xác hơn thay vì chỉ dựa vào một status code hoặc một con số latency.
