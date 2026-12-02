# Đo thời gian, thu thập log đã che bí mật và lập báo cáo chẩn đoán

> **Chương:** Thực hành tổng hợp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; phân tích cache, redirect, content negotiation và lỗi truyền tải.

Một API có lúc phản hồi trong 30 ms, có lúc mất 2 giây; trình duyệt báo “Failed to fetch” nhưng `curl` lại nhận `200 OK`; hoặc server trả `503` trong khi client chỉ ghi “request failed”. Muốn điều tra, cần thu thập **số đo có định nghĩa**, **bằng chứng đủ để liên kết các bước** và **log có thể chia sẻ mà không để lộ thông tin xác thực, cookie hoặc dữ liệu cá nhân**.

Bài thực hành này hướng dẫn một quy trình khép kín: tạo môi trường HTTP cục bộ → đo các mốc thời gian bằng `curl` và Java → ghi log tối thiểu đã bảo vệ dữ liệu → so sánh các giả thuyết → lập báo cáo chẩn đoán có khả năng tái hiện. Ví dụ chỉ dùng `127.0.0.1` và dữ liệu giả; khi áp dụng lên hệ thống thật phải tuân thủ quy định truy cập, lưu trữ và chia sẻ của tổ chức.

## 1. Kết quả cần đạt và chuẩn của một phép đo tốt

Sau bài học, bạn cần thực hiện được các việc sau:

1. Phân biệt **HTTP status** do server/proxy trả với **lỗi transport** khi không nhận được HTTP response.
2. Đo `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, `time_total` và hiểu mốc nào là **tích lũy từ lúc bắt đầu**.
3. So sánh request thông thường, request chậm, redirect, conditional cache và lỗi HTTP; tránh kết luận “server chậm” chỉ từ một chỉ số đơn lẻ.
4. Thu log gồm method, route, status, thời gian, trace/request ID và metadata cần thiết; **không ghi** access token, session cookie, query nhạy cảm hoặc body cá nhân.
5. Viết báo cáo có **điều kiện thử, bước tái hiện, số liệu, giả thuyết, bằng chứng, kết luận có giới hạn và đề xuất bước kiểm chứng tiếp theo**.

Một phép đo đáng tin phải ghi rõ **đo cái gì, từ đâu, trong điều kiện nào**. Ví dụ “API mất 500 ms” chưa đủ. Cần nói “`curl` trên cùng máy đo `time_total` 0,50 giây cho GET không redirect, body 2 KB, năm lượt gọi; không có TLS; chưa đo được thời gian xử lý riêng của server”.

## 2. Giải phẫu thời gian một HTTP request

Một request có thể trải qua DNS → mở kết nối TCP (hoặc kết nối transport khác) → TLS nếu HTTPS → gửi request → chờ byte đầu tiên → nhận hết response body. Cache, redirect, proxy, reuse kết nối và phiên bản HTTP có thể thay đổi hành trình thực tế.

```mermaid
flowchart LR
    A[Bắt đầu] --> B[DNS]
    B --> C[Kết nối transport]
    C --> D[TLS nếu HTTPS]
    D --> E[Chuẩn bị và gửi request]
    E --> F[Chờ phản hồi đầu tiên]
    F --> G[Nhận body]
    G --> H[Kết thúc]
```

### 2.1. Các mốc do curl cung cấp

| Biến trong `curl -w` | Ý nghĩa | Dễ hiểu sai ở đâu? |
|---|---|---|
| `time_namelookup` | Số giây từ đầu đến khi hoàn thành phân giải tên | Không phải “thời gian DNS” ổn định khi cache DNS, proxy hoặc gọi IP trực tiếp |
| `time_connect` | Số giây từ đầu đến khi thiết lập kết nối transport/TCP được tính là hoàn thành | **Mốc tích lũy**, không phải riêng thời gian TCP |
| `time_appconnect` | Số giây từ đầu đến khi kết thúc handshake TLS/SSL hoặc handshake tương ứng | Có thể bằng `0` khi dùng HTTP không TLS; phải xét proxy và loại kết nối |
| `time_pretransfer` | Số giây từ đầu đến thời điểm ngay trước khi chuẩn bị truyền request/response theo quy trình của curl hoàn tất | Không đồng nghĩa “server bắt đầu xử lý”; có thể bao gồm thương lượng giao thức |
| `time_starttransfer` | Số giây từ đầu đến khi nhận byte đầu tiên của response | Bao gồm thời gian phía mạng và chờ server/proxy; thường gọi **TTFB** |
| `time_total` | Số giây từ đầu đến khi curl hoàn thành transfer | Gồm cả tải body, và có thể bao gồm quá trình redirect |
| `time_redirect` | Tổng thời gian các bước redirect trước transfer cuối, khi có dùng follow redirect | Không phải số lần redirect; không trực tiếp mô tả thời gian server cuối |
| `num_redirects` | Số redirect đã theo | `0` khi không theo redirect, kể cả response ban đầu là `307` |
| `http_code` | Mã HTTP cuối cùng curl nhận được | `000` thường biểu thị không có status hữu ích; phải xem **exit code và lỗi transport** |

Để đọc chênh lệch mốc thời gian với một kết nối HTTPS trực tiếp, **trong trường hợp đơn giản** có thể ước lượng:

```text
Phân giải tên       ≈ time_namelookup
Mở kết nối          ≈ time_connect - time_namelookup
TLS handshake       ≈ time_appconnect - time_connect
Chờ phản hồi đầu    ≈ time_starttransfer - time_pretransfer
Nhận phần còn lại   ≈ time_total - time_starttransfer
```

Đây là **cách chia gần đúng theo các mốc đo của curl**, không phải phương trình để kết luận chính xác thời gian CPU xử lý ở server. Việc gửi request, network RTT, proxy, DNS cache, TLS reuse, upload body, HTTP/2 multiplex hoặc redirect có thể khiến những hiệu số trên không còn là phép đo độc lập của từng thành phần. Một endpoint HTTP trên loopback như lab dưới đây **không có TLS**, vì thế không được dùng `time_appconnect = 0` để suy ra chứng chỉ hay TLS ở môi trường thật “rất nhanh”.

Nếu server xử lý chậm, `time_starttransfer` thường tăng; nếu download body lớn hoặc đường truyền chậm, khoảng `time_total - time_starttransfer` có thể tăng. Nhưng phải kiểm tra **kích thước phản hồi, nén, network, số redirect và đường đi qua proxy** trước khi kết luận.

### 2.2. Một status code không kể hết câu chuyện

- `200 OK` trong 2 giây vẫn có thể là vấn đề hiệu năng; `200` chỉ biểu thị kết quả HTTP theo ngữ nghĩa của request.
- `304 Not Modified` không mang body phản hồi mới; thời gian ngắn không đồng nghĩa body JSON mới được tải thành công.
- `302`, `307` hoặc `308` có thể làm client gọi thêm URL khác. Chế độ có/không follow redirect thay đổi tổng thời gian và **status cuối**.
- `406 Not Acceptable` và `415 Unsupported Media Type` liên quan lần lượt đến biểu diễn response mà client chấp nhận và kiểu media type của request.
- `503 Service Unavailable` là HTTP response hợp lệ ở mức transport; cần đọc `Retry-After` nếu có.
- DNS failure, TLS failure, connect timeout hay connection reset có thể **không có HTTP status code**. Phải giữ riêng cờ transport error và không tự gán `500`.

## 3. Tạo HTTP server cục bộ để có ca kiểm tra lặp lại

Dựng một server nhỏ tại `http://127.0.0.1:8087` với các route:

| Route | Phản hồi dự kiến | Điều cần đo |
|---|---|---|
| `GET /api/items` | `200` + JSON, `ETag`, `Cache-Control` | Baseline response thông thường |
| `GET /api/items` + `If-None-Match` khớp | `304`, không có body | Conditional request và cache semantics |
| `GET /api/items` + `Accept: text/plain` | `406` | Content negotiation |
| `GET /api/slow` | `200` sau khoảng 300 ms | TTFB tăng vì thời gian xử lý mô phỏng |
| `GET /api/redirect` | `307` + `Location: /api/items` | Sự khác biệt khi follow redirect |
| `GET /api/unavailable` | `503` + `Retry-After: 2` | Server trả lỗi HTTP có cấu trúc |

Cần JDK 11 trở lên và chương trình `curl`. Trong PowerShell trên Windows, dùng `curl.exe` nếu `curl` bị ánh xạ thành lệnh khác. Các ví dụ shell có dấu `\` nối dòng theo kiểu Bash; khi dùng PowerShell có thể đặt các tham số trên **một dòng** hoặc đổi đúng cú pháp nối dòng của PowerShell.

Tạo file `HttpDiagnosticLab.java` **trong thư mục bài tập của người học**, với nội dung:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class HttpDiagnosticLab {
    private static final String ETAG = "\"items-v1\"";

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8087), 0);
        server.createContext("/api/items", HttpDiagnosticLab::items);
        server.createContext("/api/slow", HttpDiagnosticLab::slow);
        server.createContext("/api/redirect", HttpDiagnosticLab::redirect);
        server.createContext("/api/unavailable",
                HttpDiagnosticLab::unavailable);
        server.start();
        System.out.println("Lab: http://127.0.0.1:8087");
    }

    private static boolean requireGet(HttpExchange ex)
            throws IOException {
        if ("GET".equals(ex.getRequestMethod())) {
            return true;
        }
        ex.getResponseHeaders().set("Allow", "GET");
        send(ex, 405, "{\"error\":\"method_not_allowed\"}");
        return false;
    }

    private static void items(HttpExchange ex) throws IOException {
        if (!requireGet(ex)) return;

        // Nhận diện hai mẫu Accept thường gặp để phục vụ lab;
        // đây không phải bộ phân tích Accept đầy đủ.
        String accept = ex.getRequestHeaders().getFirst("Accept");
        if (accept != null
                && !accept.contains("application/json")
                && !accept.contains("*/*")) {
            send(ex, 406, "{\"error\":\"not_acceptable\"}");
            return;
        }

        ex.getResponseHeaders().set("ETag", ETAG);
        ex.getResponseHeaders().set(
                "Cache-Control", "private, max-age=0, must-revalidate");
        ex.getResponseHeaders().set("Vary", "Accept");

        if (ETAG.equals(ex.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            ex.sendResponseHeaders(304, -1);
            ex.close();
            return;
        }
        send(ex, 200, "{\"items\":[{\"id\":1,\"name\":\"Book\"}]}");
    }

    private static void slow(HttpExchange ex) throws IOException {
        if (!requireGet(ex)) return;
        try {
            Thread.sleep(300);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            send(ex, 503, "{\"error\":\"interrupted\"}");
            return;
        }
        send(ex, 200, "{\"result\":\"slow\"}");
    }

    private static void redirect(HttpExchange ex) throws IOException {
        if (!requireGet(ex)) return;
        ex.getResponseHeaders().set("Location", "/api/items");
        ex.sendResponseHeaders(307, -1);
        ex.close();
    }

    private static void unavailable(HttpExchange ex)
            throws IOException {
        if (!requireGet(ex)) return;
        ex.getResponseHeaders().set("Retry-After", "2");
        send(ex, 503, "{\"error\":\"temporarily_unavailable\"}");
    }

    private static void send(HttpExchange ex, int status,
                             String json) throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        ex.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = ex.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

Chạy ở terminal thứ nhất:

```bash
javac HttpDiagnosticLab.java
java HttpDiagnosticLab
```

Nếu JDK yêu cầu thêm module HTTP server khi biên dịch/chạy, dùng `javac --add-modules jdk.httpserver HttpDiagnosticLab.java` và `java --add-modules jdk.httpserver HttpDiagnosticLab`. Giữ server chạy trong suốt các thí nghiệm; dừng bằng `Ctrl+C` sau khi xong.

**Giới hạn của lab:** Các endpoint chỉ để quan sát giao thức. Server không triển khai phân quyền, lưu dữ liệu, phân tích đầy đủ header `Accept`/`If-None-Match`, giới hạn body hay xử lý production. `/api/slow` ngủ khoảng 300 ms, nhưng thời gian end-to-end đo được có thể cao hơn do lịch thực thi và hoạt động máy.

## 4. Đo từng request bằng curl mà không ghi bí mật

### 4.1. Lệnh chuẩn cho metadata

Dùng `-o /dev/null` để **không in response body**, `-sS` để giảm progress bar nhưng vẫn báo lỗi, và `-w` để chỉ in các chỉ số cần thiết:

```bash
curl -sS -o /dev/null \
  --connect-timeout 2 --max-time 10 \
  -w 'status=%{http_code} redirects=%{num_redirects} http=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/items'
```

Các thời gian mà `curl` in là **giây**. Trong báo cáo, nêu rõ đơn vị; muốn quy đổi sang miligiây thì nhân 1000. Ví dụ `time_total = 0.300` giây tương đương khoảng 300 ms. Không cần tự chép URL nhạy cảm vào log để tính thời gian.

Trên Windows PowerShell, có thể đặt một dòng tương đương và dùng `-o NUL` (đích bỏ nội dung dành cho Windows). Các phép thử ở đây chỉ dùng đường dẫn HTTP cục bộ nên không ghi secret vào lịch sử terminal.

### 4.2. Một bộ thí nghiệm đủ để lập báo cáo

**Thử A — Baseline:** Lặp lệnh trên vài lần, ghi `status`, `ttfb`, `total`. Dự đoán `200` và độ trễ thấp trên loopback.

**Thử B — Chờ xử lý ở server:** Đổi URL cuối lệnh thành `http://127.0.0.1:8087/api/slow`. Kỳ vọng `200` và `time_starttransfer` tăng khoảng 0,3 giây so với baseline. Không khẳng định tăng **chính xác** 300 ms.

**Thử C — Conditional cache:** Kiểm tra header của endpoint **chỉ vì đây là lab chứa dữ liệu giả**:

```bash
curl -i 'http://127.0.0.1:8087/api/items'
curl -i 'http://127.0.0.1:8087/api/items' \
  -H 'If-None-Match: "items-v1"'
```

Lần đầu kỳ vọng `200` + `ETag: "items-v1"`; lần thứ hai là `304`, không có response body. `curl` không tự giữ body đã cache để ghép với `304`. Khi làm việc với hệ thống thật, **không in nguyên toàn bộ header/body** vì response có thể chứa `Set-Cookie`, mã phiên, dữ liệu riêng tư hoặc URL nhạy cảm.

**Thử D — Redirect:** So sánh không theo và có theo redirect:

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} hops=%{num_redirects} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/redirect'

curl -sS -L --max-redirs 5 -o /dev/null \
  -w 'status=%{http_code} hops=%{num_redirects} redirect_time=%{time_redirect} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/redirect'
```

Kỳ vọng lệnh đầu có status `307`, `hops=0`; lệnh thứ hai theo `Location` để đến `/api/items`, nên status cuối `200` và `hops=1`. `time_total` của lệnh `-L` có thể gồm nhiều lượt trao đổi; không đem so trực tiếp với một request đơn mà không ghi rõ chính sách redirect.

**Thử E — HTTP error và content negotiation:**

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/unavailable'

curl -sS -o /dev/null \
  -H 'Accept: text/plain' \
  -w 'status=%{http_code} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/items'
```

Kỳ vọng lần lượt `503` và `406`. Dù status không thuộc `2xx`, `curl` thường vẫn kết thúc lệnh với exit code `0` nếu giao tiếp HTTP hoàn thành. Có thể dùng `--fail` hoặc `--fail-with-body` để làm curl báo thất bại theo chính sách được chọn; khi đó phải **phân biệt exit code của công cụ với HTTP status**.

**Thử F — Transport error:** Dừng server và gọi lại URL `/api/items`. Nếu không còn tiến trình nghe ở cổng 8087, `curl` sẽ báo lỗi kết nối; không có response HTTP thực tế. Kết quả `status=000` nếu `-w` vẫn chạy **không phải HTTP status code 000**. Trong báo cáo ghi `http_status=none` và loại lỗi transport, tránh gán `500` cho server. Khởi động lại server nếu muốn thực hành các phần sau.

### 4.3. Thử lặp lại có kiểm soát

Một phép đo ngẫu nhiên duy nhất không đại diện cho hệ thống. Có thể thử năm lần theo lệnh:

```bash
for i in 1 2 3 4 5; do
  curl -sS -o /dev/null \
    -w 'status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
    'http://127.0.0.1:8087/api/slow'
done
```

Với năm mẫu, có thể ghi **min / median / max** để nhìn biên độ; chưa đủ để kết luận percentile như `p95` ổn định. Nếu so sánh hai cấu hình production, cần tập mẫu lớn hơn, warm-up, tải tương đương, điều kiện mạng tương tự và cách xử lý các outlier minh bạch. Ghi cả lỗi, không âm thầm bỏ các lượt thất bại khỏi thống kê.

**Chú ý tính độc lập:** Mỗi lệnh `curl` trong vòng lặp là một tiến trình riêng, nên không mặc định tái sử dụng cùng kết nối. Java `HttpClient` được dùng lại có thể tận dụng connection pool. Khi so sánh hai công cụ, phải nói rõ cơ chế reuse và đo từ phía nào.

## 5. Đo tổng thời gian bằng Java HttpClient và tạo log tối thiểu

`curl` cho nhiều mốc mạng; Java `HttpClient` thích hợp để đo **thời gian end-to-end nhìn từ ứng dụng**, bao gồm việc gửi request và hoàn tất đọc body theo `BodyHandler` được chọn. `System.nanoTime()` phù hợp để đo khoảng thời gian trôi qua vì nó là đồng hồ đơn điệu theo mục đích đo khoảng cách; `Instant.now()` phù hợp để ghi timestamp, nhưng không nên trừ hai timestamp hệ thống để đo độ trễ khi đồng hồ có thể bị chỉnh.

Tạo file `SafeHttpTimingClient.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public class SafeHttpTimingClient {
    public static void main(String[] args) throws Exception {
        String safeRoute = "/api/slow"; // Route cố định, không có ID/query.
        URI uri = URI.create("http://127.0.0.1:8087" + safeRoute);

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        Instant observedAt = Instant.now();
        long startNs = System.nanoTime();
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startNs);

            // Không log URL nguyên vẹn, request/response body,
            // Authorization, Cookie hoặc Set-Cookie.
            System.out.printf(
                    "at=%s method=GET route=%s status=%d duration_ms=%d " +
                    "http_version=%s auth_present=false%n",
                    observedAt, safeRoute, response.statusCode(),
                    durationMs, response.version());

        } catch (HttpTimeoutException ex) {
            printSafeError(observedAt, safeRoute, startNs, "timeout");
        } catch (IOException ex) {
            printSafeError(observedAt, safeRoute, startNs,
                    "transport_error");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            printSafeError(observedAt, safeRoute, startNs, "interrupted");
        }
    }

    private static void printSafeError(
            Instant at, String route, long startNs, String errorType) {
        long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startNs);
        System.out.printf(
                "at=%s method=GET route=%s http_status=none " +
                "duration_ms=%d error_type=%s%n",
                at, route, durationMs, errorType);
    }
}
```

Biên dịch/chạy (khi server đang mở):

```bash
javac SafeHttpTimingClient.java
java SafeHttpTimingClient
```

Ví dụ **dạng đầu ra**, số đo thay đổi theo máy:

```text
at=2026-01-01T00:00:00Z method=GET route=/api/slow status=200 duration_ms=355 http_version=HTTP_1_1 auth_present=false
```

**Giới hạn của phép đo Java:** `BodyHandlers.discarding()` nhận và loại bỏ nội dung body; thời gian `client.send(...)` bao gồm transfer cho đến khi body được tiêu thụ theo handler, không phải thời gian CPU xử lý riêng của server. Connect timeout khác timeout của request; khi lỗi mạng, có thể chưa từng tồn tại một HTTP response. Mã này minh họa cấu trúc đo/log cục bộ, chưa phải thư viện retry, metrics hoặc tracing production.

Nếu đổi sang `BodyHandlers.ofString()` để phân tích body, **đừng in body vào log theo mặc định**. Nếu cần nội dung để điều tra JSON/schema, dùng fixture giả hoặc trích những trường đã được cho phép.

## 6. Thu thập log đã che bí mật: giữ tín hiệu, bỏ nội dung nhạy cảm

Đây là phần bắt buộc trước khi dán bất cứ bằng chứng nào vào issue, chat, ticket hoặc báo cáo. Quy tắc tốt nhất là **không thu thập dữ liệu nhạy cảm ngay từ đầu**; redaction là lớp bảo vệ bổ sung khi cần xử lý bản ghi đã có.

### 6.1. Trường nào thường hữu ích cho việc chẩn đoán?

Một record dạng cấu trúc có thể gồm:

```json
{
  "observed_at_utc": "2026-01-01T00:00:00Z",
  "client": "java-httpclient",
  "method": "GET",
  "route": "/api/slow",
  "request_id": "lab-request-001",
  "http_version": "HTTP_1_1",
  "http_status": 200,
  "duration_ms": 355,
  "redirect_count": 0,
  "accept": "application/json",
  "auth_present": false,
  "request_body_logged": false,
  "response_body_logged": false
}
```

Timestamp và request ID trên là **giá trị minh họa**, không phải kết quả thực của lab. Với hệ thống thật, `request_id`/`trace_id` phải đến từ cơ chế được kiểm soát; chúng có thể liên kết đến dữ liệu cá nhân trong hệ thống khác nên cần giới hạn quyền truy cập và thời gian lưu.

Có thể bổ sung các trường như `cache_result` (nếu thực sự đo được), `content_type`, `content_encoding`, `response_size_bytes`, loại lỗi DNS/TLS/timeout, số hop redirect, hoặc tên upstream **được phép công bố**. Không ghi nhãn “cache hit” chỉ vì response rất nhanh, hay “server processing 350 ms” chỉ dựa vào tổng thời gian từ client.

### 6.2. Những nơi dễ làm lộ bí mật

| Vị trí | Dữ liệu có thể lộ | Hành động đề xuất |
|---|---|---|
| Request header | `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key`, custom token | Loại toàn bộ **giá trị**; nếu cần ghi `auth_present=true` |
| Response header | `Set-Cookie`, `Location` kèm `code`/`token`, custom secret | Che giá trị cookie; phân tích và làm sạch URL redirect |
| URL | `?access_token=...`, `?email=...`, ID thật trong path | Ghi `route template` và danh sách query key cho phép |
| Request/response body | Password, OTP, địa chỉ, email, dữ liệu thanh toán, lỗi echo input | Mặc định không thu; nếu cần dùng schema, kích thước hoặc mẫu giả |
| Trace, HAR, DevTools | Header, query, cookie, `postData`, response body, IP, user ID | Rà soát **toàn bộ file xuất** trước khi chia sẻ |
| Terminal và lệnh | `Copy as cURL` có thể mang token/cookie; lịch sử shell có thể lưu secret | Không dán lệnh thật chưa che, kể cả khi chỉ “thử debug” |

`HttpOnly` làm giảm khả năng script đọc cookie theo cơ chế thông thường, nhưng **không che cookie khỏi HTTP trace/log**. Bearer token, JWT và session ID phải được xem là secret dù định dạng trông như chuỗi vô nghĩa. Base64 trong HTTP Basic **không phải mã hóa bảo mật**.

### 6.3. Ví dụ trước và sau khi làm sạch

Bản thô dưới đây hoàn toàn giả lập; không sử dụng credential thực:

```http
GET /v1/orders/72913?email=demo%40example.test HTTP/1.1
Host: api.example.test
Authorization: Bearer EXAMPLE_ONLY_TOKEN
Cookie: session=EXAMPLE_ONLY_SESSION
Accept: application/json
X-Request-Id: example-req-01
```

```http
HTTP/1.1 302 Found
Location: /login/callback?code=EXAMPLE_ONLY_CODE
Set-Cookie: session=EXAMPLE_ONLY_NEW_SESSION; HttpOnly; Secure
Cache-Control: no-store
```

Bản nên đưa vào báo cáo:

```http
GET /v1/orders/{orderId}?email=[REDACTED_EMAIL] HTTP/1.1
Host: api.example.test
Authorization: [REDACTED_SECRET]
Cookie: [REDACTED_COOKIE]
Accept: application/json
X-Request-Id: example-req-01
```

```http
HTTP/1.1 302 Found
Location: /login/callback?code=[REDACTED_SECRET]
Set-Cookie: [REDACTED_COOKIE]
Cache-Control: no-store
```

Giữ lại được `GET`, route, `Accept`, status `302`, sự tồn tại của redirect và `Cache-Control`. **Không giữ** token/cookie, email, order ID hoặc mã ủy quyền. Ký hiệu `[REDACTED_*]` là chú thích phục vụ đọc bằng chứng; bản đã che không nhất thiết là một HTTP request còn có thể phát lại hợp lệ.

Nếu đã sửa body nhưng vẫn giữ `Content-Length`, `Content-Encoding`, checksum hoặc chữ ký gốc, thông điệp minh họa có thể mâu thuẫn. Hãy bỏ hoặc ghi chú rõ những header không còn khớp byte đã chỉnh; khi phân tích lỗi chữ ký/nén, cần bản thử nghiệm có kiểm soát thay vì dùng dữ liệu đã làm sạch để khẳng định tính toàn vẹn.

### 6.4. Thiết kế hệ thống logging dựa trên allowlist

Lập danh sách **trường được phép ghi**, chẳng hạn `method`, `http.route`, `status`, `duration_ms` và `error_type`. Không mặc định log nguyên `headers.toString()`, `URI.toString()`, request body hoặc response body.

Nếu phải lọc dữ liệu đã thu, nên:

1. Phân tích URL thành host/path/query; xử lý query key lặp, mã URL-encoding, URL trong `Location` và định danh nằm trong path.
2. So khớp **tên header không phân biệt chữ hoa/thường**; bổ sung tên riêng của từng hệ thống, không chỉ `Authorization`.
3. Xử lý body JSON/form/XML/multipart theo cấu trúc và nhiều cấp lồng nhau; với binary hoặc dữ liệu không biết schema, loại body.
4. Kiểm tra cả request **và** response, bao gồm `4xx`/`5xx` và chuỗi redirect.
5. Dùng mẫu token giả để thử cơ chế che; **mở lại bản log/HAR/ảnh cuối cùng**, không chỉ xem bản preview.

Chỉ dùng regex tìm chữ “token” không bảo đảm che đủ: bí mật có thể nằm trong JSON lồng nhau, header tùy biến, query được encode hoặc message lỗi phản chiếu input. Cũng không nên thay bí mật bằng hash thường rồi coi là ẩn danh: email và nhiều loại ID có thể bị dò hoặc liên kết. Nếu cần liên kết sự kiện, dùng pseudonym có kiểm soát, khóa/ánh xạ bảo vệ và chính sách retention phù hợp.

**Lưu ý khi dùng curl:** `-v`, `--trace`, `--trace-ascii`, `-i`, `-D` và `Copy as cURL` rất hữu ích nhưng có thể ghi header, URL hoặc body chứa secret. Trong lab này có thể dùng chúng trên dữ liệu giả. Trong môi trường thật, ưu tiên thu metadata chọn lọc hoặc xuất vào nơi hạn chế quyền rồi làm sạch trước khi chia sẻ; không phát tán trace thô.

## 7. Tổ chức một phiên chẩn đoán có phương pháp

Khi nhận một lỗi “API chậm hoặc thất bại”, nên làm theo thứ tự từ dữ kiện đến giả thuyết:

```mermaid
flowchart TD
    A[Nhận triệu chứng và mục tiêu] --> B[Xác định method, route và môi trường]
    B --> C[Đo status, lỗi transport và timing]
    C --> D[Thu log/trace chỉ gồm trường được phép]
    D --> E[Đối chiếu client, proxy và server bằng request ID]
    E --> F{Giả thuyết có bằng chứng?}
    F -->|Chưa| G[Chọn phép thử bổ sung có kiểm soát]
    G --> C
    F -->|Có| H[Lập báo cáo: chứng cứ, giới hạn, hành động]
```

### Bước 1 — Đóng khung sự cố

Ghi method, **route đã che**, môi trường (local/staging/production), khu vực mạng nếu được phép, client phiên bản nào, thời gian bắt đầu/kết thúc theo UTC và hiện tượng cụ thể. Ví dụ “GET `/api/slow` trên loopback trả `200` nhưng có TTFB cao hơn baseline”.

Không đưa `user@password`, token trong query hoặc cookie vào URL chia sẻ. Với endpoint có path chứa ID cá nhân, thay bằng route template.

### Bước 2 — Xác định đã nhận HTTP response hay chưa

Nếu có status `2xx`/`3xx`/`4xx`/`5xx`, đó là tín hiệu HTTP; tiếp tục đọc header và body theo chính sách. Nếu không có status, kiểm tra DNS, TCP, TLS, proxy, firewall, timeout, client cancellation, kết nối reset và chính sách browser CORS. Với lỗi CORS, server **có thể** đã trả HTTP response nhưng script trình duyệt không được đọc; cần đối chiếu DevTools và server logs khi có quyền.

### Bước 3 — Tách mốc thời gian

So sánh baseline với ca lỗi cùng phương pháp. Ví dụ `time_namelookup` tăng có thể liên quan DNS; `time_connect` tăng có thể liên quan đường đến upstream; `time_starttransfer` tăng có thể liên quan server, queueing hoặc network; `time_total` tăng trong khi TTFB gần như không đổi có thể liên quan tải body. Đây là **hướng điều tra**, chưa phải kết luận nguyên nhân.

### Bước 4 — Tìm request tương ứng ở server

Nếu hệ thống có `X-Request-Id` hoặc `traceparent`, dùng ID được kiểm soát để đối chiếu sự kiện ở client, gateway và server. Lưu ý thời gian của các máy có thể lệch, múi giờ khác nhau và không phải mọi lần thất bại đều đến được server.

Đối chiếu các lớp:

| Lớp | Bằng chứng cần xem | Câu hỏi |
|---|---|---|
| Client | `time_total`, timeout, status, số redirect, error type | Đã nhận response hay chỉ bị lỗi kết nối? |
| Proxy/gateway | Upstream target, status, upstream latency, số lượt retry nội bộ | Thời gian nằm ở gateway hay phía upstream? |
| Server | Thời gian xử lý route, queue/DB/dependency latency, mã lỗi | Có chờ dependency, lock hoặc xử lý chậm không? |
| Cache | Policy, key, `ETag`, `If-None-Match`, `Vary`, hit/miss do hệ thống xác nhận | Có response `304` hoặc biến thể cache không mong muốn? |
| Client/browser policy | Redirect, CORS, cookie, content negotiation | Đã trả HTTP nhưng client không đọc/xử lý được? |

Không được cộng các thời gian server/proxy/client một cách máy móc nếu các đoạn đo **chồng lấn**, bắt đầu ở mốc khác nhau hoặc bao gồm những lượt retry/redirect khác nhau.

### Bước 5 — Phân loại và thử giả thuyết

| Triệu chứng quan sát | Giả thuyết ban đầu | Phép thử bổ sung nên làm |
|---|---|---|
| `ttfb` cao, body nhỏ, status `200` | Server, queue hoặc upstream chậm | Đối chiếu server span/DB metrics theo request ID; giữ cùng body size |
| `total - ttfb` lớn, body lớn | Transfer/nén/băng thông/client tiêu thụ body chậm | Ghi `Content-Length`/bytes nhận, `Content-Encoding`, thử mạng khác |
| `time_connect` cao | Thiết lập kết nối hoặc mạng đến proxy/server chậm | Kiểm tra connect timeout, địa chỉ đích, proxy/network path |
| `http_code=000` và curl exit khác 0 | Không nhận được HTTP response hợp lệ | Đọc stderr và exit code; phân loại DNS, connect, TLS, timeout |
| `307` → `200` khi dùng `-L` | Redirect làm phát sinh lượt HTTP khác | Ghi redirect count/time và kiểm tra `Location` đã che |
| `304` nhưng client không có JSON mới | Conditional request; cache cũ được tái sử dụng khi có sẵn | Kiểm tra cache state, `ETag`, `If-None-Match`, `Vary` |
| `406` hoặc `415` | Sai negotiation hoặc request content type | Kiểm tra `Accept`, `Content-Type`; so sánh hợp đồng endpoint |
| `503` + `Retry-After` | Upstream tạm không sẵn sàng | Xem retry budget/backoff; phân biệt lặp an toàn với POST có tác dụng phụ |

## 8. Cách tóm tắt số liệu mà không làm sai ý nghĩa

Giả sử bạn chạy lab với một tập phép đo, lập bảng **minh họa giả định** như sau (không phải kết quả thực tế đo từ máy):

| Loại request | Status cuối | Redirect đã theo | TTFB giả định | Total giả định | Diễn giải có thể kiểm chứng |
|---|---:|---:|---:|---:|---|
| `GET /api/items` | 200 | 0 | 3 ms | 4 ms | Baseline local ít xử lý |
| `GET /api/slow` | 200 | 0 | 304 ms | 305 ms | Phù hợp với sleep 300 ms tại server |
| `GET /api/redirect` không `-L` | 307 | 0 | 2 ms | 2 ms | Chỉ đo response redirect |
| `GET /api/redirect` có `-L` | 200 | 1 | 5 ms | 6 ms | Bao gồm lượt redirect và request cuối |
| `GET /api/unavailable` | 503 | 0 | 2 ms | 3 ms | HTTP error response, không phải transport failure |

Đừng đọc các con số trên thành chuẩn hiệu năng. Máy bận, JDK/JIT, kết nối được tái sử dụng, phương thức tải body, DNS, thiết bị và proxy đều ảnh hưởng. Khi điều tra production, báo cáo nên ghi **số lượng mẫu, khoảng đo, điều kiện tải, cách lấy median/percentile và số lượt lỗi**.

Một bản tóm tắt cho 10 lượt gọi có thể ghi:

```text
Route: GET /v1/catalog/{itemId}
Môi trường: staging, cùng một client/đường mạng
Số lượt: 10; thành công HTTP: 8; lỗi HTTP 503: 1;
lỗi kết nối: 1 (không có HTTP status)
Thời gian: dùng client elapsed_time_ms, không dùng server CPU time
Thống kê: nêu min/median/max trên 8 lượt thành công;
liệt kê riêng 2 lượt lỗi
Giới hạn: cỡ mẫu nhỏ, chưa đủ suy luận p95 production
```

Nếu chọn tính percentile, cần nêu cách tính và kích thước mẫu. Không gộp `503` nhanh vào nhóm “API hoạt động nhanh”, không loại timeout khỏi tỷ lệ thất bại, và không dùng trung bình latency đơn độc để che mất request chậm bất thường.

## 9. Lập báo cáo chẩn đoán: mẫu có thể áp dụng

Một báo cáo tốt phải giúp người khác **tái hiện và đánh giá độ chắc của kết luận**, đồng thời có thể trao đổi an toàn.

### 9.1. Khung báo cáo

```markdown
# Báo cáo chẩn đoán HTTP — [mã sự cố nội bộ]

## Mục tiêu và triệu chứng
- Triệu chứng: [điều quan sát được, không suy đoán nguyên nhân]
- Tác động: [đối tượng/chức năng bị ảnh hưởng]
- Phạm vi: [môi trường, client, route template đã làm sạch]
- Thời gian đo: [UTC, khoảng thời gian]

## Phương pháp
- Client/công cụ và phiên bản: [curl/Java/trình duyệt]
- Endpoint: [method + route template; không ghi credential/query bí mật]
- Chính sách: [timeout, redirect, cache, số lượt, concurrency]
- Điểm đo: [máy client, gateway, server]
- Chỉ số và đơn vị: [curl seconds / Java milliseconds]
- Cỡ mẫu, cách tính thống kê: [...]

## Kết quả quan sát
| Ca | HTTP status | Transport error | TTFB | Total | Số redirect |
|----|-------------|-----------------|------|-------|-------------|
| ...| ...         | ...             | ...  | ...   | ...         |

## Bằng chứng đã che
- Request ID/trace ID được phép chia sẻ: [...]
- Log metadata: [...]
- HTTP header ngữ nghĩa cần thiết: [...]
- Đã loại: token, cookie, query nhạy cảm, body cá nhân

## Phân tích
- Nhận định được bằng chứng hỗ trợ: [...]
- Giả thuyết còn chưa xác minh: [...]
- Giới hạn dữ liệu và yếu tố gây nhiễu: [...]

## Hành động đề xuất
- Kiểm chứng bổ sung: [...]
- Người/nhóm phụ trách theo quy trình nội bộ: [...]
- Cách xác nhận đã khắc phục: [...]

## An toàn dữ liệu
- Phạm vi được phép xem và thời hạn giữ bằng chứng: [...]
- Xác nhận file đính kèm đã được kiểm tra lần cuối: [...]
```

Nếu báo cáo gửi ngoài nhóm vận hành, cần cân nhắc che thêm hostname nội bộ, IP, request ID và topology hệ thống. Bản thô nếu có lý do lưu giữ phải đặt trong vùng bảo vệ riêng với quyền hạn và retention phù hợp.

### 9.2. Báo cáo mẫu đã điền cho lab

**Mục tiêu:** Xác định vì sao `GET /api/slow` có độ trễ cao hơn `GET /api/items` dù cả hai đều trả `200`.

**Điều kiện:** Java lab chạy trên `127.0.0.1:8087`, `curl` chạy cùng máy; không TLS, không proxy, không dùng credential thật. Mỗi lượt gọi dùng một tiến trình `curl` mới; `-L` tắt.

**Bằng chứng kỳ vọng từ code lab:** Handler `/api/slow` gọi `Thread.sleep(300)` trước khi gửi response; `/api/items` không ngủ. Đo từ client có thể cho TTFB của `/api/slow` lớn hơn xấp xỉ 300 ms, nhưng **phải ghi số đo thực tế của người học vào bảng**, không sao chép số giả định ở mục 8.

**Nhận định:** Nếu số đo phù hợp và các điều kiện tương đương, giả thuyết “thời gian chờ được tạo ở handler” được hỗ trợ bởi **code lab** và số liệu client. Không dùng bằng chứng này để khẳng định production server, DNS hay TLS có vấn đề.

**Bước kiểm chứng:** Chạy 5–10 lượt cho mỗi route, ghi median/min/max và số lỗi, lặp khi máy ít tải; thử giảm `Thread.sleep(300)` trong chương trình lab do người học tự tạo rồi đo lại. Khi áp dụng thật, đối chiếu thêm span/metric phía server để tách network và xử lý backend.

**An toàn dữ liệu:** Chỉ ghi method, route, status, timing; không xuất header xác thực, cookie hoặc body.

## 10. Bài tập ứng dụng có đáp án gợi ý

### Bài A — “Server mất 900 ms” có chính xác không?

`curl` trả `time_starttransfer = 0.900` s, `time_total = 0.910` s cho một request HTTPS. Một người kết luận “server xử lý 900 ms”.

**Đáp án gợi ý:** Chưa đủ cơ sở. `time_starttransfer` tính từ lúc bắt đầu và có thể bao gồm DNS, connect, TLS, proxy, gửi request, network RTT và chờ server. Cần xem thêm các mốc, kết nối có reuse/redirect hay không, và metric/span phía server.

### Bài B — `curl` nhận status 000

Công cụ in `status=000`, stderr báo “Failed to connect”, exit code khác 0. Có nên đưa vào nhóm HTTP 5xx không?

**Đáp án gợi ý:** Không. Chưa có response HTTP hợp lệ. Ghi `http_status=none`, `error_type=connect_error`, đo thời gian đến lỗi và phân loại như transport failure.

### Bài C — Có được đính kèm “Copy as cURL” không?

Lệnh copy từ DevTools chứa `Authorization: Bearer ...` và `Cookie: session=...`, nhưng người nhận là đồng đội nội bộ.

**Đáp án gợi ý:** Không chia sẻ nguyên trạng. Token/cookie có thể cho phép truy cập tài khoản, và lệnh có thể được lưu vào lịch sử/issue. Thay giá trị bằng dấu đại diện; nếu cần tái hiện, dùng test credential riêng với quyền và môi trường được kiểm soát.

### Bài D — Lệnh theo redirect đo lâu hơn

`GET /api/redirect` không `-L` trả `307` rất nhanh; có `-L` trả `200` với thời gian dài hơn. Kết luận endpoint đích chậm hơn có hợp lý không?

**Đáp án gợi ý:** Chưa chắc. Hai phép đo bao gồm **số lượt HTTP khác nhau**. Cần ghi số hop và `time_redirect`, rồi đo trực tiếp endpoint đích để so sánh cùng điều kiện.

### Bài E — Cache và 304

Client gửi `If-None-Match: "items-v1"`, nhận `304` và body rỗng. Có phải backend lỗi serialization JSON?

**Đáp án gợi ý:** Không. `304` không gửi body mới; cache hợp lệ có thể dùng biểu diễn cũ. Khi debug, đối chiếu `ETag`, `Cache-Control`, `Vary` và trạng thái cache của client.

### Bài F — Lỗi 415 khi gửi JSON

Client gửi chuỗi JSON nhưng `Content-Type: text/plain`, API nhận `415`. Cần thu toàn bộ payload chứa thông tin khách hàng để chứng minh lỗi không?

**Đáp án gợi ý:** Thường không. Chỉ cần method, route, `Content-Type`, status, mã lỗi an toàn và schema/fixture giả; `Accept` điều khiển response được chấp nhận, không thay thế `Content-Type` của request.

### Bài G — Ghi timing trong Java

Code đo bằng `Instant.now()` trước/sau rồi log cả `HttpRequest.toString()` và `response.body()`. Có hai rủi ro nào?

**Đáp án gợi ý:** Dùng wall-clock để đo khoảng thời gian có thể bị ảnh hưởng bởi đồng bộ/chỉnh giờ; dùng `System.nanoTime()` cho thời lượng. Log request/body nguyên trạng có thể chứa URL, credential, cookie hoặc thông tin cá nhân. Nên log route template, status, duration, error type và metadata cho phép.

### Bài H — So sánh số liệu 5 request

Năm lượt thành công lần lượt 20, 22, 25, 30, 280 ms. Một lượt timeout khác bị bỏ khỏi báo cáo; báo cáo chỉ viết “trung bình ~75 ms nên API ổn định”.

**Đáp án gợi ý:** Báo cáo đang che mất tail latency và lỗi. Nêu min/median/max (20/25/280 ms) trên năm lượt thành công, riêng tỷ lệ thất bại và timeout; không kết luận ổn định từ cỡ mẫu nhỏ.

## 11. Checklist trước khi gửi báo cáo

- [ ] Tôi đã ghi rõ **method, route template, môi trường, thời gian UTC, client/công cụ, số lượt** và chính sách redirect/cache/timeout.
- [ ] Tôi tách riêng **HTTP status** khỏi **transport error**; không biến `000` thành status code.
- [ ] Tôi hiểu các mốc `curl` là số **giây tính từ lúc bắt đầu**, không nhầm TTFB với CPU time của server.
- [ ] Tôi báo số lượng mẫu và điều kiện đo; không suy luận p95 hoặc nguyên nhân gốc khi bằng chứng còn thiếu.
- [ ] Tôi đã kiểm tra redirect count, cache, `Accept`/`Content-Type`, kích thước body và proxy khi chúng có thể ảnh hưởng kết quả.
- [ ] Tôi đã thay URL đầy đủ bằng route template và kiểm tra path, query, `Location` và các URL lồng nhau.
- [ ] Tôi không ghi `Authorization`, `Cookie`, `Set-Cookie`, API key, mật khẩu, mã OTP, JWT hoặc dữ liệu cá nhân trong bằng chứng gửi đi.
- [ ] Tôi đã kiểm tra request/response body, HAR, ảnh và “Copy as cURL”, kể cả bản ghi lỗi `4xx`/`5xx`.
- [ ] Tôi đã **mở lại bản cuối cùng** sẽ chia sẻ để xác nhận các lớp che đã có hiệu lực.
- [ ] Báo cáo phân biệt **quan sát được**, **giả thuyết**, **hạn chế** và **bước kiểm chứng tiếp theo**.

**Kết luận thực hành:** Một phiên chẩn đoán HTTP có giá trị không dừng ở việc “lấy log”. Nó phải chỉ ra **hành trình request-response đã xảy ra thế nào**, thời gian tăng ở mốc nào, server trả status/header/body gì, có redirect/cache/content negotiation hay không, và đã gặp HTTP error hay transport failure. Khi số đo được giải thích đúng và bằng chứng đã loại bí mật, báo cáo trở thành tài liệu có thể tái hiện, so sánh và dùng để quyết định hành động tiếp theo.
