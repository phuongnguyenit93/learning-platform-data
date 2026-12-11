# Tạo request với method, headers và BodyPublisher

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu là thiết kế HTTP client đáng tin cậy cho ứng dụng tích hợp dịch vụ: tạo đúng URI, method, header, body; lựa chọn timeout, xác thực và xử lý response/lỗi; đồng thời có thể quan sát và kiểm thử khi mạng bất thường. Khi dùng thư viện `java.net.http` của JDK, phần quan trọng nhất ở phía **request** là phối hợp ba thứ: **`HttpRequest.Builder`**, **HTTP method và headers**, và **`HttpRequest.BodyPublisher`**.

Bài thuộc chương **JDK HttpClient** và đi sâu vào cách tạo request bằng Java 17+. Các ví dụ dùng host `api.partner.example` chỉ để minh họa; muốn chạy thực tế cần thay bằng dịch vụ hoặc test server mà bạn kiểm soát.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Tạo `HttpRequest` với `GET`, `POST`, `PUT`, `DELETE`, `HEAD` và method tùy chỉnh như `PATCH`.
2. Phân biệt `header()`, `headers()`, `setHeader()`; dùng đúng `Accept`, `Content-Type`, `Authorization` và các header nghiệp vụ.
3. Chọn `BodyPublishers.noBody()`, `ofString()`, `ofByteArray()`, `ofFile()`, `ofInputStream()` hoặc `fromPublisher()` theo loại payload và cách dùng bộ nhớ.
4. Phân biệt **giá trị Java**, **serialization**, **body bytes** và **HTTP framing**; tránh gửi JSON giả hoặc tính sai độ dài.
5. Biết vì sao một body stream có thể không phát lại được khi redirect, xác thực lại hoặc retry.
6. Tái sử dụng `HttpClient`, tạo request riêng cho từng lời gọi, đặt timeout phù hợp và phân loại HTTP status với lỗi network.
7. Kiểm thử request thực tế tại server: method, URI, raw body, header, charset và số lần request được gửi.

## 2. Mô hình: client, request và publisher đảm nhận những gì?

Ba đối tượng thường gặp trong JDK:

| Thành phần | Trách nhiệm | Cách tạo hoặc sử dụng |
| --- | --- | --- |
| **`HttpClient`** | Thực hiện HTTP exchange; quản lý cơ chế mạng, kết nối, proxy, TLS, redirect và ưu tiên HTTP version theo cấu hình | `HttpClient.newBuilder().build()`; gọi `send()` hoặc `sendAsync()` |
| **`HttpRequest`** | Mô tả một yêu cầu: URI, method, headers, body publisher, request timeout, HTTP version preference | `HttpRequest.newBuilder(uri)...build()` |
| **`HttpRequest.BodyPublisher`** | Cung cấp **bytes của request body** khi transport cần gửi; có thể phát theo luồng | Các factory trong `HttpRequest.BodyPublishers` |

~~~mermaid
flowchart LR
    A["Dữ liệu ứng dụng: DTO, String, file"] --> B["Serializer / chuyển thành bytes"]
    B --> C["BodyPublisher"]
    D["URI + method + headers + timeout"] --> E["HttpRequest.Builder"]
    C --> E
    E --> F["HttpRequest đã build"]
    F --> G["HttpClient.send / sendAsync"]
    G --> H["TCP/TLS + HTTP/1.1 hoặc HTTP/2"]
    H --> I["Dịch vụ từ xa"]
~~~

`HttpRequest.Builder` là **đối tượng mutable trong lúc xây dựng**, còn `HttpRequest` sau `build()` biểu diễn metadata của request không thay đổi qua các setter. Điều đó **không đảm bảo dữ liệu nguồn bên ngoài bất biến**: một publisher đọc file hoặc stream có thể thấy dữ liệu đã thay đổi giữa lúc build và lúc gửi. Vì vậy cần kiểm soát thời điểm tạo body và vòng đời nguồn dữ liệu.

Một request **không tự gửi đi** khi gọi `build()`. Chỉ khi truyền request cho `HttpClient.send(...)` hay `sendAsync(...)` thì HTTP exchange mới được thực hiện.

## 3. Những method của HttpRequest.Builder

Ví dụ cơ bản:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

`GET()`, `POST(publisher)`, `PUT(publisher)`, `DELETE()` là các phương thức tiện ích của builder. Với method không có tiện ích trực tiếp, dùng `method(String method, BodyPublisher publisher)`.

### 3.1. Bảng chọn method

| Method | Ý nghĩa thường gặp | Cách tạo trong JDK | Lưu ý về body và retry |
| --- | --- | --- | --- |
| **GET** | Truy xuất tài nguyên | `.GET()` | Thông thường không có body; thao tác safe và idempotent theo ngữ nghĩa HTTP |
| **HEAD** | Lấy response headers, không cần response body | `.method("HEAD", BodyPublishers.noBody())` | Server không gửi response body; thường dùng kiểm tra metadata |
| **POST** | Gửi dữ liệu để tạo/thực hiện xử lý | `.POST(publisher)` | Có thể tạo side effect; không mặc nhiên an toàn để retry |
| **PUT** | Thay thế/cập nhật tài nguyên theo URI theo hợp đồng | `.PUT(publisher)` | Idempotent theo ngữ nghĩa HTTP; body cần đúng representation |
| **PATCH** | Cập nhật một phần theo patch document | `.method("PATCH", publisher)` | Không mặc nhiên idempotent; cần media type patch phù hợp |
| **DELETE** | Yêu cầu xóa tài nguyên | `.DELETE()` | Idempotent theo ngữ nghĩa, nhưng status/body của những lần gọi khác nhau có thể khác |

**Safe** nghĩa là method có ngữ nghĩa chỉ đọc; **idempotent** nghĩa là nhiều yêu cầu tương đương có cùng hiệu ứng mong muốn ở phía server như gửi một lần. Đặc tính idempotent không hứa rằng response/status giống hệt qua các lần gọi.

HTTP không gán semantics chung cho body của `GET` hay `DELETE`. JDK cho phép sử dụng `method("GET", publisher)` hoặc `method("DELETE", publisher)`, nhưng nhiều server/proxy từ chối hoặc hiểu khác nhau; chỉ dùng nếu **hợp đồng cụ thể** định nghĩa rõ và đường truyền đã được kiểm thử. Khi làm mới tài nguyên, không lạm dụng GET có body để thay cho POST.

### 3.2. Tạo PUT, PATCH, DELETE và HEAD

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

// Giả sử json đã được JSON serializer tạo đúng cú pháp.
String json = "{\"status\":\"PAID\"}";

HttpRequest put = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .header("Content-Type", "application/json")
        .PUT(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpRequest patch = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .header("Content-Type", "application/merge-patch+json")
        .method("PATCH", HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpRequest delete = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .DELETE()
        .build();

HttpRequest head = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();
~~~

Ở đây `application/merge-patch+json` mang semantics riêng của JSON Merge Patch; **không đồng nghĩa** với `application/json-patch+json` (JSON Patch) hoặc mọi kiểu PATCH khác. Body phải khớp media type và hợp đồng server.

### 3.3. Method là một phần của hợp đồng, không chỉ là nhãn

- `GET` phải phục vụ truy xuất; nếu gọi GET lại làm thay đổi dữ liệu, đó là hành vi không phù hợp ngữ nghĩa chuẩn HTTP và gây rủi ro cho cache/prefetch/retry.
- `POST` có thể tạo tài nguyên, bắt đầu một job hoặc gọi action; giá trị trả về không đồng nghĩa đã idempotent.
- `PUT` idempotent ở ý nghĩa **hiệu ứng mong muốn** khi lặp cùng request; nhưng server vẫn có thể ghi log hoặc tính metric cho từng lần.
- `PATCH` có thể được thiết kế idempotent trong một số hợp đồng, ví dụ gán trường thành giá trị cố định, nhưng không thể giả định điều này cho mọi patch.
- `DELETE` idempotent về hiệu ứng tài nguyên bị xóa; một lần trả 204, lần sau trả 404 vẫn có thể phù hợp.

Method cũng ảnh hưởng tới **redirect**: 301/302 có thể chuyển POST thành GET theo chính sách client; 303 thường hướng đến GET; 307/308 yêu cầu giữ method/body khi follow. Khi dùng body một lần, redirect 307/308 có thể không phát lại được.

## 4. Headers: đặt đúng thông tin trước khi gửi

Header cho biết metadata của request: response type mong muốn, body type, thông tin xác thực, điều kiện request và correlation ID.

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders"))
        .header("Accept", "application/json")
        .header("X-Correlation-Id", "req-7f12")
        .header("Authorization", "Bearer " + accessToken)
        .GET()
        .build();
~~~

Biến `accessToken` phải đến từ credential provider phù hợp và đã được kiểm tra. Không hardcode token thật hoặc in toàn bộ headers vào log, vì `Authorization` có thể chứa bí mật.

### 4.1. `header()`, `setHeader()` và `headers()` khác nhau

~~~java
HttpRequest.Builder builder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders"));

builder.header("Accept", "application/json");
builder.header("Accept", "application/problem+json");

// setHeader thay thế những giá trị hiện có của cùng tên header.
builder.setHeader("Accept", "application/json");

// headers nhận từng cặp tên/giá trị; số lượng chuỗi phải chẵn.
builder.headers(
        "X-Correlation-Id", "req-7f12",
        "X-Client-Name", "order-service");

HttpRequest request = builder.GET().build();
~~~

| API | Hành vi | Khi nên dùng |
| --- | --- | --- |
| `header(name, value)` | **Thêm** một giá trị header | Header cho phép nhiều giá trị hoặc khi muốn bổ sung theo chủ đích |
| `setHeader(name, value)` | **Thay thế** các giá trị hiện có cùng tên | Cần một giá trị hiệu lực rõ ràng, như `Content-Type` hoặc `Authorization` |
| `headers(name1, value1, ...)` | Thêm nhiều cặp header | Gom nhóm cặp metadata khi tạo builder |
| `request.headers()` | Đọc `HttpHeaders` của request đã build | Debug/test metadata, phải che bí mật khi log |

Tên header HTTP không phân biệt hoa/thường theo quy tắc giao thức. Các header khác nhau có quy tắc kết hợp nhiều giá trị khác nhau; **không coi mọi header trùng tên là một danh sách tự do**. Đặc biệt, để tránh nhập nhằng xác thực hoặc body type, nên đặt `Authorization` và `Content-Type` chỉ với giá trị dự kiến.

JDK kiểm tra cú pháp tên/giá trị header và giới hạn một số header **do HTTP client/transport tự quản lý**. Ví dụ, không nên tự ép `Host`, `Content-Length`, `Connection` hoặc `Transfer-Encoding`: có thể bị từ chối hoặc gây xung đột giao thức. Tập header bị hạn chế và chi tiết xử lý tùy phiên bản JDK; xây request theo API được cung cấp thay vì cố vượt hạn chế.

### 4.2. `Content-Type` và `Accept` không đồng nghĩa

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
~~~

- **`Content-Type`** mô tả **body gửi đi**. Nếu gửi JSON bytes, dùng `application/json` theo hợp đồng. Nếu gửi PDF bytes, dùng `application/pdf`.
- **`Accept`** mô tả **kiểu response mong muốn**. Có thể yêu cầu JSON trong khi body là PDF, hoặc ngược lại.
- **`Content-Encoding`** cho biết body có được nén theo representation coding nào, ví dụ gzip; không tự thêm nếu chưa nén bytes.
- **`Accept-Encoding`** nói về representation encodings mà client có thể nhận từ server; không có nghĩa request body đã được nén.
- **`Content-Length`** được tính theo **byte**, không phải `String.length()`; nên để transport quyết định framing.

Với `GET()` hoặc `DELETE()` không có body, đừng tự thêm `Content-Type: application/json` nếu hợp đồng không đòi hỏi. `Accept: application/json` vẫn hợp lý khi muốn nhận response JSON.

### 4.3. Các header thường gặp theo tình huống

| Nhu cầu | Header / API | Cảnh báo |
| --- | --- | --- |
| Mong nhận JSON | `Accept: application/json` | Chỉ nêu mong muốn, không đảm bảo server trả JSON |
| Gửi JSON | `Content-Type: application/json` | Phải serialize body đúng JSON UTF-8 |
| Xác thực bằng token | `Authorization: Bearer ...` | Chọn đúng scope/origin; không log bí mật |
| Theo dõi request | `X-Correlation-Id` hoặc `traceparent` theo chuẩn hệ thống | Không dùng ID người dùng tùy ý để phá cấu trúc log/metrics |
| Chống tạo trùng cho thao tác POST | `Idempotency-Key` (nếu API hỗ trợ) | Key phải được dùng lại đúng phạm vi qua các lần thử |
| Chỉ lấy khi ETag phù hợp | `If-None-Match` hoặc `If-Match` tùy mục đích | `304`, `412` có semantics riêng |
| Yêu cầu server xác nhận sớm trước upload | `HttpRequest.Builder.expectContinue(true)` | Phụ thuộc server và thường áp dụng `100-continue`; không thay thế validation |

Ví dụ bật Expect/Continue khi upload lớn:

~~~java
HttpRequest upload = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/upload"))
        .expectContinue(true)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(
                java.nio.file.Path.of("data.bin")))
        .build();
~~~

`expectContinue(true)` cho phép client sử dụng cơ chế `100 Continue` để chờ tín hiệu server trước khi gửi body trong tình huống hỗ trợ. Server vẫn có thể có cách phản hồi khác; cơ chế này có thể tăng một lượt trao đổi và **không bảo đảm** tránh mọi upload thừa. Không tự thêm `Expect` theo cách mâu thuẫn với builder.

## 5. BodyPublisher cung cấp bytes như thế nào?

`BodyPublisher` là giao diện gắn với `Flow.Publisher<ByteBuffer>`, dùng cơ chế reactive streams của Java để cung cấp các buffer bytes khi HTTP transport yêu cầu. JDK cung cấp các factory trong `HttpRequest.BodyPublishers`:

| Factory | Nguồn body | Thích hợp với | Lưu ý |
| --- | --- | --- | --- |
| `noBody()` | Không có body | GET/DELETE/HEAD hoặc request không cần nội dung | Độ dài body là 0 |
| `ofString(String)` | Chuỗi Java, mặc định UTF-8 | JSON đã serialize hoặc plain text nhỏ | Xác nhận chuỗi đúng media type; có overload nhận `Charset` |
| `ofByteArray(byte[])` | Byte array | JSON bytes, protobuf nhỏ, hash/checksum đã tính | Có thể tăng bộ nhớ; tránh sửa nguồn dữ liệu đang dùng |
| `ofByteArray(bytes, offset, length)` | Một phần byte array | Gửi slice của dữ liệu | Kiểm tra offset/length đúng biên |
| `ofFile(Path)` | File trên đĩa | Upload file binary hoặc text có sẵn | File phải còn tồn tại, ổn định và đọc được khi gửi |
| `ofInputStream(Supplier<? extends InputStream>)` | Stream do supplier mở | Body lớn, nguồn stream tạo theo yêu cầu | Supplier cần tạo **stream mới** khi transport yêu cầu |
| `fromPublisher(Flow.Publisher<? extends ByteBuffer>)` | Publisher tạo byte buffers | Tích hợp pipeline streaming custom | Chịu trách nhiệm framing/nguồn dữ liệu/backpressure |
| `fromPublisher(publisher, contentLength)` | Publisher với byte length đã biết | Nguồn streaming biết chính xác độ dài | Khai độ dài sai có thể làm exchange lỗi |

Ngoài ra, các phiên bản JDK hiện đại có `BodyPublishers.concat(...)` để nối các publishers, hữu ích trong các tình huống body gồm nhiều phần. Việc tự xây multipart từ nhiều publisher vẫn phải tôn trọng boundary, CRLF, part headers và replay semantics; khi làm multipart phức tạp, ưu tiên một encoder đã kiểm thử.

**`BodyPublisher` không phải `BodyHandler`.** `BodyPublisher` phát bytes cho **request**, trong khi `HttpResponse.BodyHandlers` chỉ định cách **nhận/giải mã response**. Ví dụ:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"CA-PHE\"}"))
        .build();

// BodyPublisher: phát bytes request.
// BodyHandler: chọn cách nhận response.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

### 5.1. Độ dài biết trước và không biết trước

`BodyPublisher.contentLength()` trả độ dài byte dự kiến, hoặc `-1` khi không biết trước. Ví dụ publisher từ byte array thường có độ dài xác định; publisher từ stream có thể không biết độ dài.

Cách truyền thực tế phụ thuộc HTTP protocol:

- Với **HTTP/1.1**, transport có thể dùng `Content-Length` hoặc framing dạng `Transfer-Encoding: chunked` nếu phù hợp.
- Với **HTTP/2**, dữ liệu được gửi dưới dạng các DATA frames theo ngữ nghĩa giao thức; không được áp dụng header transfer encoding của HTTP/1.1 một cách tùy tiện.
- **Không tự tính `Content-Length` từ số ký tự Unicode** hoặc ghi đè giá trị transport đang xác định.

Một request body dài hơn/chưa bằng con số `contentLength` do publisher tự công bố có thể bị từ chối hoặc làm hỏng trao đổi. Chỉ dùng overload xác định độ dài khi thực sự biết **số byte sẽ phát ra**.

## 6. Thực hành 1: GET với query và headers

Một lời gọi GET thường có URI gồm path/query và không có body:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class GetOrdersExample {
    public static void main(String[] args) throws Exception {
        String keyword = "cà phê & trà";

        // Chỉ mã hóa GIÁ TRỊ query, không mã hóa cả URL/path.
        String encodedKeyword = URLEncoder.encode(
                keyword, StandardCharsets.UTF_8)
                .replace("+", "%20");

        URI uri = URI.create(
                "https://api.partner.example/v1/orders"
                        + "?page=1&size=20&keyword=" + encodedKeyword);

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Method: " + request.method()); // GET
        System.out.println("URI: " + request.uri());
        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~

`URLEncoder` được thiết kế cho dữ liệu biểu mẫu `application/x-www-form-urlencoded` và có quy tắc đổi khoảng trắng thành `+`. Ví dụ này thay `+` thành `%20` để có biểu diễn query giá trị dễ dự đoán, nhưng **không dùng `URLEncoder` để encode toàn bộ URI hoặc một path segment bất kỳ**. Trong ứng dụng có query/path phức tạp, hãy dùng URI builder theo thành phần và kiểm tra giá trị trên wire, đặc biệt với ký tự `/`, `%`, `&`, dấu `+` và Unicode.

Dữ liệu input cần được kiểm tra **trước khi tạo URI**: ví dụ `page >= 1`, `size <= 100`, keyword có giới hạn độ dài. Encoding chỉ giúp giữ nguyên cấu trúc URI, **không chứng minh input hợp lệ hoặc caller có quyền truy cập tài nguyên**.

## 7. Thực hành 2: POST JSON từ DTO

JDK HttpClient **không kèm JSON serializer cấp cao** như một phần của API `java.net.http`. Vì vậy, cần tự serialize DTO thành JSON bytes (ví dụ bằng Jackson) rồi gắn `BodyPublisher` phù hợp.

Ví dụ sau giả định dự án có Jackson `jackson-databind`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class PostOrderExample {
    record OrderDraft(String sku, int quantity, String note) {}

    // Có thể tái sử dụng sau khi cấu hình xong.
    private static final ObjectMapper JSON = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        OrderDraft draft = new OrderDraft(
                "CA-PHE", 2, "Cà phê sữa, không đường");

        // Jackson tạo JSON UTF-8 bytes, escape JSON đúng cú pháp.
        byte[] payload = JSON.writeValueAsBytes(draft);

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://api.partner.example/v1/orders"))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("Idempotency-Key", "order-42-request-1")
                .timeout(Duration.ofSeconds(8))
                .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 201) {
            System.out.println("Đã tạo đơn hàng");
        } else if (response.statusCode() >= 400) {
            // Không log raw body nếu có thông tin nhạy cảm.
            throw new IllegalStateException(
                    "Đối tác trả HTTP " + response.statusCode());
        }
    }
}
~~~

Điểm cần hiểu:

1. `OrderDraft` là **đối tượng Java**; `JSON.writeValueAsBytes(...)` mới tạo **JSON bytes**. Gọi `draft.toString()` rồi gắn `Content-Type: application/json` thường cho body không đúng chuẩn.
2. `BodyPublishers.ofByteArray(payload)` cung cấp đúng bytes, nhưng cần cân nhắc tiêu thụ RAM nếu payload lớn.
3. Header `Idempotency-Key` chỉ có tác dụng khi đối tác **định nghĩa và triển khai** cơ chế chống trùng tương ứng; tự thêm header không biến POST thành idempotent.
4. `send(...)` vẫn có thể trả `HttpResponse` chứa status 400/404/500. Nó **không tự ném exception vì HTTP status thuộc nhóm lỗi**.
5. `BodyHandlers.ofString()` nhận body response dưới dạng text, không tự biến JSON thành `OrderResponse`; muốn có DTO, phải deserialize phù hợp và kiểm tra media type/schema.

**Tránh tự nối JSON**:

~~~java
// Không an toàn với dấu ngoặc kép, backslash, newline, ...
String wrong = "{\"note\":\"" + userNote + "\"}";
~~~

Serializer xử lý escaping, kiểu số, boolean, null và ký tự Unicode theo cấu hình. Một kiểu `String` ở Java không tự khẳng định dữ liệu có cú pháp JSON hợp lệ.

## 8. Thực hành 3: Text, binary và file upload

### 8.1. Text với charset rõ ràng

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String note = "Cà phê sữa\nKhông đường";

HttpRequest textRequest = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/notes"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                note, StandardCharsets.UTF_8))
        .build();
~~~

UTF-8 có thể dùng nhiều bytes cho một ký tự; ví dụ `"cà phê"` có 6 UTF-16 code units nhưng 8 bytes UTF-8. Không tự đặt `Content-Length: 6`. Với XML, CSV, text hoặc dữ liệu có chữ ký, cần thống nhất charset, BOM và line endings theo hợp đồng.

### 8.2. Gửi dữ liệu nhị phân bằng byte array

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

byte[] data = Files.readAllBytes(Path.of("small-image.png"));

HttpRequest binaryRequest = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/images"))
        .header("Content-Type", "image/png")
        .POST(HttpRequest.BodyPublishers.ofByteArray(data))
        .build();
~~~

`Files.readAllBytes` phù hợp với file nhỏ có giới hạn. Không nên đọc file rất lớn thành một mảng byte rồi giữ trong RAM nếu có phương thức streaming. Tuyệt đối tránh `new String(bytes, UTF_8)` để xử lý file nhị phân vì bước decode có thể làm mất dữ liệu.

### 8.3. File publisher phù hợp hơn cho file lớn

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Path;

Path pdf = Path.of("reports", "monthly.pdf");

HttpRequest fileRequest = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/reports"))
        .header("Content-Type", "application/pdf")
        .timeout(java.time.Duration.ofSeconds(30))
        .POST(HttpRequest.BodyPublishers.ofFile(pdf))
        .build();
~~~

`BodyPublishers.ofFile(pdf)` lấy dữ liệu từ file qua cơ chế mà HTTP client quản lý; không yêu cầu ứng dụng chủ động tạo một mảng bytes toàn bộ nội dung. Về mặt thực thi, file phải tồn tại, đọc được và **ổn định trong suốt quá trình gửi**. Nếu file biến đổi giữa các lần gửi, body có thể khác nhau dù `HttpRequest` đã được build trước đó. Đoạn mã đặt trong method có xử lý/khai báo exception từ thao tác tạo publisher.

**Lưu ý multipart:** `ofFile()` gửi **body là bytes file thô**. Nó **không tự tạo** `multipart/form-data` với `boundary`, `Content-Disposition` và các part. Nếu API đòi multipart, phải dùng multipart encoder phù hợp; gắn header `multipart/form-data` lên `ofFile()` không đủ.

## 9. Thực hành 4: BodyPublishers.ofInputStream và khả năng gửi lại

Với nguồn stream mà ứng dụng muốn tạo khi transport thực sự cần gửi body:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("exports", "large-data.bin");

HttpRequest streamed = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/imports"))
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                // Mỗi lần được yêu cầu, mở một stream MỚI từ đầu.
                return Files.newInputStream(file);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        }))
        .build();
~~~

**Tại sao phải dùng supplier tạo stream mới?** HTTP client có thể cần tạo lại lần phát body khi xác thực, redirect hoặc thực hiện cơ chế khác mà implementation cho phép. Nếu supplier trả **cùng một `InputStream` đã đọc**, lần phát tiếp theo có thể là body rỗng hoặc thiếu dữ liệu.

Một ví dụ **không nên dùng**:

~~~java
// Sai: mọi lần gọi supplier đều trả cùng một stream một lần.
InputStream input = Files.newInputStream(file);
var publisher = HttpRequest.BodyPublishers.ofInputStream(() -> input);
~~~

Ngoài khả năng replay, cần quan tâm:

- Stream có thể lỗi sau khi đã gửi một phần bytes; phía server có thể đã xử lý phần dữ liệu nhận được.
- Nếu nguồn file thay đổi giữa các lần mở, body lần sau không còn tương đương lần trước.
- Không phải publisher nào cũng phát lại được, đặc biệt nguồn live stream hoặc publisher phụ thuộc trạng thái.
- Với POST có side effect, **replayable body không đồng nghĩa retry an toàn**; vẫn cần idempotency hoặc kiểm tra trạng thái nghiệp vụ.
- Khi hủy request hoặc timeout, phải kiểm tra vận hành thực tế về đóng tài nguyên, backpressure và xử lý lỗi; không giả định một publisher tự viết luôn quản lý lifecycle đúng.

### 9.1. Publisher tùy chỉnh từ Flow.Publisher

Khi có sẵn `Flow.Publisher<ByteBuffer>`, bạn có thể dùng:

~~~java
import java.nio.ByteBuffer;
import java.util.concurrent.Flow;
import java.net.http.HttpRequest;

Flow.Publisher<ByteBuffer> byteSource = obtainByteSource();

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.fromPublisher(byteSource);

// Hoặc khi BIẾT CHÍNH XÁC số bytes được phát:
// HttpRequest.BodyPublishers.fromPublisher(byteSource, byteLength);
~~~

`obtainByteSource()` trong ví dụ là hàm của ứng dụng, không phải API của JDK. Source phải tuân thủ hợp đồng `Flow.Publisher`: tôn trọng nhu cầu (demand), gửi `ByteBuffer` còn đọc được, kết thúc/hủy đúng cách và báo lỗi đúng protocol. Nếu truyền content length, số bytes thực phát phải khớp chính xác. Đây là phần nâng cao; khi chỉ cần gửi `String` hoặc file, nên chọn publisher có sẵn để giảm lỗi.

## 10. Timeout và Expect/Continue khi tạo request

JDK phân biệt cấu hình ở **client** và ở **request**:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .version(HttpClient.Version.HTTP_2)
        .GET()
        .build();
~~~

- `client.connectTimeout(...)` áp dụng khi cần thiết lập kết nối mới; **không giới hạn toàn bộ thời gian đọc body, chờ pool và retry nghiệp vụ**.
- `request.timeout(...)` áp dụng timeout cho request theo semantics của JDK; cần kiểm chứng tác động với upload/streaming và phiên bản đang dùng.
- `request.version(...)` là **HTTP version preference** cho request; client/server/proxy/TLS ALPN quyết định version thực tế. Muốn biết version đã dùng, đọc `response.version()`.
- `followRedirects(NEVER)` giúp ứng dụng tự nhìn thấy response 3xx; khi bật follow, các hop có thể thay method, body, origin hoặc yêu cầu phát lại body.
- Nếu có retry/backoff nhiều lần, phải đặt **deadline cho cả thao tác nghiệp vụ**, không suy rằng request timeout tự giới hạn tất cả các lần thử.

Không tạo `HttpClient` mới cho mỗi request. Một `HttpClient` có thể được tái sử dụng qua nhiều exchange và quản lý kết nối hiệu quả hơn; nên quản lý vòng đời client/pool theo phạm vi ứng dụng.

## 11. Chẩn đoán method, headers và BodyPublisher từ request

Một `HttpRequest` đã build cung cấp metadata hữu ích:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Accept", "application/json")
        .GET()
        .build();

System.out.println("Method: " + request.method());
System.out.println("URI: " + request.uri());
System.out.println("Timeout: " + request.timeout());
System.out.println("Headers: " + request.headers().map().keySet());
System.out.println("Has body: " + request.bodyPublisher().isPresent());
~~~

**Nhưng `HttpRequest` không chứa bản sao body bytes đã phát ra**. Nếu muốn chứng minh payload đến server chính xác, cần bắt **request trên wire** bằng test HTTP server hoặc quan sát tại upstream. Đọc `bodyPublisher().isPresent()` chỉ cho biết có publisher hay không, không kiểm chứng body content.

Không log nguyên `request.headers().map()` khi chứa `Authorization`, `Cookie` hoặc header độc quyền. Với URI có query token hay dữ liệu cá nhân, cũng nên ghi **URI template** hoặc bản đã che thông tin nhạy cảm.

## 12. send và sendAsync không thay đổi ngữ nghĩa request

Cùng một `HttpRequest` có thể được gửi đồng bộ:

~~~java
HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());
~~~

hoặc bất đồng bộ:

~~~java
CompletableFuture<HttpResponse<byte[]>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofByteArray());
~~~

Khác biệt ở **cách nhận kết quả và quản lý concurrency**, không phải ý nghĩa method, media type hay body. `sendAsync` trả `CompletableFuture`; ứng dụng cần xử lý hoàn thành, exception, hủy và timeout theo workflow. Body source phải an toàn khi nhiều request chạy song song; đừng phát lại một stream chỉ dùng một lần từ nhiều lời gọi `sendAsync`.

Các nhóm kết quả cần phân biệt:

| Tình huống | Điều gì xảy ra | Cách xử lý |
| --- | --- | --- |
| Server trả `201 Created` | `HttpResponse` thành công với status | Parse body/status theo hợp đồng |
| Server trả `400 Bad Request` hoặc `415 Unsupported Media Type` | **Vẫn có HttpResponse** | Sửa method/header/JSON/charset; không retry y nguyên |
| Server trả `401/403` | Có phản hồi HTTP xác thực/quyền | Cập nhật credential hoặc quyền theo chính sách; tránh log bí mật |
| Server trả `429/503` | Có response chỉ quá tải/tạm lỗi | Cân nhắc `Retry-After`, idempotency, backoff và deadline |
| DNS/TCP/TLS lỗi | Không nhận được HTTP response hợp lệ | Xử lý exception I/O, ghi nhận pha lỗi |
| Request timeout | Exception timeout từ HTTP client | Không suy ra server chưa xử lý body |
| Redirect `307/308` | Có thể cần phát lại method/body ở URI mới | Kiểm tra policy, đích và khả năng replay |

Đặc biệt, với `InterruptedException` trong luồng đồng bộ, nên phục hồi interrupt flag nếu bắt exception để xử lý:

~~~java
try {
    return client.send(request, HttpResponse.BodyHandlers.ofString());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw e;
}
~~~

Đoạn này là một phần thân method giả định có khai báo `throws IOException, InterruptedException` hoặc xử lý riêng các lỗi checked. Với `sendAsync`, exception thường được chuyển qua `CompletionException`/`ExecutionException` tùy cách chờ future; cần đọc root cause để phân loại. **HTTP status 500 không tự biến thành `IOException`**.

## 13. Kiểm tra request qua HTTP test server thật

Để kiểm chứng đúng method/header/body, nên chạy với server cục bộ ghi nhận raw HTTP request. Mock `HttpRequest.Builder` hoặc kiểm tra mỗi chuỗi JSON trước khi gửi **không đủ** để chứng minh body cuối cùng khớp `Content-Type`.

Ví dụ JUnit 5, JDK `HttpServer` và Java 17+ (JDK có module `jdk.httpserver`; khi dùng module system hãy khai báo `requires jdk.httpserver;`). Test này xác minh POST thực và dữ liệu body ở phía server:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class JdkRequestTest {
    @Test
    void sendsCorrectMethodHeadersAndUtf8Body() throws Exception {
        AtomicReference<String> receivedMethod = new AtomicReference<>();
        AtomicReference<String> receivedType = new AtomicReference<>();
        AtomicReference<byte[]> receivedBody = new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/orders", exchange -> {
            receivedMethod.set(exchange.getRequestMethod());
            receivedType.set(exchange.getRequestHeaders()
                    .getFirst("Content-Type"));
            receivedBody.set(exchange.getRequestBody().readAllBytes());

            byte[] reply = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(201, reply.length);
            try (var out = exchange.getResponseBody()) {
                out.write(reply);
            }
        });
        server.start();

        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/orders");

            String json = "{\"note\":\"Cà phê sữa\"}";
            byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofByteArray(bytes))
                    .build();

            HttpResponse<String> response = HttpClient.newHttpClient()
                    .send(request, HttpResponse.BodyHandlers.ofString());

            assertEquals(201, response.statusCode());
            assertEquals("POST", receivedMethod.get());
            assertEquals("application/json", receivedType.get());
            assertArrayEquals(bytes, receivedBody.get());
        } finally {
            server.stop(0);
        }
    }
}
~~~

Bài test chứng minh **đúng bytes ở phía server thử nghiệm**. Nó chưa chứng minh JSON schema/DTO hợp lệ, timeout hay retry; cần bổ sung test tương ứng khi thiết kế ứng dụng thật.

### 13.1. Ma trận kiểm thử nên có

| Bài thử | Input/cấu hình | Điều cần xác minh |
| --- | --- | --- |
| GET không có body | `.GET()`, Accept JSON | Server nhận GET, body rỗng |
| POST JSON tiếng Việt | DTO chứa dấu và emoji | Server nhận JSON UTF-8 đúng cú pháp và Content-Type |
| PUT và PATCH | Các body có media type khác nhau | Method và Content-Type đúng, server parse được body |
| DELETE không body | `.DELETE()` | Không có body ngầm hoặc Content-Type ngoài hợp đồng |
| Header trùng | `header()` hai lần rồi `setHeader()` | `setHeader()` thay thế đúng |
| Header không hợp lệ | Header chứa ký tự xuống dòng hoặc tên sai | Builder từ chối đầu vào không hợp lệ |
| File publisher | File PDF/PNG mẫu | SHA-256 phía server bằng file gốc |
| Body stream một lần | InputStream trả cùng instance | Thấy rõ rủi ro replay; thay bằng supplier mở stream mới |
| Payload lớn | Body vượt giới hạn nghiệp vụ | Hệ thống xử lý có giới hạn, không OOM |
| Server trả 400/415 | JSON sai hoặc media type sai | `send()` trả HttpResponse có status; không retry mù |
| Server ngắt kết nối giữa body | Cắt socket khi đang upload | Lỗi I/O có kiểm soát; không giả định chưa có side effect |
| Redirect 307/308 | POST body cần gửi lại | Body có thể replay hoặc báo lỗi có kiểm soát |
| Timeout | Server chờ lâu, hoặc kết nối chậm | Phân biệt request timeout, connect timeout và tổng deadline |

## 14. Những sai lầm thường gặp

**“Đặt `Content-Type: application/json` là đủ để body thành JSON.”** Sai. Header chỉ mô tả body; cần serializer tạo JSON hợp lệ.

**“POST có body phải dùng `.method("POST", ...)`.”** JDK đã có `.POST(publisher)`; `.method(...)` dành cho method tùy chỉnh như PATCH hoặc khi cần kiểm soát cụ thể.

**“`header()` ghi đè giá trị cũ.”** Sai. `header()` thêm giá trị; `setHeader()` thay thế những giá trị cùng tên.

**“Có thể ép `Content-Length` bằng `String.length()`.”** Sai. HTTP truyền bytes; UTF-8 có ký tự nhiều byte và framing do HTTP transport quản lý.

**“`ofInputStream(() -> oneStream)` chắc chắn an toàn khi redirect.”** Không. Một stream đã đọc không tự quay về đầu; supplier phải tạo được nguồn dữ liệu mới nếu cần replay.

**“Đã build `HttpRequest` thì file nguồn không thể đổi.”** Sai. Request metadata bất biến không làm file/stream bên ngoài bất biến.

**“`sendAsync` tự xử lý retry và giúp POST idempotent.”** Sai. Nó điều phối bất đồng bộ; chính sách retry và idempotency phải được thiết kế riêng.

**“Thấy status 500 thì JDK tự ném `IOException`.”** Sai. Một HTTP response 500 là phản hồi đã nhận; exception I/O liên quan lỗi truyền tải, không đồng nghĩa status 5xx.

**“Tạo một HttpClient mới cho từng request là an toàn nhất.”** Không. Tái sử dụng client giúp sử dụng tài nguyên kết nối hiệu quả; chỉ tạo nhiều client khi thực sự cần khác cấu hình hoặc vòng đời.

## 15. Bài thực hành tổng hợp

Giả sử cần triển khai client cho API đối tác với các endpoint:

1. `GET /v1/orders/{id}`: URI có path ID được kiểm tra, `Accept: application/json`, request timeout 5 giây.
2. `POST /v1/orders`: nhận DTO `OrderDraft`, serialize thành JSON UTF-8, `Content-Type: application/json`, dùng `Idempotency-Key` theo hợp đồng.
3. `PATCH /v1/orders/{id}`: dùng `.method("PATCH", publisher)` với `application/merge-patch+json`.
4. `POST /v1/reports`: upload file PDF bằng `BodyPublishers.ofFile()` hoặc supplier mở stream mới; không đọc file như `String`.
5. Viết test server ghi method, URI, Content-Type, raw body bytes và số lần request gửi. Test HTTP 201, 400, 415, redirect 307 và kết nối bị cắt giữa upload.

**Câu hỏi tự kiểm tra**

**Câu 1.** `BodyPublisher` và `BodyHandler` khác nhau thế nào?  
**Đáp án:** Publisher tạo bytes **gửi đi trong request**; handler quyết định cách **nhận response body**.

**Câu 2.** `header("Accept", "application/json")` gọi hai lần có giống `setHeader(...)` không?  
**Đáp án:** Không. `header()` thêm giá trị; `setHeader()` thay thế những giá trị hiện có cùng tên.

**Câu 3.** Có thể dùng `BodyPublishers.ofString(fileContent)` để upload PNG không?  
**Đáp án:** Không nên. PNG là bytes nhị phân; chuyển thành String có thể làm hỏng nội dung. Dùng `ofFile()` hoặc `ofByteArray()`.

**Câu 4.** Khi server trả 415, có nên retry y nguyên POST không?  
**Đáp án:** Không. 415 thường chỉ media type request không được hỗ trợ; kiểm tra `Content-Type` và cách serialize body.

**Câu 5.** Vì sao body replayable vẫn không đủ để tự động retry POST thanh toán?  
**Đáp án:** Server có thể đã xử lý request đầu dù client không nhận response. Cần idempotency key hoặc cơ chế xác minh trạng thái, cùng retry budget và deadline.

> **Ghi nhớ:** `HttpRequest.Builder` quyết định **URI, method, headers và chính sách của request**; `BodyPublisher` cung cấp **body bytes**; `HttpClient` thực hiện **trao đổi mạng**. Tạo request tin cậy nghĩa là kiểm tra hợp đồng, serialize đúng dữ liệu, đặt header đúng ý nghĩa, quản lý khả năng phát lại body và kiểm thử request thực tế ở phía server.
