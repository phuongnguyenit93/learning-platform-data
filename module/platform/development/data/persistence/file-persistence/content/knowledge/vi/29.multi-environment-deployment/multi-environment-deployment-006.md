# Kiểm tra khả năng hỗ trợ khóa và thao tác nguyên tử của nhà cung cấp

## Mục tiêu của bài học

Java NIO cung cấp các API như FileChannel.lock, FileChannel.tryLock, FileChannel.force và Files.move với ATOMIC_MOVE. Tuy nhiên, API có mặt trong JDK không có nghĩa filesystem provider, volume hoặc mount đang triển khai hỗ trợ mọi semantics mà repository cần.

Một thao tác rename có thể atomic khi target chưa tồn tại nhưng thất bại khi cần replace target. FileLock có thể hoạt động giữa hai process trên local disk nhưng có semantics khác trên NFS/SMB. force(true) có thể yêu cầu force dữ liệu file nhưng không tự chứng minh directory entry đã bền vững sau power loss. Các khác biệt này thường phụ thuộc filesystem, mount option, server version, provider và quyền của service identity.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, repository cần biết rõ nơi nào có thể dùng atomic publication, nơi nào có thể phối hợp writer bằng OS lock và mức durability nào được bảo đảm. Bài học này xây dựng quy trình kiểm tra capability trên chính storage root triển khai, cách viết integration test nhiều process, cách lưu kết quả kiểm tra và cách quyết định fail-fast khi provider không đáp ứng contract.

Bài học này trình bày:

- Phân biệt filesystem provider, FileStore và volume thực tế.
- Atomic move khi target vắng mặt và khi target đã tồn tại.
- Atomic visibility, durability và crash consistency.
- FileLock trong một JVM và giữa nhiều process.
- Giới hạn của advisory lock và network filesystem.
- Thiết kế capability probe an toàn, không đụng dữ liệu thật.
- Java NIO probe cho atomic move và replace.
- Java child process để kiểm tra FileLock liên tiến trình.
- Integration tests, crash tests và deployment capability matrix.
- Chính sách fail-fast, fallback và observability.

Các ví dụ Java dùng Java 11 trở lên. Capability phải được xác minh trên đúng storage root và dưới đúng service identity.

## 1. Provider, FileStore và volume là ba lớp khác nhau

Một ứng dụng Java truy cập filesystem qua FileSystemProvider. Provider triển khai các thao tác như open, move, delete và attribute views. FileStore đại diện cho nơi lưu trữ mà một path thuộc về. Volume hoặc mount phía dưới có thể có semantics riêng.

Ví dụ:

- Default provider trên Windows thường truy cập NTFS, nhưng cũng có thể truy cập ReFS, SMB share hoặc volume khác.
- Default provider trên Linux có thể truy cập ext4, XFS, NFS, overlay filesystem hoặc CSI volume.
- Cùng một process có thể mở hai root path thuộc hai FileStore khác nhau.
- Container có thể thấy một mount path nhưng dữ liệu được lưu trên backend từ xa.

Vì vậy, kết quả kiểm tra trên máy phát triển không đại diện cho mọi deployment. Capability là thuộc tính của tổ hợp JDK, provider, path/FileStore, mount, OS và cấu hình runtime.

## 2. Không suy capability từ tên OS

Không dùng quy tắc đơn giản như:

- Linux luôn hỗ trợ atomic replace.
- Windows luôn từ chối replace khi file đang mở.
- NFS luôn có hoặc luôn không có FileLock.
- NTFS luôn bảo đảm power-loss durability.
- FileStore có tên local thì chắc chắn là local disk.

Các quy tắc đó bỏ qua phiên bản, cấu hình, share protocol, mount option và provider. Hãy kiểm tra trực tiếp trên môi trường cần hỗ trợ, rồi duy trì một capability matrix theo deployment profile.

## 3. Capability là hợp đồng của repository

Trước khi viết probe, xác định repository cần những semantics nào:

| Capability | Câu hỏi cần trả lời |
|---|---|
| Atomic move, target vắng mặt | Rename source sang target có atomic không? |
| Atomic replace, target tồn tại | Có thay target cũ bằng source atomically không? |
| Atomic visibility | Reader có chỉ thấy toàn bộ bản cũ hoặc toàn bộ bản mới không? |
| FileLock trong JVM | Các thread có được phối hợp bằng local lock không? |
| FileLock giữa process | Process khác có bị chặn khi lock đang giữ không? |
| Lock release sau crash | OS có giải phóng lock khi process chết không? |
| File force | force(true) được provider/backend hỗ trợ ra sao? |
| Directory durability | Rename entry có được sync bền vững không? |
| Open-handle replacement | Có replace được khi reader giữ file handle không? |
| Shared lock | Shared lock có thật sự được hỗ trợ không? |

Không gộp các câu hỏi thành một boolean supportsAtomic. Một store có thể hỗ trợ atomic move khi target vắng mặt nhưng không hỗ trợ atomic replacement theo contract cần thiết.

## 4. Atomic visibility khác với durability

Atomic visibility nói về trạng thái quan sát được khi operation diễn ra: reader thấy tên cũ hoặc tên mới, không thấy file đang copy dở.

Durability nói về trạng thái còn lại sau crash hoặc power loss. Một rename có thể atomic đối với các process đang chạy nhưng directory entry chưa được lưu bền vững khi máy mất điện.

Phân biệt các mức:

1. API call thành công.
2. Reader đồng thời không thấy partial file.
3. Process crash rồi restart vẫn thấy trạng thái đúng.
4. OS crash hoặc power loss rồi filesystem recovery vẫn thấy trạng thái đúng.

Test ở mức thấp không tự chứng minh mức cao hơn. Ghi rõ guarantee nào đã được xác minh.

## 5. ATOMIC_MOVE có giới hạn quan trọng

Files.move(source, target, ATOMIC_MOVE) yêu cầu move atomic. Nếu provider không hỗ trợ, Java có thể ném AtomicMoveNotSupportedException.

Khi ATOMIC_MOVE được chỉ định, các option khác bị bỏ qua. Nếu target đã tồn tại, provider quyết định implementation-specific là replace hay fail. Do đó, truyền cả ATOMIC_MOVE và REPLACE_EXISTING không đủ để khẳng định mọi provider đều replace target atomically.

Phải có hai probe riêng: target vắng mặt và target đã tồn tại. Nếu repository cần replace CURRENT hoặc manifest đang tồn tại, probe thứ hai là bắt buộc.

## 6. Temp phải ở cùng filesystem với target

Atomic rename thường chỉ có thể thực hiện trong cùng filesystem. Tạo temp trong thư mục hệ thống hoặc thư mục temp chung rồi move sang data volume có thể biến thao tác thành cross-device move.

Cách an toàn:

- Tạo scratch directory trong storage root cần kiểm tra.
- Tạo temp file cùng directory với target.
- Dùng target và source thuộc cùng FileStore.
- Không copy/delete fallback nếu contract yêu cầu atomic visibility.
- Kiểm tra quyền create, write, rename và delete trên parent directory.

Trong production, temp cho CURRENT hoặc manifest nên được tạo cạnh target để giảm sự khác biệt giữa probe và thao tác thật.

## 7. FileLock không phải thread mutex

FileLock được thiết kế để phối hợp truy cập giữa các chương trình/process. Các lock được giữ thay mặt toàn bộ JVM; chúng không thay thế ReentrantLock hoặc synchronized để điều phối thread trong cùng JVM.

Nếu hai thread trong cùng JVM cố lấy vùng lock chồng lấn, một thread có thể nhận OverlappingFileLockException thay vì chờ như mutex thông thường.

Thiết kế thường cần hai lớp:

1. JVM lock hoặc striped lock để điều phối thread.
2. FileLock trên lock file ổn định để phối hợp process.

Không khóa file dữ liệu rồi thay chính file đó bằng rename. Dùng lock file riêng có identity ổn định.

## 8. FileLock có thể là advisory

Advisory lock yêu cầu các process tham gia cùng tuân thủ protocol. Một process không gọi lock vẫn có thể ghi file nếu permission cho phép.

FileLock không tự tạo fencing token và không ngăn một worker stale ghi vào metadata sau khi lease hết hạn nếu protocol không kiểm tra ownership tại commit.

Với hệ thống nhiều host, hãy kiểm tra lock semantics trên backend thật. Nếu cần fencing mạnh, dùng coordinator hoặc storage protocol có conditional commit.

## 9. FileLock tồn tại theo channel và process

Lock được giải phóng khi lock/channel được đóng hoặc process kết thúc theo semantics của hệ điều hành/provider. File có tên .lck vẫn còn trên disk sau khi lock được giải phóng; sự tồn tại của file không cho biết có ai đang giữ lock.

Không xóa hoặc recreate lock file trong lúc hệ thống đang chạy. Nếu một process giữ lock trên file object cũ trong khi process khác tạo file mới cùng path, hai process có thể khóa hai file object khác nhau.

## 10. Probe không được chạm vào dữ liệu đang hoạt động

Không dùng CURRENT, manifest hoặc object thật làm probe. Một probe phải:

- Chạy trong thư mục kiểm tra được chỉ định.
- Tạo tên ngẫu nhiên, không đè file có sẵn.
- Chỉ ghi dữ liệu giả nhỏ.
- Dùng scratch directory riêng.
- Cleanup các file nó tạo.
- Ghi rõ probe bắt đầu/kết thúc và kết quả.
- Không tự động thay đổi config hoặc hạ durability level.

Nếu không tạo được scratch directory, báo permission/storage failure. Không chuyển sang user home hoặc temp volume khác để probe rồi kết luận root chính đã hỗ trợ.

## 11. Ghi nhận môi trường chạy

Trước probe, ghi các thông tin không nhạy cảm:

- Java runtime version.
- OS name/version/architecture.
- FileSystemProvider class.
- FileSystem type/separator.
- FileStore name/type/read-only.
- Storage root logical ID.
- Probe directory/FileStore.
- Service identity hoặc UID/GID theo policy.
- Container/volume profile.
- Thời điểm kiểm tra.

Không log access token, secret, credential hoặc toàn bộ path có thể chứa tenant/customer identifier. Dùng logical root ID trong report.

## 12. Java: thu thập provider và FileStore diagnostics

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.FileSystem;
import java.nio.file.Files;
import java.nio.file.Path;

static void reportFilesystem(Path storageRoot) throws IOException {
    FileSystem fs = storageRoot.getFileSystem();
    FileStore store = Files.getFileStore(storageRoot);

    System.out.println("java.version=" +
        System.getProperty("java.version"));
    System.out.println("os.name=" +
        System.getProperty("os.name"));
    System.out.println("provider=" +
        fs.provider().getClass().getName());
    System.out.println("separator=" + fs.getSeparator());
    System.out.println("fileStore.name=" + store.name());
    System.out.println("fileStore.type=" + store.type());
    System.out.println("fileStore.readOnly=" + store.isReadOnly());
    System.out.println("fileStore.usableSpace=" + store.getUsableSpace());
}
~~~

FileStore type và name là diagnostics, không phải chứng nhận capability. Hai path có thể có cùng type nhưng nằm trên mount hoặc server khác nhau.

## 13. Đặt source và target trong cùng directory

Tạo scratch directory trực tiếp bên trong storage root. Đặt source, target và temp cùng trong directory này để phép move không vô tình đi qua filesystem khác:

~~~java
Path scratch = Files.createTempDirectory(
    storageRoot, ".capability-probe-"
);
Path source = scratch.resolve("source.tmp");
Path target = scratch.resolve("target.tmp");
~~~

FileStore name/type hữu ích cho diagnostics nhưng không phải một định danh portable để so sánh hai mount. Khi probe atomic rename, đặt cả hai path trong cùng directory là cách rõ ràng hơn để bảo đảm cùng namespace. Nếu ứng dụng thực tế move giữa hai directory, cần probe đúng cặp directory đó.

## 14. Probe atomic move khi target chưa tồn tại

Bước đầu kiểm tra rename source sang target chưa tồn tại:

1. Tạo scratch directory trong storage root.
2. Tạo source file với payload NEW.
3. Move source sang target với ATOMIC_MOVE.
4. Đọc target và so sánh chính xác bytes.
5. Xác nhận source không còn.
6. Ghi kết quả riêng cho capability này.

Nếu nhận AtomicMoveNotSupportedException, provider không đáp ứng yêu cầu atomic move trong điều kiện probe. Nếu nhận AccessDeniedException hoặc disk error, đó là lỗi môi trường/quyền/tài nguyên; không phân loại nhầm thành "provider không hỗ trợ".

## 15. Probe atomic replace khi target đã tồn tại

Probe thứ hai phải tạo sẵn target chứa OLD, source chứa NEW, sau đó yêu cầu atomic move với replace option.

Kết quả:

- Thành công và target chứa NEW: provider đã vượt qua probe replacement này.
- FileAlreadyExistsException: provider không replace target theo cách probe yêu cầu.
- AtomicMoveNotSupportedException: atomic move không được hỗ trợ.
- AccessDeniedException: kiểm tra quyền, open handle hoặc policy.
- IOException khác: ghi nhận failure chưa phân loại, không tự hạ cấp.

Một lần probe thành công chỉ xác nhận trường hợp cụ thể của provider/volume hiện tại. Cần test thêm khi target đang được reader mở nếu ứng dụng phụ thuộc behavior đó.

## 16. Java: probe atomic move và replace

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;

final class AtomicMoveProbe {
    static final byte[] OLD_BYTES = { 1, 2, 3 };
    static final byte[] NEW_BYTES = { 7, 8, 9, 10 };

    static final class Result {
        final boolean atomicMove;
        final boolean atomicReplace;
        final String replaceDetail;

        Result(boolean atomicMove, boolean atomicReplace, String detail) {
            this.atomicMove = atomicMove;
            this.atomicReplace = atomicReplace;
            this.replaceDetail = detail;
        }
    }

    static Result run(Path storageRoot) throws IOException {
        Path scratch = Files.createTempDirectory(
            storageRoot, ".atomic-probe-"
        );

        try {
            Path source = scratch.resolve("source.tmp");
            Path absentTarget = scratch.resolve("absent-target");
            Path replaceSource = scratch.resolve("replace-source.tmp");
            Path existingTarget = scratch.resolve("existing-target");

            Files.write(
                source,
                NEW_BYTES,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );
            Files.move(
                source,
                absentTarget,
                StandardCopyOption.ATOMIC_MOVE
            );

            boolean moveOk = Arrays.equals(
                Files.readAllBytes(absentTarget), NEW_BYTES
            );

            Files.write(
                replaceSource,
                NEW_BYTES,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );
            Files.write(
                existingTarget,
                OLD_BYTES,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );

            boolean replaceOk = false;
            String detail = "REPLACE_NOT_TESTED";

            try {
                Files.move(
                    replaceSource,
                    existingTarget,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING
                );
                replaceOk = Arrays.equals(
                    Files.readAllBytes(existingTarget), NEW_BYTES
                );
                detail = replaceOk ? "REPLACED" : "CONTENT_MISMATCH";
            } catch (FileAlreadyExistsException e) {
                detail = "TARGET_EXISTS_NOT_REPLACED";
            } catch (AtomicMoveNotSupportedException e) {
                detail = "ATOMIC_MOVE_UNSUPPORTED";
            }

            if (!moveOk) {
                throw new IOException("Atomic move probe content mismatch");
            }

            return new Result(moveOk, replaceOk, detail);
        } finally {
            cleanupBestEffort(scratch.resolve("source.tmp"));
            cleanupBestEffort(scratch.resolve("absent-target"));
            cleanupBestEffort(scratch.resolve("replace-source.tmp"));
            cleanupBestEffort(scratch.resolve("existing-target"));
            cleanupBestEffort(scratch);
        }
    }

    private static void cleanupBestEffort(Path path) {
        try {
            Files.deleteIfExists(path);
        } catch (IOException failure) {
            System.getLogger("AtomicMoveProbe").log(
                System.Logger.Level.WARNING,
                "Probe cleanup failed: " + path.getFileName(),
                failure
            );
        }
    }
}
~~~

Đây là probe tối thiểu cho một directory trống. Production test nên ghi report chi tiết, phân loại mọi IOException và bảo đảm cleanup failure được báo riêng. Nếu replace thất bại vì AccessDeniedException, không được ghi kết quả đó thành unsupported một cách tự động.

## 17. Probe target đang được mở

Một số ứng dụng cần thay file trong khi reader vẫn giữ handle cũ. Đây là capability riêng với atomic replace target đóng.

Test:

1. Tạo target chứa OLD.
2. Mở FileChannel reader và giữ channel.
3. Tạo source chứa NEW.
4. Thực hiện atomic replace.
5. Nếu replace thành công, reader cũ đọc tiếp và kiểm tra snapshot semantics.
6. Reader mới mở path và đọc NEW.
7. Nếu replace thất bại, phân loại exception theo OS/provider.

Trên một số Windows sharing mode, handle mở có thể chặn rename/delete. Trên POSIX, reader mở file thường tiếp tục tham chiếu inode cũ sau rename. Không khái quát kết quả này cho mọi provider.

## 18. Atomic visibility test dưới tải reader

Để kiểm tra reader không thấy partial content:

- Tạo target chứa toàn bộ payload A.
- Một writer lặp lại temp-write rồi atomic-replace giữa A và B.
- Nhiều reader liên tục đọc target.
- Mỗi lần đọc phải bằng chính xác A hoặc B.
- Bất kỳ bytes hỗn hợp, file rỗng hoặc checksum mismatch nào đều là failure.

Dùng CountDownLatch/Phaser để đồng bộ start/stop. Không dùng sleep làm synchronization. Test trên volume thật, với payload đủ lớn để tăng xác suất bắt lỗi nếu implementation thực tế không atomic.

## 19. Atomic move không chứng minh crash durability

Atomic move probe chỉ quan sát kết quả khi process đang chạy. Nó không chứng minh:

- Data đã tới stable media.
- Directory entry đã được force.
- Controller cache có battery protection.
- Server đã flush write cache.
- Filesystem journal sẽ khôi phục đúng sau power loss.
- Network server đã commit rename bền vững.

Muốn tuyên bố durability, cần force protocol, directory sync hoặc backend-specific contract, rồi test crash/power-loss phù hợp. Không dùng một probe rename nhỏ để đưa ra guarantee rộng.

## 20. FileChannel.force

force(true) yêu cầu force content và metadata của file theo semantics Java/provider. force(false) có thể chỉ yêu cầu force content. Cần gọi trên channel writable và kiểm tra IOException.

Các giới hạn:

- Không force các thay đổi được thực hiện bởi process khác qua channel khác.
- Không tự force parent directory entry sau rename.
- Remote filesystem có thể có semantics khác local storage.
- Thành công của call không chứng minh hardware đã bảo đảm mọi cache layer.
- Durability cuối cùng phụ thuộc OS, filesystem, mount và thiết bị.

Đặt durability policy cụ thể: best effort, process-crash safe, OS-crash tested hay power-loss validated.

## 21. Directory sync là capability riêng

Một số hệ thống cho phép mở directory bằng FileChannel và gọi force; một số provider/OS không hỗ trợ hoặc không bảo đảm. Java NIO không cung cấp một directory-sync contract portable trên mọi provider.

Nếu repository cần bảo đảm rename bền vững sau power loss, phải có implementation theo platform/provider, kiểm tra lỗi và test crash. Không bỏ qua UnsupportedOperationException rồi vẫn báo durable.

## 22. Probe FileLock trong một JVM chưa đủ

Hai channel trong cùng JVM có thể không kiểm tra được OS lock theo cách mong muốn vì JVM quản lý lock overlap. OverlappingFileLockException không chứng minh provider không hỗ trợ process lock.

Test liên tiến trình cần hai JVM/process độc lập:

1. Process A mở lock file và giữ exclusive lock.
2. Process B mở cùng path và gọi tryLock.
3. B phải không lấy được lock trong lúc A đang giữ.
4. A release/exit.
5. B thử lại và có thể lấy lock.
6. Lặp lại sau khi A bị terminate bất thường.

Test phải chạy trên đúng mount/volume mà production dùng.

## 23. FileLock probe cần kiểm tra quyền và identity

Trước khi kết luận lock unsupported, đảm bảo process A và B:

- Cùng nhìn thấy một file trên cùng storage.
- Có quyền open file.
- Dùng cùng path/volume.
- Dùng mode phù hợp để lấy exclusive lock.
- Không chạy trong cùng JVM.
- Không vô tình kiểm tra hai file khác nhau do container mount namespace.

Nếu process B không mở được file vì permission, kết quả là access failure, không phải lock contention.

## 24. Child process helper

Một helper process có thể gọi tryLock và in ra trạng thái:

~~~java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class LockProbeChild {
    public static void main(String[] args) throws Exception {
        Path lockPath = Path.of(args[0]);

        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            try (FileLock lock = channel.tryLock()) {
                if (lock == null) {
                    System.out.println("BLOCKED");
                } else {
                    System.out.println("ACQUIRED");
                }
            }
        } catch (UnsupportedOperationException unsupported) {
            System.out.println("UNSUPPORTED");
        }
    }
}
~~~

Helper phải chạy trong JVM riêng. Nếu B in ACQUIRED trong khi A vẫn giữ exclusive lock, provider/backend không đáp ứng mutual exclusion mà repository mong đợi hoặc hai process không truy cập cùng file object.

## 25. Java: kiểm tra lock bằng hai process

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.TimeUnit;

static void verifyCrossProcessLock(Path storageRoot)
        throws Exception {

    Path scratch = Files.createTempDirectory(
        storageRoot, ".lock-probe-"
    );
    Path lockFile = scratch.resolve("probe.lck");

    String javaName = System.getProperty("os.name")
        .toLowerCase(java.util.Locale.ROOT)
        .contains("win") ? "java.exe" : "java";

    Path javaExecutable = Path.of(
        System.getProperty("java.home"), "bin", javaName
    );

    try {
        Files.createFile(lockFile);

        try (FileChannel parentChannel = FileChannel.open(
                lockFile,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock parentLock = parentChannel.lock()) {

            Process child = new ProcessBuilder(
                javaExecutable.toString(),
                "-cp",
                System.getProperty("java.class.path"),
                "LockProbeChild",
                lockFile.toString()
            ).redirectErrorStream(true).start();

            boolean exited = child.waitFor(10, TimeUnit.SECONDS);
            if (!exited) {
                child.destroyForcibly();
                child.waitFor(5, TimeUnit.SECONDS);
                throw new IOException("Lock child process timeout");
            }

            String output = new String(
                child.getInputStream().readAllBytes(),
                java.nio.charset.StandardCharsets.UTF_8
            ).trim();

            if (child.exitValue() != 0 || !output.equals("BLOCKED")) {
                throw new IOException(
                    "Cross-process lock probe failed: " + output
                );
            }
        }
    } finally {
        cleanupProbePathBestEffort(lockFile);
        cleanupProbePathBestEffort(scratch);
    }
}
~~~

Helper cleanup trong test chỉ ghi cảnh báo nếu artifact probe không xóa được; cleanup failure không được che lỗi assertion hoặc kết quả lock probe:

~~~java
static void cleanupProbePathBestEffort(Path path) {
    try {
        Files.deleteIfExists(path);
    } catch (IOException failure) {
        System.getLogger("LockProbe").log(
            System.Logger.Level.WARNING,
            "Probe cleanup failed: " + path.getFileName(),
            failure
        );
    }
}
~~~

Đây là skeleton test. Build system phải bảo đảm LockProbeChild nằm trên classpath của child JVM; khi chạy trong test runner, classpath có thể cần được dựng riêng. Cũng cần kiểm tra output, exit code, timeout và cleanup. Không dùng kết quả này để khẳng định lock chống được process không hợp tác hoặc partition trên network.

## 26. Kiểm tra lock được release sau process crash

Một test bổ sung:

1. Child process A lấy lock rồi báo READY.
2. Parent xác nhận A đang giữ lock.
3. Parent terminate A theo cách test harness kiểm soát.
4. Process B gọi tryLock.
5. B có thể lấy lock sau khi OS/provider giải phóng lock của A.
6. Ghi nhận thời gian giải phóng và mọi lỗi.

Không xóa lock file để "giải phóng lock". Lock file chỉ là object ổn định để các process cùng khóa; OS lock mới là trạng thái ownership.

## 27. Shared lock không mặc nhiên được hỗ trợ

FileChannel.tryLock(position, size, true) yêu cầu shared lock. Provider có thể chỉ hỗ trợ exclusive lock và trả FileLock có isShared false.

Nếu ứng dụng cần nhiều reader giữ shared lock đồng thời, hãy test:

- Hai process shared lock cùng lúc.
- Exclusive writer bị chặn khi shared lock tồn tại.
- Shared reader bị chặn khi exclusive writer tồn tại.
- Downgrade/upgrade nếu protocol cần.
- Release khi process crash.

Nếu provider chỉ cấp exclusive lock, thiết kế phải chấp nhận giảm concurrency hoặc dùng cơ chế reader pin khác.

## 28. Test lock không phải test fencing

FileLock ngăn các process hợp tác cùng lấy lock vùng chồng lấn. Nó không tự cung cấp fencing token tăng đơn điệu.

Trong distributed environment, một worker có thể mất kết nối, lease hết hạn, process khác được phép tiếp tục và worker cũ thức dậy. Nếu backend không enforce ownership tại commit, worker cũ vẫn có thể publish.

Dùng fencing token hoặc coordinator khi cần ngăn stale writer. Kiểm tra token tại điểm cập nhật CURRENT/manifest, không chỉ khi bắt đầu task.

## 29. Network filesystem và shared storage

NFS, SMB, cloud file share, CSI volume và distributed filesystem có thể khác local filesystem về:

- Lock manager và protocol version.
- Lease/oplock.
- Cache coherence.
- Rename visibility.
- Attribute caching.
- Server failover.
- Network partition.
- Stale file handle.
- Acknowledgement và durability.

Không kết luận chỉ từ một máy client. Chạy probe từ đúng container/host, mount option, credentials và server/backend version. Nếu volume có thể remount sang backend khác, chạy preflight lại sau deployment hoặc failover.

## 30. Phân loại lỗi probe

| Lỗi/kết quả | Cách hiểu |
|---|---|
| AtomicMoveNotSupportedException | Provider không hỗ trợ yêu cầu atomic move |
| FileAlreadyExistsException khi target có sẵn | Target replacement không được hỗ trợ theo probe |
| AccessDeniedException | Permission/ACL/share mode cần điều tra |
| NoSuchFileException | Path/mount hoặc race trong probe |
| FileSystemException | Cần đọc reason và provider context |
| UnsupportedOperationException | API/attribute/operation không được hỗ trợ |
| OverlappingFileLockException | Lock overlap trong cùng JVM |
| Child ACQUIRED khi parent đang giữ | Cross-process mutual exclusion thất bại |
| Child BLOCKED | Lock probe thành công trong điều kiện đã thử |
| Timeout | Có thể lock wait/hang hoặc child process lỗi |

Không bắt mọi IOException rồi trả về capability=false. Permission denied, disk full và network outage là các lỗi vận hành riêng.

## 31. Capability registry

Lưu kết quả theo logical storage root và deployment identity:

~~~text
rootId=primary-store
provider=...
fileStoreType=...
atomicMoveAbsent=PASS
atomicReplaceExisting=PASS
openHandleReplace=NOT_TESTED
fileLockCrossProcess=PASS
sharedLock=UNSUPPORTED
fileForce=PASS
directoryForce=NOT_TESTED
checkedAt=...
runtimeProfile=...
~~~

Mỗi capability nên có trạng thái PASS, FAIL, UNSUPPORTED, NOT_TESTED hoặc ERROR. Ghi thêm test version, JDK version, mount profile và timestamp.

Không cache vĩnh viễn chỉ theo OS name. Khi storage root đổi, mount thay, JDK upgrade hoặc volume failover, capability cũ có thể không còn đúng.

## 32. Startup preflight và runtime probe

Startup preflight có thể xác minh root, FileStore, permissions và thực hiện probe nhỏ trong scratch directory. Không nhất thiết chạy destructive stress test mỗi lần process khởi động.

Tách hai nhóm:

- Safe preflight: diagnostics, create/read/write/delete scratch, atomic move/replace probe, lock smoke test nếu được phép.
- Deployment integration suite: multi-process, concurrent visibility, crash/restart, open-handle behavior và power-loss test.

Nếu probe cần chạy liên tục, dùng dedicated probe root hoặc deployment gate trước khi cho service nhận traffic. Không probe trên object đang active.

## 33. Chính sách fail-fast

Nếu repository yêu cầu atomic replacement để bảo vệ CURRENT và provider không hỗ trợ, fail startup hoặc từ chối mở repository ở mode ghi. Không âm thầm chuyển sang copy/delete.

Nếu multi-process writer cần exclusive FileLock nhưng cross-process probe fail, chỉ cho phép single-process mode nếu deployment xác nhận và enforce điều kiện đó. Nếu không, fail deployment.

Nếu directory durability chưa được xác minh, không tuyên bố power-loss durability. Chọn mức guarantee thấp hơn chỉ khi product contract và operator chấp thuận rõ ràng.

## 34. Fallback có điều kiện

Một số hệ thống có thể chọn protocol thay thế:

- Immutable generation files + manifest pointer.
- Single-writer service/coordinator.
- Database hoặc transactional metadata store.
- Queue serialize mọi writer.
- Read-only mode khi lock capability mất.

Fallback phải có semantics rõ và được test. Không fallback copy/delete trong khi API vẫn hứa atomic replace. Không tự động chuyển sang một thư mục local khác vì điều đó có thể tạo hai store identity.

## 35. Capability matrix theo deployment

Ví dụ bảng quản lý:

| Deployment profile | Atomic move | Replace target | Cross-process lock | Directory durability |
|---|---|---|---|---|
| Windows local NTFS | Probe | Probe | Probe | Platform test |
| Linux local ext4/XFS | Probe | Probe | Probe | Platform test |
| Kubernetes PVC | Probe per CSI | Probe per CSI | Probe per CSI | Backend contract |
| NFS mount | Probe per mount | Probe per mount | Probe per protocol | Server validation |
| SMB share | Probe per share | Probe per share | Probe per share | Server validation |

Không điền PASS dựa trên kỳ vọng. Chỉ cập nhật khi test thực tế trên profile tương ứng đã đạt.

## 36. Kiểm thử thay target đang mở

Nếu ứng dụng có reader giữ channel lâu:

- Reader A mở target và đọc OLD.
- Writer atomic replace target bằng NEW.
- Reader A tiếp tục đọc phần còn lại.
- Reader B mở target sau replace và đọc NEW.
- Kiểm tra exception, bytes và handle behavior.

Kết quả có thể khác giữa Windows và POSIX. Nếu provider từ chối replace do sharing mode, cần thiết kế reader lifecycle, close/reopen hoặc immutable generation pointer.

## 37. Kiểm thử atomic visibility bằng stress test

Stress test cần nhiều vòng thay thế với payload có pattern dễ nhận biết, checksum và revision. Reader kiểm tra từng snapshot.

Tiêu chí pass:

- Không thấy length bằng 0 ngoài contract.
- Không thấy payload trộn hai revision.
- Checksum luôn hợp lệ.
- Revision tăng theo commit order.
- Không có target mất tạm thời.
- Không có temp file được reader chọn.
- Không có lỗi filesystem bị bỏ qua.

Chạy với concurrency và kích thước file gần production. Stress test không thay thế crash test.

## 38. Crash test tại commit boundary

Inject process termination ở các điểm:

- Sau khi ghi temp nhưng trước force.
- Sau force file nhưng trước move.
- Sau move version nhưng trước pointer.
- Sau force pointer temp.
- Ngay sau atomic replace pointer.
- Sau commit nhưng trước response.

Sau restart, verify pointer, target version, checksum và operation state. Không chỉ kiểm tra process khởi động lại được; cần xác nhận dữ liệu và commit outcome.

## 39. Test quyền và service identity

Probe phải chạy bằng đúng identity production:

- Windows service account/virtual account.
- Linux UID/GID và supplementary groups.
- Container securityContext.
- Kubernetes service identity và mounted PVC.
- SMB/NFS credentials hoặc identity mapping.

Một test chạy bằng administrator/root có thể thành công trong khi service thực tế không có quyền. Kiểm tra create, write, force, rename, lock và delete trên scratch directory.

## 40. Test khi volume thay đổi

Capability có thể thay đổi sau:

- Remount.
- Node reschedule.
- CSI failover.
- NAS failover.
- Server upgrade.
- JDK/provider upgrade.
- Thay mount option.
- Chuyển từ local disk sang shared volume.

Gắn capability result với deployment revision và storage root identity. Sau thay đổi, chạy lại integration suite trước khi bật multi-writer traffic.

## 41. Observability và cảnh báo

Theo dõi:

- Probe success/failure theo capability.
- Atomic move duration và exception category.
- FileLock acquisition wait/timeout.
- Cross-process lock conflict.
- Directory force result.
- Storage root/FileStore identity.
- Mount/profile version.
- Last successful verification time.
- RecoveryRequired và orphan count.

Alert khi capability bắt buộc chuyển từ PASS sang ERROR/UNSUPPORTED, mount identity thay đổi hoặc probe gần nhất quá hạn theo policy.

Không ghi full sensitive path, credential hoặc file payload vào logs.

## 42. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Suy capability từ OS | Sai trên mount/provider khác | Probe theo root/FileStore |
| Chỉ test atomic move khi target vắng | Không biết replace có hoạt động | Test target tồn tại riêng |
| Coi REPLACE_EXISTING luôn được áp dụng | Có thể move fail hoặc semantics khác | Tôn trọng ATOMIC_MOVE provider behavior |
| Test FileLock bằng hai thread | Gặp JVM overlap, không chứng minh process lock | Dùng child JVM |
| Coi lock file tồn tại là đang locked | Nhầm file artifact với OS lock | Thử lock qua FileChannel |
| Coi FileLock là mutex thread | OverlappingFileLockException | JVM lock + FileLock |
| Coi lock là fencing | Stale worker có thể commit | Fencing tại commit |
| Probe trên CURRENT thật | Làm hỏng dữ liệu production | Scratch directory riêng |
| Coi force file là sync directory | Mất rename sau power loss | Directory durability test |
| Catch mọi IOException thành unsupported | Che permission/disk/network failure | Phân loại lỗi |
| Chạy probe bằng admin | Service identity vẫn có thể fail | Probe bằng đúng identity |
| Dùng kết quả cũ sau remount | Capability stale | Gắn với deployment/storage identity |
| Fallback copy/delete | Reader thấy partial | Fail hoặc protocol khác |

## 43. Quy trình triển khai

1. Xác định storage root và deployment profile.
2. Thu thập provider, FileStore, JDK, OS và identity.
3. Xác định capability bắt buộc của repository.
4. Tạo scratch directory trên đúng volume.
5. Probe atomic move khi target vắng mặt.
6. Probe atomic replacement khi target tồn tại.
7. Probe open-handle replacement nếu cần.
8. Test atomic visibility với reader/writer đồng thời.
9. Test FileLock giữa hai JVM/process.
10. Test lock release sau process crash.
11. Kiểm tra force và directory durability theo platform.
12. Chạy crash/restart test tại commit boundary.
13. Ghi capability matrix và timestamp.
14. Fail-fast nếu capability bắt buộc không đạt.
15. Re-run sau thay đổi JDK, mount, volume hoặc backend.

## Checklist thiết kế

- Capability được gắn với đúng storage root/FileStore?
- Provider, JDK, OS, mount và service identity được ghi nhận?
- Atomic move target absent và target existing được test riêng?
- Probe dùng scratch directory cùng filesystem với target?
- Atomic visibility được test với reader đồng thời?
- Open-handle replacement có được kiểm tra nếu cần?
- FileLock được test bằng hai process độc lập?
- Test phân biệt lock unsupported với permission failure?
- JVM thread coordination có lock riêng?
- Lock file có identity ổn định và không bị xóa?
- Shared lock được test riêng nếu repository cần?
- Advisory lock và fencing limitations được ghi rõ?
- force(file) và sync(directory) được phân biệt?
- Crash test bao phủ trước và sau commit point?
- Capability result có trạng thái PASS/FAIL/UNSUPPORTED/ERROR?
- Có fail-fast khi capability bắt buộc không đạt?
- Không fallback copy/delete khi contract yêu cầu atomic?
- Probe được chạy dưới đúng service identity?
- Capability được kiểm tra lại sau remount/upgrade/failover?
- Logs không lộ secret hoặc path nhạy cảm?

## Kết luận

Không thể kết luận một filesystem hỗ trợ locking và atomic operation chỉ vì Java cung cấp FileLock hoặc ATOMIC_MOVE. Phải kiểm tra từng semantics mà repository cần trên đúng storage root: move khi target vắng mặt, replace target đang tồn tại, reader visibility, FileLock giữa process, force và directory durability.

Probe phải dùng scratch directory trên cùng volume, chạy dưới đúng service identity và không đụng dữ liệu active. Test FileLock cần hai process độc lập; test atomic replace cần target đã tồn tại. Kết quả phải phân biệt unsupported với permission, disk, network và timeout failure.

Cuối cùng, lưu capability matrix gắn với JDK, provider, FileStore, mount và deployment revision. Khi volume hoặc runtime thay đổi, chạy lại test. Nếu capability bắt buộc không đạt, fail-fast hoặc chuyển sang protocol đã được thiết kế và kiểm thử; không âm thầm hạ guarantee của repository.

