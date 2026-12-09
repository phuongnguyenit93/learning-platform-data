# Kiểm thử đọc ghi bằng thư mục tạm riêng cho từng tình huống

Kiểm thử độ tin cậy của file persistence phải chứng minh dữ liệu vẫn đúng sau khi ghi, đóng, mở lại, gặp lỗi giữa chừng và chạy đồng thời. Một test ghi được file rồi đọc ngay bằng cùng object chưa đủ: dữ liệu có thể chỉ nằm trong buffer, index có thể chưa được cập nhật bền vững, hoặc trạng thái trong bộ nhớ có thể che giấu lỗi khôi phục.

Mỗi tình huống kiểm thử cần một thư mục tạm riêng. Thư mục đó là ranh giới của test: mọi file dữ liệu, journal, index, lock, backup và file tạm do test tạo ra đều nằm bên trong. Khi test kết thúc, framework dọn thư mục; khi test thất bại, có thể cấu hình giữ lại để điều tra. Cách tổ chức này ngăn test ghi đè dữ liệu của nhau, tránh phụ thuộc thứ tự chạy và cho phép chạy song song trên CI.

Bài này trình bày cách thiết kế test độc lập cho kho lưu trữ bền vững trong Java bằng JUnit 5 và NIO. Nội dung đi từ kiểm thử đọc/ghi cơ bản tới atomic replace, fault injection, corruption, concurrency, crash recovery và backup/restore. Mỗi test phải nêu rõ invariant cần bảo vệ và kiểm tra trạng thái sau khi khởi tạo lại store.

Các snippet dùng một số API từ Java 11 trở lên; fixture record cần Java 16 trở lên. Nếu project có source level thấp hơn, thay record bằng class thông thường và dùng API đọc/ghi tương ứng.

## 1. Vì sao mỗi test cần một thư mục riêng?

Giả sử nhiều test cùng dùng build/test-data/store.bin. Khi chạy tuần tự, chúng có thể tình cờ pass vì test trước đã tạo dữ liệu mà test sau cần. Khi chạy song song, một test có thể truncate file trong lúc test khác đang đọc. Một lần chạy lỗi cũng có thể để lại file cũ khiến lần chạy sau có kết quả khác.

Một thư mục tạm riêng giải quyết các vấn đề này:

- **Isolation:** test chỉ đọc/ghi dữ liệu do chính test tạo.
- **Repeatability:** kết quả không phụ thuộc lần chạy trước.
- **Parallel safety:** test có thể chạy đồng thời mà không tranh chấp pathname.
- **Cleanup:** file tạm được thu hồi kể cả khi assertion thất bại.
- **Debugging:** có thể giữ thư mục của test lỗi để kiểm tra file và manifest.
- **Scope rõ ràng:** mọi thao tác xóa chỉ nhắm vào root do test sở hữu.

Mỗi test nên tự dựng trạng thái ban đầu. Không dùng file do một test khác tạo làm fixture ngầm định và không dựa vào thư mục target, build hay thư mục làm việc của repository để lưu dữ liệu kiểm thử.

## 2. Ranh giới của một test case

Một test tốt thường có bốn phần:

1. **Arrange:** tạo root riêng, tạo fixture và thiết lập clock/failpoint.
2. **Act:** gọi API đọc/ghi hoặc mô phỏng lỗi.
3. **Reopen:** đóng resource, tạo instance mới và mở lại dữ liệu từ đĩa.
4. **Assert:** kiểm tra byte, record, checksum, index, journal và trạng thái recovery theo invariant.

Ví dụ, test ghi record không chỉ kiểm tra write trả về thành công. Nó cần đóng channel, tạo store mới, mở lại file và xác nhận record đã commit vẫn đọc được đúng byte. Nếu store có index, cần kiểm tra index sau reopen hoặc xác nhận index có thể được rebuild từ dữ liệu chuẩn.

Một test case nên tập trung vào một failure mode chính. Nếu một test đồng thời kiểm tra encoding, locking, backup, compaction và recovery, khi thất bại sẽ khó biết invariant nào bị phá vỡ.

## 3. Dùng JUnit 5 @TempDir

JUnit 5 cung cấp @TempDir để tạo thư mục tạm và dọn nó theo lifecycle của test. Cách rõ ràng nhất là nhận Path qua tham số method:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileRoundTripTest {
    @Test
    void writesAndReadsExactBytes(@TempDir Path testDir) throws IOException {
        Path dataDir = Files.createDirectory(testDir.resolve("data"));
        Path record = dataDir.resolve("record.bin");
        byte[] expected = {0, 1, 2, 10, 13, 127, (byte) 0xff};

        Files.write(
            record,
            expected,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE);

        assertTrue(Files.exists(record));
        assertArrayEquals(expected, Files.readAllBytes(record));
    }
}
~~~

Mỗi lần thực thi method nhận một thư mục mới. Dùng CREATE_NEW cho fixture giúp test phát hiện việc vô tình tái sử dụng file đã tồn tại thay vì âm thầm ghi đè.

Có thể dùng field nếu cần chia sẻ root trong một test class:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class StoreTest {
    @TempDir
    Path testDir;

    @Test
    void createsOneStore() throws IOException {
        Path data = Files.createDirectory(testDir.resolve("data"));
        // Arrange and assert within this test instance.
    }
}
~~~

Với lifecycle mặc định PER_METHOD, instance test và field @TempDir được tạo cho từng test method. Nếu đổi sang @TestInstance(PER_CLASS), field instance có thể được chia sẻ giữa các method; khi đó không được giả định mỗi method có một root riêng. Dùng tham số method để làm isolation hiển nhiên, đặc biệt với test chạy song song hoặc test có nhiều invocation.

## 4. Tổ chức layout bên trong thư mục tạm

Một test phức tạp có thể tạo các thư mục con theo vai trò:

~~~text
<temp-root>/
  data/
  staging/
  journal/
  index/
  locks/
  backup/
  restore-staging/
  expected/
~~~

Không cần tạo tất cả thư mục cho mọi test. Chỉ tạo thành phần mà scenario đang kiểm tra. Tên thư mục nên mô tả vai trò; không nhúng dữ liệu cá nhân hoặc secret vào tên file.

Có thể gom việc tạo layout vào fixture nhỏ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

record StoreTestLayout(
        Path root,
        Path data,
        Path staging,
        Path journal,
        Path index,
        Path backup) {

    static StoreTestLayout create(Path root) throws IOException {
        return new StoreTestLayout(
            root,
            Files.createDirectory(root.resolve("data")),
            Files.createDirectory(root.resolve("staging")),
            Files.createDirectory(root.resolve("journal")),
            Files.createDirectory(root.resolve("index")),
            Files.createDirectory(root.resolve("backup")));
    }
}
~~~

Fixture chỉ tạo cấu trúc. Nó không nên chứa trạng thái dùng chung có thể thay đổi giữa test, không tự mở channel rồi quên đóng, và không xóa root bằng một đường dẫn hard-code.

## 5. Không chia sẻ file giữa các test

Các quy tắc thực hành:

- Không dùng static Path STORE = Path.of("test-store").
- Không lưu file test cạnh source code hoặc trong thư mục chạy ứng dụng.
- Không dùng chung một temp directory cho nhiều test class.
- Không dùng cùng tên file trong một thư mục toàn cục.
- Không để background thread tiếp tục ghi sau khi test kết thúc.
- Không phụ thuộc test chạy trước để tạo backup, index hoặc journal.
- Không xóa thư mục tạm của test khác để “dọn môi trường”.

Nếu cần kiểm thử nhiều process, mỗi process có thể dùng cùng một root riêng của scenario khi mục tiêu là kiểm tra chia sẻ file có chủ đích. Nhưng scenario đó vẫn phải có root độc lập với mọi test khác. Đặt file lock, data file và marker process dưới cùng root để test dễ kiểm tra và dọn dẹp.

## 6. Kiểm tra chính xác byte và encoding

Với file persistence, so sánh chuỗi sau khi decode có thể bỏ qua khác biệt byte. Ví dụ newline LF và CRLF có thể tạo cùng nội dung hiển thị nhưng khác định dạng. Khi format quy định byte cụ thể, hãy so sánh byte array hoặc digest.

Các trường hợp nên có:

- File rỗng.
- Một byte và record tối thiểu.
- Byte 0x00, byte âm khi chuyển sang byte, và giá trị 0xff.
- UTF-8 có dấu tiếng Việt và ký tự ngoài BMP.
- Newline LF/CRLF theo format.
- Record lớn và nhiều record liên tiếp.
- Byte bị cắt ở header, length hoặc payload.
- Dữ liệu có checksum đúng và checksum sai.

Ví dụ kiểm tra round-trip UTF-8:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Utf8RecordTest {
    @Test
    void preservesVietnameseText(@TempDir Path testDir) throws IOException {
        String expected = "Lưu trữ bền vững — đọc ghi chính xác";
        Path file = testDir.resolve("record.txt");

        Files.writeString(file, expected, StandardCharsets.UTF_8);
        String actual = Files.readString(file, StandardCharsets.UTF_8);

        assertEquals(expected, actual);
    }
}
~~~

Nếu format yêu cầu UTF-8 hợp lệ, dùng CharsetDecoder với CodingErrorAction.REPORT để phát hiện byte sequence sai. API decode mặc định có thể thay thế byte không hợp lệ bằng ký tự thay thế; điều đó có thể che giấu corruption.

## 7. Test phải kiểm tra sau khi reopen

Một lỗi phổ biến là test dùng lại object đã ghi dữ liệu. Object có thể giữ record trong cache hoặc index trong heap, khiến test pass dù file trên đĩa không đủ để khôi phục.

Mẫu kiểm thử:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileRecordStoreReopenTest {
@Test
void committedRecordSurvivesReopen(@TempDir Path testDir) throws IOException {
    Path root = Files.createDirectory(testDir.resolve("store"));
    byte[] expected = "record-001".getBytes(StandardCharsets.UTF_8);

    try (FileRecordStore store = FileRecordStore.open(root)) {
        store.append(expected);
        store.force();
    }

    try (FileRecordStore reopened = FileRecordStore.open(root)) {
        assertArrayEquals(expected, reopened.readRecord(0));
    }
}
}
~~~

FileRecordStore ở đây đại diện cho API của ứng dụng. Thay bằng lớp production thực tế. Điều quan trọng là instance đầu tiên đã đóng và instance thứ hai dựng lại state từ file.

Nếu store hỗ trợ cache, chạy thêm test với cache mới/empty. Nếu index là dữ liệu dẫn xuất, kiểm tra cả hai đường: load index đã lưu và rebuild index từ journal/data file khi index bị xóa hoặc hỏng.

## 8. Test atomic write bằng failpoint

Một safe-replace write thường có các bước:

1. Tạo temp file trong cùng filesystem với file đích.
2. Ghi toàn bộ byte.
3. Force nội dung file theo durability contract.
4. Đóng channel.
5. Move temp file để publish.
6. Force directory metadata nếu nền tảng và implementation hỗ trợ, theo durability contract đã chọn.

Đặt failpoint giữa các bước để kiểm tra trạng thái sau lỗi. Một hook nhỏ giúp mô phỏng lỗi có chủ đích:

~~~java
enum WriteStage {
    TEMP_CREATED,
    BYTES_WRITTEN,
    FILE_FORCED,
    PUBLISHED
}

@FunctionalInterface
interface WriteHook {
    void reached(WriteStage stage) throws IOException;
}
~~~

Ví dụ writer tối giản có hook. Đây là mã minh họa cho test harness; production implementation phải bổ sung protocol directory sync và xử lý atomic replacement theo filesystem/provider thực tế:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    static void write(Path target, byte[] bytes, WriteHook hook)
            throws IOException {
        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();
        if (parent == null) {
            throw new IOException("Target must have a parent directory");
        }
        Files.createDirectories(parent);
        Path temp = Files.createTempFile(parent, ".pending-", ".tmp");
        boolean published = false;
        try {
            hook.reached(WriteStage.TEMP_CREATED);
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                hook.reached(WriteStage.BYTES_WRITTEN);
                channel.force(true);
                hook.reached(WriteStage.FILE_FORCED);
            }

            Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
            published = true;
            hook.reached(WriteStage.PUBLISHED);
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

Test lỗi trước publish cần chứng minh file cũ còn nguyên và temp file được dọn hoặc được recovery nhận diện:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class AtomicReplaceTest {
    @Test
    void failureBeforePublishKeepsOldValue(@TempDir Path testDir)
            throws IOException {
        Path target = testDir.resolve("record.bin");
        byte[] oldValue = {1, 2, 3};
        byte[] newValue = {9, 8, 7};
        Files.write(target, oldValue);

        assertThrows(IOException.class, () ->
            AtomicFileWriter.write(target, newValue, stage -> {
                if (stage == WriteStage.BYTES_WRITTEN) {
                    throw new IOException("Injected failure");
                }
            }));

        assertArrayEquals(oldValue, Files.readAllBytes(target));
        try (Stream<Path> children = Files.list(testDir)) {
            assertEquals(1, children.count(), "No temp file should remain");
        }
    }
}
~~~

Ví dụ test này giả định AtomicFileWriter xóa temp file khi lỗi trước publish. Nếu thiết kế của ứng dụng cố ý giữ temp file để recovery, assertion cần kiểm tra trạng thái temp đó có thể nhận diện và xử lý an toàn thay vì bắt buộc xóa ngay.

Một hook ném IOException mô phỏng lỗi phần mềm tại một ranh giới. Nó không tương đương process bị kill hoặc máy mất điện. Để kiểm tra crash, cần test ở process riêng hoặc môi trường fault-injection chuyên dụng.

## 9. Kiểm tra temp file và atomic move

Temp file phải nằm cùng filesystem với target nếu thiết kế dựa vào atomic rename. Test cần xác minh:

- Temp được tạo trong đúng parent hoặc cùng FileStore.
- Target cũ vẫn đọc được trước thời điểm publish.
- Sau publish, reader chỉ thấy generation cũ hoặc mới theo contract.
- Temp file không bị lộ như record hợp lệ.
- Lỗi trước publish có cleanup/recovery rõ ràng.
- Lỗi sau publish nhưng trước khi caller nhận kết quả được xử lý như kết quả không chắc chắn.

Files.move với ATOMIC_MOVE có thể ném AtomicMoveNotSupportedException. Ngoài ra, semantics khi target đã tồn tại có thể phụ thuộc provider khi dùng ATOMIC_MOVE; không giả định mọi filesystem thay thế target giống nhau. Test integration phải chạy trên filesystem triển khai thật và xác minh đúng hành vi mà store yêu cầu.

Nếu atomic move không được hỗ trợ, ứng dụng phải có policy rõ: từ chối thao tác, dùng protocol khác đã được chứng minh, hoặc chấp nhận mức durability thấp hơn có chủ đích. Không âm thầm fallback sang copy/delete rồi vẫn báo atomic.

## 10. Force và durability

Test durability cần phân biệt các mức:

- Ghi vào buffer của ứng dụng.
- Ghi qua kernel/page cache.
- Gọi FileChannel.force(false) hoặc force(true).
- Publish directory entry qua move/rename.
- Khả năng tồn tại sau process crash.
- Khả năng tồn tại sau OS crash hoặc mất điện.

FileChannel.force(true) yêu cầu cập nhật nội dung và metadata file được ghi xuống storage theo semantics của provider. Java không cung cấp một bảo đảm portable đồng nhất cho việc force directory entry trên mọi OS/filesystem. Vì vậy, không viết test đơn vị giả định chỉ gọi force(true) là chứng minh được mọi loại mất điện.

Test thực tế nên kiểm tra:

- Method ghi gọi force đúng vị trí theo contract.
- File có thể reopen và đọc sau khi channel đóng.
- Recovery xử lý temp file và manifest chưa publish.
- Atomic move/rename có semantics được hỗ trợ trên môi trường đích.
- Restore và crash test không làm mất record đã được xác nhận commit.

Để xác minh power-loss durability, cần fault-injection ở VM, block device hoặc môi trường kiểm thử lưu trữ có thể mô phỏng mất nguồn. Kill process không làm mất page cache của kernel nên không chứng minh được hành vi khi mất điện.

## 11. Kiểm thử crash bằng failpoint

Chọn các ranh giới mà crash có thể xảy ra:

| Giai đoạn | Trạng thái có thể còn lại | Invariant cần kiểm tra |
|---|---|---|
| Trước khi tạo temp | Chỉ dữ liệu cũ | Target cũ vẫn hợp lệ |
| Sau khi tạo temp | Temp rỗng | Temp không được xem là record đã commit |
| Sau khi ghi một phần | Temp bị cắt | Recovery bỏ qua hoặc cách ly temp |
| Sau khi ghi đủ byte | Temp hoàn chỉnh nhưng chưa force | Chưa được coi là committed |
| Sau force file | Temp bền vững, chưa publish | Target cũ vẫn là generation hiện hành |
| Sau atomic move | Target mới có thể đã publish | Reopen xác định đúng generation |
| Sau publish, trước phản hồi | Caller không biết kết quả | Retry idempotent, không tạo record trùng |
| Sau update index | Index có thể mới hơn hoặc lệch journal | Rebuild/reconcile theo nguồn chuẩn |

Test mỗi điểm bằng cùng một fixture độc lập. Khi chạy toàn bộ matrix, tạo một @TempDir cho từng test invocation để trạng thái của failpoint trước không ảnh hưởng failpoint sau.

## 12. Process crash test

Để mô phỏng process chết, chạy writer trong JVM con. JVM con ghi tới một failpoint rồi kết thúc đột ngột; JVM test chính mở lại store và kiểm tra recovery. Không gọi Runtime.halt() trong JVM chạy JUnit chính vì nó sẽ kết thúc cả test runner.

Một helper process có thể nhận:

- Đường dẫn root của scenario.
- Tên failpoint.
- Exit code dự kiến.
- Một marker file cho biết đã tới failpoint.

Test cha đợi process với timeout, xác nhận exit code, sau đó mở store mới và kiểm tra invariant. Dùng timeout để tránh CI treo nếu child bị deadlock. Thu stdout/stderr của child để chẩn đoán, nhưng không phụ thuộc vào timing của log để xác định thứ tự ghi.

Process crash chỉ mô phỏng tiến trình bị dừng. Kernel, filesystem cache và thiết bị vẫn hoạt động. Vì vậy nó khác OS crash và power loss; cần ghi rõ phạm vi mà test chứng minh.

## 13. Kiểm thử journal và recovery

Nếu store dùng append-only journal, tạo test cho:

- Record hoàn chỉnh với checksum đúng.
- Header đầy đủ nhưng payload bị cắt.
- Length âm hoặc vượt giới hạn.
- Magic/version không hợp lệ.
- Checksum sai.
- Sequence bị lặp hoặc nhảy.
- Journal kết thúc đúng ranh giới record.
- Journal có tail không hoàn chỉnh sau crash.
- Checkpoint trỏ tới offset hợp lệ và offset vượt EOF.

Recovery thường phải giữ các record commit hợp lệ trước tail bị lỗi và xử lý phần đuôi theo protocol. Không tự động bỏ mọi lỗi checksum ở giữa file như thể đó chỉ là tail torn-write; corruption giữa journal có thể cần quarantine và báo lỗi nghiêm trọng.

Mỗi test tạo journal riêng, đóng store, sửa byte bằng fixture corruption có chủ đích rồi mở lại. Ghi rõ offset bị sửa và lý do. Không dùng file journal chung rồi mutate liên tục, vì test sau có thể không còn biết fixture đang ở trạng thái nào.

## 14. Kiểm tra corruption và checksum

Test integrity nên xác nhận:

- Byte đúng thì checksum pass.
- Một byte bị flip thì checksum fail.
- Truncated record bị phát hiện.
- Checksum/header sai không được trả về như record hợp lệ.
- Error report xác định được file, record/offset và loại lỗi.
- Recovery không ghi đè bản gốc khi chưa có quyết định phục hồi.

Ví dụ helper sửa một byte trong fixture:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class CorruptionFixtures {
static void flipByte(Path file, long offset) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        ByteBuffer oneByte = ByteBuffer.allocate(1);
        int read = channel.read(oneByte, offset);
        if (read != 1) {
            throw new IOException("Offset is outside the file");
        }
        oneByte.flip();
        byte changed = (byte) (oneByte.get() ^ 0x01);
        channel.write(ByteBuffer.wrap(new byte[] {changed}), offset);
        channel.force(true);
    }
}
}
~~~

Chỉ gọi helper trên file được tạo trong @TempDir của test hiện tại. Kiểm tra offset trước khi sửa để test không vô tình thay đổi byte khác khi format thay đổi.

## 15. Test lock và concurrency trong cùng JVM

Dùng ExecutorService, CountDownLatch hoặc CyclicBarrier để tạo thứ tự đồng thời có thể lặp lại. Tránh Thread.sleep() để “hy vọng” hai thread va nhau.

Các scenario:

- Hai writer append vào cùng journal.
- Reader mở snapshot trong lúc writer publish generation mới.
- Cleanup chạy trong khi reader giữ lease.
- Hai worker cùng claim một deletion candidate.
- Reader không thấy record nửa ghi.
- Index không trỏ tới offset chưa được commit.

Ví dụ khung đồng bộ:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

class WriterCoordinationTest {
@Test
void startsTwoWritersTogether() throws Exception {
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Void> writer = () -> {
    ready.countDown();
    if (!start.await(5, TimeUnit.SECONDS)) {
        throw new TimeoutException("Start barrier timed out");
    }
    // Perform one bounded write operation here.
    return null;
};

ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    Future<Void> first = executor.submit(writer);
    Future<Void> second = executor.submit(writer);
    assertTrue(ready.await(5, TimeUnit.SECONDS));
    start.countDown();
    first.get(10, TimeUnit.SECONDS);
    second.get(10, TimeUnit.SECONDS);
} finally {
    executor.shutdownNow();
}
}
}
~~~

Đây là mẫu đồng bộ; cần thêm import và thao tác ghi production khi áp dụng. Luôn đợi task kết thúc trước khi @TempDir bị cleanup. Mọi Future phải được lấy kết quả để exception từ thread phụ không bị bỏ qua.

## 16. Test file lock giữa các process

FileLock của Java có semantics phụ thuộc hệ điều hành và filesystem. Trong cùng JVM, cố lấy lock chồng lấn trên cùng file có thể ném OverlappingFileLockException thay vì block như hai process khác nhau. Vì vậy:

- Test cùng JVM kiểm tra hành vi exception/coordination trong process.
- Test cross-process phải chạy ít nhất hai JVM con trên cùng lock file.
- Test crash xác nhận lock được giải phóng khi process chết.
- Test network filesystem cần chạy trên đúng NFS/SMB mount và mount option production.

Không dùng một test cùng JVM để kết luận lock liên tiến trình hoạt động. Lock thường advisory; mọi writer phải tuân thủ cùng protocol thì mới tránh được ghi chồng.

## 17. Kiểm thử path và filesystem boundary

Vì test chạy với file thật, hãy kiểm tra:

- Path hợp lệ nằm trong root.
- Path tuyệt đối bị từ chối khi API yêu cầu relative path.
- Thành phần .. bị từ chối.
- Symlink trỏ ra ngoài root không được follow.
- Directory không bị xóa như file.
- File không tồn tại được xử lý idempotent.
- Root không thể bị chọn làm candidate để xóa.
- File được thay thế giữa bước kiểm tra và xóa theo threat model.

Các test này phải dùng cây thư mục riêng do test tạo. Không tạo symlink tùy tiện trong thư mục dùng chung của repository. Trên nền tảng không hỗ trợ tạo symlink do quyền hoặc cấu hình, dùng assumption/skip có lý do và chạy một job integration phù hợp trên nền tảng hỗ trợ.

## 18. Kiểm thử backup và restore

Mỗi scenario backup/restore nên có các root độc lập dưới temp root:

~~~text
<temp-root>/
  live-store/
  backup/
  restore-staging/
  restored-store/
~~~

Kiểm tra:

1. Backup manifest ghi đúng generation, sequence, checksum và parent dependency.
2. Backup snapshot nhất quán, không trộn file từ hai generation.
3. File thiếu hoặc sai checksum khiến restore dừng trước publish.
4. Restore ghi vào staging, xác minh xong mới publish.
5. Recovery từ backup + journal chỉ replay phần cần thiết.
6. Tombstone mới hơn backup ngăn dữ liệu đã xóa sống lại.
7. Backup cũ không bị sửa trong quá trình restore test.

Không restore đè trực tiếp lên live store trong test. Nếu restore thất bại giữa chừng, test phải chứng minh store hiện hành vẫn còn nguyên và staging có thể được dọn hoặc tiếp tục theo protocol.

## 19. Kiểm tra file handle và cleanup

Trước khi test kết thúc:

- Đóng mọi FileChannel, FileLock, DirectoryStream và InputStream.
- Dừng executor và background worker.
- Đợi child process kết thúc.
- Không giữ memory mapping hoặc handle còn sống nếu test cần xóa file.
- Không xóa thư mục tạm thủ công khi resource vẫn mở.

Windows thường không cho xóa hoặc rename một số file đang mở; Unix có thể cho unlink nhưng handle vẫn còn hiệu lực. Test cần đóng resource đúng cách thay vì phụ thuộc khác biệt này.

@TempDir tự dọn root theo lifecycle của JUnit. Nếu cần giữ thư mục sau test thất bại để debug, dùng cleanup mode được JUnit version của dự án hỗ trợ, ví dụ ON_SUCCESS; ghi rõ cách dọn thủ công sau khi điều tra. Không để cleanup mode NEVER trong test suite thông thường vì sẽ làm temp storage tăng không giới hạn.

## 20. Không tạo test flaky

Tránh:

- Thread.sleep() để chờ ghi xong.
- Dùng mtime để xác định thứ tự commit.
- Dựa vào tên temp file ngẫu nhiên cụ thể.
- Dựa vào thứ tự test trong class.
- Dựa vào dữ liệu từ lần chạy trước.
- Dựa vào tốc độ SSD hoặc CI runner.
- Đọc file khi writer chưa đóng/force nếu protocol chưa cho phép.

Ưu tiên:

- Clock.fixed() hoặc clock có thể điều khiển.
- CountDownLatch, CyclicBarrier và timeout hữu hạn.
- Sequence number và revision rõ ràng.
- Checksum và byte comparison.
- Failpoint tại ranh giới cụ thể.
- Assertion vào invariant, không assertion vào chi tiết implementation không ổn định.

Nếu test ngẫu nhiên sinh record, in seed khi thất bại để tái hiện được. Giữ dataset nhỏ nhưng bao phủ boundary như 0, 1, max record length, offset gần EOF và sequence wrap/overflow nếu format có giới hạn.

## 21. Chạy test trên nhiều filesystem

Temporary directory của JUnit thường nằm trên filesystem mặc định của runner. Điều đó có thể khác filesystem production về:

- Hỗ trợ atomic move.
- Lock behavior.
- Case sensitivity.
- Path separator và reserved names.
- Permission semantics.
- File attribute support.
- Directory force.
- Rename/delete khi file đang mở.
- Network latency và cache coherence.

Chia test thành hai nhóm:

| Nhóm | Mục đích | Môi trường |
|---|---|---|
| Unit/contract | Kiểm tra logic, format, state transition, retry | Temp directory cục bộ |
| Filesystem integration | Kiểm tra atomic move, lock, force, permission, rename | Filesystem giống production |

Không bỏ qua test contract chỉ vì một filesystem cụ thể không hỗ trợ feature. Nếu feature là yêu cầu bắt buộc của storage engine, môi trường production phải đáp ứng hoặc implementation phải có protocol khác được kiểm chứng.

## 22. Ma trận test theo invariant

| Invariant | Test setup | Assertion chính |
|---|---|---|
| Byte đã commit không đổi | Write rồi reopen | Byte/digest khớp |
| Record chưa commit không lộ ra | Fail trước publish | Reader chỉ thấy generation cũ |
| Tail bị cắt được phát hiện | Truncate journal ở nhiều offset | Recovery nhận diện incomplete tail |
| Corruption không bị bỏ qua | Flip byte/checksum | Integrity error được báo |
| Index có thể phục hồi | Xóa index trong temp root | Rebuild cho kết quả giống |
| Hai writer không phá record | Barrier đồng bộ hai writer | Không mất/nhân đôi sequence |
| Lock được nhả sau crash | Child process giữ lock rồi halt | Process khác lấy lock được theo timeout |
| Reader không thấy file dở dang | Publish trong lúc reader mở snapshot | Reader thấy generation nhất quán |
| Backup restore nhất quán | Restore sang staging | Manifest/checksum/revision khớp |
| Cleanup không thoát root | Symlink/path traversal fixture | File ngoài root còn nguyên |
| Test độc lập | Chạy song song và chạy đảo thứ tự | Kết quả không đổi |

Mỗi dòng trong ma trận nên tương ứng với một hoặc nhiều test có tên theo hành vi, ví dụ keepsPreviousGenerationWhenPublishFails hoặc rebuildsIndexAfterCorruptIndex. Tên test nên mô tả invariant, không chỉ mô tả method được gọi.

## 23. Một bộ test mẫu cho mỗi tình huống

Ví dụ dưới đây cho thấy cách tách ba scenario. Mỗi method nhận một @TempDir, nên mỗi tình huống có root độc lập:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class IsolatedFileScenariosTest {
    @Test
    void createsNewRecord(@TempDir Path scenarioDir) throws IOException {
        Path file = scenarioDir.resolve("record.bin");
        byte[] expected = {10, 20, 30};

        Files.write(
            file,
            expected,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE);

        assertArrayEquals(expected, Files.readAllBytes(file));
    }

    @Test
    void doesNotCreateFileWhenParentIsMissing(@TempDir Path scenarioDir)
            throws IOException {
        Path file = scenarioDir.resolve("missing/record.bin");

        assertFalse(Files.exists(file));
        assertThrows(IOException.class, () -> {
            try (OutputStream ignored = Files.newOutputStream(
                    file, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                // If the open unexpectedly succeeds, close it before the assertion fails.
            }
        });
        assertFalse(Files.exists(file));
    }

    @Test
    void createsOnlyInsideItsOwnRoot(@TempDir Path scenarioDir)
            throws IOException {
        Path file = scenarioDir.resolve("owned/record.bin");
        Files.createDirectory(file.getParent());
        Files.write(file, new byte[] {1}, StandardOpenOption.CREATE_NEW);

        assertTrue(file.normalize().startsWith(scenarioDir.normalize()));
        assertTrue(Files.exists(file));
    }
}
~~~

Khi áp dụng vào project, thay thao tác NIO trực tiếp bằng API production để test đúng contract của store; giữ @TempDir làm root truyền vào constructor/configuration của store.

## 24. Kiểm tra test isolation bằng cách chạy song song

Chạy suite ở chế độ parallel để phát hiện file path dùng chung và fixture có mutable state toàn cục. Cũng chạy test class theo thứ tự khác nhau nếu build tool hỗ trợ. Một test độc lập phải pass:

- Khi chạy một mình.
- Khi chạy cả class.
- Khi chạy toàn suite.
- Khi chạy song song.
- Sau một lần chạy trước bị fail và để lại log.

Không nên dùng ResourceLock để che mọi xung đột file. Nếu hai test không có lý do nghiệp vụ phải chia sẻ cùng một resource, hãy sửa fixture để chúng có root riêng. Chỉ dùng resource lock khi đang kiểm thử một tài nguyên toàn cục có chủ đích, ví dụ một cấu hình system property.

## 25. Kiểm tra dung lượng và số lượng file

Cleanup test có thể tạo hàng nghìn file hoặc segment. Hãy kiểm tra:

- Worker xử lý theo batch và không giữ toàn bộ pathname trong heap.
- Directory scan có thể tiếp tục sau lỗi tạm thời.
- Một file không xóa được không làm mất checkpoint của file khác.
- Retry không tạo thêm file temp vô hạn.
- Test dọn root sau khi tất cả handle đóng.

Không tạo hàng triệu file trong unit test. Dùng test nhỏ để xác nhận logic, sau đó chạy stress/integration test riêng với quy mô gần production. Giới hạn timeout và dung lượng của stress test để tránh làm đầy ổ đĩa CI.

## 26. Báo cáo khi test thất bại

Khi một test thất bại, output cần giúp tái hiện:

- Tên scenario và failpoint.
- Temp root hoặc cách giữ temp root khi lỗi.
- OS, Java version và filesystem/provider.
- Sequence/offset/record ID liên quan.
- Expected và actual state.
- Checksum hoặc byte range có vấn đề.
- Process exit code và log child process nếu có.
- Seed nếu dùng dữ liệu sinh ngẫu nhiên.

Không in toàn bộ payload nhạy cảm. Có thể in digest, byte offset và vài byte đầu/cuối đã mask để hỗ trợ điều tra.

## 27. Checklist cho từng test case

- Test có nhận một @TempDir Path riêng không?
- Mọi file do test tạo có nằm dưới root đó không?
- Test có tự tạo fixture, không dựa vào test khác không?
- File handle, stream, lock và executor có được đóng không?
- Test có kiểm tra byte/digest hoặc record state chính xác không?
- Test có reopen store khi cần chứng minh durability/recovery không?
- Failpoint có nằm ở ranh giới xác định không?
- Assertion có kiểm tra invariant sau lỗi không?
- Có timeout cho thread/process để tránh treo CI không?
- Test có chạy ổn khi parallel và đảo thứ tự không?
- Test có phân biệt process crash với OS/power-loss test không?

## Kết luận

Thư mục tạm riêng cho từng test case là nền tảng của kiểm thử file persistence đáng tin cậy. Dùng @TempDir để cô lập data, staging, journal, index, lock và backup; tự dựng fixture cho mỗi scenario; đóng resource và reopen store trước khi kết luận dữ liệu đã bền vững. Kiểm thử bằng byte, checksum, failpoint và invariant sau crash; dùng process con cho process crash, barrier/latch cho concurrency và filesystem integration cho atomic move/lock/force. Một test đơn vị không thể chứng minh máy sẽ sống sót sau mất điện, và temp filesystem của CI không đại diện cho mọi filesystem production. Phân tách rõ các cấp kiểm thử, chạy suite song song và giữ bằng chứng đủ để tái hiện lỗi. Khi mỗi tình huống có root riêng và trạng thái đầu vào xác định, test sẽ độc lập, lặp lại được và chỉ ra chính xác failure mode mà storage engine cần xử lý.
