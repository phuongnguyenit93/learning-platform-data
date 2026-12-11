# HttpClient, HttpRequest, HttpResponse và builder tương ứng

Trong Java hiện đại, gói **java.net.http** cung cấp HTTP client chuẩn của JDK, có mặt từ Java 11. Ba đối tượng cốt lõi là **HttpClient**, **HttpRequest** và **HttpResponse**. Muốn thiết kế một client tin cậy cho ứng dụng tích hợp dịch vụ, cần hiểu đối tượng nào giữ cấu hình chung, đối tượng nào biểu diễn một lời gọi và đối tượng nào biểu diễn kết quả. Việc phân chia đúng giúp kiểm soát timeout, xác thực, header, chuyển đổi body và quản lý kết nối.

Bài học thuộc chương **JDK HttpClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, tập trung vào cách tạo và phối hợp các đối tượng bằng API chuẩn của JDK. Các nguyên tắc này cũng là nền tảng để đối chiếu với Spring RestClient và WebClient khi triển khai HTTP client có xử lý lỗi, retry, quan sát và kiểm thử sự cố mạng.

Sau bài này, bạn sẽ có thể:

- Phân biệt vai trò và vòng đời của HttpClient, HttpRequest, HttpResponse.
- Cấu hình một HttpClient bằng HttpClient.Builder và tái sử dụng client giữa nhiều request.
- Tạo request có URI, method, headers, body và timeout bằng HttpRequest.Builder.
- Gửi request đồng bộ với send() hoặc bất đồng bộ với sendAsync().
- Đọc status code, headers, body và chọn BodyHandler tương ứng với cách dùng dữ liệu.
- Biết vì sao JDK không có HttpResponse.Builder công khai và biết cách xử lý lỗi, stream, thời gian chờ một cách chính xác.

## 1. Ba đối tượng phối hợp như thế nào?

Một lời gọi HTTP điển hình:

~~~text
                 CẤU HÌNH DÙNG CHUNG
          HttpClient.Builder -> HttpClient
                                  |
                                  | send(request, bodyHandler)
                                  | hoặc sendAsync(...)
                                  v
THIẾT KẾ MỘT REQUEST          THỰC THI              KẾT QUẢ
HttpRequest.Builder  ->  HttpRequest  ---------->  HttpResponse<T>
 (URI/method/header)   (đã build)                (status, headers,
  (body/timeout)                                    body kiểu T)
~~~

| Đối tượng | Chức năng | Cách tạo | Phạm vi sử dụng |
| --- | --- | --- | --- |
| **HttpClient** | Quản lý cấu hình và thực thi HTTP; có thể tái sử dụng kết nối | HttpClient.newHttpClient() hoặc HttpClient.newBuilder().build() | Thường dùng chung cho nhiều request |
| **HttpClient.Builder** | Cấu hình client: HTTP version, redirect, timeout kết nối, proxy, authenticator… | HttpClient.newBuilder() | Dùng khi khởi tạo client |
| **HttpRequest** | Mô tả một request cụ thể: URI, method, headers, body publisher, timeout | HttpRequest.newBuilder().build() | Mỗi loại thao tác hoặc mỗi lời gọi |
| **HttpRequest.Builder** | Lắp ghép request trước khi gửi | HttpRequest.newBuilder() hoặc newBuilder(URI) | Dùng khi tạo request |
| **HttpResponse<T>** | Chứa status, headers, URI, version và body đã xử lý theo kiểu T | Do HttpClient trả về từ send/sendAsync | Kết quả của một lần thực thi |
| **HttpResponse.BodyHandler<T>** | Chọn cách nhận body: String, byte[], file, InputStream… | HttpResponse.BodyHandlers.* | Truyền vào lúc gửi request |

**Điểm quan trọng:** JDK có **HttpClient.Builder** và **HttpRequest.Builder**, nhưng **không có HttpResponse.Builder công khai**. Response do HTTP stack tạo sau khi thực hiện request. Khi cần trả response giả lập trong unit test, thường dùng mock/fake HttpResponse hoặc mock HTTP server thay vì tìm một response builder trong JDK.

Các object HttpClient và HttpRequest đã build có cấu hình bất biến theo góc nhìn sử dụng. Bạn không thay đổi timeout hoặc header của một request đã build; muốn đổi request, hãy tạo một HttpRequest mới. Builder dành cho giai đoạn lắp ghép, không nên chia sẻ cùng một instance builder để nhiều thread chỉnh sửa đồng thời.

## 2. Khởi tạo HttpClient và hiểu cấu hình dùng chung

Cách ngắn nhất:

~~~java
import java.net.http.HttpClient;

HttpClient client = HttpClient.newHttpClient();
~~~

Cách này dùng các giá trị mặc định của JDK. Với ứng dụng tích hợp, thường muốn kiểm soát rõ hơn bằng **HttpClient.Builder**:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Client trong ví dụ ưu tiên HTTP/2 khi server và môi trường hỗ trợ, giới hạn thời gian **thiết lập kết nối**, không tự đi theo redirect. Chọn Version.HTTP_2 là ưu tiên, không bảo đảm mọi request đều chạy bằng HTTP/2: việc thương lượng giao thức, proxy và server có thể khiến request sử dụng HTTP/1.1. Kiểm tra phiên bản được sử dụng thực tế bằng **response.version()**.

### Các cấu hình phổ biến của HttpClient.Builder

| Phương thức | Ý nghĩa | Lưu ý thực tế |
| --- | --- | --- |
| **version(HTTP_1_1 / HTTP_2)** | Chọn phiên bản HTTP ưu tiên | Server/transport có thể dùng phiên bản khác |
| **connectTimeout(Duration)** | Giới hạn thời gian thiết lập một kết nối mới | Không tương đương tổng deadline của request |
| **followRedirects(policy)** | Điều khiển redirect | NEVER, NORMAL hoặc ALWAYS; cần xét quyền truy cập và method |
| **proxy(ProxySelector)** | Cấu hình proxy | Tác động đến đường kết nối, xác thực proxy và vận hành |
| **authenticator(Authenticator)** | Hỗ trợ cơ chế xác thực HTTP do authenticator xử lý | Bearer token thường được gắn ở request header |
| **cookieHandler(CookieHandler)** | Cung cấp cơ chế quản lý cookie | Không tự động có session cookie khi chưa cấu hình phù hợp |
| **sslContext(SSLContext)** | Chọn SSL/TLS context | Giữ kiểm tra chứng thư/hostname an toàn |
| **sslParameters(SSLParameters)** | Điều chỉnh tham số TLS trong phạm vi hỗ trợ | Không dùng để vô hiệu hóa xác thực TLS |
| **executor(Executor)** | Executor phục vụ công việc bất đồng bộ/nội bộ theo triển khai | Cần quản lý vòng đời và sức chứa executor |

Mặc định HttpClient **không tự theo redirect** nếu không chỉ định policy khác. Với **Redirect.NORMAL**, client tránh redirect từ HTTPS xuống HTTP; **Redirect.ALWAYS** cho phép nhiều dạng chuyển hướng hơn, nên phải cân nhắc rủi ro chuyển credential và phát lại body. Luôn kiểm tra địa chỉ đích nếu server có thể trả Location nằm ngoài danh sách host tin cậy.

### Vì sao nên tái sử dụng HttpClient?

HttpClient có thể tái sử dụng kết nối mạng và các tài nguyên nội bộ. Tạo client mới cho từng request dễ phát sinh thêm chi phí TCP/TLS, mất khả năng tái sử dụng kết nối và làm khó kiểm soát tổng số kết nối.

Một cách tổ chức thường gặp là tạo **một client cấu hình sẵn cho mỗi tập chính sách** (ví dụ client truy cập dịch vụ catalog và client truy cập dịch vụ thanh toán) rồi tái sử dụng. Có thể gửi nhiều HttpRequest bằng cùng một HttpClient từ nhiều thread, trong khi mỗi request giữ các tham số riêng.

Không phải Java nào cũng hỗ trợ cùng API đóng client: ở **JDK 21**, HttpClient hỗ trợ các thao tác quản lý vòng đời như close(); với các phiên bản JDK cũ hơn, không giả định HttpClient dùng được trực tiếp trong try-with-resources. Khi viết thư viện hỗ trợ nhiều phiên bản Java, kiểm tra chính xác API ở phiên bản tối thiểu mà dự án sử dụng. Dù có thể đóng khi ứng dụng dừng, không nên đóng một client dùng chung sau mỗi request.

## 3. HttpRequest.Builder: mô tả một lời gọi cụ thể

HttpRequest chứa **định danh tài nguyên**, **ý định HTTP**, **metadata** và **body gửi đi**. Ví dụ:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;
import java.util.UUID;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42?locale=vi"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .header("X-Request-ID", UUID.randomUUID().toString())
        .GET()
        .build();
~~~

Ở đây:

1. **uri(URI)** chỉ định nơi gửi request.
2. **timeout(Duration)** giới hạn thời gian chờ phản hồi cho request theo ngữ nghĩa API JDK; không thay thế toàn bộ chính sách deadline xuyên nhiều lượt retry.
3. **header(name, value)** thêm header.
4. **GET()** chọn method HTTP.
5. **build()** tạo HttpRequest sẵn sàng được thực thi.

Có thể viết **HttpRequest.newBuilder(uri)** nếu URI đã có sẵn. Request có thể được tái sử dụng để gọi lại, nhưng phải xét ngữ nghĩa HTTP (đặc biệt với POST), trạng thái xác thực, request ID và khả năng phát lại body publisher. Thực tế thường tạo request mới cho từng lần gọi để mang đúng context truy vết và deadline.

### URI: tạo đúng, mã hóa đúng thành phần

**URI.create(...)** phù hợp với URI cố định đã hợp lệ. Nếu query chứa đầu vào do người dùng cung cấp, tránh nối chuỗi trực tiếp:

~~~java
String search = "sạc USB-C & phụ kiện";

// Không nên: dấu &, dấu cách và Unicode chưa được xử lý đúng.
String unsafe = "https://api.example.com/v1/search?q=" + search;
~~~

Nên dùng URI builder có phân biệt **path segment** và **query parameter**, hoặc mã hóa từng tham số theo quy ước của API. **URLEncoder** trong JDK phục vụ định dạng application/x-www-form-urlencoded (biểu mẫu), trong đó dấu cách trở thành dấu **+**; nó không phải hàm mã hóa chung cho toàn bộ URI.

Không đặt mật khẩu, access token hoặc dữ liệu cá nhân trong query string. Nếu URL do đầu vào không tin cậy quyết định, cần hạn chế scheme/host/port và xử lý cả redirect để tránh SSRF.

## 4. Chọn HTTP method và BodyPublisher

HttpRequest.Builder có sẵn các cách đặt method thường dùng:

| API | Method | Body |
| --- | --- | --- |
| **GET()** | GET | Không gửi body |
| **DELETE()** | DELETE | Không gửi body với phương thức tiện ích này |
| **POST(BodyPublisher)** | POST | Body do publisher cung cấp |
| **PUT(BodyPublisher)** | PUT | Body do publisher cung cấp |
| **method(name, BodyPublisher)** | Method tùy chọn, ví dụ PATCH hoặc HEAD | Phải cung cấp publisher phù hợp, kể cả noBody() |

Ví dụ POST JSON:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String json = """
        {"sku":"KB-01","quantity":2}
        """;

HttpRequest createOrder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/orders"))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
        .build();
~~~

**Lưu ý phiên bản:** Text block trong ví dụ dùng cú pháp Java 15+. Nếu dự án chỉ dùng **Java 11**, thay bằng chuỗi thông thường:

~~~java
String json = "{\"sku\":\"KB-01\",\"quantity\":2}";
~~~

**BodyPublishers** không tự suy ra Content-Type của JSON; developer phải khai báo header tương ứng. BodyPublisher mô tả cách gửi byte đi; nó không phải lớp serialize DTO. Khi dùng object Java, hãy serialize bằng JSON mapper phù hợp rồi truyền dữ liệu đã serialize.

Một số factory thường gặp:

| BodyPublisher | Công dụng | Lưu ý |
| --- | --- | --- |
| **noBody()** | Request không có body | Thường dùng cho method tùy chọn như HEAD |
| **ofString(text, charset)** | Chuỗi có charset xác định | Đặt Content-Type tương ứng |
| **ofByteArray(bytes)** | Body nhị phân nhỏ | Kiểm soát kích thước trong bộ nhớ |
| **ofFile(path)** | Gửi nội dung file | Có thể phát sinh lỗi đọc file khi gửi |
| **ofInputStream(supplier)** | Lấy InputStream để gửi body | Supplier phải cung cấp stream hợp lệ; retry cần khả năng phát lại |
| **fromPublisher(publisher, length)** | Dữ liệu từ Flow.Publisher | Cần đúng độ dài/điều khiển luồng theo hợp đồng API |

Để tạo HEAD:

~~~java
HttpRequest head = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();
~~~

Không suy luận rằng một GET phải có body hoặc rằng một POST chắc chắn là thao tác không thể lặp lại. **Safe** và **idempotent** là ngữ nghĩa HTTP; trong thiết kế retry, cần thêm hợp đồng API và khả năng tái tạo body. Một POST tạo đơn có thể tạo trùng khi client gửi lại sau timeout nếu server không hỗ trợ idempotency key.

## 5. Thao tác với header: header() và setHeader()

Builder cho phép thêm hoặc thay header:

~~~java
HttpRequest.Builder builder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products"));

builder.header("Accept", "application/json");
builder.header("Accept", "application/problem+json");
builder.setHeader("X-Request-ID", "request-123");
~~~

- **header(name, value)** thêm giá trị vào danh sách header đang có; cùng một tên có thể có nhiều giá trị.
- **setHeader(name, value)** đặt header thành giá trị được chỉ định, thay các giá trị đã có của header đó.
- **headers(name1, value1, name2, value2, ...)** cho phép thêm nhiều cặp; số đối số phải chẵn.
- **request.headers()** trả HttpHeaders của request đã build; sử dụng **firstValue()**, **allValues()** hoặc **map()** để đọc.

Header name là dữ liệu điều khiển giao thức, được JDK kiểm tra và có những header bị hạn chế thiết lập thủ công, ví dụ header cấp kết nối do HTTP stack quản lý. Đừng cố gắn Host, Content-Length hoặc Transfer-Encoding như chuỗi tự do để can thiệp đóng khung bản tin. Nếu có yêu cầu đặc biệt, hãy kiểm tra hợp đồng và khả năng hỗ trợ chính thức của API.

**Accept** mô tả representation mong muốn ở response; **Content-Type** mô tả body request bạn đang gửi. **Authorization** là thông tin nhạy cảm. Tránh ghi lại nguyên request headers trong log, đặc biệt Authorization, Cookie và những header định danh bí mật.

### Request là mô tả, chưa phải lời gọi đã chạy

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/health"))
        .GET()
        .build();

// Chưa có trao đổi mạng nào diễn ra ở đây.
~~~

Chỉ khi thực thi **client.send(...)** hoặc **client.sendAsync(...)**, client mới bắt đầu xử lý request và tiếp xúc với mạng. Đây là ranh giới quan trọng khi đặt thời điểm đo latency hoặc khi viết unit test.

## 6. HttpResponse<T>: kết quả do JDK tạo

Không có HttpResponse.Builder công khai. Bạn chọn **BodyHandler<T>** lúc gửi, JDK tạo HttpResponse<T> phù hợp sau khi nhận response.

~~~java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String contentType = response.headers()
        .firstValue("Content-Type")
        .orElse("");
String body = response.body();
~~~

Các thành phần quan trọng của HttpResponse:

| API | Ý nghĩa |
| --- | --- |
| **statusCode()** | Status HTTP nhận được, ví dụ 200, 404, 503 |
| **headers()** | HttpHeaders của response |
| **body()** | Dữ liệu theo kiểu T do BodyHandler quyết định |
| **uri()** | URI của response cuối cùng; có thể khác URI ban đầu sau redirect |
| **version()** | Phiên bản HTTP thực tế của response |
| **request()** | Request liên quan tới response |
| **previousResponse()** | Optional response trước trong chuỗi redirect |
| **sslSession()** | Optional thông tin SSLSession khi có |

Nếu bạn truyền **BodyHandlers.ofString(...)**, kiểu body là String; nếu truyền **ofByteArray()**, kiểu là byte[]; nếu truyền **ofFile(path)**, kiểu là Path; nếu truyền **ofInputStream()**, kiểu là InputStream và ứng dụng phải đóng stream sau khi đọc.

**Status lỗi không tự trở thành Java exception.** Một request được server trả **404** hoặc **503** vẫn có thể tạo HttpResponse hợp lệ. Ngược lại, DNS failure, TLS handshake failure, kết nối bị từ chối hoặc timeout có thể gây exception trước khi có response.

### BodyHandlers quyết định cách nhận body

| BodyHandler | Kiểu T | Khi nên chọn |
| --- | --- | --- |
| **ofString() / ofString(charset)** | String | JSON/text nhỏ có kích thước hợp lý |
| **ofByteArray()** | byte[] | Payload nhị phân nhỏ |
| **ofFile(path)** | Path | Tải file trực tiếp vào đường dẫn đã kiểm soát |
| **ofInputStream()** | InputStream | Đọc có giới hạn hoặc streaming |
| **ofLines()** | Stream<String> | Đọc từng dòng và đóng stream sau khi dùng |
| **discarding()** | Void | Không cần lưu body, chỉ quan tâm metadata |

Việc chọn BodyHandler có ý nghĩa về **bộ nhớ và vòng đời**. Các handler gom body có thể dùng nhiều RAM nếu server trả payload lớn; handler streaming trao quyền đọc tiếp cho ứng dụng. Chọn handler tương ứng với kích thước và đặc tính endpoint, đặt giới hạn byte thực tế khi nguồn dữ liệu không hoàn toàn tin cậy.

### Không parse mọi response thành JSON

Một response 204 không có body; response 304 được dùng với cache; một lỗi từ proxy có thể trả HTML dù API thông thường trả JSON. Quy trình an toàn:

1. Đọc **statusCode()**.
2. Xác định response có body theo hợp đồng và method hay không.
3. Kiểm tra **Content-Type** trước khi parse.
4. Chỉ chuyển body thành DTO nếu kiểu nội dung và trạng thái hợp lệ.
5. Với status lỗi, ánh xạ thành lỗi ứng dụng; lưu status và request ID nhưng tránh đưa dữ liệu nhạy cảm vào log.

## 7. Ví dụ hoàn chỉnh: GET đồng bộ có xử lý status

Mẫu dưới đây dùng Java 11+, không phụ thuộc Spring. URL là ví dụ minh họa và cần thay bằng endpoint hoạt động khi chạy thật.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public final class CatalogHttpClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String getProductJson(long productId)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/v1/products/" + productId))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
            );

            int status = response.statusCode();
            if (status == 204) {
                return null;  // Hợp đồng endpoint không có body.
            }

            if (status < 200 || status >= 300) {
                throw new IOException("Catalog API trả HTTP " + status);
            }

            String type = response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);
            if (!type.startsWith("application/json")) {
                throw new IOException("Content-Type không hợp lệ: " + type);
            }

            // Trả JSON; caller chịu trách nhiệm parse/validate bằng mapper.
            return response.body();

        } catch (HttpTimeoutException ex) {
            throw new IOException("Catalog API quá thời gian chờ", ex);
        }
    }
}
~~~

Ví dụ cố ý trả String để tập trung vào HttpClient/HttpRequest/HttpResponse. Trong ứng dụng thật, nên đặt **giới hạn body** trước khi đọc toàn bộ vào RAM, dùng JSON mapper để chuyển thành DTO, kiểm tra schema và quản lý deadline tổng phù hợp với lời gọi cấp trên. Không nên dùng BodyHandlers.ofString() với response có kích thước không kiểm soát.

### InterruptedException phải được xử lý đúng

**client.send()** có thể ném InterruptedException khi thread bị ngắt. Nếu bắt exception này để chuyển thành lỗi khác, cần khôi phục cờ ngắt:

~~~java
try {
    client.send(request, HttpResponse.BodyHandlers.discarding());
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Tác vụ HTTP bị hủy", ex);
}
~~~

Đoạn minh họa rút gọn chỉ phần xử lý ngắt; trong mã hoàn chỉnh vẫn phải xử lý IOException theo hợp đồng phương thức. Tránh nuốt InterruptedException vì điều đó cản trở cơ chế cancellation của ứng dụng.

## 8. send() và sendAsync(): cùng mô hình, khác cách chờ

| Khía cạnh | **send()** | **sendAsync()** |
| --- | --- | --- |
| Kiểu trả về | HttpResponse<T> | CompletableFuture<HttpResponse<T>> |
| Cách vận hành | Thread gọi chờ kết quả | Thread gọi nhận future rồi kết quả tới sau |
| Lỗi I/O | Ném IOException | Future hoàn tất với lỗi |
| Ngắt/hủy | Có InterruptedException | Có thể hủy CompletableFuture; cần quản lý cancellation |
| Cách phối hợp | Logic tuần tự, ứng dụng đồng bộ | Kết hợp các bước bằng CompletionStage |

Ví dụ bất đồng bộ:

~~~java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

CompletableFuture<String> result = client
        .sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new CompletionException(
                        new IllegalStateException(
                                "HTTP " + response.statusCode()));
            }
            return response.body();
        });

result.whenComplete((body, error) -> {
    if (error != null) {
        System.err.println("Lỗi khi gọi API: " + error.getMessage());
    } else {
        System.out.println("Nhận " + body.length() + " ký tự");
    }
});
~~~

**sendAsync() không có nghĩa server phản hồi nhanh hơn.** Nó giúp thread gọi không bị chặn trong thời gian chờ. Khi cần dữ liệu ngay lập tức, gọi join() có thể khiến luồng hiện tại lại bị chặn; cân nhắc kiến trúc tổng thể trước khi chuyển toàn bộ API sang bất đồng bộ.

Future có thể kết thúc với **CompletionException** bao bọc lỗi gốc. Khi log hoặc phân loại retry, kiểm tra cause thay vì chỉ ghi tên wrapper. Khi nhiều request chạy đồng thời, đặt giới hạn số lượng tác vụ và thời gian chờ; Future không tự thiết lập chính sách retry, circuit breaker hay rate limiting.

### Thời điểm future hoàn tất phụ thuộc BodyHandler

Nếu dùng handler gom body như ofString(), future thường hoàn tất khi body đã được đọc thành String. Nếu dùng **ofInputStream()**, future có thể hoàn tất khi stream sẵn sàng nhưng ứng dụng vẫn phải đọc và đóng stream. Vì vậy, một future hoàn tất chưa chắc đồng nghĩa toàn bộ dữ liệu response đã được tiêu thụ trong mọi trường hợp.

## 9. Stream response: giữ đúng quyền sở hữu tài nguyên

Khi payload lớn hoặc cần xử lý theo luồng, dùng BodyHandlers.ofInputStream():

~~~java
import java.io.InputStream;
import java.io.IOException;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream bodyStream = response.body()) {
    if (response.statusCode() == 200) {
        byte[] prefix = bodyStream.readNBytes(1_024);
        System.out.println("Đọc " + prefix.length + " byte đầu");
    } else {
        System.err.println("HTTP " + response.statusCode());
    }
}
~~~

**try-with-resources** giúp đóng stream cả khi có exception. Đoạn code minh họa đọc phần đầu; nếu đóng trước khi tiêu thụ hết response, client có thể phải loại bỏ kết nối thay vì tái sử dụng nó. Khi cần đọc toàn bộ, hãy stream vào bộ đích với giới hạn byte và thời gian rõ ràng, không gom vô hạn vào một byte array.

Với **BodyHandlers.ofLines()**, phải đóng Stream<String> sau khi sử dụng. Với **ofFile(path)**, lựa chọn đường dẫn đích an toàn, kiểm tra dung lượng đĩa và dọn file tạm khi lỗi. Nếu không cần body, dùng **discarding()** để HTTP stack xử lý việc bỏ dữ liệu thay vì tự tạo một stream rồi bỏ quên.

Không tự giả định client đóng mọi InputStream khi một callback kết thúc: khi đã chọn handler trả stream, **code nhận stream chịu trách nhiệm đóng** theo hợp đồng API. Đây là một trong những nguyên nhân phổ biến dẫn đến connection pool bị cạn khi tải cao.

## 10. Timeout, lỗi mạng và lỗi HTTP khác nhau thế nào?

JDK HttpClient có hai mức timeout thường gặp:

- **HttpClient.Builder.connectTimeout(Duration)**: giới hạn thời gian thiết lập một kết nối mới. Với kết nối được tái sử dụng, giai đoạn connect mới có thể không diễn ra.
- **HttpRequest.Builder.timeout(Duration)**: timeout của request theo API JDK. Không xem đây là một deadline bao trùm mọi việc downstream thực hiện với InputStream, JSON mapper, backoff và các lần retry.

Đừng nhầm **HTTP 408 / 504** với **HttpTimeoutException**: 408 và 504 là status do server/proxy gửi; HttpTimeoutException là exception ở phía client khi vượt giới hạn thời gian theo API.

| Tình huống | Điều nhận được | Hướng xử lý |
| --- | --- | --- |
| 200 OK | HttpResponse với status 200 | Kiểm tra body và định dạng |
| 404 Not Found | HttpResponse với status 404 | Xử lý lỗi nghiệp vụ/endpoint |
| 429 Too Many Requests | HttpResponse với status 429 | Xét Retry-After và policy rate limit |
| 503 Service Unavailable | HttpResponse với status 503 | Xét lỗi tạm thời và idempotency |
| DNS không phân giải được | IOException hoặc subtype | Phân loại lỗi network; không có HTTP status |
| TLS certificate không tin cậy | SSLHandshakeException/IOException liên quan | Sửa TLS trust; không bỏ kiểm tra chứng thư |
| Kết nối bị từ chối | IOException liên quan socket/connect | Kiểm tra mạng, host, port, proxy |
| Quá connect timeout | HttpConnectTimeoutException | Xem thời gian thiết lập kết nối |
| Quá request timeout | HttpTimeoutException | Xem timeout từng request và deadline tổng |
| Thread bị ngắt khi send() | InterruptedException | Giữ/khôi phục ngữ nghĩa ngắt |
| Body bị ngắt giữa chừng | IOException hoặc lỗi khi đọc stream | Đóng stream, phân loại response không hoàn chỉnh |

Exception không tự khẳng định request nghiệp vụ chưa được server xử lý. Ví dụ POST đã gửi body nhưng mạng bị ngắt trước khi client nhận response: **không thể suy ra đơn hàng chưa được tạo**. Muốn retry cần ngữ nghĩa idempotent hoặc cơ chế chống trùng được server hỗ trợ, có ngân sách số lượt thử và deadline tổng. Bài này tập trung vào các đối tượng JDK; retry là lớp chính sách cần thiết kế riêng.

## 11. Xác thực, cookie, redirect và TLS nằm ở tầng nào?

Một số cấu hình thuộc **HttpClient**, một số thuộc **HttpRequest**:

| Nhu cầu | Đặt ở đâu? | Ví dụ |
| --- | --- | --- |
| Proxy cho dịch vụ | HttpClient.Builder | proxy(selector) |
| HTTP Basic/Digest theo cơ chế Authenticator | HttpClient.Builder | authenticator(authenticator) |
| Quản lý cookie qua CookieHandler | HttpClient.Builder | cookieHandler(new CookieManager()) |
| TLS context/trust material | HttpClient.Builder | sslContext(context) |
| Chính sách tự theo redirect | HttpClient.Builder | followRedirects(NEVER) |
| Bearer token của một lời gọi | HttpRequest.Builder | header("Authorization", "Bearer ...") |
| Content-Type và Accept của request | HttpRequest.Builder | header(...) |
| Request ID/correlation ID | HttpRequest.Builder | setHeader("X-Request-ID", id) |

Authenticator của JDK không thay thế việc phát hành và làm mới OAuth2 access token. Với Bearer, thường cần lớp riêng lấy token hợp lệ, rồi gắn token vào request phù hợp. Không chia sẻ Authorization, cookie hoặc thông tin nhạy cảm khi redirect sang host không tin cậy.

Khi triển khai HTTPS, giữ kiểm tra hostname và chuỗi tin cậy certificate. Không dùng SSLContext tin tất cả chứng thư chỉ để vượt qua lỗi môi trường. Giám sát lỗi TLS, phân biệt chúng với lỗi status mà application server trả về.

## 12. Lỗi thường gặp khi bắt đầu dùng JDK HttpClient

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tạo HttpClient mới cho mỗi request | Mất lợi ích tái sử dụng kết nối, khó kiểm soát tài nguyên | Tái sử dụng client theo tập cấu hình |
| Dùng một HttpRequest.Builder mutable chung cho nhiều thread | Dữ liệu URI/header có thể bị trộn hoặc xảy ra race | Tạo builder riêng cho từng request |
| Nghĩ HttpRequest.build() đã gọi API | Không có giao tiếp mạng | Dùng send() hoặc sendAsync() |
| Nghĩ HttpResponse có builder chuẩn | Không có API như dự kiến | Nhận response từ send/sendAsync; mock/fake khi kiểm thử |
| Đặt Content-Type nhưng không serialize body | Server nhận body sai định dạng | Serialize DTO rồi chọn BodyPublisher đúng |
| Dùng ofString() với file/response cực lớn | Tăng bộ nhớ không kiểm soát | Dùng stream/file và giới hạn kích thước |
| Coi 404/500 như IOException bắt buộc | Bỏ sót xử lý status | Đọc response.statusCode() |
| Quên đóng ofInputStream()/ofLines() | Giữ tài nguyên và có thể cạn pool | Dùng try-with-resources |
| Chỉ đặt connectTimeout rồi cho rằng request luôn kết thúc đúng hạn | Request vẫn có thể chờ phản hồi hoặc body lâu | Đặt request timeout/deadline và giám sát streaming |
| Retry POST khi timeout mà không có idempotency | Có thể tạo trùng thao tác | Kiểm tra ngữ nghĩa và hợp đồng server |
| Log toàn bộ headers/body | Lộ token, cookie, dữ liệu cá nhân | Chỉ log metadata đã được lọc |

## 13. Gợi ý cấu trúc HTTP client trong ứng dụng

Giả sử ứng dụng tích hợp hai dịch vụ: catalog và payment. Có thể phân chia theo cấu hình và trách nhiệm:

~~~text
CatalogService                       PaymentService
      |                                    |
      v                                    v
CatalogApiClient                     PaymentApiClient
      |                                    |
      | HttpRequest riêng                   | HttpRequest riêng
      | Accept, request timeout             | Authorization, idempotency key
      v                                    v
HttpClient dùng chung cho catalog     HttpClient cấu hình cho payment
      |                                    |
      v                                    v
HttpResponse<T>                       HttpResponse<T>
      |                                    |
      v                                    v
Kiểm tra status/headers/body           Kiểm tra status/headers/body
      |                                    |
      v                                    v
DTO hoặc lỗi tích hợp                 Kết quả hoặc lỗi cần hòa giải
~~~

Thiết kế lớp bao quanh JDK HttpClient có thể nhận HttpClient qua constructor để dễ thay thế khi kiểm thử. Phân tách:

1. **Cấu hình transport:** HttpClient, SSL, proxy, connect timeout, redirect.
2. **Tạo request:** URI, method, headers, body, request timeout, request ID.
3. **Thực thi:** send/sendAsync cùng BodyHandler phù hợp.
4. **Diễn giải response:** status, headers, body và lỗi nghiệp vụ.
5. **Chính sách tin cậy:** retry, deadline tổng, giới hạn tải, metrics và tracing.

Việc chia trách nhiệm giúp tránh “một method gọi HTTP” vừa tự xây URL, tự mã hóa token, tự log body, vừa tự retry và parse JSON. Mỗi phần dễ kiểm tra riêng bằng fake server hoặc test double.

## 14. Kiểm thử các đối tượng và luồng gửi/nhận

Với kiểm thử tích hợp, một HTTP server giả lập chạy ở localhost giúp kiểm tra cả ba đối tượng bằng request thực mà không phụ thuộc dịch vụ bên ngoài. Các ca nên có:

| Trường hợp | Mục tiêu kiểm tra |
| --- | --- |
| GET 200 có JSON | URI/method/Accept, response status/headers/body đúng |
| POST 201 | BodyPublishers gửi đúng byte, Content-Type đúng |
| HEAD 200 | Không cố parse response body |
| 204 No Content | Xử lý kết quả rỗng |
| 404 và 500 | Có HttpResponse; logic tự phân loại lỗi |
| Header trùng giá trị | Phân biệt header() và setHeader(), firstValue/allValues |
| Redirect 302 hoặc 307 | Kiểm tra policy và URI cuối, không phát lộ token |
| Server trả chậm | Connect timeout khác request timeout |
| Server cắt kết nối khi gửi body | Đọc body lỗi; stream vẫn được đóng |
| Payload lớn | BodyHandler và giới hạn bộ nhớ phù hợp |
| Nhiều request đồng thời | Tái sử dụng HttpClient, kiểm soát số lời gọi và executor |
| sendAsync lỗi | Future hoàn tất exceptional; cause được phân loại chính xác |

Không cần dựng HttpResponse.Builder khi dùng mock server; JDK sẽ tự tạo response từ byte HTTP mà mock server gửi. Nếu unit test chỉ cần kiểm tra logic chuyển status thành kết quả, có thể tách phần giải mã/ánh xạ nhận thông tin đơn giản (status, header, bytes) để test độc lập.

## 15. Checklist sử dụng HttpClient, HttpRequest và HttpResponse

- [ ] Biết HttpClient mới được tạo bao nhiêu lần và nơi quản lý vòng đời client.
- [ ] Cấu hình rõ connect timeout, HTTP version ưu tiên, redirect và proxy khi cần.
- [ ] Tạo HttpRequest mới với URI được mã hóa an toàn, method đúng và timeout riêng.
- [ ] Phân biệt header() thêm giá trị và setHeader() thay giá trị cũ.
- [ ] Chọn BodyPublisher phù hợp, khai báo Content-Type đúng với byte được gửi.
- [ ] Chọn BodyHandler theo kích thước và cách tiêu thụ response.
- [ ] Kiểm tra statusCode() và headers() trước khi parse body.
- [ ] Không xem HTTP 4xx/5xx là lỗi mạng; phân loại exception riêng.
- [ ] Đóng InputStream/Stream body trong mọi nhánh xử lý.
- [ ] Không tự retry request có thể gây side effect nếu thiếu idempotency.
- [ ] Che Authorization, Cookie, token và dữ liệu cá nhân khỏi log.
- [ ] Có test cho timeout, redirect, lỗi body, status không thành công và tải đồng thời.

### Câu hỏi tự kiểm tra

1. Vì sao nên giữ một HttpClient dùng chung nhưng thường tạo HttpRequest mới cho mỗi lời gọi?
2. Khi gọi HttpRequest.newBuilder().GET().build(), request đã được gửi qua mạng chưa?
3. Nếu muốn thay giá trị X-Request-ID đã gắn trên builder, nên dùng header() hay setHeader()?
4. Vì sao không có HttpResponse.Builder công khai trong JDK? Khi nào response được tạo?
5. send() trả HttpResponse với status 503. Client có bắt buộc nhận IOException không?
6. Khi BodyHandler là ofInputStream(), nhận được HttpResponse có nghĩa body đã đọc hết chưa?
7. Hai loại timeout trên HttpClient.Builder và HttpRequest.Builder bảo vệ các giai đoạn nào?
8. Với sendAsync(), một CompletableFuture hoàn tất có chắc body stream đã được ứng dụng đọc xong không?

**Đáp án gợi ý:** (1) Client giữ cấu hình và tài nguyên tái sử dụng, request giữ tham số từng lần gọi. (2) Chưa; phải send/sendAsync. (3) setHeader(). (4) HttpClient tạo response khi thực thi; BodyHandler chọn cách đọc body. (5) Không, 503 là HTTP response hợp lệ. (6) Chưa; cần đọc và đóng stream. (7) Connect timeout giới hạn thiết lập kết nối mới; request timeout giới hạn việc chờ response theo API, không bao trùm toàn bộ nghiệp vụ. (8) Không nếu handler trả InputStream để caller tiếp tục tiêu thụ.

### Tài liệu chuẩn

- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): tạo client, send, sendAsync và vòng đời.
- [JDK 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): cấu hình transport dùng chung.
- [JDK 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): mô tả request bất biến.
- [JDK 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): URI, method, headers, body và request timeout.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, body, redirect và thông tin phản hồi.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): lựa chọn cách xử lý body.

**Ghi nhớ:** HttpClient là công cụ thực thi và quản lý cấu hình dùng chung; HttpRequest là mô tả một lời gọi đã build; HttpResponse<T> là kết quả được JDK tạo dựa trên BodyHandler<T>. Phân biệt đúng ba vai trò này giúp thiết kế lớp HTTP client dễ tái sử dụng, kiểm thử và vận hành an toàn khi gặp lỗi mạng.
