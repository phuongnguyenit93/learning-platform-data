# Triển khai ghi thay thế với tệp tạm và bước công bố

Khi cập nhật một file đang được ứng dụng sử dụng, ghi trực tiếp vào file đích có thể để lại nội dung chỉ được ghi một phần nếu process dừng, thiết bị trả lỗi hoặc ứng dụng bị crash. Reader có thể thấy file bị truncate, header mới đi cùng payload cũ hoặc một record chỉ có một nửa. Với file đóng vai trò snapshot, manifest, cấu hình hoặc index, trạng thái trung gian này có thể làm cả store không đọc được.

Một giao thức thay thế an toàn tách thao tác thành hai giai đoạn: chuẩn bị một file tạm hoàn chỉnh và công bố file đó bằng một thao tác thay thế có tính nguyên tử trên filesystem hỗ trợ. File tạm được tạo cùng thư mục với file đích để tránh khác filesystem; ứng dụng ghi hết bytes, force dữ liệu theo durability policy, đóng file, rồi mới publish. Nếu bước chuẩn bị thất bại, file đích cũ vẫn được giữ.

Bài học này trình bày cách triển khai safe replace trong Java bằng Path, Files và FileChannel. Nội dung phân biệt atomic visibility với durability, xử lý giới hạn của ATOMIC_MOVE, đồng bộ nhiều writer, reader đang mở file, cleanup file tạm, crash recovery, metadata/permissions và kiểm thử trên filesystem triển khai.

## 1. Vấn đề khi ghi trực tiếp vào file đích

Giả sử file hiện hành chứa snapshot hợp lệ:

~~~text
snapshot.dat
  generation = 41
  records = 100000
  checksum = valid
~~~

Ứng dụng cần thay bằng generation 42. Nếu mở file đích với TRUNCATE_EXISTING rồi ghi nội dung mới:

~~~text
open snapshot.dat with truncate
write header generation 42
write first 30% of payload
PROCESS CRASH
~~~

Sau crash, generation 41 đã mất và generation 42 chưa hoàn chỉnh. Startup không thể phục hồi từ file đó nếu không có bản sao hoặc journal khác.

Các lỗi tương tự có thể xảy ra khi:

- Disk hoặc filesystem hết dung lượng giữa lúc ghi.
- Process bị kill trước khi write hoàn tất.
- Exception xuất hiện khi serialize record.
- Force thất bại.
- Reader mở file trong lúc writer đang truncate/ghi.
- Hai writer cùng ghi một path.

## 2. Mô hình prepare rồi publish

Thay vì sửa file hiện hành tại chỗ, tạo file tạm cùng thư mục:

~~~text
storage/
  snapshot.dat          <- file hiện hành
  .replace-a91f.tmp     <- file đang chuẩn bị
~~~

Quy trình:

~~~text
CREATE TEMP FILE
      |
      v
WRITE COMPLETE CONTENT
      |
      v
VALIDATE LENGTH / CHECKSUM
      |
      v
FORCE TEMP FILE
      |
      v
CLOSE TEMP FILE
      |
      v
ATOMIC MOVE TO TARGET
      |
      v
OPTIONALLY FORCE PARENT DIRECTORY
      |
      v
PUBLISHED
~~~

File đích chỉ được thay ở bước publish. Nếu serialize, write, verify hoặc force thất bại trước bước đó, file cũ vẫn là bản được công bố.

## 3. Ba khái niệm phải tách biệt

| Khái niệm | Ý nghĩa |
|---|---|
| Atomic visibility | Reader mới không quan sát file đích ở trạng thái ghi dở; thao tác publish xuất hiện như một lần chuyển đổi theo semantics của provider |
| Durability | Sau khi hệ thống xác nhận thành công, dữ liệu và metadata cần thiết tồn tại qua crash/power loss theo bảo đảm của filesystem và storage backend |
| Concurrency control | Nhiều writer không ghi đè kết quả của nhau hoặc tạo ra state dựa trên một phiên bản cũ |

Atomic move không tự bảo đảm dữ liệu đã được flush bền vững xuống storage. Force file không ngăn hai writer cùng publish. FileLock không tự làm một chuỗi thao tác nhiều file trở thành transaction.

Một thiết kế đúng phải giải quyết cả ba vấn đề theo contract của ứng dụng.

## 4. Vì sao file tạm phải nằm cùng thư mục?

ATOMIC_MOVE thường chỉ được hỗ trợ trong cùng filesystem. Nếu file tạm được tạo ở /tmp nhưng file đích nằm trên một volume khác, move có thể thất bại với AtomicMoveNotSupportedException hoặc lỗi provider tương ứng.

Tạo file tạm làm sibling của file đích giúp:

- Cả hai path thường nằm trên cùng filesystem.
- Bước rename/move có cơ hội được thực hiện nguyên tử.
- Quyền và ownership có thể được quản lý trong cùng thư mục.
- Cleanup file tạm nằm trong phạm vi storage root.

Không xem việc cùng thư mục là bằng chứng tuyệt đối rằng provider hỗ trợ atomic move. Vẫn phải kiểm tra và kiểm thử trên filesystem thực tế.

## 5. Tạo tên file tạm duy nhất

Không dùng một tên cố định như snapshot.tmp cho mọi writer. Hai process có thể cùng mở và ghi đè file tạm của nhau.

Dùng Files.createTempFile với thư mục cha:

~~~java
Path temporary = Files.createTempFile(
        target.getParent(),
        ".replace-",
        ".tmp");
~~~

Provider tạo tên không trùng với file hiện có tại thời điểm tạo. Prefix nên đủ dài theo yêu cầu API. Tên file tạm không nên chứa dữ liệu nhạy cảm.

Nếu cần recovery hoặc audit, có thể ghi operation ID vào metadata riêng hoặc dùng naming convention có ID ngẫu nhiên. Không dựa vào tên file tạm để kết luận nội dung đã commit.

## 6. Thứ tự ghi an toàn

Một thứ tự điển hình:

1. Resolve và validate target path.
2. Tạo file tạm trong cùng thư mục.
3. Ghi toàn bộ bytes.
4. Kiểm tra byte count và checksum nếu format có.
5. Gọi FileChannel.force(true).
6. Đóng channel.
7. Publish bằng Files.move với ATOMIC_MOVE theo policy.
8. Force metadata thư mục cha nếu nền tảng hỗ trợ và durability contract yêu cầu.
9. Ghi nhận commit/publish thành công.

Không publish trước khi ghi và verify xong. Không trả acknowledgement thành công trước commit point.

## 7. Java: ghi toàn bộ bytes vào file tạm

FileChannel.write có thể ghi ít bytes hơn số bytes còn lại trong ByteBuffer. Cần lặp cho tới khi buffer hết:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path temporary, byte[] content)
        throws IOException {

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
}
~~~

createTempFile đã tạo file trước đó, nên đoạn code mở lại file với WRITE và TRUNCATE_EXISTING. force(true) yêu cầu force cả nội dung file và metadata file theo khả năng của provider. Đóng channel sau force giúp kết thúc lifecycle handle trước bước move.

Nếu nội dung được serialize theo stream, dùng FileChannel hoặc OutputStream trên file tạm và bảo đảm flush/close thành công trước publish. Với FileChannel, flush không thay thế force.

## 8. Java: triển khai safe replace cơ bản

Ví dụ sau yêu cầu Java 17 trở lên và minh họa replace một file bằng byte array:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileReplace {

    static void replace(Path requestedTarget, byte[] content)
            throws IOException {

        Path target = requestedTarget.toAbsolutePath().normalize();
        Path parent = target.getParent();
        if (parent == null
                || !Files.isDirectory(
                        parent, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Thư mục cha không tồn tại hoặc không hợp lệ");
        }
        if (Files.isSymbolicLink(target)) {
            throw new IOException(
                    "Từ chối replace target là symbolic link");
        }

        Path temporary = Files.createTempFile(
                parent, ".replace-", ".tmp");
        boolean published = false;
        Throwable primaryFailure = null;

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

            try {
                Files.move(
                        temporary,
                        target,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException unsupported) {
                throw new IOException(
                        "Filesystem không hỗ trợ atomic replace theo policy",
                        unsupported);
            }

            published = true;
        } catch (IOException | RuntimeException | Error failure) {
            primaryFailure = failure;
            throw failure;
        } finally {
            if (!published) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupFailure) {
                    if (primaryFailure != null) {
                        primaryFailure.addSuppressed(cleanupFailure);
                    } else {
                        throw cleanupFailure;
                    }
                }
            }
        }
    }
}
~~~

Ví dụ không tạo thư mục cha, không tự đổi permissions và không có cơ chế lock giữa nhiều writer. Caller phải cung cấp parent đã được provision và phối hợp writer theo protocol. Trong hệ thống thật, content nên được serialize/validate trước khi gọi hoặc được ghi streaming vào file tạm.

## 9. Giới hạn quan trọng của ATOMIC_MOVE và REPLACE_EXISTING

Java NIO quy định khi ATOMIC_MOVE được chỉ định, các option khác có thể bị bỏ qua theo contract của Files.move. Nếu target đã tồn tại, hành vi replace hay fail phụ thuộc implementation/provider. Vì vậy, không thể chỉ nhìn thấy ATOMIC_MOVE trong code rồi kết luận mọi filesystem đều thay thế file hiện có theo cùng cách.

Trước khi dùng direct atomic replacement:

- Xác minh provider hỗ trợ atomic move trong cùng filesystem.
- Xác minh hành vi khi target đã tồn tại.
- Kiểm thử trên đúng OS, filesystem, container volume và storage driver.
- Xác định ứng dụng sẽ làm gì nếu move không được hỗ trợ.

Nếu contract yêu cầu atomic replacement mà provider không hỗ trợ, hãy fail closed và giữ file cũ. Không âm thầm fallback sang copy hoặc move thường rồi vẫn báo atomic success.

## 10. Fallback sang move thường có thể làm lộ trạng thái trung gian

Move không có ATOMIC_MOVE có thể được thực hiện theo cách không nguyên tử, tùy provider. Một số trường hợp có thể copy rồi xóa source; crash giữa các bước có thể để lại target chưa hoàn chỉnh hoặc cả hai file.

Nếu ứng dụng cho phép fallback, phải công bố rõ durability/visibility guarantee thấp hơn và có protocol riêng như:

- Writer lock độc quyền.
- Backup/rollback file cũ.
- Temporary target và commit marker.
- Reader chỉ mở file được manifest xác nhận.
- Recovery xử lý trạng thái dở dang.

Nếu API hứa atomic replacement, không được âm thầm đổi sang fallback không nguyên tử.

## 11. Atomic move không đồng nghĩa power-loss durability

Một quy trình có thể có atomic visibility nhưng vẫn chưa đủ bền vững khi mất điện:

~~~text
write temp
move temp to target
return success
power loss
~~~

Nếu file tạm chưa được force trước move, metadata thư mục chưa được persist hoặc backend không bảo đảm flush semantics, sau reboot target có thể không ở trạng thái mong muốn.

Durability policy thường cần:

1. Force file tạm trước publish.
2. Atomic move.
3. Force parent directory metadata nếu filesystem/platform hỗ trợ và yêu cầu bảo đảm rename qua power loss.
4. Xác minh lại commit point trong recovery.

Java NIO không cung cấp một API portable để force directory trên mọi provider. Việc mở directory bằng FileChannel và gọi force(true) có thể hoạt động trên một số hệ điều hành/provider nhưng có thể bị từ chối ở nơi khác. Nếu cần bảo đảm power-loss durability, phải xác minh semantics của nền tảng và storage backend, hoặc dùng native/provider-specific integration đã được kiểm thử.

## 12. Tạo và force file tạm trước khi publish

Không nên:

~~~text
truncate target
write new content
force target
~~~

Nên:

~~~text
create sibling temp
write all bytes
verify temp content
force temp
close temp
publish temp over target
~~~

Force file tạm trước khi publish bảo đảm nội dung candidate đã được gửi qua durability boundary mà provider hỗ trợ trước khi nó trở thành file hiện hành.

Nếu cần verify bằng cách đọc lại file tạm, thực hiện trước publish. Khi verify thất bại, giữ target cũ và cleanup temp theo policy.

## 13. Xác minh file tạm trước khi công bố

Với file snapshot hoặc manifest, có thể kiểm tra:

- Byte count thực tế.
- Header magic và format version.
- Record count.
- Checksum của payload.
- Generation ID.
- Schema version.
- Các invariant nghiệp vụ.

Không chỉ kiểm tra file tạm tồn tại hoặc có kích thước lớn hơn 0. File serialize có thể chứa bytes nhưng vẫn sai format.

## 14. Tạo checksum từ chính bytes được ghi

Nếu checksum được tính trước khi serialize xong, có thể digest không tương ứng với bytes trên disk. Nên tính digest trên luồng bytes canonical được ghi hoặc đọc lại temp để verify.

Ví dụ đọc lại và hash file tạm:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new AssertionError(impossible);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

Với file lớn, đọc lại tăng I/O nhưng cho phép xác minh bytes đã được lưu qua filesystem. Có thể tính digest trong lúc serialize và đồng thời kiểm tra byte count; quyết định có cần read-after-write verification phụ thuộc durability/risk policy.

## 15. Publish file tạm và xử lý target hiện có

Khi target chưa tồn tại, atomic move có thể công bố tên file mới. Khi target đã tồn tại, provider quyết định có thể thay entry đó atomically hay không theo semantics của ATOMIC_MOVE.

Không dùng chuỗi thao tác:

~~~text
delete target
move temp to target
~~~

Giữa delete và move, reader có thể thấy target không tồn tại. Nếu move thất bại, file cũ đã mất. Đây không phải atomic replacement.

Không đổi tên target cũ đi rồi đổi tên temp vào target mà không có protocol recovery; đó là nhiều thao tác riêng và có crash window.

## 16. Phương án generation bất biến và CURRENT pointer

Khi provider không có semantics replace target đủ tin cậy hoặc cần reader pin phiên bản cũ, dùng immutable generation:

~~~text
store/
  generations/
    gen-41.bin
    gen-42.bin
  CURRENT
~~~

Quy trình:

1. Ghi gen-42.bin bằng file tạm.
2. Force và verify gen-42.bin.
3. Đưa generation mới vào tên bất biến.
4. Tạo file CURRENT.tmp chứa gen-42 và digest.
5. Force CURRENT.tmp.
6. Atomic publish CURRENT.tmp thành CURRENT.
7. Reader đọc CURRENT một lần, mở đúng generation và giữ handle/lease.
8. Cleanup gen-41 chỉ sau khi không còn reader/backup/reference cần nó.

Đây là mô hình copy-on-write. Data file không bị thay tại chỗ; chỉ pointer nhỏ được công bố. Tuy vậy, CURRENT vẫn cần một thao tác publish có semantics đã kiểm thử. Mô hình này giảm phạm vi thay thế và giúp reader giữ snapshot cũ.

## 17. Atomic replace và multi-file consistency

Một atomic move chỉ thay một directory entry/file path. Nó không atomically thay cả nhóm:

~~~text
snapshot.dat
index.dat
manifest.json
CURRENT
~~~

Nếu từng file được replace riêng, crash có thể để snapshot mới đi cùng index cũ. Với nhiều artifact, ghi tất cả vào generation mới, verify, rồi publish một manifest/CURRENT duy nhất làm commit point.

Reader chỉ sử dụng artifact được manifest của generation chỉ định. Không tự ghép file mới nhất của từng thư mục.

## 18. Nhiều writer cần lock hoặc compare-and-swap

Atomic replace không ngăn lost update:

~~~text
Writer A reads generation 10
Writer B reads generation 10
Writer A prepares generation 11A
Writer B prepares generation 11B
Writer A publishes 11A
Writer B publishes 11B
~~~

Publish của B có thể ghi đè kết quả A dù cả hai lần move đều nguyên tử. Cần serialize writer hoặc kiểm tra base generation:

- Stable interprocess lock giữ trong toàn bộ read-modify-publish.
- Transaction coordinator.
- Compare-and-swap trên generation/version nếu backend hỗ trợ.
- Fencing token để writer cũ không thể publish sau khi mất ownership.

Nếu dùng FileLock, lock file phải ổn định, không bị replace hoặc delete. Trong cùng JVM cần local mutex để tránh overlapping lock. Test phải chạy nhiều process trên đúng filesystem.

## 19. Java: dùng lock bao quanh read-modify-publish

Ví dụ khái niệm:

~~~java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = lockChannel.lock()) {

    byte[] current = Files.readAllBytes(target);
    byte[] updated = transform(current);
    AtomicFileReplace.replace(target, updated);
}
~~~

Ví dụ giả định lockPath là stable lock file riêng và mọi writer tuân thủ cùng protocol. Với cùng JVM, cần mutex cục bộ trước khi gọi lock để tránh OverlappingFileLockException. Với network filesystem, phải xác minh FileLock thực sự phối hợp liên tiến trình; nếu không, dùng coordinator khác.

Không giữ lock qua thời gian dài hơn cần thiết nếu có thể chuẩn bị nội dung từ immutable snapshot, nhưng phải bảo đảm base generation không đổi trước publish.

## 20. Reader đang mở file khi writer publish

Reader nên mở file một lần rồi đọc qua cùng handle:

~~~text
Reader A opens target -> old file handle
Writer publishes new file at target path
Reader B opens target -> new file
Reader A continues using its already-open handle
~~~

Trên một số filesystem, reader đang giữ handle có thể tiếp tục đọc nội dung cũ sau rename; trên nền tảng khác, việc replace có thể bị từ chối nếu sharing mode không cho phép. Không giả định mọi OS/provider có hành vi giống nhau.

Nếu reader cần một snapshot nhất quán qua nhiều file, dùng generation ID và manifest, không mở từng file theo path CURRENT nhiều lần trong cùng request.

## 21. Không đọc CURRENT nhiều lần trong một operation

Một reader có thể:

1. Đọc CURRENT để lấy gen-41.
2. Mở snapshot gen-41.
3. Đọc CURRENT lần nữa và nhận gen-42.
4. Mở index gen-42.

Kết quả là snapshot và index thuộc hai generation khác nhau. Reader phải chụp generation ID một lần, xác minh manifest của nó, rồi dùng tất cả artifact từ cùng generation trong suốt operation.

Nếu generation có thể bị GC trong lúc reader dùng, đăng ký reader lease/pin trước khi sử dụng theo protocol.

## 22. Quyền và metadata của file thay thế

Replace bằng file tạm tạo ra một file object mới. Không mặc định rằng owner, group, ACL, POSIX mode, DOS attributes, timestamps hoặc extended attributes của file cũ sẽ được giữ nguyên.

Trước khi publish, xác định metadata policy:

- Dùng quyền mặc định an toàn của file mới.
- Sao chép một tập thuộc tính được cho phép từ target cũ.
- Đặt owner/group/ACL theo deployment policy.
- Giữ hoặc reset timestamps theo mục đích.
- Xác minh file mới có thể được process cần thiết đọc sau publish.

Không sao chép mù mọi ACL từ file cũ nếu ACL có thể chứa principal không còn hợp lệ hoặc quyền quá rộng. Metadata phải được áp dụng lên temp trước publish để reader không thấy file đã công bố nhưng thiếu quyền.

## 23. Permissions trên file tạm

Files.createTempFile thường tạo file với quyền mặc định an toàn theo provider, nhưng chi tiết phụ thuộc filesystem. Nếu ứng dụng cần POSIX mode cụ thể, có thể truyền FileAttribute lúc tạo hoặc áp dụng attribute lên temp trước publish.

Không tạo file tạm world-readable rồi mới chmod sau khi publish. Dữ liệu nhạy cảm phải có permission đúng trước khi trở thành file hiện hành.

Với Windows ACL, POSIX permissions không phải abstraction đầy đủ. Dùng AclFileAttributeView hoặc policy của nền tảng và kiểm tra thực tế.

## 24. Symlink và path validation

Target path có thể bị thay bằng symbolic link nếu thư mục cha cho phép process khác sửa. Normalize path không ngăn symlink escape hoặc TOCTOU.

Biện pháp:

- Chỉ ghi trong storage root có quyền kiểm soát chặt.
- Từ chối target là symbolic link nếu format không cho phép.
- Dùng tên file do ứng dụng tạo, không lấy path tùy ý từ user input.
- Xác minh parent directory và quyền ownership.
- Cân nhắc SecureDirectoryStream nếu provider hỗ trợ và cần thao tác tương đối an toàn với directory handle.
- Không cho process không tin cậy tạo hoặc rename entry trong thư mục storage.

Ví dụ safe replace phía trên là skeleton cho thư mục do ứng dụng sở hữu. Nó không loại bỏ mọi race giữa kiểm tra symlink và move nếu attacker có thể sửa thư mục đồng thời.

## 25. Xử lý lỗi trước publish

Nếu lỗi xảy ra khi serialize, write, verify hoặc force:

- Không thay target.
- Ghi failure phase và operation ID.
- Giữ cause chain.
- Cleanup temp nếu xác định temp thuộc operation hiện tại và không còn writer dùng.
- Nếu cleanup thất bại, ghi orphan temp để GC xử lý sau.
- Không retry bằng operation ID mới nếu đây là một transaction logic đang được caller retry.

Nếu lỗi xảy ra trong move và outcome không rõ, không giả định target cũ vẫn còn. Đọc lại target/manifest, kiểm tra generation ID và digest để xác định commit point. Không bắt đầu write mới trước khi resolve trạng thái transaction trước.

## 26. Crash-state matrix

| Thời điểm crash | Trạng thái có thể còn | Recovery |
|---|---|---|
| Trước khi tạo temp | Target cũ | Dùng target cũ |
| Sau tạo temp, trước write | Target cũ và temp rỗng | Xác minh ownership rồi cleanup temp |
| Giữa lúc write | Target cũ và temp dở dang | Không publish temp; cleanup sau khi xác minh |
| Sau write, trước force | Target cũ và temp có thể chưa durable | Không coi temp là candidate đã chuẩn bị |
| Sau force, trước move | Target cũ và temp hoàn chỉnh | Có thể xác minh và tiếp tục hoặc cleanup theo transaction state |
| Trong move | Provider-dependent outcome | Đọc lại target và commit metadata |
| Sau move, trước directory force | Target mới có thể đã visible; power-loss durability chưa chắc | Recovery kiểm tra CURRENT/manifest và backend semantics |
| Sau publish và durability barrier | Target mới đã commit theo contract | Dùng target mới |
| Sau publish, cleanup temp | Temp thường đã được move; cleanup idempotent | Kiểm tra và hoàn tất cleanup |

Không dùng timestamp file để tự động chọn bản mới nhất nếu có nhiều temp. Dùng operation ID, generation, checksum và commit record.

## 27. Cleanup file tạm và orphan

File tạm có thể còn lại sau crash. Cleanup cần:

- Nhận diện chính xác namespace/pattern của temp do ứng dụng tạo.
- Kiểm tra process/transaction owner không còn hoạt động.
- Kiểm tra temp không được manifest hoặc recovery journal tham chiếu.
- Dùng grace period nếu cần.
- Xóa theo batch và ghi audit.
- Có thể chạy lại mà không làm thay đổi file đã publish.

Không xóa mọi file có suffix .tmp trong storage root; file tạm của một thư viện hoặc transaction khác có thể còn đang dùng.

## 28. Không dùng backup rename như một transaction hai bước

Một cách thường thấy:

~~~text
move target -> target.bak
move temp -> target
delete target.bak
~~~

Đây là nhiều thao tác riêng. Crash sau bước đầu có thể để target không tồn tại; crash sau bước hai có thể để backup cũ và target mới; cleanup có thể thất bại. Reader có thể thấy khoảng trống giữa các bước.

Nếu cần rollback version cũ, dùng immutable generation và manifest pointer hoặc một journal mô tả trạng thái transaction. Không giả định chuỗi rename là một transaction atomic.

## 29. Khi file đích là manifest hoặc CURRENT

Manifest/CURRENT thường nhỏ nhưng quyết định reader mở generation nào. Cần:

- Ghi manifest tạm đầy đủ.
- Bao gồm generation ID, schema version, artifact inventory và checksum.
- Force file tạm.
- Publish theo atomic move semantics đã kiểm thử.
- Force parent directory nếu policy/platform hỗ trợ.
- Reader xác minh manifest trước khi mở artifact.

Nếu CURRENT mới được publish nhưng generation file thiếu, startup phải phát hiện integrity failure và không tự tạo file rỗng thay thế.

## 30. File replacement trong Java với nội dung lớn

Không nhất thiết phải serialize toàn bộ nội dung thành byte[] vì file lớn có thể gây áp lực heap. Có thể:

1. Tạo sibling temp.
2. Mở OutputStream hoặc FileChannel trên temp.
3. Serialize theo record/chunk.
4. Cập nhật checksum và byte count theo stream.
5. Flush và force.
6. Verify metadata/checksum.
7. Đóng handle.
8. Publish.

Giới hạn kích thước record, buffer và số writer đồng thời. Nếu serializer lỗi giữa chừng, temp bị bỏ và target cũ vẫn được giữ.

## 31. Đặt timeout và cancellation

Một write lớn có thể kéo dài. Cancellation phải dừng trước publish nếu candidate chưa hoàn chỉnh:

- Kiểm tra cancellation giữa các chunk.
- Không bỏ qua force chỉ vì request bị timeout.
- Nếu cancellation xảy ra sau force nhưng trước publish, temp có thể được cleanup hoặc resume theo protocol.
- Nếu move đã publish, trả kết quả dựa trên commit state; không báo cancelled như thể thay đổi chưa xảy ra.

Timeout của HTTP request không tự rollback một file replace đã commit. Operation ID và transaction status giúp caller truy vấn kết quả sau timeout.

## 32. Kiểm thử atomic replacement

Test cần bao gồm:

- Target cũ được giữ nếu serializer ném exception.
- Target cũ được giữ nếu write thất bại.
- Target cũ được giữ nếu force thất bại trước publish.
- Temp và target cùng parent/FileStore.
- File mới có đúng bytes, size và checksum.
- Move thất bại không làm ứng dụng báo thành công.
- AtomicMoveNotSupportedException được xử lý theo policy.
- Target đã tồn tại được replace đúng trên provider thực tế.
- Reader mới không thấy file ghi dở.
- Reader đang mở file có hành vi đúng theo OS/provider.
- Permissions/ACL sau replace đúng policy.
- Symlink target bị xử lý theo policy.
- Hai writer không làm mất update.
- Orphan temp được cleanup an toàn.

## 33. Kiểm thử crash và process restart

Đặt fault injection tại:

~~~text
after temp create
after partial write
after complete write
after force
before move
after move
after parent directory force
before cleanup
~~~

Chạy writer trong process con, dừng process tại từng boundary, rồi khởi động recovery process mới. Xác minh:

- Target luôn là version cũ hoặc version mới hợp lệ theo commit protocol.
- Không có target chứa prefix của version mới và suffix của version cũ.
- Candidate chưa publish không được coi là current.
- Nếu publish đã xảy ra, operation ID/generation cho phép xác định kết quả.
- Orphan temp không được dùng như dữ liệu đã commit.

Kill process không mô phỏng hoàn toàn mất điện vì OS page cache có thể tiếp tục flush. Muốn kiểm tra power-loss durability phải dùng môi trường fault injection ở tầng filesystem/block device hoặc storage test platform.

## 34. Kiểm thử trên filesystem triển khai

Atomic move, force, open directory và file sharing có thể khác nhau giữa:

- Linux local filesystem.
- Windows NTFS.
- macOS filesystem.
- Docker bind/named volume.
- Kubernetes CSI block volume.
- NFS hoặc SMB.
- Network/cloud filesystem.

Test trên local temp directory chỉ chứng minh hành vi của provider trong test. Với production, tạo integration suite chạy trên cùng loại volume/driver và cùng mount options. Ghi nhận rõ provider nào hỗ trợ atomic replacement của target đã tồn tại.

## 35. Quan sát hoạt động replace

Log có cấu trúc nên ghi:

| Field | Ý nghĩa |
|---|---|
| operationId | ID ổn định của lần replace |
| targetId | Tên logic/path ID đã che thông tin nhạy cảm |
| tempId | ID file tạm |
| phase | CREATE, WRITE, VERIFY, FORCE, PUBLISH, DIRECTORY_FORCE, CLEANUP |
| oldGeneration | Version trước |
| newGeneration | Version candidate |
| expectedBytes | Số bytes dự kiến |
| actualBytes | Số bytes ghi/đọc thực tế |
| checksum | Digest của candidate |
| atomicMoveSupported | Kết quả capability trên provider |
| commitState | NOT_PUBLISHED, PUBLISHED, UNKNOWN |
| duration | Thời gian từng phase |

Metric hữu ích:

- file_replace_attempts_total.
- file_replace_failures_total theo phase.
- file_replace_force_duration.
- file_replace_publish_duration.
- file_replace_atomic_unsupported_total.
- file_replace_orphan_temp_count.
- file_replace_bytes_written.

Không đưa full path, payload hoặc secret vào metric label. Log path cần được giới hạn quyền truy cập.

## 36. Những sai lầm thường gặp

- **Ghi trực tiếp vào target:** crash có thể làm mất bản cũ. Ghi temp rồi publish.
- **Tạo temp ở /tmp:** có thể khác filesystem. Tạo sibling temp.
- **Gọi write một lần:** FileChannel có thể ghi partial. Lặp tới khi buffer hết.
- **Không force temp:** move có thể công bố bytes chưa đạt durability policy.
- **Coi ATOMIC_MOVE bảo đảm thay target trên mọi provider:** hành vi target đã tồn tại phụ thuộc provider. Kiểm thử semantics.
- **Fallback copy rồi vẫn báo atomic:** reader có thể thấy trạng thái trung gian. Fail closed hoặc công bố contract khác.
- **Delete target rồi move temp:** tạo khoảng trống và có thể mất file cũ.
- **Nghĩ atomic move giải quyết nhiều writer:** lost update vẫn xảy ra. Dùng lock/version check.
- **Replace nhiều file riêng lẻ:** crash có thể tạo generation hỗn hợp. Dùng immutable generation và một manifest pointer.
- **Quên metadata/permissions:** file mới có thể không đọc được hoặc lộ dữ liệu.
- **Xóa mọi file .tmp:** có thể xóa candidate của transaction khác. Cleanup theo ownership và state.
- **Coi force là bảo đảm power-loss trên mọi backend:** semantics phụ thuộc provider và storage stack.
- **Dùng shutdown hook để hoàn tất replace:** hook có thể không chạy. Commit phải tự bền vững.

## 37. Quy trình triển khai đề xuất

Một repository method thay thế file nên:

1. Nhận target path đã được kiểm soát và operation ID ổn định.
2. Xác minh parent directory và store ownership.
3. Lấy writer lock hoặc xác minh base generation.
4. Serialize candidate vào sibling temp với tên duy nhất.
5. Ghi hết bytes bằng vòng lặp xử lý partial write.
6. Tính/kiểm tra byte count, format và checksum.
7. Force temp theo durability policy.
8. Đóng temp channel.
9. Publish bằng atomic move nếu provider hỗ trợ đúng semantics.
10. Force parent directory khi nền tảng hỗ trợ và contract yêu cầu.
11. Xác minh commit point nếu kết quả publish không rõ.
12. Ghi nhận success/operation result.
13. Cleanup orphan temp theo transaction ownership.
14. Nhả writer lock sau khi trạng thái đã xác định.

Với state nhiều file, ghi generation bất biến và publish một manifest/CURRENT pointer. Reader pin generation trước khi dùng; GC chỉ xóa generation cũ khi không còn reference.

## Kết luận

Safe replace bảo vệ file hiện hành bằng cách chuẩn bị nội dung mới ở một file tạm cùng thư mục, ghi và verify đầy đủ, force theo durability policy rồi mới publish. Atomic move giúp tránh để reader mới thấy nội dung ghi dở khi filesystem/provider hỗ trợ, nhưng không tự bảo đảm power-loss durability, không giải quyết lost update và không thay thế transaction cho nhiều file. Java NIO có giới hạn về semantics replace target đã tồn tại và force directory; cần kiểm thử đúng provider, OS, container volume và storage driver. Nếu atomic replacement không được hỗ trợ, không âm thầm fallback rồi vẫn tuyên bố atomic. Với dữ liệu nhiều artifact, dùng generation bất biến và một manifest pointer làm commit point. Khi lỗi hoặc crash, giữ file cũ, xác minh commit state và cleanup temp theo ownership thay vì đoán từ tên hoặc timestamp.
