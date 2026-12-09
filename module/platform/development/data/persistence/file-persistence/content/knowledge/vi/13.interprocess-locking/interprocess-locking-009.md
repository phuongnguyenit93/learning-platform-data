# Thiết kế tệp khóa và giới hạn của khóa dựa trên sự tồn tại

Một cách đơn giản để phối hợp nhiều tiến trình là tạo một tệp khóa trước khi truy cập dữ liệu. Tiến trình đầu tiên tạo được tệp sẽ được xem là chủ sở hữu; các tiến trình khác thấy tệp đã tồn tại thì không tiếp tục thao tác. Java NIO cung cấp `Files.createFile` và tùy chọn `CREATE_NEW` để thực hiện kiểm tra-tạo tệp theo một thao tác nguyên tử theo hợp đồng của provider.

Tuy nhiên, **sự tồn tại của tệp chỉ cho biết có một dấu khóa trên filesystem**. Nó không chứng minh tiến trình sở hữu vẫn còn sống, khóa chưa hết hạn hay dữ liệu đã được commit. Nếu tiến trình chết mà không xóa tệp, khóa tồn tại mãi. Nếu một tiến trình khác tự ý xóa khóa cũ trong khi chủ sở hữu vẫn đang chạy, hai tiến trình có thể cùng nghĩ mình sở hữu tài nguyên.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi, tổ chức thư mục, ghi nguyên tử, khóa liên tiến trình, kiểm soát toàn vẹn và phục hồi sự cố. Các ví dụ dùng Java 11 trở lên. Nội dung phân biệt khóa dựa trên sự tồn tại với khóa hệ điều hành qua `FileLock`, đồng thời trình bày cách dùng metadata, lease và fencing token để kiểm soát các giới hạn của lock file.

## Mục tiêu

Sau bài học, bạn có thể:

- Dùng `Files.createFile` hoặc `CREATE_NEW` để giành quyền tạo lock marker.
- Hiểu vì sao thao tác kiểm tra rồi tạo bằng hai bước riêng gây race condition.
- Thiết kế tên lock file ổn định và metadata nhận diện chủ sở hữu.
- Phân biệt lock marker, owner metadata, lease và khóa thực sự.
- Nhận diện stale lock sau process crash và tránh xóa khóa đang được sử dụng.
- Hiểu giới hạn của PID, timestamp, heartbeat và lease trên filesystem chia sẻ.
- Dùng `FileLock` trên lock file ổn định để tự động giải phóng khóa khi channel/process kết thúc.
- Kết hợp marker với `FileLock`, fencing token và recovery theo một giao thức rõ ràng.
- Kiểm thử nhiều process, crash, retry và tình huống khóa bị bỏ lại.

## 1. Lock file dựa trên sự tồn tại hoạt động như thế nào?

Giả sử ứng dụng cần độc quyền cập nhật kho dữ liệu `data/store.bin`. Một quy ước đơn giản là dùng `locks/store.lock` làm dấu hiệu tài nguyên đang bận:

```text
locks/
  store.lock       <- tồn tại: một chủ sở hữu đang giữ khóa

data/
  store.bin        <- dữ liệu được bảo vệ
```

Quy trình cơ bản:

1. Tạo `store.lock` bằng thao tác tạo mới chỉ thành công nếu tên chưa tồn tại.
2. Nếu tạo thành công, tiến trình trở thành chủ sở hữu theo giao thức.
3. Nếu nhận `FileAlreadyExistsException`, tiến trình khác đang giữ dấu khóa; caller chờ, retry hoặc báo bận.
4. Chủ sở hữu thực hiện thao tác được bảo vệ.
5. Chủ sở hữu xóa lock file khi kết thúc.

Điểm quan trọng là bước 1 phải là một thao tác nguyên tử. Không dùng mẫu `Files.exists(path)` rồi mới `Files.createFile(path)`, vì hai tiến trình có thể cùng thấy tệp chưa tồn tại trước khi một trong hai tạo nó.

## 2. Tạo lock file bằng thao tác nguyên tử

`Files.createFile(path)` tạo một tệp mới và thất bại nếu đường dẫn đã tồn tại. Theo hợp đồng NIO.2, việc kiểm tra tên và tạo tệp được thực hiện nguyên tử đối với các thao tác filesystem có thể ảnh hưởng đến tệp đó. Tiến trình giành được thao tác tạo đầu tiên là tiến trình thắng cuộc.

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

boolean tryCreateLock(Path lockPath) throws IOException {
    try {
        Files.createFile(lockPath);
        return true;
    } catch (FileAlreadyExistsException busy) {
        return false;
    }
}
```

Tạo thư mục cha trước khi gọi phương thức:

```java
Path lockPath = dataRoot.resolve("locks/store.lock");
Files.createDirectories(lockPath.getParent());

if (!tryCreateLock(lockPath)) {
    throw new IllegalStateException("Store is currently locked");
}
```

Đoạn mã trên chỉ minh họa việc giành dấu khóa. Nó chưa ghi metadata, chưa thực hiện thao tác nghiệp vụ và chưa giải phóng lock file. Trong ứng dụng thực tế, mọi tiến trình phải dùng đúng cùng một đường dẫn và cùng một giao thức.

### Vì sao không dùng `exists()` rồi `createFile()`?

Mẫu sau không an toàn:

```java
if (!Files.exists(lockPath)) {
    Files.createFile(lockPath);
}
```

Hai tiến trình có thể cùng thực hiện `exists()` và cùng nhận `false`. Sau đó một tiến trình tạo được tệp, tiến trình còn lại nhận lỗi. Lỗi cuối cùng có thể được xử lý, nhưng kiểm tra trước đó không giúp quyết định quyền sở hữu. Dùng trực tiếp `createFile()` và bắt `FileAlreadyExistsException` để thao tác kiểm tra-tạo nằm trong một bước.

Tương tự, `Files.newByteChannel(path, CREATE_NEW, WRITE)` có thể dùng để tạo mới và mở tệp trong một thao tác. `CREATE_NEW` yêu cầu thất bại nếu tệp đã tồn tại.

## 3. Chọn tên và vị trí lock file

Lock file cần có tên ổn định, xác định cùng một tài nguyên trên mọi tiến trình. Không tạo tên ngẫu nhiên riêng cho mỗi lần gọi, vì các tiến trình sẽ khóa các tên khác nhau và không phối hợp.

Ví dụ:

```text
locks/
  store.lock
  tenant-7f3a.lock
  customer-550e8400-e29b-41d4-a716-446655440000.lock
```

Quy tắc đặt tên nên có các thuộc tính:

- Được tính từ logical ID ổn định như UUID hoặc ID nội bộ.
- Không dùng tên hiển thị, email hoặc chuỗi tùy ý do request cung cấp.
- Có quy ước chữ hoa/thường và encoding nhất quán.
- Được lưu trong thư mục có quyền ghi hạn chế.
- Không bị di chuyển hoặc thay thế trong lúc tiến trình đang phối hợp.
- Không trùng với tên tệp dữ liệu hoặc tệp tạm.

Nếu ID có thể chứa ký tự đặc biệt, có thể mã hóa hoặc băm bằng thuật toán ổn định để tạo tên. Không dùng `Object.hashCode()` làm tên khóa bền vững vì nó không phải hợp đồng định danh lưu trữ lâu dài.

Với một kho dữ liệu có nhiều tệp liên quan, một lock file cấp kho thường đơn giản hơn việc khóa từng data file. Điều này đặc biệt hữu ích khi writer thay thế data file bằng atomic move: lock file riêng vẫn là một đối tượng ổn định trong suốt quá trình thay thế.

## 4. Ghi metadata nhận diện chủ sở hữu

Một lock file rỗng chỉ cho biết tên khóa đã được tạo. Để hỗ trợ vận hành, tiến trình có thể ghi metadata vào file sau khi giành quyền tạo:

```text
protocolVersion=1
ownerToken=7a0b3c1e-...
pid=18420
processStartedAt=2026-12-09T03:00:00Z
hostId=node-a
acquiredAt=2026-12-09T03:12:45Z
resource=store
```

Metadata hữu ích để:

- Biết tiến trình nào đã tạo marker.
- Liên hệ log ứng dụng với lock đang tồn tại.
- Phát hiện lock file cũ có thể cần điều tra.
- Hỗ trợ công cụ vận hành hiển thị tuổi khóa và resource.

Metadata **không phải bằng chứng chắc chắn chủ sở hữu vẫn đang giữ khóa**. PID có thể được tái sử dụng, hostname có thể thay đổi, máy có thể đã reboot, đồng hồ có thể lệch và file có thể chỉ được ghi một phần trước crash.

Ví dụ ghi metadata sau khi tạo marker:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.UUID;

String writeOwnerMetadata(Path lockPath, String resourceId)
        throws IOException {
    String token = UUID.randomUUID().toString();
    String metadata = "protocolVersion=1\n"
            + "ownerToken=" + token + "\n"
            + "pid=" + ProcessHandle.current().pid() + "\n"
            + "acquiredAt=" + Instant.now() + "\n"
            + "resource=" + resourceId + "\n";

    Files.writeString(lockPath, metadata, StandardCharsets.UTF_8,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING);
    return token;
}
```

Hàm này chỉ được gọi bởi tiến trình đã tạo thành công lock file. Trong cửa sổ từ lúc `createFile` thành công đến lúc metadata được ghi xong, tiến trình khác có thể nhìn thấy một file rỗng hoặc file có metadata chưa hoàn chỉnh. Các contender phải coi sự tồn tại của file là đang bận; không được coi metadata thiếu là dấu hiệu tự động cho phép chiếm khóa.

Không đưa secret, access token hoặc dữ liệu nhạy cảm vào metadata. Lock file có thể được đọc bởi người dùng hoặc tiến trình có quyền đọc thư mục.

## 5. Thực hiện và giải phóng khóa dựa trên sự tồn tại

Ví dụ dưới đây cho thấy lifecycle cơ bản: tạo marker, ghi metadata, thực hiện thao tác và xóa marker trong `finally`.

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;

boolean runWithExistenceLock(Path lockPath, String resourceId)
        throws IOException {
    Files.createDirectories(lockPath.toAbsolutePath().getParent());

    try {
        Files.createFile(lockPath);
    } catch (FileAlreadyExistsException busy) {
        return false;
    }

    Throwable primary = null;
    try {
        String token = UUID.randomUUID().toString();
        String metadata = "ownerToken=" + token + "\n"
                + "pid=" + ProcessHandle.current().pid() + "\n"
                + "acquiredAt=" + Instant.now() + "\n"
                + "resource=" + resourceId + "\n";
        Files.writeString(lockPath, metadata, StandardCharsets.UTF_8,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING);

        performProtectedOperation();
        return true;
    } catch (IOException | RuntimeException | Error failure) {
        primary = failure;
        throw failure;
    } finally {
        try {
            Files.delete(lockPath);
        } catch (IOException | RuntimeException cleanupFailure) {
            if (primary != null) {
                primary.addSuppressed(cleanupFailure);
            } else {
                throw cleanupFailure;
            }
        }
    }
}
```

`performProtectedOperation()` đại diện cho thao tác đọc-sửa-ghi của ứng dụng. Ví dụ giả định mọi tiến trình tuân thủ quy tắc: chỉ chủ sở hữu được xóa marker và không tiến trình nào tự ý reclaim marker khi chưa chứng minh chủ sở hữu cũ đã dừng.

Nếu thao tác nghiệp vụ thành công nhưng xóa lock file thất bại, phương thức ném lỗi cleanup dù dữ liệu có thể đã được cập nhật. Caller không nên retry mù quáng; hãy dùng operation ID hoặc kiểm tra trạng thái commit để xác định thao tác đã hoàn tất chưa. Nếu thao tác nghiệp vụ đã thất bại và cleanup cũng lỗi, cleanup exception được gắn vào `getSuppressed()` để không che lỗi chính.

### Giới hạn của ví dụ

Đây là khóa dựa trên sự tồn tại thuần túy. Nếu tiến trình bị kill hoặc máy mất điện trước khi chạy `finally`, lock file còn lại. Ví dụ không có cơ chế tự phát hiện stale lock và không nên bổ sung thao tác xóa tự động chỉ dựa trên PID hoặc tuổi file.

Ngoài ra, nếu một tác nhân bên ngoài xóa marker khi chủ sở hữu vẫn đang chạy, tiến trình thứ hai có thể tạo marker mới. Cả hai cùng tin mình sở hữu tài nguyên. Quyền ghi vào thư mục lock phải được giới hạn và mọi công cụ cleanup phải tuân theo giao thức.

## 6. Tệp tồn tại không đồng nghĩa khóa còn hiệu lực

Khóa dựa trên sự tồn tại có một trạng thái không thể phân biệt chỉ bằng `Files.exists()`:

| Trạng thái thực tế | Lock file | Chủ sở hữu cũ còn chạy? | Ý nghĩa |
|---|---|---:|---|
| Khóa đang được giữ bình thường | Có | Có | Tiến trình khác phải chờ. |
| Process crash trước cleanup | Có | Không | Stale lock; không tự biến mất. |
| Máy mất điện | Có thể có hoặc không | Không | Trạng thái sau reboot phụ thuộc durability của entry thư mục. |
| Metadata ghi dở | Có | Có thể có hoặc không | Không đủ thông tin để xác định quyền sở hữu. |
| Marker bị xóa nhầm | Không | Có thể có | Một tiến trình khác có thể chiếm khóa trong khi chủ cũ vẫn làm việc. |
| Marker bị thay thế | Có | Có thể có | Chủ cũ và chủ mới có thể cùng hoạt động nếu giao thức không ngăn việc thay thế. |

Sự tồn tại chỉ là một bit trạng thái. Nó không có cơ chế tự giải phóng khi process chết, không lưu quan hệ với vòng đời process và không ngăn một tiến trình cũ tiếp tục ghi sau khi bị coi là stale.

## 7. Stale lock và vì sao không nên xóa theo tuổi file

Một cách xử lý thường thấy là xóa lock file nếu `lastModifiedTime` cũ hơn một ngưỡng. Cách này có thể xóa nhầm khóa hợp lệ:

- Chủ sở hữu đang thực hiện một thao tác I/O rất lâu.
- Tiến trình bị pause do debugger, stop-the-world GC hoặc máy quá tải.
- Heartbeat không cập nhật được vì filesystem tạm thời mất kết nối.
- Đồng hồ giữa các máy lệch nhau.
- Timestamp của filesystem có độ phân giải thấp hoặc cập nhật trễ.
- Một thao tác hợp lệ không ghi lại lock file trong thời gian dài.

Ví dụ: tiến trình A tạo marker và bắt đầu ghi một tệp lớn. A bị pause vài phút. Tiến trình B thấy marker cũ, xóa nó rồi tạo marker mới. A tiếp tục chạy và vẫn nghĩ mình giữ khóa. B cũng bắt đầu cập nhật. Cả hai có thể ghi đè dữ liệu của nhau.

Do đó, **tuổi file là tín hiệu điều tra, không phải bằng chứng quyền sở hữu đã kết thúc**. Không dùng một ngưỡng timestamp đơn giản để tự động xóa lock trong hệ thống yêu cầu tính đúng đắn.

## 8. PID, hostname và owner token có giới hạn gì?

Metadata thường ghi PID và hostname, nhưng cần hiểu giới hạn:

- PID chỉ có ý nghĩa trong một host và một PID namespace.
- PID có thể được tái sử dụng sau khi process kết thúc.
- Một container có thể có PID `1` riêng trong namespace khác.
- Hostname có thể thay đổi hoặc trùng; tên máy không phải định danh phần cứng bất biến.
- Trên filesystem chia sẻ, tiến trình kiểm tra lock có thể chạy ở host khác và không thể kiểm tra PID của host sở hữu.
- Owner token UUID giúp phân biệt lần tạo marker, nhưng không chứng minh process giữ token còn sống.

Có thể ghi `ProcessHandle.Info.startInstant()` hoặc một boot ID do nền tảng cung cấp để hỗ trợ chẩn đoán PID reuse/reboot. Tuy nhiên, các trường này vẫn là metadata quan sát; chúng không tạo một thao tác compare-and-delete nguyên tử trên lock file.

Không cho phép một tiến trình chỉ vì “không tìm thấy PID” mà xóa marker trên filesystem chia sẻ. Nó có thể đang kiểm tra nhầm host hoặc namespace.

## 9. Lease và heartbeat

Một lease gắn thời hạn cho quyền sở hữu. Chủ sở hữu phải gia hạn trước khi lease hết hạn; contender có thể xem lease hết hạn là ứng viên stale.

Metadata lease có thể gồm:

```text
ownerToken=...
leaseGeneration=42
leaseUntil=2026-12-09T03:20:00Z
heartbeatAt=2026-12-09T03:19:30Z
```

Một giao thức lease cần xác định:

- Nguồn thời gian đáng tin cậy và giới hạn clock skew.
- Chu kỳ heartbeat và khoảng gia hạn.
- Thời gian grace khi storage/network chậm.
- Hành vi khi không gia hạn được.
- Cách contender giành lease mới mà không có hai owner đồng thời.
- Cách ngăn owner cũ tiếp tục ghi sau khi lease hết hạn.

Chỉ ghi timestamp mới vào lock file chưa đủ. Hai contender có thể cùng đọc lease hết hạn rồi cùng cố takeover. Việc cập nhật lease cần một primitive phối hợp nguyên tử như FileLock trên tệp ổn định, compare-and-swap từ coordinator, hoặc một giao thức có fencing token.

### Heartbeat không chứng minh process còn khỏe

Heartbeat có thể ngừng vì thread bị deadlock, JVM bị pause, máy bị suspend hoặc filesystem không truy cập được. Một process vẫn còn sống có thể bỏ lỡ deadline. Ngược lại, một process đã chết có thể để lại heartbeat rất mới.

Lease chỉ an toàn khi có cách thu hồi quyền của owner cũ. Nếu owner cũ tiếp tục chạy sau khi contender mới lấy lease, cần fencing để storage từ chối các thao tác của generation cũ.

## 10. Fencing token ngăn owner cũ ghi tiếp

Fencing token là một số generation tăng đơn điệu mỗi lần quyền sở hữu được cấp lại. Ví dụ:

```text
Owner A nhận token 41
Lease A hết hạn
Owner B nhận token 42
Owner A chạy tiếp với token 41
Storage từ chối thao tác của token 41 vì generation hiện hành là 42
```

Token chỉ hữu ích nếu nơi lưu dữ liệu thực sự kiểm tra và từ chối token cũ. Ghi token vào metadata của lock file nhưng không kiểm tra nó tại điểm commit không tạo fencing.

Với kho file đơn giản, có thể giữ một generation counter trong metadata được bảo vệ bởi một khóa coordinator ổn định. Mỗi thao tác công bố cần kiểm tra generation hiện hành trong cùng giao thức khóa trước khi publish. Nếu một owner cũ có thể bỏ qua kiểm tra và ghi trực tiếp, fencing không có tác dụng.

Fencing đặc biệt quan trọng trong môi trường nhiều máy, nơi một node có thể bị partition khỏi coordinator nhưng vẫn truy cập được storage. Node cũ không được phép tiếp tục ghi chỉ vì nó chưa biết lease đã được cấp cho node mới.

## 11. So sánh khóa dựa trên tồn tại và FileLock

Java `FileLock` sử dụng cơ chế khóa do provider/hệ điều hành hỗ trợ. Khóa được gắn với channel và được giải phóng khi được `release()`, khi channel đóng hoặc khi process kết thúc theo semantics của nền tảng. Lock file có thể vẫn tồn tại trên đĩa; sự tồn tại của nó không có nghĩa khóa còn đang được giữ.

| Tiêu chí | Lock dựa trên tồn tại | `FileLock` trên lock file ổn định |
|---|---|---|
| Cách giành khóa | Tạo tên mới bằng `createFile`/`CREATE_NEW` | Yêu cầu khóa từ `FileChannel` |
| Tự giải phóng khi process chết | Không | Thường được OS/provider giải phóng khi channel/process kết thúc |
| Stale state | Marker còn lại sau crash | File vẫn còn nhưng khóa kernel được giải phóng; process mới có thể lấy khóa |
| Owner metadata | Có thể lưu trực tiếp trong marker | Có thể lưu metadata trong file khi đang giữ FileLock |
| Phối hợp thread trong cùng JVM | Không tự cung cấp; cần khóa JVM | Cần khóa JVM; vùng chồng lấn có thể ném `OverlappingFileLockException` |
| Phụ thuộc filesystem | Atomic create và namespace semantics | File locking semantics của provider/OS/server |
| Khả năng reclaim an toàn | Khó nếu chỉ dựa trên file tồn tại | Tự nhiên hơn khi lock được OS quản lý, nếu provider hỗ trợ đúng |
| Dùng phù hợp | Marker đơn giản, môi trường kiểm soát và recovery thủ công | Phối hợp tiến trình trên cùng storage khi FileLock được hỗ trợ |

Không xóa lock file dùng cho `FileLock` sau mỗi lần nhả khóa. Tệp đó là đối tượng ổn định để các process cùng khóa; chỉ trạng thái lock của OS thay đổi.

## 12. Dùng FileLock trên lock file ổn định

Một mô hình thường dễ phục hồi hơn là giữ một lock file tồn tại lâu dài và dùng `FileLock` để khóa nó:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateWithFileLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("Lock is not valid");
        }

        performProtectedOperation();
    }
}
```

Sau khi process crash, OS thường giải phóng FileLock nhưng không xóa file `lockPath`. Tiến trình tiếp theo mở cùng tệp và lấy khóa. Không cần đoán stale dựa trên timestamp của file.

Các giới hạn vẫn còn:

- FileLock thường là advisory; mọi tiến trình phải tuân thủ giao thức.
- Semantics trên NFS/SMB hoặc filesystem tùy biến phụ thuộc provider/server.
- Hai thread trong cùng JVM yêu cầu vùng chồng lấn có thể gặp `OverlappingFileLockException`; cần khóa JVM trước.
- Một channel đóng có thể ảnh hưởng các khóa khác trên cùng tệp tùy hệ điều hành; quản lý channel và lock theo một owner rõ ràng.
- FileLock không bảo vệ khỏi lỗi logic, partial write hoặc dữ liệu hỏng; vẫn cần checksum và recovery.

## 13. Kết hợp marker metadata với FileLock

Nếu vận hành cần biết process nào đang giữ kho, có thể kết hợp một lock file ổn định cho `FileLock` với một owner marker tạm thời:

```text
locks/
  store.guard       <- tồn tại lâu dài; FileLock được lấy trên file này
  store.owner       <- metadata của chủ sở hữu hiện tại; có thể stale sau crash
```

Quy trình:

1. Mở `store.guard` và lấy exclusive `FileLock`.
2. Trong khi giữ khóa, xóa `store.owner` còn sót từ lần chạy trước.
3. Tạo `store.owner` mới bằng `CREATE_NEW` và ghi token/PID/host/start time.
4. Thực hiện thao tác dữ liệu trong khi vẫn giữ `FileLock`.
5. Xóa `store.owner` trong `finally`.
6. Đóng `FileLock` và channel.

Nếu process crash, OS giải phóng FileLock. `store.owner` có thể còn lại, nhưng tiến trình tiếp theo chỉ xóa nó sau khi đã lấy được FileLock trên `store.guard`. Điều đó bảo đảm không có owner tuân thủ giao thức nào đang giữ khóa tại thời điểm dọn marker.

Ví dụ khung triển khai:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.UUID;

void updateWithOwnerMarker(Path guardPath, Path ownerPath)
        throws IOException {
    Files.createDirectories(guardPath.toAbsolutePath().getParent());

    try (FileChannel channel = FileChannel.open(
            guardPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        // Chỉ dọn marker cũ sau khi đã lấy guard lock.
        Files.deleteIfExists(ownerPath);

        String metadata = "ownerToken=" + UUID.randomUUID() + "\n"
                + "pid=" + ProcessHandle.current().pid() + "\n"
                + "acquiredAt=" + Instant.now() + "\n";
        Files.writeString(ownerPath, metadata, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);

        try {
            performProtectedOperation();
        } finally {
            Files.deleteIfExists(ownerPath);
        }
    }
}
```

Đây là khung minh họa; cần bổ sung xử lý suppressed exception nếu cả thao tác nghiệp vụ và cleanup marker cùng thất bại. Mọi tiến trình phải dùng cùng `guardPath` và không được thao tác dữ liệu khi chưa giữ FileLock. Không xóa `store.guard` sau mỗi lượt; chỉ `store.owner` là marker vòng đời ngắn.

Nếu `Files.writeString` tạo owner marker thất bại, thao tác dữ liệu không được bắt đầu. Nếu `performProtectedOperation()` thành công nhưng xóa marker thất bại, dữ liệu có thể đã commit dù method ném cleanup error; caller cần operation ID hoặc kiểm tra commit trước khi retry.

## 14. Vì sao không nên xóa stale marker chỉ bằng cách kiểm tra token?

Một cách tưởng như an toàn là đọc `ownerToken`, xác nhận token cũ rồi xóa file. Nhưng Java NIO không cung cấp thao tác “xóa tệp nếu nội dung vẫn bằng token X” theo kiểu compare-and-swap nguyên tử.

Có thể xảy ra race:

1. Tiến trình B đọc marker và thấy token của A.
2. Một quy trình khác xóa marker cũ và tiến trình C tạo marker mới.
3. B tiếp tục `Files.delete(lockPath)` và xóa marker của C.

Việc đọc token rồi xóa là hai thao tác riêng. Token giúp chẩn đoán chủ sở hữu, nhưng không tự tạo atomic conditional delete. Chỉ cho phép reclaim khi có một cơ chế phối hợp bên ngoài bảo đảm owner cũ không còn giữ quyền, ví dụ lấy được FileLock trên một guard file ổn định mà tất cả owner phải giữ suốt critical section.

## 15. Thư mục khóa cũng có thể dùng làm marker

Một số hệ thống dùng `Files.createDirectory(lockDirectory)` thay vì tạo file. Việc tạo thư mục mới cũng có thể dùng như thao tác chiếm tên; nếu thư mục đã tồn tại, contender biết tài nguyên đang bận.

```java
try {
    Files.createDirectory(lockDirectory);
    // Đã tạo được marker directory.
} catch (java.nio.file.FileAlreadyExistsException busy) {
    // Directory marker đã tồn tại.
}
```

Thư mục khóa tiện khi cần chứa owner metadata, heartbeat hoặc file chẩn đoán. Tuy nhiên, nó vẫn có cùng giới hạn cốt lõi:

- Process crash có thể để lại thư mục marker.
- `mtime` không chứng minh owner đã chết.
- Xóa thư mục trong lúc owner còn chạy có thể tạo hai chủ sở hữu.
- Việc tạo thư mục nguyên tử không tạo lease hoặc fencing.

Không nhầm việc tạo directory atomically với một distributed lock hoàn chỉnh.

## 16. Filesystem chia sẻ và nhiều host

Lock dựa trên tồn tại thường được dùng trên thư mục chia sẻ để nhiều máy cùng nhìn thấy một marker. Nhưng khi có nhiều host, các vấn đề khó hơn:

- PID chỉ có ý nghĩa trên host sở hữu.
- Đồng hồ các máy có thể lệch.
- Client có thể cache directory entry hoặc metadata.
- Network partition có thể làm một host không thấy heartbeat nhưng host khác vẫn chạy.
- Server có thể đã tạo marker nhưng client mất phản hồi; client không biết thao tác đã thành công hay chưa.
- Rename/delete/create có thể có semantics khác với filesystem cục bộ.

Không dùng lock file existence làm distributed lock duy nhất cho dữ liệu quan trọng nếu chưa có tài liệu và kiểm thử về cache/consistency của filesystem chia sẻ. Với nhiều host, ưu tiên coordinator có primitive lock/lease/fencing được định nghĩa rõ, hoặc một storage service có conditional update/transaction.

Nếu vẫn dùng filesystem chia sẻ, kiểm thử trên đúng protocol, server, mount option và tình huống reconnect/failover. Đặc biệt phải xác định cách xử lý kết quả mơ hồ khi client không nhận được phản hồi từ server.

## 17. Bảo mật thư mục khóa

Lock file ảnh hưởng đến khả năng truy cập dữ liệu. Nếu user không tin cậy có thể tạo, xóa hoặc thay thế marker, họ có thể gây denial of service hoặc phá vỡ phối hợp.

Các biện pháp nên có:

- Đặt lock file trong thư mục chỉ tài khoản dịch vụ và admin tin cậy được ghi.
- Không dùng tên lock từ input tùy ý; chuyển logical ID qua validation/encoding.
- Kiểm tra root và thành phần path theo chính sách; hạn chế symbolic link có thể bị thay thế.
- Không cho tiến trình không liên quan quyền xóa lock file.
- Không ghi secret hoặc nội dung nghiệp vụ nhạy cảm vào metadata.
- Ghi log sự kiện acquire, busy, release, stale marker và cleanup.
- Có quy trình vận hành được kiểm soát để xử lý lock bị bỏ lại.

`normalize()` không ngăn symbolic link trỏ ra ngoài root. Cần kiểm soát quyền ghi thư mục cha và không để tác nhân không tin cậy thay đổi cây thư mục trong lúc ứng dụng sử dụng.

## 18. Quy trình xử lý stale lock an toàn

Nếu hệ thống chỉ dùng marker tồn tại, quy trình an toàn nhất thường là không tự động reclaim. Khi marker tồn tại lâu bất thường:

1. Ghi nhận path, token, PID, host, thời điểm tạo và log operation gần nhất.
2. Xác định host sở hữu và PID namespace tương ứng.
3. Kiểm tra process start time/boot ID nếu có thể.
4. Xác nhận không có process đang thực hiện thao tác dữ liệu.
5. Dừng hoặc cô lập mọi writer có thể còn giữ quyền.
6. Sao lưu dữ liệu và kiểm tra trạng thái commit trước khi gỡ marker.
7. Ghi audit về người thực hiện, lý do và thời điểm cleanup.
8. Chỉ cho phép writer mới tiếp tục sau khi dữ liệu được xác minh.

Nếu không thể xác minh chủ sở hữu đã dừng, coi lock là đang bận và escalates cho người vận hành. Tự động xóa marker để tăng availability có thể phá vỡ integrity.

Với thiết kế dùng FileLock trên guard file ổn định, stale owner marker có thể được dọn sau khi tiến trình mới lấy được FileLock. Khi đó, cơ chế OS lock cung cấp bằng chứng phối hợp tốt hơn việc suy đoán từ timestamp.

## 19. Những lỗi thường gặp

### Dùng `exists()` rồi mới tạo

Đây là thao tác hai bước có race. Dùng `Files.createFile` hoặc `CREATE_NEW` và bắt `FileAlreadyExistsException`.

### Xem file rỗng là stale

Tiến trình có thể vừa tạo marker và chưa ghi xong metadata. File rỗng hoặc metadata lỗi phải được coi là trạng thái không xác định, không phải quyền tự do chiếm khóa.

### Xóa khóa theo tuổi file

Owner có thể đang pause hoặc thao tác lâu. Timestamp cũ không chứng minh process đã dừng.

### Chỉ kiểm tra PID

PID có thể tái sử dụng, bị cô lập trong namespace hoặc thuộc host khác. Kết hợp host/process start metadata chỉ giúp điều tra; không tạo conditional delete.

### Đọc owner token rồi xóa

Check và delete không nguyên tử. Một marker mới có thể được tạo giữa hai thao tác và bị xóa nhầm.

### Cho rằng lock file tự giải phóng khi process chết

Marker tồn tại theo namespace filesystem và thường vẫn còn sau crash. Chỉ FileLock/OS lock có vòng đời gắn với channel/process.

### Xóa lock file của FileLock sau khi nhả khóa

Các tiến trình có thể đang khóa các đối tượng file khác nhau cùng tên nếu file bị thay thế. Giữ guard file ổn định; chỉ release FileLock.

### Dùng existence lock trên filesystem mạng mà không kiểm thử

Cache và semantics của client/server có thể ảnh hưởng kết quả. Kiểm thử trên đúng storage backend hoặc dùng coordinator chuyên dụng.

### Báo lỗi rồi retry thao tác nghiệp vụ ngay

Lỗi khi xóa marker có thể xảy ra sau khi dữ liệu đã commit. Dùng operation ID/idempotency và kiểm tra trạng thái trước khi retry.

## 20. Kiểm thử lock file

Kiểm thử cần dùng nhiều process riêng biệt để mô phỏng đúng tranh chấp liên tiến trình. Dùng file marker, pipe hoặc socket để đồng bộ thời điểm thay vì chỉ dùng `Thread.sleep()`.

Các ca nên có:

1. Process A tạo lock file; process B thử tạo cùng tên và nhận `FileAlreadyExistsException`.
2. Hai process chạy đồng thời tại barrier; chỉ một process được tạo marker thành công.
3. Process A crash sau khi tạo marker nhưng trước khi ghi owner metadata; process B phải coi marker là bận/không xác định.
4. Process A crash trong critical section; xác minh marker còn lại và recovery không tự xóa khi chưa có bằng chứng.
5. Cleanup marker thất bại sau khi dữ liệu đã commit; xác minh caller không retry mù quáng.
6. Một tác nhân thử xóa marker khi owner đang chạy; xác minh quyền thư mục ngăn thao tác đó.
7. Hai contender cùng cố reclaim stale marker; xác minh guard lock hoặc coordinator chỉ cho một bên thực hiện.
8. PID được tái sử dụng hoặc host khác kiểm tra PID; xác minh metadata không được xem là bằng chứng duy nhất.
9. Owner bị pause lâu hơn lease; xác minh fencing ngăn owner cũ tiếp tục publish.
10. Process crash khi đang giữ FileLock; tiến trình khác có thể lấy khóa sau khi OS giải phóng.
11. Chạy trên filesystem mạng/volume mục tiêu và kiểm tra create, visibility, delete, reconnect và failover.

Không thử nghiệm xóa stale lock trên dữ liệu production. Dùng thư mục tạm và dữ liệu có thể tái tạo.

## 21. Quy trình lựa chọn

1. Xác định có bao nhiêu tiến trình và host cùng truy cập dữ liệu.
2. Xác định filesystem là local, network, container volume hay storage provider tùy biến.
3. Nếu cần marker đơn giản, dùng `createFile`/`CREATE_NEW`, không dùng `exists()` trước.
4. Đặt lock file ổn định theo logical resource ID và bảo vệ quyền thư mục.
5. Ghi owner metadata để chẩn đoán, nhưng không coi metadata là bằng chứng quyền sở hữu.
6. Quy định rõ release và stale-lock recovery; nếu không thể chứng minh owner đã dừng, không tự xóa.
7. Nếu cần tự giải phóng sau process crash, ưu tiên `FileLock` trên một guard file không bị xóa.
8. Nếu dùng lease, cần cơ chế phối hợp takeover và fencing token được storage kiểm tra.
9. Với nhiều host, đánh giá coordinator hoặc storage có conditional operation thay cho existence-only lock.
10. Kiểm thử nhiều process, crash, network partition, cleanup và trạng thái commit mơ hồ.

## Bài tập thực hành

Viết chương trình Java nhận một `Path lockPath`. Dùng `Files.createFile` để giành khóa; nếu file đã tồn tại thì trả trạng thái BUSY. Sau khi tạo thành công, ghi `ownerToken`, PID và thời điểm tạo vào metadata, thực hiện thao tác trên một tệp dữ liệu thử nghiệm rồi xóa marker trong `finally`. Đảm bảo lỗi cleanup được thêm vào suppressed list nếu thao tác chính cũng thất bại.

Tiếp theo, chạy hai process cùng tranh chấp một lock file. Dừng cưỡng bức process đang giữ khóa và quan sát marker còn lại. Viết recovery chỉ báo STALE_CANDIDATE và yêu cầu xác minh thủ công; không tự xóa dựa trên tuổi file hoặc PID đơn lẻ.

Cuối cùng, triển khai phiên bản dùng một guard file ổn định với `FileChannel.lock()`, giữ FileLock trong toàn bộ critical section và dùng owner marker chỉ để chẩn đoán. Sau khi process crash, tiến trình mới lấy được guard lock rồi dọn marker cũ. So sánh hai phương án về khả năng phục hồi, độ phức tạp và tính khả chuyển trên filesystem mục tiêu. Nếu thử lease, bổ sung generation/fencing token và chứng minh owner cũ không thể công bố dữ liệu sau khi token mới đã được cấp.
