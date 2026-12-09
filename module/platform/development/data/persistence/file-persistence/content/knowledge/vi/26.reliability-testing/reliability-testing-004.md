# Kiểm thử tệp thiếu, quyền truy cập và dung lượng không đủ

Một ứng dụng lưu trữ bằng tệp phải xử lý được những lỗi môi trường rất bình thường: file chưa tồn tại, thư mục cha bị xóa, process không có quyền đọc hoặc ghi, volume hết dung lượng, quota của tài khoản bị vượt, hoặc thao tác ghi chỉ hoàn thành một phần rồi thất bại. Những lỗi này có thể xuất hiện trong lúc khởi động, đọc dữ liệu, ghi record, publish snapshot, tạo backup hoặc cleanup.

Không thể chứng minh độ tin cậy chỉ bằng cách kiểm thử đường đi thành công. Cần chủ động tạo lỗi ở đúng ranh giới I/O và xác minh các invariant sau lỗi: dữ liệu cũ vẫn còn hợp lệ, file tạm không bị coi là committed, ứng dụng trả lỗi có thể phân loại, retry không nhân đôi dữ liệu và recovery có thể xác định trạng thái cuối cùng.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Kiểm thử lỗi thiếu file, quyền truy cập và dung lượng phải gắn với ghi nguyên tử, force, khóa liên tiến trình, kiểm soát toàn vẹn, backup và recovery để lỗi của filesystem không biến thành mất dữ liệu âm thầm.

Sau bài học, người học có thể:

- Xây dựng fault model cho file missing, access denied và storage full.
- Phân biệt file không tồn tại với file không thể kiểm tra do thiếu quyền.
- Kiểm thử quyền đọc, ghi, tạo, xóa và traverse directory.
- Hiểu khác biệt giữa POSIX permissions, Windows ACL và quyền hiệu lực của process.
- Kiểm thử ENOSPC, EDQUOT và lỗi phát sinh sau partial write.
- Phân biệt kiểm tra dung lượng trước ghi với khả năng cấp phát thực tế.
- Dùng test double hoặc fault injection để mô phỏng lỗi I/O có thể lặp lại.
- Xác minh atomic write giữ nguyên file cũ khi prepare thất bại.
- Kiểm tra force, close, move và cleanup khi có lỗi.
- Tổ chức integration test an toàn trong CI và trên filesystem triển khai.

## 1. Xây dựng fault model trước khi viết test

Liệt kê các thao tác file và lỗi có thể xảy ra:

| Thao tác | Lỗi có thể gặp | Hành vi cần xác minh |
| --- | --- | --- |
| Mở file đọc | File missing, access denied, path cha missing | Phân biệt not found và permission |
| Tạo file mới | Parent missing, read-only directory, quota | Không tạo file dở được xem là hợp lệ |
| Ghi file | ENOSPC, EDQUOT, I/O error, partial write | Không publish dữ liệu chưa hoàn chỉnh |
| Force/flush | I/O error, storage failure | Không báo commit khi durability chưa đạt |
| Close | Lỗi ghi trễ khi đóng stream/channel | Không bỏ qua lỗi close |
| Atomic move | Quyền không đủ, filesystem khác, unsupported | File hiện hành vẫn ở trạng thái xác định |
| Delete | Access denied, file đang mở, directory not empty | Không xóa nhầm và có thể retry |
| Đọc metadata | Parent inaccessible, permission denied | Không diễn giải lỗi truy cập thành file absent |

Fault model cần xác định lỗi nào là tạm thời, lỗi nào cần operator can thiệp, thao tác nào có thể retry và invariant nào phải giữ sau mỗi lỗi.

## 2. Phân biệt file missing với không thể truy cập

Một lỗi thường gặp là dùng Files.exists() rồi coi false là file không tồn tại. Trên Java NIO, exists() có thể trả false khi không xác định được trạng thái, ví dụ do lỗi truy cập. notExists() cũng không thể chứng minh file chắc chắn không tồn tại trong mọi trường hợp.

Thay vì:

    if (!Files.exists(path)) {
        createDefaultStore();
    }

Hãy thực hiện thao tác mong muốn và phân loại exception:

    try {
        return Files.readAllBytes(path);
    } catch (NoSuchFileException e) {
        return handleMissingRequiredFile(path);
    } catch (AccessDeniedException e) {
        throw new StorageAccessException(path, e);
    }

Ví dụ trên minh họa ý tưởng. Nếu file là optional, caller có thể chọn khởi tạo giá trị mặc định; nếu file là dữ liệu bắt buộc, cần báo lỗi hoặc recovery. Không dùng một nhánh mặc định chung cho mọi file.

## 3. Những dạng missing path cần kiểm thử

Không chỉ có trường hợp file cuối cùng bị thiếu:

- File chưa từng được tạo.
- File bị xóa sau khi ứng dụng đã khởi động.
- Thư mục cha không tồn tại.
- Một thành phần trong path là regular file thay vì directory.
- Symbolic link trỏ đến target không tồn tại.
- Mount point hoặc network share không còn sẵn sàng.
- File được đổi tên giữa lúc kiểm tra và lúc mở.

Các trường hợp này có thể tạo exception khác nhau theo provider. Test nên xác minh hành vi ứng dụng và loại lỗi chính, không phụ thuộc hoàn toàn vào chuỗi message của hệ điều hành.

## 4. Required file và optional file có semantics khác nhau

Định nghĩa rõ vai trò của từng file:

| Loại file | Khi thiếu | Hành vi phù hợp |
| --- | --- | --- |
| Store header bắt buộc | Store không thể được diễn giải | Dừng mở store hoặc chạy recovery |
| CURRENT/manifest bắt buộc | Không xác định generation active | Tìm journal/recovery metadata theo protocol |
| Index có thể rebuild | Có thể tái tạo từ record nguồn | Rebuild và ghi nhận thời gian |
| Cache dẫn xuất | Không mất dữ liệu gốc | Tạo lại cache |
| Optional config | Có default được định nghĩa | Dùng default có version/schema rõ |
| WAL segment trong range bắt buộc | Recovery chain bị đứt | Từ chối recovery point đó |

Không tự tạo file rỗng cho manifest hoặc WAL chỉ để ứng dụng khởi động. Một file thiếu có thể báo hiệu dữ liệu đã bị xóa hoặc transaction chưa commit; tạo file mới có thể che giấu nguyên nhân.

## 5. Test trực tiếp thao tác thay vì chỉ kiểm tra trạng thái

Các API kiểm tra trạng thái như Files.exists(), Files.isReadable() và Files.isWritable() hữu ích cho chẩn đoán, nhưng không thay thế thao tác thực tế:

- Trạng thái có thể đổi ngay sau khi kiểm tra.
- Quyền hiệu lực còn phụ thuộc user/group/ACL, mount options và security policy.
- Process có thể bị mất quyền hoặc volume bị unmount giữa hai thao tác.
- Provider có thể không xác định được trạng thái và trả false.

Test quan trọng nhất là thử open/read/write/create/delete trong đúng điều kiện tài khoản chạy ứng dụng. Kiểm tra metadata có thể bổ sung thông tin, nhưng không phải bằng chứng rằng thao tác kế tiếp sẽ thành công.

## 6. Quyền truy cập là quyền của process thực thi

Một test chạy bằng tài khoản administrator/root có thể ghi được vào thư mục mà service production không có quyền. Test như vậy tạo false confidence.

Phải ghi nhận:

- User và group chạy test.
- Quyền của file và mọi directory cha.
- ACL trên Windows nếu áp dụng.
- POSIX mode bits và ownership trên Unix-like OS.
- Mount options như read-only hoặc quota.
- Security manager/container policy nếu runtime có dùng.

Chạy permission integration test bằng một tài khoản không đặc quyền tương đương tài khoản service. Không dựa vào kết quả chạy trên máy developer có quyền cao hơn môi trường production.

## 7. Quyền đọc file và quyền traverse directory

Trên POSIX, đọc nội dung file thường cần quyền read trên file và quyền execute/search trên từng directory thành phần của path. Chỉ có quyền read file chưa chắc mở được file nếu directory cha không cho traverse.

Các test nên tách:

- Không có quyền read trên file.
- Có quyền read file nhưng thiếu quyền search trên directory cha.
- Parent directory bị đổi quyền sau khi ứng dụng đã mở file.
- File readable nhưng symlink hoặc target không hợp lệ theo policy.

Không giả định Windows ACL có cùng cách diễn giải như POSIX mode bits. Trên Windows, quyền hiệu lực được tính từ ACL, token, inheritance và sharing mode.

## 8. Quyền ghi, tạo và xóa khác nhau

Trên POSIX:

- Ghi nội dung file thường cần write trên file.
- Tạo file mới trong directory cần write và execute/search trên directory.
- Xóa hoặc rename một entry thường phụ thuộc quyền trên directory cha, không chỉ quyền write của file.

Trên Windows, ACL và sharing mode có thể làm thao tác delete/rename thất bại khi file đang mở mà không cho delete sharing.

Vì vậy cần test riêng:

1. File tồn tại nhưng read-only.
2. Directory cha không cho tạo file.
3. File có thể ghi nhưng không thể xóa entry.
4. Temp file tạo được nhưng target directory không cho rename.
5. File đang mở bởi process khác với sharing mode cản trở replace/delete.

Không gom mọi trường hợp vào một test “directory read-only”.

## 9. Tạo test permission trên POSIX

Java cung cấp PosixFilePermissions khi filesystem hỗ trợ POSIX attributes:

    Path dir = Files.createTempDirectory("permission-test");
    Path file = dir.resolve("record.bin");
    Files.write(file, new byte[] {1, 2, 3});

    Files.setPosixFilePermissions(
        file,
        PosixFilePermissions.fromString("r--------")
    );

Test sau đó thử đọc/ghi dưới tài khoản phù hợp. Nhưng nếu test chạy với root hoặc user có capability đặc biệt, thao tác có thể vẫn thành công. Do đó cần chạy trong process không đặc quyền hoặc dùng integration environment riêng.

Trước khi dùng POSIX API, kiểm tra FileStore có hỗ trợ view tương ứng. Nếu không hỗ trợ, skip test với lý do rõ ràng hoặc chạy test ACL phù hợp trên nền tảng đó.

## 10. Test permission trên Windows và filesystem khác

Windows thường dùng ACL thay vì POSIX mode bits. Java có AclFileAttributeView trên các provider hỗ trợ, nhưng việc tạo ACL test có thể cần account/group SID cụ thể và phụ thuộc policy máy.

Thực hành:

- Chạy test bằng service account không đặc quyền.
- Dùng thư mục test riêng với ACL được thiết lập trước.
- Xác minh create/read/write/delete qua thao tác thật.
- Đóng handle trước khi kiểm thử rename/delete nếu sharing mode yêu cầu.
- Không giả định setWritable(false) mô phỏng đầy đủ ACL.

Nếu CI không thể tạo ACL chính xác, dùng unit test với FileOperations abstraction để kiểm tra nhánh xử lý và bổ sung integration test trên một runner Windows được cấu hình riêng.

## 11. Không kiểm tra quyền bằng cách đổi quyền thư mục dùng chung

Không thay quyền trên project folder, home directory hoặc thư mục dữ liệu thật để chạy test. Một test lỗi có thể để lại quyền sai hoặc ảnh hưởng process khác.

Luôn:

- Tạo temp directory riêng cho từng test.
- Chỉ thay quyền trên file/directory do test tạo.
- Khôi phục quyền trong finally nếu test còn sử dụng thư mục.
- Dọn dẹp trong teardown và báo rõ nếu cleanup thất bại.
- Không chạy permission test phá hủy trên thư mục production.

Trên Windows, thay ACL có thể để lại ACE kế thừa hoặc owner không như dự kiến; dùng thư mục sandbox riêng và xóa sandbox sau khi test hoàn tất.

## 12. Dung lượng không đủ: ENOSPC và EDQUOT

Hai lỗi thường cần phân biệt:

- ENOSPC: filesystem không còn đủ block hoặc metadata resource cho thao tác.
- EDQUOT: quota áp dụng cho user/project đã hết dù filesystem vẫn còn dung lượng tổng.

Java thường biểu diễn lỗi I/O qua IOException hoặc FileSystemException tùy provider. Reason/message có thể chứa mã hệ điều hành nhưng không có một API Java portable để phân loại chính xác mọi ENOSPC và EDQUOT.

Do đó:

- Test abstraction có thể dùng exception giả lập riêng cho từng failure category.
- Integration test phải xác minh hành vi trên filesystem/quota thật của môi trường thử nghiệm.
- Không assert chính xác message tiếng Anh hoặc mã native trên mọi OS.
- Ghi lại path, operation, file size, free space quan sát được và exception chain.

## 13. Vì sao kiểm tra free space trước khi ghi không đủ?

FileStore.getUsableSpace() có thể giúp ước lượng dung lượng khả dụng:

    FileStore store = Files.getFileStore(existingDirectory);
    long usable = store.getUsableSpace();

Nhưng kết quả chỉ là ảnh chụp tại thời điểm kiểm tra:

- Process khác có thể tiêu thụ dung lượng ngay sau đó.
- Quota có thể giới hạn riêng user/project.
- Metadata allocation có thể thất bại dù còn free bytes.
- Compression, sparse allocation và copy-on-write làm số byte vật lý khác dự đoán.
- Network filesystem có thể trả số liệu trễ hoặc không đầy đủ.

Không viết logic kiểu “usable >= expectedBytes nên chắc chắn write thành công”. Hãy dùng kiểm tra này để từ chối sớm hoặc cảnh báo; vẫn phải xử lý IOException trong quá trình ghi, force và close.

## 14. Dung lượng block và metadata

Một filesystem có thể còn free bytes nhưng hết inode hoặc metadata resource. Khi đó tạo file nhỏ vẫn có thể thất bại. Ngược lại, một file sparse có logical size lớn nhưng chưa chiếm toàn bộ physical blocks.

Test capacity nên xem xét:

- Hết block data.
- Hết inode hoặc file entry capacity.
- Quota user/project.
- Hết dung lượng trong volume/container.
- Hết dung lượng ở temp directory khác volume.
- Metadata update thất bại khi rename hoặc tạo directory entry.

Không suy luận capacity chỉ từ tổng dung lượng của ổ đĩa. Kiểm tra nơi file thực sự được tạo: staging directory, target directory và backup mount có thể nằm trên các FileStore khác nhau.

## 15. Không làm đầy ổ đĩa thật để test

Không dùng vòng lặp ghi dữ liệu đến khi ổ đĩa production hoặc máy developer hết chỗ. Cách này có thể:

- Làm hỏng môi trường phát triển.
- Khiến database, log hoặc OS không ghi được.
- Làm CI runner mất khả năng hoạt động.
- Để lại file khổng lồ sau khi test bị dừng.
- Tạo kết quả khó tái lập vì các process khác dùng chung disk.

Ưu tiên test double/fault injection cho unit test và quota/volume cô lập cho integration test. Nếu cần kiểm thử ENOSPC thật, dùng VM hoặc volume dùng riêng, có giới hạn dung lượng và quy trình cleanup độc lập.

## 16. Fault injection ở ranh giới I/O

Đưa thao tác file qua một interface nhỏ để test có thể chủ động gây lỗi:

    interface StorageFiles {
        FileChannel openForWrite(Path path) throws IOException;
        void moveAtomically(Path source, Path target) throws IOException;
        void deleteIfExists(Path path) throws IOException;
        void forceDirectory(Path directory) throws IOException;
    }

Production implementation gọi Java NIO. Test implementation có thể:

- Ném AccessDeniedException khi mở.
- Trả channel wrapper chỉ ghi một phần rồi ném IOException.
- Ném IOException ở force().
- Ném lỗi khi close().
- Ném AtomicMoveNotSupportedException.
- Ném AccessDeniedException khi delete.

Interface nên phản ánh các thao tác quan trọng của storage protocol, không tạo một framework quá tổng quát. Test double phải mô phỏng đúng thời điểm lỗi và số byte đã ghi, nếu không sẽ không kiểm tra được partial-write recovery.

## 17. Kiểm thử partial write

FileChannel.write(ByteBuffer) không bảo đảm ghi hết buffer trong một lần gọi. Code đúng phải lặp cho đến khi buffer hết:

    int zeroProgress = 0;
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            if (++zeroProgress > 16) {
                throw new IOException("FileChannel không tiến triển khi ghi");
            }
            Thread.yield();
        } else {
            zeroProgress = 0;
        }
    }

Với regular file channel, thao tác thường tiến triển, nhưng abstraction/test provider có thể trả 0 hoặc lỗi. Ví dụ giới hạn 16 lần không tiến triển liên tiếp; điều chỉnh chính sách retry theo provider và timeout của ứng dụng.

Test nên có các trường hợp:

- Ghi đủ trong một lần.
- Ghi thành nhiều phần ngắn.
- Ghi một phần rồi ném IOException.
- Ghi đủ byte nhưng force thất bại.
- Force thành công nhưng close thất bại.

Sau mỗi lỗi, xác minh file tạm không được publish như một file hoàn chỉnh và file đích cũ vẫn còn hợp lệ.

## 18. Kiểm thử atomic write khi hết dung lượng

Một quy trình safe replace thường:

1. Tạo temp file mới trong cùng directory/filesystem với target.
2. Ghi toàn bộ payload.
3. Force temp file theo durability contract.
4. Đọc lại và validate checksum/format.
5. Atomic move temp thành target.
6. Đồng bộ directory metadata nếu platform protocol yêu cầu và hỗ trợ.

Các điểm lỗi cần inject:

| Điểm lỗi | Kết quả bắt buộc |
| --- | --- |
| Tạo temp | Target cũ không đổi |
| Ghi payload giữa chừng | Temp dở không được publish |
| Force temp | Không báo commit |
| Validate temp | Target cũ giữ nguyên |
| Atomic move | Target cũ hoặc trạng thái recoverable theo protocol |
| Directory sync | Không tuyên bố durability vượt semantics đã xác minh |
| Cleanup temp | Ghi nhận orphan để cleanup sau, không che lỗi gốc |

Temp nên ở cùng filesystem với target nếu cần atomic move. Không tự động fallback sang copy rồi delete mà vẫn tuyên bố thao tác atomic.

## 19. Force và close có thể là nơi lỗi xuất hiện muộn

Một số lỗi ghi chỉ được báo khi flush, force hoặc close. Vì vậy test chỉ kiểm tra write() trả về thành công là chưa đủ.

Ví dụ:

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writeFully(channel, payload);
        channel.force(true);
    }

Test wrapper cần mô phỏng lỗi ở:

- write().
- force().
- close().

Với try-with-resources, exception trong close có thể trở thành suppressed exception nếu body đã ném lỗi. Test nên kiểm tra exception gốc vẫn được giữ và suppressed exception được ghi nhận, thay vì thay lỗi ENOSPC ban đầu bằng một lỗi cleanup không liên quan.

## 20. Giữ file cũ khi temp write thất bại

Đây là invariant cốt lõi của safe replace:

    old target: valid generation A
    write temp: generation B
    failure: ENOSPC
    expected: target vẫn là generation A

Test nên:

1. Ghi target ban đầu với payload A.
2. Inject lỗi sau N byte khi ghi payload B.
3. Gọi safeReplace.
4. Xác minh safeReplace báo lỗi.
5. Đọc target và xác minh checksum vẫn là A.
6. Xác minh temp dở không được CURRENT/manifest tham chiếu.
7. Chạy cleanup/recovery và xác minh A vẫn dùng được.

Không chỉ assert exception được ném. Phải kiểm tra trạng thái file và metadata sau lỗi.

## 21. Test atomic move và filesystem khác nhau

Files.move(source, target, ATOMIC_MOVE) có thể ném AtomicMoveNotSupportedException nếu provider không hỗ trợ. Việc move giữa hai filesystem thường không thể được coi là atomic.

Test cần xác minh:

- Temp được tạo trong đúng filesystem dự kiến.
- ATOMIC_MOVE được yêu cầu khi contract cần atomicity.
- Nếu không hỗ trợ, ứng dụng dừng hoặc dùng protocol fallback đã thiết kế.
- Target cũ không bị xóa trước khi commit mới.
- Recovery có thể nhận diện temp, target và manifest sau crash.

Không test bằng cách giả định mọi máy local có cùng semantics. Chạy integration test trên filesystem triển khai, đặc biệt nếu dùng network share hoặc volume container.

## 22. Test file missing trong quá trình recovery

Recovery thường cần nhiều file phụ thuộc nhau:

- CURRENT/manifest.
- Snapshot.
- WAL segment.
- Checkpoint metadata.
- Checksum/manifest backup.

Tạo fixture thiếu từng file một:

| File bị thiếu | Kết quả mong đợi |
| --- | --- |
| Optional cache | Rebuild cache |
| Required manifest | Chạy metadata recovery hoặc dừng an toàn |
| Snapshot được manifest tham chiếu | Không giả vờ snapshot khác thay thế nếu sequence không tương đương |
| WAL giữa replay range | Từ chối recovery point vượt qua gap |
| Checksum sidecar | Xác minh lại theo protocol hoặc từ chối |
| Encryption key | Báo dependency missing; không tạo dữ liệu rỗng |

Recovery phải phân biệt “không có dữ liệu” với “không thể đọc dữ liệu”. Không tạo default để che giấu file bắt buộc bị mất.

## 23. Test quyền thay đổi sau khi ứng dụng đã chạy

Quyền truy cập có thể thay đổi trong runtime:

1. Ứng dụng mở store thành công.
2. Operator thay ACL hoặc mount thành read-only.
3. Request tiếp theo cần tạo temp hoặc append WAL.
4. I/O thất bại.

Test cần xác minh ứng dụng:

- Không tiếp tục báo commit khi không ghi bền vững được.
- Không làm mất file cũ.
- Chuyển sang read-only/degraded mode nếu policy cho phép.
- Phát alert và ghi rõ operation/path.
- Retry có backoff, không lặp nóng.
- Phục hồi ghi sau khi quyền được sửa mà không tạo duplicate.

Một channel đã mở có thể tiếp tục hoạt động hoặc thất bại tùy OS, handle và thao tác. Không giả định đổi ACL luôn có hiệu lực giống nhau trên mọi nền tảng.

## 24. Test disk full khi tạo backup hoặc snapshot

Backup/snapshot thường tạo nhiều file tạm và có thể cần giữ cả source lẫn output cho đến commit. Khi thiếu dung lượng:

- File output có thể bị ghi dở.
- Manifest mới không được publish.
- Temp có thể còn lại.
- Cleanup có thể cũng thất bại vì filesystem đã đầy.
- Retry ngay lập tức có thể lặp lại cùng lỗi.

Test cần xác minh:

- Backup hiện hành vẫn hợp lệ.
- Manifest không trỏ đến backup chưa hoàn tất.
- Operation state ghi rõ FAILED/RETRYABLE hoặc tương đương.
- Temp được ghi nhận để cleanup sau.
- Không xóa backup cũ để “lấy chỗ” trước khi backup mới được xác minh.
- Cảnh báo dung lượng và quota được phát ra.

## 25. Kiểm thử bằng quota hoặc volume giới hạn

Integration test có thể dùng:

- Volume/partition riêng có kích thước giới hạn trong VM.
- Filesystem loopback được tạo riêng cho test trên nền tảng hỗ trợ.
- User/project quota trên filesystem test.
- Container volume có quota được kiểm soát.

Quy trình:

1. Tạo volume test với giới hạn nhỏ.
2. Xác minh FileStore và quota quan sát được.
3. Ghi dữ liệu đến gần giới hạn trong sandbox.
4. Thực hiện thao tác mục tiêu để kích hoạt ENOSPC/EDQUOT.
5. Xác minh invariant và error classification.
6. Dừng process test, unmount nếu cần và xóa volume sandbox.

Không dùng một thư mục temp thông thường rồi giả định nó có quota riêng. Filesystem test phải thật sự giới hạn allocation; nếu không, test chỉ kiểm tra logic chứ không kiểm tra ENOSPC của kernel.

## 26. Test space check và race condition

Một test quan trọng:

1. Process A gọi getUsableSpace() và thấy còn đủ.
2. Process B ghi dữ liệu làm volume gần đầy.
3. Process A bắt đầu ghi và nhận lỗi.

Kết quả mong đợi là ứng dụng vẫn xử lý IOException đúng dù preflight space check đã thành công. Điều này chứng minh code không coi free-space estimate là reservation.

Nếu hệ thống cần bảo đảm capacity cho critical commit, có thể dùng quota/reservation ở tầng storage hoặc dành reserve file theo protocol đã được kiểm chứng. Không tạo reserve file rồi xóa trước khi ghi mà không hiểu race và semantics của filesystem.

## 27. Kiểm tra thông báo lỗi và phân loại retry

Phân loại ở tầng ứng dụng:

| Nhóm | Ví dụ | Hành vi |
| --- | --- | --- |
| Not found | NoSuchFileException | Tạo lại chỉ khi file optional hoặc đang bootstrap |
| Permission | AccessDeniedException | Báo operator; không retry nóng |
| Capacity | IOException/FileSystemException do ENOSPC/EDQUOT | Dừng ghi, giữ dữ liệu cũ, cảnh báo và retry có điều kiện |
| Transient I/O | Device/network tạm lỗi | Retry giới hạn nếu operation idempotent |
| Format/integrity | Checksum mismatch, invalid header | Quarantine/restore; không retry cùng bytes vô hạn |
| Unsupported operation | Atomic move không hỗ trợ | Dùng fallback đã thiết kế hoặc dừng |

Không dựa duy nhất vào message string để phân loại lỗi. Dùng exception type khi provider cung cấp, reason/path, operation context và thông tin môi trường. Tránh retry mọi IOException vì lỗi quyền hoặc hết dung lượng thường không tự hết nếu không có thay đổi bên ngoài.

## 28. Test retry và idempotency

Một lần ghi có thể thất bại sau khi một phần side effect đã xảy ra. Retry phải biết operation trước đã commit chưa.

Test:

- Lỗi trước khi tạo temp.
- Lỗi sau khi tạo temp.
- Lỗi sau khi ghi một phần.
- Lỗi sau force nhưng trước publish.
- Lỗi sau move nhưng trước response cho caller.
- Caller retry cùng operation ID.

Kết quả cần bảo đảm không tạo hai record logic, không ghi đè generation khác và không xóa file đã commit. Dùng transaction ID, sequence, manifest commit point hoặc journal để nhận diện trạng thái.

## 29. Dọn dẹp sau lỗi mà không che lỗi gốc

Cleanup temp có thể thất bại vì cùng nguyên nhân ENOSPC hoặc AccessDenied. Không thay exception gốc bằng exception cleanup.

Ví dụ:

    IOException primary = null;
    try {
        writeAndPublish(temp, target);
    } catch (IOException e) {
        primary = e;
        throw e;
    } finally {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            if (primary != null) {
                primary.addSuppressed(cleanupError);
            } else {
                throw cleanupError;
            }
        }
    }

Đây là minh họa về suppressed exception; production code cần xử lý trường hợp temp đã được move thành target và không được xóa nhầm file đích. Thường nên quản lý trạng thái temp/published rõ ràng và chỉ cleanup đúng path staging do operation sở hữu.

Nếu cleanup thất bại, ghi nhận orphan để cleaner xử lý sau. Không retry delete vô hạn trong finally.

## 30. Tổ chức test bằng temporary directory

Mỗi test nên tạo root riêng:

    Path testRoot = Files.createTempDirectory("file-store-test");
    Path dataDir = testRoot.resolve("data");
    Files.createDirectories(dataDir);

Sau test:

- Đóng mọi stream/channel trước khi xóa.
- Xóa cây theo thứ tự bottom-up.
- Không follow symbolic links ngoài ý muốn.
- Giữ log và fixture khi test thất bại nếu cần điều tra.
- Đảm bảo teardown không xóa thư mục ngoài testRoot.

Không dùng thư mục cố định chung cho các test song song. Tên ngẫu nhiên/unique giúp tránh test ghi đè lẫn nhau.

## 31. Unit test, integration test và system test

| Loại test | Dùng để kiểm tra | Ví dụ |
| --- | --- | --- |
| Unit/fault injection | Nhánh lỗi và invariant logic | Channel wrapper ném lỗi sau N byte |
| Filesystem integration | Semantics thật của provider | ACL, rename, quota, ENOSPC |
| Multi-process test | Lock và race giữa process | Hai JVM ghi cùng store |
| Crash/restart test | Recovery sau điểm lỗi | Dừng process sau force trước publish |
| System/recovery drill | Quy trình end-to-end | Restore backup trên volume mới |

Unit test nhanh và tái lập. Integration test chậm hơn nhưng cần để xác minh quyền, quota và atomic move thực tế. Không cố mô phỏng mọi semantics kernel bằng mock; cũng không dùng integration test chậm cho mọi nhánh exception đơn giản.

## 32. Ma trận test theo hệ điều hành và filesystem

Một ứng dụng chạy trên nhiều nền tảng nên có ma trận:

| Môi trường | Trọng tâm |
| --- | --- |
| Linux local filesystem | POSIX mode, ENOSPC, inode, rename, fsync behavior |
| Windows NTFS | ACL, sharing mode, delete/rename file đang mở |
| macOS filesystem | Permission và atomic replacement semantics |
| NFS/SMB | Network interruption, lock semantics, stale metadata |
| Container volume | Quota, mount read-only, cgroup/storage limit |

Không cần chạy toàn bộ matrix trên mọi commit nếu chi phí quá cao. Có thể chạy unit test thường xuyên và schedule integration/system test trên runner chuyên dụng. Ghi rõ platform nào đã được xác minh; không suy rộng kết quả từ một filesystem sang tất cả.

## 33. CI an toàn và tái lập

CI nên:

- Chạy trong workspace/volume sandbox riêng.
- Dùng dung lượng giới hạn để test capacity.
- Không thay quyền thư mục dùng chung.
- Không chạy bằng administrator/root nếu mục tiêu là kiểm tra permission denial.
- Dọn volume/temp sau test ngay cả khi job fail.
- Giới hạn thời gian và dung lượng test.
- Lưu log exception chain và test seed để tái lập.
- Chạy test multi-process với timeout để phát hiện deadlock.

Nếu runner không hỗ trợ quota hoặc permission cần thiết, đánh dấu integration test là skipped với lý do và chạy trên runner phù hợp. Không đổi thành pass chỉ vì test không chạy.

## 34. Những assertion quan trọng sau lỗi

Đừng chỉ kiểm tra exception:

- Target cũ vẫn đọc được và checksum đúng.
- Manifest/CURRENT không trỏ file chưa hoàn chỉnh.
- Không có record được báo commit khi force thất bại.
- Partial temp không bị đọc như record hợp lệ.
- Recovery chọn đúng generation và log range.
- Retry không tạo duplicate.
- Cleanup không xóa file ngoài sandbox hoặc file đang được tham chiếu.
- Error metric/log có operation ID và category.
- Ứng dụng chuyển sang read-only/degraded mode nếu policy yêu cầu.

Reliability test phải xác minh trạng thái sau lỗi, không chỉ xác minh lỗi đã xảy ra.

## 35. Checklist kiểm thử file missing, permission và capacity

- [ ] Phân loại file required, optional, rebuildable và recovery-critical.
- [ ] Test file missing, parent missing và path component sai loại.
- [ ] Không dùng exists()/isWritable() làm bảo đảm cho thao tác sau.
- [ ] Test read, write, create, rename và delete riêng.
- [ ] Chạy permission test bằng đúng loại account không đặc quyền.
- [ ] Test POSIX mode và Windows ACL theo runner phù hợp.
- [ ] Test directory traversal/search permission.
- [ ] Test ENOSPC, EDQUOT, block và metadata exhaustion.
- [ ] Không làm đầy volume dùng chung hoặc production.
- [ ] Inject partial write, force failure và close failure.
- [ ] Test atomic move unsupported và target preservation.
- [ ] Xác minh temp không được publish khi prepare thất bại.
- [ ] Kiểm tra free-space race sau preflight check.
- [ ] Test retry/idempotency và cleanup error.
- [ ] Test recovery khi snapshot/WAL/manifest thiếu.
- [ ] Chạy integration test trên filesystem triển khai.
- [ ] Xác minh checksum, manifest và invariant sau mọi failure.

Kiểm thử tệp thiếu, quyền truy cập và dung lượng không đủ cần mô phỏng cả lỗi tức thời lẫn lỗi xuất hiện sau partial write, force hoặc close. Kết hợp unit test có fault injection với integration test trên tài khoản, quota và filesystem thật; luôn kiểm tra file cũ, manifest, commit point và recovery state sau lỗi. Khi các invariant được xác minh, ứng dụng có thể từ chối thao tác không an toàn, giữ nguyên dữ liệu đã commit và phục hồi có kiểm soát thay vì âm thầm tạo file rỗng hoặc báo thành công giả.
