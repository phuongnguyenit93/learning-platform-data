# Đóng hoặc tiêu thụ response body theo hợp đồng của thư viện

Một HTTP response không chỉ là status code và headers. Body có thể giữ socket, HTTP/1.1 connection, HTTP/2 stream, buffer, file handle hoặc vùng nhớ mà client library đang quản lý. Nếu ứng dụng đọc headers rồi bỏ qua body mà không đóng, tiêu thụ hoặc hủy đúng cách, connection có thể không được tái sử dụng, stream có thể giữ tài nguyên lâu hơn dự kiến và pool có thể thiếu connection cho request tiếp theo.

Cách cleanup phụ thuộc vào hợp đồng của thư viện và kiểu body handler. Một API có thể đọc toàn bộ body vào byte array trước khi trả response; API khác trả InputStream để ứng dụng tự đọc và đóng; API reactive yêu cầu subscribe, consume hoặc cancel publisher. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần hiểu đúng các hợp đồng này để quản lý socket, connection pool, heap, direct buffer và vòng đời request-response.

## 1. Response gồm metadata và body có lifetime riêng

Một HTTP response thường có:

- Status code: kết quả ở tầng HTTP như 200, 404 hoặc 503.
- Headers: metadata như Content-Type, Content-Length, Cache-Control và Connection.
- Body: nội dung có thể là JSON, HTML, file, stream hoặc payload nhị phân.
- Transport resources: socket, connection hoặc HTTP/2 stream mà client dùng để nhận dữ liệu.

Nhận được status và headers không có nghĩa body đã được tiêu thụ hết. Với streaming API, client có thể trả response ngay khi headers sẵn sàng trong khi body vẫn đang được truyền.

Body chưa được xử lý có thể khiến thư viện không biết khi nào có thể tái sử dụng connection. Một số client sẽ drain body, một số sẽ đóng/loại bỏ connection, một số yêu cầu ứng dụng tự đóng stream hoặc cancel subscription. Không được suy đoán một hành vi chung cho mọi thư viện.

## 2. Ba cách xử lý body phổ biến

| Cách xử lý | Ví dụ | Trách nhiệm ứng dụng |
|---|---|---|
| Buffer toàn bộ | String hoặc byte array | Kiểm soát kích thước và bộ nhớ; thường không còn stream mở để ứng dụng đóng riêng |
| Streaming | InputStream, response body stream | Đọc hết hoặc đóng stream theo contract |
| Reactive/publisher | Publisher, Flux hoặc callback chunks | Subscribe và tiêu thụ, hoặc cancel theo protocol; release buffer nếu API yêu cầu |

Một số API còn cung cấp chế độ discard để tiêu thụ và bỏ dữ liệu mà không giữ toàn bộ trong heap. Đây là lựa chọn tốt khi ứng dụng không cần body nhưng vẫn muốn cho client xử lý kết thúc response theo đúng giao thức.

## 3. Đọc hết body và đóng body là hai cách kết thúc khác nhau

Nếu ứng dụng cần nội dung, đọc body đến EOF thường giúp client biết response đã được tiêu thụ đầy đủ. Nếu không cần nội dung, đóng stream hoặc dùng API discard/cancel phù hợp để giải phóng resource.

Không nên chỉ đọc một phần rồi bỏ reference:

~~~java
InputStream body = response.body();
byte[] prefix = body.readNBytes(128);
// Bỏ body mà không close hoặc tiếp tục consume.
~~~

Nếu body còn dữ liệu, connection có thể chưa sẵn sàng để reuse. Với HTTP/1.1, một response body chưa được đọc hết có thể làm client phải loại bỏ connection thay vì đưa về pool. Với HTTP/2, client có thể hủy stream mà vẫn giữ connection multiplex cho các stream khác. Chi tiết phụ thuộc thư viện.

Nếu ứng dụng chỉ cần một phần body, hãy chọn chính sách rõ: giới hạn đọc rồi close/cancel; hoặc đọc và discard phần còn lại nếu kích thước và deadline cho phép. Không drain vô hạn một response không tin cậy chỉ để cố tái sử dụng connection.

## 4. Phân biệt response close với client close

Các thư viện có mô hình vòng đời khác nhau:

- Response hoặc response body có thể là resource closeable.
- InputStream được trả ra có thể là resource cần đóng riêng.
- Client thường là object dùng lại cho nhiều request và có lifecycle dài hơn response.
- Connection pool có thể được sở hữu bởi client.
- Body handler có thể tiêu thụ body trước khi response được trả về.

Không đóng client sau mỗi request nếu thư viện thiết kế client để tái sử dụng. Ngược lại, không giữ response body mở sau khi xử lý xong chỉ vì client vẫn còn sống.

Tách vòng đời theo tầng: ứng dụng quản lý client theo lifecycle service, mỗi request quản lý response/body theo scope của request, và thư viện quản lý connection pool theo hợp đồng của client.

## 5. JDK HttpClient: body handler quyết định hình thức body

Java 11 cung cấp java.net.http.HttpClient và HttpResponse.BodyHandlers. BodyHandler được chọn khi gửi request quyết định cách body được nhận và biểu diễn.

Một số handler thường dùng:

| BodyHandler | Kiểu body | Đặc điểm vòng đời |
|---|---|---|
| ofString() | String | Đọc và buffer toàn bộ body trước khi response hoàn tất |
| ofByteArray() | byte[] | Đọc toàn bộ body vào heap |
| ofFile(path) | Path | Ghi body ra file; file output có lifecycle riêng |
| ofInputStream() | InputStream | Trả stream để ứng dụng đọc và đóng |
| ofLines() | Stream<String> | Stream cần được đóng sau khi xử lý |
| discarding() | Void | Tiêu thụ và bỏ body |
| ofPublisher() | Flow.Publisher<List<ByteBuffer>> | Ứng dụng quản lý subscription và consumption/cancellation |

Chọn handler dựa trên kích thước body, nhu cầu xử lý và thời gian cần giữ tài nguyên. Handler buffer toàn bộ đơn giản nhưng có thể tiêu thụ heap lớn; streaming giảm việc giữ toàn bộ body nhưng chuyển trách nhiệm quản lý stream sang ứng dụng.

## 6. BodyHandlers.ofString() và ofByteArray()

Khi dùng ofString() hoặc ofByteArray(), HttpClient nhận và buffer toàn bộ body trước khi hoàn tất response:

~~~java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String body = response.body();

handle(status, body);
~~~

Ví dụ byte array:

~~~java
HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());

byte[] body = response.body();
process(body);
~~~

Với hai handler này, ứng dụng nhận một String hoặc byte array đã được tạo; không có InputStream body mở để caller phải đóng riêng. HttpResponse không phải Closeable trong API này.

Tuy nhiên, "đã tiêu thụ" không có nghĩa "không tốn tài nguyên". Body được giữ trong heap cho đến khi không còn tham chiếu. Với payload lớn hoặc nhiều response đồng thời, heap có thể tăng mạnh. Tránh dùng ofString()/ofByteArray() cho file hoặc response không có giới hạn kích thước rõ ràng.

## 7. BodyHandlers.ofInputStream(): caller chịu trách nhiệm đóng stream

ofInputStream() trả về InputStream để ứng dụng đọc body theo nhu cầu. Response có thể sẵn sàng sau khi headers được nhận trong khi body tiếp tục được truyền. Stream phải được đóng khi hoàn tất hoặc khi quyết định bỏ body.

~~~java
HttpResponse<InputStream> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

int status = response.statusCode();

try (InputStream body = response.body()) {
    if (status >= 200 && status < 300) {
        processResponse(body);
    } else {
        readErrorBodyWithinLimit(body);
    }
}
~~~

try-with-resources đảm bảo stream được đóng khi xử lý thành công hoặc ném exception. Nếu không cần body, vẫn phải đóng stream hoặc chọn discarding() ngay từ đầu.

Không giữ InputStream trong field hoặc queue dài hạn nếu request scope đã kết thúc. Nếu chuyển stream cho một tác vụ bất đồng bộ, phải chuyển ownership và bảo đảm task đó đóng stream trên mọi đường kết thúc.

## 8. Đọc body có giới hạn kích thước

Không nên gọi readAllBytes() trên response không tin cậy nếu chưa có giới hạn kích thước. Content-Length có thể vắng mặt, không chính xác hoặc không phản ánh kích thước sau giải nén ở tầng ứng dụng.

Một helper giới hạn số byte đọc:

~~~java
static byte[] readLimited(InputStream input, int maxBytes)
        throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    ByteArrayOutputStream output =
            new ByteArrayOutputStream(Math.min(maxBytes, 8192));
    byte[] buffer = new byte[8192];
    int total = 0;

    while (true) {
        int count = input.read(buffer);
        if (count < 0) {
            return output.toByteArray();
        }

        if (count > maxBytes - total) {
            throw new IOException("Response body exceeds configured limit");
        }

        output.write(buffer, 0, count);
        total += count;
    }
}
~~~

Nếu vượt giới hạn, exception làm luồng xử lý thoát ra; try-with-resources ở caller đóng stream. Client có thể phải loại bỏ connection HTTP/1.1 nếu phần body còn lại chưa được drain. Đây là trade-off có chủ đích: bảo vệ memory budget quan trọng hơn cố giữ một connection để reuse.

Nếu nghiệp vụ cần lưu response lớn, stream trực tiếp ra file hoặc sink có giới hạn thay vì buffer toàn bộ trong heap. Khi ghi file, cần cleanup file tạm nếu body thất bại giữa chừng.

## 9. Không cần body? Chọn BodyHandlers.discarding()

Nếu ứng dụng chỉ quan tâm status hoặc headers, có thể dùng discarding():

~~~java
HttpResponse<Void> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
        );

int status = response.statusCode();
inspectHeaders(response.headers());
~~~

Handler này tiêu thụ và bỏ body thay vì giữ nó trong heap. Nó phù hợp cho endpoint trả payload không cần xử lý, response của health check hoặc các trường hợp ứng dụng chỉ cần metadata.

Đừng tải body về rồi bỏ qua chỉ để kiểm tra status. Tuy nhiên, nếu body có ý nghĩa cho chẩn đoán lỗi, hãy đọc một lượng có giới hạn và log an toàn, tránh lưu nội dung nhạy cảm.

## 10. BodyHandlers.ofFile() và lifecycle file output

ofFile(path) ghi response body vào file đích:

~~~java
Path target = destination.resolve("download.bin");

HttpResponse<Path> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.ofFile(target)
        );

if (response.statusCode() >= 200 && response.statusCode() < 300) {
    useDownloadedFile(response.body());
} else {
    Files.deleteIfExists(target);
}
~~~

Ví dụ lược bỏ xử lý status và policy ghi đè file. Body được ghi ra file thay vì giữ toàn bộ trong byte array. Nhưng file đích trở thành tài nguyên riêng cần quản lý.

Nếu download thất bại, timeout hoặc status không được chấp nhận, có thể còn file dở dang. Với dữ liệu cần commit an toàn, ghi vào file tạm, xác minh kết quả rồi atomic move sang tên đích khi phù hợp. Đặt quota và cleanup cho file tạm; không giả định handler sẽ xóa mọi file một phần theo đúng chính sách nghiệp vụ của ứng dụng.

## 11. BodyHandlers.ofLines(): đóng Stream<String>

ofLines() trả về Stream<String> đọc body theo dòng. Stream này là AutoCloseable và cần được đóng:

~~~java
HttpResponse<Stream<String>> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.ofLines()
        );

try (Stream<String> lines = response.body()) {
    lines.limit(10_000).forEach(this::processLine);
}
~~~

Không chỉ gọi terminal operation rồi bỏ stream. Đóng stream là một phần của cleanup body. Nếu dừng sớm do limit hoặc exception, try-with-resources vẫn đóng stream.

Nếu xử lý từng dòng có thể block lâu, hãy tính thời gian giữ connection. Có thể cần chuyển dữ liệu sang một queue bounded hoặc file trung gian, nhưng khi chuyển bất đồng bộ phải bảo đảm body stream vẫn được đọc/đóng đúng ownership.

## 12. BodyHandlers.ofPublisher(): consume hoặc cancel subscription

ofPublisher() trả về Flow.Publisher của các phần ByteBuffer. Đây là mô hình streaming/reactive; publisher chỉ phát dữ liệu khi có subscriber và demand phù hợp.

Ứng dụng phải:

- Subscribe đúng cách.
- Yêu cầu dữ liệu theo backpressure.
- Consume các buffer được phát hoặc copy dữ liệu cần giữ.
- Cancel subscription khi không còn cần body.
- Tuân thủ lifetime của ByteBuffer và không giữ dữ liệu quá lâu nếu publisher yêu cầu xử lý nhanh.

Nếu subscriber nhận body rồi không request thêm dữ liệu và cũng không cancel, stream có thể không tiến triển và tài nguyên response bị giữ. Không subscribe nhiều lần nếu publisher/body contract không cho phép.

Với publisher tùy biến, cần xử lý onError và onComplete, cũng như cancel trong mọi đường kết thúc sớm. Không giả định chỉ cần bỏ reference tới Publisher là tương đương cancel subscription.

## 13. sendAsync() không làm body tự biến mất

sendAsync() trả về CompletableFuture, nhưng lifecycle body vẫn phụ thuộc BodyHandler. Với ofString(), future thường hoàn tất sau khi body đã được buffer. Với ofInputStream(), future có thể hoàn tất khi InputStream body sẵn sàng, còn việc đọc body vẫn tiếp tục sau đó.

Ví dụ streaming bất đồng bộ:

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

return future.thenCompose(response -> {
    InputStream body = response.body();
    try {
        return CompletableFuture.supplyAsync(() -> {
            try (body) {
                return processResponse(body);
            } catch (IOException failure) {
                throw new CompletionException(failure);
            }
        }, ioExecutor);
    } catch (RejectedExecutionException rejected) {
        try {
            body.close();
        } catch (IOException closeFailure) {
            rejected.addSuppressed(closeFailure);
        }
        return CompletableFuture.failedFuture(rejected);
    }
});
~~~

Ví dụ minh họa ownership được chuyển từ callback sang tác vụ đọc body; task phải đóng stream. Nếu executor từ chối task ngay khi supplyAsync được gọi, nhánh catch đóng stream và trả về stage thất bại. Ví dụ dùng CompletableFuture.failedFuture() có từ JDK 9; các import được lược bỏ. Nếu future request bị cancel trước khi response được giao cho callback, cần hiểu cancellation contract của HttpClient và bảo đảm body/resource không bị bỏ quên ở tầng gọi.

Không dùng thenAccept để enqueue một task detached rồi coi stage ban đầu là đã hoàn tất. Dùng thenCompose khi stage kết quả phải bao trùm cả việc đọc body.

## 14. Cancellation và timeout cần kết thúc body lifecycle

Hủy future không phải lúc nào cũng chứng minh transport hoặc body stream đã dừng ngay. Cancellation có thể yêu cầu client hủy request, nhưng mức độ dừng và thời điểm giải phóng phụ thuộc thư viện và giai đoạn request.

Với body stream đã được trả về, ứng dụng vẫn cần đóng stream khi ngừng đọc. Với reactive publisher, cancel subscription. Với response buffered đã hoàn tất, không còn stream mở nhưng byte array/String vẫn được giữ bởi reference.

Timeout cũng có nhiều tầng:

- Connect timeout: thời gian thiết lập kết nối.
- Request/response timeout: deadline tổng hoặc timeout do client định nghĩa.
- Read timeout: thời gian chờ dữ liệu trong một lần đọc, nếu API hỗ trợ.
- Body processing timeout: thời gian ứng dụng dành để xử lý nội dung.

Đặt deadline tổng và truyền cancellation đến operation thật sự. Đừng chỉ timeout một future wrapper rồi để task đọc body chạy nền vô hạn.

## 15. Status code lỗi vẫn có thể có response body

HTTP status 4xx hoặc 5xx không đồng nghĩa response không có body. Server có thể gửi JSON lỗi, HTML proxy page hoặc nội dung chẩn đoán.

Nếu dùng ofInputStream(), vẫn phải đóng body khi status không thành công:

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() >= 200 && response.statusCode() < 300) {
        return decodeSuccess(body);
    }

    byte[] error = readLimited(body, 16 * 1024);
    throw toHttpException(response.statusCode(), error);
}
~~~

Ví dụ chỉ đọc tối đa 16 KiB của error body. Nếu body lớn hơn, helper ném lỗi và stream được đóng. Không log toàn bộ error body nếu nó có thể chứa token, thông tin cá nhân hoặc dữ liệu nhạy cảm.

Nếu dùng discarding(), body lỗi cũng được tiêu thụ nhưng ứng dụng không có nội dung để tạo exception chi tiết. Chọn theo nhu cầu quan sát và giới hạn bảo mật.

## 16. HttpURLConnection: đóng input stream hoặc error stream

API cũ HttpURLConnection có cách lấy body khác. Với response lỗi, getInputStream() có thể ném IOException; nội dung lỗi thường lấy từ getErrorStream().

~~~java
HttpURLConnection connection =
        (HttpURLConnection) url.openConnection();

try {
    connection.setConnectTimeout(2_000);
    connection.setReadTimeout(5_000);

    int status = connection.getResponseCode();
    InputStream stream = status >= 400
            ? connection.getErrorStream()
            : connection.getInputStream();

    if (stream != null) {
        try (InputStream body = stream) {
            if (status >= 200 && status < 300) {
                processResponse(body);
            } else {
                readErrorBodyWithinLimit(body);
            }
        }
    }
} finally {
    connection.disconnect();
}
~~~

Ví dụ lược bỏ import và helper. Luôn xử lý stream được trả về, kể cả error stream. disconnect() không thay thế việc đóng body stream. Nó báo cho implementation rằng connection không còn được dự định tái sử dụng theo cách thông thường; chi tiết quản lý persistent connection phụ thuộc implementation.

Với API này, cần đặt connect timeout và read timeout riêng. Không dùng timeout bằng 0 nếu ý nghĩa của nó là vô hạn theo API.

## 17. Apache HttpClient: đóng response hoặc dùng response handler

Với Apache HttpClient classic, response thường là CloseableHttpResponse. Dùng try-with-resources để đóng response:

~~~java
try (CloseableHttpResponse response = client.execute(request)) {
    HttpEntity entity = response.getEntity();

    if (entity != null) {
        try (InputStream body = entity.getContent()) {
            processResponse(body);
        }
    }
}
~~~

API và tên lớp có thể khác giữa Apache HttpClient 4.x và 5.x; kiểm tra đúng phiên bản đang dùng. Nếu dùng execute với ResponseHandler, thư viện có thể quản lý việc consume entity và release connection sau khi handler hoàn tất theo contract của phiên bản đó.

Không lấy InputStream từ entity rồi lưu lại để dùng sau khi response đã đóng. Nếu cần xử lý bất đồng bộ, phải chuyển ownership và giữ response/entity sống đến khi consumer hoàn tất.

## 18. OkHttp: Response là Closeable và body chỉ được tiêu thụ một lần

Trong OkHttp, Response và ResponseBody có lifecycle rõ ràng. Response cần được đóng, thường bằng try-with-resources:

~~~java
try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("Unexpected status " + response.code());
    }

    ResponseBody body = response.body();
    if (body == null) {
        return;
    }

    String text = body.string();
    process(text);
}
~~~

Response.close() đóng body. Các thao tác như string(), bytes() tiêu thụ body và có thể buffer toàn bộ nội dung; chỉ dùng khi kích thước phù hợp. Với byteStream() hoặc source streaming, đọc và đóng Response/ResponseBody khi hoàn tất.

ResponseBody là one-shot: không đọc lại body như một nguồn mới sau khi đã tiêu thụ. Nếu cần dùng nội dung nhiều lần, hãy đọc vào một representation có giới hạn hoặc lưu ra file.

## 19. Streaming body và backpressure

Streaming giúp tránh buffer toàn bộ response, nhưng cần kiểm soát tốc độ producer và consumer. Nếu client đọc nhanh hơn ứng dụng xử lý, dữ liệu có thể tích lũy trong queue; nếu ứng dụng xử lý quá chậm mà không đọc, socket receive buffer và connection có thể bị giữ lâu.

Một pipeline streaming nên có:

- Buffer hoặc queue có capacity hữu hạn.
- Backpressure để consumer quyết định lượng dữ liệu được phát tiếp.
- Timeout cho việc đọc và xử lý.
- Cancellation khi consumer không còn cần dữ liệu.
- Cleanup body khi pipeline lỗi hoặc shutdown.
- Giới hạn số response stream đồng thời.

Không chuyển từng chunk vào queue không giới hạn. Một response lớn có thể giữ heap tăng theo tốc độ tải xuống thay vì theo kích thước buffer dự kiến.

## 20. Body buffer và reference-counted memory

Một số HTTP stack sử dụng direct buffer hoặc buffer có reference count, ví dụ Netty ByteBuf. Khi làm việc ở tầng API cao, decoder/framework thường quản lý buffer theo contract của nó. Khi xử lý raw buffer hoặc custom handler, ứng dụng có thể phải release hoặc retain rõ ràng.

Quy tắc:

- Không giữ reference tới buffer sau khi framework đã release.
- Nếu chuyển buffer sang task khác, dùng retain/copy theo contract.
- Mỗi retain phải có release tương ứng.
- Không release khi consumer khác còn đang dùng.
- Không đưa buffer reference-counted vào queue dài hạn mà không quản lý ownership.

Trong Spring WebFlux, các abstraction như DataBuffer và operator của framework có quy tắc release riêng; code custom thao tác trực tiếp DataBuffer cần theo hướng dẫn DataBufferUtils và contract của connector. Không áp dụng máy móc quy tắc close InputStream cho mọi buffer reactive.

## 21. Retry phải cleanup response của lần thử trước

Một lỗi phổ biến là nhận response lỗi, quyết định retry ngay nhưng không consume hoặc close body của lần thử trước. Điều này có thể giữ connection và làm pool cạn dần khi retry tăng.

Một retry loop cần đảm bảo mỗi attempt có scope response riêng:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    HttpResponse<InputStream> response =
            client.send(
                    request,
                    HttpResponse.BodyHandlers.ofInputStream()
            );

    try (InputStream body = response.body()) {
        if (isSuccessful(response.statusCode())) {
            return decode(body);
        }

        byte[] error = readLimited(body, 8 * 1024);
        if (!shouldRetry(response.statusCode(), attempt)) {
            throw toHttpException(response.statusCode(), error);
        }
    }

    backoff(attempt);
}
~~~

Ví dụ lược bỏ helper và InterruptedException handling. Stream của attempt hiện tại được đóng trước khi vòng lặp bắt đầu attempt kế tiếp. Backoff chỉ diễn ra sau cleanup. Retry cần có deadline tổng, jitter, số lần tối đa và chỉ áp dụng cho operation có semantics an toàn/idempotent.

Nếu response body quá lớn và helper ném lỗi, try-with-resources vẫn đóng stream; quyết định retry cần xem loại lỗi đó có retry được không.

## 22. Response body và connection reuse

Với HTTP/1.1, connection thường chỉ có thể được tái sử dụng khi response trước đã được xử lý theo đúng framing và body đã được đọc hết hoặc client đã xử lý việc bỏ body bằng cách đóng/loại bỏ connection. Nếu body còn unread, parser không thể an toàn bắt đầu response kế tiếp trên cùng byte stream.

Với HTTP/2, mỗi response dùng một stream multiplex trên connection. Hủy một stream có thể cho phép connection tiếp tục phục vụ stream khác, nhưng client vẫn cần kết thúc stream và giải phóng flow-control/resource state.

Các client có thể drain một lượng body còn lại, đóng socket hoặc hủy stream tùy giao thức và implementation. Không coi close body là bảo đảm connection chắc chắn được reuse; close bảo đảm ứng dụng kết thúc ownership theo API. Connection reuse là quyết định của client dựa trên trạng thái transport, headers, protocol và lỗi.

## 23. Content-Length không phải giới hạn bộ nhớ

Content-Length mô tả kích thước message body theo HTTP framing khi có mặt, nhưng có thể không có, và không nên là giới hạn duy nhất bảo vệ memory. Với response nén, kích thước sau giải nén mà ứng dụng xử lý có thể lớn hơn nhiều so với byte truyền trên wire.

Cần giới hạn ở các tầng:

- Maximum bytes nhận từ transport nếu client hỗ trợ.
- Maximum bytes sau giải nén hoặc sau decode.
- Maximum string/JSON object size phù hợp với schema.
- Maximum file size khi download.
- Maximum thời gian body được phép truyền.
- Maximum số response lớn được xử lý đồng thời.

Nếu client tự động giải nén, xác định metric và limit áp dụng trước hay sau giải nén. Tránh decompression bomb và payload có cấu trúc khiến object graph phình lớn dù số byte không quá cao.

## 24. Không log body bằng cách tiêu thụ nó ngoài ý muốn

Logging interceptor có thể đọc hoặc buffer body để ghi log. Nếu interceptor không tái tạo body đúng cách hoặc không tuân thủ contract của thư viện, application code có thể nhận body rỗng hoặc resource bị giữ lâu.

Với response lớn, log toàn bộ body làm tăng allocation, CPU và nguy cơ lộ dữ liệu. Nên:

- Chỉ log metadata cần thiết.
- Giới hạn số byte preview.
- Redact token, cookie, thông tin cá nhân và secret.
- Không log binary payload.
- Đảm bảo interceptor đóng/rebuild body đúng contract.
- Đo overhead của logging dưới tải.

Một logging layer không được làm thay đổi semantics của body hoặc kéo dài connection lifetime đáng kể.

## 25. Đặt timeout theo từng giai đoạn

Một request có nhiều giai đoạn: lấy connection từ pool, DNS, connect, TLS handshake, gửi request, nhận headers, đọc body và xử lý body. Một timeout duy nhất có thể không đủ để biết giai đoạn nào bị chậm.

Nên theo dõi riêng:

| Giai đoạn | Metric/timeout cần xem |
|---|---|
| Pool acquisition | pending count, acquire wait, acquisition timeout |
| DNS/connect | resolution duration, connect timeout |
| TLS | handshake duration/failure |
| Time to headers | thời gian đến response headers |
| Body read | read duration, idle read timeout, bytes |
| Body processing | consumer duration, queue wait |
| End-to-end | tổng latency so với request deadline |

Đảm bảo tổng ngân sách thời gian không vượt deadline request. Nếu body consumer chậm, connection có thể bị giữ lâu dù server đã gửi dữ liệu nhanh.

## 26. Observability cho response lifecycle

Một dashboard HTTP client nên có:

| Metric | Ý nghĩa |
|---|---|
| http_client_requests_total | Tổng số request theo outcome |
| http_client_response_body_bytes | Số byte body đã nhận/tiêu thụ |
| http_client_body_read_seconds | Thời gian đọc body |
| http_client_body_abandoned_total | Body bị bỏ/cancel trước EOF |
| http_client_response_close_total | Số response/body được đóng |
| http_client_pool_active/idle/pending | Trạng thái connection pool |
| http_client_pool_acquire_wait_seconds | Thời gian chờ connection |
| http_client_connection_reuse_total | Connection reuse |
| http_client_timeout_total | Timeout theo phase |
| http_client_cancel_total | Request/body cancellation |
| http_client_decode_failure_total | Lỗi decode body |

Tên metric là gợi ý. Label nên có cardinality thấp như client name, destination group, method và status class. Không dùng full URL, request ID hoặc user ID làm metric label.

Khi body bị bỏ, ghi lý do ở log/trace: status không cần nội dung, vượt size limit, caller cancel, timeout hay consumer failure. Ghép body lifecycle với pool pending và connection reuse để phát hiện response không được đóng.

## 27. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhận headers rồi bỏ qua streaming body | Connection/stream và buffer có thể bị giữ | Consume, close hoặc cancel theo contract |
| Gọi ofByteArray/ofString cho body không giới hạn | Heap tăng và GC pressure | Dùng stream/file handler và size limit |
| Đọc InputStream rồi không close | Resource leak và giảm khả năng reuse | try-with-resources |
| Chỉ xử lý body success, bỏ qua error body | Connection chưa kết thúc đúng cách | Đóng/discard error body |
| Retry trước khi cleanup attempt trước | Pool cạn và connection churn | Đóng/consume response trước backoff |
| Timeout future nhưng task đọc body vẫn chạy | Body và connection bị giữ nền | Hủy operation thật và đóng stream khi an toàn |
| Đẩy chunks vào queue unbounded | Heap tăng theo backlog | Backpressure và bounded queue |
| Giữ response body trong field/cache | Lifetime vượt request scope | Chuyển dữ liệu cần thiết sang representation có ownership rõ |
| Đọc body nhiều lần | Body one-shot bị tiêu thụ hoặc đóng | Buffer/copy có giới hạn nếu cần nhiều lần |
| Đóng HTTP client sau từng request | Mất connection reuse và tăng handshake | Quản lý client theo lifecycle service |
| Chỉ nhìn heap | Bỏ sót socket/connection pool resource | Theo dõi pool, body và network metrics |

## 28. Quy trình review response body lifecycle

1. **Xác định thư viện và phiên bản:** JDK HttpClient, HttpURLConnection, Apache, OkHttp hay reactive client.
2. **Xác định kiểu body:** String/byte array, file, InputStream, publisher hay buffer.
3. **Đọc contract:** response/body có Closeable không; body one-shot không; ai chịu trách nhiệm consume/release?
4. **Chọn cách kết thúc:** đọc hết, discard, close hoặc cancel.
5. **Đặt giới hạn:** body bytes, decoded size, processing time và số stream đồng thời.
6. **Quản lý error response:** vẫn đóng/consume body khi status không thành công.
7. **Nối async lifecycle:** stage cuối phải bao trùm mọi tác vụ còn dùng body.
8. **Xử lý cancellation/retry:** cleanup attempt trước khi retry; không nhầm timeout wrapper với operation đã dừng.
9. **Theo dõi connection pool:** active, idle, pending, acquire wait và reuse.
10. **Kiểm thử:** body rỗng/lớn, lỗi HTTP, body stream chậm, consumer throw, cancellation và retry.

## 29. Checklist review

- [ ] Đã xác định body handler và contract của đúng thư viện/phiên bản.
- [ ] Body buffered được giới hạn kích thước và memory budget.
- [ ] InputStream hoặc Stream body được đóng bằng try-with-resources.
- [ ] Publisher được consume hoặc cancel; không bỏ subscription đang hoạt động.
- [ ] Response lỗi vẫn có đường cleanup body.
- [ ] Body không được đọc nhiều lần nếu API one-shot.
- [ ] File download có cleanup cho file tạm/partial file.
- [ ] Retry chỉ bắt đầu sau khi attempt trước đã cleanup.
- [ ] Cancellation/timeout kết thúc operation đọc body thực tế.
- [ ] Async task giữ body có ownership và completion stage rõ.
- [ ] Reactive/reference-counted buffer tuân thủ retain/release contract.
- [ ] Connection pool/client được tái sử dụng theo đúng lifecycle.
- [ ] Có timeout và size limit cho body không tin cậy.
- [ ] Metrics bao gồm body bytes/read time, abandoned body và pool wait.
- [ ] Đã kiểm thử lỗi, timeout, cancellation, retry và shutdown.

Response body là một resource stream có vòng đời, không chỉ là dữ liệu đính kèm status code. Hãy chọn cách xử lý theo đúng contract của thư viện: buffer có giới hạn, đọc rồi đóng, discard hoặc cancel publisher. Đảm bảo cả response thành công lẫn lỗi đều kết thúc body đúng cách, giữ ownership xuyên suốt tác vụ bất đồng bộ và theo dõi connection pool cùng thời gian đọc. Điều đó giúp tránh giữ socket/stream ngoài ý muốn, giảm áp lực heap và duy trì khả năng tái sử dụng kết nối.

