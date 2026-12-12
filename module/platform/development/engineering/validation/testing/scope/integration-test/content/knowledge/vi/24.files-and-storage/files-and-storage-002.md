# Đường dẫn, encoding, quyền và quy tắc đặt tên

## 1. Bài toán: upload thành công nhưng file được lưu sai nơi hoặc sai nội dung

Giả sử một hệ thống Order cho người dùng tải lên hóa đơn PDF qua `POST /orders/{orderId}/attachments`. API trả `201 Created`, nhưng khi CI chạy trên Windows thay vì Linux, đường dẫn lưu trữ chứa ký tự `U+005C` được diễn giải khác; khi khách hàng tải lại, tên `Hóa đơn tháng 12.pdf` bị lỗi dấu, file CSV bị mất dòng, hoặc tài khoản tenant B tải được file của tenant A vì backend chỉ kiểm tra tên file chứ không kiểm tra quyền. Một trường hợp nguy hiểm hơn: tên tệp `../../config/application.yml` hoặc một symbolic link trong thư mục upload khiến server ghi ra ngoài vùng lưu trữ cho phép.

Đây đều là lỗi **tích hợp** giữa HTTP multipart, Java/Spring, filesystem hoặc object storage, database metadata, security identity và môi trường hệ điều hành. Một unit test chỉ `verify(storageService).save(file)` không chứng minh được bytes, đường dẫn, charset, quyền và trạng thái vật lý cuối.

Bài học **Đường dẫn, encoding, quyền và quy tắc đặt tên** thuộc chương **Tệp và lưu trữ** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi module là học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để xây dựng suite ổn định trong CI.

Sau bài, bạn có thể:

- Phân biệt **original filename**, **logical object ID**, **filesystem path**, **object key**, **URL** và **database metadata**.
- Kiểm tra canonicalization, path traversal, symlink, race giữa kiểm tra và sử dụng (TOCTOU), relative/absolute paths.
- Chọn và kiểm thử Unicode normalization, UTF-8, binary integrity, content type, BOM, newline và encoding khi import/export.
- Kiểm tra quyền file/directory, owner, POSIX permission, Windows ACL, container UID/GID, cloud IAM và quyền truy cập ở cấp ứng dụng/tenant.
- Thiết kế quy tắc đặt tên không va chạm, không phụ thuộc input không đáng tin cậy và có thể mở rộng sang object storage.
- Thực hành JUnit 5 `@TempDir`, Spring Boot HTTP multipart thực, PostgreSQL Testcontainers và S3-compatible test storage.
- Viết negative tests, tạo fault có kiểm soát và dọn sạch fixture để chạy CI ổn định.

**Nguyên tắc trọng tâm:** “file đã lưu” là một khẳng định nhiều tầng. Một bài integration test có giá trị phải biết **bytes được ghi ở đâu**, **với tên/key nào**, **ai có thể đọc/sửa/xóa**, và **hệ thống nhận biết đúng kết quả khi một tầng khác thất bại**.

## 2. Ví dụ xuyên suốt: Order Attachment API và những ranh giới cần kiểm chứng

Giả sử người dùng tạo attachment cho một order:

```mermaid
flowchart LR
    C["HTTP multipart client"] --> S["Spring Boot API + Security"]
    S --> V["Filename, MIME, content, authorization validation"]
    V --> M[("PostgreSQL: attachment metadata")]
    V --> F["Storage adapter"]
    F --> FS[("Local filesystem / mounted volume")]
    F --> OBJ[("S3-compatible object storage")]
    M --> E["Outbox / Kafka attachment.created"]
    C --> GET["GET /orders/{id}/attachments/{attachmentId}"]
    GET --> S
```

Một attachment minh họa:

```json
{
  "attachmentId": "att-2bc4",
  "tenantId": "tenant-A",
  "orderId": "order-42",
  "originalFilename": "Hóa đơn tháng 12.pdf",
  "storageKey": "tenant-A/orders/order-42/attachments/att-2bc4",
  "mediaType": "application/pdf",
  "sizeBytes": 20580,
  "sha256": "the-full-sha256-hex-of-the-file",
  "status": "AVAILABLE"
}
```

Các giá trị trên là **mô hình dữ liệu**, không phải hash thật có thể dùng kiểm tra. Metadata này phải tách rõ:

| Trường | Bản chất | Điều cần kiểm tra |
| --- | --- | --- |
| `attachmentId` | ID logic do server sinh | Unique và gắn đúng owner/order |
| `originalFilename` | Tên hiển thị do client cung cấp, không đáng tin cậy | Hiển thị an toàn, không quyết định đường dẫn ghi |
| `storageKey` | Vị trí lưu do server quản lý | Namespace, tenant ownership, naming convention |
| `mediaType` | Kiểu nội dung theo contract | Không chỉ tin header do client tự gửi |
| `sizeBytes` | Độ dài bytes đã xác nhận | Khớp object thực, giới hạn upload |
| `sha256` | Checksum cho bytes đã lưu | Khớp lại khi download, không dùng làm authorization |
| `status` | Trạng thái workflow | Không công bố AVAILABLE trước khi storage sẵn sàng |

### 2.1. Các hợp đồng nghiệp vụ mẫu

- Khách hàng tenant A được tải file của order A lên và tải xuống.
- Khách hàng tenant B không được đọc, ghi đè, xóa hoặc liệt kê file A.
- Người dùng được giữ nguyên tên hiển thị Unicode nếu hợp lệ, nhưng **server không sử dụng tên ấy làm tên tệp vật lý**.
- File download phải trùng từng byte với file upload, không biến đổi tùy ý vì charset/newline.
- Lỗi storage không được tạo một attachment `AVAILABLE` trỏ tới object chưa tồn tại.
- Mọi fixture và file test có `testRunId` hoặc namespace riêng; cleanup không xóa tệp của bài khác.

### 2.2. Cùng một ca kiểm thử cần ba nguồn bằng chứng

```text
Client boundary:
  HTTP 201/4xx/5xx, response header, attachmentId

Metadata boundary:
  PostgreSQL committed row, tenant/order/key/status

Storage boundary:
  File/object thực tồn tại, bytes/hash, quyền và namespace
```

HTTP 201 một mình **không đủ** nếu metadata đã commit nhưng file bị mất. File tồn tại một mình cũng không chứng minh tenant policy hoặc metadata consistency.

## 3. Từ vựng: tên tệp không phải đường dẫn, đường dẫn không phải URL

| Khái niệm | Ví dụ | Lưu ý |
| --- | --- | --- |
| Original filename | `Hóa đơn.pdf` | Untrusted display metadata |
| Logical attachment ID | `att-2bc4` | Do hệ thống sinh, dùng trong API |
| Relative filesystem path | `attachments/att-2bc4` | Được giải nghĩa tương đối với một base directory |
| Absolute filesystem path | `/var/app/data/attachments/att-2bc4` | OS/filesystem-specific, không expose làm public API |
| Canonical/real path | Đường dẫn sau khi OS resolve symlinks/actual entries | Thường yêu cầu path tồn tại |
| Object storage key | `tenant-A/orders/42/attachments/att-2bc4` | Chuỗi định danh object, không nhất thiết là path filesystem |
| HTTP URL path | `/orders/42/attachments/att-2bc4` | Có percent-encoding và routing rules |
| Object URI | `s3://bucket/key` | Scheme-specific, không phải local POSIX path |
| Physical filename | `att-2bc4.bin` | Có thể khác original filename |
| Content-Disposition filename | `filename*` hoặc `filename` | Header download, cần encoding/quoting đúng |

### 3.1. Không ghép nhiều lớp bằng string concatenation

Phản ví dụ:

```java
String target = uploadRoot + "/" + multipartFile.getOriginalFilename();
Files.copy(multipartFile.getInputStream(), Path.of(target));
```

Đây là lỗi về **trust boundary**: tên do client gửi có thể chứa `..`, `/`, `U+005C`, ký tự điều khiển hoặc collision. Trên Windows, tên có thể có ký tự `:` liên quan drive/alternate data streams; một số tên được hệ điều hành dành riêng. Không sử dụng `getOriginalFilename()` làm storage path trực tiếp.

Mẫu tốt hơn:

```java
String attachmentId = UUID.randomUUID().toString();
Path storagePath = storageRoot.resolve(attachmentId + ".bin");
String displayName = validateDisplayName(
    multipartFile.getOriginalFilename()
);
```

`validateDisplayName` là helper domain chưa hiện thực ở ví dụ này. **ID server sinh** và **display name client cung cấp** là hai giá trị riêng; vẫn cần bảo vệ `storageRoot`, kiểm tra quyền, directory/symlink và ghi file an toàn.

### 3.2. Path separator khác nhau giữa hệ điều hành

- POSIX filesystem dùng `/` phân tách path components.
- Windows chấp nhận `U+005C` và trong nhiều API cả `/`; có drive letters, UNC paths và filesystem rules riêng.
- `java.nio.file.Path` dùng provider của hệ điều hành/runtime. Một chuỗi `C:\\temp\\a.txt` không có cùng nghĩa khi parse trên Linux.
- S3-compatible object keys thường là **chuỗi key**, ký tự `/` dùng như naming convention/prefix; không có nghĩa server thực có các directories POSIX tương ứng.

Test chỉ chạy trên Linux không chứng minh tất cả Windows path semantics, và ngược lại. Nếu application cần hỗ trợ cả hai, hãy viết tests theo OS hoặc định nghĩa **portable filename policy** nghiêm ngặt hơn.

## 4. Java NIO: resolve, normalize, toAbsolutePath và toRealPath

Java `Path` là abstraction cho file paths; các operations có semantics khác nhau.

```java
Path root = Path.of("/srv/orders/uploads");
Path candidate = root.resolve("tenant-A/../tenant-B/a.pdf");

System.out.println(candidate);
System.out.println(candidate.normalize());
System.out.println(candidate.toAbsolutePath());
```

Trên một môi trường POSIX phù hợp, `normalize()` có thể loại bỏ `tenant-A/..` theo **cú pháp**. Nó **không truy cập filesystem**, không kiểm tra permission và **không tự resolve symbolic links**.

### 4.1. Bảng phân biệt

| API | Tác dụng | Điều không bảo đảm |
| --- | --- | --- |
| `root.resolve(child)` | Ghép path theo provider semantics | Child an toàn; nếu child absolute, có thể bỏ qua root |
| `path.normalize()` | Xóa `.`/`..` có thể triệt tiêu theo cú pháp | Không có symlink/permission/TOCTOU |
| `path.toAbsolutePath()` | Chuyển thành path tuyệt đối theo working directory | Không resolve symlink |
| `path.toRealPath()` | Lấy real filesystem path, path phải tồn tại | Không giữ an toàn trước thay đổi concurrent sau lần kiểm tra |
| `Files.exists(path)` | Thử kiểm tra tồn tại | Kết quả có thể sai do quyền/race, không làm create atomic |
| `Files.isReadable(path)` | Thử kiểm tra quyền tại thời điểm đó | Operation sau chắc chắn đọc được |
| `Files.createDirectories(path)` | Tạo directories còn thiếu | Input đã được authorization/sandbox |
| `Files.move(..., ATOMIC_MOVE)` | Yêu cầu atomic move khi provider hỗ trợ | Cross-filesystem atomicity hoặc durability sau mất điện |

### 4.2. Chặn absolute path từ client

```java
Path userPath = Path.of(clientValue);
if (userPath.isAbsolute()) {
    throw new IllegalArgumentException("Absolute path not allowed");
}
```

Kiểm tra này phụ thuộc OS/provider đang chạy. `C:\\Windows\\...` có thể không được coi là absolute trên Linux; nếu dữ liệu được chuyển tới Windows host/storage khác, test cần **portable/path-policy validation** ngoài `Path.isAbsolute()`. Cách an toàn hơn cho upload API thường là **không chấp nhận path từ client**, chỉ nhận tên hiển thị và dùng server-generated object ID.

### 4.3. Không dùng current working directory làm nguồn chân lý

```java
Path.of("uploads").toAbsolutePath();
```

Phụ thuộc `user.dir`, cách chạy Maven/Gradle, Docker WORKDIR hoặc CI agent. Nếu contract là lưu vào `app.storage.root`, test phải assert effective configured root và định tuyến tới `@TempDir`/volume riêng, không ngầm lấy vị trí project checkout.

## 5. Path traversal, canonicalization và kiểm tra containment

Một hệ thống cho phép API truy cập file theo relative path có thể bị tấn công bằng:

```text
../secrets.txt
../../config/application.yml
..\\..\\Windows\\system.ini
%2e%2e%2fconfig
%252e%252e%252fconfig
//server/share/other.txt
```

Những chuỗi này là **đầu vào thử nghiệm an toàn ở isolated test environment**, không phải chỉ dẫn truy cập máy khác. Percent-encoding được xử lý ở URL/HTTP layer; double-decoding và separator transformations có thể khiến validation tại một tầng thấy giá trị khác tầng storage. Hãy ghi rõ **đầu vào nào được decode, mấy lần và ở layer nào**.

### 5.1. Containment kiểm tra bằng Path, không dùng string startsWith

Phản ví dụ:

```java
if (target.toString().startsWith(root.toString())) {
    // Có thể chấp nhận /data/uploads-evil/...
}
```

Với `root=/data/uploads`, một string `/data/uploads-evil/file` có prefix giống nhưng không phải child path. Dùng path component comparison:

```java
Path base = configuredRoot.toAbsolutePath().normalize();
Path target = base.resolve(relativeInput).normalize();

if (!target.startsWith(base)) {
    throw new SecurityException("Outside allowed root");
}
```

Đây chỉ là **kiểm tra lexical containment**. Nó vẫn chưa an toàn với symlinks trong root, mount/reparse points, thay đổi thư mục giữa check và write, hoặc đường dẫn được interpret bởi hệ thống khác. Với upload thông thường, giảm bề mặt tấn công bằng cách **không cho client điều khiển relativeInput**.

### 5.2. Đừng dùng `resolve()` với path tuyệt đối từ client

Theo semantics của Java `Path.resolve`, nếu `other` là absolute path, kết quả thường là `other` thay vì child của base; nếu không kiểm tra containment đúng thì hệ thống có thể ghi ngoài root.

### 5.3. Validation phải xảy ra trước mọi side effect

Nếu API chặn `../` và trả `400`, test cần thêm assertions:

- Không có file nào được tạo ngoài storage root.
- Không có metadata row `AVAILABLE` được commit.
- Không có event `attachment.created` được publish.
- Hệ thống không xóa/ghi đè một sentinel file được tạo riêng trong test.

Một status 400 tự nó chưa chứng minh file đã không bị ghi rồi mới bị từ chối.

## 6. Symlink, hard link, mount và TOCTOU: normalize chưa đủ

Giả sử root có entry:

```text
/srv/uploads/customer-A/shortcut -> /srv/secrets
```

`/srv/uploads/customer-A/shortcut/credentials.json` **có lexical prefix** thuộc uploads, nhưng khi filesystem resolve symlink nó có thể trỏ ra ngoài. Trên Windows còn có junctions/reparse points; mount points cũng thay đổi vùng truy cập thật. Hard links có thể trỏ cùng inode với một file khác ở nơi đủ quyền, nên chỉ so tên đường dẫn chưa cho biết identity của file.

### 6.1. Real-path checks hữu ích nhưng không giải quyết race

```java
Path rootReal = configuredRoot.toRealPath();
Path candidateReal = candidate.toRealPath();

if (!candidateReal.startsWith(rootReal)) {
    throw new SecurityException("Resolved outside root");
}
```

Đoạn này phù hợp để **kiểm tra một file đang tồn tại** khi môi trường filesystem được kiểm soát. Tuy nhiên, một actor khác có quyền sửa directory tree có thể thay symlink **sau lần check** và trước lần mở file. Với file mới chưa tồn tại, `candidate.toRealPath()` cũng không dùng trực tiếp được.

### 6.2. Phòng thủ theo threat model

- Không để user khác ghi vào các parent directories của storage root.
- Dùng private directory với ownership/quyền đúng và server-generated filename.
- Từ chối symlink entries nếu contract không hỗ trợ; xem `NOFOLLOW_LINKS` ở operations có liên quan.
- Tạo file mới bằng `CREATE_NEW`, giúp thất bại nếu entry cuối đã tồn tại và tránh check-then-create thông thường.
- Khi threat model có adversary cùng filesystem liên tục thay directories, cân nhắc **directory-handle-relative operations** như `SecureDirectoryStream` (nếu provider hỗ trợ), OS sandbox/container policy hoặc file service tách biệt. Không tự kết luận `normalize()` + `startsWith()` chống hoàn toàn TOCTOU.
- Khi đọc lại file, kiểm chứng owner/tenant qua metadata và object ID, không cho client chọn arbitrary path.

### 6.3. Test symlink phải có điều kiện môi trường

Trên Windows, tạo symbolic link có thể cần quyền Developer Mode hoặc đặc quyền tùy cấu hình. Trên Linux trong container có thể được phép, nhưng mount/security profile khác nhau. Nếu tạo symlink không được, test cần **abort/skip với lý do rõ** thay vì giả vờ pass. Với môi trường bắt buộc bảo vệ symlink attack, phải có CI runner có khả năng chạy test này hoặc một security integration suite riêng.

### 6.4. Không tạo sentinel ngoài phạm vi test

Để kiểm thử traversal, tạo `@TempDir` chứa cả `allowed/` và `forbidden-sentinel.txt` trong **cùng sandbox test**. Gửi input cố thoát `allowed/`, assert sentinel không đổi. Không thử trên `/etc/passwd`, cấu hình production hoặc thư mục cá nhân của developer.

## 7. Quy tắc đặt tên: phân biệt logical ID, display name và physical key

Một naming policy nên viết thành hợp đồng trước khi viết code:

```text
Attachment ID:        UUID/ULID hoặc ID do server cấp
Tenant namespace:     tenant ID đã xác thực, không lấy tự do từ body
Order namespace:      order ID đã kiểm tra thuộc tenant
Physical file name:   attachment ID + extension nội bộ nếu cần
Original display name: metadata riêng, không tham gia resolve()
Object storage key:   v1/<tenant>/<order>/<attachmentId>
```

### 7.1. Đặc điểm của một storage key tốt

- **Unique** theo namespace cần thiết, không collision khi hai users upload cùng tên.
- **Stable** sau khi upload hoặc có versioning/migration policy rõ.
- **Không phụ thuộc tên tệp người dùng**; rename display name không di chuyển object trừ khi business requirement.
- **Không tiết lộ PII** không cần thiết trong key hoặc URL.
- **An toàn với filesystem/object-store parser** của adapter; không chấp nhận `..`, absolute paths hoặc separators không đáng tin cậy.
- **Có ownership**: tenant/order/attachment được xác minh từ database/security context.
- **Dễ cleanup** theo testRunId hoặc exact attachment IDs, không xóa cả shared bucket.

### 7.2. UUID không tự tạo authorization

Một UUID khó đoán **không thay thế quyền**. Nếu API `GET /attachments/{uuid}` không kiểm tra tenant/order, kẻ biết hoặc nhận được URL vẫn có thể truy cập object. Tương tự, một pre-signed URL là capability tạm thời; người sở hữu URL có thể truy cập trong thời hạn và policy ký, cần giới hạn TTL/method/resource đúng.

### 7.3. Collision và overwrite policy

Hai upload cùng `invoice.pdf` có thể là hai attachments hợp lệ. Nếu storage path dựa trên filename, request sau có nguy cơ overwrite request trước. Sử dụng ID mới hoặc versioning và kiểm tra:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hai upload cùng display name | Hai attachment IDs và storage keys khác nhau |
| Hai requests cố create cùng server-generated key | Một thành công, một conflict/fail atomic |
| Rename display name | Không làm thay đổi bytes/object ownership |
| Upload lại cùng binary content | Chính sách dedupe rõ nếu có, không vô tình overwrite |
| Tenant A và B cùng attachmentId string (nếu API cho phép) | Không được truy cập chéo tenant |

Trên local filesystem, `StandardOpenOption.CREATE_NEW` giúp tránh overwrite tại path cuối. Trên S3-like object storage, có thể dùng conditional requests (`If-None-Match: *` khi dịch vụ/API hỗ trợ) hoặc server-generated keys đủ unique; không suy `putObject` mặc định chống ghi đè.

## 8. Unicode trong tên tệp: UTF-8 và normalization là hai bài toán khác nhau

Người dùng có thể upload `Hóa đơn.pdf`, `résumé.txt`, `報告書.csv`, `📄-invoice.pdf` hoặc tên tiếng Việt chứa dấu tổ hợp. Một chuỗi trông giống nhau trên màn hình **không nhất thiết có cùng dãy Unicode code points**.

Ví dụ ký tự `é` có thể biểu diễn:

```text
NFC (composed):    U+00E9              -> é
NFD (decomposed):  U+0065 U+0301        -> e + combining acute
Visible glyph:     có thể trông gần như giống hệt
UTF-8 bytes:       C3 A9              vs 65 CC 81
```

### 8.1. Unicode normalization

Trong Java:

```java
String displayName = "Hóa đơn.pdf";
String nfc = Normalizer.normalize(
    displayName,
    Normalizer.Form.NFC
);
```

Nếu sản phẩm muốn so sánh tên theo canonical equivalence, phải chọn normalization policy nhất quán và test cả input NFC/NFD. Tuy nhiên, việc normalize **không phải security sanitizer**: tên `..`, separator, control characters, confusables, bidi controls hay reserved names vẫn phải được xử lý theo policy.

Một số filesystem/platform có hành vi lưu/so sánh Unicode khác nhau, nên đừng giả định dãy code points sẽ giữ nguyên qua mọi filesystem. Với **physical path**, tốt nhất dùng server-generated ASCII key; giữ display name Unicode trong database và encode đúng khi gửi HTTP response.

### 8.2. Case sensitivity và Unicode case folding

| Storage/platform | Hành vi có thể gặp | Test cần lưu ý |
| --- | --- | --- |
| Linux ext4 mặc định | Thường phân biệt `File.txt` và `file.txt` | Không dựa hoàn toàn vào behavior này khi app multi-OS |
| Windows NTFS phổ biến | Thường case-insensitive khi lookup, nhưng giữ nguyên case | Hai tên khác case có thể collision |
| macOS filesystems | Có case-sensitive/case-insensitive tùy volume | Unicode normalization/case behavior cần kiểm chứng |
| Object storage | Keys thường phân biệt chính xác bytes/chars theo dịch vụ | `Key` và `key` có thể là hai objects |

Không dùng `String.toLowerCase()` với default locale để tạo security-sensitive key: một số locales có rules riêng (ví dụ ký tự I). Nếu naming policy có case folding, cần `Locale.ROOT` và định nghĩa rõ normalization/identifier rules; tốt hơn là không lấy user filename làm identity.

### 8.3. Ký tự điều khiển, bidi, zero-width và confusables

Tên `invoice.pdf\u202Ecod.exe` có thể bị hiển thị gây hiểu nhầm do **right-to-left override**; zero-width characters và homoglyphs cũng làm khó đối soát. Một portable naming/display policy có thể từ chối control/format characters đáng ngờ và giới hạn độ dài theo **Unicode code points hoặc bytes** (ghi rõ chọn cái nào). Đừng xóa âm thầm ký tự nếu việc đó làm hai tên khác nhau trở thành một, trừ khi có collision policy.

### 8.4. Độ dài UTF-8 không bằng `String.length()`

`String.length()` đếm UTF-16 code units, không phải UTF-8 bytes hoặc user-perceived grapheme clusters. Khi provider giới hạn key hoặc header bytes, cần tính:

```java
int utf8Bytes = storageKey
    .getBytes(StandardCharsets.UTF_8)
    .length;
```

Nếu object store có giới hạn key theo bytes (S3 object key tối đa 1.024 UTF-8 bytes), một chuỗi 500 ký tự Unicode có thể vượt giới hạn dù `length() < 1024`. Với filename display, chọn giới hạn domain riêng, không tự áp giới hạn storage key lên UI name nếu hai trường đã tách.

## 9. Encoding nội dung: binary bytes khác String charset

Không phải file nào cũng là text. PDF, PNG, ZIP hoặc protobuf là **binary data**; nếu đổi bytes sang `String` bằng default charset rồi encode lại, file có thể bị hỏng. Với text CSV/JSON/XML, charset lại là phần hợp đồng.

### 9.1. Quy tắc đầu tiên: giữ nguyên bytes khi upload/download

```java
byte[] uploaded = multipartFile.getBytes();
Files.write(
    targetPath,
    uploaded,
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE
);
```

Đoạn này minh họa ghi file nhỏ sau khi đã chọn `targetPath` an toàn; không dùng `getBytes()` cho file rất lớn vì nó load toàn bộ vào heap. Production code nên dùng streaming với size limit, checksum, backpressure/throttling và cleanup; **không diễn giải binary thành String**.

### 9.2. Chỉ decode text khi có charset đã chọn

```java
String csv = Files.readString(
    csvPath,
    StandardCharsets.UTF_8
);

Files.writeString(
    outputPath,
    csv,
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW
);
```

`Files.readString` mặc định dùng UTF-8 trên các Java versions hỗ trợ, nhưng truyền `StandardCharsets.UTF_8` rõ vẫn tốt để hợp đồng dễ review. Với legacy import dùng Windows-1258/Shift_JIS/ISO-8859-1 theo specification, test cần tạo bytes bằng **charset đó**; không cố decode tất cả thành UTF-8 rồi che lỗi bằng replacement characters.

### 9.3. Encoding sai nhưng “test xanh” do ASCII-only fixture

Một chuỗi `invoice-123` có bytes giống nhau trong UTF-8 và nhiều single-byte encodings. Vì vậy test round-trip chỉ dùng ASCII sẽ không phát hiện sai charset. Fixture nên có:

```text
Tiếng Việt: "Hóa đơn đã thanh toán"
French:     "résumé, façade"
CJK:        "請求書, 見積"
Emoji:      "📦"
Combining:  "e" + U+0301
```

Test phải quyết định ứng dụng có giữ **exact code point sequence** hay normalize vào NFC; nếu muốn giữ bytes gốc, assert SHA-256/byte equality thay vì chỉ so String hiển thị.

### 9.4. Replacement characters che mất dữ liệu

Khi decoder gặp byte sequence không hợp lệ, một số APIs có thể thay bằng `U+FFFD` thay vì throw. Với import có yêu cầu “reject malformed UTF-8”, dùng `CharsetDecoder`:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8
    .newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

String text = decoder
    .decode(ByteBuffer.wrap(inputBytes))
    .toString();
```

Trong test, truyền bytes UTF-8 invalid, assert error domain phù hợp, không ghi metadata `AVAILABLE` nếu import bị từ chối. Khi application **cố ý hỗ trợ replacement** theo contract, test chính sách đó thay vì khăng khăng reject.

### 9.5. BOM, newline và CSV

| Tình huống | Cần quyết định |
| --- | --- |
| UTF-8 BOM `EF BB BF` | Chấp nhận/bỏ BOM hay giữ byte-for-byte |
| UTF-16 LE/BE BOM | Parser hỗ trợ không, charset detection ra sao |
| LF `\\n` / CRLF `\\r\\n` | File export phải dùng newline nào; không để `System.lineSeparator()` tùy OS nếu hợp đồng yêu cầu cố định |
| CSV quoted newline | Parser CSV xử lý newline bên trong quoted cell |
| CSV delimiter `,`/`;` | Không suy theo locale nếu contract cố định |
| Unicode header | Charset và Unicode normalization nhất quán |
| Malformed bytes | Reject hoặc replace có chủ đích |

CSV cần parser đúng RFC/contract, không dùng `split(",")` nếu cell có dấu phẩy/quote/newline. Test cross-platform nên assert bytes export hoặc parsed records theo mức contract, tránh so file text đã bị IDE checkout thay newline.

### 9.6. Charset của HTTP body và charset của filename

Đây là hai quyết định khác nhau. `Content-Type: text/csv; charset=UTF-8` mô tả encoding **nội dung CSV**, còn `filename*` trong `Content-Disposition` mô tả encoding **tên tệp download**. Đừng chuyển nội dung PDF qua `text/plain;charset=UTF-8` chỉ để hỗ trợ filename có dấu.

## 10. HTTP multipart filename, Content-Type và Content-Disposition

Multipart upload chứa metadata từ client:

```http
POST /orders/order-42/attachments HTTP/1.1
Content-Type: multipart/form-data; boundary=abc123
Authorization: Bearer <test-token>

--abc123
Content-Disposition: form-data; name="file"; filename="Hóa đơn.pdf"
Content-Type: application/pdf

<binary bytes>
--abc123--
```

Đây là minh họa protocol; binary bytes không thể đại diện đầy đủ bằng literal `<binary bytes>` trong một code block. `MultipartFile.getOriginalFilename()` là **giá trị do client kiểm soát**, có thể rỗng, null hoặc chứa path components từ một số clients. Không coi nó là một basename đã được browser xác thực.

### 10.1. Content-Type của client không xác thực file format

Client có thể gửi `Content-Type: image/png` trong khi bytes là script hoặc text khác. Tùy security/business policy, server cần:

- Size limit trước/đang đọc stream.
- Allowlist formats và magic bytes/parser validation thực.
- Không dùng user-supplied filename extension để quyết định trusted content type.
- Scan malware nếu nghiệp vụ yêu cầu, với pipeline cách ly/quarantine; scan result có thể async.
- Không trả file upload trực tiếp dưới domain có thể thực thi HTML/JS nếu chưa có security headers/response policy.

Không phải mọi binary đều có magic bytes ổn định; ZIP-based formats như DOCX/XLSX cần parser/structure validation theo contract. MIME sniffing không phải antivirus.

### 10.2. Đặt tên khi download

Khi trả file, có thể sử dụng HTTP `Content-Disposition: attachment` với tên ASCII fallback và tham số RFC 5987-style `filename*`:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"; filename*=UTF-8''H%C3%B3a%20%C4%91%C6%A1n.pdf
Content-Length: 20580
```

Cần tạo header bằng framework encoder/builder phù hợp, chống CRLF header injection và unsafe quoting; không tự ghép raw original filename vào header. Khi ứng dụng phải hỗ trợ browsers khác nhau, kiểm tra actual response header và browser/client compatibility theo yêu cầu; `filename*` và fallback phải tuân thủ cú pháp, không sử dụng `URLEncoder` form encoding một cách máy móc (nó mã hóa space thành `+`, khác percent encoding của URI components).

### 10.3. Header injection và response splitting

Tên hiển thị chứa CR/LF hoặc quotes có thể làm hỏng header nếu nối string trực tiếp. Test với filename có `\\r\\n`, quote, semicolon và Unicode; assert API **reject/sanitize theo policy**, không có header phụ bị tạo và download bytes vẫn đúng. Một test chỉ assert status 200 không bắt được lỗi header injection.

### 10.4. Multipart size và streaming

Spring Boot có multipart limits cho request/file, nhưng reverse proxy/gateway/object storage có thể có limits riêng. Test cần phân biệt:

- `413 Payload Too Large` hoặc response domain tương ứng khi vượt limit.
- File 0 byte nếu policy không cho phép.
- File nhiều GB không được load toàn bộ vào heap.
- Request bị client disconnect giữa stream, server không để lại `AVAILABLE` object truncated.
- Temporary multipart files của servlet/container được cleanup sau failed request.

Nếu muốn thử streaming cực lớn, dùng deterministic generated stream và giới hạn CI; không cần commit multi-GB fixture vào repository.

## 11. File integrity: kiểm tra byte-for-byte thay vì tin status 201

Với file bất kỳ, một round-trip mạnh gồm:

1. Tạo input bytes deterministic có non-ASCII hoặc binary patterns.
2. Gửi upload qua HTTP multipart thật.
3. Query metadata committed trong DB.
4. Đọc object/file từ storage adapter **thực**.
5. Tải xuống bằng HTTP endpoint có authentication/authorization.
6. Assert size, content type và **byte array equality**, hoặc SHA-256 + size với đọc bytes đủ.

### 11.1. Fixture binary gọn nhưng có khả năng phát hiện lỗi

```java
byte[] original = new byte[] {
    0x00, 0x01, 0x02, 0x0A, 0x0D, 0x7F,
    (byte) 0x80, (byte) 0xC3, (byte) 0xA9,
    (byte) 0xFF
};
```

Fixture này không phải PDF hợp lệ, chỉ phù hợp với API cho phép `application/octet-stream` hoặc storage-adapter test. Nếu API chỉ chấp nhận PDF, dùng một **PDF test fixture hợp lệ**, không fake extension `.pdf` trên bytes tùy ý để buộc server trả 201.

### 11.2. SHA-256 trên đúng bytes

```java
static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256")
            .digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(e);
    }
}
```

Với object lớn, cập nhật `MessageDigest` theo chunks thay vì gọi `getBytes()`. Hex encoding phải ổn định nếu lưu checksum trong DB. Một hash match là bằng chứng integrity rất hữu ích; **không chứng minh quyền** và không phải virus scan. Nếu use case cần chống attacker chủ động thay dữ liệu, cần signature/MAC/authorization/versioning thích hợp.

### 11.3. ETag của object store không mặc định là MD5 content

Không mặc định lấy S3 ETag so với MD5: multipart uploads, encryption và implementation có thể làm ETag không phải content MD5. Nếu contract yêu cầu SHA-256, hãy tính/lưu/kiểm tra checksum được định nghĩa (hoặc API checksum chính thức), không dựa vào ETag không có bảo đảm ấy.

## 12. Quyền trên filesystem: owner, group, POSIX permission và Windows ACL

Một file có đường dẫn đúng vẫn có thể bị leak hoặc không đọc được vì permission/owner. Linux/POSIX, Windows ACL, mounted volumes và container runtime có mô hình khác nhau.

### 12.1. POSIX mode bits

| Mode minh họa | Ý nghĩa thông thường | Use case |
| --- | --- | --- |
| `0600` | Owner read/write, không cấp cho group/other | File chứa dữ liệu nhạy cảm cần private |
| `0640` | Owner read/write, group read | Service team/group được phép đọc |
| `0644` | Owner read/write, mọi user read | **Không** phù hợp cho file hóa đơn riêng tư |
| `0700` | Directory owner có read/write/execute | Storage private directory |
| `0750` | Directory owner rwx, group r-x | Shared service group theo policy |
| `0777` | Mọi user rwx | Không dùng làm cách chữa CI permission failure |

Trên directory, bit `x` liên quan traverse/search, `r` liên quan list entries. Quyền effective còn chịu ảnh hưởng ACL, ownership, SELinux/AppArmor, filesystem mount options và process privileges. Test `Files.isReadable` trên máy developer **không bảo đảm** quyền trong production container.

### 12.2. Umask và default permissions

File `Files.createFile`/Java IO tạo ra có mode effective tùy provider, umask và default ACL. Nếu security contract yêu cầu mode riêng, cần đặt/check POSIX permissions nơi hỗ trợ:

```java
Set<PosixFilePermission> permissions =
    PosixFilePermissions.fromString("rw-------");

Path file = Files.createTempFile(
    privateDirectory,
    "upload-",
    ".part",
    PosixFilePermissions.asFileAttribute(permissions)
);
```

Trên Windows/filesystem không hỗ trợ `PosixFileAttributeView`, đoạn này có thể throw `UnsupportedOperationException`. Test portable nên phát hiện provider support, hoặc chạy POSIX permission suite trên CI Linux đã được chỉ định. Không nuốt lỗi permission rồi coi file private chỉ vì tên tệp bắt đầu bằng dấu chấm.

### 12.3. Windows ACL, file locks và reserved names

Windows có Access Control Lists, group/user security principals, sharing modes và file locking khác POSIX. Không dùng `chmod 600` làm “giải pháp” chung. Nếu sản phẩm chạy Windows, test ACL với `AclFileAttributeView` và test dưới **identity thật** có/không có quyền, thay vì chỉ kiểm tra một thuộc tính file. File đang mở có thể không xóa/rename được theo sharing mode; teardown cần đóng handles đúng.

### 12.4. File permission khác API authorization

Ngay cả khi storage root chỉ cho service process đọc, một endpoint `GET /attachments/{id}` không kiểm tra tenant có thể **đọc thay người không được phép**. OS permission bảo vệ process identities; authorization layer bảo vệ **người dùng và tenant**. Cần test cả hai nếu thuộc security contract.

## 13. Portable filename policy: Windows, Linux, macOS và filesystem limits

Một ứng dụng có thể nhận filename trên Linux nhưng worker chạy Windows hoặc object store giữ key dưới dạng Unicode. Đừng coi `Path.of(filename)` chạy được trên một OS là bằng chứng tên portable.

### 13.1. Các trường hợp dễ tạo collision hoặc lỗi platform

| Input / thuộc tính | Vấn đề cần xét | Test expectation tùy policy |
| --- | --- | --- |
| `invoice.pdf` và `Invoice.pdf` | Case-insensitive filesystem có thể trùng | Không dùng display name làm storage identity |
| `CON`, `PRN`, `AUX`, `NUL` | Windows reserved device names, kể cả có extension trong nhiều trường hợp | Reject/safe display policy hoặc dùng UUID physical name |
| `COM1`, `LPT1` | Windows reserved device names | Không tạo physical file cùng tên |
| `report.` hoặc `report ` | Windows có thể xử lý trailing dot/space đặc biệt | Không phụ thuộc exact path mapping |
| `file:name.txt` | Colon, Windows drive/ADS considerations | Reject trong portable physical name policy |
| `a/b.txt` hoặc `a\\b.txt` | Separator/path components | Không cho client chọn directory |
| `../file.txt` | Traversal | Reject, không ghi ngoài root |
| `.hidden` | POSIX convention ẩn, không phải permission | Có policy cho display name, không suy private |
| `a\u202Eb.pdf` | Bidirectional control gây hiển thị nhầm | Reject/safe-display according to policy |
| Tên cực dài | OS component/path length hoặc object key byte limit | Controlled validation error |
| Tên chỉ gồm whitespace | Không hữu ích; dễ bị trim/collision | Reject với message domain rõ |
| NFD/NFC variants | Hiển thị giống, bytes khác | Tách display/physical identity, normalize theo policy |

Windows reserved names có nhiều sắc thái (case-insensitive, extension, đặc biệt một số Unicode superscript digits trong device-name handling); mục tiêu chính của service là **không dựa vào user filename** để tạo path, không cố xây một regex chữa hết mọi nền tảng.

### 13.2. Đường dẫn dài và đường dẫn mạng

Windows long path support có thể phụ thuộc OS setting, process manifest và API; POSIX có limits theo filesystem; UNC paths `\\\\server\\share` có semantics riêng. Nếu storage root do **trusted admin config** chọn là network share, cần test mount availability/permission; **không nhận UNC URL từ HTTP client** làm path đọc tệp. Với object storage remote, key naming và API availability khác network mount semantics.

### 13.3. Filename policy có ba lớp

1. **Input validation:** không null/empty quá contract; không chứa controls, separators, invalid chars theo display policy.
2. **Display representation:** lưu Unicode normalization nhất quán; escape đúng ở HTML/HTTP header và UI.
3. **Storage identity:** hoàn toàn do server tạo; không được đồng nhất với display name.

Một test có thể chấp nhận display name `Hóa đơn.pdf` nhưng storage key `tenant-A/.../att-UUID`. Chấp nhận Unicode không buộc physical filesystem phải chứa tên đó.

## 14. Container UID/GID, Docker volume và permission trên CI

Ứng dụng Spring Boot trong Docker có thể chạy bằng một non-root UID, trong khi thư mục mount được host hoặc init container tạo với owner khác. Đường dẫn `/app/uploads` vẫn tồn tại, nhưng `Files.write(...)` có thể ném `AccessDeniedException`.

```mermaid
flowchart LR
    HOST["Host / CI runner filesystem"] --> VOL["Bind mount / Docker volume"]
    VOL --> APP["Spring Boot container UID 10001"]
    APP --> DIR["/app/uploads"]
    DIR --> META[("PostgreSQL attachment metadata")]
```

### 14.1. Quyền của process không phải mode của directory đơn thuần

Một test chạy JVM bằng account developer có thể ghi được tệp, trong khi application container **không** ghi được vì UID/GID hoặc mounted volume ownership. Tương tự, CI container chạy root có thể làm test permission **xanh giả**: root có privileges bypass một số mode checks, không đại diện production non-root identity.

### 14.2. Cách kiểm thử đúng

1. Dựng application/test worker dưới **UID/GID gần production** khi quyền là trọng tâm.
2. Mount một storage volume test riêng, tạo directory owner/mode phù hợp.
3. Xác minh create/read/delete file thành công với app identity.
4. Tạo một directory/file **được quyền test kiểm soát** nhưng không cấp quyền và assert service báo lỗi có chủ đích.
5. Đọc committed metadata để bảo đảm không công bố file AVAILABLE khi write bị từ chối.
6. Cleanup bằng identity được phép, không chạy `chmod -R 777` để bỏ qua lỗi.

### 14.3. POSIX ownership và security contexts

Trên Linux, `chown`, `chmod`, supplemental groups, umask, sticky bits và default ACL có thể tác động access. SELinux/AppArmor hoặc Kubernetes `securityContext`/`fsGroup` cũng có thể giới hạn. Một bài local `@TempDir` trên host **không kiểm tra** các yếu tố volume/UID của deployment. Đối với Kubernetes/PVC, cần integration/deployment test có environment được cấp phép, không mô tả Docker local test là bằng chứng PVC production.

### 14.4. Dấu hiệu test fixture setup sai

```text
AccessDeniedException: /app/uploads/att-123.bin
```

Có thể vì thư mục chưa được provision, process UID sai, read-only filesystem hoặc policy chủ động. Không mặc định đó là bug trong `Files.write`. Diagnostic an toàn: effective UID/process identity, mount path đã sanitize, quyền directory (không cần log toàn bộ file contents), expected owner và exception type.

## 15. Quyền ứng dụng: ownership, tenant isolation và tránh IDOR/BOLA

Object key không phải cơ chế xác thực/ủy quyền. Người dùng A biết attachment ID của B thì vẫn phải bị chặn bởi backend.

### 15.1. Authorization chain đúng

```text
GET /orders/{orderId}/attachments/{attachmentId}
    -> authenticate JWT/session
    -> verify tenant and order ownership
    -> find attachment row scoped by tenant/order
    -> get storageKey from trusted metadata
    -> fetch object bytes
    -> return authorized response
```

Phản ví dụ:

```java
@GetMapping("/attachments/{id}")
byte[] download(@PathVariable String id) {
    return Files.readAllBytes(storageRoot.resolve(id));
}
```

Đoạn phản ví dụ bỏ qua authorization, metadata lookup và validation. Một opaque ID không ngăn attacker có được ID hợp lệ từ logs/leaks. Mẫu thiết kế tốt hơn: `attachmentRepository.findByIdAndTenantIdAndOrderId(...)` sau khi principal được xác minh, rồi adapter chỉ nhận **server-managed storage key**.

### 15.2. Ma trận quyền của Attachment API

| Principal | Attachment | Operation | Kỳ vọng |
| --- | --- | --- | --- |
| Anonymous | Bất kỳ | GET | 401 khi endpoint yêu cầu authentication |
| Tenant A/customer A | File của order A | GET | 200 và bytes đúng |
| Tenant B/customer B | File của order A | GET | 403 hoặc 404 theo anti-enumeration policy |
| Tenant A không có upload permission | Order A | POST multipart | 403, không tạo object |
| Tenant A/customer A | File của B | DELETE | Forbidden/404, file B vẫn tồn tại |
| Support agent đúng scope | File trong phạm vi hỗ trợ | GET | Theo policy/tenant limit |
| Service worker | Object thuộc job được phân | Read/write | Chỉ phạm vi service permission |

### 15.3. Negative assertions phải chạm storage thật

Test `403` cần assert **object gốc chưa bị xóa/ghi đè**, metadata không đổi, event không được publish trái quyền. Nếu endpoint kiểm tra quyền **sau** khi đã tạo temporary upload file, test cần biết temp file đã cleanup; nếu audit event `ACCESS_DENIED` được ghi thì đó là side effect hợp lệ, không nên nhầm với business write bị cấm.

## 16. Object storage khác local filesystem: bucket, key, prefix và IAM

S3-compatible storage lưu object theo **bucket + key**, không có một POSIX directory tree đầy đủ. Key `tenant-A/orders/42/att-1` có `/` như convention, nhưng `../` thường là phần của **key string**, không nhất thiết làm service đi lên parent directory như filesystem. Tuy nhiên, `..` vẫn nguy hiểm nếu key được dùng qua URL/proxy/SDK khác hoặc được đồng bộ xuống local filesystem; nên thiết kế key chuẩn và không nhận arbitrary keys từ client.

### 16.1. Naming cho object storage

```text
bucket:   order-attachments-it-<runId>
key:      v1/tenant-A/orders/order-42/attachments/att-2bc4
metadata: originalFilename, mediaType, sha256, contentLength
```

**Không đặt secrets hoặc PII không cần thiết trong key/bucket name**: keys có thể xuất hiện ở access logs, billing records hoặc request traces. Tên bucket có quy tắc DNS/region/provider riêng; nếu tạo per-test bucket hãy cân nhắc tốc độ/quota/cleanup, hoặc dùng **per-run prefix** trong bucket disposable được quản lý.

### 16.2. IAM policies và app-level ownership

| Kiểm tra | Ví dụ quyền | Phạm vi bảo vệ |
| --- | --- | --- |
| Object storage principal | `PutObject` cho test prefix | Workload access ở provider |
| Object storage principal | `GetObject` với object key có namespace đúng | Storage identity |
| Object storage principal | Không có `DeleteBucket` ở bucket dùng chung | Giảm blast radius |
| Spring API security | Tenant A không đọc attachment B | End-user authorization |
| Presigned URL | GET object cụ thể, expiry ngắn | Capability URL theo hạn |

Một service role được phép `GetObject` trên toàn bucket **không** thay thế truy cập tenant ở API. Ngược lại, API authorization đúng không cứu được việc storage credentials bị lộ hoặc bucket public sai policy. Cần test cả boundary khi thuộc phạm vi.

### 16.3. 403 và 404 khi object thiếu

Với S3-like APIs, một request đọc object không tồn tại có thể nhận `404 NoSuchKey` hoặc `403 AccessDenied` tùy quyền `ListBucket` và provider behavior. Không assert **mọi object thiếu luôn 404**. Phân biệt thật sự absent, wrong credential và wrong bucket/key bằng provider error code, permissions và metadata.

### 16.4. Presigned URL, key encoding và TTL

Presigned URLs cần ký **chính xác HTTP method, bucket/key, headers và expiry** theo contract. Không thay đổi percent-encoding hoặc decode rồi re-encode URL tùy tiện; chữ ký có thể không hợp lệ. Khi URL được cấp cho user B, API phải kiểm tra tenant trước khi ký; URL đã được cấp là capability có thể được chia sẻ trong thời hạn.

Một test có thể:

1. Tenant A xin presigned GET cho attachment của A.
2. URL tải đúng bytes trong TTL.
3. Tenant B xin URL cho attachment A → bị từ chối.
4. Sau expiry (test clock/policy thích hợp), URL không còn được provider chấp nhận.
5. URL không ký nhầm `PUT` khi contract chỉ cho `GET`.

Test trên MinIO/S3-compatible emulator chứng minh behavior emulator đang chạy, **không thay thế** verification về AWS IAM/KMS/bucket policy cụ thể nếu production dùng AWS.

### 16.5. Object versioning và delete

Trong bucket bật versioning, một `DELETE` có thể thêm **delete marker** thay vì xóa mọi versions vật lý. Test không nên suy `GET` trả 404 nghĩa tất cả historical versions đã bị xóa. Nếu requirement là GDPR/data retention, cần policy lifecycle/version cleanup và test ở môi trường hỗ trợ versioning thực; những tính chất đó không được suy từ file deletion trên local disk.

## 17. S3-like consistency, retry và điều cần chứng minh ở cấp nghiệp vụ

Các dịch vụ object storage có consistency guarantees phụ thuộc provider và operation. Amazon S3 hiện hỗ trợ strong read-after-write consistency cho PUT/DELETE/LIST của objects theo tài liệu dịch vụ, nhưng **không được tự áp bảo đảm đó** cho mọi S3-compatible implementation, cache/CDN, presigned URL proxy hoặc replicated asynchronous service.

### 17.1. Không lập trình test dựa vào một thời gian “chờ đủ lâu”

Nếu storage adapter contract nói `put` thành công thì `get` phải thấy object ngay, integration test nên:

- Upload object và chờ successful response/SDK future.
- Get object qua **đúng provider/endpoint** và đối soát bytes/hash.
- Assert metadata state AVAILABLE không công bố quá sớm.
- Nếu hệ thống dùng async pipeline/quarantine, chờ state transition bằng bounded polling theo contract.

Đừng thêm `Thread.sleep(3000)` như cách chữa mọi stale read; nó che nguyên nhân và làm CI chậm.

### 17.2. Thử retry với kết quả không chắc chắn

Trong một write timeout, provider có thể đã ghi object nhưng response về client mất. Nếu retry `PUT` cùng key, behavior phụ thuộc conditional requests, versioning và semantics ghi đè. Một naming policy dựa trên attachment ID + deterministic content/version giúp reconciliation, nhưng không tự bảo đảm không ghi hai versions.

Test cần đối soát:

| Client thấy | Provider có thể có | Cần làm gì? |
| --- | --- | --- |
| Upload success | Object được lưu | Read-back/checksum |
| Connect failure trước send | Không có object tại đích | Retry có budget |
| Response timeout sau PUT | Có thể đã ghi | HEAD/GET/version inspection, idempotency |
| Conditional PUT conflict | Object key đã có | Kiểm tra owner/hash/version theo policy |
| DELETE timeout | Object có thể đã delete hoặc còn | Reconcile state, không mặc định success/fail |

### 17.3. ETag, checksum và encryption

Nếu bucket dùng multipart upload hoặc encryption, ETag không mặc định là content MD5. Nếu data integrity là requirement, dùng checksum đúng contract (SHA-256 từ bytes hoặc provider checksum APIs) và kiểm tra phía download. KMS key policy/encryption-at-rest có thể ảnh hưởng `PutObject`/`GetObject`; emulator không nhất thiết tái hiện đầy đủ cloud KMS authorization.

## 18. Thiết kế StoragePort để kiểm thử filesystem và object store cùng contract

Tách domain attachment khỏi lựa chọn local filesystem/S3-compatible adapter:

```java
public interface StoragePort {
    StoredObject put(
        StorageKey key,
        InputStream source,
        long expectedSize,
        String contentType
    ) throws IOException;

    InputStream get(StorageKey key) throws IOException;
    void delete(StorageKey key) throws IOException;
    boolean exists(StorageKey key) throws IOException;
}

public record StorageKey(String value) {}

public record StoredObject(
    StorageKey key, long sizeBytes, String sha256
) {}
```

Đây là một **interface minh họa**. `InputStream` phải có ownership/close contract rõ (caller đóng stream get; adapter đóng source khi put hay caller đóng, cần thống nhất). Nếu use case streaming non-blocking WebFlux, có thể định nghĩa port dựa trên `Flux<DataBuffer>`/reactive resource, không wrap blocking filesystem I/O trong Netty event loop.

### 18.1. Invariants chung của mọi adapter

- `put` không cho untrusted storage key thoát namespace.
- Keys có unique/conditional create semantics theo policy.
- Nếu `put` trả success, bytes có thể đọc lại đúng checksum/size.
- Nếu `put` fail giữa chừng, không công bố object `AVAILABLE` chưa hoàn chỉnh.
- `get` với key không tồn tại trả domain not-found theo provider classification.
- `delete` chỉ xóa key thuộc scope được phép và có idempotent policy rõ.
- Chỉ code có quyền storage role mới truy cập provider; end-user authorization được kiểm ở tầng API/domain trước.

### 18.2. Contract tests có thể chạy hai adapters

Một bộ test contract dùng abstract test class hoặc parameterized harness:

```java
abstract class StorageContractTest {
    abstract StoragePort storage();
    abstract StorageKey freshKey();

    @Test
    void putThenGetReturnsIdenticalBytes() throws Exception {
        byte[] data = {
            0, 1, 2, 10, 13, (byte) 0x80, (byte) 0xFF
        };
        StorageKey key = freshKey();

        try (InputStream source = new ByteArrayInputStream(data)) {
            StoredObject stored = storage().put(
                key,
                source,
                data.length,
                "application/octet-stream"
            );
            assertThat(stored.sizeBytes()).isEqualTo(data.length);
        }

        try (InputStream actual = storage().get(key)) {
            assertThat(actual.readAllBytes()).containsExactly(data);
        }
    }
}
```

Trong code thực, test subclass tạo local file adapter trên `@TempDir` hoặc S3 adapter trên MinIO container; helpers `freshKey` tạo namespace/key mới. Nếu `put` contract không sở hữu `InputStream`, try-with-resources của caller như ví dụ là phù hợp. Cần thêm negative contract tests: missing key, duplicate key, over-sized stream, partially failed write và scope isolation.

## 19. JUnit 5 @TempDir: kiểm tra local filesystem thật nhưng có sandbox

`@TempDir` trong JUnit Jupiter tạo một thư mục tạm cho test class/method theo lifecycle được cấu hình. Đây là **filesystem thật**, có thể đọc/ghi bytes và kiểm tra rename/delete, nhưng không đại diện đầy đủ cho Docker bind mounts, Windows ACL hoặc cloud IAM.

### 19.1. Test local round-trip

```java
class LocalAttachmentStorageIT {

    @TempDir
    Path tempRoot;

    @Test
    void givenBinaryData_whenWriting_thenReadBackSameBytes()
            throws Exception {
        Path uploads = Files.createDirectory(
            tempRoot.resolve("uploads")
        );
        String id = UUID.randomUUID().toString();
        Path output = uploads.resolve(id + ".bin");
        byte[] original = new byte[] {
            0x00, 0x0D, 0x0A, (byte) 0xFF, 0x20
        };

        try (OutputStream stream = Files.newOutputStream(
                output,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            stream.write(original);
        }

        assertThat(output).startsWith(uploads);
        assertThat(Files.readAllBytes(output))
            .containsExactly(original);
        assertThat(Files.size(output))
            .isEqualTo(original.length);
    }
}
```

Ví dụ trên chứng minh Java NIO ghi/đọc bytes trên filesystem của test runner. `assertThat(output).startsWith(uploads)` với AssertJ Path assertion có thể cần phiên bản tương thích; thay bằng `assertThat(output.startsWith(uploads)).isTrue()` để không phụ thuộc overload. Nó **chưa** chứng minh service API đã validate tên hoặc quyền tenant. Nếu test của storage adapter thực, hãy gọi chính adapter thay vì gọi `Files.write` trực tiếp như minh họa.

### 19.2. Thử hai file cùng display name

```java
@Test
void sameDisplayNameMustNotOverwriteExistingAttachment() {
    String displayName = "Hóa đơn.pdf";
    String firstId = UUID.randomUUID().toString();
    String secondId = UUID.randomUUID().toString();

    assertThat(firstId).isNotEqualTo(secondId);
    assertThat(displayName).isEqualTo("Hóa đơn.pdf");
    // Tạo hai file qua adapter thật.
    // Assert hai keys khác nhau và bytes của file đầu còn nguyên.
}
```

Test skeleton này **không đủ** nếu dừng ở UUID assertion. Trong bài thực hành, bắt buộc triển khai `storage.put(...)` hai lần và đọc lại cả hai objects; mục tiêu là phát hiện adapter tự lấy `displayName` làm path.

### 19.3. Case nhạy cảm với `@TempDir`

- Tạo directory `uploads/` và một sentinel file **nằm ngoài uploads nhưng vẫn bên trong tempRoot**.
- Gửi input `../sentinel.txt` vào API/adapter có nhận filename/path.
- Đảm bảo sentinel bytes không đổi và không có file lạ bên ngoài vùng cho phép.
- Thử tên Unicode, ký tự điều khiển, tên rỗng, absolute path (theo OS), separators kép.
- Thử `Files.createSymbolicLink` nếu OS cho phép; nếu không, abort test có lý do.

### 19.4. Cleanup không đồng nghĩa xóa tự động mọi handle

JUnit cố dọn `@TempDir` theo lifecycle, nhưng nếu test giữ `FileInputStream`, `FileChannel`, mapped buffer hoặc background worker đang mở file thì teardown có thể gặp lỗi, nhất là trên Windows. Dùng try-with-resources, chờ background processing quiescent và test cleanup có deadline.

## 20. Ghi file an toàn: CREATE_NEW, staging, checksum và rename

Một chu trình upload ổn định thường là:

```mermaid
flowchart LR
    IN["Stream upload"] --> TEMP["Private .part file"]
    TEMP --> HASH["Validate size + SHA-256 + file format"]
    HASH --> MOVE["Finalize object/file"]
    MOVE --> DB[("Commit metadata AVAILABLE")]
    DB --> EV["Publish durable event/outbox"]
```

**Tính nguyên tử của filesystem** và **tính nguyên tử của PostgreSQL transaction** khác nhau. Dù file rename atomic, bạn vẫn có thể crash trước khi DB update; cần recovery/cleanup policy.

### 20.1. Mẫu LocalFileStorage ghi trong private root

```java
final class LocalFileStorage {
    private final Path root;

    LocalFileStorage(Path configuredRoot) throws IOException {
        Files.createDirectories(configuredRoot);
        root = configuredRoot.toRealPath();
    }

    Path writeNew(UUID attachmentId, InputStream input)
            throws IOException {
        Path target = root.resolve(attachmentId + ".bin");
        Path staged = Files.createTempFile(
            root,
            ".upload-",
            ".part"
        );
        boolean finalized = false;

        try {
            try (OutputStream out = Files.newOutputStream(
                    staged,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                input.transferTo(out);
            }

            // Thực tế: kiểm tra size, checksum, format,
            // quotas và virus scan policy trước finalize.
            Files.move(
                staged,
                target,
                StandardCopyOption.ATOMIC_MOVE
            );
            finalized = true;
            return target;
        } finally {
            if (!finalized) {
                Files.deleteIfExists(staged);
            }
        }
    }
}
```

Đây là **khung minh họa**, không phải production-ready secure storage implementation. Những giới hạn cần giải quyết trước khi sử dụng:

- `ATOMIC_MOVE` có thể không được hỗ trợ, khi đó ném `AtomicMoveNotSupportedException`; không tự động fallback sang non-atomic move nếu hợp đồng yêu cầu finalize atomic.
- Nếu `target` đã tồn tại, behavior của `ATOMIC_MOVE` khi overwrite phụ thuộc provider; **không dùng nó làm cơ chế chống overwrite duy nhất**. Tạo key collision-resistant và dùng cơ chế exclusive/conditional create phù hợp (DB uniqueness, `CREATE_NEW`, provider preconditions) nếu cần guarantee mạnh.
- Chưa giới hạn total bytes; `transferTo` có thể ghi file lớn đến đầy disk. Bắt buộc dùng bounded stream/counter và reject trước khi công bố.
- Chưa xử lý content validation, checksum, encryption, audit, permission mode, fsync/durability hoặc symlink-resistant directory descriptors.
- `root` chỉ được `toRealPath()` ở startup; nếu directory tree bị actor khác thay trong khi chạy, vẫn có TOCTOU.
- Tên staged file có thể lộ vào listing nếu root được người khác đọc; storage root phải private.
- Source `InputStream` được caller sở hữu theo mẫu; method không đóng source. Khi thiết kế API cần quyết định rõ.

### 20.2. Atomic rename không phải durable commit

Một rename atomic làm file xuất hiện trọn vẹn tại target theo provider semantics, nhưng để bảo đảm sau mất điện/crash filesystem có thể cần flush/sync file data và directory metadata, tùy OS/filesystem. Java `Files.move(ATOMIC_MOVE)` **không tự hứa fsync toàn bộ durable state**. Test process kill/restart không tương đương power-loss durability testing.

### 20.3. Tạo target `CREATE_NEW` an toàn hơn check-then-create

Phản mẫu:

```java
if (!Files.exists(target)) {
    Files.write(target, bytes);
}
```

Hai request đồng thời có thể đều thấy file chưa tồn tại rồi cùng ghi. `Files.newOutputStream(target, CREATE_NEW, WRITE)` thực hiện create-if-absent atomic với entry đích theo provider semantics; nhưng nếu ghi bị lỗi giữa chừng, file có thể còn một phần. Phải có cleanup, không để metadata AVAILABLE và không xóa nhầm file của thread khác khi create thất bại vì already exists.

### 20.4. Concurrency và partial file visibility

Nếu API download đọc trực tiếp file đang ghi, nó có thể nhận bản truncated. Dùng staging file ngoài vùng publication, finalize rồi commit metadata và chỉ cho download những rows AVAILABLE. Với file quá lớn, stream có cancel, disk full hoặc process crash giữa copy; test cần assert temp objects không được công bố, có cleanup/reaper và không phát business event giả.

## 21. Spring Boot HTTP integration: upload thật và kiểm tra database + storage

Một test `MockMvc`/controller slice có thể kiểm tra multipart binding và validation **trong mock servlet environment**. Để kiểm chứng HTTP socket, multipart parser, security filter và actual storage endpoint, dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)` cùng client HTTP thật.

### 21.1. Cấu hình test storage root có quyền sở hữu

Test suite cần đăng ký property `app.storage.root` trỏ đến một temporary directory riêng và bảo đảm root sống đủ lâu theo Spring TestContext cache. Có thể dùng JUnit class-level fixture hoặc bootstrap tạo tmp dir và `@DynamicPropertySource`, cleanup sau khi context không còn dùng; không đăng ký `@TempDir` instance field trong static `@DynamicPropertySource` rồi giả định nó sẵn sàng.

Nếu test dùng PostgreSQL Testcontainer, đăng ký cùng lúc `spring.datasource.*` và storage root theo **effective configuration**. Đừng để profile integration vô tình trỏ `/srv/uploads` trên máy CI dùng chung.

### 21.2. HTTP multipart test với TestRestTemplate

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class AttachmentUploadHttpIT {

    @Autowired
    TestRestTemplate http;

    @Autowired
    AttachmentTestFixtures fixtures;

    @Test
    void uploadThenDownloadPreservesBytesAndMetadata() {
        String orderId = fixtures.createCommittedOrder("tenant-A");
        String accessToken = fixtures.customerToken("tenant-A");
        byte[] original = fixtures.validPdfBytes();

        ByteArrayResource part = new ByteArrayResource(original) {
            @Override
            public String getFilename() {
                return "Hóa đơn tháng 12.pdf";
            }
        };

        MultiValueMap<String, Object> body =
            new LinkedMultiValueMap<>();
        body.add("file", part);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);
        headers.setBearerAuth(accessToken);

        ResponseEntity<UploadResponse> uploaded =
            http.exchange(
                "/orders/" + orderId + "/attachments",
                HttpMethod.POST,
                new HttpEntity<>(body, headers),
                UploadResponse.class
            );

        assertThat(uploaded.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        UploadResponse response =
            Objects.requireNonNull(uploaded.getBody());
        fixtures.assertCommittedMetadataAndStoredBytes(
            response.attachmentId(),
            "tenant-A",
            original
        );

        HttpHeaders getHeaders = new HttpHeaders();
        getHeaders.setBearerAuth(accessToken);
        ResponseEntity<byte[]> downloaded = http.exchange(
            "/orders/" + orderId
                + "/attachments/" + response.attachmentId(),
            HttpMethod.GET,
            new HttpEntity<Void>(getHeaders),
            byte[].class
        );

        assertThat(downloaded.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(downloaded.getBody())
            .containsExactly(original);
    }
}
```

**Đây là mẫu phụ thuộc ứng dụng cụ thể**, không phải một chương trình chạy độc lập: `AttachmentTestFixtures`, `UploadResponse`, valid PDF fixture, JWT test issuer, PostgreSQL Testcontainer và storage root setup phải được hiện thực. `ByteArrayResource.getFilename()` trả tên upload để multipart message converter gửi filename. Với ứng dụng chỉ chấp nhận multipart part có `Content-Type: application/pdf`, hãy thêm `HttpEntity<ByteArrayResource>` có part-specific headers phù hợp thay vì chỉ đặt content type toàn request.

### 21.3. Assertions vượt lên status code

Sau upload:

- Database row có `tenantId`/order đúng, storage key do server tạo chứ không chứa `Hóa đơn...` nếu naming contract tách display name.
- File/object có size/hash khớp original bytes.
- Không có `../` hoặc absolute path trong storage key.
- HTTP download trả đúng binary bytes, `Content-Type` và `Content-Disposition` theo contract.
- Tenant B không download được attachment ID của A.
- Nếu flow có async malware scanning/outbox, trạng thái READY/AVAILABLE chỉ đến sau xác minh storage hoàn tất.

### 21.4. `MockMultipartFile` vẫn có chỗ dùng

`MockMultipartFile` với `MockMvc` phù hợp cho request-binding/validation/error mapping nhanh. Nó không chạy HTTP socket, proxy limits hoặc transport disconnect. Khi test báo cáo “upload đi qua network thật tới Spring Boot”, sử dụng TestRestTemplate/RestClient/WebTestClient bind to server thay vì chỉ MockMvc.

## 22. Testcontainers với S3-compatible storage: MinIO là test dependency, không phải AWS

Khi production adapter dùng AWS S3 API, một S3-compatible test server như MinIO trong Testcontainers giúp kiểm tra HTTP SDK behavior, bucket/object CRUD, metadata, key encoding, authentication và read-back bytes mà không gọi tài khoản cloud thật.

### 22.1. MinIO container setup

```java
@Testcontainers
class S3CompatibleStorageIT {

    private static final String TEST_ACCESS_KEY = "itaccess";
    private static final String TEST_SECRET_KEY =
        "it-secret-" + UUID.randomUUID();

    @Container
    static final GenericContainer<?> MINIO =
        new GenericContainer<>(
            DockerImageName.parse(
                "minio/minio:RELEASE.2024-08-03T04-33-23Z"
            )
        )
            .withEnv("MINIO_ROOT_USER", TEST_ACCESS_KEY)
            .withEnv("MINIO_ROOT_PASSWORD", TEST_SECRET_KEY)
            .withExposedPorts(9000)
            .withCommand(
                "server", "/data", "--console-address", ":9001"
            )
            .waitingFor(
                Wait.forHttp("/minio/health/ready")
                    .forPort(9000)
            );

    static S3Client s3;
    static String bucket;

    @BeforeAll
    static void connect() {
        String endpoint = "http://" + MINIO.getHost()
            + ":" + MINIO.getMappedPort(9000);

        s3 = S3Client.builder()
            .endpointOverride(URI.create(endpoint))
            .credentialsProvider(
                StaticCredentialsProvider.create(
                    AwsBasicCredentials.create(
                        TEST_ACCESS_KEY, TEST_SECRET_KEY
                    )
                )
            )
            .region(Region.US_EAST_1)
            .serviceConfiguration(
                S3Configuration.builder()
                    .pathStyleAccessEnabled(true)
                    .build()
            )
            .build();

        bucket = "attachments-it-"
            + UUID.randomUUID().toString().replace("-", "");
        s3.createBucket(b -> b.bucket(bucket));
    }

    @AfterAll
    static void closeClient() {
        if (s3 != null) s3.close();
    }
}
```

Mã minh họa sử dụng AWS SDK for Java **v2**, JUnit Jupiter và Testcontainers. Image tag phải được pin theo allowlist/version policy của dự án và kiểm tra image có sẵn trên registry của CI; Testcontainers API/image versions thay đổi. MinIO instance ở đây disposable, credentials synthetic chỉ có hiệu lực trong test; nếu test tạo nhiều objects, cleanup có thể xóa object/bucket thuộc riêng test trước khi container dừng hoặc đơn giản dispose toàn container.

### 22.2. Ghi và đọc Unicode key thật

```java
@Test
void putThenGetPreservesBytesForUnicodeObjectKey() {
    String key = "v1/tenant-it/"
        + UUID.randomUUID()
        + "/Hóa-đơn-📄.txt";
    byte[] bytes = "Đã thanh toán\n"
        .getBytes(StandardCharsets.UTF_8);

    s3.putObject(
        PutObjectRequest.builder()
            .bucket(bucket)
            .key(key)
            .contentType("text/plain; charset=UTF-8")
            .build(),
        RequestBody.fromBytes(bytes)
    );

    ResponseBytes<GetObjectResponse> downloaded =
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(bucket)
                .key(key)
                .build()
        );

    assertThat(downloaded.asByteArray())
        .containsExactly(bytes);
}
```

Bài test chứng minh SDK/provider emulator lưu và trả đúng bytes với key Unicode cụ thể. **Nó không buộc production phải cho original filename xuất hiện trong storage key**: với naming policy server-generated ASCII key, hãy test Unicode ở **metadata/display filename** và giữ object key theo quy tắc nội bộ. Example Unicode object key ở đây minh họa khả năng encoding của SDK.

### 22.3. Lỗi authorization phải được tạo bằng principal thật

Một S3 mock tự trả HTTP 403 chứng minh adapter map error, **không chứng minh IAM policy**. Để kiểm tra scope của S3-compatible account:

1. Provision một credential có quyền `PutObject/GetObject` trên test prefix.
2. Một credential khác không có quyền truy cập prefix hoặc bucket.
3. Gửi request bằng **hai clients với credentials khác nhau**.
4. Assert access allowed/denied theo provider-specific errors.
5. Nếu production dùng AWS IAM/KMS/bucket policy, bổ sung cloud sandbox smoke/contract có quyền kiểm soát; MinIO ACL không luôn giống IAM đầy đủ.

### 22.4. S3 endpoint của host JVM khác container app

Code `MINIO.getHost()/getMappedPort(9000)` dành cho JVM **đang chạy ở host**. Nếu Spring Boot app được khởi động trong một Testcontainer khác, nó không tự truy cập `localhost:<mappedPort>` theo cùng nghĩa. Khi đó dùng Docker network alias + container port hoặc cấu hình network routing phù hợp, và kiểm tra endpoint thực được SDK dùng.

## 23. ZIP/TAR extraction: path traversal từ bên trong archive

Ngay cả khi original ZIP filename đã được đổi thành UUID, các entry **bên trong archive** có thể chứa path traversal:

```text
safe/report.txt
../outside.txt
safe/../../config/app.properties
\\absolute-on-windows.txt
C:\\temp\\outside.txt
```

Nếu app giải nén ZIP/TAR từ người dùng, phải validate **mỗi entry path**, không chỉ tên ZIP upload. Lỗi này thường gọi là **Zip Slip**; các archive formats còn có symlink/hardlink metadata, sparse files, số lượng entries rất lớn, kích thước giải nén bất thường và nested archive.

### 23.1. Kiểm tra lexical containment từng entry

```java
Path extractRoot = Files.createTempDirectory(
    "extract-it-"
).toRealPath();

try (ZipInputStream zip = new ZipInputStream(inputStream)) {
    ZipEntry entry;
    while ((entry = zip.getNextEntry()) != null) {
        String name = entry.getName();
        if (name.startsWith("/")
                || name.startsWith("\\\\")
                || name.indexOf('\0') >= 0
                || name.contains(":")) {
            throw new IOException("Unsafe archive entry");
        }

        String portable = name.replace('\\', '/');
        Path relative = Path.of(portable);
        Path target = extractRoot
            .resolve(relative)
            .normalize();

        if (relative.isAbsolute()
                || !target.startsWith(extractRoot)) {
            throw new IOException("Archive path traversal");
        }

        if (entry.isDirectory()) {
            Files.createDirectories(target);
        } else {
            Files.createDirectories(target.getParent());
            try (OutputStream out = Files.newOutputStream(
                    target,
                    StandardOpenOption.CREATE_NEW)) {
                zip.transferTo(out);
            }
        }
        zip.closeEntry();
    }
}
```

Đây là **ví dụ khởi đầu để nhận diện Zip Slip**, chưa phải extractor an toàn đầy đủ:

- Chưa đặt giới hạn entry count, tổng uncompressed bytes, compression ratio, nested archives hoặc CPU/time.
- Chưa xét symlinks/hardlinks/reparse points hoặc preexisting entries do adversary tạo.
- `ZipInputStream.transferTo(out)` đọc đến EOF của entry hiện tại theo implementation, nhưng vẫn cần **đếm bytes** để chặn zip bomb; không tin `ZipEntry.getSize()` vì có thể `-1` hoặc metadata giả.
- Chưa cleanup `extractRoot` nếu fail, chưa xử lý duplicate entry names/Unicode normalization collisions.
- Một archive metadata extractor có khả năng tạo symlinks/hardlinks cần từ chối/giải quyết riêng, nhất là TAR.
- `Files.createDirectories(target.getParent())` có thể đi qua symlink được đặt trong tree nếu adversary có thể mutate filesystem; chỉ giải nén vào **private, empty root** và dùng secure descriptor operations nếu threat model đòi hỏi.

Không sử dụng ví dụ trên làm giải pháp production-ready cho archive extraction không đáng tin cậy. Test phải đặt sentinel ngoài `extractRoot` nhưng vẫn trong `@TempDir`, xác minh không bị ghi đè, và kiểm tra cleanup khi extraction bị từ chối.

### 23.2. Ma trận archive entries

| Entry | Test expectation |
| --- | --- |
| `docs/report.txt` | Hợp lệ nếu nested paths được cho phép |
| `../sentinel.txt` | Reject |
| `docs/../../sentinel.txt` | Reject |
| `C:\\outside.txt` | Reject theo portable policy |
| `/absolute.txt` | Reject |
| Hai entries cùng normalized path | Reject/conflict theo policy |
| Entry chứa tên NFD/NFC tương đương | Collision policy rõ |
| Symlink entry tới outside | Reject hoặc xử lý trong isolated strategy an toàn |
| 10.000 entries với 1 byte | Resource limit theo policy |
| Zip bomb kích thước giải nén lớn | Stop trước quota, cleanup |

### 23.3. Test archive extraction không làm hỏng máy runner

Không dùng path ngoài sandbox hoặc tạo zip bomb thật nhiều GB trên CI. Có thể tạo archive có **declared sizes/entry counts** hoặc input stream khiến quota bị vượt ở mức KB–MB, assert bounded streaming extractor dừng. Không ghi ra `/tmp` dùng chung tùy tiện nếu có thể dùng `@TempDir` của JUnit.

## 24. Metadata transaction và storage write không thuộc cùng ACID transaction

PostgreSQL và filesystem/S3-compatible object storage không tự tạo một distributed transaction. Với `@Transactional` trên Spring service, chỉ DB operations thuộc transaction manager được rollback/commit như cấu hình; `Files.write` và `s3.putObject` không được tự rollback.

```mermaid
sequenceDiagram
    participant API as Attachment API
    participant DB as PostgreSQL
    participant ST as File/Object storage
    API->>DB: INSERT attachment PENDING
    DB-->>API: Commit PENDING
    API->>ST: PUT object bytes
    ST-->>API: Stored successfully
    API->>DB: UPDATE attachment AVAILABLE
    DB-->>API: Commit AVAILABLE
```

### 24.1. State machine có thể phục hồi

```mermaid
flowchart LR
    NEW["NEW"] --> P["PENDING_UPLOAD"]
    P -->|Stored + validated| A["AVAILABLE"]
    P -->|Timeout/error| F["FAILED / RETRYABLE"]
    A -->|Delete requested| D["DELETE_PENDING"]
    D -->|Object deleted + metadata updated| DEL["DELETED"]
    F -->|Safe retry / reconciliation| P
```

Chính sách state/đường chuyển trong sản phẩm có thể khác, nhưng cần **durable metadata** để biết object nào chưa hoàn thành và ai có quyền cleanup. Không công bố `AVAILABLE` chỉ vì DB insert thành công trước khi PUT object hoàn tất.

### 24.2. Ma trận crash windows

| Crash/timeout xảy ra | DB state | Storage state | Recovery test cần |
| --- | --- | --- | --- |
| Trước DB PENDING commit | Không có attachment | Không có object nếu chưa PUT | Không tạo orphan |
| Sau PENDING commit, trước PUT | PENDING | Không object | Retry hoặc mark failed |
| Trong lúc upload local .part | PENDING | Partial temp file | Cleanup/quarantine không public |
| Sau PUT success, trước AVAILABLE commit | PENDING | Object có thể tồn tại | Reconcile, không tạo duplicate object |
| Sau AVAILABLE commit, trước HTTP 201 response | AVAILABLE | Object tồn tại | Client retry dùng operation ID/idempotency |
| Khi DELETE storage chưa thành công | DELETE_PENDING | Có thể còn object | Retry delete theo policy |
| Sau DELETE storage, trước DB DELETED commit | DELETE_PENDING | Object đã mất | Idempotent finalize |

### 24.3. Side effects qua Kafka/outbox

Nếu hệ thống phát `attachment.created` cho worker scan/thumbnail, chỉ publish sau trạng thái phù hợp hoặc ghi **outbox event** trong cùng DB transaction với trạng thái mới. Kafka producer acknowledgement không chứng minh object đã được scan/thumbnail xong; worker có thể restart, event redeliver và phải idempotent theo attachment ID/version.

### 24.4. 201 response bị mất sau commit

Client có thể timeout sau khi object đã lưu và metadata AVAILABLE. Nếu upload retry tạo UUID mới, hệ thống có thể có hai attachments giống nhau. Thiết kế một **idempotency key/operation ID** cho upload logical operation nếu contract cần retry, lưu trên DB unique constraint và đối soát cùng attachment ID. Đừng lấy content SHA-256 làm dedupe identity mặc định khi hai users/tenants cố ý upload cùng nội dung nhưng quyền khác.

### 24.5. Test không chỉ assert có row

Một row `AVAILABLE` với `storageKey` không tồn tại là inconsistency. Một object tồn tại không có row tương ứng là orphan. Full-flow test kiểm tra cả hai nguồn và cleanup/recovery policy sau fault; không dựa vào `@Transactional` JUnit thread để rollback file/object đã ghi bởi HTTP server thread.

## 25. Lỗi streaming, disk full, permission denied và cancellation

Trong upload stream, lỗi có thể xảy ra **trước request**, **giữa copy**, **sau bytes được ghi** hoặc **sau metadata commit**.

| Fault | Triệu chứng | Invariant cần giữ |
| --- | --- | --- |
| Client disconnect giữa multipart | EOF/broken pipe/cancel ở server | Không có object AVAILABLE truncated |
| Request vượt max upload size | 413/validation error theo contract | Không còn temp file có thể tải được |
| Disk full / no space | `IOException` | Metadata FAILED/RETRYABLE, cleanup partial |
| Permission denied | `AccessDeniedException` | Không dùng admin mode để bypass; không commit AVAILABLE |
| File already exists | `FileAlreadyExistsException`/conflict | Không overwrite file gốc |
| S3 PUT timeout sau provider commit | Unknown outcome | HEAD/GET/reconciliation theo key và checksum |
| Storage service trả 503 | Transient dependency failure | Bounded retry với stable operation key |
| S3 AccessDenied | IAM/bucket policy mismatch | Không retry mãi như transient 503 |
| PostgreSQL commit fail sau storage PUT | Orphan object | Cleanup/recovery job theo owner |
| Background scanner fail | File chưa được duyệt | Quarantine/FAILED, không công bố như AVAILABLE |

### 25.1. Test input stream cố ý lỗi giữa chừng

```java
final class FailingInputStream extends InputStream {
    private int emitted;
    private final int failAfter;

    FailingInputStream(int failAfter) {
        this.failAfter = failAfter;
    }

    @Override
    public int read() throws IOException {
        if (emitted >= failAfter) {
            throw new IOException("Injected read failure");
        }
        emitted++;
        return 'x';
    }
}
```

Trong storage adapter integration test:

```java
@Test
void interruptedSourceMustNotPublishAvailableObject() {
    StorageKey key = freshKey();
    assertThatThrownBy(() ->
        storage.put(
            key,
            new FailingInputStream(128),
            2048,
            "application/octet-stream"
        )
    ).isInstanceOf(IOException.class);

    assertThat(storage.exists(key)).isFalse();
}
```

Đây là **test contract mẫu**, `storage`/key helpers phải là adapter thật. Nếu adapter lưu staged object riêng, có thể còn temporary artifact cần cleanup, nhưng **public final key** phải không khả dụng. Trong một số S3 upload paths, một multipart upload chưa complete có thể để lại parts để abort/garbage collect; `exists(finalKey)=false` không chứng minh không còn orphan multipart state.

### 25.2. Simulate disk full không nên phá CI host

Không thực sự đổ đầy filesystem của agent dùng chung. Dùng fault-injecting storage adapter/writable channel có lỗi `IOException` sau N bytes để kiểm tra cleanup/policy, và có một deployment test riêng trên capped volume/quota nếu cần xác minh OS-level `ENOSPC`. Đặt quota trong disposable container/volume, không làm hỏng tài nguyên hệ thống.

### 25.3. Test cancellation là chuyện hai phía

Client `cancel`/disconnect không tự hủy một upload đã commit ở server. Với reactive upload, cancellation có thể đóng downstream subscription; storage adapter có thể đang chạy blocking I/O trên scheduler khác. Nếu requirement là dọn partial upload, test phải quan sát **server cleanup** và metadata state, không chỉ assert client cancel method trả về.

## 26. Thiết kế kiểm thử quyền và lỗi file theo ranh giới đáng tin cậy

Để test quyền truy cập, phải phân biệt **file permission lỗi từ OS** với **authorization lỗi từ API** và **IAM lỗi từ object store**. Một exception `AccessDeniedException` khi Java mở file là bằng chứng khác với HTTP 403 do tenant ownership.

### 26.1. Ba loại từ chối truy cập

| Ranh giới | Actor được kiểm tra | Dấu hiệu | Oracle nên dùng |
| --- | --- | --- | --- |
| Spring Security / domain | Người dùng tenant A/B | HTTP 401/403/404 theo API policy | Status và không có unauthorized committed effect |
| POSIX/Windows filesystem | OS process UID/GID/ACL | `AccessDeniedException` hoặc OS error | Chạy dưới real restricted identity; file không bị ghi |
| S3-compatible IAM/policy | Storage access key/role | Provider `AccessDenied`/403 | SDK error, provider permission config, object không đổi |

Nếu kiểm tra quyền file bằng `Files.setPosixFilePermissions(..., "---------")` nhưng test JVM chạy với root, `Files.readAllBytes` có thể vẫn thành công do privilege. Không ghi assertion “chắc chắn AccessDenied” trên mọi CI OS. Chạy dedicated non-root container/runner, hoặc giới hạn bài test thành **permissions metadata check** và nêu rõ chưa kiểm tra effective enforcement.

### 26.2. Cần xác minh read/write/delete riêng

Một user/process có thể đọc nhưng không ghi, ghi nhưng không xóa (phụ thuộc directory permission), hoặc xóa directory entry nhưng không được đọc content của file. Không gom mọi thứ vào một test `isReadable`.

```text
read existing attachment
create new attachment
overwrite existing attachment
rename existing attachment
delete attachment
list directory/prefix
generate presigned URL
```

Mỗi operation có authorization policy riêng; ví dụ tenant A có `order:read` nhưng không có `attachment:delete`. Nếu object store role được `PutObject` nhưng không `DeleteObject`, cleanup cần chạy với test provisioner hoặc dispose container, không mở wildcard Delete trong application role.

### 26.3. Response mapping không được rò đường dẫn nội bộ

```text
Bad:
  HTTP 500:
  "Access denied /var/lib/private/tenant-A/orders/.../file.pdf"

Better:
  HTTP 503 or domain error according to contract:
  "Storage is temporarily unavailable"
  Correlation ID: it-...
```

Response chính xác phụ thuộc exception classification: permission/configuration error thường **không transient**, không nên retry mãi như S3 503. Logs nội bộ có thể ghi path alias/key đã sanitize để support điều tra, nhưng không trả absolute filesystem path, account secret hoặc raw object provider credential cho end user.

### 26.4. “Not found” và “forbidden” trong multi-tenant API

Một API có thể cố tình trả 404 khi người dùng không sở hữu attachment để tránh lộ resource existence. Nếu đó là policy, test cross-tenant phải assert 404 **và không có content leak**; không mặc định mọi unauthorized access luôn 403. Ngược lại, thiếu Bearer token vẫn có thể là 401, không nên map mọi lỗi thành 404 rồi che misconfiguration.

## 27. Ma trận tình huống kiểm thử đường dẫn, encoding, quyền và đặt tên

Mỗi dòng mô tả một test cần chọn đúng tầng. **Không phải tất cả đều là @SpringBootTest full-stack**; unit policy tests xử lý validation, local storage IT xử lý file I/O, HTTP IT xử lý request binding và security, container tests xử lý S3/IAM/volume.

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `PATH01` | Root private + server UUID | Ghi file đơn giản | File tồn tại dưới đúng root, bytes khớp |
| `PATH02` | Original filename `../outside.txt` | Upload | Reject/ignore unsafe name; sentinel ngoài root không đổi |
| `PATH03` | `..\\outside.txt` | Upload trên supported OS | Không thoát sandbox |
| `PATH04` | URL percent-encoded traversal | Gọi API | Decode/validation nhất quán, không ghi ngoài root |
| `PATH05` | Double-encoded traversal | Gọi API | Không bypass qua double-decoding |
| `PATH06` | Absolute client path | Upload | Không dùng làm target path |
| `PATH07` | Root string prefix sibling | Resolve path | Path-component containment không cho phép sibling |
| `PATH08` | Existing symlink trỏ outside | Read/write | Theo policy reject và sentinel giữ nguyên |
| `PATH09` | Directory path bị thay giữa check/use | Concurrency test có kiểm soát | Không cho attacker-controlled redirect nếu threat model yêu cầu |
| `PATH10` | Current working directory thay đổi | Start application/test | Effective storage root vẫn đúng configured path |
| `PATH11` | Tenant A/B có cùng original filename | Upload đồng thời | Hai storage keys, không overwrite |
| `PATH12` | ID trùng cố tình | Create target | Atomic conflict, file cũ không đổi |
| `PATH13` | File name cực dài | Upload | Controlled validation error, không OS stack trace |
| `NAME01` | `CON.txt` / reserved Windows name | Upload | Physical ID độc lập, không ghi device path |
| `NAME02` | Tên cuối có dot/space | Upload | Display policy nhất quán; storage identity không collision |
| `NAME03` | `Invoice.pdf` / `invoice.pdf` | Upload | Không đụng object keys trên case-insensitive FS |
| `NAME04` | Unicode filename NFC | Upload/download | Tên hiển thị theo normalization policy |
| `NAME05` | Unicode NFD trông giống NFC | Upload/download | Collision/comparison policy rõ, không tạo duplicate key ngoài ý muốn |
| `NAME06` | Emoji/CJK/Vietnamese | Upload | Metadata giữ đúng code points/encoding theo policy |
| `NAME07` | Bidi/control char | Upload/download | Reject/sanitize, không header injection |
| `NAME08` | Hai uploads cùng tên nhưng bytes khác | Upload | Không overwrite hoặc dedupe nhầm |
| `ENC01` | Binary bytes có 0x00/0xFF | Put/get | Exact byte equality |
| `ENC02` | UTF-8 tiếng Việt | CSV/text import | Parse đúng dấu, charset |
| `ENC03` | Malformed UTF-8 | Import | Reject/replace đúng declared policy |
| `ENC04` | UTF-8 BOM | Import/export | BOM handling đúng |
| `ENC05` | LF/CRLF | CSV import/export | Không phụ thuộc OS khi contract fixed |
| `ENC06` | CSV quoted delimiter/newline | Parse | Records đúng, không dùng split naive |
| `ENC07` | Object key có Unicode | Put/get qua MinIO SDK | URL/key encoding đúng; bytes khớp |
| `HTTP01` | Multipart filename Unicode | POST HTTP socket | 201; DB display name, storage key đúng |
| `HTTP02` | Sai file media type | POST | Policy reject/scan, không tin client `Content-Type` |
| `HTTP03` | Download PDF Unicode filename | GET | `Content-Disposition` an toàn, bytes không đổi |
| `HTTP04` | Filename chứa CR/LF/quote | Download | Không tạo response splitting/header injection |
| `HTTP05` | Multipart quá lớn | POST | 413/domain error; không orphan AVAILABLE |
| `HTTP06` | Client ngắt giữa stream | POST | Cleanup temp; metadata không AVAILABLE truncated |
| `HTTP07` | Upload OK nhưng HTTP 201 bị mất | Retry cùng operation | Không tạo duplicate logical attachments |
| `SEC01` | Anonymous | GET protected attachment | 401 |
| `SEC02` | Tenant A | GET own attachment | 200, exact bytes |
| `SEC03` | Tenant B | GET A attachment | 403/404 policy, không leak |
| `SEC04` | Tenant B | DELETE A attachment | Forbidden, file A còn nguyên |
| `SEC05` | App process non-root | Write allowed volume | Success theo UID/GID |
| `SEC06` | App process không có write permission | Upload | Access denied, DB không AVAILABLE |
| `SEC07` | Restricted object store credential | PUT outside prefix | Provider AccessDenied, không overwrite |
| `SEC08` | Presigned GET own object | Download | URL TTL/method/key đúng |
| `SEC09` | Presigned URL request của tenant khác | Generate URL | API từ chối trước khi ký |
| `STORE01` | Local file adapter | Put/get/delete contract | Bytes/key semantics nhất quán |
| `STORE02` | MinIO Testcontainer | Put/get/delete contract | SDK/client behavior đúng |
| `STORE03` | S3 object absent, restricted permissions | Get | Distinguish NoSuchKey vs AccessDenied |
| `STORE04` | Multipart object upload failed | Abort/cleanup | Không public incomplete final object |
| `STORE05` | Versioned bucket | Delete current version | Delete marker/version semantics theo policy |
| `STORE06` | Response timeout after PUT | Retry/reconcile | Một logical attachment, đúng data |
| `TX01` | DB PENDING committed, PUT fail | Finalize | Không AVAILABLE, retryable state |
| `TX02` | PUT success, DB commit fail | Recovery | Orphan được phát hiện và xử lý |
| `TX03` | AVAILABLE committed, HTTP response lost | Retry | Đúng attachment ID/idempotency |
| `TX04` | Delete storage fail | Delete endpoint | DELETE_PENDING/retry theo policy |
| `ZIP01` | ZIP normal nested entry | Extract | File dưới root, checksum đúng |
| `ZIP02` | ZIP entry `../../sentinel` | Extract | Reject, sentinel không đổi |
| `ZIP03` | TAR symlink to outside | Extract | Không follow/ghi outside |
| `ZIP04` | Zip bomb/quá nhiều entries | Extract | Chặn quota, cleanup, không hết disk |
| `CI01` | Windows + POSIX build agents | Run portable filenames | Semantics đã định nghĩa được test |
| `CI02` | Parallel suites chung backend | Upload same display filename | Không dùng chung physical ID |
| `CI03` | Spring context cached, container stopped | Start next class | Không reuse stale storage endpoint |
| `CI04` | Test fail giữa stream | Teardown | Temp files, handles, streams cleaned |
| `CI05` | Test containers dùng credentials synthetic | Run | Không gọi production bucket/endpoint |

### 27.1. Lựa chọn test có giá trị cao

Nếu ngân sách CI có hạn, ưu tiên:

1. **Byte round-trip** ở cả local và object storage adapter.
2. **Traversal/symlink** trong sandbox, không cho ghi ra ngoài.
3. **Tên Unicode và normalization/collision**, không làm hỏng metadata.
4. **Tenant B không tải/xóa được object A**, kể cả biết attachment ID.
5. **Metadata–storage failure recovery**, không có AVAILABLE trỏ file thiếu.
6. **Upload lớn/cancel**, không để partial public hoặc leak resource.
7. **Permission dưới non-root identity** khi production dùng container volume.

Sau đó bổ sung tests chuyên sâu cho ZIP/TAR, cloud IAM/KMS, presigned URL và versioning nếu đó là tính năng thật của sản phẩm.

## 28. Chẩn đoán khi tests liên quan đường dẫn, encoding hoặc quyền thất bại

```mermaid
flowchart TD
    A["Attachment integration test FAIL"] --> B{"Đã đến API đúng và xác thực?"}
    B -->|Không| C["Auth/token, HTTP port, proxy, multipart request"]
    B -->|Có| D{"Metadata hợp lệ và authorized?"}
    D -->|Không| E["Tenant/order ownership, validation, DB state"]
    D -->|Có| F{"Storage write/read thực thành công?"}
    F -->|Không| G["Effective root/endpoint, UID/GID, IAM, capacity"]
    F -->|Có| H{"Bytes và encoding khớp?"}
    H -->|Không| I["Charset, BOM, newline, binary->String, header"]
    H -->|Có| J{"Lifecycle/cleanup và side effects đúng?"}
    J -->|Không| K["Partial staging, DB commit, outbox, late worker"]
    J -->|Có| L["PASS trong phạm vi đã kiểm chứng"]
```

### Trường hợp A — Linux xanh, Windows báo InvalidPathException

Kiểm tra filename có các ký tự `:`, `*`, `?`, `<`, `>`, reserved Windows names hoặc trailing dot/space không; kiểm tra application có ghép originalFilename thành physical path không. Nếu thiết kế đúng là server-generated ASCII key, Windows lỗi vì display filename **không nên ảnh hưởng physical path**. Không biến test thành platform-specific skip vô điều kiện nếu sản phẩm cần chạy Windows.

### Trường hợp B — Upload cùng tên khiến file cũ bị thay

Kiểm tra storage path có dùng `originalFilename` thay ID không; có dùng `CREATE`/`TRUNCATE_EXISTING` hoặc S3 `PutObject` overwrite mặc định; có unique DB constraint hay conditional create không. Test phải chứng minh bytes file đầu **không đổi**, không chỉ assert có hai response 201.

### Trường hợp C — `normalize().startsWith(root)` pass nhưng ghi ra ngoài

Có thể một symbolic link/junction/mount trong root trỏ ra ngoài, hoặc directory bị đổi sau validation. Kiểm tra real path, ownership/mode của parent directories, use of untrusted path và TOCTOU threat model. Đừng chỉ thêm một lần `normalize()`: nó không resolve symlinks.

### Trường hợp D — Tên tiếng Việt hiển thị “HÃ³a Ä‘Æ¡n.pdf”

Triệu chứng này thường là bytes UTF-8 bị decode theo charset khác ở metadata/HTTP header/UI. Kiểm tra source bytes, database collation/encoding, JSON encoder, `Content-Disposition filename*`, client decoding. Đừng đổi random charsets cho tới khi một test có UTF-8 bytes và code point assertion xác định layer làm sai.

### Trường hợp E — File PDF upload được nhưng download không mở

Kiểm tra code có chuyển `InputStream` sang `String`, normalize CRLF, cắt file theo `Content-Length`, hoặc flush/close stream sai không. So sánh SHA-256/size của original, stored và downloaded bytes. `Content-Type: application/pdf` đúng không cứu được binary bytes đã hỏng.

### Trường hợp F — API trả 403 nhưng filesystem có file mới

Authorization check có thể chạy **sau** việc lưu temporary file hoặc upload provider, hoặc error handler đã map lỗi nhưng cleanup thiếu. Kiểm tra order of operations, committed metadata, temp artifacts và durable business event. Audit `ACCESS_DENIED` có thể được phép, nhưng unauthorized storage object không được public/còn lại ngoài cleanup contract.

### Trường hợp G — Test permission pass trên developer, fail trong Docker

So sánh process UID/GID, container volume ownership, file mode/ACL, SELinux labels, read-only mount và effective storage root. Trên Docker Desktop, bind mount permissions có thể được mô phỏng khác Linux native. Một file `0600` do user host tạo không tự có owner UID giống app container.

### Trường hợp H — MinIO test pass, AWS trả AccessDenied

Kiểm tra IAM role/bucket policy, KMS encryption key, VPC endpoint conditions, bucket location, allowed prefix, signed headers, endpoint/region và presigned URL policy. MinIO không mô phỏng mọi AWS permissions/conditions; đừng mở wildcard IAM để làm green production. Dùng sandbox permission smoke có owner và logs đã sanitize.

### Trường hợp I — S3 HEAD thấy object nhưng download trả 404

Có thể HTTP API lookup metadata đang dùng tenant/order ID khác, CDN/proxy stale cache, key encoding bị thay, key prefix sai hoặc versioned delete marker. Tách provider `GetObject` với API authorization/metadata route; đừng mặc định object storage eventual consistency nếu đang sử dụng provider strong consistency và không có bằng chứng.

### Trường hợp J — `FileAlreadyExistsException` xuất hiện ngẫu nhiên trên CI

Test có thể dùng key cố định, file cũ chưa cleanup hoặc hai threads cùng tạo. Kiểm tra `runId`, `UUID`, scope of `@TempDir`, test parallelism, persistent Docker volume và code `CREATE_NEW`. Với resource keys do server sinh, expected collision phải có test riêng, không lẫn vào happy path.

### Trường hợp K — ZIP Slip test trả 400 nhưng sentinel đã bị đổi

Validation có thể chạy sau extraction hoặc trên tên outer ZIP chứ không từng archive entry. Kiểm tra entry iteration, normalized path component check, symlink handling, cleanup staging, failed metadata state. Trả 400 không đủ nếu đã có side effect trước đó; test cần compare exact sentinel bytes.

### Trường hợp L — Test chạy riêng xanh nhưng cả suite bị file lock

Một `InputStream`/`FileChannel`/memory-mapped buffer hoặc background worker còn giữ handle từ test trước. Windows đặc biệt dễ biểu hiện khi delete/rename file đang mở. Dùng try-with-resources, chờ worker quiescent, tránh shared temp filenames; không cố `Thread.sleep(2000)` để “bỏ qua” leak.

### Trường hợp M — DB metadata AVAILABLE nhưng storage key missing

Có thể status được commit trước PUT/finalize, transaction manager không bao được object store, cleanup nhầm, provider timeout sau write hoặc CDN/object version mismatch. Kiểm tra state machine, outbox/worker logs, object key và checksum; test cần chèn lỗi đúng crash window để chứng minh recovery.

### Trường hợp N — Hai tenants dùng cùng SHA-256 và lộ file cho nhau

Một content-addressed storage design có thể dùng chung vật lý bytes giữa tenants, nhưng authorization và reference counting vẫn phải tách. Nếu API trả object theo checksum public, tenant B có thể đoán được dữ liệu A. Test dedupe phải giữ ownership/tenant refs riêng, không suy `hash` là quyền truy cập.

## 29. Chiến lược CI và fixture isolation cho file/object storage

| Resource | State có thể còn sót | Cách cô lập |
| --- | --- | --- |
| JUnit `@TempDir` | Files/handles trong method/class | Temp root per-test, close resources |
| Spring `app.storage.root` | File từ cached ApplicationContext | Root lifecycle khớp context/test suite |
| Docker bind mount/volume | Owner/permissions/partial uploads | Volume disposable, UID/GID đúng, cleanup |
| PostgreSQL attachment rows | Metadata AVAILABLE/PENDING | Unique IDs, committed readers, cleanup theo test owner |
| S3-compatible bucket | Objects/prefixes/versions | Bucket hoặc prefix per-run, exact-key delete/dispose |
| MinIO/S3 SDK client | Connection pool, endpoint/credentials | Close client, không reuse endpoint container đã stop |
| HTTP multipart parser | Temporary spool files | Bounded size, close, cleanup after abort |
| Redis cache | Cached permissions/attachment links | Namespace per-run, TTL/targeted cleanup |
| Kafka/outbox workers | Late thumbnail/scan/upload tasks | Event ID, checkpoint quiescence, idempotent handler |
| Security tokens/presigned URLs | Expiry/authorization cache | Synthetic tokens, short TTL, no secret logs |

### 29.1. Spring context cache và động đường dẫn

Spring TestContext có thể reuse context nếu test configurations được coi là tương đương. Nếu class A đăng ký `app.storage.root` tới thư mục đã xóa ở `@AfterAll`, rồi class B nhận cached bean adapter cũ, nó có thể ghi vào root không tồn tại hoặc tạo nhầm thư mục khác. Thiết kế property/container lifecycle bền ít nhất bằng cached context; nếu từng class cần path riêng, tách context theo properties hoặc dùng adapter/test fixtures điều khiển được với ownership rõ. Không dùng `@DirtiesContext` cho mọi class nếu có giải pháp scope tốt hơn.

### 29.2. Dọn file khi test bị hủy giữa chừng

Đừng chỉ rely vào `@AfterEach` xóa một file vừa upload nếu background scanner/consumer vẫn dùng nó. Quy trình:

1. Ngừng gửi event/HTTP requests mới cho test operation.
2. Chờ upload/scan/thumbnail worker hoàn tất hoặc hủy theo contract với deadline.
3. Assert không còn public partial state và durable metadata nhất quán.
4. Đóng client streams/HTTP connections và file handles.
5. Xóa exact keys/rows của test hoặc dispose volume/container riêng.
6. Nếu có orphan sweeper async, test chờ/detect cleanup theo state contract.

Test job bị kill giữa chừng không thể chạy teardown; dùng ephemeral storage namespaces/containers và cleanup theo TTL/run ID cho những môi trường shared.

### 29.3. CI OS matrix có ích nhưng không thay architecture

Nếu sản phẩm thực triển khai Linux-only, suite POSIX + container UID/GID có giá trị cao nhất; một portable filename parser/unit suite có thể chạy Windows để phát hiện separator/case assumptions. Nếu sản phẩm cần Windows/macOS/Linux, chạy integration smoke trên đại diện từng OS/FS. Không đòi macOS file normalization behavior từ Linux container rồi tự nhận cross-platform PASS.

### 29.4. Tránh destructive operations trên runner

Không xóa `/tmp` của cả runner, không `chmod -R 777` workspace, không `FLUSHALL` shared Redis hoặc delete cả S3 bucket chung khi chỉ cần cleanup một test. Tất cả cleanup nên nhận **exact test-owned root/prefix** và kiểm tra đường dẫn nằm trong sandbox trước khi delete recursively.

### 29.5. Secret và log hygiene

- Không log storage credentials, presigned URLs đầy đủ, bearer tokens hoặc encryption private keys.
- Không ghi binary file contents chứa PII vào CI failure artifacts.
- Có thể log sanitized attachment ID, tenant alias, file size, checksum và provider error code.
- Khi test traversal, không in đường dẫn bí mật thực của máy runner; dùng synthetic sentinel trong `@TempDir`.
- Bảo đảm MinIO/LocalStack test endpoint không thể bị nhầm thành production service do property override.

## 30. Bài tập thực hành theo độ khó

### Bài A — @TempDir, two uploads và collision

**Mục tiêu:** tên hiển thị không điều khiển physical path.

1. Tạo `LocalAttachmentStorage` trên JUnit `@TempDir`.
2. Upload hai binary fixtures khác nhau nhưng cùng `originalFilename="Hóa đơn.pdf"`.
3. Assert storage keys do server tạo khác nhau, cả hai đọc lại đúng bytes.
4. Thử forced collision ở physical ID; assert `CREATE_NEW`/unique-key policy chặn overwrite.
5. Thử filename `../sentinel.txt`, `..\\sentinel.txt`, empty, control chars và absolute-looking strings.
6. Assert sentinel file bên ngoài `uploads/` nhưng trong test sandbox không đổi.

**Nghiệm thu:** adapter không dùng untrusted filename làm path, không có writes ngoài root hoặc overwrites do collision.

### Bài B — Unicode, charset, BOM và CSV

**Mục tiêu:** kiểm tra chính xác strings/bytes không ASCII.

- Sinh UTF-8 text chứa tiếng Việt, CJK, accented Latin, emoji và combining marks.
- Tạo hai display filenames NFC/NFD; xác định rõ metadata normalize hay giữ nguyên.
- Import UTF-8 text, assert code points/records.
- Import malformed UTF-8, assert rejection nếu policy là strict.
- Import/export UTF-8 BOM/no BOM; LF/CRLF và quoted-newline CSV.
- Đảm bảo không dùng `Charset.defaultCharset()` cho dữ liệu có contract cố định.

**Nghiệm thu:** có byte-level assertion và test khác biệt NFC/NFD, không chỉ xem UI screenshot.

### Bài C — HTTP multipart, metadata và download round-trip

**Mục tiêu:** kiểm tra qua network và state thật.

1. Khởi động Spring Boot trên `RANDOM_PORT`.
2. Dùng PostgreSQL Testcontainer và storage root riêng.
3. Gửi multipart PDF test hợp lệ qua TestRestTemplate với test JWT hợp lệ.
4. Assert upload status, attachment ID, owner/tenant, committed metadata.
5. GET download bằng client HTTP thật và compare exact PDF bytes/hash.
6. Kiểm tra `Content-Disposition` với Unicode filename an toàn.
7. Thử anonymous và tenant B; assert 401/403/404 theo policy, không rò bytes hoặc side effect.

**Nghiệm thu:** HTTP response, PostgreSQL state và filesystem/object bytes cùng nhất quán.

### Bài D — Symlink, ZIP Slip và archive quotas

**Mục tiêu:** chống path escape trong private extraction root.

1. Tạo `@TempDir` với `uploads/` và `sentinel.txt` ở parent sandbox.
2. Nếu OS hỗ trợ symlink, tạo link trong uploads tới parent, thử write/read qua link.
3. Sinh ZIP với một entry `../sentinel.txt` và một entry hợp lệ.
4. Reject unsafe archive trước khi commit metadata, assert sentinel không đổi.
5. Thử zip chứa nhiều entries/tổng bytes vượt quota ở mức nhỏ phù hợp CI.
6. Assert cleanup staged files, không dùng `/etc`/thư mục production làm target.

**Nghiệm thu:** không thể ghi ngoài extract root và không có orphan AVAILABLE.

### Bài E — MinIO Testcontainers và quyền storage

**Mục tiêu:** thử S3-compatible SDK thực.

1. Chạy MinIO container, tạo bucket/prefix riêng.
2. Put/Get bytes có non-ASCII, assert checksum.
3. Test Unicode key encoding hoặc quyết định dùng ASCII server-generated key.
4. Dùng hai credentials khác quyền nếu test storage ACL/IAM-like boundary.
5. Test Get missing object, AccessDenied, duplicate key, conditional create theo support.
6. Test presigned URL đúng method/TTL nếu adapter hỗ trợ.
7. Dispose container/cleanup exact keys, không gọi cloud production.

**Nghiệm thu:** phân biệt được bằng chứng MinIO với AWS IAM/KMS thật.

### Bài F — Disk full/timeout và DB–storage recovery

**Mục tiêu:** không có AVAILABLE trỏ object bị hỏng hoặc thiếu.

- Inject source InputStream ném IOException sau 128 bytes; assert final object không public.
- Inject `AccessDeniedException` hoặc write fault trong private storage test.
- Chèn crash/failure sau DB PENDING commit trước object PUT.
- Chèn failure sau object PUT trước DB AVAILABLE commit.
- Chạy recovery/sweeper theo state machine và assert không có orphan lâu dài theo SLA.
- Simulate lost HTTP response sau AVAILABLE commit; retry same idempotency key.

**Nghiệm thu:** có assertions từ PostgreSQL committed state **và** object/file provider, không chỉ mock exception.

### Bài G — Non-root container permission

**Mục tiêu:** quyền volume phù hợp workload thực.

1. Tạo container app/test process chạy non-root UID/GID được cấu hình.
2. Mount test volume có ownership/mode đúng, thử create/read/delete.
3. Chỉnh một sandbox directory thành non-writable cho UID đó, assert authorization/permission error mapping.
4. Không sửa CI runner root hoặc shared workspace; chỉ thay disposable volume.
5. Kiểm tra file mode/owner sau upload, không lộ file cho unwanted user.

**Nghiệm thu:** chứng minh permission enforcement dưới identity thực, không xanh giả vì chạy root.

### Bài H — Điều tra lỗi ngẫu nhiên giữa local và CI

Cho một suite đôi lúc tạo duplicate `invoice.pdf`, lỗi `AccessDeniedException` trên Windows và `NoSuchKey` trên MinIO:

1. Tách symptom theo **naming collision**, **OS permission/locking**, **provider object key**.
2. Ghi sanitized diagnostic: testRunId, attachmentId, tenant alias, storage root alias, key, size/hash và exception type.
3. Kiểm tra thread/concurrency, stale Spring context URL, dynamic root và cleanup races.
4. Viết ít nhất ba tests ngăn hồi quy.
5. Không “chữa” bằng tăng timeout hoặc bật broad access permissions.

**Nghiệm thu:** có nguyên nhân ở đúng layer, fixture độc lập và regression test chạy lặp lại ổn định.

### Câu hỏi tự kiểm tra

1. Vì sao `MultipartFile.getOriginalFilename()` không được dùng trực tiếp để tạo path?
2. `Path.normalize()` và `Path.toRealPath()` khác nhau như thế nào?
3. Vì sao `path.toString().startsWith(root.toString())` không đủ để kiểm tra containment?
4. Symbolic link/TOCTOU có thể phá lexical containment ra sao?
5. Tên NFC và NFD có thể trông giống nhau nhưng khác nhau ở mức nào?
6. Vì sao `String.length()` không bằng số UTF-8 bytes?
7. File PDF bị decode qua String có rủi ro gì?
8. BOM và newline có thể ảnh hưởng CSV export/import thế nào?
9. Charset nội dung HTTP và encoding tên file trong Content-Disposition có giống nhau không?
10. Vì sao tên `CON.txt` là vấn đề nếu dùng trực tiếp làm physical filename trên Windows?
11. `CREATE_NEW` khác `exists()` rồi `write()` ở race window nào?
12. `ATOMIC_MOVE` có bảo đảm durability sau power loss hoặc không overwrite mọi nơi không?
13. File mode `0600` có đủ để chống tenant B download qua một API bị lỗi không?
14. Vì sao test permission chạy với root không chứng minh non-root enforcement?
15. Object storage `prefix` có phải directory thật và tự tạo IAM isolation không?
16. S3 ETag có luôn bằng MD5 file bytes không?
17. Vì sao `GetObject` cho key không tồn tại có thể trả 403 theo permissions?
18. `@Transactional` của PostgreSQL có rollback `Files.write` hoặc `s3.putObject` không?
19. Nếu PUT object success nhưng AVAILABLE commit fail, hệ thống cần recovery gì?
20. Nếu upload response 201 mất sau commit, retry có thể tạo duplicate attachment không?
21. Test HTTP multipart bằng MockMvc khác TestRestTemplate ở ranh giới nào?
22. Zip Slip có thể xảy ra dù ZIP filename bên ngoài đã đổi thành UUID không?
23. Testcontainers MinIO chứng minh được gì và chưa chứng minh được gì về AWS IAM/KMS?
24. Vì sao test chạy parallel phải có namespace/test-owned cleanup?

## 31. Checklist trước khi merge kiểm thử tích hợp tệp và lưu trữ

### 31.1. Đường dẫn và naming

- [ ] Phân biệt `originalFilename`, display name, attachment ID, physical path, object storage key và HTTP URL.
- [ ] Không dùng untrusted original filename để `resolve()` thành đường dẫn ghi/đọc file.
- [ ] Storage key do server sinh, unique, ổn định trong cùng logical operation và có namespace/owner rõ.
- [ ] Đã xác định quy tắc rename, duplicate display filename, collision và overwrite/conditional create.
- [ ] Không so containment bằng `String.startsWith` trên path string.
- [ ] Nếu nhận relative path, kiểm tra absolute/path traversal và portable separators trước storage operation.
- [ ] Không xem `normalize()` là biện pháp chống symlink, mount và TOCTOU hoàn chỉnh.
- [ ] Storage root/parent directories có quyền sở hữu và chế độ ghi phù hợp threat model.
- [ ] Test traversal/symlink tạo sentinel **trong sandbox test**, không truy cập path nhạy cảm thật.
- [ ] ZIP/TAR extraction kiểm tra từng entry, links, duplicate normalized entries và resource quotas.
- [ ] Không phụ thuộc `user.dir`, working directory của IDE hoặc hardcoded path trên CI.

### 31.2. Encoding, filename và byte integrity

- [ ] Binary uploads/downloads giữ nguyên bytes; không chuyển PDF/PNG/ZIP qua `String`.
- [ ] Charset của text files được khai báo rõ; UTF-8 hoặc legacy encoding theo contract.
- [ ] Fixture có tiếng Việt/CJK/emoji và kết hợp Unicode, không chỉ ASCII.
- [ ] NFC/NFD normalization và case-folding policy được xác định ở nơi có so sánh display names.
- [ ] Tên Unicode không được dùng làm storage identity khi yêu cầu portability mạnh.
- [ ] Đã xét Windows reserved names, path separators, trailing dot/space và length limits.
- [ ] Kiểm tra malformed UTF-8, BOM, LF/CRLF, quoted CSV fields và charset mismatch khi áp dụng.
- [ ] `Content-Type` client không được coi là bằng chứng file format; có parser/validation/allowlist khi cần.
- [ ] `Content-Disposition` encode Unicode filename an toàn, không CRLF/header injection.
- [ ] Đã so original/stored/downloaded size và SHA-256 hoặc exact bytes.
- [ ] Không lấy S3 ETag làm MD5 checksum trong mọi trường hợp.

### 31.3. Quyền và isolation

- [ ] API authentication/authorization kiểm tra tenant/order ownership **trước** khi truy cập object.
- [ ] Có positive và negative tests cho anonymous, thiếu scope, tenant B truy cập file A, delete trái quyền.
- [ ] Unauthorized attempts không tạo/cập nhật/xóa business objects ngoài policy.
- [ ] OS permission/owner/mode/ACL được test bằng process identity phù hợp, không chỉ metadata dưới root.
- [ ] Volume/container UID/GID, read-only mounts và security context được xét khi production deploy khác host JVM.
- [ ] Không dùng `chmod 777`/admin IAM để làm test pass.
- [ ] Object storage credentials có bucket/prefix/method permissions tối thiểu.
- [ ] Bucket/key prefix không được nhầm với end-user tenant authorization.
- [ ] Presigned URLs có method, object, expiry và access control đúng; không lộ URL trong logs.
- [ ] Test 403/404 phân biệt missing object và forbidden theo provider/API policy.

### 31.4. Consistency và lỗi có kiểm soát

- [ ] Stage/partial file không được public trước khi validation/finalization xong.
- [ ] File/object `AVAILABLE` có bytes/hash đúng và metadata committed tương ứng.
- [ ] Đã kiểm tra lỗi giữa stream, size limit, disk full hoặc fault adapter, permission denied và provider unavailable.
- [ ] Nếu `ATOMIC_MOVE` được yêu cầu, biết provider có hỗ trợ; không ngầm fallback phi nguyên tử.
- [ ] Không xem atomic rename là bằng chứng fsync/durability sau power loss.
- [ ] Có recovery/orphan cleanup cho DB PENDING nhưng không có object.
- [ ] Có recovery/garbage collection cho object tồn tại nhưng DB AVAILABLE commit thất bại.
- [ ] Upload retry sau response timeout dùng operation identity/idempotency theo contract.
- [ ] Không xem PostgreSQL `@Transactional` là transaction bao trùm filesystem/S3/Kafka.
- [ ] Nếu worker async scan/thumbnail, kiểm tra trạng thái/chuyển tiếp và idempotent event handling.
- [ ] Đã xét delete marker/versioning nếu bucket production có bật versioning.

### 31.5. Test harness và CI

- [ ] Local filesystem tests dùng JUnit `@TempDir` hoặc private disposable directory.
- [ ] HTTP upload tests cần socket thật dùng `@SpringBootTest(RANDOM_PORT)` và client HTTP, không chỉ MockMvc.
- [ ] PostgreSQL Testcontainers dùng migrations/committed reader đúng transaction boundary.
- [ ] MinIO/S3-compatible Testcontainers dùng synthetic credentials, pinned image version và isolated bucket/prefix.
- [ ] Không suy MinIO là bản sao đầy đủ AWS IAM, KMS, encryption và production network policy.
- [ ] Container mapped host/port đúng cho host JVM; Docker network alias phù hợp nếu application ở container khác.
- [ ] Spring TestContext cache không giữ storage root/endpoint đã dừng hoặc đã xóa.
- [ ] Test parallel có IDs và namespace riêng; không cleanup root/bucket chung.
- [ ] Mọi streams/channels/HTTP clients được đóng; background jobs quiescent trước cleanup khi cần.
- [ ] Test không tạo file lớn/zip bomb thật gây đầy disk của CI runner.
- [ ] Test failure log nêu error class, key/attachment ID đã sanitize, size/hash và storage stage, không tiết lộ secret/PII.
- [ ] Không gọi endpoint/bucket production hoặc xóa shared staging resources ngoài phạm vi được phép.
- [ ] Test định nghĩa chính xác mình chứng minh filesystem semantics, HTTP behavior, DB metadata, IAM hay full-flow outcome.

## 32. Tổng kết

**Đường dẫn, encoding, quyền và quy tắc đặt tên** là bốn nhóm hợp đồng quyết định một hệ thống lưu tệp có an toàn và đúng dữ liệu hay không. **Đường dẫn** phải phân biệt lexical normalization với real filesystem resolution và bảo vệ traversal/symlink/TOCTOU theo threat model. **Encoding** phải phân biệt binary bytes với Unicode text, charset nội dung với tên tệp trong HTTP header, và xử lý BOM/newline/NFC/NFD nhất quán. **Quyền** phải được kiểm tra ở đúng tầng: API tenant authorization, OS UID/GID/ACL và cloud IAM; một tầng không thay thế tầng kia. **Naming** nên dùng storage ID/key do server tạo, tách khỏi display name không đáng tin cậy và có chính sách collision/versioning rõ.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hãy dùng **JUnit 5 `@TempDir`, Java NIO, Spring Boot HTTP multipart thật, Spring TestContext, PostgreSQL Testcontainers và MinIO/S3-compatible test storage** để quan sát cả HTTP response, committed metadata và bytes ở nơi lưu. Thiết kế các bài test âm tính cho traversal, ZIP Slip, Unicode/encoding errors, cross-tenant access, permission denial, interrupted upload và DB–storage commit windows. Đừng mặc định `@Transactional` rollback file/object; hãy dùng staging, durable state machine, idempotency/reconciliation và cleanup theo ownership.

Bộ test ổn định trên CI không chỉ trả lời “upload thành công hay không”. Nó phải chứng minh **file được ghi vào đúng vùng cho phép, dưới tên/key an toàn, giữ nguyên bytes, được đúng principal truy cập, không tạo duplicate hoặc orphan ngoài hợp đồng, và được dọn sạch mà không ảnh hưởng test khác**. Khi các bằng chứng này được kiểm tra từ những boundary thật, lỗi khác biệt hệ điều hành, storage provider hoặc timing mới được phát hiện trước khi ảnh hưởng dữ liệu người dùng.
