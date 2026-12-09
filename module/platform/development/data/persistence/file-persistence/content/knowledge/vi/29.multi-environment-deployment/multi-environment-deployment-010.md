# Lập quy trình di chuyển thư mục dữ liệu giữa máy

Di chuyển thư mục dữ liệu của một file store từ máy nguồn sang máy đích là một thay đổi vận hành có rủi ro cao. Một bản copy đủ file nhưng được chụp trong lúc writer đang hoạt động có thể chứa manifest từ thời điểm này, WAL từ thời điểm khác và index chưa theo kịp record. Máy đích có thể khởi động được nhưng đọc thiếu giao dịch, ghi đè generation hoặc cho phép hai writer cùng hoạt động.

Quy trình di chuyển phải bảo đảm một điểm nhất quán có thể xác định, chuyển đủ dữ liệu và metadata cần thiết, xác minh byte cùng cấu trúc trên máy đích, rồi mới chuyển quyền ghi. Cần đánh giá tương thích giữa runtime, format, filesystem, quyền, đường dẫn, khóa và dependency. Source phải được giữ nguyên và fence sau cutover để có thể rollback có kiểm soát.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Di chuyển phải giữ được bảo đảm ghi nguyên tử, force/fsync, khóa liên tiến trình, kiểm soát toàn vẹn, crash recovery, backup và kiểm thử trên môi trường đích.

Sau bài học, người học có thể:

- Lập inventory toàn bộ file và dependency của store.
- Đánh giá tương thích giữa máy nguồn và máy đích.
- Chọn quy trình offline hoặc online phù hợp.
- Tạo snapshot nhất quán và xác định recovery point.
- Copy dữ liệu theo manifest, checksum và relative path.
- Bảo toàn permission, ACL, symbolic link và thuộc tính cần thiết.
- Xác minh format, sequence, WAL, manifest và invariant trên máy đích.
- Cutover bằng fencing để chỉ có một writer active.
- Lập rollback plan theo trạng thái trước và sau khi target nhận ghi.
- Diễn tập, giám sát và hoàn tất migration có audit.

## 1. Vì sao không thể chỉ copy thư mục khi ứng dụng đang chạy?

Một file store có thể gồm nhiều thành phần có quan hệ:

- File dữ liệu hoặc immutable generation.
- CURRENT/pointer và manifest.
- WAL hoặc journal segment.
- Checkpoint và snapshot.
- Index có thể rebuild hoặc index bắt buộc.
- Checksum, metadata version và encryption metadata.
- Catalog backup hoặc metadata phục hồi.

Nếu copy từng file trong khi ứng dụng thay đổi chúng, bản đích có thể không đại diện cho bất kỳ trạng thái commit nào. Ví dụ, manifest đã trỏ sang generation mới nhưng file generation đó chưa được copy xong.

Copy file thành công chỉ chứng minh thao tác truyền byte hoàn tất. Nó không chứng minh tập file nhất quán về transaction.

## 2. Xác định phạm vi di chuyển

Trước khi lên lịch, ghi rõ:

- Store ID và thư mục root hiện tại.
- Máy/VM/container nguồn và đích.
- OS, JDK, filesystem và mount type hai bên.
- Dung lượng hiện tại, tốc độ tăng trưởng và số lượng file.
- Các process có quyền đọc/ghi.
- File nào là dữ liệu authoritative, file nào có thể rebuild.
- Backup gần nhất và kết quả restore rehearsal.
- Mục tiêu downtime, RPO và RTO.
- Người chịu trách nhiệm source, target, network và ứng dụng.

Không suy ra phạm vi từ tên thư mục. Xác định store root từ cấu hình đang triển khai và xác minh bằng store ID/manifest bên trong.

## 3. Chọn offline migration hay online migration

| Phương án | Cách làm | Phù hợp khi |
| --- | --- | --- |
| Offline | Dừng mọi writer, tạo consistent snapshot, copy và xác minh | Có cửa sổ downtime |
| Online | Copy snapshot nền, chuyển tiếp WAL/change log, fence writer rồi áp dụng phần đuôi | Cần giảm downtime và có log protocol hỗ trợ |

Offline thường dễ kiểm chứng hơn vì source đứng yên trong lúc copy. Online chỉ an toàn nếu hệ thống có cơ chế snapshot nhất quán, log liên tục, sequence có thể đối chiếu và điểm fence rõ ràng.

Không tự biến một bản copy đang chạy thành online migration. Nếu không có WAL/change stream đủ tin cậy, hãy chọn offline.

## 4. Kiểm tra tương thích máy nguồn và máy đích

Tạo compatibility matrix trước khi chuyển:

| Hạng mục | Nguồn | Đích | Điều kiện |
| --- | --- | --- | --- |
| Application version | Đang chạy | Dự kiến chạy | Đích đọc được format hiện tại |
| JDK/runtime | Version và vendor | Version và vendor | API/codec/crypto tương thích |
| Format version | Major/minor | Reader hỗ trợ | Không có required feature lạ |
| OS/architecture | Nền tảng nguồn | Nền tảng đích | Không phụ thuộc native layout |
| Filesystem | Type/mount | Type/mount | Hỗ trợ capability bắt buộc |
| Path semantics | Case/Unicode/length | Case/Unicode/length | Không collision hoặc truncate |
| Permissions | Owner/ACL/mode | Owner/ACL/mode | Service account đích có quyền đúng |
| Encryption | Key ID/provider | Key ID/provider | Có key và quyền giải mã |
| Locking | FileLock/lease | FileLock/lease | Protocol được hỗ trợ |

Không coi cùng OS là đủ tương thích. Hai volume trên cùng máy có thể có filesystem và mount options khác nhau.

## 5. Kiểm tra format và phiên bản ứng dụng

Trước migration:

1. Đọc format major/minor trong manifest/header.
2. Xác định version ứng dụng đang ghi.
3. Xác định version đích sẽ đọc và ghi.
4. Kiểm tra compatibility matrix của codec.
5. Xác minh có migration format bắt buộc hay không.
6. Chạy validator bằng đúng runtime dự kiến trên máy đích hoặc staging.

Không nâng format trong lúc copy byte-preserving. Nếu cần chuyển format, đó là bước migration riêng: đọc source, ghi generation mới, validate output và giữ source để rollback.

## 6. Kiểm tra capability của filesystem

Các capability có thể ảnh hưởng:

- Atomic move/replace.
- File locking.
- Force dữ liệu và metadata.
- POSIX attributes hoặc Windows ACL.
- Symbolic link và hard link.
- Case sensitivity.
- Unicode filename behavior.
- File size và path length limits.
- Sparse file, quota và inode capacity.

Kiểm tra trên đúng volume đích. Files.move với ATOMIC_MOVE có thể không được hỗ trợ; FileLock trên network filesystem có thể có semantics khác local; force không tự bảo đảm directory entry bền vững trên mọi provider.

Nếu một capability là yêu cầu bắt buộc mà đích không hỗ trợ, dừng migration hoặc chọn thiết kế triển khai khác đã được kiểm thử.

## 7. Inventory thư mục dữ liệu

Tạo inventory có thể đối chiếu:

| Trường | Ý nghĩa |
| --- | --- |
| Relative path | Đường dẫn tương đối từ store root |
| Entry type | Regular file, directory, symlink |
| Size | Logical byte size |
| Digest | SHA-256 hoặc digest theo policy |
| Format/version | Nếu là file có format |
| Generation/sequence | Quan hệ với commit state |
| Attributes | Permission/ACL và thuộc tính cần giữ |
| Classification | Required, rebuildable, temporary, retired |

Inventory phải được tạo từ một snapshot nhất quán hoặc khi writer đã dừng. Nếu tạo khi store còn thay đổi, inventory có thể không khớp dữ liệu thực tế lúc copy.

## 8. Phân loại file trước khi copy

Không phải mọi file trong thư mục đều có cùng vai trò:

- Required: manifest, generation active, WAL range cần recovery.
- Rebuildable: cache hoặc index có thể tái tạo từ nguồn authoritative.
- Temporary: file staging chưa commit.
- Retired: generation cũ có thể còn reader/backup dependency.
- Operational: lock file, pid file, heartbeat hoặc local runtime marker.

Không tự động bỏ qua mọi file có hậu tố .tmp, cũng không copy mọi pid/lock file sang máy đích. Quy tắc phải đến từ store protocol. File operational thường cần được tái tạo theo quy trình khởi động đích, còn dữ liệu committed phải được giữ.

Nếu không xác định được một file là gì, đánh dấu UNKNOWN và điều tra trước khi loại khỏi migration.

## 9. Tính dung lượng và kế hoạch truyền

Ước lượng:

- Tổng logical size và physical usage.
- Dung lượng staging.
- Dung lượng backup trước migration.
- Dung lượng WAL phát sinh trong cửa sổ online copy.
- Dung lượng tạm để verify/decrypt/decompress.
- Dự phòng cho compaction hoặc recovery.

Đích cần đủ dung lượng cho dữ liệu, metadata và phần tăng trưởng dự kiến. FileStore.getUsableSpace() chỉ là snapshot tại thời điểm kiểm tra; quota và inode có thể giới hạn trước khi hết free bytes.

Không bắt đầu copy nếu dung lượng chỉ vừa bằng source size. Cần chừa khoảng trống cho staging, checksum, restore và hoạt động bình thường sau cutover.

## 10. Chuẩn bị máy đích trước khi truyền

Chuẩn bị:

- Tạo mount/volume và thư mục staging riêng.
- Tạo service account hoặc xác định account chạy ứng dụng.
- Thiết lập ACL/mode/owner theo policy.
- Cài JDK và application version tương thích.
- Cấu hình encryption key access.
- Cài đặt monitoring, log path và backup destination.
- Kiểm tra filesystem capabilities.
- Xác minh network, DNS và thời gian hệ thống.

Không cho service đích tự động mở store ở chế độ ghi trong khi dữ liệu đang được copy. Đích phải ở trạng thái disabled hoặc read-only cho đến khi cutover được phê duyệt.

## 11. Backup trước migration

Trước khi thay đổi vị trí lưu trữ:

1. Xác minh backup gần nhất có manifest và checksum.
2. Kiểm tra backup có đủ snapshot/WAL dependency.
3. Thực hiện restore rehearsal trên môi trường riêng.
4. Ghi recovery point, actual RPO và thời gian restore.
5. Giữ backup ở storage độc lập với source và target.

Một bản copy của thư mục nguồn sang cùng volume không phải backup độc lập trước sự cố volume. Backup phải có failure domain riêng theo yêu cầu vận hành.

## 12. Chuẩn bị cửa sổ và thông báo downtime

Runbook cần ghi:

- Thời gian bắt đầu freeze.
- Thời gian dự kiến dừng service.
- Thời gian copy và verify.
- Người ra quyết định cutover.
- Điều kiện hủy migration.
- Thời điểm source được giữ read-only.
- Kế hoạch thông báo người dùng/consumer.

Ước lượng thời gian bằng rehearsal với kích thước tương tự. Không dùng tốc độ copy lý thuyết của mạng để cam kết downtime.

## 13. Quy trình offline: đóng băng writer

Trước snapshot:

1. Chuyển ứng dụng sang read-only hoặc maintenance mode.
2. Dừng nhận request tạo/thay đổi dữ liệu.
3. Dừng scheduler, batch job, compaction và cleanup.
4. Dừng mọi worker/process phụ có quyền ghi.
5. Xác minh không còn writer active.
6. Flush buffer ứng dụng và force các file theo durability contract.
7. Hoàn tất checkpoint nếu protocol yêu cầu.
8. Ghi commit sequence cuối cùng.

Chỉ kiểm tra process chính là chưa đủ. Cần kiểm tra cron, sidecar, admin tool và host khác có thể truy cập cùng store.

## 14. Tạo consistent snapshot

Snapshot phải chứa một trạng thái logic nhất quán:

- CURRENT và manifest.
- Generation được manifest tham chiếu.
- Checkpoint tương ứng.
- WAL segment cần thiết sau checkpoint.
- Index hoặc metadata cần thiết.
- Encryption metadata và dependency.

Nếu store dùng immutable generation và commit pointer, có thể pin generation đã commit rồi snapshot tập file liên quan. Nếu dùng snapshot filesystem, cần bảo đảm writer đã dừng hoặc snapshot barrier được hỗ trợ.

Ghi lại snapshot ID, store ID, generation, sequence và thời điểm. Không dùng timestamp làm căn cứ duy nhất để chọn recovery point.

## 15. Force và đóng mọi handle trước khi copy

Trước khi dừng source:

- Force các file/channel theo protocol.
- Đảm bảo manifest/pointer đã commit.
- Đóng channel, stream và lock.
- Chờ background flush hoàn tất.
- Xác minh process writer đã kết thúc.

FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata file theo contract Java/provider, nhưng directory entry và power-loss semantics còn phụ thuộc nền tảng. Nếu durability contract yêu cầu directory sync hoặc storage-level snapshot, cần xác minh capability riêng.

Không copy khi còn channel đang ghi hoặc MappedByteBuffer chưa được xử lý theo lifecycle của ứng dụng.

## 16. Copy sang staging trên máy đích

Không copy trực tiếp vào thư mục active. Dùng staging path mới:

    target-root/
      .migration-staging-<migration-id>/
      active/

Copy theo inventory và relative path. Tạo directory trước, rồi copy file theo thứ tự dependency nếu protocol yêu cầu. Mọi file đích phải được tạo mới hoặc ghi vào staging rỗng để tránh trộn dữ liệu từ lần migration trước.

Không follow symlink ngoài policy. Với symbolic link, xác minh target và tạo lại link nếu đích hỗ trợ; không biến link thành bản copy nội dung một cách âm thầm.

## 17. Copy byte-preserving

Nếu mục tiêu là chuyển nguyên trạng store, copy byte gốc:

- Không parse rồi serialize lại.
- Không đổi newline hoặc encoding.
- Không tự đổi tên file.
- Không chuẩn hóa filename giữa các OS nếu chưa có migration mapping.
- Không sửa header/version trong lúc copy.

Nếu cần đổi format, thực hiện sau khi đã tạo một bản copy an toàn và dùng quy trình migration format riêng. Tách byte copy khỏi semantic conversion giúp checksum source/destination có thể đối chiếu.

## 18. Java: copy file theo chunk và force đích

Ví dụ đơn giản cho regular file ổn định:

    static void copyFile(Path source, Path target) throws IOException {
        try (FileChannel in = FileChannel.open(
                    source, StandardOpenOption.READ);
             FileChannel out = FileChannel.open(
                    target,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {

            ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
            while (true) {
                buffer.clear();
                int read = in.read(buffer);
                if (read < 0) {
                    break;
                }
                if (read == 0) {
                    throw new IOException("Source channel không tiến triển");
                }
                buffer.flip();
                while (buffer.hasRemaining()) {
                    int written = out.write(buffer);
                    if (written == 0) {
                        throw new IOException("Target channel không tiến triển");
                    }
                }
            }
            out.force(true);
        }
    }

Đây là ví dụ rút gọn cho blocking FileChannel và source đã được freeze. Production code cần giới hạn file size, tính digest trong lúc copy, xử lý retry/zero-progress theo policy, giữ attributes cần thiết và xác minh file size/digest sau copy. Không dùng ví dụ này để copy symlink hoặc file đang thay đổi.

## 19. Java: tính SHA-256 theo luồng

Đọc file theo chunk để không giữ toàn bộ nội dung trong RAM:

    static byte[] sha256(Path path) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 không có", e);
        }

        try (InputStream in = Files.newInputStream(path)) {
            byte[] buffer = new byte[1024 * 1024];
            int count;
            while ((count = in.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return digest.digest();
    }

Tính digest của source và destination từ snapshot ổn định rồi so sánh. SHA-256 xác minh hai luồng byte khớp với xác suất sai lệch cực thấp; nó không tự xác thực nguồn gốc nếu attacker có thể thay cả file và manifest.

## 20. Manifest migration

Tạo manifest cho mỗi migration:

| Field | Ý nghĩa |
| --- | --- |
| Migration ID | Định danh lần di chuyển |
| Store ID | Store logic |
| Source/target identity | Máy, volume hoặc mount |
| Snapshot ID | Điểm snapshot nhất quán |
| Generation/sequence | Commit point |
| Relative path | File trong store root |
| Entry type | File/directory/symlink |
| Size | Logical size |
| Digest | SHA-256 hoặc policy digest |
| Attributes | Permission/ACL cần giữ |
| Format version | Version file |
| Result | Copied/verified/failed |

Manifest phải được tạo từ inventory của snapshot và lưu ở nơi độc lập đủ tin cậy để đối chiếu. Nếu manifest được truyền qua mạng không tin cậy, ký hoặc xác thực manifest theo threat model.

## 21. Xác minh source và destination

Sau copy, kiểm tra:

- Số file và directory.
- Relative path của từng entry.
- Entry type.
- File size.
- Digest từng file.
- Generation, sequence và manifest.
- Symlink target theo policy.
- Attributes quan trọng.

Không chỉ so tổng dung lượng thư mục. Hai tập file khác nhau có thể có cùng tổng size.

Với file lớn, digest theo chunk hoặc parallelize có giới hạn. Đảm bảo source không bị thay đổi trong lúc hash; nếu source vẫn active, kết quả hash không đại diện cho một snapshot nhất quán.

## 22. Path mapping giữa hai hệ điều hành

Đường dẫn trong manifest nên là relative path theo format đã định nghĩa, không lưu absolute path của máy nguồn.

Khi resolve ở máy đích:

    Path root = targetRoot.toAbsolutePath().normalize();
    Path resolved = root.resolve(relativePath).normalize();
    if (!resolved.startsWith(root)) {
        throw new IOException("Path thoát khỏi store root");
    }

Đây là kiểm tra lexical cơ bản. Nếu manifest không tin cậy hoặc storage root có thể bị thay đổi đồng thời, cần xử lý symbolic link/TOCTOU và dùng thao tác directory-relative an toàn khi provider hỗ trợ.

Không nối path bằng dấu / hoặc \ thủ công. Dùng Path.resolve() và kiểm tra provider.

## 23. Case sensitivity và Unicode filename

Máy nguồn có thể cho phép hai file Data.bin và data.bin, nhưng máy đích không phân biệt hoa/thường. Unicode normalization cũng có thể làm hai tên hiển thị giống nhau va chạm.

Trước copy:

- Kiểm tra collision theo semantics của target.
- Kiểm tra reserved names và ký tự không hợp lệ.
- Kiểm tra component length và path length.
- Xác định policy Unicode normalization.
- Tạo mapping rõ ràng nếu phải đổi tên.

Không tự đổi tên trong lúc copy byte-preserving. Nếu có mapping, lưu manifest mapping và cập nhật mọi metadata tham chiếu trong một migration format riêng.

## 24. Permissions, owner và ACL

Quyền trên source có thể không chuyển nguyên trạng sang target:

- POSIX owner/group ID có thể khác.
- Windows SID/ACL có thể không tồn tại trên máy mới.
- Directory inheritance có thể tạo quyền khác.
- Mount options có thể override mode bits.
- Service account đích có thể khác account nguồn.

Định nghĩa quyền mong muốn theo role, không chỉ copy numeric UID/GID. Ví dụ: service account có read/write trên data, operator có read metadata, backup agent có quyền đọc, user khác không có quyền truy cập.

Áp dụng ACL/mode trên staging, sau đó test thao tác bằng đúng service account đích. Không mở quyền rộng để “làm cho ứng dụng chạy”.

## 25. Symbolic link, hard link và sparse file

Các filesystem có thể khác nhau về:

- Symbolic link support và quyền tạo link.
- Hard link support.
- Sparse allocation.
- File attribute views.
- Reparse point trên Windows.

Inventory phải phân biệt link với regular file bằng NOFOLLOW_LINKS. Không follow symlink trỏ ra ngoài root. Hard link có thể trở thành hai bản copy độc lập; nếu identity/link count có ý nghĩa, cần migration strategy riêng.

Sparse file có logical size lớn nhưng physical usage nhỏ. Copy thông thường có thể làm file đích chiếm đủ block. Ước lượng dung lượng theo physical allocation và kiểm tra sau copy nếu workload phụ thuộc sparse behavior.

## 26. Lock và runtime metadata

File lock của hệ điều hành không phải dữ liệu cần copy như một record. Khi source process dừng và channel đóng, OS lock thường được giải phóng theo semantics của provider. Lock file hoặc lease metadata có thể vẫn còn trên đĩa.

Quy trình:

- Fence mọi writer nguồn.
- Ghi lại owner/epoch và trạng thái lease.
- Không xóa lock file tùy tiện.
- Không mang pid file cũ sang target rồi coi process còn sống.
- Khởi tạo lock protocol trên target bằng epoch/fencing token mới.
- Xác minh chỉ một writer có thể commit.

Nếu hệ thống dùng distributed lease, cần chuyển quyền theo control plane và fencing tại commit boundary; copy thư mục không chuyển quyền sở hữu lease.

## 27. Encryption keys và secrets

File có thể được mã hóa bằng key gắn với host, user profile, TPM, keystore hoặc secret manager. Copy ciphertext sang target không bảo đảm target giải mã được.

Trước cutover:

- Xác định key ID và algorithm.
- Xác minh key có mặt trong target trust domain.
- Kiểm tra quyền service account đọc key.
- Kiểm thử decrypt/verify trên staging.
- Giữ secret ngoài thư mục dữ liệu nếu thiết kế yêu cầu.
- Không ghi key hoặc plaintext nhạy cảm vào manifest/log.

Không rotate key đồng thời với di chuyển trừ khi đã có kế hoạch riêng. Nếu phải rotate, ghi rõ bước decrypt/re-encrypt và giữ khả năng rollback.

## 28. Online migration: snapshot cộng log tail

Online migration cần protocol có thể xác định điểm bắt đầu và kết thúc:

1. Tạo snapshot nhất quán tại sequence S.
2. Copy snapshot sang target staging.
3. Trong lúc copy, source tiếp tục ghi và lưu WAL/change log.
4. Theo dõi log từ S+1 đến sequence hiện tại.
5. Chuẩn bị target và kiểm tra snapshot.
6. Tạm dừng request ghi, fence writer nguồn.
7. Ghi final sequence F.
8. Truyền và replay đầy đủ log S+1..F.
9. Xác minh target applied sequence = F.
10. Chuyển routing và mở writer target với epoch mới.

Nếu WAL bị thiếu segment hoặc sequence không liên tục, không cutover. Quay lại snapshot khác hoặc dùng offline migration.

## 29. Không dual-write tùy tiện

Cho source và target cùng nhận ghi có thể gây:

- Record chỉ xuất hiện ở một bên.
- Sequence diverge.
- Hai bên cấp ID khác nhau.
- Transaction commit ở một bên nhưng timeout ở bên kia.
- Retry tạo duplicate.

Dual-write chỉ phù hợp khi có replication protocol, conflict resolution, idempotency và consistency model đã được thiết kế. Trong migration thông thường, chọn một writer authoritative tại mọi thời điểm.

## 30. Cutover và fencing

Cutover là chuyển quyền sở hữu ghi:

1. Đóng writer gate trên source.
2. Xác minh source không còn writer.
3. Hoàn tất log tail đến final sequence.
4. Xác minh target manifest, checksum và invariant.
5. Cấp fencing token/epoch mới cho target.
6. Cập nhật cấu hình/routing để client dùng target.
7. Khởi động target ở read-only trước.
8. Chạy smoke test đọc và dependency.
9. Mở writer canary.
10. Theo dõi commit, force, WAL và read-back.
11. Mở dần traffic ghi khi canary đạt.

Không mở source trở lại nếu target đã nhận ghi mà chưa đồng bộ ngược các thay đổi mới.

## 31. Java: kiểm tra target trước khi start

Một bước preflight có thể xác minh:

    static void verifyTarget(Path root) throws IOException {
        Path normalized = root.toAbsolutePath().normalize();
        if (!Files.isDirectory(
                normalized, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Target root không hợp lệ");
        }

        FileStore store = Files.getFileStore(normalized);
        if (store.getUsableSpace() < REQUIRED_FREE_BYTES) {
            throw new IOException("Target không đủ dung lượng");
        }

        if (!Files.isReadable(normalized)
                || !Files.isWritable(normalized)) {
            throw new IOException("Service account thiếu quyền");
        }
    }

Đây chỉ là preflight. isWritable không bảo đảm thao tác ghi tiếp theo thành công; cần test create/write/force/delete trên một probe file trong staging bằng đúng account và vẫn xử lý IOException khi chạy thật.

## 32. Kiểm tra format và invariant trên target

Sau khi copy:

- Đọc header/version bằng đúng application codec.
- Validate toàn bộ record framing và checksum.
- Đối chiếu record count và sequence.
- Kiểm tra CURRENT/manifest trỏ đúng generation.
- Xác minh checkpoint và WAL chain.
- Kiểm tra index và reference.
- Kiểm tra schema và business invariant.
- Đọc thử các record quan trọng.

Không coi việc process khởi động hoặc list file thành công là validation đầy đủ. Chạy validator trên target staging trước cutover.

## 33. Rollback trước khi target nhận ghi

Nếu target chưa nhận bất kỳ commit nào:

1. Đóng target writer gate.
2. Giữ target staging để điều tra.
3. Chuyển routing về source.
4. Xác minh source vẫn ở final sequence và không có writer mới.
5. Mở source theo epoch hợp lệ.
6. Ghi lại lý do rollback và evidence.

Vì source chưa thay đổi sau snapshot/final fence, rollback thường đơn giản hơn. Tuy vậy vẫn cần xác minh lock, mount và quyền source trước khi mở lại.

## 34. Rollback sau khi target đã nhận ghi

Sau khi target commit dữ liệu mới, source đã cũ. Không được chỉ đổi routing về source vì sẽ mất các commit sau cutover.

Các lựa chọn:

- Forward fix trên target.
- Replicate/replay log từ target ngược về source.
- Tạo snapshot target mới và restore sang một máy khác.
- Chấp nhận mất dữ liệu theo quyết định nghiệp vụ có ghi nhận RPO.

Mọi rollback sau write phải có reconciliation và recovery point được phê duyệt. Không chạy hai bên song song rồi hợp nhất file thủ công.

## 35. Giữ source read-only sau cutover

Giữ source ở trạng thái fenced/read-only trong thời gian quan sát:

- Không chạy cleanup hoặc compaction trên source.
- Không cho client tự fallback sang source.
- Giữ manifest, inventory và digest của snapshot di chuyển.
- Theo dõi source có bị process cũ truy cập ghi hay không.
- Chỉ retire source sau khi backup mới và restore test target đạt.

Source là rollback evidence, không phải replica active nếu chưa có replication protocol.

## 36. Kiểm thử migration rehearsal

Trước lần chuyển thật, chạy rehearsal với dữ liệu có kích thước và cấu trúc gần production:

- Đo thời gian inventory, copy, digest và validation.
- Kiểm tra path collision và permission.
- Test source/target filesystem capability.
- Inject lỗi network giữa copy.
- Inject disk full ở target staging.
- Dừng process tại các điểm cutover.
- Test WAL tail gap và replay retry.
- Test rollback trước và sau target write.

Ghi thời gian thực tế, dung lượng và lỗi. Rehearsal phải bao gồm restore/cutover, không chỉ đo tốc độ copy.

## 37. Failure handling trong lúc truyền

| Sự cố | Hành vi |
| --- | --- |
| Network disconnect | Giữ staging chưa commit, resume theo manifest/chunk nếu hỗ trợ |
| Target disk full | Dừng copy, không publish; xử lý capacity rồi retry |
| Digest mismatch | Đánh dấu file lỗi, copy lại từ snapshot ổn định |
| Source thay đổi | Hủy inventory/copy đó; tạo snapshot mới |
| Permission denied | Sửa ACL theo policy; không mở quyền rộng |
| Path collision | Dừng và xử lý mapping rõ ràng |
| Missing WAL segment | Không cutover; lấy lại log hoặc snapshot mới |
| Target validation fail | Giữ source authoritative và điều tra target |

Không đổi trạng thái migration thành COMPLETE khi chỉ một phần file đã copy.

## 38. Trạng thái migration và idempotency

Quản lý state tường minh:

    PLANNED
      -> PREFLIGHT_PASSED
      -> SOURCE_FROZEN
      -> SNAPSHOT_READY
      -> COPYING
      -> COPIED
      -> VERIFIED
      -> CUTOVER_READY
      -> TARGET_ACTIVE
      -> COMPLETED

Mỗi transition ghi migration ID, actor, timestamp, snapshot ID và evidence. Retry phải dùng cùng migration ID và xác minh file đã copy thay vì ghi đè dữ liệu active không rõ nguồn.

Không chuyển ngược state bằng cách xóa manifest. Tạo attempt mới hoặc trạng thái FAILED/ABORTED theo protocol.

## 39. Giám sát sau migration

Trong cửa sổ quan sát, theo dõi:

- Read/write success và latency.
- Force/close errors.
- Lock wait và fencing rejection.
- WAL growth và archive lag.
- Free space, inode và quota.
- Checksum/integrity alerts.
- Record count, sequence và business reconciliation.
- Backup age và restore readiness.
- CPU, memory và I/O throughput.
- Error rate theo client/host.

So sánh với baseline trước migration. Một target có thể hoạt động nhưng chậm do filesystem, cache hoặc network khác; cần quan sát đủ tải thật trước khi retire source.

## 40. Runbook migration offline

1. Tạo migration ID và phê duyệt cửa sổ.
2. Kiểm tra compatibility matrix và target capacity.
3. Xác minh backup và restore rehearsal.
4. Chuẩn bị target staging, account, key và monitoring.
5. Chuyển source sang maintenance/read-only.
6. Dừng mọi writer và job nền.
7. Force/close handles và xác định final sequence.
8. Tạo consistent snapshot và inventory.
9. Copy theo relative path vào target staging.
10. Tính/so digest, size, entry type và attributes.
11. Validate format, manifest, WAL và business invariants.
12. Cấp epoch mới và thực hiện cutover.
13. Khởi động target read-only, chạy smoke test.
14. Mở canary write, theo dõi và mở dần traffic.
15. Giữ source fenced và hoàn thiện audit.

Nếu bất kỳ validation bắt buộc nào thất bại, dừng ở staging và giữ source authoritative.

## 41. Checklist trước khi hoàn tất

- [ ] Store ID và source/target identity được xác minh.
- [ ] Application/JDK/format compatibility đạt.
- [ ] Filesystem capability và path semantics đã kiểm tra.
- [ ] Target đủ capacity, quota và inode.
- [ ] Backup độc lập và restore rehearsal đạt.
- [ ] Mọi writer source đã dừng/fence.
- [ ] Snapshot có generation và sequence rõ.
- [ ] Inventory bao gồm file, directory, link và attributes.
- [ ] Copy byte-preserving vào staging.
- [ ] Digest và size source/target khớp.
- [ ] Manifest và WAL/checkpoint chain hợp lệ.
- [ ] ACL/owner/service account target đã kiểm tra.
- [ ] Encryption keys và dependency sẵn sàng.
- [ ] Target validator và business invariant đạt.
- [ ] Fencing token mới và writer gate hoạt động.
- [ ] Canary write/read-back/force đạt.
- [ ] Rollback trước/sau target write đã được định nghĩa.
- [ ] Source được giữ read-only trong cửa sổ quan sát.
- [ ] Monitoring, backup và incident record đã cập nhật.

Di chuyển thư mục dữ liệu giữa máy là một migration của trạng thái lưu trữ, không chỉ là thao tác copy file. Hãy xác định snapshot nhất quán, kiểm tra tương thích môi trường, truyền byte theo inventory, xác minh digest và invariant trên staging, rồi chuyển quyền ghi bằng fencing và canary. Giữ source read-only cho đến khi target ổn định; nếu target đã nhận commit, mọi rollback phải đồng bộ hoặc đối soát các thay đổi mới thay vì quay về source cũ một cách mù quáng.
