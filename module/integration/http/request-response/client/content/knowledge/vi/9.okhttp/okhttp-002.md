# execute, enqueue và xử lý callback từ Java

Giả sử một ứng dụng Java cần gọi `GET /v1/orders/42` tới API đối tác. Với OkHttp, lập trình viên có thể dùng `call.execute()` để **đợi phản hồi ngay trên luồng hiện tại**, hoặc `call.enqueue(callback)` để **đăng ký nhận kết quả bất đồng bộ**. Dù chọn cách nào, HTTP status `404`/`503` vẫn là **phản hồi HTTP**, response body vẫn cần đóng, và một request timeout không chứng minh đối tác chưa xử lý thao tác nghiệp vụ.

Bài thuộc chương **OkHttp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nội dung phục vụ mục tiêu xây dựng HTTP client tin cậy khi tích hợp dịch vụ: URI, header, method, phản hồi, xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường. Các ví dụ viết bằng **Java** với API `okhttp3` quen thuộc của OkHttp 4.x; nếu dùng OkHttp 5.x hoặc phiên bản khác, cần đối chiếu API Java và yêu cầu JDK/Android của đúng phiên bản dự án.

## 1. Từ `OkHttpClient` đến `Call`, `Response` và `Callback`

| Thành phần | Vai trò | Lưu ý về vòng đời |
| --- | --- | --- |
| `OkHttpClient` | Cấu hình và điều phối HTTP, TLS, timeout, dispatcher, cache và connection pool | **Tái sử dụng** trong ứng dụng; không tạo một client mới cho mỗi request |
| `Request` | Mô tả một HTTP request: URL, method, headers, body | Có thể dùng để tạo các `Call` mới theo hợp đồng |
| `Call` | Một lần thực thi logic của request, bao gồm follow-up nội bộ nếu có | **Một Call chỉ execute hoặc enqueue một lần**; không gọi lại trên cùng đối tượng |
| `Response` | Status, headers và nguồn response body từ HTTP stack | **Phải đóng** khi đọc xong, kể cả phản hồi lỗi |
| `ResponseBody` | Dữ liệu phản hồi có thể được tiêu thụ dạng stream/string/bytes | **Một lần tiêu thụ**; đừng gọi `string()` hai lần |
| `Callback` | Nhận `onFailure` hoặc `onResponse` của một asynchronous call | Callback chạy ngoài luồng gọi `enqueue`, cần xử lý exception và thread-safety |

```mermaid
flowchart TD
    A["OkHttpClient tái sử dụng"] --> B["newCall(Request)"]
    B --> C{"Cách thực thi?"}
    C -->|execute| D["Chặn luồng gọi<br/>đến khi có Response/lỗi"]
    C -->|enqueue| E["Dispatcher xếp lịch<br/>và thực hiện async"]
    E --> F{"Kết quả"}
    F -->|Có response| G["Callback.onResponse"]
    F -->|Lỗi I/O trước callback response| H["Callback.onFailure"]
    D --> I["try-with-resources<br/>đọc rồi đóng Response"]
    G --> I
    H --> J["Phân loại IOException<br/>và hủy/timeout"]
```

**Điểm quan trọng:** `execute`/`enqueue` quyết định *mô hình thực thi*, không làm thay đổi ngữ nghĩa `GET`/`POST`/`PUT` hay bảo đảm request có thể retry. `Callback.onResponse` báo rằng OkHttp đã nhận được phản hồi; điều đó **không có nghĩa HTTP status là 2xx** hoặc body đã được đọc hết.

## 2. Tạo một `OkHttpClient` dùng chung

Ví dụ cấu hình dành cho một API đối tác:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .writeTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();
```

Các timeout phục vụ các mục đích khác nhau:

| Cấu hình | Ý nghĩa tổng quát |
| --- | --- |
| `connectTimeout` | Giới hạn thiết lập kết nối tới endpoint/proxy |
| `readTimeout` | Giới hạn khoảng chờ đọc dữ liệu trên kết nối, không đồng nghĩa deadline của toàn nghiệp vụ |
| `writeTimeout` | Giới hạn chờ khi ghi dữ liệu request lên kết nối |
| `callTimeout` | Giới hạn tổng thời gian của **một Call**, gồm các giai đoạn như DNS, connect, gửi body, xử lý/phản hồi, follow-up theo OkHttp |

Các giá trị là **ví dụ**, không phải khuyến nghị áp dụng cho mọi hệ thống. Khi nghiệp vụ cho phép retry nhiều `Call`, tổng deadline cần bao gồm **mọi lần thử và backoff**, chứ không chỉ `callTimeout` của một lần. Một `connectTimeout` ngắn không giải quyết được việc server chậm trả body; một `readTimeout` lớn không thay cho giới hạn tổng thời gian.

Nên quản lý `OkHttpClient` theo vòng đời singleton/DI hoặc theo một nhóm đối tác có cùng cấu hình bảo mật. OkHttp có thể tái sử dụng TCP/TLS connection thông qua connection pool, hạn chế handshake và giảm tài nguyên. Với cấu hình khác cho đối tác khác, có thể dùng `client.newBuilder()` để tạo cấu hình phù hợp, nhưng cần kiểm tra các tài nguyên dùng chung và quyền sở hữu khi shutdown.

## 3. `execute()`: gọi đồng bộ từ Java

`execute()` **chặn luồng gọi** đến khi OkHttp trả `Response` hoặc ném `IOException`. Phù hợp khi luồng nghiệp vụ vốn đồng bộ, ví dụ một worker xử lý tác vụ theo hàng đợi, miễn là đã có timeout và giới hạn số request đồng thời.

### 3.1. Ví dụ GET hoàn chỉnh

```java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class OrderSyncClient {
    private final OkHttpClient http;

    public OrderSyncClient(OkHttpClient http) {
        this.http = http;
    }

    // Hợp đồng ví dụ: GET trả 200 + JSON; 204 và 404 là kết quả
    // khác cần phân loại, không coi là JSON đơn hàng.
    public String getOrderJson(String token) throws IOException {
        Request request = new Request.Builder()
            .url("https://api.partner.example/v1/orders/42")
            .get()
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + token)
            .build();

        try (Response response = http.newCall(request).execute()) {
            if (response.code() == 404) {
                throw new IOException("Order does not exist (HTTP 404)");
            }
            if (response.code() != 200) {
                throw new IOException(
                    "Unexpected partner HTTP status " + response.code());
            }

            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("HTTP 200 without JSON body");
            }
            String json = body.string();  // Tiêu thụ body một lần.
            if (json.isEmpty()) {
                throw new IOException("HTTP 200 with empty JSON body");
            }
            return json;  // Tầng adapter vẫn phải parse/validate schema.
        }
    }
}
```

Phần `try (Response response = ...)` rất quan trọng: **đóng response kể cả khi status là lỗi hoặc parser ném exception**. Nếu bỏ qua việc đóng, tài nguyên kết nối và body stream có thể bị giữ lâu, khiến pool không tái sử dụng kết nối hiệu quả.

Trong ví dụ, việc trả `String` chỉ phù hợp cho **JSON nhỏ được giới hạn kích thước theo hợp đồng**. `ResponseBody.string()` tiêu thụ body và có thể nạp toàn bộ dữ liệu vào bộ nhớ. Với download lớn, dùng `byteStream()`/`source()` và đọc theo luồng tới đích được kiểm soát, đặt giới hạn kích thước/chi phí và đóng `Response` sau khi đọc xong.

### 3.2. Phân biệt HTTP status với lỗi I/O

```java
try (Response response = client.newCall(request).execute()) {
    int status = response.code(); // Có thể là 200, 404, 429, 503...
    // Kiểm tra status, headers và body theo hợp đồng.
} catch (IOException ex) {
    // DNS/TCP/TLS/timeout hoặc lỗi khi trao đổi/đọc response.
    // Không mặc định ex tương đương HTTP 500/503.
}
```

Một request nhận `503 Service Unavailable` **không tự động ném `IOException`** chỉ vì status thuộc nhóm `5xx`. Khi response đầy đủ được nhận, OkHttp trả `Response` và code ứng dụng phân loại nó.

Ngược lại, lỗi DNS, TLS handshake, timeout hoặc reset kết nối có thể xảy ra **trước khi có HTTP response**; lúc đó không có `response.code()` đáng tin cậy. Nếu thao tác là `POST` tạo đơn/thanh toán, timeout cũng không chứng minh server chưa xử lý.

### 3.3. Khi nào không nên dùng `execute()`?

Không thực hiện I/O đồng bộ dài trên **UI thread** của Android hoặc luồng event loop/luồng xử lý có yêu cầu không chặn. Trong ứng dụng server, thực hiện nhiều `execute()` trên một thread pool nhỏ có thể làm giảm throughput và gây nghẽn khi downstream chậm. Nếu kiến trúc yêu cầu bất đồng bộ, `enqueue()` hoặc một abstraction reactive có thể phù hợp hơn.

## 4. `enqueue()`: gọi bất đồng bộ bằng `Callback`

`enqueue(callback)` xếp lịch một `Call` để OkHttp thực hiện qua **`Dispatcher`** và thường trả về ngay cho luồng gọi. Khi có kết quả, OkHttp gọi **một** trong hai callback:

- **`onResponse(Call, Response)`:** đã có HTTP response, *kể cả* `4xx`/`5xx`. Callback chịu trách nhiệm tiêu thụ và đóng `Response`.
- **`onFailure(Call, IOException)`:** `Call` thất bại do vấn đề I/O, bị hủy hoặc không nhận được response có thể chuyển tới `onResponse`. Không được dựa vào status HTTP ở nhánh này.

Một điểm tinh tế: `onResponse` được gọi khi phản hồi đã sẵn sàng để ứng dụng đọc, **không nhất thiết khi toàn bộ response body đã được tải xong**. Đọc body **bên trong `onResponse`** vẫn có thể ném `IOException`; lỗi này phải được xử lý tại callback, không chờ OkHttp gọi `onFailure` thêm lần nữa cho cùng call.

```mermaid
sequenceDiagram
    participant A as Thread ứng dụng
    participant O as OkHttp Dispatcher
    participant S as API server
    A->>O: call.enqueue(callback)
    O-->>A: Trả về ngay
    O->>S: HTTP request
    alt Nhận được HTTP response
        S-->>O: Status + headers + body stream
        O->>O: callback.onResponse(call, response)
        Note over O: Kiểm tra status, đọc body<br/>và đóng response
    else Lỗi trước khi giao response
        O-->>O: callback.onFailure(call, IOException)
    end
```

### 4.1. Ví dụ `Callback` Java không làm rò response

```java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

Request request = new Request.Builder()
    .url("https://api.partner.example/v1/orders/42")
    .header("Accept", "application/json")
    .build();

Call call = client.newCall(request);
call.enqueue(new Callback() {
    @Override
    public void onFailure(Call failedCall, IOException error) {
        // Lỗi mạng hoặc cancellation; không có Response để đóng.
        // Báo kết quả về tầng ứng dụng theo cơ chế thread-safe.
        reportTransportFailure(error);
    }

    @Override
    public void onResponse(Call completedCall, Response response) {
        try (Response res = response) {
            if (!res.isSuccessful()) {
                // isSuccessful() đúng với HTTP status 200..299.
                reportHttpFailure(res.code());
                return;
            }

            ResponseBody body = res.body();
            if (body == null) {
                reportInvalidResponse("Missing response body");
                return;
            }
            String json = body.string();
            // Parse/validate theo đúng contract của endpoint.
            reportSuccess(json);
        } catch (IOException | RuntimeException error) {
            // Bao gồm lỗi khi đọc body trong onResponse.
            reportProcessingFailure(error);
        }
    }
});
```

Các hàm `reportTransportFailure`, `reportHttpFailure`, `reportInvalidResponse`, `reportSuccess` và `reportProcessingFailure` là **hàm minh họa do ứng dụng tự triển khai**, không phải API OkHttp. Chúng phải chuyển kết quả đến tầng nghiệp vụ an toàn giữa các thread; không chặn dispatcher bằng I/O nặng hoặc xử lý kéo dài.

Nếu server trả `204 No Content` đúng hợp đồng, ứng dụng nên xử lý riêng thành công không có body. Ví dụ trên giả định endpoint trả dữ liệu và cần hoàn chỉnh thêm kiểm tra status/DTO theo hợp đồng; **`isSuccessful()` không đồng nghĩa chắc chắn có JSON body**.

### 4.2. Callback chạy trên thread nào?

Callback của `enqueue` chạy trên thread do OkHttp quản lý qua `Dispatcher`, **không phải tự động trên thread gọi `enqueue` hoặc Android main thread**. Vì thế:

- Không cập nhật trực tiếp Android UI từ callback. Chuyển dữ liệu qua `Handler`/`Executor`/lớp quản lý state phù hợp.
- Không dùng biến chia sẻ không có đồng bộ hóa giữa callback và UI/business thread.
- Không gọi các thao tác nặng hoặc chặn lâu trong callback; nếu cần parse lớn, ghi file hoặc tính toán, chuyển sang executor phù hợp nhưng **phải xác định ai sở hữu việc đóng response**.
- Không đưa `Response` đang mở cho thread khác mà không quản lý vòng đời, timeout và đóng stream; cách an toàn thường là **đọc dữ liệu cần thiết rồi đóng response trong callback**, sau đó chuyển DTO/bytes đã giới hạn.

## 5. Một `Call` không được thực thi hai lần

Không gọi cả `execute()` và `enqueue()` trên cùng `Call`, hoặc gọi `enqueue()` thêm lần nữa sau khi đã chạy:

```java
Call call = client.newCall(request);
call.enqueue(callback);

// Sai: Call này đã được thực thi.
// call.execute();        // IllegalStateException
// call.enqueue(callback); // IllegalStateException
```

Nếu cần gửi một request mới:

```java
Call first = client.newCall(request);
Call second = client.newCall(request);
```

OkHttp cũng có `Call.clone()` để tạo một `Call` chưa thực thi từ lời gọi cũ, nhưng **clone không đảm bảo request body có thể phát lại**. Một streaming `RequestBody` chỉ đọc được một lần có thể không thích hợp cho retry, kể cả khi đối tượng `Call` là mới. Với `POST`/`PATCH` có tác dụng phụ, việc gửi lại còn phải dựa trên idempotency key hoặc hợp đồng chống trùng ở server.

Các lần retry cũng phải kiểm tra token/chữ ký còn hợp lệ, các header cần giữ nguyên hoặc tạo lại theo hợp đồng, và deadline đầu-cuối; không tự gửi lại vô hạn.

## 6. `CompletableFuture`: cầu nối callback với Java API bất đồng bộ

Trong ứng dụng Java, dùng `CompletableFuture` giúp caller kết hợp bước tiếp theo, phân loại lỗi và quản lý cancellation mà không tự viết nhiều callback lồng nhau.

Ví dụ sau thể hiện **một adapter tương đối đầy đủ**. Hợp đồng giả định của `GET /v1/orders/42` là chỉ nhận `200 OK` với body JSON không rỗng; mã khác được chuyển thành exception chứa status.

```java
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class AsyncOrderAdapter {
    private final OkHttpClient client;

    public AsyncOrderAdapter(OkHttpClient client) {
        this.client = client;
    }

    public CompletableFuture<String> fetchOrderJson(String accessToken) {
        Request request = new Request.Builder()
            .url("https://api.partner.example/v1/orders/42")
            .get()
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .build();

        Call call = client.newCall(request);
        CompletableFuture<String> future = new CompletableFuture<>();

        // cancel(true/false) trên future phải hủy I/O underlying Call.
        future.whenComplete((value, error) -> {
            if (future.isCancelled()) {
                call.cancel();
            }
        });

        call.enqueue(new Callback() {
            @Override
            public void onFailure(Call failed, IOException error) {
                future.completeExceptionally(error);
            }

            @Override
            public void onResponse(Call completed, Response response) {
                try (Response res = response) {
                    if (res.code() != 200) {
                        future.completeExceptionally(
                            new PartnerHttpException(res.code()));
                        return;
                    }

                    ResponseBody body = res.body();
                    if (body == null) {
                        throw new IOException("Missing response body");
                    }
                    String json = body.string();
                    if (json.isEmpty()) {
                        throw new IOException("Empty JSON response");
                    }
                    future.complete(json);
                } catch (IOException | RuntimeException error) {
                    future.completeExceptionally(error);
                }
            }
        });

        return future;
    }

    public static final class PartnerHttpException extends IOException {
        private final int status;

        public PartnerHttpException(int status) {
            super("Partner returned HTTP " + status);
            this.status = status;
        }

        public int status() {
            return status;
        }
    }
}
```

Đặc điểm của cách triển khai:

1. **Phân loại lỗi:** `PartnerHttpException` có status thật, còn `IOException` từ `onFailure` hoặc đọc body là lỗi I/O. Ứng dụng có thể phân loại thêm timeout, TLS và lỗi decode/validation riêng.
2. **Đóng response:** `try (Response res = response)` bảo đảm đóng cả khi JSON thiếu hoặc khi future đã bị hủy.
3. **Cancellation:** `future.cancel(...)` làm `call.cancel()` được gọi. Hủy có thể làm callback nhận `IOException` hoặc xảy ra đồng thời với response; `CompletableFuture.complete(...)` có thể trả `false` khi future đã hoàn tất/hủy. Không giả định cancellation có thể thu hồi tác dụng nghiệp vụ đã xảy ra ở server.
4. **Kích thước:** `body.string()` chỉ phù hợp với body được giới hạn; khi trả file lớn phải xử lý streaming và tài nguyên/timeout riêng.
5. **Thực thi:** `CompletableFuture` không biến callback thành non-blocking trong mọi trường hợp: `body.string()` vẫn đọc body trên thread callback. Công việc nặng nên được tách ra executor khác, đồng thời đóng response đúng thời điểm.

Để tiêu thụ kết quả:

```java
CompletableFuture<String> future = adapter.fetchOrderJson(token);

CompletableFuture<OrderDto> parsed = future.thenApplyAsync(
    json -> parseAndValidateOrder(json),
    businessExecutor);

parsed.whenComplete((order, error) -> {
    if (error != null) {
        reportFailure(error);  // Có thể unwrap CompletionException.
    } else {
        publishOrder(order);
    }
});
```

`OrderDto`, `parseAndValidateOrder`, `businessExecutor` và các hàm `reportFailure`/`publishOrder` là phần của ứng dụng, không thuộc OkHttp. `thenApplyAsync` chuyển bước CPU/parse sang executor **do ứng dụng quản lý**. Các stage không có hậu tố `Async` có thể chạy trên thread hoàn tất future, vì vậy không nên thực hiện blocking DB call trong một `thenApply(...)` đặt trực tiếp sau callback.

**Giới hạn cần biết:** `CompletableFuture.orTimeout(...)` chỉ hoàn tất future bằng lỗi theo cơ chế của Java, không có bảo đảm nó tự `cancel()` một `Call` OkHttp đang chạy. Dùng `callTimeout` của OkHttp, hoặc có cơ chế cancellation tường minh đến `Call` nếu cần kết thúc I/O tại deadline.

## 7. Dispatcher, hàng đợi và mức song song

`OkHttpClient` có **`Dispatcher`** để điều phối các asynchronous calls và áp dụng giới hạn số request thực thi đồng thời. Đây là giới hạn lịch chạy request, **không phải** kích thước connection pool hoặc deadline.

```java
import java.util.concurrent.TimeUnit;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(32);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
    .dispatcher(dispatcher)
    .connectTimeout(2, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();

int running = dispatcher.runningCallsCount();
int queued = dispatcher.queuedCallsCount();
```

Giá trị `32` và `8` chỉ là minh họa; chọn bằng đo tải, latency, giới hạn quota của đối tác và năng lực hệ thống. Khi số asynchronous calls vượt giới hạn, các request có thể phải **chờ trong dispatcher queue**. Giới hạn running calls **không tự bảo đảm hàng đợi vô hạn được kiểm soát**. Ứng dụng có thể cần thêm semaphore, bounded work queue, rate limiter hoặc cơ chế backpressure trước khi gọi `enqueue()`.

Nếu callback chiếm worker thread quá lâu để parse body lớn hoặc chờ database, khả năng xử lý các call khác có thể giảm. Để hạn chế:

- Đọc/đóng response theo cách phù hợp với kích thước body.
- Đưa công việc nghiệp vụ nặng ra executor được kiểm soát.
- Theo dõi `queuedCallsCount()`, `runningCallsCount()`, latency, timeout, tỷ lệ lỗi và giới hạn mỗi host.
- Không đánh đồng `maxRequestsPerHost` với số kết nối TCP: HTTP/2 có thể ghép nhiều stream trên một kết nối.

`execute()` đồng bộ chặn **thread của caller**. Giới hạn dispatcher cho asynchronous calls không thay thế giới hạn riêng cho số tác vụ đồng bộ mà ứng dụng cho phép chạy. Nếu service vừa dùng `execute()` vừa dùng `enqueue()`, phải đo cả hai nguồn tải lên cùng downstream.

## 8. `cancel()` và những cuộc đua trạng thái

`Call.cancel()` yêu cầu OkHttp ngừng công việc đang chờ hoặc đang thực thi:

```java
Call call = client.newCall(request);
call.enqueue(callback);

// Khi người dùng hủy tác vụ hoặc quá deadline nghiệp vụ:
call.cancel();
boolean cancelled = call.isCanceled();
```

Cần hiểu đúng:

- Hủy **không** đồng nghĩa server chưa nhận request; server có thể đã xử lý POST trước khi client hủy.
- Callback có thể đã chạy `onResponse` trước khi `cancel()` được gọi; nếu body còn đang đọc, cancellation có thể gây lỗi đọc.
- `onFailure` do cancellation thường mang `IOException`; không phân loại mọi `IOException` là “mạng hỏng” nếu `call.isCanceled()` và nguyên nhân hủy đã được ghi nhận.
- `isCanceled()` chỉ cho biết `Call` đã được yêu cầu hủy; nó **không** chứng minh response hoặc tác dụng phía server không tồn tại.
- Khi có `CompletableFuture` hoặc UI state, callback có thể hoàn thành **muộn sau khi người dùng không còn quan tâm**. Dùng state machine hoặc cơ chế hoàn tất một lần; đóng response dù không còn dùng kết quả.

Nếu nghiệp vụ yêu cầu dừng một hàng đợi theo lô, `Dispatcher.cancelAll()` có thể hủy các calls do dispatcher quản lý. Chỉ dùng khi **đúng phạm vi sở hữu**, vì một `Dispatcher` dùng chung có thể phục vụ nhiều phần của ứng dụng. Không tùy tiện hủy toàn bộ request của các module khác.

## 9. Retry: callback không tự quyết định thao tác có an toàn hay không

OkHttp có các cơ chế xử lý kết nối, redirect và khôi phục một số lỗi tùy cấu hình, chẳng hạn `retryOnConnectionFailure(...)`. Tùy chọn này **không** thay thế chính sách retry nghiệp vụ đối với `429`, `503` hoặc POST tạo thanh toán, và không bảo đảm mọi body có thể gửi lại.

| Trường hợp | Điều quan sát được | Cách xử lý |
| --- | --- | --- |
| `GET` gặp lỗi kết nối tạm thời | `onFailure` hoặc `execute` ném `IOException` | Có thể thử lại với giới hạn lần thử/backoff nếu còn deadline |
| `GET` nhận `503` | `onResponse` có status `503` | Phân loại status và `Retry-After`; không coi là `onFailure` |
| `POST /payments` đã được server xử lý rồi mất response | Có thể nhận timeout/reset | Không tạo `Call` mới nếu thiếu idempotency key hoặc đối soát |
| `PUT` gửi body dạng một stream chỉ đọc một lần | Về ngữ nghĩa có thể idempotent, nhưng body không replayable | Tạo nguồn body mới hoặc snapshot ổn định trước khi cân nhắc retry |
| `401` hoặc redirect sang origin khác | Có HTTP response và có thể có follow-up nội bộ | Xác minh cơ chế auth/redirect, không làm lộ token |
| `onResponse` đọc body rồi lỗi I/O | Callback đã nhận headers/status nhưng body bị ngắt | Không chờ `onFailure` lần hai; phân loại lỗi đọc body |

Một `Call` chỉ thực thi một lần; **mỗi lần retry của tầng ứng dụng phải dùng một `Call` mới**, đồng thời giữ đúng idempotency key/ý định và đảm bảo request body có thể phát lại. Khi retry do SDK và tầng ứng dụng đều tồn tại, số request thực tới server có thể tăng theo cấp số nhân; hãy đo bằng stub/gateway.

**Không retry mù quáng trong `onFailure`**. Nếu lời gọi POST đã gửi đủ body nhưng timeout trước khi nhận response, trạng thái phía server là **chưa xác định**. Callback chỉ cung cấp tín hiệu I/O; quyết định retry cần biết hợp đồng API.

## 10. Đọc response body đúng cách

| Cách đọc | Đặc điểm | Khi nên dùng |
| --- | --- | --- |
| `body.string()` | Decode và tiêu thụ toàn bộ content thành String, chỉ đọc một lần | JSON/text nhỏ, có giới hạn |
| `body.bytes()` | Nạp toàn bộ content vào `byte[]`, chỉ đọc một lần | Body nhỏ, cần kiểm tra raw bytes |
| `body.byteStream()` | Đọc dạng stream theo từng khối | Download lớn, cần quản lý tài nguyên và giới hạn |
| `body.source()` | Nguồn dữ liệu Okio, hỗ trợ đọc luồng | Code tích hợp Okio, streaming |
| `response.peekBody(maxBytes)` | Xem trước một phần response mà không tiêu thụ toàn bộ luồng chính | Debug có giới hạn, **không** log dữ liệu nhạy cảm |

Khi `onResponse` được gọi, đừng giữ `Response` sau khi callback kết thúc nếu không có mô hình chuyển quyền sở hữu rõ ràng. Nếu callback bàn giao stream cho thread khác, phải có quy tắc đóng, hủy và xử lý IOException; làm sai có thể rò kết nối.

Chú ý `Content-Type` trong response chỉ là thông tin được server **khai báo**. `200` cùng body HTML dù request yêu cầu JSON phải được phân loại là response không đúng hợp đồng. `204` hợp lệ thì không được ép thành JSON parse error. Với error body `4xx/5xx`, không log nguyên response nếu có thể chứa dữ liệu khách hàng hoặc token.

## 11. Quan sát lỗi và bảo vệ dữ liệu

Với một adapter gọi API đối tác, nên giữ các trường quan sát có giới hạn:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
execution=enqueue
http_status=503
error_kind=remote_http_error
elapsed_ms=304
retry_attempt=1
trace_id=<trace-id>
```

Khi chưa có HTTP response, để `http_status` vắng mặt và phân loại `error_kind=transport_timeout`, `dns_failure`, `tls_handshake` hoặc `cancelled` theo nguyên nhân đã xác định. Không tự đặt `http_status=500` chỉ vì client gặp `IOException`.

OkHttp hỗ trợ **interceptor** để thêm header/chính sách nhất quán và **`EventListener`** để quan sát các giai đoạn như DNS, connect, TLS, request/response và call completion/failure. Khi instrument, tránh ghi `Authorization`, cookie, access token, query nhạy cảm hoặc body thanh toán. Ưu tiên route template hơn URI đầy đủ để tránh lộ dữ liệu và tăng metric cardinality.

Khi dùng asynchronous callbacks, phải truyền correlation/trace context một cách tường minh nếu nền tảng đang lưu chúng trong `ThreadLocal`. Không giả định callback chạy trên thread đã có MDC của caller.

## 12. Kiểm thử bằng `MockWebServer`

Để xác nhận hành vi của `execute` và `enqueue`, có thể dùng **OkHttp MockWebServer** làm HTTP stub chạy trên loopback. Test phải kiểm tra method, URI, headers, status, callback và số request thực gửi, không chỉ mock `client.newCall(...)`.

### 12.1. Ví dụ JUnit 5: HTTP `503` thuộc `onResponse`

Ví dụ dưới đây sử dụng `okhttp3.mockwebserver.MockWebServer` (artifact kiểm thử tương ứng với phiên bản OkHttp) và JUnit 5. Test xác minh một response `503` vẫn đi vào `onResponse`, **không** đi vào `onFailure` chỉ vì status không thành công.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class OkHttpCallbackTest {
    @Test
    void http503GoesToOnResponseNotOnFailure() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setBody("temporary unavailable"));
        server.start();

        try {
            OkHttpClient client = new OkHttpClient();
            Request request = new Request.Builder()
                .url(server.url("/v1/orders/42"))
                .get()
                .build();

            CountDownLatch done = new CountDownLatch(1);
            AtomicInteger onResponseCount = new AtomicInteger();
            AtomicInteger onFailureCount = new AtomicInteger();
            AtomicInteger httpStatus = new AtomicInteger(-1);

            client.newCall(request).enqueue(new Callback() {
                @Override
                public void onFailure(Call call, IOException error) {
                    onFailureCount.incrementAndGet();
                    done.countDown();
                }

                @Override
                public void onResponse(Call call, Response response) {
                    try (Response res = response) {
                        httpStatus.set(res.code());
                        onResponseCount.incrementAndGet();
                    } finally {
                        done.countDown();
                    }
                }
            });

            assertTrue(done.await(3, TimeUnit.SECONDS));
            assertEquals(1, onResponseCount.get());
            assertEquals(0, onFailureCount.get());
            assertEquals(503, httpStatus.get());
            assertNotNull(server.takeRequest(3, TimeUnit.SECONDS));
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test sử dụng timeout để tránh treo mãi nếu callback không được gọi. Trong CI có tải cao, chọn timeout phù hợp môi trường. `server.takeRequest(...)` giúp xác minh server thật đã nhận request, còn `getRequestCount()` giúp phát hiện request bị gửi thêm ngoài ý muốn.

### 12.2. Các trường hợp cần thêm vào bộ kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| `execute` nhận `200` có JSON | Trả response, đọc đúng một lần và đóng body |
| `execute` nhận `404`/`503` | Trả `Response` có status, không mặc định ném IOException chỉ vì status |
| `enqueue` nhận `201`/`204` | Chạy `onResponse`, phân biệt body tồn tại/vắng mặt theo hợp đồng |
| `enqueue` gặp DNS/TLS/connection refused | `onFailure` nhận IOException; không có status HTTP giả |
| Server trả headers rồi reset giữa body | `onResponse` có thể đã bắt đầu; lỗi đọc body được xử lý ngay tại callback |
| `call.cancel()` khi còn trong hàng đợi | Call bị hủy, không làm rò response/tác vụ |
| `call.cancel()` sau khi server nhận POST | Không tự kết luận server chưa thực hiện giao dịch |
| Future bị hủy | Adapter chuyển lệnh hủy xuống Call; callback đến muộn không ghi đè state |
| Hai request cạnh tranh | Dispatcher áp dụng running limits, có thể có queued calls |
| Body dài bất thường | Có giới hạn kích thước, không gọi `body.string()` vô điều kiện |
| `429` với `Retry-After` | Chính sách retry dùng status/header, idempotency và deadline |
| Stream request một lần rồi cần gửi lại | Từ chối replay khi không thể tạo lại payload |
| Sau nhiều request | Response đều được đóng; connection pool không bị cạn vì rò rỉ |

## 13. Lỗi phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo `OkHttpClient` mới mỗi request | Mất connection reuse, tăng handshake và thread | Tái sử dụng client theo vòng đời service |
| Không đóng `Response` trong `onResponse` | Rò body stream/tài nguyên kết nối | `try (Response res = response)` |
| Coi `onFailure` là nơi nhận mọi `4xx/5xx` | Không xử lý lỗi HTTP theo status | `onResponse` kiểm tra `code()`/`isSuccessful()` |
| Cho rằng vào `onResponse` nghĩa là đọc body chắc chắn thành công | Bỏ sót reset/timeout khi đang đọc body | Bắt IOException khi tiêu thụ response |
| Gọi lại `execute()` trên cùng `Call` | `IllegalStateException` | Tạo `Call` mới; xác nhận retry an toàn |
| Gọi `body.string()` hai lần | Body đã tiêu thụ một lần | Đọc một lần, lưu kết quả có giới hạn |
| Parse JSON lớn ngay trên callback thread | Giảm throughput của dispatcher | Streaming hoặc chuyển CPU work sang executor riêng |
| Dùng `future.orTimeout` nhưng không hủy Call | I/O có thể tiếp tục sau khi caller hết kiên nhẫn | `callTimeout`, cancellation tường minh và cleanup |
| Dùng dispatcher limits như giới hạn mọi request | Hàng đợi vẫn có thể tăng, sync calls vẫn chặn caller | Bounded concurrency/rate limit ở tầng ứng dụng |
| Retry POST ngay trong `onFailure` | Nguy cơ đơn/thanh toán trùng | Idempotency key/đối soát và retry budget |
| Cập nhật UI trực tiếp trong callback | Vi phạm thread confinement | Dispatch sang UI/main thread |
| Log response/body/token để debug | Rò dữ liệu nhạy cảm | Log status/route/trace và lỗi đã chuẩn hóa |

## 14. Tình huống thực hành

Một `ShippingService` dùng OkHttp gọi ba endpoint: `GET /shipments/42`, `POST /labels` và `DELETE /draft-labels/42`. API có timeout, gateway có thể trả `503`, và người dùng có thể hủy thao tác tải nhãn.

**Câu 1 — Dùng `execute` hay `enqueue`?** Nếu luồng nghiệp vụ là worker đồng bộ và có giới hạn concurrency, `execute` có thể phù hợp. Nếu phải trả về ngay và không chặn luồng gọi, dùng `enqueue`, callback hoặc cầu nối `CompletableFuture`.

**Câu 2 — Khi `GET` trả `503`, callback nào được gọi?** `onResponse` nếu đã nhận HTTP response hợp lệ. Đọc `Retry-After` nếu có và xem có thể retry có giới hạn.

**Câu 3 — Khi đọc JSON trong `onResponse` bị reset kết nối, có gọi thêm `onFailure` không?** Không được dựa vào điều đó. Callback đã nhận response; hãy bắt IOException ngay trong khối đọc body.

**Câu 4 — Người dùng hủy future khi `POST /labels` đang gửi; có chắc chưa tạo nhãn?** Không. `call.cancel()` chỉ dừng công việc của client; server có thể đã tạo nhãn. Cần tra cứu/đối soát bằng idempotency key hoặc mã ý định.

**Câu 5 — Có thể gọi `enqueue` lần hai trên cùng `Call` khi timeout không?** Không. Phải tạo call mới và chỉ gửi lại nếu nghiệp vụ/nguồn body cho phép.

**Câu 6 — Tăng `Dispatcher.setMaxRequests(500)` có luôn làm hệ thống nhanh hơn không?** Không. Downstream, băng thông, pool, CPU/heap, callback và quota có thể trở thành nút thắt; cần đo tải và backpressure.

## 15. Checklist cho Java OkHttp adapter tin cậy

- [ ] Một `OkHttpClient` được tái sử dụng, timeout được cấu hình theo SLA và deadline đầu-cuối.
- [ ] Chọn `execute` cho luồng cho phép chặn; `enqueue` cho luồng cần callback bất đồng bộ.
- [ ] Không dùng một `Call` quá một lần; tạo `Call` mới khi cần retry hợp lệ.
- [ ] Phân biệt `onFailure(IOException)` với `onResponse(Response)`, kể cả response `4xx/5xx`.
- [ ] Bắt lỗi **đọc body trong `onResponse`**, không trông chờ callback thứ hai.
- [ ] Đóng `Response` trên mọi nhánh, kể cả lỗi HTTP, decode, cancellation và exception.
- [ ] Xử lý riêng `204`/body rỗng, media type, JSON sai schema và body quá lớn.
- [ ] Không cập nhật UI trực tiếp hoặc chạy tác vụ CPU/DB nặng kéo dài trên callback thread.
- [ ] Nếu dùng `CompletableFuture`, truyền cancellation xuống `Call` và điều phối kết quả đến muộn.
- [ ] Giám sát `Dispatcher`, hàng đợi, running calls và giới hạn concurrency/rate limit phía ứng dụng.
- [ ] Retry theo **method, hợp đồng idempotency, khả năng replay body, lỗi và deadline**; không retry POST mù quáng.
- [ ] Có HTTP stub test cho `200`, `204`, `404`, `429`, `503`, timeout, TLS, reset và hủy.
- [ ] Log method, route template, status, retry, latency và trace mà không lộ token/payload nhạy cảm.

**Ghi nhớ:** **`execute()`** chặn luồng gọi; **`enqueue(Callback)`** chuyển việc thực thi sang OkHttp Dispatcher và báo kết quả qua `onResponse` hoặc `onFailure`. HTTP status lỗi vẫn đi qua `onResponse` nếu response đã được nhận; body đọc trong callback vẫn có thể thất bại và **`Response` phải được đóng**. Với Java, kết hợp `CompletableFuture`, cancellation, quản lý concurrency và test mạng bất thường giúp tạo HTTP adapter đáng tin cậy mà không biến retry thành thao tác nguy hiểm cho nghiệp vụ.
