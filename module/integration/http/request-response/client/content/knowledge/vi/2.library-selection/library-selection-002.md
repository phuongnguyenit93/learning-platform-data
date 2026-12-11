# So sánh JDK HttpClient, Apache HttpClient và OkHttp

## 1. Bối cảnh và mục tiêu

Trong một ứng dụng tích hợp dịch vụ, HTTP client là thành phần chịu trách nhiệm tạo yêu cầu, thiết lập kết nối, gửi header/body, nhận phản hồi và chuyển lỗi mạng thành tín hiệu mà ứng dụng có thể xử lý. Chọn thư viện phù hợp ảnh hưởng trực tiếp đến khả năng vận hành khi dịch vụ đích chậm, ngắt kết nối, trả HTTP 429/503 hoặc khi lưu lượng tăng đột biến.

Bài này thuộc chương **Lựa chọn thư viện** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi là so sánh ba lựa chọn phổ biến cho ứng dụng Java: **JDK HttpClient**, **Apache HttpClient** và **OkHttp**; đồng thời liên hệ việc thiết kế HTTP client tin cậy với URI, header, phương thức, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử lỗi mạng.

Sau bài học, bạn có thể:

- Phân biệt mô hình API, HTTP/2, đồng bộ/bất đồng bộ và cách quản lý kết nối của ba thư viện.
- Cấu hình timeout, giải phóng response body, phân loại lỗi và thiết kế retry an toàn.
- Chọn thư viện theo yêu cầu thực tế, dựa trên khả năng vận hành và kiểm chứng bằng thử nghiệm thay vì suy đoán hiệu năng.
- Nhận biết mối liên hệ giữa HTTP client nền tảng và các lớp Spring RestClient/WebClient.

**Quy ước phiên bản:** Ví dụ dùng Java 21 (API JDK HttpClient có từ Java 11), **Apache HttpClient 5.x** và **OkHttp 4.x/5.x** với các API Java thông dụng. Apache HttpClient 4.x có package và cấu hình khác 5.x; khi triển khai cần đối chiếu phiên bản thực tế và dependency/BOM của dự án.

## 2. Ba thư viện giải cùng bài toán nhưng có trọng tâm khác nhau

| Tiêu chí | JDK HttpClient | Apache HttpClient 5.x | OkHttp |
|---|---|---|---|
| Nguồn cung cấp | Có sẵn trong JDK, không cần dependency HTTP client bổ sung | Thư viện bên ngoài, hệ sinh thái Apache HttpComponents | Thư viện bên ngoài của Square |
| API cơ bản | `HttpClient`, `HttpRequest`, `HttpResponse`; `send` và `sendAsync` | Nhánh **Classic** (blocking) và **Async** là các API riêng | `OkHttpClient`, `Request`, `Call`, `Response`; `execute` và `enqueue` |
| HTTP/1.1 và HTTP/2 | Hỗ trợ cả hai; thương lượng với server | Classic chủ yếu HTTP/1.1; HTTP/2 dùng thành phần async/phù hợp của HttpClient 5 | Hỗ trợ HTTP/1.1 và HTTP/2 khi được thương lượng |
| Connection pool | Tái sử dụng kết nối nội bộ; ít nút cấu hình công khai | Pool và giới hạn kết nối tổng/theo route được cấu hình chi tiết | `ConnectionPool`, `Dispatcher` và tái sử dụng kết nối với API tương đối gọn |
| Timeout nổi bật | Connect timeout; timeout trên từng `HttpRequest` | Timeout lấy connection từ pool, connect, response/socket (tùy cấu hình) | Connect, read, write và call timeout |
| Chặn/chạy bất đồng bộ | `send` / `sendAsync` với `CompletableFuture` | `CloseableHttpClient` / `CloseableHttpAsyncClient` | `Call.execute` / `Call.enqueue` với callback |
| Điểm mạnh điển hình | Gọn, ít phụ thuộc, tích hợp tốt với Java chuẩn | Kiểm soát transport/pool/proxy và cấu hình vận hành sâu | API dễ dùng, interceptor, `EventListener`, HTTP/2 thuận tiện |
| Chi phí cần xét | Ít hook tùy chỉnh transport hơn | Nhiều khái niệm/cấu hình, phải chọn đúng Classic hay Async | Dependency bên ngoài; mô hình callback cần được tích hợp cẩn thận với ứng dụng |

Bảng chỉ phản ánh khả năng API và khả năng cấu hình, **không phải bảng xếp hạng tốc độ**. Độ trễ và thông lượng thực tế còn phụ thuộc vào TLS, DNS, HTTP/2, kích thước body, cách tiêu thụ response, số host, cấu hình pool và đặc tính server.

### 2.1. JDK HttpClient: lựa chọn mặc định khi yêu cầu vừa phải

JDK HttpClient có API bất biến tương đối rõ ràng: tạo client dùng chung, tạo request cho từng lần gọi, nhận `HttpResponse<T>` với `BodyHandler<T>` phù hợp. `sendAsync` trả `CompletableFuture`, thuận tiện khi ứng dụng đã dùng mô hình future. Thư viện hỗ trợ HTTP/2 và TLS theo khả năng của JDK/server.

Điểm đánh đổi là việc điều chỉnh pool hoặc quan sát sâu từng giai đoạn kết nối không trực tiếp như hai thư viện chuyên biệt. Nếu cần chính sách pool rất cụ thể, cấu hình proxy phức tạp hay hook mạng chi tiết, phải đánh giá thêm.

### 2.2. Apache HttpClient 5.x: chú trọng khả năng điều khiển transport

Apache HttpClient có hệ thống cấu hình quản lý kết nối phong phú, thích hợp khi cần giới hạn connection tổng/toàn route, timeout chờ lấy kết nối từ pool, proxy, xác thực và điều chỉnh hành vi mạng ở tầng thấp.

Cần phân biệt **Classic** và **Async**. Mẫu `CloseableHttpClient` sau đây là blocking, thích hợp với mô hình thread-per-request hoặc virtual thread được thiết kế có giới hạn tải. Khi cần kiến trúc async và HTTP/2 của Apache, phải chọn đúng client/API async; không thể chỉ đổi tên một phương thức của Classic rồi xem là non-blocking.

### 2.3. OkHttp: API ngắn gọn và hook quan sát rõ ràng

OkHttp gói cấu hình cơ bản trong một `OkHttpClient` thường được chia sẻ, mỗi yêu cầu tạo ra một `Call` riêng. `Interceptor` hữu ích cho header, logging có kiểm soát, xác thực hoặc chỉnh request/response; `EventListener` hỗ trợ quan sát DNS, connect, TLS và các giai đoạn cuộc gọi.

`enqueue` chạy bất đồng bộ theo callback; đó **không đồng nghĩa** với reactive backpressure end-to-end. Nếu ứng dụng dùng `CompletableFuture`, Reactor hoặc coroutine, vẫn cần lớp chuyển đổi và quy tắc hủy yêu cầu/giới hạn đồng thời phù hợp.

## 3. Cùng một yêu cầu GET dưới ba API

Giả sử tích hợp với endpoint `GET https://api.example.com/orders/42`, gửi `Accept: application/json`. Cả ba ví dụ đều dùng một client cho nhiều request trong ứng dụng và đọc body dạng chuỗi vì phản hồi minh họa nhỏ. Với file lớn hoặc response streaming, xem mục 5.5.

### 3.1. JDK HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class JdkClientExample {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/orders/42"))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP " + response.statusCode());
        System.out.println(response.body());
    }
}
```

- `connectTimeout` giới hạn việc thiết lập kết nối mới; `request.timeout` đặt giới hạn cho yêu cầu cụ thể. Chúng không thay thế yêu cầu kiểm soát deadline nghiệp vụ ở tầng gọi.
- `version(HTTP_2)` là lựa chọn ưu tiên; kết nối thực tế có thể dùng HTTP/1.1 tùy khả năng peer và điều kiện thương lượng.
- `send` chặn luồng gọi; `sendAsync(request, BodyHandlers.ofString())` trả future. Khi hủy future hoặc timeout, cần kiểm tra hành vi hủy thực tế và tài nguyên theo phiên bản JDK.

### 3.2. Apache HttpClient 5 Classic

Dependency Maven/Gradle có tọa độ `org.apache.httpcomponents.client5:httpclient5`. Ví dụ sau minh họa việc khai báo pool và timeout theo hai tầng: **quản lý kết nối** và **mỗi request**.

```java
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.ClassicHttpResponse;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.Timeout;

public class ApacheClientExample {
    public static void main(String[] args) throws Exception {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(3))
                        .build())
                .build();

        RequestConfig config = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        // Tạo một lần khi ứng dụng khởi động; đóng khi ứng dụng dừng.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(config)
                .build()) {

            HttpGet request = new HttpGet("https://api.example.com/orders/42");
            request.setHeader("Accept", "application/json");

            try (ClassicHttpResponse response =
                    client.executeOpen(null, request, null)) {
                HttpEntity entity = response.getEntity();
                String body = entity == null ? ""
                        : EntityUtils.toString(entity, StandardCharsets.UTF_8);
                System.out.println("HTTP " + response.getCode());
                System.out.println(body);
            }
        }
    }
}
```

- `setMaxConnTotal` giới hạn số kết nối pool, `setMaxConnPerRoute` giới hạn theo route. Đây là các giới hạn cần đo theo lưu lượng thực.
- `connectionRequestTimeout` giới hạn thời gian chờ lấy kết nối từ pool; `connectTimeout` cho kết nối mới; `responseTimeout` kiểm soát việc chờ phản hồi theo semantics của HttpClient 5. **Không mặc định xem `responseTimeout` là deadline cho toàn bộ tác vụ.**
- `ClassicHttpResponse` và `CloseableHttpClient` phải được đóng đúng vòng đời. Trong ứng dụng thật, client nằm ở scope dịch vụ/application, không dựng lại pool cho từng request.

**Chú ý API:** Không dùng import `org.apache.http.*` (HttpClient 4.x) cho mã HttpClient 5.x; 5.x dùng namespace `org.apache.hc.*`. Các tùy chọn retry/SSL và phương thức mở response thay đổi theo bản 5.x cụ thể, vì vậy cần đối chiếu Javadoc của phiên bản đã khóa.

### 3.3. OkHttp

Dependency có tọa độ `com.squareup.okhttp3:okhttp`. Dưới đây dùng cách cấu hình timeout hỗ trợ từ Java API thông dụng của OkHttp.

```java
import java.util.concurrent.TimeUnit;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public class OkHttpExample {
    private static final OkHttpClient CLIENT = new OkHttpClient.Builder()
            .connectTimeout(3, TimeUnit.SECONDS)
            .readTimeout(5, TimeUnit.SECONDS)
            .writeTimeout(5, TimeUnit.SECONDS)
            .callTimeout(8, TimeUnit.SECONDS)
            .build();

    public static void main(String[] args) throws Exception {
        Request request = new Request.Builder()
                .url("https://api.example.com/orders/42")
                .header("Accept", "application/json")
                .get()
                .build();

        try (Response response = CLIENT.newCall(request).execute()) {
            ResponseBody body = response.body();
            String text = body == null ? "" : body.string();
            System.out.println("HTTP " + response.code());
            System.out.println(text);
        }
    }
}
```

- `callTimeout` đặt giới hạn thời gian của toàn bộ một `Call`, bao gồm các pha xử lý và redirect/retry nội bộ; `readTimeout` và `writeTimeout` là giới hạn thao tác I/O tương ứng, không phải tổng deadline nghiệp vụ cho chuỗi nhiều call.
- Mỗi `Call` chỉ được thực thi một lần. Tạo `newCall(request)` mới cho lần gọi hoặc retry mới.
- Phải đóng `Response`/`ResponseBody`. `body.string()` tiêu thụ nội dung một lần và đưa toàn bộ nội dung vào bộ nhớ; không gọi lại để đọc lần hai.

## 4. Nhìn đúng vào vòng đời kết nối

Một request thành công không nhất thiết tạo TCP/TLS connection mới. Client cố gắng lấy kết nối hợp lệ đang rảnh từ pool, tái sử dụng hoặc tạo mới theo giới hạn. HTTP/2 cho phép multiplex nhiều stream qua một kết nối theo khả năng của client và server; không vì thế mà số kết nối đang mở luôn bằng một.

```mermaid
flowchart LR
    A[Ứng dụng tạo Request] --> B[Chính sách timeout / retry]
    B --> C[HTTP client dùng chung]
    C --> D{Có kết nối phù hợp?}
    D -->|Có| E[Tái sử dụng]
    D -->|Không| F[DNS / TCP / TLS]
    E --> G[Gửi request / nhận response]
    F --> G
    G --> H[Đọc hoặc stream body]
    H --> I[Đóng response / trả tài nguyên cho pool]
```

Ba nguyên tắc áp dụng cho cả ba thư viện:

1. **Tái sử dụng client:** Khởi tạo client/pool ở scope application hoặc theo cấu hình upstream cụ thể. Không tạo client mới cho từng request nếu muốn tận dụng keep-alive, TLS session và connection pooling.
2. **Tiêu thụ hoặc đóng body:** Với JDK, chú ý đóng `InputStream` khi dùng `BodyHandlers.ofInputStream()`; với Apache, đóng response và tiêu thụ entity đúng cách; với OkHttp, đóng `Response` bằng try-with-resources. Không giải phóng body có thể làm cạn connection pool và khiến request sau chờ lâu.
3. **Đóng có kiểm soát khi shutdown:** Chờ request đang thực thi hoàn tất hoặc hủy theo chính sách, sau đó giải phóng các tài nguyên client/pool/executor nếu ứng dụng quản lý chúng. Không đóng shared client sau từng lần gọi.

**Giới hạn pool không đồng nghĩa giới hạn tất cả request.** Pool giới hạn số kết nối, còn số request đồng thời có thể khác (đặc biệt trên HTTP/2). Nên có giới hạn concurrent calls, queue, và backpressure tại lớp tích hợp. Apache cung cấp giới hạn per-route trực tiếp; OkHttp có `Dispatcher` cho các cuộc gọi bất đồng bộ; với JDK nên quản lý concurrency ở tầng ứng dụng khi cần.

## 5. Những khác biệt quyết định độ tin cậy

### 5.1. Timeout phải chỉ rõ phạm vi

| Pha/giới hạn | JDK HttpClient | Apache HttpClient 5 Classic | OkHttp |
|---|---|---|---|
| Thiết lập kết nối mới | `HttpClient.Builder.connectTimeout` | `ConnectionConfig.connectTimeout` | `connectTimeout` |
| Chờ lấy connection từ pool | Không có API per-request tương ứng được công khai trực tiếp | `RequestConfig.connectionRequestTimeout` | Không có timeout “lease” tương đương về mặt API |
| Đợi/đọc phản hồi | Timeout của request; body handler và cơ chế nhận dữ liệu quyết định cách hoàn thành | `RequestConfig.responseTimeout`; socket timeout có thể cấu hình riêng | `readTimeout` |
| Ghi request body | Không có setter write-timeout riêng như OkHttp | Phụ thuộc socket/configuration và mô hình I/O | `writeTimeout` |
| Giới hạn toàn bộ một lần gọi | `HttpRequest.timeout` cho yêu cầu tương ứng; kiểm tra semantics khi xử lý streaming/cancel | Thường cần deadline/cancellation ở tầng ứng dụng khi muốn bao trùm cả các pha | `callTimeout` trên toàn `Call` |

Ví dụ yêu cầu nghiệp vụ phải có kết quả trong tối đa **8 giây**: chỉ đặt connect timeout 3 giây và read timeout 5 giây **chưa đủ** để bảo đảm tổng thời gian dưới 8 giây nếu có thêm DNS, chờ pool, nhiều lần đọc, redirect hoặc retry. Thiết kế nên có một **deadline end-to-end** ở tầng gọi, phân bổ ngân sách thời gian cho mỗi attempt và dừng retry khi không còn đủ thời gian.

Cần xác minh timeout bằng test cố ý **chậm handshake, chậm header, chậm từng chunk body**; không suy ra kết quả chỉ từ tên cấu hình, vì semantics có thể khác giữa thư viện và phiên bản.

### 5.2. HTTP status và lỗi I/O là hai loại tín hiệu khác nhau

Cả ba thư viện thường cho phép lấy HTTP response khi server trả 4xx/5xx, thay vì tự động biến mọi status lỗi thành exception.

- **HTTP 2xx:** Xử lý payload theo hợp đồng API; 204 không có body, 206 chỉ là một phần nội dung.
- **HTTP 3xx:** Quyết định cho phép redirect hay không; phải chú ý thay đổi host, phương thức và header nhạy cảm.
- **HTTP 400/401/403/404/409/422:** Thường là lỗi yêu cầu hoặc nghiệp vụ; không retry mù quáng. 401 có thể gắn với quy trình làm mới token có giới hạn.
- **HTTP 408/429/502/503/504:** Có thể tạm thời; chỉ retry nếu phương thức/nghiệp vụ an toàn, còn ngân sách thời gian và chính sách server cho phép.
- **Lỗi I/O:** DNS failure, connection refused/reset, TLS handshake failure, timeout, request bị hủy. Phân loại để quyết định retry, alert và thông báo lỗi; lỗi chứng chỉ/TLS thường cần sửa cấu hình thay vì retry.

Nên quy lỗi về mô hình chung ở boundary, ví dụ `UpstreamHttpError(status, safeBody)`, `NetworkTimeout`, `TlsFailure`, `Cancelled`. Tránh giấu mọi trường hợp dưới một `RuntimeException("HTTP failed")` vì mất tín hiệu chẩn đoán và dẫn đến retry sai.

### 5.3. Retry cần chính sách riêng, không phụ thuộc vào “mặc định của thư viện”

Các thư viện có những cơ chế tự phục hồi/redirect/retry mặc định khác nhau tùy bản và cấu hình. Ví dụ, `retryOnConnectionFailure` của OkHttp hướng đến một số lỗi kết nối; **không phải** hợp đồng “tự retry mọi HTTP 500”. Apache có retry strategy cấu hình được, còn JDK có hành vi nội bộ riêng cho một số tình huống. Nếu ứng dụng cần cùng quy tắc trên ba backend, hãy triển khai/kiểm soát policy ở **lớp tích hợp** và rà soát retry có sẵn để tránh nhân đôi số attempt.

Một policy tham khảo:

1. Chỉ retry thao tác có tính idempotent theo hợp đồng thực tế: thường là GET/HEAD; với PUT/DELETE cần xem semantics server. POST chỉ retry khi có cơ chế an toàn như **idempotency key** được phía server hỗ trợ.
2. Chỉ retry lỗi thuộc danh sách được phê duyệt, chẳng hạn connection reset trước khi nhận kết quả, HTTP 429/502/503/504. Nếu request có thể đã được server xử lý nhưng client mất phản hồi, phải kiểm soát tác dụng phụ/trùng lặp.
3. Giới hạn **tổng số attempt** và deadline; dùng exponential backoff có jitter để tránh dồn tải; tôn trọng `Retry-After` (giây hoặc HTTP-date) khi có.
4. Không retry chứng chỉ sai, URL không hợp lệ, body không thể phát lại, 4xx nghiệp vụ hoặc request đã bị người dùng hủy.
5. Ghi metric `attempt_count`, `retry_reason`, `final_outcome`. Một request đã retry thành công vẫn nên được theo dõi như tín hiệu upstream bất ổn.

Ví dụ chính sách: `maxAttempts=3` **bao gồm lần gọi đầu**, backoff 200 ms rồi 400 ms kèm jitter, deadline nghiệp vụ 8 giây. Các con số chỉ là điểm bắt đầu để test với SLO thực tế; không có một bộ timeout/retry đúng cho mọi dịch vụ.

### 5.4. Xác thực, header, TLS, redirect

- **Header & URI:** Encode query parameter đúng chuẩn; không nối chuỗi trực tiếp với dữ liệu chưa encode. Tạo `Authorization: Bearer …` theo scope request hoặc qua interceptor/wrapper bảo đảm không rò sang host khác.
- **Token:** Làm mới token có kiểm soát đồng thời để tránh nhiều request cùng refresh; không tạo vòng lặp vô hạn khi server trả 401.
- **TLS:** Dùng xác thực chứng chỉ và hostname đúng chuẩn, truststore/mTLS khi đối tác yêu cầu. Không “sửa lỗi” bằng trust-all certificate hoặc tắt hostname verification.
- **Redirect:** Kiểm soát redirect qua domain khác, đặc biệt các request có Authorization, cookie hoặc body; cân nhắc tắt tự redirect đối với API cần quy tắc nghiêm ngặt.
- **Proxy:** Apache có nhiều lựa chọn cấu hình chi tiết; JDK và OkHttp cũng hỗ trợ proxy. Cần test cả CONNECT tunnel và xác thực proxy nếu môi trường doanh nghiệp sử dụng.

### 5.5. Streaming, bộ nhớ và giải phóng response

Ví dụ ở mục 3 đọc toàn bộ JSON thành chuỗi cho dễ hiểu. Cách này không phù hợp nếu đối tác trả file hàng trăm MB, JSON không giới hạn kích thước hoặc streaming vô thời hạn.

- JDK: cân nhắc `BodyHandlers.ofInputStream()` hoặc `ofFile()`; đóng stream sau khi dùng.
- Apache Classic: đọc `HttpEntity` theo stream/giới hạn kích thước, đóng response; với API async sử dụng mô hình consumer tương ứng.
- OkHttp: lấy stream từ `ResponseBody.byteStream()`, đọc có giới hạn và đóng `Response`.

Đặt giới hạn kích thước response, kiểm tra `Content-Type` và tránh deserialize JSON không giới hạn. Với body request không thể phát lại, cần loại trừ retry tự động hoặc thiết kế cách tái tạo body có kiểm soát.

## 6. Quan sát, đo lường và kiểm thử

Một client đáng tin cậy cần cho biết **đang chậm ở đâu**, không chỉ tổng thời gian gọi API.

| Tín hiệu | Cách khai thác |
|---|---|
| Tỷ lệ thành công và status theo endpoint | Tách 2xx, 4xx, 429 và 5xx; không biến mọi 4xx thành sự cố hạ tầng |
| Độ trễ p50/p95/p99 và timeout | Theo dõi theo upstream, method, loại tác vụ; phân biệt deadline nghiệp vụ với lỗi read/connect |
| Concurrency, connection pool, thời gian chờ pool | Đặc biệt hữu ích với Apache khi điều chỉnh max-total và per-route |
| DNS, connect, TLS, request/response | OkHttp `EventListener` cung cấp hook theo giai đoạn; Apache có context/interceptor và quan sát transport; JDK thường cần wrapper và instrumentation thích hợp |
| Số retry và tỷ lệ retry thành công | Phát hiện retry storm, upstream quá tải và nhân đôi attempt giữa nhiều tầng |
| Trace/correlation ID | Gắn span cho outbound call, truyền `traceparent` hoặc correlation header theo chuẩn hệ thống |

Bảo mật log: **không ghi token, Cookie, mật khẩu, secret, PII hoặc body nhạy cảm**. Nếu ghi URI cần che query parameter chứa bí mật. Gắn tag có cardinality thấp (route template thay vì ID thực) để tránh làm nổ hệ thống metric.

Dùng server giả lập như **MockWebServer** hoặc **WireMock** để kiểm thử cả ba client qua HTTP thật mà không phụ thuộc dịch vụ bên ngoài. Một bộ test có giá trị gồm:

| Tình huống giả lập | Điều cần xác minh |
|---|---|
| 200 JSON nhỏ và 204 không body | Đọc đúng status, xử lý body rỗng và charset |
| 400/401/429/503 với `Retry-After` | Phân loại lỗi, retry đúng policy, không ghi secret |
| Server chậm gửi header hoặc stream từng chunk rất chậm | Timeout thực tế và deadline tổng; hủy request có giải phóng tài nguyên |
| Server đóng socket giữa request/response | Xác định I/O error, kiểm tra tính an toàn khi retry |
| 50–200 request đồng thời tới nhiều host | Pool/concurrency, queue, socket, p95/p99 và giới hạn tài nguyên |
| TLS certificate không hợp lệ hoặc proxy từ chối | Không bỏ qua TLS, ghi nhận nguyên nhân và không retry vô hạn |
| Redirect khác host, body lớn, response không được đọc hết | Kiểm tra header nhạy cảm, bộ nhớ và việc hoàn trả kết nối |

Trong benchmark, dùng cùng payload, cùng server, cùng TLS/keep-alive/HTTP version, làm nóng JVM và connection pool, đo cả **latency distribution, throughput, CPU, allocation, open sockets**. Một phép đo một lần tại localhost không đủ cơ sở kết luận thư viện nào nhanh hơn trong production.

## 7. Lựa chọn theo tình huống

### Tình huống A — Dịch vụ Java đơn giản, gọi vài API chuẩn

**Ưu tiên đánh giá JDK HttpClient trước** nếu ứng dụng đã chạy JDK phù hợp, cần GET/POST, TLS, HTTP/2, async future cơ bản và không có yêu cầu pool/proxy quá đặc thù. Lợi ích chính là tránh thêm dependency và giữ API Java chuẩn; vẫn cần wrapper chung cho auth, error mapping, retry, observability.

### Tình huống B — Gateway tích hợp nhiều đối tác, tải lớn và giới hạn theo host

**Ưu tiên đánh giá Apache HttpClient 5** nếu cần quota kết nối theo route, thời gian chờ pool, proxy và kiểm soát transport chi tiết. Đặc biệt hữu ích khi một upstream chậm không được chiếm hết tài nguyên của các upstream khác. Nếu mục tiêu bao gồm HTTP/2/non-blocking, chọn nhánh Async phù hợp và benchmark riêng.

### Tình huống C — SDK hoặc dịch vụ muốn interceptor và hook sự kiện mạng

**Ưu tiên đánh giá OkHttp** nếu cần API ngắn, tích hợp header/auth qua interceptor, quan sát chi tiết các pha bằng `EventListener` và dùng HTTP/2 thuận tiện. Hãy thiết kế vòng đời `Call` và quy tắc cancellation/dispatcher rõ ràng, nhất là khi tích hợp với thread pool hoặc framework bất đồng bộ.

### Tình huống D — Ứng dụng dùng Spring

**Spring RestClient** là API HTTP đồng bộ ở tầng framework; có thể dùng request factory dựa trên JDK HttpClient hoặc Apache HttpComponents theo phiên bản Spring và dependency đã chọn. **Spring WebClient** là API reactive, thường đi với Reactor Netty. Không nên suy ra rằng ba thư viện trong bài có thể thay thế trực tiếp backend của WebClient chỉ bằng một cấu hình; cần kiểm tra adapter, mô hình concurrency và lifecycle thực tế.

Ở đây, hãy quyết định trước **mô hình xử lý của ứng dụng** (blocking, virtual threads, async future, reactive) và yêu cầu vận hành; sau đó mới chọn API/client transport phù hợp.

### Cây quyết định ngắn

```mermaid
flowchart TD
    A[Đã xác định tải, deadline và mô hình gọi?] --> B{Cần điều khiển pool / route / proxy sâu?}
    B -->|Có| C[Đánh giá Apache HttpClient 5]
    B -->|Không| D{Cần interceptor / EventListener chi tiết?}
    D -->|Có| E[Đánh giá OkHttp]
    D -->|Không| F[Đánh giá JDK HttpClient]
    C --> G[Kiểm thử lỗi mạng và benchmark]
    E --> G
    F --> G
    G --> H[Chọn theo SLO, bảo trì và độ phức tạp]
```

Nhánh này là **điểm khởi đầu để đánh giá**, không phải kết luận bắt buộc. Cùng một dự án có thể đạt SLO với cả ba thư viện.

## 8. Bài thực hành lựa chọn có kiểm chứng

**Đề bài:** Xây dựng một adapter gọi `GET /inventory/{sku}` và `POST /reservations` tới dịch vụ giả lập. Yêu cầu: deadline tổng 2 giây cho GET, giới hạn tối đa 3 attempt, response 429 có `Retry-After`, POST phải kèm idempotency key do server công nhận, không log token, tối đa 20 request đồng thời cho upstream.

Thực hiện lần lượt:

1. Viết giao diện ứng dụng `InventoryGateway` để mã nghiệp vụ không phụ thuộc JDK/Apache/OkHttp. Định nghĩa response thành công và các loại lỗi `Timeout`, `Unavailable`, `ClientError`, `Cancelled`.
2. Cài đặt một backend bằng JDK HttpClient, rồi thử Apache hoặc OkHttp. Tái sử dụng client, xử lý body đóng đúng và ánh xạ HTTP status rõ ràng.
3. Dùng mock server đưa ra 200, 429, 503, ngắt socket, response chậm 3 giây và 50 request đồng thời; ghi lại số attempt, latency p95 và số request thất bại.
4. Điều chỉnh pool/concurrency và retry để đáp ứng deadline. Nếu cả ba phù hợp, so sánh thêm độ đơn giản code, dependency và năng lực debug của nhóm.
5. Giải thích bằng số liệu vì sao lựa chọn cuối cùng thỏa yêu cầu, đồng thời chỉ rõ giới hạn khi upstream xử lý POST rồi mất phản hồi.

**Tiêu chí hoàn thành:** Không retry POST gây tác dụng phụ trùng lặp; GET dừng theo deadline; response được đóng khi lỗi; concurrency được giới hạn; log không có credential; các tình huống bất thường có metric/trace để chẩn đoán.

## 9. Những sai lầm hay gặp

- **Tạo HTTP client mỗi request:** Mất lợi thế pool, tăng TCP/TLS handshake và khó quản lý thread/socket.
- **Cho rằng HTTP 500 luôn ném exception:** Bỏ sót kiểm tra status, dẫn đến parse error mơ hồ hoặc trả kết quả sai.
- **Chỉ đặt connect timeout:** Request vẫn có thể chờ pool, nhận body chậm hoặc retry kéo dài.
- **Retry mọi POST:** Có thể tạo đơn hàng/giao dịch hai lần khi server đã xử lý nhưng response thất lạc.
- **Quên đóng response/body:** Cạn pool, tăng độ trễ và gây lỗi khó tái hiện dưới tải.
- **Đồng nhất async với reactive:** Callback/future không tự cung cấp backpressure, giới hạn concurrency hoặc cancellation xuyên suốt.
- **So Apache 4.x với code Apache 5.x:** Sai namespace/API; cấu hình timeout, retry và HTTP/2 có thể khác đáng kể.
- **Chọn thư viện vì “nhanh nhất” từ benchmark đơn lẻ:** Bỏ qua TLS, p99, failover, HTTP version, vận hành và độ phức tạp bảo trì.

## 10. Tổng kết kiến thức

- **JDK HttpClient** là lựa chọn nền tảng gọn, có sẵn trong JDK và đủ dùng cho nhiều ứng dụng Java thông thường.
- **Apache HttpClient 5** phù hợp khi cần quản lý pool/route/proxy và hành vi transport tinh chỉnh; phải chọn đúng Classic hay Async.
- **OkHttp** cung cấp API ngắn, interceptor và hook sự kiện hữu ích, đặc biệt khi cần quan sát chu trình gọi và HTTP/2.
- Dù chọn thư viện nào, độ tin cậy chủ yếu đến từ **deadline rõ ràng, retry có điều kiện, auth/TLS đúng, vòng đời response, giới hạn tải, metric/trace và test lỗi mạng**.

**Câu hỏi tự kiểm tra:** Vì sao `readTimeout = 5s` không đủ để bảo đảm một lệnh gọi hoàn thành trong 5 giây? Điều gì xảy ra nếu POST đã được server xử lý nhưng client nhận `connection reset`? Vì sao Apache `connectionRequestTimeout` có ý nghĩa khi connection pool bão hòa? Trả lời được ba câu hỏi này là bước quan trọng trước khi chọn thư viện cho hệ thống tích hợp thật.
