# Client chậm, response lớn và áp lực lên buffer

## 1. Vì sao response lớn có thể làm cạn bộ nhớ?

HTTP client thường nhận dữ liệu qua socket, transport buffer, body handler rồi mới chuyển tới logic ứng dụng. Nếu response được gom toàn bộ vào một `byte[]`, `String` hoặc object graph trước khi xử lý, kích thước response trở thành lượng dữ liệu cần giữ trong heap cho mỗi request đang hoạt động.

Khi nhiều request đồng thời cùng nhận response lớn, bộ nhớ tăng theo tích của concurrency và kích thước dữ liệu. Ví dụ, 40 response cùng có kích thước 8 MB đã tương đương khoảng 320 MB payload thô nếu tất cả được giữ trong memory; con số thực tế có thể cao hơn do buffer trung gian, bản sao dữ liệu, chuỗi ký tự và object được tạo khi parse JSON/XML.

Một client đọc chậm cũng có thể giữ response body, socket hoặc HTTP/2 stream lâu hơn. Nếu ứng dụng tiếp tục nhận request mới mà không giới hạn số body đang được xử lý, số buffer, connection đang bận và task chờ có thể tăng liên tục.

Để quản lý tình huống này, cần kiểm soát đồng thời ba yếu tố: **kích thước body tối đa**, **số operation đang in-flight**, và **tốc độ tiêu thụ dữ liệu**. Streaming giúp tránh giữ toàn bộ response trong heap; backpressure và admission control giữ lượng dữ liệu chờ trong giới hạn.

## 2. Buffer nằm ở nhiều tầng

Một response có thể đi qua nhiều vùng lưu trữ trước khi ứng dụng xử lý xong:

1. Kernel receive buffer của TCP socket.
2. Buffer nội bộ của HTTP client/transport và TLS.
3. Buffer do body handler hoặc reactive publisher cung cấp.
4. Buffer do ứng dụng tạo khi copy hoặc ghép các chunk.
5. Object/array/string được parser tạo từ nội dung response.
6. Queue giữ chunk, response hoặc task đang chờ consumer.

Không phải mọi tầng đều giữ toàn bộ response. Một số client dùng buffer tái sử dụng hoặc direct memory; một số body handler gom toàn bộ body; một số pipeline tạo thêm bản sao. Vì vậy, không thể suy ra mức heap chỉ từ `Content-Length`.

### 2.1. Bộ nhớ tăng do bản sao

Các cách xử lý sau có thể tạo nhiều bản sao hoặc representation của cùng dữ liệu:

- `BodyHandlers.ofByteArray()` giữ toàn bộ body trong một mảng byte.
- `BodyHandlers.ofString()` giữ toàn bộ nội dung dưới dạng String.
- `InputStream.readAllBytes()` gom toàn bộ stream vào một mảng mới.
- `ByteArrayOutputStream.toByteArray()` tạo một mảng kết quả mới ngoài buffer nội bộ.
- Parse JSON/XML thành object tree có thể tạo nhiều object và metadata hơn số byte ban đầu.
- Chuyển `byte[]` sang `String`, rồi serialize lại, có thể giữ nhiều representation cùng lúc.

Ví dụ, một JSON response 10 MB không có nghĩa parser chỉ cần thêm 10 MB heap. Object tree có thể chiếm nhiều lần kích thước payload do object header, reference, collection và chuỗi. Hệ số phụ thuộc cấu trúc, JVM, parser và encoding.

### 2.2. Buffer không phải lúc nào cũng nằm trong heap

TLS, socket và HTTP implementation có thể dùng native/direct memory hoặc buffer do hệ điều hành quản lý. Heap có vẻ ổn định nhưng container memory vẫn tăng do direct memory, native allocation, thread stack hoặc page cache. Khi điều tra, cần xem heap, direct buffer, process RSS và container memory cùng lúc.

## 3. Ước lượng ngân sách bộ nhớ cho response

Một mô hình gần đúng để lập ngân sách:

\[
M_{peak} \approx C \times (B_{transport} + B_{app} + B_{parse}) + Q \times B_{queued} + M_{shared}
\]

Trong đó:

- `C`: số response đang được nhận hoặc xử lý đồng thời.
- `B_transport`: buffer transport/TLS được giữ cho mỗi operation.
- `B_app`: buffer ứng dụng dùng để copy hoặc xử lý chunk.
- `B_parse`: memory cho String/object tree nếu parse nội dung.
- `Q`: số chunk/task/response đang chờ trong queue.
- `B_queued`: lượng dữ liệu trung bình giữ trong mỗi queue entry.
- `M_shared`: cache, client state, connection pool và dữ liệu dùng chung.

Đây là mô hình ngân sách, không phải công thức đo chính xác cho mọi client. Hãy đo heap/direct memory thực tế và dùng giới hạn bảo thủ.

Nếu body được buffer toàn bộ, một ước lượng đơn giản là:

\[
M_{body} \approx C \times S \times A
\]

`S` là kích thước body tối đa và `A` là hệ số khuếch đại do copy/parse. `A` không cố định; cần đo theo format và code path. Ví dụ 30 request cùng buffer body 12 MB đã cần 360 MB cho payload thô, chưa tính parser và các buffer khác.

Ngân sách này phải nằm trong heap/container limit và vẫn chừa headroom cho GC, request khác, thread, native memory và hoạt động shutdown.

## 4. Vì sao response handler buffer toàn bộ dễ gây áp lực?

JDK `HttpClient` cung cấp một số `BodyHandler` tiện lợi:

| Body handler | Cách nhận body | Phù hợp khi |
|---|---|---|
| `ofString()` | Gom body thành `String` | Nội dung nhỏ, kích thước được giới hạn |
| `ofByteArray()` | Gom body thành `byte[]` | Payload nhị phân nhỏ và cần truy cập toàn bộ |
| `ofInputStream()` | Trả `InputStream` để ứng dụng đọc dần | Body lớn, cần streaming tuần tự |
| `ofFile(path)` | Ghi body ra file | Download lớn, không cần giữ toàn bộ trong heap |
| `ofPublisher()` | Trả `Flow.Publisher<List<ByteBuffer>>` | Pipeline cần điều khiển demand/backpressure |

`ofString()` và `ofByteArray()` rất thuận tiện, nhưng không tự áp đặt giới hạn kích thước body. Nếu server trả payload lớn bất thường hoặc response bị lỗi tạo vòng lặp, ứng dụng có thể cấp phát quá nhiều memory trước khi có cơ hội kiểm tra.

Không dùng `Content-Length` làm giới hạn duy nhất. Header có thể không xuất hiện với body streaming/chunked; với nội dung nén, độ dài được khai báo có thể là số byte đã nén chứ không phản ánh kích thước sau giải nén. Hãy đếm số byte thực tế khi tiêu thụ body và áp dụng giới hạn ở đúng representation cần bảo vệ.

## 5. Streaming response bằng InputStream

Với `BodyHandlers.ofInputStream()`, ứng dụng nhận một stream và đọc từng chunk. Chỉ cần buffer cố định, ví dụ 16 KB hoặc 64 KB, thay vì giữ toàn bộ response trong heap.

```java
long copyWithLimit(InputStream input, OutputStream output, long maxBytes)
        throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must not be negative");
    }

    byte[] buffer = new byte[16 * 1024];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        if (total > maxBytes - count) {
            throw new IOException("Response body exceeds configured limit");
        }
        output.write(buffer, 0, count);
        total += count;
    }

    return total;
}
```

Hàm này chỉ giữ một buffer cố định và từ chối khi số byte thực tế vượt giới hạn. Trong code production, cần kiểm tra cả giới hạn trước khi ghi chunk vượt ngưỡng để không tạo file output lớn hơn policy.

### 5.1. Download response lớn ra file tạm

```java
Path download(HttpClient client, URI uri, Path target, long maxBytes)
        throws IOException, InterruptedException {
    if (maxBytes <= 0) {
        throw new IllegalArgumentException("maxBytes must be positive");
    }

    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();
    Path temp = Files.createTempFile(parent, "download-", ".part");
    boolean published = false;

    try {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(30))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new IOException("Unexpected status: " + response.statusCode());
            }

            OptionalLong declared = response.headers()
                    .firstValueAsLong("Content-Length");
            if (declared.isPresent() && declared.getAsLong() > maxBytes) {
                throw new IOException("Declared response size exceeds limit");
            }

            try (OutputStream output = Files.newOutputStream(temp)) {
                copyWithLimit(body, output, maxBytes);
            }
        }

        try {
            Files.move(temp, absoluteTarget,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            Files.move(temp, absoluteTarget, StandardCopyOption.REPLACE_EXISTING);
        }

        published = true;
        return absoluteTarget;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

Ví dụ minh họa streaming body ra file và chỉ publish file sau khi tải hoàn tất. `Content-Length` được dùng để từ chối sớm nếu có, nhưng `copyWithLimit()` vẫn đếm byte thực tế vì header có thể vắng mặt hoặc không đủ để bảo vệ mọi tầng xử lý. Fallback move không có bảo đảm atomic; nếu tính nguyên tử là yêu cầu bắt buộc, cần xử lý trường hợp filesystem không hỗ trợ `ATOMIC_MOVE` theo policy thay vì tự động fallback.

Đường dẫn `target` phải nằm trong thư mục ứng dụng có quyền ghi được kiểm soát; trong production nên xác thực parent directory, quyền truy cập và quota. Cần kiểm tra status và đóng response body ngay cả khi status không thành công. Nếu cần giữ một đoạn error body để chẩn đoán, chỉ đọc một lượng byte nhỏ có giới hạn rồi đóng.

### 5.2. Giới hạn sau giải nén

Nếu một lớp HTTP/client hoặc ứng dụng tự giải nén gzip/br, hãy đếm cả byte trước và sau giải nén. Một payload nhỏ trên wire có thể nở thành dữ liệu rất lớn. Giới hạn encoded bytes bảo vệ network/storage; giới hạn decoded bytes bảo vệ heap/parser. Không tin `Content-Length` là kích thước sau giải nén.

## 6. Ghi thẳng response ra file bằng BodyHandlers.ofFile

Với JDK HttpClient, `BodyHandlers.ofFile(path)` ghi body ra file thay vì gom toàn bộ vào heap:

```java
HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(tempPath));
```

Đây là lựa chọn phù hợp khi muốn lưu payload lớn. Tuy nhiên, `ofFile()` không tự thay thế policy kiểm soát dung lượng: cần kiểm tra status, quota/temp storage, file size sau khi nhận và cleanup file nếu operation thất bại. Nếu phải từ chối ngay khi body vượt ngưỡng, dùng body subscriber/handler có đếm byte trong lúc nhận hoặc stream qua lớp kiểm soát như ví dụ trước.

Nên ghi vào file tạm cùng filesystem với file đích rồi rename sau khi hoàn tất. Không cho consumer đọc file `.part` đang được ghi. Dọn file tạm khi response lỗi, timeout, cancellation hoặc service shutdown.

## 7. Backpressure: chỉ yêu cầu dữ liệu khi consumer sẵn sàng

Backpressure là cơ chế để consumer báo cho producer biết nó có thể tiếp nhận thêm bao nhiêu dữ liệu. Nếu producer phát nhanh hơn consumer xử lý, hệ thống cần giảm tốc độ phát, giữ một lượng dữ liệu chờ có giới hạn hoặc từ chối công việc mới.

Trong HTTP, áp lực có thể truyền qua nhiều tầng:

1. Ứng dụng chỉ đọc chunk tiếp theo sau khi đã xử lý chunk hiện tại.
2. Body publisher chỉ phát thêm item theo demand mà subscriber yêu cầu.
3. HTTP/2 flow control giới hạn dữ liệu đang được gửi trên stream/connection.
4. TCP receive window và socket buffer ảnh hưởng tốc độ peer có thể gửi.

Không phải mọi API tự động truyền backpressure từ consumer ứng dụng tới network. Một body handler có thể buffer dữ liệu trước khi giao cho ứng dụng. Phải hiểu contract của client library và chọn API cho phép kiểm soát lượng dữ liệu đang giữ.

### 7.1. Flow API của JDK HttpClient

`BodyHandlers.ofPublisher()` trả về `Flow.Publisher<List<ByteBuffer>>`. Subscriber nhận subscription và gọi `request(n)` để yêu cầu số item tiếp theo. Subscriber chỉ nên yêu cầu thêm khi đã xử lý hoặc chuyển giao an toàn dữ liệu hiện tại.

```java
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1); // Bắt đầu với một item.
}

public void onNext(List<ByteBuffer> buffers) {
    try {
        consume(buffers);     // Xử lý chunk hiện tại.
        subscription.request(1); // Chỉ yêu cầu tiếp sau khi xử lý xong.
    } catch (Throwable failure) {
        subscription.cancel();
        signalFailure(failure);
    }
}
```

Đây là skeleton minh họa, không phải subscriber hoàn chỉnh. Code thực tế phải xử lý `onError()`, `onComplete()`, trạng thái cancellation và thread-safety. Nếu `consume()` ghi disk hoặc gọi parser chậm, không nên block callback/event thread ngoài dự kiến; có thể chuyển chunk sang worker riêng nhưng queue phải bounded và chỉ yêu cầu item tiếp theo khi queue còn capacity.

Không gọi `request(Long.MAX_VALUE)` rồi đẩy mọi chunk vào một queue không giới hạn. Làm vậy loại bỏ lợi ích backpressure và có thể chuyển áp lực từ socket sang heap.

### 7.2. Queue phải bounded

Nếu network producer và disk/parser consumer chạy ở hai executor khác nhau, queue nối giữa chúng phải có capacity rõ ràng. Khi queue đầy:

- Dừng yêu cầu chunk tiếp theo từ publisher.
- Tạm dừng đọc nếu API hỗ trợ.
- Chờ consumer giải phóng capacity trong deadline.
- Hoặc cancel/reject operation nếu không thể tiếp tục an toàn.

Không dùng queue vô hạn để “tránh block”. Queue vô hạn chỉ trì hoãn thời điểm hết memory và làm latency tăng trước khi lỗi xảy ra.

## 8. Giới hạn concurrency và số response đang in-flight

Streaming giảm memory mỗi response nhưng không làm số request đồng thời trở nên vô hạn. Mỗi response vẫn giữ socket/stream, buffer transport, state request và một phần bộ nhớ ứng dụng.

Một semaphore có thể giới hạn số body đang được consume:

```java
final class DownloadService {
    private final HttpClient client;
    private final Semaphore inFlight = new Semaphore(24, true);

    DownloadService(HttpClient client) {
        this.client = client;
    }

    long download(URI uri, OutputStream target)
            throws IOException, InterruptedException {
        if (!inFlight.tryAcquire(2, TimeUnit.SECONDS)) {
            throw new IOException("Download capacity is busy");
        }
        try {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(30))
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream body = response.body()) {
                if (response.statusCode() < 200 || response.statusCode() >= 300) {
                    throw new IOException("Unexpected status: " + response.statusCode());
                }
                return copyWithLimit(body, target, 50L * 1024 * 1024);
            }
        } finally {
            inFlight.release();
        }
    }
}
```

Permit được giữ từ trước khi gửi request đến khi body đã được tiêu thụ hoặc đóng. Không trả permit ngay khi nhận response headers, vì stream body có thể còn mở và vẫn giữ socket/stream slot. Ví dụ dùng 2 giây làm thời gian chờ admission minh họa; production code nên tính remaining time từ deadline tổng thay vì cấp một timeout mới độc lập. Ví dụ giả định `target` có lifecycle và giới hạn dung lượng do caller quản lý; production code cần đảm bảo target không bị chia sẻ ghi đồng thời ngoài ý muốn.

Nếu dùng `sendAsync()` với `ofInputStream()`, future có thể hoàn tất khi response và stream đã sẵn sàng trong khi body vẫn chưa được đọc hết. Vì vậy, release permit trong `whenComplete()` của future headers là quá sớm; permit phải được giữ đến khi consumer đọc/đóng stream xong hoặc cancellation đã cleanup.

### 8.1. Kết hợp concurrency với deadline

Không chờ semaphore vô hạn. Tạo deadline ở ranh giới request, tính remaining budget rồi dùng `tryAcquire(remaining, NANOSECONDS)`. Nếu không lấy được permit trước deadline, trả trạng thái quá tải hoặc đưa request vào queue có giới hạn. Không tạo thêm thread chỉ để chờ permit nếu hệ thống đã quá tải.

## 9. Phân biệt client chậm, server chậm và consumer chậm

Thời gian request dài không chỉ có một nguyên nhân. Cần tách các giai đoạn:

| Hiện tượng | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Kết nối chậm | Connect duration cao | DNS, TCP handshake, proxy, TLS, connection pool |
| Server phản hồi chậm | Time to first byte (TTFB) cao | Server queue, downstream dependency, xử lý nghiệp vụ |
| Network throughput thấp | TTFB bình thường nhưng body transfer kéo dài | Băng thông, retransmission, congestion, packet loss |
| Consumer chậm | Body đã có nhưng ứng dụng đọc/parse/ghi chậm | CPU, disk throughput, parser, lock, queue và GC |
| Buffering quá nhiều | Heap/direct memory hoặc queue depth tăng theo in-flight body | Body handler, copy, queue không giới hạn, concurrency |
| Pool bị giữ lâu | Active/pending tăng, idle giảm | Response body chưa consume/close, request quá dài, pool capacity |

Đo riêng connect time, TTFB, body transfer duration và body processing duration. Nếu chỉ đo tổng request duration, khó xác định nên tối ưu network, server hay consumer.

## 10. Response lớn và HTTP/2 flow control

HTTP/2 multiplex nhiều stream trên một TCP connection. Mỗi stream và connection có flow-control window; receiver có thể điều chỉnh lượng dữ liệu sender được phép truyền trước khi nhận thêm window update.

Flow control giúp giới hạn lượng dữ liệu đang được truyền, nhưng không thay thế giới hạn ở ứng dụng:

- Subscriber có thể yêu cầu dữ liệu nhanh hơn tốc độ parse.
- Client library có thể có buffer riêng trước subscriber.
- Nhiều stream đồng thời vẫn cộng dồn buffer và memory.
- Một stream bị consumer chậm có thể giữ stream slot và resource lâu hơn.
- Connection-level congestion hoặc lỗi có thể ảnh hưởng nhiều stream cùng lúc.

Giới hạn số request in-flight, kích thước body và queue vẫn cần thiết ngay cả khi dùng HTTP/2. Không giả định một TCP connection multiplex được nhiều stream đồng nghĩa bộ nhớ không tăng theo concurrency.

## 11. Timeout, deadline và body read

HTTP operation có thể chậm ở nhiều giai đoạn:

- Chờ DNS/connect/TLS.
- Chờ response headers/TTFB.
- Đọc body chậm hoặc bị ngắt quãng.
- Consumer parse hoặc ghi output chậm.
- Chờ semaphore, executor hoặc connection pool.

`connectTimeout` chỉ áp dụng cho việc thiết lập kết nối mới. Request timeout phụ thuộc semantics của client và body handler. Với streaming handler như `ofInputStream()`, caller có thể nhận response/stream trước khi đã đọc hết body; việc đọc stream sau đó cần deadline hoặc timeout riêng theo API.

Dùng deadline tổng dựa trên `System.nanoTime()` và tính remaining budget cho từng giai đoạn. Một response truyền rất chậm có thể không bao giờ timeout nếu chỉ dùng idle/read timeout và peer liên tục gửi một lượng nhỏ dữ liệu. Deadline tổng giới hạn thời gian toàn operation.

Khi hết deadline, phải dừng consumer, cancel subscription hoặc đóng response body theo contract của client. Chỉ dừng chờ ở caller mà để stream tiếp tục mở sẽ giữ resource và có thể làm pool cạn capacity.

## 12. Cancellation và cleanup khi consumer không theo kịp

Nếu parser, disk hoặc downstream consumer thất bại, không tiếp tục nhận body chỉ để tránh exception. Hãy:

1. Đánh dấu operation thất bại/cancelled.
2. Dừng yêu cầu chunk tiếp theo hoặc cancel Flow subscription.
3. Đóng `InputStream`/response body hoặc channel.
4. Xóa file tạm hoặc buffer đã tạo nhưng chưa publish.
5. Trả semaphore permit và connection/stream ownership theo đúng lifecycle.
6. Ghi nhận nguyên nhân và số byte đã nhận.

Với `CompletableFuture`, cancellation của future kết quả không tự chứng minh body stream đã đóng. Nếu future đã trả `HttpResponse<InputStream>`, caller đang sở hữu stream và phải đóng nó. Với `ofPublisher()`, subscriber phải gọi `cancel()` khi không còn tiêu thụ.

Không đóng client dùng chung để hủy một response đơn lẻ nếu API có cách cancel body/request cụ thể; việc đó có thể làm ảnh hưởng các request khác. Hủy đúng operation và resource mà operation sở hữu.

## 13. Response nén và giới hạn sau giải nén

Nén giúp giảm bytes truyền trên network nhưng có thể làm tăng áp lực CPU và memory khi giải nén. Một response nén nhỏ có thể mở rộng thành dữ liệu lớn (decompression bomb).

Áp dụng giới hạn ở các tầng phù hợp:

- Maximum encoded bytes để kiểm soát network và dữ liệu nhận.
- Maximum decoded bytes để kiểm soát dữ liệu sau giải nén.
- Maximum record/object count để giới hạn parser và collection.
- Maximum nesting/depth hoặc complexity nếu format cho phép cấu trúc lồng sâu.
- CPU/deadline budget cho giải nén và parse.

Không chỉ kiểm tra `Content-Length`: nó có thể vắng mặt, chỉ phản ánh encoded representation hoặc không phản ánh kích thước dữ liệu sau bước transform. Bộ đếm phải đặt sau decoder nếu mục tiêu là giới hạn decoded bytes.

## 14. Giới hạn kích thước và xác thực response

Trước khi xử lý body, kiểm tra những metadata có thể dùng để từ chối sớm:

- Status code có nằm trong tập được chấp nhận không?
- `Content-Type` có đúng format mong đợi không?
- `Content-Length` nếu có có vượt giới hạn không?
- `Content-Encoding` có được hỗ trợ và có policy giải nén không?
- Endpoint có được phép trả payload lớn không?

Sau đó vẫn phải đếm byte thực tế khi đọc. Không cấp phát mảng theo `Content-Length` từ server không đáng tin cậy. Nếu response vượt giới hạn, cancel/close body và ghi nhận lỗi; không tiếp tục buffer để “đọc cho hết” nếu policy không cho phép.

Với error body, thường chỉ cần đọc một đoạn nhỏ để log hoặc chẩn đoán. Giới hạn số byte và loại bỏ token, thông tin cá nhân hoặc dữ liệu nhạy cảm trước khi ghi log.

## 15. Không để queue biến thành buffer vô hạn

Một hệ thống có thể streaming từ socket nhưng vẫn hết heap nếu đẩy mỗi chunk vào queue không giới hạn để xử lý sau.

Ví dụ kiến trúc không an toàn:

```text
HTTP response -> read nhanh -> unbounded queue -> parser chậm
```

Queue sẽ giữ các chunk cho đến khi parser bắt kịp; nếu producer nhanh hơn trong thời gian dài, heap tăng theo lượng dữ liệu tích lũy.

Kiến trúc có giới hạn:

```mermaid
flowchart LR
    A[HTTP body publisher] --> B[Bounded queue: 2 chunks]
    B --> C[Single/limited consumer]
    C --> D[Parser or file writer]
    C --> E[Release capacity]
    E -. demand .-> A
```

Khi queue đầy, consumer chưa giải phóng capacity nên publisher chưa được yêu cầu phát chunk tiếp. Nếu không thể backpressure producer, ứng dụng phải từ chối/cancel operation hoặc ghi ra storage trung gian có quota.

Đặt giới hạn cả số queue entry lẫn byte tối đa mỗi entry. Queue capacity 10 không có ý nghĩa nếu mỗi entry có thể giữ một response 100 MB.

## 16. Spill-to-disk và storage budget

Nếu response lớn hơn mức heap có thể giữ, stream ra file tạm hoặc object storage thay vì buffer toàn bộ. Nhưng spill-to-disk chuyển áp lực từ heap sang dung lượng đĩa, IOPS, inode và file descriptor.

Một chính sách spill cần:

- Temp root riêng và quyền truy cập chặt chẽ.
- Quota bytes và số file đồng thời.
- Tên file duy nhất theo operation/job ID.
- Cleanup khi success, error, timeout, cancellation và shutdown.
- Janitor dọn file mồ côi sau crash bằng lease/age policy.
- Giới hạn số file đang mở và số writer đồng thời.
- Atomic publish nếu consumer khác đọc kết quả.

Không coi disk là bộ nhớ vô hạn. Nếu storage quota gần cạn, admission control cần từ chối download mới trước khi toàn service không còn chỗ ghi log hoặc file vận hành.

## 17. Metrics để phát hiện áp lực buffer

Theo dõi các chỉ số theo request/route có cardinality hữu hạn:

| Metric | Ý nghĩa |
|---|---|
| `http_in_flight_requests` | Số request đang thực hiện |
| `http_active_response_bodies` | Số response body đang mở/chưa consume xong |
| `http_response_bytes` | Số byte body nhận được |
| `http_response_size` | Phân bố kích thước response |
| `http_ttfb` | Thời gian từ gửi request đến byte/headers đầu tiên theo định nghĩa đo |
| `http_body_read_duration` | Thời gian đọc body |
| `http_body_processing_duration` | Thời gian parse/ghi/consume body |
| `http_body_limit_rejected_total` | Số response bị từ chối do vượt giới hạn |
| `http_body_cancelled_total` | Số body bị cancel trước khi hoàn tất |
| `http_queue_depth` | Số chunk/task đang chờ consumer |
| `http_queue_bytes` | Tổng byte đang giữ trong queue |
| `http_buffered_bytes` | Số byte ứng dụng đang buffer nếu đo được |
| `http_pool_active` / `http_pool_pending` | Connection đang dùng và request đang chờ pool |
| `http_read_timeout_total` | Số lần body read timeout |

Đối chiếu heap used/committed, allocation rate, GC pause, direct buffer usage, process RSS, container memory, disk free và file descriptor. Một chỉ số đơn lẻ không đủ xác định tầng gây áp lực.

Tránh label theo URL đầy đủ, user ID, request ID hoặc connection ID. Dùng route template, downstream name và status class có cardinality giới hạn.

## 18. Kiểm thử client chậm và response lớn

Một bộ kiểm thử hữu ích nên mô phỏng cả producer lẫn consumer chậm:

1. Server trả body lớn hơn giới hạn; client phải từ chối và đóng body.
2. Server không gửi `Content-Length`; client vẫn giới hạn bằng số byte thực tế.
3. Server gửi body chunked chậm; deadline tổng phải kết thúc operation.
4. Consumer ghi disk chậm; queue depth/bytes phải bị chặn và backpressure được truyền đúng.
5. Nhiều response lớn đồng thời; heap/direct memory phải nằm trong budget.
6. Body nén có decoded size lớn; decoded-byte limit phải kích hoạt.
7. Consumer ném exception giữa body; stream/subscription và file tạm phải được cleanup.
8. Caller cancel sau khi nhận headers nhưng trước khi đọc xong body; response body phải đóng.
9. Queue đầy; hệ thống phải dừng demand hoặc reject thay vì tiếp tục tích lũy.
10. Disk quota cạn; download thất bại an toàn và temp file được cleanup.
11. HTTP/2 nhiều stream; giới hạn in-flight và memory vẫn được tuân thủ.
12. Chạy soak test để phát hiện body, buffer, file tạm hoặc task tồn tại sau khi request kết thúc.

Dùng server test có khả năng điều khiển chunk size, chunk delay, content length, content encoding và disconnect. Không chỉ dùng một file lớn trên localhost vì network nhanh và consumer nhanh có thể che khuất vấn đề backpressure.

## 19. Những sai lầm thường gặp

- **Dùng `ofByteArray()` cho response không giới hạn:** toàn bộ body vào heap. Dùng streaming hoặc file handler.
- **Dùng `readAllBytes()` rồi parse:** tạo mảng lớn và object graph. Đọc theo chunk hoặc streaming parser.
- **Tin `Content-Length`:** header có thể vắng mặt hoặc chỉ phản ánh dữ liệu nén. Đếm byte thực tế.
- **Không giới hạn decoded size:** payload nén nhỏ có thể nở rất lớn. Giới hạn sau giải nén.
- **Submit vô hạn request:** mỗi response giữ buffer/connection. Dùng semaphore và bounded queue.
- **Release permit khi mới nhận headers:** body vẫn đang mở. Giữ permit đến khi body được consume/close.
- **Đẩy chunk vào unbounded queue:** streaming ở đầu vào nhưng buffer tăng ở giữa. Giới hạn cả entries và bytes.
- **Block callback/event loop bằng disk I/O:** làm chậm các request khác. Dùng worker có giới hạn và demand phù hợp.
- **Timeout chỉ ở connect:** body có thể đọc vô hạn hoặc quá deadline. Có deadline tổng và body read policy.
- **Cancel future nhưng không đóng body:** stream/socket vẫn có thể bị giữ. Cancel subscription hoặc close response body.
- **Log toàn bộ error body:** tạo thêm memory và có thể lộ dữ liệu nhạy cảm. Chỉ đọc đoạn nhỏ có giới hạn.
- **Spill-to-disk không quota:** chuyển OOM thành disk full. Giới hạn bytes, file và concurrency.

## 20. Checklist triển khai

- Đã chọn body handler phù hợp với kích thước response chưa?
- Response lớn có được stream thay vì gom toàn bộ vào `byte[]`/`String` không?
- Có maximum encoded bytes và decoded bytes không?
- Có kiểm tra `Content-Length` sớm nhưng vẫn đếm byte thực tế không?
- Có giới hạn số response body đang mở/in-flight không?
- Permit có được giữ đến khi body được tiêu thụ hoặc đóng không?
- Queue có giới hạn số entry và tổng byte không?
- Publisher chỉ nhận demand khi consumer còn capacity không?
- Body read/processing có deadline tổng và cancellation không?
- Mọi status code, lỗi, timeout và cancel đều đóng body không?
- File tạm có quota, cleanup và janitor không?
- Có metrics cho response size, TTFB, body duration, queue bytes, heap/direct memory và pool pending không?
- Đã kiểm thử slow server, slow consumer, compressed payload, disconnect và nhiều response đồng thời chưa?

## 21. Kết luận

Client chậm và response lớn gây áp lực khi dữ liệu đến nhanh hơn tốc độ ứng dụng tiêu thụ, hoặc khi quá nhiều response được giữ đồng thời. Buffer có thể nằm trong transport, TLS, body handler, queue và object graph của parser; chỉ nhìn heap hoặc `Content-Length` không đủ để đánh giá toàn bộ ngân sách.

Hãy ưu tiên streaming, giới hạn byte thực tế, giới hạn cả encoded và decoded size, giữ queue bounded, áp dụng backpressure và giới hạn số body in-flight. Với payload lớn, spill-to-disk phải có quota và cleanup; với body streaming, giữ permit đến khi consume/close xong. Đo riêng TTFB, body transfer, processing duration, queue bytes, heap/direct memory và pool pressure. Các giới hạn này giúp response lớn không làm bộ nhớ, socket, connection pool hoặc storage tăng không kiểm soát khi consumer chậm.
