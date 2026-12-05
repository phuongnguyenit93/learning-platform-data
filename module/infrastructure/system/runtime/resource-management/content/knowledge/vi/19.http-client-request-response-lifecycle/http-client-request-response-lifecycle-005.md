# Streaming request-response và giới hạn dữ liệu giữ trong bộ nhớ

## 1. Vì sao HTTP body cần có giới hạn bộ nhớ?

HTTP request và response có thể mang payload từ vài byte tới nhiều gigabyte. Nếu ứng dụng đọc toàn bộ body vào byte array hoặc String trước khi xử lý, bộ nhớ cần thiết tăng theo kích thước payload. Khi nhiều request lớn chạy đồng thời, heap có thể tăng đột biến, gây GC liên tục, allocation failure hoặc OutOfMemoryError.

Streaming xử lý dữ liệu theo từng phần nhỏ. Thay vì giữ toàn bộ body trong heap, ứng dụng đọc một chunk, xử lý hoặc ghi chunk đó xuống sink, rồi tiếp tục. Cách này làm bộ nhớ ứng dụng gần như bị chặn bởi kích thước buffer, parser state và số operation đồng thời.

Streaming không tự động bảo đảm memory bounded. Nếu ứng dụng đưa các chunk vào một queue không giới hạn, gom tất cả vào ByteArrayOutputStream, giữ toàn bộ object đã parse hoặc cho phép số request đồng thời tăng vô hạn, dữ liệu vẫn tích lũy trong memory.

Trong module RUNTIME_RESOURCE_MANAGEMENT, HTTP client cần được quản lý cùng heap/off-heap, socket, connection pool, file descriptor, thread và temporary disk. Bài này tập trung vào streaming request upload và response download, chọn BodyPublisher/BodyHandler, giới hạn số byte thực tế, backpressure, memory budget, timeout, cancellation, retry và cleanup.

## 2. Buffer toàn bộ và streaming khác nhau thế nào?

Một cách xử lý đơn giản là đọc toàn bộ response vào byte array:

    HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());

BodyHandlers.ofByteArray() tích lũy toàn bộ body trước khi trả response. ofString() cũng cần tạo nội dung trong bộ nhớ, thường còn phát sinh thêm object String và chi phí chuyển mã.

Cách này phù hợp khi payload nhỏ, có giới hạn rõ ràng và cần truy cập toàn bộ nội dung. Nó nguy hiểm khi kích thước response không được kiểm soát.

Streaming đọc theo từng chunk:

    HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        byte[] buffer = new byte[8192];
        int count;
        while ((count = body.read(buffer)) != -1) {
            processChunk(buffer, count);
        }
    }

Bộ nhớ cho buffer ví dụ gần 8 KiB cộng với trạng thái parser và object ứng dụng. Payload 10 MB hay 2 GB không cần được giữ nguyên trong heap cùng lúc, miễn là processChunk không tích lũy dữ liệu vô hạn.

### 2.1. Streaming là pipeline

Một pipeline có thể được hình dung:

    Socket / TLS
        |
        v
    HTTP client transport buffers
        |
        v
    Bounded application buffer
        |
        v
    Parser / transform
        |
        v
    File, database hoặc downstream sink

Mỗi tầng có thể có buffer riêng. Chỉ giới hạn buffer ở tầng ứng dụng chưa đủ nếu HTTP client, decompressor, parser hoặc sink cũng tích lũy dữ liệu không giới hạn.

### 2.2. Streaming không có nghĩa không dùng memory

HTTP client vẫn cần buffer cho socket, TLS, protocol framing, headers và body chunks. Parser có thể giữ trạng thái; TLS có thể có native buffers; direct ByteBuffer có thể nằm ngoài heap.

Mục tiêu là đặt giới hạn rõ cho từng phần và giữ tổng memory trong ngân sách khi concurrency tăng.

## 3. Vòng đời request-response và ownership của body

Một HTTP exchange có các bước chính:

1. Tạo request và body publisher.
2. Client lấy connection hoặc mở connection mới.
3. Gửi request headers và body.
4. Nhận response headers và status.
5. Body handler/subscriber nhận response body.
6. Ứng dụng đọc, xử lý, ghi hoặc bỏ body.
7. Body được consume/cancel/close; client hoàn tất hoặc giải phóng stream và có thể tái sử dụng connection theo implementation.
8. Request/response state và resource tạm được thu hồi.

Response body là tài nguyên có vòng đời. Nếu ứng dụng nhận InputStream rồi không đọc hoặc đóng, connection/stream có thể bị giữ và connection pool mất capacity. Với HTTP/2, một stream chưa hoàn tất còn có thể giữ stream-level flow-control state dù nhiều stream khác dùng chung TCP connection.

Cần xác định owner:
- Method tạo request sở hữu request-side source nếu nó mở file/stream.
- Component nhận response sở hữu response body và phải consume hoặc close.
- Async callback sở hữu resource cho tới khi completion/cancellation được xác nhận.
- Caller timeout không tự động chứng minh transport operation đã dừng.

### 3.1. Close response body kể cả khi status là lỗi

HTTP 4xx/5xx vẫn có response body. Nếu ứng dụng chỉ đóng body trên status 2xx, các lỗi có thể giữ connection hoặc stream.

Đọc một lượng nhỏ thông tin lỗi trong giới hạn, hoặc đóng body mà không cần consume toàn bộ. Không đọc body lỗi không giới hạn chỉ để ghi log.

## 4. Streaming request body với BodyPublisher

Java HttpClient cung cấp nhiều body publisher:

| Publisher | Cách hoạt động | Khi phù hợp |
|---|---|---|
| ofString() | Tạo body từ String trong memory | Payload text nhỏ, đã có sẵn |
| ofByteArray() | Phát byte array có sẵn | Payload nhỏ và có giới hạn |
| ofFile() | Đọc body từ file | Upload file lớn |
| ofInputStream() | Lấy stream từ Supplier | Nguồn dữ liệu đọc tuần tự |
| noBody() | Không có body | GET hoặc request không body |

Ví dụ upload file:

    HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(path))
        .build();

ofFile() cho phép client đọc file theo luồng thay vì yêu cầu ứng dụng đọc toàn bộ file vào byte array trước khi gửi.

### 4.1. BodyPublisher từ InputStream

Khi nguồn không phải file tĩnh, có thể dùng supplier:

    HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(path);
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        });

Supplier cần cung cấp stream mới cho mỗi subscription nếu publisher có thể được subscribe lại. Không trả cùng một InputStream đã đọc tới EOF cho một lần gửi lại.

Kiểm tra hợp đồng của HTTP client đang dùng về việc đóng stream được supplier cung cấp và xử lý cancellation. Với publisher tự viết, owner phải đóng nguồn khi gửi xong, lỗi hoặc bị cancel.

### 4.2. Request body repeatability và retry

Một request body đọc từ file có thể được tạo lại bằng cách mở file mới. Một stream one-shot từ socket, pipe hoặc generator có thể không phát lại được.

Nếu client retry hoặc redirect cần subscribe lại publisher, nguồn phải có khả năng tạo lại nội dung tương đương. Nếu không, retry có thể gửi body rỗng hoặc thiếu dữ liệu.

Không retry request có side effect chỉ vì body repeatable. Cần idempotency key hoặc semantics nghiệp vụ cho phép gửi lại.

### 4.3. Content-Length và streaming

Nếu publisher biết độ dài body, nó có thể công bố content length. Nếu độ dài không biết trước, giao thức và client sẽ chọn cách framing phù hợp.

HTTP/1.1 có thể dùng chunked transfer coding khi body length không biết trước. HTTP/2 dùng DATA frames và flow control, không dùng chunked transfer coding của HTTP/1.1. Không tự đặt Content-Length sai để ép streaming; khai báo lớn hơn hoặc nhỏ hơn dữ liệu thật có thể làm request lỗi hoặc treo.

## 5. Streaming response với BodyHandler

Java HttpClient có các body handler phổ biến:

| BodyHandler | Kết quả | Đặc điểm memory |
|---|---|---|
| ofByteArray() | byte[] | Tích lũy toàn bộ body trong heap |
| BodyHandlers.ofString() | String | Tích lũy và decode toàn bộ body |
| ofInputStream() | InputStream | Ứng dụng đọc dần |
| ofFile(path) | Path | Ghi body ra file |
| BodyHandlers.ofPublisher() | Publisher của các buffer | Consumer điều khiển demand |

### 5.1. ofInputStream()

Mẫu xử lý:

    HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        if (response.statusCode() >= 400) {
            readBoundedErrorBody(body, 16 * 1024);
            return;
        }

        streamToSink(body, output);
    }

BodyHandler này cho phép response được trả về khi stream body sẵn sàng theo contract của client. Ứng dụng phải đọc hoặc đóng stream. Không giữ InputStream trong cache hoặc trả nó cho caller mà không xác định ai sẽ đóng.

### 5.2. ofFile()

Nếu cần lưu response lớn xuống disk:

    HttpResponse<Path> response =
        client.send(
            request,
            HttpResponse.BodyHandlers.ofFile(temporaryPath)
        );

Client ghi body vào file. Heap không cần giữ toàn bộ payload, nhưng disk usage, FD, permission, temp-file cleanup và giới hạn dung lượng vẫn cần quản lý.

Với dữ liệu cần publish an toàn, ghi vào temporary file rồi kiểm tra status, size/checksum và move sang target theo policy. Nếu response lỗi hoặc ghi thất bại, xóa temp file trong finally.

### 5.3. ofPublisher()

ofPublisher() cung cấp Flow.Publisher cho response body. Subscriber nhận dữ liệu theo các chunk và điều khiển số lượng chunk muốn nhận tiếp qua Subscription.request(n).

Cách này hữu ích khi cần backpressure rõ ràng hoặc tích hợp reactive pipeline. Subscriber phải xử lý onError, onComplete và cancellation, đồng thời không giữ các chunk trong một collection vô hạn.

## 6. Giới hạn số byte thực tế

Content-Length có thể thiếu, sai hoặc chỉ mô tả kích thước ở một tầng truyền tải. Với chunked transfer hoặc HTTP/2, body vẫn có thể đến mà không có Content-Length đáng tin cậy.

Luôn đếm số byte thực tế đã nhận ở tầng ứng dụng:

    static long copyBounded(
            InputStream input,
            OutputStream output,
            long maxBytes) throws IOException {
        byte[] buffer = new byte[16 * 1024];
        long total = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Response body exceeds limit");
            }
            output.write(buffer, 0, count);
            total += count;
        }
        return total;
    }

Phép so sánh count > maxBytes - total tránh cộng vượt giới hạn trước khi kiểm tra. Hàm trên giới hạn byte ghi ra sink; nó không tự đóng input/output vì ownership thuộc caller.

### 6.1. Đặt giới hạn riêng theo loại payload

Có thể cần nhiều ngưỡng:
- Maximum request body bytes.
- Maximum response body bytes.
- Maximum decoded/decompressed bytes.
- Maximum error body bytes.
- Maximum record, line hoặc JSON token size.
- Maximum upload size theo tenant.
- Maximum temporary disk size.

Một giới hạn chung cho mọi endpoint có thể quá nhỏ với upload hợp lệ hoặc quá lớn với endpoint chỉ nhận metadata.

### 6.2. Kiểm tra sớm và kiểm tra thực tế

Nếu Content-Length hiện diện và lớn hơn giới hạn, có thể từ chối trước khi đọc body. Nhưng vẫn phải đếm byte thực tế trong quá trình stream vì header không phải bằng chứng tuyệt đối.

Với upload, có thể kiểm tra header ở ingress, nhưng body publisher hoặc server có thể vẫn phát nhiều byte hơn. Tầng đọc cuối cùng phải enforce hard limit.

## 7. Streaming parser: không gom toàn bộ payload sau khi đọc

Đọc response theo chunk nhưng sau đó nối mọi chunk vào StringBuilder hoặc List<byte[]> vẫn là buffering toàn bộ.

Đối với JSON lớn, dùng parser streaming/token-based để xử lý từng field hoặc record. Với CSV, đọc từng dòng và xử lý xong thì bỏ reference tới dòng đó. Với archive, giải nén từng entry vào sink có giới hạn.

Cần để ý:
- Một JSON string field đơn lẻ có thể rất lớn dù parser streaming.
- Một dòng CSV không giới hạn có thể tạo String rất lớn.
- Một archive có thể có số entry hoặc tổng dung lượng giải nén rất lớn.
- Parser có thể giữ object graph nếu ứng dụng lưu mọi record vào collection.

Giới hạn record size, nesting depth, số entry và tổng decoded bytes. Streaming ở tầng network không tự giới hạn memory của tầng parse.

## 8. Backpressure và Flow API

Backpressure là cách consumer báo cho producer tốc độ dữ liệu mà nó có thể tiếp nhận. Trong Java Flow API, Subscriber nhận Subscription và gọi request(n) để yêu cầu n item.

Một subscriber nên chỉ request chunk tiếp theo sau khi chunk hiện tại đã được xử lý hoặc chuyển giao vào một queue có giới hạn:

    onSubscribe(subscription):
        giữ subscription
        subscription.request(1)

    onNext(chunk):
        xử lý chunk trong bounded buffer/sink
        sau khi xử lý xong:
            subscription.request(1)

    onError(error):
        cleanup resource và báo lỗi

    onComplete():
        flush sink và đóng resource

Đây là pseudocode mô tả nguyên tắc. Implementation thật cần xử lý cancel, exception trong onNext và thread-safety theo Flow contract.

### 8.1. Không request vô hạn rồi queue vô hạn

Nếu subscriber gọi request(Long.MAX_VALUE) nhưng downstream chậm, publisher có thể đẩy dữ liệu nhanh hơn khả năng xử lý. Nếu ứng dụng đệm mọi item vào unbounded queue, memory tăng theo payload và thời gian chậm.

Dùng bounded queue và chỉ request thêm khi còn capacity. Khi queue đầy, dừng demand; khi downstream xử lý xong, request tiếp.

### 8.2. Không block event loop bằng công việc nặng

Nếu HTTP client dùng event loop, không thực hiện database query, blocking file write hoặc CPU-intensive transform trực tiếp trong callback của event loop. Offload sang executor có queue hữu hạn và chỉ yêu cầu thêm dữ liệu khi downstream đã sẵn sàng.

Nếu queue đầy, phải có policy: pause demand, reject, cancel hoặc shed load. Không dùng unbounded executor để che giấu downstream chậm.

## 9. Tính ngân sách memory theo concurrency

Một request streaming thường giữ buffer và state cố định. Nhưng tổng memory phụ thuộc số request đồng thời.

Một mô hình gần đúng:

    M_peak
      ≈ C × (B_transport + B_application + B_parser + M_request_state)
        + Q × B_queued_item
        + M_shared

Trong đó:
- C là số request/response đang xử lý đồng thời.
- B_transport là buffer phía HTTP/TLS/client.
- B_application là buffer copy/transform.
- B_parser là state và buffer của parser.
- Q là số item đang chờ trong queue.
- B_queued_item là kích thước trung bình của mỗi item được giữ.
- M_shared là cache, connection pool và cấu trúc dùng chung.

Ví dụ, 200 request cùng giữ 256 KiB buffer ứng dụng đã cần khoảng 50 MiB, chưa tính transport, parser, TLS, object graph và queue. Nếu mỗi request lại buffer body 20 MiB, tổng memory sẽ vượt xa ngân sách.

### 9.1. Giới hạn cả concurrency lẫn buffer

Có thể giảm memory bằng:
- Giới hạn số exchange đang xử lý.
- Dùng buffer nhỏ nhưng đủ hiệu quả.
- Giới hạn queue depth.
- Giới hạn số stream đang parse/ghi.
- Giới hạn số request mỗi tenant hoặc dependency.
- Đặt timeout để không giữ state vô hạn.

Chỉ giảm buffer size mà không giới hạn concurrency vẫn có thể tạo tổng memory lớn.

### 9.2. Heap và off-heap

ByteArrayInputStream, byte[], String và object parser thường nằm trong heap. Direct ByteBuffer, TLS/native buffers và socket buffers có thể tiêu thụ off-heap hoặc kernel memory.

Theo dõi heap usage, direct buffer pool, process RSS và container memory. Một heap ổn định không chứng minh HTTP streaming không gây memory pressure.

## 10. Queue và admission control cho HTTP exchange

HTTP client có thể có hàng đợi nội bộ, connection pool, pending acquisition và request đang gửi. Ứng dụng cũng có thể có queue riêng trước khi gọi client.

Nếu producer tạo quá nhiều request async, mỗi request có thể giữ request object, body source, callback, tracing context và buffer. Giới hạn concurrency trước khi submit hoặc trước khi bắt đầu stream.

Một mô hình:

    Semaphore inFlight = new Semaphore(100);

    if (!inFlight.tryAcquire()) {
        throw new ClientOverloadedException();
    }

    try {
        sendAndConsumeResponse(request);
    } finally {
        inFlight.release();
    }

Với async operation, không release permit ngay sau khi gửi request. Giữ permit tới khi response body được consume/closed hoặc operation bị cancel và cleanup hoàn tất.

Nếu permit đại diện connection, giữ theo vòng đời connection; nếu đại diện exchange, giữ theo vòng đời request-response. Đặt semantics rõ để không nhầm active request với socket pool size.

### 10.1. Bounded queue và load shedding

Nếu downstream chậm, bounded queue sẽ đầy. Chọn chính sách:
- Từ chối request mới sớm.
- Backpressure producer.
- Giảm concurrency.
- Chỉ giữ một số công việc ưu tiên.
- Ghi job vào durable queue nếu nghiệp vụ cho phép.

Không giữ body lớn trong queue chờ. Nếu cần queue payload, lưu reference tới file/object storage hoặc stream source có lifecycle rõ, không giữ toàn bộ byte array.

## 11. Timeout và deadline của body streaming

Các timeout khác nhau bảo vệ những giai đoạn khác nhau:

| Timeout | Bảo vệ |
|---|---|
| Connect timeout | Thời gian thiết lập kết nối |
| Response/header timeout | Thời gian chờ response theo semantics client |
| Body read/inactivity timeout | Khoảng thời gian không nhận được byte |
| Total deadline | Tổng thời gian từ lúc bắt đầu đến khi body hoàn tất |
| Processing deadline | Thời gian parse/ghi/xử lý downstream |
| Idle connection timeout | Connection không có hoạt động |

Java HttpClient có connectTimeout ở HttpClient và timeout trên HttpRequest. Tuy nhiên, với BodyHandlers.ofInputStream(), response có thể được trả về khi body stream đã sẵn sàng trước khi ứng dụng đọc hết body. Không giả định request timeout luôn giới hạn toàn bộ thời gian tiêu thụ stream; cần kiểm tra semantics của client/JDK và áp dụng deadline/read timeout phù hợp cho giai đoạn đọc body.

Dùng deadline tổng dựa trên monotonic clock, ví dụ System.nanoTime(), rồi truyền thời gian còn lại xuống các tầng. Không cộng nhiều timeout độc lập khiến tổng thời gian vượt SLA.

### 11.1. Slow response và slow consumer

Server có thể gửi một byte mỗi vài giây để giữ request sống lâu. Hoặc downstream ghi file/database chậm khiến consumer không đọc kịp.

Đặt body inactivity timeout, total deadline và giới hạn số stream đồng thời. Nếu consumer chậm, backpressure phải dừng demand thay vì buffer thêm vô hạn.

## 12. Cancellation và cleanup của streaming body

Khi caller hủy request, phải xử lý cả transport và body source/sink:

- Request upload đang đọc file: đóng source khi publisher bị cancel theo API contract.
- Response InputStream đang được đọc: đóng stream và dừng consumer.
- Flow subscription: gọi cancel() và dọn buffer/queue.
- Async file sink: chờ operation kết thúc hoặc cancel theo contract rồi đóng channel.
- Temporary file: xóa nếu chưa publish.
- Semaphore permit: trả đúng một lần sau khi operation không còn giữ resource.
- Callback: không tiếp tục dùng buffer/channel sau cleanup.

Future.cancel(true) hoặc CompletableFuture.cancel(true) không bảo đảm mọi HTTP client đều interrupt thread hoặc dừng I/O underlying theo cùng cách. Dùng cancellation API của client, subscription.cancel(), đóng response stream và timeout phù hợp.

### 12.1. Caller timeout không phải body completion

Nếu caller hết thời gian chờ nhưng body reader vẫn đang chạy, response body vẫn còn owner và resource. Không release permit, đóng shared sink hoặc xóa temp file trước khi consumer đã dừng.

Dùng một state machine hoặc completion signal để bảo đảm cleanup diễn ra đúng một lần và chỉ sau khi operation kết thúc.

## 13. Retry, redirect và replay body

Retry có thể tạo thêm tải và yêu cầu body được phát lại. Trước khi retry, cần xác định:

- Method có idempotent không?
- Server có thể đã xử lý request trước khi connection đứt không?
- Request body có thể tạo lại chính xác không?
- Response body cũ đã được đóng chưa?
- Deadline còn đủ không?
- Retry budget và backoff có giới hạn không?

Một InputStream one-shot không thể tự phát lại sau khi đã đọc một phần. Với file upload, mở stream mới từ file cho mỗi lần attempt. Với dữ liệu được sinh động, cần lưu tạm hoặc có generator deterministic.

Với POST tạo giao dịch, dùng idempotency key hoặc cơ chế deduplication phía server trước khi retry. Không retry vô hạn vì downstream quá tải có thể tạo retry storm.

## 14. Spooling response lớn xuống temporary file

Nếu cần lưu payload lớn, ghi stream trực tiếp vào file tạm thay vì heap:

    Path temporary = Files.createTempFile(tempDirectory, "download-", ".part");
    boolean published = false;

    try {
        HttpResponse<Path> response =
            client.send(request, HttpResponse.BodyHandlers.ofFile(temporary));

        if (response.statusCode() / 100 != 2) {
            throw new IOException("Unexpected HTTP status");
        }

        long size = Files.size(temporary);
        if (size > maxBytes) {
            throw new IOException("Downloaded file exceeds limit");
        }

        verifyChecksum(temporary);
        Files.move(
            temporary,
            destination,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }

Đây là skeleton minh họa. Nếu cần enforce byte limit ngay trong lúc ghi, dùng BodySubscriber/custom sink đếm bytes hoặc kiểm tra stream trước khi ghi; kiểm tra size sau khi tải xong chỉ phát hiện quá giới hạn sau khi disk đã tiêu thụ dung lượng.

### 14.1. Disk cũng cần budget

Streaming xuống file giảm heap nhưng tăng disk I/O và temporary storage. Đặt max bytes mỗi response, tổng quota temp directory, số download đồng thời, cleanup khi lỗi/cancel/restart và TTL/scavenger cho orphan temp file.

Temp file nên nằm trên filesystem phù hợp với destination nếu cần atomic move. Không publish file chưa verify.

## 15. Giới hạn payload, decompression và parser abuse

Content-Length không đáng tin cậy trong mọi trường hợp. Với compressed response, số byte truyền trên mạng có thể nhỏ hơn nhiều so với số byte sau giải nén.

Để tránh payload expansion:
- Giới hạn bytes thực tế sau decompression.
- Giới hạn kích thước file giải nén.
- Giới hạn số archive entry và tổng expanded bytes.
- Giới hạn số record, độ dài field và độ sâu JSON/XML.
- Dừng đọc ngay khi vượt giới hạn.
- Không ghi toàn bộ body lỗi vào log.

Nếu client tự động giải nén, xác định body handler nhận dữ liệu compressed hay decoded theo thư viện. Đặt limit ở tầng sau giải nén để bảo vệ heap/disk thực tế; có thể cần thêm giới hạn wire bytes để bảo vệ network.

## 16. HTTP/2 multiplexing và giới hạn stream

HTTP/2 có thể multiplex nhiều logical streams trên một TCP connection. Vì vậy, số request đồng thời không bằng số socket/FD. Một connection có thể mang nhiều stream, nhưng mỗi stream vẫn giữ state, flow-control window, request/response buffers và có thể tiêu thụ memory.

Cần giới hạn concurrent streams theo origin/client, số exchange đang xử lý, buffer và queue theo stream, tổng connection và socket, request body và response body lifetime.

Flow control của HTTP/2 hoạt động ở connection và stream level. Consumer không đọc response body có thể làm stream bị giữ và ảnh hưởng window; client/server cần xử lý cancel/reset đúng cách. Không dùng số TCP connection làm đại diện duy nhất cho tải HTTP.

## 17. Quan sát và kiểm thử streaming

Metric hữu ích:

- Request/response body bytes.
- Số stream đang hoạt động và số stream bị hủy.
- Số response body chưa được consume/close.
- Buffer pool usage và direct memory.
- Heap, RSS và container memory.
- Số request in-flight, pending và rejected.
- Queue depth và thời gian chờ admission.
- Time to headers, body duration và body idle time.
- Throughput và downstream processing rate.
- Số payload vượt giới hạn.
- Temp disk usage và file cleanup failure.
- Connection pool active/idle/pending và socket count.

### 17.1. Test payload lớn

Dùng server test phát response lớn hơn heap budget dự kiến. Xác nhận client xử lý theo chunk và không tạo byte array/String chứa toàn bộ body.

Theo dõi heap, allocation rate, RSS và temp disk. Test nên chạy trong process riêng hoặc có baseline ổn định để giảm nhiễu từ JVM và test framework.

### 17.2. Test slow producer và slow consumer

- Server gửi chậm: xác nhận body idle/total timeout hoạt động.
- Sink ghi chậm: xác nhận backpressure làm demand giảm.
- Queue đầy: xác nhận producer pause/reject thay vì memory tăng.
- Consumer lỗi: xác nhận subscription cancel, body close và permit release.
- Client cancel: xác nhận server-side request dừng theo protocol/client behavior.

### 17.3. Test cancellation và retry

Kiểm tra cancel trước khi body bắt đầu, trong upload, trong download, khi sink lỗi và khi timeout chạy đua với completion. Dùng latch/barrier thay cho sleep để điều khiển mốc.

Với retry, xác nhận mỗi attempt có source mới, response body attempt cũ được đóng và idempotency được bảo vệ. Kiểm tra số request thực tế server nhận để phát hiện retry trùng.

## 18. Những lỗi thường gặp

1. Dùng ofByteArray() hoặc ofString() cho payload không giới hạn.
2. Đọc streaming rồi gom tất cả chunk vào List hoặc ByteArrayOutputStream.
3. Không đóng InputStream response khi status là 4xx/5xx.
4. Giữ response body sau khi caller đã trả về mà không có owner.
5. Dùng unbounded queue giữa network và consumer.
6. Gọi request(Long.MAX_VALUE) rồi để downstream xử lý chậm.
7. Offload callback vào executor không giới hạn.
8. Chỉ tin Content-Length mà không đếm byte thực tế.
9. Không giới hạn bytes sau decompression.
10. Không giới hạn concurrency nên tổng buffer vượt heap budget.
11. Retry request với InputStream one-shot đã đọc một phần.
12. Retry POST không có idempotency protection.
13. Nghĩ Future.cancel(true) luôn dừng HTTP I/O underlying.
14. Dùng HttpRequest timeout như body read timeout mà không kiểm tra semantics.
15. Ghi file tạm không có quota hoặc cleanup khi cancel.
16. Dùng HTTP/2 stream count như số socket.
17. Đóng shared channel/sink khi async consumer khác vẫn đang dùng.
18. Không đo response body duration và số body chưa được close.

## 19. Checklist thiết kế và review

Khi triển khai HTTP streaming, hãy xác nhận:

1. Payload có giới hạn theo endpoint và tenant.
2. Request body publisher không yêu cầu giữ toàn bộ upload trong heap.
3. Response body handler phù hợp: byte array/string chỉ cho payload nhỏ có cap.
4. InputStream/Publisher được consume hoặc close/cancel trong mọi đường.
5. Byte count thực tế được kiểm tra, kể cả khi thiếu Content-Length.
6. Có giới hạn decoded/decompressed bytes và parser record size.
7. Buffer size, queue depth và concurrency được tính vào một memory budget.
8. Backpressure truyền tới producer hoặc có policy reject/load shed.
9. Event loop không chạy blocking/CPU work nặng.
10. Timeout connect, headers, body inactivity, total deadline và processing được phân biệt.
11. Cancellation dừng operation và cleanup source/sink theo contract.
12. Permit chỉ được release sau khi body/resource lifecycle kết thúc.
13. Retry chỉ dùng khi method/body có semantics replay an toàn.
14. Response body của cả success và error đều được đóng.
15. Payload lớn được spool xuống temp file có quota và cleanup.
16. HTTP/2 stream concurrency được giới hạn riêng với socket count.
17. Có metric cho body bytes, active streams, memory, queue, timeout và cleanup.
18. Test payload lớn, slow network, slow sink, cancellation, retry và overload.

Streaming request-response giữ memory ổn định khi mỗi tầng có buffer hữu hạn, số operation đồng thời bị giới hạn và consumer điều khiển được tốc độ nhận dữ liệu. Hãy chọn publisher/handler theo kích thước payload, đếm byte thực tế, đóng body đúng owner và dùng backpressure thay cho queue vô hạn. Kết hợp memory budget với timeout, cancellation và retry policy để HTTP client không biến payload lớn hoặc downstream chậm thành heap exhaustion và resource leak.

