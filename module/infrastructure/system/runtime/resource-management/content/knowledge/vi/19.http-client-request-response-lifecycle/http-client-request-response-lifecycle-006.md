# Phân biệt timeout lấy connection, kết nối, đọc và toàn request

Một HTTP request có thể phải chờ ở nhiều giai đoạn: chờ được nhận vào hệ thống, chờ connection hoặc HTTP/2 stream khả dụng, thiết lập kết nối TCP, thương lượng TLS, gửi request, chờ response headers, đọc response body và xử lý dữ liệu. Mỗi giai đoạn có nguyên nhân chậm và cách giải phóng tài nguyên khác nhau.

Không có một timeout đơn lẻ nào luôn bảo vệ toàn bộ vòng đời request. Pool acquisition timeout giới hạn thời gian chờ tài nguyên kết nối; connect timeout giới hạn việc thiết lập kết nối mới; read/response timeout giới hạn thời gian chờ dữ liệu theo semantics của client; total request timeout hoặc application deadline giới hạn thời gian từ đầu đến cuối. Cần hiểu chính xác thư viện đang dùng đo timeout ở đâu, nhất là khi response body được stream sau khi future đã hoàn tất.

## 1. Vòng đời của một HTTP request

Một request có thể đi qua các giai đoạn sau:

~~~text
Caller
  |
  v
Admission / application queue
  |
  v
Acquire connection or HTTP/2 stream
  |
  v
DNS / proxy / TCP connect
  |
  v
TLS handshake
  |
  v
Send request headers and body
  |
  v
Wait for response headers
  |
  v
Read response body
  |
  v
Consume / decode / persist body
  |
  v
Release or reuse connection
~~~

Một số giai đoạn có thể được thư viện gộp hoặc thực hiện song song. Ví dụ, client có thể tái sử dụng connection đã có nên không cần DNS, TCP connect hay TLS handshake. HTTP/2 có thể multiplex nhiều stream trên một connection, nên request mới có thể chờ stream capacity dù connection TCP đã tồn tại.

Timeout phải gắn với giai đoạn thực tế:
- Chờ admission hoặc queue của ứng dụng.
- Chờ connection lease hoặc stream slot.
- DNS và proxy resolution.
- TCP connection establishment.
- TLS handshake.
- Request upload.
- Chờ response hoặc khoảng idle giữa các lần đọc.
- Đọc hết response body.
- Toàn bộ operation, bao gồm retry và backoff.

## 2. Phân biệt các loại timeout

| Timeout | Bắt đầu tính khi nào? | Giới hạn điều gì? | Khi hết hạn thường gặp |
| --- | --- | --- | --- |
| Admission timeout | Khi request vào service | Chờ được nhận xử lý hoặc lấy permit | Quá tải cục bộ |
| Connection acquisition timeout | Khi cần lease connection/stream từ pool | Chờ tài nguyên kết nối khả dụng | Pool cạn hoặc connection bị giữ quá lâu |
| Connect timeout | Khi bắt đầu tạo kết nối mới | Thiết lập TCP/proxy connection theo client | Network, DNS/proxy hoặc server không phản hồi tùy implementation |
| TLS handshake timeout | Khi bắt đầu TLS handshake nếu được cấu hình riêng | Hoàn tất handshake | TLS peer hoặc certificate exchange chậm |
| Read/socket inactivity timeout | Khi một thao tác read chờ dữ liệu | Khoảng thời gian không nhận được dữ liệu | Peer ngừng gửi hoặc network bị treo |
| Response timeout | Theo định nghĩa của HTTP client | Chờ response theo semantics của thư viện | Không nhận response trong thời hạn |
| Total request timeout | Từ đầu operation đến kết quả cuối | Toàn bộ request/response theo phạm vi được định nghĩa | Tổng thời gian vượt SLA |
| Application deadline | Từ khi nhận công việc đến khi hoàn tất nghiệp vụ | Queue, HTTP, retry, xử lý body và bước tiếp theo | Hết ngân sách thời gian của caller |

Tên gọi giữa các thư viện không thống nhất. Có thư viện gọi timeout chờ connection là connection request timeout, có thư viện gọi là pending acquire timeout. Response timeout có thể là thời gian chờ headers hoặc khoảng idle khi đọc; cần xem API contract thay vì suy ra từ tên.

## 3. Admission timeout và connection acquisition timeout

Hai loại timeout này xảy ra trước khi request có thể gửi dữ liệu ra network, nhưng bảo vệ hai tài nguyên khác nhau.

### 3.1. Admission timeout

Admission control quyết định service có nhận thêm công việc hay không. Request có thể phải chờ:
- Semaphore hoặc concurrency permit.
- Bounded queue.
- Rate limiter.
- Giới hạn tenant.
- Giới hạn tổng số request in-flight.

Nếu service không còn capacity, chờ vô hạn sẽ giữ request context, payload, thread/virtual thread và có thể cả inbound socket. Đặt admission timeout hoặc từ chối sớm giúp bảo vệ heap và giảm backlog.

Admission timeout thuộc tầng ứng dụng; nó không phải connection pool timeout. Một request có thể được admission thành công rồi vẫn phải chờ connection.

### 3.2. Connection acquisition timeout

HTTP client thường tái sử dụng connection để giảm chi phí TCP/TLS handshake. Khi request cần connection, pool có thể:
- Cấp một connection idle phù hợp.
- Tạo connection mới nếu còn capacity.
- Chờ connection đang được request khác sử dụng trả về.
- Chờ HTTP/2 stream slot nếu connection đã đạt giới hạn concurrent streams.
- Từ chối khi pool hoặc pending queue đã đầy.

Connection acquisition timeout giới hạn thời gian chờ tài nguyên này. Nếu timeout quá dài, request có thể nằm trong queue trong khi deadline tổng đã gần hết. Nếu không giới hạn số waiter, pool queue cũng trở thành backlog giữ memory.

### 3.3. Vì sao pool có thể cạn?

Các nguyên nhân thường gặp:
- Response body chưa được đọc hết hoặc stream chưa được đóng.
- Connection bị giữ trong lúc ứng dụng xử lý CPU hoặc gọi dependency khác.
- Request upload/download chậm.
- Server downstream không trả response.
- Pool max per route thấp hơn concurrency thực tế.
- HTTP/2 stream capacity đã dùng hết.
- Connection bị đánh dấu không reusable hoặc đang đóng.
- Một số request giữ connection trong transaction hoặc callback quá lâu.

Timeout acquisition giúp request thoát khỏi hàng chờ, nhưng không sửa nguyên nhân connection bị giữ lâu. Cần theo dõi leased, available, pending và thời gian giữ connection.

### 3.4. JDK HttpClient không công khai pool acquisition timeout

Java java.net.http.HttpClient quản lý connection reuse nội bộ, nhưng API public không cung cấp cấu hình trực tiếp cho maximum pool size hoặc timeout chờ lease connection tương tự một số HTTP client khác. connectTimeout không phải pool acquisition timeout.

Nếu ứng dụng cần kiểm soát admission, có thể đặt semaphore hoặc bounded queue trước khi gọi HttpClient. Đây là giới hạn số operation in-flight ở tầng ứng dụng, không phải timeout lease connection nội bộ. Với thư viện có connection pool public, cấu hình connection acquisition/pending acquire timeout theo API của thư viện.

## 4. Connect timeout

Connect timeout giới hạn thời gian thiết lập một connection mới. Với TCP, quá trình này có thể phải chờ SYN/SYN-ACK hoặc proxy tunnel. Khi connection đã tồn tại và được tái sử dụng, connect timeout thường không được dùng vì không có kết nối mới cần thiết lập.

### 4.1. Connect timeout không phải read timeout

Connect timeout bảo vệ giai đoạn tạo connection. Nó không giới hạn thời gian server xử lý request sau khi connection đã thiết lập và cũng không nhất thiết giới hạn thời gian đọc response body.

Một service có thể connect trong 20 ms nhưng chờ response 10 giây. Tăng connect timeout không giải quyết trường hợp đó.

### 4.2. DNS và proxy cần xem xét riêng

Một số client tích hợp DNS resolution vào quá trình connect, một số có resolver hoặc timeout riêng. Không giả định connect timeout luôn bao phủ mọi trường hợp DNS lookup, proxy discovery hoặc proxy authentication.

Khi cần kiểm soát chặt, xác định:
- DNS resolver có timeout và retry riêng không?
- Proxy resolution có thể block không?
- Proxy CONNECT có timeout riêng không?
- TLS handshake có bị tính vào connect phase hay có cấu hình riêng?
- Có thể dùng địa chỉ đã resolve hoặc connection factory tùy chỉnh không?

Đo thời gian từng pha nếu thư viện cung cấp instrumentation. Nếu chỉ đo tổng connect duration, khó phân biệt DNS chậm với TCP handshake chậm.

### 4.3. TLS handshake

Sau TCP connect, HTTPS cần TLS handshake trước khi trao đổi HTTP application data. Handshake có thể chậm do network round trips, proxy, certificate validation hoặc server load.

Một số client tính handshake trong thời gian thiết lập connection; một số cung cấp TLS handshake timeout riêng. Hãy kiểm tra semantics đúng phiên bản thư viện. Không mặc định connect timeout và TLS timeout luôn tách biệt hoặc luôn được gộp.

## 5. Read timeout và socket inactivity timeout

Read timeout thường giới hạn thời gian một thao tác đọc chờ thêm dữ liệu. Trong nhiều API socket, đây là timeout cho một lần read hoặc khoảng thời gian không có byte mới, không phải tổng thời gian tải hết response.

Ví dụ server gửi một chunk mỗi 900 ms và read timeout là 1 giây. Mỗi lần read có thể tiếp tục thành công dù response kéo dài nhiều phút. Nếu nghiệp vụ chỉ cho phép request hoàn tất trong 5 giây, cần thêm total deadline.

### 5.1. Read timeout không nhất thiết giới hạn response body duration

Giả sử response body có 100 MiB:
- Server gửi dữ liệu đều đặn.
- Mỗi lần read đều nhận được byte trong khoảng ngắn hơn read timeout.
- Tổng thời gian tải vẫn có thể rất dài.

Read inactivity timeout bảo vệ khỏi peer im lặng quá lâu; nó không nhất thiết giới hạn tổng thời gian tải. Kết hợp với deadline tổng, maximum response size và giới hạn tốc độ nếu cần.

### 5.2. Socket SO_TIMEOUT

Với java.net.Socket, SO_TIMEOUT áp dụng cho blocking read trên InputStream. Nếu hết thời gian chờ mà không có dữ liệu, read ném SocketTimeoutException. Socket vẫn có thể còn mở sau timeout, tùy ứng dụng quyết định tiếp tục, retry hay đóng.

SO_TIMEOUT không phải timeout cho connect, write hoặc toàn bộ HTTP call. Cũng không nên giả định JDK HttpClient cho phép đặt trực tiếp SO_TIMEOUT qua builder.

### 5.3. Write timeout

Một số client có write timeout để giới hạn thời gian chờ khi gửi request body. Nó hữu ích với upload hoặc client gửi dữ liệu lớn. JDK HttpClient không có một builder option public chung tên writeTimeout tương tự một số thư viện khác; cần xem API cụ thể hoặc dùng deadline/cancellation của operation.

Không bỏ qua upload: request body publisher có thể chậm, bị backpressure hoặc bị block bởi nguồn dữ liệu. Tổng request deadline phải bao phủ cả upload nếu SLA yêu cầu.

## 6. Response timeout và request timeout của HTTP client

Response timeout là thuật ngữ có nhiều semantics. Nó có thể có nghĩa:
- Thời gian tối đa chờ response headers.
- Thời gian tối đa chờ byte đầu tiên.
- Khoảng idle tối đa giữa các lần đọc.
- Thời gian tối đa cho response exchange đến khi body handler hoàn tất.

Không cấu hình dựa trên tên. Đọc tài liệu client và kiểm thử với response body chậm để biết timeout kết thúc ở headers hay sau khi body được tiêu thụ.

### 6.1. JDK HttpClient: connectTimeout và HttpRequest.timeout

JDK HttpClient có connectTimeout trên HttpClient.Builder và timeout trên HttpRequest.Builder:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());
~~~

connectTimeout áp dụng khi cần thiết lập connection mới. HttpRequest.timeout giới hạn thời gian chờ response theo semantics của JDK HttpClient; nếu không cấu hình request timeout, thời gian chờ mặc định về mặt API là không giới hạn.

Với BodyHandlers.ofByteArray, response future của send/sendAsync chỉ có kết quả sau khi body được thu thập thành byte array. Đây chỉ phù hợp với body có kích thước đã được giới hạn bởi ứng dụng; body lớn có thể làm heap tăng mạnh.

### 6.2. BodyHandlers.ofInputStream thay đổi thời điểm hoàn tất

Với BodyHandlers.ofInputStream, response có thể được trả về khi InputStream body đã sẵn sàng để ứng dụng đọc. Việc tiêu thụ stream diễn ra sau đó. Không được suy luận rằng request timeout tự động giới hạn toàn bộ thời gian ứng dụng giữ và đọc InputStream sau khi response đã được giao.

Phải tự đặt read deadline, giới hạn body size, đóng InputStream và theo dõi thời gian tiêu thụ body. Nếu ứng dụng không đọc hoặc không đóng stream, connection có thể không được tái sử dụng và tài nguyên bị giữ.

### 6.3. HttpTimeoutException và HttpConnectTimeoutException

JDK HttpClient có thể báo HttpConnectTimeoutException khi connect timeout xảy ra; đây là subtype của HttpTimeoutException. Request timeout có thể báo HttpTimeoutException. Khi ghi log, giữ exception type và cause để phân biệt timeout ở giai đoạn kết nối với timeout của request.

Không gom mọi timeout thành một mã lỗi duy nhất nếu vận hành cần biết pool, connect, response hay application deadline đang là bottleneck.

## 7. Total request timeout và application deadline

Total request timeout nên giới hạn toàn bộ operation theo định nghĩa nghiệp vụ. Application deadline còn có thể bao gồm công việc trước và sau HTTP call.

Ví dụ deadline bắt đầu khi nhận request:
- Chờ admission permit.
- Chờ connection capacity.
- DNS/connect/TLS.
- Upload request body.
- Chờ response.
- Download body.
- Decode/validate response.
- Retry và backoff.
- Ghi kết quả hoặc cập nhật trạng thái.

Nếu chỉ đặt HttpRequest.timeout, các bước ngoài phạm vi client hoặc việc xử lý body sau khi response đã được giao có thể không nằm trong ngân sách đó.

### 7.1. Dùng monotonic clock

Dùng System.nanoTime để đo thời gian trôi qua, không dùng wall clock vì đồng hồ hệ thống có thể được điều chỉnh:

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}
~~~

Trước mỗi bước, tính thời gian còn lại. Nếu không còn đủ thời gian, dừng trước khi bắt đầu operation mới.

Trong code production, kiểm tra overflow khi cộng deadline nếu nhận duration không tin cậy; giới hạn duration tối đa và xử lý giá trị âm/zero.

### 7.2. Không cấp timeout đầy đủ cho từng phase

Nếu deadline tổng là 3 giây, không đặt:
- 2 giây chờ pool.
- 2 giây connect.
- 3 giây response.
- 2 giây retry.

Các timeout cộng dồn có thể vượt xa deadline. Mỗi phase phải nhận phần ngân sách còn lại, thường nhỏ hơn hoặc bằng timeout cấu hình riêng.

### 7.3. Phân biệt phase timeout với total deadline

Phase timeout giúp phân loại nguyên nhân và phát hiện một giai đoạn bị treo. Total deadline đảm bảo toàn bộ operation kết thúc trong ngân sách. Một operation có thể chưa vượt bất kỳ phase timeout nào nhưng vẫn vượt deadline tổng do nhiều giai đoạn chậm nối tiếp nhau.

## 8. Retry và timeout phải dùng chung deadline

Retry làm tăng thời gian và tải. Nếu mỗi attempt được cấp timeout đầy đủ, tổng thời gian có thể tăng theo số lần retry.

Ví dụ:
- Attempt 1 mất 800 ms.
- Backoff 200 ms.
- Attempt 2 mất 800 ms.
- Backoff 400 ms.
- Attempt 3 mất 800 ms.

Tổng đã vượt 3 giây dù mỗi attempt riêng lẻ chưa vượt timeout 1 giây nếu cấu hình phase không nhất quán.

### 8.1. Chỉ retry lỗi có thể hồi phục

Có thể cân nhắc retry với một số lỗi connect tạm thời, reset trước khi có side effect hoặc HTTP status được policy cho phép. Không mặc định retry mọi timeout: server có thể đã xử lý request nhưng response bị mất.

Với POST hoặc operation không idempotent, cần idempotency key hoặc protocol xác nhận để tránh tạo side effect trùng.

### 8.2. Backoff nằm trong deadline

Trước mỗi retry:
1. Kiểm tra deadline còn lại.
2. Tính backoff có jitter.
3. Nếu backoff đã tiêu hết phần thời gian cần thiết cho attempt, dừng.
4. Không bắt đầu attempt mới khi deadline đã hết.
5. Giới hạn tổng số attempt.

Không để retry queue không giới hạn giữ payload và request context sau khi caller đã hết thời gian chờ.

### 8.3. Timeout không chứng minh server chưa xử lý

Client timeout có thể xảy ra sau khi server đã nhận request và thực hiện side effect. Timeout chỉ nói rằng client không nhận được kết quả đúng hạn. Nó không phải bằng chứng server đã rollback hoặc chưa nhận request.

Thiết kế retry phải xét idempotency, deduplication, transaction state và application acknowledgement.

## 9. Cancellation và giải phóng tài nguyên

Khi deadline hết hạn, cần ngừng công việc càng sớm càng tốt và giải phóng tài nguyên theo đúng ownership.

Có thể phải:
- Hủy request đang chờ.
- Hủy hoặc đóng response body stream.
- Hủy subscription của body publisher/subscriber.
- Đóng file tạm đang ghi body.
- Trả admission permit.
- Trả connection/stream về pool khi client xác nhận exchange đã kết thúc.
- Dừng retry và backoff đã lên lịch.

CompletableFuture.orTimeout chỉ làm future hoàn tất exceptional khi hết hạn; không nên mặc định underlying I/O đã dừng. Với HttpClient.sendAsync, cancel future có thể yêu cầu hủy exchange theo khả năng của implementation, nhưng không thể thu hồi side effect đã xảy ra ở server.

Không release connection permit hoặc byte budget chỉ vì caller đã timeout nếu operation nền vẫn đang dùng resource. Cần xác nhận operation dừng hoặc đóng resource tương ứng.

## 10. Response body lifecycle và connection reuse

HTTP response headers đến không có nghĩa response body đã được đọc hết. Body có thể được:
- Thu thập vào byte array.
- Giải mã thành String.
- Ghi vào file.
- Đọc dần qua InputStream.
- Xử lý bằng Flow/BodySubscriber.

Với body dạng stream, ứng dụng phải đóng stream khi hoàn tất hoặc khi bỏ response. Không đóng body có thể giữ socket/HTTP2 stream và làm pool thiếu capacity.

### 10.1. Đọc body có giới hạn

Không tải response body không giới hạn vào heap. Cần maximum body size, streaming hoặc ghi ra file spool có quota. Khi kích thước vượt limit, hủy/đóng body và trả lỗi phù hợp.

### 10.2. Body stream cần owner

Component nhận InputStream phải xác định có sở hữu và đóng nó không. Thông thường caller nhận response body stream phải đóng sau khi đọc hoặc quyết định bỏ body.

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    processBoundedStream(body);
}
~~~

Nếu processBoundedStream đọc lâu, cần body read deadline và byte limit riêng. Request timeout không nhất thiết bao trùm thời gian giữ stream sau khi response đã được giao cho caller.

### 10.3. Bỏ body sớm

Nếu không cần body, vẫn cần consume hoặc close theo contract của client. Bỏ reference mà không đóng stream có thể giữ resource. Với HTTP/2, stream bị bỏ cần được reset/cancel đúng cách; connection vật lý có thể vẫn phục vụ các stream khác.

## 11. HTTP/1.1, HTTP/2 và ý nghĩa chờ connection

HTTP/1.1 connection thường phục vụ một request/response exchange tại một thời điểm theo cách client quản lý; keep-alive cho phép reuse sau khi exchange hoàn tất. Nếu body chưa được consume/close, connection có thể chưa trở về trạng thái reusable.

HTTP/2 multiplex nhiều stream trên một connection. Request có thể dùng connection đã có nhưng vẫn phải chờ stream capacity hoặc flow-control window. Vì vậy:
- Connection count thấp không chứng minh pool còn capacity.
- Một connection có thể chứa nhiều request đồng thời.
- Stream reset và connection close là hai mức khác nhau.
- Connection acquisition và stream acquisition có thể có semantics riêng tùy client.

Không áp dụng một con số max connections cho HTTP/2 rồi suy ra concurrency tối đa nếu chưa tính max concurrent streams và flow control.

## 12. Ví dụ đặt deadline cho JDK HttpClient

Ví dụ dưới đây dùng request timeout và một admission permit để giới hạn số operation đang hoạt động. Permit là giới hạn ứng dụng; nó không phải timeout lease nội bộ của HttpClient.

~~~java
final class RemoteService {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

    private final Semaphore inFlight = new Semaphore(40);

    byte[] fetch(URI uri, Duration totalBudget)
            throws IOException, InterruptedException {
        long deadline = System.nanoTime() + totalBudget.toNanos();
        long remaining = deadline - System.nanoTime();

        if (remaining <= 0
                || !inFlight.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
            throw new HttpTimeoutException("admission deadline exceeded");
        }

        try {
            remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("deadline exceeded before send");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofNanos(remaining))
                    .GET()
                    .build();

            HttpResponse<byte[]> response =
                    client.send(request, HttpResponse.BodyHandlers.ofByteArray());

            if (System.nanoTime() > deadline) {
                throw new HttpTimeoutException("application deadline exceeded");
            }

            return response.body();
        } finally {
            inFlight.release();
        }
    }
}
~~~

Ví dụ minh họa:
- Semaphore giới hạn tổng operation in-flight trong component.
- tryAcquire dùng phần deadline còn lại.
- Request timeout được đặt bằng ngân sách còn lại tại thời điểm gửi.
- ByteArray body handler đợi body được thu thập trước khi trả response.
- Permit được release trong finally.

Đây chưa phải implementation hoàn chỉnh cho mọi workload:
- Phải kiểm tra totalBudget dương và giới hạn để tránh overflow khi tính deadline.
- BodyHandlers.ofByteArray có thể làm heap tăng lớn; chỉ dùng khi response size được giới hạn.
- connectTimeout thuộc HttpClient và áp dụng cho connection mới, không phải pool acquire timeout.
- Không có cấu hình pool acquisition timeout public trong JDK HttpClient.
- Việc kiểm tra deadline sau send chỉ phát hiện vượt hạn sau khi operation hoàn tất; HttpRequest.timeout là cơ chế timeout phía client cho request exchange.
- Với async operation, phải thiết kế cancellation và cleanup cho future/body.
- Nếu body được stream sau khi response được giao, phải đặt deadline cho giai đoạn đọc body riêng.

## 13. Ví dụ body streaming với deadline

Với response lớn, có thể dùng BodyHandlers.ofInputStream và đọc theo chunk. Khi đó caller phải tự giới hạn thời gian và kích thước body.

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

long bodyDeadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(10);

try (InputStream body = response.body()) {
    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int count;

    while ((count = body.read(buffer)) != -1) {
        if (System.nanoTime() >= bodyDeadline) {
            throw new SocketTimeoutException("body deadline exceeded");
        }

        total += count;
        if (total > MAX_RESPONSE_BYTES) {
            throw new IOException("response body too large");
        }

        process(buffer, 0, count);
    }
}
~~~

Ví dụ kiểm tra deadline giữa các lần read không thể ngắt một blocking read đang treo nếu stream không có read timeout riêng. Để bảo đảm deadline cứng, cần client/API hỗ trợ timeout/cancel cho body read hoặc thực hiện read trong cơ chế có thể hủy và đóng stream. Khi timeout, đóng stream và kiểm tra exchange đã được giải phóng.

Với body lớn, ghi vào file tạm có quota có thể giảm heap pressure. File tạm cần cleanup khi timeout, cancellation hoặc lỗi ghi.

## 14. Cấu hình timeout theo thư viện

Tên option khác nhau; mapping khái niệm cần được kiểm tra với đúng phiên bản.

| Thư viện/API | Connection acquisition | Connect | Read/response | Toàn operation |
| --- | --- | --- | --- | --- |
| JDK HttpClient | Không có public pool lease timeout riêng | HttpClient.Builder.connectTimeout | HttpRequest.timeout theo semantics request; không phải socket read timeout public | Application deadline tự quản lý |
| Apache HttpClient 5 | Connection request timeout trong RequestConfig | ConnectionConfig/connect settings tùy phiên bản | Response/socket timeout theo cấu hình client | Deadline/retry budget ở application |
| OkHttp | Connection pool/dispatcher behavior; không có một pool lease timeout giống mọi client | connectTimeout | readTimeout và writeTimeout | callTimeout |
| Reactor Netty/WebClient | Pending acquire timeout của pool | Connect timeout | Response/read timeout theo cấu hình | Deadline ở Reactor/application layer |

Đây là bảng định hướng, không thay thế tài liệu đúng version. Một option có thể đổi vị trí hoặc semantics giữa major release. Đặc biệt, response timeout và read timeout không đồng nghĩa ở mọi thư viện.

### 14.1. Không trộn tên cấu hình giữa thư viện

Ví dụ, không sao chép tên connectionRequestTimeout của Apache HttpClient sang JDK HttpClient và kỳ vọng có tác dụng. Tương tự, không giả định callTimeout của OkHttp tương đương chính xác HttpRequest.timeout của JDK.

Khi đổi HTTP client, rà lại từng phase và viết test timeout cho:
- Server không accept connection.
- Server accept nhưng không trả headers.
- Server trả headers rồi dừng body.
- Server gửi body từng chunk rất chậm.
- Pool hết capacity.
- DNS/proxy/TLS bị chậm.
- Request upload bị chậm.
- Caller hủy request.

## 15. Chọn giá trị timeout theo SLA

Timeout phải xuất phát từ latency budget và năng lực dependency, không chọn một con số giống nhau cho mọi endpoint.

Ví dụ minh họa cho endpoint có SLA 2 giây:

| Phase | Budget minh họa |
| --- | ---: |
| Admission | 50 ms |
| Connection acquisition | 100 ms |
| Connect + TLS | 400 ms |
| Request upload | 150 ms |
| Wait response + body | 1.000 ms |
| Decode/validate | 200 ms |
| Safety margin | 100 ms |

Các phase có thể chồng lấp hoặc thư viện gộp chúng; bảng chỉ giúp phân bổ ngân sách. Khi cấu hình thật, bảo đảm tổng worst-case nằm trong deadline và tính đến retry, scheduler delay, GC pause và network variance.

### 15.1. Timeout quá ngắn

Timeout quá ngắn có thể gây:
- False timeout khi hệ thống chỉ chậm tạm thời.
- Retry storm.
- Request bị hủy trong khi server vẫn xử lý.
- Connection churn và TLS handshake lặp lại.
- Giảm throughput do retry và reconnect.

### 15.2. Timeout quá dài

Timeout quá dài có thể:
- Giữ request context và buffer lâu.
- Giữ connection/HTTP2 stream.
- Làm pool cạn.
- Tăng số operation in-flight.
- Kéo dài thời gian phát hiện dependency lỗi.
- Làm queue tích lũy và tăng heap.

### 15.3. Timeout cần phối hợp với concurrency limit

Timeout ngắn không tự bảo vệ service nếu request mới vẫn được nhận vô hạn. Kết hợp:
- Admission control.
- Pool/stream limit.
- Per-dependency concurrency.
- Bounded queue.
- Deadline tổng.
- Retry budget.
- Response size limit.

## 16. Quan sát timeout và pool saturation

Đo latency từng phase nếu client/framework cung cấp instrumentation. Các metric nên có:

| Metric | Ý nghĩa |
| --- | --- |
| Admission wait | Thời gian chờ permit/queue |
| Pool leased/available/pending | Tình trạng connection pool |
| Pool acquisition latency/timeout | Chờ connection hoặc stream |
| Connect duration/failure | DNS/proxy/TCP/TLS theo mức đo được |
| Time to first byte | Thời gian đến response headers/byte đầu tùy instrumentation |
| Response body duration | Thời gian đọc hết body |
| Read idle timeout count | Số lần không có byte trong khoảng cho phép |
| Total deadline exceeded | Operation vượt ngân sách tổng |
| Request upload duration | Thời gian gửi request body |
| Retry count/backoff duration | Tải phát sinh do retry |
| Open connections/HTTP2 streams | Tài nguyên kết nối đang dùng |
| Response body bytes | Kích thước payload và memory/disk budget |

### 16.1. Phân loại timeout theo nguyên nhân

Ghi timeout type riêng:
- Admission rejected/timeout.
- Pool acquisition timeout.
- Connect timeout.
- TLS/DNS/proxy timeout nếu đo được.
- Response/read timeout.
- Total deadline exceeded.
- Body processing deadline.
- Caller cancellation.

Không chỉ log một thông báo "HTTP timeout". Nếu tất cả timeout bị gộp, khó biết cần tăng pool, sửa DNS, cải thiện downstream hay giảm tải producer.

### 16.2. Đo pool wait và connection hold time

Pool wait tăng có thể do max pool thấp, nhưng cũng có thể do response body không được đóng hoặc request giữ connection quá lâu. Đo:
- Thời gian từ acquire đến release.
- Số connection leased.
- Số request pending.
- Thời gian body stream còn mở.
- Số response bị bỏ mà chưa close.

Không tăng max pool ngay khi pending tăng; nếu downstream có quota thấp, tăng connection có thể làm downstream quá tải.

## 17. Xử lý khi timeout xảy ra

Khi timeout:
1. Xác định phase timeout từ exception/metric.
2. Ghi request ID, endpoint, attempt, deadline còn lại và connection reuse state nếu có.
3. Dừng retry nếu deadline không còn đủ.
4. Hủy exchange/body theo khả năng client.
5. Đóng response stream và resource tạm.
6. Giữ permit cho đến khi operation thật sự kết thúc nếu nó còn sử dụng tài nguyên.
7. Không giả định server chưa thực hiện side effect.
8. Chỉ retry nếu operation an toàn hoặc có idempotency key.
9. Theo dõi pool pending, leased và connection churn sau timeout.
10. Điều chỉnh phase timeout theo SLO và số liệu thực tế.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng connect timeout làm total timeout | Request có thể chờ response/body rất lâu | Thêm request timeout và application deadline |
| Dùng read timeout làm total timeout | Slow-drip response có thể kéo dài vô hạn | Thêm total deadline |
| Cho rằng JDK HttpClient có pool acquisition timeout public | Cấu hình tưởng có nhưng không áp dụng | Dùng admission limit hoặc client có API pool timeout |
| Không đóng response InputStream | Connection/stream không được giải phóng | try-with-resources |
| Đặt timeout riêng từng phase bằng toàn SLA | Tổng thời gian vượt SLA | Truyền remaining deadline |
| Retry sau mọi timeout | Duplicate side effect hoặc retry storm | Idempotency, retry budget và backoff |
| Dùng BodyHandlers.ofByteArray cho body không giới hạn | Heap pressure/OOM | Streaming và maximum body size |
| Nghĩ orTimeout dừng underlying I/O | Operation vẫn chạy và giữ resource | Cancel exchange/client operation và đóng body |
| Chỉ nhìn pool size | Không thấy pending/hold time | Đo leased, available, pending và acquisition latency |
| Tăng pool để chữa pending | Downstream bị quá tải thêm | Kiểm tra connection hold time và dependency capacity |
| Không tính request upload | Operation vượt deadline khi gửi body | Upload timeout/deadline |
| Không phân biệt response headers và body | Tưởng response hoàn tất quá sớm | Đo riêng TTFB và body completion |

## 19. Checklist thiết kế

- [ ] Xác định từng phase trong vòng đời HTTP request.
- [ ] Đặt admission limit và giới hạn waiter.
- [ ] Cấu hình connection acquisition timeout nếu client hỗ trợ.
- [ ] Không nhầm connect timeout với pool acquisition timeout.
- [ ] Kiểm tra DNS, proxy và TLS timeout theo semantics của client.
- [ ] Đặt response/read inactivity timeout phù hợp.
- [ ] Đặt total request timeout hoặc application deadline.
- [ ] Truyền remaining deadline qua từng phase và retry.
- [ ] Giới hạn request body và response body size.
- [ ] Đóng response body stream sau khi đọc hoặc bỏ.
- [ ] Cancellation phải giải phóng body, buffer và resource khi operation thực sự dừng.
- [ ] Retry có giới hạn, backoff/jitter và idempotency.
- [ ] Theo dõi pool leased/available/pending và hold time.
- [ ] Đo riêng connect, time-to-first-byte và body duration.
- [ ] Kiểm thử pool exhaustion, slow connect, slow headers, slow body và caller cancellation.

Timeout HTTP chỉ có ý nghĩa khi biết nó bắt đầu và kết thúc ở đâu. Acquisition timeout bảo vệ hàng chờ connection/stream; connect timeout bảo vệ việc tạo connection mới; read timeout bảo vệ khoảng chờ dữ liệu; total deadline bảo vệ ngân sách end-to-end. Khi phối hợp chúng với concurrency limit, body lifecycle, cancellation và retry budget, ứng dụng tránh giữ connection và buffer quá lâu, đồng thời phân loại được bottleneck thay vì xử lý mọi sự cố như một lỗi timeout chung.
