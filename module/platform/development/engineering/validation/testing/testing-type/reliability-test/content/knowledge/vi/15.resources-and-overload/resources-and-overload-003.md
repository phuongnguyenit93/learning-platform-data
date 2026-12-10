# Disk full, filesystem chỉ đọc và lỗi I/O

Ứng dụng có thể còn chạy, CPU và memory vẫn bình thường, nhưng một filesystem hết chỗ, chuyển sang chỉ đọc hoặc trả lỗi I/O có thể làm các luồng quan trọng dừng lại. Database không ghi được WAL, broker không append được segment, service không tạo được checkpoint, ứng dụng không lưu được upload hoặc log không còn được ghi. Nếu xử lý lỗi sai, hệ thống có thể retry vô hạn, mất dữ liệu đã xác nhận hoặc làm hỏng thêm trạng thái trong lúc phục hồi.

Kiểm thử độ tin cậy cần phân biệt ba failure mode chính: **hết dung lượng (disk full)**, **filesystem chỉ đọc (read-only filesystem)** và **lỗi I/O (input/output error)**. Chúng có thể xuất hiện cùng nhau nhưng nguyên nhân và cách phục hồi khác nhau. Bài test phải xác minh hành vi của ứng dụng, dependency, dữ liệu và telemetry dưới workload liên tục, sau đó chứng minh hệ thống phục hồi đúng.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, fault injection, lỗi tài nguyên, tính nhất quán dữ liệu và khôi phục theo RTO/RPO. Mục tiêu là xây dựng kịch bản có thể đo lường, an toàn và có bằng chứng cho các lỗi storage.

## 1. Phân biệt ba failure mode

| Failure mode | Dấu hiệu thường gặp | Ảnh hưởng trực tiếp |
|---|---|---|
| Disk full | Không còn block/data space hoặc quota cho phép ghi; thao tác trả `ENOSPC` | Tạo file, append, mở rộng file hoặc ghi dữ liệu mới thất bại |
| Filesystem read-only | Mount được chuyển sang chỉ đọc hoặc được cấu hình chỉ đọc; thao tác ghi trả `EROFS` | Đọc có thể vẫn hoạt động nhưng mọi write trên mount bị từ chối |
| I/O error | Thiết bị, filesystem, controller, network storage hoặc đường I/O trả lỗi như `EIO` | Read/write/flush có thể thất bại, treo lâu hoặc trả dữ liệu không đầy đủ |

Không thể kết luận filesystem hết dung lượng chỉ từ thông báo “write failed”. Cần xác định lỗi ở block space, inode, quota, mount state, device hoặc storage backend. Một filesystem còn dung lượng trống vẫn có thể không tạo file được nếu hết inode hoặc quota của user/container.

### 1.1. Disk full không chỉ là hết byte

Các dạng cạn tài nguyên thường gặp:

- **Block exhaustion:** không còn block để ghi thêm dữ liệu.
- **Inode exhaustion:** còn byte trống nhưng không còn inode để tạo file/directory mới.
- **User/project quota:** filesystem còn trống nhưng quota của user, group hoặc project đã chạm giới hạn.
- **Container ephemeral storage:** writable layer, log hoặc `emptyDir` đạt quota/node eviction threshold.
- **Volume limit:** PVC hoặc volume được cấp phát đã hết dung lượng; mở rộng có thể cần thao tác ở cả storage provider và filesystem.
- **Reserved blocks:** phần dung lượng dành cho quyền/quy trình hệ thống; ứng dụng không nhất thiết sử dụng được phần này.
- **Temporary directory exhaustion:** `/tmp` hoặc thư mục tạm riêng đầy dù volume dữ liệu chính còn chỗ.

Vì vậy, metric `free_bytes` đơn lẻ không đủ. Cần theo dõi inode, quota, mount, ephemeral storage và dung lượng theo từng volume/path quan trọng.

### 1.2. Filesystem chỉ đọc

Filesystem có thể được mount read-only theo chủ đích, ví dụ image bất biến hoặc volume chỉ dùng để đọc. Trong failure scenario, một số filesystem có thể chuyển sang read-only khi phát hiện lỗi metadata hoặc I/O nhằm hạn chế hư hại thêm. Ứng dụng khi đó có thể đọc được dữ liệu cũ nhưng không ghi được WAL, checkpoint, cache hoặc file tạm.

Không được coi mọi mount read-only là sự cố. Báo cáo cần phân biệt trạng thái cấu hình dự kiến với trạng thái phát sinh sau lỗi. Nếu filesystem tự chuyển read-only, cần ghi nguyên nhân quan sát được và sự kiện kernel/storage liên quan.

### 1.3. I/O error

I/O error có thể đến từ:

- Thiết bị block hoặc controller gặp lỗi.
- Filesystem metadata/data bị lỗi.
- Network filesystem mất kết nối hoặc timeout.
- Storage backend trả lỗi, throttling hoặc mất khả năng phục vụ.
- Driver, hypervisor hoặc node storage có vấn đề.
- Read/write bị gián đoạn hoặc hoàn tất không đầy đủ.

Khác với disk full, lỗi I/O có thể ảnh hưởng cả read lẫn write. Một thao tác ghi được buffer trong memory có thể chỉ phát hiện lỗi khi flush, `fsync`, close hoặc khi filesystem đẩy dữ liệu xuống thiết bị. Vì vậy, chỉ kiểm tra kết quả của lệnh write ở user space chưa đủ để chứng minh dữ liệu đã bền vững.

## 2. Các lỗi thường gặp ở tầng hệ điều hành và Java

Trên hệ điều hành kiểu Unix, các lỗi thường được nhận diện bằng errno như:

- `ENOSPC`: không còn dung lượng phù hợp để hoàn tất thao tác.
- `EDQUOT`: vượt quota.
- `EROFS`: filesystem chỉ đọc.
- `EIO`: lỗi I/O tổng quát.
- `ESTALE`: file handle không còn hợp lệ trên một số filesystem phân tán.
- `ETIMEDOUT` hoặc lỗi kết nối: thường gặp ở network storage hoặc đường truy cập phụ thuộc.

Java thường bọc lỗi thành `IOException` hoặc lớp con như `FileSystemException`. Thông tin `reason` có thể chứa thông báo hệ điều hành, nhưng cách ánh xạ cụ thể phụ thuộc JVM, provider và filesystem. Không nên viết logic chỉ dựa vào một chuỗi exception cố định trên mọi nền tảng.

Ví dụ thông báo có thể gặp:

| Thông báo | Cách diễn giải ban đầu |
|---|---|
| `No space left on device` | Kiểm tra block, inode, quota và volume |
| `Read-only file system` | Kiểm tra mount state và lý do chuyển read-only |
| `Input/output error` | Kiểm tra kernel/storage event, thiết bị và backend |
| `Disk quota exceeded` | Kiểm tra quota của user/project/container |
| `Stale file handle` | Kiểm tra network filesystem, mount và server-side state |

Không suy ra nguyên nhân cuối cùng từ exception message. Cần ghép application log với kernel event, volume metric, storage provider event và kết quả probe độc lập.

## 3. Những đường ghi quan trọng cần lập bản đồ

Một host hoặc container có thể dùng nhiều filesystem. Khi một volume đầy, chỉ một phần chức năng có thể bị ảnh hưởng; ngược lại, một mount dùng chung có thể làm nhiều thành phần cùng thất bại.

| Đường dẫn/loại dữ liệu | Tác dụng | Rủi ro khi không ghi được |
|---|---|---|
| Database data/WAL/redo log | Lưu dữ liệu và transaction log | Write bị từ chối, crash recovery hoặc database ngừng phục vụ |
| Broker log/segment | Lưu message bền vững | Producer bị block/reject, replication hoặc consumer bị ảnh hưởng |
| Application log | Ghi sự kiện vận hành | Mất bằng chứng hoặc log volume làm đầy volume dùng chung |
| Temporary directory | File tạm, upload staging, spill | Request thất bại, job không hoàn tất |
| Checkpoint/state store | Lưu tiến độ xử lý | Replay quá nhiều, mất tiến độ hoặc xử lý trùng |
| Heap dump/JFR/GC log | Chẩn đoán runtime | Diagnostic write thất bại; có thể làm đầy volume nếu ghi quá nhiều |
| Container writable layer | File runtime, log và cache tạm | Pod/container bị eviction hoặc thao tác ghi thất bại |
| Backup/staging | Tạo bản sao và artifact | Backup dở dang hoặc chiếm hết dung lượng phục hồi |

Lập bản đồ từng đường ghi tới volume, quota, owner, retention và criticality. Đặc biệt, log, dump và dữ liệu nghiệp vụ không nên cạnh tranh cùng một vùng dung lượng mà không có quota/reserve phù hợp.

## 4. Tác động lên ứng dụng và dependency

Disk full hoặc I/O error thường tạo ra chuỗi tác động vượt ra ngoài thao tác file ban đầu:

1. Ứng dụng không ghi được log, temp file hoặc dữ liệu nghiệp vụ.
2. Request giữ worker/connection lâu hơn khi chờ I/O hoặc retry.
3. Queue và thread pool tăng, dẫn tới timeout ở các dependency khác.
4. Database/broker không thể ghi log bền vững và giảm hoặc ngừng nhận write.
5. Health check có thể thất bại, kéo theo restart loop hoặc failover.
6. Node dự phòng có thể nhận tải cao hơn và cũng nhanh chóng hết dung lượng.
7. Sau khi giải phóng storage, backlog, WAL replay, broker recovery hoặc cache rebuild tiếp tục tiêu thụ I/O.

Một lỗi storage cục bộ có thể biến thành outage diện rộng nếu nhiều service dùng chung volume, node hoặc storage backend. Cần xác định failure domain và dependency graph trước khi chạy fault.

## 5. Độ bền của write và lỗi xuất hiện muộn

Một lời gọi write thành công ở API không nhất thiết có nghĩa dữ liệu đã được lưu bền vững trên thiết bị. Dữ liệu có thể nằm trong page cache hoặc buffer của runtime/OS. Lỗi có thể được báo ở thao tác flush hoặc đồng bộ sau đó.

Với file cần durability, ứng dụng và storage protocol phải tuân thủ semantics phù hợp, ví dụ flush/force dữ liệu và metadata theo yêu cầu của nền tảng. Với database, cần dựa vào durability guarantee của engine, transaction mode, WAL/redo log và cấu hình đồng bộ; không tự thay thế protocol database bằng thao tác file chung.

Các điểm cần kiểm tra:

- API chỉ ACK sau khi durability boundary đã đạt theo contract.
- Lỗi write/flush/fsync được truyền tới caller hoặc trạng thái operation rõ ràng.
- Partial write hoặc file chưa hoàn tất không được coi là artifact hợp lệ.
- Rename/replace và directory metadata có semantics phù hợp với filesystem.
- Restart/recovery không đọc nhầm file tạm hoặc record dở dang.
- Write đã ACK vẫn tồn tại sau restart/failover theo RPO đã cam kết.

Nếu thao tác trả timeout hoặc connection reset, trạng thái có thể là unknown: dữ liệu có thể đã commit nhưng response bị mất. Dùng operation ID/idempotency key và reconciliation trước khi retry để tránh tạo side effect trùng.

## 6. Bảo vệ dung lượng trước khi xảy ra sự cố

Phòng ngừa không thay thế fault testing, nhưng giúp giới hạn blast radius:

- Tách volume cho dữ liệu bền vững, log, temp và diagnostic artifact theo mức độ quan trọng.
- Đặt quota hoặc budget riêng cho log, dump, cache và file tạm.
- Dùng log rotation, retention và giới hạn kích thước artifact.
- Giám sát cả free bytes, inode, quota và ephemeral storage.
- Duy trì capacity reserve đủ cho WAL, metadata, recovery và thao tác quản trị theo thiết kế.
- Cảnh báo theo xu hướng tốc độ tiêu thụ, không chỉ ngưỡng phần trăm còn trống.
- Kiểm tra tốc độ tăng dữ liệu trong soak test và burst workload.
- Có quy trình mở rộng volume/quota đã được diễn tập.
- Dọn file tạm theo ownership/age policy; không xóa dữ liệu chưa xác định trạng thái.

Reserve cần được tính từ write rate, thời gian phát hiện, thời gian phản ứng và nhu cầu recovery. Không có một tỷ lệ dung lượng dự phòng phù hợp cho mọi workload.

## 7. Hành vi mong đợi khi ghi thất bại

Ứng dụng cần phản ứng có giới hạn và giữ trạng thái nhất quán:

- Trả lỗi có thể hiểu được hoặc chuyển sang degraded mode đã thiết kế.
- Không retry vô hạn khi nguyên nhân là ENOSPC/EROFS kéo dài.
- Dùng retry có giới hạn và backoff cho lỗi có khả năng tạm thời; phân biệt lỗi cấu hình/tài nguyên kéo dài.
- Không ACK công việc trước khi dữ liệu cần thiết đã được lưu bền vững.
- Không đánh dấu checkpoint hoặc offset đã xử lý nếu side effect chưa commit.
- Dùng idempotency và operation state để xử lý kết quả không rõ.
- Giữ đường telemetry ngoài volume đang lỗi nếu có thể, ví dụ remote metrics/logging.
- Bảo vệ critical path khỏi việc log/dump không thiết yếu chiếm hết dung lượng.
- Không để một lỗi ghi log làm che giấu lỗi nghiệp vụ ban đầu.

Không phải request nào cũng cần thất bại khi log volume đầy. Nếu log là best-effort, ứng dụng có thể giảm log hoặc dùng remote sink. Nhưng nếu database WAL hoặc checkpoint bắt buộc không ghi được, service cần từ chối write hoặc dừng an toàn thay vì báo thành công giả.

## 8. Backpressure, queue và retry khi storage suy giảm

Khi I/O chậm hoặc lỗi, producer có thể tiếp tục tạo công việc nhanh hơn consumer có thể lưu. Queue tăng làm memory tăng, GC tăng và request latency xấu hơn.

Các cơ chế cần kiểm tra:

- Bounded queue và giới hạn số operation đang chờ I/O.
- Admission control để giảm nhận thêm công việc khi storage gần hết capacity.
- Timeout cho I/O và deadline end-to-end.
- Bulkhead giữa log, background job và critical transaction.
- Circuit breaker hoặc health gating cho dependency storage khi semantics phù hợp.
- Retry budget, backoff và jitter; tránh đồng loạt retry khi volume vừa phục hồi.
- Load shedding cho operation không thiết yếu.
- Alert và escalation khi queue age hoặc write error tăng liên tục.

Retry không khắc phục được filesystem đã đầy nếu không có dung lượng mới. Retry dồn dập có thể làm tăng log, metadata và contention. Với lỗi EIO, retry mù có thể lặp lại thao tác trên thiết bị đang lỗi hoặc làm kết quả nghiệp vụ không rõ.

## 9. Thiết kế fault injection an toàn

Fault storage có thể phá hủy dữ liệu nếu áp dụng nhầm volume. Chỉ chạy trên môi trường test cô lập, volume dùng riêng, dữ liệu có thể tái tạo và có kế hoạch phục hồi được duyệt.

Trước khi inject:

1. Xác nhận đúng host/container, mount, volume ID và namespace.
2. Xác nhận không có dữ liệu production hoặc tenant ngoài phạm vi.
3. Ghi snapshot/backup hoặc dùng dataset có thể tái tạo.
4. Chốt workload, thời lượng, giới hạn dung lượng và stop condition.
5. Xác minh công cụ fault injector chỉ tác động target đã định.
6. Chuẩn bị cách dừng fault và cách khôi phục storage.
7. Xác nhận collector vẫn ghi được bằng chứng ra một nơi độc lập.

Không dùng thao tác lấp đầy ổ đĩa, remount read-only, detach volume hoặc gây lỗi block device trên máy đang dùng chung. Không xóa WAL, database file hoặc broker segment bằng tay để giải phóng dung lượng.

## 10. Ma trận kịch bản kiểm thử

| Kịch bản | Điều kiện gây lỗi | Hành vi cần xác minh |
|---|---|---|
| Hết block space | Giới hạn dung lượng writable volume trong môi trường test | Write thất bại rõ ràng, không ACK giả; queue và retry bị giới hạn |
| Hết inode | Giới hạn số file tạo được | App phát hiện lỗi tạo file dù free bytes còn; dọn temp đúng policy |
| Vượt quota | Áp quota cho user/project/container | Lỗi được phân loại và không ảnh hưởng volume khác |
| Filesystem read-only | Mount test chuyển sang read-only theo fault plan | App ngừng write an toàn; read path chỉ tiếp tục nếu contract cho phép |
| I/O error | Storage test layer trả lỗi read/write có kiểm soát | Lỗi được truyền đúng; dữ liệu không bị coi là hoàn tất giả |
| I/O latency cao | Tăng latency hoặc queue depth ở storage test layer | Deadline, backpressure và worker pool được bảo vệ |
| Temporary directory đầy | Giới hạn riêng temp volume | Upload/job thất bại có kiểm soát; volume dữ liệu chính không bị ảnh hưởng |
| Log volume đầy | Giới hạn log path | Telemetry degradation không làm hỏng transaction path; có cảnh báo độc lập |
| WAL/checkpoint write failure | Fault vào volume database/checkpoint trong môi trường chuyên dụng | Database/worker không ACK sai; recovery và replay bảo toàn invariant |
| Volume disconnect | Ngắt kết nối volume test theo kịch bản | Service phát hiện, chuyển trạng thái và phục hồi theo runbook |

Không gộp nhiều fault trong lần đầu nếu cần xác định nguyên nhân. Sau khi từng failure mode đã được hiểu, có thể thiết kế compound scenario riêng, ví dụ disk pressure đồng thời với node failover.

## 11. Workload và giai đoạn đo

Một test nên có các giai đoạn:

1. **Baseline:** chạy workload bình thường, đo I/O latency, free space, inode, queue và SLI.
2. **Fault onset:** kích hoạt disk full/read-only/I/O fault; ghi thời điểm và xác minh target.
3. **Impact:** giữ workload theo kế hoạch để đo error, latency, queue growth và data behavior.
4. **Fault removal:** giải phóng điều kiện lỗi hoặc khôi phục thiết bị theo runbook.
5. **Recovery:** tiếp tục workload trong lúc service kiểm tra storage, replay log và drain queue.
6. **Post-recovery:** giữ workload thêm để phát hiện lỗi tồn dư, file corruption hoặc repeated failure.
7. **Reconciliation:** đối chiếu operation ledger, database, broker và checkpoint.

Với open-loop load, ghi offered rate và achieved throughput. Nếu hệ thống chậm làm generator tự giảm tốc, kết quả không phản ánh đúng lượng request đến. Nếu phải giảm tải để giữ an toàn, ghi deviation và không so sánh như thể workload không đổi.

## 12. Metric, log và bằng chứng cần thu

### 12.1. Storage metrics

- Free bytes và used bytes theo mount/volume.
- Free inode và inode utilization.
- User/project/container quota và quota error.
- Ephemeral storage usage và eviction event.
- Read/write IOPS, throughput và latency p50/p95/p99.
- Queue depth, await time, device error và timeout.
- Filesystem mount state và remount event.
- Volume attach/detach, resize và backend health.

### 12.2. Application/dependency metrics

- Số lượng `ENOSPC`, `EDQUOT`, `EROFS`, `EIO` hoặc exception tương đương.
- Write/flush/fsync error rate và duration.
- Request success/error/timeout và p95/p99.
- Active worker, thread pool, connection pool và queue depth.
- Database WAL/redo log growth, checkpoint lag và recovery status.
- Broker append error, producer error, consumer lag và redelivery.
- Temporary file count/age và cleanup failures.
- Restart, crash loop, readiness và failover events.

### 12.3. Log và artifact

Liên kết bằng `test_run_id`, `fault_id`, `operation_id`, `volume_id` và `instance_id`. Lưu application exception, kernel/storage event, orchestrator event, fault injector log, database/broker log, timeline và reconciliation report. Ghi clock source/time zone và đồng bộ thời gian để ghép sự kiện.

Không lưu toàn bộ dữ liệu nhạy cảm hoặc dump không giới hạn trên chính volume đang thử. Collector cần gửi artifact ra storage độc lập hoặc giữ buffer có giới hạn và báo rõ nếu evidence bị mất.

## 13. SLI/SLO và tiêu chí đánh giá

SLI phải phản ánh hành trình và correctness, không chỉ trạng thái ổ đĩa:

| Nhóm | SLI | Ví dụ câu hỏi |
|---|---|---|
| Availability | Tỷ lệ request hoàn tất đúng | Bao nhiêu operation còn được phục vụ khi write path lỗi? |
| Latency | p95/p99 và timeout | I/O chậm làm user journey kéo dài bao nhiêu? |
| Durability | Tỷ lệ write ACK được bảo toàn | Có write đã xác nhận nào mất sau restart không? |
| Correctness | Missing/duplicate/corrupt record | Dữ liệu cuối có đúng invariant không? |
| Storage | Free bytes/inodes, quota, I/O latency | Tài nguyên nào chạm giới hạn đầu tiên? |
| Recovery | Time to writable, time to SLO, backlog drain | Khi nào hệ thống phục hồi thực sự? |

SLO cần định nghĩa trước test: population, denominator, cửa sổ, ngưỡng và loại request. Không đặt ngưỡng sau khi xem kết quả. Với storage failure, có thể chấp nhận một số write bị từ chối có kiểm soát; điều quan trọng là không xác nhận thành công khi dữ liệu chưa đạt durability contract.

## 14. RTO và RPO cho sự cố storage

RTO cần có điểm bắt đầu và kết thúc rõ ràng. Với lỗi storage, thời điểm filesystem writable trở lại chưa chắc là lúc service phục hồi. Service có thể còn cần database recovery, WAL replay, broker scan, checkpoint validation và backlog drain.

Các mốc nên đo riêng:

- `time_to_detect`: từ fault onset đến khi hệ thống nhận diện lỗi.
- `time_to_writable`: đến khi storage được xác nhận có thể ghi an toàn.
- `time_to_service_ready`: đến khi dependency và request path sẵn sàng.
- `time_to_sli_restore`: đến khi hành trình đạt lại SLO.
- `time_to_reconcile`: đến khi dữ liệu và invariant được xác minh.

RPO phải được đánh giá từ write đã ACK và điểm dữ liệu có thể phục hồi. Ghi commit sequence/transaction ID trước fault, recovery point sau fault và mọi operation không tìm thấy. Không dùng dung lượng trống hoặc trạng thái mount làm bằng chứng RPO.

## 15. Phục hồi sau disk full, read-only và I/O error

Phục hồi cần xử lý nguyên nhân và xác minh dữ liệu trước khi mở lại write path.

### 15.1. Khi hết dung lượng hoặc quota

1. Xác định mount/path, block, inode hay quota đã chạm giới hạn.
2. Xác định nguồn tiêu thụ: log, temp, dump, WAL, data, cache hay artifact.
3. Dừng hoặc giới hạn nguồn ghi không thiết yếu theo runbook.
4. Mở rộng volume/quota hoặc dọn dữ liệu chỉ khi đã xác minh retention và ownership.
5. Kiểm tra free bytes/inodes/quota và khả năng tạo, ghi, flush file test.
6. Xác minh database/broker/checkpoint đã xử lý trạng thái write lỗi hoặc pending.
7. Mở lại traffic theo giai đoạn và theo dõi SLI, queue và I/O latency.

Không xóa WAL, transaction log, broker segment, file database hoặc checkpoint chỉ vì chúng chiếm nhiều dung lượng. Các file đó có thể cần cho durability và recovery.

### 15.2. Khi filesystem chuyển read-only

1. Xác định mount được cấu hình read-only hay tự chuyển do lỗi.
2. Thu kernel/filesystem/storage event và xác định nguyên nhân.
3. Dừng write path hoặc chuyển sang degraded mode theo contract.
4. Kiểm tra tính toàn vẹn filesystem/volume bằng công cụ và quy trình phù hợp với loại filesystem/provider.
5. Chỉ chuyển lại read-write sau khi nguyên nhân được xử lý và thao tác đó được runbook cho phép.
6. Kiểm tra database recovery, journal/WAL và dữ liệu trước khi mở traffic write.

Không remount read-write một cách mù quáng khi filesystem tự chuyển read-only vì lỗi metadata hoặc thiết bị. Việc bỏ qua nguyên nhân có thể làm hỏng thêm dữ liệu.

### 15.3. Khi có lỗi I/O

1. Xác định lỗi ở read, write, flush hay sync và volume/backend nào liên quan.
2. Kiểm tra device, kernel, controller, network storage và provider event.
3. Giới hạn retry và tránh tiếp tục ghi vào resource chưa được xác nhận an toàn.
4. Xác định dữ liệu nào đã commit, đang pending hoặc có kết quả không rõ.
5. Thực hiện recovery theo database/filesystem/storage runbook.
6. Chạy integrity check và reconciliation trước khi tuyên bố phục hồi.

Nếu có thể đã xảy ra partial write hoặc corruption, không chỉ kiểm tra file tồn tại. Cần xác minh format, checksum, transaction consistency hoặc application invariant.

## 16. Ví dụ thực hành: volume log đầy trong lúc service xử lý request

Một service Java ghi application log và file tạm trên cùng một volume. Khi traffic tăng, log volume tăng nhanh; temp upload cũng tăng. Volume chạm giới hạn trong lúc service đang nhận request.

**Giả thuyết:** khi log/temp volume đầy, service không được ACK upload chưa lưu thành công; request path không thiết yếu bị giới hạn; telemetry từ xa vẫn cảnh báo; volume dữ liệu chính và database WAL không bị ảnh hưởng; sau cleanup, upload mới hoạt động và dữ liệu đã ACK được bảo toàn.

**Chuẩn bị:** dùng volume test riêng, dataset có thể tái tạo, operation ID cho mỗi upload và workload giữ ổn định. Ghi baseline free bytes/inodes, write latency, request SLI và log rate.

**Fault:** giới hạn dung lượng volume test theo kịch bản đã duyệt. Xác minh lỗi ENOSPC/EDQUOT ở đúng path. Workload tiếp tục; ghi request thành công, thất bại và unknown.

**Quan sát:** kiểm tra exception, temp file count, queue, worker utilization, remote telemetry và database/WAL. Xác minh service không trả success cho upload chưa bền vững và không retry vô hạn.

**Recovery:** dừng nguồn ghi không thiết yếu, giải phóng hoặc mở rộng dung lượng theo runbook, kiểm tra volume writable, xử lý file tạm dở dang và tiếp tục workload. Đo time to SLO và queue drain.

**Đối chiếu:** so sánh operation ID đã ACK với file/object metadata và checksum; không có file thiếu, trùng hoặc partial được đánh dấu hoàn tất. Nếu một upload đã ACK không có dữ liệu tương ứng, test FAIL dù service đã trở lại healthy.

## 17. Mẫu kế hoạch kiểm thử storage failure

```yaml
storage_reliability_experiment:
  experiment_id: upload-volume-enospc-01
  scope:
    environment: isolated_test
    volume_id: approved_test_volume
    mount_path: approved_test_mount
    protected_journey: upload_and_readback
  contract:
    durability_ack_point: approved_commit_boundary
    rto_target: approved_duration
    rpo_target: approved_data_loss_window
    invariants:
      - no_acknowledged_upload_loss
      - no_partial_file_marked_complete
      - no_duplicate_operation_side_effect
  workload:
    model: open_loop
    offered_rate: approved_rate
    payload_profile: approved_fixture
    continue_during_recovery: true
  fault:
    type: disk_full
    fault_id: upload-volume-enospc-01
    target: approved_test_volume
    limit: approved_capacity_threshold
    verification: filesystem_and_application_error_evidence
  measurements:
    - free_bytes_and_inodes
    - quota_and_ephemeral_storage
    - write_flush_sync_error_rate
    - storage_latency_and_queue_depth
    - request_success_error_and_p99
    - time_to_writable_and_sli_restore
    - backlog_drain_time
    - acknowledged_operation_reconciliation
  acceptance:
    no_false_success_ack: true
    no_acknowledged_data_loss: true
    recovery_within_rto: true
    final_invariants_pass: true
  stop_conditions:
    - wrong_volume_or_environment
    - out_of_scope_data_impact
    - integrity_violation
    - dependency_safety_threshold_exceeded
```

Các giá trị `approved_*` phải thay bằng giới hạn và contract thực tế. Template không phải cấu hình để lấp đầy volume production.

## 18. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Fault được tiêm đúng volume/path và được xác minh độc lập.
- Ứng dụng phân biệt lỗi tài nguyên, read-only và I/O theo hành vi quan sát được.
- Không ACK giả cho dữ liệu chưa đạt durability boundary.
- Retry, queue và worker được giới hạn; lỗi không gây cascade ngoài phạm vi.
- Telemetry quan trọng vẫn có thể quan sát hoặc thiếu hụt được ghi rõ.
- Storage và service phục hồi trong mục tiêu đã định.
- RTO/RPO và invariant cuối cùng đạt; không có acknowledged data loss hoặc partial data được coi là hoàn tất.
- Artifact đủ để truy lại fault, impact, recovery và reconciliation.

**FAIL** khi:

- Write đã ACK bị mất hoặc dữ liệu bị hỏng vượt contract.
- Ứng dụng báo thành công dù write/flush bắt buộc thất bại.
- Retry storm, queue vô hạn hoặc restart loop làm sự cố lan rộng.
- Filesystem được remount read-write khi nguyên nhân lỗi chưa được xử lý.
- Recovery vượt RTO hoặc mất dữ liệu vượt RPO.
- Invariant dữ liệu không đạt sau reconciliation.

**INCONCLUSIVE** khi fault injector không tạo đúng lỗi, không xác minh được target, workload không đạt, telemetry quan trọng bị mất hoặc không có nguồn chuẩn để đối chiếu; chưa có vi phạm bắt buộc khác được xác minh.

Không kết luận PASS chỉ vì mount đã writable hoặc free space đã tăng. Cần xác minh service, dependency, dữ liệu và hành trình người dùng đều phục hồi.

## 19. Điều kiện dừng và giới hạn an toàn

Stop condition cần được định nghĩa trước khi chạy:

- Fault tác động nhầm volume, host, namespace hoặc tenant.
- Có dấu hiệu corruption hoặc mất dữ liệu ngoài dataset test.
- Database/broker volume dùng chung bị ảnh hưởng.
- Error rate, queue age hoặc I/O latency vượt ngưỡng dừng.
- Node eviction hoặc restart loop lan ra ngoài phạm vi.
- Không thể thu hồi fault hoặc phục hồi volume theo runbook.
- Collector không còn lưu được evidence và không có kênh độc lập.

Khi dừng, ngừng workload/fault theo runbook, giữ log và metadata cần thiết, bảo vệ dữ liệu còn lại và phục hồi theo quy trình của storage/database owner. Không chạy thao tác sửa filesystem hoặc xóa file tùy tiện để làm test xanh trở lại.

## 20. Những sai lầm thường gặp

- **Chỉ đo free bytes.** Bỏ qua inode, quota, ephemeral storage và reserved capacity.
- **Gộp ENOSPC, EROFS và EIO thành một lỗi chung.** Bỏ lỡ cách phục hồi khác nhau.
- **Chỉ kiểm tra write call.** Lỗi có thể xuất hiện ở flush, sync hoặc close.
- **Retry vô hạn khi disk full.** Làm tăng tải và kéo dài outage.
- **Dùng chung volume cho log và dữ liệu quan trọng.** Log có thể chiếm dung lượng cần cho WAL/checkpoint.
- **Xóa WAL hoặc segment bằng tay.** Có thể phá durability và recovery.
- **Remount read-write ngay khi thấy EROFS.** Có thể bỏ qua lỗi filesystem/storage chưa được xử lý.
- **Không kiểm tra inode/quota.** Volume còn byte nhưng vẫn không tạo file được.
- **Chỉ nhìn health check.** Process có thể healthy trong khi write path và dữ liệu chưa phục hồi.
- **Không tiếp tục workload qua recovery.** Không biết backlog drain có theo kịp traffic mới không.
- **Không đối chiếu operation đã ACK.** Không phát hiện mất hoặc partial data.
- **Thu artifact trên chính volume bị lỗi.** Mất bằng chứng đúng lúc cần điều tra.

Disk full, filesystem chỉ đọc và lỗi I/O là ba failure mode storage có thể làm hệ thống ngừng ghi hoặc phục hồi sai. Reliability test cần phân biệt nguyên nhân ở block, inode, quota, mount và thiết bị; tiếp tục workload có kiểm soát; quan sát hành vi write/flush, queue và dependency; rồi khôi phục theo runbook và đối chiếu operation đã ACK. Chỉ khi service đạt lại SLI/SLO, RTO/RPO và invariant dữ liệu được xác minh, nhóm mới có bằng chứng rằng sự cố storage đã được xử lý an toàn.
