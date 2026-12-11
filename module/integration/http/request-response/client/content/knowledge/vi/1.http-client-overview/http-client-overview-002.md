# Bài toán gọi dịch vụ bên ngoài và phụ thuộc qua mạng

Trong một ứng dụng tích hợp dịch vụ, một thao tác nghiệp vụ thường cần dữ liệu hoặc hành động từ hệ thống khác. Chẳng hạn, khi khách đặt hàng, hệ thống có thể phải hỏi dịch vụ tồn kho, lấy giá từ dịch vụ định giá, tính phí vận chuyển và yêu cầu cổng thanh toán thu tiền. HTTP là cách phổ biến để các hệ thống này giao tiếp; **HTTP client** là thành phần ở phía ứng dụng chủ động tạo yêu cầu và nhận phản hồi.

Vấn đề không dừng ở việc gửi được một yêu cầu `GET` hoặc `POST`. Mạng có độ trễ và có thể gián đoạn; hệ thống đích có thể quá tải, thay đổi hợp đồng dữ liệu hoặc thực hiện thành công một thao tác mà phía gọi không nhận được phản hồi. Vì vậy, thiết kế HTTP client tin cậy phải làm rõ **điều gì được gọi, chờ bao lâu, diễn giải kết quả thế nào và ứng xử ra sao khi kết quả không chắc chắn**.

## 1. Một lời gọi HTTP nằm trong luồng nghiệp vụ nào?

Giả sử `OrderService` xử lý yêu cầu đặt một sản phẩm:

```mermaid
sequenceDiagram
    participant U as Người mua
    participant O as OrderService
    participant I as Inventory API
    participant P as Pricing API
    participant G as Payment API
    U->>O: POST /orders
    O->>I: GET /stock?sku=ABC-123
    I-->>O: 200 + số lượng còn lại
    O->>P: GET /prices/ABC-123
    P-->>O: 200 + giá bán
    O->>G: POST /payments
    Note over O,G: Có thể thanh toán đã được xử lý<br/>nhưng phản hồi bị mất trên mạng
    G--xO: Timeout / mất kết nối
    O-->>U: Trạng thái chưa xác định; cần đối soát
```

Ba HTTP request trong sơ đồ có mục đích khác nhau. Đọc tồn kho và giá chủ yếu truy xuất dữ liệu; yêu cầu thanh toán có **tác dụng phụ**: chuyển trạng thái hoặc ghi nhận một giao dịch. Nếu không nhận được phản hồi từ cổng thanh toán, `OrderService` không thể tự suy ra giao dịch thất bại. Gửi lại `POST /payments` một cách mù quáng có nguy cơ tạo hai khoản thanh toán.

Một hệ thống khác có thể dùng giao thức hoặc mô hình giao tiếp khác, nhưng khi chọn HTTP client, đội phát triển phải đưa các giả định về dịch vụ đích thành chính sách rõ ràng trong mã: hợp đồng, thời hạn, cách phân loại lỗi, cách thử lại và cách quan sát.

## 2. Hợp đồng giữa bên gọi và dịch vụ đích

Một lần gọi HTTP chứa nhiều quyết định hơn tên endpoint:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Địa chỉ và URI | Gọi host nào, đường dẫn nào, tham số nào cần mã hóa? | `https://inventory.example.com/v1/stock?sku=ABC-123` |
| Phương thức | Chỉ đọc, thay thế, cập nhật hay tạo giao dịch? | `GET` truy vấn tồn kho; `POST` tạo thanh toán |
| Header | Chấp nhận kiểu nội dung nào, truyền định danh truy vết ra sao? | `Accept: application/json`, `traceparent` |
| Xác thực | Dịch vụ đích nhận diện và cấp quyền cho bên gọi bằng gì? | Bearer token, mTLS hoặc cơ chế ký yêu cầu |
| Body | Dữ liệu đầu vào có schema, đơn vị và quy tắc kiểm tra nào? | JSON chứa `orderId`, `amount`, `currency` |
| HTTP status | Thành công, không tìm thấy, giới hạn lưu lượng và lỗi máy chủ nghĩa là gì? | `200`, `404`, `429`, `503` |
| Response body | Khi nào có dữ liệu; trường nào bắt buộc; giá trị có hợp lệ không? | `{"available": 8}` |

Ví dụ yêu cầu truy vấn:

```http
GET /v1/stock?sku=ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <access-token>
```

Phản hồi có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"ABC-123","available":8}
```

`200 OK` chỉ báo rằng dịch vụ đã trả lời ở mức HTTP. Bên gọi vẫn phải kiểm tra JSON đúng schema, `sku` có khớp yêu cầu không và `available` có phải số nguyên không âm hay không. Trái lại, `204 No Content` thành công nhưng không có body để phân tích. Đừng giả định mọi phản hồi thuộc nhóm `2xx` đều chứa JSON.

**Hợp đồng nghiệp vụ không trùng hoàn toàn với mã HTTP.** `404` có thể nghĩa là SKU không tồn tại và là kết quả bình thường của tra cứu, nhưng `404` ở một endpoint cấu hình sai có thể biểu thị lỗi tích hợp. `409 Conflict` có thể là xung đột trạng thái hợp lệ; `429 Too Many Requests` cho biết cần giảm tải hoặc đợi; `500`/`503` báo vấn đề phía dịch vụ đích. Cách xử lý phụ thuộc định nghĩa cụ thể của API.

Ngoài ra, URI phải được tạo bằng cách mã hóa từng tham số đúng ngữ cảnh. Không nối trực tiếp chuỗi do người dùng nhập vào đường dẫn hoặc URL đích chưa được kiểm soát: điều đó có thể gây sai tham số, chuyển request sang host ngoài ý muốn hoặc tạo lỗ hổng SSRF trong các dịch vụ nhận URL từ đầu vào.

## 3. Vì sao phụ thuộc qua mạng khó kiểm soát?

### 3.1. Độ trễ là một phần của kết quả

Một lời gọi có thể mất thời gian cho DNS, kết nối TCP, bắt tay TLS, chờ trong pool kết nối, truyền request, chờ máy chủ xử lý, tải response và giải mã dữ liệu. Ngay cả khi dịch vụ thường trả lời trong 50 ms, một số request vẫn có thể chậm hơn nhiều do nghẽn mạng hoặc quá tải.

Với các lời gọi tuần tự, thời gian tăng gần bằng tổng thời gian từng bước; với các bước độc lập có thể chạy song song, thời gian phụ thuộc bước chậm nhất và chi phí phối hợp:

```text
Tuần tự:   120 ms (tồn kho) + 180 ms (giá) + 250 ms (phí ship) ≈ 550 ms
Song song: max(120, 180, 250) ms + chi phí phối hợp       ≈ 250+ ms
```

Chạy song song chỉ phù hợp khi các lời gọi **thực sự độc lập** và ứng dụng có giới hạn tài nguyên. Gọi song song không kiểm soát sẽ tăng số kết nối và có thể gây tải đột ngột lên dịch vụ đích.

### 3.2. Sẵn sàng của một luồng phụ thuộc vào nhiều hệ thống

Nếu một luồng cần *đồng thời* bốn dịch vụ đều thành công, mỗi dịch vụ có xác suất thành công 99,9%, và giả định các sự cố độc lập, xác suất cả luồng thành công là:

\[
0{,}999^4 \approx 0{,}996 \quad (99{,}6\%)
\]

Đây là phép tính minh họa, không phải dự báo vận hành: thực tế các sự cố có thể tương quan vì các dịch vụ cùng dùng mạng, cụm hạ tầng hoặc nhà cung cấp. Tuy nhiên, nó cho thấy mỗi phụ thuộc bắt buộc đều làm tăng khả năng luồng tổng thể không hoàn tất.

### 3.3. Trạng thái có thể không nhất quán tại thời điểm đọc

Số lượng tồn kho vừa đọc có thể thay đổi trước khi đặt chỗ; giá có thể cập nhật giữa hai request; dịch vụ đối tác có thể có cache hoặc xử lý bất đồng bộ. Vì vậy, HTTP client trả dữ liệu đúng không đồng nghĩa toàn bộ giao dịch đạt tính nhất quán. Hệ thống cần quy tắc nghiệp vụ như giữ chỗ tồn kho, kiểm tra phiên bản, đối soát thanh toán hoặc quy trình bù trừ khi thao tác nhiều dịch vụ không thể thực hiện trong một transaction chung.

### 3.4. Lỗi có nhiều lớp và đôi khi không thể biết chắc kết quả

| Hiện tượng | Điều đã biết | Điều chưa chắc / hướng xử lý |
|---|---|---|
| Không phân giải được DNS | Chưa kết nối được tới đích | Kiểm tra cấu hình, DNS và mức độ lỗi có tạm thời không |
| Lỗi kết nối TCP hoặc TLS | Không lập được kênh giao tiếp an toàn | Kiểm tra routing, chứng chỉ, trust store; không tắt kiểm tra TLS để “chữa” lỗi |
| Connect timeout | Không thiết lập được kết nối trong hạn định | Dùng timeout phù hợp; phân loại là lỗi kết nối |
| Response timeout / mất kết nối giữa chừng | Không nhận được đầy đủ phản hồi | Request có thể đã đến máy chủ và được thực hiện |
| `429` | Máy chủ từ chối do giới hạn lưu lượng | Tôn trọng `Retry-After` nếu hợp lệ, điều tiết tốc độ gọi |
| `502`, `503`, `504` | Đường đi hoặc dịch vụ đích đang gặp sự cố | Có thể thử lại có giới hạn nếu thao tác an toàn |
| `200` nhưng JSON sai schema | Có phản hồi, nhưng không dùng được dữ liệu | Phân loại lỗi hợp đồng/dữ liệu; không ép thành giá trị mặc định sai |
| `200` nhưng kết quả nghiệp vụ từ chối | HTTP thành công, thao tác nghiệp vụ không được chấp nhận | Đọc mã lỗi trong body theo hợp đồng API |

Điểm then chốt: **lỗi truyền thông không đủ để khẳng định thao tác ở máy chủ đã thất bại**. Điều này đặc biệt quan trọng với `POST` tạo đơn hàng, thu tiền, gửi tin hoặc thay đổi trạng thái.

## 4. Quy định thời gian chờ và ngân sách độ trễ

Nếu client chờ vô hạn, một phụ thuộc chậm có thể giữ luồng xử lý, luồng công việc hoặc kết nối lâu hơn khả năng chịu tải của ứng dụng. Cần phân biệt:

- **Connect timeout**: thời gian tối đa để thiết lập kết nối; không bao trùm toàn bộ trao đổi HTTP.
- **Request/response timeout**: giới hạn thời gian một lần trao đổi theo cơ chế cụ thể của thư viện; cần đọc kỹ thư viện có tính cả thời gian đọc body hay không.
- **Deadline của nghiệp vụ**: giới hạn tổng thể cho cả luồng, gồm xếp hàng, từng lời gọi, các lần retry và xử lý nội bộ.

Ví dụ API đặt hàng có mục tiêu phản hồi trong 1.500 ms. Nếu kiểm tra dữ liệu và lưu đơn tiêu tốn khoảng 250 ms, phần dành cho các phụ thuộc còn lại chỉ khoảng 1.250 ms. Đặt `request timeout = 3 giây` cho từng phụ thuộc sẽ không bảo vệ được mục tiêu chung. Deadline phải được phân bổ theo từng bước và phần thời gian **còn lại** phải được xem xét trước khi thực hiện một lần gọi hoặc retry mới.

Timeout quá thấp tạo lỗi giả trong điều kiện bình thường; timeout quá cao giữ tài nguyên và làm lan truyền sự cố. Chọn giá trị dựa vào độ trễ thực tế (đặc biệt các phân vị cao như p95/p99), giới hạn của phía gọi và hành vi dịch vụ đích. Không dùng một con số mặc định cho mọi endpoint chỉ vì chúng cùng một host.

## 5. Thử lại (retry) phải gắn với tính an toàn của thao tác

Retry có thể cứu một request gặp lỗi nhất thời, nhưng cũng có thể khuếch đại tải và gây tác dụng phụ lặp lại.

| Tình huống | Chính sách khởi đầu hợp lý |
|---|---|
| `GET` tra cứu, gặp lỗi kết nối tạm thời hoặc `503` | Có thể retry ít lần nếu còn deadline và dịch vụ đích chịu được |
| `429` | Giảm nhịp gọi, dùng `Retry-After` khi có và phù hợp deadline |
| `400` do tham số sai | Sửa request; retry nguyên trạng không giúp ích |
| `401` do token hết hạn | Làm mới thông tin xác thực theo cơ chế đã thiết kế; không lặp vô hạn |
| `403` do thiếu quyền | Xử lý quyền truy cập; retry nguyên trạng không giúp ích |
| `POST` thanh toán bị timeout | Trạng thái chưa xác định; đối soát bằng mã giao dịch/idempotency key trước khi thử lại |

Trong HTTP, phương thức `GET`, `HEAD`, `PUT`, `DELETE` có ngữ nghĩa idempotent theo đặc tả: việc lặp lại một yêu cầu tương đương không nhằm tạo thêm tác dụng phụ ngoài kết quả của lần đầu. Tuy vậy, một API triển khai không đúng hợp đồng vẫn có thể gây hậu quả; `DELETE` cũng có thể trả status khác nhau giữa các lần. `POST` không mặc nhiên idempotent, nhưng một API thanh toán có thể hỗ trợ **`Idempotency-Key`** để cùng một ý định giao dịch được xử lý một lần theo quy định của nhà cung cấp.

Với lỗi tạm thời, retry có thể dùng *exponential backoff* cùng *jitter* (độ ngẫu nhiên nhỏ) để tránh nhiều client cùng gọi lại đúng một thời điểm. Ví dụ, hai lần chờ dự kiến 100 ms và 200 ms được biến thiên ngẫu nhiên và giới hạn bởi tổng deadline. Một request timeout 500 ms, ba lần gọi cùng hai khoảng chờ có thể tiêu tốn khoảng `3 × 500 + 100 + 200 = 1.800 ms`, chưa tính xử lý khác. Nếu tầng gateway, service và SDK đều tự retry ba lần, số lần thử ở tầng thấp có thể tăng tới `3 × 3 × 3 = 27` trong kịch bản xấu. Cần quyết định rõ **tầng nào chịu trách nhiệm retry**.

Không coi retry là giải pháp cho mọi lỗi: với lỗi xác thực, dữ liệu sai schema hoặc một phụ thuộc đang quá tải kéo dài, retry chỉ làm tình hình tệ hơn.

## 6. Giữ lỗi ở ranh giới tích hợp

HTTP client nên đóng vai trò một **adapter** giữa hợp đồng API bên ngoài và ngôn ngữ nghiệp vụ bên trong. Thay vì để mọi tầng ứng dụng tự đọc `statusCode` hay bắt lỗi kết nối, adapter phân loại kết quả theo nghĩa có thể hành động:

```text
Inventory API                         Tầng nghiệp vụ
200 + JSON hợp lệ          ────────>  Có thông tin tồn kho
404 (SKU không tồn tại)    ────────>  Không tìm thấy sản phẩm
429 / 503 / timeout        ────────>  Tồn kho tạm thời không khả dụng
200 + JSON sai hợp đồng    ────────>  Lỗi tích hợp cần theo dõi
```

Không nên âm thầm chuyển timeout thành `available = 0`: người dùng sẽ thấy “hết hàng” dù hệ thống thực tế không biết có hàng hay không. Tương tự, một lời gọi thanh toán thiếu phản hồi nên được gắn trạng thái `PENDING` hoặc `UNKNOWN` theo mô hình giao dịch và có đường đối soát phù hợp; không tự đổi thành `FAILED` hay `PAID` khi thiếu bằng chứng.

Để giảm lan truyền sự cố, tùy tải và kiến trúc có thể bổ sung:

- **Connection pooling / tái sử dụng client**: tránh tạo client và kết nối mới cho từng request, đồng thời cấu hình giới hạn kết nối phù hợp.
- **Bulkhead / giới hạn đồng thời**: không để hàng nghìn request đang chờ cùng một dịch vụ chiếm hết tài nguyên phục vụ những luồng khác.
- **Circuit breaker**: tạm ngừng thử gọi một phụ thuộc đang lỗi nặng, sau đó thăm dò phục hồi theo chính sách.
- **Rate limiting**: chủ động giữ lưu lượng trong giới hạn hợp đồng của nhà cung cấp.
- **Fallback có ý nghĩa nghiệp vụ**: ví dụ trả giá gần nhất có đánh dấu thời điểm và điều kiện cho phép; không sử dụng dữ liệu cũ cho khoản tiền phải thu nếu điều đó làm sai tính toán.

Các cơ chế này cần cấu hình theo endpoint và mức độ quan trọng của thao tác. Chẳng hạn, hiển thị gợi ý sản phẩm có thể chấp nhận thiếu dữ liệu bổ sung, còn bước thu tiền thường đòi hỏi kiểm soát và đối soát chặt chẽ.

## 7. Ví dụ tối thiểu với JDK `HttpClient`

JDK 11 trở lên cung cấp `java.net.http.HttpClient`. Đoạn ví dụ dưới dùng Java 17, tái sử dụng client, mã hóa tham số query, gửi header cần thiết và đặt hai loại timeout. Nó chủ ý trả `HttpResponse` cho tầng adapter phân loại theo hợp đồng API thay vì giả định `send()` tự ném exception khi nhận `4xx`/`5xx`.

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class InventoryHttpClient {
    // Tái sử dụng instance khi ứng dụng còn hoạt động.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public HttpResponse<String> getStock(String sku, String accessToken)
            throws IOException, InterruptedException {
        String encodedSku = URLEncoder.encode(sku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + encodedSku);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .GET()
                .build();

        try {
            return client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw ex;
        }
    }
}
```

Trong mã sử dụng thực tế, adapter cần thêm: ánh xạ status thành kết quả/lỗi nghiệp vụ; kiểm tra `Content-Type` và giải mã/kiểm tra schema JSON; phân loại `HttpTimeoutException` với các lỗi `IOException` khác khi hữu ích; đưa timeout vào **deadline toàn luồng**; áp dụng retry có giới hạn; và tránh ghi token vào log. Giá trị token phải đến từ cơ chế cấp phát và làm mới thông tin xác thực an toàn, không hardcode trong mã nguồn.

`send()` là lời gọi đồng bộ: luồng hiện tại chờ kết quả. JDK cũng có `sendAsync()` trả `CompletableFuture`. Trong hệ sinh thái Spring, `RestClient` thích hợp cho phong cách gọi đồng bộ, còn `WebClient` hỗ trợ mô hình phản ứng và luồng bất đồng bộ. Chọn theo kiến trúc ứng dụng và cách quản lý tài nguyên của hệ thống; không gọi `.block()` bừa bãi trên luồng event loop. Dù dùng thư viện nào, các câu hỏi về timeout, hợp đồng, retry, tính idempotent, xác thực và quan sát vẫn giữ nguyên.

## 8. Bảo mật và khả năng quan sát là một phần của lời gọi

HTTP client thường mang thông tin nhạy cảm và là nơi dễ chẩn đoán chậm trễ. Tối thiểu cần:

- Sử dụng HTTPS, xác minh chứng chỉ và hostname; quản lý token/chứng chỉ qua cấu hình bí mật có kiểm soát.
- Chỉ gửi `Authorization` tới đích được tin cậy; cẩn trọng với redirect và proxy. Giới hạn host/địa chỉ được gọi nếu URL có nguồn gốc từ người dùng hoặc dữ liệu bên ngoài.
- Ghi metric theo **dịch vụ đích, loại thao tác, nhóm status, độ trễ, số timeout và số retry**. Không gắn từng URI chứa mã khách hàng hay token vào nhãn metric vì sẽ làm tăng cardinality và lộ dữ liệu.
- Truyền trace/correlation ID theo chuẩn và quy ước của hệ thống, để có thể nối một yêu cầu người dùng với các request đi qua nhiều dịch vụ.
- Ghi log có cấu trúc với đích gọi, method, nhóm status, thời lượng, số lần thử và mã lỗi đã chuẩn hóa; che token, cookie, thông tin cá nhân và dữ liệu thanh toán.

Một biểu đồ tỷ lệ `5xx` đơn lẻ chưa đủ: nhiều request có thể đã timeout ở phía client mà không bao giờ nhận được status từ máy chủ. Cần đo riêng lỗi truyền thông, lỗi response và lỗi xác thực/hợp đồng dữ liệu. Đồng thời, một retry thành công vẫn nên được ghi nhận để nhận diện phụ thuộc đang suy giảm trước khi trở thành lỗi hiển thị cho người dùng.

## 9. Kiểm thử với mạng không bình thường

Chạy thử một request thành công không xác nhận client đã tin cậy. Có thể dùng mock HTTP server như WireMock, MockWebServer hoặc server kiểm thử nội bộ để chủ động tạo các phản hồi và độ trễ sau:

| Kịch bản | Điều cần khẳng định |
|---|---|
| `200` + JSON hợp lệ | Parse và ánh xạ đúng dữ liệu, đúng đơn vị, đúng trường bắt buộc |
| `204` hoặc body rỗng ngoài dự kiến | Không truy cập body như thể luôn có JSON |
| `400`, `401`, `403`, `404` | Ánh xạ đúng ý nghĩa, không retry vô hạn |
| `429` + `Retry-After` | Giới hạn lần thử và không vượt deadline; giảm nhịp gọi |
| `503` rồi `200` | Retry chỉ xảy ra khi chính sách cho phép, có backoff và đếm số lần gọi |
| Server chậm hơn timeout | Kết thúc có kiểm soát và giải phóng tài nguyên thích hợp |
| Đóng kết nối khi đang trả body | Không nhầm response chưa hoàn chỉnh với kết quả thành công |
| `200` + JSON lỗi hoặc thiếu trường | Phát hiện lỗi hợp đồng, không tự đưa giá trị mặc định gây sai nghiệp vụ |
| Timeout sau `POST` thanh toán | Không tạo giao dịch trùng; sử dụng khóa idempotency hoặc đối soát |
| Nhiều request đồng thời khi upstream chậm | Giới hạn được mức đồng thời, không làm cạn toàn bộ tài nguyên |

Không nhất thiết mỗi tình huống đều kiểm tra bằng unit test. Unit test phù hợp để xác nhận mapping và retry policy; integration test phù hợp với HTTP thực, cấu hình TLS, connection pool, cancellation và thời gian chờ. Khi test retry, nên kiểm soát đồng hồ/bộ lập lịch hoặc thời gian chờ để tránh bài test thất thường.

## 10. Tình huống thiết kế: dịch vụ tính phí giao hàng

Ứng dụng cần gọi `Shipping API` để báo phí giao hàng trước khi người mua xác nhận. Mục tiêu của màn hình là phản hồi trong 1 giây; dịch vụ vận chuyển đôi khi trả `503` và có lúc mất 2 giây.

Một thiết kế có thể bắt đầu với các quyết định sau:

1. **Xác định tính bắt buộc:** nếu chưa có phí giao hàng chính xác, màn hình có được hiển thị “đang tính phí” không, hay phải chặn xác nhận đơn? Điều này quyết định fallback.
2. **Phân bổ thời gian:** dành một phần của 1 giây cho kiểm tra nội bộ và render, đặt timeout của Shipping API trong ngân sách còn lại; không chờ 2 giây chỉ vì upstream đôi khi chậm.
3. **Quy định retry:** đây là truy vấn không làm thay đổi trạng thái, nên có thể thử lại một lần khi lỗi tạm thời nếu deadline còn đủ; không retry khi địa chỉ gửi sai (`400`).
4. **Giới hạn tải:** dùng client tái sử dụng, giới hạn số yêu cầu đồng thời, theo dõi `429` và `503` để tránh tạo thêm áp lực khi đối tác đang quá tải.
5. **Thể hiện đúng trạng thái:** nếu chưa xác định được phí, trả kết quả “chưa có báo giá” và cho phép tính lại theo quy tắc sản phẩm; tuyệt đối không coi timeout là `0 đồng`.
6. **Đo và kiểm thử:** ghi latency, timeout, số retry; chạy thử phản hồi chậm, body sai, mất kết nối và tải đồng thời.

Đổi bối cảnh từ “xem báo giá” sang “xác nhận thanh toán”, chính sách sẽ thay đổi: thời điểm tạo tác dụng phụ, khóa chống lặp, đối soát và trạng thái giao dịch chưa xác định trở thành yêu cầu hàng đầu. **Không tồn tại một cấu hình HTTP client duy nhất đúng cho mọi nghiệp vụ.**

## Ghi nhớ và tự kiểm tra

Một lời gọi dịch vụ bên ngoài là một phần của hệ thống phân tán: yêu cầu có thể thất bại, chậm, bị từ chối hoặc đã được xử lý nhưng phản hồi không đến nơi. Thiết kế HTTP client tốt bắt đầu từ **hợp đồng và ngữ nghĩa nghiệp vụ**, rồi mới chọn API thư viện. Trước khi đưa một tích hợp vào môi trường vận hành, hãy tự trả lời:

1. Những status/body nào là kết quả nghiệp vụ hợp lệ, những status nào là lỗi cần xử lý?
2. Nếu request bị timeout, có chắc upstream chưa thực hiện thao tác không? Nếu không, đối soát bằng gì?
3. Deadline của toàn luồng là bao nhiêu, và mỗi phụ thuộc được phép sử dụng bao lâu?
4. Có thể retry các trường hợp nào, tối đa mấy lần, và có tạo tác dụng phụ trùng lặp không?
5. Nếu upstream chậm hoặc ngừng hoạt động, ứng dụng giữ tài nguyên và thể hiện trạng thái với người dùng ra sao?
6. Log, metric, trace và các bài kiểm thử có đủ để phân biệt lỗi mạng, lỗi HTTP và lỗi hợp đồng dữ liệu không?

Các chủ đề tiếp theo về URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối và các API JDK/Spring sẽ cụ thể hóa các quyết định này thành mã có thể vận hành và kiểm thử.
