# Phục hồi vào khu vực riêng trước khi thay thế dữ liệu đang dùng

## Mục tiêu của bài học

Phục hồi dữ liệu từ backup không nên bắt đầu bằng việc ghi đè thư mục đang phục vụ ứng dụng. Bản backup có thể thiếu file, sai checksum, không tương thích format, thiếu khóa giải mã hoặc chứa một trạng thái snapshot chưa nhất quán. Nếu giải nén trực tiếp vào active store, một lỗi giữa chừng có thể trộn dữ liệu cũ với dữ liệu mới và khiến ứng dụng không thể khởi động hoặc đọc nhầm generation.

Một quy trình an toàn tạo một khu vực restore riêng, khôi phục toàn bộ artifact vào đó, xác minh tính toàn vẹn và khả năng sử dụng, rồi mới thực hiện cutover có kiểm soát. Active store tiếp tục giữ nguyên trong suốt quá trình chuẩn bị. Chỉ sau khi restore đã được xác nhận và điều kiện cutover được thỏa mãn, ứng dụng mới chuyển sang dữ liệu phục hồi.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, quy trình này sử dụng Path, Files, FileChannel, manifest, checksum, generation, snapshot, WAL, khóa liên tiến trình và atomic replace. Mục tiêu là giữ được một bản active có thể phục vụ, một bản restore độc lập có thể kiểm chứng và một đường rollback rõ ràng.

Bài học này trình bày:

- Vì sao phải restore vào staging riêng.
- Chọn backup, snapshot và chuỗi incremental đúng cách.
- Kiểm tra nguồn backup trước khi giải nén.
- Ngăn path traversal, symbolic link và archive bomb.
- Khôi phục file theo batch với giới hạn tài nguyên.
- Xác minh checksum, manifest, index và invariant nghiệp vụ.
- Kiểm tra format, khóa mã hóa và compatibility.
- Chạy thử ứng dụng trên vùng restore cô lập.
- Cutover bằng pointer/generation và giữ active cũ.
- Phục hồi sau crash, rollback và xử lý write mới.
- Java NIO examples, checklist và restore rehearsal.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Restore không chỉ là copy file

Một bản backup có thể gồm:

- Manifest mô tả generation.
- Data segments hoặc record files.
- Index và Bloom filter.
- WAL hoặc change log cần replay.
- Checkpoint và metadata giao dịch.
- Key ID hoặc wrapped data key.
- Backup catalog và checksum.
- Schema/format version.
- Metadata về snapshot và sequence range.

Copy đủ số file chưa chứng minh store đã phục hồi đúng. Một index có thể trỏ tới offset không tồn tại; manifest có thể tham chiếu segment thiếu; WAL có thể không bao phủ các transaction đã được ACK; wrapped key có thể không còn decrypt được.

Restore cần khôi phục một tập artifact nhất quán và kiểm tra quan hệ giữa chúng.

## 2. Vì sao không ghi đè active store ngay?

Giả sử active store hiện tại đang dùng generation 42. Operator cần phục hồi backup generation 39.

Nếu giải nén trực tiếp vào thư mục active:

1. Một số segment của generation 39 ghi đè file cũ.
2. Quá trình giải nén gặp lỗi disk full.
3. Một phần index cũ còn tồn tại.
4. Manifest có thể đã được thay nhưng segment chưa đủ.
5. Ứng dụng đang chạy có thể mở đồng thời file mới và file cũ.
6. Rollback không còn một bản active nguyên vẹn để quay lại.

Staging tách nguồn backup, kết quả restore và dữ liệu đang phục vụ thành các vùng độc lập. Nếu restore thất bại, có thể bỏ staging và thử lại mà không phá active store.

## 3. Mô hình ba khu vực

Một layout minh họa:

~~~text
store-root/
  active/
    CURRENT
    generations/
      gen-000042/
  restore-staging/
    restore-2026-12-09-001/
      backup-catalog.json
      generations/
        gen-000039/
      restore-report.json
      RESTORE_STATE
  rollback/
    cutover-2026-12-09-001/
      previous-current
      previous-generation/
~~~

Ý nghĩa:

- active: dữ liệu đang được ứng dụng sử dụng.
- restore-staging: khu vực riêng để giải nén, kiểm tra và chạy thử.
- rollback: giữ lại thông tin hoặc generation cũ sau cutover.

Không nhất thiết phải dùng đúng tên thư mục này. Điều quan trọng là staging không được trùng active path, không được reader bình thường tự chọn và không bị cleanup nhầm khi restore còn chạy.

## 4. State machine của một restore job

Một job restore có thể đi qua:

~~~text
PLANNED
   |
   v
SOURCE_VERIFIED
   |
   v
RESTORING
   |
   v
RESTORED
   |
   v
VALIDATING
   |
   v
VERIFIED
   |
   v
READY
   |
   v
CUTTING_OVER
   |
   v
ACTIVE
   |
   v
FINALIZED
~~~

Các trạng thái lỗi:

~~~text
RESTORING / VALIDATING -> FAILED
READY -> ABORTED
CUTTING_OVER -> RECOVERY_REQUIRED
~~~

- PLANNED: đã xác định backup và target staging.
- SOURCE_VERIFIED: backup catalog và các artifact cần thiết đã được xác minh.
- RESTORING: đang ghi file vào staging.
- RESTORED: mọi artifact dự kiến đã được chép/giải mã vào staging.
- VALIDATING: đang kiểm tra cấu trúc và semantics.
- VERIFIED: mọi kiểm tra bắt buộc đã đạt.
- READY: đủ điều kiện cutover, đã có báo cáo và phê duyệt cần thiết.
- CUTTING_OVER: đang chuyển active pointer.
- ACTIVE: ứng dụng đã chọn generation phục hồi.
- FINALIZED: đã hoàn tất hậu kiểm và lưu rollback reference theo policy.

State phải được lưu bền vững. Sau crash, recovery đọc state cùng CURRENT/manifest thực tế để xác định bước đã commit. Không chỉ tin một dòng state file có thể được ghi trước hoặc sau thao tác filesystem.

## 5. Chọn đúng backup point

Trước khi restore, xác định mục tiêu phục hồi:

- Backup generation hoặc snapshot ID nào?
- Thời điểm dữ liệu cần khôi phục?
- RPO cho phép mất bao nhiêu thay đổi?
- Có cần replay WAL/change log sau snapshot không?
- Có cần restore một tenant/partition hay toàn bộ store?
- Backup là full hay incremental?
- Chuỗi incremental có đủ mọi thành phần không?
- Có key và schema tương thích không?

Không chọn backup chỉ theo tên file mới nhất. Dùng backup catalog, generation ID, sequence range, timestamp và trạng thái hoàn tất đã được xác minh.

## 6. Snapshot consistency

Một backup nhất quán phải mô tả một điểm logic xác định. Nếu copy từng file trong lúc writer thay đổi store, backup có thể chứa manifest ở thời điểm A và segment ở thời điểm B.

Các cách tạo snapshot:

- Tạm dừng writer, force dữ liệu và chụp manifest.
- Dùng filesystem snapshot có semantics nhất quán phù hợp.
- Dùng immutable generation và pin toàn bộ artifact được tham chiếu.
- Ghi nhận high-water mark của WAL rồi backup base files cùng log cần replay.

Nếu backup dùng WAL, catalog phải chỉ rõ checkpoint/base generation và LSN bắt đầu/kết thúc. Restore phải replay đúng phạm vi, không bỏ log đã commit và không replay vượt qua dữ liệu không có trong base snapshot.

## 7. Full backup và incremental chain

Incremental backup thường phụ thuộc vào full backup hoặc incremental trước đó.

Ví dụ:

~~~text
full-0040
   |
   +--> inc-0041
           |
           +--> inc-0042
                   |
                   +--> inc-0043
~~~

Trước khi restore:

1. Xác định full backup gốc.
2. Xác định mọi incremental bắt buộc.
3. Kiểm tra chain ID và parent backup ID.
4. Xác minh sequence/time range liên tục theo policy.
5. Kiểm tra digest của từng artifact.
6. Xác minh không có mắt xích bị thiếu hoặc bị thay thế.
7. Chỉ sau đó mới bắt đầu materialize staging.

Một incremental thiếu parent không thể được xem như một backup độc lập.

## 8. Xác minh nguồn backup trước khi giải nén

Nguồn backup có thể bị hỏng hoặc bị sửa. Kiểm tra:

- Backup catalog có đúng schema/version không?
- Manifest có signature hoặc MAC hợp lệ không?
- Digest của từng archive/segment có khớp không?
- Backup ID, store ID và generation có đúng hệ thống không?
- File count và tổng byte có nằm trong giới hạn không?
- Key ID có được hỗ trợ không?
- Artifact có trùng tên hoặc path bất thường không?
- Chuỗi incremental có đầy đủ không?

Nếu expected digest nằm cạnh archive và cả hai có thể bị sửa cùng lúc, checksum chỉ chứng minh tính nhất quán nội bộ. Cần catalog/signature hoặc reference độc lập đáng tin cậy để xác minh authenticity.

## 9. Không giải nén archive trực tiếp vào active

Một archive có thể chứa đường dẫn như:

~~~text
../../active/CURRENT
C:/data/store/active/records.dat
\\server\share\outside.dat
~~~

Nếu nối tên entry vào active root rồi ghi file, archive có thể ghi ra ngoài thư mục restore hoặc ghi đè dữ liệu đang dùng.

Luôn giải nén vào một staging root mới, duy nhất cho restore job. Validate từng entry trước khi tạo file. Không để archive quyết định active path hoặc tên generation được publish.

## 10. Chặn path traversal khi giải nén

Với mỗi entry:

1. Parse entry name thành Path tương đối.
2. Từ chối path tuyệt đối.
3. Từ chối thành phần .. và đường dẫn rỗng không hợp lệ.
4. Resolve dưới staging root đã canonicalize.
5. Kiểm tra lexical containment bằng Path.startsWith.
6. Kiểm tra các thành phần path không phải symbolic link.
7. Tạo parent directory dưới staging theo policy.
8. Mở file với CREATE_NEW và NOFOLLOW_LINKS khi provider hỗ trợ.
9. Không ghi đè file đã được tạo bởi entry trước.
10. Kiểm tra lại size và digest sau khi ghi.

Trên Windows cần xem xét cả drive prefix, UNC path, dấu slash/backslash, tên thiết bị, tên có trailing dot/space và case-insensitive collisions. Trên mọi nền tảng, không chỉ thay chuỗi .. rồi tin path đã an toàn.

## 11. Chặn symbolic link và special file

Archive format có thể biểu diễn symbolic link, hard link, device node hoặc entry đặc biệt. Java ZipEntry không cung cấp API portable đầy đủ để diễn giải mọi external attribute của mọi ZIP producer.

Đối với archive không tin cậy:

- Từ chối entry không phải regular file/directory theo allowlist.
- Không tạo symbolic link từ archive.
- Không tạo hard link.
- Không tạo FIFO, socket hoặc device.
- Dùng thư viện archive đã được đánh giá nếu cần đọc metadata platform-specific.
- Không bật follow-links trong lúc validation hoặc cleanup.
- Bảo vệ parent directories khỏi process không tin cậy.

Nếu không thể xác định loại entry an toàn, từ chối archive thay vì đoán.

## 12. Chống archive bomb và tài nguyên vượt giới hạn

Archive có thể khai báo hoặc giải nén thành lượng dữ liệu lớn hơn nhiều so với kích thước nén.

Đặt giới hạn:

| Giới hạn | Mục đích |
|---|---|
| Max archive bytes | Giới hạn input |
| Max entry count | Tránh hàng triệu entry không kiểm soát |
| Max entry bytes | Giới hạn file đơn |
| Max total extracted bytes | Chống expansion bomb |
| Max path depth | Tránh cây thư mục quá sâu |
| Max name length | Giới hạn metadata |
| Max compression ratio | Phát hiện archive bất thường |
| Max restore duration | Giới hạn thời gian job |
| Max open streams | Giới hạn tài nguyên |

Đếm byte thực tế trong lúc giải nén. Không chỉ tin uncompressed size trong header. Khi chạm giới hạn, dừng job và giữ staging ở trạng thái FAILED để điều tra hoặc cleanup theo policy.

## 13. Phát hiện duplicate entry và path collision

Archive có thể chứa hai entry cùng tên hoặc hai tên khác nhau nhưng tương đương trên filesystem đích.

Ví dụ:

~~~text
Records/Customer.dat
records/customer.dat
records/../CURRENT
~~~

Trên filesystem case-sensitive, hai entry đầu có thể khác nhau; trên filesystem case-insensitive, chúng có thể trỏ cùng một path.

Dùng registry path đã canonicalize theo semantics của filesystem đích. Từ chối duplicate, case-fold collision và file/directory conflict. Không cho entry sau âm thầm ghi đè entry trước.

## 14. Chọn staging location

Staging nên:

- Nằm trên filesystem đích nếu cần atomic move/publish.
- Có đủ dung lượng cho toàn bộ restored data và metadata.
- Có permission chỉ dành cho restore service.
- Có tên gắn với restore job ID duy nhất.
- Không được ứng dụng production tự động phát hiện như active generation.
- Có marker trạng thái để startup cleanup phân biệt job đang chạy và job bỏ dở.
- Được bảo vệ khỏi symlink và path replacement.

Nếu backup source ở network share còn active store ở local disk, có thể đọc từ source và materialize staging trên local volume. Không giả định move giữa hai filesystem là atomic.

## 15. Capacity planning trước restore

Ước lượng dung lượng cần thiết:

~~~text
requiredSpace =
    extractedDataBytes
  + indexAndManifestBytes
  + replayedWalBytes
  + temporaryWriteBytes
  + validationScratchBytes
  + rollbackReserve
  + safetyMargin
~~~

Trong lúc cutover, staging và active cũ có thể cùng tồn tại. Nếu cần giữ thêm backup hoặc rollback copy, tính cả phần đó.

Kiểm tra free space trước khi chạy nhưng vẫn phải xử lý disk full giữa chừng. Dung lượng có thể bị process khác sử dụng sau lần kiểm tra. Không xóa active để giải phóng chỗ khi staging chưa VERIFIED.

## 16. Ghi file staging bằng temp và CREATE_NEW

Với mỗi artifact:

1. Tạo file temp bên trong staging directory.
2. Mở bằng quyền ghi hạn chế.
3. Stream bytes từ backup.
4. Tính digest trong lúc copy.
5. Kiểm tra byte count.
6. Force file theo durability policy.
7. Đóng channel.
8. Atomic move temp sang tên artifact cuối trong staging.
9. Ghi progress sau khi artifact đã hoàn tất.

Nếu file đích đã tồn tại, xác minh nó thuộc đúng restore job và digest khớp trước khi reuse. Không truncate một file có thể thuộc job khác.

## 17. Java: resolve entry dưới staging root

Ví dụ helper cơ bản:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveStagingEntry(Path stagingRoot, String entryName)
        throws IOException {

    Path root = stagingRoot.toRealPath();

    if (entryName == null || entryName.isEmpty()
            || entryName.indexOf('\\') >= 0
            || entryName.indexOf(':') >= 0
            || entryName.indexOf('\0') >= 0
            || entryName.startsWith("/")) {
        throw new IOException("Archive entry chứa ký tự/path không portable");
    }

    String portableName = entryName.endsWith("/")
        ? entryName.substring(0, entryName.length() - 1)
        : entryName;
    String[] components = portableName.split("/", -1);
    for (String component : components) {
        if (component.isEmpty() || component.equals(".")
                || component.equals("..")) {
            throw new IOException("Archive entry chứa path traversal");
        }
    }

    Path relative = Path.of(portableName);
    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new IOException("Archive entry phải là đường dẫn tương đối");
    }

    for (Path part : relative) {
        String name = part.toString();
        if (name.equals("..") || name.isEmpty()) {
            throw new IOException("Archive entry chứa path traversal");
        }
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Archive entry nằm ngoài staging root");
    }

    Path current = root;
    for (Path part : root.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Staging path chứa symbolic link");
        }
    }

    return candidate;
}
~~~

Đây là kiểm tra lexical và component cơ bản. Nếu staging directory có thể bị process không tin cậy thay đổi đồng thời, vẫn có TOCTOU giữa check và open. Hãy bảo vệ parent bằng ACL/permission, dùng directory handle hoặc SecureDirectoryStream khi provider hỗ trợ và mở file với NOFOLLOW_LINKS.

## 18. Java: stream entry với giới hạn byte

Ví dụ helper copy một entry từ InputStream sang file mới, đồng thời tính SHA-256:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static long copyEntry(
        InputStream input,
        Path target,
        long maxBytes,
        MessageDigest digest) throws IOException {

    if (maxBytes < 0 || digest == null) {
        throw new IllegalArgumentException("Giới hạn hoặc digest không hợp lệ");
    }

    long total = 0L;
    byte[] bytes = new byte[64 * 1024];

    try (FileChannel output = FileChannel.open(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE,
            LinkOption.NOFOLLOW_LINKS)) {

        int count;
        while ((count = input.read(bytes)) != -1) {
            if (count == 0) {
                continue;
            }

            if (total > maxBytes - count) {
                throw new IOException("Entry vượt giới hạn kích thước");
            }

            digest.update(bytes, 0, count);

            ByteBuffer buffer = ByteBuffer.wrap(bytes, 0, count);
            while (buffer.hasRemaining()) {
                int written = output.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi staging không tiến triển");
                }
            }

            total += count;
        }

        output.force(true);
    }

    return total;
}
~~~

Caller cần tạo parent directory đã validate, dùng MessageDigest mới cho từng file và so sánh digest với catalog tin cậy. Nếu copy thất bại, file partial phải được giữ trong trạng thái job có thể nhận diện và cleanup/restart theo policy; không publish entry đó vào manifest.

## 19. Giới hạn tổng byte trong lúc giải nén

Ngoài maxBytes cho từng file, restore job cần bộ đếm tổng. Với nhiều entry, kiểm tra overflow trước khi cộng:

~~~java
static long addWithinLimit(long current, long delta, long limit)
        throws IOException {
    if (delta < 0 || current > limit - delta) {
        throw new IOException("Tổng dữ liệu restore vượt giới hạn");
    }
    return current + delta;
}
~~~

Cập nhật total extracted bytes sau mỗi chunk đã đọc. Nếu nhiều worker giải nén song song, dùng bộ đếm atomic có phép reserve giới hạn; không chỉ cộng sau khi ghi vì các worker có thể cùng vượt budget.

## 20. Restore theo batch và progress bền vững

Với backup lớn, không giữ toàn bộ danh sách entry và payload trong heap.

Mỗi batch có thể lưu:

- Restore job ID.
- Backup ID và chain ID.
- Entry ID hoặc relative path.
- Expected size/digest.
- Byte đã ghi.
- Entry đã hoàn tất.
- Transform/decrypt version.
- Progress sequence.
- Checksum của progress record.

Thứ tự an toàn:

1. Ghi artifact vào temp.
2. Force và verify artifact.
3. Publish artifact trong staging.
4. Ghi progress marker bền vững.
5. Tiếp tục entry tiếp theo.

Nếu crash trước progress, lần chạy lại kiểm tra artifact đã có và digest có khớp không. Nếu khớp, có thể đánh dấu hoàn tất; nếu không, xóa partial trong staging riêng và copy lại theo policy.

## 21. Incremental restore và WAL replay

Nếu backup là base snapshot cộng WAL:

1. Restore base files vào staging.
2. Xác minh base manifest và checkpoint.
3. Xác định durable log end trong catalog.
4. Xác minh toàn bộ WAL segment cần replay.
5. Replay theo thứ tự LSN/sequence.
6. Bỏ qua record đã được áp dụng theo pageLSN/version guard.
7. Xử lý transaction chưa commit theo recovery protocol.
8. Force recovered data/index/metadata.
9. Ghi recovery completion marker.
10. Chạy validation sau replay.

Không replay WAL chỉ dựa trên timestamp của file. Dùng LSN/sequence và transaction semantics của storage format.

## 22. Restore một phần và dependency closure

Restore một tenant hoặc partition riêng có thể giảm thời gian, nhưng dữ liệu có thể tham chiếu chéo:

- Record tham chiếu blob file.
- Index tham chiếu segment.
- Manifest tham chiếu generation.
- Transaction log tham chiếu nhiều key.
- Foreign reference nối nhiều partition.

Trước partial restore, xác định dependency closure: mọi artifact cần để đọc và kiểm tra đối tượng mục tiêu. Nếu không thể xác định closure, restore toàn bộ snapshot hoặc dùng công cụ export/import ở tầng ứng dụng có semantics rõ.

Không copy một vài file theo tên rồi cho rằng partition đã độc lập.

## 23. Xác minh checksum sau restore

Có ít nhất hai lớp kiểm tra:

- Artifact checksum: byte của file có khớp backup catalog không?
- Logical validation: nội dung và quan hệ dữ liệu có hợp lệ không?

Một file copy đủ byte nhưng checksum sai phải bị loại. Một file checksum đúng nhưng manifest tham chiếu sai vẫn làm store không hợp lệ.

Với encryption, xác minh ciphertext digest trước, sau đó thử authenticated decrypt bằng key phù hợp. AEAD tag xác minh ciphertext/AAD nhưng không thay thế kiểm tra manifest và cross-file invariants.

## 24. Xác minh manifest và file references

Kiểm tra:

- Store ID và generation ID khớp restore job.
- Format version được hỗ trợ.
- Mọi file được manifest tham chiếu đều tồn tại.
- Không có duplicate file ID.
- Size và digest khớp.
- Sequence range hợp lệ.
- Index generation khớp data generation.
- CURRENT target nằm trong staging root.
- Không có path traversal hoặc symlink ngoài policy.
- Không có file bắt buộc bị thiếu.
- Orphan files được phân loại, không tự động thêm vào manifest.

Không chọn generation theo tên folder lớn nhất. Chỉ manifest/pointer đã được xác minh mới quyết định dữ liệu nào là active candidate.

## 25. Structural validation và semantic validation

Structural validation kiểm tra định dạng:

- Magic, version và header.
- Record length và framing.
- CRC/checksum/tag.
- Offset, sequence và LSN.
- Manifest schema.
- Index references.
- WAL boundaries.

Semantic validation kiểm tra ý nghĩa dữ liệu:

- Key uniqueness.
- Referential integrity.
- Record count.
- Sequence continuity theo policy.
- Tổng số dư hoặc tổng lượng nghiệp vụ nếu có invariant.
- Tenant/partition ownership.
- Timestamp range.
- Trạng thái transaction.
- Các field bắt buộc và schema rule.

Một backup có thể vượt structural validation nhưng vẫn sai về logic do lỗi trước thời điểm backup. Hãy xác định rõ phạm vi kiểm tra và báo cáo điều gì chưa được xác minh.

## 26. Kiểm tra ứng dụng có thể đọc restore

Sau khi file validation đạt:

- Khởi chạy đúng phiên bản ứng dụng hoặc migration reader trong môi trường cô lập.
- Cấu hình data root trỏ tới staging.
- Không cho process restore test truy cập active store.
- Chạy startup recovery nếu cần.
- Thực hiện read-only smoke tests.
- Kiểm tra lookup, scan, index và các query đại diện.
- Xác minh không có log lỗi parse hoặc checksum.
- Ghi lại application version, config version và format version.

Nếu startup có thể ghi metadata, checkpoint hoặc WAL, chỉ chạy trên bản staging riêng. Không trỏ test process vào backup source hoặc active store.

## 27. Không để staging được chọn nhầm làm active

Tên thư mục restore không nên nằm trong namespace mà reader tự scan để chọn generation. Nếu hệ thống dùng CURRENT, pointer active phải tiếp tục trỏ generation cũ cho đến cutover.

Có thể đặt staging ở root riêng hoặc dùng namespace riêng không được reader bình thường nhận diện. Restore job phải có marker và ownership để cleanup không xóa nhầm.

Nếu application chọn generation bằng directory enumeration hoặc tên mới nhất, cần thay cơ chế đó bằng manifest/CURRENT rõ ràng trước khi dùng staged restore.

## 28. Kiểm tra encryption key và quyền giải mã

Backup ciphertext có thể hợp lệ nhưng không restore được nếu key không còn.

Trước cutover:

- Xác minh KMS/HSM hoặc keystore khả dụng.
- Xác minh key ID/version còn tồn tại.
- Xác minh service identity có quyền unwrap.
- Test decrypt một số object và tất cả format cần thiết.
- Xác minh AAD có cùng identity/generation semantics.
- Kiểm tra key rotation và key recovery.
- Không export key plaintext vào staging hoặc report.

Không coi "backup file đọc được" là bằng chứng rằng dữ liệu có thể decrypt.

## 29. Compatibility với application và format

Restore có thể đưa dữ liệu từ format cũ về hệ thống ứng dụng mới hoặc ngược lại.

Xác minh:

- Application version có reader cho format version không?
- Migration có bắt buộc trước khi cutover không?
- Index version có tương thích không?
- Encryption algorithm/key version được hỗ trợ không?
- Config/schema có khớp không?
- Có plugin/codec nào cần thiết không?
- Downgrade có làm mất field hoặc dữ liệu mới không?

Nếu cần migrate, hãy migrate trong staging thành generation khác, validate lại và chỉ cutover generation cuối cùng đã được xác minh.

## 30. Restore report

Một report có cấu trúc có thể chứa:

~~~json
{
  "restoreJobId": "restore-2026-12-09-001",
  "backupId": "backup-0043",
  "sourceGeneration": "gen-000039",
  "targetGeneration": "gen-000039-restored",
  "formatVersion": 2,
  "state": "VERIFIED",
  "snapshot": {
    "highWaterMark": 820000,
    "walReplayedThrough": 835500
  },
  "summary": {
    "entriesExpected": 18,
    "entriesRestored": 18,
    "bytesRestored": 104857600,
    "checksumFailures": 0,
    "structuralErrors": 0,
    "semanticErrors": 0
  },
  "applicationSmokeTest": "PASS",
  "cutoverReady": true
}
~~~

Report cần nêu cả lỗi, warning, skipped entry, unsupported format và giới hạn kiểm tra. Không ghi plaintext hoặc key material vào report.

## 31. Tiêu chí VERIFIED và READY

Chỉ đánh dấu VERIFIED khi:

- Backup chain được xác minh.
- Mọi artifact bắt buộc đã restore.
- Digest và authentication checks đạt.
- Manifest và references hợp lệ.
- WAL replay hoàn tất theo target point.
- Structural validation đạt.
- Semantic validation đạt theo policy.
- Application smoke test đạt nếu yêu cầu.
- Không có file bị bỏ qua mà không có policy chấp thuận.

READY còn cần:

- Có đủ disk space cho cutover và rollback.
- Có writer/reader coordination plan.
- Có expected active generation để compare.
- Có rollback procedure.
- Có phê duyệt vận hành cần thiết.
- Có maintenance window hoặc delta replay plan.

Không tự động cutover chỉ vì restore command exit code 0.

## 32. Cutover bằng CURRENT pointer

Với store hỗ trợ immutable generation, cách an toàn là giữ cả generation cũ và generation restored, sau đó thay CURRENT.

~~~text
Before:
  CURRENT -> gen-000042

Staging verified:
  restore-staging/restore-001/gen-000039

After generation install:
  generations/gen-000039-restored/

After cutover:
  CURRENT -> gen-000039-restored
~~~

Trình tự:

1. Đưa target generation đã verify vào namespace generations bằng rename/copy protocol.
2. Force và xác minh artifact cuối tại vị trí mới.
3. Lấy exclusive metadata/writer lock.
4. Đọc lại CURRENT và so sánh với expected active generation.
5. Dừng writer hoặc chặn write trong cutover.
6. Replay delta nếu cần.
7. Ghi CURRENT.tmp trỏ generation restored.
8. Force file pointer.
9. Atomic replace CURRENT.
10. Reader mới chọn generation restored.
11. Ghi cutover marker và nhả lock.
12. Giữ generation cũ cho reader và rollback.

Không publish pointer trước khi target đã ở vị trí ổn định và mọi file được tham chiếu đã tồn tại.

## 33. Java: ghi và publish CURRENT atomically

Ví dụ minh họa pointer file. Caller phải giữ metadata lock và đã xác minh target generation.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(Path controlDir, Path current, byte[] pointer)
        throws IOException {

    Path directory = controlDir.toRealPath();
    Path target = current.toAbsolutePath().normalize();

    if (!target.getParent().equals(directory)) {
        throw new IOException("CURRENT phải nằm trong control directory");
    }

    Path temporary = Files.createTempFile(directory, "CURRENT-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(pointer);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi CURRENT không tiến triển");
                }
            }
            channel.force(true);
        }

        verifyPointerFile(temporary);

        try {
            Files.move(
                temporary,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Không hỗ trợ atomic CURRENT replace", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Trong implementation đầy đủ, pointer cần chứa generation ID, manifest path tương đối, digest manifest và expected sequence. Reader phải đọc pointer một lần, xác minh manifest rồi pin generation đó cho cả request.

Atomic move không tự đảm bảo directory entry đã bền vững sau mất điện trên mọi filesystem. Directory force và rename durability phụ thuộc provider/OS; kiểm thử trên môi trường triển khai và không tuyên bố portable guarantee ngoài khả năng thực tế.

## 34. Reader snapshot và writer coordination

Reader đang dùng generation cũ cần tiếp tục đọc an toàn sau cutover. Reader mới phải chọn generation mới.

- Reader đọc CURRENT một lần.
- Xác minh manifest và pin generation.
- Không đọc CURRENT lại giữa một request hoặc pagination session.
- Writer phải được pause, chuyển sang generation mới hoặc replay delta theo protocol.
- Cleanup không xóa generation cũ khi còn reader pin.
- Continuation token cần mang generation/snapshot ID nếu qua nhiều request.

Nếu reader giữ path cố định và mở file theo tên có thể bị thay, cần một cơ chế generation snapshot hoặc open handle giữ đúng object theo semantics filesystem.

## 35. Xử lý write phát sinh sau backup point

Restore một backup cũ có thể làm mất write đã được xác nhận sau thời điểm backup. Có ba lựa chọn:

1. **Chấp nhận RPO:** dừng writer và phục hồi tới backup point đã chọn; ghi rõ khoảng dữ liệu có thể mất.
2. **Replay WAL/change log:** restore base snapshot rồi replay các record sau high-water mark tới target sequence.
3. **Reconcile nghiệp vụ:** nhập lại các giao dịch phát sinh từ nguồn khác theo quy trình idempotent.

Không tự động merge thư mục active với backup. Việc merge file tùy ý có thể tạo trạng thái không nhất quán giữa data, index và WAL.

Trước cutover, ghi rõ recovered-through sequence và khoảng dữ liệu nằm ngoài restore point.

## 36. Rollback sau cutover

Giữ active generation cũ trong rollback window. Nếu smoke test sau cutover thất bại và chưa có write mới, có thể publish CURRENT trở lại generation cũ theo protocol.

Nếu generation restored đã nhận write mới, đổi CURRENT về generation cũ sẽ làm mất những write đó. Cần:

- Replay change log sang generation rollback.
- Export/reconcile các write mới.
- Chạy migration ngược nếu có thể.
- Hoặc chấp nhận data loss theo quyết định có kiểm soát và RPO đã được duyệt.

Rollback là một quy trình dữ liệu, không chỉ là đổi tên thư mục.

## 37. Cutover khi ứng dụng không hỗ trợ CURRENT

Một số ứng dụng dùng một thư mục active cố định. Khi đó cần quy trình maintenance:

1. Dừng tất cả writer và reader có thể mở file.
2. Xác minh process đã kết thúc và lock đã được nhả.
3. Chụp backup/snapshot của active store hiện tại.
4. Đưa active cũ sang rollback location.
5. Đưa restored staging vào active location theo protocol đã kiểm thử.
6. Xác minh file/manifest tại active path.
7. Khởi động ứng dụng.
8. Chạy smoke test.
9. Nếu thất bại, dừng ứng dụng và phục hồi active cũ.

Rename hai directory liên tiếp không tạo một transaction nguyên tử trên mọi filesystem. Có thể tồn tại khoảng thời gian active path chưa có hoặc chỉ có một phía. Phải dừng reader/writer, giữ recovery marker và test crash ở từng bước. Nếu cần availability cao, nên thiết kế CURRENT/generation pointer.

## 38. Crash matrix cho restore và cutover

| Điểm crash | Trạng thái mong đợi sau restart |
|---|---|
| Trước khi tải backup | Active cũ nguyên vẹn |
| Giữa lúc giải nén | Active cũ nguyên vẹn; staging partial |
| Sau file write, trước progress | Verify file rồi resume hoặc copy lại |
| Sau progress force | Artifact tương ứng đã được force |
| Trong WAL replay | Replay lại an toàn theo LSN/version guard |
| Sau VERIFIED, trước READY | Staging được validate lại |
| Sau READY, trước cutover | Active vẫn generation cũ |
| Trong lúc install generation | Recovery kiểm tra target/orphan và không publish thiếu file |
| Trước atomic CURRENT replace | Reader mới vẫn chọn generation cũ |
| Sau atomic CURRENT replace | Reader mới chọn generation restored |
| Sau cutover, trước marker | Đối chiếu CURRENT và hoàn tất marker |
| Sau cutover, khi reader cũ còn pin | Giữ generation cũ |
| Trong rollback | Đối chiếu pointer và write log trước khi tiếp tục |

Test cần chạy process riêng, terminate ở các điểm write/force/move và xác minh sau restart. Chỉ unit test copy file không kiểm tra được crash consistency.

## 39. Giữ staging và active tách biệt về quyền truy cập

Staging có thể chứa dữ liệu nhạy cảm giống active. Bảo vệ:

- Chỉ restore service account được ghi staging.
- Operator chỉ có quyền đọc report cần thiết.
- Không cho production process tự scan staging.
- Mã hóa staging nếu backup/data at rest yêu cầu.
- Không ghi key plaintext vào staging.
- Không log payload khi validation lỗi.
- Đặt retention cho failed staging.
- Audit truy cập và cleanup.
- Giữ backup source bất biến.

Nếu staging ở cùng filesystem, permission vẫn cần tách biệt; cùng volume không đồng nghĩa cùng trust boundary.

## 40. Cleanup staging sau restore

Sau khi cutover thành công, staging có thể chứa temp và report. Trước cleanup:

- Xác minh target generation đã được install.
- Xác minh CURRENT trỏ đúng target.
- Xác minh restore report đã được lưu.
- Giữ artifact cần cho audit theo retention.
- Đảm bảo không còn process dùng staging.
- Xóa phần temporary theo task có identity.
- Không xóa backup source hoặc rollback generation nhầm.

Failed staging cần có retention và ownership. Không cleanup tự động một job đang RESTORING hoặc VALIDATING chỉ vì mtime cũ.

## 41. Restore rehearsal và đo RTO/RPO

Một quy trình backup chỉ đáng tin khi restore đã được thử.

Restore rehearsal nên:

- Chọn backup đại diện và incremental chain.
- Restore vào môi trường cô lập.
- Xác minh checksum, manifest và WAL.
- Chạy ứng dụng/reader smoke test.
- Đo thời gian tải, giải nén, replay và validation.
- Đo thời gian cutover giả lập.
- Xác minh rollback.
- Ghi lại lỗi và cập nhật runbook.

RTO là thời gian mục tiêu để dịch vụ phục hồi. RPO là mức mất dữ liệu tối đa được chấp nhận theo thời gian/sequence. Restore staging lâu hơn dự kiến có thể khiến RTO không đạt dù backup hoàn toàn hợp lệ.

## 42. Metrics cho restore job

Theo dõi:

- Backup ID và source generation.
- Restore job ID và target generation.
- Bytes downloaded/read.
- Bytes extracted/written.
- Entries expected/restored/skipped.
- Checksum/tag failures.
- WAL replay start/end LSN.
- Restore throughput.
- Validation duration.
- Application smoke test result.
- Staging disk usage.
- Active generation trước/sau cutover.
- Reader pin count.
- Cutover duration.
- Rollback window.
- Retry/error counts.

Log chỉ dùng ID, sequence, error code và path logic đã rút gọn. Không ghi plaintext, token hoặc key material.

## 43. Java: xác minh digest của file staging

Ví dụ tính SHA-256 theo streaming:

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
            path,
            StandardOpenOption.READ)) {

        ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);
        long position = 0L;

        while (true) {
            buffer.clear();
            int read = channel.read(buffer, position);

            if (read < 0) {
                break;
            }
            if (read == 0) {
                throw new IOException("Đọc staging không tiến triển");
            }

            position += read;
            buffer.flip();
            digest.update(buffer);
        }
    }

    return digest.digest();
}
~~~

So sánh digest bằng constant-time comparison nếu digest được dùng trong ngữ cảnh xác thực bí mật; với checksum công khai, so sánh byte thông thường thường đủ. Quan trọng là expected digest phải đến từ backup catalog/reference đáng tin cậy. Nếu file thay đổi đồng thời trong lúc hash, kết quả có thể không đại diện cho một snapshot nhất quán; staging cần một writer duy nhất và không được publish trước validation.

## 44. Restore report và evidence độc lập

Giữ một report có thể tái lập gồm:

- Restore job ID.
- Backup/catalog ID.
- Source snapshot/generation.
- Target staging/generation.
- Tool và application version.
- Format/schema version.
- File count, byte count.
- Digest verification result.
- WAL replay range.
- Structural/semantic validation result.
- Warning/error/inconclusive.
- Cutover decision và expected CURRENT.
- Thời điểm và actor phê duyệt.

Report nên được lưu ngoài staging nếu staging sẽ bị cleanup. Nếu report được dùng làm evidence, bảo vệ integrity và quyền ghi của nó. Không coi report do cùng process tạo ra là bằng chứng độc lập nếu process đó có thể bị compromise.

## 45. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giải nén trực tiếp vào active | Trộn file cũ/mới khi crash | Restore vào staging riêng |
| Chọn backup theo tên mới nhất | Có thể chọn backup chưa hoàn tất | Dùng catalog/generation/sequence |
| Copy file không có snapshot | Backup không nhất quán | Freeze, snapshot hoặc immutable generation |
| Bỏ một incremental trong chain | Thiếu dữ liệu | Validate parent/chain trước restore |
| Tin archive path | Path traversal/ghi ngoài root | Resolve dưới staging và kiểm tra |
| Theo symbolic link từ archive | Ghi/xóa ngoài staging | Từ chối link/special file |
| Không giới hạn extracted bytes | Archive bomb/disk full | Giới hạn entry và tổng byte |
| Chỉ kiểm tra checksum file | Manifest/index vẫn có thể sai | Cross-file và semantic validation |
| Không test key | Backup không decrypt được | Test KMS/key trước cutover |
| Publish trước verify | Reader mở generation lỗi | VERIFIED rồi mới READY/CUTOVER |
| Reader đọc CURRENT nhiều lần | Một request trộn generation | Pin snapshot một lần |
| Xóa active cũ ngay | Mất rollback | Giữ rollback window |
| Rollback pointer sau write mới | Mất write phát sinh | Replay/reconcile delta |
| Rename hai thư mục và giả định atomic | Có khoảng trống/crash state | Lock, marker và protocol recovery |
| Cleanup staging theo mtime | Xóa job đang chạy | State/lease/ownership |
| Không test restore | Không biết RTO/RPO thực tế | Restore rehearsal định kỳ |

## 46. Quy trình triển khai

Khi phục hồi dữ liệu file trước khi thay thế active store:

1. Xác định RPO, backup ID, snapshot và source generation.
2. Xác minh full/incremental chain, catalog, digest và authenticity.
3. Kiểm tra key, format version và application compatibility.
4. Tính dung lượng staging, replay và rollback.
5. Tạo staging root riêng, có permission và job ID duy nhất.
6. Giải nén theo allowlist, chặn traversal, symlink và special file.
7. Giới hạn entry count, file size, total bytes và thời gian.
8. Ghi file bằng temp/CREATE_NEW, force và verify digest.
9. Replay WAL theo LSN/sequence nếu cần.
10. Kiểm tra manifest, data, index, checksum và cross-file references.
11. Chạy semantic validation và application smoke test trên staging.
12. Ghi report VERIFIED/READY và xác định expected active generation.
13. Lấy writer/metadata lock, dừng hoặc replay delta cuối.
14. Install generation đã xác minh và publish CURRENT atomically.
15. Giữ active cũ cho reader, backup và rollback.
16. Theo dõi sau cutover, kiểm tra RTO/RPO và chỉ cleanup staging khi an toàn.

## Checklist thiết kế

Trước khi thay thế dữ liệu đang dùng bằng bản restore, hãy xác nhận:

- Backup point và RPO có được xác định rõ không?
- Snapshot có nhất quán và incremental chain có đầy đủ không?
- Backup catalog/digest/signature có được xác minh không?
- Staging có độc lập với active path không?
- Archive entry có bị chặn path traversal, symlink và special file không?
- Có giới hạn entry count, total bytes, file size và compression ratio không?
- Duplicate/case-fold path collision có bị từ chối không?
- Temp file được ghi, force và verify trước khi publish không?
- WAL replay có LSN/high-water mark rõ không?
- Manifest, segment, index và key có được xác minh chéo không?
- Structural và semantic validation có đạt không?
- Application smoke test có chạy trên staging cô lập không?
- Expected CURRENT có được kiểm tra lại dưới lock không?
- Writer và reader có được phối hợp trong cutover không?
- Có crash recovery cho từng bước install/publish không?
- Active cũ có được giữ cho rollback và reader pin không?
- Rollback có xét write phát sinh sau cutover không?
- Restore report có lưu evidence và giới hạn kiểm tra không?
- Restore rehearsal có đo RTO/RPO thực tế không?

## Kết luận

Phục hồi vào khu vực riêng giữ cho active store nguyên vẹn trong suốt thời gian tải, giải nén, replay và kiểm tra backup. Staging chỉ trở thành ứng viên active sau khi backup chain, checksum, manifest, index, khóa giải mã, structural invariant và semantic invariant đều được xác minh theo policy.

Cutover cần một điểm commit rõ ràng. Với store hỗ trợ generation, publish CURRENT sau khi target đã hoàn chỉnh và reader pin snapshot một lần. Với ứng dụng dùng fixed directory, phải dừng reader/writer và dùng protocol swap có recovery marker; không giả định hai lần rename là một transaction nguyên tử.

Giữ generation cũ cho reader và rollback. Nếu target đã nhận write mới, rollback phải bảo toàn delta thay vì chỉ trỏ về dữ liệu cũ. Restore rehearsal định kỳ là cách kiểm chứng backup, key, runbook và RTO/RPO trong điều kiện thực tế. Khi staging, validation, cutover và rollback có trạng thái rõ ràng, việc phục hồi không đặt dữ liệu đang phục vụ vào trạng thái nửa cũ nửa mới.

