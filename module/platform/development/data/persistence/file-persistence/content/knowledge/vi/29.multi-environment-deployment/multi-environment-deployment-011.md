# Xác minh mức độ bền trên hạ tầng triển khai thực tế

Một ứng dụng có thể vượt qua unit test trên máy phát triển nhưng vẫn mất dữ liệu khi chạy trên máy ảo, container, network filesystem hoặc cloud volume. Nguyên nhân là lời gọi ghi của Java đi qua nhiều lớp: buffer của ứng dụng, kernel, filesystem, hypervisor, controller và thiết bị lưu trữ. Mỗi lớp có cache, quy tắc đồng bộ và failure mode riêng.

Muốn tuyên bố dữ liệu bền vững, đội vận hành phải xác định rõ điều gì được bảo đảm sau từng loại sự cố, kiểm tra cấu hình storage thực tế và chạy test trên đúng loại volume cùng mount options được dùng khi triển khai. Một test chỉ chứng minh hành vi của filesystem trong môi trường test; nó không tự chứng minh semantics của production.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, durability liên quan đến FileChannel, Files, force, atomic move, journal, manifest, khóa liên tiến trình, backup và crash recovery. Bài học này giúp xây dựng durability contract, kiểm tra các lớp hạ tầng và xác minh rằng dữ liệu đã ACK vẫn tồn tại sau failure model mà hệ thống cam kết hỗ trợ.

## 1. Định nghĩa durability contract trước khi triển khai

Durability không phải một thuộc tính chung chung. Hãy viết thành cam kết có thể kiểm tra:

- Khi API trả ACK, transaction đã đạt commit point nào?
- ACK có nghĩa dữ liệu sống sót qua process crash, kernel crash hay mất điện?
- Dữ liệu có sống sót khi VM bị terminate hoặc host mất kết nối?
- Volume có replication qua node hoặc availability zone không?
- Có chấp nhận mất dữ liệu trong một khoảng thời gian do asynchronous replication không?
- Recovery cần bao lâu và có thể mất tối đa bao nhiêu dữ liệu?

Ví dụ một contract có thể nói: sau ACK, record và commit marker đã được force theo storage contract; sau process crash hoặc host reboot trên volume được hỗ trợ, recovery phải giữ mọi transaction đã ACK. Nếu volume bị mất hoàn toàn, khôi phục từ backup theo RPO/RTO đã định nghĩa.

Không ghi một câu như “dữ liệu luôn an toàn”. Hãy mô tả failure model, storage tier, cách đồng bộ và giới hạn đã kiểm chứng.

## 2. Các failure model cần phân biệt

| Failure | Điều gì dừng hoặc mất? | Điều cần xác minh |
|---|---|---|
| Application exception | Một thao tác hoặc request lỗi | Không ACK nhầm; state có thể retry/recover |
| Process kill | JVM dừng đột ngột | Dữ liệu đã commit vẫn còn sau restart |
| JVM crash | Runtime không chạy cleanup | Recovery không phụ thuộc finally/shutdown hook |
| Kernel panic | Kernel và page cache mất | Force/flush contract của filesystem và device |
| Power loss | Máy mất nguồn | Volatile cache, controller và thiết bị có bảo vệ không |
| VM termination | Guest dừng hoặc bị hủy | Durability contract của virtual disk |
| Host failure | Hypervisor hoặc physical host mất | Replication/failover của volume |
| Volume loss | Block device hoặc filesystem không còn | Backup và restore độc lập |
| Availability-zone loss | Một failure domain không truy cập được | Replica/backup ở failure domain khác |

Process kill không mô phỏng power loss. Restart VM không nhất thiết mô phỏng mất host. Snapshot volume không nhất thiết mô phỏng mất cả availability zone. Mỗi mức cần phương pháp test riêng.

## 3. Đường đi của một lần ghi

~~~text
Application ByteBuffer
        |
        v
Java FileChannel / Files
        |
        v
Kernel system call and page cache
        |
        v
Filesystem journal / writeback
        |
        v
Virtual block device / hypervisor
        |
        v
Storage controller and cache
        |
        v
Physical media or replicated storage
~~~

Một write call có thể chỉ chuyển byte vào lớp kernel hoặc cache. Việc FileChannel.write trả về thành công không tự chứng minh byte đã nằm trên media bền vững. Durability phụ thuộc cả force/flush ở ứng dụng lẫn cách các lớp dưới thực thi yêu cầu đó.

## 4. Visibility, atomicity và durability là ba điều khác nhau

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| Visibility | Reader có nhìn thấy nội dung mới không? | Byte được đọc lại qua channel |
| Atomicity | Reader thấy toàn bộ phiên bản cũ hoặc mới hay có thể thấy trạng thái trung gian? | Atomic rename |
| Durability | Thay đổi có còn sau crash hoặc mất điện không? | File data và metadata được đồng bộ theo contract |

Atomic move không tự đồng nghĩa durable. Force file không tự làm rename atomic. Một ứng dụng cần cả protocol công bố dữ liệu lẫn quy tắc đồng bộ dữ liệu và directory metadata.

## 5. FileChannel.force trong Java

FileChannel.force(metadata) yêu cầu cập nhật nội dung file được ghi ra storage device theo contract của API. Tài liệu Java chỉ đưa ra bảo đảm ghi xuống thiết bị khi file nằm trên local storage; với non-local storage, API không đưa ra cùng bảo đảm đó. Với metadata=true, implementation cũng yêu cầu đồng bộ metadata của file; metadata=false tập trung vào nội dung. Chi tiết hỗ trợ và mức bảo đảm còn phụ thuộc loại storage và provider.

Một write loop phải hoàn tất buffer trước khi force:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path file, ByteBuffer data) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        while (data.hasRemaining()) {
            int written = channel.write(data);
            if (written <= 0) {
                throw new IOException("Write không tiến triển");
            }
        }
        channel.force(true);
    }
}
~~~

Ví dụ dùng CREATE_NEW để không ghi đè file có sẵn. Trong ứng dụng thực tế, file thường được ghi theo transaction hoặc generation; chỉ force payload là chưa đủ nếu commit marker, manifest hoặc directory entry chưa được công bố theo protocol.

## 6. Giới hạn của force

Không suy luận quá mức từ việc force trả về thành công:

- Nó không đồng bộ các file khác mà ứng dụng chưa force.
- Nó không tự bảo đảm directory entry mới đã bền vững.
- Nó không tạo atomicity cho nhiều file.
- Nó không bảo đảm remote filesystem hoặc provider không hỗ trợ có cùng semantics như local disk.
- Nó không thể sửa firmware hoặc controller khai báo sai về flush completion.
- Nó không tạo replica ở failure domain khác.

Nếu ứng dụng cần bảo đảm qua mất điện, cần biết filesystem, mount, hypervisor, volume và thiết bị có thực thi flush đúng contract hay không.

## 7. Atomic move và durability của directory entry

Files.move với ATOMIC_MOVE yêu cầu provider thực hiện thao tác move nguyên tử nếu hỗ trợ. Atomic move thường chỉ khả dụng trong cùng filesystem. Nếu provider không hỗ trợ, có thể ném AtomicMoveNotSupportedException.

Atomicity mô tả cách thay đổi được quan sát; durability mô tả thay đổi có sống sót sau crash hay không. Sau khi rename, directory metadata có thể cần được đồng bộ riêng để bảo đảm tên mới tồn tại sau power loss.

Java NIO không cung cấp một API directory-fsync portable hoạt động đồng nhất trên mọi OS và provider. Một số nền tảng cho phép mở directory và force qua API đặc thù; nền tảng khác không hỗ trợ cách đó. Nếu directory durability là yêu cầu bắt buộc, dùng implementation theo platform/provider đã được kiểm chứng và ghi rõ giới hạn.

## 8. Ghi generation bất biến trước khi publish

Một cách tổ chức hữu ích là ghi file generation mới với tên duy nhất, force file, rồi publish metadata tham chiếu generation:

~~~text
1. Create temp in target filesystem
2. Write complete generation
3. Force generation file
4. Rename temp to unique immutable generation name
5. Commit manifest/pointer using tested publication protocol
6. Make directory metadata durable according to platform contract
~~~

File generation bất biến tránh việc backup hoặc reader thấy file bị sửa giữa lúc đọc. Manifest hoặc journal quyết định generation nào đã commit. Recovery có thể nhận diện generation file mồ côi nếu crash xảy ra sau rename nhưng trước commit manifest.

## 9. Ví dụ publish một file generation mới

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static Path publishUniqueGeneration(
        Path generationDirectory,
        String generationId,
        ByteBuffer payload) throws IOException {

    if (generationId == null
            || !generationId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IOException("Generation ID không hợp lệ");
    }

    // Caller phải giữ writer lock chung trong suốt kiểm tra và publish.
    Path temp = Files.createTempFile(
            generationDirectory, ".generation-", ".tmp");
    Path target = generationDirectory.resolve(generationId + ".seg");

    try {
        if (Files.exists(target)) {
            throw new IOException("Generation ID đã tồn tại");
        }
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE)) {
            while (payload.hasRemaining()) {
                int count = channel.write(payload);
                if (count <= 0) {
                    throw new IOException("Write không tiến triển");
                }
            }
            channel.force(true);
        }

        // generationId phải là duy nhất; target chưa được dùng.
        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        return target;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ chỉ publish một tên generation duy nhất và không thay thế file đã có. Kiểm tra target không tồn tại chỉ an toàn khi caller giữ writer lock mà mọi writer khác đều tuân theo; Files.exists riêng lẻ không loại bỏ race nếu thiếu coordination. Nó cần chạy trên provider hỗ trợ ATOMIC_MOVE; nếu không hỗ trợ, thao tác thất bại và caller phải xử lý theo policy. Sau khi generation xuất hiện, ứng dụng vẫn cần commit manifest theo protocol riêng. Nếu crash sau move, generation có thể còn nhưng chưa được tham chiếu; recovery phải phân loại nó, không tự coi đó là committed.

## 10. Vì sao không dùng ví dụ này để thay manifest hiện tại?

Thay thế một manifest đã tồn tại có semantics khác với publish file mới có tên duy nhất. Khi ATOMIC_MOVE được yêu cầu, hành vi nếu target tồn tại phụ thuộc provider; không nên giả định mọi filesystem đều thay thế giống nhau.

Thiết kế manifest cần một chiến lược publication được kiểm tra trên provider mục tiêu, ví dụ versioned manifest cộng một commit pointer được cập nhật theo protocol riêng. Cần test cả trường hợp target đã tồn tại, crash sau rename và directory metadata chưa được đồng bộ.

## 11. Kiểm tra filesystem và FileStore

Khi startup hoặc triển khai, ghi nhận:

- Filesystem/provider đang dùng.
- FileStore name/type nếu provider cung cấp.
- Mount point và mount options.
- Read-only hay read-write.
- Dung lượng, quota và free space.
- Atomic move có được hỗ trợ trong cùng volume không.
- File lock có hoạt động xuyên process không.
- Force/flush được storage backend hỗ trợ theo contract nào.

Files.getFileStore và FileStore.type() cung cấp thông tin mô tả hữu ích, nhưng không chứng minh durability semantics. Hai mount cùng loại filesystem vẫn có thể có mount options, cache, controller và failure domain khác nhau.

## 12. Không coi FileStore giống nhau là bằng chứng atomicity

So sánh FileStore của source và target parent là một kiểm tra sàng lọc hữu ích. Tuy vậy, nó không chứng minh provider hỗ trợ atomic move cho mọi cặp path hoặc mọi tình huống. Chỉ thao tác ATOMIC_MOVE thật trên filesystem mục tiêu mới xác nhận provider chấp nhận yêu cầu đó trong điều kiện test.

Không silently fallback sang copy/delete rồi tiếp tục tuyên bố atomic. Nếu fallback được thiết kế, phải có protocol riêng và semantics được ghi rõ.

## 13. Hạ tầng local disk

Trên máy vật lý, kiểm tra:

- Filesystem và mount options.
- Write cache của disk/controller.
- Thiết bị có power-loss protection không.
- Firmware có tuân thủ flush/FUA không.
- RAID/controller có battery-backed hoặc protected cache không.
- Filesystem journal và barrier semantics.
- Quyền và quota của service account.

Không tắt barrier hoặc thay mount options để tăng benchmark khi chưa hiểu ảnh hưởng đến durability. Kết quả benchmark nhanh hơn có thể đổi lấy rủi ro mất dữ liệu sau power loss.

## 14. Máy ảo và virtual disk

Trong VM, guest filesystem gửi flush request qua virtual block device đến hypervisor và storage backend. Cần xác minh toàn chuỗi:

- Virtual disk có persistent hay ephemeral?
- Hypervisor có truyền flush/discard semantics xuống backend không?
- Host cache dùng write-through hay write-back?
- Cache write-back có bảo vệ khi host mất nguồn không?
- Snapshot/clone có ảnh hưởng đến consistency không?
- Live migration hoặc host failover có giữ acknowledged writes không?

Không dùng kết quả test trên filesystem guest để suy ra host storage đã thực thi flush nếu chưa có tài liệu hoặc test của nền tảng.

## 15. Container và persistent volume

Container filesystem có thể là writable layer dùng copy-on-write. Dữ liệu trong layer có thể mất khi container bị thay thế. Dữ liệu bền vững nên đặt trên volume có lifecycle độc lập với container.

Khi triển khai, xác minh:

- Đúng volume được mount tại storage root.
- Mount không bị thiếu khi container start.
- Volume không vô tình ở chế độ read-only.
- UID/GID và ACL cho phép service thao tác.
- Storage class có durability và replication phù hợp.
- Pod reschedule sang node khác vẫn thấy đúng volume.
- CSI driver thực thi flush, snapshot và detach/attach theo contract.

Nếu volume không mount, ứng dụng không nên tự tạo thư mục trống cùng tên trong container layer rồi khởi động như store hợp lệ.

## 16. Kubernetes PersistentVolume và StorageClass

Các thuộc tính cần kiểm tra theo cluster và CSI driver:

- StorageClass và provisioner.
- Volume mode: filesystem hay block.
- Access mode và khả năng attach đồng thời.
- Reclaim policy.
- Topology/zone binding.
- Snapshot support và consistency semantics.
- Expansion, detach/attach và fencing.
- Encryption at rest và replication.

Access mode cho phép mount không đồng nghĩa ứng dụng có thể multi-writer an toàn. Nếu nhiều pod cùng mount volume, store vẫn cần inter-process coordination và filesystem semantics phù hợp.

## 17. Network filesystem

NFS và SMB thêm server, network, protocol cache và server-side storage vào đường đi I/O. Kiểm tra:

- Version và protocol options.
- Client cache và close-to-open consistency.
- Server export/share configuration.
- Synchronous hoặc asynchronous write behavior.
- Lock manager và lease recovery.
- Server-side stable storage contract.
- Network partition và reconnect behavior.

FileLock, atomic rename và force có thể có semantics khác local filesystem. Kiểm tra từ nhiều client/host và qua server restart. Không dùng network filesystem cho store multi-writer chỉ vì một test đơn process thành công.

## 18. Cloud block volume

Cloud block storage thường cung cấp volume gắn vào VM với durability, replication và performance tier riêng. Cần đọc contract của nhà cung cấp và kiểm tra:

- Acknowledged write được replicate ở đâu trước khi hoàn tất?
- Flush/FUA từ guest được xử lý ra sao?
- Volume gắn được vào host khác sau host failure không?
- Có giới hạn IOPS/throughput và burst credit không?
- Snapshot có crash-consistent hay application-consistent?
- Replication đồng bộ hay bất đồng bộ?
- Availability zone và regional failure có được bao phủ không?

Không suy ra độ bền từ tên dịch vụ hoặc số replica quảng cáo. Xác định chính xác tier, region, encryption, snapshot policy và SLA đang áp dụng cho volume.

## 19. Object storage không phải filesystem

Object storage thường có API PUT/GET/versioning thay vì FileChannel và POSIX rename. Nếu ứng dụng lưu backup hoặc segment lên object storage, cần adapter riêng:

- Upload hoàn tất khi provider xác nhận commit theo API.
- Multipart upload chưa complete không được coi là object hoàn chỉnh.
- Version ID và ETag không nhất thiết là checksum nội dung.
- Conditional write hoặc generation precondition bảo vệ cập nhật cạnh tranh.
- Manifest được publish sau khi mọi object dependency đã xác minh.
- Restore kiểm tra checksum nội dung độc lập.

Không giả định Files.move hoặc FileChannel.force áp dụng cho object store được mount qua một adapter nếu chưa kiểm tra contract của adapter.

## 20. Snapshot và backup của volume

Volume snapshot có thể là crash-consistent: giống trạng thái volume sau khi máy dừng đột ngột. Điều đó không đảm bảo application-consistent nếu transaction đang ở giữa nhiều file hoặc buffer chưa force.

Để tạo application-consistent snapshot:

1. Chặn hoặc điều phối writer tại transaction boundary.
2. Flush/force journal và data theo protocol.
3. Chốt manifest/generation/high-water mark.
4. Yêu cầu snapshot của volume hoặc snapshot group.
5. Xác minh snapshot đã hoàn tất.
6. Resume writer.
7. Restore snapshot vào môi trường cô lập và chạy recovery.

Nếu dữ liệu trải trên nhiều volume, cần snapshot group hoặc application protocol bảo đảm tất cả volume cùng consistency point.

## 21. Replication không thay thế backup

Replication giúp chịu lỗi node hoặc volume theo thiết kế, nhưng có thể sao chép cả lỗi logic, xóa nhầm, corruption hoặc ransomware. Backup cần có retention và failure domain riêng.

Xác minh:

- Replica acknowledgement policy.
- Replication lag.
- Failover/fencing.
- Split-brain prevention.
- Backup immutable hoặc protected.
- Restore độc lập với production credentials.
- RPO/RTO thực tế sau failover và restore.

Nếu replication bất đồng bộ, acknowledged write có thể chưa đến replica khi primary failure. Contract cần nói rõ giới hạn đó.

## 22. Durability trong môi trường nhiều instance

Khi nhiều instance cùng truy cập store:

- Tất cả phải dùng cùng storage root và format version.
- Writer protocol phải có lock hoặc coordinator.
- Lock semantics phải được kiểm tra xuyên host.
- Lease cần fencing token để ngăn owner cũ ghi tiếp.
- Recovery chỉ chạy khi đạt exclusive barrier.
- Backup pin phải tồn tại xuyên process restart.

Nếu filesystem không cung cấp coordination đủ mạnh, dùng một writer service hoặc storage engine hỗ trợ multi-node thay vì tự giả định FileLock là distributed lock.

## 23. Kiểm tra cấu hình triển khai thực tế

Mỗi deployment cần một inventory được version hóa:

| Hạng mục | Giá trị cần ghi |
|---|---|
| Environment | dev, test, staging, production |
| Runtime | OS, kernel, JVM version |
| Deployment | bare metal, VM, container, Kubernetes |
| Storage | device/volume class, provider, region/zone |
| Filesystem | type, version, mount point |
| Mount | options, read-only, cache behavior |
| Identity | UID/GID hoặc service account, ACL |
| Coordination | local lock, network lock, lease/fencing |
| Durability | force contract, replication acknowledgement |
| Backup | schedule, snapshot type, retention, restore target |

Không chỉ ghi tên môi trường. Staging phải tương đồng với production ở những thuộc tính ảnh hưởng durability; nếu khác, ghi rõ khác biệt và test bổ sung.

## 24. Ma trận test theo failure domain

| Test | Môi trường phù hợp | Bằng chứng cần thu |
|---|---|---|
| Process kill giữa write | Test volume thật hoặc tương đương | Recovery giữ ACK, bỏ tail chưa commit |
| JVM crash trước/sau force | JVM con trên target filesystem | Journal và record state sau restart |
| Kernel reboot | VM/host test chuyên dụng | Record đã force còn nguyên |
| Power loss | Lab phần cứng có kiểm soát | Acknowledged writes và filesystem consistency |
| VM terminate | Test virtual disk | Volume attach lại và recovery thành công |
| Host failure | Cluster/lab hoặc provider fault test | Failover, fencing và acknowledged data |
| Network partition | NFS/SMB/cluster test | Timeout, lock recovery, không split brain |
| Volume detach/reattach | Staging cloud environment | Store identity và data integrity |
| Snapshot restore | Isolated restore environment | Manifest, WAL replay và checksum |
| Zone failure | DR exercise theo provider | RPO/RTO và replica/backup recovery |

Không chạy power-loss, host termination hoặc volume detach trên production tùy tiện. Các test này cần môi trường cô lập, kế hoạch phục hồi và phê duyệt vận hành phù hợp.

## 25. Kiểm thử durability bằng operation log

Một harness nên ghi operation ID và kết quả:

~~~text
BEGIN tx-101
WRITE tx-101
FORCE tx-101
COMMIT tx-101
ACK tx-101
BEGIN tx-102
WRITE tx-102
CRASH
~~~

Sau restart, đọc store và so sánh:

- Mọi transaction có ACK phải tồn tại.
- Transaction chưa ACK có thể tồn tại nếu commit đã bền vững; retry phải idempotent.
- Transaction không có commit evidence không được replay.
- Sequence và index phải khớp.
- Manifest chỉ tham chiếu generation đã publish.

Không yêu cầu mọi transaction chưa ACK phải biến mất; caller có thể mất ACK sau khi commit đã thành công. API cần idempotency key để giải quyết outcome không xác định.

## 26. Đo độ bền và hiệu năng riêng biệt

Benchmark write latency không chứng minh durability. Một cấu hình cache có thể rất nhanh nhưng không flush xuống storage theo mức cần thiết.

Đo riêng:

- Write throughput khi chưa force.
- Force latency và p95/p99.
- Group commit throughput.
- Latency khi volume gần giới hạn IOPS.
- Latency khi cache/burst credits cạn.
- Error rate và timeout.
- Recovery duration sau crash.

So sánh cấu hình chỉ khi durability contract tương đương. Không bỏ force trong benchmark rồi dùng kết quả để dự đoán latency của cấu hình production có force.

## 27. Kiểm tra thiết bị và write cache

Thiết bị, controller hoặc hypervisor có thể có volatile write cache. Flush command cần được truyền và thực thi đúng. Nếu một lớp báo flush hoàn tất trước khi dữ liệu đến vùng bền vững, ứng dụng không thể khắc phục bằng cách gọi force nhiều lần.

Làm việc với vendor/platform team để xác minh:

- Write cache policy.
- Power-loss protection.
- Flush/FUA propagation.
- Controller battery/capacitor status.
- Firmware và driver version.
- Storage backend acknowledgement semantics.

Không thay đổi cache mode trong production chỉ để cải thiện benchmark khi chưa đánh giá failure behavior.

## 28. Kiểm tra dung lượng, quota và writeback pressure

Disk gần đầy hoặc quota cạn có thể khiến write, force, journal update và recovery cùng thất bại. Theo dõi:

- Free bytes và inode availability.
- Project/user quota.
- Volume capacity và expansion state.
- Writeback errors.
- IOPS/throughput throttling.
- Queue depth và latency.
- Dung lượng cần cho recovery và temporary files.

Để lại reserve space cho journal, manifest và recovery metadata. Không xóa commit evidence hoặc backup dependency chỉ để giải phóng dung lượng tức thời.

## 29. RPO, RTO và durability objective

RPO mô tả lượng dữ liệu tối đa có thể mất theo thời gian hoặc sequence. RTO mô tả thời gian mục tiêu để khôi phục dịch vụ.

Durability contract cho local volume có thể bảo vệ acknowledged writes trước process/host restart nhưng không bảo vệ volume loss. Khi đó backup/replication quyết định RPO và RTO cho failure domain lớn hơn.

Đo RPO từ backup/replica gần nhất đã xác minh, không phải lần backup vừa bắt đầu. Đo RTO bằng restore drill với kích thước dữ liệu, network và compute gần production.

## 30. Những tín hiệu cần giám sát

- Force latency và force failure.
- Write/flush error rate.
- Filesystem read-only remount.
- Volume detach/attach event.
- IOPS, throughput, queue depth và throttling.
- Free space, inode và quota.
- Replication lag và replica health.
- Snapshot/backup completion và verification.
- Recovery duration và corruption/quarantine count.
- Store generation, sequence và manifest consistency.

Kết hợp application metrics với OS, hypervisor, CSI driver, storage provider và network telemetry. Một dashboard Java đơn lẻ không nhìn thấy toàn bộ storage stack.

## 31. Quy trình xác minh một môi trường mới

1. Ghi inventory OS, JVM, filesystem, volume và mount options.
2. Xác minh storage root thực sự trỏ vào persistent volume dự kiến.
3. Chạy probe read/write và force trên thư mục test riêng.
4. Kiểm tra atomic move và target-exists behavior.
5. Kiểm tra FileLock từ nhiều process/host nếu dùng chung volume.
6. Chạy process crash test tại từng commit boundary.
7. Chạy VM/host/power-loss test trong lab phù hợp failure model.
8. Tạo snapshot và restore vào môi trường cô lập.
9. Verify record, checksum, sequence, index và manifest.
10. Đo RPO/RTO, throughput và tail latency.
11. Lưu bằng chứng cùng cấu hình chính xác của môi trường.
12. Chỉ đưa environment vào production khi contract được chấp nhận.

## 32. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Coi write trả về là durable | ACK trước khi dữ liệu được đồng bộ | Force theo commit protocol |
| Coi atomic move là durable | Rename có thể mất sau crash | Đồng bộ file và directory metadata theo platform |
| Coi force là bảo đảm mọi storage | Remote/provider có thể có semantics khác | Xác minh contract của provider |
| Test process kill rồi tuyên bố power-loss safe | Bỏ sót volatile cache | Power-loss test trong lab |
| Dùng container layer làm data store | Mất dữ liệu khi recreate | Persistent volume |
| Tin FileLock trên mọi network FS | Lock có thể không phối hợp như kỳ vọng | Test xuyên host và fencing |
| Coi snapshot là application-consistent | Transaction có thể dở dang | Flush/barrier và recovery-aware restore |
| Coi replication là backup | Lỗi/xóa nhầm bị replicate | Backup độc lập và immutable |
| So sánh hai môi trường chỉ theo filesystem name | Mount/cache/provider khác nhau | Ghi đầy đủ deployment inventory |
| Bỏ qua force trong benchmark | Đánh giá thấp latency production | Benchmark cùng durability contract |

## 33. Checklist chấp nhận triển khai

- [ ] Durability contract định nghĩa rõ failure model và ACK boundary.
- [ ] FileChannel write loop xử lý partial write.
- [ ] force được gọi theo transaction protocol.
- [ ] Atomicity và durability được đánh giá riêng.
- [ ] Directory metadata durability có giải pháp theo platform.
- [ ] Filesystem/provider/mount options được ghi nhận.
- [ ] VM/hypervisor flush behavior được xác minh.
- [ ] Container dùng persistent volume đúng lifecycle.
- [ ] Network filesystem lock/rename/force được test xuyên host.
- [ ] Cloud volume tier và replication acknowledgement được xác minh.
- [ ] Object storage dùng adapter và commit semantics riêng.
- [ ] Backup/snapshot được kiểm tra bằng restore drill.
- [ ] Power-loss test chạy trong lab cô lập khi contract yêu cầu.
- [ ] Mọi ACK transaction còn tồn tại sau failure test tương ứng.
- [ ] RPO/RTO và evidence được lưu theo từng environment.

## 34. Tự kiểm tra

1. Vì sao process crash test không chứng minh power-loss durability?
2. FileChannel.force(true) bảo đảm điều gì và không bảo đảm điều gì?
3. Atomic move khác durability của directory entry như thế nào?
4. Vì sao Java NIO không cung cấp directory fsync portable?
5. Những thuộc tính nào cần xác minh trong VM và cloud block volume?
6. Vì sao container cần persistent volume?
7. NFS/SMB ảnh hưởng đến FileLock và force như thế nào?
8. Object storage khác filesystem ở commit semantics nào?
9. Vì sao replication không thay thế backup?
10. Cần thu thập bằng chứng gì trước khi chấp nhận một environment production?

Xác minh durability phải bắt đầu bằng failure model và cam kết ACK cụ thể. Java có thể yêu cầu ghi và force, nhưng độ bền cuối cùng còn phụ thuộc filesystem, kernel, hypervisor, controller, volume và provider. Kiểm tra atomicity, file durability, directory metadata và replication như những thuộc tính riêng; sau đó chạy fault test trên hạ tầng tương ứng và thực hiện restore drill. Chỉ khi dữ liệu đã ACK sống sót qua failure model đã cam kết, cùng với RPO/RTO được đo, mới có cơ sở chấp nhận môi trường triển khai.
