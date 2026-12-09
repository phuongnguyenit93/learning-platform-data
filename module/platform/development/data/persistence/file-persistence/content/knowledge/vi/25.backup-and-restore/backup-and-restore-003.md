# Tạo bản sao lưu nhất quán khi ứng dụng vẫn hoạt động

Sao lưu một kho dữ liệu đang được sử dụng khó hơn việc sao chép từng file. Trong lúc backup, writer có thể append record, cập nhật index, thay manifest, rotate segment hoặc publish snapshot mới. Nếu công cụ sao chép các file ở những thời điểm khác nhau, bản backup có thể chứa data từ generation này nhưng index hoặc manifest từ generation khác. Từng file có thể đọc được riêng lẻ, nhưng toàn bộ bản sao không đại diện cho một trạng thái hợp lệ của store.

Backup nhất quán cần một điểm chụp logic xác định. Tại điểm đó, ứng dụng xác định generation, sequence hoặc log position cần bảo toàn; giữ các file liên quan không bị thay đổi hoặc thu hồi trong lúc sao chép; sao chép đủ thành phần; xác minh nội dung; rồi mới công bố backup là hoàn chỉnh. Writer có thể tiếp tục xử lý request trong phần lớn thời gian backup nếu kiến trúc hỗ trợ snapshot bất biến hoặc filesystem snapshot.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, backup cần phối hợp với Path, Files, record format, append-only log, index, manifest, atomic publication, durability, khóa liên tiến trình và crash recovery. Bài học này trình bày cách tạo backup online nhất quán, cách tránh race với writer, và cách chứng minh một backup có thể phục hồi.

## 1. Backup nhất quán có nghĩa gì?

Một backup nhất quán phải chứa các thành phần tương ứng với cùng một trạng thái logic của store. Ví dụ:

- Manifest trỏ đến generation dữ liệu cụ thể.
- Snapshot chứa trạng thái đã áp dụng đến một sequence xác định.
- Index trỏ đến đúng segment và offset tồn tại trong snapshot/log.
- WAL hoặc append-only log chứa các transaction cần replay sau checkpoint.
- Metadata lưu schema version, format version và checksum tương ứng.

Không nhất thiết mọi file phải được copy cùng một nanosecond. Điều quan trọng là tập file được chọn phải tương đương với một trạng thái có thể phục hồi theo protocol.

## 2. Phân biệt các mức nhất quán

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| File-copy consistency | Từng file được copy hoàn chỉnh theo một thời điểm riêng | Copy từng file đang thay đổi, không có coordination |
| Crash consistency | Backup tương đương trạng thái filesystem sau một crash có thể xảy ra | Filesystem snapshot tại một thời điểm |
| Application consistency | Ứng dụng đã flush và chốt transaction boundary trước khi chụp | Checkpoint và manifest được pin |
| Transaction consistency | Tất cả transaction được backup nằm ở ranh giới commit hợp lệ | Snapshot sequence N cộng WAL sau N |

Copy từng file độc lập có thể chỉ đạt mức đầu tiên. Một filesystem snapshot có thể cung cấp crash-consistent view theo semantics của storage, nhưng chưa chắc application-consistent nếu ứng dụng chưa flush buffer hoặc chưa ghi metadata commit. Muốn transaction consistency, cần phối hợp với journal hoặc snapshot protocol của ứng dụng.

## 3. Vì sao copy từng file khi writer đang chạy có thể sai?

Giả sử store có ba file:

~~~text
manifest.json -> generation 12
data-12.seg
index-12.idx
~~~

Writer đang tạo generation 13:

~~~text
1. Write data-13.seg
2. Write index-13.idx
3. Force both files
4. Replace manifest to point at generation 13
5. Retire generation 12 later
~~~

Nếu backup copy manifest sau bước 4 nhưng copy data/index trước khi chúng được hoàn tất, backup có thể trỏ đến file chưa đầy đủ. Nếu backup copy manifest trước bước 4 nhưng sau đó chỉ lấy các file generation 13, backup cũng không có tập thành phần phù hợp.

Vấn đề không nằm ở tốc độ copy mà ở việc thiếu một consistency point và thiếu pin giữ generation cần thiết.

## 4. Các chiến lược backup online

| Chiến lược | Cách hoạt động | Điều kiện chính |
|---|---|---|
| Quiesce ngắn | Tạm dừng writer, flush, chốt metadata, copy hoặc pin snapshot rồi mở writer | Có thể chấp nhận pause ngắn |
| Immutable generations | Writer tạo segment/snapshot mới; backup pin generation đã commit rồi copy file bất biến | Store có manifest/generation và retention |
| Filesystem snapshot | Storage tạo snapshot copy-on-write của volume | Filesystem/storage hỗ trợ snapshot và ứng dụng đã flush theo protocol |
| WAL plus checkpoint | Chụp snapshot tại sequence N, giữ log sau N để replay | Log có sequence, commit marker và retention |
| Online backup API | Ứng dụng cấp backup view nhất quán và giữ resource trong suốt quá trình copy | Có API pin/lease và lifecycle rõ |

Có thể kết hợp các cách. Ví dụ quiesce writer trong thời gian ngắn để chốt checkpoint và manifest, sau đó tiếp tục ghi trong khi backup copy các immutable generation đã pin.

## 5. Chọn consistency point

Một consistency point nên có định danh ổn định, chẳng hạn:

~~~text
backupId: backup-2026-12-09-001
storeId: orders-store
generation: 42
checkpointSequence: 918240
walStartSequence: 918241
schemaVersion: 7
manifestVersion: 3
~~~

Các giá trị trên phải đến từ metadata đã commit, không tự suy ra bằng cách đọc mtime hoặc lấy kích thước file. Backup manifest cần mô tả chính xác những artifact thuộc snapshot và khoảng WAL cần thiết để restore.

Nếu store có nhiều partition, consistency point có thể là vector sequence thay vì một số duy nhất. Khi đó cần quy định snapshot barrier để các partition phản ánh một trạng thái giao dịch tương thích.

## 6. Phối hợp writer để chốt điểm backup

Một quy trình có thể dùng backup barrier:

1. Đăng ký yêu cầu backup và cấp backup ID.
2. Ngăn writer retire hoặc xóa generation cũ trong thời gian tạo snapshot.
3. Chờ các transaction đang ghi đạt commit boundary.
4. Force journal/WAL theo durability policy.
5. Chốt checkpoint sequence và manifest version.
6. Pin generation, segment, index và log range cần thiết.
7. Ghi backup-start metadata bền vững nếu protocol yêu cầu.
8. Thả barrier để writer tiếp tục ghi.
9. Copy các artifact đã pin sang backup staging.
10. Verify checksum, size, sequence và dependency.
11. Publish backup manifest/complete marker.
12. Release pin khi backup đã được công bố hoặc bị hủy.

Barrier chỉ cần giữ đến khi có snapshot view bất biến hoặc pin an toàn. Nếu phải giữ writer pause trong suốt thời gian copy file lớn, latency của ứng dụng sẽ tăng theo thời gian backup.

## 7. Pin generation để writer tiếp tục hoạt động

Immutable generation giúp backup online:

~~~text
Current manifest
      |
      v
Generation 42 (committed, immutable) <--- backup pins this
      |
      +---- writer publishes generation 43
      |
      +---- readers may still use generation 42
~~~

Khi backup pin generation 42, cleanup không được xóa segment hoặc index thuộc generation đó. Writer có thể publish generation 43 và tiếp tục ghi, trong khi backup copy generation 42. Sau khi backup complete hoặc abort, pin được release.

Pin có thể là reference count bền vững, lease có fencing token hoặc backup registry. Nếu pin chỉ nằm trong RAM, crash có thể làm mất thông tin backup đang dùng file. Recovery cần biết backup job nào còn hiệu lực hoặc phải kiểm tra artifact staging trước khi thu hồi.

## 8. WAL và checkpoint

Với store dùng write-ahead log, backup thường kết hợp snapshot với một đoạn log:

~~~text
Snapshot at sequence N
        |
        v
WAL records N+1 ... M
        |
        v
Restore snapshot N, replay committed WAL through M
~~~

Snapshot phải đại diện chính xác trạng thái đã áp dụng đến N. Backup phải giữ mọi log record cần thiết sau N đến high-water mark M. Chỉ copy file WAL đang hoạt động mà không xác định boundary có thể lấy thiếu record hoặc lấy một phần record đang ghi.

WAL record cần framing, sequence, transaction ID và commit marker. Khi restore, chỉ replay transaction có commit evidence hợp lệ. Không replay tail chưa commit chỉ vì byte của nó xuất hiện trong backup.

## 9. Xác định high-water mark

High-water mark M là sequence cuối cùng được đưa vào backup theo policy. Một giao thức:

1. Force WAL để tất cả commit đến điểm chụp đã đạt durability.
2. Đọc committed sequence từ journal hoặc transaction coordinator.
3. Chọn M không vượt quá sequence liên tục đã commit.
4. Ghi M vào backup metadata.
5. Pin WAL segment chứa các record cần thiết sau checkpoint.
6. Copy các segment cần thiết đến M.
7. Kiểm tra sequence continuity và commit marker khi verify.

Nếu log có sequence gap hoặc transaction nhiều record, high-water mark cần nằm ở ranh giới transaction hợp lệ. Không cắt giữa transaction chỉ vì đạt một byte limit.

## 10. Full backup, incremental backup và point-in-time recovery

| Kiểu | Nội dung | Restore |
|---|---|---|
| Full backup | Snapshot đầy đủ của store tại consistency point | Khôi phục trực tiếp snapshot, sau đó replay log nếu được kèm |
| Incremental backup | Những segment/block thay đổi kể từ backup nền | Cần full base và chuỗi incremental đúng thứ tự |
| WAL archive | Các log segment đã đóng và xác minh | Replay từ checkpoint đến recovery target |
| Point-in-time recovery | Snapshot cộng log đến thời điểm/sequence được chọn | Replay đến transaction boundary mong muốn |

Incremental backup phải ghi rõ base backup ID và dependency chain. Nếu thiếu một incremental segment, restore chain không hoàn chỉnh. Không xóa full backup nền khi incremental còn phụ thuộc vào nó.

## 11. Filesystem snapshot không tự đảm bảo application consistency

Filesystem hoặc volume snapshot có thể chụp nhiều file cùng một điểm thời gian theo khả năng storage. Tuy nhiên ứng dụng có thể đang:

- Giữ byte trong buffer chưa được force.
- Ghi payload nhưng chưa ghi commit marker.
- Cập nhật data file nhưng chưa cập nhật manifest.
- Thay index và snapshot theo nhiều bước.

Trước khi tạo filesystem snapshot, nên yêu cầu ứng dụng flush hoặc freeze theo protocol, chốt commit sequence, rồi mới snapshot. Nếu không thể phối hợp, backup cần được coi là crash-consistent và restore phải chạy recovery đầy đủ.

Không giả định snapshot của một volume đồng nghĩa snapshot nhất quán giữa nhiều volume hoặc nhiều filesystem. Nếu store trải trên nhiều volume, cần barrier hoặc cơ chế snapshot group được storage hỗ trợ.

## 12. Java API không tự cung cấp snapshot toàn filesystem

Java NIO cung cấp Files.copy, FileChannel và các thao tác path, nhưng không có API chuẩn đa nền tảng để tạo snapshot filesystem nhất quán. Snapshot storage thường cần API của hệ điều hành, volume manager, cloud provider hoặc filesystem cụ thể.

Nếu dùng provider riêng:

- Ghi rõ capability và version.
- Xác định snapshot có crash-consistent hay application-consistent.
- Xác định snapshot có atomic trên tất cả volume hay không.
- Kiểm tra lifecycle, quota và retention.
- Kiểm tra cách release snapshot khi backup thất bại.

Khi không có filesystem snapshot, ứng dụng có thể tạo backup view bằng immutable generation và manifest pin.

## 13. Copy immutable files bằng Java NIO

Ví dụ sau giả định BackupView đã pin một generation bất biến và cung cấp danh sách file tương đối an toàn. Nó copy từng file sang staging directory, force file đích và tính SHA-256 để xác minh:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record FileDigest(Path relativePath, long size, String sha256) {}

static FileDigest copyAndVerify(
        Path source,
        Path stagingRoot,
        Path relativePath,
        long expectedSize,
        String expectedSha256) throws IOException {

    if (expectedSize < 0
            || expectedSha256 == null
            || !expectedSha256.matches("[0-9a-fA-F]{64}")) {
        throw new IOException("Metadata size/SHA-256 nguồn không hợp lệ");
    }

    Path root = stagingRoot.toAbsolutePath().normalize();
    Path safeRelative = relativePath.normalize();
    if (relativePath.isAbsolute()
            || safeRelative.toString().isEmpty()
            || safeRelative.startsWith("..")) {
        throw new IOException("Backup path tương đối không hợp lệ");
    }

    Path target = root.resolve(safeRelative).normalize();
    if (target.equals(root) || !target.startsWith(root)) {
        throw new IOException("Backup path thoát khỏi staging root");
    }
    Files.createDirectories(target.getParent());

    long total = 0;
    boolean created = false;
    try {
        OutputStream out = Files.newOutputStream(
                target,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
        created = true;
        try (out;
             InputStream in = Files.newInputStream(
                     source, LinkOption.NOFOLLOW_LINKS)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = in.read(buffer)) != -1) {
                out.write(buffer, 0, count);
                total = Math.addExact(total, count);
            }
        }

        try (FileChannel channel = FileChannel.open(
                target, StandardOpenOption.WRITE)) {
            channel.force(true);
        }

        if (total != expectedSize || Files.size(target) != expectedSize) {
            throw new IOException("Kích thước file backup không khớp manifest");
        }
        String actualSha256 = sha256(target);
        if (!actualSha256.equalsIgnoreCase(expectedSha256)) {
            throw new IOException("SHA-256 file backup không khớp manifest");
        }

        return new FileDigest(
                safeRelative,
                total,
                actualSha256);
    } catch (IOException | RuntimeException | Error failure) {
        if (created) {
            try {
                Files.deleteIfExists(target);
            } catch (IOException | RuntimeException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}

static String sha256(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException("JDK thiếu SHA-256", exception);
    }

    try (InputStream in = Files.newInputStream(
            file, LinkOption.NOFOLLOW_LINKS)) {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = in.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

Ví dụ yêu cầu Java 17 trở lên do dùng record và HexFormat. Caller truyền expectedSize và expectedSha256 lấy từ manifest nguồn đã được xác minh. Hàm copy file từ generation đã pin, force file đích, đọc lại file đích để kiểm tra size và SHA-256, rồi mới trả kết quả. Staging root phải do backup process kiểm soát, không cho principal không tin cậy tạo symlink trong các thư mục con. Hàm chỉ tạo target mới, không ghi đè file có sẵn; nếu copy, force hoặc verify lỗi, nó xóa target do chính lần gọi này tạo và gắn lỗi cleanup vào exception gốc.

## 14. Vì sao copy file đang thay đổi không tạo snapshot?

Giả sử Files.copy bắt đầu khi file có nội dung A, rồi writer thay đổi file thành B trong khi copy. Kết quả có thể phụ thuộc thời điểm đọc từng vùng; API copy không cam kết chụp snapshot nguyên tử của file đang thay đổi.

Các lựa chọn an toàn:

- Pin file immutable để source không đổi trong lúc copy.
- Giữ read/write lock thích hợp trong suốt copy.
- Dùng filesystem snapshot.
- Dùng snapshot API do ứng dụng cung cấp.

Không dựa vào việc copy nhanh hơn tốc độ writer để kết luận kết quả nhất quán.

## 15. Tạo backup staging và publish khi hoàn tất

Backup không nên được đánh dấu hoàn chỉnh ngay khi bắt đầu copy. Tạo một thư mục staging riêng:

~~~text
backups/
  .backup-001.staging/
      data/
      index/
      wal/
      backup-manifest.json
      checksums.txt
  backup-001/
      COMPLETE
~~~

Quy trình:

1. Tạo staging directory với quyền truy cập phù hợp.
2. Copy toàn bộ artifact cần thiết.
3. Force file data và metadata.
4. Ghi backup manifest và checksum list.
5. Force manifest.
6. Verify mọi file, size, digest và dependency.
7. Ghi COMPLETE marker hoặc publish directory bằng atomic move theo provider.
8. Chỉ sau đó mới báo backup thành công.

Nếu crash trước COMPLETE, backup chưa được công bố và phải được recovery kiểm tra. Nếu publish directory bằng atomic move, staging và destination cần cùng filesystem và provider phải hỗ trợ atomic move. Directory durability sau rename cần được xem xét theo nền tảng.

## 16. Backup manifest

Manifest cần mô tả đủ để restore độc lập:

~~~json
{
  "backupFormatVersion": 1,
  "backupId": "backup-2026-12-09-001",
  "storeId": "orders-store",
  "createdAt": "2026-12-09T04:00:00Z",
  "consistency": {
    "generation": 42,
    "checkpointSequence": 918240,
    "walHighWaterMark": 920100
  },
  "schemaVersion": 7,
  "files": [
    {
      "path": "data/snapshot-42.dat",
      "size": 8192,
      "sha256": "..."
    },
    {
      "path": "index/index-42.idx",
      "size": 2048,
      "sha256": "..."
    }
  ],
  "complete": true
}
~~~

Đây là ví dụ cấu trúc. Manifest thực tế cần ghi format version, backup type, base backup ID nếu incremental, encryption metadata, WAL segment range, tool/application compatibility và checksum algorithm. Trường complete chỉ được công bố sau khi toàn bộ verification thành công.

## 17. Force và durability của backup

Copy trả về thành công không tự chứng minh backup bền vững qua mất điện. Với file backup:

- Ghi hết byte.
- Force file data.
- Ghi và force manifest/checksum.
- Publish backup theo protocol.
- Xem xét durability của directory entry.
- Với remote/object storage, dùng semantics commit/versioning của provider.

FileChannel.force(true) áp dụng cho file channel đó; nó không tự force mọi file trong thư mục và không bảo đảm directory metadata trên mọi nền tảng. Cần đồng bộ từng artifact theo policy và dùng storage API phù hợp cho directory/object publication.

## 18. Kiểm tra checksum và tính toàn vẹn

Checksum nên được tính cho từng file hoặc segment và được lưu trong manifest. Khi verify:

1. So sánh file size.
2. Tính lại digest từ byte đã đọc.
3. So sánh digest với metadata backup đã được bảo vệ.
4. Kiểm tra format header và schema version.
5. Kiểm tra sequence continuity của WAL.
6. Kiểm tra manifest không tham chiếu file thiếu.

SHA-256 giúp phát hiện thay đổi nội dung; nó không xác thực nguồn backup nếu attacker có thể sửa cả file lẫn manifest. Nếu cần authenticity, ký manifest hoặc dùng MAC với key được bảo vệ.

## 19. Backup encryption và access control

Backup thường tập trung nhiều dữ liệu nhạy cảm trong một artifact lớn. Bảo vệ backup:

- Mã hóa trước khi ghi lên nơi lưu trữ không tin cậy hoặc theo policy.
- Bảo vệ key riêng với backup data.
- Hạn chế quyền đọc/ghi/xóa backup.
- Dùng immutable hoặc object lock nếu cần chống xóa/sửa.
- Không đưa secret vào tên file hoặc log.
- Quản lý rotation key và metadata version.
- Bảo vệ staging directory và temporary backup giống dữ liệu nguồn.

Nếu dùng encryption, manifest phải mô tả algorithm, key ID, nonce/IV metadata và version cần thiết để restore. Không lưu key plaintext trong cùng backup.

## 20. Backup ở filesystem khác hoặc host khác

Backup nằm cùng disk với source không bảo vệ được khi disk hoặc volume hỏng. Tối thiểu cần một bản sao trên failure domain khác theo yêu cầu RPO/RTO.

Khi copy qua mạng:

- Dùng transport có xác thực và mã hóa.
- Retry theo chunk hoặc object với checksum.
- Không đánh dấu complete trước khi remote storage xác nhận commit.
- Dùng upload ID/version để tránh nhầm artifact chưa hoàn tất.
- Xác minh remote object bằng checksum do provider hỗ trợ hoặc đọc lại.
- Giữ source snapshot pin đến khi remote copy được xác minh.

Không giả định upload stream đã đóng nghĩa là remote object đã bền vững. Dùng API commit/multipart completion và durability contract của provider.

## 21. Giữ log và generation trong khi backup

Backup job có thể chạy lâu. Trong thời gian đó, compaction hoặc retention có thể muốn xóa segment cũ. Cần pin dependency:

- Snapshot generation.
- Index generation tương ứng.
- WAL từ checkpoint đến high-water mark.
- Schema/format metadata và encryption metadata.
- Backup base nếu đây là incremental chain.

Chỉ release pin sau khi backup đã được verify và công bố hoặc đã abort an toàn. Nếu process crash, pin phải có cách recovery; ví dụ backup registry bền vững với lease/epoch và cleanup kiểm tra trạng thái job.

## 22. Backup bị gián đoạn và resume

Một backup job nên có state machine:

~~~text
REQUESTED
   |
   v
SNAPSHOT_PINNED
   |
   v
COPYING
   |
   v
VERIFYING
   |
   +---- failure ----> FAILED / QUARANTINED
   |
   v
PUBLISHED
   |
   v
PIN_RELEASED
~~~

Metadata job lưu backup ID, source generation, checkpoint, file list, completed chunks và checksum. Khi resume, xác minh lại những chunk đã copy; không chỉ tin vào cờ completed trong RAM.

Nếu snapshot pin đã hết hạn hoặc source generation bị thu hồi, không tiếp tục copy từ source khác rồi ghép vào cùng backup. Hãy tạo consistency point mới và backup ID mới.

## 23. Restore là phép thử cuối cùng của backup

Backup chỉ hữu ích nếu restore được. Một quy trình kiểm tra:

1. Chọn backup ID và xác minh manifest.
2. Kiểm tra đủ file và checksum.
3. Giải mã nếu backup được mã hóa.
4. Khôi phục vào thư mục cô lập, không ghi đè production.
5. Đọc snapshot theo format/schema version.
6. Replay WAL từ checkpoint đến high-water mark.
7. Chạy integrity scan trên record, index và manifest.
8. Xác minh số record, sequence và invariant nghiệp vụ.
9. Chạy smoke test đọc/ghi trên bản restore.
10. Đo thời gian restore và ghi lại kết quả.

Chỉ kiểm tra backup file tồn tại hoặc checksum khớp là chưa đủ. Restore test phát hiện dependency thiếu, schema không tương thích, key không có, log gap và lỗi quy trình.

## 24. RPO và RTO

Hai mục tiêu vận hành cần được định nghĩa:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, thường biểu diễn bằng thời gian hoặc sequence.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.

Backup full hàng ngày có thể không đáp ứng RPO vài phút nếu không archive WAL thường xuyên. Incremental/WAL archive có thể giảm RPO nhưng tăng độ phức tạp restore. Snapshot lớn có thể giảm thời gian replay nhưng tốn storage và thời gian tạo.

Đo RPO thực tế từ backup gần nhất đã verify, không từ backup job mới bắt đầu. Đo RTO bằng restore drill với dữ liệu và hạ tầng gần production.

## 25. Retention và xóa backup cũ

Retention cần giữ dependency chain:

- Incremental backup không được giữ nếu base backup đã bị xóa.
- WAL archive không được xóa khi còn backup cần replay qua đoạn đó.
- Encryption key không được retire trước khi hết backup cần key.
- Snapshot source pin không được release trước khi backup copy được xác minh.
- Backup đang được restore hoặc audit không được cleanup.

Trước khi xóa backup, xác định backup nào là base, backup nào phụ thuộc, WAL range nào cần thiết và policy pháp lý nào áp dụng. Cleanup backup cũng cần journal/audit và idempotency.

## 26. Quan sát backup online

Theo dõi:

- Backup duration và throughput.
- Snapshot/generation đang pin.
- Writer pause duration.
- Số file và tổng bytes được copy.
- Checksum/verification failures.
- WAL high-water mark và archive lag.
- Queue/storage pressure do backup.
- Số backup incomplete/failed.
- Dung lượng staging và retention.
- Kết quả restore drill, RPO và RTO thực tế.

Backup có thể cạnh tranh I/O với workload chính. Có thể throttle copy, giới hạn concurrency hoặc dùng snapshot storage để giảm ảnh hưởng. Đừng để backup job giữ pin vô thời hạn nếu bị treo; lease phải có recovery và fencing an toàn.

## 27. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Copy từng file không coordination | Data/index/manifest thuộc các thời điểm khác nhau | Consistency point và pin generation |
| Chỉ chụp filesystem mà không flush ứng dụng | Snapshot có thể chứa transaction dở | Application flush/freeze hoặc recovery-aware restore |
| Copy file đang bị writer sửa | Nội dung copy không đại diện snapshot | Immutable source, lock hoặc filesystem snapshot |
| Không pin WAL/segment | Retention xóa dữ liệu cần cho restore | Backup registry và dependency pin |
| Chỉ copy snapshot, bỏ log sau checkpoint | Mất các transaction đã commit sau snapshot | Archive WAL đến high-water mark |
| Publish backup trước verify | Consumer dùng backup thiếu/hỏng | Staging, digest verify, complete marker |
| Force một file rồi nghĩ cả thư mục đã bền vững | Manifest/directory entry có thể chưa durable | Force từng file và publish theo provider |
| Checksum không được bảo vệ | Attacker sửa cả data và checksum | MAC hoặc signed manifest |
| Không thử restore | Backup có thể không dùng được | Restore drill định kỳ |
| Xóa base backup hoặc WAL quá sớm | Incremental/PITR chain bị đứt | Dependency-aware retention |

## 28. Kiểm thử backup nhất quán khi ứng dụng hoạt động

Các test nên bao gồm:

1. Writer append liên tục trong khi backup pin generation.
2. Manifest đổi generation trong lúc copy; backup vẫn tham chiếu generation đã pin.
3. Index và data luôn cùng generation/checkpoint.
4. WAL high-water mark nằm ở transaction boundary.
5. Compaction cố xóa segment đang được backup pin thì phải defer.
6. Crash sau snapshot pin trước copy.
7. Crash giữa copy và resume job theo backup ID.
8. Crash sau verify trước publish; backup chưa được coi là complete.
9. Checksum sai hoặc file thiếu khiến backup fail.
10. WAL segment thiếu làm verification fail.
11. Snapshot filesystem được tạo khi ứng dụng flush/freeze theo protocol.
12. Filesystem snapshot không hỗ trợ group nhiều volume được phát hiện.
13. Remote upload bị ngắt trước commit; không publish complete.
14. Restore full backup cộng WAL đến high-water mark.
15. Incremental chain thiếu base bị từ chối.
16. Key mã hóa thiếu hoặc sai được phát hiện trước khi restore.
17. Restore vào môi trường cô lập không sửa source backup.
18. RPO/RTO đo được trong restore drill.
19. Backup cleanup không xóa artifact đang được restore.
20. Backup job bị treo được recovery xử lý mà không thu hồi source đang dùng.

Test nên chạy khi writer đang có tải và có fault injection tại các điểm pin, copy, verify, publish và release.

## 29. Checklist triển khai

- [ ] Định nghĩa consistency level và backup consistency point.
- [ ] Chốt generation/checkpoint/high-water mark từ metadata đã commit.
- [ ] Phối hợp writer bằng barrier, lock hoặc immutable snapshot.
- [ ] Pin data, index, manifest và WAL cần thiết.
- [ ] Không copy file đang thay đổi nếu không có snapshot/lock.
- [ ] Backup manifest mô tả đầy đủ file, version, sequence và dependency.
- [ ] Copy vào staging, không công bố sớm.
- [ ] Force file data và manifest theo durability policy.
- [ ] Verify size, checksum, sequence và schema.
- [ ] Publish complete marker hoặc atomic directory move.
- [ ] Release pin sau khi publish/abort đã được xác minh.
- [ ] Mã hóa và giới hạn quyền truy cập backup.
- [ ] Retention giữ nguyên full/incremental/WAL dependency chain.
- [ ] Có restore drill và đo RPO/RTO.
- [ ] Có recovery cho backup job bị crash hoặc treo.

## 30. Tự kiểm tra

1. Vì sao copy từng file trong lúc writer hoạt động có thể tạo backup không nhất quán?
2. Crash-consistent khác application-consistent như thế nào?
3. Consistency point cần lưu generation và sequence nào?
4. Pin generation giúp writer tiếp tục hoạt động trong lúc backup ra sao?
5. Snapshot tại sequence N cần giữ WAL nào để restore?
6. Vì sao high-water mark phải nằm ở transaction boundary?
7. Files.copy có tạo snapshot nguyên tử của file đang thay đổi không?
8. Vì sao backup cần staging và complete marker?
9. Checksum khác MAC hoặc chữ ký manifest ở điểm nào?
10. Restore drill kiểm tra được những lỗi nào mà checksum không phát hiện?

Backup online nhất quán cần một consistency point được xác định bởi generation, checkpoint và log sequence; mọi data/index/manifest/WAL liên quan phải được pin hoặc snapshot theo cùng protocol. Copy vào staging, xác minh checksum và dependency, rồi mới công bố backup hoàn chỉnh. Writer có thể tiếp tục hoạt động khi source generation bất biến được giữ đủ lâu. Cuối cùng, restore drill mới chứng minh backup thực sự sử dụng được và đáp ứng RPO/RTO.
