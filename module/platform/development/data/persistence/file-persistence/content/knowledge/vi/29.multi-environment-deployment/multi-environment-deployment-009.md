# Kiểm tra hạn mức dung lượng, quyền và tùy chọn gắn vùng lưu trữ

Một ứng dụng Java có thể chạy đúng trên máy phát triển nhưng thất bại ngay khi triển khai vì vùng lưu trữ được gắn khác dự kiến. Container có thể ghi nhầm vào writable layer thay vì persistent volume; service account có thể đọc được thư mục nhưng không tạo hoặc đổi tên file; filesystem có thể còn dung lượng tổng nhưng quota của user hoặc project đã hết; volume có thể được mount read-only hoặc không hỗ trợ atomic move theo cách storage engine cần.

Với file persistence, kiểm tra cấu hình lưu trữ phải diễn ra trước khi ứng dụng nhận write request. Việc kiểm tra cần bao gồm dung lượng khả dụng, quota và inode, quyền của đúng process identity, khả năng thực hiện các thao tác file thực tế, danh tính filesystem/volume và các tùy chọn mount ảnh hưởng đến semantics. Các giá trị như `Files.isWritable()` hay `FileStore.getUsableSpace()` hữu ích để chẩn đoán, nhưng không thay thế việc thử thao tác và xử lý lỗi trong lúc chạy.

Bài viết này trình bày cách thiết kế storage preflight cho nhiều môi trường Java: máy cá nhân, VM, container, Kubernetes, filesystem cục bộ và network filesystem. Ta sẽ xây dựng một validator dùng `Path`, `Files`, `FileStore` và `FileChannel`, sau đó kết hợp với quota monitoring, quyền POSIX/ACL, volume marker, mount options, readiness check và failure testing. Mục tiêu là bảo đảm ứng dụng đang ghi đúng vùng lưu trữ đã cấu hình, bằng đúng quyền và với đủ headroom cho các thao tác bền vững.

## 1. Vì sao phải kiểm tra vùng lưu trữ khi khởi động?

Một storage root thường được truyền qua cấu hình như `/var/lib/app-data`, `D:\app-data` hoặc một mount path trong container. Cùng một đường dẫn có thể trỏ tới những loại storage rất khác nhau tùy môi trường:

- Thư mục trên filesystem cục bộ của máy phát triển.
- Virtual disk của VM.
- Writable layer tạm thời của container.
- Persistent volume được orchestration system gắn vào.
- NFS/SMB share được mount từ máy khác.
- Filesystem do FUSE hoặc một storage gateway cung cấp.

Tên đường dẫn giống nhau không có nghĩa semantics giống nhau. Một môi trường có thể hỗ trợ `ATOMIC_MOVE`, file locking và `force()` như mong đợi; môi trường khác có thể từ chối atomic move, có caching khác biệt hoặc không cung cấp lock liên tiến trình đúng với protocol của ứng dụng.

Nếu chỉ kiểm tra `Files.exists(root)` rồi bắt đầu phục vụ request, ứng dụng có thể:

- Tự tạo một thư mục mới trên container layer khi volume thật chưa được mount.
- Ghi vào filesystem read-only.
- Chạm quota trước khi hết dung lượng vật lý.
- Không tạo được file tạm trong lúc safe replace.
- Không đổi tên file atomically trong cùng vùng lưu trữ.
- Không xóa file cũ vì quyền directory thiếu.
- Không lấy được lock hoặc nhiều replica cùng ghi vào một store.
- Không đủ dung lượng để compaction giữ đồng thời input và output.

Storage preflight phát hiện các lỗi có thể kiểm tra trước khi nhận ghi. Nó không thể bảo đảm dung lượng sẽ không hết sau đó, vì quota, free space và quyền có thể thay đổi trong lúc ứng dụng đang chạy. Runtime error handling và monitoring vẫn bắt buộc.

## 2. Lập hợp đồng lưu trữ cho từng môi trường

Trước khi viết validator, xác định storage contract. Không nên để code tự đoán volume mong muốn từ một đường dẫn mặc định.

Một contract có thể gồm:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| storageRoot | `/var/lib/orders` | Thư mục gốc dữ liệu của ứng dụng. |
| expectedVolumeId | `orders-prod-data-v3` | Marker do provisioning tạo để nhận diện volume. |
| expectedStoreTypes | `ext4`, `xfs` | Các filesystem type được triển khai cho phép. |
| minimumUsableBytes | 20 GiB | Headroom tối thiểu khi khởi động. |
| requiredOperations | create, write, force, rename, delete | Những thao tác storage engine cần. |
| requireAtomicMove | `true` | Safe replace cần atomic move trong cùng filesystem. |
| requireFileLock | `true` | Cần khóa writer theo protocol. |
| allowedSymlinkPolicy | reject | Không chấp nhận storage root là symlink ngoài dự kiến. |
| expectedAccess | read/write/create/delete | Quyền cần có của service identity. |
| backupRoot | `/mnt/backup/orders` | Vùng backup độc lập theo failure domain. |

Các giá trị thực tế phải đến từ cấu hình triển khai đã được quản lý. Không hard-code một filesystem type chung cho mọi môi trường nếu môi trường phát triển, staging và production được phép dùng loại filesystem khác nhau.

### 2.1. Phân biệt cấu hình với phát hiện thực tế

Validator nên thu thập hai nhóm dữ liệu:

- **Expected:** storage root, volume marker, filesystem type allowlist, minimum headroom, operation requirements.
- **Observed:** real path, `FileStore.name()`, `FileStore.type()`, read-only flag, total space, usable space, attribute views và kết quả operation probe.

So sánh hai nhóm để phát hiện drift. Log cả expected và observed nhưng không ghi secret hoặc credential. Không dùng `FileStore.name()` làm volume ID duy nhất vì giá trị này có thể khác theo OS, provider, container runtime hoặc cách mount.

## 3. Kiểm tra dung lượng khả dụng và quota

Java NIO cung cấp thông tin dung lượng qua `FileStore`:

~~~java
FileStore store = Files.getFileStore(storageRoot);
long total = store.getTotalSpace();
long usable = store.getUsableSpace();
long unallocated = store.getUnallocatedSpace();
boolean readOnly = store.isReadOnly();
~~~

Ba số liệu dung lượng có ý nghĩa khác nhau:

| API | Ý nghĩa sử dụng | Lưu ý |
|---|---|---|
| `getTotalSpace()` | Tổng dung lượng filesystem mà provider báo cáo. | Có thể là dung lượng của cả volume, không phải quota riêng của ứng dụng. |
| `getUsableSpace()` | Dung lượng provider báo là có thể sử dụng cho JVM. | Có thể phản ánh quyền/quota trên một số hệ thống, nhưng không bảo đảm phản ánh mọi user/group/project/container quota. |
| `getUnallocatedSpace()` | Dung lượng chưa được cấp phát trên filesystem theo provider. | Không nhất thiết là dung lượng process có thể dùng. |

Hãy dùng `getUsableSpace()` như một tín hiệu headroom ban đầu, đồng thời kiểm tra quota ở cấp hệ điều hành hoặc storage platform. Không suy ra quota còn lại bằng `total - used` nếu không biết quota scope.

### 3.1. Dung lượng vật lý không đồng nghĩa quota còn trống

Một volume có thể còn 100 GiB free nhưng user chạy JVM chỉ còn quota 2 GiB. Tương tự, một project directory có thể có project quota, container có ephemeral-storage limit hoặc PVC có giới hạn riêng. Khi ghi vượt quota, thao tác có thể thất bại với lỗi tương tự hết dung lượng dù `getUsableSpace()` vẫn báo nhiều byte.

Các quota cần xem xét:

- User quota: giới hạn theo UID/user.
- Group quota: giới hạn theo group/GID.
- Project/directory quota: giới hạn theo cây thư mục hoặc project ID.
- Container ephemeral storage: giới hạn writable layer và các thư mục ephemeral được runtime tính.
- Persistent volume quota: giới hạn do CSI/backend/storage platform áp dụng.
- Network storage quota: giới hạn trên server hoặc share.

Java NIO không có API portable để đọc mọi loại quota. Dùng telemetry/agent của OS, container runtime, CSI driver hoặc storage platform để theo dõi chúng. Ghi lại loại quota, scope và đơn vị đo để tránh so sánh nhầm.

### 3.2. Tính headroom theo workload, không chỉ theo file hiện tại

Một file store có thể cần thêm nhiều dung lượng tạm trong lúc cập nhật. Ví dụ compaction có thể phải giữ input runs và output runs cùng lúc; snapshot có thể tạo generation mới trước khi manifest được publish; backup có thể staging file trước khi upload.

Một cách lập budget:

\[
requiredHeadroom =
peakCompactionOutput +
snapshotStaging +
backupStaging +
journalGrowth +
recoveryReserve +
safetyReserve
\]

Các thành phần phải được tính theo concurrency tối đa và có tính đến phần dùng chung. Nếu snapshot và compaction có thể chạy đồng thời, không dùng dung lượng peak của từng job riêng lẻ mà bỏ qua tổng peak khi chạy cùng lúc.

Nên có:

- Minimum headroom để service được phép khởi động.
- Warning threshold để giảm concurrency hoặc cảnh báo.
- Critical threshold để từ chối job tạo dữ liệu tạm lớn.
- Emergency reserve dành cho journal recovery, manifest và thao tác cleanup.

Không dùng hết phần reserve để nhận write mới. Nếu storage không còn đủ chỗ để commit metadata hoặc recover, ứng dụng có thể rơi vào trạng thái khó khôi phục.

### 3.3. Free space là ảnh chụp tại một thời điểm

Kiểm tra `getUsableSpace()` rồi mới ghi không loại bỏ race giữa check và write:

1. Process A thấy còn 5 GiB.
2. Process B ghi 4 GiB.
3. Process A bắt đầu tạo output 3 GiB.
4. Write của A thất bại giữa chừng.

Đây là TOCTOU (time-of-check to time-of-use). Dùng kiểm tra headroom để quyết định admission/concurrency, nhưng luôn xử lý `IOException`/`FileSystemException` khi ghi, force, rename hoặc tạo file. Không coi preflight là reservation dung lượng.

### 3.4. Theo dõi inode và số lượng file

Filesystem có thể hết inode trước khi hết byte. Điều này thường gặp khi ứng dụng tạo rất nhiều file segment nhỏ, temp file, checkpoint, lock file hoặc backup chunk.

Java `FileStore` không cung cấp API portable để đọc số inode còn lại. Trên Linux, có thể theo dõi inode bằng hệ thống metrics hoặc công cụ như `df -i`; quota inode cũng cần được giám sát riêng. Với Windows và các storage backend khác, dùng công cụ tương ứng của volume/provider.

Ngoài inode, theo dõi:

- Số file trong data directory.
- Số temp/orphan file.
- Số segment chưa cleanup.
- Số generation đang bị reader pin.
- Số file trong backup chain.
- Tốc độ tạo file so với tốc độ cleanup.

Một hệ thống có đủ byte nhưng hết inode vẫn có thể không tạo được manifest hoặc temp file.

## 4. Kiểm tra quyền bằng đúng service identity

Quyền truy cập phụ thuộc user, group, ACL, mount option và security policy của process đang chạy. Kiểm tra dưới tài khoản quản trị viên rồi triển khai dưới service account khác không chứng minh ứng dụng có đủ quyền.

### 4.1. Quyền cần có trên directory

Với POSIX filesystem:

| Quyền | Tác động |
|---|---|
| Read (r) trên directory | Liệt kê tên entry trong thư mục. |
| Write (w) trên directory | Tạo, xóa hoặc đổi tên directory entry khi kết hợp quyền cần thiết. |
| Execute/search (x) trên directory | Traverse và truy cập entry theo tên. |
| Read/write trên data file | Đọc hoặc cập nhật nội dung file. |

Một ứng dụng có thể ghi vào file hiện có nhưng không tạo được file tạm nếu thiếu write/execute trên directory. Safe replace cũng cần quyền rename và xóa file cũ. Vì vậy, quyền đọc/ghi file hiện tại chưa đủ để chứng minh storage root dùng được.

Trên Windows, quyền được kiểm soát qua ACL. Service identity cần quyền phù hợp cho create/write/rename/delete trên directory và file. Không giả định POSIX mode bits có thể biểu diễn đầy đủ Windows ACL.

### 4.2. Kiểm tra thuộc tính POSIX và ACL

Có thể kiểm tra provider hỗ trợ attribute view nào:

~~~java
FileStore store = Files.getFileStore(storageRoot);
boolean posix = store.supportsFileAttributeView("posix");
boolean acl = store.supportsFileAttributeView("acl");
~~~

Nếu có POSIX view:

~~~java
Set<PosixFilePermission> permissions =
        Files.getPosixFilePermissions(storageRoot);
~~~

Nếu có ACL view:

~~~java
AclFileAttributeView aclView =
        Files.getFileAttributeView(storageRoot, AclFileAttributeView.class);
if (aclView != null) {
    List<AclEntry> entries = aclView.getAcl();
}
~~~

Các đoạn trên chỉ đọc metadata quyền. Chúng không tự chứng minh rằng process có thể thực hiện mọi thao tác cần thiết. ACL có thể có inheritance, deny entry, group membership hoặc policy bên ngoài mà một phép kiểm tra đơn giản không mô tả hết.

### 4.3. Vì sao `Files.isWritable()` chưa đủ?

`Files.isReadable()`, `Files.isWritable()` và `Files.isExecutable()` là các phép kiểm tra hữu ích, nhưng kết quả chỉ phản ánh access check tại thời điểm gọi và có thể thay đổi ngay sau đó. Chúng cũng không kiểm tra được toàn bộ chuỗi thao tác của storage engine.

Ví dụ `Files.isWritable(root)` có thể trả true, nhưng:

- Quota đã hết khi tạo file mới.
- Directory bị remount read-only sau phép kiểm tra.
- ACL không cho rename hoặc delete.
- Provider từ chối `ATOMIC_MOVE`.
- File lock không hoạt động theo semantics cần thiết.

Hãy thử thao tác thật trong một probe directory được kiểm soát, đồng thời vẫn xử lý lỗi trong hoạt động bình thường.

### 4.4. Không dùng quyền quá rộng để sửa lỗi

Không giải quyết lỗi permission bằng cách cấp `777` cho toàn bộ data directory. Quyền rộng làm tăng khả năng process khác sửa, thay thế hoặc xóa dữ liệu. Cấu hình quyền theo service user/group:

- Directory data chỉ cho service identity và nhóm vận hành cần thiết.
- File mới kế thừa mode/ACL mong muốn.
- Backup credentials chỉ có quyền cần thiết với backup target.
- Không lưu file executable trong vùng dữ liệu.
- Không để user không tin cậy có quyền ghi vào parent directory.

Kiểm tra `umask`, group ownership, ACL inheritance và `runAsUser`/`runAsGroup` trong môi trường triển khai. Nếu dùng `fsGroup`, xác minh CSI driver và volume có áp dụng group ownership/permission như dự kiến.

## 5. Kiểm tra thao tác file thực tế

Storage preflight nên kiểm tra đúng các thao tác mà protocol cần. Với một store dùng safe replace và journal, probe có thể gồm:

1. Tạo file mới trong storage root.
2. Ghi byte.
3. Gọi `FileChannel.force(true)`.
4. Đổi tên file trong cùng directory với `ATOMIC_MOVE` nếu protocol yêu cầu.
5. Đọc lại nội dung sau rename.
6. Xóa file probe.
7. Kiểm tra lock capability nếu ứng dụng dựa vào `FileLock`.

Probe phải dùng tên ngẫu nhiên, không đụng đến file dữ liệu thật, không ghi secret và phải dọn file sau khi hoàn tất. Nếu cleanup thất bại, ghi rõ đường dẫn probe còn lại để vận hành xử lý theo policy.

### 5.1. Java startup validator

Ví dụ dưới đây dùng Java 17. Nó yêu cầu storage root đã được provisioning trước, kiểm tra read-only/headroom và thử create/write/force/atomic move/read/delete trong chính directory đó.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

record StorageReport(
        Path realRoot,
        String storeName,
        String storeType,
        long totalBytes,
        long usableBytes,
        boolean atomicMoveSupported) {}

final class StoragePreflight {
    static StorageReport validate(
            Path configuredRoot,
            long minimumUsableBytes,
            boolean requireAtomicMove) throws IOException {

        if (minimumUsableBytes < 0) {
            throw new IllegalArgumentException(
                    "minimumUsableBytes must be non-negative");
        }

        Path absoluteRoot = configuredRoot.toAbsolutePath().normalize();
        if (Files.isSymbolicLink(absoluteRoot)) {
            throw new IOException("Storage root must not be a symlink");
        }
        if (!Files.isDirectory(absoluteRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Storage root is missing or is not a directory: " + absoluteRoot);
        }

        Path realRoot = absoluteRoot.toRealPath();
        FileStore store = Files.getFileStore(realRoot);
        if (store.isReadOnly()) {
            throw new IOException("Storage filesystem is read-only: " + realRoot);
        }

        long usableBytes = store.getUsableSpace();
        if (usableBytes < minimumUsableBytes) {
            throw new IOException(
                    "Insufficient usable space: " + usableBytes
                    + " bytes; required at least " + minimumUsableBytes);
        }

        boolean atomicMove = probeWriteForceMoveDelete(realRoot);
        if (requireAtomicMove && !atomicMove) {
            throw new IOException(
                    "Storage provider does not support required ATOMIC_MOVE");
        }

        return new StorageReport(
                realRoot,
                store.name(),
                store.type(),
                store.getTotalSpace(),
                usableBytes,
                atomicMove);
    }

    private static boolean probeWriteForceMoveDelete(Path root)
            throws IOException {
        Path source = Files.createTempFile(root, ".storage-probe-", ".tmp");
        Path target = root.resolve(source.getFileName() + ".renamed");

        try {
            try (FileChannel channel = FileChannel.open(
                    source, StandardOpenOption.WRITE)) {
                ByteBuffer bytes = ByteBuffer.wrap(
                        new byte[] {0x53, 0x54, 0x4F, 0x52, 0x45});
                while (bytes.hasRemaining()) {
                    int written = channel.write(bytes);
                    if (written <= 0) {
                        throw new IOException("Probe write made no progress");
                    }
                }
                channel.force(true);
            }

            try {
                Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException unsupported) {
                return false;
            }

            try (FileChannel channel = FileChannel.open(
                    target, StandardOpenOption.READ)) {
                ByteBuffer actual = ByteBuffer.allocate(5);
                while (actual.hasRemaining()) {
                    int count = channel.read(actual);
                    if (count <= 0) {
                        throw new IOException(
                                "Probe read ended before all bytes were returned");
                    }
                }
                byte[] expected = new byte[] {
                        0x53, 0x54, 0x4F, 0x52, 0x45
                };
                if (!java.util.Arrays.equals(actual.array(), expected)) {
                    throw new IOException("Probe read-back mismatch");
                }
            }
            return true;
        } finally {
            Files.deleteIfExists(source);
            Files.deleteIfExists(target);
        }
    }
}
~~~

Đây là probe tối thiểu, không phải bằng chứng tuyệt đối về durability khi mất điện. `force(true)` xác minh provider chấp nhận thao tác force trong điều kiện hiện tại; nó không chứng minh controller, hypervisor, network server hoặc thiết bị vật lý luôn tôn trọng mọi write ordering. Java NIO cũng không có thao tác directory fsync portable cho mọi provider.

Đoạn code không tự tạo storage root. Đây là chủ ý: nếu mount dự kiến chưa xuất hiện, `Files.createDirectories()` có thể tạo thư mục trên filesystem cha (ví dụ container writable layer), khiến ứng dụng tưởng đang ghi persistent volume. Hãy provisioning/mount trước, xác minh volume identity rồi mới tạo các thư mục con thuộc ứng dụng.

`StorageReport` trả về thông tin quan sát được; lớp cấu hình phía trên cần so sánh `storeType` với allowlist của môi trường và gọi `verifyVolumeMarker()` với ID mong đợi. Ví dụ giữ phần policy ở caller để cùng validator có thể dùng trên các môi trường có filesystem type khác nhau.

Trong production, bọc cleanup để nếu xóa probe thất bại thì log cả lỗi chính và lỗi cleanup; không che mất lỗi ban đầu. Chạy probe dưới đúng UID/GID hoặc Windows service account của ứng dụng.

### 5.2. Kiểm tra lock capability

Nếu storage protocol dùng `FileLock`, có thể thử lấy lock trên một file probe riêng:

~~~java
Path lockProbe = Files.createTempFile(realRoot, ".lock-probe-", ".tmp");
try {
    try (FileChannel channel = FileChannel.open(
            lockProbe,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        try (var lock = channel.tryLock()) {
            if (lock == null) {
                throw new IOException("Could not acquire storage probe lock");
            }
        }
    }
} finally {
    Files.deleteIfExists(lockProbe);
}
~~~

Probe trên chỉ chứng minh process hiện tại lấy được lock trên file thử nghiệm. Nó không chứng minh hai process trên hai node sẽ quan sát lock giống nhau trên network filesystem. Nếu deployment cho phép nhiều writer process, cần integration test đa process/đa node trên đúng loại volume và mount options. `FileLock` cũng không thay thế fencing token khi có lease hoặc worker cũ có thể sống lại.

`FileLock` thường có tính advisory và semantics phụ thuộc provider/OS. Hai thread hoặc channel trong cùng JVM có thể gặp `OverlappingFileLockException` thay vì chờ như hai process độc lập. Probe một process vì thế chỉ kiểm tra được khả năng cơ bản; test ownership phải mở cùng lock path từ các subprocess độc lập và xác minh process thứ hai không thể ghi khi process thứ nhất giữ lock.

### 5.3. Probe phải được kiểm soát

Không chạy probe liên tục mỗi request. Một lần startup và kiểm tra định kỳ nhẹ là đủ. Dùng prefix riêng, giới hạn số probe đồng thời, cleanup sau mỗi lần và không xóa file chỉ dựa trên tên prefix nếu không xác minh ownership. Nếu nhiều replica dùng chung volume, probe file nên có UUID để tránh va chạm.

## 6. Nhận diện đúng mount và volume

Một trong những lỗi triển khai nguy hiểm nhất là mount không xuất hiện nhưng thư mục mount point vẫn tồn tại. Ứng dụng tạo file ở đó và chạy bình thường; dữ liệu nằm trên filesystem cha và biến mất khi container bị thay thế.

### 6.1. Kiểm tra filesystem chứa storage root

Sau khi resolve storage root, gọi:

~~~java
Path realRoot = configuredRoot.toRealPath();
FileStore store = Files.getFileStore(realRoot);
System.out.println("root=" + realRoot);
System.out.println("storeName=" + store.name());
System.out.println("storeType=" + store.type());
System.out.println("readOnly=" + store.isReadOnly());
~~~

Ghi các giá trị này trong startup diagnostics. So sánh `store.type()` với allowlist nếu deployment có contract rõ. Tuy nhiên, tên và type không luôn đủ để phân biệt hai volume khác nhau cùng filesystem type.

Probe ở phần trước đổi tên sang một target chưa tồn tại. Nếu storage protocol thay thế một manifest/pointer đã tồn tại, cần kiểm thử riêng thao tác `ATOMIC_MOVE` với target hiện hữu và option `REPLACE_EXISTING` trên đúng provider. Hành vi khi target tồn tại có thể phụ thuộc implementation; không suy ra từ phép thử rename cơ bản.

### 6.2. Dùng volume marker do provisioning tạo

Có thể đặt một marker cố định trên volume trong bước provisioning, ví dụ `.storage-volume-id` với nội dung `orders-prod-data-v3`. Ứng dụng chỉ đọc và so sánh marker với `expectedVolumeId` từ cấu hình.

~~~java
static void verifyVolumeMarker(Path root, String expectedId)
        throws IOException {
    Path marker = root.resolve(".storage-volume-id");
    if (!Files.isRegularFile(marker, LinkOption.NOFOLLOW_LINKS)
            || Files.isSymbolicLink(marker)) {
        throw new IOException("Storage volume marker is missing or invalid");
    }

    if (Files.size(marker) > 256) {
        throw new IOException("Storage volume marker is unexpectedly large");
    }
    String actual = Files.readString(
            marker, java.nio.charset.StandardCharsets.UTF_8).trim();
    if (!expectedId.equals(actual)) {
        throw new IOException(
                "Unexpected storage volume: expected " + expectedId
                + " but found " + actual);
    }
}
~~~

Marker cần được tạo bởi provisioning/administrator và có quyền ghi hạn chế. Ứng dụng không được tự tạo marker khi thiếu, vì điều đó sẽ biến một mount sai thành mount “hợp lệ”. Marker giúp nhận diện volume logic; kết hợp nó với mount configuration và `FileStore` để tăng độ tin cậy.

### 6.3. Kiểm tra path và symlink

Storage root nên nằm dưới một cây thư mục do administrator kiểm soát. Nếu root hoặc ancestor có thể bị user không tin cậy thay thế bằng symlink, attacker có thể chuyển write sang vị trí khác.

Các nguyên tắc:

- Chuẩn hóa đường dẫn cấu hình bằng `toAbsolutePath().normalize()`.
- Kiểm tra root tồn tại và là directory theo policy.
- Resolve real path trước khi dùng.
- Reject symlink ở root nếu contract không cho phép.
- Không nối user input trực tiếp thành path file.
- Khi tạo file con, kiểm tra path vẫn nằm dưới real root.
- Hạn chế quyền ghi trên parent directory.

`normalize()` chỉ xử lý thành phần `.` và `..`; nó không giải quyết symlink. `toRealPath()` resolve đường dẫn trên filesystem nhưng vẫn có thể có race nếu attacker có quyền thay đổi directory. Với threat model có attacker ghi được vào parent directory, cần thiết kế quyền directory an toàn và cân nhắc `SecureDirectoryStream` khi provider hỗ trợ.

## 7. Tùy chọn mount ảnh hưởng đến file persistence

Mount options có thể thay đổi khả năng ghi, bảo mật, hiệu năng và semantics của filesystem. Chúng cần được xem như một phần của storage contract.

Java NIO không cung cấp API portable để liệt kê toàn bộ mount options. Đọc chúng từ cấu hình triển khai hoặc công cụ quản trị OS/storage platform, rồi đối chiếu với contract. `FileStore.name()` và `FileStore.type()` không cho biết đầy đủ các option như `noexec`, `nosuid`, caching hay NFS lock behavior.

### 7.1. Read-only và read-write

- `ro`: filesystem read-only. Ứng dụng không thể tạo journal, temp file, manifest hoặc lock file.
- `rw`: filesystem cho phép ghi ở cấp mount; quyền user/ACL và quota vẫn có thể từ chối.

Đừng suy luận rằng `rw` đồng nghĩa service account có quyền ghi. Cũng không chỉ dựa vào `FileStore.isReadOnly()`; hãy chạy operation probe.

### 7.2. Tùy chọn bảo mật cho vùng dữ liệu

Trên Linux, với volume chỉ chứa dữ liệu, các tùy chọn như `nodev`, `nosuid` và `noexec` thường giảm bề mặt tấn công:

- `nodev`: không diễn giải device node trong mount như thiết bị.
- `nosuid`: bỏ qua setuid/setgid bit khi thực thi.
- `noexec`: không cho thực thi binary trực tiếp từ filesystem đó.

Chỉ bật theo policy của ứng dụng và nền tảng. `noexec` phù hợp với data-only directory; nếu ứng dụng cố ý chạy plugin hoặc script từ volume thì thiết kế đó cần được xem xét riêng. Không cần cấp execute bit cho file dữ liệu chỉ vì Java cần truy cập directory.

### 7.3. atime và hiệu năng

`noatime`, `relatime` và các biến thể kiểm soát cập nhật access time. Chúng có thể giảm metadata write khi đọc nhiều file. Chúng không thay thế `force()` và không quyết định commit protocol. Chọn theo workload và chính sách hệ thống; không xem atime là bằng chứng một file đã được đọc hoặc backup.

### 7.4. sync/async và write durability

Một số filesystem có mount option ảnh hưởng cách ghi đồng bộ hoặc cache. Không dựa vào `sync` để thay thế `FileChannel.force()` hoặc write ordering của storage engine. `sync` có thể làm giảm throughput đáng kể và semantics còn phụ thuộc filesystem, kernel, server và thiết bị.

Thiết kế phải chủ động force dữ liệu/metadata theo protocol. Mount option là một phần môi trường thực thi cần kiểm thử, không phải shortcut thay thế durability design.

### 7.5. Network filesystem

NFS, SMB và filesystem gateway có thể có:

- Client-side caching.
- Server-side write cache.
- Lock manager hoặc lock semantics phụ thuộc phiên bản/cấu hình.
- Atomic rename khác với filesystem cục bộ.
- Độ trễ và lỗi mạng có thể làm syscall chờ lâu.
- Quota được áp dụng ở server.

Không mặc định `FileLock`, `ATOMIC_MOVE`, `force()` hoặc visibility giữa nhiều client có cùng semantics với local ext4/XFS/NTFS. Chạy test đa process trên đúng server, protocol version, mount options và failure scenario. Nếu protocol không bảo đảm multi-writer, dùng một writer service hoặc storage backend phù hợp.

## 8. Triển khai trong container và Kubernetes

Trong container, cần phân biệt writable layer, ephemeral volume và persistent volume.

| Loại lưu trữ | Vòng đời | Dùng cho dữ liệu bền vững? |
|---|---|---|
| Container writable layer | Gắn với container instance. | Không nên dùng cho dữ liệu cần tồn tại qua replace/recreate. |
| `emptyDir` | Tồn tại theo vòng đời Pod; có thể dùng disk hoặc memory. | Chỉ dùng staging/cache có thể tạo lại, trừ khi contract chấp nhận mất. |
| PersistentVolumeClaim | Do storage backend quản lý theo lifecycle volume. | Có thể dùng cho data nếu semantics và access mode đáp ứng protocol. |
| `hostPath` | Gắn vào path trên node. | Chỉ dùng khi có policy vận hành chặt chẽ; phụ thuộc node và scheduling. |

### 8.1. Ví dụ cấu hình volume

Một Pod có thể mount PVC vào đúng storage root:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: file-store
      image: example/file-store:1.0
      securityContext:
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: data
          mountPath: /var/lib/file-store
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: file-store-data
~~~

Đây là ví dụ minh họa. `fsGroup` và việc đổi ownership phụ thuộc CSI driver, volume type và cluster policy. Cần kiểm tra quyền thực tế từ trong container dưới đúng UID/GID. Với `readOnlyRootFilesystem`, mọi thư mục ứng dụng cần ghi như data, temp hoặc log phải được mount riêng hoặc chuyển sang destination được quản lý.

### 8.2. Phát hiện mount bị thiếu

Không tự tạo `/var/lib/file-store` nếu PVC chưa được mount. Provisioning nên tạo volume marker; startup validator phải kiểm tra marker, FileStore và operation probe. Nếu marker không khớp, storage root không tồn tại hoặc mount read-only, ứng dụng nên fail startup/readiness theo policy thay vì silently fallback sang writable layer.

### 8.3. Access mode không phải locking protocol

PVC access mode như ReadWriteOnce hoặc ReadWriteMany mô tả cách volume có thể được attach/mount theo semantics của platform. Nó không tự bảo đảm chỉ có một JVM writer. ReadWriteOnce thường nói về một node, không nhất thiết là một process hoặc một Pod; nhiều process trên cùng node vẫn có thể cùng truy cập.

ReadWriteMany cho phép nhiều node mount read-write nếu backend hỗ trợ, nhưng không chứng minh file lock, atomic rename hoặc cache coherence đáp ứng storage protocol. Nếu nhiều replica dùng chung một data directory, cần một writer ownership protocol đã được kiểm thử hoặc tách mỗi replica vào storage root riêng.

### 8.4. Ephemeral storage và staging

Nếu dùng `emptyDir` cho staging, giới hạn ephemeral storage của Pod/node có thể khiến copy/compaction thất bại trước khi persistent volume hết dung lượng. Theo dõi riêng:

- Persistent volume usable space/quota.
- Container writable layer usage.
- `emptyDir` usage.
- Node ephemeral storage.
- Memory-backed volume usage nếu `emptyDir.medium: Memory`.

Không đặt journal hoặc manifest duy nhất trên `emptyDir` nếu dữ liệu phải tồn tại sau khi Pod bị thay thế.

## 9. Quyền và mount trong môi trường Windows

Java NIO che giấu một phần khác biệt hệ điều hành, nhưng không làm permission model trở nên giống nhau.

Trên Windows:

- Kiểm tra service chạy dưới account nào.
- Xác minh ACL của storage root và parent directory.
- Cấp quyền Modify phù hợp cho create/write/rename/delete.
- Kiểm tra volume/drive letter hoặc mounted folder đúng với cấu hình.
- Kiểm tra volume không bị offline hoặc read-only.
- Không dựa vào POSIX permission view nếu provider không hỗ trợ.

Drive mapping của một user interactive có thể không tồn tại trong Windows service session. Dùng volume path/mounted folder được cấu hình cho service identity và kiểm tra từ chính service process.

Với network share, xác minh credential/context mà service sử dụng. Một share mở được trong Explorer dưới user đăng nhập chưa chứng minh service account truy cập được.

## 10. Startup policy: fail fast, degrade hay read-only?

Không phải mọi lỗi storage đều cần cùng phản ứng.

| Điều kiện | Hành vi gợi ý |
|---|---|
| Storage root không tồn tại hoặc volume marker sai | Fail startup; không tạo fallback directory. |
| Filesystem read-only trong service cần ghi | Fail readiness/startup. |
| Thiếu quyền create/write/rename/delete bắt buộc | Fail startup. |
| Atomic move không hỗ trợ nhưng protocol yêu cầu | Fail startup hoặc chọn protocol fallback đã được cấu hình và kiểm thử. |
| Headroom thấp hơn minimum an toàn | Không nhận write/job mới; cảnh báo và xử lý theo policy. |
| Headroom dưới emergency reserve | Từ chối công việc tăng dung lượng; bảo vệ journal/recovery. |
| Backup volume lỗi nhưng data volume còn tốt | Có thể tiếp tục serving nếu backup policy cho phép, nhưng cảnh báo và giới hạn rủi ro. |
| Quota sắp hết | Giảm concurrency/ingest hoặc chuyển trạng thái degraded theo policy. |

Readiness và liveness có mục đích khác nhau. Readiness có thể báo không sẵn sàng khi storage không đáp ứng write contract. Liveness không nên thất bại liên tục chỉ vì disk gần đầy, vì restart loop có thể làm tình hình xấu hơn mà không giải phóng dung lượng. Hãy dùng alert, admission control và remediation cho capacity pressure.

Nếu ứng dụng hỗ trợ read-only mode, chỉ bật khi semantics rõ ràng: không có write path, background compaction hay cleanup nào âm thầm thay đổi storage. Read-only mode vẫn cần xác minh quyền đọc, manifest integrity và recovery state.

## 11. Kiểm tra định kỳ khi ứng dụng đang chạy

Preflight lúc startup không phát hiện mọi thay đổi sau đó. Mount có thể remount read-only, quota có thể bị giảm, volume có thể đầy, ACL có thể thay đổi hoặc network share mất kết nối.

Theo dõi:

| Chỉ số | Nguồn | Mục đích |
|---|---|---|
| usable bytes | `FileStore.getUsableSpace()` | Headroom theo provider. |
| total bytes | `FileStore.getTotalSpace()` | Bối cảnh dung lượng volume. |
| quota bytes/inodes | OS/storage platform | Phát hiện giới hạn user/group/project/PVC. |
| inode free/used | OS metrics | Phát hiện inode exhaustion. |
| write/force errors | Application metrics/logs | Phát hiện runtime failure. |
| atomic move failures | Application metrics | Phát hiện mount/provider drift. |
| permission failures | Application logs | Phát hiện ACL/identity drift. |
| volume identity | Marker + FileStore | Phát hiện mount nhầm/thay thế. |
| temp/orphan bytes | File inventory | Phát hiện cleanup backlog. |

Không chạy một operation probe nặng mỗi vài giây. Dùng metrics rẻ theo chu kỳ; operation probe có kiểm soát có thể chạy khi startup hoặc trong một health check định kỳ thưa, với unique temp name và cleanup.

### 11.1. Phản ứng khi write trả về ENOSPC hoặc quota error

Khi nhận lỗi hết dung lượng/quota:

1. Dừng hoặc giảm admission cho workload có thể tạo thêm file.
2. Giữ journal/manifest và emergency reserve cần cho recovery.
3. Không xóa file current hoặc file được reader/backup tham chiếu.
4. Phân loại lỗi: volume bytes, inode, user/group/project quota hay ephemeral storage.
5. Ghi job ID, stage, path tương đối, requested bytes và filesystem identity vào log.
6. Sau khi vận hành giải phóng hoặc tăng quota, chạy lại validation trước khi resume.

Không tự xóa file dữ liệu cũ chỉ dựa trên tuổi file. Cleanup phải dựa trên manifest references, reader leases, backup catalog và retention policy.

## 12. Kiểm thử storage contract trong CI và deployment

Unit test trên temporary directory kiểm tra logic Java nhưng không mô phỏng được mọi filesystem và mount option. Cần nhiều tầng:

### 12.1. Unit/integration test trên local filesystem

- Storage root không tồn tại: validator fail theo policy.
- Root là file thay vì directory: validator fail.
- Root là symlink khi policy reject: validator fail.
- Usable space dưới minimum: validator fail.
- Read-only filesystem: validator fail.
- Create/write/force/rename/read/delete probe thành công.
- `ATOMIC_MOVE` unsupported: fail nếu bắt buộc.
- Probe file được cleanup sau thành công và thất bại.
- Volume marker thiếu hoặc sai: validator fail.

### 12.2. Test bằng service identity thật

Chạy test dưới cùng UID/GID hoặc Windows service account như production:

- Không có quyền create.
- Có quyền ghi file hiện tại nhưng không có quyền tạo file mới.
- Thiếu quyền rename/delete.
- ACL inheritance khác dự kiến.
- Parent directory không cho traverse.
- Umask hoặc group ownership khiến file mới không đọc được bởi process cần thiết.

Không dùng root/admin để chạy toàn bộ test permission rồi kết luận deployment hợp lệ.

### 12.3. Test trên filesystem/mount thực tế

Với từng storage class/environment, kiểm tra:

- `FileStore.type()` và volume marker.
- `isReadOnly()` và operation probe.
- `ATOMIC_MOVE` trên cùng directory.
- `FileLock` giữa hai process.
- Concurrent reader/writer và visibility sau rename.
- Force latency và hành vi khi server/network gián đoạn.
- Quota bytes và inode exhaustion.
- Remount read-only hoặc revoke permission trong lúc chạy.

Nếu production dùng NFS/SMB/CSI backend, phải có test trên đúng loại backend và mount options. Một test trên ext4 của laptop không chứng minh semantics của network volume.

### 12.4. Test container deployment

- Bỏ mount hoặc dùng sai PVC: marker check phải fail.
- Mount volume read-only: write probe phải fail.
- Chạy dưới UID/GID không đúng: permission test phải fail.
- Pod bị thay thế: dữ liệu phải còn trên persistent volume.
- Ghi staging vào `emptyDir`: kiểm tra ephemeral limit độc lập.
- Hai replica cùng mount: xác minh writer lock/ownership protocol.
- Thay volume: marker phải phát hiện volume identity mới.

## 13. Runbook khi storage preflight thất bại

Khi ứng dụng không thể khởi động vì storage validation, thu thập:

1. Storage root cấu hình và real path đã resolve.
2. Volume marker expected/actual.
3. `FileStore.name()`, `type()`, read-only flag.
4. Total/usable/unallocated bytes.
5. UID/GID hoặc service account của process.
6. POSIX permissions hoặc ACL cần thiết.
7. Kết quả từng operation probe.
8. Quota bytes/inodes và ephemeral storage usage từ platform.
9. Mount options và volume access mode từ deployment manifest.
10. Lỗi gốc, exception class và stage.

Hướng xử lý theo triệu chứng:

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| `AccessDeniedException` khi tạo probe | Service identity, directory ACL/mode, read-only mount. |
| `FileSystemException: No space left` | Byte capacity, inode, quota scope và ephemeral limit. |
| `AtomicMoveNotSupportedException` | Source/target có cùng filesystem không; provider và mount có hỗ trợ không. |
| `OverlappingFileLockException` | Có lock khác trong cùng JVM hoặc lifecycle lock sai không. |
| `tryLock()` trả null | Process khác đang giữ lock hoặc provider không cấp được lock. |
| Marker không khớp | Mount sai, PVC sai hoặc volume đã được thay thế. |
| Probe force chậm | Disk latency, network storage, hypervisor và device health. |
| Chỉ lỗi trong container | UID/GID, `fsGroup`, read-only root, mount path và writable layer fallback. |

Không xóa lock file để giải phóng lock; lock do channel/OS quản lý. Không chmod/chown diện rộng khi chưa xác định service identity và quyền cần thiết.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao không đủ | Cách làm đúng |
|---|---|---|
| Chỉ kiểm tra `Files.exists()` | Thư mục có thể nằm trên filesystem cha hoặc container layer. | Kiểm tra real path, FileStore và volume marker. |
| Chỉ dùng `Files.isWritable()` | Không chứng minh create/rename/delete/force. | Chạy operation probe dưới service identity. |
| Dùng `getTotalSpace()` làm quota | Total volume không phải quota process. | Theo dõi user/group/project/container/PVC quota. |
| Chỉ theo dõi byte | Inode có thể hết trước byte. | Theo dõi inode và file count. |
| Tự tạo storage root khi mount thiếu | Có thể ghi vào filesystem tạm. | Provision mount trước và fail nếu marker sai. |
| Cho rằng `rw` nghĩa là service ghi được | ACL, UID/GID và quota vẫn có thể chặn. | Probe create/write/rename/delete thực tế. |
| Cấp `777` để sửa permission | Mở rộng quyền ghi/xóa cho user không cần thiết. | Cấp quyền tối thiểu cho service identity. |
| Coi PVC ReadWriteOnce là single-writer | Có thể nhiều process trên cùng node truy cập. | Dùng writer ownership/lock/fencing protocol. |
| Coi ReadWriteMany bảo đảm lock/atomic rename | Access mode không mô tả toàn bộ filesystem semantics. | Test trên backend và mount options thực tế. |
| Dùng `sync` thay `force()` | Không thay thế commit protocol và có thể giảm throughput. | Force đúng thứ tự và kiểm thử durability. |
| Chỉ test trên laptop | Filesystem production có thể khác hoàn toàn. | Có deployment test trên từng storage class. |
| Cleanup file cũ khi thiếu chỗ | Có thể xóa file current hoặc còn được tham chiếu. | Dựa trên manifest, lease, backup catalog và retention. |

## 15. Checklist triển khai đa môi trường

- [ ] Storage root và expected volume identity được cấu hình rõ.
- [ ] Volume được mount/provision trước khi ứng dụng khởi động.
- [ ] Startup không tự tạo fallback root khi mount thiếu.
- [ ] Real path và `FileStore` được ghi nhận.
- [ ] Volume marker được provisioning tạo và validator kiểm tra.
- [ ] Read-only state được phát hiện.
- [ ] `getUsableSpace()` được so với minimum headroom.
- [ ] User/group/project/PVC/container quota được giám sát riêng.
- [ ] Inode usage và file count được giám sát.
- [ ] Headroom tính đến compaction, snapshot, backup staging và recovery reserve.
- [ ] Service chạy dưới đúng UID/GID hoặc Windows service account.
- [ ] Directory có quyền traverse/create/write/rename/delete phù hợp.
- [ ] POSIX permissions hoặc ACL được kiểm tra theo provider.
- [ ] Operation probe thử create/write/force/rename/read/delete.
- [ ] `ATOMIC_MOVE` được kiểm tra nếu storage protocol yêu cầu.
- [ ] `FileLock` được kiểm tra; multi-process/multi-node test chạy trên volume thật.
- [ ] Symlink và parent directory được bảo vệ theo threat model.
- [ ] Mount options được review theo yêu cầu bảo mật và durability.
- [ ] Container data nằm trên persistent volume khi cần tồn tại qua Pod/container replacement.
- [ ] `emptyDir` và writable layer chỉ chứa dữ liệu có thể tái tạo hoặc staging được kiểm soát.
- [ ] PVC access mode không bị nhầm là writer lock.
- [ ] Readiness phản ánh storage write contract; liveness tránh restart loop vì capacity pressure.
- [ ] Runtime ENOSPC/quota/permission errors được xử lý và alert.
- [ ] Có test trên filesystem, mount options và service identity đại diện production.

## Kết luận

Kiểm tra vùng lưu trữ đa môi trường phải xác minh đồng thời dung lượng, quota, inode, quyền của process, thao tác file thực tế, volume identity và mount semantics. `FileStore.getUsableSpace()` cho biết một phần headroom; nó không đại diện chắc chắn cho mọi quota. `Files.isWritable()` cho biết một access check tại một thời điểm; nó không chứng minh storage engine có thể create, force, rename và delete.

Hãy xác định storage contract cho từng môi trường, mount volume trước khi khởi động, kiểm tra marker và `FileStore`, rồi chạy probe an toàn dưới đúng service identity. Theo dõi quota và inode trong runtime, dành reserve cho compaction/recovery, và test atomic move/locking trên đúng filesystem production. Nếu mount sai, read-only hoặc thiếu quyền bắt buộc, fail readiness/startup thay vì âm thầm ghi sang filesystem tạm. Nhờ vậy, ứng dụng chỉ nhận write khi vùng lưu trữ đang đáp ứng các điều kiện đã được triển khai và kiểm chứng.
