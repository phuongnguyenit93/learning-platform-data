# Upload, download file lớn và kiểm chứng giới hạn bộ nhớ

Một HTTP client có thể tải tệp 2 GiB thành công ở môi trường phát triển nhưng làm ứng dụng production hết bộ nhớ khi chạy đồng thời 20 requests. Nguyên nhân thường không nằm ở HTTP method mà ở **cách tạo request body và cách nhận response body**: gọi `Files.readAllBytes`, dùng `BodyHandlers.ofByteArray`/`ofString` với nguồn không giới hạn, aggregate tất cả `DataBuffer` bằng `collectList`, hoặc tạo quá nhiều buffers theo số kết nối.

Bài tập tổng hợp này hướng dẫn bạn **upload một tệp lớn, download lại, kiểm tra số byte và SHA-256, đồng thời chứng minh bộ nhớ được giới hạn**. Ta dùng JDK HttpClient làm bài thực hành chính, thêm một HTTP server cục bộ để tạo dữ liệu và fault injection, sau đó đối chiếu Spring RestClient/WebClient. Giải pháp phải đúng ngay cả khi file lớn hơn giới hạn heap, có body bị cắt, response không thành công, caller bị hủy hoặc server gửi dữ liệu chậm.

Bài thuộc chương **Bài tập tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung vào HTTP client tin cậy: URI, header, method, status, xác thực, timeout, retry, kết nối, quan sát và kiểm thử mạng bất thường. Các địa chỉ, tên file, checksum và credentials bên dưới đều là ví dụ của môi trường lab, không đại diện dịch vụ thật.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **streaming** và **buffering toàn bộ** request/response body.
2. Dùng `BodyPublishers.ofFile` để upload file mà không tạo một byte array bằng kích thước file.
3. Dùng `BodyHandlers.ofInputStream` để download theo từng chunk và đóng body đúng lifecycle.
4. Tạo tệp thử nghiệm 256 MiB–1 GiB bằng buffer 64 KiB, không cấp phát một array 1 GiB.
5. Đối chiếu `Content-Length`, số bytes thực nhận và checksum SHA-256 từ nguồn đáng tin.
6. Viết file tạm cùng filesystem rồi **atomic publish** chỉ sau khi toàn vẹn.
7. Đặt giới hạn response body ngay cả khi upstream không gửi Content-Length.
8. Phân biệt heap, direct memory, native memory, RSS, page cache và disk usage.
9. Kiểm thử dưới `-Xmx96m` với file 512 MiB; hiểu bằng chứng nào chứng minh streaming, bằng chứng nào chưa.
10. Xử lý timeout, slow consumer, cancellation, lỗi 413/429/5xx, partial response, retry và resume.
11. Xác định trường hợp API đòi multipart/form-data thay vì raw binary PUT.
12. So sánh JDK HttpClient và Spring WebClient/RestClient về streaming và cơ chế backpressure.
13. Thiết kế test matrix, chỉ số quan sát, security guardrails và tiêu chí nghiệm thu.

**Đầu ra học viên:** mã nguồn client upload/download, fixture server cục bộ, báo cáo kết quả với file size/hash, heap cap và RSS/GC metrics; ít nhất một test body truncation; bảng đánh giá memory và cleanup.

## 2. Bối cảnh và các tiêu chí bắt buộc

Hệ thống `Artifact Gateway` cần nhận gói dữ liệu từ ổ đĩa rồi tải lại để kiểm tra. Contract giả lập:

| Hoạt động | HTTP contract | Kết quả hợp lệ |
| --- | --- | --- |
| Upload | `PUT /artifacts/sample.bin` + `application/octet-stream` | `201 Created` với digest/byte count do server tính |
| Download | `GET /artifacts/sample.bin` | `200 OK`, body nhị phân, `Content-Length` nếu biết |
| Metadata | SHA-256/expected length lấy từ manifest đáng tin | Không lấy giá trị có thể giả mạo từ input tùy ý |
| Retry | Không bật tự động ban đầu | Policy riêng, chỉ khi an toàn và có deadline |
| Lưu trữ | Chỉ dùng đường dẫn được ứng dụng cấp phép | Không cho caller tùy ý chọn file ngoài workspace |
| TLS | Lab dùng loopback HTTP; production dùng HTTPS có xác minh | Không disable SSL trust/hostname verification |

### Điều kiện nghiệm thu đề xuất

- Tệp thử nghiệm kích thước **512 MiB**, ứng dụng chạy với heap tối đa **96 MiB** ở một môi trường Java 17 đã kiểm soát.
- Không có đoạn code nào đọc toàn bộ file vào một `byte[]`, `String` hoặc `List<DataBuffer>`.
- Sau upload, số bytes server nhận bằng kích thước file nguồn; SHA-256 server tính khớp SHA-256 của file nguồn.
- Sau download, file tạm chỉ được đổi thành file cuối **khi** số bytes, digest và HTTP status hợp lệ.
- Khi body lỗi/cắt, output cuối không được bị thay bằng file một phần.
- Body stream, output stream và response resources được đóng ngay cả khi exception hoặc cancellation.
- Test không yêu cầu Internet hoặc credentials thật; dùng cổng loopback động.
- Có báo cáo heap/GC và RSS/native memory; **không đánh đồng Xmx với RSS**.
- Với nhiều download đồng thời, có bound rõ về số request và số buffers.

**Con số 512 MiB / 96 MiB là mục tiêu thí nghiệm, không phải bảo đảm mọi JDK, HTTP client, container sẽ dùng đúng một lượng RSS cố định.** Một test dưới giới hạn heap chứng minh không cần heap tỷ lệ với kích thước tệp khi run thành công; nó không chứng minh không có off-heap memory leak hay disk exhaustion.

## 3. Streaming là gì? Không phải mọi API “async” đều streaming

~~~text
Buffer toàn bộ response:

Socket -> 1 GB response bytes -> byte[1 GB] -> write disk
                               ^
                        Heap pressure lớn

Streaming theo chunk:

Socket -> [64 KiB] -> Disk
       -> [64 KiB] -> Disk
       -> [64 KiB] -> Disk
       ...
             ^
      Buffer tái sử dụng
~~~

Streaming chuyển dữ liệu từng phần, không yêu cầu giữ toàn bộ payload trong memory. Tuy nhiên, **streaming không tự bảo đảm memory bounded** nếu bạn subscribe quá nhiều requests đồng thời, không giải phóng buffers hoặc cho dữ liệu đến nhanh hơn tốc độ xử lý.

| Cách thực hiện | Memory theo file size? | Nguy cơ |
| --- | --- | --- |
| `Files.readAllBytes(path)` rồi `ofByteArray` | Có | Heap có thể OOM |
| `BodyPublishers.ofFile(path)` | Không cần buffer toàn file ở ứng dụng | File có thể đổi giữa attempts, nguồn không đọc được |
| `BodyPublishers.ofInputStream(supplier)` | Có thể bounded | Supplier/lifecycle/replayability sai |
| `BodyHandlers.ofByteArray()` | Có | Gom response vào RAM |
| `BodyHandlers.ofString()` | Có | Còn thêm decode/string memory |
| `BodyHandlers.ofInputStream()` + chunk copy | Có thể bounded | Phải close, timeout, byte cap |
| `BodyHandlers.ofFile(path)` | Không cần giữ toàn bộ file ở heap | Ghi body trước khi kiểm tra status, rủi ro partial file |
| WebClient `bodyToMono(byte[].class)` | Có thể aggregate nhiều | `maxInMemorySize` không thay thế disk streaming |
| WebClient `bodyToFlux(DataBuffer.class)` + file sink | Có thể bounded | Phải release/cancel/backpressure đúng |

### Phân biệt streaming và asynchronous

`HttpClient.sendAsync` cho phép caller không chặn thread khi đợi I/O; nếu dùng `BodyHandlers.ofByteArray()`, vẫn có thể gom response lớn vào heap. Ngược lại `HttpClient.send` blocking nhưng dùng `ofInputStream()` + buffer 64 KiB vẫn là streaming. Hai chiều thiết kế **independent**.

## 4. Tách năm giới hạn tài nguyên

| Giới hạn | Đơn vị | Không đồng nghĩa với |
| --- | --- | --- |
| Java heap `-Xmx` | bytes heap | Tổng resident memory |
| Direct/native memory | Netty/JDK buffers, TLS, threads, metaspace | Heap used |
| Process RSS/working set | Memory cư trú của tiến trình | Chỉ data payload; có runtime, file mappings |
| Disk/scratch quota | Bytes tệp nguồn/tạm/đích | Memory và network bandwidth |
| Concurrency | In-flight requests/streams | Number of CPU threads hoặc TCP connections |

Một phép kiểm chứng tốt đo **tất cả** theo phạm vi khả dụng. Ví dụ file 512 MiB, buffer 64 KiB, concurrency 8 chỉ cần khoảng 512 KiB dữ liệu **ứng dụng tự cấp phát cho buffers copy**; nhưng HTTP/TLS runtime, direct buffers, file cache và callbacks vẫn dùng thêm memory. Đừng tuyên bố cả process chỉ dùng 512 KiB.

### Công thức ước lượng ban đầu

~~~text
Application copy buffers ~= concurrent_streams * chunk_bytes

Ví dụ:
  8 streams * 64 KiB = 512 KiB

Nhưng tổng memory thực tế:
  Heap application + codecs/queues
  + direct/native transport buffers
  + TLS and JVM runtime
  + thread stacks + file mappings
~~~

Nếu một response được aggregate vào `byte[]`, memory có thể tăng tương ứng kích thước file dù chunk copy nhỏ. Vì vậy phải **kiểm tra API tiêu thụ cuối cùng** chứ không chỉ nhìn code đọc socket.

## 5. Quy ước đơn vị và tính hợp đồng file

- `KiB` = 1.024 bytes; `MiB` = 1.024² bytes; `GiB` = 1.024³ bytes.
- 512 MiB = **536.870.912 bytes**, có thể vượt đáng kể heap 96 MiB.
- `Content-Length` nói số octets của HTTP message content theo semantics; không phải checksum.
- `Transfer-Encoding: chunked` của HTTP/1.1 cho phép không biết trước độ dài, nhưng streaming body vẫn phải hoàn tất framing hợp lệ.
- HTTP/2 gửi DATA frames trên streams và dùng flow control; không gắn `Transfer-Encoding: chunked` thủ công.
- `ETag` đại diện resource validator, **không bảo đảm** là SHA-256 hoặc digest nội dung. Không dùng ETag làm checksum nếu upstream không hợp đồng rõ.
- File đã đọc đến EOF không chứng minh dữ liệu đúng nếu upstream không cung cấp expected size/digest đáng tin.
- `Content-Encoding: gzip` có thể làm số bytes trên dây khác bytes sau giải nén; test checksum trên **đúng dạng bytes** mà manifest xác nhận.

### Manifest mẫu

~~~json
{
  "artifactId": "lab-sample",
  "sizeBytes": 536870912,
  "sha256": "64-hex-character-digest-generated-by-lab",
  "contentType": "application/octet-stream",
  "encoding": "identity"
}
~~~

Ví dụ mô tả cấu trúc, chuỗi `sha256` là placeholder, **không** là digest thật. Trong lab, SHA-256 được tính từ file nguồn cục bộ. Trong production, expected digest phải tới từ trusted manifest, signed metadata hoặc kênh provenance đã được xác thực.

## 6. Quy trình thực hành từ đầu đến cuối

~~~text
1. Tạo file 512 MiB bằng stream 64 KiB
             |
             v
2. Hash SHA-256 file nguồn theo chunk
             |
             v
3. PUT file bằng BodyPublishers.ofFile
             |
             v
4. Test server đọc request body theo chunk
             |
             v
5. Server ghi nhận bytes/hash và trả 201
             |
             v
6. GET download -> BodyHandlers.ofInputStream
             |
             v
7. Write file tạm, đếm byte, SHA-256 từng chunk
             |
             +--- sai status/size/hash --> Xóa temp, giữ file cuối
             |
             v
8. Atomic move temp -> file cuối khi toàn vẹn
             |
             v
9. So hash/size, peak heap, RSS, direct memory, GC
             |
             v
10. Chạy faults/đồng thời, ghi report
~~~

Mỗi bước cần bằng chứng: bytes/hash/counters/metrics hoặc assertion. Không chấp nhận tiêu chí “HTTP 200 nên file hẳn đã đầy đủ”.

## 7. Chuẩn bị lab Java 17

Không cần thư viện HTTP ngoài JDK cho phần chính. Các API được dùng:

- `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse`, `BodyPublishers`, `BodyHandlers`.
- `java.nio.file.Files`, `Path`, `StandardCopyOption`.
- `java.security.MessageDigest`, `java.util.HexFormat`.
- `com.sun.net.httpserver.HttpServer` để chạy fixture loopback, thuộc module `jdk.httpserver`.
- `ManagementFactory` và `MemoryMXBean` nếu muốn thu heap metrics trong process.

### Cấu trúc project học viên

~~~text
large-file-http-lab/
  src/main/java/lab/
    LargeFileClient.java
    LocalArtifactServer.java
    GenerateFixture.java
    ClientConfig.java
    DemoRunner.java
  src/test/java/lab/
    LargeFileClientTest.java
  README-lab.md             # Tài liệu do học viên tự lập
~~~

Đây chỉ là **cấu trúc ví dụ cho bài tập**; worker hiện tại không tạo file khác và không chạy build. Nếu dự án dùng Java modules, thêm `requires java.net.http;` và `requires jdk.httpserver;` trong module-info của project học viên nếu cần. Nếu dùng classpath mặc định, kiểm tra module `jdk.httpserver` có trong JDK distribution.

### Phạm vi an toàn của bài

Chỉ chạy fixtures trên `127.0.0.1`, chọn port 0 để OS cấp cổng động. Không expose test server ra Internet hoặc LAN, không dùng token production. Đảm bảo còn đủ scratch disk cho file nguồn, upload staging nếu có, file tạm download và bản copy cuối; **tổng dung lượng có thể gấp hai đến ba lần kích thước artifact**.

## 8. Sinh file lớn nhưng không dùng RAM tương ứng file size

Dùng một buffer tái sử dụng để tạo nội dung giả lập có thể tái hiện. Có thể sinh 64 MiB để chạy smoke test, sau đó 512 MiB hoặc 1 GiB khi kiểm chứng heap.

~~~java
package lab;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Random;

public final class GenerateFixture {
    private static final int CHUNK = 64 * 1024;

    private GenerateFixture() {}

    public static void create(Path target, long bytes)
            throws IOException {
        if (bytes < 0) throw new IllegalArgumentException("bytes < 0");

        byte[] buffer = new byte[CHUNK];
        Random random = new Random(20261211L);

        try (OutputStream out = Files.newOutputStream(target)) {
            long remaining = bytes;
            while (remaining > 0) {
                random.nextBytes(buffer);
                int count = (int) Math.min(remaining, buffer.length);
                out.write(buffer, 0, count);
                remaining -= count;
            }
        }
    }
}
~~~

Ưu điểm: buffer 64 KiB, seed cố định để tái lập test và không cần tệp từ Internet. `Random` ở đây tạo **test payload**, không dùng cho secret/token/key. Nếu muốn benchmark disk/network sát thực tế hơn, dùng dữ liệu có phân bố/compression thực nhưng không có PII.

### Vì sao không chỉ RandomAccessFile.setLength?

`setLength(512 MiB)` có thể tạo sparse file/hole tùy filesystem. Cách đó phù hợp test file-size/metadata nhưng có thể **không thực sự ghi hết data blocks** và cho kết quả disk/network khác production. Sinh chunk thật bằng buffer nhỏ giúp kiểm tra pipeline copy/IO rõ hơn, tuy tốn disk/time.

## 9. Cấu hình shared JDK HttpClient

~~~java
package lab;

import java.net.http.HttpClient;
import java.time.Duration;

public final class ClientConfig {
    private ClientConfig() {}

    public static HttpClient create() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }
}
~~~

**Trong production**, cấu hình proxy, SSLContext/mTLS, authenticator hoặc per-partner limits theo trust boundary; giữ TLS hostname verification. Việc bài dùng HTTP/1.1 là để fixture JDK `HttpServer` đơn giản và deterministic; bật HTTP/2 cần server hỗ trợ ALPN/H2 và test negotiated `response.version()`.

Không tạo `newHttpClient()` trên mỗi chunk hoặc mỗi request. Shared client cho phép connection reuse nhưng **không tự giới hạn số file download đồng thời**; cần bounded concurrency ở tầng ứng dụng.

## 10. Upload streaming: BodyPublishers.ofFile

Với API nhận **raw binary PUT** như contract bài này, cách đúng là đưa Path cho JDK `BodyPublisher` thay vì đọc file hết:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

static HttpResponse<Void> uploadRaw(
        HttpClient client, URI endpoint, Path source,
        Duration timeout)
        throws Exception {

    if (!Files.isRegularFile(source)) {
        throw new IllegalArgumentException("source is not a file");
    }

    HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(timeout)
            .header("Content-Type", "application/octet-stream")
            .header("Accept", "application/json")
            .PUT(HttpRequest.BodyPublishers.ofFile(source))
            .build();

    HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding());

    if (response.statusCode() != 201) {
        throw new IOException(
                "Upload HTTP status " + response.statusCode());
    }
    return response;
}
~~~

Đoạn code này là helper minh họa: khi đưa vào project, quy định checked exceptions hẹp và kiểm tra source file/URI từ trusted config. `BodyHandlers.discarding()` không giữ toàn bộ response/error body trong RAM, nhưng bạn phải **đọc status và metadata headers**, không mặc định server nhận đầy đủ chỉ vì send không throw.

### Giới hạn của ofFile

- File phải không đổi trong thời gian phát. Nếu cùng file đang được ứng dụng khác ghi, bytes gửi có thể không khớp hash được tính trước đó.
- Nếu upstream phản hồi sớm (413/401), có thể còn I/O đang dừng/cancel; phải xử lý error outcome, không tự retry payload.
- `BodyPublishers.ofFile` không tự tạo multipart/form-data. Nó gửi bytes của file theo request body.
- Khi retry hoặc redirect, publisher có thể phải phát lại nguồn; **cùng file còn tồn tại không đảm bảo operation idempotent**.
- Với upload mutation, timeout sau khi gửi bytes có thể là `outcome unknown`; cần idempotency key, upload/session ID hoặc endpoint đối soát.
- Response `201` là thành công theo **contract lab**, nhưng production phải xem contract server. Nếu cần integrity proof, kiểm tra số bytes và digest do server xác nhận qua kênh tin cậy.

## 11. Download streaming: không để 200 che khuất lỗi body

Upload thành công không đủ để chứng minh luồng truyền hai chiều. Download phải phân biệt:

1. **Trước response:** DNS/connect/TLS/timeout; chưa có status.
2. **Sau headers:** status 200, Content-Type và Content-Length có thể kiểm tra.
3. **Trong lúc đọc:** InputStream có thể ném IOException, EOF sớm, vượt max bytes.
4. **Sau khi đọc EOF:** phải so actual length và expected SHA-256.
5. **Khi xuất bản:** chỉ atomic move sau khi toàn bộ xác minh PASS.
6. **Cleanup:** xóa file tạm khi bất cứ bước nào fail.

### API chính và hợp đồng

~~~java
DownloadResult download(
    HttpClient client,
    URI endpoint,
    Path finalFile,
    long expectedBytes,
    long maxBytes,
    String expectedSha256,
    Duration timeout)
~~~

- `finalFile` là đường dẫn được ứng dụng tin cậy, **không** lấy trực tiếp từ tên file trong `Content-Disposition`.
- `expectedBytes` lấy từ manifest tin cậy của lab; `maxBytes` là quota cho operation.
- `expectedSha256` lấy từ manifest/file nguồn, không tự tin header do requestor cung cấp.
- Nếu response không có Content-Length, client vẫn giới hạn bằng **số bytes đọc thực tế**.
- Nếu có Content-Length nhưng khác expected, từ chối trước khi ghi tốn dung lượng; vẫn xác minh body thực tế sau download.
- Nếu server nén/đổi representation, cần xác định hash đang áp cho decoded hay encoded bytes. Bài đặt `Accept-Encoding: identity` và từ chối `Content-Encoding` khác identity.
- Không coi `HttpResponse.statusCode()==200` là success trước khi copy/validate hoàn tất.

## 12. Mã hoàn chỉnh: LargeFileClient.java

Class dưới đây triển khai upload raw PUT và download GET có giới hạn, checksum và atomic publish. Mỗi phương thức dùng **một buffer 64 KiB**, không lưu toàn bộ file trong heap. Cần đặt trong file `src/main/java/lab/LargeFileClient.java` ở project học viên.

~~~java
package lab;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;

public final class LargeFileClient {

    public static final int CHUNK = 64 * 1024;

    private LargeFileClient() {}

    public record DownloadResult(
            Path path, long bytes, String sha256) {}

    public static HttpResponse<Void> uploadRaw(
            HttpClient client, URI endpoint, Path source,
            Duration timeout)
            throws IOException, InterruptedException {

        Objects.requireNonNull(client);
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(source);
        Objects.requireNonNull(timeout);

        // Path nguồn phải đến từ trusted application storage.
        if (!Files.isRegularFile(source, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalArgumentException("Not a regular source file");
        }

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(timeout)
                .header("Content-Type", "application/octet-stream")
                .PUT(HttpRequest.BodyPublishers.ofFile(source))
                .build();

        // Không aggregate response body (đặc biệt body lỗi lớn).
        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        if (response.statusCode() != 201) {
            throw new IOException(
                    "Upload failed: HTTP " + response.statusCode());
        }
        return response;
    }

    public static DownloadResult download(
            HttpClient client, URI endpoint, Path finalFile,
            long expectedBytes, long maxBytes,
            String expectedSha256, Duration timeout)
            throws IOException, InterruptedException {

        Objects.requireNonNull(client);
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(finalFile);
        Objects.requireNonNull(timeout);

        if (expectedBytes < 0 || maxBytes < 0
                || expectedBytes > maxBytes) {
            throw new IllegalArgumentException("Invalid byte budgets");
        }
        if (expectedSha256 == null
                || !expectedSha256.matches("[0-9a-fA-F]{64}")) {
            throw new IllegalArgumentException("Invalid trusted digest");
        }

        // Destination phải được app cấu hình và kiểm soát ACL.
        Path destination = finalFile.toAbsolutePath().normalize();
        Path directory = destination.getParent();

        if (directory == null || !Files.isDirectory(directory)) {
            throw new IllegalArgumentException(
                    "Destination parent must exist");
        }

        // File tạm nằm trong cùng directory để atomic move khả thi.
        Path temp = Files.createTempFile(
                directory, ".artifact-", ".part");

        try {
            HttpRequest request = HttpRequest.newBuilder(endpoint)
                    .timeout(timeout)
                    .header("Accept-Encoding", "identity")
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            // Stream luôn được đóng kể cả 3xx/4xx/5xx hoặc lỗi.
            try (InputStream body = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IOException(
                            "Download failed: HTTP "
                            + response.statusCode());
                }

                String contentEncoding = response.headers()
                        .firstValue("Content-Encoding")
                        .orElse("identity");

                if (!"identity".equalsIgnoreCase(
                        contentEncoding.trim())) {
                    throw new IOException(
                            "Unexpected Content-Encoding");
                }

                long declared = declaredLength(response.headers());
                if (declared > maxBytes
                        || (declared >= 0
                            && declared != expectedBytes)) {
                    throw new IOException(
                            "Content-Length violates manifest/budget");
                }

                MessageDigest digest = newSha256();
                long count = 0;
                byte[] chunk = new byte[CHUNK];

                try (OutputStream out = Files.newOutputStream(
                        temp, StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {

                    int n;
                    while ((n = body.read(chunk)) != -1) {
                        if (n == 0) continue;

                        // Viết như này để không overflow count + n.
                        if (count > maxBytes - n) {
                            throw new IOException(
                                    "Download exceeds byte budget");
                        }

                        out.write(chunk, 0, n);
                        digest.update(chunk, 0, n);
                        count += n;
                    }
                }

                // Chỉ kiểm tra sau EOF; status 200 chưa phải hoàn tất.
                if (count != expectedBytes
                        || (declared >= 0 && count != declared)) {
                    throw new IOException(
                            "Downloaded byte count mismatch");
                }

                String actualSha = HexFormat.of()
                        .formatHex(digest.digest());

                if (!actualSha.equalsIgnoreCase(expectedSha256)) {
                    throw new IOException("Downloaded SHA-256 mismatch");
                }

                // Fail closed nếu filesystem không hỗ trợ atomic move.
                try {
                    Files.move(temp, destination,
                            StandardCopyOption.ATOMIC_MOVE,
                            StandardCopyOption.REPLACE_EXISTING);
                } catch (AtomicMoveNotSupportedException noAtomicMove) {
                    throw new IOException(
                            "Atomic publish required", noAtomicMove);
                }

                return new DownloadResult(
                        destination, count, actualSha);
            }

        } finally {
            // Nếu move thành công temp không còn tồn tại.
            // Nếu gặp status/IO/hash error, xóa file tạm.
            Files.deleteIfExists(temp);
        }
    }

    public static String sha256(Path file) throws IOException {
        MessageDigest digest = newSha256();
        byte[] chunk = new byte[CHUNK];

        try (InputStream in = Files.newInputStream(file)) {
            int n;
            while ((n = in.read(chunk)) != -1) {
                if (n > 0) digest.update(chunk, 0, n);
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

    private static long declaredLength(HttpHeaders headers)
            throws IOException {

        List<String> values = headers.allValues("Content-Length");

        if (values.isEmpty()) return -1L;
        if (values.size() != 1) {
            throw new IOException("Ambiguous Content-Length");
        }

        try {
            long length = Long.parseLong(values.get(0).trim());
            if (length < 0) {
                throw new IOException("Negative Content-Length");
            }
            return length;
        } catch (NumberFormatException invalid) {
            throw new IOException(
                    "Invalid Content-Length", invalid);
        }
    }

    private static MessageDigest newSha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", impossible);
        }
    }
}
~~~

### Phân tích hiệu quả memory của phương thức download

`InputStream body = response.body()` là stream từ HTTP client, không phải `byte[]` chứa cả response. Trong vòng lặp:

- `byte[] chunk` được cấp phát **một lần** với kích thước 64 KiB.
- `out.write(chunk,0,n)` ghi một đoạn dữ liệu ra temp file.
- `digest.update(chunk,0,n)` cập nhật state SHA-256 có kích thước hữu hạn.
- `count` là số bytes thực đã xử lý, dùng `long` để hỗ trợ tệp hơn 2 GiB.
- `count > maxBytes - n` tránh overflow khi so budget.
- InputStream và OutputStream được đóng nhờ `try-with-resources`.
- Chỉ khi `count` và digest đúng mới `Files.move` sang đích.
- `finally` xóa file tạm ở các nhánh lỗi.

**Góc khuất:** API vẫn có transport buffers, socket/TLS native memory, file I/O buffers và GC activity. Đoạn code chứng minh **không tự aggregate toàn bộ body**; nó không tự chứng minh peak RSS ở mọi JDK.

### Điểm cần làm rõ ở production

- `Content-Length` có thể không xuất hiện, đặc biệt chunked HTTP/1.1 hoặc nhiều kiểu streaming.
- Một số HTTP clients có thể fail ngay khi nhận Content-Length bất hợp lệ, trước khi method `declaredLength` chạy.
- Kiểm tra declared length chỉ là một *early guard*, không thay trusted expected size/hash.
- `Files.move(ATOMIC_MOVE, REPLACE_EXISTING)` có behavior phụ thuộc filesystem và target hiện có; cần test trên volume production. Nếu không atomic, bài chọn **fail closed** thay vì publish non-atomic.
- Trường hợp NFS, network volume, antivirus/locking trên Windows có thể làm move fail; phải giữ old file và report lỗi.
- Nếu không muốn thay file đích đã tồn tại, có thể đổi policy sang unique filename và reject collision; không cho caller đưa path động không được validate.
- `Files.createTempFile` tạo file có permissions theo filesystem/provider; production cần kiểm soát ACL, ownership, permission và dọn temp bỏ dở sau process crash.
- Một thread khác có thể sửa file nguồn khi upload. Hash trước gửi và server acknowledge sau gửi không bảo đảm consistency nếu không tạo immutable snapshot.
- Để chống disk exhaustion, cần quota/scratch space accounting, không chỉ `maxBytes`.

## 13. Vì sao không dùng BodyHandlers.ofFile cho mọi download?

`BodyHandlers.ofFile(target)` cho phép JDK ghi body trực tiếp ra đĩa, hiệu quả với tệp lớn:

~~~java
HttpResponse<Path> response = client.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));
~~~

Nhưng **BodyHandler được chọn trước khi nhận status**. Nếu response là 404 với HTML 5 MiB, HTML đó có thể được ghi vào `tempPath` trước khi application kiểm tra `statusCode()`. Nếu download bị ngắt, file tạm có thể tồn tại với dữ liệu chưa hoàn chỉnh. Nếu bạn chọn handler này:

1. Chỉ truyền **đường dẫn tạm**, không phải đích cuối.
2. Kiểm tra status sau khi `send` hoàn tất.
3. Kiểm tra actual length, expected digest và Content-Encoding.
4. Đảm bảo temp cleanup ở mọi failure/cancel path.
5. Đảm bảo không ghi đè file quan trọng khi server trả status lỗi.
6. Đặt byte budget: `ofFile` không tự chặn response body vượt quota của bài.
7. Chỉ atomic move sau validation và chính sách lưu trữ đã kiểm thử.

`BodyHandlers.ofInputStream` trong mục 12 linh hoạt hơn để **reject status/Content-Length trước khi ghi tệp**, và enforce byte cap trong vòng đọc. Hai giải pháp đều có thể streaming; lựa chọn dựa vào control, lifecycle và contract.

## 14. LocalArtifactServer: fixture đo upload/download thật

Fixture dùng JDK `HttpServer` với một endpoint nhận raw PUT và một endpoint phát file bằng streaming. Upload server **đếm byte và hash dữ liệu đã nhận**, không giữ request body trong RAM. Download server phát file cục bộ bằng `InputStream.transferTo`.

~~~java
package lab;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class LocalArtifactServer implements AutoCloseable {

    private static final int CHUNK = 64 * 1024;

    private final HttpServer server;
    private final Path source;
    private final long maxUploadBytes;

    private LocalArtifactServer(
            Path source, long maxUploadBytes) throws IOException {

        this.source = source;
        this.maxUploadBytes = maxUploadBytes;

        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/upload", this::handleUpload);
        server.createContext("/download", this::handleDownload);
        server.start();
    }

    public static LocalArtifactServer start(
            Path source, long maxUploadBytes) throws IOException {
        return new LocalArtifactServer(source, maxUploadBytes);
    }

    public URI uploadUri() {
        return URI.create(
                "http://127.0.0.1:"
                + server.getAddress().getPort() + "/upload");
    }

    public URI downloadUri() {
        return URI.create(
                "http://127.0.0.1:"
                + server.getAddress().getPort() + "/download");
    }

    private void handleUpload(HttpExchange exchange)
            throws IOException {

        try {
            if (!"PUT".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            MessageDigest digest = sha256Digest();
            byte[] chunk = new byte[CHUNK];
            long count = 0;

            try (InputStream in = exchange.getRequestBody()) {
                int n;
                while ((n = in.read(chunk)) != -1) {
                    if (n == 0) continue;

                    if (count > maxUploadBytes - n) {
                        exchange.sendResponseHeaders(413, -1);
                        return;
                    }
                    digest.update(chunk, 0, n);
                    count += n;
                }
            }

            String hex = HexFormat.of()
                    .formatHex(digest.digest());

            exchange.getResponseHeaders().set(
                    "X-Received-Bytes", Long.toString(count));
            exchange.getResponseHeaders().set(
                    "X-Received-Sha256", hex);

            // -1: response không có body.
            exchange.sendResponseHeaders(201, -1);
        } finally {
            exchange.close();
        }
    }

    private void handleDownload(HttpExchange exchange)
            throws IOException {

        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
            exchange.getResponseHeaders().set(
                    "Content-Encoding", "identity");

            long length = Files.size(source);
            // length > 0 trong lab; HTTP server sử dụng fixed-length body.
            exchange.sendResponseHeaders(200, length);

            try (InputStream in = Files.newInputStream(source);
                 OutputStream out = exchange.getResponseBody()) {
                in.transferTo(out);
            }

        } finally {
            exchange.close();
        }
    }

    private static MessageDigest sha256Digest() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", impossible);
        }
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
~~~

### Vì sao server fixture cũng phải streaming?

Nếu test server dùng `Files.readAllBytes(source)` rồi `output.write(bytes)`, chính server có thể OOM ở 512 MiB khi chạy chung JVM. Khi đó dù client đã stream đúng, bài test dưới `-Xmx96m` vẫn fail và dẫn đến kết luận sai. Fixture nên dùng fixed buffer/`InputStream.transferTo`, không aggregate.

### Giới hạn fixture

- Test server dùng HTTP/1.1 trên loopback, **không** kiểm TLS/HTTP/2 hoặc proxy.
- Mã không có auth vì chỉ được bind tới `127.0.0.1` và là lab; production phải có xác thực và authorization.
- Không persist upload body; chỉ đọc/count/hash để chứng minh client đã gửi đầy đủ bytes. Nếu cần kiểm thử lưu file server, thêm temp file và server-side atomic publish.
- Với concurrency lớn, default executor của HttpServer có thể thành bottleneck. Dùng bounded server executor riêng cho load test và đo server memory; không kết luận throughput production từ fixture đơn giản này.
- Nếu client cắt upload giữa body, server có thể ném IOException; handler phải đóng exchange. Không coi exception của server fixture là bằng chứng lỗi code client nếu caller chủ động cancel.

## 15. DemoRunner: chạy với file lớn hơn heap

Tạo file đầu vào, tính hash, upload, kiểm tra server acknowledgement, download, so bytes/hash rồi xóa tệp tạm khi thí nghiệm kết thúc.

~~~java
package lab;

import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.lang.management.ManagementFactory;

public final class DemoRunner {

    public static void main(String[] args) throws Exception {
        int sizeMiB = args.length == 0
                ? 64 : Integer.parseInt(args[0]);

        if (sizeMiB < 1 || sizeMiB > 1024) {
            throw new IllegalArgumentException(
                    "Choose 1..1024 MiB for authorized lab");
        }

        long size = sizeMiB * 1024L * 1024L;
        Path dir = Files.createTempDirectory("artifact-lab-");
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("downloaded.bin");

        try {
            GenerateFixture.create(source, size);

            long sourceBytes = Files.size(source);
            String sourceHash = LargeFileClient.sha256(source);

            HttpClient client = ClientConfig.create();

            try (LocalArtifactServer server =
                         LocalArtifactServer.start(source, size)) {

                HttpResponse<Void> uploaded =
                        LargeFileClient.uploadRaw(
                                client, server.uploadUri(), source,
                                Duration.ofMinutes(5));

                long acknowledgedBytes = Long.parseLong(
                        uploaded.headers()
                                .firstValue("X-Received-Bytes")
                                .orElseThrow());

                String acknowledgedHash = uploaded.headers()
                        .firstValue("X-Received-Sha256")
                        .orElseThrow();

                if (acknowledgedBytes != sourceBytes
                        || !sourceHash.equalsIgnoreCase(
                                acknowledgedHash)) {
                    throw new IllegalStateException(
                            "Server upload receipt does not match");
                }

                LargeFileClient.DownloadResult downloaded =
                        LargeFileClient.download(
                                client, server.downloadUri(),
                                target, sourceBytes, sourceBytes,
                                sourceHash, Duration.ofMinutes(5));

                if (!Files.isRegularFile(target)
                        || Files.size(target) != sourceBytes
                        || !sourceHash.equalsIgnoreCase(
                                downloaded.sha256())
                        || !sourceHash.equalsIgnoreCase(
                                LargeFileClient.sha256(target))) {
                    throw new IllegalStateException(
                            "Downloaded artifact verification failed");
                }

                long heapUsed = ManagementFactory
                        .getMemoryMXBean()
                        .getHeapMemoryUsage().getUsed();

                System.out.println("RESULT=PASS");
                System.out.println("SIZE_BYTES=" + sourceBytes);
                System.out.println("SHA256=" + sourceHash);
                System.out.println("HEAP_USED_AFTER=" + heapUsed);
                System.out.println(
                        "PROTOCOL=" + uploaded.version());
            }
        } finally {
            // Đây là lab và chỉ xóa các paths do chính runner tạo.
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

### Cách chạy trên máy học viên

Các lệnh minh họa dùng JDK 17, đứng tại thư mục project chứa `src/main/java/lab`. Java `HttpServer` cần module `jdk.httpserver` sẵn trong runtime.

~~~bash
mkdir -p out

javac --add-modules jdk.httpserver \
  -d out src/main/java/lab/*.java

# Smoke test 64 MiB:
java -Xmx96m --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 64

# Thí nghiệm chính 512 MiB:
java -Xmx96m --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512
~~~

Lệnh này dành cho **học viên tự thực hiện trong lab**. Chưa chạy trong lần soạn nội dung này; dùng JDK/CPU/disk đủ capacity và đo thời gian thực. Với PowerShell, glob expansion/`javac` có thể khác Bash; dùng build tool hoặc liệt kê source files cụ thể nếu cần.

**Kết quả mong đợi:** `RESULT=PASS`, `SIZE_BYTES=536870912`, digest 64 hex ký tự, protocol HTTP_1_1. Không có con số peak heap cố định vì phụ thuộc JDK/GC/độ đồng thời và môi trường. Giá trị `HEAP_USED_AFTER` **không phải peak heap** và không chứng minh memory đã ổn trong suốt transfer; phần tiếp theo sẽ đo thêm.

### Hạn chế của runner

- Do source và downloaded file nằm cùng filesystem, disk page cache có thể khiến benchmark nhanh hơn mạng thật. Đây là bài về correctness/bounded memory, không phải throughput production.
- Fixture server và client dùng cùng JVM nên peak heap là **của cả hai**.
- Nếu ứng dụng hoặc antivirus đang mở file, cleanup có thể fail; đừng tùy tiện xóa cả thư mục bằng recursive delete khi path không được xác minh.
- Hash nguồn được tính trước upload, sau đó server nhận và hash độc lập. Nếu source thay đổi giữa hai lần đọc, receipt/hash mismatch là dấu hiệu cần kiểm tra immutable snapshot.
- `X-Received-Sha256` từ **server fixture tin cậy** chỉ phù hợp xác nhận bài lab; không biến một response header do server xa gửi thành “đảm bảo mật mã” tuyệt đối.
- Runner dùng `-Xmx96m` để ép giới hạn heap, không hạn chế RSS và direct/native allocations.

## 16. Đo heap đúng cách: Xmx, used heap và peak heap

Chạy `-Xmx96m` cho phép đặt **trần heap** của JVM ở khoảng 96 MiB; nó không áp lên tất cả native allocations. Một transfer 512 MiB thành công dưới trần heap là một bằng chứng hữu ích rằng ứng dụng/fixture không cần giữ toàn file trong heap. Tuy nhiên bạn vẫn cần:

- Quan sát **peak heap used** trong suốt thời gian upload/download, không chỉ heap sau khi kết thúc.
- Xem GC pauses/allocation rate. Một client phân bổ hàng triệu buffers rồi GC liên tục có thể không OOM nhưng hiệu năng tệ.
- Theo dõi RSS/working set và memory limit của container.
- Quan sát disk usage, file descriptors và kết nối.
- Kiểm tra cùng thời gian/mức concurrency; một request thành công chưa chứng minh 50 requests thành công.

### Mức đo 1: cố định -Xmx

~~~bash
java -Xmx96m --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512
~~~

Nếu `RESULT=PASS`, file 512 MiB đã được upload/download/verify thành công trong **heap cap 96 MiB** của process đã chạy. Không suy ra peak heap chỉ 64 KiB, bởi HttpClient/JVM/HttpServer cần thêm đối tượng/buffers.

### Mức đo 2: ghi GC log trên Java 17

~~~bash
java -Xmx96m \
  -Xlog:gc*:file=gc-lab.log:time,level,tags \
  --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512
~~~

GC logs hữu ích để thấy allocation pressure, stop-the-world pauses và tình trạng gần heap limit. File log nên đặt trong thư mục scratch của học viên, quản lý retention và **không** nhầm thông điệp “GC hoạt động” với memory leak.

### Mức đo 3: heap peak theo MemoryPoolMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryType;

for (var pool : ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.getType() == MemoryType.HEAP
            && pool.getPeakUsage() != null) {
        System.out.println(
                "HEAP_POOL_PEAK " + pool.getName()
                + "=" + pool.getPeakUsage().getUsed());
    }
}
~~~

`getPeakUsage` là **peak đã quan sát ở mỗi memory pool**. Các pool có thể đạt đỉnh ở thời điểm khác nhau; **không cộng peak của tất cả pools rồi gọi đó là peak heap thực tại cùng một thời điểm**. Khi cần sampled peak tổng heap chính xác hơn, lấy `MemoryMXBean.getHeapMemoryUsage().getUsed()` theo chu kỳ trong cùng thời gian chạy và ghi sample maximum; sampling vẫn có thể bỏ lỡ đỉnh rất ngắn.

### Bảng kết quả mẫu: số minh họa, không phải kết quả đo thật

| Scenario | File size | -Xmx | Upload/download | Peak heap | Peak RSS | Ý nghĩa |
| --- | ---: | ---: | --- | --- | --- | --- |
| B1 | 64 MiB | 96 MiB | PASS giả định | Cần đo | Cần đo | Smoke test |
| B2 | 512 MiB | 96 MiB | PASS giả định | Cần đo | Cần đo | Chứng minh heap không tỷ lệ trực tiếp với file size |
| B3 | 1 GiB | 96 MiB | Cần chạy | Cần đo | Cần đo | Kiểm tra file lớn hơn |
| B4 | 512 MiB × 8 | 96 MiB | Cần chạy | Cần đo | Cần đo | Áp lực concurrency |
| B5 | 512 MiB | 96 MiB | OOM với anti-pattern giả định | N/A | N/A | Minh họa tác hại buffer toàn file |

Không ghi “PASS” vào báo cáo nếu chưa thực sự chạy. Hãy lưu OS/JDK version, exact command, file hash, disk available, GC collector và concurrency để người khác tái hiện.

## 17. Đo RSS và native/direct memory

### Linux: xem process RSS hoặc peak RSS

~~~bash
# GNU time có thể in peak Resident Set Size:
 /usr/bin/time -v java -Xmx96m \
  --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512

# Khi một process đang chạy, dùng PID thật:
ps -o pid,rss,vsz,comm -p <PID>
grep -E 'VmRSS|VmHWM|VmSize' /proc/<PID>/status
~~~

`VmRSS` = hiện tại, `VmHWM` = high-water mark theo kernel semantics, `vsz` = virtual memory size **không phải** physical memory đang dùng. Một JVM có thể reserve vùng address space lớn nhưng RSS thấp; đừng đánh đồng VSZ với leak. GNU `/usr/bin/time -v` cần utility thích hợp, không phải mọi distro image đều có.

### JVM Native Memory Tracking (NMT)

~~~bash
# Bật NMT ngay từ đầu process, có overhead:
java -Xmx96m \
  -XX:NativeMemoryTracking=summary \
  --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512

# Trong lúc process còn chạy, từ terminal khác:
jcmd <PID> VM.native_memory summary
jcmd <PID> GC.heap_info
~~~

NMT thống kê nhiều nhóm **native allocations do JVM quản lý**, nhưng không phải bộ đo trực tiếp toàn bộ RSS hay page cache. NMT có overhead và cần quyền attach/cùng user, phù hợp lab hoặc điều tra được phê duyệt, không bật vô tội vạ trên mọi production instance.

### Windows / PowerShell

~~~powershell
# Thay PID bằng PID của DemoRunner đang chạy:
Get-Process -Id <PID> |
    Select-Object Id, WorkingSet64, PrivateMemorySize64
~~~

`WorkingSet64` là tập resident được báo theo Windows; `PrivateMemorySize64` đo private allocations theo semantics của OS, **không tương đương** Java heap used. Dùng time series, không chỉ một snapshot lúc process đã xong.

### Đọc metric trong container

Với Docker/Kubernetes, container limit có thể OOMKill trước khi heap đạt -Xmx nếu RSS/native/page cache vượt memory cgroup limit. Theo dõi memory usage, working set, OOMKill, direct buffers và thread stack. Đừng tăng -Xmx sát 100% memory limit mà không chừa không gian cho native/runtime overhead.

## 18. Chi phí bộ nhớ tăng theo concurrency và backpressure

Một download stream có buffer copy 64 KiB không nghĩa mọi request chỉ chiếm 64 KiB. Nếu có `N` downloads đồng thời, các buffers ứng dụng, transport và file descriptors đều tăng.

Ví dụ đơn giản:

~~~text
1 download:
  1 x 64 KiB copy buffer
  + HttpClient/TLS/socket/native memory

16 downloads:
  16 x 64 KiB = 1 MiB copy buffers
  + 16 response streams/temp files
  + transport queues/connections
  + native memory, threads, disk IO
~~~

**Đặt giới hạn concurrent transfers theo SLO, không theo số lượng file dự kiến trong ngày.** Với `Semaphore(4)`, application có thể cho tối đa bốn transfers in-flight; nếu cần fairness, dùng `new Semaphore(4,true)` và có deadline chờ permit.

~~~java
import java.util.concurrent.Semaphore;

Semaphore transfers = new Semaphore(4, true);

public void runWithTransferLimit(
        Runnable task) throws InterruptedException {

    transfers.acquire();
    try {
        task.run();
    } finally {
        transfers.release();
    }
}
~~~

Ví dụ này chỉ giới hạn số operation đã vào critical section, không giới hạn số callers **đang chờ semaphore** hoặc executor queue. Trong production nên kết hợp bounded queue, acquire timeout (ví dụ `tryAcquire`), request cancellation và backpressure từ caller để không tích tụ hàng nghìn threads chờ.

### HTTP/2 streams không loại bỏ quota

Một HTTP/2 connection có thể mang nhiều streams nhưng chia sẻ TCP congestion control, connection-level flow-control window và memory buffers. `SETTINGS_MAX_CONCURRENT_STREAMS` là giới hạn theo peer/connection/direction, **không phải** app-level download quota. Dù transport multiplex tốt, application vẫn cần giới hạn disk writes, memory và số file tạm.

## 19. Timeout: đọc body dài không đồng nghĩa request timeout

`HttpClient.Builder.connectTimeout` giới hạn giai đoạn tạo connection mới; `HttpRequest.Builder.timeout` giới hạn request theo JDK semantics. Nhưng với `BodyHandlers.ofInputStream`, `send()` có thể trả sau headers, trước khi application đọc xong toàn body.

Đặc biệt, server có thể gửi một byte mỗi giây, khiến stream không vượt byte cap nhưng kéo dài hàng giờ. Do đó cần tách:

| Timeout/deadline | Bảo vệ |
| --- | --- |
| Connect timeout | DNS/connect phase theo JDK behavior |
| Request timeout | Giai đoạn request được JDK giám sát |
| Response/read idle timeout | Không có JDK per-read timeout public mapping 1:1 với `URLConnection.setReadTimeout` |
| Overall operation deadline | Bao gồm upload/download, hash, disk write, retry/backoff |
| Semaphore/pool acquire timeout | Thời gian chờ quyền gọi |
| Storage operation deadline | Filesystem có thể chậm/hết quota |

### Một phương án overall deadline thực dụng

Tầng orchestration quản lý một `Future` của toàn operation:

~~~java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static <T> T withOperationDeadline(
        ExecutorService workers,
        java.util.concurrent.Callable<T> operation,
        Duration budget) throws Exception {

    Future<T> future = workers.submit(operation);

    try {
        return future.get(budget.toMillis(), TimeUnit.MILLISECONDS);
    } catch (TimeoutException expired) {
        future.cancel(true);  // Best effort interruption.
        throw expired;
    }
}
~~~

**Rất quan trọng:** `future.cancel(true)` không bảo đảm một socket/file I/O đang block được hủy ngay hoặc server đã dừng xử lý. Production cần một cancellation owner có thể **đóng response InputStream** và xóa temp; đôi khi cần asynchronous BodySubscriber để hủy subscription rõ hơn. Không cho mỗi request tạo một executor riêng hoặc dùng queue không giới hạn.

### Chọn deadline khi truyền file lớn

Timeout 5 giây cho 1 GiB qua link 10 MB/s là bất khả thi dù server khỏe. Budget cần dựa vào:

- Dung lượng file dự kiến và bandwidth tối thiểu.
- RTT, TLS/handshake và rate limiting.
- Thời gian disk read/write và checksum.
- Connection reuse vs cold-start.
- Tỷ lệ lỗi/throughput thực và SLO caller.
- Retry budget còn lại (nếu retry được phép).

Không “sửa” lỗi bằng cách tăng mọi timeout lên vô hạn; nếu quá nhiều transfers cạnh tranh băng thông/disk, cần concurrency limit hoặc queue async.

## 20. Multipart/form-data không giống raw binary PUT

API lab nhận raw bytes:

~~~http
PUT /upload HTTP/1.1
Content-Type: application/octet-stream

<file bytes>
~~~

Một API khác có thể yêu cầu:

~~~http
POST /upload HTTP/1.1
Content-Type: multipart/form-data; boundary=abc123

--abc123
Content-Disposition: form-data; name="file"; filename="sample.bin"
Content-Type: application/octet-stream

<file bytes>
--abc123--
~~~

Với multipart, request body bao gồm **boundary, part headers, CRLF và file bytes**. Nếu chỉ gọi `BodyPublishers.ofFile` rồi đặt header `multipart/form-data`, upstream sẽ không parse được vì body không có multipart envelope.

### Multipart streaming bằng JDK BodyPublisher

Trên Java 17, có thể tạo một multipart body với `BodyPublishers.concat` (chỉ là ví dụ một file part; cần kiểm tra contract thực của upstream):

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.net.http.HttpRequest;

String boundary = "b-" + UUID.randomUUID();
String prefix =
        "--" + boundary + "\r\n"
        + "Content-Disposition: form-data; "
        + "name=\"file\"; filename=\"sample.bin\"\r\n"
        + "Content-Type: application/octet-stream\r\n"
        + "\r\n";
String suffix = "\r\n--" + boundary + "--\r\n";

HttpRequest.BodyPublisher multipart =
        HttpRequest.BodyPublishers.concat(
                HttpRequest.BodyPublishers.ofByteArray(
                        prefix.getBytes(StandardCharsets.US_ASCII)),
                HttpRequest.BodyPublishers.ofFile(source),
                HttpRequest.BodyPublishers.ofByteArray(
                        suffix.getBytes(StandardCharsets.US_ASCII)));

HttpRequest request = HttpRequest.newBuilder(uploadUri)
        .header("Content-Type",
                "multipart/form-data; boundary=" + boundary)
        .POST(multipart)
        .build();
~~~

**Điểm bảo mật:** filename trong part header phải được tạo từ tên an toàn đã sanitize/allowlist, không lấy raw filename chứa CR/LF, quote, path traversal hoặc unicode control chars. `UUID` ở đây chỉ để tạo multipart boundary; đây không phải API authorization token. Nếu API có nhiều form fields, thêm từng part có Content-Disposition đúng; với dữ liệu phức tạp, nên dùng thư viện multipart encoder đã được kiểm thử.

### Multipart vẫn có thể streaming

`BodyPublishers.concat` kết hợp những publishers mà không cần tạo một byte array bằng kích thước file: prefix/suffix nhỏ, file được phát theo luồng. Nhưng phải kiểm tra repeatability, size limits, cancellation và server behavior. Khi retry multipart mutation, cần idempotency policy và đảm bảo body có thể phát lại đúng bytes.

## 21. Cách tránh các anti-pattern buffer toàn bộ file

| Anti-pattern | Vì sao nguy hiểm | Cách thay |
| --- | --- | --- |
| `byte[] all = Files.readAllBytes(file)` cho 1 GiB | Một array cực lớn, OOM | `BodyPublishers.ofFile` |
| `HttpResponse<byte[]>` với `ofByteArray()` cho download lớn | Heap theo response size | `ofInputStream` hoặc `ofFile` temp |
| `BodyHandlers.ofString()` cho file binary | Memory, sai charset | Stream raw bytes |
| WebClient `bodyToMono(byte[].class)` | Aggregate response | `bodyToFlux(DataBuffer.class)` + bounded file sink |
| `collectList()` trên DataBuffer stream | Giữ toàn bộ buffers | Write/consume từng buffer |
| `DataBufferUtils.join(flux)` trên payload không giới hạn | Aggregate hoặc buffer composite lớn | Streaming write + byte cap |
| `ByteArrayOutputStream` cho upload toàn file | Memory tăng theo file | FileSystemResource/ofFile |
| Tăng maxInMemorySize lên 1 GiB | Che lỗi kiến trúc | Streaming, response byte budget |
| Dùng `ofFile(targetFinal)` trực tiếp | Partial/error body làm bẩn file chính | Temp + verify + atomic publish |
| Tạo HttpClient/WebClient mới mỗi transfer | Socket pool/TLS churn | Shared client/transport |
| Không close InputStream | Giữ connection/FD và queue | try-with-resources |
| Bỏ qua cancellation | Temp và stream rò rỉ | Cleanup owner, deadline, finally |
| Vô hạn concurrent downloads | RSS/FD/disk bùng nổ | Semaphore, bounded queue |
| Chỉ đo heap lúc xong | Bỏ qua peak | GC logs, peak usage, RSS |
| “Heap dưới Xmx nên không có memory leak” | Quên native/RSS | Đo cả direct/native/container |

Không đưa đoạn anti-pattern đọc hết 1 GiB vào một ứng dụng production để “chứng minh OOM”; nếu cần so sánh, chạy trong sandbox/lab process riêng với memory cap và giám sát, không catch `OutOfMemoryError` để tiếp tục dùng process như bình thường.

## 22. Spring WebClient: streaming khác với thay maxInMemorySize

Một số ứng dụng trong module dùng **Spring WebClient + Reactor Netty**. Với reactive body, nhiều lỗi memory đến từ việc aggregate data buffers hoặc không release buffers khi cancellation.

### Upload file bằng Resource

~~~java
import java.nio.file.Path;
import java.time.Duration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path source = Path.of("/trusted/staging/sample.bin");

ExchangeStrategies codecs = ExchangeStrategies.builder()
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://files.partner.example")
        .exchangeStrategies(codecs)
        .build();

Mono<Void> upload = webClient.put()
        .uri("/artifacts/sample.bin")
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .bodyValue(new FileSystemResource(source))
        .retrieve()
        .toBodilessEntity()
        .then();

// Chỉ block ở main/test hoặc thread cho phép blocking,
// KHÔNG block trên Reactor event-loop:
upload.block(Duration.ofMinutes(5));
~~~

`FileSystemResource` cho phép HTTP message writer tương ứng đọc file như resource thay vì bạn chủ động tạo `byte[]` chứa toàn bộ file. Tuy nhiên behavior streaming, file transfer optimization và buffer allocations phụ thuộc connector/version. **Đo bằng profiler/heap/RSS**, đừng chỉ nhìn tên `Resource` để khẳng định bounded memory.

### maxInMemorySize bảo vệ loại aggregation nào?

`maxInMemorySize(256 KiB)` thường giới hạn bộ nhớ aggregate của các decoder/codec khi chuyển dữ liệu thành đối tượng; nó **không phải** giới hạn toàn bộ heap hoặc total bytes của một response streamed qua `Flux<DataBuffer>`. Một tệp 2 GiB có thể stream bình thường dù codec limit 256 KiB, nếu không aggregate dữ liệu; ngược lại nếu bạn gọi `bodyToMono(byte[].class)`, codec có thể từ chối hoặc phải buffer body theo implementation.

**Anti-pattern:**

~~~java
// Không dùng cho file lớn:
byte[] entireFile = webClient.get()
        .uri("/artifacts/sample.bin")
        .retrieve()
        .bodyToMono(byte[].class)
        .block();
~~~

### Download core bằng DataBufferUtils.write

Một lõi streaming tối giản, **chưa phải implementation hoàn chỉnh**:

~~~java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path temp = Path.of("/trusted/staging/download.part");

Mono<Path> written = webClient.get()
        .uri("/artifacts/sample.bin")
        .exchangeToMono(response -> {
            if (response.statusCode().value() != 200) {
                return response.releaseBody().then(
                        Mono.error(new IllegalStateException(
                                "Unexpected download status")));
            }

            return DataBufferUtils.write(
                    response.bodyToFlux(DataBuffer.class),
                    temp,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE);
        });
~~~

Với API `DataBufferUtils.write(..., Path, ...)`, kiểm tra release behavior trong Spring Framework version được pin; overload ghi ra `OutputStream` có contract giải phóng buffers khác. Mọi path **error/cancel/discard** phải được kiểm thử để không leak `DataBuffer`, response và file handles.

**Không gọi `written.block()` là xong bài.** Bạn còn phải enforce byte budget **trong khi streaming**, xác nhận status/Content-Length, hash/verify file tạm, atomic publish và xóa temp khi fail/cancel. Các bước blocking filesystem/hash nên được thực hiện trên `Schedulers.boundedElastic()` hoặc worker phù hợp, không chạy trên event loop. Dùng `Mono.usingWhen`/resource management phù hợp để cleanup trong reactive lifecycle; nếu không làm được đúng, dùng JDK blocking streaming adapter riêng có giới hạn concurrency sẽ an toàn hơn một pipeline reactive thiếu cleanup.

### Backpressure và pooled direct memory

Khi nhận `Flux<DataBuffer>`, DataBuffer có thể tham chiếu **pooled Netty ByteBuf** ngoài heap. Nếu application giữ data buffers trong `List`, chậm consume mà không backpressure hoặc quên release khi bỏ qua, direct memory có thể tăng dù `-Xmx` thấp. Theo dõi direct memory, Reactor Netty connection metrics, leak detector (chỉ bật ở test) và verify cancellation.

## 23. Spring RestClient: streaming trong exchange callback

Spring RestClient là API blocking, có thể sử dụng `JdkClientHttpRequestFactory` hoặc Apache HttpComponents transport. Nếu response có thể rất lớn, tránh:

~~~java
// Anti-pattern khi response không có kích thước nhỏ được bảo đảm:
byte[] all = restClient.get()
        .uri("https://files.partner.example/artifacts/sample.bin")
        .retrieve()
        .body(byte[].class);
~~~

Với RestClient `exchange` (Spring Framework 6.1+), có thể xử lý response stream **ngay trong callback**:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import org.springframework.web.client.RestClient;

// RestClient đã được cấu hình request factory, TLS, auth.
// temp phải là path an toàn do ứng dụng quản lý.

Path written = restClient.get()
        .uri("https://files.partner.example/artifacts/sample.bin")
        .exchange((request, response) -> {
            if (response.getStatusCode().value() != 200) {
                throw new java.io.IOException(
                        "Download HTTP status "
                        + response.getStatusCode().value());
            }

            byte[] buffer = new byte[64 * 1024];

            try (InputStream in = response.getBody();
                 OutputStream out = Files.newOutputStream(temp)) {

                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n > 0) out.write(buffer, 0, n);
                }
            }
            return temp;
        });
~~~

Đây là **streaming kernel minh họa**, chưa có maxBytes/hash/atomic publish và không được dùng production nếu thiếu các bước đó. Một số request factories hoặc interceptors có thể buffer request/response, vì thế đo memory của đúng Spring client stack sau khi bật observation, interceptors và connector thật.

**Lưu ý ownership:** callback `exchange` là nơi nên consume response body; không giữ một InputStream lấy từ callback để đọc sau khi callback đã kết thúc vì Spring có thể đóng response lúc đó. Trong JDK HttpClient thuần với `ofInputStream`, caller sở hữu stream và phải chủ động close.

## 24. Khi nào nên dùng HTTP/1.1, HTTP/2 và điều gì đổi với file lớn?

| Khía cạnh | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Request exchange | Thường một exchange active trên connection | Nhiều streams trên connection |
| Body transfer | Content-Length hoặc chunked | DATA frames, không dùng chunked Transfer-Encoding |
| Concurrency | Nhiều connections/pool | Streams + peer stream limit |
| Backpressure | Socket/consumer flow | Stream và connection flow-control windows |
| Packet loss | Nhiều TCP connections có thể tách tác động | Streams cùng TCP connection bị ảnh hưởng chung |
| Ghi file | Application vẫn cần chunked IO | Cũng cần chunked IO và byte cap |
| Memory cap | Không do protocol tự quyết | Không do protocol tự quyết |
| Retry/resume | Dựa vào contract | Dựa vào contract, không tự an toàn hơn |

Với HTTP/2, một download 1 GiB và nhiều GET nhỏ có thể chia sẻ connection; flow control và bandwidth contention ảnh hưởng latency. **Không tăng số streams vô hạn** chỉ vì socket count thấp. Khi benchmark so H1/H2, ghi negotiated protocol thực `HttpResponse.version()`, p95/p99, active streams, memory/RSS và bytes transferred.

### Gzip/compression và decompression bomb

Trong lab raw binary, client gửi `Accept-Encoding: identity` để đơn giản hóa integrity. Một gateway vẫn có thể trả `Content-Encoding: gzip` hoặc API trả file đã nén ở tầng ứng dụng. Nếu có decompression:

- Phân biệt network bytes trước giải nén và decoded bytes ghi ra đĩa.
- Đặt **byte budget sau giải nén** để không nhận zip bomb.
- Checksum phải tính trên representation đã được manifest ghi rõ.
- Đừng tin `Content-Length` trước giải nén là kích thước file cuối.
- Thử file nén có tỷ lệ 1000:1 trong sandbox để xác minh decoded quota, không trên production.

## 25. Retry, idempotency và resumable upload/download

### Nếu PUT timeout sau khi gửi đủ bytes?

~~~text
Client                  Server
   |------ PUT file ------>|
   |                       | server stores/commits
   |<---- connection reset |
   |
   +-- response unknown
~~~

HTTP PUT có semantics idempotent, nhưng implementation server có thể tạo audit event/side effects không idempotent; cũng có thể lưu một phần file trước khi reset. Không “retry mọi IOException” mà không có contract. Khi cần retry:

- Body phải có thể gửi lại từ immutable snapshot.
- Operation/correlation/idempotency key phải ổn định.
- Server biết replace/overwrite/resume semantics.
- Caller còn tổng deadline và upstream không 429/overloaded.
- Có endpoint query upload status/checksum nếu kết quả lần trước không xác định.
- Không bật retry ở gateway, JDK client, Spring và application cùng lúc thiếu ngân sách.

### Download resume với Range

HTTP hỗ trợ byte ranges khi server và representation cho phép. Một client resume chỉ an toàn khi xác minh:

~~~http
GET /artifacts/sample.bin HTTP/1.1
Range: bytes=1048576-
If-Range: "strong-etag-from-previous-response"
~~~

Nếu server trả `206 Partial Content`, phải kiểm tra `Content-Range` bắt đầu đúng offset, tổng length/representation không đổi và validator phù hợp. Nếu server trả `200 OK` khi request Range, **không append** vào file cũ; phải tải lại từ byte 0. Nếu `416 Range Not Satisfiable`, kiểm tra offset/expected total và trusted checksum, không tự coi upload/download đã hoàn tất.

**Không dùng weak ETag để bảo đảm byte-for-byte resume.** Chỉ resume nếu validator mạnh hoặc manifest có version/digest đảm bảo cùng representation, đồng thời verify SHA-256 file cuối. Resume làm giảm traffic nhưng tăng trạng thái và rủi ro trộn các versions khi client xử lý sai.

### Upload theo phiên/chunks

Với file nhiều GiB và mạng không ổn định, một API upload session có thể hỗ trợ:

1. Tạo session và nhận upload ID.
2. Chia file thành parts với offset/part number.
3. Upload từng part cùng checksum/ETag theo contract.
4. Query committed parts/offsets.
5. Hoàn tất session và xác minh digest cuối.
6. Abort session và cleanup khi lỗi.

Đây là **application protocol** (ví dụ multipart upload hay resumable upload API), không tự có chỉ vì HTTP client dùng `BodyPublishers.ofFile`. Không nhầm MIME multipart/form-data với multipart upload server-side theo part/session.

## 26. Security và privacy của thao tác file

File lớn thường chứa dữ liệu nhạy cảm, nên memory correctness phải đi cùng security:

- Không để caller truyền arbitrary upload `Path` hoặc download destination từ HTTP query mà không validate/authorize.
- Không tin `Content-Disposition filename` để chọn đường dẫn: sanitize filename, chặn `../`, symlink/hardlink và path traversal.
- Kiểm tra target directory trước khi tạo temp; dùng ACL/owner phù hợp và chống symlink race theo threat model.
- Dùng HTTPS với xác minh certificate/hostname ở production; lab loopback HTTP không phải mẫu bảo mật production.
- Không log signed URLs, tokens, cookies hoặc file body; chỉ log operation/template, status và category.
- Kiểm tra file size trước upload và bytes thực khi download; có disk quota và cleanup policy.
- Nếu file được scan malware/DLP, quarantine và chỉ publish sau khi scan/validation PASS.
- Với checksum, tin cậy **nguồn manifest**: response header tự khai báo hash không chứng minh file là bản được phép.
- Nếu mở endpoint proxy download, áp dụng allowlist scheme/host/IP range và chống SSRF.
- Nếu download archive, có hạn mức tổng unpacked bytes/number of entries/path validation; compressed size nhỏ không đồng nghĩa an toàn.
- Temp files có thể tồn tại sau process crash; cần job dọn đúng prefix/owner và retention policy, không xóa bừa files của process khác.
- Không gửi file dữ liệu thật vào test fixtures hoặc logs tập trung.

### Atomic move không thay thế fsync/durability

Atomic rename/move giúp consumer không thấy file một phần **trên filesystem hỗ trợ**, nhưng không tự bảo đảm data đã được flush bền vững qua power loss. Workload đòi crash durability có thể cần `FileChannel.force`/fsync file và directory theo OS/filesystem semantics, giao thức durable storage và test crash consistency. Bài lab tập trung vào **không publish nội dung chưa verify**, không khẳng định atomic rename bảo đảm tính bền vững sau mất điện.

## 27. JUnit 5: kiểm thử upload, checksum và cleanup

Mỗi test dùng `@TempDir`, port động và server loopback. Không gọi Internet, không lưu credentials thật. Bộ test dưới đây sử dụng `GenerateFixture`, `LocalArtifactServer`, `ClientConfig` và `LargeFileClient` ở các mục trước.

~~~java
package lab;

import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class LargeFileClientTest {
    @TempDir
    Path dir;

    private HttpClient client() {
        return ClientConfig.create();
    }

    private static long countPartialFiles(Path folder)
            throws IOException {
        try (var paths = Files.list(folder)) {
            return paths.filter(p -> p.getFileName().toString()
                    .startsWith(".artifact-")).count();
        }
    }

    @Test
    void uploadAndDownloadSameBytes() throws Exception {
        long size = 2L * 1024 * 1024;
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("final.bin");
        GenerateFixture.create(source, size);
        String expectedSha = LargeFileClient.sha256(source);

        try (LocalArtifactServer server =
                     LocalArtifactServer.start(source, size)) {

            var receipt = LargeFileClient.uploadRaw(
                    client(), server.uploadUri(), source,
                    Duration.ofSeconds(30));

            assertEquals(201, receipt.statusCode());
            assertEquals(Long.toString(size),
                    receipt.headers()
                            .firstValue("X-Received-Bytes")
                            .orElseThrow());
            assertEquals(expectedSha,
                    receipt.headers()
                            .firstValue("X-Received-Sha256")
                            .orElseThrow());

            var saved = LargeFileClient.download(
                    client(), server.downloadUri(), target,
                    size, size, expectedSha, Duration.ofSeconds(30));

            assertEquals(size, saved.bytes());
            assertEquals(expectedSha, saved.sha256());
            assertEquals(size, Files.size(target));
            assertEquals(expectedSha,
                    LargeFileClient.sha256(target));
        }
        assertEquals(0, countPartialFiles(dir));
    }

    @Test
    void badShaNeverReplacesExistingArtifact() throws Exception {
        long size = 1024 * 1024L;
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("final.bin");
        GenerateFixture.create(source, size);
        Files.writeString(target, "KEEP_VALID_OLD_FILE");

        String actualSha = LargeFileClient.sha256(source);
        String wrongSha = (actualSha.charAt(0) == '0' ? "1" : "0")
                + actualSha.substring(1);

        try (LocalArtifactServer server =
                     LocalArtifactServer.start(source, size)) {

            assertThrows(IOException.class,
                    () -> LargeFileClient.download(
                            client(), server.downloadUri(), target,
                            size, size, wrongSha,
                            Duration.ofSeconds(30)));
        }

        assertEquals("KEEP_VALID_OLD_FILE",
                Files.readString(target));
        assertEquals(0, countPartialFiles(dir));
    }

    @Test
    void invalidByteBudgetsFailBeforeTransfer() throws Exception {
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("final.bin");
        GenerateFixture.create(source, 1024);

        try (LocalArtifactServer server =
                     LocalArtifactServer.start(source, 1024)) {

            assertThrows(IllegalArgumentException.class,
                    () -> LargeFileClient.download(
                            client(), server.downloadUri(), target,
                            1024, 512, "0".repeat(64),
                            Duration.ofSeconds(10)));
        }

        assertFalse(Files.exists(target));
        assertEquals(0, countPartialFiles(dir));
    }

    @Test
    void http404DoesNotPublishPartialData() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/missing", exchange -> {
            try {
                exchange.sendResponseHeaders(404, -1);
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            URI missing = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/missing");
            Path target = dir.resolve("final.bin");
            Files.writeString(target, "OLD_GOOD_BYTES");

            assertThrows(IOException.class,
                    () -> LargeFileClient.download(
                            client(), missing, target,
                            100, 100, "0".repeat(64),
                            Duration.ofSeconds(3)));

            assertEquals("OLD_GOOD_BYTES",
                    Files.readString(target));
            assertEquals(0, countPartialFiles(dir));
        } finally {
            server.stop(0);
        }
    }
}
~~~

### Cách đọc kết quả đúng

- Test upload/download so **số bytes và SHA-256 tính từ cả hai đầu**, không chỉ HTTP 201/200.
- Test digest sai bảo đảm file cuối cũ vẫn được giữ, temp bị xóa.
- Test `invalidByteBudgetsFailBeforeTransfer` chỉ chứng minh input guard (`expectedBytes > maxBytes`), **chưa** chứng minh cap khi response stream bất ngờ vượt quá limit.
- Test 404 chứng minh response lỗi không được publish hoặc ghi đè file cuối.
- Các test dùng tệp nhỏ để chạy nhanh; chạy 512 MiB dưới `-Xmx96m` trong một **process-level test** riêng, không dùng `@TempDir` để tự suy ra heap peak.

## 28. Fault test: server khai Content-Length nhưng cắt giữa body

Dùng raw `ServerSocket` để gửi HTTP 200 với `Content-Length: 4096` nhưng chỉ truyền 5 bytes. Đây là fixture **được phép trên loopback**, không phải endpoint production.

~~~java
// Đoạn đặt trong JUnit method với @TempDir Path dir.
import static org.junit.jupiter.api.Assertions.*;

import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

try (ServerSocket listener = new ServerSocket(
        0, 1, InetAddress.getByName("127.0.0.1"))) {

    listener.setSoTimeout(3000);
    var executor = Executors.newSingleThreadExecutor();

    try {
        var worker = executor.submit(() -> {
            try (Socket peer = listener.accept()) {
                peer.setSoTimeout(2000);
                var lines = new java.io.BufferedReader(
                        new java.io.InputStreamReader(
                                peer.getInputStream(),
                                StandardCharsets.US_ASCII));

                String line;
                while ((line = lines.readLine()) != null
                        && !line.isEmpty()) {
                    // GET không có request body.
                }

                String response =
                        "HTTP/1.1 200 OK\r\n"
                        + "Content-Type: application/octet-stream\r\n"
                        + "Content-Length: 4096\r\n"
                        + "Connection: close\r\n"
                        + "\r\n"
                        + "HELLO";

                peer.getOutputStream().write(
                        response.getBytes(StandardCharsets.US_ASCII));
                peer.getOutputStream().flush();
                // Đóng socket ngay dù còn thiếu body.
            } catch (java.io.IOException failure) {
                throw new RuntimeException(failure);
            }
        });

        URI endpoint = URI.create(
                "http://127.0.0.1:"
                + listener.getLocalPort() + "/download");
        Path target = dir.resolve("final.bin");

        assertThrows(java.io.IOException.class,
                () -> LargeFileClient.download(
                        ClientConfig.create(), endpoint, target,
                        4096, 4096, "0".repeat(64),
                        Duration.ofSeconds(3)));

        assertFalse(Files.exists(target));
        worker.get(3, TimeUnit.SECONDS);
    } finally {
        executor.shutdownNow();
    }
}
~~~

JDK có thể báo lỗi framing/EOF ngay khi `InputStream.read` nhận ít bytes hơn Content-Length. Nếu một transport trả EOF không có exception, code vẫn phải từ chối vì **actual bytes khác expectedBytes** hoặc digest mismatch. Invariant quan trọng: không có file final bị publish, không có stream/temp bị giữ.

Các tình huống mở rộng: chunked body thiếu terminating chunk, reset trước/sau headers, 200 không Content-Length nhưng bytes vượt quota, BodyHandler bị cancel giữa stream, disk full, checksum không đúng, 206 ngoài mong đợi và 413 sớm khi upload. Với lỗi phát sinh từ OS/network, không assert exception message chính xác trên mọi JDK.

## 29. Ma trận kiểm thử bắt buộc

| ID | Tình huống | Điều phải chứng minh |
| --- | --- | --- |
| F01 | Tạo 64 MiB từng chunk | Size đúng, heap không tỷ lệ file |
| F02 | Tạo 512 MiB | Không dùng byte[] 512 MiB |
| U01 | Upload 2 MiB | HTTP 201, server bytes/hash khớp |
| U02 | Upload 512 MiB | Không OOM với heap cap đã chọn |
| U03 | Upload trả 413 | Lỗi được nhận, không tự retry vô hạn |
| U04 | Upload reset sau commit | Không khẳng định thất bại nghiệp vụ |
| U05 | Source file thay đổi | Snapshot/contract integrity |
| U06 | Multipart API | Boundary và Content-Disposition đúng |
| D01 | Download 2 MiB | SHA-256 và byte count đúng |
| D02 | Download 512 MiB | Atomic publish; memory bounded |
| D03 | HTTP 404/503 | Không ghi đè file cuối |
| D04 | Content-Length vượt quota | Reject trước/đầu transfer |
| D05 | Chunked/no Content-Length vượt quota | Reject trong vòng đọc |
| D06 | Body cắt giữa Content-Length | Không publish |
| D07 | Bytes đủ nhưng hash sai | Không publish |
| D08 | Content-Encoding ngoài identity | Từ chối theo contract lab |
| D09 | 206 ngoài mong đợi | Không append |
| D10 | Temp disk full | Lỗi rõ, cleanup |
| D11 | Atomic move không hỗ trợ | Fail closed |
| D12 | Slow drip body | Deadline/cancel owner |
| D13 | Cancel giữa body | Close InputStream, delete temp |
| M01 | 64 MiB, -Xmx96m | PASS + đo heap/RSS |
| M02 | 512 MiB, -Xmx96m | PASS + đo heap/RSS |
| M03 | 1 GiB, -Xmx96m | Kết quả thực theo môi trường |
| M04 | 8 downloads đồng thời | Bounded concurrency và queue |
| M05 | WebClient bodyToMono(byte[]) | Decoder/aggregation limit |
| M06 | WebClient DataBuffer streaming | Direct memory/leak checks |
| N01 | TCP refused/connect timeout | Không có file đích |
| N02 | TLS invalid cert | Fail closed |
| N03 | Proxy 407 | Không nhầm origin HTTP 401 |
| N04 | HTTP/2 multiplex tải lớn | Streams, p99, memory quota |
| R01 | Upload timeout sau commit | Idempotency/reconciliation |
| R02 | GET Range 206 đúng offset | Full SHA-256 khớp |
| R03 | GET Range bị 200 | Không append sai |

Các cases nhanh và deterministic nên chạy trên mỗi PR. Cases tốn disk/băng thông hoặc cần TLS/network shaping chạy trong controlled integration/soak suite, có timeout và resource quotas. Không coi một test local loopback là bằng chứng đủ để chọn throughput production.

## 30. Metrics và log để chứng minh không có memory regression

Đừng chỉ log “download thành công”. Ghi rõ giai đoạn, byte count, integrity và tài nguyên:

| Metric | Mục đích |
| --- | --- |
| `transfer_duration_seconds` | End-to-end gồm body/hash/publish |
| `transfer_bytes_total` | Bytes upload/download thực tế |
| `transfer_active` | Concurrent transfers |
| `transfer_rejected_total` | Bị từ chối do quota/concurrency |
| `transfer_integrity_failure_total` | Hash/length mismatch |
| `transfer_timeout_total` | Deadline/transport timeout |
| `transfer_partial_cleanup_total` | Temp cleanup sau lỗi |
| `jvm_memory_used_bytes` | Heap/non-heap |
| `process_resident_memory_bytes` | RSS theo process |
| `jvm_buffer_memory_used_bytes` | Direct/mapped buffers nếu expose |
| `jvm_gc_pause_seconds` | GC pause |
| `connection_pool_pending` | Pending requests nếu connector expose |
| `file_descriptor_count` | Leak socket/file handle nếu hệ điều hành hỗ trợ |

Ví dụ log cấu trúc **minh họa**, không phải kết quả chạy:

~~~json
{
  "event": "artifact_download_completed",
  "dependency": "artifact-gateway",
  "operation": "artifact.download",
  "uriTemplate": "/artifacts/{artifactId}",
  "httpStatus": 200,
  "protocol": "HTTP_1_1",
  "bytes": 536870912,
  "integrity": "verified",
  "durationMs": 61000
}
~~~

Không ghi signed URL, token, cookie, filename chưa sanitize, file body, user ID, hash của dữ liệu nhạy cảm hay trace ID vào metric labels. Metric tags dùng operation/template/status/error category có số giá trị hữu hạn; trace ID phù hợp log/tracing được phân quyền.

## 31. Quy trình thực hành và cách nộp bằng chứng

**Lượt 1 — Chọn workload.** Bắt đầu với 64 MiB, sau đó 512 MiB và tùy disk quota mới thử 1 GiB. Ghi rõ CPU, RAM/cgroup limit, JDK version, filesystem, disk free, OS, JVM options và số concurrent transfers. Đừng thay đổi quá nhiều biến trong một run.

**Lượt 2 — Xác minh dữ liệu.** Tạo file bằng `GenerateFixture`, tính SHA-256 và bytes nguồn. Upload bằng `BodyPublishers.ofFile`, kiểm ack bytes/hash do fixture tính độc lập. Download bằng `BodyHandlers.ofInputStream`, verify bytes/hash và atomic move.

**Lượt 3 — Kiểm chứng heap.** Chạy `-Xmx96m` với 64 MiB rồi 512 MiB. Thu GC log và peak heap; thêm peak RSS/NMT ở lần chạy độc lập có cùng cấu hình. Không ghi peak heap từ `HEAP_USED_AFTER` như thể đó là peak.

**Lượt 4 — Bơm lỗi.** Test HTTP 404, Content-Length sai, checksum sai, response thiếu bytes và temp publish failure. Assert file cuối cũ không bị thay đổi; temp file được dọn. Khi kiểm network failure, ghi lỗi trước/sau headers cho đúng.

**Lượt 5 — Concurrency.** Tăng từ 1 đến 2, 4, 8 transfers với limit rõ ràng. Theo dõi p95/p99, heap, RSS, FD, disk throughput và in-flight queue. Nếu RSS gần limit hoặc pending quá cao, giảm concurrency trước khi tăng timeout.

**Lượt 6 — So sánh connector.** Nếu làm phần tự chọn Spring, sử dụng `FileSystemResource` để upload và streaming `DataBuffer` hoặc RestClient `exchange` cho download. Kiểm tra codec/connection metrics, cleanup và memory tương đương. Không đánh đồng tên API “reactive” với memory bounded.

### Bảng báo cáo mẫu học viên

| Trường | Điền sau khi chạy |
| --- | --- |
| Java/OS/GC | Version chính xác |
| Workload | File 64/512/1024 MiB, protocol H1/H2 |
| Command | JVM flags, build/test command |
| File bytes | Giá trị thực, so manifest |
| File SHA-256 | Digest thực, chỉ trong kênh kiểm soát |
| Upload HTTP status | 201 hoặc error thực |
| Server received bytes/hash | Đối chiếu nguồn |
| Download status | 200 hoặc lỗi |
| Download actual bytes/hash | PASS/FAIL |
| Atomic publish | PASS/FAIL; temp cleanup |
| Xmx | 96 MiB |
| Peak heap | Đo từ sampling/JMX/GC |
| Peak RSS | Đo qua OS/container |
| Direct/native memory | NMT/memory pool khi có |
| GC/CPU/throughput | Metrics trong run |
| Test failures | Name + category + evidence |
| Conclusion | Điều gì đã chứng minh, giới hạn |

**Không tự ghi các số đẹp “PASS, 60 MiB RAM” nếu chưa đo.** Tách `observed result` khỏi `expected/acceptance criterion`.

## 32. Tình huống phân tích: heap ổn nhưng Pod bị OOMKilled

Một nhóm kỹ sư báo cáo:

~~~text
Artifact size:             1 GiB
-Xmx:                     256 MiB
JVM heap used p95:        110 MiB
Concurrent downloads:       20
Pod memory limit:           512 MiB
Pod status:               OOMKilled
Spring WebClient:         DataBuffer streaming
~~~

### Giả thuyết

Heap dưới -Xmx không chứng minh process dưới cgroup limit. Có thể có nhiều native/direct buffers, TLS/socket buffers, thread stacks, metaspace, file mappings hoặc page cache (tùy semantics cgroup). Cũng có thể WebClient giữ nhiều DataBuffers vì thiếu release, request body aggregate tại chỗ khác, hoặc sự kiện OOM xảy ra ngắn mà p95 không bắt được.

### Điều tra

1. Kiểm tra peak RSS/working set và cgroup memory events cùng timestamp.
2. Theo dõi Netty allocator/direct memory, DataBuffer retention/leak detection trong test.
3. Tính số active streams/downloads, queue size và buffers trên mỗi transfer.
4. Xem GC logs, JVM NMT (nếu bật) và heap histogram trong môi trường được phê duyệt.
5. Kiểm tra disk/filesystem caching, không coi toàn bộ page cache là “heap leak”.
6. So một transfer với 4, 8, 20 transfers ở cùng workload.
7. Chặn concurrency hoặc streaming buffer ownership đúng, giữ memory headroom.
8. Chạy canary/soak test sau mitigation; có rollback nếu RSS/latency vẫn tăng.

**Kết luận:** không nên chỉ tăng `-Xmx` lên 512 MiB. Làm vậy có thể giảm headroom cho native memory và khiến Pod OOMKill sớm hơn.

## 33. Những lỗi thường gặp trong bài

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đọc file bằng `readAllBytes` để gửi | Heap theo file size | `BodyPublishers.ofFile` |
| Tải file qua `ofByteArray` | OOM/GC churn | InputStream/ofFile temp |
| Chỉ assert HTTP 200 | Công bố file bị cắt | Byte count + trusted SHA |
| Dùng ETag làm SHA256 mặc định | Sai integrity semantics | Trusted manifest |
| Chỉ kiểm Content-Length | Server có thể trả sai bytes | Hash/semantic validation |
| Không kiểm khi Content-Length thiếu | Stream vô hạn ăn disk | Count bytes với maxBytes |
| Ghi thẳng vào file cuối | Consumer thấy file partial | Temp + verify + atomic publish |
| Quên xóa temp lỗi | Disk đầy sau vài incident | finally/retention policy |
| Không close Body InputStream | Pool/FD leak | try-with-resources |
| Đưa `fileName` từ header vào path raw | Path traversal | Validate/sanitize/allowlist |
| Set Multipart Content-Type nhưng body raw | Server parse sai | Multipart envelope đúng |
| Retry upload mutation không đối soát | Dữ liệu trùng/sai trạng thái | Idempotency/session API |
| Resume bằng Range rồi append mọi 200 | File trộn dữ liệu | 206 + Content-Range + validator |
| Dùng weak ETag để resume theo bytes | Resume sai representation | Strong validator + final digest |
| Dùng `maxInMemorySize=1GiB` | Che vấn đề aggregate | Stream và byte cap |
| `collectList()` DataBuffers | Giữ buffers lâu | Bounded sink/backpressure |
| Không release DataBuffers bị discard | Direct memory leak | Đúng ownership/cleanup |
| Đặt request timeout như total stream deadline | Slow drip vượt budget | Overall owner/cancel |
| Bật 100 downloads cùng lúc | RSS/FD/disk pressure | Bounded concurrency |
| Dùng HTTP/2 mà quên stream limits | Queue/flow control | Đo active/pending streams |
| Chỉ đo heap sau khi xong | Bỏ lỡ peak | Peak/sampling + GC |
| Coi RSS bằng heap | Bỏ sót native/file mappings | OS/cgroup + NMT |
| Tạo file 512 MiB bằng một array | Test generator OOM | 64 KiB chunk generator |
| Dùng `setLength` rồi khẳng định đã ghi 512 MiB | Sparse holes | Sinh data theo chunks |
| Chạy test trên ổ production | Disk quota/rủi ro dữ liệu | Dedicated scratch/test |
| Thấy atomic move là bảo đảm fsync | Sai crash-durability | Test durability riêng |

## 34. Checklist trước khi triển khai

- [ ] Endpoint upload/download đã được phê duyệt; URI/host không do input tùy ý quyết định.
- [ ] API nhận raw PUT hay multipart được phân biệt chính xác.
- [ ] Có max source size trước upload và quota/trusted paths.
- [ ] File nguồn ổn định hoặc có snapshot immutable.
- [ ] Client dùng BodyPublisher streaming, không allocate byte[] bằng file size.
- [ ] Download dùng body streaming, không aggregate byte[]/String.
- [ ] Có max bytes thực tế, kể cả không Content-Length.
- [ ] Có expected size/hash từ trusted manifest.
- [ ] Không dùng ETag như SHA-256 nếu không có contract rõ.
- [ ] Không tin status 200/201 làm bằng chứng toàn vẹn.
- [ ] Output được ghi temp trong cùng filesystem, verify trước publish.
- [ ] Atomic move được kiểm thử trên filesystem đích, có fail-closed policy.
- [ ] Temp được cleanup khi lỗi/timeout/cancellation và sau process crash.
- [ ] Response body, request/file streams được đóng theo ownership.
- [ ] Connect/request/overall deadline được thiết kế cho payload lớn.
- [ ] Có limit concurrent transfers, bounded pending queue và backpressure.
- [ ] Retry/resume chỉ bật khi idempotency/validators/session policy đủ.
- [ ] TLS verification, auth, proxy và redirect security đúng production.
- [ ] Không log token, signed URL, file body và file path nhạy cảm.
- [ ] Có test 404/413/429/5xx, body cut, hash mismatch, disk quota.
- [ ] Có test -Xmx nhỏ hơn file size, thu heap peak và RSS.
- [ ] Có metrics GC, direct/native, FD, disk usage và transfer bytes.
- [ ] Có canary/rollback khi integrity hoặc memory metrics xấu hơn.
- [ ] Không chạy fault injection lên production khi chưa được phê duyệt.

## 35. Rubric chấm bài

| Hạng mục | Trọng số | Điều kiện |
| --- | ---: | --- |
| Upload streaming | 15% | Gửi file đúng bytes qua BodyPublisher, không buffer toàn bộ |
| Download streaming và byte cap | 20% | Chunked copy, giới hạn thực, đóng streams |
| Toàn vẹn dữ liệu | 20% | So size + trusted SHA-256 trước publish |
| Atomic publish/cleanup | 15% | Temp file, giữ file cũ khi lỗi, xóa partial |
| Memory evidence | 15% | 512 MiB với heap cap; peak heap/RSS/GC rõ |
| Failure/security handling | 10% | 404/413/timeout/truncation, TLS/path/auth an toàn |
| Reproducibility/report | 5% | Local fixture, command, test evidence và giới hạn |
| **Tổng** | **100%** | Hoàn thành toàn diện |

**Điều kiện bắt buộc:** không được công bố file sai checksum, không lưu response chưa hoàn chỉnh thành dữ liệu hợp lệ, không xâm phạm filesystem ngoài phạm vi cho phép và không tắt TLS verification. Nếu vi phạm, bài cần sửa dù đạt nhiều điểm khác.

## 36. Câu hỏi tự kiểm tra

1. Vì sao `BodyPublishers.ofFile` có lợi hơn `Files.readAllBytes`?
2. `sendAsync` có đồng nghĩa response được stream không?
3. `BodyHandlers.ofString` có phù hợp download file nhị phân nhiều GiB không?
4. Dùng `ofInputStream` thì ai đóng stream và khi nào?
5. Vì sao phải đếm bytes thực nhận khi có Content-Length?
6. Nếu không có Content-Length, làm sao chặn file vô hạn?
7. Vì sao không dùng response HTTP 200 làm tín hiệu publish file?
8. Vì sao checksum phải tới từ trusted manifest?
9. ETag có chắc bằng SHA-256 không?
10. Vì sao file temp nên nằm cùng filesystem với file cuối?
11. Atomic move có bảo đảm durability sau mất điện không?
12. Một transfer 512 MiB dưới -Xmx96m chứng minh điều gì?
13. Vì sao peak RSS có thể lớn hơn -Xmx?
14. Heap used lúc hoàn tất có phải peak heap không?
15. Vì sao một buffer 64 KiB không đồng nghĩa process chỉ dùng 64 KiB?
16. Nếu download 8 streams đồng thời, bộ nhớ nào tăng?
17. Vì sao `maxInMemorySize` không phải trần memory của streaming WebClient?
18. Khi hủy Flux chứa Netty DataBuffers, phải lưu ý gì?
19. Vì sao đặt header multipart/form-data không đủ để upload multipart?
20. Vì sao source file phải ổn định khi gửi và hash?
21. GET Range trả 200 khi client muốn 206 thì xử lý thế nào?
22. Có thể dùng weak ETag để resume byte offset không?
23. Nếu PUT timeout sau khi server commit, có thể tự tin retry không?
24. Khi nào 413/429/503 cần xử lý khác nhau?
25. Slow-drip body có thể vượt request timeout theo cách nào?
26. Khi nào cần application-level deadline?
27. Vì sao server fixture cũng phải đọc/ghi theo stream?
28. Test `expectedBytes > maxBytes` có chứng minh response quota chưa?
29. Làm sao phát hiện native/direct memory tăng dù heap ổn?
30. Những điều kiện nào khiến bài không được publish dù các tests HTTP status pass?

**Đáp án gợi ý:** (1) Không cần cấp phát array bằng kích thước file. (2) Không; có thể vẫn aggregate. (3) Không, tăng heap và decode sai. (4) Caller, kể cả error/cancel. (5) Declared header có thể sai hoặc body bị cắt. (6) Đếm và chặn tại maxBytes trong vòng đọc. (7) Headers đến trước toàn body. (8) Server/attacker có thể tự khai hash sai. (9) Không; ETag là validator. (10) Atomic rename khả thi trong cùng filesystem. (11) Không, còn flush/fsync semantics. (12) Không cần heap tỷ lệ trực tiếp với size trong run đó. (13) Native/direct/TLS/threads/metaspace/OS. (14) Không. (15) Runtime còn nhiều allocations. (16) Buffers, sockets/streams, file handles, queues. (17) Chủ yếu giới hạn codec aggregation. (18) Release/drop/cancel/backpressure theo connector contract. (19) Body còn cần boundary/part headers. (20) Không bảo đảm digest của bytes thực gửi nếu file đổi. (21) Restart từ 0, không append. (22) Không an toàn cho byte-perfect resume. (23) Không nếu không có idempotency/session/reconciliation. (24) 413 là payload quá lớn, 429 throttling, 503 unavailable; deadline/retry khác. (25) Stream được consume sau send headers. (26) Để chặn tổng thời gian truyền/verify/rename. (27) Nếu server đọc cả file vào heap, bài test OOM dù client đúng. (28) Chưa; chỉ là preflight validation. (29) RSS/cgroup/NMT/direct buffers, time series. (30) Integrity failure, path/secret leak, incomplete cleanup, thiếu giới hạn memory/deadline.

## 37. Tài liệu tham khảo

- [Oracle JDK 17 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): ofFile, ofInputStream, concat và upload body.
- [Oracle JDK 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofInputStream, ofFile, discarding và response lifecycle.
- [Oracle JDK 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): synchronous/asynchronous calls, timeout, proxy và HTTP version.
- [Oracle JDK 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): stream/file creation, temp, atomic move và cleanup.
- [Oracle JDK 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 cập nhật theo chunk.
- [Oracle JDK 17 — MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): theo dõi heap/non-heap.
- [Oracle JDK 17 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): peak usage theo pool.
- [Oracle JDK 17 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/17/vm/native-memory-tracking.html): NMT và giới hạn đo native memory.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive response body, error handling và codec config.
- [Spring Framework — DataBufferUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): streaming writes và buffer ownership.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient và exchange.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection provider, HTTP/2, transport metrics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, Range, validators.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing, Content-Length và chunked.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, flow control và DATA frames.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): content validation, file names, storage and quotas.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): kiểm soát outbound destinations.

**Ghi nhớ:** Upload/download file lớn đúng nghĩa là **stream từng chunk, không aggregate toàn file**, giới hạn bytes/concurrency/deadline, xác minh số bytes và SHA-256 từ manifest đáng tin, đóng streams và chỉ publish file sau validation. `-Xmx` giới hạn heap nhưng không phải RSS; cần đo peak heap, native/direct memory, GC, số kết nối và disk quota để kết luận. HTTP 200/201, Content-Length hoặc một ETag riêng lẻ **không thể thay thế kiểm chứng toàn vẹn và cleanup khi lỗi**.











