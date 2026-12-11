# Giới hạn của HttpURLConnection và cách chuyển sang java.net.http

**HttpURLConnection** là API HTTP lâu đời trong JDK. Nó vẫn hữu ích để duy trì hệ thống cũ hoặc thực hiện những lời gọi nhỏ, nhưng thiết kế dựa trên kết nối và luồng I/O khiến nhiều nhu cầu tích hợp hiện đại trở nên khó triển khai: HTTP/2, gọi bất đồng bộ, kiểm soát redirect, quản lý request/response và tái sử dụng chính sách gọi dịch vụ. Từ **Java 11**, package **java.net.http** cung cấp **HttpClient**, **HttpRequest** và **HttpResponse**, với API phù hợp hơn cho những tình huống này.

Bài thuộc chương **JDK HttpClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục đích là hiểu chính xác giới hạn của API cũ và chuyển đổi từng hành vi, từ URI, header và phương thức đến timeout, xác thực, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Di trú thành công nghĩa là **giữ đúng hợp đồng HTTP và nghiệp vụ**, đồng thời cải thiện khả năng vận hành; thay tên lớp đơn thuần chưa đủ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện những giới hạn thực tế của HttpURLConnection và các trường hợp chưa cần thay thế ngay.
2. Ánh xạ các thao tác cũ sang HttpClient, HttpRequest, HttpResponse và body handler của java.net.http.
3. Chuyển một hàm GET/POST có xử lý lỗi từ API cũ sang API mới mà không đánh mất thông tin status, header hoặc body.
4. Hiểu thay đổi về redirect, timeout, HTTP/2, cookie, proxy, TLS và async.
5. Lập kế hoạch di trú có kiểm thử tương thích, bảo đảm giải phóng tài nguyên và tránh gửi lặp giao dịch.

## 1. Hai mô hình tư duy khác nhau

### HttpURLConnection: cấu hình rồi thao tác trực tiếp với kết nối

Với API cũ, lập trình viên thường:

1. Tạo URL rồi gọi openConnection().
2. Ép sang HttpURLConnection và cấu hình method, header, timeout.
3. Nếu gửi body, gọi getOutputStream() để ghi.
4. Gọi getResponseCode(), lấy headers, getInputStream() hoặc getErrorStream().
5. Đọc và đóng stream, cuối cùng ngắt kết nối khi thích hợp.

~~~text
URL
 |
 v
openConnection() -> HttpURLConnection (mutable)
                      |
                      +-- setRequestMethod / setRequestProperty
                      +-- setConnectTimeout / setReadTimeout
                      +-- getOutputStream() [nếu gửi body]
                      |
                      v
                 getResponseCode()
                      |
                 headers + input/error stream
                      |
                      v
                 Đóng stream và xử lý kết nối
~~~

### java.net.http: mô tả request, dùng client thực thi, nhận response

~~~text
HttpClient.Builder ----> HttpClient (dùng chung)
                             |
HttpRequest.Builder ---> HttpRequest (mô tả lời gọi)
                             |
                             v
                      send() / sendAsync()
                             |
                       BodyHandler<T>
                             |
                             v
                       HttpResponse<T>
                   status + headers + body
~~~

**HttpClient** giữ cấu hình thường dùng chung giữa nhiều lời gọi; **HttpRequest** mô tả một request cụ thể; **HttpResponse<T>** giữ kết quả theo kiểu body mà ứng dụng chọn. Request được build trước lúc gửi nên không cần thao tác thêm với một đối tượng kết nối mutable khi đang xử lý response.

Không có **HttpResponse.Builder** công khai trong JDK: response được tạo sau khi HttpClient gửi request và nhận dữ liệu mạng.

## 2. Vì sao HttpURLConnection có thể gây khó khăn?

HttpURLConnection không tự động là một lựa chọn sai. Nó đã có nhiều cơ chế hữu ích: dùng HTTPS qua HttpsURLConnection, đặt connect/read timeout, gửi body, nhận headers, xử lý proxy và thường có cơ chế keep-alive của implementation. Tuy nhiên, các điểm sau thường làm code tích hợp khó mở rộng.

| Nhu cầu | HttpURLConnection | java.net.http.HttpClient |
| --- | --- | --- |
| Kiểu lập trình | Điều khiển một kết nối mutable qua nhiều thao tác | Build request bất biến rồi gửi qua client tái sử dụng |
| Thực thi bất đồng bộ | Không có API gửi HTTP async dựa trên Future; phải tự điều phối thread | sendAsync() trả CompletableFuture |
| HTTP/2 | API/implementation HttpURLConnection chuẩn không cung cấp hỗ trợ HTTP/2 | HTTP/2 được hỗ trợ, với khả năng hạ xuống HTTP/1.1 khi cần |
| Response 4xx/5xx | Cần xử lý getErrorStream() và ngoại lệ của getInputStream() | Response có status; status lỗi không tự thành IOException |
| PATCH và method mở rộng | setRequestMethod() chỉ hỗ trợ tập method giới hạn | method("PATCH", publisher) và các method phù hợp |
| Chọn cách nhận body | Đọc InputStream trực tiếp | BodyHandlers: String, byte[], file, stream, discard… |
| Timeout | connectTimeout và readTimeout theo giao tiếp stream | connectTimeout ở client, timeout ở request; streaming cần quản lý riêng |
| Redirect | Dựa trên cấu hình mặc định và instance; cần kiểm tra hành vi từng status | Chính sách Redirect.NEVER/NORMAL/ALWAYS |
| Client dùng chung | Không có một object HttpClient rõ ràng để chia sẻ chính sách | HttpClient có cấu hình dùng chung và quản lý tài nguyên nội bộ |
| API trả kết quả | Kết nối cung cấp status/header và stream có vòng đời cần kiểm soát | HttpResponse<T> gắn với BodyHandler được chọn |

**Cẩn thận với các khẳng định tuyệt đối.** HttpURLConnection không có nghĩa mỗi request đều phải tạo kết nối TCP mới, vì implementation có thể giữ kết nối để tái sử dụng. HttpClient cũng không đồng nghĩa mọi request chắc chắn chạy trên HTTP/2 hay mọi body đều an toàn để đọc vào RAM. Cả hai cần chính sách giới hạn và xử lý lỗi đúng.

## 3. Nhận diện mã legacy trước khi thay đổi

Xét ví dụ GET bằng HttpURLConnection:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

public final class LegacyCatalogClient {
    public String getProduct(long id) throws IOException {
        URL url = new URL("https://api.example.com/v1/products/" + id);
        HttpURLConnection connection =
                (HttpURLConnection) url.openConnection();

        try {
            connection.setRequestMethod("GET");
            connection.setRequestProperty("Accept", "application/json");
            connection.setConnectTimeout(3_000);
            connection.setReadTimeout(5_000);

            int status = connection.getResponseCode();
            InputStream responseStream =
                    status >= 400
                            ? connection.getErrorStream()
                            : connection.getInputStream();

            if (responseStream == null) {
                return "";
            }
            try (InputStream input = responseStream) {
                String body = new String(
                        input.readAllBytes(), StandardCharsets.UTF_8);
                if (status < 200 || status >= 300) {
                    throw new IOException("Catalog API HTTP " + status);
                }
                return body;
            }
        } finally {
            connection.disconnect();
        }
    }
}
~~~

Đoạn trên minh họa chính xác phong cách cũ nhưng **chưa phù hợp production**: readAllBytes() không giới hạn kích thước response; khi status 3xx hoặc một số phản hồi khác, cách lấy stream có thể cần nhánh riêng; chuyển cả dữ liệu text về UTF-8 phải phù hợp hợp đồng charset; và thông báo lỗi làm mất error body vốn có thể chứa mã lỗi API.

Một lỗi thường gặp trong mã cũ là chỉ gọi **getInputStream()** rồi bắt IOException chung: khi server trả 404/500, getInputStream() có thể ném IOException, trong khi **getErrorStream()** lại chứa nội dung lỗi có giá trị. Nếu code bỏ qua stream lỗi, client mất cả status lẫn mã lỗi nghiệp vụ. Ngoài ra getErrorStream() **có thể null**, không được giả định luôn có nội dung.

Trước khi di trú, hãy xác định behavior hiện tại thay vì dựa hoàn toàn vào ý định tác giả: hệ thống thực tế đang theo redirect hay không, có đọc body lỗi không, đang encode query ra sao, có mất header nhiều giá trị không và đang retry ở tầng nào.

## 4. Ánh xạ API từ cũ sang mới

| Mã dùng HttpURLConnection | Cách tương ứng trong java.net.http |
| --- | --- |
| new URL(url).openConnection() | Tạo HttpRequest bằng HttpRequest.newBuilder(uri) |
| setRequestMethod("GET") | HttpRequest.Builder.GET() |
| setRequestMethod("POST") + getOutputStream() | Builder.POST(BodyPublishers.ofString/ofByteArray/ofFile/…) |
| setRequestMethod("PATCH") | Builder.method("PATCH", BodyPublishers…) |
| setRequestProperty(name, value) | Builder.header(name, value) hoặc setHeader(name, value) |
| setConnectTimeout(milliseconds) | HttpClient.Builder.connectTimeout(Duration) |
| setReadTimeout(milliseconds) | Không có ánh xạ một-một; dùng request.timeout() và giới hạn đọc stream riêng |
| setInstanceFollowRedirects(boolean) | HttpClient.Builder.followRedirects(policy) |
| getResponseCode() | response.statusCode() |
| getHeaderField(name) | response.headers().firstValue(name) |
| getHeaderFields() | response.headers().map() |
| getInputStream()/getErrorStream() | BodyHandler phù hợp và kiểm tra response.statusCode() |
| Đọc InputStream thành String | BodyHandlers.ofString(charset) |
| Ghi toàn bộ response vào file | BodyHandlers.ofFile(path) |
| Không cần body | BodyHandlers.discarding() |
| Gọi trên thread tự tạo | sendAsync() với CompletableFuture (khi phù hợp) |

Đây là **bảng ánh xạ mục đích sử dụng**, không phải bảng thay thế ký tự từng dòng. Đặc biệt, readTimeout của HttpURLConnection và request timeout của HttpRequest khác nhau về phạm vi. Cần xác định SLA và thời điểm đọc body trước khi chọn timeout tương ứng.

## 5. Chuyển GET sang HttpClient

Đầu tiên, tạo một HttpClient dùng chung cho dịch vụ. Tái sử dụng client giúp thư viện có cơ hội tái sử dụng kết nối và chia sẻ chính sách.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
~~~

Tiếp theo, build request và gửi:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String contentType = response.headers()
        .firstValue("Content-Type").orElse("");

if (status == 200 && contentType.startsWith("application/json")) {
    System.out.println(response.body());
} else if (status == 204) {
    System.out.println("Thành công, không có nội dung");
} else {
    System.err.println("HTTP " + status);
}
~~~

**Khác biệt quan trọng:** send() trả **HttpResponse** ngay cả khi server trả 404 hoặc 503. Hãy tự phân loại HTTP status và quyết định có đọc body lỗi hay không. IOException và InterruptedException chỉ những vấn đề khác, chẳng hạn lỗi I/O, mạng hoặc thread bị ngắt.

Đoạn ví dụ ngắn dùng ofString() để làm rõ API. Khi response lớn hoặc không tin cậy, ưu tiên **ofInputStream()**, đếm byte thực tế và đóng stream trong try-with-resources.

### Phiên bản Java cần lưu ý

- **java.net.http** ổn định từ **JDK 11**; đây là baseline thích hợp cho ví dụ di trú trong bài.
- HttpClient hỗ trợ HTTP/1.1 và HTTP/2; việc ưu tiên HTTP/2 không bắt buộc server hỗ trợ.
- Các ví dụ dùng cú pháp Java 11, không dựa vào text block, record, switch expression hay các tính năng ngôn ngữ ra đời sau.
- API quản lý vòng đời HttpClient khác giữa các phiên bản JDK; chẳng hạn **close()** xuất hiện ở JDK mới hơn. Khi hỗ trợ Java 11, không mặc định dùng HttpClient trong try-with-resources.

## 6. Chuyển POST và cách gửi request body

Trong HttpURLConnection, POST thường xuất hiện dưới dạng:

~~~java
HttpURLConnection connection = (HttpURLConnection) url.openConnection();
connection.setRequestMethod("POST");
connection.setDoOutput(true);
connection.setRequestProperty("Content-Type", "application/json");

byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
try (java.io.OutputStream out = connection.getOutputStream()) {
    out.write(bytes);
}
int status = connection.getResponseCode();
~~~

Ở đây, code phải quản lý việc mở OutputStream và ghi dữ liệu. Với java.net.http, **BodyPublisher** mô tả cách phát byte request:

~~~java
String json = "{\"sku\":\"KB-01\",\"quantity\":2}";

HttpRequest createOrder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/orders"))
        .timeout(Duration.ofSeconds(8))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response = client.send(
        createOrder,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

if (response.statusCode() == 201) {
    String location =
            response.headers().firstValue("Location").orElse("");
    System.out.println("Tài nguyên mới: " + location);
}
~~~

BodyPublisher **không tự chuyển một DTO thành JSON**. Bạn vẫn cần dùng JSON mapper thích hợp, đặt Content-Type đúng và kiểm tra contract của endpoint. Khi dữ liệu lớn, cân nhắc BodyPublishers.ofFile() hoặc ofInputStream() với supplier cung cấp stream hợp lệ.

**Không tự retry POST tạo đơn chỉ vì send() ném timeout.** Server có thể đã nhận body và tạo tài nguyên trước khi kết nối bị ngắt. Nếu API hỗ trợ Idempotency-Key hoặc mã yêu cầu nghiệp vụ để đối soát, hãy dùng đúng hợp đồng đó; nếu không, cần giải quyết trạng thái trước khi gửi lại.

### PATCH: khác biệt hữu ích khi di trú

HttpURLConnection.setRequestMethod() truyền thống chỉ nhận các method phổ biến theo tập cố định và không hỗ trợ PATCH chuẩn theo cách thông thường. Với HttpRequest:

~~~java
String patch = "{\"displayName\":\"An\"}";
HttpRequest updateProfile = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/profiles/42"))
        .header("Content-Type", "application/merge-patch+json")
        .header("If-Match", "\"revision-7\"")
        .method("PATCH", HttpRequest.BodyPublishers.ofString(
                patch, StandardCharsets.UTF_8))
        .build();
~~~

Với JSON Merge Patch, media type **application/merge-patch+json** phải phù hợp API phía server. If-Match giúp server từ chối cập nhật khi phiên bản cũ không còn phù hợp, thường bằng HTTP 412. PATCH không mặc định idempotent; điều đó phụ thuộc nội dung thao tác và hợp đồng API.

## 7. Khác biệt lớn nhất khi xử lý status và error body

Hãy xét response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Invalid order","status":422}
~~~

Với HttpURLConnection, ứng dụng có thể phải:

~~~java
int status = connection.getResponseCode();
InputStream bodyStream =
        status >= 400
                ? connection.getErrorStream()
                : connection.getInputStream();
~~~

Với HttpClient, không cần chọn một stream khác vì HTTP status:

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String body = response.body();
String type = response.headers()
        .firstValue("Content-Type").orElse("");

if (status >= 400) {
    // Phân loại lỗi theo status, sau đó parse error body nếu đúng media type.
    System.err.println("Lỗi HTTP: " + status + ", type=" + type);
}
~~~

Nhờ đó, cùng một API đọc body có thể dùng cho cả response thành công và response lỗi. Tuy nhiên, **body lỗi vẫn có thể rỗng hoặc không đúng JSON**: proxy hoặc gateway đôi khi trả HTML. Một client vững chắc phải giữ status và headers ngay cả khi parse body lỗi thất bại.

### Phân biệt HTTP status với exception

| Sự kiện | HttpURLConnection | HttpClient |
| --- | --- | --- |
| 404/500 từ server | getResponseCode() có status; getInputStream() có thể ném, cần getErrorStream() | send() trả HttpResponse với status tương ứng |
| DNS không tìm thấy host | IOException, thường là UnknownHostException | IOException hoặc subtype tương ứng |
| TLS certificate sai | IOException liên quan TLS | IOException liên quan TLS |
| Connect timeout | Exception I/O khi không kết nối đúng hạn | HttpConnectTimeoutException (subtype của HttpTimeoutException) |
| Lỗi trong lúc đọc stream | IOException từ InputStream | IOException khi đọc body stream hoặc trong send tùy BodyHandler |
| Thread bị interrupt | Trải nghiệm phụ thuộc thao tác blocking | send() có thể ném InterruptedException |

Không đổi mọi exception thành status 500 giả; điều đó làm sai nguồn gốc lỗi và gây khó khăn cho retry/quan sát. Hãy giữ các nhóm **HTTP error**, **transport error**, **timeout**, **body decoding error** tách biệt.

## 8. Timeout: không ánh xạ readTimeout thành request.timeout một cách máy móc

HttpURLConnection thường có:

~~~java
connection.setConnectTimeout(3_000);
connection.setReadTimeout(5_000);
~~~

- **Connect timeout**: giới hạn thời gian kết nối; 0 có nghĩa vô hạn theo API cũ.
- **Read timeout**: giới hạn thời gian chờ một lần đọc dữ liệu từ InputStream; về bản chất đây là giới hạn khoảng chờ khi đọc, không phải tổng thời gian cho toàn bộ request.

java.net.http cung cấp:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
~~~

**HttpClient.Builder.connectTimeout** áp dụng khi cần thiết lập kết nối mới. Nếu pool có kết nối sẵn, bước này có thể không diễn ra. **HttpRequest.Builder.timeout** giới hạn việc nhận response theo ngữ nghĩa HttpClient; nó không phải bản sao chính xác của readTimeout cũ và không tự bao trùm mọi xử lý sau đó, nhất là ứng dụng tự đọc InputStream trả bởi ofInputStream().

Ví dụ, một API streaming trả response headers ngay rồi mỗi 4 giây phát một dòng:

- Legacy readTimeout 5 giây có thể cho phép luồng tiếp tục miễn là các lần đọc không chờ quá 5 giây.
- Một deadline tổng 5 giây sẽ cắt toàn bộ thao tác dù dữ liệu vẫn đang đến.
- Với HttpClient streaming, cần **chính sách timeout/deadline tại tầng tiêu thụ stream**, phù hợp yêu cầu nghiệp vụ và transport. Đừng chỉ đặt request.timeout rồi cho rằng mọi InputStream sẽ bị ngắt đúng hạn theo deadline đó.

Nếu tác vụ tổng phải hoàn thành trong 10 giây, ngân sách này phải bao trùm gọi HTTP, parse, các lần retry và thời gian backoff. Một lệnh có ba retry, mỗi lần 10 giây, không thể được coi là tuân thủ SLA 10 giây.

## 9. Redirect: kiểm tra thay đổi mặc định

Đây là điểm dễ tạo thay đổi hành vi ngầm khi di trú.

- HttpURLConnection có cơ chế tự theo redirect theo cấu hình mặc định/instance; mã cũ có thể đang hưởng cấu hình đó mà không ghi rõ.
- **HttpClient mặc định Redirect.NEVER** nếu không chỉ định policy.
- HttpClient cung cấp **NEVER**, **NORMAL** và **ALWAYS**; NORMAL không chuyển hướng từ HTTPS sang HTTP.

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();
~~~

Tuy nhiên, không nên bật theo redirect chỉ để mô phỏng mã cũ mà chưa kiểm tra:

| Status | Điều cần xem lại |
| --- | --- |
| 301/302 | Một số client có thể đổi POST thành GET vì lý do tương thích lịch sử |
| 303 | Chuyển hướng đến resource khác, thường truy cập bằng GET |
| 307/308 | Giữ method và body khi gửi lại tới Location |
| Redirect sang host khác | Header Authorization/cookie và chính sách host cần được bảo vệ |
| Redirect từ HTTPS sang HTTP | Rủi ro giảm mức bảo vệ kết nối; NORMAL tránh trường hợp này |

Giới hạn số redirect theo policy và hợp đồng API; tránh redirect tới địa chỉ mạng nội bộ khi URI/Location có thể chịu ảnh hưởng từ dữ liệu không tin cậy. Nếu request tạo giao dịch hoặc body chỉ có thể đọc một lần, cần xác định có thể phát lại an toàn trước khi cho phép chuyển hướng.

## 10. Từ luồng đồng bộ sang CompletableFuture

HttpURLConnection không cung cấp một API HTTP async chuẩn dựa trên CompletableFuture. Thông thường ứng dụng cũ phải tự tạo thread hoặc đặt lời gọi blocking vào executor. HttpClient có **sendAsync()**:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

java.util.concurrent.CompletableFuture<String> result =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApply(response -> {
                  if (response.statusCode() != 200) {
                      throw new IllegalStateException(
                              "HTTP " + response.statusCode());
                  }
                  return response.body();
              });

// Nối tiếp các bước xử lý hoặc trả future cho tầng gọi.
result.whenComplete((body, error) -> {
    if (error != null) {
        System.err.println("Lỗi khi gọi catalog API");
    } else {
        System.out.println("Đã nhận " + body.length() + " ký tự");
    }
});
~~~

Đừng dùng **join()** ngay sau sendAsync() trong mọi trường hợp chỉ để tạo cảm giác ứng dụng đã bất đồng bộ: join() lại chặn thread gọi. Kết hợp CompletionStage bằng thenApply, thenCompose, handle và các API tương ứng khi cần nhiều thao tác không đồng bộ.

**Gọi bất đồng bộ không làm server trả lời nhanh hơn**; lợi ích chính là không giữ thread của caller trong lúc đợi I/O. Future có thể kết thúc exceptional, thường kèm CompletionException bao bọc nguyên nhân. Khi triển khai callback, tránh log exception thô chứa thông tin nhạy cảm và tránh bỏ qua lỗi.

### Hủy tác vụ và tính nhất quán

Hủy CompletableFuture có thể yêu cầu HttpClient hủy trao đổi, nhưng **không chứng minh** server chưa thực hiện request. Với lệnh thanh toán hoặc tạo đơn, không tự gửi lại do future bị cancel hoặc hết timeout. Cần cơ chế idempotency do server cung cấp hoặc thao tác đối soát trạng thái.

## 11. Xử lý response stream và giải phóng kết nối

Trong mã HttpURLConnection, lập trình viên đã quen phải đóng InputStream. Quy tắc này **vẫn còn nguyên** khi chọn BodyHandlers.ofInputStream() của HttpClient.

~~~java
HttpResponse<java.io.InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

try (java.io.InputStream stream = response.body()) {
    if (response.statusCode() == 200) {
        byte[] firstBytes = stream.readNBytes(1_024);
        System.out.println("Đã đọc " + firstBytes.length + " byte");
    }
}
~~~

Khi dùng **ofString()** hoặc **ofByteArray()**, body đã được gom thành dữ liệu trong bộ nhớ trước khi send() trả kết quả. Khi dùng **ofInputStream()** hoặc **ofLines()**, ứng dụng phải hoàn tất việc đọc hoặc đóng stream; nếu chỉ đọc một phần rồi bỏ dở, transport có thể phải hủy stream hoặc bỏ kết nối khỏi pool.

Với **ofFile(path)**, BodyHandler ghi body vào file, phù hợp tải dữ liệu lớn nhưng cần giới hạn dung lượng, chọn đường dẫn an toàn và dọn file tạm khi lỗi. Với **discarding()**, ứng dụng có thể lấy status và headers mà không giữ body trong bộ nhớ.

**Phân biệt giải phóng body và đóng client:** HttpClient thường là tài nguyên dùng chung; không cần tạo rồi đóng một client sau mỗi request. Khi ứng dụng kết thúc, chính sách đóng HttpClient phụ thuộc phiên bản JDK và cách quản lý vòng đời trong ứng dụng. Không gọi close() trên mỗi request để thay thế thao tác đóng InputStream.

## 12. Cookie, proxy, xác thực và TLS sau di trú

Các tính năng này đều tồn tại trong thế giới HttpURLConnection nhưng API cấu hình và phạm vi chia sẻ khác nhau.

| Nhu cầu | Legacy | java.net.http |
| --- | --- | --- |
| Bearer token | setRequestProperty("Authorization", "Bearer ...") | HttpRequest.Builder.header("Authorization", "Bearer ...") |
| Basic/Digest challenge | Authenticator/configuration liên quan JVM hoặc connection | HttpClient.Builder.authenticator(...) |
| Cookie | CookieHandler, CookieManager hoặc header thủ công | HttpClient.Builder.cookieHandler(...) |
| Proxy | URL.openConnection(proxy) hoặc ProxySelector | HttpClient.Builder.proxy(ProxySelector) |
| TLS | HttpsURLConnection và SSLSocketFactory liên quan | HttpClient.Builder.sslContext(SSLContext) |
| Tên miền và URI | URL và URLConnection | URI và HttpRequest |

Ví dụ cookie store theo một client:

~~~java
java.net.CookieManager cookies = new java.net.CookieManager(
        null,
        java.net.CookiePolicy.ACCEPT_ORIGINAL_SERVER
);

HttpClient clientWithCookies = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .build();
~~~

Điều này giúp xác định phạm vi cookie của client rõ ràng hơn so với một cookie handler toàn cục. Tuy vậy, CookieManager phải được cấu hình theo ranh giới tin cậy và tính chất nghiệp vụ; không chia sẻ cookie giữa nhiều tài khoản hoặc dịch vụ chỉ vì chúng dùng chung process.

Với Bearer, Authenticator không phải công cụ làm mới OAuth2 token; hãy lấy token hợp lệ từ lớp xác thực rồi gắn vào **request**. Không log Authorization, Cookie, Set-Cookie hoặc thông tin cá nhân từ query và body.

Việc di trú không phải lý do để tắt hostname verification hoặc tin mọi certificate. Giữ TLS trust chain và cấu hình SSLContext đúng. Nếu môi trường cũ dùng proxy nội bộ, kiểm thử lại cả CONNECT tunneling, chứng thư, redirect và xác thực proxy trước khi chuyển traffic thật.

## 13. Chuyển URI và header mà không tạo lỗi mới

Hai API nhận kiểu địa chỉ khác nhau: HttpURLConnection thường đi từ **URL**, còn HttpRequest nhận **URI**. Không nên chuyển URI bằng cách nối mọi tham số vào một String khi đầu vào do người dùng cung cấp.

~~~java
String userInput = "sạc USB-C & phụ kiện";

// Không nên: chuỗi chứa dấu cách và & chưa mã hóa.
String unsafeUri = "https://api.example.com/v1/search?q=" + userInput;
~~~

Dùng URI builder phân biệt **path segment**, **query parameter** và scheme/host, hoặc hàm percent-encode theo đúng từng thành phần. URLEncoder phục vụ dạng form-urlencoded (dấu cách thành dấu +), không phải hàm mã hóa toàn bộ URL tùy ý.

**Header** có điểm dễ nhầm khi chuyển:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products"))
        .header("Accept", "application/json")
        .setHeader("X-Request-ID", "req-abc")
        .GET()
        .build();
~~~

- header(name, value) thêm một giá trị; cùng tên header có thể có nhiều giá trị.
- setHeader(name, value) thay các giá trị đã có bằng giá trị mới.
- Không tự gắn các header cấp truyền tải như Content-Length hoặc Host nếu HTTP stack đang quản lý.
- Header trong response có thể lặp lại; ví dụ Set-Cookie không được gộp tùy tiện thành một chuỗi dấu phẩy.

Nếu chuyển từ URL.openConnection() sang HttpRequest.newBuilder(URI), kiểm tra lại percent-encoding, slash cuối path, query trùng lặp, port mặc định và cách xử lý fragment. Đừng đặt token trong query vì URL có thể xuất hiện trong log và hệ thống giám sát.

## 14. Chuyển từng phần thay vì thay hàng loạt

Khi một ứng dụng có nhiều tích hợp, kế hoạch di trú nên tách **behavior** ra khỏi code:

1. **Lập danh sách endpoint** đang dùng HttpURLConnection: host, method, schema, kiểu xác thực, size của request/response, timeout và cách xử lý lỗi.
2. **Ghi nhận hành vi thực tế**: mặc định redirect, cookie, proxy, encoding, cách đặt header, response lỗi và retry hiện tại.
3. **Định nghĩa hợp đồng ổn định** cho tầng gọi: trả DTO hoặc một kết quả tích hợp có status, metadata cần thiết và nhóm lỗi.
4. **Đưa HttpClient vào qua dependency injection** hoặc một cấu hình dùng chung theo dịch vụ; bảo đảm HTTP stack được tái sử dụng.
5. **Di trú một endpoint có rủi ro thấp trước**, ví dụ GET truy vấn thông tin, và kiểm thử cùng bộ tình huống trước/sau.
6. **Chuyển các thao tác ghi** (POST/PUT/PATCH/DELETE) sau khi xác nhận idempotency, timeout và cơ chế đối soát.
7. **Theo dõi metrics**: tỷ lệ lỗi theo status, kết nối mới, thời gian chờ, timeout, số lượt retry và tài nguyên memory.
8. **Triển khai từng bước và có rollback** nếu được hệ thống hỗ trợ; không gộp thay đổi HTTP stack với thay đổi hợp đồng nghiệp vụ.

Một interface ứng dụng đơn giản có thể giúp chuyển implementation mà không đổi caller:

~~~java
public interface CatalogGateway {
    ProductData getProduct(long productId) throws CatalogGatewayException;
}
~~~

**ProductData** và **CatalogGatewayException** là kiểu do ứng dụng định nghĩa. Một implementation có thể dùng HttpURLConnection, implementation khác dùng HttpClient, cùng trả kết quả nghiệp vụ và nhóm lỗi theo hợp đồng của interface. Khi xác nhận implementation mới tương thích, loại bỏ đường code cũ để tránh duy trì hai chính sách gọi API khác nhau vô thời hạn.

## 15. Bảng kiểm thử tương thích trước và sau di trú

Đừng chỉ kiểm tra 200 OK. Một client production thường gặp nhiều trường hợp xấu hơn:

| Tình huống mô phỏng | Điều cần xác minh |
| --- | --- |
| 200 trả JSON hợp lệ | Đúng URI, method, Accept, Content-Type, DTO |
| 201 kèm Location | Giữ địa chỉ tài nguyên mới |
| 204/304/HEAD | Không cố parse JSON từ body rỗng |
| 400/404/422 với application/problem+json | Không làm mất status và mã lỗi API |
| 500 trả HTML hoặc body rỗng | Không giả định error body luôn là JSON |
| 301/302 và 307/308 | Chính sách redirect, method, body, host và credential |
| 429 hoặc 503 có Retry-After | Chỉ retry theo ngữ nghĩa, deadline và backoff phù hợp |
| Server trả body lớn không có Content-Length | Không gom vô hạn vào heap |
| Server ngắt giữa lúc trả body | Báo lỗi body không hoàn chỉnh, đóng stream |
| DNS sai / TCP refused / TLS certificate không hợp lệ | Phân biệt lỗi transport và HTTP status |
| Kết nối chậm, response header chậm, body chậm | Timeout đúng theo từng giai đoạn |
| POST được xử lý nhưng mất response | Không tạo giao dịch trùng khi retry |
| Header có nhiều Set-Cookie | Không làm mất hoặc gộp sai giá trị |
| Nhiều request đồng thời | Không cạn kết nối/thread, body được giải phóng |
| SendAsync bị cancel | Không rò rỉ tài nguyên, không tự retry giao dịch |
| HTTP/2 không được server hỗ trợ | Fallback hoạt động, không giả định cố định protocol |

Mock HTTP server hoặc proxy mô phỏng mạng là cách hữu ích để tạo lỗi có kiểm soát. Với mỗi tình huống, xác minh cả **kết quả trả cho caller** và **metadata vận hành**: status/nhóm lỗi, độ trễ, request ID, số lượt thử, việc giải phóng body.

### Tình huống thực tế: thanh toán có timeout

Hệ thống cũ gửi POST /payments bằng HttpURLConnection. getInputStream() bị lỗi do kết nối bị cắt, nhưng server đã ghi nhận thanh toán. Nếu di trú sang HttpClient rồi thêm retry tự động không kiểm soát, rủi ro thanh toán trùng vẫn tồn tại và có thể tăng.

Thiết kế an toàn hơn:

- Phát hành một **idempotency key** duy nhất cho một giao dịch logic nếu phía server có hỗ trợ.
- Gửi key cùng POST theo hợp đồng API và lưu mapping tới giao dịch nghiệp vụ.
- Nếu timeout trước response, tra cứu trạng thái hoặc retry **theo hợp đồng chống trùng** thay vì kết luận thất bại.
- Tôn trọng tổng deadline, giới hạn số lượt thử và giữ đủ request ID để đối soát.

Việc đổi thư viện HTTP chỉ cải thiện công cụ thực thi; tính nhất quán của nghiệp vụ phải được thiết kế độc lập với thư viện.

## 16. Checklist di trú dành cho reviewer

- [ ] Ứng dụng chạy tối thiểu trên Java 11 và đã kiểm tra API tương thích phiên bản JDK thực tế?
- [ ] HttpClient được tạo một lần hoặc theo tập cấu hình hợp lý, có chủ sở hữu vòng đời?
- [ ] URI và query đã được mã hóa theo từng thành phần, hạn chế SSRF nếu đầu vào không tin cậy?
- [ ] Method, Content-Type, Accept, Authorization và body bytes không thay đổi ngoài ý định?
- [ ] Header nhiều giá trị vẫn được xử lý đúng, token/cookie không bị ghi log?
- [ ] Chỉ rõ redirect policy thay vì phụ thuộc mặc định khác nhau giữa hai API?
- [ ] Phân biệt response 4xx/5xx với IOException, timeout và lỗi parse body?
- [ ] Thay getInputStream/getErrorStream bằng BodyHandler và chính sách đọc body phù hợp?
- [ ] Body lớn hoặc streaming có giới hạn byte/thời gian, stream được đóng cả khi lỗi?
- [ ] Connect timeout và request timeout được chọn theo SLA; có deadline tổng cho retry?
- [ ] Không thêm retry nguy hiểm cho POST/PATCH hoặc request body không phát lại được?
- [ ] Cookie, proxy, TLS trust và cơ chế xác thực được cấu hình ở phạm vi đúng?
- [ ] Có test mạng bất thường, tải đồng thời, HTTP/2 fallback và quản lý kết nối?
- [ ] Log/metrics giữ status, request ID, thời lượng, loại lỗi nhưng che dữ liệu nhạy cảm?

## 17. Câu hỏi tự kiểm tra

1. Vì sao HttpURLConnection vẫn có thể tái sử dụng TCP connection dù không có đối tượng HttpClient dùng chung?
2. Nếu mã cũ gọi getInputStream() và bị IOException với HTTP 404, cần đọc thông tin lỗi từ đâu?
3. Trong java.net.http, server trả 503 có khiến client.send() tự ném IOException không?
4. Vì sao không nên thay setReadTimeout(5_000) trực tiếp bằng request.timeout(Duration.ofSeconds(5)) mà không phân tích cách xử lý body?
5. HttpClient.Builder.version(HTTP_2) có bảo đảm mọi request được gửi qua HTTP/2 không?
6. Khi chuyển POST sang BodyPublishers.ofString(), ai chịu trách nhiệm serialize DTO thành JSON và đặt Content-Type?
7. Điểm nào làm PATCH thuận tiện hơn khi chuyển từ HttpURLConnection sang HttpRequest.Builder?
8. Nếu nhận HttpResponse<InputStream>, cần làm gì sau khi đọc xong hoặc quyết định không đọc body?
9. Khi migrate, vì sao phải kiểm thử redirect dù code nghiệp vụ không trực tiếp gọi Location?
10. Một thanh toán bị timeout sau khi gửi request: có nên tự động gửi lại mà không kiểm tra trạng thái không?

**Đáp án gợi ý:** (1) Implementation cũ có cơ chế keep-alive riêng. (2) getResponseCode() và getErrorStream(), lưu ý error stream có thể null. (3) Không; 503 là HTTP response hợp lệ. (4) Read timeout theo thao tác đọc khác request timeout/deadline và cách streaming hoạt động. (5) Không, còn phụ thuộc server, proxy và thương lượng protocol. (6) Lớp ứng dụng/JSON mapper; BodyPublisher chỉ phát bytes. (7) API method(name, publisher) hỗ trợ method tùy chọn. (8) Đọc/đóng stream trong try-with-resources để giải phóng tài nguyên. (9) Mặc định redirect khác nhau, method và credential có thể bị ảnh hưởng. (10) Không; cần idempotency hoặc đối soát.

## Tài liệu chuẩn để tra cứu

- [Java SE 11 — HttpURLConnection](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/HttpURLConnection.html): phương thức, header, timeout, response code, error stream.
- [Java SE 11 — java.net.http package](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/module-summary.html): HTTP Client chuẩn từ JDK 11.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): send, sendAsync, cấu hình và tái sử dụng client.
- [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): builder, method, header và body publisher.
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, body và các body handler.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa method, status, redirect, header và điều kiện request.

Di trú từ HttpURLConnection sang java.net.http đem lại API tách bạch hơn, hỗ trợ gửi bất đồng bộ và HTTP/2, đồng thời cho phép chọn cách nhận body rõ ràng. Giá trị lớn nhất đạt được khi các thay đổi về timeout, redirect, lỗi, tài nguyên và retry được kiểm thử theo hợp đồng thực tế của dịch vụ.
