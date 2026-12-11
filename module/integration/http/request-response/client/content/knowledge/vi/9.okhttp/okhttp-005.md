# Application interceptor và network interceptor

Khi triển khai HTTP client bằng **OkHttp**, một ứng dụng có thể cần gắn correlation ID, ghi log thời gian gọi API, theo dõi retry/redirect, đo số lần thực sự ra mạng hoặc kiểm tra headers của response. Cùng một đoạn logic đặt ở **application interceptor** và **network interceptor** có thể chạy số lần khác nhau và nhìn thấy request/response khác nhau.

Ví dụ, một GET được trả hoàn toàn từ HTTP cache sẽ đi qua application interceptor nhưng **không đi qua network interceptor**. Một GET bị redirect hai lần thường chỉ đi qua application interceptor một lần, trong khi network interceptor có thể thấy ba lần trao đổi HTTP. Nếu dùng các lần gọi interceptor để đếm request nghiệp vụ hoặc gắn idempotency key, nhầm lẫn này dẫn đến metric sai và hành vi khó dự đoán.

Bài thuộc chương **OkHttp** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, hướng đến thiết kế HTTP client tích hợp dịch vụ tin cậy: URI, headers, xác thực, timeout, retry, connection pooling, quan sát và kiểm thử tình huống mạng bất thường. Bài tập trung vào cơ chế interceptor trong OkHttp, sử dụng ví dụ Java với API phổ biến của **OkHttp 4.12.x**; khi dùng OkHttp 5.x cần chọn artifact, phiên bản và kiểm tra API tương ứng.

> **Nguyên tắc nền tảng:** application interceptor quan sát và can thiệp ở **ranh giới một OkHttp call**; network interceptor quan sát **mỗi HTTP exchange thực sự đi qua mạng**. Không được tự suy ra rằng một lần gọi `Interceptor.intercept()` tương đương một request trên dây hoặc một transaction nghiệp vụ đã thành công.

## 1. Phân biệt call, HTTP exchange và interceptor

Một **Call** trong OkHttp biểu diễn yêu cầu mà ứng dụng gửi qua `OkHttpClient.newCall(request)`. Call có thể kết thúc sau một HTTP exchange hoặc phát sinh thêm exchange vì redirect, xác thực lại hay cơ chế khôi phục kết nối. HTTP cache có thể cung cấp response mà không cần exchange mạng.

Một **HTTP exchange** là một lần gửi request và nhận response ở tầng HTTP với một endpoint cụ thể. Các exchange của cùng một Call có thể sử dụng một connection hoặc nhiều connection, phụ thuộc connection pool, route, giao thức HTTP/1.1 hay HTTP/2 và trạng thái mạng.

**Interceptor** là thành phần thực thi logic xung quanh `chain.proceed(request)`. Nó có thể quan sát hoặc sửa request, đọc metadata của response, xử lý lỗi I/O và ghi metric. Thứ tự các interceptor trong cấu hình quan trọng vì mỗi interceptor bọc phần chain nằm phía sau.

| Khái niệm | Đơn vị cần đếm | Ý nghĩa |
| --- | --- | --- |
| Logical operation | ID nghiệp vụ như `order-42` | Một tác vụ của ứng dụng; có thể gồm nhiều OkHttp Call |
| OkHttp Call | `newCall(request)` rồi `execute()` hoặc `enqueue()` | Một lời gọi OkHttp với retry/redirect/cache nội bộ theo chính sách |
| Network exchange | Một request thực sự gửi đến server | Có thể nhiều hơn hoặc bằng 0 so với số Call |
| Connection | Kênh TCP/TLS, hoặc kết nối tương ứng của transport | Có thể tái sử dụng và phục vụ nhiều exchange |
| Application interceptor invocation | Một lần chạy trong chuỗi application interceptor của Call | Phù hợp đo yêu cầu ở cấp Call |
| Network interceptor invocation | Một lần chạy trong chuỗi network interceptor của một exchange | Phù hợp quan sát các trao đổi thực sự ra mạng |

**OkHttp không mặc định tự retry mọi status lỗi**. Redirect và một số lỗi kết nối có thể được xử lý theo cấu hình; status như `503` không đồng nghĩa luôn được thử lại. Quyết định retry ứng dụng còn phải tính an toàn/idempotency của method và body.

## 2. Vị trí trong interceptor chain

Mô hình khái niệm theo cách tổ chức thường thấy của OkHttp 4.x:

```mermaid
flowchart TD
    A[Ứng dụng gọi newCall và execute/enqueue] --> B[Application interceptors]
    B --> C[Retry / follow-up, ví dụ redirect hoặc 401]
    C --> D[Bridge: bổ sung headers, cookies, gzip]
    D --> E{HTTP cache có trả lời được?}
    E -->|Có, cache hit| F[Response từ cache]
    E -->|Không hoặc cần validation| G[Chọn route và kết nối]
    G --> H[Network interceptors]
    H --> I[Gửi request đến server, nhận HTTP response]
    I --> H
    H --> E
    E --> D
    D --> C
    C --> B
    B --> J[Ứng dụng nhận response hoặc exception]
    F --> D
```

Đây là **sơ đồ giải thích**, không phải API cam kết tên/thứ tự từng lớp nội bộ trong mọi phiên bản. Điểm cần nhớ:

- Application interceptors nằm phía **ngoài** cơ chế cache, retry và redirect thông thường. Với một Call được thực thi, mỗi application interceptor trong danh sách thường chạy **một lần**, bất kể sau đó có bao nhiêu network exchange.
- Network interceptors nằm ở phía trao đổi mạng. Khi cache phục vụ response mà không cần gọi server, **network interceptor không chạy**.
- Khi follow redirect hoặc cần exchange mới, network interceptor có thể chạy thêm lần nữa với **URL và headers của lần gửi đó**.
- Logic nội bộ có thể thêm các header cần thiết, xử lý cookie, nén và giải nén trong suốt. Vì vậy metadata mà hai cấp interceptor nhìn thấy có thể khác nhau.
- Nếu DNS/TCP/TLS lỗi **trước khi tới được phần network interceptor**, interceptor mạng có thể không được gọi. Điều này khác với “mạng không có lỗi”.

### Ví dụ một Call, nhiều lần quan sát

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant AI as Application interceptor
    participant NI as Network interceptor
    participant S as HTTP server
    App->>AI: GET /old
    AI->>NI: proceed /old
    NI->>S: GET /old
    S-->>NI: 302 Location /new
    NI-->>AI: Follow-up nội bộ
    AI->>NI: Exchange tiếp theo /new
    NI->>S: GET /new
    S-->>NI: 200 OK
    NI-->>AI: Final response
    AI-->>App: 200 OK
```

Phần “follow-up nội bộ” trong sơ đồ thể hiện quá trình do OkHttp điều phối; application interceptor **không thực sự được gọi lại** và không có nghĩa nó chủ động gọi `proceed` lần hai. Khi tracing, cần phân biệt span ở cấp Call và span ở cấp từng network exchange.

## 3. Bảng so sánh application và network interceptor

| Tiêu chí | Application interceptor | Network interceptor |
| --- | --- | --- |
| Đăng ký | `OkHttpClient.Builder.addInterceptor(...)` | `OkHttpClient.Builder.addNetworkInterceptor(...)` |
| Phạm vi | Một OkHttp Call từ góc nhìn ứng dụng | Từng exchange ra mạng |
| Cache hit đầy đủ | **Có chạy** | **Không chạy** |
| Redirect/follow-up | Thường quan sát request ban đầu và response cuối | Có thể thấy từng request/response trung gian |
| Retry nội bộ do OkHttp | Không chạy lại cho từng exchange | Có thể chạy lại cho exchange mới |
| Request nhìn thấy | Ý định do application interceptor trước đó sửa | Request ở bước gần gửi ra mạng, sau xử lý nội bộ |
| Response nhìn thấy | Response đã đi qua các lớp bên trong, có thể đã được giải nén tự động | Network response của exchange, có thể còn compressed |
| Kết nối | `chain.connection()` thường không có | Có thể truy cập connection được chọn qua `chain.connection()` |
| `chain.proceed(...)` | Có thể short-circuit; có thể gọi nhiều lần nếu tuân thủ hợp đồng và đóng response cũ | Phải gọi **chính xác một lần**; không short-circuit |
| Phù hợp | Header dùng cho toàn Call, correlation ID, đo latency ở cấp Call, policy chung | Log/metric từng exchange, protocol/connection, headers thực gửi |
| Không phù hợp | Đếm số request thực sự đi qua mạng, quan sát từng redirect | Tạo một operation ID mới cho mỗi exchange, xử lý response cache hit |

Cả hai loại đều chạy trên luồng thực thi Call và có thể ảnh hưởng độ trễ. Interceptor không mặc nhiên được chạy trên một executor chuyên dụng riêng; không đặt thao tác blocking kéo dài hoặc phân tích payload nặng trong interceptor mà không có kiểm soát.

### Cần hiểu chính xác chữ “một lần”

Tài liệu OkHttp mô tả application interceptors chạy một lần đối với một Call theo cơ chế follow-up/cache tiêu chuẩn. Tuy nhiên, nếu **chính application interceptor** tự gọi `proceed` nhiều lần, hoặc ứng dụng tạo Call mới, sẽ có những lần chạy thêm ở chuỗi bên trong. Không dùng câu “chỉ một lần” để ngầm bảo đảm exactly-once ở tầng nghiệp vụ.

Network interceptor nhìn thấy exchange do OkHttp thực hiện **sau khi có connection phù hợp**; nếu toàn bộ call thất bại ở DNS hoặc connect, nó có thể không chạy lần nào. Vì vậy không được dùng “network interceptor không ghi log” làm bằng chứng ứng dụng không cố gọi API.

## 4. Đăng ký và tái sử dụng một OkHttpClient

Một instance `OkHttpClient` nên được chia sẻ giữa nhiều request để tái sử dụng dispatcher, connection pool và thread resources. Cần đăng ký interceptor khi tạo client, không tạo builder/client mới cho mỗi request.

Ví dụ Java với API OkHttp 4.12.x:

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class CatalogGateway {
    private final OkHttpClient client = new OkHttpClient.Builder()
            .addInterceptor(chain -> {
                Request original = chain.request();
                String requestId = original.header("X-Request-ID");
                if (requestId == null || requestId.isBlank()) {
                    requestId = UUID.randomUUID().toString();
                }

                Request decorated = original.newBuilder()
                        .header("X-Request-ID", requestId)
                        .build();

                // Một lần gọi cho toàn Call, cả khi response đến từ cache.
                return chain.proceed(decorated);
            })
            .addNetworkInterceptor(chain -> {
                Request request = chain.request();
                long start = System.nanoTime();

                try {
                    Response response = chain.proceed(request);
                    long millis = TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start);

                    // Chỉ log host, status và thời gian; không log token/query.
                    System.out.printf("network host=%s status=%d durationMs=%d%n",
                            request.url().host(),
                            response.code(),
                            millis);
                    return response;
                } catch (IOException error) {
                    // Ghi loại lỗi an toàn; không biến lỗi mạng thành HTTP 500 giả.
                    System.err.println(
                            "network exchange failed: " +
                            error.getClass().getSimpleName());
                    throw error;
                }
            })
            .connectTimeout(2, TimeUnit.SECONDS)
            .readTimeout(3, TimeUnit.SECONDS)
            .callTimeout(5, TimeUnit.SECONDS)
            .build();

    public String getProduct(String id) throws IOException {
        // Ví dụ giả định id đã được kiểm tra/encode theo hợp đồng API.
        Request request = new Request.Builder()
                .url("https://catalog.example/products/" + id)
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            if (!response.isSuccessful()) {
                throw new IOException("Catalog HTTP " + response.code());
            }
            if (response.body() == null) {
                throw new IOException("Catalog returned no body");
            }
            return response.body().string();
        }
    }
}
```

**Nhận xét về mã mẫu:**

- `X-Request-ID` được tạo tại application interceptor, nên các exchange nội bộ của cùng Call có thể chia sẻ một định danh tương quan. Trong sản phẩm thật, nên dùng cơ chế tracing thống nhất và bảo đảm không làm lộ ID nhạy cảm.
- Network interceptor đo khoảng thời gian thực thi `proceed` của exchange, thường phản ánh tới khi nhận response headers. **Nó không nhất thiết bao gồm thời gian ứng dụng đọc hết response body** sau khi `proceed` trả về.
- `Response` được đóng bằng `try-with-resources` ở phía caller. Đọc body bằng `string()` phù hợp cho dữ liệu nhỏ và có giới hạn, **không phù hợp với file hoặc stream lớn** vì sẽ nạp nội dung vào bộ nhớ.
- Ví dụ xác thực HTTP status trước khi đọc body, nhưng xử lý lỗi thực tế nên parse error body có giới hạn, xét headers (ví dụ `Retry-After`) và thông tin nghiệp vụ.
- `callTimeout` giới hạn toàn bộ thời gian Call theo cơ chế OkHttp, còn `connectTimeout`/`readTimeout` áp cho các giai đoạn tương ứng. Một retry/follow-up nội bộ cũng tiêu thụ ngân sách `callTimeout`.
- Các interceptor lambda được chia sẻ giữa các thread. Nếu bổ sung bộ đếm/cache/state, sử dụng cấu trúc thread-safe hoặc ghi dữ liệu vào request/tag; không đặt ID hiện tại trong một field mutable toàn cục.

**Đừng nhầm thời gian interceptor với SLA của ứng dụng.** Một chuỗi gọi nhiều dịch vụ có thể mất thời gian ngoài Call, ví dụ xếp hàng ở executor, xử lý JSON, hoặc chạy retry ở tầng nghiệp vụ. Đo thêm end-to-end latency ở nơi phù hợp.


## 5. Quy tắc `chain.proceed()`: khác biệt quan trọng nhất

Ở cả hai loại interceptor, `chain.proceed(request)` chuyển quyền xử lý cho phần chuỗi phía sau và trả về `Response` hoặc ném `IOException`. Nhưng hợp đồng của hai cấp interceptor không giống nhau.

### Application interceptor: có thể short-circuit hoặc thử nhiều lần khi thật sự cần

Application interceptor **được phép** không gọi `proceed` và tự trả response theo một cơ chế có kiểm soát (ví dụ trả một fallback đã xác định). Nó cũng có thể gọi `proceed` nhiều lần, nhưng phải đóng response trước khi thử lại và phải hiểu idempotency, deadline, retry policy.

Ví dụ **chỉ minh họa việc gắn header và chuyển tiếp**, không tự retry:

```java
import okhttp3.Interceptor;
import okhttp3.Request;
import okhttp3.Response;

import java.io.IOException;

public final class ClientVersionInterceptor implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        Request request = chain.request().newBuilder()
                .header("X-Client-Version", "catalog-gateway/1")
                .build();

        return chain.proceed(request);
    }
}
```

Nếu muốn implement fallback synthetic response, ứng dụng phải tạo `Response` với request, protocol, code, message và body/headers phù hợp; đây không phải lý do để che lỗi mạng bằng response `200` giả. Với thao tác có tác dụng phụ, không được tạo response “thành công” khi chưa biết server đã xử lý.

**Ví dụ sai khi retry thủ công:**

```java
Response first = chain.proceed(request);
if (first.code() == 503) {
    return chain.proceed(request); // Sai: response cũ còn mở.
}
return first;
```

Response đầu phải được đóng trước khi gọi `proceed` lần tiếp. Dù đã đóng, **retry 503 không tự động an toàn**: phải xem method/body có thể gửi lại, header `Retry-After`, retry budget, idempotency key và tình huống server đã xử lý trước khi lỗi. Cách tổ chức tốt thường là để một tầng retry policy độc lập điều khiển số attempts và quan sát, thay vì tự viết retry phức tạp trong mọi interceptor.

### Network interceptor: phải gọi `proceed` đúng một lần

Network interceptor phải chuyển request đi tiếp **chính xác một lần** trong mỗi invocation. Không được tự return synthetic response mà không gọi `proceed`, không được gọi hai lần để retry. Nó chạy khi đã có bối cảnh network exchange và có thể truy cập connection thông qua `chain.connection()`.

Ví dụ:

```java
import okhttp3.Connection;
import okhttp3.Interceptor;
import okhttp3.Request;
import okhttp3.Response;

import java.io.IOException;

public final class ProtocolObserver implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        Request request = chain.request();
        Connection connection = chain.connection();

        // Trong network interceptor, connection của exchange đã được chọn.
        String protocol = connection == null
                ? "unknown" : connection.protocol().toString();

        try {
            Response response = chain.proceed(request); // Chính xác một lần.
            System.out.printf("host=%s protocol=%s status=%d%n",
                    request.url().host(), protocol, response.code());
            return response;
        } catch (IOException failure) {
            // Không nuốt lỗi; caller cần biết exchange không hoàn tất.
            throw failure;
        }
    }
}
```

Không cố đổi scheme, host hoặc port của request sau khi OkHttp đã chọn connection: ở network interceptor, connection có thể đã được thiết lập cho một route cụ thể. Nếu cần thay đổi URL/route, thao tác đó thuộc tầng trước khi chọn connection, không phải logic network interceptor.

### Một response body phải có chủ sở hữu rõ ràng

- Interceptor không được gọi `response.body().string()` chỉ để log rồi trả nguyên response cho caller: `string()` tiêu thụ body một lần, caller không thể đọc lại bình thường.
- Không đóng `Response` ngay trước khi trả nó nếu caller còn cần đọc body.
- Nếu interceptor **thực hiện retry và bỏ response cũ**, nó phải đóng body/response cũ trước khi gọi `proceed` lại.
- Caller của `execute()` phải đóng `Response` bằng `try-with-resources`; với `enqueue()`, callback `onResponse` phải đóng sau khi sử dụng.
- Khi body lớn/streaming, tránh tải toàn bộ vào RAM để log. Nếu thật sự cần xem trước vài byte, dùng API như `peekBody(limit)` với giới hạn nhỏ và kiểm tra ảnh hưởng đến buffering/latency; không log token, cookie hoặc dữ liệu cá nhân.

## 6. Cache hit, revalidation và redirect: số lần interceptor có thể khác

Xét một client có đúng một application interceptor và một network interceptor. Bảng sau mô tả số lần chạy **điển hình trong điều kiện đã nêu**:

| Tình huống của một Call | Application interceptor | Network interceptor | Vì sao? |
| --- | ---: | ---: | --- |
| GET đầu tiên, gửi ra mạng thành công | 1 | 1 | Một exchange |
| GET thứ hai lấy từ cache còn mới | 1 | 0 | Không có exchange ra mạng |
| GET cache hết mới, server trả `304 Not Modified` | 1 | 1 | Có exchange xác thực cache; application có thể nhận representation được hợp nhất từ cache |
| GET redirect một lần từ `/old` đến `/new` | 1 | 2 | Hai exchange mạng |
| GET redirect hai lần rồi `200` | 1 | 3 | Ba exchange mạng |
| Kết nối thất bại ở DNS trước khi có exchange | 1 nếu Call đi qua interceptor | 0 | Network interceptor chưa được gọi |
| `Cache-Control: only-if-cached` nhưng không có dữ liệu trong cache | 1 | 0 | OkHttp có thể trả response `504` tại chỗ |
| Retry nội bộ tạo thêm một exchange | 1 | Tăng theo số exchange đi qua network chain | Application interceptor không tự chạy lại cho mỗi exchange |

Bảng không phải cam kết rằng mọi redirect đều được theo: còn phụ thuộc `followRedirects`, `followSslRedirects`, hạn chế số follow-up, status/URL và body có thể gửi lại. Tương tự, retry kết nối phụ thuộc phương thức, trạng thái kết nối, body có thể lặp lại và chính sách `retryOnConnectionFailure`. Một response được trả bởi custom application interceptor có thể ngăn mọi exchange mạng.

### Cache trong OkHttp cần được cấu hình

Một client **không tự cache response vào đĩa chỉ vì dùng GET**. Khi muốn cache HTTP, hãy cấu hình `okhttp3.Cache` và để server gửi các header caching phù hợp, ví dụ `Cache-Control: max-age=60`. Tác động của cache phụ thuộc method, headers, status, policy `Vary` và những điều kiện theo HTTP caching semantics.

```java
import java.io.File;
import okhttp3.Cache;
import okhttp3.OkHttpClient;

// cacheDir là thư mục riêng chỉ dùng cho một Cache instance;
// ứng dụng phải quản lý lifecycle và quyền truy cập.
File cacheDir = new File("http-cache");
Cache cache = new Cache(cacheDir, 10L * 1024L * 1024L);

OkHttpClient client = new OkHttpClient.Builder()
        .cache(cache)
        .addInterceptor(new ClientVersionInterceptor())
        .addNetworkInterceptor(new ProtocolObserver())
        .build();
```

Trong ứng dụng thật, nên dùng đường dẫn cache do cấu hình/OS cung cấp, đảm bảo quyền ghi và không dùng cùng một thư mục cho nhiều `Cache` đang hoạt động độc lập. Đóng cache khi ứng dụng shutdown và tránh cache thông tin nhạy cảm nếu chưa hiểu `Cache-Control: private/no-store` cùng chính sách bảo mật dữ liệu.

### Application response và network response có thể khác status

Giả sử cache có representation `200 OK` kèm ETag và đã hết hạn. OkHttp gửi GET có điều kiện tới server; server trả `304 Not Modified`. Khi đó:

- **Network interceptor** thấy exchange HTTP trả `304`.
- **Application interceptor** có thể thấy response cuối `200` với body lấy từ cache, sau khi OkHttp hợp nhất metadata của lần xác thực.
- `Response.networkResponse()` và `Response.cacheResponse()` (nếu có) cho thông tin về nguồn response; không nên nhìn chỉ một status trong log rồi kết luận hai interceptor bất nhất.
- Response do cache tạo tại chỗ có thể không có networkResponse; `only-if-cached` không thỏa mãn có thể được OkHttp biểu diễn bằng `504` **mà không hề có response từ gateway trên mạng**.

Nếu dashboard gộp status `504` của ứng dụng mà không phân biệt nguồn cache/local với network, đội vận hành có thể tưởng gateway thực sự đã timeout. Tốt hơn nên đo cả status **và nguồn response**.

### Redirect và request cuối

Với `followRedirects(true)`, application interceptor nhận response cuối sau khi OkHttp xử lý các follow-up đủ điều kiện. `response.request().url()` có thể phản ánh URL cuối, khác URL của request ban đầu được application interceptor quan sát. Thông tin follow-up có thể được tham chiếu qua `priorResponse()`, nhưng không coi đó là một danh sách đầy đủ của mọi sự kiện mạng hay mọi thất bại TCP.

Network interceptor thường thấy URL của mỗi exchange theo đúng thứ tự gửi. Nếu bạn cần đo số request thực tế do redirect, đo tại network interceptor hoặc instrumentation network event thích hợp; nếu cần đo trải nghiệm của người gọi, đo tại application interceptor/caller.

## 7. Bridge, headers, cookies và transparent gzip

OkHttp có các bước xử lý nội bộ trước khi phát request. Một số header như `Host`, `Connection`, `Accept-Encoding`, `Cookie`, `Content-Length` hoặc `Transfer-Encoding` có thể do thư viện bổ sung hoặc chuẩn hóa theo giao thức và body. Vì thế hai loại interceptor có thể quan sát khác nhau:

| Thành phần | Application interceptor | Network interceptor |
| --- | --- | --- |
| `Host` và framing headers | Có thể chưa có nếu ứng dụng không tự đặt | Thường đã được OkHttp điền/điều chỉnh trước khi gửi |
| `Cookie` từ `CookieJar` | Có thể chưa xuất hiện trong request do ứng dụng tạo | Thường thấy headers sau bước cookie handling |
| `Accept-Encoding: gzip` tự động | Có thể chưa xuất hiện | Thường thấy nếu OkHttp đang dùng transparent gzip |
| Response `Content-Encoding: gzip` | Có thể đã được OkHttp giải nén tự động | Có thể nhìn thấy response nén thực tế |
| Correlation header tự thêm vào application interceptor | Nhìn thấy trước khi `proceed` | Đi qua từng network exchange phù hợp nếu không bị follow-up policy loại bỏ |

**Transparent gzip** giúp OkHttp tự thêm `Accept-Encoding: gzip` trong điều kiện phù hợp, giải nén nội dung và thay đổi một số metadata response khi trả lên ứng dụng. Nếu cố tự đặt `Accept-Encoding` hoặc dùng `Range`, hành vi tự giải nén có thể khác. Đừng viết code giả định network interceptor và application interceptor luôn nhìn thấy cùng `Content-Length`, `Content-Encoding` hoặc cùng byte body.

Nếu cần **chữ ký HMAC của request** dựa trên headers/bytes cuối cùng, việc ký ở application interceptor có thể xảy ra **trước** khi OkHttp bổ sung các header tự động. Nhưng đặt chữ ký ở network interceptor cũng có ràng buộc: connection đã được chọn và retry/redirect có thể làm thay đổi đích/định dạng. Hợp đồng ký cần chỉ rõ các trường được canonicalize, body có thể đọc lặp lại hay không, và vị trí thực hiện ký; không tự ký “toàn bộ headers trên dây” khi thư viện còn có thể thay đổi chúng.

### Cookie và xác thực không chỉ là interceptor

- `CookieJar` là cơ chế OkHttp dành cho cookie; dùng khi cần quản lý cookie theo host/path/session, thay vì tự xây một global `Cookie` header không an toàn.
- `Authenticator` xử lý các phản hồi thách thức xác thực (như `401`; còn `proxyAuthenticator` liên quan `407`) theo hợp đồng OkHttp. Phân biệt nó với interceptor gắn token ban đầu.
- Token dùng chung giữa nhiều call cần cơ chế thread-safe và quản lý vòng đời. Không tạo token mới cho mỗi network exchange nếu token đó đại diện cho một logical operation.
- Khi redirect sang host khác, cần áp chính sách bảo mật với `Authorization`, cookie và custom secrets. Không cố gắn lại credential vào **mọi** URL chỉ vì network interceptor được chạy lại.
- Trace ID/correlation ID là dữ liệu kỹ thuật; **idempotency key** phải được sinh và giữ ổn định ở tầng nghiệp vụ cho các lần gửi lại cùng thao tác, không được tự sinh theo số exchange.

## 8. Đếm, đo thời gian và log: chọn đúng đơn vị

Một cấu hình phổ biến là gắn log ở cả hai cấp, nhưng phải đặt tên metric nhất quán:

| Metric/log | Vị trí khuyến nghị | Vì sao |
| --- | --- | --- |
| `client.call.started` / `client.call.completed` | Caller hoặc application interceptor | Đếm một Call, không phình theo redirect |
| `client.exchange.sent` | Network interceptor | Phản ánh exchange HTTP thực sự đi qua mạng |
| `client.exchange.status` | Network interceptor | Quan sát status trung gian như `302`/`304` |
| `client.call.final.status` | Application interceptor | Quan sát status cuối mà ứng dụng nhận |
| Cache hit/miss/revalidation | Dùng `networkResponse()`/`cacheResponse()` và metric cache | Tránh coi request cache hit là network exchange |
| DNS/TCP/TLS/connection acquire | `EventListener` hoặc transport instrumentation | Network interceptor không bao quát mọi giai đoạn kết nối |
| Body download duration | Caller/stream wrapper hoặc `EventListener` phù hợp | `proceed` có thể kết thúc trước khi đọc hết body |
| Retry attempts theo nghiệp vụ | Policy retry tại tầng nghiệp vụ | Một logical operation có thể gồm nhiều Call |
| HTTP request ID hoặc trace span | Instrumentation phù hợp với Call và exchange | Liên kết nhiều cấp mà không nhân đôi số tác vụ |

**Không đo “toàn bộ thời gian tải body” chỉ bằng `System.nanoTime()` xung quanh `chain.proceed()`.** Khi interceptor nhận một `Response` có body streaming, caller vẫn chưa tiêu thụ body; thời gian đo thường chưa bao gồm thời gian download, giải nén hoặc parse tất cả nội dung.

Để quan sát DNS, connect, TLS handshake, connection acquired/released, request/response headers và call failure, `okhttp3.EventListener` là API phù hợp hơn. EventListener có thể ghi được sự kiện ở mức vận chuyển mà interceptor HTTP không nhìn thấy. Tuy nhiên, event listener cũng cần đảm bảo **không làm chậm hoặc làm hỏng Call** khi ghi metric/log.

### An toàn khi log

- Không log toàn bộ `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, token trong query hoặc payload chứa dữ liệu cá nhân.
- Nếu dùng `HttpLoggingInterceptor` của artifact logging-interceptor, hãy cấu hình `redactHeader(...)` cho header nhạy cảm; chỉ bật `BODY` khi có nhu cầu được phê duyệt và môi trường kiểm soát.
- Với request/response có body streaming, duplex hoặc one-shot, không đọc trước body rồi cố gửi lại nếu thư viện không hỗ trợ.
- Dùng URL **route template** (ví dụ `/orders/{id}`) làm label metric thay vì URL mang ID cụ thể để tránh cardinality cao.
- Interceptor phải thread-safe. Dùng `AtomicInteger` hoặc metric registry an toàn; không dùng bộ đếm `int` không đồng bộ cho nhiều thread.

## 9. Lỗi mạng, cancellation và retry không biến thành response thành công

Application interceptor bao trùm `chain.proceed(...)` nên có thể ghi nhận lỗi `IOException` kể cả khi không có response. Network interceptor có thể không chạy nếu call thất bại khi phân giải DNS hoặc thiết lập connection; vì thế không nên chỉ đặt quan sát lỗi ở network interceptor.

```java
import okhttp3.Interceptor;
import okhttp3.Response;
import java.io.IOException;

public final class CallOutcomeInterceptor implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        long started = System.nanoTime();
        try {
            Response response = chain.proceed(chain.request());
            long ms = (System.nanoTime() - started) / 1_000_000L;
            System.out.printf("Call response code=%d headersAfterMs=%d%n",
                    response.code(), ms);
            return response;
        } catch (IOException failure) {
            // Timeout / reset không chứng minh server chưa xử lý nghiệp vụ.
            System.err.println("Call failed: " +
                    failure.getClass().getSimpleName());
            throw failure;
        }
    }
}
```

Lỗi `IOException` không có `Response` hoàn chỉnh. Không bịa ra response `500` hoặc `200` để làm im lỗi rồi khiến các tầng sau kết luận sai. Với request POST tạo thanh toán, lỗi read timeout hoặc connection reset **không chứng minh** server chưa commit; application cần operation ID, idempotency key được server hỗ trợ hoặc API đối soát trạng thái.

Hủy `Call.cancel()` có thể chấm dứt việc client chờ/đọc, không bắt buộc đảo tác dụng phía server. Retry tự động của OkHttp và retry thủ công ở application interceptor cần được xét cùng nhau để tránh nhiều attempts ngoài dự kiến; các body không thể gửi lại có thể ngăn retry phù hợp. Khi gặp `429`/`503`, cần quan sát `Retry-After`, deadline và tải upstream, không tự lặp vô hạn trong interceptor.

**Chọn công cụ đúng tầng:** Interceptor dùng để quan sát/sửa HTTP request-response; `EventListener` để thấy sự kiện kết nối; chính sách retry/idempotency và state reconciliation nên ở tầng phù hợp với nghiệp vụ thay vì chỉ nằm trong network interceptor.


## 10. Kiểm thử redirect bằng MockWebServer: 1 application, 2 network

Dùng **MockWebServer** để mô phỏng server local, kiểm chứng chính xác số lần interceptor chạy. Ví dụ dưới đây giả định các dependency test dùng phiên bản tương thích với OkHttp 4.12.x và JUnit Jupiter:

```groovy
dependencies {
    implementation "com.squareup.okhttp3:okhttp:4.12.0"
    testImplementation "com.squareup.okhttp3:mockwebserver:4.12.0"
    testImplementation "org.junit.jupiter:junit-jupiter:5.10.2"
}
```

Khi dự án đã có version catalog/BOM, đồng bộ phiên bản OkHttp và MockWebServer theo chuẩn dự án. OkHttp 5.x có thay đổi artifact/API test ở một số phiên bản; kiểm tra lại dependency trước khi sao chép snippet này.

### Test Java

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class InterceptorRedirectTest {

    @Test
    void redirectRunsApplicationOnceAndNetworkTwice() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location", "/final"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("OK"));
            server.start();

            AtomicInteger applicationCount = new AtomicInteger();
            AtomicInteger networkCount = new AtomicInteger();

            OkHttpClient client = new OkHttpClient.Builder()
                    .followRedirects(true)
                    .addInterceptor(chain -> {
                        applicationCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .addNetworkInterceptor(chain -> {
                        networkCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/start"))
                    .get()
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertNotNull(response.body());
                assertEquals("OK", response.body().string());
                assertEquals("/final", response.request().url().encodedPath());
            }

            assertEquals(1, applicationCount.get());
            assertEquals(2, networkCount.get());

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("/start", first.getPath());
            assertEquals("/final", second.getPath());
        }
    }
}
```

Kết quả cho thấy:

- Caller chỉ tạo một `Call` và nhận một final response `200`.
- Application interceptor chạy **1 lần** cho Call đó.
- Network interceptor chạy **2 lần** vì `302` và `200` là hai exchange riêng.
- Nếu thay `followRedirects(false)`, final response sẽ là `302` và network interceptor chỉ chạy một lần trong bài test này.

Điều kiện test được kiểm soát: không có retry bất thường, server trả redirect cùng origin và client được phép theo. Không lấy số lượng invocation làm chứng cứ trong mọi cấu hình network thực tế mà chưa xét retry, cache và lỗi I/O.

## 11. Kiểm thử HTTP cache: application có chạy nhưng network không chạy

Một test riêng nên chứng minh rằng hai Call giống nhau không nhất thiết tạo hai exchange mạng. Khi response đầu có header caching và được lưu hợp lệ, response sau có thể lấy trực tiếp từ cache.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.Cache;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class InterceptorCacheTest {

    @Test
    void cacheHitSkipsNetworkInterceptor(@TempDir Path tempDir)
            throws Exception {

        try (MockWebServer server = new MockWebServer();
             Cache cache = new Cache(
                     tempDir.resolve("http-cache").toFile(),
                     2L * 1024 * 1024)) {

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Cache-Control", "public, max-age=3600")
                    .setBody("cached-product"));
            server.start();

            AtomicInteger applicationCount = new AtomicInteger();
            AtomicInteger networkCount = new AtomicInteger();

            OkHttpClient client = new OkHttpClient.Builder()
                    .cache(cache)
                    .addInterceptor(chain -> {
                        applicationCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .addNetworkInterceptor(chain -> {
                        networkCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/products/42"))
                    .get()
                    .build();

            try (Response first = client.newCall(request).execute()) {
                assertEquals(200, first.code());
                assertNotNull(first.body());
                assertEquals("cached-product", first.body().string());
                assertNotNull(first.networkResponse());
            }

            try (Response second = client.newCall(request).execute()) {
                assertEquals(200, second.code());
                assertNotNull(second.body());
                assertEquals("cached-product", second.body().string());
                assertNotNull(second.cacheResponse());
            }

            assertEquals(2, applicationCount.get());
            assertEquals(1, networkCount.get());
            assertEquals(1, server.getRequestCount());
        }
    }
}
```

Vì test sử dụng cache hợp lệ, request GET giống hệt và response đủ điều kiện `max-age=3600`, lần thứ hai không cần gửi request đến server. **Đếm số Call ở network interceptor sẽ thiếu những Call dùng cache**; ngược lại, đếm network exchange ở application interceptor sẽ bỏ qua số lượt redirect/revalidation.

Cần test riêng cho **cache stale + 304**: mock response đầu `200` với `ETag` và thời gian cache đã hết, mock response sau `304`. Network interceptor có thể log `304` còn application interceptor nhận final representation `200` từ việc hợp nhất cached content và metadata mới. Không chỉ assert status; hãy kiểm tra `cacheResponse()`/`networkResponse()` và request conditional header `If-None-Match`.

Lưu ý việc close `Cache` trong ví dụ test: trong ứng dụng thật, cache là tài nguyên dùng chung và chỉ đóng khi shutdown, không đóng sau mỗi Call. Đọc/đóng body của cả hai Response cũng cần thiết để phép thử không bị ảnh hưởng bởi connection/resource leak.

## 12. Kiểm thử lỗi mạng và các tình huống biên

Bài học không chỉ cần “happy path”. Interceptor nằm trong chuỗi thực thi có nhiều tình huống không được giả định sẵn:

| Kịch bản | Cách mô phỏng | Kết quả cần kiểm chứng |
| --- | --- | --- |
| DNS không phân giải hoặc connect thất bại | DNS fake hoặc host/port test không phục vụ, timeout có giới hạn | Application interceptor có thể ghi lỗi I/O; network interceptor có thể không chạy |
| Server nhận request rồi đóng socket | MockWebServer với socket policy phù hợp | Network interceptor có thể chạy, lỗi được ném lên; không biến thành `200` |
| Response bị cắt giữa body | Server gửi content-length nhưng không gửi đủ bytes | Lỗi có thể xuất hiện **khi caller đọc body**, sau khi interceptor đã trả `Response` |
| Redirect 1–2 lần | Hai/ba `MockResponse` với `Location` | Application tính một Call, network đếm từng exchange |
| Cross-origin redirect | Chuyển đến một test host/port khác | Không phát tán Authorization hoặc custom secrets; tuân thủ policy |
| GET cache hit | `Cache-Control: max-age` và cache test riêng | Network interceptor không chạy, application vẫn chạy |
| Cache revalidation | `ETag`, `If-None-Match`, `304` | Network status và final application status có thể khác |
| Server gửi gzip | Body nén thực sự kèm `Content-Encoding` | Network thấy representation nén, application có thể nhận body đã giải nén |
| Response body lớn hoặc stream chậm | Mock response với body dài/throttling | Interceptor không đọc hết body để log; caller giới hạn tải và đóng response |
| Gọi `cancel()` giữa chừng | Test call bất đồng bộ với server chậm | Callback báo cancellation/lỗi theo OkHttp, không suy ra server rollback |
| Hai Call song song | Executor hoặc `enqueue()` đồng thời | Bộ đếm interceptor thread-safe, không ghi đè request ID |
| Network interceptor gọi `proceed` sai | Interceptor test cố ý gọi 0 hoặc 2 lần | OkHttp áp hợp đồng network interceptor; lỗi được nhận biết sớm |

Đối với test lỗi mạng, tránh phụ thuộc DNS công cộng hoặc port ngẫu nhiên có thể được máy khác chiếm. Dùng local test server, socket policy và timeout cụ thể để test ổn định. Với `enqueue()`, đóng response trong `Callback.onResponse()` và quan sát lỗi qua `onFailure()`; không bỏ qua lỗi callback.

### Một lỗi thường bị bỏ sót: lỗi trong lúc đọc body

```java
try (Response response = client.newCall(request).execute()) {
    // execute() có thể đã trả về sau khi nhận headers.
    // I/O khi đọc streaming body vẫn có thể lỗi ở dòng dưới.
    String body = response.body() == null
            ? "" : response.body().string();
    // Parse JSON, kiểm tra trạng thái nghiệp vụ...
} catch (java.io.IOException failure) {
    // Có thể lỗi trước khi có headers hoặc khi đang đọc body.
    // Phải phân loại bằng thông tin quan sát được từ từng tầng.
}
```

Một network interceptor đo `proceed()` thành công không chứng minh caller đã đọc đủ body hay validate JSON thành công. Nếu endpoint chuyển tiền trả operation ID trong body mà body bị mất một nửa, client có thể phải đối soát bằng ID đã gửi từ đầu.

## 13. Bài tập lựa chọn interceptor cho hệ thống tích hợp

Giả sử một dịch vụ dùng OkHttp để gọi ba endpoint: GET thông tin sản phẩm có cache, GET thông tin đơn hàng thường redirect trong quá trình migrate, và POST tạo khoản thu cần idempotency.

Bộ phận vận hành đặt ba yêu cầu:

1. Đếm số **lượt gọi từ ứng dụng** và latency mà người dùng thấy.
2. Đếm số **HTTP request thực sự ra mạng**, phân loại status `301`, `302`, `304` và `200`.
3. Gắn định danh giao dịch ổn định để đảm bảo nếu POST cần gửi lại, client không tạo thêm một khoản thu ngoài ý muốn.

### Gợi ý thiết kế

**Yêu cầu 1:** Instrument ở caller hoặc application interceptor. Cache hit vẫn được đếm; redirect không làm số logical Call tăng. Nếu cần đo thời gian caller đọc/parse body, đo vượt khỏi phạm vi `chain.proceed()` hoặc dùng body/event instrumentation phù hợp.

**Yêu cầu 2:** Instrument ở network interceptor, kèm `EventListener` cho DNS/connect/TLS và lỗi trước khi exchange. Network interceptor nhìn thấy redirect/revalidation nhưng không thấy cache hit; không có nghĩa hệ thống không xử lý Call.

**Yêu cầu 3:** Sinh **idempotency key từ nghiệp vụ** trước khi tạo Call, dùng lại cùng key/payload cho những attempt thuộc cùng thao tác. Có thể thêm header ở application interceptor nếu key đã tồn tại trong request tag/context, nhưng không tự tạo key mới trong network interceptor. Đảm bảo server thực sự hỗ trợ và duy trì idempotency, có status lookup hoặc đối soát khi kết quả chưa xác định.

### Câu hỏi tự kiểm tra

1. Tại sao một Call trả `200` có thể khiến network interceptor nhìn thấy `302` rồi `200`?
2. Tại sao network interceptor không thích hợp để đo số Call đã phục vụ từ cache?
3. Nếu network interceptor tự sinh ID khác ở mỗi invocation, điều gì có thể xảy ra khi OkHttp retry một POST?
4. Tại sao việc gọi `response.body().string()` để log trong interceptor có thể làm caller hỏng?
5. Một request fail DNS trước khi kết nối; application interceptor và network interceptor có nhất thiết được gọi như nhau không?
6. Một response có `Content-Encoding: gzip` trên dây; vì sao content mà caller thấy có thể khác?
7. Khi nào `EventListener` phù hợp hơn network interceptor?
8. `chain.proceed()` ở application interceptor có được gọi hai lần không? Điều kiện an toàn là gì?

**Đáp án tóm tắt:** (1) Redirect tạo hai exchange; application nhìn final response. (2) Cache hit không ra mạng. (3) Có thể tạo thao tác khác/trùng nếu server dựa trên key; key phải ổn định theo nghiệp vụ. (4) Body stream được tiêu thụ một lần. (5) Không, network interceptor có thể không chạy. (6) OkHttp có thể giải nén tự động trong bridge. (7) Khi cần DNS, TCP, TLS, connection acquire và body event chi tiết. (8) Có thể nhưng phải đóng response trước, tuân thủ method/idempotency, deadline, Retry-After và chính sách retry tổng thể; network interceptor thì chỉ được gọi một lần.

## 14. Checklist thiết kế interceptor trước khi đưa vào production

- [ ] Xác định mục tiêu là **đếm Call** hay **đếm HTTP exchange** trước khi chọn interceptor.
- [ ] Gắn logic cấp Call ở `addInterceptor(...)`, logic cấp exchange ở `addNetworkInterceptor(...)`.
- [ ] Biết cache hit có thể không chạy network interceptor; redirect/retry có thể chạy network interceptor nhiều lần.
- [ ] Không dùng network interceptor để short-circuit hoặc gọi `chain.proceed(...)` hơn một lần.
- [ ] Với application interceptor tự retry, đóng response cũ và có chính sách retry/idempotency/deadline rõ ràng.
- [ ] Không tiêu thụ/đóng response body của caller chỉ để log; streaming body phải được caller quản lý đúng.
- [ ] Hiểu OkHttp bridge tự thêm headers/cookies và transparent gzip nên metadata hai cấp interceptor có thể khác nhau.
- [ ] Dùng `EventListener` để theo dõi DNS, connect, TLS, connection pool và I/O events nếu cần.
- [ ] Không log `Authorization`, cookies, token hoặc dữ liệu cá nhân; cấu hình redaction với logging interceptor.
- [ ] Bảo vệ redirect cross-origin khỏi làm lộ secrets; sử dụng `Authenticator`/`CookieJar` đúng chức năng.
- [ ] Sinh idempotency key ổn định ở tầng nghiệp vụ; không để retry/follow-up tự biến thành operation mới.
- [ ] Dùng chung `OkHttpClient` và quản lý `Cache`, `Dispatcher`, `ConnectionPool` phù hợp lifecycle ứng dụng.
- [ ] Test bằng MockWebServer: redirect, cache hit, `304`, gzip, mất body, timeout và cancellation.
- [ ] Mọi metric, log và span phải nói rõ đơn vị: Call, network exchange, connection hay logical operation.

### Tài liệu tham khảo

- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — hợp đồng application/network interceptor và ví dụ `chain.proceed()`.
- [OkHttp — Caching](https://square.github.io/okhttp/features/caching/) — HTTP cache, `Cache-Control`, cache response và revalidation.
- [OkHttp — Events](https://square.github.io/okhttp/features/events/) — `EventListener` cho DNS, connection, TLS, headers và body.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/) — synchronous/asynchronous Call, callback, timeout và cancellation.
- [OkHttp — Configuration](https://square.github.io/okhttp/features/configuration/) — `OkHttpClient`, pooling và cấu hình client.
- [OkHttp source code](https://github.com/square/okhttp) — phiên bản thư viện và mô hình interceptor implementation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — semantics của HTTP status, redirect và method.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache freshness, validation và conditional requests.
