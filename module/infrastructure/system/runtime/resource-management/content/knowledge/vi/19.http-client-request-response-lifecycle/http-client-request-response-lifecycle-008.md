# Redirect, retry và giới hạn số lần thực hiện mạng

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. HTTP client không chỉ gửi một request rồi nhận response. Server có thể yêu cầu client chuyển sang URL khác bằng redirect; lỗi mạng hoặc response tạm thời có thể khiến client retry. Mỗi lần gửi lại đều tiêu tốn thời gian, CPU, DNS/TCP/TLS, socket, connection pool slot và capacity của server.

Nếu không giới hạn, redirect loop có thể tạo chuỗi request vô hạn; retry storm có thể nhân tải khi dependency đang quá tải; nhiều tầng retry có thể làm số lần thực hiện mạng tăng theo cấp số nhân. Thiết kế đúng cần tách **redirect**, **retry** và **tổng network-attempt budget**, đồng thời áp deadline, giới hạn body replay, idempotency và chính sách xử lý response rõ ràng.

## 1. Redirect và retry giải quyết hai tình huống khác nhau

**Redirect** là response HTTP cho biết tài nguyên hoặc endpoint nên được truy cập ở URI khác. Server thường trả status 3xx cùng header `Location`. Client tạo request tiếp theo tới URI được chỉ định theo semantics của status và policy của client.

**Retry** là việc client thực hiện lại một thao tác sau lỗi có khả năng tạm thời, ví dụ connect timeout, connection reset hoặc response như 429/503. Retry thường nhắm tới cùng logical operation, nhưng request có thể phải đi qua DNS, kết nối hoặc backend khác.

| Khía cạnh | Redirect | Retry |
|---|---|---|
| Nguyên nhân | Server trả 3xx và `Location` | Lỗi transport hoặc response được xem là tạm thời |
| Mục tiêu | Tiếp tục tới URI mới | Thử lại logical operation |
| Method/body | Có thể thay đổi tùy status và client policy | Thường cần giữ semantics và replay body an toàn |
| Giới hạn riêng | Max redirect hops | Max retry count |
| Tác động | Có thể đổi host, DNS, TCP, TLS và trust boundary | Có thể lặp side effect và tăng tải server |
| Kiểm soát chung | Mỗi lần gửi đều tiêu thụ attempt budget | Mỗi lần gửi đều tiêu thụ attempt budget |

Một redirect không phải retry. Tuy nhiên, mỗi redirect hop là một HTTP exchange mới và phải được tính vào tổng ngân sách thực hiện mạng.

## 2. Các status redirect phổ biến

| Status | Ý nghĩa | Semantics method/body cần chú ý |
|---|---|---|
| `301 Moved Permanently` | URI được chuyển vĩnh viễn | User agent có thể đổi POST thành GET theo hành vi tương thích phổ biến; không giả định body luôn được giữ |
| `302 Found` | Chuyển hướng tạm thời | Tương tự 301, hành vi POST-to-GET phổ biến nhưng cần policy rõ |
| `303 See Other` | Truy cập kết quả ở URI khác | Thường chuyển sang GET; HEAD có thể giữ HEAD; không replay body gốc |
| `307 Temporary Redirect` | Chuyển hướng tạm thời | Phải giữ method và body |
| `308 Permanent Redirect` | Chuyển hướng vĩnh viễn | Phải giữ method và body |

`Location` có thể là absolute URI hoặc relative reference. Client cần resolve relative URI theo URI của response hiện tại. Nếu thiếu `Location`, sai cú pháp hoặc scheme không được phép, không nên tự đoán URL đích.

### Redirect có thể đổi origin

Origin được xác định bởi scheme, host và port. Redirect từ `api.example.com` sang `files.example.net` là cross-origin, dù cả hai dùng HTTPS. Việc chuyển origin có thể dẫn tới DNS lookup, TCP connect và TLS handshake mới, đồng thời thay đổi nơi nhận dữ liệu request.

Không tự động chuyển tiếp `Authorization`, `Proxy-Authorization`, cookie hoặc header chứa secret sang origin khác. Dùng cookie jar/client policy có domain scope; loại bỏ credentials khi origin thay đổi, trừ khi có cơ chế xác thực đích được thiết kế rõ ràng.

## 3. Redirect policy trong Java HttpClient

`java.net.http.HttpClient` cung cấp ba policy:

- `HttpClient.Redirect.NEVER`: không tự động theo redirect.
- `HttpClient.Redirect.NORMAL`: theo redirect, ngoại trừ chuyển từ HTTPS xuống HTTP.
- `HttpClient.Redirect.ALWAYS`: cho phép theo redirect kể cả HTTPS xuống HTTP.

Builder mặc định dùng `NEVER`. Ví dụ:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
```

Policy tự động tiện lợi khi redirect đơn giản và có thể chấp nhận hành vi của client. Nếu ứng dụng cần giới hạn hop chính xác, allowlist host, kiểm soát method/body hoặc lọc header theo origin, nên dùng `NEVER` và tự xử lý redirect.

### Không dựa vào giới hạn nội bộ của implementation

API chuẩn `HttpClient` không cung cấp builder option công khai để cấu hình số redirect hop tối đa. Implementation có thể có guard nội bộ, nhưng không nên dựa vào một con số không thuộc contract API. Khi giới hạn là yêu cầu vận hành hoặc bảo mật, hãy kiểm soát redirect tại tầng ứng dụng.

## 4. Redirect loop và redirect chain quá dài

Redirect loop xảy ra khi các URL dẫn vòng lại nhau:

```text
/start -> /login -> /continue -> /start -> ...
```

Loop cũng có thể do cấu hình reverse proxy, HTTP/HTTPS mismatch, canonical host hoặc trailing slash. Một chuỗi redirect không lặp URL vẫn có thể quá dài và tiêu tốn thời gian/tài nguyên.

Các biện pháp:

- Đặt `maxRedirects` hữu hạn.
- Đếm từng redirect hop trong cùng logical operation.
- Lưu tập URI đã thăm để phát hiện cycle sớm khi phù hợp.
- Đặt deadline tổng cho toàn chain.
- Chỉ cho phép scheme/host/port nằm trong policy.
- Không theo redirect tới endpoint không được phép hoặc mạng nội bộ ngoài dự kiến.
- Ghi nhận status, origin và hop count để điều tra cấu hình redirect sai.

Không chỉ dựa vào URL visited set: cùng một URL có thể được truy cập hợp lệ nhiều lần trong các request độc lập. Scope của visited set phải là một redirect chain cụ thể.

## 5. Redirect có thể tạo thêm tài nguyên mạng

Mỗi hop có thể cần:

- Resolve hostname mới hoặc tra cache DNS.
- Mượn connection từ pool hoặc tạo TCP socket mới.
- Thực hiện TCP connect và TLS handshake nếu cần.
- Cấp phát request/response header, body buffer và protocol state.
- Giữ connection pool slot trong lúc nhận response.
- Đóng hoặc trả response body/connection đúng lifecycle.

Nếu redirect cùng origin, client có thể reuse connection hiện có; không nhất thiết tạo socket mới. Nếu đổi origin, connection pool thường phải cấp connection phù hợp với destination mới. Vì vậy, hop count và số physical connection mới là hai metric khác nhau.

### Redirect body phải được xử lý

Response 3xx có thể có body. Khi client theo redirect thủ công, cần consume hoặc close body trước khi tiếp tục để connection có thể được reuse hoặc giải phóng. Với `BodyHandlers.ofInputStream()`, đóng stream response của hop redirect trong try-with-resources. Không bỏ quên response body chỉ vì không cần nội dung của nó.

## 6. Ví dụ theo redirect GET với giới hạn hop

Đoạn mã sau minh họa GET đơn giản, không mang credentials, dùng `NEVER` và giới hạn redirect. Body cuối được trả cho caller dưới dạng string, nên chỉ dùng khi response size đã được giới hạn phù hợp; với payload lớn, dùng streaming handler và đóng body rõ ràng.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class RedirectingGet {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    HttpResponse<String> get(URI start, AttemptBudget budget)
            throws IOException, InterruptedException {
        validateTarget(start);

        URI current = start;
        while (true) {
            HttpRequest request = HttpRequest.newBuilder(current)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

            budget.acquireAttempt();
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (!isRedirect(status)) {
                return response;
            }
            String location = response.headers()
                .firstValue("Location")
                .orElseThrow(() -> new IOException("Redirect missing Location"));
            URI next;
            try {
                next = current.resolve(URI.create(location));
            } catch (IllegalArgumentException invalidLocation) {
                throw new IOException("Invalid redirect Location", invalidLocation);
            }
            validateRedirect(current, next);
            budget.recordRedirect();
            current = next;
        }
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 || status == 303
            || status == 307 || status == 308;
    }

    private static void validateTarget(URI uri) throws IOException {
        String scheme = uri.getScheme();
        if (!uri.isAbsolute() || (!"https".equalsIgnoreCase(scheme)
                && !"http".equalsIgnoreCase(scheme))) {
            throw new IOException("Only absolute HTTP(S) URIs are allowed");
        }
        if (uri.getHost() == null || uri.getUserInfo() != null) {
            throw new IOException("Invalid URI authority");
        }
    }

    private static void validateRedirect(URI from, URI to) throws IOException {
        validateTarget(to);
        String scheme = to.getScheme();
        if ("https".equalsIgnoreCase(from.getScheme())
                && "http".equalsIgnoreCase(scheme)) {
            throw new IOException("HTTPS downgrade is not allowed");
        }
    }
}
```

Ví dụ giả định `AttemptBudget` là bộ đếm riêng cho logical operation và được chia sẻ qua các lần retry. Mỗi `send()` tiêu thụ một attempt trước khi gửi; mỗi redirect được tính vào giới hạn chung của operation, kể cả khi retry bắt đầu lại từ URL gốc. Đây là GET không mang credential; code đã kiểm tra URI tuyệt đối, scheme và authority, nhưng chưa triển khai allowlist host/IP. Với server-side fetch URL do user cung cấp, cần thêm kiểm tra destination và SSRF policy ở từng hop. `BodyHandlers.ofString()` có thể giữ toàn bộ response trong heap; production cần giới hạn kích thước hoặc dùng streaming. Một redirect chain thực tế cần timeout còn lại theo deadline tổng. Nếu response body của 3xx được xử lý bằng streaming, phải đóng body trước khi gửi hop tiếp theo.

## 7. Redirect với POST và request body

Redirect của request có body phức tạp hơn GET. Cần quyết định rõ method và body dựa trên status:

- Với 301/302, nhiều user agent chuyển POST thành GET vì lịch sử tương thích; API hoặc ứng dụng phải hiểu policy cụ thể.
- Với 303, client thường thực hiện GET tới `Location` (HEAD có thể giữ HEAD) và không gửi lại body gốc.
- Với 307/308, method và body phải được giữ; body cần có khả năng tạo lại để gửi lần nữa.

Không thể replay một stream đã tiêu thụ nếu không có nguồn tạo stream mới hoặc bản sao có giới hạn. Với `BodyPublisher` dựa trên `InputStream`, cần supplier có thể mở một stream mới cho mỗi lần subscribe; supplier phải đóng stream đúng lifecycle và không tái sử dụng stream đã đọc hết.

### Không tự động chuyển tiếp body nhạy cảm

Nếu redirect đổi origin, gửi lại body có thể tiết lộ dữ liệu upload cho host khác. Trước khi replay, xác minh destination được phép nhận payload đó và credentials. Với upload lớn, redirect có thể khiến phải đọc/serialize lại dữ liệu, giữ file tạm lâu hơn và tăng disk/network I/O.

## 8. Redirect an toàn và chống SSRF

Nếu server-side application fetch URL do user cung cấp, redirect là một đường SSRF quan trọng. URL ban đầu có thể hợp lệ nhưng response 302 dẫn tới `127.0.0.1`, link-local metadata endpoint, private subnet hoặc hostname nội bộ.

Ở mỗi hop, cần:

- Chỉ cho phép `http`/`https` theo yêu cầu; thường cấm downgrade HTTPS sang HTTP.
- Kiểm tra host/port theo allowlist khi nghiệp vụ có tập destination xác định.
- Resolve và kiểm tra tất cả IP đích theo policy mạng; cân nhắc DNS rebinding và thay đổi kết quả giữa validation và connect.
- Chặn loopback, link-local, private, multicast và địa chỉ reserved nếu use case không cho phép.
- Kiểm tra lại sau mỗi redirect, không chỉ URL ban đầu.
- Không forward Authorization, Cookie hoặc secret header sang origin khác.
- Giới hạn redirect hops, response size, connect/read timeouts và tổng deadline.
- Áp egress firewall/network policy làm lớp bảo vệ bổ sung.

Kiểm tra URI string đơn thuần chưa đủ chống SSRF: hostname có thể resolve thành IP nội bộ, IPv6 có dạng biểu diễn khác nhau và DNS có thể thay đổi sau kiểm tra. Cần policy ở tầng resolver/connect hoặc network egress phù hợp với threat model.

## 9. Retry: khi nào nên thực hiện lại request?

Retry hữu ích khi lỗi có khả năng tạm thời và thao tác có thể lặp an toàn. Ví dụ:

- Connect timeout hoặc connection reset trước khi nhận response.
- Một số lỗi DNS tạm thời như resolver timeout/SERVFAIL.
- HTTP 408 Request Timeout.
- HTTP 429 Too Many Requests.
- Một số response 5xx như 500, 502, 503, 504 theo policy dịch vụ.

Không nên retry mọi exception hoặc mọi status 5xx một cách mù quáng. `400`, `401`, `403`, `404` hoặc lỗi certificate/hostname thường cần sửa request, credential, cấu hình hoặc dữ liệu; retry ngay thường chỉ tăng tải.

### Lỗi transport có kết quả không xác định

Nếu connection bị reset sau khi client đã gửi request body nhưng trước khi nhận response, client có thể không biết server đã xử lý operation hay chưa. Với POST thanh toán, server có thể đã commit giao dịch nhưng response bị mất. Retry không có idempotency có thể tạo side effect trùng.

Chỉ retry khi:

- Method/operation có semantics idempotent hoặc server hỗ trợ idempotency key.
- Body có thể replay chính xác.
- Lỗi thuộc nhóm có thể tạm thời.
- Deadline còn đủ thời gian.
- Retry budget và rate limit cho phép.

## 10. Safe method, idempotent method và idempotency key

HTTP phân biệt **safe** và **idempotent**:

- Safe method được định nghĩa là không yêu cầu thay đổi trạng thái server bởi request semantics, ví dụ GET, HEAD, OPTIONS.
- Idempotent method có cùng hiệu ứng dự kiến trên server khi thực hiện một hay nhiều lần, ví dụ PUT và DELETE theo semantics HTTP; các safe method cũng là idempotent.
- POST không mặc định idempotent.

Idempotent không có nghĩa response giống hệt nhau hoặc không có log/metric phụ. Nó nói về hiệu ứng dự kiến của request đối với trạng thái server.

### Idempotency key cho POST

Với operation POST cần retry, client có thể gửi một idempotency key duy nhất cho logical operation. Server phải lưu key cùng trạng thái/kết quả một cách nguyên tử và trả lại kết quả đã ghi nhận khi nhận cùng key lần nữa.

```http
POST /payments HTTP/1.1
Idempotency-Key: 8b7f6d6a-...
Content-Type: application/json

{"account":"A-123","amount":500}
```

Không tạo key mới cho mỗi retry; các attempt của cùng logical operation phải dùng cùng key. Server cần xác định scope, retention, payload mismatch behavior và concurrency semantics của key. Chỉ gửi header mà server không xử lý idempotency thì không tạo ra bảo đảm.

## 11. Status code và chính sách retry

| Response | Chính sách thường gặp | Lưu ý |
|---|---|---|
| 408 | Có thể retry | Chỉ khi operation an toàn và deadline còn |
| 429 | Có thể retry sau thời gian chờ | Tôn trọng `Retry-After`, rate limit và tenant budget |
| 500 | Retry có chọn lọc | Có thể là lỗi ứng dụng không tạm thời |
| 502 | Thường có thể retry | Gateway nhận lỗi từ upstream; kiểm tra idempotency |
| 503 | Có thể retry sau backoff | Service quá tải/bảo trì; tôn trọng `Retry-After` |
| 504 | Có thể retry có kiểm soát | Upstream timeout; kết quả operation có thể chưa rõ |
| 400/401/403/404 | Thường không retry | Sửa request/credential/route trước |
| 3xx | Theo redirect policy | Tính vào redirect hop và attempt budget, không tính là retry |

Đây là default policy tham khảo, không phải luật áp dụng cho mọi API. Hợp đồng của service đích và semantics nghiệp vụ mới quyết định lỗi nào có thể retry.

## 12. Retry-After

Server có thể gửi `Retry-After` trong response 429 hoặc 503 để chỉ thời gian client nên đợi trước khi thử lại. Giá trị có thể là:

- Số giây dạng delta-seconds.
- HTTP-date.

Client nên parse đúng định dạng, không retry trước thời gian server yêu cầu nếu deadline cho phép. Cần giới hạn thời gian chờ theo deadline và policy tối đa của ứng dụng; nếu `Retry-After` vượt deadline, trả lỗi thay vì chờ vô ích.

Nếu header sai định dạng, dùng backoff policy của client và ghi metric. Không coi `Retry-After` là lệnh phải chờ vô hạn; service cần có deadline tổng và retry budget.

## 13. Exponential backoff và jitter

Retry ngay lập tức có thể khiến nhiều client cùng retry tại một thời điểm, tạo retry storm. Exponential backoff tăng khoảng chờ theo số lần thử:

\[
delay_n = \min(cap, base \times 2^n)
\]

Thêm jitter ngẫu nhiên để phân tán các client:

\[
sleep_n \sim Uniform(0, delay_n)
\]

Ví dụ base 100 ms, cap 2 giây: các attempt tiếp theo có cửa sổ chờ tăng dần nhưng không vượt cap. Full jitter thường giúp giảm đồng bộ retry tốt hơn so với tất cả client chờ đúng cùng một khoảng cố định.

### Không backoff vượt deadline

Trước khi sleep, tính thời gian còn lại. Nếu delay lớn hơn phần deadline còn lại hoặc không còn đủ thời gian cho một attempt có ý nghĩa, dừng retry. Backoff không nên chiếm hết thời gian mà caller cần để xử lý kết quả.

### Không block event loop

Với reactive/non-blocking client, không gọi `Thread.sleep()` trên event loop. Dùng scheduler/timer bất đồng bộ hoặc retry operator có backoff. Với blocking worker, sleep vẫn chiếm worker thread; cần cân nhắc số retry, thời gian chờ và capacity của executor.

## 14. Giới hạn số lần thực hiện mạng

Một operation cần ít nhất ba budget riêng:

- `maxRedirects`: số redirect hop tối đa.
- `maxRetries`: số lần retry thêm sau attempt ban đầu.
- `maxNetworkAttempts`: tổng số lần gửi request qua mạng, bao gồm request đầu tiên, redirect hop và retry.

Đặt một giới hạn tổng giúp ngăn các policy kết hợp làm số lần gửi tăng ngoài dự kiến. Ví dụ:

| Budget | Giá trị ví dụ | Ý nghĩa |
|---|---:|---|
| Max redirects | 3 | Tối đa ba lần theo `Location` trong logical operation |
| Max retries | 2 | Tối đa hai lần thử lại do lỗi tạm thời |
| Max network attempts | 6 | Tổng số HTTP exchanges không vượt sáu, kể cả redirect và retry |
| Overall deadline | 8 giây | Toàn operation không được vượt ngân sách thời gian đã cấp |

Các giá trị chỉ minh họa; cần sizing theo SLO và service contract. Mỗi lần `send`/exchange được tính trước khi bắt đầu, kể cả khi thất bại ở DNS/connect/TLS trước khi nhận response. DNS resolver retries hoặc transport retries ẩn trong thư viện có thể làm số packet/socket attempt lớn hơn số HTTP exchanges; cần quan sát client/network layer nếu muốn budget vật lý chặt hơn.

### Đừng chỉ nhân maxRetries với maxRedirects

Nếu mỗi lần retry bắt đầu lại từ URL gốc và redirect chain chạy lại, số exchange tối đa có thể tăng theo tích của hai giới hạn. Một `maxNetworkAttempts` tổng duy nhất là hàng rào cuối cùng để bảo đảm không vượt budget ngay cả khi policy phức tạp.

## 15. Ví dụ bộ đếm attempt tổng

Một budget đơn giản có thể đếm mỗi lần client sắp gửi request:

```java
final class AttemptBudget {
    private final int maxAttempts;
    private final int maxRedirects;
    private final int maxRetries;
    private int used;
    private int redirects;
    private int retries;

    AttemptBudget(int maxAttempts, int maxRedirects, int maxRetries) {
        if (maxAttempts <= 0 || maxRedirects < 0 || maxRetries < 0) {
            throw new IllegalArgumentException("Invalid network budget");
        }
        this.maxAttempts = maxAttempts;
        this.maxRedirects = maxRedirects;
        this.maxRetries = maxRetries;
    }

    void acquireAttempt() throws IOException {
        if (used >= maxAttempts) {
            throw new IOException("Network attempt budget exhausted");
        }
        used++;
    }

    void recordRedirect() throws IOException {
        if (redirects >= maxRedirects) {
            throw new IOException("Redirect budget exhausted");
        }
        redirects++;
    }

    void recordRetry() throws IOException {
        if (retries >= maxRetries) {
            throw new IOException("Retry budget exhausted");
        }
        retries++;
    }
}
```

Khởi tạo một budget cho mỗi logical operation, ví dụ `new AttemptBudget(6, 3, 2)`. Gọi `acquireAttempt()` ngay trước mỗi lần gửi request, `recordRedirect()` khi quyết định follow `Location` và `recordRetry()` trước khi bắt đầu một retry. Chia sẻ cùng object budget qua các lần gọi lại từ URL ban đầu để giới hạn redirect/retry trên toàn operation. Ví dụ giả định một coordinator tuần tự điều khiển operation; nếu nhiều thread cùng cập nhật budget, cần đồng bộ hoặc dùng atomic state.

Budget này đếm application-level exchange, không đếm chính xác mọi DNS query, TCP SYN retransmission hoặc TLS record. Nếu client tự retry nội bộ, hãy cấu hình hoặc tính cả policy đó để không có attempt ẩn vượt giới hạn.

## 16. Kết hợp retry với redirect

Một logical operation có thể gặp redirect rồi response 503 ở endpoint mới. Cần xác định retry bắt đầu từ đâu:

- **Retry từ URL ban đầu:** chạy lại toàn chain; đơn giản hơn về semantics nhưng tốn thêm redirect hop và exchange.
- **Retry tại URL cuối:** giảm redirect lặp, nhưng URL cuối có thể chỉ là tạm thời hoặc phụ thuộc state của chain.

Không có lựa chọn đúng cho mọi service. Nếu retry tại URL cuối, cần bảo đảm redirect target vẫn hợp lệ và chưa hết lifetime; nếu retry từ đầu, phải tính mọi hop lặp lại vào attempt budget. Trong cả hai trường hợp, không vượt `maxNetworkAttempts` tổng và không đổi method/body trái với semantics.

## 17. Request body có thể replay hay không?

Retry/redirect 307/308 cần gửi lại body. Có ba trường hợp:

1. **Body nhỏ, immutable trong memory:** có thể tạo publisher mới từ byte array; cần giới hạn kích thước để tránh heap pressure.
2. **Body từ file:** có thể mở lại file và tạo stream/publisher mới; phải bảo đảm file còn tồn tại, nội dung không đổi và mỗi stream được đóng.
3. **Body từ live stream/socket:** thường không thể rewind; cần buffer/spool có quota hoặc không retry operation đó.

Với upload lớn, spool vào task workspace có giới hạn disk bytes, retention và cleanup. Không buffer toàn bộ body vào heap chỉ để hỗ trợ retry nếu kích thước không được kiểm soát.

### Retry không được làm body thay đổi

Nếu body được tạo động theo thời gian, mỗi retry có thể gửi payload khác. Với request ký số, timestamp/nonce hoặc checksum, cần tái tạo theo đúng contract và idempotency key. Server phải biết các attempt thuộc cùng một logical operation.

## 18. Deadline tổng cho redirect và retry

Timeout riêng cho từng attempt có thể khiến tổng operation kéo dài rất lâu. Ví dụ, 4 attempt × 5 giây timeout + 3 backoff có thể vượt nhiều lần deadline request.

Dùng deadline monotonic:

```java
import java.time.Duration;

final class Deadline {
    private final long endNanos;

    Deadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        this.endNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0;
    }
}
```

Trước mỗi redirect, retry, backoff hoặc lần gửi mới, kiểm tra deadline. Request timeout của từng attempt không được vượt thời gian còn lại. Với API DNS, proxy hoặc client có thao tác không thể interrupt, deadline ứng dụng là best-effort trừ khi toàn bộ stack hỗ trợ cancellation/deadline.

## 19. Retry nhiều tầng gây khuếch đại tải

Giả sử HTTP client retry 3 lần, service gateway retry 2 lần và caller retry 2 lần. Nếu mỗi tầng coi lần gọi xuống là một operation độc lập, số request có thể nhân lên rất lớn. Một outage nhỏ biến thành retry storm.

Các quy tắc:

- Chọn một tầng chủ đạo chịu trách nhiệm retry; tránh lặp policy ở mọi tầng.
- Truyền deadline và retry budget xuống các tầng.
- Giới hạn tổng attempts theo logical operation.
- Dùng backoff và jitter.
- Dùng circuit breaker/bulkhead để ngừng gửi khi dependency đang mất khả năng phục vụ.
- Không retry lỗi không transient hoặc request không idempotent.
- Theo dõi retry amplification ratio: số attempt trên mỗi logical operation.

Một circuit breaker mở có thể từ chối sớm mà không tạo network attempt mới. Khi half-open, chỉ cho một số probe nhỏ để kiểm tra phục hồi; không cho toàn bộ client reconnect cùng lúc.

## 20. Retry-After, rate limit và fairness

Khi nhận 429, client cần giảm tốc thay vì tăng tốc. Ngoài `Retry-After`, có thể dùng token bucket hoặc concurrency limiter theo destination/tenant. Nếu nhiều tenant dùng chung client, không để retry của một tenant chiếm toàn bộ pool và attempt budget của tenant khác.

Chính sách fairness có thể gồm:

- Per-destination max concurrent attempts.
- Per-tenant retry budget.
- Global connection/handshake cap.
- Queue admission limit và queue wait deadline.
- Retry budget theo tỷ lệ request thành công/đã nhận, tránh retry vô hạn trong outage.

Không xếp hàng retry vô hạn trong heap. Nếu operation không thể retry trước deadline, trả lỗi rõ ràng hoặc persist vào durable job queue theo nghiệp vụ.

## 21. Response body và connection reuse khi retry

Trước khi retry sau một HTTP response như 429/503, client phải xử lý response body theo contract của thư viện. Với streaming response, đóng body hoặc consume có giới hạn để connection được reuse/đóng đúng cách. Không giữ response body mở trong thời gian backoff nếu không cần.

Nếu body quá lớn, không đọc hết vào heap chỉ để giải phóng connection. Dùng streaming discard có giới hạn hoặc đóng stream để client quản lý connection theo implementation. Ghi nhận close/evict reason nếu connection không thể reuse.

Khi lỗi xảy ra trước khi có response, có thể không có body để đóng, nhưng socket/connection vẫn cần được client/pool xử lý theo lifecycle. Không tạo client mới cho mỗi retry nếu có thể reuse client và pool đúng cách.

## 22. Observability cho redirect và retry

Theo dõi riêng logical operation và từng network attempt:

| Metric | Ý nghĩa |
|---|---|
| Logical request count | Số operation caller yêu cầu |
| Network attempt count | Tổng số HTTP exchanges thực hiện |
| Redirect hop count | Số lần follow `Location` |
| Retry count | Số attempt lặp do lỗi transient |
| Attempt amplification ratio | Network attempts / logical operations |
| Redirect loop/limit exceeded | Redirect cycle hoặc chain quá dài |
| Retry budget exhausted | Dừng do hết attempt budget |
| Retry reason/status | Phân loại transport và HTTP status |
| Retry delay / Retry-After | Thời gian chờ trước attempt tiếp theo |
| Deadline exhausted | Dừng vì không còn thời gian |
| Request body replay count/bytes | Chi phí serialize/spool lại body |
| Connection reuse/new connection | Đánh giá DNS/TCP/TLS churn |
| Final outcome | Success, client error, server error, timeout, cancelled |

Log mỗi attempt nên có logical request ID, attempt index, redirect index, method, status/error category, destination đã chuẩn hóa và elapsed time. Không log Authorization, Cookie, body nhạy cảm hoặc full query string nếu chứa dữ liệu cá nhân.

### Cảnh báo

- Attempt amplification ratio tăng đột biến.
- Retry count cao cùng 429/503/504.
- Redirect limit exceeded hoặc loop tăng.
- Pool wait, new connection rate hoặc TLS handshake rate tăng.
- Operation hết deadline sau nhiều attempt.
- Retry của một destination chiếm tỷ lệ lớn capacity toàn client.

## 23. Kiểm thử redirect và retry

Test cần bao gồm:

1. Redirect một hop cùng origin.
2. Redirect cross-origin và xác minh credential/header không bị forward.
3. Redirect relative `Location`.
4. Redirect loop và max hop exceeded.
5. HTTPS-to-HTTP downgrade bị từ chối theo policy.
6. 301/302/303/307/308 với GET, POST và body replay semantics.
7. Missing/malformed `Location`.
8. Retry 429/503 với `Retry-After` delta-seconds và HTTP-date.
9. Retry transport failure trước response và lỗi sau khi server có thể đã commit.
10. Hết deadline trong backoff hoặc giữa redirect chain.
11. Hết max attempts tổng dù retry/redirect riêng vẫn còn budget.
12. Body stream được đóng và replay đúng; không leak connection/FD.
13. Retry nhiều tầng và circuit breaker không tạo amplification ngoài dự kiến.
14. Server trả body lớn hoặc chậm; client cleanup response body đúng lifecycle.

Load test cần mô phỏng outage một phần, latency cao, 429 burst, redirect cross-host và pool cold start. Đo attempt rate, CPU, FD, socket, memory, p95/p99 và downstream load.

## 24. Quy trình xử lý khi client tạo quá nhiều request

1. **Đo logical request và network attempt:** xác định amplification ratio.
2. **Tách redirect và retry:** bao nhiêu request do 3xx, bao nhiêu do transport/status retry.
3. **Xem destination chain:** có redirect loop, cross-origin hoặc DNS rotation không.
4. **Kiểm tra retry reason:** status, exception, timeout phase và idempotency.
5. **Kiểm tra tầng retry:** caller, SDK, gateway, service mesh và HTTP client có cùng retry không.
6. **Kiểm tra deadline:** attempt/backoff có vượt ngân sách request không.
7. **Kiểm tra body:** có serialize/spool lại, body quá lớn hoặc stream không replayable không.
8. **Kiểm tra pool/socket:** new connection rate, pool wait, FD, ephemeral port và TLS handshake.
9. **Giảm amplification:** hạ retry budget, thêm jitter, tôn trọng Retry-After, mở circuit breaker và giới hạn concurrency.
10. **Load test lại:** xác nhận số network attempts hữu hạn và dependency phục hồi không bị dồn tải.

Không chỉ giảm maxRetries để chữa mọi vấn đề. Redirect loop cần sửa routing/config; stale DNS cần xử lý pool lifetime; lỗi certificate cần sửa trust; request không idempotent cần thay semantics. Chọn biện pháp theo nguyên nhân.

## 25. Ví dụ tổng hợp: client gọi API qua redirect và retry

Một client gọi `https://api.example.com/v1/report`. Gateway trả 302 sang `https://reports.example.net/v1/report`. Endpoint mới thỉnh thoảng trả 503 cùng `Retry-After: 1`. Nếu client tự follow redirect và SDK retry ba lần, gateway cũng retry thêm, tổng số network exchanges có thể vượt xa số operation caller gửi.

Thiết kế có kiểm soát:

1. Dùng một HTTP client dùng chung với connection pool và redirect policy `NEVER` nếu cần kiểm soát chặt.
2. Cho phép redirect chỉ tới HTTPS host trong allowlist.
3. Giới hạn redirect hop, ví dụ tối đa hai hop cho operation này.
4. Không chuyển tiếp credentials/body nhạy cảm sang origin khác nếu chưa được phép.
5. Với 503/429, retry tối đa theo budget và tôn trọng `Retry-After`.
6. Dùng exponential backoff với full jitter và deadline tổng.
7. Đếm mỗi `send()` vào `maxNetworkAttempts` tổng, kể cả redirect và retry.
8. Chỉ retry operation idempotent hoặc POST có idempotency key được server thực thi.
9. Đóng response body của mọi attempt trước khi backoff hoặc redirect.
10. Theo dõi redirect count, retry count, attempt amplification, pool wait, TLS handshake và final outcome.

Ví dụ budget: một operation có tối đa sáu network exchanges, tối đa hai redirect hop, tối đa hai retry và deadline tám giây. Nếu redirect chain và retry đã dùng hết sáu exchanges, client dừng dù từng budget riêng còn lại. Nhờ đó, một lỗi dependency không thể làm operation tạo vô hạn kết nối/request.

## 26. Checklist review

Khi review HTTP client policy, hãy kiểm tra:

1. Redirect policy là NEVER/NORMAL/ALWAYS hay custom; lý do chọn là gì?
2. Có max redirect hop và phát hiện loop không?
3. `Location` được resolve/validate theo scheme, host, port và allowlist không?
4. Có chặn HTTPS downgrade và SSRF qua redirect không?
5. Authorization/cookie/secret header có bị forward sang origin khác không?
6. 301/302/303/307/308 có giữ/chuyển method và body đúng semantics không?
7. Request body có replayable không; file/stream được mở lại và đóng đúng không?
8. Retry status/exception có chọn lọc và phù hợp idempotency không?
9. Có tôn trọng `Retry-After`, exponential backoff và jitter không?
10. Có maxRetries và `maxNetworkAttempts` tổng không?
11. Redirect hop và retry có cùng tiêu thụ tổng attempt budget không?
12. Deadline tổng có bao gồm queue wait, network attempt và backoff không?
13. Có tránh retry chồng tầng ở caller, SDK, gateway và service mesh không?
14. Response body được consume/close trước retry/redirect không?
15. Có metric logical request, attempt, redirect, retry, reason và amplification ratio không?

## 27. Những điểm cần ghi nhớ

- Redirect là phản hồi 3xx đưa client tới URI khác; retry là thực hiện lại logical operation sau lỗi có thể tạm thời.
- Các status 301/302/303/307/308 có semantics method/body khác nhau; 307/308 giữ method và body.
- Java `HttpClient` có `NEVER`, `NORMAL`, `ALWAYS`; API chuẩn không có option công khai để đặt max redirect count.
- Mỗi redirect hop là một HTTP exchange và có thể tạo DNS/TCP/TLS/resource cost mới.
- Cross-origin redirect cần kiểm tra allowlist và loại bỏ credentials/secret headers theo policy.
- Retry chỉ nên áp dụng cho lỗi transient và operation idempotent hoặc có idempotency key server-side.
- 429/503 có thể chứa `Retry-After`; dùng backoff, jitter và deadline.
- Giới hạn riêng maxRedirects, maxRetries và tổng maxNetworkAttempts; đếm cả request đầu tiên, redirect và retry.
- Timeout của từng attempt không thay thế deadline tổng; backoff cũng tiêu thụ deadline.
- Request body phải replayable trước khi retry/307/308; không buffer không giới hạn trong heap.
- Tránh retry nhiều tầng, retry storm và retry operation có side effect không được bảo vệ.
- Theo dõi attempt amplification, redirect/retry reason, connection reuse, pool wait, TLS handshake và final outcome.

Redirect và retry là các cơ chế hữu ích nhưng mỗi lần gửi lại đều tiêu thụ tài nguyên và có thể lặp side effect. Khi tách rõ hop, retry và attempt budget; kiểm soát method/body, origin, idempotency và deadline; HTTP client có thể phục hồi lỗi tạm thời mà vẫn giữ số lần thực hiện mạng hữu hạn và bảo vệ các dependency phía sau.
