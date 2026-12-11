# BodyHandlers cho String, byte array, file, InputStream và Publisher

## 1. Bối cảnh và mục tiêu

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, JDK `HttpClient` là một lựa chọn để xây dựng HTTP client tin cậy: tạo URI, chọn HTTP method, gửi header và thông tin xác thực, đặt timeout, nhận response, xử lý lỗi mạng, retry có điều kiện và quản lý kết nối. Bài thuộc chương **JDK HttpClient**, tập trung vào **`HttpResponse.BodyHandlers`** — thành phần quyết định *cách ứng dụng tiêu thụ response body*.

Cùng một HTTP response có thể được nhận thành `String`, `byte[]`, `Path`, `InputStream` hoặc `Flow.Publisher<List<ByteBuffer>>`. Việc chọn sai kiểu không chỉ ảnh hưởng đến mã xử lý dữ liệu: nó có thể khiến JVM giữ toàn bộ file trong heap, tạo tệp dở dang, cạn kết nối hoặc để một luồng dữ liệu không có subscriber.

Sau bài học, bạn có thể:

- Giải thích vai trò của `BodyHandler<T>`, `BodySubscriber<T>` và kiểu `HttpResponse<T>`.
- Chọn `ofString`, `ofByteArray`, `ofFile`, `ofInputStream`, `ofPublisher` cho từng loại payload.
- Phân biệt chế độ **nhận toàn bộ body** và **trả về sớm để đọc/subscribe tiếp**.
- Giới hạn kích thước, đóng stream, xử lý lỗi/trạng thái HTTP, thiết kế timeout và cancellation cho response lớn.
- Kiểm thử response chậm, bị ngắt giữa chừng, body không xác định kích thước và lỗi 4xx/5xx.

Ví dụ sử dụng các API có từ **Java 11**, trừ nơi có ghi chú phiên bản cụ thể. Phạm vi mã minh họa là JDK `java.net.http`; khi dùng Spring RestClient/WebClient, nguyên tắc về vòng đời body và giới hạn tài nguyên vẫn áp dụng nhưng API tiêu thụ sẽ khác.

## 2. Từ `send` đến `BodyHandler<T>`

Lời gọi đồng bộ cơ bản có dạng:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
);
```

Chữ ký `send` sử dụng generic để gắn **kiểu body** của response với `BodyHandler`:

```java
<T> HttpResponse<T> send(
        HttpRequest request,
        HttpResponse.BodyHandler<T> bodyHandler
) throws IOException, InterruptedException;
```

Quy trình rút gọn:

```mermaid
flowchart LR
    A[HttpRequest] --> B[HttpClient.send / sendAsync]
    B --> C[Nhận status + headers]
    C --> D[BodyHandler<T>]
    D --> E[BodySubscriber<T>]
    E --> F[HttpResponse<T>]
    F --> G[Ứng dụng đọc T]
```

`BodyHandler<T>` là **chiến lược tạo một `BodySubscriber<T>`** sau khi có thông tin response (`statusCode`, headers, HTTP version). Subscriber nhận các phần body và tạo ra kết quả kiểu `T`. Các factory trong `HttpResponse.BodyHandlers` giúp dùng chiến lược thường gặp mà không phải tự triển khai subscriber.

**Đừng nhầm `BodyHandlers` và `BodyPublishers`:**

- `HttpResponse.BodyHandlers`: **đọc body của phản hồi**.
- `HttpRequest.BodyPublishers`: **tạo body để gửi lên server** (`POST`/`PUT` chẳng hạn).

Hai kiểu có chữ “Publisher” nhưng nằm ở **hai chiều khác nhau** của HTTP exchange.

### Ma trận nhanh

| Factory | `HttpResponse<T>.body()` | Hành vi tiêu thụ | Phù hợp với |
|---|---|---|---|
| `BodyHandlers.ofString()` / `ofString(Charset)` | `String` | Đọc hết body rồi trả kết quả | JSON, text, lỗi nhỏ có kiểm soát |
| `BodyHandlers.ofByteArray()` | `byte[]` | Đọc hết body vào heap | Binary nhỏ, hash/chữ ký, định dạng tự parse |
| `BodyHandlers.ofFile(path, ...)` | `Path` | Ghi body xuống file, hoàn tất trước khi trả response | Download lớn, lưu báo cáo/file |
| `BodyHandlers.ofInputStream()` | `InputStream` | `send()` có thể trả sau headers; caller đọc tiếp | Xử lý streaming tuần tự/blocking |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | `send()` có thể trả sau headers; subscriber xử lý body về sau | Pipeline bất đồng bộ và backpressure |

**Điểm quan trọng:** Với `ofInputStream()` hoặc `ofPublisher()`, phương thức `send()` trả về **không đồng nghĩa đã đọc hết body**. Ngược lại, `ofString`, `ofByteArray`, `ofFile` thường hoàn thành việc tiêu thụ body trước khi trả về `HttpResponse`. Điều này thay đổi vị trí cần xử lý lỗi, timeout và giải phóng tài nguyên.

## 3. Chuẩn bị một client dùng chung

Trong ứng dụng tích hợp, nên tạo `HttpClient` dùng chung cho nhiều request, thay vì dựng mới mỗi lần:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/reports/quarterly"))
        .timeout(Duration.ofSeconds(15))
        .header("Accept", "application/octet-stream")
        .GET()
        .build();
```

Trong các đoạn dưới, `client` và `request` biểu thị hai biến đã khởi tạo như trên; mỗi ví dụ là **một lần gọi riêng biệt**, không phải một pipeline gọi liên tiếp năm lần. Với phương thức có tác dụng phụ như POST, không phát lại request chỉ để thử các `BodyHandler` khác nhau.

`connectTimeout` áp dụng cho kết nối mới; `request.timeout` có semantics theo vòng đời request. Với việc đọc `InputStream` hoặc `Publisher` sau khi `send()` trả về, phải kiểm soát cả **thời gian tiêu thụ body** và deadline tổng ở tầng ứng dụng. Không nên chỉ dựa vào một timeout dành cho giai đoạn tạo kết nối.

## 4. `BodyHandlers.ofString()` — nhận văn bản và JSON nhỏ

```java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String text = response.body();

if (status == 200) {
    System.out.println("Text length = " + text.length());
} else {
    System.err.println("Upstream HTTP status = " + status);
}
```

Đặc điểm:

- `ofString()` (không đối số) xác định charset từ header `Content-Type` nếu có thông tin phù hợp; dùng UTF-8 khi không xác định được charset hợp lệ.
- `ofString(StandardCharsets.UTF_8)` yêu cầu giải mã bằng UTF-8 theo quyết định của ứng dụng, không suy ra charset từ server.
- Body được ghép thành một `String` trong bộ nhớ. Chuỗi ký tự có thể có kích thước bộ nhớ khác số byte nhận được; kích thước payload lớn làm tăng heap và áp lực garbage collector.
- `send()` vẫn trả response khi HTTP status là 400, 404 hay 503; `BodyHandler` **không tự biến** HTTP status lỗi thành `IOException`.

**Khi nên dùng:** JSON trả về ngắn, cấu hình, text hoặc thông báo lỗi đã có giới hạn kích thước ở tầng tích hợp.

**Khi không nên dùng:** File lớn, endpoint không giới hạn body hoặc luồng sự kiện kéo dài. Header `Content-Length` không phải giới hạn an toàn tuyệt đối: server có thể dùng chunked transfer hoặc gửi dữ liệu khác dự kiến. Nếu phải giới hạn dung lượng nghiêm ngặt, chọn cách đọc tăng dần và đếm **byte thực nhận**.

### Charset và JSON

JSON hiện đại trong giao tiếp HTTP thường được trao đổi bằng UTF-8. Việc chủ động chọn UTF-8 giúp tránh hiểu nhầm khi header không rõ ràng; tuy nhiên không nên ép UTF-8 cho endpoint được quy định dùng charset khác. Khi parse JSON, cần xử lý payload không hợp lệ, body rỗng (ví dụ 204) và lỗi nghiệp vụ riêng.

## 5. `BodyHandlers.ofByteArray()` — giữ nguyên byte

```java
import java.net.http.HttpResponse;
import java.security.MessageDigest;
import java.util.HexFormat;

HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray()
);

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Unexpected HTTP status " + response.statusCode());
}

byte[] bytes = response.body();
byte[] sha256 = MessageDigest.getInstance("SHA-256").digest(bytes);
String checksum = HexFormat.of().formatHex(sha256);
System.out.println("Bytes: " + bytes.length + ", SHA-256: " + checksum);
```

`HexFormat` xuất hiện từ **Java 17**, nên ví dụ checksum dùng Java 17+; bản thân `ofByteArray()` có từ Java 11.

Lợi điểm là **không có bước giải mã charset** và ứng dụng có thể kiểm tra chữ ký, hash hoặc phân tích định dạng binary. Dù vậy, toàn bộ `byte[]` vẫn nằm trong heap khi `send()` trả về. Đọc file vài trăm MB vào mảng byte có thể gây áp lực bộ nhớ rất lớn, nhất là khi nhiều request đồng thời hoặc khi thư viện parse lại sao chép dữ liệu.

**Khi nên dùng:** Payload binary nhỏ, blob nhỏ nhận từ API hoặc định dạng cần xử lý byte chính xác.

**Không nên suy luận:** `ofByteArray()` là “streaming” chỉ vì dữ liệu được HTTP client nhận theo từng chunk bên dưới. Từ góc nhìn caller, `send()` vẫn chờ tạo ra **một mảng byte hoàn chỉnh**.

## 6. `BodyHandlers.ofFile()` — ghi xuống ổ đĩa

Khi response là file báo cáo hoặc dữ liệu lớn cần lưu, ghi trực tiếp xuống file giúp tránh giữ trọn payload trong heap.

```java
import java.io.IOException;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

Path downloadDir = Path.of("downloads");
Files.createDirectories(downloadDir);

// Tạo tên tạm duy nhất để tránh đụng các request tải cùng lúc.
Path temporary = Files.createTempFile(downloadDir, "report-", ".part");

try {
    HttpResponse<Path> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofFile(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)
    );

    if (response.statusCode() != 200) {
        throw new IOException("Upstream returned " + response.statusCode());
    }

    Path target = downloadDir.resolve("report.bin");
    Files.move(temporary, target); // Không âm thầm ghi đè file đã tồn tại.
    System.out.println("Saved: " + target);
} finally {
    Files.deleteIfExists(temporary); // Xóa file tạm nếu download/move lỗi.
}
```

Một số lưu ý quan trọng:

1. `HttpResponse<Path>.body()` là đường dẫn file đã được body handler ghi vào, **không phải nội dung bytes của file**.
2. `ofFile()` có thể ghi body **ngay cả khi status là 404 hoặc 503**. Vì vậy ví dụ ghi vào file tạm, chỉ công bố tên chính thức sau khi kiểm tra status.
3. Nếu request lỗi giữa chừng, file tạm có thể chứa **nội dung chưa hoàn chỉnh**. Cần xóa file tạm và không công bố đó là một kết quả thành công.
4. Dùng đường dẫn đích do ứng dụng kiểm soát. Không lấy thẳng tên file từ URL, `Content-Disposition` hoặc dữ liệu người dùng để nối đường dẫn mà không kiểm tra traversal/symlink và quyền truy cập.
5. Ghi xuống đĩa tránh giữ body trong heap nhưng **không tự giới hạn dung lượng ổ đĩa**. Đặt quota, kích thước tối đa và cơ chế dọn file tạm theo chính sách.
6. `Files.move` trong ví dụ không yêu cầu `ATOMIC_MOVE`; nếu cần phát hành file theo cách nguyên tử, phải đánh giá hỗ trợ filesystem và xử lý trường hợp move không atomic. Đồng thời tránh overwrite theo chính sách nghiệp vụ.

`ofFile(Path)` cũng có overload không truyền `OpenOption`. Khi cần kiểm soát bảo mật và tránh ghi đè, hãy quyết định rõ cách tạo file tạm, option ghi và chính sách file đích thay vì mặc định rằng API luôn tạo file mới.

**Khi nên dùng:** Download báo cáo, dữ liệu export hoặc artifact lớn; đặc biệt khi downstream chỉ cần đọc file sau khi đã tải xong.

**Khi không nên dùng:** Response có thể là luồng không kết thúc (SSE hoặc stream dài), hoặc bạn cần xử lý từng chunk ngay khi dữ liệu đến thay vì đợi tải xong.

## 7. `BodyHandlers.ofInputStream()` — đọc tuần tự theo nhu cầu

`ofInputStream()` trả `HttpResponse<InputStream>`. Khi response headers đã đến, `send()` có thể trả về trong lúc body vẫn đang được tải; caller chủ động đọc từng phần thông qua `InputStream.read()`.

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpResponse;
import java.security.MessageDigest;
import java.util.HexFormat;

HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

// Đóng stream trên cả nhánh thành công và nhánh status lỗi.
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("Upstream returned " + response.statusCode());
    }

    final long maxBytes = 25L * 1024 * 1024; // Ví dụ: 25 MiB
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8 * 1024];
    long total = 0;

    int count;
    while ((count = body.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Response exceeds size limit");
        }
        digest.update(buffer, 0, count);
        total += count;
    }

    System.out.println("Received " + total + " bytes");
    System.out.println(HexFormat.of().formatHex(digest.digest()));
}
```

Ở đây thuật toán băm xử lý byte tăng dần, giữ một buffer 8 KiB thay vì tạo `byte[]` bằng kích thước toàn bộ body. `InputStream` vẫn là API **blocking**: nếu server gửi một phần dữ liệu rồi dừng, `read()` có thể chờ, vì vậy cần deadline/cancellation thích hợp cho giai đoạn tiêu thụ.

**Quy tắc vòng đời quan trọng nhất:** Luôn đóng `response.body()` bằng `try`-with-resources. Nếu caller chỉ kiểm tra status rồi rời khỏi phương thức mà không đóng/tiêu thụ stream, tài nguyên HTTP có thể bị giữ và gây áp lực lên connection pool. Đóng stream trước khi đọc hết có thể khiến kết nối không tái sử dụng được, nhưng vẫn cần để giải phóng tài nguyên.

Lỗi có thể xảy ra **sau khi `send()` đã trả thành công**:

- Server ngắt socket ở giữa body → `body.read()` có thể ném `IOException`.
- Payload vượt giới hạn → code dừng đọc và đóng stream.
- Đọc lâu hơn deadline nghiệp vụ → tầng ứng dụng cần chủ động dừng, đóng stream hoặc hủy toàn bộ thao tác theo chính sách.

Với `ofInputStream()`, `request.timeout(...)` **không nên được coi là bảo đảm deadline cho toàn bộ việc đọc stream sau khi `send()` trả về**. Nếu thiết kế timeout end-to-end, hãy đo thời gian từ lúc bắt đầu request đến khi **đọc/ghi dữ liệu xong**, không chỉ đến lúc nhận headers.

### 7.1. Trường hợp đặc biệt: lỗi HTTP có body

Nếu server trả `404` với body chứa lỗi JSON, body đó vẫn thuộc `InputStream`. Có thể đọc **tối đa một lượng nhỏ** để tạo thông báo chẩn đoán, sau đó đóng. Không vì một lỗi 500 mà giữ vô hạn dữ liệu phản hồi trong heap.

## 8. `BodyHandlers.ofPublisher()` — xử lý bằng Flow và backpressure

Đây là lựa chọn nâng cao khi ứng dụng cần phối hợp pipeline bất đồng bộ, nhận các phần body qua `java.util.concurrent.Flow`.

```java
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.Flow;

HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
// Cần subscribe để nhận và xử lý toàn bộ body.
```

**Đọc chính xác kiểu dữ liệu:** Mỗi tín hiệu `onNext` mang một **`List<ByteBuffer>`**, không phải một `ByteBuffer` hoặc một `byte[]`. Một lần `subscription.request(1)` yêu cầu **một phần tử phát ra** (tức một danh sách buffer), *không phải đúng một byte*. Kích thước và số lượng buffer trong mỗi danh sách phụ thuộc implementation và lưu lượng mạng.

Một `Flow.Subscriber` có bốn callback:

| Callback | Chức năng |
|---|---|
| `onSubscribe(Subscription)` | Nhận handle để yêu cầu dữ liệu hoặc hủy. |
| `onNext(List<ByteBuffer>)` | Xử lý chunk/batch đang được phát. |
| `onError(Throwable)` | Lỗi bất đồng bộ trong quá trình phát/tiêu thụ body. |
| `onComplete()` | Đã nhận hết body thành công. |

Cơ chế **backpressure**: subscriber tự gọi `request(n)` khi sẵn sàng nhận thêm; publisher không nên đẩy dữ liệu vô hạn ngoài nhu cầu đã yêu cầu. Điều này hữu ích khi downstream có tốc độ xử lý thấp hơn mạng, nhưng **không tự động biến mọi hoạt động I/O nặng trong `onNext` thành an toàn**. Với xử lý tốn thời gian hoặc ghi ổ đĩa, cần thiết kế executor/queue có giới hạn.

### 8.1. Ví dụ subscriber tính SHA-256 và giới hạn kích thước

Đoạn mã dưới đây nhận từng `List<ByteBuffer>`, cập nhật digest, yêu cầu **mỗi lần một batch**, và hủy subscription khi vượt giới hạn. Dùng Java 17+ cho `HexFormat`.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Flow;

public final class ResponseDigestSubscriber {

    public static CompletableFuture<String> sha256(
            Flow.Publisher<List<ByteBuffer>> publisher, long maxBytes) {
        if (maxBytes < 0) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("maxBytes < 0"));
        }

        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            return CompletableFuture.failedFuture(e);
        }

        CompletableFuture<String> result = new CompletableFuture<>();

        publisher.subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
            private Flow.Subscription subscription;
            private long totalBytes;

            @Override
            public void onSubscribe(Flow.Subscription s) {
                this.subscription = s;
                s.request(1); // Nhận một batch; quyết định request tiếp sau khi xử lý.
            }

            @Override
            public void onNext(List<ByteBuffer> buffers) {
                for (ByteBuffer buffer : buffers) {
                    int size = buffer.remaining();
                    if (size > maxBytes - totalBytes) {
                        subscription.cancel();
                        result.completeExceptionally(
                                new IOException("Response too large"));
                        return;
                    }

                    digest.update(buffer); // Tiêu thụ phần remaining của buffer.
                    totalBytes += size;
                }
                subscription.request(1);
            }

            @Override
            public void onError(Throwable error) {
                result.completeExceptionally(error);
            }

            @Override
            public void onComplete() {
                result.complete(HexFormat.of().formatHex(digest.digest()));
            }
        });

        return result;
    }
}
```

Ví dụ sử dụng với `sendAsync`:

```java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> digestFuture = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofPublisher())
        .thenCompose(response ->
                ResponseDigestSubscriber.sha256(
                        response.body(),
                        25L * 1024 * 1024
                ).thenApply(hash -> {
                    // Đã tiêu thụ body cả khi HTTP status không thành công.
                    if (response.statusCode() != 200) {
                        throw new IllegalStateException(
                                "HTTP status " + response.statusCode());
                    }
                    return hash;
                }));
```

Khi `sendAsync` hoàn thành, ứng dụng chỉ mới có `HttpResponse<Publisher<...>>`; **`digestFuture` mới biểu diễn kết quả sau khi subscriber hoàn thành tiêu thụ body**. Trong ví dụ, cả phản hồi lỗi HTTP cũng được subscribe và tiêu thụ (có giới hạn) để tránh bỏ mặc một publisher chưa được xử lý.

**Giới hạn của ví dụ học thuật:** Khi triển khai thật, cần nối cancellation/deadline từ `digestFuture` về subscription và HTTP exchange, xử lý lỗi đồng bộ có thể xảy ra khi gọi `subscribe`, và bảo đảm không ghi hay xử lý chậm trên thread gọi callback. Nếu không cần lập trình Flow/backpressure, `ofInputStream()` thường dễ kiểm soát hơn.

### 8.2. Vì sao không giữ hoặc đọc lại `ByteBuffer` tùy ý?

`ByteBuffer` có các trường `position`, `limit` và có thể là direct/read-only. Không giả định `buffer.array()` luôn hợp lệ; nó có thể ném `UnsupportedOperationException`. `MessageDigest.update(ByteBuffer)` trong ví dụ đọc phần remaining và tiến `position`. Nếu cần giao chunk sang thread khác, phải thiết kế ownership/sao chép/buffer pool rõ ràng; không giữ tham chiếu buffer vô thời hạn với giả định dữ liệu có thể dùng lại như một mảng riêng.

### 8.3. Khi nào nên chọn Publisher?

Chọn khi downstream đã có pipeline Flow, cần phối hợp tốc độ nhận và tiêu thụ, hoặc muốn tự thiết kế subscriber để chuyển dữ liệu qua nhiều giai đoạn. Nếu tích hợp với Reactor, phải dùng adapter phù hợp và hiểu rõ nghĩa cancellation/backpressure; API `Flow.Publisher` của JDK **không mặc nhiên là Reactor `Flux`**.

Một lỗi phổ biến là tạo `HttpResponse<Publisher<...>>` rồi không subscribe, không cancel và không đóng lifecycle. Khi đó body không được tiêu thụ đúng cách và kết nối có thể bị giữ lâu. Nên subscribe/cancel kịp thời, đồng thời chỉ phát hành kết quả nghiệp vụ khi publisher báo `onComplete`.

## 9. So sánh chi phí bộ nhớ, kết thúc và giải phóng tài nguyên

```mermaid
flowchart TD
    A[Biết kiểu và dung lượng response?] --> B{Dữ liệu ngắn và là text?}
    B -->|Có| C[ofString]
    B -->|Không| D{Binary nhỏ, cần xử lý ngẫu nhiên?}
    D -->|Có| E[ofByteArray]
    D -->|Không| F{Chỉ cần lưu file hoàn chỉnh?}
    F -->|Có| G[ofFile + file tạm]
    F -->|Không| H{Chương trình có pipeline Flow?}
    H -->|Có| I[ofPublisher + Subscriber]
    H -->|Không| J[ofInputStream + try-with-resources]
```

| Tiêu chí | String | byte[] | File | InputStream | Publisher |
|---|---|---|---|---|---|
| Giữ toàn bộ body trên heap | Có | Có | Không (ghi file) | Không nếu xử lý tăng dần | Không nếu subscriber xử lý tăng dần |
| `send()` hoàn tất trước khi body đọc xong | Không, theo cách dùng thông thường | Không | Không | **Có thể** | **Có thể** |
| Ai cần quản lý vòng đời tiếp theo? | Caller quản lý kết quả trong heap | Caller quản lý kết quả trong heap | Caller quản lý file và dọn file tạm | Caller **phải đóng stream** | Caller **phải subscribe/cancel** |
| Có thể kiểm soát xử lý theo từng phần? | Không | Không | Không từ caller trong lúc tải | Có, bằng `read()` | Có, bằng `request(n)` |
| Vị trí lỗi đọc body | Thường trong `send`/future | Thường trong `send`/future | Thường trong `send`/future; có thể còn file dở | Có thể xảy ra khi `read` sau `send` | `onError` hoặc future/downstream completion |
| Nguy cơ chính | Heap/charset | Heap và sao chép dữ liệu | Disk quota, file lỗi/partial | Quên close, đọc chặn vô hạn | Quên subscribe/cancel, backpressure sai |

**Một body handler không phải cơ chế retry.** Dù chọn kiểu nào, HTTP client có thể đã gửi request và server đã thực hiện thao tác trước khi tải response thất bại. Khi call có side effect như POST, chỉ retry nếu hợp đồng nghiệp vụ bảo đảm idempotency (ví dụ idempotency key được server hỗ trợ), còn deadline và có chính sách rõ ràng.

## 10. HTTP status, lỗi và timeout theo kiểu body

### 10.1. Handler không tự phân loại 4xx/5xx

Tất cả các factory trên có thể nhận body của response status lỗi. Nếu dùng `ofFile` với URL download mà upstream trả lỗi 500 dưới dạng JSON, file nhận được có thể chứa **JSON báo lỗi**, không phải báo cáo. Nếu dùng `ofPublisher`, việc thấy headers 503 cũng không đủ lý do để bỏ quên publisher.

Một thứ tự xử lý an toàn:

1. Nhận response và **đọc status, headers**.
2. Với handler toàn bộ body, kiểm tra status rồi phân loại lỗi và xử lý dữ liệu đã nhận.
3. Với stream/publisher, vẫn phải **đóng, tiêu thụ có giới hạn hoặc hủy** body trên nhánh status lỗi.
4. Ghi metric `upstream`, endpoint template, status, bytes, latency và loại lỗi — tránh ghi token, cookie hoặc body nhạy cảm.
5. Chỉ retry khi request an toàn, lỗi đủ điều kiện, còn thời gian và cơ chế hủy chưa được kích hoạt.

Với trường hợp cần chọn chính sách theo header/status **trước khi quyết định xử lý body**, bạn có thể viết một `HttpResponse.BodyHandler<T>` tùy biến. Phương thức `BodyHandler.apply(ResponseInfo)` nhận status/headers và trả `BodySubscriber<T>` phù hợp. Đây là hướng mở rộng khi một endpoint có body thành công rất lớn nhưng body lỗi nhỏ, không nhất thiết phải dùng chung một kiểu cho cả hai.

### 10.2. Lỗi từ stream và Publisher có thể đến muộn

- `ofString` / `ofByteArray` / `ofFile`: lỗi nhận body thường xuất hiện khi `send()` đang chờ hoặc làm future `sendAsync()` hoàn thành lỗi.
- `ofInputStream`: `send()` có thể trả thành công; lỗi có thể đến trong `InputStream.read()`. Tránh chỉ catch `IOException` quanh `send()` và bỏ qua đọc stream.
- `ofPublisher`: lỗi có thể đến qua `onError` sau khi đã có `HttpResponse`. Không đánh dấu thành công cho đến khi subscriber kết thúc `onComplete`.

`InterruptedException` khi dùng `send()` là tín hiệu hủy đối với thread đang chờ. Truyền tiếp nếu API cho phép; nếu bắt và chuyển đổi thành exception khác thì khôi phục `Thread.currentThread().interrupt()`. Khi đọc stream hoặc đợi future hoàn thành, có thể còn các điểm chặn/cancellation riêng.

### 10.3. Deadline cho một lần gọi phải gồm cả tiêu thụ body

Giả sử SLA cho download là **10 giây**. Nếu `send(ofInputStream())` trả sau 200 ms nhưng code đọc stream thêm 30 giây thì SLA đã bị vi phạm mặc dù hàm `send()` không timeout.

Bản thiết kế nên kiểm soát ít nhất: **thời gian kết nối**, **thời gian chờ response**, **thời gian đọc body**, **giới hạn tổng tác vụ**, **số attempt retry** và **tổng bytes**. Nếu hết deadline, phải dừng tiêu thụ, đóng `InputStream` hoặc hủy `Subscription`/exchange theo phương thức đã chọn; không tiếp tục retry mà bỏ qua lý do hủy.

## 11. Kiểm thử các tình huống mạng bất thường

Dùng một HTTP test server do ứng dụng kiểm soát (ví dụ `com.sun.net.httpserver.HttpServer` của JDK, WireMock hoặc MockWebServer) để trả các payload xác định và chủ động ngắt/chậm response.

| Kịch bản | Điều cần kiểm chứng |
|---|---|
| 200 text UTF-8 và charset khác UTF-8 | `ofString` giải mã đúng theo charset được chọn; không làm hỏng ký tự. |
| 200 binary chứa byte 0x00 và chuỗi byte không phải UTF-8 | `ofByteArray` giữ nguyên byte; không chuyển thành `String` một cách tùy tiện. |
| 200 file lớn, phản hồi bị cắt giữa chừng | `ofFile` không công bố file dở dang; file tạm được dọn. |
| Server trả 404 JSON cho URL tải file | Không đặt tên file JSON lỗi thành báo cáo thành công. |
| Server gửi headers, dừng nhiều giây rồi mới gửi body | Phân biệt thời điểm `send(ofInputStream/ofPublisher)` trả và thời điểm body hoàn thành. |
| `InputStream` đọc được vài chunk rồi server ngắt socket | Lỗi phát sinh trong `read` được phân loại, stream luôn đóng. |
| Publisher phát nhiều batch nhỏ | `request(1)` là một batch, `onComplete` mới xác nhận xong; không giữ buffer vô hạn. |
| Publisher bị hủy hoặc lỗi giữa dòng | `cancel`/`onError` không bị bỏ qua; không treo future nghiệp vụ. |
| Thiếu hoặc sai `Content-Length`, response vượt giới hạn | Giới hạn dựa trên **byte đã tiêu thụ**, không tin header. |
| 100 request download đồng thời | Đo heap, disk, connection, số response còn mở và p95/p99. |

Đặc biệt với `ofPublisher`, test nên chứng minh subscriber yêu cầu dữ liệu từng batch và chấm dứt đúng cách khi lỗi/hủy; tránh “test” chỉ kiểm tra rằng `sendAsync` trả về headers.

## 12. Bài thực hành

**Bối cảnh:** Một dịch vụ tích hợp cần gọi ba upstream:

- `GET /orders/{id}` trả JSON khoảng 3 KiB.
- `GET /documents/{id}` trả PDF từ vài KiB đến vài trăm MiB.
- `GET /events` trả các phần dữ liệu liên tục, chưa biết khi nào kết thúc.

**Yêu cầu:** Không giữ file lớn trong heap, không để file partial xuất hiện như kết quả hợp lệ, không làm cạn connection pool, có giới hạn dữ liệu và deadline; ghi nhận rõ HTTP 429/503, timeout và lỗi I/O.

**Nhiệm vụ:**

1. Chọn `BodyHandler` cho mỗi upstream và giải thích lý do theo **kích thước, mô hình xử lý và lifecycle**.
2. Viết download PDF an toàn bằng file tạm; chỉ chuyển sang đường dẫn chính thức khi status hợp lệ và download đã hoàn tất.
3. Viết phiên bản `ofInputStream` tính hash tăng dần, giới hạn tối đa 20 MiB và đóng stream trên tất cả đường đi.
4. Viết `Subscriber` yêu cầu mỗi lần một batch từ `ofPublisher`, tính số byte và phản ứng đúng với `onError`/`onComplete`/`cancel`.
5. Dùng server local gửi response chậm, bị cắt giữa chừng, 503 JSON, body lớn và body rỗng; quan sát heap, số request đang mở, thời gian đến headers và thời gian đến **khi toàn bộ body hoàn tất**.

**Tiêu chí đạt:** Giữ đúng kiểu dữ liệu; không parse nhầm status lỗi; file tạm được dọn; stream được đóng; publisher không bị bỏ quên; kiểm thử chứng minh xử lý cancellation, giới hạn kích thước, deadline và lỗi mạng.

## 13. Tổng kết

- `ofString`: dễ dùng cho text/JSON **nhỏ**, chú ý charset và kích thước heap.
- `ofByteArray`: giữ nguyên bytes cho payload binary **nhỏ**, vẫn đưa toàn bộ body vào heap.
- `ofFile`: ghi dữ liệu xuống đĩa, thích hợp download lớn; phải xử lý status, file tạm và cleanup.
- `ofInputStream`: đọc tuần tự theo nhu cầu; **đóng stream** và giới hạn thời gian/kích thước.
- `ofPublisher`: cho phép pipeline bất đồng bộ và backpressure; **subscribe/cancel**, xử lý `onError` và chỉ xác nhận hoàn tất khi `onComplete`.

**Câu hỏi tự kiểm tra:** Vì sao `send(ofInputStream())` trả về không bảo đảm body đã tải xong? Nếu `ofFile()` được gọi cho URL trả HTTP 404, file trên đĩa có thể chứa gì? Vì sao `request(1)` của `Flow.Subscription` không có nghĩa “đọc một byte”? Những câu trả lời này quyết định khả năng vận hành an toàn của HTTP client khi mạng và upstream không ổn định.
