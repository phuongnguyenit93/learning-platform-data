# Kiểm thử thay thế tệp khi còn người đọc

## Mục tiêu của bài học

Thay thế một file đang được nhiều reader sử dụng là tình huống dễ tạo lỗi đồng thời trong hệ thống lưu trữ bằng tệp. Writer có thể ghi dữ liệu mới vào file tạm rồi rename sang tên chính; trong lúc đó reader có thể đang mở file cũ, đang đọc một phần nội dung, đang resolve path hoặc chuẩn bị mở channel. Kết quả phụ thuộc vào cách reader truy cập dữ liệu, cách writer publish file và semantics của filesystem/operating system.

Một bài kiểm thử chỉ gọi Files.move rồi xác nhận file đích có nội dung mới chưa đủ. Cần kiểm tra reader đang mở có tiếp tục thấy phiên bản cũ không, reader mới có thấy phiên bản mới không, request có bị trộn hai phiên bản không, replace có thất bại khi handle đang mở không, và hệ thống phục hồi ra sao nếu process crash giữa các bước.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, thay thế file có thể xảy ra khi cập nhật manifest, CURRENT pointer, index, snapshot, cấu hình store hoặc một record được publish theo atomic replace. Bài học này tập trung xây dựng kiểm thử đồng thời có thể lặp lại, quan sát được và chạy trên filesystem thực tế.

Bài học này trình bày:

- Hợp đồng đọc khi file được thay thế.
- Khác biệt giữa sửa tại chỗ và temp-plus-rename.
- Reader giữ handle, reader mở lại path và reader pin generation.
- Khác biệt quan trọng giữa POSIX và Windows.
- Giới hạn của ATOMIC_MOVE, FileLock và force.
- Thiết kế test đồng thời có synchronization rõ ràng.
- Kiểm thử old-reader/new-reader và snapshot consistency.
- Kiểm thử nhiều reader, nhiều writer và nhiều process.
- Fault injection, crash recovery và test matrix.
- Java NIO/JUnit examples và cách diễn giải kết quả.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Xác định hợp đồng thay thế trước khi test

Trước khi viết test, cần trả lời reader được phép quan sát điều gì khi writer thay file.

Một hợp đồng phổ biến với temp-plus-rename:

- Reader đã mở file cũ được phép tiếp tục đọc snapshot cũ.
- Reader mở file sau khi publish thành công sẽ đọc snapshot mới.
- Một reader không được nhận dữ liệu trộn giữa hai phiên bản.
- Reader không được thấy file mới ở trạng thái ghi dở.
- Writer chỉ publish sau khi file tạm đã ghi đủ và force theo durability policy.
- Nếu filesystem không hỗ trợ atomic replacement theo yêu cầu, operation phải báo rõ hoặc dùng protocol khác.

Hợp đồng này không tự động đúng trên mọi OS và filesystem. Cần xác định semantics mục tiêu rồi kiểm thử trên từng nền tảng được hỗ trợ.

## 2. Phân biệt ba kiểu reader

| Kiểu reader | Cách hoạt động | Rủi ro khi replace |
|---|---|---|
| Open-handle reader | Mở channel một lần và đọc qua handle đó | Có thể tiếp tục thấy object cũ trên POSIX; behavior khi delete/replace khác trên Windows |
| Reopen-by-path reader | Mỗi lần đọc lại mở cùng pathname | Có thể thấy phiên bản khác giữa các lần mở |
| Generation-pinned reader | Đọc pointer một lần rồi giữ generation ID/path bất biến | Snapshot rõ ràng, dễ kiểm thử và giữ lâu |

Không thể kết luận một reader an toàn chỉ vì nó dùng FileChannel. Cần biết channel được mở lúc nào, giữ bao lâu và có mở lại path giữa các phần của request hay không.

## 3. Sửa file tại chỗ khác với thay thế nguyên tử

Sửa tại chỗ thường gồm mở file đích với TRUNCATE_EXISTING rồi ghi nội dung mới. Reader có thể gặp:

- File rỗng sau truncate nhưng trước khi write.
- Nội dung mới chỉ được ghi một phần.
- Kích thước file thay đổi trong lúc reader đang đọc.
- Header mới đi cùng payload cũ hoặc ngược lại.
- Checksum không khớp.
- Reader cũ và writer cùng thao tác trên một object file.

Temp-plus-rename tách quá trình build khỏi pathname active:

~~~text
active.data       -> phiên bản cũ
active.data.tmp   -> writer đang tạo phiên bản mới

write + force + validate temp
          |
          v
atomic move temp -> active.data
~~~

Nếu provider hỗ trợ atomic replacement với semantics cần thiết, pathname active chuyển từ phiên bản cũ sang phiên bản mới tại một điểm. Reader không nên thấy file tạm dở dang qua tên active.

## 4. Atomic visibility không đồng nghĩa durability

Atomic move nói về việc thay đổi tên/path được quan sát như một thao tác nguyên tử theo semantics provider. Nó không tự chứng minh dữ liệu và directory entry sẽ tồn tại sau mất điện.

Phân biệt:

- Visibility: reader thấy phiên bản cũ hoặc mới.
- File durability: nội dung file đã được force theo khả năng provider.
- Directory durability: rename/create/delete entry đã bền vững.
- Application consistency: manifest, data, index và pointer cùng mô tả một trạng thái hợp lệ.

Một test visibility có thể PASS trong khi durability sau power loss chưa được chứng minh. Ghi riêng kết quả của từng loại.

## 5. POSIX và Windows có semantics khác nhau

Trên nhiều filesystem POSIX, process có thể rename pathname trong khi reader vẫn giữ file descriptor mở. Reader tiếp tục truy cập inode cũ; pathname sau rename trỏ tới file mới. Nhưng behavior cụ thể còn phụ thuộc filesystem và cách mở file.

Trên Windows, việc thay hoặc xóa file đang mở có thể bị chặn bởi sharing mode của handle. Java FileChannel không cung cấp một API portable để caller tùy chọn đầy đủ delete-sharing flags. Vì vậy replace có thể thành công trên một môi trường và thất bại với AccessDeniedException hoặc lỗi provider trên môi trường khác.

Không viết test với giả định "file đang mở thì replace luôn thành công" hoặc "file đang mở thì replace luôn thất bại". Hãy kiểm tra hợp đồng trên OS/filesystem đích và ghi rõ môi trường.

## 6. ATOMIC_MOVE có giới hạn cần hiểu

Files.move với StandardCopyOption.ATOMIC_MOVE yêu cầu atomic filesystem move. Nếu provider không hỗ trợ, có thể ném AtomicMoveNotSupportedException.

Khi ATOMIC_MOVE được chỉ định, các option khác có thể bị bỏ qua và hành vi khi target đã tồn tại phụ thuộc implementation. Đừng dựa vào REPLACE_EXISTING như một cam kết portable kết hợp với ATOMIC_MOVE trên mọi provider.

Các lựa chọn thiết kế:

- Dùng tên generation duy nhất, chưa tồn tại, rồi publish pointer riêng.
- Kiểm thử replacement target tồn tại trên đúng provider.
- Nếu replace active path bắt buộc, xác định rõ provider contract.
- Không tự động fallback sang copy/delete nếu yêu cầu là atomic visibility.
- Báo lỗi rõ nếu guarantee không đạt.

Generation-specific file cộng CURRENT pointer thường dễ kiểm soát hơn thay một data file lớn đang được mở.

## 7. Thiết kế generation để giảm race

Một layout:

~~~text
store/
  generations/
    gen-000041/
      data.bin
      manifest
    gen-000042/
      data.bin
      manifest
  CURRENT
~~~

Writer tạo gen-000042 hoàn chỉnh, force và validate trước khi publish CURRENT. Reader đọc CURRENT một lần, pin generation ID và mở file trong generation đó.

Reader A có thể tiếp tục dùng gen-000041 trong khi reader B bắt đầu dùng gen-000042. Cleanup chỉ xóa generation cũ sau khi không còn reader pin hoặc retention reference.

Cách này biến bài toán replace file đang mở thành bài toán publish một pointer nhỏ và quản lý vòng đời generation.

## 8. Reader phải pin snapshot trong toàn request

Một lỗi phổ biến là reader đọc CURRENT trước mỗi file hoặc mỗi page:

1. Đọc page đầu từ generation 41.
2. Writer publish generation 42.
3. Reader đọc page sau từ generation 42.
4. Kết quả chứa dữ liệu của hai snapshot.

Reader nên:

1. Đọc CURRENT một lần.
2. Parse generation ID và manifest digest.
3. Verify manifest.
4. Acquire pin/lease cho generation.
5. Thực hiện toàn bộ request trên generation đã chọn.
6. Release pin khi hoàn tất.

Với pagination qua nhiều request, continuation token cần chứa generation/snapshot ID hoặc một snapshot token có thời hạn.

## 9. Reader mở lại path có thể nhìn thấy phiên bản khác

Ngay cả khi atomic replace hoạt động đúng, reader mở path nhiều lần có thể thấy:

- Lần mở đầu lấy file cũ.
- Writer thay path.
- Lần mở sau lấy file mới.

Đây không phải torn file; mỗi lần open có thể nhận một object hoàn chỉnh khác nhau. Vấn đề là request logic bị trộn snapshot.

Nếu cần consistency xuyên nhiều lần mở, dùng generation-pinned path hoặc giữ handle phù hợp. Không dùng pathname mutable làm định danh snapshot.

## 10. FileChannel đang mở có giữ snapshot không?

Một FileChannel đại diện cho file object đã được mở, nhưng cách pathname thay đổi ảnh hưởng tới file object ra sao phụ thuộc OS/filesystem. Trên POSIX thường có thể tiếp tục truy cập object cũ sau rename; trên Windows replacement có thể bị chặn bởi sharing semantics.

Ngoài ra, nếu file bị sửa nội dung tại chỗ, handle cũ vẫn thấy thay đổi trên cùng file object. Giữ channel không biến in-place mutation thành snapshot.

Muốn snapshot ổn định, dùng immutable generation hoặc cơ chế snapshot filesystem/database đã được xác minh.

## 11. MappedByteBuffer cần được test riêng

Memory mapping có lifecycle và semantics riêng. MappedByteBuffer có thể tiếp tục tham chiếu vùng file đã map; việc thay pathname không đồng nghĩa mapping tự chuyển sang file mới. Trên một số nền tảng, truncate hoặc thay file trong lúc mapping tồn tại có thể dẫn đến lỗi hoặc behavior khác dự kiến.

Nếu storage dùng FileChannel.map:

- Test reader giữ mapping qua cutover.
- Test writer không truncate mapped file.
- Test mapping close/unmap lifecycle theo khả năng runtime.
- Không giả định unmap tức thì chỉ vì buffer không còn reference.
- Giữ generation cũ cho tới khi mọi mapping/reader đã kết thúc theo policy.

Java 11 không có API public portable để force unmap một MappedByteBuffer ngay lập tức. Thiết kế nên tránh phụ thuộc vào unmap tức thời.

## 12. Xác định các điểm đồng bộ trong test

Không dùng Thread.sleep để đoán reader đã mở file hoặc writer đã publish. Dùng CountDownLatch, CyclicBarrier, Phaser hoặc queue để tạo thứ tự rõ ràng.

Một test xác định có thể dùng:

~~~text
Reader:
  open old file
  signal opened
  wait for writer published
  read remaining bytes from old handle

Writer:
  wait reader opened
  write and force temp
  replace active path
  signal published

New reader:
  wait published
  open active path
  read new content
~~~

Nếu test không có barrier/latch, nó có thể PASS hoặc FAIL tùy scheduler và không tái lập được.

## 13. Test cần phân biệt old reader và new reader

Đặt nội dung phiên bản rõ ràng:

~~~text
VERSION=41
PAYLOAD=old-value
CHECKSUM=...
~~~

Phiên bản mới:

~~~text
VERSION=42
PAYLOAD=new-value
CHECKSUM=...
~~~

Reader cũ giữ handle đã mở trước publish. Reader mới mở path sau publish. Assertions:

- Reader cũ nhận kết quả phù hợp với semantics platform được định nghĩa.
- Reader mới nhận version 42 sau khi publish thành công.
- Không có kết quả kết hợp version 41 với payload 42.
- Checksum của mỗi snapshot hợp lệ.
- Writer không công bố file tạm trước khi hoàn chỉnh.

Nếu platform không cho replace khi old handle đang mở, test phải ghi nhận replace bị từ chối theo contract và xác minh active file cũ vẫn nguyên vẹn.

## 14. Test không được chỉ so sánh byte cuối cùng

Nếu chỉ đọc active file sau khi writer hoàn tất, test không biết reader trong lúc replace đã thấy gì.

Cần quan sát kết quả tại nhiều thời điểm:

- Reader mở trước khi temp được ghi.
- Reader mở sau khi temp được ghi nhưng trước publish.
- Reader mở ngay sau publish.
- Reader giữ handle xuyên qua publish.
- Reader mở lại path nhiều lần.
- Reader bị pause giữa hai lần read.
- Reader giữ snapshot qua nhiều file trong generation.

Ghi lại version/checksum mà từng reader quan sát để phát hiện snapshot mixing.

## 15. Test in-place replacement để chứng minh rủi ro

Một test đối chứng có thể cố ý truncate active file rồi ghi từng phần, trong khi reader đọc. Không nên dùng pattern này trong production nếu contract yêu cầu snapshot atomic.

Mục tiêu test:

- Chứng minh reader có thể thấy file ngắn hoặc partial.
- Xác minh parser/checksum từ chối dữ liệu không đầy đủ.
- Đảm bảo application không trả partial record như dữ liệu hợp lệ.
- So sánh với temp-plus-rename hoặc generation publish.

Không yêu cầu test luôn bắt được race; race có thể khó tái hiện nếu payload nhỏ hoặc cache nhanh. Dùng barrier để dừng writer sau truncate và trước write tiếp theo.

## 16. Dùng payload lớn có cấu trúc kiểm tra được

Payload test nên có:

- Magic/version.
- Sequence hoặc generation ID.
- Length.
- Repeated pattern hoặc deterministic payload.
- Checksum cuối.
- Có thể thêm record count và footer.

Payload lớn hơn một block giúp test nhiều lần read. Mỗi byte có thể được suy ra từ index hoặc checksum để phát hiện trộn dữ liệu.

Ví dụ:

~~~text
header: version=42, length=1048576
payload: byte[i] = pattern(version, i)
footer: SHA-256(header || payload)
~~~

Nếu reader nhận header 42 nhưng payload từ 41, checksum phải thất bại. Đừng chỉ kiểm tra file length vì hai phiên bản có thể có cùng kích thước.

## 17. Java: helper ghi file hoàn chỉnh vào temp

Ví dụ writer tạo một file tạm cạnh target và force trước publish:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path writeCompleteTemp(Path target, byte[] content)
        throws IOException {

    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Target không có parent directory");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, target.getFileName().toString(), ".tmp");

    boolean complete = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi temp không tiến triển");
                }
            }
            channel.force(true);
        }

        complete = true;
        return temporary;
    } finally {
        if (!complete) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Hàm chỉ chuẩn bị temp, chưa publish. Caller cần xác minh nội dung và dùng một policy replace đã kiểm thử. Production code cũng cần validate target nằm dưới root được phép và bảo vệ parent directory khỏi thay đổi không tin cậy.

## 18. Java: publish với atomic move

Ví dụ này yêu cầu atomic move và báo lỗi nếu provider không hỗ trợ:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishAtomic(Path temporary, Path target)
        throws IOException {

    try {
        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Provider không hỗ trợ atomic move", e);
    }
}
~~~

Đoạn code là ví dụ API, không phải guarantee rằng mọi provider sẽ replace target đang tồn tại theo cùng cách. Kiểm thử target-exists behavior, reader-open behavior và exception thực tế trên từng OS/filesystem. Nếu yêu cầu portable mạnh, publish generation có tên duy nhất rồi thay CURRENT pointer đã được thiết kế riêng.

## 19. Kiểm thử reader giữ channel mở

Một test JUnit 5 có thể dùng CountDownLatch để giữ channel mở qua thời điểm writer publish. Nội dung kỳ vọng cần phụ thuộc platform contract:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReplaceWhileReadingTest {
    @TempDir
    Path directory;

    @Test
    void readerHandleSeesOldSnapshotAfterAtomicReplace()
            throws Exception {

        Path active = directory.resolve("active.data");
        byte[] oldBytes = "version-41".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        byte[] newBytes = "version-42".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        Files.write(active, oldBytes);

        CountDownLatch opened = new CountDownLatch(1);
        CountDownLatch continueRead = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<byte[]> oldRead = executor.submit(() -> {
                try (FileChannel channel = FileChannel.open(
                        active, StandardOpenOption.READ)) {
                    opened.countDown();
                    if (!continueRead.await(10, TimeUnit.SECONDS)) {
                        throw new AssertionError("Timeout chờ publish");
                    }

                    ByteBuffer buffer = ByteBuffer.allocate(oldBytes.length);
                    readFully(channel, buffer, 0L);
                    return buffer.array();
                }
            });

            assertTrue(opened.await(10, TimeUnit.SECONDS));

            Path temporary = writeCompleteTemp(active, newBytes);
            boolean published = false;
            try {
                publishAtomic(temporary, active);
                published = true;
            } finally {
                if (!published) {
                    Files.deleteIfExists(temporary);
                }
            }

            continueRead.countDown();
            byte[] observedByOldReader = oldRead.get(10, TimeUnit.SECONDS);

            assertArrayEquals(oldBytes, observedByOldReader);
            assertArrayEquals(newBytes, Files.readAllBytes(active));
        } finally {
            continueRead.countDown();
            executor.shutdownNow();
        }
    }

    private static void readFully(
            FileChannel channel,
            ByteBuffer buffer,
            long position) throws java.io.IOException {
        while (buffer.hasRemaining()) {
            int read = channel.read(buffer, position);
            if (read < 0) {
                throw new java.io.EOFException("File kết thúc sớm");
            }
            if (read == 0) {
                throw new java.io.IOException("Đọc file không tiến triển");
            }
            position += read;
        }
        buffer.flip();
    }
}
~~~

Test này dành cho provider profile bảo đảm replace thành công khi reader cũ đang giữ handle. Trên provider chặn thao tác đó, viết test riêng: assert replace ném đúng exception/provider error đã xác nhận, active vẫn chứa oldBytes, temp còn nguyên hoặc được cleanup theo policy, rồi reader cũ đọc được oldBytes. Không bắt mọi FileSystemException rồi coi là kết quả mong đợi; lỗi disk full, permission và unsupported atomic move phải làm test thất bại riêng.

## 20. Tránh làm test che giấu lỗi bằng catch quá rộng

Không viết:

~~~java
try {
    publishAtomic(temp, active);
} catch (IOException ignored) {
    // Assume Windows behavior.
}
~~~

Cách này biến disk full, permission denied, invalid path và unsupported atomic move thành kết quả test được chấp nhận.

Thay vào đó:

- Catch đúng exception đã được xác định trong môi trường.
- Kiểm tra error code/provider reason nếu có adapter.
- Xác minh active vẫn có nội dung cũ.
- Xác minh temp còn nguyên hoặc được cleanup theo policy.
- Fail test với lỗi không thuộc danh sách cho phép.
- Ghi OS, filesystem và JDK vào test report.

## 21. Test reader mới sau publish

Sau khi publish thành công, reader mới phải mở pathname và nhận đúng version mới.

Assertions tối thiểu:

- File tồn tại.
- Header version là version mới.
- Length khớp.
- Checksum hợp lệ.
- Không còn temp file được hiểu nhầm là active.
- Manifest/pointer tham chiếu đúng generation.
- Không đọc được file partial.

Nếu publish thất bại, reader mới phải tiếp tục thấy active cũ hoặc application phải báo store unavailable theo contract; không được thấy một file mới dở dang.

## 22. Test reader mở giữa lúc temp đang được ghi

Đây là thời điểm quan trọng để chứng minh temp name không bị lộ qua active API.

Quy trình:

1. Writer tạo temp.
2. Writer ghi header và một phần payload.
3. Writer dừng tại barrier.
4. Reader mở active path.
5. Reader phải đọc trọn snapshot cũ.
6. Writer ghi nốt payload, force và publish.
7. Reader mới mở active path và đọc snapshot mới.

Nếu reader có thể enumerate thư mục, test phải xác nhận temp file bị loại khỏi namespace active hoặc được đặt trong staging riêng mà reader không scan.

## 23. Test nhiều reader đồng thời

Một writer publish nhiều generation liên tiếp trong khi nhiều reader chạy lookup/scan.

Mỗi reader nên:

- Pin generation một lần.
- Đọc một hoặc nhiều record trong cùng generation.
- Kiểm tra version, sequence và checksum.
- Ghi nhận generation đã quan sát.
- Release pin.

Kết quả hợp lệ là mỗi request nhất quán với một generation. Không yêu cầu mọi reader cùng lúc chuyển sang generation mới; reader đã pin cũ được phép hoàn tất theo contract.

## 24. Test reopen-by-path để phát hiện snapshot mixing

Tạo một reader cố ý mở active path cho từng phần record. Writer publish giữa hai lần open.

Test nên chứng minh reader này có thể thấy hai version khác nhau và từ đó xác nhận API production phải pin generation hoặc handle. Đây là test kiến trúc: nó làm rõ behavior của một pattern không an toàn nếu yêu cầu snapshot consistency.

Không dùng kết quả test này để kết luận atomic move bị torn. Mỗi lần open có thể trả về một file hoàn chỉnh khác nhau.

## 25. Stress test với generation và checksum

Stress test có thể chạy:

- Một hoặc vài writer tạo generation tăng dần.
- Nhiều reader liên tục mở CURRENT và đọc dữ liệu.
- Mỗi generation có header version, payload deterministic và digest.
- Reader xác minh toàn bộ dữ liệu thuộc cùng version.
- Writer ghi metric số lần publish và lỗi.
- Reader ghi metric checksum failure, missing file và mixed version.

Assertions:

- Không có checksum failure.
- Không có manifest trỏ tới file chưa publish.
- Không có generation bị xóa khi reader pin.
- Reader mới không chọn generation cũ sau khi pointer mới đã commit và cache policy yêu cầu reload.
- Reader cũ có thể hoàn tất trên generation cũ.

Chạy đủ lâu và nhiều vòng nhưng không chỉ dựa vào stress test; cần deterministic tests cho từng interleaving quan trọng.

## 26. Test reader pin và cleanup race

Kịch bản:

1. Reader A pin gen-41.
2. Writer publish gen-42.
3. Cleanup thấy gen-41 không còn CURRENT.
4. Cleanup phải phát hiện reader pin và không xóa gen-41.
5. Reader A đọc xong và release.
6. Cleanup chạy lại và có thể xóa gen-41 theo retention policy.

Test thêm trường hợp process reader crash và lease hết hạn. Không xóa chỉ vì một in-memory reference count của process writer bằng 0.

## 27. Test hai writer cùng publish

Hai writer có thể cùng đọc CURRENT=41, cùng tạo candidate generation và cùng muốn publish.

Nếu không có coordinator/CAS, writer sau có thể ghi đè pointer mà không biết writer trước đã commit. Test cần xác minh:

- Chỉ writer có expected base generation còn hợp lệ được publish.
- Writer stale bị từ chối hoặc rebase.
- Generation ID không bị trùng.
- Không có CURRENT trỏ tới artifact chưa hoàn chỉnh.
- Orphan generation được cleanup theo policy.

Có thể dùng metadata lock hoặc compare-and-swap protocol dựa trên pointer version. FileLock chỉ là một phần của protocol và cần test liên tiến trình.

## 28. Test FileLock trong cùng JVM và nhiều process

FileLock có semantics phụ thuộc hệ điều hành và filesystem; trên một số provider lock là advisory. OverlappingFileLockException có thể xuất hiện khi cùng JVM yêu cầu overlapping lock trên cùng file region.

Test riêng:

- Hai thread cùng JVM tranh lock.
- Hai FileChannel trong cùng JVM.
- Hai process riêng cùng mở lock file.
- Process giữ lock rồi crash.
- Network filesystem nếu được hỗ trợ.
- Lock timeout và retry.
- Lock file bị thay hoặc xóa.

Không coi lock file tồn tại là bằng chứng lock đang được giữ. OS lock và lock metadata của ứng dụng là hai thứ khác nhau.

## 29. Test nhiều process bằng ProcessBuilder

Thread test không mô phỏng đầy đủ process boundary. Dùng ProcessBuilder khởi chạy hai JVM độc lập:

- Process A mở reader và giữ handle.
- Process B ghi temp và thử publish.
- Hai process trao đổi barrier qua pipe, socket localhost hoặc file coordination có sequence.
- Parent process thu exit code, stdout/stderr và timeout.
- Sau test, kiểm tra active file, temp, manifest và lock state.

Không dùng sleep cố định làm cơ chế đồng bộ. Dùng ready marker có atomic create, named pipe hoặc protocol IPC có timeout.

Test process crash bằng cách terminate child tại điểm đã đánh dấu. Đừng dùng kill -9 như cách duy nhất; trên Windows cần cơ chế terminate tương ứng và kiểm tra handle được OS giải phóng.

## 30. Test thay thế khi reader dùng Files.readAllBytes

Files.readAllBytes mở file, đọc nội dung rồi đóng resource bên trong operation. Nếu replace xảy ra đồng thời, test cần xác định provider cho phép kết quả nào.

Không giả định readAllBytes tạo snapshot giao dịch. Nếu file bị sửa tại chỗ, kết quả có thể phản ánh nội dung thay đổi; nếu path bị replace, handle đã mở có thể tiếp tục trỏ object cũ tùy OS.

Với pointer nhỏ, dùng format có length/checksum và retry khi đọc pointer bị lỗi theo protocol. Với data lớn, mở generation bất biến thay vì đọc active pathname đang thay đổi.

## 31. Test checksum và framing khi reader gặp partial data

Nếu reader thấy file thiếu byte hoặc header không hợp lệ:

- Không trả record một phần.
- Không bỏ qua checksum failure.
- Phân biệt EOF bất thường với end-of-file hợp lệ.
- Ghi error code và generation ID.
- Không tự động ghi đè active file để "sửa".
- Chuyển sang recovery/restore nếu corruption đã được xác nhận.

Một reader có thể đọc header, allocate payload, đọc footer. Test phải inject truncate giữa từng bước và xác nhận parser từ chối dữ liệu.

## 32. Test memory mapping và channel close

Nếu application dùng MappedByteBuffer, kiểm tra:

- Reader mapping file cũ trước cutover.
- Writer publish generation mới.
- Reader mapping cũ tiếp tục hoặc lỗi theo contract platform.
- Cleanup không xóa generation khi mapping còn cần.
- Channel close không bị nhầm với unmap.
- Repeated map/unmap không làm cạn address space hoặc handle.

Nếu application dùng FileChannel, kiểm tra reader đóng channel sau request và cleanup có thể hoàn tất. Không dựa vào GC để quyết định thời điểm release file.

## 33. Test rename target đã tồn tại

ATOMIC_MOVE khi target đã tồn tại có behavior phụ thuộc provider. Cần test các trường hợp:

- Target không tồn tại.
- Target tồn tại và không mở.
- Target tồn tại và reader đang mở.
- Target tồn tại và bị lock.
- Source/target cùng filesystem.
- Source/target khác filesystem.
- Target là directory.
- Target là symbolic link nếu provider hỗ trợ.

Ghi nhận exception cụ thể. Nếu semantics không đáp ứng yêu cầu, đổi layout sang generation unique và pointer publish.

## 34. Test force và crash quanh publish

Các điểm fault injection:

1. Sau create temp.
2. Sau ghi header.
3. Giữa payload.
4. Sau ghi hết nhưng trước force.
5. Sau force nhưng trước validate.
6. Sau validate nhưng trước move.
7. Ngay sau move.
8. Sau move nhưng trước cập nhật manifest/state.
9. Sau CURRENT replace.
10. Trước khi release lock.

Sau restart, xác minh:

- CURRENT trỏ generation cũ hoặc mới theo commit point.
- Pointer không trỏ file thiếu.
- Temp/orphan được nhận diện.
- Generation cũ không bị xóa quá sớm.
- Reader mới không đọc partial.
- Recovery có thể hoàn tất hoặc rollback theo state machine.

Process kill test không mô phỏng mọi dạng power loss. Durability cần test trên filesystem/hardware phù hợp hoặc fault-injection layer đã được xác minh.

## 35. Test cleanup temp file

Nếu writer crash trước publish, temp có thể còn lại. Cleanup phải phân biệt:

- Temp thuộc writer còn sống.
- Temp của process crash.
- Temp đã được publish nhưng marker chưa cập nhật.
- Temp thuộc restore/migration job khác.
- File có tên trùng nhưng owner khác.

Dùng job ID, owner ID, lease và state marker. Không xóa mọi file có suffix .tmp chỉ vì mtime cũ nếu job có thể pause lâu hoặc clock skew.

## 36. Test permission và sharing violation

Chạy test trên tài khoản/ACL giống production:

- Reader chỉ có quyền read.
- Writer có quyền tạo temp và publish.
- Cleanup có quyền xóa generation đã retired.
- User không tin cậy không thể thay parent directory.
- Replace khi reader handle mở.
- Replace khi handle mở với sharing restriction.
- Permission thay đổi giữa temp creation và move.

Nếu test chạy dưới administrator/root, nhiều lỗi permission sẽ không được phát hiện. Ghi danh tính OS và ACL của test directory trong report.

## 37. Test symlink và path replacement

Kiểm tra attacker hoặc process khác thay:

- Active path thành symlink.
- Parent directory thành symlink.
- Temp path thành symlink.
- CURRENT thành file ngoài root.
- Generation directory thành path khác.

Dùng NOFOLLOW_LINKS nơi phù hợp và bảo vệ parent bằng quyền. Tuy nhiên, check-then-open vẫn có TOCTOU nếu directory có thể bị sửa đồng thời. Test cần xác nhận threat model và cơ chế directory handle/SecureDirectoryStream khi provider hỗ trợ.

## 38. Test không có file missing window

Nếu protocol yêu cầu reader luôn mở được active pointer, kiểm tra trong lúc publish:

- Reader mở trước move.
- Reader mở ngay quanh thời điểm move.
- Reader mở sau move.
- Reader lặp nhiều lần.
- Writer publish liên tiếp.

Với atomic replacement đúng provider, pathname không nên biến mất trong khoảng giữa hai trạng thái. Với hai bước move old-to-backup rồi temp-to-active, có thể có missing window; test phải phát hiện và không chấp nhận nếu contract yêu cầu availability liên tục.

## 39. Test reader cache và stale metadata

Reader có thể cache CURRENT, manifest hoặc index. Sau publish:

- Reader mới phải reload pointer theo cache policy.
- Cache key cần gắn generation/version.
- Không dùng index cũ với data generation mới.
- Cache entry của generation cũ phải được giữ cho reader đã pin.
- Invalidation không được xóa object đang được request dùng.
- Cache stale có deadline và metric.

Test nên điều khiển cache hit/miss để xác minh không có stale index trỏ sang file mới với offset cũ.

## 40. Test lỗi replace và retry policy

Không retry mọi IOException. Phân loại:

- AtomicMoveNotSupportedException: provider không đáp ứng guarantee; không retry vô hạn.
- AccessDeniedException: có thể do sharing restriction hoặc permission; cần provider-specific policy.
- FileSystemException: phải xem reason/provider; không tự động coi transient.
- NoSuchFileException: source temp hoặc parent biến mất; kiểm tra ownership/state.
- FileAlreadyExistsException: có thể là collision hoặc stale task.
- Disk full: giải phóng tài nguyên theo policy, không retry nhanh.

Test cần assert active vẫn ở trạng thái hợp lệ sau mỗi lỗi. Nếu temp còn lại, cleanup phải an toàn và có thể lặp.

## 41. Test với file lớn và nhiều chunk

Một file nhỏ có thể được đọc trong một syscall và không bộc lộ race. Dùng payload lớn hơn RAM cache hoặc đọc theo chunk với barrier ở giữa.

Mỗi chunk test ghi:

- Generation ID.
- Offset.
- Expected length.
- Checksum.
- Reader sequence.

Reader phải pin cùng generation cho toàn bộ chunk. Nếu reader mở lại pathname mỗi chunk, test có thể phát hiện snapshot mixing sau replace.

## 42. Test nhiều filesystem và môi trường

Ma trận môi trường nên có:

| Môi trường | Điều cần xác minh |
|---|---|
| Windows + NTFS | Sharing violation, replace khi handle mở, ACL |
| Linux + ext4/XFS | Rename với open descriptor, directory semantics |
| macOS + APFS | Replace, mapping và metadata behavior |
| Network filesystem | Lock, cache coherence, rename semantics |
| Container volume | Mount type, permissions, atomic move |
| Cloud/synced folder | Eventual sync, external process interference |

Chỉ đánh dấu môi trường được hỗ trợ sau khi test trên đúng loại volume/mount. Không suy ra behavior của network share từ local SSD.

## 43. Java: stress test với CountDownLatch và ExecutorService

Một test stress có thể dùng nhiều reader và một writer. Pseudocode minh họa:

~~~java
CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(readerCount + 1);

for (int i = 0; i < readerCount; i++) {
    pool.submit(() -> {
        start.await();
        while (!stop.get()) {
            Snapshot snapshot = openCurrentSnapshot(storeRoot);
            verifyAllRecordsBelongTo(snapshot.generation());
        }
        return null;
    });
}

pool.submit(() -> {
    start.await();
    for (int version = 1; version <= publishCount; version++) {
        Path generation = buildAndVerifyGeneration(version);
        publishCurrent(generation);
    }
    stop.set(true);
    return null;
});

start.countDown();
~~~

Đây là khung logic, không phải test chạy độc lập. Implementation cần Future timeout, shutdown/awaitTermination trong finally, AtomicBoolean, error collection và đảm bảo writer failure cũng dừng reader. Không nuốt exception trong worker thread; gom lỗi và fail test ở thread chính.

## 44. Ghi lại lịch sử quan sát để phát hiện vi phạm

Mỗi reader có thể ghi record test:

~~~text
readerId=reader-07
requestId=req-00182
generation=gen-000042
firstRecordVersion=42
lastRecordVersion=42
checksum=...
outcome=PASS
~~~

Writer ghi publish history:

~~~text
publishSequence=42
oldGeneration=gen-000041
newGeneration=gen-000042
expectedBase=gen-000041
outcome=COMMITTED
~~~

Sau test, phân tích history để phát hiện:

- Reader chọn generation chưa publish.
- Reader trộn version.
- Generation bị xóa trước khi reader release.
- Hai writer cùng commit trên một expected base.
- Pointer sequence lùi hoặc lặp.
- Reader mở path không còn tồn tại.

History là telemetry của test, không thay thế synchronization trong code.

## 45. Tiêu chí pass/fail

Một test suite thay thế file khi còn reader có thể đặt tiêu chí:

- Không trả partial hoặc checksum-invalid content.
- Reader request chỉ thấy một generation.
- Reader mới thấy generation đã commit theo contract.
- Reader cũ được phép hoàn tất hoặc replace bị từ chối theo platform contract.
- Active path/pointer luôn ở trạng thái hợp lệ.
- Không có lost update từ hai writer.
- Không cleanup generation còn pin.
- Lỗi replace được phân loại đúng.
- Temp/orphan có thể recovery.
- Crash recovery xác định đúng commit point.
- Mọi timeout và worker exception làm test thất bại.
- Kết quả được ghi kèm OS, filesystem, JDK và mount details.

Không coi "test không ném exception" là PASS. Cần kiểm tra nội dung, version, checksum và lifecycle.

## 46. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Truncate file active rồi ghi lại | Reader thấy partial/empty | Temp + publish |
| Giả định rename giống nhau trên mọi OS | Test flaky hoặc production lỗi | Test provider-specific |
| Chỉ kiểm tra file cuối cùng | Bỏ sót reader đã thấy partial | Barrier và reader history |
| Dùng Thread.sleep để đồng bộ | Test không deterministic | Latch/barrier/IPC |
| Reader mở lại path từng chunk | Trộn generation | Pin snapshot |
| Đọc CURRENT nhiều lần/request | Trộn data và index | Đọc một lần, pin generation |
| Catch mọi IOException rồi bỏ qua | Che disk full/permission/bug | Phân loại cụ thể |
| Retry atomic move vô hạn | Lặp lỗi provider không hỗ trợ | Policy có giới hạn |
| Giả định FileLock là mandatory | Process khác vẫn ghi | Lock protocol và process test |
| Xóa generation cũ ngay | Reader cũ lỗi | Reader pin/lease |
| Dùng mtime để quyết định cleanup | Xóa object đang dùng | Lifecycle state và lease |
| Bỏ qua mapped buffer | Handle/mapping còn sống | Test riêng và retention |
| Chỉ test trong một OS | Không thấy khác biệt provider | Ma trận môi trường |
| Không test crash quanh move | Pointer/file không nhất quán | Fault injection |

## 47. Quy trình kiểm thử triển khai

Khi kiểm thử thay thế file đang có reader:

1. Xác định contract old-reader/new-reader và consistency level.
2. Ghi rõ OS, filesystem, JDK và loại volume.
3. Tạo payload versioned có length/checksum.
4. Viết test đối chứng in-place mutation để phát hiện partial read.
5. Viết test temp-plus-rename với reader giữ handle.
6. Test reader mở path trước, trong và sau publish.
7. Test reader pin generation qua nhiều file/page.
8. Test nhiều reader, nhiều writer và stale expected base.
9. Test FileLock trong JVM và process riêng.
10. Test target tồn tại, handle đang mở, permission và disk full.
11. Test symlink/path replacement và cleanup race.
12. Inject crash quanh write, force, move và CURRENT replace.
13. Restart và xác minh recovery state.
14. Chạy stress test và phân tích reader/writer history.
15. Chạy trên mọi OS/filesystem được hỗ trợ.
16. Ghi kết quả, giới hạn và provider-specific behavior vào test report.

## Checklist thiết kế

Trước khi coi replace protocol là đáng tin cậy, hãy xác nhận:

- Reader contract cũ/mới có được định nghĩa không?
- Có phân biệt open-handle, reopen-by-path và generation-pinned reader không?
- Writer có build temp hoàn chỉnh trước publish không?
- File được force trước khi publish theo durability policy không?
- ATOMIC_MOVE và target-exists behavior đã được test trên provider chưa?
- Reader đang mở có được test trên Windows/POSIX mục tiêu không?
- Reader có pin generation cho toàn request/pagination không?
- Checksum/length/version có phát hiện partial hoặc mixed content không?
- Có test reader mở giữa lúc temp đang ghi không?
- Có test hai writer và stale base generation không?
- FileLock có được test liên tiến trình không?
- MappedByteBuffer có được test riêng nếu sử dụng không?
- Temp/orphan có recovery và cleanup ownership không?
- Crash injection bao phủ trước/sau force và move không?
- Generation cũ được giữ tới khi reader release không?
- Có test trên network/container volume nếu hỗ trợ không?
- Mọi lỗi, timeout và worker exception đều làm test fail không?
- Test report ghi rõ OS, filesystem, JDK và kết quả thực tế không?

## Kết luận

Kiểm thử thay thế file khi còn reader phải kiểm tra hành vi quan sát được, không chỉ trạng thái pathname sau khi writer kết thúc. Reader giữ handle, reader mở lại path và reader pin generation có semantics khác nhau. Temp-plus-rename giúp tránh công bố file đang ghi dở, nhưng atomic move, open-handle replacement và durability phụ thuộc provider, OS và filesystem.

Một bộ test tốt dùng latch/barrier để điều khiển interleaving, payload có version/checksum để phát hiện trộn dữ liệu, test nhiều process để kiểm tra lock và test crash quanh force/move/pointer publication. Generation bất biến cùng CURRENT pointer thường tạo snapshot contract dễ kiểm chứng nhất; reader cũ được giữ generation cho tới khi hoàn tất và reader mới chọn generation đã commit.

Chỉ kết luận protocol đáng tin cậy trên những môi trường đã kiểm thử. Ghi rõ giới hạn của ATOMIC_MOVE, FileLock, mapped buffer và directory durability. Khi test xác minh old-reader, new-reader, no-missing-window, no-mixed-snapshot và recovery sau crash, nhóm phát triển có bằng chứng cụ thể rằng thay thế file không làm hỏng request đang đọc dữ liệu.

