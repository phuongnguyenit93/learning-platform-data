# Kiểm tra luồng tạo, đọc, cập nhật và xóa tệp qua adapter

## Mục tiêu học tập

Một người dùng tải tệp hóa đơn lên ứng dụng. API trả `201 Created`, nhưng khi đọc lại thì tệp rỗng; khi cập nhật, bản cũ bị xóa trước khi bản mới ghi xong; khi xóa, metadata trong PostgreSQL biến mất nhưng object vẫn còn trong storage; hoặc một người dùng khác có thể đoán ID để tải về tài liệu không thuộc quyền sở hữu. Những lỗi này xuất hiện do **luồng tệp đi qua nhiều ranh giới độc lập**: HTTP multipart, kiểm tra dữ liệu, service, metadata database, adapter lưu trữ và đôi khi một object store qua network.

Bài này thuộc chương **Tệp và lưu trữ** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu là kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Sau khi học, bạn có thể:

- Mô tả chính xác **tạo (create), đọc (read), cập nhật/replace (update) và xóa (delete)** tệp qua một `StorageAdapter`, từ HTTP request đến bytes thật trong storage.
- Phân biệt **nội dung tệp (blob/object)** với **metadata** như chủ sở hữu, tenant, tên hiển thị, content type, checksum và version.
- Xây dựng hợp đồng adapter để service có thể làm việc với local filesystem hoặc S3-compatible object storage mà không phụ thuộc chi tiết provider.
- Kiểm thử bằng chứng sau từng thao tác: bytes, checksum, size, metadata, HTTP headers, phân quyền, version và trạng thái storage.
- Hiểu vì sao transaction PostgreSQL **không tự rollback thao tác file/object**; thiết kế staging, bất biến, cleanup job, outbox và reconciliation cho lỗi thành công một phần.
- Viết integration test qua Spring MVC + service + JPA/PostgreSQL Testcontainers + adapter thực; dùng `@TempDir` hoặc storage service test được cô lập khi thích hợp.
- Kiểm soát các rủi ro path traversal, file name injection, MIME giả, upload quá lớn, ZIP bomb, symlink, IDOR, signed URL và lỗi đọc/ghi giữa chừng.
- Tổ chức fixture và cleanup đáng tin cậy cho CI, kể cả với upload đồng thời hoặc storage API bất đồng bộ.

## 1. Tệp không chỉ là một hàng database

Hãy xét API tài liệu có ba lớp dữ liệu:

1. **Logical file/resource:** một file ID ổn định như `9f...`, được client sử dụng và kiểm phân quyền.
2. **Metadata:** tenant, owner, display name, content type, byte length, SHA-256, version, trạng thái ACTIVE/DELETING/DELETED và storage key hiện hành.
3. **Blob:** chuỗi bytes thực tế nằm trên local filesystem, S3/MinIO hoặc storage provider.

Ví dụ metadata:

~~~json
{
  "id": "43d9d558-7c36-4b71-a82c-bd97552cc750",
  "fileName": "hoa-don-thang-12.pdf",
  "contentType": "application/pdf",
  "size": 98124,
  "sha256": "d0b4e4f30f09bcd3...",
  "version": 0,
  "status": "ACTIVE"
}
~~~

Giá trị SHA-256 ở đây chỉ là **minh họa rút gọn**; thực tế digest SHA-256 dạng hex thường có 64 ký tự.

Storage key nội bộ có thể là:

~~~text
45bb358f-9fa9-4981-9905-f509e96568fa.blob
~~~

**Không dùng file name do client cung cấp làm storage key hoặc đường dẫn vật lý.** Tên người dùng gửi có thể trùng nhau, chứa `../`, dấu phân cách của hệ điều hành, Unicode bất thường, tên thiết bị đặc biệt hoặc ký tự khiến HTTP header không an toàn. Storage key phải được sinh ở phía server và được coi là opaque internal identifier.

### Những trạng thái thành công khác nhau

| Quan sát | Thực sự chứng minh | Chưa chứng minh |
| --- | --- | --- |
| Controller trả `201` | HTTP path đã trả status đó | Bytes đã lưu đúng, DB commit, đọc lại được |
| Repository `save()` được gọi | Có ý định ghi metadata | DB thực sự commit chưa |
| Adapter `put()` được gọi | Có ý định lưu blob | Provider đã nhận đủ bytes/chưa |
| Adapter trả receipt | Adapter đã báo write success | DB metadata trỏ đúng key chưa |
| Storage `HEAD` hoặc `exists` trả true | Key có object theo contract | Nội dung và checksum đúng chưa |
| GET trả `200` | Response download bắt đầu/đã được dựng | Nội dung stream có khớp bytes upload không |
| DELETE trả `202` | Hệ thống chấp nhận yêu cầu xóa | Blob đã được xóa vật lý chưa |

Khi xây test, hãy assert ở **hai lớp trở lên** (API + database + storage) để một mock hay trạng thái sai không vô tình làm bài test xanh.

## 2. Luồng CRUD cần kiểm qua adapter

Ví dụ API:

| Operation | HTTP | Điều kiện | Hành vi đích |
| --- | --- | --- | --- |
| Create | `POST /api/files` multipart | User có quyền upload, byte stream hợp lệ | Ghi blob key mới, commit metadata, trả ID/ETag |
| Read metadata | `GET /api/files/{id}/metadata` | User có quyền đọc resource | Trả metadata công khai đúng, không lộ storage key |
| Download | `GET /api/files/{id}/content` | Cùng quyền đọc resource | Trả chính xác bytes và headers an toàn |
| Update content | `POST /api/files/{id}/revisions` multipart + `If-Match` | Owner có quyền ghi, version không stale | Ghi blob key mới, atomically đổi metadata pointer, cleanup key cũ |
| Delete | `DELETE /api/files/{id}` + `If-Match` | Owner có quyền xóa, version hợp lệ | Logical delete rồi cleanup vật lý, trả `202 Accepted` |
| Check deletion status | `GET /api/files/{id}/deletion` (tùy contract) | Owner/admin | Theo dõi xóa hoàn tất hay đang retry |

HTTP `POST /{id}/revisions` là lựa chọn minh họa để tránh nhầm hỗ trợ multipart PUT của các HTTP stacks khác nhau. Nếu API dùng `PUT /{id}/content` và body byte stream thay vì multipart, vẫn cần test cùng bất biến về byte content, version và side effects.

### Một state machine tối thiểu

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Commit metadata sau put blob
    ACTIVE --> ACTIVE: Replace: ghi blob mới và đổi key/version
    ACTIVE --> DELETING: Chấp nhận DELETE
    DELETING --> DELETED: Xóa blob đã xác nhận
    DELETING --> DELETING: Delete tạm lỗi / retry
    DELETED --> [*]
~~~

Ở ví dụ, API coi `DELETING` và `DELETED` là không còn tải được nội dung. Xóa vật lý có thể xảy ra sau; do đó HTTP `202` chính xác hơn việc tuyên bố xóa vật lý đã xong. Nếu sản phẩm công bố `204 No Content` sau khi xóa đồng bộ hoàn tất, test cần kiểm blob thực sự biến mất trước response.

## 3. Kiến trúc xuyên suốt: HTTP → service → adapter → storage

~~~mermaid
flowchart LR
    C["HTTP client"] --> M["Spring MVC multipart controller"]
    M --> S["FileApplicationService"]
    S --> R["FileMetadataRepository"]
    R --> D["PostgreSQL"]
    S --> A["BlobStorageAdapter"]
    A --> L["Private filesystem root"]
    A -. "Production alternative" .-> O["S3-compatible object store"]
    S --> J["Cleanup job / outbox"]
    J --> W["Cleanup worker"]
    W --> A
~~~

Điểm chủ đích của thiết kế:

- Controller quyết định HTTP transport, authentication/principal, request fields và public response.
- Service kiểm quyền/tenant, workflow, optimistic version, trình tự metadata–blob và error mapping.
- Repository làm việc với metadata database bằng transaction cục bộ.
- Adapter chỉ thực hiện **byte operations**: put, open, delete, exists/head nếu cần; không biết HTTP principal hoặc JPA entity.
- Cleanup worker hoàn tất thao tác không atomic giữa SQL và external storage.
- Local storage và S3 adapter cùng tuân một contract, nhưng test cần kiểm đặc tính riêng của từng implementation.

Nếu mọi thứ dồn vào controller với `Files.write(...)` và một câu `repository.save(...)`, unit test rất khó phát hiện các lỗi partial success, duplicate và security.

## 4. Định nghĩa hợp đồng StorageAdapter

Lựa chọn một interface đủ nhỏ để thay implementation:

~~~java
import java.io.IOException;
import java.io.InputStream;

public interface BlobStorage {

    StoredBlob put(InputStream source, long maxBytes)
            throws IOException;

    InputStream open(String storageKey) throws IOException;

    boolean exists(String storageKey) throws IOException;

    void delete(String storageKey) throws IOException;
}

public record StoredBlob(
        String storageKey,
        long sizeBytes,
        String sha256
) {}
~~~

### Semantics cần ghi rõ

| Method | Contract | Test |
| --- | --- | --- |
| `put` | Đọc toàn bộ stream trong giới hạn, ghi object mới với key **do adapter sinh**, trả key/size/SHA-256 của bytes đã ghi | Upload bytes có dấu null/Unicode và đối chiếu digest |
| `open` | Mở read stream tại key hợp lệ; throw lỗi khi object không có hoặc không đọc được | Download byte-for-byte, missing blob |
| `exists` | Trả có/không theo storage semantics | Sau put, sau delete; không dùng làm bằng chứng checksum |
| `delete` | Idempotent: gọi lại cùng key không gây lỗi khi object đã vắng theo contract đã chọn | Xóa hai lần và quan sát state |
| Bất kỳ method nào | Chỉ nhận storage key nội bộ hợp lệ, không cho directory escape | `../`, absolute path, backslash, symlink |

**Không** để adapter nhận `MultipartFile` trực tiếp nếu muốn tái sử dụng từ consumer, import job hoặc HTTP khác. Multipart là loại dữ liệu ở Spring MVC boundary; adapter nên nhận `InputStream`/`byte[]`/`Path` hoặc một abstraction stream do hệ thống chọn.

### Định nghĩa rõ những gì interface không cam kết

- `put` và `delete` **không** nằm trong transaction PostgreSQL.
- `exists` có thể không thích hợp để quyết định race trong môi trường concurrency; không dùng `exists=false` rồi `put` làm lock phân tán.
- Việc mở stream thành công không bảo đảm client nhận đủ bytes nếu connection bị ngắt khi truyền.
- Cách S3 trả lỗi `403/404`, timeout, multipart upload và versioning phải được adapter diễn dịch rõ; không tự thay bằng `FileNotFoundException` cho mọi lỗi.
- Nếu storage có encryption, retention/object lock hoặc versioning, contract cần nói rõ xóa một key có nghĩa gì.

## 5. Quy định dữ liệu được phép tải lên

Định nghĩa contract ví dụ:

- File tối đa **10 MiB** (10 × 1.024 × 1.024 bytes).
- Không chấp nhận zero-byte file trong use case này.
- Chỉ cho phép PDF/PNG theo **policy nghiệp vụ**.
- Tên hiển thị tối đa 180 ký tự sau khi normalize, không dùng làm path.
- Dữ liệu lưu dưới key server-generated `{UUID}.blob`; không trùng tên hiển thị vẫn có thể tồn tại.
- `sha256` tính từ **bytes thật** adapter đã nhận, không tin checksum client tự khai.
- API download luôn trả `Content-Disposition: attachment` và `X-Content-Type-Options: nosniff`; chọn content type một cách tin cậy.
- Bắt buộc xác thực/ủy quyền theo tenant/owner.

### Không nhầm MIME client khai với nội dung thực

Một request có thể gửi:

~~~http
POST /api/files HTTP/1.1
Content-Type: multipart/form-data; boundary=...
Authorization: Bearer ...
~~~

Một part:

~~~text
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

%PDF-...
~~~

`MultipartFile.getContentType()` là **khai báo của client**, không chứng minh nội dung thực là PDF. Khi cần bảo vệ, phải kiểm magic bytes/định dạng (và có thể antivirus/sandbox, giải nén an toàn) trên nội dung đã nhận. Không tin phần mở rộng tên tệp hoặc MIME để quyết định file an toàn.

### Ba lớp giới hạn kích thước

1. Gateway/reverse proxy hoặc server connector giới hạn request size.
2. Spring multipart config đặt ngưỡng upload; nếu bị từ chối trước controller, test phải kiểm HTTP error của layer này.
3. Storage adapter **đếm bytes thực khi stream**, không chỉ tin `Content-Length`/`MultipartFile.getSize()`.

Ví dụ cấu hình:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB

app:
  storage:
    root: /var/private-files
    max-bytes: 10485760
~~~

`10MB` của một số thư viện có thể biểu diễn đơn vị khác tùy syntax/runtime; số `10485760` bên trên là ngưỡng 10 MiB chính xác dùng trong ví dụ. Test nên xác minh byte boundary cụ thể `max-1`, `max` và `max+1` qua service/adapter; HTTP layer có thể từ chối trước khi vào adapter.

## 6. Local filesystem adapter thực: ghi theo file tạm và đổi tên

Adapter dùng private directory, random key, file tạm trong cùng filesystem và `ATOMIC_MOVE` để tránh lộ object chưa ghi xong. Code Java 17 minh họa:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

final class LocalBlobStorage implements BlobStorage {
    private final Path root;

    LocalBlobStorage(Path configuredRoot) throws IOException {
        Files.createDirectories(configuredRoot);
        // Directory phải thuộc quyền sở hữu private của service.
        root = configuredRoot.toRealPath(
                LinkOption.NOFOLLOW_LINKS);
    }

    @Override
    public StoredBlob put(InputStream source, long maxBytes)
            throws IOException {
        if (source == null || maxBytes <= 0) {
            throw new IllegalArgumentException(
                    "Invalid stream/limit");
        }

        String key = UUID.randomUUID() + ".blob";
        Path target = pathFor(key);
        Path temp = Files.createTempFile(
                root, "upload-", ".part");

        long count = 0;
        MessageDigest digest = sha256();

        try {
            try (OutputStream output = Files.newOutputStream(
                    temp, StandardOpenOption.WRITE)) {

                byte[] buffer = new byte[8192];
                int n;
                while ((n = source.read(buffer)) != -1) {
                    if (n == 0) {
                        continue;
                    }
                    if (n > maxBytes - count) {
                        throw new FileTooLargeException();
                    }

                    output.write(buffer, 0, n);
                    digest.update(buffer, 0, n);
                    count += n;
                }
            }

            if (count == 0) {
                throw new EmptyFileException();
            }

            // Same-directory atomic move: fail closed nếu
            // filesystem không hỗ trợ yêu cầu này.
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE);

            return new StoredBlob(
                    key, count,
                    HexFormat.of().formatHex(digest.digest()));

        } finally {
            // Khi move thành công, temp đã không còn.
            Files.deleteIfExists(temp);
        }
    }

    @Override
    public InputStream open(String storageKey)
            throws IOException {
        return Files.newInputStream(
                pathFor(storageKey),
                LinkOption.NOFOLLOW_LINKS);
    }

    @Override
    public boolean exists(String storageKey)
            throws IOException {
        return Files.isRegularFile(
                pathFor(storageKey),
                LinkOption.NOFOLLOW_LINKS);
    }

    @Override
    public void delete(String storageKey)
            throws IOException {
        Files.deleteIfExists(pathFor(storageKey));
    }

    private Path pathFor(String key) {
        if (key == null
                || !key.matches(
                    "[0-9a-fA-F-]{36}\\.blob")) {
            throw new IllegalArgumentException(
                    "Invalid storage key");
        }

        Path result = root.resolve(key).normalize();
        if (!result.getParent().equals(root)) {
            throw new IllegalArgumentException(
                    "Key escapes storage root");
        }
        return result;
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                    "SHA-256 not installed", ex);
        }
    }
}

class FileTooLargeException extends RuntimeException {}
class EmptyFileException extends RuntimeException {}
~~~

### Những giả định phải hiểu trước khi dùng production

- Root là thư mục **private do service kiểm soát**, không có user/process không tin cậy nào được tạo symlink/đổi tên file bên trong. Kiểm tra key và `NOFOLLOW_LINKS` cho read giúp hạn chế path traversal/symlink, nhưng không thay thế phân quyền filesystem/OS.
- `ATOMIC_MOVE` chỉ atomic nếu filesystem/FS provider hỗ trợ; API có thể có hành vi khác nhau đối với target đã tồn tại. Vì key UUID được sinh mới, collision rất hiếm, nhưng production cần chính sách xử lý key collision/`FileAlreadyExistsException` rõ, **không** ghi đè object một cách cố ý. Test path failure và collision trong adapter nếu tính bất biến write-once là yêu cầu.
- Atomic rename **không đồng nghĩa durable fsync** sau power loss; độ bền disk đòi hỏi fsync file/directory theo OS/filesystem nếu SLA yêu cầu. Trên object store, không thể dùng local `Files.move` mà cần upload hoàn chỉnh/multipart-finalize và policy riêng.
- File tạm bị xóa trong `finally` kể cả khi quá lớn/empty/move lỗi. Process kill giữa chừng có thể để lại `upload-*.part`; cần sweep có điều kiện tuổi.
- `deleteIfExists` được chọn là idempotent theo contract nhưng chỉ xóa **key do service sinh**. Nếu symlink xuất hiện tại key do attacker có quyền ghi vào root, vấn đề chính là quyền truy cập thư mục; không expose root qua static file serving.
- Nếu cần bảo toàn stream caller ownership, contract `put` chỉ tiêu thụ stream, caller chịu trách nhiệm đóng source; `MultipartFile`/controller/service đóng stream bằng try-with-resources.

### Test adapter riêng trước khi test HTTP

Với `@TempDir Path root` và instance `LocalBlobStorage(root)`:

- Upload `byte[]{0,1,2,-1}`: nhận size 4, digest đúng, `open` đọc đủ 4 bytes.
- Upload zero bytes: `EmptyFileException`, không còn `*.part` và `*.blob`.
- Upload lớn hơn ngưỡng: `FileTooLargeException`, không có blob “nửa file”.
- Read key chưa tồn tại: `NoSuchFileException` hoặc exception thống nhất do adapter dịch.
- Delete cùng key hai lần: không throw, `exists=false`.
- Read `../secrets`, `/etc/passwd`, `..\\..\\secret`: từ chối trước khi truy cập filesystem.
- Simulate move failure: không để blob đích trông có vẻ hoàn chỉnh; dọn staging theo contract.

**Những test này kiểm filesystem adapter thật**; không phải mock `BlobStorage`. Chúng kiểm đặc tính local nhưng **không** chứng minh adapter S3 tương đương.

## 7. PostgreSQL metadata và trạng thái xóa

Schema mẫu:

~~~sql
CREATE TABLE stored_files (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    owner_sub VARCHAR(120) NOT NULL,
    display_name VARCHAR(180) NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    storage_key VARCHAR(100) NOT NULL UNIQUE,
    size_bytes BIGINT NOT NULL CHECK (size_bytes > 0),
    sha256 CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE','DELETING','DELETED')),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_files_owner
    ON stored_files(tenant_id, owner_sub, status);

CREATE TABLE blob_cleanup_jobs (
    job_id UUID PRIMARY KEY,
    file_id UUID NOT NULL REFERENCES stored_files(id),
    blob_key VARCHAR(100) NOT NULL,
    job_type VARCHAR(20) NOT NULL
        CHECK (job_type IN ('REPLACE_OLD','DELETE_FILE')),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('PENDING','DONE','RETRY')),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX idx_blob_cleanup_pending
    ON blob_cleanup_jobs(created_at, job_id)
    WHERE status IN ('PENDING','RETRY');
~~~

### Tại sao không chỉ lưu `file_path` trong bảng?

Một path tuyệt đối làm metadata phụ thuộc trực tiếp môi trường triển khai và có thể lộ cấu trúc đĩa. Storage key opaque giúp chuyển local filesystem sang S3 adapter mà API vẫn giữ file ID ổn định. Không public storage key qua JSON nếu client không cần biết.

### Tại sao không xóa row ngay khi DELETE?

Khi blob bên storage xóa thất bại tạm thời, việc xóa row ngay làm mất dấu vết để retry/reconcile và có thể giữ blob mồ côi chứa dữ liệu nhạy cảm. Ở ví dụ, `DELETING` là tombstone; cleanup job vẫn tham chiếu metadata để biết đối tượng nào cần xóa. Sau khi xác nhận xóa vật lý, worker chuyển `DELETED` và đánh dấu job `DONE`; giữ hoặc purge tombstone theo retention/privacy policy.

**Ranh giới bảo mật:** Ngay khi đã commit `DELETING`, GET không được tiếp tục cho phép tải file vì delete vật lý chưa hoàn tất. Physical cleanup có thể eventual, nhưng logical read permission phải bị từ chối ngay.

## 8. Entity và repository với @Version

Ví dụ metadata entity Java (Jakarta Persistence):

~~~java
import jakarta.persistence.*;
import java.util.UUID;

enum FileStatus {
    ACTIVE, DELETING, DELETED
}

@Entity
@Table(name = "stored_files")
class StoredFileEntity {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "owner_sub", nullable = false)
    private String ownerSub;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "content_type", nullable = false)
    private String contentType;

    @Column(name = "storage_key", nullable = false)
    private String storageKey;

    @Column(name = "size_bytes", nullable = false)
    private long sizeBytes;

    @Column(name = "sha256", nullable = false)
    private String sha256;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private FileStatus status;

    @Version
    private long version;

    protected StoredFileEntity() {}

    StoredFileEntity(
            UUID id, String tenantId, String ownerSub,
            String displayName, String contentType,
            StoredBlob blob) {
        this.id = id;
        this.tenantId = tenantId;
        this.ownerSub = ownerSub;
        this.displayName = displayName;
        this.contentType = contentType;
        this.storageKey = blob.storageKey();
        this.sizeBytes = blob.sizeBytes();
        this.sha256 = blob.sha256();
        this.status = FileStatus.ACTIVE;
    }

    void replace(
            String newName, String newType, StoredBlob blob) {
        if (status != FileStatus.ACTIVE) {
            throw new IllegalStateException("File not active");
        }
        this.displayName = newName;
        this.contentType = newType;
        this.storageKey = blob.storageKey();
        this.sizeBytes = blob.sizeBytes();
        this.sha256 = blob.sha256();
    }

    void markDeleting() {
        if (status != FileStatus.ACTIVE) {
            throw new IllegalStateException("File not active");
        }
        status = FileStatus.DELETING;
    }

    void markDeleted() {
        if (status != FileStatus.DELETING) {
            throw new IllegalStateException("Not deleting");
        }
        status = FileStatus.DELETED;
    }

    UUID getId() { return id; }
    String getTenantId() { return tenantId; }
    String getOwnerSub() { return ownerSub; }
    String getDisplayName() { return displayName; }
    String getContentType() { return contentType; }
    String getStorageKey() { return storageKey; }
    long getSizeBytes() { return sizeBytes; }
    String getSha256() { return sha256; }
    FileStatus getStatus() { return status; }
    long getVersion() { return version; }
}
~~~

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface StoredFileRepository
        extends JpaRepository<StoredFileEntity, UUID> {

    Optional<StoredFileEntity>
        findByIdAndTenantIdAndOwnerSubAndStatus(
            UUID id,
            String tenantId,
            String ownerSub,
            FileStatus status);
}
~~~

**Không lấy file bằng `findById(id)` rồi bỏ quên tenant/owner**. Một ID hợp lệ của người khác không phải quyền truy cập. Nếu muốn policy `404` che tồn tại file, truy vấn scoped như trên vừa đảm bảo data isolation vừa làm response thống nhất cho ID không tồn tại và ID ngoài phạm vi.

### @Version bảo vệ điều gì?

`@Version` giúp phát hiện concurrent updates theo optimistic locking khi Hibernate thực hiện SQL update/delete. Không phải distributed lock cho storage. Hai request thay file cùng lúc có thể **đều tạo blob mới**, nhưng chỉ một transaction metadata đổi pointer thành công. Blob của request thua cuộc phải được cleanup, nếu không thành orphan.

## 9. Metadata writer: transaction database riêng

Nên tách một Spring bean có `@Transactional` để thực hiện commit metadata, còn storage adapter chạy ngoài transaction SQL dài. Ví dụ phương thức tạo:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record UserScope(String tenantId, String subject) {}

record FileInfo(
        UUID id, String fileName, String contentType,
        long sizeBytes, String sha256, long version
) {}

@Service
class FileMetadataWriter {
    private final StoredFileRepository files;

    FileMetadataWriter(StoredFileRepository files) {
        this.files = files;
    }

    @Transactional
    public FileInfo create(
            UserScope caller,
            String displayName,
            String safeContentType,
            StoredBlob blob) {

        StoredFileEntity row = files.saveAndFlush(
            new StoredFileEntity(
                UUID.randomUUID(),
                caller.tenantId(),
                caller.subject(),
                displayName,
                safeContentType,
                blob));

        return toInfo(row);
    }

    @Transactional(readOnly = true)
    public StoredFileEntity loadActive(
            UUID id, UserScope caller) {
        return files.findByIdAndTenantIdAndOwnerSubAndStatus(
                id, caller.tenantId(),
                caller.subject(), FileStatus.ACTIVE)
            .orElseThrow(FileNotVisibleException::new);
    }

    static FileInfo toInfo(StoredFileEntity row) {
        return new FileInfo(
            row.getId(),
            row.getDisplayName(),
            row.getContentType(),
            row.getSizeBytes(),
            row.getSha256(),
            row.getVersion());
    }
}

class FileNotVisibleException extends RuntimeException {}
~~~

Chú ý `loadActive` trả entity ra ngoài transaction; nếu chỉ đọc các field scalar đã được load, có thể làm việc được, nhưng production nên trả **immutable snapshot DTO** chứa key/size/type/version thay vì expose JPA entity cho adapter/HTTP. DTO giúp tránh lazy-loading ngoài transaction và tránh tham chiếu trạng thái bị thay đổi đồng thời.

`saveAndFlush` phát SQL sớm nhưng **flush không bằng commit**. Khi gọi bean `FileMetadataWriter` qua proxy từ một service **không có outer test/business transaction**, commit thường hoàn tất trước khi method trả về. Nếu phương thức bị tham gia một transaction bên ngoài, giả định này không còn đúng; phải thiết kế ranh giới giao dịch tường minh và kiểm sau commit.

## 10. Create: ghi blob trước, commit metadata sau

Luồng ví dụ:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant C as FileController
    participant S as FileApplicationService
    participant B as BlobStorageAdapter
    participant D as PostgreSQL
    U->>C: POST /api/files (multipart)
    C->>S: create(file, trusted caller)
    S->>S: Validate name, MIME, size, owner
    S->>B: put(bytes)
    B-->>S: StoredBlob(key, length, sha256)
    S->>D: Transaction INSERT metadata ACTIVE
    D-->>S: COMMIT
    S-->>C: FileInfo(id, version)
    C-->>U: 201 Created + Location/ETag
~~~

Một service orchestration đơn giản:

~~~java
import java.io.IOException;
import java.io.InputStream;

import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

@Service
class FileApplicationService {
    private final BlobStorage storage;
    private final FileMetadataWriter writer;
    private final FileInputPolicy policy;

    FileApplicationService(
            BlobStorage storage,
            FileMetadataWriter writer,
            FileInputPolicy policy) {
        this.storage = storage;
        this.writer = writer;
        this.policy = policy;
    }

    public FileInfo create(
            MultipartFile part, UserScope caller)
            throws IOException {

        ValidatedFileInput input = policy.validate(
                part, caller);

        StoredBlob blob;
        try (InputStream source = part.getInputStream()) {
            blob = storage.put(source, 10L * 1024 * 1024);
        }

        try {
            // Writer ở Spring bean khác, transaction commit
            // trước khi trở về nếu không có outer transaction.
            return writer.create(
                    caller, input.displayName(),
                    input.contentType(), blob);

        } catch (RuntimeException dbFailure) {
            // Best effort cleanup, không che lỗi database gốc.
            try {
                storage.delete(blob.storageKey());
            } catch (IOException cleanupFailure) {
                dbFailure.addSuppressed(cleanupFailure);
                // Production: alert + reconcile orphan blob.
            }
            throw dbFailure;
        }
    }
}

record ValidatedFileInput(
        String displayName,
        String contentType
) {}

interface FileInputPolicy {
    ValidatedFileInput validate(
        MultipartFile part, UserScope caller);
}
~~~

`FileInputPolicy` là abstraction của lớp policy phải implement (tên hiển thị, extension/MIME thực, size, owner, malware rules tùy sản phẩm). Chỉ dùng một check `part.getContentType().equals("application/pdf")` là **chưa đủ**.

### Vì sao đây chưa phải atomic transaction hoàn chỉnh?

Từ lúc `storage.put` thành công đến lúc metadata commit, có một cửa sổ lỗi:

1. Blob đã tồn tại.
2. JVM/process crash trước khi INSERT/COMMIT.
3. Không có metadata row để ứng dụng biết blob thuộc ai.
4. Một orphan object nằm trong storage.

`catch` chỉ giúp khi code còn đang chạy; nó **không chạy khi kill -9, mất điện hoặc crash process**. Vì vậy hệ thống cần **staging, reconciliation hoặc orphan sweeper** dựa trên object age/namespace và metadata để dọn orphan. Với object store ngoài, có thể dùng lifecycle rule cho prefix staging và object tags.

### Test create bắt buộc

- `201`, Location chứa file ID và ETag version.
- Metadata trong DB có đúng caller tenant/owner, display name, SHA, byte length, status ACTIVE.
- Adapter trả/open đúng **bytes** vừa upload.
- Hai upload cùng tên hiển thị tạo **hai file IDs/storage keys khác nhau**.
- Upload 0 byte hoặc > limit bị từ chối; không tạo blob partial/metadata.
- Khi PostgreSQL constraint hoặc commit fail sau put, cố cleanup blob, và reconciliation vẫn xử lý crash window nếu cleanup không kịp.

## 11. Read: kiểm quyền và đọc lại đúng byte stream

Luồng download:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant C as FileController
    participant S as FileReadService
    participant D as PostgreSQL
    participant B as StorageAdapter
    U->>C: GET /api/files/{id}/content
    C->>S: loadVisibleFile(id, principal)
    S->>D: SELECT by id+tenant+owner+ACTIVE
    D-->>S: Storage key, checksum, size, safe name
    S->>B: open(storageKey)
    B-->>S: InputStream
    S-->>C: Stream + metadata
    C-->>U: 200 attachment + bytes
~~~

Một HTTP endpoint minh họa, dùng `InputStreamResource` để không đọc toàn bộ file vào `byte[]`:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.springframework.core.io.InputStreamResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record FileDownload(
        String fileName,
        long size,
        long version,
        InputStream content
) {}

@GetMapping("/{id}/content")
ResponseEntity<Resource> download(
        @PathVariable UUID id,
        @AuthenticationPrincipal Jwt jwt) throws IOException {

    UserScope caller = scopeFromValidatedJwt(jwt);
    FileDownload file = fileService.open(id, caller);

    String disposition = ContentDisposition.attachment()
        .filename(file.fileName(), StandardCharsets.UTF_8)
        .build()
        .toString();

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
        .header("X-Content-Type-Options", "nosniff")
        .cacheControl(CacheControl.noStore())
        .eTag("\"v" + file.version() + "\"")
        .contentLength(file.size())
        .body(new InputStreamResource(file.content()));
}
~~~

**Đây là đoạn phương thức controller**, không phải toàn bộ class. Cần có `@RestController`, `@RequestMapping("/api/files")`, các field `fileService`, import `Jwt`, `@AuthenticationPrincipal` và `scopeFromValidatedJwt` theo security adapter. `fileService.open` phải kiểm authorization qua metadata trước khi mở storage stream, đóng stream đúng vòng đời response và xử lý missing blob theo policy.

### Đặc tính streaming cần kiểm

- Không được buffer toàn bộ file lớn trong heap bằng `getBytes()` rồi tạo `byte[]` lớn.
- Khi HTTP response đã bắt đầu gửi bytes, lỗi I/O giữa stream có thể không còn chuyển thành response JSON `502` sạch; cần metrics/tracing để biết transfer bị cắt.
- Nếu metadata nói size 100 KB nhưng blob thật có 60 KB, HTTP `Content-Length` có thể sai. Test cần đối chiếu length/digest và có integrity policy khi đọc.
- `Content-Disposition` phải build/sanitize an toàn, không ghép raw filename vào header.
- Tránh render inline HTML/SVG/script do client upload trong origin của ứng dụng, đặc biệt khi content type do client khai.
- Đối với object-store streaming, đóng remote body/response stream để trả connection pool resource.
- `If-None-Match`/`Range` chỉ nên enable khi implementation hỗ trợ semantic ổn định. Không tuyên bố range support chỉ vì client gửi header.

### Blob mất nhưng metadata còn

Một metadata row ACTIVE trỏ storageKey không tồn tại là **vi phạm nhất quán**, không phải mặc nhiên “user gửi sai ID”. Nếu resource được phân quyền xác nhận có metadata, adapter báo key missing thì đó là lỗi storage/corruption cần phát hiện và đối chiếu; API có thể trả `502/503/500` theo policy, log nội bộ, không tự chuyển thành `404` che lỗi hệ thống.

## 12. Update: viết object mới rồi atomically đổi pointer

**Không sửa trực tiếp cùng storage key** nếu muốn reader không bao giờ thấy half-written file. Thay vì overwrite:

1. Validate quyền cập nhật và `If-Match` version của metadata.
2. Adapter `put` ghi **blob mới dưới key mới**.
3. Trong một transaction metadata, kiểm version, đổi `storage_key`, `size`, `sha256`, tên hiển thị và tạo cleanup job cho blob cũ.
4. Commit transaction.
5. Worker xóa blob cũ **sau commit**, idempotent và có retry.
6. Nếu metadata update conflict/fail, cleanup blob mới.
7. Nếu process crash giữa put và commit, orphan sweeper dọn blob mới; nếu crash sau commit trước cleanup, job giúp xóa blob cũ.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as FileService
    participant B as BlobStorage
    participant D as PostgreSQL
    participant W as Cleanup Worker
    U->>S: Update + If-Match "v3"
    S->>B: put(new bytes)
    B-->>S: newKey
    S->>D: Tx: compare version=3, set newKey, insert cleanup oldKey
    D-->>S: COMMIT version=4
    S-->>U: 200, ETag "v4"
    W->>D: Load pending cleanup oldKey
    W->>B: delete(oldKey)
    B-->>W: Success
    W->>D: Mark cleanup DONE
~~~

### Optimistic concurrency bằng ETag và @Version

Giả sử GET metadata trả `ETag: "v3"`. Hai tab cùng sửa:

- Request A gửi `If-Match: "v3"`, metadata commit version 4, trả `ETag: "v4"`.
- Request B vẫn gửi `If-Match: "v3"`, bị từ chối **412 Precondition Failed**; không ghi đè nội dung A.
- Blob mới do B đã upload trước khi biết conflict phải được cleanup, kể cả khi transaction database rollback.

Nên dùng **strong opaque ETag** theo representation/revision contract. `"v3"` chỉ là minh họa; nếu metadata version có thể đổi mà bytes không đổi, đây là tag của **resource revision**, không mặc nhiên là SHA-256 của blob. Digest nội dung được lưu riêng. Nếu API yêu cầu header `If-Match` mà client thiếu, có thể trả `428 Precondition Required`.

### Không dựa vào check version ngoài transaction

Một anti-pattern:

~~~java
if (expectedVersion == row.getVersion()) {
    storage.overwrite(row.getStorageKey(), bytes);
    repository.save(row);
}
~~~

Hai request đồng thời có thể cùng đọc version cũ, overwrite object gốc và chỉ sau đó một DB commit fail. Reader đã có thể nhận bytes sai, và request thua cuộc đã phá object thắng cuộc. Chọn **immutable blob keys + database CAS/@Version + cleanup**.

## 13. Delete: logical delete và physical cleanup khác nhau

Một lệnh DELETE có thể gồm:

- Ẩn resource ngay lập tức khỏi các endpoint read (logical delete).
- Không cho phép update mới.
- Lưu một cleanup job bền vững để xóa blob vật lý.
- Đánh dấu `DELETED` sau khi adapter xác nhận không còn object tại key.
- Nếu storage tạm lỗi, giữ retry/alert; không trả `204` theo nghĩa xóa vật lý đã hoàn tất nếu chưa thực sự hoàn tất.

~~~mermaid
flowchart TD
    A["DELETE /api/files/{id} If-Match"] --> B["DB tx: ACTIVE→DELETING + cleanup job"]
    B --> C["202 Accepted"]
    B --> W["Cleanup worker"]
    W --> D{"Adapter.delete(key) thành công?"}
    D -->|Không| R["PENDING/RETRY + backoff/alert"]
    R --> W
    D -->|Có| E["DB tx: job DONE + metadata DELETED"]
    E --> F["GET content -> 404 theo contract"]
~~~

### Bất biến xóa

- Ngay sau commit DELETING, `GET /content` của chính user cũng bị từ chối theo policy.
- Không có active metadata trỏ blob đã bị xóa **do worker cũ** sau khi một update race thành công.
- `delete(key)` là idempotent; worker crash sau delete nhưng trước mark DONE có thể retry an toàn.
- Update/delete đồng thời phải dùng version guard; không xóa blob mới vì job cũ dùng nhầm current pointer.
- DB cleanup job luôn chứa **exact old blob key** và loại công việc, không chỉ ID để worker tự truy vấn current key rồi xóa.
- Khi xóa theo quyền GDPR/retention, object-store versioning/backup/replicas có thể giữ dữ liệu; phải có chính sách xóa thật, không chỉ delete marker.

### Vì sao xóa tệp trước khi commit DB dễ nguy hiểm?

Nếu worker/controller xóa blob trước rồi DB transaction rollback, metadata vẫn ACTIVE nhưng file đã mất. Viết metadata tombstone + cleanup job trước trong một transaction giúp không cho reader truy cập và giữ dấu vết recovery. Tuy nhiên DB commit và blob deletion vẫn không atomic; cần retry/reconcile.
## 14. Mã HTTP phải phản ánh đúng trạng thái storage và metadata

| Tình huống | HTTP status minh họa | Ý nghĩa |
| --- | --- | --- |
| Upload, metadata đã commit | `201 Created` | File ID, Location và ETag mới |
| GET metadata/content | `200 OK` | Đúng phiên bản, bytes và headers |
| Replace thành công | `200 OK` | Metadata trỏ blob mới, ETag tăng |
| Delete bất đồng bộ | `202 Accepted` | Đã logical delete; physical cleanup pending |
| Không có authentication | `401 Unauthorized` | Request không có danh tính hợp lệ |
| Thiếu scope đọc/ghi | `403 Forbidden` | Principal có nhưng không có quyền thao tác |
| File không tồn tại/khác owner | `404 Not Found` | Theo policy che sự tồn tại tài nguyên |
| Thiếu `If-Match` bắt buộc | `428 Precondition Required` | Client phải cung cấp revision |
| Version stale | `412 Precondition Failed` | Không overwrite thay đổi của user khác |
| Quá giới hạn kích thước | `413 Content Too Large` | Bị chặn tại proxy/Servlet/adapter |
| MIME không cho phép | `415 Unsupported Media Type` | Policy format |
| File content sai định dạng | `422 Unprocessable Content` | Dữ liệu không đáp ứng contract |
| Storage bị timeout | `503 Service Unavailable` | Retry/reconcile, không rò path nội bộ |
| Metadata ACTIVE nhưng blob mất | `502` hoặc `500` theo contract | Lỗi nhất quán hệ thống, không giả 404 user |

Đây là **bảng hợp đồng ví dụ**, không phải quy tắc bắt buộc của mọi API. Khi dùng Spring Security Resource Server, `401`/`403` có thể được tạo ở filter trước controller; `@ControllerAdvice` xử lý các exception service/adapter còn lại. Kiểm cả status, header, public error code và **điều đã/không xảy ra trong database/storage**.

Ví dụ response lỗi công khai:

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Kho lưu trữ tệp tạm thời không khả dụng",
  "code": "FILE_STORAGE_TEMPORARILY_UNAVAILABLE"
}
~~~

Không trả raw exception như đường dẫn `C:\\private\\storage`, bucket name bí mật, access key, stack trace hoặc error body của cloud provider.

## 15. Controller mẫu: HTTP CRUD giữ nguyên identity

Controller tách upload/download transport khỏi file service, chỉ lấy owner/tenant từ JWT **đã được security filter xác thực**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.util.UUID;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/files")
class FileController {
    private final FileApplicationService uploads;
    private final FileRevisionService revisions;

    FileController(
            FileApplicationService uploads,
            FileRevisionService revisions) {
        this.uploads = uploads;
        this.revisions = revisions;
    }

    @PostMapping(consumes =
            MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileInfo> create(
            @RequestPart("file") MultipartFile file,
            @AuthenticationPrincipal Jwt jwt)
            throws IOException {
        FileInfo result = uploads.create(
                file, trustedScope(jwt));

        return ResponseEntity
            .created(URI.create(
                "/api/files/" + result.id() + "/metadata"))
            .eTag(tag(result.version()))
            .body(result);
    }

    @PostMapping(
        path = "/{id}/revisions",
        consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileInfo> update(
            @PathVariable UUID id,
            @RequestHeader(HttpHeaders.IF_MATCH) String ifMatch,
            @RequestPart("file") MultipartFile file,
            @AuthenticationPrincipal Jwt jwt)
            throws IOException {
        FileInfo result = revisions.replace(
                id, trustedScope(jwt), ifMatch, file);

        return ResponseEntity.ok()
            .eTag(tag(result.version()))
            .body(result);
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(
            @PathVariable UUID id,
            @RequestHeader(HttpHeaders.IF_MATCH) String ifMatch,
            @AuthenticationPrincipal Jwt jwt) {
        revisions.requestDelete(
                id, trustedScope(jwt), ifMatch);
        return ResponseEntity.accepted().build();
    }

    private static UserScope trustedScope(Jwt jwt) {
        if (jwt == null
                || jwt.getSubject() == null
                || jwt.getSubject().isBlank()
                || jwt.getClaimAsString("tenant_id") == null) {
            throw new IllegalArgumentException(
                "Missing validated identity");
        }
        return new UserScope(
            jwt.getClaimAsString("tenant_id"),
            jwt.getSubject());
    }

    private static String tag(long version) {
        return "\"v" + version + "\"";
    }

    // GET /{id}/metadata và /{id}/content được triển khai
    // bằng FileReadService, xem mục 11.
}
~~~

`FileRevisionService`, `FileReadService` và các helper là thành phần ứng dụng cần implement theo workflow bài học; đoạn trên là controller minh họa chứ không phải project hoàn chỉnh. Dù user gửi `tenant_id` hoặc `owner_sub` trong form/body, controller **không được** dùng chúng làm identity được tin cậy.

Áp dụng security policy như: `SCOPE_files.read` cho GET, `SCOPE_files.write` cho POST/DELETE và tenant/owner scoped repository query cho mọi logical file ID.

## 16. Writer transaction cho update và delete

Hai thao tác này **không** được xóa blob trước khi metadata commit. Một writer chỉ làm SQL và ghi cleanup job:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

class StaleFileVersionException extends RuntimeException {}

@Service
class FileRevisionWriter {
    private final StoredFileRepository files;
    private final JdbcTemplate jdbc;

    FileRevisionWriter(
            StoredFileRepository files, JdbcTemplate jdbc) {
        this.files = files;
        this.jdbc = jdbc;
    }

    @Transactional
    public FileInfo replace(
            UUID fileId, UserScope caller,
            long expectedVersion,
            String name, String type, StoredBlob newBlob) {

        StoredFileEntity file =
            files.findByIdAndTenantIdAndOwnerSubAndStatus(
                fileId, caller.tenantId(),
                caller.subject(), FileStatus.ACTIVE)
            .orElseThrow(FileNotVisibleException::new);

        if (file.getVersion() != expectedVersion) {
            throw new StaleFileVersionException();
        }

        String oldKey = file.getStorageKey();
        file.replace(name, type, newBlob);
        files.flush(); // SQL UPDATE + optimistic version

        jdbc.update("""
            INSERT INTO blob_cleanup_jobs
              (job_id, file_id, blob_key, job_type, status)
            VALUES (?, ?, ?, 'REPLACE_OLD', 'PENDING')
            """, UUID.randomUUID(), fileId, oldKey);

        return FileMetadataWriter.toInfo(file);
    }

    @Transactional
    public void requestDelete(
            UUID fileId, UserScope caller,
            long expectedVersion) {

        StoredFileEntity file =
            files.findByIdAndTenantIdAndOwnerSubAndStatus(
                fileId, caller.tenantId(),
                caller.subject(), FileStatus.ACTIVE)
            .orElseThrow(FileNotVisibleException::new);

        if (file.getVersion() != expectedVersion) {
            throw new StaleFileVersionException();
        }

        file.markDeleting();
        files.flush();

        jdbc.update("""
            INSERT INTO blob_cleanup_jobs
              (job_id, file_id, blob_key, job_type, status)
            VALUES (?, ?, ?, 'DELETE_FILE', 'PENDING')
            """, UUID.randomUUID(), fileId,
            file.getStorageKey());
    }
}
~~~

Điều kiện của ví dụ: `@Version` được Hibernate/JPA cập nhật khi dirty checking + flush; method chạy qua Spring proxy và database thực, không có outer transaction làm thay đổi commit boundary. `ObjectOptimisticLockingFailureException` hay optimistic conflict tại flush/commit phải được chuẩn hóa thành `412` theo contract; đừng chỉ tin so sánh `version` ở Java vì hai request vẫn có thể cùng đọc version cũ.

Service orchestration bao quanh writer:

~~~java
public FileInfo replace(
        UUID id, UserScope scope, String ifMatch,
        MultipartFile file) throws IOException {

    long expectedVersion = parseRequiredEtag(ifMatch);
    ValidatedFileInput input = policy.validate(file, scope);

    StoredBlob newBlob;
    try (var in = file.getInputStream()) {
        newBlob = storage.put(in, MAX_BYTES);
    }

    try {
        return writer.replace(
            id, scope, expectedVersion,
            input.displayName(), input.contentType(), newBlob);

    } catch (RuntimeException dbFailure) {
        try {
            storage.delete(newBlob.storageKey());
        } catch (IOException cleanupFailure) {
            dbFailure.addSuppressed(cleanupFailure);
            // Ghi metric/alert; orphan sweeper xử lý sau.
        }
        throw dbFailure;
    }
}

public void requestDelete(
        UUID id, UserScope scope, String ifMatch) {
    writer.requestDelete(
        id, scope, parseRequiredEtag(ifMatch));
}
~~~

Đây là phương thức minh họa trong `FileRevisionService`, cần khai báo `storage`/`writer`/`policy`, `MAX_BYTES` và một parser ETag có kiểu. Version có thể được pre-check trước `put` để giảm chi phí blob tạo không cần thiết, **nhưng kiểm lại trong transaction vẫn bắt buộc**.

Lưu ý: một stale request đã có thể upload blob mới trước khi bị DB từ chối. Bước cleanup trong catch chỉ là best-effort; process crash cần orphan sweeper.

## 17. Cleanup worker: idempotent và bảo vệ key hiện hành

~~~mermaid
flowchart TD
    A["Đọc pending/retry cleanup job"] --> B["Claim job bằng lease/CAS"]
    B --> C{"Key có thể xóa theo metadata state?"}
    C -->|Không| Q["Quarantine/alert invariant violation"]
    C -->|Có| D["BlobStorage.delete(exact blob_key)"]
    D --> E{"Thành công hoặc key đã vắng?"}
    E -->|Không| F["RETRY + backoff, giữ job"]
    F --> A
    E -->|Có| G["SQL: job DONE; DELETE_FILE -> DELETED"]
~~~

Các quy tắc chính:

- Worker phải dùng **exact `blob_key` của job**, không query “storage key hiện tại” rồi xóa vì update có thể đã thay pointer.
- Với `REPLACE_OLD`, kiểm key cũ không còn được một metadata ACTIVE trỏ tới.
- Với `DELETE_FILE`, file metadata phải ở `DELETING` trước khi vật lý bị xóa.
- Khi nhiều workers chạy, dùng claim/lease, `SELECT ... FOR UPDATE SKIP LOCKED` hoặc cơ chế tương đương; không giữ SQL transaction/row lock trong suốt network call chậm.
- Adapter delete **idempotent** để worker crash sau physical delete nhưng trước DB DONE vẫn retry được.
- Khi delete thất bại, giữ status `RETRY`, attempt count, next-attempt time/alert; không tự đánh dấu `DELETED`.
- Nếu storage có versioning, retention hoặc legal hold, `DeleteObject` có thể không purge mọi version; xác định đúng ý nghĩa “xóa hoàn tất”.

| Failure window | Metadata | Blob | Recovery |
| --- | --- | --- | --- |
| `put` thất bại giữa stream | Không có ACTIVE mới | Temp/part có thể còn | Cleanup staging |
| Blob put OK, DB commit fail | Không có pointer mới | Blob orphan | Best-effort cleanup/sweeper |
| Update DB commit, old delete fail | Pointer mới ACTIVE | Blob cũ còn | Job retry |
| DELETE metadata commit, blob delete fail | DELETING, GET bị chặn | Blob còn | Retry |
| Blob delete OK, mark job DONE fail | DELETING hoặc job pending | Blob vắng | Delete idempotent và finalize |
| ACTIVE metadata nhưng blob mất ngoài ý muốn | ACTIVE | Missing | Integrity incident, reconcile/alert |

Không nhầm **logical deletion** với **physical erase**; test cả hai giai đoạn.

## 18. Full-context test: Spring MVC, PostgreSQL, adapter thực

Ví dụ JUnit 5 + Spring TestContext + PostgreSQL Testcontainers + local filesystem root tạm:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class FileCrudIntegrationIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private static final Path ROOT = createRoot();

    private static Path createRoot() {
        try {
            return Files.createTempDirectory("file-crud-it-");
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    @DynamicPropertySource
    static void storageConfig(DynamicPropertyRegistry registry) {
        registry.add("app.storage.root", ROOT::toString);
        registry.add("app.storage.cleanup.enabled",
                () -> "false");
    }

    @Autowired MockMvc mvc;
    @Autowired StoredFileRepository repository;
    @Autowired BlobStorage blobs;
    @Autowired JdbcTemplate jdbc;
    @Autowired com.fasterxml.jackson.databind.ObjectMapper json;

    private final List<UUID> fileIds = new ArrayList<>();

    // Các @Test tiếp theo chạy trong class này.
}
~~~

Điều kiện để ghép code: application phải có bean `BlobStorage` được tạo từ `app.storage.root`, policy/controller/metadata writer/cleanup worker được implement, migrations PostgreSQL chạy trước test và security config phù hợp. `@ServiceConnection` cho PostgreSQL cần Spring Boot 3.1+. Test class không tự tạo file application ngoài những đường dẫn test tạm khi chạy.

**Quan trọng:** Không dùng `@AutoConfigureMockMvc(addFilters=false)` để test phân quyền. `MockMvc` mô phỏng inbound servlet request nhưng không mở cổng socket thật; với proxy upload size limit, HTTP chunking hoặc network disconnect, cần một nhóm test `RANDOM_PORT` riêng.

### Cleanup phải đúng fixture

- Mỗi test ghi nhận ID và storage keys do mình tạo. Khi replace, đọc thêm `blob_cleanup_jobs.blob_key` trước khi xóa các row.
- Dừng/chờ cleanup worker async trước khi dọn để tránh late cleanup ghi lại trạng thái.
- Xóa đúng row job và metadata của fixture theo FK, cùng blob keys/temporary files. Không xóa cả directory/bucket dùng chung.
- Nếu context cache còn sử dụng adapter trỏ ROOT, đừng dọn ROOT trước khi context ngừng hoạt động.
- Dùng `UUID`/tenant riêng khi chạy song song; không giả định DB sequence bắt đầu từ 1.
- Test không có `@Transactional` bao ngoài các request cần commit thực; rollback test thread có thể che lỗi `AFTER_COMMIT` hoặc không ảnh hưởng worker thread.

## 19. Test 1: upload rồi download byte-for-byte

Một kiểm thử thiết thực phải so sánh **bytes**, không chỉ kiểm HTTP status.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import java.io.InputStream;
import java.util.Base64;
import java.util.UUID;

import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

private static byte[] tinyPng() {
    return Base64.getDecoder().decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwC" +
        "AAAAC0lEQVR42mP8/x8AAwMCAO9Lw14AAAAASUVORK5CYII=");
}

private static org.springframework.test.web.servlet.request
        .RequestPostProcessor asUser(String permission) {
    return jwt().jwt(t -> t
        .subject("user-a")
        .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_files." + permission));
}

@Test
void createAndDownloadHasIdenticalBytes() throws Exception {
    byte[] original = tinyPng();

    var result = mvc.perform(multipart("/api/files")
            .file(new MockMultipartFile(
                "file", "invoice.png",
                "image/png", original))
            .with(asUser("write")))
        .andExpect(status().isCreated())
        .andExpect(header().exists("ETag"))
        .andReturn();

    UUID id = UUID.fromString(
        json.readTree(
            result.getResponse().getContentAsString())
            .path("id").asText());
    fileIds.add(id);

    StoredFileEntity row = repository.findById(id)
            .orElseThrow();

    assertThat(row.getTenantId()).isEqualTo("tenant-a");
    assertThat(row.getOwnerSub()).isEqualTo("user-a");
    assertThat(row.getStatus()).isEqualTo(FileStatus.ACTIVE);
    assertThat(row.getStorageKey()).isNotEqualTo("invoice.png");
    assertThat(row.getSizeBytes()).isEqualTo(original.length);

    try (InputStream in = blobs.open(row.getStorageKey())) {
        assertThat(in.readAllBytes()).isEqualTo(original);
    }

    mvc.perform(get("/api/files/{id}/content", id)
            .with(asUser("read")))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(content().bytes(original));
}
~~~

Đoạn test giả định class đã cấu hình Spring Security JWT phù hợp và `FileReadService`/download controller từ mục 11. `with(jwt())` kiểm permission matrix với test principal, **không** chứng minh token signature/issuer/audience được production decoder xác minh.

Test bổ sung:

- SHA-256 metadata bằng `MessageDigest` từ bytes gốc, không chỉ assert length.
- Hai file cùng display name → hai IDs/keys; không overwrite bản cũ.
- Binary có `0x00`, byte >127, nội dung nén; không chuyển bytes thành String để so sánh.
- Filename Unicode → `Content-Disposition` được encode và không sinh newline/header injection.
- Đọc lại qua adapter và HTTP phải giống nhau.

## 20. Test 2: update tạo revision mới và cleanup key cũ

Thực hiện create → lấy `ETag: "v0"` → upload revision mới. Test cần kiểm:

1. Trả `200` và ETag version mới.
2. Metadata `storage_key` đổi, `size_bytes`/`sha256` phù hợp bytes mới.
3. Download trả **bytes mới hoàn chỉnh**, không có phần bytes cũ lẫn vào.
4. Old key còn trong cleanup job đúng loại `REPLACE_OLD` sau DB commit.
5. Sau khi chạy worker, old key bị xóa, active key vẫn tồn tại.
6. Một request dùng ETag cũ bị `412`; không mất bản vừa thắng.
7. Khi metadata commit fail, blob mới được cleanup/reconcile.

~~~java
@Test
void updateSwapsStorageKeyAndEnqueuesOldBlobCleanup()
        throws Exception {
    UUID id = uploadPngFixture("original.png");
    StoredFileEntity original =
            repository.findById(id).orElseThrow();
    String oldKey = original.getStorageKey();
    long version = original.getVersion();

    byte[] nextVersion = anotherValidPngFixture();

    mvc.perform(multipart(
                "/api/files/{id}/revisions", id)
            .file(new MockMultipartFile(
                "file", "v2.png", "image/png", nextVersion))
            .header("If-Match", "\"v" + version + "\"")
            .with(asUser("write")))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "ETag", "\"v" + (version + 1) + "\""));

    StoredFileEntity updated =
            repository.findById(id).orElseThrow();

    assertThat(updated.getVersion()).isEqualTo(version + 1);
    assertThat(updated.getStorageKey()).isNotEqualTo(oldKey);

    try (var stream = blobs.open(updated.getStorageKey())) {
        assertThat(stream.readAllBytes()).isEqualTo(nextVersion);
    }

    Integer pending = jdbc.queryForObject("""
        SELECT COUNT(*) FROM blob_cleanup_jobs
        WHERE file_id = ? AND blob_key = ?
          AND job_type = 'REPLACE_OLD'
          AND status = 'PENDING'
        """, Integer.class, id, oldKey);

    assertThat(pending).isEqualTo(1);
}
~~~

`uploadPngFixture` và `anotherValidPngFixture` là helpers của test suite: tự tạo upload hợp lệ, ghi ID vào cleanup fixture, dùng bytes PNG hợp lệ có khác biệt. Không mặc định những tên helper này là API của Spring.

Với concurrency thực, dùng barrier cho hai requests cùng đọc version 0 rồi tranh transaction; assert **chỉ một phiên bản được commit** nhờ @Version, request thua không xóa blob đang được bản thắng trỏ tới. Không chỉ test hai updates tuần tự rồi tuyên bố đã kiểm race.

## 21. Test 3: delete logic rồi dọn vật lý

Tắt scheduler cleanup trong test context để quan sát hai giai đoạn:

~~~java
@Test
void deleteHidesResourceBeforePhysicalBlobCleanup()
        throws Exception {
    UUID id = uploadPngFixture("delete-me.png");
    StoredFileEntity original =
            repository.findById(id).orElseThrow();
    String key = original.getStorageKey();

    mvc.perform(
            org.springframework.test.web.servlet.request
                .MockMvcRequestBuilders.delete(
                    "/api/files/{id}", id)
                .header("If-Match",
                    "\"v" + original.getVersion() + "\"")
                .with(asUser("write")))
        .andExpect(status().isAccepted());

    assertThat(repository.findById(id)
            .orElseThrow().getStatus())
        .isEqualTo(FileStatus.DELETING);

    mvc.perform(get("/api/files/{id}/content", id)
            .with(asUser("read")))
        .andExpect(status().isNotFound());

    // Blob có thể còn vì worker chưa chạy.
    assertThat(blobs.exists(key)).isTrue();

    cleanupWorker.runPendingOnce();

    await().atMost(java.time.Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(blobs.exists(key)).isFalse();
            assertThat(repository.findById(id)
                    .orElseThrow().getStatus())
                .isEqualTo(FileStatus.DELETED);
        });
}
~~~

`cleanupWorker.runPendingOnce()` là **test hook minh họa** cần implement để chủ động chạy cleanup worker; nó không phải method có sẵn trong Spring. Trong production, worker có thể chạy scheduler, queue hoặc event consumer, nhưng test nên có cách kích hoạt/synchronization rõ thay vì sleep cố định.

Nếu `delete` trả `IOException` một lần, metadata phải còn `DELETING`, job `RETRY` và GET phải trả 404; khi storage hồi phục, retry đưa state về DELETED. Chạy lại worker không được xóa nhầm object mới hoặc làm lỗi nếu key cũ đã vắng.

## 22. Phân quyền, path traversal và tên tệp nguy hiểm

Test không chỉ upload thành công mà còn phải chứng minh **user không được phép không thể lấy/xóa dữ liệu của người khác**.

| Request | Principal | Expected |
| --- | --- | --- |
| Upload không token | Anonymous | 401, không blob/DB row |
| Upload chỉ có quyền read | Authenticated | 403, không blob |
| Download ID của user B | User A cùng tenant và read scope | 404 theo policy owner |
| Download ID của tenant B | User A tenant A, có read | 404; không lộ bytes |
| Replace ID tenant khác | Có write scope | 404, active blob không đổi |
| Delete ID owner khác | Có write scope | 404, không tạo cleanup job |
| Owner phù hợp | Read/write scope tương ứng | CRUD đúng contract |

**Đừng public storage key** hoặc expose storage root qua `staticResources`. Endpoint download phải nhận logical ID rồi scoped lookup theo tenant/owner **trước khi** adapter mở blob. Nếu có presigned URL, phải hạn chế key, method, expiry và context theo policy, và không log full signed URL.

Thử các tên:

~~~text
../../tenant-b/private.pdf
..\..\Windows\system.ini
/etc/passwd
CON
báo cáo tháng 12.pdf
evil
Content-Disposition: attachment; filename=x
~~~

Kỳ vọng: tên hiển thị được validate/normalize/encode; storage key vẫn là server-generated UUID, không có file ngoài root bị đọc/ghi/xóa. Kiểm `NOFOLLOW_LINKS` và OS permissions khi test symlinks trên nền tảng hỗ trợ. Nếu root writable bởi process không tin cậy, chỉ kiểm string path không thể bảo vệ hoàn toàn trước symlink races; phải khóa thư mục bằng quyền hệ điều hành.

MIME `application/pdf` do client khai không chứng minh bytes là PDF. Test rename executable thành `invoice.pdf` và bảo đảm content validation từ chối. Với ZIP/PDF parser, kiểm giới hạn giải nén và timeout; nếu có antivirus, file phải ở trạng thái `SCANNING/QUARANTINED` cho đến khi an toàn.

## 23. Fault injection: kiểm trạng thái sau lỗi từng bước

Một số lỗi có thể tạo bằng storage decorator test-only:

~~~java
final class FailingBlobStorage implements BlobStorage {
    private final BlobStorage delegate;
    private final java.util.concurrent.atomic.AtomicBoolean
            failNextDelete = new java.util.concurrent.atomic.AtomicBoolean();

    FailingBlobStorage(BlobStorage delegate) {
        this.delegate = delegate;
    }

    void failOneDelete() {
        failNextDelete.set(true);
    }

    @Override
    public void delete(String key) throws IOException {
        if (failNextDelete.compareAndSet(true, false)) {
            throw new IOException("Simulated storage failure");
        }
        delegate.delete(key);
    }

    @Override
    public StoredBlob put(InputStream stream, long maxBytes)
            throws IOException {
        return delegate.put(stream, maxBytes);
    }

    @Override
    public InputStream open(String key) throws IOException {
        return delegate.open(key);
    }

    @Override
    public boolean exists(String key) throws IOException {
        return delegate.exists(key);
    }
}
~~~

Đây là fault decorator minh họa cho một test context **chạy tuần tự**. Với test song song, đừng dùng global boolean; scope failure bằng file ID/key hoặc test bean instance riêng. Sau test phải reset injection state.

| Điểm lỗi | Assertion HTTP | Assertion DB + storage |
| --- | --- | --- |
| Stream fail giữa upload | Error đã chuẩn hóa | Không metadata ACTIVE, không blob hoàn chỉnh |
| Storage no-space/quota | 503/507 theo contract | Không row ACTIVE mới |
| `put` OK, DB insert/commit fail | Error, không 201 | Blob mới bị cleanup hoặc được sweep |
| Blob mất khi metadata ACTIVE | Storage error, không giả user 404 | Dấu vết integrity incident |
| Replace DB optimistic conflict | 412 | Active key của winner không đổi; loser cleanup |
| Old blob cleanup fail sau replace | Replace vẫn thành công | New ACTIVE, old job retry |
| DELETE metadata committed, storage 503 | 202 theo contract | DELETING, GET chặn, retry pending |
| Delete OK nhưng mark DONE fail | Không làm mất logical state | Retry idempotent rồi DONE |
| Two workers cùng cleanup job | Không duplicate effect sai | Lease/CAS bảo vệ, không xóa key mới |

Nếu muốn test lỗi DB thực, tạo constraint/fault point có kiểm soát trong PostgreSQL Testcontainers và query state **sau transaction**; mock repository có thể hữu ích cho unit test nhưng không chứng minh JDBC rollback.

## 24. Concurrency: read, replace và delete cùng lúc

| Race | Kết quả cho phép | Lỗi phải bắt |
| --- | --- | --- |
| Hai replace dùng ETag cũ | Một commit; một 412 | Lost update hoặc hai blobs đều active |
| Replace đồng thời delete | Một state transition hợp lệ | File ACTIVE trỏ blob đã bị xóa |
| Read bắt đầu trước update commit | Có thể trả bản cũ hoàn chỉnh theo policy | Một phần cũ, một phần mới |
| Read bắt đầu sau update commit | Đúng bản mới | Metadata mới, bytes cũ |
| Read sau delete commit | 404/410 theo policy | Vẫn download được vì blob vật lý còn |
| Cleanup job cũ chạy sau update mới | Xóa exact old key | Xóa current active blob |
| Hai cleanup workers cùng job | Idempotent delete, một DONE | Race gây xóa nhầm |
| Two uploads trùng display name | Hai logical IDs/keys | Overwrite theo filename |

Một stream đã được mở trước replace/delete có thể tiếp tục được đọc tùy filesystem/provider. Nếu contract yêu cầu download phiên bản cũ vẫn hoàn tất sau update, phải giữ old blob một **grace period**, ref-count hoặc lease trước khi xóa. Với S3, xem xét versioning/retention và GET đang chạy. Không giả định `Files.delete` trên Windows và Linux có cùng hành vi với opened file.

Dùng test barriers/latches để giữ đúng điểm race; tránh `Thread.sleep` với hy vọng scheduling sẽ tái hiện. Cần đo bằng cả bytes, version và cleanup job.

## 25. Adapter S3-compatible: khác biệt cần kiểm riêng

Cùng `BlobStorage` interface nhưng S3/MinIO khác local filesystem:

| Hợp đồng | Local FS | S3-style object store |
| --- | --- | --- |
| Put | Write temp rồi move | PutObject hoặc multipart complete |
| Read | InputStream từ file | GetObject remote response stream |
| Exists | Files.isRegularFile | HeadObject, permission/404 semantics |
| Delete | deleteIfExists | DeleteObject có thể tạo delete marker |
| Checksum | SHA-256 tính khi stream | SHA-256 riêng; S3 ETag **không** luôn là MD5/digest logical bytes |
| Update | Put key mới, DB pointer swap | Put key mới, DB pointer swap |
| Temporary failure | IOException/disk quota | Network/TLS/403/429/503/timeout |
| Cleanup | Old file/temp files | Aborted multipart upload, old object versions |

Những điểm test qua MinIO/LocalStack **Testcontainers** khi production dùng S3-compatible storage:

- Bucket được tạo trong môi trường test, dynamic endpoint/port và credential test-only.
- Upload/download đúng bytes, size và app-computed SHA-256.
- Object missing vs access denied không bị ánh xạ cùng lỗi một cách sai.
- Multipart upload và abort khi lỗi giữa các part.
- Timeout, provider 5xx và retry budget.
- Bucket versioning/retention: `DeleteObject` có thể không xóa các phiên bản cũ.
- Presigned GET/PUT expiry và scope, không lộ bucket/key ngoài quyền.
- Không bao giờ dùng real production bucket/credentials trong CI.

Ví dụ đọc object với AWS SDK for Java 2.x:

~~~java
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;

ResponseInputStream<GetObjectResponse> stream =
    s3Client.getObject(GetObjectRequest.builder()
        .bucket(testBucket)
        .key(storageKey)
        .build());

try (stream) {
    // Đọc/truyền bytes và luôn close stream để trả
    // HTTP connection vào client pool.
}
~~~

Adapter production cần cấu hình endpoint/region/path-style/TLS/credentials theo provider. Không copy code S3 vào local adapter rồi cho rằng mọi guarantee giống nhau. Những S3-compatible providers có thể khác Amazon S3 về consistency và versioning; integration test phải đo đúng backend mà hệ thống dựa vào.

## 26. Presigned upload, scan và xử lý hoàn tất bất đồng bộ

Một hệ thống có thể cấp URL để browser tải tệp trực tiếp lên object store:

~~~mermaid
flowchart LR
    A["POST /upload-sessions"] --> B["DB: PENDING session"]
    B --> C["Presigned PUT URL"]
    U["Client"] --> C
    C --> O["Staging object"]
    U --> D["POST /upload-sessions/{id}/complete"]
    D --> E["Verify HEAD/GET length/checksum/ownership"]
    E --> F["Scan/validate"]
    F --> G["DB: ACTIVE metadata"]
    G --> H["Cleanup expired sessions"]
~~~

Test phải chứng minh:

- Cấp URL **không** đồng nghĩa đã có object.
- Client không thể đổi key/bucket/tenant trong complete request.
- Complete chỉ thành công sau khi object thực tồn tại và size/checksum đúng.
- Nếu malware scanner bị timeout hoặc trả phát hiện, file ở QUARANTINED/PENDING, không tải xuống được.
- URL hết hạn, method bị sửa, content length vượt giới hạn hoặc storage key ngoài prefix đều bị từ chối theo signed URL contract.
- Upload thành công nhưng client không complete → staging object được cleanup theo deadline.
- Complete retry không tạo hai metadata rows hoặc event trùng.
- Khi DB commit fail sau upload, orphan reconciliation vẫn dọn object.

Nếu phát message `FileUploaded`/`FileDeleted` qua Kafka, dùng transactional outbox theo cùng DB transaction; consumer idempotent và test Kafka Testcontainers khi messaging là một phần của use case. Broker ack không chứng minh file đã được antivirus scan hoặc xóa vật lý.

## 27. Bảo mật và dữ liệu nhạy cảm

Các tình huống thường cần test:

- **IDOR/BOLA:** user có ID người khác nhưng không thể download/delete.
- **Path traversal:** key/name chứa `../` hoặc absolute path không thoát root.
- **Symlink attack:** root private, adapter không follow symlink tùy policy, OS permissions đúng.
- **Content-type spoofing:** `file.pdf` nhưng bytes thực là HTML/script/executable.
- **Content-Disposition injection:** filename chứa CRLF/header-like string.
- **ZIP bomb:** giới hạn giải nén, số entry, recursion/time nếu xử lý archive.
- **Upload flood:** tổng quota theo user/tenant, request limits, rate limiting.
- **Credential leakage:** không log signed URLs, authorization header, object-store access key.
- **Storage retention/versioning:** logical delete chưa bảo đảm erase backup/versions, phải tuân thủ data retention/legal hold.
- **Untrusted SVG/HTML:** không phục vụ inline trong origin chứa session credentials; dùng attachment/nosniff hoặc download origin riêng.
- **Malware scan:** quarantined object không được phép tải về trước khi kết quả an toàn.

Không dùng original filename làm physical path dù đã “replace ../”, vì còn Unicode, device names, separator khác OS và race. Opaque generated key + server-side authorization là nền tảng.

## 28. CI isolation và chiến lược test

| Vấn đề | Giải pháp |
| --- | --- |
| Hai test dùng cùng storage root | Temp root/namespace riêng; cleanup exact keys |
| Kafka/cleanup worker chạy trễ | Wait terminal/quiescence, disable scheduler hoặc trigger test hook |
| Test dùng `@Transactional` để cleanup | Không tin rollback ở test thread sẽ hoàn tác worker/server |
| File stream chưa close | Try-with-resources, bảo đảm response hoàn tất |
| Test so sánh String thay binary | Exact byte array hoặc stream digest + length |
| S3 bucket/credential dùng chung | Test-only bucket/prefix/credentials, không production |
| Test dùng fixed ID/sequence | UUID/namespace riêng |
| Race do global fault flag | Fault injection keyed theo fileId hoặc test instance |
| Test dựa vào sleep | Awaitility, barrier, bounded poll |
| DB migration không giống production | PostgreSQL Testcontainers + Hibernate validate |
| Cache Spring context giữ adapter cũ | Quản lý container/root lifecycle hoặc tách context |
| Test cleanup toàn DB/storage | Xóa chỉ fixture đã tạo; không deleteAll trên nơi dùng chung |

Chia suite theo mục tiêu:

- Unit: filename/MIME/ETag parser/policy.
- Adapter integration: local FS với `@TempDir` và S3-compatible provider với Testcontainers.
- Service/DB integration: Spring context + PostgreSQL, metadata/cas/cleanup job.
- HTTP integration: MockMvc, và `RANDOM_PORT` khi cần xác minh socket/upload limits/proxy behavior.
- Reliability integration: failed storage I/O, DB commit failure, concurrent replace/delete và cleanup recovery.
- Security integration: auth/scope/tenant/owner và presigned URL khi có.

## 29. Ma trận kiểm thử CRUD tối thiểu

| Case | HTTP/Service | Database | Blob/storage |
| --- | --- | --- | --- |
| Create hợp lệ | 201, ID/ETag | ACTIVE, SHA/size/owner đúng | Bytes đúng, key mới |
| Cùng filename hai lần | Hai IDs | Hai rows | Hai keys |
| Zero-byte/oversize | 4xx theo policy | Không có ACTIVE mới | Không partial blob |
| MIME/content invalid | 415/422 | Không row | Không blob lưu |
| Put thành công, DB fail | Lỗi đã chuẩn hóa | Không commit | Orphan cleanup/reconcile |
| GET đúng owner | 200 + exact bytes | Scoped ACTIVE lookup | Open đúng key |
| GET sai tenant | 404 | Không đổi | Không open blob |
| Metadata ACTIVE nhưng blob mất | Storage integrity error | Incident/reconcile | Missing được phát hiện |
| Replace đúng ETag | 200 + version tăng | New pointer + old cleanup job | New blob hoàn chỉnh |
| Replace stale ETag | 412 | Pointer winner không đổi | Loser blob cleanup |
| Concurrent replaces | Một commit | CAS/@Version hoạt động | Không overwrite |
| DELETE đúng ETag | 202 | DELETING + cleanup job | Có thể còn tạm |
| GET sau delete logical | 404 | DELETING | Không trả bytes |
| Worker delete thành công | Job DONE | DELETED | Blob vắng |
| Worker delete 503 | Retry/alert | DELETING/RETRY | Blob còn inaccessible |
| Worker crash sau delete | Recovery chạy lại | Eventually DONE | Idempotent delete |
| Cross-tenant attempts | 403/404 | Không sửa | Không mở/xóa key |
| Presigned upload hết hạn | Không hoàn tất | Pending/expired session | Staging cleanup |

Một assertion HTTP 201/200/202 không đủ; test phải quan sát **metadata DB và content/object** để khẳng định tính đúng đắn qua adapter.

## 30. Bài thực hành

**Bối cảnh:** Documents API nhận upload, đọc tệp, tạo revision mới và xóa tệp. PostgreSQL lưu metadata; local filesystem adapter lưu blob trong development/test và S3-compatible adapter có thể thay cho production.

Thực hiện:

1. Định nghĩa `BlobStorage.put/open/exists/delete` với contract lỗi, giới hạn bytes, checksum và key opaque.
2. Implement local adapter dùng private root, UUID key, staging file, SHA-256, atomic rename và strict path validation.
3. Tạo migration `stored_files` + `blob_cleanup_jobs`, entity với `@Version` và scoped repository query.
4. Implement create qua HTTP multipart → adapter put → metadata transaction commit, có best-effort cleanup và orphan sweeper.
5. Implement GET metadata/content với tenant/owner authorization, exact bytes, attachment/no-sniff/cache policy.
6. Implement update multipart revision + `If-Match`, put immutable blob key mới rồi transaction pointer swap + cleanup job.
7. Implement DELETE thành `DELETING`, trả 202; cleanup worker idempotent chuyển DELETED sau khi adapter xác nhận xóa.
8. Dùng JUnit 5 `@TempDir` kiểm local adapter: exact bytes, SHA, zero-byte, oversized, traversal, missing, duplicate delete.
9. Dùng `@SpringBootTest + MockMvc`, PostgreSQL Testcontainers và root test riêng để kiểm create→read→replace→delete.
10. Thêm tests về MIME spoofing, Unicode filename, header injection và cross-tenant/owner IDOR.
11. Inject lỗi storage put/delete, DB update conflict và worker failure; kiểm DB/blob/job state, không chỉ HTTP code.
12. Kiểm hai concurrent updates cùng ETag bằng barrier và optimistic lock.
13. Nếu production dùng S3, thêm MinIO/LocalStack Testcontainers test cho Put/Get/Delete/multipart/permissions/versioning.
14. Nếu sử dụng presigned upload hoặc antivirus, thêm trạng thái PENDING/SCANNING/QUARANTINED và các tests tương ứng.
15. Chạy suite hai lần, cleanup đúng IDs/keys riêng và kiểm không còn orphan quá deadline.

**Tiêu chí đạt:** Mỗi thao tác CRUD có bằng chứng trên **HTTP contract, database metadata và physical bytes/object**; version không bị mất khi concurrency; xóa có recovery khi storage lỗi; không có access trái quyền; không có blob orphan bị quên mà thiếu cơ chế cleanup/reconciliation.

## 31. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có phân biệt logical file ID, metadata và blob? | Schema + adapter + controller rõ ràng |
| Adapter có lưu đủ bytes và checksum? | Binary round-trip, SHA-256 assertion |
| Tệp quá lớn/zero-byte có được dọn staging? | Negative stream tests |
| Storage key có server-generated và private? | UUID key, path validation |
| Có kiểm MIME thực, filename, attachment? | Content validation + header tests |
| Download có scoped tenant/owner lookup? | IDOR/cross-tenant tests |
| Không expose raw path/bucket/credential? | Response/error shape |
| Create có xử lý DB fail sau put? | Orphan cleanup/sweeper tests |
| Download có phân biệt missing blob và missing metadata? | Integrity error vs resource 404 |
| Update có immutable new key, ETag và CAS? | 412 stale, pointer swap, optimistic lock |
| Cleanup key cũ có job bền vững? | Transaction metadata + cleanup row |
| Delete logical chặn GET ngay? | DELETING + 404 |
| Physical cleanup idempotent và retryable? | Failure injection + eventually DELETED |
| Worker có tránh xóa current active key? | Exact job key + guard |
| Test có streaming thay vì buffer file lớn? | InputStream/Resource + limits |
| Concurrent read/update/delete có policy rõ? | Barriers, version bytes |
| Có adapter tests cho object store dùng thật? | S3-compatible Testcontainers |
| S3 ETag có bị nhầm SHA-256? | App digest riêng |
| Presigned URL có expiry/scoping? | URL/complete validation |
| PostgreSQL có chạy migration đúng? | Testcontainers + validate |
| Test có tránh rollback che commit? | Query sau request, explicit cleanup |
| CI có cô lập root/bucket/ID/fault gates? | Temp paths, UUID, bounded polling |
| Có biết storage và DB không atomic? | Partial-success recovery tests |

**Ghi nhớ:** Kiểm thử CRUD tệp không chỉ kiểm API đã nhận multipart. Bạn phải chứng minh **bytes lưu đúng, metadata trỏ đúng phiên bản, user chỉ tải/xóa được tài liệu mình có quyền, update không phá bản đã commit và delete có khả năng hoàn tất sau lỗi storage**. Khi PostgreSQL và storage không chia sẻ transaction, thiết kế cleanup/reconciliation rồi kiểm thực tế từng ranh giới qua adapter và database.


