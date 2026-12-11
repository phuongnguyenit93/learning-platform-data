# HTTP client là gì và vai trò trong tích hợp yêu cầu–phản hồi

## 1. HTTP client đứng ở đâu trong một hệ thống tích hợp?

**HTTP client** là thành phần phía ứng dụng chủ động gửi yêu cầu HTTP đến một máy chủ hoặc API, nhận phản hồi và chuyển kết quả đó thành thông tin mà ứng dụng có thể sử dụng. Client có thể là thư viện trong chương trình Java, một lớp adapter kết nối dịch vụ, trình duyệt, ứng dụng di động hoặc một tiến trình chạy nền.

Ví dụ, dịch vụ **Đặt hàng** cần biết sản phẩm còn hàng hay không. Nó gọi API của dịch vụ **Tồn kho** qua HTTP. Trong cuộc giao tiếp này, dịch vụ Đặt hàng đóng vai trò *HTTP client*, còn dịch vụ Tồn kho đóng vai trò *HTTP server*. Một dịch vụ có thể đồng thời là server đối với người dùng của mình và là client khi gọi dịch vụ khác.

Trong phạm vi module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, ta quan tâm đến việc **thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ**: xây dựng URI, phương thức và header; gửi/nhận nội dung; xác thực; phân loại lỗi; đặt timeout; retry hợp lý; tái sử dụng kết nối; quan sát và kiểm thử hành vi khi mạng không ổn định. Các công cụ tiêu biểu là **JDK `HttpClient`**, **Spring `RestClient`** và **Spring `WebClient`**.

Sau bài này, người học có thể:

- Giải thích vai trò của HTTP client trong mô hình yêu cầu–phản hồi và phân biệt client với server.
- Nhận diện các thành phần tạo nên một HTTP request và HTTP response.
- Mô tả luồng xử lý từ lời gọi nghiệp vụ đến dữ liệu nhận về hoặc lỗi.
- Nhận biết các trách nhiệm khiến HTTP client dùng trong tích hợp khác với một lệnh gọi HTTP đơn giản.
- Lựa chọn hướng tiếp cận ban đầu giữa JDK `HttpClient`, Spring `RestClient` và `WebClient`.

## 2. Bản chất của mô hình yêu cầu–phản hồi

HTTP là giao thức ở tầng ứng dụng. Trong mô hình request–response, phía client chủ động gửi một **request**, phía server xử lý và trả về một **response**. Mỗi giao dịch HTTP có thông điệp yêu cầu và phản hồi tương ứng; việc tái sử dụng cùng một kết nối mạng cho nhiều giao dịch không làm mất đi quan hệ này.

```mermaid
sequenceDiagram
    participant App as Dịch vụ Đặt hàng
    participant Client as HTTP client
    participant API as API Tồn kho
    App->>Client: Kiểm tra tồn kho SKU-42
    Client->>API: GET /v1/stocks/SKU-42
    API-->>Client: 200 OK + JSON tồn kho
    Client-->>App: Số lượng tồn kho
```

Ở mức ứng dụng, lời gọi có vẻ đơn giản. Ở mức vận hành, client còn phải xác định máy chủ, thiết lập hoặc tái sử dụng kết nối, thương lượng TLS khi dùng HTTPS, truyền dữ liệu, chờ phản hồi và xử lý những trường hợp phản hồi không đến.

Điểm cần phân biệt:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **HTTP client** | Khởi tạo yêu cầu ra ngoài, nhận và diễn giải phản hồi | Dịch vụ Đặt hàng gọi API Tồn kho |
| **HTTP server** | Nhận yêu cầu, xử lý rồi tạo phản hồi | API Tồn kho trả số lượng còn hàng |
| **API contract** | Quy ước đường dẫn, phương thức, dữ liệu, mã trạng thái và lỗi | `GET /v1/stocks/{sku}` trả JSON |
| **Ứng dụng gọi API** | Quyết định cần dữ liệu gì và hành động nghiệp vụ sau khi gọi | Cho phép hoặc từ chối đặt hàng |
| **Thư viện HTTP** | Cung cấp cơ chế xây request, gửi, nhận, quản lý mạng | JDK `HttpClient`, `RestClient`, `WebClient` |

**HTTP client không tự bảo đảm nghiệp vụ thành công.** Nó có thể nhận được `200 OK` nhưng dữ liệu sai định dạng, thiếu trường hoặc không đáp ứng quy tắc nghiệp vụ. Vì vậy, lớp tích hợp thường cần kiểm tra cả phản hồi HTTP lẫn nội dung và chuyển chúng thành kết quả rõ nghĩa cho phần còn lại của ứng dụng.

## 3. Một HTTP request gồm những gì?

Ví dụ request đọc tồn kho:

```http
GET /v1/stocks/SKU-42?warehouse=HCM HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: req-7c42
```

Các thành phần chính:

| Thành phần | Ý nghĩa | Lưu ý thực hành |
| --- | --- | --- |
| **URI** | Xác định tài nguyên cần truy cập; gồm scheme, host, đường dẫn và có thể có query | Dùng `https://` cho dịch vụ qua mạng; mã hóa chính xác path/query parameter; tránh nối chuỗi tùy tiện từ đầu vào |
| **HTTP method** | Diễn đạt thao tác dự kiến: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`… | Method ảnh hưởng đến kỳ vọng về an toàn, idempotency và khả năng retry |
| **Header** | Gửi metadata như kiểu dữ liệu, thông tin xác thực, tracing | `Accept`, `Content-Type`, `Authorization`, `traceparent` hoặc request ID |
| **Body** | Dữ liệu gửi kèm, thường dùng khi tạo/cập nhật tài nguyên | Có thể là JSON, form, văn bản hoặc nhị phân; không phải request nào cũng có body |
| **HTTP version** | Quy định cách truyền thông điệp qua kết nối | HTTP/1.1 và HTTP/2 có khả năng truyền tải khác nhau nhưng vẫn dùng mô hình request–response |

Ví dụ request tạo đơn hàng có body:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.com
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-submit-8d21

{"customerId":"C-17","sku":"SKU-42","quantity":2}
```

`Content-Type` cho server biết **định dạng dữ liệu được gửi đi**; `Accept` nói client muốn **nhận** định dạng gì. `Idempotency-Key` là quy ước được *một số API* hỗ trợ để nhận diện các lần gửi lặp của cùng một thao tác; thêm header này chỉ có tác dụng khi hợp đồng API phía server thực sự xử lý nó.

## 4. Một HTTP response gồm những gì?

Ví dụ phản hồi truy vấn tồn kho:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-7c42

{"sku":"SKU-42","available":12,"warehouse":"HCM"}
```

Ba phần cần đọc là **status code**, **response headers** và **response body**. Mã trạng thái cho biết cách server nhìn nhận request ở mức HTTP; body thường chứa dữ liệu hoặc thông tin lỗi chi tiết. Client nên diễn giải chúng theo hợp đồng API, không suy luận từ mã trạng thái một cách máy móc.

| Nhóm trạng thái | Ý nghĩa chung | Cách ứng dụng tích hợp thường phản ứng |
| --- | --- | --- |
| **2xx** | Yêu cầu đã được xử lý thành công ở mức HTTP | Đọc, kiểm tra và chuyển đổi dữ liệu; `204 No Content` có thể không có body |
| **3xx** | Chuyển hướng hoặc thông tin về tài nguyên ở vị trí khác | Chỉ theo redirect khi chính sách bảo mật và hợp đồng API cho phép |
| **4xx** | Request chưa được chấp nhận hoặc không thể đáp ứng như đã gửi | Ví dụ `400` dữ liệu không hợp lệ, `401` thiếu/sai xác thực, `403` không đủ quyền, `404` không tìm thấy, `429` vượt giới hạn |
| **5xx** | Server hoặc thành phần phía server gặp sự cố | Ví dụ `500`, `502`, `503`, `504`; cân nhắc retry có giới hạn khi thích hợp |

Một số response lỗi vẫn có body JSON hợp lệ, ví dụ:

```json
{
  "code": "OUT_OF_STOCK",
  "message": "Sản phẩm không đủ số lượng",
  "requestId": "req-7c42"
}
```

HTTP client ở lớp tích hợp nên chuyển lỗi này thành kết quả nghiệp vụ thích hợp, thay vì chỉ đẩy nguyên status code hoặc nguyên thông điệp thư viện cho mọi nơi gọi.

## 5. Luồng xử lý đầy đủ của một lời gọi API

Xét hành động “kiểm tra tồn kho trước khi xác nhận đơn hàng”. Một lời gọi HTTP tin cậy thường đi qua các bước sau:

1. **Nhận yêu cầu nghiệp vụ:** hàm `getAvailableQuantity(sku)` được gọi. Lớp tích hợp nhận tham số ở dạng nghiệp vụ, chưa cần để các lớp bên trên biết chi tiết URL.
2. **Tạo request:** ghép base URI với đường dẫn, mã hóa tham số, chọn method, gắn header xác thực và yêu cầu định dạng JSON. Nếu cần, tạo request ID hoặc truyền tiếp trace context.
3. **Gửi qua mạng:** client phân giải tên miền nếu cần, sử dụng kết nối thích hợp và gửi request qua HTTP/HTTPS. Kết nối có thể được tái sử dụng từ pool.
4. **Chờ và nhận response:** nếu server trả lời, đọc status, header và body; nếu không, phát sinh các lỗi như DNS, TLS, mất kết nối hoặc timeout.
5. **Diễn giải kết quả:** kiểm tra status, giải mã JSON, kiểm tra dữ liệu, ánh xạ lỗi HTTP/lỗi nghiệp vụ sang kiểu kết quả hoặc ngoại lệ mà ứng dụng hiểu.
6. **Ghi nhận và quản lý tài nguyên:** đo thời lượng, ghi log an toàn, cập nhật metric/trace, giải phóng hoặc tiêu thụ body đúng cách để kết nối có thể tái sử dụng.

Có **ba lớp kết quả** cần phân biệt:

- **Phản hồi thành công và dữ liệu hợp lệ:** ví dụ `200` với `available: 12`, ứng dụng có thể tiếp tục.
- **Server đã phản hồi bằng HTTP nhưng báo lỗi:** ví dụ `404`, `429`, `503` hoặc `200` chứa thông tin nghiệp vụ không hợp lệ.
- **Không nhận được phản hồi HTTP hoàn chỉnh:** ví dụ không phân giải được DNS, kết nối bị cắt, bắt tay TLS thất bại, timeout. Không nên tự gán các lỗi mạng này thành mã `500` như thể server đã gửi status `500`.

Đặc biệt, **timeout không chứng minh server chưa xử lý request**. Nếu gửi yêu cầu thanh toán rồi hết thời gian chờ, server có thể đã ghi nhận thanh toán nhưng response bị mất. Quyết định gửi lại phải dựa vào tính chất thao tác và cơ chế chống trùng lặp của API.

## 6. Ví dụ với JDK `HttpClient`

Từ Java 11, JDK cung cấp `java.net.http.HttpClient` để gửi request đồng bộ bằng `send` hoặc bất đồng bộ bằng `sendAsync`. Ví dụ dưới đây đọc một đơn hàng qua HTTPS; URI, timeout và cách phân loại status được thể hiện rõ. API `api.example.com` là địa chỉ minh họa, không phải endpoint có thể gọi thực tế.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.NoSuchElementException;

public class OrderLookup {
    // Dùng lại HttpClient giữa nhiều request để tận dụng kết nối.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static String fetchOrder() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/orders/OD-123"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 200) {
            // Ví dụ trả JSON dạng String; ứng dụng thật cần giải mã
            // và kiểm tra schema trước khi dùng.
            return response.body();
        }
        if (response.statusCode() == 404) {
            throw new NoSuchElementException("Không tìm thấy đơn hàng OD-123");
        }
        throw new IOException("API đơn hàng trả HTTP " + response.statusCode());
    }
}
```

Giải thích những quyết định quan trọng:

- **`HttpClient` được tái sử dụng:** không cần tạo đối tượng client mới cho mỗi request; điều này giúp giảm chi phí quản lý kết nối.
- **`connectTimeout` và `HttpRequest.timeout` có mục đích khác nhau:** timeout kết nối giới hạn thời gian thiết lập kết nối; timeout trên request giới hạn việc chờ nhận phản hồi theo hành vi của JDK HTTP client. Chúng không thay thế một ngân sách thời gian cho toàn bộ chuỗi lời gọi nghiệp vụ.
- **`send` là lời gọi chặn luồng (blocking):** hàm trả về khi có response hoặc ném ngoại lệ. `sendAsync` trả `CompletableFuture`, phù hợp khi muốn phối hợp các tác vụ bất đồng bộ.
- **Không phải status lỗi nào cũng làm `send` ném ngoại lệ:** `HttpResponse` vẫn có thể được trả về với `404` hoặc `503`; mã trạng thái cần được đọc và xử lý rõ ràng.
- **`IOException` và `InterruptedException` cần xử lý ở nơi gọi:** lỗi I/O có thể liên quan đến mạng; khi bắt `InterruptedException` thay vì khai báo truyền tiếp, phải khôi phục cờ ngắt bằng `Thread.currentThread().interrupt()`.

Ví dụ tập trung vào giao thức. Trong ứng dụng thật, nên tách cấu hình client, base URL, thông tin xác thực, bộ chuyển JSON và logic ánh xạ lỗi khỏi mã nghiệp vụ.

## 7. HTTP client trong hệ sinh thái Spring

Spring cung cấp nhiều mức trừu tượng để ứng dụng không phải trực tiếp xử lý từng chi tiết của `HttpRequest` và `HttpResponse`.

| Công cụ | Phong cách | Phù hợp khi |
| --- | --- | --- |
| **JDK `HttpClient`** | API chuẩn JDK, hỗ trợ đồng bộ và `CompletableFuture` | Ứng dụng Java muốn ít phụ thuộc thư viện và tự kiểm soát xử lý HTTP |
| **Spring `RestClient`** | Fluent API, đồng bộ (blocking) | Ứng dụng Spring sử dụng luồng xử lý đồng bộ, cần tích hợp với cơ chế cấu hình và chuyển đổi dữ liệu của Spring |
| **Spring `WebClient`** | API bất đồng bộ/reactive, trả `Mono`/`Flux` | Ứng dụng Spring WebFlux hoặc luồng tích hợp cần phối hợp I/O không chặn và xử lý dữ liệu dạng dòng |

Với **Spring Framework 6.1+**, `RestClient` có thể được sử dụng như sau:

```java
RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

String orderJson = client.get()
        .uri("/v1/orders/{id}", "OD-123")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(String.class);
```

Với `WebClient`, kết quả có thể được giữ ở dạng reactive:

```java
WebClient client = WebClient.create("https://api.example.com");

Mono<String> orderJson = client.get()
        .uri("/v1/orders/{id}", "OD-123")
        .retrieve()
        .bodyToMono(String.class);
```

Hai ví dụ Spring chỉ minh họa cách viết request; các kiểu `RestClient`, `MediaType`, `WebClient` và `Mono` cần import tương ứng. `retrieve()` mặc định xử lý status 4xx/5xx theo cơ chế báo lỗi của Spring, khác với ví dụ JDK tự kiểm tra `statusCode()`. Khi triển khai, cần cấu hình timeout, xác thực, cách giải mã lỗi và giám sát một cách tường minh. Với `WebClient`, gọi `block()` tùy tiện trong luồng xử lý reactive có thể làm mất lợi ích của I/O không chặn.

Không có thư viện nào tự động bảo đảm đúng contract hoặc retry an toàn. Việc chọn công cụ phải phù hợp với cách tổ chức ứng dụng và yêu cầu tải, sau đó mới thiết kế chính sách kết nối, lỗi, timeout và quan sát.

## 8. Trách nhiệm cốt lõi khi thiết kế HTTP client tin cậy

### 8.1. Ranh giới tích hợp và hợp đồng API

Không nên rải URL, header và logic kiểm tra status khắp các service nghiệp vụ. Một lớp client chuyên trách, chẳng hạn `InventoryApiClient`, có thể cung cấp `getAvailability(sku)` và trả đối tượng `Availability`. Bên gọi không cần biết server trả trường JSON tên gì hoặc dùng status nào để biểu thị “không tìm thấy”.

Nên định nghĩa rõ:

- Base URL, path/query parameter, phương thức và định dạng request/response.
- Trường dữ liệu bắt buộc, định dạng ngày giờ, quy tắc versioning.
- Những trạng thái nào là kết quả nghiệp vụ bình thường, trạng thái nào là lỗi cần xử lý.
- Quy định retry, idempotency, timeout và giới hạn kích thước body.

### 8.2. Bảo mật và xác thực

Dùng **HTTPS** với kiểm tra chứng chỉ TLS hợp lệ; gắn thông tin xác thực theo yêu cầu API, thường là `Authorization: Bearer ...` hoặc cơ chế ký request. Token cần có phạm vi quyền tối thiểu, thời gian sống phù hợp và cách làm mới được quản lý riêng. Không ghi token, khóa API, mật khẩu hoặc body nhạy cảm vào log.

Khi URL hoặc host được tạo từ dữ liệu không tin cậy, cần kiểm soát danh sách đích được phép gọi để tránh **SSRF** (lạm dụng server thực hiện yêu cầu đến mạng nội bộ). Chính sách redirect cũng cần xem xét việc chuyển request hoặc thông tin nhạy cảm sang host khác.

### 8.3. Timeout, retry và idempotency

Không đặt timeout có thể khiến một request bị treo rất lâu trong một chuỗi tích hợp. Ngược lại, timeout quá ngắn có thể tạo lỗi giả khi server vẫn đang xử lý hợp lệ. Cần cân đối **timeout kết nối**, **timeout chờ phản hồi**, thời hạn tổng thể của thao tác và yêu cầu về độ trễ của hệ thống.

Retry chỉ nên áp dụng khi lỗi có khả năng tạm thời, ví dụ một số lỗi kết nối, `429` hoặc `503`, và khi thao tác có thể lặp lại an toàn. Nên giới hạn số lần thử, dùng **exponential backoff** kèm độ ngẫu nhiên (**jitter**), tôn trọng `Retry-After` nếu API cung cấp và bảo đảm không vượt thời hạn tổng thể. Nếu đồng thời quá nhiều client retry ngay lập tức, chúng có thể làm dịch vụ đang quá tải càng quá tải hơn.

Về HTTP semantics, `GET` là phương thức *safe* và *idempotent*; `PUT` và `DELETE` được định nghĩa là *idempotent* ở mức hiệu ứng dự kiến của request. Tuy nhiên, API thực tế có thể triển khai sai quy ước hoặc có tác dụng phụ ngoài dự kiến. `POST` nói chung không idempotent. Đặc biệt khi gọi API tạo đơn hàng hoặc thanh toán, chỉ retry khi hợp đồng API có cơ chế đảm bảo chống xử lý trùng (ví dụ idempotency key có hiệu lực).

### 8.4. Quản lý kết nối và tài nguyên

Giữ một client được cấu hình và sử dụng lại để tận dụng **connection pooling/keep-alive** khi thư viện và server hỗ trợ. Tạo client liên tục có thể gây thêm chi phí DNS/TCP/TLS và lãng phí tài nguyên. Cần kiểm soát số kết nối đồng thời, kích thước response, tốc độ đọc dữ liệu và đóng/tiêu thụ response body theo hướng dẫn của từng thư viện; điều này đặc biệt quan trọng với streaming.

### 8.5. Quan sát và xử lý lỗi

Ghi nhận các chỉ số như **số request**, **độ trễ**, **tỷ lệ lỗi theo status/loại lỗi**, **số lần retry** và **timeout**. Gắn trace ID hoặc correlation ID xuyên qua các dịch vụ để có thể tìm một yêu cầu đi từ Đặt hàng sang Tồn kho. Log nên có tên dịch vụ đích, phương thức, route chuẩn hóa, thời gian và loại lỗi; tránh ghi token và dữ liệu cá nhân.

Client cần phân biệt lỗi kết nối, timeout, lỗi giải mã dữ liệu, lỗi hợp đồng API và kết quả nghiệp vụ bị từ chối. Một ngoại lệ chung “gọi API thất bại” không đủ thông tin để quyết định retry, trả lỗi cho người dùng hay cảnh báo vận hành.

## 9. Ví dụ quyết định trong tình huống thực tế

Giả sử ứng dụng thương mại điện tử thực hiện hai bước:

1. Gọi `GET /v1/stocks/SKU-42` để kiểm tra tồn kho.
2. Gọi `POST /v1/payments` để tạo thanh toán.

Nếu bước 1 gặp `503 Service Unavailable`, ứng dụng có thể thử lại một số lần với backoff trong giới hạn thời gian, vì đây là thao tác đọc và thường có thể lặp. Nếu bước 2 **đã gửi request nhưng hết timeout**, không thể kết luận thanh toán thất bại. Gửi lại ngay một request mới có thể tạo hai khoản thu. Cách xử lý đúng là tuân thủ hợp đồng của API thanh toán: sử dụng idempotency key được server hỗ trợ hoặc tra cứu trạng thái giao dịch trước khi quyết định tiếp tục.

| Tình huống | Điều HTTP client quan sát được | Hướng xử lý điển hình |
| --- | --- | --- |
| `200` và JSON hợp lệ | Có phản hồi thành công | Giải mã, xác thực dữ liệu, trả kết quả nghiệp vụ |
| `404` khi tìm đơn hàng | Server báo không tìm thấy | Ánh xạ thành “đơn hàng không tồn tại”; không retry vô điều kiện |
| `401` hoặc `403` | Xác thực hoặc phân quyền không đạt | Kiểm tra cấu hình/token/quyền; tránh retry mù |
| `429` có `Retry-After` | Server yêu cầu giảm tốc | Giới hạn tần suất và cân nhắc retry theo hướng dẫn |
| `503` khi gọi GET | Server tạm thời không sẵn sàng | Retry có giới hạn và có backoff nếu trong ngân sách thời gian |
| Timeout sau `POST /payments` | Chưa biết server đã tạo giao dịch hay chưa | Kiểm tra trạng thái/idempotency trước khi gửi lại |
| `200` nhưng body sai schema | HTTP thành công, dữ liệu không dùng được | Báo lỗi hợp đồng/giải mã, theo dõi để sửa tương thích |

## 10. Kiểm thử HTTP client cần kiểm tra điều gì?

Ngay cả một client chỉ có một phương thức cũng nên được kiểm thử ở **ranh giới HTTP**, thường bằng mock HTTP server hoặc test server cục bộ có thể chủ động trả response và tạo lỗi mạng. Các trường hợp quan trọng gồm:

- **Request đúng hợp đồng:** kiểm tra method, path, query, header `Accept`/`Content-Type`, token giả lập và body.
- **Phản hồi thành công:** kiểm tra giải mã JSON, thiếu trường bắt buộc, `204` không body và dữ liệu không hợp lệ.
- **Lỗi HTTP:** mô phỏng `400`, `401`, `404`, `429`, `500`, `503` để xác minh cách ánh xạ lỗi.
- **Bất thường mạng:** trì hoãn phản hồi để gây timeout, đóng kết nối bất ngờ hoặc trả nội dung bị cắt.
- **Retry:** xác minh số lần thử tối đa, thời gian chờ, điều kiện được retry và việc không gửi lại thao tác không an toàn.
- **Bảo mật và quan sát:** chắc chắn token không xuất hiện trong log; request ID và metric được ghi nhận như mong đợi.

Không nên phụ thuộc hoàn toàn vào API thật khi kiểm thử, vì mạng và dữ liệu bên ngoài khiến kết quả khó lặp lại. Kiểm thử end-to-end với API thật vẫn có giá trị nhưng phục vụ mục tiêu khác: xác nhận khả năng tương thích với môi trường tích hợp.

## 11. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Gửi HTTP thành công nghĩa là nghiệp vụ thành công.” | Còn phải kiểm tra status, body, schema và quy tắc nghiệp vụ. |
| “Mọi lỗi đều có HTTP status code.” | DNS, TLS, kết nối đứt, timeout có thể xảy ra trước khi nhận response hoàn chỉnh. |
| “Timeout nghĩa là server chưa làm gì.” | Server có thể đã thực hiện thao tác nhưng response đến muộn hoặc bị mất. |
| “Có retry thì hệ thống luôn tin cậy hơn.” | Retry sai điều kiện có thể gây tác dụng phụ trùng lặp hoặc làm tăng quá tải. |
| “Dùng HTTPS là đủ bảo mật.” | Vẫn cần xác thực, phân quyền, bảo vệ token, kiểm soát URL và log. |
| “Dùng WebClient là mọi chỗ đều không chặn.” | Cách gọi, bộ kết nối và việc sử dụng `block()` quyết định tính chất thực tế. |

## 12. Tổng kết

HTTP client là **ranh giới giao tiếp ra ngoài** của ứng dụng: biến nhu cầu nghiệp vụ thành HTTP request, nhận HTTP response và chuyển nó thành dữ liệu hoặc lỗi có ý nghĩa. Bản thân giao thức request–response khá đơn giản, nhưng việc tích hợp dịch vụ ổn định đòi hỏi kiểm soát URI, method, header, xác thực, timeout, retry, kết nối và khả năng quan sát.

Một thiết kế tốt bắt đầu từ **hợp đồng API và tính chất của thao tác**, rồi mới chọn JDK `HttpClient`, Spring `RestClient` hoặc `WebClient`. Khi gặp lỗi mạng, client phải giữ được khác biệt giữa “server báo thất bại” và “không biết server đã xử lý hay chưa”; đây là nền tảng để xây dựng những ứng dụng tích hợp an toàn và đáng tin cậy.
