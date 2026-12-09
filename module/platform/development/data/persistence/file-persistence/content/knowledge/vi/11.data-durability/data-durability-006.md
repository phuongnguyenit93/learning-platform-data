# Độ bền của thay đổi thư mục và giới hạn API khả chuyển

Khi ghi một tệp quan trọng, ứng dụng thường ghi nội dung vào tệp tạm, gọi `FileChannel.force(true)`, rồi đổi tên tệp tạm thành tên chính thức bằng `Files.move(...)`. Quy trình này giúp bảo vệ nội dung tệp và có thể công bố tên mới một cách nguyên tử nếu filesystem hỗ trợ `ATOMIC_MOVE`. Tuy nhiên, còn một phần khác của trạng thái lưu trữ cần được bảo vệ: **entry của thư mục** ánh xạ tên tệp đến đối tượng tệp.

Tạo tệp, đổi tên, di chuyển hoặc xóa tệp đều làm thay đổi metadata của thư mục cha. Đồng bộ nội dung tệp không tự động đồng bộ các thay đổi namespace đó. Nếu ứng dụng cần chịu được mất điện hoặc sự cố hệ điều hành, phải hiểu rõ khác biệt giữa đồng bộ tệp và đồng bộ thư mục, cũng như giới hạn của Java NIO trên từng nền tảng.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, độ bền dữ liệu bao gồm nội dung bản ghi, metadata, manifest và cấu trúc thư mục. `Path`, `Files` và `FileChannel` cung cấp API khả chuyển cho nhiều thao tác, nhưng Java SE không có một API chung bảo đảm force directory entry trên mọi hệ điều hành và filesystem. Thiết kế cần công bố rõ mức bảo đảm thực tế thay vì xem `force(true)` là lời hứa cho toàn bộ cây thư mục.

## 1. Nội dung tệp và entry của thư mục là hai loại trạng thái

Một thư mục lưu các entry, mỗi entry liên kết một tên với một đối tượng filesystem. Ví dụ:

```text
store/
  state.dat
  manifest.json
```

Nội dung `state.dat` nằm trong đối tượng tệp. Tên `state.dat` và quan hệ giữa tên đó với đối tượng tệp được quản lý bởi thư mục `store`.

Các thao tác sau làm thay đổi namespace của thư mục:

- Tạo một tệp mới.
- Tạo hoặc xóa một thư mục con.
- Đổi tên một tệp.
- Di chuyển tệp từ thư mục này sang thư mục khác.
- Xóa một tệp hoặc thư mục.
- Tạo hoặc xóa hard link trên filesystem hỗ trợ.

Vì vậy, khi ứng dụng gọi `Files.createFile`, `Files.createDirectories`, `Files.move` hoặc `Files.delete`, nội dung của các tệp liên quan và metadata thư mục là hai phạm vi độ bền riêng biệt.

## 2. `FileChannel.force()` bảo vệ điều gì?

`FileChannel.force(boolean metaData)` yêu cầu các cập nhật đã thực hiện qua channel được chuyển đến thiết bị lưu trữ theo khả năng của hệ điều hành và thiết bị.

- `force(false)` yêu cầu đồng bộ nội dung tệp; metadata của tệp chỉ được đồng bộ trong phạm vi cần thiết để khôi phục nội dung.
- `force(true)` yêu cầu đồng bộ cả nội dung và metadata của tệp.

Ví dụ, khi ghi một tệp tạm, `force(true)` giúp yêu cầu hệ thống lưu nội dung mới cùng metadata gắn với chính tệp đó. Nó không đồng bộ entry của thư mục cha chứa tên tệp tạm hoặc tên đích sau khi rename.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForceFile(Path file, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Ghi không tiến triển");
            }
        }
        channel.force(true);
    }
}
```

`force(true)` không phải lệnh đồng bộ toàn bộ filesystem, không đồng bộ các tệp khác và không tự làm bền vững thao tác `mkdir`, `rename` hoặc `unlink` đã xảy ra ở thư mục cha. Ngoài ra, bảo đảm cuối cùng còn phụ thuộc filesystem, thiết bị lưu trữ, bộ điều khiển và cache phần cứng.

## 3. Vì sao phải đồng bộ thư mục sau khi đổi tên?

Giả sử ứng dụng thay `state.dat` bằng một phiên bản mới:

```text
store/
  state.dat          <- phiên bản cũ
  state.dat.tmp      <- phiên bản mới đã được ghi
```

Sau khi ghi và force tệp tạm, ứng dụng gọi:

```java
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
```

Nếu move thành công, người đọc mới có thể thấy `state.dat` trỏ đến phiên bản mới. Nhưng việc thay đổi tên trong thư mục là một cập nhật namespace. Nếu hệ thống gặp sự cố trước khi metadata thư mục được đồng bộ theo cơ chế của filesystem, trạng thái tên sau khi khởi động lại có thể không được bảo đảm chỉ bởi lần `force(true)` trên tệp tạm.

Trên các hệ thống POSIX, mẫu thực hành phổ biến cho thao tác tạo hoặc rename bền vững là:

1. Ghi nội dung tệp.
2. `fsync` tệp để đồng bộ nội dung và metadata tệp cần thiết.
3. Tạo/đổi tên entry trong thư mục.
4. `fsync` thư mục cha để yêu cầu đồng bộ thay đổi namespace.

Đây là mẫu dựa trên khả năng của hệ điều hành và filesystem, không phải một bảo đảm đồng nhất cho mọi nền tảng. Trên một số hệ thống, cần đồng bộ cả thư mục nguồn và thư mục đích khi rename giữa hai thư mục.

## 4. Java NIO có API khả chuyển để force thư mục không?

Java SE cung cấp `FileChannel.force(...)` cho channel của tệp, nhưng không định nghĩa một API khả chuyển chuyên biệt như `Files.forceDirectory(path)` hoặc `DirectoryChannel.force(...)` để đồng bộ entry của thư mục.

Không nên coi đoạn mã sau là giải pháp portable:

```java
// Không có API Java SE khả chuyển được định nghĩa cho thao tác này:
// Files.forceDirectory(directory);
```

Một số cách thử mở thư mục bằng `FileChannel.open(directory, READ)` rồi gọi `force(true)` có thể hoạt động trên một số provider hoặc runtime, nhưng có thể thất bại với `AccessDeniedException`, `FileSystemException`, `UnsupportedOperationException` hoặc lỗi phụ thuộc hệ điều hành. Java NIO không cam kết rằng mọi provider cho phép mở directory như một `FileChannel`, cũng không cam kết `force()` trên channel đó có semantics tương đương `fsync(dirfd)`.

Do đó, nếu yêu cầu sản phẩm cần bảo đảm namespace sau mất điện, phải chọn một trong các hướng:

- Tích hợp native theo nền tảng, ví dụ gọi `fsync` trên directory descriptor ở POSIX thông qua JNI/JNA hoặc một lớp native được kiểm soát.
- Dùng thư viện/storage engine đã triển khai và kiểm thử cơ chế đồng bộ thư mục cho nền tảng mục tiêu.
- Công bố rõ mức bảo đảm yếu hơn nếu không có cách đồng bộ thư mục được hỗ trợ.
- Chuyển sang hệ thống lưu trữ có giao thức giao dịch và durability phù hợp nếu không thể đáp ứng yêu cầu bằng API tệp khả chuyển.

Không nên âm thầm nuốt lỗi khi thử đồng bộ thư mục rồi báo thao tác đã bền vững. Nếu directory sync là điều kiện bắt buộc, lỗi hoặc thiếu hỗ trợ phải làm thao tác commit thất bại theo hợp đồng của ứng dụng.

## 5. Cách tiếp cận theo nền tảng

Trên hệ POSIX, thao tác thường dùng là mở thư mục bằng file descriptor rồi gọi `fsync(fd)`; việc mở thường dùng cờ `O_RDONLY` và có thể dùng thêm `O_DIRECTORY` khi nền tảng hỗ trợ. Sau khi đồng bộ, đóng descriptor.

Trên Windows, đồng bộ thư mục và namespace có semantics cùng API khác POSIX; các giải pháp native thường cần mở directory handle với cờ và quyền phù hợp rồi dùng API hệ điều hành tương ứng. Không nên giả định `fsync` POSIX có thể được ánh xạ nguyên xi sang mọi Windows filesystem.

Các filesystem mạng, volume ảo hóa, container overlay và thiết bị có write cache có thể có mức bảo đảm khác với filesystem local thông dụng. Một lệnh đồng bộ thành công ở lớp ứng dụng không thể sửa một thiết bị hoặc tầng lưu trữ báo hoàn tất trước khi dữ liệu thực sự được bảo vệ.

Vì vậy, cần ghi rõ ma trận nền tảng được hỗ trợ: hệ điều hành, filesystem, runtime Java, loại volume và cơ chế native nếu có. Tính khả chuyển của cú pháp API không đồng nghĩa với tính khả chuyển của semantics durability.

## 6. Tách chính sách directory sync khỏi logic lưu trữ

Để logic ghi tệp không phụ thuộc trực tiếp vào JNI/JNA, có thể tạo một abstraction cho việc đồng bộ thư mục:

```java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface DirectorySync {
    void forceDirectory(Path directory) throws IOException;
}
```

Ứng dụng có thể cung cấp implementation theo môi trường:

- `PosixDirectorySync`: gọi lớp native đã được kiểm thử để mở và `fsync` thư mục.
- `WindowsDirectorySync`: gọi implementation native phù hợp với Windows và volume mục tiêu.
- `UnsupportedDirectorySync`: ném lỗi nếu yêu cầu durability bắt buộc nhưng môi trường không có hỗ trợ.
- `BestEffortDirectorySync`: chỉ dùng khi sản phẩm chấp nhận mức bảo đảm thấp hơn và ghi rõ điều đó trong cấu hình/quan sát vận hành.

Không nên đặt một implementation giả chỉ trả về thành công mà không làm gì nếu caller hiểu kết quả đó là directory entry đã được đồng bộ. Nếu có chế độ best-effort, tên và tài liệu API phải thể hiện rõ giới hạn.

## 7. Quy trình thay thế tệp có xét đến directory durability

Với target đã có thư mục cha ổn định và tệp tạm được tạo cùng thư mục, trình tự tổng quát là:

```text
Ghi temp
   |
   v
force(true) trên temp
   |
   v
Đóng channel temp
   |
   v
Files.move(temp, target, ATOMIC_MOVE)
   |
   v
forceDirectory(parent)  <-- nếu nền tảng hỗ trợ và yêu cầu durability cần
   |
   v
Commit được xác nhận theo durability policy
```

Ví dụ dưới đây cho thấy điểm gọi abstraction. Nó giả định `target` là đường dẫn tuyệt đối, tệp tạm nằm cùng thư mục và semantics thay thế target đã được kiểm thử với provider thực tế:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

static void publish(
        Path target,
        byte[] content,
        DirectorySync directorySync) throws IOException {

    if (target == null || !target.isAbsolute()) {
        throw new IllegalArgumentException("target phải tuyệt đối");
    }
    Path normalizedTarget = target.normalize();
    Path parent = normalizedTarget.getParent();
    if (parent == null) {
        throw new IOException("Target không có thư mục cha");
    }
    Objects.requireNonNull(directorySync, "directorySync không được null");
    if (!Files.isDirectory(parent)) {
        throw new IOException("Thư mục cha phải được tạo và chuẩn bị trước: " + parent);
    }

    String prefix = normalizedTarget.getFileName().toString() + ".";
    if (prefix.length() < 3) {
        prefix = "tmp-" + prefix;
    }
    Path temp = Files.createTempFile(parent, prefix, ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count == 0) {
                    throw new IOException("Ghi temp không tiến triển");
                }
            }
            channel.force(true);
        }

        try {
            Files.move(temp, normalizedTarget, StandardCopyOption.ATOMIC_MOVE);
            moved = true;
        } catch (AtomicMoveNotSupportedException exception) {
            throw new IOException("Không hỗ trợ atomic move", exception);
        }

        // Nếu policy yêu cầu namespace durability, implementation phải thực
        // sự đồng bộ thư mục trên nền tảng hiện tại hoặc ném IOException.
        directorySync.forceDirectory(parent);
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
```

Ví dụ dùng `ATOMIC_MOVE` với target chưa tồn tại hoặc với provider đã được kiểm thử về semantics target tồn tại. Theo đặc tả Java, khi dùng `ATOMIC_MOVE`, các tùy chọn khác bị bỏ qua và hành vi target hiện hữu phụ thuộc implementation; không suy ra rằng `REPLACE_EXISTING` sẽ luôn có hiệu lực. Trong một hệ thống thay thế file hiện hữu, cần kiểm thử riêng hoặc dùng tên generation duy nhất cùng manifest commit.

Đoạn code cũng thể hiện một điểm cần thiết kế kỹ: nếu move thành công nhưng `forceDirectory` thất bại, tên mới có thể đã được nhìn thấy bởi reader hiện tại nhưng chưa đạt mức durability yêu cầu. Ứng dụng phải báo trạng thái commit chưa được xác nhận bền vững, ghi nhận để recovery xử lý và không đơn giản coi thao tác là chưa từng xảy ra. Việc retry cũng cần idempotency hoặc generation để tránh công bố trùng.

## 8. Tạo cây thư mục bền vững

`Files.createDirectories(root.resolve("a/b/c"))` tạo các thư mục còn thiếu, nhưng API không cung cấp bảo đảm rằng mọi entry mới trong toàn bộ cây đã được đồng bộ xuống thiết bị.

Nếu cần durability cho cấu trúc thư mục mới, phải xét từng thay đổi namespace:

1. Tạo thư mục con `a` trong parent; đồng bộ parent nếu yêu cầu giữ entry `a` sau sự cố.
2. Tạo `b` trong `a`; đồng bộ `a` theo chính sách.
3. Tạo `c` trong `b`; đồng bộ `b` theo chính sách.
4. Khi tạo tệp trong `c`, force nội dung tệp rồi đồng bộ `c` để bảo vệ entry tên tệp.

Đây là cách suy nghĩ theo từng thư mục cha: nội dung một thư mục và entry của chính thư mục đó trong parent là các phạm vi khác nhau. Với cây thư mục đã tồn tại và đã được bảo vệ trước đó, không cần lặp lại toàn bộ quy trình tạo; nhưng khi tạo partition hoặc thư mục mới trong runtime, cần xác định chính sách rõ ràng.

Không nên giả định một lần `force(true)` trên tệp trong `c` sẽ làm bền vững mọi thư mục cha từ `root` đến `c`.

## 9. Rename trong cùng thư mục và giữa hai thư mục

Nếu source và target ở cùng một thư mục, thao tác rename thay đổi namespace của một thư mục. Sau rename, directory sync cần áp dụng cho thư mục đó nếu chính sách yêu cầu.

Nếu source và target ở hai thư mục khác nhau trên cùng filesystem, rename làm thay đổi cả entry ở thư mục nguồn và thư mục đích. Với mô hình POSIX, quy trình bền vững thường cần đồng bộ cả hai thư mục sau rename:

```text
before:
  staging/  -> temp.dat
  records/  -> (chưa có record.dat)

rename(staging/temp.dat, records/record.dat)

after:
  staging/  -> (không còn temp.dat)
  records/  -> record.dat
```

Đồng bộ riêng `records/` có thể bảo vệ entry đích nhưng chưa nhất thiết bảo vệ việc xóa entry nguồn. Nếu yêu cầu recovery cần trạng thái nhất quán của cả hai thư mục, phải đồng bộ cả hai theo semantics của nền tảng.

Nếu hai thư mục ở hai filesystem, rename nguyên tử thường không khả thi. Khi đó, copy rồi delete là một giao thức nhiều bước với các trạng thái trung gian; không được xem nó tương đương atomic rename.

## 10. Xóa tệp và thư mục cũng cần namespace durability

`Files.delete(path)` hoặc `Files.deleteIfExists(path)` cập nhật entry của thư mục cha. Nếu việc xóa phải còn hiệu lực sau sự cố, cần cơ chế đồng bộ thư mục cha theo nền tảng.

Ví dụ, khi retention xóa một segment cũ:

1. Xác minh segment không còn được reader hoặc manifest đang hoạt động tham chiếu.
2. Cập nhật manifest/index theo một giao thức commit đã thiết kế.
3. Xóa segment.
4. Đồng bộ thư mục chứa segment nếu chính sách durability yêu cầu.
5. Đồng bộ các thư mục khác có entry bị thay đổi nếu thao tác xóa/move liên quan đến chúng.

Thứ tự cập nhật manifest và xóa segment cần được thiết kế để crash không làm manifest tham chiếu một tệp đã biến mất mà không có recovery. Có thể dùng generation bất biến, tombstone hoặc journal để xác định trạng thái sau sự cố.

## 11. Các trạng thái có thể gặp khi crash

Với quy trình ghi tệp tạm, force file, rename và force thư mục, các điểm dừng tạo ra trạng thái khác nhau:

| Điểm dừng | Trạng thái có thể thấy sau khởi động lại | Hướng xử lý |
|---|---|---|
| Trước khi tạo temp | Tệp chính cũ còn nguyên | Dùng phiên bản cũ |
| Sau khi tạo temp, trước khi ghi xong | Temp thiếu hoặc không tồn tại sau crash | Bỏ qua/cách ly temp không hợp lệ |
| Sau khi ghi nhưng trước `force(true)` | Nội dung temp có thể chưa bền vững | Xác minh checksum; không công bố nếu chưa hợp lệ |
| Sau `force(true)`, trước rename | Nội dung temp đã được yêu cầu đồng bộ; entry temp vẫn có thể chưa bền vững | Tệp chính cũ vẫn là bản công bố; xử lý temp theo recovery |
| Sau rename, trước directory sync | Reader hiện tại có thể thấy tên mới; trạng thái namespace sau crash không được bảo đảm bởi file force | Kiểm tra generation và phục hồi theo filesystem contract |
| Sau directory sync thành công | Namespace đã được yêu cầu đồng bộ theo API native và semantics nền tảng | Có thể xác nhận commit theo durability policy đã công bố |

Bảng trên mô tả các cửa sổ sự cố khái quát, không phải dự đoán chính xác trạng thái của mọi filesystem. Một số filesystem dùng journaling hoặc thứ tự ghi riêng; kết quả sau crash phụ thuộc implementation và thiết bị.

## 12. `SYNC`, `DSYNC` và `force()` không thay thế directory sync

Java có các tùy chọn mở tệp `StandardOpenOption.SYNC` và `StandardOpenOption.DSYNC`:

- `SYNC` yêu cầu cập nhật nội dung và metadata của tệp được ghi đồng bộ theo semantics của tùy chọn.
- `DSYNC` yêu cầu cập nhật nội dung tệp được ghi đồng bộ; metadata chỉ cần đồng bộ trong phạm vi cần thiết để đọc lại nội dung.

Chúng áp dụng cho thao tác cập nhật tệp qua channel được mở với tùy chọn đó. Chúng không tạo một API khả chuyển để đồng bộ entry của thư mục cha sau `create`, `move` hoặc `delete`.

Tùy chọn đồng bộ có thể làm giảm throughput đáng kể vì mỗi lần ghi có thể phải chờ storage. Hãy chọn theo hợp đồng durability, gom nhiều bản ghi vào batch khi có thể và đo trên filesystem thực tế.

## 13. Thiết kế abstraction và công bố mức bảo đảm

Một store có thể nhận `DirectorySync` qua constructor để biết rõ môi trường có hỗ trợ directory durability hay không:

```java
final class FileStoreWriter {
    private final DirectorySync directorySync;
    private final boolean requireDirectoryDurability;

    FileStoreWriter(DirectorySync directorySync, boolean requireDirectoryDurability) {
        this.directorySync = directorySync;
        this.requireDirectoryDurability = requireDirectoryDurability;
    }

    void afterNamespaceChange(Path parent) throws IOException {
        if (directorySync == null) {
            if (requireDirectoryDurability) {
                throw new IOException("Môi trường không có directory sync");
            }
            return; // Chế độ best-effort: namespace durability không được bảo đảm.
        }
        directorySync.forceDirectory(parent);
    }
}
```

Trong triển khai thật, nên dùng một kiểu kết quả hoặc cấu hình rõ ràng hơn để phân biệt `DURABLE`, `BEST_EFFORT` và `UNSUPPORTED`. Không được ghi log “durable” khi implementation chỉ bỏ qua directory sync.

Tài liệu vận hành nên nêu:

- Hệ điều hành và filesystem đã được kiểm thử.
- Directory sync được triển khai bằng native API nào.
- Ứng dụng có từ chối commit khi directory sync không hỗ trợ hay không.
- Phạm vi các thao tác cần sync: create, rename, unlink, mkdir, manifest update.
- Giới hạn đối với filesystem mạng, volume container và thiết bị có cache.

## 14. Kiểm thử độ bền namespace

Kiểm thử đơn vị chỉ xác minh rằng code gọi đúng abstraction; nó không chứng minh filesystem thật giữ entry sau mất điện. Cần kết hợp nhiều cấp:

1. **Unit test:** xác minh thứ tự `write -> force file -> move -> force directory`, và lỗi ở mỗi bước được truyền đúng.
2. **Integration test:** chạy trên filesystem mục tiêu, xác minh create/rename/delete và hành vi target tồn tại.
3. **Crash test:** dừng tiến trình tại các điểm trước/sau force và rename, sau đó khởi động lại để kiểm tra recovery.
4. **Platform test:** kiểm thử trên từng hệ điều hành, filesystem, volume hoặc provider được hỗ trợ.
5. **Power-loss test:** nếu yêu cầu thực sự bao gồm mất điện, cần môi trường thử nghiệm phần cứng/ảo hóa phù hợp và kiểm tra semantics thiết bị; kill process không thay thế được bài thử này.

Các trường hợp nên có:

- Tạo tệp mới rồi crash trước/sau sync thư mục.
- Rename trong cùng thư mục và giữa hai thư mục.
- Xóa tệp rồi crash trước/sau directory sync.
- Tạo cây thư mục mới nhiều cấp.
- Directory sync ném lỗi hoặc không được hỗ trợ.
- Filesystem mount read-only hoặc mất kết nối.
- Thiết bị báo lỗi ghi hoặc hết dung lượng.
- Hai writer cùng cập nhật namespace và manifest.
- Khởi động lại với temp, tombstone hoặc manifest ở trạng thái trung gian.

## 15. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| `FileChannel.force(true)` đồng bộ mọi thứ liên quan đến tệp | Nó tác động đến nội dung và metadata của tệp qua channel, không phải entry thư mục cha |
| Đóng stream đồng nghĩa dữ liệu đã xuống thiết bị | Đóng tài nguyên không thay thế chính sách force/sync |
| `ATOMIC_MOVE` đồng nghĩa rename bền vững sau mất điện | Atomicity và namespace durability là hai yêu cầu khác nhau |
| `Files.createDirectories()` bảo đảm cây thư mục đã bền vững | API tạo thư mục nhưng không cung cấp hợp đồng force từng parent directory |
| Java có `Files.forceDirectory()` | Java SE không định nghĩa API portable này |
| Mở directory bằng `FileChannel` luôn hoạt động | Provider và hệ điều hành có thể từ chối hoặc có semantics khác |
| Sync thư mục thay thế sync tệp | Directory sync bảo vệ namespace; nội dung tệp vẫn cần force riêng |
| Một lần sync thư mục đích đủ cho rename giữa hai thư mục | Thư mục nguồn cũng có entry bị xóa và có thể cần sync |
| Kill process mô phỏng mất điện | Cache hệ điều hành và thiết bị vẫn hoạt động khi process dừng |

## 16. Checklist thiết kế

- [ ] Phân biệt nội dung tệp với entry tên trong thư mục.
- [ ] Force tệp trước khi công bố nếu yêu cầu durability cần điều đó.
- [ ] Sau create/rename/delete, xác định thư mục cha nào đã thay đổi.
- [ ] Với rename giữa hai thư mục, xem xét đồng bộ cả thư mục nguồn và đích.
- [ ] Không giả định Java NIO có API portable để force directory.
- [ ] Không coi `FileChannel.force(true)` trên tệp là directory sync.
- [ ] Nếu cần directory durability, tích hợp native theo nền tảng và kiểm thử.
- [ ] Nếu không có hỗ trợ, công bố rõ chế độ best-effort hoặc từ chối commit theo policy.
- [ ] Xử lý trường hợp move thành công nhưng directory sync thất bại như trạng thái commit chưa được xác nhận bền vững.
- [ ] Thiết kế recovery cho temp, manifest, tombstone và generation.
- [ ] Kiểm thử trên filesystem và thiết bị triển khai thực tế.
- [ ] Không đánh đồng process crash test với power-loss test.

## 17. Tự kiểm tra

1. Vì sao force nội dung tệp không tự làm bền vững tên tệp trong thư mục?
2. Những thao tác filesystem nào làm thay đổi entry của thư mục cha?
3. Java SE có API portable chuyên biệt để đồng bộ thư mục không?
4. Trên hệ POSIX, vì sao cần mở directory descriptor rồi gọi `fsync`?
5. Khi rename giữa hai thư mục, vì sao có thể cần sync cả thư mục nguồn và đích?
6. `SYNC`, `DSYNC` và `FileChannel.force(true)` khác directory sync như thế nào?
7. Nếu rename đã thành công nhưng directory sync thất bại, ứng dụng nên báo trạng thái commit ra sao?
8. Vì sao kill process không chứng minh dữ liệu sống sót sau mất điện?

Độ bền của tệp và độ bền của thư mục bảo vệ hai phần khác nhau của trạng thái lưu trữ. `FileChannel.force(true)` giúp đồng bộ nội dung cùng metadata của tệp; thay đổi tên, tạo hoặc xóa entry cần cơ chế đồng bộ thư mục theo nền tảng. Java NIO không cung cấp một API directory sync khả chuyển, vì vậy ứng dụng có yêu cầu durability nghiêm ngặt phải tích hợp và kiểm thử native API phù hợp, hoặc công bố rõ giới hạn của chế độ best-effort. Khi phân biệt được hai phạm vi này, quy trình ghi, thay thế, xóa và phục hồi mới có thể đưa ra cam kết độ bền chính xác.
