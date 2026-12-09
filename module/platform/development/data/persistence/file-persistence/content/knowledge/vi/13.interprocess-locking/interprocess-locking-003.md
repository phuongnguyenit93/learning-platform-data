# Phân biệt khóa chia sẻ và khóa độc quyền

Khi nhiều tiến trình Java cùng truy cập một kho dữ liệu dạng tệp, cần một quy tắc phối hợp để reader không đọc trong lúc writer đang cập nhật và hai writer không ghi đè thay đổi của nhau. `FileLock` trong Java NIO hỗ trợ hai chế độ chính: khóa chia sẻ (shared lock) và khóa độc quyền (exclusive lock).

Khóa chia sẻ thường dành cho các tiến trình chỉ đọc cùng một vùng tệp. Nhiều shared lock có thể cùng tồn tại trên vùng chồng lấn nếu filesystem hỗ trợ chế độ này. Khóa độc quyền dành cho thao tác cập nhật; nó xung đột với mọi khóa chia sẻ hoặc độc quyền khác trên vùng chồng lấn. Để mô hình này đúng, mọi tiến trình phải tuân thủ cùng giao thức và khóa cùng một file/region.

Trong file persistence, phân biệt hai chế độ khóa giúp tăng khả năng đọc đồng thời mà vẫn tuần tự hóa writer. Tuy nhiên, khả năng hỗ trợ shared lock phụ thuộc provider và filesystem. Nếu hệ thống không hỗ trợ, yêu cầu shared có thể được chuyển thành exclusive; ứng dụng cần kiểm tra chế độ thực tế bằng `FileLock.isShared()`.

## 1. Hai chế độ khóa giải quyết hai nhu cầu khác nhau

| Chế độ | Ai có thể cùng giữ trên vùng chồng lấn? | Mục đích |
|---|---|---|
| Shared lock | Nhiều reader có thể cùng giữ shared lock. Không cho writer lấy exclusive lock trên vùng đó. | Đọc dữ liệu ổn định khi các writer cùng tuân thủ giao thức khóa. |
| Exclusive lock | Chỉ một chủ thể được giữ khóa trên vùng đó; shared và exclusive khác đều bị chặn. | Ghi, thay thế, truncate hoặc cập nhật metadata có thể ảnh hưởng reader khác. |

Ví dụ, một snapshot chỉ đọc có thể được nhiều tiến trình mở đồng thời bằng shared lock. Khi một tiến trình muốn thay snapshot, nó phải lấy exclusive lock trên cùng vùng khóa. Writer sẽ chờ reader nhả shared lock; reader mới cũng phải chờ writer nhả exclusive lock.

```text
Shared reader A  ----[ shared ]------------------- release
Shared reader B       ----[ shared ]---------- release
Exclusive writer                                  ----[ exclusive ]----
```

Sơ đồ thể hiện writer chỉ bắt đầu sau khi các shared lock chồng lấn đã được nhả. Thứ tự chờ cụ thể, fairness và khả năng chống starvation phụ thuộc hệ điều hành/provider; không nên giả định writer luôn được ưu tiên.

### 1.1. Shared không có nghĩa là khóa mềm

Shared lock vẫn là một khóa thực sự đối với các tiến trình tham gia cùng giao thức. Nó ngăn exclusive lock xung đột trên cùng vùng. “Shared” mô tả khả năng nhiều reader cùng giữ khóa, không có nghĩa là không khóa hoặc chỉ đưa ra gợi ý.

### 1.2. Exclusive không có nghĩa là khóa toàn bộ ứng dụng

Exclusive lock chỉ áp dụng trên vùng byte được yêu cầu. Hai tiến trình có thể khóa các vùng không chồng lấn và tiếp tục song song, nếu provider hỗ trợ đúng ngữ nghĩa vùng khóa. Với metadata chung, header, index hoặc manifest, cần chọn vùng khóa bao phủ mọi dữ liệu có thể xung đột.

## 2. FileLock khóa một vùng byte của file

`FileChannel` cung cấp hai overload chính:

```java
FileLock lock();
FileLock lock(long position, long size, boolean shared);
```

- `lock()` yêu cầu khóa độc quyền trên toàn bộ file.
- `lock(position, size, shared)` yêu cầu khóa vùng bắt đầu tại `position`, có độ dài `size`, theo chế độ shared hoặc exclusive.
- `position` và `size` phải không âm; vùng khóa được xác định theo offset byte, không theo record nghiệp vụ hoặc tên trường.
- `FileLock.position()` và `FileLock.size()` cho biết vùng khóa được biểu diễn bởi đối tượng khóa.

Với một kho dữ liệu đơn giản, khóa toàn bộ file thường dễ phối hợp hơn khóa từng vùng. Nếu khóa theo region, mọi tiến trình phải dùng cùng quy tắc tính offset và kích thước; một writer khóa region khác với reader có thể khiến hai bên không xung đột dù đang thao tác trên cùng dữ liệu logic.

### 2.1. Ví dụ khóa toàn bộ file

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    // Vùng được bảo vệ bởi exclusive lock.
}
```

`lock()` mặc định yêu cầu exclusive lock toàn file. Để yêu cầu shared lock toàn file, dùng overload có tham số:

```java
FileLock lock = channel.lock(0L, Long.MAX_VALUE, true);
```

Đối với shared lock, channel phải được mở ở chế độ có thể đọc. Đối với exclusive lock, channel phải có quyền ghi. Ví dụ mở lock file với cả `READ` và `WRITE` đáp ứng cả hai trường hợp và cho phép tạo file nếu chưa có.

### 2.2. Ví dụ khóa theo vùng

Giả sử một file có header 64 byte và các record cố định 128 byte. Record thứ `i` bắt đầu tại:

\[
offset(i) = 64 + i \times 128
\]

Ứng dụng có thể khóa đúng vùng record nếu mọi process đồng ý layout và vùng đó không chứa metadata dùng chung. Tuy nhiên, cập nhật record có thể ảnh hưởng checksum tổng, index hoặc sequence ở header. Khi đó chỉ khóa record là chưa đủ; cần khóa thêm metadata hoặc dùng một lock cấp đối tượng bao trùm toàn giao dịch.

Khóa vùng byte cũng không biến thao tác ghi nhiều byte thành atomic write. Nó chỉ ngăn các bên tuân thủ giao thức lấy khóa xung đột trên vùng đó.

## 3. Yêu cầu channel khi xin shared hoặc exclusive lock

Chế độ mở channel phải tương thích với loại khóa:

| Yêu cầu | Channel cần có |
|---|---|
| Shared lock | Quyền đọc (`READ`). |
| Exclusive lock | Quyền ghi (`WRITE`). |
| Lock file dùng chung cho cả reader và writer | Có thể mở với `CREATE`, `READ`, `WRITE` để cùng dùng một đường dẫn ổn định. |

Ví dụ mở lock file dùng chung:

```java
FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
```

Mở channel chỉ với `READ` rồi xin exclusive lock có thể thất bại bằng `NonWritableChannelException`. Ngược lại, xin shared lock trên channel không có quyền đọc có thể thất bại bằng `NonReadableChannelException`.

Nên tách lock file khỏi data file khi dữ liệu có thể được thay thế bằng rename. Lock file cần tồn tại ổn định và không bị thay thế trong suốt vòng đời các process sử dụng kho.

## 4. Xin shared lock cho reader

Ví dụ reader lấy shared lock trên lock file ổn định rồi đọc snapshot:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readSnapshot(Path lockPath, Path dataPath)
        throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock(0L, Long.MAX_VALUE, true)) {

        if (!lock.isValid()) {
            throw new IOException("Shared lock is no longer valid");
        }

        if (!lock.isShared()) {
            // Provider đã chuyển yêu cầu shared thành exclusive.
            // Vẫn an toàn về loại trừ, nhưng reader có thể bị tuần tự hóa.
        }

        return Files.readAllBytes(dataPath);
    }
}
```

Ví dụ dùng `Files.readAllBytes` cho snapshot nhỏ. Với file lớn, nên đọc theo stream/channel và giới hạn kích thước. Điều quan trọng là reader giữ khóa trong suốt thời gian đọc; nếu nhả khóa ngay sau khi mở data file, writer có thể cập nhật trong khi reader vẫn đang lấy byte.

Mọi writer phải lấy exclusive lock trên cùng `lockPath` và cùng vùng byte. Nếu writer không tuân thủ, shared lock không thể ngăn tiến trình đó sửa dữ liệu.

### 4.1. Reader không được sửa dữ liệu khi giữ shared lock

Shared lock được thiết kế cho thao tác đọc. Không dùng shared lock rồi ghi vào data file với giả định các reader khác sẽ không bị ảnh hưởng. Nếu một thao tác có thể sửa nội dung, metadata hoặc index, hãy xin exclusive lock.

Nếu reader phát hiện cần sửa chữa dữ liệu, nó nên kết thúc vùng shared, chuyển sang quy trình lấy exclusive lock, đọc lại trạng thái mới nhất rồi mới sửa. Không giữ shared lock trong lúc cố lấy thêm exclusive lock trên cùng vùng.

## 5. Xin exclusive lock cho writer

Writer phải xin exclusive lock trước khi đọc trạng thái sẽ sửa. Điều này bảo vệ toàn bộ read-modify-write và tránh lost update giữa các process:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateSnapshot(Path lockPath, SnapshotCommand command)
        throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        // Đọc phiên bản hiện hành sau khi đã có exclusive lock.
        // Kiểm tra bất biến, tính trạng thái mới và ghi theo commit protocol.
        applyCommandAndPersist(command);
    }
}
```

`SnapshotCommand` và `applyCommandAndPersist` là phần nghiệp vụ của ứng dụng. Writer giữ exclusive lock từ trước khi đọc cho đến sau khi commit. Nếu chỉ khóa lúc ghi, hai process vẫn có thể cùng đọc snapshot cũ và ghi hai kết quả dựa trên cùng phiên bản.

### 5.1. Exclusive lock chặn cả reader lẫn writer

Khi writer giữ exclusive lock trên vùng cần cập nhật:

- Reader xin shared lock trên vùng chồng lấn phải chờ hoặc nhận kết quả không lấy được khóa qua `tryLock`.
- Writer khác xin exclusive lock cũng phải chờ.
- Reader/writer dùng vùng không chồng lấn có thể tiếp tục nếu provider hỗ trợ và dữ liệu thực sự độc lập.

Sau khi writer hoàn tất, đóng hoặc release lock, các tiến trình chờ có thể tiếp tục. Không dựa vào thứ tự thức dậy nếu nghiệp vụ yêu cầu FIFO; `FileLock` không cung cấp một hàng đợi công bằng portable.

## 6. Shared lock có thể bị chuyển thành exclusive

Không phải hệ điều hành hoặc filesystem nào cũng hỗ trợ shared lock. Theo hợp đồng Java, nếu hệ thống không hỗ trợ shared locks, yêu cầu shared có thể tự động được chuyển thành exclusive lock.

Vì vậy, sau khi xin khóa, hãy kiểm tra:

```java
if (lock.isShared()) {
    // Đang giữ shared lock thực sự.
} else {
    // Yêu cầu shared đã được chuyển thành exclusive,
    // hoặc caller đã xin exclusive ngay từ đầu.
}
```

Trong ví dụ reader, nếu shared bị chuyển thành exclusive thì tính đúng đắn vẫn được bảo vệ: reader có quyền loại trừ writer và các reader khác trong thời gian giữ khóa. Đổi lại, các reader có thể bị tuần tự hóa, làm giảm throughput.

Nếu ứng dụng bắt buộc phải có nhiều reader đồng thời vì yêu cầu hiệu năng, có thể từ chối khởi động khi `isShared()` trả `false`, hoặc chọn một cơ chế khác như immutable snapshot generation. Nếu chỉ cần correctness, có thể chấp nhận exclusive lock được chuyển đổi và theo dõi tác động hiệu năng.

Không suy đoán khả năng hỗ trợ shared lock chỉ từ tên hệ điều hành. Kết quả phụ thuộc filesystem, mount option, provider và môi trường triển khai thực tế.

## 7. FileLock là khóa liên tiến trình, không thay thế mutex trong JVM

`FileLock` được quản lý ở phạm vi JVM và hệ điều hành, nhưng không phải cơ chế thích hợp để điều phối các thread trong cùng JVM. Những thread cùng tiến trình nên dùng `synchronized` hoặc `ReentrantLock` trước khi xin `FileLock`.

Một yêu cầu khóa chồng lấn khác trong cùng JVM có thể ném `OverlappingFileLockException` thay vì chờ thread đang giữ khóa nhả ra. Điều này có thể xảy ra khi hai channel khác nhau trong cùng JVM cùng xin khóa trên cùng file và vùng chồng lấn.

Mẫu phối hợp thường dùng:

1. Lấy khóa trong JVM theo resource ID hoặc lock path.
2. Mở stable lock file và xin shared/exclusive `FileLock`.
3. Đọc hoặc cập nhật dữ liệu theo giao thức.
4. Release `FileLock` và đóng channel.
5. Nhả khóa trong JVM.

Mọi đường code trong cùng JVM phải dùng chung lock registry/stripe cho cùng resource. Không tạo một `ReentrantLock` riêng trong mỗi repository instance rồi kỳ vọng `FileLock` tự giải quyết mọi race giữa thread.

### 7.1. Thứ tự khóa nhất quán

Nếu một thao tác cần khóa nhiều tài nguyên, mọi process và thread phải lấy chúng theo cùng một thứ tự. Ví dụ sắp xếp storage ID theo thứ tự từ điển trước khi lấy khóa JVM và FileLock. Tránh một luồng lấy JVM lock A rồi file lock B, trong khi luồng khác lấy file lock B rồi JVM lock A.

## 8. Dùng tryLock khi không muốn chờ vô hạn

`FileChannel.tryLock` thử lấy khóa và trả về `null` nếu một chương trình khác đang giữ khóa xung đột. Ví dụ:

```java
FileLock acquired = lockChannel.tryLock(
        0L,
        Long.MAX_VALUE,
        true);

if (acquired == null) {
    return ReadResult.busy();
}

try (FileLock lock = acquired) {
    return readProtectedData();
}
```

Đoạn mã trên giả định `lockChannel` vẫn mở trong toàn bộ thời gian giữ `FileLock`. Khi kết thúc, đóng channel trong try-with-resources bên ngoài.

### 8.1. Phân biệt null với OverlappingFileLockException

- `null`: có khóa xung đột do một chương trình khác đang giữ; caller có thể trả busy hoặc thử lại.
- `OverlappingFileLockException`: vùng khóa chồng lấn đã được giữ hoặc đang được yêu cầu bởi một thread khác trong cùng JVM. Đây thường là dấu hiệu thiếu phối hợp khóa trong tiến trình.
- `IOException`: lỗi I/O hoặc lỗi provider; không được diễn giải đơn giản là tài nguyên đang bận.

Không bắt tất cả exception rồi trả `busy`, vì làm vậy che giấu lỗi quyền, filesystem, channel hoặc lỗi cấu hình.

### 8.2. FileLock không có API timeout trực tiếp

`lock()` chờ cho đến khi lấy được khóa hoặc xảy ra lỗi. `tryLock()` không chờ. Nếu cần timeout, ứng dụng có thể lặp `tryLock()` với deadline và backoff có giới hạn, đồng thời xử lý interrupt. Không dùng vòng lặp bận liên tục vì có thể tiêu thụ CPU và gây tranh chấp.

Khi dùng `lock()` theo cách blocking, cần lưu ý thao tác khóa trên channel có thể bị interrupt; trong trường hợp đó channel có thể bị đóng và thao tác ném `ClosedByInterruptException`. Hãy xác định rõ hành vi hủy request và vòng đời channel.

## 9. Không nâng cấp shared lock lên exclusive một cách trực tiếp

`FileLock` không cung cấp thao tác chuyển đổi nguyên tử từ shared sang exclusive. Một quy trình kiểu “đang đọc bằng shared, phát hiện cần sửa, rồi xin thêm exclusive trên cùng vùng” có thể ném `OverlappingFileLockException` trong cùng JVM hoặc không thể lấy exclusive do chính shared lock đang giữ.

Muốn nâng cấp, ứng dụng thường phải:

1. Ghi lại version/sequence của dữ liệu đã đọc.
2. Release shared lock.
3. Xin exclusive lock.
4. Đọc lại trạng thái và version hiện tại.
5. Nếu version đã thay đổi, tính lại hoặc từ chối thao tác.
6. Chỉ ghi khi điều kiện nghiệp vụ vẫn đúng.

Giữa bước 2 và bước 3, process khác có thể cập nhật dữ liệu. Vì vậy, bắt buộc phải đọc lại và xác minh sau khi có exclusive lock. Không được dùng snapshot cũ chỉ vì đã từng đọc nó dưới shared lock.

### 9.1. Tránh deadlock khi nhiều reader cùng nâng cấp

Nếu hai reader cùng giữ shared lock rồi cùng chờ exclusive lock, cả hai có thể giữ tài nguyên mà bên kia cần để tiến lên. Thiết kế release-and-reacquire tránh việc giữ shared trong lúc chờ exclusive. Sau khi lấy exclusive, cả hai phải xác minh lại version để chỉ áp dụng một cập nhật hợp lệ.

### 9.2. Downgrade cũng có khoảng trống

Nếu cần chuyển từ exclusive sang shared, Java không có thao tác downgrade nguyên tử cho `FileLock`. Release exclusive rồi xin shared tạo ra một khoảng thời gian process khác có thể lấy exclusive. Nếu dữ liệu cần được giữ ổn định đến khi hoàn tất đọc, hãy thực hiện phần đọc cần thiết trước khi release exclusive, hoặc dùng generation bất biến để reader có thể tiếp tục đọc phiên bản đã công bố.

## 10. Chọn phạm vi khóa: toàn file hay từng vùng?

| Mô hình | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Khóa toàn file | Dễ hiểu, bảo vệ header, record và metadata chung cùng lúc. | Reader/writer không liên quan vẫn chặn nhau. |
| Khóa từng record | Tăng song song khi record độc lập. | Phải tính offset chính xác; cập nhật index/header có thể cần lock khác. |
| Khóa theo partition | Cân bằng giữa đơn giản và song song. | Giao dịch chéo partition cần nhiều khóa và thứ tự cố định. |
| Một lock file cho mỗi đối tượng | Dễ phối hợp mọi thao tác trên đối tượng. | Số lượng lock file có thể lớn; cần naming và cleanup ổn định. |

Khi chọn region lock, cần xem xét các trường hợp:

- Header chứa sequence hoặc checksum tổng có thể bị nhiều record cùng cập nhật.
- Index dùng chung cần được khóa cùng lúc hoặc cập nhật qua generation riêng.
- Hai record logic có thể nằm trong cùng vùng khóa do alignment hoặc layout.
- Tất cả process phải dùng cùng offset, size và quy tắc byte order/layout.
- Filesystem có thể áp dụng khóa theo granularity riêng; không dựa vào việc khóa hai byte range nhỏ sẽ luôn hoạt động độc lập trên mọi nền tảng.

Nếu không có yêu cầu throughput cụ thể, khóa toàn bộ một stable lock file thường là lựa chọn dễ kiểm chứng nhất.

## 11. Dùng lock file ổn định khi data file được thay thế

Một chi tiết quan trọng: khóa được gắn với file object/region mà channel đã mở, không đơn giản gắn với chuỗi đường dẫn. Nếu process A khóa trực tiếp `snapshot.dat`, sau đó thay file này bằng atomic rename, một process B có thể mở đường dẫn `snapshot.dat` mới và làm việc với file object mới. Khóa A giữ trên object cũ không nhất thiết bảo vệ file mới.

Với snapshot được thay thế theo generation hoặc atomic move, nên dùng một lock file riêng có tên ổn định:

```text
store/
  account-42.snapshot
  account-42.lock
```

Reader và writer đều khóa `account-42.lock`; writer có thể thay `account-42.snapshot` trong khi giữ exclusive lock. Không xóa hoặc tạo lại lock file khi ứng dụng đang chạy, vì hai process có thể khóa hai file object khác nhau dưới cùng một tên theo thời gian.

File `.lock` có thể vẫn tồn tại sau khi process kết thúc. Điều đó bình thường: trạng thái khóa được giải phóng khi `FileLock.release()`, channel đóng hoặc JVM kết thúc; sự tồn tại của pathname không có nghĩa là đang có khóa.

## 12. Shared/exclusive lock không thay thế atomicity và durability

Khóa ngăn các tiến trình tuân thủ giao thức cùng truy cập vùng dữ liệu xung đột. Nó không tự làm cho thao tác ghi nguyên tử và không bảo đảm byte đã bền vững sau mất điện.

| Cơ chế | Bảo vệ điều gì? | Không bảo vệ điều gì? |
|---|---|---|
| Shared/exclusive FileLock | Phối hợp truy cập giữa các process tuân thủ cùng lock protocol. | Writer không tuân thủ, corruption, partial write, durability. |
| `FileChannel.force(true)` | Yêu cầu đồng bộ nội dung và metadata của file theo hợp đồng provider. | Transaction nhiều file, lock, checksum, atomic rename. |
| `ATOMIC_MOVE` | Tính nguyên tử của thao tác move theo provider. | Đồng bộ dữ liệu/metadata qua mất điện, giao dịch nhiều file. |
| Checksum và version | Phát hiện byte sai hoặc format không tương thích. | Ngăn hai writer ghi đè nhau. |

Một quy trình writer điển hình là lấy exclusive lock, đọc trạng thái hiện hành, ghi generation/tệp tạm, force, publish theo giao thức và chỉ nhả khóa sau khi trạng thái commit đã được xác định. Reader lấy shared lock rồi đọc đúng generation đã công bố.

Nếu lỗi xảy ra sau khi dữ liệu đã được publish nhưng trước khi xác nhận durability, store cần được đánh dấu outcome chưa rõ và recovery trước khi nhận writer tiếp theo. Không xem việc giữ exclusive lock là bằng chứng commit đã bền vững.

## 13. Các giới hạn phụ thuộc nền tảng

File locking có một số giới hạn cần kiểm tra trên môi trường triển khai:

- Shared lock có thể không được hỗ trợ và bị chuyển thành exclusive.
- File locking thường mang tính advisory trên nhiều hệ thống; process không tham gia giao thức có thể vẫn ghi dữ liệu.
- Network filesystem, container volume, SMB/NFS và provider tùy chỉnh có thể có semantics khác filesystem cục bộ.
- Một số hệ thống quản lý lock theo process thay vì từng thread/channel như lập trình viên thường kỳ vọng.
- Lock file bị xóa, thay thế hoặc truy cập qua alias/symlink có thể làm các process không còn khóa cùng file object.
- Quyền truy cập file, channel mode và trạng thái mount có thể làm thao tác xin khóa thất bại.

Không suy luận tính đúng đắn chỉ từ một test chạy trên máy phát triển. Hãy kiểm thử trên đúng hệ điều hành, filesystem, mount options, container/runtime và JDK sẽ được dùng ở production.

## 14. Kiểm thử shared và exclusive lock

Các kiểm thử cần chứng minh cả chế độ khóa lẫn giao thức ứng dụng:

| Tình huống | Kết quả cần xác minh |
|---|---|
| Process A giữ shared lock, process B xin shared lock cùng vùng | Cả hai có thể giữ đồng thời nếu provider hỗ trợ shared. |
| Process A giữ shared lock, process B xin exclusive lock | B không lấy được cho đến khi A release. |
| Process A giữ exclusive lock, process B xin shared lock | B không lấy được cho đến khi A release. |
| Process A giữ exclusive lock, process B xin exclusive lock | B chờ hoặc `tryLock` trả `null`. |
| Shared request trên provider không hỗ trợ | `isShared()` cho biết lock thực tế đã chuyển thành exclusive. |
| Hai thread cùng JVM xin vùng chồng lấn qua channel khác nhau | Ứng dụng phối hợp bằng JVM lock; kiểm tra xử lý `OverlappingFileLockException`. |
| Hai vùng không chồng lấn | Chỉ coi là song song nếu provider thực sự hỗ trợ và dữ liệu độc lập. |
| Process bị kill khi đang giữ khóa | Khóa được hệ điều hành giải phóng; lock file có thể vẫn còn. |
| Data file được atomic replace trong lúc dùng lock file riêng | Reader/writer vẫn phối hợp trên stable lock path. |
| Một writer bỏ qua lock protocol | Test chứng minh FileLock không thể bảo vệ trước writer không tuân thủ. |

Nên dùng hai tiến trình độc lập để kiểm thử interprocess locking; hai thread trong cùng JVM không đủ để chứng minh khóa giữa process hoạt động. Dùng barrier/latch hoặc file tín hiệu để điều khiển thời điểm lấy và nhả khóa, tránh dựa vào `Thread.sleep` để tạo race.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ shared lock cho phép writer ghi | Shared lock chỉ cho phép nhiều shared owner; exclusive writer phải chờ. | Writer xin exclusive lock trên cùng vùng. |
| Reader không giữ lock trong suốt lúc đọc | Writer có thể cập nhật giữa chừng. | Giữ shared lock đến khi đọc xong. |
| Xin shared trên channel chỉ có WRITE | Có thể ném `NonReadableChannelException`. | Mở channel có READ. |
| Nghĩ mọi provider đều hỗ trợ shared | Request có thể thành exclusive. | Kiểm tra `isShared()` và đo tác động hiệu năng. |
| Coi `FileLock` là mutex thread | Có thể gặp `OverlappingFileLockException`. | Kết hợp `synchronized`/`ReentrantLock` trong JVM. |
| Nâng cấp shared bằng cách xin thêm exclusive | Xung đột với khóa đang giữ hoặc deadlock. | Release, xin exclusive, đọc lại và kiểm tra version. |
| Khóa trực tiếp data file rồi atomic replace pathname | Khóa có thể gắn với file object cũ. | Khóa một lock file ổn định riêng. |
| Xóa lock file sau khi release | Process khác có thể khóa một file object mới. | Giữ lock file ổn định, không xóa khi vận hành. |
| Dùng lock range không thống nhất | Các process có thể không xung đột trên cùng dữ liệu logic. | Chuẩn hóa vị trí và kích thước vùng khóa. |
| Coi lock là durability | Dữ liệu vẫn có thể bị ghi dở hoặc mất sau crash. | Kết hợp force, commit protocol, checksum và recovery. |

## 16. Checklist chọn shared hay exclusive

- [ ] Reader chỉ đọc và giữ shared lock suốt thời gian truy cập dữ liệu.
- [ ] Writer lấy exclusive lock trước khi đọc-sửa-ghi.
- [ ] Reader và writer dùng cùng lock path và cùng vùng byte.
- [ ] Shared request được kiểm tra bằng `FileLock.isShared()`.
- [ ] Channel có `READ` khi xin shared và `WRITE` khi xin exclusive.
- [ ] `FileLock` được release hoặc channel được đóng bằng try-with-resources.
- [ ] `OverlappingFileLockException` được phân biệt với trạng thái busy từ process khác.
- [ ] Thread trong JVM được phối hợp bằng `synchronized` hoặc `ReentrantLock`.
- [ ] Không nâng cấp shared sang exclusive khi vẫn giữ shared lock.
- [ ] Sau khi reacquire exclusive, dữ liệu và version được đọc lại.
- [ ] Dùng stable lock file riêng nếu data file có thể được atomic replace.
- [ ] Không xóa/recreate lock file khi các process có thể đang hoạt động.
- [ ] Đã kiểm thử trên đúng provider và filesystem production.
- [ ] Lock được kết hợp với atomic publish, force, checksum và recovery theo yêu cầu.

## Kết luận

Shared lock cho phép nhiều reader cùng bảo vệ một vùng dữ liệu và buộc writer xin exclusive lock phải chờ. Exclusive lock tuần tự hóa mọi truy cập xung đột trên vùng đó, phù hợp với read-modify-write và cập nhật metadata. Java cho phép xin hai chế độ qua `FileChannel`, nhưng provider có thể chuyển shared request thành exclusive; hãy kiểm tra `FileLock.isShared()` và kiểm thử trên filesystem thực tế.

Trong ứng dụng lưu trữ bền vững, mọi process phải dùng cùng lock path, cùng vùng khóa và cùng thứ tự giao thức. Thread trong một JVM vẫn cần mutex riêng; lock file phải ổn định, nhất là khi data file được thay thế bằng rename. Cuối cùng, FileLock chỉ phối hợp truy cập, không thay thế atomic write, `force`, checksum hay recovery. Khi các cơ chế này được dùng đúng phạm vi, nhiều reader có thể hoạt động đồng thời trong khi writer vẫn cập nhật dữ liệu theo một quy trình có thể kiểm soát.
