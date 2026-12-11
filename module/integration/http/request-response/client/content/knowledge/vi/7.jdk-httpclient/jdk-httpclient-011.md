# Đóng stream, hủy lời gọi và quản lý vòng đời HttpClient trong Java 21

## 1. Vì sao vòng đời tài nguyên là một phần của tính tin cậy?

Trong chương **JDK HttpClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, biết cách tạo request và đọc response mới chỉ là một nửa công việc. HTTP client còn quản lý kết nối TCP/TLS, HTTP/2 streams, bộ đệm, tác vụ bất đồng bộ và đối tượng đọc response body. Nếu ứng dụng bỏ quên việc tiêu thụ hoặc đóng stream, hủy lời gọi không đúng cách, hay tạo/đóng `HttpClient` liên tục, tài nguyên có thể bị giữ lâu hơn dự kiến, timeout khó chẩn đoán và việc dừng ứng dụng trở nên chậm hoặc bị treo.

Bài này tập trung vào **Java 21**: cách đóng `InputStream` và `Stream<String>` từ response, xử lý `CompletableFuture` khi cancel, tổ chức một `HttpClient` dùng chung, và dùng các phương thức vòng đời `shutdown()`, `awaitTermination(...)`, `shutdownNow()`, `close()`. Các ví dụ gắn với mục tiêu thiết kế HTTP client tin cậy cho tích hợp dịch vụ: timeout, retry, xác thực, xử lý lỗi, quan sát và kiểm thử mạng bất thường.

Ba loại tài nguyên cần phân biệt:

| Đối tượng | Vai trò | Ai chịu trách nhiệm hoàn tất? | Hệ quả khi bỏ quên |
| --- | --- | --- | --- |
| `HttpClient` | Quản lý cấu hình và kết nối/tác vụ HTTP | Thành phần sở hữu client, thường là ứng dụng hoặc service container | Client/pool tồn tại quá lâu, khó dừng hệ thống |
| `HttpResponse<InputStream>`, `HttpResponse<Stream<String>>` | Cho phép đọc response body dần | Code nhận body phải đọc đủ hoặc đóng body | Exchange/connection có thể bị giữ, `close()` của client có thể chờ |
| `CompletableFuture<HttpResponse<T>>` từ `sendAsync` | Đại diện request chưa hoặc đã hoàn tất | Code khởi chạy/lớp điều phối quyết định timeout, cancel và xử lý kết quả | Tác vụ không còn cần vẫn tiếp tục; lời gọi có thể đã tạo side effect |

**Phân biệt quan trọng:** đóng **response body** không đồng nghĩa đóng **HttpClient**; hủy một `CompletableFuture` không đồng nghĩa server chắc chắn chưa xử lý request; và `HttpClient.close()` không phải thao tác nên gọi sau từng request.

## 2. Vòng đời một lời gọi: response body có thể sống lâu hơn send()

HTTP client tạo request, gửi qua kết nối TCP/TLS đã có hoặc mới, nhận status và headers, sau đó cung cấp body cho ứng dụng. Thời điểm phương thức gửi hoàn tất phụ thuộc **BodyHandler**.

~~~mermaid
flowchart TD
    A["Tạo hoặc lấy HttpClient dùng chung"] --> B["Gửi HttpRequest"]
    B --> C["Nhận HTTP headers và status"]
    C --> D{"BodyHandler?"}
    D -- "ofString / ofByteArray" --> E["Thu response body vào bộ nhớ"]
    D -- "ofFile" --> F["Ghi body vào file"]
    D -- "ofInputStream / ofLines" --> G["Trả đối tượng đọc body còn sống"]
    D -- "ofPublisher" --> H["Publisher phát byte theo nhu cầu"]
    E --> I["Xử lý nội dung và status"]
    F --> I
    G --> J["Đọc đủ hoặc đóng stream"]
    H --> K["Subscribe, đọc đủ hoặc cancel subscription"]
    J --> I
    K --> I
    I --> L["Tái sử dụng HttpClient cho request tiếp theo"]
    L --> M["Khi ứng dụng dừng: shutdown client"]
~~~

Với `BodyHandlers.ofString()` hoặc `ofByteArray()`, JDK thường thu body thành dữ liệu hoàn chỉnh trước khi `send()` trả response tương ứng. Ưu điểm là đơn giản; nhược điểm là có thể tiêu tốn nhiều bộ nhớ nếu body lớn hoặc service ngoài trả error page bất thường.

Với `BodyHandlers.ofInputStream()`, phương thức `send()` có thể trả về **sau khi nhận headers**, trong khi ứng dụng còn phải đọc body từ `InputStream`. Nhận `HttpResponse<InputStream>` vì vậy **chưa chứng minh đã đọc hoàn chỉnh response body**. Điều tương tự cần lưu ý với `ofLines()` và `ofPublisher()`.

### 2.1. Bảng trách nhiệm theo BodyHandler

| BodyHandler | Giá trị `response.body()` | Cần đóng/tiêu thụ thủ công? | Lưu ý |
| --- | --- | --- | --- |
| `ofString()` | `String` | Không có stream trong response để đóng | Chú ý giới hạn kích thước body nếu server không tin cậy |
| `ofByteArray()` | `byte[]` | Không có stream trong response để đóng | Có thể sử dụng nhiều heap với body lớn |
| `ofFile(path)` | `Path` | Không có response stream do caller nắm giữ | Caller quản lý file đích, file một phần khi lỗi và lifecycle file |
| `ofInputStream()` | `InputStream` | **Có**: đọc hết hoặc `close()` | Đóng ở mọi nhánh, kể cả status lỗi/parse lỗi |
| `ofLines()` | `Stream<String>` | **Có**: `Stream.close()` sau khi sử dụng | Terminal operation như `limit(10)` không thay thế đóng stream |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | **Có**: subscriber phải tiêu thụ hoặc cancel subscription | Chú ý backpressure và việc bỏ dở subscriber |

### 2.2. Vì sao đọc đủ body thường giúp tái sử dụng kết nối?

Kết nối HTTP persistent có thể được đưa về trạng thái sẵn sàng cho request khác sau khi body trước đã kết thúc đúng framing. Nếu caller đóng response stream sớm, thư viện có thể phải bỏ kết nối HTTP/1.1 hoặc hủy một HTTP/2 stream; cách thực hiện tùy giao thức và implementation.

Không vì muốn giữ kết nối mà **đọc vô hạn toàn bộ error body**. Với một response lỗi rất lớn, giới hạn bytes có thể đọc là cần thiết cho bảo mật và bộ nhớ; sau đó đóng stream để giải phóng exchange. Hãy xem việc mất khả năng tái sử dụng một connection là chi phí có thể chấp nhận để giới hạn rủi ro.

## 3. Đóng InputStream bằng try-with-resources

Mẫu cơ bản với request GET tải nội dung về file:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;

public final class StreamDownload {
    public static void download(
            HttpClient client, URI uri, Path destination)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(20))
                .header("Accept", "application/octet-stream")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Mở stream và bảo đảm đóng nó trong tất cả đường đi.
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: " + response.statusCode());
            }

            Path parent = destination.toAbsolutePath().getParent();
            Path temp = Files.createTempFile(
                    parent, "http-download-", ".part");
            try {
                try (OutputStream output = Files.newOutputStream(temp)) {
                    body.transferTo(output);
                }
                // Chỉ công bố file sau khi copy thành công.
                Files.move(temp, destination,
                        StandardCopyOption.REPLACE_EXISTING);
            } finally {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

Đây là ví dụ truyền byte từ response vào file tạm, rồi chuyển sang file đích sau khi copy xong. Trong hệ thống cần tính nguyên tử, có thể cân nhắc `ATOMIC_MOVE` nếu filesystem hỗ trợ và có chính sách fallback. Nếu cần tính toàn vẹn nội dung cao, kiểm tra checksum/kích thước theo hợp đồng trước khi công bố file.

Các điểm cần chú ý:

1. **Stream của response được đóng** khi status không mong muốn, khi ghi file thất bại, hoặc khi truyền đủ thành công.
2. **Không đọc body lỗi dài** chỉ để tạo exception message. Chỉ giữ status và các trường chẩn đoán được phép.
3. **File tạm được dọn** kể cả khi `transferTo(...)` hay `Files.move(...)` lỗi.
4. **Client thuộc sở hữu caller**, phương thức `download()` không đóng client; nó chỉ quản lý tài nguyên mà nó tạo và nhận để xử lý request này.
5. Nếu thread bị ngắt, cần giữ cờ interrupted khi xử lý ở tầng gọi; ví dụ khai báo `InterruptedException` để tầng trên quyết định.

Trong ứng dụng đa luồng, cùng một `HttpClient` có thể phục vụ nhiều request. Đóng client trong phương thức tải một file sẽ làm ảnh hưởng đến các thao tác đang dùng chung client.

### 3.1. Đọc trước một đoạn giới hạn của error body

Nếu cần biết lỗi bên ngoài, hãy giới hạn lượng byte đọc từ **chính InputStream**, rồi chỉ lấy các trường được phép sau khi kiểm tra nội dung và schema.

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;

static void inspectError(HttpResponse<InputStream> response)
        throws Exception {
    final int maxBytes = 4096;

    try (InputStream body = response.body()) {
        // Đọc tối đa 4097 byte để xác định có vượt ngân sách.
        byte[] prefix = body.readNBytes(maxBytes + 1);
        boolean truncated = prefix.length > maxBytes;

        System.out.println("status=" + response.statusCode());
        System.out.println("errorBodyTruncated=" + truncated);

        // Không ghi prefix trực tiếp vào log.
        // Chỉ parse mã lỗi nếu body đầy đủ, nhỏ và có schema rõ.
    }
}
~~~

Việc `readNBytes(4097)` không bảo đảm body còn lại đã được tiêu thụ; nhờ `try-with-resources`, luồng vẫn được đóng. Cắt dữ liệu sau khi đã dùng `ofString()` để buffer body hàng chục MB **không** mang lại hiệu quả bảo vệ bộ nhớ tương đương.

### 3.2. Đóng cả khi xử lý JSON bị lỗi

Nếu cần parse JSON theo stream, đặt parser/reader trong phạm vi `try-with-resources` và xác định rõ ai đóng underlying stream. Khi dùng wrapper như `InputStreamReader`, việc đóng wrapper thường đóng stream bên dưới; tuy nhiên sở hữu phải được quy định để tránh quên đóng hoặc đóng nhầm tài nguyên dùng chung. Nếu parser trả kết quả sớm, cần đóng body dù phần còn lại chưa được đọc.

## 4. ofLines(): Stream<String> cũng phải đóng

Với dữ liệu dạng văn bản trả theo dòng, `BodyHandlers.ofLines()` cung cấp một Java `Stream<String>`. Đây **không** chỉ là collection các chuỗi; nó gắn với quá trình đọc HTTP response body.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.stream.Stream;

static void previewLines(HttpClient client, URI uri)
        throws Exception {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .build();

    HttpResponse<Stream<String>> response = client.send(
            request, HttpResponse.BodyHandlers.ofLines());

    try (Stream<String> lines = response.body()) {
        if (response.statusCode() != 200) {
            return;
        }
        lines.limit(10).forEach(System.out::println);
    }
}
~~~

Dù `limit(10)` chỉ lấy mười dòng, stream vẫn phải được đóng. Một terminal operation như `forEach`, `count`, `findFirst` hay `limit(...)` **không tự động đóng mọi Stream**. Nếu đọc đến EOF, connection thường có cơ hội được tái sử dụng; nếu thoát sớm, việc đóng stream giúp giải phóng tài nguyên.

Cân nhắc thêm về encoding, số dòng tối đa và kích thước mỗi dòng. Đối với server trả dòng vô hạn hoặc rất dài, việc giới hạn số phần tử chưa đủ để giới hạn bytes hoặc tổng thời gian.

## 5. ofPublisher(): quản lý subscriber và backpressure

`BodyHandlers.ofPublisher()` trả về một `Flow.Publisher<List<ByteBuffer>>`. Một publisher phản hồi HTTP có thể chỉ bắt đầu phát bytes khi được subscribe và có demand từ subscriber.

Khái niệm vòng đời:

~~~mermaid
sequenceDiagram
    participant H as HttpClient
    participant P as Response Publisher
    participant S as Subscriber
    H-->>P: Response headers đã nhận
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: subscription.request(n)
    P-->>S: onNext(List<ByteBuffer>)
    alt Đọc hết response
      P-->>S: onComplete()
    else Không cần body nữa
      S->>P: subscription.cancel()
    end
~~~

Một subscriber có trách nhiệm:

- Lưu `Flow.Subscription` khi nhận `onSubscribe`.
- Gọi `request(n)` với demand hợp lệ và xử lý `onNext`, `onError`, `onComplete`.
- Gọi `subscription.cancel()` khi không còn cần các phần dữ liệu tiếp theo.
- Giới hạn buffer và bảo đảm tín hiệu kết thúc/cancel trong các nhánh exception.

Nếu không có subscriber hoặc subscriber ngừng yêu cầu bytes mà không cancel, HTTP exchange có thể còn pending và làm quá trình shutdown client khó hoàn tất. Cancel subscription nhằm giải phóng tài nguyên, nhưng không bảo đảm server chưa nhận request hay chưa xử lý dữ liệu.

Khi tích hợp reactive stack, cần hiểu vị trí ownership giữa `Flow.Publisher` của JDK, Reactor `Flux` và operator xử lý stream; đừng giả định rằng việc bỏ tham chiếu publisher sẽ tự giải phóng kết nối.

## 6. Hủy request bất đồng bộ qua CompletableFuture

JDK `HttpClient.sendAsync(...)` trả về `CompletableFuture<HttpResponse<T>>`. Trong Java 21, việc **cancel future do sendAsync trả về** là một yêu cầu để HTTP client cố gắng hủy exchange liên quan và giải phóng tài nguyên sớm; không phải chứng nhận hủy chắc chắn thành công ở phía server.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant F as CompletableFuture
    participant H as HttpClient
    participant S as Server
    App->>H: sendAsync(request)
    H-->>App: future
    H->>S: HTTP request
    alt Đã có response
       S-->>H: Response
       H-->>F: complete(response)
       F-->>App: Kết quả
    else Caller hết hạn hoặc hủy
       App->>F: cancel(true)
       F->>H: Yêu cầu hủy exchange
       Note over H,S: Có thể đóng connection / reset stream
       Note over S: Server có thể đã nhận và xử lý request
    end
~~~

### 6.1. Ví dụ hủy khi chờ quá lâu

Ví dụ dùng `BodyHandlers.ofString()` cho API JSON có response nhỏ, kết hợp request timeout với giới hạn thời gian chờ từ caller:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class AsyncCancellationExample {
    public static void check(HttpClient client, URI uri)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(4))
                .header("Accept", "application/json")
                .GET()
                .build();

        CompletableFuture<HttpResponse<String>> call =
                client.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString());

        try {
            HttpResponse<String> response =
                    call.get(5, TimeUnit.SECONDS);
            System.out.println(response.statusCode());
        } catch (TimeoutException e) {
            // Hủy trên future gốc từ sendAsync.
            call.cancel(true);
            throw e;
        } catch (InterruptedException e) {
            call.cancel(true);
            Thread.currentThread().interrupt();
            throw e;
        }
    }
}
~~~

**Giải thích:** trong ví dụ, `request.timeout(4s)` là timeout do `HttpClient` quản lý; `get(5s)` là giới hạn của thread đang chờ. Tại mức caller, `get(...)` có thể hết hạn do trễ lập lịch hay các chi tiết thực thi, nên ví dụ vẫn có nhánh `cancel(true)`. Với thực tế production, nên có một **deadline tổng** bao gồm retry/điều phối và theo dõi loại timeout thực sự đã xảy ra.

Một `ExecutionException` từ `get(...)` (chẳng hạn do `HttpTimeoutException` hoặc `IOException` bên trong) cần được phân loại theo `getCause()` ở tầng adapter; ví dụ này để exception đó truyền lên caller.

### 6.2. Cancel future có thể làm gì?

- **Không chắc chắn dừng ngay lập tức.** Việc hủy HTTP exchange có thể mất thời gian và phụ thuộc trạng thái truyền dữ liệu.
- **Không bảo đảm request chưa được gửi.** Với `POST` tạo thanh toán/đơn hàng, server có thể đã commit trước khi caller cancel.
- **Có thể ảnh hưởng kết nối.** Hủy một exchange HTTP/1.1 có thể khiến connection bị đóng; với HTTP/2 có thể reset stream, ảnh hưởng đến chính stream và trong một số trường hợp đến connection.
- **Không nên phụ thuộc vào cờ `mayInterruptIfRunning` để nghĩ một thread cụ thể chắc chắn bị interrupt.** `CompletableFuture.cancel(true)` không phải hợp đồng chung về ngắt thread; hành vi liên quan đến HTTP exchange đến từ `HttpClient.sendAsync`.
- **Future đã hoàn thành thì `cancel(...)` không đảo ngược kết quả.** Nếu body handler trả stream ngay sau headers, vấn đề ownership của stream vẫn phải được giải quyết.

### 6.3. Cẩn thận khi ghép các stage bất đồng bộ

Ví dụ:

~~~java
CompletableFuture<HttpResponse<String>> original =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<Integer> mapped =
        original.thenApply(HttpResponse::statusCode);
~~~

Nếu caller chỉ `mapped.cancel(true)`, **không có bảo đảm** việc đó hủy HTTP exchange của `original`. Khi có yêu cầu hủy cần quy định propagation từ tác vụ tầng trên xuống future gốc, hoặc sử dụng một abstraction có cơ chế cancellation rõ ràng.

Tương tự, `CompletableFuture.orTimeout(...)` đánh dấu future hết hạn theo API CompletableFuture, nhưng **không nên coi đó là bằng chứng chắc chắn HTTP exchange bên dưới đã được dừng và giải phóng**. Ưu tiên đặt `HttpRequest.timeout(...)` cho request, đồng thời thiết kế việc hủy future gốc khi deadline của caller kết thúc.

### 6.4. Khác biệt khi BodyHandler trả stream

Với `sendAsync(..., BodyHandlers.ofInputStream())`, future có thể **hoàn thành khi response headers đến**, trong khi body vẫn được đọc sau đó. Nếu mã xử lý body bị treo hoặc không đọc nữa, việc gọi `cancel` trên future đã completed thường không dừng được hoạt động đọc body. Phải đóng `InputStream` đang giữ (hoặc cancel `Flow.Subscription` tương ứng với publisher).

Đây là lý do ownership của response body phải được tách rõ với ownership của `CompletableFuture`.

## 7. Cắt ngang lời gọi đồng bộ và InterruptedException

Với `client.send(...)`, Java cung cấp `InterruptedException` khi thread chờ bị ngắt theo cách mà implementation nhận biết. Xử lý đúng là giữ ý nghĩa hủy của thread:

~~~java
try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    handleResponse(response);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "HTTP call interrupted", e);
}
~~~

Trong ví dụ, `request` và `handleResponse` là các thành phần đã được ứng dụng định nghĩa. Nếu method khai báo `throws InterruptedException` để caller xử lý, có thể để exception truyền lên thay vì chuyển thành `IllegalStateException`; khi bắt và ánh xạ cần cân nhắc đặt lại interrupt flag.

**Một lần interrupt không thể chứng minh server đã rollback.** Nếu lời gọi đã được gửi, kết quả phía server có thể là *unknown*. Với thao tác có side effect, caller phải dựa vào idempotency key, operation ID hoặc API tra cứu trạng thái trước khi retry.

### 7.1. Bốn tình huống hủy cần phân biệt

| Tình huống | Tín hiệu | Hướng xử lý tài nguyên |
| --- | --- | --- |
| Request đồng bộ bị ngắt | `InterruptedException` | Giữ cờ interrupt hoặc truyền exception; đóng body nếu đã nhận |
| Future từ `sendAsync` chưa hoàn tất và caller hủy | `cancel(true)` | Yêu cầu hủy HTTP exchange; không chắc server chưa xử lý |
| Future đã hoàn tất với `InputStream` | `cancel` thường không giúp | Đóng hoặc đọc hết stream nhận được |
| Stream/publisher đang đọc thì caller không cần nữa | `InputStream.close()` hoặc `Subscription.cancel()` | Giải phóng phần tiêu thụ còn lại, ghi nhận kết quả phía server có thể chưa biết |

## 8. Java 21: HttpClient có vòng đời và AutoCloseable

Từ **Java 21**, `java.net.http.HttpClient` cung cấp các phương thức quản lý vòng đời rõ ràng, trong đó có `close()` thông qua `AutoCloseable`. Điều này khác với các ví dụ cũ dựa vào việc bỏ tham chiếu client và để runtime tự dọn tài nguyên.

| Phương thức | Mục đích | Điểm cần chú ý |
| --- | --- | --- |
| `shutdown()` | Khởi động quá trình đóng có trật tự | Không nhận request mới; những tác vụ trước đó được phép hoàn tất |
| `awaitTermination(Duration)` | Chờ client kết thúc trong một khoảng giới hạn | Trả kết quả cho biết đã kết thúc chưa; có thể bị interrupt |
| `shutdownNow()` | Yêu cầu đóng ngay, cố gắng ngắt tác vụ đang hoạt động | Không có bảo đảm mọi exchange hoặc tác vụ dừng lập tức |
| `isTerminated()` | Kiểm tra client đã hoàn tất quá trình kết thúc chưa | Dùng cho quan sát/shutdown orchestration |
| `close()` | Đóng có trật tự và chờ client kết thúc | Có thể **chặn lâu** nếu request/response body còn pending |

### 8.1. Client dùng chung thuộc sở hữu ứng dụng

Trong service gọi API thường xuyên, tạo một client cho từng cấu hình cần thiết và sử dụng lại:

~~~java
public final class DocumentGateway {
    private final HttpClient client;

    public DocumentGateway(HttpClient sharedClient) {
        this.client = sharedClient;
    }

    public void deleteById(String id) {
        // Sử dụng client để gửi request ...
        // KHÔNG gọi client.close() ở cuối method.
    }
}
~~~

Đây là đoạn minh họa về ownership, không phải implementation hoàn chỉnh. Tầng tạo client (ví dụ application bootstrap hoặc một bean quản lý tài nguyên) có trách nhiệm đóng nó khi ứng dụng dừng. Adapter không nên đóng client mà nó **mượn** từ caller.

Tái sử dụng giúp client quản lý connection pool, tránh DNS/TCP/TLS handshake không cần thiết, và có thể sử dụng HTTP/2 multiplexing khi hai bên hỗ trợ. `HttpClient` được thiết kế cho sử dụng nhiều request đồng thời; riêng mỗi `HttpRequest` nên được tạo phù hợp cho thao tác.

### 8.2. try-with-resources phù hợp với công cụ ngắn hạn

Nếu chính method sở hữu client riêng biệt và chỉ chạy một nhóm request ngắn, có thể viết:

~~~java
import java.net.http.HttpClient;

try (HttpClient client = HttpClient.newHttpClient()) {
    // Gửi và xử lý tất cả request.
    // Đọc hết/đóng mọi streaming response body trong khối này.
} // Java 21 gọi client.close()
~~~

Không áp dụng mẫu này một cách máy móc cho mỗi request của server đang chạy liên tục. Đóng client sau từng request phá lợi ích tái sử dụng, tăng chi phí kết nối và có thể ảnh hưởng concurrency. Đặc biệt với response dạng stream, cần đóng hoặc tiêu thụ stream **trước khi** khối try của client kết thúc.

### 8.3. Graceful shutdown có deadline

Trong ứng dụng server, cần tránh chờ vô thời hạn khi một caller bỏ quên stream. Mẫu có thể điều khiển thời hạn:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

static void stopClient(HttpClient client) {
    client.shutdown(); // Không nhận request mới; cho phép request cũ kết thúc.
    try {
        boolean finished =
                client.awaitTermination(Duration.ofSeconds(10));
        if (!finished) {
            client.shutdownNow(); // Cố gắng dừng tác vụ còn lại.
        }
    } catch (InterruptedException e) {
        client.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Trong quy trình dừng thực tế, cần ngăn tiếp nhận công việc mới ở **application layer** trước khi shutdown client; để request đang xử lý hoàn tất hoặc bị hủy theo deadline; đóng streams/publishers đang giữ; và quan sát `isTerminated()` sau khi yêu cầu kết thúc nếu hệ thống cần xác nhận.

`shutdownNow()` là hành động **best effort**, không bảo đảm giải phóng ngay mọi tài nguyên. Không biến đoạn code này thành cơ chế xóa dữ liệu hoặc rollback nghiệp vụ. Nếu muốn chờ thêm một khoảng sau `shutdownNow()`, cần định nghĩa ngân sách thời gian và chính sách báo cáo trạng thái chưa kết thúc.

### 8.4. Vì sao close() có thể chờ rất lâu?

`HttpClient.close()` chờ quá trình kết thúc có trật tự. Nếu response `InputStream` không được tiêu thụ/đóng hoặc publisher không có subscriber tiêu thụ/cancel, tác vụ HTTP có thể vẫn hoạt động. Nếu server gửi body vô hạn hay phía ứng dụng cứ giữ stream, `close()` có thể không quay về trong thời gian kỳ vọng.

Vì thế:

- Đặt timeout phù hợp cho request và quy trình tiêu thụ body.
- Dọn stream trong `finally` / `try-with-resources`.
- Cancel future gốc khi caller không còn cần pending HTTP exchange.
- Có thời hạn dừng hệ thống bằng `shutdown()` + `awaitTermination(Duration)`.
- Tránh thực hiện `close()` blocking trên event loop hoặc luồng quan trọng mà không kiểm soát.

Nếu sử dụng executor do ứng dụng tự cung cấp qua `HttpClient.Builder.executor(...)`, ứng dụng phải xác định rõ **ai sở hữu và đóng executor đó**. Không mặc định đóng client đồng nghĩa toàn bộ custom `ExecutorService` được shutdown. Không đóng executor dùng chung khi những thành phần khác vẫn còn sử dụng nó.

## 9. Kết hợp timeout, cancellation và retry đúng cách

Chốt thời gian của một HTTP request không chỉ là `connectTimeout`. Có nhiều lớp thời hạn:

| Giới hạn | Phạm vi điển hình | Lưu ý |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(...)` | Thiết lập kết nối mới | Không thay thế thời gian đọc body; kết nối được tái sử dụng có thể bỏ qua bước connect |
| `HttpRequest.Builder.timeout(...)` | Timeout của request theo API JDK | Với body streaming, cần kiểm soát thêm vòng đời tiêu thụ body |
| Timeout `Future.get(...)` | Thời gian thread caller chờ | Hết hạn chờ **không tự** hủy future; phải cancel nếu muốn ngừng request |
| Deadline nghiệp vụ | Tổng thời gian gọi, xử lý body, retry/đối soát | Nên bao gồm cả thời gian chờ sau mỗi attempt |
| Timeout khi đọc stream/file | Tiêu thụ body có thể kéo dài | Cần cơ chế deadline/cancel/close phù hợp, không chỉ đợi `send()` trả về |
| Deadline shutdown | Thời gian cho request đang chạy kết thúc trước khi dừng client | Tránh chặn vô hạn do stream bị bỏ quên |

Với request có side effect, **hủy và retry là hai quyết định riêng**:

1. Caller hết thời hạn → yêu cầu hủy exchange và giải phóng tài nguyên đang sở hữu.
2. Nếu server có thể đã nhận request → đánh dấu kết quả phía server *unknown*, không tự suy luận thất bại.
3. Kiểm tra tính idempotent của thao tác hoặc idempotency key được server hỗ trợ.
4. Nếu có operation ID/correlation ID, đối soát trạng thái trước khi tạo request mới.
5. Chỉ retry khi chính sách cho phép, có backoff/jitter, số lần tối đa và còn deadline.
6. Với body upload streaming chỉ đọc được một lần, không tự retry nếu body không thể phát lại đúng nội dung.

Ví dụ `POST /payments` bị cancel sau khi request body đã gửi xong: client có thể dừng đợi response nhưng server đã ghi giao dịch. Tạo một `POST` mới với idempotency key khác có thể gây thanh toán trùng. Retry cần **giữ cùng idempotency key** cho cùng thao tác logic khi contract quy định như vậy, hoặc tra cứu kết quả trước.

## 10. Tích hợp quản lý tài nguyên với Spring

Một ứng dụng dùng Spring có thể chọn JDK `HttpClient` trực tiếp trong adapter hoặc sử dụng Spring `RestClient`/`WebClient`. Dù dùng abstraction nào, quy tắc ownership vẫn phải rõ.

### 10.1. JDK HttpClient được quản lý bởi container

Cấu trúc ví dụ theo Spring:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class HttpClientConfiguration {
    @Bean(destroyMethod = "close")
    HttpClient remoteHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
    }
}
~~~

Bean thuộc container; Spring gọi destroy method khi context dừng theo lifecycle thông thường. Trong các hệ thống có shutdown deadline nghiêm ngặt, có thể định nghĩa một bean lifecycle hoặc hook quản lý rõ thứ tự dừng, chủ động cancel/đóng các body stream và gọi `shutdown()` + `awaitTermination(...)` trước khi ép dừng. Cần đảm bảo các component khác ngừng gửi request trước khi client bị shutdown.

Không gọi `close()` trên client do container cung cấp trong `@Service` sau một lần gọi API.

### 10.2. RestClient/WebClient có ownership khác nhau

- Với Spring `RestClient`, response body thường được message converter/REST client đọc và đóng theo API sử dụng. Nếu lấy raw `InputStream` hoặc làm việc trực tiếp với response trong `exchange(...)`, callback phải tuân thủ lifecycle mà Spring yêu cầu và không giữ body ngoài phạm vi đã được quản lý.
- Với Spring `WebClient`, `Mono`/`Flux` có cancellation và backpressure riêng; cần đảm bảo subscriber tiêu thụ hoặc cancel khi không còn cần. Phải phân biệt cancellation của reactive pipeline với hủy JDK `sendAsync` ở tầng dưới; phụ thuộc connector/transport cụ thể.
- Không giả định mọi `WebClient` đều sử dụng JDK `HttpClient`. Nó có thể dùng Reactor Netty hoặc connector khác, với connection pool và shutdown hook riêng. Quy tắc shutdown phải dựa trên client connector thực tế.

## 11. Xử lý lỗi và quan sát vòng đời tài nguyên

Một request trả status `200` nhưng stream bị cắt giữa chừng vẫn chưa phải dữ liệu hoàn chỉnh. Phân loại trạng thái và lỗi theo các chặng:

| Giai đoạn | Ví dụ | Cần ghi nhận |
| --- | --- | --- |
| Trước khi có response | DNS/connect/TLS, `HttpTimeoutException` | Nhóm transport, attempt, latency, status null |
| Có response headers | HTTP `404/503` | Status và header cho phép, không tự log toàn bộ body |
| Đang tiêu thụ body | EOF bất thường, `IOException` khi đọc | Status đã nhận (nếu có), lỗi đọc body, số byte xử lý |
| Caller hủy | Future cancel hoặc stream close sớm | Loại cancel, lý do deadline, outcome remote chưa chắc chắn |
| Đóng client | `awaitTermination(...)` quá hạn | Số request còn hoạt động nếu đo được, thời gian chờ, fallback shutdown |

Những tín hiệu observability hữu ích:

- `dependency`, `operation`, method và route template thay vì URI đầy đủ có token/ID.
- HTTP status, loại failure, thời gian đến headers, thời gian đọc body, thời gian tổng.
- Số request đang chờ, số cancel, số timeout, số body stream chưa đóng (nếu instrument được), thời gian graceful shutdown.
- Retry attempt, request/trace ID, kết quả nghiệp vụ `COMPLETED`, `PENDING`, `REJECTED` hay `UNKNOWN`.
- Connection reuse và HTTP/1.1 vs HTTP/2 khi runtime/connector cung cấp thông tin.

**Không log** Authorization, Cookie, URI chứa token trong query, body nhị phân, tài liệu upload hoặc exception message chứa dữ liệu nhạy cảm. Với JDK `HttpClient`, không phải mốc DNS/connect/TLS hay số connection đều có API metric cấp cao; cần quan sát qua instrumentation, JFR, logs hoặc proxy phù hợp và nêu rõ giới hạn đo lường.

## 12. Kiểm thử các đường đóng và hủy

Một test chỉ assert HTTP status không đủ để chứng minh client được giải phóng tài nguyên đúng cách. Với HTTP test server có thể điều khiển thời gian gửi/đóng socket, nên kiểm tra:

| Tình huống | Hành vi mong đợi |
| --- | --- |
| `ofInputStream()` nhận body nhỏ rồi đọc hết | Body được đóng, dữ liệu đủ, client vẫn dùng cho request tiếp |
| `ofInputStream()` nhận `404` rồi thoát sớm | Stream vẫn được đóng trong nhánh lỗi |
| Ghi file lỗi giữa chừng | Response stream đóng; file tạm bị xóa |
| `ofLines()` đọc `limit(10)` | Stream được đóng dù không đến EOF |
| `ofPublisher()` subscriber bỏ dở | Subscription được cancel; không chờ vô hạn |
| `sendAsync()` chờ lâu rồi caller cancel | Future gốc nhận lệnh cancel; không khẳng định server chưa xử lý |
| Cancel sau khi future stream đã completed | Code đóng body stream thay vì chỉ cancel future |
| `Future.get(timeout)` hết hạn | Không để request âm thầm tiếp tục nếu caller đã quyết định dừng |
| Timeout sau khi gửi `POST` | Không retry mù; kiểm tra idempotency/đối soát |
| Graceful shutdown không còn request | `awaitTermination(Duration)` hoàn tất trong thời hạn |
| Graceful shutdown còn response stream mở | Test nhận diện khả năng chưa terminate; đóng stream/cancel rồi hoàn tất |
| Shutdown quá deadline | Gọi `shutdownNow()`, ghi nhận trạng thái chưa chắc kết thúc |
| Tạo nhiều request trên shared client | Không đóng client sau request đầu; các request sau vẫn chạy |
| Custom executor | Đúng owner dừng executor theo lifecycle của ứng dụng |

### 12.1. Cách tổ chức integration test

Dùng HTTP test server hoặc công cụ mô phỏng như MockWebServer/WireMock phù hợp với stack để tạo response:

- Gửi headers trước rồi trì hoãn body, xác nhận `send(...ofInputStream())` có thể trả về khi việc đọc body chưa hoàn tất.
- Gửi body từng chunk rồi ngắt giữa chừng, đo lỗi trong lúc đọc stream.
- Để request chạy lâu, cancel future từ caller; server ghi lại đã nhận request hay chưa để minh họa sự bất định.
- Đối với upload, tạo request có idempotency key trên fake server và đếm side effects sau retry.
- Đối với shutdown, giữ stream mở cố ý trong một nhánh test, xác nhận client không terminate theo deadline ngắn; sau đó đóng stream hoặc hủy để dọn.

Những kiểm thử có timeout cần dùng ngân sách ngắn, giới hạn và dọn thread/server ở `finally` để không làm cả test suite treo. Không dùng `Thread.sleep(...)` như tín hiệu đồng bộ duy nhất nếu có thể dùng latch/condition để điều khiển thứ tự sự kiện.

### 12.2. Ví dụ test cơ bản cho chính sách ownership

Có thể kiểm thử trực tiếp rằng adapter không đóng client dùng chung bằng cách gọi hai endpoint nối tiếp với một instance `HttpClient` trong phạm vi test. Với client Java 21 do test sở hữu, dùng try-with-resources ở cấp test và đảm bảo đóng mọi response stream trước khi kết thúc test. Test cần kiểm tra hành vi thật như request thứ hai thành công, thay vì chỉ verify method `close()` không được gọi trên mock.

## 13. Các sai lầm thường gặp

| Cách làm | Tác hại | Cách sửa |
| --- | --- | --- |
| Tạo và đóng `HttpClient` cho mỗi request | Tốn kết nối và handshake, khó tận dụng pool | Dùng client chia sẻ theo cấu hình và lifecycle ứng dụng |
| `send(...ofInputStream())` rồi quên `close()` | Có thể giữ connection/exchange và chặn shutdown | `try-with-resources` cho body ở mọi nhánh |
| Dùng `ofLines().limit(10)` mà không đóng Stream | Vòng đời đọc body chưa kết thúc đúng cách | `try (Stream<String> lines = ...)` |
| Dùng `ofPublisher()` nhưng không subscribe/cancel | Publisher chờ demand, tài nguyên còn pending | Subscriber phải hoàn tất hoặc cancel subscription |
| `future.get(5s)` timeout rồi bỏ future | HTTP exchange có thể vẫn chạy | Chủ động cancel future gốc hoặc dùng request timeout |
| Cancel stage biến đổi nhưng không cancel future gốc | Request gốc có thể vẫn truyền | Thiết kế propagation cancellation rõ ràng |
| `cancel(true)` rồi báo “server không xử lý” | Có thể tạo side effect trùng khi retry | Ghi kết quả remote unknown, tra cứu/idempotency |
| `client.close()` trong method dùng chung | Phá request đồng thời và request sau | Chỉ owner lifecycle đóng client |
| `client.close()` blocking trong event loop | Có thể làm nghẽn luồng xử lý trọng yếu | Dùng shutdown có deadline ở lifecycle phù hợp |
| Chỉ dùng connect timeout để bảo vệ request | Body/response có thể chậm không giới hạn | Phối hợp request timeout, body deadline và deadline tổng |
| Đọc hết error body lớn để tái sử dụng connection | Tốn RAM/thời gian và có nguy cơ leak thông tin | Bounded read rồi close; không log raw error body |

## 14. Bài tập áp dụng

Một dịch vụ tài liệu cung cấp hai endpoint:

- `GET /reports/{id}/download` trả một file lớn có thể truyền chậm.
- `POST /imports` nhận file CSV và trả `202 Accepted` với operation ID; đôi khi gateway ngắt kết nối sau khi nhận file.

Yêu cầu triển khai adapter Java 21:

1. Dùng một `HttpClient` dùng chung, cấu hình connect/request timeout và được owner đóng khi dịch vụ dừng.
2. Với tải file, dùng `BodyHandlers.ofInputStream()`, ghi vào file tạm, bảo đảm đóng stream và xóa file tạm khi lỗi.
3. Với gọi bất đồng bộ, lưu future gốc từ `sendAsync()`, xử lý caller deadline và cancellation; mô phỏng timeout khi server đã nhận request.
4. Với response `202`, trả `PENDING` kèm operation ID hợp lệ; không thông báo import hoàn tất.
5. Với timeout sau upload, dùng cơ chế idempotency/đối soát mà API cung cấp trước khi gửi lại.
6. Với shutdown, ngăn request mới, cho phép attempt đang chạy hoàn tất trong ngân sách, đóng/cancel response body còn sống rồi dùng `shutdown()`, `awaitTermination(...)` và fallback `shutdownNow()`.
7. Ghi metric status, latency, timeout/cancel, số attempt và trạng thái nghiệp vụ mà không log file hay secret.

**Tiêu chí hoàn thành:** không rò rỉ response stream, không giữ request không còn cần, không đóng client dùng chung quá sớm, dừng hệ thống trong chính sách deadline và không tạo side effect trùng khi mạng lỗi.

## 15. Những điểm cần nhớ

1. `HttpClient` quản lý kết nối và request; response `InputStream`/`Stream<String>` có vòng đời riêng. **Đóng đúng tài nguyên tại đúng nơi sở hữu**.
2. `ofInputStream()`/`ofLines()` có thể trả body streaming chưa tiêu thụ hết. Dùng `try-with-resources` ngay cả khi HTTP status lỗi hoặc caller chỉ đọc một phần.
3. `ofPublisher()` cần subscriber tiêu thụ hoặc cancel subscription. Bỏ tham chiếu không phải cơ chế dọn tài nguyên.
4. `sendAsync()` trả future có thể cancel để cố gắng dừng HTTP exchange; cancellation **không** xác nhận server chưa thực thi.
5. `Future.get(timeout)` chỉ giới hạn chờ của caller; phải phối hợp `HttpRequest.timeout(...)` và cancellation khi request không còn cần.
6. Trong **Java 21**, `HttpClient` có `close()`, `shutdown()`, `awaitTermination(Duration)`, `shutdownNow()` và `isTerminated()`. Sử dụng chúng ở owner lifecycle, không đóng client sau từng request.
7. Thiết kế shutdown có deadline và dọn stream trước khi chờ terminate; `shutdownNow()` chỉ cố gắng dừng tức thời.
8. Việc retry sau timeout/cancel, đặc biệt với `POST`, cần idempotency hoặc tra cứu trạng thái vì kết quả phía server có thể chưa xác định.

Vòng đời HTTP client được quản lý tốt giúp giảm lỗi treo, tiết kiệm kết nối, kiểm soát timeout, bảo toàn thông tin lỗi và dừng ứng dụng an toàn. Đó là một phần nền tảng của việc xây dựng HTTP client tin cậy trong các hệ thống tích hợp dịch vụ.

