# Cấu hình connect timeout, request timeout và giới hạn phạm vi tác dụng

Trong một hệ thống tích hợp dịch vụ, một HTTP request có thể bị chậm vì nhiều lý do: DNS phân giải lâu, không mở được kết nối TCP, kết nối cũ không còn dùng được, máy chủ xử lý chậm, phản hồi về chậm hoặc dữ liệu được tải dưới dạng stream quá lâu. Nếu chỉ khai báo một con số “timeout 3 giây” mà không hiểu **con số đó bắt đầu áp dụng ở đâu và dừng ở đâu**, ứng dụng vẫn có thể giữ tài nguyên quá lâu hoặc thử lại không an toàn.

Bài này thuộc chương **JDK HttpClient** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Ta thực hành API chuẩn `java.net.http` trên **Java 21**, đặc biệt là `HttpClient.Builder.connectTimeout(Duration)` và `HttpRequest.Builder.timeout(Duration)`, rồi xác định giới hạn của chúng trong một ứng dụng cần URI đúng, header/xác thực phù hợp, xử lý response, retry, quản lý kết nối, quan sát và kiểm thử lỗi mạng. Các khái niệm vẫn hữu ích khi triển khai với Spring `RestClient` hoặc `WebClient`, nhưng tên cấu hình và phạm vi cụ thể ở hai thư viện này phụ thuộc transport bên dưới.

## 1. Ba câu hỏi mà một cấu hình timeout cần trả lời

Giả sử `OrderService` gọi `GET https://inventory.example.com/v1/stock?sku=ABC-123`. Hệ thống muốn trả kết quả đặt hàng trong **1.500 ms**, trong đó việc kiểm tra dữ liệu, lưu đơn hàng và phản hồi cho người dùng cũng tiêu tốn thời gian. Cần tách ba câu hỏi:

1. **Bao lâu để thiết lập kết nối mới?** Nếu upstream không nhận kết nối hoặc đường mạng không thông, client nên ngừng chờ khi nào?
2. **Bao lâu để một request nhận được response theo cơ chế HTTP client?** Một kết nối đã mở không có nghĩa server sẽ phản hồi.
3. **Toàn bộ nghiệp vụ có thể sử dụng bao nhiêu thời gian?** Có thể có nhiều request, nhiều lần thử, khoảng backoff, giải mã JSON và ghi dữ liệu. Tổng này không tự được bảo vệ bởi timeout của một request riêng lẻ.

Ba khái niệm không thay thế nhau:

| Khái niệm | Cấu hình trong JDK HttpClient | Phạm vi cần hiểu | Không thay thế được |
|---|---|---|---|
| **Connect timeout** | `HttpClient.newBuilder().connectTimeout(duration)` | Giới hạn **việc thiết lập kết nối mới**, khi một kết nối mới là cần thiết | Thời gian server xử lý, response, đọc stream, deadline toàn nghiệp vụ |
| **Request timeout** | `HttpRequest.newBuilder(uri).timeout(duration)` | Giới hạn thời gian nhận response cho **HTTP request này** theo hợp đồng JDK | Deadline của nhiều request/retry; tất cả công việc sau khi response được bàn giao |
| **Business deadline** | Chính ứng dụng quản lý bằng clock/deadline, cancellation và thời gian còn lại | Ngân sách của **toàn bộ thao tác nghiệp vụ** | Không được JDK tự suy ra từ các timeout ở trên |

Trong Java 21, cả `connectTimeout` lẫn `timeout` nhận `java.time.Duration`. Chúng là **cấu hình giới hạn chờ**, không phải cam kết “máy chủ đã dừng xử lý” khi đồng hồ ở phía client hết hạn.

## 2. Đường đi thực tế của một HTTP call

Một lời gọi HTTPS có thể đi qua các bước sau:

```mermaid
flowchart LR
    A["Xây URI + headers"] --> B["DNS / chọn proxy"]
    B --> C{"Có kết nối phù hợp tái sử dụng?"}
    C -->|Không| D["Mở kết nối mới"]
    C -->|Có| E["Gửi HTTP request"]
    D --> F["Thiết lập TLS / transport"]
    F --> E
    E --> G["Máy chủ nhận và xử lý"]
    G --> H["Nhận status + headers"]
    H --> I["Nhận / xử lý response body"]
    I --> J["Giải mã và validate"]
```

Cấu hình `connectTimeout` liên quan nhánh **mở kết nối mới**. Nếu một kết nối HTTP/1.1 keep-alive hoặc HTTP/2 đã sẵn sàng để sử dụng, request có thể đi thẳng qua kết nối đó. Trong khi đó, timeout gắn trên `HttpRequest` áp dụng cho **request được gửi**, không phụ thuộc việc có tạo kết nối mới hay không.

Các thư viện, hệ điều hành và proxy có thể thực hiện một số bước theo cách khác nhau. Chẳng hạn, DNS, TLS, proxy tunneling hoặc chờ tài nguyên nội bộ không có một “timeout riêng” thống nhất được bảo đảm bởi hai builder API này. Không được khẳng định một connect timeout sẽ giới hạn chắc chắn **mọi giai đoạn trước khi nhận response**.

### Trường hợp reuse connection làm connect timeout không được dùng

1. Lần gọi đầu tiên thiết lập kết nối thành công tới `inventory.example.com`.
2. Client giữ và tái sử dụng kết nối đủ điều kiện cho lần gọi kế tiếp.
3. Lần gọi thứ hai gửi request trên kết nối cũ; server mất nhiều giây mới phản hồi.
4. **Connect timeout không giải quyết sự chậm trễ của lần gọi thứ hai** vì không có hoạt động thiết lập kết nối mới cần áp giới hạn đó.
5. Request timeout riêng mới là giới hạn chờ thích hợp cho response của lần gọi này.

Đây là lý do một ứng dụng chỉ đặt `connectTimeout(Duration.ofSeconds(1))` nhưng không đặt timeout cho từng request vẫn có thể bị chờ lâu khi downstream nhận kết nối nhưng không trả phản hồi.

## 3. Cấu hình tối thiểu trên Java 21

Ví dụ Java 21 dưới đây cho thấy chính xác hai vị trí cấu hình:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(750))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock?sku=ABC-123"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofString());
```

**Điều gì xảy ra trong ví dụ?**

- `750 ms` là ngưỡng thiết lập **kết nối mới** được cấu hình ở `HttpClient`. Một request dùng kết nối tái sử dụng có thể không cần tới nó.
- `2 giây` là giới hạn nhận response được cấu hình **trên request**.
- Với `GET` không có body, cần `Accept: application/json` nếu muốn yêu cầu response JSON; không cần khai `Content-Type` cho body không tồn tại.
- `followRedirects(NEVER)` ở đây tránh thay đổi đích gọi không chủ ý trong ví dụ. Nếu cần redirect, phải kiểm soát host, scheme và header xác thực; chính sách redirect còn có thể ảnh hưởng thời gian request.
- `send(...)` là lời gọi đồng bộ. Nó **không tự ném exception chỉ vì HTTP status là `404`, `429` hoặc `503`**: khi nhận response, code phải tự đọc `statusCode()`.
- Client nên được **tái sử dụng** cho nhiều request. Tạo một `HttpClient` mới cho từng call sẽ làm mất nhiều lợi ích của kết nối được tái sử dụng, pool và tài nguyên transport.

`HttpClient` và `HttpRequest` là các đối tượng đã build với cấu hình cho phạm vi riêng. Có thể dùng cùng `HttpClient` cho nhiều `HttpRequest` có timeout khác nhau:

```java
HttpRequest fast = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/health"))
        .timeout(Duration.ofMillis(300))
        .GET()
        .build();

HttpRequest slower = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/reports/daily"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
```

Tuy cả hai request dùng chung client với cùng connect timeout, chúng có **request timeout khác nhau**. Không cần tạo hai client chỉ vì một endpoint được phép chờ 300 ms còn endpoint khác chờ 5 giây. Nếu chúng cần chính sách kết nối, proxy, TLS hoặc authentication khác nhau, có thể cân nhắc client riêng theo phạm vi thiết kế.

### Kiểm tra cấu hình thực tế

API cung cấp accessor trả về `Optional<Duration>`:

```java
System.out.println(httpClient.connectTimeout());
// Optional[PT0.75S]

System.out.println(request.timeout());
// Optional[PT2S]
```

Nếu không cấu hình `connectTimeout`, `httpClient.connectTimeout()` là `Optional.empty()`; nếu không cấu hình `request.timeout(...)`, `request.timeout()` cũng rỗng. Với request timeout, JDK mô tả tác dụng của việc không đặt giới hạn như một duration vô hạn theo chính sách của API: **không nên phụ thuộc vào mặc định vô hạn cho call tích hợp quan trọng**.

### Điều kiện hợp lệ của Duration

Cả hai API yêu cầu duration **dương**. `Duration.ZERO` hoặc duration âm sẽ gây `IllegalArgumentException`; truyền `null` sẽ không hợp lệ. Hãy cấu hình các giá trị có ý nghĩa thay vì cố biểu diễn “không giới hạn” bằng số 0:

```java
Duration timeout = Duration.ofMillis(800);

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(timeout)
        .GET()
        .build();
```

Đơn vị `Duration` có thể biểu diễn từ mili giây tới giây; độ chính xác thực tế của timer và hệ điều hành có thể khác giá trị đã khai báo. Không dùng timeout cực nhỏ để kỳ vọng chính xác tuyệt đối tới từng mili giây.

## 4. Cách phân biệt timeout exception

JDK có hai exception quan trọng:

- `java.net.http.HttpTimeoutException`: request vượt timeout tương ứng.
- `java.net.http.HttpConnectTimeoutException`: một kiểu timeout **cụ thể khi thiết lập kết nối**, là **subclass** của `HttpTimeoutException`.

Vì là quan hệ kế thừa, **bắt `HttpConnectTimeoutException` trước `HttpTimeoutException`** nếu muốn tách hai nhóm:

```java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    HttpResponse<String> response =
            httpClient.send(request, HttpResponse.BodyHandlers.ofString());

    if (response.statusCode() == 200) {
        // Đọc + validate body theo hợp đồng.
    } else {
        // Đây là HTTP response có status; không phải timeout.
    }
} catch (HttpConnectTimeoutException ex) {
    // Không mở được kết nối mới kịp thời hạn.
    throw new IllegalStateException("CONNECT_TIMEOUT", ex);
} catch (HttpTimeoutException ex) {
    // HTTP request không nhận response trong thời gian chờ.
    throw new IllegalStateException("REQUEST_TIMEOUT", ex);
} catch (IOException ex) {
    // DNS, TLS, reset kết nối và các lỗi I/O khác.
    throw new IllegalStateException("HTTP_TRANSPORT_ERROR", ex);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("INTERRUPTED", ex);
}
```

**Không gộp các lỗi khác nhau vào “timeout”:**

| Kết quả/exception | Có HTTP status? | Phân loại khởi đầu |
|---|---|---|
| Response `504 Gateway Timeout` | **Có**, status `504` | HTTP error từ gateway |
| Response `408 Request Timeout` | **Có**, status `408` | HTTP error từ server |
| `HttpConnectTimeoutException` | Thường không có response thành công bàn giao cho caller | Connect timeout khi mở kết nối |
| `HttpTimeoutException` | Không nhận response theo yêu cầu timeout | Request timeout |
| `UnknownHostException` hoặc lỗi DNS được bọc trong `IOException` | Không có status response | Lỗi kết nối/DNS |
| TLS certificate/handshake exception | Không nhận HTTP response ứng dụng hoàn chỉnh | TLS/transport, cần sửa cấu hình tin cậy |
| `IOException` do response bị cắt | Có thể đã thấy headers trong nội bộ transport | Lỗi I/O khi trao đổi/đọc body |
| Status `200` nhưng JSON sai schema | **Có**, status `200` | Decode/contract error, không phải timeout |

Cần lưu cả **HTTP status khi có** và **nguyên nhân exception khi không có**. Không tự gán HTTP `504` cho một `HttpTimeoutException` vì đó là mã status mà client **không thực sự nhận từ downstream**.

### Timeout không đồng nghĩa “server chưa xử lý”

Xem lời gọi thanh toán:

```mermaid
sequenceDiagram
    participant O as OrderService
    participant P as Payment API
    O->>P: POST /payments (Idempotency-Key: order-901)
    P->>P: Ghi nhận giao dịch
    P--xO: Response đến trễ hoặc mất kết nối
    Note over O: HttpTimeoutException
    Note over P: Giao dịch có thể đã hoàn tất
    O->>P: Tra cứu /payments/by-key/order-901
    P-->>O: Trạng thái theo hợp đồng
```

Khi timeout ở phía client, **chỉ biết client hết thời gian chờ**. Không có cơ sở để khẳng định server đã rollback, chưa nhận request hay chưa tạo tác dụng phụ. Với `POST` thu tiền, cần giữ trạng thái `PENDING/UNKNOWN`, đối soát bằng khóa giao dịch hoặc dùng cơ chế idempotency được upstream cam kết trước khi retry.

## 5. Giới hạn phạm vi: connect timeout không bảo vệ những gì?

API `HttpClient.Builder.connectTimeout(...)` được mô tả cho tình huống **một kết nối mới cần được thiết lập**. Nếu không thiết lập được kết nối trong khoảng đó, call có thể kết thúc bằng `HttpConnectTimeoutException`.

Đừng suy rộng nó thành timer cho mọi bước từ đầu tới cuối:

| Giai đoạn / tình huống | Có thể trông cậy vào connect timeout? | Giải thích |
|---|---|---|
| Đang mở một kết nối mới và việc mở vượt hạn | **Có, theo hợp đồng API** | Đây là mục đích chính của connect timeout |
| Đã có kết nối phù hợp, HTTP/1.1 keep-alive hoặc HTTP/2 | **Không** | Không cần mở kết nối mới; server vẫn có thể phản hồi chậm |
| Server đã nhận headers và đang xử lý | **Không** | Cần request timeout và deadline nghiệp vụ |
| Đang gửi một request body lớn | **Không đủ** | Thời gian upload có thể kéo dài do truyền dữ liệu/chặn luồng |
| Response body tải nhiều MB hoặc stream liên tục | **Không** | Cần policy kích thước, thời gian và vòng đời đọc stream |
| DNS hoặc proxy phát sinh thời gian chờ riêng | **Không cam kết bao phủ mọi pha** | Cần kiểm tra thực thi, môi trường và deadline tổng |
| TLS handshake/cert validation | **Không giả định bao phủ toàn bộ** | TLS còn có lỗi xác thực và timer riêng theo transport |
| Chờ tài nguyên ứng dụng hoặc pool | **Không** | Đây không phải lúc nào cũng là thao tác tạo kết nối TCP mới |

Ví dụ cấu hình `connectTimeout = 500 ms` **không đảm bảo** một call sẽ thất bại trong 500 ms nếu tên miền không phân giải được hoặc server trì hoãn phản hồi trên kết nối đã mở. Khi cần mục tiêu end-to-end, phải có request timeout, deadline tổng và test riêng những giai đoạn quan trọng.

### HTTP/2 làm việc “mở kết nối mới” còn ít xảy ra hơn

Trong HTTP/2, nhiều HTTP stream có thể dùng chung một kết nối nếu khả năng và chính sách transport cho phép. Một kết nối đang hoạt động không đồng nghĩa mọi stream đều có thể hoàn tất nhanh. Nếu một stream chờ server xử lý quá lâu, việc tăng connect timeout không có ích. Tình huống này cần giới hạn chờ trên request/stream và giới hạn tài nguyên, số request đồng thời phù hợp.

JDK có thể thương lượng HTTP/1.1 hoặc HTTP/2 dựa trên hỗ trợ của server và các điều kiện transport. Đặt ưu tiên HTTP/2 không bảo đảm mọi kết nối sử dụng HTTP/2.

## 6. Giới hạn phạm vi: request timeout không phải deadline toàn hệ thống

`HttpRequest.Builder.timeout(Duration)` đặt một timeout **cho HTTP request**, theo hợp đồng là thời gian nhận response. Nhưng nghiệp vụ có thể bao gồm nhiều việc nằm **ngoài** request đó:

```text
OrderService - deadline tổng 1.500 ms
    ├── Validate & DB read                  200 ms
    ├── Inventory request                   400 ms
    ├── Backoff trước retry                  100 ms
    ├── Inventory request lần hai            400 ms
    ├── Pricing request                     250 ms
    └── DB write/return                      150 ms
                                          --------
                                          1.500 ms
```

Nếu mọi lần gọi HTTP đều được đặt `timeout = 2 giây`, riêng một call chậm đã đủ phá deadline toàn luồng. Nếu retry ba lần, tổng thời gian có thể cộng dồn: *retry không tự động chia sẻ request timeout*. Bảo vệ luồng tổng thể cần tính **thời gian còn lại** trước khi bắt đầu từng call.

### 6.1. Response body stream có vòng đời riêng

Cần chú ý khác biệt giữa response được **buffer** và body được **stream**:

- `BodyHandlers.ofString()` và `BodyHandlers.ofByteArray()` thu thập body để bàn giao cho caller dưới dạng chuỗi/byte array; cần cân nhắc kích thước response và chi phí bộ nhớ.
- `BodyHandlers.ofInputStream()` trao cho caller một `InputStream` để đọc body sau đó. Việc đọc stream của ứng dụng có thể tiếp tục **sau khi `HttpResponse<InputStream>` đã được trả về**.
- Timeout đã đặt trên request **không nên được xem là một bảo đảm deadline cho toàn bộ công việc đọc và xử lý stream sau khi phương thức trả response**. Ứng dụng phải giới hạn số bytes, thời gian đọc, đóng stream và xử lý cancellation theo yêu cầu.

Ví dụ stream:

```java
HttpRequest download = HttpRequest.newBuilder(
                URI.create("https://reports.example.com/v1/export"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<java.io.InputStream> response = httpClient.send(
        download, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream in = response.body()) {
    // Đọc qua một bộ xử lý có giới hạn bytes và deadline riêng.
    // Không coi timeout 3 giây ở trên là giới hạn tuyệt đối
    // cho toàn bộ thời gian xử lý stream của ứng dụng.
}
```

Nếu tải một tệp quá lớn, không nên chỉ tăng `request.timeout` đến vài phút rồi bỏ qua giới hạn dung lượng, kiểm tra `Content-Length` (khi có), tốc độ đọc, khả năng cạn bộ nhớ và quyền hủy tác vụ. Với nội dung stream có thể không bao giờ kết thúc, cần cơ chế cắt/giới hạn có kiểm soát ở tầng tiêu thụ.

### 6.2. Không có “global request timeout” trên HttpClient.Builder

`HttpClient.Builder` có `connectTimeout(...)`, nhưng không cung cấp một phương thức `requestTimeout(...)` chuẩn đặt giới hạn cho mọi `HttpRequest` theo cùng cách. Trong API Java 21, timeout chờ response được khai trên **`HttpRequest.Builder.timeout(...)`**.

Nếu mọi endpoint phải có một timeout mặc định theo chính sách tổ chức, có thể tạo **factory/helper dựng request** và bắt buộc các caller đi qua đó. Có thể sử dụng `HttpRequest.newBuilder(...)` từ một chỗ tập trung và lấy giá trị từ cấu hình; cần kiểm soát những đường đi tạo request thủ công bỏ sót timeout.

## 7. Ví dụ hoàn chỉnh: GET với timeout và phân loại phản hồi

Đoạn sau dùng JDK HttpClient, URI có tham số được mã hóa theo quy tắc form/query của API, header `Accept`, timeout theo từng request và phân biệt timeout với HTTP status. Ví dụ chỉ trả JSON dạng chuỗi để tập trung vào timeout; production cần JSON parser và validate schema.

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class InventoryGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(600))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String getStockJson(String rawSku) {
        String sku = URLEncoder.encode(
                rawSku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + sku);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response;
        try {
            response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
        } catch (HttpConnectTimeoutException ex) {
            throw new DownstreamTimeout("CONNECT", ex);
        } catch (HttpTimeoutException ex) {
            throw new DownstreamTimeout("REQUEST", ex);
        } catch (IOException ex) {
            throw new DownstreamUnavailable(ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new DownstreamUnavailable(ex);
        }

        return switch (response.statusCode()) {
            case 200 -> response.body();
            case 404 -> throw new IllegalArgumentException(
                    "Không tìm thấy SKU");
            case 429 -> throw new DownstreamBusy(
                    "Inventory API giới hạn tần suất");
            default -> throw new DownstreamUnavailable(
                    new IllegalStateException(
                            "HTTP " + response.statusCode()));
        };
    }

    public static final class DownstreamTimeout
            extends RuntimeException {
        public DownstreamTimeout(String phase, Throwable cause) {
            super("Inventory " + phase + "_TIMEOUT", cause);
        }
    }

    public static final class DownstreamBusy
            extends RuntimeException {
        public DownstreamBusy(String message) {
            super(message);
        }
    }

    public static final class DownstreamUnavailable
            extends RuntimeException {
        public DownstreamUnavailable(Throwable cause) {
            super("Inventory unavailable", cause);
        }
    }
}
```

Các điểm cần lưu ý:

- `HttpConnectTimeoutException` và `HttpTimeoutException` được xử lý riêng để quan sát loại timeout.
- `404`/`429` là **HTTP response đã nhận**, không được gán thành transport timeout.
- `401`/`403` cần chính sách xác thực/ủy quyền riêng; `503` và `Retry-After` cần chính sách điều tiết/retry phù hợp.
- `BodyHandlers.ofString(UTF_8)` không tự kiểm tra response là JSON đúng schema. Nếu API có thể trả HTML lỗi từ proxy, hãy kiểm tra `Content-Type` và parse/validate trước khi coi `200` là thành công.
- Timeout không thay thế kiểm tra token, TLS, URI đích, HTTP status, response size và log an toàn.
- Giả sử API hỗ trợ `GET` an toàn/idempotent, mới có thể xem xét retry có giới hạn theo deadline. Không sao chép nguyên quy tắc này sang `POST` tạo thanh toán.

Trong hệ thống thực tế, nên giữ thông tin HTTP status, request ID, downstream operation và nguyên nhân lỗi trong một error model nhất quán để người gọi có thể quyết định retry hoặc báo trạng thái nghiệp vụ.

## 8. Deadline tổng: tính thời gian còn lại trước từng request

Một cách quản lý deadline trong một luồng đồng bộ là dùng **đồng hồ đơn điệu** `System.nanoTime()` để đo thời gian đã trôi qua. Không dùng `System.currentTimeMillis()` làm nguồn đo độ dài thời gian vì đồng hồ hệ thống có thể được điều chỉnh.

Ví dụ mô tả cách cấp timeout cho một request mới theo thời gian còn lại:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

public final class RequestDeadlines {
    private final long deadlineNanos;

    public RequestDeadlines(Duration totalBudget) {
        if (totalBudget.isZero() || totalBudget.isNegative()
                || totalBudget.compareTo(Duration.ofMinutes(5)) > 0) {
            throw new IllegalArgumentException("Invalid budget");
        }
        this.deadlineNanos =
                System.nanoTime() + totalBudget.toNanos();
    }

    public Duration remaining() {
        long nanos = deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new IllegalStateException("Business deadline exceeded");
        }
        return Duration.ofNanos(nanos);
    }

    public HttpRequest getWithTimeout(
            URI uri, Duration perAttemptMaximum) {
        Duration allowed = remaining();
        if (allowed.compareTo(perAttemptMaximum) > 0) {
            allowed = perAttemptMaximum;
        }

        return HttpRequest.newBuilder(uri)
                .timeout(allowed)
                .header("Accept", "application/json")
                .GET()
                .build();
    }
}
```

Sử dụng:

```java
RequestDeadlines budget =
        new RequestDeadlines(Duration.ofMillis(1500));

HttpRequest first =
        budget.getWithTimeout(uri, Duration.ofMillis(800));

// Nếu sau lỗi hợp lệ được phép thử lại:
// Kiểm tra budget.remaining() sau backoff.
// Tạo request thứ hai với thời gian còn lại, không mặc định 800 ms.
```

**Hạn chế của ví dụ:** helper phân bổ giới hạn thời gian **trên từng request**. Nó chưa có bộ hủy một pipeline nghiệp vụ đang chạy, chưa giới hạn thời gian đọc stream sau khi response đã được trả, và chưa kiểm soát pool, retry hoặc chi phí CPU phát sinh ngoài các call. Để áp dụng end-to-end, toàn bộ caller phải thực sự kiểm tra deadline ở các điểm chặn, trước khi retry và trước các bước đắt tiền.

Một trường hợp retry cụ thể:

```text
Deadline toàn luồng:             1.500 ms
Lần gọi GET thứ nhất:              800 ms (hết timeout)
Backoff:                           100 ms
Thời gian đã dùng:                 900 ms
Thời gian còn lại:                 600 ms
Lần gọi GET thứ hai:               ≤ 600 ms, không lại mặc định 800 ms
```

Khi thời gian còn lại rất ngắn, lựa chọn hợp lý có thể là **không retry**. Deadline của nghiệp vụ quan trọng hơn việc tận dụng hết số lần thử được cấu hình.

### Deadline không bảo đảm hủy tác dụng phụ trên server

Dù client hủy một request đang chạy khi deadline hết, upstream có thể đã nhận và xử lý request. Với `POST` có tác dụng phụ, muốn thực hiện lại an toàn phải dựa vào **idempotency key, đối soát hoặc hợp đồng giao dịch**, không dựa vào việc timer đã hết hạn ở client.

## 9. Gọi bất đồng bộ với sendAsync: timeout và CompletionException

JDK cung cấp `HttpClient.sendAsync(...)` trả về `CompletableFuture<HttpResponse<T>>`. Request timeout vẫn được đặt trên **`HttpRequest`** trước khi gửi:

```java
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpRequest asyncRequest = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future =
        httpClient.sendAsync(
                asyncRequest,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, failure) -> {
    if (failure != null) {
        // Với CompletableFuture, exception thường được bọc
        // bởi CompletionException khi quan sát qua các API
        // như join(). Cần kiểm tra cause trước khi phân loại.
        return;
    }
    // Có response: kiểm tra status, Content-Type, body.
});
```

**Phân biệt hai nguồn timeout trong async pipeline:**

| Cơ chế | Tác dụng chính |
|---|---|
| `HttpRequest.timeout(duration)` | Giới hạn chờ response cho HTTP request theo JDK; timeout được biểu diễn qua future lỗi |
| `future.orTimeout(duration, unit)` | Đặt hạn cho **việc hoàn thành CompletableFuture**; không phải builder option của HTTP request |
| `future.completeOnTimeout(value, duration, unit)` | Cho future hoàn thành bằng giá trị thay thế khi quá hạn; dễ che lỗi nếu value giả là kết quả thành công |
| Hủy future/subscription | Yêu cầu hủy tác vụ theo khả năng triển khai | Không chứng minh server chưa nhận hoặc chưa xử lý request |

Ví dụ làm rõ lỗi qua `CompletionException`:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

future.whenComplete((response, throwable) -> {
    if (throwable == null) {
        return;
    }
    Throwable root = throwable;
    while (root instanceof CompletionException && root.getCause() != null) {
        root = root.getCause();
    }

    if (root instanceof HttpConnectTimeoutException) {
        // Connect timeout
    } else if (root instanceof HttpTimeoutException) {
        // Request timeout
    } else if (root instanceof TimeoutException) {
        // Có thể là timeout tầng future/pipeline.
    } else {
        // Transport hoặc lỗi khác.
    }
});
```

Khi gọi `join()`, một failure thường xuất hiện qua `CompletionException`; khi dùng `get()` có thể xuất hiện qua `ExecutionException`. Nên **unwrap nguyên nhân** đúng ngữ cảnh, giữ trace và không chuyển mọi failure thành timeout.

Đặt thêm `orTimeout(...)` có thể hữu ích khi cần giới hạn future, nhưng không được giả định nó tự đóng mọi kết nối hoặc hủy thao tác phía server. Nếu ứng dụng cần cancellation chủ động, hãy thiết kế vòng đời task, hủy future khi phù hợp, và kiểm thử tác động thực tế với transport. Với Java 21, hủy `CompletableFuture` do `sendAsync` trả về có thể cố gắng hủy exchange theo kiểu best effort; điều này vẫn **không bảo đảm server dừng xử lý**.

## 10. Kết hợp timeout với quản lý kết nối, retry và virtual threads

### 10.1. Tái sử dụng HttpClient và kết nối

`HttpClient` được thiết kế để có thể tái sử dụng. Giữ một instance cho cùng nhóm cấu hình giúp tận dụng kết nối, cache và tài nguyên nội bộ của client.

Trong Java 21, `HttpClient` còn cung cấp API đóng/vòng đời như `close()` và `shutdown()`. Đừng đóng client sau mỗi request nếu mục tiêu là tái sử dụng kết nối; đóng ở thời điểm kết thúc lifecycle ứng dụng hoặc khi không còn request cần xử lý, theo chính sách quản lý resource.

Tuy nhiên, tái sử dụng cũng làm nhiều request **không đi qua connect timeout** vì đã có kết nối. Điều này là hành vi dự kiến, không phải lỗi của JDK.

### 10.2. Retry làm tăng tổng thời gian

Giả sử một request có timeout 800 ms và có tối đa hai lần retry, với backoff 100 ms rồi 200 ms:

```text
Lần thử 1: 800 ms
Backoff 1: 100 ms
Lần thử 2: 800 ms
Backoff 2: 200 ms
Lần thử 3: 800 ms
Tổng tối đa minh họa: 2.700 ms
```

Tổng trên chưa tính serialize, giải mã, log, xử lý nghiệp vụ và các giai đoạn không được timeout bao phủ. Nếu deadline toàn luồng là 1.500 ms, cấu hình retry trên không phù hợp.

Cần kiểm soát:

- Retry **chỉ với loại lỗi và method cho phép**; `GET` tra cứu có thể an toàn hơn `POST` tạo thanh toán.
- Giới hạn tổng số lần thử, backoff với jitter và thời gian còn lại.
- Xử lý `Retry-After` khi gặp `429`/`503` theo hợp đồng.
- Hạn chế nhiều tầng (gateway, service, SDK) cùng retry làm số lượng request nhân lên.
- Dùng giới hạn đồng thời, bulkhead/circuit breaker để bảo vệ connection pool, thread và downstream.

### 10.3. Virtual threads không loại bỏ timeout

Java 21 hỗ trợ virtual threads. Chạy `HttpClient.send(...)` từ virtual thread có thể giúp ứng dụng đồng bộ phục vụ nhiều tác vụ đang chờ I/O hơn với chi phí thread nhỏ hơn trong những điều kiện phù hợp. Tuy nhiên:

- Một HTTP call vẫn có thể chờ quá lâu nếu thiếu timeout.
- Server vẫn có giới hạn request/connection, CPU, database và quota.
- Cần giới hạn **tổng số request đồng thời** dù thread phía client rẻ hơn.
- Virtual threads không tự tạo deadline tổng hay xử lý idempotency cho request timeout.

Không coi tăng số lượng thread là phương án chữa một upstream thường xuyên chậm hoặc một cấu hình timeout thiếu phạm vi.

## 11. Timeout và Spring RestClient/WebClient: đối chiếu đúng tầng

Dù bài này tập trung JDK HttpClient, ứng dụng tích hợp thường dùng Spring Framework 6.1 hoặc Spring Boot 3.3. Những ý niệm deadline, kết nối mới và response chậm là chung, nhưng API timeout **không tương đương từng cái một**.

| Nền tảng | Connect timeout | Request/response timeout | Lưu ý |
|---|---|---|---|
| **JDK 21 HttpClient** | `HttpClient.Builder.connectTimeout` | `HttpRequest.Builder.timeout` | Thực thi theo JDK; request timeout đặt trên từng request |
| **Spring Framework 6.1 RestClient** | Do `ClientHttpRequestFactory` hoặc HTTP transport bên dưới | Do request factory/transport và cơ chế liên quan | `RestClient` là facade đồng bộ, không có một định nghĩa timeout thống nhất cho mọi factory |
| **Spring Framework 6.1 WebClient** | Do `ClientHttpConnector`/transport như Reactor Netty | Reactor Netty response timeout, codec, Reactor pipeline timeout tùy cấu hình | `Mono.timeout` giới hạn pipeline theo nơi đặt; không đồng nghĩa chỉ riêng TCP connect |

Ví dụ chọn JDK transport cho `RestClient`:

```java
import java.time.Duration;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdk = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(750))
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdk);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient api = RestClient.builder()
        .requestFactory(factory)
        .baseUrl("https://inventory.example.com")
        .build();
```

Ở đây `setReadTimeout(...)` là phương thức **của request factory Spring**, với cách ánh xạ tùy transport; không nên tự đồng nhất nó với toàn bộ semantics của `HttpRequest.Builder.timeout()`. Nếu Spring Boot cung cấp `RestClient.Builder`, ưu tiên inject builder do Boot cấu hình và áp dụng factory theo chính sách hệ thống.

Với `WebClient` sử dụng Reactor Netty, connect timeout có thể được cấu hình qua Netty channel option, response timeout qua HTTP client và deadline pipeline qua Reactor `timeout(...)`. Đọc đúng tài liệu phiên bản/transport thực tế trước khi gắn một tên cấu hình vào tất cả.

## 12. Kiểm thử phạm vi timeout bằng các tình huống mạng cụ thể

Một test “server trả JSON ngay” không chứng minh timeout hoạt động. Cần HTTP test server hoặc công cụ điều khiển mạng cho phép tạo delay, reset, lỗi TLS và trường hợp kết nối reuse.

| Kịch bản | Thiết lập | Điều cần kiểm chứng |
|---|---|---|
| Mở kết nối mới thành công | Mock server nhận connection ngay | Không phát sinh connect timeout vô lý |
| Không thiết lập được kết nối kịp | Môi trường network fault injection thực sự gây connect stall | Phân loại `HttpConnectTimeoutException` nếu timeout đúng giai đoạn |
| TCP refused | Cổng không có listener | Thường là lỗi kết nối nhanh; **không nhất thiết** `HttpConnectTimeoutException` |
| DNS không phân giải được | Hostname thử nghiệm lỗi trong môi trường kiểm soát | Phân loại network/DNS; không mặc định đó là connect timeout |
| TLS certificate không hợp lệ | HTTPS test server dùng chứng chỉ không được tin cậy | Không disable TLS verification; giữ lỗi TLS riêng |
| Kết nối được nhưng server chưa trả response | Server nhận request và trì hoãn status/headers vượt request timeout | `HttpTimeoutException` tương ứng, không nhầm với connect timeout |
| Dùng kết nối keep-alive đã có | Nhiều request qua cùng client/transport, lần sau trì hoãn response | Connect timeout không cứu response chậm; request timeout có tác dụng |
| Server gửi response body từ từ | Server gửi headers rồi body theo nhiều chunk chậm | Kiểm tra hành vi với body handler cụ thể, không suy diễn từ chỉ một phép đo |
| `BodyHandlers.ofInputStream()` | Response được trả trước khi toàn bộ stream được ứng dụng đọc | Giới hạn riêng thời gian/số byte đọc stream và đóng tài nguyên |
| Gateway trả `504` | Mock trả status `504` trong hạn request | Phân loại **HTTP error**, không phải local timeout |
| Timeout sau `POST` đã xử lý | Server ghi giao dịch rồi giữ response lâu | Không retry tạo giao dịch trùng, dùng idempotency/đối soát |
| Nhiều request đồng thời | Downstream trả chậm, client có giới hạn tài nguyên | Deadline, connection reuse và lượng request đồng thời không làm nghẽn toàn hệ thống |
| Retry hai lần | Lần đầu timeout, lần sau trả nhanh | Tổng thời gian nằm trong business deadline; ghi nhận attempt count |
| Response sai JSON | `200` với body lỗi cú pháp | Phân loại decode/contract, không gán thành timeout |

**Không dùng một IP “đen” bất kỳ để khẳng định đã test connect timeout.** Tùy routing, firewall và hệ điều hành, yêu cầu có thể trả lỗi “network unreachable” ngay hoặc bị chờ theo cơ chế riêng; một test không kiểm soát mạng sẽ không ổn định. Nên dùng proxy điều khiển kết nối, môi trường fault injection hoặc integration test có khả năng tạo connect stall xác định.

### Phân biệt hai test dễ nhầm

**Test request timeout:** Mở một HTTP test server chấp nhận TCP connection, đọc request rồi cố ý **không trả headers** trong thời gian lớn hơn timeout trên request. Đây là cách tương đối trực tiếp để kiểm tra `HttpRequest.timeout(...)`.

**Test connect timeout:** Cần mô phỏng **giai đoạn lập kết nối mới không hoàn tất**; đơn thuần viết handler `Thread.sleep(...)` trong mock HTTP server không kiểm tra connect timeout vì kết nối TCP đã được chấp nhận. Phải xác nhận test thật sự đang chặn kết nối mới, không chỉ kéo dài xử lý của handler.

### Mẫu test hành vi timeout bằng HTTP server giả lập

Giả sử một mock server có endpoint `/slow` nhận request nhưng giữ phản hồi lâu hơn 200 ms. Phần client trong test có thể là:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpRequestTimeoutTest {
    // mockBaseUri được cấu hình để trỏ tới HTTP test server có kiểm soát.
    private final URI mockBaseUri =
            URI.create("http://127.0.0.1:18080");

    @Test
    void slowServerResponseTriggersRequestTimeout() {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        mockBaseUri.resolve("/slow"))
                .timeout(Duration.ofMillis(200))
                .GET()
                .build();

        assertThrows(HttpTimeoutException.class, () ->
                client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString()));
    }
}
```

Đoạn mã là **khung kiểm thử minh họa**, chỉ chạy đúng khi một mock HTTP server đã được khởi động và định nghĩa `/slow` trì hoãn phản hồi đủ lâu. Không tự chạy test này khi chưa có server: sẽ nhận connection refused, là lỗi khác với điều đang kiểm tra. Với CI, cần tạo server theo lifecycle test và thiết lập delay đủ tách biệt với ngưỡng timeout để tránh flaky test.

## 13. Khả năng quan sát và cảnh báo khi timeout

Để hiểu một request đang chậm ở đâu, metric cần tách:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `downstream.service` | `inventory` | Dịch vụ phụ thuộc nào |
| `operation` | `get-stock` | Endpoint/ý định gọi |
| `timeout.kind` | `connect`, `request`, `business-deadline` | Giai đoạn/chính sách nào hết hạn |
| `timeout.config_ms` | `750`, `2000` | Giá trị cấu hình tương ứng |
| `http.status_code` | `503` hoặc không có | **Chỉ** ghi status khi thực sự có HTTP response |
| `elapsed_ms` | Thời gian đo bằng đồng hồ đơn điệu | So sánh p95/p99 và deadline |
| `attempts` | `1`, `2` | Retry có làm tăng tải không |
| `connection.reused` | Khi transport có telemetry tin cậy | Giải thích vì sao connect timeout không được kích hoạt |

Đừng tự gắn `http.status_code=504` cho `HttpTimeoutException`. Điều đó làm sai thống kê lỗi của downstream và có thể gây chẩn đoán nhầm rằng gateway đã phản hồi.

Log nên ghi endpoint **theo template** như `/v1/stock?sku={sku}` thay vì toàn URL chứa thông tin khách hàng. Không ghi token, cookie hoặc payload nhạy cảm. Nếu có OpenTelemetry/Micrometer, dùng metric và trace do cơ chế tích hợp cung cấp, nhưng cần xác minh thông tin phân loại timeout có được thu thập đúng từ error mapper.

Một kiểu quan sát hữu ích là so sánh tỷ lệ **connect timeout** với **request timeout**:

- Connect timeout tăng: có thể là route/firewall/network, đích từ chối kết nối mới hoặc kết nối không thành; cần kiểm tra network và cấu hình transport.
- Request timeout tăng trong khi connect timeout thấp: có thể do reuse connection nhưng upstream xử lý chậm, quá tải, chờ downstream khác hoặc response body không đến kịp.
- Cả hai thấp nhưng deadline nghiệp vụ thường bị vượt: có thể các thao tác nội bộ, backoff, số lượt gọi, CPU serialize/parse hoặc stream processing mới là nút thắt.

Các tín hiệu này là **giả thuyết điều tra**, không phải chẩn đoán chắc chắn nếu thiếu trace và chỉ số của hạ tầng.

## 14. Tình huống thực hành: Inventory API và Payment API

Một dịch vụ đặt hàng trên Java 21 có hai phụ thuộc:

- `GET /stock?sku=...`: truy vấn số lượng tồn kho, chỉ đọc theo hợp đồng.
- `POST /payments`: tạo giao dịch thanh toán, có tác dụng phụ và hỗ trợ idempotency key.

Ngân sách trả lời cho người dùng là **1.500 ms**. Hệ thống cần chọn timeout theo ngữ nghĩa:

### Tác vụ truy vấn tồn kho

Một cấu hình khởi đầu có thể là:

```text
HttpClient.connectTimeout = 300 ms khi phải mở kết nối mới
HttpRequest.timeout       = 500 ms cho một lần GET
Retry                      = tối đa 1 lần với lỗi tạm thời
Backoff                    = 80 ms có jitter
Deadline                   = kiểm tra thời gian còn lại trước lần thử mới
```

Đây chỉ là **giá trị minh họa**, không phải giá trị tối ưu cho mọi mạng. Cần đo độ trễ p95/p99, tỉ lệ connect reuse, tỷ lệ timeout và khả năng chịu tải của downstream rồi điều chỉnh. Nếu GET lần đầu tiêu tốn 500 ms, retry chỉ hợp lệ khi các bước còn lại của nghiệp vụ vẫn có đủ thời gian.

### Tác vụ tạo thanh toán

Một request có thể đặt timeout 600 ms cho một lần gọi, nhưng khi xảy ra timeout:

1. Ghi nhận idempotency key cùng mã đơn hàng.
2. Đánh dấu trạng thái thanh toán **chưa xác định**, không tự chuyển sang `FAILED`.
3. Tra cứu theo transaction/idempotency key hoặc chờ callback theo hợp đồng.
4. Chỉ retry nếu đối tác bảo đảm xử lý an toàn cho cùng ý định giao dịch và còn deadline.
5. Ghi nhận trace/request ID mà không để lộ thông tin nhạy cảm.

Đừng cho rằng timeout ngắn sẽ làm `POST` “an toàn”: timeout chỉ dừng việc phía client chờ kết quả, không đảo ngược tác dụng phụ đã xảy ra.

### Khi nào nên thay thiết kế, không chỉ thay con số?

Nếu Inventory API liên tục chậm hơn budget, tăng request timeout có thể làm vi phạm SLA của ứng dụng. Cần xem xét cache được phép, đường fallback đúng nghiệp vụ, giới hạn đồng thời, bulkhead, mô hình bất đồng bộ hoặc cải thiện dịch vụ đích. Nếu Payment API thường xuyên trả kết quả không rõ, phải đầu tư vào idempotency/đối soát và thiết kế trạng thái giao dịch, thay vì chỉ retry nhiều hơn.

## 15. Câu hỏi tự kiểm tra

1. `HttpClient.Builder.connectTimeout(...)` khác `HttpRequest.Builder.timeout(...)` về nơi đặt và phạm vi tác dụng như thế nào?
2. Vì sao request dùng kết nối keep-alive có thể không kích hoạt connect timeout?
3. Nếu server chấp nhận TCP ngay nhưng giữ response 10 giây, timeout nào liên quan trực tiếp?
4. Nếu không đặt `HttpRequest.timeout(...)`, ứng dụng có tự bảo đảm deadline nghiệp vụ không?
5. Vì sao `Duration.ZERO` không phải cách đặt “không giới hạn” hợp lệ cho hai builder?
6. Quan hệ kế thừa giữa `HttpConnectTimeoutException` và `HttpTimeoutException` ảnh hưởng thế nào đến thứ tự `catch`?
7. Vì sao HTTP status `504` khác hoàn toàn với `HttpTimeoutException` của client?
8. Với `BodyHandlers.ofInputStream()`, thao tác nào vẫn có thể diễn ra sau khi đã nhận đối tượng `HttpResponse`?
9. Nếu một call có request timeout 800 ms và ba lần thử, tại sao deadline 1.500 ms dễ bị vượt?
10. Khi dùng `sendAsync`, `orTimeout(...)` có bảo đảm server dừng xử lý request không?
11. Vì sao không thể test connect timeout đáng tin cậy chỉ bằng handler ngủ trong HTTP mock server?
12. Nên ghi gì vào metric `http.status_code` khi kết nối hỏng trước khi có response?
13. Khi timeout của `POST /payments` xảy ra, vì sao phải đối soát thay vì gán giao dịch thất bại?
14. Trong `RestClient` và `WebClient`, timeout được cấu hình ở facade hay transport/request factory nào?
15. Virtual threads trên Java 21 có loại bỏ nhu cầu timeout, giới hạn đồng thời và quản lý kết nối không?

**Ghi nhớ:** `connectTimeout` của JDK `HttpClient` là giới hạn cho việc **thiết lập kết nối mới**; `HttpRequest.timeout` giới hạn chờ **response của một request** theo API JDK. Cả hai không thay thế **deadline của toàn bộ nghiệp vụ**, không bảo đảm thời gian xử lý stream sau khi response được bàn giao và không chứng minh máy chủ chưa thực hiện tác dụng phụ khi client timeout. Một HTTP client tin cậy cần đặt timeout đúng phạm vi, phân loại exception chính xác, kiểm soát retry/idempotency, tái sử dụng kết nối và kiểm thử các tình huống mạng phù hợp.
