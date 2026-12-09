# Xử lý đổi tên và thay thế tệp đang được dùng làm đối tượng khóa

Khi nhiều tiến trình cùng cập nhật một kho dữ liệu bằng tệp, FileLock có thể được dùng để phối hợp quyền truy cập. Một lỗi thiết kế dễ bị bỏ sót xuất hiện khi chính tệp đang bị khóa lại được đổi tên, thay thế hoặc xóa trong lúc khóa còn hiệu lực. Đường dẫn có thể trỏ tới một đối tượng tệp mới, trong khi channel của tiến trình giữ khóa vẫn tham chiếu đối tượng cũ. Hai tiến trình khi đó có thể tưởng rằng mình đang giữ cùng một khóa nhưng thực tế đang khóa hai đối tượng khác nhau.

Ví dụ, tiến trình A mở data.bin, lấy khóa rồi thay thế data.bin bằng một tệp tạm qua atomic rename. Trên hệ thống kiểu POSIX, channel của A có thể tiếp tục gắn với inode cũ, còn tên data.bin đã trỏ tới inode mới. Tiến trình B mở tên data.bin sau khi thay thế và lấy khóa trên inode mới. Khóa của A không còn bảo vệ đối tượng mà B đang mở.

Với lưu trữ tệp trong Java, cách thiết kế dễ phối hợp hơn là dùng một **tệp khóa ổn định, riêng biệt** với tệp dữ liệu. Mọi tiến trình khóa cùng đường dẫn lock file; dữ liệu có thể được ghi tệp tạm và thay thế trong khi lock file vẫn tồn tại nguyên vẹn. Bài học này giải thích ngữ nghĩa của khóa khi đổi tên, cách tổ chức lock file, cách phối hợp thread và process, cùng các phép thử cần chạy trên filesystem triển khai.

## 1. Đường dẫn không phải là bản thân đối tượng tệp

Path là tên dùng để tìm một đối tượng trong filesystem. Khi ứng dụng mở một tệp, FileChannel giữ một handle tới đối tượng mà provider đã mở tại thời điểm đó. Đổi tên hoặc thay thế tên đường dẫn có thể làm cho lần tra cứu tiếp theo tìm thấy một đối tượng khác, trong khi handle đang mở vẫn tham chiếu đối tượng trước đó.

Hãy phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| Path name | Tên như data/store.bin được phân giải trong thư mục |
| Open file handle/channel | Handle mà tiến trình đang giữ tới đối tượng đã mở |
| File object/identity | Đối tượng filesystem thực tế mà provider và hệ điều hành quản lý |

Một khóa được lấy qua FileChannel gắn với vùng của đối tượng mà channel đang mở theo ngữ nghĩa provider/hệ điều hành. Không nên hiểu FileLock là một khóa trừu tượng gắn vĩnh viễn với chuỗi đường dẫn.

Điều này đặc biệt quan trọng với thao tác:

~~~text
Files.move(temp, target, ATOMIC_MOVE)
~~~

Lệnh trên thay đổi ánh xạ tên trong thư mục. Nếu target cũng chính là tệp mà một tiến trình đang dùng để khóa, các tiến trình mở target sau khi thay thế có thể đang khóa một đối tượng khác.

## 2. Điều gì xảy ra khi thay thế tệp đang bị khóa?

Giả sử tệp records.bin vừa là dữ liệu vừa là đối tượng khóa:

~~~text
Ban đầu:
  records.bin  ---> File object A

Process A:
  open(records.bin) -> channel A
  lock(channel A)   -> khóa object A

Process A:
  move(temp, records.bin, ATOMIC_MOVE)

Sau khi thay thế:
  channel A         ---> File object A (đối tượng cũ)
  records.bin      ---> File object B (đối tượng mới)

Process B:
  open(records.bin) -> channel B -> File object B
  lock(channel B)   -> khóa object B
~~~

Trên các hệ thống kiểu POSIX, đổi tên một tệp đang mở thường có thể thực hiện được. Handle cũ vẫn tham chiếu đối tượng cũ, còn pathname có thể trỏ sang đối tượng mới. Khóa của A vì vậy không tự chuyển sang đối tượng B.

Trên Windows, hành vi đổi tên hoặc xóa một tệp đang mở phụ thuộc cách handle được mở, sharing flags, provider và API hệ điều hành. Thao tác có thể bị từ chối hoặc có hành vi khác với POSIX. Không nên dựa vào một hành vi cụ thể trên Windows hay POSIX như bảo đảm portable của Java.

Kết luận thiết kế: không dùng tệp dữ liệu có thể bị rename/replace làm đối tượng khóa lâu dài. Tách lock identity khỏi data identity.

## 3. Vì sao tệp khóa phải ổn định?

Một lock file ổn định đóng vai trò điểm phối hợp chung:

~~~text
                         .locks/
                           |
                     customer-42.lck
                           |
             +-------------+-------------+
             |                           |
        Process A                    Process B
        open + lock                  open + lock
             |                           |
             +------ cùng một đối tượng -+

                         data/
                           |
                    customer-42.bin
                           |
                có thể được thay thế
                bằng temp + rename
~~~

Các quy tắc quan trọng:

- Lock file có đường dẫn ổn định, xác định từ ID tài nguyên logic.
- Mọi process dùng cùng thư mục lock và cùng quy tắc đặt tên.
- Không rename, replace, truncate hoặc xóa lock file trong lúc vận hành.
- Không tạo một lock file tạm mới cho mỗi lần cập nhật.
- Mở channel tới lock file, lấy khóa và giữ channel/lock trong toàn bộ thao tác cần bảo vệ.
- Tệp dữ liệu được thay thế riêng, không thay lock file.

Lock file có thể rỗng; nội dung của nó không cần chứa dữ liệu nghiệp vụ. Việc tạo lock file lần đầu có thể dùng CREATE, nhưng không được mở lại với TRUNCATE_EXISTING. Sau khi đã được tạo, giữ nguyên đối tượng đó qua các lần cập nhật.

## 4. Tổ chức thư mục lock và data

Một cấu trúc thư mục có thể dùng:

~~~text
storage/
├── .locks/
│   ├── customer-42.lck
│   ├── customer-43.lck
│   └── settings.lck
├── data/
│   ├── customer-42.bin
│   ├── customer-43.bin
│   └── settings.json
└── temp/
~~~

Tệp khóa có thể đặt trong .locks/ hoặc một thư mục được bảo vệ riêng. Cần bảo đảm thư mục này nằm trên filesystem có ngữ nghĩa khóa phù hợp và được tất cả tiến trình truy cập theo cùng một namespace.

Đường dẫn lock nên được tạo từ một resource ID đã chuẩn hóa, chẳng hạn customer-42, thay vì từ tên tệp dữ liệu hiện tại có thể thay đổi. Nếu dữ liệu được di chuyển hoặc đổi tên, resource ID vẫn giữ nguyên nên lock identity không đổi.

Nếu hai tiến trình dùng hai alias khác nhau cho cùng thư mục (ví dụ một đường dẫn qua symbolic link, một đường dẫn thật), chúng có thể không phối hợp như dự kiến. Cấu hình root và lock path phải thống nhất. Không tự ý để mỗi process tự chọn một đường dẫn lock tương đương theo suy luận chuỗi.

## 5. Mở và khóa lock file bằng FileChannel

Ví dụ sau lấy khóa độc quyền trên một lock file ổn định:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateUnderProcessLock(
        Path lockPath, IOAction update) throws IOException {
    Path absoluteLock = lockPath.toAbsolutePath().normalize();
    Path parent = absoluteLock.getParent();
    if (parent == null) {
        throw new IOException("Lock file không có thư mục cha");
    }
    Files.createDirectories(parent);

    try (FileChannel channel = FileChannel.open(
                 absoluteLock,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        update.run();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
~~~

channel.lock() yêu cầu khóa độc quyền trên toàn bộ tệp theo API FileChannel. Khóa được giữ cho tới khi FileLock được release hoặc channel đóng. Trong ví dụ, update.run() phải thực hiện thao tác trên data file, không rename hoặc xóa absoluteLock.

Không ghi dữ liệu tùy tiện vào lock file khi đang dùng nó làm điểm phối hợp. Cũng không mở channel với TRUNCATE_EXISTING, vì việc thay đổi hoặc tái tạo lock object có thể phá vỡ sự phối hợp giữa các process.

## 6. Kết hợp khóa trong JVM và khóa giữa các process

FileLock không thay thế mutex cho các luồng trong cùng JVM. Nếu hai thread cùng mở lock file và gọi channel.lock() trên các vùng chồng lấn, JVM có thể ném OverlappingFileLockException thay vì để thread thứ hai chờ như một mutex thông thường.

Vì vậy, một store thường cần hai lớp:

1. ReentrantLock hoặc synchronized để tuần tự hóa thread trong cùng JVM.
2. FileLock trên lock file ổn định để phối hợp các process.

Ví dụ khung:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class ProcessSafeStore {
    private final Path lockPath;
    private final Path dataPath;
    private final ReentrantLock localLock;

    ProcessSafeStore(
            Path lockPath, Path dataPath, ReentrantLock sharedLocalLock) {
        this.lockPath = lockPath.toAbsolutePath().normalize();
        this.dataPath = dataPath.toAbsolutePath().normalize();
        this.localLock = sharedLocalLock;
    }

    void update(byte[] newContent) throws IOException {
        localLock.lock();
        try {
            Files.createDirectories(lockPath.getParent());
            try (FileChannel channel = FileChannel.open(
                         lockPath,
                         StandardOpenOption.CREATE,
                         StandardOpenOption.WRITE);
                 FileLock processLock = channel.lock()) {
                updateDataFileAtomically(dataPath, newContent);
            }
        } finally {
            localLock.unlock();
        }
    }
}
~~~

sharedLocalLock phải là cùng một lock object cho mọi instance truy cập cùng resource trong JVM. updateDataFileAtomically là hàm của ứng dụng: nó đọc dữ liệu hiện hành, kiểm tra version, ghi tệp tạm và thay thế data file. Phần thay thế chỉ được thao tác trên dataPath; lockPath luôn giữ nguyên.

Nếu store quản lý nhiều resource, có thể dùng lock registry hoặc lock striping trong JVM, miễn là cùng resource luôn ánh xạ tới cùng local lock. Khóa liên tiến trình vẫn dựa trên lock file tương ứng với resource đó.

## 7. Trình tự cập nhật an toàn khi data file cần rename

Khi data file được thay thế, giữ lock file riêng trong suốt quy trình:

~~~text
Thread/Process A
      |
      v
Lấy local ReentrantLock
      |
      v
Mở .locks/resource.lck
      |
      v
Lấy FileLock độc quyền
      |
      v
Đọc data hiện hành và kiểm tra generation
      |
      v
Ghi data/resource.pending
      |
      v
Force tệp tạm theo chính sách
      |
      v
Move temp -> data/resource.bin
      |
      v
Xác minh/ghi nhận commit
      |
      v
Nhả FileLock, đóng channel
      |
      v
Nhả local ReentrantLock
~~~

Các process khác cùng resource phải lấy đúng .locks/resource.lck, nên chúng chờ trong lúc data file được thay thế. Sau khi A nhả khóa, process B mở data path và đọc phiên bản mới.

Reader cũng cần tham gia giao thức nếu nó phải phối hợp với writer qua nhiều thao tác hoặc đọc nhiều tệp liên quan. Nếu reader chỉ mở một data file đã được thay thế nguyên tử và đọc từ cùng channel, nó thường đọc một phiên bản đã mở; tuy nhiên, không nên dựa vào điều đó cho một giao dịch gồm nhiều tệp hoặc nhiều lần mở.

## 8. Điều gì xảy ra nếu đổi tên chính lock file?

Giả sử A đang giữ khóa trên .locks/resource.lck, sau đó một tác vụ cleanup đổi tên tệp này thành resource.old và tạo một resource.lck mới:

~~~text
Trước:
  A.channel ---> lock object L1
  resource.lck ---> L1

Cleanup rename + create:
  A.channel ---> L1 (vẫn mở)
  resource.old ---> L1
  resource.lck ---> L2 (đối tượng mới)

Process B:
  open(resource.lck) ---> L2
  lock(L2)            ---> thành công
~~~

A đang khóa L1, B khóa L2. Cả hai có thể cùng đi vào vùng cập nhật dù mỗi bên đều tin rằng đã lấy khóa độc quyền trên resource.lck.

Xóa lock file sau khi nhả khóa cũng nguy hiểm nếu một process khác đã mở channel hoặc đang chờ lấy khóa trên đối tượng cũ. Khi tệp bị xóa rồi tạo lại, những process mở tên mới có thể khóa một đối tượng mới trong khi process cũ vẫn giữ handle tới đối tượng trước.

Vì vậy:

- Không rename lock file để dọn hoặc xoay vòng.
- Không xóa lock file khi ứng dụng đang hoạt động.
- Không dùng deleteOnExit() cho lock file dùng chung.
- Không thay lock file bằng atomic replace.
- Không coi nội dung lock file là trạng thái khóa; trạng thái khóa do hệ điều hành/provider quản lý.

Lock file ổn định có thể tồn tại lâu dài kể cả khi không có process nào giữ khóa. Sự tồn tại của nó không có nghĩa tài nguyên đang bị khóa.

## 9. Tệp khóa và tệp dữ liệu có vòng đời khác nhau

| Thuộc tính | Lock file | Data file |
|---|---|---|
| Vai trò | Điểm phối hợp process | Lưu nội dung nghiệp vụ |
| Định danh | Ổn định theo resource ID | Có thể thay thế theo generation |
| Rename/replace | Không thực hiện trong vận hành | Có thể thực hiện theo giao thức |
| Xóa | Tránh xóa khi hệ thống hoạt động | Theo retention/cleanup policy |
| Nội dung | Có thể rỗng | Có schema, version, checksum |
| FileChannel | Giữ mở trong thời gian khóa | Mở theo từng lần đọc/ghi |

Không nên dùng một file làm cả hai vai trò nếu file đó được cập nhật bằng cách ghi tệp tạm rồi rename. Việc tách riêng làm cho lock identity tồn tại ổn định qua mọi generation của dữ liệu.

## 10. Khóa shared cho reader

Nếu reader cần phối hợp với writer bằng FileLock, có thể yêu cầu shared lock:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
    return readConsistentSnapshot(dataPath);
}
~~~

Shared lock cho phép nhiều reader cùng giữ khóa trên một số provider, trong khi writer cần exclusive lock. Tuy nhiên, provider hoặc hệ điều hành có thể không hỗ trợ shared lock và chuyển yêu cầu thành exclusive lock. Có thể kiểm tra lock.isShared() để biết loại khóa thực tế được cấp.

Nếu dùng shared lock, mọi writer phải yêu cầu exclusive lock trên cùng lock file và cùng vùng khóa. Nếu reader cần đọc nhiều file như data, index và manifest, giữ shared lock trong toàn bộ quá trình đọc để writer không công bố một generation mới giữa các bước.

Không mở shared lock trên data file rồi để writer thay thế chính data file đó. Shared lock cũng chịu cùng vấn đề identity khi pathname bị thay thế.

## 11. Vùng khóa và quy tắc thống nhất giữa các process

FileChannel.lock() khóa toàn bộ tệp. Nếu cần khóa vùng, mọi process phải thống nhất offset và length:

~~~java
FileLock lock = channel.lock(
        recordOffset,
        recordLength,
        false);
~~~

Khóa vùng chỉ phù hợp khi các bản ghi độc lập và không có thao tác cần nhất quán trên toàn tệp. Cần tính offset không tràn số, bảo đảm các vùng không chồng lấn ngoài ý muốn và định nghĩa cách xử lý khi compaction hoặc thay thế data file.

Nếu data file có thể được thay thế, các khóa vùng trên data file cũng có nguy cơ gắn với đối tượng cũ. Nên khóa vùng trên một lock file ổn định, hoặc dùng một lock file cho mỗi resource/partition.

Tất cả process phải thống nhất:

- Lock file path và cách chuẩn hóa root.
- Vùng khóa (toàn tệp hoặc offset/length).
- Shared hay exclusive.
- Thứ tự lấy nhiều khóa.
- Thời gian giữ khóa và quy tắc release.
- Cách xử lý process crash, timeout và conflict.

Chỉ cần một writer bỏ qua lock protocol là FileLock không thể bảo vệ kho dữ liệu trước writer đó trên các filesystem dùng advisory locking.

## 12. Không xóa lock file để kiểm tra khóa còn sống

Một số chương trình cố phát hiện lock stale bằng cách xóa lock file cũ rồi tạo file mới. Cách này không an toàn: process cũ có thể vẫn giữ channel và khóa trên đối tượng cũ, trong khi process mới khóa đối tượng vừa tạo.

Không cần xóa lock file để giải phóng khóa. Khi process đóng channel hoặc kết thúc, hệ điều hành thường giải phóng khóa theo cơ chế của nền tảng. Lock file vẫn còn trên đĩa và lần mở sau có thể lấy khóa trên cùng đối tượng.

Nếu cần lưu chủ sở hữu hoặc thông tin chẩn đoán, hãy dùng một metadata file riêng hoặc ghi nội dung có version trong lock file theo giao thức được bảo vệ. Không dùng nội dung như PID=1234 làm bằng chứng duy nhất rằng khóa đang được giữ; PID có thể được tái sử dụng, process có thể ở host khác hoặc thông tin có thể cũ.

## 13. Xử lý timeout, tryLock và OverlappingFileLockException

channel.lock() thường chờ cho tới khi khóa có thể được cấp hoặc có lỗi. tryLock() trả về null nếu không lấy được khóa ngay; trong cùng JVM, một khóa chồng lấn có thể ném OverlappingFileLockException.

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryUpdate(
        Path lockPath, IOAction action) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {
        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException e) {
            return false;
        }

        if (lock == null) {
            return false;
        }
        try (FileLock heldLock = lock) {
            action.run();
            return true;
        }
    }
}
~~~

Đây là ví dụ thử lấy khóa một lần, không phải vòng retry có timeout. Trong cùng JVM, vẫn nên lấy local ReentrantLock trước khi gọi tryLock() để các thread không va vào OverlappingFileLockException. Nếu cần chờ theo deadline, dùng vòng lặp có thời gian chờ giới hạn và khoảng nghỉ phù hợp; không busy-spin.

Nếu thao tác bị interrupt hoặc channel đóng, phải để tài nguyên được giải phóng qua try-with-resources. Không giữ FileLock sau khi channel đã đóng hoặc lưu lock object để dùng lại trong một lần mở channel khác.

## 14. FileLock là cơ chế phối hợp, không phải mutex portable tuyệt đối

FileLock được cung cấp bởi filesystem provider và hệ điều hành. Trên nhiều hệ thống, khóa có tính advisory: process khác phải tự nguyện lấy cùng khóa thì mới được phối hợp. Một chương trình ghi trực tiếp vào data file mà không dùng lock có thể bỏ qua cơ chế này.

Các điểm cần lưu ý:

- Hành vi shared/exclusive khác nhau theo provider và nền tảng.
- Network filesystem có thể có ngữ nghĩa, độ trễ và lỗi khác local filesystem.
- Một số filesystem hoặc provider không hỗ trợ locking hoặc chỉ hỗ trợ một phần.
- FileLock không thay thế đồng bộ thread trong cùng JVM.
- FileLock không bảo vệ trước tiến trình dùng lock file khác; alias path chỉ an toàn khi đã xác minh chúng phân giải tới cùng lock object.
- FileLock không làm cho nhiều file trở thành một transaction.
- Khóa không tự đảm bảo durability của dữ liệu đã ghi.

Hãy kiểm thử trên chính loại filesystem, mount và môi trường triển khai. Không suy ra kết quả từ một máy developer sang NFS, SMB, volume container hoặc storage provider khác.

## 15. Khóa nhiều tài nguyên và tránh deadlock

Nếu một thao tác cập nhật nhiều data file, có thể cần lấy nhiều lock file. Mọi process phải lấy theo cùng một thứ tự ổn định, ví dụ sắp xếp resource ID theo thứ tự từ điển:

~~~text
customer-10.lck
customer-20.lck
settings.lck
~~~

Nếu A lấy lock X rồi chờ Y trong khi B lấy Y rồi chờ X, cả hai có thể deadlock. Lấy khóa theo thứ tự toàn cục và release theo thứ tự ngược lại giúp tránh chu trình chờ.

Với lock striping trong JVM, trước khi lấy nhiều khóa cần loại bỏ stripe trùng lặp và sắp xếp theo index. Ở lớp process, lock file phải có tên ổn định tương ứng resource ID. Nếu thao tác nhiều tệp cần commit nguyên tử, khóa chỉ ngăn writer hợp tác xen vào; journal hoặc manifest generation vẫn cần thiết để phục hồi khi process crash giữa các lần replace.

## 16. Quy trình thay thế data file dưới stable lock file

Một quy trình đầy đủ:

1. Chuẩn hóa resource ID và xác định stable lock path.
2. Lấy local lock trong JVM.
3. Mở lock file bằng CREATE và WRITE, không truncate.
4. Lấy FileLock độc quyền trên lock file.
5. Đọc data file hiện hành, kiểm tra version/checksum.
6. Tạo nội dung mới từ phiên bản vừa đọc.
7. Tạo temp file trong cùng thư mục với data file.
8. Ghi đủ nội dung, force theo chính sách.
9. Thay thế data file bằng atomic move nếu provider hỗ trợ.
10. Xác minh trạng thái commit hoặc chuyển sang reconciliation nếu kết quả không rõ ràng.
11. Đóng FileLock và channel.
12. Nhả local lock.

Stable lock file không bị rename hoặc cleanup sau bước 9. Các process khác tiếp tục dùng cùng lock identity cho những generation dữ liệu tiếp theo.

## 17. Kiểm thử hành vi rename và lock

Nên có test nhiều process, không chỉ nhiều thread trong cùng JVM:

| Tình huống | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| A giữ stable lock, B lấy cùng lock | B gọi lock/tryLock | B chờ hoặc nhận không lấy được khóa |
| A thay data file khi đang giữ stable lock | B chờ stable lock rồi đọc data | B chỉ cập nhật sau khi A nhả khóa |
| A khóa data file rồi thay chính data file | B mở pathname mới và thử khóa | Quan sát sự khác nhau theo OS/provider; test minh họa thiết kế không an toàn |
| Lock file bị rename/recreate trong lúc A giữ khóa | B mở lock path mới | Có thể tạo hai lock identity; thao tác này phải bị cấm trong vận hành |
| A kết thúc bất thường khi giữ khóa | B thử lấy lại stable lock | Khóa được giải phóng theo hành vi nền tảng; lock file vẫn còn |
| Hai thread cùng JVM gọi FileChannel.lock | Cả hai dùng cùng resource | local lock tuần tự hóa, không phát sinh overlap ngoài dự kiến |
| Hai alias path cùng trỏ tới một vùng lưu trữ | Hai process dùng alias khác nhau | Xác minh chúng thực sự khóa cùng đối tượng và cùng namespace |
| Network filesystem hoặc container volume | Chạy lại bộ test trên môi trường đó | Ghi rõ kết quả và giới hạn riêng |

Đối với test thay lock file, chỉ chạy trong thư mục thử biệt lập. Mục tiêu là chứng minh vì sao thao tác đó bị cấm, không đưa nó vào quy trình production.

## 18. Chẩn đoán khi process không lấy được khóa

Khi lock() chờ lâu hoặc tryLock() trả về null, ghi nhận:

- Resource ID và lock path đã chuẩn hóa.
- Host/process ID và thời điểm bắt đầu chờ.
- Loại khóa và vùng offset/length.
- Thời gian đã chờ và timeout.
- FileStore/provider và loại filesystem nếu có.
- Trạng thái channel và lỗi hệ điều hành/provider.
- Operation ID đang chờ nếu có.

Không ghi nội dung nhạy cảm của data file vào log khóa. Không xóa lock file hoặc tạo file mới chỉ để giải quyết timeout. Nếu cần tìm process đang giữ khóa, dùng công cụ quản trị phù hợp với OS và filesystem; Java FileLock không cung cấp một API portable để liệt kê mọi process đang giữ khóa.

Timeout có thể là dấu hiệu writer lâu, process treo, network filesystem chậm hoặc lock protocol không thống nhất. Cần điều tra nguyên nhân trước khi can thiệp vào file.

## 19. Những sai lầm thường gặp

- **Khóa trực tiếp data file rồi atomic replace chính file đó:** handle đang giữ khóa có thể gắn với đối tượng cũ trong khi pathname trỏ tới đối tượng mới.
- **Rename lock file để xoay vòng:** tạo ra nhiều lock identity cho cùng một resource.
- **Xóa lock file khi không thấy process giữ khóa:** process khác có thể còn channel mở hoặc đang chờ.
- **Tạo lock file theo tên temp mỗi lần:** các process không còn tranh cùng một điểm phối hợp.
- **Chỉ dùng FileLock cho nhiều thread cùng JVM:** có thể gặp OverlappingFileLockException; cần local mutex.
- **Chỉ dùng ReentrantLock cho nhiều JVM:** mỗi process có lock registry riêng.
- **Mở lock file với TRUNCATE_EXISTING:** sửa lock object và có thể phá giao thức.
- **Dùng PID trong lock file để kết luận khóa stale:** PID có thể tái sử dụng hoặc không cùng host.
- **Cho rằng FileLock luôn mandatory:** process bỏ qua advisory lock vẫn có thể ghi.
- **Không thống nhất canonical lock path:** các process có thể khóa những đường dẫn/đối tượng khác nhau.

## 20. Checklist thiết kế và vận hành

Trước khi đưa kho dữ liệu vào vận hành, xác nhận:

- [ ] Lock file tách biệt với data file có thể replace.
- [ ] Lock path ổn định theo resource ID.
- [ ] Mọi process dùng cùng root, lock path và vùng khóa.
- [ ] Lock file không bị rename, replace, truncate hoặc xóa trong vận hành.
- [ ] Channel và FileLock được giữ trong toàn bộ thao tác cần bảo vệ.
- [ ] Thread trong cùng JVM được phối hợp bằng local lock.
- [ ] Reader tham gia lock protocol nếu cần snapshot nhất quán nhiều bước.
- [ ] Data temp được tạo trong cùng filesystem với data target khi cần atomic move.
- [ ] Kết quả move không rõ ràng được xử lý bằng reconciliation.
- [ ] Network filesystem/provider được kiểm thử riêng.
- [ ] Process crash giải phóng lock theo hành vi đã kiểm chứng.
- [ ] Log có resource ID, process ID, thời gian chờ và operation ID.

## Kết luận

Đổi tên hoặc thay thế một tệp đang được dùng làm đối tượng khóa có thể khiến pathname trỏ tới một đối tượng mới trong khi channel cũ vẫn giữ khóa trên đối tượng trước đó. Vì vậy, không dùng data file có thể replace làm lock identity. Hãy tạo lock file riêng, ổn định theo resource ID, để mọi process mở và khóa cùng một đối tượng; giữ nó nguyên vẹn trong suốt vòng đời vận hành. Kết hợp ReentrantLock trong JVM với FileLock liên tiến trình, thay thế data file riêng dưới stable lock và kiểm thử trên đúng filesystem giúp tránh tình trạng hai process cùng tin rằng mình đang giữ khóa độc quyền.
