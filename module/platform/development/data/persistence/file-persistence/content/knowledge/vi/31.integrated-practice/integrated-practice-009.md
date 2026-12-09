# Tạo bản sao lưu và phục hồi sang thư mục dữ liệu mới

Một bản sao lưu chỉ hữu ích khi có thể khôi phục thành công và mở được bằng storage engine. Sao chép từng file khi ứng dụng vẫn đang ghi có thể tạo ra một tập dữ liệu không nhất quán: manifest đã trỏ tới segment mới nhưng segment chưa được copy, journal bị cắt giữa record, hoặc checkpoint thuộc một thời điểm khác với các file dữ liệu. Vì vậy, bài thực hành này xây dựng một quy trình backup có consistency boundary, kiểm tra toàn vẹn và restore sang một thư mục dữ liệu mới.

Ta giả định ứng dụng Java lưu dữ liệu bằng nhiều file trong một storage root. Repository có manifest hoặc metadata chỉ ra generation hiện hành, journal ghi các thay đổi gần nhất và các file segment/checkpoint chứa dữ liệu. Mục tiêu là tạo một backup độc lập, xác minh được bằng SHA-256, sau đó phục hồi vào một đường dẫn mới để chạy recovery và kiểm tra trước khi chuyển ứng dụng sang dùng dữ liệu mới.

Bài thực hành ưu tiên full backup offline vì dễ hiểu và dễ kiểm chứng. Phần sau mở rộng sang online snapshot, nơi storage engine phải pin một generation nhất quán trong khi ứng dụng tiếp tục ghi. Cả hai cách đều phải tuân thủ cùng nguyên tắc: backup chỉ được công bố là hoàn tất sau khi mọi file cần thiết đã được copy và xác minh.

## 1. Kết quả cần đạt

Sau bài thực hành, ta có thể:

1. Xác định những file nào tạo nên một trạng thái repository nhất quán.
2. Dừng admission, drain writer và force dữ liệu trước khi backup offline.
3. Copy file vào một backup directory mới mà không ghi đè backup cũ.
4. Tạo manifest liệt kê relative path, kích thước và SHA-256 của từng file.
5. Đánh dấu backup hoàn tất sau khi manifest và toàn bộ payload đã được ghi.
6. Xác minh backup trước khi restore.
7. Restore sang một storage root mới, không sửa trực tiếp nguồn backup.
8. Chạy recovery/validation trên thư mục mới và so sánh với trạng thái mong đợi.
9. Chuyển ứng dụng sang thư mục mới theo quy trình có rollback.
10. Kiểm thử lỗi giữa chừng, file hỏng, thiếu file, sai manifest và restore lặp lại.

## 2. Mô hình dữ liệu của bài thực hành

Để có ví dụ cụ thể, giả sử repository có cấu trúc sau:

~~~text
data-root/
├── repository.meta
├── CURRENT
├── manifest/
│   └── generation-0042.meta
├── journal/
│   ├── journal-0007.log
│   └── journal-0008.log
├── segments/
│   ├── segment-0101.dat
│   └── segment-0102.dat
├── checkpoints/
│   └── checkpoint-0042.bin
├── tmp/
└── LOCK
~~~

Ý nghĩa:

| Thành phần | Vai trò | Backup? |
|---|---|---|
| repository.meta | Định danh store, format version và metadata cần để mở repository. | Có. |
| CURRENT | Con trỏ/generation hiện hành. | Có, nếu protocol dùng file này để chọn manifest. |
| manifest/ | Liệt kê các segment/checkpoint thuộc generation đã publish. | Có. |
| journal/ | Các transaction cần replay sau checkpoint. | Có phần journal thuộc snapshot boundary. |
| segments/ | Dữ liệu đã flush thành file bất biến. | Có các segment được manifest snapshot tham chiếu. |
| checkpoints/ | Trạng thái nền để recovery không phải replay từ đầu. | Có checkpoint được snapshot sử dụng. |
| tmp/ | File tạm chưa publish hoặc công việc dang dở. | Thường không copy; recovery xử lý orphan theo policy. |
| LOCK | File dùng làm lock liên tiến trình. | Không copy lock đang hoạt động; tạo/giành lock mới khi mở store đích. |

Đây là layout minh họa. Với repository thực tế, danh sách backup phải do storage engine cung cấp hoặc được xây dựng từ manifest và journal protocol. Không dùng thao tác quét tất cả file rồi copy tùy ý, vì thư mục có thể chứa file tạm, file cũ đã hết tham chiếu hoặc file chưa commit.

### 2.1. Chọn một consistency boundary

Giả sử manifest generation 42 tham chiếu hai segment và checkpoint 42. Journal có các record từ sequence 9001 trở đi. Backup snapshot có thể định nghĩa:

- Generation: 42.
- Checkpoint sequence: 9000.
- Journal high-watermark: 9037.
- Segment set: các segment được manifest generation 42 tham chiếu.
- Journal set: record cần thiết từ checkpoint 9000 đến và bao gồm sequence 9037.

Khi restore, repository nạp checkpoint 42 rồi replay journal đến high-watermark 9037. Không được copy manifest generation 42 nhưng bỏ journal chứa transaction đã được ACK sau checkpoint.

Nếu protocol không có sequence/high-watermark, cần dùng cơ chế tương đương do storage engine định nghĩa, chẳng hạn snapshot token hoặc transaction boundary. Không tự đoán boundary từ timestamp của file.

## 3. Hai cách tạo backup nhất quán

### 3.1. Offline backup: dừng writer trước khi copy

Đây là cách phù hợp cho bài thực hành đầu tiên:

1. Đóng admission để không nhận write mới.
2. Chờ các write đã được nhận hoàn tất hoặc được phân loại rõ.
3. Drain writer queue.
4. Force journal và metadata theo durability contract.
5. Ghi nhận manifest/generation hiện hành.
6. Đóng repository hoặc giữ exclusive lock trong suốt quá trình copy.
7. Copy tập file đã xác định vào backup staging directory.
8. Tính và ghi checksum cho từng file.
9. Ghi backup manifest và marker COMPLETE cuối cùng.
10. Verify backup; sau đó mới mở lại admission nếu repository vẫn chạy.

Offline backup đơn giản vì tập file không thay đổi trong khi copy. Nhược điểm là thời gian ngừng ghi phụ thuộc kích thước dữ liệu. Nếu cần giữ service hoạt động, phải dùng online snapshot có pinning.

### 3.2. Online backup: snapshot và pin file

Online backup không thể chỉ gọi Files.copy() trong lúc writer vẫn thay đổi file. Storage engine cần cung cấp API snapshot có semantics rõ:

- Chốt generation/sequence snapshot.
- Force các file cần thiết theo protocol.
- Trả về danh sách file bất biến và metadata của snapshot.
- Pin segment/journal cần thiết để compaction hoặc cleanup không xóa chúng trong lúc backup.
- Cho phép backup worker copy file từ snapshot.
- Release pin sau khi backup hoàn tất hoặc bị hủy.

Một snapshot API có thể có dạng:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

interface BackupSnapshot extends AutoCloseable {
    String snapshotId();
    long generation();
    long highWatermark();
    List<SnapshotFile> files();
    @Override
    void close() throws IOException; // release pins
}

record SnapshotFile(Path relativePath, long sizeBytes, String sha256) {}
~~~

Đây là interface minh họa. API thật phải đảm bảo file trong snapshot không bị sửa hoặc xóa trước khi backup đọc xong. Nếu journal vẫn đang append, snapshot có thể yêu cầu rotate journal và pin file segment đã đóng; không copy một journal file đang thay đổi mà không có cơ chế giới hạn offset.

### 3.3. So sánh

| Tiêu chí | Offline | Online snapshot |
|---|---|---|
| Độ phức tạp | Thấp hơn. | Cao hơn; cần snapshot/pinning protocol. |
| Thời gian ngừng ghi | Có. | Có thể rất ngắn. |
| Tính nhất quán | Dễ xác định khi writer đã dừng và force xong. | Phụ thuộc snapshot boundary và pinning. |
| Compaction/cleanup | Có thể dừng trong lúc copy. | Phải tôn trọng snapshot pins. |
| Phù hợp | Backup nhỏ, maintenance window, bài thực hành. | Repository lớn, yêu cầu availability cao. |

Không được gọi một bản copy file trực tiếp từ thư mục đang chạy là online backup nếu chưa có snapshot contract.

## 4. Thiết kế layout cho backup

Mỗi backup nên nằm trong một directory riêng, không tái sử dụng tên đã tồn tại:

~~~text
backup-root/
└── backup-20261209T020000Z-7f3a.../
    ├── files/
    │   ├── repository.meta
    │   ├── CURRENT
    │   ├── manifest/
    │   ├── journal/
    │   ├── segments/
    │   └── checkpoints/
    ├── backup.manifest
    └── COMPLETE
~~~

files/ chứa payload. backup.manifest mô tả backup ID, format version, generation, high-watermark và từng file. COMPLETE được tạo sau cùng, chứa checksum của backup.manifest.

Backup directory chỉ được coi là hợp lệ khi có đủ cả ba phần:

- files/ chứa đủ payload.
- backup.manifest parse được và mô tả đầy đủ payload.
- COMPLETE khớp checksum của manifest.

Nếu process crash giữa lúc copy, directory có thể còn tồn tại nhưng thiếu marker COMPLETE. Consumer phải coi đó là backup chưa hoàn tất. Không suy luận rằng backup hợp lệ chỉ vì folder có nhiều file.

### 4.1. Ví dụ định dạng manifest

Để tránh phụ thuộc JSON parser trong ví dụ Java lõi, ta dùng định dạng line-oriented đơn giản:

~~~text
FILE-BACKUP    1
backupId       7f3a1b9e-...
sourceStoreId orders-prod-01
generation     42
highWatermark  9037
createdAt      2026-12-09T02:00:00Z
entry          <base64-relative-path>  128  <sha256-hex>
entry          <base64-relative-path>  4096 <sha256-hex>
~~~

Trong file thật, các cột được phân tách bằng tab. Relative path được encode Base64 URL-safe để tên file không thể làm vỡ cấu trúc dòng. Khi parse, phải kiểm tra:

- Version manifest được hỗ trợ.
- Backup ID đúng định dạng.
- Kích thước là số không âm và nằm trong giới hạn policy.
- SHA-256 có đúng 64 ký tự hex.
- Không có relative path trùng lặp.
- Path là tương đối, không chứa . hoặc .. để thoát khỏi files/.
- Mỗi entry chỉ trỏ tới regular file; không chấp nhận symlink.
- Không có entry trỏ tới COMPLETE hoặc chính backup.manifest.

Không deserialize object Java tùy ý từ backup. Manifest là dữ liệu đầu vào có thể bị sửa; parser phải kiểm tra giới hạn số entry, độ dài dòng và path trước khi mở file.

### 4.2. Checksum của từng file và checksum của manifest

SHA-256 mỗi payload giúp phát hiện file bị thiếu, bị cắt hoặc bị thay đổi. COMPLETE giữ checksum của toàn bộ bytes trong backup.manifest, nhờ vậy restore có thể phát hiện manifest bị sửa sau khi backup hoàn tất.

Checksum không chứng minh nguồn backup là đáng tin trước một attacker có quyền thay payload và tính lại checksum. Nếu cần authenticity, ký manifest bằng private key hoặc dùng HMAC với secret được quản lý riêng. Nếu backup chứa dữ liệu nhạy cảm, mã hóa backup và quản lý encryption key ngoài backup directory.

## 5. Chuẩn bị môi trường thực hành

Tạo ba đường dẫn độc lập:

~~~text
work/
├── data-original/
├── backups/
└── data-restored/
~~~

- data-original/: repository nguồn.
- backups/: backup destination.
- data-restored/: target mới cho restore.

Trong bài thực hành, dùng thư mục tạm do test harness hoặc người chạy tạo. Không chạy thử trên data directory production. Backup destination nên ở failure domain khác với source: volume khác, máy khác hoặc object storage. Nếu source và backup nằm trên cùng một disk, lỗi disk có thể làm mất cả hai.

Kiểm tra trước:

- Backup destination có đủ dung lượng cho full copy và file tạm.
- Source repository có thể mở và pass integrity check.
- Service identity có quyền đọc source và tạo/ghi/rename file tại backup destination.
- data-restored/ chưa tồn tại hoặc đã được xác nhận là staging directory trống dành riêng cho lần restore.
- Có quyền tạo lock mới và chạy recovery trên target.

Không xóa hoặc ghi đè thư mục restore cũ để bắt đầu lại. Dùng tên staging mới có backup ID để mỗi lần thử có thể kiểm tra độc lập.

## 6. Tạo snapshot offline

Quy trình minh họa:

~~~text
RUNNING
   |
   v
CLOSE WRITE ADMISSION
   |
   v
DRAIN IN-FLIGHT WRITES
   |
   v
FORCE JOURNAL / METADATA
   |
   v
CAPTURE GENERATION + FILE SET
   |
   v
COPY + HASH FILES
   |
   v
WRITE MANIFEST
   |
   v
WRITE COMPLETE MARKER
   |
   v
VERIFY BACKUP
   |
   v
RESUME OR CLOSE SOURCE
~~~

Nếu service cần tiếp tục hoạt động sau backup, mở admission sau khi snapshot file set đã được chốt và các file được pin hoặc đảm bảo bất biến. Với offline mode đơn giản, có thể giữ service dừng đến khi copy xong.

### 6.1. Đóng admission và drain

Pseudocode:

~~~java
repository.stopAdmission();
try {
    repository.awaitInFlightWrites(deadline);
    repository.forceForBackup();
    try (BackupSnapshot snapshot = repository.createOfflineSnapshot()) {
        createBackupFrom(snapshot); // copy and verify before releasing the snapshot
    }
} finally {
    repository.resumeAdmission();
}
~~~

stopAdmission, awaitInFlightWrites, forceForBackup và createOfflineSnapshot là API của storage service, không phải method có sẵn của Java. Chúng phải dùng chung shutdown/write coordination protocol: không cho request mới lọt vào sau quiesce và không trả snapshot trước khi writer đã đạt consistency boundary.

Nếu force hoặc snapshot creation thất bại, không tiếp tục copy như thể đã có snapshot hợp lệ. Phân loại lỗi, resume service theo policy và ghi nhận backup thất bại.

### 6.2. Xác định file set

File set phải được lấy từ snapshot:

~~~java
import java.nio.file.Path;
import java.util.List;

record BackupPlan(
        String backupId,
        String sourceStoreId,
        long generation,
        long highWatermark,
        List<Path> relativeFiles) {}
~~~

Không thêm tmp/, LOCK, PID file, socket, cache có thể tạo lại hoặc log vận hành vào backup trừ khi storage contract yêu cầu. Không bỏ journal chỉ vì checkpoint tồn tại; phải biết checkpoint sequence và journal high-watermark.

Trước khi copy, sort relative path để manifest deterministic. Reject absolute path, .., symlink và file không phải regular file. Không follow symlink ngoài data root.

## 7. Copy file và tính SHA-256

Ta copy từng file vào backup staging directory. Mỗi file đích được tạo mới (CREATE_NEW), tính digest trong lúc đọc, force file đích, rồi mới đưa entry vào manifest.

### 7.1. Kiểu dữ liệu manifest entry

~~~java
record BackupEntry(
        String relativePath,
        long sizeBytes,
        String sha256) {}
~~~

Relative path trong manifest dùng dấu / để nhất quán giữa các hệ điều hành. Chỉ chấp nhận tên file do storage engine tạo; không cho user input tùy ý trở thành path.

### 7.2. Hàm copy và hash

Ví dụ dùng Java 17:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

final class BackupFiles {
    record CopyResult(long sizeBytes, String sha256) {}

    static CopyResult copyAndHash(Path source, Path target)
            throws IOException {
        if (Files.isSymbolicLink(source)
                || !Files.isRegularFile(source, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Source is not a regular file: " + source);
        }
        if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Target already exists: " + target);
        }

        Files.createDirectories(target.getParent());
        Path temp = target.resolveSibling(
                target.getFileName() + ".part-" + UUID.randomUUID());
        MessageDigest digest = sha256Digest();
        long total = 0;
        byte[] buffer = new byte[64 * 1024];

        try {
            try (InputStream in = Files.newInputStream(
                         source, LinkOption.NOFOLLOW_LINKS);
                 OutputStream out = Files.newOutputStream(
                         temp, StandardOpenOption.CREATE_NEW,
                         StandardOpenOption.WRITE)) {
                int count;
                while ((count = in.read(buffer)) != -1) {
                    digest.update(buffer, 0, count);
                    out.write(buffer, 0, count);
                    total += count;
                }
            }

            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
            return new CopyResult(
                    total, HexFormat.of().formatHex(digest.digest()));
        } catch (IOException failure) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    static MessageDigest sha256Digest() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable", impossible);
        }
    }
}
~~~

Helper tạo file .part trong cùng directory, force file đó rồi mới move sang tên cuối. Vì target phải chưa tồn tại và backup chưa có COMPLETE, consumer không được đọc payload trong lúc backup đang chạy. Nếu provider không hỗ trợ ATOMIC_MOVE, backup job có thể fail hoặc dùng fallback đã được kiểm thử; không được âm thầm đánh dấu backup hoàn tất khi move/copy chưa an toàn.

Trước khi gọi helper cho backup source, resolve relative path từ snapshot dưới source root và kiểm tra mọi thành phần nằm dưới root, không có symlink. Source root và backup staging phải được bảo vệ khỏi process không tin cậy có thể thay directory trong lúc copy. NOFOLLOW_LINKS trong lệnh mở file chặn symlink ở entry cuối; nó không thay thế việc kiểm tra ancestor directories.

Nếu force hoặc move thất bại, caller phải coi file copy chưa hoàn tất. Trong production, lỗi cleanup được gắn suppressed để không che lỗi chính. Backup directory chỉ được công bố sau khi mọi entry đã hoàn tất.

### 7.3. Không copy file đang bị thay đổi

Hàm trên giả định source là immutable trong snapshot hoặc repository đã dừng writer. Nếu source thay đổi trong lúc đọc, digest có thể đại diện cho một nội dung không thuộc bất kỳ generation nhất quán nào. Kiểm tra size trước/sau copy có thể phát hiện một số thay đổi nhưng không thay thế snapshot protocol.

Với online backup, pin file hoặc copy từ immutable segment. Nếu journal append liên tục, snapshot phải giới hạn offset/high-watermark và copy đúng prefix hợp lệ, hoặc rotate journal để file snapshot không còn thay đổi.

## 8. Ghi backup manifest và marker COMPLETE

Chỉ tạo manifest sau khi toàn bộ file trong file set đã copy và hash thành công. Sắp xếp entries theo relative path để cùng một snapshot tạo ra manifest deterministic.

### 8.1. Ghi file bằng temp + force + move

Mẫu helper:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class ManifestPublisher {
    static void writeNewForcedFile(Path target, byte[] bytes)
            throws IOException {
        Path parent = target.getParent();
        Files.createDirectories(parent);
        if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Publish target already exists: " + target);
        }
        Path temp = Files.createTempFile(parent, ".publish-", ".tmp");
        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                java.nio.ByteBuffer buffer = java.nio.ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    int count = channel.write(buffer);
                    if (count <= 0) {
                        throw new IOException("Manifest write made no progress");
                    }
                }
                channel.force(true);
            }
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        } catch (IOException failure) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }
}
~~~

Target phải là tên mới, chưa tồn tại. Nếu provider không hỗ trợ atomic move trong backup filesystem, có thể dùng một publish strategy khác vì backup directory vẫn chưa có COMPLETE; tuy nhiên consumer tuyệt đối không được đọc backup trước marker hoàn tất. Nếu yêu cầu backup artifact xuất hiện atomically cho hệ thống khác, phải kiểm thử rename trên đúng provider.

FileChannel.force(true) force nội dung và metadata file theo khả năng provider; directory entry durability có thể cần force directory trên nền tảng hỗ trợ. Java NIO không cung cấp một directory-fsync portable cho mọi filesystem. Hãy ghi rõ durability guarantee của backup destination.

Trước khi publish COMPLETE, storage implementation nên force các directory chứa payload theo thứ tự từ thư mục con lên backup root bằng cơ chế được hỗ trợ trên nền tảng, hoặc dựa trên durability guarantee rõ ràng của backup service/provider. Nếu chỉ force bytes của từng file mà directory entry chưa bền vững, marker COMPLETE có thể tồn tại sau crash trong khi tên một payload chưa được giữ lại.

### 8.2. Ghi manifest

Quy trình:

1. Tạo header và metadata: format version, backup ID, source store ID, generation, high-watermark, timestamp.
2. Thêm một entry cho mỗi file đã copy.
3. Encode relative path bằng Base64 URL-safe.
4. Ghi bytes UTF-8 vào backup.manifest.tmp.
5. Force file.
6. Move sang backup.manifest.
7. Tính SHA-256 của chính manifest.

Không ghi manifest từng phần vào tên cuối cùng. Nếu process crash trong lúc tạo manifest, backup chưa có COMPLETE nên không hợp lệ.

### 8.3. Ghi marker cuối cùng

Marker có thể chỉ gồm:

~~~text
BACKUP-COMPLETE 1
manifest-sha256 <64-hex-characters>
~~~

Ghi marker bằng temp + force + move sau khi:

- Tất cả file entries đã copy.
- Mỗi size/hash đã được ghi nhận.
- Manifest đã được ghi và force.
- Verify backup đọc lại các file và so checksum.

COMPLETE là commit marker của backup artifact. Không tạo marker trước rồi mới copy payload.

## 9. Verify backup trước khi restore

Không tin rằng copy thành công đồng nghĩa backup hợp lệ. Verification nên đọc manifest, kiểm tra marker, rồi mở từng payload và tính lại digest.

### 9.1. Các bước verify

1. COMPLETE tồn tại và parse được.
2. SHA-256 của backup.manifest khớp giá trị trong COMPLETE.
3. Manifest version được hỗ trợ.
4. Không có duplicate relative path.
5. Mọi path nằm dưới backup files/.
6. Mỗi file tồn tại, không phải symlink và là regular file.
7. Size thực tế khớp size trong manifest.
8. SHA-256 thực tế khớp digest trong manifest.
9. Tập file bắt buộc của storage format đều có mặt.
10. Generation/high-watermark nhất quán theo repository protocol.
11. Không có file .part hoặc symlink còn sót trong backup đã hoàn tất.
12. Inventory dưới files/ khớp chính xác tập entry trong manifest; không có payload thừa hoặc entry bị bỏ sót.

### 9.2. Verify theo streaming

Không đọc cả file lớn vào heap. Dùng stream và MessageDigest theo buffer như copyAndHash, nhưng không tạo output. Sau khi hash, so sánh size và digest với manifest.

Nếu verify phát hiện mismatch:

- Đánh dấu backup invalid.
- Không restore vào data root đang được service sử dụng.
- Giữ lại log và backup ID để điều tra.
- Nếu có nhiều backup generation, chọn một backup khác đã verify.

Checksum chỉ phát hiện thay đổi so với manifest. Nếu cả payload lẫn manifest bị thay cùng nhau bởi attacker, cần signature/HMAC để xác thực nguồn.

## 10. Restore sang thư mục dữ liệu mới

Không restore đè trực tiếp lên data root đang hoạt động. Hãy tạo staging directory mới, restore đủ file, verify, chạy storage recovery, rồi mới chuyển cấu hình ứng dụng.

~~~text
backup-root/backup-.../
          |
          v
VERIFY BACKUP
          |
          v
data-restored.staging-<id>/
          |
          v
COPY + HASH VERIFY
          |
          v
STORAGE FORMAT VALIDATION
          |
          v
RECOVERY + INTEGRITY CHECK
          |
          v
READY FOR CUTOVER
          |
          v
CONFIG POINTS TO NEW ROOT
~~~

### 10.1. Chọn target mới

Target phải:

- Khác source data root.
- Nằm trên filesystem/volume đã được provisioning.
- Có đủ dung lượng cho dữ liệu và recovery workspace.
- Chưa được service khác sử dụng.
- Có quyền phù hợp với service identity.
- Được tạo dưới tên staging riêng, ví dụ data-restored.staging-<backupId>.

Không dùng Files.createDirectories(target) trên một path tùy ý rồi mặc định đó là volume đúng. Trước khi restore, xác minh mount/volume identity và storage preflight như bài kiểm tra đa môi trường.

### 10.2. Giải mã và xác thực relative path

Backup manifest là input; path traversal phải bị chặn. Khi giải mã path:

- Từ chối path tuyệt đối.
- Từ chối segment rỗng, . hoặc ...
- Từ chối separator không chuẩn hoặc drive prefix.
- Normalize path rồi xác minh kết quả vẫn nằm dưới staging root.
- Không tạo symlink từ manifest.
- Tạo directory cha trong staging do restore process sở hữu.

Không nối trực tiếp một string từ manifest vào target.resolve() mà bỏ qua validation.

Ví dụ helper kiểm tra path tương đối trước khi resolve:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class ManifestPaths {
    static Path safeRelativePath(String value) throws IOException {
        if (value.isBlank() || value.startsWith("/")
                || value.startsWith("\\") || value.contains("\\")) {
            throw new IOException("Invalid backup path");
        }
        String[] parts = value.split("/", -1);
        for (String part : parts) {
            if (part.isEmpty() || part.equals(".") || part.equals("..")
                    || part.contains(":")) {
                throw new IOException("Invalid backup path segment");
            }
        }
        final Path relative;
        try {
            relative = Path.of(value.replace("/", java.io.File.separator));
        } catch (java.nio.file.InvalidPathException invalid) {
            throw new IOException("Invalid backup path", invalid);
        }
        if (relative.isAbsolute() || relative.normalize().startsWith("..")) {
            throw new IOException("Backup path escapes target root");
        }
        return relative.normalize();
    }
}
~~~

Đây là policy path portable cho manifest do ứng dụng tạo. Nếu storage format có quy tắc tên file cụ thể, validate thêm allowlist cho từng directory/file role. Sau resolve, vẫn kiểm tra normalized target bắt đầu bằng staging root; không dựa riêng vào việc string đã qua split.

### 10.3. Copy và hash khi restore

Restore copy payload sang staging bằng CREATE_NEW, tính SHA-256 trong lúc copy, force file đích, rồi so sánh size/hash với manifest. Nếu mismatch, xóa staging file vừa tạo nếu có thể và fail toàn bộ restore. Không đánh dấu staging ready khi mới restore được một phần.

Pseudocode:

~~~java
for (BackupEntry entry : manifest.entries()) {
    Path relative = safeRelativePath(entry.relativePath());
    Path source = backupFiles.resolve(relative).normalize();
    Path destination = stagingRoot.resolve(relative).normalize();

    source = requireInsideAndRejectSymlinks(source, backupFiles);
    destination = requireInsideAndRejectSymlinks(destination, stagingRoot);

    Files.createDirectories(destination.getParent());
    destination = requireInsideAndRejectSymlinks(destination, stagingRoot);
    CopyResult copied = copyAndHash(source, destination);
    if (copied.sizeBytes() != entry.sizeBytes()
            || !copied.sha256().equals(entry.sha256())) {
        throw new IOException("Restore verification failed: " + entry.relativePath());
    }
}
~~~

Đây là pseudocode điều phối. requireInsideAndRejectSymlinks là helper cần triển khai: resolve real path của root, chuẩn hóa candidate, yêu cầu candidate nằm dưới root và kiểm tra từng thành phần hiện có để từ chối symlink. Đây không phải API Java có sẵn. Staging root phải chỉ cho restore process ghi để tránh race khi kiểm tra path. Khi restore thất bại, staging root phải được đánh dấu incomplete hoặc giữ lại cách ly để điều tra, không được đưa vào service.

### 10.4. Không restore operational lock và file tạm

Không copy lock file đang hoạt động, PID file, socket, temp file chưa publish hoặc cache có thể tạo lại, trừ khi format/protocol quy định khác. Sau khi restore:

- Tạo lock file mới theo cơ chế của repository.
- Giành exclusive lock trước khi recovery.
- Kiểm tra không có writer khác sử dụng staging root.
- Chạy recovery trước khi cho phép write.

Xóa lock file cũ không phải cách giải phóng OS lock. Lock được quản lý bởi channel/process; restore tạo một data root mới nên cần tạo lock state mới.

## 11. Recovery và validation trên data root mới

Sau khi payload được copy và checksum khớp, storage engine vẫn cần mở repository theo chế độ recovery/validation.

Các kiểm tra:

- repository.meta có format version được hỗ trợ.
- CURRENT trỏ đến manifest tồn tại.
- Manifest checksum và generation hợp lệ.
- Tất cả segment/checkpoint được tham chiếu đều tồn tại.
- Journal scan nhận diện đúng tail và high-watermark.
- Recovery replay đúng các transaction sau checkpoint.
- Sequence cuối sau recovery không thấp hơn last committed sequence trong backup snapshot.
- Không có transaction chưa commit bị áp dụng.
- Không có file current hoặc manifest trỏ đến path ngoài staging root.
- Integrity scan trên record/segment thành công.

Nếu restore cần migrate format, chạy migration trên staging root và ghi rõ backup gốc vẫn bất biến. Không thay đổi backup artifact trong lúc restore.

Với restore nhằm tiếp tục cùng một logical store, thường phải giữ store ID và generation metadata trong backup để transaction identity và manifest references tiếp tục nhất quán. Nếu tạo một clone độc lập để chạy song song, chỉ đổi store ID bằng migration/clone procedure do storage engine hỗ trợ; không tự sửa bytes trong repository.meta. Tuyệt đối không để source và restored clone cùng nhận write như hai writer của cùng một store nếu protocol không hỗ trợ replication/fencing.

### 11.1. So sánh dữ liệu trước và sau restore

Để chứng minh restore đúng, lưu một validation summary tại thời điểm tạo snapshot:

- Store ID và generation.
- Last committed sequence/high-watermark.
- Số segment và tổng bytes.
- Số record hoặc logical item nếu storage engine có thể đếm.
- Checksum của manifest và file entries.
- Các invariant/health result.

Sau recovery, so sánh các giá trị phải giữ nguyên. Nếu recovery replay journal, số record có thể phản ánh state sau high-watermark; tiêu chí phải theo protocol, không chỉ so tổng số file.

Không dùng file count đơn thuần làm bằng chứng restore đúng. Một file thừa hoặc thiếu có thể bị che bởi cùng tổng số lượng.

## 12. Cutover sang thư mục dữ liệu mới

Chỉ cutover sau khi restore verification và repository recovery đều PASS.

Quy trình gợi ý:

1. Giữ service dừng hoặc ở maintenance mode.
2. Xác nhận data root cũ và backup gốc vẫn còn nguyên.
3. Chạy storage preflight trên staging root dưới đúng service identity.
4. Giành exclusive lock trên staging root và chạy final validation.
5. Đổi cấu hình storageRoot sang đường dẫn mới.
6. Khởi động service và kiểm tra readiness/health.
7. Chạy smoke test đọc và ghi một transaction kiểm soát được.
8. Xác minh transaction mới durable và có thể đọc lại.
9. Chỉ sau thời gian ổn định mới áp dụng retention cho data root cũ.

Nếu ứng dụng dùng symlink/current pointer để cutover, phải kiểm thử atomic switch và semantics trên OS/filesystem mục tiêu. Cách portable đơn giản hơn là đổi cấu hình đường dẫn và restart service trong maintenance window.

### 12.1. Giữ rollback path

Không xóa source root ngay sau khi service mới khởi động. Giữ source ở trạng thái immutable hoặc không cho service cũ mở writer. Nếu smoke test thất bại:

- Dừng service mới.
- Release lock trên target mới.
- Chuyển cấu hình về root cũ.
- Khởi động lại và xác minh health.
- Giữ backup/restore logs để điều tra.

Không cho hai service instance cùng ghi vào hai root rồi tùy tiện chọn một bản; sau khi cutover có write mới, hai root sẽ diverge. Nếu rollback sau khi đã nhận write trên root mới, cần một quy trình reconcile riêng hoặc chấp nhận quay về snapshot cũ với mất các write mới theo chính sách được phê duyệt.

## 13. Bài thực hành từng bước

### Bước 1: Tạo dữ liệu nguồn

Khởi tạo repository trong data-original/, ghi một tập record có thể nhận biết và force theo API của storage engine. Ghi lại generation, sequence cuối và số record mong đợi.

Ví dụ dữ liệu:

| Key | Value |
|---|---|
| customer-001 | active |
| customer-002 | pending |
| invoice-1001 | paid |

Sau khi ghi, chạy integrity check của repository và xác nhận không còn write pending.

### Bước 2: Quiesce repository

Đóng admission, drain writer queue, force journal/metadata và lấy offline snapshot. Ghi lại file set, generation và high-watermark. Giữ snapshot hợp lệ đến khi copy xong.

### Bước 3: Tạo backup staging directory

Sinh backup ID duy nhất, tạo backups/backup-<id>.staging/ bằng thao tác không ghi đè. Tạo thư mục files/. Nếu directory đã tồn tại, dừng và yêu cầu tên mới; không xóa backup cũ.

### Bước 4: Copy từng file

Với từng file trong snapshot:

1. Kiểm tra relative path.
2. Kiểm tra source là regular file và không phải symlink.
3. Tạo parent directory ở backup staging.
4. Copy bằng CREATE_NEW.
5. Tính SHA-256 và kích thước.
6. Force file đích.
7. Thêm BackupEntry vào danh sách.

Nếu bất kỳ file nào lỗi, backup staging vẫn incomplete. Không ghi marker COMPLETE.

### Bước 5: Ghi manifest và COMPLETE

Sort entries, render manifest deterministic, ghi manifest bằng temp + force + move. Tính hash manifest. Verify lại payload từ backup staging. Sau cùng ghi marker COMPLETE.

Có thể rename toàn bộ backup staging thành tên backup cuối sau khi marker đã được ghi và verify pass. Nếu rename directory không atomic hoặc không được hỗ trợ, marker vẫn là điều kiện consumer phải kiểm tra.

### Bước 6: Verify backup độc lập

Chạy verifier đọc lại marker, manifest và tất cả payload. Không dùng danh sách checksum còn nằm trong memory của backup writer làm kết quả verify; phải đọc lại từ disk.

Nếu verify fail, không restore từ backup này. Giữ log và đánh dấu invalid.

### Bước 7: Restore sang root mới

Tạo data-restored.staging-<id>/ mới. Validate từng path trong manifest, copy từng file với CREATE_NEW, tính lại SHA-256 và force. Nếu có một file không khớp, dừng restore.

Không copy LOCK, tmp/ hoặc file vận hành không nằm trong backup manifest.

### Bước 8: Chạy recovery và integrity check

Mở repository bằng chế độ recovery trên staging root. Chạy validation format, manifest, journal, segment và high-watermark. So sánh với validation summary của snapshot.

### Bước 9: Smoke test trên root mới

Trong môi trường test, ghi một transaction mới, force, đóng/reopen repository và xác nhận transaction vẫn đọc được. Đảm bảo test không ghi vào backup source hoặc root cũ.

### Bước 10: Cutover

Dừng service, đổi cấu hình root sang directory mới, khởi động và kiểm tra readiness. Giữ root cũ và backup cho đến khi đạt thời gian ổn định theo retention policy.

## 14. Lệnh điều phối minh họa

Tên command phụ thuộc ứng dụng; các dòng dưới đây mô tả workflow, không phải CLI có sẵn:

~~~text
app storage check --root data-original
app storage quiesce --root data-original
app backup create --source data-original --destination backups --mode offline
app backup verify --backup backups/backup-<id>
app backup restore --backup backups/backup-<id> --target data-restored.staging-<id>
app storage recover --root data-restored.staging-<id>
app storage check --root data-restored.staging-<id>
app service start --storage-root data-restored.staging-<id>
~~~

Trong ứng dụng thực tế, quiesce và backup create nên được điều phối bởi service/storage API để tránh khoảng trống giữa drain và snapshot. Một script shell gọi nhiều lệnh rời rạc mà không giữ lock/snapshot token có thể tạo backup không nhất quán.

## 15. Xử lý lỗi và khôi phục backup

| Lỗi | Cách xử lý |
|---|---|
| Source file biến mất khi copy | Hủy backup; kiểm tra snapshot pinning hoặc source consistency. |
| Disk full khi copy | Không ghi COMPLETE; giải phóng/tăng dung lượng rồi tạo backup mới. |
| Process crash trước manifest | Backup staging incomplete; không restore. |
| Process crash sau manifest nhưng trước COMPLETE | Verify lại và chỉ hoàn tất theo quy trình resume có kiểm tra; mặc định coi là incomplete. |
| COMPLETE thiếu hoặc hash sai | Backup invalid. |
| Payload hash mismatch | Không restore; chọn backup khác hoặc tạo backup mới. |
| Manifest chứa path traversal | Reject toàn bộ backup; không mở path ngoài staging. |
| Restore target đã tồn tại | Dừng; tạo target staging mới. |
| Restore thiếu một segment | Không mở service; restore lại vào staging sạch. |
| Recovery phát hiện journal corruption | Dừng cutover; điều tra format, backup boundary và integrity. |
| Lock target không lấy được | Có process khác đang dùng target hoặc lock protocol lỗi; không start writer. |
| Smoke test thất bại | Dừng service mới và rollback cấu hình nếu chưa phát sinh write cần reconcile. |

Không cố sửa backup bằng cách bỏ qua file thiếu hoặc bỏ qua checksum mismatch. Một backup không đủ dữ liệu không thể trở thành hợp lệ bằng cách bỏ qua lỗi verify.

## 16. Kiểm thử fault injection cho backup/restore

Đặt failpoint tại các ranh giới:

| Failpoint | Điều kiện | Kỳ vọng |
|---|---|---|
| Sau quiesce, trước force | Writer đã dừng admission. | Không snapshot khi write còn pending. |
| Sau force, trước file list | Data đã force. | Có thể tạo snapshot mới hoặc abort an toàn. |
| Sau copy N file | Backup mới có một phần payload. | Không có COMPLETE. |
| Giữa một file copy | File đích bị cắt. | Không entry hoàn tất; backup incomplete. |
| Sau manifest, trước COMPLETE | Manifest tồn tại. | Consumer vẫn từ chối backup. |
| Sau COMPLETE | Backup đã được publish. | Verify pass hoặc phát hiện corruption rõ ràng. |
| Sau verify, trước restore | Backup hợp lệ. | Restore có thể bắt đầu lại độc lập. |
| Giữa restore | Staging chỉ có một phần file. | Không cutover; staging incomplete. |
| Sau copy, trước recovery | Payload đủ. | Chưa được coi là ready. |
| Sau recovery, trước cutover | Target đã validate. | Có thể cutover hoặc bỏ staging; backup vẫn nguyên. |
| Sau cutover, trước smoke test | Service mới chưa được xác nhận. | Rollback theo policy, không xóa source. |

Các assertion bắt buộc:

- Backup chưa có COMPLETE không được restore.
- Backup có một payload bị thay đổi phải fail verify.
- Restore không ghi đè file đã tồn tại.
- Restore path không thoát khỏi target root.
- Một file symlink trong backup bị reject.
- Repository restored có generation/high-watermark đúng.
- Transaction đã ACK trong snapshot tồn tại sau restore.
- Transaction chưa commit không xuất hiện.
- Lock mới được lấy trước khi writer hoạt động.
- Backup gốc không bị thay đổi trong quá trình restore.

## 17. Bảo mật và vận hành backup

Backup thường chứa toàn bộ dữ liệu repository, vì vậy cần cùng mức bảo vệ như data root hoặc cao hơn:

- Giới hạn quyền đọc/ghi backup directory.
- Mã hóa khi lưu và khi truyền nếu dữ liệu yêu cầu.
- Quản lý key riêng với backup payload.
- Tách backup khỏi failure domain của source.
- Giữ nhiều generation và retention policy rõ ràng.
- Có immutable/offline copy nếu cần chống ransomware hoặc xóa nhầm.
- Ghi audit event cho backup ID, source store ID, generation và kết quả verify.
- Không ghi dữ liệu nhạy cảm vào log hoặc tên file.
- Định kỳ restore thử vào môi trường cô lập.

Backup job thành công không thay thế restore drill. Chỉ khi restore được, mở repository được và dữ liệu qua integrity check thì mới có bằng chứng backup có thể sử dụng.

## 18. Checklist hoàn thành bài thực hành

- [ ] Đã xác định consistency boundary và high-watermark.
- [ ] Đã dừng admission và drain writer trước offline backup.
- [ ] Đã force journal/metadata theo durability contract.
- [ ] File set được lấy từ snapshot/manifest, không copy tùy tiện mọi file.
- [ ] Không copy active lock, PID, socket hoặc temp chưa publish.
- [ ] Backup directory mới, không ghi đè backup cũ.
- [ ] Mỗi file có size và SHA-256 trong manifest.
- [ ] Manifest được ghi bằng temp + force + publish.
- [ ] COMPLETE được tạo cuối cùng.
- [ ] Backup được verify bằng cách đọc lại từ disk.
- [ ] Restore target là directory mới và đã được preflight.
- [ ] Manifest path được validate để chống traversal và symlink.
- [ ] Restore dùng CREATE_NEW, hash lại và force file.
- [ ] Restore không thay đổi backup source.
- [ ] Storage recovery và integrity check trên target đều PASS.
- [ ] Generation/high-watermark và dữ liệu logic được đối chiếu.
- [ ] Lock mới được lấy trước khi mở writer.
- [ ] Smoke test trên target mới thành công.
- [ ] Cutover có rollback path và giữ root cũ.
- [ ] Có test crash giữa backup, giữa restore và trước COMPLETE.
- [ ] Có lịch restore drill và retention policy.

## Kết luận

Tạo backup đúng nghĩa là chụp một trạng thái repository nhất quán, copy đầy đủ file cần thiết, ghi manifest có checksum và chỉ công bố backup sau marker COMPLETE. Restore phải kiểm tra marker/manifest, xác thực từng payload, chép vào một thư mục staging mới, chạy recovery và integrity check rồi mới chuyển ứng dụng sang root mới.

Với file persistence, tính nhất quán đến từ write protocol và snapshot boundary, không đến từ việc copy nhanh tất cả file trong một thư mục. Offline backup đạt điều đó bằng cách quiesce, drain và force trước khi copy. Online backup cần snapshot API cùng cơ chế pinning để file không biến mất hoặc thay đổi trong lúc backup. Luôn giữ source và backup bất biến trong quá trình restore, kiểm tra dữ liệu trên root mới và duy trì rollback path cho đến khi cutover được xác nhận.
