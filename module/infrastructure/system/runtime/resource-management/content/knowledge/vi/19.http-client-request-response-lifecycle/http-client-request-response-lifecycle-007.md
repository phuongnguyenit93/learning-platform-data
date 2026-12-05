# Hủy HTTP request và theo dõi tài nguyên còn hoạt động

Một HTTP request không kết thúc chỉ vì caller ngừng chờ kết quả. Request có thể đang chờ connection, đang gửi body, đã tới server, đã nhận response headers nhưng body vẫn chưa được đọc hết, hoặc đã hoàn tất ở client trong khi server vẫn đang xử lý công việc phía sau. Mỗi giai đoạn có thể giữ tài nguyên khác nhau: socket, connection-pool slot, stream HTTP/2, buffer, response body, file, executor task và object graph trong heap.

Hủy request vì timeout hoặc user cancel là một yêu cầu dừng công việc best-effort. Nó không tự động rollback tác động đã xảy ra ở server, cũng không chứng minh mọi tài nguyên đã được giải phóng. Ứng dụng cần theo dõi vòng đời exchange, đóng response body, xử lý race giữa cancel và response arrival, và chỉ trả lại concurrency budget khi operation thực sự không còn sử dụng tài nguyên được bảo vệ.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học tập trung vào việc hủy HTTP request và quản lý tài nguyên còn hoạt động: request future, response body, connection reuse, executor, timeout/deadline, cancellation, retry, shutdown và metrics trong JVM/container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả các giai đoạn trong vòng đời HTTP request-response.
- Phân biệt request timeout, connect timeout, caller wait timeout và cancellation.
- Dùng sendAsync() và CompletableFuture để quản lý request bất đồng bộ.
- Hiểu cancel(true) là nỗ lực hủy exchange và không bảo đảm server đã dừng xử lý.
- Đóng response body và quản lý BodyHandler theo đúng ownership.
- Phát hiện trường hợp future đã hoàn tất nhưng response body vẫn còn mở.
- Xử lý race giữa cancellation, response arrival và body consumption.
- Quản lý request đang hoạt động, executor và connection pool.
- Thiết kế retry có deadline, idempotency và cleanup đúng thứ tự.
- Dừng nhận request mới và đóng tài nguyên khi shutdown.
- Theo dõi in-flight exchange, body đang mở, timeout, cancellation và FD.

## 1. HTTP exchange giữ những tài nguyên nào?

Một request đi qua nhiều giai đoạn. Tùy HTTP version, TLS, connection reuse và BodyHandler, một số giai đoạn có thể diễn ra trên connection đã tồn tại hoặc trên stream logic được multiplex.

~~~mermaid
flowchart TD
    A["Admit request"] --> B["Acquire/reuse connection"]
    B --> C["Send headers and request body"]
    C --> D["Receive response headers"]
    D --> E["Consume response body"]
    E --> F["Close/complete body"]
    F --> G["Release exchange state"]
    G --> H["Connection reusable or closed"]
~~~

Các tài nguyên có thể tồn tại trong từng giai đoạn:

| Giai đoạn | Tài nguyên thường liên quan |
|---|---|
| Admission và queue | Request object, deadline, callback, semaphore permit |
| DNS/connect/TLS | Socket, file descriptor, connect task, TLS buffers |
| Gửi request | Connection hoặc HTTP/2 stream, request body publisher, upload buffer |
| Chờ response headers | In-flight exchange, connection/stream, timeout task |
| Đọc response body | InputStream hoặc Publisher subscription, byte buffers, file output |
| Callback/parse | Executor task, decoded object graph, application buffers |
| Cleanup | Response body close, stream reset/connection release, registry removal |

Không có một counter duy nhất trong HttpClient thể hiện đầy đủ tất cả các tài nguyên này. Ứng dụng cần theo dõi exchange và body ở các ranh giới phù hợp.

### 1.1. Future hoàn tất không phải lúc nào cũng đồng nghĩa body đã được tiêu thụ

Với BodyHandlers.ofString() hoặc ofByteArray(), body được tích lũy trước khi response được trả về cho caller; điều này có thể tiêu thụ nhiều heap.

Với BodyHandlers.ofInputStream(), response có thể được trả về khi headers và InputStream đã sẵn sàng, trong khi body vẫn đang được đọc. Future của sendAsync() có thể hoàn tất nhưng stream vẫn mở và connection/stream vẫn đang được sử dụng.

Với BodyHandlers.ofPublisher(), caller nhận publisher để subscribe và tiêu thụ dữ liệu theo backpressure. Việc response object đã sẵn sàng không có nghĩa subscriber đã nhận hết body.

Vì vậy, cần theo dõi ít nhất hai lifecycle riêng:

- **Exchange lifecycle:** request được gửi, response/error/cancellation được xác định.
- **Body lifecycle:** response body được tiêu thụ, hủy hoặc đóng và resource liên quan được giải phóng.

## 2. Timeout và cancellation là các khái niệm khác nhau

### 2.1. Connect timeout

HttpClient.Builder.connectTimeout() giới hạn thời gian thiết lập kết nối khi cần tạo connection mới. Nó không phải timeout tổng của request và không áp dụng theo cùng cách cho connection đã được tái sử dụng từ pool.

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

### 2.2. Request timeout

HttpRequest.Builder.timeout() đặt giới hạn thời gian cho request theo contract của HttpClient:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();
~~~

Nếu response không đến trong thời gian cho phép, request có thể thất bại bằng HttpTimeoutException. Đây là timeout ở tầng HTTP client; không chứng minh server đã dừng công việc hoặc đã rollback.

Với handler streaming như ofInputStream(), response có thể được giao cho caller khi body stream mới sẵn sàng. Thời gian caller đọc và xử lý stream vì vậy cần deadline riêng; không giả định request timeout luôn giới hạn toàn bộ thời gian tiêu thụ body.

### 2.3. Caller wait timeout

Future.get(timeout, unit) chỉ giới hạn thời gian caller chờ kết quả:

~~~java
HttpResponse<String> response =
        future.get(500, TimeUnit.MILLISECONDS);
~~~

Nếu get() ném TimeoutException, future vẫn có thể đang chạy. Muốn yêu cầu hủy exchange, caller phải thực hiện hành động cancellation riêng, ví dụ future.cancel(true), và vẫn phải quản lý response body nếu response đã về trong một race.

CompletableFuture.orTimeout() và completeOnTimeout() thay đổi trạng thái completion mà caller quan sát. Không dùng chúng như bằng chứng rằng socket, request exchange hoặc server-side work đã dừng. Nếu cần hủy request thực tế, phải gọi cancellation trên future gắn với exchange và xử lý body lifecycle.

### 2.4. Deadline tổng

Request thường đi qua nhiều bước: admission, queue wait, connect, upload, response wait và body processing. Đặt timeout độc lập quá dài ở từng bước có thể khiến tổng thời gian vượt SLO.

Dùng một deadline monotonic và truyền thời gian còn lại xuống từng bước:

~~~java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(1200);

long remainingNanos = deadline - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofNanos(remainingNanos))
        .GET()
        .build();
~~~

Đây là ví dụ đơn giản cho một request. Trong pipeline thực tế, tính lại remaining time trước mỗi lần queue, retry hoặc gọi dependency tiếp theo. Không dùng currentTimeMillis() để đo duration vì wall clock có thể thay đổi.

## 3. Hủy request với HttpClient bất đồng bộ

sendAsync() trả về CompletableFuture<HttpResponse<T>>. Caller có thể giữ future để theo dõi exchange và yêu cầu hủy khi cần.

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, failure) -> {
    if (failure != null) {
        recordRequestFailure(failure);
        return;
    }
    processResponse(response);
});
~~~

### 3.1. cancel(true) là best-effort

~~~java
boolean cancellationAccepted = future.cancel(true);
~~~

Giá trị trả về cho biết future đã chuyển sang trạng thái canceled hay chưa; không phải xác nhận server đã dừng xử lý. Tùy thời điểm và protocol, HttpClient có thể hủy exchange, đóng connection HTTP/1.1 đang không thể tái sử dụng an toàn hoặc reset stream HTTP/2. Hành vi cụ thể phụ thuộc implementation và trạng thái exchange.

Các trường hợp cần phân biệt:

- Request chưa được gửi: client có thể loại bỏ công việc đang chờ.
- Request đang gửi body: upload có thể bị dừng giữa chừng.
- Server đã nhận request: server có thể vẫn xử lý dù client đã cancel.
- Response headers đã đến: body có thể đã tồn tại và cần đóng.
- Body đang được tiêu thụ: đóng stream hoặc cancel subscription để dừng nhận dữ liệu.
- Exchange đã hoàn tất: cancel có thể trả false vì future đã hoàn tất.

### 3.2. Server-side cancellation không được bảo đảm

HTTP client không có cách chung để chứng minh server đã hủy công việc nghiệp vụ. Server có thể đã ghi database, gửi message hoặc gọi dependency trước khi phát hiện client disconnect.

Với operation có side effect:

- Thiết kế idempotency key hoặc request ID để chống xử lý lặp.
- Cung cấp API status/cancel nghiệp vụ nếu cần dừng công việc server-side.
- Ghi nhận trạng thái operation độc lập với trạng thái kết nối HTTP.
- Không retry mù quáng chỉ vì client nhận timeout hoặc cancellation.

Cancel HTTP exchange và cancel business job là hai contract khác nhau.

## 4. Quản lý response body theo BodyHandler

BodyHandler quyết định cách response body được nhận và biểu diễn. Chọn handler phù hợp với kích thước body và lifecycle của consumer.

| BodyHandler | Cách giữ dữ liệu | Điểm cần quản lý |
|---|---|---|
| ofString() | Tích lũy toàn bộ thành String | Heap tăng theo kích thước body và decoding |
| ofByteArray() | Tích lũy toàn bộ thành byte[] | Có thể tạo bản sao/peak heap lớn |
| ofInputStream() | Trả InputStream để caller đọc | Caller phải đóng stream |
| ofFile(path) | Ghi body vào file | Theo dõi file hoàn chỉnh và xóa file lỗi |
| ofPublisher() | Phát các nhóm ByteBuffer | Subscriber phải demand, consume hoặc cancel |
| discarding() | Bỏ qua body | Phù hợp khi không cần payload |

### 4.1. ofString() và ofByteArray()

~~~java
HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray());

byte[] body = response.body();
process(body);
~~~

Đơn giản cho body nhỏ, có giới hạn rõ. Không dùng cho payload lớn hoặc không tin cậy nếu không có giới hạn kích thước, vì toàn bộ body được giữ trong heap trước khi xử lý.

Nếu cần parse JSON/XML lớn, cân nhắc stream parser hoặc ofInputStream() để xử lý tuần tự.

### 4.2. ofInputStream() phải được đóng

~~~java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    parseStreaming(body);
}
~~~

Đóng InputStream khi đọc xong, khi parse lỗi hoặc khi caller không còn cần body. Đọc tới EOF không thay thế việc close. Với HTTP/2, đóng body stream có thể hủy phần body còn lại của stream đó trong khi connection multiplex vẫn được giữ cho request khác; với HTTP/1.1, client có thể cần đóng connection nếu body không được tiêu thụ hết và không thể tái sử dụng an toàn.

Không giữ body stream trong field hoặc cache lâu dài mà không có owner và cleanup rõ.

### 4.3. ofFile() và file kết quả chưa hoàn chỉnh

~~~java
Path bodyFile = Files.createTempFile(tempDirectory, "http-body-", ".tmp");
HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(bodyFile));
~~~

BodyHandler ghi dữ liệu vào file thay vì materialize toàn bộ trong heap. Ứng dụng vẫn phải xác định ownership của file, xử lý lỗi body subscriber và xóa file dở dang nếu response thất bại hoặc task bị hủy.

Nếu file được dùng làm kết quả cuối, nên ghi vào temp path rồi xác minh/đóng hoàn tất trước khi publish bằng move phù hợp. Không để consumer đọc file trong khi body vẫn đang được ghi.

### 4.4. ofPublisher() và backpressure

Với BodyHandlers.ofPublisher(), caller nhận publisher của các nhóm ByteBuffer. Subscriber phải điều khiển demand qua Subscription.request(n) và hủy subscription khi không muốn nhận thêm dữ liệu.

Khi subscriber cancel:

- Ngừng yêu cầu thêm body chunks.
- Giải phóng hoặc bỏ các buffer đã nhận nhưng chưa dùng.
- Không giữ ByteBuffer trong queue không giới hạn.
- Theo dõi completion/error để kết thúc exchange state.

Nếu subscriber xử lý chậm, chỉ request thêm khi có capacity. Backpressure ở publisher không tự giới hạn object graph do ứng dụng đã copy ra ngoài.

### 4.5. discarding()

Nếu chỉ cần status/header và không cần payload, dùng BodyHandlers.discarding() để tránh giữ body trong heap. Tuy nhiên, body vẫn cần được nhận hoặc loại bỏ theo protocol trước khi exchange có thể hoàn tất và connection được tái sử dụng phù hợp.

## 5. Future hoàn tất nhưng body vẫn mở

Đây là một nguồn rò rỉ thường gặp với ofInputStream().

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

future.thenAccept(response -> {
    // Sai nếu không có owner đóng response.body().
    parseLater(response.body());
});
~~~

Future có thể hoàn tất khi InputStream đã được tạo. Nếu callback đưa stream vào queue rồi không có consumer hoặc cleanup, response body có thể giữ connection/stream và buffer trong thời gian dài.

Một lifecycle rõ hơn:

~~~java
future.thenAccept(response -> {
    try (InputStream body = response.body()) {
        parseStreaming(body);
    } catch (IOException e) {
        recordBodyFailure(e);
    }
});
~~~

Nếu chuyển body sang worker khác, chuyển ownership cho worker và chỉ gỡ tracking sau khi worker đóng stream. Không xóa request khỏi active registry ngay khi future complete nếu body vẫn còn hoạt động.

### 5.1. Tách counter exchange và body

Các metric nên tách:

- http_exchanges_in_flight: request chưa có terminal exchange result.
- http_response_bodies_open: body stream/publisher/file đang được tiêu thụ hoặc chờ cleanup.
- http_body_bytes_in_flight: lượng buffer/bytes ứng dụng đang giữ nếu đo được.
- http_callbacks_pending: callback/worker đang xử lý response.

Một future completed có thể giảm exchange counter nhưng body counter vẫn phải còn cho tới close/cancel.

## 6. Theo dõi request đang hoạt động

Một registry giúp shutdown và cancellation có mục tiêu. Mỗi request context nên chứa:

- Request ID/correlation ID.
- Future của exchange.
- Deadline.
- Cancellation requested flag.
- Response body handle hoặc subscription nếu đã có.
- Thời điểm bắt đầu và trạng thái terminal.

~~~java
final class ActiveExchange {
    final String id;
    final CompletableFuture<?> future;
    final long deadlineNanos;
    final AtomicBoolean cancelRequested = new AtomicBoolean();

    ActiveExchange(
            String id,
            CompletableFuture<?> future,
            long deadlineNanos) {
        this.id = id;
        this.future = future;
        this.deadlineNanos = deadlineNanos;
    }

    void cancel() {
        cancelRequested.set(true);
        future.cancel(true);
    }
}
~~~

Đây là khung tối thiểu cho exchange không thể hiện response body ownership. Với InputStream hoặc Publisher, context phải giữ thêm body handle/subscription và đóng/hủy nó khi cancel hoặc shutdown.

### 6.1. Gỡ registry ở đúng thời điểm

Với body đã được materialize hoàn chỉnh như byte[] hoặc String, có thể gỡ exchange tracking khi future hoàn tất và callback đã xử lý xong theo contract.

Với InputStream, Publisher hoặc body ghi file bất đồng bộ, giữ body tracking cho tới khi:

- InputStream được đóng.
- Publisher complete/error hoặc subscription cancel và buffers được giải phóng.
- File output hoàn tất hoặc bị hủy/xóa.

Không giữ request context sau terminal state nếu không còn tác vụ nào sử dụng nó; registry không được trở thành nguồn heap leak mới.

## 7. Race giữa cancellation và response arrival

Cancellation có thể xảy ra đồng thời với việc response được hoàn tất:

1. Thread A timeout và yêu cầu cancel.
2. Thread B nhận response headers và tạo InputStream.
3. Thread A kiểm tra body registry trước khi thread B thêm stream.
4. Thread B thêm stream sau khi cleanup của A đã chạy.

Nếu không đồng bộ, stream có thể không được đóng và body counter không giảm.

### 7.1. Dùng request context có state đồng bộ

Một cách tiếp cận là quản lý cancellation flag và body handle trong cùng context:

~~~java
final class BodyLease {
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final AtomicReference<InputStream> body =
            new AtomicReference<>();

    void install(InputStream stream) {
        if (cancelled.get()) {
            closeQuietly(stream);
            return;
        }

        body.set(stream);
        if (cancelled.get() && body.compareAndSet(stream, null)) {
            closeQuietly(stream);
        }
    }

    InputStream currentBody() {
        return body.get();
    }

    void cancel() {
        cancelled.set(true);
        InputStream stream = body.getAndSet(null);
        closeQuietly(stream);
    }

    void bodyConsumed(InputStream stream) {
        // Caller gọi sau khi đã đóng stream bằng try-with-resources.
        body.compareAndSet(stream, null);
    }

    private static void closeQuietly(InputStream stream) {
        if (stream == null) {
            return;
        }
        try {
            stream.close();
        } catch (IOException ignored) {
            // Production code nên ghi metric/log cleanup failure.
        }
    }
}
~~~

Ví dụ minh họa ý tưởng phối hợp race; production code nên dùng một wrapper close idempotent và ghi nhận close failure. Consumer chỉ đọc stream trong khi lease còn sở hữu nó, đóng stream bằng try-with-resources rồi gọi bodyConsumed() để gỡ reference. cancel() đóng stream đang được giữ.

### 7.2. Không để hai owner cùng quản lý body

Nếu body đã được chuyển sang worker, request context phải biết ownership đã chuyển. Caller không được đóng body trong khi worker vẫn đọc, trừ khi đang thực hiện cancellation đã được phối hợp. Dùng một lease hoặc state machine để đảm bảo close chỉ xảy ra khi operation kết thúc hoặc cancellation được chấp nhận theo policy.

## 8. Cancellation khi upload request body

Request body cũng có thể giữ resource:

- InputStream hoặc file source.
- FileChannel và file descriptor.
- ByteBuffer/direct buffer.
- Producer task đang tạo dữ liệu.
- Compression/serialization state.

Với BodyPublishers.ofFile(path), client đọc dữ liệu từ file theo publisher. Ứng dụng vẫn phải quyết định ai sở hữu file và khi nào có thể xóa. Không xóa file nguồn trong khi publisher còn đọc.

Với BodyPublishers.ofInputStream(supplier), supplier cung cấp stream cho request body. Nếu tự viết publisher hoặc supplier có state riêng, cần xác định ai đóng stream khi hoàn tất, lỗi hoặc subscription bị cancel. Không tạo một InputStream duy nhất rồi tái sử dụng cho nhiều lần subscribe/retry nếu stream không thể đọc lại.

### 8.1. Request body publisher tùy biến

Publisher cần tuân thủ Flow contract:

- Phát dữ liệu theo demand.
- Không phát thêm sau cancel.
- Đóng nguồn khi complete/error/cancel theo ownership contract.
- Không giữ queue ByteBuffer vô hạn.
- Không gọi subscriber tùy tiện từ thread blocking không được kiểm soát.

Nếu upload bị cancel giữa chừng, file/socket nguồn cần được đóng hoặc trả về owner thích hợp. Việc future bị cancel không thay thế cleanup của publisher do ứng dụng tự triển khai.

## 9. Connection pool và HTTP protocol

HttpClient quản lý connection reuse nội bộ. Ứng dụng thường không trực tiếp lấy từng pooled connection để đóng; thay vào đó, quản lý exchange và response body đúng lifecycle để client có thể tái sử dụng hoặc loại bỏ connection khi cần.

### 9.1. HTTP/1.1

HTTP/1.1 thường gắn một exchange đang hoạt động với một connection tại một thời điểm. Nếu response body chưa được tiêu thụ hết, client có thể không tái sử dụng connection đó an toàn và có thể phải đóng nó.

Đọc/đóng body đúng cách giúp connection quay lại pool nếu protocol và trạng thái exchange cho phép.

### 9.2. HTTP/2

HTTP/2 multiplex nhiều stream logic trên một connection. Cancel một exchange có thể reset stream tương ứng mà không đóng toàn bộ connection; các stream khác có thể tiếp tục.

Tuy vậy, stream body và buffers của request bị hủy vẫn cần cleanup. Một connection HTTP/2 còn mở không có nghĩa mọi stream đã được giải phóng.

### 9.3. Không tạo HttpClient cho từng request

HttpClient có thể tái sử dụng connection, TLS session và tài nguyên nội bộ. Tạo client mới liên tục làm giảm cơ hội reuse và có thể tăng socket, handshake, executor và native resource.

Thông thường, tạo một số lượng nhỏ client theo cấu hình/proxy/security boundary rồi tái sử dụng trong suốt vòng đời service.

## 10. Executor và callback lifecycle

HttpClient có thể dùng executor mặc định hoặc executor do ứng dụng cung cấp. Nếu cung cấp executor, ứng dụng cần quản lý vòng đời của executor đó.

~~~java
ExecutorService httpExecutor =
        new ThreadPoolExecutor(
                16,
                16,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(256),
                new ThreadPoolExecutor.AbortPolicy());

HttpClient client = HttpClient.newBuilder()
        .executor(httpExecutor)
        .build();
~~~

Không tạo executor cho từng request. Executor riêng có thể giúp cô lập callback/processing, nhưng phải có queue và concurrency limit.

### 10.1. Không block completion thread

Tránh chạy parse lớn, blocking database call hoặc chờ Future khác ngay trong callback completion:

~~~java
future.thenApplyAsync(
        response -> parseLargePayload(response.body()),
        boundedProcessingExecutor);
~~~

Với InputStream, callback chuyển stream sang worker phải chuyển ownership và đóng stream trong worker. Không để callback return rồi quên body.

### 10.2. Executor saturation

Nếu queue executor không giới hạn, response callback có thể tích lũy nhiều body và request context. Dùng bounded queue, rejection policy và admission control. Khi task bị reject, cleanup response body ngay nếu callback đã nhận ownership.

### 10.3. JDK 21+ và lifecycle của HttpClient

Từ JDK 21, HttpClient triển khai AutoCloseable và cung cấp lifecycle methods như close(), shutdown() và shutdownNow(). Có thể dùng close() khi service kết thúc để bắt đầu shutdown client theo contract của JDK.

Ở các JDK cũ hơn, HttpClient không có close() public API tương ứng. Không giả định có thể đóng pool nội bộ bằng một method không tồn tại; quản lý request/body/executor do ứng dụng sở hữu và để client sống theo phạm vi service.

Nếu cung cấp executor riêng, ứng dụng vẫn chịu trách nhiệm shutdown executor theo đúng thứ tự. Đừng shutdown executor trước khi các exchange/callback cần nó đã được drain hoặc hủy.

## 11. Retry và idempotency sau timeout/cancel

Timeout hoặc cancellation không chứng minh server chưa thực hiện request. Retry có thể tạo duplicate side effect.

Trước khi retry:

- Xác định HTTP method và semantics nghiệp vụ.
- Dùng idempotency key cho thao tác tạo/cập nhật có thể bị gửi lại.
- Kiểm tra server có hỗ trợ deduplication hoặc operation status không.
- Đóng response body cũ trước khi gửi retry.
- Trả concurrency permit cũ khi exchange/body thực sự kết thúc.
- Tính lại deadline tổng và giới hạn số lần retry.
- Dùng exponential backoff có jitter; không retry ngay trong vòng lặp.

GET/HEAD thường được thiết kế an toàn hơn để retry, nhưng server implementation vẫn có thể có side effect ngoài mong đợi. POST không tự nhiên trở thành idempotent chỉ vì client gửi cùng payload hai lần.

### 11.1. Không giữ permit qua backoff

Nếu semaphore bảo vệ số request đang in-flight tới partner API, trả permit sau khi response body đã đóng hoặc exchange đã được xác nhận kết thúc. Không giữ permit trong thời gian backoff giữa hai lần thử.

Mỗi retry acquire permit mới và tuân theo deadline, rate limit và concurrency limit.

### 11.2. Timeout của caller nhưng request vẫn chạy

Nếu caller chỉ dừng chờ bằng get(timeout) mà không cancel future, exchange có thể tiếp tục. Nếu release permit ngay khi caller timeout, ứng dụng có thể cho phép nhiều request hơn capacity thực tế.

Permit phải gắn với exchange/body owner, không gắn với thời gian caller chờ kết quả.

## 12. Shutdown service và dọn request còn hoạt động

Shutdown cần ngừng admission trước, sau đó drain hoặc cancel exchange đang hoạt động, đóng response bodies và dừng executor.

Một trình tự thường dùng:

1. Đánh dấu service không nhận request mới.
2. Từ chối hoặc xếp hàng có giới hạn các request mới.
3. Chờ active exchanges hoàn tất trong grace period.
4. Yêu cầu cancel exchange còn lại khi hết deadline.
5. Đóng InputStream response body và cancel Publisher subscriptions còn mở.
6. Dừng request body publishers và worker tasks theo ownership contract.
7. Gỡ active registry sau khi cleanup thực sự hoàn tất.
8. Shutdown executor do ứng dụng sở hữu.
9. Với JDK 21+, đóng HttpClient theo lifecycle API; ở JDK cũ, không gọi API close không tồn tại.
10. Chờ termination trong timeout và ghi nhận resource còn sót.

Không đóng HttpClient hoặc executor sau mỗi request. Chúng thuộc service lifecycle.

## 13. Observability: đo cả exchange lẫn resource

Theo dõi metrics ở nhiều lớp để phân biệt request chậm, body không được đóng, executor bão hòa và socket/connection leak.

| Metric | Ý nghĩa |
|---|---|
| Active exchanges | Số HTTP exchange đang chạy |
| Pending requests | Số request chờ admission/executor |
| Request duration | Thời gian từ submit tới terminal exchange result |
| Connect duration | Thời gian thiết lập connection mới |
| Time to response headers | Thời gian tới khi có response headers |
| Body consumption duration | Thời gian đọc body tới EOF/close |
| Open response bodies | Số InputStream/Publisher body còn hoạt động |
| Active uploads | Số request body publisher đang gửi |
| Cancellation requested/completed | Số lần yêu cầu hủy và trạng thái future |
| Timeout count by phase | Timeout ở admission/connect/request/body |
| Retry count | Số lần retry theo dependency/method |
| Executor active/queue/rejected | Mức tải và saturation của executor |
| Open file descriptors | Mức sử dụng FD của process |
| Heap/direct memory | Bộ nhớ giữ bởi payload và buffer |
| Body cleanup failures | Lỗi đóng stream/xóa file/cancel subscription |

### 13.1. Dấu hiệu body leak

- Future completed nhưng open_response_bodies không giảm.
- Active exchanges thấp nhưng socket/connection usage vẫn cao.
- Response body duration tăng và nhiều consumer không có terminal event.
- Thread hoặc worker đang chờ đọc body không có deadline.
- Heap/direct memory tăng theo số response body đang mở.

### 13.2. Dấu hiệu cancellation không hiệu quả

- Số cancellation requested tăng nhưng active exchanges không giảm.
- Worker tiếp tục parse/upload sau khi caller timeout.
- Request body publisher không nhận cancel hoặc không đóng nguồn.
- Server tiếp tục thực hiện operation sau client disconnect.

Kiểm tra cả client state và server operation status. Client future canceled chỉ là một phần bằng chứng.

### 13.3. Không giả định HttpClient public pool metrics

API HttpClient không cung cấp một bộ metric portable để đọc chính xác số connection trong pool nội bộ. Dùng application-level exchange/body metrics, OS file descriptor, JVM/JFR và metric của proxy/server để suy luận. Không dựa vào reflection hoặc internal implementation detail làm contract vận hành.

## 14. Ví dụ: async request có timeout và đóng body

Ví dụ sau dùng request timeout và sendAsync() với InputStream body. Response body được đóng trong try-with-resources trên processing executor; lỗi/cancellation được ghi nhận riêng.

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

CompletableFuture<HttpResponse<InputStream>> exchange =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

CompletableFuture<Void> processing = exchange.thenAcceptAsync(response -> {
    try (InputStream body = response.body()) {
        processStreaming(response.statusCode(), body);
    } catch (IOException e) {
        recordBodyFailure(e);
    }
}, boundedProcessingExecutor);

processing.whenComplete((ignored, failure) -> {
    if (failure != null) {
        recordProcessingFailure(failure);
    }
});
~~~

Trong production, cần lưu cả exchange future và processing future trong request context. Nếu caller cancel sau khi exchange future đã trả response, cancel exchange không tự đóng InputStream đang được worker đọc; cancellation path phải báo worker/đóng body theo một ownership protocol rõ ràng.

### 14.1. Timeout khi caller chờ

~~~java
try {
    processing.get(6, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    exchange.cancel(true);
    requestContext.requestCancellation();
    throw timeout;
}
~~~

get(timeout) chỉ giới hạn thời gian chờ của caller. exchange.cancel(true) yêu cầu hủy exchange; requestContext.requestCancellation() là nơi ứng dụng phối hợp body đang mở, worker và registry. Nếu processing đã sở hữu body, context phải đóng body hoặc báo worker dừng một cách an toàn.

Không dùng đoạn code này như một implementation đầy đủ của cancellation race; nó thể hiện các điểm cần điều phối. Production context phải xử lý trường hợp response đến cùng lúc với cancel, đảm bảo body được đóng đúng một lần và active tracking chỉ được gỡ sau cleanup.

## 15. Các lỗi thường gặp

- **Chỉ timeout Future.get():** caller ngừng chờ nhưng exchange có thể vẫn chạy.
- **Coi cancel(true) là server rollback:** server có thể đã thực hiện side effect.
- **Dùng orTimeout() như lệnh hủy HTTP:** future timeout không tự chứng minh resource đã dừng.
- **Không đóng ofInputStream() body:** connection/stream và buffers có thể bị giữ.
- **Xóa active registry khi future complete:** response body có thể vẫn đang mở.
- **Dùng ofByteArray() cho payload không giới hạn:** heap có thể tăng đột biến.
- **Bỏ qua Publisher subscription cancel:** body buffers và upstream work có thể tiếp tục.
- **Cancel exchange nhưng quên upload source:** file/InputStream publisher vẫn có thể giữ resource.
- **Retry trước khi đóng response cũ:** connection/body và permit bị giữ qua retry.
- **Retry POST sau timeout không có idempotency:** side effect có thể lặp.
- **Giữ semaphore permit trong backoff:** giảm concurrency budget khi không có exchange đang chạy.
- **Tạo HttpClient/executor cho từng request:** tăng connection, thread và native resource churn.
- **Shutdown executor quá sớm:** callback/body cleanup không còn worker để hoàn tất.
- **Cho rằng JDK cũ có HttpClient.close():** lifecycle API khác nhau theo JDK version.
- **Không xử lý cancellation race:** body đến sau cleanup và bị bỏ quên.
- **Chỉ theo dõi future count:** không phát hiện body, file hoặc worker còn hoạt động.

## 16. Quy trình thiết kế cancellation và resource tracking

**1. Xác định deadline.** Dùng deadline tổng và chia ngân sách cho admission, connect, request, body và processing.

**2. Chọn BodyHandler.** Chọn String/byte[] cho body nhỏ có giới hạn; InputStream/Publisher/file cho payload lớn hoặc streaming.

**3. Xác định owner.** Ghi rõ owner của exchange future, response body, request body source, file và executor task.

**4. Tạo request context.** Giữ request ID, deadline, future, cancellation flag và body handle/subscription.

**5. Xử lý cancel best-effort.** Cancel future và đồng thời dừng body/upload/worker theo contract; không suy luận server đã dừng.

**6. Xử lý race.** Đồng bộ response arrival với cancellation; nếu body đến sau khi cancel, đóng ngay.

**7. Đóng body.** Dùng try-with-resources hoặc subscription cancellation; không gỡ body tracking trước cleanup.

**8. Retry có kiểm soát.** Đóng body cũ, trả permit sau khi exchange kết thúc, xác minh idempotency và tính lại deadline.

**9. Shutdown có deadline.** Ngừng admission, drain/cancel, đóng body, dừng executor và đóng client theo JDK lifecycle.

**10. Quan sát.** Đối chiếu exchange, body, upload, executor, heap/direct memory và OS file descriptor.

## 17. Checklist vận hành

- [ ] Có deadline tổng cho request và timeout phù hợp từng phase.
- [ ] Phân biệt connect timeout, request timeout và caller wait timeout.
- [ ] Cancellation được xem là best-effort, không phải server rollback.
- [ ] Mỗi response body có owner và terminal cleanup.
- [ ] InputStream body được đóng trên success, error và cancellation.
- [ ] Publisher subscription có demand và cancel rõ ràng.
- [ ] File body được xóa nếu ghi thất bại hoặc task bị hủy.
- [ ] Active registry theo dõi body lâu hơn exchange future khi cần.
- [ ] Cancellation race giữa response arrival và cleanup đã được xử lý.
- [ ] Request body source được đóng theo ownership contract.
- [ ] Connection reuse và HTTP/1.1/HTTP/2 cancellation được hiểu đúng.
- [ ] Retry có idempotency, backoff và deadline tổng.
- [ ] Permit không bị giữ qua backoff hoặc sau khi resource đã kết thúc.
- [ ] HttpClient được tái sử dụng theo service lifecycle.
- [ ] Executor riêng có bounded queue và shutdown đúng thứ tự.
- [ ] JDK version được tính tới khi đóng HttpClient.
- [ ] Theo dõi active exchanges, open bodies, timeout, cancel, retry, FD và memory.
- [ ] Shutdown có grace period và deadline cuối.

Hủy HTTP request là một yêu cầu dừng exchange, không phải bằng chứng rằng mọi công việc và tài nguyên đã kết thúc. Theo dõi riêng exchange và response body, đóng stream/subscription/file đúng owner, xử lý race với cancellation và giữ deadline xuyên suốt retry giúp ngăn connection, buffer, worker và request context tồn tại quá lâu. Client, executor và connection pool cần được quản lý theo vòng đời service, còn side effect server-side cần contract idempotency hoặc cancellation riêng.
