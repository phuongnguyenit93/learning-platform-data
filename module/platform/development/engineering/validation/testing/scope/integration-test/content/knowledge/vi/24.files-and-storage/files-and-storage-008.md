# Xác minh hành vi của trình giả lập so với dịch vụ lưu trữ mục tiêu

## Mục tiêu học tập

Một integration test lưu tệp vào MinIO hoặc LocalStack, đọc lại thành công và kết luận “dịch vụ lưu trữ chạy tốt”. Khi đưa lên cloud, một yêu cầu `HeadObject` bỗng trả `403` thay vì `404`; presigned URL chỉ hoạt động khi path-style được bật; metadata của một object bị khác sau multipart upload; hoặc yêu cầu xóa trả success nhưng phiên bản object cũ vẫn còn vì bucket bật versioning. **Bài test với trình giả lập có thể hoàn toàn xanh trong khi hệ thống thực vẫn sai**.

Bài học thuộc chương **Tệp và lưu trữ**, trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu của module là học kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài; sử dụng JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

Trong bài này, **trình giả lập (emulator)** là hệ thống chạy cục bộ/môi trường test cung cấp một phần giao thức của dịch vụ lưu trữ mục tiêu. Ví dụ: LocalStack mô phỏng một tập API AWS; MinIO là một triển khai S3-compatible object storage độc lập, **không phải bản sao mã nguồn hoặc đầy đủ tất cả semantics của Amazon S3**. **Dịch vụ mục tiêu (target)** là backend mà sản phẩm thật sẽ gọi, chẳng hạn Amazon S3, một dịch vụ S3-compatible của nhà cung cấp khác, Azure Blob Storage hoặc Google Cloud Storage. Không phải các API này đồng nhất.

Sau bài này, bạn sẽ:

- Phân biệt thành công trên emulator, thành công trên storage adapter và bằng chứng tương thích với target.
- Xây **ma trận hợp đồng**: upload/download/delete, key, checksum, ETag, metadata, list/pagination, versioning, permissions, errors, signed URLs và failure recovery.
- Thiết kế **contract suite chạy được ở cả emulator và target** bằng cùng test vectors, khác endpoint/credentials/bucket/namespace.
- Dùng JUnit 5, Spring TestContext, AWS SDK for Java v2, MinIO/LocalStack Testcontainers và PostgreSQL Testcontainers để quan sát dữ liệu thật.
- Phân loại sai khác do môi trường, SDK, emulator thiếu tính năng hay giả định của ứng dụng sai.
- Kiểm thử lỗi timeout, partial upload, cleanup và giới hạn transaction giữa metadata database và object storage.
- Lên kế hoạch chạy **fast local CI** và **real-provider sandbox verification** mà không đụng dữ liệu hay credential production.

## 1. Vì sao emulator pass vẫn chưa phải kết luận cuối?

Một trình giả lập là công cụ để developer chạy gần production hơn so với mock. Nó hỗ trợ những kiểm thử như: ứng dụng xây request đúng endpoint, sử dụng SDK thật, serialize request, upload bytes và nhận response. Tuy nhiên vẫn có giới hạn:

- Mức hỗ trợ API tùy phiên bản emulator và tính năng được bật.
- Error code, timing, headers, policy/IAM, ACL và encryption có thể khác.
- Những tính năng như versioning, multipart lifecycle, retention hoặc signed URL có thể được mô phỏng một phần.
- Các đặc tính về durability, replication, region redirect, networking hoặc throttling của dịch vụ cloud **không thể suy ra** từ một container local.
- Một số emulator mặc định “dễ tính” hơn production về permission, content headers hoặc checksum validation.
- Một số target thật là S3-compatible nhưng thực hiện những extension hoặc hạn chế riêng.

**Điểm mấu chốt:** *Emulator là một đối tác test hữu ích, nhưng không phải nguồn chân lý cho mọi hành vi của target.* Nguồn chân lý là **hợp đồng được công bố và được kiểm chứng trên dịch vụ mục tiêu theo phiên bản/cấu hình thực tế**.

### Phân biệt bốn loại bằng chứng

| Bằng chứng | Đã chứng minh | Chưa được chứng minh |
| --- | --- | --- |
| Unit test dùng mock `S3Client` | Service gọi adapter đúng tham số dự kiến | HTTP, authentication, serialization, object tồn tại |
| Integration test với emulator container | SDK/adapter và một backend local trao đổi dữ liệu thật | Tương thích hoàn toàn IAM, versioning, service limits |
| Contract test trên target sandbox | Hành vi thật của target **ở account/bucket/policy đã test** | Mọi region, tải production, mọi lỗi hiếm |
| Production monitoring/chaos có kiểm soát | Một số hành vi ở điều kiện thực | Không thể thay thế regression tests và hợp đồng |

Tránh cả hai thái cực: không xem emulator là production thật, nhưng cũng không loại bỏ emulator chỉ vì nó không mô phỏng được mọi điều. Emulator phù hợp với phần lớn regression tests nhanh; target sandbox kiểm những điểm khác biệt rủi ro cao.

## 2. Luồng tệp qua adapter và những chỗ có thể khác nhau

Bối cảnh: một Documents API lưu metadata file trong PostgreSQL và nội dung blob qua `BlobStorageAdapter` tới S3-compatible storage.

~~~mermaid
flowchart LR
    C["HTTP Client"] --> API["Spring MVC /api/files"]
    API --> S["FileApplicationService"]
    S --> DB["PostgreSQL metadata"]
    S --> A["BlobStorageAdapter"]
    A --> SDK["AWS SDK v2 / HTTP"]
    SDK --> E["Emulator: MinIO/LocalStack"]
    SDK -. "Target verification" .-> T["Target: S3 hoặc S3-compatible"]
    S --> J["Cleanup/outbox/reconciliation"]
~~~

Với cùng một API nghiệp vụ, những điều cần quan sát:

1. Controller xác thực user, kiểm owner/tenant và nhận multipart/body đúng giới hạn.
2. Service tạo logical file ID, storage key opaque, checksum/version.
3. Adapter gửi đúng `PutObject` hoặc multipart upload, đọc response/ack.
4. Metadata DB chỉ chuyển `ACTIVE` khi object lưu thành công theo contract.
5. `GetObject` trả đúng bytes, range/metadata/headers khi được hỗ trợ.
6. `DeleteObject` được diễn dịch đúng kể cả versioned bucket.
7. Khi storage timeout/permission denied, service không ghi metadata thành công giả.
8. Khi DB commit lỗi sau blob put, ứng dụng có đường cleanup/reconciliation.

Một integration test chỉ tạo row DB rồi mock adapter **không kiểm storage**. Một test chỉ gọi SDK trực tiếp **không kiểm business workflow**. Hai nhóm test bổ sung cho nhau.

## 3. Xác định target và các điều kiện bắt buộc trước khi test

Tên “S3-compatible” không đủ để biết semantics. Tạo một hồ sơ mục tiêu (*target profile*) có kiểm soát:

| Thuộc tính | Ví dụ cần ghi vào test profile |
| --- | --- |
| Provider/API | Amazon S3 hoặc tên sản phẩm S3-compatible |
| Endpoint/region | Endpoint test được phê duyệt, region cụ thể |
| Credentials | Account/role/service principal **test-only**, không dùng production key |
| Bucket/container | Bucket riêng theo run hoặc prefix có lifecycle cleanup |
| ACL/IAM | Chính sách put/get/list/delete, phiên bản, SSE, presign |
| Versioning | Disabled/Enabled/Suspended và retention |
| Encryption | SSE-S3, SSE-KMS, SSE-C, service-managed hoặc provider-specific |
| Object lock | Disabled/Enabled, legal hold/retention nếu áp dụng |
| Request/size limits | Số part, minimum part size, max object/key, metadata quota |
| Consistency | Read-after-write, list, overwrite/delete theo docs của chính target |
| HTTP transport | TLS, path-style/virtual-hosted-style, proxy, DNS, redirects |
| Retry/throttling | 429/503, rate limit, SDK retry strategy |
| SDK version | AWS SDK for Java v2 version đã khóa trong build |

Các giá trị này phải đến từ cấu hình do team lựa chọn, không đoán từ thương hiệu. Không biến một test chạy bằng admin credential thành bằng chứng user/application role đã được cấp đúng permissions.

### Hợp đồng cần được viết dưới dạng quan sát

Ví dụ thay vì nói “S3 giống filesystem” hãy nói:

- Một `PutObject` trả thành công phải tạo object có key, logical bytes và checksum đúng theo client hợp đồng.
- `GetObject` với key tồn tại và quyền đúng trả toàn bộ bytes/metadata cần thiết.
- Khi user không có quyền, adapter không tự diễn giải `403` thành “file không tồn tại” nếu chưa có bằng chứng.
- Lệnh xóa phải làm logical resource không truy cập được; cách xóa mọi physical versions cần chính sách riêng.
- Các thao tác cần idempotent bằng **key nghiệp vụ do service sinh**, không dựa vào filename.

## 4. Ma trận hành vi cần đối chiếu

| Nhóm | Trường hợp bắt buộc | Chỗ emulator dễ khác target |
| --- | --- | --- |
| Create | Put nhỏ, put 0 bytes, overwrite, metadata | Checksum/etag, MIME metadata |
| Read | GET full, HEAD, binary integrity | Error 403/404, range, stream timeout |
| List | Prefix, delimiter, pagination, continuation token | Ordering, giới hạn page và quyền list |
| Update | Put key mới, pointer swap, optimistic version | Object visibility và replace semantics |
| Delete | Delete missing/existing, repeated delete | Versioned delete marker, retention |
| Multipart | Initiate, upload parts, complete, abort | Part-size limits, ETag, orphan parts |
| Concurrency | Hai writers, read-during-delete | Race timing, conditional requests |
| Identity | Key charset, UTF-8, percent-encoding, slash | Path/host encoding và signing |
| Permissions | Put-only, Get-only, List-only, denied key | IAM/ACL/policy fidelity |
| Signed URL | GET/PUT, method, expiry, headers | Signing host, clock skew, redirects |
| Encryption | SSE headers và KMS | Emulator không có thật KMS/policy |
| Resilience | Timeout, 429/503, interrupted stream | Cloud network/region behavior |
| Quota/billing | Large object, throughput, request charges | Local container không mô phỏng giới hạn/billing |
| Observability | Request ID, retry attempts, trace | Headers và logging khác |

Không cần chạy toàn bộ trường hợp trên trong mỗi PR. **Phân nhóm theo rủi ro và khả năng mô phỏng**, giữ một hợp đồng chung tối thiểu và một nhóm target-only tests cho chức năng mà emulator không thể tái hiện trung thực.

## 5. Các dạng sai lệch cần nhận diện

### 5.1. Khác biệt về dữ liệu (*data semantics*)

- ETag có thể thay đổi theo cách upload, encryption và provider; không luôn là MD5.
- Content-Type/user metadata có thể được lưu hoặc chuẩn hóa khác.
- Một object với bytes rỗng có thể hợp lệ với object store, dù nghiệp vụ của bạn cấm.
- Range request, checksum headers, prefix delimiter và multipart completion có quy tắc cụ thể.

### 5.2. Khác biệt về authentication/authorization

- Local emulator dùng root access key hoặc IAM mô phỏng có thể cho phép mọi request.
- Target dùng role/service principal thực với bucket/resource policies.
- `HEAD`/`GET` trên missing key có thể trả 403 khi principal không có `ListBucket`; 404 không phải kết quả bất biến cho mọi credential.
- Presigned URL dựa vào signature, host, region, expiry, method và signed headers.

### 5.3. Khác biệt về triển khai/vận hành

- Docker network endpoint khác URL public có hostname/certificate xác thực.
- Server local có latency nhỏ, không có multi-region replication/partition thực.
- Throttling, retry và error response không giống target.
- Versioning/retention/replication/encryption có thể không được giả lập đầy đủ.

### 5.4. Khác biệt do chính SDK config

- Emulator chỉ chạy với `pathStyleAccessEnabled(true)` trong khi target hỗ trợ virtual-hosted-style.
- Bỏ qua TLS certificate validation để test pass rồi vô tình dùng ở production.
- Region/endpoint override sai làm signature mismatch.
- Retryer của SDK “sửa” transient problem, khiến test không quan sát được attempt count thật.
- Client tự động theo redirect hoặc xử lý exception khác nhau do HTTP transport.

**Nên ghi nhận sai lệch ở đúng layer**: adapter behavior, emulator implementation, IAM/account config, hoặc application contract. Không nới lỏng assertion chung chỉ để kết quả xanh.

## 6. Trình giả lập nào phù hợp với loại kiểm thử nào?

| Lựa chọn | Mục đích phù hợp | Giới hạn cần nêu |
| --- | --- | --- |
| In-memory fake `BlobStorage` | Unit test workflow/validation, không cần network | Không kiểm SDK, HTTP, provider errors |
| Local filesystem adapter + `@TempDir` | Stream, checksum, path traversal, atomic move | Không kiểm S3 signing, IAM, multipart API |
| MinIO container | S3-compatible object operations qua HTTP thật, local data lifecycle | Không phải Amazon S3/IAM/KMS/region behavior đầy đủ |
| LocalStack container | Một tập AWS API được mô phỏng, có thể test nhiều service tích hợp | Feature parity tùy phiên bản/edition/config, không chứng minh production IAM |
| Target provider sandbox | Kiểm hành vi thật của provider trong test account/project | Có chi phí, network/credential, cleanup và quota |
| Synthetic monitor đã phê duyệt | Phát hiện drift theo lịch trên target | Không thay contract suite, cần hạn chế side effects |

**Lưu ý:** MinIO là server object storage S3-compatible, không đơn giản là “mock” của AWS. Nó có hành vi riêng cần được đối xử như một backend thực nếu ứng dụng production **chính là MinIO**. Trong trường hợp đó, MinIO test có thể gần target hơn LocalStack, nhưng cấu hình deployment, versioning, quyền và TLS của production MinIO vẫn cần xác minh.

## 7. Thiết kế một contract suite chạy trên nhiều backend

Tránh copy hai bộ test rồi sửa assert tùy ý. Dùng một tập **test vectors chung** và một factory tạo adapter/backend theo profile.

~~~mermaid
flowchart TD
    V["Cùng Storage Contract Tests"] --> A["StorageClient / Adapter Factory"]
    A --> E["Profile emulator: Testcontainers endpoint"]
    A --> T["Profile target: sandbox endpoint"]
    V --> X["Common assertions: bytes, size, key, errors"]
    V --> P["Provider-specific assertions có ghi rõ"]
    E --> R["Report: emulator result"]
    T --> R2["Report: target result"]
    R --> D["Diff + risk classification"]
    R2 --> D
~~~

Điều kiện cho phép so sánh:

- Cùng *logical* request: key/value/headers, không nhất thiết cùng host/bucket name.
- Cùng SDK version và adapter code (không đổi behavior dựa vào “emulator mode” nếu mục tiêu là xác minh portability).
- Cùng dữ liệu fixture, bucket configuration được đối chiếu.
- Mọi side effects dùng namespace riêng theo test run và được cleanup.
- Các assertions shared phải là **invariants của sản phẩm**, không phải chi tiết implementation ngẫu nhiên.
- Khi khác biệt là hợp lệ do provider (ví dụ HTTP status/headers), normalize thành error/domain result có ghi rõ thay vì xóa test.

### Ví dụ contract theo hành động

~~~text
Contract: putObject_ThenReadBack_ReturnsIdenticalBytes
Given: bucket riêng, key generated, binary fixture
When : upload -> HEAD -> GET
Then : GET bytes == input
       declared/observed size == input length
       app-computed SHA-256 == SHA-256(GET bytes)
       bucket/key đúng fixture
Cleanup: delete created object(s)
Profiles: emulator + target sandbox
~~~

Test case có thể chạy ở hai tầng:

1. **SDK contract test:** gọi S3 client trực tiếp để chứng minh backend semantics.
2. **Application integration test:** gọi Spring MVC/service qua adapter + PostgreSQL để chứng minh metadata/transaction/security.

Nếu SDK test pass nhưng application test fail, nguyên nhân có thể nằm ở domain mapper, request validation, transaction hoặc cleanup orchestration, không phải provider.

## 8. Tách hợp đồng portable khỏi những tính năng target-only

Một interface chung `BlobStorage` nên mô tả những hành vi mà mọi provider được hỗ trợ có thể thực hiện:

~~~java
import java.io.IOException;
import java.io.InputStream;

public interface BlobStorage {

    StoredBlob put(
        String storageKey, InputStream data,
        long knownSize, String contentType
    ) throws IOException;

    BlobRead open(String storageKey) throws IOException;

    BlobHead head(String storageKey) throws IOException;

    void delete(String storageKey) throws IOException;
}

public record StoredBlob(
    String storageKey,
    long sizeBytes,
    String sha256
) {}

public record BlobHead(
    String storageKey,
    long sizeBytes,
    String contentType,
    String etag
) {}

public record BlobRead(
    InputStream body,
    long sizeBytes,
    String contentType
) implements AutoCloseable {

    @Override
    public void close() throws IOException {
        body.close();
    }
}
~~~

Trong phiên bản này, **storageKey do service sinh** để test có thể dùng cùng key logic khi chạy hai backends. Adapter phải validate key, giới hạn bytes/size, không tự overwrite nếu product contract cấm. Có thể cho adapter sinh key trong một thiết kế khác; quan trọng là key **không từ filename chưa tin cậy** và semantics được công bố.

Đối với API như S3 versioning, legal hold, retention policy hoặc presigned URLs, hãy tạo một **provider-specific capability** thay vì thêm method không thể triển khai đúng trên mọi backend:

~~~java
interface VersionedObjectOperations {
    String putVersion(String key, byte[] bytes);
    void deleteSpecificVersion(String key, String versionId);
}

interface PresignedUploadOperations {
    java.net.URI presignPut(
        String key, java.time.Duration validity);
}
~~~

**Không** coi thiếu method trong adapter là dấu hiệu provider không hỗ trợ; đó có thể là lựa chọn domain contract chủ động. Contract suite chung cần kiểm các guarantees mà ứng dụng thật dựa vào.

### Chuẩn hóa lỗi tại adapter boundary

~~~java
sealed interface StorageFailure
    permits StorageNotFound, StorageForbidden,
            StorageUnavailable, StorageConflict {}

record StorageNotFound(String key) implements StorageFailure {}
record StorageForbidden(String operation) implements StorageFailure {}
record StorageUnavailable(boolean retryable) implements StorageFailure {}
record StorageConflict(String reason) implements StorageFailure {}
~~~

Đây là các type mô tả domain error classification, không phải exception implementation hoàn chỉnh. Adapter thực cần map HTTP status/SDK exception với **context permission và operation**, không gộp `403`/`404` thành một trường hợp khi khác nhau về bảo mật.

## 9. Chọn bytes test để bắt lỗi serialization thực

Dùng một bộ fixture có chủ đích:

| Fixture | Mục đích | Assertion |
| --- | --- | --- |
| `byte[]{0,1,2,(byte)255}` | Không bị chuyển qua String/UTF-8 | Exact byte equality |
| File rất nhỏ (1 byte) | Boundary trong SDK | Content length đúng |
| File 0 bytes | Phân biệt storage contract với business policy | SDK có thể nhận; domain có thể cấm |
| 1–5 MiB binary | Streaming/payload | SHA-256 + size |
| Trên multipart threshold | Multipart logic | Complete, abort, byte integrity |
| Có filename tiếng Việt | Header/metadata encoding | Không phá storage key, download name an toàn |
| Có key chứa slash/space/Unicode | URL encoding/signing | Đúng behavior theo provider và key policy |
| Content-type khai sai | Không tin MIME của client | Domain validation phát hiện |
| Metadata gần giới hạn provider | Header count/size | Rejection hoặc success theo contract |
| Keys cùng prefix | List/pagination | Không bỏ sót/lặp key |

**Không đưa dữ liệu production hoặc tài liệu khách hàng vào fixture.** Sinh file binary deterministic bằng seeded PRNG hoặc static test bytes không nhạy cảm, không hardcode credential thật.

### Checksum riêng, không mặc định ETag là digest

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256Hex(byte[] content) throws Exception {
    return HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256").digest(content));
}
~~~

Application-computed digest xác nhận **logical bytes**. S3 ETag không được mặc nhiên dùng làm SHA-256 hoặc MD5 của file, nhất là với multipart upload/encryption; nếu cần checksum server-side, sử dụng cơ chế checksum API đúng provider và test cụ thể.

## 10. CRUD: mỗi thao tác cần quan sát điều gì?

### Create/Put

- SDK/adapter trả success, object có key đã định.
- `HEAD` và `GET` đọc lại đúng size, content type và bytes.
- Metadata không bị lost/changed nếu client cung cấp.
- Với key đã tồn tại, chính sách overwrite/conditional put được xử lý đúng.
- Khi upload fail giữa stream, không có object hoàn chỉnh được tham chiếu bằng metadata ACTIVE.
- Nếu multipart đã khởi tạo nhưng chưa complete, có đường abort/lifecycle cleanup.

### Read/Get/Head

- GET body bằng exact bytes; stream được đóng trong mọi nhánh.
- HEAD trả size/content type/metadata phù hợp contract.
- Range/conditional GET chỉ được yêu cầu nếu API đã công bố hỗ trợ.
- Missing key với principal được phép có thể trả `404`; với principal thiếu `ListBucket` một số API S3 có thể trả `403`, phải test profile quyền đúng.
- Object chưa/đã bị logical delete không được public dù blob vẫn còn.

### List

- Prefix, delimiter, maxKeys và continuation token đều được kiểm.
- List không nhất thiết là sorted lexicographically cho mọi bucket configuration/provider; không assert thứ tự ngoài điều target cam kết.
- Không trộn objects của hai namespace/tests; client có thể không có permission list dù được quyền GET key cụ thể.
- Với nhiều pages, phải exhaust continuation tokens; một trang rỗng không luôn nghĩa không còn objects nếu next token vẫn có.

### Delete

- Key mất khỏi logical view theo contract của provider và account configuration.
- Repeated delete an toàn/idempotent nếu domain contract chọn vậy.
- Versioning có thể tạo delete marker; không kết luận physical byte erasure từ response `204`.
- Tác vụ cleanup/metadata trong PostgreSQL cần trạng thái pending/done/retry tương ứng.

## 11. Hiểu consistency và thời điểm quan sát

Với Amazon S3 hiện đại, các operation PUT/overwrite/DELETE và LIST có mô hình strong read-after-write consistency trong phạm vi API được công bố. Tuy nhiên điều này **không đồng nghĩa** mọi S3-compatible provider, layer cache/CDN, cross-region replication, event notifications hoặc các thành phần nghiệp vụ khác đều có cùng guarantees. Trước khi viết retry/polling, xác định target thật và đúng lớp được kiểm.

~~~mermaid
sequenceDiagram
    participant C as Test
    participant S as Object store
    participant D as Metadata DB
    C->>S: PUT key=abc
    S-->>C: Success
    C->>S: HEAD/GET abc
    S-->>C: Bytes + metadata
    C->>D: COMMIT row storage_key=abc
    D-->>C: Done
    Note over C,D: DB và object store vẫn là hai commit khác nhau
~~~

Các quan sát không tương đương:

| Quan sát | Ý nghĩa |
| --- | --- |
| `PUT` ack | Object write được backend xác nhận theo contract |
| `GET` trả dữ liệu mới | Có read visibility cho client/query hiện tại |
| `LIST` thấy key | Index/list visibility |
| Metadata DB commit | Business resource trỏ tới key đã được lưu |
| Event `ObjectCreated` tới consumer | Event notification được phân phối, có thể bất đồng bộ/duplicate |
| Replica/backup có bytes | Phụ thuộc replication/backup, không suy ra từ PUT ack |

Nếu product cần một chính sách "read-after-write within N seconds", có thể dùng bounded polling trong test; nhưng **đừng che một vi phạm strong-consistency contract thật bằng sleep dài**. Với eventual layer như CDN/replica, test phải ghi rõ consistency window và nguồn dữ liệu.

## 12. Versioning, delete marker và “xóa thành công”

Khi versioning bật, một key có thể trỏ đến nhiều object versions. Với S3-style versioned bucket, xóa key **không nêu versionId** thường tạo delete marker làm version hiện hành không thể truy cập như trước; bản object cũ vẫn có thể tồn tại dưới version ID và phụ thuộc retention/policy có thể lấy lại.

~~~mermaid
flowchart TD
    K["Key docs/report.pdf"] --> V1["Version v1: bytes A"]
    K --> V2["Version v2: bytes B"]
    K --> M["Delete marker (current)"]
    M --> GET["GET key không có versionId → not found theo contract"]
    V1 --> R1["GET versionId=v1 khi được phép"]
    V2 --> R2["GET versionId=v2 khi được phép"]
~~~

**Không** dựa vào emulator không bật versioning để kết luận đã purge dữ liệu nhạy cảm. Những việc cần test trên target:

- Tạo v1, v2; xác nhận version IDs nếu API cung cấp.
- Xóa không nêu version → xác minh current GET/HEAD semantics và delete marker.
- Xóa một version cụ thể → xác minh chỉ version đó bị xóa và yêu cầu quyền tương ứng.
- Retention/object lock/legal hold → delete có thể thất bại hoặc không được purge.
- Tính đúng đắn của cleanup job khi metadata dùng storageKey không lưu versionId.
- Các quy định backup/replication không được suy ra từ một SDK delete response.

### Physical erase khác logical hide

HTTP `DELETE /api/files/{id}` của ứng dụng có thể trả `202 Accepted` sau khi metadata chuyển `DELETING` và ghi cleanup job. Client không được đọc nữa, nhưng object store có thể vẫn giữ bytes trong các version/snapshots. Test cần tách **logical access revocation** khỏi **physical deletion** và chính sách retention.

## 13. Authorization: lỗi 403/404 không giống nhau trên mọi backend

Một phần quan trọng để phân biệt emulator với target là sử dụng **đúng application identity và policy**.

| Identity/config | Operation | Điều cần kiểm |
| --- | --- | --- |
| Test admin/root key | PUT/GET/DELETE | Smoke test backend, **không** chứng minh least privilege |
| Application writer | PUT vào prefix được phép | Succeed, không được đọc/xóa ngoài quyền |
| Application reader | GET/HEAD vào prefix được phép | Succeed, PUT bị từ chối |
| Identity chỉ GetObject, không ListBucket | GET một key thiếu | Có thể `403` thay `404` theo S3 semantics |
| Identity khác tenant/prefix | GET object của tenant khác | Denied, không lộ bytes/metadata |
| Application delete role | Delete đúng prefix | Succeed theo versioning policy |
| Role thiếu quyền KMS decrypt | GET object SSE-KMS | Bị từ chối dù S3 GetObject có vẻ đủ |
| Presigned anonymous client | GET/PUT URL có chữ ký | Succeed trong phạm vi signature/expiry/header |

Một emulator có thể không mô phỏng đủ IAM, bucket policy condition, KMS grants, resource-based policy hoặc temporary credentials. Hãy coi **negative permission tests trên sandbox target** là bằng chứng quan trọng, dùng roles hạn quyền test-only.

### Đừng lộ existence qua adapter

Nếu business policy là không tiết lộ file của tenant khác, controller phải xác minh scoped metadata **trước khi** gọi storage. Một response `403`/`404` từ cloud provider không thay thế resource-level authorization của ứng dụng. Không cho user tự gửi raw object key để bypass metadata lookup.

## 14. Multipart upload, abort và trạng thái chưa hoàn tất

Khi file lớn hơn threshold, SDK có thể thực hiện multipart upload:

~~~mermaid
flowchart LR
    A["CreateMultipartUpload"] --> P1["UploadPart #1"]
    P1 --> P2["UploadPart #2 ..."]
    P2 --> C{"CompleteMultipartUpload?"}
    C -->|Success| O["Object hoàn chỉnh"]
    C -->|Error/cancel| X["AbortMultipartUpload"]
    X --> Y["Cleanup orphan parts"]
~~~

**Các trường hợp phải test:**

- File dưới threshold: upload bình thường; GET trả exact bytes.
- File trên threshold: các parts ghép đúng thứ tự và checksum.
- Part bị lỗi: upload không bị coi là hoàn tất; abort/uncommitted parts được cleanup.
- Complete request trả lỗi/timeout: kết quả có thể chưa rõ; kiểm HEAD/status theo provider trước khi retry/cleanup.
- Client bị ngắt giữa upload: không để session multipart mồ côi vô hạn.
- Part number, ETag và minimum part size: áp dụng **quy tắc target thật**, không suy từ emulator.
- Retry một part có thể ghi đè part cùng part number; kiểm response/error handling đúng.
- Abort không luôn giải phóng ngay mọi part đang upload đồng thời; cần cleanup/lifecycle phù hợp.

S3 multipart ETag thường không phải content MD5; tránh dùng nó thay digest application. Nếu SDK dùng multipart tự động, test phải xác định **threshold và client implementation**; một file nhỏ có thể không hề đi qua multipart path.

### Test contract cho upload bị cắt giữa chừng

~~~text
Given: fresh test bucket + unique key + large deterministic bytes
When : upload multipart, inject failure ở part 2
Then : adapter trả lỗi rõ phân loại retryable/permanent
       không có metadata DB ACTIVE trỏ incomplete object
       in-progress multipart session bị abort hoặc có cleanup plan
       nếu remote outcome unknown, không xóa key hiện tại của phiên khác
After: retry bằng policy phù hợp -> GET bytes/digest chính xác
~~~

Không dựa vào một fake không thực thi `CreateMultipartUpload`/`AbortMultipartUpload` thật rồi tuyên bố path multipart đã được kiểm. Nếu emulator hỗ trợ API nhưng bỏ qua parts, đánh dấu trường hợp này là **target-only verification**.
## 15. Presigned URL: chữ ký, hostname và expiry

Khi ứng dụng cho browser upload/download trực tiếp, API có thể cấp **presigned URL**. URL ký thường ràng buộc method, bucket, key, host, query, signed headers và thời gian hiệu lực. Một URL chạy với emulator `localhost` có thể thất bại ở target vì TLS, region, virtual-hosted-style, DNS hoặc CORS.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant A as Documents API
    participant S as Presigner
    participant O as Object store
    U->>A: Xin upload session
    A->>A: Kiểm tenant/quota + sinh opaque key
    A->>S: Presign PUT key, expiry, headers
    S-->>A: URL và required headers
    A-->>U: Signed URL
    U->>O: PUT bytes + signed headers
    O-->>U: HTTP result
    U->>A: Complete(uploadId)
    A->>O: HEAD/GET size, checksum, key
    A-->>U: ACTIVE hoặc reject/quarantine
~~~

| Test | Kỳ vọng |
| --- | --- |
| Gửi đúng URL và signed headers | Object nằm đúng key đã ký |
| Thay HTTP method, key hoặc query đã ký | Signature bị từ chối |
| Thiếu/sai signed Content-Type | Bị từ chối nếu header đó được ký |
| Host/region không khớp | Không âm thầm ghi sang key khác |
| URL đã hết hạn | Target từ chối theo clock/policy |
| Browser CORS preflight origin sai | Không được phép theo bucket CORS |
| Complete khi object chưa tồn tại | Không có metadata ACTIVE |
| Complete sai size/checksum | Không nhận file hợp lệ |
| Complete với tenant khác | Không thể vượt quyền dù đoán uploadId |

Một test chỉ assert `presignPutObject()` trả URI khác null **chưa chứng minh** upload/download hoạt động. Dùng HTTP client độc lập gọi URL trên emulator và target sandbox, đồng thời kiểm CORS của browser khi cần. Không log full presigned URL vì chữ ký của nó là temporary credential.

## 16. SDK errors và retry semantics phải được kiểm đúng

AWS SDK v2 thường cung cấp `S3Exception` khi backend trả lỗi HTTP và `SdkClientException` khi có lỗi transport/TLS/DNS/timeout. Phân loại đơn giản:

~~~java
import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.s3.model.S3Exception;

enum StorageErrorKind {
    NOT_FOUND, FORBIDDEN, RETRYABLE, OUTCOME_UNKNOWN,
    BAD_REQUEST
}

static StorageErrorKind classify(RuntimeException error) {
    if (error instanceof S3Exception remote) {
        int code = remote.statusCode();
        if (code == 403) return StorageErrorKind.FORBIDDEN;
        if (code == 404) return StorageErrorKind.NOT_FOUND;
        if (code == 429 || code == 500 || code == 502
                || code == 503 || code == 504) {
            return StorageErrorKind.RETRYABLE;
        }
        return StorageErrorKind.BAD_REQUEST;
    }
    if (error instanceof SdkClientException) {
        // Timeout sau PutObject có thể xảy ra khi
        // remote đã ghi object nhưng response bị mất.
        return StorageErrorKind.OUTCOME_UNKNOWN;
    }
    return StorageErrorKind.OUTCOME_UNKNOWN;
}
~~~

Đây là **pseudocode phân loại sơ bộ**, không bao quát mọi HTTP method, provider-specific code `SlowDown`, IAM policy và request body semantics. Không parse raw exception message để phân biệt permission, missing key và timeout.

### Một số kiểm thử trọng yếu

- `403` không được chuyển thành `NOT_FOUND` mà không xem xét principal và operation.
- `HEAD` key thiếu nhưng caller không có `ListBucket` có thể trả `403` trên S3, không bắt buộc `404`.
- `PutObject` timeout có **outcome unknown**: có thể HEAD/GET/checksum lại với key ổn định; không tạo blob mới mù.
- `DeleteObject` timeout cũng có thể đã xóa xong; adapter nên có idempotent delete contract.
- SDK có thể retry trước khi business layer nhận lỗi; test đo **attempts theo từng tầng** chứ không suy từ một exception.
- Retry 503 cần hữu hạn và có deadline; tránh retry storm từ SDK + service + cleanup worker.

## 17. Cấu hình AWS SDK v2 cho emulator

Một test client dùng S3-compatible API qua HTTP thật:

~~~java
import java.net.URI;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;

static S3Client emulatorClient(
        URI endpoint, String key, String secret) {
    return S3Client.builder()
        .endpointOverride(endpoint)
        .region(Region.of("us-east-1"))
        .credentialsProvider(
            StaticCredentialsProvider.create(
                AwsBasicCredentials.create(key, secret)))
        .serviceConfiguration(
            S3Configuration.builder()
                .pathStyleAccessEnabled(true)
                .build())
        .build();
}
~~~

**Chỉ dùng static test credentials trên emulator.** Target sandbox cần identity/role/temporary credentials được phê duyệt; không hardcode production key, không tắt TLS verification.

PUT/HEAD/GET/DELETE thật:

~~~java
import java.util.UUID;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.model.*;

String bucket = "it-files";
String key = "contract/" + UUID.randomUUID() + ".bin";
byte[] original = {0, 1, 2, (byte)255};

s3.putObject(
    PutObjectRequest.builder()
        .bucket(bucket).key(key)
        .contentType("application/octet-stream")
        .build(),
    RequestBody.fromBytes(original));

var head = s3.headObject(
    HeadObjectRequest.builder()
        .bucket(bucket).key(key).build());

byte[] downloaded = s3.getObjectAsBytes(
    GetObjectRequest.builder()
        .bucket(bucket).key(key).build())
    .asByteArray();

assertThat(head.contentLength()).isEqualTo(original.length);
assertThat(downloaded).isEqualTo(original);

s3.deleteObject(
    DeleteObjectRequest.builder()
        .bucket(bucket).key(key).build());
~~~

Đây là đoạn test method giả định đã có `S3Client s3`, bucket được tạo và AssertJ. File lớn cần Path/stream/transfer manager phù hợp, không dùng `RequestBody.fromBytes` với một mảng vài GiB. Đây chỉ kiểm SDK/storage, chưa kiểm HTTP API hoặc PostgreSQL metadata.

## 18. MinIO + PostgreSQL Testcontainers và Spring TestContext

Ví dụ Spring Boot 3.1+, JUnit 5, PostgreSQL Testcontainers và MinIO container:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class StorageEmulatorIntegrationIT {
    private static final String USER = "it-access";
    private static final String PASS = "it-secret-test-only";

    @Container
    static final GenericContainer<?> minio =
        new GenericContainer<>(
            "minio/minio:RELEASE.2025-02-07T23-21-09Z")
            .withEnv("MINIO_ROOT_USER", USER)
            .withEnv("MINIO_ROOT_PASSWORD", PASS)
            .withCommand("server", "/data", "--address", ":9000")
            .withExposedPorts(9000)
            .waitingFor(
                Wait.forHttp("/minio/health/ready")
                    .forPort(9000));

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void storageProperties(
            DynamicPropertyRegistry registry) {
        registry.add("app.storage.endpoint", () ->
            "http://" + minio.getHost()
            + ":" + minio.getMappedPort(9000));
        registry.add("app.storage.access-key", () -> USER);
        registry.add("app.storage.secret-key", () -> PASS);
        registry.add("app.storage.region", () -> "us-east-1");
        registry.add("app.storage.path-style", () -> "true");
        registry.add("app.storage.bucket", () -> "it-files");
    }

    // Autowire real S3Client/BlobStorage/JdbcTemplate/MockMvc.
    // Create test bucket before each suite.
}
~~~

**Cần điều chỉnh theo project:** Spring Boot phải có bean S3Client/adapter đọc `app.storage.*`, migrations PostgreSQL và bucket setup trước test. Testcontainers không tự provision S3 client/bucket khi một `GenericContainer` MinIO được tạo. Image/tag là ví dụ cần dự án pin và xác minh ở registry; bước viết bài này **không chạy Docker/build**. Root key trong container chỉ chứng minh basic API, không chứng minh IAM của Amazon S3.

Có thể tạo bucket bằng một `@BeforeAll` non-static với `@TestInstance(PER_CLASS)` sau khi inject S3 client, hoặc một setup bean đã xác định thứ tự. Không dùng static test method với `@Autowired` instance field chưa khởi tạo. Cẩn thận ApplicationContext caching giữ adapter sau khi container dừng.

## 19. Shared contract tests chạy trên hai backends

Tạo một base class JUnit dùng chung vectors và assertions:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.*;
import org.junit.jupiter.api.*;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.*;

abstract class SharedS3Contract {
    protected abstract S3Client s3();
    protected abstract String bucket();

    private final List<String> cleanupKeys = new ArrayList<>();

    @Test
    void putGetHead_haveSameBytesAndSize() {
        String key = "contract/" + UUID.randomUUID() + ".bin";
        cleanupKeys.add(key);
        byte[] data = {0, 1, 2, (byte)255};

        s3().putObject(
            PutObjectRequest.builder()
                .bucket(bucket()).key(key)
                .contentType("application/octet-stream")
                .build(),
            RequestBody.fromBytes(data));

        var head = s3().headObject(
            HeadObjectRequest.builder()
                .bucket(bucket()).key(key).build());

        byte[] actual = s3().getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(bucket()).key(key).build())
            .asByteArray();

        assertThat(head.contentLength()).isEqualTo(data.length);
        assertThat(head.contentType())
            .isEqualTo("application/octet-stream");
        assertThat(actual).isEqualTo(data);
    }

    @AfterEach
    void cleanup() {
        for (String key : cleanupKeys) {
            s3().deleteObject(
                DeleteObjectRequest.builder()
                    .bucket(bucket()).key(key).build());
        }
        cleanupKeys.clear();
    }
}
~~~

Một implementation cung cấp emulator S3 client và một implementation cung cấp sandbox target S3 client cho các abstract methods. Các client/bucket được inject theo test profile; không dùng globals ngầm.

**Giả định cleanup:** Bucket dùng shared suite không bật versioning/retention, caller có `DeleteObject`. Với versioned target, cần lưu và xóa đúng **version IDs/delete markers**, không dùng một delete không nêu version để tuyên bố đã purge.

Shared tests cần bổ sung: binary SHA-256, metadata headers, list pagination, wrong permissions, missing object, ETag/versioning và multipart. Những capability chỉ target hỗ trợ được đặt test riêng với bằng chứng rõ ràng.

## 20. Sandbox target phải opt-in và có guard an toàn

~~~java
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

@EnabledIfEnvironmentVariable(
    named = "RUN_STORAGE_TARGET_TESTS",
    matches = "true")
class TargetSandboxContractIT extends SharedS3Contract {
    // S3Client dùng approved sandbox identity/region.
    // Trước PUT/DELETE xác minh account ID, bucket allowlist.
}
~~~

Một target sandbox runner cần:

1. Kiểm caller identity qua service thích hợp (ví dụ AWS STS) và đối chiếu **test account allowlist**.
2. Bucket/prefix/region nằm đúng sandbox, không production.
3. Role chỉ có quyền cần thiết; không fallback production credentials khi config thiếu.
4. Key prefix theo `it/<run-id>/<case-id>`, unique và có cleanup.
5. Có giới hạn số object, bytes, thời gian và chi phí.
6. Theo dõi versionId và multipart upload IDs để cleanup đúng.
7. Không chạy load/chaos vô điều kiện lên cloud thật.
8. Không log access key, Authorization header hay presigned URL.

**Target test skipped không có nghĩa PASS compatibility.** Pipeline cần hiển thị `SKIPPED_TARGET_NOT_VERIFIED` và có release gate thích hợp cho case target bắt buộc.

## 21. Differential report: so sánh kết quả có cấu trúc

Một observation:

~~~json
{
  "case": "put-head-get",
  "profile": "emulator",
  "observed": {
    "putSucceeded": true,
    "sizeBytes": 4,
    "etagPresent": true,
    "sha256": "<digest-of-test-fixture>"
  }
}
~~~

| Emulator | Target | Diễn giải |
| --- | --- | --- |
| PASS | PASS | Invariant đã xác minh trên hai test profiles |
| PASS | FAIL | **Rủi ro portability**; điều tra trước release |
| FAIL | PASS | Emulator/config local có thể không parity |
| FAIL | FAIL | Có thể lỗi ứng dụng hoặc contract/fixture |
| PASS | SKIPPED | **Chưa có bằng chứng trên target** |
| UNSUPPORTED | PASS | Target-only test bắt buộc nếu feature được dùng |

Ví dụ:

~~~text
CASE: head-missing-without-list-permission
EMULATOR: 404 NoSuchKey
TARGET: 403 AccessDenied
CLASSIFICATION: Permission-dependent difference
APPLICATION IMPACT: Không map 403 thành file missing
ACTION: Add target-only IAM test + fix adapter mapping
~~~

Không thay shared contract thành “chấp nhận mọi 4xx”. Phải tách operation, principal, bucket policy và nghĩa business của kết quả.

## 22. IAM, versioning và encryption cần target-only evidence

Một emulator dùng root credentials có thể chấp nhận các hành vi mà production IAM, KMS hoặc retention từ chối:

| Principal / config | Operation | Điều cần kiểm trên target |
| --- | --- | --- |
| Writer chỉ prefix A | PUT A/key, PUT B/key | Allowed A, denied B |
| Reader chỉ prefix A | GET A/key, DELETE A/key | Allowed GET, denied DELETE |
| Reader thiếu ListBucket | HEAD key thiếu | Status theo permission contract |
| Role thiếu KMS decrypt | GET SSE-KMS object | Denied đúng nguyên nhân |
| Cleanup role | Delete đúng prefix/version | Không xóa object ngoài phạm vi |
| Versioning enabled | DELETE key | Delete marker vs phiên bản còn lại |
| Object lock/retention | Delete object locked | Hạn chế theo policy |
| Presigned anonymous client | GET/PUT signed URL | Chỉ method/key/time đã ký |

Ứng dụng vẫn phải kiểm owner/tenant qua metadata PostgreSQL **trước** khi gọi object store, vì application S3 role có thể đọc được nhiều prefixes hơn một end-user. Một test authorization bằng mock JWT không tự chứng minh IAM target; hai lớp quyền cần test riêng.
## 23. Đồng thời, conditional requests và consistency của revision

Một backend có thể hỗ trợ conditional requests như `If-Match`/`If-None-Match` cho một số operations, nhưng không được suy rằng mọi S3-compatible provider hỗ trợ mọi điều kiện write giống POSIX filesystem. Ứng dụng nên ưu tiên **immutable blob keys** và lưu revision hiện hành bằng metadata row có optimistic locking.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as File Service
    participant O as Object Store
    participant D as PostgreSQL
    A->>S: Update file If-Match "v3"
    B->>S: Update file If-Match "v3"
    S->>O: PUT opaque newKey-A
    S->>O: PUT opaque newKey-B
    S->>D: CAS revision v3 -> v4, point newKey-A
    D-->>S: COMMIT
    S->>D: CAS revision v3 -> v4, point newKey-B
    D-->>S: Conflict
    S->>O: Cleanup newKey-B (best effort)
    S-->>A: 200, ETag "v4"
    S-->>B: 412 Precondition Failed
~~~

Ma trận race:

| Tình huống | Kết quả đúng | Sai lầm cần tránh |
| --- | --- | --- |
| Hai updates cùng version | Một commit, một 412/409 | Silent overwrite |
| GET trước pointer swap | Một revision nguyên vẹn | Trộn bytes hai revisions |
| GET sau pointer swap | Revision mới đúng checksum | Metadata mới nhưng blob cũ |
| DELETE sau replace | Xóa đúng key trong cleanup job | Xóa current active key do race |
| PUT timeout nhưng đã lưu object | Reconcile bằng key/digest | Tạo key mới vô tội vạ |
| Duplicate cleanup | Idempotent delete | Xóa nhầm object của test khác |
| LIST trong lúc concurrent writes | Theo contract target | Giả định snapshot/order ngoài guarantee |
| Multipart complete timeout | Kiểm remote outcome | Tuyên bố fail/abort khi remote đã complete |

Nếu download đã mở stream từ revision cũ, cleanup ngay lập tức có thể làm client mất dữ liệu tùy filesystem/provider. Khi cần bảo đảm đọc nguyên revision, có thể thêm retention window, lease/ref-count hoặc versioning policy. Test concurrency bằng barriers/latches ở các điểm cụ thể; không dựa vào `Thread.sleep` để mong tái hiện race.

## 24. Fault injection: cái gì kiểm ở emulator, cái gì cần target?

| Fault | Công cụ phù hợp | Bằng chứng |
| --- | --- | --- |
| Network read timeout | Proxy/fault decorator trong CI | Outcome unknown và retry policy |
| Storage trả 503 | Proxy/adapter injection | Bounded retry, không metadata ACTIVE giả |
| Put success, DB commit fail | PostgreSQL Testcontainers + test fault | Orphan cleanup/reconciliation |
| DB commit, blob delete fail | Fault-injected storage | DELETING + retry job |
| Multipart part fail | Proxy nếu emulator hỗ trợ multipart đúng | Abort/cleanup incomplete parts |
| Presigned URL đổi signed header | Gọi signed URL bằng HTTP client | Signature rejected |
| Bucket IAM policy sai | Role hạn quyền thật trên target | Denied đúng principal/action |
| KMS decrypt permission thiếu | Target sandbox có KMS | Encryption auth behavior |
| Region redirect/TLS | Staging/target network thật | Adapter config đúng |
| Provider rate limiting | Giả lập có hạn mức hoặc sandbox approved | Retry budget và deadline |
| Object version lock/retention | Target versioned bucket | Xóa theo policy |
| Object store notifications | Target nếu emulator không parity | Event routing/deduplication |

Có thể tạo fault decorator cho mỗi storage key:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class OneShotDeleteFault implements BlobStorage {
    private final BlobStorage delegate;
    private final Set<String> failKeys =
        ConcurrentHashMap.newKeySet();

    OneShotDeleteFault(BlobStorage delegate) {
        this.delegate = delegate;
    }

    void failNextDelete(String key) {
        failKeys.add(key);
    }

    public void delete(String key) throws IOException {
        if (failKeys.remove(key)) {
            throw new IOException("Injected storage outage");
        }
        delegate.delete(key);
    }

    public StoredBlob put(
            String key, InputStream in, long length, String type)
            throws IOException {
        return delegate.put(key, in, length, type);
    }

    public BlobRead open(String key) throws IOException {
        return delegate.open(key);
    }

    public BlobHead head(String key) throws IOException {
        return delegate.head(key);
    }
}
~~~

Fault decorator này kiểm **logic của ứng dụng khi adapter throw lỗi**, không chứng minh target thật sẽ ném chính xác exception đó. Nó có state riêng theo key nên ít làm nhiễu các tests song song hơn global boolean. Test phải xác nhận fault thật sự bị kích hoạt, rồi quan sát side effects.

### Retry timeout cần trả lời hai câu hỏi

1. Request đã thực thi side effect bên ngoài chưa?
2. State trong database và cleanup job có thể phục hồi mà không tạo orphan/lost file không?

Nếu không biết câu trả lời thứ nhất, chuyển sang **reconcile** bằng stable key và HEAD/GET/checksum hoặc provider API phù hợp; không đánh đồng timeout với "đã thất bại".

## 25. PostgreSQL metadata + object storage: full integration

Một bài test CRUD tệp phải kết hợp service/domain với storage adapter và PostgreSQL. Ví dụ:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Documents API
    participant O as MinIO hoặc Target
    participant D as PostgreSQL
    participant W as Cleanup worker
    C->>A: POST /api/files multipart
    A->>O: PUT generated blob key
    O-->>A: Success
    A->>D: INSERT stored_files ACTIVE
    alt DB commit thành công
        D-->>A: COMMIT
        A-->>C: 201 + fileId + ETag
    else DB commit lỗi
        D-->>A: ROLLBACK
        A->>W: Best-effort delete/reconcile
        A-->>C: Failure
    end
~~~

Một integration suite nên assert ở **ba nơi**:

- **HTTP:** `201`/`200`/`202`, ID, ETag, headers, binary body và permission.
- **PostgreSQL:** `stored_files` đúng owner, tenant, checksum, current storage key, version/status; `blob_cleanup_jobs` đúng key cũ.
- **Object store:** GET bytes bằng checksum, object tồn tại/mất đúng thời điểm, phiên bản/retry/lifecycle theo provider.

### Khi metadata và blob bị lệch

| Cửa sổ lỗi | DB | Object store | Recovery |
| --- | --- | --- | --- |
| PUT chưa xong | Không ACTIVE | Incomplete/staging | Abort/sweep |
| PUT xong, DB rollback | Không metadata mới | Orphan blob | Cleanup/sweeper |
| DB update pointer đã commit, xóa old key lỗi | New key ACTIVE | Old key còn | Cleanup job retry |
| DELETE chuyển DELETING, object delete timeout | DELETING | Có thể còn hoặc đã mất | Reconcile/idempotent delete |
| Delete object thành công, mark job DONE thất bại | DELETING/job pending | Object đã mất | Retry delete + finalize |
| Metadata ACTIVE nhưng object mất | ACTIVE | Missing | Incident, không giả 404 user |
| Hai updates cùng version | Một revision thắng | Hai blob mới có thể được tạo | Cleanup loser key |

Không dùng `@Transactional` trên full integration test và tin rằng rollback test thread sẽ rollback S3 object. JDBC transaction không tự rollback external PUT/DELETE; Kafka consumer hoặc HTTP server thread cũng có thể dùng transaction độc lập.

### Test trực tiếp trên target: chọn scope

Đối với CRUD logic và orphan cleanup, một MinIO + PostgreSQL suite là bằng chứng quan trọng. Trên target sandbox chỉ cần chạy những business flows bị ảnh hưởng bởi **provider-specific behavior** hoặc là release-critical: IAM, signed URL, versioning, encryption, lifecycle và object-store notifications.

## 26. Khi có messaging: outbox và storage event vẫn phải được kiểm

Ứng dụng có thể phát `FileUploaded`/`FileDeleted` qua Kafka hoặc nhận object-store notifications để kích hoạt scan/indexing.

- Viết DB metadata + outbox record trong **cùng PostgreSQL transaction**.
- Relay publish Kafka sau commit; ACK của Kafka không chứng minh file đã được scan/downloadable.
- Consumer idempotent theo event ID và version; replay không được xóa key đang ACTIVE của revision mới.
- Object-store notification có thể bất đồng bộ, duplicate hoặc không đảm bảo thứ tự toàn cục. Hợp đồng event phải căn cứ vào target thật.
- Với antivirus, object không được ACTIVE/downloadable khi chưa scan an toàn; trạng thái PENDING/SCANNING/QUARANTINED phải được test.
- Nếu emulator không phát notification giống target, test contract consumer bằng Kafka Testcontainers, và một test riêng trên target sandbox để kiểm wiring notification.

| Case | Bằng chứng |
| --- | --- |
| DB commit fail sau PUT | Không phát `FileUploaded` thành công |
| Outbox relay crash sau Kafka ACK | Event có thể duplicate; consumer dedupe |
| Blob deleted rồi cleanup event redelivered | Không xóa current key mới |
| Target notification đến trễ | Consumer xử lý đúng version/state |
| Notification payload không parse được | Quarantine/DLT theo policy |
| Scan timeout | Không công bố nội dung chưa an toàn |

Broker event, SQL commit và blob PUT là **ba tài nguyên khác nhau**. Test “message published” không đủ chứng minh đã lưu file hoàn chỉnh.

## 27. Observability và evidence để phân tích chênh lệch

Một kết quả differential test hữu ích nên lưu:

- Test case ID, SDK version, adapter commit/revision.
- Emulator version hoặc target provider/region/bucket capability profile.
- Operation (PUT/HEAD/GET/LIST/DELETE), file size, SHA-256 fixture.
- HTTP status, SDK error code, request ID/provider trace ID nếu có.
- Relevant response headers, excluding credentials/signed query.
- SDK/service retry attempts, duration/deadline, failure-injection point.
- PostgreSQL row/version/cleanup status sau thao tác.
- Result: PASS, FAIL, SKIPPED_TARGET_NOT_CONFIGURED, NOT_SUPPORTED_EMULATOR.
- Expected difference, severity, owner và action.

Ví dụ:

~~~text
CASE: delete-versioned-key
EMULATOR PROFILE: versioning disabled
TARGET PROFILE: versioning enabled
EMULATOR OBSERVED: GET after delete -> missing
TARGET OBSERVED: delete marker; historical versions remain
CLASSIFICATION: Configuration/semantics difference
RISK: Not sufficient for physical erasure requirement
ACTION: Test version-specific delete and lifecycle/retention
OWNER: Storage integration team
~~~

Không log access keys, full presigned URL, Authorization header, khách hàng/tên file nhạy cảm hoặc raw content. SHA-256 của fixture vô hại có thể lưu, nhưng production data digest cũng cần xét chính sách bảo mật vì có thể cho phép đối chiếu sự tồn tại của file đã biết.

## 28. CI isolation và lịch chạy target

~~~mermaid
flowchart TD
    PR["PR changes"] --> U["Unit tests"]
    U --> I["Integration: PostgreSQL + MinIO/LocalStack"]
    I --> C["Shared portable contract + injected faults"]
    C --> P{"PASS?"}
    P -->|No| F["Fail PR"]
    P -->|Yes| Q["Merge candidate"]
    Q --> T["Target sandbox tests có guard"]
    T --> R["Differential report"]
    R --> G{"Required checks PASS?"}
    G -->|No| B["Block release / investigate"]
    G -->|Yes| OK["Release decision"]
~~~

Quy tắc triển khai:

1. Pin image/tag/digest emulator và SDK version để test có tính lặp.
2. Container dynamic port, readiness probe; không sleep cố định.
3. Mỗi suite/test có namespace riêng: `it/<run-id>/<case-id>`.
4. Không dùng cùng Kafka consumer group cho observer và application listener.
5. Không dùng global mutable failure flag khi parallel.
6. Awaitility/bounded polling cho async cleanup/notification, deadline hữu hạn.
7. Theo dõi keys, versions, multipart upload IDs và staging objects để cleanup đầy đủ.
8. Cleanup bằng exact recorded resources, không delete-all bucket/table.
9. Guard bucket/account allowlist **trước** mọi thao tác target destructive.
10. Tránh dùng real customer data, credentials hoặc production bucket.
11. Với versioned bucket, cleanup cần xóa đúng versions/delete markers; một `DeleteObject` có thể chưa đủ.
12. Một test skipped phải được report đúng, không biến thành pass tương thích.
13. Nếu cost cao, đưa capability target-only vào nightly/release gate nhưng giữ CI emulator nhanh trên PR.
14. Khi thay SDK/emulator/target bucket policies, chạy lại differential suite có owner theo dõi.

### Trạng thái test và quality gate

| Tình huống | Báo cáo phù hợp |
| --- | --- |
| Emulator pass + target pass | Verified trên hai profiles |
| Emulator pass + target chưa chạy | Emulator PASS, target NOT VERIFIED |
| Emulator không hỗ trợ feature | NOT_SUPPORTED_EMULATOR, không fail chung khi đã có target test |
| Target credential bị thiếu | CONFIGURATION BLOCKER tại release gate nếu mandatory |
| Target trả khác contract | Compatibility FAIL, cần điều tra |
| Infrastructure outage | Infra failure riêng, retry CI có hạn mức |

Một test cloud trả 503 do outage không phải lý do để tự đổi requirement thành “bất kỳ kết quả nào cũng được”; cần phân loại environment incident và product regression.

## 29. Ma trận regression emulator–target

| Tính năng | Emulator CI | Target sandbox | Bằng chứng |
| --- | --- | --- | --- |
| Put/Get binary | Bắt buộc | Bắt buộc | Exact bytes, digest, size |
| HEAD metadata/type | Bắt buộc | Bắt buộc | Fields theo contract |
| Zero-byte vs business rule | Có | Khi cần | API validation không rò |
| Missing GET có quyền list | Có | Có | NOT_FOUND đúng |
| Missing GET không quyền list | Nếu IAM hỗ trợ | **Bắt buộc khi có policy này** | 403/404 |
| Key encoding (UTF-8, space, slash) | Có | Có | Signed path/key đúng |
| List prefix 2+ pages | Có | Có | Continuation không sót |
| Repeated delete | Có | Có | Idempotent theo contract |
| Versioned delete marker | Nếu parity | Bắt buộc nếu versioning bật | Versions/markers |
| Multipart complete/abort | Nếu parity | Bắt buộc khi dùng | Parts, checksum, cleanup |
| Signed URL expiry/headers | Có | Bắt buộc khi dùng | HTTP client thực |
| SSE-KMS | Không kết luận IAM từ emulator | Bắt buộc khi dùng | KMS permissions |
| Object lock/retention | Khi supported | Bắt buộc khi dùng | Deny/retention |
| 503/timeout | Injected fault | Optional approved | Retry/unknown outcome |
| DB commit fail sau PUT | PostgreSQL + emulator | Theo risk | Orphan cleanup |
| Two concurrent revisions | PostgreSQL + emulator | Theo risk | @Version/CAS |
| DELETE cleanup failed/retry | Có | Theo risk | DELETING, retry DONE |
| Cross-tenant HTTP access | Spring integration | Target IAM riêng khi cần | Không lộ nội dung |
| Object-store events | Nếu supported | Khi app dùng | Notification routing/dedup |
| Re-run CI hai lần | Bắt buộc | Khi budget cho phép | Fixture isolation |

Các dòng target-only có thể không chạy trên mỗi PR, nhưng không được bị quên khỏi verification plan. Ma trận cần được cập nhật khi target thay policy, SDK đổi signing behavior hoặc emulator upgrade.

## 30. Bài thực hành

**Bối cảnh:** Documents API dùng Spring Boot, PostgreSQL metadata và một S3-compatible `BlobStorageAdapter`. Test PR chạy MinIO/LocalStack container; production hướng tới một object store cụ thể. Hãy chứng minh mức độ tương thích **theo bằng chứng**, không theo lời quảng cáo “S3-compatible”.

Thực hiện:

1. Ghi target profile: provider, region, bucket, IAM policies, versioning, encryption/KMS, multipart threshold, signed URL style, SDK version.
2. Định nghĩa adapter contract `put/open/head/delete` và các invariants về opaque key, byte length, checksum, errors.
3. Dựng PostgreSQL và MinIO Testcontainers với dynamic endpoint, bucket test-only, migration thật.
4. Viết shared JUnit suite kiểm Put/Head/Get/Delete với binary fixture và app-computed SHA-256.
5. Chạy lại shared suite trên sandbox target bằng role/credentials test-only với guard account/bucket.
6. Thêm list pagination, wrong key encoding, unicode/display name và missing-key semantics.
7. Tạo reader/writer/denied roles rồi kiểm Get/Head/Delete đúng quyền, đặc biệt 403 vs 404.
8. Viết presigned PUT/GET test bằng HTTP client độc lập: method/header/host/expiry.
9. Khi target bật versioning, kiểm two versions, delete marker, version-specific cleanup; không dùng shared cleanup không version.
10. Thử multipart complete/abort và đối chiếu behavior khi part lỗi, không để incomplete parts orphan.
11. Viết Spring full-context test: HTTP upload → S3 adapter → PostgreSQL ACTIVE → HTTP download exact bytes.
12. Inject DB commit fail sau PUT và blob delete 503 sau logical delete; kiểm cleanup/orphan reconciliation.
13. Test hai concurrent updates cùng If-Match, đảm bảo chỉ một version thắng và blob loser được dọn.
14. Nếu dùng notifications/Kafka, kiểm outbox after-commit và consumer dedupe bằng Testcontainers; verify target notification riêng.
15. Tạo differential report phân biệt invariant, expected differences, unsupported emulator feature và target tests chưa chạy.
16. Tạo CI plan: emulator suite trên PR, target sandbox suite khi release/nightly, quota/cost guard và cleanup exact prefix/versions.
17. Chạy lại suite ít nhất hai lần để xác minh không phụ thuộc fixture cũ và không xóa resource ngoài test run.

**Tiêu chí hoàn thành:** Ba kết luận riêng biệt được chứng minh:

- **Application integration đúng:** API/service/PostgreSQL/adapter trả kết quả và dữ liệu chính xác.
- **Emulator integration đúng:** SDK gọi backend local thật, đúng bytes/metadata/errors trong phạm vi được hỗ trợ.
- **Target compatibility đã kiểm ở các tính năng cần thiết:** trên role/bucket/configuration sandbox cụ thể; mục nào chưa test phải ghi **NOT VERIFIED**, không báo PASS.

## 31. Checklist trước khi review

| Câu hỏi | Bằng chứng |
| --- | --- |
| Đã phân biệt fake, emulator và target? | Profile và giới hạn kết luận |
| Target/region/bucket/IAM có xác định rõ? | Capability matrix |
| SDK và emulator version có pin? | CI config |
| Có shared contract suite trên hai backend? | Cùng test vectors |
| Có tách portable invariants và provider-only? | Report phân loại |
| PUT/GET có byte-for-byte và SHA? | Binary fixture/checksum |
| Không giả định ETag là MD5/SHA-256? | Digest ứng dụng riêng |
| HEAD content type/size đúng? | Response assertions |
| Missing/Forbidden có đúng permission? | IAM target tests |
| Có list prefix/pagination? | Multi-page tests |
| Presigned URL có test HTTP thật? | Signed method/header/expiry/host |
| Multipart complete/abort được kiểm? | Part failure fixture |
| Versioning/delete markers được kiểm khi dùng? | Target versions |
| SSE-KMS/retention được kiểm khi dùng? | Sandbox permissions |
| Unsupported emulator feature có được đánh dấu? | NOT_SUPPORTED thay vì PASS |
| Spring MVC + PostgreSQL + object store có test chung? | Full-context tests |
| Blob orphan sau DB commit fail có recovery? | Sweeper/fault injection |
| DELETE physical và logical có tách? | DELETING + cleanup job |
| Concurrent replace/delete bảo vệ current key? | CAS/@Version tests |
| Notification/Kafka được kiểm nếu có? | Outbox/consumer test |
| Fault injection có scoped và bounded? | Per-key gates, deadline |
| CI không dùng production credentials/bucket? | Account guard |
| Cleanup version/parts có ghi nhận? | Key/version/uploadId tracking |
| Tests bị skip có bị hiểu nhầm pass không? | Release gate |
| Có telemetry cho provider differences? | Request IDs, SDK errors, diff |
| Có reverify khi SDK/target config đổi? | Regression plan/owner |

**Ghi nhớ:** Emulator giúp tạo một môi trường test nhanh và cô lập, nhưng **dịch vụ lưu trữ mục tiêu mới cung cấp bằng chứng cuối cho các semantics riêng mà sản phẩm thật dựa vào**. Hãy kiểm chung bytes, metadata và workflow; kiểm riêng permissions, signing, versioning, multipart và retention trên target. Một kết quả "PASS trên MinIO/LocalStack" chỉ đúng trong phạm vi mô phỏng đã được xác nhận, không thay thế kiểm chứng target sandbox.




