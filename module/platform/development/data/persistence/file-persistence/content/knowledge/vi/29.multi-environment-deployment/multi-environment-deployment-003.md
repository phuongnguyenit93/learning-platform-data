# Đánh giá khác biệt hành vi tệp trên Windows và Linux

Một file store viết bằng Java có thể chạy tốt trên máy phát triển nhưng gặp lỗi khi triển khai sang hệ điều hành khác. Nguyên nhân thường không nằm ở cú pháp đọc hoặc ghi file, mà ở semantics của filesystem: tên file có phân biệt hoa thường hay không, quyền truy cập được biểu diễn bằng POSIX mode hay Windows ACL, file đang mở có thể bị xóa hay không, rename có thay thế đích nguyên tử không, lock có được chia sẻ giữa process không, và metadata thư mục có được đồng bộ bền vững sau crash hay không.

Không nên xem Windows và Linux là hai filesystem cố định. Windows thường dùng NTFS hoặc ReFS; Linux có thể dùng ext4, XFS, Btrfs, tmpfs hoặc NFS. Một ứng dụng Java còn chạy qua FileSystem provider, JDK version, mount options, container volume và có thể cả SMB/NFS. Vì vậy, thiết kế cần tách phần portable khỏi các capability phải xác minh trên môi trường triển khai.

Mục tiêu là giữ đúng các thuộc tính của file persistence trên mọi môi trường được hỗ trợ: dữ liệu không bị ghi đè ngoài ý muốn, commit có thể phục hồi sau crash, process phối hợp khóa đúng, path không thoát storage root, và ứng dụng báo lỗi rõ khi filesystem không đáp ứng durability contract.

## Bức tranh tổng quan

| Chủ đề | Windows thường gặp | Linux thường gặp | Hệ quả cho Java file store |
|---|---|---|---|
| Case sensitivity | NTFS thường case-preserving và case-insensitive theo mặc định; có thể bật case sensitivity theo thư mục | ext4/XFS thường case-sensitive | Không tạo hai tên chỉ khác chữ hoa/thường |
| Path syntax | Drive letter, UNC, dấu gạch chéo ngược, tên thiết bị và reserved names | Một root /; dấu / là separator, dấu gạch chéo ngược thường là ký tự tên | Dùng Path, tránh nối chuỗi path |
| Quyền | ACL và inheritance | owner/group/mode, ACL và umask | Không giả định POSIX attributes có mặt trên Windows |
| Xóa file đang mở | Thường bị chặn nếu handle không cho share delete | Có thể unlink tên khi handle vẫn mở | Đóng channel trước cleanup; kiểm thử riêng |
| Rename/replace | Có thể lỗi do sharing mode, antivirus hoặc target đang mở | rename cùng filesystem thường thay thế tên nguyên tử | Dùng ATOMIC_MOVE và kiểm thử provider |
| Lock | File lock qua provider/OS; shared mode phụ thuộc implementation | fcntl/flock và advisory semantics tùy provider | Mọi process phải tuân thủ cùng protocol |
| Directory durability | Java không có API portable để flush directory entry | Có thể fsync directory qua native/file channel tùy provider | Phân biệt force file với force tên file trong thư mục |
| Symlink | Symlink, junction, reparse point | Symlink, bind mount, hard link | NOFOLLOW_LINKS không phát hiện mọi alias |
| Timestamp | NTFS thường có độ phân giải cao; API có thể làm tròn | Độ phân giải tùy filesystem/mount | Không dùng mtime làm nguồn chân lý |
| Watch service | Thường dựa trên Windows directory notifications | Thường dựa trên inotify | Event có thể gộp/mất; cần rescan |

Các dòng trên là xu hướng phổ biến, không phải bảo đảm cho mọi filesystem. Hãy xác minh trên đúng JDK, filesystem và mount option sẽ chạy production.

## Path, separator và cách biểu diễn đường dẫn

Windows thường có đường dẫn như:

~~~text
C:\app\data\store\CURRENT
\\server\share\app-data\store\CURRENT
~~~

Linux thường dùng:

~~~text
/var/lib/app/store/CURRENT
~~~

Path thuộc về một FileSystem provider. Path.of dùng default provider của JVM; separator và cách hiểu root phụ thuộc provider đó. Không ghép path bằng root + dấu gạch chéo + name, cũng không tự thay dấu gạch chéo ngược thành dấu gạch chéo xuôi.

~~~java
Path root = Path.of(configuredRoot);
Path manifest = root.resolve("manifests").resolve("CURRENT");
~~~

Đoạn code này giữ cách phân giải path theo provider. Tuy nhiên, nếu tên đến từ input không tin cậy, vẫn phải xác thực trước khi resolve.

### Absolute path và relative path

Trên Windows, absolute path có thể chứa drive letter (C:\...), UNC (\\server\share\...) hoặc dạng root-relative theo drive. Trên Linux, absolute path thường bắt đầu bằng /. Một chuỗi có dấu hai chấm hoặc dấu gạch chéo ngược có thể được hiểu khác nhau giữa provider.

Nếu API chỉ cần một ID hoặc tên file con, đừng nhận một path tùy ý. Hãy xác thực ID theo allowlist rồi tự sinh tên:

~~~java
static Path recordPath(Path storageRoot, String recordId) throws IOException {
    if (recordId == null
            || !recordId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IOException("Record ID không hợp lệ");
    }
    Path root = storageRoot.toRealPath();
    return root.resolve("records")
        .resolve("record-" + recordId + ".dat");
}
~~~

Nếu thật sự cần relative path nhiều cấp, parse bằng provider đích, từ chối absolute/rooted path, từ chối . và .., chuẩn hóa rồi kiểm tra startsWith(root). Kiểm tra cú pháp không chống được symlink ở parent; khi thư mục có thể bị sửa đồng thời, cần thao tác tương đối qua directory handle hoặc bảo vệ quyền thư mục.

Không dùng String.startsWith để kiểm tra containment. Ví dụ /srv/data-evil có cùng prefix ký tự với /srv/data nhưng không phải thư mục con của nó. Dùng Path.startsWith trên cùng provider.

## Case sensitivity và va chạm tên file

NTFS thường giữ nguyên kiểu chữ của tên nhưng so sánh không phân biệt hoa thường theo mặc định. Linux trên ext4/XFS thường phân biệt hoa thường: Record.dat và record.dat là hai tên khác nhau. Windows có thể bật case sensitivity cho từng thư mục; Linux cũng có filesystem hoặc lớp chia sẻ khác với mặc định.

Hệ quả:

- Hai file khác nhau trên Linux có thể va chạm khi backup/restore sang Windows.
- Catalog có thể chứa hai key khác nhau nhưng filesystem đích chỉ cho một entry.
- Một file được tạo dưới tên viết hoa có thể được mở bằng tên viết thường trên filesystem không phân biệt case.
- So sánh chuỗi tên bằng equalsIgnoreCase không mô phỏng chính xác semantics của mọi filesystem và locale.

Chọn quy tắc tên portable: chữ ASCII thường, chữ số, dấu gạch ngang và gạch dưới; tên do ứng dụng sinh; không phân biệt object ID bằng case. Trước khi restore hoặc migrate, phát hiện collision trên đích và dừng thay vì ghi đè.

Có thể kiểm tra capability của thư mục triển khai bằng một probe trong thư mục tạm:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

static boolean isCaseSensitive(Path directory) throws IOException {
    Path lower = Files.createTempFile(directory, "case-probe-a", ".tmp");
    Path upper = lower.resolveSibling(
        lower.getFileName().toString().toUpperCase(Locale.ROOT));
    try {
        return !Files.exists(upper);
    } finally {
        Files.deleteIfExists(lower);
        if (!lower.equals(upper)) {
            Files.deleteIfExists(upper);
        }
    }
}
~~~

Probe chỉ là dấu hiệu cho thư mục cụ thể và cần chạy trong vùng tạm do ứng dụng quản lý. Không dùng nó thay chính sách đặt tên portable.

## Reserved names, ký tự cấm và Unicode

Windows có một số tên thiết bị/reserved name như CON, PRN, AUX, NUL, COM1 và LPT1, kể cả khi có extension trong một số cách truy cập Win32. Tên file cũng bị hạn chế bởi các ký tự như dấu nhỏ hơn, dấu lớn hơn, dấu hai chấm, dấu ngoặc kép, dấu gạch chéo, dấu gạch chéo ngược, dấu gạch đứng, dấu hỏi và dấu sao, cùng các quy tắc về dấu chấm/khoảng trắng cuối tên. Linux cho phép nhiều ký tự hơn; dấu / và byte NUL là các giới hạn quan trọng của pathname.

Unicode có thể có nhiều chuỗi khác nhau hiển thị giống nhau. Một số filesystem hoặc công cụ đồng bộ có thể chuẩn hóa tên theo dạng NFC/NFD; filesystem khác có thể giữ nguyên byte/chuỗi. Vì vậy:

- Dùng ID ASCII ổn định làm tên vật lý.
- Lưu tên hiển thị trong metadata, không dùng làm đường dẫn trực tiếp.
- Nếu phải hỗ trợ Unicode filename, định nghĩa normalization form trong application contract.
- Khi import dữ liệu, phát hiện hai tên normalize về cùng một key.
- Không tự lowercase theo locale mặc định; nếu cần canonical key, dùng Locale.ROOT và một quy tắc đã version hóa.

Không dựa vào việc một tên tạo được trên Linux thì chắc chắn tạo được trên Windows.

## Độ dài path và tên file

Windows truyền thống có giới hạn MAX_PATH trong một số API, thường được nhắc đến là 260 ký tự, nhưng hành vi thực tế phụ thuộc long-path policy, manifest, JDK và API đang dùng. Các phiên bản Windows hiện đại có hỗ trợ đường dẫn dài trong điều kiện cấu hình phù hợp. Linux thường có giới hạn theo từng thành phần tên và tổng pathname do kernel/filesystem đặt ra; NAME_MAX và PATH_MAX có thể khác nhau theo mount.

Không hardcode một giới hạn duy nhất cho mọi môi trường. Thiết kế:

- Giữ tên file ngắn và có cấu trúc.
- Tránh lồng thư mục sâu không cần thiết.
- Dùng hash/ID rút gọn cho tên vật lý, giữ mapping trong manifest.
- Kiểm thử độ dài tối đa trên filesystem đích.
- Báo lỗi có mã rõ khi createFile hoặc open thất bại.

Không cắt tên một cách tùy tiện vì có thể tạo collision. Nếu cần rút gọn, dùng encoding có tính duy nhất và lưu tên logic đầy đủ trong metadata.

## Quyền truy cập: POSIX mode và Windows ACL

Linux thường dùng owner, group và mode bits (rwx), chịu ảnh hưởng của umask khi tạo file. POSIX ACL có thể bổ sung quyền chi tiết. Windows thường dùng Access Control Lists (ACL), inheritance và security descriptor; quyền hiệu lực không thể suy ra chỉ từ một chuỗi rwx.

Java NIO cung cấp các view khác nhau:

- PosixFileAttributeView cho owner/group/permissions trên provider hỗ trợ POSIX.
- AclFileAttributeView cho ACL trên provider hỗ trợ ACL.
- Files.getFileAttributeView trả null nếu view không được hỗ trợ.

~~~java
PosixFileAttributeView posix = Files.getFileAttributeView(
    path, PosixFileAttributeView.class, LinkOption.NOFOLLOW_LINKS);
if (posix != null) {
    Set<PosixFilePermission> permissions =
        posix.readAttributes().permissions();
    // Áp dụng policy POSIX nếu filesystem/provider hỗ trợ.
}

AclFileAttributeView acl = Files.getFileAttributeView(
    path, AclFileAttributeView.class, LinkOption.NOFOLLOW_LINKS);
if (acl != null) {
    List<AclEntry> entries = acl.getAcl();
    // Kiểm tra hoặc thiết lập ACL theo policy Windows.
}
~~~

Không giả định setPosixFilePermissions chạy được trên Windows. Không giả định chmod trong container sẽ có tác dụng như mong muốn trên volume SMB/NFS. Cần kiểm thử quyền hiệu lực bằng cách chạy dưới đúng service account, tạo/mở/xóa file thử trong thư mục store và xác minh kết quả.

Với file store, parent directory cũng quan trọng: quyền ghi vào thư mục có thể cho phép tạo, xóa hoặc rename entry dù file hiện tại có quyền read-only. Bảo vệ storage root và mọi parent khỏi user không tin cậy.

## Symlink, junction, reparse point và mount

Linux thường dùng symbolic link và có thể có bind mount/hard link. Windows hỗ trợ symbolic link, junction và các loại reparse point. Files.isSymbolicLink phát hiện symbolic link ở entry được kiểm tra; nó không phải bộ phát hiện tổng quát cho mọi junction, mount point hoặc hard link.

Các quy tắc:

- Không cho phép input path tùy ý từ caller.
- Kiểm tra path nằm trong storage root theo policy.
- Dùng NOFOLLOW_LINKS khi cần từ chối symlink ở entry cuối.
- Kiểm soát quyền ghi trên parent directories.
- Khi threat model có process thay parent đồng thời, ưu tiên SecureDirectoryStream nếu provider hỗ trợ.
- Kiểm tra FileStore/mount boundary nếu store không cho phép dữ liệu nằm trên volume khác.
- Không follow link trong cleanup tree trừ khi có policy cụ thể.

Một số provider không hỗ trợ SecureDirectoryStream; không âm thầm fallback sang check-then-open nhưng vẫn tuyên bố chống TOCTOU.

## Tạo file, rename và atomic move

Một file store thường ghi file tạm rồi publish bằng rename/move. Cách này có thể cung cấp atomic visibility nếu source và target ở cùng filesystem và provider hỗ trợ atomic move. Nhưng các khác biệt quan trọng vẫn tồn tại:

- ATOMIC_MOVE có thể ném AtomicMoveNotSupportedException.
- Move qua filesystem/volume khác thường không atomic.
- Khi target đã tồn tại, hành vi thay thế với ATOMIC_MOVE có thể phụ thuộc provider; các option khác có thể không được áp dụng theo cách caller mong đợi.
- Windows có thể từ chối rename/delete nếu process khác mở file mà không cho phép delete sharing.
- Antivirus, indexer hoặc backup agent có thể tạm giữ handle khiến thao tác bị sharing violation.
- Linux rename cùng filesystem thường atomic về namespace, nhưng durability sau mất điện còn phụ thuộc sync dữ liệu và thư mục.

Ưu tiên tên generation bất biến, chưa tồn tại, rồi publish bằng atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishNewImmutableFile(
        Path parent,
        String targetName,
        byte[] content) throws IOException {

    Path realParent = parent.toRealPath();
    if (targetName == null
            || !targetName.matches("[a-z0-9_-]{1,100}\\.dat")) {
        throw new IOException("Tên target không thuộc allowlist");
    }
    Path target = realParent.resolve(targetName);
    if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
        throw new FileAlreadyExistsException(target.toString());
    }

    Path temp = Files.createTempFile(realParent, ".write-", ".tmp");
    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        // Dùng target duy nhất, chưa tồn tại; không phụ thuộc replace-existing.
        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
            "Filesystem không hỗ trợ atomic move theo durability policy",
            unsupported);
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Đây là ví dụ cho file bất biến với target duy nhất. Thư mục parent phải do service tin cậy quản lý, không cho process khác tạo entry cạnh tranh; tên target do ứng dụng sinh từ ID duy nhất. Kiểm tra tồn tại trước move không chống TOCTOU nếu attacker có quyền ghi vào parent. Trong production cần xác minh parent/target cùng FileStore và path đã được xác thực. Nếu target là pointer hiện hành như CURRENT và cần thay thế file đang tồn tại, hãy triển khai một adapter publish riêng, kiểm thử semantics replace trên từng provider, hoặc dùng protocol versioned pointer phù hợp. Không giả định ATOMIC_MOVE cùng REPLACE_EXISTING có cùng hành vi trên Windows và Linux.

Nếu atomic move không được hỗ trợ mà atomicity là yêu cầu, fail closed. Không fallback sang copy rồi delete vì reader có thể nhìn thấy file một phần hoặc mất cả source lẫn target giữa chừng.

## Xóa file đang mở

Trên Linux, unlink một pathname thường có thể thành công khi process khác vẫn giữ file descriptor; inode còn tồn tại cho đến khi handle cuối cùng đóng. Process đang giữ handle có thể tiếp tục đọc/ghi qua handle đó, trong khi tên file đã biến mất.

Trên Windows, việc xóa/rename file đang mở phụ thuộc share mode mà handle đã chọn. Nhiều trường hợp Java channel mở file không cho delete sharing, khiến Files.delete thất bại với access denied hoặc sharing violation cho đến khi handle đóng.

Do đó:

- Đóng channel/stream trước khi xóa hoặc replace file.
- Không dựa vào việc Linux cho unlink file đang mở để thiết kế lifecycle portable.
- Không xóa lock file khi có process có thể đang giữ handle.
- Cleanup retry có backoff cho lỗi tạm thời trên Windows, nhưng phải xác minh file vẫn là candidate.
- Không retry vô hạn với mọi AccessDeniedException; có thể là ACL sai hoặc file đang bị giữ.

## File locking và phối hợp process

Java FileChannel.lock()/tryLock() cung cấp API chung, nhưng semantics cuối cùng phụ thuộc provider và OS:

- Trên Linux, FileLock thường được ánh xạ vào cơ chế khóa vùng file của hệ điều hành, chẳng hạn POSIX record lock; tính advisory và tương tác với công cụ ngoài Java phụ thuộc cơ chế/provider.
- Trên Windows, lock vùng file được ánh xạ theo cơ chế OS; thao tác truy cập không tuân thủ có thể bị chặn hoặc không tùy API và share mode.
- Trong cùng JVM, lock chồng lấn có thể ném OverlappingFileLockException.
- Shared lock có thể không được hỗ trợ hoặc được provider xử lý khác nhau.
- NFS/SMB và filesystem phân tán có thể có semantics, cache và failure mode khác local disk.

Thiết kế:

1. Dùng một lock file ổn định, được tạo/provision trước.
2. Không xóa/recreate lock file trong lúc process có thể giữ handle.
3. Tất cả writer, recovery, GC và maintenance tool phải dùng cùng protocol.
4. Ghi owner ID, operation ID và epoch/fencing token nếu có.
5. Dùng deadline cho lock wait và đo wait/hold duration.
6. Với nhiều host, dùng coordinator có fencing nếu FileLock không bảo đảm được yêu cầu.

FileLock không tự cấp fencing token. Nếu process cũ bị pause rồi tiếp tục chạy, storage layer cần từ chối write với epoch cũ.

## Durability: force file và đồng bộ directory entry

FileChannel.force(true) yêu cầu cập nhật nội dung file và metadata liên quan của file ra thiết bị lưu trữ theo contract của provider. Nó không tự bảo đảm rằng tên file vừa tạo hoặc vừa rename trong parent directory đã bền vững qua power loss.

Trên Linux/POSIX, protocol durability thường cần:

1. Ghi temp file.
2. force(true) temp file.
3. Rename trong cùng filesystem.
4. fsync parent directory để đồng bộ thay đổi namespace khi cần bảo đảm sau power loss.

Java NIO không cung cấp một API portable đảm bảo mở và fsync directory trên mọi OS/provider. Một số Linux provider cho phép FileChannel.open(directory, READ).force(true); provider khác có thể từ chối. Windows thường không cho mở directory theo cách đó bằng FileChannel tiêu chuẩn. Vì vậy, nếu durability contract yêu cầu directory flush, cần adapter theo nền tảng hoặc thư viện/native helper đã kiểm chứng; không được bỏ qua lỗi rồi vẫn báo durable.

Phân biệt:

- **Visibility:** process khác nhìn thấy tên/file mới.
- **Atomicity:** reader thấy trạng thái cũ hoặc mới, không thấy trạng thái nửa chừng.
- **Durability:** sau crash/power loss, thay đổi đã commit vẫn tồn tại.

Files.move trả về thành công không tự chứng minh cả ba thuộc tính.

## File attributes và timestamp

BasicFileAttributes.lastModifiedTime có thể khác nhau về độ phân giải và semantics giữa filesystem. Copy, restore, archive extraction hoặc clock adjustment có thể làm timestamp thay đổi. Windows và Linux cũng có metadata khác nhau như creation time, change time, birth time hoặc ctime; Java portable API không biểu diễn mọi khái niệm giống nhau.

Không dùng mtime làm bằng chứng duy nhất để phát hiện thay đổi hoặc quyết định file đã an toàn để xóa. Dùng manifest generation, sequence, digest và file identity theo provider. fileKey có thể null hoặc không ổn định qua provider; chỉ dùng như tín hiệu bổ sung.

Nếu cần đồng bộ timestamp trong backup, ghi rõ loại timestamp nào được giữ và chấp nhận độ phân giải nào. Tránh so sánh FileTime bằng giả định nanosecond luôn được hỗ trợ.

## Encoding, line ending và tên file

Windows thường dùng CRLF cho text file; Linux thường dùng LF. System.lineSeparator trả separator theo nền tảng. Nếu file là format trao đổi hoặc metadata được hash, hãy quy định line ending và encoding rõ ràng:

~~~java
byte[] metadata = json.getBytes(StandardCharsets.UTF_8);
~~~

Không dùng charset mặc định của JVM để serialize dữ liệu bền vững. Với binary format, ghi byte theo format đã định nghĩa, không dùng DataOutputStream.writeUTF nếu wire format cần UTF-8 length-prefix theo chuẩn riêng; writeUTF dùng modified UTF-8.

Nếu hash/checksum file text, line ending khác nhau làm digest khác dù nội dung hiển thị giống nhau. Hãy chuẩn hóa serialization ở tầng format thay vì dựa vào editor hoặc OS.

## File watching và phát hiện thay đổi bên ngoài

WatchService có thể phát event create/modify/delete, nhưng không phải nguồn chân lý:

- Event có thể bị gộp.
- Queue có thể overflow (OVERFLOW).
- Recursive watch thường cần đăng ký từng thư mục.
- Một số network filesystem không hỗ trợ đầy đủ.
- Windows và Linux có cơ chế kernel khác nhau.
- Event modify không chứng minh file đã hoàn tất ghi hoặc force.

Khi nhận OVERFLOW, rescan thư mục và đối chiếu manifest/catalog. Nếu file store được quản lý bởi service, tốt nhất mọi thay đổi đi qua transaction API; watcher chỉ là tín hiệu phát hiện thao tác ngoài luồng.

## Network filesystem và container volume

Một ứng dụng chạy trên Linux container nhưng ghi vào SMB share không có semantics giống ext4 local disk. Tương tự, Windows service có thể ghi lên NFS hoặc volume gắn từ cloud. Các yếu tố cần xác minh:

- Lock propagation giữa client/host.
- Cache và close-to-open consistency.
- Atomic rename trên cùng share.
- Durability của flush/force.
- File timestamp và file identity.
- Behavior khi network partition hoặc server failover.
- Permission mapping giữa UID/GID và Windows ACL.

Nếu yêu cầu file store cần atomic commit, interprocess lock và fsync mạnh, không mặc định network share đáp ứng. Chạy integration test trên đúng loại storage và cấu hình mount production.

## Kiểm thử đa nền tảng bằng Java

Unit test với thư mục tạm có thể chạy trên cả Windows và Linux, nhưng cần phân loại test theo capability. Một số test chỉ hợp lệ trên provider hỗ trợ POSIX permissions, symbolic links hoặc directory channel.

Ví dụ kiểm tra case behavior:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileSystemBehaviorTest {
    @TempDir
    Path temp;

    @Test
    void reportsCaseSensitivityOfThisDirectory() throws Exception {
        Path lower = temp.resolve("probe-a.txt");
        Path upper = temp.resolve("PROBE-A.TXT");
        Files.writeString(lower, "x");
        boolean caseSensitive = !Files.exists(upper);

        // Chỉ ghi nhận capability; không giả định OS nào cũng có cùng kết quả.
        if (!caseSensitive) {
            assertTrue(Files.isSameFile(lower, upper));
        } else {
            assertFalse(Files.exists(upper));
        }
    }

    @Test
    void pathResolveUsesProviderSeparators() {
        Path child = temp.resolve("records").resolve("item-1.dat");
        assertEquals("item-1.dat", child.getFileName().toString());
        assertEquals(temp.getFileSystem(), child.getFileSystem());
    }
}
~~~

Test case-sensitivity chỉ là probe đơn giản và nên được viết thành utility trả về capability; không nên assert một giá trị cố định dựa trên tên OS. Nếu filesystem không phân biệt case, upper có thể tham chiếu cùng file với lower.

### Ma trận kiểm thử khuyến nghị

| Nhóm | Test | Điều cần xác minh |
|---|---|---|
| Path | Separator, drive, UNC, absolute/relative | Không ghép chuỗi; từ chối input ngoài policy |
| Naming | Case collision, Unicode, reserved names | Restore không ghi đè tên va chạm |
| Permissions | Create/read/write/delete dưới service account | ACL/mode đúng trên thư mục và file |
| Symlink | Link ở leaf và parent; junction nếu có | Không thoát storage root |
| Atomic move | Temp và target cùng FileStore; target mới/đã tồn tại | Provider hỗ trợ đúng contract |
| Open handle | Delete/rename khi file đang mở | Ứng dụng đóng handle và retry đúng |
| Lock | Hai thread, hai process, restart owner | Chỉ một writer theo protocol |
| Durability | Force file, rename, crash/power-loss simulation | Recovery thấy commit boundary đúng |
| Timestamp | Copy/restore, độ phân giải | Không dùng mtime làm nguồn chân lý |
| WatchService | Create/modify/delete/overflow | Rescan sau overflow |
| Network storage | SMB/NFS hoặc volume production | Lock, rename, cache và force semantics |
| Path length | Đường dẫn gần giới hạn môi trường | Lỗi được phân loại, không truncate tên |

### Chạy test trên CI

Nên có ít nhất một runner Windows và một runner Linux với cùng JDK major version. Nếu production hỗ trợ nhiều JDK, thêm các version nằm trong support matrix.

Các test capability-dependent cần:

- Phát hiện feature bằng cách thử trong thư mục tạm.
- Skip có lý do khi provider không hỗ trợ; không skip lỗi bất ngờ.
- Ghi OS, filesystem/provider, JDK version và capability vào test report.
- Tách local filesystem test với SMB/NFS integration test.
- Giữ fixture và tên file giống nhau trên cả hai runner.

Không chỉ kiểm tra code compile trên Windows. Những lỗi quan trọng thường chỉ xuất hiện khi thực sự create, rename, delete, lock hoặc force trên filesystem của OS đó.

## Xây dựng abstraction theo capability

Không nên rải điều kiện kiểm tra tên OS khắp codebase. OS name không cho biết filesystem đang mount, provider có hỗ trợ atomic move hay không, hoặc directory sync có hoạt động.

Tạo một capability profile khi khởi tạo store:

| Capability | Cách xác minh | Nếu không hỗ trợ |
|---|---|---|
| Atomic move | Thử move temp trong cùng FileStore | Fail startup nếu commit yêu cầu atomic |
| Replace existing atomically | Test riêng target đã tồn tại | Dùng versioned pointer/protocol khác |
| Directory sync | Adapter/provider test | Không tuyên bố power-loss durability nếu policy yêu cầu |
| POSIX permissions | Kiểm tra attribute view | Dùng ACL hoặc deployment policy |
| SecureDirectoryStream | Kiểm tra stream instance | Fail closed nếu threat model yêu cầu |
| File locking | Test process contention | Dùng coordinator khác hoặc từ chối multi-process |
| Symlink | Test create/read/no-follow | Tắt feature hoặc dùng platform adapter |

Profile nên được log lúc startup, cùng FileStore.name, FileStore.type, provider scheme, OS/JDK version và các capability đã xác minh. Không suy diễn capability chỉ từ tên Windows hoặc Linux.

## Quy trình triển khai và vận hành

1. **Chọn storage target:** local NTFS/ext4/XFS hay SMB/NFS; ghi rõ loại volume trong deployment spec.
2. **Định nghĩa contract:** atomicity, durability, locking, permissions và naming.
3. **Dùng API portable:** Path, Files, FileChannel, UTF-8 và tên file do ứng dụng sinh.
4. **Tách capability adapter:** atomic replace, directory sync, ACL và secure directory operations.
5. **Probe khi startup:** xác minh filesystem đáp ứng policy trước khi mở store.
6. **Chạy CI đa nền tảng:** cùng test suite trên Windows và Linux.
7. **Chạy integration test trên volume thật:** đặc biệt nếu dùng container hoặc network share.
8. **Theo dõi runtime:** lock timeout, atomic move failure, AccessDeniedException, force latency và recovery failure.
9. **Kiểm tra restore:** backup từ một OS phải restore được trên OS còn lại nếu đó là mục tiêu hỗ trợ.
10. **Tài liệu hóa giới hạn:** nêu rõ filesystem/provider nào được hỗ trợ và capability nào bắt buộc.

## Chẩn đoán lỗi thường gặp

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| AccessDeniedException khi delete trên Windows | Handle còn mở, ACL hoặc antivirus giữ file | Đóng handle, kiểm tra ACL, retry có giới hạn |
| Tên file va chạm khi restore sang Windows | Hai tên chỉ khác case | Phát hiện collision trước restore |
| AtomicMoveNotSupportedException | Khác FileStore hoặc provider không hỗ trợ | Dùng cùng filesystem hoặc fail theo policy |
| Lock timeout trên NFS/SMB | Lock service/cache/network issue | Kiểm thử mount; dùng coordinator phù hợp |
| POSIX attribute unsupported | Filesystem/provider không có POSIX view | Dùng ACL/deployment security policy |
| Path invalid trên Windows | Reserved name, ký tự cấm hoặc path quá dài | Sinh tên portable, giới hạn độ dài |
| Digest khác sau copy text | Charset hoặc line ending thay đổi | Serialize UTF-8/format cố định |
| Watch event thiếu | Queue overflow hoặc provider limitation | Rescan và đối chiếu manifest |
| CURRENT mất sau power loss | Directory entry chưa durable | Bổ sung directory sync adapter hoặc điều chỉnh contract |

Không chuyển mọi lỗi AccessDeniedException thành retry. Lỗi có thể là quyền sai, file bị giữ, read-only volume hoặc policy bảo mật. Ghi error code và thông tin resource đã pseudonymize để điều tra.

## Checklist trước khi hỗ trợ Windows và Linux

- [ ] Tên file không phụ thuộc case và không dùng reserved names.
- [ ] ID vật lý chỉ dùng allowlist portable.
- [ ] Path được tạo bằng Path.resolve, không nối chuỗi.
- [ ] Path traversal và symlink parent/leaf được kiểm soát.
- [ ] Không giả định POSIX permissions tồn tại trên mọi provider.
- [ ] Storage root và parent có ACL/ownership phù hợp.
- [ ] Atomic move được kiểm tra trên cùng FileStore.
- [ ] Replace-existing được kiểm thử riêng.
- [ ] Không fallback copy/delete nếu atomicity là yêu cầu.
- [ ] Channel được đóng trước cleanup/replace.
- [ ] Lock file có identity ổn định và process protocol thống nhất.
- [ ] Force file được phân biệt với durability của directory entry.
- [ ] Encoding và line ending của format được quy định rõ.
- [ ] Timestamp không được dùng làm nguồn chân lý cho integrity.
- [ ] WatchService overflow dẫn đến rescan.
- [ ] CI có runner Windows và Linux.
- [ ] Integration test chạy trên đúng volume production.
- [ ] Capability profile được log và policy fail closed khi cần.

## Kết luận

Khả năng chạy đa nền tảng không đến từ việc thay dấu gạch chéo trong path. Windows và Linux có thể khác nhau ở case sensitivity, tên file, path root, quyền, symlink/junction, xóa file đang mở, rename, locking, timestamp và durability của directory entry; filesystem và mount cụ thể còn làm khác biệt lớn hơn. Dùng Java NIO để xử lý Path và byte, chọn tên vật lý portable, giữ file generation bất biến, kiểm tra atomic move/lock/permission trên provider thật, và tách capability đặc thù vào adapter. Chạy cùng test suite trên Windows, Linux và volume production. Nếu một filesystem không đáp ứng atomicity hoặc durability contract bắt buộc, từ chối khởi động hoặc chọn protocol khác thay vì âm thầm hạ mức bảo đảm.
