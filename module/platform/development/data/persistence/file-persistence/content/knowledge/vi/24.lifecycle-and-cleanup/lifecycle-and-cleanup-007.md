# Tránh xóa nhầm khi tác vụ dọn dẹp chạy đồng thời với tác vụ ghi

Trong hệ thống lưu trữ bằng tệp, cleanup thường chạy nền để xóa file tạm, generation cũ, log segment đã được hợp nhất hoặc snapshot không còn được tham chiếu. Trong lúc đó, writer có thể tạo file mới, publish manifest mới hoặc thay đổi con trỏ hiện hành; reader có thể vẫn đang dùng generation cũ. Nếu cleaner quyết định xóa dựa trên một lần quét thư mục rồi thực hiện sau đó, trạng thái có thể đã đổi trước khi thao tác xóa xảy ra.

Một race điển hình: cleaner thấy data-42.bin chưa được manifest hiện tại tham chiếu và đánh dấu để xóa. Writer sau đó tái sử dụng đúng tên data-42.bin cho generation mới rồi publish manifest. Cleaner tiếp tục chạy theo danh sách cũ và xóa file mà writer vừa công bố. Lỗi nằm ở khoảng thời gian giữa kiểm tra và xóa, cộng với việc tái sử dụng tên file.

Thiết kế an toàn cần xác định rõ file nào đang được tham chiếu, reader nào còn sử dụng file cũ, khi nào một generation đã thực sự retired, và ai có quyền chuyển file sang trạng thái xóa. Hãy dùng tên generation bất biến, manifest có commit point, reader pin/lease hoặc epoch, khóa metadata chung và quy trình quarantine rồi delete có thể chạy lại sau crash.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Vòng đời file phải phối hợp với ghi nguyên tử, khóa liên tiến trình, kiểm soát toàn vẹn, backup và recovery để cleanup không phá hủy dữ liệu đang được writer công bố hoặc reader sử dụng.

Sau bài học, người học có thể:

- Giải thích race condition giữa writer, reader và cleanup worker.
- Phân biệt file đang ghi, file đã publish, file retired và file đủ điều kiện xóa.
- Dùng immutable generation ID để tránh tái sử dụng tên file.
- Xác định nguồn metadata authoritative và commit point của publish.
- Bảo vệ reader bằng pin, lease hoặc epoch-based reclamation.
- Phối hợp writer và cleaner bằng một lock protocol liên tiến trình.
- Kiểm tra lại điều kiện xóa ngay trước khi chuyển file vào quarantine.
- Tránh path traversal, symbolic-link race và TOCTOU.
- Thiết kế cleanup idempotent, có thể phục hồi sau crash.
- Kiểm thử interleaving giữa ghi, publish, đọc và xóa.

## 1. Một race condition điển hình

Giả sử store có:

    CURRENT
    manifests/manifest-104.json
    data/generation-104.bin
    data/generation-103.bin

Cleaner đọc manifest 104, thấy generation 103 không còn là generation hiện hành và đưa file 103 vào danh sách xóa. Trước khi cleaner xóa, một reader bắt đầu đọc generation 103 theo một snapshot đã pin, hoặc một backup đang dùng file đó. Nếu cleaner xóa ngay, reader/backup có thể thất bại.

Một race khác nguy hiểm hơn:

1. Cleaner kiểm tra tên file X và thấy không được tham chiếu.
2. Writer tạo file mới bằng cách tái sử dụng tên X.
3. Writer publish manifest trỏ đến X.
4. Cleaner gọi delete(X) dựa trên kết quả kiểm tra cũ.

Kết quả là file mới đang active bị xóa. Một lần kiểm tra trước đó không còn chứng minh được trạng thái tại thời điểm xóa.

## 2. Các actor cùng tác động lên vòng đời file

| Actor | Thao tác | Rủi ro nếu không có protocol |
| --- | --- | --- |
| Writer | Tạo file tạm, ghi, force, publish manifest/pointer | File đang chuẩn bị bị cleaner xóa |
| Reader | Mở generation và đọc nhiều file liên quan | File cũ bị xóa giữa lượt đọc |
| Cleaner | Quét, chọn candidate, quarantine, delete | Xóa nhầm file active hoặc còn reader |
| Backup | Đọc snapshot/segment trong một khoảng thời gian | Backup chain bị thiếu file |
| Recovery | Đọc journal, manifest và file tạm sau crash | Bằng chứng phục hồi bị dọn quá sớm |
| Compactor/merger | Tạo generation mới rồi retire segment cũ | Segment cũ bị xóa trước commit |

Mọi actor có thể thay đổi hoặc phụ thuộc vào cùng tập file. Vì vậy, cleanup phải hiểu giao thức lưu trữ, không chỉ là một vòng lặp Files.list() rồi Files.delete().

## 3. Mô hình trạng thái của một file

Một file có thể đi qua các trạng thái:

    WRITING
      |
      v
    PREPARED
      |
      v
    COMMITTED / REFERENCED
      |
      v
    RETIRED
      |
      v
    ELIGIBLE
      |
      v
    QUARANTINED
      |
      v
    DELETED

- WRITING: writer đang tạo file; nội dung có thể chưa hoàn chỉnh.
- PREPARED: ghi xong theo format nhưng chưa được publish.
- COMMITTED/REFERENCED: manifest hoặc pointer đã công bố file.
- RETIRED: generation mới đã thay thế file này, nhưng reader/backup có thể còn dùng.
- ELIGIBLE: không còn tham chiếu, reader pin hoặc retention dependency.
- QUARANTINED: đã chuyển khỏi namespace hoạt động và có thể tiếp tục xóa.
- DELETED: file đã bị xóa và trạng thái cleanup được ghi nhận.

Không rút gọn RETIRED thành ELIGIBLE. File không còn được CURRENT trỏ tới vẫn có thể cần cho reader cũ, backup incremental, recovery hoặc legal hold.

## 4. Dùng tên generation bất biến, không tái sử dụng tên

Mỗi lần writer tạo dữ liệu mới, cấp một generation ID duy nhất:

    data/gen-000104-7f31.bin
    data/gen-000105-a902.bin

Không ghi đè generation đã publish và không tái sử dụng tên của file đã xóa. Writer ghi vào tên staging riêng, hoàn tất nội dung, force và validate, rồi publish metadata trỏ tới generation mới.

Tên bất biến giải quyết một phần quan trọng của race: cleaner đã chọn generation 104 thì writer không thể âm thầm biến chính path đó thành generation 105. Candidate có identity ổn định trong suốt vòng đời.

Generation ID nên duy nhất trong phạm vi store, không dựa vào timestamp độ phân giải thấp. Có thể kết hợp sequence tăng đơn điệu và random suffix. Sequence cần được cấp phát theo lock hoặc cơ chế CAS phù hợp để nhiều writer không cấp cùng giá trị.

## 5. Manifest là nguồn sự thật về file đang được tham chiếu

Không suy luận file active chỉ từ tên, thời gian sửa hoặc thứ tự alphabet. Dùng manifest hoặc metadata authoritative để liệt kê generation, segment và quan hệ phụ thuộc.

Manifest nên ghi:

- Store ID và manifest generation/version.
- File ID bất biến và relative path.
- Kích thước, checksum và format version.
- Trạng thái: prepared, committed hoặc retired.
- Generation cha/con hoặc dependency.
- Applied LSN/checkpoint nếu file liên quan log.
- Thời điểm publish và retention metadata.

Cleaner phải xác định candidate từ manifest đã commit. Một file không có trong manifest có thể là file tạm đang ghi hoặc file orphan cần điều tra; không mặc định nó được phép xóa.

## 6. Commit point của writer phải rõ ràng

Một quy trình publish điển hình:

1. Cấp generation ID mới.
2. Ghi dữ liệu vào file staging có tên duy nhất.
3. Force file theo durability contract.
4. Đọc lại hoặc validate checksum/record framing.
5. Ghi manifest mới vào file tạm.
6. Force manifest.
7. Atomically replace CURRENT hoặc commit pointer theo protocol.
8. Chỉ sau commit point mới xem generation mới là active.

Trước bước publish, file mới là PREPARED và cleaner không được xóa nếu writer còn lease/lock hợp lệ. Sau commit point, generation cũ chuyển sang RETIRED nhưng chưa chắc đủ điều kiện delete.

Nếu filesystem không hỗ trợ atomic replace như yêu cầu, writer phải dùng protocol pointer/journal khác đã được thiết kế. Không thay bằng move thường rồi giả định commit point vẫn atomic.

## 7. Writer và cleaner phải dùng chung metadata lock

Để tránh quyết định dựa trên metadata lỗi thời, writer và cleaner cần phối hợp qua một lock protocol chung. Ví dụ:

- Writer lấy exclusive metadata lock khi cấp ID, cập nhật manifest và publish pointer.
- Reader lấy lock ngắn để đọc CURRENT và đăng ký pin cho generation.
- Cleaner lấy lock để đọc trạng thái authoritative, kiểm tra pin/lease và chuyển candidate sang quarantine.

Lock phải có cùng semantics ở mọi process. ReentrantLock chỉ phối hợp thread trong một JVM; nó không bảo vệ trước process khác. Có thể dùng FileChannel.lock() hoặc cơ chế liên tiến trình khác, nhưng cần kiểm tra semantics của filesystem và bảo đảm tất cả participant tuân thủ cùng giao thức.

Không giữ metadata lock trong suốt quá trình copy/serialize dài nếu có thể chụp immutable state nhanh rồi xử lý ngoài lock. Tuy nhiên, việc nhả lock chỉ an toàn khi writer đã tạo một snapshot hoặc generation không còn bị sửa.

## 8. FileLock không thay thế protocol

FileLock có thể giúp phối hợp process trên cùng file khóa, nhưng:

- Lock thường mang tính advisory trên nhiều hệ thống.
- Process không tuân thủ giao thức vẫn có thể sửa file.
- OverlappingFileLockException có thể xuất hiện khi cùng JVM yêu cầu vùng khóa chồng lấp.
- Semantics trên NFS/SMB hoặc provider khác có thể khác local filesystem.
- Khóa trên file dữ liệu có thể không phù hợp nếu file được rename/replaced.

Dùng một lock file ổn định trong thư mục metadata, không xóa/recreate lock file khi process khác có thể đang giữ handle đến inode/file object cũ. Xóa lock file để “giải phóng khóa” có thể tạo hai đối tượng khóa khác nhau cùng tên.

## 9. Reader phải pin generation trước khi mở file

Reader có thể đang dùng generation cũ sau khi writer đã publish generation mới. Cleaner cần biết điều đó.

Một quy trình pin an toàn:

1. Reader lấy metadata lock.
2. Đọc CURRENT/manifest đã commit.
3. Đăng ký pin hoặc lease cho generation được chọn.
4. Nhả metadata lock.
5. Mở và đọc các file thuộc generation.
6. Đóng handle/mapping và giải phóng pin trong finally.

Cleaner dùng cùng metadata lock khi kiểm tra pin và chuyển candidate. Nhờ vậy không có khoảng trống giữa việc reader chọn generation và việc cleaner quyết định generation không còn người dùng.

Nếu reader mở file trước rồi mới đăng ký pin, cleaner có thể xóa file trong khoảng giữa hai bước. Thứ tự pin trước, open sau là một phần bắt buộc của protocol.

## 10. Reader pin bằng reference count

Reference count ghi số reader đang sử dụng một generation:

    generation 104:
      activeReaders: 3

Khi reader bắt đầu, tăng count; khi kết thúc, giảm count. Cleaner chỉ xem xét generation khi count bằng 0.

Reference count đơn giản nhưng cần xử lý crash:

- Process chết trước khi giảm count sẽ để lại count dương mãi.
- Ghi tăng count rồi crash trước khi mở file có thể tạo pin thừa.
- Nhiều process cập nhật count cần atomicity và lock.
- Counter bị hỏng có thể dẫn đến xóa sớm nếu giảm sai.

Không dùng một số đếm trong RAM của một JVM để quyết định xóa dữ liệu dùng chung nhiều process. Nếu dùng reference count bền vững, cần owner ID, lease/heartbeat và cơ chế reconciliation sau crash.

## 11. Lease và heartbeat cho reader dài hạn

Lease ghi nhận reader đang giữ quyền sử dụng generation trong một khoảng thời gian, có thể được gia hạn định kỳ.

Một lease có thể gồm:

- Store/generation ID.
- Reader/process ID và instance nonce.
- Thời điểm bắt đầu.
- Expiration deadline.
- Heartbeat sequence.
- Host/boot identity nếu cần phân biệt process restart.

Cleaner chỉ coi lease hết hạn sau khi vượt quá deadline và chính sách grace period. Reader phải gia hạn trước khi hết hạn; nếu không thể gia hạn, reader cần ngừng truy cập generation hoặc chuyển sang trạng thái an toàn.

Lease dựa trên wall clock có rủi ro clock skew hoặc đồng hồ bị điều chỉnh. Cần cộng grace period đủ lớn, dùng nguồn thời gian phù hợp và không so sánh monotonic timestamp giữa process/máy khác nhau nếu không có cùng clock domain.

## 12. Epoch-based reclamation

Epoch là số thứ tự tăng đơn điệu gắn với các lần publish generation. Reader đăng ký epoch tại thời điểm bắt đầu đọc. Khi generation cũ bị retire ở epoch E, cleaner chỉ được reclaim nó khi không còn reader nào ở epoch có thể tham chiếu dữ liệu đó.

Ví dụ:

| Reader | Epoch đang pin |
| --- | ---: |
| Reader A | 104 |
| Reader B | 105 |
| Reader C | 108 |

Generation 103 retire tại epoch 106. Reader A và B có thể vẫn cần generation cũ tùy quy tắc snapshot; Reader C bắt đầu sau epoch 106 có thể chỉ thấy generation mới. Cleaner phải dùng chính sách epoch đã định nghĩa để tính min active epoch, không chỉ so sánh số một cách tùy tiện.

Epoch-based reclamation hiệu quả khi reader có thể đăng ký và giải phóng epoch đáng tin cậy. Với nhiều process, metadata epoch phải được chia sẻ bền vững hoặc có lease. Crash của reader cần được xử lý như một pin có thể stale.

## 13. Không dựa riêng vào thời gian sửa file

Các heuristic như “xóa mọi file .tmp cũ hơn 10 phút” dễ gây race:

- Writer có thể đang ghi file lớn lâu hơn 10 phút.
- Process có thể pause do GC hoặc I/O stall.
- Timestamp có độ phân giải và semantics khác nhau.
- File copy/restore có thể giữ hoặc thay timestamp.
- Đồng hồ hệ thống có thể lệch.

Tuổi file chỉ nên là tín hiệu để chọn ứng viên điều tra. Trước khi xóa, vẫn phải xác minh không có writer lease/lock, không được manifest tham chiếu, không có reader pin và đã vượt grace period.

## 14. Tách staging, active và trash namespace

Tổ chức thư mục rõ ràng:

    store/
      staging/
      generations/
      manifests/
      trash/
      locks/
      CURRENT

- staging: file đang được tạo hoặc chuẩn bị.
- generations: dữ liệu đã publish hoặc đang được reader pin.
- manifests: metadata commit và dependency.
- trash: candidate đã được revalidate và chuyển khỏi namespace active.
- locks: lock file ổn định và lease metadata.

Không để cleaner quét mọi file trong root rồi xóa theo suffix. Mỗi namespace có lifecycle riêng và rule riêng. Staging cần xác minh owner/lease; generations cần manifest và pin; trash có thể được delete sau khi xác minh quarantine record.

## 15. Hai giai đoạn: mark rồi sweep

Dọn dẹp an toàn thường tách thành:

**Mark:** xác định candidate dựa trên manifest, generation, retention và reader pin. Ghi nhận candidate với file ID, generation, size và checksum nếu cần.

**Sweep:** ngay trước khi xóa, lấy lock, đọc lại metadata authoritative, xác minh candidate vẫn retired và không có dependency/pin mới, rồi chuyển file sang quarantine.

Không dùng danh sách candidate từ lần mark cũ mà bỏ qua revalidation. Metadata có thể đổi giữa hai pha. Nếu candidate không còn đủ điều kiện, bỏ qua và chờ lượt cleanup sau.

## 16. Revalidate ngay trước khi quarantine

Trước thao tác chuyển file:

1. Lấy exclusive metadata lock.
2. Đọc manifest/pointer mới nhất.
3. Xác minh generation không còn được tham chiếu.
4. Xác minh không có reader pin/lease còn hiệu lực.
5. Xác minh không thuộc backup/recovery dependency hoặc retention hold.
6. Xác minh path và file identity vẫn đúng candidate đã mark.
7. Ghi cleanup intent/tombstone.
8. Chuyển file sang tên quarantine duy nhất trên cùng filesystem nếu atomic move được hỗ trợ.
9. Ghi trạng thái quarantine bền vững theo protocol.
10. Nhả lock; xóa nội dung quarantine ở stage riêng.

Nếu bất kỳ bước nào không xác minh được, không xóa. Chọn bỏ qua một file thừa an toàn hơn xóa nhầm file đang được dùng.

## 17. Quarantine trước khi delete

Quarantine tách quyết định “không còn được dùng” khỏi thao tác xóa vật lý. File được chuyển sang một tên duy nhất trong trash, không dùng REPLACE_EXISTING, kèm record mô tả:

- Original file ID/path.
- Quarantine ID/path.
- Generation và manifest version tại thời điểm quyết định.
- Thời điểm và cleanup worker.
- Lý do retire.
- Checksum/size nếu cần xác minh.

Move chỉ nên dùng khi source và trash cùng filesystem và provider hỗ trợ atomic move theo yêu cầu. Nếu không hỗ trợ, dừng hoặc dùng protocol copy/verify/commit riêng; không âm thầm giả định move thường là atomic.

Sau quarantine, reader mới không còn chọn file qua manifest active. Reader cũ đã pin phải được bảo vệ trước bước quarantine. Delete vật lý có thể chạy sau lock nếu record quarantine đã commit và không còn actor nào được phép mở file đó.

Rename/move thay đổi directory entry. Nếu durability contract yêu cầu trạng thái quarantine vẫn tồn tại sau mất điện, cần đồng bộ file metadata và các thư mục cha theo semantics của filesystem. Java không có API portable được bảo đảm để fsync directory trên mọi provider; phải xác minh cách triển khai cụ thể và không tuyên bố mức durability cao hơn khả năng nền tảng.

## 18. Path validation và symbolic link

Cleanup là thao tác phá hủy nên path validation phải nghiêm:

- Chỉ nhận relative path do manifest sinh ra.
- Resolve dưới storage root được cấu hình.
- Từ chối path traversal như ../.
- Không đi theo symbolic link khi duyệt cây nếu policy không cho phép.
- Kiểm tra thuộc tính với LinkOption.NOFOLLOW_LINKS.
- Không xóa root, parent hoặc path rỗng do lỗi normalize.
- Từ chối file type không đúng dự kiến.

Path.normalize() chỉ chuẩn hóa thành phần đường dẫn; nó không chứng minh target thực tế nằm trong root khi có symbolic link. Kiểm tra startsWith(root) trên path đã normalize cũng không tự loại bỏ TOCTOU nếu attacker có thể thay symlink hoặc directory giữa lúc kiểm tra và delete.

## 19. TOCTOU và file identity

TOCTOU là race giữa thời điểm kiểm tra một path và thời điểm sử dụng path đó. Ví dụ cleaner kiểm tra file X là regular file, sau đó attacker thay X thành symlink trước khi delete hoặc trước khi mở thư mục con.

Biện pháp giảm rủi ro:

- Storage root không cho người dùng không tin cậy ghi hoặc thay directory.
- Dùng immutable unique filename.
- Giữ metadata lock trong lúc revalidate và quarantine.
- Dùng NOFOLLOW_LINKS khi đọc attributes.
- Kiểm tra fileKey nếu provider hỗ trợ, nhưng không coi fileKey là portable identity tuyệt đối.
- Dùng SecureDirectoryStream khi provider hỗ trợ để thao tác tương đối với directory handle.
- Hạn chế quyền của cleanup process.

SecureDirectoryStream không được mọi provider hỗ trợ. Nếu không có primitive an toàn cần thiết và directory có thể bị attacker thay đổi đồng thời, hãy cô lập quyền ghi hoặc từ chối cleanup tự động trong vùng đó.

## 20. Java: duyệt candidate mà không theo symbolic link

Files.walkFileTree() mặc định không theo symbolic link nếu không truyền FOLLOW_LINKS. Có thể dùng FileVisitor để phân loại file:

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) throws IOException {

            if (attrs.isSymbolicLink()) {
                recordSkippedLink(file);
                return FileVisitResult.CONTINUE;
            }

            if (attrs.isRegularFile()) {
                inspectCandidate(file, attrs);
            }
            return FileVisitResult.CONTINUE;
        }
    });

Đây chỉ là bước inventory/mark. Không xóa trực tiếp trong visitFile dựa trên một lần quét. Cleaner cần đưa candidate vào quy trình revalidation với metadata lock và manifest mới nhất.

Nếu visitor nhận file thay đổi giữa lúc đọc attributes và lúc xử lý, phải kiểm tra lại file identity trước khi quarantine. Không dựa vào BasicFileAttributes cũ như một bảo đảm rằng path chưa đổi.

## 21. Java: kiểm tra path dưới storage root

Một bước kiểm tra lexical cơ bản:

    static Path resolveUnderRoot(Path root, String relative)
            throws IOException {
        Path normalizedRoot = root.toAbsolutePath().normalize();
        if (relative == null || relative.trim().isEmpty()) {
            throw new IOException("Cleanup path rỗng");
        }
        Path supplied = Paths.get(relative);
        if (supplied.isAbsolute()) {
            throw new IOException("Chỉ chấp nhận relative path");
        }
        Path candidate = normalizedRoot.resolve(supplied).normalize();

        if (candidate.equals(normalizedRoot)
                || !candidate.startsWith(normalizedRoot)) {
            throw new IOException("Cleanup path không hợp lệ");
        }
        return candidate;
    }

Hàm này chỉ chống một số path traversal về mặt lexical. Nó không chống symbolic-link race và không chứng minh target filesystem vẫn ở dưới root. Production cleanup cần root có quyền bảo vệ, no-follow checks và thao tác directory-relative an toàn khi provider hỗ trợ.

Trong code thực tế, validate relative path format và file ID trước khi resolve; không nhận path tuyệt đối từ dữ liệu không tin cậy.

## 22. Java: delete file và xử lý lỗi

Với một file candidate đã được quarantine và revalidate:

    static boolean deleteQuarantinedFile(Path path) throws IOException {
        try {
            return Files.deleteIfExists(path);
        } catch (AccessDeniedException e) {
            recordDeleteDeferred(path, "access-denied");
            return false;
        } catch (DirectoryNotEmptyException e) {
            recordDeleteDeferred(path, "directory-not-empty");
            return false;
        }
    }

Delete có thể thất bại vì file đang mở, quyền truy cập, antivirus/indexer, filesystem read-only hoặc lỗi I/O. Không retry vô hạn trong vòng lặp nóng. Ghi nhận lỗi, áp dụng backoff và thử lại sau.

Với thư mục, phải duyệt và xóa theo thứ tự bottom-up sau khi xác minh toàn bộ subtree thuộc quarantine. Không dùng recursive delete trên path chưa được xác minh hoặc path có thể chứa dữ liệu ngoài store.

## 23. File đang mở và khác biệt giữa hệ điều hành

Trên một số hệ Unix, unlink một file đang mở có thể xóa directory entry trong khi process giữ file descriptor vẫn đọc/ghi đối tượng file đó. Trên Windows, việc xóa/rename file đang mở thường phụ thuộc sharing mode và có thể bị từ chối.

Không dựa vào khác biệt này để thiết kế cleanup. Một reader vẫn có thể cần file path cho lần mở tiếp theo hoặc cần các file khác cùng generation. Hãy dùng pin/lease và đợi reader hoàn tất theo protocol trước khi quarantine.

Với memory-mapped file, việc đóng FileChannel không nhất thiết unmap ngay MappedByteBuffer. Mapping còn sống có thể tiếp tục giữ tài nguyên hoặc cản trở delete/rename trên một số nền tảng. Reader phải giữ pin cho đến khi mapping không còn được sử dụng; API MappedByteBuffer cũ không có unmap portable deterministic.

## 24. Temporary file không đồng nghĩa file mồ côi

File có suffix .tmp, .part hoặc .staging có thể vẫn đang được writer tạo. Không xóa chỉ vì tên có vẻ tạm hoặc file đã cũ.

Để nhận diện staging orphan:

- Mỗi writer có staging ID duy nhất.
- Ghi owner/process instance và operation ID vào metadata nếu cần.
- Writer giữ lock/lease trong suốt giai đoạn prepare.
- Cleaner xác minh lease hết hạn và không còn lock hợp lệ.
- Kiểm tra file không được manifest/pointer tham chiếu.
- Quarantine trước khi delete.

Nếu process crash, staging file có thể là bằng chứng recovery. Chính sách phải xác định file nào có thể resume, file nào phải bỏ, và khi nào được xóa sau khi recovery đã hoàn tất.

## 25. Backup và recovery là dependency của cleanup

Generation không còn active vẫn có thể là nguồn của:

- Full backup gần nhất.
- Incremental backup chưa được hợp nhất.
- WAL replay cần cho recovery.
- Snapshot đang được kiểm tra hoặc restore.
- Replication đang ở trạng thái lag.

Manifest backup nên ghi rõ dependency vào generation/segment. Cleaner chỉ xóa khi dependency đã hết retention hoặc đã được thay thế bằng backup/checkpoint khác được xác minh.

Không xóa log segment chỉ vì snapshot mới đã publish nếu snapshot chưa force/validate hoặc chưa bao phủ đúng applied position. Recovery protocol phải xác nhận checkpoint và log range trước khi retire segment.

## 26. Cleanup phải idempotent và chịu được crash

Cleanup worker có thể crash sau khi:

- Ghi cleanup intent nhưng chưa move.
- Move file sang trash nhưng chưa ghi trạng thái.
- Ghi trạng thái quarantine nhưng chưa delete.
- Delete file nhưng chưa cập nhật metadata hoàn tất.

Thiết kế để lần chạy sau có thể xác định trạng thái:

| Trạng thái quan sát | Hành động khi retry |
| --- | --- |
| Intent có, source còn | Revalidate rồi move hoặc hủy intent |
| Source không còn, quarantine còn | Tiếp tục delete quarantine |
| Source và quarantine đều không còn | Đánh dấu hoàn tất sau khi xác minh |
| Source đã được publish lại | Không delete; ghi conflict và điều tra |
| Metadata không rõ hoặc checksum mismatch | Dừng, giữ file để điều tra |

Idempotent nghĩa là chạy lại không tạo side effect phá hủy mới khi thao tác trước đã hoàn tất. Không coi NoSuchFileException là thành công tuyệt đối nếu chưa xác minh candidate ID và trạng thái metadata.

## 27. Tombstone và cleanup journal

Một tombstone hoặc cleanup journal ghi lại ý định retire/delete:

    cleanupId: cleanup-8c21
    generationId: gen-104
    sourcePath: generations/gen-104.bin
    quarantinePath: trash/cleanup-8c21.bin
    manifestVersion: 108
    state: QUARANTINED

Record cần có sequence/version, checksum hoặc cơ chế integrity phù hợp. Ghi intent trước khi chuyển file; sau move, ghi state mới theo durability protocol. Khi restart, recovery đọc journal và đối chiếu source/quarantine để tiếp tục an toàn.

Không xóa tombstone ngay khi file vật lý đã biến mất. Giữ tombstone đủ lâu để ngăn file cũ được tái tạo hoặc backup/restore vô tình làm sống lại một generation đã retire.

## 28. Retention và grace period

Grace period là khoảng chờ giữa khi generation được retire và khi nó đủ điều kiện cleanup. Nó giúp reader/backup đang hoàn tất và giảm nhạy cảm với timing.

Grace period phải dựa trên:

- Thời gian đọc dài nhất được hỗ trợ.
- Thời gian backup hoặc snapshot có thể giữ dependency.
- Lease TTL và heartbeat interval.
- Thời gian replication lag.
- Khoảng thời gian recovery/rollback được phép.
- Biên sai lệch đồng hồ nếu lease dùng wall clock.

Grace period chỉ là một điều kiện bổ sung, không thay thế pin/lease hoặc kiểm tra dependency. Nếu reader có thể chạy vô hạn, chỉ chờ một khoảng thời gian cố định không đủ an toàn.

## 29. Giới hạn tốc độ và ưu tiên cleanup

Cleanup quá nhanh có thể cạnh tranh I/O với workload chính. Cleanup quá chậm có thể làm đầy đĩa và ngăn writer commit generation mới.

Theo dõi:

- Candidate bytes và số file đang chờ.
- Bytes deleted mỗi giây.
- Số file quarantine.
- Dung lượng trash/staging.
- Free space reserve.
- Thời gian cleanup backlog tồn tại.
- p95/p99 latency foreground.
- Số lần delete retry và lỗi.

Có thể giới hạn worker count, bytes/s và số file mỗi batch. Khi free space thấp, tăng ưu tiên cleanup chỉ sau khi xác minh candidate; không bỏ qua safety check để giải phóng dung lượng khẩn cấp.

## 30. Kiểm thử interleaving giữa writer, reader và cleaner

Tạo test có barrier để ép các thứ tự thao tác:

1. Cleaner mark candidate; writer publish generation mới; cleaner revalidate.
2. Reader pin generation cũ; writer publish generation mới; cleaner chạy.
3. Reader chuẩn bị pin trong khi cleaner đang lấy metadata lock.
4. Writer đang ghi staging; cleaner quét file tạm.
5. Cleaner move file vào quarantine; process crash trước khi ghi journal state.
6. Cleaner delete file; process crash trước khi đánh dấu DONE.
7. Backup pin segment; merge retire segment; cleanup thử xóa.
8. Symlink hoặc directory entry thay đổi giữa inventory và revalidation.

Mỗi test phải chứng minh:

- Không file nào được manifest active tham chiếu bị xóa.
- Reader đã pin có thể hoàn tất.
- File staging của writer còn lease không bị xóa.
- Candidate bị re-publish hoặc có dependency mới sẽ không bị xóa.
- Retry sau crash không xóa nhầm file khác.
- File ngoài storage root không bị chạm tới.

## 31. Fault injection và kiểm tra sau restart

Chèn điểm crash sau mỗi ranh giới bền vững:

- Sau cleanup intent force.
- Sau move sang quarantine.
- Sau directory metadata sync nếu platform protocol yêu cầu.
- Sau update journal state.
- Sau delete vật lý.
- Trước/sau khi đánh dấu DONE.

Sau restart, chạy recovery/cleanup lại và xác minh:

- CURRENT và manifest vẫn trỏ generation hợp lệ.
- Không mất file còn được tham chiếu.
- Candidate đã quarantine được xử lý tiếp.
- Tombstone không bị bỏ sót.
- Không có file mới bị xóa do path cũ được tái sử dụng.
- Disk usage và cleanup backlog được cập nhật đúng.

Chạy trên filesystem triển khai. Atomic move, lock, delete file đang mở và durability của directory entry có thể khác giữa local filesystem, Windows, Linux, NFS và SMB.

## 32. Metrics và log vận hành

Log có cấu trúc nên ghi:

- Cleanup ID và worker/process instance.
- Candidate generation/file ID.
- Manifest version đã dùng để mark và revalidate.
- Reader pin/lease count hoặc min active epoch.
- Lý do candidate đủ điều kiện hoặc bị giữ lại.
- Source và quarantine path đã chuẩn hóa.
- File size/fileKey nếu provider hỗ trợ.
- Thời điểm intent, quarantine, delete và retry.
- Exception category và retry count.

Metrics hữu ích:

- cleanup_candidates_total
- cleanup_quarantined_total
- cleanup_deleted_bytes_total
- cleanup_deferred_total theo lý do
- cleanup_retry_total
- cleanup_duration_seconds
- cleanup_lock_wait_seconds
- reader_pin_age_seconds
- retired_generation_bytes
- trash_bytes

Không log nội dung file hoặc dữ liệu nhạy cảm. Dùng generation ID và checksum để đối chiếu thay vì dump payload.

## 33. Thứ tự lấy khóa và tránh deadlock

Khi hệ thống có metadata lock, reader lease lock và per-generation lock, mọi actor cần tuân theo cùng một thứ tự lấy khóa. Ví dụ:

    metadata lock
        -> generation lease metadata
            -> per-generation operation lock

Không để writer lấy generation lock rồi chờ metadata lock trong khi cleaner giữ metadata lock và chờ generation lock. Đây là chu trình chờ có thể tạo deadlock.

Quy tắc thực hành:

- Công bố một thứ tự khóa toàn hệ thống và áp dụng cho writer, reader, backup, merger và cleaner.
- Nếu cần nhiều khóa cùng loại, lấy theo thứ tự generation ID ổn định.
- Giữ metadata lock trong khoảng ngắn để kiểm tra, pin, commit hoặc quarantine.
- Không thực hiện checksum, copy lớn hoặc recursive delete khi đang giữ metadata lock.
- Nếu phải chờ I/O hoặc retry, nhả khóa rồi quay lại revalidate từ đầu.
- Đặt timeout và ghi nhận lock wait; timeout không phải lý do để bỏ qua safety check.

Nếu thao tác phải nhả lock giữa các stage, dùng state machine và intent journal để lần chạy tiếp theo xác minh lại điều kiện. Không giữ khóa lâu vô hạn chỉ để tránh viết recovery protocol.

## 34. Checklist trước khi xóa một file

- [ ] Candidate có file ID/generation bất biến.
- [ ] Candidate không còn trong manifest authoritative đã commit.
- [ ] Writer không còn staging lease hoặc lock hợp lệ.
- [ ] Không có reader pin/lease/epoch có thể cần file.
- [ ] Backup, replication và recovery không còn dependency.
- [ ] Retention và legal/operational hold đã hết.
- [ ] Metadata được đọc lại ngay trước khi quarantine.
- [ ] Path nằm dưới storage root và không vượt qua symlink policy.
- [ ] File identity vẫn khớp candidate đã mark.
- [ ] Move sang quarantine tuân thủ atomicity requirement.
- [ ] Cleanup journal/tombstone cho phép retry sau crash.
- [ ] Delete có giới hạn tốc độ, retry/backoff và log.
- [ ] Sau cleanup, manifest/current và invariant vẫn hợp lệ.

Tránh xóa nhầm khi cleanup chạy đồng thời với ghi đòi hỏi một protocol vòng đời rõ ràng. Writer chỉ publish generation bất biến sau commit point; reader pin generation trước khi mở; cleaner mark candidate rồi revalidate dưới metadata lock, kiểm tra mọi dependency và quarantine trước khi delete. Khi cleanup có journal, retry idempotent và kiểm thử interleaving/fault injection, hệ thống có thể dọn file cũ mà vẫn bảo vệ dữ liệu đang được sử dụng hoặc cần cho recovery.
