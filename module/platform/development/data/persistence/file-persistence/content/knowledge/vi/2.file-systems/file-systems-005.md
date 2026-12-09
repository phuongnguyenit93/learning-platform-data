# Phân vùng, ổ đĩa, điểm gắn và ranh giới hệ thống tệp

Khi ứng dụng Java ghi dữ liệu vào `data/settings.json`, đường dẫn đó trông giống một vị trí đơn giản trong cây thư mục. Nhưng phía dưới đường dẫn có thể là một ổ SSD được chia phân vùng, một volume logic, một hệ thống tệp được gắn vào thư mục, một ổ mạng hoặc một volume do container cung cấp. Những lớp này quyết định dữ liệu thực sự nằm ở đâu và ảnh hưởng đến cách ứng dụng đọc, ghi, đổi tên, khóa và khôi phục tệp.

Để thiết kế lưu trữ bền vững, cần phân biệt **thiết bị lưu trữ**, **phân vùng hoặc volume**, **hệ thống tệp** và **điểm gắn**. Các khái niệm này liên quan với nhau nhưng không đồng nghĩa. Đặc biệt, ranh giới thư mục trong một đường dẫn Java không nhất thiết là ranh giới của cùng một hệ thống tệp.

## 1. Các lớp từ thiết bị đến đường dẫn

Một mô hình khái quát của lưu trữ cục bộ có thể biểu diễn như sau:

```mermaid
flowchart TB
    A[Thiết bị lưu trữ vật lý hoặc ảo] --> B[Phân vùng hoặc volume logic]
    B --> C[Hệ thống tệp]
    C --> D[Điểm gắn trong không gian tên]
    D --> E[Cây thư mục và tệp]
    E --> F[Đường dẫn mà ứng dụng Java sử dụng]
```

Đây là mô hình để hiểu các trách nhiệm. Trong hệ thống thực tế, có thể có thêm RAID, mã hóa, LVM, Storage Spaces, thiết bị mạng, lớp ảo hóa hoặc nhiều tầng volume. Một volume có thể được tạo từ nhiều thiết bị, và một thiết bị có thể chứa nhiều phân vùng.

### Thiết bị lưu trữ

Thiết bị lưu trữ là nơi cung cấp khả năng lưu các khối dữ liệu. Ví dụ gồm ổ cứng HDD, SSD SATA, NVMe, thiết bị USB, thiết bị lưu trữ ảo hoặc ổ đĩa khối được cấp từ nền tảng đám mây.

Hệ điều hành thường làm việc với thiết bị thông qua trình điều khiển và các giao diện khối. Ứng dụng thông thường không cần biết thiết bị vật lý nào chứa từng tệp. Ứng dụng sử dụng đường dẫn và API của hệ thống tệp; việc ánh xạ xuống thiết bị thuộc trách nhiệm của các lớp bên dưới.

### Phân vùng và volume

**Phân vùng (partition)** là một vùng địa chỉ khối được định nghĩa trên thiết bị hoặc đĩa logic. Bảng phân vùng như GPT mô tả vị trí và kích thước các phân vùng. Trên Linux, một ổ NVMe có thể xuất hiện dưới dạng `/dev/nvme0n1`, còn phân vùng đầu tiên có thể có tên `/dev/nvme0n1p1`.

**Volume** là một đơn vị lưu trữ logic mà hệ điều hành có thể quản lý hoặc gắn vào không gian tên. Volume có thể tương ứng với một phân vùng, một logical volume do LVM tạo ra, một volume được ghép từ nhiều thiết bị hoặc một thiết bị lưu trữ ảo. Vì vậy, volume không nhất thiết tương ứng một-một với ổ đĩa vật lý.

Các từ “ổ đĩa” và “drive” thường được dùng theo cách khác nhau tùy hệ điều hành. Trên Windows, người dùng quen với ổ `C:` hoặc `D:`; ký tự ổ đĩa thường là cách một volume được đưa vào không gian tên. Nó không cho biết chắc chắn đó là một thiết bị vật lý riêng. Trên Linux, người dùng thường thấy thiết bị khối và điểm gắn thay vì ký tự ổ đĩa.

### Hệ thống tệp

**Hệ thống tệp (file system)** định nghĩa cách tổ chức dữ liệu thành tệp và thư mục. Nó quản lý tên, metadata, quyền truy cập, cách cấp phát không gian, thông tin dung lượng trống và các quy tắc liên quan đến việc đọc, ghi.

Một số hệ thống tệp phổ biến:

| Hệ thống tệp | Môi trường thường gặp | Ghi chú |
|---|---|---|
| NTFS | Windows | Hỗ trợ quyền truy cập, metadata và các tính năng phục hồi của hệ sinh thái Windows |
| ReFS | Một số phiên bản và cấu hình Windows Server | Tập trung vào khả năng phục hồi và quản lý dữ liệu ở môi trường được hỗ trợ |
| FAT32, exFAT | Thiết bị tháo rời và trao đổi dữ liệu | Tương thích rộng; giới hạn và tính năng phụ thuộc định dạng cụ thể |
| ext4, XFS | Linux | Các lựa chọn phổ biến cho hệ thống tệp cục bộ |
| APFS | macOS | Hệ thống tệp hiện đại của nền tảng Apple |

Không phải thiết bị hay phân vùng nào cũng đã có hệ thống tệp. Một thiết bị có thể chứa dữ liệu thô, được dùng bởi phần mềm quản lý volume, hoặc được định dạng sau khi cấp phát. Định dạng một volume thường tạo cấu trúc hệ thống tệp mới và có thể làm mất dữ liệu cũ; đây là thao tác quản trị có ảnh hưởng lớn, không phải bước mà ứng dụng nghiệp vụ tự ý thực hiện.

## 2. Điểm gắn và không gian tên đường dẫn

**Gắn hệ thống tệp (mount)** là đưa gốc của một hệ thống tệp vào một vị trí trong không gian tên mà tiến trình có thể truy cập. Vị trí đó gọi là **điểm gắn (mount point)**.

Trên Linux, hệ thống tệp gốc thường được gắn tại `/`. Một hệ thống tệp khác có thể được gắn tại `/home`, `/var/lib/app` hoặc `/mnt/archive`. Khi truy cập `/mnt/archive/report.bin`, hệ điều hành đi theo cây thư mục đến điểm gắn rồi tiếp tục tra cứu trong hệ thống tệp được gắn ở đó.

```mermaid
flowchart TB
    R[ / ] --> H[home]
    R --> V[var]
    R --> M[mnt]
    V --> A[lib/app]
    M --> D[archive - điểm gắn]
    A --> P[settings.bin]
    D --> Q[report.bin]
    X[(File system A)] -. gắn tại / .-> R
    Y[(File system B)] -. gắn tại /mnt/archive .-> D
```

Khi một hệ thống tệp được gắn lên một thư mục đã tồn tại, nội dung cũ của thư mục đó bị che khuất trong thời gian mount. Sau khi unmount, nội dung bên dưới điểm gắn có thể xuất hiện trở lại. Vì thế, tạo sẵn một thư mục `/mnt/archive` không có nghĩa dữ liệu ghi vào đó chắc chắn nằm trên ổ lưu trữ dự định; nếu volume chưa được gắn, dữ liệu có thể đi vào hệ thống tệp đang chứa thư mục `/mnt`.

Trên Windows, volume thường được đưa vào không gian tên bằng ký tự ổ đĩa như `D:\` hoặc bằng một thư mục gắn volume, ví dụ `C:\DataVolume`. Windows cũng hỗ trợ đường dẫn UNC như `\\server\share\folder`, có thể trỏ tới tài nguyên mạng. macOS thường hiển thị volume tháo rời dưới `/Volumes`.

Điểm gắn là một phần của không gian tên. Nó không nhất thiết là một thư mục vật lý được tạo riêng trên thiết bị. Các cơ chế như bind mount trên Linux còn có thể đưa một cây thư mục hiện có vào một vị trí khác mà không tạo một hệ thống tệp mới.

### Ranh giới hệ thống tệp

Hai thư mục có thể nằm cạnh nhau trong cùng một cây đường dẫn nhưng thuộc hai hệ thống tệp khác nhau. Ví dụ `/var/lib/app` và `/mnt/archive` có thể nằm trên hai volume riêng. Ngược lại, hai đường dẫn ở hai nhánh khác nhau vẫn có thể thuộc cùng một hệ thống tệp.

Ranh giới hệ thống tệp ảnh hưởng đến nhiều thao tác:

- Đổi tên hoặc di chuyển một tệp qua ranh giới hệ thống tệp thường không thể thực hiện bằng một thao tác rename nguyên tử.
- Hard link thường chỉ có thể trỏ tới tệp trong cùng một hệ thống tệp.
- Dung lượng trống, hạn mức người dùng và chính sách cấp phát có thể khác nhau giữa các volume.
- Quyền truy cập, ACL, cách phân biệt chữ hoa chữ thường và giới hạn tên tệp có thể khác nhau.
- Hành vi khóa, cache, đồng bộ dữ liệu và độ bền có thể khác nhau giữa hệ thống tệp cục bộ và hệ thống tệp mạng.

Do đó, không thể kết luận hai đường dẫn cùng một hệ thống tệp chỉ vì chuỗi đường dẫn của chúng có chung tiền tố hoặc nằm trong cùng một thư mục cấp cao.

## 3. Hệ điều hành ánh xạ đường dẫn như thế nào?

Khi chương trình mở một đường dẫn, hệ điều hành phân giải từng thành phần của đường dẫn trong không gian tên của tiến trình. Quá trình này xét thư mục gốc, thư mục hiện tại nếu đường dẫn tương đối, các điểm gắn, liên kết tượng trưng và quyền truy cập.

Ví dụ trên Linux:

```text
/                         hệ thống tệp gốc
├── etc/
├── home/                 có thể là một hệ thống tệp riêng
├── var/
│   └── lib/app/          có thể là một hệ thống tệp riêng
└── mnt/
    └── archive/          có thể là volume hoặc ổ mạng được gắn
```

Đường dẫn `/var/lib/app/settings.bin` không cho biết bằng mắt thường tệp nằm trên phân vùng nào. Cần hỏi hệ điều hành về mount hoặc file store chứa đường dẫn đó.

Trên Linux, một số lệnh hữu ích là:

```bash
lsblk -f
findmnt -T /var/lib/app
df -hT /var/lib/app
```

- `lsblk -f` hiển thị thiết bị khối, phân vùng và thông tin hệ thống tệp mà hệ điều hành nhận biết.
- `findmnt -T` tìm mount tương ứng với đường dẫn được chỉ định.
- `df -hT` cho biết hệ thống tệp chứa đường dẫn, loại hệ thống tệp và dung lượng theo định dạng dễ đọc.

Trên Windows PowerShell, có thể kiểm tra các lớp tương ứng bằng:

```powershell
Get-Disk
Get-Partition
Get-Volume
Get-PSDrive
```

`Get-Disk`, `Get-Partition` và `Get-Volume` giúp quan sát đĩa, phân vùng và volume. `Get-PSDrive` hiển thị các ổ đĩa trong hệ thống provider của PowerShell; kết quả có thể bao gồm cả ổ mạng hoặc ổ logic, không phải lúc nào cũng là thiết bị vật lý.

Các lệnh này phục vụ chẩn đoán ở cấp hệ điều hành. Chúng không thay thế việc xử lý lỗi trong ứng dụng Java, vì mount có thể thay đổi sau khi chương trình khởi động và quyền của tiến trình có thể khác với tài khoản đang chạy lệnh quản trị.

## 4. Mô hình Java NIO: Path, FileSystem và FileStore

Java NIO cung cấp các lớp trừu tượng để làm việc với đường dẫn và nơi lưu trữ. Ba khái niệm cần phân biệt:

| API | Đại diện cho | Câu hỏi được trả lời |
|---|---|---|
| `Path` | Một đường dẫn trong một `FileSystem` | Tệp hoặc thư mục được chỉ tới bằng đường dẫn nào? |
| `FileSystem` | Không gian tên và nhà cung cấp hệ thống tệp mà Java truy cập | Quy tắc đường dẫn và thao tác được cung cấp bởi hệ thống nào? |
| `FileStore` | Vùng lưu trữ chứa tệp hoặc thư mục | Đường dẫn này đang nằm trên loại kho lưu trữ nào và có dung lượng ra sao? |

`FileSystems.getDefault()` trả về hệ thống tệp mặc định của JVM. Trên máy Windows, nó hiểu các dạng đường dẫn Windows; trên Linux và macOS, nó dùng quy tắc đường dẫn của nền tảng tương ứng. Một số provider còn cho phép truy cập hệ thống tệp khác, chẳng hạn ZIP file system, nhưng một `Path` của provider đó không nhất thiết là đường dẫn trên ổ đĩa mặc định.

### Tạo đường dẫn theo cách độc lập nền tảng

Không nên ghép đường dẫn bằng cách nối chuỗi và tự chèn dấu gạch chéo. Hãy để `Path` xử lý dấu phân cách:

```java
import java.nio.file.Path;

Path dataDirectory = Path.of(
    System.getProperty("user.home"),
    "my-app",
    "data"
);
Path settingsFile = dataDirectory.resolve("settings.json");
```

`resolve` nối một thành phần đường dẫn vào thư mục cha theo quy tắc của provider. `Path` chỉ mô tả đường dẫn; nó không chứng minh thư mục đã tồn tại hoặc volume đã được gắn.

Một số thao tác trên đường dẫn có ý nghĩa khác nhau:

- `toAbsolutePath()` tạo đường dẫn tuyệt đối dựa trên thư mục làm việc hiện tại nếu cần. Nó không yêu cầu tệp phải tồn tại.
- `normalize()` loại bỏ một số thành phần `.` và `..` theo quy tắc cú pháp. Nó không truy cập hệ thống tệp và không tự giải quyết liên kết tượng trưng.
- `toRealPath()` yêu cầu đường dẫn tồn tại và trả về đường dẫn thực; theo mặc định nó phân giải liên kết tượng trưng.
- `Files.getFileStore(path)` truy vấn file store chứa đường dẫn.

Ví dụ:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class PathInspection {
    public static void main(String[] args) throws IOException {
        Path dataDirectory = Path.of(
            System.getProperty("user.home"), "my-app", "data"
        );
        Files.createDirectories(dataDirectory);

        Path absolute = dataDirectory.toAbsolutePath().normalize();
        Path real = dataDirectory.toRealPath();

        System.out.println("Absolute: " + absolute);
        System.out.println("Real: " + real);
        System.out.println("Root: " + real.getRoot());
        System.out.println("File system provider: " + real.getFileSystem().provider());
    }
}
```

`toRealPath()` có thể thất bại nếu đường dẫn không tồn tại hoặc tiến trình không có quyền truy cập. Vì vậy, không dùng nó như một phép chuẩn hóa chuỗi thuần túy.

### Xem FileStore chứa dữ liệu

`Files.getFileStore(path)` trả về đối tượng `FileStore` để truy vấn thông tin của vùng lưu trữ chứa đường dẫn. Đường dẫn cần trỏ tới tài nguyên mà hệ điều hành có thể xác định:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileStoreInspection {
    public static void main(String[] args) throws IOException {
        Path dataDirectory = Path.of(
            System.getProperty("user.home"), "my-app", "data"
        );
        Files.createDirectories(dataDirectory);

        FileStore store = Files.getFileStore(dataDirectory);
        System.out.println("Store name: " + store.name());
        System.out.println("Store type: " + store.type());
        System.out.println("Total bytes: " + store.getTotalSpace());
        System.out.println("Usable bytes: " + store.getUsableSpace());
        System.out.println("Unallocated bytes: " + store.getUnallocatedSpace());
        System.out.println("Supports POSIX attributes: "
            + store.supportsFileAttributeView("posix"));
    }
}
```

`FileStore` là góc nhìn của Java về vùng lưu trữ. Tên và loại mà provider trả về có thể khác nhau giữa hệ điều hành. Nó không phải mã định danh thiết bị vật lý và không cung cấp toàn bộ sơ đồ phân vùng hay mount. Một volume logic, ổ mạng hoặc lớp ảo hóa có thể được hiển thị như một file store.

Thông tin dung lượng chỉ mang tính quan sát tại thời điểm gọi. Hạn mức người dùng, dung lượng dự trữ, thin provisioning, thay đổi đồng thời và đặc điểm của ổ mạng có thể khiến số liệu không phản ánh chính xác lượng byte mà một thao tác ghi tiếp theo chắc chắn được phép sử dụng.

## 5. Ranh giới file store ảnh hưởng đến thao tác ghi như thế nào?

Một yêu cầu phổ biến của lưu trữ bền vững là cập nhật tệp theo cách người đọc thấy phiên bản cũ hoặc phiên bản mới hoàn chỉnh. Mẫu thường dùng là ghi vào tệp tạm rồi đổi tên tệp tạm thành tệp đích.

Điều kiện quan trọng là tệp tạm nên được tạo trên cùng hệ thống tệp với tệp đích. Nếu tạo tệp tạm trong thư mục tạm chung của hệ điều hành, thư mục đó có thể nằm trên volume khác. Khi đó, thao tác di chuyển có thể vượt qua ranh giới hệ thống tệp và không còn là một lần rename nguyên tử.

Ví dụ, thay vì tạo tệp tạm ở một thư mục tạm toàn cục rồi di chuyển sang `data/`, hãy tạo tệp tạm ngay trong thư mục đích:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    // Tệp tạm nằm cùng thư mục với tệp đích.
    Path temporary = Files.createTempFile(parent, ".pending-", ".tmp");
    boolean moved = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

Ví dụ minh họa cách đặt tệp tạm và đồng bộ nội dung. Khi dùng trong ứng dụng thật, cần thiết kế thêm chính sách xử lý lỗi và khôi phục. Một số điểm quan trọng:

- Tạo tệp tạm trong thư mục đích làm cho tệp tạm và tệp đích thường thuộc cùng file store, tránh di chuyển qua volume khác.
- `FileChannel.write` có thể ghi ít byte hơn số byte còn lại trong `ByteBuffer`, vì vậy ví dụ dùng vòng lặp cho đến khi buffer được ghi hết.
- `force(true)` yêu cầu đồng bộ nội dung và metadata của tệp qua kênh. Mức bảo đảm cuối cùng vẫn phụ thuộc hệ điều hành, hệ thống tệp, thiết bị và phần cứng.
- `ATOMIC_MOVE` có thể không được hệ thống tệp hoặc provider hỗ trợ. Khi không hỗ trợ, Java có thể ném `AtomicMoveNotSupportedException`; ứng dụng phải chọn chính sách dự phòng rõ ràng.
- Khi chỉ định `ATOMIC_MOVE`, hành vi nếu tệp đích đã tồn tại có thể phụ thuộc provider. Cần kiểm thử việc thay thế tệp trên nền tảng triển khai.
- `force(true)` trên tệp không tự bảo đảm metadata của thư mục chứa tệp đã được đồng bộ theo cách cần thiết trên mọi nền tảng.

Không nên âm thầm bỏ `ATOMIC_MOVE` rồi coi thao tác copy và delete là tương đương. Nếu yêu cầu nghiệp vụ cần cập nhật nguyên tử, trường hợp không hỗ trợ phải được xử lý như một giới hạn cần giải quyết hoặc một lỗi lưu trữ.

### Vì sao không nên chỉ kiểm tra dung lượng trước khi ghi?

Ứng dụng có thể kiểm tra dung lượng khả dụng bằng `FileStore.getUsableSpace()`, nhưng đây không phải cam kết rằng thao tác ghi tiếp theo sẽ thành công. Một tiến trình khác có thể chiếm dung lượng ngay sau khi kiểm tra; quota có thể giới hạn người dùng; hệ thống tệp mạng có thể báo số liệu trễ; metadata cũng cần thêm không gian.

Do đó, hãy dùng thông tin dung lượng để cảnh báo hoặc lập kế hoạch, nhưng vẫn phải xử lý lỗi I/O khi ghi. Cũng nên ghi log đường dẫn, thao tác, nguyên nhân và dung lượng quan sát được để hỗ trợ chẩn đoán.

## 6. Quyền truy cập và đặc điểm của hệ thống tệp

Cùng một chương trình Java có thể hoạt động khác nhau khi thư mục dữ liệu được đặt trên các hệ thống tệp khác nhau. Các yếu tố sau thường ảnh hưởng trực tiếp đến ứng dụng:

**Quyền truy cập và ACL.** Hệ thống tệp có thể dùng mô hình quyền POSIX, ACL kiểu Windows hoặc cơ chế khác. Tài khoản chạy JVM phải có quyền truy cập thư mục cha và quyền đọc, ghi, tạo, đổi tên hoặc xóa tệp tương ứng. Có quyền ghi tệp chưa chắc đã có quyền xóa hoặc đổi tên trong thư mục cha.

**Mount read-only.** Một volume có thể được gắn ở chế độ chỉ đọc. Khi đó, ứng dụng vẫn có thể đọc nhưng thao tác ghi, tạo tệp hoặc đổi tên sẽ thất bại. Không nên giả định rằng thư mục tồn tại đồng nghĩa có thể ghi vào đó.

**Phân biệt chữ hoa và chữ thường.** Một số hệ thống tệp phân biệt `Report.txt` và `report.txt`; một số cấu hình khác xem chúng là cùng tên dù vẫn giữ nguyên kiểu chữ khi hiển thị. Không nên tạo các tên chỉ khác nhau ở chữ hoa/chữ thường nếu dữ liệu cần di chuyển giữa nhiều nền tảng.

**Quy tắc tên và ký tự.** Ký tự hợp lệ, độ dài tên thành phần và độ dài đường dẫn phụ thuộc hệ thống tệp, hệ điều hành và cấu hình. Tên tệp do người dùng cung cấp cần được kiểm tra và chuyển thành tên an toàn trước khi ghép vào thư mục dữ liệu.

**Liên kết tượng trưng.** Một đường dẫn có thể đi qua symbolic link để đến vị trí khác, thậm chí đến một file store khác. `normalize()` chỉ xử lý thành phần đường dẫn về mặt cú pháp; nó không phát hiện đường dẫn bị chuyển hướng bởi symbolic link. Nếu ứng dụng có ranh giới bảo mật theo thư mục, cần cân nhắc đường dẫn thực, quyền truy cập và nguy cơ thay đổi liên kết giữa lúc kiểm tra và lúc mở tệp.

**Hệ thống tệp mạng.** NFS, SMB và các dịch vụ lưu trữ từ xa có thể có độ trễ, cache, lỗi kết nối và ngữ nghĩa khóa hoặc đồng bộ khác với ổ cục bộ. Cùng một lời gọi Java không đồng nghĩa với cùng một bảo đảm ở mọi backend.

**Container và mount namespace.** Trong container, đường dẫn `/data` có thể là bind mount từ máy chủ, một volume do nền tảng điều phối hoặc lớp lưu trữ tạm. Cùng một chuỗi đường dẫn trong container và trên máy chủ có thể trỏ tới các vị trí khác nhau. Khi triển khai, cần xác minh mount thực tế bên trong namespace của tiến trình ứng dụng.

## 7. Áp dụng vào thiết kế lưu trữ dữ liệu bền vững

Khi thiết kế module lưu trữ bằng tệp, hãy xác định rõ vị trí dữ liệu và các ranh giới có thể gặp:

1. **Chọn thư mục dữ liệu có chủ đích.** Dùng cấu hình hoặc thư mục dữ liệu dành cho ứng dụng, tránh phụ thuộc vào thư mục làm việc hiện tại. Tạo thư mục khi cần và kiểm tra quyền truy cập.
2. **Xác minh volume chứa dữ liệu.** Khi triển khai trên máy chủ hoặc container, kiểm tra mount và file store thực tế. Không suy ra vị trí vật lý chỉ từ tên đường dẫn.
3. **Tạo tệp tạm cạnh tệp đích.** Điều này giúp thao tác rename ở cùng hệ thống tệp và tăng khả năng dùng `ATOMIC_MOVE`.
4. **Xử lý dung lượng và lỗi.** Dùng số liệu dung lượng như tín hiệu tham khảo, đồng thời xử lý `IOException`, lỗi quyền, read-only, hết dung lượng và lỗi thiết bị.
5. **Xác định ngữ nghĩa đồng thời.** Không giả định khóa tệp hoạt động giống nhau trên mọi hệ thống tệp. Kiểm thử với đúng loại volume và số lượng tiến trình sẽ chạy.
6. **Thiết kế backup theo ranh giới riêng.** Backup thường được sao chép sang một volume hoặc hệ thống lưu trữ khác để giảm rủi ro mất cùng lúc với dữ liệu chính. Sao chép qua ranh giới không phải một lần rename nguyên tử; cần xác minh bản sao và quy trình khôi phục.
7. **Kiểm thử trong môi trường triển khai.** Thử volume read-only, thiếu dung lượng, mất kết nối ổ mạng, mount chưa sẵn sàng, đổi tên qua ranh giới file store và khởi động lại sau lỗi.

Một nguyên tắc hữu ích là coi đường dẫn dữ liệu như một cấu hình triển khai có ý nghĩa vận hành. Đường dẫn phải được xác định, kiểm tra và quan sát được; ứng dụng phải báo lỗi rõ khi backend lưu trữ không đáp ứng yêu cầu.

## 8. Những nhầm lẫn thường gặp

**“Một ký tự ổ đĩa tương ứng một ổ cứng.”** Không nhất thiết. `C:` có thể là volume logic, volume ảo hoặc lớp lưu trữ được ánh xạ từ thiết bị khác.

**“Một thư mục luôn thuộc cùng hệ thống tệp với thư mục cha.”** Không đúng. Một volume khác có thể được gắn vào thư mục con, tạo ra ranh giới file system ngay giữa cây đường dẫn.

**“Đường dẫn tuyệt đối cho biết thiết bị lưu trữ.”** Không đúng. Đường dẫn tuyệt đối chỉ xác định vị trí trong không gian tên của tiến trình. Cần hỏi hệ điều hành hoặc `FileStore` để biết vùng lưu trữ chứa nó.

**“Hai đường dẫn có chung tiền tố thì có thể rename nguyên tử.”** Không đúng. Tiền tố chuỗi không phản ánh mount boundary. Cần đặt tệp tạm cạnh đích và yêu cầu thao tác nguyên tử từ provider.

**“Còn dung lượng trống nghĩa là chắc chắn ghi được.”** Không đúng. Quota, thay đổi đồng thời, metadata, quyền và lỗi thiết bị đều có thể làm thao tác ghi thất bại.

**“Java NIO che giấu mọi khác biệt của hệ thống tệp.”** Không đúng. NIO cung cấp API thống nhất ở mức thao tác, nhưng quyền, mount, độ bền, khóa, atomic move và hành vi của hệ thống tệp vẫn phụ thuộc nền tảng.

## 9. Checklist khảo sát nơi lưu dữ liệu

Trước khi đưa một cơ chế lưu trữ tệp vào vận hành, hãy trả lời các câu hỏi sau:

- Đường dẫn dữ liệu được cấu hình ở đâu và được phân giải từ thư mục nào?
- Volume dự kiến đã được gắn đúng vị trí trong namespace của tiến trình chưa?
- File store chứa thư mục dữ liệu là gì? Loại và dung lượng khả dụng có phù hợp không?
- Tiến trình có đủ quyền tạo, đọc, ghi, đổi tên và xóa tệp không?
- Tệp tạm có được tạo trên cùng file store với tệp đích không?
- Provider có hỗ trợ `ATOMIC_MOVE` trong môi trường triển khai không?
- Hệ thống tệp có read-only, quota, giới hạn tên hoặc quy tắc phân biệt chữ hoa/chữ thường đặc biệt không?
- Nếu volume mạng mất kết nối hoặc container khởi động trước khi mount sẵn sàng, ứng dụng sẽ phản ứng thế nào?
- Backup nằm ở đâu, có tách biệt với volume chính không và đã thử khôi phục chưa?

Các câu hỏi này giúp phát hiện lỗi cấu hình trước khi chúng trở thành lỗi mất dữ liệu. Đặc biệt, cần kiểm tra trong chính môi trường chạy JVM, bởi mount namespace, tài khoản, quyền và đường dẫn của tiến trình có thể khác với môi trường của người quản trị.

## Kết luận

Thiết bị lưu trữ cung cấp năng lực lưu khối dữ liệu; phân vùng hoặc volume chia vùng lưu trữ logic; hệ thống tệp tổ chức byte thành tệp và thư mục; điểm gắn đưa hệ thống tệp vào không gian tên mà ứng dụng truy cập. Java làm việc chủ yếu qua `Path`, `FileSystem`, `Files` và `FileStore`, nhưng các bảo đảm thực tế vẫn chịu ảnh hưởng của mount, quyền, loại hệ thống tệp và backend lưu trữ. Hiểu rõ các ranh giới này giúp đặt tệp tạm đúng chỗ, xử lý di chuyển nguyên tử, dự đoán lỗi dung lượng và xây dựng quy trình backup, khôi phục đáng tin cậy.
