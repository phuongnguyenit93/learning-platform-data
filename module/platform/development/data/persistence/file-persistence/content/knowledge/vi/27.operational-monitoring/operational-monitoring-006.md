# Phân biệt lỗi dữ liệu với lỗi thiết bị và lỗi quyền truy cập

Khi ứng dụng lưu trữ bằng tệp gặp lỗi, cùng một thông báo tổng quát như IOException có thể xuất hiện trong nhiều tình huống rất khác nhau. Một record có thể sai checksum; ổ đĩa có thể trả lỗi I/O; filesystem có thể hết dung lượng hoặc chuyển sang read-only; process có thể không có quyền đọc file hay tạo file trong thư mục. Nếu phân loại sai, hệ thống có thể retry vô ích, xóa nhầm dữ liệu, tự thay đổi quyền quá rộng hoặc tiếp tục phục vụ dữ liệu đã hỏng.

Chẩn đoán đáng tin cậy phải kết hợp nhiều bằng chứng: loại exception, thao tác đang thực hiện, đường dẫn và FileStore, giai đoạn ghi/force/publish, trạng thái commit, kết quả kiểm tra checksum, danh tính process và thông tin từ hệ điều hành. Một checksum mismatch chứng minh dữ liệu không khớp digest kỳ vọng, nhưng chưa tự chứng minh ổ đĩa hỏng. AccessDeniedException cho biết thao tác bị từ chối, nhưng nguyên nhân có thể là ACL, quyền traverse của thư mục, mount option hoặc file đang bị giữ theo cơ chế chia sẻ của hệ điều hành.

Bài học này trình bày cách phân biệt lỗi toàn vẹn dữ liệu, lỗi thiết bị/filesystem và lỗi quyền truy cập trong Java. Nội dung bao gồm taxonomy lỗi, giới hạn của exception trong Java NIO, quy trình thu thập bằng chứng, ví dụ phân loại, phản ứng an toàn, metric, cảnh báo và kiểm thử trên filesystem thực tế.

## 1. Ba nhóm lỗi cần phân biệt

| Nhóm | Triệu chứng điển hình | Bằng chứng quan trọng |
|---|---|---|
| Lỗi dữ liệu (data integrity) | Checksum sai, record malformed, length không hợp lệ, sequence gap, authentication tag sai | Bytes đã đọc, expected digest, actual digest, record/offset, schema version, commit state |
| Lỗi thiết bị hoặc filesystem | I/O error, volume mất kết nối, read-only filesystem, hết dung lượng, quota, lỗi khi force | Exception/provider reason, FileStore, mount state, OS/device log, lỗi lặp trên nhiều file |
| Lỗi quyền truy cập | Access denied, không mở được file, không tạo/xóa/rename được | Process identity, owner, ACL/POSIX permissions, quyền thư mục cha, mount options, file sharing/lock |

Đây là phân loại theo triệu chứng để chọn bước điều tra. Nguyên nhân gốc có thể giao nhau. Ví dụ, lỗi thiết bị có thể làm bytes đọc ra sai checksum; lỗi quyền có thể xuất hiện sau khi service account hoặc ACL thay đổi; một volume bị mount read-only có thể trông giống lỗi quyền ghi.

## 2. Phân biệt triệu chứng với nguyên nhân gốc

Không nên kết luận nguyên nhân chỉ từ một exception:

- Checksum mismatch chứng minh bytes không khớp digest được lưu, nhưng nguyên nhân có thể là media corruption, manifest sai, phần mềm ghi lỗi, đọc nhầm generation hoặc key/codec không đúng.
- AccessDeniedException chứng minh thao tác bị từ chối bởi provider/OS, nhưng không xác định riêng ACL, ownership, share mode hay mount policy.
- IOException khi read/force cho biết thao tác I/O thất bại, nhưng không đủ để kết luận thiết bị vật lý đã hỏng.
- NoSuchFileException cho biết đường dẫn không tồn tại tại thời điểm kiểm tra; nguyên nhân có thể là cấu hình sai, cleanup race, mount chưa được gắn hoặc file bị xóa.

Ghi nhận hai lớp riêng:

1. **Observed failure:** điều mà ứng dụng có bằng chứng trực tiếp, như checksum mismatch hoặc AccessDeniedException.
2. **Root-cause hypothesis:** giả thuyết như disk failure, ACL change, software bug hoặc mount outage, cần bằng chứng bổ sung.

Dashboard và incident report nên giữ hai trường này riêng để tránh biến phỏng đoán thành kết luận.

## 3. Phân loại lỗi dữ liệu

Lỗi dữ liệu xảy ra khi bytes hoặc cấu trúc đã đọc không thỏa contract của format:

- CRC/SHA checksum không khớp.
- Record header sai magic hoặc version không hỗ trợ.
- Length âm, vượt giới hạn hoặc vượt EOF.
- Payload bị truncate giữa record.
- Sequence hoặc transaction chain có gap.
- Commit marker thiếu hoặc không hợp lệ.
- Signature/HMAC/authentication tag không xác minh được.
- Field bắt buộc thiếu hoặc giá trị vi phạm invariant.
- Index trỏ tới offset nằm ngoài segment hoặc sai generation.

Lỗi dữ liệu có thể được phát hiện sau một lần đọc I/O thành công. Không nên retry đọc cùng bytes vô hạn và mong checksum tự đúng. Cần giữ lại bằng chứng, xác định generation/offset và so sánh với bản sao độc lập.

## 4. EOF bình thường và dữ liệu bị truncate

EOF không phải lúc nào cũng là lỗi:

- Đọc stream tới hết file bằng read() trả -1 là kết thúc bình thường.
- Đọc một frame đã khai báo length 4096 bytes nhưng chỉ nhận 3000 bytes là record thiếu dữ liệu.
- Journal append-only có thể có tail chưa hoàn chỉnh sau crash; chỉ được bỏ tail nếu protocol xác định nó chưa commit.
- Corruption ở giữa vùng đã commit không được xử lý như tail chưa hoàn tất.

Phải biết parser đang mong đợi bao nhiêu bytes và record đó đã commit hay chưa. Không phân loại mọi EOF thành device failure hoặc mọi EOF thành corruption.

## 5. Phân loại lỗi thiết bị và filesystem

Các dấu hiệu có thể liên quan tới volume, filesystem hoặc thiết bị:

- IOException/FileSystemException trong lúc open, read, write hoặc force.
- Provider báo hết dung lượng hoặc quota.
- Filesystem chuyển sang read-only.
- Volume bị unmount, mất kết nối hoặc không phản hồi.
- OS log ghi nhận I/O error, media error, controller reset hoặc filesystem remount.
- Nhiều file độc lập trên cùng FileStore cùng lỗi trong một khoảng thời gian.
- Latency I/O tăng đột ngột, request bị treo hoặc force thất bại.

Một số lỗi được báo qua FileSystemException với reason phụ thuộc hệ điều hành. Java NIO không chuẩn hóa mọi mã lỗi phần cứng và filesystem thành một taxonomy portable. Vì vậy, ứng dụng nên ghi exception type, file, otherFile và reason nếu có, sau đó đối chiếu OS/provider telemetry.

## 6. Hết dung lượng và quota không đồng nghĩa thiết bị hỏng

Các trường hợp cần tách biệt:

| Trường hợp | Diễn giải |
|---|---|
| Filesystem hết data blocks | Không còn chỗ ghi nội dung |
| Hết inode hoặc metadata quota | Còn byte nhưng không tạo thêm file được |
| User/project quota | Volume còn chỗ nhưng quota của service account đã hết |
| Container ephemeral-storage limit | Runtime áp giới hạn riêng |
| Read-only mount | Không cho ghi dù dung lượng còn |
| Device I/O failure | Thiết bị hoặc đường I/O không thực hiện được thao tác |

Không tăng quota hoặc xóa dữ liệu chỉ vì thấy thông báo chung “disk full”. Xác minh đúng volume, user/project quota, inode và trạng thái mount trước.

## 7. Phân loại lỗi quyền truy cập

Lỗi quyền có thể xuất hiện khi:

- Process không có quyền đọc file.
- Process không có quyền ghi hoặc append.
- Process không có quyền traverse một thư mục cha.
- Process không có quyền tạo directory entry trong thư mục đích.
- Process không có quyền xóa hoặc rename file.
- ACL hoặc owner thay đổi sau deployment.
- Service chạy dưới account khác với account tạo dữ liệu.
- Security provider hoặc policy của JVM từ chối thao tác.
- Windows share mode hoặc handle đang mở làm thao tác replace/delete bị từ chối.

Quyền file và quyền thư mục là hai điều khác nhau. Có thể đọc được file khi biết tên nhưng không có quyền liệt kê thư mục; có thể ghi nội dung file hiện có nhưng không có quyền tạo file mới trong thư mục cha.

## 8. Quyền thư mục cha thường bị bỏ sót

Để tạo file mới, process thường cần quyền ghi và traverse trên thư mục cha. Để xóa hoặc rename một entry, quyền trên thư mục chứa entry có thể quan trọng hơn quyền ghi nội dung của file.

Ví dụ:

~~~text
/srv/app-data                 owner=storage, mode=0750
  /generations                owner=storage, mode=0750
    /gen-120                  owner=storage, mode=0750
      /manifest.json          owner=storage, mode=0640
~~~

Nếu service chạy bằng user khác, có thể đọc được một file nhưng không tạo được generation mới. Kiểm tra toàn bộ chuỗi thư mục từ root tới file, gồm ACL, group membership và quyền traverse.

## 9. Các exception Java NIO hữu ích

| Exception | Ý nghĩa gần đúng | Cách điều tra |
|---|---|---|
| AccessDeniedException | Thao tác bị từ chối | Process identity, ACL, parent permissions, mount/share policy |
| NoSuchFileException | Path không tồn tại | Path resolve, mount, cleanup race, deployment config |
| NotDirectoryException | Thành phần path không phải thư mục | Layout hoặc path bị thay đổi |
| FileSystemLoopException | Symlink loop | Kiểm tra symbolic link và path |
| FileAlreadyExistsException | Đích đã tồn tại | Transaction naming hoặc race |
| DirectoryNotEmptyException | Thư mục còn entry | Cleanup ordering và ownership |
| AtomicMoveNotSupportedException | Provider không hỗ trợ atomic move được yêu cầu | Filesystem/provider capability |
| FileSystemException | Lỗi filesystem tổng quát | Reason, OS log, volume state |
| EOFException | Thiếu bytes khi parser đang chờ dữ liệu | Record length, tail state, commit marker |
| ClosedChannelException | Channel đã đóng | Lifecycle và concurrency bug |
| OverlappingFileLockException | Lock chồng lấn trong cùng JVM | Local lock coordination |
| SecurityException | Policy/runtime từ chối thao tác | Security policy và provider |

Các exception này không phải mã lỗi phần cứng chuẩn. Đặc biệt, FileSystemException là lớp tổng quát và có thể bao gồm nhiều tình huống khác nhau.

## 10. Vì sao IOException chung chưa đủ để kết luận?

IOException có thể xuất hiện khi:

- Thiết bị trả lỗi đọc/ghi.
- Filesystem hoặc network share tạm thời không truy cập được.
- Stream bị đóng bất ngờ.
- Provider gặp lỗi khi resolve path.
- Lỗi xảy ra trong wrapper hoặc codec.
- Một thư viện ném IOException cho lỗi logic của nó.

Không viết quy tắc kiểu “catch IOException => disk failure”. Hãy giữ cause chain, operation, path và giai đoạn thực hiện. Nếu chưa có bằng chứng, phân loại là UNKNOWN hoặc FILESYSTEM_OR_DEVICE_UNCONFIRMED.

## 11. Phân loại theo operation phase

Cùng một exception type có ý nghĩa khác nhau tùy thao tác:

| Phase | Câu hỏi cần trả lời |
|---|---|
| Resolve path | Path có đúng, mount có tồn tại, symlink có hợp lệ? |
| Open | Quyền và file handle có được cấp không? |
| Read | I/O có hoàn tất? Có đủ bytes? |
| Parse | Bytes có đúng format, version và length? |
| Verify | Checksum/signature có khớp? |
| Write | Có partial write hoặc ENOSPC? |
| Force | Data/metadata có được yêu cầu flush thành công? |
| Publish | Rename/pointer update có thành công? Commit point đã đổi chưa? |
| Cleanup | Xóa file có bị chặn bởi quyền, lock hoặc reader lease? |

Ghi phase giúp phân biệt lỗi trước commit với lỗi sau commit. Ví dụ, force thất bại trước publish có thể để candidate chưa commit; lỗi khi cleanup sau publish không có nghĩa transaction chính đã thất bại.

## 12. Commit state quyết định cách phản ứng

Với một write transaction:

~~~text
WRITE TEMP
   |
   v
FORCE TEMP
   |
   v
VERIFY TEMP
   |
   v
PUBLISH CURRENT / RENAME
   |
   v
VERIFY COMMIT POINT
   |
   v
CLEANUP OLD FILES
~~~

Nếu lỗi trước publish, giữ file hiện hành và coi candidate là chưa commit. Nếu lỗi sau publish nhưng trước khi xác minh, kết quả có thể chưa rõ; đọc lại commit point và recovery metadata trước khi retry. Nếu lỗi chỉ xảy ra ở cleanup, không rollback commit đã xác minh chỉ vì xóa file cũ thất bại.

## 13. Không retry mù khi write outcome chưa rõ

Một write hoặc force có thể đã hoàn tất một phần trước khi exception được trả về. Nếu ứng dụng gửi lại một thao tác tăng số dư hoặc append record mà không có operation ID, dữ liệu có thể bị nhân đôi.

Quy tắc:

- Retry read chỉ khi lỗi có thể phục hồi và retry không che giấu integrity failure.
- Retry write phải dùng transaction/operation ID ổn định.
- Sau lỗi force hoặc publish, đọc lại journal, manifest và CURRENT để xác định commit state.
- Không ghi đè candidate hoặc tạo attempt mới trước khi biết transaction trước đã commit hay chưa.
- Nếu commit state không thể xác minh, chuyển sang recovery/maintenance thay vì đoán.

## 14. Thu thập bằng chứng trước khi sửa

Khi có lỗi, ghi nhận tối thiểu:

- Timestamp có timezone.
- Service instance, process ID và service account.
- Operation ID, transaction ID và generation.
- Operation phase: open/read/parse/verify/write/force/publish/cleanup.
- Path đã resolve và FileStore tương ứng.
- Exception class, cause chain, message và FileSystemException reason.
- Expected bytes, actual bytes, offset và record ID nếu có.
- Expected checksum và actual checksum nếu verify thất bại.
- Commit state trước/sau lỗi.
- Số lần retry và kết quả từng lần.
- OS, filesystem/provider và volume identity.

Không log payload, secret, encryption key hoặc thông tin nhạy cảm. Có thể log digest, record ID đã ẩn danh và offset để điều tra.

## 15. Java: phân loại lỗi theo bằng chứng

Đoạn code sau tách các trường hợp nhận diện được khỏi lỗi filesystem/device chưa đủ bằng chứng:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.channels.NonReadableChannelException;
import java.nio.channels.NonWritableChannelException;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.AccessDeniedException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.FileSystemException;
import java.nio.file.FileSystemLoopException;
import java.nio.file.InvalidPathException;
import java.nio.file.NoSuchFileException;
import java.nio.file.NotDirectoryException;

final class StorageFailureClassifier {

    enum Kind {
        DATA_INTEGRITY,
        ACCESS,
        PATH_OR_CONFIGURATION,
        CONFLICT,
        CAPABILITY_OR_COORDINATION,
        FILESYSTEM_OR_DEVICE_UNCONFIRMED,
        IO_UNCLASSIFIED,
        UNKNOWN
    }

    static Kind classify(
            Throwable failure,
            boolean parserExpectedMoreBytes) {

        if (failure == null) {
            return Kind.UNKNOWN;
        }
        if (hasCause(failure, DataIntegrityException.class)
                || (parserExpectedMoreBytes
                    && hasCause(failure, EOFException.class))) {
            return Kind.DATA_INTEGRITY;
        }
        if (hasCause(failure, AccessDeniedException.class)
                || hasCause(failure, SecurityException.class)) {
            return Kind.ACCESS;
        }
        if (hasCause(failure, NoSuchFileException.class)
                || hasCause(failure, NotDirectoryException.class)
                || hasCause(failure, FileSystemLoopException.class)
                || hasCause(failure, InvalidPathException.class)) {
            return Kind.PATH_OR_CONFIGURATION;
        }
        if (hasCause(failure, FileAlreadyExistsException.class)
                || hasCause(failure, DirectoryNotEmptyException.class)) {
            return Kind.CONFLICT;
        }
        if (hasCause(failure, AtomicMoveNotSupportedException.class)
                || hasCause(failure, NonReadableChannelException.class)
                || hasCause(failure, NonWritableChannelException.class)
                || hasCause(failure, OverlappingFileLockException.class)) {
            return Kind.CAPABILITY_OR_COORDINATION;
        }
        if (hasCause(failure, FileSystemException.class)) {
            return Kind.FILESYSTEM_OR_DEVICE_UNCONFIRMED;
        }
        if (hasCause(failure, IOException.class)) {
            return Kind.IO_UNCLASSIFIED;
        }
        return Kind.UNKNOWN;
    }

    private static boolean hasCause(
            Throwable failure,
            Class<? extends Throwable> expectedType) {
        for (Throwable current = failure;
             current != null;
             current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
            if (current.getCause() == current) {
                break;
            }
        }
        return false;
    }

    static final class DataIntegrityException extends IOException {
        DataIntegrityException(String message) {
            super(message);
        }
    }
}
~~~

Ví dụ yêu cầu Java 17 trở lên nếu dùng thêm record trong phần diagnostic phía dưới; classifier này dùng các API exception có trong Java NIO. Tham số parserExpectedMoreBytes chỉ nên bật khi parser đã đọc header hợp lệ và đang chờ phần payload bắt buộc. EOF ở cuối stream bình thường không phải lỗi dữ liệu.

FILESYSTEM_OR_DEVICE_UNCONFIRMED cố ý không khẳng định phần cứng hỏng. Cần đối chiếu reason, volume state và OS telemetry trước khi nâng mức thành device failure.

## 16. Giữ cause chain và suppressed exceptions

Try-with-resources có thể thêm lỗi đóng channel vào suppressed exceptions khi một lỗi khác đã xảy ra. Khi log, giữ:

- Exception chính.
- Cause chain.
- Suppressed exceptions.
- Operation phase và transaction ID.

Không chỉ log getMessage() rồi bỏ stack trace/cause. Một IOException bên ngoài có thể bọc AccessDeniedException hoặc lỗi provider cụ thể bên trong.

## 17. Kiểm tra path mà không làm thay đổi dữ liệu

Trước tiên xác định:

- Path cấu hình là absolute hay relative?
- Working directory của service là gì?
- Path đã normalize và resolve tới đâu?
- Thành phần thư mục cha nào tồn tại?
- Có symlink hoặc mount point bất ngờ không?
- Path có nằm trên FileStore dự kiến không?

Files.exists(path) có thể trả false khi JVM không xác định được sự tồn tại do lỗi quyền hoặc I/O. Vì vậy, false không luôn có nghĩa file chắc chắn không tồn tại. Files.isReadable/isWritable cũng chỉ là kiểm tra tại thời điểm gọi, không bảo đảm thao tác kế tiếp sẽ thành công.

Không tự tạo file hoặc thư mục khi gặp NoSuchFileException nếu chưa xác minh đó là directory được phép tạo. Tự động tạo path sai có thể khiến service ghi vào filesystem gốc hoặc thư mục rỗng do mount chưa được gắn.

## 18. Kiểm tra FileStore và dung lượng

Java NIO cho phép lấy FileStore từ một path tồn tại:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

record FileStoreSnapshot(
        String name,
        String type,
        long totalBytes,
        long usableBytes,
        long unallocatedBytes) {
}

static FileStoreSnapshot inspectFileStore(Path existingPath)
        throws IOException {
    FileStore store = Files.getFileStore(existingPath);
    return new FileStoreSnapshot(
            store.name(),
            store.type(),
            store.getTotalSpace(),
            store.getUsableSpace(),
            store.getUnallocatedSpace());
}
~~~

existingPath phải tồn tại và nằm trên volume cần chẩn đoán. Nếu file đích không tồn tại, dùng thư mục cha tồn tại gần nhất. Nếu getFileStore hoặc getUsableSpace cũng ném IOException, ghi nhận đó là một lỗi quan sát độc lập; không thay bằng giá trị 0 rồi kết luận volume đã đầy.

getUsableSpace là snapshot và có thể không phản ánh đầy đủ quota của container, user hoặc project. Đối chiếu với metric của nền tảng.

## 19. Kiểm tra quyền truy cập

Các bước kiểm tra:

1. Xác nhận service account thực tế.
2. Xác nhận owner/group của file và mọi thư mục cha.
3. Kiểm tra quyền read/write/execute hoặc traverse.
4. Kiểm tra ACL nếu filesystem hỗ trợ.
5. Kiểm tra mount option read-only.
6. Kiểm tra file handle, lock và share mode.
7. So sánh với một path khác cùng volume mà service được phép truy cập.

POSIX permissions không có trên mọi provider. Java có PosixFileAttributeView và AclFileAttributeView; phải kiểm tra view có hỗ trợ trước khi dùng. Không giả định một bảng permission POSIX có thể mô tả đầy đủ ACL trên Windows hoặc network share.

## 20. Ví dụ đọc POSIX permissions có điều kiện

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermissions;

static String readPosixMode(Path path) throws IOException {
    PosixFileAttributeView view = Files.getFileAttributeView(
            path, PosixFileAttributeView.class);
    if (view == null) {
        return "POSIX permissions không được provider hỗ trợ";
    }
    return PosixFilePermissions.toString(
            view.readAttributes().permissions());
}
~~~

Không dùng đoạn kiểm tra này để tự động chmod hoặc nới quyền. Nếu thiếu quyền, sửa owner/group/ACL đúng phạm vi theo quy trình quản trị; không đặt quyền mở rộng như 777 để làm lỗi biến mất.

## 21. Read-only filesystem và AccessDeniedException

Hai trường hợp có thể giống nhau:

- Process không có quyền ghi theo ACL.
- Filesystem được mount read-only.

AccessDeniedException thường gợi ý quyền hoặc policy, nhưng provider có thể dùng exception khác cho read-only mount. Kiểm tra mount state và OS/provider reason. Nếu toàn bộ file trên volume đều không ghi được và OS báo read-only, khả năng là mount/filesystem state; nếu chỉ một path bị từ chối, kiểm tra ACL/owner/parent directory.

Không remount read-write một filesystem bị chuyển read-only do lỗi integrity trước khi đọc OS log và xác định nguyên nhân. Một số filesystem chủ động remount read-only để bảo vệ dữ liệu sau lỗi.

## 22. Phát hiện lỗi thiết bị bằng bằng chứng độc lập

Một lỗi I/O đáng nghi cần được đối chiếu:

- OS event log hoặc kernel log có device/media/controller error.
- Volume có bị disconnect, reset hoặc remount không?
- Nhiều file độc lập trên cùng device có cùng lỗi không?
- Một bản copy/replica trên device khác có checksum đúng không?
- Đọc lại có tạo ra cùng bytes/digest không?
- Lỗi xảy ra ở một process hay nhiều process?
- Storage provider có metric latency, timeout hoặc error rate tăng không?

Không chạy stress test ghi/đọc lên volume production đang nghi hỏng. Dùng công cụ chẩn đoán được phê duyệt và ưu tiên giữ nguyên bằng chứng trước khi sửa chữa.

## 23. Checksum mismatch cần điều tra theo chuỗi

Khi checksum sai:

1. Ghi generation, segment, record ID, offset và expected digest.
2. Ghi actual digest từ bytes vừa đọc.
3. Xác minh manifest/checkpoint digest có đáng tin không.
4. Kiểm tra version, encoding, compression và encryption key.
5. Đọc bản sao độc lập hoặc replica nếu có, không ghi đè nguồn lỗi.
6. So sánh bytes hoặc digest từ nguồn khác.
7. Đối chiếu OS/device logs và các lỗi I/O trước đó.
8. Chọn restore/rebuild/quarantine theo recovery policy.

Nếu replica có digest đúng còn bản gốc sai, lỗi nằm ở một bản lưu hoặc đường đọc cụ thể. Nếu mọi bản sao đều có cùng bytes nhưng digest kỳ vọng khác, kiểm tra manifest/version/software pipeline trước khi kết luận media corruption.

## 24. Bảng quyết định ban đầu

| Quan sát | Phân loại ban đầu | Hành động đầu tiên |
|---|---|---|
| Checksum mismatch sau khi read hoàn tất | Data integrity failure | Cách ly artifact, giữ bytes và xác minh bản sao độc lập |
| Record length vượt file size | Truncation/format failure | Kiểm tra commit state và tail protocol |
| AccessDeniedException khi open | Access failure suspected | Kiểm tra service identity, ACL và parent traversal |
| NoSuchFileException | Path/configuration hoặc cleanup race | Xác minh path, mount và ownership |
| IOException khi force | I/O outcome chưa rõ | Kiểm tra commit point, FileStore và OS logs |
| FileSystemException với reason ENOSPC | Capacity/quota | Dừng admission, kiểm tra quota/inode/free space |
| Volume chuyển read-only | Filesystem state | Giảm/dừng write, thu thập OS evidence |
| Nhiều path trên cùng volume cùng lỗi I/O | Device/filesystem failure suspected | Kiểm tra volume và failover theo runbook |
| AtomicMoveNotSupportedException | Provider capability | Kiểm tra filesystem và commit protocol |
| OverlappingFileLockException | Coordination bug | Kiểm tra local mutex và lock lifecycle |

Đây là bước triage, không phải kết luận cuối cùng. Cập nhật phân loại khi có thêm bằng chứng.

## 25. Phản ứng với lỗi dữ liệu

Khi phát hiện integrity failure:

- Dừng sử dụng artifact sai checksum cho các quyết định nghiệp vụ.
- Giữ nguyên file và metadata để điều tra.
- Đánh dấu generation/segment không đủ điều kiện phục vụ.
- Đọc từ replica hoặc backup đã verify nếu policy cho phép.
- Rebuild index chỉ khi dữ liệu nguồn đã được xác minh.
- Không tự động sửa checksum trong manifest để khớp bytes lỗi.
- Không bỏ qua record hỏng ở giữa log đã commit.

Nếu chỉ có tail chưa commit bị truncate, recovery có thể bỏ tail theo protocol. Nếu corruption nằm trong vùng đã commit, cần dừng hoặc chuyển degraded mode theo policy; không giả định phần sau vẫn đáng tin.

## 26. Phản ứng với lỗi thiết bị/filesystem

Khi có bằng chứng volume/device failure:

1. Dừng nhận write mới trên volume bị ảnh hưởng.
2. Xác định transaction nào đã commit và transaction nào có outcome chưa rõ.
3. Không xóa staging, journal hoặc file cũ một cách tự động.
4. Thu thập OS/provider logs và volume metrics.
5. Chuyển sang replica hoặc volume dự phòng theo runbook đã diễn tập.
6. Verify checksum sau khi đọc/copy từ nguồn thay thế.
7. Chỉ đưa volume trở lại phục vụ sau kiểm tra integrity và capacity.

Retry có giới hạn có thể phù hợp với lỗi transient đã nhận diện, nhưng retry vô hạn hoặc ghi tiếp trên thiết bị có dấu hiệu lỗi có thể làm tăng hư hại và che mất bằng chứng.

## 27. Phản ứng với lỗi quyền truy cập

Khi lỗi được xác định là access:

- Xác nhận service account đang chạy thực tế.
- Kiểm tra owner, group, ACL và quyền trên từng thư mục cha.
- Xác minh mount option và share mode.
- Sửa đúng quyền tối thiểu cần thiết.
- Kiểm tra lại thao tác cụ thể: open, append, create, rename hoặc delete.
- Ghi lại thay đổi quyền và thời điểm.

Không tự động đổi owner hoặc chmod rộng từ bên trong ứng dụng. Ứng dụng có thể không đủ quyền và cũng không phải nơi thích hợp để thay đổi chính sách bảo mật.

## 28. Lỗi trong cleanup không đồng nghĩa lỗi commit

Một transaction có thể đã publish thành công nhưng cleanup file cũ thất bại do AccessDeniedException hoặc device error:

~~~text
candidate written and forced
        |
        v
CURRENT published and verified
        |
        v
delete old generation -> AccessDeniedException
~~~

Trong tình huống này, generation mới đã commit; generation cũ còn lại có thể chiếm dung lượng nhưng không làm transaction mới thất bại. Ghi cleanup failure riêng, retry theo policy và giữ nguyên commit point.

Ngược lại, nếu lỗi xảy ra khi publish CURRENT và chưa biết pointer đã đổi hay chưa, phải đọc lại pointer và journal để xác định. Không báo transaction failed rồi tạo một transaction mới có operation ID khác.

## 29. Liveness, readiness và health check

Health check nên phân biệt:

- Liveness: process còn hoạt động và có thể phản hồi kiểm tra cơ bản.
- Readiness: service có thể thực hiện thao tác cần thiết trên storage hiện hành.
- Storage integrity: manifest/segment/checkpoint được xác minh theo policy.
- Capacity: volume còn đủ headroom cho loại thao tác sắp nhận.

Không nên để một lỗi backup hoặc cleanup phụ làm liveness fail nếu service vẫn có thể phục vụ dữ liệu an toàn. Ngược lại, nếu CURRENT không đọc được hoặc integrity chưa xác minh, readiness phải phản ánh trạng thái degraded/not-ready theo contract.

Health check không nên ghi file tùy tiện vào thư mục dữ liệu. Nếu cần kiểm tra write permission, dùng một health directory được chỉ định, file probe có tên duy nhất và cleanup có kiểm soát. Không xóa hoặc thay file nghiệp vụ để thử quyền.

## 30. Metric cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| storage_read_failures_total | Lỗi đọc |
| storage_write_failures_total | Lỗi ghi |
| storage_force_failures_total | Lỗi force |
| storage_publish_failures_total | Lỗi commit/publish |
| storage_cleanup_failures_total | Lỗi cleanup |
| data_checksum_failures_total | Checksum mismatch |
| data_parse_failures_total | Record/manifest parse failure |
| data_truncation_failures_total | Thiếu bytes trong vùng bắt buộc |
| access_denied_total | Thao tác bị từ chối |
| path_resolution_failures_total | Lỗi path/mount/configuration |
| filesystem_exception_total | FileSystemException chưa phân loại |
| filesystem_usable_bytes | Dung lượng JVM được provider báo có thể dùng |
| filesystem_read_only | Trạng thái read-only nếu nền tảng cung cấp |
| storage_io_latency | Latency đọc/ghi/force |
| recovery_required_total | Số lần cần recovery |

Gắn nhãn theo volume ID, operation phase, exception class và service instance. Tránh gắn nhãn path đầy đủ hoặc transaction ID có cardinality rất cao vào metric; các chi tiết đó phù hợp hơn với log có kiểm soát.

## 31. Log chẩn đoán có cấu trúc

Một event có thể có dạng:

~~~json
{
  "event": "storage_operation_failed",
  "operation": "FORCE",
  "failureKind": "FILESYSTEM_OR_DEVICE_UNCONFIRMED",
  "exceptionClass": "java.nio.file.FileSystemException",
  "pathId": "data-volume-a",
  "generation": "gen-120",
  "transactionId": "tx-882",
  "phase": "BEFORE_PUBLISH",
  "commitState": "NOT_CONFIRMED",
  "retryable": false
}
~~~

Không đưa message exception chưa lọc vào metric label. Log cần có correlation ID và stack trace/cause khi phù hợp, nhưng phải loại bỏ secret, user data và path chứa thông tin nhạy cảm.

## 32. Cảnh báo và ngưỡng vận hành

Cảnh báo nên dựa trên số lần, tỷ lệ, thời gian và phạm vi:

- Checksum mismatch dù chỉ một lần trên dữ liệu committed cần cảnh báo mức cao.
- Access denied tăng sau deployment gợi ý sai service account hoặc ACL.
- Nhiều FileSystemException trên cùng volume trong thời gian ngắn gợi ý storage outage.
- Force latency tăng có thể báo trước vấn đề I/O.
- Usable space thấp hoặc inode gần cạn cần giảm admission.
- Read-only mount cần dừng write và điều tra.
- Cleanup failure kéo dài làm tăng orphan bytes nhưng không nhất thiết là commit failure.

Không đặt một ngưỡng duy nhất cho mọi lỗi. Data integrity, access và device failure có mức độ ảnh hưởng khác nhau và cần người nhận cảnh báo phù hợp.

## 33. Tránh các kiểm tra gây tác dụng phụ

Một số thao tác kiểm tra có thể làm thay đổi trạng thái:

- Tạo file probe trong data directory.
- Ghi bytes vào file hiện hành.
- Chạy fsck hoặc repair tool trên volume đang được mount.
- Thay ACL/owner để thử lại.
- Xóa file tạm chưa xác minh owner.
- Remount filesystem read-write.

Chỉ thực hiện thao tác thay đổi khi có runbook và quyền phù hợp. Chẩn đoán ban đầu nên ưu tiên read-only inspection, log và metric. Nếu cần probe ghi, dùng path riêng và protocol có cleanup an toàn.

## 34. Kiểm thử phân loại lỗi

Test unit cho classifier nên bao gồm:

- DataIntegrityException trực tiếp và được bọc trong IOException.
- EOFException khi parser đang chờ payload bắt buộc.
- EOF bình thường khi stream đã kết thúc.
- AccessDeniedException.
- SecurityException.
- NoSuchFileException và NotDirectoryException.
- FileSystemLoopException.
- FileAlreadyExistsException.
- AtomicMoveNotSupportedException.
- OverlappingFileLockException.
- FileSystemException không có reason.
- IOException chung.
- Cause chain nhiều tầng và suppressed exception.

Kiểm tra classifier không gán IOException chung thành device failure. Kiểm tra nó không bỏ qua AccessDeniedException chỉ vì exception này cũng là một dạng FileSystemException.

## 35. Kiểm thử trên filesystem thật hoặc môi trường cô lập

Integration test nên mô phỏng:

- File bị truncate giữa record.
- Bytes bị sửa làm checksum mismatch.
- Manifest trỏ nhầm generation.
- File permission bị thu hồi.
- Không có quyền traverse thư mục cha.
- Không có quyền tạo file mới hoặc rename.
- Read-only mount.
- Volume đầy hoặc quota exceeded.
- Hết inode nếu môi trường test hỗ trợ.
- Symlink loop hoặc path không còn tồn tại.
- Atomic move không được hỗ trợ.
- File bị process khác giữ handle/lock.
- Network share tạm thời mất kết nối.
- Force/read trả lỗi I/O nếu test platform hỗ trợ.

Không làm đầy hoặc unmount volume production để kiểm thử. Dùng volume test, container quota, filesystem image hoặc fault injection ở tầng provider.

## 36. Kiểm thử tính đúng của phản ứng

Không chỉ xác minh rằng exception được phân loại đúng. Hãy kiểm tra hệ thống phản ứng đúng:

| Failure | Invariant cần kiểm tra |
|---|---|
| Checksum mismatch | Không phục vụ artifact sai; không sửa expected digest |
| Corrupt committed record | Không âm thầm bỏ qua hoặc truncate log |
| ENOSPC trước publish | CURRENT cũ vẫn hợp lệ |
| Force outcome không rõ | Recovery xác định commit state trước retry |
| Access denied khi cleanup | Commit đã xác minh vẫn được giữ |
| Access denied khi read | Readiness phản ánh không thể phục vụ dữ liệu |
| Read-only mount | Không tiếp tục nhận write |
| Device I/O error | Không xóa evidence; failover có verification |
| Missing path | Không tự tạo thư mục sai ngoài policy |

## 37. Quy trình triage đề xuất

Khi storage operation thất bại:

1. Ghi operation ID, transaction ID, generation và phase.
2. Giữ nguyên exception, cause chain và suppressed exceptions.
3. Xác định observed failure: integrity, access, path, filesystem/device, conflict hay unknown.
4. Xác minh commit state trước khi retry hoặc cleanup.
5. Kiểm tra path, service identity và FileStore.
6. Kiểm tra quota, usable space, inode và read-only state nếu có.
7. Kiểm tra ACL/owner/parent traversal khi có dấu hiệu access.
8. Kiểm tra OS/device logs khi có dấu hiệu I/O.
9. Nếu integrity failure, giữ artifact và so sánh replica/backup độc lập.
10. Chọn phản ứng theo runbook; không thay đổi dữ liệu trước khi có bằng chứng.
11. Ghi root-cause hypothesis riêng với observed failure.
12. Sau xử lý, chạy integrity check và smoke test trước khi mở readiness.

## 38. Những sai lầm thường gặp

- **Gán mọi IOException là disk failure:** IOException quá tổng quát. Giữ cause và operation phase.
- **Gán mọi AccessDeniedException là ACL sai:** có thể là share mode, mount policy hoặc provider behavior.
- **Gán checksum mismatch là ổ đĩa hỏng:** kiểm tra manifest, version, codec, key và replica.
- **Coi NoSuchFileException là permission error:** kiểm tra path, mount và cleanup race.
- **Retry mọi lỗi:** integrity và access failure thường không tự hết; write outcome có thể chưa rõ.
- **Chạy chmod rộng để sửa nhanh:** tạo lỗ hổng quyền và che giấu cấu hình sai.
- **Tự tạo path khi file thiếu:** có thể ghi vào mount point chưa được gắn.
- **Xóa file tạm khi gặp lỗi I/O:** có thể xóa evidence hoặc transaction chưa được xác định.
- **Rollback commit vì cleanup thất bại:** cleanup và commit là hai phase riêng.
- **Dựa vào Files.exists/isReadable làm bằng chứng tuyệt đối:** đây là snapshot và có thể không phân biệt được mọi lỗi.
- **Chỉ xem log ứng dụng:** cần đối chiếu FileStore, OS, filesystem và device telemetry.
- **Gộp triệu chứng với root cause:** giữ hai trường riêng trong incident.

## 39. Quy trình vận hành đề xuất

Để phân biệt lỗi trong production:

1. Chuẩn hóa operation phase và failure category trong storage layer.
2. Ghi exception class, cause chain, path ID, volume ID và commit state.
3. Tách data-integrity validation khỏi thao tác I/O.
4. Dùng checksum/record validation để phát hiện bytes sai.
5. Dùng FileStore và telemetry nền tảng để quan sát volume/capacity.
6. Kiểm tra service identity, owner, ACL và quyền thư mục cha khi có access failure.
7. Không suy ra device failure từ IOException chung.
8. Không suy ra ACL failure chỉ từ một lần AccessDeniedException.
9. Dừng write khi volume read-only hoặc device error được xác nhận.
10. Giữ nguyên artifact lỗi để điều tra; restore từ nguồn độc lập đã verify khi cần.
11. Retry write bằng operation ID ổn định sau khi xác định commit state.
12. Chỉ mở readiness khi storage và dữ liệu cần phục vụ đã qua kiểm tra.

## Kết luận

Phân biệt lỗi dữ liệu, lỗi thiết bị/filesystem và lỗi quyền truy cập cần dựa trên bằng chứng kết hợp, không chỉ dựa vào một exception hoặc message. Checksum, framing và semantic validation xác định lỗi toàn vẹn; FileStore, provider reason và OS/device telemetry giúp điều tra lỗi volume; service identity, ACL và quyền thư mục cha giúp xác định access failure. IOException chung phải giữ ở trạng thái chưa phân loại cho tới khi có thêm dữ liệu. Trước khi retry, rollback hoặc cleanup, luôn xác minh commit state để tránh nhân đôi thay đổi hoặc xóa evidence. Khi chưa chắc nguyên nhân, ghi rõ observed failure và root-cause hypothesis riêng, bảo toàn dữ liệu và chọn phản ứng thận trọng.
