# BodySubscriber và xử lý body theo từng phần trong JDK HttpClient

Khi tích hợp dịch vụ bằng HTTP, nhiều ví dụ dùng **HttpResponse.BodyHandlers.ofString()** để nhận toàn bộ phản hồi dưới dạng chuỗi. Cách này dễ hiểu với JSON nhỏ, nhưng không phù hợp khi response là tệp vài gigabyte, luồng sự kiện kéo dài, dữ liệu đến chậm hoặc cần dừng đọc sau khi vượt giới hạn kích thước. **JDK HttpClient** hỗ trợ xử lý body theo từng phần thông qua **BodyHandler**, **BodySubscriber**, **Flow.Publisher**, **InputStream** và các bộ xử lý ghi tệp.

Bài học thuộc chương **JDK HttpClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong bối cảnh xây HTTP client đáng tin cậy cho ứng dụng tích hợp, hiểu cách đọc response body giúp xử lý đúng URI, header, status, timeout, lỗi mạng, retry và quản lý kết nối. Đặc biệt, một **HTTP response đã có status và header không đồng nghĩa body đã được tải xong**. Nếu mã nguồn bỏ qua quá trình đọc hoặc quên đóng luồng, request có thể giữ kết nối và tài nguyên lâu hơn dự kiến.

Sau bài học, bạn có thể:

- Phân biệt **BodyHandler&lt;T&gt;**, **BodySubscriber&lt;T&gt;**, **BodyPublisher** và **Flow.Subscriber**.
- Giải thích vòng đời **onSubscribe → onNext → onComplete/onError**, ý nghĩa **request(n)** và **cancel()**.
- Chọn giữa **ofString**, **ofByteArray**, **ofInputStream**, **ofFile**, **ofLines** và **ofPublisher** theo kích thước và cách tiêu thụ response.
- Tự viết **BodySubscriber** để xử lý byte theo từng nhóm, tính checksum hoặc đặt giới hạn dữ liệu mà không giữ toàn bộ body trong RAM.
- Phân biệt điểm hoàn tất **header**, **đối tượng body** và **toàn bộ luồng dữ liệu**; xử lý lỗi trong lúc đọc, hủy và cleanup.
- Kiểm thử body bị cắt, body quá lớn, backpressure, UTF-8 bị chia giữa các buffer và kết nối chậm.

## 1. Bức tranh tổng thể: header đến trước, body đến sau

Một HTTP response có ít nhất hai phần cần được xử lý:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 104857600

<100 MiB dữ liệu nhị phân có thể đến trong nhiều đợt>
~~~

**HttpClient** đọc trạng thái, header rồi sử dụng một **BodyHandler** để tạo **BodySubscriber** cho body. HTTP transport sau đó chuyển các byte nhận được vào subscriber. Tùy loại subscriber, giá trị body cuối cùng có thể là toàn bộ chuỗi, một đường dẫn tệp, một InputStream, một Publisher hoặc giá trị do ứng dụng tự tính.

~~~mermaid
flowchart TD
    A["HttpClient gửi request"] --> B["Nhận status + headers"]
    B --> C["BodyHandler<T>.apply(ResponseInfo)"]
    C --> D["Tạo BodySubscriber<T>"]
    D --> E["onSubscribe(subscription)"]
    E --> F["request(n): yêu cầu n nhóm dữ liệu"]
    F --> G["onNext(List<ByteBuffer>)"]
    G --> H{"Còn dữ liệu?"}
    H -->|Có| F
    H -->|Hoàn tất| I["onComplete()"]
    G -->|Lỗi mạng/đọc| J["onError(Throwable)"]
    I --> K["CompletionStage<T> từ getBody()"]
    J --> K
~~~

Sơ đồ thể hiện đường đi điển hình khi body được tiêu thụ đầy đủ. Một số subscriber như **ofInputStream** hoặc **ofPublisher** cung cấp **đối tượng để tiếp tục đọc** ngay khi có thể, trước khi toàn bộ byte của body được tải xong; khi đó **getBody() có thể hoàn tất sớm**, còn quá trình đọc/nhận dữ liệu vẫn tiếp diễn sau đó.

### 1.1. Các kiểu quan trọng

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| **HttpResponse.BodyHandler&lt;T&gt;** | Chọn cách xử lý response body dựa trên **ResponseInfo** gồm status, headers và HTTP version. | Được gọi sau khi nhận header, trước khi tiêu thụ toàn body. |
| **HttpResponse.BodySubscriber&lt;T&gt;** | Nhận dữ liệu body theo tín hiệu **Flow.Subscriber&lt;List&lt;ByteBuffer&gt;&gt;** và cung cấp **CompletionStage&lt;T&gt;** qua **getBody()**. | Là nơi xử lý dữ liệu, lỗi và completion. |
| **HttpResponse.BodyHandlers** | Các factory tạo BodyHandler thông dụng. | Ví dụ **ofString**, **ofByteArray**, **ofInputStream**, **ofPublisher**. |
| **HttpResponse.BodySubscribers** | Các factory tạo BodySubscriber và adapter. | Ví dụ **ofString**, **ofByteArray**, **discarding**, **mapping**, **buffering**. |
| **HttpRequest.BodyPublisher** | Cấp byte **gửi đi** trong request. | Chiều **outbound**, không phải nơi nhận response. |
| **Flow.Subscription** | Liên kết giữa nguồn phát và bên nhận; hỗ trợ **request(n)** và **cancel()**. | Là cơ chế điều phối nhu cầu dữ liệu, không phải số byte TCP cố định. |
| **ByteBuffer** | Một vùng byte đang được trình cho subscriber đọc. | Dùng **remaining()**, **position**, **limit** đúng cách; không mặc định có backing array. |

Phân biệt rõ **BodyPublisher ở phía request** và **BodySubscriber ở phía response**: một bên phát byte để gửi, một bên nhận byte để xử lý. Cả hai cùng dùng ý tưởng publisher/subscriber của **java.util.concurrent.Flow**, nhưng hoạt động ở hai hướng khác nhau.

## 2. Vòng đời của BodySubscriber

Về mặt API, **BodySubscriber&lt;T&gt;** mở rộng **Flow.Subscriber&lt;List&lt;ByteBuffer&gt;&gt;** và định nghĩa:

~~~java
CompletionStage<T> getBody();
~~~

Các callback theo giao thức Flow gồm:

1. **onSubscribe(Flow.Subscription s)**: nhận subscription; subscriber phải yêu cầu dữ liệu qua **s.request(n)** hoặc hủy bằng **s.cancel()**.
2. **onNext(List&lt;ByteBuffer&gt; buffers)**: một lần phát dữ liệu chứa **một danh sách ByteBuffer**; có thể gồm nhiều buffer.
3. **onComplete()**: nguồn phát đã kết thúc bình thường.
4. **onError(Throwable error)**: nguồn phát thất bại; đây là tín hiệu kết thúc lỗi thay vì onComplete.

Chỉ một trong hai **onComplete** hoặc **onError** kết thúc dòng tín hiệu theo hợp đồng Flow. Subscriber cần đưa trạng thái này vào **CompletionStage&lt;T&gt;** mà **getBody()** trả về. Với một subscriber tự viết, **không hoàn tất future** khi mọi byte đã xử lý xong sẽ làm caller chờ vô hạn hoặc bị timeout dù transport có thể đã hoàn tất.

### 2.1. request(n) yêu cầu số *lần phát*, không phải số byte

Giả sử publisher phát:

~~~text
onNext([ByteBuffer 4 KiB, ByteBuffer 8 KiB])
onNext([ByteBuffer 1 KiB])
onNext([ByteBuffer 16 KiB, ByteBuffer 16 KiB])
onComplete()
~~~

**request(1)** cho phép nhận **một onNext chứa List&lt;ByteBuffer&gt;**, không phải chỉ một byte, một HTTP/1.1 chunk hay một JSON record. Số ByteBuffer và kích thước của mỗi buffer là chi tiết transport/implementation, có thể thay đổi theo mạng, giao thức và các lớp trung gian.

Vì vậy, khi tính dung lượng, hãy cộng **buffer.remaining()** của tất cả buffer trong danh sách. Khi cần xử lý một đối tượng nghiệp vụ, hãy **tự thực hiện framing ở tầng ứng dụng**, chẳng hạn tách dòng NDJSON, phân tích JSON streaming hoặc xác định kích thước bản ghi.

### 2.2. Backpressure có phạm vi gì?

~~~mermaid
sequenceDiagram
    participant T as HTTP transport
    participant S as BodySubscriber
    participant A as Logic xử lý
    T->>S: onSubscribe(subscription)
    S->>T: request(1)
    T->>S: onNext(List<ByteBuffer>)
    S->>A: Xử lý nhóm byte hiện tại
    A-->>S: Hoàn tất
    S->>T: request(1)
    T->>S: onNext(List<ByteBuffer>)
    S->>A: Xử lý tiếp
    T->>S: onComplete()
~~~

Nhịp **request(1) sau khi xử lý xong mỗi onNext** có thể giới hạn lượng tín hiệu mà subscriber chủ động yêu cầu. Nhưng đây **không phải** giới hạn tổng số byte của response, số kết nối HTTP, kích thước mọi buffer nội bộ, hay cam kết server sẽ ngừng gửi tức thì. Transport, TCP/HTTP/2 flow control và các bộ đệm trung gian vẫn ảnh hưởng tới lượng dữ liệu đã nhận.

Không giữ callback **onNext** quá lâu bằng cách gọi API blocking, ngủ thread hoặc chạy xử lý CPU nặng trực tiếp nếu nó có thể làm nghẽn luồng I/O của HTTP client. Nếu cần công việc tốn thời gian, chuyển sang executor có giới hạn, đồng thời xây cơ chế giữ quyền sở hữu/copy buffer và chỉ yêu cầu phần tiếp theo khi đã có sức chứa.

## 3. Chọn BodyHandler theo nhu cầu

**HttpResponse.BodyHandlers** cung cấp các kiểu nhận dữ liệu khác nhau. Việc chọn handler ảnh hưởng trực tiếp đến RAM, thời điểm hoàn tất và trách nhiệm giải phóng tài nguyên.

| Handler | Giá trị body trả về | Cách tiêu thụ | Phù hợp |
| --- | --- | --- | --- |
| **ofString() / ofString(charset)** | **String** | Tích lũy và giải mã toàn body trước khi có chuỗi cuối. | Text/JSON nhỏ, đã giới hạn kích thước. |
| **ofByteArray()** | **byte[]** | Tích lũy toàn body vào bộ nhớ. | Payload nhị phân nhỏ, cần toàn bộ byte. |
| **ofFile(path)** | **Path** | Ghi byte nhận được xuống tệp. | Tải file lớn hơn RAM, cần quản lý tệp tạm và dung lượng đĩa. |
| **ofInputStream()** | **InputStream** | Caller chủ động đọc dần bằng API blocking. | Ứng dụng imperative, sao chép/tải/giải mã theo luồng. |
| **ofLines()** | **Stream&lt;String&gt;** | Caller đọc từng dòng; cần đóng stream. | Plain text/NDJSON khi dấu xuống dòng thật sự phân tách record. |
| **ofPublisher()** | **Flow.Publisher&lt;List&lt;ByteBuffer&gt;&gt;** | Subscriber riêng yêu cầu dữ liệu và xử lý tín hiệu. | Streaming có điều khiển demand, tích hợp pipeline Flow. |
| **discarding()** | **Void** | Đọc rồi bỏ body, không giữ dữ liệu cuối. | Khi không cần nội dung; cần cân nhắc body lỗi quá lớn. |

**ofString** và **ofByteArray** đơn giản, nhưng nếu upstream trả body bất thường lớn, toàn bộ dữ liệu có thể chiếm nhiều RAM. **ofFile** hoặc **ofInputStream** giảm nhu cầu giữ toàn body trong RAM, nhưng **không tự đặt giới hạn byte, thời gian hay dung lượng đĩa**. **ofPublisher** cho phép điều phối tín hiệu theo nhu cầu, nhưng cần subscriber được viết đúng vòng đời.

### 3.1. Cùng một request, nhiều chiến lược body

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.Flow;
import java.nio.ByteBuffer;
import java.util.List;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/exports/42"))
        .timeout(Duration.ofSeconds(30))
        .GET()
        .build();

HttpResponse<String> text = client.send(
        request, HttpResponse.BodyHandlers.ofString());

HttpResponse<Path> file = client.send(
        request, HttpResponse.BodyHandlers.ofFile(
                Path.of("download.tmp")));

HttpResponse<Flow.Publisher<List<ByteBuffer>>> streamed =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());
~~~

Đây là **ba request độc lập** nếu chạy lần lượt; không sử dụng cùng một response đã nhận để đổi handler sau đó. Đường dẫn **download.tmp** chỉ minh họa; trong ứng dụng thật cần chuẩn bị tệp tạm phù hợp, xác minh status/checksum, giới hạn dung lượng và chuyển tệp vào vị trí chính thức khi thành công.

## 4. BodyHandlers.ofInputStream(): đọc dần theo lối imperative

**ofInputStream()** trả một **HttpResponse&lt;InputStream&gt;**. Người gọi nhận được đối tượng stream khi có thể bắt đầu đọc, trong khi body có thể vẫn đang được tải. **Đọc stream là thao tác có thể blocking**: lệnh **read()** có thể chờ mạng để nhận thêm byte.

Ví dụ sao chép response lớn với **giới hạn byte**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class StreamCopier {
    public static long copyWithLimit(
            InputStream in, OutputStream out, long maxBytes)
            throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be >= 0");
        }

        byte[] buffer = new byte[16 * 1024];
        long total = 0;
        int count;
        while ((count = in.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Response exceeds byte limit");
            }
            out.write(buffer, 0, count);
            total += count;
        }
        return total;
    }

    public static long download(HttpClient client,
                                HttpRequest request,
                                OutputStream output)
            throws IOException, InterruptedException {

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Đảm bảo đóng stream kể cả khi status khác 2xx.
        try (InputStream input = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: " + response.statusCode());
            }
            return copyWithLimit(input, output, 50L * 1024 * 1024);
        }
    }
}
~~~

**OutputStream** trong ví dụ do caller sở hữu; phương thức **download** không tự đóng nó. Caller cần dùng try-with-resources ở nơi quản lý tệp hoặc kết nối đích. Nếu code ghi file và gặp lỗi giữa chừng, **không giữ tệp dở dang như bản tải thành công**; thường nên ghi vào tệp tạm và chỉ đổi tên/commit sau khi đã đọc đủ và xác minh.

Điểm quan trọng:

- **response.statusCode()** có thể có trước khi **read()** hết body. Lỗi mạng khi tải dở có thể xuất hiện tại một lần **read()**, dù status đầu là **200 OK**.
- **Content-Length** có thể giúp kiểm tra sớm nếu lớn hơn mức cho phép, nhưng không thay thế đếm số byte thực tế. Response có thể không có Content-Length hoặc đi qua lớp giải mã/nén.
- **Đóng InputStream** là trách nhiệm của người gọi. Nếu không đọc hết và không đóng, HTTP client có thể chưa được giải phóng tài nguyên của exchange.
- Hủy khi đang đọc giúp giảm tiêu thụ tài nguyên phía client; **không chứng minh server đã hủy nghiệp vụ**.
- Ví dụ kiểm tra status sau khi nhận stream và đóng stream khi gặp lỗi; đối với API trả body lỗi có thông tin quan trọng, nên chọn một chiến lược đọc **error body có giới hạn** thay vì bỏ qua tất cả.

### 4.1. Dùng ofLines() cho nội dung phân tách theo dòng

Với NDJSON hoặc văn bản có dấu xuống dòng mang ý nghĩa record:

~~~java
import java.net.http.HttpResponse;
import java.util.stream.Stream;

HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "HTTP " + response.statusCode());
    }
    lines.forEach(line -> {
        // Một dòng văn bản đã giải mã; xử lý theo hợp đồng NDJSON.
        processLine(line);
    });
}
~~~

Trong ví dụ **client**, **request** và **processLine** được cung cấp bởi ứng dụng. **Stream&lt;String&gt;** phải được đóng; với luồng rất dài, các terminal operation như **collect(toList())** sẽ tích lũy dữ liệu, còn **forEach** có thể chạy lâu hoặc không kết thúc với stream vô hạn.

**Dòng văn bản khác HTTP chunk và khác ByteBuffer**: nhiều byte buffer có thể tạo thành một dòng, hoặc một buffer có thể chứa nhiều dòng. **ofLines** giúp tách dòng đúng theo cơ chế decoding của thư viện, nhưng ứng dụng vẫn cần giới hạn độ dài của **một dòng**, số dòng và kích thước bản ghi nếu nguồn không đáng tin.

## 5. BodyHandlers.ofPublisher(): nhận từng nhóm ByteBuffer theo Flow

Với **ofPublisher()**, body là một **Flow.Publisher&lt;List&lt;ByteBuffer&gt;&gt;**. Người gọi cần đăng ký **Flow.Subscriber** để dữ liệu bắt đầu được yêu cầu và tiêu thụ.

~~~java
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.Flow;

HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
// publisher cần được subscribe để nhận/tiêu thụ body.
~~~

Giá trị **HttpResponse** và **publisher** có thể có trước khi toàn bộ body về đến client. Nếu không subscribe hoặc không hủy nguồn hợp lệ, exchange có thể tiếp tục giữ các tài nguyên liên quan. Hãy coi publisher response là **nguồn tiêu thụ một lần**, không dùng như một danh sách byte có thể đọc lại vô hạn.

### 5.1. Ví dụ đếm byte có demand

~~~java
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Flow;

CompletableFuture<Long> byteCount = new CompletableFuture<>();

publisher.subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
    private Flow.Subscription subscription;
    private long total;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        s.request(1); // Yêu cầu một List<ByteBuffer>.
    }

    @Override
    public void onNext(List<ByteBuffer> buffers) {
        try {
            for (ByteBuffer buffer : buffers) {
                total = Math.addExact(total, buffer.remaining());
            }
            subscription.request(1);
        } catch (RuntimeException ex) {
            subscription.cancel();
            byteCount.completeExceptionally(ex);
        }
    }

    @Override
    public void onError(Throwable error) {
        byteCount.completeExceptionally(error);
    }

    @Override
    public void onComplete() {
        byteCount.complete(total);
    }
});

// Chỉ chờ ở luồng ứng dụng được phép blocking; không dùng trên event loop.
long bytesReceived = byteCount.join();
~~~

Đoạn này không giữ toàn bộ dữ liệu trong bộ nhớ: nó chỉ ghi nhận tổng số byte theo từng đợt. Tuy nhiên, nó chưa tự giới hạn số byte được phép đọc. Có thể kết hợp kiểm tra ngưỡng và **subscription.cancel()** khi vượt ngưỡng, như ví dụ BodySubscriber ở phần tiếp theo.

**Không giả định một onNext luôn chỉ chứa một ByteBuffer**. Dùng **remaining()**, không dùng **capacity()** hay **limit()** đơn lẻ để tính số byte còn đọc. Một ByteBuffer có thể có **position** khác 0 và có thể là buffer trực tiếp (direct buffer) không có mảng byte truy cập bằng **array()**.

### 5.2. Publisher không tự giải quyết mọi vấn đề hiệu năng

Body Publisher hỗ trợ giao thức demand, nhưng:

- Một request response lớn vẫn cần **giới hạn tổng byte**, **deadline**, **giới hạn số request đang bay** và giới hạn tài nguyên downstream.
- **onNext** chạy trên luồng do implementation điều phối; không nên thực hiện xử lý blocking kéo dài hoặc gọi **Thread.sleep** trong callback.
- Nếu cần xử lý bất đồng bộ mỗi nhóm byte, phải tổ chức hàng đợi/executor có giới hạn, **copy dữ liệu khi cần giữ sau callback**, và chỉ request thêm khi downstream còn sức chứa.
- **request(Long.MAX_VALUE)** tuy đơn giản nhưng có thể cho phép nguồn phát nhanh hơn năng lực xử lý của subscriber; vẫn phải xét khả năng buffer của toàn hệ thống.
- Nếu pipeline dùng nhiều thư viện khác nhau, phải đảm bảo **cancel** và **onError** được truyền tới nơi phù hợp, không nuốt exception làm future treo.

## 6. Viết BodySubscriber tùy chỉnh để tính SHA-256 và giới hạn dung lượng

**BodySubscriber** hữu ích khi ứng dụng muốn **xử lý byte ngay lúc đến** mà không cần trả ra một byte[] đầy đủ. Ví dụ: kiểm tra checksum của file download, tính số byte, xác thực định dạng streaming hoặc gửi dữ liệu qua một bước xử lý riêng.

Một implementation tối thiểu cần:

1. Cung cấp **CompletionStage&lt;T&gt;** từ **getBody()**.
2. Nhận subscription, phát demand hợp lệ.
3. Đọc dữ liệu trong từng **onNext(List&lt;ByteBuffer&gt;)**.
4. Kết thúc future khi nhận **onComplete** hoặc **onError**.
5. Khi ứng dụng tự phát hiện lỗi, **cancel subscription** và hoàn tất future ở trạng thái lỗi.

### 6.1. Mã nguồn BodySubscriber không giữ toàn bộ response

Ví dụ dưới đây tính **SHA-256 của các byte body nhận được**, đồng thời từ chối response vượt **maxBytes**. Mỗi request sử dụng một **instance mới**, nên không chia sẻ mutable state giữa nhiều HTTP exchange.

~~~java
import java.io.IOException;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Flow;

public final class Sha256BodySubscriber
        implements HttpResponse.BodySubscriber<byte[]> {

    private final CompletableFuture<byte[]> body = new CompletableFuture<>();
    private final MessageDigest digest;
    private final long maxBytes;

    private Flow.Subscription subscription;
    private long received;

    public Sha256BodySubscriber(long maxBytes) {
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be >= 0");
        }
        this.maxBytes = maxBytes;
        try {
            this.digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    @Override
    public CompletionStage<byte[]> getBody() {
        return body;
    }

    @Override
    public void onSubscribe(Flow.Subscription s) {
        this.subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(List<ByteBuffer> buffers) {
        try {
            for (ByteBuffer buffer : buffers) {
                int nextBytes = buffer.remaining();

                // Tránh cả vượt giới hạn lẫn overflow phép cộng.
                if (nextBytes > maxBytes - received) {
                    throw new IOException("Response body too large");
                }

                received += nextBytes;
                digest.update(buffer);
                // update(ByteBuffer) tiêu thụ từ position tới limit.
            }

            subscription.request(1);
        } catch (Exception ex) {
            subscription.cancel();
            body.completeExceptionally(ex);
        }
    }

    @Override
    public void onError(Throwable error) {
        body.completeExceptionally(error);
    }

    @Override
    public void onComplete() {
        body.complete(digest.digest());
    }
}
~~~

**Điểm cần đọc kỹ:**

- **MessageDigest.update(ByteBuffer)** tiêu thụ các byte còn lại trong buffer và dịch **position** tới **limit**. Không dùng lại buffer sau khi đã xử lý mà không có lý do rõ ràng.
- Trong mã ví dụ, việc xử lý mỗi nhóm byte là đồng bộ, ngắn và chỉ giữ một đối tượng digest. Nếu tính toán dài hoặc ghi tới thiết bị chậm, cần một kiến trúc có executor/queue giới hạn thay vì khóa callback lâu.
- Kiểm tra **nextBytes > maxBytes - received** ngăn response vượt ngưỡng, đồng thời tránh overflow khi cộng các số lớn.
- Khi phát hiện lỗi, gọi **cancel()**, đồng thời **completeExceptionally()** để caller nhận được thất bại. Không chỉ cancel mà bỏ quên future.
- **onError** có thể xuất hiện khi kết nối bị reset, body thiếu hoặc transport phát hiện lỗi; **onComplete** chỉ biểu diễn kết thúc bình thường tại tầng subscriber.
- SHA-256 ở đây được tính trên **dữ liệu body mà HTTP client chuyển cho subscriber** sau khi xử lý framing giao thức. Nếu server sử dụng **Content-Encoding** như gzip, cần xác định rõ checksum mong đợi là của bytes được content-encode hay của dữ liệu sau giải nén; không tự giả định hai giá trị giống nhau.

### 6.2. Dùng BodyHandler để tạo một subscriber cho mỗi response

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HexFormat;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/files/42"))
        .timeout(Duration.ofSeconds(30))
        .GET()
        .build();

long maxBytes = 50L * 1024 * 1024; // 50 MiB.

HttpResponse.BodyHandler<byte[]> sha256Handler =
        info -> new Sha256BodySubscriber(maxBytes);

HttpResponse<byte[]> response = client.send(request, sha256Handler);

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Upstream HTTP " + response.statusCode());
}

String digestHex = HexFormat.of().formatHex(response.body());
System.out.println(digestHex);
~~~

**HexFormat** có trong các JDK hiện đại như Java 17+; đoạn minh họa phù hợp Java 21. **sha256Handler** nhận **ResponseInfo** nhưng chưa dùng status/header; mỗi lần được gọi nó tạo một instance subscriber độc lập. Trong ví dụ, **client.send** với subscriber custom trả khi kết quả byte[] từ future đã được hoàn tất, tức sau khi toàn bộ body được tiêu thụ hoặc thất bại.

Nếu cần từ chối body lỗi lớn ngay khi nhận header, **BodyHandler** có thể kiểm tra **ResponseInfo.statusCode()**, **headers()** và quyết định một subscriber khác. Điều này cho phép **từ chối/giới hạn response sớm** mà không đợi parse toàn bộ body. Tuy nhiên, **Content-Length có thể thiếu, sai hoặc mô tả dạng byte khác dữ liệu sau giải nén**; phải tiếp tục đếm byte thực nhận.

### 6.3. Phân biệt mapping với streaming thật

JDK có thể ánh xạ kết quả của một BodySubscriber sang giá trị khác:

~~~java
HttpResponse.BodyHandler<Integer> lengthHandler = info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofByteArray(),
                bytes -> bytes.length);
~~~

Đoạn này trả **độ dài byte[]**, nhưng **không stream tiết kiệm bộ nhớ**, vì **ofByteArray()** vẫn gom toàn bộ response body trước khi hàm mapping được chạy. Nếu mục tiêu là giới hạn bộ nhớ hoặc xử lý từng phần, phải chọn **BodySubscriber** có cách tiêu thụ phù hợp ngay từ đầu, như **Sha256BodySubscriber** ở trên.

## 7. Chọn handler theo status và header với ResponseInfo

**HttpResponse.BodyHandler&lt;T&gt;** là một hàm nhận **HttpResponse.ResponseInfo**. Trước khi body được tiêu thụ, nó có thể đọc:

- **statusCode()**: 200, 206, 404, 429, 500, v.v.
- **headers()**: Content-Type, Content-Length, Content-Encoding, Retry-After, ETag, Content-Range...
- **version()**: phiên bản HTTP của response.

Ví dụ: không tải một body lỗi không cần thiết vào RAM, chỉ giữ nội dung thành công:

~~~java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse.BodyHandler<String> handler = info -> {
    if (info.statusCode() >= 400) {
        // Đọc rồi bỏ body, trả một giá trị cố định thay cho nội dung.
        return HttpResponse.BodySubscribers.replacing("");
    }
    return HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8);
};

HttpResponse<String> response = client.send(request, handler);

if (response.statusCode() >= 400) {
    throw new IllegalStateException(
            "HTTP " + response.statusCode());
}
~~~

**replacing("")** trả một subscriber không tích lũy toàn body theo kiểu String; body HTTP vẫn cần được transport xử lý/tiêu thụ phù hợp. Với một error body cực lớn hoặc peer gửi mãi không hết, **việc bỏ dữ liệu không thay thế deadline và giới hạn tài nguyên**. Nếu cần đọc error body cho chẩn đoán, có thể thiết kế subscriber chỉ giữ tối đa một số byte cho phép rồi hủy hoặc chuyển sang xử lý stream.

**Lưu ý phân loại lỗi:** JDK HttpClient không tự biến HTTP 4xx/5xx thành exception. Status **200** cũng không chứng minh nội dung đã đúng chuẩn JSON hoặc đầy đủ; phần body có thể phát sinh lỗi ở giai đoạn tiêu thụ. Khi nhận **206 Partial Content**, caller cần kiểm tra **Content-Range**, ETag và yêu cầu Range của mình, không coi đó là bản tải toàn vẹn nếu nghiệp vụ cần đầy đủ.

### 7.1. Content-Type và charset

Nếu response là text, các byte UTF-8 của một ký tự có thể bị chia qua **nhiều ByteBuffer**. Ví dụ ký tự **ế** sử dụng nhiều byte UTF-8; có thể byte đầu nằm cuối buffer trước và các byte còn lại ở buffer tiếp. Vì vậy, cách sau **không an toàn cho văn bản Unicode bất kỳ**:

~~~java
// KHÔNG đủ an toàn: các byte UTF-8 có thể bị tách giữa buffers.
String chunk = StandardCharsets.UTF_8.decode(buffer).toString();
~~~

Một decoder không giữ trạng thái giữa các lần gọi có thể tạo ký tự thay thế khi gặp byte sequence chưa đủ. Khi parse text theo từng phần, cần **CharsetDecoder** duy trì trạng thái qua các buffer, xử lý **underflow/overflow** và flush khi kết thúc, hoặc dùng **ofLines()**, **ofInputStream() + InputStreamReader** hoặc một streaming JSON/text parser có hỗ trợ chunk boundary.

Tương tự, không được dùng ranh giới **List&lt;ByteBuffer&gt;** để suy ra ranh giới JSON object, XML element hoặc NDJSON line.

## 8. Tính toàn vẹn và kích thước response

Đọc body theo từng phần cho phép kiểm tra kích thước và checksum tiến dần, nhưng phải hiểu giới hạn của những tín hiệu HTTP:

| Tín hiệu | Công dụng | Không bảo đảm |
| --- | --- | --- |
| **Content-Length** | Cho biết độ dài HTTP message content được khai báo. | Không chứng minh mọi byte đã đến hoặc dữ liệu đúng nghiệp vụ; có thể không hiện diện. |
| **Content-Encoding** | Cho biết content coding như gzip/br. | Không chỉ rõ client có tự giải nén hay chưa; cần kiểm tra implementation. |
| **ETag** | Validator của representation theo server. | Không mặc nhiên là SHA-256 của body; không dùng như checksum tùy tiện. |
| **Digest/Content-Digest theo hợp đồng** | Có thể hỗ trợ đối chiếu tính toàn vẹn khi được xác thực đúng. | Không tự cấp tính xác thực nguồn nếu không có ràng buộc tin cậy. |
| **206 + Content-Range** | Biểu diễn một đoạn của tài nguyên. | Không phải toàn bộ tệp nếu thiếu các đoạn khác. |
| **Kết thúc onComplete** | HTTP client coi body stream đã hoàn tất bình thường. | Không xác nhận JSON đúng schema hoặc dữ liệu khớp yêu cầu nghiệp vụ. |

Khi cần tải tệp an toàn:

1. Xác định endpoint, scheme/host và redirect policy trước khi kết nối.
2. Kiểm tra status, **Content-Type** và kích thước được khai báo khi có.
3. Đặt **giới hạn byte thực nhận**; với tệp, kiểm soát quota/space trên đĩa.
4. Tính checksum khi có hợp đồng xác thực dữ liệu; đảm bảo checksum trên đúng dạng byte mà hai bên thống nhất.
5. Chỉ commit tệp sau khi stream hoàn tất, checksum hợp lệ và các kiểm tra nghiệp vụ thành công.
6. Cleanup tệp tạm/stream khi timeout, cancel, HTTP error hoặc validation fail.

Một số thư viện hoặc transport có thể thực hiện **transparent decompression** theo cấu hình. Nếu dữ liệu nén khi truyền nhưng được giải nén trước khi ứng dụng xử lý, kích thước mà ứng dụng tiêu thụ **có thể lớn hơn nhiều Content-Length của response**. Bảo vệ trước payload nén có tỉ lệ phình lớn bằng giới hạn dữ liệu **sau giải nén** khi xử lý tầng đó.

## 9. BodySubscriber, timeout và quản lý kết nối

Body streaming kéo dài vòng đời request và tài nguyên HTTP:

~~~text
Nhận headers  ──>  Nhận byte 1  ──>  Nhận byte N  ──>  onComplete
      |                  |                  |
  status sẵn sàng   Ứng dụng xử lý    Kết nối còn được dùng
~~~

Nếu caller chỉ đọc status rồi bỏ stream, network exchange có thể vẫn còn dữ liệu chưa tiêu thụ. Khi đó connection có thể không được tái sử dụng kịp thời, pending requests tăng, thời gian chờ pool hoặc socket tăng và hệ thống trông như bị thiếu connection dù response đã mang status 200.

### 9.1. Các mốc hoàn tất phải được phân biệt

| Mốc | Điều đã xảy ra | Điều còn có thể xảy ra |
| --- | --- | --- |
| **Nhận status/header** | Biết HTTP code, metadata. | Body còn rất lớn hoặc chưa đến byte nào. |
| **getBody() hoàn tất với InputStream/Publisher** | Caller có handle để đọc. | Dữ liệu có thể vẫn đang truyền, lỗi có thể xuất hiện khi tiêu thụ. |
| **onComplete() của subscriber streaming** | Nguồn HTTP kết thúc bình thường. | Ứng dụng còn cần parse/checksum/commit nghiệp vụ. |
| **onError() hoặc cancel()** | Tiêu thụ body kết thúc bất thường hoặc bị hủy. | Server có thể vẫn đang xử lý; kết nối chưa chắc tái sử dụng được. |

**HttpRequest.Builder.timeout(...)** có phạm vi thực tế phụ thuộc JDK HttpClient và loại body handler; không nên suy rằng nó luôn giới hạn **tất cả thời gian caller đọc InputStream sau khi response đã trả về**. Với streaming kéo dài, cần thêm **deadline cấp ứng dụng**, giám sát tốc độ/tiến độ và cơ chế hủy khi không còn cần dữ liệu.

### 9.2. Hủy request bất đồng bộ

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> call =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

// Khi caller không còn cần request:
boolean cancelled = call.cancel(true);
~~~

**cancel(true)** yêu cầu hủy future/exchange tương ứng trong JDK HttpClient implementation. Việc hủy có thể bất đồng bộ; không nên coi nó là bằng chứng server đã dừng xử lý hoặc rollback một POST. Với **ofInputStream**, phải quản lý **đóng stream**; với **ofPublisher**, phải quản lý **Subscription.cancel()**; chỉ hủy future đã hoàn tất với một streaming handle có thể không còn tác dụng lên phần đọc đang diễn ra.

Đối với request có tác dụng phụ và client thấy lỗi giữa chừng, cần xét **idempotency key** hoặc tra cứu trạng thái trước khi retry. BodySubscriber chỉ giải quyết **cách nhận body**, không cấp quyền phát lại thao tác ghi.

### 9.3. Khi downstream chậm

Nếu ứng dụng đọc body từ mạng rồi ghi sang kho lưu trữ chậm:

- **ofInputStream** có thể blocking khi đọc/ghi; chạy trong executor hoặc virtual thread phù hợp nếu áp dụng mô hình imperative.
- **ofPublisher** có thể yêu cầu dữ liệu theo demand, nhưng callback không nên thực hiện I/O blocking không giới hạn. Cần queue bounded, giới hạn concurrency, copy buffer phù hợp và xử lý signal lỗi.
- Bảo đảm **mỗi lần tiêu thụ byte** đều tuân thủ giới hạn; tránh pipeline trung gian dùng **collectList()** hoặc gom toàn bộ buffer trước khi xử lý.
- Đặt thời gian tối đa cho công việc và chính sách hủy nếu phía lưu trữ không đáp ứng, để không giữ kết nối vô hạn.

## 10. Những lỗi triển khai thường gặp

| Cách làm | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Dùng **ofString()** cho tệp không biết kích thước | Có thể giữ toàn body trong heap; dễ OOM. | **ofFile**, **ofInputStream**, **ofPublisher** hoặc custom subscriber với giới hạn byte. |
| Dùng **ByteBuffer.capacity()** làm số byte nhận | Capacity không phải số byte còn đọc. | Dùng **remaining()** trước khi tiêu thụ. |
| Gọi **buffer.array()** mọi lúc | Direct/read-only buffer có thể không cho truy cập backing array. | Dùng API ByteBuffer, copy khi thực sự cần. |
| Coi một **onNext** là một HTTP chunk/JSON record | Transport chia/gộp byte tùy tình huống. | Xây framing/decoder ở tầng dữ liệu. |
| Gọi **request(0)** hoặc số âm | Vi phạm hợp đồng Flow, thường dẫn đến lỗi. | Chỉ request số dương hoặc cancel. |
| Không gọi **request(n)** sau onSubscribe | Publisher không được cấp demand, response có thể treo. | Yêu cầu lượng dữ liệu có kiểm soát. |
| Không hoàn tất future của **getBody()** | Caller đợi mãi dù subscriber đã nhận terminal signal. | Complete/completeExceptionally đúng các nhánh. |
| Giữ **ByteBuffer** rồi xử lý async sau callback | Buffer có thể không còn được phép sử dụng hoặc bị tái sử dụng. | Copy dữ liệu thuộc quyền sở hữu trước khi chuyển sang task khác. |
| **read()** một lần rồi coi đã có toàn body | Stream có thể trả ít byte hơn yêu cầu. | Lặp đọc tới EOF hoặc đủ độ dài được xác nhận, xử lý lỗi. |
| Quên **close()** InputStream/Stream | Exchange/connection có thể giữ tài nguyên. | Try-with-resources, cleanup khi lỗi/hủy. |
| Tin **Content-Length** như giới hạn body chắc chắn | Header có thể thiếu, không phản ánh dữ liệu sau giải nén. | Đếm byte thực và kiểm soát từng tầng. |
| Gọi **join()** trên event loop | Làm nghẽn xử lý bất đồng bộ. | Truyền tiếp CompletionStage/Publisher hoặc xử lý tại luồng phù hợp. |
| Retry khi đã đọc dở một response cho POST | Có thể lặp thao tác đã commit. | Phân loại lỗi, idempotency, điều tra trạng thái server. |

## 11. Kiểm thử BodySubscriber và network streaming

Có thể dùng server HTTP giả lập cho integration test và một **Flow.Publisher** điều khiển thủ công để unit test subscriber. Với bài học này, không chỉ kiểm tra nội dung nhận được mà còn phải xác minh **số byte**, **trạng thái future**, **số tín hiệu**, **cancel** và **giải phóng tài nguyên**.

### 11.1. Ma trận kiểm thử

| Kịch bản | Kết quả cần kiểm tra |
| --- | --- |
| Body rỗng | **onComplete**, giá trị body hợp lệ; checksum của chuỗi rỗng nếu dùng SHA-256. |
| Body nhỏ chia thành nhiều ByteBuffer | Tổng byte và checksum đúng dù ranh giới tùy ý. |
| Một onNext chứa nhiều ByteBuffer | Mọi buffer trong danh sách đều được tiêu thụ. |
| Buffer có **position != 0** | Chỉ đọc **remaining()**, không đếm phần đã tiêu thụ. |
| Direct/read-only ByteBuffer | Không phụ thuộc **array()**; xử lý bình thường. |
| UTF-8 nhiều byte bị tách giữa hai buffer | Decoder giữ trạng thái; không tạo ký tự lỗi. |
| Body đúng bằng **maxBytes** | Hoàn tất; không bị từ chối nhầm. |
| Body vượt **maxBytes** một byte | Cancel, future lỗi, không commit dữ liệu. |
| Server đóng giữa response | Nhận onError hoặc lỗi đọc InputStream; không báo thành công. |
| HTTP 404/429/503 có body lớn | Không tích lũy lỗi vô hạn; giữ status và Retry-After khi cần. |
| Publisher không phát data dù đã subscribe | Deadline/cancel ngăn treo vô hạn. |
| Subscriber không request | Test phát hiện không có tiến triển do thiếu demand. |
| Cancel giữa stream | Không gửi dữ liệu tiếp cho subscriber, giải phóng nguồn đúng cách. |
| Response chậm, kết nối mất giữa chừng | Không chỉ dựa vào status 200 để kết luận tải thành công. |
| Nhiều download đồng thời | RAM, pool, disk quota và timeout nằm trong giới hạn. |

### 11.2. Unit test custom subscriber không cần HTTP server

Có thể gọi trực tiếp các callback để thử logic thu nhận byte. Đoạn minh họa này dùng JUnit 5, kiểm tra subscriber tính SHA-256 đúng và yêu cầu dữ liệu khi có subscription:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;
import java.util.concurrent.Flow;
import org.junit.jupiter.api.Test;

class Sha256BodySubscriberTest {
    private static final class RecordingSubscription
            implements Flow.Subscription {
        long requested;
        boolean cancelled;

        @Override
        public void request(long n) {
            requested += n;
        }

        @Override
        public void cancel() {
            cancelled = true;
        }
    }

    @Test
    void consumesSeveralBuffersAndCompletes() throws Exception {
        Sha256BodySubscriber subscriber =
                new Sha256BodySubscriber(1024);
        RecordingSubscription subscription = new RecordingSubscription();

        subscriber.onSubscribe(subscription);
        subscriber.onNext(List.of(
                ByteBuffer.wrap("hel".getBytes(StandardCharsets.UTF_8)),
                ByteBuffer.wrap("lo".getBytes(StandardCharsets.UTF_8))));
        subscriber.onComplete();

        byte[] expected = MessageDigest.getInstance("SHA-256")
                .digest("hello".getBytes(StandardCharsets.UTF_8));
        byte[] actual = subscriber.getBody()
                .toCompletableFuture().join();

        assertArrayEquals(expected, actual);
        assertEquals(2, subscription.requested);
        assertFalse(subscription.cancelled);
    }
}
~~~

Đây là **unit test về logic callback**, không chứng minh HTTP transport thực tế phát tín hiệu theo thứ tự/luồng nào. Với publisher giả lập nghiêm ngặt hơn, hãy thử cả **cancel** sau khi vượt giới hạn và **onError** khi đang đọc; test không cần đọc các bài học khác để hiểu contract.

### 11.3. Integration test bằng server có thể điều khiển dữ liệu

Khi dùng **MockWebServer**, **WireMock** hoặc server giả lập tương đương, nên tạo các response:

1. Trả **200** và **Content-Length** chính xác, nhưng gửi body theo nhiều đợt nhỏ.
2. Gửi **HTTP/1.1 chunked** nhiều chunk có kích thước khác nhau, bao gồm chunk cắt giữa ký tự UTF-8.
3. Trả header **200** rồi **ngắt kết nối** trước khi gửi đủ byte.
4. Tạm **ngừng gửi dữ liệu** giữa chừng để kiểm tra deadline và cancellation.
5. Trả **413/429/503** kèm error body hoặc **Retry-After**, đảm bảo error mapping không bỏ qua status.
6. Trả body **vượt quota** trong khi Content-Length không có hoặc sai; subscriber vẫn phải tự đếm.
7. Chạy tải nhiều response đồng thời, kiểm tra không tăng heap, file descriptor hay connection occupancy vô hạn.

**Ranh giới HTTP chunk không nhất thiết trùng ByteBuffer** do BodySubscriber nhìn thấy. Nếu muốn kiểm tra logic custom subscriber với dữ liệu chia bất kỳ, dùng unit test phát nhiều cách chia buffer. Nếu muốn kiểm tra network/connection/timeout, dùng integration test với đúng JDK HttpClient và giao thức HTTP thực tế.

## 12. Quan sát response streaming trong production

Một response streaming có thể chạy lâu dù status đã sẵn sàng từ đầu. Chỉ đo thời gian nhận header thường không phản ánh tổng thời gian tích hợp. Nên quan sát:

- **Time to first headers** và **time to first body bytes** khi hệ thống đo được.
- **Tổng thời gian hoàn tất body** và thời gian từ byte đầu tới byte cuối.
- **Số byte thực nhận**, số byte đã xử lý/ghi xuống đĩa, tỉ lệ lỗi/abort.
- **Số response đang streaming** và mức chiếm dụng kết nối/pool.
- **Lỗi đọc giữa chừng**, body vượt hạn mức, lỗi checksum, mismatch Content-Length.
- **Cancellation reason**: caller ngắt kết nối, deadline, body quá lớn, downstream không còn nhận dữ liệu.
- **Retry attempt count** và upstream request ID để đối chiếu với server, đặc biệt khi kết quả không rõ ràng.

Không dùng **URI chứa ID cụ thể**, token hoặc nội dung body làm nhãn metric có cardinality cao. Khi ghi log, tránh payload nhạy cảm và header xác thực. Một lỗi ở tầng **BodySubscriber** nên được ghi nhận là **response body consumption failure**, phân biệt với timeout khi kết nối hoặc HTTP status lỗi do server trả về.

Khi debug “client nhận 200 nhưng không có dữ liệu”, hãy kiểm tra lần lượt:

1. Đã **subscribe** vào publisher hoặc đọc stream chưa?
2. Subscriber đã gọi **request(n) với n dương** chưa?
3. Có nhận **onNext** nhưng bị lỗi decoder/framing khiến downstream không tiến triển không?
4. **onError/onComplete** đã được xử lý và future từ **getBody()** đã hoàn tất chưa?
5. Có callback blocking hoặc hàng đợi downstream đầy không?
6. Có response bị hủy, timeout, đóng stream hoặc body vượt hạn mức không?

## 13. Quy tắc lựa chọn nhanh

| Tình huống tích hợp | Lựa chọn phù hợp | Điều kiện kiểm soát |
| --- | --- | --- |
| GET JSON nhỏ với giới hạn body rõ ràng | **BodyHandlers.ofString** | Kiểm tra status, charset, JSON schema, size cap. |
| Tải file lớn và ghi tệp | **ofFile** hoặc **ofInputStream** | Tệp tạm, quota, checksum, cleanup, deadline. |
| Cần đọc từng dòng NDJSON | **ofLines** hoặc **InputStreamReader** | Giới hạn line/record, đóng stream, decoder UTF-8. |
| Pipeline Flow muốn tiêu thụ khi có nhu cầu | **ofPublisher** | Một subscriber có lifecycle/cancellation đầy đủ; bounded downstream. |
| Muốn tính checksum/đếm byte không giữ body | **BodySubscriber tùy chỉnh** | Hoàn tất future, đếm byte, request/cancel, lỗi đúng nhánh. |
| Chỉ cần status/header | **discarding** hoặc subscriber thay thế | Không giữ body, vẫn cần timeout và hạn chế peer gửi vô tận. |
| Cần biến byte[] thành DTO nhỏ | **mapping(ofByteArray(), ...)** | Vẫn buffer toàn body; chỉ dùng khi có size cap. |

**Điểm cốt lõi:** BodySubscriber là điểm nối giữa HTTP transport và cách ứng dụng tiêu thụ response body. **onNext** mang các nhóm byte có ranh giới tùy ý, **request(n)** điều tiết số lần phát dữ liệu, còn **getBody()** cung cấp kết quả hoặc handle để đọc tiếp. Chọn đúng handler, quản lý vòng đời stream/future và giới hạn tài nguyên giúp HTTP client nhận phản hồi lớn hoặc bất thường mà vẫn ổn định.

### Tài liệu tham khảo

- [Java SE 21 — HttpResponse.BodySubscriber](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html) — giao diện subscriber và CompletionStage của body.
- [Java SE 21 — HttpResponse.BodyHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html) — lựa chọn subscriber dựa trên response metadata.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — các chiến lược ofString, ofFile, ofInputStream, ofLines, ofPublisher.
- [Java SE 21 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html) — các factory và adapter, mapping, buffering.
- [Java SE 21 — Flow](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Flow.html) — Publisher, Subscriber, Subscription và demand.
- [Java SE 21 — ByteBuffer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html) — position, limit, remaining và truy cập byte.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status, content length, content encoding và partial responses.
