# Phân tách thư mục dữ liệu khỏi mã chương trình và tài nguyên công khai

## 1. Vì sao phải tách dữ liệu khỏi mã chương trình?

Một ứng dụng lưu trữ bằng tệp thường có nhiều loại nội dung cùng tồn tại: mã Java, thư viện, cấu hình, trang web tĩnh, tệp tải lên, log, snapshot và dữ liệu nghiệp vụ. Nếu đặt tất cả trong một thư mục rồi cấp quyền rộng cho tiến trình, một lỗi ở thành phần web hoặc một đường dẫn do người dùng kiểm soát có thể làm lộ hoặc ghi đè dữ liệu quan trọng.

Ví dụ, ứng dụng có thư mục triển khai:

~~~text
/app/
  app.jar
  config/
  public/
  data/
    customers/
    uploads/
    backups/
~~~

Nếu /app/public được web server phục vụ trực tiếp và /app/data nằm bên trong cây đó, một cấu hình sai có thể khiến file dữ liệu, backup hoặc log được tải xuống qua HTTP. Nếu tiến trình ứng dụng có quyền ghi toàn bộ /app, một lỗi ghi tệp có thể sửa cả JAR hoặc tài nguyên tĩnh.

Tách vùng lưu trữ giúp giới hạn hậu quả:

- Mã chương trình và thư viện được triển khai theo release, thường chỉ đọc khi chạy.
- Tài nguyên công khai chỉ chứa nội dung được phép phân phối.
- Dữ liệu nghiệp vụ nằm trong thư mục riêng, không được web server phục vụ trực tiếp.
- Log và file tạm có vòng đời, quota và quyền riêng.
- Backup nằm trong miền lưu trữ khác, không phụ thuộc cùng thư mục dữ liệu đang hoạt động.

Mục tiêu là giảm bề mặt tấn công, tránh mất dữ liệu khi deploy/rollback và làm rõ ai được đọc hoặc ghi từng loại tệp.

## 2. Phân loại nội dung trước khi chọn thư mục

Không nên quyết định vị trí chỉ dựa vào phần mở rộng .txt, .json hay .dat. Hãy phân loại theo mục đích và mức độ nhạy cảm:

| Loại nội dung | Ví dụ | Vị trí phù hợp |
| --- | --- | --- |
| Mã chương trình | JAR, class, native library | Thư mục release, chỉ đọc khi chạy |
| Tài nguyên công khai | CSS, JavaScript, ảnh logo, trang trợ giúp | Public/static root |
| Cấu hình triển khai | Port, feature flag, đường dẫn data root | Thư mục cấu hình riêng hoặc config service |
| Dữ liệu nghiệp vụ | Record, segment, snapshot, index | Data root riêng |
| Tệp người dùng tải lên | Hóa đơn, ảnh, tài liệu | Upload root riêng, không nằm trong public root |
| Log vận hành | Application log, audit log | Log root riêng, quyền hạn chế |
| Tệp tạm | Temp snapshot, staging, upload chưa hoàn tất | Temp root riêng, có cleanup policy |
| Backup | Snapshot backup, archive, manifest | Backup volume hoặc hệ thống backup độc lập |
| Bí mật | Encryption key, credential | Secret manager hoặc secret mount có quyền hạn chế |

Một tệp chỉ được đặt trong public root khi nội dung đó thực sự được phép công khai. Việc đổi đuôi file hoặc đặt tên khó đoán không làm dữ liệu trở nên riêng tư.

## 3. Bố trí thư mục theo môi trường triển khai

Một bố trí trên Linux có thể như sau:

~~~text
/opt/acme-file-store/
  releases/
    2026.12.1/
      app.jar
      lib/
      public/
    2026.12.2/
      app.jar
      lib/
      public/
  current -> releases/2026.12.2/

/etc/acme-file-store/
  application.yml

/var/lib/acme-file-store/
  data/
    segments/
    snapshots/
    indexes/
    manifests/
  uploads/

/var/log/acme-file-store/
  application/
  audit/

/var/tmp/acme-file-store/
  staging/
  work/

/mnt/acme-backup/
  daily/
  weekly/
~~~

Ý nghĩa:

- /opt/.../releases chứa artifact đã triển khai.
- /etc/... chứa cấu hình, không chứa dữ liệu nghiệp vụ.
- /var/lib/... chứa trạng thái cần tồn tại qua lần restart và deploy.
- /var/log/... chứa log với chính sách retention riêng.
- /var/tmp/... chứa tệp tạm có thể dọn theo quy trình.
- /mnt/acme-backup là ví dụ một volume khác; production nên có bản sao ngoài máy hoặc ngoài miền lỗi.

Trên Windows, có thể dùng C:\Program Files\Acme\FileStore cho chương trình, C:\ProgramData\Acme\FileStore\Data cho dữ liệu ứng dụng và một vị trí riêng cho log/backup. Cần cấu hình ACL cho service account thay vì dựa vào quyền kế thừa rộng.

## 4. Không đặt dữ liệu bền vững trong thư mục cài đặt

Thư mục cài đặt thường bị thay thế khi nâng cấp hoặc gỡ ứng dụng. Nếu dữ liệu nằm trong đó, thao tác deploy có thể:

- Xóa dữ liệu khi đổi release.
- Copy nhầm dữ liệu cũ vào release mới.
- Cấp quyền ghi quá rộng cho toàn bộ mã chương trình.
- Làm rollback ứng dụng kéo theo rollback dữ liệu ngoài ý muốn.

Dữ liệu bền vững cần một đường dẫn ổn định độc lập với release. Ví dụ:

~~~text
/opt/acme/releases/2.4.0/app.jar
/opt/acme/releases/2.5.0/app.jar
/var/lib/acme/data/          <- giữ nguyên khi đổi release
~~~

Deploy thay release hiện hành; data root vẫn giữ nguyên. Nếu schema dữ liệu thay đổi, migration phải dùng quy trình riêng có backup, version và rollback plan.

Không xóa data root trong script uninstall mặc định. Nếu sản phẩm có chức năng xóa dữ liệu, cần một thao tác quản trị riêng, xác nhận rõ và tuân theo retention policy.

## 5. Tài nguyên công khai phải là tập allowlist

Public root chỉ nên chứa file mà ứng dụng chủ động cho phép phân phối:

~~~text
public/
  index.html
  css/
  js/
  images/
  fonts/
~~~

Không đặt trong đó:

- Segment, snapshot, database file hoặc index.
- Backup và archive.
- File upload chưa được kiểm duyệt.
- Log, crash dump và file tạm.
- Cấu hình chứa credential.
- Secret, private key hoặc token.

Không cấu hình web server phục vụ toàn bộ thư mục gốc của ứng dụng. Chỉ map một thư mục public chuyên biệt và chỉ phân phối các loại nội dung được cho phép.

Nếu ứng dụng cần tải file nghiệp vụ cho người dùng đã xác thực, hãy dùng endpoint có authorization, kiểm tra quyền trên từng object và streaming nội dung từ data root. Không tạo URL trực tiếp trỏ vào đường dẫn vật lý.

## 6. Tách quyền theo nguyên tắc đặc quyền tối thiểu

Tách thư mục chỉ có ý nghĩa khi quyền truy cập cũng được tách.

Một mô hình đơn giản:

| Danh tính | Code/release | Public assets | Data | Logs | Backup |
| --- | --- | --- | --- | --- | --- |
| Deploy account | Ghi release | Ghi khi deploy | Không mặc định | Không mặc định | Theo quyền backup |
| Runtime service | Đọc | Đọc | Đọc/ghi theo nghiệp vụ | Ghi | Không mặc định |
| Web/static server | Không ghi | Đọc | Không có quyền | Không có quyền | Không có quyền |
| Backup agent | Đọc qua giao thức backup | Không cần | Đọc snapshot được phép | Theo policy | Ghi |
| Administrator | Theo nhiệm vụ | Theo nhiệm vụ | Quyền quản trị có kiểm soát | Theo nhiệm vụ | Theo nhiệm vụ |

Tránh chạy ứng dụng bằng tài khoản administrator/root. Runtime service không nên có quyền sửa JAR hoặc thư mục public. Web server không nên có quyền đọc data root.

Nếu tất cả thành phần chạy cùng một service account, việc tách folder vẫn giảm rủi ro cấu hình nhầm nhưng không tạo được ranh giới bảo mật mạnh giữa các thành phần. Khi threat model yêu cầu cô lập, dùng account/process/container riêng.

## 7. Cấu hình data root rõ ràng, không phụ thuộc working directory

Không dùng đường dẫn tương đối như data/records nếu vị trí làm việc của process có thể thay đổi theo service manager, IDE, cron hoặc container.

Nên nhận data root từ cấu hình triển khai:

~~~text
APP_DATA_DIR=/var/lib/acme-file-store/data
APP_LOG_DIR=/var/log/acme-file-store
APP_TEMP_DIR=/var/tmp/acme-file-store
APP_PUBLIC_DIR=/opt/acme-file-store/current/public
~~~

Khi khởi động:

1. Đọc cấu hình từ nguồn tin cậy.
2. Kiểm tra đường dẫn bắt buộc đã được cung cấp.
3. Chuyển thành absolute path.
4. Chuẩn hóa và kiểm tra quan hệ với các root khác.
5. Kiểm tra thư mục tồn tại, loại filesystem và quyền.
6. Chỉ sau đó mới mở file store.

Không tự fallback về thư mục hiện tại nếu biến môi trường bị thiếu. Fallback âm thầm có thể khiến ứng dụng ghi dữ liệu vào thư mục release hoặc thư mục được web server phục vụ.

## 8. Dùng Path để phân giải đường dẫn dữ liệu trong Java

Ví dụ sau lấy data root từ cấu hình và tạo các thư mục con cố định:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class StoragePaths {
    final Path dataRoot;
    final Path segments;
    final Path snapshots;
    final Path indexes;

    private StoragePaths(Path dataRoot) {
        this.dataRoot = dataRoot;
        this.segments = dataRoot.resolve("segments");
        this.snapshots = dataRoot.resolve("snapshots");
        this.indexes = dataRoot.resolve("indexes");
    }

    static StoragePaths initialize(String configuredRoot)
            throws IOException {

        if (configuredRoot == null || configuredRoot.isBlank()) {
            throw new IllegalArgumentException("Thiếu APP_DATA_DIR");
        }

        Path root = Path.of(configuredRoot)
                .toAbsolutePath()
                .normalize();

        Files.createDirectories(root);
        Path realRoot = root.toRealPath();

        Path segments = realRoot.resolve("segments");
        Path snapshots = realRoot.resolve("snapshots");
        Path indexes = realRoot.resolve("indexes");

        Files.createDirectories(segments);
        Files.createDirectories(snapshots);
        Files.createDirectories(indexes);

        return new StoragePaths(realRoot);
    }
}
~~~

toAbsolutePath() loại phụ thuộc vào working directory. normalize() loại các thành phần . và .. về mặt cú pháp. toRealPath() xác định đường dẫn thực sau khi filesystem phân giải symbolic link.

Đoạn code minh họa khởi tạo thư mục con cố định. Files.createDirectories() ở đây dùng permission mặc định của provider/umask; nó chưa tự đặt quyền riêng tư cho từng thư mục. Trong production, cần tạo hoặc kiểm tra owner, ACL/permissions và symbolic link theo policy; không coi normalize() là cơ chế chống mọi path traversal hoặc symlink attack.

## 9. Phân biệt normalize, startsWith và kiểm tra đường dẫn thực

Khi nhận tên file từ request hoặc record không đáng tin cậy, không ghép chuỗi trực tiếp:

~~~java
Path target = Path.of(dataRoot + "/" + userInput);
~~~

Cách này dễ gặp lỗi separator, path traversal và khác biệt Windows/Linux.

Dùng Path API để kiểm tra lexical containment:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class SafeDataPaths {
    static Path resolveChild(Path trustedRoot, String fileName)
            throws IOException {

        Path root = trustedRoot.toRealPath();
        if (fileName == null || fileName.isBlank()) {
            throw new IOException("Tên file không hợp lệ");
        }

        Path supplied = Path.of(fileName);
        if (supplied.isAbsolute() || supplied.getNameCount() != 1
                || fileName.equals(".") || fileName.equals("..")) {
            throw new IOException("Tên file không hợp lệ");
        }

        Path candidate = root.resolve(supplied).normalize();

        if (!candidate.startsWith(root)) {
            throw new IOException("Đường dẫn nằm ngoài data root");
        }

        return candidate;
    }
}
~~~

startsWith(Path) so sánh theo thành phần path, an toàn hơn kiểm tra chuỗi như startsWith("/data"), vốn có thể nhầm /data-evil là thư mục con.

Tuy nhiên, kiểm tra lexical không ngăn được symlink bên trong root trỏ ra ngoài. Với tệp đã tồn tại, cần kiểm tra real path và policy symlink. Với tệp mới, cần bảo vệ thư mục cha và thao tác mở tệp khỏi race condition.

## 10. Chống symbolic link và TOCTOU

Một cuộc tấn công TOCTOU xảy ra khi ứng dụng kiểm tra đường dẫn rồi filesystem bị thay đổi trước lúc mở tệp. Ví dụ:

1. Ứng dụng kiểm tra data/uploads/a.bin nằm trong data root.
2. Một process có quyền ghi thư mục thay uploads thành symlink trỏ ra ngoài.
3. Ứng dụng mở data/uploads/a.bin.
4. Tệp được tạo hoặc ghi ở vị trí ngoài dự kiến.

Biện pháp giảm rủi ro:

- Data root và các thư mục cha phải do administrator/runtime account tin cậy sở hữu.
- Không cho user không tin cậy quyền tạo hoặc thay symbolic link trong thư mục cha.
- Dùng tên file do ứng dụng sinh thay vì tên đường dẫn tùy ý từ client.
- Dùng LinkOption.NOFOLLOW_LINKS khi cần từ chối symlink ở bước kiểm tra.
- Dùng SecureDirectoryStream nếu provider hỗ trợ và cần thao tác tương đối an toàn với thư mục đã mở.
- Giữ lock và kiểm soát quyền trong suốt thao tác tạo/rename.
- Kiểm thử trên filesystem/provider thực tế.

Một lần kiểm tra Files.isSymbolicLink() rồi mở bằng đường dẫn thông thường vẫn có khoảng race. Không coi kiểm tra trước đó là bảo đảm chống TOCTOU tuyệt đối.

## 11. Tạo tệp mới an toàn và tránh ghi đè ngoài ý muốn

Với file upload hoặc record mới, dùng CREATE_NEW để yêu cầu tạo tệp chỉ khi tên chưa tồn tại:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Set;

final class NewDataFile {
    static void createNewFile(Path target, byte[] content)
            throws IOException {

        try (SeekableByteChannel channel = Files.newByteChannel(
                target,
                Set.of(
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE))) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            int zeroWrites = 0;
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    if (++zeroWrites > 16) {
                        throw new IOException("Không có tiến triển khi ghi file");
                    }
                    Thread.yield();
                } else {
                    zeroWrites = 0;
                }
            }
        }
    }
}
~~~

CREATE_NEW ngăn thao tác mở file hiện có theo tên đó. Nó không tự giải quyết quyền thư mục, symlink ở thư mục cha hoặc durability. Nếu cần commit bền vững, dùng FileChannel và force theo giao thức; nếu cần publish nguyên tử, ghi tệp tạm rồi move theo policy.

Tên file nên do ứng dụng sinh từ UUID hoặc ID an toàn. Lưu tên gốc của người dùng như metadata riêng nếu nghiệp vụ cần, không dùng nó làm path trực tiếp.

## 12. Thiết lập quyền thư mục trên POSIX

Trên filesystem POSIX, có thể tạo thư mục riêng tư với quyền chỉ owner được đọc, ghi và truy cập:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

final class PrivateDirectories {
    static Path createPrivateDirectory(Path directory) throws IOException {
        Path parent = directory.getParent();
        if (parent == null) {
            throw new IllegalArgumentException("Thư mục cần có parent rõ ràng");
        }
        Files.createDirectories(parent);

        return Files.createDirectory(
                directory,
                PosixFilePermissions.asFileAttribute(
                        PosixFilePermissions.fromString("rwx------")));
    }
}
~~~

Đoạn code chỉ đặt quyền cho thư mục cuối được tạo. Các thư mục cha được tạo bằng createDirectories() vẫn theo umask/provider; cần cấu hình và kiểm tra quyền của từng thành phần đường dẫn riêng.

Không phải filesystem nào cũng hỗ trợ POSIX attribute. Trên Windows, cần cấu hình ACL bằng công cụ quản trị hoặc API phù hợp. Không bắt lỗi rồi âm thầm bỏ qua và tiếp tục với quyền mặc định rộng.

## 13. Không để public server phục vụ data root

Web server nên chỉ có document root riêng:

~~~text
/opt/acme/current/public/      <- có thể được phục vụ qua HTTP
/var/lib/acme/data/            <- không được map thành URL path
~~~

Tránh cấu hình kiểu:

~~~text
documentRoot = /opt/acme
~~~

vì cây đó có thể chứa JAR, config, backup hoặc data nếu bố trí thư mục thay đổi về sau.

Cấu hình an toàn hơn:

~~~text
documentRoot = /opt/acme/current/public
alias /assets = /opt/acme/shared/public-assets
~~~

Không tạo alias tới /var/lib/acme/data. Nếu cần tải file riêng tư, endpoint phải:

- Xác thực người dùng.
- Kiểm tra quyền truy cập object.
- Xác định file từ ID nội bộ đã kiểm tra.
- Đọc từ data root bằng API server-side.
- Không trả đường dẫn vật lý hoặc cho client tự chọn path.
- Thiết lập Content-Type và Content-Disposition phù hợp.
- Không cho browser thực thi nội dung upload như script cùng origin.

## 14. Upload là dữ liệu không tin cậy

Tệp do người dùng tải lên cần được coi là input không tin cậy, ngay cả khi người dùng đã đăng nhập.

Không dùng tên upload làm đường dẫn. Các tên như ../../config.yml, ..\..\app.jar, tên có ký tự điều khiển hoặc tên dành riêng trên Windows có thể gây ghi sai vị trí hoặc lỗi xử lý.

Quy trình nên là:

1. Xác thực và phân quyền request.
2. Sinh object ID nội bộ.
3. Chọn upload staging root riêng.
4. Giới hạn kích thước và số lượng tệp.
5. Stream dữ liệu vào tệp mới với quota.
6. Kiểm tra định dạng bằng nội dung thực tế, không chỉ extension.
7. Quét malware nếu phù hợp với sản phẩm.
8. Force và xác minh file.
9. Publish sang upload root riêng bằng generation/manifest hoặc atomic move.
10. Chỉ sau publication mới đánh dấu upload hoàn tất.

Không đặt upload staging hoặc file đã tải lên trong classpath, thư mục release hay public root.

## 15. Tách thư mục tạm khỏi dữ liệu đã commit

Tệp tạm có vòng đời khác dữ liệu nghiệp vụ:

~~~text
/var/lib/acme/data/
  segments/
  snapshots/
  manifests/

/var/tmp/acme/
  uploads/
  snapshot-staging/
  merge-work/
~~~

Tệp tạm có thể bị dọn sau crash theo quy tắc recovery. Dữ liệu đã commit phải được bảo vệ theo retention và backup policy.

Nếu atomic move cần cùng filesystem, staging directory cho thao tác publish phải nằm trên cùng FileStore với đích. Không đặt temp trên /tmp ở filesystem khác rồi giả định move luôn atomic.

Một số thao tác cần temp cùng thư mục đích để giảm khác biệt provider và đảm bảo cùng volume. Dọn orphan chỉ sau khi lấy khóa và xác định tệp không còn được manifest hoặc process đang hoạt động tham chiếu.

## 16. Log, audit và dữ liệu nghiệp vụ cần root riêng

Log thường tăng liên tục và có retention/rotation riêng. Không nên để log cùng thư mục segment nghiệp vụ nếu thao tác dọn log có thể xóa nhầm dữ liệu.

Tách ít nhất:

- Application log: phục vụ chẩn đoán.
- Audit log: ghi hành động nhạy cảm và truy cập dữ liệu.
- Data files: record, segment, snapshot, index.
- Temporary files: staging, merge output chưa publish.
- Backup: bản sao phục hồi.

Audit log có thể chứa thông tin nhạy cảm. Cần quyền đọc hạn chế, bảo vệ khỏi sửa/xóa ngoài policy và tránh ghi payload bí mật không cần thiết.

Log rotation phải dùng đường dẫn riêng. Không cho log collector hoặc người dùng web quyền ghi vào data root.

## 17. Backup phải nằm ngoài miền lỗi của data root

Backup trong cùng thư mục hoặc cùng volume không bảo vệ được trước lỗi thiết bị, ransomware hoặc thao tác xóa nhầm volume.

Một chiến lược có thể gồm:

- Backup local trên volume riêng để phục hồi nhanh.
- Bản sao off-host hoặc object storage.
- Mã hóa backup khi dữ liệu nhạy cảm.
- Quyền ghi backup chỉ dành cho backup agent.
- Retention và immutability phù hợp với threat model.
- Kiểm tra checksum sau copy.
- Restore drill định kỳ.

Backup agent không nên có quyền ghi ngược vào live data root nếu không cần thiết. Nếu backup phải đọc file đang thay đổi, dùng snapshot/manifest hoặc generation bất biến để có bộ dữ liệu nhất quán.

## 18. Tách code và data trong container

Container nên coi image chứa mã chương trình là bất biến, còn dữ liệu nằm trong volume được mount riêng:

~~~text
Container image:
  /app/app.jar
  /app/public/

Mounted volumes:
  /var/lib/app/data/
  /var/log/app/
  /var/tmp/app/

Secrets:
  /run/secrets/
~~~

Có thể chạy root filesystem ở chế độ read-only và chỉ mount các thư mục cần ghi. Runtime UID/GID cần quyền trên data/log/temp volume tương ứng.

Không lưu dữ liệu cần tồn tại qua lần thay container trong writable layer của container. Khi container được tạo lại, layer có thể bị loại bỏ. Dùng persistent volume hoặc storage service có durability phù hợp.

Không mount data volume vào web document root. Không mount Docker socket hoặc host path rộng nếu ứng dụng không cần.

## 19. Quy trình deploy không làm mất dữ liệu

Một quy trình release an toàn:

1. Build artifact và kiểm tra checksum.
2. Đưa artifact vào thư mục release mới, không sửa release đang chạy.
3. Kiểm tra cấu hình trỏ tới data root ổn định.
4. Kiểm tra runtime account có quyền đọc code và ghi đúng data/log/temp root.
5. Chạy migration có backup và version nếu cần.
6. Khởi động release mới và xác minh health.
7. Chuyển traffic hoặc current release pointer.
8. Giữ release cũ cho rollback.
9. Không rollback data generation tự động cùng code nếu chưa xác định tương thích.
10. Chỉ dọn release cũ theo retention; không dọn data root.

Rollback ứng dụng và rollback dữ liệu là hai thao tác riêng. Một phiên bản code cũ có thể không đọc được schema mới; cần compatibility matrix hoặc restore generation theo quy trình.

## 20. Kiểm tra đường dẫn và quyền lúc khởi động

Ứng dụng nên fail fast khi data root trỏ sai vị trí hoặc có quyền không phù hợp.

Các kiểm tra gợi ý:

- Data root là absolute path.
- Data root không nằm trong public root.
- Data root không nằm trong release directory.
- Thư mục tồn tại hoặc được tạo bằng quyền hạn chế.
- Runtime account có thể đọc/ghi theo yêu cầu.
- Public root không chứa symlink trỏ tới data root.
- Data root không phải file thường.
- Filesystem có dung lượng và thuộc tính cần thiết.
- Backup root khác miền lỗi nếu chính sách yêu cầu.
- Lock file nằm trong data root hoặc lock root ổn định, không nằm trong release.

Không chỉ so sánh chuỗi path. Hãy chuẩn hóa, kiểm tra real path và symlink policy. Với container hoặc mount namespace, ghi nhận filesystem thực tế mà process nhìn thấy.

## 21. Metrics và audit cần theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| storage_data_root | Đường dẫn root đã cấu hình (có thể chỉ log phiên bản đã rút gọn) |
| storage_root_validation_failures_total | Lỗi kiểm tra vị trí hoặc quyền |
| storage_permission_denied_total | Lỗi truy cập do quyền |
| storage_path_rejections_total | Đường dẫn đầu vào bị từ chối |
| storage_symlink_rejections_total | Symlink bị policy từ chối |
| storage_free_bytes | Dung lượng còn trống |
| storage_temp_bytes | Dung lượng tệp tạm |
| storage_orphan_files | Số orphan chờ dọn |
| storage_backup_last_success | Thời điểm backup thành công |
| storage_restore_test_last_success | Thời điểm restore drill thành công |

Audit log nên ghi actor, object ID, operation, kết quả, thời gian và request ID. Không ghi secret hoặc nội dung file nhạy cảm nếu không cần.

Không log đường dẫn do người dùng gửi nguyên văn nếu nó có thể chứa thông tin nhạy cảm. Có thể log mã lỗi, loại vi phạm và ID đã chuẩn hóa.

## 22. Kiểm thử phân tách thư mục và kiểm soát truy cập

| Tình huống | Điều cần xác minh |
| --- | --- |
| Deploy release mới | Data root vẫn giữ nguyên |
| Rollback code | Không tự động xóa hoặc rollback dữ liệu |
| Web server yêu cầu URL tới data path | Không truy cập được |
| File upload có ../ | Bị từ chối |
| File upload dùng absolute path | Bị từ chối |
| Symlink trong upload root trỏ ra ngoài | Không ghi qua symlink |
| Runtime account ghi vào release | Bị từ chối |
| Web server đọc data root | Bị từ chối |
| Thiếu APP_DATA_DIR | Startup fail fast |
| Data root nằm trong public root | Startup từ chối |
| Temp và target khác filesystem | Không giả định atomic move |
| Container bị recreate | Dữ liệu trên persistent volume còn |
| Backup volume bị mất | Có bản sao ngoài miền lỗi |
| ACL/permission bị thay đổi | Startup hoặc health check phát hiện |
| Tên file trùng | CREATE_NEW không ghi đè file hiện có |

Nên chạy test bằng đúng service account và cấu hình filesystem của môi trường triển khai. Test dưới tài khoản administrator có thể che giấu lỗi permission mà runtime thật sẽ gặp.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đặt data dưới thư mục cài đặt | Deploy/uninstall có thể xóa dữ liệu | Dùng data root ổn định riêng |
| Đặt data trong public root | Lộ segment, backup hoặc upload | Allowlist public assets |
| Dùng relative path | Ghi nhầm theo working directory | Cấu hình absolute path |
| Dùng chuỗi để nối path | Path traversal hoặc lỗi separator | Dùng Path API và containment check |
| Chỉ gọi normalize() | Symlink vẫn có thể trỏ ra ngoài | Kiểm tra real path và kiểm soát thư mục cha |
| Kiểm tra symlink rồi mở sau | Có TOCTOU race | Thư mục tin cậy, secure directory operation |
| Chạy runtime bằng root/admin | Tăng phạm vi thiệt hại | Service account riêng |
| Cấp quyền ghi cho web server | Web compromise có thể sửa dữ liệu | Web server chỉ đọc public assets |
| Dùng upload filename làm path | Ghi đè hoặc thoát data root | Sinh object ID |
| Đặt temp trên volume khác | Atomic move có thể không hỗ trợ | Staging cùng FileStore |
| Backup cùng volume | Cùng mất khi thiết bị lỗi | Off-host/independent backup |
| Ghi dữ liệu trong container layer | Mất khi thay container | Persistent volume |
| Gộp log và data | Rotation có thể xóa nhầm dữ liệu | Root riêng và policy riêng |

## 24. Checklist trước khi triển khai

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Code, public assets và data có root riêng không? | Không dùng chung cây phục vụ web |
| Data root có ổn định qua deploy không? | Không nằm trong release directory |
| Đường dẫn có absolute và được validate không? | Không phụ thuộc working directory |
| Runtime account có quyền tối thiểu không? | Không ghi code, không đọc public qua data |
| Web server có đọc data root không? | Không có quyền hoặc route tới data |
| Upload có dùng tên nội bộ không? | Không nhận path trực tiếp từ client |
| Có kiểm soát symlink/TOCTOU không? | Parent directory tin cậy và open an toàn |
| Temp có lifecycle riêng không? | Orphan cleanup có khóa và policy |
| Backup có ngoài miền lỗi không? | Có bản sao độc lập và restore test |
| Container dùng persistent volume không? | Data sống qua recreate |
| ACL/POSIX permissions đã kiểm tra chưa? | Đúng service identity |
| Deploy/rollback có tách khỏi data migration không? | Không xóa dữ liệu ngoài ý muốn |
| Có startup validation và metrics không? | Phát hiện root sai/quyền sai |
| Đã test truy cập trái phép chưa? | Có kiểm thử bằng đúng service account |

Tách thư mục dữ liệu khỏi mã chương trình và tài nguyên công khai tạo ra ranh giới rõ giữa nội dung được phân phối, artifact triển khai và trạng thái nghiệp vụ. Khi data root ổn định, quyền truy cập theo service identity, đường dẫn được xác minh, upload không dùng path do client kiểm soát và backup nằm ngoài miền lỗi, ứng dụng có thể deploy/rollback an toàn hơn mà không làm lộ hoặc mất dữ liệu bền vững.
