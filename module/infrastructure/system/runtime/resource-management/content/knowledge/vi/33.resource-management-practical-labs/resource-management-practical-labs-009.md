# Sửa rò rỉ HTTP response body và giới hạn tải về

HTTP response body là một resource có vòng đời. Với response được đọc theo kiểu streaming, body thường giữ socket hoặc connection-pool slot cho tới khi dữ liệu được tiêu thụ hoặc stream được đóng. Nếu code chỉ đọc một phần rồi return, bỏ qua body ở nhánh lỗi, hoặc bị hủy giữa chừng mà không đóng stream, connection có thể không được tái sử dụng và tài nguyên tích lũy theo số request.

Một lỗi khác là tải toàn bộ response vào heap mà không có giới hạn. Một endpoint trả file lớn, response lỗi bất thường hoặc server bị xâm nhập có thể làm heap tăng mạnh, tạo GC pressure hoặc gây OutOfMemoryError. Bài thực hành này sửa cả hai vấn đề: **mọi response body phải có owner và đường đóng rõ ràng; mọi download phải có giới hạn byte thực tế, thời gian, concurrency và dung lượng lưu trữ**.

## 1. Mục tiêu bài thực hành

Sau bài này, người học có thể:

- Nhận diện response body bị bỏ quên ở success, error, retry và cancellation path.
- Phân biệt body streaming với body đã được buffer toàn bộ.
- Đóng body đúng lifecycle và bảo toàn connection reuse khi có thể.
- Tải file theo luồng với giới hạn byte thực tế.
- Không tin tuyệt đối Content-Length.
- Giới hạn thời gian, số download đồng thời và tổng disk budget.
- Xử lý partial file khi lỗi, timeout hoặc cancellation.
- Kiểm thử leak bằng request lặp lại và theo dõi resource metrics.

## 2. Mô hình lỗi thường gặp

Một HTTP client nhận response có status thành công, đọc một phần body rồi trả về:

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() == 200) {
    return response.body().readNBytes(1024);
}
return new byte[0];
~~~

Đoạn code có hai vấn đề:

1. InputStream không được đóng sau khi đọc 1 KiB.
2. Nhánh status khác 200 bỏ body hoàn toàn mà không đóng.

Body có thể vẫn giữ tài nguyên transport hoặc khiến connection không thể được tái sử dụng. Lỗi thường không xuất hiện ngay ở một request; nó tích lũy qua traffic và biểu hiện thành connection pending, socket/FD tăng hoặc acquisition latency tăng.

## 3. Vì sao response body là resource?

Với streaming body, client có thể giữ connection trong lúc nhận hoặc tiêu thụ dữ liệu. Tùy HTTP version và client implementation, body còn liên quan tới stream, socket, buffer, decompression state và connection-pool slot.

Đóng response body báo cho client rằng caller đã hoàn tất hoặc từ bỏ việc đọc. Client có thể tái sử dụng connection nếu body đã được tiêu thụ theo protocol và implementation cho phép; nếu đóng sớm, client có thể phải loại connection thay vì reuse.

Không giả định một body stream tự đóng chỉ vì method đọc một phần đã return.

## 4. Những đường code dễ làm rò rỉ body

Rà soát mọi nhánh kết thúc:

- Success path đọc hết hoặc chỉ đọc một phần.
- Non-2xx path ném exception trước khi đóng body.
- Validation path return sớm.
- Parse JSON/XML thất bại giữa chừng.
- Retry tạo request mới nhưng response cũ chưa đóng.
- Timeout/cancellation xảy ra khi stream đang được đọc.
- Async callback không chạy do future đã bị cancel.
- Download bị vượt giới hạn byte.
- File write thất bại hoặc hết disk.
- Redirect hoặc authentication challenge tạo response trung gian.

Mỗi response phải có một owner chịu trách nhiệm consume hoặc close. Không để trách nhiệm này phụ thuộc vào caller đoán xem body có còn được dùng hay không.

## 5. Xác định API đang dùng

Cách quản lý body phụ thuộc HTTP client:

| Client/API | Cách quản lý thường gặp |
|---|---|
| JDK HttpClient với BodyHandlers.ofInputStream | Đóng InputStream bằng try-with-resources |
| JDK HttpClient với ofByteArray/ofString | Body đã được buffer; chú ý giới hạn heap |
| HttpURLConnection | Đóng input/error stream và disconnect theo lifecycle |
| Apache HttpClient classic | Đóng response/entity stream; consume body khi cần reuse connection |
| Async/reactive client | Consume, cancel hoặc release theo contract của publisher/client |

Không trộn ví dụ của một thư viện với semantics của thư viện khác. Kiểm tra đúng phiên bản, đặc biệt với API async và connection pool.

## 6. JDK HttpClient: dùng try-with-resources

Với BodyHandlers.ofInputStream(), response body là InputStream do client cung cấp. Đặt stream trong try-with-resources để body được đóng khi đọc hết, parse lỗi, return hoặc ném exception.

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException(
                "Unexpected HTTP status: " + response.statusCode());
    }

    return body.readAllBytes();
}
~~~

Ví dụ này đã sửa lifecycle nhưng vẫn chưa an toàn cho body lớn vì readAllBytes() có thể cấp phát một mảng bằng toàn bộ response. Chỉ dùng cách buffer toàn bộ khi có giới hạn kích thước nhỏ, đáng tin cậy và được kiểm tra trước/ trong lúc đọc.

## 7. Không dùng ofByteArray hoặc ofString cho download không giới hạn

BodyHandlers.ofByteArray() và ofString() giữ toàn bộ body trong heap trước khi application xử lý. Nếu response lớn, nhiều request đồng thời có thể làm heap tăng theo:

~~~text
heap pressure
    ~= concurrent downloads
       x average buffered response size
       + parsing/object overhead
~~~

Đây chỉ là ước lượng, chưa tính bản sao tạm, decoder, TLS buffer và object graph. Không dùng ofByteArray/ofString cho file tải về có kích thước lớn hoặc do nguồn không đáng tin cậy kiểm soát.

## 8. ofFile không tự đặt giới hạn tải

BodyHandlers.ofFile() ghi body trực tiếp ra file, giảm áp lực heap. Tuy nhiên, handler này không tự áp dụng maximum download size của nghiệp vụ. Một server có thể gửi nhiều gigabyte và lấp đầy volume.

Dùng ofFile khi có quota được đảm bảo ở tầng khác hoặc có BodySubscriber tùy chỉnh thực thi byte limit. Nếu cần kiểm soát chính xác, streaming InputStream qua bounded copy loop là cách dễ kiểm tra.

## 9. Đóng body ở nhánh HTTP error

Không chỉ đóng body khi status 2xx. Với status 4xx/5xx, server vẫn có thể gửi body lớn, stack trace hoặc HTML error page.

Nếu không cần error payload, đóng body ngay sau khi kiểm tra status. Nếu cần diagnostic snippet, chỉ đọc một lượng byte nhỏ dưới timeout và sau đó đóng stream. Không đọc error body vô hạn chỉ để đưa toàn bộ nội dung vào exception message.

Không ghi nguyên error body vào log; response có thể chứa dữ liệu người dùng, token hoặc thông tin nội bộ.

## 10. Ví dụ xử lý body ở cả success và error

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    int status = response.statusCode();

    if (status < 200 || status >= 300) {
        throw new IOException("Remote service returned HTTP " + status);
    }

    return parseResponse(body);
}
~~~

Body luôn được đóng khi parse thành công hoặc thất bại. Nếu parseResponse() trả về object dựa trên lazy stream, ownership phải được chuyển rõ ràng; không đóng stream trước khi consumer hoàn tất.

## 11. Không để method trả stream mà không chuyển ownership

Một API có thể trả InputStream cho caller đọc sau. Khi đó, method không được đóng stream trước khi return, nhưng phải chuyển ownership rõ ràng và yêu cầu caller đóng.

~~~java
public InputStream openResponse(URI uri) throws IOException, InterruptedException {
    HttpResponse<InputStream> response =
            client.send(buildRequest(uri),
                    HttpResponse.BodyHandlers.ofInputStream());

    if (response.statusCode() != 200) {
        response.body().close();
        throw new IOException("Unexpected status " + response.statusCode());
    }

    return response.body(); // Caller owns the returned stream.
}
~~~

Contract phải nói rõ caller sở hữu stream và phải đóng nó. Cách an toàn hơn cho API nội bộ thường là nhận callback/consumer để việc mở, đọc và đóng nằm trong cùng scope.

## 12. Ưu tiên API consume trong một scope

Một hàm callback giúp giữ ownership trong một nơi:

~~~java
public <T> T withResponseBody(
        URI uri,
        Function<InputStream, T> consumer)
        throws IOException, InterruptedException {

    HttpResponse<InputStream> response =
            client.send(buildRequest(uri),
                    HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException("Unexpected status " + response.statusCode());
        }

        return consumer.apply(body);
    }
}
~~~

Ví dụ rút gọn; nếu consumer cần ném checked exception, hãy định nghĩa functional interface phù hợp. Không cho consumer giữ stream sau khi callback kết thúc.

## 13. Phân biệt consume hết với close sớm

Đọc hết body thường giúp HTTP client tái sử dụng connection tốt hơn. Đóng sớm vẫn giải phóng ownership ở application layer nhưng client có thể phải hủy stream hoặc loại connection tùy protocol và implementation.

Với body lớn không cần dùng, không nhất thiết phải tải hết chỉ để reuse connection. Cân bằng giữa bandwidth, thời gian và connection reuse. Đóng body sớm có thể là lựa chọn đúng nếu response không còn giá trị.

## 14. Content-Length chỉ là tín hiệu sớm

Content-Length có thể:

- Không tồn tại với chunked/streamed response.
- Không có ý nghĩa tương đương với số byte sau giải nén.
- Bị server/proxy khai báo sai.
- Không đại diện cho kích thước dữ liệu sau transform ở application layer.

Nếu Content-Length lớn hơn giới hạn, có thể từ chối sớm. Nhưng nếu header thiếu hoặc nhỏ hơn dữ liệu thực tế, application vẫn phải đếm byte trong lúc đọc và dừng khi vượt cap.

Không dùng header này làm cơ chế bảo vệ duy nhất.

## 15. Giới hạn byte thực tế trong lúc streaming

Dùng một counter tăng theo số byte thực sự đọc. Trước khi ghi chunk mới, kiểm tra chunk có làm vượt maximum hay không:

~~~java
private static long copyBounded(
        InputStream input,
        Path target,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[8192];
    long total = 0;

    try (OutputStream output = Files.newOutputStream(target)) {
        while (true) {
            long remaining = maxBytes - total;
            int requestSize = (int) Math.min(
                    buffer.length,
                    remaining < buffer.length ? remaining + 1 : buffer.length);
            int count = input.read(buffer, 0, requestSize);
            if (count == -1) {
                break;
            }

            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedIOException("Download interrupted");
            }

            if ((long) count > remaining) {
                throw new IOException("Download exceeds configured byte limit");
            }

            output.write(buffer, 0, count);
            total += count;
        }
    }

    return total;
}
~~~

Điều kiện dùng maxBytes - total tránh cộng vượt giới hạn. Mỗi lần đọc chỉ lấy phần còn lại cộng tối đa một byte probe để xác định body có vượt cap hay không; byte probe không được ghi ra file. Buffer có kích thước cố định nên memory use của copy loop không tăng theo kích thước file.

## 16. Kiểm tra Content-Length trước khi tạo file

Sau khi nhận headers, kiểm tra declared length nếu có:

~~~java
long declaredLength = response.headers()
        .firstValueAsLong("Content-Length")
        .orElse(-1L);

if (declaredLength > maxBytes) {
    throw new IOException("Declared response size exceeds limit");
}
~~~

Đặt kiểm tra này bên trong scope đã sở hữu response body để body vẫn được đóng khi từ chối. Dù header vượt giới hạn đã được phát hiện, không return hoặc throw trước khi close body.

Nếu declared length âm hoặc không có, tiếp tục với streaming counter. Nếu header nhỏ hơn actual, bounded copy loop vẫn bảo vệ giới hạn.

## 17. Tải về file qua temporary file

Không ghi trực tiếp vào destination cuối cùng. Nếu download lỗi giữa chừng, consumer khác có thể nhìn thấy file dở.

Quy trình an toàn:

1. Tạo temporary file trong cùng filesystem với destination.
2. Stream body vào file với byte cap.
3. Đóng output stream.
4. Xác nhận body đã kết thúc bình thường.
5. Publish bằng atomic move nếu filesystem hỗ trợ.
6. Nếu bất kỳ bước nào lỗi, xóa temporary file.

Đặt temp file trong cùng directory giúp atomic rename có khả năng được hỗ trợ. Nếu atomic move không được hỗ trợ, quyết định rõ fallback; không tuyên bố thao tác là atomic khi dùng move thông thường.

## 18. Ví dụ downloader có byte limit và cleanup

Ví dụ dưới đây dùng JDK HttpClient và yêu cầu destination chưa tồn tại để atomic move có semantics rõ:

~~~java
public Path download(
        URI uri,
        Path destination,
        long maxBytes,
        Duration requestTimeout)
        throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(requestTimeout)
            .GET()
            .build();

    HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        int status = response.statusCode();

        if (status < 200 || status >= 300) {
            throw new IOException("Download failed with HTTP " + status);
        }

        long declared = response.headers()
                .firstValueAsLong("Content-Length")
                .orElse(-1L);

        if (declared > maxBytes) {
            throw new IOException("Declared size exceeds download limit");
        }

        Path absoluteTarget = destination.toAbsolutePath();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);
        if (Files.exists(absoluteTarget)) {
            throw new FileAlreadyExistsException(absoluteTarget.toString());
        }

        Path temporary = Files.createTempFile(parent, ".download-", ".part");
        boolean published = false;
        Throwable primaryFailure = null;

        try {
            long copied = copyBounded(body, temporary, maxBytes);
            if (declared >= 0 && copied != declared) {
                throw new IOException("Received byte count differs from Content-Length");
            }
            Files.move(temporary, absoluteTarget,
                    StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return absoluteTarget;
        } catch (IOException failure) {
            primaryFailure = failure;
            throw failure;
        } catch (RuntimeException failure) {
            primaryFailure = failure;
            throw failure;
        } finally {
            if (!published) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupFailure) {
                    if (primaryFailure != null) {
                        primaryFailure.addSuppressed(cleanupFailure);
                    } else {
                        throw cleanupFailure;
                    }
                }
            }
        }
    }
}
~~~

Ví dụ lược bỏ kiểm tra destination policy, content type, read deadline và concurrency gate để tập trung vào body ownership. Production cần thêm các giới hạn đó. Destination phải là path duy nhất được caller reserve; kiểm tra exists là bảo vệ sớm nhưng không thay thế cơ chế tránh concurrent writer. Nếu destination đã tồn tại, dùng versioned target hoặc một quy trình thay thế có semantics rõ; không dựa vào hành vi replace không đồng nhất của atomic move. Nếu body được giải nén trước khi copy, không so sánh số byte decoded với Content-Length của representation nén.

## 19. Body và temporary file phải cùng được cleanup

Có hai resource độc lập trong downloader:

- InputStream do HTTP client sở hữu và chuyển quyền đọc cho downloader.
- Temporary file/output stream do downloader tạo và sở hữu.

Try-with-resources đóng body và output stream. finally xóa temp file nếu chưa publish. Không để cleanup file phụ thuộc vào việc body close thành công; cleanup path cần cố gắng giải phóng cả hai và ghi nhận lỗi nếu một thao tác thất bại.

Nếu xóa temp file cũng lỗi, không che mất lỗi download chính. Ghi cleanup failure riêng, kèm path nội bộ hoặc artifact ID có kiểm soát.

## 20. Giới hạn download sau giải nén

Nếu ứng dụng nhận compressed content rồi giải nén, byte cap phải áp dụng cho dữ liệu sau giải nén vì đó là lượng byte sẽ được parse/ghi hoặc giữ trong memory.

Một payload nén nhỏ có thể mở rộng thành dữ liệu rất lớn. Với pipeline decompression, cân nhắc hai giới hạn:

- Wire/compressed bytes nhận từ network.
- Decoded bytes sau decompression.

Nếu dùng GZIPInputStream, đặt bounded copy trên stream đã giải nén để giới hạn output. Giới hạn compressed bytes cần đặt ở tầng đọc network hoặc subscriber tương ứng. Không tin Content-Length compressed để suy ra decoded size.

## 21. Giới hạn theo thời gian

Byte cap không bảo vệ khỏi server gửi từng byte rất chậm hoặc dừng giữa chừng. Cần có:

- Connect timeout.
- Request/header timeout.
- Body read/idle timeout.
- Overall download deadline.
- Timeout cho ghi storage nếu backend có thể block.

Với JDK HttpClient và BodyHandlers.ofInputStream(), request timeout không nên được coi là bảo đảm duy nhất cho toàn bộ thời gian đọc stream sau khi response được trả về. Cần cơ chế read/deadline riêng: async BodySubscriber có cancellation, hoặc client/transport có read timeout phù hợp.

Một vòng lặp chỉ kiểm tra deadline sau mỗi lần read không thể ngăn một read đang block vô hạn. Deadline phải có khả năng đóng/cancel operation đang chờ.

## 22. Cancellation phải đóng body

Khi người dùng hủy download hoặc request deadline hết:

1. Đánh dấu operation là cancellation requested.
2. Hủy/cancel network exchange theo API client.
3. Đóng response body nếu đã được giao cho consumer.
4. Ngừng ghi file.
5. Đóng output stream.
6. Xóa temporary file chưa publish.
7. Chờ worker/async child xác nhận đã dừng trong budget.
8. Ghi cleanup outcome.

Future.cancel(true) chỉ yêu cầu hủy và có thể interrupt worker. Nó không chứng minh body đã đóng. Owner của stream phải có đường close thực sự.

## 23. Race trong async response

Trong async flow, timeout có thể xảy ra trước khi response headers tới. Response vẫn có thể hoàn tất sau khi caller đã ngừng quan tâm.

Khi callback nhận được response, callback phải kiểm tra operation state. Nếu operation đã bị cancel hoặc không còn consumer, đóng body ngay. Nếu chuyển body cho một task khác, ownership transfer phải được đồng bộ và chỉ có một owner đóng.

Không chỉ cancel CompletableFuture bên ngoài rồi bỏ qua response body có thể đến muộn. Thiết kế một state machine nhỏ cho response ownership: NOT_RECEIVED, OWNED_BY_CONSUMER, CLOSING, CLOSED.

## 24. Giới hạn số download đồng thời

Ngay cả khi mỗi download bị giới hạn 50 MiB, 100 download đồng thời vẫn có thể tiêu thụ tới nhiều gigabyte disk và bandwidth.

Dùng semaphore/bulkhead hoặc bounded executor để giới hạn concurrency. Cần tính cả:

- Download đang nhận body.
- File đang chờ publish.
- Download retry.
- Download đang cleanup.
- Temporary file chưa xóa.
- Decoded copy hoặc staging copy.

Khi hết slot, reject hoặc queue trong giới hạn; không tạo unbounded task queue chứa hàng nghìn download đang chờ.

## 25. Tính aggregate disk budget

Một ước lượng bảo thủ:

~~~text
peak_download_storage
    <= max_concurrent_downloads
       x max_bytes_per_download
       + staging_and_retry_reserve
       + existing_artifact_reserve
~~~

Cộng thêm log, heap dump, upload staging và file tạm khác trên cùng filesystem. Kiểm tra quota/volume size trước khi bắt đầu, nhưng nhớ rằng free-space check là snapshot và có race với process khác.

Disk quota của container/volume mới là giới hạn cuối cùng. Nếu có nhiều tenant, cần quota công bằng để một tenant không chiếm toàn bộ capacity.

## 26. Giới hạn heap khi xử lý response

Streaming xuống file giảm heap pressure nhưng không loại bỏ mọi allocation:

- Buffer copy cố định.
- TLS/network buffers.
- Decompression buffers.
- Parser state.
- Metadata và object graph nếu parse vào memory.
- Logging/error snippets.

Nếu response là JSON lớn, streaming file rồi parse toàn bộ file vẫn có thể tạo heap spike. Dùng streaming parser hoặc giới hạn kích thước trước khi materialize object graph.

Không biến một giới hạn file size thành giả định rằng parsing sẽ an toàn trong heap.

## 27. Xử lý response status và redirect

Xác định status hợp lệ trước khi publish file. Với download, có thể cần xử lý 200 hoặc 206 nếu hỗ trợ range; không mặc định mọi 2xx đều có semantics giống nhau.

Redirect cần policy rõ:

- Chỉ cho phép scheme an toàn như HTTPS theo yêu cầu.
- Validate host đích và port.
- Giới hạn số redirect.
- Không forward credential sang origin khác ngoài policy.
- Áp dụng byte/time budget cho toàn chuỗi redirect.
- Đóng body của response redirect trước khi đi tiếp nếu client API yêu cầu caller xử lý.

Không để redirect chuyển download sang host không được phép hoặc làm vòng lặp request.

## 28. Kiểm tra content type và tên file

Content-Type do server gửi có thể sai hoặc giả mạo. Nếu file sẽ được xử lý, kiểm tra loại nội dung theo contract và nếu cần xác thực signature/magic bytes.

Không dùng Content-Disposition filename trực tiếp làm path. Tên file có thể chứa path traversal, separator hoặc ký tự bất thường. Sinh tên file nội bộ hoặc chỉ lấy basename sau khi validate; giữ destination trong thư mục được phép.

Không thực thi file vừa tải. Nếu cần scan, chuyển qua pipeline kiểm tra riêng trước khi publish cho consumer.

## 29. HttpURLConnection: đóng cả input stream và error stream

Với HttpURLConnection, non-2xx có thể làm getInputStream() ném IOException; error body có thể nằm trong getErrorStream(). Đóng stream thích hợp và disconnect trong finally:

~~~java
HttpURLConnection connection =
        (HttpURLConnection) url.openConnection();

try {
    connection.setConnectTimeout(3_000);
    connection.setReadTimeout(5_000);

    int status = connection.getResponseCode();
    InputStream raw = status >= 400
            ? connection.getErrorStream()
            : connection.getInputStream();

    if (raw != null) {
        try (InputStream body = raw) {
            if (status < 200 || status >= 300) {
                throw new IOException("HTTP status " + status);
            }
            copyBounded(body, temporaryPath, maxBytes);
        }
    } else if (status < 200 || status >= 300) {
        throw new IOException("HTTP status " + status);
    }
} finally {
    connection.disconnect();
}
~~~

Ví dụ tập trung vào stream lifecycle; production vẫn cần temporary-file publish, Content-Length precheck, total deadline và aggregate concurrency budget. Read timeout thường giới hạn thời gian chờ dữ liệu giữa các lần đọc, không thay thế overall deadline.

## 30. Apache HttpClient classic: đóng response

Với Apache HttpClient classic, dùng CloseableHttpResponse trong try-with-resources và đóng entity stream nếu đọc trực tiếp:

~~~java
try (CloseableHttpResponse response = client.execute(request)) {
    int status = response.getCode();
    HttpEntity entity = response.getEntity();

    if (status < 200 || status >= 300) {
        throw new IOException("HTTP status " + status);
    }

    if (entity != null) {
        try (InputStream body = entity.getContent()) {
            copyBounded(body, temporaryPath, maxBytes);
        }
    }
}
~~~

Tên API khác nhau giữa HttpClient 4.x và 5.x; ví dụ minh họa cho classic blocking client. Đóng response bảo đảm resource ownership được kết thúc; việc consume entity đầy đủ thường giúp connection reuse. Nếu body quá lớn và bị từ chối sớm, client có thể phải đóng connection thay vì tái sử dụng.

## 31. Reactive/async body phải được consume hoặc cancel

Trong reactive client, response body thường là publisher/stream. Subscription phải được consume, cancel hoặc release theo contract của thư viện.

Các lỗi thường gặp:

- Không subscribe nên body không được xử lý theo lifecycle mong muốn.
- Subscribe nhưng không xử lý error/cancel signal.
- Dùng collectList/aggregate để buffer toàn bộ body.
- Timeout downstream nhưng upstream subscription vẫn chạy.
- Cancel outer publisher nhưng không giải phóng buffer hoặc file channel.
- Nhiều subscriber cùng cố consume một body không replay.

Dùng operators có giới hạn byte, timeout và cancellation propagation. Kiểm tra API release/discard của đúng client; không gọi release thủ công nếu framework đã chuyển ownership cho operator khác.

## 32. Retry không được bỏ response cũ

Trước khi retry vì status hoặc lỗi tạm thời, response attempt trước phải được consume/close theo policy. Nếu retry ngay khi body cũ còn mở, mỗi attempt có thể giữ một connection.

Retry policy nên giới hạn:

- Số attempt.
- Tổng deadline.
- Tổng bytes nhận qua mọi attempt.
- Số download đồng thời.
- Backoff và jitter.
- Các status/error được phép retry.

Nếu response body không cần, đóng body trước khi schedule retry. Không retry lỗi vượt byte cap hoặc lỗi policy như host không được phép.

## 33. Range/resume download cũng cần byte accounting

HTTP Range có thể tải từng phần và resume sau lỗi. Khi đó cần kiểm tra:

- Status 206 và Content-Range khớp offset mong đợi.
- Tổng file sau khi ghép không vượt maxBytes.
- ETag/If-Range hoặc validator bảo đảm các phần thuộc cùng một representation.
- Temp partial file được giữ theo retention/quota.
- Retry không ghi đè sai offset.
- Response body của từng range được đóng.

Không nối bytes từ hai phiên bản file khác nhau chỉ vì server trả status thành công.

## 34. Quan sát response body lifecycle

Metrics nên phân biệt:

| Metric | Ý nghĩa |
|---|---|
| http_response_bodies_open | Body stream đang được application sở hữu |
| http_response_bodies_closed_total | Số body đã đóng |
| http_response_body_close_failures_total | Lỗi khi close nếu client expose được |
| http_response_body_bytes_total | Số byte thực đọc |
| http_download_rejected_total | Download bị từ chối theo policy |
| http_download_active | Download đang chạy |
| http_download_temp_bytes | Tổng byte staging hiện tại |
| http_download_cleanup_failures_total | Lỗi xóa temp file |
| http_download_duration_seconds | Thời gian download |
| http_download_cancelled_total | Download bị hủy |

Tên metric là gợi ý. Gauge open body cần tăng khi ownership bắt đầu và giảm khi body close; không chỉ tăng ở lúc request gửi đi.

## 35. Dấu hiệu leak trong production

Các tín hiệu có thể đi cùng nhau:

- Connection pool leased/active tăng nhưng request rate không tăng tương ứng.
- Pending acquisition và acquisition p95/p99 tăng.
- Số socket hoặc FD tăng theo thời gian.
- Nhiều connection ở trạng thái CLOSE_WAIT hoặc connection churn tăng.
- HTTP request timeout xuất hiện sau một giai đoạn tải ổn định.
- Heap tăng nếu body được buffer toàn bộ.
- Temp file và disk usage tăng nếu download không cleanup.
- Thread dump có nhiều worker block trong body read hoặc chờ pool.

Không dùng một metric đơn lẻ để kết luận. So sánh body-open gauge, bytes, close count, connection-pool metrics và request trace.

## 36. Kiểm thử regression cho body leak

Tạo HTTP test server có endpoint:

- Trả body nhỏ thành công.
- Trả status 500 với body.
- Trả body lớn hơn byte limit.
- Trả body chunked không có Content-Length.
- Gửi body chậm.
- Ngắt kết nối giữa chừng.
- Trả redirect.
- Trả response rỗng.

Gọi lặp nhiều lần và xác minh số body open trở về 0, connection pool không cạn, FD/socket không tăng đơn điệu và temp directory không tích lũy file.

Một test chỉ gọi một lần không đủ để phát hiện leak tích lũy.

## 37. Kiểm thử byte cap và partial-file cleanup

Các test cần xác minh:

1. Body đúng bằng maxBytes được chấp nhận.
2. Body lớn hơn maxBytes một byte bị từ chối.
3. Không có Content-Length vẫn bị giới hạn theo actual bytes.
4. Content-Length khai báo nhỏ nhưng body vượt cap vẫn bị chặn.
5. Content-Length lớn hơn cap bị từ chối sớm.
6. Body bị truncate làm download thất bại.
7. Disk write exception đóng body và xóa temp file.
8. Cancellation đóng body và xóa temp file.
9. Destination cuối không xuất hiện khi download thất bại.
10. Atomic publish chỉ xảy ra sau khi body hoàn tất và output đã đóng.

Dùng filesystem test directory riêng và dọn sau test. Không test bằng cách tải file lớn tùy tiện vào ổ đĩa developer.

## 38. Kiểm thử concurrency và aggregate budget

Chạy nhiều download đồng thời ở mức max concurrency, sau đó thử thêm một request. Xác minh request vượt capacity bị queue trong giới hạn hoặc reject theo policy.

Kiểm tra peak staging bytes không vượt budget đã định. Khi một download fail/cancel, slot concurrency và byte reservation phải được trả đúng một lần.

Nếu dùng semaphore, release trong finally và chỉ release khi acquire thành công. Nếu queue task bị hủy trước khi bắt đầu, reservation đã giữ lúc submit cũng phải được trả.

## 39. Checklist review

- [ ] Mỗi streaming response body có owner duy nhất.
- [ ] Body được đóng ở success, non-2xx, parse failure và early return.
- [ ] Retry không bắt đầu khi body attempt trước còn bị bỏ quên.
- [ ] Cancellation/timeout đóng body và dừng consumer.
- [ ] Async response đến muộn vẫn được đóng nếu không còn consumer.
- [ ] Không dùng ofByteArray/ofString cho body lớn không giới hạn.
- [ ] Không coi ofFile là byte cap.
- [ ] Content-Length chỉ dùng để từ chối sớm.
- [ ] Actual bytes được đếm trong lúc streaming.
- [ ] Có cap sau decompression nếu có giải nén.
- [ ] Download có connect, request, read và overall deadline phù hợp.
- [ ] Số download đồng thời và queue đều bounded.
- [ ] Aggregate disk budget có tính staging/retry và artifact khác.
- [ ] Temporary file được tạo trong thư mục kiểm soát.
- [ ] Partial file bị xóa khi lỗi/cancel.
- [ ] Destination chỉ publish sau khi download hoàn tất.
- [ ] Redirect, host, scheme, content type và filename được validate.
- [ ] Response error body được giới hạn hoặc đóng ngay.
- [ ] Metrics thể hiện body ownership, byte count và cleanup.
- [ ] Regression test bao phủ status, size, chunked, slow, truncate và cancellation.
- [ ] Lặp test không làm tăng outstanding body, FD, socket hoặc temp file.

Một HTTP response body streaming phải được tiêu thụ hoặc đóng trong lifecycle của operation. Với download, hãy kiểm tra Content-Length để từ chối sớm nhưng luôn đếm actual bytes, stream qua buffer cố định, giới hạn thời gian và concurrency, ghi vào temporary file rồi chỉ publish khi hoàn tất. Khi lỗi hoặc cancellation xảy ra, body, output stream, temporary file và reservation đều phải được giải phóng; load test cần chứng minh số dư trở về baseline sau nhiều chu kỳ, không chỉ chứng minh một request tải thành công.

