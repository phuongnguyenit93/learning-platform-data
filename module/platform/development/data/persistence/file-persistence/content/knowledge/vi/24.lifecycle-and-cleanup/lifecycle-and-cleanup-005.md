# Dọn tệp tạm sót lại sau khi tiến trình dừng bất thường

Khi một tiến trình bị kill, JVM crash, máy mất điện hoặc container bị dừng đột ngột, các bước cleanup trong finally và shutdown hook có thể không chạy. Tệp tạm đang được ghi, snapshot chưa publish hoặc artifact staging có thể còn lại trên đĩa. Nếu lần khởi động tiếp theo xóa tất cả file có đuôi .tmp, ứng dụng có thể xóa nhầm dữ liệu của writer còn hoạt động hoặc dữ liệu đã commit nhưng chưa kịp publish.

Dọn tệp tạm sau crash là một phần của recovery protocol. Trước khi xóa, ứng dụng phải xác định file thuộc transaction nào, writer còn hoạt động hay không, transaction đã commit chưa, artifact có dependency nào không và trạng thái journal/manifest có đáng tin cậy không. Tuổi file và tên file chỉ giúp tìm candidate; chúng không chứng minh file đã mồ côi.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, cleanup cần phối hợp với Path, Files, atomic replace, append-only journal, khóa liên tiến trình, durability và crash recovery. Mục tiêu là thu hồi staging file không còn cần thiết mà vẫn giữ nguyên dữ liệu đã commit và bằng chứng cần cho repair.

## 1. Vì sao tệp tạm còn lại sau crash?

Một quy trình ghi an toàn thường tạo file trung gian trước khi thay thế file đích:

~~~text
Create temp
    |
    v
Write payload
    |
    v
Force temp
    |
    v
Validate checksum / format
    |
    v
Publish by atomic move
    |
    v
Update manifest / commit state
    |
    v
Cleanup remaining artifacts
~~~

Crash có thể xảy ra giữa bất kỳ hai bước nào. Ví dụ:

- Crash khi temp mới được tạo nhưng chưa ghi xong.
- Crash sau khi ghi payload nhưng trước force().
- Crash sau force() nhưng trước khi ghi quyết định commit.
- Crash sau commit decision nhưng trước atomic move.
- Crash sau move nhưng trước khi manifest hoặc journal được cập nhật.
- Crash sau publish nhưng trước khi xóa sidecar metadata.

Mỗi vị trí crash để lại trạng thái khác nhau. Recovery phải dựa vào protocol và commit authority để chọn hành động.

## 2. Không xóa chỉ dựa trên tên hoặc tuổi file

Các quy tắc sau không đủ an toàn:

~~~java
if (fileName.endsWith(".tmp")) {
    Files.deleteIfExists(path);
}
~~~

Hoặc:

~~~java
if (Files.getLastModifiedTime(path).toMillis() < cutoff) {
    Files.deleteIfExists(path);
}
~~~

Tên .tmp có thể được dùng bởi writer đang chạy. Timestamp có thể bị thay đổi do copy, restore, clock skew hoặc thao tác thủ công. Một file cũ có thể đang được giữ cho reader/backup; một file mới có thể đã bị bỏ lại sau một crash.

Age threshold chỉ nên là một điều kiện sàng lọc để tìm candidate. Quyết định xóa cần thêm bằng chứng: đã lấy được recovery lock, không còn writer owner, transaction có trạng thái terminal hoặc abort được phép, không còn dependency và artifact khớp metadata đã đăng ký.

## 3. Phân biệt các loại artifact

Một staging directory có thể chứa nhiều loại file:

| Artifact | Ví dụ | Xử lý |
|---|---|---|
| Temp đang được ghi | store-a81.tmp | Defer khi writer còn sở hữu |
| Temp đã chuẩn bị | Payload đã force, chưa có commit decision | Abort/delete nếu protocol xác nhận chưa commit |
| Temp của transaction đã commit | Commit decision đã bền vững, chưa publish | Roll-forward theo protocol |
| Temp đã publish nhưng còn metadata | Target đã tồn tại, sidecar chưa cleanup | Reconcile rồi cleanup artifact thừa |
| Orphan không có transaction | File không có journal entry khớp | Quarantine hoặc điều tra |
| File hỏng/không đọc được | Header hoặc checksum sai | Giữ bằng chứng, quarantine hoặc dừng |
| File thuộc generation còn dùng | Segment/snapshot có reader hoặc backup dependency | Defer đến khi hết dependency |

Đừng gộp tất cả các trường hợp thành “file cũ”. Cleanup phải hiểu vai trò của từng artifact.

## 4. Đặt transaction ID vào tên và metadata

Mỗi lần ghi nên có transaction ID duy nhất. Tên temp có thể chứa một prefix cố định và token ngẫu nhiên:

~~~text
store-tx-7f3a2c91.tmp
store-tx-7f3a2c91.meta
~~~

Tên giúp tìm candidate nhanh nhưng không phải bằng chứng sở hữu. Metadata hoặc journal cần lưu:

- Store ID và transaction ID.
- Process instance ID hoặc writer epoch.
- Thời điểm bắt đầu và schema/format version.
- Temp path tương đối trong staging directory.
- Target generation hoặc destination key.
- Expected length và checksum/digest.
- Sequence range hoặc record count.
- Transaction state và journal sequence.

Không dùng PID làm transaction ID. PID có thể được tái sử dụng sau khi process kết thúc. Nên dùng UUID cho process instance và transaction, kèm writer epoch hoặc fencing token nếu protocol cần ngăn owner cũ tiếp tục ghi.

## 5. Journal là nguồn xác định commit authority

Recovery cần biết transaction đã commit hay chưa. Không suy luận điều đó từ việc temp file có đủ byte hoặc checksum đúng. Payload hợp lệ vẫn có thể chưa được commit.

Một state machine có thể dùng:

~~~text
BEGIN
  |
  v
WRITING
  |
  v
PREPARED
  |
  +---- abort decision ----> ABORTED
  |
  +---- commit decision ---> COMMIT_DECIDED
                                  |
                                  v
                               PUBLISHED
                                  |
                                  v
                              CLEANED
~~~

Ý nghĩa:

- BEGIN: transaction ID được đăng ký bền vững trước khi tạo temp.
- WRITING: writer đang ghi artifact.
- PREPARED: payload đã ghi và xác minh, chưa có commit decision.
- ABORTED: protocol đã quyết định hủy transaction.
- COMMIT_DECIDED: commit authority đã được ghi bền vững; recovery phải hoàn tất hoặc xử lý theo commit protocol.
- PUBLISHED: dữ liệu đã được công bố ở vị trí đích/manifest.
- CLEANED: artifact tạm và metadata không còn cần thiết đã được thu hồi.

State có thể được lưu trong append-only journal. Mỗi transition phải có sequence, transaction ID, checksum và durability rule. Khi journal không đọc được hoặc transition mâu thuẫn, trạng thái là UNKNOWN; không được coi UNKNOWN là ABORTED.

## 6. Ghi BEGIN trước khi tạo temp

Để tránh temp không có dấu vết transaction, ghi một BEGIN bền vững trước khi tạo artifact:

~~~text
1. Allocate transaction ID
2. Append BEGIN(transactionId, tempName, target)
3. Force journal
4. Create temp file
5. Write payload
6. Force temp
7. Verify length and digest
8. Append PREPARED
9. Force journal
10. Append COMMIT_DECIDED
11. Force journal
12. Atomic publish and update manifest
13. Append PUBLISHED
14. Force journal
15. Cleanup temp metadata
~~~

Thứ tự chính xác phụ thuộc storage protocol, nhưng commit decision phải là authority được ghi bền vững trước khi recovery coi transaction cần roll-forward. Nếu temp xuất hiện mà không có BEGIN khớp, coi đó là orphan chưa rõ nguồn và quarantine/điều tra thay vì xóa ngay.

## 7. Recovery lock và phối hợp với writer

Cleanup không được quét thư mục trong khi writer có thể đang tạo, ghi hoặc publish file. Một cách đơn giản là dùng store-wide exclusive lock:

1. Mọi writer phải lấy cùng lock trước khi thay đổi store/staging.
2. Recovery lấy lock độc quyền trước khi scan.
3. Nếu lock không lấy được, có process khác đang sở hữu store; recovery defer.
4. Chỉ scan và quyết định cleanup khi protocol đảm bảo không còn writer hoạt động.

Nếu writer dùng lock theo transaction hoặc partition, recovery phải lấy tập lock tương ứng hoặc dùng một recovery barrier được mọi writer tuân theo. Không được giả định lock riêng của một file tự bảo vệ toàn bộ staging directory.

FileLock thường là advisory: mọi process phải tuân theo protocol. Cần kiểm thử semantics trên filesystem triển khai, đặc biệt với network filesystem.

## 8. Dùng FileLock trong Java

Ví dụ sau lấy lock file ổn định trước khi recovery:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runRecoveryUnderLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException exception) {
            throw new IOException(
                    "Một thread trong JVM đã giữ recovery lock",
                    exception);
        }

        if (lock == null) {
            throw new IOException(
                    "Store đang được process khác sử dụng; defer recovery");
        }

        try (lock) {
            performRecovery();
        }
    }
}
~~~

performRecovery() là phần triển khai của ứng dụng. Ví dụ dùng tryLock() để không chờ vô hạn. Trong cùng JVM, vùng lock chồng lấn có thể ném OverlappingFileLockException; giữa process, lock contention thường trả về null. Lỗi I/O vẫn phải được truyền lên caller.

Giữ lock file ổn định: không xóa hoặc thay thế lock file sau khi release. Nếu một process đang khóa inode cũ còn process khác tạo lock file mới cùng tên, hai process có thể vô tình khóa hai đối tượng khác nhau trên một số filesystem.

## 9. PID và heartbeat không chứng minh writer đã chết

Không dùng các cách sau làm bằng chứng duy nhất:

- PID không còn tồn tại: PID có thể đã được tái sử dụng hoặc namespace process khác nhau.
- PID còn tồn tại: process có thể không còn là owner của transaction.
- Heartbeat quá hạn: process có thể bị pause, máy chậm hoặc clock lệch.
- Mtime cũ: file có thể đang được giữ lâu theo thiết kế.

Dùng lock do hệ điều hành quản lý hoặc lease có fencing token. Lease phải có quy tắc expiry, renewal, clock assumptions và fencing để owner cũ không thể ghi tiếp sau khi owner mới tiếp quản. Nếu không có fencing, heartbeat chỉ là tín hiệu quan sát, không phải khóa an toàn.

## 10. Phân loại candidate bằng Java NIO

Scan chỉ nên tìm file có prefix/namespace đã dành riêng. Không đi theo symbolic link khi đọc metadata:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;

static List<Path> listRegularTempCandidates(Path staging)
        throws IOException {
    List<Path> candidates = new ArrayList<>();

    try (DirectoryStream<Path> entries =
                 Files.newDirectoryStream(staging, "store-tx-*.tmp")) {
        for (Path entry : entries) {
            BasicFileAttributes attrs = Files.readAttributes(
                    entry,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);

            if (attrs.isRegularFile()) {
                candidates.add(entry);
            }
        }
    }

    return List.copyOf(candidates);
}
~~~

Ví dụ dùng List.copyOf, yêu cầu Java 10 trở lên. Hàm chỉ liệt kê regular-file candidates; nó không kết luận file stale, không đọc journal và không xóa file. Symbolic link, directory hoặc file type lạ phải được ghi nhận và xử lý theo security policy riêng.

Staging directory cần được bảo vệ để attacker không thể thay entry trong lúc recovery scan. Nếu threat model cho phép namespace bị thay đổi đồng thời, cân nhắc SecureDirectoryStream khi provider hỗ trợ và thao tác tương đối qua directory đã mở.

## 11. Kiểm tra metadata trước khi quyết định

Với mỗi candidate:

1. Xác minh path nằm trong staging directory đã cấu hình.
2. Đọc attributes với NOFOLLOW_LINKS.
3. Xác nhận file type và owner/permission theo policy.
4. Parse header/sidecar theo format version được hỗ trợ.
5. Xác minh transaction ID, temp name và store ID khớp journal.
6. Kiểm tra length, checksum và target generation.
7. Đọc trạng thái transaction mới nhất trong journal.
8. Xác định dependency: reader, snapshot, backup, index hoặc migration.
9. Chọn DEFER, ABORT, ROLL_FORWARD, QUARANTINE hoặc CLEANUP.

Không tin metadata do chính file cung cấp nếu chưa xác minh integrity. Nếu cần chống sửa đổi có chủ ý, dùng MAC/signature hoặc quyền filesystem phù hợp; checksum chỉ phát hiện thay đổi ngẫu nhiên.

## 12. Bảng quyết định recovery

| Journal state | Artifact | Hành động |
|---|---|---|
| Writer còn giữ lock | Bất kỳ state đang hoạt động | DEFER_ACTIVE |
| BEGIN/WRITING | Temp khớp transaction, không có commit decision | Abort theo protocol rồi cleanup |
| PREPARED | Temp hợp lệ, chưa commit | Abort chỉ khi protocol cho phép; nếu không, defer |
| ABORTED | Temp còn tồn tại, không còn dependency | Cleanup idempotent |
| COMMIT_DECIDED | Temp hợp lệ, target chưa publish | ROLL_FORWARD |
| COMMIT_DECIDED | Target đã publish, manifest cần reconcile | Hoàn tất publish metadata rồi verify |
| PUBLISHED | Temp/sidecar còn thừa, không có dependency | Cleanup |
| CLEANED | Artifact xuất hiện lại hoặc metadata mâu thuẫn | Quarantine và điều tra |
| Journal UNKNOWN/corrupt | Bất kỳ artifact liên quan | STOP hoặc QUARANTINE; không suy đoán |
| Không có journal entry khớp | Orphan không đăng ký | Quarantine/defer theo retention policy |

Đặc biệt, COMMIT_DECIDED không được cleanup như một temp bỏ dở. Commit authority yêu cầu recovery hoàn tất transaction hoặc báo lỗi nếu không thể.

## 13. Roll-forward và abort khác nhau thế nào?

**Abort** phù hợp khi protocol chứng minh transaction chưa có commit decision. Recovery có thể ghi ABORTED, force journal, rồi xóa temp và sidecar sau khi kiểm tra không còn dependency.

**Roll-forward** phù hợp khi commit decision đã bền vững. Recovery xác minh payload, tiếp tục atomic move hoặc cập nhật manifest theo cùng transaction ID, xác minh target rồi ghi PUBLISHED. Không tạo transaction mới cho cùng dữ liệu.

Nếu artifact đã hỏng sau commit decision, không tự chuyển thành abort. Đây là lỗi integrity cần dừng, quarantine và repair từ backup/nguồn độc lập. Commit đã được quyết định nhưng payload không còn hợp lệ là tình huống cần điều tra.

## 14. Quarantine khi chưa đủ bằng chứng

Quarantine phù hợp khi:

- Không đọc được journal hoặc metadata.
- File không có transaction ID khớp.
- Header, length hoặc checksum không hợp lệ.
- File type/owner/permission không đúng policy.
- Trạng thái commit mâu thuẫn với manifest.
- Không xác định được writer owner hoặc dependency.

Quarantine nên giữ nguyên byte gốc, ghi metadata điều tra và hạn chế quyền truy cập. Nếu di chuyển file, dùng thư mục quarantine được bảo vệ và cùng filesystem khi cần atomic move. Không sửa nội dung file gốc trong quá trình điều tra.

Nếu ngay cả thao tác quarantine cũng không an toàn hoặc không thể xác định namespace, dừng recovery và báo lỗi thay vì cố di chuyển/xóa.

## 15. Cleanup phải idempotent

Recovery có thể crash lần nữa. Vì vậy cùng một cleanup action phải chạy lại được:

- Files.deleteIfExists() cho artifact đã xác minh có thể chạy lặp.
- Journal transition phải có transaction ID và sequence để phát hiện transition đã ghi.
- Quarantine destination cần tên ổn định hoặc ID xác định để tránh nhân bản artifact.
- Manifest update phải idempotent theo generation/transaction ID.
- Không xóa source trước khi target hoặc quarantine đã được xác minh.

Nếu crash sau khi xóa temp nhưng trước khi ghi CLEANED, lần recovery sau thấy file không còn và có thể hoàn tất journal transition. Không coi việc file vắng mặt là bằng chứng transaction đã publish; phải đối chiếu target và journal.

## 16. Xóa file đã xác minh

Sau khi recovery đã giữ lock, xác minh transaction ở trạng thái abort/terminal, không có dependency và candidate nằm trong staging directory riêng, có thể xóa:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteVerifiedTemp(Path candidate) throws IOException {
    return Files.deleteIfExists(candidate);
}
~~~

Hàm trên chỉ là thao tác cuối. Caller phải hoàn tất tất cả bước xác minh và coordination trước khi gọi. Không truyền vào path lấy trực tiếp từ journal hoặc input không tin cậy mà chưa xác minh root, filename và file identity.

Nếu delete thất bại do permission, sharing violation hoặc I/O error, ghi lại candidate và retry theo policy. Không lặp vô hạn trong startup rồi chặn toàn bộ service mà không có giới hạn thời gian và alert.

## 17. Không xóa lock file sau recovery

Một lock file thường là một entry ổn định, ví dụ store.lock. Nội dung có thể rỗng; quyền và vị trí của nó cần được bảo vệ. Process mở file và khóa vùng cần thiết.

Không xóa store.lock khi recovery kết thúc. Một process khác có thể đã mở file đó và đang chờ khóa. Nếu file bị unlink rồi tạo lại, process cũ và process mới có thể khóa các file object khác nhau dù cùng tên path.

Nếu cần metadata owner/epoch, cập nhật nội dung theo protocol trong khi giữ lock. Không dùng việc xóa lock file để báo hiệu lock đã được release; close/release handle mới là thao tác giải phóng.

## 18. Stale age và retention window

Age threshold hữu ích để giảm số candidate cần điều tra:

~~~text
now - createdAt > minimumTempRetention
~~~

Nhưng chỉ xét age sau khi đã có recovery lock và xác định không còn writer owner. Chọn retention đủ lớn để bao phủ:

- Thời gian ghi tối đa của transaction.
- Thời gian pause/retry có thể xảy ra.
- Thời gian hoàn tất backup hoặc snapshot.
- Thời gian reader lease và migration dependency.
- Clock skew trong môi trường nhiều máy nếu timestamp được so sánh qua node.

Ưu tiên timestamp/sequence do journal quản lý hơn mtime của file. Không dùng wall clock đơn lẻ làm fencing mechanism.

## 19. Nhiều process và network filesystem

FileLock và atomic move có semantics phụ thuộc filesystem/provider. Với network filesystem, container volume hoặc mount chia sẻ:

- Kiểm tra lock có được thực thi xuyên process và xuyên host không.
- Xác minh atomic move có thật sự được hỗ trợ.
- Kiểm tra cache/visibility của directory entry.
- Đánh giá force và durability của server-side storage.
- Dùng một owner service nếu không thể bảo đảm lock semantics.
- Dùng distributed lease có fencing token nếu writer nằm trên nhiều host.

Không dựa vào PID cục bộ hoặc mtime từ host này để kết luận process trên host khác đã chết. Nếu không có coordination đáng tin cậy, cleanup tự động cần dừng hoặc chỉ chạy ở node được chỉ định.

## 20. Giới hạn xóa vật lý

Files.delete() loại bỏ directory entry theo semantics filesystem; nó không chứng minh các byte đã biến mất khỏi thiết bị. SSD wear leveling, copy-on-write, snapshot, backup và journal có thể giữ bản cũ.

Nếu temp chứa secret:

- Dùng encryption-at-rest và quản lý key phù hợp.
- Giảm thời gian lưu và quyền truy cập.
- Bảo vệ quarantine/backup giống dữ liệu chính.
- Xóa key hoặc retire artifact theo retention policy nếu kiến trúc mã hóa hỗ trợ.
- Không quảng bá delete như secure erase.

Secure erasure là vấn đề của storage stack và chính sách thiết bị, không chỉ là một lệnh Java.

## 21. Cleanup khi disk gần đầy

Temp file có thể chiếm nhiều dung lượng sau crash. Tuy nhiên xóa nhầm transaction đã commit nguy hiểm hơn việc tạm thời thiếu dung lượng.

Ưu tiên:

1. Đo dung lượng theo staging namespace và loại artifact.
2. Dọn các transaction ABORTED đã xác minh.
3. Dọn artifact PUBLISHED không còn dependency.
4. Quarantine orphan theo quota có giới hạn.
5. Không xóa COMMIT_DECIDED hoặc UNKNOWN chỉ để giải phóng disk.
6. Cảnh báo khi quarantine/staging vượt quota.

Nếu hết disk khiến recovery không thể ghi journal hoặc quarantine metadata, giữ nguyên dữ liệu và báo lỗi vận hành. Có thể cần cấp vùng reserve riêng cho recovery metadata.

## 22. Observability và audit

Theo dõi:

- Số temp file theo transaction state.
- Tổng byte trong staging và quarantine.
- Tuổi candidate cũ nhất.
- Số transaction abort, roll-forward, defer và quarantine.
- Số journal entry UNKNOWN/corrupt.
- Số lock contention và recovery defer.
- Số cleanup failure theo exception class.
- Thời gian recovery và số artifact xử lý mỗi lần.
- Số temp không có journal entry tương ứng.

Audit event nên ghi store ID, transaction ID, path tương đối, state trước/sau, action, reason code, process instance/epoch và timestamp. Không ghi payload nhạy cảm hoặc secret vào log.

## 23. Runbook khi phát hiện nhiều temp file sau crash

1. Ngừng nhận write mới hoặc đưa store vào recovery mode.
2. Lấy recovery lock theo protocol.
3. Kiểm tra journal có đọc được và sequence có liên tục không.
4. Scan staging directory, không follow symbolic link.
5. Đối chiếu từng candidate với transaction ID và metadata.
6. Phân loại ACTIVE, ABORTED, COMMIT_DECIDED, PUBLISHED hoặc UNKNOWN.
7. Abort/cleanup các transaction chưa commit theo policy.
8. Roll-forward transaction đã commit.
9. Quarantine orphan hoặc artifact hỏng.
10. Xác minh manifest, generation, checksum và index sau recovery.
11. Ghi audit/metrics và chỉ mở lại writer khi store nhất quán.

Nếu nhiều file cùng hỏng hoặc journal có sequence gap, dừng cleanup tự động và kiểm tra filesystem, thiết bị, backup/restore và phiên bản writer.

## 24. Kiểm thử crash recovery

Các test nên bao gồm:

1. Crash ngay sau BEGIN trước khi tạo temp.
2. Crash sau create trước khi ghi payload.
3. Crash giữa payload.
4. Crash sau force temp trước PREPARED.
5. Crash sau PREPARED trước commit decision.
6. Crash sau COMMIT_DECIDED trước atomic move.
7. Crash sau move trước manifest update.
8. Crash sau manifest update trước PUBLISHED.
9. Crash sau PUBLISHED trước cleanup.
10. Recovery crash giữa quarantine hoặc delete và chạy lại idempotently.
11. Writer còn giữ lock thì recovery phải defer.
12. Hai process cùng khởi động recovery không được xử lý đồng thời.
13. Journal UNKNOWN/corrupt không được tự động xóa candidate.
14. Orphan không có transaction entry được quarantine.
15. Temp symlink hoặc file type lạ không được follow.
16. Target đã publish nhưng temp/sidecar còn lại được reconcile.
17. Transaction COMMIT_DECIDED được roll-forward, không abort.
18. ABORTED artifact được cleanup mà không ảnh hưởng record khác.
19. Reader/backup dependency còn tồn tại thì cleanup bị defer.
20. Disk-full hoặc permission error không làm mất commit evidence.

Kiểm thử bằng cách dừng process tại các fault point có kiểm soát, rồi khởi động recovery nhiều lần. Xác minh cả dữ liệu cuối, journal, manifest, artifact và audit log.

## 25. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Xóa mọi file .tmp khi startup | Mất temp của writer hoặc transaction đã commit | Recovery lock và commit authority |
| Dùng mtime làm bằng chứng orphan | Xóa file còn sống hoặc dependency | Age chỉ là heuristic |
| Dựa vào PID/heartbeat | PID reuse hoặc pause gây kết luận sai | OS lock hoặc lease có fencing |
| Cleanup trước khi lấy lock | Race với writer/publisher | Recovery barrier trước scan |
| Xem PREPARED là đã commit | Công bố dữ liệu chưa được quyết định | Phân biệt PREPARED và COMMIT_DECIDED |
| Xóa COMMIT_DECIDED temp | Mất dữ liệu đã được commit | Roll-forward |
| UNKNOWN được coi là ABORTED | Xóa dữ liệu khi journal hỏng | Stop/quarantine và báo lỗi |
| Xóa lock file sau release | Hai process có thể khóa hai file object khác nhau | Giữ lock file ổn định |
| Quarantine sau khi sửa byte gốc | Mất bằng chứng điều tra | Giữ nguyên raw artifact |
| Cleanup không idempotent | Crash recovery tạo duplicate hoặc mất metadata | Stable ID và transition có kiểm tra |
| Dùng delete như secure erase | Byte có thể còn trong snapshot/SSD/backup | Encryption và retention policy |

## 26. Checklist triển khai

- [ ] Temp có transaction ID và namespace riêng.
- [ ] BEGIN được ghi bền vững trước khi tạo artifact.
- [ ] Journal có state machine và commit authority rõ ràng.
- [ ] Mọi writer và recovery tuân theo cùng lock/barrier.
- [ ] Lock file ổn định, không bị xóa/thay sau release.
- [ ] PID/mtime/heartbeat không được dùng làm bằng chứng duy nhất.
- [ ] Scan bằng DirectoryStream và NOFOLLOW_LINKS.
- [ ] Kiểm tra owner, file type, metadata, length và digest.
- [ ] Phân biệt ABORTED, COMMIT_DECIDED, PUBLISHED và UNKNOWN.
- [ ] Roll-forward transaction đã commit.
- [ ] Quarantine artifact không rõ nguồn hoặc bị hỏng.
- [ ] Chỉ delete khi không còn writer/reader/backup dependency.
- [ ] Cleanup idempotent và giữ exception gốc.
- [ ] Có quota, metrics, audit và runbook.
- [ ] Test crash tại từng transition và chạy recovery lặp lại.

## 27. Tự kiểm tra

1. Vì sao tên .tmp và mtime không chứng minh file đã mồ côi?
2. Vì sao BEGIN nên được ghi trước khi tạo temp?
3. PREPARED khác COMMIT_DECIDED như thế nào?
4. Recovery lock ngăn race với writer ra sao?
5. Vì sao PID hoặc heartbeat không đủ để chứng minh process đã chết?
6. Khi journal UNKNOWN, ứng dụng nên xử lý temp như thế nào?
7. Transaction COMMIT_DECIDED cần roll-forward vì lý do gì?
8. Vì sao không nên xóa lock file sau khi release FileLock?
9. Cleanup idempotent giúp xử lý crash lần thứ hai như thế nào?
10. Files.delete() có bảo đảm xóa vật lý byte khỏi SSD và backup không?

Dọn tệp tạm sau crash phải bắt đầu bằng coordination và xác định commit authority. Recovery lấy lock, đối chiếu candidate với journal/manifest, rồi chọn defer, abort, roll-forward, quarantine hoặc cleanup. Tuổi và tên file chỉ hỗ trợ tìm kiếm; chúng không thay thế bằng chứng transaction. Giữ nguyên artifact khi trạng thái chưa rõ, làm cleanup idempotent và chỉ mở lại writer sau khi store đã được xác minh nhất quán.
