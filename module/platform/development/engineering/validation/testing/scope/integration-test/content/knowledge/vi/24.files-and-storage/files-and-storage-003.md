# Tệp lớn, stream và đóng tài nguyên sau xử lý

> **Chương:** Tệp và lưu trữ  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Một API nhận một tệp 5 MB có thể hoạt động rất tốt trên máy lập trình viên nhưng thất bại khi nhận 5 GB: JVM hết heap, đĩa tạm bị đầy, request vượt thời gian cho phép hoặc tiến trình giữ hàng trăm file descriptors vì không đóng stream sau lỗi. Ngay cả khi upload trả HTTP 201, tệp có thể bị ghi thiếu, metadata đã commit trong khi object chưa tồn tại, hay tệp đã lưu xong nhưng PostgreSQL transaction rollback để lại dữ liệu mồ côi.

Điều cốt lõi khi kiểm thử tích hợp tệp lớn là **kiểm tra đường đi của byte và vòng đời của từng tài nguyên thật**: request body, servlet multipart parser, Java `InputStream`/`OutputStream`, tệp tạm, filesystem hoặc object storage, database metadata, HTTP response và worker xử lý nền. Một unit test mock `MultipartFile` không thể chứng minh toàn bộ đường này an toàn.

Bài này dùng Spring Boot MVC, JUnit 5, Spring TestContext, Java NIO, PostgreSQL và object storage giao thức S3 để chỉ ra cách thiết kế kiểm thử có sức phân biệt: không đọc cả file vào RAM, không đóng resource quá sớm, không làm rò resource khi client hủy request, và không gọi một lần ghi object + một lần ghi DB là một distributed transaction.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả rõ **nguồn dữ liệu – bộ đệm – đích lưu trữ – metadata – response** của upload/download.
2. Phân biệt truyền theo từng khối, buffering trong servlet/container/SDK, streaming end-to-end và multipart upload S3.
3. Dùng Java `InputStream`, `OutputStream`, `Files.copy`, `DigestInputStream` và `try-with-resources` đúng vai trò sở hữu.
4. Xây endpoint Spring MVC upload qua `MultipartFile`, download qua `StreamingResponseBody` mà không giữ cả file trong heap.
5. Kiểm soát giới hạn kích thước, checksum, file naming, content type, path traversal, quota, timeout và xử lý request bị cắt.
6. Thiết kế ghi file tạm, publish bằng rename có điều kiện và cleanup partial files; hiểu giới hạn atomicity giữa PostgreSQL và filesystem/S3.
7. Viết JUnit/Testcontainers tests kiểm tra byte-level integrity, resource close khi thành công/lỗi, stream lớn với bộ nhớ hữu hạn và tương tác object storage thật.
8. Tách các failure scenarios: hết dung lượng, lỗi giữa stream, network reset, metadata commit fail, retry, concurrent download/delete và eventual visibility.
9. Quan sát open file handles, connection pool, thời gian tới byte đầu tiên, tốc độ truyền, checksum và orphan objects trong CI.
10. Ghi rõ những gì `MockMvc`, một filesystem temp test, HTTP socket thật, PostgreSQL Testcontainers hoặc S3-compatible container **có/không chứng minh**.

## 1. Bối cảnh: dịch vụ lưu tài liệu có metadata trong PostgreSQL

Giả sử dịch vụ tài liệu có hai API:

- `POST /api/documents` nhận một file từ người dùng thuộc tenant; trả `201 Created` với `documentId`, `size` và `sha256` khi file đã được lưu và metadata có thể tra cứu.
- `GET /api/documents/{id}/content` trả lại bytes theo quyền truy cập, không tải cả nội dung vào heap.

Hai loại storage được hỗ trợ: local filesystem dành cho một số môi trường nội bộ và S3-compatible object storage dành cho triển khai nhiều instances.

```mermaid
flowchart LR
    U["Client gửi multipart / tải file"] --> H["Spring MVC / Servlet container"]
    H --> C["DocumentController"]
    C --> S["DocumentService"]
    S --> T["Streaming storage adapter"]
    T --> L[("Filesystem / S3 object store")]
    S --> DB[("PostgreSQL metadata")]
    DB -.-> O["Outbox: DocumentReady"]
    O -.-> K[("Kafka / scanner worker")]
```

Các trạng thái quan trọng:

| Mốc | Đã có gì? | Điều **chưa** được suy ra |
|---|---|---|
| Request upload đến server | Byte bắt đầu đi vào web server | File đã parse, đã lưu hay đã kiểm tra chưa |
| Servlet nhận xong multipart | Multipart part có thể ở RAM/đĩa tạm | Object storage đã được ghi chưa |
| Storage copy hoàn tất | Bytes đã được ghi tới storage API | Metadata DB đã commit chưa; disk durability/replication chưa chắc |
| Metadata trạng thái READY đã commit | Có bản ghi công bố object có thể đọc theo contract | Scanner, Kafka consumer hoặc CDN đã xử lý chưa |
| Download HTTP 200 bắt đầu | Server đã gửi status/headers | Client đã nhận đủ bytes hay chưa |
| Downloader đọc hết stream | Client có byte count/checksum hợp lệ | Mọi downstream use đã hoàn tất, chưa chắc |

**Một assertion `status=201` không chứng minh dữ liệu đúng; một assertion `status=200` cũng không chứng minh response body đã truyền hết.** Integration test phải kiểm tra độ dài, checksum hoặc bytes, committed metadata và cleanup.

## 2. Điều gì khiến “file lớn” khác file nhỏ?

Giả sử N concurrent uploads, mỗi file kích thước S. Nếu ứng dụng dùng `multipartFile.getBytes()` hoặc `inputStream.readAllBytes()`, ít nhất một bản sao nội dung có thể được giữ trong heap cho mỗi request. Kích thước tạm tối thiểu xấp xỉ `N × S`, chưa tính container buffering, serialization và GC overhead.

| Cách triển khai | 20 requests × file 200 MB | Rủi ro |
|---|---:|---|
| Đọc toàn bộ vào `byte[]` | Có thể cần nhiều GB heap chỉ cho byte arrays | `OutOfMemoryError`/GC pause |
| Buffer mỗi request 64 KiB | Khoảng 1,25 MiB Java application copy buffers | Vẫn cần giới hạn concurrent requests và parser temp disk |
| Servlet multipart spooling | Có thể cần nhiều GB **đĩa tạm** | `No space left on device` |
| S3 SDK multipart có nhiều parts đồng thời | RAM và network buffers theo part size/concurrency | Pool/SDK buffering nếu cấu hình sai |

Số trong bảng chỉ minh họa tính toán. “Stream bằng bộ đệm nhỏ” **không đồng nghĩa toàn bộ pipeline dùng đúng 64 KiB**: reverse proxy, servlet multipart parser, TLS client, SDK và hệ điều hành còn có các buffer riêng.

### Các dạng streaming cần phân biệt

- **Ứng dụng copy theo khối:** Java không giữ toàn file trong heap, ví dụ `InputStream.transferTo(OutputStream)` hoặc buffer 64 KiB.
- **Inbound HTTP streaming:** byte được xử lý khi đang tới, không đợi multipart parser spool toàn part. `MultipartFile` của Spring MVC **không đảm bảo** streaming end-to-end ở mức HTTP request; servlet container có thể parse/spool trước khi controller được gọi.
- **Outbound HTTP streaming:** server ghi body theo nhiều chunks thay vì tạo `byte[]` toàn phần.
- **Object storage multipart upload:** chia object thành các parts do protocol storage quản lý, phù hợp object rất lớn, retry từng part và biết trạng thái hoàn tất.
- **Reactive streaming:** dữ liệu chảy theo demand/backpressure qua `Flux<DataBuffer>`; phải xử lý release/ownership đúng, không chỉ đổi từ servlet sang reactive rồi nghĩ không còn leaks.

Muốn phát biểu “stream end-to-end” phải xác minh từng tầng và cấu hình proxy/container/SDK, không dựa vào tên method `stream()`.

## 3. Bản đồ tài nguyên: ai tạo, ai đóng?

Một upload/download có thể mở nhiều tài nguyên:

| Resource | Thường được tạo bởi | Ai chịu trách nhiệm đóng/giải phóng? |
|---|---|---|
| HTTP request body socket | Servlet container / HTTP framework | Framework quản lý socket; app không tự đóng request socket tùy ý |
| `MultipartFile.getInputStream()` | Multipart implementation / service gọi getter | Code mở stream phải đóng; container quản lý temp part theo request lifecycle |
| Local `Files.newOutputStream(temp)` | Storage adapter | Adapter dùng `try-with-resources` để đóng cả success và error |
| `Files.newInputStream(path)` cho download | Storage adapter / callback | Người mở stream phải đóng sau khi copy xong |
| S3 `ResponseInputStream<GetObjectResponse>` | AWS S3 SDK | Caller phải close/abort theo SDK và HTTP transport semantics |
| S3 upload HTTP request body | Client SDK + cung cấp input stream | Ranh giới sở hữu cần ghi rõ; adapter thường mở và đóng stream mà nó nhận ownership |
| JDBC connection/transaction | Spring transaction manager/data source | Spring quản lý trong transaction; không giữ connection xuyên stream download |
| `StreamingResponseBody` output stream | Servlet response | Container sở hữu; callback **không nên đóng** output stream của container |
| Temp upload file | Multipart container hoặc application | Container cleanup part; application cleanup temp files **tự tạo** |
| WebFlux `DataBuffer` | Netty/Spring buffer factory | Tuân thủ reference-count/release/cancel semantics |

Nguyên tắc sở hữu dễ nhớ: **đối tượng tạo stream hoặc nhận quyền sở hữu rõ ràng phải bảo đảm close trong mọi nhánh**. Không coi `flush()` là `close()`; `flush()` chỉ yêu cầu đẩy dữ liệu đang buffer, không trả socket/file descriptor và không đảm bảo fsync.

### Anti-pattern: download trả stream đã bị đóng

```java
// SAI: stream bị close trước khi framework đọc HTTP body.
InputStreamResource broken() throws IOException {
    try (InputStream in = Files.newInputStream(filePath)) {
        return new InputStreamResource(in);
    } // resource giữ tham chiếu tới stream đã đóng
}
```

Đúng phải chọn abstraction có vòng đời phù hợp, ví dụ trả `PathResource` để framework mở/đóng theo kỳ xử lý, hoặc mở `InputStream` **bên trong callback `StreamingResponseBody`** và đóng khi callback hoàn tất (xem mục 9). Không mở file ở controller request thread rồi quên rằng response có thể được ghi bởi một async thread.

## 4. `try-with-resources` là cơ chế cơ bản nhưng cần đặt đúng chỗ

```java
try (InputStream source = Files.newInputStream(sourcePath);
     OutputStream target = Files.newOutputStream(tempPath)) {
    byte[] buffer = new byte[64 * 1024];
    int read;
    while ((read = source.read(buffer)) != -1) {
        if (read == 0) continue;
        target.write(buffer, 0, read);
    }
    target.flush();
} // target và source được đóng dù write/read ném IOException
```

**Đúng:** hai streams mở trong cùng scope, đóng theo thứ tự ngược. Nếu `write` thất bại thì `close` vẫn được gọi; ngoại lệ phát sinh lúc close thường được Java đính kèm vào `getSuppressed()`.

**Chưa đủ:** `try-with-resources` không tự xóa tệp tạm đã ghi dở. Với failure giữa copy, cần `finally`/compensation để cleanup path tạm mà application đã tạo. Nó cũng không giải quyết side effect đã commit ở PostgreSQL hoặc S3.

### `InputStream.transferTo` có nên dùng?

```java
try (InputStream in = Files.newInputStream(sourcePath);
     OutputStream out = Files.newOutputStream(targetPath)) {
    long copied = in.transferTo(out); // Java 9+
}
```

`transferTo` thường copy theo khối và không yêu cầu ứng dụng tạo `byte[]` toàn file. Nhưng:

- Không tự tính checksum hoặc enforce custom max-bytes trong quá trình copy.
- Không tự đóng `in`/`out` (scope `try` làm việc đó).
- Không khẳng định zero-copy; implementation có thể dùng buffer/copy ở tầng runtime.
- Nếu target lỗi sau một phần, target có thể chứa **partial file**.

Khi cần vừa tính checksum vừa áp quota vừa ghi tiến độ, viết vòng lặp `read/write` có giới hạn rõ ràng hoặc dùng stream wrapper thích hợp.

## 5. Kiến trúc upload/download: storage key không phải tên file người dùng

Client có thể tải lên tên như `../../secrets.txt`, `CON`, tên có ký tự điều khiển, Unicode bất thường hoặc cùng tên với file của tenant khác. Không dùng trực tiếp `MultipartFile.getOriginalFilename()` làm đường dẫn lưu.

Thiết kế tốt tách:

- **Storage key** do server sinh, ví dụ `tenant-a/6d2e.../blob` hoặc một UUID độc lập.
- **Display filename** để hiển thị/tạo `Content-Disposition`, được chuẩn hóa và encode đúng; không dùng để quyết định path.
- **Document ID** public để tra metadata/authorization; không bắt người dùng đoán storage key.
- **SHA-256 + byte size** dùng kiểm tra integrity và hỗ trợ audit/dedup theo domain.
- **Content type** do policy xác định hoặc xác minh; không tin hoàn toàn `MultipartFile.getContentType()`.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant S as UploadService
    participant FS as Storage adapter
    participant DB as PostgreSQL
    U->>S: POST /documents multipart file
    S->>DB: Tạo PENDING intent / metadata
    S->>FS: Copy stream tới temp object, checksum + size
    FS-->>S: Stored key + digest + length
    S->>DB: Đổi trạng thái READY khi thỏa điều kiện
    DB-->>S: COMMIT metadata
    S-->>U: 201 documentId, size, sha256
    Note over S,FS: Failure giữa các bước cần cleanup/reconciliation
```

Một `POST` trả 201 nên gắn với một **định nghĩa nhất quán**: người dùng đọc được tệp ngay, hay trạng thái `PROCESSING` đến khi virus scan hoàn tất? Nếu scan bất đồng bộ là bắt buộc trước public download, không nên trả READY sớm; cần trạng thái `PENDING_SCAN`, `READY` hoặc `REJECTED` và test theo contract.

## 6. Mối quan hệ giữa kích thước, checksum, thời gian và memory

Khi đọc stream, phải đo số bytes **thực tế đã đọc**, không chỉ tin `Content-Length` do client khai báo:

```text
expectedLength = Content-Length hoặc multipart metadata (có thể thiếu/sai)
actualLength   = tổng số bytes đọc trong vòng lặp
maxAllowed     = hạn mức theo policy tenant/file

Accept khi:
  actualLength > 0 (nếu domain không cho file rỗng)
  actualLength <= maxAllowed
  expectedLength hợp lệ/khớp nếu protocol yêu cầu
  SHA-256(actual bytes) khớp checksum client nếu client khai và được yêu cầu
  tất cả kiểm tra bảo mật/scanner theo contract đạt
```

Nếu `actualLength` vượt quota giữa stream, **dừng**, đóng tài nguyên và xóa tệp tạm. Không tiếp tục đọc cả 10 GB chỉ để kết luận vi phạm max file size 100 MB.

### Integrity khác identity và dedup

SHA-256 cho biết hai byte streams có cùng digest với xác suất đụng độ cực thấp trong mô hình bảo mật phù hợp, nhưng **không xác thực người gửi** và không tự quyết định hai uploads có cùng quyền/trạng thái. Nếu dedup theo content hash, vẫn cần bảo vệ tenant isolation, ACL, metadata ownership và các chính sách dữ liệu nhạy cảm; dùng hash làm một phần storage design không thay kiểm tra authorization.

### ETag không luôn là SHA-256

Đối với S3-compatible object storage, `ETag` có thể phản ánh checksum hoặc cấu trúc multipart/encryption/implementation; **không mặc định ETag = MD5 hay SHA-256 của file**. Nếu cần end-to-end integrity, tính và lưu SHA-256 ở ứng dụng hoặc dùng checksum APIs có semantics xác định theo provider.

## 7. Spring MVC multipart: hiểu parser và giới hạn trước controller

Spring MVC dùng Servlet multipart handling, có thể chứa part trong RAM hoặc spool vào đĩa tạm tùy container, threshold và resolver. Controller nhận `MultipartFile` **không chứng minh request body đã được xử lý streaming từ mạng tới storage**.

Ví dụ cấu hình dành cho service:

```properties
spring.servlet.multipart.enabled=true
spring.servlet.multipart.max-file-size=256MB
spring.servlet.multipart.max-request-size=270MB
spring.servlet.multipart.file-size-threshold=0B
spring.servlet.multipart.location=/var/app/upload-tmp
spring.mvc.async.request-timeout=120s
```

Các giá trị chỉ là ví dụ, không phải SLO chung. `file-size-threshold=0B` thường khiến parser ưu tiên đĩa temp, nhưng hành vi chính xác và cleanup phụ thuộc servlet container/config. `location` phải tồn tại, đủ quyền, quota và dung lượng; Kubernetes ephemeral storage hoặc `/tmp` có thể bị giới hạn thấp hơn bạn nghĩ.

### Giới hạn ở nhiều tầng

| Tầng | Giới hạn nên xem | Nếu chỉ cấu hình tầng sau |
|---|---|---|
| CDN/ingress/reverse proxy | Body size, upload timeout, request buffering | Request có thể bị chặn trước ứng dụng |
| Servlet multipart parser | `max-file-size`, `max-request-size`, temp directory | Controller không được gọi nếu parse fail |
| Application streaming | Per-tenant quota, actual bytes, MIME/content policy | Tin sai vào client-supplied length |
| Storage adapter | Disk capacity, S3 part/object limits, request timeout | Upload giữa chừng có thể để partial state |
| Database | Row quota, state transitions, transaction timeout | Object đã tồn tại nhưng metadata lỗi |
| Background scanner/worker | Time budget, result, retry policy | File được public quá sớm hoặc stuck forever |

Test với `MockMvc.multipart(...)` kiểm tra controller mapping/validation nhưng **không mô phỏng đầy đủ** HTTP request body, socket disconnect hoặc servlet container spooling. Muốn kiểm tra giới hạn từ inbound HTTP thật, dùng `@SpringBootTest(RANDOM_PORT)` và HTTP client thực.

## 8. Java NIO storage adapter: ghi tuần tự, checksum và xóa partial file

Một storage adapter nên nhận stream và metadata cần thiết, tạo **storage key nội bộ**, kiểm tra giới hạn khi copy, trả kích thước/hash. Hợp đồng sở hữu ở ví dụ này là: **`save` nhận quyền sở hữu và sẽ đóng `InputStream` được truyền vào**, kể cả khi lỗi. Các tầng gọi không đóng lại stream một cách chủ quan ở thread khác.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;
import java.util.UUID;

public final class LocalBlobStore {
    public record StoredBlob(
        String key, long size, String sha256
    ) {}

    private final Path root;

    public LocalBlobStore(Path root) throws IOException {
        this.root = root.toAbsolutePath().normalize();
        Files.createDirectories(this.root);
    }

    public StoredBlob save(InputStream source, long maxBytes)
            throws IOException {
        Objects.requireNonNull(source, "source");
        String key = UUID.randomUUID() + ".blob";
        Path destination = root.resolve(key);
        Path temporary = null;
        boolean published = false;

        try (source) {
            if (maxBytes < 0) {
                throw new IllegalArgumentException("maxBytes < 0");
            }
            temporary = Files.createTempFile(
                root, ".upload-", ".part");
            MessageDigest sha256 = sha256();
            long copied = 0;
            byte[] buffer = new byte[64 * 1024];

            try (OutputStream target = Files.newOutputStream(
                     temporary,
                     StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {

                int n;
                while ((n = source.read(buffer)) != -1) {
                    if (n == 0) continue;
                    if (n > maxBytes - copied) {
                        throw new FileTooLargeException(
                            "File exceeds quota: " + maxBytes);
                    }
                    target.write(buffer, 0, n);
                    sha256.update(buffer, 0, n);
                    copied += n;
                }
                target.flush();
            }

            // Chính sách ở ví dụ: cần atomic rename trong cùng FS.
            // Không tự fallback thành non-atomic copy khi unsupported.
            Files.move(temporary, destination,
                StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return new StoredBlob(
                key, copied,
                HexFormat.of().formatHex(sha256.digest()));
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException(
                "Storage does not support atomic publication", e);
        } finally {
            if (!published && temporary != null) {
                Files.deleteIfExists(temporary);
            }
        }
    }

    public InputStream open(String key) throws IOException {
        // Key luôn phải đến từ metadata tin cậy, không phải path client.
        if (!key.matches("[a-fA-F0-9-]{36}\\.blob")) {
            throw new IllegalArgumentException("Invalid storage key");
        }
        return Files.newInputStream(
            root.resolve(key), StandardOpenOption.READ);
    }

    public void delete(String key) throws IOException {
        if (!key.matches("[a-fA-F0-9-]{36}\\.blob")) {
            throw new IllegalArgumentException("Invalid storage key");
        }
        Files.deleteIfExists(root.resolve(key));
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "JRE lacks SHA-256", ex);
        }
    }

    public static final class FileTooLargeException
            extends IOException {
        public FileTooLargeException(String message) {
            super(message);
        }
    }
}
```

### Phân tích từng ranh giới của ví dụ

1. `Files.createTempFile(root, ...)` tạo tệp tạm trong **cùng thư mục** với destination, giúp `ATOMIC_MOVE` có cơ hội được hỗ trợ. Nếu target nằm ở mount/volume khác, rename nguyên tử thường không khả thi.
2. Mỗi request có **một buffer 64 KiB** và một `MessageDigest`; không có `byte[]` chứa toàn bộ tệp.
3. Kiểm tra `n > maxBytes - copied` trước khi cộng để tránh vượt hạn mức và integer overflow trong điều kiện `copied ≤ maxBytes`.
4. `try (source)` bọc cả bước tạo temp file, bảo đảm input được đóng ngay cả khi cấp phát temp thất bại; `try (target)` đóng output khi `read`/`write`/`flush` ném exception.
5. `finally` xóa tệp tạm nếu publish chưa xong. Không xóa destination sau `ATOMIC_MOVE` thành công vì API caller cần bản đã lưu.
6. `open/delete` kiểm tra storage key sinh từ server. **Authorization không nằm ở storage adapter này**; service phải xác minh user/tenant qua database trước khi lấy key.
7. Tệp được publish sau khi output stream đã đóng; không để downloader đọc tệp tạm giữa chừng.

### Hai giới hạn cần xử lý ở production

**Độ bền vật lý:** Close + atomic rename không đồng nghĩa bytes đã được `fsync` ra ổ đĩa và survive power loss. Nếu durability/fsync là yêu cầu, cần thiết kế `FileChannel.force(...)` cho nội dung và xử lý directory metadata/durability theo hệ điều hành/filesystem, cộng với fault recovery test thích hợp. Mục tiêu của ví dụ là **không công bố partial file trong điều kiện chạy bình thường**, không phải bảo đảm chống mất điện tuyệt đối.

**Bảo mật filesystem:** Đường dẫn root phải là vùng ứng dụng kiểm soát, permissions hạn chế, không bị tiến trình/người dùng không tin cậy thay bằng symlink, không tự động follow symlink nguy hiểm. Chỉ sinh UUID key đã giảm nhiều nguy cơ path traversal, nhưng đối thủ có quyền ghi trực tiếp trong storage directory vẫn có thể tạo symlink race. Với threat model như vậy, cần hardening filesystem/secure directory APIs hoặc storage service cô lập; test `../` đơn thuần chưa chứng minh chống symlink attack.

### Phân biệt “tệp đã ghi xong” với “đã trả 201”

`save(...)` chỉ trả một `StoredBlob` sau khi publish file. Nhưng nếu bước tiếp theo là `INSERT documents` rồi DB transaction commit thất bại, final file sẽ tồn tại mà **không có metadata READY**. Phần consistency ở mục 11 xử lý bằng state/reconciliation, không gói lệnh `Files.move` bên trong `@Transactional` rồi coi hai tài nguyên atomic.

## 9. Spring MVC download: mở stream bên trong `StreamingResponseBody`

Giả sử metadata đã được load và đã kiểm tra tenant/owner trước khi tạo response. Tệp có `storedBlob.key()` là storage key nội bộ; `displayName` được xử lý an toàn và length thực từ metadata có thể được xác thực với storage.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

public ResponseEntity<StreamingResponseBody> streamDownload(
        String storageKey, String safeDisplayName,
        long verifiedLength) {

    StreamingResponseBody body = output -> {
        // Stream mở trong async task, không mở trước khi return.
        try (InputStream source = localBlobStore.open(storageKey)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = source.read(buffer)) != -1) {
                if (n > 0) {
                    output.write(buffer, 0, n);
                }
            }
            output.flush();
        }
        // Không close output: servlet container sở hữu response.
    };

    ContentDisposition disposition = ContentDisposition
        .attachment()
        .filename(safeDisplayName, StandardCharsets.UTF_8)
        .build();

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .contentLength(verifiedLength)
        .header(HttpHeaders.CONTENT_DISPOSITION,
            disposition.toString())
        .body(body);
}
```

Đây là **method minh họa bên trong controller/service adapter**, chưa phải Java class hoàn chỉnh. Nó giả định `localBlobStore` được inject, `storageKey` đến từ metadata đã kiểm tra quyền, `verifiedLength` là kích thước lưu trữ đáng tin và `safeDisplayName` đã loại các ký tự không hợp lệ. Không lấy tệp tùy ý từ request path và không phát tệp chưa qua scan/READY policy.

### Vì sao phải mở stream trong callback?

`StreamingResponseBody` xử lý body **bất đồng bộ** trong thread do Spring MVC TaskExecutor quản lý. Nếu controller tạo `InputStream` từ `@Transactional` service rồi đóng transaction/request scope trước khi async chạy, có thể gặp resource đã đóng, transaction hết hiệu lực hoặc connection leak. Load quyền/metadata đủ ở request thread, sau đó mở storage stream **tại thời điểm bắt đầu ghi body**.

### Không nên giữ JDBC transaction xuyên toàn bộ download

Một file 2 GiB được khách hàng tải chậm có thể cần phút/giờ. Nếu bạn giữ `@Transactional` và JDBC connection trong thời gian này, sẽ chiếm connection pool, giữ lock/snapshot và làm hệ thống lỗi khi nhiều tải xuống. Hãy xác thực metadata trước, dùng object version/immutable key để tránh object bị thay đổi giữa chừng, rồi stream bằng storage adapter. Nếu nội dung có thể bị xóa giữa lúc tải, cần policy consistency/reference/retention rõ.

### Khi nào set `Content-Length`?

Chỉ set `verifiedLength` nếu storage object được kỳ vọng có **đúng** số bytes đó. Nếu stream kết thúc sớm vì file hỏng, client có thể gặp `Content-Length` mismatch. Đối với body chưa biết length, có thể để framework dùng chunked transfer/HTTP/2 semantics; không bịa length chỉ để download progress hiển thị đẹp.

Đặt `Content-Disposition: attachment` giúp tránh browser inline-render một số loại nội dung nguy hiểm; nhưng vẫn cần content sniffing policy, `X-Content-Type-Options: nosniff` khi thích hợp, và scan/authorization. Không tin file extension để đánh giá file là an toàn.

## 10. Upload controller: không gọi `MultipartFile.getBytes()`

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

record UploadResult(
    UUID documentId, long size, String sha256
) {}

@RestController
@RequestMapping("/api/documents")
class DocumentUploadController {
    private final DocumentApplicationService service;

    DocumentUploadController(DocumentApplicationService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    UploadResult upload(
            @RequestPart("file") MultipartFile file)
            throws IOException {
        if (file.isEmpty()) {
            throw new IllegalArgumentException("Empty file");
        }
        return service.storeMultipart(file);
    }
}
```

`DocumentApplicationService` là lớp phối hợp auth/quota/metadata/storage được mô tả ở mục 11; ví dụ này cố ý không đưa `getBytes()` vào controller. Service mở `file.getInputStream()` và chuyển ownership cho storage adapter để copy theo khối.

**Phạm vi của `MultipartFile`:** Với Spring MVC servlet parser, API `getInputStream()` có thể đọc từ tệp tạm/byte buffer mà container đã tạo **sau khi nhận part**. Điều này vẫn giảm heap peak tại service, nhưng không tự bảo đảm rằng proxy/container không phải giữ toàn request. Muốn true request streaming ở các file cực lớn, đánh giá riêng raw request body upload, streaming multipart parser, resumable multipart protocol hoặc direct-to-object-storage upload theo policy.

### Cấu hình lỗi kích thước upload

`MaxUploadSizeExceededException` có thể xảy ra khi servlet parse multipart, tức **trước khi controller method chạy**. Dùng `@ControllerAdvice`/error handling ở lớp web phù hợp để trả HTTP `413 Payload Too Large`, nhưng test phải gửi request qua HTTP thật và xác nhận:

- Parser trả mã lỗi đúng; không tạo document row READY.
- Không có tệp tạm do application tạo còn sót.
- Container temp part được dọn sau request hoàn tất theo lifecycle thực tế.
- Khi client cắt upload giữa chừng, tệp tạm và transaction state không bị để lại mãi.

Nếu reverse proxy chặn trước ứng dụng, response 413 có thể do proxy tạo; cần test đúng tầng khi muốn chứng minh behavior của controller.

## 11. PostgreSQL metadata + filesystem/S3: không có transaction nguyên tử mặc định

Một model trạng thái ví dụ:

```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    storage_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING', 'PENDING_SCAN', 'READY',
            'FAILED', 'DELETING'
        )),
    size_bytes BIGINT,
    sha256 CHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_documents_status_created
    ON documents(status, created_at);
```

### Một quy trình ứng dụng có thể phục hồi

1. **Authorize** người dùng/tenant và kiểm quota trước khi tiêu tốn storage.
2. Transaction DB-A tạo document `PENDING` với `documentId` và storage key dự kiến. **Commit DB-A** để worker/reconciler nhìn thấy công việc.
3. Stream input tới tệp tạm hoặc object key chưa public; tính kích thước/checksum.
4. Khi storage xác nhận hoàn tất theo API và validation cần thiết đạt, transaction DB-B cập nhật `PENDING_SCAN` hoặc `READY` cùng hash/size. **Commit DB-B**.
5. Nếu bước 3 lỗi, cleanup partial object và ghi `FAILED`/retryable status. Nếu bước 4 lỗi sau khi file đã lưu, cần **compensating delete hoặc reconciler**, vì file không thể rollback cùng DB.
6. Có scanner bất đồng bộ thì chỉ chuyển READY khi scanner verdict đạt; Kafka event có thể được ghi vào transactional outbox cùng DB update READY.

```mermaid
stateDiagram-v2
    [*] --> PENDING: DB reserve
    PENDING --> PENDING_SCAN: storage complete
    PENDING --> READY: allowed without scan
    PENDING_SCAN --> READY: scanner accepted
    PENDING --> FAILED: upload error
    PENDING_SCAN --> FAILED: scan/retry exhausted
    READY --> DELETING: delete requested
    DELETING --> [*]: storage delete and metadata finalized
    FAILED --> [*]: cleanup policy
```

### Các điểm crash cần đối chiếu

| Crash/failure | Database | Storage | Rủi ro | Recovery |
|---|---|---|---|---|
| Trước DB-A commit | Chưa có row | Chưa có file | Không có | Request retry |
| Sau PENDING commit, trước storage write | PENDING | Không có object | Intent mắc kẹt | Timeout/reconciler → FAILED |
| Giữa stream | PENDING | Partial temp hoặc multipart parts | Rò tài nguyên/quota | Cleanup + abort multipart |
| Storage complete, trước DB-B commit | PENDING | Object đầy đủ | Orphan object | Reconciler dựa vào key/hash, finalize hoặc delete |
| DB-B fail khi file đã hoàn tất | PENDING hoặc rollback | Object đầy đủ | Không có metadata READY | Compensating delete/retry/reconcile |
| READY commit, trước outbox publish | READY + outbox row nếu đúng thiết kế | Object đầy đủ | Event chưa tới worker | Outbox publisher retry |
| Client mất response sau READY commit | READY | Object đầy đủ | Client retry upload tạo object trùng | Idempotency key cho HTTP command |
| Delete DB trước, storage delete fail | Không còn metadata | Object vẫn còn | Orphan và khó truy vết | DELETING state, retry |

**Không đặt `@Transactional` lên method copy 5 GB với hy vọng file và DB tự commit nguyên tử.** DB transaction có thể giữ connection/locks trong nhiều phút, còn filesystem/S3 không tham gia transaction manager PostgreSQL. Cần state machine và quy trình bù trừ/reconciliation có thể kiểm chứng.

### Idempotency của HTTP upload khác checksum dedup

Nếu client mất kết nối **sau khi backend đã commit READY**, nó có thể gửi lại cùng tệp. Hãy dùng `Idempotency-Key` hoặc upload session ID có semantics do server định nghĩa, lưu trong DB với unique constraint theo tenant/operation để trả về kết quả cũ khi retry hợp lệ. SHA-256 giống nhau **không tự chứng minh** hai uploads có cùng mục đích hoặc cùng chủ sở hữu.

### State của scanner/outbox

Nếu hệ thống yêu cầu antivirus scan, sau storage write có thể để `PENDING_SCAN`, worker đọc object bằng stream, ghi verdict vào DB, rồi chuyển READY. Trường hợp scanner fail/network timeout phải có retry/dead-letter policy. Một integration test chỉ nhận HTTP 202 và thấy row `PENDING_SCAN` **không chứng minh** file đã được quét hoặc đủ an toàn để tải xuống.

## 12. Cleanup tệp tạm: cả exception lẫn hủy request

`finally` là bước cần thiết nhưng không phải mọi failure sẽ chạy Java cleanup:

| Failure | Có thể chạy `finally`? | Cần thêm gì? |
|---|---|---|
| `IOException` trong copy | Thường có, stack unwind | Delete temp, rollback/FAILED marker |
| Validate checksum sai | Có nếu ném exception | Không publish file, cleanup |
| Timeout/exception của storage SDK | Thường có | Close/abort SDK response/request, retry giới hạn |
| Client HTTP disconnect | Có thể báo exception khi read/write | Cleanup tệp tạm/partial DB status |
| Container process bị kill/OOM | **Không đảm bảo** | Startup/periodic orphan scan, TTL, disk quota |
| Host crash/mất điện | **Không** | Durable metadata, recovery logic sau restart |
| S3 multipart upload bỏ dở | Không tự xóa mọi uploaded parts | `AbortMultipartUpload`/lifecycle rule, multipart audit |

Một job reconciliation nên xác định các `PENDING` quá hạn, temp files quá tuổi, object có key theo upload session nhưng không có READY row, và storage multipart sessions chưa hoàn thành. Tuy nhiên cleanup phải **tránh xóa object đang được upload** hoặc đang chờ scanner; cần lease/heartbeat, grace period và ownership rõ.

### Không dùng cleanup “xóa toàn bộ thư mục”

Trong CI chạy song song, một test dùng `Files.walk(root)` và xóa tất cả files trong shared root có thể xóa tệp của test khác. Trong production, xóa `tmp` theo prefix/age không kiểm tra ownership có thể xóa upload đang hoạt động. Test phải dùng `@TempDir`/namespace riêng, production cần upload session IDs và state-aware cleanup.

## 13. JUnit + `@TempDir`: kiểm tra file lớn mà không tạo byte array lớn

Với local filesystem adapter, bắt đầu từ một integration test **thực sự ghi và đọc file trên đĩa**, không cần servlet hoặc PostgreSQL. Mục tiêu: một stream dài nhiều chục MiB đi qua adapter, kết quả có đúng số bytes và digest, input stream được close, không còn tệp tạm.

### Tạo stream dữ liệu tất định bằng công thức

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

final class GeneratedPatternInputStream extends InputStream {
    private long remaining;
    private long index;
    private boolean closed;

    GeneratedPatternInputStream(long size) {
        if (size < 0) throw new IllegalArgumentException("size");
        this.remaining = size;
    }

    @Override
    public int read() throws IOException {
        if (closed) throw new IOException("already closed");
        if (remaining == 0) return -1;
        int value = (int) ((index * 31L + 7L) & 0xff);
        index++;
        remaining--;
        return value;
    }

    @Override
    public int read(byte[] bytes, int off, int len)
            throws IOException {
        Objects.checkFromIndexSize(off, len, bytes.length);
        if (closed) throw new IOException("already closed");
        if (len == 0) return 0;
        if (remaining == 0) return -1;

        int n = (int) Math.min((long) len, remaining);
        for (int i = 0; i < n; i++) {
            bytes[off + i] =
                (byte) ((index * 31L + 7L) & 0xff);
            index++;
        }
        remaining -= n;
        return n;
    }

    @Override
    public void close() {
        closed = true;
    }

    boolean wasClosed() {
        return closed;
    }
}
```

Stream này sinh bytes theo vị trí khi được đọc, không cấp phát `byte[48 * 1024 * 1024]`. Nó phục vụ mục đích **fixture deterministic**, không có giá trị mã hóa hoặc bảo mật dữ liệu.

### Integration test trên filesystem thực

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.assertj.core.api.Assertions.assertThat;

class LocalBlobStoreIT {
    @TempDir Path tempDirectory;

    @Test
    void stores48MiBWithBoundedApplicationBufferAndDigest()
            throws Exception {
        LocalBlobStore store =
            new LocalBlobStore(tempDirectory);
        long expectedSize = 48L * 1024 * 1024;
        GeneratedPatternInputStream generated =
            new GeneratedPatternInputStream(expectedSize);

        LocalBlobStore.StoredBlob stored =
            store.save(generated, expectedSize);

        assertThat(generated.wasClosed()).isTrue();
        assertThat(stored.size()).isEqualTo(expectedSize);
        assertThat(Files.size(
            tempDirectory.resolve(stored.key())))
            .isEqualTo(expectedSize);

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream disk = store.open(stored.key());
             DigestInputStream hashing =
                 new DigestInputStream(disk, digest)) {
            hashing.transferTo(OutputStream.nullOutputStream());
        }
        assertThat(HexFormat.of().formatHex(digest.digest()))
            .isEqualTo(stored.sha256());

        try (var files = Files.list(tempDirectory)) {
            assertThat(files.filter(p ->
                p.getFileName().toString().endsWith(".part"))
                .count()).isZero();
        }
    }
}
```

**Bằng chứng đạt được:** Java code đọc/ghi **48 MiB** qua filesystem thật, input stream được đóng, file size/hash khớp và không sót `.part` sau success. Buffer ứng dụng trong code `LocalBlobStore` giới hạn 64 KiB cho mỗi copy invocation.

**Chưa chứng minh:** servlet multipart parser không dùng thêm RAM/disk, HTTP socket không buffering, hệ điều hành không dùng page cache, GC heap peak đúng một số cố định, hay S3 upload đã hoạt động. Muốn định lượng bộ nhớ/RSS/file descriptors dưới tải, cần test tài nguyên riêng với giới hạn/container metrics; không suy chỉ từ đoạn code có buffer 64 KiB.

### Vì sao không dùng `Files.readAllBytes` để tính hash?

Nếu phần **test** đọc hết file 48 MiB vào RAM, nó vẫn có thể chạy, nhưng sẽ dạy sai mô hình khi chuyển sang 5 GiB. Dùng `DigestInputStream`/`transferTo(OutputStream.nullOutputStream())` giúp kiểm tra integrity mà không tích lũy toàn bộ bytes trong heap.

## 14. Test lỗi giữa dòng dữ liệu và xác minh close/cleanup

Một test có giá trị phải ép `read` hoặc `write` lỗi sau khi đã xử lý **một phần**, không chỉ ném exception trước khi bắt đầu. Nếu sự cố xảy ra giữa copy:

- Final object **không được công bố**.
- Tệp tạm mà adapter tạo phải được xóa.
- `InputStream` phải đóng.
- Nếu có DB metadata `PENDING`, nó phải có đường chuyển `FAILED`/retry/reconciliation.

### Stream giả phát sinh lỗi có kiểm soát

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

final class FailingAfterInputStream extends InputStream {
    private long remainingBeforeFailure;
    private boolean closed;

    FailingAfterInputStream(long bytesBeforeFailure) {
        remainingBeforeFailure = bytesBeforeFailure;
    }

    @Override
    public int read(byte[] b, int off, int len)
            throws IOException {
        Objects.checkFromIndexSize(off, len, b.length);
        if (closed) throw new IOException("Closed");
        if (len == 0) return 0;
        if (remainingBeforeFailure == 0) {
            throw new IOException("Injected source disconnection");
        }
        int n = (int) Math.min(
            (long) len, remainingBeforeFailure);
        java.util.Arrays.fill(b, off, off + n, (byte) 0x5a);
        remainingBeforeFailure -= n;
        return n;
    }

    @Override
    public int read() throws IOException {
        if (closed) throw new IOException("Closed");
        if (remainingBeforeFailure == 0) {
            throw new IOException("Injected source disconnection");
        }
        remainingBeforeFailure--;
        return 0x5a;
    }

    @Override
    public void close() {
        closed = true;
    }

    boolean wasClosed() { return closed; }
}
```

Test:

```java
@Test
void sourceFailsAfterPartialCopyAndNoFileIsPublished()
        throws Exception {
    LocalBlobStore store =
        new LocalBlobStore(tempDirectory);
    FailingAfterInputStream source =
        new FailingAfterInputStream(256 * 1024);

    assertThatThrownBy(
        () -> store.save(source, 20L * 1024 * 1024))
        .isInstanceOf(IOException.class)
        .hasMessageContaining("Injected source disconnection");

    assertThat(source.wasClosed()).isTrue();
    try (var files = Files.list(tempDirectory)) {
        assertThat(files.count()).isZero();
    }
}
```

Các đoạn `@Test` này thuộc cùng `LocalBlobStoreIT` với field `@TempDir` và cần imports AssertJ/JUnit/`Files`/`IOException`; chúng không phải file test được sinh thực trong lần soạn bài.

### Kiểm thử quota vượt quá trong lúc copy

Cho `GeneratedPatternInputStream` dài 12 MiB nhưng `maxBytes=10 MiB`. Kỳ vọng `FileTooLargeException`, stream close, **không có file cuối và không có .part**. Test này chứng minh kiểm tra **actual bytes**, không chỉ tin multipart declared length.

### Lỗi khi mở destination

Nếu folder không thể tạo temp file (permission denied/no disk space) **trước khi vòng copy bắt đầu**, ownership contract vẫn yêu cầu xử lý input stream. Bản local adapter ở mục 8 đặt `Files.createTempFile` bên trong `try (source)`, vì vậy source được đóng ngay cả khi temp allocation lỗi. Test fault này có thể bổ sung bằng filesystem permission test hoặc storage adapter có injectable temp-file factory. Không dựa vào `chmod` trong CI chạy bằng privileged user vì kết quả có thể không ổn định.

### Không kiểm tra tài nguyên chỉ bằng GC

Đừng viết test `System.gc()` rồi đợi file handles tự biến mất. `InputStream`/`OutputStream` phải được **close có chủ đích**, không chờ finalizer/cleaner. Tracking wrapper giúp đo lời gọi close; filesystem/file descriptor metrics giúp kiểm tra thêm leak thực khi chạy nhiều requests.

## 15. Download test: kiểm tra bytes qua HTTP socket, không chỉ `MockMvc`

Với download lớn, một `MockMvc` test có thể hữu ích để kiểm tra headers, status, error mapping và async lifecycle, nhưng **không chứng minh TCP response streaming hoặc client disconnect**. Để kiểm tra network boundary, dùng `@SpringBootTest(RANDOM_PORT)` và HTTP client có response-body streaming.

### Ví dụ đọc HTTP body không gom vào `byte[]`

```java
import java.io.InputStream;
import java.net.URI;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpMethod;
import org.springframework.web.client.RestTemplate;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class DocumentDownloadHttpIT {
    @LocalServerPort int port;

    // Giả sử fixture đã tạo document READY với id, size và sha256.
    void assertLargeDownload(UUID documentId,
            long expectedLength, String expectedSha256)
            throws Exception {
        String uri = "http://127.0.0.1:" + port +
            "/api/documents/" + documentId + "/content";

        RestTemplate http = new RestTemplate();
        MessageDigest sha = MessageDigest.getInstance("SHA-256");

        long byteCount = http.execute(
            URI.create(uri), HttpMethod.GET,
            null,
            response -> {
                assertThat(response.getStatusCode().value())
                    .isEqualTo(200);
                long copied;
                try (InputStream input =
                         new DigestInputStream(
                             response.getBody(), sha)) {
                    copied = input.transferTo(
                        java.io.OutputStream.nullOutputStream());
                }
                return copied;
            });

        assertThat(byteCount).isEqualTo(expectedLength);
        assertThat(HexFormat.of().formatHex(sha.digest()))
            .isEqualTo(expectedSha256);
    }
}
```

Đây là **hàm oracle minh họa**, cần import `UUID`, AssertJ và fixture DB/storage thực. Vì `RestTemplate.execute` với `ResponseExtractor` cho phép đọc body stream trong callback, test không cần giữ mảng toàn file. Nếu dùng HTTP client khác, kiểm tra implementation có thực sự streaming response hoặc buffered toàn bộ trước extractor không.

### Với `StreamingResponseBody` test nên có gì?

| Test | Oracle | Cái chưa chứng minh |
|---|---|---|
| Download 1 KiB | Body bytes, `Content-Disposition`, content type, status | Tải lớn/streaming |
| Download 64 MiB | Tổng bytes và SHA-256 qua socket thật | Memory peak/RSS nếu không đo |
| Download song song | Byte integrity của từng request, pool không cạn | Trường hợp hàng nghìn clients |
| Download ID tenant khác | 403/404, không gửi bytes bí mật | Chống mọi leak trong logs/CDN |
| Storage file missing sau metadata READY | Error contract hoặc repair/cảnh báo | Không đảm bảo rollback DB |
| Source lỗi giữa response | Client phát hiện partial transfer, stream close | Không có “error JSON” sau headers commit |
| Client chủ động hủy giữa download | I/O task kết thúc/stream được đóng, metrics cleanup | Mọi kiểu mạng reset nếu chỉ dùng JDK client |

## 16. Hủy download giữa chừng: không thể trả error JSON sau khi body đã gửi

Ví dụ server bắt đầu trả HTTP 200, `Content-Length: 1073741824` rồi đã gửi 20 MiB. Client đóng socket. Spring callback có thể nhận `IOException: Broken pipe` hoặc connection reset; server **không thể đổi status 200 thành 500 một cách đáng tin cậy** vì headers đã được gửi.

Ứng dụng nên:

1. Bảo đảm `InputStream` nguồn được đóng trong `finally`/try-with-resources.
2. Không đóng servlet `OutputStream` theo ý mình khi container quản lý.
3. Ghi metric “transfer canceled/partial bytes” tách khỏi “storage read failure”.
4. Không retry lại toàn bộ response **trong cùng output stream** sau khi đã gửi một phần.
5. Nếu client cần resume, hỗ trợ HTTP Range hoặc một download session protocol phù hợp.
6. Tách “server bắt đầu response” khỏi “client xác nhận đã nhận đủ” trong telemetry.

### Kiểm thử callback bằng output stream cố ý ném lỗi

```java
import java.io.IOException;
import java.io.OutputStream;

final class AbortAfterOutputStream extends OutputStream {
    private long budget;
    AbortAfterOutputStream(long bytesUntilAbort) {
        budget = bytesUntilAbort;
    }

    @Override
    public void write(int b) throws IOException {
        if (budget <= 0) {
            throw new IOException("Synthetic client abort");
        }
        budget--;
    }

    @Override
    public void write(byte[] bytes, int off, int len)
            throws IOException {
        for (int i = 0; i < len; i++) {
            write(bytes[off + i]);
        }
    }
}
```

Nếu test gọi trực tiếp `StreamingResponseBody.writeTo(new AbortAfterOutputStream(4096))`, kỳ vọng source InputStream được close ngay cả khi destination ném IOException. Test này tốt cho **resource lifecycle của callback**, nhưng chưa mô phỏng real TCP disconnect; bài HTTP integration phải thêm một client hủy body thực sự và theo dõi server task hoàn tất/cleanup.

### Đừng hứa “stream đóng sau khi client nhận đủ”

Server có thể đóng source vì transfer xong và hệ điều hành đã nhận bytes từ app, nhưng chưa có bằng chứng client đã xử lý hoặc lưu bền vững tất cả bytes. Với nghiệp vụ quan trọng, phía tải xuống nên tự kiểm tra content length/hash và xác nhận riêng nếu hợp đồng đòi.

## 17. Async execution và tài nguyên của `StreamingResponseBody`

Spring MVC `StreamingResponseBody` thường chuyển việc ghi body sang async processing. Nếu để thread pool không giới hạn hoặc dùng shared executor bận các tác vụ khác, 1000 slow downloads có thể chiếm nhiều threads/streams.

### Cấu hình executor có giới hạn

```java
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.web.servlet.config.annotation.AsyncSupportConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class StreamingMvcConfig implements WebMvcConfigurer {
    @Bean("documentStreamExecutor")
    ThreadPoolTaskExecutor documentStreamExecutor() {
        ThreadPoolTaskExecutor e = new ThreadPoolTaskExecutor();
        e.setCorePoolSize(8);
        e.setMaxPoolSize(16);
        e.setQueueCapacity(32);
        e.setThreadNamePrefix("document-stream-");
        e.initialize();
        return e;
    }

    @Override
    public void configureAsyncSupport(AsyncSupportConfigurer c) {
        c.setTaskExecutor(documentStreamExecutor());
        c.setDefaultTimeout(120_000L);
    }
}
```

Đây là một **cấu hình minh họa**, cần cân nhắc workload thực tế; giá trị 8/16/32/120s không phải đáp án chuẩn. Trong Spring MVC, `configureAsyncSupport` có thể tác động tới các MVC async processing khác, nên khi cần cô lập tải xuống, cân nhắc thiết kế endpoint/runtime riêng hoặc admission control theo yêu cầu.

### Khi request bị hủy hoặc timeout

Không giả định timeout sẽ luôn **interrupt một blocking storage read** ngay lập tức. Tùy Servlet container, SDK và transport, callback có thể tiếp tục chờ I/O cho đến khi đọc/ghi trả lỗi hoặc socket timeout. Cần cấu hình timeouts bên dưới (disk/network, S3 SDK read/acquire), theo dõi active streams và test rằng resources cuối cùng được đóng trong thời hạn hợp lý. Một request đã trả 504 ở proxy không tự đảm bảo application thread đã ngừng đọc object.

### Không giữ transaction/EntityManager xuyên callback

Load metadata và quyết định authorization trước khi tạo body. Nếu cần audit download, ghi một event/intent riêng theo mức bảo đảm phù hợp; không giữ JPA lazy entity sống xuyên callback thread. Nếu cần theo dõi “download hoàn tất”, phải định nghĩa chính xác là server finished copy hay client acknowledged receipt.

## 18. Object storage giao thức S3: streaming cần biết độ dài và ownership

Trong triển khai nhiều instances, lưu file ở thư mục local của một pod thường không bảo đảm pod khác đọc được. S3-compatible object storage cho phép tách lifecycle object khỏi instance, nhưng lại tạo một network boundary riêng: HTTPS/TLS, credential, retries, connection pool, upload part lifecycle và eventual failure.

AWS SDK for Java v2 cung cấp `S3Client` đồng bộ, `S3AsyncClient` và các API chuyển tệp/transfer phù hợp. Một PUT single object với dữ liệu stream **có content length đã biết** có thể dùng:

```java
import java.io.InputStream;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

void putKnownLength(
        S3Client s3, String bucket, String key,
        InputStream source, long actualKnownLength)
        throws Exception {
    try (source) {
        s3.putObject(
            PutObjectRequest.builder()
                .bucket(bucket)
                .key(key)
                .contentType("application/octet-stream")
                .build(),
            RequestBody.fromInputStream(
                source, actualKnownLength));
    }
}
```

**Điều kiện:** Ví dụ dùng AWS SDK Java **v2**, độ dài của stream **phải đúng** với số bytes sẽ được cung cấp. Nếu lớn hơn hoặc nhỏ hơn, request có thể bị truncate, treo, lỗi hoặc không khớp checksum; semantics cụ thể phụ thuộc transport/SDK. Đối với `MultipartFile`, `getSize()` là độ dài parser đã biết nhưng application vẫn nên kiểm tra kết quả upload/byte integrity khi cần.

**Không nói “S3 SDK streaming” mà bỏ qua đường buffer:** Với đầu vào **không biết content length**, một số overload/request factories có thể buffer toàn bộ hoặc làm staging trước khi gửi. Hãy chọn API multipart, async transfer hoặc cơ chế upload có multipart support để tránh `byte[]` chứa toàn file. Kiểm tra chính xác version SDK đang dùng.

### Download từ S3 phải đóng response stream

```java
import java.io.OutputStream;
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;

void copyS3Object(
        S3Client s3, String bucket, String key,
        OutputStream destination) throws Exception {
    var request = GetObjectRequest.builder()
        .bucket(bucket).key(key).build();

    try (ResponseInputStream<GetObjectResponse> source =
             s3.getObject(request)) {
        byte[] chunk = new byte[64 * 1024];
        int n;
        while ((n = source.read(chunk)) != -1) {
            if (n > 0) destination.write(chunk, 0, n);
        }
        destination.flush();
    }
    // Không đóng destination nếu HTTP container sở hữu nó.
}
```

Nếu quên đóng `ResponseInputStream` khi client hủy download, connection trong S3 SDK HTTP pool có thể không được giải phóng kịp thời. Một số SDK transports có behavior khác giữa **close sau khi đọc hết** và **abort khi chưa tiêu thụ hết body**; nếu cancellation là đường thường xuyên, hãy xem API `abort()`/close của response stream theo SDK/HTTP implementation và test connection pool hồi phục, không giả định mọi loại close có cùng hiệu năng.

### Timeout và retry

- Connection acquisition timeout: request đợi socket rảnh trong SDK HTTP pool.
- Connection/TLS timeout: không tạo được HTTPS connection trong hạn định.
- Read/socket timeout: object store gửi bytes chậm hoặc ngừng gửi giữa download.
- Total attempt/call timeout: request SDK có thể tự retry; tổng thời gian không được vượt budget của API.
- Retries: **GET** thường có thể retry ở mức request khi chưa gửi response HTTP cho client; **không tự nối bytes của hai phiên bản object khác nhau** sau khi đã trả một phần response.
- PUT retry: cần phân tích key identity, object version/checksum và khả năng dữ liệu đã được storage commit trước khi client nhận ack.

Mục tiêu không chỉ là bắt exception, mà là **giải phóng stream/HTTP connection, xác định object state và trả response theo contract**.

## 19. Multipart upload cho object rất lớn: part, abort và hoàn tất

Đối với các object rất lớn hoặc không biết trước length, S3 Multipart Upload cho phép:

1. `CreateMultipartUpload` để nhận `uploadId`.
2. `UploadPart` theo số part; các phần trừ phần cuối phải đạt giới hạn tối thiểu của S3 (thông thường 5 MiB theo API S3).
3. Lưu `partNumber` và `ETag`/checksums của từng part theo format SDK.
4. `CompleteMultipartUpload` với danh sách parts đúng thứ tự.
5. Nếu lỗi/abandon, `AbortMultipartUpload` và có **lifecycle cleanup rule** để xử lý phần upload mà process bị kill trước khi gọi abort.

```mermaid
sequenceDiagram
    participant App as Upload service
    participant S3 as S3-compatible store
    participant DB as PostgreSQL
    App->>DB: Reserve upload session PENDING
    App->>S3: CreateMultipartUpload(key)
    S3-->>App: uploadId
    loop Bounded parts, không giữ toàn file
        App->>S3: UploadPart(uploadId, partNumber, bytes)
        S3-->>App: part ETag / checksum
    end
    App->>S3: CompleteMultipartUpload(parts)
    S3-->>App: Object complete
    App->>DB: Store size/hash, state READY
    Note over App,S3: Failure => abort hoặc reconciler
```

### Một thuật toán bounded-memory

```text
PART_SIZE = 8 MiB  (ví dụ, >= 5 MiB ngoại trừ part cuối)
MAX_IN_FLIGHT_PARTS = 3

while not EOF:
    read at most PART_SIZE bytes
    update full-object SHA-256
    upload one part, keep only etag/part number
    release part bytes when upload completes

on successful all parts:
    complete multipart with ordered list
    confirm full-object properties/checksum as required

on exception/cancellation:
    best-effort abort multipart uploadId
    record cleanup task if abort fails
```

Nếu upload song song 3 parts × 8 MiB, application có thể giữ khoảng 24 MiB part buffers cộng SDK/network overhead; không hứa heap O(64 KiB) chỉ vì đầu vào là `InputStream`. Cần so giữa throughput và tài nguyên. Với file cực lớn, chú ý **giới hạn tối đa object, tối đa số parts**, checksums và server-side encryption/config của provider tương thích.

### Một lỗi dễ bỏ sót: complete thành công nhưng HTTP response mất

Nếu S3 đã hoàn tất object, nhưng client SDK không nhận được response `CompleteMultipartUpload`, retry không được đơn giản tạo một upload mới và bỏ quên object cũ. Dùng session ID, object key/version bất biến, `HeadObject`/checksum/query status khi policy cho phép để hòa giải kết quả chưa biết, rồi finalize metadata hay cleanup có chủ đích.

### Multipart test có ý nghĩa phải inject lỗi ở nhiều giai đoạn

| Thời điểm | Kịch bản | Oracle |
|---|---|---|
| Trước `CreateMultipartUpload` | Credential/endpoint invalid | Không có upload session/object |
| Sau create, trước part 1 | Process exception | Abort hoặc reconciler nhìn thấy session |
| Giữa part N | Network timeout | Không publish READY; retry/abort theo policy |
| Sau upload mọi parts, trước complete | Crash | Không coi object READY; orphan multipart lifecycle xử lý |
| Sau complete, trước DB READY | DB fail | Object orphan được reconcile |
| Sau DB READY, client response lost | Client retry | Idempotency key/session trả kết quả cũ |
| Trong GET object | Output client abort | S3 response stream được close/abort, connection pool không leak |

## 20. Testcontainers với S3-compatible storage: thử HTTP client và object bytes thật

Đối với adapter S3, dùng MinIO/S3-compatible service do test kiểm soát hoặc LocalStack theo compatibility requirements. Mục tiêu là dùng **AWS SDK thật qua HTTP socket** để PUT, HEAD, GET và DELETE, không thay `S3Client` bằng Mockito.

Ví dụ khung JUnit với MinIO Testcontainers:

```java
import java.net.URI;
import java.util.UUID;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.*;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class S3StreamStorageIT {
    static final String BUCKET = "it-documents";
    static final String ACCESS = "it-access";
    static final String SECRET = "it-secret-only";

    // Dùng một tag/image đã pin và xác minh tương thích SDK.
    @Container
    static final GenericContainer<?> minio =
        new GenericContainer<>(
            DockerImageName.parse(
                "minio/minio:RELEASE.2024-07-16T23-46-41Z"))
            .withExposedPorts(9000)
            .withEnv("MINIO_ROOT_USER", ACCESS)
            .withEnv("MINIO_ROOT_PASSWORD", SECRET)
            .withCommand("server", "/data", "--address", ":9000");

    static S3Client s3;

    @BeforeAll
    static void connect() {
        URI endpoint = URI.create(
            "http://" + minio.getHost() + ":" +
            minio.getMappedPort(9000));
        s3 = S3Client.builder()
            .endpointOverride(endpoint)
            .credentialsProvider(
                StaticCredentialsProvider.create(
                    AwsBasicCredentials.create(ACCESS, SECRET)))
            .region(Region.US_EAST_1)
            .serviceConfiguration(
                S3Configuration.builder()
                    .pathStyleAccessEnabled(true).build())
            .build();
        s3.createBucket(
            CreateBucketRequest.builder()
                .bucket(BUCKET).build());
    }

    @AfterAll
    static void releaseClient() {
        if (s3 != null) s3.close();
    }

    @Test
    void streamedPutGetMaintainsByteCountAndSha256()
            throws Exception {
        String key = "it/" + UUID.randomUUID();
        long length = 24L * 1024 * 1024;

        try (InputStream source =
                new GeneratedPatternInputStream(length)) {
            s3.putObject(
                PutObjectRequest.builder()
                    .bucket(BUCKET).key(key).build(),
                RequestBody.fromInputStream(source, length));
        }

        long headSize = s3.headObject(
            HeadObjectRequest.builder()
                .bucket(BUCKET).key(key).build())
            .contentLength();
        assertThat(headSize).isEqualTo(length);

        MessageDigest actual = MessageDigest.getInstance("SHA-256");
        long downloaded;
        try (var response = s3.getObject(
                GetObjectRequest.builder()
                    .bucket(BUCKET).key(key).build())) {
            DigestInputStream hashed =
                new DigestInputStream(response, actual);
            downloaded = hashed.transferTo(
                OutputStream.nullOutputStream());
        }
        assertThat(downloaded).isEqualTo(length);

        MessageDigest expected = MessageDigest.getInstance("SHA-256");
        try (InputStream synthetic =
                new GeneratedPatternInputStream(length);
             DigestInputStream hash =
                new DigestInputStream(synthetic, expected)) {
            hash.transferTo(OutputStream.nullOutputStream());
        }
        assertThat(HexFormat.of().formatHex(actual.digest()))
            .isEqualTo(
                HexFormat.of().formatHex(expected.digest()));
    }
}
```

**Tiền điều kiện:** Project có JUnit Jupiter, Testcontainers, AWS SDK Java v2 (S3 module), AssertJ, Docker engine và helper `GeneratedPatternInputStream` mục 13. Mẫu này **chưa được build/chạy trong repository**; tag MinIO phải được kiểm tra còn tải được/tương thích SDK, và readiness của service nên được cấu hình bằng health endpoint/wait strategy thay vì phụ thuộc may rủi vào startup timing. Khi cần test PUT 24 MiB, bảo đảm object store/runtime hỗ trợ single PUT đúng giới hạn.

### Bằng chứng và phần chưa được chứng minh

| Bằng chứng có | Chưa được chứng minh |
|---|---|
| HTTP SDK kết nối tới MinIO container thật | AWS S3 production/IAM policy tương thích tuyệt đối |
| PUT object 24 MiB và GET bytes đúng SHA-256 | Multipart upload >5 GiB |
| `ResponseInputStream` được close bởi `try` | Pool không leak dưới 1000 aborts nếu chưa stress test |
| Dynamic mapped port và synthetic credentials | TLS/HTTPS certificate validation nếu test MinIO HTTP |
| `HeadObject` length đúng | PostgreSQL metadata transaction hoặc Kafka scan |

MinIO/LocalStack đều là **service doubles có protocol**; phù hợp để cô lập CI, nhưng chúng có thể khác AWS S3 về IAM, encryption, versioning, lifecycle, redirects, consistency và performance. Khi thay đổi các tính năng đó, cần thêm provider contract/sandbox tests theo yêu cầu.

## 21. Test full-path: API → storage → PostgreSQL và ngược lại

Một bộ kiểm thử tương đối đầy đủ cho upload/download cần **ba thực thể thật**:

```mermaid
flowchart LR
    T["JUnit HTTP client"] -->|"multipart/GET stream"| API["Spring Boot RANDOM_PORT"]
    API --> S["DocumentApplicationService"]
    S --> OBJ[("MinIO Testcontainers / test filesystem")]
    S --> DB[("PostgreSQL Testcontainers")]
    DB -.-> K["Outbox/Scanner nếu thuộc scope"]
```

### Dữ liệu fixture và setup

- PostgreSQL schema có `documents`, tenant ownership, trạng thái `READY`/`PENDING` và Idempotency-Key khi có retry.
- MinIO bucket được tạo trong test bootstrap, endpoint cấp qua `@DynamicPropertySource` hoặc Spring configuration tương đương.
- Mỗi test dùng `documentId`/`objectKey`/`Idempotency-Key` riêng. Tạo binary source qua stream generator thay vì `byte[]` 1 GiB.
- Cấu hình multipart limits/Servlet temp directory riêng; authentication/authorization không được bị tắt nếu scenario muốn kiểm tra quyền.

### Kịch bản A: upload → download integrity

```text
GIVEN PostgreSQL và object store khỏe
AND user tenant-a đã được xác thực
AND dữ liệu 16 MiB có checksum biết trước
WHEN client POST multipart /api/documents qua HTTP server thực
THEN status 201 và documentId/sha256/size đúng
AND DB documents(id) = READY, tenant_id=tenant-a
AND S3 HeadObject(key) = expected length
WHEN client GET /api/documents/{id}/content
THEN HTTP 200; stream body length và SHA-256 bằng source
AND không có temporary part bị bỏ sót
```

### Kịch bản B: upload bị ngắt

```text
GIVEN client bắt đầu gửi body lớn theo chunk
WHEN client đóng upload socket giữa chừng
THEN không có row READY cho upload ấy
AND không có final object được công bố
AND temp/upload parts được cleanup hoặc có durable cleanup task
AND active upload/stream counters trở về baseline
```

Khi sử dụng `MultipartFile`, phần parser có thể chặn hoặc cleanup trước khi application method chạy; vì vậy cần xác định **sự cố xảy ra trước hay sau khi controller được gọi**. Một test upload socket abort sẽ không tự kiểm chứng application storage cleanup nếu parser chưa hề giao tệp cho controller.

### Kịch bản C: database commit thất bại sau storage success

```text
GIVEN storage PUT thành công và object đã tồn tại
WHEN transaction DB-B chuyển READY lỗi có kiểm soát
THEN không trả 201 "READY" giả
AND object không bị public download bằng ID chưa READY
AND có compensating cleanup hoặc reconciler nhận diện object mồ côi
```

Để inject fault **đúng sau storage success**, cần hook ở application orchestration layer hoặc transaction boundary trong test configuration; không chỉ stop PostgreSQL ngay lúc request bắt đầu, vì có thể lỗi trước DB-A reserve và object chưa từng được ghi.

### Kịch bản D: download bị hủy

```text
GIVEN document READY với object 128 MiB
WHEN client bắt đầu GET rồi cancel sau vài MiB
THEN server không giữ storage stream mãi
AND S3 pool/HTTP connection resources trở lại mức ổn định
AND không hỏng metadata READY của object
AND tải lại từ đầu hoặc Range (nếu hỗ trợ) vẫn đúng checksum
```

Đừng coi một lượt `GET 200` hoàn chỉnh là bằng chứng cancellation path; cần chủ động hủy kết nối và có metrics/resource probe ở server.

## 22. Download tiếp tục bằng HTTP Range: hỗ trợ thật hoặc không quảng cáo

Download lớn thường được clients tiếp tục sau khi mạng mất bằng HTTP `Range`. Nhưng `StreamingResponseBody` đơn giản ở mục 9 **không tự hỗ trợ** Range semantics; nếu server luôn trả toàn file với status 200, client có thể nối bytes sai hoặc phải tải lại từ đầu.

### HTTP status/headers cần phân biệt

| Request | Response khi hỗ trợ Range | Ý nghĩa |
|---|---|---|
| GET không có `Range` | `200 OK`, toàn bộ object | Download từ đầu |
| `Range: bytes=0-1023` | `206 Partial Content`, 1024 bytes | Một đoạn đầu |
| `Range: bytes=1048576-` | `206` từ offset tới cuối | Resume từ vị trí đã có |
| `Range: bytes=-4096` | `206`, 4096 bytes cuối | Suffix range |
| Range nằm ngoài file | `416 Range Not Satisfiable`, `Content-Range: bytes */N` | Vị trí yêu cầu không hợp lệ |
| `If-Range` validator không khớp | Thường trả `200` toàn bộ file theo HTTP semantics | Client không được nối segment của phiên bản khác |
| HEAD | Headers/length/validators, **không có body** | Hỗ trợ client quyết định resume |

Với một range một đoạn:

```http
GET /api/documents/123/content HTTP/1.1
Range: bytes=1024-2047
If-Range: "object-version-7"
```

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 1024-2047/10000000
Content-Length: 1024
Accept-Ranges: bytes
ETag: "object-version-7"
```

Đây là **mẫu giao thức**, không phải kết quả chạy. Cần thực sự trả đúng 1024 bytes đã chọn và kiểm tra version/etag; chỉ gắn header `Accept-Ranges: bytes` mà controller không xử lý Range sẽ tạo hợp đồng giả.

### Cách đọc đúng một đoạn

Với file local:

```java
try (var channel = java.nio.channels.FileChannel.open(
        path, java.nio.file.StandardOpenOption.READ)) {
    channel.position(startOffset);
    // Copy đúng count bytes bằng ByteBuffer có giới hạn;
    // xử lý EOF sớm, tránh đọc sang ngoài requested range.
}
```

Với S3, `GetObjectRequest.range("bytes=1024-2047")` có thể yêu cầu storage trả đoạn tương ứng. Khi dùng `S3Client.getObject(...)`, phải validate response content range/length và đóng response stream như bình thường. Không dùng `InputStream.skip(n)` một lần rồi tin chắc đã bỏ qua đúng n bytes: `skip` có thể bỏ ít hơn yêu cầu và cần loop/seek hoặc range API phù hợp.

### Race đổi phiên bản object khi resume

Giả sử client đã tải bytes 0–999999 của version A, sau đó object ở cùng key được replace bằng version B. Client resume bytes 1000000–end từ B có thể tạo một file ghép **không thuộc phiên bản nào**. Hạn chế:

- Dùng object keys bất biến hoặc versionId khi storage có versioning.
- Sử dụng strong ETag/object version validators và `If-Range` đúng semantics; không giả ETag của multipart là SHA.
- Khi metadata/scan READY, chỉ cho download từ một object version được xác nhận.
- Test upload version B giữa hai range requests và kiểm tra client không ghép dữ liệu khác version.

Nếu không có yêu cầu resume và server không hỗ trợ Range, **đừng quảng cáo `Accept-Ranges`**; client tải lại toàn bộ theo contract đơn giản hơn.

## 23. Bảo mật: file lớn là một bề mặt tấn công riêng

Các kiểm thử tệp lớn không chỉ là test hiệu năng. Một attacker có thể khai thác file naming, traversal, MIME, quota, decompression, metadata ownership hoặc denial-of-service.

### Kiểm tra đường dẫn và tên file

- **Không nối original filename vào local path**; dùng storage key server sinh.
- Không coi `Path.normalize()` là đủ nếu attacker có thể thay symlink trong storage directory.
- Kiểm tra display filename dài, chứa `..`, dấu phân cách Windows/Unix, CR/LF, NUL, ký tự Unicode gây nhầm lẫn và extension giả.
- Dùng `ContentDisposition.attachment().filename(..., UTF_8)` hoặc encoding/header builder được hỗ trợ; không tự nối chuỗi `Content-Disposition` từ user input.
- Khi unzip/convert, mỗi entry phải được kiểm tra không thoát extraction root, không link tới vùng khác; áp giới hạn số files, tổng bytes sau giải nén, recursion depth và CPU/time.

### MIME type và content sniffing

`file.getContentType()` do client gửi có thể là `image/png` trong khi file thực là executable/script/polyglot. Validation tùy domain: magic bytes, parser an toàn, whitelist formats, file extension, malware scanner, xử lý file bị lỗi. Trả `application/octet-stream` và `attachment` có thể giảm rủi ro inline execution nhưng **không thay scanner hoặc kiểm tra quyền**.

### Quota và tài nguyên

| Rủi ro | Biện pháp | Integration oracle |
|---|---|---|
| Multipart quá lớn | Reverse proxy + servlet limits + actual-byte counting | 413, không READY row, không temp leak |
| N uploads đồng thời | Admission control, bounded threads, tenant quota | Không cạn heap/file descriptors/DB pool |
| Slow upload (slowloris) | Read/header/request timeouts, proxy controls | Connection bị giới hạn, cleanup |
| Slow download | Async worker bounds, storage read timeouts | Streams/threads không treo vô hạn |
| Zip bomb | Expanded-bytes/entries/depth/ratio limits | Reject trước khi vượt quota |
| Path traversal | UUID key, secure root, filename validation | Không đọc/ghi file ngoài root |
| Cross-tenant IDOR | DB authorization trước storage open | 403/404, không trả body tenant khác |
| Upload scanner fail | PENDING_SCAN/FAILED state | File không public READY khi chưa pass |
| S3 presigned URL quá rộng | TTL ngắn, object key/version, method, scope | URL không truy cập object khác/không dùng sau expiry |

### Authorization trước khi mở stream

`GET /api/documents/{id}/content` phải xác minh principal có quyền với **document ID thuộc tenant** rồi mới lấy storage key. Nếu chỉ đo `HTTP 404` cho tài liệu tenant khác, vẫn nên xác minh storage adapter **không được gọi với key của tenant đó** hoặc ít nhất không có bytes được gửi. Cân nhắc lựa chọn 403/404 để tránh tiết lộ sự tồn tại, theo policy ứng dụng.

Với upload, tenant ID/quota không được lấy từ một field JSON bất kỳ mà bỏ qua principal đã xác thực. Nếu dùng object key có prefix tenant, prefix cũng không thay việc kiểm tra owner/ACL trong database.

### Presigned URL thay đổi trust boundary

Một hệ thống có thể cấp **presigned URL** cho browser upload/download thẳng từ S3 thay vì proxy file qua Spring. Khi đó server backend có thể không hề nhìn thấy byte stream; test backend phải kiểm tra:

- User/tenant được cấp đúng object key và HTTP method.
- Giới hạn TTL, content length/checksum và content type theo khả năng thực của signing/policy.
- Client chỉ được publish READY sau khi backend **xác nhận object thực sự tồn tại và đúng properties**, không chỉ nhận tin “đã upload” do client tự khai.
- Không để URL bị lộ qua logs/referrer hoặc có quyền truy cập toàn bucket.
- Các lần retry/multipart orphan vẫn có cleanup.

Không tuyên bố “Spring đóng InputStream sau upload” khi bytes đi **trực tiếp từ browser tới S3**: boundary đã khác, và trách nhiệm về stream nằm ở client/browser và storage service.

## 24. Byte integrity: checksum, partial writes và storage corruption

Checksum cần xác định **đầu nào tính, đầu nào đối chiếu**. Một hash do client gửi nhưng service chỉ ghi lại mà không tự tính không phải integrity check có giá trị.

### Ba loại so sánh

| So sánh | Điều kiểm chứng | Điều chưa kiểm chứng |
|---|---|---|
| Hash source generated == hash object sau upload | Bytes qua storage adapter đúng | Metadata trong PostgreSQL hay public HTTP download |
| Hash source == hash HTTP download | End-to-end download bytes đúng | Provider live khác test storage |
| Hash trong metadata == hash object thực | Metadata nhất quán với bytes lưu | Object còn đọc được sau mất điện/quá hạn retention |

### Trường hợp sai checksum

```text
Client claims: SHA256 = A
Server streams actual bytes, computes = B
If A != B:
  reject according to contract (4xx / domain error)
  do not mark READY
  remove temporary file / abort upload
  record sanitized integrity-failure metric
```

Tạo test bằng cách **đảo đúng một byte** giữa source expected và upload bytes. Nếu test chỉ so file sizes thì hai streams cùng chiều dài vẫn PASS sai.

### ETag và conditional requests

`ETag` có thể dùng làm validator của representation, nhưng phải gắn với **phiên bản nội dung thực**. Với S3 multipart/transform/encryption, không giả `ETag` là digest của file. Nếu cần client verify SHA-256, xuất metadata hash riêng có policy truy cập thích hợp; tránh cho user-controlled hash trở thành nguồn sự thật mà không tính lại.

### Lỗi đọc thiếu (premature EOF)

Nếu metadata ghi length=100 MiB nhưng file chỉ có 70 MiB, response `Content-Length: 100 MiB` có thể bị cắt sớm. Test nên xác minh:

1. Server/client nhận biết bytes nhận < expected.
2. Server không cập nhật metadata như thể download hoàn tất.
3. Storage corruption được đo và xử lý theo policy (quarantine/recheck), không tự phát tệp thiếu như hợp lệ.
4. Source stream vẫn close dù exception hoặc EOF sớm.

Trong môi trường có object versioning và replication, lưu thông tin object version/checksum có thể giúp xác minh đúng object được đọc; test phải kiểm tra vào đúng version ID thay vì chỉ dùng key.

## 25. Concurrency: hàng trăm streams có thể làm cạn tài nguyên trước CPU

Một downloader dùng 64 KiB buffer là tốt, nhưng nếu chạy 1000 concurrent downloads thì có ít nhất 64 MiB application copy buffers **cộng threads, SDK buffers, file handles và connections**. Với `StreamingResponseBody` đồng bộ blocking I/O, mỗi slow client có thể giữ một worker thread lâu.

### Tính ngân sách tài nguyên

Ví dụ cấu hình:

```text
Max active download streams:       16
Per stream Java copy buffer:       64 KiB
Approx. application copy buffers:  1 MiB
Per stream S3 connection:          <=1, nếu dùng blocking GetObject
Async task queue capacity:         32
Remainder:                          429/503 hoặc queue theo policy
```

Số chỉ dùng để minh họa. SDK HTTP connection pool, servlet output buffers, TLS buffers, thread stack và disk cache cần đo riêng. Không lấy 1 MiB làm total memory footprint của service.

### Các bài test tải có mục tiêu

- 16 clients tải đồng thời từ object khác nhau, hash từng response phải đúng.
- Một client rất chậm trong khi các clients khác tải bình thường; service không để nó giữ mọi resource.
- Hủy 8 clients giữa chừng; active streams/file handles/connections phải trở về baseline trong thời hạn.
- Storage GET chậm và pool chỉ có 4 connections; requests còn lại phải fail/queue bounded theo policy.
- Upload 20 files khác nhau đồng thời; tệp tạm và metadata không ghi đè lẫn nhau.
- Upload retry cùng `Idempotency-Key` từ hai clients; DB unique constraint bảo vệ số tài liệu logic.
- Upload và delete cùng document trong race; state machine tránh READY trỏ tới object đã xóa.

### Test đồng thời bằng `ExecutorService` có giới hạn

```java
int users = 12;
var pool = java.util.concurrent.Executors
    .newFixedThreadPool(users);
var gate = new java.util.concurrent.CountDownLatch(1);
var futures = new java.util.ArrayList<
    java.util.concurrent.Future<String>>();
try {
    for (int i = 0; i < users; i++) {
        futures.add(pool.submit(() -> {
            if (!gate.await(5, java.util.concurrent.TimeUnit.SECONDS)) {
                throw new IllegalStateException("Gate timeout");
            }
            return downloadAndComputeSha256ViaHttp(documentId);
        }));
    }
    gate.countDown();
    for (var f : futures) {
        assertThat(f.get(
            30, java.util.concurrent.TimeUnit.SECONDS))
            .isEqualTo(expectedSha256);
    }
} finally {
    gate.countDown();
    pool.shutdownNow();
}
```

Đây là **test harness mẫu**, cần helper `downloadAndComputeSha256ViaHttp(...)`, fixture `documentId`, `expectedSha256` và imports phù hợp; helper phải đọc HTTP response streaming chứ không gọi `getForObject(..., byte[].class)`. Gate giúp bắt đầu gần đồng thời, không khẳng định mọi thread luôn đạt peak concurrency cùng một nanosecond.

### Không làm test thành benchmark thiếu kiểm soát

CI chia sẻ CPU/Docker resources; đo latency p99 hoặc RSS chính xác ở một test ngắn có thể flaky. Thay vì assert “tất cả requests dưới 50 ms”, ưu tiên **bounded completion**, không deadlock, byte integrity, zero leaks, không mất DB state. Các perf/SLO benchmarks định lượng nên chạy trên môi trường có tài nguyên ổn định và báo cáo percentiles cùng điều kiện tải.

## 26. Quan sát và chẩn đoán resource leak

Một endpoint trả 200 nhưng để lại file descriptors/sockets không đóng sẽ thất bại sau hàng trăm requests. Những metrics hữu ích:

| Tín hiệu | Vì sao cần | Lưu ý |
|---|---|---|
| `active_upload_streams` / `active_download_streams` | Phát hiện streams không hoàn tất | Decrement trong `finally`, tránh âm số nếu callback chưa bắt đầu |
| `upload_bytes_total` / `download_bytes_total` | Throughput và partial transfer | Phân biệt bytes đọc/ghi, client acknowledged khác |
| `upload_failures_total` theo reason | Quota, checksum, I/O, storage, DB | Không đưa raw filename/token vào labels |
| `temporary_files_count/bytes` | Phát hiện orphan/đĩa tạm đầy | Chỉ đếm namespace thuộc service |
| `storage_http_connections_leased` | S3 SDK pool chưa được trả connections | Metric support tùy transport/SDK |
| `open_file_descriptors` | OS-level leak | Windows/Linux metrics khác nhau |
| `async_stream_executor_active/queued` | Downloads làm đầy worker pool | Giám sát queue timeout/rejection |
| `storage_get_latency/put_latency` | Downstream network/SDK chậm | Phân biệt connect, first byte, complete |
| `time_to_first_byte` | Download bắt đầu nhanh không | Không thay tổng thời gian gửi hết |
| `download_canceled_total` | Client reset/cancel | Tách storage corruption |
| `documents_pending_age` | Upload/scanner stuck | Alert/reconciler thresholds |
| `orphan_object_count/bytes` | Object storage và DB lệch | Cleanup không xoá nhầm in-flight uploads |
| `multipart_uploads_incomplete` | S3 parts bị bỏ dở | Lifecycle abort rules/TTL |

Các metric names là **đề xuất**; không giả định Spring Boot tự cung cấp đúng các tên. Tùy Micrometer/SDK/Prometheus stack cần tự instrumentation. Đừng log file bytes, path nhạy cảm hoặc document names có PII; dùng documentId/correlation ID theo chính sách logging và label cardinality phù hợp.

### Leak detection phải xem cả đường lỗi

Nếu một test lặp 100 GET thành công và số file handles không tăng, vẫn có thể leak khi client hủy 50 GET giữa chừng. Bộ test tốt có **success, failure, timeout và cancellation**, đo số active streams sau terminal state. Với S3 SDK, cần đo leased HTTP connections sau cancel; với local FS có thể instrument `InputStream.close` và FD count.

### “Streams về 0” không phải điều kiện duy nhất

Nếu callback decrement active count trong `finally` nhưng không đóng stream thực, metric trở về 0 sẽ **xanh giả**. Cần kết hợp tracking close, SDK pool/OS-level handles và hành vi request tiếp theo vẫn hoạt động khi pool rất nhỏ.

## 27. Ma trận kiểm thử lỗi: từng boundary có một oracle riêng

Thay vì một test lớn vừa tắt PostgreSQL, vừa dừng MinIO, vừa đóng HTTP socket, hãy tạo **một fault tại một ranh giới mục tiêu**, giữ các dependencies còn lại khỏe. Sau đó mới tạo một số failure scenarios chéo để kiểm tra recovery và consistency.

| ID | Bối cảnh | Fault/When | Then phải quan sát |
|---|---|---|---|
| `FILE-01` | Local storage khỏe | Stream 48 MiB | Size/hash đúng, input close, không .part |
| `FILE-02` | Local store mới | Source read lỗi sau 256 KiB | Không final object, temp xóa, input close |
| `FILE-03` | Quota 10 MiB | Source 12 MiB | FileTooLarge, cleanup, không READY |
| `FILE-04` | Storage temp directory lỗi quyền/dung lượng | Bắt đầu upload | Source vẫn close theo ownership; lỗi có kiểm soát |
| `FILE-05` | Destination ở filesystem không hỗ trợ atomic rename | Publish | Fail rõ, không tự công bố partial object |
| `FILE-06` | Spring MVC Multipart parser khỏe | Gửi file nhỏ qua HTTP | Controller mapping và storage write đúng |
| `FILE-07` | HTTP multipart limit=8 MiB | Gửi body 9 MiB | HTTP 413 tại đúng tầng, không READY/orphan |
| `FILE-08` | Client upload giữa chừng | Đóng socket | Cleanup request/parser temp hoặc durable orphan detection |
| `FILE-09` | DB PENDING đã commit | Storage PUT fail | FAILED/retry state, không READY |
| `FILE-10` | Storage hoàn tất | DB transition READY lỗi | Không công bố sai, object được reconcile |
| `FILE-11` | READY commit, response mất | Client retry cùng Idempotency-Key | Một document logic, trả kết quả cũ |
| `FILE-12` | Metadata READY + object hợp lệ | GET qua HTTP socket | Bytes và SHA-256 bằng source |
| `FILE-13` | Document tenant B | Tenant A GET | 403/404, không lộ body/metadata |
| `FILE-14` | 128 MiB đang download | Client abort sau vài MiB | S3/file input close, active stream/pool phục hồi |
| `FILE-15` | Source length thực < metadata length | Download | Client phát hiện truncation, không báo success giả |
| `FILE-16` | Download có hỗ trợ Range | GET `bytes=1024-2047` | 206, body đúng 1024 bytes, Content-Range |
| `FILE-17` | Range nằm ngoài object | `bytes=999999999-` | 416, Content-Range */N |
| `FILE-18` | Object version A rồi B | Resume với If-Range A | Không ghép bytes A+B như một file |
| `FILE-19` | S3-compatible store | PUT/GET/HEAD 24 MiB | Key/length/checksum đúng |
| `FILE-20` | S3 multipart | Fail khi upload part N | Abort hoặc durable cleanup task |
| `FILE-21` | S3 multipart hoàn tất, DB lỗi | Commit READY | Không orphan vô hạn; reconciler/compensation |
| `FILE-22` | 16 download workers + slow clients | Concurrent GET | Bounded queue/timeout, không leak |
| `FILE-23` | Antivirus scanner tạm fail | PENDING_SCAN | Không cho download READY sớm |
| `FILE-24` | Delete và download cùng ID | Concurrent mutation | Snapshot/version/lease policy rõ, không đọc nhầm object |
| `FILE-25` | Client cung cấp traversal filename | Upload | Storage key không ra ngoài root; tên hiển thị xử lý an toàn |
| `FILE-26` | Zip bomb fixture kiểm soát | Scan/extract | Abort trước khi vượt max-expanded-bytes |
| `FILE-27` | Background scanner/outbox | File READY và event publish | Đo handler completion/DB state; không coi outbox row = worker done |
| `FILE-28` | Restart sau crash | PENDING/partial files còn tồn | Recovery job phát hiện/cleanup an toàn |

### Bốn lớp oracle không thể thay nhau

| Lớp | Có thể chứng minh | Không chứng minh nếu đứng một mình |
|---|---|---|
| HTTP status/header | Contract client thấy khi request bắt đầu/hoàn tất | Nội dung thật đã lưu/đọc đủ |
| Bytes + digest | End-to-end payload integrity | DB đã commit hay quyền truy cập đúng |
| Storage metadata/object | Object tồn tại, size, version, parts | User được phép đọc hoặc Kafka scanner đã chạy |
| PostgreSQL transaction/state | Document READY/PENDING/FAILED và tenant | HTTP client đã nhận tất cả bytes |
| Resource metrics + close tracking | Stream/connection cleanup | File bytes đúng hoặc object không stale |
| Messaging/worker terminal state | Scanner/outbox consumer hoàn tất | Direct HTTP upload bypass đúng hay không |

**Các phép đo phải có sức phân biệt:** Nếu test sau khi upload nhận 201 nhưng không đọc lại file, nó chưa bắt lỗi corruption. Nếu download có checksum đúng nhưng user đang dùng token tenant khác, đó là lỗi authorization dù integrity vẫn pass. Nếu metric active streams về 0 nhưng stream không đóng, phải thêm probe về close/FD/pool.

## 28. Chạy trong CI: temp directory, dynamic ports và Spring context lifecycle

### Cấu trúc test phù hợp

| Bộ test | Dependencies thật | Mục tiêu |
|---|---|---|
| `LocalBlobStoreIT` | `@TempDir` filesystem + Java streams | Size/hash/quota/close/cleanup |
| `DocumentControllerSliceTest` | MVC mapping, mock service | Multipart validation, headers/error mapping |
| `DocumentUploadHttpIT` | Spring Boot `RANDOM_PORT` + local test storage | Real HTTP multipart/parser behavior |
| `DocumentDownloadHttpIT` | HTTP server + storage thật | Streaming response byte/hash/cancel |
| `S3StreamStorageIT` | AWS SDK + MinIO Testcontainers | PUT/GET/HEAD, stream closure |
| `DocumentMetadataIT` | Spring service + PostgreSQL Testcontainers + storage | PENDING→READY/FAILED, compensation |
| `DocumentFullPathIT` | HTTP + MinIO + PostgreSQL | Upload/download/tenant state end-to-end |
| `DocumentCrashRecoveryIT` | Durable metadata + filesystem/S3, restart worker | Orphan detection/reconciliation |
| `DocumentScannerIT` | Scanner/worker, message bus nếu cần | Verdict/READY transition, retry |
| `DocumentLoadIT` | Controlled environment + metrics | Throughput, FD/pool/heap/resource limits |

Một `@WebMvcTest` mock service không cần Docker và thường nhanh hơn, phù hợp PR thay response contract. Với PR thay storage adapter, phải chạy `LocalBlobStoreIT` hoặc `S3StreamStorageIT`. Với PR thay transaction/reconciliation, cần PostgreSQL cùng storage. Với PR thay Kafka/scanner, phải chạy worker/broker theo scope; không dùng `@MockitoBean` rồi tuyên bố scanner đã thực thi.

### Dynamic paths và ports

- Dùng `@TempDir` cho local files; **không** dùng thư mục upload tạm chung của production/host.
- Với Spring TestContext, cấu hình storage root riêng bằng test property hoặc bean test; tránh hai application contexts cùng ghi một folder.
- Với MinIO, lấy `getHost()` và `getMappedPort(9000)` từ Testcontainers; không hard-code `localhost:9000` khi CI chạy nhiều jobs.
- Nếu Spring Boot cũng chạy trong Docker network, dùng **network alias + internal port** thay vì host mapped port; địa chỉ `localhost` bên trong container là chính container đó.
- PostgreSQL Testcontainers dùng dynamic JDBC URL/credentials qua `@DynamicPropertySource`/`@ServiceConnection` theo Spring Boot version.
- Cấu hình startup/readiness của object store và bucket creation trước khi gửi request; không thêm sleep ngẫu nhiên thay readiness check.
- Nếu dùng `@Container static` theo class nhưng Spring TestContext cache giữa classes, context có thể giữ endpoint container đã stop. Dùng lifecycle phù hợp hoặc `@DirtiesContext` khi thật cần.

### Cleanup đúng ownership trong CI

| Tài nguyên | Cách dọn | Cần tránh |
|---|---|---|
| Local files | `@TempDir` tự dọn sau test; adapter tự delete partial | Xóa root shared của suite khác |
| Multipart parser temp | Servlet lifecycle + per-test temp location | Đo temp trước khi request kết thúc |
| PostgreSQL rows | Delete theo documentId/tenant fixture hoặc schema/container riêng | Dựa vào rollback test thread với HTTP server |
| S3 objects | Prefix test-specific và cleanup owned keys | `DELETE` toàn bucket nếu các suites khác chia sẻ |
| Multipart upload sessions | Abort/TTL/lifecycle cleanup | Để in-flight parts tồn tại mãi |
| S3Client/HTTP pool | Close client sau suite/context, close response streams per request | Dùng singleton đã close ở class test khác |
| Async executors | Shutdown khi context kết thúc | Giữ background stream task sau test cleanup |
| Scanner/outbox worker | Tắt nếu ngoài scope hoặc đợi terminal state nếu trong scope | Race với row/file mà test đang assert |

### Đếm tài nguyên ở mức nào cho phù hợp?

Một CI máy Windows có semantics xóa file đang mở khác Linux; nếu test chỉ dùng `Files.delete` để “chứng minh stream đã đóng”, kết quả có thể khác. Kết hợp **close tracking** ở adapter và end-to-end resource metrics; không dựa vào một hành vi OS như proof tuyệt đối.

Peak heap/RSS cũng bị nhiễu bởi JIT/GC/page cache. Với code path correctness, test trước hết assert không dùng `getBytes()/readAllBytes()` cho file lớn, không OOM, number-of-bytes và close; nếu muốn tiêu chí memory peak định lượng thì dùng container memory limit/profiling trên pipeline load riêng, không đặt ngưỡng bất khả thi trong unit CI.

### Ví dụ HTTP multipart request phát theo stream

JDK `java.net.http.HttpClient` cho phép truyền một `BodyPublisher` từ `InputStream`. Với multipart gồm một part, tạo body theo ba đoạn: header nhỏ, nguồn dữ liệu sinh theo stream, trailer nhỏ.

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.SequenceInputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.Collections;

String boundary = "it-boundary-" + UUID.randomUUID();
String header = "--" + boundary + "\r\n" +
    "Content-Disposition: form-data; name=\"file\"; " +
    "filename=\"large.bin\"\r\n" +
    "Content-Type: application/octet-stream\r\n\r\n";
String trailer = "\r\n--" + boundary + "--\r\n";
long testBytes = 16L * 1024 * 1024;

HttpRequest.BodyPublisher multipart =
    HttpRequest.BodyPublishers.ofInputStream(() -> {
        List<InputStream> parts = List.of(
            new ByteArrayInputStream(
                header.getBytes(StandardCharsets.UTF_8)),
            new GeneratedPatternInputStream(testBytes),
            new ByteArrayInputStream(
                trailer.getBytes(StandardCharsets.UTF_8)));
        return new SequenceInputStream(
            Collections.enumeration(parts));
    });

HttpRequest upload = HttpRequest.newBuilder()
    .uri(URI.create("http://127.0.0.1:" + serverPort +
        "/api/documents"))
    .header("Content-Type",
        "multipart/form-data; boundary=" + boundary)
    .timeout(Duration.ofMinutes(2))
    .POST(multipart)
    .build();

HttpResponse<String> response = HttpClient.newHttpClient()
    .send(upload, HttpResponse.BodyHandlers.ofString());
assertThat(response.statusCode()).isEqualTo(201);
```

**Điều kiện:** Đây là snippet trong một JUnit HTTP integration test; `serverPort` phải đến từ `@LocalServerPort`, `GeneratedPatternInputStream` từ mục 13, web server phải cho phép request 16 MiB, token/tenant auth phải được cấu hình nếu endpoint bảo vệ. `BodyPublishers.ofInputStream` không biết trước toàn bộ body length, nên HTTP framing có thể dùng chunked transfer theo protocol/transport; một số proxies chặn chunked uploads — cần test topology thực. Response JSON nhỏ có thể dùng `ofString()` mà không làm upload body bị giữ toàn bộ trong RAM tại test client.

Để test upload bị cắt, dùng input stream phát lỗi hoặc điều khiển socket/cancellation trong client và xác nhận **server** đã nhận phần body trước khi ngắt. Không dùng `ByteArrayResource` tạo toàn file 1 GiB để gọi một test “streaming” vì test client đã buffer quá nhiều.

### Mẫu lệnh chạy, không chạy trong nhiệm vụ viết tài liệu

Nếu dự án dùng Maven Failsafe và naming `*IT`:

```bash
./mvnw "-Dit.test=LocalBlobStoreIT" verify
./mvnw "-Dit.test=S3StreamStorageIT" verify
```

Nếu Gradle đã khai báo task `integrationTest`:

```bash
./gradlew integrationTest --tests "com.example.files.LocalBlobStoreIT"
./gradlew integrationTest --tests "com.example.files.S3StreamStorageIT"
```

Task/plugin/package phải có trong project thật. `verify` của Maven có thể chạy những bước khác trước Failsafe; `integrationTest` của Gradle không tự tồn tại trong mọi dự án. **Kiểm tra JUnit report: test methods đã executed**, không chỉ thấy build xanh/0 tests hoặc skipped.

## 29. Bài thực hành: chứng minh streaming, cleanup và nhất quán lưu trữ

**Bối cảnh:** Công ty vận hành Document API có các yêu cầu: tải lên tối đa 100 MiB mỗi file theo API thường; file lớn hơn dùng multipart/resumable flow; metadata trong PostgreSQL; storage S3-compatible; tài liệu cần scan trước khi download; người dùng chỉ xem file thuộc tenant của mình. Khách hàng có thể đóng kết nối giữa chừng, còn server/worker có thể bị restart.

### Bài 1 — Phân biệt ba kiểu “đã streaming”

Cho ba đoạn code:

```java
byte[] all = file.getBytes();
storage.upload(all);
```

```java
try (InputStream in = file.getInputStream()) {
    storage.copyWithSmallBuffer(in);
}
```

```java
// Browser trực tiếp PUT tới presigned URL của object storage.
// Backend nhận callback /complete sau khi client báo xong.
```

Hãy trả lời:

1. Đoạn nào giữ nội dung file trong một `byte[]` toàn phần?
2. Đoạn thứ hai có bảo đảm Servlet container chưa spool toàn file lên đĩa không?
3. Đoạn thứ ba backend có trực tiếp quản lý upload stream không?
4. Với presigned upload, điều gì phải xác minh trước khi đánh dấu DB READY?

**Đáp án định hướng:** (1) đoạn đầu buffer toàn file; (2) không, `MultipartFile` có thể nằm trên temp disk; (3) không, browser/S3 sở hữu byte transfer; (4) xác minh object key/version/size/hash/quota/ownership và scanner verdict theo contract, không tin client tự báo.

### Bài 2 — Local storage lớn và SHA-256

Triển khai `LocalBlobStore` dùng một buffer 64 KiB, `try-with-resources` và temp publication.

Yêu cầu:

- Tạo `GeneratedPatternInputStream` dài 48 MiB.
- Ghi vào `@TempDir`, assert size == 48 MiB.
- Đọc file lại bằng stream và tính SHA-256, so với digest adapter trả.
- Đảm bảo source `wasClosed() == true`.
- Không còn `.part` sau success, không tạo `byte[]` 48 MiB ở test.

**Đáp án định hướng:** Mục 8 và 13 cho cấu trúc. Nếu implementation dùng `readAllBytes()`, test có thể vẫn pass với 48 MiB nhưng vi phạm yêu cầu memory; cần review code path và stress test dưới memory limit khi kiểm chứng bounded-memory.

### Bài 3 — Lỗi đọc tại byte 256 KiB

Sử dụng `FailingAfterInputStream(256 * 1024)`:

1. Bắt `IOException` phát sinh từ input.
2. Xác minh source được close.
3. Kiểm tra storage root không có final blob hoặc temp `.part`.
4. Nếu có DB PENDING row, xác minh nó chuyển FAILED hoặc được reconciler xử lý.
5. Lặp lại với lỗi output (disk full/permission) và lỗi temp allocation.

**Đáp án định hướng:** Một adapter chỉ đóng stream trong happy path sẽ fail test này. Nếu cleanup ném ngoại lệ thứ hai, log/suppress đúng nguyên nhân gốc và báo cleanup failure rõ, không giả thành công. Không dựa vào `System.gc()` để dọn.

### Bài 4 — Upload qua HTTP thực và giới hạn parser

Chạy `@SpringBootTest(RANDOM_PORT)` với threshold spool xuống temp và giới hạn 8 MiB:

- Gửi 1 MiB multipart từ JDK HTTP client → expect 201, metadata READY, đọc lại bytes đúng.
- Gửi 9 MiB → expect 413 theo error contract, không có document READY.
- Test client disconnect **trước controller** và **sau khi storage bắt đầu copy** là hai scenarios khác; nêu cách điều phối để biết fault đã tới tầng nào.
- Kiểm tra file temp, DB rows và active streams trở về baseline sau request.

**Đáp án định hướng:** `MockMvc.multipart` không thay bài HTTP socket. Nếu parser từ chối request trước controller, application storage adapter chưa được gọi; chỉ có thể chứng minh parser/proxy cleanup. Muốn inject fault sau controller, dùng stream adapter/fault proxy hoặc endpoint hỗ trợ raw stream tương ứng.

### Bài 5 — Download 64 MiB và client hủy sau 4 MiB

Tạo document READY, dùng HTTP client đọc qua `ResponseExtractor`, tính SHA-256 trên stream.

Kịch bản A: đọc toàn bộ → length/hash đúng.

Kịch bản B: hủy sau 4 MiB → phía server phải đóng `InputStream` nguồn và không giữ worker/SDK connection mãi. Bổ sung một hook/probe đáng tin để ghi nhận callback đã kết thúc, thay vì sleep và kết luận theo status.

**Đáp án định hướng:** Exception từ `OutputStream.write` sau khi headers đã commit không cho phép server “trả JSON 500” cho cùng response. Đo canceled transfer, đóng nguồn và cho phép retry/resume theo contract.

### Bài 6 — Tính bất khả nguyên tử giữa DB và object storage

Điền trạng thái đúng cho các lỗi:

| Fault | DB sau lỗi | Storage sau lỗi | Hành động cần thiết |
|---|---|---|---|
| DB-A reserve thất bại | Không PENDING | Chưa tạo object | Không upload |
| Upload giữa chừng bị lỗi | PENDING/FAILED | Partial temp/parts | Cleanup, retry/FAILED |
| Object complete, DB-B READY rollback | PENDING | Object có thể tồn tại | Compensation/reconciler |
| READY commit, client response mất | READY | Object đã hoàn tất | Idempotency-Key/result lookup |
| Delete DB trước, S3 delete timeout | Row có thể mất | Object mồ côi | State DELETING + retry |

**Đáp án định hướng:** Không đặt cả filesystem/S3 trong PostgreSQL `@Transactional` rồi tuyên bố rollback tự xóa object. Hãy đưa ra recovery procedure có audit và giới hạn orphan age.

### Bài 7 — S3 multipart bị lỗi part thứ ba

Cho file 50 MiB, part size 8 MiB, một S3-compatible endpoint:

1. Create multipart session và upload part 1, 2.
2. Inject network timeout trong lúc upload part 3.
3. Không gọi Complete như thể mọi parts đã đủ.
4. Abort multipart best-effort; nếu abort thất bại, lưu cleanup task/rely lifecycle rule.
5. Ghi nhận uploadId, owner, tuổi và retry count (không đưa credentials vào logs).
6. Assert không có documents READY chỉ dựa vào hai parts.

**Đáp án định hướng:** Multipart không tự động xóa các parts khi app process chết. Cần lifecycle/abort policy; integration test nên đo object visibility và incomplete upload list/cleanup behavior theo provider.

### Bài 8 — Resume một file khi object đã thay đổi

Client tải 1 MiB đầu của version A rồi server lưu version B ở cùng key. Client gửi `Range: bytes=1048576-` và `If-Range: "etag-A"`.

Hãy mô tả response đúng và vì sao ghép nửa A + nửa B là lỗi. Thiết kế storage key/version strategy giúp resume nhất quán, test `206` đúng range và `416` khi range invalid.

**Đáp án định hướng:** Nếu validator không khớp, theo semantics conditional Range thường trả full representation 200 thay vì partial từ B; hoặc giữ immutable object version A khi policy cho phép. Không dùng multipart S3 ETag như SHA-256 của toàn file nếu không có hợp đồng như vậy.

### Bài 9 — Security: tên file, tenant và ZIP bomb

Thử upload với original filename `../../admin.csv`, tên Unicode rất dài, MIME khai là `image/png` nhưng nội dung không phải PNG, và ZIP có expanded size lớn gấp hàng nghìn lần compressed size.

Yêu cầu:

- Không có đường dẫn được ghi ngoài storage root.
- Filename lưu/hiển thị không làm lỗi `Content-Disposition`.
- Tệp không đúng format/scanner policy không được chuyển READY.
- Không trả body file của tenant B cho tenant A, kể cả khi user đoán document ID.
- Zip decompressor không vượt quota/time/depth và không tạo files ngoài root.

**Đáp án định hướng:** UUID storage key giảm traversal, nhưng cần kiểm tra ownership ở DB, path/symlink isolation, MIME/scan và quota sau giải nén. Một content type do client khai không phải bằng chứng nội dung an toàn.

### Bài 10 — Stress 12 downloads song song và 6 cancels

Với async executor và storage client pool có giới hạn:

1. Tạo 12 HTTP clients bắt đầu qua latch.
2. Sáu clients tải đủ, sáu clients hủy giữa chừng.
3. Chờ terminal state (download complete/cancel callback), không dùng sleep cố định.
4. Assert sáu downloads đầy đủ đúng hash; các requests bị hủy không để active streams/leased connections tăng mãi.
5. Gửi thêm hai downloads sau đó để kiểm tra pool vẫn phục vụ được.

**Đáp án định hướng:** Nếu chỉ đếm `active_streams` về 0, metric có thể decrement dù file descriptor chưa đóng. Kết hợp close tracking, pool metrics và subsequent requests.

### Bài 11 — Tách scan worker khỏi upload test

Document upload trả `202 Accepted` và lưu `PENDING_SCAN`, Kafka outbox chứa `DocumentUploaded`. Worker scan file bằng stream, quyết định READY/REJECTED.

Hãy chọn:

- Test upload chỉ cần PostgreSQL + storage + outbox, không nhất thiết chạy Kafka.
- Test worker cần Kafka/consumer và scanner stub hoặc engine thật tùy scope.
- Test full pipeline phải đợi event processing/terminal verdict; không coi outbox row đã được ghi là scanner hoàn tất.
- Khi scanner timeout, input stream được close, row không READY, retry policy rõ.

**Đáp án định hướng:** Đóng stream và transactional consistency phải được kiểm tra ở **mỗi consumer/adapter**, không suy từ HTTP upload đã đóng source.

### Bài 12 — Viết báo cáo coverage đủ căn cứ

Hoàn thiện mẫu:

```text
Requirement: FILE-STREAM-003
Test: DocumentFullPathIT.uploadThenDownloadLargeFile
Real:
  Spring Boot HTTP server RANDOM_PORT
  Servlet multipart parser
  Java storage adapter + S3 SDK
  MinIO Testcontainers
  PostgreSQL Testcontainers + transaction manager
Stimulus:
  Streamed multipart body 16 MiB with synthetic random documentId
Evidence:
  201 response; database READY; object Head length;
  GET response exact size + SHA-256
Excluded:
  Provider AWS S3 IAM/TLS production, antivirus live,
  Kafka outbox consumer, process kill, 1 GiB memory stress
Residual:
  In-flight upload cleanup after OS crash;
  SDK pool leak on client abort; multi-instance races;
  resumable Range across versions
```

**Đạt yêu cầu khi:** reviewer có thể trả lời *byte đi qua những tầng nào*, *stream nào được đóng khi lỗi*, *metadata được commit khi nào*, và *test này có/chưa có bằng chứng gì về object storage thật và worker*.

### Bảng nghiệm thu bài thực hành

| Nhóm tiêu chí | Bằng chứng bắt buộc |
|---|---|
| Data integrity | Size/hash trên source, stored object và HTTP download |
| Bounded memory | Không whole-file `byte[]`; generated stream + copy buffer có giới hạn |
| Resource lifecycle | Close trong success, read/write error, timeout và cancellation |
| Temp cleanup | Không còn partial temp/unfinished multipart không kiểm soát |
| HTTP | Multipart limit/413, response headers, streaming body thật |
| DB consistency | PENDING→READY/FAILED đúng transaction, reconciliation khi orphan |
| Storage | Local FS hoặc S3-compatible container thật theo scope |
| Authorization | Tenant ACL trước stream, filename/path/MIME policy |
| Concurrency | Multiple streams và cancels không làm cạn pool/threads |
| CI | Dynamic ports, `@TempDir`, fixtures riêng, executed reports |

## 30. Checklist trước khi đánh dấu integration test về file/stream hoàn tất

- [ ] Đã xác định ranh giới cần kiểm: HTTP parser, service copy, filesystem/S3, DB metadata, scanner hoặc full pipeline.
- [ ] Không dùng `getBytes()`/`readAllBytes()` cho file lớn trên application request path.
- [ ] Có buffer theo khối với kích thước hữu hạn; không khẳng định container/SDK cũng chỉ dùng đúng buffer đó.
- [ ] `MultipartFile` được hiểu đúng: parser có thể spool trước khi controller được gọi.
- [ ] Có quota/limit cho proxy, servlet, application và storage, không tin declared content length duy nhất.
- [ ] InputStream được close trong cả success và mọi nhánh exception đã kiểm chứng.
- [ ] OutputStream do application mở được close; servlet response output do container sở hữu không bị đóng sai.
- [ ] Stream cho `StreamingResponseBody` được mở trong callback, không trả reference tới stream đã close.
- [ ] Không giữ JDBC/JPA transaction xuyên một download kéo dài.
- [ ] Tính length và SHA-256 dựa trên **actual bytes** đã đọc và đối chiếu khi cần.
- [ ] Filename display và storage key tách biệt; không dùng original filename làm path.
- [ ] Filesystem root được cô lập, permissions/symlink/path traversal được kiểm tra theo threat model.
- [ ] Local upload dùng temp file và publish có kiểm soát; không công bố file đang ghi dở.
- [ ] Nếu cần atomic rename, hành vi khi filesystem không hỗ trợ được xử lý rõ ràng.
- [ ] Không coi close+rename là fsync/durability sau mất điện khi chưa có cơ chế tương ứng.
- [ ] Partial temp files được xóa khi exception và có recovery job nếu process bị kill.
- [ ] S3 `ResponseInputStream` được close/abort theo SDK, không để HTTP connection leak.
- [ ] S3 PUT từ stream có content length đúng hoặc dùng multipart transfer phù hợp.
- [ ] Multipart upload có abort/lifecycle cleanup, không để incomplete parts vô hạn.
- [ ] ETag S3 không mặc định là SHA-256 hoặc MD5 của object.
- [ ] HTTP 201/200 được đi kèm byte integrity/committed state oracle, không chỉ status.
- [ ] Source lỗi giữa download và client abort được test riêng; không mong server đổi status sau khi đã gửi headers.
- [ ] Async executor, request timeout, SDK connect/read/acquire timeouts và concurrent streams được giới hạn.
- [ ] Range/206/416/If-Range được thực thi đúng nếu server quảng cáo support.
- [ ] Khi resume, object version/validator bảo vệ không ghép bytes của hai phiên bản.
- [ ] Download kiểm tra tenant/owner và trạng thái scan READY trước khi mở storage stream.
- [ ] MIME/extension/zip bomb/malware policy được thực thi khi domain yêu cầu.
- [ ] PostgreSQL metadata và filesystem/S3 được xem là **hai commit domains**; không gọi một `@Transactional` là atomic across both.
- [ ] Có trạng thái PENDING/READY/FAILED/DELETING, compensation/reconciler khi storage/DB lệch.
- [ ] HTTP retry sau response lost dùng durable idempotency key nếu operation cần chống tạo file trùng.
- [ ] Scanner/outbox/Kafka chỉ được tuyên bố tested khi thực sự chạy consumer và có terminal oracle.
- [ ] Large-file fixture được sinh theo stream thay vì cấp phát mảng nhiều trăm MiB trong test.
- [ ] JUnit `@TempDir`, namespace object keys, DB fixture IDs và Kafka topic/consumer isolation được áp dụng.
- [ ] Spring TestContext không reuse connection tới container đã stop; mapped ports cấp động.
- [ ] Lỗi upload giữa chừng không để READY row hoặc object public sai; lỗi DB sau S3 complete được xử lý.
- [ ] Có test concurrent uploads/downloads, client cancellations và resource cleanup sau failures.
- [ ] Metrics/logging tách byte count, active streams, temp files, connections leased và orphan objects, không lộ PII/credentials.
- [ ] JUnit report xác nhận đúng các test methods đã chạy, không phải skipped/0 tests.
- [ ] Báo cáo nêu rõ các ranh giới chưa kiểm chứng: storage production, TLS/identity, CDN/proxy, scan engine, Kafka hoặc stress load.

## 31. Tổng kết

**Tệp lớn, stream và đóng tài nguyên sau xử lý** là bài toán tích hợp giữa nhiều hệ thống có semantics khác nhau. Java `try-with-resources`, copy theo buffer nhỏ và checksum là nền tảng, nhưng để đưa vào production cần hiểu multipart parser có thể spool, `StreamingResponseBody` chạy bất đồng bộ, S3 SDK có connection pool và multipart lifecycle, còn PostgreSQL metadata **không commit nguyên tử** với filesystem/object storage.

Một bộ integration test đáng tin phải có **byte-level oracle** (size và SHA-256), **resource-lifecycle oracle** (close khi thành công, exception, timeout, cancellation) và **consistency oracle** (READY/FAILED/partial object sau commit và crash). Hãy bắt đầu từ `@TempDir` và JUnit cho local streams, tiến tới HTTP socket thật và MinIO/PostgreSQL Testcontainers khi cần kiểm tra boundary mạng/lưu trữ, rồi bổ sung worker/Kafka hoặc provider contract khi chúng nằm trong phạm vi học tập.

**Câu hỏi tự đánh giá:** Nếu server đã trả 200 nhưng client nhận thiếu 10 MiB, làm sao biết file không hoàn chỉnh? Nếu object storage PUT xong nhưng DB commit thất bại, ai dọn object mồ côi? Nếu người dùng đóng socket khi đang tải S3 object, bao giờ `ResponseInputStream` được đóng và connection pool được trả lại? Nếu file 2 GiB đi qua `MultipartFile.getInputStream()`, có chắc reverse proxy/servlet container không từng spool toàn bộ file không? Câu trả lời đúng phải dựa trên **ranh giới tài nguyên và bằng chứng kiểm thử**, không chỉ vào tên API có chữ “stream”.
