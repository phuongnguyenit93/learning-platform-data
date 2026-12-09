# Quản lý thư mục gốc bằng cấu hình ứng dụng

Một ứng dụng lưu dữ liệu bằng file cần biết chính xác nơi đặt data, journal, index, snapshot, lock và file tạm. Nếu từng lớp tự ghép đường dẫn hoặc dựa vào working directory của process, cùng một ứng dụng có thể đọc dữ liệu từ nơi này nhưng ghi dữ liệu sang nơi khác sau khi chạy dưới service manager, container hoặc IDE.

Thư mục gốc của kho lưu trữ nên được xác định từ cấu hình ứng dụng tại startup, chuẩn hóa thành một Path tuyệt đối, kiểm tra quyền truy cập và cấu trúc thư mục, rồi inject vào các thành phần cần dùng. Mọi đường dẫn con được tạo bằng Path.resolve() từ root đã xác thực. Khi cấu hình root thay đổi, ứng dụng cần một quy trình migration có kiểm soát thay vì âm thầm chuyển sang thư mục mới.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, root directory là điểm neo cho Path, Files, record files, append-only log, index, atomic replace, backup, recovery và cleanup. Bài học này hướng dẫn cách cấu hình, phân giải, xác minh, sử dụng và thay đổi thư mục gốc trong một ứng dụng Java.

## 1. Vì sao cần một thư mục gốc thống nhất?

Giả sử store có các thành phần:

~~~text
storage-root/
  data/
  wal/
  index/
  snapshots/
  tmp/
  quarantine/
  locks/
  backup-staging/
  manifest/
~~~

Nếu mỗi component tự tìm thư mục của mình, các lỗi dễ xuất hiện:

- Writer ghi vào ./data, nhưng recovery đọc từ ./storage/data.
- IDE chạy được vì working directory trùng project; service manager chạy từ thư mục khác.
- Backup lấy file từ một root khác với root writer đang sử dụng.
- Hai instance vô tình mở cùng tên store nhưng khác đường dẫn.
- Cleanup xóa nhầm file trong thư mục tạm chung của máy.

Một root duy nhất giúp mọi thành phần chia sẻ cùng namespace và cho phép startup kiểm tra cấu hình trước khi nhận request.

## 2. Phân biệt các loại thư mục

Không nên gộp mọi loại file vào một path mặc định:

| Thư mục | Vai trò | Vòng đời |
|---|---|---|
| Application install directory | JAR, executable, thư viện | Theo phiên bản triển khai |
| Configuration directory | YAML/properties, cấu hình môi trường | Theo cấu hình vận hành |
| Working directory | Thư mục process được khởi chạy | Có thể thay đổi |
| Storage root | Dữ liệu bền vững của service | Dài hạn |
| OS temporary directory | Scratch file dùng chung hoặc ngắn hạn | Có thể bị hệ điều hành dọn |
| Backup destination | Bản sao ở failure domain khác | Theo retention policy |

Không mặc định storage root là thư mục chứa JAR, thư mục hiện hành hoặc java.io.tmpdir. Những vị trí đó có thể bị thay đổi, bị xóa khi deploy hoặc không có dung lượng/quyền phù hợp.

## 3. Cấu hình là nguồn sự thật duy nhất

Ứng dụng nên có một khóa cấu hình rõ ràng, ví dụ:

~~~properties
app.storage.root=/var/lib/orders-store
~~~

Hoặc biến môi trường:

~~~text
APP_STORAGE_ROOT=/var/lib/orders-store
~~~

Tên khóa phải ổn định và được tài liệu hóa. Các module không tự đặt những biến như DATA_DIR, STORE_HOME hoặc FILES_PATH riêng lẻ cho cùng một kho dữ liệu.

Không để từng repository, index hoặc backup component tự đọc environment variable. Chỉ lớp cấu hình startup đọc nguồn cấu hình; sau đó tạo một đối tượng StorageLayout bất biến để truyền cho các thành phần khác.

## 4. Chọn thứ tự ưu tiên cấu hình

Một ứng dụng có thể lấy giá trị từ nhiều nguồn. Hãy chọn và ghi rõ thứ tự ưu tiên. Ví dụ:

1. Java system property app.storage.root.
2. Environment variable APP_STORAGE_ROOT.
3. File cấu hình đã được nạp.
4. Giá trị mặc định chỉ dành cho môi trường development.

Ví dụ:

~~~java
import java.util.Map;
import java.util.Properties;

static String selectStorageRoot(
        Properties systemProperties,
        Map<String, String> environment,
        Properties applicationConfig) {

    String value = systemProperties.getProperty("app.storage.root");
    if (value != null && !value.isBlank()) {
        return value;
    }

    value = environment.get("APP_STORAGE_ROOT");
    if (value != null && !value.isBlank()) {
        return value;
    }

    value = applicationConfig.getProperty("app.storage.root");
    if (value != null && !value.isBlank()) {
        return value;
    }

    throw new IllegalStateException(
            "Thiếu cấu hình bắt buộc app.storage.root");
}
~~~

Ví dụ không tự dùng current working directory làm fallback. Với production, thiếu root nên làm startup thất bại rõ ràng. Một default development có thể được cung cấp bởi profile riêng, nhưng không nên vô tình được bật trong production.

## 5. Không dựa vào working directory

Đường dẫn tương đối như ./data được phân giải theo working directory của process. Giá trị này có thể khác giữa:

- Chạy từ IDE.
- Chạy bằng java -jar.
- Windows Service hoặc Linux systemd.
- Docker/Kubernetes.
- Test runner.
- Script quản trị.

Không dùng Path.of("data") rồi giả định nó luôn trỏ đến cùng một nơi. Nếu muốn cấu hình tương đối, phải xác định base directory rõ ràng, chẳng hạn thư mục chứa file cấu hình đã nạp.

System.getProperty("user.dir") mô tả working directory của process tại runtime; nó không phải một hợp đồng lưu trữ bền vững.

## 6. Phân giải đường dẫn tuyệt đối và tương đối

Quy tắc nên là:

- Đường dẫn tuyệt đối được dùng như root đã cấu hình.
- Đường dẫn tương đối được resolve từ một base directory được chỉ định rõ.
- Sau khi resolve, chuyển thành absolute path và normalize.
- Lưu kết quả đã chuẩn hóa trong cấu hình runtime.

~~~java
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

static Path resolveStorageRoot(String configuredValue, Path configDirectory) {
    if (configuredValue == null || configuredValue.isBlank()) {
        throw new IllegalArgumentException("Storage root không được rỗng");
    }
    if (configDirectory == null) {
        throw new IllegalArgumentException("Thiếu config directory");
    }

    try {
        Path configured = Path.of(configuredValue);
        Path base = configDirectory.toAbsolutePath().normalize();
        Path resolved = configured.isAbsolute()
                ? configured
                : base.resolve(configured);
        return resolved.toAbsolutePath().normalize();
    } catch (InvalidPathException exception) {
        throw new IllegalArgumentException(
                "Storage root không phải đường dẫn hợp lệ",
                exception);
    }
}
~~~

normalize() xử lý các thành phần . và .. về mặt cú pháp. Nó không truy cập filesystem, không xác minh thư mục tồn tại và không giải quyết symbolic link. Các bước đó cần thực hiện riêng sau khi tạo hoặc xác minh root.

## 7. Ví dụ cấu hình tương đối

Giả sử file cấu hình được nạp từ:

~~~text
/etc/orders-service/application.properties
~~~

Và có:

~~~properties
app.storage.root=../var/orders
~~~

Nếu base directory là /etc/orders-service, root được resolve từ base đó rồi normalize. Không resolve từ thư mục mà shell đang đứng khi khởi chạy process.

Trong production, đường dẫn tuyệt đối thường dễ vận hành và audit hơn. Đường dẫn tương đối phù hợp khi ứng dụng đóng gói một thư mục dữ liệu bên cạnh cấu hình và quy tắc triển khai bảo đảm layout đó.

## 8. Khác biệt đường dẫn giữa Windows và Unix

Java Path dùng filesystem provider mặc định của hệ điều hành. Các dạng như:

~~~text
Linux:   /var/lib/orders-store
Windows: D:\ProgramData\Orders\store
UNC:     \\fileserver\share\orders
~~~

phải được diễn giải trên môi trường chạy tương ứng. Không tự thay \ thành / hoặc ghép chuỗi bằng separator thủ công. Dùng Path.of, resolve, getParent và getFileName.

Đường dẫn Windows có drive letter, UNC path và quy tắc case sensitivity riêng. Test path phải chạy trên filesystem mục tiêu, nhất là khi ứng dụng triển khai trên nhiều hệ điều hành.

## 9. Chuẩn hóa không đồng nghĩa xác thực

Ví dụ:

~~~java
Path root = configured.toAbsolutePath().normalize();
Path child = root.resolve("../outside").normalize();
~~~

normalize() làm rõ child đã thoát khỏi root về mặt lexical. Nó không bảo vệ trước symbolic link trong một thư mục con. Một path có vẻ nằm dưới root vẫn có thể đi ra ngoài nếu một component là symlink trỏ sang vị trí khác.

Do đó cần cả:

- Kiểm tra lexical path bằng normalize() và startsWith(Path).
- Bảo vệ quyền của root và các thư mục con.
- Chính sách rõ ràng về symbolic link.
- Kiểm tra real path khi cần.
- Tránh namespace bị process không tin cậy thay đổi trong lúc thao tác.

Không so sánh path bằng String.startsWith, vì /data/store-old cũng bắt đầu bằng chuỗi /data/store nhưng không phải thư mục con của nó. Dùng Path.startsWith để so sánh theo thành phần path.

## 10. Khởi tạo root lúc startup

Startup nên thực hiện theo thứ tự:

1. Nạp cấu hình.
2. Phân giải root thành absolute normalized path.
3. Tạo thư mục nếu policy cho phép.
4. Lấy real path sau khi thư mục tồn tại.
5. Kiểm tra đó là directory.
6. Kiểm tra symbolic link theo policy.
7. Tạo các thư mục con cần thiết.
8. Kiểm tra quyền truy cập bằng thao tác thực tế.
9. Tạo StorageLayout bất biến.
10. Chỉ sau đó mới nhận request.

Nếu bất kỳ điều kiện bắt buộc nào không đạt, fail fast. Không tự chuyển sang thư mục khác vì có thể khiến ứng dụng tạo một store rỗng và người vận hành tưởng dữ liệu cũ đã mất.

## 11. Tạo và xác minh root

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path createAndResolveRoot(Path configuredRoot) throws IOException {
    Path requested = configuredRoot.toAbsolutePath().normalize();
    Files.createDirectories(requested);

    Path realRoot = requested.toRealPath();
    if (!Files.isDirectory(realRoot, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Storage root không phải directory");
    }
    return realRoot;
}
~~~

Files.createDirectories tạo cả các thư mục cha còn thiếu và không lỗi chỉ vì directory đã tồn tại. Nếu một thành phần path là file thường hoặc không thể tạo do permission, thao tác sẽ thất bại.

toRealPath() xác minh path tồn tại và trả về path thực, thường giải quyết symbolic link. Nếu policy cho phép symlink, lưu real path để các component dùng cùng một tên chuẩn. Nếu policy cấm symlink, cần kiểm tra từng component theo quy tắc triển khai trước khi chấp nhận root; chỉ kiểm tra leaf bằng Files.isSymbolicLink không phát hiện symlink ở ancestor.

## 12. Chính sách symbolic link

Có hai lựa chọn phổ biến:

**Cho phép symlink do administrator quản lý:** chấp nhận root đã resolve bằng toRealPath(), ghi nhận real path trong startup diagnostics và bảo đảm target có owner/permission đúng.

**Cấm symlink trong đường dẫn lưu trữ:** yêu cầu root và các ancestor được provision theo policy; kiểm tra component bằng NOFOLLOW_LINKS và kiểm soát quyền thư mục cha để không bị thay thế đồng thời.

Không có một lần kiểm tra path nào bảo vệ được trước attacker có quyền đổi directory entry sau khi kiểm tra. Nếu threat model cho phép namespace bị sửa đồng thời, dùng directory được bảo vệ và API như SecureDirectoryStream khi provider hỗ trợ.

## 13. Giới hạn root trong vùng cho phép

Một ứng dụng có thể yêu cầu root nằm dưới một base directory được administrator cấp:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path requireUnderBase(Path root, Path allowedBase)
        throws IOException {
    Path realRoot = root.toRealPath();
    Path realBase = allowedBase.toRealPath();

    if (realRoot.equals(realBase) || !realRoot.startsWith(realBase)) {
        throw new IOException("Storage root nằm ngoài vùng được phép");
    }
    return realRoot;
}
~~~

So sánh bằng Path.startsWith theo thành phần, sau khi cả hai path đã được canonicalize. Điều kiện equals được loại trừ nếu policy yêu cầu root phải là thư mục con chứ không được dùng chính base.

Kiểm tra này chỉ là một lớp policy. Quyền filesystem và việc ngăn thay đổi symlink/ancestor trong lúc sử dụng vẫn cần được bảo đảm.

## 14. Không chọn filesystem root làm storage root

Tránh cấu hình nhầm /, C:\ hoặc root của volume. Ứng dụng thường không nên có quyền ghi toàn filesystem. Có thể yêu cầu root nằm dưới một thư mục do service quản lý, chẳng hạn /var/lib/<service> hoặc D:\ProgramData\<service>.

Không hard-code đường dẫn cụ thể vào thư viện dùng chung. Installer hoặc deployment chọn vị trí theo hệ điều hành, service account, volume và chính sách backup.

## 15. Tạo cấu trúc thư mục bằng một component

Sau khi root đã được xác minh, tạo layout:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

record StorageLayout(
        Path root,
        Path data,
        Path wal,
        Path index,
        Path snapshots,
        Path temp,
        Path locks,
        Path quarantine) {}

static StorageLayout initializeLayout(Path realRoot) throws IOException {
    Path data = createChildDirectory(realRoot, "data");
    Path wal = createChildDirectory(realRoot, "wal");
    Path index = createChildDirectory(realRoot, "index");
    Path snapshots = createChildDirectory(realRoot, "snapshots");
    Path temp = createChildDirectory(realRoot, "tmp");
    Path locks = createChildDirectory(realRoot, "locks");
    Path quarantine = createChildDirectory(realRoot, "quarantine");

    return new StorageLayout(
            realRoot, data, wal, index, snapshots, temp, locks, quarantine);
}

static Path createChildDirectory(Path realRoot, String name)
        throws IOException {
    Path candidate = realRoot.resolve(name);
    Files.createDirectories(candidate);

    if (Files.isSymbolicLink(candidate)) {
        throw new IOException("Thư mục con không được là symbolic link");
    }
    Path realChild = candidate.toRealPath();
    if (!realChild.getParent().equals(realRoot)
            || !Files.isDirectory(realChild, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Thư mục con nằm ngoài storage root hoặc không hợp lệ");
    }
    return realChild;
}
~~~

Ví dụ dùng record, yêu cầu Java 16 trở lên. Với Java cũ hơn, dùng class immutable. Hàm createChildDirectory từ chối child directory là symbolic link và yêu cầu real child nằm trực tiếp dưới real root. Root và ancestor vẫn phải được bảo vệ khỏi thay đổi đồng thời để tránh TOCTOU sau bước kiểm tra.

## 16. Kiểm tra quyền ghi bằng thao tác thực tế

Files.isWritable(root) chỉ là một phép kiểm tra best-effort. Kết quả có thể không phản ánh chính xác ACL, mount option, quota hoặc quyền của lần ghi thực tế.

Một startup check mạnh hơn là tạo file probe trong root, ghi vài byte, force nếu policy yêu cầu và xóa file:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void verifyWritableRoot(Path root) throws IOException {
    Path probe = Files.createTempFile(root, ".storage-probe-", ".tmp");
    try {
        try (FileChannel channel = FileChannel.open(
                probe, StandardOpenOption.WRITE)) {
            ByteBuffer bytes = ByteBuffer.wrap(new byte[] { 0x53, 0x54 });
            while (bytes.hasRemaining()) {
                int written = channel.write(bytes);
                if (written <= 0) {
                    throw new IOException("Probe write không tiến triển");
                }
            }
            channel.force(true);
        }
        Files.delete(probe);
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(probe);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Probe chỉ kiểm tra một số khả năng tại thời điểm startup; nó không bảo đảm mọi thao tác tương lai thành công hoặc filesystem luôn đủ dung lượng. Nếu force không phải yêu cầu startup, có thể tách probe ghi và probe durability thành hai mức kiểm tra. Cleanup failure được giữ dưới dạng suppressed exception để không che lỗi ban đầu.

## 17. Phân biệt startup validation và health check

Startup validation kiểm tra điều kiện bắt buộc trước khi ứng dụng nhận traffic:

- Root tồn tại hoặc có thể tạo.
- Root là directory.
- Service identity có quyền cần thiết.
- Layout cần thiết được khởi tạo.
- Format/manifest tương thích.
- Lock hoặc recovery protocol có thể khởi động.

Health check định kỳ theo dõi tình trạng sau khi ứng dụng đã chạy:

- Root còn truy cập được không.
- Free space và quota.
- Read/write/force error rate.
- Journal/recovery state.
- Backup lag.

Không chạy phép ghi probe nặng trên mọi health request. Dùng startup probe, periodic check có giới hạn hoặc thao tác canary riêng.

## 18. Inject StorageLayout thay vì đọc cấu hình ở mọi nơi

Repository và service nhận StorageLayout qua constructor:

~~~java
final class RecordRepository {
    private final Path dataDirectory;

    RecordRepository(StorageLayout layout) {
        this.dataDirectory = layout.data();
    }

    Path pathFor(java.util.UUID recordId) {
        return dataDirectory.resolve(recordId + ".rec");
    }
}
~~~

Lớp repository không cần biết biến môi trường tên gì, config file ở đâu hoặc cách resolve relative path. Nó chỉ nhận một layout đã được xác minh.

Dependency injection giúp test thay root bằng thư mục tạm riêng cho từng test, tránh test phụ thuộc working directory của runner.

## 19. Tạo path con an toàn

Không ghép chuỗi:

~~~java
String file = root.toString() + "/" + userProvidedName;
~~~

Dùng resolve() và kiểm tra path:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveChild(Path trustedRoot, String fileName)
        throws IOException {
    if (fileName == null || fileName.isBlank()) {
        throw new IOException("Tên file rỗng");
    }

    final Path name;
    try {
        name = Path.of(fileName);
    } catch (java.nio.file.InvalidPathException exception) {
        throw new IOException("Tên file không phải path hợp lệ", exception);
    }
    if (name.isAbsolute() || name.getNameCount() != 1
            || name.toString().equals(".")
            || name.toString().equals("..")) {
        throw new IOException("Tên file không hợp lệ");
    }

    Path root = trustedRoot.toAbsolutePath().normalize();
    Path child = root.resolve(name).normalize();
    if (child.equals(root) || !child.startsWith(root)) {
        throw new IOException("Path thoát khỏi storage root");
    }
    return child;
}
~~~

Ví dụ chỉ chấp nhận một path component. Nếu tên đến từ người dùng, tốt hơn nên ánh xạ ID nghiệp vụ sang UUID hoặc opaque key do ứng dụng sinh, thay vì dùng trực tiếp input làm tên file.

Kiểm tra lexical path không chống được symlink trong child directory. Root và các directory con cần được bảo vệ khỏi principal không tin cậy có quyền thay entry.

## 20. Không để request thay đổi storage root

Storage root là cấu hình vận hành, không phải tham số của API request. Không nhận absolute path từ client rồi dùng nó làm nơi ghi file.

Nếu cần nhiều tenant hoặc nhiều bucket:

- Root tổng do administrator cấu hình.
- Tenant ID được validate và ánh xạ sang một component an toàn.
- Mọi child path được resolve dưới tenant directory đã xác minh.
- Quota và permission được quản lý theo tenant.
- Không cho tenant chọn filesystem path tùy ý.

Điều này giảm path traversal, data leakage và khả năng một request ghi đè dữ liệu của service khác.

## 21. Lưu root đã resolve trong runtime config

Đối tượng runtime nên bất biến:

~~~java
import java.nio.file.Path;

record StorageConfig(Path root, boolean createIfMissing) {
    StorageConfig {
        if (root == null || !root.isAbsolute() || !root.equals(root.normalize())) {
            throw new IllegalArgumentException(
                    "root phải là absolute normalized path");
        }
    }
}
~~~

Không giữ song song raw string, relative path và resolved path trong nhiều component. Nếu cần log giá trị gốc để chẩn đoán, giữ riêng ở lớp config với quyền truy cập phù hợp; storage code chỉ dùng Path đã chuẩn hóa.

## 22. Không tự động fallback khi root không truy cập được

Ví dụ nguy hiểm:

~~~java
try {
    Files.createDirectories(configuredRoot);
} catch (IOException failure) {
    configuredRoot = Path.of(System.getProperty("java.io.tmpdir"), "store");
}
~~~

Ứng dụng có thể khởi động với một store rỗng trong khi dữ liệu cũ vẫn nằm ở root ban đầu. Request sau đó ghi vào nơi mới và tạo ra hai bản dữ liệu phân kỳ.

Nếu root không dùng được, báo lỗi startup hoặc chuyển service sang trạng thái unavailable. Việc chọn root thay thế phải là quyết định cấu hình rõ ràng của operator.

## 23. Kiểm tra cùng filesystem cho atomic move

Atomic replace thường yêu cầu temp và destination nằm trên cùng filesystem/provider. Nếu staging directory ở OS temp còn target ở storage root, move có thể không atomic hoặc thất bại.

Đặt temp dùng cho publish dưới một thư mục con của storage root, ví dụ root/tmp, rồi kiểm tra FileStore khi cần:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void requireSameFileStore(Path source, Path targetParent)
        throws IOException {
    FileStore sourceStore = Files.getFileStore(source);
    FileStore targetStore = Files.getFileStore(targetParent);
    if (!sourceStore.equals(targetStore)) {
        throw new IOException("Temp và target không cùng FileStore");
    }
}
~~~

So sánh FileStore là kiểm tra hữu ích nhưng semantics thực tế của atomic move vẫn do provider quyết định. Cần bắt AtomicMoveNotSupportedException và không tuyên bố atomic nếu provider không hỗ trợ.

## 24. Root directory và multi-process coordination

Nếu nhiều process cùng dùng một root:

- Tất cả phải dùng cùng layout và format version.
- Cần một protocol FileLock hoặc coordination tương đương.
- Lock file phải ở vị trí ổn định dưới root.
- Mọi writer, recovery và cleanup phải tuân theo cùng protocol.
- Không để mỗi process tự chọn một root gần giống nhau.

Nếu mỗi instance cần store riêng, cấu hình root riêng theo instance ID. Không chia sẻ một thư mục dữ liệu chỉ vì các process chạy cùng service name.

Với network filesystem, xác minh semantics lock, atomic move, visibility và force trên hạ tầng thật. Không mặc định FileLock trên mọi mount có cùng bảo đảm.

## 25. Thay đổi storage root là một migration

Không đổi root đang chạy bằng cách cập nhật một system property hoặc reload config rồi để component tự mở file ở vị trí mới. Những rủi ro:

- Một số component giữ channel cũ, số khác mở root mới.
- Writer ghi vào hai store.
- Lock ở root cũ nhưng cleanup chạy ở root mới.
- Backup pin generation ở nơi cũ.
- Recovery không biết store nào là authority.

Một migration có kiểm soát thường gồm:

1. Validate root đích và dung lượng.
2. Dừng nhận write mới hoặc bật maintenance mode.
3. Lấy store-wide lock.
4. Flush/force và chốt manifest/generation.
5. Copy hoặc snapshot toàn bộ store theo backup protocol.
6. Verify checksum, index, journal và manifest tại root mới.
7. Ghi migration marker/identity để tránh mở nhầm store.
8. Cập nhật cấu hình triển khai.
9. Khởi động lại hoặc chuyển toàn bộ component sang layout mới theo một điểm chuyển duy nhất.
10. Giữ root cũ read-only trong thời gian rollback đã định.
11. Chỉ retire root cũ sau khi xác nhận restore/rollback window kết thúc.

Nếu migration thất bại, không xóa root nguồn. Cần có runbook để xác định root nào là authority.

## 26. Nhận diện store để tránh mở nhầm dữ liệu

Trong root có thể có file identity/manifest chứa:

- Store UUID.
- Format version.
- Application/service identifier.
- Creation generation.
- Schema version.
- Last committed sequence.

Khi startup, so sánh identity với cấu hình và yêu cầu của ứng dụng. Nếu root chứa store khác hoặc format không tương thích, dừng thay vì tự khởi tạo một store mới đè lên.

Không dùng chỉ tên thư mục để xác định store identity; tên thư mục có thể được đổi hoặc trỏ qua symlink.

## 27. Quyền truy cập và owner của root

Storage root thường chỉ nên cho service identity và administrator cần thiết truy cập. Quyền cụ thể phụ thuộc OS:

- POSIX: directory mode và owner/group.
- Windows: ACL và inheritance.
- Container: UID/GID, mount permissions và read-only mount.

Không giả định Files.createDirectories tự đặt permission bảo mật mong muốn. Nếu policy cần mode/ACL cụ thể, provision bằng deployment hoặc dùng attribute view được hỗ trợ và xác minh trên filesystem thật.

Thư mục cha cũng quan trọng: user có quyền ghi directory có thể tạo, xóa hoặc thay entry. Bảo vệ namespace cùng với file contents.

## 28. Cấu hình trong container

Trong container, storage root thường là mount point:

~~~text
/app                 application image, thường read-only
/etc/app             configuration mount
/var/lib/app-store   persistent volume mount
/tmp                 ephemeral scratch
~~~

Không lưu dữ liệu bền vững trong writable layer của container nếu nền tảng sẽ xóa layer khi recreate. Kiểm tra volume mount đã sẵn sàng trước khi startup store. Nếu volume không mount, ứng dụng không nên vô tình tạo thư mục cùng tên trong image filesystem.

Kubernetes hoặc orchestrator cần khai báo persistent volume, security context, UID/GID và lifecycle phù hợp. Java chỉ có thể kiểm tra filesystem mà process nhìn thấy; deployment phải bảo đảm mount đúng.

## 29. Cấu hình trong Windows Service và Linux service manager

Service manager thường chọn working directory riêng. Vì vậy:

- Dùng absolute path cho production nếu có thể.
- Đặt root trong config/environment của service.
- Cấp quyền cho service account.
- Không dựa vào thư mục profile người đăng nhập.
- Không giả định ổ đĩa network đã kết nối trước khi service start.
- Kiểm tra mount/volume readiness và retry policy có giới hạn.

Nếu root là network share, kiểm tra credentials của service identity; việc người dùng đăng nhập có thể truy cập share không chứng minh Windows Service cũng truy cập được.

## 30. Quan sát cấu hình root

Startup diagnostics nên ghi:

- Config source được chọn (system property, environment hoặc file).
- Root đã resolve, nếu policy cho phép ghi log path nội bộ.
- Root real path.
- Filesystem/provider và FileStore.
- Store ID và format version.
- Quyền truy cập/probe result.
- Các thư mục con đã khởi tạo.

Không đưa absolute path nội bộ, tenant directory hoặc mount detail ra endpoint công khai. Với log tập trung, cân nhắc che thông tin nhạy cảm của đường dẫn.

## 31. Kiểm thử cấu hình root

Các test nên bao gồm:

1. Root absolute path được giữ đúng sau normalize.
2. Relative path được resolve từ config directory, không từ working directory.
3. Thiếu cấu hình production làm startup fail.
4. InvalidPathException được chuyển thành lỗi cấu hình rõ ràng.
5. Root chưa tồn tại được tạo khi policy cho phép.
6. Một file thường được dùng làm root phải bị từ chối.
7. Read-only root hoặc permission denied làm startup fail.
8. Symlink root được xử lý theo policy đã chọn.
9. Root nằm ngoài allowed base bị từ chối nếu policy yêu cầu.
10. Path chứa khoảng trắng và Unicode hoạt động đúng.
11. Windows drive/UNC path được test trên Windows.
12. Child path có .. hoặc absolute path bị từ chối.
13. Symlink trong child directory không thể thoát khỏi root theo threat model.
14. Hai test instance dùng hai temporary root độc lập.
15. Restart mở đúng Store UUID và generation cũ.
16. Root thay đổi không tự động mở store rỗng.
17. Nhiều process dùng chung root tuân theo lock protocol.
18. Container thiếu volume mount được phát hiện.
19. Probe file được cleanup cả khi ghi lỗi.
20. Migration giữ được dữ liệu và có rollback path.

Test permission và FileLock cần chạy dưới identity/process khác nhau trên filesystem mục tiêu; unit test với temporary directory không chứng minh toàn bộ semantics production.

## 32. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng ./data làm mặc định production | Root thay đổi theo working directory | Cấu hình root rõ ràng |
| Mỗi component đọc environment riêng | Các component có thể dùng root khác nhau | Resolve một lần và inject layout |
| Ghép path bằng chuỗi | Sai separator và path traversal | Dùng Path.resolve |
| Chỉ gọi normalize | Không phát hiện symlink | Real path, permission và namespace protection |
| So sánh path bằng String.startsWith | Nhầm sibling directory là child | Path.startsWith |
| Fallback sang temp khi root lỗi | Tạo store thứ hai và phân kỳ dữ liệu | Fail fast |
| Đổi root khi ứng dụng đang ghi | Component chia thành hai store | Migration protocol |
| Chỉ kiểm tra Files.isWritable | Bỏ sót ACL/quota/provider issue | Probe operation có kiểm soát |
| Đặt temp publish ở filesystem khác | Atomic move thất bại hoặc không atomic | Staging dưới cùng root/FileStore |
| Dùng container writable layer | Mất dữ liệu khi recreate | Persistent volume |
| Không xác minh Store UUID | Mở nhầm store hoặc format | Identity manifest |

## 33. Checklist triển khai

- [ ] Có một khóa cấu hình duy nhất cho storage root.
- [ ] Thứ tự ưu tiên system property/environment/config file được tài liệu hóa.
- [ ] Production không fallback sang working directory hoặc OS temp.
- [ ] Relative path có base directory xác định.
- [ ] Root được resolve thành absolute normalized path.
- [ ] Startup tạo và xác minh directory theo policy.
- [ ] Symbolic link và allowed base có quy tắc rõ.
- [ ] Quyền root và ancestor phù hợp service identity.
- [ ] Probe read/write/force được chọn theo durability policy.
- [ ] StorageLayout bất biến được inject vào component.
- [ ] Child path dùng resolve() và được kiểm tra nằm dưới root.
- [ ] Không nhận filesystem path tùy ý từ request.
- [ ] Temp cho atomic publish nằm cùng FileStore khi cần.
- [ ] Multi-process access có lock/coordination protocol.
- [ ] Root change được xử lý như migration.
- [ ] Store identity được xác minh khi startup.
- [ ] Container/service manager mount và permissions được kiểm tra.
- [ ] Có test cho path, permission, symlink, restart và migration.

## 34. Tự kiểm tra

1. Vì sao storage root không nên phụ thuộc working directory?
2. Relative path nên được resolve từ base directory nào?
3. normalize() khác toRealPath() như thế nào?
4. Vì sao Path.startsWith an toàn hơn so sánh chuỗi path?
5. Files.isWritable() có đủ chứng minh root ghi được không?
6. Vì sao nên inject StorageLayout thay vì để từng repository đọc environment?
7. Khi nào cần kiểm tra real path và symbolic link?
8. Vì sao không được tự fallback sang OS temp khi root production lỗi?
9. Thay đổi root đang chạy cần migration protocol ra sao?
10. Container cần persistent volume để bảo vệ dữ liệu như thế nào?

Quản lý storage root bắt đầu từ một nguồn cấu hình rõ ràng và được phân giải đúng một lần khi startup. Ứng dụng chuẩn hóa path, xác minh directory, quyền và store identity, sau đó inject một layout bất biến cho mọi component. Mọi child path phải được resolve dưới root đã tin cậy; thay đổi root là một migration có khóa, kiểm tra và rollback. Cách tổ chức này giữ writer, reader, recovery và backup cùng làm việc trên một store nhất quán qua các môi trường triển khai khác nhau.
