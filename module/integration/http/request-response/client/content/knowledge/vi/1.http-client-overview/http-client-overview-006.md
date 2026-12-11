# Lựa chọn đồng bộ, bất đồng bộ và thông điệp theo nhu cầu xử lý

Trong tích hợp dịch vụ, cùng một yêu cầu nghiệp vụ có thể được thực hiện bằng lời gọi HTTP **đồng bộ**, lời gọi HTTP **bất đồng bộ** hoặc **trao đổi thông điệp** qua broker. Quyết định phù hợp phụ thuộc vào thời điểm bên gọi cần kết quả, độ dài công việc, khả năng chịu lỗi và mức độ liên kết giữa các dịch vụ. Chọn sai mô hình dễ gây chờ lâu, cạn luồng xử lý, mất công việc nền hoặc tạo dữ liệu không nhất quán.

Bài này tập trung vào cách lựa chọn mô hình giao tiếp cho **HTTP client trong ứng dụng tích hợp Java**, từ `HttpClient` của JDK và `RestClient`/`WebClient` của Spring đến các quy trình cần hàng đợi hoặc sự kiện. Các ví dụ sử dụng tên miền `.example` để minh họa, không phải dịch vụ có thể gọi thực tế.

## 1. Phân biệt ba mô hình

| Mô hình | Bên gọi nhận được gì? | Cơ chế thường gặp | Phù hợp nhất khi |
| --- | --- | --- | --- |
| **HTTP đồng bộ** | Kết quả hoặc lỗi của tác vụ trong cùng lời gọi; luồng gọi chờ phản hồi | JDK `HttpClient.send(...)`, Spring `RestClient` | Phải quyết định ngay để tiếp tục: kiểm tra tồn kho, xác thực, tính phí |
| **HTTP bất đồng bộ ở client** | Vẫn là phản hồi HTTP cho **chính request đó**, nhưng mã gọi nhận `Future`/`Mono` và có thể làm việc khác trong khi chờ | JDK `sendAsync(...)`, Spring `WebClient` | Nhiều I/O đồng thời, cần tiết kiệm luồng hoặc kết hợp các dịch vụ độc lập |
| **Trao đổi thông điệp** | Bên gửi thường chỉ nhận xác nhận đã tiếp nhận thông điệp; kết quả nghiệp vụ đến sau qua trạng thái, sự kiện hoặc kênh khác | RabbitMQ, Kafka, hàng đợi tác vụ | Xử lý lâu, chịu được trễ, cần tách vòng đời giữa bên gửi và bên xử lý |

Ba khái niệm thường bị nhầm:

1. **Không chặn luồng không đồng nghĩa không cần phản hồi.** `sendAsync` và `WebClient` vẫn thực hiện request–response qua HTTP. Máy chủ chưa trả lời thì lời gọi đó vẫn chưa hoàn tất.
2. **HTTP `202 Accepted` không đồng nghĩa client không chặn luồng.** Máy chủ có thể nhận việc, trả `202` ngay và xử lý ở nền; client vẫn có thể gửi request bằng `send(...)` đồng bộ.
3. **Gửi thông điệp không đồng nghĩa xử lý đã thành công.** Broker xác nhận nhận/persist thông điệp (tùy cấu hình) khác với worker thực hiện xong nghiệp vụ.

```mermaid
flowchart TD
    A[Ứng dụng cần tích hợp] --> B{Cần kết quả nghiệp vụ ngay?}
    B -->|Có| C{Phải xử lý nhiều I/O đồng thời?}
    C -->|Không| D[HTTP đồng bộ]
    C -->|Có| E[HTTP bất đồng bộ ở client]
    B -->|Không| F{Cần tách vòng đời và giữ việc khi có lỗi?}
    F -->|Có| G[Thông điệp bền vững + worker]
    F -->|Không| H[HTTP 202 + theo dõi công việc]
    H --> I[Phải có cơ chế lưu việc và phục hồi]
```

Nhánh `202` có thể dùng hàng đợi phía sau, vì **HTTP là giao diện tiếp nhận** còn **broker là cơ chế chuyển giao việc**. Hai lựa chọn có thể cùng xuất hiện trong một thiết kế.

## 2. HTTP đồng bộ: khi kết quả nằm trên đường đi chính

Trong HTTP đồng bộ, dịch vụ A gửi request đến dịch vụ B và chờ kết quả trước khi quyết định bước tiếp theo. Mô hình đơn giản để lập trình, theo dõi lỗi và duy trì một trình tự nghiệp vụ rõ ràng.

Ví dụ: trước khi xác nhận đơn hàng, hệ thống cần biết còn hàng hay không. Nếu B trả `409 Conflict` hoặc hết hàng, A cần báo lại ngay, không thể cứ trả thành công rồi hy vọng xử lý sau.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Dịch vụ đặt hàng
    participant B as Dịch vụ tồn kho
    U->>A: POST /orders
    A->>B: GET /stock/ABC-123
    B-->>A: 200 + số lượng còn
    A-->>U: Kết quả đặt hàng
```

### Ví dụ JDK `HttpClient.send`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.io.IOException;
import java.time.Duration;

class StockGateway {
    // Tạo và tái sử dụng client để tận dụng kết nối.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

    String getStock() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://inventory.example/stock/ABC-123"))
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException("Stock API returned " + response.statusCode());
        }
        return response.body();
    }
}
```

`connectTimeout` giới hạn bước thiết lập kết nối; `HttpRequest.timeout` giới hạn thời gian chờ phản hồi của request theo cơ chế JDK. Ứng dụng thực tế còn phải quyết định xử lý `401`, `404`, `409`, `429` hay `5xx` khác nhau, và truyền đúng thời hạn còn lại từ request đầu vào. Khi bắt `InterruptedException`, tầng xử lý cao hơn cần bảo toàn tín hiệu ngắt nếu không ném tiếp ngoại lệ.

Trong Spring, **`RestClient`** cung cấp API fluent cho cùng kiểu gọi đồng bộ:

```java
record StockResponse(String sku, int available) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example")
        .build();

StockResponse stock = restClient.get()
        .uri("/stock/{sku}", "ABC-123")
        .retrieve()
        .body(StockResponse.class);
```

Ví dụ được rút gọn để tập trung vào cách gọi. Trong sản phẩm thật, cấu hình thời gian chờ, pooling, xác thực, ánh xạ lỗi và logging tập trung ở một client dùng chung; không tạo `RestClient` mới cho từng request.

**Giới hạn chính:** luồng đang gọi phải chờ I/O. Nếu mỗi request mất trung bình `250 ms` và hệ thống nhận `200 request/giây`, theo gần đúng định luật Little sẽ có khoảng `200 × 0,25 = 50` request đang chờ trong cùng thời điểm, trước khi tính đột biến và các bước khác. Nếu nhiều dependency lần lượt chờ nhau, tổng độ trễ có thể vượt ngân sách phản hồi. Đồng bộ vẫn là lựa chọn hợp lý khi số lượng lời gọi và thời gian chờ có thể kiểm soát.

## 3. HTTP bất đồng bộ: chờ I/O mà không giữ luồng gọi

Client bất đồng bộ khởi tạo HTTP request rồi biểu diễn kết quả tương lai bằng `CompletableFuture` hoặc `Mono`. Lập trình viên có thể ghép kết quả, xử lý lỗi và thực hiện nhiều I/O độc lập đồng thời. Một request chậm **không chạy nhanh hơn** chỉ vì dùng API bất đồng bộ; lợi ích chính đến từ quản lý luồng và khả năng phối hợp I/O.

### Ví dụ JDK `sendAsync`

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/stock/ABC-123"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

CompletableFuture<String> stockFuture = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Stock API returned " + response.statusCode());
            }
            return response.body();
        });

// Phối hợp bằng thenCompose/thenCombine/handle khi có thêm công việc.
// join() hoặc get() sẽ chặn luồng đang gọi tại thời điểm đó.
```

Các import bổ sung: `java.util.concurrent.CompletableFuture` cùng các lớp `java.net.http`, `java.net` và `java.time` như ví dụ trước. Nếu một bước thực sự phụ thuộc kết quả bước trước, dùng `thenCompose`; nếu hai request độc lập, dùng `thenCombine` hoặc `allOf` để chạy đồng thời. Không dùng `thenApply` để chạy tác vụ CPU nặng trên luồng phục vụ I/O; cân nhắc executor riêng cho bước đó.

### Ví dụ Spring `WebClient`

```java
record StockResponse(String sku, int available) {}

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .build();

Mono<StockResponse> stockMono = webClient.get()
        .uri("/stock/{sku}", "ABC-123")
        .retrieve()
        .bodyToMono(StockResponse.class)
        .timeout(Duration.ofSeconds(2));

// Trả Mono cho tầng WebFlux hoặc ghép tiếp bằng map/flatMap/zip.
```

`WebClient` kết hợp với Reactor giúp xây dựng đường xử lý non-blocking khi các tầng xung quanh cũng hoạt động bất đồng bộ. `Mono.timeout` đặt giới hạn chờ của luồng reactive; trong thực tế vẫn phải cấu hình timeout kết nối/đọc/ghi ở HTTP connector để kiểm soát tài nguyên mạng. Với Spring MVC đồng bộ, `RestClient` có thể đơn giản hơn nếu không có nhu cầu phối hợp bất đồng bộ.

Tránh hai sai lầm:

- Gọi `.block()` trên luồng event-loop của WebFlux: biến thao tác thành chờ chặn và có thể làm nghẽn năng lực phục vụ của hệ thống.
- Gọi `.subscribe()` trong controller chỉ để “bắn đi rồi quên”: request chính có thể kết thúc trước khi tác vụ hoàn tất; lỗi có thể bị bỏ sót và công việc mất khi tiến trình dừng. Nếu nghiệp vụ cần được hoàn tất chắc chắn sau khi request trả về, hãy lưu trạng thái công việc và dùng cơ chế giao việc bền vững.

**Khi ưu tiên HTTP bất đồng bộ?** Ví dụ một API hiển thị trang tổng quan phải đồng thời lấy hồ sơ, hạn mức và danh sách đề xuất từ ba dịch vụ độc lập. Chờ cả ba theo thứ tự sẽ cộng độ trễ; ghép các `Future`/`Mono` giúp thời gian gần với lời gọi chậm nhất (cộng overhead), miễn là dịch vụ phía sau còn khả năng xử lý. Vẫn cần giới hạn số request đồng thời, connection pool và tải từ fan-out.

## 4. Thông điệp: khi công việc vượt quá vòng đời HTTP request

Một tác vụ xuất báo cáo hàng triệu dòng hoặc gửi hàng loạt thông báo có thể mất hàng chục giây đến nhiều phút. Giữ kết nối HTTP chờ đến khi xong thường làm tăng timeout, chiếm tài nguyên và khiến client không biết có nên gửi lại khi đứt kết nối.

Mô hình phổ biến là **tiếp nhận yêu cầu bằng HTTP, lưu công việc, rồi xử lý bằng worker**:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as CSDL / Outbox
    participant M as Broker
    participant W as Worker
    C->>A: POST /reports
    A->>D: Lưu job = QUEUED và thông điệp outbox
    A-->>C: 202 Accepted + jobId + Location
    D-->>M: Bộ chuyển tiếp phát thông điệp
    M->>W: Giao job
    W->>D: Cập nhật RUNNING / SUCCEEDED / FAILED
    C->>A: GET /jobs/{jobId}
    A-->>C: 200 + trạng thái hiện tại
```

Ví dụ phản hồi tiếp nhận:

```http
HTTP/1.1 202 Accepted
Location: /jobs/report-42
Content-Type: application/json

{"jobId":"report-42","status":"QUEUED"}
```

`202 Accepted` nghĩa là **đã nhận để xử lý**, không bảo đảm sẽ thành công. API nên cung cấp địa chỉ kiểm tra trạng thái và định nghĩa rõ các trạng thái (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), kết quả cuối cùng, thời hạn lưu kết quả và quy tắc gửi lại. Có thể dùng webhook hoặc sự kiện để báo hoàn tất nếu client hỗ trợ, nhưng cần xác thực và retry cho callback.

Broker giải quyết khác biệt về tốc độ giữa bên phát và bên tiêu thụ, cho phép worker xử lý lại theo cấu hình. Tuy nhiên, tính bền vững phụ thuộc vào việc cấu hình lưu thông điệp, xác nhận của producer, consumer acknowledgement và chính sách lưu giữ. Không thể mặc định rằng publish thành công đồng nghĩa tác vụ đã hoàn tất.

### Giao nhận và nhất quán

- **At-most-once:** có thể mất thông điệp, không có bản giao lại; phù hợp với tín hiệu ít quan trọng nếu chấp nhận mất.
- **At-least-once:** thông điệp có thể được giao lại; worker **phải idempotent**, chẳng hạn ghi kết quả theo `jobId` với khóa duy nhất và bỏ qua tác vụ đã hoàn tất.
- **Exactly-once:** thường chỉ có ý nghĩa trong một phạm vi công nghệ/giao dịch cụ thể; không mặc định bảo đảm tác động bên ngoài (gửi email, gọi API thanh toán) xảy ra đúng một lần.

Nếu API vừa ghi đơn hàng trong CSDL vừa publish message, việc ghi thành công nhưng publish thất bại sẽ làm mất sự kiện. **Transactional outbox** giải quyết bằng cách ghi dữ liệu nghiệp vụ và bản ghi outbox trong *cùng giao dịch CSDL*, sau đó bộ chuyển tiếp xuất bản thông điệp; hệ thống vẫn phải xử lý khả năng publish trùng khi retry. Với luồng nhiều bước qua các dịch vụ, cần định nghĩa cơ chế bù trừ hoặc saga khi một bước thất bại, thay vì giả định có giao dịch ACID xuyên toàn hệ thống.

## 5. Chọn dựa trên nhu cầu thực tế

| Tiêu chí | HTTP đồng bộ | HTTP bất đồng bộ ở client | Thông điệp / job nền |
| --- | --- | --- | --- |
| Cần kết quả ngay để trả cho người dùng | Rất phù hợp | Phù hợp nếu vẫn trả trong deadline | Không phù hợp nếu kết quả nghiệp vụ chưa sẵn sàng |
| Nhiều lời gọi I/O độc lập | Có thể dùng, nhưng tốn luồng chờ | Phù hợp để phối hợp đồng thời | Chỉ cần nếu muốn tách quy trình theo thời gian |
| Công việc kéo dài hơn timeout HTTP | Không phù hợp | Không giải quyết được vòng đời dài | Phù hợp |
| Bên nhận tạm ngừng hoạt động | Thường lỗi trực tiếp | Future/Mono vẫn lỗi hoặc timeout | Có thể lưu chờ và giao lại nếu broker cấu hình bền vững |
| Dễ theo dõi chuỗi xử lý | Đơn giản nhất | Cần gắn ngữ cảnh qua chuỗi async | Cần correlation ID, trạng thái job, tracing liên tiến trình |
| Độ phức tạp vận hành | Thấp | Vừa (executor, pool, backpressure) | Cao hơn (broker, DLQ, worker, outbox, replay) |

Hãy đặt lần lượt các câu hỏi:

1. **Kết quả có bắt buộc xuất hiện trong phản hồi HTTP hiện tại không?** Nếu có, chọn lời gọi HTTP và đặt deadline rõ ràng.
2. **Có nhiều I/O độc lập hoặc tải đồng thời cao không?** Nếu có, cân nhắc `sendAsync`/`WebClient`; tránh tăng số kết nối vô hạn.
3. **Việc có thể hoàn thành sau khi người dùng nhận phản hồi không?** Nếu có, cân nhắc trả `202` và xử lý nền với trạng thái lâu bền.
4. **Có cần chống mất việc khi API hoặc worker bị restart không?** Nếu có, dùng hàng đợi/nhật ký bền vững và quy tắc retry, idempotency.
5. **Bên nhận cần xử lý một lệnh hay nhiều bên cùng phản ứng trước một sự kiện?** Lệnh (command) nên có một chủ sở hữu xử lý rõ ràng; sự kiện (event) có thể phát cho nhiều subscriber. Cần thiết kế quyền sở hữu và chính sách giao nhận đúng với broker.

### Một quy trình có thể sử dụng cả ba cách

Với nghiệp vụ đặt hàng:

1. **Kiểm tra tồn kho và tính phí:** phải có kết quả để chấp nhận hoặc từ chối đơn → HTTP request–response. Nếu các phép kiểm tra độc lập, có thể gọi bất đồng bộ và ghép kết quả.
2. **Ghi nhận đơn:** thực hiện giao dịch dữ liệu tại dịch vụ sở hữu đơn; chỉ trả thành công khi dữ liệu quan trọng đã được lưu hợp lệ.
3. **Gửi email xác nhận và cập nhật phân tích:** không cần giữ người mua chờ → phát sự kiện `OrderPlaced` qua outbox/broker và để worker tiêu thụ.
4. **Xuất hóa đơn phức tạp hoặc báo cáo dài:** nhận yêu cầu với job ID, trả `202` và cho phép xem tiến độ; thông báo khi hoàn thành.

Điểm cốt lõi là phân chia **bước quyết định tức thời** và **hệ quả có thể thực hiện sau**, chứ không nhất thiết chọn một mô hình duy nhất cho toàn hệ thống.

## 6. Timeout, retry và kiểm soát tải áp dụng cho từng mô hình

### Deadline thay vì chờ không giới hạn

Mọi cuộc gọi mạng đều cần giới hạn chờ. Phân biệt **connect timeout** (thiết lập kết nối), **request/response timeout** (thời gian chờ phản hồi) và **deadline tổng** (thời gian còn lại mà nghiệp vụ cho phép). Ví dụ API phải trả trong `800 ms` thì không thể cho mỗi lời gọi con timeout `800 ms` rồi retry nhiều lần. Phải dành thời gian cho các bước khác và trừ dần ngân sách qua từng tầng.

Với hệ thống gọi đồng bộ, thiết lập timeout ngắn hơn deadline đầu vào; với HTTP bất đồng bộ, giới hạn cả tổng thời gian chờ và số request đang thực thi. Với messaging, đặt thêm timeout xử lý mỗi job, số lần giao lại tối đa và thời hạn hết hiệu lực của job.

### Retry có điều kiện

| Tình huống | Hướng xử lý |
| --- | --- |
| `400`, `401`, `403`, lỗi dữ liệu đầu vào | Thường sửa yêu cầu hoặc quyền truy cập; không retry mù quáng |
| `429`, `503`, lỗi mạng tạm thời | Cân nhắc retry có giới hạn, exponential backoff + jitter; tôn trọng `Retry-After` khi có |
| Timeout sau khi gửi `POST` tạo tài nguyên hoặc thanh toán | **Trạng thái thực thi chưa chắc chắn**; truy vấn theo ID hoặc dùng idempotency key trước khi retry |
| Worker gặp lỗi có thể phục hồi | Retry giới hạn; sau ngưỡng đưa vào DLQ/chế độ kiểm tra thủ công |
| Lỗi dữ liệu vĩnh viễn trong thông điệp | Ghi lý do, cách ly thông điệp lỗi; tránh lặp vô hạn chặn cả hàng đợi |

Chỉ tự động retry thao tác an toàn để lặp lại theo giao ước của API. Một `POST` có `Idempotency-Key` được máy chủ hỗ trợ và lưu vết kết quả có thể retry an toàn hơn, nhưng header tự nó không tạo ra idempotency. Với consumer, dùng khóa nghiệp vụ hoặc message ID để phát hiện thông điệp lặp và kiểm soát side effect.

### Không để bất đồng bộ trở thành quá tải âm thầm

`Future`/`Mono` giúp giảm số luồng bị chặn, nhưng không làm tăng vô hạn số request mà dependency chịu nổi. Giới hạn concurrency, kích thước connection pool, hàng đợi chờ, tốc độ tiêu thụ và timeout. Với broker, theo dõi **queue depth/consumer lag**, kiểm soát số worker và quyết định khi nào từ chối hoặc trì hoãn nhận việc mới. Định nghĩa rõ chính sách **backpressure** để tải cao không biến thành hết bộ nhớ hoặc backlog không có hạn.

## 7. Quan sát, bảo mật và xử lý lỗi

Đối với cả ba cách, cần có thông tin đủ để trả lời: request đến từ đâu, gọi dependency nào, mất bao lâu, bước nào thất bại, công việc còn đang chờ hay đã xong?

- **Trace/correlation:** chuyển `traceparent` (W3C Trace Context) qua HTTP khi hệ thống hỗ trợ; gắn correlation ID hoặc trace context vào metadata thông điệp. Phân biệt request ID từng lần thử với ID nghiệp vụ/job ổn định qua retry.
- **Metrics:** tỷ lệ thành công, lỗi theo mã HTTP, timeout, p50/p95/p99 latency, số connection đang dùng, số request chờ; với broker thêm tuổi thông điệp, queue lag, số retry, DLQ và thời gian hoàn thành job.
- **Log:** ghi endpoint/method, trạng thái, thời gian và mã lỗi có cấu trúc; tránh log access token, mật khẩu, cookie, thông tin cá nhân hoặc toàn bộ payload nhạy cảm.
- **Xác thực và phân quyền:** HTTP client phải gửi credentials đúng phạm vi và không tự phát tán header bí mật khi redirect; message broker cần ACL riêng cho producer/consumer, đồng thời worker phải kiểm tra quyền nghiệp vụ nếu dữ liệu yêu cầu.
- **Lỗi nhất quán:** phân biệt lỗi nghiệp vụ, lỗi dependency tạm thời, timeout và lỗi không xác định kết quả; đừng trả `200 OK` cho một tác vụ vẫn chưa xử lý xong nếu giao ước hứa trả kết quả cuối.

## 8. Kiểm thử theo hành vi mạng bất thường

Một HTTP client chạy được ở môi trường bình thường chưa đủ để gọi là tin cậy. Nên kiểm thử các tình huống điển hình sau:

| Kiểm thử | Điều cần xác nhận |
| --- | --- |
| Dependency trả chậm hơn deadline | HTTP đồng bộ trả lỗi kịp thời; `Future`/`Mono` timeout và giải phóng tài nguyên theo cấu hình |
| Trả `401`, `404`, `409`, `429`, `503` | Ánh xạ lỗi chính xác; retry chỉ ở trường hợp được phép; tôn trọng `Retry-After` |
| Mất kết nối sau khi gửi `POST` | Không tạo tác dụng phụ trùng khi request được phát lại với idempotency key đã được hỗ trợ |
| Gọi 100 dependency đồng thời | Không vượt giới hạn pool/concurrency; p95 và số request chờ có thể quan sát |
| Worker chết sau khi xử lý nhưng trước khi ACK | Thông điệp được giao lại mà kết quả nghiệp vụ không nhân đôi |
| Broker tạm ngừng hoặc backlog tăng | Công việc đã nhận vẫn có đường phục hồi; có cảnh báo, giới hạn nhận việc và DLQ |
| Thứ tự thông điệp đảo hoặc bị giao lặp | Consumer không phụ thuộc vào thứ tự không được cam kết; có kiểm tra phiên bản/trạng thái nếu cần |

Có thể dùng **WireMock** hoặc **MockWebServer** để mô phỏng lỗi/độ trễ HTTP; `StepVerifier` để xác minh `Mono`; và **Testcontainers** với broker thực cho kiểm thử tích hợp hàng đợi. Đồng hồ, thời gian chờ và lịch retry nên kiểm soát được trong test để tránh flaky test.

### Bài tập áp dụng

Một hệ thống nhận yêu cầu tạo báo cáo giao dịch trong `2–5 phút`, đồng thời phải kiểm tra quyền truy cập trong `300 ms` và gửi email sau khi báo cáo xong. Hãy thiết kế:

1. **Kiểm tra quyền:** lời gọi HTTP đồng bộ hoặc bất đồng bộ nhưng vẫn chờ kết quả trước khi nhận job; nếu timeout, không được tự cho phép.
2. **Tạo báo cáo:** `POST /reports` ghi job cùng outbox trong giao dịch, trả `202` và `Location: /jobs/{id}`; worker lấy việc từ broker và cập nhật trạng thái.
3. **Gửi email:** phát sự kiện khi job thành công; worker email idempotent và retry có giới hạn.
4. **Chấp nhận thất bại:** nếu worker khởi động lại giữa chừng, job có thể chạy lại an toàn; nếu email lỗi, báo cáo đã thành công vẫn không bị tạo lại.

Tự trả lời ba câu để đánh giá thiết kế: *Phản hồi HTTP nào cam kết điều gì? Nếu kết nối mất sau khi gửi request thì có nguy cơ tạo việc trùng không? Khi broker/worker dừng, công việc đã nhận có tồn tại và kiểm tra được không?*

## 9. Ghi nhớ khi thiết kế HTTP client tin cậy

- Dùng **HTTP đồng bộ** khi nghiệp vụ cần kết quả ngay và thời hạn chờ ngắn, rõ ràng.
- Dùng **HTTP bất đồng bộ** khi vẫn cần kết quả HTTP nhưng muốn phối hợp nhiều I/O hoặc tận dụng tài nguyên tốt hơn; giữ non-blocking xuyên các tầng có liên quan.
- Dùng **thông điệp hoặc job bền vững** khi công việc tiếp tục sau khi request kết thúc, cần giao lại, tách dịch vụ hoặc chịu gián đoạn.
- Trong cả ba mô hình, thiết kế deadline, idempotency, retry có giới hạn, kiểm soát tải và quan sát trước khi tăng lưu lượng.

### Tài liệu tham khảo

- [JDK `HttpClient` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) – `send`, `sendAsync`, cấu hình client.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) – `RestClient` và các HTTP client trong Spring.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) – mô hình reactive và xử lý phản hồi HTTP.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) – ý nghĩa `202 Accepted`, `Retry-After` và mã trạng thái HTTP.
