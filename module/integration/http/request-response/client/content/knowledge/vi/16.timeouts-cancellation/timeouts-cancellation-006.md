# Hủy CompletableFuture, Call hoặc subscription và phạm vi tác dụng

Trong ứng dụng tích hợp dịch vụ, người dùng đóng trang đặt hàng, một HTTP request vượt deadline, hoặc một nhánh của luồng xử lý không còn cần kết quả. Khi đó ứng dụng thường gọi `future.cancel(true)`, `call.cancel()` hoặc `subscription.cancel()`. Các API trông giống nhau vì cùng thể hiện ý định **không tiếp tục chờ hoặc tiêu thụ kết quả**, nhưng tác động thực tế đến HTTP request, socket, connection pool và máy chủ khác nhau đáng kể.

Bài thuộc chương **Timeout và hủy** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Trên Java 21 và Spring Framework 6.1/Spring Boot 3.3, ta khảo sát **JDK HttpClient với `CompletableFuture`**, **OkHttp với `Call`**, **Spring WebClient/Reactor với `Subscription` và `Disposable`**, cùng những hệ thống dùng RestClient/RestTemplate hoặc OpenFeign đồng bộ. Ta sẽ phân biệt cancellation, timeout và HTTP error; quản lý response body và tài nguyên; xử lý retry/idempotency; quan sát và kiểm thử các tình huống mạng bất thường.

**Nguyên tắc xuyên suốt:** hủy ở phía client là một **tín hiệu điều khiển và yêu cầu giải phóng tài nguyên theo khả năng triển khai**, **không phải giao dịch rollback** và cũng không phải bằng chứng máy chủ chưa xử lý request.

## 1. Phân biệt cancellation, timeout và failure

Ba thuật ngữ thường xuất hiện cùng nhau nhưng không đồng nghĩa:

| Hiện tượng | Tác nhân khởi phát | Ý nghĩa tối thiểu | Điều **không** được suy ra |
|---|---|---|---|
| **Cancellation** | Người dùng, caller, task scope hoặc subscription | Caller không còn muốn tiếp tục đợi/nhận tín hiệu; yêu cầu dừng công việc | Server chưa nhận request hoặc đã rollback |
| **Timeout** | Một giới hạn thời gian như connect/read/response/operation deadline | Thời gian chờ tương ứng đã vượt ngưỡng | Tất cả bước đã ngừng ngay tức thì, hoặc có HTTP status `504` |
| **HTTP error** | Server/gateway thực sự gửi response status `4xx`/`5xx` | Client đã có HTTP response với status | Đây là local timeout/cancellation |
| **Transport failure** | TCP reset, DNS, TLS, I/O exception | HTTP exchange không hoàn tất như mong đợi | Luôn an toàn retry các request có tác dụng phụ |
| **Decode/contract error** | JSON sai, media type sai, schema thiếu field | Có thể đã nhận response HTTP thành công nhưng dữ liệu không dùng được | Tăng connect timeout sẽ sửa lỗi |

Một timeout ở tầng reactive có thể **gây cancellation upstream** rồi tạo `TimeoutException` cho downstream. Như vậy, cùng một tình huống có thể được quan sát dưới hai góc nhìn: *upstream bị cancel* và *caller nhận error timeout*. Phải ghi rõ chỗ nào đang quan sát, không đếm trùng hoặc suy ngược sai.

**HTTP 408/504 không phải tên thay thế của exception timeout client.** Chỉ ghi `http.status_code=504` khi gateway thật sự gửi response `504 Gateway Timeout`.

## 2. Hủy ở giai đoạn nào của HTTP exchange?

Một request có thể nằm ở nhiều giai đoạn:

```mermaid
flowchart TD
    A["Tạo request / publisher / Call"] --> B["Chờ lập lịch, subscription hoặc pool lease"]
    B --> C["DNS / TCP connect / TLS"]
    C --> D["Gửi request headers và body"]
    D --> E["Server đã nhận và có thể xử lý"]
    E --> F["Nhận response status/headers"]
    F --> G["Đọc response body / stream"]
    G --> H["Decode, validate, ghi dữ liệu nghiệp vụ"]
    I["Cancellation / deadline"] -.-> B
    I -.-> C
    I -.-> D
    I -.-> E
    I -.-> F
    I -.-> G
    I -.-> H
```

Phạm vi tác động phụ thuộc **thời điểm** và **API/transport**:

- **Trước khi request bắt đầu hoặc trước khi subscribe:** có thể tránh hoàn toàn việc tạo HTTP exchange. Ví dụ một `Mono` WebClient cold chưa được subscribe thông thường chưa gửi request.
- **Đang chờ pool:** hủy có thể rút nhu cầu khỏi hàng đợi acquire, không cần mở socket hoặc gửi HTTP. Cần kiểm tra tính năng của pool/connector thực tế.
- **Đang connect:** transport có thể cố dừng việc mở connection, giải phóng socket hoặc báo hủy.
- **Đang gửi body:** một phần hoặc toàn bộ request có thể đã đến server; không biết máy chủ đã commit tác dụng phụ chưa.
- **Đang chờ response:** server có thể đang xử lý request. Cancel không có nghĩa server có thể hoặc sẽ dừng công việc.
- **Đã nhận response headers nhưng đang đọc body:** cancel/close có thể cắt stream, khiến connection bị đóng hoặc stream HTTP/2 được reset.
- **Đã nhận đầy đủ response và đang decode/ghi DB:** hủy HTTP exchange **không tự hủy** tác vụ CPU, database transaction hoặc việc cập nhật trạng thái ở tầng ứng dụng.

Đây là lý do cần định nghĩa **cancellation propagation**: tín hiệu hủy được truyền từ caller xuống nhánh công việc nào và ngừng ở ranh giới nào, thay vì chỉ gọi một API rồi cho rằng mọi thứ đã dừng.

## 3. Hủy CompletableFuture của JDK HttpClient trên Java 21

JDK `java.net.http.HttpClient` hỗ trợ gửi đồng bộ qua `send(...)` và bất đồng bộ qua `sendAsync(...)`. `sendAsync` trả về `CompletableFuture<HttpResponse<T>>`; với triển khai mặc định trên Java 21, future này **có hỗ trợ cancellation HTTP exchange**.

Ví dụ:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(600))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock?sku=A1"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> exchange =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// Caller xác định kết quả không còn cần thiết:
boolean accepted = exchange.cancel(true);
```

Giải thích:

1. `exchange` đại diện cho kết quả của HTTP exchange bất đồng bộ.
2. `cancel(true)` trên future **có thể hủy do JDK HttpClient mặc định trả về** sẽ cố hủy exchange khi nó chưa hoàn thành, với mục đích giải phóng resource sớm.
3. `accepted` cho biết future có chấp nhận chuyển sang trạng thái hủy theo quy tắc `CompletableFuture` hay không; **không phải** xác nhận server đã dừng xử lý.
4. Tài liệu Java 21 khẳng định **không bảo đảm chính xác thời điểm** yêu cầu hủy được xử lý; request có thể đã được gửi, server có thể đã bắt đầu xử lý, resource có thể chỉ được giải phóng bất đồng bộ.
5. Với HTTP/1.1, hủy có thể làm đóng connection đột ngột; với HTTP/2, có thể reset stream, và hành vi khác tùy thời điểm/transport.

**Chi tiết rất quan trọng về tham số `true`:** `CompletableFuture.cancel(boolean mayInterruptIfRunning)` **nói chung** không dùng `mayInterruptIfRunning` để điều khiển thread theo cách của `FutureTask`. Tuy nhiên, JDK HttpClient mặc định có cơ chế future cancelable riêng; tài liệu Java 21 mô tả cụ thể `cancel(true)` để cố hủy HTTP exchange. Không suy rộng rằng gọi `cancel(true)` trên **mọi** `CompletableFuture` từ mọi thư viện sẽ ngắt socket.

### 3.1. Trạng thái của future sau cancel

Một future bị hủy có thể dẫn tới `CancellationException` khi caller dùng `join()` hoặc `get()`. Với các stage phụ thuộc, lỗi có thể được bọc bởi `CompletionException`/`ExecutionException` tùy cách quan sát.

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionException;

try {
    HttpResponse<String> response = exchange.join();
    System.out.println(response.statusCode());
} catch (CancellationException ex) {
    // Caller đã hủy future theo mô hình CompletableFuture.
} catch (CompletionException ex) {
    // I/O error, request timeout hoặc lỗi khác:
    // cần kiểm tra nguyên nhân, không coi tất cả là cancel.
    Throwable root = ex.getCause();
    System.err.println(root == null ? ex : root);
}
```

Không phân loại mọi `CompletionException` là cancellation. Nó còn có thể bọc `HttpTimeoutException`, `IOException`, lỗi parser hoặc exception do code callback gây ra.

### 3.2. Hủy future đã hoàn thành không đảo ngược kết quả

Nếu server đã gửi response và `exchange` đã complete, một lần gọi `cancel(true)` sau đó không làm response biến mất hoặc rollback tác dụng phụ. Cancellation cạnh tranh với completion theo thời gian; một request có thể hoàn tất **ngay trước** lúc signal hủy tới.

Do đó telemetry nên phân biệt:

- `CANCEL_REQUESTED`: caller đã thử hủy.
- `CANCELLED_LOCALLY`: future/subscription đi vào trạng thái hủy theo API.
- `HTTP_COMPLETED`: có response hoàn chỉnh.
- `SERVER_OUTCOME_UNKNOWN`: phía client không có bằng chứng kết quả tác dụng phụ.

Những trạng thái này không phải enum bắt buộc của JDK; đó là cách đặt tên trong domain monitoring để tránh kết luận quá mức.

## 4. Đừng nhầm CompletableFuture.orTimeout với cancel(true)

`CompletableFuture.orTimeout(duration, unit)` và `completeOnTimeout(value, duration, unit)` là **phương thức quản lý việc hoàn thành future**. Chúng không tương đương với một lệnh hủy I/O được document riêng bởi JDK HttpClient.

| API | Tác động ở tầng future | Không được giả định |
|---|---|---|
| `future.cancel(true)` | Cố chuyển future sang canceled; với future cancelable của JDK HttpClient mặc định, cố hủy HTTP exchange | Server rollback hoặc socket ngắt đồng bộ tức thì |
| `future.orTimeout(2, SECONDS)` | Làm **chính future đó** complete exceptionally với timeout khi chưa hoàn thành | Tự kích hoạt đúng quy trình `cancel(true)` ở underlying HTTP exchange |
| `future.completeOnTimeout(fallback, 2, SECONDS)` | Complete future bằng giá trị fallback khi quá hạn | Request đã dừng; fallback nghĩa là kết quả thật không tồn tại |
| `request.timeout(Duration)` | Request-level response timeout theo JDK HttpClient | Deadline cho chuỗi retry, các task và DB |
| `client.connectTimeout(Duration)` | Connect timeout cho kết nối mới | Request timeout hoặc deadline toàn nghiệp vụ |

Mẫu dễ sai:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.completeOnTimeout(
        fakeSuccessfulResponse, 1, java.util.concurrent.TimeUnit.SECONDS);
```

Ở đây `fakeSuccessfulResponse` phải là một `HttpResponse<String>` giả nếu muốn code compile. Vấn đề không chỉ là kiểu Java: **trả về giá trị trông như response thật** có thể che dấu một request đang chạy, khiến nghiệp vụ hiểu nhầm upstream đã xử lý thành công. Không dùng fallback giả cho tác vụ thanh toán/tạo đơn.

### Tách rõ deadline và cơ chế hủy

Một cách thiết kế là: deadline tổng được quản lý ở use case; khi hết deadline, use case ra lệnh hủy **chính future HTTP còn đang chạy** nếu đã có handle tương ứng. Dùng `orTimeout` để biểu diễn time limit của future có thể phù hợp, nhưng nếu yêu cầu giải phóng I/O chủ động thì phải kiểm chứng cơ chế cancellation của future/transport chứ không mặc định `orTimeout` đủ.

Đừng gọi `cancel(true)` lên một future bất kỳ ở cuối chain rồi giả định chắc chắn nó hủy exchange gốc. **JDK 21 có tài liệu riêng cho các future cancelable trả về/derive từ `sendAsync`**, còn các future do ứng dụng tự tạo, chuyển đổi hoặc kết hợp từ thư viện khác có thể có semantics khác. Khi cần bảo đảm rõ, giữ ownership của **handle HTTP gốc** và kiểm thử cancellation propagation.

## 5. Chain futures, allOf và hủy nhiều nhánh

Một nghiệp vụ có thể gửi hai HTTP request song song:

```java
CompletableFuture<HttpResponse<String>> inventory =
        client.sendAsync(stockRequest,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> pricing =
        client.sendAsync(priceRequest,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<Void> combined =
        CompletableFuture.allOf(inventory, pricing);
```

**Hủy `combined` không phải hợp đồng chung bảo đảm mọi future con và HTTP exchange tương ứng đều được hủy.** `CompletableFuture.allOf(...)` chủ yếu tổng hợp trạng thái hoàn thành; nó không phải một cấu trúc quản lý vòng đời của mọi tác vụ con.

Nếu người dùng hủy cả thao tác và adapter sở hữu hai handle:

```java
// Khi lệnh hủy toàn nghiệp vụ được chấp nhận:
inventory.cancel(true);
pricing.cancel(true);
combined.cancel(true);
```

Cần thiết kế ai là chủ sở hữu các handle này, tránh hủy nhầm request đã được dùng bởi nghiệp vụ khác. Một future có thể đã hoàn tất ở thời điểm nhận lệnh hủy; việc gọi `cancel` không tạo ra cơ chế rollback.

Với `thenApply`, `thenCompose`, `handle` hay một library wrapper, cần xác định propagation theo đúng abstraction. JDK HttpClient 21 document khả năng cancel của future phát sinh từ các future cancelable, nhưng điều đó **không áp dụng chung cho mọi Future/CompletionStage của mọi connector**.

### Cancel một task CPU không giống cancel HTTP I/O

Giả sử HTTP response đã được giải mã, sau đó ứng dụng chạy:

```java
CompletableFuture<Stock> parsed = exchange.thenApply(
        response -> parseAndValidate(response.body()));
```

Nếu stage parse đang chạy CPU-bound, hủy `exchange` quá muộn có thể không ngắt đoạn code Java đã bắt đầu; hủy `parsed` cũng không chứng minh parse/ghi DB đã dừng. Cần cooperative cancellation hoặc deadline check cho những bước quan trọng ngoài HTTP, và đảm bảo database transaction có boundary riêng.

## 6. HttpClient.send đồng bộ và Thread.interrupt trên Java 21

Với `HttpClient.send(...)`, không có `CompletableFuture` được trả về để caller gọi `cancel(true)`. Phương thức đồng bộ có thể kết thúc bằng `InterruptedException` khi thread đang chờ bị interrupt. Tài liệu Java 21 nói triển khai mặc định **cố hủy HTTP exchange** trong tình huống này, nhưng không bảo đảm server chưa nhận request hoặc resource đã được giải phóng tức thời.

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public String readStock(
        HttpClient client, HttpRequest request) {

    try {
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "HTTP status " + response.statusCode());
        }
        return response.body();

    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Operation interrupted; remote outcome unknown", ex);
    } catch (IOException ex) {
        throw new IllegalStateException(
                "Transport failure; inspect cause", ex);
    }
}
```

Tại sao cần `Thread.currentThread().interrupt()`? Khi `InterruptedException` được ném, trạng thái interrupt thường đã được xóa trong quá trình phát hiện. Restore cờ giúp tầng gọi/worker runtime biết thao tác bị yêu cầu dừng.

Không dùng `Thread.stop()` hay ép thread dừng không kiểm soát. Với RestClient/RestTemplate/OpenFeign đồng bộ, interrupt semantics còn phụ thuộc request factory/HTTP transport bên dưới; **không suy ra** chúng có cancellation API giống JDK sendAsync.

### Virtual threads không loại bỏ nhu cầu cancel

Java 21 virtual threads có thể giúp ứng dụng tạo nhiều tác vụ chờ I/O hơn với chi phí thread thấp hơn, nhưng:

- Cùng một request vẫn có network latency và timeout.
- Hủy virtual thread ở tầng task không bảo đảm upstream dừng.
- Connection pool, quota và số request đồng thời vẫn hữu hạn.
- Cần propagation của deadline/cancellation qua nhiều task con.
- Không dựa vào interrupt như cách duy nhất để hoàn tác `POST` có tác dụng phụ.

## 7. Call.cancel(): ví dụ với OkHttp

Khái niệm `Call` phổ biến ở **OkHttp** (và các facade như Retrofit sử dụng kiểu Call theo API của chúng). Một OkHttp `Call` đại diện cho **một lần thực thi request/response**, có thể được chạy đồng bộ qua `execute()` hoặc bất đồng bộ qua `enqueue(Callback)`.

```java
import okhttp3.Call;
import okhttp3.OkHttpClient;
import okhttp3.Request;

OkHttpClient client = new OkHttpClient();

Request request = new Request.Builder()
        .url("https://inventory.example.com/v1/stock?sku=A1")
        .get()
        .build();

Call call = client.newCall(request);

// Caller không cần kết quả nữa:
call.cancel();
boolean cancelRequested = call.isCanceled();
```

**`Call.cancel()` yêu cầu transport hủy call nếu còn có thể.** Nó có thể khiến hoạt động I/O thất bại, ngừng socket/HTTP stream hoặc ngừng một call đang xếp hàng trước khi chạy. Nhưng nếu call đã hoàn tất thì không thể đảo ngược. Nếu server đã xử lý `POST`, local cancel không rollback.

### 7.1. Một Call chỉ được execute/enqueue một lần

`Call` không phải HTTP client reusable:

- Tái sử dụng **`OkHttpClient`** để tận dụng connection pool/dispatcher.
- Tạo **`Call` mới** cho một exchange mới.
- Không gọi `execute()` hoặc `enqueue()` hai lần trên cùng Call; đây là lỗi lifecycle.
- Để retry, tạo Call khác hoặc dùng cơ chế follow-up/retry có chính sách và hợp đồng nghiệp vụ phù hợp.
- Giữ idempotency key giống nhau cho cùng một ý định giao dịch nếu API cam kết hỗ trợ.

### 7.2. Async callback và hủy Call

```java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient();
Request request = new Request.Builder()
        .url("https://inventory.example.com/v1/stock?sku=A1")
        .get()
        .build();

Call call = client.newCall(request);

call.enqueue(new Callback() {
    @Override
    public void onFailure(Call current, IOException ex) {
        if (current.isCanceled()) {
            // Đã có yêu cầu hủy, nhưng kiểm tra thêm race/cause
            // trước khi ghi là nguyên nhân duy nhất.
        } else {
            // DNS, TLS, read timeout hoặc network failure khác.
        }
    }

    @Override
    public void onResponse(Call current, Response response)
            throws IOException {
        try (response) {
            int status = response.code();
            // Tiêu thụ body trong giới hạn kích thước, validate status.
        }
    }
});

// Một sự kiện khác (người dùng hủy, deadline) có thể gọi:
call.cancel();
```

Callback có thể cạnh tranh với cancellation: `onResponse` có thể đã đến trước lúc caller cancel. Kiểm tra `isCanceled()` giúp phân loại, nhưng không dùng riêng flag này như bằng chứng request đã bị cắt trước khi server xử lý.

**Luôn đóng `Response`/`ResponseBody`** khi hoàn tất đọc; điều này đặc biệt quan trọng với streaming. Cancel call và đóng response body là hai trách nhiệm có liên quan nhưng không thay thế nhau. Nếu application đang giữ stream đã nhận, phải đóng resource đúng cách.

### 7.3. OkHttp call timeout khác response/read timeout

OkHttp có giới hạn `callTimeout` bao phủ vòng đời call theo API: gồm DNS, kết nối, ghi request, server processing, đọc response body và các redirect/retry nội bộ trong phạm vi call. Điều này khác với connect timeout và read timeout cho từng giai đoạn.

```java
import java.time.Duration;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(Duration.ofMillis(500))
        .readTimeout(Duration.ofSeconds(2))
        .callTimeout(Duration.ofSeconds(3))
        .build();
```

Giá trị chỉ minh họa; `callTimeout` vẫn không phải deadline cho **nhiều Call tách biệt** ở tầng nghiệp vụ, thao tác DB hay một batch nhiều upstream. Timeout có thể gây transport abort, nhưng không đồng nghĩa server rollback.

### 7.4. Retrofit Call cũng không có ý nghĩa rollback

Nếu ứng dụng dùng Retrofit, `retrofit2.Call<T>` có `cancel()`/`isCanceled()` theo API của Retrofit và thường dùng OkHttp bên dưới. Cần kiểm tra cách converter, callback và client thực thi xử lý hủy. **Không nhầm `retrofit2.Call` với `okhttp3.Call` là cùng một object**, và không mặc định mọi thư viện có tên `Call` đều định nghĩa cancellation giống nhau.

## 8. Spring WebClient: subscription, Subscriber và Disposable

WebClient thường trả `Mono<T>` hoặc `Flux<T>`. Đây là **publisher mô tả luồng công việc**; với HTTP publisher thông thường, network exchange bắt đầu khi có subscription.

Ở mức Reactive Streams:

- `Publisher` cung cấp dữ liệu/tín hiệu cho subscriber.
- `Subscriber` nhận một `Subscription` qua `onSubscribe(...)`.
- `Subscription.request(n)` yêu cầu dữ liệu.
- `Subscription.cancel()` báo subscriber không còn quan tâm đến các tín hiệu tiếp theo.

Trong Reactor, các overload của `subscribe(...)` thường trả `Disposable`; gọi `dispose()` là một cách yêu cầu hủy subscription đó.

### 8.1. Trước subscribe, thường chưa có HTTP I/O

```java
import reactor.core.publisher.Mono;

Mono<Stock> stockPublisher = webClient.get()
        .uri("/v1/stock?sku={sku}", "A1")
        .retrieve()
        .bodyToMono(Stock.class);

// Chưa subscribe: thông thường chưa gửi HTTP request.
```

`Stock` ở các ví dụ là DTO ứng dụng tự định nghĩa, chẳng hạn `record Stock(String sku, Integer available) {}`.

Nếu chưa subscribe, không có active subscription để cancel. Một publisher bị bỏ không dùng có thể không tạo request; điều này khác với JDK `sendAsync(...)`, vốn bắt đầu HTTP exchange khi gọi phương thức.

### 8.2. Hủy bằng Disposable.dispose()

```java
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Stock> operation = webClient.get()
        .uri("/v1/stock?sku={sku}", "A1")
        .retrieve()
        .bodyToMono(Stock.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // Phía upstream quan sát subscription bị hủy.
                // Không suy ra server rollback.
            }
        });

Disposable disposable = operation.subscribe(
        stock -> handleStock(stock),
        failure -> handleFailure(failure));

// Khi chủ sở hữu của subscription quyết định không cần kết quả:
disposable.dispose();
```

`handleStock` và `handleFailure` đại diện cho callback của ứng dụng. Khi dùng `subscribe` trực tiếp, caller phải giữ/dispose handle theo lifecycle. **Trong WebFlux controller/service, thường nên trả Mono/Flux cho framework thay vì tự subscribe**; tự subscribe tạo luồng riêng, khiến lỗi, backpressure và cancellation khó được truyền theo request của người dùng.

### 8.3. Hủy bằng Subscription.cancel()

Tại tầng Reactive Streams thấp hơn, subscriber có thể giữ `Subscription` rồi gọi `cancel()`. API này báo publisher ngừng phát tín hiệu cho subscriber và giải phóng resource theo khả năng triển khai.

Ví dụ minh họa về hợp đồng:

```java
import org.reactivestreams.Subscriber;
import org.reactivestreams.Subscription;

public final class CancelAfterFirst<T> implements Subscriber<T> {
    private Subscription subscription;

    @Override
    public void onSubscribe(Subscription s) {
        this.subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(T item) {
        process(item);
        subscription.cancel();
    }

    @Override
    public void onError(Throwable ex) {
        report(ex);
    }

    @Override
    public void onComplete() {
        // Hoàn tất tự nhiên.
    }

    private void process(T item) {}
    private void report(Throwable ex) {}
}
```

Ví dụ này chỉ minh họa signal; khi viết code Reactor/WebClient thông thường, ưu tiên operator như `take(1)` thay vì tự viết subscriber nếu không cần điều khiển ở mức thấp.

## 9. Cancellation signal không giống onError trong Reactor

Khi subscriber gọi `cancel()`, upstream thường nhận tín hiệu hủy, **không phải một exception được phát xuống subscriber như `onError`**.

Reactor cung cấp:

- `doOnCancel(Runnable)`: thực hiện side effect khi subscription bị hủy.
- `doFinally(Consumer<SignalType>)`: chạy khi stream hoàn tất, lỗi hoặc bị hủy; phân biệt `ON_COMPLETE`, `ON_ERROR` và `CANCEL`.
- `doOnError(...)`: chỉ chạy khi error signal đi qua vị trí operator.
- `doOnTerminate(...)`: xử lý complete/error, không phải cách thay thế `doFinally` nếu muốn quan sát cancel.

Ví dụ:

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<String> publisher = webClient.get()
        .uri("/v1/stock?sku=A1")
        .retrieve()
        .bodyToMono(String.class)
        .doOnCancel(() ->
                metrics.recordCancelRequested("inventory"))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                metrics.increment("inventory", "cancel");
            } else if (signal == SignalType.ON_ERROR) {
                metrics.increment("inventory", "error");
            } else {
                metrics.increment("inventory", "complete");
            }
        });
```

`metrics` là một abstraction ứng dụng trong ví dụ, không phải class framework có sẵn. Không ghi metric theo raw URI/SKU/token vì có thể gây cardinality cao hoặc lộ bí mật.

### Điều gì xảy ra khi dùng Mono.timeout?

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Stock> upstream = webClient.get()
        .uri("/v1/stock?sku=A1")
        .retrieve()
        .bodyToMono(Stock.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // Upstream của timeout bị cancel.
            }
        });

Mono<Stock> downstream = upstream
        .timeout(Duration.ofMillis(800))
        .doOnError(TimeoutException.class, ex -> {
            // Downstream nhìn thấy lỗi timeout.
        })
        .doFinally(signal -> {
            if (signal == SignalType.ON_ERROR) {
                // Pipeline ở sau timeout kết thúc bằng lỗi.
            }
        });
```

Nếu `timeout` thắng cuộc đua với response:

1. Operator timeout gửi tín hiệu cancel tới subscription upstream.
2. Upstream có thể quan sát `SignalType.CANCEL`.
3. Subscriber downstream có thể nhận `TimeoutException` qua `onError`.
4. HTTP connector có thể cố hủy exchange và giải phóng tài nguyên.

**Một timeout có thể được ghi nhận là cancel ở upstream và error ở downstream.** Điều này đúng về mặt tín hiệu nhưng nếu metric tổng hợp không rõ vị trí, dashboard sẽ đếm trùng “sự cố”.

`doFinally(...)` chạy sau khi tín hiệu đã được truyền xuống downstream tại vị trí đó; một test cần đợi side effect khi cần assert giá trị metric, không giả định counter đã cập nhật đồng bộ ngay sau `block()` trả về.

## 10. Hủy do take, timeout, switch hoặc người dùng

Không phải mọi `CANCEL` ở Reactor đều là dấu hiệu ứng dụng gặp lỗi:

| Tình huống | Tại sao upstream bị cancel? | Downstream có nhất thiết là lỗi? |
|---|---|---|
| Người dùng rời trang, subscriber dispose | Kết quả không còn được tiêu thụ | Không |
| `take(1)` trên một Flux dài | Đã nhận đủ một phần tử theo yêu cầu | Không |
| `timeout(...)` thắng trước response | Vượt time limit tại pipeline | Thường có `TimeoutException` |
| `switchMap(...)` thay yêu cầu cũ bằng yêu cầu mới | Kết quả của yêu cầu cũ đã lỗi thời | Không nhất thiết |
| `zip(...)` có nhánh thất bại | Không còn đủ điều kiện tạo kết quả kết hợp | Nhánh khác có thể bị cancel; downstream có lỗi |
| Application shutdown | Scope ngừng nhận/duy trì công việc | Tùy cơ chế shutdown |
| Connection transport bị lỗi | Upstream có thể kết thúc error thay vì cancellation | Có thể là error I/O |

Ví dụ lấy 1 phần tử từ stream:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> firstLine = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(String.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // take(1) có thể khiến upstream được cancel bình thường.
            }
        })
        .take(1);
```

Tùy nội dung và codec, `bodyToFlux(String.class)` có thể không tương ứng từng dòng của event stream; ví dụ dùng để giải thích operator, không phải hướng dẫn parser SSE production. Nếu upstream trả SSE, hãy dùng media type/codec và DTO phù hợp, kết hợp kiểm soát heartbeat, reconnect và cancellation.

**Không cảnh báo sự cố chỉ vì đếm nhiều cancel.** Với tìm kiếm “gõ đến đâu gọi đến đó”, cancel request cũ là hành vi bình thường khi người dùng nhập từ khóa mới.

## 11. Cancellation của WebClient tới Reactor Netty có giới hạn gì?

Với Spring WebClient qua `ReactorClientHttpConnector`, subscription cancellation thường được truyền xuống reactive HTTP exchange. Connector có thể cố ngừng network I/O và release hoặc đóng resource theo tình trạng stream/connection.

Nhưng đừng đồng nhất “đã cancel subscription” với “đã đóng socket”:

- Trong HTTP/1.1, hủy trao đổi hoặc dừng đọc body giữa chừng có thể khiến physical connection không còn tái sử dụng được.
- Trong HTTP/2, transport có thể reset một stream mà vẫn giữ connection chung cho các stream khác, tùy triển khai và thời điểm.
- Nếu request đã gửi, server có thể tiếp tục xử lý dù client không còn đọc kết quả.
- Nếu upstream đã hoàn thành, cancel đến muộn có thể không ảnh hưởng gì.
- Việc release connection/buffer có thể diễn ra bất đồng bộ.
- Một filter/blocking callback do ứng dụng tự viết có thể tiếp tục chạy nếu không hợp tác với cancellation.

**Quan sát thực tế** bằng connection pool metrics, Netty logs có kiểm soát và test mock server thay vì suy luận từ một lần gọi `dispose()`.

### Không block event loop

Trong Reactor Netty, filter hoặc callback tự gọi JDBC blocking, `Thread.sleep()` hoặc SDK đồng bộ lâu có thể làm event loop nghẽn. Cancellation của subscription không tự ngắt mọi đoạn blocking code. Hãy dùng API non-blocking khi có thể; nếu phải chạy blocking work, cô lập trên scheduler phù hợp với giới hạn đồng thời và có phương án dừng theo scope.

## 12. Response body streaming và giải phóng tài nguyên

Cancellation quan trọng nhất khi body chưa được nhận hết, vì một HTTP response có thể giữ connection/stream lâu hơn method call.

### 12.1. JDK BodyHandlers.ofInputStream

```java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = client.send(
        streamRequest, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream in = response.body()) {
    // Đọc body trong giới hạn bytes và deadline riêng.
    // Caller sở hữu InputStream cho tới khi đóng.
}
```

Với `BodyHandlers.ofInputStream()`, `HttpResponse<InputStream>` có thể được trả về **trước khi toàn bộ body được ứng dụng đọc xong**. Hủy future sau khi future đã complete không tự chứng minh stream này được đóng. Caller cần đóng stream, quản lý thời gian đọc/bytes và xử lý I/O exception.

### 12.2. OkHttp ResponseBody

```java
import okhttp3.Call;
import okhttp3.Response;

Call call = client.newCall(request);

try (Response response = call.execute()) {
    // Đọc response.body() trong phạm vi thích hợp,
    // kiểm tra status, Content-Type và dung lượng.
}
// Response.close() đóng underlying ResponseBody.
```

Không để response body streaming thoát khỏi method mà không có chủ sở hữu việc đóng. Việc “cancel call” không thay thế `try-with-resources` cho một response đã được giao cho caller.

### 12.3. WebClient và DataBuffer

Với WebClient, các body extractor/codec quản lý nhiều phần của resource lifecycle. Nếu ứng dụng xử lý `DataBuffer` trực tiếp, phải hiểu cách release buffer và cancellation; ví dụ Reactor Netty có thể sử dụng pooled buffers.

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<DataBuffer> body = webClient.get()
        .uri("/v1/download")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .doOnDiscard(DataBuffer.class, DataBufferUtils::release);
```

`doOnDiscard` hỗ trợ release những buffer bị operator loại bỏ, nhưng **không tự release mọi buffer đã giao cho consumer**. Nếu tự viết consumer xử lý `DataBuffer`, consumer phải release theo contract; cách khác dùng API Spring thích hợp để ghi file/stream và quản lý cleanup.

Một test cần cancel giữa lúc đang nhận chunks, rồi xác minh memory/resource không tăng không giới hạn và connection provider không giữ leased connection vĩnh viễn.

## 13. Cancellation khác timeout ở các pha của HTTP client

Các timer riêng vẫn cần thiết dù ứng dụng có cancellation:

| Loại thời gian chờ | Chặn ở đâu | Ví dụ | Lưu ý hủy |
|---|---|---|---|
| Pool acquire/connection request timeout | Đang đợi connection từ pool | Apache HC5 `connectionRequestTimeout`; Netty `pendingAcquireTimeout` | Có thể chưa gửi request tới server |
| Connect timeout | Đang thiết lập connection mới | JDK `connectTimeout`; Netty `CONNECT_TIMEOUT_MILLIS` | Không giới hạn server xử lý trên connection reused |
| Response/read timeout | Chờ response/dữ liệu | JDK `HttpRequest.timeout`; Netty `responseTimeout`; OkHttp `readTimeout` | Semantics khác nhau theo transport |
| Whole call timeout | Phạm vi một Call | OkHttp `callTimeout` | Không bao phủ các call tách biệt ngoài call |
| Reactive pipeline timeout | Chờ tín hiệu publisher | Reactor `Mono.timeout` | Có thể cancel upstream và báo TimeoutException downstream |
| Business deadline | Toàn workflow | 1.500 ms cho OrderService | Bao gồm retries, backoff, JSON decode, DB |

Các timer trên không cộng cơ học thành SLA tổng. Một call có thể chờ pool, mở connection, gửi body, chờ response, decode; nhiều attempts có thể làm tổng thời gian vượt ngân sách nghiệp vụ.

### Ví dụ deadline với retry

```text
Deadline toàn nghiệp vụ:                 1.500 ms
Inventory GET lần 1:                      600 ms (timeout)
Backoff trước retry:                      100 ms
Inventory GET lần 2:                      400 ms
Validate JSON + nghiệp vụ:                150 ms
Thời gian dành cho DB/nhánh còn lại:      250 ms
                                         --------
                                         1.500 ms
```

Nếu lần 1 hết hạn và caller cancel future/Call/subscription, phải đảm bảo lần thử mới chỉ dùng **thời gian còn lại**. Không reset deadline toàn nghiệp vụ thành 1.500 ms cho mọi attempt.

### Reactor: timeout và retry ở thứ tự khác nhau

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

// Policy minh họa: chỉ retry một số lỗi HTTP tạm thời của GET.
Retry retryForStock = Retry.backoff(1, Duration.ofMillis(100))
        .filter(InventoryRetryPolicy::isRetryable);

// Giới hạn riêng cho mỗi subscription/attempt:
Mono<Stock> perAttempt = fetchStock()
        .timeout(Duration.ofMillis(600))
        .retryWhen(retryForStock);

// Giới hạn cho cả chuỗi retry và backoff:
Mono<Stock> totalDeadline = fetchStock()
        .retryWhen(retryForStock)
        .timeout(Duration.ofMillis(1200));
```

`fetchStock()` và `InventoryRetryPolicy.isRetryable(Throwable)` là thành phần ứng dụng, không phải method có sẵn của Reactor. `Retry.backoff(1,...)` ở đây là **một lần thử lại bổ sung**, không phải tổng một attempt.

Nếu policy retry mọi lỗi bao gồm `TimeoutException`, việc đặt timeout **trước** retry có thể khiến nhiều lần cancel + subscribe tiếp nhau. Nếu timeout **sau** retry, khi deadline tổng hết nó có thể cancel cả chuỗi. Cần classifier rõ ràng, không tự retry cancellation do người dùng hủy.

## 14. Hủy không chứng minh một POST chưa được xử lý

Tình huống thanh toán là kiểm thử quan trọng nhất cho semantics cancellation.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant O as OrderService / Client
    participant P as Payment API
    U->>O: Xác nhận đơn hàng #901
    O->>P: POST /payments, Idempotency-Key: order-901
    P->>P: Lưu giao dịch và xác nhận thu tiền
    U-->>O: Rời trang / hủy chờ kết quả
    O--xP: Cancel subscription / Call / future
    Note over O: Client ngừng quan tâm response
    Note over P: Giao dịch có thể đã hoàn tất
    O->>P: Đối soát theo order-901 / payment ID
    P-->>O: Trạng thái giao dịch thực
```

Với một `POST` có tác dụng phụ:

1. Hủy local call không nhất thiết đến server.
2. Server có thể đã commit trước khi nhận được socket close/stream reset.
3. Nếu retry với **idempotency key mới**, upstream có thể xem là yêu cầu tạo giao dịch khác.
4. Nếu hủy subscription sau khi user đóng trang, **nghiệp vụ thanh toán không nên chỉ phụ thuộc lifecycle của HTTP request người dùng**, nếu hệ thống cần hoàn tất/đối soát giao dịch an toàn.
5. Có thể dùng một durable command/job/outbox, lưu trạng thái `PENDING/UNKNOWN` và tiếp tục đối soát bằng khóa nghiệp vụ, tùy kiến trúc.
6. Chỉ đánh dấu `FAILED` khi có bằng chứng kết quả thất bại theo hợp đồng hoặc sau quy trình xác định trạng thái.

**Đừng gộp “user hủy giao diện” và “user yêu cầu hủy giao dịch” vào một thao tác cancel network.** Hủy giao dịch ở server, nếu được hỗ trợ, là **một API nghiệp vụ riêng** có xác thực, trạng thái, idempotency và quy tắc xử lý cạnh tranh.

### Bảng chắc chắn của kết quả

| Thời điểm hủy | Biết được điều gì? | Có được tự kết luận server chưa xử lý? |
|---|---|---|
| Publisher WebClient chưa subscribe | Exchange này thường chưa được tạo | Có cơ sở nói exchange đó chưa phát sinh, nếu không có nguồn phụ khác |
| Request còn ở hàng đợi pool, chưa mở connection/gửi bytes | Attempt này chưa gửi HTTP | Có cơ sở cao, nếu xác minh đúng pha |
| Đang connect, chưa gửi request | Chưa hoàn tất connection | Thường chưa gửi request ứng dụng trên connection đó, nhưng cần evidence đúng transport |
| Một phần request body đã gửi | Server có thể đã nhận dữ liệu | **Không** |
| Đã gửi đủ body, chờ response | Server có thể đã commit | **Không** |
| Đã nhận response 2xx, đang parse | Có status thành công theo HTTP | Hủy không rollback kết quả server |
| Sau khi đã lưu DB local | Có thêm tác dụng phụ nội bộ | Hủy HTTP không rollback DB |

Các mức chắc chắn mang tính phân tích giai đoạn, không phải API guarantee tuyệt đối của mọi connector. Muốn dựa vào “chưa gửi request” cần telemetry/kiểm thử transport đáng tin cậy.

## 15. Cancellation, retry và side effects của nhiều subscription

Với WebClient, hai lần subscribe vào cùng một `Mono` HTTP cold có thể tạo **hai HTTP requests**. Nếu một subscribe bị cancel, subscribe thứ hai có thể vẫn hoạt động độc lập.

```java
Mono<PaymentResponse> publisher = paymentGateway.createPayment(
        orderId, idempotencyKey);

Disposable a = publisher.subscribe(
        value -> handleFirst(value),
        error -> handleFirstError(error));

Disposable b = publisher.subscribe(
        value -> handleSecond(value),
        error -> handleSecondError(error));

a.dispose(); // Không mặc nhiên hủy b.
```

Các hàm `handleFirst`/... là callback của ứng dụng. Nếu request có tác dụng phụ, việc vô tình subscribe hai lần là lỗi thiết kế dù idempotency key có thể giảm hậu quả.

Không dùng `cache()` hoặc `share()` tùy tiện cho kết quả theo user/tenant: nó làm thay đổi subscription/response reuse và có thể lộ dữ liệu giữa caller. Nếu cần một operation duy nhất phục vụ nhiều consumer, thiết kế lifecycle, khóa giao dịch và caching theo đúng ownership.

### Với CompletableFuture cũng vậy

Nếu dùng hai `sendAsync` riêng để tạo payment, hủy future A không hủy future B, kể cả chúng cùng URI. Phải quản lý **operation identity** và idempotency key. Cancel có tác dụng đến handle cụ thể, không tự hợp nhất các request giống nhau.

## 16. Spring RestClient, RestTemplate và OpenFeign đồng bộ thì hủy thế nào?

`RestClient`, `RestTemplate` và Spring Cloud OpenFeign trong cấu hình đồng bộ thường **không trả về trực tiếp một `Call` hoặc `CompletableFuture` cho caller**. Ví dụ:

```java
Stock stock = restClient.get()
        .uri("/v1/stock?sku={sku}", "A1")
        .retrieve()
        .body(Stock.class);
```

Thread gọi chờ tới khi response hoặc exception. Nếu caller submit việc này vào `ExecutorService` rồi gọi `Future.cancel(true)`, điều đó yêu cầu interrupt task theo semantics executor/future; **việc HTTP transport có dừng I/O không phụ thuộc request factory/client thực tế**, không được coi là một hợp đồng đồng nhất của RestClient.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

ExecutorService executor = java.util.concurrent.Executors
        .newFixedThreadPool(4);

Future<Stock> task = executor.submit(() ->
        restClient.get()
                .uri("/v1/stock?sku=A1")
                .retrieve()
                .body(Stock.class));

// Tại boundary hủy do caller:
task.cancel(true);
```

Ví dụ minh họa; executor phải được shutdown theo application lifecycle và task/error cần được quản lý. `cancel(true)` ở đây chỉ yêu cầu hủy/interruption task theo contract Java, **không chứng minh** request factory Apache/OkHttp/JDK đã hủy network exchange. Nếu cần kiểm soát I/O tốt hơn, cân nhắc API async/reactive có cancellation handle được transport document và kiểm thử.

Với Feign, `RequestInterceptor` chủ yếu chỉnh request trước khi gửi, **không phải công cụ hủy call**. Retryer, timeout và HTTP transport cần thiết kế riêng; không tạo một global interceptor rồi tưởng rằng hủy theo user sẽ được truyền đến các call đang chạy.

## 17. Lifecycle của connection pool khi request bị hủy

Một cancellation có thể ảnh hưởng đến cách transport trả connection về pool:

| Tình huống | Kết quả resource có thể xảy ra | Cách kiểm chứng |
|---|---|---|
| Hủy trước khi acquire connection | Request rời pending queue, không có connection được cấp | Pending giảm, server không nhận request |
| Hủy trong TCP connect | Socket đang tạo bị đóng hoặc transport kết thúc I/O | Connect attempt/FD metrics |
| Hủy khi HTTP/1.1 đã gửi request | Connection có thể bị đóng/discard thay vì reuse | Pool available/leased, reset events |
| Hủy một HTTP/2 stream | Có thể reset stream, connection vẫn phục vụ stream khác | Stream reset và active connections |
| Response body đã trả cho consumer | Consumer còn giữ stream phải đóng | Không còn leased/buffer leak |
| Hủy sau khi response hoàn tất | Không tác động remote; connection có thể đã được reuse | HTTP completion + request timeline |

Đừng kỳ vọng `available` luôn tăng sau cancel: một connection bị hủy giữa body có thể không an toàn để tái sử dụng. Điều cần quan sát là **leased/pending trở lại bình thường**, tài nguyên không rò rỉ, request khác có thể chạy và không còn thao tác zombie kéo dài.

### Không đóng cả client để hủy một request

Một singleton JDK HttpClient, OkHttpClient hoặc Reactor Netty ConnectionProvider có thể đang phục vụ nhiều requests. Nếu cần hủy **một** request, dùng handle tương ứng. Đóng `HttpClient` hoặc dispose toàn pool để hủy một thao tác có thể phá hỏng những request không liên quan.

Đóng client/pool thuộc **application shutdown** hoặc thay transport có kiểm soát, không phải cơ chế cancellation thông thường ở từng request.

## 18. Thiết kế propagation từ web request vào downstream call

Giả sử một Spring WebFlux handler gọi Inventory:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class StockController {
    private final InventoryGateway gateway;

    public StockController(InventoryGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/stock/{sku}")
    public Mono<Stock> stock(@PathVariable String sku) {
        return gateway.getStock(sku)
                .timeout(java.time.Duration.ofSeconds(2));
    }
}
```

Ở đây:

- Handler **trả `Mono`**, không gọi `subscribe()` rồi bỏ quên Disposable.
- Khi downstream subscriber bị hủy do lifecycle của request người dùng/framework, cancellation có thể được truyền vào HTTP exchange nếu connector hỗ trợ.
- `timeout(2s)` giới hạn pipeline ở vị trí đặt, không tự điều phối toàn bộ những việc làm ngoài pipeline.
- Nếu `gateway.getStock` kích hoạt công việc side effect tách rời bằng một `subscribe()` nội bộ, hủy outer subscription **không tự biết handle của công việc detached đó**.
- Trong Spring MVC/Servlet sync hay async, propagation từ client disconnect có thể khác; không mặc định mọi frontend disconnect sẽ ngắt HTTP call đang chạy.

Với việc cần hoàn tất bất kể người dùng rời trang (ví dụ thanh toán, gửi chứng từ), nên chuyển ownership của operation sang workflow bền vững có cơ chế lưu trạng thái; đừng “detach subscription” tùy tiện mà không có durable state, idempotency và giám sát.

## 19. Kiểm thử cancellation thật sự bằng server điều khiển được

Unit test một future đã canceled hoặc một publisher `doFinally(CANCEL)` chỉ kiểm chứng **API signal**, chưa chứng minh request/connection bị hủy ở transport. Cần HTTP mock server có thể chặn từng giai đoạn và ghi nhận số request thực tới server.

### 19.1. Ma trận kiểm thử

| Kịch bản | Thiết lập | Điều cần xác minh |
|---|---|---|
| Hủy WebClient trước subscribe | Tạo Mono nhưng không subscribe | Server nhận 0 request |
| Hủy trong pending pool | Pool max nhỏ, request A giữ connection, B xếp hàng | B rời queue, không xuất hiện trên server |
| Hủy đang connect | Proxy/fault injection gây TCP connect stall | Resource/attempt được giải phóng best effort |
| Hủy JDK future trước response | Server nhận request rồi giữ response | Future cancelled; exchange có thể bị cắt; server count vẫn có thể là 1 |
| Hủy JDK future sau completion | Mock trả response ngay | Không thay kết quả đã complete |
| Hủy OkHttp Call đã enqueue | Server trì hoãn response | Call báo hủy/loại failure đúng; response body đóng |
| Hủy OkHttp Call sau onResponse | Callback đã xử lý | Không hoàn tác HTTP response |
| Hủy subscription WebClient | Server gửi body dài/chunks | `doFinally(CANCEL)`, không leak connection/buffer |
| `take(1)` trên Flux | Upstream gửi nhiều item | Cancel bình thường, không báo network incident |
| `Mono.timeout` | Server accept rồi trì hoãn | Downstream TimeoutException, upstream CANCEL |
| Gateway trả HTTP 504 | Mock trả 504 trong thời gian hợp lệ | HTTP status 504, không local timeout |
| Network reset | Server gửi nửa body rồi cắt kết nối | I/O error, không parse partial response |
| HTTP/2 stream cancel | Nhiều streams chung connection | Cancel một stream không luôn đóng toàn connection |
| POST đã commit rồi cancel | Mock ghi giao dịch, giấu response | Local outcome UNKNOWN, không tạo payment trùng |
| Retry sau cancel | Cấu hình retry GET tạm thời | Cancellation do caller không tự sinh retry |
| Application shutdown | In-flight calls và pool | Không resource leak, không chấm dứt sai các call còn ownership |

### 19.2. Test JDK CompletableFuture bằng HTTP server

Ví dụ ý tưởng test:

1. Mock server lắng nghe `/slow`, đếm request và báo một latch khi đã nhận đủ headers.
2. Tạo `HttpClient.sendAsync(...)` với request timeout dài hơn độ trễ test.
3. Chờ latch xác nhận server đã nhận request.
4. Gọi `future.cancel(true)`.
5. Assert future có trạng thái cancelled hoặc kết thúc theo race được test mô tả.
6. Cho server hoàn tất xử lý giả lập (ví dụ ghi nhận một payment).
7. Xác minh **server đã nhận và vẫn có thể hoàn tất công việc**, dù client future bị cancel.
8. Kiểm tra resource release và không có thread/socket leak kéo dài.

**Nếu assert bắt buộc `cancel(true)` luôn trả về true, test có thể flaky** nếu future hoàn tất trước lệnh hủy. Phải điều khiển thứ tự bằng latch/barrier để xác định giai đoạn.

### 19.3. Test Reactor cancellation với StepVerifier

`StepVerifier` có thể điều khiển và xác nhận tín hiệu cancel ở tầng publisher:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicInteger cancellations = new AtomicInteger();

Mono<String> neverEnding = Mono.<String>never()
        .doOnCancel(cancellations::incrementAndGet);

StepVerifier.create(neverEnding)
        .thenCancel()
        .verify();

// Để xác minh callback/side effect bất đồng bộ trong test
// phức tạp hơn, dùng Awaitility/latch và một thời gian chờ rõ.
```

Test này chứng minh Reactor cancellation signal ở publisher test, **không chứng minh WebClient đã cắt TCP**. Với network transport, dùng WebClient thật trỏ mock server và quan sát request count/pool metrics/stream close events.

### 19.4. Test HTTP/1.1 và HTTP/2 khác nhau

Đối với HTTP/1.1, cancel giữa body có thể khiến connection bị discard; đo số connection tái sử dụng sau đó. Với HTTP/2, một stream bị reset có thể không kéo theo việc đóng physical connection; cần mock server hỗ trợ HTTP/2 và đo stream-level events để kiểm chứng.

Không viết test cứng “cancel phải đóng socket” cho mọi transport/version. Kiểm tra hợp đồng cancellation thực tế: request không còn được tiêu thụ, resource giải phóng trong giới hạn chấp nhận được, và các request khác không bị ảnh hưởng sai.

## 20. Quan sát cancellation: ghi nhận ý định, kết quả local và kết quả remote

Một thiết kế metrics/trace hữu ích nên giữ các chiều thông tin riêng:

| Thuộc tính | Ví dụ | Tại sao cần |
|---|---|---|
| `downstream.service` | `inventory` | Phân loại đối tác |
| `operation` | `get-stock` | Phân biệt GET/POST theo nghiệp vụ |
| `cancel.reason` | `user_abandoned`, `deadline`, `superseded` | Cancel có thể là hành vi bình thường |
| `cancel.requested` | true | Caller đã phát yêu cầu hủy |
| `local.terminal_signal` | `CANCEL`, `ERROR`, `COMPLETE` | Kết quả được nhìn ở vị trí quan sát |
| `failure.kind` | `TIMEOUT`, `CONNECT`, `HTTP`, `DECODE` | Không nhầm các lỗi |
| `http.status_code` | 503 khi có response, khác null | Không gán 504 giả |
| `attempt.count` | 1, 2 | Nhận diện retry |
| `elapsed_ms` | 310 | Phân tích latency và deadline |
| `pool.leased/pending` | Theo transport | Phát hiện resource không release |
| `outcome.certainty` | `known_success`, `known_failure`, `unknown` | Quan trọng với POST có tác dụng phụ |

Không log access token, cookie, số thẻ hoặc body thanh toán. Dùng URI template thay vì raw URL chứa user ID/order ID. Đếm cancellation theo reason, không gộp mọi `CANCEL` thành failure gây báo động sai.

**Không biết được kết quả remote chỉ nhờ trạng thái local.** Nếu cần biết trạng thái Payment, phải dựa vào API đối soát/callback/event hoặc hợp đồng transactional của đối tác.

### Một số chỉ số bất thường

- **Cancellation tăng sau đổi UI tìm kiếm:** có thể bình thường do request cũ bị supersede.
- **Cancellation tăng cùng response timeout:** có thể upstream chậm; phân biệt upstream CANCEL và downstream TimeoutException.
- **Leased pool không giảm sau cancellation:** có thể resource leak, đang chờ cleanup hoặc stream consumer chưa đóng.
- **POST cancel nhiều và outcome UNKNOWN tăng:** cần điều tra idempotency, deadline và thiết kế workflow.
- **HTTP 504 tăng:** đó là gateway response; không gộp với local cancel counts.

## 21. Tình huống tổng hợp: OrderService gọi Inventory và Payment

Một ứng dụng Spring Boot 3.3 có luồng:

```text
OrderService
  ├── GET Inventory → chỉ đọc, có thể retry lỗi tạm thời
  ├── GET Pricing   → chỉ đọc, có thể chạy song song
  └── POST Payment  → có tác dụng phụ, yêu cầu idempotency
```

Chính sách:

1. **Inventory/Pricing:** dùng WebClient/RestClient/JDK HttpClient theo kiến trúc. Khi user đổi SKU hoặc deadline hết, có thể cancel request đang chạy để tránh lãng phí tài nguyên. Nếu retry, giới hạn bởi idempotent GET và thời gian còn lại.
2. **Payment:** khi đã phát lệnh tạo giao dịch, ownership chuyển sang workflow có lưu trạng thái; việc user đóng trang không được tự đánh đồng với “hủy thanh toán”.
3. **Cancellation handle:** với JDK giữ future cancelable; với OkHttp giữ Call; với WebClient trả Publisher cho framework hoặc giữ Disposable nếu chính ứng dụng sở hữu subscription.
4. **Timeout và deadline:** cấu hình connect/response/pool ở transport, thêm operation deadline và không reset deadline ở mỗi retry.
5. **Tài nguyên:** đóng InputStream/ResponseBody và release DataBuffer theo contract, không dispose shared connection pool mỗi request.
6. **Quan sát:** trace ghi reason/terminal signal/status nếu có, không gán remote outcome từ local cancel.
7. **Test:** mock server xác nhận cancellation trước gửi khác sau gửi; đặc biệt POST có thể được commit ngay cả khi client cancel.

### So sánh nhanh cách hủy theo công nghệ

| Công nghệ | Handle hủy thường gặp | Hành vi tối thiểu | Giới hạn |
|---|---|---|---|
| JDK HttpClient `sendAsync` Java 21 | `CompletableFuture.cancel(true)` | Future cancelable mặc định cố hủy HTTP exchange | Best effort; server có thể đã nhận |
| JDK HttpClient `send` | Thread interrupt / `InterruptedException` | Triển khai mặc định cố cancel exchange | Phải restore interrupt; không guarantee remote |
| OkHttp | `Call.cancel()` | Cố dừng một Call đang chạy/chờ | Call one-shot; phải đóng ResponseBody |
| Retrofit | `Call.cancel()` | Hủy theo Retrofit/transport | Không mặc nhiên giống mọi chi tiết OkHttp |
| Spring WebClient + Reactor | `Subscription.cancel()`, `Disposable.dispose()` | Ngừng nhu cầu tín hiệu và truyền cancel upstream | Có thể không đóng physical socket; không rollback |
| Reactor `Mono.timeout(...)` | Timeout operator | Hủy upstream khi timeout và phát error downstream | Không phải connect/response timeout của transport |
| RestClient/RestTemplate/OpenFeign sync | Interrupt task hoặc handle do transport cung cấp | Phụ thuộc underlying request factory/client | Không có unified cancellation API ở facade |

## 22. Những sai lầm cần tránh

1. **Dùng cancellation như rollback:** client không thể suy ra server đã hoàn tác POST.
2. **Đồng nhất HTTP 504 với timeout local:** chỉ có status khi có response.
3. **Coi `CompletableFuture.orTimeout` là `cancel(true)`:** timeout completion không mặc định hủy network I/O.
4. **Coi mọi `CompletableFuture.cancel(true)` ngắt thread/socket:** JDK HttpClient có cơ chế riêng, generic CF không giống `FutureTask`.
5. **Hủy future tổng hợp rồi tin các nhánh HTTP đều đã dừng:** cần quản lý ownership và propagation.
6. **Hủy sau khi HTTP response hoàn tất nhưng không đóng stream:** tài nguyên có thể còn mở.
7. **Tái sử dụng một OkHttp Call:** một Call chỉ execute/enqueue một lần.
8. **Quên đóng OkHttp ResponseBody:** gây leak connection/buffer.
9. **Tự subscribe trong Spring service rồi không giữ Disposable:** mất cancellation theo lifecycle người gọi.
10. **Coi `doOnError` là hook cho cancel:** cancellation là tín hiệu khác.
11. **Đếm `doFinally(CANCEL)` như server failure:** `take(1)` và user supersede có thể cancel bình thường.
12. **Đặt timeout sau retry nhưng mong giới hạn mỗi attempt:** vị trí operator thay đổi phạm vi.
13. **Đặt timeout trước retry nhưng không có deadline tổng:** nhiều attempts có thể vượt SLA.
14. **Retry POST với idempotency key mới sau cancel:** có thể tạo giao dịch trùng.
15. **Đóng toàn client/pool để hủy một request:** gây ảnh hưởng các request khác.
16. **Không đo resource release khi cancel stream:** cancellation có thể bất đồng bộ.
17. **Dùng handler ngủ sau TCP accept để kiểm tra connect timeout:** đó là response timeout.
18. **Coi front-end disconnect chắc chắn hủy backend HTTP call:** phụ thuộc framework và execution model.
19. **Không giới hạn pending queue và concurrent calls:** cancellation không thay thế bulkhead/timeout.
20. **Không ghi lý do cancellation:** khó phân biệt thao tác người dùng bình thường với downstream chậm.

## 23. Câu hỏi tự kiểm tra

1. Cancellation khác timeout và HTTP error như thế nào?
2. Vì sao một `CompletableFuture<HttpResponse<?>>` bị canceled không chứng minh server chưa nhận request?
3. JDK HttpClient 21 document hành vi nào khi gọi `cancel(true)` trên future từ `sendAsync`?
4. Vì sao không nên suy rộng đó cho mọi `CompletableFuture`?
5. `orTimeout` và `completeOnTimeout` làm gì với trạng thái future? Chúng có bảo đảm dừng socket không?
6. Vì sao `CompletableFuture.allOf(...).cancel(true)` không phải hợp đồng chung hủy mọi future con?
7. Với `HttpClient.send` đồng bộ, phải làm gì khi bắt `InterruptedException`?
8. Hủy một OkHttp Call có đảo ngược POST đã được server xử lý không?
9. Vì sao OkHttp Call không được execute hai lần, nhưng OkHttpClient nên tái sử dụng?
10. Vì sao cần đóng `Response` sau khi OkHttp callback `onResponse` hoàn tất?
11. `Subscription.cancel()` khác `onError` trong Reactive Streams như thế nào?
12. Khi `Mono.timeout` xảy ra, vì sao upstream có thể thấy CANCEL trong khi downstream thấy TimeoutException?
13. `doFinally(SignalType.CANCEL)` có luôn nghĩa là một failure không?
14. Vì sao `take(1)` có thể tạo cancellation hoàn toàn bình thường?
15. `Disposable.dispose()` có bảo đảm physical TCP connection bị đóng không?
16. Khi WebClient publisher chưa subscribe, HTTP exchange đã nhất thiết bắt đầu chưa?
17. Vì sao hai subscription trên một Mono POST có thể gây hai request?
18. Nếu caller giữ `InputStream` từ JDK `BodyHandlers.ofInputStream()`, ai đóng nó?
19. Nếu một custom consumer nhận Reactor `DataBuffer`, ai chịu trách nhiệm release?
20. Vì sao cancellation không thay thế connect, pool acquire hoặc response timeout?
21. Khi POST thanh toán timeout hoặc cancel sau gửi, vì sao cần idempotency key/đối soát?
22. User đóng trình duyệt có nên làm backend quên luôn giao dịch thanh toán đang thực thi không?
23. Vì sao Spring RestClient/OpenFeign sync không có một unified `Call.cancel()` ở facade?
24. Những phép thử nào xác minh cancel trước khi gửi khác cancel sau khi server nhận request?
25. Metric nào giúp phân biệt cancellation có chủ đích với timeout do upstream chậm?
26. HTTP/2 stream reset khác gì với đóng physical TCP connection khi hủy?
27. Vì sao phải kiểm tra pool leased/pending sau khi cancel streaming response?
28. Khi hủy một nhánh của nhiều HTTP calls, làm sao tránh hủy nhầm operation có owner khác?

## 24. Tài liệu tham khảo theo phiên bản

- Java SE 21 API: [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), đặc biệt tài liệu `send`/`sendAsync` mô tả cancelable futures, `cancel(true)` và giới hạn best-effort khi hủy exchange.
- Java SE 21 API: [CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html), gồm `cancel`, `orTimeout` và `completeOnTimeout`.
- Project Reactor 3.6 Reference: [Handling Errors and Cleaning Up](https://projectreactor.io/docs/core/3.6.12/reference/index.html), gồm `doFinally`, `SignalType.CANCEL` và resource cleanup.
- Reactor Core 3.6 API: [Mono](https://projectreactor.io/docs/core/3.6.11/api/reactor/core/publisher/Mono.html), gồm `timeout`, `doOnCancel` và `doFinally`.
- OkHttp 4.x/5.x: [OkHttp](https://square.github.io/okhttp/) và [source project](https://github.com/square/okhttp), gồm lifecycle một `Call`, `Call.cancel()` và quy tắc đóng `ResponseBody`.
- Spring Framework 6.1 Reference: [WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html), gồm reactive HTTP exchange, filters và response lifecycle.

**Ghi nhớ:** `CompletableFuture.cancel(true)` của JDK HttpClient Java 21, `OkHttp Call.cancel()` và Reactor `Subscription.cancel()`/`Disposable.dispose()` đều thể hiện yêu cầu ngừng công việc ở **phía client**, nhưng có cơ chế propagation và resource cleanup khác nhau. **Không API nào bảo đảm máy chủ chưa nhận request hoặc đã rollback tác dụng phụ.** Hãy tách cancellation khỏi timeout/HTTP status, quản lý handle đúng ownership, đóng response stream, duy trì business deadline, retry/idempotency và kiểm thử riêng các giai đoạn trước gửi, sau gửi và streaming. Chỉ như vậy hệ thống tích hợp HTTP mới dừng công việc không cần thiết mà vẫn giữ tính đúng đắn của nghiệp vụ.
