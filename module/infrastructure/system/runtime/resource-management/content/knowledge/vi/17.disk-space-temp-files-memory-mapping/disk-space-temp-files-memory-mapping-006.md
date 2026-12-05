# Đặt quota và áp lực ngược cho vùng spool trên đĩa

Vùng spool trên đĩa lưu dữ liệu tạm khi producer tạo dữ liệu nhanh hơn consumer xử lý, khi payload quá lớn để giữ trong heap hoặc khi cần tách tốc độ của hai giai đoạn pipeline. Spool giúp hấp thụ burst ngắn, nhưng dung lượng đĩa là hữu hạn. Nếu producer tiếp tục ghi nhanh hơn tốc độ đọc và xóa, vùng spool sẽ đầy; khi đó ứng dụng có thể gặp lỗi ghi, request timeout, cạn inode hoặc ảnh hưởng cả log và dữ liệu khác trên cùng filesystem.

Một vùng spool an toàn cần có quota theo byte và số file, reservation trước khi ghi, giới hạn số writer và backlog, chính sách backpressure khi hết capacity, cùng cơ chế cleanup/reconciliation sau lỗi hoặc restart. Quota trong ứng dụng cần phối hợp với dung lượng filesystem, container ephemeral-storage limit và quota của hệ điều hành.

## 1. Spool giải quyết vấn đề gì?

Spool là vùng lưu trữ trung gian giữa producer và consumer. Producer ghi dữ liệu vào file tạm hoặc file hàng đợi; consumer đọc và xử lý sau. Cách này giảm nhu cầu giữ toàn bộ payload trong heap và cho phép hai giai đoạn chạy với tốc độ khác nhau trong một khoảng thời gian.

Ví dụ:
- API nhận file lớn rồi đưa vào pipeline xử lý nền.
- Service tạo báo cáo trước khi gửi đến client hoặc object storage.
- Hệ thống chuyển đổi media cần lưu chunk trung gian.
- Batch job ghi kết quả từng phần trước khi hợp nhất.
- Message consumer cần tách tiếp nhận dữ liệu khỏi bước xử lý tốn thời gian.

~~~text
Producer
   |
   | stream/chunk
   v
Admission + disk quota
   |
   v
Spool directory (.part -> .ready)
   |
   | bounded consumer
   v
Process / upload / transform
   |
   v
Delete file + release reservation
~~~

Spool hấp thụ burst hữu hạn. Nó không làm cho throughput consumer tăng lên. Nếu producer liên tục tạo dữ liệu nhanh hơn consumer xử lý, backlog vẫn tăng cho đến khi chạm quota.

## 2. Xác định ngân sách của vùng spool

Không nên đặt quota bằng toàn bộ dung lượng đĩa còn trống. Filesystem còn cần chỗ cho log, journal, metadata, file ứng dụng, container layer, crash dump và hoạt động vận hành.

Một mô hình ngân sách:

~~~text
spool_budget <= min(
    application_spool_quota,
    filesystem_usable_space - safety_reserve,
    container_ephemeral_storage_remaining
)
~~~

Đây là mô hình bảo thủ để chọn giới hạn; các số liệu có thể chồng lấp và cần được đo theo cách triển khai thực tế. Nếu ứng dụng dùng quota của filesystem hoặc project quota riêng, phải tính cả giới hạn đó.

### 2.1. Các giới hạn nên có

| Giới hạn | Bảo vệ điều gì | Ví dụ chính sách |
| --- | --- | --- |
| Maximum bytes | Tổng dung lượng dữ liệu spool | Không vượt ngân sách byte của service |
| Maximum files | Số file và inode tiêu thụ | Giới hạn file .part, .ready và metadata |
| Maximum file size | Một file đơn lẻ không chiếm hết quota | Từ chối file vượt kích thước nghiệp vụ |
| Maximum age | File không bị giữ vô thời hạn | TTL hoặc deadline xử lý |
| Maximum concurrent writers | Số thao tác ghi đồng thời | Semaphore hoặc worker pool hữu hạn |
| Maximum pending jobs | Backlog không tăng vô hạn | Bounded queue |
| Per-tenant quota | Một tenant không chiếm toàn bộ spool | Byte/file budget riêng |
| Safety reserve | Chừa chỗ cho hoạt động hệ thống | Không cho spool dùng phần dung lượng cuối |

Không chỉ giới hạn tổng byte. Một workload tạo hàng triệu file nhỏ có thể cạn inode hoặc tốn chi phí directory scan trước khi hết dung lượng byte. Vì vậy cần cả file-count limit và cleanup hiệu quả.

### 2.2. Dung lượng filesystem và quota ứng dụng khác nhau

FileStore.getUsableSpace() có thể cung cấp ước lượng số byte còn dùng được cho JVM trên filesystem. Tuy nhiên, giá trị này không phải reservation và có thể thay đổi ngay sau khi đọc. Nó cũng không nhất thiết phản ánh chính xác mọi quota người dùng, container hoặc project quota.

Có thể kiểm tra:

~~~java
FileStore store = Files.getFileStore(spoolDirectory);
long usable = store.getUsableSpace();
long total = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
~~~

Dùng các giá trị này để giám sát và điều chỉnh admission, không dùng như bảo đảm rằng lần ghi kế tiếp chắc chắn thành công. Process khác có thể ghi vào cùng filesystem giữa lúc kiểm tra và lúc ghi.

Byte counter của ứng dụng thường đo logical payload đã reserve. Dung lượng vật lý có thể khác do block allocation, filesystem metadata, journal, sparse file, compression hoặc copy-on-write. Vì vậy cần theo dõi cả logical spool bytes lẫn mức sử dụng filesystem thực tế; hard quota ở filesystem/container mới bảo vệ được trước các process khác cùng ghi.

### 2.3. Chừa safety reserve

Không cho spool sử dụng đến byte cuối cùng. Cần giữ lại dung lượng cho:
- Log và audit cần thiết.
- File trạng thái, lock và metadata của ứng dụng.
- File tạm phục vụ thao tác atomic replace.
- Shutdown, cleanup và diagnostic artifact.
- Các process khác dùng chung volume.

Nếu spool dùng chung volume với log, khi spool chiếm hết đĩa service có thể mất khả năng ghi log hoặc lưu trạng thái lỗi. Tách volume hoặc đặt quota filesystem riêng giúp cô lập sự cố tốt hơn.

## 3. Ước lượng quota theo tốc độ và thời gian lưu

Một cách ước lượng backlog trung bình là dùng dạng byte của định luật Little:

~~~text
spool_bytes ≈ incoming_bytes_per_second × average_residence_seconds
~~~

Nếu producer tạo trung bình 8 MiB/giây và mỗi byte nằm trong spool trung bình 30 giây, lượng dữ liệu trung bình cần giữ khoảng 240 MiB. Đây là mức trung bình trong điều kiện ổn định; quota cần thêm headroom cho burst, độ lệch kích thước file, consumer chậm và thời gian cleanup.

### 3.1. Khi producer nhanh hơn consumer

Nếu tốc độ đến dài hạn lớn hơn tốc độ xử lý:

~~~text
backlog_growth_rate = incoming_rate - drain_rate
~~~

Ví dụ producer ghi 12 MiB/giây trong khi consumer chỉ xử lý 8 MiB/giây. Backlog tăng khoảng 4 MiB/giây. Quota 1 GiB sẽ bị tiêu thụ thêm khoảng 256 giây nếu các điều kiện giữ nguyên.

Tăng quota chỉ kéo dài thời gian trước khi đầy. Muốn hệ thống ổn định, phải giảm tốc producer, tăng năng lực consumer một cách an toàn, giảm dữ liệu cần spool hoặc từ chối tải vượt capacity.

### 3.2. Dự trù burst

Ngoài backlog trung bình, cần mô phỏng burst:
- Producer tăng đột biến trong vài giây.
- Consumer tạm dừng vì downstream lỗi.
- Nhiều tenant gửi file lớn cùng lúc.
- Rolling deployment làm consumer giảm số worker tạm thời.
- Retry khiến cùng một công việc xuất hiện nhiều lần.

Quota nên dựa trên tải đỉnh có thể chấp nhận và thời gian phục hồi, không chỉ lấy trung bình ngày. Nếu không thể đáp ứng burst mà vẫn giữ safety reserve, hệ thống cần backpressure hoặc reject sớm.

## 4. Reservation trước khi ghi

Một lỗi phổ biến là ghi file trước rồi mới kiểm tra dung lượng. Khi nhiều request cùng làm vậy, tất cả có thể thấy dung lượng còn trống và cùng ghi vượt quota.

Cần reserve capacity trước khi bắt đầu:
1. Xác định tenant/job và giới hạn file.
2. Lấy slot file và byte budget.
3. Tạo file tạm trong thư mục spool.
4. Khi stream dữ liệu, reserve thêm theo số byte thực nhận.
5. Ghi chunk sau khi reservation thành công.
6. Khi commit, giữ reservation trong suốt vòng đời file.
7. Khi file được xóa thành công, trả reservation.

Nếu kích thước đầu vào đáng tin cậy và được giới hạn, có thể reserve toàn bộ trước. Nếu kích thước chưa biết, reserve từng chunk trước khi ghi và dừng ngay khi hết quota.

### 4.1. Không tin Content-Length hoặc metadata từ caller

Kích thước do client khai báo có thể thiếu, sai hoặc không có. Với stream không biết trước độ dài, hãy đếm byte thực tế trong lúc đọc. Luôn đặt maximum file size để một request không thể tiêu thụ toàn bộ quota.

Không cấp phát một byte array theo kích thước khai báo chỉ để ghi ra spool; làm vậy vẫn có thể gây heap pressure trước khi disk quota có tác dụng. Hãy stream qua buffer hữu hạn.

### 4.2. Reservation phải nguyên tử

Nếu nhiều producer cùng reserve, phép kiểm tra và cập nhật quota phải là một thao tác đồng bộ. Mẫu if (used + requested <= max) used += requested không an toàn nếu nhiều thread chạy đồng thời mà không có lock hoặc atomic compare-and-set.

Ví dụ bộ đếm quota đơn giản:

~~~java
final class ByteBudget {
    private final long maximum;
    private long reserved;

    ByteBudget(long maximum) {
        if (maximum < 0) {
            throw new IllegalArgumentException("maximum must be non-negative");
        }
        this.maximum = maximum;
    }

    synchronized boolean tryReserve(long bytes) {
        if (bytes < 0 || bytes > maximum - reserved) {
            return false;
        }
        reserved += bytes;
        return true;
    }

    synchronized void release(long bytes) {
        if (bytes < 0 || bytes > reserved) {
            throw new IllegalArgumentException("invalid release");
        }
        reserved -= bytes;
    }

    synchronized long reservedBytes() {
        return reserved;
    }
}
~~~

Ví dụ dùng synchronized để minh họa reservation nguyên tử trong một JVM. Trong production, cần thêm file-count budget, per-tenant budget, reservation handle idempotent và cơ chế phục hồi trạng thái sau restart.

### 4.3. Trả reservation đúng thời điểm

Không trả quota ngay sau khi producer ghi xong nếu file vẫn nằm trong spool chờ consumer. Dung lượng đĩa vẫn đang bị chiếm.

Reservation chỉ được release sau khi file đã được xử lý và xóa thành công, hoặc sau khi cleanup xác nhận file không còn tồn tại. Nếu delete thất bại, giữ reservation hoặc đánh dấu cleanup pending; release sớm sẽ làm bộ đếm báo còn capacity trong khi file vẫn chiếm đĩa.

## 5. Quản lý vòng đời file spool

Một file spool nên có trạng thái rõ ràng. Có thể dùng suffix hoặc metadata:
- .part: đang được ghi, consumer không được đọc.
- .ready: đã ghi xong và có thể xử lý.
- .processing: consumer đã nhận quyền xử lý.
- .done hoặc đã xóa: công việc hoàn tất.
- .failed: cần retry có giới hạn hoặc chuyển sang dead-letter.

~~~text
create .part
   |
   | write chunks + validate
   v
flush/close + optional force
   |
   | rename/atomic move
   v
.ready
   |
   | consumer claims
   v
.processing
   |
   +---- success ----> delete + release quota
   |
   +---- retryable ---> bounded retry / delayed retry
   |
   +---- permanent ---> dead-letter / alert
~~~

Tên file không nên là nguồn duy nhất của sự thật nếu có nhiều process. Cần metadata hoặc giao thức claim để tránh hai consumer cùng xử lý một file.

### 5.1. Chỉ công bố file sau khi ghi hoàn tất

Không để consumer nhìn thấy file đang ghi. Ghi vào .part, đóng stream/channel, kiểm tra độ dài/checksum nếu cần, rồi chuyển thành .ready. Nếu filesystem hỗ trợ atomic move trong cùng filesystem, việc đổi tên có thể giúp consumer nhìn thấy trạng thái hoàn chỉnh một cách rõ ràng.

ATOMIC_MOVE phụ thuộc filesystem/provider. Nếu không hỗ trợ, cần một protocol khác để consumer xác nhận file đã commit, ví dụ manifest/marker được ghi sau cùng. Không giả định move giữa hai filesystem là atomic.

### 5.2. Xử lý crash giữa các trạng thái

Process có thể dừng sau khi tạo .part hoặc sau khi move sang .ready nhưng trước khi ghi metadata cập nhật. Startup reconciliation cần:
- Tìm .part quá cũ và xác định có owner còn hoạt động không.
- Xác minh .ready có metadata/length hợp lệ.
- Tìm .processing bị bỏ lại bởi worker đã chết.
- Xác định file đã hoàn tất nhưng chưa xóa.
- Rebuild byte/file accounting từ dữ liệu thực tế.
- Không xóa file của instance khác khi chưa xác minh ownership/lease.

Không xóa mọi .part ngay khi startup nếu có nhiều replica dùng chung volume; file có thể đang được process khác ghi. Dùng instance-specific directory, lease/lock hoặc tuổi tối thiểu lớn hơn thời gian ghi tối đa.

### 5.3. Delete và giải phóng dung lượng

Files.deleteIfExists(path) có thể ném IOException. Chỉ sau khi xóa thành công hoặc xác nhận file không tồn tại mới nên release reservation tương ứng.

Trên Unix-like systems, xóa tên file khi descriptor còn mở có thể làm file không còn xuất hiện trong directory nhưng dung lượng chưa được giải phóng cho đến khi handle cuối cùng đóng. Trên Windows, xóa file đang mở thường có semantics khác và có thể thất bại tùy share mode. Đóng mọi stream/channel/mapping trước khi xóa.

## 6. Backpressure khi spool gần đầy

Backpressure truyền tín hiệu ngược đến producer khi consumer hoặc storage không còn capacity. Mục tiêu là làm tốc độ nhận phù hợp với khả năng xử lý, giữ backlog trong giới hạn và bảo vệ phần dung lượng dành cho hệ thống.

Một số hành vi:
- Từ chối request mới ngay khi không reserve được.
- Chờ quota trong thời gian hữu hạn.
- Tạm dừng đọc body để tận dụng flow control của giao thức.
- Giảm tốc độ producer hoặc batch size.
- Giảm concurrency của job tạo dữ liệu.
- Chuyển tác vụ tùy chọn sang hàng đợi khác có quota riêng.
- Trả lỗi quá tải để caller retry sau theo backoff.

Không có một policy phù hợp mọi workload. Request đồng bộ có deadline ngắn thường nên reject sớm; batch nội bộ có thể chờ một khoảng hữu hạn; message broker có thể dùng pause/resume hoặc không ack để broker giữ backlog.

### 6.1. Reject sớm

Nếu không thể reserve đủ byte/file slot, trả lỗi rõ ràng trước khi đọc hoặc ghi toàn bộ payload. Ở tầng HTTP, mã 429 thường phù hợp với quota theo caller/tenant; 503 có thể phù hợp khi service tạm thời hết capacity. Chọn mã theo API contract và semantics retry.

Phản hồi nên có retry guidance nếu có thể, nhưng không hứa thời điểm capacity sẽ trống nếu không có cơ chế dự báo. Ghi metric cho rejection reason: byte quota, file quota, writer limit, filesystem low space hoặc tenant quota.

### 6.2. Chờ có timeout

Có thể cho producer chờ một reservation trong thời gian ngắn. Nhưng waiter cũng giữ request context và có thể giữ socket hoặc payload. Vì vậy:
- Giới hạn số waiter.
- Đặt timeout ngắn hơn deadline tổng.
- Không giữ connection/lock không cần thiết khi chờ.
- Hủy waiter khi caller disconnect hoặc deadline hết.
- Không để virtual thread chờ vô hạn chỉ vì chi phí thread thấp.

Nếu waiter count không được giới hạn, backpressure chỉ chuyển backlog từ file sang memory và thread state.

### 6.3. Flow control ở tầng network

Với request body dạng stream, ứng dụng có thể tạm dừng đọc khi disk quota gần đầy. TCP receive window hoặc flow control của framework có thể làm sender chậm lại. Với HTTP/2, framework có thể điều chỉnh stream/window behavior; cần dùng API của server thay vì tự giả định việc không đọc sẽ tạo backpressure đúng cách.

Nếu server đã buffer toàn bộ body vào heap trước khi handler chạy, dừng đọc ở handler có thể quá muộn. Cần cấu hình giới hạn request body và streaming ở ingress layer.

## 7. Giới hạn queue và writer concurrency

Quota byte giới hạn dung lượng đã reserve, nhưng số thao tác đồng thời cũng cần giới hạn. Quá nhiều writer có thể gây I/O contention, tăng số file descriptor, tạo nhiều file nhỏ và làm consumer khó ổn định.

Một thiết kế thường có:
- Bounded queue chứa descriptor nhỏ, không giữ payload lớn.
- Số writer hữu hạn.
- Byte budget và file-count budget.
- Số consumer hữu hạn theo I/O và CPU.
- Rejection hoặc pause producer khi queue đầy.

~~~java
ThreadPoolExecutor spoolWriters = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Pool này giới hạn bốn writer và tối đa 100 task chờ. Queue chỉ nên giữ metadata/handle hoặc nguồn có thể stream, không nên giữ hàng trăm byte array lớn. Nếu task capture toàn bộ payload trong lambda, queue vẫn có thể làm heap tăng dù dữ liệu cuối cùng được ghi ra đĩa.

### 7.1. Không dùng CallerRuns tùy tiện cho disk I/O

CallerRunsPolicy có thể chạy thao tác ghi trực tiếp trên thread gửi khi pool đầy. Nếu caller là event loop, request worker hoặc thread đang giữ connection/lock, disk I/O blocking có thể làm nghẽn tầng đó.

Dùng rejection rõ ràng, admission control hoặc producer pause nếu caller không phù hợp để thực hiện ghi đồng bộ. Caller-runs chỉ nên dùng khi thread gửi có thể chịu thời gian ghi và việc thực thi inline đã được thiết kế.

### 7.2. Giới hạn theo byte thay vì chỉ số task

Một queue 100 task có thể giữ 100 KiB hoặc 10 GiB tùy payload. Nếu task mang dữ liệu, hãy giới hạn tổng byte được capture trong queue. Tốt hơn, stream dữ liệu qua buffer cố định và queue chỉ chứa đường dẫn/ID hoặc metadata nhỏ.

## 8. Quota theo tenant và fairness

Nếu nhiều tenant dùng chung spool, quota toàn cục không ngăn một tenant chiếm gần hết dung lượng. Cần quota theo tenant hoặc workload class để bảo vệ fairness.

Ví dụ:
- Global spool budget: 20 GiB.
- Tenant A: tối đa 5 GiB.
- Tenant B: tối đa 3 GiB.
- Batch background: tối đa 4 GiB.
- Phần còn lại: shared capacity cho tenant nhỏ và burst.

Các số chỉ minh họa. Tổng quota con không nhất thiết phải bằng global quota; shared pool có thể hấp thụ phần capacity chưa dùng.

### 8.1. Không chia đều máy móc

Tenant có lưu lượng và SLA khác nhau. Quota có thể dựa trên tier, hợp đồng, priority hoặc giới hạn nghiệp vụ. Nhưng mọi tenant vẫn phải chịu global hard cap và maximum file size.

### 8.2. Tránh starvation

Nếu tenant lớn liên tục sử dụng hết shared capacity, tenant nhỏ có thể không bao giờ được nhận. Có thể dùng:
- Reservation tối thiểu cho workload ưu tiên.
- Weighted fair scheduling.
- Per-tenant queue.
- Quota cứng và shared overflow.
- Admission theo round-robin hoặc priority có giới hạn.

Fairness làm tăng độ phức tạp; chỉ áp dụng mức cần thiết. Bất kể policy, không cho tenant vượt global disk budget.

## 9. Cleanup, TTL và orphan files

Spool file phải có lifecycle kết thúc. File không được giữ vô thời hạn chỉ vì consumer đã chết hoặc trạng thái metadata bị mất.

Chính sách cleanup nên xác định:
- Maximum age cho .part.
- Retry limit cho .failed.
- Retention cho .done nếu cần audit.
- Thời gian giữ file .processing trước khi lease hết hạn.
- Dung lượng dead-letter tối đa.
- Số file cleanup mỗi chu kỳ.
- Cách tránh xóa file đang được process khác sử dụng.

### 9.1. Cleanup theo tuổi có kiểm tra ownership

Không xóa file chỉ vì tên có suffix .part. Cần kiểm tra:
- File thuộc spool directory do service sở hữu.
- Owner/lease đã hết hạn hoặc instance đã chết.
- File không bị process khác giữ lock.
- Tuổi file vượt ngưỡng an toàn.
- Không có metadata trạng thái mới hơn.

Nếu nhiều replica dùng cùng volume, tốt nhất mỗi instance có thư mục riêng hoặc có protocol claim/lease đáng tin cậy.

### 9.2. Cleanup thất bại không được làm giảm accounting

Nếu delete thất bại, file vẫn có thể chiếm disk. Giữ reservation hoặc đánh dấu cleanup pending và retry sau. Nếu release quota ngay, ứng dụng sẽ cho nhận thêm dữ liệu trong khi dung lượng thực tế chưa được giải phóng.

### 9.3. Reconciliation sau restart

Bộ đếm in-memory mất khi process restart nhưng file spool vẫn còn. Khi startup:
1. Chặn nhận task mới hoặc chỉ cho nhận ở mức rất thấp.
2. Quét đúng thư mục spool của service.
3. Đọc metadata/size của file còn tồn tại.
4. Phân loại .part, .ready, .processing, .failed.
5. Khôi phục reservation byte/file.
6. Xử lý orphan theo lease/TTL.
7. Chỉ mở admission bình thường khi accounting đã nhất quán.

Nếu quét thư mục lớn mất thời gian, có thể dùng manifest/journal để phục hồi nhanh rồi đối soát định kỳ. Manifest cũng cần crash-safe và có cơ chế xử lý record cuối bị ghi một phần.

## 10. Disk full và lỗi ghi

Dù quota ứng dụng còn chỗ, filesystem vẫn có thể hết dung lượng vì process khác, log, inode hoặc quota bên ngoài. Lỗi thường xuất hiện dưới dạng IOException/FileSystemException; thông tin reason phụ thuộc provider và OS.

Khi write thất bại:
- Dừng ghi file hiện tại.
- Đóng stream/channel.
- Không công bố file .ready.
- Cleanup file .part nếu có thể.
- Giữ accounting nếu file chưa xóa được.
- Phát cảnh báo và giảm admission.
- Trả lỗi cho producer theo contract.
- Không retry liên tục khi filesystem vẫn đầy.

Không có một subtype IOException chuẩn duy nhất cho mọi trường hợp ENOSPC trên mọi provider. Ghi exception class, reason, path và filesystem metrics thay vì phụ thuộc vào một message string cố định.

### 10.1. File tạm có thể làm peak disk cao hơn quota logic

Khi thay thế file, ứng dụng có thể giữ cả bản cũ và file tạm mới trong cùng thời gian. Quota cần tính peak đồng thời, không chỉ kích thước file cuối cùng.

Nếu consumer tạo output mới từ input spool, tổng disk footprint có thể là input + output + temp + retry copy. Mỗi bước cần budget và ownership rõ.

### 10.2. Dừng nhận trước khi chạm ngưỡng cứng

Đặt high-water mark thấp hơn hard limit. Ví dụ khi quota đạt 80-90%, giảm admission hoặc từ chối workload không ưu tiên; phần còn lại là headroom để consumer hoàn tất, cleanup và ghi log. Tỷ lệ thực tế cần dựa trên burst, tốc độ drain và safety reserve.

## 11. Disk quota trong container và nhiều process

Trong container, ephemeral storage có thể dùng chung cho writable layer, log và volume tạm tùy nền tảng. Một service có thể thấy filesystem còn dung lượng nhưng container sắp chạm ephemeral-storage limit hoặc quota của volume.

Cần theo dõi:
- Filesystem free bytes và inode.
- Container ephemeral-storage usage/limit.
- Volume/PVC capacity và quota.
- Writable layer và log usage.
- Project/user quota nếu có.
- Dung lượng của các process khác cùng mount.

### 11.1. In-memory quota chỉ có hiệu lực trong một process

Một ByteBudget synchronized chỉ điều phối thread trong cùng JVM. Nếu có hai process hoặc nhiều replica cùng ghi một volume, mỗi process có thể reserve đến max của riêng nó và tổng vượt giới hạn.

Các lựa chọn:
- Chia quota cố định theo instance, dựa trên maximum replica count.
- Dùng filesystem/project quota để có hard limit.
- Dùng shared coordinator/lease store cho reservation toàn cục.
- Tạo volume riêng cho từng instance.
- Dùng database transaction hoặc distributed lock nếu cần reservation có tính nhất quán.

Distributed quota cần xử lý coordinator failure, lease expiry và process chết giữa reserve/write/release. Local hard cap vẫn hữu ích để bảo vệ từng instance.

## 12. File descriptor, inode và memory mapping

Mỗi spool file đang mở có thể tiêu thụ file descriptor. Quá nhiều concurrent writer/reader có thể chạm nofile limit dù disk bytes còn đủ. Đóng stream/channel ngay khi không cần; không giữ handle mở suốt thời gian file nằm chờ consumer.

Số file cũng tiêu thụ inode hoặc metadata. Nhiều file rất nhỏ có thể làm filesystem hết inode trước khi hết byte. Dùng file rotation, batching hoặc segment file nếu workload tạo quá nhiều file nhỏ.

Memory-mapped file vẫn chiếm dung lượng trên filesystem và có thể giữ mapping/native resource sau khi file được map. Đừng xem mapping là cách giải phóng disk. Lifecycle của mapping, file handle và file deletion phụ thuộc JDK/OS; phải xác minh mapping không còn được dùng trước cleanup. Tránh map toàn bộ spool không giới hạn vào address space.

## 13. Bảo mật vùng spool

Spool có thể chứa dữ liệu người dùng hoặc dữ liệu nhạy cảm. Cần:
- Dùng thư mục riêng với permission tối thiểu.
- Tạo file bằng API sinh tên ngẫu nhiên như Files.createTempFile.
- Không dùng tên file trực tiếp từ input để tạo path.
- Chuẩn hóa và kiểm tra path để tránh traversal.
- Không theo symlink ngoài vùng spool khi cleanup.
- Hạn chế quyền đọc của user/process khác.
- Mã hóa dữ liệu nếu yêu cầu bảo mật và quản lý key đúng cách.
- Đặt TTL và xóa dữ liệu theo chính sách retention.
- Không ghi payload hoặc secret vào log.

Cleanup job chỉ được thao tác trong root directory do service sở hữu. Tránh theo symbolic link để xóa file ngoài vùng spool.

## 14. Metrics và cảnh báo

Theo dõi quota ứng dụng cùng filesystem thực tế. Các metric quan trọng:

| Metric | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| spool_bytes_reserved | Byte đã reserve trong ứng dụng | Gần hard quota kéo dài |
| spool_bytes_on_disk | Tổng byte file thực tế | Tăng mà accounting không tăng tương ứng |
| spool_files | Số file spool | Gần file-count/inode budget |
| spool_oldest_file_age | Tuổi file cũ nhất | Vượt SLA/TTL |
| spool_write_bytes_total | Tổng byte đã ghi | Tốc độ đến vượt tốc độ drain |
| spool_read_delete_bytes_total | Byte đã xử lý/xóa | Drain rate giảm |
| spool_rejected_total | Request bị từ chối | Tăng đột biến hoặc kéo dài |
| spool_reservation_wait_seconds | Thời gian chờ quota | p95/p99 tăng |
| spool_cleanup_failures_total | Lỗi xóa file | Tăng hoặc tồn tại kéo dài |
| filesystem_usable_bytes | Dung lượng còn dùng được | Tiến gần safety reserve |
| filesystem_free_inodes | Inode còn trống | Tiến gần 0 |
| open_file_descriptors | FD đang mở | Tiến gần process limit |

### 14.1. Theo dõi tốc độ vào và ra

Ghi riêng incoming bytes/sec và drained bytes/sec. Nếu incoming lớn hơn drain trong thời gian dài, dự báo thời điểm quota đầy và bắt đầu backpressure sớm.

Một chỉ số hữu ích là thời gian ước tính đến khi đầy:

~~~text
time_to_full ≈ remaining_spool_bytes / (incoming_rate - drain_rate)
~~~

Chỉ tính khi incoming_rate lớn hơn drain_rate và các tốc độ tương đối ổn định. Đây là dự báo gần đúng, không phải bảo đảm.

### 14.2. High-water và low-water mark

Dùng hai ngưỡng:
- High-water: bắt đầu giảm admission hoặc từ chối workload ít ưu tiên.
- Low-water: cho phép tăng admission lại khi consumer đã giải phóng đủ capacity.

Hai ngưỡng khác nhau tránh trạng thái bật/tắt admission liên tục quanh một điểm. Điều chỉnh theo burst và thời gian drain; không chọn ngưỡng chỉ dựa trên phần trăm tùy ý.

## 15. Ví dụ luồng ghi spool có reservation

Bộ đếm quota cần giữ cả byte đã reserve lẫn số file đang tồn tại. Reservation được gắn với một file cụ thể và chỉ được giải phóng sau khi file đã bị xóa.

~~~java
final class SpoolBudget {
    private final long maxBytes;
    private final long maxFileBytes;
    private final int maxFiles;
    private long reservedBytes;
    private int reservedFiles;

    SpoolBudget(long maxBytes, long maxFileBytes, int maxFiles) {
        if (maxBytes < 0 || maxFileBytes < 0 || maxFiles < 0) {
            throw new IllegalArgumentException("invalid spool limits");
        }
        this.maxBytes = maxBytes;
        this.maxFileBytes = maxFileBytes;
        this.maxFiles = maxFiles;
    }

    synchronized Reservation tryOpenFile() {
        if (reservedFiles >= maxFiles) {
            return null;
        }
        reservedFiles++;
        return new Reservation(this);
    }

    private synchronized boolean reserveMore(Reservation r, long bytes) {
        if (r.closed || bytes < 0
                || bytes > maxFileBytes - r.bytes
                || bytes > maxBytes - reservedBytes) {
            return false;
        }
        r.bytes += bytes;
        reservedBytes += bytes;
        return true;
    }

    private synchronized void release(Reservation r) {
        if (!r.closed) {
            reservedBytes -= r.bytes;
            reservedFiles--;
            r.closed = true;
        }
    }

    static final class Reservation implements AutoCloseable {
        private final SpoolBudget owner;
        private long bytes;
        private boolean closed;

        private Reservation(SpoolBudget owner) {
            this.owner = owner;
        }

        boolean tryReserve(long bytes) {
            return owner.reserveMore(this, bytes);
        }

        @Override
        public void close() {
            owner.release(this);
        }
    }
}
~~~

Đây là ví dụ quản lý quota trong một JVM. Mọi thay đổi byte/file được đồng bộ trên cùng budget. Reservation handle đóng idempotent để nhiều đường cleanup không release hai lần. Production cần bổ sung quota theo tenant, persistence/reconciliation và metrics.

Luồng stream theo chunk có thể triển khai như sau:

~~~java
SpoolBudget.Reservation reservation = budget.tryOpenFile();
if (reservation == null) {
    throw new ServiceOverloadedException();
}

Path temp = null;

try {
    Files.createDirectories(spoolDirectory);
    temp = Files.createTempFile(spoolDirectory, "spool-", ".part");

    try (InputStream input = source;
         OutputStream output = Files.newOutputStream(
                 temp, StandardOpenOption.WRITE)) {
        byte[] buffer = new byte[64 * 1024];
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count == 0) {
                throw new IOException("input made no progress");
            }
            if (!reservation.tryReserve(count)) {
                throw new SpoolQuotaExceededException();
            }
            output.write(buffer, 0, count);
        }
    }

    Path ready = spoolDirectory.resolve(
            temp.getFileName().toString().replace(".part", ".ready"));
    Files.move(temp, ready, StandardCopyOption.ATOMIC_MOVE);
    temp = ready;
    return new SpoolEntry(ready, reservation);

} catch (IOException | RuntimeException failure) {
    if (temp == null) {
        reservation.close();
    } else {
        try {
            Files.deleteIfExists(temp);
            reservation.close();
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
            // Giữ reservation; janitor/reconciliation phải xử lý orphan.
        }
    }
    throw failure;
}
~~~

SpoolEntry sở hữu cả đường dẫn file lẫn reservation. Khi consumer hoàn tất, nó đóng stream/channel trước rồi xóa file; chỉ sau khi delete thành công mới gọi reservation.close(). Nếu delete thất bại, giữ reservation và đưa file vào cleanup retry. Nếu atomic move không được hỗ trợ, không công bố file ready bằng một thao tác không đáp ứng yêu cầu; chọn fallback protocol đã được kiểm chứng.

Đoạn mã minh họa cần được tích hợp với API trả lỗi của service, deadline, cancellation, metadata và cơ chế janitor. Khi file được commit, reservation không được release ở producer; ownership chuyển sang SpoolEntry/consumer.

## 16. Quy trình vận hành khi spool gần đầy

1. Kiểm tra spool_bytes_reserved, bytes thực tế và file count.
2. So sánh incoming rate với drain rate.
3. Xem oldest file age và trạng thái consumer.
4. Kiểm tra filesystem usable bytes, inode và container storage limit.
5. Xác định tenant/job đang chiếm quota.
6. Tạm giảm hoặc từ chối producer theo priority.
7. Khôi phục consumer hoặc downstream nếu đang lỗi.
8. Cleanup file orphan chỉ sau khi xác minh ownership/lease.
9. Kiểm tra delete failure và file descriptor còn mở.
10. Chỉ tăng admission khi dung lượng đã xuống low-water mark.
11. Sau sự cố, đối soát accounting với file thực tế và điều chỉnh quota.

Không xóa file spool đang .processing chỉ để giải phóng đĩa nếu chưa biết consumer có đang đọc hay không. Việc xóa cưỡng bức có thể làm hỏng job hoặc khiến consumer retry không kiểm soát.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra free space trước khi ghi | Nhiều writer cùng vượt quota | Reservation nguyên tử trước khi ghi |
| Chỉ giới hạn byte | Cạn inode do quá nhiều file nhỏ | Giới hạn cả file count |
| Chỉ giới hạn số task | Queue giữ payload lớn và heap tăng | Giới hạn theo byte và stream dữ liệu |
| Release quota ngay sau khi write xong | File vẫn chiếm disk trong lúc chờ consumer | Release sau khi delete thành công |
| Delete lỗi nhưng vẫn release | Accounting thấp hơn dung lượng thực | Giữ reservation và retry cleanup |
| Xóa mọi .part khi startup | Xóa file của process khác đang ghi | Ownership/lease và TTL an toàn |
| Dùng in-memory quota cho nhiều replica | Tổng disk usage vượt global limit | OS quota hoặc shared coordinator |
| Retry liên tục khi disk full | Tạo thêm I/O và log, không phục hồi capacity | Backoff và ngừng admission |
| Queue task chứa byte array lớn | Heap vẫn tăng dù dùng spool | Queue metadata nhỏ, stream qua buffer hữu hạn |
| Dùng CallerRuns trên event loop | Disk I/O block event loop | Reject/pause producer hoặc worker riêng |
| Không chừa safety reserve | Spool làm đầy log và filesystem | High-water mark và reserved capacity |
| Không theo dõi inode | Tạo file thất bại dù còn byte | Theo dõi inode và file count |

## 18. Checklist thiết kế

- [ ] Có hard quota theo byte và số file.
- [ ] Có maximum file size và maximum age.
- [ ] Có safety reserve cho log và hoạt động hệ thống.
- [ ] Reservation được cập nhật nguyên tử trước khi ghi.
- [ ] Stream theo chunk, không buffer toàn payload trong heap.
- [ ] Queue và writer concurrency đều hữu hạn.
- [ ] Queue không giữ payload lớn nếu không cần.
- [ ] Có backpressure/rejection khi hết capacity.
- [ ] Có quota theo tenant hoặc workload class khi cần fairness.
- [ ] File .part không được consumer đọc trước khi commit.
- [ ] Cleanup chỉ xóa file thuộc owner đã xác minh.
- [ ] Reservation chỉ release sau khi file được xóa.
- [ ] Startup reconciliation phục hồi accounting sau crash.
- [ ] Theo dõi filesystem bytes, inode, container limit và FD.
- [ ] Retry có giới hạn và không lặp thao tác ghi thiếu idempotency.
- [ ] Có runbook khi spool đạt high-water hoặc disk full.

Vùng spool chỉ hấp thụ được burst trong một ngân sách hữu hạn. Quota theo byte/file ngăn một workload chiếm hết đĩa; reservation trước khi ghi tránh nhiều producer cùng vượt giới hạn; bounded queue và backpressure làm tốc độ đến phù hợp với năng lực consumer; cleanup và reconciliation giữ accounting khớp với file thực tế. Khi các giới hạn này được phối hợp với filesystem/container quota, safety reserve và metrics về tốc độ vào/ra, spool có thể bảo vệ heap và pipeline mà không biến đĩa thành một hàng đợi vô hạn.
