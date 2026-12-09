# Tránh nhiều bản sao ứng dụng ghi chung tệp khi chưa có giao thức phù hợp

Khi ứng dụng chỉ chạy một process, việc ghi dữ liệu vào một thư mục thường khá đơn giản. Khi triển khai nhiều replica, blue/green deployment hoặc nhiều môi trường cùng mount một vùng lưu trữ, mỗi bản sao có thể nhìn thấy cùng một file và cùng cho rằng mình có quyền cập nhật nó. Hai writer có thể cùng đọc một revision cũ, cùng tạo nội dung mới rồi lần lượt publish; kết quả cuối cùng có thể làm mất một cập nhật, trộn record hoặc khiến index và data không còn khớp nhau.

Việc đặt nhiều instance sau load balancer không tự tạo ra cơ chế phối hợp ghi. Atomic rename chỉ giúp một lần thay tên file có tính nguyên tử theo khả năng filesystem; nó không giải quyết tranh chấp giữa hai writer. FileLock có thể hữu ích trên filesystem cục bộ, nhưng không phải một giao thức distributed lock portable cho mọi NFS, SMB hoặc storage provider.

Bài học này phân tích cách triển khai file persistence trong nhiều process, nhiều host và nhiều môi trường. Mục tiêu là xác định rõ quyền sở hữu dữ liệu, chọn mô hình single-writer hoặc cơ chế phối hợp có fencing, tách storage giữa dev/staging/production, và xây quy trình rollout, backup, restore cùng kiểm thử để tránh nhiều bản sao ứng dụng ghi chung tệp ngoài ý muốn.

## 1. Phân biệt nhiều instance và nhiều môi trường

Hai khái niệm này liên quan nhưng không giống nhau:

- Nhiều instance: nhiều process hoặc container chạy cùng một ứng dụng, thường phục vụ cùng một môi trường và cùng một tập dữ liệu.
- Nhiều môi trường: development, test, staging, production hoặc các vùng triển khai độc lập có cấu hình, dữ liệu và vòng đời riêng.

Một production cluster có thể có nhiều instance cùng dùng một store. Một staging environment có thể có nhiều instance dùng một store staging riêng. Nguy hiểm xảy ra khi nhiều writer không có giao thức phối hợp, hoặc khi các môi trường vô tình trỏ vào cùng storage root.

Hãy trả lời ba câu hỏi trước khi triển khai:

1. Các instance có cần nhìn thấy cùng một trạng thái dữ liệu không?
2. Có bao nhiêu writer được phép cập nhật cùng một logical store hoặc partition?
3. Cơ chế nào bảo đảm hai writer không cùng commit một thay đổi xung đột?

Nếu chưa có câu trả lời cụ thể, không nên mount một thư mục có dữ liệu mutable vào tất cả replica rồi cho mọi replica tự ghi.

## 2. Các topology lưu trữ thường gặp

| Topology | Dữ liệu nhìn thấy | Rủi ro chính | Hướng xử lý |
|---|---|---|---|
| Mỗi instance có local disk riêng | Mỗi replica có bản sao riêng | Request sang replica khác thấy dữ liệu khác; mất dữ liệu khi thay instance | Chỉ dùng cho cache/scratch hoặc có replication protocol |
| Nhiều process cùng host, cùng local filesystem | Cùng file trên một máy | Lost update, inter-process race | Single writer hoặc lock/version protocol đã kiểm thử |
| Nhiều host cùng mount NFS/SMB | Cùng namespace qua mạng | Lock, cache, rename và durability phụ thuộc provider | Dedicated writer hoặc coordinator có fencing |
| Nhiều replica chỉ đọc | Cùng dữ liệu immutable | Cache stale hoặc generation đổi giữa lần đọc | Publish immutable generation và pin version |
| Một writer service, nhiều reader | Một chủ thể ghi | Writer là điểm cần scale/HA | Queue, partitioning và failover có fencing |
| Mỗi môi trường có store riêng | Dữ liệu tách biệt | Cấu hình nhầm hoặc copy dữ liệu không an toàn | Environment identity, quyền và pipeline rõ ràng |

Local disk riêng không phải shared storage. Nếu load balancer gửi lần đọc tiếp theo sang replica khác, ứng dụng có thể trả dữ liệu cũ hoặc không tìm thấy file vừa ghi. Sticky session chỉ thay đổi xác suất gặp vấn đề; nó không tạo durability hoặc replication.

## 3. Những invariant cần giữ khi có nhiều writer

Một thiết kế multi-instance phải bảo vệ ít nhất các invariant sau:

- Một logical commit không được áp dụng hai lần.
- Hai update dựa trên cùng revision không được âm thầm ghi đè nhau.
- Reader chỉ nhìn thấy generation đã publish hoàn chỉnh.
- Data, index, manifest và operation ledger phải cùng một recovery point.
- Một writer cũ không được tiếp tục ghi sau khi quyền sở hữu đã chuyển sang writer mới.
- Một môi trường không được ghi vào storage của môi trường khác.
- Backup và restore không được thay đổi active store ngoài cutover protocol.

Atomic file replacement chỉ bảo vệ một bước publish file. Nó không tự bảo vệ các invariant giữa nhiều file, nhiều request hoặc nhiều host.

## 4. Vì sao hai writer có thể làm mất cập nhật

Giả sử một file có revision 12 và hai instance cùng đọc nó:

~~~text
Thời điểm   Instance A              Instance B
---------   ----------------------  ----------------------
t1          đọc revision 12
t2                                  đọc revision 12
t3          tính nội dung A mới
t4                                  tính nội dung B mới
t5          ghi temp-A
t6                                  ghi temp-B
t7          rename temp-A -> data
t8                                  rename temp-B -> data

Kết quả: nội dung A bị thay thế bởi nội dung B.
         Cập nhật của A có thể đã được báo thành công.
~~~

Cả hai rename đều có thể thành công và mỗi file ở từng thời điểm đều hoàn chỉnh. Tuy vậy, logical update của A đã mất. Đây là lost update, không phải torn write.

Giải pháp phải kiểm tra revision hoặc serialize quyền ghi. Chỉ tăng độ an toàn của temp file không giải quyết được tranh chấp này.

## 5. Atomic move không phải distributed transaction

ATOMIC_MOVE, khi provider hỗ trợ, giúp thao tác move được quan sát như một thay đổi nguyên tử trong phạm vi semantics mà provider cam kết. Nó không:

- So sánh revision trước khi publish.
- Khóa một logical key giữa nhiều writer.
- Bảo đảm move atomic trên mọi filesystem.
- Tạo transaction atomic giữa data file, index và manifest.
- Ngăn writer cũ publish sau khi leader mới đã nhận quyền.
- Bảo đảm directory metadata durable sau mất điện trên mọi nền tảng.

Temp file nên nằm cùng filesystem với target để tránh cross-device move. Adapter phải kiểm tra và xử lý AtomicMoveNotSupportedException theo policy. Không âm thầm fallback sang copy rồi delete nếu contract cần atomic replacement.

## 6. Chọn mô hình single-writer khi có thể

Với file storage, single-writer thường là mô hình đơn giản và dễ kiểm chứng nhất:

~~~text
                 +------------------+
HTTP / jobs ---> | Application APIs  |
                 +--------+---------+
                          |
                          v
                 +------------------+
                 | Writer service   |
                 | serialize writes|
                 +--------+---------+
                          |
                          v
                 +------------------+
                 | Shared file store|
                 +------------------+

Read replicas ----------------------> immutable/read-only store
~~~

Nhiều application instance gửi command đến writer service hoặc durable queue. Chỉ writer sở hữu quyền publish data. Reader có thể scale độc lập nếu chỉ đọc generation đã commit.

Single-writer không có nghĩa chỉ được chạy một máy cho toàn hệ thống mãi mãi. Có thể có nhiều writer service nếu mỗi writer sở hữu một partition riêng và không ghi chồng partition của nhau. Việc chuyển owner phải có giao thức rõ ràng.

## 7. Khi nào dùng một process ghi và nhiều process đọc

Mô hình này phù hợp khi:

- File format cần một thứ tự append duy nhất.
- Index hoặc catalog được cập nhật đồng bộ với data.
- Lock provider không có distributed semantics đáng tin.
- Workload ghi không lớn đến mức một writer trở thành bottleneck.
- Reader có thể dùng snapshot hoặc immutable generation.

Writer có thể gom nhiều command, append journal, force theo batch và publish checkpoint. Reader dùng generation hoặc checkpoint đã hoàn tất; không tự mở file mutable giữa lúc writer đang thay đổi nếu format không hỗ trợ concurrent read.

Nếu cần scale write throughput, hãy partition dữ liệu hoặc chuyển sang storage engine hỗ trợ concurrent writers. Tăng số process cùng ghi một file thường chỉ tăng contention và độ khó phục hồi.

## 8. FileLock trong cùng host

Java NIO FileLock có thể dùng để phối hợp các process cùng host trên filesystem có hỗ trợ semantics phù hợp. Lock thường là advisory: process khác phải tuân thủ cùng protocol. File lock được giữ thay mặt cho toàn JVM, vì vậy hãy dùng synchronized hoặc ReentrantLock để phối hợp các thread trong cùng process. Hai vùng file lock overlap trong cùng JVM có thể làm tryLock ném OverlappingFileLockException; giữa process, tryLock có thể trả null nếu lock đang được giữ.

Ví dụ dưới đây minh họa exclusive process lock trên filesystem cục bộ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class WriterAlreadyRunningException extends Exception {
    WriterAlreadyRunningException(Throwable cause) {
        super("Another writer owns the local store", cause);
    }

    WriterAlreadyRunningException() {
        super("Another writer owns the local store");
    }
}

static void runAsLocalWriter(Path lockPath) throws Exception {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException overlap) {
            throw new WriterAlreadyRunningException(overlap);
        }

        if (lock == null) {
            throw new WriterAlreadyRunningException();
        }

        try (FileLock held = lock) {
            runWriterLoop();
        }
    }
}

static void runWriterLoop() throws IOException {
    // Process commands and commit them through the store protocol.
}
~~~

Nếu không lấy được lock, process phải fail fast hoặc chờ theo policy có deadline. Không tiếp tục ghi như thể lock đã thành công. Lock file cần nằm trong thư mục ổn định và có quyền truy cập phù hợp.

Ví dụ này chỉ là cơ chế phối hợp trên filesystem cục bộ đã kiểm thử. Không suy rộng rằng cùng code sẽ là distributed lock an toàn khi chạy qua NFS hoặc SMB.

## 9. Không xóa lock file để giải phóng lock

FileLock gắn với file/channel mà process đã mở. Nếu một process xóa pathname của lock file trong khi process khác vẫn giữ handle, rồi tạo một file mới cùng tên, hai process có thể đang khóa hai file object khác nhau.

Vì vậy:

- Tạo lock file ổn định một lần.
- Không atomic-replace lock file.
- Không xóa lock file chỉ vì process owner có vẻ đã chết.
- Để OS giải phóng lock khi channel/process đóng.
- Dùng metadata riêng để chẩn đoán owner, nhưng không coi metadata đó là lock.

Lock file còn tồn tại không có nghĩa lock đang bị giữ. Ngược lại, lock file bị xóa rồi tạo lại cũng không chứng minh không có process cũ giữ file handle.

## 10. FileLock không tự trở thành distributed lock

Với network filesystem, semantics của lock phụ thuộc protocol, server, client, mount option, failover và provider implementation. Cache client hoặc server reboot có thể làm thay đổi hành vi mà local unit test không phát hiện.

Trước khi dùng FileLock qua nhiều host, cần integration test trên đúng:

- Loại filesystem và phiên bản server.
- Client OS và JDK/provider.
- Mount options và cache behavior.
- Network partition và reconnect.
- Server failover/restart.
- Hai process trên hai host cùng tranh lock.

Nếu không chứng minh được lock được giữ đúng qua các tình huống lỗi, hãy dùng một writer service hoặc coordinator chuyên dụng. Không lấy việc hai process bình thường không cùng lấy lock làm bằng chứng đủ cho distributed safety.

## 11. Lease và fencing token

Distributed lease cho phép một owner giữ quyền trong một khoảng thời gian. Nhưng lease timeout không tự dừng process cũ. Một host bị pause lâu có thể tỉnh lại sau khi lease đã hết và tiếp tục ghi.

Fencing token giải quyết tình huống này bằng một epoch tăng đơn điệu:

~~~text
Coordinator cấp token 41 cho writer A
Writer A bị pause
Lease A hết hạn
Coordinator cấp token 42 cho writer B
Writer B ghi với token 42
Writer A tỉnh lại, thử ghi với token 41
Storage/commit gate từ chối token 41
~~~

Điều kiện quan trọng: nơi commit phải kiểm tra token và từ chối token cũ. Chỉ phát token ở coordinator rồi ghi thẳng vào file mà không có nơi kiểm tra token thì chưa tạo được fencing.

Filesystem thông thường không có compare-and-set tổng quát trên một metadata record để tự enforce epoch. Có thể đặt commit gate ở writer service, metadata store hoặc coordinator hỗ trợ atomic conditional update. Nếu không có gate kiểm tra token, ưu tiên single writer cố định hoặc giải pháp lưu trữ khác.

## 12. Leader election không đủ nếu thiếu fencing

Leader election xác định ai đang là leader theo coordinator. Nó không bảo đảm process cũ đã dừng ghi ở mọi tình huống.

Một protocol an toàn cần:

1. Cấp quyền sở hữu có epoch tăng đơn điệu.
2. Writer mới chỉ bắt đầu sau khi quyền mới được xác nhận.
3. Mọi commit kiểm tra epoch hiện tại.
4. Commit từ epoch cũ bị từ chối.
5. Khi coordinator không truy cập được, writer không tự gia hạn bằng suy đoán.

Không dùng timestamp của máy local làm fencing token. Đồng hồ có thể lệch, nhảy hoặc bị điều chỉnh. Dùng sequence do coordinator có tính nhất quán cấp.

## 13. Partitioning để có nhiều writer an toàn

Nếu workload cần nhiều writer, chia store thành partition có ownership rõ:

~~~text
Partition 00 -> Writer A -> files/00/
Partition 01 -> Writer B -> files/01/
Partition 02 -> Writer C -> files/02/
Partition 03 -> Writer D -> files/03/
~~~

Mỗi key ánh xạ ổn định đến một partition. Một partition tại một thời điểm chỉ có một writer active. Các partition có thể được ghi song song.

Cần định nghĩa:

- Hash/routing function và version của nó.
- Partition count và quy tắc thay đổi partition.
- Owner/epoch cho từng partition.
- Cách chuyển partition và drain writer cũ.
- Snapshot/backup theo partition và global consistency point.
- Xử lý transaction chạm nhiều partition.

Thay đổi partition count có thể làm key chuyển owner. Không đổi routing function tùy tiện trong rolling deployment nếu các phiên bản có thể tính ra partition khác nhau.

## 14. Queue và một consumer ghi cho mỗi partition

Một durable queue có thể serialize command:

~~~text
API replicas
    |
    v
Durable command queue
    |
    +---- partition 00 ---> consumer 00 ---> store/00
    |
    +---- partition 01 ---> consumer 01 ---> store/01
    |
    +---- partition 02 ---> consumer 02 ---> store/02
~~~

Consumer chỉ ACK command sau khi commit protocol đạt durability contract. Nếu consumer crash sau commit nhưng trước ACK, command có thể được giao lại; do đó consumer vẫn cần idempotency key và deduplication ledger.

Queue không tự giải quyết mọi vấn đề. Cần retention, backpressure, poison-message handling, ordering key, replay policy và backup của queue cùng file store.

## 15. Khi nào nên chuyển sang database hoặc object storage

File persistence phù hợp khi dữ liệu có cấu trúc đơn giản, write ownership rõ và ứng dụng kiểm soát được protocol. Cân nhắc storage engine khác khi:

- Nhiều host cần cập nhật cùng record đồng thời.
- Có transaction đa record phức tạp.
- Cần conditional write/CAS, versioning hoặc distributed coordination.
- Cần query/index linh hoạt.
- Cần replication và failover tích hợp.
- Không thể kiểm soát semantics của shared filesystem.

Database cung cấp transaction và concurrency control. Object storage thường cung cấp object versioning và conditional request tùy dịch vụ. Những lựa chọn này vẫn cần thiết kế consistency, retry và idempotency, nhưng thường phù hợp hơn việc tự xây distributed write protocol trên file share.

## 16. Tách storage root giữa các môi trường

Development, test, staging và production phải có storage identity riêng:

~~~text
/srv/app-data/dev/
/srv/app-data/test/
/srv/app-data/staging/
/srv/app-data/prod/
~~~

Đây chỉ là ví dụ layout. Có thể dùng volume, bucket, share hoặc account riêng. Điều quan trọng là một cấu hình staging không thể vô tình trỏ đến production root.

Mỗi môi trường nên có:

- Storage root hoặc volume identity riêng.
- Service account và ACL riêng.
- Encryption key/key ID theo policy riêng.
- Backup retention và restore target riêng.
- Environment ID được ghi trong manifest.
- Quyền production bị giới hạn khỏi pipeline dev/test.

Không chỉ dựa vào tên thư mục. Mount alias, symlink hoặc biến môi trường có thể làm hai path khác nhau trỏ cùng một vùng dữ liệu.

## 17. Xác minh storage identity lúc khởi động

Store metadata có thể ghi:

~~~yaml
environment: staging
storeId: file-store-staging-01
formatVersion: 4
generation: 182
writerEpoch: 27
ownerService: file-writer-staging
~~~

Đây là metadata minh họa; writerEpoch chỉ có ý nghĩa fencing nếu commit gate thực sự kiểm tra nó. Environment và store ID phải được so sánh với cấu hình deployment trước khi cho phép ghi.

Startup validation nên fail closed nếu:

- Environment trong manifest không khớp environment cấu hình.
- Store ID không nằm trong allowlist.
- Root thực tế không phải mount/volume dự kiến.
- Format version không được binary hỗ trợ.
- Writer ownership không được xác nhận.
- Process chỉ được phép đọc nhưng cấu hình yêu cầu ghi.

Không tự tạo metadata mới hoặc initialize store khi phát hiện root không đúng. Có thể đó là production data được mount nhầm.

## 18. Path giống nhau không có nghĩa storage giống nhau

Đường dẫn /data/app có thể trỏ đến:

- Local disk của từng container.
- Persistent volume gắn vào một node.
- NFS export.
- SMB share.
- Bind mount đến thư mục host.
- Symlink sang một vùng khác.

Ngược lại, hai path khác nhau có thể cùng trỏ đến một filesystem object. Deployment manifest cần xác định volume/share identity, không chỉ path string.

Trong Java, toRealPath có thể giúp phát hiện symlink và canonical path trong một số tình huống, nhưng không chứng minh hai host nhìn cùng một remote object hoặc cùng cache state. Hãy kiểm tra mount metadata qua deployment/platform và xác nhận bằng integration test.

## 19. Read-only mount cho các replica không sở hữu ghi

Một cách giảm rủi ro là chỉ mount read-write vào writer service. Các API replica còn lại dùng read-only mount hoặc đọc qua service:

- Writer có quyền tạo temp, force, publish và cập nhật metadata.
- Reader không thể vô tình sửa hoặc xóa file.
- Reader pin generation đã xác minh.
- Khi generation mới publish, reader chuyển sang generation mới theo protocol.

Read-only permission không thay thế integrity check. Reader vẫn phải phát hiện checksum mismatch, schema incompatibility và file thiếu.

Nếu reader đang mở generation cũ, không xóa generation đó ngay khi publish generation mới. Dùng retention/grace period hoặc reference tracking để tránh reader đang hoạt động mất file.

## 20. Rolling deployment và hai phiên bản cùng chạy

Trong rolling deployment, instance cũ và mới có thể cùng sống trong một khoảng thời gian. Nếu cả hai cùng ghi một store, cần bảo đảm:

- Chỉ một writer owner tại một thời điểm.
- Schema mới vẫn tương thích với reader cũ trong giai đoạn overlap.
- Writer cũ không ghi sau khi ownership chuyển.
- Migration không chạy đồng thời ở mọi replica.
- Rollback không khiến binary cũ ghi format mới mà nó không hiểu.

Tách migration thành một job/owner riêng. Application replicas không tự chạy migration lúc startup nếu nhiều instance có thể khởi động cùng lúc.

## 21. Expand-and-contract cho schema thay đổi

Một rollout thường có ba giai đoạn:

1. Expand: thêm field/record format mới theo cách binary cũ có thể bỏ qua hoặc vẫn đọc được.
2. Migrate: chuyển dữ liệu bằng một job có ownership và checkpoint rõ.
3. Contract: chỉ bỏ format cũ sau khi mọi reader/writer cũ đã dừng và backup/rollback policy cho phép.

Nếu format không hỗ trợ backward compatibility, dùng immutable generation mới và cutover có kiểm soát. Giữ generation cũ để rollback theo policy, nhưng không cho binary cũ ghi vào generation mới.

## 22. Blue/green deployment không được dùng chung writer vô điều kiện

Blue và green có thể cùng nhận traffic trong thời gian chuyển đổi. Nếu cả hai ghi cùng store:

- Hai phiên bản có thể serialize khác nhau.
- Một phiên bản có thể bỏ qua field của phiên bản kia.
- Index hoặc checkpoint có thể dùng format khác.
- Rollback có thể không đọc được dữ liệu green đã ghi.

Các lựa chọn an toàn:

- Chỉ một màu giữ writer role; màu còn lại read-only.
- Tạm dừng write trong cutover ngắn.
- Dùng command queue với một writer owner.
- Ghi vào generation độc lập, verify rồi switch pointer.
- Có backward/forward compatibility được kiểm thử trước.

Không để load balancer quyết định writer ownership. Routing traffic không phải lock hoặc leader election.

## 23. Shutdown và chuyển quyền writer

Trước khi dừng writer:

1. Ngừng nhận command mới.
2. Drain queue hoặc ghi lại offset/sequence còn pending.
3. Hoàn tất hoặc đánh dấu rõ transaction đang chạy.
4. Force và publish checkpoint theo durability protocol.
5. Ghi owner/epoch state cuối cùng.
6. Đóng channel và nhả lock.
7. Chỉ sau đó mới cho writer mới nhận quyền theo coordinator.

Nếu shutdown timeout, process mới không được mặc định rằng writer cũ đã dừng. Cần xác minh lock/lease/epoch theo giao thức. Với fencing, writer cũ có thể còn sống nhưng commit của epoch cũ phải bị từ chối.

## 24. Tránh split-brain khi mất kết nối coordinator

Split-brain xảy ra khi hai node cùng tin mình có quyền ghi. Ví dụ hai node không liên lạc được với coordinator và mỗi node tự tiếp tục.

Quy tắc an toàn:

- Không tự cấp quyền ghi khi không xác minh được ownership.
- Lease hết hạn thì dừng commit.
- Writer mới nhận epoch mới.
- Storage commit gate từ chối epoch cũ.
- Có alert cho tình trạng ownership unknown.

Availability có thể giảm trong lúc coordinator lỗi. Với file storage không có fencing, dừng ghi thường an toàn hơn cho phép hai writer tiếp tục.

## 25. Backup khi có nhiều instance

Backup phải được tạo theo protocol của store:

- Chỉ writer hoặc snapshot coordinator tạo checkpoint.
- Ghi rõ store ID, environment, generation và committed sequence.
- Snapshot data/index/manifest cùng một recovery point.
- Nếu dùng WAL, ghi rõ sequence cần replay.
- Backup source immutable trong khi copy/verify.
- Không cho một environment backup nhầm hoặc ghi đè catalog backup của environment khác.

Không để mọi replica tự chạy cron backup lên cùng một destination bằng tên file cố định. Dùng scheduler/leader riêng hoặc backup service có idempotent job ID và ownership.

## 26. Restore không được ghi đè active store ngoài cutover

Restore phải diễn ra ở staging root riêng:

~~~text
active generation: gen-182
restore staging:   gen-183-candidate
verification:      checksum + WAL + logical invariants
cutover:           update active pointer under writer ownership
retention:         keep gen-182 until rollback window ends
~~~

Chỉ publish candidate sau khi verification pass và writer ownership đã được giữ. Nếu restore chạy trong môi trường khác, cấp store ID mới hoặc xác nhận rõ việc clone identity theo policy; tránh để hai store độc lập cùng dùng một identity và cùng gửi command.

Không chạy restore đồng thời từ nhiều replica. Restore job cần lock/ownership riêng, progress state và recovery khi job crash.

## 27. Cấu hình deployment phải khai báo write mode

Một cấu hình minh họa:

~~~yaml
storage:
  environment: production
  storeId: file-store-prod-01
  root: /srv/app-data/prod
  accessMode: READ_ONLY
  writerPartition: null
  requireOwnership: true
  formatVersion: 4
~~~

Replica đọc có thể dùng READ_ONLY. Writer được cấp WRITE_SINGLE_OWNER hoặc WRITE_PARTITIONED với partition/epoch được xác nhận. Không dùng một boolean writeEnabled độc lập mà không kiểm tra owner.

Validation nên từ chối cấu hình mâu thuẫn, ví dụ accessMode READ_ONLY nhưng worker cố publish, hoặc WRITE_PARTITIONED nhưng không có partition assignment.

## 28. Kiểm soát quyền ở filesystem và orchestration

Áp dụng least privilege:

- Chỉ writer service account có quyền ghi vào data root.
- Reader service account chỉ có quyền đọc.
- Backup agent có quyền đọc snapshot và ghi destination backup riêng.
- Restore job có quyền ghi staging root; quyền cutover được cấp riêng.
- Dev/test không có credential ghi production.

Trong container orchestration, mount cùng một persistent volume vào nhiều pod ở chế độ read-write không tự làm write protocol an toàn. Access mode của volume có thể giới hạn node attachment, nhưng không nhất thiết giới hạn số process trong node hoặc cung cấp distributed lock.

Quyền ở orchestration và quyền POSIX/ACL bổ trợ nhau. Cần xác minh cả hai lớp.

## 29. Không dùng shared temp directory cho nhiều store mà không có namespace

Temp file cần:

- Tên duy nhất, khó đoán và không bị client kiểm soát.
- Nằm trên cùng filesystem với target khi cần atomic move.
- Có prefix chứa store/partition/generation hoặc namespace riêng.
- Quyền file hạn chế.
- Cleanup chỉ xóa temp đã xác minh stale và không thuộc active operation.

Không dùng tên temp cố định như data.tmp cho mọi instance. Hai writer có thể ghi đè temp của nhau trước khi publish.

## 30. Append-only log dưới nhiều writer

Nhiều process cùng append một file log có thể làm record interleave hoặc phá framing, tùy cách ghi, kích thước buffer và provider. Không giả định một lời gọi write luôn là một record atomic.

Nếu dùng append-only log:

- Serialize append qua một writer.
- Có record length, sequence, checksum và commit marker.
- Xử lý short write và partial tail.
- Không cho reader parse record đang được append nếu chưa có commit boundary.
- Checkpoint chỉ tiến sau khi record/transaction commit.
- Recovery truncate tail chỉ khi protocol chứng minh tail chưa commit.

Nếu cần nhiều writer, dùng partitioned log hoặc log service hỗ trợ nhiều producer và ordering semantics.

## 31. Quản lý index và cache giữa các instance

Index có thể được rebuild từ data, nhưng cache trong mỗi replica có thể stale sau write ở replica khác.

Chọn một chiến lược:

- Reader reload khi generation ID thay đổi.
- Publish event invalidation có sequence.
- Dùng immutable index theo generation.
- Mỗi request đọc một snapshot token nhất quán.
- TTL cache chỉ khi độ stale được chấp nhận bởi nghiệp vụ.

Không dùng mtime của file làm version duy nhất. Timestamp resolution và cache behavior có thể khác nhau. Dùng generation hoặc sequence được commit trong manifest.

## 32. Read-after-write consistency

Nếu API trả Stored sau khi writer commit, request read kế tiếp có thể được load balancer gửi sang reader chưa thấy generation mới.

Các cách xử lý:

- Trả revision/generation trong write response và cho client đọc với minimum revision.
- Route read-after-write đến writer trong thời gian ngắn.
- Reader chờ đến khi đã load generation yêu cầu.
- Dùng shared metadata/notification để cập nhật reader.

Không hứa read-after-write mạnh nếu kiến trúc chỉ cung cấp eventual consistency. API contract cần mô tả rõ.

## 33. Chuyển ownership giữa partition

Rebalance partition cần protocol:

1. Đánh dấu partition đang chuyển owner và ngừng nhận write mới.
2. Drain command đến committed sequence S.
3. Force checkpoint và snapshot partition.
4. Cấp epoch mới cho owner đích.
5. Owner mới xác minh snapshot và tiếp tục từ S+1.
6. Commit gate từ chối token cũ.
7. Cập nhật routing map sau khi owner mới sẵn sàng.

Nếu có transaction chạm nhiều partition, cần coordinator hoặc saga/transaction protocol ở tầng application. Không giả định rename nhiều thư mục tạo transaction toàn cục.

## 34. Kiểm thử nhiều process trên cùng host

Integration test cần khởi chạy hai JVM riêng:

- Cả hai cùng mở một lock path.
- Process A giữ lock và ghi.
- Process B phải nhận LOCK_BUSY hoặc fail startup.
- Process A crash; OS giải phóng lock.
- Process B lấy lock và chạy recovery trước khi ghi.
- Lock file không bị xóa/tạo lại trong lúc kiểm thử.

Test thêm race ở create-if-absent, revision check, atomic replace và shutdown. Unit test trong một JVM không đủ để kiểm chứng inter-process lock.

## 35. Kiểm thử nhiều host và shared filesystem

Nếu triển khai trên NFS/SMB hoặc volume network:

- Dùng ít nhất hai host/VM độc lập.
- Tạo network partition, latency và reconnect.
- Restart server/export hoặc failover.
- Kiểm tra lock ownership và stale handle.
- Kiểm tra visibility sau rename từ host khác.
- Kiểm tra cache invalidation và read-after-write.
- Kiểm tra force/durability theo guarantee của provider.
- Kiểm tra writer cũ sau lease expiry và fencing.

Nếu không thể chạy test trên đúng filesystem và mount options production, không tuyên bố distributed locking đã được xác minh. Hãy giữ một writer hoặc dùng storage/coordinator khác.

## 36. Fault injection cho ownership và rollout

Các kịch bản cần thử:

| Failure point | Kỳ vọng |
|---|---|
| Hai replica khởi động cùng lúc | Chỉ một writer lấy ownership |
| Writer chết khi đang ghi temp | Temp chưa publish không được đọc như data |
| Writer chết sau publish, trước ACK | Retry cùng operation ID không tạo duplicate |
| Coordinator mất kết nối | Writer không tự nhận quyền mới |
| Lease hết hạn, writer cũ tỉnh lại | Commit gate từ chối epoch cũ |
| Rolling deployment overlap | Chỉ owner hợp lệ ghi |
| Migration job chạy hai bản | Một job sở hữu migration lock/epoch |
| Staging mount nhầm production | Startup validation fail closed |
| Restore chạy khi active writer | Restore không được cutover nếu chưa có ownership |
| Reader giữ generation cũ | Retention giữ file đến hết grace period |

Fault injection nên có test ID, seed, log stage và oracle để xác minh dữ liệu cuối cùng.

## 37. Quan sát hoạt động multi-instance

Mỗi writer nên xuất metric và log:

- store ID và environment ID.
- writer identity và epoch/partition.
- ownership acquired/lost.
- lock wait duration và lock failure.
- write conflict và duplicate operation count.
- stale epoch rejection count.
- active generation và committed sequence.
- queue lag và pending command count.
- read replica generation lag.
- storage error theo provider và operation.

Không dùng document key hoặc full path làm metric label. Alert khi có hai owner cùng báo active cho một partition, epoch bị lùi, reader lag vượt budget hoặc writer tiếp tục commit sau ownership loss.

## 38. Runbook khi phát hiện nhiều writer

Khi nghi ngờ split-brain hoặc concurrent writes:

1. Ngừng nhận write mới hoặc chuyển API sang read-only theo policy.
2. Xác định store ID, partition, owner và epoch của từng process.
3. Giữ nguyên file, WAL, manifest, lock file và log liên quan.
4. Không xóa lock file hoặc temp file bằng tay.
5. Xác định last committed sequence và các operation outcome unknown.
6. Chọn generation/backup đã xác minh làm recovery base.
7. Replay journal theo protocol và reconcile idempotency ledger.
8. Chỉ cấp lại writer ownership sau khi commit gate và fencing được xác nhận.
9. Chạy integrity check và restore drill mục tiêu trước khi mở write.

Không chọn file có timestamp mới nhất làm dữ liệu đúng. Hai writer có thể publish sai thứ tự hoặc đồng hồ máy có thể lệch.

## 39. Ví dụ quyết định topology

| Nhu cầu | Thiết kế nên xem xét |
|---|---|
| Một app instance, một host | Local file store, atomic replace và recovery |
| Nhiều process cùng host, ít write | FileLock local đã kiểm thử hoặc dedicated writer |
| Nhiều host đọc, ít ghi | Writer service + immutable generation/read-only replicas |
| Nhiều host ghi độc lập theo key | Partition ownership + one writer per partition |
| Nhiều host ghi cùng record | Database/transactional store hoặc service có CAS |
| Nhiều môi trường dev/stage/prod | Storage root/account/key tách biệt và identity validation |
| Blue/green cùng phục vụ | Một writer role hoặc generation cutover có kiểm soát |

Chọn topology theo semantics cần bảo đảm, không chỉ theo số replica hoặc tốc độ triển khai.

## 40. Checklist trước khi đưa lên production

- Đã xác định local disk, persistent volume hay network filesystem.
- Đã xác định store identity và environment identity.
- Không có nhiều writer cùng sở hữu một file/partition ngoài protocol.
- Atomic move chỉ được dùng trong giới hạn provider đã xác minh.
- FileLock chỉ được dùng trong môi trường có semantics đã kiểm thử.
- Lock file ổn định, không bị xóa/recreate khi đang sử dụng.
- Lease có fencing token được commit gate kiểm tra.
- Writer cũ bị từ chối sau khi ownership chuyển.
- Partition routing có version và migration plan.
- Queue ACK chỉ sau commit và consumer có idempotency.
- Reader pin generation và có read-after-write contract rõ.
- Rolling/blue-green deployment không chạy hai writer ngoài ý muốn.
- Migration có owner và checkpoint riêng.
- Dev/test/staging/production dùng storage identity, ACL và key phù hợp.
- Startup fail closed khi mount hoặc store identity không đúng.
- Backup và restore có generation, sequence và staging root riêng.
- Có test hai process, hai host và network failure phù hợp topology.
- Có metric, alert và runbook cho ownership/split-brain.

Tránh nhiều bản sao ứng dụng ghi chung tệp khi chưa có giao thức phù hợp bằng cách xác định owner và consistency contract trước khi scale. Với file persistence, single-writer thường là lựa chọn dễ kiểm chứng; nếu cần nhiều writer, hãy partition ownership hoặc dùng coordinator có fencing được commit gate thực thi. FileLock chỉ phù hợp trong phạm vi filesystem đã xác minh, còn atomic rename không thay thế concurrency control. Tách storage identity giữa các môi trường, kiểm soát rolling deployment, backup/restore và kiểm thử nhiều host để bảo vệ dữ liệu trước lost update, split-brain và mount nhầm.
