# Tải file bằng stream thay vì giữ toàn bộ nội dung trong bộ nhớ

## 1. Vì sao HTTP client nên tải file theo stream?

Trong chương **File và streaming** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chúng ta thiết kế HTTP client tin cậy: URI, headers, phương thức, phản hồi, xác thực, timeout, retry và quản lý kết nối. Một nguy cơ vận hành thường thấy là **đọc toàn bộ HTTP response vào `byte[]` hoặc `String` rồi mới lưu xuống đĩa**.

Cách viết ngắn gọn nhưng có thể gây lỗi:

~~~java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

Files.write(finalFile, response.body());
~~~

Nếu file lớn 300 MiB, chỉ một response đã có thể cần một mảng byte 300 MiB trong heap. Khi có nhiều request đồng thời, tổng memory, GC overhead và nguy cơ `OutOfMemoryError` tăng nhanh. Dù response được ghi xuống đĩa sau đó, body vẫn đã được giữ trọn trong RAM.

**Streaming download** là xử lý các byte khi chúng tới, lần lượt chuyển từ network stream qua một buffer giới hạn sang file output stream. Ví dụ:

~~~text
Remote file (2 GiB)
       |
       v
HTTP response / InputStream
       |
       v
byte[64 KiB]  --> SHA-256 / byte counter
       |
       v
File OutputStream (temporary file)
       |
       v
Integrity checks --> Atomic publish
~~~

Không cần chờ toàn bộ 2 GiB đi vào memory. Vấn đề quan trọng không phải chỉ gọi API có chữ “stream”, mà là **không tích lũy tất cả chunks, giới hạn byte/time budget, sở hữu tài nguyên và chỉ công bố file sau khi thành công**.

### 1.1. Kết quả học tập

Sau bài học, bạn có thể:

1. So sánh `ofByteArray`, `ofString`, `ofInputStream`, `ofFile` và reactive `Flux<DataBuffer>`.
2. Copy dữ liệu bằng buffer cố định, byte cap và SHA-256 tính trong một lượt.
3. Tải file bằng JDK HttpClient, Spring RestClient và WebClient.
4. Quản lý kết quả HTTP, Content-Length/Encoding, timeouts, redirects và failures.
5. Ghi file tạm và commit an toàn; dọn file khi lỗi hoặc hủy.
6. Áp dụng streaming backpressure, release pooled buffers và resource ownership.
7. Kiểm tra checksum, metadata, file paths và tránh xử lý file độc hại.
8. Xử lý retry/resume bằng Range/If-Range theo contract.
9. Viết unit/integration tests cho response dài, ngắt giữa chừng và cancellation.

Các ví dụ dùng Java 17+, Spring Framework 6.1+ và Spring Boot 3.x. Khi đề cập lifecycle API riêng của Java 21, bài sẽ chỉ rõ.

## 2. So sánh các chiến lược nhận response body

| Chiến lược | Application memory | Lợi ích | Điều phải chú ý |
| --- | --- | --- | --- |
| `BodyHandlers.ofByteArray()` | Theo toàn bộ body; có thể phát sinh copies | Tiện với dữ liệu nhỏ | Không dùng cho file lớn/tùy ý |
| `BodyHandlers.ofString()` | Bytes và text decode | Phù hợp text nhỏ | Không dùng cho binary download |
| `BodyHandlers.ofInputStream()` | Theo chunks và implementation buffers | Đọc headers trước, copy theo khối | Đóng stream; time/byte cap |
| `BodyHandlers.ofFile(path)` | Ghi trực tiếp ra path | Dễ tải file xuống đĩa | Có thể ghi body lỗi; commit/checksum riêng |
| Spring `RestClient.exchange()` | Theo buffer khi đọc InputStream | Điều khiển response status/body | Status handler mặc định không chạy |
| WebClient `bodyToFlux(DataBuffer.class)` | Theo demand, buffers và prefetch | Reactive streaming | Pooled buffers phải được release đúng |
| WebClient `bodyToMono(byte[].class)` | Theo toàn bộ body | Dữ liệu nhỏ, có cap | Không phù hợp download file lớn |

### 2.1. Phép tính dung lượng

Giả sử 25 người cùng tải file 240 MiB:

\[
25 \times 240\ \mathrm{MiB}=6000\ \mathrm{MiB}
\]

Đó mới là phần raw body nếu giữ toàn bộ trong memory, chưa tính HTTP buffers, DTO copies, JVM/GC và ứng dụng khác.

Nếu mỗi download copy bằng buffer 64 KiB:

\[
25 \times 64\ \mathrm{KiB}=1600\ \mathrm{KiB}\approx1.56\ \mathrm{MiB}
\]

Con số thứ hai chỉ tính **buffers trong code copy**, không phải resident memory toàn tiến trình. Transport, TLS, OS page cache, response buffers, queue và reactive prefetch vẫn tiêu thụ memory.

### 2.2. Streaming không tự động giải quyết mọi resource limit

- Một stream có thể chạy vô hạn nếu server liên tục gửi data.
- 10.000 stream cùng lúc vẫn tiêu thụ sockets, file descriptors và disk space.
- `collectList()` hoặc `join()` sau đó có thể gom tất cả chunks lại.
- Nếu consumer đọc chậm, transport phải có cơ chế flow control/backpressure hoặc bounded buffers.
- Nếu caller cancel mà code không cleanup, temp file và connection có thể bị giữ lại.

Hãy kết hợp stream với **byte cap, total deadline, concurrency quota và ownership rõ**.

## 3. Pipeline download và các điểm quyết định thành công

~~~mermaid
flowchart TD
    A["Caller yêu cầu tải file ID"] --> B["Build URI từ upstream được phép"]
    B --> C["HTTP headers received"]
    C --> D{"Status / Content metadata hợp lệ?"}
    D -- "Không" --> E["Reject, close response"]
    D -- "Có" --> F["Tạo file .part trong thư mục an toàn"]
    F --> G["Read chunk --> Check byte budget"]
    G --> H{"Quá giới hạn/lỗi/cancel?"}
    H -- "Có" --> I["Stop, close, xóa .part"]
    H -- "Không" --> J["Write chunk + update SHA-256 + count"]
    J --> K{"EOF?"}
    K -- "Chưa" --> G
    K -- "Có" --> L["Close streams + validate length/digest"]
    L --> M{"Hợp lệ?"}
    M -- "Không" --> I
    M -- "Có" --> N["Atomic move sang file chính thức"]
    N --> O["Trả metadata thành công"]
~~~

| Giai đoạn | Đã chắc chắn điều gì? |
| --- | --- |
| Nhận response headers | Có status/headers; body có thể chưa hoàn tất |
| Đọc EOF | Body kết thúc theo stream; chưa chứng minh đúng file |
| Check integrity | Bytes, hash, format đáp ứng hợp đồng |
| Publish thành công | File cuối sẵn sàng cho downstream |
| Durable storage | Nếu yêu cầu chống mất dữ liệu qua crash, còn cần fsync/storage guarantee |

Một lỗi thường gặp là ghi “download success” ngay khi HTTP 200 tới, rồi mất kết nối giữa chừng. Success chỉ được phát sau khi **body và file commit** đạt yêu cầu.

## 4. HTTP status và headers trước khi ghi file

### 4.1. Những status quan trọng

| Status | Ý nghĩa | Hành động |
| --- | --- | --- |
| 200 OK | Toàn bộ representation | Chấp nhận cho full download |
| 206 Partial Content | Range response | Chỉ dùng nếu có Range/Content-Range được kiểm |
| 301/302/307/308 | Redirect | Origin/hop policy, không gửi nhầm credentials |
| 304 Not Modified | Cache validator; không phải file body mới | Dùng cached file còn hợp lệ |
| 401/403 | Xác thực hoặc phân quyền lỗi | Không lưu error response thành file |
| 404/410 | File không tồn tại/đã xóa | Trả lỗi nghiệp vụ |
| 416 | Range không thỏa mãn | Đối chiếu partial length/ETag |
| 429 | Rate limit | Retry-After, deadline và quota |
| 500/502/503/504 | Lỗi upstream | Retry có giới hạn nếu phù hợp |

Ví dụ tải **file mới toàn bộ** sẽ chỉ chấp nhận đúng status `200`. Không coi mọi 2xx là thành công: 202 thường là accepted async task, 204 không có body, 206 là một phần file.

### 4.2. Content-Length chỉ là metadata

`Content-Length` có thể vắng mặt; proxy/HTTP version/Content-Encoding làm semantics trở nên khác nhau. Có những tình huống:

- Header không có vì response stream/chunked.
- Header quá lớn; reject ngay để tiết kiệm băng thông.
- Header nhỏ hơn thực tế; phải phát hiện bằng byte counter.
- Stream kết thúc sớm; phải kiểm actual count so với length khi có ý nghĩa.
- Bytes sau decompression có thể lớn hơn wire bytes.
- Header không đồng nghĩa checksum hoặc business file length.

**Luôn kiểm actual bytes trong copy loop**, kể cả khi Content-Length nhỏ hoặc không có.

### 4.3. Content-Type, Content-Encoding và Content-Disposition

- `Content-Type: application/pdf` chỉ là lời khai metadata; file thực có thể không phải PDF.
- `Content-Encoding: gzip` khiến encoded bytes khác decoded bytes. Hãy xác định bytes đang ghi/hash ở tầng nào.
- `Transfer-Encoding: chunked` là HTTP framing, không phải một phần file.
- `Content-Disposition: attachment; filename="..."` không được phép tự trở thành path output.
- `ETag` thường là validator/cache identity, **không mặc nhiên là cryptographic checksum**.

Nếu tải binary theo contract chỉ cho phép identity encoding, gửi `Accept-Encoding: identity` và từ chối content coding không hỗ trợ. Đó là demo đơn giản để tránh hash nhầm compressed/decoded bytes, không phải bảo đảm server luôn tuân thủ.

## 5. Những anti-pattern tưởng là streaming

### 5.1. JDK HttpClient nhận byte array

~~~java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
Files.write(target, response.body());
~~~

Code này đợi body và giữ toàn bộ bytes, không phải bounded-memory streaming.

### 5.2. Spring RestClient decode toàn bộ

~~~java
byte[] bytes = restClient.get()
        .uri("/files/{id}", fileId)
        .retrieve()
        .body(byte[].class);
Files.write(target, bytes);
~~~

Nếu file lớn, body decoder có thể gom toàn bộ dữ liệu vào memory.

### 5.3. WebClient bodyToMono / collectList

~~~java
byte[] bytes = webClient.get()
        .uri("/files/{id}", fileId)
        .retrieve()
        .bodyToMono(byte[].class)
        .block();
~~~

Tương tự, `bodyToFlux(DataBuffer.class).collectList()` hoặc `DataBufferUtils.join(...)` không có limit có thể gom toàn bộ response. Dùng tên API reactive không đồng nghĩa bộ nhớ được giới hạn.

### 5.4. Files.copy(InputStream, Path) không có byte cap

~~~java
try (InputStream in = response.body()) {
    Files.copy(in, target);
}
~~~

Cách này không giữ toàn bộ body trong heap, nhưng có thể ghi file lớn đến mức đầy ổ nếu source trả data vô hạn. Nếu upstream có thể không tin cậy, dùng loop với actual byte limit.

## 6. Java InputStream và OutputStream theo buffer cố định

~~~java
byte[] buffer = new byte[64 * 1024];

try (InputStream in = response.body();
     OutputStream out = Files.newOutputStream(tempFile)) {

    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n > 0) {
            out.write(buffer, 0, n);
        }
    }
}
~~~

Chỉ một buffer ứng dụng 64 KiB được dùng lại. Lời gọi `read(buffer)` **có thể trả ít bytes hơn buffer size**, ví dụ:

~~~text
read #1: 8192 bytes
read #2: 63 bytes
read #3: 20480 bytes
read #4: 1 byte
read #5: -1 (EOF)
~~~

Luôn `write(buffer, 0, n)`, không ghi cả mảng mỗi vòng; bytes còn lại có thể là dữ liệu cũ. Không coi boundaries của mỗi lần read là một HTTP chunk, file block hay message nghiệp vụ.

### 6.1. Kích thước buffer

16 KiB–128 KiB là khoảng ban đầu hợp lý để benchmark; 64 KiB dễ hiểu. Buffer quá nhỏ làm nhiều lượt đọc/ghi; quá lớn nhân memory với số downloads đồng thời. Không có một giá trị tối ưu chung cho mọi connector/filesystem.

## 7. Copier có byte cap và SHA-256 incremental

Ta xây utility copy bytes từ InputStream sang OutputStream, đồng thời tính dung lượng và SHA-256 trong **một lượt duy nhất**. Caller sở hữu và đóng các stream.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class BoundedCopier {
    public record Result(long bytes, String sha256Hex) {}

    private BoundedCopier() {}

    public static Result copy(
            InputStream in,
            OutputStream out,
            long maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("Negative maxBytes");
        }

        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                    "SHA-256 is required", ex);
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        int n;

        while ((n = in.read(buffer)) != -1) {
            if (n == 0) {
                continue;
            }

            // Kiểm trước khi ghi, tránh overflow của total + n.
            if (n > maxBytes - total) {
                throw new IOException(
                        "Downloaded body exceeds size limit");
            }

            out.write(buffer, 0, n);
            digest.update(buffer, 0, n);
            total += n;
        }

        return new Result(
                total,
                HexFormat.of().formatHex(digest.digest()));
    }
}
~~~

### 7.1. Các thuộc tính quan trọng

- Bộ nhớ copy ở tầng ứng dụng độc lập với file size.
- Không ghi chunk vượt `maxBytes`.
- Dùng `maxBytes - total` để tránh overflow khi đếm.
- Hash chính xác bytes được gửi tới output, không cần đọc lại file.
- Nếu `InputStream.read` hoặc `OutputStream.write` ném IOException, không trả Result thành công.
- Không tự close streams: contract yêu cầu caller dùng try-with-resources.
- Nếu InputStream tùy biến liên tục trả 0 mà không block, vòng lặp có thể quay mãi; cần deadline và guard nếu cho phép implementation không đáng tin.

SHA-256 ở đây kiểm tra integrity khi so với digest **đến từ nguồn tin cậy**. Chỉ tính hash rồi ghi log không tự chứng minh file đúng hoặc chống tampering.

### 7.2. Unit test utility

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

@Test
void copySmallBodyWithBoundedMemory() throws Exception {
    byte[] input = "file-stream-demo".getBytes(
            StandardCharsets.UTF_8);
    ByteArrayOutputStream out = new ByteArrayOutputStream();

    var result = BoundedCopier.copy(
            new ByteArrayInputStream(input), out, 1024);

    assertArrayEquals(input, out.toByteArray());
    assertEquals(input.length, result.bytes());
    assertEquals(64, result.sha256Hex().length());
}

@Test
void rejectAboveActualByteLimit() {
    assertThrows(IOException.class, () ->
            BoundedCopier.copy(
                    new ByteArrayInputStream(new byte[1025]),
                    new ByteArrayOutputStream(),
                    1024));
}
~~~

`ByteArrayOutputStream` trong test chỉ chứa vài byte test data; không dùng nó để nhận file thật hàng trăm MiB.

## 8. Ghi file tạm trước, commit sau: tránh file hỏng dưới tên chính thức

Không ghi trực tiếp vào file đích trong lúc đang tải, vì một request có thể ngắt sau 20%. Người đọc nhìn thấy file tồn tại nhưng nội dung thiếu.

Quy trình an toàn:

1. Validate file ID và xác định directory do service sở hữu.
2. Tạo tên temp ngẫu nhiên bằng `Files.createTempFile(parent, "dl-", ".part")`.
3. Copy theo chunks, check bytes, tính digest.
4. Đóng response stream và output stream.
5. So actual length, expected digest và nội dung theo file contract.
6. `Files.move(temp, target, ATOMIC_MOVE)` khi filesystem hỗ trợ.
7. Nếu lỗi bất kỳ bước nào, xóa temp ở `finally`.
8. Chỉ trả thành công sau khi target được publish.

~~~mermaid
stateDiagram-v2
    [*] --> TEMP_CREATED
    TEMP_CREATED --> WRITING
    WRITING --> VALIDATING: EOF
    WRITING --> REMOVED: Error / cancel
    VALIDATING --> READY: Size and digest pass
    VALIDATING --> REMOVED: Integrity fail
    READY --> PUBLISHED: Atomic move
    READY --> REMOVED: Commit fails
    PUBLISHED --> [*]
    REMOVED --> [*]
~~~

### 8.1. Những góc cạnh của filesystem

- Temp và target phải trên cùng filesystem để atomic rename có thể hoạt động.
- Nếu `AtomicMoveNotSupportedException`, fail closed hoặc fallback chỉ khi policy cho phép; không tự hạ chuẩn âm thầm.
- Với `ATOMIC_MOVE`, cách xử lý khi target đã tồn tại có thể khác theo filesystem provider. Dùng tên file duy nhất, reservation/locking hoặc transactional storage nếu cần bảo đảm không overwrite.
- Atomic rename giúp reader thấy một tên file đầy đủ hoặc không thấy; **không đồng nghĩa dữ liệu đã được fsync bền vững sau power loss**.
- Nếu yêu cầu durability, xem `FileChannel.force(true)`, fsync directory hoặc storage transactional theo hệ điều hành.
- Process crash có thể để lại `.part`; thiết kế garbage collection/TTL và quota.
- Không nhận output filename/path từ `Content-Disposition` hoặc raw URL; dùng ID nội bộ và directory đã bảo vệ khỏi symlink manipulation.

### 8.2. Ai được phép đọc file đang tải?

Temporary files nên nằm ở private storage, không được web server/public static file handler phục vụ trực tiếp. Chỉ sau integrity checks và publish mới cấp quyền đọc. Nếu sử dụng object storage, logic tương tự là upload vào staging key, xác minh rồi commit/copy/publish theo semantics của storage đó.

## 9. JDK HttpClient: tải file vào temp với InputStream

Ví dụ dưới đây tải **full file** từ một origin cố định. Chỉ chấp nhận HTTP 200 và content coding identity; thực thi bounded copy và commit bằng atomic rename. Nó không tự follow redirect hoặc retry.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Duration;

public final class CatalogDownloadGateway {
    private static final long MAX_BYTES =
            128L * 1024 * 1024;

    private final HttpClient httpClient;
    private final Path storageDir;

    public CatalogDownloadGateway(
            HttpClient httpClient, Path storageDir) {
        this.httpClient = httpClient;
        this.storageDir = storageDir;
    }

    public Path download(String fileId)
            throws IOException, InterruptedException {

        if (fileId == null ||
                !fileId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid file ID");
        }

        URI uri = URI.create(
                "https://files.partner.example/v1/files/"
                        + fileId);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(30))
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = httpClient.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Body stream phải đóng ngay cả khi status là lỗi.
        try (InputStream in = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected download HTTP status: "
                                + response.statusCode());
            }

            String coding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(coding)) {
                throw new IOException(
                        "Unsupported content coding");
            }

            long advertised = response.headers()
                    .firstValueAsLong("Content-Length")
                    .orElse(-1L);

            if (advertised > MAX_BYTES) {
                throw new IOException(
                        "Download too large");
            }

            Path part = Files.createTempFile(
                    storageDir, "dl-", ".part");

            try {
                BoundedCopier.Result copy;

                try (OutputStream out = Files.newOutputStream(
                        part,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {
                    copy = BoundedCopier.copy(
                            in, out, MAX_BYTES);
                }

                if (advertised >= 0 &&
                        copy.bytes() != advertised) {
                    throw new IOException(
                            "Content-Length mismatch");
                }

                // Ở production kiểm tra expected checksum,
                // file format và business identity tại đây.
                Path destination = storageDir.resolve(
                        fileId + ".bin");

                Files.move(
                        part, destination,
                        StandardCopyOption.ATOMIC_MOVE);
                return destination;
            } finally {
                // Thành công: part đã được move và không tồn tại.
                // Thất bại: xóa bản chưa hoàn tất.
                Files.deleteIfExists(part);
            }
        }
    }
}
~~~

### 9.1. Vì sao `BodyHandlers.ofInputStream()` phù hợp?

Đối với JDK HttpClient, response sử dụng `ofInputStream()` được trả sau khi nhận response headers, **trước khi toàn bộ body nhất thiết đã đến**. Caller đọc các bytes còn lại qua `InputStream`.

Việc đọc hết stream hoặc **đóng stream** khi không muốn tiếp tục là trách nhiệm của caller. Đóng sớm (ví dụ status 404, file vượt giới hạn) có thể khiến connection không được tái sử dụng. Tuy nhiên, không được giữ stream mở chỉ để cố giữ connection pool khi nội dung không được phép nhận.

### 9.2. Những điều ví dụ chưa bảo đảm

- `storageDir` phải tồn tại, do service sở hữu và không bị thay bằng symlink bởi actor ngoài.
- Nếu target file đã tồn tại, overwrite semantics khi `ATOMIC_MOVE` tùy filesystem provider. Cần policy/locking/storage manifest nếu phải ngăn overwrite.
- Chưa có full-content checksum từ một nguồn tin cậy; chỉ tính digest từ bytes nhận được.
- Chưa có malware/file-format inspection, disk quota và crash durability.
- `HttpRequest.timeout(30s)` không nên được coi là **overall absolute deadline cho toàn bộ thời gian đọc stream**, vì body có thể tiếp tục được tiêu thụ sau khi headers đã nhận.
- Không có retry; nếu download ngắt giữa chừng, temp bị xóa và operation lỗi.
- Nếu cleanup `deleteIfExists` cũng ném IOException, lỗi cleanup có thể che lỗi gốc; production nên bảo toàn original failure/suppressed exception hoặc có cleanup subsystem.

### 9.3. Cấu hình HttpClient dùng chung

~~~java
HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(4))
        .build();
~~~

Tái sử dụng HttpClient theo lifecycle ứng dụng để giữ pool/TLS sessions. Không tạo client mới cho mỗi file. Java 21 bổ sung các phương thức lifecycle như `close()`, `shutdown()`; chỉ đóng khi service ngừng, không sau mỗi lượt tải.

## 10. JDK BodyHandlers.ofFile và sendAsync có gì khác?

### 10.1. Ghi trực tiếp vào file bằng `ofFile`

~~~java
HttpResponse<Path> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));
~~~

`ofFile` được thiết kế để stream response body vào file thay vì tạo mảng byte toàn bộ. Tuy nhiên:

- Nếu upstream trả 404/500 với HTML/JSON error body, handler cũng có thể ghi body đó xuống temp file.
- Khi body handler hoàn tất và `send()` trả về, cần kiểm status, actual file size, checksum và publish riêng.
- Không có byte cap tùy chỉnh trong vòng lặp ứng dụng như với `ofInputStream()`.
- Cần cleanup temp khi HTTP lỗi, network lỗi hoặc checksum mismatch.
- Nếu muốn chọn handler theo response status, có thể viết custom `BodyHandler`/`BodySubscriber`; công phu hơn nhưng kiểm soát được lifecycle.

`BodyHandlers.ofFileDownload(directory, ...)` và header Content-Disposition cần được đánh giá theo phiên bản JDK và trust policy. Không coi tên file phía server là đường dẫn an toàn để lưu vào storage ứng dụng.

### 10.2. `sendAsync` và lifecycle thật của stream

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
        httpClient.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());
~~~

Future này có thể complete sau khi có headers, **không đồng nghĩa file đã tải xong**. Nếu ngay sau đó báo job complete hoặc bỏ quên stream thì sẽ rò connection/tài nguyên.

- Tầng download phải sở hữu task đọc stream và ghi đĩa.
- Nếu caller hủy, đóng body stream và ngăn việc ghi tiếp.
- `future.cancel(true)` khi future còn pending là một tín hiệu cancellation, nhưng không rollback server.
- Một future đã trả `InputStream` không thay thế việc đóng InputStream của result.
- Có deadline riêng cho toàn operation, không chỉ chờ `sendAsync()`.

Với Java 21 virtual threads, có thể dùng blocking stream copy trên virtual thread để giảm chi phí thread truyền thống, nhưng concurrency, disk quota và connection pool vẫn phải được giới hạn.

### 10.3. Không dùng text handlers cho binary

`ofString()`, `ofLines()` hoặc chuyển binary thành UTF-8 text rồi `getBytes()` có thể thay đổi representation; file PDF/ZIP/image không nên đi qua một bước giải mã text. Chỉ dùng text decoder khi contract thực sự là văn bản.

## 11. Spring RestClient: streaming qua exchange callback

Với Spring Framework 6.1+, `RestClient.exchange((request, response) -> ...)` cho phép truy cập response body stream và xử lý bên trong callback.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import org.springframework.web.client.RestClient;

public Path downloadWithRestClient(
        RestClient restClient,
        Path storageDir,
        String fileId) {

    if (!fileId.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid file ID");
    }

    return restClient.get()
            .uri("/v1/files/{id}", fileId)
            .exchange((request, response) -> {
                if (response.getStatusCode().value() != 200) {
                    throw new IOException(
                            "Unexpected download status: "
                                    + response.getStatusCode().value());
                }

                long declared =
                        response.getHeaders().getContentLength();
                if (declared > 128L * 1024 * 1024) {
                    throw new IOException(
                            "File too large");
                }

                Path part = Files.createTempFile(
                        storageDir, "dl-", ".part");

                try {
                    BoundedCopier.Result copy;
                    try (InputStream in = response.getBody();
                         OutputStream out = Files.newOutputStream(
                                 part,
                                 StandardOpenOption.WRITE,
                                 StandardOpenOption.TRUNCATE_EXISTING)) {

                        copy = BoundedCopier.copy(
                                in, out,
                                128L * 1024 * 1024);
                    }

                    if (declared >= 0 &&
                            copy.bytes() != declared) {
                        throw new IOException(
                                "Length mismatch");
                    }

                    Path target = storageDir.resolve(
                            fileId + ".bin");
                    Files.move(
                            part, target,
                            StandardCopyOption.ATOMIC_MOVE);
                    return target;
                } finally {
                    Files.deleteIfExists(part);
                }
            });
}
~~~

Đây là method minh họa trong một lớp gateway; imports và dependency `BoundedCopier` ở mục 7 cần có. `RestClient` đã được cấu hình với trusted base URL, TLS/redirect policy và timeout phù hợp. Phải bổ sung Content-Encoding policy/checksum như ví dụ JDK nếu contract yêu cầu.

### 11.1. Khác nhau giữa `exchange()` và `retrieve()`

- `retrieve()` thường áp status handlers và message converters để trả DTO/byte[].
- `exchange()` cho caller sở hữu việc xử lý response trong callback.
- **Status handlers của `retrieve()` không được áp dụng khi dùng `exchange()`.** Phải tự kiểm 200/206/401/404 và lỗi.
- Không return `response.getBody()` từ callback để đọc ngoài phạm vi exchange; lifecycle response có thể đã kết thúc.
- Cần bảo đảm response body được consume hoặc close khi success/error và không buffer body lỗi không giới hạn.

### 11.2. Body streaming phụ thuộc request factory

ClientHttpRequestFactory quyết định transport và một số behavior buffering/streaming. Hãy test với request factory production, không chỉ mock service method. Nếu HTTP client tự giải nén hoặc follow redirect, cần xét content length/digest và origin. Không tự động ghi error pages dưới extension PDF.

### 11.3. Blocking stream trong thread của caller

RestClient đồng bộ: callback có thể block trong thời gian tải file. Không gọi trên Reactor Netty event-loop. Nếu chạy trên worker thread pool hoặc virtual threads, vẫn giới hạn concurrent downloads và deadline. Không dùng quá nhiều blocking file operations trong các callbacks vận hành trên thread nhạy cảm latency.

## 12. Spring WebClient: DataBuffer và backpressure

WebClient có thể biểu diễn response body thành `Flux<DataBuffer>` thay vì `Mono<byte[]>`. Mỗi DataBuffer chứa một phần bytes nhận được; Reactor demand cho phép bên nhận phát tín hiệu tốc độ tiêu thụ. Điều này phù hợp cho streaming pipeline.

~~~mermaid
flowchart LR
    A["WebClient HTTP connector"] --> B["Flux<DataBuffer>"]
    B --> C["Byte limit / progress counter"]
    C --> D["DataBufferUtils.write(Path)"]
    D --> E["Async file channel"]
    E --> F["Temp file"]
    F --> G["Checksum/size verify"]
    G --> H["Publish"]
~~~

### 12.1. Vì sao không dùng collectList hoặc join?

~~~java
// Không phù hợp với response file có size không tin cậy:
Mono<List<DataBuffer>> all = response
        .bodyToFlux(DataBuffer.class)
        .collectList();
~~~

Nó chờ các buffers và giữ chúng trong memory. Với pooled `DataBuffer` của Netty, code tự giữ buffers có thể cần release để tránh memory leaks. Kể cả `DataBufferUtils.join(...)` có thể tạo composite, nó vẫn tích lũy toàn bộ nội dung logic trước khi downstream xử lý.

### 12.2. API DataBufferUtils.write có nhiều overload

| Overload | Kết quả | Ownership |
| --- | --- | --- |
| `write(Publisher<DataBuffer>, Path, OpenOption...)` | `Mono<Void>` | Mở/đóng file channel và release buffers đã ghi theo implementation Spring 6.1/6.2 |
| `write(Publisher<DataBuffer>, OutputStream)` | `Flux<DataBuffer>` | **Không** tự đóng OutputStream hoặc release emitted buffers |
| `write(Publisher<DataBuffer>, WritableByteChannel)` | `Flux<DataBuffer>` | Caller sở hữu channel, phải release buffers được emit |
| `write(Publisher<DataBuffer>, AsynchronousFileChannel)` | `Flux<DataBuffer>` | Caller sở hữu channel, phải release buffers được emit |

**Đừng áp một quy tắc release máy móc cho mọi overload.** Khi dùng `write(..., Path, ...)` trong Spring 6.1+, implementation ghi file qua `AsynchronousFileChannel`, release các buffer đã ghi, đóng channel theo lifecycle. Với các overload trả `Flux<DataBuffer>` và dùng channel do caller cung cấp, phải quản lý cả release và close. Ngoài ra, các operator `filter`, `handle`, `take`, `flatMap` có thể discard buffers trước khi writer nhìn thấy; cần `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` ở đúng vị trí theo lifecycle.

### 12.3. Phân biệt flow control với max file size

Backpressure điều tiết tốc độ phát/nhận buffers, **không giới hạn tổng số byte**. Nếu publisher gửi 2 TiB nhưng consumer vẫn ghi lần lượt, application có thể không OOM song disk hết chỗ. Byte cap phải được enforce ngay trong stream trước khi writer.

## 13. WebClient: pipeline viết file tạm và giới hạn byte count

Ví dụ dưới đây dùng `Mono.usingWhen` để quản lý một temp file theo subscription. Nó xử lý ba nhánh: complete, error và cancel. Mỗi byte từ HTTP body được đếm trước khi ghi; file chỉ được publish sau khi writer hoàn tất.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class ReactiveFileGateway {
    private static final long MAX_BYTES =
            128L * 1024 * 1024;

    private final WebClient client;
    private final Path storageDir;

    public ReactiveFileGateway(
            WebClient client, Path storageDir) {
        this.client = client;
        this.storageDir = storageDir;
    }

    public Mono<Path> download(String fileId) {
        if (fileId == null ||
                !fileId.matches("[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(
                    new IllegalArgumentException("Invalid file ID"));
        }

        return Mono.usingWhen(
                Mono.fromCallable(() ->
                        Files.createTempFile(
                                storageDir, "dl-", ".part"))
                        .subscribeOn(Schedulers.boundedElastic()),

                part -> client.get()
                        .uri("/v1/files/{id}", fileId)
                        .exchangeToMono(response -> {
                            if (response.statusCode().value() != 200) {
                                return response.releaseBody()
                                        .then(Mono.error(
                                                new IOException(
                                                        "Unexpected status")));
                            }

                            long declared = response.headers()
                                    .asHttpHeaders()
                                    .getContentLength();

                            if (declared > MAX_BYTES) {
                                return response.releaseBody()
                                        .then(Mono.error(
                                                new IOException(
                                                        "File too large")));
                            }

                            AtomicLong counted = new AtomicLong();

                            Flux<DataBuffer> limited = response
                                    .bodyToFlux(DataBuffer.class)
                                    .<DataBuffer>handle((buffer, sink) -> {
                                        int n = buffer.readableByteCount();
                                        if (n > MAX_BYTES - counted.get()) {
                                            DataBufferUtils.release(buffer);
                                            sink.error(new IOException(
                                                    "Size cap exceeded"));
                                        } else {
                                            counted.addAndGet(n);
                                            sink.next(buffer);
                                        }
                                    })
                                    .doOnDiscard(
                                            DataBuffer.class,
                                            DataBufferUtils::release);

                            return DataBufferUtils.write(
                                            limited, part,
                                            StandardOpenOption.WRITE,
                                            StandardOpenOption.TRUNCATE_EXISTING)
                                    .then(Mono.fromCallable(() -> {
                                        if (declared >= 0 &&
                                                counted.get() != declared) {
                                            throw new IOException(
                                                    "Length mismatch");
                                        }
                                        Path target = storageDir.resolve(
                                                fileId + ".bin");
                                        return Files.move(
                                                part, target,
                                                StandardCopyOption.ATOMIC_MOVE);
                                    }).subscribeOn(
                                            Schedulers.boundedElastic()));
                        }),

                part -> cleanPart(part),
                (part, error) -> cleanPart(part),
                part -> cleanPart(part));
    }

    private static Mono<Void> cleanPart(Path path) {
        return Mono.fromCallable(() ->
                        Files.deleteIfExists(path))
                .subscribeOn(Schedulers.boundedElastic())
                .then();
    }
}
~~~

### 13.1. Các điểm cần hiểu trong pipeline

- `Mono.usingWhen` cấp temp file theo subscription và có cleanup cho **complete/error/cancel**.
- Tạo temp và `Files.move/delete` là filesystem I/O, được chuyển khỏi event-loop qua `boundedElastic`.
- `exchangeToMono` cho phép kiểm response status trước khi tiêu thụ body. `releaseBody()` chủ động discard/cleanup body ở các nhánh bị từ chối.
- `AtomicLong counted` được tạo riêng cho mỗi response subscription, tránh trộn byte counters giữa nhiều downloads.
- Khi gặp buffer làm vượt cap, buffer hiện tại được release và downstream nhận error; `doOnDiscard` bảo vệ những buffers còn lại bị operator discard.
- `DataBufferUtils.write(..., Path, ...)` release các buffers đã ghi theo Spring 6.1/6.2; không release lần nữa cùng buffer ở subscriber.
- Sau write complete, kiểm length rồi atomic move; khi fail/cancel, temp được xóa.
- Bản demo chưa có checksum, Content-Encoding validation, file format scan, disk quota hay distinct overwrite strategy; thêm trước publish.
- Bản demo chưa đặt overall operation timeout; cần deadline phù hợp và test cancellation khi writer/file channel đang hoạt động.

### 13.2. Một race phải cân nhắc

Nếu cancellation xảy ra gần thời điểm file đang được publish, việc temp được move hoặc cleanup có thể giao thoa; dùng `usingWhen` giúp tổ chức lifecycle nhưng **không tự tạo giao dịch nhiều bước trên filesystem**. Với yêu cầu mạnh hơn, cần state machine/commit owner và kiểm soát double commit/overwrite. Không dùng `doFinally` tự xóa file đích đã publish vì có thể xóa kết quả hợp lệ.

### 13.3. Vì sao đây không phải demo “cứ copy vào Path là an toàn”?

- Không có đường fetch URL tùy ý; WebClient phải được cấu hình fixed origin, TLS, redirect/egress policy.
- `Content-Length` có thể không có hoặc không đúng; cap vẫn kiểm qua buffers.
- Những file lớn vượt cap có thể dùng tới cap trước khi bị từ chối; vẫn cần disk quota.
- Nếu response đã được transparent-decode bởi connector, actual byte count phải được so với header có cùng representation; nếu không, bỏ so length hoặc định nghĩa translation đúng.
- Byte cap là policy của từng download; rate/concurrency quotas áp riêng ở cấp service.

## 14. Backpressure, pooled DataBuffer và tránh gom dữ liệu

Trong reactive streaming, backpressure là cơ chế downstream báo bao nhiêu phần tử có thể nhận. Nếu writer ghi đĩa chậm hơn tốc độ network, transport và Reactor operators cần điều tiết số DataBuffer in-flight.

### 14.1. Những operator có thể làm thay đổi memory profile

| Operator/pattern | Hành vi | Nguy cơ với file lớn |
| --- | --- | --- |
| `collectList()` | Gom tất cả phần tử đến khi complete | O(file size) và pooled memory leak nếu release sai |
| `DataBufferUtils.join(...)` | Nối buffers thành một logical buffer | Giữ toàn bộ dữ liệu, trừ khi cap nhỏ |
| `buffer(n)` | Gom từng n phần tử | O(n × chunk size) |
| `flatMap(fn, concurrency)` | Có thể xử lý nhiều chunk song song | Chèn reorder và tăng buffers in-flight |
| `publishOn(scheduler, prefetch)` | Queue buffers giữa threads | Tăng memory theo prefetch |
| `cache()` / `replay()` | Có thể lưu dữ liệu cho subscriptions sau | Không phù hợp lưu binary stream lớn |
| `doOnNext(logRawData)` | Side effect trên từng chunk | Rò nội dung/CPU cao |
| `doOnDiscard(DataBuffer.class, release)` | Giải phóng buffers bị operator bỏ | Cần khi có discard/cancel |
| `DataBufferUtils.write(..., Path)` | Ghi stream xuống file | Tránh gom toàn body |

Không đặt `flatMap` bất đồng bộ cho từng chunk nếu không có yêu cầu đặc biệt: có thể ghi chunks **sai thứ tự** khi các I/O hoàn thành không theo thứ tự phát. Với file binary, thứ tự byte phải giữ nguyên.

### 14.2. Pooled DataBuffer ownership

Reactor Netty có thể cung cấp `DataBuffer` dựa trên pooled direct memory. Một buffer cần được release khi không còn được sử dụng. Phải biết ai đang sở hữu nó:

- Decoder hoặc writer có thể consume rồi release.
- Nếu bạn đọc buffer tùy biến trong `map/handle` và **không forward** nó, phải release.
- Nếu forward cho downstream writer có trách nhiệm release, không release sớm hoặc release hai lần.
- Nếu operator discard phần tử khi error/cancel, thêm `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` theo hướng dẫn Spring.
- Khi tự retain một pooled buffer qua asynchronous boundary, phải release số lần tương ứng, không giữ reference sau khi đã giải phóng.

Hãy bật Netty leak detection ở môi trường kiểm thử có kiểm soát; leak pooled direct memory có thể không biểu hiện ngay trong heap usage. Đọc Javadoc **đúng overload** của `DataBufferUtils.write` và version đang sử dụng.

### 14.3. Đừng block event-loop bằng filesystem I/O

Nếu một operator như `doOnNext(buffer -> Files.write(...))` chạy blocking disk I/O trên event-loop, nó có thể chặn xử lý các kết nối khác. Dùng `DataBufferUtils.write(..., Path)` với asynchronous file channel hoặc chuyển các thao tác filesystem blocking cần thiết sang boundedElastic/worker pool.

Tuy nhiên, `boundedElastic` cũng có giới hạn threads và queue; không nên coi đó là cơ chế quota download. Giới hạn concurrent operations từ phía service và giám sát disk I/O thực tế.

## 15. Resource ownership: ai đóng response, file và connection?

Mỗi download có ít nhất ba resource khác nhau:

1. HTTP exchange/response body.
2. File output stream/channel.
3. Temporary file và metadata của operation.

Một resource phải có **owner rõ** để đảm bảo cleanup ở complete, error và cancel.

| API | Resource owner | Kết thúc |
| --- | --- | --- |
| JDK `ofInputStream()` | Caller nhận `InputStream` | Read EOF hoặc `close()` |
| JDK `ofFile()` | BodyHandler ghi file, caller kiểm file/path | Kiểm status, cleanup file |
| RestClient `exchange()` | Response lifecycle trong callback | Copy trong callback, close body |
| WebClient `Flux<DataBuffer>` | Subscriber/codec/writer tùy pipeline | Release buffers đúng, cancel/discard |
| `DataBufferUtils.write(Path)` | Spring writer sở hữu file channel | Complete/error/cancel và cleanup path |
| Temp file | Ứng dụng download | Publish hoặc delete |
| Download task | Caller/job worker | Deadline, cancellation, retry |

### 15.1. Tại sao không trả InputStream rồi quên lifecycle?

Ví dụ API sai:

~~~java
// Return stream ra ngoài, khó biết ai chịu trách nhiệm đóng:
public InputStream openRemoteFile(String id) {
    return restClient.get()
            .uri("/files/{id}", id)
            .exchange((req, res) -> res.getBody());
}
~~~

Khi exchange kết thúc, framework có thể đóng response. Người dùng stream sau callback có thể nhận lỗi hoặc đọc body đã không còn hợp lệ. Nếu thật sự cần cung cấp streaming API, thiết kế một interface có ownership rõ và đảm bảo response được giữ sống đến khi consumer đóng; không chỉ trả raw InputStream của một callback đã kết thúc.

### 15.2. Cleanup không chỉ là delete temp

Nếu caller cancel trong lúc ghi, cần:

- Cancel subscription hoặc interrupt task đúng cách.
- Ngừng đọc HTTP body, đóng/cancel exchange.
- Đóng OutputStream/AsynchronousFileChannel.
- Xóa temp khi writer chắc chắn không còn dùng nó.
- Ghi operation outcome CANCELLED, không ghi SUCCESS.
- Không tự retry khi caller đã yêu cầu dừng.

Đặt xóa temp ở một `doFinally` không có thứ tự với async writer có thể tạo race. `usingWhen` hoặc resource scope có sequencing rõ là lựa chọn tốt hơn.

## 16. Kiểm tra integrity: Content-Length, SHA-256 và metadata tin cậy

Một file được tải đến EOF và bằng Content-Length chưa chắc đã đúng nội dung mong đợi. Nếu cần độ tin cậy cao, kiểm tra integrity dựa trên **trusted expected digest**.

### 16.1. Mỗi kiểm tra trả lời một câu hỏi khác nhau

| Kiểm tra | Câu hỏi | Giới hạn |
| --- | --- | --- |
| HTTP status 200 | Server trả response thành công? | Không chứng minh body đúng |
| Content-Length | Độ dài nhận có khớp độ dài khai báo? | Không là checksum, có thể không có |
| File size từ manifest | Số byte theo hợp đồng nghiệp vụ? | Manifest phải đáng tin |
| SHA-256 từ nguồn tin cậy | Nội dung có khớp bytes được công bố? | Cần xác minh provenance của digest |
| Content-Digest | Digest của HTTP content theo RFC 9530 | Phải parse đúng và hiểu trust model |
| ETag | Resource representation/cache validator | Không mặc nhiên là SHA-256 |
| Magic bytes/file parser | File format có hợp lệ? | Không chứng minh file không độc |
| Malware scanning | Giảm rủi ro nội dung nguy hiểm | Không bảo đảm bắt hết mọi file |

`BoundedCopier.copy(...)` tính SHA-256 theo chunks; nếu expected hash đến từ manifest đã ký hoặc một nguồn đáng tin cậy, so sánh và reject mismatch **trước publish**.

### 16.2. So digest bằng bytes

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] actual = HexFormat.of().parseHex(
        copyResult.sha256Hex());

byte[] expected = HexFormat.of().parseHex(
        trustedExpectedSha256Hex);

if (expected.length != 32 ||
        !MessageDigest.isEqual(actual, expected)) {
    throw new IOException(
            "Download integrity check failed");
}
~~~

Trong code production, giới hạn/validate chuỗi expected hash trước parse; không tin một SHA-256 được attacker gửi trong cùng request nếu mục đích là bảo vệ khỏi attacker đó. `MessageDigest.isEqual` là cách so bytes phù hợp khi cần giảm timing differences; security của file còn phụ thuộc nguồn expected digest.

### 16.3. Content-Digest của HTTP

RFC 9530 định nghĩa `Content-Digest` và `Repr-Digest`, sử dụng cú pháp Structured Fields. Không lấy một header custom `X-SHA256` rồi coi nó tương đương chuẩn. Content coding, partial ranges và representation có thể thay cách digest được hiểu.

Nếu file được tự động giải nén, phải quyết định bạn lưu **decoded** hay **encoded** representation, rồi kiểm checksum/length theo cùng loại bytes. Đừng so một digest của compressed response với SHA-256 của file đã decompress.

### 16.4. Truncated stream và transport semantics

Khi HTTP framing cho biết Content-Length nhưng peer ngắt sớm, HTTP client thường báo lỗi khi đọc. Tuy nhiên vẫn kiểm actual count và các metadata hợp đồng. Một server có thể trả một body hoàn chỉnh về mặt HTTP nhưng chứa file nghiệp vụ bị cắt; chỉ trusted manifest/hash mới phát hiện chắc chắn trường hợp đó.

## 17. File metadata, đường dẫn và xử lý nội dung không tin cậy

### 17.1. Không tin filename trong Content-Disposition

Server có thể trả:

~~~http
Content-Disposition: attachment; filename="invoice.pdf"
~~~

Hoặc filename dài, có path separator, control characters, Unicode normalization khác hoặc tên trùng. Không dùng nguyên raw filename làm filesystem path. Nên:

1. Lưu dưới ID do ứng dụng sinh, ví dụ `file_92f1.bin`.
2. Lưu filename hiển thị **riêng như metadata**, đã validate/sanitize theo UI.
3. Đặt output vào private directory không thuộc web root.
4. Tách extension/display filename khỏi kết quả kiểm tra file type.
5. Đặt permissions phù hợp và hạn chế symlink/hardlink attacks.

### 17.2. Path traversal và tên file trùng

Không ghép:

~~~java
Path target = downloadDirectory.resolve(
        response.headers().firstValue("X-Filename").orElse("file"));
~~~

Nếu header chứa đường dẫn hoặc `../`, đích có thể nằm ngoài storage. Kể cả dùng `normalize()` và kiểm prefix, một directory do attacker có quyền ghi vẫn có rủi ro symlink/TOCTOU. Thiết kế storage directory private và tên file từ identifier do service kiểm soát.

### 17.3. File type và hậu xử lý

Nếu tải ZIP, PDF, ảnh, CSV hoặc executable, việc mở/giải nén/parse chúng là **một bước bảo mật riêng**:

- ZIP entry có thể chứa `../` hoặc absolute paths (Zip Slip).
- Compression ratio quá cao có thể làm đầy đĩa khi giải nén.
- CSV có thể chứa formula injection khi xuất Excel.
- PDF hoặc media parser có thể có lỗ hổng.
- HTML/SVG có thể chứa nội dung chủ động khi được phục vụ sai Content-Type/headers.
- File do bên ngoài cung cấp cần AV/sandbox nếu threat model yêu cầu.

Streaming download chỉ giới hạn bộ nhớ lúc chuyển bytes; nó **không tự làm file an toàn để xử lý tiếp**.

### 17.4. URL đích cũng phải đáng tin cậy

Nếu user cung cấp arbitrary download URL, còn nguy cơ SSRF, credential leakage qua redirects và DNS rebinding. Với bài này, các ví dụ nhận **file ID**, dựng URI từ upstream tin cậy và tắt redirects. Một public URL fetcher phải dùng validated dialer/egress gateway độc lập.

## 18. Timeouts, cancellation và deadline cho file lớn

Download file có nhiều giai đoạn:

~~~text
DNS → Connect → TLS → Wait headers → Read body chunks → Disk write → Validate → Commit
~~~

Một `connectTimeout` chỉ bảo vệ kết nối ban đầu; một `responseTimeout` có thể bảo vệ thời gian chờ response hoặc khoảng idle theo connector; `HttpRequest.timeout` không nhất thiết bao trọn thời gian đọc `InputStream` sau khi headers đã có.

### 18.1. Những giới hạn nên thiết kế

| Giới hạn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| DNS/connect timeout | Vài giây theo mạng | Ngăn connect treo |
| Time to first byte | Theo upstream SLO | Giới hạn đợi headers/body ban đầu |
| Read-idle timeout | Theo throughput kỳ vọng | Phát hiện peer ngưng gửi |
| Overall deadline | Toàn operation | Kể cả retry, disk I/O và checksum |
| Max bytes | Ví dụ 128 MiB | Ngăn body vô hạn |
| Max redirects | Tốt nhất 0 với file private | Tránh đổi host/loop |
| Pool acquire wait | Theo worker/concurrency | Tránh queue vô hạn |
| Caller cancellation | Khi caller không còn cần file | Dừng stream và cleanup |
| Disk quota | Theo tenant/global | Không làm đầy storage |

### 18.2. Cancellation trong code đồng bộ

Nếu download chạy trong một task:

- Owner cần giữ Future/task handle hoặc cancellation token.
- Khi hủy, đóng `InputStream` hoặc hủy exchange/task đúng API để đánh thức read đang chờ.
- Khi thread bị interrupt, không swallow `InterruptedException` rồi tiếp tục copy.
- Không coi `Thread.interrupt()` là bảo đảm tức thì cho mọi loại blocking file I/O/socket ở mọi JDK/transport.
- Ghi trạng thái CANCELLED và cleanup temp, không gọi commit.
- Nếu đã commit trước cancellation, phải xác định rõ operation lifecycle và không xóa nhầm file hợp lệ.

### 18.3. Cancellation trong WebClient

Trong Reactor, downstream cancel khác với error; `retryWhen` không chạy chỉ vì caller cancel. Nếu publisher download bị cancel trong lúc body đang nhận, connector cần nhận cancellation; `usingWhen` cleanup temp trên đường cancel.

Thử nghiệm phải xác minh **không còn writer/file handle sử dụng temp khi xóa** và không có request retry mới sau cancel.

### 18.4. Cân bằng deadline với file size

Không đặt một timeout cố định quá ngắn cho mọi file và hy vọng tải 2 GiB qua mạng chậm sẽ thành công. Có thể thiết kế:

\[
deadline = baseAllowance + expectedBytes / minAcceptableThroughput
\]

nhưng vẫn cần trần tổng do policy và quota đặt ra. Nếu kích thước không đáng tin, không cho upstream tự kéo dài deadline vô hạn bằng header khai báo rất lớn.

## 19. Retry và resume: Range không phải “nối file tùy ý”

Một lần tải có thể bị cắt sau 80 MiB. Hai chiến lược:

1. **Retry từ đầu:** xóa temp hỏng, gửi GET mới, ghi một temp mới; đơn giản nhất.
2. **Resume bằng Range:** chỉ khi upstream hỗ trợ, file identity/validator ổn định và code kiểm Content-Range thật chặt.

Với file nhỏ-vừa, retry từ đầu sau lỗi mạng transient thường là lựa chọn dễ chứng minh đúng hơn. Với multi-GB files, resume có thể giảm băng thông nhưng tăng độ phức tạp.

### 19.1. Cách HTTP Range hoạt động

Client đã lưu 80 MiB, có thể gửi:

~~~http
GET /v1/files/file_42 HTTP/1.1
Host: files.partner.example
Range: bytes=83886080-
If-Range: "strong-etag-v3"
~~~

Nếu server có cùng representation và chấp nhận range, có thể trả:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 83886080-104857599/104857600
ETag: "strong-etag-v3"
Content-Length: 20971520
~~~

Trong ví dụ, 80 MiB đã có, total 100 MiB và response phần còn lại 20 MiB. `Range` dùng **byte offsets bắt đầu từ 0**, và end trong `Content-Range` là inclusive.

### 19.2. Điều phải kiểm tra khi resume

1. Từ temp metadata, biết **đúng số bytes đã được ghi và fsync/commit theo policy**.
2. Dùng strong ETag hoặc validator thích hợp; với `If-Range`, phải theo semantics của HTTP và không dùng weak ETag như strong validator.
3. Nếu server trả `206`, parse `Content-Range`, yêu cầu start bằng `localLength`, end/total hợp lệ.
4. Kiểm `Content-Length` của partial body (nếu có) và actual bytes nhận.
5. Không nối nếu server trả `200` — server có thể bỏ qua Range và gửi toàn file; phải **restart từ byte 0**.
6. Xử lý `416` bằng cách kiểm local length, remote total/validator; không tự tuyên bố file hoàn tất.
7. Không resume nếu representation đã đổi hoặc có transparent decompression làm byte offsets không tương thích.
8. Giới hạn total size và overall deadline.
9. Sau khi ghép, kiểm checksum của **toàn bộ file**, không chỉ chunk mới.
10. Không publish nếu chưa đối soát byte count/digest và file identity.

### 19.3. Range + Content-Encoding

Byte ranges áp lên selected representation. Nếu response bị gzip hoặc client tự decode, các offsets của compressed/decoded bytes có thể không tương ứng. Với resume, thỏa thuận `Accept-Encoding: identity` và xác nhận server tuân thủ, hoặc dùng một protocol có representation/encoding rõ.

### 19.4. Retry và idempotency

GET thường có semantics an toàn theo HTTP, nhưng vẫn không được retry vô hạn. Rate limit 429, Retry-After, backoff/jitter, total deadline, max attempts và origin policy đều quan trọng. Nếu download là POST trả file, việc retry POST có side effect cần idempotency key và khả năng phát lại request body.

Không cho một retry tự động ghi tiếp vào cùng temp file mà không kiểm remote representation; đó là cách tạo file gồm hai phiên bản khác nhau.

## 20. Concurrency, throughput và disk quota

Streaming giúp giảm heap nhưng **không loại bỏ sức ép lên các tài nguyên khác**.

### 20.1. Ước lượng resource budget

Giả sử mỗi stream có:

- 64 KiB application buffer.
- Socket/TLS/transport buffers.
- Một file descriptor cho temp.
- Một connection lease hoặc multiplexed HTTP/2 stream.
- Disk write bandwidth.
- Một slot concurrency.

Nếu 100 downloads cùng hoạt động, phần copy buffers khoảng 6.25 MiB, nhưng bạn cũng có thể có 100 file handles và tổng dung lượng temp hàng chục GiB.

### 20.2. Giới hạn số tải đồng thời

Một semaphore/bulkhead có thể giới hạn 8–32 concurrent downloads tùy máy và SLO:

~~~java
Semaphore downloadSlots = new Semaphore(8);

public Path withDownloadSlot(
        Callable<Path> operation) throws Exception {
    if (!downloadSlots.tryAcquire()) {
        throw new IllegalStateException(
                "Too many concurrent downloads");
    }

    try {
        return operation.call();
    } finally {
        downloadSlots.release();
    }
}
~~~

Đây là snippet quản lý concurrency, không phải một implementation HTTP client hoàn chỉnh. Trong reactive pipeline dùng bulkhead không blocking hoặc async permit acquisition; không gọi `Semaphore.acquire()` trực tiếp trên event-loop.

### 20.3. Disk quota và storage pressure

- Dự trữ dung lượng cho worst-case concurrent temps.
- Giới hạn per-tenant bytes/day và per-file bytes.
- Kiểm soát disk usage và inode exhaustion.
- Thu gom temp orphaned sau crash, nhưng không xóa temp của operation đang sống.
- Theo dõi latency khi disk write chậm.
- Với object storage, áp multipart abort/lifecycle policy; một upload chưa complete vẫn có thể tạo chi phí.
- Không coi `Files.getFileStore(...).getUsableSpace()` là lock chống đầy ổ; giữa check và write có thể có operations khác.

### 20.4. Khi nào nên tải thẳng vào object storage?

Nếu file lớn, nhiều nodes cùng truy cập và cần durability, có thể streaming bytes từ HTTP response vào object storage multipart upload. Nhưng phải có staging key, checksum, abort-on-error, upload part ordering và publish marker/DB transaction. Sử dụng object storage không tự giải quyết SSRF, checksum hay retry.

## 21. Progress, metrics và tracing cho download streaming

Một file lớn có thể tải lâu, nên application cần phân biệt **nhận headers**, **đang đọc body**, **kiểm integrity** và **đã publish**. Không báo thành công khi chỉ mới thấy status 200.

### 21.1. Progress tính theo bytes

Nếu `Content-Length` biểu thị chính xác kích thước bytes mà consumer đang nhận:

\[
progress = 100 \times bytesWritten / expectedBytes
\]

Nhưng nếu Content-Length thiếu, progress percent **không xác định được**; chỉ báo số bytes đã nhận, elapsed time và throughput. Nếu server khai báo length sai, phải ghi length mismatch thay vì cho progress >100%. Khi resume, progress nên tính phần partial đã được xác minh.

Không log mỗi chunk 64 KiB: chọn sampling theo thời gian hoặc một ngưỡng byte; tránh nhiều triệu log events cho một download.

### 21.2. Structured event

~~~json
{
  "event": "http_file_download_finished",
  "dependency": "catalog-files",
  "operation": "downloadFile",
  "routeTemplate": "/v1/files/{id}",
  "httpStatus": 200,
  "outcome": "SUCCESS",
  "bytesReceived": 18310742,
  "durationMillis": 5128,
  "checksumVerified": true,
  "attemptCount": 1
}
~~~

Không log Authorization/Cookie/API key, raw URL query chứa token, filename chứa PII hoặc raw response body. Operation/file ID có cardinality cao chỉ nên xuất hiện trong log/trace được bảo vệ, không làm metric label.

| Metric | Ý nghĩa | Nhãn nên ít biến động |
| --- | --- | --- |
| `http_download_operations_total` | Operation bắt đầu/kết thúc | dependency, outcome |
| `http_download_bytes_total` | Bytes nhận từ upstream | dependency, operation |
| `http_download_duration_seconds` | Total elapsed | dependency, outcome |
| `http_download_active` | Tải đang hoạt động | dependency |
| `http_download_size_rejections_total` | Vượt byte cap | dependency |
| `http_download_checksum_failures_total` | Integrity mismatch | dependency |
| `http_download_temp_cleanup_failures_total` | Không xóa được temp | storage class |
| `http_download_disk_failures_total` | Disk full/I/O/permission | failure kind |
| `http_download_retries_total` | Những lần retry thực sự | dependency, reason |

Một logical operation có thể dùng nhiều HTTP attempts. Nếu retry từ đầu, `bytesReceived` bao gồm dữ liệu tải lại, nhưng `bytesCommitted` chỉ tính file cuối thành công. Ghi rõ hai số để phân tích hiệu năng.

## 22. Unit tests cho copier, short read và failure giữa chừng

### 22.1. InputStream trả từng đoạn rất ngắn

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import org.junit.jupiter.api.Test;

@Test
void copiesAllBytesEvenWithShortReads() throws Exception {
    byte[] input = new byte[10_000];
    for (int i = 0; i < input.length; i++) {
        input[i] = (byte) (i % 251);
    }

    ByteArrayInputStream source =
            new ByteArrayInputStream(input) {
                @Override
                public synchronized int read(
                        byte[] b, int offset, int length) {
                    return super.read(b, offset,
                            Math.min(length, 7));
                }
            };

    ByteArrayOutputStream result =
            new ByteArrayOutputStream();

    var copied = BoundedCopier.copy(
            source, result, input.length);

    assertEquals(input.length, copied.bytes());
    assertArrayEquals(input, result.toByteArray());
}
~~~

Test này phát hiện bug ghi `buffer.length` thay vì `n` hoặc tưởng một lần read luôn trả đủ bytes. Mảng 10.000 byte chỉ dùng trong unit test; test file hàng trăm MiB nên generate data streaming.

### 22.2. Stream giả bị ngắt

~~~java
import java.io.IOException;
import java.io.InputStream;

InputStream broken = new InputStream() {
    private int delivered;

    @Override
    public int read() throws IOException {
        if (delivered >= 5) {
            throw new IOException(
                    "Simulated connection reset");
        }
        delivered++;
        return 0x41;
    }
};
~~~

Kỳ vọng: copier ném IOException, không trả success. Test tầng gateway riêng phải chứng minh file final không xuất hiện, temp được cleanup, HTTP stream/output stream được đóng và metrics ghi failure.

### 22.3. Boundary byte cap

| Input length | Max bytes | Kỳ vọng |
| --- | --- | --- |
| 0 | 0 | Thành công với digest empty |
| 1 | 0 | Reject |
| 1024 | 1024 | Thành công |
| 1025 | 1024 | Reject |
| 65536 | 65536 | Thành công |
| 65537 | 65536 | Reject |
| Không có Content-Length | 1024 | Vẫn reject khi actual >1024 |
| Header khai báo ít hơn body thực | 1024 | Không bỏ qua actual cap |
| Đọc EOF trước declared length | 1024 | Length mismatch |

Thêm test OutputStream tự ném IOException sau vài bytes. Việc upstream đã gửi đủ body không có nghĩa disk writer thành công.

## 23. HTTP integration tests dùng test server nội bộ

Dùng MockWebServer, WireMock hoặc local `com.sun.net.httpserver.HttpServer` để mô phỏng response theo nhiều đợt và các tình huống mạng.

| Server behavior | Cần assert |
| --- | --- |
| 200, body 10 MiB, Content-Length vắng mặt | Đúng file, memory bounded |
| 200, Content-Length chính xác | Actual bytes bằng header |
| 200, Content-Length > cap | Reject sớm và close response |
| 200, streaming actual > cap | Reject trong lúc đọc, không publish |
| 200, cắt socket sau 30% | Không có final file, cleanup temp |
| 404 trả HTML lớn | Không lưu HTML thành báo cáo |
| 429 + Retry-After | Backoff có budget |
| 503 rồi 200 | Retry có giới hạn, publish đúng một lần |
| 206 khi không yêu cầu Range | Reject |
| 302 sang host không được phép | Không follow và không forward credentials |
| Response gzip bất ngờ | Reject/handle theo hợp đồng |
| Digest sai | Không publish |
| Peer gửi rất chậm | Read-idle/overall timeout |
| Disk write hết dung lượng | STORAGE_ERROR, cleanup |
| Hai downloads cùng file ID | Theo overwrite/locking policy |
| Shutdown giữa download | Cancel, không giữ file handle |

### 23.1. Kiểm connection pool sau lỗi

Một integration test nên thực hiện thành công, sau đó 404, quá byte cap và cancel; rồi tiếp tục gửi request khác bằng cùng client. Quan sát active connections và file descriptors không tăng vô hạn. Đóng stream sớm có thể khiến connection không reuse, nhưng **không rò** mới là yêu cầu thiết yếu.

### 23.2. Test nguyên vẹn bytes

Đừng chỉ assert `Files.exists(finalPath)`. Phải so SHA-256, byte count, response status đã kiểm, file type nếu contract yêu cầu và đảm bảo final path không xuất hiện trước khi copy hoàn tất. Nếu server gửi một file nghiệp vụ bị cắt nhưng HTTP framing vẫn “hoàn chỉnh”, manifest checksum mới xác nhận được sai khác.

## 24. Reactor StepVerifier, cancellation và pooled buffers

### 24.1. Test cancellation propagation

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void cancelsUpstreamWhenSubscriberCancels() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<byte[]> source = Flux.<byte[]>never()
            .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertTrue(cancelled.get());
}
~~~

Ví dụ đơn giản chứng minh cancellation của một publisher, không chứng minh connector HTTP hay file writer. Integration test của `ReactiveFileGateway` phải bổ sung:

- Fake HTTP response phát chunks rồi giữ stream mở.
- Caller cancel trong lúc writer đang hoạt động.
- Connector ngừng nhận body.
- `usingWhen` gọi cleanup ở nhánh asyncCancel.
- Temp được xóa **sau khi file channel đã ngừng sử dụng**.
- Không có final path được publish.
- Không có retry tiếp sau cancellation.
- Không có pooled DataBuffer leak hoặc double-release.

### 24.2. Kiểm tra discard và lỗi byte cap

Trong pipeline dùng `handle`, buffer gây vượt cap bị release khi bị từ chối; các buffers còn bị operator discard phải được cleanup qua `doOnDiscard` theo contract. Buffer đã chuyển cho `DataBufferUtils.write(..., Path)` không được application release lần hai. Dùng leak detection trong môi trường test, không bật verbose raw-body logging với dữ liệu thật.

### 24.3. Backpressure integration test

Cho test server tạo dữ liệu lớn theo luồng; giới hạn tốc độ writer; quan sát memory, direct memory, queue và active HTTP connections. Nếu memory tăng tuyến tính với toàn file, tìm các operator như `collectList()`, `cache()`, `flatMap` có prefetch lớn hoặc body decoder đang aggregate.

## 25. Phân loại lỗi để không retry sai

| Lỗi | Outcome | Có retry ngay không? |
| --- | --- | --- |
| HTTP 404 | NOT_FOUND | Không |
| HTTP 401/403 | AUTH_ERROR | Không retry mù |
| HTTP 429 | RATE_LIMIT | Có thể theo Retry-After và budget |
| HTTP 503 | UPSTREAM_ERROR | Có thể, giới hạn attempts |
| Read timeout giữa file | PARTIAL_DOWNLOAD | Retry từ đầu hoặc resume đúng contract |
| DNS/connect failure | TRANSPORT_ERROR | Có thể nếu deadline còn |
| Actual bytes vượt cap | SIZE_LIMIT | Không |
| Checksum mismatch | INTEGRITY_FAILURE | Không publish; xử lý theo security policy |
| Disk full/permission | STORAGE_FAILURE | Không retry HTTP lập tức |
| Atomic move không hỗ trợ | STORAGE_POLICY_FAILURE | Fallback chỉ khi được cho phép |
| Caller cancel | CANCELLED | Không |
| Temp còn lại sau crash | ABANDONED_TEMP | Cleanup theo TTL |
| Server trả 200 thay vì 206 khi resume | RANGE_IGNORED | Restart từ byte 0, không append |
| ETag khác giữa attempts | REPRESENTATION_CHANGED | Xóa partial hoặc tải lại |

Nếu file write thất bại do storage đầy, lặp lại HTTP request ngay sẽ tiêu tốn thêm bandwidth và làm overload tăng. Hãy tách lỗi của **network/upstream**, **integrity/contract**, **caller cancellation** và **storage**.

## 26. Bài tập: tải báo cáo lớn từ Catalog

Một ứng dụng gọi `GET /v1/reports/{reportId}/download`:

- File có thể từ 2 MiB tới 1.5 GiB.
- Có response không kèm Content-Length.
- Đôi lúc server ngắt kết nối hoặc trả 429/503.
- Một số file có expected SHA-256 trong manifest đáng tin cậy.
- Người dùng có thể cancel; nhiều người tải cùng lúc.
- Storage có quota và file cuối được các service khác xử lý.

Yêu cầu thiết kế:

1. Chỉ nhận `reportId`, xây URI từ cấu hình Catalog, không nhận full URL tùy ý.
2. Dùng HTTP client/pool dùng chung với TLS và redirect policy.
3. Chấp nhận 200 cho full download, 206 chỉ cho flow resume.
4. Tạo temp trong private directory hoặc staging object-store key.
5. Copy theo chunks, áp actual byte cap; không giữ full body trên heap.
6. Kiểm Content-Type/Encoding/Length theo contract.
7. Tính SHA-256 incremental và đối chiếu trusted manifest.
8. Khi socket reset, retry từ đầu hoặc resume bằng Range có ETag/Content-Range validation.
9. Khi caller cancel, dừng request/writer và cleanup temp.
10. Disk full phải trả STORAGE_ERROR, không tự retry request.
11. Chỉ publish sau integrity và storage commit.
12. Có overwrite/deduplication policy khi hai requests cùng file ID.
13. Ghi bytes, duration, checksum result, attempts, temp cleanup và disk failures.
14. Test response không length, cắt nửa file, redirect, 404 HTML, 503, cancel và concurrency.

**Tiêu chí đạt:** memory không tăng tỷ lệ với kích thước file, không có final file hỏng, resource được đóng đúng lúc, deadline/quota được enforce và có thể đối soát bytes/file identity.

## 27. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `ofByteArray()` với file lớn | Heap tăng theo file size | `ofInputStream()` hoặc streaming writer |
| Dùng `bodyToMono(byte[].class)` | Aggregate body | `Flux<DataBuffer>` và file writer |
| `collectList()` tất cả chunks | Memory leak/OOM | Streaming bounded pipeline |
| Không close body khi 404 | Giữ connection lease | try-with-resources/releaseBody |
| Return stream ra ngoài exchange callback | Stream đã hết lifecycle | Consume trong callback |
| Nghĩ exchange tự ném 4xx/5xx | Ghi error HTML thành file | Xử lý status thủ công |
| Chỉ kiểm Content-Length | Body thực vượt cap | Đếm actual bytes |
| Không validate digest | File sai vẫn publish | So trusted expected hash |
| Ghi trực tiếp final path | Downstream thấy file nửa chừng | Temp + atomic move |
| Dùng filename trong response làm path | Path traversal/overwrite | ID nội bộ |
| Double release DataBuffer | Corruption/use-after-release | Theo writer ownership |
| Không release dropped buffers | Direct memory leak | doOnDiscard/release đúng |
| Ghi đĩa blocking trên event-loop | Chặn nhiều connections | Async writer/bounded worker |
| Chỉ set connect timeout | Body stream có thể treo | Overall deadline/read-idle |
| Append 200 vào partial | File gấp đôi/trộn versions | Kiểm 206/Range/validator |
| Không cleanup cancel | Temp/file handles tồn đọng | usingWhen/try-with-resources |
| Retry disk-full như lỗi mạng | Tải lại vô ích | Phân loại storage failure |
| Follow redirect tùy ý | SSRF/leak credential | Disable/allowlist từng hop |

## 28. Checklist production

1. Endpoint chọn từ trusted upstream và resource ID, không nhận arbitrary URL chứ?
2. Có validate status 200/206/304 theo contract trước khi ghi không?
3. Có dùng streaming body, không aggregate tất cả chunks không?
4. Actual byte cap được enforce kể cả khi Content-Length vắng/sai không?
5. Content-Encoding, Content-Type và digest cùng áp trên một representation không?
6. Copy buffer, reactive prefetch và concurrency có giới hạn không?
7. Temp file nằm trong private directory và được cleanup trên mọi lỗi/cancel không?
8. File chỉ publish sau EOF, integrity và close/commit không?
9. Có kế hoạch xử lý ATOMIC_MOVE unsupported/target exists không?
10. Nếu đòi hỏi crash durability, có fsync/storage guarantees không?
11. Expected checksum đến từ nguồn tin cậy, không nhầm ETag với digest không?
12. File paths/filenames, symlink, archive bombs và file format được kiểm soát không?
13. InputStream, OutputStream, HTTP response và pooled DataBuffer được release đúng ownership không?
14. WebClient có xử lý doOnDiscard khi operator bỏ buffers không?
15. Blocking disk I/O có tránh Reactor event-loop không?
16. Có read-idle, connect, overall deadline và caller cancellation không?
17. Retry từ đầu/resume có limit, đúng Range/If-Range/206/Content-Range không?
18. Có disk quota, pending jobs, file descriptor và per-tenant limits không?
19. Logging/metrics không lộ token, URL query hoặc raw file data không?
20. Có test truncated stream, checksum, size, 404/503, redirect, cancel và disk-full không?
21. Có integration test với transport và connection pool của production không?
22. Có cleanup job cho orphaned temp files sau crash không?

## 29. Tài liệu tham khảo

- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): transport, redirect, timeout, lifecycle.
- [Java 21 — BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream`, `ofFile`.
- [Java 21 — BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): streaming InputStream và trách nhiệm close.
- [Java 21 — Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): temp, output streams và atomic move.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient exchange và status handling.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): streaming và exchangeToMono.
- [Spring 6.1 — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/6.1.11/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): writer overloads/release.
- [Spring — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): pooled buffers và doOnDiscard.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): backpressure, usingWhen, cancellation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status, representation và Range.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): ETag/cache validators.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): Content-Digest và Repr-Digest.

## 30. Ghi nhớ

1. **Streaming chỉ tiết kiệm memory nếu bạn không gom tất cả chunks lại.**
2. **Giới hạn actual bytes**, không tin riêng Content-Length.
3. **JDK ofInputStream yêu cầu caller read hoặc close** response body trên mọi nhánh.
4. **RestClient.exchange tự xử lý status** và consume response trong callback.
5. **WebClient DataBuffer có ownership/release contract**, nhất là khi error/cancel/discard.
6. **Ghi temp rồi kiểm integrity và atomic publish**, không để file cuối dở dang.
7. **SHA-256 phải so với nguồn expected đáng tin**, ETag không mặc nhiên là checksum.
8. **Deadline và cancellation áp dụng trong suốt quá trình đọc**, không chỉ khi nhận headers.
9. **Retry-from-start đơn giản hơn Range resume**; resume cần 206/Content-Range/validator và cuối cùng kiểm hash.
10. **Streaming không thay thế quota disk/concurrency**, hay bảo vệ file format và URL.
11. **Test lỗi và cleanup**, không chỉ response 200 của happy path.

Một HTTP client tải file đáng tin cậy kết hợp **bounded-memory streaming, kiểm soát byte và thời gian, đóng đúng tài nguyên, xác minh nội dung và publish có kiểm soát**. Nhờ nhận resource ID thay vì URL tùy ý, xử lý body theo chunks và chỉ công bố file sau khi hoàn tất, ứng dụng có thể tải file lớn mà không đánh đổi bộ nhớ, kết nối hay tính toàn vẹn nghiệp vụ.




