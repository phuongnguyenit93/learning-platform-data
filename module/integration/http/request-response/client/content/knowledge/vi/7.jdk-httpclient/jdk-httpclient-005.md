# Gửi bất đồng bộ bằng sendAsync và CompletableFuture

## 1. Tại sao HTTP client cần bất đồng bộ?

Một ứng dụng tích hợp dịch vụ thường phải gọi nhiều API bên ngoài. Ví dụ dịch vụ Đặt hàng cần đọc **tồn kho**, **giá bán** và **trạng thái khách hàng** trước khi trả kết quả. Mỗi lời gọi có thể mất hàng trăm mili giây vì DNS, TLS, mạng, gateway và thời gian xử lý của server. Nếu dùng HTTP đồng bộ và gọi tuần tự, tổng thời gian chờ có thể gần bằng tổng độ trễ của từng API.

JDK cung cấp `java.net.http.HttpClient` từ Java 11. Ngoài phương thức `send()` đồng bộ, lớp này có **`sendAsync()`**, trả về `CompletableFuture<HttpResponse<T>>` để ứng dụng mô tả việc xử lý **khi phản hồi sẵn sàng** thay vì chặn thread đang gọi.

Bài học thuộc chương **JDK HttpClient** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**: thiết kế HTTP client tin cậy cho ứng dụng tích hợp, từ URI, header, phương thức và response tới xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử sự cố mạng. Chủ đề của bài là **gửi bất đồng bộ bằng `sendAsync` và phối hợp kết quả qua `CompletableFuture`**, không phải xây một reactive framework mới.

Học xong, bạn có thể:

- Phân biệt lời gọi `send()` và `sendAsync()`, hiểu điều gì xảy ra khi future hoàn tất hoặc thất bại.
- Dùng `thenApply`, `thenCompose`, `thenCombine`, `allOf`, `handle`, `exceptionally` và `whenComplete` đúng mục đích.
- Giữ lại status, headers, body và phân biệt **HTTP 4xx/5xx** với **lỗi kết nối/timeout**.
- Thiết lập timeout và xử lý hủy có kiểm soát; không nhầm hoàn tất future với chắc chắn đã dừng thao tác ở server.
- Giới hạn số request đang thực hiện, tránh callback chặn thread quan trọng, quan sát và kiểm thử các tình huống mạng bất thường.

## 2. Mô hình thực thi: send và sendAsync

| Tiêu chí | `HttpClient.send(...)` | `HttpClient.sendAsync(...)` |
| --- | --- | --- |
| Kiểu trả về | `HttpResponse<T>` | `CompletableFuture<HttpResponse<T>>` |
| Thread gọi | Đợi đến khi thao tác theo body handler hoàn tất hoặc lỗi | Nhận future và có thể tiếp tục thực hiện công việc khác |
| Lấy kết quả | Dùng trực tiếp `response.statusCode()`, `body()` | Đăng ký callback/operator hoặc chờ ở ranh giới phù hợp |
| Lỗi kết nối | Thường ném `IOException`; có thể bị ngắt bởi `InterruptedException` | Future hoàn tất ngoại lệ; code xử lý qua completion stage |
| HTTP status 4xx/5xx | Có thể nhận `HttpResponse` bình thường | Future vẫn có thể hoàn tất **thành công về mặt kỹ thuật** với `HttpResponse` chứa status lỗi |
| Phù hợp | Luồng nghiệp vụ đồng bộ, batch tuần tự, logic đơn giản | Nhiều I/O độc lập, phối hợp bất đồng bộ, không muốn chặn thread gọi |

**“Bất đồng bộ” không có nghĩa “mọi thứ được thực thi trên một thread mới do bạn sở hữu”.** JDK HttpClient quản lý I/O và các tác vụ nội bộ; callback của `CompletableFuture` có thể chạy trên thread hoàn tất future hoặc thread khác tùy operator và executor. Đừng suy luận một callback luôn chạy trên “HTTP worker thread” cố định.

### 2.1. Vòng đời một lời gọi bất đồng bộ

```mermaid
sequenceDiagram
    participant App as Thread nghiệp vụ
    participant Client as JDK HttpClient
    participant API as API Tồn kho
    App->>Client: sendAsync(request, bodyHandler)
    Client-->>App: CompletableFuture ngay
    Note over App: Tiếp tục xử lý hoặc đăng ký callback
    Client->>API: HTTP request
    API-->>Client: Status + headers + body
    Client-->>App: Hoàn tất future với HttpResponse
    Note over App: thenApply / thenCompose / whenComplete
```

Trong trường hợp dùng `BodyHandlers.ofString()`, future thường hoàn tất khi **body đã được thu nhận và chuyển thành chuỗi** hoặc xảy ra lỗi. Với một số handler streaming, chẳng hạn `ofInputStream()`, future có thể hoàn tất khi stream đã sẵn sàng, **trước khi ứng dụng đọc hết body**. Vì vậy, “future đã hoàn tất” phải được hiểu **theo hợp đồng của BodyHandler** đang dùng.

## 3. Các thành phần JDK cần nhớ

| Thành phần | Vai trò |
| --- | --- |
| `HttpClient` | Cấu hình transport, timeout kết nối, proxy, redirect, HTTP version; nên tái sử dụng |
| `HttpRequest` | Mô tả URI, method, headers, body publisher và timeout cho từng request |
| `HttpResponse<T>` | Chứa `statusCode()`, `headers()`, `body()`, `uri()`, `version()` |
| `HttpResponse.BodyHandler<T>` | Quyết định cách nhận/giải mã body, ảnh hưởng kiểu `T` |
| `CompletableFuture<T>` | Đại diện kết quả tương lai; hỗ trợ biến đổi, phối hợp, xử lý lỗi và hủy |
| `CompletionStage<T>` | Giao diện cho việc ghép các bước bất đồng bộ; `CompletableFuture` là một triển khai |

Hai overload thường gặp:

```java
CompletableFuture<HttpResponse<String>> textFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<byte[]>> binaryFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofByteArray());
```

Đây là **hai request riêng nếu cả hai dòng được thực thi**. Đừng gửi lại chỉ để “đọc body ở hai định dạng”; hãy chọn body handler đúng ngay từ đầu. Thư viện còn cung cấp overload cho HTTP/2 server push với `PushPromiseHandler`, nhưng khả năng push phụ thuộc server và môi trường, không cần thiết cho hầu hết lời gọi API JSON.

## 4. Ví dụ Java 11+: gửi GET bất đồng bộ và đọc đủ response

Ví dụ đầy đủ dưới đây dùng API Tồn kho giả định. Mã tập trung vào `sendAsync`, timeout và cách quan sát status/headers/body; URL minh họa **không phải endpoint đang hoạt động**.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class AsyncInventoryDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public static CompletableFuture<HttpResponse<String>> fetchStock() {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("X-Client-Name", "order-service")
                .GET()
                .build();

        return CLIENT.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) {
        CompletableFuture<Void> completion = fetchStock()
                .thenAccept(response -> {
                    int status = response.statusCode();
                    String contentType = response.headers()
                            .firstValue("Content-Type")
                            .orElse("(missing)");

                    System.out.println("HTTP status: " + status);
                    System.out.println("Content-Type: " + contentType);
                    System.out.println("HTTP version: " + response.version());

                    if (status == 200) {
                        // Chưa tự động kiểm tra JSON/schema.
                        System.out.println(
                                "Body characters: " + response.body().length());
                    } else {
                        System.out.println("Cần phân loại HTTP status " + status);
                    }
                });

        // Chỉ chờ ở ranh giới chương trình CLI để main không kết thúc sớm.
        try {
            completion.join();
        } catch (CompletionException error) {
            System.err.println("HTTP call thất bại: "
                    + error.getCause());
        }
    }
}
```

Điểm cần phân biệt:

1. `fetchStock()` **trả về ngay một future**, không chờ response như `send()`.
2. `thenAccept(...)` được thực hiện khi lời gọi nhận kết quả thành công ở mức future; việc kiểm tra `statusCode()` là trách nhiệm của ứng dụng.
3. `join()` trong `main` **có chặn thread**. Đây là lựa chọn có chủ đích tại ranh giới CLI, không nên đem `join()` đặt giữa một pipeline bất đồng bộ hoặc trên WebFlux event loop.
4. Ví dụ không in token hoặc body đầy đủ. Trong hệ thống thật, response cần được giải mã thành DTO, kiểm tra schema và xử lý status theo hợp đồng API.
5. `HttpClient` được tạo một lần; tái sử dụng giúp tận dụng kết nối và không phải cấu hình transport mới cho từng request.

## 5. CompletableFuture: chọn operator theo câu hỏi nghiệp vụ

`CompletableFuture` có nhiều phương thức, nhưng lựa chọn sẽ rõ hơn nếu đặt câu hỏi: *Tôi muốn biến đổi kết quả, gửi lời gọi tiếp theo, kết hợp các lời gọi hay xử lý lỗi?*

| Operator | Ý nghĩa | Mục đích điển hình |
| --- | --- | --- |
| `thenApply(value -> result)` | Biến đổi kết quả đồng bộ | Từ `HttpResponse<String>` sang DTO/metadata đã kiểm tra |
| `thenAccept(value -> ...)` | Dùng kết quả mà không trả giá trị mới | Ghi metric/đẩy kết quả ra một sink có kiểm soát |
| `thenRun(() -> ...)` | Chạy việc không dùng kết quả trước | Thông báo một bước đã hoàn tất |
| `thenCompose(value -> future)` | Ghép một **future phụ thuộc** và làm phẳng | Nhận order ID rồi mới gọi chi tiết đơn hàng |
| `thenCombine(other, (a,b) -> c)` | Kết hợp **hai future độc lập** | Ghép tồn kho và giá |
| `allOf(futures...)` | Chờ tất cả future hoàn tất | Tổng hợp một nhóm request |
| `whenComplete((value,error) -> ...)` | Quan sát kết quả hoặc lỗi, thường giữ nguyên kết cục | Metric và logging không thay đổi dữ liệu |
| `exceptionally(error -> fallback)` | Phục hồi khi có lỗi bằng một giá trị | Dùng cache dự phòng cho GET khi chính sách cho phép |
| `handle((value,error) -> result)` | Chuyển cả thành công và thất bại thành kết quả mới | Định dạng `Result` có kiểu |
| `thenApplyAsync(..., executor)` | Chạy biến đổi trên executor được chỉ định | Parse/xử lý CPU nặng tách khỏi completion thread |

**Hai nhóm lỗi thường nhầm:**

- `thenApply(...)` chỉ chạy nếu stage trước **hoàn tất bình thường**. Một response `503` vẫn có thể đi vào `thenApply`, vì `sendAsync` không tự xem HTTP 503 là exceptional completion.
- `exceptionally(...)` chỉ chạy nếu future **đã hoàn tất ngoại lệ**. Nó sẽ **không chạy chỉ vì status 404/503** nếu bạn chưa chủ động chuyển status đó thành lỗi.

## 6. Phân loại HTTP status trước khi chuyển thành dữ liệu

Một adapter tích hợp không nên đưa `response.body()` lên service như thể mọi `2xx` đều là dữ liệu hợp lệ và mọi `4xx` đều là IOException. Có thể tách bước **thu nhận response** khỏi bước **ánh xạ kết quả**.

Ví dụ từ `CompletableFuture<HttpResponse<String>>` thành `CompletableFuture<String>`:

```java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

public static CompletableFuture<String> expectStockBody(
        CompletableFuture<HttpResponse<String>> responseFuture) {
    return responseFuture.thenCompose(response -> {
        int status = response.statusCode();
        if (status == 200) {
            return CompletableFuture.completedFuture(response.body());
        }
        if (status == 404) {
            return CompletableFuture.failedFuture(
                    new IllegalStateException("Không tìm thấy SKU"));
        }
        return CompletableFuture.failedFuture(
                new IllegalStateException("Inventory API: HTTP " + status));
    });
}
```

Đoạn code diễn giải **contract giả định**: `200` là thành công và `404` là không tìm thấy. Trong production, nên tạo kiểu lỗi chứa **status, tên API, mã lỗi nghiệp vụ, `Retry-After` nếu có và request ID đã được kiểm soát**, thay vì chỉ một chuỗi. Không tự ghi toàn bộ body lỗi hoặc header xác thực vào exception/log.

Vì `CompletableFuture.failedFuture(...)` là một API từ Java 9, nó dùng được với Java 11+. Khi một stage đã nhận response `503` và trả failed future, các operator xử lý lỗi ở phía sau mới nhận được tín hiệu exceptional completion. Đây là **quyết định do adapter đưa ra**, không phải hành vi mặc định của `sendAsync`.

### 6.1. “Thành công HTTP” không đồng nghĩa hợp lệ về nghiệp vụ

Giả sử server trả `200` và JSON `{"available":-2}`. Future và JSON parser có thể thành công, nhưng quy tắc miền quy định số lượng không âm. Adapter phải xác thực schema và dữ liệu trước khi công bố kết quả. Các lỗi đáng phân biệt gồm:

| Loại | Ví dụ | Có HTTP status không? |
| --- | --- | --- |
| HTTP error | `404`, `429`, `503` | Có |
| Transport error | DNS lỗi, TLS handshake lỗi, connect timeout | Có thể không có response nào |
| Body/decoder error | JSON bị cắt, sai media type/schema | Có thể đã nhận status `200` |
| Business error | Số tồn kho âm trái contract | Thường có response, nhưng dữ liệu không dùng được |

## 7. Phối hợp hai lời gọi độc lập bằng thenCombine

Giả sử Đặt hàng cần gọi **Tồn kho** và **Giá**; hai API không phụ thuộc dữ liệu của nhau. Gửi đồng thời cho phép thời gian chờ tiềm năng gần với lời gọi chậm hơn, cộng overhead, thay vì luôn là tổng hai độ trễ.

```mermaid
flowchart TD
    A["Bắt đầu xử lý đơn hàng"] --> B["sendAsync: GET tồn kho"]
    A --> C["sendAsync: GET giá"]
    B --> D["thenCombine: ghép hai response"]
    C --> D
    D --> E["Kiểm tra status, body và nghiệp vụ"]
```

Ví dụ Java:

```java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> stockFuture =
        client.sendAsync(stockRequest, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> priceFuture =
        client.sendAsync(priceRequest, HttpResponse.BodyHandlers.ofString());

CompletableFuture<String> combined =
        stockFuture.thenCombine(priceFuture, (stock, price) -> {
            if (stock.statusCode() != 200 || price.statusCode() != 200) {
                throw new IllegalStateException(
                        "Không thể tổng hợp giá và tồn kho");
            }
            // Minh họa ghép hai body, chưa parse DTO.
            return "stock=" + stock.body() + "; price=" + price.body();
        });
```

Các biến `client`, `stockRequest` và `priceRequest` được giả định tạo trước. **Cả hai `sendAsync` được khởi động trước** khi `thenCombine` đợi kết quả; vì thế chúng có thể tiến hành đồng thời. Nếu cần đảm bảo một giá trị chỉ được lấy sau khi lời gọi khác trả về, sử dụng `thenCompose` (mục tiếp theo).

**Lưu ý lỗi:** nếu một future thất bại, `combined` có thể hoàn tất ngoại lệ. Điều đó **không tự chứng minh request còn lại đã bị hủy**. Không mặc định rằng kết hợp các future sẽ dừng I/O hoặc giải phóng mọi tác vụ còn chạy.

## 8. Gọi phụ thuộc bằng thenCompose, tránh future lồng nhau

Ví dụ API thứ nhất trả mã giao dịch, API thứ hai cần mã đó để tra trạng thái:

```java
CompletableFuture<String> transactionIdFuture = fetchTransactionId();

CompletableFuture<String> statusFuture =
        transactionIdFuture.thenCompose(transactionId ->
                fetchTransactionStatus(transactionId));
```

`fetchTransactionId()` và `fetchTransactionStatus(String)` là các phương thức ví dụ trả `CompletableFuture<String>`. `thenCompose` đợi kết quả thứ nhất, sau đó **bắt đầu** lời gọi thứ hai với ID nhận được, và trả một future đơn.

So sánh:

```java
// Future lồng nhau: thường không phải kết quả mong muốn.
CompletableFuture<CompletableFuture<String>> nested =
        transactionIdFuture.thenApply(id -> fetchTransactionStatus(id));

// Future đã làm phẳng: caller chỉ cần một stage.
CompletableFuture<String> flat =
        transactionIdFuture.thenCompose(id -> fetchTransactionStatus(id));
```

**Cảnh báo về dữ liệu URI:** nếu ID từ API đầu tiên được đưa vào path của lời gọi thứ hai, phải dùng URI builder/mã hóa path segment và validate theo contract. Không ghép trực tiếp đầu vào không tin cậy thành URI, đặc biệt khi có `/`, `?`, `#` hoặc Unicode.

## 9. Tổng hợp nhiều lời gọi bằng allOf

`CompletableFuture.allOf(...)` giúp đợi một tập future. Nó trả về `CompletableFuture<Void>`, **không tự gom danh sách `HttpResponse`**. Sau khi `allOf` hoàn tất bình thường, có thể đọc giá trị từ từng future.

```java
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Collectors;

List<CompletableFuture<HttpResponse<String>>> futures =
        requests.stream()
                .map(request -> client.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString()))
                .collect(Collectors.toList());

CompletableFuture<Void> all = CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0]));

CompletableFuture<List<HttpResponse<String>>> responses =
        all.thenApply(ignored ->
                futures.stream()
                        .map(CompletableFuture::join)
                        .collect(Collectors.toList()));
```

Giả định `requests` là `List<HttpRequest>` hợp lệ và `client` đã được cấu hình. Sau khi `all` hoàn tất bình thường, từng `join()` bên trong bước tổng hợp **không cần chờ thêm** vì các future đều đã hoàn tất. Nếu một future thất bại, `all` hoàn tất ngoại lệ và bước tổng hợp bình thường không chạy.

**Quan trọng:** `allOf` không giới hạn độ đồng thời. Nếu `requests` có hàng chục nghìn phần tử, đoạn code trên có thể tạo hàng chục nghìn request đang chờ, gây quá tải client, proxy và API đích. Phải thiết kế **giới hạn in-flight**, kích thước lô hoặc hàng đợi có kiểm soát trước khi phát yêu cầu.

## 10. Giới hạn số request đồng thời và tránh fan-out vô hạn

Bất đồng bộ không có nghĩa “không tốn tài nguyên”. Mỗi request có thể chiếm socket/stream, bộ đệm, DNS/TLS, connection-pool slot và quota của API đối tác. Một vòng lặp gọi `sendAsync` liên tiếp không giới hạn có thể dẫn tới:

- `429 Too Many Requests` từ server hoặc gateway;
- hàng đợi pending request tăng, sử dụng bộ nhớ cao;
- timeout theo chuỗi và retry khuếch đại tải;
- thiếu công bằng giữa các loại công việc;
- giữ nhiều body chờ giải mã trong RAM.

Một cách minh họa **giới hạn in-flight theo kiểu từ chối ngay khi quá tải**:

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class BoundedSender {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(20);

    public BoundedSender(HttpClient client) {
        this.client = client;
    }

    public CompletableFuture<HttpResponse<String>> send(HttpRequest request) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException(
                            "Quá 20 request đang xử lý"));
        }

        try {
            return client.sendAsync(
                    request, HttpResponse.BodyHandlers.ofString())
                    .whenComplete((response, error) -> permits.release());
        } catch (RuntimeException error) {
            permits.release(); // Tránh rò rỉ permit nếu khởi tạo lỗi.
            return CompletableFuture.failedFuture(error);
        }
    }
}
```

Điểm cần hiểu:

- `tryAcquire()` **không chờ**; nếu đủ 20 request đang xử lý, lời gọi mới bị từ chối ngay. Đây là **bulkhead nhỏ**, không phải hàng đợi công bằng hay rate limiter hoàn chỉnh.
- Với `BodyHandlers.ofString()`, permit được nhả khi future hoàn tất (cả thành công lẫn lỗi) và body đã được handler thu nhận theo contract.
- Nếu đổi sang `BodyHandlers.ofInputStream()`, future có thể hoàn tất **trước khi body được đọc hết**. Khi đó nhả permit tại `whenComplete` có thể **quá sớm**; phải quản lý permit đến khi stream được đóng/tiêu thụ.
- Giới hạn 20 chỉ là con số minh họa, cần xác định theo latency, quota, giới hạn upstream và kết quả đo tải.
- Nếu muốn có queue, phải thêm **queue có giới hạn**, deadline và chiến lược backpressure/rejection; không chuyển từ “20 in-flight” sang “vô hạn pending”.

Một hệ thống có nhiều tầng retry ở HTTP client, gateway và service mesh cần phối hợp **giới hạn tổng số attempt**, không đo chỉ số request logic ban đầu rồi bỏ qua lượng retry thực tới backend.

## 11. Timeout: phân biệt HTTP timeout với future timeout

Đối với client đáng tin cậy, timeout không phải một giá trị duy nhất.

| Cơ chế | Phạm vi | Điều cần chú ý |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(Duration)` | Giới hạn thời gian thiết lập **kết nối mới** | Kết nối được tái sử dụng có thể không cần connect mới; `HttpConnectTimeoutException` là một loại timeout liên quan kết nối |
| `HttpRequest.Builder.timeout(Duration)` | Giới hạn thời gian chờ response của request theo JDK API | Khi hết hạn, request có thể thất bại với `HttpTimeoutException`; không suy ra backend chưa xử lý |
| `CompletableFuture.orTimeout(...)` | Đặt thời hạn cho việc **future hoàn tất** | Khi hết hạn future hoàn tất ngoại lệ `TimeoutException`; không mặc định đã hủy chắc chắn I/O nền |
| Deadline nghiệp vụ | Giới hạn toàn bộ xử lý, có thể gồm nhiều API/attempt | Phải tính thời gian kết nối, xử lý, retry, queue và decode; cần điều phối qua các tầng |

Ví dụ:

```java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.orTimeout(4, TimeUnit.SECONDS);
```

`orTimeout` biến đổi **chính future** (trả lại cùng đối tượng), không tạo một bản sao độc lập. Trong ví dụ này, timeout 3 giây của HTTP request thường là tín hiệu trước giới hạn 4 giây của future; tuy nhiên thời điểm thực tế phụ thuộc giai đoạn kết nối, body handler và scheduler.

**Không dùng `orTimeout` như lời bảo đảm sẽ đóng socket, hủy xử lý server hoặc hoàn tác một POST.** Khi deadline nghiệp vụ hết, ứng dụng có thể cần hủy/cắt luồng xử lý và giới hạn downstream attempt theo policy cụ thể. Phải đo/test hành vi hủy với JDK và HTTP version đang triển khai.

### 11.1. completeOnTimeout không tự biến kết quả thành đúng

`completeOnTimeout(fallback, delay, unit)` có thể trả về một giá trị khi hết hạn. Đây là quyết định đáng cân nhắc cho **GET dữ liệu cho phép cache/fallback**, nhưng không nên biến một request `POST /payments` bị timeout thành “thanh toán thành công” bằng một giá trị mặc định. Luôn phân biệt kết quả thật, kết quả cache, trạng thái chưa xác định và lỗi.

## 12. Xử lý exception trong chuỗi CompletableFuture

`sendAsync` có thể thất bại do DNS, TLS, connect timeout, reset kết nối, request body publisher hoặc response body handler. Future hoàn tất ngoại lệ; khi gọi `join()` thường gặp `CompletionException` bọc nguyên nhân, còn `get()` có thể ném `ExecutionException`.

Ví dụ quan sát lỗi mà **không nuốt lỗi**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable unwrap(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> observed =
        future.whenComplete((response, error) -> {
            if (error != null) {
                Throwable cause = unwrap(error);
                System.err.println(
                        "HTTP transport/processing failure: "
                                + cause.getClass().getSimpleName());
            } else {
                System.out.println(
                        "Received HTTP status: " + response.statusCode());
            }
        });
```

Giả định các biến `client` và `request` đã được tạo. `whenComplete` phù hợp ghi metric và log **đã được che dữ liệu nhạy cảm**; nếu callback không ném lỗi mới, chuỗi phía sau vẫn giữ kết quả hoặc lỗi trước đó.

Ví dụ phục hồi có chủ đích:

```java
CompletableFuture<String> cachedOrLive =
        fetchPublicCatalog()
                .exceptionally(error -> loadLastKnownCatalog());
```

`fetchPublicCatalog()` trả `CompletableFuture<String>`, `loadLastKnownCatalog()` trả chuỗi cache. Cách làm này **chỉ hợp lý nếu nghiệp vụ cho phép dùng dữ liệu cũ** và chỉ sau khi phân loại lỗi thích hợp. Không dùng `exceptionally(error -> "")` một cách vô điều kiện, vì nó che mất những lỗi xác thực, lỗi hợp đồng và sai trạng thái nghiệp vụ.

### 12.1. thenApply, handle và exceptionally ảnh hưởng lỗi như thế nào?

| Cách viết | Khi bình thường | Khi upstream thất bại |
| --- | --- | --- |
| `thenApply(fn)` | Gọi `fn` và trả kết quả đã đổi | Bỏ qua `fn`, giữ lỗi |
| `whenComplete(observer)` | Quan sát, giữ giá trị | Quan sát, thường giữ lỗi ban đầu |
| `exceptionally(recover)` | Giữ giá trị | Gọi `recover` để tạo giá trị thay thế |
| `handle((value,error) -> result)` | Cho phép biến đổi giá trị | Cho phép biến đổi lỗi thành kết quả |
| `thenCompose(fnReturningFuture)` | Ghép stage tiếp theo | Không gọi bước tiếp, lỗi lan truyền |

Đặt điểm xử lý lỗi **theo ranh giới nghiệp vụ**: error handler ở tầng HTTP adapter phân loại lỗi; service quyết định liệu fallback cache có được phép; controller hoặc batch entrypoint quyết định trả mã lỗi/ghi sự kiện.

## 13. Hủy CompletableFuture: hủy chờ không đảm bảo hủy tác dụng phụ

Khi người dùng hủy giao dịch hoặc deadline tổng thể hết, ứng dụng có thể gọi:

```java
CompletableFuture<HttpResponse<String>> inFlight =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// Một thao tác ở nơi quản lý lifecycle quyết định hủy.
boolean cancelled = inFlight.cancel(true);
```

Trong triển khai JDK HttpClient, hủy future do `sendAsync` trả về có thể **cố gắng hủy HTTP exchange**, nhưng đây là cơ chế **best effort**: hủy có thể gây đóng kết nối hoặc reset stream và không bảo đảm server ngừng xử lý. Giá trị `cancelled` chỉ cho biết future có chuyển trạng thái hủy theo API hay không, **không xác nhận server đã hoàn tác request**.

Ngoài ra:

- Hủy một **future phụ thuộc** không nhất thiết tự lan truyền đến mọi future/request gốc. Nếu orchestration gồm nhiều request, phải quản lý lifecycle của từng request theo policy.
- Với `POST` có side effect, response mất hoặc thao tác hủy muộn có thể để lại **trạng thái không rõ**. Cần idempotency key hoặc API tra cứu kết quả.
- Khi caller không còn cần dữ liệu, tiếp tục đọc body lớn không kiểm soát sẽ lãng phí tài nguyên. Với body streaming, phải có cơ chế đóng stream/cancel subscription phù hợp.
- Không dùng `cancel(true)` như một “rollback HTTP”; HTTP không mặc định cung cấp giao dịch rollback theo cách đó.

## 14. Callback được thực thi ở đâu?

Những operator không có hậu tố `Async` như `thenApply(...)` có thể chạy trên thread hoàn tất future hoặc thread đang đăng ký callback nếu future đã hoàn tất. Do đó, việc **parse dữ liệu rất lớn, gọi JDBC blocking hoặc thực hiện I/O nặng** ngay trong callback có thể ảnh hưởng thread quan trọng của pipeline.

Nếu cần tách một bước xử lý khỏi execution context của completion stage, sử dụng executor do ứng dụng quản lý:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService parsingPool = Executors.newFixedThreadPool(4);

try {
    CompletableFuture<ParsedStock> parsed =
            client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                    .thenApplyAsync(response -> {
                        if (response.statusCode() != 200) {
                            throw new IllegalStateException(
                                    "HTTP " + response.statusCode());
                        }
                        return parseStock(response.body());
                    }, parsingPool);

    ParsedStock stock = parsed.join(); // Chỉ tại ranh giới CLI/test.
    useStock(stock);
} finally {
    parsingPool.shutdown();
}
```

`ParsedStock`, `parseStock(...)` và `useStock(...)` là API minh họa của ứng dụng, không phải lớp JDK sẵn có. Với dịch vụ sống lâu, **không tạo/shutdown executor theo từng request**: hãy quản lý executor theo lifecycle của ứng dụng. Nếu `parseStock` dùng thư viện JSON, thực hiện kiểm tra schema và giới hạn body trước khi chuyển sang nghiệp vụ.

`HttpClient.Builder.executor(...)` cũng cho phép cấu hình executor phục vụ hoạt động bất đồng bộ của client. Điều đó **không bảo đảm mọi callback ứng dụng luôn chạy trên đúng executor**. Khi cần kiểm soát bước xử lý cụ thể, chỉ định executor trên `thenApplyAsync`/`thenComposeAsync` một cách tường minh.

## 15. Bất đồng bộ không thay thế chính sách retry và idempotency

Giả sử gửi yêu cầu tạo thanh toán:

```java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://payments.example.com/v1/payments"))
        .timeout(Duration.ofSeconds(5))
        .header("Content-Type", "application/json")
        .header("Idempotency-Key", paymentOperationKey)
        .POST(HttpRequest.BodyPublishers.ofString(
                jsonPayload, StandardCharsets.UTF_8))
        .build();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
```

`paymentOperationKey` và `jsonPayload` do nghiệp vụ chuẩn bị. **Header `Idempotency-Key` chỉ có tác dụng chống tạo trùng khi API đích thực sự hỗ trợ và định nghĩa ngữ nghĩa của nó.** Đừng tự giả định server tự hiểu khóa này.

Giả sử body đã gửi thành công nhưng response bị mất, future có thể kết thúc ngoại lệ. Client **không biết chắc** server đã tạo giao dịch hay chưa. Nếu retry, cần:

1. Kiểm tra **HTTP method và hợp đồng idempotency**; `GET` thường an toàn hơn để thử lại, còn `POST` có side effect không nên retry mặc định.
2. Giữ **cùng idempotency key** khi retry *cùng một thao tác* nếu contract quy định; thao tác mới phải có key riêng.
3. Kiểm soát số lần gửi, tổng deadline, backoff có jitter và `Retry-After` khi API trả `429`/`503` phù hợp.
4. Kết hợp giới hạn concurrency/rate limit; tránh client, gateway và service mesh đều retry nhiều lần gây khuếch đại.
5. Nếu vẫn không biết kết quả, **tra cứu trạng thái** hoặc đưa giao dịch vào quy trình đối soát thay vì tự tuyên bố thất bại hay thành công.

`CompletableFuture.exceptionally(...)` hoặc `handle(...)` **không phải một chính sách retry**. Để retry thực sự, phải **tạo attempt HTTP mới có điều kiện** và quản lý trạng thái các attempt.

## 16. Đọc body bất đồng bộ và quản lý tài nguyên

`BodyHandlers.ofString()` phù hợp cho response văn bản/JSON nhỏ. `BodyHandlers.ofByteArray()` giữ nội dung nhị phân trong bộ nhớ. Cả hai có thể gây áp lực bộ nhớ nếu server trả payload lớn hoặc không bị giới hạn.

Những lựa chọn khác cần hiểu:

- `ofFile(path)` phục vụ ghi nội dung vào file; cần quản lý status HTTP, vị trí file và cleanup khi tải lỗi. Không tự giả định status `404` sẽ ngăn file được tạo nếu body handler đã được chọn để ghi.
- `ofInputStream()` cung cấp một stream để ứng dụng đọc; **phải đóng stream** khi dùng xong và không coi future hoàn tất là toàn bộ body đã đọc.
- `ofLines()`, `ofPublisher()` hoặc các handler khác phục vụ mô hình xử lý dữ liệu theo luồng; cần đọc hợp đồng từng handler và kiểm soát lifecycle.
- Khi status là `429` hoặc `503`, error body cũng có thể lớn; phải hạn chế việc ghi nguyên body vào log và tránh giữ vô hạn trong RAM.

Ví dụ đọc stream với `ofInputStream()`:

```java
import java.io.InputStream;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Long> processed =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream())
                .thenApply(response -> {
                    try (InputStream body = response.body()) {
                        if (response.statusCode() != 200) {
                            throw new IllegalStateException(
                                    "HTTP " + response.statusCode());
                        }
                        return countBytesWithLimit(body, 10_000_000L);
                    } catch (java.io.IOException error) {
                        throw new java.io.UncheckedIOException(error);
                    }
                });
```

`countBytesWithLimit(...)` là hàm minh họa phải **đọc theo từng khối và dừng nếu vượt giới hạn**; không phải API JDK. Đoạn code dùng `thenApply` có thể **chặn thread chạy callback** trong lúc đọc stream. Trong hệ thống cần nhiều I/O song song, chuyển bước đọc blocking sang executor có giới hạn bằng `thenApplyAsync(..., executor)` hoặc chọn một cách tiêu thụ non-blocking thích hợp. Luôn đóng stream kể cả khi status không mong muốn.

## 17. Quan sát, tracing và quản lý lifecycle

Đối với một request bất đồng bộ, thông tin cần quan sát gồm:

| Dữ liệu | Vì sao quan trọng |
| --- | --- |
| Tên API đích, route chuẩn hóa và method | Phân biệt upstream bị lỗi, không làm lộ toàn bộ URI nhạy cảm |
| HTTP status khi có response | Phân biệt `404`, `429`, `503`, v.v. |
| Loại ngoại lệ khi không có response | Phân biệt DNS/TLS/connect timeout/đọc body lỗi |
| Thời gian từ gửi đến future hoàn tất | Đo latency của hoạt động phù hợp với body handler |
| Số request đang in-flight và số bị từ chối | Phát hiện fan-out quá mức, thiếu tài nguyên |
| Retry count và deadline còn lại | Tránh khuếch đại attempt và vượt ngân sách nghiệp vụ |
| Correlation/trace ID | Ghép log giữa client, gateway và service |

Một mô hình đo thời gian đơn giản:

```java
long startedNanos = System.nanoTime();

CompletableFuture<HttpResponse<String>> measured =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                .whenComplete((response, error) -> {
                    long elapsedMs = java.util.concurrent.TimeUnit.NANOSECONDS
                            .toMillis(System.nanoTime() - startedNanos);
                    if (error != null) {
                        recordTransportFailure(elapsedMs, unwrap(error));
                    } else {
                        recordHttpStatus(elapsedMs, response.statusCode());
                    }
                });
```

`recordTransportFailure(...)` và `recordHttpStatus(...)` là phương thức do ứng dụng định nghĩa. **Ghi status không có nghĩa nghiệp vụ đã thành công**: nếu xử lý JSON/schema ở stage sau thất bại, phải có metric cho lỗi decode/hợp đồng riêng.

Nếu dùng `traceparent` theo W3C Trace Context hoặc request ID theo hợp đồng, gắn chúng vào **mỗi HttpRequest** một cách có kiểm soát. Không đưa Bearer token, API key, cookie hay body nhạy cảm vào log. Metric nên dùng tên route/method/status có cardinality thấp; không dùng ID ngẫu nhiên hoặc đầy đủ URI làm nhãn.

## 18. Kiểm thử sendAsync với lỗi mạng có kiểm soát

Đừng chỉ kiểm thử bằng cách gửi request đến một API Internet thật; trạng thái mạng bên ngoài khó tái hiện ổn định. Sử dụng **HTTP test server** (in-process hoặc mock server) để chủ động trả response, trì hoãn, cắt kết nối và đếm request đã nhận.

### 18.1. Một test server nhỏ bằng JDK

Java có mô-đun `jdk.httpserver` với `com.sun.net.httpserver.HttpServer`, hữu ích cho bài kiểm thử cơ bản. Ví dụ server chỉ có endpoint trả JSON:

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);

server.createContext("/stock", exchange -> {
    byte[] body = "{\"sku\":\"SKU-42\",\"available\":3}"
            .getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().add(
            "Content-Type", "application/json");
    exchange.sendResponseHeaders(200, body.length);
    try (java.io.OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
});

server.start();
int port = server.getAddress().getPort();
// Dùng http://127.0.0.1:<port>/stock cho request kiểm thử.
// Sau kiểm thử: server.stop(0).
```

Đây là **đoạn code thành phần** đặt trong test setup, không phải lớp có `main()` hoàn chỉnh. Khi cần, thêm module `jdk.httpserver` vào môi trường build/runtime theo cấu hình JDK đang dùng. Test server localhost là công cụ kiểm tra logic HTTP; các tình huống TLS, proxy, HTTP/2 hay network reset sâu cần công cụ test thích hợp khác.

### 18.2. Ma trận kiểm thử

| Kịch bản | Hành vi server/transport | Kỳ vọng |
| --- | --- | --- |
| `200` JSON hợp lệ | Phản hồi nhanh với body nhỏ | Future hoàn tất bình thường; status và body đúng |
| `204 No Content` | Không có body | Không parse JSON rỗng; trả kết quả đúng contract |
| `404` | Phản hồi HTTP lỗi với body hợp lệ | `sendAsync` vẫn có thể hoàn tất với `HttpResponse`; adapter tự phân loại |
| `429` + `Retry-After` | Giới hạn tần suất | Ghi nhận status/hint; không retry vô hạn |
| `503` | Server tạm thời lỗi | Chính sách retry có giới hạn, nếu an toàn |
| JSON sai schema | `200` với body không hợp lệ | Future nhận HTTP thành công nhưng bước validate báo lỗi dữ liệu |
| Kết nối bị từ chối | Không có server lắng nghe cổng | Future hoàn tất ngoại lệ; không bịa HTTP status |
| Server trì hoãn | Ngủ lâu hơn request timeout | Future thất bại theo timeout thích hợp |
| Đứt kết nối giữa body | Server gửi một phần rồi ngắt | Không coi body là hoàn chỉnh; release tài nguyên |
| Hai GET độc lập | Trả response với độ trễ khác nhau | `thenCombine` chỉ tổng hợp khi cả hai đủ dữ liệu |
| Future phụ thuộc | API A cung cấp ID cho API B | `thenCompose` chỉ gọi B sau A thành công |
| Nhiều request | Gửi vượt ngưỡng cho phép | Bộ giới hạn in-flight từ chối/xếp hàng đúng chính sách |
| Cancellation | Hủy future khi request đang chạy | Client kết thúc lifecycle hợp lý, không giả định server đã rollback |
| POST đã ghi nhưng mất response | Server ghi rồi cắt kết nối | Không phát sinh giao dịch trùng; cần idempotency/đối soát |
| Callback chạy nặng | Parse body lớn hoặc cố ý chặn | Bảo vệ executor/độ đồng thời, không nghẽn toàn pipeline |

Với test concurrency, dùng `CountDownLatch`/đồng bộ hóa có kiểm soát để xác nhận hai request thật sự được phát sinh trước khi một request trả response, thay vì dựa vào `Thread.sleep` và thời gian may rủi. Kiểm tra cả **số request backend nhận** lẫn số future hoàn tất, vì retry/hủy có thể khiến hai con số khác nhau.

## 19. Checklist đưa vào production

Trước khi dùng `sendAsync` trong một ứng dụng tích hợp, hãy xác nhận:

1. **Client dùng lại:** có một `HttpClient` phù hợp cho cùng policy transport, proxy, TLS, connection và auth context hay không?
2. **Request đúng contract:** URI, method, headers, xác thực và body publisher có phù hợp; có timeout request riêng?
3. **Status/headers/body:** có phân loại 2xx/3xx/4xx/5xx, đọc `Retry-After` khi cần, và giới hạn kích thước/giải mã body?
4. **Pipeline đúng loại quan hệ:** độc lập dùng `thenCombine`/`allOf`; phụ thuộc dùng `thenCompose`; không tạo future lồng nhau không cần thiết?
5. **Không block nhầm chỗ:** `join()`/`get()` chỉ xuất hiện ở ranh giới cần chờ; callback nặng có executor phù hợp?
6. **Giới hạn tải:** có in-flight limit, queue có giới hạn, rate limit/quota và kiểm soát retry tổng thể?
7. **Lỗi có cấu trúc:** phân biệt HTTP error, transport error, timeout, decode error và business error?
8. **Cancellation và streaming:** hiểu thời điểm body handler hoàn tất; stream được đóng, request đang chạy được quản lý?
9. **Idempotency:** thao tác ghi có chống gửi trùng hoặc cơ chế xác minh trạng thái không?
10. **Quan sát/kiểm thử:** đo latency, status, lỗi, số attempt và số request in-flight; kiểm thử timeout, reset, 429/503 và body bị cắt?

## 20. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`sendAsync()` luôn chạy request trên một thread mới.” | API trả future; transport và executor do JDK quản lý theo implementation. |
| “Không gọi `join()` thì request không được gửi.” | `sendAsync` đã khởi động thao tác bất đồng bộ; `join` chỉ là cách chờ kết quả. |
| “`join()` là bất đồng bộ vì nằm trên CompletableFuture.” | `join()` **chặn thread đang gọi** cho đến khi future hoàn tất. |
| “HTTP 500 tự làm future thất bại.” | `sendAsync` có thể hoàn tất bình thường với response status 500; adapter phải phân loại. |
| “`thenApply` và `thenCompose` giống nhau.” | `thenCompose` làm phẳng future trả về từ bước phụ thuộc. |
| “`allOf` tự giới hạn concurrency và trả danh sách response.” | `allOf` không giới hạn số request và trả `CompletableFuture<Void>`. |
| “Hủy future chắc chắn hủy giao dịch ở server.” | Hủy là best effort ở client, không bảo đảm rollback side effect. |
| “`orTimeout` đảm bảo đóng kết nối ngay.” | Nó đặt thời hạn hoàn tất future; việc dừng HTTP exchange là vấn đề riêng. |
| “`ofInputStream()` future hoàn tất nghĩa là tải file xong.” | Stream có thể vẫn cần đọc và đóng sau khi future hoàn tất. |
| “Retry GET/POST bao nhiêu lần cũng được vì dùng async.” | Retry phải xét hợp đồng, idempotency, quota, backoff và deadline. |
| “Một triệu future không chiếm tài nguyên vì không block.” | Socket, buffer, queue, CPU, connection slots và quota vẫn có giới hạn. |
| “Đọc body thành JSON là hoàn tất xử lý lỗi.” | Còn status, headers, schema, nghiệp vụ và lỗi truyền tải. |

## 21. Tổng kết

`HttpClient.sendAsync(...)` là cách JDK gửi HTTP request mà **không bắt thread gọi phải đợi response ngay tại điểm gọi**. `CompletableFuture<HttpResponse<T>>` giúp biến đổi kết quả bằng `thenApply`, ghép bước phụ thuộc bằng `thenCompose`, kết hợp các lời gọi độc lập bằng `thenCombine` và tổng hợp nhóm bằng `allOf`. Các operator xử lý lỗi như `whenComplete`, `handle`, `exceptionally` phục vụ mục đích khác nhau, cần chọn có chủ đích.

Trong tích hợp thực tế, **bất đồng bộ chỉ là mô hình thực thi**. HTTP client vẫn phải đọc status/headers/body, phân biệt lỗi HTTP với lỗi mạng, giới hạn concurrency, cấu hình timeout, quản lý cancellation/streaming và bảo vệ thao tác ghi khỏi retry trùng lặp. Khi các quyết định này được đặt tại đúng ranh giới adapter và có kiểm thử mạng bất thường, `sendAsync` sẽ vừa giúp phối hợp I/O hiệu quả vừa giữ được tính đúng đắn của ứng dụng.
