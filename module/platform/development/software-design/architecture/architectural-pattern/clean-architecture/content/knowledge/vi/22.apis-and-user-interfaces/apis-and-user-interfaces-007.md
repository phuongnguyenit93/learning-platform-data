# Xử lý upload, download và streaming qua hợp đồng phù hợp với yêu cầu tài nguyên

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn hợp đồng buffered hoặc streaming theo kích thước, thời gian sống và cách sử dụng nội dung.
- Thiết kế input/output port không phụ thuộc MultipartFile, HttpServletResponse, Resource hay SDK lưu trữ.
- Giới hạn kích thước, xác minh loại nội dung và kiểm soát quyền truy cập.
- Stream dữ liệu theo luồng, quản lý đóng tài nguyên và xử lý lỗi giữa chừng.
- Kiểm thử use case bằng fake, adapter với storage/database thật và HTTP bằng test phù hợp.

## 1. Chọn hợp đồng theo đặc tính tài nguyên

Không phải mọi file đều cần streaming. Hợp đồng phải phản ánh **cách ứng dụng sử dụng nội dung**, không sao chép kiểu dữ liệu của framework.

| Nhu cầu | Hợp đồng phù hợp | Đánh đổi |
| --- | --- | --- |
| Avatar nhỏ, giới hạn chặt | byte[] hoặc nội dung đã giới hạn | Đơn giản, nhưng giữ toàn bộ file trong RAM |
| File lớn, xử lý tuần tự | InputStream/OutputStream qua port | RAM ổn định hơn; phải quản lý vòng đời stream |
| File rất lớn, client tải trực tiếp | Upload/download URL có thời hạn do adapter cấp | Giảm tải API server; cần xác thực quyền, expiry và hoàn tất upload |
| Tải tiếp từ vị trí cũ | Hợp đồng range với offset/length | Cần hỗ trợ HTTP 206, Content-Range và validator |
| Upload nhiều phần có thể tiếp tục | Use case/port quản lý session và part | Phức tạp hơn; phải xử lý part trùng, hết hạn và ghép file |

Buffered không mặc nhiên sai: nếu giới hạn file nhỏ và rõ, byte[] dễ kiểm thử, dễ retry và tránh lỗi vòng đời stream. Streaming không tự động tốt hơn: nếu downstream buộc phải buffer toàn bộ hoặc cần đọc lặp nhiều lần, lợi ích có thể mất đi.

Ví dụ xuyên suốt: người dùng tải tài liệu lên kho lưu trữ, sau đó tải xuống. Use case kiểm tra quyền và chính sách; adapter HTTP xử lý multipart/response; storage adapter xử lý filesystem hoặc object storage.

## 2. Hợp đồng ứng dụng: metadata và nội dung tách biệt

Các kiểu dưới đây thuộc application. Chúng dùng Java/JDK và không biết Spring MVC, Servlet, JPA hay S3 SDK.

~~~java
// application/UploadContent.java
package example.application;

import java.io.IOException;
import java.io.InputStream;

public interface UploadContent {
    String originalFilename();
    String declaredMediaType();
    long declaredSize();

    // Mỗi lần mở trả stream mới; caller chịu trách nhiệm đóng.
    InputStream openStream() throws IOException;
}
~~~

~~~java
// application/AssetContentStore.java
package example.application;

import java.io.IOException;
import java.io.InputStream;
import java.util.Optional;

public interface AssetContentStore {
    // Đọc hết source trước khi trả về; không giữ stream sau lời gọi.
    // Caller sở hữu và đóng source. Adapter phải giới hạn bytes thực đọc,
    // phát hiện định dạng từ nội dung và chỉ publish object hợp lệ.
    StoredContent put(
        String assetId, InputStream source,
        long maxBytes, String declaredMediaType
    ) throws IOException;

    Optional<OpenedContent> open(String assetId) throws IOException;
    void delete(String assetId) throws IOException;
}
~~~

~~~java
// application/StoredContent.java
package example.application;

public record StoredContent(
    long actualSize, String detectedMediaType, String checksum
) {}
~~~

~~~java
// application/OpenedContent.java
package example.application;

import java.io.InputStream;

public record OpenedContent(
    InputStream stream, long size, String mediaType, String etag
) implements AutoCloseable {
    public OpenedContent {
        java.util.Objects.requireNonNull(stream);
        if (size < 0 || mediaType == null || mediaType.isBlank()) {
            throw new IllegalArgumentException("INVALID_OPENED_CONTENT");
        }
    }

    @Override
    public void close() throws java.io.IOException {
        stream.close();
    }
}
~~~

**Quy ước vòng đời là một phần của port:** put tiêu thụ stream đồng bộ nhưng không đóng stream do caller sở hữu; open trả về stream mà caller phải đóng. Không giữ stream trong field singleton, không trả stream từ một transaction đã đóng nếu adapter cần session để đọc tiếp.

Không đưa MultipartFile, ServletOutputStream, Spring Resource, S3Object hoặc ResponseEntity vào hợp đồng. InputStream là API JDK, có thể chấp nhận ở một port chuyên về truyền nội dung; nếu ứng dụng cần môi trường non-blocking/reactive, hãy thiết kế hợp đồng tương ứng thay vì ép InputStream vào mọi trường hợp.

## 3. Upload: xác thực metadata, giới hạn bytes thật và lưu metadata

Giả định chính sách minh họa:

- Tối đa 20 MiB cho mỗi file.
- Chỉ nhận PDF và PNG.
- Tên file gốc chỉ dùng làm tên hiển thị; storage key do server sinh.
- Chủ sở hữu lấy từ principal đã xác thực, không lấy từ multipart field.

declaredSize và declaredMediaType do client cung cấp nên **không đáng tin**. Use case có thể từ chối sớm theo size khai báo, nhưng adapter vẫn phải giới hạn bytes thực đọc và kiểm tra nội dung (magic bytes/format, scan malware hoặc quarantine theo chính sách).

~~~java
// application/Asset.java
package example.application;

public record Asset(
    String id, String ownerId, String displayName,
    long size, String mediaType, String checksum
) {
    public Asset {
        if (id == null || id.isBlank()
            || ownerId == null || ownerId.isBlank()
            || size < 0 || mediaType == null || mediaType.isBlank()) {
            throw new IllegalArgumentException("INVALID_ASSET");
        }
    }
}
~~~

~~~java
// application/AssetCatalog.java
package example.application;

import java.util.Optional;

public interface AssetCatalog {
    void save(Asset asset);
    Optional<Asset> findById(String id);
}
~~~

~~~java
// application/AssetIdSource.java
package example.application;

public interface AssetIdSource {
    String nextId();
}
~~~

~~~java
// application/UploadAsset.java
package example.application;

import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;
import java.util.Objects;

public final class UploadAsset {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private final AssetContentStore contentStore;
    private final AssetCatalog catalog;
    private final AssetIdSource ids;

    public UploadAsset(
        AssetContentStore contentStore,
        AssetCatalog catalog,
        AssetIdSource ids
    ) {
        this.contentStore = Objects.requireNonNull(contentStore);
        this.catalog = Objects.requireNonNull(catalog);
        this.ids = Objects.requireNonNull(ids);
    }

    public String execute(String trustedOwnerId, UploadContent file)
            throws IOException {
        if (trustedOwnerId == null || trustedOwnerId.isBlank()) {
            throw new IllegalArgumentException("OWNER_REQUIRED");
        }
        if (file.declaredSize() < 1 || file.declaredSize() > MAX_BYTES) {
            throw new IllegalArgumentException("FILE_SIZE_NOT_ALLOWED");
        }
        String declaredType = file.declaredMediaType()
            .toLowerCase(Locale.ROOT);
        if (!declaredType.equals("application/pdf")
            && !declaredType.equals("image/png")) {
            throw new IllegalArgumentException("MEDIA_TYPE_NOT_ALLOWED");
        }

        String id = ids.nextId(); // Storage key do server sinh.
        StoredContent stored;
        try (InputStream input = file.openStream()) {
            stored = contentStore.put(
                id, input, MAX_BYTES, declaredType
            );
        }
        if (stored.actualSize() < 1 || stored.actualSize() > MAX_BYTES
            || (!"application/pdf".equals(stored.detectedMediaType())
                && !"image/png".equals(stored.detectedMediaType()))) {
            try {
                contentStore.delete(id);
            } catch (IOException cleanupFailure) {
                throw new IOException(
                    "REJECTED_UPLOAD_CLEANUP_FAILED", cleanupFailure
                );
            }
            throw new IllegalArgumentException("CONTENT_NOT_ALLOWED");
        }
        // Không tin size/type khai báo: dùng kết quả adapter đã kiểm tra.
        Asset asset = new Asset(
            id, trustedOwnerId, safeDisplayName(file.originalFilename()),
            stored.actualSize(), stored.detectedMediaType(),
            stored.checksum()
        );
        try {
            catalog.save(asset);
        } catch (RuntimeException metadataFailure) {
            // Best-effort compensation; object store và DB không chung
            // transaction. Orphan cleanup vẫn cần cơ chế đối soát.
            try {
                contentStore.delete(id);
            } catch (IOException cleanupFailure) {
                metadataFailure.addSuppressed(cleanupFailure);
            }
            throw metadataFailure;
        }
        return id;
    }

    private static String safeDisplayName(String name) {
        if (name == null || name.isBlank()) return "download";
        String leaf = name.replace('\\', '/');
        leaf = leaf.substring(leaf.lastIndexOf('/') + 1);
        leaf = leaf.replaceAll("[\\p{Cntrl}]", "_");
        return leaf.length() > 120 ? leaf.substring(0, 120) : leaf;
    }
}
~~~

Đoạn code minh họa dùng AssetIdSource do application sở hữu và được inject; không tự tạo ID hoặc đọc environment trong use case. safeDisplayName chỉ làm sạch tên hiển thị, **không** dùng tên client làm đường dẫn hoặc object key.

**Lưu ý tính nhất quán:** database catalog và object storage thường không nằm trong cùng transaction. Nếu lưu object thành công nhưng ghi metadata thất bại, thao tác xóa bù có thể cũng thất bại. Hệ thống cần trạng thái upload (PENDING/AVAILABLE), outbox hoặc job đối soát object mồ côi tùy mức bảo đảm; không tuyên bố hai hệ thống đã commit nguyên tử chỉ vì có try/catch.

## 4. HTTP upload adapter: multipart chỉ là chi tiết giao tiếp

Spring controller chuyển MultipartFile thành UploadContent. Use case không cần biết multipart boundary, servlet request hay Spring type.

~~~java
// adapter/http/AssetController.java — phần upload
@PostMapping(
    value = "/assets",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
public ResponseEntity<?> upload(
        @RequestPart("file") MultipartFile file,
        Principal principal
) throws IOException {
    if (principal == null) {
        return ResponseEntity.status(401).build();
    }
    UploadContent content = new UploadContent() {
        public String originalFilename() {
            return file.getOriginalFilename();
        }
        public String declaredMediaType() {
            return file.getContentType() == null
                ? "" : file.getContentType();
        }
        public long declaredSize() {
            return file.getSize();
        }
        public InputStream openStream() throws IOException {
            return file.getInputStream();
        }
    };
    String id = uploadAsset.execute(principal.getName(), content);
    return ResponseEntity.created(URI.create("/assets/" + id)).build();
}
~~~

Đây là fragment trong controller đã được inject UploadAsset. principal.getName() chỉ đúng khi security configuration ánh xạ subject thành owner ID ổn định; không dùng một field ownerId trong multipart body để thay thế principal.

**Giới hạn cần cấu hình ở cả hai lớp:**

- Reverse proxy, servlet/container và multipart parser phải có giới hạn request/file size và timeout phù hợp; nếu container đã buffer file trước controller thì stream trong use case không loại bỏ được phần buffer đó.
- Use case/adapter vẫn kiểm tra kích thước thực đọc, vì header và multipart metadata có thể sai.
- Tên file, extension và Content-Type từ client đều không đáng tin; kiểm tra chữ ký nội dung, allowlist và scan/quarantine theo mức rủi ro.
- Không lưu file trực tiếp vào web root hoặc tạo đường dẫn từ tên client; tránh path traversal, file overwrite và thực thi nội dung.
- Giới hạn số upload đồng thời, tổng quota theo owner và tốc độ truyền để chống cạn RAM/disk/bandwidth.

## 5. Download: kiểm tra quyền trước khi mở nội dung

Use case tải xuống cần kiểm tra asset tồn tại và actor có quyền đọc. Chỉ sau đó mới yêu cầu storage mở stream.

~~~java
// application/DownloadAsset.java
package example.application;

import java.io.IOException;
import java.util.Objects;

public final class DownloadAsset {
    private final AssetCatalog catalog;
    private final AssetContentStore contentStore;

    public DownloadAsset(
        AssetCatalog catalog, AssetContentStore contentStore
    ) {
        this.catalog = Objects.requireNonNull(catalog);
        this.contentStore = Objects.requireNonNull(contentStore);
    }

    public DownloadFile execute(String actorId, String assetId)
            throws IOException {
        Asset asset = catalog.findById(assetId)
            .orElseThrow(() -> new AssetNotFound());
        if (!asset.ownerId().equals(actorId)) {
            // Có thể trả cùng kết quả NOT_FOUND để không tiết lộ tồn tại.
            throw new AssetNotFound();
        }
        OpenedContent content = contentStore.open(assetId)
            .orElseThrow(() -> new AssetNotFound());
        return new DownloadFile(
            asset.displayName(), content.mediaType(),
            content.size(), content.etag(), content.stream()
        );
    }

    public record DownloadFile(
        String filename, String mediaType,
        long size, String etag, java.io.InputStream stream
    ) implements AutoCloseable {
        public DownloadFile {
            java.util.Objects.requireNonNull(stream);
            if (size < 0 || mediaType == null || mediaType.isBlank()) {
                throw new IllegalArgumentException("INVALID_DOWNLOAD");
            }
        }

        @Override
        public void close() throws IOException {
            stream.close();
        }
    }
}
~~~

~~~java
// application/AssetNotFound.java
package example.application;

public final class AssetNotFound extends RuntimeException {
    public AssetNotFound() {
        super("ASSET_NOT_FOUND");
    }
}
~~~

Với hệ thống có chia sẻ tài liệu theo nhóm, thay phép so sánh owner đơn giản bằng policy/port kiểm tra quyền. **Không** cấp URL công khai chỉ dựa vào việc client biết asset ID.

### HTTP download streaming

~~~java
// adapter/http/AssetController.java — phần download
@GetMapping("/assets/{id}/content")
public void download(
        @PathVariable String id,
        Principal principal,
        HttpServletResponse response
) throws IOException {
    if (principal == null) {
        response.setStatus(401);
        return;
    }
    try (var file = downloadAsset.execute(principal.getName(), id)) {
        response.setContentType(file.mediaType());
        response.setContentLengthLong(file.size());
        response.setHeader("ETag", file.etag());
        response.setHeader(
            "Content-Disposition",
            ContentDisposition.attachment()
                .filename(file.filename(), StandardCharsets.UTF_8)
                .build().toString()
        );
        response.setHeader("X-Content-Type-Options", "nosniff");
        file.stream().transferTo(response.getOutputStream());
    }
}
~~~

Đoạn này ghi tuần tự vào response output stream, không tạo byte[] chứa toàn bộ file. try-with-resources đóng stream kể cả khi client ngắt kết nối hoặc copy phát sinh IOException. Trong thực tế, tên file cần được encode theo Content-Disposition đúng chuẩn và kiểm soát ký tự; không tự ghép header từ chuỗi không tin cậy.

Khi response đã bắt đầu gửi, lỗi giữa chừng thường không thể đổi thành JSON error response sạch sẽ; server phải đóng stream/ghi log correlation ID và client có thể nhận nội dung thiếu. Không retry ghi tiếp vào cùng response sau khi kết nối đã hỏng.

## 6. Range, resumable upload và URL trực tiếp là hợp đồng riêng

**HTTP Range** hữu ích cho video, file lớn hoặc tải tiếp. Khi hỗ trợ, adapter cần parse Range, kiểm tra range hợp lệ và trả 206 Partial Content, Content-Range, Accept-Ranges cùng ETag/If-Range theo semantics HTTP. Port storage có thể cung cấp openRange(id, offset, length); không nên giả vờ hỗ trợ range bằng cách đọc toàn bộ file rồi bỏ phần đầu.

**Resumable upload** cần session ID, part number/offset, checksum từng part, giới hạn tổng size, expiry và thao tác complete/abort. Đây là một nhóm use case và port rõ ràng; một InputStream đơn không tự tạo ra khả năng tiếp tục upload.

Với file rất lớn, adapter có thể cấp **presigned URL** có thời hạn:

1. Use case xác thực actor và tạo upload intent với size/type/quota.
2. Storage adapter cấp URL giới hạn object key, method và expiry.
3. Client upload trực tiếp lên object storage.
4. Client gọi complete; use case xác minh object tồn tại, size, checksum và trạng thái scan trước khi đánh dấu AVAILABLE.

Presigned URL là một capability tạm thời, cần giới hạn quyền và thời gian. Không ghi URL/token bí mật vào log; không đánh dấu file được phép tải chỉ vì client báo upload thành công.

## 7. Kiểm thử tập trung theo hợp đồng

### Unit test use case upload

~~~java
@Test
void rejectsOversizeBeforeOpeningStream() {
    var store = new FakeAssetContentStore();
    var catalog = new FakeAssetCatalog();
    var useCase = new UploadAsset(store, catalog, () -> "a-1");
    var content = new TestUploadContent(
        "report.pdf", "application/pdf", 30L * 1024 * 1024
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> useCase.execute("owner-1", content)
    );
    assertEquals(0, content.openCount());
    assertEquals(0, store.putCount());
}
~~~

Test này kiểm tra giới hạn khai báo và bảo đảm use case không mở stream khi file đã vượt mức. Một test khác cần xác minh adapter từ chối khi **bytes thực đọc** vượt giới hạn dù declaredSize nhỏ.

### Ma trận kiểm thử tối thiểu

| Lớp | Ca kiểm thử có giá trị |
| --- | --- |
| **Upload use case** | Size khai báo quá lớn; media type ngoài allowlist; actor thiếu; metadata save lỗi; cleanup lỗi |
| **Storage adapter** | Đọc hết stream; đếm bytes thực; checksum; phát hiện loại nội dung; đóng/không đóng stream đúng contract; lỗi giữa chừng |
| **Download use case** | Không tồn tại; sai owner không mở storage; stream metadata đúng; caller đóng stream |
| **HTTP adapter** | Multipart sai/thiếu; principal thiếu; 201/401/4xx; Content-Type, length, disposition, ETag |
| **Streaming** | File lớn được copy tuần tự; client disconnect; storage timeout; không buffer toàn bộ vào heap |
| **Range** | Offset/length biên; 206 và Content-Range; If-Range/ETag; range không hợp lệ |
| **Object storage** | URL hết hạn; upload chưa complete; checksum sai; orphan cleanup; quyền URL không vượt scope |

Adapter integration test nên dùng filesystem tạm hoặc object storage emulator/Testcontainers phù hợp. Test HTTP dùng MockMvc/WebTestClient tùy stack; **không mock MultipartFile/ServletOutputStream trong domain test** vì domain không biết các kiểu đó.

## 8. Checklist thiết kế

- [ ] Chọn buffered, stream, range hay presigned upload dựa trên size và cách dùng.
- [ ] Hợp đồng chỉ dùng kiểu application/JDK; không lộ framework hoặc SDK storage.
- [ ] Xác định rõ ai mở và ai đóng stream; port có tiêu thụ đồng bộ hay giữ stream không.
- [ ] Giới hạn request, size khai báo **và** số bytes thực; quota và concurrency.
- [ ] Kiểm tra media type bằng nội dung, không chỉ extension/header.
- [ ] Storage key do server tạo; tên file chỉ là metadata đã làm sạch.
- [ ] Kiểm tra quyền trước khi đọc hoặc cấp URL.
- [ ] Không giả định object storage và database cùng transaction; có compensation/reconciliation hoặc trạng thái upload.
- [ ] Download đóng stream khi thành công, lỗi hoặc client ngắt kết nối.
- [ ] Nếu hỗ trợ Range/resumable, định nghĩa contract riêng và test đúng semantics.
- [ ] Có unit test use case, adapter integration test và HTTP streaming test.

## Ghi nhớ

**Hợp đồng upload/download phải mô tả đúng nhu cầu tài nguyên và vòng đời dữ liệu.** Dùng byte[] cho nội dung nhỏ có giới hạn; dùng stream cho nội dung lớn; dùng range hoặc presigned URL khi yêu cầu truy cập/tải trực tiếp đòi hỏi. Application kiểm tra quyền và chính sách, port mô tả năng lực lưu/đọc, adapter xử lý HTTP và storage cụ thể.

Streaming chỉ an toàn khi giới hạn bytes thực, kiểm tra nội dung, quản lý stream, xử lý lỗi và bảo vệ quyền truy cập được thiết kế rõ. Kiểm thử theo từng ranh giới giúp thay storage hoặc HTTP framework mà không kéo chi tiết đó vào use case.
