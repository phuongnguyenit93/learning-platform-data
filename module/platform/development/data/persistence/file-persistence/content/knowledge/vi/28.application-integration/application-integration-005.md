# Nạp trạng thái cần thiết trước khi sẵn sàng phục vụ

Ứng dụng dùng lưu trữ bền vững bằng tệp không thể nhận request ngay khi process vừa khởi động. Trước khi phục vụ, nó cần xác định đúng thư mục dữ liệu, kiểm tra format và manifest, nạp snapshot, replay phần journal đã commit, xác minh index bắt buộc và thiết lập các khóa điều phối. Nếu bỏ qua các bước này, request đầu tiên có thể đọc cache rỗng, nhìn thấy state chưa phục hồi hoặc ghi đè dữ liệu cũ bằng trạng thái mặc định.

Khởi động ứng dụng vì vậy phải có một lifecycle rõ ràng: **INITIALIZING**, **RECOVERING**, **VERIFYING**, rồi mới **READY**. Readiness là cam kết rằng những thao tác mà service công bố có thể thực hiện trên trạng thái đã được xác minh. Nếu storage không thể đọc hoặc commit state không thể xác định, service phải giữ trạng thái not-ready hoặc degraded theo contract; không được tự tạo một store rỗng để che lỗi.

Bài học này trình bày cách tích hợp file persistence vào vòng đời ứng dụng Java: cấu hình và layout, ownership lock, xác minh CURRENT/manifest, nạp snapshot, replay committed journal, dựng index, kiểm tra migration compatibility, readiness gate, phối hợp nhiều instance và shutdown có trật tự.

## 1. Vì sao phải nạp state trước khi nhận request?

Giả sử ứng dụng lưu số dư tài khoản trong snapshot và journal:

~~~text
snapshot:
  account-A = 500
  lastCommittedSequence = 120

journal:
  sequence 121: debit 40
  sequence 122: credit 10
  sequence 123: debit 20
~~~

State cần phục vụ sau recovery là 450. Nếu HTTP server bắt đầu nhận request trước khi replay xong, một request đọc account-A có thể nhận 500; một request khác sau recovery nhận 450. Một lệnh ghi mới có thể còn nguy hiểm hơn nếu nó dùng sequence 121 trong lúc journal cũ đã chứa sequence đó.

Startup phải tạo một điểm chuyển trạng thái duy nhất từ “đang nạp” sang “đã sẵn sàng”. Các component phụ thuộc storage không được tự phục vụ dữ liệu trước điểm này.

## 2. Lifecycle tổng thể

Một startup flow điển hình:

~~~text
PROCESS START
     |
     v
LOAD CONFIGURATION
     |
     v
VALIDATE PATH, VOLUME AND FORMAT POLICY
     |
     v
ACQUIRE STORAGE OWNERSHIP / RECOVERY LOCK
     |
     v
READ CURRENT AND VERIFY MANIFEST
     |
     v
LOAD SNAPSHOT
     |
     v
REPLAY COMMITTED JOURNAL
     |
     v
REBUILD REQUIRED INDEXES
     |
     v
VERIFY STATE AND DURABILITY METADATA
     |
     v
PUBLISH RECOVERED CHECKPOINT IF NEEDED
     |
     v
REGISTER COMPONENTS AND OPEN REQUEST GATE
     |
     v
READY
~~~

Các bước phải chạy theo thứ tự phụ thuộc. Ví dụ, index không thể được dựng chính xác trước khi biết generation và watermark của state; request gate không thể mở trước khi các thao tác đọc/ghi cần thiết đã được khôi phục.

## 3. Phân biệt process sống và service sẵn sàng

Health state nên tách ít nhất:

| State | Ý nghĩa | Nhận request nghiệp vụ? |
|---|---|---|
| INITIALIZING | Đang đọc cấu hình và tạo component | Không |
| RECOVERING | Đang nạp snapshot và replay log | Không |
| VERIFYING | Đang kiểm tra index, manifest và invariant | Không |
| READY | Đã thỏa contract phục vụ | Có |
| DEGRADED | Chỉ một tập thao tác được phép hoạt động | Theo policy |
| FAILED | Không thể phục vụ an toàn | Không |
| STOPPING | Đang drain và đóng tài nguyên | Không nhận request mới |

Liveness chỉ cho biết process còn hoạt động. Readiness cho biết service có thể nhận traffic. Một process có thể liveness thành công trong khi storage đang recovery; load balancer không nên gửi request nghiệp vụ vào process đó.

## 4. Cấu hình storage phải được xác minh trước

Trước khi mở file:

- Xác định data root từ cấu hình rõ ràng.
- Xác định path là absolute hay được resolve theo working directory.
- Xác minh thư mục nằm trên volume dự kiến.
- Xác minh mount point đã được gắn.
- Xác minh service account có quyền cần thiết.
- Xác minh dung lượng và quota đủ cho recovery/checkpoint.
- Xác minh format version mà binary hiện tại hỗ trợ.
- Xác minh encryption key hoặc credential cần thiết đã sẵn sàng.

Không mặc định tạo thư mục dữ liệu nếu path không tồn tại. Trong một số deployment, thư mục không tồn tại có nghĩa volume chưa được mount; tự tạo thư mục tại mount point có thể khiến ứng dụng ghi nhầm lên filesystem gốc.

Nếu hệ thống hỗ trợ bootstrap store mới, phải phân biệt rõ **CREATE_NEW_STORE** với **OPEN_EXISTING_STORE**. Chỉ chế độ tạo mới mới được khởi tạo manifest ban đầu, và chỉ khi có cấu hình/ủy quyền rõ ràng.

## 5. Không nhầm store mới với store không đọc được

Các trường hợp sau phải được phân biệt:

| Quan sát | Diễn giải | Hành động |
|---|---|---|
| Data root tồn tại, CURRENT hợp lệ | Store có thể mở | Tiếp tục verify |
| Data root tồn tại, CURRENT thiếu | Có thể store chưa init hoặc metadata bị mất | Dừng và xác minh mode/catalog |
| Data root không tồn tại | Sai cấu hình hoặc volume chưa mount | Not-ready; không tự tạo mặc định |
| CURRENT tồn tại nhưng manifest thiếu | Metadata không nhất quán | Integrity/recovery failure |
| Manifest hợp lệ nhưng segment thiếu | Store không đầy đủ | Dừng phục vụ hoặc restore |
| Store format mới hơn binary | Binary không tương thích | Từ chối mở để tránh ghi phá hủy |

Không xử lý mọi lỗi open bằng cách tạo snapshot rỗng. Một thao tác repair tự động không được xóa bằng chứng hoặc thay đổi commit point trước khi xác định nguồn dữ liệu.

## 6. Ownership lock khi có nhiều process

Nếu kiến trúc chỉ cho phép một process sở hữu store để ghi, process phải lấy stable lock trước khi recovery hoặc mở writer:

~~~text
Process A                  Process B
---------                  ---------
open storage.lock
acquire exclusive lock
                           open storage.lock
                           wait or fail fast
recover and serve
hold ownership lock
                           cannot become writer
~~~

Lock file phải có đường dẫn ổn định và không được thay thế/xóa khi process có thể đang giữ lock. Nếu xóa rồi tạo lại lock file, hai process có thể khóa hai file object khác nhau và cùng nghĩ mình sở hữu store.

Java FileLock là cơ chế phối hợp giữa các process tuân thủ cùng protocol; semantics phụ thuộc filesystem/provider và thường mang tính advisory. Trong cùng JVM, overlapping lock có thể ném OverlappingFileLockException; cần local mutex để phối hợp các thread.

Nếu hệ thống hỗ trợ nhiều writer hoặc nhiều instance đọc/ghi đồng thời, cần protocol phân tán/liên tiến trình được thiết kế riêng. Một startup lock ngắn không đủ bảo vệ writer đang hoạt động.

## 7. Recovery lock và ownership lock khác nhau

Hai mục đích có thể dùng cùng lock trong kiến trúc single-writer, nhưng cần phân biệt:

- Recovery lock ngăn hai process cùng replay/publish checkpoint trong giai đoạn phục hồi.
- Ownership lock ngăn process khác trở thành writer trong suốt thời gian process hiện tại sở hữu store.

Với single-writer, giữ exclusive ownership lock từ trước recovery tới shutdown là cách đơn giản để ngăn hai writer. Với multi-process reader/writer, cần reader lease, writer fencing và commit protocol; không thể chỉ giữ lock trong vài giây lúc startup rồi cho rằng mọi race đã được giải quyết.

## 8. Xác minh CURRENT và manifest

CURRENT là commit pointer của generation hiện hành. Startup nên:

1. Đọc CURRENT theo format có version và checksum.
2. Validate tên generation và chặn path traversal.
3. Mở manifest được trỏ tới.
4. Xác minh digest của manifest.
5. Kiểm tra schema/version.
6. Kiểm tra các artifact bắt buộc có tồn tại và đúng kích thước.
7. Kiểm tra checksum hoặc integrity metadata theo startup policy.
8. Xác nhận generation và watermark nhất quán.

Nếu CURRENT trỏ tới candidate chưa hoàn tất, không được nạp nó như generation đã commit. Nếu CURRENT hỏng, chỉ dùng recovery/fallback policy đã định nghĩa; không chọn “file mới nhất theo timestamp” một cách tùy tiện.

## 9. Kiểm tra manifest trước khi mở payload

Manifest nên xác định:

- Generation ID.
- Parent/base generation nếu có.
- Snapshot file hoặc segment inventory.
- Index tương ứng.
- Last committed sequence/watermark.
- Format version và schema version.
- Checksum và kích thước.
- Encryption/compression metadata.

Mọi path trong manifest phải là path tương đối thuộc storage root, có quy tắc đặt tên và giới hạn kích thước. Không resolve path tùy ý từ metadata chưa xác minh.

Nếu một artifact không tồn tại hoặc checksum sai, startup phải phân loại integrity failure và giữ nguyên dữ liệu để điều tra. Không tự bỏ artifact khỏi manifest rồi tiếp tục với state thiếu.

## 10. Nạp snapshot vào memory

Snapshot có thể được nạp vào:

- Map/cache phục vụ lookup.
- Index trong memory.
- State machine hoặc aggregate cache.
- Metadata về generation, sequence và dedup.

Quá trình nạp nên xây state candidate riêng. Chỉ thay state đang được service tham chiếu sau khi toàn bộ snapshot và metadata đã xác minh.

Ví dụ:

~~~text
current in-memory state
        |
        | service chưa READY
        v
load snapshot into candidate
        |
        v
validate records and indexes
        |
        v
replay committed journal
        |
        v
verify invariants
        |
        v
publish candidate state to application
~~~

Không cập nhật cache đang được request sử dụng từng phần trong lúc startup. Nếu service cần phục vụ read-only sớm, đó phải là một chế độ có contract riêng và snapshot được xác minh trước khi mở read gate.

## 11. Replay journal sau watermark

Snapshot thường ghi lastCommittedSequence. Recovery chỉ replay record committed sau watermark đó:

~~~text
snapshot watermark = 120

journal:
  118 committed  -> already covered
  119 committed  -> already covered
  120 committed  -> already covered
  121 committed  -> replay
  122 committed  -> replay
  123 incomplete -> do not apply
~~~

Parser phải kiểm tra framing, length, checksum, transaction ID và commit marker. Tail chưa hoàn chỉnh chỉ được bỏ nếu format/protocol xác định nó chưa commit. Corruption ở giữa vùng đã commit phải làm startup dừng hoặc chuyển degraded theo policy.

Replay phải xác định và idempotent. Operation ID, sequence và dedup metadata giúp tránh áp dụng lặp khi checkpoint cũ được nạp lại sau crash.

## 12. Checkpoint state và dedup metadata phải cùng generation

Nếu snapshot đã bao gồm sequence 120 nhưng dedup index chỉ bao gồm sequence 115, caller retry operation 118 có thể khiến thay đổi bị áp dụng lại. Nếu dedup index đi trước snapshot, một operation chưa phản ánh vào state có thể bị bỏ qua.

Manifest checkpoint phải xác nhận state, watermark và dedup metadata thuộc cùng generation và cùng commit boundary. Khi recovery tạo checkpoint mới, ghi tất cả artifact vào staging, force và verify, rồi công bố bằng một manifest/CURRENT commit point.

## 13. Dựng lại index trước readiness

Index có thể là:

- Bắt buộc để phục vụ request theo contract.
- Có thể tái tạo từ snapshot/segment.
- Dẫn xuất và chỉ dùng để tối ưu.

Nếu request cần index để trả kết quả đúng hoặc đạt latency contract, index phải sẵn sàng trước khi readiness thành công. Nếu index có thể rebuild lazy mà không ảnh hưởng correctness, service có thể READY theo một mode được định nghĩa rõ, nhưng phải giới hạn request và theo dõi rebuild progress.

Index rebuild nên tạo file mới trong staging, gắn với generation/watermark, verify checksum và publish sau khi hoàn tất. Không ghi đè index hiện hành từng phần.

## 14. Schema và format compatibility

Startup cần xác minh binary có thể đọc và ghi format hiện tại:

| Tình huống | Hành động |
|---|---|
| Format cũ được hỗ trợ đọc/ghi | Mở bình thường |
| Format cũ chỉ hỗ trợ read-only | Có thể mở read-only nếu contract cho phép |
| Cần migration có thể rollback | Chạy theo migration protocol và backup |
| Format mới hơn binary | Từ chối mở |
| Manifest version không hỗ trợ | Not-ready, yêu cầu binary phù hợp |
| Index version cũ nhưng rebuildable | Rebuild candidate index |

Không tự động downgrade format khi binary cũ khởi động. Downgrade có thể làm mất field hoặc metadata mà binary mới cần.

## 15. Migration trong startup

Migration có thể kéo dài và thay đổi nhiều file. Không nên trộn migration lớn vào constructor hoặc lifecycle callback mà không có trạng thái quan sát được.

Một migration an toàn thường:

1. Kiểm tra source version và target version.
2. Kiểm tra backup/rollback prerequisites.
3. Ghi migration intent và transaction ID.
4. Tạo generation mới ở staging.
5. Chuyển đổi dữ liệu theo batch có checkpoint.
6. Verify record count, checksum và invariant.
7. Publish manifest mới.
8. Giữ generation cũ trong rollback window.
9. Mới cho phép ứng dụng phục vụ theo schema mới.

Trong rolling deployment, binary cũ và mới có thể cùng chạy. Dùng expand-contract: mở rộng schema tương thích trước, deploy reader/writer tương thích, backfill, rồi mới loại bỏ field cũ trong một release sau.

## 16. Không chạy migration đồng thời ở mọi replica

Nếu nhiều instance cùng khởi động, mỗi instance có thể cố chạy migration. Cần một trong các cơ chế:

- Một migration leader được bầu và có fencing token.
- Stable interprocess lock trên volume dùng chung, nếu filesystem bảo đảm semantics cần thiết.
- Một job migration riêng hoàn tất trước khi triển khai application replicas.
- Coordinator trung tâm lưu migration state.

Instance không sở hữu migration lock phải chờ, hoặc chỉ được mở read-only khi protocol cho phép. Không để hai instance cùng publish CURRENT từ hai candidate dựa trên cùng base generation.

## 17. Java: bootstrap giữ ownership lock

Ví dụ dưới đây minh họa kiến trúc single-writer: process lấy exclusive lock trước khi kiểm tra và phục hồi store, sau đó giữ lock trong suốt thời gian service hoạt động. Các bước storage cụ thể được truyền qua BootstrapWork để tách lifecycle khỏi parser/format implementation.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class StorageBootstrap implements AutoCloseable {
    private final FileChannel lockChannel;
    private final FileLock ownershipLock;

    private StorageBootstrap(
            FileChannel lockChannel, FileLock ownershipLock) {
        this.lockChannel = lockChannel;
        this.ownershipLock = ownershipLock;
    }

    static StorageBootstrap start(
            Path configuredRoot,
            BootstrapWork work) throws IOException {

        Path root = configuredRoot.toAbsolutePath().normalize();
        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Data root không tồn tại hoặc không phải thư mục");
        }

        Path lockPath = root.resolve("storage.lock");
        FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
        FileLock lock = null;

        try {
            lock = channel.lock();
            work.verifyLayoutAndConfiguration(root);
            work.verifyCurrentAndManifest(root);
            work.loadSnapshot(root);
            work.replayCommittedJournal(root);
            work.rebuildRequiredIndexes(root);
            work.verifyServingState(root);

            return new StorageBootstrap(channel, lock);
        } catch (IOException | RuntimeException | Error failure) {
            if (lock != null) {
                try {
                    lock.release();
                } catch (IOException releaseFailure) {
                    failure.addSuppressed(releaseFailure);
                }
            }
            try {
                channel.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    @Override
    public void close() throws IOException {
        try {
            ownershipLock.release();
        } finally {
            lockChannel.close();
        }
    }

    interface BootstrapWork {
        void verifyLayoutAndConfiguration(Path root) throws IOException;
        void verifyCurrentAndManifest(Path root) throws IOException;
        void loadSnapshot(Path root) throws IOException;
        void replayCommittedJournal(Path root) throws IOException;
        void rebuildRequiredIndexes(Path root) throws IOException;
        void verifyServingState(Path root) throws IOException;
    }
}
~~~

Đây là skeleton lifecycle cho single-writer store. BootstrapWork phải thực hiện các kiểm tra thật và nạp state vào candidate; ví dụ không tự cung cấp parser, checksum hay transaction implementation. Nếu start ném exception, caller không được mở readiness. Khi thành công, giữ StorageBootstrap làm tài nguyên sống của application context và đóng nó trong shutdown.

Không xóa hoặc replace storage.lock. FileLock không bảo vệ trước process không tuân thủ protocol và cần được kiểm thử trên filesystem triển khai. Với multi-writer hoặc network filesystem không bảo đảm lock, dùng coordinator/fencing protocol phù hợp thay vì sao chép nguyên mẫu này.

## 18. Java: readiness gate

Readiness nên được mở sau khi bootstrap thành công:

~~~java
enum ServiceState {
    INITIALIZING,
    RECOVERING,
    VERIFYING,
    READY,
    DEGRADED,
    FAILED,
    STOPPING
}

final class ReadinessGate {
    private volatile ServiceState state =
            ServiceState.INITIALIZING;

    ServiceState state() {
        return state;
    }

    boolean isReady() {
        return state == ServiceState.READY;
    }

    void markRecovering() {
        state = ServiceState.RECOVERING;
    }

    void markVerifying() {
        state = ServiceState.VERIFYING;
    }

    void markReady() {
        state = ServiceState.READY;
    }

    void markFailed() {
        state = ServiceState.FAILED;
    }

    void markStopping() {
        state = ServiceState.STOPPING;
    }
}
~~~

HTTP middleware, message consumer hoặc scheduler phải kiểm tra readiness trước khi xử lý công việc nghiệp vụ. Chỉ đổi một biến state không đủ nếu các đường vào khác như background job vẫn chạy sớm; tất cả ingress phải dùng cùng lifecycle gate.

## 19. Khởi động theo dependency graph

Một application có thể có dependency:

~~~text
Configuration
     |
     v
Storage bootstrap and recovery
     |
     +------> Snapshot/state repository
     |                 |
     |                 v
     |             Domain services
     |
     +------> Required indexes
                       |
                       v
                Query services
                       |
                       v
             HTTP / RPC / consumers
                       |
                       v
                   READY
~~~

Repository và service có thể được tạo trước, nhưng không được xử lý request trước khi dependency state đã được nạp. Tách object construction khỏi activation giúp tránh constructor có I/O khó kiểm soát.

## 20. Tránh I/O phục hồi ẩn trong constructor

Constructor nên:

- Validate tham số cục bộ.
- Gán dependency.
- Tạo object ở trạng thái chưa active.

Lifecycle method riêng nên:

- Mở channel và lock.
- Đọc CURRENT.
- Verify manifest.
- Replay journal.
- Publish state vào component.
- Báo lỗi có context.

Nếu constructor ném exception giữa lúc mở nhiều file, cleanup resource có thể khó theo dõi. Một bootstrap orchestrator giúp xác định thứ tự và rollback resource đã mở.

## 21. Background jobs cũng phải chờ READY

Scheduler, compaction, backup, cleanup và message consumer có thể tự khởi chạy ngay khi bean được tạo. Chúng phải đăng ký nhưng chưa activate cho tới khi storage readiness đạt.

Ví dụ:

- Không chạy GC khi root catalog chưa được nạp.
- Không chạy compaction khi journal chưa replay.
- Không backup snapshot khi generation hiện hành chưa xác minh.
- Không consume message gây write khi writer chưa có ownership lock.
- Không rebuild index song song với recovery nếu cả hai cùng publish metadata.

Khi service chuyển từ READY sang DEGRADED/STOPPING, pause job có khả năng ghi hoặc xóa dữ liệu.

## 22. Startup có thể mất nhiều thời gian

Với store lớn, verify toàn bộ file và rebuild index có thể kéo dài. Cần:

- Expose progress và phase.
- Có timeout/alert vận hành, không dùng timeout để bỏ qua bước integrity.
- Giới hạn I/O concurrency để không làm quá tải volume.
- Checkpoint tiến độ của migration/rebuild nếu có thể resume an toàn.
- Giữ readiness false cho tới khi contract phục vụ được thỏa.
- Phân biệt startup chậm với startup bị treo.

Nếu một số chức năng có thể phục vụ từ snapshot đã xác minh trong khi index phụ đang rebuild, định nghĩa explicit partial readiness và giới hạn route/operation. Không báo READY chung nếu các API công bố vẫn có thể trả dữ liệu sai.

## 23. Degraded mode phải có contract

Ví dụ:

| Điều kiện | Có thể cho phép | Phải chặn |
|---|---|---|
| Index phụ chưa rebuild, scan fallback an toàn | Read qua scan có giới hạn | Query phụ thuộc index |
| Backup service lỗi, primary store khỏe | Request nghiệp vụ theo policy | Tác vụ backup mới |
| Volume read-only nhưng snapshot đã xác minh | Read-only API nếu contract hỗ trợ | Mọi write và migration |
| Checksum của segment committed sai | Có thể phục vụ từ replica đã verify | Đọc artifact lỗi |
| CURRENT không xác định | Không phục vụ state phụ thuộc store | Read/write nghiệp vụ |

Degraded mode cần state machine và metric rõ ràng. Không dùng boolean ready=true trong khi một phần thao tác quan trọng chưa an toàn.

## 24. Readiness khi nhiều replica cùng phục vụ

Trong cluster, mỗi replica có thể có local cache nhưng dùng chung store hoặc nhận dữ liệu qua replication. Readiness phải kiểm tra replica đã áp dụng tới watermark yêu cầu:

- Current generation/epoch.
- Last applied sequence.
- Replication lag.
- Index generation.
- Schema compatibility.
- Writer ownership hoặc lease nếu replica có quyền ghi.

Một replica đọc được snapshot cũ có thể vẫn phục vụ eventual-consistent read nếu API công bố rõ semantics. Với read-after-write hoặc strong consistency, readiness phải đòi watermark phù hợp.

## 25. Startup lock không thay thế distributed fencing

FileLock chỉ phối hợp process trên filesystem hỗ trợ semantics tương ứng. Trong môi trường nhiều node, network filesystem hoặc volume có failover, cần xác minh:

- Lock có được nhìn thấy nhất quán giữa các node?
- Lock có được giải phóng khi client chết/mất mạng?
- Hai client có thể cùng tin rằng đã lấy lock không?
- Có fencing token đơn điệu để chặn writer cũ?
- Commit pointer có compare-and-swap hoặc generation check?

Nếu không trả lời được, không dùng FileLock làm cơ chế duy nhất cho distributed single-writer. Dùng coordinator được thiết kế cho cluster hoặc giới hạn store cho một node.

## 26. Kiểm tra capacity trước recovery và migration

Recovery có thể cần ghi checkpoint mới, index rebuild hoặc temporary generation. Trước khi bắt đầu:

- Tính peak space, gồm source và candidate cùng tồn tại.
- Đọc usable space trên đúng FileStore.
- Kiểm tra quota/inode nếu nền tảng cung cấp.
- Reserve capacity cho journal và recovery metadata.
- Từ chối migration/compaction nếu không đủ headroom.

Nếu recovery chỉ cần đọc, capacity check có thể nhẹ hơn; nhưng nếu recovery cần truncate/repair hoặc ghi checkpoint thì phải có budget rõ ràng. Không xóa generation cũ để lấy chỗ trước khi candidate mới commit.

## 27. Startup thất bại thì xử lý thế nào?

Một startup failure nên ghi:

- Phase thất bại.
- Generation và manifest digest.
- Exception class/cause.
- Path/volume ID.
- Commit state.
- Recovery run ID.
- Có thể retry an toàn hay không.

Phân loại:

| Lỗi | Hành động |
|---|---|
| Cấu hình path sai | FAILED, sửa cấu hình |
| Volume chưa mount | NOT READY, chờ/khắc phục mount |
| Access denied | Kiểm tra service identity/ACL |
| Manifest checksum sai | Giữ artifact, integrity incident |
| Journal tail chưa commit bị truncate | Xử lý theo recovery protocol |
| Corruption trong committed range | Dừng phục vụ hoặc restore |
| Lock đang được process khác giữ | Chờ hoặc từ chối theo policy |
| Format mới hơn binary | Chạy binary tương thích |
| Thiếu dung lượng cho checkpoint | Dừng migration/recovery write và xử lý capacity |

Không retry vô hạn. Retry chỉ phù hợp khi lỗi được xác định transient và thao tác có thể lặp an toàn.

## 28. Không tự reset store khi startup thất bại

Một anti-pattern:

~~~java
try {
    loadStore();
} catch (IOException failure) {
    createEmptyStore();
}
~~~

Đoạn này có thể biến lỗi mount, permission hoặc corruption thành mất dữ liệu logic. Store rỗng chỉ được tạo qua một lệnh bootstrap riêng, có kiểm tra thư mục rỗng, xác nhận cấu hình và audit. Khi mở store hiện hữu thất bại, phải báo lỗi và giữ nguyên dữ liệu.

## 29. Shutdown theo thứ tự ngược dependency

Shutdown an toàn:

1. Đổi readiness sang STOPPING.
2. Ngừng nhận request và message mới.
3. Pause scheduler, compaction, backup và cleanup.
4. Drain request/write đang chạy.
5. Commit transaction đã được chấp nhận hoặc ghi trạng thái recovery cần thiết.
6. Force journal/checkpoint theo durability policy.
7. Đóng repository, channel, mapping và worker.
8. Giải phóng reader/writer lease và ownership lock.
9. Đóng application context.

Không giải phóng ownership lock trước khi writer đã dừng; process khác có thể lấy lock và phục hồi trong khi process cũ vẫn đang ghi.

## 30. Shutdown hook không phải durability protocol

Shutdown hook có thể không chạy khi process bị kill mạnh, máy mất điện hoặc runtime crash. Vì vậy:

- Mỗi transaction phải có commit protocol bền vững độc lập.
- Journal phải cho phép recovery sau process death.
- Không phụ thuộc shutdown hook để ghi commit marker cuối.
- Hook chỉ hỗ trợ drain và đóng resource khi có cơ hội.

Test crash phải kiểm tra trường hợp không chạy shutdown hook.

## 31. Kiểm thử startup lifecycle

Test nên bao gồm:

- Data root hợp lệ và CURRENT hợp lệ.
- Data root thiếu hoặc mount chưa có.
- CURRENT trỏ tới manifest thiếu.
- Manifest checksum sai.
- Snapshot có version không hỗ trợ.
- Journal có committed records sau watermark.
- Journal tail chưa commit.
- Corruption trong committed range.
- Index thiếu nhưng rebuildable.
- Index thiếu và là bắt buộc nhưng rebuild thất bại.
- Process khác đang giữ ownership lock.
- Hai instance cùng khởi động.
- Migration đang chạy dở sau crash.
- Thiếu capacity cho checkpoint.
- Access denied khi đọc hoặc ghi.
- Startup lỗi trước readiness không nhận request nghiệp vụ.
- Startup thành công mới mở request gate.
- Shutdown drain trước khi nhả lock.

## 32. Kiểm thử crash trong startup

Đặt crash point:

~~~text
after lock acquired
after CURRENT read
after manifest verification
after snapshot load
after journal replay
after index rebuild
after candidate checkpoint force
after CURRENT publish
before readiness open
~~~

Sau mỗi crash, restart process mới và xác minh:

- CURRENT vẫn trỏ generation hợp lệ.
- Candidate chưa publish không được dùng như current.
- Replay không nhân đôi operation.
- Index và state có cùng generation/watermark.
- Lock được giải phóng khi process chết.
- Readiness không mở trước khi state được xác minh.

Dùng process con để kiểm tra process death và lock release. Kill process không mô phỏng đầy đủ power loss vì OS page cache có thể tiếp tục flush; durability cần test ở tầng filesystem/block device khi yêu cầu bảo đảm mức đó.

## 33. Quan sát startup progress

Metric và event hữu ích:

| Metric/event | Ý nghĩa |
|---|---|
| storage_startup_phase | Phase hiện tại |
| storage_startup_duration | Thời gian từng phase và tổng |
| storage_lock_wait_seconds | Thời gian chờ ownership/recovery lock |
| storage_snapshot_bytes_loaded | Bytes snapshot đã nạp |
| storage_journal_records_replayed | Số record đã replay |
| storage_recovery_watermark | Sequence cuối đã phục hồi |
| storage_index_rebuild_progress | Tiến độ index |
| storage_manifest_verify_failures | Lỗi manifest |
| storage_integrity_failures | Lỗi checksum/invariant |
| storage_startup_failures_total | Số lần startup thất bại |
| application_readiness_state | INITIALIZING/RECOVERING/READY/... |

Log cần có startupRunId, instanceId, generation, phase và exception class. Không log payload hoặc key material.

## 34. Những sai lầm thường gặp

- **Mở HTTP server và nhận request ngay:** request có thể thấy state chưa phục hồi. Dùng readiness gate.
- **Nạp snapshot nhưng quên replay journal:** state bị lùi so với commit log.
- **Replay toàn bộ journal:** operation đã nằm trong checkpoint có thể bị áp dụng lại. Dùng watermark và dedup.
- **Dựng index trước khi biết generation:** index có thể trỏ sai snapshot. Bind index với generation/watermark.
- **Tạo store rỗng khi CURRENT lỗi:** có thể che giấu mất dữ liệu hoặc mount sai. Dừng startup.
- **Chạy migration ở mọi replica:** nhiều candidate có thể tranh publish. Dùng leader/lock/fencing.
- **Giữ startup lock ngắn rồi cho nhiều writer:** không bảo vệ ownership trong thời gian phục vụ. Chọn đúng single-writer hoặc multi-writer protocol.
- **Dùng constructor để mở file và recovery:** lifecycle khó điều phối và cleanup resource khó kiểm soát.
- **Để scheduler chạy trước READY:** job có thể đọc hoặc xóa state chưa được nạp.
- **Coi shutdown hook là commit:** hook có thể không chạy. Commit phải bền vững trước đó.
- **Báo READY khi index bắt buộc còn thiếu:** request có thể sai hoặc thất bại. Định nghĩa readiness theo contract.
- **Retry startup vô hạn:** có thể che giấu integrity failure. Phân loại và giới hạn retry.

## 35. Quy trình tích hợp đề xuất

Khi tích hợp file persistence vào ứng dụng Java:

1. Load và validate cấu hình storage.
2. Xác minh data root, mount, FileStore, quyền và capacity.
3. Lấy ownership/recovery lock phù hợp với topology.
4. Đọc CURRENT và xác minh manifest, format version và checksum.
5. Nạp snapshot vào candidate state.
6. Replay committed journal sau watermark, xác minh framing và dedup.
7. Rebuild index bắt buộc vào candidate artifact.
8. Verify state, index, sequence, checksum và invariant.
9. Publish checkpoint mới nếu recovery/migration tạo candidate.
10. Đăng ký repository và domain services.
11. Kích hoạt consumer/scheduler/background jobs.
12. Mở readiness gate và nhận request.
13. Khi shutdown, đóng ingress, drain writer, force và đóng resource.
14. Chỉ giải phóng ownership lock sau khi mọi writer đã dừng.

## Kết luận

Ứng dụng chỉ nên sẵn sàng phục vụ khi trạng thái cần thiết đã được nạp và xác minh. Startup cần kiểm tra cấu hình và volume, lấy ownership/recovery lock phù hợp, xác minh CURRENT/manifest, nạp snapshot, replay committed journal, dựng index bắt buộc và kiểm tra format compatibility. Readiness gate phải bao phủ HTTP, message consumer, scheduler và background jobs. Nếu startup không xác định được commit state hoặc integrity, service phải not-ready/degraded theo contract và giữ nguyên dữ liệu để điều tra; không tự reset store. Shutdown phải drain và dừng writer trước khi nhả lock. Với nhiều instance, lock, migration và readiness cần protocol phù hợp topology thay vì giả định một FileLock cục bộ giải quyết mọi coordination.
