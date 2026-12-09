# Kiểm thử trên các hệ điều hành và hệ thống tệp mục tiêu

Một chương trình Java có thể dùng cùng API Path, Files và FileChannel trên Windows, Linux và macOS, nhưng điều đó không có nghĩa mọi thao tác đều có semantics giống nhau. Quyền truy cập, symbolic link, file lock, rename, xóa file đang mở, atomic move, cache metadata, force và tên đường dẫn phụ thuộc filesystem provider, hệ điều hành, mount option và cách volume được cung cấp.

Vì vậy, kiểm thử file persistence cần hai lớp: kiểm thử logic theo hợp đồng của ứng dụng và kiểm thử tích hợp trên những hệ điều hành/filesystem thật sự được hỗ trợ. Unit test chạy trên một máy developer không chứng minh ứng dụng sẽ hoạt động giống vậy trên NTFS, ext4, APFS, NFS, SMB hoặc container volume. Ngược lại, cũng không nên viết code rẽ nhánh chỉ dựa trên tên hệ điều hành nếu điều cần biết thực sự là provider có hỗ trợ một capability hay không.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Kiểm thử đa nền tảng phải xác minh ghi nguyên tử, force, khóa liên tiến trình, kiểm soát toàn vẹn, backup, recovery và cleanup trên đúng filesystem triển khai.

Sau bài học, người học có thể:

- Phân biệt Java API contract với hành vi phụ thuộc provider và filesystem.
- Thiết kế test matrix theo OS, filesystem, mount và runtime.
- Kiểm tra capability của FileStore và FileAttributeView.
- Kiểm thử path syntax, case sensitivity, Unicode và giới hạn tên.
- Xác minh symbolic link, quyền POSIX/ACL và file identity.
- Kiểm thử atomic move, file lock, delete khi file đang mở và force.
- Đánh giá khác biệt giữa local, network, removable và container filesystem.
- Tổ chức test theo capability thay vì giả định OS.
- Chạy multi-process, crash và recovery test trên môi trường mục tiêu.
- Ghi nhận giới hạn hỗ trợ và bằng chứng xác minh cho từng nền tảng.

## 1. Cùng Java API không có nghĩa cùng filesystem semantics

Java NIO cung cấp một lớp API chung. Path, Files, FileChannel và FileStore giúp code ít phụ thuộc cú pháp native, nhưng provider chuyển các thao tác đó sang khả năng của filesystem và hệ điều hành.

Một số khác biệt có thể quan sát:

- Windows thường dùng ACL và sharing mode; Unix-like thường dùng owner/group/mode bits.
- Linux filesystem phổ biến thường phân biệt hoa/thường trong tên; volume macOS hoặc Windows thường có cấu hình không phân biệt hoa/thường, nhưng vẫn có ngoại lệ.
- Xóa file đang mở thường dễ thực hiện hơn trên Unix-like; Windows có thể từ chối tùy sharing mode.
- Atomic move chỉ được bảo đảm khi provider và filesystem hỗ trợ trong phạm vi được yêu cầu.
- File lock có thể mang tính advisory và có semantics khác trên network filesystem.
- Force dữ liệu file không tự bảo đảm directory entry đã bền vững trên mọi nền tảng.

Đừng biến một quan sát từ máy cá nhân thành giả định cho toàn bộ production.

## 2. Phân biệt bốn lớp ảnh hưởng đến hành vi

Khi một test thất bại, cần xác định lỗi thuộc lớp nào:

| Lớp | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Java API | Path, Files.move, FileChannel.force | Đọc contract và exception |
| FileSystemProvider | Default provider, ZIP FS, provider tùy chỉnh | Kiểm tra provider và capability |
| OS và filesystem | NTFS, ext4, APFS, XFS | Integration test trên máy/volume thật |
| Môi trường triển khai | ACL, mount option, container, network, quota | Test trong cấu hình gần production |

Một unit test dùng Jimfs hoặc ZIP filesystem có thể hữu ích để kiểm tra logic Path, nhưng không chứng minh behavior của NTFS hay ext4. Test double xác minh code của ứng dụng; integration test xác minh semantics thật.

## 3. Xác định môi trường thực tế của test

Mỗi lần test nên ghi:

- Java runtime và version.
- OS name/version/architecture.
- FileSystemProvider class.
- FileStore name/type.
- Root hoặc mount được dùng.
- Attribute views được hỗ trợ.
- Container/VM hay bare metal.
- Local, network, removable hay memory-backed storage.
- Mount options và quota nếu biết.

Không chỉ ghi OS name. Hai máy Linux có thể dùng filesystem, mount option và storage stack khác nhau; hai volume trên cùng máy cũng có thể có semantics khác nhau.

Ví dụ lấy thông tin chẩn đoán:

    Path root = testRoot.toAbsolutePath().normalize();
    FileStore store = Files.getFileStore(root);

    System.out.println(root.getFileSystem().provider().getClass().getName());
    System.out.println(store.name());
    System.out.println(store.type());
    System.out.println(store.supportsFileAttributeView("posix"));
    System.out.println(store.supportsFileAttributeView("acl"));

Thông tin này phục vụ báo cáo test, không phải danh sách đầy đủ capability. Một capability cần được kiểm tra bằng API tương ứng và có thể còn phụ thuộc quyền hiện tại.

## 4. Kiểm thử theo capability thay vì chỉ theo OS

Không nên viết:

    if (osName.contains("Windows")) {
        assumeNoAtomicMove();
    }

OS name không chứng minh một volume cụ thể có hỗ trợ hay không. Thay vào đó:

- Kiểm tra supportsFileAttributeView khi cần POSIX hoặc ACL view.
- Thử tạo symbolic link trong sandbox và xử lý UnsupportedOperationException/IOException.
- Thử atomic move trên cùng filesystem và phân loại AtomicMoveNotSupportedException.
- Kiểm tra provider có hỗ trợ SecureDirectoryStream.
- Thực hiện integration test cho file lock và force trên volume mục tiêu.

Capability detection không thay thế test behavior. Ví dụ supportsFileAttributeView("posix") chỉ nói provider hỗ trợ view; thao tác set permission vẫn có thể thất bại vì quyền hoặc policy.

## 5. Path syntax và path identity

Không nối path bằng chuỗi:

    String fileName = root.toString() + "/" + childName;

Dùng Path.resolve():

    Path file = root.resolve(childName);

Dấu phân cách, drive letter, UNC path, root và quy tắc normalize khác nhau giữa provider. Path là đối tượng có provider; không nên chuyển qua String rồi tự tách bằng slash.

Path.normalize() xử lý thành phần . và .. về mặt lexical. Nó không giải quyết symbolic link và không chứng minh path tồn tại dưới một root thực tế. Khi kiểm tra identity, dùng API Path/Files phù hợp thay vì so sánh chuỗi tuyệt đối.

## 6. Case sensitivity và tên file

Case sensitivity không thể suy ra an toàn chỉ từ OS:

- ext4 và nhiều filesystem Linux thường phân biệt hoa/thường.
- NTFS thường bảo toàn chữ hoa/thường nhưng mặc định không phân biệt trong nhiều cấu hình; có thể có thư mục bật case sensitivity.
- APFS có thể được tạo ở chế độ phân biệt hoặc không phân biệt hoa/thường.
- Network share có thể áp dụng semantics của server.

Nếu format lưu trữ dùng ID làm tên file, hãy dùng alphabet ổn định và không dựa vào khác biệt chỉ ở chữ hoa/thường. Ví dụ Record-A và record-a có thể là hai tên khác nhau trên một volume nhưng va chạm trên volume khác.

Một probe chỉ nên chạy trong thư mục test riêng:

    Path upper = testRoot.resolve("CaseProbe");
    Path lower = testRoot.resolve("caseprobe");
    Files.createFile(upper);
    boolean lowerResolves = Files.exists(lower);

Giá trị này chỉ mô tả volume tại thời điểm test. Không dùng probe để thay đổi naming policy của store đang hoạt động.

## 7. Unicode normalization và tên file

Hai chuỗi Unicode có thể hiển thị giống nhau nhưng dùng chuỗi code point khác nhau. Filesystem hoặc network server có thể chuẩn hóa, so sánh hoặc lưu tên theo quy tắc riêng.

Không dùng tên file do người dùng nhập trực tiếp làm identity bền vững. Hãy:

- Chuẩn hóa identifier ở tầng ứng dụng theo một policy cố định.
- Mã hóa ID thành dạng an toàn cho tên file.
- Giữ display name trong metadata, không dùng làm path.
- Kiểm thử tên có dấu, ký tự kết hợp, emoji và ký tự ngoài BMP nếu sản phẩm hỗ trợ.
- Không giả định byte representation của tên giống nhau giữa các OS.

## 8. Độ dài path và giới hạn tên

Giới hạn độ dài tên component, tổng path, số file trong directory và số lượng directory con khác nhau giữa filesystem và cấu hình OS. Windows có nhiều chế độ xử lý long path; network share và tool ngoài Java có thể có giới hạn riêng.

Thiết kế nên:

- Giữ tên file ngắn và có giới hạn rõ.
- Chia shard directory theo hash/ID nếu một thư mục có quá nhiều file.
- Không đặt metadata dài vào filename.
- Test path gần giới hạn thực tế của môi trường hỗ trợ.
- Xử lý IOException thay vì dự đoán một ngưỡng byte chung cho mọi filesystem.

## 9. Symbolic link và link traversal

Files.exists(path) mặc định theo symbolic link. Với dangling symlink, exists() có thể trả false dù directory entry vẫn tồn tại. Dùng NOFOLLOW_LINKS khi cần kiểm tra chính link:

    boolean entryExists = Files.exists(
        path, LinkOption.NOFOLLOW_LINKS
    );
    boolean symbolic = Files.isSymbolicLink(path);

Files.walkFileTree() mặc định không theo symbolic link nếu không truyền FOLLOW_LINKS. Tuy nhiên, điều đó không loại bỏ TOCTOU: entry có thể bị thay sau khi kiểm tra.

Test cần bao gồm:

- Symlink hợp lệ trong storage root.
- Dangling symlink.
- Symlink trỏ ra ngoài root.
- Symlink tạo vòng.
- Directory bị thay bằng symlink giữa inventory và open.
- Provider không hỗ trợ symbolic link.

Nếu storage root có thể bị user không tin cậy sửa đồng thời, cần bảo vệ quyền directory hoặc dùng thao tác directory-relative an toàn khi provider hỗ trợ.

## 10. File attributes và file identity

BasicFileAttributes cung cấp size, timestamps, type và fileKey. fileKey có thể null hoặc không có semantics giống nhau giữa provider.

Không dùng lastModifiedTime làm version duy nhất. Timestamp có thể có độ phân giải thấp, thay đổi khi copy/restore hoặc bị cập nhật bởi tool bên ngoài.

Với file generation, dùng ID bất biến trong manifest và checksum nội dung. fileKey có thể bổ sung để phát hiện path đã trỏ đến đối tượng khác trên provider hỗ trợ, nhưng không phải identity portable tuyệt đối.

## 11. POSIX permissions và Windows ACL

POSIX thường biểu diễn quyền bằng owner, group và read/write/execute bits. Windows dùng ACL, token và inheritance. Cùng một lời gọi Java có thể không có view tương ứng trên mọi provider.

Kiểm tra capability:

    FileStore store = Files.getFileStore(directory);
    boolean hasPosix = store.supportsFileAttributeView("posix");
    boolean hasAcl = store.supportsFileAttributeView("acl");

Nếu cần PosixFileAttributeView hoặc AclFileAttributeView, kiểm tra view trước và xử lý null/unsupported. Không giả định setReadable(false) tạo ra một ACL chính xác hoặc mô phỏng được mọi quyền hiệu lực.

Permission test phải chạy bằng tài khoản tương đương service production. Root/Administrator có thể vượt qua một số ràng buộc mà service bình thường không vượt qua.

## 12. Directory permission khác file permission

Trên POSIX, đọc file cần quyền read trên file và search/execute trên directory cha. Tạo hoặc xóa directory entry cần quyền thích hợp trên parent directory. Windows ACL có thể áp dụng quyền khác theo inheritance và object type.

Test riêng:

- Có quyền đọc file nhưng không traverse được parent.
- File không có write permission.
- Directory không cho tạo file.
- Directory cho tạo file nhưng không cho delete/rename.
- ACL bị thay đổi khi process đang chạy.

Không gộp mọi tình huống thành một test read-only.

## 13. Tạo file mới và CREATE_NEW

CREATE_NEW yêu cầu tạo file mới và thất bại nếu path đã tồn tại. Đây là cách hữu ích để tránh ghi đè tên generation:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writeFully(channel, payload);
        channel.force(true);
    }

Test trên provider mục tiêu:

- Hai process cùng tạo một path.
- File đã tồn tại.
- Parent directory missing.
- Parent directory read-only.
- Symlink đã tồn tại ở target.
- Tên va chạm do case sensitivity.

Chỉ một creator được thành công theo semantics CREATE_NEW của provider. Sau lỗi, kiểm tra không có file partial bị nhầm thành generation hợp lệ.

## 14. Rename, replace và ATOMIC_MOVE

Files.move() có thể được dùng để publish file mới. ATOMIC_MOVE yêu cầu provider thực hiện move nguyên tử hoặc ném AtomicMoveNotSupportedException. Không được mặc định mọi filesystem hỗ trợ.

Khi ATOMIC_MOVE được yêu cầu, các option khác có thể bị bỏ qua; nếu target đã tồn tại, hành vi replace hay fail có thể phụ thuộc provider. Vì vậy, test và protocol nên dùng destination name duy nhất hoặc một pointer file có quy tắc thay thế được kiểm chứng.

Test:

- Source và target cùng FileStore.
- Target chưa tồn tại.
- Target đã tồn tại.
- Source và target ở hai filesystem.
- Atomic move không hỗ trợ.
- Process crash trước/sau move.
- Directory metadata sau move.

Không fallback sang copy rồi delete mà vẫn báo thao tác atomic. Nếu cần fallback, phải thiết kế transaction/generation protocol riêng.

## 15. Cross-filesystem move

Move giữa hai FileStore thường không thể được bảo đảm atomic. Provider có thể ném IOException hoặc yêu cầu cách copy/delete khác.

Nếu phải chuyển dữ liệu giữa volume:

1. Copy sang staging ở destination.
2. Kiểm tra size và checksum.
3. Force dữ liệu destination theo contract.
4. Publish metadata/pointer ở destination.
5. Chỉ sau commit mới retire source.

Đây là copy-verify-publish, không phải một atomic rename xuyên filesystem. Test cần mô phỏng crash ở từng stage và chứng minh source vẫn tồn tại cho đến khi destination commit.

## 16. File đang mở: delete và rename khác nhau giữa OS

Trên Unix-like systems, unlink một file đang mở có thể xóa directory entry trong khi process giữ file descriptor vẫn đọc/ghi đối tượng file đó. Trên Windows, delete hoặc rename có thể bị từ chối tùy sharing mode khi handle khác còn mở.

Không dựa vào khác biệt này cho correctness. Dùng generation pin/lease để bảo vệ reader; đóng channel/mapping trước cleanup; kiểm thử behavior trên OS mục tiêu.

Với MappedByteBuffer, đóng FileChannel không nhất thiết unmap mapping ngay. Mapping còn sống có thể giữ tài nguyên hoặc cản trở delete/rename trên một số nền tảng. Không dựa vào System.gc() để giải phóng mapping đúng thời điểm.

## 17. File locks và process coordination

FileChannel.lock() cung cấp file locking API nhưng semantics phụ thuộc OS/provider:

- File lock thường mang tính advisory trên nhiều hệ thống.
- Lock được quản lý ở phạm vi JVM; hai thread trong cùng JVM có thể gặp OverlappingFileLockException thay vì chờ như một mutex thông thường.
- Process không tuân thủ protocol vẫn có thể ghi file.
- Network filesystem có thể có giới hạn hoặc hành vi lock khác local filesystem.
- Xóa và tạo lại lock file có thể làm process giữ lock trên đối tượng file khác với path mới.

Dùng một lock file ổn định và một protocol thống nhất cho mọi process. Không xóa lock file để “giải phóng khóa”. Test bằng hai JVM riêng, không chỉ hai thread.

## 18. Kiểm thử FileLock trên nhiều process

Một integration test nên:

1. Tạo store và lock file trong temp root.
2. Khởi chạy process A, lấy exclusive lock và giữ trong một khoảng xác định.
3. Khởi chạy process B, thử lấy cùng lock.
4. Xác minh B chờ hoặc nhận kết quả theo API/policy đã thiết kế.
5. Cho A kết thúc hoặc đóng channel.
6. Xác minh B có thể tiếp tục.
7. Lặp lại khi A bị terminate bất thường.

Dùng ProcessBuilder để tạo JVM riêng và timeout cho test. Không dùng Thread.sleep() cố định làm bằng chứng đồng bộ; dùng pipe, socket test harness hoặc marker file/condition có timeout để biết process đã vào đúng trạng thái.

## 19. FileChannel.force và durability

FileChannel.force(false) yêu cầu đồng bộ nội dung file đã sửa; force(true) yêu cầu đồng bộ nội dung và metadata file theo semantics của API/provider. Với file trên local storage, API có contract mạnh hơn; với storage không phải local, Java không bảo đảm cùng mức durability.

Force file không tự đồng bộ directory entry tạo ra bởi create/rename/delete. Java không có API portable được bảo đảm để fsync directory trên mọi provider.

Test cần phân biệt:

- Write thành công nhưng chưa force.
- Force thành công.
- Force thất bại.
- Close thất bại.
- Move/publish thành công nhưng directory metadata chưa được đồng bộ theo protocol.
- Crash process và power-loss simulation nếu môi trường hỗ trợ.

Không dùng test process kill đơn thuần để kết luận power-loss durability. Kernel và device cache có thể vẫn tiếp tục ghi sau khi process chết.

## 20. Atomicity và durability là hai thuộc tính khác nhau

Atomic move trả lời câu hỏi quan sát tên file có thấy trạng thái cũ hoặc mới theo một thao tác publish hay không. Durability trả lời câu hỏi trạng thái đã commit có còn sau crash/mất điện hay không.

Một operation có thể atomic với process đang chạy nhưng directory update chưa bền vững qua power loss. Ngược lại, force dữ liệu file không làm cho việc thay thế pointer trở thành atomic.

Test nên có assertion riêng cho:

- Không thấy file đích partial.
- Manifest/CURRENT chỉ trỏ generation đã validate.
- Sau restart, recovery chọn được generation hợp lệ.
- Mức durability được tuyên bố phù hợp semantics filesystem đã xác minh.

## 21. Local filesystem và network filesystem

Local filesystem thường có latency, cache và lock behavior khác NFS/SMB hoặc object-backed mount.

Network filesystem có thể có:

- Metadata cache và attribute cache.
- Network partition hoặc server failover.
- Lock lease và recovery sau client restart.
- Stale view giữa các client.
- Latency biến động.
- Semantics rename/close-to-open khác local.

Không giả định Files.exists() trên client B ngay lập tức phản ánh thao tác vừa thực hiện ở client A. Nếu ứng dụng cần multi-client consistency, phải kiểm tra contract server/mount và dùng protocol có fencing/version phù hợp.

## 22. Container, overlay filesystem và ephemeral storage

Container có thể dùng overlay filesystem, bind mount, named volume hoặc volume do orchestrator cung cấp. Mỗi loại có durability và performance khác nhau.

- Writable container layer có thể mất khi container bị thay thế.
- Overlay copy-up có thể làm thao tác ghi/rename có chi phí khác.
- Bind mount kế thừa semantics của host filesystem.
- Ephemeral volume có thể bị xóa cùng pod/container.
- tmpfs dùng RAM và có thể mất khi host/container dừng.
- Persistent volume có thể là network storage với lock/force semantics riêng.

Test trong container phải ghi rõ volume type và lifecycle. Không suy ra dữ liệu bền vững chỉ vì Files.write() thành công bên trong container.

## 23. Removable media, cloud mount và filesystem đặc biệt

USB/removable media có thể bị rút trong lúc ghi. Cloud sync folder có thể upload trễ hoặc tạo conflict file. FUSE/provider đặc biệt có thể không hỗ trợ đầy đủ lock, atomic move hoặc attributes.

Nếu sản phẩm hỗ trợ các môi trường này:

- Test disconnect/unmount trong lúc read/write.
- Test reconnect và recovery.
- Xác minh file không bị coi là durable chỉ vì client cache đã nhận dữ liệu.
- Test conflict khi nhiều client sửa cùng path.
- Ghi rõ capability không được hỗ trợ.

Nếu không hỗ trợ, fail fast hoặc từ chối cấu hình thay vì âm thầm hạ mức durability.

## 24. Sparse file, hard link và allocation semantics

Một số filesystem hỗ trợ sparse files, hard links, copy-on-write hoặc compression ở tầng filesystem; một số provider không hỗ trợ hoặc triển khai khác.

Không suy ra physical disk usage từ Files.size(), vì đây thường là logical size. Không giả định copy file luôn tạo một bản sao vật lý độc lập hoặc hard link luôn được giữ qua backup/restore.

Nếu format hoặc capacity planning phụ thuộc sparse allocation/hard link:

- Kiểm tra capability cụ thể.
- Đo physical usage bằng công cụ hệ điều hành.
- Test copy, backup và restore.
- Xác minh thay đổi một link không làm sai dữ liệu link khác.
- Có fallback an toàn khi provider không hỗ trợ.

## 25. Kiểm thử dung lượng và quota theo FileStore

FileStore.getUsableSpace() và getTotalSpace() chỉ cung cấp ước lượng tại thời điểm truy vấn. Chúng không reservation dung lượng và có thể không phản ánh quota user/project hoặc metadata capacity.

Test:

- Hết data blocks.
- Hết inode/metadata.
- User quota hoặc project quota.
- Volume read-only.
- Temp directory và target nằm trên hai FileStore khác nhau.
- Free space thay đổi giữa preflight và write.

Không làm đầy disk production. Dùng volume/VM/quota cô lập và ghi rõ giới hạn test.

## 26. Kiểm thử path separator và root type

Path có thể là:

- Unix absolute path bắt đầu từ root.
- Windows drive path.
- UNC path.
- Relative path.
- Provider-specific URI path.

Không kiểm tra path bằng string prefix vì /data/store2 có thể bắt đầu bằng chuỗi /data/store nhưng không nằm dưới directory đó. Dùng Path.normalize(), Path.startsWith() trên cùng provider và kiểm tra real path/symlink theo threat model.

Các test nên bao gồm:

- Relative path với . và ..
- Windows drive khác nhau.
- UNC path.
- Root path và empty path.
- Separator lẫn lộn.
- Path component là symlink.
- Case/Unicode collision.

## 27. Kiểm thử atomic replace trên filesystem đích

Không chỉ test ATOMIC_MOVE trên thư mục temp của hệ thống rồi suy ra data volume production hỗ trợ. Temp directory và store có thể nằm trên filesystem khác.

Test phải tạo staging và target trên cùng directory hoặc cùng FileStore mục tiêu. Xác minh:

- Writer A publish generation mới.
- Reader quan sát manifest/pointer theo protocol.
- Crash được inject trước và sau commit point.
- Target cũ không bị mất trước khi target mới hợp lệ.
- Unsupported atomic move được xử lý rõ.
- Restart recovery không chọn file tạm.

Nếu production dùng network share hoặc persistent volume, chạy contract test trên đúng loại volume đó.

## 28. Kiểm thử metadata caching và visibility

Trên một số network filesystem, metadata cache có thể khiến client khác nhìn thấy thay đổi trễ hơn. Test multi-client:

1. Client A tạo và publish generation.
2. Client B đọc CURRENT/manifest.
3. Client A thay generation theo protocol.
4. Client B mở lại và xác minh version.
5. Kiểm tra stale read, cache invalidation và fencing.

Nếu protocol yêu cầu visibility tức thời nhưng filesystem không cung cấp, phải đổi kiến trúc hoặc đặt metadata authoritative ở một hệ thống có consistency phù hợp.

## 29. Capability-based test với JUnit

Ví dụ JUnit 5 kiểm tra POSIX view khi provider hỗ trợ:

    @Test
    void posixPermissionsWhenSupported() throws Exception {
        Path file = Files.createTempFile(testRoot, "perm-", ".bin");
        FileStore store = Files.getFileStore(file);

        Assumptions.assumeTrue(
            store.supportsFileAttributeView("posix"),
            "Filesystem không hỗ trợ POSIX attributes"
        );

        PosixFileAttributeView view = Files.getFileAttributeView(
            file, PosixFileAttributeView.class,
            LinkOption.NOFOLLOW_LINKS
        );
        Assertions.assertNotNull(view);
    }

Test này chỉ xác minh capability và view có sẵn. Muốn xác minh quyền hiệu lực, phải chạy thao tác read/write dưới account phù hợp. Assumption không được báo như một test pass; báo cáo cần phân biệt skipped với passed.

## 30. Kiểm thử symlink có điều kiện

    @Test
    void symbolicLinkBehaviorWhenSupported() throws Exception {
        Path target = Files.createFile(testRoot.resolve("target.bin"));
        Path link = testRoot.resolve("link.bin");

        try {
            Files.createSymbolicLink(link, target.getFileName());
        } catch (UnsupportedOperationException | IOException e) {
            Assumptions.assumeTrue(
                false, "Symlink không khả dụng trong runner: " + e
            );
            return;
        }

        Assertions.assertTrue(Files.isSymbolicLink(link));
        Assertions.assertTrue(Files.exists(link));
        Assertions.assertTrue(Files.exists(
            link, LinkOption.NOFOLLOW_LINKS
        ));
    }

Trong test thực tế, phân loại lỗi do thiếu quyền tạo symlink khác với provider không hỗ trợ. Không biến mọi IOException thành skipped nếu lỗi có thể là bug của ứng dụng hoặc cấu hình CI sai.

## 31. Test lock, atomic move và force là integration contract

Một test double có thể mô phỏng exception nhưng không chứng minh kernel và filesystem có behavior mong muốn. Với những capability quan trọng, cần test contract trên môi trường mục tiêu:

- Hai JVM cùng lấy lock file.
- ATOMIC_MOVE trên directory thật của store.
- FileChannel.force trên volume thật.
- Delete/rename khi handle đang mở.
- ACL/mode dưới service account.
- Crash/restart với manifest và WAL.

Đối với power-loss durability, cần môi trường có khả năng kiểm thử storage stack phù hợp; process termination chỉ kiểm tra crash của process.

## 32. Tổ chức test suite theo tầng

| Tầng | Phạm vi | Tần suất |
| --- | --- | --- |
| Unit | Logic Path, parser, error mapping, state machine | Mỗi commit |
| Provider contract | Capability và API behavior trên provider được chọn | Mỗi commit hoặc nightly |
| OS integration | Permission, lock, atomic move, delete, force | Runner theo OS |
| Network/volume integration | NFS/SMB/container/persistent volume | Nightly hoặc trước release |
| Crash/recovery | Dừng process tại commit boundary và restart | Nightly/release |
| Operational drill | Backup/restore và sự cố thực tế mô phỏng | Theo lịch vận hành |

Giữ unit test nhanh và xác định. Đưa test cần quyền admin, quota hoặc volume đặc biệt sang runner chuyên dụng.

## 33. Ma trận OS và filesystem mục tiêu

Ví dụ ma trận cho một sản phẩm hỗ trợ nhiều môi trường:

| OS/runtime | Filesystem/volume | Trọng tâm |
| --- | --- | --- |
| Windows Server | NTFS | ACL, sharing mode, rename/delete đang mở, long path |
| Linux | ext4 hoặc XFS | POSIX mode, directory sync, lock, inode/space |
| macOS | APFS | Case mode, Unicode behavior, atomic replace |
| Linux VM/container | OverlayFS + bind/persistent volume | Copy-up, ephemeral layer, volume lifecycle |
| Linux/Windows client | NFS hoặc SMB | Lock, metadata cache, reconnect, stale view |
| Test runtime | ZIP FS/custom provider | Path/provider logic, không thay thế OS integration |

Đây là mẫu ma trận, không phải khẳng định mọi cấu hình đều được hỗ trợ. Chọn đúng phiên bản OS, filesystem, mount option và Java runtime đang nằm trong support policy của sản phẩm.

## 34. Chạy test trên runner thật

CI nên có runner hoặc job phù hợp:

- Windows runner với service account không đặc quyền.
- Linux runner trên filesystem local được hỗ trợ.
- macOS runner nếu sản phẩm phát hành cho macOS.
- Runner/volume chuyên dụng cho NFS, SMB hoặc persistent volume.
- Container test với volume type đúng production.

Ghi lại provider, FileStore, filesystem type và capability vào artifact của test. Nếu một job bị skip vì runner không hỗ trợ ACL hoặc symlink, report phải thể hiện skipped và nêu lý do; không tính skipped là verified.

Không cần chạy toàn bộ test matrix ở mỗi commit. Có thể chia smoke tests thường xuyên, contract tests nightly và recovery tests trước release; nhưng mọi môi trường được công bố hỗ trợ phải có lịch xác minh.

## 35. Property test và kiểm thử lặp

Một số lỗi chỉ xuất hiện sau nhiều lần tạo, rename, crash và cleanup. Dùng test lặp hoặc property-based test:

- Tạo nhiều generation với tên ngẫu nhiên và manifest version tăng.
- Xen kẽ read, write, replace và cleanup.
- Inject lỗi ở từng bước ghi/publish.
- Restart process và chạy recovery.
- Xác minh CURRENT luôn trỏ file có checksum đúng.
- Xác minh không có file active bị xóa.
- Xác minh mọi file không còn tham chiếu cuối cùng có thể được reclaim.

Seed ngẫu nhiên cần được ghi lại để tái lập. Đặt timeout và giới hạn số file/dung lượng để test không làm cạn runner.

## 36. Test cleanup và teardown trên từng OS

Teardown cũng có thể khác nhau:

- Windows có thể từ chối xóa file còn handle mở.
- Unix-like có thể cho unlink file đang mở nhưng directory entry biến mất.
- Symlink có thể bị follow nhầm nếu code cleanup không dùng NOFOLLOW policy.
- Network mount có thể trả lỗi tạm thời hoặc stale metadata.

Đóng channel, stream, FileLock và mapping có thể quản lý được trước khi cleanup. Với MappedByteBuffer API cũ, unmap không portable deterministic; test cần tránh giữ mapping sống khi cố xóa file và ghi nhận giới hạn của runtime.

Không viết teardown xóa đệ quy một path chưa xác minh. Mỗi test chỉ được xóa root sandbox do chính test tạo.

## 37. Báo cáo lỗi theo capability và môi trường

Một test report tốt cần có:

- Test ID và operation.
- OS/runtime/provider/FileStore.
- Capability dự kiến và capability quan sát được.
- Path/relative path đã làm sạch thông tin nhạy cảm.
- Exception type và cause chain.
- Trạng thái file/manifest trước và sau lỗi.
- Test được pass, fail hay skipped.
- Có phải behavior nằm ngoài support policy hay không.

Không ghi dữ liệu bí mật hoặc toàn bộ payload file vào log. Khi test thất bại chỉ trên một provider, giữ lại artifact tối thiểu để tái lập và phân loại lỗi là app bug, provider limitation hay cấu hình môi trường.

## 38. Định nghĩa support policy

Sản phẩm nên công bố:

- OS và phiên bản được hỗ trợ.
- Filesystem/volume được hỗ trợ.
- Capability bắt buộc: atomic move, lock, force, attributes, symbolic links nếu cần.
- Network filesystem nào được hỗ trợ hoặc không hỗ trợ.
- Container volume và ephemeral storage policy.
- Các giới hạn path/name/size đã kiểm chứng.
- Mức durability có thể cam kết.

Nếu một môi trường không cung cấp capability bắt buộc, fail fast với thông báo rõ ràng hoặc dùng fallback đã được thiết kế và kiểm thử. Không âm thầm hạ atomicity/durability mà vẫn giữ cùng lời hứa với người dùng.

## 39. Checklist kiểm thử đa nền tảng

- [ ] Ghi OS, JDK, provider, FileStore và mount/volume type.
- [ ] Tách API contract test khỏi OS/filesystem integration test.
- [ ] Kiểm tra capability thay vì suy ra chỉ từ OS name.
- [ ] Test path syntax, case sensitivity, Unicode và path length.
- [ ] Test symbolic link, dangling link và traversal.
- [ ] Test POSIX attributes và Windows ACL dưới service account.
- [ ] Test CREATE_NEW và concurrent creation.
- [ ] Test atomic move trên đúng FileStore đích.
- [ ] Test cross-filesystem move và fallback protocol.
- [ ] Test file lock bằng nhiều JVM.
- [ ] Test delete/rename khi file hoặc mapping đang mở.
- [ ] Test force, close và crash recovery.
- [ ] Test network metadata cache và reconnect nếu hỗ trợ.
- [ ] Test container/ephemeral/persistent volume lifecycle.
- [ ] Test quota, free-space race và metadata exhaustion.
- [ ] Test cleanup/teardown an toàn trên từng OS.
- [ ] Phân biệt PASS, FAIL và SKIPPED.
- [ ] Lưu evidence và cập nhật support policy khi môi trường thay đổi.

Kiểm thử trên các hệ điều hành và hệ thống tệp mục tiêu cần xác minh semantics thật của provider và volume mà ứng dụng sẽ sử dụng. Hãy tách unit test cho logic khỏi integration test cho permission, lock, atomic move, force, delete và recovery; kiểm tra capability trước khi chạy test có điều kiện; và chạy ma trận trên các môi trường được công bố hỗ trợ. Khi có bằng chứng cho từng OS/filesystem, đội phát triển có thể đưa ra cam kết durability và compatibility rõ ràng thay vì dựa vào giả định từ một máy phát triển.
