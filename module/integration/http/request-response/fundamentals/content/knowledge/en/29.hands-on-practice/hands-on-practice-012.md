# Mô phỏng timeout, thử lại và xác nhận hiệu ứng không bị tạo trùng

> **Chương:** Thực hành tổng hợp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải.

Một người dùng bấm **“Thanh toán”**; ứng dụng gửi `POST /payments`. Server đã ghi giao dịch, nhưng response đi về quá chậm nên HTTP client báo **timeout**. Ứng dụng gọi lại với cùng dữ liệu và vô tình tạo **hai giao dịch**. Vấn đề ở đây không đơn thuần là chọn thời gian timeout lớn hơn: client phải xử lý đúng trường hợp **“không biết server đã thực hiện tác dụng phụ hay chưa”**.

Bài này dựng một server HTTP mô phỏng tại `127.0.0.1`, làm cho client timeout **sau khi server đã ghi nhận hiệu ứng**, rồi so sánh retry thiếu kiểm soát với retry có `Idempotency-Key`. Bạn sẽ kiểm tra **ledger** phía server để chứng minh số hiệu ứng thực tế, thay vì chỉ suy luận từ status hoặc lỗi ở phía client. Cuối bài có chiến lược retry, các tình huống lỗi khó và mẫu báo cáo chẩn đoán.

Toàn bộ dữ liệu và mã định danh trong bài chỉ là giả lập. Ví dụ giúp hiểu ngữ nghĩa HTTP và nhất quán nghiệp vụ; nó **không phải hệ thống thanh toán dùng trong production**.

## 1. Ba sự kiện khác nhau: gửi yêu cầu, thực hiện hiệu ứng, nhận phản hồi

Xét một `POST` có tác dụng thay đổi trạng thái:

```mermaid
sequenceDiagram
    participant C as Java HTTP client
    participant S as HTTP server
    participant L as Ledger / trạng thái server
    C->>S: POST /payments
    S->>L: Tạo giao dịch pay-1
    L-->>S: Đã ghi nhận pay-1
    Note over S: Cố ý chờ trước khi trả response
    Note over C: Request deadline hết hạn
    C-->>C: HttpTimeoutException
    S--xC: HTTP 201 đến quá muộn
    Note over L: pay-1 vẫn tồn tại
```

Có thể cùng lúc đúng cả ba nhận định:

- **Client gặp lỗi timeout:** client không nhận được response hoàn chỉnh trong thời hạn được cấu hình.
- **Server đã thực hiện một hiệu ứng:** bản ghi đã được tạo hoặc dịch vụ bên ngoài đã nhận lệnh.
- **Kết quả của thao tác là chưa rõ đối với client:** exception không đủ chứng minh server đã hủy, rollback hay chưa từng nhận request.

Mô hình này giải thích vì sao **“timeout” không đồng nghĩa “thất bại nghiệp vụ”**. Một lỗi kết nối trước khi gửi request có thể hàm ý request chưa đến server, nhưng ứng dụng thường không thể biết chắc thời điểm dữ liệu đã được phía bên kia xử lý. Ngay cả khi request bị hủy ở client, server hoặc dependency có thể tiếp tục xử lý.

### 1.1. Các kiểu timeout không giống nhau

| Loại timeout / lỗi | Xảy ra ở đâu? | Client thường quan sát gì? | Đã chắc server chưa tạo hiệu ứng? |
|---|---|---|---|
| **DNS/connection failure** | Trước hoặc trong khi tạo kết nối | `UnknownHostException`, `ConnectException`, lỗi TCP/TLS | Không nên suy luận tổng quát, nhất là có proxy/retry ở tầng dưới |
| **Connect timeout** | Giai đoạn thiết lập kết nối | `HttpConnectTimeoutException` hoặc lỗi kết nối tương ứng | Chưa đủ dữ liệu về các tầng trung gian hoặc attempt khác |
| **Request/response timeout** | Quá thời hạn chờ cả trao đổi theo chính sách client | `HttpTimeoutException`, không có `HttpResponse` hữu ích | **Không** |
| **Gateway timeout** | Gateway hết thời gian chờ upstream | Có thể nhận **HTTP `504 Gateway Timeout`** | **Không** |
| **Backend/dependency timeout** | Server chờ database/dịch vụ khác quá lâu | Server có thể trả HTTP `5xx` hoặc tự hủy | Phụ thuộc transaction và dependency |
| **Connection reset sau gửi** | Kết nối bị ngắt trong lúc trao đổi | `IOException` hoặc lỗi truyền tải | **Không** |

Lỗi transport có thể xảy ra **không kèm HTTP status code**. HTTP `504` khác: đó là một response do gateway tạo và client đã nhận được status, nhưng cũng không chứng minh backend không hoàn tất tác dụng phụ.

Khi debug phải đối chiếu **client timeout, gateway timeout, server log và trạng thái giao dịch**. Không chuyển mọi `IOException` thành `500` vì `500 Internal Server Error` là một HTTP response, không phải tên chung cho lỗi mạng.

### 1.2. Mối quan hệ với phiên bản HTTP, header và body

Timeout có thể xảy ra trên HTTP/1.1, HTTP/2 hoặc HTTP/3; các giao thức thay đổi cách truyền và đa luồng, nhưng không loại bỏ tình huống client mất phản hồi sau khi server đã xử lý. Cấu hình proxy/gateway, HTTP keep-alive, connection reuse, redirect và retry tự động có thể khiến một hành động ở tầng ứng dụng kích hoạt nhiều attempt.

Với API JSON, `Content-Type` mô tả kiểu request body, `Accept` mô tả loại response chấp nhận, còn `Authorization` hoặc cookie có thể quyết định quyền thực hiện. Khi retry, cần giữ nhất quán những phần định nghĩa **cùng một ý định nghiệp vụ**, đồng thời tuyệt đối không in token/cookie thật vào log hoặc ví dụ chia sẻ.

## 2. Hiệu ứng “tạo trùng” là gì?

**Hiệu ứng nghiệp vụ** có thể là tạo thanh toán, gửi thông báo, trừ kho, đặt chỗ, phát hành hóa đơn hoặc tạo một job. Hai HTTP request có thể cùng payload nhưng không nhất thiết là **cùng một thao tác có chủ đích**.

Ví dụ:

1. Người dùng cố ý đặt hai đơn hàng cùng sản phẩm: đây có thể là **hai ý định khác nhau**, cần hai kết quả.
2. Người dùng đặt **một** đơn hàng, request đầu timeout và client retry: đây là **một ý định**, không nên tạo hai đơn.
3. Một request có cùng key nhưng body đã thay giá tiền: server không nên ngầm xem nó như retry hợp lệ.

Ta cần phân biệt **request attempt** và **logical operation**:

```text
logical operation: tạo một thanh toán cho đơn hàng O-001
    ├── attempt #1: POST, gửi thành công, response timeout
    ├── attempt #2: POST retry cùng ý định
    └── attempt #3: POST retry cùng ý định (nếu cần)

Mong đợi: số attempt có thể > 1; số giao dịch mới = 1.
```

Số lần client gửi request **không** phải số hiệu ứng nghiệp vụ đã phát sinh. Bằng chứng về “không tạo trùng” phải lấy từ **trạng thái authoritative ở server hoặc hệ thống nghiệp vụ** và phải có cách xác định các bản ghi thuộc cùng một ý định.

## 3. Safe, idempotent và retry là ba khái niệm cần tách bạch

Theo ngữ nghĩa HTTP:

| Method | Safe? | Idempotent theo ngữ nghĩa HTTP? | Quy tắc retry cần nhớ |
|---|---|---|---|
| `GET` | Có | Có | Thường có thể lặp để đọc, nhưng vẫn phải cân nhắc timeout, tải và kết quả cũ |
| `HEAD` | Có | Có | Phù hợp kiểm tra metadata, không có response body |
| `PUT` | Không | Có | Nhiều PUT cùng request có tác dụng trạng thái đích tương đương một lần, nếu API triển khai đúng |
| `DELETE` | Không | Có | Có thể trả status khác ở lần sau, nhưng trạng thái mong đợi vẫn là đã xóa |
| `POST` | Không | **Không mặc định** | Cần cơ chế cấp ứng dụng, ví dụ `Idempotency-Key` được server thực thi |
| `PATCH` | Không | **Không mặc định** | Phụ thuộc bản vá và hợp đồng; nên dùng precondition khi cập nhật có cạnh tranh |

**Safe** nghĩa là client không yêu cầu thay đổi trạng thái theo chủ ý. **Idempotent** nghĩa là tác dụng được dự kiến của nhiều request **giống hệt nhau** tương đương một request. Nó **không** bảo đảm mọi response phải có cùng status, body, timestamp hay cùng thời gian thực hiện.

Ví dụ, `DELETE /items/7` có thể trả `204` lần đầu và `404` lần sau, nhưng việc lặp lại vẫn để tài nguyên ở trạng thái không tồn tại. Ngược lại, `POST /payments` gọi hai lần có thể tạo hai payment ID mới.

Quan trọng: **không phải cứ gắn `Idempotency-Key` vào một POST là tự động an toàn**. Server phải hiểu, kiểm tra và thực thi quy tắc chống trùng; các API khác nhau có thể chọn header, phạm vi hiệu lực và phản hồi khác nhau. `Idempotency-Key` là một mẫu hợp đồng API phổ biến; việc nó có được hỗ trợ hay không phải được tài liệu API xác nhận.

## 4. Hợp đồng idempotency cho một thao tác có tác dụng phụ

Một thiết kế thường dùng:

1. **Client tạo một key mới cho mỗi logical operation**, ví dụ UUID ngẫu nhiên. Mọi retry của **cùng thao tác** dùng lại key đó.
2. **Server giới hạn phạm vi key** theo tenant/người dùng, loại tác vụ, endpoint hoặc method. Key của người này không được trở thành quyền xem kết quả người khác.
3. **Server so nội dung request với fingerprint đã lưu**. Cùng key nhưng payload khác phải bị từ chối theo hợp đồng, ví dụ `409 Conflict`.
4. **Server lưu trạng thái và kết quả thao tác đủ bền vững**, có cơ chế chống hai request song song cùng key cùng tạo hiệu ứng.
5. **Retry trả lại kết quả đã biết**, hoặc xử lý trạng thái đang chạy theo hợp đồng (`202`, `409` đang xử lý, hoặc chờ kết quả), mà không chạy tác dụng phụ lần hai.
6. **Có chính sách thời hạn lưu key** và hướng dẫn đối soát khi kết quả không chắc chắn. Key hết hạn có thể không còn bảo vệ thao tác cũ.

Một request điển hình:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: 6a24b8e2-1100-43b3-bb31-a8c719ab4761

{"orderId":"order-demo-01","amountVnd":50000}
```

Phản hồi tạo mới:

```http
HTTP/1.1 201 Created
Location: /payments/pay-1
Content-Type: application/json

{"paymentId":"pay-1","status":"accepted"}
```

Lần retry cùng key và cùng dữ liệu có thể trả lại `201`, `Location` và `paymentId` cũ. Một hệ thống khác có thể trả `200` với trạng thái hiện tại; đây là **lựa chọn hợp đồng**, không phải quy tắc HTTP bắt buộc cho mọi API.

```mermaid
flowchart TD
    A[POST có Idempotency-Key] --> B{Key đã tồn tại trong phạm vi này?}
    B -->|Chưa| C[Tạo bản ghi thao tác và hiệu ứng một cách nguyên tử]
    C --> D[Lưu kết quả rồi trả response]
    B -->|Đã có| E{Fingerprint payload khớp?}
    E -->|Không| F[409 Conflict; không tạo mới]
    E -->|Có| G{Trạng thái thao tác?}
    G -->|Hoàn tất| H[Trả lại kết quả đã lưu]
    G -->|Đang xử lý| I[Chờ hoặc trả trạng thái theo hợp đồng]
```

Khi áp dụng thực tế, bước tạo hiệu ứng và lưu trạng thái idempotency cần có **bảo đảm nhất quán**, ví dụ unique constraint trong database cùng transaction, trạng thái `PENDING`/`COMPLETED`, hoặc outbox và đối soát với hệ thống ngoài. Nếu hiệu ứng đã gửi đến payment provider nhưng server chết **trước khi lưu key/result**, retry vẫn có nguy cơ tạo trùng. Muốn bảo vệ xuyên hệ thống phải truyền **cùng idempotency token đến dependency có hỗ trợ** hoặc có cơ chế đối soát bền vững.

## 5. Phòng thí nghiệm: tạo timeout sau khi server đã ghi nhận payment

### 5.1. Phạm vi và sơ đồ

Cần **JDK 11 trở lên** và `curl` nếu muốn chạy thí nghiệm dòng lệnh. Bạn sẽ dùng một file Java có hai chế độ:

- `server`: lắng nghe `http://127.0.0.1:18082`, nhận POST và lưu payment trong **bộ nhớ tiến trình**.
- `client`: chạy nhiều attempt qua `java.net.http.HttpClient`, có một số attempt cố tình timeout; đọc `/summary` để xem số payment thực sự được tạo.

Các endpoint:

| Method + route | Chức năng |
|---|---|
| `GET /health` | Kiểm tra server sẵn sàng |
| `POST /payments` | Tạo payment giả; khi có key hợp lệ thì chống trùng |
| `GET /payments/{paymentId}` | Tra cứu kết quả giả sau khi đã tạo |
| `GET /summary` | Xem số payment và ID đã tạo, chỉ phục vụ lab |

Header `X-Demo-Slow-Response: true` khiến **server chờ 1.500 ms sau khi đã lưu payment**, rồi mới cố gắng trả response. Client cố ý đặt request timeout là **600 ms** cho attempt đầu. Vì vậy nếu request đã đến và server đã tạo record, client thường thấy `HttpTimeoutException` dù hiệu ứng vẫn tồn tại.

**Điều cần xác minh:** Đừng coi “thấy exception” là bằng chứng server đã ghi. Phải kiểm tra `/summary` và log server. Nếu môi trường quá chậm khiến request timeout **trước khi tới server**, phép thử đó chưa mô phỏng đúng kịch bản; cần chạy lại khi server sẵn sàng hoặc tăng deadline client nhưng vẫn giữ **ngắn hơn** 1.500 ms.

### 5.2. Mã Java tự chứa

Tạo file `TimeoutRetryLab.java` trong thư mục thực hành riêng:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class TimeoutRetryLab {
    private static final URI BASE = URI.create("http://127.0.0.1:18082");
    private static final String BODY =
            "{\"orderId\":\"order-demo-01\",\"amountVnd\":50000}";
    private static final String CHANGED_BODY =
            "{\"orderId\":\"order-demo-01\",\"amountVnd\":60000}";

    private static final AtomicInteger NEXT_ID = new AtomicInteger();
    private static final ConcurrentHashMap<String, Receipt> BY_KEY =
            new ConcurrentHashMap<>();
    private static final ConcurrentHashMap<String, Receipt> BY_ID =
            new ConcurrentHashMap<>();

    private static final class Receipt {
        final String id;
        final byte[] payloadHash;

        Receipt(String id, byte[] payloadHash) {
            this.id = id;
            this.payloadHash = payloadHash;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println("Usage: java TimeoutRetryLab server|client");
            return;
        }
        if ("server".equals(args[0])) {
            startServer();
        } else if ("client".equals(args[0])) {
            runClient();
        } else {
            System.out.println("Use server or client");
        }
    }

    private static void startServer() throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 18082), 0);
        server.createContext("/health", ex -> {
            if (!"GET".equals(ex.getRequestMethod())) {
                methodNotAllowed(ex, "GET");
                return;
            }
            send(ex, 200, "{\"ready\":true}");
        });
        server.createContext("/payments", TimeoutRetryLab::payments);
        server.createContext("/summary", TimeoutRetryLab::summary);

        // Cho phép attempt retry tới khi attempt đầu còn ngủ.
        server.setExecutor(Executors.newFixedThreadPool(8));
        server.start();
        System.out.println("Listening: http://127.0.0.1:18082");
    }

    private static void payments(HttpExchange ex) throws IOException {
        String path = ex.getRequestURI().getPath();
        String method = ex.getRequestMethod();

        if (path.startsWith("/payments/") && "GET".equals(method)) {
            String id = path.substring("/payments/".length());
            Receipt receipt = BY_ID.get(id);
            if (receipt == null) {
                send(ex, 404, "{\"error\":\"not_found\"}");
                return;
            }
            send(ex, 200, receiptJson(receipt));
            return;
        }

        if (!"/payments".equals(path)) {
            send(ex, 404, "{\"error\":\"not_found\"}");
            return;
        }
        if (!"POST".equals(method)) {
            methodNotAllowed(ex, "POST");
            return;
        }

        String type = ex.getRequestHeaders().getFirst("Content-Type");
        String mediaType = type == null ? "" :
                type.split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(mediaType)) {
            send(ex, 415, "{\"error\":\"unsupported_media_type\"}");
            return;
        }

        // Đọc tối đa 4097 byte để giới hạn request body của demo.
        byte[] body;
        try (InputStream in = ex.getRequestBody()) {
            body = in.readNBytes(4097);
        }
        if (body.length > 4096) {
            send(ex, 413, "{\"error\":\"payload_too_large\"}");
            return;
        }
        byte[] fingerprint = sha256(body);

        String key = ex.getRequestHeaders()
                .getFirst("Idempotency-Key");
        boolean keyed = key != null && !key.isBlank();
        if (keyed && !key.matches("[A-Za-z0-9._-]{1,64}")) {
            send(ex, 400, "{\"error\":\"invalid_key\"}");
            return;
        }

        // compute(...) đảm bảo một key chỉ tạo một Receipt trong
        // ConcurrentHashMap ở phạm vi tiến trình demo này.
        AtomicReference<Boolean> created = new AtomicReference<>(false);
        Receipt receipt;
        if (keyed) {
            receipt = BY_KEY.compute(key, (k, existing) -> {
                if (existing != null) return existing;
                created.set(true);
                return createReceipt(fingerprint);
            });
            if (!Arrays.equals(receipt.payloadHash, fingerprint)) {
                send(ex, 409, "{\"error\":\"key_reused_with_new_body\"}");
                return;
            }
        } else {
            receipt = createReceipt(fingerprint);
            created.set(true);
        }

        System.out.printf(
                "server: payment=%s key_present=%s created=%s%n",
                receipt.id, keyed, created.get());

        // CỐ Ý CHỜ SAU KHI ĐÃ GHI VÀO BY_ID/BY_KEY.
        if ("true".equalsIgnoreCase(ex.getRequestHeaders()
                .getFirst("X-Demo-Slow-Response"))) {
            try {
                Thread.sleep(1500);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                // Không rollback payment đã được tạo trước đó.
                return;
            }
        }

        ex.getResponseHeaders().set(
                "Location", "/payments/" + receipt.id);
        ex.getResponseHeaders().set(
                "X-Demo-Replayed", created.get() ? "false" : "true");
        // Có thể thất bại nếu client đã đóng kết nối vì timeout.
        send(ex, 201, receiptJson(receipt));
    }

    private static Receipt createReceipt(byte[] fingerprint) {
        Receipt receipt = new Receipt(
                "pay-" + NEXT_ID.incrementAndGet(), fingerprint);
        BY_ID.put(receipt.id, receipt);
        return receipt;
    }

    private static void summary(HttpExchange ex) throws IOException {
        if (!"GET".equals(ex.getRequestMethod())) {
            methodNotAllowed(ex, "GET");
            return;
        }
        List<String> ids = new ArrayList<>(BY_ID.keySet());
        Collections.sort(ids);
        StringBuilder body = new StringBuilder("{\"count\":")
                .append(ids.size()).append(",\"ids\":[");
        for (int i = 0; i < ids.size(); i++) {
            if (i > 0) body.append(',');
            body.append('"').append(ids.get(i)).append('"');
        }
        body.append("]}");
        send(ex, 200, body.toString());
    }

    private static String receiptJson(Receipt receipt) {
        return "{\"paymentId\":\"" + receipt.id
                + "\",\"status\":\"accepted\"}";
    }

    private static byte[] sha256(byte[] body) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(body);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private static void methodNotAllowed(
            HttpExchange ex, String allow) throws IOException {
        ex.getResponseHeaders().set("Allow", allow);
        send(ex, 405, "{\"error\":\"method_not_allowed\"}");
    }

    private static void send(
            HttpExchange ex, int status, String json) throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        ex.getResponseHeaders().set("Cache-Control", "no-store");
        ex.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static void runClient() throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        // Warm-up: kiểm tra server sẵn sàng trước khi mô phỏng timeout.
        HttpRequest health = HttpRequest.newBuilder(
                BASE.resolve("/health")).GET().build();
        System.out.println("health=" + client.send(
                health, HttpResponse.BodyHandlers.ofString()).statusCode());

        System.out.println("=== INITIAL LEDGER ===");
        showSummary(client);

        System.out.println("=== UNSAFE: retry WITHOUT key ===");
        attempt(client, "unsafe first", null, BODY, true, 600);
        showSummary(client);
        attempt(client, "unsafe retry", null, BODY, false, 3000);
        showSummary(client);

        System.out.println("=== SAFE: SAME key for SAME operation ===");
        String stableKey = UUID.randomUUID().toString();
        attempt(client, "safe first", stableKey, BODY, true, 600);
        showSummary(client);
        attempt(client, "safe retry", stableKey, BODY, false, 3000);
        attempt(client, "safe repeated retry", stableKey, BODY, false, 3000);
        showSummary(client);

        System.out.println("=== CONFLICT: SAME key, DIFFERENT body ===");
        attempt(client, "changed payload", stableKey,
                CHANGED_BODY, false, 3000);
        showSummary(client);
    }

    private static void attempt(HttpClient client, String label,
                                String key, String json,
                                boolean slow, int timeoutMs)
            throws InterruptedException {
        HttpRequest.Builder request = HttpRequest.newBuilder(
                BASE.resolve("/payments"))
                .timeout(Duration.ofMillis(timeoutMs))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json));

        if (key != null) {
            request.header("Idempotency-Key", key);
        }
        if (slow) {
            request.header("X-Demo-Slow-Response", "true");
        }

        try {
            HttpResponse<String> response = client.send(
                    request.build(), HttpResponse.BodyHandlers.ofString());
            System.out.printf("%s: status=%d body=%s replay=%s%n",
                    label, response.statusCode(), response.body(),
                    response.headers().firstValue("X-Demo-Replayed")
                            .orElse("n/a"));
        } catch (HttpTimeoutException timeout) {
            System.out.println(label +
                    ": timeout (no confirmed HTTP status)");
        } catch (IOException transportFailure) {
            System.out.println(label + ": transport_error=" +
                    transportFailure.getClass().getSimpleName());
        }
    }

    private static void showSummary(HttpClient client) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
                BASE.resolve("/summary"))
                .timeout(Duration.ofSeconds(3)).GET().build();
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        System.out.println("ledger=" + response.body());
    }
}
```

**Mục đích từng lựa chọn trong mã:**

- `ConcurrentHashMap.compute` tạo **một bản ghi duy nhất cho cùng key** trong một tiến trình server. Hai attempt có cùng key đến gần như đồng thời không cùng tạo hai `Receipt` mới. Nếu key khác, đó là hai ý định theo hợp đồng demo.
- `BY_ID` là **ledger quan sát được**. Bản ghi được thêm **trước** thời gian ngủ, để mô phỏng việc tác dụng phụ đã xảy ra nhưng response bị chậm.
- `sha256(body)` giúp server từ chối cùng key nhưng body khác. Trong lab chỉ chứa fixture không nhạy cảm; hash không phải cơ chế xác thực, và hash dữ liệu cá nhân thông thường cũng **không tự động ẩn danh dữ liệu**.
- `X-Demo-Slow-Response` chỉ có vai trò ép thời điểm gửi phản hồi trong lab, không phải header HTTP có ngữ nghĩa chuẩn.
- `X-Demo-Replayed` chỉ là header quan sát riêng của bài học, cho biết server tạo mới hay trả bản ghi đã có.
- `Cache-Control: no-store` thể hiện ý định không lưu response nghiệp vụ vào cache HTTP. Cơ chế **idempotency ở server không đồng nghĩa với cache HTTP**.
- `GET /summary` **cố ý không bảo vệ bằng xác thực** vì chỉ dùng loopback và dữ liệu giả. Trong hệ thống thật, ledger/chi tiết thanh toán phải có xác thực, phân quyền và kiểm soát dữ liệu nghiêm ngặt.

**Giới hạn cần nhớ:** Mã lab lưu `BY_ID` và `BY_KEY` trong RAM. Khi tiến trình restart, cả key và hiệu ứng giả đều mất; không có database transaction, bền vững, cleanup/TTL, auth, JSON validation, rate limiting, external payment provider, phân tán nhiều instance hay xử lý crash recovery. `compute` chỉ bảo vệ concurrency **trong một map của một tiến trình**, không cho phép khẳng định production sẽ có “exactly-once” xuyên dịch vụ.

### 5.3. Cách chạy

Mở terminal thứ nhất và biên dịch:

```bash
javac --add-modules jdk.httpserver TimeoutRetryLab.java
java --add-modules jdk.httpserver TimeoutRetryLab server
```

Giữ server chạy. Mở terminal thứ hai:

```bash
java --add-modules jdk.httpserver TimeoutRetryLab client
```

JDK của bạn cần có module `jdk.httpserver`; ví dụ sử dụng `java.net.http.HttpClient` có từ Java 11. Trong PowerShell, hai lệnh `javac`/`java` dùng cú pháp tương tự. Nếu cổng `18082` đã bị tiến trình khác chiếm, chọn cổng khác và sửa **cả** địa chỉ server lẫn hằng `BASE` trong file lab ở máy người học.

### 5.4. Dự đoán các kết quả cần đối chiếu

Bảng này biểu diễn **hành vi mong đợi sau khi đã xác nhận attempt đầu thực sự ghi ledger**. Số ID cụ thể phụ thuộc thứ tự chạy và dữ liệu còn trong server; không dùng bảng làm số đo thực tế.

| Lượt | Có key? | Deadline client | Tác dụng ở server | Client thường thấy |
|---|---|---:|---|---|
| Unsafe #1 | Không | 600 ms | Tạo payment A, chờ 1.500 ms | `HttpTimeoutException` |
| Unsafe retry | Không | 3.000 ms | **Tạo payment B mới** | `201` với ID B |
| Safe #1 | Có key K | 600 ms | Tạo payment C, chờ 1.500 ms | `HttpTimeoutException` |
| Safe retry | **Cùng K** | 3.000 ms | Không tạo mới; trả payment C | `201` với ID C |
| Safe retry lần nữa | **Cùng K** | 3.000 ms | Không tạo mới; trả payment C | `201` với ID C |
| Conflict | **Cùng K, body khác** | 3.000 ms | Không tạo mới | `409 Conflict` |

Nếu server bắt đầu từ ledger trống, và mỗi attempt đầu đã kịp ghi trước khi timeout, số bản ghi sau từng chặng thường là:

```text
Ban đầu:                    count = 0
Sau unsafe #1 timeout:      count = 1
Sau unsafe retry:           count = 2   <-- DUPLICATE theo cùng ý định
Sau safe #1 timeout:        count = 3
Sau safe retry K:           count = 3   <-- KHÔNG tăng
Sau safe retry K lần nữa:   count = 3   <-- KHÔNG tăng
Sau reuse K với body khác:  count = 3   <-- HTTP 409, KHÔNG tăng
```

Để đánh giá đúng, **đếm bản ghi mới sinh ra cho từng logical operation**, không chỉ nhìn tổng `count`: môi trường khác có thể có thao tác hợp lệ khác đang chạy. Trong lab, `GET /summary` trả danh sách payment ID, còn client in thông tin `X-Demo-Replayed` khi nhận được response. Nếu attempt đầu timeout, bạn không có ID từ response đó; ledger xác nhận tác dụng đã được ghi.

**Quan trọng:** Timeout trong demo được tạo **sau khi ghi trạng thái**. Nếu trên máy bạn attempt không đến server trước deadline, `count` sẽ không tăng ở attempt đó; trường hợp ấy mô phỏng “timeout trước khi có tác dụng phụ” và không chứng minh tình huống tạo trùng sau commit.

## 6. Kiểm tra lại bằng curl, tách điều khiển timeout khỏi Java

`curl` giúp nhìn rõ HTTP status và response header khi client **nhận được** phản hồi. Trên Windows PowerShell nên dùng `curl.exe` để tránh nhầm bí danh; ví dụ dưới dùng cách trích dẫn của Bash.

### 6.1. Gọi không có idempotency key

Giả sử server mới khởi động, ghi lại trạng thái ban đầu:

```bash
curl -sS 'http://127.0.0.1:18082/summary'
```

Lệnh đầu cố tình timeout sau khi request đã đến server:

```bash
curl -sS --max-time 0.6 -i \
  'http://127.0.0.1:18082/payments' \
  -H 'Content-Type: application/json' \
  -H 'X-Demo-Slow-Response: true' \
  --data '{"orderId":"order-demo-curl","amountVnd":50000}'
```

Một kết quả có thể là `curl: (28) Operation timed out...`. Exit code `28` biểu thị timeout theo curl; **đó không phải HTTP status `28`**. Hãy kiểm tra ledger trước khi thử lại:

```bash
curl -sS 'http://127.0.0.1:18082/summary'
```

Nếu ledger đã tăng một payment, retry cùng payload mà **không** có key:

```bash
curl -sS -i --max-time 4 \
  'http://127.0.0.1:18082/payments' \
  -H 'Content-Type: application/json' \
  --data '{"orderId":"order-demo-curl","amountVnd":50000}'
```

Bây giờ ledger tăng thêm một bản ghi. Nguyên nhân không phải server bỏ qua HTTP status, mà vì request retry được xử lý như **một lệnh tạo mới**.

### 6.2. Gọi cùng một key và kiểm chứng số bản ghi không tăng

Dùng key giả cố định cho **hai attempt của cùng bài thử**. Nếu chạy lại kịch bản như một thao tác mới, chọn key khác hoặc restart server lab.

```bash
curl -sS --max-time 0.6 -i \
  'http://127.0.0.1:18082/payments' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-demo-operation-A' \
  -H 'X-Demo-Slow-Response: true' \
  --data '{"orderId":"order-demo-curl-A","amountVnd":50000}'

curl -sS 'http://127.0.0.1:18082/summary'
```

Sau đó retry **giữ nguyên key và body**:

```bash
curl -sS -i --max-time 4 \
  'http://127.0.0.1:18082/payments' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-demo-operation-A' \
  --data '{"orderId":"order-demo-curl-A","amountVnd":50000}'
```

Kỳ vọng response có `201 Created`, `Location` tới payment cũ và `X-Demo-Replayed: true`. Gọi `/summary` để xác minh **không có payment mới**.

Thử gửi **cùng key nhưng body đã đổi**:

```bash
curl -sS -i --max-time 4 \
  'http://127.0.0.1:18082/payments' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-demo-operation-A' \
  --data '{"orderId":"order-demo-curl-A","amountVnd":60000}'
```

Kỳ vọng `409 Conflict` và ledger không đổi. Đây là lỗi hợp đồng do **key được dùng lại cho một yêu cầu khác**, không phải lỗi transport để retry vô hạn.

### 6.3. Điều gì xảy ra với response đã gửi sau timeout?

Sau 1.500 ms, server lab cố gửi response từ attempt đầu, nhưng client có thể đã đóng kết nối; gửi body có thể thất bại. Tình trạng đó **không xóa Receipt đã tạo trước đó**.

Nếu cần đo thời gian:

```bash
curl -sS -o /dev/null --max-time 4 \
  -w 'http=%{http_code} total_seconds=%{time_total}\n' \
  'http://127.0.0.1:18082/summary'
```

`time_total` là thời gian client curl nhìn thấy, không phải riêng thời gian xử lý server. Với lệnh timeout, `http_code` có thể là `000` nếu chưa nhận status; phải xem **exit code** và thông báo transport. Đừng suy luận đã có hoặc chưa có tác dụng phụ từ giá trị `000`.

## 7. Xác nhận không tạo trùng bằng bằng chứng gì?

Một phép thử đúng phải phân tách ba lớp:

| Lớp | Câu hỏi | Bằng chứng phù hợp |
|---|---|---|
| **Attempt phía client** | Đã gửi bao nhiêu lần, lúc nào timeout? | Client log: attempt number, method, route, elapsed time, error type |
| **Trao đổi HTTP** | Lần nào nhận status/header/body? | `201`, `409`, `Location`, `X-Demo-Replayed`, timeout không có response |
| **Trạng thái nghiệp vụ** | Có bao nhiêu payment thực sự được tạo cho cùng ý định? | Ledger/DB authoritative, unique constraint, idempotency record và payment ID |

Trong lab, hai lượt không key làm `BY_ID` tăng từ 0 lên 2, dù client chỉ nhận một `201`. Với key K, lượt đầu có thể timeout nhưng `BY_ID` tăng từ 2 lên 3; các retry sau không tăng thêm. Kết quả mong đợi:

```text
attempt count for operation K = 3
unique payment created for K = 1
last successful HTTP status = 201
first attempt timeout = true
payload conflict with K = 409
```

Tại production, nên dùng cơ sở dữ liệu hoặc payment provider làm nguồn xác nhận. Nếu server trả `201` nhưng giao dịch ngoài hệ thống vẫn có trạng thái chờ xử lý, cần phân biệt **bản ghi request** với **hiệu ứng tiền tệ thực tế**. Một bản ghi `PENDING`/`accepted` không tự chứng minh tiền đã được thu đúng một lần.

### 7.1. Công thức đánh giá cho tập thử

Đặt:

- `A` là tổng số HTTP attempts cho một tập logical operations.
- `L` là số logical operations được chấp nhận tạo hiệu ứng.
- `E` là số hiệu ứng nghiệp vụ được ghi nhận hợp lệ.
- `D` là số hiệu ứng phát sinh thêm ngoài mỗi thao tác dự kiến, theo khóa nghiệp vụ đã định nghĩa.

Ở lab, thao tác không key được người học **chủ động coi là cùng một ý định** để thấy `D = 1` sau hai lượt thành công phía server. Với key K, `D = 0` trong phạm vi lab và vòng đời tiến trình. Không nên chỉ nhìn `E / A`, vì có thể có 100 retry hợp lệ cho 1 thao tác hoặc nhiều thao tác riêng biệt cùng payload.

Với tập dữ liệu thật, cần định nghĩa khóa nghiệp vụ như `orderId + paymentAttemptId` hoặc correlation theo ý định; nếu không sẽ không phân biệt được **mua hai lần có chủ ý** với **hai request retry vô ý**.

## 8. Retry hợp lý: điều kiện, giới hạn và backoff

Retry có thể cải thiện khả năng phục hồi khi lỗi tạm thời, nhưng retry thiếu giới hạn có thể biến một lỗi nhỏ thành bão request hoặc tạo tác dụng phụ lặp.

### 8.1. Bảng quyết định sơ bộ

| Quan sát | Có nên retry? | Điều kiện quan trọng |
|---|---|---|
| `GET` thất bại vì mạng tạm thời | Thường cân nhắc được | Budget, deadline, tải server, cache và yêu cầu freshness |
| `PUT`/`DELETE` thất bại vì timeout | Có thể cân nhắc | Server triển khai ngữ nghĩa idempotent; xử lý precondition/race rõ ràng |
| `POST` tạo payment timeout sau khi gửi | **Không retry mù** | Cần idempotency do server bảo đảm hoặc truy vấn/đối soát kết quả |
| `429 Too Many Requests` | Có thể retry sau khi chờ | Tuân `Retry-After` khi hợp lệ; giới hạn tổng số attempt |
| `503 Service Unavailable` | Có thể là lỗi tạm thời | `Retry-After`, backoff, idempotency và khả năng lỗi kéo dài |
| `502` / `504` từ gateway | Có thể retry có kiểm soát | Upstream có thể đã xử lý; bảo vệ thao tác có tác dụng phụ |
| `408 Request Timeout` | Xét theo hợp đồng và lịch sử gửi | Không khẳng định trạng thái nghiệp vụ chỉ từ status |
| `400` / `401` / `403` / `415` / `422` | Thường **không** retry nguyên request | Sửa payload, xác thực/quyền hoặc media type trước |
| `409` do key cũ và payload khác | **Không retry cùng yêu cầu sai** | Điều tra việc tái sử dụng key hoặc sai định nghĩa logical operation |

Status `5xx` không tự bảo đảm **không có side effect**. Server có thể hoàn tất một phần việc rồi mới gặp lỗi khi ghi log, gọi dependency khác hoặc xây response. Trong trường hợp không chắc, cơ chế **idempotency + kiểm tra trạng thái** quan trọng hơn việc tăng số lần retry.

### 8.2. Backoff và retry budget

Một cách đặt lịch cơ bản:

```text
baseDelay   = 200 ms
attempt 1   = 0 ms (gửi lần đầu)
retry 1     = random(0, 200 ms)
retry 2     = random(0, 400 ms)
retry 3     = random(0, 800 ms)
maxDelay    = 2 giây
maxAttempts = 4 (tính cả lần đầu)
totalBudget = 6 giây
```

Đây là ví dụ **exponential backoff with full jitter**, không phải tham số tối ưu cho mọi hệ thống. Khi server cung cấp `Retry-After` có thể áp dụng, phải diễn giải thời gian đúng và tuân thủ chính sách tổng deadline, không vượt quá hạn mức nghiệp vụ. Client cần dừng retry khi không còn đủ thời gian hoặc khi lỗi chắc chắn không thể sửa bằng lặp lại.

Không bật retry ở **cả client, gateway và SDK** một cách độc lập mà không biết các tầng khác: ba tầng mỗi tầng retry ba lần có thể gây nhiều attempt đến backend hơn dự kiến. Cần quan sát `attempt_count` ở từng tầng để tránh khuếch đại tải.

### 8.3. Đừng đánh mất key giữa các retry

Sai:

```text
attempt 1: Idempotency-Key = random-1
attempt 2: Idempotency-Key = random-2  <-- server thấy một operation mới
attempt 3: Idempotency-Key = random-3  <-- lại tạo một operation mới
```

Đúng theo hợp đồng có key:

```text
logicalOperationId = tạo một lần khi người dùng bắt đầu thao tác
idempotencyKey     = UUID ngẫu nhiên gắn với logicalOperationId

attempt 1: cùng key, cùng payload ngữ nghĩa
attempt 2: cùng key, cùng payload ngữ nghĩa
attempt 3: cùng key, cùng payload ngữ nghĩa
```

Nếu một thao tác có thể được tiếp tục sau khi app restart, key phải được lưu an toàn đủ để **resume cùng operation**, tuân thủ vòng đời/key expiry của server. Nếu tạo key mới sau app restart mà không đối soát giao dịch cũ, hệ thống có thể phát sinh thao tác lần hai.

## 9. Những trường hợp cạnh tranh và sự cố cần tính đến

Lab dùng `ConcurrentHashMap.compute` để minh họa atomicity trong **một tiến trình**. Production cần mạnh hơn vì có nhiều instance, process crash, database transaction, message queue và hệ thống bên ngoài.

| Tình huống | Rủi ro nếu triển khai đơn giản | Cơ chế xử lý điển hình |
|---|---|---|
| Hai retry cùng key đến đồng thời ở **hai server instance** | Mỗi instance tự tạo payment vì cache/key nằm trong RAM riêng | Shared durable store, unique constraint hoặc atomic claim |
| Server crash sau khi charge provider nhưng trước khi lưu result | Retry có thể charge lần hai | Provider idempotency token, transaction/outbox, reconciliation |
| Key đang `PENDING` khi retry tới | Cả hai worker cùng thực hiện side effect | Lock/lease và state machine rõ ràng; trả `202`/chờ theo hợp đồng |
| Client tái dùng cùng key cho body khác | Nhầm hai thao tác thành một, hoặc đổi nội dung giao dịch cũ | Fingerprint payload, trả lỗi conflict có cấu trúc |
| Key hết hạn và client retry quá muộn | Có thể tạo payment mới | Contract TTL, query trạng thái bằng operation ID/đối soát |
| Retry sau HTTP `500` nhưng tác dụng đã xảy ra | Có thể tạo trùng | Lưu kết quả/dấu vết thao tác trước khi xác nhận; đối soát |
| Response cũ trong cache/proxy | Client tưởng thao tác mới đã thực hiện | Dùng cache policy đúng; tách HTTP cache khỏi idempotency store |
| Redirect sang endpoint khác | Method/header/key hoặc quyền bị thay đổi | Theo chính sách redirect; `307`/`308` bảo toàn method/body nhưng cần kiểm tra đích |
| Gateway retry tự động `POST` | Một request client có thể thành nhiều upstream attempts | Tắt retry không an toàn; end-to-end idempotency và tracing |
| Client hủy request khi người dùng rời trang | Backend có thể vẫn hoàn tất | Cung cấp operation status và cancellation có ngữ nghĩa riêng |

### 9.1. Giao dịch nguyên tử và ranh giới “exactly-once”

Với một cơ sở dữ liệu, thiết kế có thể tạo bảng `idempotency_records` có ràng buộc duy nhất trên `(tenant_id, operation_type, idempotency_key)`. Cần phối hợp việc lưu trạng thái record với thay đổi nghiệp vụ trong transaction phù hợp. Một request đồng thời có cùng key phải **đợi hoặc đọc kết quả của request đầu**, không tự thực thi lần hai.

Khi gọi dịch vụ ngoài (ví dụ payment gateway), database transaction nội bộ **không thể tự biến HTTP call ngoài hệ thống thành thao tác atomic cùng database**. Cần sử dụng idempotency phía provider, outbox/inbox, bù trừ hoặc đối soát. Vì thế “exactly-once delivery” xuyên mạng phân tán là một tuyên bố rất mạnh; mục tiêu thực tế thường là **at-least-once delivery kết hợp deduplication/transaction để đạt hiệu ứng nghiệp vụ đúng một lần trong phạm vi đã thiết kế**.

### 9.2. Idempotency-Key không phải chứng thực danh tính

Key không thay thế `Authorization`, OAuth token, session cookie hay kiểm tra quyền. Nếu một client khác biết key, không được mặc nhiên cho phép đọc phản hồi bí mật của chủ sở hữu. Server phải ràng buộc key vào principal/tenant và áp dụng authn/authz cho cả lần đầu lẫn retry. Tránh đưa key vào URL/query vì URL có thể bị log hoặc chuyển qua redirect; với log nên ghi **key_present** hoặc mã tương quan được phép, không công bố key thật.

## 10. Quan sát và chẩn đoán: giữ được bằng chứng mà không lộ dữ liệu

Khi kiểm tra lỗi “đã trừ tiền nhưng app báo timeout”, một bản log tốt có thể chứa:

```json
{
  "at_utc": "2026-01-01T00:00:00Z",
  "method": "POST",
  "route": "/payments",
  "http_status": null,
  "transport_error": "request_timeout",
  "attempt_number": 1,
  "elapsed_ms": 600,
  "idempotency_key_present": true,
  "logical_operation_ref": "lab-operation-001",
  "request_body_logged": false,
  "response_body_logged": false
}
```

Đây là **bản ghi minh họa**, không phải output thực tế từ máy người học. Ở server, bạn có thể có log cùng operation ID cho biết thời điểm bắt đầu, thời điểm commit, payment ID, trạng thái `PENDING`/`COMPLETED` và lần nào được replay.

Không ghi giá trị `Authorization`, `Cookie`, `Set-Cookie`, JWT, mật khẩu, OTP, tài khoản ngân hàng, địa chỉ, email, thông tin thanh toán, raw JSON body hoặc HAR chưa làm sạch. Với `curl -v`, `curl --trace` hoặc “Copy as cURL” của trình duyệt, cần **kiểm tra bản xuất cuối** trước khi chia sẻ; chúng có thể chứa secret trong header, URL hoặc payload.

**Mốc thời gian cần phân biệt:** Client có `elapsed_ms` tính bằng đồng hồ đo khoảng thời gian như `System.nanoTime()`; server có thời gian commit trong log/DB. Đồng hồ giữa máy có thể lệch. Khi muốn chứng minh response chậm **sau commit**, cần tương quan ID và các mốc được ghi bởi cùng nguồn thời gian hoặc có tracing phù hợp; không so timestamp từ hai máy như thể tuyệt đối đồng bộ.

Các chỉ số hữu ích:

| Metric / nhãn | Câu hỏi giúp trả lời |
|---|---|
| `request_attempts_total` | Có bao nhiêu attempt HTTP? |
| `http_responses_total{status}` | Client nhận các HTTP status nào? |
| `transport_timeouts_total` | Có bao nhiêu lần không nhận được response trước deadline? |
| `idempotency_replays_total` | Server đã trả kết quả cho key có sẵn bao nhiêu lần? |
| `idempotency_conflicts_total` | Có bao nhiêu lần dùng cùng key với payload khác? |
| `business_effects_created_total` | Có bao nhiêu hiệu ứng được commit thực tế? |
| `operation_outcome_unknown_total` | Có bao nhiêu attempt chưa xác định kết quả cần đối soát? |

Tránh gắn **key thô, email, order ID** hoặc token vào metric label vì có thể tạo cardinality lớn, tăng chi phí và rò rỉ dữ liệu. Nếu cần tra cứu một request, dùng request ID/trace ID có chính sách truy cập phù hợp.

## 11. Mẫu báo cáo kết quả thực hành

Mục tiêu của báo cáo là giúp người khác phân biệt **request attempt, HTTP outcome và business outcome**. Ghi rõ giá trị **đo thực tế** và nhận định **chỉ suy ra từ mã lab**.

```markdown
# Báo cáo: Timeout và retry POST /payments

## 1. Điều kiện thử
- Môi trường: local, 127.0.0.1:18082, JDK: [...]
- Client: Java HttpClient / curl, phiên bản: [...]
- Request: POST /payments, application/json, fixture giả
- Slow response: 1500 ms sau khi ghi hiệu ứng
- Deadline attempt đầu: 600 ms
- Chính sách retry: thủ công, tối đa [...] lần
- Idempotency: không key / cùng key K / key K nhưng body khác

## 2. Bằng chứng phía client
| Lượt | Logical operation | Có key? | Timeout? | HTTP status | Payment ID nhìn thấy |
|------|-------------------|---------|----------|-------------|---------------------|
| ...  | ...               | ...     | ...      | ...         | ...                 |

## 3. Bằng chứng phía server
| Trước/sau lượt | Ledger count | Payment IDs mới | Replay? |
|----------------|--------------|-----------------|---------|
| ...            | ...          | ...             | ...     |

## 4. Phân tích
- Mệnh đề đã được chứng minh: [...]
- Mệnh đề chỉ là giả thuyết: [...]
- Trường hợp chưa xác định được kết quả: [...]
- Giới hạn: in-memory, không crash recovery, không provider bên ngoài

## 5. Hành động
- Thêm/kiểm tra idempotency contract: [...]
- Kiểm tra DB unique constraint/transaction: [...]
- Điều chỉnh retry budget/backoff và timeout: [...]
- Thêm truy vấn reconciliation/status: [...]
- Tiêu chí thành công: mỗi logical operation hợp lệ có 1 hiệu ứng

## 6. An toàn
- Chỉ gửi route và metadata; không gửi token/cookie/body thật
- Đã rà soát file log/ảnh/HAR cuối cùng trước khi chia sẻ
```

### Ví dụ cách viết một kết luận có căn cứ

> Trên server lab vừa khởi động, hai POST cùng payload **không có key** làm ledger tăng từ 0 lên 2 dù attempt đầu bị timeout ở client; do đó việc retry thiếu cơ chế chống trùng đã tạo hai bản ghi. Khi dùng cùng key K và cùng body, các retry tiếp theo giữ nguyên payment ID và ledger count. Cùng K nhưng body khác trả `409` và không tạo bản ghi. Kết luận chỉ áp dụng cho mô hình in-memory của lab; chưa kiểm chứng crash recovery, database transaction hoặc hệ thống thanh toán bên ngoài.

Tránh viết “đã chứng minh exactly-once trong production” chỉ từ thí nghiệm trên máy. Một bài đo có thể chứng minh **một thuộc tính trong phạm vi điều kiện được kiểm soát**; phải kiểm tra thêm những tình huống đã nêu ở phần 9.

## 12. Câu hỏi ứng dụng và đáp án gợi ý

### A. Client nhận HttpTimeoutException, có nên hiển thị “Thanh toán thất bại” ngay?

**Gợi ý:** Không thể chắc chỉ từ timeout. Nên hiển thị trạng thái đang xác minh hoặc không xác định tùy UX; kiểm tra trạng thái theo operation/payment ID hoặc cơ chế reconciliation. Retry nếu có cơ chế idempotency được server hỗ trợ và phù hợp deadline.

### B. POST đầu đã tạo pay-1 nhưng client không nhận response; POST thứ hai không key tạo pay-2. Hai request có giống JSON thì tại sao không tự gộp?

**Gợi ý:** Payload giống nhau không chứng minh cùng ý định. Server cần idempotency contract hay khóa nghiệp vụ để biết đó là retry. Hai giao dịch mua giống hệt nhau có thể là hành động cố ý.

### C. Cùng Idempotency-Key, nhưng lần hai đổi `amountVnd` từ 50.000 sang 60.000. Server nên làm gì?

**Gợi ý:** Không chạy hiệu ứng mới với key cũ. Theo hợp đồng lab, trả `409 Conflict`, giữ ledger nguyên. Nếu đây là thao tác mới có chủ đích, client tạo operation/key mới sau khi giải quyết kết quả cũ.

### D. Có thể thay `ConcurrentHashMap` của lab bằng map thường rồi chạy hai request song song không?

**Gợi ý:** Không an toàn. Nếu hai thread cùng kiểm tra key chưa tồn tại rồi cùng tạo bản ghi, sẽ có hai hiệu ứng. Ở production còn nhiều instance nên cần shared durable store và unique constraint/atomic claim.

### E. Sau khi trả `201`, server chết và restart. Client retry cùng key. Điều gì xảy ra với lab?

**Gợi ý:** Bộ nhớ `BY_KEY`/`BY_ID` bị xóa khi restart. Lab có thể tạo lại payment ID mới, do đó demo **không** bảo vệ qua process crash. Production cần persistence và cơ chế đối soát với hiệu ứng bên ngoài.

### F. Gateway trả `504` khi gọi POST tạo job; client có quyền kết luận job chưa chạy không?

**Gợi ý:** Không. Gateway chỉ báo nó không nhận được upstream response trong thời hạn. Upstream có thể vẫn hoàn tất; kiểm tra trạng thái bằng operation ID và không retry mù.

### G. Có thể bật retry ở cả Java client và API gateway mà không đo attempt count không?

**Gợi ý:** Không nên. Retry ở nhiều tầng có thể nhân số upstream attempts, tạo thêm tải và hiệu ứng nếu không có idempotency. Cần phân bổ retry budget ở tầng có kiểm soát và quan sát được.

### H. `POST` có header `Idempotency-Key` nhưng backend không hề đọc header đó. Có an toàn hơn không?

**Gợi ý:** Không. Header chỉ là dữ liệu HTTP; không có logic server chống trùng thì mỗi POST vẫn có thể tạo hiệu ứng mới.

### I. GET kiểm tra trạng thái trả `304 Not Modified` sau `If-None-Match`. Có thể hiểu rằng payment chưa thay đổi không?

**Gợi ý:** `304` cho biết biểu diễn phù hợp với validator trong bối cảnh caching; phải chắc client có biểu diễn cũ hợp lệ và cache policy phù hợp. Không dùng `304` riêng lẻ để khẳng định **không có thao tác thanh toán** nếu không xét trạng thái nghiệp vụ và nguồn dữ liệu authoritative.

### J. Client đã nhận `409` do dùng lại key với payload khác. Có nên retry với cùng key để “đợi server hết bận” không?

**Gợi ý:** Không trong trường hợp conflict payload như lab. Phải phân biệt `409` do khác payload với `409` do operation đang xử lý nếu API chọn hợp đồng như vậy; đọc error code và tài liệu API trước khi quyết định.

## 13. Checklist trước khi coi thao tác đã được chống trùng

- [ ] Tôi phân biệt được **timeout ở client**, **HTTP `504` của gateway** và **trạng thái nghiệp vụ phía server**.
- [ ] Tôi tạo được tình huống server ghi payment trước rồi mới cố gửi response khiến client timeout.
- [ ] Tôi kiểm tra ledger sau attempt timeout thay vì kết luận từ exception.
- [ ] Tôi chứng minh retry không key có thể tạo thêm payment cho cùng ý định.
- [ ] Tôi dùng **một key ổn định cho một logical operation** và giữ payload có cùng ý nghĩa trong mọi retry.
- [ ] Tôi xác minh retry cùng key không làm tăng số bản ghi, và thấy `X-Demo-Replayed` khi server trả kết quả cũ.
- [ ] Tôi thử cùng key nhưng payload khác và xác nhận `409`, ledger không tăng.
- [ ] Tôi hiểu idempotency phải được **server thực thi**, không xuất hiện chỉ nhờ client thêm header.
- [ ] Tôi có chính sách timeout, số attempt, backoff/jitter, `Retry-After` và deadline cho tình huống thực tế.
- [ ] Tôi xét đến concurrency, multiple instance, crash recovery, key expiry, database transaction và dependency ngoài khi thiết kế production.
- [ ] Tôi có cách đối soát khi client không nhận response, không khẳng định payment thành công/thất bại từ HTTP status một cách đơn giản.
- [ ] Tôi chỉ đưa vào báo cáo metadata cần thiết; đã loại token, cookie, body cá nhân và kiểm tra bản xuất cuối cùng.

**Ghi nhớ:** Timeout là thông tin về **khả năng quan sát kết quả ở một tầng**, không phải phán quyết chắc chắn về hiệu ứng nghiệp vụ. Một HTTP client tốt biết **khi nào nên retry, dùng lại key nào, phải chờ hoặc đối soát ở đâu**. Một server tốt bảo vệ **một ý định khỏi bị thực hiện lặp** bằng cơ chế nhất quán bền vững và hợp đồng kết quả rõ ràng. Kết hợp hai phía mới giúp hệ thống request-response chịu được lỗi truyền tải mà không tạo trùng thao tác.
