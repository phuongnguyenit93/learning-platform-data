# Kiểm thử dừng tiến trình tại các điểm trước và sau công bố

Một thao tác lưu trữ có thể chạy đúng trong điều kiện bình thường nhưng vẫn làm mất dữ liệu khi process dừng giữa chừng. Ví dụ, ứng dụng ghi snapshot mới, đổi tên file thành công rồi dừng trước khi cập nhật manifest; hoặc manifest đã được thay thế nhưng process chưa kịp trả ACK cho caller. Nếu chỉ kiểm thử trường hợp thành công và ném exception thông thường, các trạng thái trung gian này rất dễ bị bỏ sót.

Kiểm thử crash-stop chủ động dừng process tại những điểm quan trọng của một transaction lưu trữ. Sau khi khởi động lại, test xác minh recovery chọn đúng generation, không đọc file chưa hoàn chỉnh, không mất transaction đã commit, không áp dụng transaction dở dang và có thể chạy lại cleanup. Với file persistence trong Java, những điểm cần kiểm tra thường nằm quanh append journal, force dữ liệu, ghi file tạm, atomic move, thay thế manifest/current pointer và xóa generation cũ.

Mục tiêu của bài này là xây dựng cách kiểm thử có thể lặp lại: xác định commit point, đặt failpoint có chủ đích, chạy thao tác trong subprocess, dừng tiến trình không chạy shutdown hook, khởi động lại recovery và kiểm tra invariant. Bài cũng phân biệt process crash với mất điện, vì hai loại sự cố có thể để lại trạng thái khác nhau trong page cache và filesystem.

## 1. Crash-stop testing kiểm tra điều gì?

Crash-stop test mô phỏng process biến mất đột ngột tại một thời điểm được chọn. Test không cho ứng dụng cơ hội chạy logic đóng bình thường như flush buffer, ghi checkpoint, release lock theo code shutdown hoặc hoàn tất transaction đang mở.

Một storage operation thường có các giai đoạn:

1. Chuẩn bị dữ liệu mới.
2. Ghi file/record vào vùng tạm hoặc journal.
3. Force dữ liệu theo durability contract.
4. Tạo hoặc cập nhật metadata tham chiếu đến dữ liệu.
5. Công bố commit point để reader dùng trạng thái mới.
6. Trả kết quả cho caller.
7. Dọn file/generation cũ khi không còn reader sử dụng.

Crash-stop test dừng ở trước và sau mỗi ranh giới quan trọng để trả lời:

- Dữ liệu nào được coi là đã commit?
- Sau restart, reader thấy trạng thái cũ hay mới?
- Có trạng thái trộn giữa file cũ và metadata mới không?
- Transaction dở dang có bị replay như transaction đã commit không?
- Một transaction đã commit có bị mất hoặc áp dụng hai lần không?
- File tạm/orphan có làm recovery thất bại không?
- Cleanup có thể tiếp tục an toàn sau khi bị dừng giữa chừng không?

Crash-stop testing không chỉ dành cho atomic replace. Nó áp dụng cho journal append, snapshot creation, manifest publication, index swap, multi-file generation, backup publication và cleanup.

## 2. Phân biệt process crash, OS crash và power loss

Không phải mọi cách dừng process đều mô phỏng cùng một failure model.

| Loại sự cố | Ví dụ | Điều gì được mô phỏng | Điều gì chưa được mô phỏng |
|---|---|---|---|
| Exception có kiểm soát | Ném IOException rồi đóng channel. | Error handling trong cùng process. | Process biến mất đột ngột; shutdown/close vẫn có thể chạy. |
| Graceful termination | Gọi close, shutdown hook, SIGTERM. | Quy trình dừng bình thường. | Mất đột ngột giữa lệnh ghi. |
| Process crash | Runtime.halt, SIGKILL hoặc terminate process từ bên ngoài. | JVM không chạy finally/shutdown hook sau điểm dừng. | Kernel và filesystem vẫn sống; page cache có thể còn nguyên. |
| OS/kernel crash | VM reset hoặc kernel panic. | Process và kernel dừng đột ngột. | Chưa chắc mô phỏng mất nguồn điện ở thiết bị. |
| Power loss | Cắt nguồn máy/VM host theo môi trường thử nghiệm. | Mất dữ liệu chưa bền vững trong cache và thiết bị. | Không thể suy ra chỉ từ một lần Runtime.halt. |

Trong Java, Runtime.getRuntime().halt(code) kết thúc JVM ngay và không chạy shutdown hook. Đây là cách hữu ích để test process crash. Nhưng hệ điều hành vẫn có thể tiếp tục ghi các dirty page xuống đĩa sau khi JVM chết. Vì vậy, test bằng halt không chứng minh rằng force/rename đã bền vững qua mất điện.

Nên có hai tầng kiểm thử:

- **Process-crash suite:** chạy thường xuyên trong CI bằng subprocess và hard halt.
- **Power-loss/durability suite:** chạy trên VM, filesystem và thiết bị đại diện cho production; reset VM hoặc môi trường thử nghiệm theo kịch bản có kiểm soát để kiểm tra write ordering, directory metadata và device cache.

Không gọi một test Runtime.halt là power-loss test. Hãy ghi rõ failure model mà test thực sự bao phủ.

## 3. Xác định commit point trước khi viết test

Crash test chỉ có ý nghĩa khi hệ thống định nghĩa chính xác thời điểm một thay đổi trở thành committed.

Với storage dùng immutable generation và manifest, một quy trình phổ biến:

~~~text
Ghi data files mới vào generation tạm
             |
             v
Force từng data file
             |
             v
Verify checksum và record metadata
             |
             v
Publish tên generation bất biến
             |
             v
Ghi manifest tạm tham chiếu generation mới
             |
             v
Force manifest
             |
             v
Atomic replace current manifest/pointer
             |
             v
Commit point được công bố
             |
             v
ACK caller và cleanup generation cũ sau này
~~~

Trong protocol này, manifest/current pointer là điểm công bố read view. Trước khi pointer mới được publish, manifest cũ vẫn là nguồn sự thật. Sau khi pointer mới được publish, manifest mới phải tham chiếu đầy đủ các file đã được force và verify.

Với append-only journal, commit point có thể là commit marker hợp lệ đã được force. Với protocol khác, commit point có thể là root page, catalog entry hoặc transaction record. Không được mặc định rằng mọi hệ thống đều commit tại rename; hãy lấy điểm commit từ thiết kế storage thật.

### 3.1. Phân biệt visibility và durability

Atomic rename/replace có thể cung cấp visibility nguyên tử cho directory entry theo filesystem/provider: reader thấy tên cũ hoặc tên mới, không thấy trạng thái tên bị thay thế một nửa. Điều đó không tự động đảm bảo rename đã bền vững qua mất điện.

Durability cần write ordering phù hợp:

1. Ghi data.
2. Force data và metadata file cần thiết.
3. Publish file generation.
4. Đảm bảo directory entry bền vững theo khả năng của platform.
5. Ghi và force manifest mới.
6. Publish current pointer/manifest.
7. Đảm bảo directory metadata của pointer bền vững theo platform.

Java NIO không cung cấp một cách đồng bộ directory portable trên mọi filesystem. FileChannel.force(true) trên file không nhất thiết đồng bộ directory entry sau rename. Hãy xác định semantics thực tế của OS, filesystem, provider và thiết bị.

### 3.2. Kết quả kỳ vọng quanh commit point

Một API có thể trả về ba trạng thái đối với caller:

- **Committed:** commit point đã hoàn tất theo durability contract; sau restart phải thấy transaction.
- **Not committed:** commit point chưa xảy ra; sau restart không được áp dụng transaction.
- **Unknown to caller:** process dừng sau commit point nhưng trước khi trả ACK; recovery có thể thấy transaction đã commit. Caller phải retry bằng transaction ID/idempotency key để tra cứu kết quả.

Không thể luôn đảm bảo caller biết chính xác kết quả nếu process chết giữa commit và ACK. Điều cần đảm bảo là storage recovery có một kết quả duy nhất, và retry không tạo side effect trùng lặp.

## 4. Lập danh sách failpoint theo từng thao tác

Failpoint là vị trí test-only mà chương trình có thể dừng ngay sau một bước xác định. Tên failpoint nên phản ánh trạng thái đã hoàn thành, ví dụ AFTER_DATA_FORCE hoặc AFTER_POINTER_REPLACE.

### 4.1. Failpoint cho safe replace

| Failpoint | Trạng thái ngay trước khi dừng | Kết quả recovery mong đợi |
|---|---|---|
| BEFORE_TEMP_CREATE | Chưa có file tạm. | Generation cũ còn current. |
| AFTER_TEMP_CREATE | File tạm rỗng đã tạo. | Generation cũ current; temp được bỏ qua/dọn sau. |
| AFTER_PARTIAL_DATA_WRITE | File tạm chỉ có một phần payload. | Không được tham chiếu file tạm; recovery vẫn dùng generation cũ. |
| AFTER_DATA_WRITE_BEFORE_FORCE | Byte đã ghi qua API nhưng chưa force. | File tạm không được công bố; generation cũ vẫn hợp lệ. |
| AFTER_DATA_FORCE | File tạm đã force. | Generation cũ vẫn current; file tạm có thể được verify rồi tiếp tục hoặc dọn. |
| AFTER_DATA_RENAME | Data file đã có tên immutable cuối. | Nếu manifest chưa publish, generation cũ current; file mới là orphan hợp lệ để resume hoặc cleanup. |
| AFTER_DATA_DIRECTORY_SYNC | Directory entry của data generation đã được đồng bộ theo platform. | Generation cũ vẫn current; data file mới đã có tên bền vững nhưng chưa được tham chiếu. |
| AFTER_MANIFEST_WRITE | Manifest tạm đã ghi nhưng chưa force. | Manifest cũ current. |
| AFTER_MANIFEST_FORCE | Manifest tạm đã force nhưng chưa publish. | Manifest cũ current; manifest mới chưa có hiệu lực. |
| BEFORE_POINTER_REPLACE | Chuẩn bị thay current pointer. | Manifest cũ current. |
| AFTER_POINTER_REPLACE | Pointer mới đã được thay thế ở namespace hiện tại. | Process-crash recovery dùng manifest mới; power-loss outcome còn phụ thuộc directory durability. |
| AFTER_DIRECTORY_SYNC | Directory metadata đã được đồng bộ theo platform test. | Manifest mới phải tồn tại sau failure model được kiểm thử. |
| AFTER_COMMIT_BEFORE_ACK | Commit đã xong, caller chưa nhận ACK. | Recovery thấy trạng thái mới; retry transaction ID không áp dụng lại. |
| DURING_OLD_GENERATION_CLEANUP | Một phần file cũ đã xóa. | Generation mới vẫn current; cleanup có thể chạy lại. |

### 4.2. Failpoint cho journal append

- Trước record đầu tiên.
- Sau header nhưng trước payload.
- Sau payload nhưng trước checksum/footer.
- Sau record hoàn chỉnh nhưng trước commit marker.
- Sau commit marker nhưng trước force.
- Sau force nhưng trước ACK.
- Sau rotate segment nhưng trước manifest update.
- Sau manifest update nhưng trước cleanup segment cũ.

### 4.3. Failpoint cho multi-file transaction

Nếu một operation publish nhiều file:

- Sau khi file thứ nhất force.
- Sau khi file thứ hai force.
- Sau khi index được tạo.
- Sau khi manifest tạm tham chiếu tất cả file.
- Sau khi manifest được force.
- Sau khi current pointer đổi.
- Sau khi reader generation mới được mở.
- Trong lúc xóa source files cũ.

Điều quan trọng là failpoint phải được đặt quanh ranh giới state transition, không phải chỉ rải ngẫu nhiên sau mỗi dòng code.

## 5. Invariant phải kiểm tra sau restart

Đừng chỉ kiểm tra process restart thành công. Hãy định nghĩa invariant có thể quan sát được.

### 5.1. Atomicity invariant

Sau recovery, read view phải là một trong các trạng thái hợp lệ đã định nghĩa: toàn bộ generation cũ hoặc toàn bộ generation mới. Không được có manifest mới trỏ đến file thiếu, checksum sai hoặc chỉ có một phần transaction.

### 5.2. Durability invariant

Nếu API đã xác nhận committed trước khi process bị dừng, dữ liệu phải xuất hiện sau recovery theo durability contract. Nếu process chết trước commit point, dữ liệu không được xuất hiện như transaction đã commit.

### 5.3. No partial transaction

Transaction nhiều record phải xuất hiện toàn bộ hoặc không xuất hiện. Nếu journal có ba record và commit marker nhưng crash trước marker, recovery không được áp dụng hai record đầu như transaction độc lập trừ khi format định nghĩa chúng là operation riêng.

### 5.4. No duplicate effects

Chạy recovery nhiều lần phải cho cùng kết quả. Retry cùng transaction ID không được tăng balance hai lần, append event trùng hoặc tạo hai generation current.

### 5.5. Referential integrity

Mọi path trong current manifest phải tồn tại và trỏ đến file đã verify. Index offset phải thuộc segment/generation tương ứng. Manifest không được trỏ tới temp path hoặc file đã bị cleanup.

### 5.6. Cleanup safety

Cleanup không được xóa file còn được current manifest, reader lease, backup catalog hoặc restore point hợp lệ tham chiếu. Nếu crash giữa cleanup, lần chạy sau phải tiếp tục mà không làm hỏng generation mới.

## 6. Tạo test harness bằng subprocess

Test trong cùng JVM khó mô phỏng process chết đột ngột vì test runner vẫn còn sống, channel có thể được đóng trong finally và static state vẫn tồn tại. Một harness tốt chạy writer trong process con:

1. Parent tạo storage root tạm và ghi generation ban đầu hợp lệ.
2. Parent khởi chạy child JVM với operation và failpoint cụ thể.
3. Child thực hiện operation thật.
4. Khi tới failpoint, child gọi Runtime.halt(exitCode).
5. Parent xác nhận exit code đúng.
6. Parent khởi chạy recovery trong process mới.
7. Parent đọc read view và kiểm tra invariant.
8. Parent có thể khởi động recovery lần hai để xác minh idempotency.

Dùng storage root riêng cho từng test để tránh dữ liệu từ test trước ảnh hưởng kết quả. Child và parent không chia sẻ object Java; chỉ giao tiếp qua file trên đĩa và exit code.

### 6.1. Failpoint test-only

Không để bất kỳ request bên ngoài nào có thể yêu cầu production process halt. Failpoint phải chỉ được kích hoạt trong test harness, ví dụ qua command-line argument của child process trong test profile.

~~~java
final class CrashPoint {
    private final String selected;

    CrashPoint(String selected) {
        this.selected = selected;
    }

    void hit(String name) {
        if (name.equals(selected)) {
            Runtime.getRuntime().halt(86);
        }
    }
}
~~~

Exit code 86 là mã do test quy ước. Nếu process kết thúc bằng mã đó, parent biết child đã dừng tại failpoint. Không dùng shutdown hook để ghi marker sau halt vì mục đích của test là bỏ qua cleanup hook.

### 6.2. Đặt failpoint trong code lưu trữ

Ví dụ rút gọn của một quy trình publish generation:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishGeneration(Path root,
                              byte[] encodedData,
                              byte[] encodedManifest,
                              CrashPoint crash) throws IOException {
    Path tempData = root.resolve("generation-12.data.tmp");
    Path finalData = root.resolve("generation-12.data");
    Path tempManifest = root.resolve("current.manifest.tmp");
    Path currentManifest = root.resolve("current.manifest");

    crash.hit("BEFORE_TEMP_CREATE");
    try (FileChannel channel = FileChannel.open(
            tempData,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        crash.hit("AFTER_TEMP_CREATE");

        ByteBuffer source = ByteBuffer.wrap(encodedData);
        int half = source.remaining() / 2;
        int oldLimit = source.limit();
        source.limit(source.position() + half);
        while (source.hasRemaining()) {
            channel.write(source);
        }
        crash.hit("AFTER_PARTIAL_DATA_WRITE");

        source.limit(oldLimit);
        while (source.hasRemaining()) {
            channel.write(source);
        }
        crash.hit("AFTER_DATA_WRITE_BEFORE_FORCE");
        channel.force(true);
    }
    crash.hit("AFTER_DATA_FORCE");

    Files.move(tempData, finalData, StandardCopyOption.ATOMIC_MOVE);
    crash.hit("AFTER_DATA_RENAME");
    syncDirectoryIfSupported(root);
    crash.hit("AFTER_DATA_DIRECTORY_SYNC");

    try (FileChannel channel = FileChannel.open(
            tempManifest,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer manifest = ByteBuffer.wrap(encodedManifest);
        while (manifest.hasRemaining()) {
            channel.write(manifest);
        }
        crash.hit("AFTER_MANIFEST_WRITE");
        channel.force(true);
    }
    crash.hit("AFTER_MANIFEST_FORCE");
    crash.hit("BEFORE_POINTER_REPLACE");

    Files.move(tempManifest, currentManifest,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
    crash.hit("AFTER_POINTER_REPLACE");

    // Directory sync sau khi thay current pointer cần implementation theo OS/provider.
    syncDirectoryIfSupported(root);
    crash.hit("AFTER_DIRECTORY_SYNC");
    crash.hit("AFTER_COMMIT_BEFORE_ACK");
}

static void syncDirectoryIfSupported(Path directory) throws IOException {
    // Pseudocode hook: triển khai và kiểm thử theo platform/provider.
    // Java NIO không bảo đảm mở/force directory trên mọi hệ thống.
}
~~~

Đây là khung minh họa failpoint, không phải một storage engine hoàn chỉnh. Trong production code, manifest phải chứa checksum và identity của finalData; trước pointer replace phải verify file đó. Tên generation phải duy nhất hoặc được tạo bằng ID tăng dần/UUID. Việc thay current manifest cần được serialize bằng writer lock. ATOMIC_MOVE cần cùng filesystem và provider phải hỗ trợ; hành vi khi target đã tồn tại cần được xác minh trên provider thực tế. Hàm syncDirectoryIfSupported là điểm mở rộng theo platform, không được coi là đã force directory khi thân hàm còn trống.

Một chi tiết quan trọng: ví dụ cố ý ghi một nửa buffer rồi dừng để tạo file tạm không hoàn chỉnh. Recovery không được coi file .tmp là generation hiện hành. File finalData chỉ được tham chiếu sau khi hoàn tất, force và verify.

### 6.3. Parent test khởi chạy child JVM

~~~java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

static int runCrashChild(Path storageRoot, String failpoint)
        throws Exception {
    String javaExecutable = Path.of(
            System.getProperty("java.home"), "bin",
            isWindows() ? "java.exe" : "java").toString();

    Process process = new ProcessBuilder(
            javaExecutable,
            "-cp", System.getProperty("java.class.path"),
            "example.CrashWriterMain",
            storageRoot.toAbsolutePath().toString(),
            failpoint)
            .redirectOutput(storageRoot.resolve("child.log").toFile())
            .redirectErrorStream(true)
            .start();

    boolean exited = process.waitFor(30, TimeUnit.SECONDS);
    if (!exited) {
        process.destroyForcibly();
        throw new AssertionError("Crash child timed out");
    }
    return process.exitValue();
}

static boolean isWindows() {
    return System.getProperty("os.name")
            .toLowerCase(java.util.Locale.ROOT).contains("win");
}
~~~

Child entry point đọc root và failpoint từ arguments, mở storage và gọi operation. Ví dụ chuyển stdout/stderr vào child.log để child không bị chặn vì pipe output đầy và parent có thể đọc log sau khi process kết thúc. Trong test thật, assert exit code 86 cho các failpoint đã chọn và assert exit code bình thường cho case không bật failpoint.

Không dùng destroyForcibly() làm điểm dừng chính nếu có thể điều khiển child qua failpoint. Kill cưỡng bức từ parent là một test bổ sung hữu ích để kiểm tra harness hoặc timing, nhưng khó bảo đảm child đã đến đúng vị trí cần kiểm tra.

## 7. Recovery phải là một phần của test

Một failpoint test chưa hoàn tất khi child chết. Bước quan trọng là chạy đúng recovery path mà ứng dụng dùng sau restart.

### 7.1. Recovery của generation và manifest

Một quy trình recovery có thể:

1. Lấy writer/process lock trước khi thay đổi metadata.
2. Đọc current pointer/manifest.
3. Kiểm tra manifest checksum, format version và generation identity.
4. Kiểm tra mọi file được manifest tham chiếu có tồn tại và checksum hợp lệ.
5. Chọn read view đã commit theo protocol.
6. Bỏ qua temp file và output chưa publish.
7. Phát hiện orphan generation để cleanup sau khi chắc chắn không được tham chiếu.
8. Mở reader/writer khi state đã nhất quán.

Không chọn generation có số lớn nhất chỉ vì tên file lớn hơn. Một generation có thể đã được ghi xong nhưng chưa được công bố. Current pointer/commit record là căn cứ, trừ khi protocol có quy tắc recovery khác được định nghĩa rõ.

### 7.2. Recovery của journal

Journal scanner cần kiểm tra:

- Magic/header và format version.
- Record length hợp lệ và không vượt giới hạn.
- Payload đủ byte.
- Checksum đúng.
- Transaction boundary hợp lệ.
- Commit marker hợp lệ.
- Sequence liên tục hoặc tuân theo quy tắc gap/partition.

Tail không hoàn chỉnh có thể được truncate hoặc bỏ qua theo format. Nếu truncate là bước recovery, nó cũng cần đúng thứ tự force và test crash giữa lúc truncate/rewrite checkpoint.

Không replay record chỉ vì record header có sequence. Chỉ replay transaction được xác định committed theo journal protocol.

### 7.3. Recovery lặp lại nhiều lần

Chạy recovery hai hoặc ba lần liên tiếp mà không có writer mới. Read view, current generation và transaction count phải giữ nguyên. Cleanup có thể tiếp tục giảm orphan files nhưng không được thay đổi dữ liệu nghiệp vụ.

Idempotent recovery đặc biệt quan trọng khi process có thể crash ngay trong lúc recovery. Test nên đặt failpoint cả trong:

- Sau khi chọn manifest.
- Sau khi truncate journal tail.
- Sau khi rebuild index.
- Sau khi publish recovery manifest.
- Trong lúc xóa orphan.

## 8. Ma trận test trước và sau công bố

Với một thao tác thay generation từ G10 sang G11, ma trận tối thiểu:

| Điểm dừng | Current pointer trước crash | Kết quả sau process restart | Điều cần assert |
|---|---|---|---|
| Trước ghi temp | G10 | G10 | Record cũ còn; record mới chưa xuất hiện. |
| Giữa lúc ghi data temp | G10 | G10 | Temp không được đọc như dữ liệu current. |
| Sau force data, trước rename | G10 | G10 | G11 temp có thể verify nhưng chưa current. |
| Sau rename data, trước manifest | G10 | G10 | G10 đọc bình thường; G11 là orphan chưa publish. |
| Sau data directory sync, trước manifest | G10 | G10 | Tên G11 đã bền vững nhưng chưa được current manifest tham chiếu. |
| Sau force manifest temp | G10 | G10 | Manifest temp không làm đổi read view. |
| Ngay trước pointer replace | G10 | G10 | Không có partial switch. |
| Ngay sau pointer replace | G11 | G11 trong process-crash test | G11 đủ file/checksum và đọc được. |
| Sau directory sync, trước ACK | G11 | G11 | Caller có thể chưa biết kết quả; retry không nhân đôi. |
| Trong cleanup G10 | G11 | G11 | File G11 không bị xóa; cleanup G10 có thể retry. |

Với power-loss test, kết quả quanh rename trước directory sync phụ thuộc filesystem/provider và durability protocol. Nếu platform contract cho phép old hoặc new pointer sau mất điện, cả hai trạng thái phải được recovery xử lý; nếu contract yêu cầu new sau ACK, test sau ACK phải luôn thấy new. Không đặt expectation mạnh hơn bảo đảm thực tế của platform.

### 8.1. Test append journal

| Điểm dừng | Kết quả mong đợi |
|---|---|
| Giữa record payload | Record dở dang bị bỏ qua; transaction chưa commit. |
| Sau record hoàn chỉnh, trước commit marker | Transaction chưa được replay. |
| Sau commit marker, trước force | Kết quả phụ thuộc durability contract và failure model; caller có thể không rõ. |
| Sau force, trước ACK | Transaction phải được recovery; retry ID trả kết quả cũ. |
| Sau ACK | Transaction bắt buộc tồn tại sau recovery. |

### 8.2. Test multi-file transaction

Tạo transaction cập nhật hai record A và B, rồi dừng tại các điểm giữa ghi A/B, sau commit marker và sau manifest publication. Sau recovery, chỉ chấp nhận:

- Cả A và B ở version mới; hoặc
- Cả A và B ở version cũ.

Không chấp nhận A mới nhưng B cũ nếu API cam kết atomic transaction. Nếu thiết kế dùng staging files và manifest làm commit point, reader chỉ được thấy cả generation sau pointer switch.

## 9. Kiểm tra ACK và retry khi kết quả không rõ

Một lỗi phổ biến là test chỉ xem process exit code rồi kết luận transaction đã commit hay chưa. Nhưng process có thể chết sau commit point trước khi gửi ACK.

Dùng transaction ID ổn định:

~~~text
Caller sends transaction tx-900
          |
          v
Storage writes and commits tx-900
          |
          v
Process halts before ACK
          |
          v
Caller retries tx-900
          |
          v
Storage finds committed tx-900
          |
          v
Return original result; do not apply twice
~~~

Test cần xác minh:

- Transaction ID được ghi bền vững cùng commit record.
- Recovery dựng lại lookup từ transaction ID sang kết quả.
- Retry trả kết quả đã commit hoặc một trạng thái tương đương.
- Sequence và business counter không tăng lần thứ hai.
- Nếu transaction chưa commit, retry có thể thực hiện lại an toàn.

Nếu API không hỗ trợ idempotency key, phải có một cơ chế tương đương để caller phân biệt timeout với transaction mới. Không giả định network/client luôn nhận được ACK đúng lúc.

## 10. Atomic move và filesystem cần kiểm thử ra sao?

Java NIO cho phép yêu cầu StandardCopyOption.ATOMIC_MOVE, nhưng provider có thể không hỗ trợ hoặc có semantics riêng khi target tồn tại. Test cần chạy trên filesystem thực tế mà ứng dụng dùng.

### 10.1. Cùng filesystem

Atomic move thường chỉ có thể được đảm bảo trong cùng filesystem. Tạo temp file trong cùng directory hoặc cùng filesystem với destination. Nếu staging nằm trên volume khác, move có thể thất bại với AtomicMoveNotSupportedException hoặc không thể dùng cùng protocol.

### 10.2. Replace target hiện hữu

Khi dùng ATOMIC_MOVE cùng REPLACE_EXISTING, Java API mô tả một số hành vi của provider là implementation-specific. Kiểm thử:

- Target chưa tồn tại.
- Target đã tồn tại.
- Process dừng ngay trước và sau move.
- Hai writer cạnh tranh replace.
- File đang được reader mở.
- Filesystem/provider không hỗ trợ atomic move.

Nếu không có atomic replace đáng tin cậy, dùng protocol khác như immutable manifest generation cộng pointer slot/commit record có checksum và recovery rule. Không tự giả định Files.move mặc định luôn atomic.

### 10.3. Directory metadata

Rename file thay đổi directory entry. Trên một số platform có thể mở directory bằng FileChannel và force; trên platform khác thao tác này không được hỗ trợ. Hãy viết adapter theo platform và test capability lúc startup hoặc trong deployment validation.

Process crash test chỉ xác minh trạng thái namespace khi kernel còn sống. Để kiểm tra rename có bền vững qua power loss, cần test môi trường có thể làm mất cache và xác minh sau boot.

## 11. Test file lock và nhiều process

Crash-stop cũng có thể kiểm tra lock recovery:

1. Child A lấy FileLock trên writer lock file.
2. Child A dừng bằng Runtime.halt.
3. Child B thử lấy lock.
4. Xác minh lock được hệ điều hành giải phóng sau khi process A kết thúc.
5. Xác minh child B đọc manifest và writer epoch hợp lệ trước khi ghi.

FileLock là lock do hệ điều hành/provider quản lý; file sentinel có thể vẫn còn trên đĩa sau khi process chết. Không xóa lock file để “giải phóng khóa”. Mọi process phải mở cùng một lock path ổn định và tuân theo protocol.

Trong cùng JVM, overlapping lock có thể ném OverlappingFileLockException thay vì chờ như hai process độc lập. Vì vậy, test nhiều thread cần JVM lock hoặc serialization riêng; test nhiều process cần subprocess thật.

Với lease/fencing, test thêm trường hợp process A pause lâu, lease hết hạn, process B nhận epoch mới rồi A sống lại. A phải bị từ chối ghi vì fencing token cũ. Chỉ kiểm tra FileLock tự giải phóng chưa đủ để chứng minh lease protocol an toàn.

## 12. Kiểm thử crash ngẫu nhiên và lặp lại

Sau khi các failpoint xác định đã pass, có thể bổ sung test ngẫu nhiên:

- Random chọn một failpoint trong operation.
- Random payload size và số record.
- Random số transaction trong batch.
- Random thời điểm restart.
- Random lặp recovery nhiều lần.
- Random chạy reader trong khi writer publish.

Mỗi test cần seed có thể tái hiện. Khi thất bại, ghi seed, operation, failpoint, transaction ID, generation trước/sau và manifest checksum.

Không dùng random test để thay thế failpoint matrix. Random test giúp khám phá interleaving chưa dự đoán; failpoint test cung cấp coverage ổn định cho commit boundary.

### 12.1. Crash storm

Chạy chuỗi thao tác:

1. Ghi một batch.
2. Chọn failpoint.
3. Dừng child.
4. Restart recovery.
5. Kiểm tra invariant.
6. Tiếp tục với operation tiếp theo.

Lặp hàng trăm hoặc hàng nghìn lần trên storage root mới cho mỗi seed hoặc trên một root được recovery đúng sau mỗi vòng. Theo dõi disk usage để phát hiện orphan/temp tích lũy vô hạn.

### 12.2. Reader/writer interleaving

Một test reader mở generation G10 rồi giữ pin. Writer publish G11. Cleanup chạy trong lúc reader G10 vẫn hoạt động. Xác minh:

- Reader cũ đọc tiếp G10 không lỗi.
- Reader mới đọc G11.
- Cleanup không xóa file G10 trước khi reader release.
- Sau release, cleanup có thể xóa G10.
- Crash trong cleanup không ảnh hưởng G11.

## 13. Thu thập bằng chứng để chẩn đoán test

Khi test fail, cần biết process dừng tại đâu và recovery đã chọn gì. Ghi metadata nhỏ, không dựa vào log flush từ child vì Runtime.halt có thể không flush log.

Parent test nên lưu:

- Test case ID và random seed.
- Storage root riêng.
- Operation/transaction ID.
- Failpoint được chọn.
- Child exit code.
- Stdout/stderr đã capture.
- Manifest generation/checksum trước test.
- Manifest generation/checksum sau recovery.
- Journal committed watermark.
- File inventory sau recovery.
- Invariant nào fail.

Không dùng một file marker do child ghi sau khi tới failpoint làm bằng chứng duy nhất; process có thể dừng trước khi marker được force. Exit code từ halt cộng với state trên đĩa là bằng chứng chính.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao không đủ | Cách làm đúng |
|---|---|---|
| Chỉ ném IOException | finally/close có thể chạy và flush dữ liệu. | Dừng child process bằng hard halt. |
| Test trong cùng JVM | Static state, thread và channel có thể còn ảnh hưởng. | Dùng subprocess với storage root riêng. |
| Coi Runtime.halt là power loss | Kernel/page cache vẫn hoạt động. | Tách process-crash và power-loss suite. |
| Chỉ test sau thao tác hoàn tất | Bỏ sót trạng thái giữa các bước. | Failpoint trước/sau write, force, rename và commit. |
| Chỉ assert file tồn tại | File có thể thiếu record hoặc checksum sai. | Kiểm tra manifest, checksum, sequence và business invariant. |
| Chọn generation có tên lớn nhất | Có thể là output chưa publish. | Theo current pointer/commit protocol. |
| ACK trước force | Caller tin dữ liệu đã bền vững nhưng restart có thể mất. | ACK sau commit point theo contract. |
| Xóa source ngay sau pointer switch | Reader cũ có thể còn dùng file. | Pin/lease/grace period rồi cleanup. |
| Chỉ test một lần recovery | Recovery có thể crash và không idempotent. | Lặp recovery và inject crash trong recovery. |
| Không kiểm tra retry sau ACK bị mất | Có thể áp dụng transaction hai lần. | Transaction ID/idempotency key và replay test. |
| Giả định ATOMIC_MOVE luôn hỗ trợ | Provider/filesystem có thể từ chối hoặc khác semantics. | Test trên platform mục tiêu và có protocol fallback rõ. |

## 15. Checklist crash-stop testing

- [ ] Đã xác định failure model: exception, graceful stop, process crash hay power loss.
- [ ] Đã xác định commit point và durability contract.
- [ ] Đã phân biệt visibility atomicity với persistence qua mất điện.
- [ ] Có failpoint trước/sau data write, force, rename, manifest force và pointer replace.
- [ ] Có failpoint sau directory sync của data generation và sau directory sync của current pointer.
- [ ] Có failpoint trước/sau ACK và trong cleanup.
- [ ] Failpoint chỉ bật trong test harness, không mở endpoint production.
- [ ] Child process dùng Runtime.halt hoặc cơ chế hard kill phù hợp.
- [ ] Parent xác nhận exit code và lưu output chẩn đoán.
- [ ] Recovery chạy trong process mới trên cùng storage root.
- [ ] Manifest current chỉ tham chiếu file hoàn chỉnh và checksum hợp lệ.
- [ ] Journal recovery chỉ replay transaction committed.
- [ ] Multi-record transaction không bị áp dụng một phần.
- [ ] Transaction ID hỗ trợ retry sau khi ACK bị mất.
- [ ] Recovery chạy nhiều lần cho cùng kết quả.
- [ ] Orphan/temp cleanup không xóa file được manifest hoặc backup tham chiếu.
- [ ] Reader cũ được bảo vệ trong lúc generation mới publish và cleanup.
- [ ] FileLock được kiểm thử với nhiều process; lease có fencing nếu cần.
- [ ] ATOMIC_MOVE được kiểm thử trên filesystem/provider triển khai.
- [ ] Có test riêng cho directory durability/power loss nếu yêu cầu.
- [ ] Test có seed, failpoint và manifest evidence để tái hiện lỗi.

## Kết luận

Kiểm thử dừng tiến trình tại các điểm trước và sau công bố giúp xác minh storage protocol trong những trạng thái mà test thành công thông thường không chạm tới. Trước commit point, recovery phải giữ read view cũ và bỏ qua dữ liệu chưa publish. Sau commit point, recovery phải thấy read view mới đầy đủ, kể cả khi caller chưa nhận ACK. Journal scanner, manifest validation, checksum, transaction ID và cleanup idempotent cùng nhau bảo vệ các invariant đó.

Hãy đặt failpoint quanh write, force, rename, manifest/pointer replace, ACK và cleanup; chạy operation trong subprocess để JVM dừng mà không chạy shutdown hook; sau đó khởi động recovery trong process mới và kiểm tra dữ liệu thực tế. Cuối cùng, phân biệt process crash với OS crash và power loss. Chỉ test trên filesystem/provider và failure model đại diện mới cho biết mức durability mà hệ thống thực sự cung cấp.
