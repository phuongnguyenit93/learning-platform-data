# Xử lý đường dẫn và quyền truy cập khác nhau giữa môi trường

## Mục tiêu của bài học

Một ứng dụng lưu dữ liệu bằng tệp có thể chạy trên máy phát triển Windows, Linux server, container, Kubernetes volume hoặc network share. Cùng một đoạn Java dùng Path và Files có thể hoạt động ở môi trường này nhưng thất bại ở môi trường khác vì đường dẫn, ký tự phân cách, case sensitivity, working directory, permission, ACL, service identity, symbolic link hoặc semantics của filesystem.

Lỗi thường chỉ xuất hiện sau khi deploy: ứng dụng không tìm thấy thư mục vì đường dẫn tương đối phụ thuộc working directory; process chạy dưới service account khác nên không ghi được; container nhìn thấy volume với UID/GID khác; thư mục có quyền đọc nhưng thiếu quyền traverse; tên file hợp lệ trên Linux lại là reserved name trên Windows; hoặc atomic move và FileLock không được network filesystem hỗ trợ như mong đợi.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, đường dẫn và quyền truy cập quyết định ứng dụng có thể tạo, đọc, thay thế, khóa, backup và xóa dữ liệu an toàn hay không. Bài học này trình bày cách cấu hình path theo môi trường, dùng Java NIO đúng cách, thiết lập quyền tối thiểu, kiểm tra root containment và xác minh semantics trên filesystem triển khai thật.

Bài học này trình bày:

- Path tuyệt đối, tương đối, working directory và cấu hình theo môi trường.
- Khác biệt Windows, Linux, macOS và filesystem provider.
- Separator, case sensitivity, reserved names và Unicode normalization.
- POSIX permissions, umask, Windows ACL và service identity.
- Container UID/GID, volume mount và read-only filesystem.
- Path traversal, symbolic link, TOCTOU và root confinement.
- FileStore, network filesystem, atomic move và file locking.
- Java NIO examples, deployment preflight và portability testing.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Đừng hard-code đường dẫn của máy phát triển

Một đường dẫn như D:\app-data\store chỉ có ý nghĩa trên máy có ổ D và cấu trúc thư mục tương ứng. Đường dẫn /var/lib/app/store thường phù hợp với một số Linux deployment nhưng không tồn tại trên Windows hoặc container image khác.

Đường dẫn dữ liệu nên đến từ cấu hình deployment:

- Environment variable.
- File cấu hình được mount.
- JVM system property.
- Secret/configuration manager nếu có thông tin nhạy cảm.
- Tham số triển khai do orchestrator cung cấp.

Ứng dụng nên có một cấu hình storage root rõ ràng, validate khi startup và log logical root ID thay vì lặp lại các path hard-code ở nhiều class.

## 2. Tránh phụ thuộc working directory

Path.of("data/store") là đường dẫn tương đối. Nó được resolve theo default directory của process, thường phụ thuộc user.dir và cách service được khởi chạy.

Cùng một JAR có thể chạy từ IDE project directory, thư mục cài đặt service, C:\Windows\System32 khi service wrapper cấu hình sai, /app trong container hoặc một thư mục do systemd/scheduler chọn.

Không giả định working directory là thư mục chứa JAR hoặc source code. Với dữ liệu bền vững, ưu tiên cấu hình root tuyệt đối. Nếu cho phép relative path, resolve nó theo một base directory được cấu hình rõ ràng và ghi lại kết quả sau khi validate.

## 3. Tạo storage root từ cấu hình

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path loadStorageRoot(String configuredPath)
        throws IOException {

    if (configuredPath == null || configuredPath.isBlank()) {
        throw new IllegalArgumentException("Thiếu storage root");
    }

    Path configured = Path.of(configuredPath);
    if (!configured.isAbsolute()) {
        throw new IllegalArgumentException(
            "Storage root phải là đường dẫn tuyệt đối"
        );
    }

    Files.createDirectories(configured);
    return configured.toRealPath();
}
~~~

toRealPath() yêu cầu path tồn tại và có thể resolve symbolic link. Nếu policy yêu cầu root không được là symlink, cần kiểm tra loại file/attributes và bảo vệ parent directory; canonicalize một lần không tự chống được việc directory bị thay sau đó.

## 4. Dùng Path API thay vì nối chuỗi

Không ghép path bằng root + "/" + name hoặc tự thay backslash thành slash. Dùng:

~~~java
Path root = Path.of(configuredRoot);
Path records = root.resolve("records");
Path record = records.resolve("record-42.data");
~~~

resolve dùng semantics của provider hiện tại. normalize loại bỏ các thành phần . và .. theo lexical path nhưng không truy cập filesystem và không giải quyết symbolic link.

Không trộn Path từ hai FileSystem provider khác nhau. Một Path tạo từ ZIP filesystem không thể được dùng như Path local thông thường.

## 5. Phân biệt normalize, absolute và real path

| API | Tác dụng | Giới hạn |
|---|---|---|
| normalize() | Rút gọn thành phần . và .. | Không kiểm tra filesystem hoặc symlink |
| toAbsolutePath() | Resolve path tương đối theo default directory | Không chứng minh root tồn tại/an toàn |
| toRealPath() | Resolve path hiện có theo filesystem | Yêu cầu tồn tại; có thể theo symlink |
| startsWith(Path) | So sánh thành phần path | Chỉ lexical nếu path chưa canonicalize |

Dùng đúng API theo mục đích. Không xem normalize() là biện pháp bảo mật đầy đủ.

## 6. Separator và cú pháp path khác nhau

Windows thường dùng backslash, trong khi Unix-like systems thường dùng slash. Java Path abstraction xử lý separator cho provider hiện tại.

Không lưu separator trong format record như một phần bắt buộc nếu dữ liệu cần portable. Lưu relative path theo schema đã định nghĩa, rồi parse/validate và resolve trên provider đích.

Không dùng String.split("/") để parse mọi native path. Với archive format portable, định nghĩa rõ separator của archive và chuyển từng component sang Path sau khi validate.

## 7. Case sensitivity không giống nhau

Một số filesystem phân biệt Data.bin và data.bin; một số filesystem không phân biệt. Hệ thống có thể chạy tốt trên Linux rồi gặp collision trên Windows hoặc một số cấu hình macOS.

Quy tắc thiết kế:

- Dùng tên file opaque và lowercase ASCII nếu có thể.
- Không dựa vào case để tạo hai object khác nhau.
- Từ chối collision sau canonicalization theo policy đích.
- Không đổi case tên file âm thầm trong migration.
- Test trên filesystem có semantics case-sensitive và case-insensitive nếu cần hỗ trợ cả hai.

Không suy luận case sensitivity chỉ từ tên OS; volume và filesystem configuration có thể khác.

## 8. Reserved names và ký tự không portable

Windows có reserved device names như CON, NUL, AUX, PRN và một số COM1/LPT1 variants; tên có trailing dot/space hoặc ký tự colon cũng có semantics đặc biệt. Linux cho phép nhiều ký tự mà Windows không chấp nhận.

Nếu key nghiệp vụ trở thành filename, cần encoding portable hoặc opaque ID. Không dùng input người dùng trực tiếp làm path component.

Một policy portable có thể giới hạn component vào [a-z0-9._-], giới hạn độ dài và từ chối tên reserved sau khi chuẩn hóa. Policy này cần được định nghĩa trong format, không phụ thuộc locale.

## 9. Unicode normalization

Hai chuỗi Unicode có thể nhìn giống nhau nhưng biểu diễn bằng code point khác nhau. Filesystem/provider có thể normalize hoặc so sánh tên theo cách khác nhau.

Đối với filename portable:

- Ưu tiên opaque ASCII identifier.
- Nếu cần Unicode, chọn normalization form trong schema.
- Không normalize tùy tiện key nghiệp vụ mà không lưu mapping.
- Test collision trên filesystem đích.
- Không dùng locale-sensitive lowercase để tạo ID.

Normalization của filename và normalization của dữ liệu nghiệp vụ là hai quyết định khác nhau.

## 10. Phân biệt path của ứng dụng với path trong manifest

Manifest không nên chứa path tuyệt đối phụ thuộc host như D:\data\store\generations\gen-42. Dùng root ID và relative path đã validate:

~~~text
rootId=primary-store
relativePath=generations/gen-000042/segment-0007.data
~~~

Ứng dụng map root ID sang cấu hình deployment. Khi restore sang host khác, relative path vẫn có thể dùng được nếu layout tương thích.

Không cho manifest quyết định tùy ý filesystem root hoặc drive letter. Path trong manifest là input cần validate như dữ liệu không tin cậy.

## 11. Quyền file và quyền directory có ý nghĩa khác nhau

Trên POSIX:

- Read trên file cho phép đọc nội dung.
- Write trên file cho phép sửa nội dung.
- Execute trên directory cho phép traverse/lookup entry.
- Read trên directory cho phép liệt kê tên entry.
- Write và execute trên directory thường cho phép tạo/xóa/rename entry.

Một process có thể đọc file nếu biết path nhưng không liệt kê directory; hoặc nhìn thấy directory name nhưng không đọc được file. Chỉ kiểm tra quyền file là chưa đủ.

Trên Windows, ACL quyết định quyền cụ thể và inheritance; không ánh xạ trực tiếp mọi trường hợp sang ba bit POSIX.

## 12. Least privilege cho storage directory

Service account chỉ cần quyền phù hợp với chức năng:

- Reader service: read và traverse.
- Writer service: read/write trong data root.
- Backup agent: read snapshot và write backup destination.
- Cleanup worker: delete trong vùng retired/trash.
- Operator: access theo role và audit.

Không chạy ứng dụng bằng administrator/root nếu không cần. Không cấp quyền ghi cho toàn bộ user group chỉ để tránh lỗi permission trong deploy.

## 13. POSIX permissions và umask

POSIX mode thường hiển thị dạng rwxr-x---. Umask của process loại bỏ một số quyền khỏi mode được yêu cầu khi tạo file/directory.

Ví dụ ứng dụng yêu cầu mode rw-------, nhưng umask và provider có thể tác động tới kết quả cuối. Umask là thuộc tính môi trường process, không phải API Java portable để set trong mọi trường hợp.

Tạo file với attribute POSIX ngay từ đầu nếu provider hỗ trợ; sau đó kiểm tra quyền thực tế. Đừng dựa vào việc tạo file rồi chmod sau nếu có cửa sổ mà file kế thừa quyền quá rộng.

## 14. Java: tạo file với POSIX permission

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

static Path createPrivateFile(Path directory) throws IOException {
    FileAttribute<Set<PosixFilePermission>> permissions =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );

    return Files.createTempFile(
        directory,
        "storage-",
        ".tmp",
        permissions
    );
}
~~~

Đoạn code cần provider hỗ trợ POSIX attributes; nếu không, có thể ném UnsupportedOperationException. Production code nên kiểm tra capability khi startup và dùng ACL strategy phù hợp thay vì bỏ qua lỗi.

## 15. Không giả định POSIX attributes có mặt

Dùng FileStore.supportsFileAttributeView("posix") hoặc Files.getFileAttributeView để kiểm tra capability. PosixFilePermissions không phải API thay thế Windows ACL.

Nếu permission policy bắt buộc, môi trường không hỗ trợ phải fail startup hoặc dùng một implementation ACL đã được kiểm thử. Không silently degrade sang quyền mặc định rộng hơn.

## 16. Windows ACL và inheritance

Windows dùng Access Control List. Quyền hiệu lực phụ thuộc owner/group, Allow/Deny ACE, inheritance từ parent, protected ACL, service account hoặc virtual account, quyền share nếu dữ liệu nằm trên SMB và quyền NTFS của volume.

Một thư mục có thể hiển thị quyền rộng qua group dù ứng dụng chỉ cần service identity. Thiết lập ACL tại deployment hoặc qua AclFileAttributeView; sau khi tạo file, verify effective policy trên host chạy thật.

## 17. Java: đọc ACL khi provider hỗ trợ

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;
import java.util.List;

static List<java.nio.file.attribute.AclEntry> readAcl(Path path)
        throws IOException {

    AclFileAttributeView view = Files.getFileAttributeView(
        path,
        AclFileAttributeView.class
    );

    if (view == null) {
        throw new UnsupportedOperationException(
            "Provider không hỗ trợ ACL view"
        );
    }

    return view.getAcl();
}
~~~

Đọc ACL không đồng nghĩa biết chắc quyền hiệu lực trong mọi ngữ cảnh; group membership, share permission và policy hệ thống có thể ảnh hưởng. Dùng Windows integration test với đúng service identity.

## 18. Service identity quan trọng hơn user đăng nhập

Ứng dụng chạy như Windows Service, systemd service, scheduled task hoặc container thường dùng identity khác user đang đăng nhập.

Khi kiểm tra permission, xác định process owner/user ID, primary group và supplementary groups, Windows service account hoặc virtual account, container UID/GID, Kubernetes securityContext, volume mount options và ACL của parent directory.

Một thao tác thành công khi chạy IDE dưới user cá nhân không chứng minh service có quyền tương tự.

## 19. Container UID/GID và volume mount

Container image có thể chạy với UID/GID khác host directory owner. Volume mount giữ permission của filesystem phía host hoặc storage driver; không tự động đổi owner theo user trong image.

Kiểm tra runAsUser/runAsGroup, fsGroup nếu nền tảng hỗ trợ, UID/GID của thư mục mount, read-only mount flag, SELinux/AppArmor labels nếu áp dụng, init container/chown policy và CSI driver/backend storage semantics.

Không dùng chmod 777 như giải pháp mặc định cho volume permission. Xác định service identity và ownership đúng ở deployment layer.

## 20. Read-only root filesystem

Một số container deployment dùng read-only root filesystem để giảm bề mặt tấn công. Ứng dụng vẫn cần volume writable riêng cho persistent data, temp và logs nếu policy yêu cầu.

Tách rõ:

- Application binaries/config: read-only.
- Persistent store: writable cho service identity.
- Temporary scratch: ephemeral và giới hạn.
- Evidence/log destination: quyền riêng.
- Backup destination: credential và mount riêng.

Nếu app ghi nhầm vào working directory hoặc thư mục cài đặt, deployment sẽ thất bại. Startup validation nên kiểm tra từng root cần thiết.

## 21. Network filesystem và shared volume

NFS, SMB và distributed filesystem có thể có semantics khác local disk:

- Permission mapping và identity mapping.
- Attribute/cache coherence.
- Rename visibility.
- File lock behavior.
- Durability và server acknowledgement.
- Network partition và stale handle.
- Latency và transient errors.

Không suy ra rằng FileLock, ATOMIC_MOVE hoặc force có semantics giống local NTFS/ext4. Nếu multi-process coordination dựa trên file lock, kiểm thử trên đúng protocol/version/mount option. Với workload yêu cầu mạnh, cân nhắc một coordinator service hoặc storage backend có locking/transaction contract rõ.

## 22. FileStore và filesystem capability

Java có thể lấy FileStore của path:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectStore(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);

    System.out.println("type=" + store.type());
    System.out.println("name=" + store.name());
    System.out.println("readOnly=" + store.isReadOnly());
    System.out.println("usableBytes=" + store.getUsableSpace());
    System.out.println("supportsPosix=" +
        store.supportsFileAttributeView("posix"));
    System.out.println("supportsAcl=" +
        store.supportsFileAttributeView("acl"));
}
~~~

Capability có thể khác giữa volume, mount và provider. Ghi lại thông tin này trong deployment diagnostics; không chỉ kiểm tra một lần trên máy phát triển.

## 23. Kiểm tra quyền bằng thao tác thật

Files.isReadable, isWritable và isExecutable là các phép kiểm tra tiện ích, không phải reservation. Quyền có thể thay đổi ngay sau check; ACL, mount, process identity và provider có thể làm kết quả khác lúc mở file.

Đối với startup preflight:

1. Xác minh root tồn tại và đúng loại.
2. Tạo file probe duy nhất trong đúng directory.
3. Ghi một payload nhỏ.
4. Force/close nếu durability policy cần.
5. Đọc lại.
6. Xóa probe.
7. Báo lỗi rõ nếu bất kỳ bước nào thất bại.

Probe phải dùng tên ngẫu nhiên, cleanup an toàn và không chứa dữ liệu thật. Thao tác thật dưới service identity có giá trị hơn một boolean permission check.

## 24. Java: kiểm tra read/write/delete tại startup

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void verifyWritableDirectory(Path directory)
        throws IOException {

    if (!Files.isDirectory(directory)) {
        throw new IOException("Storage root không phải directory");
    }

    Path probe = Files.createTempFile(directory, ".write-probe-", ".tmp");
    try {
        byte[] expected = new byte[] { 11, 22, 33, 44 };
        Files.write(probe, expected);

        byte[] actual = Files.readAllBytes(probe);
        if (!java.util.Arrays.equals(expected, actual)) {
            throw new IOException("Storage probe đọc lại sai dữ liệu");
        }
    } finally {
        Files.deleteIfExists(probe);
    }
}
~~~

Đây là kiểm tra quyền và thao tác cơ bản, không chứng minh atomic rename, FileLock hoặc power-loss durability. Các capability đó cần test riêng.

## 25. Path traversal và root confinement

Nếu path component đến từ request, manifest hoặc task queue, không nối trực tiếp vào root.

Một kiểm tra lexical:

~~~java
Path root = configuredRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(relativeInput).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path nằm ngoài storage root");
}
~~~

Kiểm tra này chặn nhiều trường hợp .. nhưng không chặn symlink race. Ngoài ra cần từ chối absolute path, drive prefix/UNC theo policy, separator bất thường và component không hợp lệ.

## 26. Symbolic link và TOCTOU

Một attacker có thể thay directory component thành symlink sau khi ứng dụng kiểm tra nhưng trước khi mở file. Đây là time-of-check-to-time-of-use (TOCTOU).

Biện pháp:

- Parent directory do service account tin cậy sở hữu.
- Không cho user không tin cậy ghi vào bất kỳ ancestor nào.
- Dùng NOFOLLOW_LINKS khi phù hợp.
- Resolve existing root bằng toRealPath.
- Kiểm tra từng component theo policy.
- Dùng SecureDirectoryStream nếu provider hỗ trợ.
- Mở file tương đối từ directory handle trong threat model mạnh.
- Không dựa vào check rồi mở path mutable trong thư mục attacker kiểm soát.

Không có một helper normalize() đơn giản nào giải quyết đầy đủ symlink race trên mọi provider.

## 27. Java: mở file không follow symbolic link

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static FileChannel openNewFile(Path target) throws IOException {
    return FileChannel.open(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE,
        LinkOption.NOFOLLOW_LINKS
    );
}
~~~

CREATE_NEW ngăn ghi đè target đã tồn tại và NOFOLLOW_LINKS yêu cầu không follow symbolic link ở bước open nếu provider hỗ trợ. Parent directory vẫn phải được bảo vệ; option này không tự bảo vệ toàn bộ path traversal.

## 28. Atomic move chỉ có ý nghĩa trong cùng filesystem

Temp file dùng cho atomic replace thường phải nằm cùng filesystem với target. Move giữa hai FileStore có thể thất bại với AtomicMoveNotSupportedException hoặc provider có semantics khác.

Thiết kế:

1. Tạo temp cạnh target hoặc trong cùng volume.
2. Ghi và force temp.
3. Verify content.
4. Atomic move theo contract.
5. Nếu không hỗ trợ, fail hoặc dùng protocol publish khác đã thiết kế.
6. Không fallback copy/delete nếu caller yêu cầu atomic visibility.

Một thư mục staging ở volume khác có thể dùng để chuẩn bị dữ liệu, nhưng bước install cuối cần protocol phù hợp filesystem đích.

## 29. File lock và process coordination

FileLock giúp phối hợp process trên một số provider, nhưng semantics phụ thuộc OS/filesystem. Một số lock advisory; network share có thể có hành vi khác; lock file tồn tại không có nghĩa OS lock đang được giữ.

Test hai channel trong cùng JVM, hai process độc lập, process crash khi giữ lock, lock trên local và network volume, lock timeout và stale owner, file lock path bị thay/xóa và OverlappingFileLockException.

Không dùng file lock làm bằng chứng duy nhất cho ownership nếu storage chạy trên nhiều host hoặc backend không bảo đảm semantics cần thiết.

## 30. File name và encoding portable

Tên file nên được tạo từ opaque ID hoặc encoding đã định nghĩa. Tránh dùng tên hiển thị, email, tên người dùng hoặc key có ký tự đặc biệt.

Nếu cần encode key, chọn UTF-8 canonicalization, encoding filename an toàn như hex hoặc Base64 URL-safe không padding nếu policy phù hợp, giới hạn độ dài, version hóa thuật toán mapping, kiểm tra collision và giữ key gốc trong record đã bảo vệ để xác minh.

Không dựa vào locale của host để chuyển lowercase hoặc chuẩn hóa tên.

## 31. Phân biệt path separator với URI

URI có scheme và encoding riêng; file URI không giống native path string. Dùng Path.of(uri) cho URI có scheme được provider hỗ trợ, hoặc Paths.get(uri) trong Java 11.

Không đưa chuỗi C:\data\file vào constructor URI tùy tiện. Không encode dấu cách hoặc Unicode bằng cách tự thay chuỗi. Nếu cấu hình nhận URI, parse bằng URI API và chỉ cho phép scheme/authority được policy chấp nhận.

## 32. Storage root và nhiều môi trường

| Môi trường | Storage root minh họa | Điểm cần kiểm tra |
|---|---|---|
| Developer Windows | C:\app-data\store | ACL và working directory |
| Linux service | /var/lib/app/store | Owner, group, mode, umask |
| Container | /var/lib/app mount | UID/GID, volume writable |
| Kubernetes | PVC mount path | fsGroup, CSI semantics |
| Shared NAS | /mnt/shared/store | Lock, rename, cache coherence |

Không lưu những giá trị minh họa này làm default production. Cấu hình thực phải đến từ deployment và được validate khi startup.

## 33. Kiểm tra path khi startup

Startup preflight nên xác minh:

- Storage root là absolute và resolve đúng.
- Root nằm trong vùng được cấu hình cho service.
- Directory tồn tại hoặc được tạo theo policy.
- Root không phải file thường hoặc symlink trái policy.
- Service identity có thể tạo, đọc, ghi và xóa probe.
- FileStore type/capabilities được ghi nhận.
- Required subdirectories có đúng ownership/ACL.
- Read-only mount được phát hiện.
- Free space vượt reserve tối thiểu.
- Lock/atomic move capability đã được kiểm thử hoặc xác nhận.

Nếu điều kiện bắt buộc không đạt, fail fast với thông báo chứa logical root ID và error category, tránh ghi dữ liệu vào một vị trí fallback không mong muốn.

## 34. Không tự tạo fallback path khi root lỗi

Nếu /var/lib/app/store không ghi được, tự chuyển sang thư mục temp hoặc user home có thể làm dữ liệu phân tán giữa các lần chạy. Lần sau ứng dụng có thể đọc nhầm store rỗng và tạo dữ liệu mới.

Root path là một phần của identity store. Khi cấu hình sai hoặc volume mất, báo lỗi và yêu cầu xử lý deployment. Không tự đổi location trừ khi có migration protocol rõ ràng.

## 35. Kiểm thử portability

Chạy test trên mọi OS/filesystem được hỗ trợ:

- Windows NTFS.
- Linux ext4/XFS.
- macOS APFS nếu hỗ trợ.
- Container volume.
- Kubernetes persistent volume.
- NFS/SMB nếu triển khai dùng.
- Read-only mount và permission-restricted directory.

Test path parsing, case collision, reserved names, Unicode, ACL, POSIX mode, symlink, atomic move, FileLock, open-handle replacement và restart recovery.

Không đánh dấu portability PASS chỉ dựa trên test unit chạy trong temp directory của một laptop.

## 36. Deployment checklist

Trước khi deploy:

- Storage root có được cấu hình tuyệt đối không?
- Working directory có bị dùng nhầm làm data root không?
- Path có được resolve bằng Path API thay vì nối chuỗi không?
- Filename có portable và không chứa PII không?
- Case sensitivity và Unicode normalization có được xác định không?
- Windows reserved names/UNC/drive prefix có được xử lý không?
- POSIX mode/umask hoặc Windows ACL có đúng không?
- Service identity có quyền thực tế trên parent và child directory không?
- Container UID/GID và volume mount có khớp không?
- Read-only root filesystem có writable volume riêng không?
- Symlink/path traversal/TOCTOU có được xử lý không?
- Atomic move và FileLock đã test trên FileStore đích chưa?
- Network filesystem semantics có được xác minh không?
- Startup probe có tạo, đọc, ghi và xóa file không?
- Disk reserve và root identity có được kiểm tra không?
- Có fail-fast thay vì fallback sang path khác không?

## Kết luận

Đường dẫn và quyền truy cập là một phần của storage contract. Path tương đối, separator, case sensitivity, Unicode, reserved names, ACL, POSIX mode, service identity và volume mount đều có thể làm cùng một ứng dụng hoạt động khác nhau giữa các môi trường.

Dùng Path API, cấu hình root tuyệt đối, filename opaque và relative path có schema. Thiết lập least privilege cho đúng service identity, kiểm tra capability của filesystem và thực hiện startup probe dưới chính identity chạy ứng dụng. Chặn traversal và symlink bằng root confinement cùng parent directory được bảo vệ; không xem normalize hoặc một lần check permission là bảo đảm lâu dài.

Atomic move, FileLock, force và quyền filesystem phụ thuộc provider/OS/mount. Hãy kiểm thử trên đúng volume production và fail fast khi môi trường không đáp ứng contract. Khi path, permission, identity và filesystem capability được kiểm soát rõ, file persistence có thể triển khai nhất quán qua developer machine, server, container và shared storage.

