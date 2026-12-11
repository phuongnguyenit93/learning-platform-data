# Đóng tài nguyên, xóa file tạm và xử lý tải dở

## 1. Vì sao vòng đời file và response body quan trọng?

Bài thuộc chương **File và streaming** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Một HTTP client tin cậy không chỉ gửi request và nhận status code. Khi upload/download file hoặc đọc response dạng stream, ứng dụng phải quản lý vòng đời của nhiều tài nguyên: response body, input/output stream, file channel, pooled buffer, connection, file tạm và metadata của lần tải.

Giả sử ứng dụng tải báo cáo 2 GB từ Partner API. Client nhận được response 200, ghi được 600 MB thì mạng bị ngắt. Nếu code để file đích mang tên báo cáo cuối cùng, người dùng hoặc job khác có thể đọc nhầm file chưa hoàn chỉnh. Nếu không đóng response stream, connection có thể không được trả lại pool. Nếu file tạm không được xóa, disk đầy sau nhiều lần lỗi. Nếu code gom toàn bộ body vào byte array, heap có thể cạn trước khi download hoàn tất.

**Mục tiêu của bài:** chỉ công bố file khi dữ liệu đã tải và xác minh xong; luôn giải phóng response, stream, channel và buffer; dọn file tạm khi lỗi/hủy; và chỉ resume khi giao thức cho phép xác nhận dữ liệu tiếp nối thuộc cùng một phiên bản tài nguyên.

Sau bài học, bạn có thể:

- Quản lý response body và stream trong JDK HttpClient, Spring RestClient và WebClient.
- Streaming file theo chunk, giới hạn kích thước thực tế và tránh tải toàn bộ file vào heap.
- Ghi vào file tạm trong cùng filesystem, xác minh dữ liệu rồi atomic move sang file đích.
- Xử lý lỗi HTTP, lỗi mạng giữa body, disk full, timeout và caller cancellation.
- Phân biệt xóa file tạm với giữ partial download để resume.
- Resume an toàn bằng Range/If-Range, ETag và Content-Range khi server hỗ trợ.
- Quản lý DataBuffer được pool trong Reactor, tránh leak/double release.
- Thiết kế upload có thể phát lại, multipart và cleanup.
- Kiểm thử tải dở, response bị cắt, hủy giữa chừng, restart và disk exhaustion.

**Phạm vi:** Java 17+, JDK HttpClient, Spring Framework 6.x, WebClient/Reactor Netty. API cụ thể cần đối chiếu phiên bản dependency của dự án. Các đoạn mã dùng đường dẫn và host giả; cần áp dụng allowlist, quyền filesystem, TLS và giới hạn tài nguyên của môi trường thực.

## 2. Những tài nguyên nào phải được giải phóng?

Một download HTTP có thể giữ nhiều tài nguyên cùng lúc:

| Tài nguyên | Được tạo/nhận ở đâu | Phải giải phóng khi nào? |
|---|---|---|
| HTTP response body | BodyHandler hoặc response object | Sau khi đọc xong, bỏ qua body hoặc xảy ra lỗi/hủy |
| InputStream | BodyHandlers.ofInputStream, ClientHttpResponse | Sau khi copy xong hoặc dừng đọc |
| OutputStream / FileChannel | File API | Sau khi ghi xong hoặc có lỗi |
| AsynchronousFileChannel | Reactive file writer | Sau khi publisher complete/error/cancel |
| Pooled DataBuffer | WebClient/Reactor Netty | Sau khi buffer đã được ghi/tiêu thụ hoặc bị discard |
| HTTP connection | Connection pool | Khi body được tiêu thụ/đóng hoặc response được release |
| Temporary file | Download/upload workflow | Sau publish thành công, lỗi, cancellation hoặc hết retention |
| Sidecar metadata | Resume workflow | Khi hoàn tất, hủy resume hoặc metadata hết hạn |

**Đóng response body là một phần của quản lý connection.** Với connection pooling, nếu caller không tiêu thụ hoặc đóng body, transport có thể không tái sử dụng connection đúng cách. Một request thành công về status nhưng để body mở vẫn có thể làm pool cạn dần.

Không phải mọi API đều yêu cầu gọi close trên cùng một object. Một số callback/response handler của framework quản lý lifecycle khi callback kết thúc; một số stream phải được đóng trực tiếp. Hãy đọc contract của đúng API và chọn một nơi sở hữu việc đóng tài nguyên.

### 2.1. Ba nguyên tắc

1. **Một owner rõ ràng:** xác định method/component nào sở hữu response stream, output stream, channel và temp file.
2. **Cleanup trong mọi đường thoát:** success, HTTP error, parse/write error, timeout, interruption và cancellation.
3. **Không công bố dữ liệu dở:** file tạm chỉ trở thành file đích sau khi body hoàn tất và các kiểm tra cần thiết đã pass.

```mermaid
flowchart TD
    A[Nhận response] --> B{HTTP status hợp lệ?}
    B -->|Không| C[Đọc error body có giới hạn hoặc release]
    C --> Z[Đóng response / cleanup]
    B -->|Có| D[Tạo file tạm]
    D --> E[Stream từng chunk vào temp]
    E --> F{Body hoàn tất và hợp lệ?}
    F -->|Không: lỗi/hủy/quá kích thước| G[Xóa temp hoặc giữ theo resume policy]
    G --> Z
    F -->|Có| H[Kiểm tra length/checksum/type]
    H --> I{Validation pass?}
    I -->|Không| G
    I -->|Có| J[Atomic move sang file đích]
    J --> K[Đánh dấu hoàn tất]
    K --> Z
```

## 3. Không đọc file lớn vào bộ nhớ

Cách nguy hiểm:

```java
byte[] allBytes = response.bodyToMono(byte[].class).block();
Files.write(target, allBytes);
```

Cách này giữ toàn bộ file trong heap. Với file lớn hoặc nhiều download đồng thời, memory usage tăng theo tổng kích thước payload, cộng overhead của buffer và object. Một file 500 MB không có nghĩa heap chỉ cần 500 MB; còn có copy, decode, aggregation và các request khác.

**Streaming** xử lý từng chunk:

```text
network -> response body -> bounded buffer -> file channel
                      từng chunk
```

Bộ nhớ cần thiết gần với buffer/concurrency được giới hạn thay vì kích thước toàn file. Tuy nhiên, streaming không tự bảo đảm tài nguyên hữu hạn: vẫn cần giới hạn số download đồng thời, số bytes, thời gian, disk usage và queue.

### 3.1. Kiểm tra Content-Length và đếm bytes thực tế

Content-Length hữu ích để từ chối sớm file quá lớn, nhưng header có thể vắng mặt (chunked transfer), sai hoặc không đáng tin. Luôn đếm số bytes thực tế đã nhận:

- Nếu Content-Length có mặt và lớn hơn maxBytes, từ chối trước khi ghi.
- Trong khi stream, cộng readableByteCount/số byte đọc; dừng ngay khi vượt giới hạn.
- Sau khi hoàn tất, so sánh actual bytes với expected length nếu hợp đồng yêu cầu.
- Với HTTP 206, Content-Length là kích thước phần response; tổng tài nguyên nằm trong Content-Range.
- Nếu dùng content encoding/compression, xác định giới hạn áp dụng cho representation truyền trên wire hay bytes sau giải nén; cần chống decompression bomb.

Không tin Content-Type hoặc phần mở rộng file do server gửi như một bằng chứng nội dung an toàn. Với file nhạy cảm, kiểm tra magic bytes/signature, checksum và quy tắc nghiệp vụ.

## 4. JDK HttpClient: đọc InputStream và đóng rõ ràng

BodyHandlers.ofInputStream cho phép xử lý body theo stream thay vì gom toàn bộ vào heap. Client nhận response cùng InputStream; ứng dụng chịu trách nhiệm đóng stream sau khi sử dụng.

Ví dụ download vào file tạm, giới hạn bytes và chỉ publish sau khi ghi hoàn tất:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Duration;

public final class StreamingDownloader {
    private final HttpClient client;

    public StreamingDownloader(HttpClient client) {
        this.client = client;
    }

    public Path download(
            URI uri, Path target, long maxBytes)
            throws IOException, InterruptedException {

        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes must be positive");
        }

        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(parent, ".download-", ".part");
        boolean published = false;

        try {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMinutes(10))
                    .header("Accept", "application/octet-stream")
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream input = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IOException(
                            "Unexpected download status: "
                                    + response.statusCode());
                }

                long declaredLength = response.headers()
                        .firstValueAsLong("Content-Length")
                        .orElse(-1L);

                if (declaredLength > maxBytes) {
                    throw new IOException("Download exceeds size limit");
                }

                long total = 0L;
                byte[] buffer = new byte[64 * 1024];

                try (OutputStream output = Files.newOutputStream(
                        temp,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {

                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        total += count;
                        if (total > maxBytes) {
                            throw new IOException(
                                    "Download exceeded actual byte limit");
                        }
                        output.write(buffer, 0, count);
                    }
                    output.flush();
                }

                if (declaredLength >= 0 && total != declaredLength) {
                    throw new IOException(
                            "Incomplete body: expected " + declaredLength
                                    + " bytes, received " + total);
                }
            }

            try {
                Files.move(temp, absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException error) {
                throw new IOException(
                        "Filesystem does not support atomic publication",
                        error);
            }

            published = true;
            return absoluteTarget;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
```

Các điểm cần hiểu:

- try-with-resources đóng InputStream và OutputStream ngay cả khi đọc/ghi ném exception.
- HTTP status được kiểm tra trước khi chấp nhận body như một file thành công.
- Content-Length chỉ là kiểm tra sớm; vòng lặp vẫn đếm bytes thực tế.
- Temp file nằm cạnh target để tránh move xuyên filesystem.
- ATOMIC_MOVE giúp người đọc không nhìn thấy file đích trong trạng thái ghi dở. Nếu filesystem không hỗ trợ, ví dụ dừng thay vì âm thầm publish không nguyên tử.
- Ví dụ không ghi đè target có sẵn. Nếu nghiệp vụ cho phép replace, cần quy định rõ và kiểm tra semantics của filesystem khi kết hợp ATOMIC_MOVE với REPLACE_EXISTING.
- Files.deleteIfExists trong finally dọn temp khi lỗi. Nếu process bị kill hoặc máy mất điện, finally không chạy; cần cơ chế janitor cho file mồ côi.
- Request timeout không thay thế deadline cho toàn bộ thời gian đọc stream. Đặt deadline tổng và cơ chế hủy/đóng stream khi vượt hạn; InputStream.read có thể đang block và không cung cấp per-read timeout tổng quát.

### 4.1. BodyHandlers.ofFile có dùng được không?

BodyHandlers.ofFile ghi body xuống file thay vì giữ toàn bộ trong memory. Đây là lựa chọn hữu ích khi muốn client hoàn tất body handling trước khi trả response. Nhưng **không ghi trực tiếp vào đường dẫn file cuối cùng** nếu file chỉ được coi là hợp lệ sau khi tải xong.

Dùng unique temp path, chọn OpenOption rõ ràng, kiểm tra status/headers và xác minh file sau khi response hoàn tất. Nếu status lỗi, body handler vẫn có thể ghi error body vào file; phải xóa temp và không publish. Nếu cần quyết định body handler dựa trên status, dùng custom BodyHandler/BodySubscriber hoặc nhận InputStream như ví dụ trên.

### 4.2. Timeout và cancellation khi stream đang đọc

Với body dạng stream, thời điểm nhận headers không đồng nghĩa body đã đọc hết. HttpRequest.timeout không nên được xem là deadline end-to-end cho toàn bộ xử lý file nếu ứng dụng tiếp tục đọc stream sau khi nhận response.

Thiết kế an toàn cần:

1. Deadline được tạo trước khi gửi request.
2. Mỗi vòng đọc kiểm tra thời gian còn lại hoặc chạy dưới một cơ chế deadline có khả năng đóng stream.
3. Khi caller cancel/interruption/deadline hết, đóng input stream và output stream.
4. Xóa temp hoặc giữ partial theo resume policy rõ ràng.
5. Không publish file khi body bị ngắt giữa chừng.

Không chỉ gọi Future.get(timeout) rồi bỏ task blocking chạy nền. Nếu task vẫn đọc socket/ghi disk, tài nguyên vẫn bị chiếm. Cancellation phải nối tới stream/transport và cleanup.

## 5. Spring RestClient: đọc body trong callback có lifecycle rõ

Với Spring RestClient, exchange(...) cho phép xử lý ClientHttpResponse trực tiếp. Đây là lựa chọn phù hợp khi cần stream body ra file, kiểm tra status và đóng stream trong cùng callback.

Mẫu rút gọn:

```java
Path downloadWithRestClient(
        RestClient restClient, String fileId, Path temp)
        throws IOException {

    return restClient.get()
            .uri("/files/{id}", fileId)
            .exchange((request, response) -> {
                if (!response.getStatusCode().is2xxSuccessful()) {
                    // Không coi error body là file đích.
                    try (InputStream errorBody = response.getBody()) {
                        byte[] smallError = errorBody.readNBytes(4096);
                    }
                    throw new IllegalStateException(
                            "Download failed: " + response.getStatusCode());
                }

                try (InputStream input = response.getBody();
                     OutputStream output = Files.newOutputStream(
                             temp, StandardOpenOption.TRUNCATE_EXISTING,
                             StandardOpenOption.WRITE)) {
                    input.transferTo(output);
                }

                return temp;
            });
}
```

Đây là skeleton cho file tạm đã được tạo bởi caller. Trong production phải bổ sung byte limit, Content-Length/checksum, deadline, atomic move và cleanup trong finally. Với error body không tin cậy, chỉ đọc một lượng nhỏ để chẩn đoán hoặc đóng/release response theo contract.

exchange cho phép caller chịu trách nhiệm status handling. Đừng vừa đọc body trong callback vừa cố đọc lại qua một extractor khác. Với retrieve, status handlers có thể tiêu thụ error body; cần xác định rõ component nào sở hữu stream.

## 6. WebClient: DataBuffer là tài nguyên có vòng đời

WebClient trả body dưới dạng Flux<DataBuffer> khi cần streaming. Trong Reactor Netty, DataBuffer có thể bọc pooled/direct memory. Nếu buffer được giữ lại mà không release, ứng dụng có thể bị memory leak ngoài heap; nếu release hai lần hoặc dùng buffer sau release, có thể gặp lỗi truy cập bộ nhớ.

Các nguyên tắc:

- Khi chuyển buffer cho DataBufferUtils.write, chờ write hoàn tất trước khi giải phóng buffer.
- Nếu API write trả lại các buffer đã ghi, release chúng đúng một lần sau write.
- Buffer bị discard do cancel/filter/error cần được release qua doOnDiscard phù hợp.
- Không giữ DataBuffer trong collection/cache sau khi pipeline kết thúc.
- Không dùng DataBufferUtils.join cho file lớn nếu không có giới hạn kích thước; join có thể gom nhiều buffer thành một buffer lớn.
- Khi ghi bằng channel do ứng dụng mở, ứng dụng sở hữu và phải đóng channel ở success/error/cancel.

Ví dụ khung WebClient ghi file theo streaming. Path overload của DataBufferUtils.write và cách quản lý buffer cần đối chiếu Spring version; đoạn này minh họa ownership: ghi từng buffer, release sau write, cleanup temp trong mọi terminal signal.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.PooledDataBuffer;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class ReactiveFileDownloader {
    private final WebClient webClient;

    public ReactiveFileDownloader(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<Path> download(String fileId, Path target, long maxBytes) {
        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();

        return Mono.fromCallable(() -> {
                    Files.createDirectories(parent);
                    return Files.createTempFile(parent, ".download-", ".part");
                })
                .subscribeOn(Schedulers.boundedElastic())
                .flatMap(temp ->
                        webClient.get()
                                .uri("/files/{id}", fileId)
                                .exchangeToMono(response -> {
                                    if (!response.statusCode()
                                            .is2xxSuccessful()) {
                                        return response.releaseBody()
                                                .then(Mono.error(
                                                        new IllegalStateException(
                                                                "Download failed: "
                                                                + response.statusCode())));
                                    }

                                    AtomicLong received = new AtomicLong();

                                    Flux<DataBuffer> boundedBody =
                                            response.bodyToFlux(DataBuffer.class)
                                                    .doOnNext(buffer -> {
                                                        long total = received
                                                                .addAndGet(buffer
                                                                        .readableByteCount());
                                                        if (total > maxBytes) {
                                                            throw new IllegalStateException(
                                                                    "File exceeds size limit");
                                                        }
                                                    })
                                                    .doOnDiscard(
                                                            PooledDataBuffer.class,
                                                            DataBufferUtils::release);

                                    return DataBufferUtils.write(
                                                    boundedBody,
                                                    temp,
                                                    StandardOpenOption.WRITE,
                                                    StandardOpenOption.TRUNCATE_EXISTING)
                                            .doOnNext(DataBufferUtils::release)
                                            .then(Mono.fromCallable(() -> {
                                                if (received.get() == 0) {
                                                    throw new IllegalStateException(
                                                            "Unexpected empty file");
                                                }
                                                return Files.move(
                                                        temp, absoluteTarget,
                                                        StandardCopyOption.ATOMIC_MOVE);
                                            }).subscribeOn(Schedulers.boundedElastic()));
                                })
                                .doFinally(signal -> {
                                    if (signal != reactor.core.publisher.SignalType.ON_COMPLETE) {
                                        Schedulers.boundedElastic().schedule(() -> {
                                            try {
                                                Files.deleteIfExists(temp);
                                            } catch (IOException ignored) {
                                                // Ghi metric/log đã redacted.
                                            }
                                        });
                                    }
                                })
                );
    }
}
```

**Đây là skeleton minh họa, cần hoàn thiện trước khi dùng production:**

- Cần cleanup temp cả khi write lỗi, lỗi HTTP, lỗi move và cancellation. doFinally ở ví dụ lên lịch xóa best-effort; implementation nghiêm ngặt nên dùng Mono.usingWhen với async cleanup cho complete/error/cancel và chỉ trả kết quả sau khi cleanup/close resource cần thiết.
- Cần kiểm tra Content-Length trước khi stream nếu có, đếm bytes thực tế như ví dụ, kiểm tra checksum/type sau khi ghi và áp deadline tổng.
- Nếu dùng overload ghi ra Path, xác minh hành vi mở/đóng channel và buffer ownership trong Spring version đang dùng. Với overload nhận channel do ứng dụng mở, phải đóng channel trong cleanup callback.
- doOnDiscard là cơ chế cho buffer bị loại khỏi pipeline; không thay thế release các buffer đã được ghi và phát ra.
- Chỉ release một lần. Nếu phiên bản/overload cụ thể tự release buffer, không thêm release thủ công; kiểm tra contract API và test leak.
- Files.move và tạo/xóa file là I/O filesystem; đưa các thao tác blocking ra scheduler phù hợp, không chạy trên Netty event loop.
- Nếu move không atomic, không âm thầm công bố file dở. Quy định fallback theo filesystem hoặc báo lỗi.
- Response status được kiểm tra trước khi đọc body như file. Với error response, release/consume body có giới hạn.

### 6.1. Cleanup bất đồng bộ bằng usingWhen

Với reactive pipeline, cleanup cần được thực thi và chờ hoàn tất cả khi complete, error hoặc cancel. Có thể quản lý temp path như một resource bằng Mono.usingWhen:

```java
private Mono<Void> deleteTemp(Path temp) {
    return Mono.fromRunnable(() -> {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }).subscribeOn(Schedulers.boundedElastic()).then();
}

Mono<Path> downloadAndPublish(Path target) {
    Path parent = target.toAbsolutePath().normalize().getParent();

    return Mono.usingWhen(
            Mono.fromCallable(() -> {
                Files.createDirectories(parent);
                return Files.createTempFile(parent, ".download-", ".part");
            }).subscribeOn(Schedulers.boundedElastic()),
            temp -> downloadBodyToTemp(temp)
                    .then(Mono.fromCallable(() -> Files.move(
                            temp, target, StandardCopyOption.ATOMIC_MOVE))
                            .subscribeOn(Schedulers.boundedElastic())),
            this::deleteTemp,
            (temp, error) -> deleteTemp(temp),
            this::deleteTemp
    );
}
```

downloadBodyToTemp phải hoàn tất việc kiểm tra status, giới hạn bytes, ghi buffer và đóng channel trước khi Mono hoàn tất. Khi publish thành công, temp path đã được move nên cleanup complete chỉ là deleteIfExists no-op. Khi error/cancel, cleanup callback được chạy và Mono đợi cleanup kết thúc. Nếu cleanup cũng lỗi, ghi metric/audit đã redacted và giữ lại thông tin lỗi gốc theo chính sách ứng dụng. Ví dụ vẫn cần bổ sung checksum, deadline và xử lý AtomicMoveNotSupportedException.

### 6.2. Vì sao không gọi block trong WebFlux?

Gọi block trong pipeline WebClient có thể chặn event loop. Nếu cần ghi file, dùng các operator reactive và scheduler phù hợp cho filesystem I/O; không biến reactive stream thành một chuỗi blocking read/write trên Netty thread.

boundedElastic là scheduler dành cho tác vụ blocking có giới hạn theo cấu hình/version, không phải giấy phép tạo queue vô hạn. Cần giới hạn concurrency download và tổng disk/buffer usage.

## 7. File tạm và atomic publication

Một file download nên đi qua các trạng thái:

```text
NEW
  -> DOWNLOADING (.part)
  -> DOWNLOADED (body complete)
  -> VALIDATED (size/hash/type pass)
  -> PUBLISHED (atomic move to final name)

Lỗi/hủy:
  DOWNLOADING -> ABORTED -> DELETE
hoặc
  DOWNLOADING -> PAUSED -> RESUMABLE (nếu có metadata hợp lệ)
```

### 7.1. Vì sao temp phải ở cùng filesystem?

Atomic rename/move thường chỉ được đảm bảo trong cùng filesystem. Nếu temp nằm ở thư mục hệ thống tạm trên ổ khác còn target nằm ở volume khác, ATOMIC_MOVE có thể thất bại. Tạo temp trong **thư mục đích hoặc staging directory cùng volume**, giới hạn quyền đọc và tránh để người dùng truy cập file .part.

### 7.2. Tên file và path traversal

Không dùng nguyên filename từ Content-Disposition làm đường dẫn. Server có thể gửi:

```http
Content-Disposition: attachment; filename="../../../../sensitive.txt"
```

Thay vào đó:

- Tạo tên nội bộ từ resource ID/UUID đã xác thực hoặc tên do ứng dụng quyết định.
- Nếu cần hiển thị filename gốc, parse theo chuẩn, loại separator / và \, control characters, dot segments và ký tự không hợp lệ.
- Normalize path và xác minh path cuối vẫn nằm dưới thư mục được phép.
- Chống symlink/path race trong thư mục mà attacker có thể ghi; dùng directory permission chặt và API filesystem phù hợp.
- Không cho tenant A chỉ định path ghi vào thư mục của tenant B.

### 7.3. Quyền và cleanup

- Thư mục staging chỉ service account cần thiết mới đọc/ghi.
- File tạm có quyền tối thiểu, không public qua static file server.
- Đặt quota theo tenant/user và toàn instance; giới hạn số download đồng thời.
- Xóa temp khi lỗi/cancel và có janitor dọn file mồ côi sau process crash.
- Janitor chỉ xóa file thuộc prefix/ownership đã quy định và cũ hơn TTL; không xóa mọi file .tmp trong thư mục dùng chung.
- Nếu file chứa dữ liệu nhạy cảm, áp dụng encryption at rest và retention/deletion policy.
- deleteOnExit không đủ cho server chạy lâu dài: file chỉ được xóa khi JVM thoát bình thường và danh sách hook cũng có giới hạn.

## 8. Xử lý tải dở: xóa hay giữ để resume?

Không phải download nào lỗi cũng nên resume. Có hai chính sách:

| Chính sách | Khi nào phù hợp? | Xử lý |
|---|---|---|
| **Restart from zero** | File nhỏ, server không hỗ trợ Range/validator, dữ liệu thay đổi thường xuyên | Xóa .part, retry download mới với deadline/backoff |
| **Resume** | File lớn, server hỗ trợ byte ranges và có validator ổn định | Giữ .part cùng metadata; tiếp tục đúng offset và xác minh cùng resource version |

Nếu file tạm chỉ tồn tại trong request scope và không có metadata resume bền vững, hãy xóa khi lỗi/hủy. **Không giữ partial file rồi lần sau nối bytes vào mà không xác minh tài nguyên có còn giống trước hay không.**

### 8.1. Range và If-Range

HTTP range request có thể yêu cầu phần còn lại:

```http
GET /exports/report.bin HTTP/1.1
Host: partner.example.com
Range: bytes=1048576-
If-Range: "strong-etag-v42"
```

Nếu server hỗ trợ và validator khớp, response thường là:

```http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 1048576-4194303/4194304
ETag: "strong-etag-v42"
Content-Length: 3145728
```

Client phải xác minh:

- Status là 206 cho partial response được chấp nhận.
- Content-Range bắt đầu đúng offset đang có trong .part.
- Validator (ưu tiên strong ETag) khớp phiên bản đã lưu.
- Tổng kích thước nhất quán.
- Số bytes mới thực nhận khớp độ dài range khi contract yêu cầu.
- Checksum toàn file hoặc checksum từng phần được xác minh nếu server cung cấp.

**Nếu server trả 200 cho request Range**, server có thể đã bỏ qua range hoặc validator không còn khớp. Không append body 200 vào cuối partial file; phải truncate/restart hoặc xử lý theo contract. Nếu server trả 416, kiểm tra Content-Range: bytes */total; có thể offset đã vượt total hoặc partial metadata sai. Không tự kết luận file đã hoàn chỉnh chỉ từ 416.

### 8.2. Metadata cần lưu cho resume

Ví dụ sidecar:

```json
{
  "resourceId": "export-42",
  "strongEtag": "\"strong-etag-v42\"",
  "lastModified": "Wed, 10 Dec 2026 10:00:00 GMT",
  "totalLength": 4194304,
  "bytesPresent": 1048576,
  "partialFile": "report-42.part",
  "createdAt": "2026-12-10T10:00:00Z"
}
```

Metadata phải được lưu an toàn và liên kết với đúng tenant/operation. Không cho caller tự chọn path sidecar. Sau restart, kiểm tra file thực tế có kích thước khớp bytesPresent, metadata còn hạn và target resource vẫn thuộc operation. Nếu không, xóa và bắt đầu lại.

Strong ETag phù hợp hơn Last-Modified để kiểm tra phiên bản. If-Range với weak ETag không phải cơ chế xác nhận byte identity mạnh; nếu không có validator đáng tin, restart từ đầu an toàn hơn.

### 8.3. Khi nào xóa partial file?

- Người dùng hủy download và không chọn resume.
- URL/resource/tenant/authorization thay đổi.
- ETag hoặc Last-Modified không khớp.
- Content-Range sai hoặc server trả representation mới.
- Checksum sai.
- File vượt quota hoặc metadata hỏng.
- Partial file quá TTL.
- User/session không còn quyền tiếp tục operation theo policy.

Nếu giữ partial file, nó vẫn là dữ liệu nhạy cảm. Phải áp quyền, encryption, retention, quota và audit như file hoàn chỉnh.

## 9. Upload streaming và đóng nguồn dữ liệu

Upload lớn cũng phải tránh Files.readAllBytes. Với JDK HttpClient, BodyPublishers.ofFile(path) cho phép tạo publisher từ file:

```java
HttpRequest request = HttpRequest.newBuilder(uploadUri)
        .header("Content-Type", "application/octet-stream")
        .PUT(HttpRequest.BodyPublishers.ofFile(sourceFile))
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Không sửa nội dung file nguồn đồng thời khi publisher đang đọc. Caller phải quản lý để file nguồn còn tồn tại trong toàn bộ thời gian upload.

Với BodyPublishers.ofInputStream(Supplier<InputStream>), supplier phải tạo **stream mới** cho mỗi lần subscribe/gửi nếu muốn request body có thể phát lại. Không tái sử dụng một InputStream đã đọc hết. Với retry upload, xác định file nguồn bất biến, kích thước/checksum ổn định và idempotency contract của endpoint.

### 9.1. Multipart upload

Spring WebClient có thể stream file từ FileSystemResource/resource phù hợp thay vì nạp toàn bộ file vào byte array. Đặt giới hạn tổng request size, từng part, số part và timeout. Tên file, Content-Type và metadata multipart đều là input không đáng tin; server nhận upload phải validate độc lập.

Sau upload:

- Đóng stream nguồn và giải phóng resource theo owner.
- Nếu upload fail, quyết định giữ nguồn để retry hay xóa bản staging theo contract.
- Nếu upload được chia chunk, lưu upload session ID và offset/part checksum; không đoán server đã nhận bao nhiêu bytes khi response bị mất.
- POST tạo upload session/resource cần idempotency key hoặc upload protocol có session ID để retry không tạo bản ghi trùng.

### 9.2. Retry upload không mặc định an toàn

Nếu client timeout sau khi gửi body, server có thể đã nhận và lưu toàn bộ file. Gửi lại có thể tạo duplicate object hoặc xử lý file hai lần. Dùng upload ID, idempotency key, checksum và API query status. Với resumable upload, chỉ gửi phần server xác nhận chưa nhận; không dựa vào số bytes client đã ghi vào socket.

## 10. Lỗi HTTP và body lỗi: đọc có giới hạn, rồi đóng

Khi server trả 4xx/5xx, body có thể chứa JSON lỗi hữu ích nhưng cũng có thể rất lớn hoặc chứa thông tin nhạy cảm. Chính sách:

- Đọc một lượng nhỏ có giới hạn nếu cần mã lỗi/correlation ID.
- Không lưu error body vào file download đích.
- Không log raw body/Authorization/cookie/PII.
- Đóng/release response body ngay sau khi xử lý.
- Với 3xx, xử lý redirect theo allowlist và không chuyển credential sang host khác.
- Với 401/403, phân loại authn/authz; không thử ghi response lỗi thành file hợp lệ.
- Với 429/503, retry chỉ khi method/idempotency/deadline cho phép; đóng body trước khi backoff.

Một error response bị bỏ qua mà không đóng có thể làm connection pool mất khả năng tái sử dụng. Với streaming client, không phải lúc nào cũng cần đọc hết body lỗi; có thể release/cancel body theo API, miễn transport được cleanup đúng.

## 11. Timeout, cancellation và cleanup có thứ tự

Một download operation có deadline tổng bao gồm:

```text
queue wait
+ connection acquire
+ DNS/connect/TLS
+ response headers
+ body transfer
+ file flush/close
+ validation/checksum
+ atomic move
```

Đặt connect/response/pool-acquire timeout riêng để chẩn đoán giai đoạn; deadline tổng kiểm soát toàn operation. Một body stream chậm từng byte có thể không vi phạm timeout giữa các lần đọc nhưng vẫn kéo dài quá deadline tổng.

Khi cancel hoặc timeout:

1. Dừng nhận chunk mới và hủy HTTP exchange/subscription.
2. Đóng response body/stream và file channel/output stream.
3. Đợi các thao tác ghi đang chạy kết thúc hoặc xử lý channel close theo transport.
4. Nếu policy restart-from-zero: xóa .part và metadata.
5. Nếu policy resume: flush/close file, ghi metadata nhất quán và giữ partial theo TTL.
6. Không atomic move hoặc đánh dấu complete.
7. Ghi metric outcome cancelled, deadline_exceeded, body_truncated hoặc disk_error riêng biệt.

**Không xóa file khi vẫn còn writer đang ghi.** Hãy phối hợp cancellation và close trước, rồi mới cleanup. Trên một số hệ điều hành, xóa file đang mở có thể thất bại hoặc có semantics khác.

### 11.1. Disk full và lỗi filesystem

Nếu OutputStream.write, FileChannel.write, flush hoặc move ném IOException, không coi response đã hoàn tất. Xóa temp khi có thể, giữ error cause đã redacted và phát cảnh báo disk capacity. Không retry ngay vào cùng volume đầy.

Cần giám sát:

- Free bytes và inode/quota.
- Tổng temp bytes và số file .part.
- File tuổi lớn nhất.
- Tốc độ ghi và lỗi permission.
- Số downloads đồng thời và bytes mỗi tenant.
- Thời gian cleanup và số file cleanup thất bại.

### 11.2. Process crash và janitor

finally không chạy khi JVM bị kill -9, host reboot hoặc power loss. Một janitor có thể quét thư mục staging riêng:

- Chỉ xử lý prefix/metadata do ứng dụng tạo.
- Chỉ xóa file quá TTL và không có active lease.
- Không theo symlink ra ngoài staging directory.
- Không xóa file thuộc operation đang resume.
- Ghi audit/metric số file và bytes được dọn.
- Có giới hạn mỗi vòng quét để tránh janitor tự gây I/O spike.

Không dùng một cron xóa tất cả file có đuôi .part trong thư mục dùng chung; có thể xóa nhầm file đang hoạt động hoặc thuộc service khác.

## 12. Quan sát và bảo mật file streaming

Metric nên tách giai đoạn transfer và cleanup:

| Metric | Mục đích |
|---|---|
| http_download_active | Số download đang chạy |
| http_download_bytes_total | Bytes nhận được |
| http_download_duration | Thời gian từ request tới body complete |
| http_download_body_truncated_total | Response kết thúc sớm |
| http_download_validation_failed_total | Length/hash/type không khớp |
| http_download_cancelled_total | Caller hủy |
| http_temp_file_bytes | Tổng dung lượng staging |
| http_temp_file_cleanup_failed_total | Temp file không xóa được |
| http_upload_bytes_total | Bytes upload |
| http_pool_pending | Số request đang chờ connection |

Không dùng tên file, user ID, URL đầy đủ, tenant ID có cardinality cao hoặc checksum làm metric label. Trace/log dùng resource reference đã pseudonymize, operation ID và outcome; không ghi payload file, signed URL, token hoặc cookie.

File download/upload cần thêm kiểm soát:

- **Authorization:** user/tenant được phép tải đúng resource.
- **Path safety:** tên file và destination không thể thoát staging directory.
- **Size/quota:** giới hạn bytes, concurrent transfers và disk usage.
- **Content validation:** MIME sniffing, magic bytes, checksum, malware scanning khi phù hợp.
- **Retention:** temp và completed file có thời hạn rõ.
- **Encryption:** at rest và in transit theo mức nhạy cảm.
- **No public temp access:** file chưa xác minh không được phục vụ qua static route.

## 13. Kiểm thử tải dở và resource leak

### 13.1. Server gửi body rồi đóng kết nối

Dùng local test server:

1. Trả status 200 và Content-Length lớn hơn số bytes thực gửi.
2. Gửi một phần body rồi đóng socket.
3. Client phải nhận lỗi/truncated body.
4. File đích không xuất hiện hoặc vẫn giữ nguyên phiên bản cũ.
5. Temp file bị xóa (hoặc được đánh dấu resumable theo policy).
6. Connection/stream được giải phóng; request tiếp theo vẫn chạy được.

Không chỉ assert exception. Hãy assert filesystem state, số file temp, response body close và connection pool health.

### 13.2. Kiểm thử cancellation

- Bắt đầu download stream chậm.
- Đợi server gửi vài chunk.
- Cancel caller/Subscription.
- Xác nhận server nhận disconnect/cancel nếu transport hỗ trợ.
- Xác nhận file writer/channel đóng và temp được xóa hoặc giữ có metadata theo policy.
- Xác nhận không có atomic move sang target.
- Gửi request mới qua cùng HTTP client và kiểm tra pool không bị cạn.

### 13.3. Kiểm thử giới hạn và validation

| Tình huống | Kết quả mong đợi |
|---|---|
| Content-Length lớn hơn maxBytes | Từ chối trước khi ghi body lớn |
| Content-Length vắng mặt nhưng actual bytes vượt limit | Dừng stream, cleanup temp |
| Body ngắn hơn Content-Length | Xem là incomplete, không publish |
| Checksum không khớp | Xóa/đánh dấu invalid, không publish |
| Disk full khi đang ghi | Đóng resource, cleanup best-effort, metric disk error |
| Move atomic không hỗ trợ | Không âm thầm publish file dở |
| HTTP 404/500 | Không tạo file download thành công; release error body |
| Server trả 200 cho Range request | Restart/truncate; không append vào partial |
| 206 Content-Range sai offset | Reject, không ghép dữ liệu |
| ETag thay đổi giữa các lần tải | Hủy resume và tải lại từ đầu |
| Caller cancel giữa write | Channel đóng, buffer release, cleanup |
| Process crash để lại temp | Janitor dọn file quá TTL, không xóa file đang active |
| Content-Disposition có ../ | Filename được chuẩn hóa; không ghi ra ngoài thư mục |
| Nhiều download đồng thời | Memory/disk/concurrency nằm trong quota |
| Upload timeout sau khi server nhận body | Query upload status hoặc retry bằng upload ID/idempotency contract |

### 13.4. Kiểm thử DataBuffer leak

Với WebClient/Reactor Netty, bật leak detection trong test/debug phù hợp, chạy nhiều vòng download cancel/error, kiểm tra pooled buffer được release. Đặc biệt test:

- Body stream bị cancel khi buffer đang pending write.
- Writer ném IOException.
- Status lỗi trước khi body được tiêu thụ.
- Downstream operator filter/drop buffer.
- Không release cùng buffer hai lần.
- Không giữ buffer sau terminal signal.

Test một request thành công chưa đủ để phát hiện leak chỉ tích lũy sau hàng trăm lần tải.

## 14. Bài thực hành: tải báo cáo lớn có resume và cleanup

**Bối cảnh:** Order Service tải file báo cáo từ Partner API. File có thể lên tới 2 GB; client dùng WebClient hoặc JDK HttpClient. Người dùng có thể hủy download; pod có thể restart; Partner hỗ trợ Range và strong ETag. Thư mục staging có quota và file cuối chỉ được công bố khi checksum đúng.

Hãy triển khai:

1. Dùng unique .part trong staging cùng filesystem với target; không ghi trực tiếp file cuối.
2. Streaming body theo chunk, không readAllBytes/bodyToMono(byte[]).
3. Kiểm tra status, Content-Length, max bytes và đếm bytes thực tế.
4. Đóng response body, input/output stream, channel và release DataBuffer đúng lifecycle.
5. Tính SHA-256 hoặc xác minh checksum được Partner cung cấp.
6. Chỉ atomic move sau khi body complete, size/hash/type pass.
7. Khi caller cancel hoặc lỗi mạng, xóa partial theo policy hoặc lưu sidecar có resource ID, strong ETag, total length và offset.
8. Resume bằng Range + If-Range; chỉ append khi 206, offset, ETag và Content-Range khớp.
9. Nếu server trả 200, ETag đổi hoặc Content-Range sai, restart an toàn; không ghép bytes khác version.
10. Dùng janitor dọn temp quá TTL nhưng bỏ qua file đang có lease.
11. Giới hạn concurrency, disk quota theo tenant, transfer deadline và tốc độ retry.
12. Test response drop giữa body, cancellation, disk full, pod restart, checksum mismatch, Range 200/206/416 và upload timeout.

**Tiêu chí đạt:** Không file dở nào được publish; response/stream/channel/buffer được giải phóng; temp file được xóa hoặc giữ có metadata resume rõ; resume không trộn hai phiên bản tài nguyên; memory, disk và concurrency có giới hạn.

## 15. Những sai lầm thường gặp

- **Dùng bodyToMono(byte[]) cho file lớn.** Gom toàn bộ file vào heap, dễ gây OOM.
- **Ghi thẳng vào tên file cuối.** Người đọc có thể thấy file dở.
- **Chỉ kiểm tra Content-Length.** Header có thể thiếu/sai; cần đếm actual bytes.
- **Đóng output nhưng quên response InputStream.** Connection có thể không được trả về pool.
- **Đọc status lỗi rồi bỏ body mà không release.** Có thể làm pool cạn.
- **Dùng DataBuffer mà không release.** Pooled memory bị leak.
- **Release DataBuffer hai lần.** Có thể gây lỗi truy cập pooled buffer đã giải phóng.
- **Dùng DataBufferUtils.join cho file rất lớn.** Gom body vào memory.
- **Cho rằng request timeout tự giới hạn toàn bộ thời gian đọc stream.** Cần deadline và cancellation cho body consumption.
- **Dùng finally để cleanup nhưng bỏ qua cancellation/crash.** Cần reactive cleanup và janitor.
- **Xóa temp trong khi writer vẫn đang hoạt động.** Race giữa file I/O và cleanup.
- **Append Range response mà không kiểm tra ETag/Content-Range.** Có thể ghép bytes của hai phiên bản khác nhau.
- **Server trả 200 nhưng vẫn append vào partial.** Tạo file hỏng; phải restart/truncate.
- **Dùng filename từ Content-Disposition làm path.** Có nguy cơ path traversal.
- **Dùng deleteOnExit làm chiến lược cleanup server.** Không phù hợp process dài hạn và crash.
- **Retry upload sau timeout mà không upload ID/idempotency.** Có thể tạo object hoặc side effect trùng.
- **Dùng một queue/download pool không giới hạn.** Có thể cạn disk, buffer và connection khi nhiều file đồng thời.

## 16. Ghi nhớ và câu hỏi tự kiểm tra

**Ghi nhớ:** Một file chỉ được coi là hoàn chỉnh khi response body đã kết thúc, số bytes/checksum/type đã được xác minh và file được publish. Mọi stream, response, channel và pooled buffer phải có owner đóng/release trong cả success, error và cancellation. File tạm là ranh giới an toàn giữa **dữ liệu đang tải** và **dữ liệu đã sẵn sàng cho người dùng**. Resume chỉ an toàn khi server hỗ trợ range và client xác minh validator/offset của cùng một resource version.

**Tự kiểm tra:**

1. Vì sao HTTP 200 chưa chứng minh file đã tải xong?
2. Vì sao phải đếm bytes thực tế ngay cả khi Content-Length có mặt?
3. Nếu BodyHandlers.ofInputStream trả headers rồi body bị ngắt, ai đóng stream và xử lý temp?
4. Vì sao atomic move nên diễn ra sau checksum validation?
5. Khi WebClient dùng pooled DataBuffer, lúc nào release và lúc nào cần doOnDiscard?
6. Server trả 200 cho request Range thì client nên append hay restart?
7. Nếu ETag thay đổi giữa hai lần tải, điều gì có thể xảy ra nếu vẫn nối bytes?
8. Vì sao finally không đủ để dọn file sau process crash?
9. Khi upload timeout, tại sao cần upload ID/idempotency thay vì gửi lại POST mù quáng?
10. Làm sao chứng minh cancellation không để connection, channel hoặc temp file tồn đọng?
