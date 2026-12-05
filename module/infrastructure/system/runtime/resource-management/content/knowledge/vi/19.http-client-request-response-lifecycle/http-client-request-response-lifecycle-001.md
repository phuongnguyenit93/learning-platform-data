# Chia sẻ HTTP client theo vòng đời ứng dụng

## Mục tiêu

HTTP client thường quản lý nhiều tài nguyên bên dưới: kết nối TCP, TLS session, connection pool, bộ đệm, selector, worker thread và trạng thái cấu hình. Nếu tạo một client mới cho từng request, ứng dụng có thể mất khả năng tái sử dụng kết nối, tạo quá nhiều pool và thread, tăng handshake TLS và gây áp lực lên file descriptor.

Một HTTP client được cấu hình ổn định nên được chia sẻ trong phạm vi vòng đời ứng dụng hoặc trong một nhóm cấu hình kết nối có cùng chính sách. Mỗi request vẫn có request object và response body riêng; client dùng chung không có nghĩa là dùng chung dữ liệu request hoặc để nhiều thành phần tùy tiện đóng cùng một connection.

Sau bài học, người học có thể:

- Giải thích vì sao HTTP client nên được tái sử dụng.
- Thiết kế application-scoped client và quản lý vòng đời khi khởi động/dừng ứng dụng.
- Phân biệt cấu hình cấp client với cấu hình cấp request.
- Hiểu connection reuse, HTTP keep-alive và HTTP/2 multiplexing.
- Quản lý response body để giải phóng hoặc tái sử dụng connection.
- Đặt connect timeout, request timeout và deadline tổng.
- Xử lý request bất đồng bộ, cancellation và executor ownership.
- Quyết định khi nào cần nhiều client do khác biệt TLS, proxy, cookie hoặc security policy.
- Theo dõi số request đang hoạt động, lỗi, latency và tài nguyên mạng.

Các ví dụ chính sử dụng java.net.http.HttpClient từ Java 11 trở lên. Vòng đời API có khác biệt theo phiên bản JDK; bài học sẽ chỉ rõ phần dành cho JDK 21+. Với Apache HttpClient, OkHttp hoặc thư viện khác, áp dụng cùng nguyên tắc ownership nhưng phải theo hợp đồng close và connection pool của thư viện đó.

## 1. HTTP client sở hữu nhiều tài nguyên hơn một object Java

Một HTTP client có thể quản lý:

- Connection pool và các TCP connection đang mở hoặc chờ tái sử dụng.
- TLS session, certificate và trạng thái xác thực.
- Bộ đệm gửi/nhận dữ liệu.
- Selector, event loop hoặc worker thread.
- DNS và proxy configuration.
- Cookie store hoặc các thành phần trạng thái dùng chung.
- Các request bất đồng bộ và response body đang được tiêu thụ.

Những tài nguyên này có chi phí tạo và duy trì. Một client tồn tại đủ lâu có thể tái sử dụng connection cho nhiều request tới cùng origin, giảm số lần thiết lập TCP/TLS và giảm số socket phải mở.

### Vòng đời ở mức ứng dụng

~~~text
Application startup
       |
       v
Build shared HTTP client
       |
       v
Request A ----+
Request B ----+----> Shared client / connection management
Request C ----+
       |
       v
Application shutdown
       |
       v
Stop new requests -> drain/cancel active work -> close client resources
~~~

Client thường được tạo một lần khi ứng dụng khởi động hoặc khi component tích hợp được khởi tạo. Nó được dùng lại cho nhiều request và được giải phóng theo lifecycle của ứng dụng.

## 2. Vì sao không tạo client cho từng request?

Mẫu không nên dùng:

~~~java
public HttpResponse<String> get(URI uri)
        throws IOException, InterruptedException {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
    return client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    );
}
~~~

Mỗi lần gọi phương thức tạo một client mới. Hệ quả có thể gồm:

- Không tận dụng được connection pool đã có của request trước.
- Tăng số TCP connection và TLS handshake.
- Tạo thêm selector, worker hoặc executor nội bộ tùy implementation.
- Tăng file descriptor và bộ nhớ native/kernel.
- Làm tải lên DNS, proxy và server tăng không cần thiết.
- Khó kiểm soát shutdown vì nhiều client có vòng đời ngắn và rải rác.

Mẫu tốt hơn là tạo client một lần rồi truyền vào component cần dùng:

~~~java
public final class PartnerApi {
    private final HttpClient client;

    public PartnerApi(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        return client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
~~~

Component nhận client qua constructor. Việc tạo và quản lý client nằm ở composition root hoặc dependency injection container, nơi có thể kiểm soát lifecycle rõ ràng.

## 3. HttpClient dùng chung và an toàn cho nhiều request

java.net.http.HttpClient là immutable sau khi được build và được thiết kế để dùng cho nhiều request, kể cả từ nhiều thread. Cấu hình như proxy, SSL context, redirect policy, authenticator, version và connect timeout được đặt qua builder trước khi gọi build().

HttpRequest cũng là object bất biến sau khi build. Vì vậy, có thể chia sẻ một HttpClient giữa nhiều component mà vẫn tạo HttpRequest mới cho từng thao tác.

Ví dụ tạo client cấp ứng dụng:

~~~java
public final class HttpClients {
    private HttpClients() {}

    public static HttpClient createPartnerClient() {
        return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .version(HttpClient.Version.HTTP_2)
            .build();
    }
}
~~~

Trong ứng dụng dùng dependency injection, nên đăng ký client như singleton bean/service theo lifecycle container. Tránh tạo client mới trong controller, handler hoặc từng method gọi API.

### Không chia sẻ trạng thái request một cách vô tình

Client dùng chung không có nghĩa là mọi trạng thái đều nên dùng chung:

- Mỗi request có URI, method, header, body và timeout riêng.
- Token người dùng hoặc credential theo tenant cần được gắn đúng request.
- Cookie store dùng chung có thể chia sẻ cookie giữa các request; chỉ bật khi chính sách yêu cầu.
- Header thay đổi theo request nên nằm trên HttpRequest, không nằm trong biến mutable dùng chung.
- Không sửa cấu hình toàn cục theo từng request.

Nếu một client giữ CookieHandler hoặc thành phần mutable khác, hãy xem xét thread safety và ranh giới dữ liệu. Dùng chung cookie jar giữa nhiều người dùng có thể làm lẫn session.

## 4. Một client hay nhiều client?

Mặc định, dùng một client cho một nhóm request có cùng chính sách kết nối. Tạo client riêng khi có khác biệt thực sự về cấu hình hoặc ranh giới bảo mật:

- TLS trust store hoặc mutual TLS identity khác nhau.
- Proxy hoặc network route khác nhau.
- Chính sách redirect khác nhau.
- Cookie store cần cô lập.
- Authenticator hoặc credential lifecycle khác nhau.
- Version/protocol hoặc timeout policy cần tách riêng.

Không tạo client riêng chỉ vì URL hoặc request khác nhau nếu chúng có cùng chính sách. Một client mới thường kéo theo trạng thái quản lý connection riêng và làm tăng tổng số socket/pool.

Nếu cần nhiều client, giới hạn số lượng theo cấu hình đã biết, ví dụ một client cho mỗi upstream hoặc security domain. Tránh tạo một client mới cho từng user, tenant hoặc request nếu số lượng có thể tăng không giới hạn.

### Ranh giới bảo mật quan trọng hơn tối ưu reuse

Không dùng chung cookie store, client certificate hoặc trạng thái xác thực giữa các tenant nếu có thể làm lộ dữ liệu. Tách client theo security boundary, nhưng vẫn giữ registry có giới hạn và lifecycle quản lý được.

## 5. Connection reuse và keep-alive

HTTP/1.1 thường dùng persistent connection để nhiều request/response lần lượt đi qua cùng TCP connection khi giao thức và client cho phép. Connection reuse giảm chi phí:

- Thiết lập TCP.
- TLS handshake.
- Tra cứu DNS và khởi tạo transport.
- Cấp phát socket và file descriptor mới.

HTTP client có thể giữ connection idle trong pool để tái sử dụng. Chính sách thời gian idle, giới hạn pool và eviction phụ thuộc implementation.

Không giả định một request luôn được dùng một socket mới hoặc một socket luôn được giữ mãi. Server có thể đóng connection, mạng có thể lỗi, connection idle có thể hết hạn và client phải thiết lập lại khi cần.

## 6. HTTP/2 multiplexing và giới hạn concurrency

HTTP/2 có thể truyền nhiều stream request/response đồng thời trên một TCP connection. Điều này giảm nhu cầu mở một socket cho mỗi request, nhưng không loại bỏ giới hạn tài nguyên:

- Mỗi stream vẫn có trạng thái và buffer riêng.
- Server và client có giới hạn số stream đồng thời.
- Flow control có thể làm request hoặc response bị chậm.
- TCP connection có thể trở thành điểm tranh chấp hoặc chịu ảnh hưởng head-of-line ở tầng transport.
- Một connection hỏng có thể ảnh hưởng nhiều stream đang chạy trên đó.

Vì vậy, không dùng số TCP connection làm đại diện duy nhất cho số request đang hoạt động. Theo dõi cả request concurrency, response body đang mở, queue và latency.

## 7. Connection pool là tài nguyên có giới hạn

Một pool có thể được quản lý nội bộ bởi HTTP client. Với thư viện cung cấp cấu hình pool, thường có các giới hạn:

| Giới hạn | Ý nghĩa |
| --- | --- |
| Max total connections | Số physical connection tối đa toàn client |
| Max connections per route | Số connection tối đa tới một host/route |
| Idle timeout | Thời gian connection không hoạt động trước khi được loại bỏ |
| Connection lifetime | Tuổi tối đa của connection |
| Pending acquire timeout | Thời gian chờ lấy connection từ pool |
| Validation/eviction | Cách phát hiện và loại connection không còn dùng được |

java.net.http.HttpClient không cung cấp API công khai phổ quát để lấy hoặc đặt mọi thông số connection pool. Không dựa vào property nội bộ hoặc chi tiết implementation như một hợp đồng ổn định nếu chưa kiểm tra phiên bản JDK.

Với Apache HttpClient, OkHttp hoặc thư viện khác, cấu hình pool và lifecycle khác nhau. Đọc tài liệu đúng phiên bản, đặt giới hạn phù hợp với upstream và theo dõi số connection leased/idle/pending nếu thư viện cung cấp metric.

## 8. Response body là tài nguyên cần được tiêu thụ hoặc đóng

Một response không chỉ là status code và header. Body có thể là:

- String hoặc byte array đã được đọc hết vào heap.
- InputStream đang đọc dần từ network.
- File được ghi ra disk.
- Publisher hoặc stream dữ liệu bất đồng bộ.

Với BodyHandlers.ofInputStream(), response có thể được trả về khi body stream sẵn sàng để đọc. Caller phải đóng InputStream sau khi dùng, kể cả khi status code là lỗi hoặc quá trình parse thất bại.

Ví dụ:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream body = response.body()) {
    if (response.statusCode() >= 400) {
        throw new IOException(
            "Upstream returned HTTP " + response.statusCode()
        );
    }

    return parseResponse(body);
}
~~~

Ở ví dụ này, body được đóng trong mọi đường thoát. Nếu status không thành công, body vẫn phải được đóng trước khi ném lỗi.

HttpResponse không phải AutoCloseable; tài nguyên cần quản lý ở đây là response body hoặc abstraction do BodyHandler trả về.

## 9. Chọn BodyHandler theo kích thước và cách sử dụng dữ liệu

| BodyHandler | Hành vi | Khi phù hợp |
| --- | --- | --- |
| ofString() | Đọc toàn bộ body thành String | JSON/text nhỏ hoặc vừa |
| ofByteArray() | Đọc toàn bộ body thành byte[] | Payload nhị phân có giới hạn kích thước |
| ofInputStream() | Trả stream để caller đọc dần | File lớn hoặc xử lý streaming |
| ofFile(path) | Ghi body xuống file | Download hoặc payload lớn |
| discarding() | Tiêu thụ và bỏ body | Không cần nội dung response |

ofString() và ofByteArray() tiện lợi nhưng body được giữ trong heap. Không dùng chúng cho payload không giới hạn hoặc file lớn nếu ứng dụng không có ngân sách memory rõ ràng.

Với ofInputStream(), caller phải đóng stream. Với ofFile(), xác định ai sở hữu file đích, xử lý file dở dang khi request thất bại và dọn file tạm theo lifecycle. Với discarding(), client vẫn tiêu thụ body để hoàn tất response mà caller không cần lưu nội dung.

## 10. Đóng response body giúp giải phóng transport

Khi body stream không được tiêu thụ hoặc đóng, HTTP client có thể không giải phóng stream/connection đúng lúc. Hệ quả tùy protocol và implementation:

- HTTP/1.1 connection có thể không đủ điều kiện tái sử dụng nếu response body chưa được đọc hết.
- Client có thể phải loại connection hoặc đóng transport để phục hồi.
- HTTP/2 có thể cần kết thúc/reset stream trong khi connection nền vẫn phục vụ stream khác.
- Số request đang giữ response body có thể tăng và làm cạn giới hạn concurrency hoặc pool.

Không dựa vào garbage collection để đóng response body. Đóng một cách tường minh bằng try-with-resources hoặc lifecycle handle.

Nếu ứng dụng không cần body, dùng BodyHandlers.discarding() thay vì lấy InputStream rồi bỏ quên. Nếu cần đọc một phần, đóng stream ngay khi quyết định dừng; việc connection có được tái sử dụng hay không tùy client và protocol.

## 11. Response body lớn: streaming và giới hạn bộ nhớ

Ví dụ đọc file lớn theo buffer:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

if (response.statusCode() >= 400) {
    try (InputStream errorBody = response.body()) {
        recordErrorBody(errorBody);
    }
    throw new IOException("Download failed with HTTP "
        + response.statusCode());
}

try (InputStream input = response.body()) {
    Path temp = Files.createTempFile(tempDirectory, "download-", ".part");
    boolean published = false;
    try {
        try (OutputStream output = Files.newOutputStream(temp)) {
            input.transferTo(output);
        }

        // This method moves temp to destination after validation.
        publishDownloadedFile(temp, destination);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Body được đóng kể cả khi tạo temp file, ghi file hoặc publish thất bại. OutputStream được đóng trước khi publish để file không còn handle ghi đang mở; hàm publishDownloadedFile() trong ví dụ có trách nhiệm move file tạm sang đích sau khi kiểm tra dữ liệu. Nếu move thất bại, finally xóa file tạm. Với response status lỗi, body được đóng và xử lý theo chính sách lỗi thay vì publish.

Streaming giảm nhu cầu giữ toàn bộ payload trong heap nhưng chuyển áp lực sang thời gian giữ connection, buffer và dung lượng temp file. Cần timeout, giới hạn kích thước, disk budget và cancellation cho download dài.

### Kiểm soát kích thước response

Không chỉ tin Content-Length do peer gửi. Với streaming, đếm số byte thực tế và dừng nếu vượt giới hạn:

~~~java
long total = 0;
byte[] buffer = new byte[8192];
int count;

while ((count = input.read(buffer)) != -1) {
    total += count;
    if (total > maxResponseBytes) {
        throw new IOException("Response body exceeds limit");
    }
    output.write(buffer, 0, count);
}
~~~

Giới hạn kích thước giúp tránh response quá lớn chiếm hết heap hoặc disk. Khi vượt giới hạn, đóng body và xóa file tạm theo ownership.

## 12. Connect timeout, request timeout và deadline tổng

Các timeout giải quyết các giai đoạn khác nhau:

| Timeout | Phạm vi |
| --- | --- |
| Connect timeout | Thời gian thiết lập connection mới |
| Request timeout | Thời gian chờ response theo hợp đồng của HTTP client |
| Pool acquire timeout | Thời gian chờ lấy connection từ pool, nếu thư viện có khái niệm này |
| Read/body timeout | Thời gian chờ dữ liệu body hoặc giữa các lần đọc, nếu client hỗ trợ |
| Overall deadline | Tổng thời gian cho toàn bộ nghiệp vụ, bao gồm retry và xử lý body |

Với JDK HttpClient:

- HttpClient.Builder.connectTimeout() đặt timeout khi thiết lập connection.
- HttpRequest.Builder.timeout() đặt timeout cho request.
- SocketTimeoutException không phải API timeout chung của HttpClient như khi dùng Socket trực tiếp.
- Với BodyHandlers.ofInputStream(), response có thể hoàn tất ở mức headers trong khi caller vẫn đang đọc body; cần có deadline hoặc cơ chế giới hạn riêng cho giai đoạn tiêu thụ stream.

Ví dụ:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();
~~~

Không đặt timeout mỗi stage bằng toàn bộ deadline tổng. Nếu một nghiệp vụ có retry, mỗi lần thử phải dùng phần thời gian còn lại.

## 13. Tính deadline tổng bằng đồng hồ monotonic

Giả sử một thao tác HTTP có tối đa 8 giây cho connect, request, retry và parse body. Dùng System.nanoTime() để tính thời gian còn lại:

~~~java
long deadline = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(8);

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("Overall deadline exceeded");
}

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofNanos(remaining))
    .GET()
    .build();
~~~

Sau mỗi lần retry hoặc trước khi đọc tiếp body, tính lại remaining. Không dùng System.currentTimeMillis() để đo elapsed time vì wall clock có thể thay đổi do đồng bộ thời gian hoặc điều chỉnh hệ thống.

Request timeout của JDK HttpClient không thay thế mọi giới hạn cho xử lý body streaming sau khi response được giao cho caller. Đặt giới hạn cho body read, tổng byte và thời gian xử lý ở tầng ứng dụng.

## 14. Request bất đồng bộ và ownership của response

sendAsync() trả về CompletableFuture<HttpResponse<T>>. Client quản lý việc gửi request và nhận response bất đồng bộ; code ứng dụng chịu trách nhiệm xử lý kết quả và đóng body nếu BodyHandler trả tài nguyên cần đóng.

Ví dụ với body nhỏ:

~~~java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );

future.thenAccept(response -> {
    processResponse(response.statusCode(), response.body());
});
~~~

Vì body là String đã được đọc xong, callback không cần đóng response body. Tuy nhiên, nếu callback thực hiện công việc CPU nặng hoặc block, không nên chiếm executor dùng cho việc điều phối HTTP quá lâu.

### Async với InputStream

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
    );

future.thenAccept(response -> {
    try (InputStream body = response.body()) {
        processStream(body);
    } catch (IOException e) {
        recordBodyFailure(e);
    }
});
~~~

Callback đóng body sau khi xử lý. Nếu response status không thành công, vẫn cần đóng body trước khi bỏ qua hoặc chuyển lỗi.

### Handoff sang worker executor

Nếu body cần xử lý lâu, có thể chuyển ownership của InputStream cho worker. Khi submit bị từ chối, callback vẫn là owner và phải đóng body:

~~~java
future.thenAccept(response -> {
    InputStream body = response.body();
    try {
        bodyExecutor.execute(() -> {
            try (InputStream ownedBody = body) {
                processStream(ownedBody);
            } catch (IOException e) {
                recordBodyFailure(e);
            }
        });
    } catch (RejectedExecutionException e) {
        try {
            body.close();
        } catch (IOException closeError) {
            e.addSuppressed(closeError);
        }
        recordRejectedBody(e);
    }
});
~~~

Khi execute() thành công, worker nhận ownership và đóng stream. Khi executor từ chối, callback đóng stream vì worker sẽ không chạy. Nếu callback không có nhánh rejection, mỗi lần quá tải có thể để lại response body đang mở.

## 15. Cancellation của request bất đồng bộ

Có thể gọi cancel(true) trên CompletableFuture trả về từ sendAsync(). Đây là yêu cầu hủy request/exchange theo hợp đồng của HttpClient, nhưng không nên xem nó như cam kết rằng mọi tài nguyên vật lý được giải phóng ngay tức khắc.

Khi hủy:

- Không tiếp tục xử lý kết quả như request thành công.
- Nếu response đã được giao và body là InputStream, đóng body.
- Nếu body chưa được giao, để HttpClient xử lý cancellation của exchange theo implementation.
- Nếu đã handoff body sang worker, owner worker phải đóng body khi kết thúc hoặc nhận cancellation.
- Theo dõi cancellation latency và request còn hoạt động sau deadline.

Đừng chỉ lưu CompletableFuture nếu ứng dụng cần quản lý cả response stream sau khi future hoàn tất. Hãy có lifecycle handle đại diện cho request cùng body và worker liên quan.

## 16. Executor của HTTP client và executor của ứng dụng

JDK HttpClient có thể dùng executor nội bộ hoặc executor do builder chỉ định. Nếu cung cấp executor riêng:

~~~java
ExecutorService httpExecutor = createHttpExecutor();

HttpClient client = HttpClient.newBuilder()
    .executor(httpExecutor)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
~~~

Executor riêng cần có owner và lifecycle rõ ràng. Không shutdown một executor được nhiều client hoặc component khác cùng sử dụng khi chỉ một client kết thúc.

Phân biệt:

- Executor phục vụ tác vụ nội bộ/asynchronous của HTTP client.
- Executor xử lý callback hoặc body parsing của ứng dụng.
- Executor chạy công việc nghiệp vụ dài hoặc CPU-bound.

Không chạy xử lý CPU nặng hoặc block lâu ngay trên executor điều phối HTTP. Dùng worker executor riêng có giới hạn concurrency và queue. Nếu queue đầy, phải có chính sách reject/backpressure và cleanup response body.

Tránh executor không giới hạn thread hoặc queue. Khi downstream chậm, queue không giới hạn có thể biến latency thành tăng heap, tăng số response body đang mở và cuối cùng gây cạn tài nguyên.

## 17. Lifecycle khi ứng dụng shutdown

Khi ứng dụng dừng, trình tự nên rõ ràng:

1. Ngừng nhận request nghiệp vụ mới.
2. Ngừng tạo HTTP request mới từ background scheduler hoặc message consumer.
3. Cho request đang chạy hoàn tất trong grace period.
4. Hủy request vượt deadline theo chính sách.
5. Đóng response body và file/stream liên quan.
6. Đóng HTTP client nếu phiên bản và thư viện hỗ trợ lifecycle close.
7. Shutdown executor do ứng dụng sở hữu sau khi các task phụ thuộc đã kết thúc.

### JDK 11 và JDK 17

java.net.http.HttpClient trong các phiên bản JDK 11 và 17 không cung cấp phương thức public close() hoặc shutdown() để ứng dụng đóng client trực tiếp. Đây là một lý do quan trọng để dùng client lâu dài thay vì tạo nhiều client ngắn hạn.

Nếu cung cấp custom ExecutorService, ứng dụng vẫn phải quản lý executor đó theo ownership của nó. Chỉ shutdown executor sau khi không còn client/request/callback nào cần sử dụng nó.

### JDK 21 trở lên

Từ JDK 21, HttpClient triển khai AutoCloseable và cung cấp lifecycle methods như shutdown(), shutdownNow(), awaitTermination() và close().

Có thể quản lý client theo lifecycle ứng dụng:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

// Khi ứng dụng shutdown, sau khi đã ngừng nhận request mới:
client.close();
~~~

Trong ứng dụng server, không đóng client sau từng request. Chỉ đóng ở ranh giới lifecycle của component sở hữu client. Nếu cần grace period có kiểm soát, dùng shutdown/awaitTermination theo hợp đồng JDK đang chạy và sau đó mới áp dụng chính sách buộc dừng.

### Thư viện HTTP bên thứ ba

Một số client như Apache CloseableHttpClient cung cấp close() và pool manager có lifecycle riêng; OkHttpClient được thiết kế để chia sẻ nhưng Dispatcher, executor và connection pool cũng có quy tắc dừng riêng. Không áp dụng máy móc hành vi JDK HttpClient cho thư viện khác.

## 18. Không đóng client dùng chung từ request handler

Mẫu sai:

~~~java
public Result call(URI uri) throws Exception {
    try (HttpClient client = createClient()) {
        // gửi request
    }
}
~~~

Đối với JDK 11/17, đoạn này không biên dịch vì HttpClient chưa triển khai AutoCloseable. Với JDK 21+, nó vẫn sai về ownership nếu client được thiết kế để dùng chung: mỗi request sẽ shutdown client ngay sau khi sử dụng.

Mẫu đúng là request handler chỉ sử dụng client được inject; component lifecycle owner mới chịu trách nhiệm dừng client.

## 19. Xử lý lỗi và trạng thái connection

HTTP request có thể thất bại ở nhiều giai đoạn:

- DNS lookup.
- TCP connect hoặc TLS handshake.
- Chờ response headers.
- Đọc response body.
- Parse hoặc validate dữ liệu.
- Ghi body xuống file.
- Retry hoặc redirect.

Không phải lỗi nào cũng có nghĩa là client phải bị đóng. Một lỗi ở một request thường chỉ làm request đó thất bại; client dùng chung vẫn có thể phục vụ request khác. Tuy nhiên, response body phải được đóng và các tài nguyên riêng của request phải được cleanup.

Phân loại lỗi:

| Loại lỗi | Xử lý thường cần |
| --- | --- |
| Connect timeout | Kết thúc lần thử, retry có giới hạn nếu an toàn |
| Request timeout | Hủy request và ghi nhận deadline |
| HTTP 4xx | Xử lý theo nghiệp vụ; không retry mặc định |
| HTTP 5xx | Có thể retry có backoff nếu thao tác idempotent |
| Body read failure | Đóng body, đánh dấu response không hoàn chỉnh |
| Parse failure | Đóng body và không tái sử dụng dữ liệu dở dang |
| Executor rejection | Không để response body bị bỏ quên |
| Cancellation | Cleanup request/body/worker theo ownership |

Không retry mọi request một cách tự động. Retry POST hoặc thao tác có side effect có thể tạo giao dịch trùng nếu upstream đã xử lý request nhưng response bị mất. Dùng idempotency key hoặc hợp đồng nghiệp vụ phù hợp.

## 20. Retry và connection lifecycle

Retry tạo request mới, nhưng có thể dùng cùng HttpClient:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    HttpRequest request = buildRequest();
    try {
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        if (isRetryable(response.statusCode())
                && attempt < maxAttempts) {
            waitBeforeRetry(attempt);
            continue;
        }
        return response;
    } catch (IOException e) {
        if (attempt == maxAttempts || !isRetryable(e)) {
            throw e;
        }
        waitBeforeRetry(attempt);
    }
}
throw new IllegalStateException("Retry loop ended unexpectedly");
~~~

Đây là khung minh họa. Mỗi lần thử cần tính lại deadline còn lại, giới hạn số lần retry, dùng exponential backoff có jitter và không retry khi cancellation đã được yêu cầu. Không giữ response InputStream của lần thử trước khi chuyển sang lần tiếp theo.

Client được chia sẻ có thể tái sử dụng connection còn hợp lệ; nếu connection trước đã bị peer đóng hoặc lỗi, implementation sẽ xử lý theo cơ chế của nó. Ứng dụng không nên tự giả định trạng thái connection pool sau mỗi lỗi.

## 21. Connection lifetime, idle connection và stale connection

Connection idle lâu có thể bị server, proxy, NAT hoặc load balancer đóng. Khi client tái sử dụng, request có thể gặp lỗi nếu trạng thái connection không còn hợp lệ.

Các nguyên tắc:

- Dùng timeout và retry có giới hạn thay vì giữ request chờ vô hạn.
- Để HTTP client quản lý pool theo implementation.
- Với thư viện có cấu hình idle eviction/lifetime, đặt theo timeout của upstream và hạ tầng mạng.
- Không tự cache raw Socket bên ngoài HTTP client.
- Không giữ response body mở trong khi ứng dụng chờ một tác vụ không liên quan.

Với JDK HttpClient, nhiều chi tiết pool không có API public để quan sát hoặc điều chỉnh. Dùng metric ở tầng ứng dụng, JFR, log, proxy hoặc telemetry của nền tảng để hiểu hành vi thực tế.

## 22. Bảo vệ ứng dụng trước response chậm và quá lớn

Một upstream có thể trả response rất chậm hoặc body không có giới hạn. Điều này làm request giữ connection và buffer lâu, kéo theo tăng concurrency.

Các biện pháp:

- Connect timeout và request timeout.
- Overall deadline xuyên suốt retry và body processing.
- Giới hạn số request đồng thời tới từng upstream.
- Giới hạn kích thước body thực tế.
- Streaming xuống file khi payload lớn.
- Đóng body khi hủy hoặc không còn cần.
- Bounded worker queue cho parse hoặc ghi file.
- Circuit breaker hoặc load shedding khi upstream suy giảm.

Không chỉ tăng pool size khi request bị chậm. Nếu upstream đã bão hòa, mở thêm connection có thể làm tình trạng nặng hơn.

## 23. Quan sát HTTP client dùng chung

Nên theo dõi ở mức client/upstream và request:

| Metric | Ý nghĩa |
| --- | --- |
| Requests started/completed | Tốc độ request và số request đang hoạt động |
| In-flight requests | Số request chưa hoàn tất |
| Request latency | Thời gian từ gửi tới response theo mốc đã định nghĩa |
| Connect latency | Thời gian thiết lập connection mới nếu đo được |
| Status/error rate | Tỷ lệ 2xx, 4xx, 5xx và lỗi transport |
| Timeout/cancellation count | Request hết deadline hoặc bị hủy |
| Response bytes | Kích thước body nhận được |
| Body processing duration | Thời gian tiêu thụ/parse body |
| Open response streams | Số body stream đang được giữ |
| Executor active/queue/rejection | Áp lực worker và callback |
| Active clients | Số client/pool được tạo theo security/config domain |

Không phải mọi HttpClient implementation đều công khai metric pool. Nếu không có số connection leased/idle, vẫn có thể đo request concurrency, body lifecycle, file descriptor ở process và transport metrics từ nền tảng.

### Dấu hiệu tạo client quá nhiều

- Số socket outbound tăng theo số request.
- TLS handshake rate cao dù traffic không tăng tương ứng.
- Nhiều thread hoặc selector liên quan HTTP.
- Số connection idle tăng nhưng reuse thấp.
- File descriptor tăng khi tải tăng và không giảm sau request.

### Dấu hiệu response body không được đóng

- Request đã nhận headers nhưng vẫn giữ nhiều stream.
- In-flight hoặc open body count tăng liên tục.
- Connection pool cạn hoặc request chờ connection.
- File descriptor và socket tăng theo số response lớn.
- Download hoặc parse lỗi nhưng cleanup không chạy.

## 24. Kiểm thử lifecycle và reuse

Kiểm thử nên bao gồm:

1. Nhiều request dùng cùng một client.
2. Response body dạng InputStream luôn được đóng khi thành công.
3. Response body vẫn được đóng khi status là lỗi.
4. Body read hoặc parse ném exception vẫn cleanup.
5. Executor từ chối callback thì body được đóng.
6. Cancellation không để worker hoặc body stream bị bỏ quên.
7. Timeout được áp dụng theo deadline.
8. Shutdown ngừng nhận request mới và xử lý request đang chạy theo grace period.
9. Client tách biệt khi TLS, cookie hoặc proxy policy khác nhau.
10. Response lớn không bị materialize vào heap ngoài giới hạn.

Có thể dùng mock HTTP server hoặc loopback server để kiểm soát delay, status, body size và việc đóng kết nối. Đừng chỉ kiểm tra status code; hãy kiểm tra body được tiêu thụ/đóng và số request đồng thời không vượt ngân sách.

## 25. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo HttpClient cho mỗi request | Mất reuse, tăng pool/thread/socket | Chia sẻ client theo application lifecycle |
| Đóng client sau mỗi request | Các request khác bị ảnh hưởng | Chỉ owner lifecycle đóng client |
| Không đóng InputStream response | Giữ stream/connection và tài nguyên | try-with-resources cho body |
| Dùng ofByteArray cho file lớn | Tăng heap và nguy cơ OOM | Streaming hoặc ofFile có giới hạn |
| Bỏ qua body của response lỗi | Không giải phóng body | Đóng hoặc discard body ở mọi status |
| Dùng một client cho các trust domain khác nhau | Rò rỉ cookie/credential hoặc sai TLS policy | Tách client theo security boundary |
| Tạo client riêng cho từng user | Số client/pool không giới hạn | Client registry có giới hạn hoặc request-scoped auth |
| Dùng request timeout như deadline body | Body streaming có thể kéo dài | Giới hạn body read và overall deadline |
| Chạy parse nặng trên HTTP executor | Làm chậm các request khác | Worker executor riêng, có giới hạn |
| Async callback bị reject mà quên close body | Response stream bị leak | Đóng body trong nhánh rejection |
| Cancel future rồi giả định socket đóng ngay | Tài nguyên có thể còn trong quá trình cleanup | Theo dõi completion và đóng body đã được giao |
| Shutdown custom executor dùng chung | Client/component khác bị lỗi | Quy định owner executor riêng |

## 26. Checklist chia sẻ HTTP client

- [ ] Client được tạo một lần theo application lifecycle hoặc theo security/config domain.
- [ ] Không tạo client mới trong mỗi request.
- [ ] Client được inject vào service thay vì khởi tạo rải rác.
- [ ] Cấu hình client bất biến sau khi build.
- [ ] Request và header riêng được tạo cho từng lần gọi.
- [ ] Cookie/auth/TLS/proxy state không bị chia sẻ sai ranh giới.
- [ ] Số client và connection pool có giới hạn.
- [ ] BodyHandler phù hợp với kích thước và cách xử lý response.
- [ ] Mọi InputStream response được đóng trong mọi đường thoát.
- [ ] Body không cần dùng được tiêu thụ bằng discarding handler.
- [ ] Request timeout và overall deadline được phân biệt.
- [ ] Async cancellation có cleanup cho response body và worker.
- [ ] Executor có owner, giới hạn concurrency và queue.
- [ ] Shutdown chỉ xảy ra ở lifecycle owner.
- [ ] JDK 11/17 và JDK 21+ được xử lý theo API lifecycle tương ứng.
- [ ] Có metric cho in-flight requests, latency, errors, body streams và executor.
- [ ] Có test cho reuse, timeout, cancellation, body cleanup và shutdown.

HTTP client nên được chia sẻ trong vòng đời ứng dụng vì nó quản lý connection reuse, TLS và các tài nguyên transport có chi phí. Mỗi request vẫn có state riêng; response body, đặc biệt InputStream, phải được tiêu thụ hoặc đóng để giải phóng tài nguyên. Đặt timeout theo từng giai đoạn, quản lý executor và cancellation rõ ràng, tách client theo ranh giới bảo mật khi cần, rồi đóng client ở lifecycle owner khi ứng dụng dừng. Cách tổ chức này giảm số socket/pool không cần thiết và giúp giới hạn tài nguyên mạng có thể dự đoán.
