# OkHttpClient, Request, Response, Call và vòng đời lời gọi

Trong ứng dụng tích hợp dịch vụ, việc gửi một HTTP request không kết thúc khi nhận được status 200. Client còn phải quản lý kết nối, thời gian chờ, redirect, response body, callback, việc hủy request và xử lý lỗi khi body đang được đọc. **OkHttp** tổ chức các trách nhiệm này xoay quanh bốn đối tượng quan trọng: **OkHttpClient**, **Request**, **Call** và **Response**.

Bài học thuộc chương **OkHttp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là xây dựng HTTP client tin cậy: tạo URI/header/method đúng, thực thi request có xác thực, kiểm soát timeout/retry, quản lý kết nối, xử lý status và kiểm thử các tình huống mạng bất thường. Nội dung tập trung vào **vòng đời một lời gọi** và các quy tắc trực tiếp quyết định độ ổn định của ứng dụng.

Kết thúc bài học, bạn cần:

- Phân biệt vai trò, thời gian sống và trách nhiệm của **OkHttpClient**, **Request**, **Call**, **Response**, **ResponseBody** và **Callback**.
- Biết **execute()** và **enqueue()** khác nhau ở đâu; xử lý đúng HTTP status, IOException và callback.
- Giải thích vì sao **một Call chỉ được thực thi một lần**, nhưng một Call có thể gồm nhiều trao đổi HTTP do redirect hoặc authentication.
- Đọc hoặc đóng response body đúng cách để không giữ tài nguyên mạng.
- Cấu hình thời gian chờ, dispatcher và connection pool; hiểu quan hệ với số request đồng thời.
- Kiểm thử các trường hợp response lỗi, body bị cắt, cancel, timeout, redirect và retry không an toàn.

> **Phạm vi mã nguồn:** Các ví dụ Java dùng package **okhttp3** và API thông dụng trong OkHttp 4.x. OkHttp 5 giữ nhiều khái niệm/API cốt lõi nhưng có thể khác overload, artifact hoặc package của thành phần kiểm thử. Khi triển khai, sử dụng tài liệu và dependency của đúng phiên bản. Các host **api.example.com** chỉ để minh họa.

## 1. Bức tranh tổng thể: một client, nhiều request và nhiều call

| Thành phần | Vai trò | Chứa/điều khiển | Quy tắc vòng đời |
| --- | --- | --- | --- |
| **OkHttpClient** | HTTP client và cấu hình dùng chung | Connection pool, Dispatcher, timeout, TLS, proxy, cache, redirect, interceptor | Tạo có kiểm soát và **tái sử dụng** cho nhiều lời gọi. |
| **Request** | Mô tả yêu cầu HTTP | URL, method, headers, RequestBody tùy chọn, metadata | Có thể dùng để tạo nhiều Call, nếu nguồn body có thể phát lại. |
| **Call** | Một **logical operation** gửi Request | execute, enqueue, cancel, timeout, trạng thái thực thi | **Chỉ thực thi một lần** trên mỗi Call instance. |
| **Response** | Kết quả HTTP của Call | Status, headers, protocol, request, ResponseBody | **Đóng sau sử dụng**, bao gồm các nhánh status lỗi. |
| **ResponseBody** | Luồng byte nhận được | string, bytes, byteStream, source, close | Có tính **one-shot**; đọc một lần hoặc đóng. |
| **Callback** | Nhận kết quả async | onResponse, onFailure | Callback cần đóng Response khi nhận onResponse. |

~~~mermaid
flowchart LR
    C["OkHttpClient dùng chung"] --> K1["Call #1"]
    C --> K2["Call #2"]
    R["Request #1"] --> K1
    R2["Request #2"] --> K2
    K1 --> P1["Response #1"]
    K2 --> P2["Response #2"]
    P1 --> B1["ResponseBody"]
    P2 --> B2["ResponseBody"]
    C --- D["Dispatcher"]
    C --- L["ConnectionPool"]
~~~

**Request.Builder.build()** chỉ tạo dữ liệu mô tả. **client.newCall(request)** tạo một Call nhưng chưa gửi network request. Chỉ khi **execute()** hoặc **enqueue()** được gọi thì quá trình thực hiện mới bắt đầu.

### 1.1. Logical Call khác network exchange và connection

Một **Call** có thể:

- Trả dữ liệu từ cache hợp lệ mà không gửi request tới mạng.
- Gửi một HTTP exchange tới server.
- Theo redirect rồi gửi thêm exchange tới một URI khác, nếu chính sách cho phép.
- Phản hồi yêu cầu xác thực hoặc phục hồi một số lỗi kết nối qua nhiều exchange.
- Sử dụng kết nối từ connection pool hoặc thiết lập kết nối mới.

Vì vậy, **một Call không nhất thiết tương ứng đúng một TCP connection hoặc một HTTP exchange**. HTTP/2 còn cho phép multiplex nhiều stream trên một kết nối phù hợp. Khi đếm số lần gọi upstream, cần phân biệt logical operations với request thực sự gửi trên mạng.

### 1.2. OkHttp không tự hoàn thành nghiệp vụ

OkHttp gửi và nhận HTTP. Ứng dụng vẫn phải serialize DTO thành JSON, kiểm tra status, giải mã và validate response, phân loại lỗi nghiệp vụ, áp dụng timeout tổng, retry và idempotency phù hợp. **Response.isSuccessful()** không bảo đảm body là JSON hợp lệ hay dữ liệu đúng hợp đồng API.

## 2. Khởi tạo và dùng lại OkHttpClient

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

public final class PartnerClients {
    public static final OkHttpClient CATALOG =
            new OkHttpClient.Builder()
                    .connectTimeout(2, TimeUnit.SECONDS)
                    .readTimeout(5, TimeUnit.SECONDS)
                    .writeTimeout(5, TimeUnit.SECONDS)
                    .callTimeout(10, TimeUnit.SECONDS)
                    .followRedirects(false)
                    .build();

    private PartnerClients() {}
}
~~~

**OkHttpClient** được thiết kế để tái sử dụng. Một client giữ **ConnectionPool**, **Dispatcher** và các cấu hình chung, từ đó giảm chi phí TCP/TLS khi có nhiều request liên tiếp. Tạo **new OkHttpClient()** cho từng request làm khó kiểm soát tài nguyên, khiến nhiều pool/executor hoạt động độc lập và có thể tăng độ trễ.

| Thành phần dùng chung | Lợi ích |
| --- | --- |
| **ConnectionPool** | Có thể tái sử dụng socket phù hợp giữa các Call, giảm kết nối mới. |
| **Dispatcher** | Điều phối các Call bất đồng bộ, quản lý running/queued calls. |
| **TLS, proxy, DNS** | Tạo một chính sách mạng thống nhất cho upstream. |
| **Interceptors, Authenticator** | Thực thi hành vi chung về header, authentication, log/tracing. |
| **Timeout, redirect, cookie, cache** | Hạn chế khác biệt ngoài ý muốn giữa các vị trí gọi API. |

Nên có **client riêng** khi các upstream khác nhau đáng kể về TLS, proxy, certificate pinning, credential, pool hoặc chính sách redirect. **client.newBuilder()** có thể tạo cấu hình mới và vẫn chia sẻ một số tài nguyên với client gốc; cần hiểu rõ tài nguyên nào được chia sẻ trước khi quản lý lifecycle của từng client.

Không gọi **client.dispatcher().executorService().shutdown()**, **client.connectionPool().evictAll()** hoặc đóng cache sau từng request. Các thao tác đó dành cho giai đoạn **toàn bộ component không còn dùng client**, không phải cleanup cho mỗi Response. Ngược lại, **ResponseBody cần được đóng ở mỗi lần nhận**.

## 3. Request: URL, method, headers và RequestBody

Ví dụ GET:

~~~java
import okhttp3.Request;

Request request = new Request.Builder()
        .url("https://api.example.com/v1/products/42")
        .get()
        .header("Accept", "application/json")
        .header("X-Request-Id", "catalog-42")
        .build();
~~~

**Request** giữ ý định gửi HTTP, không tự chạy network I/O. Cùng một Request có thể được dùng để tạo các Call mới nếu body của nó là nguồn dữ liệu có thể phát lại.

### 3.1. Dùng HttpUrl để xây path và query

~~~java
import okhttp3.HttpUrl;
import okhttp3.Request;

HttpUrl base = HttpUrl.get("https://api.example.com/v1/");
String productId = "SKU/42";

HttpUrl url = base.newBuilder()
        .addPathSegment("products")
        .addPathSegment(productId)
        .addQueryParameter("expand", "stock")
        .build();

Request request = new Request.Builder().url(url).get().build();

System.out.println(url);
// https://api.example.com/v1/products/SKU%2F42?expand=stock
~~~

**addPathSegment** nhận dữ liệu thô rồi mã hóa đúng vị trí segment; **addQueryParameter** xây query bằng API riêng. Không ghép trực tiếp ID chứa **/**, **?**, **#** hoặc **%** vào chuỗi URL. Các overload nhận dữ liệu **đã encode** chỉ phù hợp nếu hợp đồng xác định chính xác trạng thái encoding của đầu vào.

**HttpUrl không tự chống SSRF** nếu ứng dụng cho phép người dùng quyết định scheme/host tùy ý. Với HTTP client tích hợp, nên cấu hình upstream cố định, kiểm tra ID theo nghiệp vụ; nếu phải chấp nhận URL động, cần allowlist host/scheme/port, kiểm tra địa chỉ IP thực tế và egress policy.

### 3.2. Header và addHeader khác nhau

~~~java
Request request = new Request.Builder()
        .url("https://api.example.com/v1/items")
        .header("Accept", "application/json")
        .header("Accept", "application/problem+json")
        .addHeader("X-Trace-Tag", "one")
        .addHeader("X-Trace-Tag", "two")
        .build();
~~~

**header(name, value)** đặt/thay thế giá trị cùng tên; **addHeader(name, value)** thêm giá trị nữa. Không vô tình tạo **Authorization** hoặc các header nhạy cảm trùng lặp. Các trường framing như **Content-Length** và transport như **Host** nên được HTTP stack xác định từ URL/body/giao thức, thay vì cố gắng tự sửa bằng một giá trị đoán trước.

### 3.3. Body và khả năng phát lại

Với POST/PUT/PATCH, **RequestBody** mang dữ liệu gửi tới server. Nguồn có thể là String, byte[], file hoặc stream tự sinh, và **không phải nguồn nào cũng có thể gửi lại được**. Nếu body tham chiếu InputStream chỉ đọc một lượt hoặc nội dung thay đổi giữa hai lần subscribe, tạo Call mới cũng không bảo đảm cùng nội dung.

Một retry/redirect có thể cần phát lại body. Hãy xác nhận **replayability** và **idempotency** của endpoint; với tạo đơn hàng/thanh toán, chỉ retry khi có cơ chế chống xử lý trùng hoặc cách tra cứu trạng thái đáng tin cậy.

## 4. Call: một đối tượng, tối đa một lần thực thi

~~~java
import okhttp3.Call;

Call call = PartnerClients.CATALOG.newCall(request);
~~~

Lúc này Call chưa được gửi. Có hai cách thực thi:

- **call.execute()**: thực thi đồng bộ và trả **Response** hoặc ném **IOException**.
- **call.enqueue(callback)**: xếp lịch bất đồng bộ; kết quả qua **Callback.onResponse** hoặc **Callback.onFailure**.

**Không được gọi execute/enqueue hai lần trên cùng Call**; lần sau thường gây **IllegalStateException: Already Executed**. Muốn thực hiện request mới, dùng **client.newCall(request)** hoặc **call.clone()**, sau khi đã đánh giá tính an toàn của việc gửi lại request.

~~~mermaid
stateDiagram-v2
    [*] --> Created: newCall
    Created --> RunningSync: execute
    Created --> QueuedAsync: enqueue
    QueuedAsync --> RunningAsync: Dispatcher chạy
    Created --> Cancelled: cancel
    QueuedAsync --> Cancelled: cancel
    RunningSync --> ResponseReady: Có HTTP response
    RunningAsync --> ResponseReady: onResponse
    RunningSync --> Failed: IOException
    RunningAsync --> Failed: onFailure
    RunningSync --> Cancelled: cancel
    RunningAsync --> Cancelled: cancel
    ResponseReady --> BodyClosed: đọc/close body
    BodyClosed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Sơ đồ mô tả các trạng thái khái niệm. **cancel** và phản hồi có thể xảy ra cạnh tranh; không suy rằng cancel luôn loại bỏ mọi callback sau đó hoặc rằng server chắc chắn hủy nghiệp vụ.

### 4.1. Vòng đời chi tiết

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Call as Call
    participant Pool as ConnectionPool
    participant API as Upstream
    App->>Call: newCall(Request)
    App->>Call: execute / enqueue
    Call->>Pool: Tìm hoặc tạo connection
    Pool-->>Call: Connection
    Call->>API: HTTP request
    API-->>Call: Status + headers
    Call-->>App: Response / onResponse
    Note over App: Body có thể chưa đọc xong
    App->>Call: Đọc hết hoặc close ResponseBody
    Call->>Pool: Giải phóng exchange
~~~

Một Call có thể đi qua DNS/TCP/TLS, cache, proxy, redirect, authentication và nhiều exchange. **Nhận status/header chưa chắc body đã được tiêu thụ**, nên connection chưa chắc rảnh để phục vụ yêu cầu kế tiếp.

## 5. execute(): ví dụ GET đồng bộ đúng vòng đời

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.HttpUrl;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class CatalogGateway {
    private final OkHttpClient client = new OkHttpClient.Builder()
            .connectTimeout(2, TimeUnit.SECONDS)
            .readTimeout(5, TimeUnit.SECONDS)
            .callTimeout(10, TimeUnit.SECONDS)
            .followRedirects(false)
            .build();

    public String getProduct(String productId) throws IOException {
        if (productId == null
                || !productId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }

        HttpUrl base = HttpUrl.get("https://api.example.com/v1/");
        HttpUrl url = base.newBuilder()
                .addPathSegment("products")
                .addPathSegment(productId)
                .build();

        Request request = new Request.Builder()
                .url(url)
                .header("Accept", "application/json")
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Catalog HTTP " + response.code());
            }

            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("Missing response body");
            }
            return body.string();
        }
    }
}
~~~

**try-with-resources** là phần không thể bỏ: **Response.close()** đóng ResponseBody ngay cả khi status là 404/503, việc đọc ném lỗi, hoặc code ứng dụng ném exception. Không chỉ close khi status 200.

**body.string()** tải toàn bộ nội dung vào bộ nhớ và phù hợp cho JSON/text nhỏ **đã có giới hạn kích thước**. Trong hệ thống thực, thêm parse/validate JSON, giới hạn body và mapping exception có ngữ nghĩa; không dùng String không giới hạn cho download vài GB.

### 5.1. HTTP 4xx/5xx không mặc nhiên là IOException

~~~java
try (Response response = client.newCall(request).execute()) {
    int status = response.code();

    if (status == 404) {
        // Tài nguyên không tồn tại theo hợp đồng API.
    } else if (status == 429) {
        String retryAfter = response.header("Retry-After");
        // Đánh giá chính sách retry/rate limiting.
    } else if (status >= 500) {
        // Lỗi upstream, phân loại theo 500/502/503/504...
    }
} catch (IOException ioError) {
    // Lỗi DNS, connect, TLS, timeout, body read hoặc I/O khác.
}
~~~

**OkHttp trả Response khi server thực sự trả status 4xx/5xx**. **IOException** mô tả vấn đề ở đường thực thi I/O, kể cả khi mạng ngắt giữa chừng. Lỗi timeout ở client **không phải HTTP 408/504** trừ khi có response chứa status tương ứng. Khi client mất response của POST, không tự kết luận server chưa xử lý request.

## 6. enqueue(): lời gọi bất đồng bộ và trách nhiệm Callback

~~~java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class AsyncCatalog {
    private final OkHttpClient client;

    public AsyncCatalog(OkHttpClient client) {
        this.client = client;
    }

    public void fetch(Request request) {
        client.newCall(request).enqueue(new Callback() {
            @Override
            public void onFailure(Call call, IOException error) {
                reportNetworkFailure(error);
            }

            @Override
            public void onResponse(Call call, Response response)
                    throws IOException {
                try (Response ignored = response) {
                    if (!response.isSuccessful()) {
                        reportHttpFailure(response.code());
                        return;
                    }

                    ResponseBody body = response.body();
                    if (body == null) {
                        reportNetworkFailure(
                                new IOException("Missing response body"));
                        return;
                    }

                    handlePayload(body.string());
                }
            }
        });
    }

    private void reportNetworkFailure(IOException error) {
        // Triển khai error mapping, không log credential.
    }

    private void reportHttpFailure(int code) {
        // Phân loại HTTP 4xx/5xx riêng.
    }

    private void handlePayload(String payload) {
        // Parse/validate dữ liệu nghiệp vụ.
    }
}
~~~

**enqueue()** trả quyền điều khiển sớm. Callback thường chạy trên worker do Dispatcher quản lý, không phải thread gọi ban đầu; đừng giả định có thể cập nhật trạng thái UI hoặc dữ liệu không thread-safe trực tiếp.

Điểm quan trọng:

- **onFailure** xuất hiện khi Call thất bại về I/O, timeout hoặc hủy trước khi có callback phản hồi tương ứng.
- **onResponse** xuất hiện cả với 404, 429, 503; code phải tự kiểm tra **response.code()**.
- **onResponse phải đóng response**, kể cả khi code nghiệp vụ gặp lỗi.
- Callback không nên thực hiện công việc blocking lâu hoặc xử lý CPU nặng làm nghẽn worker.
- Exception do code bên trong callback ném ra không mặc nhiên được chuyển thành một lần **onFailure** khác; cần cơ chế bắt/ghi nhận lỗi ứng dụng riêng.

### 6.1. So sánh execute và enqueue

| Thuộc tính | **execute()** | **enqueue(callback)** |
| --- | --- | --- |
| Khi hàm trả về | Khi có Response hoặc IOException. | Sau khi Call được xếp lịch. |
| Giao kết quả | Return Response / throw IOException. | Callback onResponse / onFailure. |
| Thread | Thread gọi bị chờ kết quả. | Worker từ Dispatcher xử lý. |
| Đóng Response | Caller của execute. | Callback onResponse. |
| Giới hạn Dispatcher async | Không xếp hàng theo cơ chế enqueue. | Giới hạn running/queued async calls. |
| Ảnh hưởng mã nghiệp vụ | Dễ viết tuần tự. | Phải thiết kế bàn giao kết quả/lỗi, cancel, thread safety. |

**Asynchronous API không tự làm mọi callback non-blocking**. Nếu callback đọc response bằng **body.string()**, quá trình đọc vẫn có thể chờ I/O và giữ một lượng dữ liệu lớn trong bộ nhớ.

## 7. Response và ResponseBody: chỉ tiêu thụ một lần

**Response** cung cấp status code, message, protocol, headers và request liên quan:

~~~java
try (Response response = client.newCall(request).execute()) {
    int status = response.code();
    boolean success = response.isSuccessful();
    String contentType = response.header("Content-Type");
    String retryAfter = response.header("Retry-After");
    okhttp3.HttpUrl finalUrl = response.request().url();
    okhttp3.Protocol protocol = response.protocol();
}
~~~

Khi client bật redirect, **response.request().url()** có thể phản ánh request dẫn đến response cuối. **priorResponse()**, **networkResponse()**, **cacheResponse()** hỗ trợ quan sát redirect/cache theo ngữ nghĩa OkHttp; không dùng chúng thay thế việc đóng body của response chính.

### 7.1. Đọc body theo API phù hợp

| API | Hành vi | Giới hạn |
| --- | --- | --- |
| **body.string()** | Tiêu thụ toàn body và decode thành String. | Không dùng thiếu size limit cho response lớn. |
| **body.bytes()** | Tiêu thụ toàn body thành byte[]. | Có thể tăng heap đáng kể. |
| **body.byteStream()** | Trả InputStream đọc dần. | Caller phải đọc/đóng stream. |
| **body.source()** | Okio BufferedSource đọc dần. | Cần hiểu quyền sở hữu và đóng tài nguyên. |
| **response.close()** | Đóng body, giải phóng resource liên quan. | Cần trên mọi nhánh, kể cả HTTP error. |

Body là **one-shot stream**. Sau khi gọi **string()** hoặc **bytes()**, không mong có thể đọc lại cùng body lần nữa. Nếu cần dùng nội dung nhiều lần, lưu nội dung nhỏ vào một đối tượng đã có giới hạn; với dữ liệu lớn, thiết kế xử lý từng phần.

Ví dụ sao chép response lớn tới OutputStream có giới hạn:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import okhttp3.Response;
import okhttp3.ResponseBody;

public static long copyBody(
        Response response, OutputStream output, long maxBytes)
        throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("Negative maxBytes");
    }
    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Missing response body");
    }

    byte[] block = new byte[16 * 1024];
    long total = 0;

    try (InputStream input = body.byteStream()) {
        int count;
        while ((count = input.read(block)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Response exceeds size limit");
            }
            output.write(block, 0, count);
            total += count;
        }
    }
    return total;
}
~~~

Hàm này **không đóng OutputStream** vì do caller sở hữu. Ở call site vẫn đặt **Response** trong try-with-resources. Khi ghi file thực tế, nên dùng tệp tạm, kiểm tra status/byte count/checksum rồi mới commit; nếu body ngắt dở, xóa dữ liệu tạm.

### 7.2. Content-Length không thay thế việc đếm byte

**body.contentLength()** có thể trả số byte được khai báo/biết trước hoặc **-1** khi không xác định. Server có thể không gửi Content-Length, dùng HTTP/1.1 chunked hoặc HTTP/2 DATA frames. Response có thể ngắt sau khi đã trả 200; dữ liệu đã giải nén có thể lớn hơn kích thước trên wire. Vì vậy, **không lấy status 200 hoặc Content-Length làm bằng chứng body đã nhận hoàn chỉnh**. Giới hạn cả byte thực nhận và dữ liệu sau giải nén nếu có.

## 8. Timeout, cancel và deadline

| Timeout | Phạm vi chính |
| --- | --- |
| **connectTimeout** | Thiết lập kết nối mạng tới peer theo HTTP transport. |
| **readTimeout** | Thời gian chờ đọc dữ liệu trong các thao tác socket/stream. |
| **writeTimeout** | Thời gian chờ ghi request body. |
| **callTimeout** | Ngân sách tổng cho một logical Call: DNS/connect/write/read và các follow-up nội bộ trong phạm vi của implementation. |
| **Call.timeout()** | Điều chỉnh timeout cho Call khi nghiệp vụ cần. |

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .writeTimeout(5, TimeUnit.SECONDS)
        .callTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

**Read timeout không phải tổng thời gian tải body**: nếu peer gửi byte cách nhau ít hơn ngưỡng, thao tác vẫn có thể kéo dài. **Call timeout** bao quát nhiều giai đoạn hơn, nhưng retry do **tầng ứng dụng** tự triển khai sẽ tạo nhiều Call mới; cần một deadline tổng ở tầng nghiệp vụ, không chỉ nhân thời gian chờ lên theo số attempts.

### 8.1. Hủy Call

~~~java
Call call = client.newCall(request);
call.enqueue(callback);

// Ví dụ: người gọi không còn cần kết quả.
call.cancel();

boolean cancelled = call.isCanceled();
boolean executed = call.isExecuted();
~~~

**cancel()** có thể được gọi khi Call đang xếp hàng hoặc đang gửi/nhận. Thao tác hủy và việc nhận response có thể chạy cạnh tranh; code xử lý callback phải chịu được trạng thái bị hủy nhưng kết quả đến rất gần thời điểm đó. **Cancel không rollback POST phía server**: khi mạng mất sau khi body đã gửi, server vẫn có thể hoàn tất nghiệp vụ.

### 8.2. Thử lại khác tạo Call mới

~~~java
Call first = client.newCall(request);
Call next = first.clone();
Call another = client.newCall(request);
~~~

Cả **clone()** và **newCall()** tạo Call có thể thực thi một lần, nhưng không tự triển khai retry policy. Trước khi thử lại phải xét **idempotency**, RequestBody có thể phát lại, status/exception có thể phục hồi, thời gian chờ, **Retry-After**, backoff/jitter và tổng số attempts. Đặc biệt, nếu POST tạo đơn hàng có response bị mất, retry thiếu idempotency key có thể tạo đơn trùng.

## 9. Dispatcher: điều phối lời gọi bất đồng bộ

~~~java
import okhttp3.Dispatcher;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(32);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
        .dispatcher(dispatcher)
        .build();
~~~

**Dispatcher** giữ async calls đang chạy và chờ, rồi sử dụng executor để thực thi chúng. Các giới hạn trong ví dụ là **giá trị minh họa**, không phải cấu hình tối ưu sẵn cho mọi ứng dụng. Nên đo độ trễ, quota upstream, sức chứa connection pool và số instance trước khi chọn.

| Cơ chế | Giới hạn điều gì? |
| --- | --- |
| **Dispatcher maxRequests** | Tổng số async calls được Dispatcher cho chạy đồng thời. |
| **Dispatcher maxRequestsPerHost** | Async calls chạy cùng host theo cơ chế Dispatcher. |
| **ConnectionPool** | Kết nối rảnh có thể được tái sử dụng, không phải rate limiter. |
| **Rate limiter** | Số request được bắt đầu theo thời gian/quota. |
| **Application bulkhead/semaphore** | Số tác vụ nghiệp vụ đồng thời ở ranh giới upstream. |
| **callTimeout/deadline** | Thời gian hoạt động của Call hoặc logical operation. |

Có thể quan sát **dispatcher.runningCallsCount()** và **dispatcher.queuedCallsCount()**. Giới hạn Dispatcher chủ yếu điều phối **enqueue()**, không nên mặc định rằng các call đồng bộ bằng **execute()** sẽ xếp hàng tương tự. Ngoài ra, queue chờ của dispatcher không thay thế cơ chế admission control/bounded queue ở tầng ứng dụng.

HTTP/2 có thể multiplex nhiều request trên một kết nối: **số request đang chạy không bằng số socket**. Khi upstream có quota chia sẻ giữa nhiều instance, cấu hình maxRequestsPerHost riêng ở mỗi client cũng chưa bảo đảm không vượt quota tổng.

## 10. Redirect, authentication và ranh giới an toàn

OkHttp có thể tự theo redirect và xử lý các follow-up network tùy cấu hình. Từ góc nhìn nghiệp vụ, mỗi hop mới có thể thay đổi **URI đích**, **method/body** và **host được nhận credential**.

| Tình huống | Rủi ro/quyết định |
| --- | --- |
| **301/302/303** | Method có thể thay đổi theo giao thức/thư viện, đặc biệt POST → GET. |
| **307/308** | Method thường được giữ; body có thể phải phát lại. |
| **401/407** | Authenticator có thể tạo request tiếp theo; cần tránh vòng lặp và kiểm soát credential. |
| **Redirect sang host khác** | Nguy cơ SSRF, rò Authorization/Cookie/body hoặc TLS downgrade. |
| **Kết nối đứt rồi phục hồi** | Không được suy rằng mọi RequestBody đều có thể phát lại. |
| **HTTP 429/503 + Retry-After** | Chỉ retry theo chính sách có giới hạn, idempotency và deadline. |

Nếu yêu cầu **kiểm tra URI đích trước từng redirect**, cấu hình **followRedirects(false)** rồi đọc status/Location và quyết định mỗi hop trong gateway. Không dựa vào việc **kiểm tra final URL sau khi Call đã hoàn tất**, vì lúc đó request có thể đã đến host không được phép.

### 10.1. Interceptor có thể quan sát nhiều mức khác nhau

**Application interceptor** thường quan sát logical Call; **network interceptor** chạy theo network exchange, có thể nhiều lần với redirect/auth hoặc không chạy khi cache trả kết quả không cần mạng.

~~~java
import java.io.IOException;
import okhttp3.Interceptor;
import okhttp3.Request;
import okhttp3.Response;

public final class ClientHeaderInterceptor implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        Request tagged = chain.request().newBuilder()
                .header("X-Client-Id", "integration-catalog")
                .build();
        return chain.proceed(tagged);
    }
}
~~~

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .addInterceptor(new ClientHeaderInterceptor())
        .build();
~~~

Không log **Authorization**, Cookie, signed URL hoặc response body nhạy cảm. Interceptor không được vô tình tiêu thụ response body rồi trả một Response với body đã bị đọc hết. Nếu interceptor tự gọi **proceed()** nhiều lần, phải tuân thủ contract của chain và xử lý đóng response trung gian; không tạo vòng lặp retry không giới hạn.

## 11. EventListener: quan sát đúng vòng đời

**EventListener** ghi nhận các giai đoạn như **callStart**, **dnsStart/dnsEnd**, **connectStart/connectEnd**, **requestHeadersStart**, **responseHeadersEnd**, **responseBodyEnd**, **callEnd** hoặc **callFailed** theo hoạt động thực tế. Nó giúp biết lỗi nằm ở DNS, TLS, connection, upload hay đọc response.

Ví dụ listener tối giản:

~~~java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.OkHttpClient;

public final class MeasuredClient {
    public static OkHttpClient create() {
        return new OkHttpClient.Builder()
                .eventListenerFactory(call -> new EventListener() {
                    private final long startNanos = System.nanoTime();

                    @Override
                    public void callEnd(Call call) {
                        long elapsed = System.nanoTime() - startNanos;
                        recordSuccess(elapsed);
                    }

                    @Override
                    public void callFailed(Call call, IOException error) {
                        recordFailure(error);
                    }
                })
                .build();
    }

    private static void recordSuccess(long nanos) {
        // Ghi metrics có giới hạn cardinality.
    }

    private static void recordFailure(IOException error) {
        // Phân loại transport failure; không log credential.
    }
}
~~~

Tạo listener riêng theo Call giúp giữ trạng thái đo riêng. Callback quan sát cần **gọn và thread-safe**, không thực hiện I/O chậm. **onResponse** chỉ có nghĩa callback đã nhận Response; **thời gian hoàn tất body** có thể muộn hơn rất nhiều, đặc biệt khi download/stream. Nên đo riêng time-to-headers, thời gian nhận body và tổng thời gian của logical Call.

### 11.1. Quan sát HTTP status khác callFailed

**callFailed** phản ánh lỗi I/O của Call. Một response **503** hoàn chỉnh vẫn có thể kết thúc Call ở mức transport bình thường và không tự biến thành callFailed. Để đo tỉ lệ lỗi HTTP, phải đọc status từ Response hoặc từ các hook có thông tin status/headers. Đừng cộng dồn HTTP 5xx với lỗi network mà không phân loại.

## 12. Trách nhiệm cleanup theo từng kết quả

| Kết quả | Caller nhận | Cleanup và xử lý |
| --- | --- | --- |
| Request/Call mới tạo | Chưa có HTTP response. | Chưa mở body để đóng. |
| execute đang chờ | Thread gọi đợi. | Timeout/cancel nếu quá hạn. |
| enqueue đang chờ Dispatcher | Callback chưa được gọi. | Hủy khi không còn cần, giới hạn số tác vụ pending. |
| 2xx với body | Response, ResponseBody. | Đọc đủ hoặc đóng; validate dữ liệu. |
| 4xx/5xx | Vẫn có Response. | Đóng body, phân loại lỗi, xét Retry-After. |
| DNS/connect/TLS timeout | IOException hoặc onFailure. | Không có Response chính để close; ghi nhận loại lỗi mạng. |
| Status 200 rồi body bị cắt | Response tồn tại, đọc body thất bại. | Đóng body, dọn dữ liệu tạm, không báo thành công. |
| Call bị cancel | Có thể kết thúc lỗi hoặc gần hoàn tất. | Không để callback cập nhật trạng thái đã hủy; không giả định server rollback. |
| Callback code ném lỗi | Lỗi ứng dụng trong callback. | Bắt/ghi nhận theo tầng xử lý, bảo đảm close response. |

Trong cả sync và async, **rò rỉ ResponseBody có thể giữ connection và gây áp lực pool**. Khi gặp hiện tượng request mới bị chậm, phải kiểm tra các response cũ đã được đóng hay chưa, không chỉ tăng số connection.

## 13. Kiểm thử với MockWebServer

**MockWebServer** thuộc hệ sinh thái OkHttp, hỗ trợ tạo HTTP response có status, header, body, độ trễ hoặc lỗi kết nối để kiểm tra client. Dùng artifact và version phù hợp với OkHttp. Ví dụ sau theo API MockWebServer phổ biến của OkHttp 4.x và JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class OkHttpLifecycleTest {
    @Test
    void sendsGetAndReadsBody() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"42\"}"));
            server.start();

            OkHttpClient client = new OkHttpClient();
            Request request = new Request.Builder()
                    .url(server.url("/v1/products/42"))
                    .header("Accept", "application/json")
                    .get()
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertNotNull(response.body());
                assertEquals("{\"id\":\"42\"}", response.body().string());
            }

            RecordedRequest sent =
                    server.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals("/v1/products/42", sent.getPath());
        }
    }
}
~~~

Đây là **integration test của request thực tế**, cho phép kiểm tra số lần request được gửi, path, method và header. Với OkHttp 5, một số test API/package có thể khác nên cần điều chỉnh theo phiên bản thực tế của dự án.

### 13.1. Ma trận kiểm thử vòng đời

| Kịch bản | Kết quả phải xác minh |
| --- | --- |
| GET 200, body nhỏ | Nhận đúng status/body; Response được đóng. |
| GET 404/429/503 | Đi vào nhánh Response, phân loại HTTP status, close body. |
| HTTP response lỗi có body lớn | Không tải toàn bộ nội dung không giới hạn; không rò connection. |
| Server gửi 200 rồi ngắt giữa body | Không coi 200 là thành công; exception khi đọc body được xử lý. |
| Server chậm gửi header/body | Phân biệt connect/read/call timeout; request không treo vô hạn. |
| enqueue có response | onResponse chạy, status được kiểm tra, Response được đóng. |
| enqueue lỗi DNS/TCP/TLS | onFailure được gọi; không tạo Response giả. |
| Call bị cancel khi đang chờ/chạy | Không cập nhật trạng thái không còn hợp lệ; tài nguyên được giải phóng. |
| Thực thi cùng Call hai lần | Lần thứ hai bị từ chối; chỉ Call mới được chạy. |
| Hai Call tạo từ cùng GET Request | Mỗi Call có vòng đời riêng. |
| Redirect sang host không cho phép | Không phát request sang host mới và không lộ credential. |
| POST timeout sau khi server ghi | Không retry thành hai tác dụng phụ nếu thiếu idempotency. |
| Nhiều async calls đồng thời | Dispatcher running/queued counts và upstream capacity hợp lý. |
| Dùng client chung liên tiếp | Connection reuse khả dụng khi transport cho phép. |

**Đếm số request server thực nhận** quan trọng hơn chỉ kiểm tra response cuối cùng khi thử redirect hoặc retry. Một 200 cuối cùng có thể che đi nhiều lần request thừa trước đó.

### 13.2. Test Callback bằng CompletableFuture có timeout

~~~java
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;

CompletableFuture<Integer> completed = new CompletableFuture<>();

Call call = client.newCall(request);
call.enqueue(new Callback() {
    @Override
    public void onFailure(Call call, IOException error) {
        completed.completeExceptionally(error);
    }

    @Override
    public void onResponse(Call call, Response response) {
        try (Response ignored = response) {
            completed.complete(response.code());
        }
    }
});

int status = completed.get(3, TimeUnit.SECONDS);
~~~

Trong test, **get(timeout, unit)** giúp tránh treo vô hạn. Khi API ứng dụng bọc Call bằng Future, cần **truyền cancellation từ Future sang Call.cancel()**; nếu không, caller hủy Future nhưng HTTP request có thể vẫn chạy. Callback vẫn phải close Response ngay cả khi Future đã bị cancel trước đó.

## 14. Checklist triển khai production

1. **Một OkHttpClient có vòng đời rõ ràng cho upstream phù hợp**; tái sử dụng pool và Dispatcher.
2. **Request xây từ URL tin cậy**, path/query variables encode và validate đúng hợp đồng.
3. **Mỗi Call chỉ execute/enqueue một lần**; clone/newCall không tự làm retry an toàn.
4. **Xử lý HTTP 4xx/5xx riêng với IOException**, đọc Retry-After khi cần.
5. **ResponseBody phải được tiêu thụ hoặc đóng trên mọi nhánh**, kể cả callback/exception/status lỗi.
6. **Giới hạn body**; dùng streaming cho tải lớn, không buffer toàn response không biết kích thước.
7. **Timeout phù hợp với nghiệp vụ**, có deadline tổng nếu ứng dụng tự tạo nhiều Call do retry.
8. **Quản lý cancel và callback race**; không coi cancel là rollback server.
9. **Giới hạn async concurrency và rate** bằng Dispatcher kết hợp bulkhead/rate limiter nếu cần.
10. **Kiểm soát redirect/credential**, đặc biệt khi Location trỏ sang host khác.
11. **Quan sát logical Call, network events, status và body duration**; không log token hoặc URL nhạy cảm.
12. **Kiểm thử lỗi mạng và vòng đời tài nguyên** bằng MockWebServer và đếm số request thực gửi.

**Ghi nhớ:** **OkHttpClient** là client/tài nguyên dùng chung; **Request** là mô tả HTTP; **Call** là một lần thực thi đồng bộ hoặc bất đồng bộ; **Response** trả metadata và body; còn **ResponseBody** là luồng cần được tiêu thụ hoặc đóng. Nắm vững các ranh giới này giúp tránh rò connection, xử lý chính xác lỗi mạng và ngăn việc retry gây tác dụng phụ.

### Tài liệu tham khảo

- [OkHttp — Official Documentation](https://square.github.io/okhttp/) — tổng quan thư viện và các API.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/) — đồng bộ, bất đồng bộ và vòng đời Call.
- [OkHttp — Connections](https://square.github.io/okhttp/features/connections/) — connection pooling và HTTP/2.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — application/network interceptors.
- [OkHttp — Events](https://square.github.io/okhttp/features/events/) — EventListener và các mốc thực thi.
- [OkHttp — Recipes](https://square.github.io/okhttp/recipes/) — request/response/body/streaming.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP status, method, redirect và idempotency.
