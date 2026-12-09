# Bảo vệ dữ liệu nhạy cảm trong bằng chứng sự cố

## Mục tiêu của bài học

Khi một hệ thống lưu trữ bằng tệp gặp sự cố, nhóm vận hành thường cần thu thập log, manifest, segment, WAL, file tạm, crash dump, cấu hình và bản sao backup để tìm nguyên nhân. Những artifact này có thể chứa token, khóa, thông tin cá nhân, nội dung giao dịch, đường dẫn nội bộ và dữ liệu của nhiều khách hàng. Một gói bằng chứng đầy đủ về kỹ thuật nhưng được chia sẻ quá rộng có thể tạo ra sự cố rò rỉ thứ hai.

Bảo vệ bằng chứng sự cố cần giải quyết đồng thời hai yêu cầu: giữ nguyên dữ liệu cần thiết để điều tra và giới hạn việc truy cập thông tin nhạy cảm. Không nên chỉnh sửa bản chứng cứ gốc để che dữ liệu, vì thao tác đó có thể làm mất dấu vết hoặc thay đổi nội dung cần xác minh. Thay vào đó, bảo toàn bản gốc trong vùng kiểm soát, tạo bản làm việc riêng để redaction và chỉ chia sẻ phần tối thiểu phù hợp với người nhận.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, bằng chứng có thể gồm file data, index, manifest, CURRENT, append-only log, backup catalog, lock artifact, audit log và crash dump. Bài học này kết nối các artifact đó với quy trình thu thập, xác minh integrity, chain of custody, kiểm soát truy cập, chia sẻ an toàn, retention và cleanup.

Bài học này trình bày:

- Phạm vi và phân loại bằng chứng sự cố.
- Phân biệt bản gốc, bản sao bảo toàn và bản làm việc đã che dữ liệu.
- Thu thập tối thiểu nhưng đủ để tái dựng sự cố.
- Hash, manifest, timestamp và chain of custody.
- Bảo vệ log, dump, config, backup và file dữ liệu.
- Redaction, pseudonymization và chia sẻ theo need-to-know.
- Mã hóa, access control, audit và secure transfer.
- Retention, legal hold và xử lý khi kết thúc điều tra.
- Java examples để hash, copy và lập evidence manifest.

Các ví dụ Java trong bài dùng Java 11 trở lên. Quy trình evidence cần tuân theo chính sách ứng phó sự cố, bảo vệ dữ liệu và yêu cầu pháp lý áp dụng tại tổ chức.

## 1. Bằng chứng sự cố là gì?

Bằng chứng sự cố là tập artifact được thu thập để xác định điều gì đã xảy ra, phạm vi ảnh hưởng, dữ liệu nào bị tác động và hệ thống đã phản ứng ra sao.

Trong file persistence, bằng chứng có thể là:

- Application log và storage audit log.
- Manifest, CURRENT pointer và generation metadata.
- Data segment, record file và index.
- WAL, append-only log và checkpoint.
- File tạm, file staging và quarantine.
- Backup catalog, snapshot metadata và restore report.
- Permission/ACL snapshot và thông tin ownership.
- Crash dump, heap dump và thread dump.
- Cấu hình runtime, phiên bản ứng dụng và format version.
- Metric, trace, event timeline và deployment record.

Không phải mọi file có mặt trên máy đều là bằng chứng cần thu thập. Chỉ lấy những artifact liên quan đến giả thuyết điều tra, phạm vi dữ liệu và thời gian sự cố.

## 2. Xác định mục tiêu điều tra trước khi thu thập

Một collection plan nên bắt đầu bằng câu hỏi cụ thể:

- Có mất hoặc hỏng dữ liệu không?
- Một generation có bị publish sai không?
- Có process nào đọc hoặc sửa file ngoài dự kiến không?
- WAL có chứa transaction đã commit nhưng chưa được replay không?
- Backup được tạo từ snapshot nhất quán không?
- Có credential hoặc PII bị ghi vào log không?
- Sự cố bắt đầu và kết thúc trong khoảng thời gian nào?
- Cần xác minh tính toàn vẹn hay cần khôi phục dữ liệu?

Câu hỏi quyết định loại artifact, khoảng thời gian và mức độ nhạy cảm cần thu thập. Thu thập toàn bộ ổ đĩa khi chỉ cần một manifest và một nhóm log có thể làm tăng rủi ro và kéo dài điều tra.

## 3. Phân loại dữ liệu trong bằng chứng

Bằng chứng có thể chứa nhiều cấp dữ liệu:

| Phân loại | Ví dụ trong evidence | Cách xử lý |
|---|---|---|
| Public | Version công khai, mã lỗi không nhạy cảm | Chia sẻ theo mục đích |
| Internal | Tên service, topology, path nội bộ | Chỉ nhóm liên quan |
| Confidential | Customer ID, giao dịch, record payload | Mã hóa, giới hạn người truy cập |
| Secret/restricted | Password, token, private key, DEK | Không đưa vào gói thông thường; xử lý riêng |

Một file log có thể chứa cả bốn loại. Phân loại theo tên file là chưa đủ; cần xét nội dung, metadata và những gì có thể suy ra từ các trường kết hợp.

Tên file, path, hostname, tenant ID và timestamp cũng có thể nhạy cảm. Không chỉ payload mới cần bảo vệ.

## 4. Phân biệt bản chứng cứ gốc và bản làm việc

Dùng ba khái niệm rõ ràng:

- **Original evidence:** dữ liệu thu thập tại nguồn hoặc bản capture đầu tiên, giữ nguyên byte và metadata cần thiết.
- **Preservation copy:** bản sao bảo toàn được hash và provenance, dùng để lưu giữ hoặc phân tích có kiểm soát.
- **Working copy:** bản sao dành cho phân tích, lọc, giải nén hoặc redaction.

Không redaction trực tiếp original evidence. Nếu cần che token hoặc PII để chia sẻ, tạo working copy, ghi lại transform đã áp dụng và giữ quan hệ với hash của bản gốc.

Nếu nguồn đang thay đổi, không thể gọi một file copy thông thường là snapshot nhất quán. Ghi rõ cách capture, khoảng thời gian và giới hạn của bản thu thập.

## 5. Thu thập tối thiểu nhưng đủ

Áp dụng data minimization cho evidence:

- Chọn đúng service, store, generation và time window.
- Thu thập manifest cùng các file mà manifest tham chiếu.
- Lấy WAL đủ phạm vi sequence cần điều tra.
- Thu thập log theo correlation ID và khoảng thời gian.
- Chỉ lấy dump khi câu hỏi điều tra cần dữ liệu trong memory.
- Loại bỏ file không liên quan trước khi tạo gói chia sẻ.
- Ghi rõ artifact bị bỏ qua và lý do.

Không cắt bỏ dữ liệu cần để xác minh. Ví dụ, lấy WAL mà không có checkpoint hoặc format metadata có thể khiến nhóm điều tra không thể tái dựng trạng thái. Collection plan cần mô tả dependency giữa các artifact.

## 6. Xác định phạm vi thời gian và clock source

Timeline có thể bị sai nếu các máy dùng clock khác nhau hoặc log timestamp được ghi theo timezone khác nhau.

Ghi nhận:

- Timestamp gốc đúng như artifact lưu.
- Timezone hoặc offset nếu biết.
- Clock source và trạng thái đồng bộ thời gian.
- Clock skew ước lượng giữa các host.
- Monotonic sequence, LSN hoặc event ID nếu có.
- Thời điểm collector bắt đầu và kết thúc capture.

Không sửa timestamp trong bản gốc để làm timeline đẹp hơn. Bản làm việc có thể thêm normalized timestamp trong trường riêng, kèm cách chuyển đổi và độ không chắc chắn.

## 7. Dùng sequence để bổ sung cho timestamp

Timestamp không luôn xác định được thứ tự chính xác. Hai event có thể cùng timestamp, clock có thể lùi hoặc process có thể ghi log bất đồng bộ.

Ưu tiên thêm các định danh theo thứ tự của hệ thống:

- WAL LSN.
- Append sequence.
- Generation ID/version.
- Transaction ID.
- Operation ID.
- Monotonic event counter.
- Request/correlation ID.

Sequence giúp tái dựng thứ tự trong cùng một miền dữ liệu. Không so sánh trực tiếp sequence từ hai store khác nhau nếu chúng không cùng namespace.

## 8. Chain of custody

Chain of custody ghi lại ai đã thu thập, chuyển giao, truy cập và xử lý evidence.

Một record nên có:

- Evidence ID.
- Incident ID.
- Artifact type.
- Source host/store/root ID.
- Source path logic.
- Người hoặc service thu thập.
- Thời điểm bắt đầu/kết thúc capture.
- Hash và kích thước.
- Công cụ/phiên bản dùng để capture.
- Destination và storage location.
- Các lần transfer/access.
- Transform hoặc redaction đã thực hiện.
- Người nhận và mục đích sử dụng.

Chain of custody phải được ghi liên tục. Không bổ sung thông tin bằng cách sửa lại bản ghi cũ mà không lưu audit trail.

## 9. Hash xác minh integrity nhưng không tự chứng minh authenticity

SHA-256 có thể phát hiện artifact thay đổi nếu expected digest được giữ trong một nơi đáng tin cậy.

Tuy nhiên, nếu attacker có thể sửa cả file evidence và file checksum bên cạnh, hai file có thể được thay đồng thời. Hash không chứng minh ai đã tạo artifact hoặc artifact đến từ host nào.

Để tăng độ tin cậy:

- Hash ngay khi capture.
- Lưu digest trong evidence manifest được bảo vệ.
- Ký manifest bằng signing key được quản lý riêng.
- Ghi actor và thời điểm vào audit log.
- Bảo vệ signing key bằng KMS/HSM hoặc cơ chế phù hợp.
- Xác minh signature khi nhận evidence.

Không lưu signing key cạnh evidence bundle.

## 10. Hash trước và sau khi chuyển giao

Một quy trình transfer có thể là:

1. Collector tạo evidence copy.
2. Tính SHA-256 và byte count.
3. Ghi evidence manifest.
4. Upload qua kênh được phê duyệt.
5. Receiver tải về vùng quarantine.
6. Receiver tính lại digest.
7. So sánh với manifest đã xác thực.
8. Chỉ sau khi match mới chuyển sang vùng phân tích.

Nếu hash mismatch, giữ nguyên bản nhận trong quarantine theo policy, đánh dấu transfer failed và điều tra nguyên nhân. Không tự động ghi đè bằng một bản khác mà không có transfer record mới.

## 11. Evidence manifest

Manifest nên có schema version và định danh duy nhất:

~~~json
{
  "manifestVersion": 1,
  "incidentId": "INC-2026-0042",
  "evidenceId": "EV-00017",
  "collector": "storage-response-agent",
  "capturedAt": "2026-12-09T05:10:00Z",
  "source": {
    "service": "DATA_PERSISTENCE_FILE_PERSISTENCE",
    "storeId": "store-primary",
    "generation": "gen-000042"
  },
  "artifacts": [
    {
      "artifactId": "ART-001",
      "relativeName": "logs/storage-audit.log",
      "sizeBytes": 182734,
      "sha256": "..."
    }
  ],
  "signature": {
    "keyId": "evidence-signing-2026-01",
    "algorithm": "..."
  }
}
~~~

Ví dụ là cấu trúc minh họa. Manifest thực tế cần canonical serialization trước khi ký, giới hạn field, kiểm tra duplicate ID và quy định rõ cách biểu diễn path. Không đặt secret hoặc plaintext payload vào manifest.

## 12. Bảo toàn metadata nguồn

Ngoài nội dung file, có thể cần thu thập:

- File size.
- Creation/modification time nếu provider cung cấp.
- File key hoặc file ID nếu có.
- Owner và permission/ACL.
- Link type và link target nếu policy cho phép.
- Filesystem và mount information.
- Application/format version.
- Generation/sequence references.

Metadata có thể thay đổi giữa lúc đọc và lúc capture. Ghi nhận thời điểm lấy metadata và giới hạn provider. Không coi fileKey là định danh portable ổn định qua copy hoặc restore.

## 13. Thu thập store nhất quán

Nếu store gồm nhiều file liên quan, copy từng file trong lúc writer vẫn thay đổi có thể tạo evidence không nhất quán.

Các cách capture:

- Dừng writer, force dữ liệu và ghi snapshot marker.
- Dùng filesystem snapshot có consistency semantics đã kiểm chứng.
- Pin immutable generation và mọi artifact được manifest tham chiếu.
- Ghi high-water mark rồi capture base files cùng WAL cần thiết.
- Tạo backup/copy bằng API của storage có protocol nhất quán.

Ghi rõ capture mode. Một thư mục copy đang chạy không được gắn nhãn consistent snapshot nếu chưa có cơ chế bảo đảm.

## 14. Thu thập log mà không làm lộ secret

Log thường chứa:

- Authorization header hoặc cookie.
- Token và session ID.
- Email, phone hoặc account identifier.
- Request/response body.
- Path chứa customer ID.
- Exception message chứa input.
- SQL-like query hoặc payload fragment.

Không sửa log gốc tại nguồn nếu cần giữ evidence. Thu thập bản gốc vào vùng bảo vệ, sau đó tạo bản redacted để phân tích hoặc chia sẻ. Nếu phát hiện secret đã bị log, coi đó là một finding riêng và đánh giá rotation/revocation.

## 15. Crash dump và heap dump có độ nhạy cảm cao

Heap dump có thể chứa gần như mọi dữ liệu đang sống trong JVM: plaintext record, credential, encryption key, request body và object cache.

Trước khi thu thập dump:

- Xác định câu hỏi điều tra có cần dump không.
- Dùng quy trình phê duyệt và quyền truy cập chặt.
- Ghi rõ process, PID, host và thời điểm.
- Mã hóa ngay sau capture nếu dump phải lưu trữ.
- Không đính kèm dump vào ticket hoặc chat thông thường.
- Giới hạn retention và audit mọi lần truy cập.
- Dùng môi trường phân tích cô lập.

Thread dump thường ít nhạy cảm hơn heap dump nhưng vẫn có thể chứa path, query, user ID và nội dung trong thread name hoặc stack context.

## 16. Cấu hình và environment dump

Config, command line, environment variable và startup script có thể chứa credential hoặc đường dẫn bí mật.

Chỉ thu thập phần cần thiết. Nếu cần chứng minh cấu hình, ưu tiên:

- Config version hoặc deployment ID.
- Hash của file config.
- Các field không nhạy cảm.
- Secret reference/key ID thay cho secret value.
- Một bản redacted có mapping rõ tới original evidence.

Không đưa toàn bộ environment dump vào evidence bundle mặc định. Nếu original config cần bảo toàn, lưu riêng với access policy nghiêm ngặt.

## 17. Backup và snapshot cũng là evidence

Backup có thể chứa dữ liệu cũ hơn, nhiều record hơn và cả secret đã bị xóa khỏi active store. Snapshot cũng có thể giữ file đã unlink hoặc generation không còn được tham chiếu.

Trước khi đưa backup vào evidence:

- Xác định backup ID, snapshot time và chain.
- Xác minh catalog và checksum.
- Ghi encryption key ID, không ghi key material.
- Giữ nguyên source backup.
- Tạo working copy riêng để restore/analysis.
- Ghi rõ restore có replay WAL hay không.
- Không để restore test ghi vào original backup.

Backup evidence cần cùng mức bảo vệ với dữ liệu active hoặc cao hơn.

## 18. Redaction không được phá hủy bản gốc

Redaction tạo bản chia sẻ an toàn hơn bằng cách loại bỏ hoặc che field không cần thiết.

Quy trình:

1. Chọn original evidence đã xác minh hash.
2. Tạo working copy.
3. Áp dụng redaction theo policy.
4. Ghi tool/version và rule set.
5. Tính hash cho bản đã redacted.
6. Lưu mapping hoặc transform report trong vùng hạn chế nếu cần.
7. Liên kết redacted artifact với original Evidence ID.
8. Chỉ chia sẻ bản đã được duyệt.

Không ghi đè original bằng bản redacted. Không gọi bản redacted là byte-identical evidence.

## 19. Chọn redaction, masking hay pseudonymization

| Phương pháp | Kết quả | Khi phù hợp |
|---|---|---|
| Redaction | Loại bỏ giá trị | Người nhận không cần biết giá trị |
| Masking | Hiện một phần | Cần nhận diện hạn chế |
| Pseudonymization | Thay bằng ID ổn định | Cần tương quan nhiều event |
| Aggregation | Tổng hợp thay record | Chỉ cần xu hướng/thống kê |
| Tokenization | Thay bằng token có mapping riêng | Cần tra ngược có kiểm soát |

Hash thường của email/phone không phải pseudonymization an toàn nếu không gian đầu vào nhỏ. Nếu cần ID ổn định, dùng HMAC với key được quản lý riêng hoặc mapping service có quyền hạn rõ.

## 20. Giữ khả năng tương quan sau redaction

Nếu cùng một customer xuất hiện trong nhiều log, thay mỗi lần bằng chuỗi ngẫu nhiên khác nhau sẽ làm mất khả năng nối event. Dùng pseudonymous ID ổn định trong phạm vi incident hoặc tenant nếu policy cho phép.

Không dùng một HMAC key chung vĩnh viễn cho mọi hệ thống nếu điều đó cho phép liên kết người dùng xuyên dịch vụ ngoài mục đích. Có thể derive key theo incident hoặc domain bằng KMS/HKDF với context rõ, hoặc dùng mapping table được bảo vệ.

Ghi rõ scope của pseudonym để analyst không hiểu nhầm rằng ID có thể so sánh giữa mọi incident.

## 21. Không redact các trường cần cho integrity

Một số field cần giữ để xác minh:

- Record sequence hoặc LSN.
- Generation ID.
- File size và byte offset.
- Checksum/digest.
- Transaction outcome.
- Correlation ID đã được pseudonymize.
- Timestamp gốc và clock metadata.

Nếu redaction thay đổi bytes của file binary, checksum gốc sẽ không còn khớp. Hãy giữ checksum của original trong manifest và tính digest mới cho redacted output. Nếu cần chứng minh quan hệ, ghi transform report.

## 22. Java: tính SHA-256 theo streaming

Ví dụ tính digest mà không nạp toàn bộ file vào heap:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 không có trong runtime", e);
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);

        while (true) {
            buffer.clear();
            int read = channel.read(buffer);

            if (read < 0) {
                break;
            }
            if (read == 0) {
                throw new IOException("Đọc evidence không tiến triển");
            }

            buffer.flip();
            digest.update(buffer);
        }
    }

    return digest.digest();
}
~~~

Hash này chỉ mô tả byte mà channel đã đọc. Nếu nguồn thay đổi trong lúc hash, kết quả có thể không tương ứng với snapshot nhất quán. Thu thập từ immutable file, pinned generation hoặc snapshot; ghi nhận source state và thời điểm capture.

## 23. Java: copy evidence với CREATE_NEW và digest

Ví dụ copy file sang evidence root, tính digest trong lúc copy và không ghi đè target đã tồn tại:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] copyAndHash(Path source, Path destination)
        throws IOException {

    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 không có trong runtime", e);
    }

    try (FileChannel input = FileChannel.open(
                source,
                StandardOpenOption.READ,
                LinkOption.NOFOLLOW_LINKS);
         FileChannel output = FileChannel.open(
                destination,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE,
                LinkOption.NOFOLLOW_LINKS)) {

        ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);
        while (true) {
            buffer.clear();
            int read = input.read(buffer);
            if (read < 0) {
                break;
            }
            if (read == 0) {
                throw new IOException("Đọc source không tiến triển");
            }

            buffer.flip();
            digest.update(buffer.asReadOnlyBuffer());

            while (buffer.hasRemaining()) {
                int written = output.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi evidence không tiến triển");
                }
            }
        }

        output.force(true);
    }

    return digest.digest();
}
~~~

Caller cần xác minh source nằm trong root được phép, parent directory không bị thay đổi bởi process không tin cậy, và destination thuộc evidence root có ACL hạn chế. Nếu copy lỗi, destination partial phải được giữ ở trạng thái capture-failed hoặc cleanup theo task có identity; không thêm nó vào manifest như artifact hoàn chỉnh.

## 24. Không theo symbolic link ngoài policy

Path trong evidence source có thể là symbolic link. Nếu collector follow link mà không kiểm soát, nó có thể đọc file ngoài store hoặc ngoài phạm vi incident.

- Dùng NOFOLLOW_LINKS khi mở file nếu policy yêu cầu.
- Đọc attributes trước khi thu thập.
- Ghi rõ link được bỏ qua hay thu thập như một artifact.
- Không follow link trong recursive walk mặc định.
- Bảo vệ parent directories.
- Dùng SecureDirectoryStream khi provider hỗ trợ và threat model cần.
- Kiểm tra root containment và tránh check-then-open trong directory không tin cậy.

FileChannel.open với NOFOLLOW_LINKS phụ thuộc provider; test trên môi trường mục tiêu. Không giả định một check lexical đã loại bỏ TOCTOU.

## 25. Mã hóa evidence at rest

Evidence thường tập trung nhiều thông tin nhạy cảm trong một nơi. Mã hóa at rest giúp giảm rủi ro khi thiết bị, volume hoặc archive bị truy cập trái phép.

- Dùng authenticated encryption hoặc storage encryption đã được xác minh.
- Quản lý key ngoài evidence directory.
- Lưu key ID/version, không lưu key material.
- Giới hạn quyền decrypt theo incident role.
- Mã hóa bản backup và bản transfer.
- Kiểm thử restore/decrypt trước khi cần.
- Audit mọi lần unwrap key hoặc truy cập vùng evidence.

Mã hóa không bảo vệ trước analyst/process đang có quyền decrypt. Cần least privilege, endpoint controls và audit.

## 26. Phân tách quyền theo vai trò

Không phải mọi người tham gia incident đều cần xem mọi artifact.

| Vai trò | Quyền phù hợp |
|---|---|
| Collector | Ghi evidence mới, đọc nguồn theo phạm vi |
| Evidence custodian | Quản lý manifest, transfer và retention |
| Storage engineer | Đọc artifact kỹ thuật cần chẩn đoán |
| Privacy/security reviewer | Duyệt redaction và chia sẻ |
| Incident lead | Xem timeline, finding và báo cáo |
| External recipient | Chỉ nhận gói đã được duyệt |

Tách quyền đọc original evidence khỏi quyền đọc redacted working copy. Người có quyền sửa report không nên mặc nhiên có quyền sửa evidence gốc.

## 27. Audit truy cập evidence

Ghi lại:

- Ai hoặc service identity nào truy cập.
- Evidence ID và artifact ID.
- Operation: read, copy, export, decrypt, redact hoặc delete.
- Thời điểm và kết quả.
- Ticket/incident purpose.
- Destination khi export.
- Tool/version khi transform.
- Approval reference nếu policy yêu cầu.

Audit log không chứa secret hoặc payload. Bảo vệ audit log khỏi sửa/xóa cùng vùng evidence; nếu attacker có thể thay cả evidence lẫn audit, khả năng truy vết sẽ giảm.

## 28. Chia sẻ evidence an toàn

Trước khi gửi cho nhóm khác hoặc nhà cung cấp:

1. Xác định người nhận và mục đích.
2. Chọn artifact tối thiểu.
3. Tạo redacted working copy nếu cần.
4. Xác minh digest và manifest.
5. Mã hóa gói bằng cơ chế được phê duyệt.
6. Chuyển qua kênh authenticated và encrypted.
7. Cấp quyền có thời hạn.
8. Gửi secret/credential giải mã qua kênh tách biệt.
9. Xác minh người nhận đã nhận và hash khớp.
10. Thu hồi quyền khi hết nhu cầu.

Không đính kèm dump, raw log hoặc backup vào ticket/chat/email thông thường. Link chia sẻ không nên là public URL hoặc không có expiry nếu artifact nhạy cảm.

## 29. Evidence bundle không nên chứa secret để truy cập chính nó

Không đóng gói private key, password giải mã, access token hoặc credential KMS cùng evidence. Nếu bundle bị lấy, attacker sẽ có cả ciphertext lẫn chìa khóa.

Dùng key exchange hoặc recipient-specific encryption theo policy. Người nhận được cấp quyền decrypt riêng; việc cấp quyền có thể thu hồi và audit.

Không ghi mật khẩu archive trong command line hoặc shell history nếu có thể tránh. Dùng secret manager hoặc secure prompt của công cụ đã được phê duyệt.

## 30. Log và timeline có thể chứa thông tin suy luận

Ngay cả khi đã xóa email/token, các trường còn lại có thể tiết lộ hành vi:

- Thời gian truy cập.
- Tenant hoặc service ID.
- Kích thước record.
- Tần suất giao dịch.
- Địa chỉ IP hoặc hostname.
- Correlation ID có thể liên kết với hệ thống khác.

Redaction review cần xét khả năng kết hợp field, không chỉ từng giá trị độc lập. Chia sẻ timestamp chính xác, IP và tenant ID có thể cần được giảm độ chính xác hoặc pseudonymize tùy mục đích.

## 31. Bảo vệ report điều tra

Report thường được chia sẻ rộng hơn raw evidence. Chỉ đưa vào:

- Incident ID và phạm vi.
- Tóm tắt impact.
- Timeline đã chuẩn hóa.
- Finding và confidence.
- Evidence IDs và digest reference.
- Giới hạn điều tra.
- Remediation và action owner.

Không chèn raw payload, secret, full path nhạy cảm hoặc dữ liệu cá nhân không cần thiết. Dùng evidence ID để người có quyền tra cứu bản gốc khi cần.

## 32. Retention và legal hold

Evidence có thể cần giữ lâu hơn log vận hành thông thường để phục vụ điều tra, kiểm toán hoặc nghĩa vụ pháp lý. Tuy nhiên, không nên giữ vô thời hạn mặc định.

Mỗi incident nên có:

- Retention class.
- Retention start event.
- Expiry date hoặc review date.
- Legal hold flag và owner.
- Backup/replica locations.
- Approved deletion process.
- Audit record khi gia hạn hoặc xóa.

Legal hold phải chặn cleanup tự động. Khi hold được gỡ, retention policy tiếp tục từ trạng thái được ghi nhận, không tự xóa ngay mà không qua kiểm tra.

## 33. Xóa evidence khi hết hạn

Xóa evidence cần xem xét mọi bản sao:

- Original evidence store.
- Preservation copy.
- Working copy.
- Transfer staging.
- Backup và snapshot.
- Analyst workstation.
- Temporary extraction directory.
- Report attachment hoặc ticket.
- Replica và archive.

Files.delete chỉ xóa directory entry theo semantics filesystem, không chứng minh dữ liệu đã bị ghi đè trên thiết bị hoặc biến mất khỏi snapshot. Với evidence mã hóa riêng theo incident, cryptographic erasure có thể là một phần của quy trình nếu mọi bản sao key được quản lý và hủy đúng cách.

Giữ deletion record gồm Evidence ID, scope, thời điểm, policy và người/automation thực hiện; không lưu lại payload đã xóa.

## 34. Khi phát hiện secret trong evidence

Nếu phát hiện token, key hoặc password trong log/dump:

1. Hạn chế quyền truy cập artifact.
2. Ghi nhận finding bằng Evidence ID, không copy secret vào ticket.
3. Xác định secret type, owner và phạm vi sử dụng.
4. Thu hồi hoặc rotate credential theo incident plan.
5. Kiểm tra log collector, backup và các bản copy.
6. Tạo redacted working copy cho phân tích thông thường.
7. Giữ original theo evidence policy.
8. Xác định retention và legal hold.
9. Theo dõi các lần sử dụng credential bất thường nếu có dữ liệu audit.

Không xóa original ngay chỉ vì nó chứa secret; việc đó có thể phá evidence. Cô lập và giới hạn quyền trước, sau đó xử lý theo incident response.

## 35. Quy trình xử lý evidence end-to-end

Một workflow có thể gồm:

~~~text
Incident declared
       |
       v
Define scope + data classification
       |
       v
Acquire source snapshot / artifacts
       |
       v
Hash + metadata + custody record
       |
       v
Restricted original evidence store
       |
       +----> Verified preservation copy
       |
       +----> Redacted working copy
                    |
                    v
             Controlled analysis
                    |
                    v
             Reviewed findings
                    |
                    v
             Retention / legal hold
                    |
                    v
             Approved disposition
~~~

Mỗi bước có owner, trạng thái và audit event. Không để một script thu thập vừa sửa source, vừa redact, vừa upload mà không có bản gốc và manifest độc lập.

## 36. Java: so sánh digest

Khi nhận evidence, so sánh digest đã tính với giá trị từ manifest đã xác thực:

~~~java
import java.security.MessageDigest;

static boolean digestMatches(byte[] expected, byte[] actual) {
    return expected != null
        && actual != null
        && MessageDigest.isEqual(expected, actual);
}
~~~

MessageDigest.isEqual hỗ trợ so sánh digest theo cách giảm rò rỉ qua timing so với vòng lặp tự viết thông thường. Điều này không thay thế việc xác thực manifest hoặc chữ ký. Expected digest phải đến từ nguồn tin cậy.

## 37. Java: đặt tên artifact không lộ dữ liệu

Không dùng email, phone hoặc customer name trong tên evidence file. Dùng Evidence ID và Artifact ID do collector cấp:

~~~text
evidence/
  INC-2026-0042/
    EV-00017/
      ART-0001.bin
      ART-0002.bin
      manifest.json
      custody.jsonl
~~~

Mapping từ Artifact ID sang source path nhạy cảm được giữ trong manifest có quyền hạn phù hợp. Không đưa raw source path vào URL chia sẻ hoặc log không được bảo vệ.

## 38. Kiểm tra trước khi phát hành evidence bundle

Checklist trước khi chia sẻ:

- Đúng incident và scope.
- Original evidence được giữ nguyên.
- Hash được xác minh.
- Manifest có schema/version và signature hoặc integrity control phù hợp.
- Chain of custody không có khoảng trống.
- Không có artifact ngoài phạm vi.
- Secret và PII đã được đánh giá.
- Redaction được thực hiện trên working copy.
- Bundle không chứa key hoặc credential.
- Recipient và purpose đã được xác định.
- Transfer channel được mã hóa và xác thực.
- Quyền truy cập có expiry.
- Receiver xác minh hash.
- Retention và deletion owner đã rõ.

Nếu một bước chưa đạt, giữ bundle trong quarantine và không chia sẻ như evidence đã xác minh.

## 39. Kiểm thử quy trình evidence

Nên kiểm thử định kỳ:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Source thay đổi trong lúc capture | Phát hiện snapshot không ổn định hoặc dùng snapshot/pin |
| Copy bị truncate | Byte count/hash mismatch |
| Artifact bị sửa sau capture | Hash verification fail |
| Manifest bị sửa | Signature/integrity validation fail |
| Secret xuất hiện trong raw log | Original bị giới hạn quyền; redacted copy không còn secret |
| Symlink trỏ ngoài root | Collector từ chối hoặc ghi nhận theo policy |
| Transfer bị gián đoạn | Resume an toàn hoặc transfer failed |
| Receiver nhận sai bytes | Quarantine, không đưa vào analysis |
| User không có quyền đọc original | Access denied và audit event |
| Legal hold bật | Cleanup bị chặn |
| Retention hết hạn | Chỉ xóa sau approval/policy check |
| Backup còn bản copy | Deletion workflow nhận diện mọi replica |
| Redaction thay đổi bytes | Digest mới được ghi, original digest giữ nguyên |

Test cả quyền OS/ACL, KMS và transfer provider trên môi trường thực tế; unit test trong memory không chứng minh được permission của volume production.

## 40. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Redact trực tiếp original | Mất khả năng xác minh | Giữ original, redact working copy |
| Thu thập toàn bộ thư mục | Tăng phạm vi lộ dữ liệu | Scope theo câu hỏi điều tra |
| Chỉ hash mà không bảo vệ manifest | Attacker sửa cả file và digest | Ký/bảo vệ manifest |
| Ghi raw token vào ticket | Tạo bản sao secret mới | Dùng Evidence ID và error code |
| Đưa heap dump vào chat | Lộ plaintext/key trong memory | Restricted evidence store |
| Dùng source path làm tên artifact | Lộ PII và topology | Opaque Artifact ID |
| Copy file khi writer đang chạy | Evidence không nhất quán | Snapshot, pin hoặc freeze |
| Bỏ clock metadata | Timeline sai | Ghi timezone, skew và sequence |
| Chia sẻ bundle không expiry | Truy cập kéo dài | Least privilege và time-bound access |
| Gửi key cùng ciphertext | Mất tác dụng mã hóa | Kênh key riêng |
| Bỏ qua backup/replica khi xóa | Dữ liệu còn tồn tại | Inventory toàn bộ copies |
| Xem delete là secure erase | Cam kết sai | Nêu rõ media/snapshot semantics |
| Không có chain of custody | Không biết ai đã xử lý | Custody log và audit |
| Dùng hash thường cho PII thấp entropy | Có thể dò ngược | HMAC/tokenization |

## 41. Quy trình triển khai

Khi xây dựng quy trình bảo vệ bằng chứng sự cố:

1. Xác định câu hỏi điều tra, phạm vi và thời gian.
2. Phân loại dữ liệu và xác định artifact tối thiểu.
3. Chọn snapshot/pin/freeze để bảo toàn consistency.
4. Thu thập original vào vùng hạn chế quyền.
5. Tính hash, byte count và metadata ngay khi capture.
6. Tạo manifest và custody record được bảo vệ.
7. Xác minh integrity/authenticity trước phân tích.
8. Tạo preservation copy và working copy có liên kết tới original.
9. Redact hoặc pseudonymize trên working copy.
10. Chia quyền theo role và audit mọi lần truy cập.
11. Chia sẻ qua kênh encrypted/authenticated và xác minh phía nhận.
12. Áp dụng retention/legal hold cho mọi bản sao.
13. Khi kết thúc, cleanup theo disposition đã duyệt và giữ deletion audit.

## Checklist thiết kế

Trước khi đưa evidence vào quy trình vận hành, hãy xác nhận:

- Mục tiêu điều tra và scope có được ghi rõ không?
- Artifact có chứa secret, PII hoặc dữ liệu suy luận nhạy cảm không?
- Original có được giữ nguyên và tách khỏi working copy không?
- Snapshot capture có consistency semantics rõ không?
- Hash được tính lúc capture và lúc nhận không?
- Manifest có integrity/authenticity protection không?
- Chain of custody ghi đủ actor, time, transfer và transform không?
- Timestamp có timezone, clock source và skew không?
- Sequence/LSN/correlation ID có được giữ để tái dựng thứ tự không?
- Dump/config/backup có access policy riêng không?
- Redaction không làm thay đổi original không?
- Pseudonymization có key/scope được quản lý không?
- Evidence store có encryption, least privilege và audit không?
- Transfer có recipient, expiry và receiver verification không?
- Legal hold có chặn cleanup tự động không?
- Retention bao phủ working copy, staging, backup và replica không?
- Secret lộ trong evidence có quy trình revoke/rotate không?
- Restore và evidence verification đã được rehearsal chưa?

## Kết luận

Bằng chứng sự cố thường chứa dữ liệu nhạy cảm vì nó phản ánh hoạt động thực tế của ứng dụng, file store, người dùng và process. Thu thập thiếu có thể làm mất khả năng điều tra; thu thập quá rộng hoặc chia sẻ không kiểm soát có thể gây rò rỉ dữ liệu mới.

Giữ original evidence bất biến trong vùng được bảo vệ, tính hash ngay khi capture, ghi manifest và chain of custody, rồi tạo working copy riêng để phân tích và redaction. Hash cần được neo vào manifest hoặc signature đáng tin cậy; timestamp cần đi cùng timezone, clock skew và sequence; backup, dump và log cần access policy riêng.

Quy trình chỉ hoàn tất khi biết ai đã thu thập và truy cập artifact, bản nào đã được redacted, ai đã nhận, bản sao nào còn tồn tại và khi nào được phép xóa. Khi evidence được bảo toàn, tối thiểu hóa, mã hóa, kiểm soát truy cập và quản lý retention xuyên suốt vòng đời, nhóm vận hành có thể điều tra đáng tin cậy mà không mở rộng phạm vi lộ dữ liệu.

